# Queue TTL và khác biệt với thời hạn sống của thông điệp trong RabbitMQ

## 1. Đặt vấn đề: “queue hết hạn” khác “message hết hạn”

Một hệ thống xử lý đơn hàng bằng RabbitMQ có hai nhu cầu khác nhau:

- **RPC reply queue tạm thời:** khi client đã rời đi và queue không còn được dùng, tự động xóa **queue** để tránh hàng nghìn queue mồ côi.
- **Payment command có hạn xử lý:** nếu lệnh `AuthorizePayment` đã nằm chờ quá 30 giây thì không tiếp tục thực hiện; thay vào đó có thể chuyển **message** hết hạn vào DLQ để điều tra.

Hai nhu cầu trên cùng được gọi là TTL (*time to live*) nhưng là **hai bộ đếm với đối tượng khác nhau**:

- **Queue TTL**, cấu hình `x-expires` hoặc policy `expires`, đếm **thời gian queue không được sử dụng** rồi xóa toàn bộ queue.
- **Message TTL**, cấu hình `x-message-ttl` / policy `message-ttl` hoặc property `expiration` trên publication, đếm **thời gian message được giữ trong một queue** rồi loại message khỏi queue, hoặc dead-letter nếu có DLX đúng.

Ví dụ:

~~~text
Queue A: lab.rpc.reply.123
  x-expires = 60000         # Xóa QUEUE nếu unused ít nhất 60 giây.

Queue B: payments.commands
  x-message-ttl = 30000     # Mỗi MESSAGE tồn tại tối đa 30 giây trong queue.
  x-dead-letter-exchange = payments.dlx
~~~

Đây là bài trong chương **TTL và dead lettering** của module RabbitMQ: xây dựng hệ thống nhắn tin bất đồng bộ, exchange/queue/binding/routing bằng Java hoặc Spring AMQP; áp dụng publisher confirms, consumer acknowledgement, retry, dead-letter, quorum queues, giới hạn tải, bảo mật và vận hành cluster.

### Mục tiêu học tập

Sau bài, bạn có thể:

1. Phân biệt chính xác **queue TTL** với **message TTL** theo đối tượng, thời điểm bắt đầu và kết quả.
2. Giải thích thế nào là queue **unused**, yếu tố nào làm mới khoảng thời gian inactivity và khi nào nó bị xóa.
3. Cấu hình `x-expires`, `expires` policy, `x-message-ttl`, `message-ttl` policy và `BasicProperties.expiration` đúng kiểu dữ liệu/đơn vị.
4. Dự đoán TTL có hiệu lực khi **per-message TTL** và **per-queue message TTL** cùng tồn tại.
5. Giải thích **vì sao message TTL có thể dead-letter, còn queue expiration không dead-letter nội dung**.
6. Tránh nhầm message TTL với end-to-end business deadline, consumer timeout hoặc thời gian tồn tại của broker.
7. Xác định giới hạn “expired nhưng vẫn thấy Ready”, đặc biệt với per-message TTL bị chặn sau message chưa hết hạn.
8. Viết Java Client và Spring AMQP lab có queue TTL, message TTL, DLX, publisher confirms và theo dõi kết quả.
9. Kiểm soát retry/delay, DLQ retention, idempotency, classic/quorum queue, alerting và recovery.

> **Quy tắc vàng:** `x-expires=60000` **không có nghĩa** message trong queue tự chết sau 60 giây. `x-message-ttl=60000` **không có nghĩa** queue bị xóa sau 60 giây không có consumer.

## 2. Sơ đồ hai “đồng hồ”

~~~mermaid
flowchart TB
    subgraph QTTL["QUEUE TTL — lease của queue"]
      Q["Queue không còn được sử dụng"] --> QT{"Unused >= x-expires?"}
      QT -->|"Không"| QA["Queue vẫn tồn tại"]
      QT -->|"Có"| QD["XÓA TOÀN BỘ QUEUE<br/>và message bên trong"]
    end
    subgraph MTTL["MESSAGE TTL — thời gian giữ message"]
      M["Message được enqueue"] --> MT{"Residence time >= TTL hiệu lực?"}
      MT -->|"Không"| MA["Message còn hợp lệ"]
      MT -->|"Có"| MD{"Có DLX hợp lệ?"}
      MD -->|"Có"| DLX["Dead-letter qua exchange khác"]
      MD -->|"Không"| DROP["Discard message"]
    end
~~~

Hai đồng hồ là độc lập. Ví dụ một queue có cả `x-expires=120000` và `x-message-ttl=30000`: một message có thể hết hạn sau 30 giây trong khi queue vẫn còn, và queue chỉ có thể bị xóa khi đáp ứng điều kiện unused theo `x-expires`.

### 2.1. So sánh nhanh

| Thuộc tính | Queue TTL | Message TTL |
| --- | --- | --- |
| Đối tượng bị hết hạn | **Queue** | **Message** nằm trong queue |
| Tên x-argument | `x-expires` | `x-message-ttl` |
| Policy key | `expires` | `message-ttl` |
| Per-message property | Không có | `expiration`, chuỗi số milliseconds |
| Thời điểm tính | Khi queue **unused** trong một khoảng thời gian | Khi message được giữ trong queue |
| Queue có consumer liên tục | Không thỏa unused, không tự hết hạn do queue TTL | Message có thể hết hạn nếu còn nằm trong queue |
| Queue không consumer | Có thể hết hạn khi đủ thời gian unused | Message vẫn hết hạn theo TTL dù queue tồn tại |
| Hậu quả | Queue bị xóa cùng mọi message của nó | Chỉ message hết hạn bị loại/dead-letter |
| DLX áp dụng | **Không** dead-letter nội dung khi cả queue hết hạn | **Có** nếu cấu hình DLX phù hợp |
| Giá trị `0` | **Không hợp lệ**, phải dương | **Hợp lệ**, gần như expire ngay nếu không thể deliver lập tức |
| Mức áp dụng | Queue declaration hoặc policy | Queue declaration/policy hoặc từng publication |
| Trường hợp sử dụng | Queue tạm, RPC reply, cleanup unused queues | Expiring commands, transient notifications, retry delay |

## 3. Queue TTL định nghĩa “unused queue” như thế nào?

Theo tài liệu RabbitMQ, một queue được xem là **unused** trong khoảng TTL nếu đồng thời:

- **Không có consumer online** gắn với queue.
- Queue **không được redeclare** gần đây (redeclare làm mới lease).
- **Không có lời gọi `basic.get`** trên queue trong khoảng thời gian đó.

Sau khi queue ở trạng thái unused đủ ít nhất `x-expires` milliseconds, RabbitMQ bảo đảm sẽ xóa queue, **nhưng không cam kết xóa ngay chính xác ở mốc mili giây**.

~~~mermaid
stateDiagram-v2
    [*] --> Present: queue.declare
    Present --> Used: Consumer subscribed
    Used --> Present: Last consumer leaves
    Present --> Present: queue.declare hoặc basic.get renew lease
    Present --> Expired: Unused đủ thời gian x-expires
    Expired --> Deleted: Broker cleanup
    Deleted --> [*]
~~~

Sơ đồ là mô hình hoạt động khái niệm. Việc renew lease không có nghĩa broker phát lại toàn bộ queue metadata; nó chỉ giải thích vì sao queue có thể **không bao giờ đạt đủ thời gian unused** nếu ứng dụng liên tục kiểm tra bằng `basic.get`.

### 3.1. Những hoạt động thường bị hiểu sai

| Hoạt động | Có thể giữ queue khỏi đạt điều kiện unused? | Vì sao |
| --- | --- | --- |
| Consumer vẫn đăng ký | **Có** | Queue đang được sử dụng |
| `queueDeclare` lại queue | **Có** | Làm mới thời gian inactivity lease |
| `basicGet(queue, ...)` | **Có** | Được coi là sử dụng queue |
| Chỉ có messages Ready nhưng không consumer | **Không đủ** để giữ queue | Message tồn đọng không đồng nghĩa queue được sử dụng |
| Publisher gửi messages vào queue | **Không được coi là cùng tiêu chí** với consumer/redeclare/basic.get | Không nên lấy publish activity làm lease renewal |
| Publisher confirm ACK | **Không** | Đây là xác nhận của publication |
| Consumer vừa ngắt kết nối, queue vẫn durable | Queue có thể bị xóa sau đủ unused TTL | Durable không thắng policy expiration |

**Hệ quả nguy hiểm:** Queue có thể chứa **hàng nghìn message Ready** mà vẫn bị xóa nếu không có consumer, không có redeclare/basic.get đủ lâu. Queue expiration **không chuyển những message đó qua DLX**.

### 3.2. Ví dụ theo thời gian

~~~text
00:00  queue "rpc.reply.abc" được declare, x-expires=60000
00:30  Không consumer, không basic.get, không redeclare
00:45  Client redeclare cùng queue -> lease được làm mới
01:15  Chưa đủ 60s unused kể từ lần redeclare
01:45+ Queue đủ điều kiện hết hạn (thời điểm xóa thực tế có thể muộn)
~~~

Thời gian ở đây là mốc `mm:ss` trên timeline, không phải giờ địa phương.

### 3.3. Queue TTL có hợp với durable business queue không?

RabbitMQ documentation lưu ý queue expiration **thường chỉ hợp lý cho transient (non-durable) classic queues**. Đối với work queue durable chứa commands/events cần xử lý, đặt `x-expires` chỉ để “tự dọn” là một thiết kế **nguy hiểm**: consumer ngừng dài hơn TTL có thể khiến queue bị xóa cùng backlog.

