# Single Active Consumer và giới hạn khi xử lý song song

Một queue RabbitMQ có thể có nhiều consumer cùng đăng ký. Ở chế độ thông thường, broker phân phối các delivery giữa những consumer có khả năng nhận thêm, giúp tăng throughput nhưng khiến công việc **được xử lý hoàn tất theo thứ tự khác** so với thứ tự vào queue. Với hệ thống mà các cập nhật của **cùng một tài khoản, đơn hàng hoặc phiên giao dịch** phải giữ quan hệ trước–sau, việc tăng số worker có thể gây lỗi nghiệp vụ dù không mất message.

RabbitMQ hỗ trợ **Single Active Consumer (SAC)**: có thể đăng ký nhiều consumer cho **cùng một queue**, nhưng tại một thời điểm broker chọn **một consumer đang active để nhận delivery**, những consumer khác ở trạng thái chờ để tiếp quản khi cần. SAC hữu ích khi muốn có **một nguồn tiêu thụ hoạt động tại một thời điểm** nhưng vẫn chuẩn bị khả năng failover.

Tuy nhiên, **Single Active Consumer không có nghĩa chỉ có một task đang thực thi, không bảo đảm exactly-once, và không tự bảo đảm thứ tự commit nghiệp vụ**. Một active consumer vẫn có thể nhận nhiều delivery chưa ACK (`prefetch > 1`), giao chúng sang nhiều thread và hoàn thành ngoài thứ tự. Redelivery, retry, dead-letter và failover còn làm giới hạn của bảo đảm thứ tự phức tạp hơn.

Bài thuộc chương **Thứ tự và ưu tiên** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`, trong phạm vi ứng dụng RabbitMQ exchange–queue–binding–routing qua Java client hoặc Spring AMQP, cùng publisher confirms, consumer acknowledgement, retry/dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cluster.

> **Thông điệp chính:** SAC chủ yếu là cơ chế **chọn một đăng ký consumer active cho mỗi queue**. Muốn bảo toàn thứ tự nghiệp vụ phải kiểm soát thêm **prefetch, số task xử lý đồng thời, transaction/ACK, redelivery và mô hình chia partition theo khóa**. Không dùng một cờ `x-single-active-consumer=true` để thay thế thiết kế thứ tự end-to-end.

## 1. “Thứ tự” là thứ tự ở bước nào?

Trong hệ thống nhắn tin, có ít nhất sáu mốc:

1. **Thứ tự nghiệp vụ phát sinh**: ví dụ đơn hàng chuyển `CREATED → PAID → SHIPPED`.
2. **Thứ tự publisher gửi**: các request từ nhiều thread/connection có thể được broker nhìn thấy khác nhau.
3. **Thứ tự enqueue**: thứ tự message được ghi nhận ở **một queue cụ thể** sau định tuyến.
4. **Thứ tự delivery**: broker phát các delivery từ queue tới consumer theo điều kiện queue, priority, requeue và các yếu tố khác.
5. **Thứ tự handler bắt đầu/kết thúc**: task có thể chạy song song, chậm/nhanh không đều.
6. **Thứ tự commit nghiệp vụ và consumer ACK**: completion không nhất thiết cùng thứ tự enqueue hay delivery.

```mermaid
flowchart LR
    P["Publishers<br/>P1, P2"] --> X["Exchange<br/>orders.events"]
    X --> Q["Queue<br/>orders.operations"]
    Q --> D["Delivery order"]
    D --> H["Consumer handler<br/>threads/futures"]
    H --> DB["DB commit order"]
    H --> A["Consumer ACK order"]
```

Một hệ thống có thể giữ **delivery order** tốt nhưng không giữ **completion order** khi xử lý song song:

```text
Thứ tự vào queue:       A1 → A2 → A3
Thứ tự broker deliver:  A1 → A2 → A3
Thời gian xử lý:        A1=500ms, A2=20ms, A3=10ms
Thứ tự hoàn tất:        A3 → A2 → A1
```

SAC kiểm soát **đăng ký nhận delivery**, không buộc ba task trong chính một process phải chạy tuần tự. Nếu handler commit `SHIPPED` trước `PAID`, dữ liệu nghiệp vụ có thể sai ngay cả khi broker không có consumer nào khác active.

### Thứ tự theo queue khác thứ tự theo khóa

Một queue chung chứa message của nhiều `orderId`:

```text
order-A: A1, A2, A3
order-B: B1, B2, B3
```

Nghiệp vụ thường chỉ cần **`A1 → A2 → A3`** và **`B1 → B2 → B3`** theo từng đơn hàng, chứ không cần A1 luôn xong trước B1. Nếu ép toàn bộ queue vào một handler tuần tự, có thể tạo **head-of-line blocking**: A1 chậm sẽ giữ cả công việc không liên quan của B.

Định nghĩa trước **đơn vị thứ tự** (toàn queue, theo `orderId`, theo `accountId`, theo aggregate/version) là bước quan trọng nhất trước khi chọn SAC.

## 2. Single Active Consumer hoạt động thế nào?

Với queue bật SAC, **nhiều consumer registration có thể cùng tồn tại** nhưng chỉ một consumer được broker chọn làm **active** để nhận message. Các consumer còn lại **standby** và có thể được chọn khi active consumer cũ bị hủy, mất kết nối hoặc trở nên không khả dụng theo hành vi queue/version.

```mermaid
flowchart TB
    X["Exchange"] --> Q["Queue orders.operations<br/>x-single-active-consumer=true"]
    Q -->|"basic.deliver"| A["Worker A<br/>ACTIVE"]
    Q -.- B["Worker B<br/>STANDBY"]
    Q -.- C["Worker C<br/>STANDBY"]
    A -. "Cancel / connection lost" .-> F["Broker chọn consumer khác"]
    F -. "Tiếp tục basic.deliver" .-> B
```

Điểm mấu chốt:

- **Có thể có nhiều consumer trong `list_consumers`**; số consumer lớn hơn 1 **không có nghĩa** SAC thất bại.
- Consumer standby **vẫn đã đăng ký** nhưng không được phân phối delivery thường lệ khi consumer khác đang active.
- Khi active consumer bị ngắt, broker có thể chọn một standby, giúp tránh khoảng thời gian ứng dụng phải tạo registration mới.
- Nếu active consumer **vẫn kết nối nhưng đang xử lý chậm hoặc hết credit do prefetch**, broker **không tự chia các delivery tiếp theo sang standby để tăng throughput** như mô hình competing consumers thông thường.
- SAC thuộc **queue**, không thuộc exchange hay routing key. Nếu cùng event đi vào hai queue độc lập, **mỗi queue có active consumer riêng**; hai queue không tự đồng bộ thứ tự xử lý với nhau.

### Luồng đăng ký và failover

```mermaid
sequenceDiagram
    participant A as Consumer A
    participant B as Consumer B
    participant Q as RabbitMQ queue có SAC
    A->>Q: basic.consume(A)
    Q-->>A: basic.consume-ok
    B->>Q: basic.consume(B)
    Q-->>B: basic.consume-ok
    Note over Q: Một consumer được chọn ACTIVE
    Q-->>A: basic.deliver(order-1)
    A->>Q: basic.ack(order-1)
    Q-->>A: basic.deliver(order-2)
    Note over A: Connection A mất
    Note over Q: Unacked có thể được requeue/redeliver
    Q-->>B: basic.deliver(order-2, redelivered)
    B->>Q: basic.ack trên channel B
```

Sơ đồ giả định A được chọn active và có một delivery đang chờ ACK khi mất connection. Sau failover, **consumer B có delivery tag mới trên channel B**, không được dùng tag cũ của A. Đây là ví dụ về cơ chế phục hồi, **không phải bảo đảm không có duplication hay thứ tự commit tuyệt đối**.

## 3. Cấu hình SAC trên queue RabbitMQ

SAC cho **AMQP 0-9-1 queue** được khai báo bằng **queue argument**:

```text
x-single-active-consumer = true
```

Nó được đặt khi **khai báo queue**, không phải khi publisher gọi `basicPublish`, và không phải một header đặc biệt trong từng message.

### Java client: `queueDeclare`

```java
import com.rabbitmq.client.Channel;
import java.util.Map;

channel.queueDeclare(
        "orders.operations",
        true,   // durable queue
        false,  // exclusive
        false,  // autoDelete
        Map.of("x-single-active-consumer", true));
