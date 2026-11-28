# Thứ tự publish, enqueue, delivery và hoàn tất nghiệp vụ

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **thứ tự phát (publish order)**, **thứ tự vào queue (enqueue order)**, **thứ tự giao (delivery order)** và **thứ tự hoàn tất công việc (business completion order)** trong RabbitMQ.
- Chỉ rõ **điều kiện FIFO thực sự**: publish tuần tự trên cùng AMQP channel, thứ tự enqueue ở từng queue, delivery tới consumer, và những giới hạn do concurrency, requeue/redelivery, priority hoặc nhiều channel.
- Giải thích vì sao **publisher confirms** và **consumer acknowledgements** không tự chứng minh công việc hoàn tất theo đúng thứ tự.
- Thiết kế xử lý sự kiện có quan hệ nhân quả theo `orderId`/`aggregateId` bằng **sequence number, version, idempotency**, single active consumer, phân vùng queue và cơ chế xử lý sự kiện đến sớm/muộn.
- Phân biệt **message priority** với **consumer priority**, cũng như tác động của prefetch, classic/quorum queue và RabbitMQ 4.3 đến thứ tự giao.
- Viết và kiểm thử Java Client hoặc Spring AMQP để thấy **delivery vẫn theo FIFO nhưng completion có thể đảo thứ tự**.

## 1. Một câu chuyện: “đã publish đúng thứ tự” mà kết quả vẫn sai

Order Service thực hiện ba chuyển đổi trạng thái cho đơn hàng `ord-9001`:

| Thời điểm phát dự kiến | Sự kiện | Sequence của đơn hàng | Kết quả nghiệp vụ mong muốn |
|---|---|---:|---|
| T1 | `order.created.v1` | 1 | Tạo đơn hàng |
| T2 | `order.paid.v1` | 2 | Ghi nhận đã thanh toán |
| T3 | `order.shipped.v1` | 3 | Ghi nhận đã giao vận |

Giả sử publisher gọi `basicPublish` cho sự kiện 1, rồi 2, rồi 3. Queue Billing/Order Projection có thể nhận delivery theo thứ tự 1 → 2 → 3, nhưng nếu có ba worker chạy song song:

```text
Consumer A nhận event seq=1 → gọi DB chậm 800 ms
Consumer B nhận event seq=2 → commit sau 100 ms
Consumer C nhận event seq=3 → commit sau 200 ms

Thứ tự deliver:  1 → 2 → 3
Thứ tự COMMIT:   2 → 3 → 1
```

Nếu ứng dụng không có kiểm soát version/state transition, trạng thái cuối có thể bị ghi đè về **CREATED** sau khi đã **SHIPPED**. RabbitMQ không thể ngăn một transaction DB ở worker khác commit muộn.

**Bài học cốt lõi:** RabbitMQ cung cấp các quy tắc thứ tự ở **những ranh giới cụ thể**. Muốn đảm bảo **thứ tự nghiệp vụ**, phải thiết kế thêm ở tầng xử lý và database.

## 2. Bốn thứ tự khác nhau

```mermaid
flowchart LR
    P["Publisher<br/>publish order"] --> E{"Exchange"}
    E --> Q[("Queue<br/>enqueue order")]
    Q -->|"basic.deliver"| C["Consumer(s)<br/>delivery order"]
    C --> T["Transaction / API<br/>completion order"]
    T --> DB[("Business DB")]
    E -.->|"publisher confirm"| P
    C -.->|"consumer ACK"| Q
```

| Mốc | Định nghĩa | Bên quyết định | Điều có thể làm thứ tự khác |
|---|---|---|---|
| **Publish order** | Thứ tự các thao tác publish nhìn từ producer/channel | Ứng dụng publisher, channel, network | Nhiều publisher, thread/channel, outbox workers |
| **Enqueue order** | Thứ tự message được một queue cụ thể chấp nhận/xếp vào | Exchange routing + queue | Nhiều channel xen kẽ, message không route, queue priority |
| **Delivery order** | Thứ tự broker giao message tới consumer(s) | Queue, consumer scheduling, prefetch | Nhiều consumer, priority, requeue, redelivery |
| **Business completion order** | Thứ tự commit DB/call API/ACK theo hợp đồng ứng dụng | Worker, transaction, downstream | Job dài/ngắn, concurrency, retries, locks, crash |

### 2.1. Publish order không phải một “đồng hồ toàn cục”

Nếu **một publisher** dùng **một AMQP channel** và gửi tuần tự A, B, C, RabbitMQ đảm bảo các message đó được **enqueue trong cùng thứ tự trên từng queue đích** mà chúng được route tới. Đây là điều kiện quan trọng được mô tả trong [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues).

Nhưng nếu có hai producer hoặc hai channel:

```text
Channel P1: A1 → A2 → A3
Channel P2: B1 → B2 → B3

Một queue có thể enqueue:
  A1, B1, B2, A2, A3, B3

Hoặc một kiểu xen kẽ hợp lệ khác.
```

**Không có lời hứa rằng toàn broker sẽ xếp A1–A3 trước B1–B3** chỉ vì clock của Producer P1 ghi timestamp sớm hơn. Một thứ tự toàn cục giữa các publisher độc lập cần có **sequencer/order authority** hoặc cơ chế ứng dụng chuyên biệt.

### 2.2. Enqueue order có phạm vi từng queue

Một event có thể được exchange route tới **nhiều queue độc lập**:

```mermaid
flowchart LR
    P["Order Publisher"] --> E{"Topic exchange"}
    E --> Q1[("Billing queue")]
    E --> Q2[("Notification queue")]
    E --> Q3[("Analytics queue")]
    Q1 --> C1["Billing consumer"]
    Q2 --> C2["Notification consumer"]
    Q3 --> C3["Analytics consumer"]
```

Khi cùng một channel publish A rồi B và cả hai route vào cả ba queue, mỗi queue có thứ tự enqueue A trước B trong các điều kiện bình thường. Nhưng ba queue có **tốc độ tiêu thụ/ACK riêng**:

- Billing có thể xử lý xong B rất muộn.
- Notification có thể ACK cả hai trước khi Billing nhận A.
- Analytics có thể ngừng chạy và giữ backlog.

Không có một **thứ tự hoàn tất liên queue** được RabbitMQ tự đồng bộ.

### 2.3. Delivery order khác completion order

Với một queue không có priority và chưa có requeue, broker thường dequeue/giao theo **FIFO enqueue order**. Nhưng nếu queue có nhiều consumer, **thứ tự giao tổng** không đồng nghĩa thứ tự **mỗi consumer nhận**, càng không đồng nghĩa thứ tự **commit**.

Ví dụ:

```text
Queue:       A → B → C → D
Consumer 1:  A        C
Consumer 2:      B        D

Delivery tổng từ queue: A, B, C, D (FIFO)
Consumer 1 nhận:        A, C
Consumer 2 nhận:        B, D
Thứ tự hoàn tất có thể: B, D, A, C
```

Mỗi consumer chỉ thấy **phân tập** delivery được phân phối cho mình. Việc thấy consumer 2 hoàn tất B trước A của consumer 1 không có nghĩa broker đã enqueue sai.

### 2.4. “ACK sau” khác “commit sau”

Một callback có thể:

1. Nhận event B.
2. Ghi DB và commit.
3. Gửi `basicAck`.

Trong khi callback A đã nhận trước nhưng đang bị block. **Thứ tự ACK có thể phản ánh completion ở ứng dụng**, nhưng ngay cả ACK cũng không phải proof cho mọi tác dụng phụ ngoài DB đã hoàn tất. Nếu code ACK trước commit, thứ tự ACK còn có thể **không liên quan đến kết quả đúng**.

## 3. Điều kiện FIFO nên diễn đạt như thế nào?

RabbitMQ mô tả queue là một tập hợp có thứ tự và **cố gắng giữ FIFO** trong các điều kiện phù hợp. Cách phát biểu an toàn cho bài thực hành AMQP 0-9-1:

> Nếu A rồi B được publish tuần tự trên cùng một channel, và cả hai đều được route tới cùng một queue bình thường, thì queue đó enqueue A trước B. Với một consumer hoạt động tuần tự, không priority, không requeue/redelivery chen vào, các lần giao đầu có thể được quan sát theo FIFO A rồi B. Điều đó **chưa chứng minh** nghiệp vụ hoàn tất theo cùng thứ tự nếu ứng dụng tự xử lý bất đồng bộ.

### 3.1. Những giả định cần công khai

- Exchange tồn tại, binding khớp và **cả hai message thực sự đến cùng queue**.
- Producer gửi **tuần tự trên một channel**, không publish từ nhiều thread thiếu đồng bộ hoặc nhiều channel.
- Queue không bật **message priority** làm thay đổi thứ tự delivery.
- Không có consumer khác **requeue** message hoặc channel khác làm redelivery chen vào.
- Bài đo tách rõ **lần giao đầu** và **delivery lại**.
- Nếu muốn giữ **thứ tự hoàn tất**, consumer không để các job cùng khóa nghiệp vụ commit ngoài thứ tự.

### 3.2. Những điều kiện làm thay đổi kết quả quan sát

| Tình huống | Publish | Enqueue | Delivery | Completion |
|---|---|---|---|---|
| Một channel, một queue, một consumer đồng bộ, prefetch=1 | A→B→C | A→B→C | A→B→C | Thường A→B→C nếu ACK sau commit |
| Một channel, nhiều consumer | A→B→C | A→B→C | Phân phối giữa consumers | Có thể C→B→A |
| Hai publisher channels | Hai chuỗi riêng | Xen kẽ giữa hai chuỗi | Theo thứ tự queue đã hình thành | Có thể đảo tiếp |
| Một message bị NACK/requeue | Không đổi publish ban đầu | Thứ tự queue chịu ảnh hưởng tái xếp | Có thể redeliver không như lần đầu | Retry có thể hoàn tất sau message mới |
| Priority queue | A→B→C | Queue chấp nhận publish | Ưu tiên có thể vượt FIFO | Vẫn phụ thuộc worker |
| Một consumer nhưng xử lý bất đồng bộ theo thread pool | A→B→C | A→B→C | Callback có thể nhận FIFO | Worker commit ngoài thứ tự |
| Single Active Consumer + callback tuần tự | A→B→C | A→B→C | Một consumer active nhận | Dễ giữ thứ tự hơn, vẫn phải xử lý retry/failure |

**Cảnh báo:** “Một consumer” không tự động nghĩa “một công việc nghiệp vụ đang chạy”. Nếu callback chỉ submit sang executor rồi trả về, nhiều job vẫn có thể chạy/commit song song. Muốn xử lý tuần tự, phải giữ **một pipeline thực thi tuần tự và ACK sau hoàn tất**.

## 4. Publisher: một channel, nhiều channel và kết quả confirms

### 4.1. Gửi tuần tự trên cùng channel

```java
channel.confirmSelect();

for (int sequence = 1; sequence <= 5; sequence++) {
    String eventId = "evt-" + sequence;
    byte[] body = buildJson(eventId, sequence);
    channel.basicPublish(
            "lab.ordering.events",
            "order.changed",
            true, // mandatory
            propertiesFor(eventId),
            body);
}

channel.waitForConfirmsOrDie(10_000);
```

Ở đây `buildJson` và `propertiesFor` là helper minh họa, được triển khai đầy đủ ở lab Java phía sau. Điều kiện chính là **một channel, một luồng publish có thứ tự**. `waitForConfirmsOrDie` không thay đổi thứ tự enqueue mà chỉ cung cấp bằng chứng broker đã nhận trách nhiệm theo confirms.

### 4.2. Publisher confirms không phải “bộ sắp xếp thứ tự”

