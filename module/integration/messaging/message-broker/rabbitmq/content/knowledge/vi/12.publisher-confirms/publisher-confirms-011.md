# AMQP transaction và khác biệt so với publisher confirms

**Chương:** Xác nhận xuất bản  
**Module:** INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ — Xây dựng hệ thống nhắn tin bất đồng bộ với RabbitMQ: exchange, queue, binding, routing, Java/Spring AMQP, publisher confirms, consumer acknowledgements, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm.

Một ứng dụng cần phát sự kiện `OrderCreated` đến RabbitMQ sau khi lưu đơn hàng vào cơ sở dữ liệu. Có người đề xuất bật **AMQP transaction** vì đã quen với `BEGIN / COMMIT / ROLLBACK` của SQL. Người khác đề xuất **publisher confirms**, vì broker có thể xác nhận từng publish và cho phép gửi bất đồng bộ hiệu quả hơn. Hai giải pháp này khác nhau ở **đối tượng được xác nhận**, **khả năng rollback trong phiên làm việc**, **semantics khi xảy ra lỗi** và đặc biệt là **thông lượng**.

Trong RabbitMQ AMQP 0.9.1:

- `tx.select` đặt **channel** vào chế độ transaction.
- `tx.commit` yêu cầu commit các tác động publish/ack thuộc giao dịch hiện tại; broker trả `tx.commit-ok` khi hoàn tất theo semantics của RabbitMQ.
- `tx.rollback` hủy các thao tác transactional chưa commit trên channel, nhưng **không trả ngay các delivery đã tiêu thụ về queue**.
- `confirm.select` đặt channel vào chế độ **publisher confirms**; broker gửi `basic.ack` / `basic.nack` theo **publish sequence number**.
- **Một channel không thể đồng thời ở transaction mode và confirm mode.**
- RabbitMQ **không bảo đảm ACID atomicity của giao dịch trong mọi failure mode**, kể cả khi chỉ liên quan một queue. AMQP transaction cũng **không phải** transaction chung với PostgreSQL/MySQL.