```

Ví dụ sử dụng **durable queue** do service sở hữu. Để giữ message qua broker restart còn cần message persistence, publisher confirms và cấu hình loại queue phù hợp. SAC **không thay** những cơ chế đó.

### Những lưu ý về topology

| Câu hỏi | Trả lời |
| --- | --- |
| SAC bật ở exchange hay queue? | **Queue** |
| Có bật SAC bằng `basicConsume(exclusive=true)` không? | Không; đó là **exclusive consumer**, một cơ chế khác |
| Có thể chỉ thêm `x-single-active-consumer` vào message headers không? | Không; không phải thuộc tính của message |
| Có thể dùng policy RabbitMQ để bật/tắt SAC tùy lúc không? | **Không nên/không được dựa vào policy**; SAC là queue declaration argument, không phải setting có thể toggle bằng policy |
| Có thể redeclare cùng tên queue hiện có để đổi SAC từ `false` sang `true`? | **Không được coi là thay đổi in-place**; khai báo không tương thích có thể trả `406 PRECONDITION_FAILED` |
| SAC có tự tạo exchange/binding không? | Không; vẫn phải khai báo exchange và routing bindings đúng |
| Có được nhiều active consumer trên các queue khác nhau? | Có; **mỗi queue** chọn active riêng |

Khi cần bật SAC cho queue đang có backlog, xây dựng **kế hoạch chuyển đổi/migration**: chuẩn bị queue mới có argument đúng, kiểm soát publisher routing, drain/đối soát backlog, rồi chuyển consumers. Không purge/delete queue hiện hữu chỉ để “sửa nhanh” mismatch `406`.

### SAC không được chọn chỉ vì muốn tăng độ tin cậy

SAC chỉ định **ai nhận delivery tiếp theo**, không phải:

- Cơ chế lưu message vào disk.
- Bảo đảm quorum replication.
- Publisher confirms.
- Consumer ACK.
- Deduplication/exactly-once processing.
- Hệ thống leader election cho mọi dịch vụ hoặc distributed lock cho database.

Nếu bài toán là **chống mất message khi node chết**, cần giải quyết durability/quorum/outbox; nếu bài toán là **thứ tự commit**, cần giải quyết concurrency/transaction/version; SAC chỉ là một phần.

## 4. SAC khác competing consumers và exclusive consumer

| Mô hình | Số consumer có thể đăng ký | Số consumer được phát delivery cùng lúc | Khi active biến mất | Mục tiêu |
| --- | --- | --- | --- | --- |
| **Competing consumers thông thường** | Nhiều | Nhiều theo prefetch/availability | Consumer còn lại tiếp tục nhận | Throughput, scale-out |
| **Single Active Consumer** | Nhiều | **Một consumer active mỗi queue** | Broker chọn consumer standby khác | Giảm song song ở tầng delivery, failover |
| **Exclusive consumer** (`basic.consume exclusive=true`) | Một consumer giữ quyền độc quyền; registration khác bị từ chối theo semantics | Một | Ứng dụng phải xử lý đăng ký lại khi owner ngừng | Độc quyền tiêu thụ theo registration |
| **Exclusive queue** (`queueDeclare exclusive=true`) | Queue gắn với connection khai báo | Phụ thuộc cấu hình consumer của queue | Queue thường bị xóa khi connection sở hữu chấm dứt | Queue tạm theo connection |
| **Single Active Consumer + một process có nhiều threads** | Vẫn nhiều registrations có thể standby | Một registration active, **nhiều task nội bộ nếu ứng dụng tạo** | Consumer khác được chọn khi registration mất | HA registration, **không** serialize business work |

**Exclusive consumer khác exclusive queue.** Một queue có thể durable và không exclusive, nhưng một registration có thể yêu cầu exclusive consume. Ngược lại, SAC thường phục vụ nhu cầu standby/failover rõ ràng hơn exclusive consumer; không cần ứng dụng tự cạnh tranh đăng ký exclusive để giả lập active/standby.

### SAC và active/standby không phải cơ chế cân bằng tải

Giả sử có ba Pod, mỗi Pod đăng ký một consumer trên cùng SAC queue. Nếu chỉ một Pod được chọn active, **hai Pod còn lại chủ yếu chờ** trong khi có thể có backlog lớn. Đó là **đánh đổi có chủ đích** cho việc giảm cạnh tranh delivery và có standby, không phải lỗi hệ thống. Nếu mục tiêu là tiêu thụ 100.000 job/giây và công việc không có ràng buộc thứ tự, competing consumers có thể hiệu quả hơn.

## 5. Classic queue, quorum queue và consumer priorities

RabbitMQ hỗ trợ SAC trên **classic queues và quorum queues** trong những phiên bản có tính năng này, nhưng cơ chế chọn consumer và khả năng ưu tiên có các khác biệt quan trọng. Đừng viết logic nghiệp vụ dựa vào giả định rằng Pod đầu tiên đăng ký **luôn** làm active vĩnh viễn.

### 5.1. Classic queue với SAC

Với classic queue, broker chọn một consumer active; các consumer khác ở trạng thái standby. Nếu active consumer bị hủy hoặc connection/channel ngừng hoạt động, broker có thể chọn consumer khác. **Consumer priorities không phải cơ chế được bảo đảm để preempt active consumer trên classic SAC queue**. Khi cần điều khiển chủ động Pod nào xử lý, dùng một cơ chế vận hành/lifecycle rõ ràng thay vì giả định priority sẽ ép active consumer nhường quyền.

### 5.2. Quorum queue với SAC

Quorum queue có cơ chế leader/members dựa trên replication; **SAC không phải cùng khái niệm với leader của quorum queue**:

- **Leader của queue**: node RabbitMQ điều phối trạng thái queue replicated.
- **Active consumer**: một consumer registration được chọn nhận delivery.
- **Standby consumer**: registration sẵn sàng tiếp nhận khi broker chuyển active.

Quorum queues có hỗ trợ xử lý **consumer priorities** trong chọn active consumer theo semantics của phiên bản RabbitMQ. Khi có consumer priority cao hơn, broker có thể chọn/chuyển active theo cơ chế tương ứng; **không xây thuật toán correctness phụ thuộc vào thời điểm preemption chính xác**. Trong quá trình chuyển đổi, vẫn phải xử lý outstanding deliveries, ACK và khả năng redelivery.

### 5.3. Priority của consumer khác priority của message

| Loại ưu tiên | Đặt ở đâu? | Điều khiển gì? | Có thay đảm bảo thứ tự không? |
| --- | --- | --- | --- |
| **Consumer priority** (`x-priority` khi subscribe, nếu được hỗ trợ) | Consumer registration | Ưu tiên lựa chọn consumer trong những chế độ/queue phù hợp | Không bảo đảm commit theo thứ tự |
| **Message priority** (`priority` trong properties) | Message + classic priority queue được cấu hình | Thay thứ tự lựa chọn message chờ trong queue | **Có thể làm FIFO không còn là quy tắc mong muốn** |
| **SAC** (`x-single-active-consumer`) | Queue arguments | Chỉ một consumer registration active mỗi queue | Hạn chế parallel delivery, không serialize code nội bộ |
| **Prefetch** (`basic.qos`) | Consumer/channel theo semantics | Giới hạn delivery chưa ACK | Prefetch lớn cho phép nhiều in-flight |

**Quorum queues không hỗ trợ cơ chế priority queue kiểu classic `x-max-priority` theo cách tương tự.** Nếu bài toán cần cả HA, các lớp ưu tiên và thứ tự, nên thiết kế **queue/workload tách theo lớp ưu tiên** hoặc mô hình điều phối rõ ràng, không giả định mọi thuộc tính classic priority queue đều áp dụng cho quorum.

### 5.4. Ví dụ có hai nhóm ưu tiên khác nhau

```text
Queue: operations.q (SAC=true)
Consumer A: priority=0, vừa đăng ký, đang ACTIVE
Consumer B: priority=10, đăng ký sau
```

**Kết luận phụ thuộc queue type và phiên bản:**

- Với classic SAC queue, không kỳ vọng B preempt A chỉ vì `x-priority=10`.
- Với quorum SAC queue hỗ trợ ưu tiên, lựa chọn active có thể phản ánh consumer priority; vẫn cần quan sát active status và redelivery thay vì giả định switch diễn ra ngay.
- Trong cả hai trường hợp, A/B **không được dùng chung consumer delivery tag** sau chuyển active, và ứng dụng cần idempotency nếu trước đó có delivery chưa ACK.

**Vận hành:** khi cần dự đoán hành vi chính xác của một phiên bản RabbitMQ cụ thể, thử nghiệm trên **cùng queue type, version và cấu hình** như production. Không dùng consumer priorities như một giải pháp thay cho khả năng serialize transaction.

## 6. Giới hạn quan trọng nhất: prefetch làm một active consumer có nhiều in-flight

Một consumer đăng ký bằng manual ACK (`autoAck=false`) có thể được broker gửi **nhiều delivery trước khi ACK**. Giới hạn đó thường do `basicQos(prefetchCount)` hoặc listener container config quyết định.

```mermaid
sequenceDiagram
    participant Q as RabbitMQ queue SAC
    participant C as Consumer A ACTIVE
    participant W1 as Task 1
    participant W2 as Task 2
    Q-->>C: basic.deliver(A1, tag=11)
    Q-->>C: basic.deliver(A2, tag=12)
    C->>W1: Xử lý A1
    C->>W2: Xử lý A2
    W2-->>C: A2 đã commit
    C->>Q: basic.ack(12, false)
    W1-->>C: A1 đã commit sau
    C->>Q: basic.ack(11, false)
```

**Quan sát:** queue SAC chỉ phát tới **Consumer A**, nhưng task A2 đã commit trước A1 vì code sử dụng song song bên trong A. SAC không có cách tự biết transaction nào cần hoàn tất trước.

### Bảng hành vi prefetch và concurrency

| Prefetch | Handler trong active consumer | Delivery có thể in-flight? | Thứ tự hoàn tất nghiệp vụ |
| --- | --- | --- | --- |
| `1` | Đồng bộ một handler, ACK sau commit | Thường tối đa 1 chưa ACK trên consumer | Gần với tuần tự, vẫn cần xét retry/failover |
| `10` | Đồng bộ tuần tự trên một dispatch loop | Tối đa 10 chưa ACK; processing có thể vẫn tuần tự | Phụ thuộc thực thi và lỗi; không tự chứng minh end-to-end |
| `10` | Giao sang thread pool 10 workers | Tối đa 10 outstanding | **Có thể đảo** theo thời gian xử lý |
| `100` | Chạy async futures, ACK khi xong | Nhiều outstanding, bộ nhớ/latency cao hơn | Nguy cơ đảo thứ tự và requeue nhiều khi channel lỗi |
| `1` | ACK ngay trước khi task async xong | Broker có thể gửi delivery tiếp theo trong lúc task trước chưa hoàn tất | **Không bảo đảm** thứ tự nghiệp vụ |

**Một cấu hình thận trọng khi cần xử lý tuần tự:** một active consumer cho queue, prefetch `1`, handler xử lý **đồng bộ** và ACK **sau khi transaction nghiệp vụ commit**. Cấu hình này giúp hạn chế concurrency nhưng **chưa giải quyết** publisher reorder, message retry/lost, queue priority và sequence gaps.

### Khi active consumer chậm hoặc prefetch đầy

Trong SAC, broker thường **không chuyển message đang chờ sang standby chỉ vì active consumer dùng hết prefetch credit**. Nếu active consumer vẫn hoạt động nhưng bị kẹt tại DB:

```text
Queue ready:          4.000
Consumer A (ACTIVE):  20 unacked (prefetch=20)
Consumer B (STANDBY): 0 deliveries
Consumer C (STANDBY): 0 deliveries
```

Đây là **hành vi phù hợp với SAC**, không phải lỗi broker đang từ chối sử dụng capacity của B/C. Giải pháp cần tìm ở **handler latency, downstream capacity, key partitioning, hoặc yêu cầu thứ tự**; không bật retry nóng hay tạo thêm hàng chục standby mong backlog tự giảm.

### Prefetch không phải giới hạn số publish

Prefetch điều tiết delivery chưa ACK **từ broker tới consumer**. Nó không làm publisher phát chậm lại ngay nếu publisher tiếp tục được broker xác nhận publish và queue còn nhận dữ liệu. Cần xem **admission/backpressure**, bounded outbox/in-flight confirms, TTL/queue limits và consumer capacity để tránh backlog tăng không giới hạn.

## 7. `multiple=true`, xử lý bất đồng bộ và ACK lẫn thứ tự

Khi một active consumer xử lý song song nhiều delivery trên **cùng channel**, việc gộp acknowledgement dễ tạo lỗi.

```text
Channel C nhận:
  tag=21 -> event A1 (đang xử lý)
  tag=22 -> event A2 (đã xong)
  tag=23 -> event A3 (đã xong)

Thread xử lý A3 gọi: basicAck(23, multiple=true)
```

`multiple=true` có thể ACK cả những delivery outstanding có tag **nhỏ hơn hoặc bằng 23** trên **channel C**, kể cả A1 chưa hoàn tất. Nếu thread A1 sau đó ACK 21, có nguy cơ `406 PRECONDITION_FAILED - unknown delivery tag`. Dù SAC chỉ có một active registration, **delivery tags vẫn là phạm vi channel**, và multiple ACK có thể xác nhận công việc chưa xử lý.

Khi xử lý độc lập, mặc định:

```java
channel.basicAck(deliveryTag, false);
```

Không dùng `multiple=true` chỉ để giảm frame nếu không chứng minh **tất cả delivery trong prefix đã commit thành công**.

### Async không được ACK “khi vừa schedule”

Sai:

```java
DeliverCallback callback = (consumerTag, delivery) -> {
    long tag = delivery.getEnvelope().getDeliveryTag();
    executor.submit(() -> updateOrder(delivery.getBody()));
    channel.basicAck(tag, false); // Sai nếu task chưa commit.
};
```

Nếu consumer ACK ngay sau `submit`, broker có thể giao **delivery tiếp theo** khi task trước còn trong executor. `prefetch=1` lúc đó cũng **không còn giữ xử lý nghiệp vụ tuần tự**. Hơn nữa, nếu process chết trước khi task hoàn tất, broker đã xem delivery được giải quyết.

**Lựa chọn:** xử lý đồng bộ rồi ACK, hoặc dùng một **per-key serial executor** có ACK coordination sau commit; đảm bảo các task không chạy vượt giới hạn, channel được gắn với delivery và không ACK tag cũ trên channel mới sau recovery.

### Hai thứ tự thường không được đồng bộ

- **Thứ tự message được deliver**: broker quyết định dựa trên queue và điều kiện sẵn sàng.
- **Thứ tự transaction commit**: database/handler quyết định, có thể đảo do locks, I/O, concurrent worker.

Một hệ thống muốn bảo toàn `order.version` phải kiểm soát **thứ tự commit hoặc tính hợp lệ của transition**, không chỉ giám sát delivery sequence.

## 8. Redelivery, retry, DLX và vì sao FIFO không tuyệt đối

Ngay cả với một consumer, các sự cố và chính sách message có thể làm thứ tự quan sát khác kỳ vọng.

### 8.1. Consumer crash trước ACK

```mermaid
sequenceDiagram
    participant Q as RabbitMQ SAC queue
    participant A as Consumer A ACTIVE
    participant B as Consumer B STANDBY
    participant DB as Database
    Q-->>A: Deliver A1
    A->>DB: Commit A1
    Note over A: Crash trước consumer ACK
    Note over Q: A1 có thể được requeue/redeliver
    Q-->>B: Deliver A1 (redelivered)
    B->>DB: Idempotency check A1
    B->>Q: ACK A1 trên channel mới