Một queue durable **không được bảo vệ khỏi chính chính sách xóa queue do operator/app cấu hình**. Với queue tạm RPC reply, thường dùng exclusive/autoDelete queue hoặc TTL phù hợp theo lifecycle; đừng bê nguyên cấu hình đó sang `payments.commands`.

## 4. Queue TTL cấu hình bằng `x-expires`

RabbitMQ AMQP 0-9-1 optional queue argument:

~~~java
Map<String, Object> args = new HashMap<>();
args.put("x-expires", 60_000);

channel.queueDeclare(
    "lab.reply.tmp",
    true,   // durable: minh họa lease; không nên dùng cho business queue
    false,  // exclusive
    false,  // autoDelete
    args
);
~~~

Ở ví dụ trên, queue có thể bị xóa khi unused ít nhất 60.000 ms (60 giây). Dùng durable queue riêng **chỉ để minh họa** vì RabbitMQ 4.x không chấp nhận non-durable, non-exclusive classic queues như trước đây. Với RPC reply queue thực tế, ưu tiên exclusive/server-named queue phù hợp lifecycle; với business queue durable, thường không nên đặt `x-expires`. Cần import `java.util.Map` và `java.util.HashMap`; bài lab đầy đủ ở phần sau dùng queue riêng.

### 4.1. Đơn vị và giá trị hợp lệ

- `x-expires`/`expires`: **số nguyên dương milliseconds**.
- `60000` tương đương **60 giây**.
- `0` **không hợp lệ** cho queue expiration.
- Queue không bị xóa “đúng đồng hồ 60.000 ms”, mà **đủ điều kiện để được xóa** sau khoảng unused này.
- Queue tồn tại lại chỉ sau khi **được declare lại**; việc consumer/publisher gửi tới tên queue đã bị xóa không tự khôi phục toàn bộ topology đúng ý muốn.

### 4.2. Queue TTL và queue autoDelete khác nhau

| Cơ chế | Khi xóa? | Dùng khi |
| --- | --- | --- |
| `autoDelete=true` | Khi consumer cuối rời đi, sau khi queue từng có consumer theo semantics | Queue gắn consumer lifecycle |
| `exclusive=true` | Gắn với connection sở hữu và bị xóa khi connection đóng | RPC reply/session riêng |
| `x-expires=60000` | Sau ít nhất 60 giây queue unused | Dọn queue tạm bị bỏ quên |
| `durable=true` | Queue metadata được giữ qua broker restart | Work queue lâu dài (trừ khi chính sách xóa) |

Các cơ chế có thể cùng tồn tại; **không** thay thế nhau. Queue exclusive/server-named thường phù hợp cho reply queue nhưng không phù hợp làm nơi giữ payment commands khi consumer offline.

## 5. Queue expiration bằng policy thay vì hardcode

Nếu có quyền quản trị broker, RabbitMQ khuyến nghị dùng **policy** cho TTL để có thể điều chỉnh linh hoạt, không buộc tất cả applications redeploy/redeclare queue.

Ví dụ Unix shell trong vhost lab, áp dụng **chỉ** cho queues có prefix riêng:

~~~bash
rabbitmqctl set_policy "lab-reply-expiry" \
  "^lab[.]reply[.]" \
  '{"expires":60000}' \
  --apply-to queues \
  --priority 5
~~~

Ý nghĩa:

- `expires` là policy key cho **queue TTL** (không phải `message-ttl`).
- Regex `^lab[.]reply[.]` chỉ match queues dự kiến.
- `--apply-to queues` tránh áp dụng vào exchanges/streams.
- Policy priority xử lý khi có nhiều policies match, theo quy tắc hiệu lực của RabbitMQ.
- Quyền quản trị cần được giới hạn; không đổi policy rộng `.*` trên production nếu chưa đánh giá queue bị ảnh hưởng.

### 5.1. Vì sao x-arguments cứng dễ gây lỗi vận hành?

Khi queue đã tồn tại, khai báo lại với `x-expires` hoặc `x-message-ttl` khác có thể gây `PRECONDITION_FAILED` tùy thuộc equality checks/queue type/version. Xóa queue để thay arguments có thể **xóa cả backlog**.

Policies có thể đổi runtime, nhưng thay TTL retroactive cũng có tác động ngoài dự kiến lên messages hiện có. Cần canary, kiểm tra effective policy và đánh giá thời điểm cleanup.

## 6. Message TTL: thời gian mỗi message được giữ trong queue

Khác queue TTL, message TTL đo khoảng một message có thể **được giữ trong queue trước khi giao**. Có hai cách phổ biến:

1. **Per-queue message TTL**: tất cả messages trong queue chịu `x-message-ttl` hoặc policy `message-ttl`.
2. **Per-message TTL**: publisher truyền property `expiration` khi basic.publish; các messages khác nhau có thể có thời hạn khác nhau.

RabbitMQ bảo đảm **expired message không được gửi tới consumer qua `basic.deliver` hoặc trả qua `basic.get-ok`**. Tuy nhiên cleanup vật lý/dead-lettering có thể chậm, xem phần **head-of-line**.

### 6.1. Per-queue message TTL: `x-message-ttl`

~~~java
Map<String, Object> args = new HashMap<>();
args.put("x-message-ttl", 30_000); // 30s

channel.queueDeclare(
    "lab.payments.pending",
    true, false, false, args
);
~~~

Mỗi message được route vào queue trên chỉ có thể nằm chờ tối đa 30 giây theo TTL hiệu lực. Queue **vẫn tồn tại** nếu message bị expire.

### 6.2. Per-message TTL: property `expiration`

~~~java
AMQP.BasicProperties props =
    new AMQP.BasicProperties.Builder()
        .deliveryMode(2)
        .contentType("application/json")
        .messageId("evt-1001")
        .expiration("10000") // AMQP expiration bắt buộc là STRING
        .build();

channel.basicPublish(
    "payments.events", "payment.authorize",
    props, body
);
~~~

- `"10000"` nghĩa là **10.000 ms = 10 giây**.
- Đây là **chuỗi chỉ gồm chữ số** trong `BasicProperties`; không phải integer `10000`, `"10s"` hay timestamp ISO.
- Property áp dụng cho publication này; mỗi queue mà publication được route tới giữ TTL của message theo ngữ cảnh queue đó.
- `deliveryMode=2` giúp lựa chọn persistent delivery, **không loại bỏ TTL**.
- Trường `expiration` không phải consumer ACK timeout, HTTP request timeout hay dead-letter retry count.

## 7. Khi nhiều message TTL cùng áp dụng: ngưỡng thấp hơn có hiệu lực

Một message có thể được gửi tới queue đang có `x-message-ttl` và bản thân nó có property `expiration`.

**RabbitMQ chọn giá trị TTL thấp hơn.**

| Queue message TTL | Publication `expiration` | TTL hiệu lực của message trong queue |
| --- | --- | --- |
| `30000` | Không có | 30 giây |
| Không có | `"10000"` | 10 giây |
| `30000` | `"10000"` | 10 giây |
| `5000` | `"10000"` | 5 giây |
| `0` | `"10000"` | Có thể expire ngay nếu không giao tức thì |
| Không cấu hình | Không có | Không có TTL từ hai cơ chế này |

### 7.1. Ví dụ một publish qua fanout đến hai queues

~~~mermaid
flowchart LR
    P["Publisher message<br/>expiration=20000"] --> E["Fanout exchange"]
    E --> A["Queue A<br/>x-message-ttl=5000"]
    E --> B["Queue B<br/>x-message-ttl=60000"]
    A --> AC["A: TTL hiệu lực 5s"]
    B --> BC["B: TTL hiệu lực 20s"]
~~~

**TTL message được đánh giá theo từng queue.** Cùng publication có thể hết hạn ở Queue A sau 5 giây, nhưng vẫn còn hợp lệ ở Queue B. Expiration ở A không tự xóa bản của B.

### 7.2. Queue TTL có “tham gia chọn min” không?

**Không.** `x-expires` đo inactivity của queue, không phải thời hạn của message. Nếu queue bị xóa theo `x-expires`, tất cả messages bên trong biến mất vì queue deletion; đó là một **kết quả xóa queue độc lập**, không phải min(message TTL, queue TTL) theo nghĩa message expiration.

## 8. TTL có bắt đầu lại khi NACK/requeue không?

Khi message đã được enqueue và sau đó được **requeue** do `basicNack(...,true)` hoặc channel closure, RabbitMQ giữ **thời điểm expiry gốc** của message theo tài liệu TTL.

Ví dụ:

~~~text
00:00 Message M vào queue, x-message-ttl=10000 (10s)
00:03 Consumer nhận M
00:08 Consumer NACK requeue=true
00:10 M đã tới hạn expiry gốc
~~~

NACK/requeue **không tặng thêm một vòng 10 giây từ 00:08**. Nếu muốn delay retry 10 giây, cần queue retry/DLX hoặc quorum delayed-retry được thiết kế riêng, không lợi dụng requeue để reset TTL.

### 8.1. Message đã được giao cho consumer trước TTL thì sao?

Message TTL áp dụng cho thời gian **message nằm trong queue trước delivery**. Nó **không phải deadline cho handler đã nhận delivery**. Nếu consumer đã nhận message và đang xử lý lâu, broker không mặc định hủy business transaction chỉ vì deadline theo queue đã trôi qua.

Cần:

- Consumer-side processing timeout nếu nghiệp vụ yêu cầu.
- Business deadline trong event payload (ví dụ `expiresAtUtc`) được kiểm tra **trước commit**.
- Manual consumer ACK sau transaction, xử lý idempotent nếu redelivery.
- Không coi `x-message-ttl` là cơ chế hủy HTTP call hay database query đang chạy.