Trong confirm mode, broker gửi `basic.ack` hoặc `basic.nack` cho publisher với **publish sequence number** và `multiple`. Confirm callbacks có thể không đến đúng thứ tự từng lần publish, đặc biệt khi queue/persistence khác nhau.

```text
Publish seqNo 10: event A
Publish seqNo 11: event B
Publish seqNo 12: event C

Confirm ACK(12, multiple=false) có thể được quan sát
trước khi một ACK riêng cho seqNo 10.
```

**Không dùng thứ tự callback confirms để quyết định thứ tự nghiệp vụ.** Tương quan xác nhận theo `publishSeqNo` thuộc **publisher channel**, lưu event ID và xử lý ACK/NACK/timeout độc lập.

### 4.3. Nhiều producer hoặc outbox workers

Nếu Order Service có hai instance publish cùng `orderId` từ hai channel, không có thứ tự tổng tự nhiên:

```text
Instance A phát order.updated seq=2
Instance B phát order.updated seq=3

Broker nhận seq=3 trước seq=2 là điều có thể xảy ra,
kể cả nếu seq=2 có createdAt sớm hơn.
```

Để giữ thứ tự theo `orderId`:

- Áp dụng **transactional outbox có sequence/version thuộc aggregate**.
- Cho mỗi partition/key có **một cơ chế quyết định thứ tự publish** (sequencer/serializing worker).
- Consumer so sánh **version/expected sequence** trước khi cập nhật state.
- Nếu kết quả publish chưa rõ rồi retry, chấp nhận **duplicate**, dùng idempotency và quy trình gap resolution.

Nếu chỉ đặt `createdAt` theo clock của từng instance, clock skew và race transaction có thể khiến timestamp không phản ánh thứ tự nhân quả. Một **sequence monotonic do nguồn trạng thái có thẩm quyền cấp** thường đáng tin cậy hơn.

### 4.4. Mandatory return và missing bindings

Publish A, B trên một channel không có nghĩa **cả hai queue nhận đủ**. Nếu routing key của B không khớp binding Billing, B có thể không được enqueue vào queue Billing dù broker đã xử lý publish.

Với `mandatory=true`, `basic.return` giúp phát hiện lần publish **không route đến queue nào** theo cơ chế áp dụng, nhưng không phát hiện **thiếu một queue mong đợi** khi vẫn có queue khác nhận.

Để kiểm tra thứ tự A→B ở Billing, cần **xác thực cả topology/binding và luồng sự kiện Billing**, không chỉ đếm publisher confirm ACK.

## 5. Enqueue: exchange, bindings và thứ tự riêng từng queue

Exchange **định tuyến** message, không phải một cơ sở dữ liệu transaction của tất cả consumer groups. Với topic exchange, một publish có thể đi tới nhiều queue; với direct exchange và routing key, message đến những queue có binding phù hợp.

### 5.1. Một event vào hai queue khác nhau

```text
Publisher một channel:
  A(seq=1) → B(seq=2) → C(seq=3)

Exchange lab.ordering.events:
  Binding queue Billing      : order.changed
  Binding queue Audit        : order.changed

Billing queue: A → B → C
Audit queue  : A → B → C
```

Khi hai queue nhận cả A, B, C và không có tính năng ưu tiên/requeue ảnh hưởng, **enqueue order trên từng queue** phản ánh thứ tự publisher channel. Nhưng thứ tự **drain/consume/commit** của hai queue hoàn toàn độc lập.

### 5.2. Không phải mọi sự kiện đều vào mọi queue

```text
Publisher:
  A(order.created), B(order.paid), C(order.shipped)

Billing binding:      order.created, order.paid
Shipping binding:     order.paid, order.shipped

Billing queue:        A, B
Shipping queue:          B, C
```

Không tồn tại một chuỗi `A,B,C` đầy đủ ở mỗi queue nếu binding chỉ định tuyến một phần. Nếu một bài toán yêu cầu **mỗi service nhận đủ toàn bộ thay đổi**, cần binding rõ và kiểm thử topology phù hợp.

### 5.3. Delay, TTL, DLX và retry tạo những luồng thứ tự khác

Một message bị reject rồi đi qua retry queue với TTL có thể quay lại queue gốc **sau** những message được publish mới.

```text
Main queue nhận:  A → B → C
Consumer xử lý A thành công.
B lỗi transient → gửi sang retry sau 30 giây.
Consumer xử lý C trước.
Sau 30 giây B quay lại.

Completion: A → C → B
```

Đây có thể là hành vi hợp lệ khi thiết kế retry, nhưng **không thể dùng để bảo đảm strict business order** nếu B là điều kiện tiên quyết của C. Muốn giữ quan hệ nhân quả, consumer phải **giữ C chờ/đưa vào buffer** hoặc dùng pipeline phân vùng tuần tự theo khóa.

### 5.4. Queue không phải nhật ký lịch sử vô hạn

Queue có retention/TTL, max-length, DLX, delete/purge và các cơ chế xử lý backlog. Consumer group mới tạo **không tự nhận lại các message đã được các queue cũ ACK**. Nếu bài toán cần phát lại và kiểm tra thứ tự theo lịch sử lâu dài, cân nhắc **RabbitMQ Streams** hoặc event store ngoài broker với chính sách retention/offset được thiết kế.

## 6. Delivery: competing consumers và prefetch

Một queue có thể có nhiều consumer đang hoạt động (competing consumers). RabbitMQ phân phối delivery trong phạm vi QoS/prefetch, nhưng **các consumer không cùng nhận một message** chỉ vì cùng đăng ký queue.

### 6.1. Hai consumer, công việc khác thời lượng

```mermaid
sequenceDiagram
    participant Q as Queue
    participant A as Consumer A (slow)
    participant B as Consumer B (fast)
    participant DB as Business DB
    Q-->>A: delivery seq=1
    Q-->>B: delivery seq=2
    B->>DB: COMMIT seq=2
    B->>Q: basic.ack(tag trên channel B)
    Q-->>B: delivery seq=3
    B->>DB: COMMIT seq=3
    B->>Q: basic.ack(tag tiếp theo trên channel B)
    A->>DB: COMMIT seq=1
    A->>Q: basic.ack(tag trên channel A)
```

**Các con số delivery tag trong sơ đồ chỉ minh họa** (mỗi channel có dãy tag riêng); không nên giả định seq của message bằng delivery tag. Sơ đồ mô tả **completion 2 → 3 → 1** ngay cả khi queue đã giao 1 → 2 → 3.

### 6.2. Prefetch ảnh hưởng số message đang ở worker

Với hai consumer mỗi bên `prefetch=10`, có thể có khoảng 20 delivery unacked. Một consumer xử lý chậm có thể giữ nhiều message chưa hoàn tất. Prefetch cao **không đảm bảo FIFO completion**; nó thường làm tăng số công việc có thể đang xử lý hoặc chờ ở phía client.

```java
channel.basicQos(1); // Một outstanding delivery trên consumer này.
channel.basicConsume(
        "lab.ordering.fifo", false,
        onDelivery, onCancel);
```

`prefetch=1` giúp giữ một công việc in-flight trên mỗi consumer nhưng **nếu queue có hai consumer**, vẫn có hai công việc chạy đồng thời. Để tuần tự cho toàn queue, cần **một consumer active** (hoặc cơ chế Single Active Consumer) **và xử lý tuần tự bên trong consumer**.

### 6.3. Consumer priority không phải message priority

RabbitMQ hỗ trợ **consumer priority**: một consumer priority cao có thể được chọn nhận delivery trước consumer thấp khi nó sẵn sàng; consumer priority thấp chỉ được dùng khi nhóm cao bị block, ví dụ đã đầy prefetch. Đây là **ưu tiên chọn người nhận**, không phải ưu tiên sắp xếp message.

Ví dụ đăng ký consumer priority bằng arguments:

```java
Map<String, Object> args = new HashMap<>();
args.put("x-priority", 10); // Consumer priority.

channel.basicConsume(
        "lab.ordering.queue",
        false,
        "worker-primary",
        false, false,
        args,
        deliverCallback,
        cancelCallback);
```

Đây là **minh họa overload Java Client**; cần import các kiểu `Map`/`HashMap` và xử lý lifecycle thực tế. Không nhầm `x-priority` của consumer registration với `basic.properties.priority` do publisher gắn vào từng message.

### 6.4. Ngay cả một consumer cũng có thể commit sai thứ tự

Ví dụ một callback nhận seq 1, 2, 3 đúng thứ tự, rồi submit cho executor:

```java
executor.submit(() -> process(event1)); // 800 ms
executor.submit(() -> process(event2)); // 100 ms
executor.submit(() -> process(event3)); // 200 ms
```

Nếu executor có ba worker, **kết quả commit có thể 2 → 3 → 1**. Một consumer ở RabbitMQ không tự bảo đảm thứ tự hoàn tất bên trong application.

### 6.5. ACK không phải thứ tự nghiệp vụ

Consumer ACK nghĩa broker có thể hoàn tất **delivery trên queue đó**. Trong ứng dụng chuẩn, ACK nên xảy ra **sau khi xử lý thành công hoặc xác định event đã được xử lý idempotently**.

Tuy nhiên:

- ACK có thể xảy ra sau DB commit với độ trễ network.
- Một consumer khác có thể ACK delivery được giao muộn hơn trước.
- Nếu ứng dụng ACK trước commit, thứ tự ACK không phản ánh dữ liệu đúng.
- Sau khi commit nhưng trước ACK, connection có thể đứt và message được **redeliver**.

Vì thế không dùng thứ tự ACK để đồng bộ các database hoặc làm một “total order ledger”.

## 7. Requeue và redelivery: điều kiện FIFO bị phá vỡ ở đâu?

RabbitMQ có thể đưa message chưa được ACK về trạng thái sẵn sàng khi:

- Consumer gọi `basicNack(deliveryTag,false,true)`.
- Consumer gọi `basicReject(deliveryTag,true)`.
- Channel/connection đóng khi còn unacked.
- Consumer/cấu hình phục hồi làm message được giao lại theo chính sách.

### 7.1. Một vòng đời redelivery

```text
Queue có A, B, C.
Consumer A nhận A nhưng transaction lỗi tạm thời.
Consumer B nhận B, C và commit nhanh.
Consumer A NACK A với requeue=true.
A được broker đưa lại queue và có thể được giao lại.

Thứ tự completion: B, C, A (hoặc một biến thể khác).
```

RabbitMQ cố gắng đưa message về vị trí ban đầu trong queue **khi có thể**; khi nhiều consumer cùng ACK/requeue đồng thời, nó có thể được đặt gần đầu queue. Dù vậy, **thứ tự quan sát của từng consumer** và thứ tự hoàn tất không được đảm bảo như lần giao đầu.

**Không diễn giải “requeue luôn thêm vào cuối queue” như một quy tắc chung** của RabbitMQ hiện đại. Vị trí thực tế phụ thuộc cơ chế và trạng thái queue.

### 7.2. Cờ `redeliver`

Java Client cung cấp:

```java
boolean redelivered = delivery.getEnvelope().isRedeliver();
```

`redelivered=true` cho biết broker đang phát lại delivery theo cơ chế AMQP, nhưng **không phải số lần xử lý nghiệp vụ**. Nếu publisher tự gửi lại cùng `eventId` do confirm timeout, bản publish mới có thể được giao lần đầu với `redelivered=false` dù business event đã từng được xử lý.

Do đó deduplication phải dùng **`eventId`/`aggregateId`/version** và dữ liệu bền vững, không dựa riêng vào cờ redelivery.

### 7.3. Requeue tức thì có thể tạo vòng lặp nóng

```java
channel.basicNack(tag, false, true); // Có thể giao lại gần như ngay.
```