```

Nếu nghiệp vụ đã commit nhưng ACK thất lạc, message có thể được xử lý lại. **SAC không cung cấp exactly-once**. Consumer B phải dùng **business event ID/aggregate version**, không dùng delivery tag cũ để quyết định A1 đã hoàn tất.

### 8.2. `basicNack(requeue=true)` và thứ tự

Một delivery bị NACK với `requeue=true` có thể được broker đưa trở lại queue theo vị trí phù hợp khả năng queue/đồng thời xử lý. Thứ tự quan sát có thể khác thứ tự enqueue ban đầu, đặc biệt khi nhiều delivery đã outstanding hoặc có consumer failover.

```text
Đã deliver: A1, A2, A3 (cùng active consumer)
A2 tạm lỗi → nack(requeue=true)
A1 và A3 còn đang xử lý/đã ACK
```

Không suy ra “nack A2 nên A2 chắc chắn quay về đầu, sẽ luôn được xử lý trước A3”. Nếu A2 bắt buộc trước A3 về mặt nghiệp vụ, phải có **sequence/version gating**, retry theo key hoặc một thiết kế không phát A3 khi A2 chưa xong.

### 8.3. Retry bằng TTL/DLX có thể phá thứ tự

Một mẫu retry thường gặp là chuyển A2 sang **retry queue có TTL**, trong khi queue chính vẫn tiếp tục giao A3:

```text
Queue chính:  A1 → A2 → A3
                 |
             A2 lỗi
                 |
                 v
           Retry queue (TTL 30s)

Queue chính tiếp tục xử lý A3 trước khi A2 quay lại.
```

Nếu message thuộc **cùng `orderId`**, A3 có thể cập nhật trạng thái không hợp lệ trước A2. SAC trên **queue chính** không ngăn điều này, vì A2 đã **rời queue chính** theo tuyến retry.

Các chiến lược khi bắt buộc thứ tự:

- **Dừng/đánh dấu blocked cho key** cho tới khi phiên bản bị lỗi được xử lý hoặc được người vận hành quyết định bỏ qua.
- **Retry ngay trong luồng tuần tự** nhưng có deadline/backoff; chấp nhận head-of-line blocking và không giữ một delivery unacked quá lâu nếu consumer timeout/quorum policy không cho phép.
- **Tách queue/partition theo key** để một key lỗi không chặn toàn bộ keys; vẫn giữ thứ tự trong từng partition.
- **Lưu desired state/version** ở database rồi áp dụng transition có kiểm soát, thay vì phụ thuộc duy nhất vào thứ tự delivery.

### 8.4. Dead-letter là kết quả xử lý lỗi, không phải một bộ bảo vệ FIFO

Khi handler `basicReject(..., requeue=false)` hoặc `basicNack(..., requeue=false)` và queue có DLX, message có thể được chuyển sang dead-letter queue. Nếu operator re-drive A2 về exchange gốc **sau khi A3 đã hoàn tất**, thứ tự sẽ khác ban đầu; có thể tạo hiệu ứng lặp ở những queue khác cùng nhận event.

Quorum queue có thể có **delivery-limit** và cơ chế dead-lettering riêng. SAC không vô hiệu hóa những chính sách ấy. Cần kiểm soát **DLQ retention, idempotency, re-drive scope và per-key transition validity**.

### 8.5. Message priorities có thể thay đổi thứ tự lấy message

Một classic priority queue dùng `x-max-priority` có thể ưu tiên message có property `priority` cao hơn đang chờ. Nếu business yêu cầu FIFO tuyệt đối, **message priority** là một điểm có thể làm thứ tự xử lý khác thứ tự publish. SAC không vô hiệu hóa queue priority.

**Đừng trộn lẫn:** consumer priority xác định **consumer được ưu tiên chọn**, message priority ảnh hưởng **message được chọn từ queue**. Cả hai đều khác cơ chế hạn chế consumer registration active.

## 9. Java client: khai báo queue SAC và hai consumer active/standby

Ví dụ sau tạo **một direct exchange + một queue SAC** trong vhost test, mở **hai consumer trên hai connection khác nhau** rồi publish một nhóm event. Chỉ **một registration** sẽ nhận delivery tại thời điểm broker chọn active; registration còn lại không được dùng để chia tải cho queue ấy.

### 9.1. Ví dụ Java có thể chạy trong môi trường lab

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public final class SingleActiveConsumerLab {
    private static final String EXCHANGE = "lab.orders.commands";
    private static final String QUEUE = "lab.orders.operations";
    private static final String KEY = "order.operation";

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setVirtualHost("/sac-lab");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection publisherConn =
                     factory.newConnection("sac-lab-publisher");
             Connection workerAConn =
                     factory.newConnection("sac-lab-worker-A");
             Connection workerBConn =
                     factory.newConnection("sac-lab-worker-B");
             Channel publisher = publisherConn.createChannel();
             Channel workerA = workerAConn.createChannel();
             Channel workerB = workerBConn.createChannel()) {

            // Chỉ provision trong vhost test mà ứng dụng được quyền sở hữu.
            publisher.exchangeDeclare(
                    EXCHANGE, BuiltinExchangeType.DIRECT, true);
            publisher.queueDeclare(
                    QUEUE, true, false, false,
                    Map.of("x-single-active-consumer", true));
            publisher.queueBind(QUEUE, EXCHANGE, KEY);

            // Mỗi consumer chỉ giữ tối đa một delivery chưa ACK.
            workerA.basicQos(1);
            workerB.basicQos(1);
            CountDownLatch received = new CountDownLatch(5);

            String tagA = workerA.basicConsume(
                    QUEUE, false,
                    handler("A", workerA, received),
                    tag -> System.err.println("Worker A cancelled: " + tag));
            String tagB = workerB.basicConsume(
                    QUEUE, false,
                    handler("B", workerB, received),
                    tag -> System.err.println("Worker B cancelled: " + tag));

            System.out.println("Registrations: A=" + tagA + ", B=" + tagB);
            publisher.confirmSelect();
            for (int i = 1; i <= 5; i++) {
                String eventId = "lab-order-42-" + i;
                byte[] body = eventId.getBytes(StandardCharsets.UTF_8);
                AMQP.BasicProperties props =
                        new AMQP.BasicProperties.Builder()
                                .deliveryMode(2)
                                .messageId(eventId)
                                .contentType("text/plain")
                                .build();
                publisher.basicPublish(
                        EXCHANGE, KEY, true, props, body);
            }
            publisher.waitForConfirmsOrDie(10_000);

            boolean allReceived = received.await(15, TimeUnit.SECONDS);
            System.out.println("Five deliveries handled: " + allReceived);
        }
    }

    private static DeliverCallback handler(
            String worker, Channel source, CountDownLatch received) {
        return (consumerTag, delivery) -> {
            long tag = delivery.getEnvelope().getDeliveryTag();
            String eventId = delivery.getProperties().getMessageId();

            // LAB: xử lý đồng bộ; production phải có transaction/idempotency.
            System.out.println(worker + " processes " + eventId);
            source.basicAck(tag, false);
            received.countDown();
        };
    }
}
```

**Điều kiện chạy:**

1. Dùng RabbitMQ development/test riêng và tạo vhost `/sac-lab` với quyền `configure/read/write` cần thiết.
2. Bảo đảm queue `lab.orders.operations` chưa có từ lần chạy trước với **arguments khác**. Khi thử lại, chỉ dọn queue trong **vhost lab do bạn sở hữu**, không xóa queue khác.
3. Chạy với RabbitMQ Java client tương thích version broker, đặt `RABBITMQ_USER`/`RABBITMQ_PASSWORD`.
4. Kiểm tra Management UI/CLI: có **hai registrations**, nhưng chỉ **một active** và nhận delivery trong tình huống bình thường.
5. Ví dụ không cố định A là active; broker có thể chọn khác, vì thế kiểm tra **trạng thái thực tế** thay vì dựa vào thứ tự log `basicConsume`.

**Giới hạn:** code là **thí nghiệm** với một luồng xử lý cho mỗi consumer; không cung cấp một error handler, DLX/retry, outbox hoặc graceful shutdown hoàn chỉnh. `basicAck` diễn ra sau câu `System.out.println`, không phải sau một business transaction thực. Production cần publisher returns/confirm correlation, xử lý ACK lỗi và lifecycle tốt hơn. Queue durable và `deliveryMode=2` cũng không thay thế backup/quorum khi yêu cầu HA cao.

### 9.2. Vì sao không gọi ACK bằng channel khác?

`deliveryTag` được cấp **theo channel**, và hai channel có thể cùng thấy tag `1`. Với callback A:

```java
long tag = delivery.getEnvelope().getDeliveryTag();
workerA.basicAck(tag, false);  // Đúng nếu delivery đến từ workerA.
// workerB.basicAck(tag, false);  // SAI: tag thuộc channel khác.
```

Nếu ACK sai channel, có thể gặp `406 PRECONDITION_FAILED - unknown delivery tag`, hoặc tệ hơn **ACK nhầm một delivery hợp lệ mang cùng số tag trên channel B**. Khi SAC failover từ A sang B, không bao giờ mang tag của A sang B.

### 9.3. Kiểm thử failover an toàn

Sau khi chạy và hiểu luồng bình thường, có thể cải tiến lab:

1. Publish các event `eventId` khác nhau với cùng `orderId`.
2. Cho active consumer xử lý một delivery nhưng **chưa ACK**, mô phỏng business transaction trước khi ACK.
3. Đóng **connection active thuộc lab** (không đóng broker/node production).
4. Theo dõi standby được chọn active, delivery chưa ACK có thể redeliver.
5. Consumer mới kiểm tra `eventId`/`version` để tránh nhân đôi hiệu ứng.
6. Đối chiếu thứ tự **enqueued, delivered, committed, acknowledged** thay vì chỉ quan sát in ra console.

Chỉ chạy bài failover trên một **phiên lab được thiết kế riêng**, vì ví dụ `SingleActiveConsumerLab` ở trên ACK rất nhanh nên khó bắt kịp một outstanding delivery nếu không thêm một điểm đồng bộ có kiểm soát.

## 10. Spring AMQP: một listener registration mỗi replica, SAC ở queue

Trong Spring Boot/Spring AMQP, có thể khai báo queue với argument SAC rồi dùng `@RabbitListener`. Nếu có nhiều replicas chạy cùng listener, RabbitMQ chọn **một registration active** cho queue. Spring listener container quản lý lifecycle/reconnect; **không tự tạo một vòng `basicConsume` khác** chỉ vì một listener standby chưa nhận message.

### 10.1. Topology do ứng dụng sở hữu

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderedTopology {
    @Bean
    DirectExchange operationsExchange() {
        return new DirectExchange("orders.commands", true, false);
    }

    @Bean
    Queue operationsQueue() {
        return QueueBuilder.durable("orders.operations")
                .withArgument("x-single-active-consumer", true)
                .build();
    }

    @Bean
    Binding operationsBinding(
            Queue operationsQueue, DirectExchange operationsExchange) {
        return BindingBuilder.bind(operationsQueue)
                .to(operationsExchange)
                .with("order.operation");
    }
}
```

Queue declaration phải **tương thích** với queue đang tồn tại. Nếu queue `orders.operations` đã được provision với `x-single-active-consumer` khác, ứng dụng có thể nhận `406 PRECONDITION_FAILED`; **không xóa queue chứa backlog để né lỗi**. Đối với queue do platform/IaC sở hữu, không nên ứng dụng tự định nghĩa xung đột—thống nhất owner và lifecycle.

### 10.2. Container và prefetch

```java
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderedListenerConfig {
    @Bean
    SimpleRabbitListenerContainerFactory orderedListenerFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setConcurrentConsumers(1);
        factory.setMaxConcurrentConsumers(1);
        factory.setPrefetchCount(1);
        return factory;
    }
}
```

Ở đây mỗi replica có **một Spring consumer registration**, nên triển khai 3 Pods tạo ra 3 registrations cho cùng queue: **một active, hai standby**. Chọn `prefetch=1` khi cần tránh nhiều delivery chưa ACK cùng lúc; throughput thấp hơn là đánh đổi có chủ đích.

### 10.3. Listener có business transaction trước ACK

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderOperationListener {
    private final OrderOperationService service;

    public OrderOperationListener(OrderOperationService service) {
        this.service = service;
    }

    @RabbitListener(
            id = "orderedOperations",
            queues = "orders.operations",
            containerFactory = "orderedListenerFactory")
    public void handle(OrderOperationEvent event) {
        // Service phải xác minh eventId + aggregate version và commit DB.
        service.applyInOrderOnce(
                event.eventId(), event.orderId(), event.version(), event);
        // Với AcknowledgeMode.AUTO của container Spring:
        // container ACK sau khi listener return thành công.
    }
}
```