### 8.2. TTL bằng 0

`x-message-ttl=0` cho phép message được giao ngay nếu consumer có khả năng nhận tại thời điểm đến queue; nếu không, message expire. Đây không phải `mandatory` và **không phát `basic.return` khi message hết hạn**; với DLX cấu hình đúng, message có thể bị dead-letter.

## 9. Message hết hạn, Queue vẫn còn: DLX có vai trò gì?

Message TTL hết hạn là một trong những **sự kiện dead-letter** được RabbitMQ hỗ trợ. Với queue có dead-letter exchange, broker có thể republish expired message qua DLX theo routing key quy định.

~~~mermaid
flowchart LR
    PUB["Publisher persistent message"] --> MAIN["Work queue<br/>message TTL=30000"]
    MAIN -->|"Chưa expire, có consumer"| C["Consumer"]
    MAIN -->|"Expire"| CHECK{"DLX configured?"}
    CHECK -->|"Có"| DLX["payments.dlx"]
    DLX --> DLQ["payments.expired.dlq"]
    CHECK -->|"Không"| DROP["Discard message"]
~~~

### 9.1. Queue expiration hoàn toàn khác

Khi **cả queue** bị xóa do `x-expires`/`expires`:

~~~text
Queue Q unused >= x-expires
  => RabbitMQ xóa queue Q
  => mọi message còn bên trong cũng bị xóa
  => KHÔNG dead-letter từng message còn lại
~~~

Đây là điều RabbitMQ DLX Guide nêu **rõ ràng**. **Không sử dụng queue TTL để thực hiện delayed retry**, vì queue TTL không chuyển nội dung sang DLX khi xóa queue.

### 9.2. Bảng sự kiện dead-letter

| Sự kiện | Có thể dead-letter? | `x-death.reason` thường gặp |
| --- | --- | --- |
| Per-message expiration | Có, nếu DLX route hợp lệ | `expired` |
| Per-queue message TTL expiration | Có, nếu DLX route hợp lệ | `expired` |
| Consumer `basicNack(tag,false,false)` | Có | `rejected` |
| Consumer `basicReject(tag,false)` | Có | `rejected` |
| Queue length overflow có drop/head | Có nếu cấu hình DLX phù hợp | `maxlen` |
| Quorum delivery limit vượt ngưỡng | Có nếu DLX được cấu hình | `delivery_limit` |
| **Queue itself hết hạn do `x-expires`** | **Không** | Không có `x-death` cho nội dung bị xóa |
| `basicNack(...,requeue=true)` | Không (đây là requeue) | Không tạo dead-letter event |

## 10. Vì sao expired messages vẫn có thể được thấy trong queue statistics?

Một chi tiết quan trọng trong RabbitMQ TTL Guide: **“đã hết hạn”** và **“đã bị cleanup vật lý/dead-letter”** không nhất thiết diễn ra cùng lúc.

### 10.1. Head-of-line expiration

Với per-message TTL, một message hết hạn **ở giữa queue** có thể nằm sau message chưa hết hạn, chờ đến khi nó tiến đến đầu queue mới được xóa/dead-letter.

~~~text
Queue:
  [A: expires after 60s]  [B: expires after 5s]  [C: expires after 5s]

Sau 10 giây không có consumer:
  A vẫn chưa expire.
  B và C đã hết TTL.
  B/C có thể chưa được dọn vì đứng sau A.

RabbitMQ đảm bảo B/C không được deliver khi đã expired,
nhưng metrics Ready/bytes có thể vẫn tính các bản chưa cleanup.
~~~

Theo tài liệu hiện hành:

- **Quorum queues** dead-letter expired messages khi chúng tới đầu queue.
- **Classic queues** dead-letter expired messages khi tới đầu queue hoặc khi queue nhận notification về policy change ảnh hưởng tới nó.
- Với TTL được gắn **retroactively** vào queue đã có backlog, quá trình discard có thể bị trì hoãn cho đến khi message tới đầu queue.
- Sau khi policy đổi, những expired messages có thể còn chiếm resources và xuất hiện trong queue statistics.

### 10.2. Không dùng Ready count làm bằng chứng chưa expired

Một dashboard hiển thị `messages_ready=1000` dù 400 messages đã vượt TTL **không chứng minh RabbitMQ vẫn sẽ deliver 400 messages đó**. Có thể chúng đang chờ cleanup ở phía sau các messages chưa expire.

Mặt khác, không nên dùng “chưa thấy DLQ tăng” làm bằng chứng TTL chưa hết, vì dead-letter có thể chưa được thực thi nếu expired messages còn kẹt phía sau.

### 10.3. Vì sao policy TTL mới áp dụng có thể gây đỉnh tải?

Giảm policy `message-ttl` từ một giờ xuống 10 giây với queue backlog lớn có thể khiến nhiều message lập tức trở thành expired **theo điều kiện retention**, nhưng việc cleanup/dead-letter diễn ra theo cơ chế queue và có thể tạo burst tại DLX/DLQ khi messages được dọn.

Cần:

- Đo queue Ready, Unacked, bytes và DLQ depth.
- Kiểm soát consumer traffic và retention.
- Thử policy trên vhost lab/queue canary.
- Dự trù disk/network cho dead-letter burst.
- Không kỳ vọng broker giải phóng disk/RAM tức thì sau khi giảm TTL.

## 11. TTL và consumer delivery: không thay thế business deadline

Có ba loại thời hạn thường bị trộn lẫn:

| Thời hạn | Đối tượng | Thiết lập | Ai kiểm tra? |
| --- | --- | --- | --- |
| Queue TTL | Queue unused | `x-expires`/`expires` | RabbitMQ |
| Message TTL | Time-in-queue trước delivery | `x-message-ttl`/`expiration` | RabbitMQ |
| Business deadline | Tác vụ còn hợp lệ đến khi nào | Payload/header `deadlineUtc` | **Ứng dụng** |
| Consumer processing timeout | Handler chạy được bao lâu | App/runtime config | **Ứng dụng** |
| Consumer ack timeout | Delivery unacked quá lâu | Broker config/policy theo version | RabbitMQ |

Ví dụ `AuthorizePayment` gửi lúc 11:00:00, message TTL là 15 giây; consumer nhận lúc 11:00:14 và thực hiện giao dịch 10 giây. TTL của broker **không tự ngắt** transaction vào 11:00:15. Nếu nghiệp vụ yêu cầu hoàn thành trước deadline, consumer phải so `deadlineUtc` **ngay trước side effect**.

### 11.1. Expiration race

RabbitMQ có thể đã ghi delivery vào socket lúc message còn hợp lệ, nhưng trước khi callback Java nhận body, thời hạn wall-clock đã trôi qua. Đây không phải broker vi phạm hợp đồng; việc một expired message không được deliver sau khi broker phát hiện expiry có giới hạn bởi network timing.

Do đó, nếu **deadline có ý nghĩa tài chính**, luôn validate business deadline trên consumer; đừng dùng TTL như cơ chế kiểm tra cuối.

### 11.2. Message expiration không phải thời gian sống toàn cục

Một publication fanout vào nhiều queues có thể còn được giữ lâu hơn ở queue khác; khi dead-letter, message được **republish sang exchange đích**, thay đổi queue và routing context. Nếu cần deadline toàn hệ thống, truyền `expiresAtUtc` ổn định trong event, không dựa vào TTL queue đơn lẻ.

## 12. Cấu hình DLX cho message TTL

Để message hết TTL được lưu lại để kiểm tra, cần khai báo một dead-letter exchange và đích route hợp lệ.

~~~mermaid
flowchart LR
    P["Publisher"] --> X["payments.exchange"]
    X --> MAIN["payments.pending<br/>message TTL=30000"]
    MAIN -->|"Expired"| DX["payments.dlx"]
    DX --> DLQ["payments.expired.dlq"]
    DLQ --> OBS["Observability / manual inspection"]
~~~

Một queue có thể được cấu hình DLX bằng:

- **Policy**: `dead-letter-exchange` và `dead-letter-routing-key`.
- **Queue declaration**: `x-dead-letter-exchange` và `x-dead-letter-routing-key`.

RabbitMQ khuyến nghị dùng **policy** trong production vì có thể thay đổi mà không redeploy/migrate queue. Khi cả x-arguments và policy cùng cấu hình DLX, x-arguments **được ưu tiên**.

### 12.1. Chính sách TTL + DLX áp dụng theo prefix

Ví dụ CLI Unix shell trên vhost lab:

~~~bash
rabbitmqctl set_policy "lab-payment-expiry" \
  "^lab[.]payments[.]pending$" \
  '{"message-ttl":30000,"dead-letter-exchange":"lab.payments.dlx","dead-letter-routing-key":"expired"}' \
  --apply-to queues \
  --priority 10
~~~

Trước khi dùng:

1. Tạo DLX exchange `lab.payments.dlx`.
2. Tạo DLQ `lab.payments.expired.dlq` durable.
3. Bind DLQ vào DLX với key `expired`.
4. Xác minh quyền configure/read/write và effective policy.
5. Chỉ sau đó publish events thử nghiệm.

**Không** áp dụng policy `.*` trên toàn vhost nếu không hiểu tất cả queues bị ảnh hưởng.

### 12.2. DLX không phải cơ chế bảo đảm tuyệt đối