Khi lỗi cố định (JSON sai, schema không hỗ trợ), consumer cứ NACK/requeue có thể khiến những message khác chờ lâu và phá tiến độ xử lý. Khi lỗi tạm thời, cần **retry giới hạn, backoff, DLX/parking và quy trình replay**.

Nhưng nếu event C **phụ thuộc** event B, chuyển B sang retry sau 30 giây rồi xử lý C ngay có thể gây sai nghiệp vụ. Phải chọn **chiến lược gap/order resolution**, không chỉ cấu hình retry queue.

### 7.4. Với quorum queue, delivery limit cũng tác động

RabbitMQ quorum queues có thể cấu hình **delivery limit** để tránh message bị retry mãi. Tài liệu RabbitMQ hiện hành còn khuyến nghị đặt delivery limit phù hợp khi cần quản lý requeue/ordering. Một message vượt limit có thể bị dead-letter hoặc loại theo cấu hình.

**Không thể suy từ “quorum queue” rằng mọi lần retry luôn giữ strict completion order.** Nếu consumer xử lý song song, nếu message vào DLQ hoặc consumer cố ý nhảy qua gap, nghiệp vụ vẫn có thể hoàn tất ngoài thứ tự.

## 8. Message priority: thay đổi thứ tự delivery có chủ đích

Trong một queue bình thường, FIFO là kỳ vọng cơ bản. **Priority queue** thay đổi quy tắc này để ưu tiên một số message.

### 8.1. Classic queue với `x-max-priority`

Với **classic queue** được khai báo hỗ trợ priority:

```java
Map<String, Object> args = new HashMap<>();
args.put("x-max-priority", 3);
channel.queueDeclare(
        "lab.ordering.priority.classic",
        true, false, false, args);
```

Publisher gắn:

```java
AMQP.BasicProperties properties =
        new AMQP.BasicProperties.Builder()
                .messageId("evt-priority-high")
                .priority(3)
                .deliveryMode(2)
                .build();
```

Khi high-priority message còn **ready**, nó có thể được giao trước message low-priority đã vào queue trước. Nhưng nếu low-priority message đã được giao và nằm unacked ở consumer, priority **không giật lại delivery** đang xử lý.

**Lưu ý hiệu năng:** classic priority queue cần tài nguyên cho nhiều mức ưu tiên; tài liệu RabbitMQ khuyến nghị **ít mức ưu tiên**, thường 2–4, thay vì tạo hàng trăm mức.

### 8.2. Quorum queue và thay đổi ở RabbitMQ 4.3