`OrderOperationEvent` và `OrderOperationService` là các **kiểu/hợp đồng nghiệp vụ cần tự triển khai**. Ví dụ giả định message converter phù hợp, service có transaction/idempotency, và `AcknowledgeMode.AUTO` của Spring listener container. **Spring AUTO** thường ACK sau khi listener hoàn tất bình thường; nó **khác** AMQP `autoAck=true`. Không tự gọi `channel.basicAck` bên trong handler này vì có thể gây double ACK nếu container đang AUTO.

### 10.4. Những cấu hình Spring dễ làm mất ý nghĩa SAC

| Cấu hình/tình huống | Hệ quả | Điều chỉnh |
| --- | --- | --- |
| `concurrency=5` trong một Pod | 5 registrations, nhưng SAC vẫn chỉ một active **tổng cộng cho queue** | Với standby HA, thường bắt đầu từ 1 registration/replica |
| `prefetch=250` mặc định theo một số cấu hình | Active consumer có thể giữ nhiều delivery outstanding | Đặt prefetch theo SLO/thứ tự, thử `1` khi cần strict sequential |
| Handler gọi `@Async void` và return ngay | Container có thể ACK khi work thực chưa hoàn tất | Không chạy async kiểu fire-and-forget; xử lý/ACK theo completion |
| Listener container AUTO + manual `basicAck` | Double ACK, có thể `406 unknown delivery tag` | Chọn một ACK owner; AUTO **hoặc** MANUAL đúng chuẩn |
| Retry interceptor làm A2 lỗi nhưng queue vẫn tiếp tục A3 | Thứ tự commit bị đảo khi cho phép vượt lỗi | Thêm per-key sequence/hold strategy |
| Một Pod tự gọi `registry.start()` liên tục khi standby | Có thể tạo lifecycle noise/registration ngoài dự kiến | Container tự quản lý lifecycle, quan sát broker actual active status |

**Không nhầm trạng thái `container.isRunning()` với việc consumer của Pod đang ACTIVE.** Một container Spring có thể chạy bình thường và có consumer registration hợp lệ nhưng ở trạng thái **standby** vì SAC. Health check cần phân biệt **liveness**, **registration hiện hữu** và **active delivery**.

## 11. SAC không bảo đảm thứ tự producer nhiều luồng

SAC chỉ ảnh hưởng **sau khi message đã đến queue**. Nếu hai publisher hoặc nhiều publishing channels phát các thay đổi cho cùng aggregate cùng lúc, broker có thể nhận message không theo thứ tự nghiệp vụ ban đầu:

```text
DB transaction: order-42 version=10  (PAID)
DB transaction: order-42 version=11  (PACKED)

Publisher thread B gửi version=11 trước
Publisher thread A gửi version=10 sau

RabbitMQ enqueue: 11 → 10
SAC consumer nhận tuần tự: 11 → 10
```

SAC đã **giữ một nguồn delivery** nhưng lại giữ **thứ tự enqueue sai so với domain**. Muốn đúng nghiệp vụ, cần giải quyết từ **outbox hoặc producer-side serialization**:

- Transaction outbox có **version/sequence** theo aggregate.
- Relay xử lý event của **cùng aggregate** theo thứ tự đã commit, không để nhiều replica claim hai version cùng key mà gửi đảo.
- Consumer kiểm tra version và trì hoãn/reconcile khi gặp gap.
- Thiết kế transition có điều kiện: nếu state hiện tại chưa đủ điều kiện, không commit một event “tương lai” chỉ vì nó đến trước.

Không dựa vào `timestamp` từ nhiều máy làm một trình tự tổng quát đáng tin cậy. Clock skew, transaction commit order và retry có thể làm timestamp không tương ứng với thứ tự nhân quả. **Sequence được cấp bởi nguồn sự thật** thường rõ nghĩa hơn.

### Trong một channel cũng cần hiểu giới hạn

Đối với những publish tuần tự trên cùng channel trong điều kiện bình thường, broker có thể giữ thứ tự nhận và enqueue theo cơ chế queue. Nhưng điều này **không** loại trừ:

- Producer application dispatch bất đồng bộ trước khi tới channel.
- Nhiều connections/channels cùng publish vào queue.
- Publisher retry tạo duplicate hoặc đảo thứ tự.
- Message priority, requeue, dead-letter retry và topology nhiều queue.

Khi cần **ordering contract**, phải định nghĩa chính xác điều kiện và phạm vi (ví dụ: với mỗi `orderId`, không được apply version N+1 trước N), rồi kiểm thử toàn luồng.

## 12. Muốn throughput cao mà vẫn giữ thứ tự theo `orderId`: phân vùng theo khóa

Một queue SAC chung buộc các order độc lập phải chia sẻ một active consumer. Để tăng throughput **mà không cho cùng một order bị xử lý song song**, có thể chia event thành nhiều queue/partition dựa trên **khóa ổn định**:

```mermaid
flowchart LR
    P["Publisher / outbox relay"] --> R["Partitioner<br/>hash(orderId) % N"]
    R -->|partition-0| Q0["orders.p0<br/>SAC"]
    R -->|partition-1| Q1["orders.p1<br/>SAC"]
    R -->|partition-2| Q2["orders.p2<br/>SAC"]
    Q0 --> A["ACTIVE consumer p0"]
    Q1 --> B["ACTIVE consumer p1"]
    Q2 --> C["ACTIVE consumer p2"]
```

Mỗi `orderId` phải luôn đi tới **cùng một partition** trong một thời kỳ cấu hình. Các order khác nhau có thể chạy trên những queue khác nhau. Như vậy hệ thống có tối đa **N active consumers**, nhưng chỉ **một active consumer trên mỗi queue**.

### Ví dụ phân vùng đơn giản

Với bốn queue:

```text
orders.p0  -> order IDs có bucket=0
orders.p1  -> order IDs có bucket=1
orders.p2  -> order IDs có bucket=2
orders.p3  -> order IDs có bucket=3
```

Publisher có thể xác định routing key `orders.p{bucket}` rồi dùng direct exchange có binding tương ứng. Cần **cùng một thuật toán hash và encoding** ở tất cả producer, tránh thay đổi khi deploy. Trong Java, không dùng `hashCode() % N` thiếu chuẩn hóa số âm:

```java
int bucket = Math.floorMod(orderId.hashCode(), partitionCount);
String routingKey = "orders.p" + bucket;
channel.basicPublish(
        "orders.partitioned",
        routingKey,
        true,
        persistentProperties,
        payload);
```

Đoạn mã chỉ minh họa **tính bucket**; `orderId`, `partitionCount`, `channel`, `persistentProperties`, `payload` do ứng dụng cấp. `String.hashCode()` ổn định theo quy định Java với cùng input, nhưng các hệ đa ngôn ngữ cần thống nhất thuật toán hash cụ thể (ví dụ SHA-256 lấy một phần kết quả hoặc Murmur3 phiên bản được đóng băng). Hash không bảo đảm phân bố hoàn toàn đều nếu lưu lượng tập trung vào một vài key.

### Giới hạn của partitioning

1. **Số partition cố định không dễ thay đổi mà giữ thứ tự:** đổi từ `N=4` sang `N=8` có thể chuyển một order sang queue mới khi queue cũ vẫn còn backlog. Hai phiên bản cùng order có thể được xử lý song song trên hai partition. Cần migration/drain/epoch/routing strategy rõ ràng.
2. **Hot key:** một `orderId` hoặc `accountId` có nhiều event hơn các key khác sẽ làm một partition quá tải; tăng số replicas cho cùng SAC queue **không giải quyết** hot key.
3. **Nhiều nguồn publish:** hash ổn định chỉ giữ key cùng queue, **không bảo đảm publish order đúng**. Vẫn cần outbox/sequence.
4. **Failover:** khi active consumer của một partition chết, outstanding deliveries có thể redeliver; consumer mới phải idempotent và version-aware.
5. **Cross-key ordering:** partitioning chỉ nhắm mục tiêu thứ tự **trong một key**, không có tổng thứ tự giữa order-A và order-B.

Nếu yêu cầu **toàn cục chỉ một thứ tự tuyệt đối** cho tất cả transaction, việc scale bằng nhiều partition không phù hợp trừ khi có một tầng sequencer/điều phối có chứng cứ toàn cục.

## 13. Thứ tự nghiệp vụ bằng version/sequence và idempotency

SAC có thể giảm số worker cạnh tranh nhưng **correctness cuối cùng nên được enforce ở nơi ghi trạng thái**, ví dụ database transaction với version/sequence của một aggregate.

### 13.1. Event có version tăng dần

```json
{
  "eventId": "evt-42",
  "aggregateType": "ORDER",
  "orderId": "order-123",
  "version": 8,
  "type": "ORDER_PAID",
  "schemaVersion": 2
}
```

Mỗi event có `eventId` **ổn định qua retry**; `orderId` là ordering key; `version` có nghĩa theo **một nguồn sự thật** đã cấp số tuần tự cho đơn hàng ấy. `schemaVersion` mô tả định dạng payload, **không dùng làm thứ tự nghiệp vụ**.

### 13.2. Luồng áp dụng đúng phiên bản

Giả sử bảng `order_projection` đang có `version=7`:

| Event đến | Trạng thái DB | Phản ứng |
| --- | --- | --- |
| `version=8` | `currentVersion=7` | Có thể apply đúng transition, commit và ACK |
| `version=8` (gửi lại) | `currentVersion=8` | Kiểm tra event ID/result, không apply hai lần, ACK delivery mới |
| `version=9` | `currentVersion=7` | Có **gap**: không apply 9 trước 8; hold/reconcile |
| `version=6` | `currentVersion=8` | Cũ hơn: xác định replay/duplicate, đối soát thay vì ghi lùi |
| Hai event khác nhau cùng `version=8` | `currentVersion=7` | Lỗi conflict/schema/producer sequencing; phải phân loại |

Một quy tắc thường dùng là **chỉ cập nhật nếu phiên bản hiện tại đúng bằng `incomingVersion - 1`**:

```sql
-- Ví dụ PostgreSQL, giả định order_projection đã tồn tại.
-- Toàn bộ logic dedup + business state phải trong cùng transaction.
BEGIN;

UPDATE order_projection
SET status = :new_status,
    version = :incoming_version
WHERE order_id = :order_id
  AND version = :incoming_version - 1;

-- Kiểm tra số dòng cập nhật:
--   1: đúng phiên bản và điều kiện nghiệp vụ hợp lệ.
--   0: kiểm DB xem duplicate, gap, missing row hay conflict.
-- Không ACK kiểu "SUCCESS" cho gap chưa có đường khôi phục.

COMMIT;
-- Chỉ ACK khi transaction và decision nghiệp vụ đã bền vững.
```

SQL chỉ là **mẫu điều kiện version**, không phải một implementation hoàn chỉnh. Cần kiểm tra transition hợp lệ (ví dụ không cho `SHIPPED → CREATED`), ghi `processed_events(eventId)` trong cùng transaction, xử lý event version 1/initialization và bảo vệ khi nhiều transactions cạnh tranh.

### 13.3. Gap phải xử lý thế nào?

Giả sử event version 9 đến trước 8. Nếu consumer giữ version 9 **unacked** với prefetch=1 và chờ version 8, trong khi version 8 lại nằm **phía sau trong cùng queue**, hệ thống có thể **tự chặn vô thời hạn**.

Các lựa chọn an toàn hơn:

1. **Producer/outbox bảo đảm thứ tự publish theo key** ngay từ đầu để hạn chế gap.
2. **Durable inbox/hold store theo `orderId`**: commit version 9 vào kho chờ có giới hạn, ACK delivery 9 **chỉ sau khi đã lưu bền vững**, tiếp tục nhận version 8 rồi áp dụng 8 → 9 theo version trong DB.
3. **Reconciliation từ source of truth**: nếu thiếu version 8 trong một thời gian, truy vấn upstream hoặc yêu cầu replay, không lặp NACK requeue ngay.
4. **Fail/alert có kiểm soát** khi event xung đột hoặc quá lâu không thể lấp gap; không âm thầm bỏ event bắt buộc.

