# Message priority và cấu hình theo loại queue, phiên bản RabbitMQ

> **Chương:** Thứ tự và ưu tiên  
> **Bài học:** Message priority và cấu hình theo loại queue, phiên bản RabbitMQ  
> **Module:** INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ — xây dựng hệ thống nhắn tin bất đồng bộ với RabbitMQ, hiểu exchange, queue, binding, routing và cơ chế gửi nhận qua Java hoặc Spring AMQP. Nội dung thực hành gồm publisher confirm, consumer acknowledgement, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm.

## 1. Mục tiêu học tập

Một hệ thống xử lý đơn hàng nhận nhiều tác vụ cùng lúc: kiểm tra gian lận khẩn cấp, cập nhật đơn hàng thông thường và thống kê nền. Muốn tác vụ khẩn cấp được **phân phát trước** những message ít quan trọng đang chờ, publisher có thể gán AMQP message property `priority`. Tuy nhiên, điều này **không** tự bảo đảm tác vụ đó *hoàn tất trước* — và cách RabbitMQ hiểu message priority **thay đổi theo queue type và phiên bản**.

Sau bài này, bạn có thể:

1. Phân biệt **message priority**, **consumer priority**, thứ tự enqueue, thứ tự dispatch, thứ tự ACK/commit nghiệp vụ và SLA.
2. Cấu hình **classic priority queue** bằng `x-max-priority` khi declare queue; đặt `BasicProperties.priority` khi publish bằng Java.
3. Giải thích vì sao classic queue không ưu tiên message nếu thiếu `x-max-priority`, dù publisher gán priority.
4. So sánh phiên bản quorum queue: **trước 4.0 không ưu tiên**, **4.0–4.2 hai nhóm normal/high theo tỷ lệ tương đối 2:1**, **4.3 trở lên 32 mức strict (0–31)**.
5. Hiểu `x-max-priority` **không cấu hình quorum queue**; quorum tự có cơ chế priority theo phiên bản.
6. Dự đoán ảnh hưởng của prefetch, competing consumers, in-flight Unacked, redelivery, TTL, max-length và dead-letter đến thứ tự quan sát.
7. Thiết kế phương án chống **starvation** và tách queue ưu tiên cao/thấp khi cần bảo đảm tài nguyên cho mỗi lớp công việc.
8. Thực hành Java 17/Maven và Spring AMQP: so sánh classic thường, classic priority và quorum; kiểm tra queue type và broker version.
9. Dùng Management UI/CLI/API để xác nhận cấu hình thực, ghi nhận kết quả có điều kiện, không suy từ một lần chạy rằng broker bảo đảm FIFO toàn hệ thống.
10. Thiết kế publisher confirms, manual ACK, event ID/idempotency và retry phù hợp khi dùng priority queues trong cluster.

**Tiêu chí nghiệm thu:** Với **classic queue mới, trống**, có `x-max-priority=4` và **chưa có consumer**, publish lần lượt `low(1)`, `medium(2)`, `high(4)`, sau đó mới dùng một consumer tuần tự lấy các delivery: thường nhận **high → medium → low**. Với một classic queue **không** khai báo `x-max-priority`, cùng ba publish thường được lấy theo thứ tự **low → medium → high**. Với quorum, kết luận phải **có nhãn phiên bản**, không dùng mặc định kết quả classic để suy ra quorum.

> **Ranh giới bài học:** “priority” là **ưu tiên dispatch message đang chờ**, không là cam kết thời hạn tuyệt đối, không hứa message sau cùng có priority cao sẽ luôn tới consumer trước các message priority thấp đã được giao, và không tự tạo exactly-once business effects.

## 2. Tách năm khái niệm thường bị gọi chung là “thứ tự”

```mermaid
flowchart LR
    P["Publisher"] -->|"1. Publish order"| E{"Exchange / routing"}
    E -->|"2. Enqueue order"| Q[("RabbitMQ Queue\npriority scheduling")]
    Q -->|"3. Dispatch order"| C1["Consumer A"]
    Q -->|"3. Dispatch order"| C2["Consumer B"]
    C1 -->|"4. Processing / DB commit"| DB[("Business DB")]
    C2 -->|"4. Processing / DB commit"| DB
    C1 -.->|"5. ACK order"| Q
    C2 -.->|"5. ACK order"| Q
```

| Khái niệm | Ý nghĩa | Điều KHÔNG thể suy ra |
|---|---|---|
| **Publish order** | Thứ tự producer gọi `basicPublish`. | Thứ tự được commit nghiệp vụ khi có nhiều producer/connection. |
| **Enqueue order** | Thứ tự broker đưa các message vào một queue. | Mọi queue nhận cùng thứ tự khi nhiều publisher/route. |
| **Dispatch order** | Thứ tự broker **giao** message từ queue cho consumers. | Thứ tự hoàn thành tác vụ trên consumers. |
| **Completion/commit order** | Thứ tự tác dụng phụ ở DB/API hoàn tất. | Một worker xử lý nhanh hơn worker khác chỉ vì priority. |
| **ACK order** | Thứ tự broker nhận consumer acknowledgements. | Không luôn bằng dispatch/commit order, đặc biệt với concurrency. |

Message priority có thể thay đổi **dispatch order** của message **còn Ready**. Nó không thu hồi những delivery đã gửi, không preempt một CPU task đang chạy và không tự sắp xếp lại transaction DB.

### 2.1 Priority là thuộc tính message, không phải routing key

Ví dụ payload:

```json
{
  "eventId": "evt-urgent-001",
  "eventType": "risk.review.requested",
  "orderId": "order-1001",
  "schemaVersion": 1
}
```

AMQP properties do publisher đặt:

```java
AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
        .messageId("evt-urgent-001")
        .contentType("application/json")
        .deliveryMode(2)
        .priority(4)
        .build();
```

- `priority=4` là property của message ở AMQP 0-9-1.
- Routing key (ví dụ `risk.review`) giúp exchange quyết định **queue nào nhận message**.
- `x-max-priority` (classic) quyết định queue có **bao nhiêu mức ưu tiên** để sắp xếp.
- Consumer priority (`x-priority` trên consumer) là chuyện khác: chọn **consumer nào được ưu tiên nhận**, không phải mức độ quan trọng của payload.

### 2.2 Một message có thể route đến nhiều queue với hành vi khác nhau

```text
Topic exchange "business.events"
  ├── classic normal queue (không x-max-priority)
  │   → đối xử tương tự FIFO theo điều kiện bình thường
  ├── classic priority queue (x-max-priority=4)
  │   → lập lịch dispatch theo message.priority
  └── quorum queue
      → semantics phụ thuộc RabbitMQ version
```

**Cùng một publish** với `priority=4` có thể có **dispatch order khác nhau** giữa ba queue. Bản thân exchange không “nâng hàng ưu tiên” theo routing key; **queue implementation** thực hiện việc chọn message tiếp theo.

## 3. Ma trận hỗ trợ theo loại queue và phiên bản RabbitMQ

Phải kiểm tra **phiên bản broker đang chạy** trước khi viết acceptance test hay migration plan.

| Queue type / RabbitMQ version | Message priority | Cách bật | Semantics quan trọng |
|---|---|---|---|
| **Classic**, các phiên bản có hỗ trợ priority queue | Có, dải property `0..255` | Queue argument `x-max-priority` là số nguyên dương `1..255` | Priority chưa set mặc định 0, giá trị vượt maximum bị clamp xuống maximum. |
| **Classic thông thường** (thiếu `x-max-priority`) | **Không ưu tiên** | Không có priority scheduling | Publisher vẫn gửi property nhưng queue không dùng để chọn dispatch. |
| **Quorum trước RabbitMQ 4.0** | **Không hỗ trợ message priorities** | Không có bật ưu tiên bằng `x-max-priority` | Không được dựa vào priority cho business SLA. |
| **Quorum RabbitMQ 4.0–4.2** | Hai nhóm **normal/high** | Được hỗ trợ tự động, **không** cần `x-max-priority` | Priority `0..4` (hoặc unset) là normal, `5..255` là high; phục vụ tỷ lệ tương đối **2 high : 1 normal** khi cả hai nhóm có backlog. |
| **Quorum từ RabbitMQ 4.3** | **Strict priority, 32 mức (0..31)** | Mặc định hỗ trợ, **không** cần `x-max-priority` | Giá trị lớn hơn 31 được clamp thành 31; không set priority mặc định **4**, có ngoại lệ redelivery/returned messages. |
| **RabbitMQ Streams** | **Không xem là AMQP priority queue** | Stream có ordering/offset/retention riêng | Thiết kế stream consumer group/partition, không áp `x-max-priority` hoặc logic dequeue classic. |

**Thông tin phiên bản quan trọng:** RabbitMQ **4.3** phát hành ngày **23/04/2026**, bổ sung 32 mức strict message priority cho quorum queue. Nếu tài liệu hoặc ứng dụng được triển khai trên 4.0/4.1/4.2, kết luận “quorum có 32 mức strict” **không đúng** với node đó. RabbitMQ 3.13 (hoặc cũ hơn 4.0) cũng không thể dùng cơ chế message priority quorum như 4.x.

Nguồn đối chiếu phiên bản:

- [RabbitMQ — Priority Support in Queues](https://www.rabbitmq.com/docs/priority) (tài liệu hiện hành).
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues) (cơ chế quorum).
- [RabbitMQ — 4.3 release announcement, 23/04/2026](https://www.rabbitmq.com/blog/2026/04/23/rabbitmq-4.3-release).
- [RabbitMQ — Quorum Queues 4.1](https://www.rabbitmq.com/docs/4.1/quorum-queues) (hai nhóm priority).

**Trước khi nâng cấp:** không chỉ thay dependency Java/Spring rồi suy broker đã thay semantics. Message priority được broker thực hiện và **phụ thuộc broker version của queue leader/runtime**, do đó cần kiểm tra cluster/node deployment, tính tương thích và behavior thực tế.

### 3.1 Sơ đồ quyết định

```mermaid
flowchart TD
    A["Cần message priority?"] --> B{"Queue type"}
    B -->|"Classic"| C{"Queue khai báo x-max-priority?"}
    C -->|"Không"| D["Không ưu tiên\nFIFO trong điều kiện cơ bản"]
    C -->|"Có"| E["Classic priority queue\nclamp 0..max"]
    B -->|"Quorum"| V{"RabbitMQ version?"}
    V -->|"Trước 4.0"| F["Không có message priority"]
    V -->|"4.0 - 4.2"| G["2 nhóm normal/high\n2:1 fair share"]
    V -->|"4.3 trở lên"| H["32 mức strict 0..31\nunset = 4"]
    B -->|"Stream"| I["Thiết kế offset/partition\nkhông dùng AMQP queue priority"]
```

## 4. Classic queue: khai báo `x-max-priority` và gán property

### 4.1 Khai báo priority queue

```java
import com.rabbitmq.client.Channel;
import java.util.Map;

channel.queueDeclare(
        "lab.priority.classic.q",
        true,   // durable
        false,  // exclusive
        false,  // autoDelete
        Map.of(
                "x-queue-type", "classic",
                "x-max-priority", 4
        )
);
```

- `x-max-priority` **chỉ áp dụng cho classic priority queue**; giá trị positive integer từ 1 đến 255.
- Thực tế thường dùng **2–4 mức** (ví dụ 0,1,2,3/4) thay vì 100 hoặc 255.
- Một queue classic không có `x-max-priority` **không tự ưu tiên**, dù message có `priority` property.
- Giá trị publisher gửi lớn hơn queue maximum bị **clamp**: queue có max=4 thì property 8 được xếp tương đương mức 4.
- Message không mang property priority được classic queue xem là **mức 0**.
- Với cùng priority và điều kiện không có concorrency/requeue, dispatch thường giữ thứ tự enqueue tương ứng; không nhầm thành cam kết globally strict FIFO.

### 4.2 Gửi message với `BasicProperties.priority`

```java
AMQP.BasicProperties urgentProps =
        new AMQP.BasicProperties.Builder()
                .messageId("evt-urgent-001")
                .contentType("application/json")
                .deliveryMode(2)
                .priority(4)
                .build();

channel.basicPublish(
        "", // default exchange
        "lab.priority.classic.q",
        urgentProps,
        "{\"eventId\":\"evt-urgent-001\",\"level\":\"urgent\"}"
            .getBytes(java.nio.charset.StandardCharsets.UTF_8)
);
```

`priority` của AMQP basic properties là unsigned byte về mặt giao thức, nên giữ giá trị trong `0..255`. Java Client có thể dùng `Integer` trên builder, nhưng **đừng gửi giá trị ngoài dải hợp lệ** hoặc giả định broker sẽ áp giá trị âm/cực lớn theo ý muốn.

### 4.3 Vì sao không dùng policy để tạo `x-max-priority`?

RabbitMQ **không hỗ trợ đặt số mức message priority classic qua dynamic policy**. Lý do: số mức priority là cấu hình nội bộ của queue tại thời điểm khai báo, không thể thay đổi an toàn như TTL/max-length policy trong thời gian queue đã tồn tại.

```bash
# ĐÚNG: x-max-priority khai báo lúc tạo classic queue bằng client.
# SAI VỀ Ý TƯỞNG: dùng set_policy để "nâng" classic queue
# đang tồn tại thành priority queue động.
```

Nếu queue đã tồn tại với arguments khác, việc redeclare đổi `x-max-priority` có thể phát sinh `406 PRECONDITION_FAILED` và đóng channel; **không xóa queue đang chứa đơn hàng chỉ để đổi cấu hình**. Kế hoạch migration xem mục 14.

### 4.4 Cost model: càng nhiều mức càng nhiều overhead

Classic priority queue duy trì cấu trúc hàng đợi nội bộ theo các mức priority, làm tăng CPU, RAM, số Erlang processes và overhead quản trị. Giới hạn 255 **không có nghĩa nên dùng 255 mức**.

| Số mức lựa chọn | Lợi ích | Chi phí/rủi ro |
|---|---|---|
| **2–4 mức** | Phù hợp nhiều phân hạng nghiệp vụ, dễ đo SLA. | Overhead vừa phải, dễ test starvation. |
| **5–10 mức** | Chi tiết hơn trong một số miền. | Khó phân biệt lợi ích, tốn thêm memory/scheduling. |
| **Hàng chục/hàng trăm mức** | Trông như có control tốt hơn. | Overhead đáng kể, khó vận hành, không đảm bảo completion order. |

Không tự gán priority từ số tiền đặt hàng hoặc user-provided input chưa kiểm soát; dùng mapping có giới hạn để tránh một tenant luôn chiếm ưu tiên cao nhất.

## 5. Quorum queue trước RabbitMQ 4.0: không có message priority

Quorum queue được thiết kế cho durability/replication, nhưng trong các phiên bản **trước 4.0** message priority chưa được hỗ trợ. Nếu publisher gửi `BasicProperties.priority(9)`, không nên kỳ vọng queue sẽ dispatch theo priority.

```java
channel.queueDeclare(
        "lab.priority.quorum.q",
        true, false, false,
        Map.of("x-queue-type", "quorum")
);
```

Đoạn declare tạo queue quorum theo quyền và phiên bản phù hợp, nhưng **không tự mang priority semantics của 4.3 vào broker 3.x**. Tùy feature/version, properties có thể được nhận mà không tạo ưu tiên như mong muốn.

**Hướng xử lý với broker cũ:** tách queue theo lớp ưu tiên (`jobs.high`, `jobs.normal`), cấp consumer capacity riêng, hoặc lên kế hoạch nâng cấp broker và kiểm thử tương thích; không cố thêm `x-max-priority` vào quorum để “bật”.

## 6. Quorum RabbitMQ 4.0–4.2: hai nhóm tương đối, không strict 32 mức

Các phiên bản 4.0, 4.1 và 4.2 áp dụng hai nhóm message priority:

| AMQP `priority` publisher | Nhóm quorum 4.0–4.2 |
|---|---|
| Không set | **Normal** |
| 0, 1, 2, 3, 4 | **Normal** |
| 5, 6, 7, ..., 255 | **High** |

Khi cả hai nhóm có message chờ, queue **ưu tiên tương đối** high:normal khoảng **2:1**. Đây không phải phân biệt 6 hơn 5, hoặc 200 hơn 20, và cũng không phải quy tắc “tất cả high được xử lý xong mới đến normal”.

```text
RabbitMQ 4.0–4.2, nếu cả hai nhóm có backlog:
  high, high, normal, high, high, normal, ...
(Ý tưởng tỷ lệ 2:1; không phải timeline tuyệt đối trong mọi thử nghiệm)
```

**Tính công bằng tương đối:** normal tiếp tục có cơ hội dispatch khi high có backlog liên tục. Tuy nhiên thứ tự thật còn chịu ảnh hưởng prefetch, arrival timing, requeue, consumer concurrency và cả chi tiết về thứ tự enqueue; đừng viết test đòi mỗi nhóm 3 message luôn phải có thứ tự tuyệt đối cố định.

### 6.1 `x-max-priority` không quyết định hai nhóm này

Đối với quorum 4.0–4.2, không cần x-arguments để bật message priority. Setting `x-max-priority=4` **không** biến quorum thành classic queue với 4 mức và không đổi ngưỡng normal/high. Hãy giữ queue declaration chỉ với `x-queue-type=quorum`, rồi dùng priority property trên publish.

### 6.2 Ví dụ chuyển từ classic sang quorum

Nếu một hệ thống classic có `x-max-priority=4` với mức 0/1/2/4, sau migration sang quorum 4.2, **tất cả đều thuộc normal**. Ứng dụng sẽ thấy các priority lớp nghiệp vụ không còn được phân biệt như trước.

Do đó kiểm tra queue type và broker version **trước khi migration**; không suy “đổi queue sang quorum sẽ tự tốt hơn vì có durability”.

## 7. Quorum RabbitMQ 4.3+: strict priority 32 mức

Từ RabbitMQ **4.3**, quorum queues có **32 mức priority (0 đến 31)**, được hỗ trợ mặc định.

- Priority cao hơn được ưu tiên dispatch hơn priority thấp khi message đang có ở queue.
- Mức ngoài dải phía trên bị **clamp xuống 31**.
- **Không set `priority` → mức mặc định 4**, khác với classic mặc định 0.
- **Không dùng `x-max-priority`**; quorum luôn có dải 0–31 theo phiên bản này.
- Management UI có thể hiển thị **message counts theo từng priority**, giúp điều tra starvation.
- **Message trả về (requeue qua reject/nack/modify)** là ngoại lệ quan trọng: chúng vào **returns queue** và được xử lý theo thứ tự returned, **không còn được sắp xếp theo priority gốc** theo semantics quorum 4.3.
- TTL scanning trong quorum có thể hoạt động theo từng priority; không mang hạn chế expired low-priority của classic như một quy tắc chung.

### 7.1 So sánh 4.2 và 4.3 bằng một bộ thông điệp

| Message | Property priority | Quorum 4.2 | Quorum 4.3+ |
|---|---:|---|---|
| A | 1 | Normal | 1 |
| B | 4 | Normal | 4 |
| C | 5 | High | 5 |
| D | 8 | High | 8 |
| E | 31 | High | 31 |
| F | 80 | High | 31 (clamped) |
| G | Không set | Normal | 4 |

Trong 4.2, C/D/E/F **cùng nhóm high**. Trong 4.3+, E/F **cùng mức 31** và được ưu tiên hơn D/C, rồi G/B, rồi A — miễn là chúng đều đang chờ và không chịu tác động của returned messages/prefetch.

**Không khẳng định F (80) nhanh hơn E (31):** cả hai đều được clamp vào 31.

### 7.2 Sự thay đổi không chỉ là API

Khi nâng cấp cluster từ 4.2 lên 4.3:

- Cùng `priority=8` giờ có thể **thực sự xếp trước** `priority=5`, thay vì nằm cùng high bucket.
- Một stream liên tục message `priority=31` có thể **làm message priority thấp bị chờ vô thời hạn** (starvation) nếu không có giới hạn nguồn vào/capacity riêng.
- Message không đặt priority nhận default **4**; kiểm tra tác động với những sự kiện cũ không có property.
- Returned messages không tuân thứ tự strict gốc; test NACK/redelivery riêng.
- Việc tăng khả năng điều tiết khiến **SLO của normal/low** cần được theo dõi chặt hơn.

Nguồn chính thức: [RabbitMQ 4.3 highlights](https://www.rabbitmq.com/blog/2026/04/23/rabbitmq-4.3-release) và [Priority Support in Queues](https://www.rabbitmq.com/docs/priority).

## 8. Những tương tác khiến priority không giống thứ tự hoàn thành

### 8.1 Prefetch và Unacked: message đã giao không bị “thu hồi”

Giả sử consumer đã nhận 10 message low priority với `basic.qos(10)`; tất cả đang Unacked. Sau đó publisher gửi một message high priority.

```text
Consumer prefetch=10
Unacked: L1 L2 L3 L4 L5 L6 L7 L8 L9 L10
Ready: H1(priority cao)

→ H1 phải chờ slot ACK/giải phóng prefetch.
→ Queue không giành lại L1..L10 đang được xử lý.
```

Nếu consumer prefetch=1, high message vẫn phải chờ một low đang xử lý xong/ACK, nhưng giảm số low in-flight chiếm chỗ. Đổi lại, prefetch quá thấp có thể giảm throughput khi network RTT/handler latency lớn.

**Lựa chọn prefetch là trade-off giữa throughput và độ trễ message khẩn cấp**, không đơn thuần “prefetch càng lớn càng nhanh”.

### 8.2 Consumer bắt đầu chạy khi queue còn trống

Nếu consumer đang chờ và RabbitMQ giao message ngay khi publish, message low có thể đi thẳng tới consumer **trước khi** high được publish. Priority chỉ có cơ hội reorder những message **đang chờ trong queue**. Lab phải **publish đủ ba message trước khi mở consumer** mới giúp quan sát scheduler rõ.

### 8.3 Competing consumers và completion order

```text
Queue dispatch (theo priority): H1 → M1 → L1
Consumer A nhận H1, xử lý 8 giây
Consumer B nhận M1, xử lý 1 giây
Consumer C nhận L1, xử lý 200 ms

Completion: L1 → M1 → H1
```

Không thể từ dispatch priority suy “hàng khẩn cấp chắc chắn hoàn tất trước” nếu có nhiều workers, DB locks, API timeouts hay task duration khác nhau.

### 8.4 Requeue/redelivery

Consumer `basicNack(tag,false,true)` hoặc mất connection trước ACK làm message có thể quay về queue. Điều này có thể xáo trộn thứ tự và tạo duplicate delivery.

**Quorum 4.3 returned messages** có quy tắc riêng: message được đưa vào returned queue theo thứ tự được trả về, **không tiếp tục được sắp theo AMQP priority gốc** trong returned queue. Không dùng priority để yêu cầu retry phải luôn chen lên trước các message mới.

### 8.5 TTL và max-length

- **Classic priority queue:** expired message ở priority thấp có thể còn xuất hiện trong queue metrics cho tới khi tới đầu hàng đợi tương ứng; chúng không được giao cho consumer sau khi hết hạn.
- **Quorum 4.3+** có priority-aware TTL scans nên không áp hạn chế classic theo cùng cách.
- **Queue max-length với drop-head:** RabbitMQ có thể loại message ở đầu queue để giữ giới hạn; **message priority cao cũng có thể bị drop** khi message priority thấp mới đến. Priority **không phải chính sách retention hay chống mất dữ liệu**.

### 8.6 Priority không giải quyết external side effect

Một consumer xử lý payment có priority 31 nhưng ACK trước DB commit vẫn có thể mất tác vụ. Ngược lại, nếu DB commit xong mà mất consumer ACK, message có thể redeliver và làm side effect trùng. Dùng publisher confirms, manual ACK sau commit và event ID/idempotency **độc lập** với priority.

## 9. Chọn message priority hay tách nhiều queue?

Priority trong **một** queue phù hợp khi các lớp công việc dùng cùng logic xử lý và cần mức ưu tiên dispatch nhẹ. Nhưng nếu yêu cầu **SLA cách biệt**, ví dụ fraud alert phải xử lý trong 1 giây còn notification nền có thể chờ 10 phút, một priority queue duy nhất thường khó kiểm soát tài nguyên và fairness.

### 9.1 Starvation của lớp ưu tiên thấp

```text
Queue gồm:
  priority 31: H1,H2,H3,...  liên tục đến
  priority 1:  L1,L2,L3,...  tiếp tục chờ

Quorum 4.3+: strict high-priority scheduling
→ L1 có thể không được dispatch trong thời gian dài vô hạn
nếu luôn có H còn chờ.
```

RabbitMQ 4.3+ quorum dùng strict scheduling: **không có phần chia tỷ lệ mặc định** bảo đảm low được một slot sau N lần high. Cách quorum 4.0–4.2 tương đối 2:1 giúp normal có cơ hội hơn; classic priority queue có cơ chế luân chuyển các sub-queue giúp giảm nguy cơ starvation, nhưng **không** suy ra low sẽ luôn đáp ứng latency SLA.

### 9.2 Ba queue và worker capacity tách biệt

```mermaid
flowchart LR
    P["Producer"] --> R{"Routing by job class"}
    R --> HQ[("jobs.critical")]
    R --> MQ[("jobs.normal")]
    R --> LQ[("jobs.bulk")]
    HQ --> HC["Critical worker pool\nreserved capacity"]
    MQ --> MC["Normal worker pool"]
    LQ --> LC["Bulk worker pool"]
    HC --> D[("Business DB / API")]
    MC --> D
    LC --> D
```

Lợi ích:

- Có thể **dành tài nguyên riêng** cho critical workload.
- Cấu hình queue type, retry/DLQ, prefetch và concurrency riêng.
- Có metric backlog/oldest age/SLO rõ theo lớp.
- Không phải chia sẻ một tập priority scheduler nếu nhu cầu cách biệt lớn.

Đánh đổi: thêm queue, binding, consumer processes, capacity allocation và cấu hình vận hành. Cũng cần kiểm soát việc lớp high dùng hết **tài nguyên downstream chung** (DB pool/API rate limit), vì tách queue không tự tạo isolation nếu cùng backend bị quá tải.

### 9.3 Consumer priority không phải message priority

RabbitMQ cũng hỗ trợ **consumer priorities**: một consumer/subscription có thể được đăng ký với argument `x-priority`. Broker có thể ưu tiên **consumer có priority cao** khi phân phát message, không nhất thiết đọc message có `BasicProperties.priority` cao trước.

Ví dụ Java:

```java
Map<String, Object> consumerArgs = Map.of(
        "x-priority", 10
);

channel.basicConsume(
        queueName,
        false,
        consumerArgs,
        (consumerTag, delivery) -> {
            // Xử lý rồi ACK đúng tag/channel.
            process(delivery.getBody());
            channel.basicAck(
                    delivery.getEnvelope().getDeliveryTag(), false);
        },
        consumerTag -> {
            System.out.println("Consumer cancelled: " + consumerTag);
        }
);
```

Đây là **đoạn minh họa**; method `process` do ứng dụng định nghĩa và phải commit trước ACK. Consumer priority dùng cho phân bổ delivery giữa những consumers có thể nhận, **không làm message property priority thành mặc định của queue**. Trong RabbitMQ 4.x, quorum queues cũng hỗ trợ consumer priorities, song có các lưu ý riêng khi kết hợp single active consumer.

### 9.4 Bảng lựa chọn kiến trúc

| Yêu cầu | Phương án nên cân nhắc | Vì sao |
|---|---|---|
| Có ba mức urgent/normal/bulk nhưng cùng handler và throughput vừa | Classic `x-max-priority=3/4` hoặc quorum 4.3+ | Ít queue, điều chỉnh dispatch theo priority property. |
| Cần bảo đảm mỗi class có capacity riêng | Nhiều queue + worker pools | Tránh high traffic lấy toàn bộ slot của low. |
| Broker quorum 4.2 nhưng cần nhiều hơn hai nhóm | Tách queues hoặc nâng cấp và kiểm thử 4.3+ | Quorum 4.2 chỉ có normal/high. |
| Nhiều tác vụ high liên tục nhưng low phải có SLA | Nhiều queue, weighted scheduling ở ứng dụng | Quorum 4.3+ strict có starvation risk. |
| Cần hàng triệu sự kiện và replay theo offset | RabbitMQ Streams/partitioned streams | Priority queue không thay thế log replay. |
| Chỉ cần ưu tiên worker khỏe hơn nhận trước | Consumer priority | Ưu tiên consumer chứ không đổi thứ tự message. |
| Cần giữ thứ tự theo từng order/aggregate | Partition/route theo aggregate key + giới hạn concurrency | Priority có thể làm message thứ hai đi trước message thứ nhất. |

## 10. Lab Java 17 — quan sát classic thường, classic priority và quorum

Lab dùng **RabbitMQ Java Client 5.x** với các queue riêng. Chủ đích chọn sequence publish trước rồi mới drain để kết quả priority có cơ hội xuất hiện rõ ràng.

### 10.1 Topology

```mermaid
flowchart TB
    P["Java Publisher\nBasicProperties.priority"] -->|"Default exchange"| F[("lab.priority.008.classic.fifo.q\nclassic, không priority")]
    P -->|"Default exchange"| C[("lab.priority.008.classic.priority.q\nclassic, x-max-priority=4")]
    P -->|"Default exchange"| Q[("lab.priority.008.quorum.q\nquorum, priority tùy version")]
    F --> A["Lab read/ACK"]
    C --> A
    Q --> A
```

| Tên queue | Queue type | Arguments | Điều chứng minh |
|---|---|---|---|
| `lab.priority.008.classic.fifo.q` | classic | `x-queue-type=classic`, không `x-max-priority` | Priority property **không đổi dispatch**. |
| `lab.priority.008.classic.priority.q` | classic | `x-queue-type=classic`, `x-max-priority=4` | Message Ready được ưu tiên trong mức 0..4. |
| `lab.priority.008.quorum.q` | quorum | `x-queue-type=quorum` | Cùng thuộc tính nhưng semantics theo 3.x, 4.0–4.2 hoặc 4.3+. |
| `lab.priority.008.prefetch.q` | classic | `x-queue-type=classic`, `x-max-priority=4` | Chứng minh high phải chờ low đã giao Unacked khi prefetch=1. |

Queue là **durable**; event giả lập dùng persistent message và publisher confirms. Lab không có consumer chạy nền. Tên queue không trùng bài khác; **không** thay/xóa queue của ứng dụng thật.

### 10.2 Các lệnh của chương trình

| Mode | Thao tác |
|---|---|
| `setup-classic` | Tạo hai classic queue so sánh và queue prefetch. |
| `setup-quorum` | Tạo quorum queue riêng; **không** đặt `x-max-priority`. |
| `broker-version` | In broker version trả qua connection properties; dùng để chọn kỳ vọng. |
| `send fifo` | Gửi `LOW(1)`, `MEDIUM(2)`, `HIGH(4)` tới classic FIFO. |
| `send priority` | Gửi cùng ba message tới classic priority. |
| `send quorum` | Gửi cùng ba message tới quorum (kiểm tra version). |
| `send-buckets quorum` | Gửi nhiều message normal/high phân loại 4.0–4.2. |
| `send-unset priority` / `send-unset quorum` | Gửi message không set priority, priority 1 và 2 để so sánh default của queue type. |
| `inspect <alias>` | Passive declare queue và in Ready, số consumer subscriptions. |
| `read <alias>` | Lấy/ACK lần lượt các message Ready, in body/priority gốc; **thao tác làm thay đổi queue**. |
| `prefetch-demo` | Tạo low đã được dispatch và giữ Unacked; publish high rồi mở gate ACK để quan sát high phải chờ slot. |

### 10.3 Maven project

```text
rabbitmq-message-priority-lab/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── demo/
                └── MessagePriorityLab.java
```

`pom.xml` minh họa Java 17:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>demo</groupId>
    <artifactId>rabbitmq-message-priority-lab</artifactId>
    <version>1.0-SNAPSHOT</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>com.rabbitmq</groupId>
            <artifactId>amqp-client</artifactId>
            <version>5.25.0</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.5.1</version>
            </plugin>
        </plugins>
    </build>
</project>
```

Dependency version là ví dụ cho mục đích học; dự án thật nên dùng version/BOM đã quản lý, kiểm tra security compatibility, Java client và broker release.

### 10.4 Trước khi chạy: kiểm tra phiên bản chính xác

```bash
rabbitmqctl version
rabbitmq-diagnostics status
```

Hoặc tại Management UI, tìm phiên bản node đang kết nối. Cluster có thể có phiên bản khác nhau trong giai đoạn upgrade; không chạy test kết luận strict priority khi queue leader/cluster chưa ở trạng thái nâng cấp được hỗ trợ.

**Không cố tình tạo quorum 4.3 semantics trên broker 4.2 bằng x-arguments.** Lab sẽ in version broker, nhưng việc xác định expectation và support vẫn thuộc về người chạy theo version thực.

## 11. Mã Java — từ topology tới publisher confirms

Lưu **các block mã ở mục 11.1–11.3** nối tiếp vào **một file** `src/main/java/demo/MessagePriorityLab.java`. Block đầu mở class, block cuối sẽ đóng class. Để không che mất hành vi priority, code chỉ gửi một publish rồi đợi publisher confirm trước message tiếp theo, không chạy consumer đến khi publish batch kết thúc.

### 11.1 Class, kết nối và khai báo queue

```java
package demo;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Map;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicBoolean;

public final class MessagePriorityLab {

    private static final String PREFIX = "lab.priority.008.";
    private static final String CLASSIC_FIFO =
            PREFIX + "classic.fifo.q";
    private static final String CLASSIC_PRIORITY =
            PREFIX + "classic.priority.q";
    private static final String QUORUM =
            PREFIX + "quorum.q";
    private static final String PREFETCH =
            PREFIX + "prefetch.q";

    private static String env(String name, String fallback) {
        String value = System.getenv(name);
        return value == null || value.isBlank()
                ? fallback : value;
    }

    private static ConnectionFactory factory() {
        ConnectionFactory cf = new ConnectionFactory();
        cf.setHost(env("RABBITMQ_HOST", "127.0.0.1"));
        cf.setPort(Integer.parseInt(
                env("RABBITMQ_PORT", "5672")));
        cf.setVirtualHost(env("RABBITMQ_VHOST", "/"));
        cf.setUsername(env("RABBITMQ_USER", "guest"));
        cf.setPassword(env("RABBITMQ_PASS", "guest"));
        cf.setRequestedHeartbeat(30);
        return cf;
    }

    private static String queueName(String alias) {
        return switch (alias) {
            case "fifo" -> CLASSIC_FIFO;
            case "priority" -> CLASSIC_PRIORITY;
            case "quorum" -> QUORUM;
            case "prefetch" -> PREFETCH;
            default -> throw new IllegalArgumentException(
                    "Unknown queue alias: " + alias);
        };
    }

    private static void setupClassic(Channel channel)
            throws Exception {

        channel.queueDeclare(
                CLASSIC_FIFO, true, false, false,
                Map.of("x-queue-type", "classic"));

        channel.queueDeclare(
                CLASSIC_PRIORITY, true, false, false,
                Map.of(
                        "x-queue-type", "classic",
                        "x-max-priority", 4));

        channel.queueDeclare(
                PREFETCH, true, false, false,
                Map.of(
                        "x-queue-type", "classic",
                        "x-max-priority", 4));

        System.out.println(
                "Declared CLASSIC FIFO, CLASSIC PRIORITY and PREFETCH");
    }

    private static void setupQuorum(Channel channel)
            throws Exception {

        channel.queueDeclare(
                QUORUM, true, false, false,
                Map.of("x-queue-type", "quorum"));

        System.out.println(
                "Declared QUORUM without x-max-priority");
    }

    private static void brokerVersion(Connection connection) {
        Object version =
                connection.getServerProperties().get("version");
        System.out.println("RabbitMQ server version=" + version);
        System.out.println(
                "Verify major/minor and queue type before "
                + "asserting quorum priority behavior.");
    }

    private static AMQP.BasicProperties properties(
            String eventId, Integer priority) {

        AMQP.BasicProperties.Builder b =
                new AMQP.BasicProperties.Builder()
                        .messageId(eventId)
                        .contentType("application/json")
                        .contentEncoding("UTF-8")
                        .deliveryMode(2);

        if (priority != null) {
            if (priority < 0 || priority > 255) {
                throw new IllegalArgumentException(
                        "priority outside AMQP 0..255");
            }
            b.priority(priority);
        }
        return b.build();
    }

    private static String body(String eventId, Integer priority) {
        String label = priority == null
                ? "unset"
                : Integer.toString(priority);

        return """
                {"eventId":"%s","declaredPriority":"%s"}
                """.formatted(eventId, label).trim();
    }
```

### 11.2 Publisher có confirms và mandatory returns

```java
    private static void sendBatch(
            Connection conn,
            String alias,
            String mode) throws Exception {

        String queue = queueName(alias);

        try (Channel channel = conn.createChannel()) {
            channel.confirmSelect();

            AtomicBoolean returned = new AtomicBoolean(false);

            channel.addReturnListener(message -> {
                returned.set(true);
                System.err.println(
                        "BASIC.RETURN messageId="
                        + message.getProperties().getMessageId()
                        + " reason=" + message.getReplyText());
            });

            Integer[] values;
            if ("send".equals(mode)) {
                values = new Integer[] {1, 2, 4};
            } else if ("send-unset".equals(mode)) {
                values = new Integer[] {null, 1, 2};
            } else if ("send-buckets".equals(mode)) {
                values = new Integer[] {1, 6, 2, 8, 3, 30, 4, 12};
            } else {
                throw new IllegalArgumentException(
                        "Unknown publishing mode: " + mode);
            }

            for (int i = 0; i < values.length; i++) {
                Integer priority = values[i];
                String eventId =
                        mode + "-" + alias + "-M" + (i + 1);

                returned.set(false);

                channel.basicPublish(
                        "",           // default exchange
                        queue,        // route đúng queue name
                        true,         // mandatory
                        properties(eventId, priority),
                        body(eventId, priority)
                                .getBytes(StandardCharsets.UTF_8));

                channel.waitForConfirmsOrDie(5_000);

                if (returned.get()) {
                    throw new IllegalStateException(
                            "Message was unroutable: " + eventId);
                }
                System.out.println(
                        "Confirmed publish: " + eventId
                        + " priority=" + priority);
            }
        }
    }

    private static void inspect(Channel channel, String alias)
            throws Exception {
        String queue = queueName(alias);
        AMQP.Queue.DeclareOk info =
                channel.queueDeclarePassive(queue);

        System.out.println(
                queue + ": Ready=" + info.getMessageCount()
                + ", consumer subscriptions="
                + info.getConsumerCount());

        System.out.println(
                "Ready != Total; use Management UI/CLI/API "
                + "to inspect Unacked and effective queue arguments.");
    }

    private static void readAndAck(
            Channel channel, String alias) throws Exception {

        String queue = queueName(alias);

        System.out.println(
                "Reading (and ACKing!) messages from " + queue);

        int received = 0;
        while (received < 100) {
            GetResponse delivery = channel.basicGet(queue, false);
            if (delivery == null) {
                break;
            }

            Integer priority =
                    delivery.getProps().getPriority();

            String body = new String(
                    delivery.getBody(),
                    StandardCharsets.UTF_8);

            System.out.printf(
                    "Received #%d, priority property=%s, "
                    + "redelivered=%s, body=%s%n",
                    received + 1,
                    priority == null ? "unset" : priority.toString(),
                    delivery.getEnvelope().isRedeliver(),
                    body);

            // Lab không có database business side effect:
            // đọc xong thì ACK để dọn delivery.
            channel.basicAck(
                    delivery.getEnvelope().getDeliveryTag(), false);
            received++;
        }

        System.out.println(
                "Received and ACKed " + received + " lab messages");
    }
```

**Điểm phân biệt:** một publisher confirm ACK chỉ nói broker đã xác nhận publish; **không** nói consumer đã xử lý. Lab `read` là thao tác **tiêu thụ/ACK thật**, không phải “peek”. Nó sẽ làm queue Ready giảm; chỉ chạy sau khi đã ghi nhận số liệu cần quan sát.

**Giới hạn callback lab:** mỗi lượt gửi một publish và chờ confirm, nên `AtomicBoolean returned` đủ để minh họa. Với many in-flight publishes production, cần correlate `basic.return` với message ID và publisher confirm với channel sequence number hoặc Spring `CorrelationData`; không dùng boolean toàn cục để kết luận cho nhiều message đồng thời.

### 11.3 Mã Java tiếp theo — prefetch demo, command-line và đóng class

```java
    private static void sendSingle(
            Connection conn,
            String queue,
            String eventId,
            int priority) throws Exception {

        try (Channel publisher = conn.createChannel()) {
            publisher.confirmSelect();
            publisher.basicPublish(
                    "", queue, true,
                    properties(eventId, priority),
                    body(eventId, priority)
                            .getBytes(StandardCharsets.UTF_8));
            publisher.waitForConfirmsOrDie(5_000);
        }
    }

    private static void prefetchDemo(Connection conn)
            throws Exception {

        try (Channel consumer = conn.createChannel()) {
            AMQP.Queue.DeclareOk before =
                    consumer.queueDeclarePassive(PREFETCH);

            if (before.getMessageCount() != 0
                    || before.getConsumerCount() != 0) {
                throw new IllegalStateException(
                        "Prefetch lab queue must be empty "
                        + "and have no other subscribers");
            }

            consumer.basicQos(1);
            sendSingle(conn, PREFETCH, "prefetch-low", 1);

            CountDownLatch firstSeen = new CountDownLatch(1);
            CountDownLatch allowAck = new CountDownLatch(1);
            CountDownLatch secondDone = new CountDownLatch(1);
            AtomicInteger received = new AtomicInteger();

            String consumerTag = consumer.basicConsume(
                    PREFETCH, false,
                    (tag, delivery) -> {
                        int n = received.incrementAndGet();

                        System.out.println(
                                "Consumer delivery #" + n
                                + " ID="
                                + delivery.getProperties().getMessageId()
                                + " priority="
                                + delivery.getProperties().getPriority());

                        if (n == 1) {
                            firstSeen.countDown();
                            try {
                                // Chỉ cho ACK khi người dùng nhấn Enter
                                allowAck.await(60, TimeUnit.SECONDS);
                            } catch (InterruptedException ie) {
                                Thread.currentThread().interrupt();
                            }
                        }

                        consumer.basicAck(
                                delivery.getEnvelope().getDeliveryTag(),
                                false);

                        if (n == 2) {
                            secondDone.countDown();
                        }
                    },
                    tag -> System.out.println(
                            "Consumer cancelled: " + tag));

            if (!firstSeen.await(10, TimeUnit.SECONDS)) {
                allowAck.countDown();
                throw new IllegalStateException(
                        "No initial LOW delivery");
            }

            // Sau khi LOW đã được giao nhưng chưa ACK,
            // HIGH không thể preempt slot prefetch=1.
            sendSingle(conn, PREFETCH, "prefetch-high", 4);

            AMQP.Queue.DeclareOk after =
                    consumer.queueDeclarePassive(PREFETCH);
            System.out.println(
                    "HIGH Ready=" + after.getMessageCount()
                    + "; LOW still Unacked. Press Enter to ACK LOW.");

            System.in.read(); // yêu cầu terminal tương tác
            allowAck.countDown();

            if (!secondDone.await(10, TimeUnit.SECONDS)) {
                System.err.println(
                        "HIGH delivery not observed in time");
            }

            consumer.basicCancel(consumerTag);
        }
    }

    private static void usage() {
        System.out.println("""
            Usage:
              MessagePriorityLab setup-classic
              MessagePriorityLab setup-quorum
              MessagePriorityLab broker-version
              MessagePriorityLab send fifo|priority|quorum
              MessagePriorityLab send-unset priority|quorum
              MessagePriorityLab send-buckets quorum
              MessagePriorityLab inspect fifo|priority|quorum|prefetch
              MessagePriorityLab read fifo|priority|quorum|prefetch
              MessagePriorityLab prefetch-demo
            """);
    }

    public static void main(String[] args)
            throws Exception {

        if (args.length < 1 || args.length > 2) {
            usage();
            return;
        }

        String mode = args[0];

        boolean withAlias =
                mode.equals("send")
                || mode.equals("send-unset")
                || mode.equals("send-buckets")
                || mode.equals("inspect")
                || mode.equals("read");

        if ((withAlias && args.length != 2)
                || (!withAlias && args.length != 1)) {
            usage();
            return;
        }

        try (Connection conn = factory().newConnection();
             Channel admin = conn.createChannel()) {

            switch (mode) {
                case "setup-classic" -> setupClassic(admin);
                case "setup-quorum" -> setupQuorum(admin);
                case "broker-version" -> brokerVersion(conn);

                case "send", "send-unset", "send-buckets" -> {
                    String alias = args[1];

                    if (mode.equals("send-unset")
                            && alias.equals("fifo")) {
                        throw new IllegalArgumentException(
                                "send-unset: priority or quorum only");
                    }
                    if (mode.equals("send-buckets")
                            && !alias.equals("quorum")) {
                        throw new IllegalArgumentException(
                                "send-buckets: quorum only");
                    }

                    sendBatch(conn, alias, mode);
                }

                case "inspect" -> inspect(admin, args[1]);
                case "read" -> readAndAck(admin, args[1]);
                case "prefetch-demo" -> prefetchDemo(conn);
                default -> usage();
            }
        }
    }
}
```

**Giới hạn lab:** `read` tiêu thụ và ACK tới 100 messages, không phải peek. `prefetch-demo` cố ý giữ callback LOW chưa ACK và có thể kết thúc nhanh nếu stdin không tương tác. Các queue thuộc riêng bài lab, không purge/delete hoặc làm gián đoạn môi trường thật. Với ứng dụng production, không chặn consumer callback bằng stdin và không dùng một channel đồng thời từ nhiều threads mà thiếu điều phối.

## 12. Chạy lab và nghiệm thu theo queue type/version

### 12.1 Cấu hình tài khoản test

Mặc định Java code kết nối `127.0.0.1:5672`, vhost `/`, `guest/guest`. RabbitMQ thông thường chỉ cho user `guest` truy cập từ loopback; với môi trường test riêng:

**Bash:**

```bash
export RABBITMQ_HOST=127.0.0.1
export RABBITMQ_PORT=5672
export RABBITMQ_VHOST=/
export RABBITMQ_USER=lab-admin
read -r -s -p "RabbitMQ password: " RABBITMQ_PASS
echo
export RABBITMQ_PASS
```

**PowerShell:**

```powershell
$env:RABBITMQ_HOST = "127.0.0.1"
$env:RABBITMQ_PORT = "5672"
$env:RABBITMQ_VHOST = "/"
$env:RABBITMQ_USER = "lab-admin"
$env:RABBITMQ_PASS = Read-Host "RabbitMQ password"
```

Không lưu password thật vào Git/source code, ưu tiên secret manager/TLS. Dùng riêng vhost test và tránh sử dụng tên queue của các module khác.

### 12.2 Kiểm tra broker version trước khi dự đoán thứ tự

Từ thư mục Maven có `pom.xml`:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.MessagePriorityLab \
  -Dexec.args=broker-version
```

Ví dụ (không phải số phiên bản đã được kiểm tra trên máy của bạn):

```text
RabbitMQ server version=4.3.0
Verify major/minor and queue type before asserting quorum priority behavior.
```

Trên broker 4.2, **không** dùng kỳ vọng strict priority 32 mức. Có thể đối chiếu `rabbitmqctl version` hoặc Management UI.

### 12.3 Classic FIFO: thuộc tính priority không tự bật lập lịch ưu tiên

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.MessagePriorityLab \
  -Dexec.args=setup-classic

mvn -q compile exec:java \
  -Dexec.mainClass=demo.MessagePriorityLab \
  -Dexec.args="send fifo"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.MessagePriorityLab \
  -Dexec.args="inspect fifo"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.MessagePriorityLab \
  -Dexec.args="read fifo"
```

Với queue lab vừa tạo trống, không có consumer khác, `send fifo` publish **LOW(1), MEDIUM(2), HIGH(4)** rồi mới `read`. Classic FIFO thông thường đưa lần lượt **LOW → MEDIUM → HIGH**, dù các message vẫn có property priority.

### 12.4 Classic priority: HIGH trước MEDIUM trước LOW

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.MessagePriorityLab \
  -Dexec.args="send priority"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.MessagePriorityLab \
  -Dexec.args="read priority"
```

Nếu queue `x-max-priority=4` và cả ba message đều Ready trước khi tiêu thụ, kỳ vọng **HIGH(4) → MEDIUM(2) → LOW(1)**.

**Không suy ra thứ tự commit DB** nếu thực tế có nhiều consumer khác nhau, API latency hoặc redelivery.

### 12.5 Quorum: cùng batch, ba nhóm phiên bản

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.MessagePriorityLab \
  -Dexec.args=setup-quorum

mvn -q compile exec:java \
  -Dexec.mainClass=demo.MessagePriorityLab \
  -Dexec.args="send quorum"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.MessagePriorityLab \
  -Dexec.args="read quorum"
```

| Phiên bản broker | Kỳ vọng từ LOW(1), MEDIUM(2), HIGH(4) |
|---|---|
| Trước 4.0 | Không có priority quorum, không kỳ vọng reorder. |
| 4.0–4.2 | Cả ba thuộc **normal**, không có strict 1/2/4. |
| 4.3+ | Ba mức riêng, thường **4 → 2 → 1** nếu đều Ready, không có returned messages. |

Quorum có thể đã có message cũ từ lần chạy trước; dùng `inspect quorum` và chỉ đọc/dọn queue lab thuộc quyền sở hữu để giữ phép đo có kiểm soát.

### 12.6 Quorum 4.0–4.2: kiểm tra normal/high bucket

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.MessagePriorityLab \
  -Dexec.args="send-buckets quorum"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.MessagePriorityLab \
  -Dexec.args="read quorum"
```

Batch gửi lần lượt `1,6,2,8,3,30,4,12`. Trên 4.0–4.2, `1/2/3/4` thuộc normal, `6/8/30/12` thuộc high; high được ưu tiên **tương đối** theo khoảng 2:1 nếu cả hai nhóm có backlog. Đây **không** phải test assert thứ tự chính xác trên một batch nhỏ; muốn đo tỷ lệ phải có nhiều message và test lặp trong môi trường riêng.

Trên 4.3+, các giá trị mang strict priority 1/2/3/4/6/8/12/30; hành vi khác căn bản so với 4.2.

### 12.7 Default priority của classic và quorum khác nhau

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.MessagePriorityLab \
  -Dexec.args="send-unset priority"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.MessagePriorityLab \
  -Dexec.args="read priority"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.MessagePriorityLab \
  -Dexec.args="send-unset quorum"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.MessagePriorityLab \
  -Dexec.args="read quorum"
```

Batch này gồm **A không set priority**, B priority=1, C priority=2. Phải đảm bảo mỗi queue **trống trước lượt send**.

| Queue | Giá trị effective của A | Thứ tự dự kiến |
|---|---:|---|
| Classic priority max=4 | 0 | C(2), B(1), A(0). |
| Quorum 4.0–4.2 | Normal | A/B/C cùng normal; không có strict 3 mức. |
| Quorum 4.3+ | 4 | A(4), C(2), B(1). |

Đây là lý do migration sang quorum 4.3+ cần kiểm tra các producer **không set priority**. Chúng có thể được dispatch trước message priority 1/2 dù trước đó trên classic priority queue bị xếp thấp hơn.

### 12.8 Prefetch demo

Trên classic priority prefetch queue mới, không có consumer khác:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.MessagePriorityLab \
  -Dexec.args=prefetch-demo
```

Mã tạo LOW(1), consumer nhận LOW rồi giữ **Unacked=1** với `basicQos(1)`, sau đó tạo HIGH(4).

Trong lúc chờ Enter:

```text
Prefetch queue:
  Ready=1   (HIGH vẫn chờ)
  Unacked=1 (LOW đang xử lý)
  Total=2
```

Khi nhấn Enter, LOW được ACK và slot prefetch giải phóng, HIGH mới có thể được giao. **Priority không preempt delivery đã phát**.

### 12.9 PowerShell chạy các mode

```powershell
mvn -q compile exec:java "-Dexec.mainClass=demo.MessagePriorityLab" "-Dexec.args=setup-classic"

mvn -q compile exec:java "-Dexec.mainClass=demo.MessagePriorityLab" "-Dexec.args=send priority"

mvn -q compile exec:java "-Dexec.mainClass=demo.MessagePriorityLab" "-Dexec.args=read priority"

mvn -q compile exec:java "-Dexec.mainClass=demo.MessagePriorityLab" "-Dexec.args=broker-version"

mvn -q compile exec:java "-Dexec.mainClass=demo.MessagePriorityLab" "-Dexec.args=setup-quorum"

mvn -q compile exec:java "-Dexec.mainClass=demo.MessagePriorityLab" "-Dexec.args=send quorum"

mvn -q compile exec:java "-Dexec.mainClass=demo.MessagePriorityLab" "-Dexec.args=read quorum"
```

Nếu stdin không tương tác, `prefetch-demo` có thể qua bước chờ ngay; dùng terminal thật hoặc debugger nếu muốn quan sát Unacked.

### 12.10 Bảng nghiệm thu

| Tình huống | Điều cần đúng | Điều không được suy |
|---|---|---|
| Classic không `x-max-priority` | Property priority không thay đổi scheduling. | Global FIFO với nhiều producer/consumers. |
| Classic có `x-max-priority` | Khi các message đều Ready, high được ưu tiên. | High luôn commit nghiệp vụ trước low. |
| Quorum trước 4.0 | Không có message priority. | Gán x-max-priority sẽ bật tính năng. |
| Quorum 4.0–4.2 | Hai nhóm normal/high, ưu tiên tương đối 2:1. | Có 32 mức strict. |
| Quorum 4.3+ | Strict 0–31, unset=4, clamp>31. | Returned messages vẫn được sắp theo priority gốc. |
| Prefetch=1 | High phải chờ low đã giao Unacked. | Priority có thể thu hồi delivery. |
| Consumer NACK/requeue | Có thể thay đổi thứ tự. | Message chưa từng được xử lý nghiệp vụ. |

## 13. Spring AMQP: khai báo queue và gửi message có priority

Trong Spring Boot/Spring AMQP, **cấu hình queue** và **property của message** là hai bước độc lập. Chỉ đặt priority trong `RabbitTemplate` sẽ không làm classic queue tự trở thành priority queue.

### 13.1 Hai Bean queue khác loại

```java
import java.util.Map;
import org.springframework.amqp.core.Queue;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class PriorityTopologyConfig {

    @Bean
    Queue classicPriorityQueue() {
        return new Queue(
                "lab.priority.008.spring.classic.q",
                true, false, false,
                Map.of(
                    "x-queue-type", "classic",
                    "x-max-priority", 4
                )
        );
    }

    @Bean
    Queue quorumQueue() {
        return new Queue(
                "lab.priority.008.spring.quorum.q",
                true, false, false,
                Map.of("x-queue-type", "quorum")
        );
    }
}
```

Bean này có thể được RabbitAdmin/AmqpAdmin khai báo nếu Spring configuration cho phép auto-declaration và tài khoản có quyền configure phù hợp. Với ứng dụng production, có thể quản lý topology qua infrastructure provisioning; **không redeclare cùng queue với arguments khác** vì có thể xảy ra `406 PRECONDITION_FAILED`.

Đặc biệt: `x-max-priority` là **classic only**. Quorum tự dùng semantics theo phiên bản RabbitMQ, không cần bật opt-in property.

### 13.2 Publisher set `MessageProperties.priority`

```java
import java.nio.charset.StandardCharsets;

import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class PriorityPublisher {

    private final RabbitTemplate template;

    public PriorityPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public CorrelationData send(
            String queueName, String eventId,
            String json, int priority) {

        if (priority < 0 || priority > 255) {
            throw new IllegalArgumentException(
                    "AMQP priority out of range");
        }

        MessageProperties properties = new MessageProperties();
        properties.setMessageId(eventId);
        properties.setContentType(
                MessageProperties.CONTENT_TYPE_JSON);
        properties.setDeliveryMode(
                MessageDeliveryMode.PERSISTENT);
        properties.setPriority(priority);

        Message message = new Message(
                json.getBytes(StandardCharsets.UTF_8),
                properties);

        CorrelationData correlation =
                new CorrelationData(eventId);

        template.send(
                "",         // default exchange
                queueName,
                message,
                correlation);

        return correlation; // Chưa đồng nghĩa broker đã confirm!
    }
}
```

Cấu hình confirms/returns trong Spring Boot:

```yaml
spring:
  rabbitmq:
    host: 127.0.0.1
    port: 5672
    virtual-host: /
    username: lab-admin
    password: ${RABBITMQ_PASS}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

`${RABBITMQ_PASS}` trong bản này là placeholder cho secret từ environment/secret manager của ứng dụng. Trong Spring Boot có thể dùng biến `RABBITMQ_PASS` với cú pháp placeholder tương ứng; không commit mật khẩu vào file.

**Lưu ý:** RabbitTemplate `send` trả về trước publisher confirms. Production cần track kết quả `CorrelationData`, mandatory returns, timeout/UNKNOWN và durable outbox/retry. Confirm ACK không chứng minh consumer đã commit nghiệp vụ, hay message còn tồn tại mãi khi queue `drop-head`/TTL đang hoạt động.

### 13.3 Prefetch và manual ACK trong Spring

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class PriorityListenerConfig {

    @Bean("priorityManualFactory")
    SimpleRabbitListenerContainerFactory priorityFactory(
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory f =
                new SimpleRabbitListenerContainerFactory();

        f.setConnectionFactory(connectionFactory);
        f.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        f.setPrefetchCount(1);
        f.setConcurrentConsumers(1);
        f.setMaxConcurrentConsumers(1);
        return f;
    }
}
```

`prefetch=1` chỉ để demo rõ: một low Unacked có thể khiến high chờ. Trong production, chọn prefetch theo latency, throughput và khả năng xử lý của DB/API; không chọn cứng một giá trị nếu không đo.

Listener minh họa nguyên tắc ACK sau commit:

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Service;

@Service
public class PriorityListener {

    private final IdempotentJobService business;

    public PriorityListener(IdempotentJobService business) {
        this.business = business;
    }

    @RabbitListener(
            queues = "lab.priority.008.spring.classic.q",
            containerFactory = "priorityManualFactory")
    public void handle(Message message, Channel channel)
            throws IOException {

        long tag = message.getMessageProperties().getDeliveryTag();
        String eventId =
                message.getMessageProperties().getMessageId();

        if (eventId == null || eventId.isBlank()) {
            // Có thể reject sang DLX/quarantine khi đã cấu hình.
            channel.basicReject(tag, false);
            return;
        }

        // Service do ứng dụng triển khai, commit transaction
        // + idempotency marker trước khi trả về thành công.
        business.commitOnce(eventId, message.getBody());

        channel.basicAck(tag, false);
    }
}
```

**Giới hạn code mẫu:** `IdempotentJobService` là service/interface cần tự triển khai; method `commitOnce` phải được gọi qua Spring transaction proxy, ghi `processed_events` và thay đổi nghiệp vụ trong cùng DB transaction. Cần cấu hình xử lý lỗi DB/container, backoff, NACK/requeue hoặc DLQ **rõ ràng** cho MANUAL mode. Không copy một snippet thiếu error handling vào production. Khi DB commit rồi ACK thất lạc, redelivery vẫn có thể xảy ra; property priority **không thay thế idempotency**.

**Phân biệt:** Spring `AcknowledgeMode.AUTO` thường do container ACK sau listener thành công, khác Java Client `autoAck=true` mà broker không đợi handler hoàn tất.

## 14. Giám sát, vận hành và migration classic → quorum

### 14.1 Kiểm tra cấu hình thực tế

```bash
rabbitmqctl version
rabbitmqctl list_queues -p / \
  name type arguments messages_ready \
  messages_unacknowledged consumers
```

Nếu RabbitMQ chạy trong Docker container `rabbitmq-lab`:

```bash
docker exec rabbitmq-lab rabbitmqctl list_queues -p / \
  name type arguments messages_ready \
  messages_unacknowledged consumers
```

Cần biết: queue name/vhost, classic hay quorum, classic có `x-max-priority` bao nhiêu, RabbitMQ broker version thực tế, số Unacked/Ready, prefetch, requeue và chính sách TTL/overflow.

Đừng nhầm **Java Client version** với **RabbitMQ broker version**. Priority scheduling của quorum do broker thực hiện; chỉ nâng dependency client không tạo tính năng 4.3.

### 14.2 Management UI

Trong RabbitMQ Management UI (thường `http://127.0.0.1:15672`) → **Queues and Streams** → chọn queue theo vhost.

| Trường/metric | Ý nghĩa |
|---|---|
| Queue type / arguments | Kiểm tra classic `x-max-priority` hay quorum. |
| Ready / Unacked / Total | Backlog chờ, delivery đã giao, tổng tồn đọng. |
| Consumers / prefetch | Phát hiện high bị chặn vì low Unacked. |
| Deliver/Get/Ack rates | Kiểm tra message có được giao và xử lý. |
| Redelivery | Nhận ra requeue làm xáo trộn thứ tự. |
| TTL/max-length/DLX | Priority cao có bị drop/expire không? |
| Quorum 4.3+ per-priority counts | Theo dõi backlog từng mức priority và starvation. |

Theo tài liệu, từ 4.3 Management UI có thể hiển thị **message counts theo priority** cho quorum queues. Không giả định mọi broker version/exporter đều có cùng tên metric.

### 14.3 HTTP API

Vhost `/` URL encode thành `%2F`:

```bash
curl --user lab-admin \
  "http://127.0.0.1:15672/api/queues/%2F/lab.priority.008.classic.priority.q"

curl --user lab-admin \
  "http://127.0.0.1:15672/api/queues/%2F/lab.priority.008.quorum.q"
```

Ví dụ JSON rút gọn cho classic priority queue:

```json
{
  "name": "lab.priority.008.classic.priority.q",
  "vhost": "/",
  "type": "classic",
  "messages_ready": 3,
  "messages_unacknowledged": 0,
  "arguments": {
    "x-queue-type": "classic",
    "x-max-priority": 4
  }
}
```

Số liệu chỉ minh họa theo thời điểm; Management HTTP API cần quyền phù hợp, không dùng HTTP 401/403 để kết luận queue thiếu priority. CLI/UI chỉ nói về broker, không bảo đảm business commit order.

### 14.4 Các metrics nên có

| Metric | Mục đích |
|---|---|
| `queue_ready_by_priority` (nếu hỗ trợ) | Thấy mức high/low backlog. |
| `oldest_wait_age_by_class` | Cảnh báo low starve dù high đang được xử lý. |
| `dispatch_latency_by_class` | Thời gian từ enqueue tới delivery. |
| `business_completion_latency_by_class` | SLA end-to-end; khác dispatch latency. |
| `unacked_count` và prefetch saturation | High chờ vì consumer đã nhận low. |
| `consumer_redelivery_total` | Requeue và thứ tự không ổn định. |
| `publisher_confirm_latency` | Broker có đang chậm xác nhận không? |
| `expired_total` / `dlq_depth` | Priority không ngăn TTL/overflow. |
| `duplicate_event_total` | Idempotency sau publisher retry/redelivery. |

Các tên metric trên là **đề xuất cho dashboard/exporter**, không khẳng định RabbitMQ mặc định phát mọi series với đúng tên đó. Tránh dùng event IDs cardinality cao làm metric labels; dùng structured logs/traces có phân quyền.

### 14.5 Migration không thể chỉ redeclare queue

Đổi từ classic sang quorum là thay **queue type và cơ chế lưu trữ/scheduling**, không phải chỉnh một argument trong queue đã tồn tại:

1. **Inventory:** ghi x-max-priority, priority values đang được gửi (bao gồm unset), producer/consumer, vhost và backlog.
2. **Target version:** phân biệt quorum 4.2 hai nhóm và 4.3+ strict 32 levels.
3. **Mapping:** nếu classic dùng 0/1/2/4, quorum 4.2 gom cả 4 vào normal; quorum 4.3 phân biệt nhưng unset mặc định 4.
4. **Tạo queue mới:** đặt tên khác, `x-queue-type=quorum`; **không set x-max-priority**.
5. **Routing cutover:** phối hợp exchange/binding, publisher, consumer và idempotent redrive. Nếu dual-publish, consumers cần unique event ID.
6. **Canary/test:** publish đủ batch trước khi consume, thử high/normal/low, unset, prefetch, returned/requeue, TTL và overflow.
7. **Load/HA:** đo throughput, quorum replication, CPU/disk, priority starvation và SLA.
8. **Rollback:** lưu audit, xử lý các event còn ở queue cũ; không purge dữ liệu production để “dọn migration”.
9. **Monitor:** cảnh báo theo từng lớp priority và oldest age, không chỉ queue total.

Đặc biệt, **strict priority 4.3 có thể khiến normal/low chờ vô thời hạn** nếu high liên tục tới; một thay đổi broker version có thể đổi business fairness mà không cần đổi một dòng Java.

### 14.6 Bảo mật và multi-tenant fairness

Priority do publisher gán có thể bị lạm dụng nếu client tùy ý chọn giá trị cao nhất. Dùng mapping được server kiểm soát:

```java
int mapPriority(String trustedTier, boolean authorizedEmergency) {
    if (authorizedEmergency) {
        return 4;
    }
    return "premium".equals(trustedTier) ? 2 : 1;
}
```

Ví dụ đơn giản này **không** thay thế auth/authorization. Production cần quota/rate limit theo tenant, audit quyền emergency, và bảo vệ nguồn tài nguyên downstream chung (DB pool/API limit) để priority một tenant không làm tenant khác starvation. Tránh đưa PII/credential vào routing key, event ID hoặc logs.

## 15. Bảng lỗi thường gặp và cách chẩn đoán

| Triệu chứng hoặc nhận định sai | Nguyên nhân thực tế có thể | Hướng xử lý |
|---|---|---|
| Publisher đặt `priority` nhưng classic vẫn đọc FIFO | Classic queue **không có `x-max-priority`**. | Kiểm tra arguments, tạo queue mới/migration nếu cần. |
| Redeclare classic priority queue bị `406 PRECONDITION_FAILED` | Queue cùng tên đã tồn tại với arguments khác. | Không xóa queue có dữ liệu; provisioning topology mới. |
| `set_policy` không tạo priority classic | RabbitMQ **không hỗ trợ x-max-priority qua dynamic policy**. | Khai báo khi tạo queue, không nhầm với TTL/max-length policies. |
| `priority=200` không tốt hơn 4 trong classic max=4 | Priority vượt maximum bị clamp. | Giới hạn mapping 0..4. |
| Quorum 4.2 không phân biệt 6 và 30 | Cùng bucket high. | Dùng queue riêng hoặc lên 4.3+ sau khi kiểm thử. |
| Quorum 4.2 không phân biệt 1 và 4 | Cùng bucket normal. | Không viết test đòi strict 4 mức. |
| Quorum 4.3 lấy message unset trước priority 2 | Unset mặc định 4, không phải 0. | Publisher nên set property rõ ràng. |
| Quorum 4.3 high liên tục làm low chờ | Strict priority có starvation. | Tách queue/capacity; theo dõi oldest waiting age. |
| Priority high vẫn chưa tới consumer | Low đã Unacked chiếm prefetch slots. | Điều chỉnh prefetch và concurrency, không tưởng high preempt. |
| Low xử lý xong trước high | Nhiều consumers, độ dài công việc khác nhau. | Tách dispatch latency và business completion latency. |
| Priority order khác sau `basicNack` | Requeue/returned messages có semantics riêng, nhất là quorum 4.3. | Thử riêng retry, idempotency; không assert thứ tự cố định. |
| Low đã hết TTL nhưng metrics classic còn hiện | Classic priority expiry có thể đợi message tới head. | Đối chiếu TTL và dead-letter rates, đừng coi message còn deliverable. |
| High message bị loại vì queue đầy | `max-length/drop-head` ưu tiên retention theo queue policy, không theo business importance. | Chọn overflow đúng và durable producer outbox. |
| Consumer priority=10 tưởng tự nâng priority message | `x-priority` của subscription ưu tiên consumer, không phải message. | Dùng `BasicProperties.priority` và queue configuration đúng. |
| Quorum không thấy per-priority counts | Broker version/UI/exporter không hỗ trợ cùng metric. | Kiểm tra 4.3+, phiên bản plugin và tài liệu metric. |
| Thêm `x-max-priority` vào quorum không thay đổi | Quorum tự định nghĩa priority, tham số dành cho classic. | Bỏ argument này và xác nhận broker version. |
| Classic sang quorum 4.2 bị giảm phân biệt mức | 0..4 đều normal. | Map lại priorities, tách queue hoặc nâng target. |
| Queue Ready=0 nhưng SLA chưa đạt | Message đã Unacked hoặc business/outbox chưa hoàn tất. | Kiểm tra Unacked, DB commit, downstream status. |
| Publisher confirm ACK nhưng không còn message | Consumer đã ACK, TTL/overflow, hoặc route khác. | Điều tra vòng đời queue, không quy nhầm priority. |
| Dùng `messageId` làm delivery tag ACK | Hai định danh khác scope. | ACK đúng tag/channel, dedupe theo event ID. |

### 15.1 Một quy trình điều tra có thể lặp lại

1. Ghi **vhost, broker version, queue type và args** trước khi đo.
2. Đảm bảo queue lab không có consumer khác và không còn message từ lần chạy trước.
3. Publish batch có event ID rõ, bật publisher confirms; không suy rằng `basicPublish` trả về là broker đã lưu.
4. Kiểm tra queue Ready theo snapshot, không mở consumer khi message chưa được publish đủ nếu mục tiêu là test priority scheduler.
5. Dùng một consumer tuần tự (có thể `basic.get`) quan sát thứ tự; ghi cả priority property và `redelivered`.
6. Nếu kết quả khác, đối chiếu prefetch/Unacked, version gate, requeue, TTL, queue max-length, chính sách overflow.
7. Đối chiếu order **dispatch** với order **DB commit** riêng.
8. Với production, đánh giá starvation theo lớp ưu tiên và chốt capacity/routing/rollback plan.

## 16. Bài tập thực hành và tình huống thiết kế

### Bài tập A — Cấu hình classic priority queue

1. Tạo queue classic với `x-max-priority=4`.
2. Gửi LOW=1, MEDIUM=2, HIGH=4, chỉ bật consumer **sau** khi gửi đủ.
3. Ghi thứ tự đọc và so sánh với classic queue thiếu `x-max-priority`.
4. Thử `priority=7`, lý giải vì sao effective priority bằng 4.
5. Đề xuất số mức phù hợp cho một hệ thống có ba lớp SLA.

**PASS:** nhận ra cả queue declaration và publisher property đều cần thiết ở classic; không set ưu tiên bằng dynamic policy.

### Bài tập B — Kỳ vọng theo quorum version

Cho các event:

| Event | Priority |
|---|---|
| A | unset |
| B | 1 |
| C | 4 |
| D | 5 |
| E | 8 |
| F | 31 |
| G | 80 |

Hãy lập bảng mapping cho quorum 3.13, 4.2 và 4.3+; giải thích tại sao quorum 4.2 không có strict priority 7 mức, và vì sao 4.3+ có thể dispatch A trước B/C.

**PASS:** trước 4.0 không priority, 4.2 normal/high với ranh giới 4/5, 4.3 strict 0..31, unset=4, 80→31.

### Bài tập C — Prefetch và Unacked

Một consumer prefetch=5 đã nhận LOW1..LOW5, chưa ACK. HIGH6 mới được publish.

1. HIGH6 có được giao ngay không?
2. Cần điều kiện gì để slot prefetch rảnh?
3. Tại sao đặt prefetch=1 thường cải thiện khả năng high chen lên nhưng có thể giảm throughput?
4. Nếu hai consumer độc lập với prefetch=5, có thể có bao nhiêu delivery Unacked?
5. Vì sao business commit order vẫn có thể khác dispatch order?

**PASS:** không gán cho priority khả năng thu hồi low delivery đã phát.

### Bài tập D — Quorum 4.3 starvation

Một tenant phát priority=31 liên tục 20.000 event/phút; bulk priority=1 bị giữ Ready tăng 5.000/giờ.

Hãy thiết kế:

- Reserved workers hoặc queue riêng high/normal/bulk.
- Rate limit/quotas tenant.
- Cảnh báo oldest age và SLA low.
- Chính sách xử lý backlog và retry/DLQ.
- Cách thử failover/requeue mà không đánh mất idempotency.
- Cách trình bày công bằng với đội vận hành và business owners.

**PASS:** không “chữa” starvation bằng cách tăng tất cả message lên priority 31.

### Bài tập E — Priority và thứ tự theo aggregate

Service nhận hai event cùng `orderId`: `order.created` (LOW) rồi `order.cancelled` (HIGH). Nếu queue ưu tiên HIGH trước, consumer có thể thấy cancel trước create.

Hãy đề xuất cách bảo đảm tính đúng đắn: state machine/event versioning, monotonic sequence per order, partition/serialize per aggregate, idempotency, hoặc xử lý event chưa đủ prerequisite bằng workflow bền vững. Giải thích vì sao chỉ hạ priority của cancel không phải bảo đảm ordering tổng quát.

### Bài tập F — TTL, overflow và retry

Một classic priority queue max=4 có `max-length`, `overflow=drop-head` và TTL. Publisher gửi một high message quan trọng nhưng queue đang quá tải.

1. Priority có ngăn high bị evict không?
2. Khi drop-head, publisher confirm có đồng nghĩa high còn tồn tại không?
3. Vì sao nên giữ event ở publisher outbox và kiểm soát retry?
4. Đề xuất queue/overflow phù hợp hơn nếu task không được mất.
5. Nêu tình huống classic priority TTL metrics khác quorum priority-aware expiration.

### Mẫu biên bản lab

```text
Thời điểm:
RabbitMQ node/cluster version:
Vhost:
Queue name:
Queue type:
Queue arguments (x-max-priority / x-queue-type):
Publisher event IDs:
AMQP priority properties:
Message nào không set priority:
Publisher confirms/returns:
Queue Ready trước consume:
Prefetch và consumers:
Expected dispatch order theo phiên bản:
Observed delivery order:
Unacked / redelivered:
Business commit order (nếu có):
TTLs / length limits / DLX:
Backlog theo class / oldest age:
Đã kiểm tra rủi ro starvation?:
Bằng chứng UI/CLI/API/logs:
Kết luận PASS/FAIL:
```

## 17. Câu hỏi tự kiểm tra

1. Message priority thay đổi dispatch order hay business commit order?
2. Property `priority` nằm ở AMQP BasicProperties hay routing key?
3. Classic có ưu tiên nếu publisher set property nhưng queue không có `x-max-priority` không?
4. `x-max-priority` chấp nhận giá trị cấu hình nào?
5. Vì sao không nên cấu hình 100–255 mức trong classic?
6. Classic mặc định ưu tiên bao nhiêu khi message không có property?
7. Classic max=4 nhận property priority=9 thì effective level là bao nhiêu?
8. Có thể dùng regular dynamic policy để tạo classic priority queue không?
9. Quorum trước RabbitMQ 4.0 có hỗ trợ message priority không?
10. Quorum RabbitMQ 4.0–4.2 có mấy nhóm ưu tiên?
11. Priority 4 và 5 được xếp vào nhóm nào ở quorum 4.2?
12. Tỷ lệ tương đối high:normal trên quorum 4.2 là bao nhiêu?
13. RabbitMQ 4.3 bổ sung bao nhiêu mức strict priority cho quorum?
14. Dải effective quorum priority từ 4.3 là gì?
15. Quorum 4.3 coi message unset ở priority nào?
16. Quorum có cần `x-max-priority` không?
17. Quorum 4.3 xử lý returned messages thế nào?
18. Tại sao prefetch có thể làm high phải chờ low?
19. Có thể luôn kết luận high commit trước low không?
20. Quorum 4.3 strict có thể làm low starve không?
21. Classic có cách giảm starvation khác strict quorum 4.3 thế nào?
22. Consumer priority khác message priority ra sao?
23. Queue max-length/drop-head có thể loại một high message không?
24. Classic expired low-priority message có thể còn được tính trong metrics tạm thời không?
25. Priority có bảo đảm thứ tự sự kiện cùng `orderId` không?
26. Publisher confirm ACK có nghĩa consumer đã ACK không?
27. Consumer requeue/redelivery có thể xáo trộn thứ tự không?
28. Migration classic max=4 sang quorum 4.2 sẽ xử lý priority 1/2/4 như thế nào?
29. Migration sang quorum 4.3 sẽ làm event unset khác classic ra sao?
30. Những metric nào giúp phát hiện low-priority starvation?

**Đáp án gợi ý:** (1) Dispatch. (2) AMQP property. (3) Không. (4) Positive integer 1..255; khuyến nghị chỉ ít mức. (5) Tốn CPU/RAM/scheduling. (6) 0. (7) 4. (8) Không. (9) Không. (10) Hai nhóm. (11) 4 normal, 5 high. (12) 2:1 khi cả hai có backlog. (13) 32 mức. (14) 0..31, >31 clamp 31. (15) 4. (16) Không. (17) Returned queue theo thứ tự returned thay vì priority gốc. (18) Low đã Unacked chiếm prefetch. (19) Không. (20) Có thể vô thời hạn. (21) Classic cycling các sub-queue, quorum 4.3 strict. (22) Chọn consumer, không chọn message. (23) Có. (24) Có. (25) Không, cần partition/sequence/state machine. (26) Không. (27) Có. (28) Cả ba normal. (29) Unset→4 nên có thể trước priority 1/2. (30) Ready theo class, oldest age, dispatch/completion latency, Unacked, requeue, TTL/DLQ.

## 18. Tài liệu tham khảo

- [RabbitMQ — Priority Support in Queues](https://www.rabbitmq.com/docs/priority) — classic `x-max-priority`, quorum 4.3 strict 32 levels, default, starvation, prefetch, TTL/max-length và returned messages.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues) — priority semantics theo version, replication, returned queue và priority-aware expiration.
- [RabbitMQ — 4.3 Release Highlights, 23/04/2026](https://www.rabbitmq.com/blog/2026/04/23/rabbitmq-4.3-release) — cập nhật quorum từ hai nhóm sang 32 mức strict.
- [RabbitMQ — Quorum Queues 4.1](https://www.rabbitmq.com/docs/4.1/quorum-queues) — hai nhóm normal/high ở 4.0–4.2.
- [RabbitMQ — Quorum Queue Features in 4.0](https://www.rabbitmq.com/blog/2024/08/28/quorum-queues-in-4.0) — lịch sử thay đổi và cảnh báo phiên bản cũ.
- [RabbitMQ — Consumer Priorities](https://www.rabbitmq.com/docs/consumer-priority) — argument `x-priority` cho subscription, không phải message.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch) — basic.qos, Unacked và giới hạn in-flight.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues) — queue types, ordering, declaration và concurrency.
- [RabbitMQ — Policies](https://www.rabbitmq.com/docs/policies) — policy dynamics so với `x-max-priority`.
- [RabbitMQ — TTL](https://www.rabbitmq.com/docs/ttl) — expiration/TTL.
- [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength) — overflow và drop-head có thể evict high.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms) — xác nhận publish vs delivery.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide) — queue declaration, BasicProperties, confirms, consumer.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/) — RabbitTemplate, Queue beans, listener containers.
- [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams) — retention/replay khác priority queue.

> **Ghi nhớ:** **Message priority chọn delivery tiếp theo từ các message đang chờ, không quyết định thứ tự hoàn thành nghiệp vụ.** Classic cần `x-max-priority`; quorum **trước 4.0 không hỗ trợ priority**, **4.0–4.2 chỉ có normal/high theo tỷ lệ tương đối 2:1**, **4.3+ có 32 mức strict 0–31 (unset=4)**. Prefetch, competing consumers, retry/returned messages và TTL/overflow có thể làm kết quả khác dự kiến. Luôn xác minh **queue type, broker version, SLA, starvation**, đồng thời dùng publisher confirms, ACK sau commit, idempotency và monitoring đúng nghĩa.