Theo [RabbitMQ — Priority Support](https://www.rabbitmq.com/docs/priority):

- RabbitMQ **4.3 trở đi** hỗ trợ **32 mức priority chặt chẽ 0–31** trên quorum queues.
- Với quorum queue, priority được hỗ trợ **mặc định**, không khai báo `x-max-priority`; thuộc tính này dành cho classic queue.
- Priority ngoài khoảng 0–31 được giới hạn về biên theo cơ chế broker.
- Message quorum không gắn priority được xử lý như **priority 4**; classic queue thường mặc định như priority 0.
- Các phiên bản **quorum 4.0–4.2** dùng hai nhóm priority (normal/high) với phân phối tương đối, **không phải** strict 32 mức.

Đây là điểm phụ thuộc phiên bản cần kiểm tra khi nâng cấp: **cùng một chuỗi publish** có thể được giao khác sau khi thay queue type hoặc nâng RabbitMQ.

### 8.3. Priority có thể làm “vượt hàng”

```text
Enqueue:
  A(priority=1)
  B(priority=1)
  C(priority=3)

Khi cả ba đang READY và consumer bắt đầu nhận:
  C có thể được giao trước A, B.

Nhưng nếu A đã được giao trước khi C xuất hiện:
  C không tự thu hồi A khỏi consumer.
```

Quorum queues từ 4.3 dùng strict priority, vì vậy **luồng high-priority liên tục** có thể làm low-priority chờ rất lâu; khi cần tài nguyên tối thiểu cho từng nhóm, cân nhắc **queue riêng theo lớp ưu tiên** và scheduler/quota thay vì chỉ một queue strict priority.

### 8.4. Priority không phải thứ tự nhân quả

Nếu `order.shipped(seq=3)` có priority cao hơn `order.paid(seq=2)`, queue có thể giao `seq=3` trước `seq=2`. Đó là **mâu thuẫn** với nghiệp vụ nếu SHIPPING phải diễn ra sau PAYMENT.

**Quy tắc thiết kế:** không dùng message priority để thay thế sequence/version cho sự kiện có phụ thuộc nhân quả. Chỉ dùng priority khi việc vượt hàng là **hợp lệ về nghiệp vụ**, ví dụ thumbnail khẩn cấp so với thumbnail batch không liên quan.

## 9. Single Active Consumer: giảm độ phức tạp khi cần xử lý tuần tự

RabbitMQ hỗ trợ **Single Active Consumer (SAC)** cho classic và quorum queues. Một queue có thể có nhiều consumer đã đăng ký để dự phòng, nhưng tại một thời điểm chỉ **một consumer active** được broker chọn nhận delivery. Nếu consumer active không còn, consumer chờ có thể được chọn thay thế.

### 9.1. Topology có SAC

```mermaid
flowchart LR
    P["Publisher"] --> E{"Exchange"}
    E --> Q[("Queue<br/>x-single-active-consumer=true")]
    Q -->|"chỉ một active"| A["Consumer A<br/>ACTIVE"]
    Q -.->|"chờ failover"| B["Consumer B<br/>STANDBY"]
    Q -.->|"chờ failover"| C["Consumer C<br/>STANDBY"]
```

Khai báo bằng **queue argument tại thời điểm tạo queue**:

```java
Map<String, Object> arguments = new HashMap<>();
arguments.put("x-single-active-consumer", true);

channel.queueDeclare(
        "lab.ordering.fifo",
        true, false, false,
        arguments);
```

**Không đổi** queue đã tồn tại từ SAC=false sang SAC=true bằng cách redeclare khác arguments: RabbitMQ có thể trả `PRECONDITION_FAILED`. Tài liệu RabbitMQ chỉ rõ SAC được bật khi **declare queue**, không phải một policy có thể tùy tiện đảo ở runtime.

### 9.2. SAC không tự động bảo đảm completion order

Để giữ thứ tự nghiệp vụ với SAC, ứng dụng còn cần:

1. Consumer active xử lý **tuần tự**, không đẩy nhiều job cùng `orderId` vào worker pool song song.
2. Dùng `basicQos(1)` hoặc giới hạn in-flight phù hợp nếu strict sequential workflow là yêu cầu.
3. Commit transaction rồi mới `basicAck`; không ACK ngay sau khi chỉ đẩy job sang executor.
4. Với failover và requeue/redelivery, vẫn phải **kiểm tra sequence/version, duplicate**.
5. Không dùng message priority làm vượt thứ tự những sự kiện có quan hệ nhân quả.

Nếu active consumer nhận seq 1, 2, 3 với prefetch=10 rồi xử lý cả ba qua executor song song, SAC **chỉ giới hạn số consumer nhận**, không cấm application commit 3 trước 1.

### 9.3. SAC khác exclusive consumer

Một `exclusive` consumer có cơ chế giới hạn đăng ký khác SAC. SAC được thiết kế để có **standby consumers** và failover ở broker; với quorum queue, RabbitMQ bỏ qua exclusive flag của `basic.consume` nên dùng SAC khi muốn chế độ một consumer active.

### 9.4. SAC khi consumer chết

Nếu active consumer chết khi còn message unacked, broker có thể requeue/redeliver các delivery đó khi consumer khác được promote. Trạng thái nghiệp vụ đã commit trước khi ACK có thể bị xử lý lại.

**SAC là một phần của giải pháp ordering/availability, không phải exactly-once business effect.** Cần idempotency và xử lý gap trong DB như các phần sau.

### 9.5. Một active consumer có thể tạo bottleneck

Nếu một queue chỉ có một active consumer và mỗi transaction mất 500 ms, throughput thực tế có thể gần 2 job/giây khi xử lý tuần tự, dù có 10 standby consumers. Để scale nhưng giữ thứ tự **theo aggregate**, nên **phân vùng** các aggregate độc lập sang nhiều queue, mỗi queue có một active consumer.

## 10. Giữ thứ tự theo `orderId`, không nhất thiết theo toàn hệ thống

Trong nhiều nghiệp vụ, ta không cần một **total order toàn cục** giữa mọi đơn hàng. Ta chỉ cần:

```text
Order A: A1 → A2 → A3
Order B: B1 → B2 → B3

Hợp lệ:
  A1, B1, B2, A2, A3, B3

Không hợp lệ:
  A2 trước A1 (đối với Order A)
  B3 trước B2 (đối với Order B)
```

Đây là **per-key/aggregate ordering**. Nó cho phép tăng concurrency giữa những khóa độc lập trong khi vẫn bảo vệ quan hệ nhân quả trong từng khóa.

### 10.1. Phân vùng cố định theo khóa nghiệp vụ

Ví dụ chia thành bốn queue:

```text
Partition count = 4

partition = stableHash(orderId) mod 4

orderId=ord-9001 → partition 2
orderId=ord-9002 → partition 0
orderId=ord-9003 → partition 2
```

Những số partition ở trên **chỉ minh họa**; kết quả thực tế phụ thuộc hàm hash.

```mermaid
flowchart LR
    P["Publisher + stable key routing"] --> E{"Routing / partition logic"}
    E --> Q0[("order.partition.0")]
    E --> Q1[("order.partition.1")]
    E --> Q2[("order.partition.2")]
    E --> Q3[("order.partition.3")]
    Q0 --> C0["SAC / sequential worker 0"]
    Q1 --> C1["SAC / sequential worker 1"]
    Q2 --> C2["SAC / sequential worker 2"]
    Q3 --> C3["SAC / sequential worker 3"]
```

**Điều kiện:** tất cả sự kiện của **cùng `orderId`** phải tới **cùng partition** trong suốt giai đoạn liên quan, và publisher phải phát chúng theo đúng sequence hoặc consumer phải kiểm soát gap.

### 10.2. Dùng deterministic routing key

Với direct exchange có bốn binding:

```text
Routing key partition.0 → Queue order.partition.0
Routing key partition.1 → Queue order.partition.1
Routing key partition.2 → Queue order.partition.2
Routing key partition.3 → Queue order.partition.3
```

Publisher tính partition theo `orderId`, không theo `eventId` (vì mỗi event của cùng order có ID khác nhau):

```java
int partition = Math.floorMod(orderId.hashCode(), 4);
String routingKey = "partition." + partition;

channel.basicPublish(
        "lab.ordering.partitions",
        routingKey,
        true,
        properties,
        body);
```

`String.hashCode()` là hàm ổn định theo nội dung chuỗi trong Java nhưng **không nên coi nó là chuẩn cross-language** cho mọi hệ thống. Nếu nhiều ngôn ngữ cùng publish, dùng **một thuật toán hash được quy định tường minh** (và test vectors) hoặc cung cấp partition ID qua contract.

### 10.3. Plugin hash exchange và hạn chế vận hành

RabbitMQ có các cơ chế/plugin exchange phục vụ **hash routing** khi được bật trong môi trường phù hợp (ví dụ family consistent/modulus hash exchange). Chúng có thể giảm logic phân vùng phía publisher, nhưng **không thay thế** việc quản lý số partition, chuyển mapping khi scale và kiểm tra sequence nghiệp vụ.

Nếu dùng plugin, xác minh broker có cài/bật đúng plugin trong cluster trước khi thiết kế hoặc triển khai; không giả định mọi broker đều có sẵn.

### 10.4. Thay đổi số partition cần migration

Nếu đổi từ 4 thành 8 partition bằng phép `hash(key) mod N`, **nhiều orderId sẽ chuyển queue**. Khi đó event cũ của một order còn ở partition cũ có thể chưa xử lý, trong khi event mới đã đến partition mới.

Các chiến lược phù hợp:

- Dừng/giảm publish, drain các partition cũ cho những key bị chuyển rồi bật mapping mới.
- Dùng routing/epoch version và kiểm soát quá trình chuyển.
- Có sequence validation/buffering trong DB để phát hiện event đến sai thứ tự sau migration.
- Tài liệu hóa số partition và thuật toán hash như một phần **hợp đồng vận hành**, không phải tham số tùy tiện thay đổi.

### 10.5. “Một queue mỗi order” thường không hiệu quả

Tạo hàng triệu queue cho hàng triệu `orderId` có thể gây chi phí metadata, connection, quản trị và scheduling lớn. Phân vùng thành số queue **hữu hạn** thường thực tế hơn. Chọn số partition theo throughput, độ lệch phân phối (hot keys), memory và khả năng vận hành.

## 11. Thiết kế hợp đồng sự kiện có sequence/version

Để xử lý tin cậy khi có duplicate, gap và delivery lệch thứ tự, event nên có **định danh và sequence ổn định do nguồn sự thật cấp**:

```json
{
  "eventId": "evt-order-9001-003",
  "eventType": "order.shipped.v1",
  "aggregateType": "Order",
  "aggregateId": "ord-9001",
  "sequence": 3,
  "schemaVersion": 1,
  "occurredAt": "2026-11-28T08:10:00Z",
  "payload": {
    "status": "SHIPPED"
  }
}
```

| Field | Mục đích | Lưu ý |
|---|---|---|
| `eventId` | Nhận dạng **cùng một event** qua retry/republish | Không đổi ID khi thử gửi lại |
| `aggregateId` | Nhóm sự kiện có thứ tự tương đối | Nên dùng khóa nghiệp vụ bền vững |
| `sequence` | Thứ tự nhân quả **trên một aggregate** | Nguồn dữ liệu có thẩm quyền cấp tăng đơn điệu |
| `schemaVersion` | Xác định hợp đồng decode/validate | Không đồng nghĩa sequence nghiệp vụ |
| `occurredAt` | Tracing, audit, timeline | Clock giữa instance có thể lệch |
| `payload.status` | Dữ liệu ứng dụng | Cần kiểm tra state transitions |

**Không dùng** `deliveryTag`, publish confirm sequence number hoặc timestamp client thay cho `aggregate.sequence`.

### 11.1. Cấp sequence ở nguồn thế nào?

Một cách dùng optimistic locking trong database Order Service:

```sql
UPDATE orders
SET version = version + 1,
    status = :next_status
WHERE order_id = :order_id
  AND version = :expected_version;
```

Nếu số row update là 1, event tương ứng có `sequence=expected_version+1`. Nếu update 0 row, transaction phải xử lý conflict/đọc lại trạng thái; **không tự tăng số sequence ở memory và publish song song**.

Trong cùng transaction, lưu event vào **transactional outbox**; worker publish theo sequence của aggregate, và consumer vẫn xác minh sequence.

### 11.2. Sequence không cần liên tục toàn cục

`orderId=ord-9001` có thể nhận sequence 1, 2, 3. `ord-9002` có sequence 1, 2. Không cần `seq=1..N` chung cho mọi đơn hàng. Cấp một sequence toàn cục thường gây coordination/bottleneck mà nghiệp vụ không yêu cầu.

## 12. Ba chiến lược khi event tới không đúng thứ tự

### 12.1. Chiến lược A — xử lý tuần tự theo khóa, không cho vượt

Với event có quan hệ nhân quả nghiêm ngặt:

```text
expectedSeq(orderId) = 2
Nhận seq=2 → apply, commit, expectedSeq=3
Nhận seq=3 → apply, commit, expectedSeq=4
```

Nếu nhận seq=3 trước seq=2, consumer **chưa áp dụng seq=3**. Nó phải giữ ở trạng thái chờ bền vững hoặc theo một chính sách retry phù hợp. Đây là lựa chọn tốt cho state transitions không giao hoán (thu tiền, hủy đơn, phát hành hóa đơn).

### 12.2. Chiến lược B — snapshot version, lấy phiên bản mới nhất

Nếu mỗi event là **snapshot đầy đủ của trạng thái hiện tại**, ví dụ:

```json
{
  "aggregateId": "product-01",
  "version": 15,
  "name": "Product X",
  "priceVnd": 125000
}
```

Consumer có thể áp dụng **version lớn hơn** và bỏ snapshot stale:

```sql
INSERT INTO product_projections (product_id, version, name, price_vnd)
VALUES (:product_id, :version, :name, :price_vnd)
ON CONFLICT (product_id) DO UPDATE
SET version = EXCLUDED.version,
    name = EXCLUDED.name,
    price_vnd = EXCLUDED.price_vnd
WHERE product_projections.version < EXCLUDED.version;
```

Nếu version 15 đến trước version 14, phiên bản 14 có thể được **bỏ qua an toàn chỉ khi bản 15 chứa toàn bộ trạng thái cần thiết**. Không áp dụng logic này cho delta dạng “trừ tồn kho 1” hoặc “thu thêm 50.000đ”, vì bỏ seq=14 sẽ mất một thay đổi cần thiết.

### 12.3. Chiến lược C — buffer/gap detection bền vững

Nếu phải xử lý đủ mọi delta theo sequence nhưng delivery có thể đến lệch:

```text
DB lastAppliedSeq(orderId)=1
Nhận seq=3 → lưu PENDING(seq=3), ACK sau khi lưu bền vững
Nhận seq=2 → apply seq=2
Đọc PENDING(seq=3) → apply seq=3
DB lastAppliedSeq=3
```

**ACK seq=3 sau khi buffer bền vững không có nghĩa nghiệp vụ seq=3 đã áp dụng.** Lúc đó trách nhiệm lưu/khôi phục đã chuyển sang **pending event store** của ứng dụng. Cần monitoring gap, worker drain, retry và SLA.

Nếu chỉ giữ seq=3 trong **RAM** rồi ACK, process crash có thể làm mất event. Buffer để ACK sớm chỉ được coi là an toàn khi có **lưu trữ bền vững, transaction và quy trình áp dụng lại**.

### 12.4. Bảng quyết định

| Tình huống | Nên chọn |
|---|---|
| Order state transitions, seq phải đủ | Tuần tự theo key + gap buffer hoặc retry có chặn đúng |
 Full-state snapshot cập nhật search index | Versioned upsert, bỏ snapshot cũ |
 Email gửi một lần theo event | Dedupe theo event ID; có thể không cần total order |
 Event audit cần lịch sử đầy đủ | Event log/stream + sequence/offset và retention |
 Nhiều đơn hàng độc lập cần scale | Hash partition theo aggregate + SAC/tuần tự trong partition |
 Ưu tiên công việc độc lập không có causal dependencies | Priority queue hoặc queue theo lớp SLA |

**Không áp dụng một chính sách duy nhất cho mọi event.** Phân biệt **delta cần mọi bước**, **snapshot ghi đè được**, **side effect idempotent** và **event không phụ thuộc** trước khi thiết kế queue.

## 13. Lab Java Client — cùng publish order nhưng hai queue hoàn tất khác nhau

Lab này xuất bản **12 sự kiện có thứ tự** trên **một channel** đến direct exchange. Cả hai queue nhận cùng chuỗi:

- `lab.ordering.fifo`: cấu hình **Single Active Consumer**, chạy với `prefetch=1` và một callback xử lý tuần tự.
- `lab.ordering.concurrent`: queue thông thường, có **hai consumer cạnh tranh** trên hai channel/connection độc lập, xử lý nhanh chậm khác nhau.

```mermaid
flowchart LR
    P["Publisher<br/>seq 1..12 một channel"] --> E{"Direct exchange<br/>order.changed"}
    E --> F[("lab.ordering.fifo<br/>SAC")]
    E --> C[("lab.ordering.concurrent")]
    F --> FW["FIFO worker<br/>prefetch=1"]
    C --> A["Consumer A"]
    C --> B["Consumer B"]
    A --> L["Completion logs"]
    B --> L
    FW --> L
```

**Kết quả cần hiểu:** queue có thể cùng enqueue theo thứ tự 1..12, nhưng những worker trên queue `concurrent` có thể hoàn tất ngoài thứ tự vì nhiều consumer. Đây là lab **quan sát hành vi**, không phải chứng minh một scheduling cụ thể luôn xuất hiện trong mọi lần chạy.

### 13.1. Môi trường thực hành

- Java 17+, dependency `com.rabbitmq:amqp-client` và `com.fasterxml.jackson.core:jackson-databind`.
- RabbitMQ ở `localhost:5672`, vhost `rabbitmq_lab`.
- Tài khoản `lab_student` được cấp quyền phù hợp trên các tài nguyên `lab.ordering.*`.
- Mật khẩu lấy từ biến môi trường `RABBITMQ_PASSWORD`; không commit mật khẩu vào repository.
- Chỉ dùng **vhost lab cô lập**, không purge/xóa queue production.

Lab tạo queue bằng `queueDeclare`. Nếu đã có queue cùng tên nhưng arguments không tương đương, RabbitMQ có thể báo `PRECONDITION_FAILED`; hãy dùng **tên lab mới** hoặc kế hoạch migration thay vì tùy tiện xóa dữ liệu.

### 13.2. Publisher: tạo topology và gửi seq 1..12

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.atomic.AtomicInteger;

public class OrderingLabPublisher {
    private static final String EXCHANGE = "lab.ordering.events";
    private static final String KEY = "order.changed";

    public static void main(String[] args) throws Exception {
        String password = System.getenv("RABBITMQ_PASSWORD");
        if (password == null || password.isBlank()) {
            throw new IllegalStateException("Missing RABBITMQ_PASSWORD");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("rabbitmq_lab");
        factory.setUsername("lab_student");
        factory.setPassword(password);
        factory.setRequestedHeartbeat(20);

        try (Connection conn = factory.newConnection();
             Channel channel = conn.createChannel()) {
            channel.exchangeDeclare(
                    EXCHANGE, BuiltinExchangeType.DIRECT, true);
            channel.exchangeDeclare(
                    "lab.ordering.dlx", BuiltinExchangeType.DIRECT, true);

            Map<String, Object> fifoArgs = new HashMap<>();
            fifoArgs.put("x-single-active-consumer", true);
            fifoArgs.put("x-dead-letter-exchange", "lab.ordering.dlx");
            fifoArgs.put("x-dead-letter-routing-key", "invalid");

            Map<String, Object> concurrentArgs = new HashMap<>();
            concurrentArgs.put(
                    "x-dead-letter-exchange", "lab.ordering.dlx");
            concurrentArgs.put(
                    "x-dead-letter-routing-key", "invalid");

            channel.queueDeclare(
                    "lab.ordering.fifo", true, false, false, fifoArgs);
            channel.queueDeclare(
                    "lab.ordering.concurrent",
                    true, false, false, concurrentArgs);
            channel.queueDeclare(
                    "lab.ordering.parking", true, false, false, null);

            channel.queueBind(
                    "lab.ordering.fifo", EXCHANGE, KEY);
            channel.queueBind(
                    "lab.ordering.concurrent", EXCHANGE, KEY);
            channel.queueBind(
                    "lab.ordering.parking", "lab.ordering.dlx", "invalid");

            AtomicInteger returned = new AtomicInteger();
            channel.addReturnListener(
                    (code, reason, exchange, routingKey,
                     props, body) -> {
                        returned.incrementAndGet();
                        System.err.printf(
                                "UNROUTABLE code=%d key=%s reason=%s%n",
                                code, routingKey, reason);
                    });

            channel.confirmSelect();

            String runId = java.util.UUID.randomUUID().toString();
            for (int seq = 1; seq <= 12; seq++) {
                String eventId = runId + "-seq-" + seq;
                String json = """
                        {"eventId":"%s","aggregateId":"ord-lab-9001",
                         "sequence":%d,"schemaVersion":1}
                        """.formatted(eventId, seq);

                AMQP.BasicProperties props =
                        new AMQP.BasicProperties.Builder()
                                .messageId(eventId)
                                .contentType("application/json")
                                .contentEncoding("utf-8")
                                .deliveryMode(2)
                                .build();

                channel.basicPublish(
                        EXCHANGE, KEY, true,
                        props, json.getBytes(StandardCharsets.UTF_8));
            }

            channel.waitForConfirmsOrDie(10_000);
            if (returned.get() > 0) {
                throw new IllegalStateException(
                        "Some messages were unroutable");
            }
            System.out.println(
                    "12 publishes broker-confirmed; runId=" + runId);
        }
    }
}
```

**Những điểm quan trọng:**

1. Cả 12 message dùng **cùng một publish channel** và được gửi tuần tự.
2. Hai queue nhận cùng routing key; mỗi queue có **enqueue order riêng** 1..12.
3. `x-single-active-consumer=true` chỉ được khai báo cho queue FIFO; không tạo thêm message.
4. Queue parking nhận message reject theo DLX **nếu routing hoạt động**; reject với `requeue=false` không tự làm công việc lỗi biến mất có thể khôi phục ngoài chính sách đó.
5. Publisher bật **confirm mode** và `mandatory=true`; đó là tín hiệu ở ranh giới broker, **không phải thứ tự hoàn tất nghiệp vụ**.
6. `runId` phân biệt các đợt lab để quan sát; trong production **retry cùng event không tạo eventId mới**.

### 13.3. Consumer: chọn chế độ `fifo` hoặc `concurrent`

Chương trình sau có hai mode:

- `fifo`: một consumer trên queue có SAC, `prefetch=1`.
- `concurrent`: hai consumer độc lập đọc cùng queue thường, mỗi consumer `prefetch=1`.

Nó ghi log theo **thời điểm bắt đầu và kết thúc** để thấy thứ tự khác nhau.

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.Delivery;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public class OrderingLabConsumer {
    private static final ObjectMapper MAPPER = new ObjectMapper();

    public static void main(String[] args) throws Exception {
        String mode = args.length == 0 ? "fifo" : args[0];
        if (!mode.equals("fifo") && !mode.equals("concurrent")) {
            throw new IllegalArgumentException(
                    "Usage: OrderingLabConsumer fifo|concurrent");
        }

        String password = System.getenv("RABBITMQ_PASSWORD");
        if (password == null || password.isBlank()) {
            throw new IllegalStateException("Missing RABBITMQ_PASSWORD");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("rabbitmq_lab");
        factory.setUsername("lab_student");
        factory.setPassword(password);

        CountDownLatch done = new CountDownLatch(12);
        if (mode.equals("fifo")) {
            runFifo(factory, done);
        } else {
            runConcurrent(factory, done);
        }
    }

    private static void runFifo(
            ConnectionFactory factory, CountDownLatch done)
            throws Exception {
        try (Connection conn = factory.newConnection();
             Channel channel = conn.createChannel()) {

            channel.basicQos(1);
            String consumerTag = channel.basicConsume(
                    "lab.ordering.fifo", false,
                    (tag, delivery) -> handle(
                            "FIFO", channel, delivery, done),
                    tag -> System.err.println("Cancelled " + tag));

            boolean completed = done.await(90, TimeUnit.SECONDS);
            System.out.println("FIFO lab completed=" + completed);
            if (channel.isOpen()) {
                channel.basicCancel(consumerTag);
            }
        }
    }

    private static void runConcurrent(
            ConnectionFactory factory, CountDownLatch done)
            throws Exception {

        // Hai connection riêng để callback có thể xử lý đồng thời.
        try (Connection connA = factory.newConnection();
             Connection connB = factory.newConnection();
             Channel channelA = connA.createChannel();
             Channel channelB = connB.createChannel()) {

            channelA.basicQos(1);
            channelB.basicQos(1);

            String consumerA = channelA.basicConsume(
                    "lab.ordering.concurrent", false,
                    (tag, delivery) -> handle(
                            "WORKER-A", channelA, delivery, done),
                    tag -> System.err.println("A cancelled " + tag));

            String consumerB = channelB.basicConsume(
                    "lab.ordering.concurrent", false,
                    (tag, delivery) -> handle(
                            "WORKER-B", channelB, delivery, done),
                    tag -> System.err.println("B cancelled " + tag));

            boolean completed = done.await(90, TimeUnit.SECONDS);
            System.out.println("Concurrent lab completed=" + completed);
            if (channelA.isOpen()) channelA.basicCancel(consumerA);
            if (channelB.isOpen()) channelB.basicCancel(consumerB);
        }
    }

    private static void handle(
            String worker, Channel channel, Delivery delivery,
            CountDownLatch done) throws java.io.IOException {

        long tag = delivery.getEnvelope().getDeliveryTag();
        JsonNode json = MAPPER.readTree(delivery.getBody());
        if (json == null
                || !json.path("sequence").isIntegralNumber()
                || !json.path("sequence").canConvertToInt()
                || !json.path("eventId").isTextual()) {
            // Chỉ trong lab: đẩy message lỗi tới parking qua DLX.
            channel.basicReject(tag, false);
            done.countDown();
            return;
        }

        int seq = json.path("sequence").intValue();
        System.out.printf(
                "START  %-8s seq=%02d tag=%d redeliver=%s%n",
                worker, seq, tag, delivery.getEnvelope().isRedeliver());

        try {
            // seq=1 chậm để có thể quan sát seq=2 hoàn tất trước.
            Thread.sleep(seq == 1 ? 2_500 : 120);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            // Không ACK job chưa hoàn tất.
            return;
        }

        // Lab mô phỏng completion bằng việc sleep/log.
        // Production: transaction/idempotency phải commit trước ACK.
        System.out.printf(
                "COMMIT %-8s seq=%02d%n", worker, seq);
        channel.basicAck(tag, false);
        done.countDown();
    }
}
```

**Phạm vi ví dụ:** ở đây chữ `COMMIT` trong log **chỉ mô phỏng completion**; chương trình chưa ghi database. Không áp dụng trực tiếp cho payment/invoice production. Nếu thêm transaction thật, phải có retry, idempotency, shutdown và cơ chế kiểm soát sequence.

### 13.4. Quy trình chạy và quan sát

1. Chạy `OrderingLabPublisher` **khi chưa có consumer khác của lab**, để cả hai queue nhận cùng 12 event.
2. Chạy `OrderingLabConsumer fifo`, quan sát log `START` và `COMMIT` seq 1..12.
3. Chạy `OrderingLabConsumer concurrent`, quan sát cách hai worker chia delivery và thời điểm `COMMIT`.
4. So sánh **enqueue theo cùng publish channel** với **completion timeline** ở hai queue.
5. Nếu muốn thử lại, có thể publish một `runId` mới; lưu ý message từ những lượt chạy trước còn tồn tại nếu chưa được xử lý.

Trong lab `fifo` với một worker và prefetch=1, dự kiến completion tuần tự 1..12 khi không có lỗi. Trong lab `concurrent`, do seq 1 cố ý xử lý chậm và có hai consumer, seq 2 hoặc các seq sau **có thể hoàn tất trước seq 1**. Kết quả cụ thể còn phụ thuộc scheduler và lúc hai subscription bắt đầu.

### 13.5. Một queue, nhiều consumer không tạo bản sao

`lab.ordering.concurrent` có hai consumer. Mỗi message trong queue này được giao cho **một** consumer tại thời điểm delivery thông thường; không phải worker A và B mỗi bên đều thấy 12 event.

Nếu một delivery bị NACK hoặc channel chết, nó có thể được giao lại cho consumer khác. **Nhận lặp do redelivery** khác với **pub/sub nhiều queue**; đây là hai tình huống không nên trộn khi đánh giá ordering.

### 13.6. Quan sát bằng CLI

Giả sử RabbitMQ lab chạy trong container `rabbitmq-lab`:

```powershell
docker exec rabbitmq-lab rabbitmqctl list_exchanges -p rabbitmq_lab name type
docker exec rabbitmq-lab rabbitmqctl list_bindings -p rabbitmq_lab source_name destination_name routing_key
docker exec rabbitmq-lab rabbitmqctl list_queues -p rabbitmq_lab name type consumers messages_ready messages_unacknowledged
docker exec rabbitmq-lab rabbitmqctl list_consumers -p rabbitmq_lab
```

CLI cho thấy queue, bindings, consumer count và ready/unacked. Nó **không tự ghi thứ tự hoàn tất transaction nghiệp vụ**; phải kết hợp logs có `eventId`, `aggregateId`, `sequence` và dấu transaction/DB.

### 13.7. Không dùng `basic.get` để “chứng minh strict FIFO”

RabbitMQ khuyến nghị tránh `basic.get` polling khi muốn bảo vệ thứ tự với mô hình queue/SAC. Polling và cơ chế retry/cancellation có thể làm thay đổi cách quan sát delivery; dùng `basic.consume` và một pipeline xử lý tuần tự để kiểm tra thứ tự trong bài lab.

## 14. Spring AMQP — listener tuần tự và listener song song

Với Spring Boot và `spring-boot-starter-amqp`, `@RabbitListener` được quản lý bởi listener container. **Concurrency của container** quyết định số consumer subscriptions, còn **prefetch** quyết định số delivery outstanding trên mỗi consumer. Hai thuộc tính này ảnh hưởng khả năng có nhiều transaction cùng chạy.

### 14.1. Factory tuần tự cho queue cần thứ tự

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class OrderingListenerFactoryConfig {
    @Bean
    SimpleRabbitListenerContainerFactory orderedFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        factory.setPrefetchCount(1);
        factory.setConcurrentConsumers(1);
        factory.setMaxConcurrentConsumers(1);
        return factory;
    }

    @Bean
    SimpleRabbitListenerContainerFactory parallelFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        factory.setPrefetchCount(8);
        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(4);
        return factory;
    }
}
```

| Factory | Consumer count | Prefetch mỗi consumer | Phù hợp với |
|---|---:|---:|---|
| `orderedFactory` | 1 | 1 | Một queue/partition cần xử lý tuần tự |
| `parallelFactory` | 2–4 | 8 | Công việc độc lập, không cần commit FIFO |

**Không hiểu nhầm:** `orderedFactory` giới hạn một consumer **trong một instance Spring**. Nếu chạy nhiều instance cùng queue và không bật SAC, vẫn có **nhiều consumer cạnh tranh**. Muốn bảo đảm một active consumer **trên queue xuyên nhiều instance**, dùng queue có `x-single-active-consumer=true` hoặc cơ chế phối hợp tương đương.

### 14.2. Spring topology: queue SAC riêng

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class OrderingSpringTopology {
    @Bean
    Declarables orderingLabTopology() {
        DirectExchange commands =
                new DirectExchange("lab.ordering.spring.commands", true, false);
        Queue ordered = QueueBuilder
                .durable("lab.ordering.spring.ordered")
                .withArgument("x-single-active-consumer", true)
                .build();
        Queue parallel = QueueBuilder
                .durable("lab.ordering.spring.parallel").build();

        return new Declarables(
                commands, ordered, parallel,
                BindingBuilder.bind(ordered)
                        .to(commands).with("order.changed"),
                BindingBuilder.bind(parallel)
                        .to(commands).with("order.changed")
        );
    }
}
```