**Đây là đánh đổi quan trọng:** nếu ứng dụng ACK một event *trước khi apply nghiệp vụ*, chỉ được làm khi đã **chuyển giao trách nhiệm bền vững** sang inbox/store có quy trình retry. Đừng ACK rồi giữ version 9 trong một map RAM.

### 13.4. Deduplication không đồng nghĩa ordering

Một `processed_events` table chỉ trả lời **“event này đã được xử lý chưa?”**. Nó không tự xác minh **“version 8 đã được áp dụng trước version 9 chưa?”**. Cần kết hợp:

- `eventId` để chống **duplicate** do publisher retry/redelivery.
- `orderId/accountId` để xác định **ordering scope**.
- `version/sequence` để kiểm tra **causal order**.
- Conditional update/transaction để bảo đảm đúng **điều kiện chuyển trạng thái**.
- Durable gap buffer/reconciliation để phục hồi event đến sai thứ tự.

SAC không thay cho bất kỳ yếu tố nào trong nhóm bảo đảm nghiệp vụ này.

## 14. Throughput, latency và head-of-line blocking

Nếu dùng **một queue SAC + prefetch=1 + handler đồng bộ**, throughput toàn queue bị ràng buộc bởi thời gian xử lý một message:

\[
\text{Throughput tối đa xấp xỉ} \;\le\; \frac{1}{\text{thời gian xử lý trung bình mỗi message}}
\]

Ví dụ handler mất trung bình **100 ms/message** và không chồng lấp xử lý, throughput lý tưởng khoảng **10 message/giây** cho active consumer ấy. Có thêm 5 standby consumers **không** biến nó thành 60 message/giây. Trên thực tế còn latency giao hàng, ACK, giao dịch DB, retry, GC và dao động tải nên throughput có thể thấp hơn.

### 14.1. Tại sao không chỉ tăng prefetch?

Prefetch `50` giúp active consumer có nhiều delivery outstanding nhưng **nếu handler vẫn xử lý đồng bộ từng cái**, prefetch không tự làm DB transaction nhanh hơn. Nếu handler đồng thời `50` tasks, throughput có thể tăng nhưng **completion order không còn được đảm bảo**. Nếu nghiệp vụ cần strict per-key order, cân nhắc partitioning hoặc per-key serial executor kèm version gate.

### 14.2. Head-of-line blocking

Giả sử queue có:

```text
A1 (gọi external API timeout 30s)
B1 (xử lý 10ms)
C1 (xử lý 20ms)
```

Với một active synchronous handler, **B1 và C1 phải chờ A1** dù độc lập. Có thể giải quyết bằng:

- **Partition theo key** để A và B/C có queue/active consumer khác nhau.
- Phân loại workload (fast path / slow path) với routing contract rõ ràng.
- Giới hạn deadline của external API, circuit breaker, retry/quarantine có chính sách.
- Chọn **consistency model** phù hợp: không yêu cầu FIFO toàn cục khi chỉ cần thứ tự theo order/account.

Chia workload giúp giảm blocking **giữa các keys**, nhưng một key có chuỗi phụ thuộc vẫn cần xử lý tuần tự để bảo toàn tính đúng đắn.

### 14.3. Queue backlog vẫn có thể tăng dù SAC hoạt động đúng

Nếu nguồn phát 300 event/giây mà active consumer xử lý 50 event/giây, backlog có thể tăng khoảng **250 event/giây** trong điều kiện đơn giản. Sau 60 giây thêm khoảng **15.000 event**. SAC **không tự điều tiết publisher**: cần publisher confirms, outbox quota, queue limits, backpressure và giám sát age/latency.

### 14.4. Scale-out theo số partition

Nếu N partitions có tải tương đối đều và mỗi active consumer xử lý 50 message/giây, throughput lý tưởng có thể tăng gần theo N **cho các keys độc lập**. Tuy nhiên điều kiện giới hạn có thể là:

- DB write contention hoặc locks.
- Broker disk/CPU/replication.
- Hot partition/hash skew.
- External API rate limits.
- Publisher routing/confirm latency.

Không hứa throughput tuyến tính hoặc thứ tự tuyệt đối chỉ từ số lượng queue. Cần load test với **phân bố keys thực tế**, payload lớn, failover và retry.

## 15. Khi nào nên dùng SAC, khi nào không?

| Bài toán | SAC có phù hợp? | Điều kiện/đề xuất |
| --- | --- | --- |
| Một queue lệnh cập nhật chung cần một worker active nhưng có standby | **Có thể** | Prefetch thấp, handler tuần tự, ACK sau commit, idempotency |
| Một hot account với nhiều event phụ thuộc version | **Có thể, nhưng chưa đủ** | Sequence gating, source order, durable inbox cho gap |
| Nhiều orders độc lập cần throughput cao | **Một SAC queue là nghẽn cổ chai** | Partition theo orderId hoặc competing consumers với ordering guard |
| Hệ thống cần HA consumer mà không muốn app tự leader election | **Phù hợp** | Multiple consumer registrations, broker chọn active/standby |
| Hệ thống cần mọi message xử lý exactly once | **Không đủ** | Transaction + idempotency/inbox/outbox |
| Cần strict FIFO cả khi có retry/DLQ/failover | **Không đủ** | Định nghĩa lại phạm vi ordering và protocol giữ sequence |
| Workloads ưu tiên cao/phụ thuộc deadline | **Tùy** | Tách queue/lớp ưu tiên hoặc scheduling có chủ đích |
| Một queue telemetry không quan tâm thứ tự | **Thường không cần** | Competing consumers, prefetch và backpressure phù hợp |
| Muốn xử lý song song trong một Pod nhưng vẫn giữ thứ tự theo key | **Chỉ một phần** | Per-key executor hoặc partition queues, version checks |
| Muốn chắc chắn queue tồn tại qua node failover | **Không phải mục đích SAC** | Durable/quorum queue, replicas, confirms, monitoring |

**Quyết định thiết kế nên bắt đầu từ hợp đồng nghiệp vụ:**

1. **Phạm vi thứ tự cần giữ**: toàn queue hay mỗi business key?
2. **Các loại lỗi chấp nhận được**: duplicate, delayed, missing, reordering?
3. **SLO throughput/latency** và mức backlog cho phép.
4. **Chiến lược retry/poison message** và thời hạn chặn key.
5. **Số replicas/queue partitions**, capacity broker, queue type và kiểu failover.
6. **Cách đo correctness**: business version/commit order, không chỉ consumer count.

## 16. Quan sát SAC trên RabbitMQ Management, CLI và API

Không nên chỉ quan sát Pod ở trạng thái `Running` rồi kết luận active consumer đang nhận và xử lý. Với SAC, **một Pod standby có thể khỏe nhưng không có delivery**, và đây là trạng thái đúng. Mặt khác, một active consumer vẫn có thể bị kẹt xử lý, khiến hàng nghìn message tích lũy trong queue.

### 16.1. Management UI

Trong RabbitMQ Management, chọn đúng **vhost**, tìm queue `orders.operations` và kiểm tra:

1. **Queue type và arguments** có `x-single-active-consumer=true` hay không.
2. **Consumer registrations** và thông tin active status mà UI/phiên bản hỗ trợ.
3. **Consumer tags, channel, connection name, prefetch, ACK mode**.
4. **Message ready/unacknowledged**, delivery/ack/redelivery rates, consumer utilization/capacity tùy phiên bản.
5. **Queue leader/members** nếu là quorum queue.
6. **Oldest message age** (nếu có metric tương ứng), thời gian xử lý nghiệp vụ và tỷ lệ lỗi.

Hai connection còn mở **không đồng nghĩa hai active consumers**. Ngược lại, thấy hai registered consumers không làm SAC mất hiệu lực; mục tiêu là **đúng một active registration cho queue đang có khả năng phục vụ**.

### 16.2. CLI chỉ đọc

Ví dụ trên vhost `/orders`, với tài khoản vận hành có quyền:

```bash
# Xem queue type, số consumer, backlog và delivery chưa ACK.
rabbitmqctl list_queues -p /orders \
  name type consumers messages_ready messages_unacknowledged arguments

# Xem các đăng ký consumer thực sự.
rabbitmqctl list_consumers -p /orders

# Tìm connection/channel theo client-provided name.
rabbitmqctl list_connections name user vhost state
rabbitmqctl list_channels connection number consumer_count

# Xem trạng thái broker/alarm; với quorum queue, kiểm thêm quorum health.
rabbitmq-diagnostics status
rabbitmq-diagnostics alarms
```