Tài liệu nền tảng bắt buộc nên đối chiếu: [RabbitMQ — Broker Semantics](https://www.rabbitmq.com/docs/semantics), [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms) và [Spring AMQP — Transactions](https://docs.spring.io/spring-amqp/reference/amqp/transactions.html).

> **Kết luận định hướng:** nếu mục tiêu là **biết broker đã chấp nhận publish hay chưa** với throughput tốt, publisher confirms thường phù hợp hơn. Nếu cần **hủy một nhóm thao tác publish/ack trước khi commit** trên cùng AMQP channel, transaction có chức năng riêng nhưng không thay thế giao dịch DB hay bảo đảm atomicity tuyệt đối.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả chu kỳ `tx.select → publish/ack → tx.commit/tx.rollback`.
2. Phân biệt `tx.commit-ok` với publisher confirm `basic.ack` và consumer acknowledgement.
3. Nêu những thao tác được transaction bao phủ và những thao tác **không** được bao phủ.
4. Giải thích vì sao rollback **không requeue ngay** các delivery đã nhận.
5. Trình bày rủi ro partial commit khi broker lỗi, kể cả một queue hoặc nhiều queue.
6. Biết vì sao `tx.select` và `confirm.select` **loại trừ nhau trên cùng channel**.
7. So sánh throughput và latency của transaction commit từng message, transaction theo lô, confirm từng message và confirm bất đồng bộ.
8. Viết Java AMQP 0.9.1 minh họa commit/rollback trên channel transacted và publish confirms trên channel khác.
9. Sử dụng Spring `RabbitTemplate.setChannelTransacted(true)`, `RabbitTransactionManager` và hiểu giới hạn “Best Efforts 1 Phase Commit”.
10. Thiết kế phương án an toàn khi database và RabbitMQ có kết quả không đồng nhất: outbox, confirm, retry và consumer idempotency.

## 2. Hai cơ chế giải quyết hai bài toán liên quan nhưng không giống nhau

### 2.1. AMQP transaction: gom tác động rồi quyết định commit hay rollback

```mermaid
sequenceDiagram
    participant P as Publisher
    participant B as RabbitMQ
    participant Q as Queue
    P->>B: tx.select
    B-->>P: tx.select-ok
    P->>B: basic.publish(A)
    P->>B: basic.publish(B)
    Note over B: Thao tác thuộc giao dịch hiện tại
    P->>B: tx.commit
    B->>Q: Áp dụng A, B theo semantics broker
    B-->>P: tx.commit-ok
    Note over P: Bắt đầu transaction mới trên channel
```

Lập trình viên có điểm **quyết định commit/rollback**. Trước commit, các publish nằm trong giao dịch chưa có hiệu lực hiển thị theo cách RabbitMQ định nghĩa. `tx.commit-ok` là phản hồi đồng bộ của lệnh commit.

**Điểm giới hạn:** gom thao tác trong transaction **không biến RabbitMQ thành SQL database**; một broker failure khi commit vẫn có thể làm một phần publish xuất hiện sau restart.

### 2.2. Publisher confirms: gửi publish và nhận xác nhận theo từng lần gửi

```mermaid
sequenceDiagram
    participant P as Publisher
    participant B as RabbitMQ
    participant Q as Queue
    P->>B: confirm.select
    B-->>P: confirm.select-ok
    P->>B: basic.publish(A, seq=1)
    P->>B: basic.publish(B, seq=2)
    B->>Q: Route/chấp nhận A, B
    B-->>P: basic.ack(tag=2, multiple=true)
    Note over P: A và B được xác nhận bởi broker
```

Publisher confirms **không có thao tác rollback** một publish đã được gửi. Publisher phải theo dõi ACK/NACK và quyết định gửi lại nếu cần. Vì có thể gửi pipeline nhiều message trước khi chờ ACK, confirms thường đem lại throughput cao hơn transaction commits.

### 2.3. So sánh nhanh

| Tiêu chí | AMQP transaction | Publisher confirms |
|---|---|---|
| Bật chế độ | `tx.select` / Java `txSelect()` | `confirm.select` / Java `confirmSelect()` |
| Phạm vi | Trên **channel** | Trên **channel** |
| Kết quả broker gửi | `tx.commit-ok`, `tx.rollback-ok` | `basic.ack` / `basic.nack` theo publish sequence |
| Hỗ trợ rollback publish chưa commit | **Có** | **Không** |
| Transactional consumer ACK | **Có**; RabbitMQ còn hỗ trợ transactional reject | Không; confirms chỉ phía publisher |
| Atomicity dưới broker crash | **Không bảo đảm ACID** ở RabbitMQ | Không cung cấp rollback nhóm publish |
| Cho phép gửi nhiều message trước khi đợi? | Có; commit theo lô | Có; batch hoặc streaming confirms |
| Gửi/commit từng message | Tốn round trip và xử lý transaction | Chờ confirm từng message vẫn tốn latency |
| Hiệu quả khi streaming | Không theo mô hình confirm callbacks | **Tốt hơn** nếu bounded outstanding |
| Dùng với DB transaction tạo atomic 2PC? | **Không** | **Không** |
| Không thể dùng chung mode cùng channel? | **Đúng** | **Đúng** |

## 3. Bộ lệnh AMQP transaction và API Java

AMQP 0.9.1 định nghĩa các method:

| Method AMQP | Java client | Broker phản hồi | Ý nghĩa |
|---|---|---|---|
| `tx.select` | `channel.txSelect()` | `tx.select-ok` | Đặt channel vào transaction mode |
| `tx.commit` | `channel.txCommit()` | `tx.commit-ok` | Commit thao tác hiện tại |
| `tx.rollback` | `channel.txRollback()` | `tx.rollback-ok` | Bỏ các thao tác transactional chưa commit |
| `confirm.select` | `channel.confirmSelect()` | `confirm.select-ok` | Bật publisher confirms |

Java client biểu diễn một chu kỳ rất ngắn:

```java
try (Channel channel = connection.createChannel()) {
    channel.txSelect(); // Chỉ gọi trên channel transaction

    channel.basicPublish("", "orders.work", props, bytesA);
    channel.basicPublish("", "orders.work", props, bytesB);

    channel.txCommit();
    // Khi hàm trả về thành công, đã nhận tx.commit-ok.

    // Channel vẫn ở transaction mode; transaction mới tự bắt đầu.
    channel.basicPublish("", "orders.work", props, bytesC);
    channel.txRollback(); // C không thuộc lô đã commit trước đó.
}
```

Trong ví dụ:

- A, B thuộc **transaction số 1**; khi `txCommit` thành công, RabbitMQ báo các hiệu lực đã hiển thị và broker nhận trách nhiệm.
- C thuộc **transaction số 2**, vì giao dịch mới bắt đầu sau commit; `txRollback` bỏ publish C chưa commit.
- Không cần gọi lại `txSelect` sau mỗi commit/rollback; channel vẫn transactional.
- Không dùng `confirmSelect` trên channel này.

### 3.1. Transaction là thuộc tính channel, không phải connection

Một connection có thể mở nhiều channel:

```text
TCP Connection X
 ├─ Channel 1: tx.select          → AMQP transaction
 ├─ Channel 2: confirm.select     → Publisher confirms
 └─ Channel 3: basic.consume      → Consumer non-transactional
```

Các channel có **trạng thái độc lập**. Commit trên Channel 1 không “commit tất cả message của Channel 2”. Lệnh confirm ACK từ Channel 2 cũng không báo trạng thái của transaction trên Channel 1.

Trong Java client, không cho nhiều publisher thread ghi đồng thời không kiểm soát lên cùng `Channel`. Một worker sở hữu một channel riêng hoặc dùng cơ chế điều phối/pool phù hợp.

### 3.2. Tại sao không bật cả txSelect và confirmSelect?

Theo tài liệu RabbitMQ, **một transactional channel không thể vào confirm mode; một confirm channel không thể vào transaction mode**. Chúng là hai mode đối lập.

```java
Channel txChannel = connection.createChannel();
txChannel.txSelect();
// txChannel.confirmSelect(); // KHÔNG làm như vậy.

Channel confirmChannel = connection.createChannel();
confirmChannel.confirmSelect();
// confirmChannel.txSelect(); // KHÔNG làm như vậy.
```

Nếu cố bật cả hai trên một channel, broker có thể trả lỗi giao thức/đóng channel. **Không cần gây lỗi này trên production để xác minh**; nếu muốn thử, chỉ dùng channel và queue lab riêng.

## 4. Transaction bao phủ những thao tác nào?

RabbitMQ mô tả transaction semantics cho:

- **`basic.publish`:** publish message.
- **`basic.ack`:** xác nhận message đã giao cho consumer.
- **`basic.reject`:** RabbitMQ hỗ trợ reject transactional từ các phiên bản hiện đại.

Transaction **không** bao phủ:

- Khai báo/xóa exchange, queue, binding hoặc permission.
- Việc **nhận** message qua `basic.consume` hoặc `basic.get`.
- Giao dịch SQL trên database khác.
- Thay đổi trạng thái của dịch vụ HTTP bên ngoài.
- Lệnh quản trị cluster, policy hay kết quả của workflow.

| Tác vụ | Có thuộc RabbitMQ transaction không? | Hệ quả |
|---|---|---|
| Publish A, B trên transactional channel | Có | Commit/rollback được nhóm thao tác trước commit |
| ACK delivery trên channel transaction | Có | ACK được đưa vào transaction, chưa hoàn tất khi chưa commit |
| Reject delivery trên channel transaction | RabbitMQ hỗ trợ | Theo giới hạn giao thức/broker; không thay thế retry policy |
| QueueDeclare/ExchangeDeclare/QueueBind | **Không** | Rollback không xóa topology đã tạo |
| Consumer nhận delivery (`basicGet`) | **Không** | Rollback không trả delivery về Ready ngay |
| Insert hàng `orders` vào PostgreSQL | **Không** | DB cần transaction riêng |
| Gọi payment API hoặc gửi email | **Không** | Phải kiểm soát side effect theo workflow |

### 4.1. Topology thay đổi trong lúc transaction

RabbitMQ lưu ý rằng các thao tác tạo/xóa resources **không transactional**, và semantics khi exchange/queue/binding thay đổi trong lúc một transaction đang dùng chúng là **không xác định**.

Vì vậy, không đưa `queueDeclare`, `queueDelete`, `exchangeBind` vào giữa một transaction rồi kỳ vọng `txRollback` sẽ “hoàn tác toàn bộ topology”.

**Tổ chức đúng:** chuẩn bị/kiểm tra topology trước, chỉ dùng transaction cho các thao tác được hỗ trợ, tách quản lý topology khỏi luồng nghiệp vụ đang gửi.

## 5. ROLLBACK: hủy publish/ACK, nhưng không “đưa message đã consume về queue”

Đây là khác biệt dễ nhầm nhất khi quen với transaction ở cơ sở dữ liệu.

Giả sử queue có một message M. Consumer lấy M qua `basicGet(..., autoAck=false)`, broker giao M cho channel và đánh dấu nó **Unacked**.

```mermaid
sequenceDiagram
    participant C as Consumer transactional channel
    participant B as RabbitMQ
    participant Q as Queue

    C->>B: tx.select
    B-->>C: tx.select-ok
    C->>Q: basic.get(autoAck=false)
    Q-->>C: M, tag=1
    Note over Q: M đã được giao, trạng thái Unacked
    C->>B: basic.ack(tag=1)
    Note over B: ACK nằm trong transaction
    C->>B: tx.rollback
    B-->>C: tx.rollback-ok
    Note over C: ACK bị hủy; M vẫn là delivery chưa ACK
    C->>B: basic.ack(tag=1) + tx.commit
    B-->>C: tx.commit-ok
```

**Chính xác theo RabbitMQ Broker Semantics:**

- Giao thức transactional điều khiển **acknowledgements**, không điều khiển hành động **consuming/getting**.
- `txRollback` **không tự requeue** delivery đã được lấy.
- Sau rollback, consumer trên cùng channel còn có thể ACK/reject delivery đó trong một transaction tiếp theo.
- Nếu channel/connection đóng khi delivery vẫn Unacked, broker có thể tự requeue nó để redeliver.
- Spring listener container có thể **thực hiện thêm reject/requeue** khi rollback một listener; đó là **hành động của framework**, không phải tác dụng tự động của giao thức `tx.rollback`.

### 5.1. Rollback sau khi đã ACK không đồng nghĩa nghiệp vụ rollback

Ví dụ code xử lý message:

```java
channel.txSelect();

GetResponse delivery = channel.basicGet("orders.work", false);
if (delivery != null) {
    long tag = delivery.getEnvelope().getDeliveryTag();

    // Thao tác update DB giả định chạy riêng ở ngoài.
    channel.basicAck(tag, false);

    channel.txRollback(); // Hủy ACK chưa commit.
    // Delivery vẫn đang Unacked trên channel này.

    channel.basicAck(tag, false);
    channel.txCommit(); // Hoàn tất ACK trong transaction mới.
}
```

**Nếu business database đã commit**, lệnh `txRollback` trên RabbitMQ không hoàn tác được database. Khi message được xử lý lại, ứng dụng vẫn cần idempotency.

### 5.2. Trạng thái ACK khi commit thành công có thể phục hồi lại sau broker failure

Một chi tiết ít được chú ý trong [Broker Semantics](https://www.rabbitmq.com/docs/semantics): với transactional ACK, `tx.commit-ok` chứng minh broker **đã nhận acknowledgement**; nó không nhất thiết chứng minh tất cả tác động ACK đã được persist theo cách loại bỏ mọi khả năng redelivery. Nếu broker gặp lỗi sau đó, một message đã ACK theo transaction có thể được giao lại.

**Không dùng transaction để loại bỏ consumer idempotency.**

## 6. Tx.commit-ok có bảo đảm atomicity không?

Câu trả lời đúng cần tách thành hai phần:

1. **Trong hoạt động bình thường:** theo RabbitMQ, `tx.commit-ok` báo các tác động của transaction đã hiển thị và broker **nhận trách nhiệm** về publish.
2. **Trong failure mode:** RabbitMQ **không cung cấp ACID atomicity toàn diện**, kể cả một transaction chỉ liên quan một queue. Một lần broker crash giữa `tx.commit` có thể khiến một số publish của lô xuất hiện sau restart, số khác không.

Đây không phải phỏng đoán: [RabbitMQ Broker Semantics](https://www.rabbitmq.com/docs/semantics) công bố rõ giới hạn này.

### 6.1. Một queue, hai publish

```text
BEGIN TX trên Channel A
  publish M1 → queue Q
  publish M2 → queue Q
COMMIT

Tình huống bình thường: commit-ok, Q nhận M1 và M2.
Nếu broker lỗi ngay trong commit:
  Không có bảo đảm atomicity rằng M1 và M2
  luôn cùng xuất hiện hoặc cùng không xuất hiện sau restart.
```

Điều này khác kỳ vọng ACID “**all-or-nothing**” của SQL transaction.

### 6.2. Một publish fanout tới nhiều queue

```mermaid
flowchart LR
    P["Transactional publisher<br/>publish Event E"] --> X{"Fanout exchange"}
    X --> Q1[("audit.events")]
    X --> Q2[("inventory.events")]
    X --> Q3[("email.events")]
    X -.-> F["Nếu broker fail khi tx.commit:<br/>không có atomicity giữa các queue"]
```

Tài liệu AMQP không hứa atomicity xuyên nhiều queue. RabbitMQ còn không hứa atomicity khi chỉ một queue, nên **không thể** xây hệ thống “chỉ cần transaction là mọi subscriber cùng nhận/không nhận” rồi bỏ qua idempotency và giám sát.

### 6.3. Visibility không giống atomicity

| Khái niệm | Câu hỏi | RabbitMQ transaction |
|---|---|---|
| **Visibility** | Sau `commit-ok`, tác động đã hiển thị chưa? | Theo RabbitMQ, có |
| **Responsibility transfer** | Broker đã chấp nhận trách nhiệm publish chưa? | Theo RabbitMQ, có khi `commit-ok` |
| **Atomicity** | Khi broker crash giữa commit, tất cả hoặc không có gì? | **Không bảo đảm** |
| **Durability** | Message có được giữ theo độ bền queue/delivery mode không? | Phụ thuộc queue type, persistent properties, trạng thái broker |
| **Isolation** | Có các mức SQL READ COMMITTED/SERIALIZABLE không? | Không phải SQL transaction model |
| **Distributed atomicity** | Commit chung DB + broker bằng 2PC/XA? | **Không** |

Do vậy nên nói AMQP transactions trong RabbitMQ **gần với một cơ chế batching + điểm commit** hơn là một transaction ACID đầy đủ.

### 6.4. Nếu commit request bị mất phản hồi?

```mermaid
sequenceDiagram
    participant P as Publisher
    participant B as RabbitMQ
    participant Q as Queue
    P->>B: basic.publish(E1)
    P->>B: tx.commit
    B->>Q: Thực hiện commit, E1 có thể hiển thị
    B--xP: tx.commit-ok mất vì network
    Note over P: UNKNOWN OUTCOME
    P->>B: Reconnect và có thể publish lại E1
    B->>Q: Có khả năng trùng logical event E1
```

**Không nhận `tx.commit-ok` không chứng minh broker đã rollback.** Tình huống cũng giống mất publisher confirm: ứng dụng phải giữ sự kiện ở nguồn bền và retry có idempotency.

## 7. Transaction so với publisher confirms về hiệu năng

RabbitMQ lý giải publisher confirms được đưa vào vì transactions truyền thống quá nặng. Bản thân [tài liệu confirms](https://www.rabbitmq.com/docs/confirms) có ví dụ mức suy giảm throughput rất lớn khi dùng transaction so với cơ chế xác nhận hiệu quả.

**Không hiểu đó là hằng số “luôn chậm hơn đúng 250 lần”.** Mức chênh lệch phụ thuộc payload, durability, loại queue, môi trường mạng, disk/replication, batch size và cách chờ.

### 7.1. Commit mỗi message

```text
tx.select
publish E1 → tx.commit → chờ tx.commit-ok
publish E2 → tx.commit → chờ tx.commit-ok
publish E3 → tx.commit → chờ tx.commit-ok
...
```

Mỗi message phải chờ một vòng lệnh `tx.commit`/`tx.commit-ok`, cộng chi phí xử lý transaction ở broker. Với đường truyền RTT cao, throughput của **một thread tuần tự** bị giới hạn.

### 7.2. Transaction commit theo batch

```text
tx.select
publish E1,E2,...,E100 → tx.commit → chờ commit-ok
publish E101,...,E200 → tx.commit → chờ commit-ok
...
```

Batch giúp giảm số round trip commit. Nhưng:

- Một commit lỗi khiến outcome của cả nhóm publish cần được xử lý.
- Không có ACID atomicity dưới crash để đảm bảo tất cả message trong batch được commit “all or nothing”.
- Một message sai exchange/permission có thể khiến channel lỗi bất đồng bộ.
- Cần giữ event IDs/outbox để xác minh và retry.

### 7.3. Publisher confirm từng message

```text
confirm.select
publish E1 → waitForConfirmsOrDie
publish E2 → waitForConfirmsOrDie
...
```

Vẫn phải chờ từng message, nhưng sử dụng confirm mode thay vì transaction. Nó không hỗ trợ rollback nhưng là lựa chọn nhẹ hơn khi mục tiêu chỉ là xác nhận broker nhận publish.

### 7.4. Publisher confirms theo batch hoặc async

```text
confirm.select
publish E1,E2,...,E100 → waitForConfirmsOrDie một lần

hoặc:

publish E1,E2,... trong bounded window
broker basic.ack(tag,multiple) bất đồng bộ
publisher map seq → eventId
```

Đây thường là hướng hiệu quả cho tải cao, nhưng cần quản lý outstanding, timeout, retries và backpressure.

### 7.5. Bảng so sánh định tính

| Chiến lược | Số lần chờ | Độ phức tạp ứng dụng | Khả năng pipeline | Tình huống dùng |
|---|---|---|---|---|
| Tx commit từng message | Sau mỗi publish | Vừa | Thấp | Cần rollback/transactional semantics, lưu lượng rất thấp |
| Tx commit theo lô | Sau mỗi batch | Vừa | Trong batch | Cần gom thao tác vào transaction và chấp nhận giới hạn atomicity |
| Confirm chờ từng message | Sau mỗi publish | Thấp | Thấp | Lab, script nhỏ, lưu lượng thấp |
| Confirm chờ theo lô | Sau mỗi batch | Vừa | Trong batch | Batch job vừa |
| Async confirms | Không block sau từng publish | Cao hơn | **Tốt** | Publisher throughput cao |
| Không dùng tx hay confirm | Không chờ bảo đảm | Thấp nhưng rủi ro | Cao | Chỉ trường hợp chấp nhận mất message |

## 8. Java lab phần A: tx.commit và tx.rollback trên một queue

Bài lab sử dụng Java client AMQP 0.9.1, một RabbitMQ **riêng cho thực hành** và queue mới có tên ngẫu nhiên. Mục tiêu là thấy:

1. Publish A/B trong một transaction, chưa commit thì queue chưa thấy chúng.
2. `txCommit()` làm A/B hiển thị.
3. Publish C/D rồi `txRollback()`; C/D không được enqueue.
4. Publish E rồi commit; queue có A, B, E.
5. Trên **channel khác**, bật confirms, publish F vào queue thứ hai và chờ confirm.

Tập dữ liệu do bài lab tạo được kiểm tra bằng `queueDeclarePassive(...).getMessageCount()` khi **không có consumer**.

### 8.1. Chuẩn bị broker và dependency

Một broker lab Docker độc lập:

```bash
docker run -d --name rabbitmq-tx-confirm-lab \
  -p 127.0.0.1:5672:5672 \
  -p 127.0.0.1:15672:15672 \
  -e RABBITMQ_DEFAULT_USER=labuser \
  -e RABBITMQ_DEFAULT_PASS=labpass \
  rabbitmq:4.4.1-management
```

Nếu cổng 5672/15672 đã sử dụng, đổi host port và cập nhật client, không thay thế broker đang có hoặc xóa volume của hệ thống khác. User/password mẫu chỉ dùng trong lab cô lập; production cần secret, TLS, phân quyền phù hợp.

Dependency Maven minh họa:

```xml
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.36.0</version>
</dependency>
```

### 8.2. Chương trình đầy đủ

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.UUID;

public final class AmqpTransactionVsConfirmLab {

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername("labuser");
        factory.setPassword("labpass");

        String runId = UUID.randomUUID()
                .toString().substring(0, 8);
        String txQueue = "lab.tx." + runId;
        String confirmQueue = "lab.confirm." + runId;

        try (Connection connection =
                     factory.newConnection("tx-vs-confirms-lab");
             Channel admin = connection.createChannel();
             Channel tx = connection.createChannel();
             Channel confirms = connection.createChannel()) {

            // Topology được khai báo NGOÀI transaction.
            admin.queueDeclare(txQueue, true, false, false, null);
            admin.queueDeclare(confirmQueue, true, false, false, null);

            // Chỉ channel tx ở transaction mode.
            tx.txSelect();

            publish(tx, txQueue, "A");
            publish(tx, txQueue, "B");

            // Chưa tx.commit: A và B chưa hiển thị ở queue.
            requireReady(admin, txQueue, 0);

            tx.txCommit();
            requireReady(admin, txQueue, 2);

            publish(tx, txQueue, "C");
            publish(tx, txQueue, "D");

            tx.txRollback();
            // C và D thuộc transaction bị rollback.
            requireReady(admin, txQueue, 2);

            publish(tx, txQueue, "E");
            tx.txCommit();
            requireReady(admin, txQueue, 3);

            // Confirm mode trên một channel KHÁC.
            confirms.confirmSelect();
            publish(confirms, confirmQueue, "F");
            confirms.waitForConfirmsOrDie(5_000);
            requireReady(admin, confirmQueue, 1);

            // Lấy message để kiểm tra body/messageId.
            List<String> txIds = List.of(
                    getAndAck(admin, txQueue),
                    getAndAck(admin, txQueue),
                    getAndAck(admin, txQueue));

            if (!txIds.equals(List.of("A", "B", "E"))) {
                throw new IllegalStateException(
                        "Unexpected transaction messages: " + txIds);
            }
            if (!"F".equals(getAndAck(admin, confirmQueue))) {
                throw new IllegalStateException(
                        "Confirm queue must contain F");
            }

            requireReady(admin, txQueue, 0);
            requireReady(admin, confirmQueue, 0);

            System.out.println(
                    "PASS: transaction queue contained A,B,E");
            System.out.println(
                    "PASS: confirms queue contained F");
            System.out.println(
                    "Lab queues: " + txQueue + ", " + confirmQueue);

            // Lab tạo queue durable; chỉ xóa đúng hai queue
            // này khi đã hoàn tất kiểm chứng.
        }
    }

    private static void publish(
            Channel channel, String queue, String id)
            throws Exception {

        AMQP.BasicProperties props =
                new AMQP.BasicProperties.Builder()
                        .contentType("text/plain")
                        .contentEncoding("UTF-8")
                        .deliveryMode(2) // Persistent message
                        .messageId(id)
                        .build();

        channel.basicPublish(
                "",              // Default exchange
                queue,           // Route theo tên queue
                props,
                id.getBytes(StandardCharsets.UTF_8));
    }

    private static String getAndAck(
            Channel channel, String queue) throws Exception {
        GetResponse response = channel.basicGet(queue, false);
        if (response == null) {
            throw new IllegalStateException(
                    "No message found in " + queue);
        }

        String id = response.getProps().getMessageId();
        channel.basicAck(
                response.getEnvelope().getDeliveryTag(), false);
        return id;
    }

    private static void requireReady(
            Channel channel, String queue, int expected)
            throws Exception {
        int actual =
                channel.queueDeclarePassive(queue).getMessageCount();
        if (actual != expected) {
            throw new IllegalStateException(
                    queue + " Ready=" + actual
                    + ", expected=" + expected);
        }
    }
}
```

### 8.3. Vì sao dùng ba channel?

| Channel | Chế độ | Trách nhiệm |
|---|---|---|
| `admin` | Không tx, không confirms | Khai báo queue, kiểm tra Ready, lấy và ACK bài lab |
| `tx` | `txSelect()` | Publish A–E, commit/rollback |
| `confirms` | `confirmSelect()` | Publish F và chờ publisher confirm |

Đây là cách tránh trộn hai mode không tương thích. **Lệnh txCommit chỉ áp dụng tới tx channel**, không ảnh hưởng F gửi qua channel confirms.

### 8.4. Kết quả dự kiến

```text
Trước commit A,B:          txQueue Ready = 0
Sau txCommit A,B:           txQueue Ready = 2
Sau txRollback C,D:         txQueue Ready = 2
Sau txCommit E:             txQueue Ready = 3
Sau confirm ACK của F:      confirmQueue Ready = 1
Sau lấy và ACK để kiểm tra: cả hai Ready = 0
PASS: transaction queue contained A,B,E
PASS: confirms queue contained F
```

**Điều kiện của kết quả:** queue mới, không consumer khác, không TTL/overflow/alternate routing ngoài dự kiến, channel hoạt động bình thường. Khi có consumer chạy đồng thời, Ready thay đổi và không còn phản ánh chính xác số publish. Khi broker crash trong `tx.commit`, không sử dụng kết quả của lab ổn định để suy “all-or-nothing”.

### 8.5. Khi nào có thể thất bại?

- Queue bị đổi/xóa trong lúc test.
- Exchange/routing key sai khiến publish không đến queue.
- User thiếu quyền cấu hình/ghi/đọc.
- Mất connection trước khi commit-ok/confirm.
- Broker disk/memory alarm hoặc queue type có cơ chế lưu khác dự kiến.
- Các queue trùng tên với dữ liệu cũ; ví dụ dùng suffix mới để hạn chế.
- Một consumer khác đang nhận message.

Khi test báo lỗi, **đọc lại topology và trạng thái broker trước khi purge/xóa dữ liệu**. Không áp dụng “delete queue rồi thử lại” trên môi trường dùng chung.

## 9. Java lab phần B: tx.rollback không requeue message đã tiêu thụ

Bài lab này mô tả riêng semantics consumer-side. Dùng queue mới, và consumer duy nhất trên **một channel transaction**:

```java
try (Channel admin = connection.createChannel();
     Channel txConsumer = connection.createChannel()) {

    String queue = "lab.tx.consumer."
            + UUID.randomUUID().toString().substring(0, 8);

    admin.queueDeclare(queue, true, false, false, null);

    // Publish ngoài transaction để có một message Ready.
    admin.basicPublish(
            "", queue,
            new AMQP.BasicProperties.Builder()
                    .deliveryMode(2).build(),
            "M1".getBytes(StandardCharsets.UTF_8));

    txConsumer.txSelect();

    // Nhận message là thao tác KHÔNG transactional.
    GetResponse m = txConsumer.basicGet(queue, false);
    if (m == null) {
        throw new IllegalStateException("Expected M1");
    }

    long tag = m.getEnvelope().getDeliveryTag();

    // ACK nằm trong transaction hiện tại.
    txConsumer.basicAck(tag, false);

    // Hủy ACK, KHÔNG hủy việc đã basicGet.
    txConsumer.txRollback();

    // Không lấy lại M1 bằng basicGet trên channel khác
    // để "kiểm chứng rollback": M1 vẫn Unacked ở txConsumer.

    // Có thể ACK lại delivery trong transaction kế tiếp:
    txConsumer.basicAck(tag, false);
    txConsumer.txCommit();

    // Dọn đúng queue lab khi hoàn tất.
}
```

**Chú ý:** đây là snippet bên trong một method đã có biến `connection` (ví dụ factory/connection của chương trình Mục 8). Nó là một **thí nghiệm độc lập**, không trộn vào vòng đời của lớp ở Mục 8.

Nếu bạn muốn M1 được giao lại cho worker khác thay vì ACK lại, hãy dùng cơ chế requeue/reject phù hợp, hoặc đóng channel đang giữ message Unacked. **Không kỳ vọng `tx.rollback` tự thực hiện requeue.**

### 9.1. So sánh Spring rollback listener

Spring AMQP có thể rollback channel transaction **và sau đó chủ động reject/requeue** delivery khi listener thất bại, tùy `defaultRequeueRejected` và container configuration. Do đó thấy message quay lại queue sau listener rollback **không phủ nhận** semantics RabbitMQ: chính Spring đã thực hiện thêm bước xử lý message.

Đừng dùng kết quả Spring listener làm bằng chứng rằng `txRollback` thuần Java client tự requeue.

## 10. Java lab phần C: minh họa chi phí commit và confirm

Bài này không yêu cầu benchmark tuyệt đối. Hãy dùng hai queue lab mới, cùng loại classic/durable, message persistent, broker và payload giống nhau, không consumer:

### 10.1. Tx commit từng message

```java
txChannel.txSelect();

long start = System.nanoTime();

for (int i = 0; i < 100; i++) {
    publish(txChannel, txQueue, "tx-" + i);
    txChannel.txCommit();
}

long elapsed = System.nanoTime() - start;
```

### 10.2. Confirm chờ từng message

```java
confirmChannel.confirmSelect();

long start = System.nanoTime();

for (int i = 0; i < 100; i++) {
    publish(confirmChannel, confirmQueue, "confirm-" + i);
    confirmChannel.waitForConfirmsOrDie(10_000);
}

long elapsed = System.nanoTime() - start;
```

### 10.3. Confirm theo lô

```java
int batchSize = 20;
int inBatch = 0;

long start = System.nanoTime();

for (int i = 0; i < 100; i++) {
    publish(confirmChannel, confirmQueue, "batch-" + i);
    inBatch++;

    if (inBatch == batchSize) {
        confirmChannel.waitForConfirmsOrDie(10_000);
        inBatch = 0;
    }
}
if (inBatch > 0) {
    confirmChannel.waitForConfirmsOrDie(10_000);
}

long elapsed = System.nanoTime() - start;
```

**Trong phép đo đúng**, dùng queue **riêng cho từng mode** hoặc dọn đúng queue lab trước các lượt để tránh Ready lẫn nhau, và không chia sẻ một channel với nhiều publisher threads.

Công thức:

\[
\text{Confirmed throughput} =
\frac{\text{số publish được xác nhận thành công}}
{\text{thời gian đo (giây)}}
\]

Không tính các lần NACK, timeout hoặc no-route như publishes thành công. Lặp nhiều run, loại ảnh hưởng tạo connection/declare topology và log từng message. Đảo thứ tự các chiến lược để hạn chế warm-up/cache bias.

### 10.4. Bảng kết quả cần tự đo

| Chế độ | Số message | Thời gian (s) | Confirmed msg/s | Ghi chú |
|---|---:|---:|---:|---|
| Tx commit từng message | 100 | ... | ... | `txCommit()` mỗi message |
| Tx commit theo batch 20 | 100 | ... | ... | `txCommit()` mỗi 20 message |
| Confirm từng message | 100 | ... | ... | `waitForConfirmsOrDie` mỗi message |
| Confirm batch 20 | 100 | ... | ... | Một wait mỗi 20 message |
| Confirm async window 100 | 100 | ... | ... | Callback, pending map và bounded window |

Điền số liệu từ lần chạy thật. Không suy ra một hệ số hiệu năng bất biến cho mọi phiên bản RabbitMQ hay loại queue.

## 11. Lỗi AMQP transaction và ý nghĩa tx.commit-ok

### 11.1. basic.publish vẫn là frame bất đồng bộ

Trong transaction mode, `basic.publish` và `basic.ack` vẫn là các method bất đồng bộ ở mức giao thức. Một publish tới exchange không tồn tại có thể làm broker đóng channel trước hoặc trong lúc ứng dụng chờ commit; việc `basicPublish(...)` không ném exception tức thì không bảo đảm message hợp lệ.

RabbitMQ thực hiện kiểm tra permission/resource sớm và báo lỗi bất đồng bộ. Do đó cần xử lý:

- `ShutdownSignalException` / channel close.
- Exception từ `txCommit()` hoặc client API tương ứng.
- Transaction có kết quả không rõ do network.
- Logging đủ exchange/routingKey/eventId mà không lộ payload nhạy cảm.

### 11.2. Transaction và mandatory returns

Khi publish `mandatory=true` nhưng không có queue đích, RabbitMQ có thể gửi `basic.return`; theo semantics hiện hành, returned messages liên quan transaction được gửi **trước `tx.commit-ok`**.

Tuy nhiên, đừng dựa vào transaction như một hệ thống đảm bảo message đã vào **đúng queue nghiệp vụ**:

- `tx.commit-ok` không đồng nghĩa một queue cụ thể đã nhận.
- `basic.return` là tín hiệu **không có queue đích** theo routing, không phải consumer ACK.
- Nếu alternate exchange route message sang parking queue, có thể **không có return**.
- Giao thức AMQP 0.9.1 có giới hạn/khuyến nghị riêng với mandatory publish trong transaction; kiểm tra RabbitMQ-specific behavior và version trước khi thiết kế chính sách đảm bảo routing.

### 11.3. Channel lỗi trong transaction phải được tạo lại

Một channel đóng vì lỗi protocol không thể được phục hồi bằng cách gọi tiếp `txRollback` trên chính channel đó. Cần:

1. Đóng/không sử dụng channel lỗi.
2. Giữ các event chưa xác định kết quả trong outbox/source bền.
3. Tạo channel mới, bật mode cần dùng.
4. Tái thử theo chính sách có backoff và idempotency.
5. Cảnh báo lỗi topology hoặc permission cố định thay vì retry vô hạn.

### 11.4. Tx.commit-ok khác publisher confirm về độ chi tiết

`tx.commit-ok` xác nhận **một lần commit transaction**, không có publish sequence number để tương quan từng message trong batch. Nếu commit bị lỗi/timeout, rất khó phân biệt message nào trong nhóm đã xuất hiện sau failure.

Publisher confirms phát ACK/NACK theo publish sequence number: ứng dụng có thể theo dõi **từng publish**; đặc biệt với confirm callbacks, `multiple` cho phép xác nhận một dải sequence mà vẫn có correlation.

**Không nhầm:** publisher confirm ACK của một publish routed vào nhiều queues cũng không tự bảo đảm tất cả consumer đã xử lý; nó chỉ liên quan broker đã nhận trách nhiệm publish theo routing/queue semantics.

## 12. Spring AMQP: channelTransacted và RabbitTransactionManager

Spring AMQP cung cấp lớp trừu tượng để sử dụng AMQP transaction, nhưng **không biến transaction RabbitMQ thành transaction XA**.

### 12.1. Bật transactional channel trong RabbitTemplate

```java
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class RabbitTransactionConfig {

    @Bean
    RabbitTemplate transactedRabbitTemplate(
            ConnectionFactory connectionFactory) {
        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setChannelTransacted(true);
        return template;
    }
}
```

Khi `setChannelTransacted(true)`, Spring dùng transactional channel và quản lý commit/rollback theo phạm vi hoạt động. Nếu không có external transaction, các thao tác template được commit theo cơ chế của framework ở cuối operation.

**Quan trọng:** bean transactional template này được thiết kế cho AMQP transactions. Không trộn publisher-confirm mode trên cùng channel với transaction mode hoặc tự coi `publisher-confirm-type=correlated` và `channelTransacted=true` là một cơ chế chung.

### 12.2. RabbitTransactionManager gom nhiều send trong một Rabbit transaction

`RabbitTransactionManager` quản lý **giao dịch RabbitMQ**, không phải đồng thời RabbitMQ và database.

```java
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.rabbit.transaction.RabbitTransactionManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RabbitTxBeans {

    @Bean
    RabbitTemplate txRabbitTemplate(ConnectionFactory cf) {
        RabbitTemplate template = new RabbitTemplate(cf);
        template.setChannelTransacted(true);
        return template;
    }

    @Bean
    RabbitTransactionManager rabbitTransactionManager(
            ConnectionFactory cf) {
        return new RabbitTransactionManager(cf);
    }
}
```

Một service dùng `TransactionTemplate` và **RabbitTransactionManager được chọn rõ ràng**:

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.rabbit.transaction.RabbitTransactionManager;
import org.springframework.stereotype.Service;
import org.springframework.transaction.support.TransactionTemplate;

@Service
public class RabbitTxBatchPublisher {
    private final RabbitTemplate rabbit;

    private final TransactionTemplate transactionTemplate;

    public RabbitTxBatchPublisher(
            RabbitTemplate txRabbitTemplate,
            RabbitTransactionManager rabbitTransactionManager) {
        this.rabbit = txRabbitTemplate;
        this.transactionTemplate =
                new TransactionTemplate(rabbitTransactionManager);
    }

    public void publishTwoMessages(String first, String second) {
        transactionTemplate.executeWithoutResult(status -> {
            rabbit.convertAndSend("", "orders.work", first);
            rabbit.convertAndSend("", "orders.work", second);

            // Không gọi txCommit trực tiếp tại đây.
            // TransactionTemplate/manager sẽ commit theo scope.
        });
    }
}
```

Đoạn code yêu cầu queue `orders.work` tồn tại và bean/tên injection không mâu thuẫn với các template/transaction manager khác trong application. Trong dự án có nhiều `RabbitTemplate` hay `PlatformTransactionManager`, nên dùng `@Qualifier` tương ứng.

**Giới hạn:** một Spring transaction scope giúp gom các thao tác Rabbit, **không hứa atomicity toàn diện khi broker crash trong commit**. Nếu DB transaction cũng tham gia, phải xác định rõ ai là transaction manager và cách commit order được điều phối.

### 12.3. Spring listener transacted và rollback

```java
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class TransactionalListenerConfig {

    @Bean
    SimpleRabbitListenerContainerFactory transactedListenerFactory(
            ConnectionFactory cf) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(cf);
        factory.setChannelTransacted(true);
        factory.setPrefetchCount(10);
        return factory;
    }
}
```

Sau đó, listener có thể tham chiếu `containerFactory="transactedListenerFactory"`. Khi listener lỗi, Spring rollback transaction và xử lý delivery không được ACK theo error policy/container configuration, có thể reject/requeue.

**Không nhầm:** trong RabbitMQ thuần, `txRollback` không requeue việc đã nhận; Spring container có thể thực hiện thêm một thao tác reject/requeue để tạo hành vi phù hợp với listener transaction.

### 12.4. Spring @Transactional kết hợp với DB có bảo đảm tất cả hoặc không gì?

**Không.** Spring AMQP transaction synchronization với database sử dụng cơ chế được gọi là **Best Efforts 1 Phase Commit**. Nó **không phải distributed two-phase commit/XA**.

Giả sử ứng dụng:

1. Mở database transaction.
2. Insert order.
3. Publish RabbitMQ trong synchronized AMQP transaction.
4. Commit database thành công.
5. RabbitMQ commit thất bại.

Kết quả có thể là **đơn hàng đã có trong DB nhưng event chưa được RabbitMQ xác nhận**. Hoặc có trạng thái mơ hồ khi kết nối mất.

Spring AMQP còn lưu ý một số lỗi ở giai đoạn **after-completion** của transaction synchronization có thể chỉ được log nếu không bật cơ chế capture/check phù hợp; cần đối chiếu version và kiểm thử failure mode.

### 12.5. Vì sao RabbitTransactionManager không hỗ trợ XA?

Tài liệu Spring nêu rõ `RabbitTransactionManager` không tham gia XA transaction với database. Đặt một annotation `@Transactional` không tự động biến message publish và SQL INSERT thành một transaction nguyên tử.

Nếu cần bảo đảm đơn hàng đã lưu thì event cuối cùng sẽ được gửi, cách thiết kế thường là **transactional outbox**, không phải tăng độ phức tạp giao dịch RabbitMQ để cố giả lập 2PC.

## 13. Giải pháp đáng tin cậy cho DB + RabbitMQ: transactional outbox

Tình huống quan trọng nhất thường là **dual write**:

```text
BEGIN SQL transaction
  INSERT orders ...
COMMIT SQL

PUBLISH OrderCreated đến RabbitMQ
```

Nếu process chết **sau SQL COMMIT nhưng trước khi publish**, hệ thống có order mà không có event.

Thử đảo thứ tự:

```text
PUBLISH OrderCreated
BEGIN SQL
  INSERT orders ...
ROLLBACK SQL
```

Có thể có event nhưng đơn hàng không tồn tại. **AMQP transaction không loại bỏ được cả hai khoảng trống**, vì nó không commit chung với SQL DB.

### 13.1. Outbox trong cùng SQL transaction

```mermaid
flowchart LR
    API["Order API"] --> TX["DB transaction:<br/>orders + outbox"]
    TX --> DB[("Database")]
    DB --> RELAY["Outbox relay"]
    RELAY -->|"Publish with confirm"| B{"RabbitMQ"}
    B --> Q[("orders.events")]
    B -->|"ACK/NACK"| RELAY
    RELAY -->|"Mark sent on ACK"| DB
    Q --> C["Idempotent consumer"]
```

Lưu order và outbox event trong **cùng SQL transaction**:

```sql
BEGIN;

INSERT INTO orders (order_id, state)
VALUES ('O-1001', 'CREATED');

INSERT INTO outbox_events (
    event_id, aggregate_id, event_type, payload, status
) VALUES (
    'E-1001', 'O-1001', 'OrderCreated',
    '{"orderId":"O-1001"}', 'NEW'
);

COMMIT;
```

Bảng/cột ở đây minh họa; schema production cần khóa, thời gian, lease, retry schedule và retention.

Relay đọc outbox rồi publish với **eventId ổn định**; đợi publisher confirm; chỉ đánh dấu gửi khi broker xác nhận và routing policy hợp lệ.

### 13.2. Outbox với confirms, không nhất thiết cần tx.select

Một relay có thể dùng:

```java
publisherChannel.confirmSelect();

publisherChannel.basicPublish(
        "orders.events",
        "order.created",
        propertiesWithEventId,
        eventBody);

publisherChannel.waitForConfirmsOrDie(10_000);

outboxRepository.markPublished(eventId);
```

Đây là mẫu tuần tự đơn giản. Với throughput cao, relay nên dùng batch/async publisher confirms và bounded outstanding window; nhưng vẫn giữ outbox làm nguồn dữ liệu bền.

### 13.3. Không nhận confirm ≠ chắc chắn publish thất bại

```mermaid
sequenceDiagram
    participant R as Outbox relay
    participant B as RabbitMQ
    participant Q as Queue
    R->>B: publish E-1001
    B->>Q: Accept E-1001
    B--xR: Publisher confirm ACK bị mất
    Note over R: Outbox E-1001 vẫn NEW/UNKNOWN
    R->>B: Retry E-1001 (same eventId)
    B->>Q: Có thể có bản E-1001 thứ hai
```

Vì message có thể được phát lại, consumer phải idempotent. Một cách làm là unique constraint theo `(consumer_name, event_id)` cùng business transaction.

### 13.4. Consumer idempotency

```sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(100) NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
```

Khi nhận event:

1. Bắt đầu transaction DB của consumer.
2. Thử thêm khóa xử lý cho `(consumer_name,eventId)`.
3. Nếu khóa đã tồn tại: side effect đã được xử lý theo policy → không lặp, ACK delivery.
4. Nếu insert thành công: thực hiện business update **trong cùng transaction**.
5. Commit rồi consumer ACK.
6. Nếu ACK mất, redelivery sẽ thấy khóa đã tồn tại và không lặp side effect.

**Không suy rằng publisher confirms, AMQP tx hoặc consumer ACK tự tạo exactly-once giữa nhiều hệ thống**.

## 14. Cấu hình transaction và confirms trong Spring: tránh chồng lấn

Một ứng dụng có thể có nhiều publisher workflows. Hãy tách rõ:

| Luồng | Cách cấu hình |
|---|---|
| Legacy flow cần Rabbit transaction | Dedicated `RabbitTemplate` với `channelTransacted=true` |
| Publisher tiêu chuẩn cần ACK/NACK | `publisherConfirmType=CORRELATED` + `CorrelationData` |
| Script chờ confirm đơn giản | `publisherConfirmType=SIMPLE` và scoped `RabbitTemplate.invoke(...)` |
| Consumer transacted listener | Listener container `channelTransacted=true` theo cấu hình phù hợp |
| DB + message consistency | SQL outbox transaction + relay publisher confirms |

### 14.1. Ví dụ correlated confirms trong Spring AMQP

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: labuser
    # Password qua SPRING_RABBITMQ_PASSWORD
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

```java
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

public final class ConfirmedEventPublisher {
    private final RabbitTemplate template;

    public ConfirmedEventPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public CorrelationData send(String eventId, String payload) {
        CorrelationData correlation = new CorrelationData(eventId);

        template.convertAndSend(
                "orders.events",
                "order.created",
                payload,
                message -> {
                    message.getMessageProperties()
                           .setMessageId(eventId);
                    return message;
                },
                correlation);

        // Trả correlation cho caller theo dõi future/confirm.
        // Không đánh dấu outbox SENT ngay tại đây.
        return correlation;
    }
}
```

Caller cần kiểm tra confirm ACK/NACK và returns, xử lý timeout/UNKNOWN; code chỉ minh họa cách tương quan từng logical event. Khi đã dùng Spring correlated confirms, không thêm `setChannelTransacted(true)` vào chính template này.

### 14.2. Channel cache và các mode khác nhau

Khi Spring quản lý channel, không tạo/đóng một TCP connection cho mỗi message. CachingConnectionFactory tái sử dụng connection/channel; nhưng một channel đã vào transaction mode không thể chuyển thành confirm mode.

Nếu một application có cả hai workflow, đảm bảo cấu hình **tách biệt và thực sự kiểm soát channel mode** qua đúng factory/template; không dựa vào giả định thay boolean ở giữa các lần gửi sẽ biến channel đã sử dụng thành channel mode mới.

Trong những dự án phức tạp, có thể cấu hình connection factories riêng để cô lập transactional publishing và confirm publishing khi cần; kiểm tra lifecycle/pool và test đường thực tế trước khi áp vào production.

## 15. Khi nào thực sự nên chọn AMQP transaction?

Với RabbitMQ hiện đại, AMQP transaction là lựa chọn có phạm vi sử dụng khá hẹp.

### 15.1. Có thể phù hợp

- Hệ thống cũ đã dùng transaction channel và có đầy đủ regression tests.
- Cần nhóm publish + consumer ACK cùng trên một AMQP channel và chấp nhận semantics RabbitMQ.
- Một script hoặc workflow rất thấp tải muốn thử nghiệm rollback các publish **trước commit**.
- Bài học cần hiểu giao thức AMQP 0.9.1 và giới hạn giữa transactional ACK với requeue.
- Có requirement tích hợp framework đã có transaction handling, và nhóm hiểu rõ đây **không phải XA/ACID**.

### 15.2. Thường không phải lựa chọn tốt nhất

- Chỉ cần biết publish thành công hay không → **publisher confirms**.
- Cần throughput hàng nghìn/hàng chục nghìn message/s → **batch hoặc async confirms**.
- Muốn đảm bảo DB và RabbitMQ commit atomically → **transactional outbox**.
- Muốn fanout nhiều queue luôn “all-or-nothing” dưới broker crash → **AMQP transactions không bảo đảm**.
- Muốn rollback SQL bằng `txRollback` → **không thể**.
- Muốn một message consumer đã lấy được tự động requeue khi `txRollback` → **không phải giao thức RabbitMQ thuần**.

### 15.3. Bảng quyết định nhanh

| Yêu cầu | Lựa chọn ưu tiên | Kiểm tra bổ sung |
|---|---|---|
| Event ít, xác nhận gửi rõ ràng | Confirm từng message | Mandatory returns, timeout, outbox nếu quan trọng |
| Relay outbox throughput vừa | Confirm theo batch | NACK/timeout cho cả batch, consumer idempotency |
| Relay tải cao, mỗi event cần correlation | Async confirms | Sequence map, bounded window và backpressure |
| Muốn bỏ publish chưa commit trong một channel | AMQP transaction | Không đòi ACID atomicity dưới crash |
| Muốn rollback delivery đã consume | Explicit reject/requeue hoặc container policy | `tx.rollback` không tự requeue |
| Đảm bảo order DB → eventual event publish | Outbox + publisher confirms | Relay retry, idempotency và observability |
| Cần một consumer xử lý tác vụ theo thứ tự | SAC/sharding theo khóa | Pre-fetch, failover, business version |
| Queue đầy/nack | Backpressure + retry | Drop-head vs reject-publish, DLQ/parking |

## 16. Quan sát hiệu năng và độ an toàn

Giám sát AMQP transaction và publisher confirms **bằng chỉ số riêng**, không dùng chung số “ACK”.

| Metric/tín hiệu | Câu hỏi |
|---|---|
| `rabbitmq_tx_commit_total` | Bao nhiêu lần transaction commit được yêu cầu? |
| `rabbitmq_tx_commit_latency_seconds` | Commit latency p50/p95/p99 ra sao? |
| `rabbitmq_tx_rollback_total` | Có bao nhiêu lần rollback có chủ đích? |
| `publisher_confirms_ack_total` | Bao nhiêu publishes được broker ACK? |
| `publisher_confirms_nack_total` | Publish bị NACK vì sao? |
| `publisher_confirm_latency_seconds` | Broker xác nhận publish mất bao lâu? |
| `publisher_returns_total` | Có message no-route không? |
| `publisher_outstanding_count` | Có bao nhiêu publish đang chờ confirm? |
| `outbox_unsent_total` | Có backlog công việc bền chưa được gửi? |
| `messages_ready` / `messages_unacknowledged` | Queue đang tích lũy hay consumer giữ nhiều delivery? |
| `disk_free`, memory alarms, flow control | Broker có bottleneck khiến commit/confirm chậm không? |
| `queue_type`, quorum availability | Persistence/replication có tác động latency không? |

**Tên metric là gợi ý cho hệ thống telemetry tự triển khai**, không khẳng định RabbitMQ Prometheus exporter mặc định cung cấp đúng mọi tên trên.

### 16.1. Tính throughput thực tế

\[
\text{Throughput (message/s)} =
\frac{\text{Message được xác nhận thành công}}
{\text{Khoảng thời gian đo}}
\]

Đối với tx commit một lô 100 messages, **một commit-ok ≠ một message**. Cần đếm số message đã đưa vào lô commit thành công; nếu commit lỗi/UNKNOWN, không coi cả lô là 100 message thành công.

Đối với publisher confirms, đếm ACK theo sequence và xử lý `multiple=true` đúng cách.

### 16.2. Các biến phải giữ cố định khi benchmark

- RabbitMQ server/client version.
- Loại queue classic/quorum, durability, replication.
- Delivery mode persistent/transient.
- Payload size và message properties.
- Network/TLS topology và khoảng cách publisher–broker.
- Số channel/threads, batch size, outstanding window.
- Số queue đích và topology bindings.
- Disk/memory pressure, tác vụ khác trên broker.
- Thời điểm đo, warm-up và số lần lặp.
- Return rate, NACK, timeout và lỗi channel.

Không so sánh “tx permanent queue” với “confirm transient queue” rồi khẳng định khác biệt đều đến từ transaction.

### 16.3. Security trong lab và production

- Dùng vhost/resource riêng cho các bài thử rollback/commit.
- Không để các test cố ý làm broker lỗi hoặc gây disk pressure trên production.
- Credentials lab chỉ dùng local; production dùng secrets và TLS.
- Producer cần quyền publish vào exchange, consumer cần quyền read queue, admin/declare có quyền phù hợp.
- Không log body nhạy cảm hoặc dùng eventId làm high-cardinality metric labels.
- Không xóa durable queue production chỉ để dọn message của một thí nghiệm.

## 17. Các hiểu lầm thường gặp và cách sửa

| Hiểu lầm | Điều đúng |
|---|---|
| “Tx trong RabbitMQ giống transaction SQL ACID” | RabbitMQ không bảo đảm ACID atomicity khi crash, kể cả một queue |
| “Tx rollback tự requeue message đã lấy” | Chỉ rollback ACK; việc nhận message không transactional |
| “Tx commit làm rollback được DB” | AMQP tx không điều khiển DB transaction |
| “RabbitTransactionManager làm XA với PostgreSQL” | Không; Spring gọi phối hợp đó là best-efforts one-phase commit |
| “Tx và confirms dùng chung channel được” | Hai mode loại trừ nhau |
| “tx.commit-ok có publish sequence cho từng message” | Không; commit-ok xác nhận commit, không phải callback per-message |
| “Publisher confirm ACK nghĩa là consumer đã ACK” | Hai cơ chế độc lập |
| “Tx commit một batch luôn atomic trên mọi queue” | Không có bảo đảm atomicity dưới broker crash |
| “Channel không báo lỗi ngay lúc basicPublish thì chắc publish được” | Publish là asynchronous frame; lỗi có thể đến sau |
| “Commit-ok thất lạc nghĩa là transaction thất bại” | Outcome có thể UNKNOWN |
| “Mọi commit đều chậm hơn confirm chính xác 250 lần” | Hệ số phụ thuộc workload/phiên bản/batch; benchmark mới biết |
| “Thêm batch tx tạo exactly-once” | Có thể retry/duplicate; consumer vẫn phải idempotent |
| “Spring listener rollback chứng minh tx.rollback tự requeue” | Spring có thể chủ động reject/requeue sau rollback |

## 18. Bài tập thực hành cuối bài

### Bài tập 1 — Dự đoán commit/rollback

Queue `Q` trống, không consumer. Một channel đã gọi `txSelect`.

```text
publish A
publish B
txCommit
publish C
publish D
txRollback
publish E
txCommit
```

Câu hỏi:

1. Sau commit thứ nhất, Q có bao nhiêu message?
2. Sau rollback thứ hai, Q có những message nào?
3. Sau commit E, Q có những message nào?
4. Có cần gọi lại `txSelect` sau commit thứ nhất không?
5. `txRollback` có làm undo queueDeclare không?

**Đáp án:** sau commit 1 có A,B; rollback bỏ C,D; sau commit E có A,B,E. Không phải gọi lại txSelect; queueDeclare không transactional.

### Bài tập 2 — Transactional consumer ACK

Một consumer gọi `basicGet(autoAck=false)` lấy M1, sau đó `basicAck(tag,false)` và `txRollback`. Điều gì xảy ra?

- Message có tự quay lại Ready không?
- Channel còn có thể ACK/reject tag đó không?
- Nếu channel đóng trước ACK mới, có khả năng message được redeliver không?
- Tại sao Spring listener rollback có thể cho kết quả khác?

**Đáp án:** rollback hủy ACK; việc get không bị rollback. Delivery vẫn Unacked, có thể ACK/reject tiếp trên channel còn mở; khi channel đóng, RabbitMQ có thể requeue. Spring có bước reject/requeue bổ sung.

### Bài tập 3 — Lỗi broker giữa commit

Một publisher transaction có ba publish tới một queue. Broker lỗi trong `tx.commit`. Sau restart, ứng dụng thấy chỉ một message.

Giải thích:

1. Điều này có mâu thuẫn với bảo đảm atomicity RabbitMQ công bố không?
2. Có nên xóa toàn bộ outbox vì “đã gọi txCommit” không?
3. Nếu retry ba message, consumer cần cơ chế gì?
4. Nếu publish fanout tới hai queue, có cần thiết kế xử lý partial success không?

**Gợi ý:** RabbitMQ không bảo đảm atomicity trong failure mode; không xác nhận thì giữ nguồn bền và retry idempotent.

### Bài tập 4 — So sánh thông lượng

Cho kết quả đo giả định:

| Phương pháp | 1.000 message | Thời gian |
|---|---:|---:|
| Tx commit từng message | 1.000 | 12 s |
| Tx commit 50 message/lần | 1.000 | 2 s |
| Confirm từng message | 1.000 | 4 s |
| Confirm batch 50 | 1.000 | 0,5 s |

Tính msg/s mỗi phương pháp. Có được kết luận “RabbitMQ luôn nhanh hơn 24 lần khi dùng confirm batch” không? Vì sao cần lặp phép đo và giữ cố định queue type, payload, network và broker load?

**Đáp án:** ~83,3; 500; 250; 2.000 msg/s theo bảng. Không thể suy tỉ lệ bất biến từ dữ liệu giả định.

### Bài tập 5 — Lựa chọn thiết kế DB + RabbitMQ

Một hệ thống lưu đơn vào PostgreSQL rồi phát event.

1. Nếu sử dụng `@Transactional` bao cả SQL insert và `RabbitTemplate.convertAndSend`, có đảm bảo XA không?
2. Nếu DB commit thành công nhưng Rabbit commit thất bại, chuyện gì xảy ra?
3. Thiết kế outbox nào giúp không bỏ sót event?
4. Khi relay nhận ACK nhưng crash trước khi cập nhật outbox, consumer xử lý duplicate thế nào?
5. Khi có alternate exchange, vì sao confirm ACK vẫn không đủ để nói event vào queue nghiệp vụ?

### Bài tập 6 — Chọn API chính xác

Ghép yêu cầu với API:

| Yêu cầu | Gợi ý |
|---|---|
| Hủy C,D chưa commit sau khi đã commit A,B | `txRollback` trên transactional channel |
| Chờ broker xác nhận từng publish | `confirmSelect` + `waitForConfirmsOrDie` |
| Theo dõi ACK/NACK từng publish ở tải lớn | Confirm callback + `getNextPublishSeqNo` |
| Transaction Rabbit trong Spring | `setChannelTransacted(true)` và `RabbitTransactionManager` khi cần scope |
| Tránh mất event giữa DB commit và publish | Transactional outbox |
| Hoàn tất một consumer delivery | `basicAck` trên receiving channel |

### Bài tập 7 — Kiểm thử lỗi không phá hủy dữ liệu thật

Thiết kế test có vhost riêng để mô phỏng:

1. Basic publish tới exchange không tồn tại.
2. Tx commit sau khi gửi message, tắt client connection để làm mất kết quả (không được kết luận chắc outcome).
3. Publisher confirms timeout khi broker chậm.
4. Message fanout tới hai queue, một consumer bị lỗi.
5. Outbox retry và consumer idempotency.

**Chỉ kiểm thử trên môi trường riêng.** Không dừng node, đổi policy hoặc xóa volume của cluster sản xuất để tạo failure mode.

## 19. Checklist triển khai hệ thống thật

- [ ] Hiểu rõ transaction AMQP 0.9.1 và publisher confirms là **hai channel modes không tương thích**.
- [ ] Không gọi `confirmSelect` trên channel đã `txSelect`, hoặc ngược lại.
- [ ] Nếu cần tx, dùng `txCommit`/`txRollback` đúng scope channel.
- [ ] Không đưa queue/exchange/binding declaration vào yêu cầu rollback.
- [ ] Biết `txRollback` không requeue delivery đã basicGet/basicConsume.
- [ ] Không giả định ACID atomicity khi broker crash giữa commit.
- [ ] Không dùng Rabbit transaction để khẳng định DB+broker atomic.
- [ ] Dùng publisher confirms khi mục tiêu là nhận ACK/NACK publishing.
- [ ] Nếu dùng confirms async, theo dõi từng sequence/channel generation và `multiple`.
- [ ] Xử lý `basic.return`/mandatory, không coi ACK là đã vào đúng business queue.
- [ ] Có eventId và outbox/source bền cho message quan trọng.
- [ ] Timeout hoặc mất response được coi là UNKNOWN, không chắc chắn rollback.
- [ ] Consumer idempotent khi retry, reconnect và redelivery.
- [ ] Có retry/backoff và cảnh báo, không tạo retry storm.
- [ ] Spring `channelTransacted` và `RabbitTransactionManager` được dùng có chủ đích.
- [ ] Không coi Spring best-efforts transaction synchronization là XA/2PC.
- [ ] Benchmark riêng theo queue type, payload, transaction/confirm mode, batch size.
- [ ] Giám sát commit/confirm latency, errors, backlog, disk/memory alarms.
- [ ] Không dùng messageId làm label metric cardinality cao; logs không lộ secrets/PII.
- [ ] Có quy trình shutdown và replay an toàn với outbox.
- [ ] Đã diễn tập failure modes trong lab, không làm ảnh hưởng broker chung.
- [ ] Lập tài liệu để đội vận hành biết workflow nào transactional, workflow nào confirm-based.

## 20. Tổng kết và tài liệu tham khảo

**Sáu kết luận quan trọng:**

1. **AMQP transaction** dùng `tx.select`, `tx.commit` và `tx.rollback` để quản lý publish/ack trên một channel; **publisher confirms** dùng `confirm.select` và ACK/NACK theo publish sequence. **Không thể bật cả hai trên cùng channel**.
2. **Rollback publish chưa commit** là tính năng transaction; publisher confirms không có rollback. Nhưng **rollback ACK không tự requeue message đã tiêu thụ**.
3. **RabbitMQ không bảo đảm ACID atomicity trong broker-failure scenario**, kể cả với một queue; fanout/multiple queues còn có rủi ro partial effects. Transaction gần với cơ chế batching hơn SQL transaction.
4. **`tx.commit-ok` không chứng minh consumer hoàn tất hay database đã commit**. Khi response mất, outcome có thể không rõ và retry có thể tạo duplicate.
5. **Publisher confirms thường hiệu quả hơn** cho việc xác nhận gửi; batch/streaming cho throughput tốt hơn việc chờ hoặc commit từng message. Chọn cách dùng theo workload đo được.
6. **DB + RabbitMQ consistency nên dựa vào outbox và consumer idempotency**, không dựa vào một flag Spring `@Transactional` hoặc AMQP transaction để tạo XA.

Tài liệu chính thức nên đọc theo phiên bản broker/framework cụ thể:

1. [RabbitMQ — Broker Semantics](https://www.rabbitmq.com/docs/semantics): bảng các tác động transactional, rollback consumed delivery, thiếu atomicity kể cả single queue, `tx.commit-ok`.
2. [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): phạm vi confirms, ACK/NACK, mâu thuẫn giữa transactional và confirm mode, hiệu năng.
3. [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): network failure, message safety, retry và duplicate.
4. [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): publisher confirms, returns, unroutable messages và flow control.
5. [RabbitMQ — AMQP 0.9.1 Compatibility](https://www.rabbitmq.com/docs/specification): giới hạn giao thức transaction và nhiều queues.
6. [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): channel, publisher callbacks, recovery và thread safety.
7. [RabbitMQ Tutorial #7 — Publisher Confirms (Java)](https://www.rabbitmq.com/tutorials/tutorial-seven-java): confirm từng message, theo batch và bất đồng bộ.
8. [Spring AMQP — Transactions](https://docs.spring.io/spring-amqp/reference/amqp/transactions.html): `channelTransacted`, `RabbitTransactionManager`, Best Efforts 1 Phase Commit, rollback/requeue.
9. [Spring AMQP — AmqpTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): confirms/returns, `RabbitTemplate` và cấu hình transactional.
10. [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): độ bền, replication và giới hạn vận hành.

Hiểu rõ **AMQP transaction khác publisher confirms ở khả năng rollback, phạm vi xác nhận và hiệu năng** giúp hệ thống dùng RabbitMQ đúng mục đích: tận dụng publisher confirms để gửi sự kiện tin cậy, dùng transaction chỉ khi thật sự cần và không bao giờ đánh đồng transaction channel với giao dịch database hay exactly-once nghiệp vụ.