RabbitMQ DLX là một lần republish bên trong broker và có thể thất bại nếu exchange đích không tồn tại, binding sai, target queue unavailable hoặc thiếu quorum. Mặc định dead-letter transfer không luôn sử dụng publisher confirms nội bộ, nên **không thể mặc định bảo đảm at-least-once** cho mọi kiểu queue.

Quorum queues có tùy chọn **at-least-once dead-lettering** khi cấu hình đúng (strategy, overflow/policy và các điều kiện liên quan theo version); cơ chế này có thêm chi phí và có thể tạo duplicates ở DLQ đích. Các message dead-letter chưa được confirm có thể tiếp tục chiếm resources ở source queue.

### 12.3. TTL và durable delivery

Một message `deliveryMode=2` vào durable queue vẫn có thể expire theo TTL — persistent chỉ phục vụ khả năng giữ qua restart **trong thời gian còn hợp lệ**. Nếu DLQ phải giữ message qua restart, cần queue đích durable và delivery mode phù hợp.

## 13. Các header `x-death` khi message expire

Với AMQP 0-9-1, RabbitMQ ghi lịch sử dead-letter trong header `x-death`. Khi message hết TTL, các trường thường gồm:

| Trường | Ý nghĩa |
| --- | --- |
| `queue` | Queue mà message rời khỏi |
| `reason` | `expired`, `rejected`, `maxlen` hoặc `delivery_limit` |
| `count` | Số death events được nén theo cặp queue/reason |
| `exchange` | Exchange trước lần dead-letter liên quan |
| `time` / metadata phù hợp | Dấu thời gian theo phiên bản/protocol |
| `routing-keys` | Routing keys liên quan |
| `original-expiration` | Giá trị expiration ban đầu khi có, để trace |

Ngoài ra có các headers `x-first-death-queue`, `x-first-death-reason`, `x-first-death-exchange` và `x-last-death-*` theo RabbitMQ 4.x.

Khi dead-letter, RabbitMQ **gỡ property `expiration`** của AMQP 0-9-1 publication để message không **lặp lại chính TTL đó ở mỗi queue đích**; giá trị gốc có thể được ghi vào death history metadata. Vì thế đừng mong đọc `getExpiration()` ở DLQ rồi thấy TTL cũ nguyên vẹn.

### 13.1. `x-death` không phải số lần xử lý nghiệp vụ

- `basicNack(requeue=true)` không tạo dead-letter event.
- Publisher republish tạo broker message mới với lịch sử riêng.
- `x-death.count` không chứng minh consumer đã commit hay database đã ghi bao nhiêu lần.
- `x-death.reason=expired` chỉ nói về **message expiration** ở một queue; nó không ghi việc queue bị xóa do `x-expires`.
- Broker có thể nén nhiều sự kiện death theo cặp queue/reason để không làm header tăng vô hạn.

Dedupe vẫn phải dùng business event ID và transactional inbox, không dùng `x-death` làm primary key.

## 14. So sánh các trường hợp cấu hình qua một timeline

Giả sử:

~~~text
11:00:00  Queue Q được khai báo:
          x-expires=120000          (120s unused)
          x-message-ttl=30000       (30s message residence)
          DLX=payments.dlx

11:00:05  Message A vào Q, expiration="10000" (10s)
11:00:15  A đã đến hạn message TTL (nếu chưa delivered)
11:00:35  Message B vào Q, không có expiration
11:01:05  B đến hạn message TTL 30s (nếu chưa delivered)
11:02:00+ Q có thể bị xóa nếu đủ 120s unused kể từ lần sử dụng cuối
~~~

**Chú ý:** Thời điểm Q bị xóa phụ thuộc việc queue có consumer, redeclare và basic.get. Publish B vào Q không giống `queueDeclare` hoặc `basicGet` theo tiêu chí lease của RabbitMQ; không lấy thời điểm publish làm phép tính tự động reset queue TTL.

### 14.1. Những kết quả đáng chú ý

- A có thể được DLX sau khi expire dù queue Q còn.
- B có thể được DLX sau 30s dù queue Q còn.
- Nếu Q bị xóa do queue TTL khi vẫn chứa messages, **những message còn lại không được DLX**.
- Một consumer còn online giữ Q được dùng, nhưng messages chờ trong Q vẫn có TTL và có thể expire.
- Vì cleanup không tức thì, quan sát DLQ tăng có thể trễ so với thời điểm TTL logic.

### 14.2. Không nên đặt `x-expires` trên queue chứa nghĩa vụ chưa hoàn thành

Ví dụ queue `payments.commands` có 500 commands nhưng Billing workers ngừng hơn 2 phút. Nếu queue có `x-expires=120000` và không được redeclare/basic.get, toàn queue có thể biến mất cùng 500 commands mà **không có DLQ**. Do đó chỉ đặt queue TTL cho tài nguyên đúng là ephemeral, hoặc có nguồn bền vững khác bảo vệ các message còn lại.

## 15. Java Client: khai báo hai queue độc lập để kiểm chứng

Một chương trình lab có thể tạo:

- `lab.ttl.message.<random>`: **durable classic queue**, `x-message-ttl=3000` và DLX route tới DLQ.
- `lab.ttl.queue.<random>`: **durable classic queue chỉ để demo expiration**, `x-expires=12000`, **không có consumer** và không có polling.
- `lab.ttl.dead.<random>`: DLQ durable, không có message TTL.
- `lab.ttl.dlx.<random>`: direct exchange durable, binding DLQ key `expired`.

### 15.1. Nguyên tắc quan sát

1. Gửi `M` vào message-TTL queue, chờ publisher confirm.
2. Sau hơn 3 giây, đọc DLQ bằng `basicGet`; đây là **queue khác**, nên không làm mới lease của queue-expiration demo.
3. Gửi `Q` vào queue-TTL demo, chờ confirm.
4. Không đăng ký consumer và không redeclare/basic.get queue-TTL demo.
5. Sau hơn 12 giây, kiểm tra queue này trong Management UI/CLI, **không polling liên tục bằng queueDeclare/basicGet**.
6. Xác nhận: message M có thể xuất hiện trong DLQ; khi queue Q bị xóa, message Q **không xuất hiện ở DLQ vì queue expiration**.

Đây là **hai đường thử nghiệm riêng biệt**; không dùng cùng queue vừa kiểm tra TTL của message vừa cố chứng minh TTL của chính queue bằng việc polling liên tục.

## 16. Java Client lab hoàn chỉnh: message TTL → DLQ, queue TTL → delete

Java 11+, dependency `com.rabbitmq:amqp-client`, RabbitMQ ở `localhost:5672`, tài khoản lab qua environment variables. Chương trình không thực hiện xóa queue nghiệp vụ hay thay đổi policy toàn vhost.

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.Map;
import java.util.UUID;