Dấu `\` ở cuối dòng là cú pháp nối dòng **POSIX shell**; với PowerShell đặt từng lệnh trên một dòng. Cột và lệnh cụ thể có thể khác theo RabbitMQ version; dùng `rabbitmqctl help` của môi trường đang triển khai. Không dùng CLI để xóa/purge queue khi chỉ muốn tìm nguyên nhân queue đang chậm.

### 16.3. Management HTTP API

Các endpoint đọc ví dụ:

```http
GET /api/queues/%2Forders/orders.operations
GET /api/consumers/%2Forders
GET /api/connections
```

`%2Forders` là URL-encoded vhost `/orders`. Response có thể chứa `arguments`, `consumers`, thông tin consumer/channel và trạng thái liên quan; **trường biểu thị active khác nhau giữa các RabbitMQ version và loại queue**. Không viết automation phụ thuộc một field chưa được kiểm nghiệm trên broker đang chạy. Đọc API qua TLS và quyền phù hợp, không đưa admin password vào log hay tài liệu công khai.

### 16.4. Vì sao “không nhận message” chưa đủ để báo lỗi?

Một standby consumer **bình thường không nhận delivery**. Ngoài ra, active consumer không nhận message có thể vì queue rỗng, không có binding, prefetch full, handler block, consumer chưa sẵn sàng hoặc publisher không gửi.

Để giám sát, kết hợp:

| Tín hiệu | Ý nghĩa | Điều cần lưu ý |
| --- | --- | --- |
| Queue argument SAC | Queue được khai báo SAC | Không chứng minh handler tuần tự |
| Registered consumer count | Có bao nhiêu registrations | >1 là bình thường với SAC |
| Actual active consumer | Consumer đang được chọn để nhận delivery | Cần đọc UI/API/CLI phù hợp version |
| `messages_ready` | Message có thể deliver | Có thể tăng vì active bị kẹt |
| `messages_unacknowledged` | Delivery đã phát chưa ACK | Prefetch cao có thể giữ nhiều outstanding |
| Deliver/ACK rates | Tốc độ xử lý ở chặng broker | Không chứng minh DB commit đúng |
| Redelivery/retry/DLQ | Lỗi và chuyển tuyến | Có thể phá thứ tự nghiệp vụ |
| Business version violations | Lỗi apply version/sequence | **Chỉ số correctness quan trọng nhất** |
| Oldest message / inbox gap age | Độ trễ xử lý & lỗi thiếu version | Thường hữu ích hơn chỉ backlog count |

### 16.5. Metrics phía ứng dụng

Một bộ metrics có thể định nghĩa:

```text
sac_consumer_registered{queue,instance}
sac_consumer_active{queue,instance}
ordering_handler_inflight{queue}
ordering_event_processed_total{outcome}
ordering_version_gap_total{queue}
ordering_version_conflict_total{queue}
ordering_duplicate_event_total{queue}
ordering_inbox_pending_count{queue}
ordering_inbox_oldest_gap_age_seconds{queue}
ordering_business_commit_latency_seconds{queue}
```

Đây là **tên metric minh họa do ứng dụng định nghĩa**, không phải cam kết RabbitMQ/Spring tự xuất tất cả. Không gắn `eventId` hay `orderId` làm label Prometheus không giới hạn vì cardinality cao. Dùng structured logs/traces với ID ở nơi cần điều tra từng event; metrics nên tổng hợp theo queue/instance/outcome.

## 17. Runbook khi SAC queue chậm, không chuyển active hoặc xử lý sai thứ tự

Khi vận hành, nên phân biệt **consumer registration failover**, **capacity bottleneck** và **business ordering violation**. Chúng có triệu chứng giống nhau như backlog tăng nhưng cách sửa hoàn toàn khác.

### Bước 1 — Xác minh đang đúng queue và argument

- Kiểm tra tên/vhost, queue type, `x-single-active-consumer` có đúng không.
- Kiểm tra exchange/binding/routing key có làm message vào queue mong muốn không.
- Nếu broker báo `406 PRECONDITION_FAILED` khi declare, đối chiếu arguments của queue đã tồn tại; **không xóa queue** chứa dữ liệu chỉ để khởi động app.
- Nếu khác kỳ vọng, xác định topology owner/IaC và kế hoạch migration.

### Bước 2 — Xem số registrations và active status

- Có consumer nào đang đăng ký không? Nếu `consumers=0`, xem Spring listener container/Java subscribe, quyền read và channel/connection errors.
- Có nhiều registrations nhưng chỉ một active? Đây có thể **đúng thiết kế SAC**.
- Active consumer đang nằm trên Pod/node nào, connection/channel còn khỏe không?
- Standby có được chọn sau khi active consumer hủy/connection chết trong lab không?
- Với quorum queue, kiểm leader/members/quorum availability trước khi quy lỗi vào SAC.

### Bước 3 — Kiểm prefetch, xử lý song song và ACK

Nếu `messages_unacknowledged` tăng, active consumer có thể giữ nhiều delivery hoặc chờ DB/API:

1. Xem `basicQos`/`prefetchCount` thực tế và số handler in-flight.
2. Xem có `@Async`, executor, Reactor/Rx futures hoặc thread pool phía sau listener không.
3. Xác định **ACK diễn ra sau commit hay ngay khi enqueue task**.
4. Kiểm tra có dùng `basicAck(..., multiple=true)` trong xử lý song song không.
5. Xem channel shutdown (`406 unknown delivery tag`) hoặc consumer acknowledgement timeout.

Một active consumer có `prefetch=100` và 100 async workers **không thể được xem là xử lý tuần tự** chỉ vì queue bật SAC.

### Bước 4 — Xác định vấn đề thật ở nguồn gửi

Nếu DB ghi `version=11` trước `version=10`, cần tìm:

- Producer có cấp version theo transaction commit/order thực không?
- Outbox relay có nhiều workers cùng claim events của **cùng `orderId`** không?
- Publisher có gửi trên nhiều connections/channels không?
- Có retry publish timeout làm event cũ tới trễ không?
- Có publisher bỏ qua routing partition theo key hoặc thay đổi partition count khi deploy không?

Thứ tự sai **trước khi enqueue** không thể sửa bằng SAC ở phía consumer. Cần sửa **source sequencing**, gắn key/version và ghi nhận gap.

### Bước 5 — Phân loại redelivery và retry

- Có message bị NACK requeue=true liên tục gây hot loop không?
- Có TTL retry queue khiến event phiên bản cũ quay lại sau phiên bản mới không?
- Có operator re-drive DLQ sai exchange/routing key không?
- Consumer có idempotency để xử lý message đã commit nhưng ACK mất không?
- Có queue priority/consumer priority làm thay đổi lựa chọn consumer/message ngoài dự kiến không?

**Không ép consumer ACK event chưa được xử lý hợp lệ chỉ để “giảm queue ready”**. Nếu cần tạm giữ version tương lai, dùng durable inbox và ACK **sau khi handoff bền vững**, không giữ trong RAM.

### Bước 6 — Recovery và xác minh

| Nguyên nhân | Khắc phục | Bằng chứng phục hồi |
| --- | --- | --- |
| SAC không bật ở queue đúng | Chỉnh topology qua migration có bảo toàn backlog | Argument đúng, một active/queue |
| Không có registration active | Khôi phục listener/channel/permission | Consumer registered/active và có delivery |
| Active handler treo | Giới hạn timeout, sửa DB/API dependency, xử lý shutdown | Unacked/oldest age giảm, commits hợp lệ |
| Prefetch/async đảo completion | Hạn chế concurrency, serial executor hoặc per-key partition | Version commits theo thứ tự |
| Outbox publish đảo version | Khóa/định tuyến theo key, giữ commit sequence | Enqueue/delivery order và DB version đúng |
| Retry/DLQ đưa event cũ quay lại muộn | Per-key gating, inbox/replay scope, idempotency | Không áp dụng transition sai |
| Failover gây duplicate | Dedup eventId, commit rồi ACK | Side effect không lặp |
| Hot partition | Đánh giá lại phân vùng/capacity mà không chuyển key giữa backlog | SLA per-key và age phục hồi |
| Quorum/leader không khả dụng | Phục hồi cluster, không xóa queue replicated | Quorum healthy, confirms/deliveries tiếp tục |

Một incident chỉ kết thúc khi **state version nghiệp vụ đúng** và backlog/latency nằm trong SLO, không phải khi chỉ thấy Pod `Running` hoặc `consumers=3`.

## 18. Ma trận lỗi: SAC giải quyết và không giải quyết điều gì?

| Tình huống | SAC giúp gì? | SAC không giải quyết | Cơ chế bổ sung |
| --- | --- | --- | --- |
| Hai Pods cùng đăng ký một queue | Chỉ một active nhận delivery | Không chứng minh transaction commit tuần tự | Prefetch/handler strategy |
| Active consumer mất connection | Standby có thể tiếp quản | Unacked có thể redeliver, duplicate effects | Idempotency/eventId |
| Active consumer đang chậm nhưng còn sống | Giữ một active, tránh chuyển tải sang standby ngoài ý muốn | **Không tăng throughput** khi thêm standby | Capacity, partitioning |
| Active consumer `prefetch=50`, 50 async tasks | Một nguồn delivery | Completion có thể đảo | Serial processing/per-key gate |
| Hai publishers gửi version 11 trước 10 | Không | Sai thứ tự enqueue đã xảy ra | Ordered outbox, version check |
| Message version 9 đến trước 8 | Không | Gap có thể làm kẹt queue | Durable inbox + reconcile |
| Retry TTL mang A2 quay lại sau A3 | Không | Retry làm đảo trình tự | Per-key hold/replay logic |
| Message priority cao vượt qua message thường | Không | Thứ tự dequeue có thể thay đổi | Tách priority lanes/sequence |
| Consumer ACK trước commit | Không | Crash có thể mất công việc | Commit trước ACK/durable handoff |
| Publisher confirm timeout | Không | Có thể phát lại duplicate | Outbox + idempotency |
| Quorum queue thiếu majority | Không | Broker không đủ điều kiện phục vụ | Cluster/quorum recovery |
| Queue bị xóa ngoài ý muốn | Không | Backlog cũ không tự hồi sinh | RBAC, backup/source of truth |
| Nhiều order độc lập cần throughput | Một active/queue | Global serialization hạn chế throughput | N partitions theo orderId |
| Consumer group Billing và Audit độc lập | SAC từng queue | Không có global ordering giữa groups | Workflow/version coordination |

### Mối quan hệ với publisher confirms

Publisher confirms xác nhận **broker xử lý publish theo ngữ nghĩa queue/routing**; không chứng minh SAC consumer đã nhận, ACK hay hoàn tất nghiệp vụ. Khi producer cần biết `order.version=8` đã được áp dụng, phải theo dõi **business completion** (DB trạng thái, completion event, API), không chờ publisher confirms vô hạn.

## 19. Bài thực hành kiểm chứng SAC và giới hạn ordering

**Phạm vi:** chỉ chạy trên RabbitMQ **development/test**, vhost riêng và dữ liệu giả. Không xóa queue production, không hạ quorum/leader trên cluster thật và không dùng script test chèn message vào queue nghiệp vụ. Mỗi lần thử dùng `eventId` và `orderId` riêng, ghi log **enqueue/delivery/start/commit/ACK** để đối chiếu thứ tự.

### Bài 1 — Một active, nhiều standby

1. Tạo queue `lab.orders.operations` với `x-single-active-consumer=true`.
2. Mở ba consumer registrations trên **ba connection test độc lập**, manual ACK.
3. Đặt `prefetch=1` và handler đồng bộ, publish 10 messages theo thứ tự.
4. Kiểm tra Management UI/CLI: **ba registrations**, nhưng **một consumer active** theo semantics queue/version.
5. Đối chiếu log delivery của ba instances.
6. Thử không có consumer active hoặc hủy hết registrations để thấy backlog tồn tại trong queue nếu topology phù hợp.

**PASS:** số registrations có thể lớn hơn 1, nhưng broker không cố chia từng message cho cả ba khi SAC hoạt động đúng.

### Bài 2 — Active consumer mất kết nối, standby tiếp quản

1. Tạo queue test SAC, mở hai consumer A/B, xác định **active thực tế** bằng broker UI/API.
2. Publish một message có `eventId=lab-2`, cho handler **commit giả lập vào DB test nhưng chưa ACK**.
3. Đóng **connection của active consumer trong lab** sau khi xác nhận đã có unacked delivery.
4. Quan sát broker chọn standby khác khi điều kiện queue cho phép.
5. Khi message được redeliver, ghi `redelivered` flag, **new delivery tag** và event ID.
6. Dùng deduplication theo event ID để không thực hiện effect hai lần; ACK trên channel mới.

**PASS:** failover có thể tiếp tục tiêu thụ mà không tự tạo thêm registration từ ứng dụng; duplicate effects được ngăn. Không yêu cầu delivery tag sau failover giữ nguyên.

### Bài 3 — Prefetch = 10 và xử lý song song phá thứ tự commit

1. SAC queue test có **một active consumer**, `prefetch=10`.
2. Publish A1, A2, A3 với `orderId=A`, version lần lượt `1,2,3`.
3. Trong handler, dùng 3 futures/threads; cho A1 xử lý chậm hơn A2/A3 bằng delay giả lập.
4. Ghi timestamp `delivered`, `started`, `committed`.
5. Quan sát **delivery vẫn đến một registration** nhưng completion có thể thành A3 → A2 → A1.
6. Chuyển sang synchronous handler + `prefetch=1`, lặp lại và so sánh.

**PASS:** giải thích được **SAC không serialize tasks**, và vì sao phải bảo vệ order version trong DB.

### Bài 4 — ACK sớm dù `prefetch=1`

1. Consumer SAC manual ACK và `basicQos(1)`.
2. Handler nhận A1, đưa business work vào executor và **cố ý ACK ngay** trong vhost test.
3. Quan sát A2 có thể được broker giao trong khi task A1 chưa commit.
4. Mô phỏng process crash ngay sau ACK để thấy nguy cơ mất công việc trong RAM.
5. Sửa handler: commit/durable handoff trước khi ACK, rồi kiểm thử lại.

**PASS:** hiểu rằng prefetch giới hạn **unacked deliveries**, không theo dõi phần việc nền mà ứng dụng đã ACK sớm.

### Bài 5 — Bulk ACK `multiple=true` xác nhận nhầm việc

1. Trong lab, để active consumer nhận 3 delivery tags liên tiếp `t1,t2,t3` với prefetch đủ lớn.
2. Cho task `t3` hoàn tất trước task `t2`.
3. Cố ý gọi `basicAck(t3, true)` dù `t2` chưa commit.
4. Quan sát `t2` có thể bị broker coi là ACK; lệnh ACK thêm `t2` có thể làm channel đóng với `406`.
5. Sửa thành ACK từng delivery (`multiple=false`) qua channel owner.

**PASS:** không dùng bulk ACK khi chưa có bằng chứng toàn bộ outstanding prefix đã hoàn tất.

### Bài 6 — Message version 9 tới trước version 8

1. Database test bắt đầu `orderId=X, version=7`.
2. Publish event version 9 trước version 8 (cố ý tạo producer reorder).
3. Consumer SAC `prefetch=1` gặp version 9, thử nghiệm tại sao **chờ vô hạn trong handler** có thể chặn version 8 phía sau.
4. Thêm bảng **durable inbox** chứa event version 9, commit record rồi ACK delivery 9.
5. Consumer nhận version 8, apply thành công; inbox processor áp dụng version 9 sau.
6. Kiểm tra DB đi qua 7 → 8 → 9, không bao giờ commit 9 từ state 7.

**PASS:** tránh deadlock và không đánh đổi tính đúng lấy việc ACK trước khi có nguồn bền vững.

### Bài 7 — Retry TTL/DLQ làm event đến lại muộn

1. Publish A1, A2, A3 cùng order, theo version 1–3.
2. Cho A2 lỗi tạm thời và chuyển tới retry queue trong lab với delay.
3. Quan sát A3 có thể được deliver/commit trước khi A2 quay lại nếu không có version gate.
4. Áp dụng logic hold/gap để không commit version 3 khi thiếu 2.
5. Khi retry A2 trở lại, apply 2 rồi 3 theo transaction/sequence.
6. Kiểm tra DLQ và đường re-drive tránh phát lại vào các consumer groups không liên quan.

**PASS:** giải thích SAC không bảo vệ thứ tự khi event rời queue chính để retry.

### Bài 8 — Nhiều partitions và giới hạn hot key

1. Tạo 4 queue `lab.orders.p0`…`p3`, mỗi queue bật SAC và có hai registrations.
2. Route 100 order IDs theo cùng hàm hash ổn định vào đúng một partition/key.
3. Mỗi partition xử lý tuần tự theo version; quan sát các partitions chạy song song.
4. Dồn 80% traffic vào một `orderId` và đo độ trễ của partition chứa hot key.
5. Tăng số standby cho hot partition, xem throughput có thực sự tăng không.
6. Thiết kế migration khi đổi N từ 4 sang 8 **mà không xử lý cùng key trên hai queue song song**.

**PASS:** nêu được giới hạn hot key và lý do việc thay đổi partition count phải có kế hoạch drain/epoch.

### Bài 9 — Spring AMQP: nhiều Pod nhưng chỉ một active

1. Tạo Spring Boot test app với `QueueBuilder.durable(...).withArgument("x-single-active-consumer", true)`.
2. Đặt listener container `concurrentConsumers=1`, `prefetch=1` và `AcknowledgeMode.AUTO`.
3. Chạy hai replicas trong lab; quan sát consumer registrations và active status.
4. Cho một replica standby, xác nhận standby vẫn khỏe dù không nhận delivery.
5. Dừng active Pod theo lifecycle hợp lệ; quan sát failover và kết quả DB.
6. Thêm một handler `@Async void` cố ý return sớm trong test để thấy vì sao AUTO có thể ACK sớm; sửa thành xử lý có completion đúng.

**PASS:** container/framework quản lý registration, không có custom `basicConsume` loop cạnh tranh và không báo standby là sự cố.

### Bài 10 — Classic SAC và quorum SAC với consumer priority

1. Chuẩn bị hai queue test phù hợp RabbitMQ version: một classic SAC, một quorum SAC.
2. Trên mỗi queue, đăng ký consumers có `x-priority` khác nhau theo API client hỗ trợ.
3. Ghi lại active consumer ban đầu, sau đó đăng ký một consumer có priority cao hơn.
4. Quan sát sự khác nhau về lựa chọn active/preemption giữa classic và quorum theo tài liệu của **phiên bản đang chạy**.
5. Ngừng active và quan sát standby tiếp quản; kiểm tra outstanding delivery/ACK/idempotency.

**PASS:** không khẳng định consumer priority có cùng hiệu lực/preemption trên mọi queue type hoặc phiên bản; có log/metrics làm chứng.

### Tiêu chí nghiệm thu chung

| Nhóm kiểm thử | Tiêu chí |
| --- | --- |
| SAC registration | Một active consumer trên mỗi SAC queue, nhiều standby có thể registered |
| ACK | ACK trên đúng channel/tag, sau commit/durable handoff |
| Failover | Không mất source of truth, chịu được redelivery/duplicate |
| Concurrency | Test chứng minh completion order có thể đảo khi async |
| Sequence | Không áp dụng version N+1 trước N khi nghiệp vụ yêu cầu |
| Retry/DLQ | Gap/retry không gây hot requeue hay update sai state |
| Partitioning | Cùng key vào cùng partition trong một routing epoch |
| Capacity | Đo backlog, oldest age, hot partition và throughput |
| Spring lifecycle | Standby không bị xem là unhealthy, container tự quản recovery |
| Safety | Không ảnh hưởng queue/cluster production |

## 20. Case study: SAC vẫn để đơn hàng chuyển trạng thái sai

Một service Logistics nhận sự kiện vào một quorum queue `shipments.operations` có `x-single-active-consumer=true`. Ba replicas cùng đăng ký listener, mỗi replica có thread pool 16 workers và `prefetch=32`. Đội triển khai kỳ vọng SAC đảm bảo `PACKAGE_CREATED → PICKED_UP → DELIVERED`.

### Diễn biến giả lập

```text
09:00:00  Producer publish order-123 version=10 PACKAGE_CREATED.
09:00:01  Producer publish order-123 version=11 PICKED_UP.
09:00:02  Producer publish order-123 version=12 DELIVERED.