Ví dụ này dùng queue Spring **khác tên lab Java** để tránh redeclare khác optional arguments. **Cần nhớ:** queue hiện chưa cấu hình DLX/parking; nếu code reject `requeue=false`, message có thể bị loại. Trong production, thiết lập DLX, retry và retention/policy trước khi triển khai.

### 14.3. Sử dụng listener MANUAL

```java
import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class OrderedSpringListener {
    private final OrderProjectionService service;
    private final OrderEventParser parser;

    OrderedSpringListener(
            OrderProjectionService service, OrderEventParser parser) {
        this.service = service;
        this.parser = parser;
    }

    @RabbitListener(
            queues = "lab.ordering.spring.ordered",
            containerFactory = "orderedFactory")
    public void ordered(Message message, Channel channel) throws Exception {
        long tag = message.getMessageProperties().getDeliveryTag();
        OrderChanged event = parser.parse(message);

        // Đồng transaction: apply, dedupe hoặc buffer nếu gap.
        // Service phải return sau COMMIT.
        OrderProjectionService.Outcome outcome =
                service.accept(event);

        // ACK thành công nếu APPLIED/DUPLICATE
        // hoặc đã PERSIST event vào pending buffer an toàn.
        channel.basicAck(tag, false);
        System.out.printf(
                "ACK event=%s seq=%d outcome=%s%n",
                event.eventId(), event.sequence(), outcome);
    }
}
```