public final class QueueVsMessageTtlLab {
    public static void main(String[] args) throws Exception {
        String user = System.getenv("RABBITMQ_USER");
        String pass = System.getenv("RABBITMQ_PASSWORD");
        if (user == null || pass == null) {
            throw new IllegalStateException(
                "Set RABBITMQ_USER and RABBITMQ_PASSWORD");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername(user);
        factory.setPassword(pass);

        String suffix =
            UUID.randomUUID().toString().replace("-", "");
        String messageQueue = "lab.ttl.message." + suffix;
        String queueLease = "lab.ttl.queue." + suffix;
        String dlq = "lab.ttl.dead." + suffix;
        String dlx = "lab.ttl.dlx." + suffix;

        try (Connection connection =
                 factory.newConnection("ttl-comparison-lab");
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare(
                dlx, BuiltinExchangeType.DIRECT, true);
            channel.queueDeclare(dlq, true, false, false, null);
            channel.queueBind(dlq, dlx, "expired");

            Map<String, Object> ttlArgs = new HashMap<>();
            ttlArgs.put("x-queue-type", "classic");
            ttlArgs.put("x-message-ttl", 3_000);
            ttlArgs.put("x-dead-letter-exchange", dlx);
            ttlArgs.put("x-dead-letter-routing-key", "expired");

            channel.queueDeclare(
                messageQueue, true, false, false, ttlArgs);

            // Durable queue TTL chỉ để chứng minh cả queue bị xóa.
            // Không dùng x-expires cho payment/order work queue thật.
            Map<String, Object> leaseArgs = new HashMap<>();
            leaseArgs.put("x-queue-type", "classic");
            leaseArgs.put("x-expires", 12_000);
            // Gắn DLX để kiểm chứng: cả queue expire KHÔNG DLX.
            leaseArgs.put("x-dead-letter-exchange", dlx);
            leaseArgs.put("x-dead-letter-routing-key", "expired");

            channel.queueDeclare(
                queueLease, true, false, false, leaseArgs);

            channel.confirmSelect();

            AMQP.BasicProperties persistent =
                new AMQP.BasicProperties.Builder()
                    .deliveryMode(2)
                    .contentType("text/plain")
                    .build();

            channel.basicPublish(
                "", messageQueue, true, persistent,
                "MESSAGE-TTL-M".getBytes(StandardCharsets.UTF_8));

            channel.basicPublish(
                "", queueLease, true, persistent,
                "QUEUE-TTL-Q".getBytes(StandardCharsets.UTF_8));

            channel.waitForConfirmsOrDie(10_000L);
            System.out.println("CONFIRMED, suffix=" + suffix);

            // Khi không có consumer, M thường expire ở queue head
            // và được dead-letter qua DLX sau khoảng 3 giây.
            Thread.sleep(5_000L);

            GetResponse dead = channel.basicGet(dlq, false);
            if (dead != null) {
                System.out.println(
                    "DLQ BODY=" + new String(
                        dead.getBody(), StandardCharsets.UTF_8));
                System.out.println(
                    "DLQ x-death=" +
                    dead.getProps().getHeaders().get("x-death"));
                channel.basicAck(
                    dead.getEnvelope().getDeliveryTag(), false);
            } else {
                System.out.println(
                    "DLQ chưa có message; xem cleanup/timing.");
            }

            // KHÔNG passiveDeclare, basicGet, queueDeclare lại
            // queueLease trong khi đợi nó tự hết hạn!
            Thread.sleep(10_000L);

            System.out.println(
                "CHECK queue lease with rabbitmqctl/UI: "
                + queueLease);
            System.out.println(
                "If expired: queue disappears; Q not dead-lettered.");
            System.out.println(
                "Lab DLQ queue: " + dlq);
        }

        // Mỗi lượt chạy dùng tên mới. Chỉ dọn trên lab,
        // kiểm tra message chưa ACK trước khi xóa.
    }
}
~~~

### 16.1. Điều chương trình có thể quan sát

Với điều kiện broker không có policy khác tác động, message M ở **đầu** message-TTL queue, nên thường được dead-letter sau khoảng 3 giây. Queue-lease Q không có consumer/redeclare/basic.get và sau hơn 12 giây unused sẽ **đủ điều kiện** bị xóa.

Không khẳng định RabbitMQ bắt buộc xóa Q đúng tại `12.000 ms` hoặc DLQ message xuất hiện đúng ở giây thứ 3; những hoạt động này có scheduling/cleanup timing.

### 16.2. Không dùng `queueDeclarePassive` để polling queue TTL

`queueDeclarePassive(...)` đọc trạng thái queue và có thể làm việc xác minh lẫn lease không rõ ràng theo version, đồng thời ném `NOT_FOUND` làm **đóng channel** nếu queue đã bị xóa. Cách an toàn cho lab là xem **Management UI/CLI** bên ngoài, hoặc kiểm tra **một lần** sau thời gian chờ và xử lý channel close như kết quả bình thường.

Nếu RabbitMQ vẫn hiển thị queue sau 12 giây, không kết luận sai ngay: rabbitmq.com/docs/ttl nói broker **không cam kết xóa tức thì** sau khi đạt ngưỡng unused.

### 16.3. Một lưu ý về demo `x-arguments`

Ví dụ dùng x-arguments để học API; production nên ưu tiên broker policies cho TTL/DLX. Khi đổi arguments của queue đã tồn tại, việc redeclare có thể báo `PRECONDITION_FAILED`. Các queue lab dùng UUID mới để tránh xung đột tên/arguments.

## 17. Java Client: per-message expiration và giới hạn thấp hơn

Giả sử một queue có `x-message-ttl=10000`. Publisher tạo hai messages:

~~~java
AMQP.BasicProperties shortLived =
    new AMQP.BasicProperties.Builder()
        .messageId("evt-short")
        .expiration("2000") // thấp hơn queue TTL: 2s
        .deliveryMode(2)
        .build();

AMQP.BasicProperties longLived =
    new AMQP.BasicProperties.Builder()
        .messageId("evt-long")
        .expiration("30000") // queue TTL 10s thắng
        .deliveryMode(2)
        .build();

channel.basicPublish("", "lab.ttl.short", shortLived,
    "short".getBytes(StandardCharsets.UTF_8));

channel.basicPublish("", "lab.ttl.short", longLived,
    "long".getBytes(StandardCharsets.UTF_8));
~~~

Đoạn này giả sử queue `lab.ttl.short` đã được khai báo với `x-message-ttl=10000`. Những message sẽ có TTL hiệu lực lần lượt **2 giây** và **10 giây**. Với per-message TTL khác nhau, expired message có thể còn đứng sau message chưa expired; **đừng thiết kế deadline phụ thuộc tốc độ dọn DLX vật lý**.

## 18. Spring AMQP: `QueueBuilder.ttl()` khác `QueueBuilder.expires()`

Spring AMQP có hai phương thức với tên rất dễ nhầm:

~~~java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;

Queue messageExpiring = QueueBuilder
    .durable("lab.spring.ttl.messages")
    .ttl(30_000)                  // x-message-ttl: 30s cho MESSAGE
    .deadLetterExchange("lab.spring.ttl.dlx")
    .deadLetterRoutingKey("expired")
    .build();

Queue unusedQueue = QueueBuilder
    .durable("lab.spring.ttl.temporary")
    .expires(120_000)             // x-expires: xóa QUEUE nếu unused 120s
    .build();
~~~

Đây là đoạn cấu hình bean/Java snippet; nếu muốn sử dụng trong Spring Boot, đặt thành `@Bean` của một `@Configuration` và khai báo DLX/binding phù hợp.

| Spring method | RabbitMQ optional argument | Tác động |
| --- | --- | --- |
| `QueueBuilder.ttl(30000)` | `x-message-ttl` | Message hết hạn sau tối đa 30 giây chờ queue |
| `QueueBuilder.expires(120000)` | `x-expires` | Queue tự xóa sau 120 giây unused |
| `deadLetterExchange("name")` | `x-dead-letter-exchange` | Republish expired/rejected messages vào DLX |
| `deadLetterRoutingKey("expired")` | `x-dead-letter-routing-key` | Đặt key cho DLX |
| `QueueBuilder.durable(...)` | `durable=true` | Giữ queue metadata qua broker restart, nếu không bị xóa theo TTL |

**Lưu ý production:** Khi DLX/TTL policies được quản trị tại broker, đừng đồng thời hardcode những x-arguments mâu thuẫn ở Spring Boot. Chính sách hạ tầng phải có owner và migration plan rõ ràng.

## 19. Spring Boot: topology và message expiration đầy đủ

Ví dụ Spring Boot với dependency `spring-boot-starter-amqp` tạo ba queues phục vụ lab:

- `lab.spring.payments.pending`: **message TTL 5 giây**, dead-letter sang DLQ.
- `lab.spring.payments.expired`: DLQ durable, không có TTL tự động.
- `lab.spring.rpc.reply.temporary`: **queue TTL 30 giây**, chỉ để quan sát lifecycle unused.

### 19.1. Khai báo topology

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class TtlTopologyConfiguration {

    @Bean
    DirectExchange paymentDlx() {
        return new DirectExchange(
            "lab.spring.payments.dlx", true, false);
    }

    @Bean
    Queue paymentPendingQueue() {
        return QueueBuilder
            .durable("lab.spring.payments.pending")
            .ttl(5_000) // message TTL
            .deadLetterExchange("lab.spring.payments.dlx")
            .deadLetterRoutingKey("expired")
            .build();
    }

    @Bean
    Queue paymentExpiredQueue() {
        return QueueBuilder
            .durable("lab.spring.payments.expired")
            .build();
    }

    @Bean
    Binding expiredBinding(
            Queue paymentExpiredQueue,
            DirectExchange paymentDlx) {
        return BindingBuilder.bind(paymentExpiredQueue)
            .to(paymentDlx)
            .with("expired");
    }

    @Bean
    Queue temporaryRpcReplyQueue() {
        // Durable chỉ để demo; không đặt x-expires
        // vào business work queue.
        return QueueBuilder
            .durable("lab.spring.rpc.reply.temporary")
            .expires(30_000) // queue TTL unused
            .build();
    }
}
~~~

**Quan trọng:** Spring `RabbitAdmin` có thể redeclare beans khi kết nối/reconnect. Việc redeclare queue TTL làm mới inactivity lease, có thể khiến queue không bị xóa ở thời điểm dự kiến. Khi thử `x-expires`, không để ứng dụng liên tục kiểm tra/redeclare queue trong thời gian chờ.

### 19.2. Gửi message có TTL riêng

~~~java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

import java.nio.charset.StandardCharsets;

@Service
public class ExpiringPaymentPublisher {
    private final RabbitTemplate rabbit;

    public ExpiringPaymentPublisher(RabbitTemplate rabbit) {
        this.rabbit = rabbit;
    }