09:00:03  Broker deliver 10, 11, 12 tới CHÍNH MỘT active consumer.
09:00:03  Active consumer submit 3 tasks vào thread pool.
09:00:04  Task v12 commit DELIVERED trước, vì DB/API response nhanh.
09:00:05  Task v11 commit PICKED_UP, ghi lùi trạng thái.
09:00:06  Task v10 commit PACKAGE_CREATED, ghi lùi tiếp.
09:00:07  Cả ba delivery đều ACK; queue ready=0.
```

**RabbitMQ đã làm đúng phần SAC:** chỉ một consumer registration nhận delivery. **Ứng dụng sai** vì xử lý/commit nhiều version cùng `orderId` song song mà không kiểm tra thứ tự nghiệp vụ.

### Chẩn đoán

Các bằng chứng cần thu:

1. Queue arguments chứng minh SAC đang bật.
2. Consumer active status chứng minh chỉ một registration nhận các delivery.
3. Application logs có `orderId`, `eventId`, `version`, `handler-start`, `commit` và `ACK`.
4. `prefetch=32`, số threads in-flight có thể lên tới 16.
5. Database không có conditional update `version=current+1`.
6. Publisher/outbox có thể đã gửi đúng thứ tự; **lỗi phát sinh sau delivery**.

### Phương án khắc phục

- **Khẩn cấp:** giảm processing concurrency hoặc chuyển handler về đồng bộ, prefetch thấp; dừng việc ghi lùi các version sai.
- **Sửa nghiệp vụ:** dùng event `version`, conditional DB transaction, idempotency và durable gap handling.
- **Tối ưu throughput:** phân vùng theo `orderId` nếu nhiều orders độc lập; mỗi partition có SAC/serial processing, các partitions chạy song song.
- **Kiểm lại retry:** nếu một version lỗi, không để version sau tự động commit qua retry queue.
- **Kiểm thử regression:** phát 10→11→12 nhưng cố tình làm task 12 nhanh nhất; DB cuối phải là version 12 với lịch sử transition hợp lệ.

**Bài học:** không đánh giá ordering chỉ qua `queue depth=0` hoặc consumer ACK rate. Một hệ thống có thể ACK hết mọi message **và vẫn commit dữ liệu sai thứ tự**.

## 21. Lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Cách thay thế |
| --- | --- | --- |
| Cho rằng SAC = một task xử lý tại một thời điểm | Async threads vẫn hoàn thành đảo | Kiểm soát executor/prefetch và version |
| `prefetch=1` nhưng ACK ngay sau `executor.submit` | Broker giao tiếp dù task chưa xong | ACK sau commit/durable handoff |
| Đăng ký thêm 20 standby khi active bị kẹt DB | Backlog không giảm | Sửa downstream/capacity, partition theo key |
| Xem standby không nhận delivery là hỏng | Restart storm/registration churn | Health check phân biệt registered và active |
| Dùng `exclusive consumer` để giả lập SAC | Consumer khác có thể bị từ chối thay vì standby | Dùng queue SAC cho active/standby |
| Bật SAC bằng message header | Broker không thay đổi consumer behavior | Khai báo `x-single-active-consumer` ở queue |
| Bật SAC bằng policy đổi động | Không phải cơ chế bật/tắt SAC đáng tin | Queue argument, migration |
| Redeclare queue cùng tên đổi SAC rồi bỏ qua 406 | App lỗi channel/topology mismatch | Migration có quản lý backlog |
| Dùng `multiple=true` trong nhiều async workers | ACK sớm, unknown tag, mất khả năng redeliver | `multiple=false` hoặc prefix coordinator |
| Dùng deliveryTag cũ sau failover | Unknown tag hoặc ACK nhầm | Tag theo channel mới, eventId bền vững |
| Retry TTL rồi cho event version sau đi trước | Trạng thái nghiệp vụ đảo | Sequence gating/hold per-key |
| Chờ một gap với `prefetch=1` vô thời hạn | Version thiếu phía sau không được giao | Durable inbox/reconciliation |
| Chỉ chống duplicate bằng eventId | Không kiểm version/causal order | Dedup + ordered version/transition |
| Hash partition count thay đổi giữa deployment | Cùng key có thể sang hai queue đồng thời | Routing epoch/migration/drain |
| Dùng consumer priority để ép ordering | Priority quyết định consumer, không quyết định DB commit | Source sequence + transaction |
| Giữ message không ACK quá lâu để “giữ thứ tự” | Consumer timeout, head-of-line blocking | Bounded retry/durable inbox |
| Purge DLQ để khỏi thấy lỗi ordering | Mất chứng cứ và message cần đối soát | Quarantine + targeted re-drive |
| Coi publisher confirm là business completed | Báo thành công quá sớm | Completion event/business status |

## 22. Triển khai an toàn: restart, quorum, giới hạn tải và phân quyền

SAC thường được chọn để có **standby khi active consumer mất**. Nhưng khả năng thay active không đồng nghĩa queue hoặc thông tin nghiệp vụ được bảo vệ khỏi mọi sự cố. Vận hành đúng còn cần **lifecycle, durable storage, quorum health và quyền quản trị topology**.

### 22.1. Rolling deployment

Giả sử ba Pods đăng ký vào cùng queue SAC:

```text
Pod A: ACTIVE, xử lý order-42 version=8
Pod B: STANDBY
Pod C: STANDBY

Kubernetes gửi SIGTERM đến Pod A:
  -> A ngừng nhận công việc mới theo lifecycle
  -> handler đang chạy cố hoàn thành / commit
  -> A ACK nếu delivery và channel còn hợp lệ
  -> A hủy consumer/đóng connection
  -> RabbitMQ chọn một consumer standby
  -> Nếu A chưa ACK, delivery có thể redeliver