**Đoạn listener này sử dụng các class `OrderChanged`, `OrderEventParser` và `OrderProjectionService` định nghĩa ngay sau đây**. Với lỗi parse/transaction, method ném exception và **không ACK trước**; container phải có error handler/retry/parking phù hợp, không để unacked hoặc requeue nóng không giới hạn.

### 14.4. DDL: projection và pending buffer

Chọn PostgreSQL làm ví dụ. Bảng `order_projection` theo dõi sequence đã áp dụng; `pending_order_events` lưu bền vững event đến sớm hơn tiền nhiệm:

```sql
CREATE TABLE order_projection (
    order_id VARCHAR(120) PRIMARY KEY,
    last_sequence BIGINT NOT NULL DEFAULT 0,
    current_status VARCHAR(40) NOT NULL DEFAULT 'UNKNOWN'
);

CREATE TABLE pending_order_events (
    order_id VARCHAR(120) NOT NULL,
    sequence BIGINT NOT NULL,
    event_id VARCHAR(160) NOT NULL,
    new_status VARCHAR(40) NOT NULL,
    PRIMARY KEY (order_id, sequence),
    UNIQUE (event_id)
);
```

**Giả định hợp đồng lab:**

- `sequence` là số nguyên dương, tăng từ 1 và **không bị bỏ bước** đối với mỗi `orderId`.
- Payload biểu diễn một thay đổi status đơn giản, không phải lệnh thanh toán.
- Nguồn dữ liệu đảm bảo một `(orderId,sequence)` chỉ có **một nội dung canonical**; nếu có hai payload khác nhau cùng sequence, phải báo conflict, không tùy tiện ghi đè.
- Những trạng thái hợp lệ và state-transition rules thực tế phải được kiểm tra thêm trong production.

### 14.5. DTO và parser

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.core.Message;
import org.springframework.stereotype.Component;

record OrderChanged(
        String eventId, String orderId, long sequence, String status) {}

@Component
class OrderEventParser {
    private final ObjectMapper mapper;