    public void publish(String eventId, String payload) {
        MessageProperties props = new MessageProperties();
        props.setContentType(
            MessageProperties.CONTENT_TYPE_JSON);
        props.setContentEncoding("utf-8");
        props.setMessageId(eventId);
        props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
        props.setExpiration("2000"); // string milliseconds

        Message message = new Message(
            payload.getBytes(StandardCharsets.UTF_8), props);

        rabbit.send(
            "", "lab.spring.payments.pending", message);
    }
}
~~~

Vì queue message TTL là `5000 ms` và publication `expiration="2000"`, **TTL hiệu lực là 2000 ms**. Khi chưa có consumer, message expire và được dead-letter nếu topology DLX hoạt động; **queue không bị xóa**.

### 19.3. Publisher confirms không thay business deadline

Code Spring trên minh họa message TTL chứ chưa xác nhận broker đã nhận message. Với nghiệp vụ quan trọng, bật `spring.rabbitmq.publisher-confirm-type=correlated`, dùng `CorrelationData`, mandatory returns và durable outbox. Publisher ACK không ngăn message hết TTL khi vẫn nằm trong queue. Consumer phải kiểm tra `deadlineUtc` trong payload nếu business effect có thời hạn độc lập.

## 20. Delayed retry: phải dùng message TTL, không dùng queue TTL

Một chiến lược retry lịch sử là cho message qua **retry queue** có `x-message-ttl` rồi DLX về work queue.

~~~mermaid
flowchart LR
    PUB["Publisher"] --> W["Work queue"]
    W --> C["Consumer"]
    C -->|"NACK requeue=false"| DX1["Work DLX"]
    DX1 --> R["Retry queue<br/>message TTL=10000"]
    R -->|"Message expires"| DX2["Retry DLX"]
    DX2 --> W
~~~

Trong mô hình này:

1. Consumer gặp lỗi tạm và NACK với `requeue=false`.
2. Work queue dead-letter sang retry exchange/queue theo policy.
3. Message được giữ ở retry queue trong 10 giây.
4. Khi **message hết hạn**, broker dead-letter về work exchange/queue.
5. Consumer xử lý lại theo retry budget và idempotency.

**Đừng dùng `x-expires=10000` trên retry queue để làm delay.** Khi queue hết unused TTL, broker xóa **cả queue và messages**, không dead-letter những messages còn lại. Retry queue cần tiếp tục tồn tại trong thời gian delay.

### 20.1. Topology minh họa

~~~text
Exchange: orders.work
Binding:  key order.command -> orders.work.queue

Work queue:
  x-dead-letter-exchange = orders.retry.exchange
  x-dead-letter-routing-key = retry.10s

Retry exchange:
  retry.10s -> orders.retry.10s

Retry queue:
  x-message-ttl = 10000
  x-dead-letter-exchange = orders.work
  x-dead-letter-routing-key = order.command
~~~

Production cần thêm attempts budget, parking-lot DLQ, monitoring, queue durability và cơ chế tránh dead-letter cycle. Không cấu hình vòng retry vô hạn mà không có điều kiện dừng.

### 20.2. Khác nhau giữa delay và scheduling chính xác

Nếu cùng retry queue có:

~~~text
A: TTL 60s, được enqueue trước
B: TTL 5s,  được enqueue sau
~~~

B có thể hết hạn về mặt logic ở giây thứ 5 nhưng chưa được dead-letter vật lý vì **đứng sau A**. Vì vậy một retry queue dùng nhiều per-message TTL khác nhau có thể trễ thời gian.

Cách giảm tác động:

- Dùng **nhiều retry queues theo bucket** với `x-message-ttl` cố định (5s/30s/5m).
- Với quorum queues ở phiên bản thích hợp, đánh giá **native delayed retry** theo tài liệu RabbitMQ.
- Với yêu cầu thời điểm chính xác, dùng scheduler/bảng job/outbox và kiểm tra `notBefore` ở consumer.
- Tránh dùng queue TTL để cài delayed retry dưới bất kỳ hình thức nào.

### 20.3. Dead-letter có thể mất hoặc trùng

DLX là republish bên trong broker. Cơ chế mặc định có thể không bảo đảm dữ liệu qua lỗi đích. Quorum queue có tùy chọn at-least-once DLX trong điều kiện đúng, nhưng retry có thể tạo duplicates ở queue đích. Event ID và idempotency là trách nhiệm ứng dụng.

### 20.4. RabbitMQ 4.3+ native delayed retry

RabbitMQ 4.3 hỗ trợ native delayed retry cho quorum queues; tài liệu khuyến nghị cân nhắc vì không phải đưa message qua nhiều queues và tránh rủi ro riêng của at-most-once dead-letter cycle. Đừng suy ra cấu hình quorum native delayed retry áp dụng cho classic queue. Cần kiểm tra version, delivery counters và policies.

## 21. TTL không bảo toàn business event ordering

~~~text
A: OrderCreated, enqueue 00:00, TTL=30s
B: OrderPaid,    enqueue 00:01, TTL=5s
~~~

B có thể hết hạn sớm hơn A; sau đó được DLX hoặc chờ cleanup. Nếu consumer có hành vi xử lý theo thứ tự business version, một message đã expire có thể tạo **missing predecessor** trong projection. Đừng dùng TTL để tự động giải quyết causal ordering.

Các biện pháp:

- Có `aggregateId`/`aggregateVersion` và version guard.
- Đánh dấu business event expired/aborted qua luồng nghiệp vụ riêng.
- Không coi thứ tự message xuất hiện trong DLQ là thứ tự publish hoặc commit.
- Cùng publication tới nhiều queues có TTL độc lập; một subscriber expire không nói gì về subscriber khác.
- Với priority queue/quorum, cần hiểu expiration scanning theo priority levels; không hứa một vị trí cleanup chính xác cho mọi version.

## 22. Queue TTL, durability và rủi ro mất backlog

Một queue durable có `x-expires` vẫn có thể bị xóa hợp lệ theo chính sách unused, kể cả khi còn persistent messages:

~~~text
00:00 payments.commands durable, x-expires=60000, chưa có consumer
00:10 Publisher gửi 500 persistent commands
01:05 Queue đủ điều kiện unused >= 60s; RabbitMQ xóa queue
01:30 Consumer restart: queue đã không còn
~~~

Bởi vậy, **không đặt `x-expires` trên work queue nghiệp vụ quan trọng** chỉ để dọn “queue không có consumer”. Nếu cần giữ order/payment events qua downtime, queue phải tồn tại khi consumers offline, và hệ thống phải có transactional outbox/reconciliation.

### 22.1. Spring redeclaration có thể che mất dữ liệu

Nếu queue hết TTL rồi Spring `RabbitAdmin` declare lại queue bean cùng tên, Management UI có thể hiển thị queue **mới, rỗng**. Việc thấy queue name tồn tại lúc kiểm tra không chứng minh messages cũ vẫn được bảo toàn. Cần tra queue deletion events, message IDs, publisher confirms, outbox và DLQ.

### 22.2. Khi nào chọn queue tạm kiểu khác?

| Cơ chế | Dùng khi | Cạm bẫy |
| --- | --- | --- |
| Direct Reply-To | RPC response theo pattern hỗ trợ | Không phải durable work queue |
| Exclusive server-named queue | RPC session có connection riêng | Connection đóng → queue bị xóa |
| Auto-delete queue | Subscription tạm gắn consumer lifecycle | Mất queue khi consumer cuối rời |
| `x-expires` | Dọn queue unused/orphan | Queue TTL xóa mọi message, không DLX |
| Durable queue không `x-expires` | Work queue phải giữ backlog khi offline | Cần DLQ/retention và capacity planning |

## 23. Classic/quorum queue và storage không làm mất TTL semantics

| Khía cạnh | Classic | Quorum |
| --- | --- | --- |
| Message TTL | Có | Có |
| Expired-message DLX | Ở head hoặc policy-change event | Khi tới queue head theo docs |
| Storage | Disk-backed theo classic semantics | Replicated log/quorum |
| DLX mặc định | Không mặc định at-least-once | Có thể bật at-least-once khi đủ điều kiện |
| Delayed retry | TTL retry queues/DLX hoặc scheduler | Có native delayed retry trong version hỗ trợ |
| Queue TTL cho business queue | Thường không phù hợp | Cũng không phù hợp làm retention của business backlog |
| Message ordering | FIFO với ngoại lệ concurrency/priority/requeue | Có priority/return semantics theo version |

Quorum replication **không ngăn được quyết định xóa queue/message hợp lệ do TTL**. Với DLX at-least-once, expired messages có thể tiếp tục chiếm tài nguyên ở source cho đến khi đích confirm; storage/quorum health và disk alarms vẫn cần được giám sát.

### 23.1. Business deadline độc lập với broker cleanup

Consumer đã nhận trước TTL có thể vẫn đang xử lý. Việc deadline trôi qua trong lúc handler chạy không tự hủy giao dịch. Đối với payment/booking, kiểm tra `deadlineUtc`/operation state trong database trước khi thực hiện side effect, không dùng queue TTL làm business timeout.

## 24. Publisher confirms, consumer ACK và message TTL là ba lớp độc lập

Một message persistent vào durable queue, publisher nhận confirm ACK, nhưng message hết TTL trước khi consumer nhận. Điều này **không vi phạm publisher confirm**: broker đã chấp nhận publication, rồi queue xử lý retention policy.

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant Q as Durable queue
    participant DLX as Dead-letter exchange
    participant D as Dead-letter queue
    participant C as Consumer
    P->>Q: Publish M (persistent, TTL=5000)
    Q-->>P: Publisher confirm ACK
    Note over Q: Không có consumer, đã quá TTL
    Q->>DLX: Republish expired M
    DLX->>D: Route M, x-death=expired
    Note over C: Không có basic.deliver M từ source queue
~~~

| Cơ chế | Cho biết điều gì? | Không tự bảo đảm |
| --- | --- | --- |
| Publisher confirms | Broker đã xử lý publication đến mức nào | Message không hết TTL sau đó |
| Mandatory returns | Publication có route vào queue theo semantics không | Consumer đã nhận/xử lý |
| Message TTL | Thời gian broker được giữ message trong queue | Deadline nghiệp vụ hoặc chính xác thời điểm DLX cleanup |
| DLX | Cách chuyển một message hết hạn/rejected khỏi source queue | At-least-once trong mọi queue/type/failure mode |
| Consumer manual ACK | Handler đã settle delivery | Không duplicate side effect nếu transaction/ACK race |
| Outbox/inbox | Phục hồi publisher và xử lý idempotent | Chính sách TTL có hợp lý với nghiệp vụ hay không |

### 24.1. Event có deadline mà consumer không nhận được

Nếu payment command hết TTL và DLX bị lỗi, workflow nghiệp vụ có thể kẹt. Với command quan trọng, cần:

- Outbox ở producer để có nguồn dữ liệu gốc.
- Business deadline/operation ID trong DB.
- DLQ có retention, bảo đảm giao nhận và monitoring phù hợp.
- Reconciliation job phát hiện command chưa có kết quả.
- Consumer idempotency khi replay cùng event ID.
- Kế hoạch xử lý command đã quá hạn thay vì cứ retry mãi.

**Không coi TTL là hệ thống phát notification “Expired” tự động** nếu chưa có DLQ/consumer/job tạo ra event đó.

## 25. Quan sát qua Management UI và CLI

Trong RabbitMQ Management UI (thường ở `http://localhost:15672` trong lab):

1. Chọn đúng **virtual host**.
2. Mở **Queues and Streams**, kiểm tra arguments `x-expires`, `x-message-ttl`, DLX và queue type.
3. Xem **effective policies**: `expires` khác `message-ttl`.
4. Xem consumers count; nếu còn consumer online, queue chưa đạt điều kiện unused.
5. Kiểm tra bindings giữa DLX và DLQ.
6. Mở DLQ, xem headers `x-death` và `x-first-death-reason`.
7. Đối chiếu Ready/Unacked với message TTL và khả năng delayed cleanup.
8. Theo dõi queue deletion/redeclare trong broker logs/management audit nếu queue biến mất hoặc rỗng bất thường.

CLI tham khảo trong Compose service tên `rabbitmq`:

~~~bash
docker compose exec rabbitmq rabbitmqctl list_queues name durable auto_delete consumers messages_ready messages_unacknowledged
docker compose exec rabbitmq rabbitmqctl list_policies
docker compose exec rabbitmq rabbitmqctl list_exchanges name type durable
docker compose exec rabbitmq rabbitmqctl list_bindings source_name destination_name routing_key
docker compose exec rabbitmq rabbitmq-diagnostics status
~~~

Các fields/lệnh và vhost options có thể thay đổi theo version; kiểm tra help. Khi cần kiểm tra queue TTL, **không gọi `basic.get`/`queue.declare` lặp lại chính queue đó**: việc giám sát có thể làm mới queue inactivity lease và khiến thử nghiệm sai.

### 25.1. Metrics gợi ý

| Chỉ số | Tại sao quan trọng |
| --- | --- |
| Queue count theo prefix tạm | Phát hiện orphan queues và việc cleanup |
| Ready/Unacked, queue bytes | Dự đoán backlog và storage; expired chưa cleanup có thể còn được tính |
| Expired-message DLX count | Số messages đi qua DLX reason=expired |
| DLQ Ready và oldest age | Phát hiện expired events chưa được xử lý |
| Publisher confirm ACK/NACK/UNKNOWN | Phân biệt publish outcome và expiration |
| Consumer ACK/reject | Phân biệt message processed với expired |
| Queue deletion/redeclare events | Chẩn đoán queue TTL xóa backlog |
| Disk/memory alarms | Delayed cleanup và DLX làm tăng resource pressure |
| Business expired operations | Số workflow quá deadline theo database |

Tên metrics là **đề xuất**, không phải tất cả là built-in metrics của RabbitMQ. Log message ID/death metadata với kiểm soát PII, không nhồi event IDs vào Prometheus labels có cardinality cao.

## 26. Các bài thực hành có kiểm chứng

### 26.1. Lab A — Queue TTL: xóa queue khi unused

1. Khởi tạo broker/vhost lab riêng, không dùng production.
2. Tạo một **queue có tên riêng**, `x-expires=10000`, **không consumer**.
3. Publish một message persistent vào queue đó và nhận publisher confirm.
4. Không gọi `basic.get` hoặc redeclare queue trong khoảng thời gian chờ.
5. Sau hơn 10 giây, kiểm tra tên queue bằng CLI/UI ngoài luồng publisher, tránh poll liên tục.
6. Chấp nhận deletion có thể diễn ra **muộn hơn 10 giây**, vì broker không cam kết thời điểm cleanup chính xác.
7. Nếu queue đã biến mất, xác minh message bên trong **không có trong DLQ chỉ do queue expiration**.
8. Ghi kết quả, không dọn các queues khác của môi trường.

### 26.2. Lab B — Queue có consumer không đạt unused

1. Tạo queue khác với `x-expires=5000`.
2. Đăng ký consumer và giữ subscription online lâu hơn 5 giây.
3. Xem queue vẫn tồn tại, kể cả khi không có message.
4. Cancel consumer, không redeclare/basic.get tiếp.
5. Sau tối thiểu 5 giây unused và thời gian cleanup, quan sát queue có thể bị xóa.
6. Ghi lại sự khác nhau giữa “queue trống” và “queue unused”.

### 26.3. Lab C — Message TTL: expire và DLX

1. Tạo queue `lab.ttl.messages` có `x-message-ttl=3000`, DLX được bind tới DLQ.
2. Không tạo consumer trên source queue.
3. Publish message persistent có event ID, dùng publisher confirms.
4. Chờ qua mốc 3 giây và thời gian scheduling.
5. Kiểm tra message xuất hiện ở DLQ với `x-death.reason=expired`.
6. Xác nhận **source queue vẫn tồn tại**.
7. Kiểm tra DLQ không bị xóa theo `x-expires` nếu cần lưu audit.
8. Nếu không thấy DLQ, kiểm tra queue head, policy, DLX binding và broker logs.

### 26.4. Lab D — Per-message TTL ngắn hơn queue-wide TTL

1. Tạo queue có `x-message-ttl=10000` và DLX.
2. Publish A với `expiration="2000"`.
3. Publish B với `expiration="30000"`.
4. Dựa vào quy tắc min, TTL hiệu lực A là 2 giây, B là 10 giây.
5. Quan sát và ghi mốc DLX lý thuyết so với mốc cleanup thực tế.
6. Thử đổi thứ tự enqueue: message TTL ngắn đứng sau message TTL dài có thể bị trì hoãn cleanup.
7. Không khẳng định DLX callback chính xác vào mili giây thứ 2000.

### 26.5. Lab E — Requeue không reset TTL

1. Queue có message TTL 10 giây, có consumer manual ACK và DLX.
2. Gửi message với event ID ổn định.
3. Consumer nhận lúc khoảng giây thứ 3 rồi `basicNack(requeue=true)` ở giây thứ 8.
4. Quan sát message không nhận “thêm 10 giây mới” từ lúc requeue.
5. Khi expired message tới hạn cleanup, DLQ có thể nhận nó.
6. Tránh hot loop; NACK có giới hạn và ghi log nhận/requeue.
7. Dùng business deadline trong payload nếu nghiệp vụ yêu cầu hủy xử lý sau thời điểm tuyệt đối.

### 26.6. Lab F — Policy TTL thay đổi retroactive

1. Tạo queue canary có một backlog nhỏ, không có DLX production.
2. Gửi messages với các mốc enqueue khác nhau.
3. Áp dụng policy `message-ttl` nhỏ hơn tuổi các messages hiện có.
4. Quan sát expired messages có thể **chưa được dọn ngay** nếu nằm sau unexpired queue head.
5. Có thể chạy consumer lab để queue tiến tới head và cleanup.
6. Ghi Ready/Unacked/DLQ changes; xóa policy lab khi kết thúc.
7. Không apply policy rộng sang hàng trăm queues trên production để học thử.

### 26.7. Phiếu ghi kết quả

| Case | Cấu hình | Queue có còn? | DLQ có message? | Giải thích |
| --- | --- | --- | --- | --- |
| Queue TTL unused | `x-expires=10000` | Có thể không | **Không** do queue expiration | Queue bị xóa |
| Queue TTL có consumer | `x-expires=5000` | Có | Không tự phát DLX | Queue vẫn used |
| Message TTL + DLX | `x-message-ttl=3000` | Có | Có nếu DLX hoạt động | Chỉ message expire |
| Per-message TTL ngắn | `expiration="2000"` | Có | Có khi cleanup | Min TTL |
| Requeue | TTL gốc 10s | Có | Phụ thuộc thời điểm expire | Không reset expiry |
| Retroactive policy | `message-ttl` giảm | Có | Có thể trễ | Head-of-line |

## 27. Troubleshooting theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Queue biến mất sau downtime | `x-expires` policy/x-argument, autoDelete, exclusive hoặc admin delete | Queue arguments, policies, audit |
| Queue biến mất nhưng DLQ không có messages | **Queue TTL không dead-letter contents** | Xem `expires` thay vì `message-ttl` |
| Queue tồn tại mãi dù `x-expires` thấp | Consumer online, redeclare hoặc `basic.get` liên tục | Consumer count, client activity |
| Queue đã unused đủ TTL nhưng chưa biến mất | Cleanup không tức thì | Quan sát thêm, không poll queue |
| Message mất khỏi queue nhưng queue còn | `message-ttl`, consumer ACK, max-length, purge | Policy TTL, DLX/death reason, ACK logs |
| Message expired nhưng Ready count vẫn cao | Head-of-line/policy retroactive | Queue head, per-message TTL, cleanup timing |
| DLQ không tăng sau message TTL | DLX sai binding, target không sẵn sàng, expired chưa tới head | Topology, broker logs, queue type |
| `x-death.reason=expired` nhưng property expiration null | Broker đã gỡ expiration khi DLX | `x-death` và original-expiration |
| Spring queue biến mất rồi xuất hiện lại rỗng | RabbitAdmin redeclare sau TTL | Connection/redeclare logs |
| Retry sau 10s không chính xác | TTL cleanup/head-of-line/scheduler | Thiết kế retry buckets/native delayed retry |
| Consumer vẫn xử lý quá deadline | TTL không hủy delivery đã nhận | Validate `deadlineUtc` tại consumer |
| Queue arguments thay đổi gây channel close | `PRECONDITION_FAILED` do redeclare khác | Policy vs x-arguments, queue migration |
| DLQ đầy disk | Expiry burst và thiếu retention/consumer | DLQ age, message size, disk alarms |
| Queue quorum DLX không gửi được | Target queue unavailable/không có quorum | Quorum health, source DLX pending |
| Producer ACK nhưng consumer không thấy message | Expiration sau ACK, routing hoặc consumer ACK | Confirms, TTL, DLX, bindings |

### 27.1. Runbook điều tra “event bị mất”

1. Tìm `eventId` trong producer/outbox.
2. Kiểm tra publisher confirms ACK/NACK/UNKNOWN và routing key.
3. Xem queue đã bị **xóa** hay chỉ **không còn message**.
4. Kiểm tra `expires`/`x-expires` và consumer count/redeclare/basic.get.
5. Kiểm tra `message-ttl`/`x-message-ttl` và publication `expiration`.
6. Kiểm tra DLX exchange/binding/DLQ, `x-death.reason`.
7. Kiểm tra consumer ACK, TTL race, broker restart và queues classic/quorum.
8. Đối soát business deadline/operation state, replay chỉ khi có idempotency.

## 28. Anti-patterns dễ làm mất dữ liệu

| Anti-pattern | Rủi ro | Thay thế |
| --- | --- | --- |
| Đặt `x-expires` trên payment work queue | Queue và backlog bị xóa khi consumer offline | Durable queue không queue TTL |
| Dùng `x-expires` làm delayed retry | Xóa cả retry queue, không DLX messages | `x-message-ttl` + DLX |
| Nhầm `QueueBuilder.expires()` và `ttl()` | Dọn sai đối tượng | Viết rõ unit test config |
| Gọi `basic.get` mỗi giây để kiểm tra queue TTL | Làm mới inactivity lease | Monitor bằng CLI/UI ngoài queue operations |
| Coi TTL chính xác đến mili giây | Cleanup có thể muộn | Business deadline và scheduler |
| Dùng `expiration="10s"` | Sai định dạng AMQP | Chuỗi milliseconds `"10000"` |
| Coi persistent message không hết TTL | Message vẫn expire đúng policy | Phân biệt storage và retention |
| Nghĩ queue empty mới bị xóa do queue TTL | Queue có Ready vẫn có thể bị xóa | Hiểu “unused” |
| Nghĩ queue durable thắng `x-expires` | Durable không ngăn queue deletion | Không đặt TTL trên work queue |
| Đổi policy trên toàn vhost không thử | Retroactive expiry và DLQ burst | Prefix/canary/rollback |
| Hardcode DLX trong app lẫn broker policy | Quy tắc precedence khó quản trị | Một owner cho topology |
| Không có DLX khi cần xử lý expired commands | Im lặng mất workflow | DLQ + reconciliation |
| Coi `x-death.count` là retry attempts toàn cục | Đếm sai logical retries | Business attempt state |
| Retry queue với nhiều per-message TTL cực khác nhau | Head-of-line delay | Buckets/native delay |
| Quên DLQ durable và broker storage health | Không giữ được audit message qua lỗi | Quorum/retention/monitoring |
| Bỏ qua deadline trên consumer | Handler tiếp tục khi business đã hết hạn | Validate deadline trước side effect |

## 29. Câu hỏi ôn tập

1. `x-expires` khác `x-message-ttl` ở điểm nào?
2. Queue TTL được tính theo lúc queue tạo hay lúc queue unused?
3. Ba điều kiện nào cùng xác định queue “unused”?
4. `basic.get` và redeclare có thể ảnh hưởng đến TTL của queue không?
5. Queue có 100 Ready messages nhưng không consumer, nó có thể bị xóa theo queue TTL không?
6. Queue expiration có dead-letter 100 messages đó không?
7. `x-expires=0` có hợp lệ không? `x-message-ttl=0` thì sao?
8. Property `expiration` của Java Client thuộc kiểu gì và đơn vị nào?
9. Queue message TTL 30 giây, publication expiration 10 giây: TTL hiệu lực là bao nhiêu?
10. Một publication đến hai queues có hai TTL khác nhau có hết hạn đồng thời không?
11. Khi `basicNack(requeue=true)`, thời điểm expiry gốc có reset không?
12. TTL có tự hủy consumer đang xử lý message quá lâu không?
13. Vì sao expired message có thể vẫn được tính trong queue statistics?
14. Head-of-line tác động gì tới DLX khi mỗi message có TTL khác nhau?
15. Vì sao không thấy DLQ tăng chưa đủ chứng minh message chưa expired?
16. `x-death.reason` khi message TTL hết hạn thường là gì?
17. Vì sao dead-lettered message không còn property expiration ban đầu?
18. Nếu Spring RabbitAdmin declare lại queue thì queue expiration lease có thể thay đổi không?
19. QueueBuilder `ttl()` khác `expires()` như thế nào?
20. Vì sao không dùng queue TTL cho payment command có backlog?
21. Delayed retry queue nên dùng `x-message-ttl` hay `x-expires`?
22. Vì sao retry TTL queue có thể không là scheduler chính xác?
23. TTL có thay thế publisher confirms không?
24. Tại sao durable + persistent + confirm vẫn không ngăn message hết TTL?
25. Khi dùng quorum at-least-once dead-lettering, đích unavailable sẽ ảnh hưởng source queue ra sao?
26. Nếu queue biến mất rồi xuất hiện lại rỗng, cần kiểm tra những điều gì?
27. Với business deadline, ứng dụng cần làm gì ngoài cấu hình RabbitMQ TTL?
28. Làm thế nào kiểm thử queue TTL mà không tự gia hạn lease của nó?

## 30. Checklist cho production

- [ ] Đã phân biệt queue lease/inactivity và message residence TTL.
- [ ] `x-expires` chỉ đặt trên queue đúng là ephemeral, không chứa trách nhiệm nghiệp vụ chưa hoàn tất.
- [ ] Biết queue **không cần empty** mới bị xóa khi unused.
- [ ] Không dùng queue TTL làm delayed retry.
- [ ] Đã kiểm tra `x-expires > 0` và đơn vị milliseconds.
- [ ] Đã kiểm tra `x-message-ttl >= 0` và `expiration` là chuỗi số milliseconds.
- [ ] Hiểu khi queue-wide và per-message TTL cùng áp dụng thì giá trị **thấp hơn** thắng.
- [ ] Hiểu TTL được giữ khi message requeue; không reset expiry gốc.
- [ ] Đã cân nhắc cleanup trễ/head-of-line với per-message TTL.
- [ ] Có business deadline trong payload/DB nếu event có hạn tuyệt đối.
- [ ] Consumer kiểm tra deadline/operation state trước business side effect.
- [ ] Có DLX/DLQ khi cần giữ expired commands hoặc evidence.
- [ ] Đã kiểm tra DLX target tồn tại, binding và permissions đúng.
- [ ] Hiểu **queue expiration không dead-letter contents**.
- [ ] Có DLQ retention, disk budget và consumer/reconciliation phù hợp.
- [ ] Có outbox/inbox/idempotency cho các retry và publisher-confirm losses.
- [ ] Không nhầm `x-death` với logical retry count.
- [ ] Đã kiểm thử policy precedence, queue arguments và migration thay TTL.
- [ ] Đã kiểm tra Spring RabbitAdmin có auto-redeclare ảnh hưởng queue lease không.
- [ ] Đã chọn classic/quorum queue và dead-letter safety đúng failure model.
- [ ] Đã thiết kế delayed retry theo TTL buckets hoặc native retry phù hợp.
- [ ] Có monitoring expiry events, queue deletions, DLQ depth và oldest age.
- [ ] Có broker resource alarms/queue retention alerts.
- [ ] Không chạy thay đổi TTL canary trên production queues khi chưa có kế hoạch rollback.
- [ ] Đã thực hành cả hai kết quả: message expire nhưng queue còn; queue expire và contents không DLX.

## 31. Kết luận

**Queue TTL và message TTL là hai công cụ khác nhau:**

1. **Queue TTL** (`x-expires` hoặc policy `expires`) xóa **queue khi không được sử dụng đủ lâu**. Queue không cần rỗng; khi bị xóa, messages bên trong **không được dead-letter**.
2. **Message TTL** (`x-message-ttl`, policy `message-ttl`, hoặc property `expiration`) giới hạn thời gian **message nằm chờ trong queue**. Message expired không được deliver; có thể dead-letter nếu DLX hợp lệ.
3. Nếu queue-wide và per-message TTL cùng áp dụng, RabbitMQ chọn **giá trị thấp hơn**. Queue TTL không tham gia công thức min đó.
4. Requeue không tự reset expiry gốc, và cleanup vật lý có thể chậm do head-of-line.
5. **Không dùng queue TTL để làm retry delay**; dùng message TTL/DLX hoặc cơ chế delayed retry đúng queue type/version.
6. Publisher confirms, consumer acknowledgements, persistent messages và quorum replication không tự vô hiệu TTL.
7. Với nghiệp vụ quan trọng, cần outbox/inbox, business deadline và reconciliation, thay vì hy vọng broker TTL thay toàn bộ business workflow.

Một thiết kế RabbitMQ đúng biết **đối tượng nào đang hết hạn**, dữ liệu nào sẽ bị xóa, có DLX hay không, khi nào cần retry và bằng chứng nào phải được giữ để điều tra.

### Tài liệu tham khảo chính thức

- [RabbitMQ — Time-To-Live and Expiration](https://www.rabbitmq.com/docs/ttl)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Publishers and Publishing](https://www.rabbitmq.com/docs/publishers)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring)
- [Spring AMQP — Configuring the Broker (QueueBuilder)](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html)
- [Spring AMQP — RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html)
- [Spring AMQP — Listener Container Attributes](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)