```

**Đặt deadline hữu hạn** cho graceful shutdown; nếu process bị `SIGKILL`, callback cuối/ACK có thể không chạy. Đảm bảo consumer mới có **idempotency** và `version` guard. Không bắt buộc mọi unacked delivery được xử lý xong trước khi Pod dừng; ứng dụng cần chịu được redelivery có kiểm soát.

Nếu Spring listener container quản lý consumer, dùng lifecycle của container/`RabbitListenerEndpointRegistry` thay vì tự đóng connection bên dưới một handler rồi đăng ký `basicConsume` song song. Tránh health check coi Pod standby là không khỏe và restart nó liên tục.

### 22.2. Quorum failover khác consumer failover

Với quorum queue, hai loại chuyển đổi có thể xảy ra:

- **Consumer failover**: broker chọn consumer registration khác làm active.
- **Queue leader failover**: members RabbitMQ điều phối leader của queue replicated khi node/leader mất.

Hai chuyển đổi này có thể xảy ra riêng hoặc trùng nhau. Khi cluster thiếu quorum, một active consumer khỏe **không tự khôi phục khả năng giao message** của queue. Đừng xóa/redeclare quorum queue chỉ vì standby không được kích hoạt đúng lúc; kiểm tra queue health, leader/members, network và resource alarms.

### 22.3. Backpressure và head-of-line

Một SAC queue có throughput thấp hơn tốc độ publish sẽ tích lũy backlog. Publisher có thể vẫn nhận publisher confirms khi queue còn capacity, vì **broker xác nhận tiếp nhận** không phải consumer completion.

Đặt:

- Giới hạn admission ở HTTP/API hoặc upstream batch.
- Publisher confirms và giới hạn số publish in-flight.
- Transactional outbox có quota và backlog-age alert.
- Queue size/TTL/overflow và DLX theo chính sách dữ liệu, **không** cấu hình drop âm thầm message quan trọng.
- Consumer prefetch, handler timeout và số outstanding phù hợp.
- SLO business completion **theo từng key/partition**, không chỉ tổng ACK rate.

Nếu một partition hot, tăng số standby trên chính partition ấy không tăng số active consumers. Phải cải thiện throughput cho key hoặc thiết kế lại hợp đồng xử lý mà vẫn bảo toàn thứ tự.

### 22.4. Quyền tối thiểu và dữ liệu nhạy cảm

- Publisher cần quyền **write** trên exchange tương ứng; consumer cần **read** trên queue; chỉ topology owner cần quyền **configure** phù hợp.
- Không cấp quyền xóa queue cho mọi consumer chỉ để chúng tự “recover” khi khai báo không khớp.
- Tách vhost/test queues khỏi production; không gây mất quorum, xóa queue hoặc re-drive dữ liệu thật để kiểm thử.
- Không log payload nhạy cảm, access tokens, số thẻ hoặc personal data; log ID/correlation và version tối thiểu đủ để đối soát.
- `orderId`/`eventId` có thể dùng trong structured logs có kiểm soát; không đặt giá trị mỗi event thành Prometheus label cardinality vô hạn.

### 22.5. Chọn cơ chế xử lý lỗi có giới hạn

Nếu một event của key A bị poison, chặn mãi toàn bộ queue chung sẽ làm keys B/C cũng không tiến triển. Nhưng nếu cho A2 đi trước A1, có thể phá tính đúng của key A. Vì vậy cần:

1. Định nghĩa **deadline xử lý lỗi theo key** và ai được quyết định bỏ qua/compensate event.
2. Có **durable inbox/quarantine** và cơ chế reconcile với nguồn dữ liệu.
3. Chỉ cho các keys khác tiếp tục nếu mô hình phân vùng/processing cho phép, không làm mất causal order trong key lỗi.
4. Theo dõi **oldest gap age, pending keys, DLQ count và source sequence**.
5. Chỉ re-drive qua **đúng tuyến của key/consumer group**, tránh tạo duplicate ở các nhóm đã hoàn tất.

Một hệ thống ordering đáng tin cậy cần nêu rõ **lúc nào nó chờ**, **lúc nào được phép bỏ qua** và **bằng chứng nào cho phép tiến tới version tiếp theo**.

## 23. Câu hỏi ôn tập và bài tập thiết kế

1. **Single Active Consumer là gì?** Một queue SAC có ba registered consumers nghĩa là ba consumers đang cùng nhận delivery phải không?
2. Vì sao SAC khác **exclusive consumer** (`basicConsume(exclusive=true)`) và **exclusive queue**?
3. Argument nào cần đặt khi khai báo queue để bật SAC? Có thể bật chỉ bằng message header hoặc broker policy không?
4. Nếu một queue đã tồn tại không có SAC, redeclare cùng tên với `x-single-active-consumer=true` có nên được xem là migration an toàn không?
5. Ba mốc **enqueue order**, **delivery order** và **business commit order** có bắt buộc giống nhau không? Hãy đưa một ví dụ phản chứng.
6. Một queue SAC có active consumer với `prefetch=20` và 20 async workers. SAC có bảo đảm các transaction theo đúng thứ tự không?
7. Với `prefetch=1`, nếu handler ACK ngay sau `executor.submit`, có giữ được thứ tự hoàn tất nghiệp vụ không?
8. Active consumer đạt prefetch limit nhưng vẫn sống; standby consumers có tự lấy phần backlog thay active để tăng throughput không?
9. Consumer A commit DB rồi mất connection trước ACK. Khi B được chọn active, B cần làm gì với redelivery của cùng `eventId`?
10. Vì sao không được ACK delivery tag của channel A bằng channel B sau failover?
11. So sánh `basicAck(tag, false)` và `basicAck(tag, true)` khi xử lý song song.
12. Một event version 9 đến trước version 8, prefetch=1 và queue cùng chứa cả hai. Vì sao giữ 9 unacked rồi chờ 8 có thể làm deadlock?
13. Nếu retry A2 qua TTL queue trong khi A3 vẫn đi tiếp, SAC có giữ thứ tự A2 → A3 không? Cần thêm cơ chế gì?
14. `eventId` chống duplicate có tự bảo đảm version 8 được apply trước version 9 không?
15. Khi hai publishers gửi version 11 và 10 đảo thứ tự, SAC có thể sửa thứ tự enqueue từ phía producer không?
16. Một doanh nghiệp chỉ cần thứ tự theo `orderId`, không cần thứ tự toàn cục. Nêu thiết kế tăng throughput mà vẫn giữ same-key order.
17. Thay `partitionCount=4` thành `8` khi còn backlog có rủi ro gì cho cùng `orderId`?
18. Nếu một key chiếm 90% lượng công việc, tăng số standby consumers trên cùng SAC queue có giúp tăng throughput không?
19. **Consumer priority** khác **message priority** và khác SAC ở đâu? Classic/quorum SAC có cùng hành vi ưu tiên không?
20. Vì sao một Spring `@RabbitListener` container `isRunning()` mà không nhận message **vẫn có thể bình thường** với SAC?
21. Nếu Spring `AUTO` ACK và handler chuyển phần việc sang `@Async void`, khi nào broker có thể coi delivery hoàn tất?
22. RabbitMQ Management báo queue ready=0, consumer ACK rate cao nhưng DB vẫn ghi `SHIPPED → PAID`. Có thể coi ordering đạt yêu cầu không?
23. Quorum queue leader khác active consumer như thế nào?
24. Khi queue SAC có backlog dài, những metric nào giúp phân biệt **hot key**, **handler chậm**, **consumer offline** và **source sequence gap**?
25. Nếu business yêu cầu chính xác một lần cập nhật trạng thái, tại sao SAC không đủ và cần transaction/idempotency?

**Gợi ý trọng tâm:** (1) một active registration trên một queue; (2) standby registration khác độc quyền; (3) queue argument; (4) không, cần migration; (5) handler async đảo completion; (6) không; (7) không; (8) thường không; (9) dedup/commit rồi ACK bằng tag mới; (10) tag channel-scoped; (11) bulk ACK có thể xác nhận sớm; (12) version 8 chưa được deliver; (13) không, cần sequence/hold; (14) không; (15) không; (16) partition theo key + serial commit; (17) key có thể chuyển queue khi backlog còn; (18) không; (19) consumer selection khác message dequeue, queue type có khác biệt; (20) standby bình thường; (21) khi method return, trước khi task nền xong; (22) không; (23) Raft leader vs consumer registration; (24) consumer active, ready/unacked, version gaps, oldest age, handler latency; (25) cần bền vững và xử lý trùng/đảo.

## 24. Checklist triển khai production

| Câu hỏi | Điều kiện nghiệm thu |
| --- | --- |
| Đã định nghĩa thứ tự cần giữ theo toàn queue hay mỗi business key? | Có hợp đồng rõ ràng, ví dụ `orderId` + `version` |
| Có phân biệt publish/enqueue/delivery/commit/ACK order? | Có, có tracing đủ để đối chiếu |
| Queue thực sự bật `x-single-active-consumer`? | Có argument trên đúng vhost/type |
| Queue topology có owner rõ ràng? | Có, không redeclare khác arguments hoặc xóa backlog |
| Có dùng queue type/classic/quorum phù hợp? | Có, thử failover/consumer priority theo version |
| Có đúng số registrations dự kiến và một active/queue? | Có, quan sát RabbitMQ actual status |
| Standby Pod có health check đúng? | Có, không restart chỉ vì không nhận delivery |
| Active consumer prefetch/concurrency có phù hợp ordering? | Có, `prefetch=1` và đồng bộ khi cần sequential |
| Handler chỉ ACK sau commit hoặc durable handoff? | Có, không fire-and-forget rồi ACK |
| Có tránh bulk ACK `multiple=true` khi task chạy song song? | Có, hoặc coordinator chứng minh prefix hoàn thành |
| Có tránh dùng delivery tag cũ sau reconnect/failover? | Có, channel generation quản lý rõ |
| Publisher có giữ source event order theo key? | Có outbox/relay sequencing hoặc cơ chế tương đương |
| Có idempotency cho duplicate publish/redelivery? | Có `eventId` bền vững và transaction |
| Có version/conditional update để ngăn out-of-order commit? | Có, không ghi lùi business state |
| Có chính sách khi event version gap? | Có durable inbox/reconciliation hoặc hold hợp lệ |
| Retry/DLX/DLQ có giữ đúng causal rules theo key? | Có kiểm thử A2 lỗi trước A3 |
| Nếu chia partition, routing hash và count có ổn định? | Có epoch/migration plan |
| Đã đo hot key và head-of-line blocking? | Có per-partition latency/backlog |
| Có throughput/backpressure và outbox quota? | Có, tránh backlog vô hạn |
| Có monitor registered/active consumer và queue health? | Có, không chỉ process liveness |
| Có incident runbook cho `406`, thiếu quorum, retry/gap? | Có, không purge/delete dữ liệu thật |
| Có thử active failover trong lab? | Có, chứng minh redelivery/idempotency |
| Có thử async reorder và version 9 đến trước 8? | Có regression tests |
| Có bảo vệ payload/logs/quyền quản trị? | Có RBAC/TLS, không để lộ dữ liệu |
| Có đo business ordering correctness? | Có version violation rate, không chỉ ACK rate |

## 25. Tổng kết

**Single Active Consumer** giúp RabbitMQ giữ **một consumer registration active để nhận delivery từ một queue**, đồng thời cho phép các consumer khác đăng ký standby để tiếp quản khi cần. Đây là lựa chọn hữu ích cho queue cần **kiểm soát việc phân phối** và có **consumer failover** mà không tự xây một vòng leader election ở ứng dụng.

Tuy nhiên, **một active consumer không có nghĩa một business transaction tại một thời điểm**. `prefetch > 1`, thread pools, futures, ACK sớm, publisher reorder, redelivery, retry/DLX, message priority và failover đều có thể khiến **thứ tự commit** khác với thứ tự queue. Với công việc phụ thuộc thứ tự, cấu hình thận trọng là **handler đồng bộ, prefetch phù hợp, ACK sau commit**; với lưu lượng cao, chia **partition theo khóa ổn định** và bảo vệ correctness bằng **event ID, version/sequence, transaction điều kiện, durable inbox và reconciliation**.

Trước khi quyết định bật SAC, hãy hỏi **đang cần một active consumer, một thứ tự delivery hay một thứ tự nghiệp vụ?** Ba yêu cầu này khác nhau. Kiểm thử cả tình huống bình thường và các trường hợp **active consumer chết, ACK thất lạc, out-of-order source, retry TTL, hot partition và Kubernetes rolling deployment**. Hệ thống đúng phải vừa phục hồi được công việc, vừa không làm sai thứ tự trạng thái nghiệp vụ.

### Tài liệu tham khảo

- [RabbitMQ – Consumers](https://www.rabbitmq.com/docs/consumers): consumer lifecycle, Single Active Consumer, exclusive consumers và consumer priorities.
- [RabbitMQ – Queues](https://www.rabbitmq.com/docs/queues): queue properties, arguments và cách phân phối message.
- [RabbitMQ – Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): giới hạn unacknowledged deliveries và QoS.
- [RabbitMQ – Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): delivery tags, ACK/NACK, `multiple`, publisher confirms.
- [RabbitMQ – Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): quorum replication, consumer semantics và failover.
- [RabbitMQ – Priority Queues](https://www.rabbitmq.com/docs/priority): classic message priorities và giới hạn thứ tự.
- [RabbitMQ – Negative Acknowledgements](https://www.rabbitmq.com/docs/nack): requeue và negative acknowledgements.
- [RabbitMQ – Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): retry/dead-letter routing.
- [RabbitMQ Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): Java `basicConsume`, channel lifecycle, recovery và consumer ACK.
- [Spring AMQP – Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): listener containers và concurrency.
- [Spring AMQP – Listener Container Attributes](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): prefetch, acknowledgement và container configuration.
- [Spring AMQP – Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): queue/exchange/binding declarations và `RabbitAdmin`.