    OrderEventParser(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    OrderChanged parse(Message message) {
        if (!"application/json".equals(
                message.getMessageProperties().getContentType())) {
            throw new IllegalArgumentException("Expected JSON");
        }
        byte[] body = message.getBody();
        if (body.length == 0 || body.length > 64 * 1024) {
            throw new IllegalArgumentException("Invalid body length");
        }

        JsonNode json;
        try {
            json = mapper.readTree(body);
        } catch (JsonProcessingException ex) {
            throw new IllegalArgumentException("Malformed JSON", ex);
        }

        if (json == null || !json.isObject()
                || !json.path("eventId").isTextual()
                || json.path("eventId").asText().isBlank()
                || !json.path("aggregateId").isTextual()
                || json.path("aggregateId").asText().isBlank()
                || !json.path("sequence").isIntegralNumber()
                || !json.path("sequence").canConvertToLong()
                || json.path("sequence").longValue() <= 0
                || !json.path("schemaVersion").isIntegralNumber()
                || !json.path("schemaVersion").canConvertToInt()
                || json.path("schemaVersion").intValue() != 1
                || !json.path("payload").isObject()
                || !json.path("payload").path("status").isTextual()
                || json.path("payload").path("status").asText().isBlank()) {
            throw new IllegalArgumentException("Invalid contract");
        }

        return new OrderChanged(
                json.path("eventId").asText(),
                json.path("aggregateId").asText(),
                json.path("sequence").longValue(),
                json.path("payload").path("status").asText());
    }
}
```

**Không parse `sequence` bằng ép chuỗi sang số rồi chấp nhận tùy tiện.** Với dữ liệu điều khiển quan hệ nhân quả, phải validate kiểu, miền giá trị, schema version và tên status được phép.

### 14.6. Transaction: apply đúng thứ tự, buffer gap và drain các event liền kề

```java
import java.util.List;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderProjectionService {
    enum Outcome { APPLIED, DUPLICATE_OR_OLD, BUFFERED }

    private final JdbcTemplate jdbc;

    OrderProjectionService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public Outcome accept(OrderChanged event) {
        // Tạo row placeholder nếu đây là lần đầu nhìn thấy orderId.
        jdbc.update(
                """
                INSERT INTO order_projection
                    (order_id, last_sequence, current_status)
                VALUES (?, 0, 'UNKNOWN')
                ON CONFLICT (order_id) DO NOTHING
                """, event.orderId());

        // Serialize mọi event cùng orderId qua row-level lock.
        long last = jdbc.queryForObject(
                """
                SELECT last_sequence FROM order_projection
                WHERE order_id = ? FOR UPDATE
                """, Long.class, event.orderId());

        if (event.sequence() <= last) {
            // Đã áp dụng một version bằng hoặc mới hơn.
            // Production cần audit nếu cùng seq nhưng payload mâu thuẫn.
            return Outcome.DUPLICATE_OR_OLD;
        }

        if (event.sequence() > last + 1) {
            // Gap: chưa được apply. Lưu BỀN VỮNG rồi mới ACK.
            int inserted = jdbc.update(
                    """
                    INSERT INTO pending_order_events
                        (order_id, sequence, event_id, new_status)
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT (order_id, sequence) DO NOTHING
                    """,
                    event.orderId(), event.sequence(),
                    event.eventId(), event.status());

            if (inserted == 0) {
                // Nếu cùng seq đã nằm trong pending, xác minh
                // đây đúng là cùng event, không che mâu thuẫn.
                String existing = jdbc.queryForObject(
                        """
                        SELECT event_id FROM pending_order_events
                        WHERE order_id = ? AND sequence = ?
                        """, String.class,
                        event.orderId(), event.sequence());
                if (!event.eventId().equals(existing)) {
                    throw new IllegalStateException(
                            "Conflicting event for same sequence");
                }
            }
            return Outcome.BUFFERED;
        }

        // Đúng next expected sequence.
        applyOne(event.orderId(), event.sequence(), event.status());
        long applied = event.sequence();

        // Tiếp tục xử lý các event pending liên tiếp sau gap.
        while (true) {
            long expected = applied + 1;
            List<Pending> found = jdbc.query(
                    """
                    SELECT sequence, new_status
                    FROM pending_order_events
                    WHERE order_id = ? AND sequence = ?
                    FOR UPDATE
                    """,
                    (rs, rowNum) -> new Pending(
                            rs.getLong("sequence"),
                            rs.getString("new_status")),
                    event.orderId(), expected);

            if (found.isEmpty()) break;

            Pending next = found.get(0);
            applyOne(
                    event.orderId(), next.sequence(), next.status());
            jdbc.update(
                    """
                    DELETE FROM pending_order_events
                    WHERE order_id = ? AND sequence = ?
                    """, event.orderId(), expected);
            applied = expected;
        }

        return Outcome.APPLIED;
    }

    private void applyOne(String orderId, long seq, String status) {
        jdbc.update(
                """
                UPDATE order_projection
                SET last_sequence = ?, current_status = ?
                WHERE order_id = ?
                """, seq, status, orderId);
    }

    record Pending(long sequence, String status) {}
}
```

Đây là một **mẫu giáo dục** nhấn mạnh ba ranh giới:

1. **Row lock** bảo vệ hai instance cùng xử lý một `orderId` không cập nhật projection đồng thời ngoài thứ tự.
2. `sequence > last+1` được **ghi vào pending table cùng DB transaction**, sau đó listener mới ACK message RabbitMQ; business state chưa được áp dụng.
3. Khi sequence thiếu đến, transaction apply nó và **drain các pending liền kề**, commit rồi mới ACK delivery mới.

**Ví dụ quan sát:**

```text
Nhận seq=1 → apply 1, commit, ACK
Nhận seq=3 → pending(3), commit buffer, ACK
Nhận seq=2 → apply 2, drain pending(3), commit, ACK

Projection cuối: last_sequence=3, status từ event seq=3
Pending: rỗng
```

**Chưa bao gồm:** xác minh đầy đủ payload trùng event ID, kiểm tra state transitions (`PAID` trước `SHIPPED`), giới hạn pending/gap timeout, outbox phát sự kiện sau projection, error handler retry và cơ chế quét pending sau restart. Trong production, nếu sequence 2 **không bao giờ đến**, seq 3 sẽ kẹt ở pending: cần **alert, đối soát/backfill và chính sách xử lý gap**, không chỉ ACK rồi quên.

### 14.7. Vì sao transaction cần nằm ở bean khác?

Với Spring `@Transactional`, lời gọi qua Spring proxy thường cần gọi method **từ bean khác**. Nếu gọi `this.accept(...)` bên trong cùng service theo self-invocation, transaction có thể không được áp dụng như mong đợi.

Trong ví dụ, `OrderedSpringListener` là bean khác gọi `OrderProjectionService.accept`, vì vậy điểm commit xảy ra trước khi method listener đi đến `basicAck`.

### 14.8. Trường hợp ACK bị mất sau commit

```text
Event seq=2 được apply, DB COMMIT
   ↓
Consumer gửi basic.ack(tag=42) nhưng connection mất
   ↓
Broker redeliver cùng event seq=2 với delivery tag mới
   ↓
Service thấy seq ≤ last_sequence, không apply lần hai
   ↓
ACK delivery mới sau transaction
```

**Không dùng delivery tag làm khóa chống trùng.** Delivery tag chỉ có phạm vi channel; event có thể được broker phát lại với tag khác, hoặc publisher tự gửi lại cùng event ID khi confirm timeout.

### 14.9. Cấu hình Spring Boot và publisher

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: rabbitmq_lab
    username: lab_student
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

**Khi dùng `orderedFactory`, cấu hình prefetch/ACK từ factory có hiệu lực cho listener đó.** Nếu dùng auto-configured listener container thay vì bean tường minh, các thuộc tính `spring.rabbitmq.listener.simple.*` sẽ tham gia. Không để hai nơi cấu hình mâu thuẫn mà không biết factory nào hoạt động.

Publisher dùng `RabbitTemplate` có thể đưa event tới `lab.ordering.spring.commands` với routing key `order.changed` và `CorrelationData(eventId)`. **Publisher confirm** ở đây chứng minh broker xử lý publish theo semantics, **không chứng minh thứ tự commit DB**; thứ tự nghiệp vụ vẫn được kiểm soát bằng aggregate sequence/transaction.

## 15. Vận hành: giám sát bốn mốc thứ tự

Trong production, chỉ thấy queue depth và consumer count là **chưa đủ** để xác minh business ordering. Nên theo dõi cả bốn mốc với **event ID, aggregate ID và sequence**, đồng thời tránh đưa dữ liệu nhạy cảm vào logs.

### 15.1. Log có cấu trúc

Ví dụ một log nhận message:

```json
{
  "service": "order-projection",
  "stage": "DELIVERED",
  "queue": "lab.ordering.spring.ordered",
  "eventId": "evt-order-9001-003",
  "aggregateId": "ord-9001",
  "sequence": 3,
  "deliveryTag": 42,
  "redelivered": false,
  "receivedAt": "2026-11-28T08:10:02Z"
}
```

Log sau transaction:

```json
{
  "service": "order-projection",
  "stage": "BUSINESS_COMMITTED",
  "eventId": "evt-order-9001-003",
  "aggregateId": "ord-9001",
  "sequence": 3,
  "outcome": "BUFFERED",
  "lastAppliedSequence": 1,
  "pendingGap": [2]
}
```

Ở đây outcome `BUFFERED` **không đồng nghĩa** seq 3 đã áp dụng. Nó chỉ có nghĩa record pending đã được transaction commit, sẵn sàng cho cơ chế replay/drain sau khi seq 2 đến.

### 15.2. Những chỉ số thực sự có ích

| Chỉ số | Đọc như thế nào? | Rủi ro nó gợi ý |
|---|---|---|
| `messages_ready` | Message còn chờ tại queue | Producer nhanh hơn consumer hoặc consumer down |
| `messages_unacknowledged` | Message đã giao nhưng chưa ACK | Transaction chậm, prefetch cao, callback kẹt |
| Deliver/ack rates | Tốc độ giao/xác nhận | Backlog và khả năng tiêu thụ |
| Redelivery rate | Message được phát lại | Failover, lost ACK, retry loop |
| Consumer count/active flag | Bao nhiêu consumer đăng ký; ai active khi SAC | SAC failover, nhiều active ngoài dự kiến |
| Last sequence applied theo `aggregateId` | Tiến độ business projection | Có gap, stale update hay không |
| Pending events/gap age | Số event đến sớm còn chờ | Thiếu tiền nhiệm hoặc outbox publish lỗi |
| Out-of-order arrival rate | Tỷ lệ nhận seq > expected | Multi publisher/retry/partition mapping |
| Duplicate suppression rate | Event cũ đã xử lý nhận lại | Lost ACK hoặc producer republish |
| Business commit latency | Thời gian commit DB | Lock contention, downstream bottleneck |
| Publisher confirm/return rates | Tình trạng broker nhận/route message | Thiếu binding, broker chậm, failed publish |
| Priority distribution | Bao nhiêu message ở từng priority | Low-priority starvation, thay đổi SLA |

**Cần phân biệt:** một queue có `ready=0` không chứng minh chưa có publish; consumer có thể đã nhận/ACK. Ngược lại, một event được ACK không chứng minh đã áp dụng business state nếu ứng dụng **chuyển trách nhiệm sang pending store** như mẫu phần 14.

### 15.3. Các lệnh RabbitMQ CLI trong lab

Giả sử container RabbitMQ đặt tên `rabbitmq-lab`, vhost `rabbitmq_lab`:

```powershell
docker exec rabbitmq-lab rabbitmqctl list_exchanges -p rabbitmq_lab name type durable
docker exec rabbitmq-lab rabbitmqctl list_bindings -p rabbitmq_lab source_name destination_name routing_key
docker exec rabbitmq-lab rabbitmqctl list_queues -p rabbitmq_lab name type consumers messages_ready messages_unacknowledged
docker exec rabbitmq-lab rabbitmqctl list_consumers -p rabbitmq_lab
```

Để thấy consumer active khi SAC, dùng **RabbitMQ Management UI/API** hoặc thông tin consumer `active` của CLI ở phiên bản hỗ trợ. Lệnh quản trị này yêu cầu quyền phù hợp; **không cấp user consumer quyền quản trị toàn cluster** chỉ để kiểm tra status.

### 15.4. Tracing qua nhiều dịch vụ

Một trace end-to-end nên liên kết:

```text
Order DB commit + outbox insert
    ↓ eventId/aggregateId/sequence
Publisher basic.publish
    ↓ publisher sequence number (chỉ theo channel)
Broker publisher confirm / basic.return
    ↓ queue enqueue / deliver
Consumer deliveryTag (chỉ theo channel)
    ↓ parse / duplicate check / gap detection
DB business commit / BUFFERED
    ↓
Consumer basic.ack / retry / dead-letter
```

**Không dùng** publish sequence number hay delivery tag thay cho `eventId`, vì chúng gắn với channel và có thể thay đổi khi reconnect.

### 15.5. Quan sát failover

Với SAC queue, khi active consumer chết, một standby có thể được promote. Khi failover:

- Message unacked có thể redeliver.
- Chuỗi delivery được quan sát bởi worker mới có thể bao gồm các event đã xử lý một phần trước đó.
- Không dùng timestamp của callback như nguồn truth về sequence.
- Kiểm tra DB `last_sequence` và pending buffer trước khi apply, thay vì tự “resume tại message kế tiếp” bằng biến memory.

## 16. Ma trận kiểm thử thứ tự

| ID | Kịch bản | Kết quả và kiểm tra cần thực hiện |
|---|---|---|
| T1 | Một publisher channel gửi A→B→C vào một queue thường | Enqueue order là A→B→C theo RabbitMQ FIFO |
| T2 | Một publisher channel route A→B đến hai queue | Mỗi queue enqueue A trước B, nhưng consume/commit độc lập |
| T3 | Hai publisher channels gửi hai chuỗi khác nhau | Các chuỗi có thể xen kẽ ở queue; không có global total order |
| T4 | Message B không khớp binding của Billing | Billing chỉ nhận các message route đúng; không suy enqueue B |
| T5 | Một consumer, prefetch=1, xử lý đồng bộ | Lần giao đầu và completion thường tuần tự khi không có lỗi/priority |
| T6 | Hai consumer, mỗi consumer prefetch=1 | Broker có thể giao A/B cho hai worker khác nhau; completion có thể đảo |
| T7 | Một consumer nhưng dispatch sang executor nhiều thread | Completion có thể đảo dù callback nhận FIFO |
| T8 | Consumer A giữ A lâu, B xử lý B nhanh | B có thể commit trước A |
| T9 | A bị NACK và requeue=true | A có thể redeliver; completion không còn bắt buộc FIFO |
| T10 | A commit xong, ACK bị mất | A có thể redeliver; idempotency ngăn tác dụng phụ trùng |
| T11 | `redelivered=false` nhưng eventId đã từng xử lý | Producer có thể đã republish; không dựa vào redeliver flag |
| T12 | Classic priority queue với low A rồi high B đều ready | B có thể được giao trước A |
| T13 | Low A đã delivered rồi high B mới enqueue | Priority không thu hồi A khỏi consumer |
| T14 | Quorum queue RabbitMQ 4.3 với high/low priority | Strict priority 0–31, có thể low-priority starvation |
| T15 | Quorum queue RabbitMQ 4.0–4.2 | Priority không có strict 32 levels giống 4.3 |
| T16 | SAC queue có hai registered consumers | Một active, một standby; failover có thể xảy ra |
| T17 | SAC nhưng callback tự tạo nhiều async job | Không thể suy từ SAC rằng DB commit FIFO |
| T18 | Queue có một active consumer prefetch=1 | Hạn chế concurrency delivery; vẫn kiểm tra retry/failure |
| T19 | Hai orderId khác nhau được hash sang các partition | Có thể xử lý đồng thời giữa khóa độc lập |
| T20 | Đổi số partition từ 4→8 khi còn backlog | Có nguy cơ cùng orderId chạy qua hai queue; cần migration |
| T21 | Projection nhận seq=3 trong khi last=1 | Buffer seq=3 bền vững, ACK sau buffer commit nếu policy cho phép |
| T22 | Projection sau đó nhận seq=2 | Apply seq=2 rồi drain seq=3, last=3 |
| T23 | Projection nhận lại seq=2 sau last=3 | Bỏ qua side effect cũ theo version/contract, ACK delivery mới |
| T24 | Hai event khác ID cùng aggregate và sequence nhưng payload mâu thuẫn | Phải phát hiện conflict/audit; không ghi đè âm thầm |
| T25 | Full-state snapshot version 15 đến trước 14 | Có thể upsert 15 và bỏ 14 nếu contract snapshot đầy đủ |
| T26 | Delta “trừ tồn kho 1” version 15 đến trước 14 | Không bỏ 14 chỉ vì cũ hơn; phải đảm bảo áp dụng đủ delta |
| T27 | Outbox publish seq=3 trước seq=2 | Consumer phát hiện gap, không áp dụng trạng thái sai |
| T28 | Spring hai instance mỗi cái concurrency=1 cùng queue, không SAC | Tổng hai consumers; không tự bảo đảm một active |
| T29 | SAC + quorum + redelivery | Cần quản lý delivery limit/requeue và kiểm tra business sequence |
| T30 | Pending buffer quá lâu không có seq tiền nhiệm | Cảnh báo, đối soát/backfill và giới hạn pending, không coi ACK là business complete |

**Thực hành các trường hợp crash/requeue/priority trong môi trường lab riêng.** Không ACK nhầm các message tài chính, xóa queue có dữ liệu thật hoặc cố tình làm cluster production mất quorum.

## 17. Bài tập thực hành có đáp án

### Bài 1 — Bốn thứ tự khác nhau

Publisher gửi A→B→C trên một channel. Queue enqueue A→B→C. Hai consumer nhận:

```text
Consumer 1: A (800 ms), C (100 ms)
Consumer 2: B (100 ms)
```

**Câu hỏi:** có thể B hoàn tất trước A không? Điều đó có chứng minh RabbitMQ đã sai FIFO không?

**Đáp án:** Có, B có thể commit trước A vì được xử lý trên worker khác. Không chứng minh queue enqueue hay dequeue sai thứ tự.

### Bài 2 — Nhiều publisher channels

Publisher P1 phát A1, A2 trên Channel A; publisher P2 phát B1, B2 trên Channel B. Hai publishers độc lập.

**Câu hỏi:** có thể queue thấy `A1,B1,B2,A2` không?

**Đáp án:** Có. Thứ tự trong từng chuỗi cùng channel được giữ tương đối ở queue, nhưng các chuỗi trên những channel khác nhau có thể xen kẽ.

### Bài 3 — Hai queue độc lập

Billing và Notification có queue riêng cùng binding cho `order.created`. Billing chậm, Notification nhanh.

**Câu hỏi:** Notification ACK xong A và B có khiến Billing tự ACK A/B không?

**Đáp án:** Không. Delivery/acknowledgement và tốc độ tiêu thụ là **độc lập theo từng queue/consumer group**.

### Bài 4 — Ưu tiên có phá thứ tự nghiệp vụ?

`order.shipped(seq=3)` có priority 9, `order.paid(seq=2)` priority 1, cả hai đang ready.

**Câu hỏi:** có nên đặt hai mức này trên cùng priority queue khi Shipping phụ thuộc Payment?

**Đáp án:** Không nên. Priority có thể giao seq=3 trước seq=2, trái causal dependency. Nên partition theo orderId + sequence hoặc thiết kế state machine phát hiện gap.

### Bài 5 — SAC không phải cách thần kỳ

Queue bật `x-single-active-consumer=true`, nhưng active consumer submit cùng lúc 20 job vào executor 20 thread rồi ACK ngay.

**Câu hỏi:** có được xem là xử lý đúng thứ tự không?

**Đáp án:** Không. SAC chỉ đảm bảo một consumer active nhận delivery; executor vẫn có thể commit khác thứ tự và ACK trước khi hoàn tất có thể làm mất công việc khi crash. Cần tuần tự thực thi/ACK sau commit.

### Bài 6 — Per-key ordering

Có bốn queue, partition bằng `stableHash(orderId) mod 4`. Một orderId luôn route tới cùng queue.

**Câu hỏi:** có cần orderId=ord-9001 hoàn tất trước ord-9002 không?

**Đáp án:** Không nếu hai đơn độc lập. Điều cần giữ là sequence tăng đúng **trong từng orderId**; các orderId khác nhau có thể xử lý song song.

### Bài 7 — Nhận event có gap

DB lưu `lastAppliedSeq=1`. Consumer nhận seq=3 rồi seq=2.

**Câu hỏi:** xử lý cách nào để vừa không mất seq=3 vừa không áp dụng 3 trước 2?

**Đáp án:** Lưu seq=3 vào pending table bền vững trong transaction, chỉ ACK delivery sau commit buffer (nếu kiến trúc cho phép), sau đó nhận seq=2, apply 2 rồi drain seq=3. Theo dõi gap quá lâu bằng alert/backfill.

### Bài 8 — Snapshot và delta

Hai message cập nhật số lượng:

```text
Snapshot V14: stock=12
Snapshot V15: stock=11

Hoặc hai delta:
Delta V14: stock -= 1
Delta V15: stock -= 1
```

**Câu hỏi:** nếu V15 đến trước V14, có thể bỏ V14 trong hai trường hợp không?

**Đáp án:** Với snapshot đầy đủ, có thể dùng versioned upsert và bỏ bản 14 khi bản 15 đã được áp dụng. Với delta, bỏ V14 làm sai số lượng; phải áp dụng đủ cả hai đúng trình tự/logic tương đương.

### Bài 9 — Mất ACK sau commit

Order Projection đã apply seq=2 rồi connection mất trước consumer ACK. RabbitMQ phát lại cùng event với delivery tag mới.

**Câu hỏi:** dùng delivery tag cũ hay event ID/sequence để nhận ra duplicate?

**Đáp án:** Dùng event ID/aggregate sequence, không dùng delivery tag. ACK delivery mới **trên channel mới sau khi kiểm tra trạng thái DB**.

### Bài 10 — Thay đổi partition count

Đang có bốn partition, muốn lên tám để scale. Chưa drain message cũ.

**Câu hỏi:** chỉ sửa modulo 4→8 ở publisher có an toàn ordering cho từng orderId không?

**Đáp án:** Không. Một orderId có thể chuyển queue khi event cũ vẫn ở queue trước, gây xử lý song song/lệch thứ tự. Cần migration/routing epoch, drain hoặc gap guard.

### Bài 11 — Thứ tự callback confirm

Publisher gửi A, B, C; callback confirm ACK cho C được quan sát trước một ACK riêng cho A.

**Câu hỏi:** có nên kết luận C đã được consumer commit trước A?

**Đáp án:** Không. Confirms chỉ thuộc ranh giới publisher–broker, không phản ánh DB transaction hay consumer acknowledgement.

### Bài 12 — Quan sát bằng logs

Cho ba log:

```text
PUBLISHED event=E1 seq=1
DELIVERED event=E2 seq=2
BUSINESS_COMMITTED event=E2 seq=2
```

**Câu hỏi:** từ đó có thể kết luận E1 đã được apply chưa?

**Đáp án:** Chưa. Cần trace và DB state của E1, kiểm tra pending gap/rollback/ACK/retry; một log publish không xác nhận completion.

## 18. Câu hỏi ôn tập nhanh

**Câu 1.** Publish A rồi B trên cùng AMQP channel có bảo đảm A được enqueue trước B ở queue mà cả hai được route tới không?

**Đáp án:** Có, trong điều kiện A/B đều được route tới cùng queue và publisher gửi tuần tự trên channel. Đây **không** phải bảo đảm global order giữa nhiều channels.

**Câu 2.** Hai publisher channels có thể xen kẽ message trong một queue không?

**Đáp án:** Có. Mỗi channel có chuỗi publish riêng, còn việc xen kẽ giữa channels phụ thuộc thời điểm broker tiếp nhận/routing.

**Câu 3.** Một queue có hai consumer có nghĩa hai consumer cùng nhận mỗi message một lần?

**Đáp án:** Không. Họ là competing consumers và chia các delivery; nếu hai dịch vụ cần đủ event, phải có queue riêng.

**Câu 4.** RabbitMQ FIFO enqueue có đồng nghĩa FIFO DB commit khi có hai workers không?

**Đáp án:** Không. Worker xử lý thời lượng khác nhau có thể commit ngoài thứ tự.

**Câu 5.** `prefetch=1` với hai consumers có bảo đảm chỉ một message đang xử lý trên toàn queue không?

**Đáp án:** Không. Mỗi consumer có thể nhận một delivery; hai consumer có thể xử lý song song.

**Câu 6.** Single Active Consumer có giúp giữ thứ tự completion nếu callback submit sang 20 thread không?

**Đáp án:** Không. SAC giới hạn số consumer active nhận message, không giới hạn thread nghiệp vụ bên trong process.

**Câu 7.** Requeue có luôn đẩy message về cuối queue không?

**Đáp án:** Không. RabbitMQ cố đưa về vị trí ban đầu nếu có thể hoặc gần đầu queue; thứ tự quan sát có thể đổi bởi requeue, ACK và concurrent consumers.

**Câu 8.** Cờ `redelivered=false` có chứng minh event chưa từng được xử lý không?

**Đáp án:** Không. Publisher có thể republish cùng `eventId` tạo một message delivery lần đầu.

**Câu 9.** Message priority và consumer priority có cùng ý nghĩa không?

**Đáp án:** Không. Message priority thay đổi thứ tự chọn **message ready**; consumer priority ảnh hưởng chọn **consumer nhận**.

**Câu 10.** Quorum queue RabbitMQ 4.3 có strict message priority không?

**Đáp án:** Có, với 32 mức 0–31 và semantics priority riêng; không dùng `x-max-priority` như classic queue.

**Câu 11.** Mỗi orderId được hash về một partition có tự bảo đảm event seq=3 không đến trước seq=2 không?

**Đáp án:** Không nếu producer gửi sai thứ tự hoặc có retry/migration. Partition giúp serialize luồng xử lý nhưng **sequence validation vẫn cần**.

**Câu 12.** Dùng `occurredAt` của các producer khác nhau có đáng tin cậy hơn aggregate sequence không?

**Đáp án:** Không. Clock skew và race có thể đảo timestamp; sequence do nguồn sự thật cấp phù hợp hơn với quan hệ nhân quả.

**Câu 13.** Nếu snapshot version 15 đến trước 14, có thể bỏ version 14 không?

**Đáp án:** Có thể **nếu bản 15 là snapshot đầy đủ** và business contract cho phép lấy bản mới nhất. Không áp dụng cho non-commutative deltas.

**Câu 14.** Nếu event seq=3 đã được ACK sau khi lưu pending DB, có nghĩa nghiệp vụ đã apply seq=3?

**Đáp án:** Không. ACK lúc này chỉ hợp lệ khi trách nhiệm xử lý đã được chuyển sang **pending store bền vững** với quy trình drain/reconcile rõ ràng.

**Câu 15.** Vì sao outbox vẫn cần kiểm soát thứ tự theo aggregate?

**Đáp án:** Nhiều outbox workers có thể publish các rows thuộc cùng `orderId` trên các channels khác nhau và bị xen kẽ; cần sequencer/claim theo key hoặc version validation downstream.

**Câu 16.** Publisher confirm ACK có bảo đảm consumer đã xử lý event trước đó không?

**Đáp án:** Không. Confirm chỉ ở ranh giới broker; business completion phải xem trạng thái consumer và database.

**Câu 17.** Vì sao chuyển modulo partition từ 4 sang 8 khi đang có backlog có rủi ro?

**Đáp án:** Một aggregate có thể tạm xuất hiện ở hai queue, dẫn tới xử lý song song/lệch thứ tự. Cần migration plan và gap detection.

**Câu 18.** Nếu một event bị reject/dead-letter, có chắc workflow vẫn giữ được strict ordering?

**Đáp án:** Không. Những event phụ thuộc phía sau có thể vượt; cần chặn bằng sequence/gap state hoặc cơ chế scheduling phù hợp.

## 19. Tài liệu tham khảo

Các hành vi về ordering và priority phụ thuộc **RabbitMQ version, queue type, AMQP client và mô hình concurrency**. Đối chiếu tài liệu chính thức:

- [RabbitMQ — Queues, Message Ordering](https://www.rabbitmq.com/docs/queues): FIFO enqueue khi publish trên một channel, nhiều channels xen kẽ, redelivery, SAC và streams.
- [RabbitMQ — Broker Semantics](https://www.rabbitmq.com/docs/semantics): những điều kiện thứ tự theo AMQP 0-9-1 và RabbitMQ ordering behavior.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): competing consumers, Single Active Consumer, consumer priorities và lifecycle.
- [RabbitMQ — Priority Support](https://www.rabbitmq.com/docs/priority): classic `x-max-priority`, quorum strict priority từ 4.3, interaction với prefetch và starvation.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): delivery tags, requeue, ACK/NACK và publisher confirms.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): cửa sổ delivery unacked theo consumer.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): replication, delivery limits, Single Active Consumer và priority theo phiên bản.
- [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams): append-only log, offsets, retention và replay.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): `basicPublish`, `basicConsume`, ACK, recovery và channel handling.
- [Spring AMQP — Listener Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html): số consumer trong Simple/Direct listener containers.
- [Spring AMQP — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): prefetch, acknowledgement modes và container attributes.

## 20. Tổng kết

**Thứ tự publish, enqueue, delivery và hoàn tất nghiệp vụ là bốn thứ tự khác nhau.** RabbitMQ có quy tắc FIFO enqueue cho message được publish tuần tự trên **một channel** và route tới **cùng queue**, nhưng nhiều channels có thể xen kẽ; nhiều consumers, priority và redelivery có thể làm thứ tự giao/quan sát khác đi. Quan trọng nhất, ngay cả khi delivery FIFO, **DB commit có thể đảo thứ tự** do xử lý song song, retries hoặc downstream latency.

Để giữ thứ tự theo yêu cầu nghiệp vụ, trước hết xác định **phạm vi order**: toàn hệ thống hay theo `aggregateId`. Với công việc phụ thuộc nhau, cân nhắc **Single Active Consumer + prefetch phù hợp + xử lý tuần tự**, hoặc **partition theo khóa nghiệp vụ** để scale, kèm `eventId`, `sequence/version`, idempotency và gap detection. Snapshot đầy đủ có thể dùng versioned upsert; còn event delta phải được áp dụng đủ và có kiểm soát thứ tự. **Publisher confirms, consumer ACK, quorum queue và message priority không tự giải quyết thứ tự hoàn tất nghiệp vụ**.

Với RabbitMQ Java Client hoặc Spring AMQP, hãy kiểm thử cả **normal path, concurrent workers, redelivery, failover, outbox retry, priority và chuyển partition**. Kết hợp giám sát pending gaps, DB commit latency, ready/unacked, consumer activity, DLQ và reconciliation để hệ thống tích hợp bất đồng bộ vừa chịu tải, vừa duy trì được **trạng thái nghiệp vụ nhất quán khi message đến sớm, đến muộn hoặc được giao lại**.
