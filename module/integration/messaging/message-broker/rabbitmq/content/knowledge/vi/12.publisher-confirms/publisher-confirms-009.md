# Mất kết nối, hết thời gian chờ và kết quả publish chưa xác định

> **Chương:** Xác nhận xuất bản  
> **Bài học:** Mất kết nối, hết thời gian chờ và kết quả publish chưa xác định  
> **Module:** INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ — xây dựng hệ thống nhắn tin bất đồng bộ với RabbitMQ, hiểu exchange, queue, binding, routing; thực hành Java/Spring AMQP, publisher confirm, consumer acknowledgement, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm.

## 1. Mục tiêu bài học

Sau bài học này, bạn có thể:

1. Giải thích vì sao `basicPublish` gửi lệnh thành công ở phía client **không** đồng nghĩa RabbitMQ đã xác nhận message.
2. Phân biệt **publisher confirm ACK**, **confirm NACK**, **`basic.return`** (message unroutable), lỗi giao thức cấp channel và trạng thái **UNKNOWN** khi connection bị ngắt/timeout.
3. Phân tích khoảng trống giữa **broker đã chấp nhận message** và **producer nhận được confirm**, kể cả tình huống confirm bị mất sau khi broker đã lưu message.
4. Hiểu phạm vi của **publish sequence number theo channel**, `multiple` trong confirm, xác nhận bất đồng bộ và các outstanding publishes chưa có kết luận.
5. Đưa ra chính sách retry không làm mất message, giữ **event ID ổn định**, chấp nhận at-least-once và thiết kế consumer idempotent.
6. Sử dụng **transactional outbox** (hoặc cơ chế lưu bền vững tương đương) để không phụ thuộc vào RAM khi publisher bị crash.
7. Thực hành Java Client và Spring AMQP, giải thích những giới hạn của automatic connection recovery, mandatory returns, confirms timeout và correlation ID.
8. Thiết kế metrics/alert cho `CONFIRMED`, `RETURNED`, `NACKED`, `UNKNOWN`, outbox pending, connection resets, queue depth và redelivery.

**Kết quả nghiệm thu:** publish một message với confirm bình thường; cố tình gửi một message unroutable để thấy confirm ACK **vẫn có thể đi kèm** `basic.return`; cuối cùng đóng kết nối ngay sau publish mà chưa chờ confirm và chứng minh **không thể kết luận message đã mất hay đã được lưu** từ phía publisher. Khi retry cùng `eventId`, consumer phải xử lý được trường hợp message xuất hiện hai lần.

> **Lưu ý phạm vi:** bài thực hành chỉ dùng tài nguyên có tiền tố `lab.confirm.009`. Không cố ý ngắt kết nối, restart broker, purge queue hay tạo traffic lỗi trên môi trường production.

## 2. Khi publisher gọi `basic.publish`, điều gì được bảo đảm?

Một producer gửi message tới exchange của RabbitMQ:

```java
channel.basicPublish(
        "lab.confirm.009.events",
        "order.created",
        properties,
        body
);
```

Hàm Java gửi các frame theo AMQP 0-9-1 trên một **channel**. Trong điều kiện bình thường, lệnh có thể trả về sau khi dữ liệu đã được client ghi/đưa vào pipeline truyền, **không cần đợi broker phản hồi cho từng publish**.

```mermaid
sequenceDiagram
    participant P as Java Publisher
    participant N as TCP / network
    participant B as RabbitMQ
    participant Q as Queue
    P->>N: basic.publish + properties + body
    Note over P: basicPublish có thể trả về
    N->>B: Frames tới broker
    B->>Q: Route / xử lý message
    B-->>N: publisher confirm ACK hoặc NACK
    N-->>P: callback / waitForConfirms...
```

Cần tách ba lớp:

| Lớp | Tín hiệu | Điều biết được | Điều không suy ra |
|---|---|---|---|
| **Client API** | `basicPublish` không ném exception | Client đã thực hiện phần gọi publish ở mức API. | Broker đã lưu message hay đã route thành công. |
| **Broker publish** | Publisher confirm ACK hoặc NACK | Broker phản hồi kết quả xử lý publish theo semantics xác nhận. | Consumer đã xử lý nghiệp vụ hoặc ACK delivery. |
| **Consumer processing** | Consumer `basic.ack` | Consumer báo delivery của queue đã xử lý. | Publisher đã nhận được confirm, hoặc consumer của queue khác đã xong. |

**Publisher confirm** không phải **consumer ACK**. Một message có thể đã được broker confirm nhưng vẫn nằm Ready trong queue chờ consumer; hoặc bị consumer nhận rồi giữ Unacked trong nhiều phút.

### 2.1 Bật publisher confirm trên từng channel

Trong RabbitMQ Java Client:

```java
channel.confirmSelect();
channel.basicPublish(exchange, routingKey, properties, body);
channel.waitForConfirmsOrDie(5_000);
```

- `confirmSelect()` kích hoạt chế độ xác nhận xuất bản **cho channel này**; thường gọi **trước lần publish đầu tiên** trên channel.
- `waitForConfirmsOrDie(timeout)` đợi các confirms đang outstanding theo API; nếu NACK hoặc timeout/đóng channel, ứng dụng phải xử lý bằng chính sách phù hợp.
- Thời gian timeout `5_000` chỉ là **ngưỡng chờ phía client**, không phải TTL của message, cũng không phải một lệnh “hủy publish” ở broker.
- Kết thúc thành công nghĩa publish được broker confirm trong phạm vi gọi, **không** chứng minh message được consumer xử lý hoặc mandatory routing không bị return.

### 2.2 Xác nhận `ACK` nói chính xác điều gì?

Khi RabbitMQ gửi publisher confirm **basic.ack** cho một publish, broker đã xử lý publish theo các bảo đảm của exchange/queue đích và loại queue. Confirm ACK không nhất thiết nói “message đã được ghi vào đúng queue kỳ vọng” nếu message **unroutable** và không có route thay thế.

Ví dụ exchange tồn tại nhưng routing key không khớp binding. Với `mandatory=true`, broker có thể gửi:

```text
basic.return(replyCode=312, replyText=NO_ROUTE)
basic.ack(deliveryTag=sequenceNo, multiple=false)
```

Vì vậy trong hệ thống coi “được nhận bởi ít nhất một queue” là thành công, điều kiện cần là **confirm ACK và không có return liên quan tới publish đó**, cùng cấu hình routing/alternate exchange đúng hợp đồng.

### 2.3 Xác nhận `NACK` nói điều gì?

Publisher confirm **basic.nack** thể hiện broker **không thể nhận trách nhiệm cho publish theo cơ chế confirm** trong tình huống tương ứng. Đây không phải consumer NACK một delivery. Nếu nhận NACK, producer cần lưu vết và có thể retry có backoff/idempotency, không nên xóa ngay sự kiện khỏi nguồn lưu bền vững.

Dù NACK/ACK là kết quả cụ thể khi đã nhận được, **mất kết nối trước khi nhận confirm** có thể để lại trạng thái UNKNOWN. Không tạo logic kiểu “không nhìn thấy ACK → chắc chắn đã NACK” vì đó là hai trạng thái khác nhau.

## 3. Trạng thái publish: `ACK`, `NACK`, `RETURN` và `UNKNOWN`

Một mô hình vận hành thực dụng:

```mermaid
flowchart TD
    A["Outbox PENDING\nchuẩn bị publish"] --> B["SENT / IN_FLIGHT\nđã gọi basic.publish"]
    B -->|"Confirm ACK + điều kiện routing đạt"| C["CONFIRMED\ncó thể đánh dấu publish hoàn tất"]
    B -->|"basic.return (mandatory)"| R["UNROUTABLE\nsửa exchange/key/binding"]
    B -->|"Publisher confirm NACK"| N["NACKED\nretry có kiểm soát"]
    B -->|"Timeout / connection lost\nchưa có confirm cuối"| U["UNKNOWN\nkhông kết luận đã mất"]
    U -->|"Retry cùng eventId"| B
    N -->|"Retry cùng eventId"| B
    R -->|"Sửa topology rồi retry"| B
```

| Trạng thái ứng dụng | Căn cứ quan sát | Hành động phù hợp |
|---|---|---|
| **PENDING** | Event đã lưu bền vững nhưng chưa có lần publish được điều phối. | Đưa vào hàng chờ xuất bản, quản lý attempts. |
| **IN_FLIGHT** | Đã gửi lệnh publish, đang đợi confirm/return. | Theo dõi channel, sequence và deadline. |
| **CONFIRMED** | Nhận confirm ACK phù hợp, các điều kiện routing bắt buộc đã đạt. | Đánh dấu hoàn tất publish trong outbox. |
| **NACKED** | Broker phát confirm NACK. | Ghi lỗi, retry/backoff theo policy. |
| **UNROUTABLE** | Nhận `basic.return` cho publish bắt buộc route. | Kiểm tra exchange/binding/key/vhost, tránh retry nóng lỗi cấu hình. |
| **UNKNOWN** | Chưa có kết luận do mất connection, channel close, timeout, tiến trình chết. | **Không** khẳng định đã mất; giữ event/outbox và retry idempotent. |
| **NEEDS_REVIEW** | Vượt retry budget, lỗi contract/quyền hoặc dữ liệu bất nhất. | Alert, đối soát/replay an toàn có kiểm soát. |

Trạng thái này là **mô hình ứng dụng**, không phải tất cả các enum có sẵn trong RabbitMQ.

### 3.1 Timeout không phủ định một publish đã gửi

```text
waitForConfirmsOrDie(5000) → timeout
```

Chỉ suy ra được: **trong ngưỡng chờ, client chưa nhận được tập phản hồi cần thiết**. Những khả năng còn tồn tại:

- Message chưa ra khỏi tiến trình hoặc chưa tới broker.
- Message đã tới broker nhưng chưa xử lý/confirm xong vì tải/đĩa/replication/flow control.
- Broker đã xử lý và **đã phát ACK**, nhưng ACK bị trễ hoặc mất trong connection bị lỗi.
- Client nhận frame phản hồi sát thời điểm timeout; thread đang đợi chưa xử lý callback.
- Channel/connection bị đóng và confirm cho một số publish còn outstanding không được quan sát.

Không thể phân biệt mọi khả năng chỉ dựa trên exception timeout.

### 3.2 Message đã có thể ở queue trước khi publisher biết

Một timeline quan trọng:

```mermaid
sequenceDiagram
    participant P as Publisher
    participant B as RabbitMQ
    participant Q as Quorum/Classic Queue
    P->>B: Publish M(eventId=evt-01)
    B->>Q: Accept/enqueue theo semantics
    Q-->>B: Hoàn tất yêu cầu xác nhận
    B-->>P: publisher ACK
    Note over B,P: Network đứt, ACK không đến client
    Note over P: Client nhận timeout/disconnect → UNKNOWN
    P->>B: Retry M(eventId=evt-01)
    B->>Q: Có thể nhận bản publish thứ hai
    Note over Q: Consumer phải idempotent theo eventId
```

Nếu producer retry M với **event ID mới**, consumer thường không nhận ra hai publish là cùng nghiệp vụ. Kể cả retry bằng event ID cũ, RabbitMQ **không tự khử trùng lặp mọi publish theo `messageId`**; idempotency phải được thiết kế ở consumer hoặc lớp nghiệp vụ/transport có bảo đảm riêng.

### 3.3 Trạng thái nào có thể xem là “đã thất bại chắc chắn”?

Một số lỗi được phân loại rõ, ví dụ:

- Exchange không tồn tại: broker có thể đóng channel với `404 NOT_FOUND`; publish tới exchange đó **không được định tuyến qua exchange thiếu**.
- `basic.return` do `NO_ROUTE` cho lần publish cụ thể với `mandatory=true`: broker không route được message theo topology áp dụng; channel thường còn mở.
- Publisher confirm NACK: broker thông báo chưa thể nhận trách nhiệm xác nhận cho publish.

Nhưng nếu connection hỏng khi nhiều publish **đang outstanding**, đừng suy từ một lỗi chung rằng **mọi message vừa gửi đều chưa được broker xử lý**. Trạng thái từng message có thể khác nhau; giữ các kết quả đã xác nhận, phân loại phần còn lại UNKNOWN.

## 4. Những failure windows khi mất kết nối hoặc channel

### 4.1 Trước publish

Nếu ứng dụng chưa gửi AMQP frames nhưng crash, nguồn lưu duy nhất là **DB outbox hoặc event store**. Không có outbox, một event tạo từ transaction nghiệp vụ có thể bị mất ngay trước lời gọi RabbitMQ.

```text
DB order COMMIT → process crash → chưa basic.publish
```

Dùng transactional outbox để ghi **order + outbound event** trong cùng transaction, sau đó worker gửi đi.

### 4.2 Đã gọi publish nhưng chưa có confirm

```text
basic.publish → TCP send → broker xử lý? → confirm chưa tới
               ↑
          network reset / client crash
```

**UNKNOWN.** Không có một lệnh AMQP thông thường để hỏi “publish sequence number 42 trên channel đã mất có chắc chắn vào queue không?”. Sequence number thuộc về channel trước đó, không phải ID toàn cục bền vững.

### 4.3 Broker đã gửi confirm nhưng client chưa nhận

Broker có thể đã confirm thành công, song TCP connection chết khi frame đang truyền. Producer không thấy ACK nên retry, có khả năng hai bản của M cùng được đưa vào queue. Đây là một nguồn duplicate **khác** với consumer redelivery vì consumer chưa ACK.

### 4.4 Client nhận confirm nhưng chưa kịp cập nhật outbox

```text
Broker confirm ACK → client callback thấy ACK → process crash
                         ↓
                  chưa UPDATE outbox DONE
```

Outbox vẫn PENDING. Sau restart, worker có thể gửi lại message. **Không thể loại bỏ hoàn toàn khoảng trống này chỉ bằng code publisher**, vì broker và DB quản lý các giao dịch độc lập. Sử dụng event ID bền vững và consumer idempotency.

### 4.5 Channel lỗi độc lập với connection

Các lỗi cấp channel (`404 NOT_FOUND` khi publish vào exchange thiếu, `406 PRECONDITION_FAILED` khi declare không tương thích, ACK consumer sai tag...) có thể đóng **channel** mà connection vẫn hoạt động. Khi đó:

- Không tiếp tục dùng lại channel đã đóng.
- Các outstanding publisher confirms trên channel lỗi phải được xử lý theo phần đã biết và UNKNOWN.
- Mở **channel mới** sau khi sửa nguyên nhân; sequence number của channel mới không phải phần tiếp nối toàn cục có thể dùng để ghép confirm cũ.
- Không coi automatic connection recovery là cách “tự sửa” exchange thiếu hoặc lỗi quyền.

### 4.6 Connection-level fault

Mất TCP, heartbeat timeout, broker restart, network partition hoặc client crash có thể ảnh hưởng **mọi channel trên connection**. Nếu dùng shared connection, publisher trên nhiều channel có thể cùng mất các confirms outstanding. Consumer delivery chưa ACK trên connection đó cũng có thể redeliver; đây là **một nguồn duplicate khác** cần phối hợp với publisher retry.

### 4.7 Tóm tắt failure matrix

| Thời điểm lỗi | Broker có thể đã giữ message? | Producer biết chắc thành công? | Hướng xử lý |
|---|---|---|---|
| Trước khi ghi event vào outbox DB | Không có event bền vững để retry. | Không. | Transactional outbox tại nguồn nghiệp vụ. |
| Event đã commit outbox, chưa gọi publish | Chưa có publish từ worker này. | Chưa. | Gửi từ outbox. |
| Sau `basicPublish`, trước confirm | **Có thể có hoặc không**. | **Không — UNKNOWN.** | Retry cùng event ID + dedupe. |
| Broker confirm ACK tới client | Có xác nhận broker cho publish. | Có, nếu routing và confirm semantics đã đạt. | Mark outbox CONFIRMED. |
| ACK client nhận nhưng DB outbox update thất bại | Có thể broker đã nhận và confirm. | Client biết ACK, DB vẫn PENDING. | Replay idempotent, không tự xóa outbox. |
| `basic.return(NO_ROUTE)` | Publish không tới queue theo điều kiện mandatory. | Có tín hiệu unroutable. | Sửa topology, cảnh báo, gửi lại sau khi khắc phục. |
| Channel close do exchange không tồn tại | Không có route qua exchange thiếu. | Đã biết lỗi protocol trên channel. | Sửa exchange/vhost, tạo channel khác. |
| Consumer crash trước consumer ACK | Publisher publish có thể đã được confirm. | Đây là lỗi tầng tiêu thụ. | Broker redelivery, consumer dedupe. |

## 5. Sequence number và outstanding confirms trên một channel

Khi bật confirm mode, publisher có thể lấy **publish sequence number kế tiếp**:

```java
channel.confirmSelect();
long seqNo = channel.getNextPublishSeqNo();
channel.basicPublish(exchange, routingKey, properties, body);
```

Sequence number:

- Tăng theo publish trên **channel** trong confirm mode.
- Dùng để nối callback publisher ACK/NACK với publish nào đang outstanding.
- **Không** phải event ID, message ID, delivery tag của consumer, hoặc số thứ tự trong DB.
- Không thể dùng như khóa idempotency xuyên channel/connection/restart vì channel mới có sequence riêng.
- Khi có nhiều publisher concurrent, không được dùng Channel không đồng bộ mà thiếu điều phối: việc lấy `seqNo` và gửi publish cần gắn với cùng thao tác có kiểm soát.

### 5.1 Confirm callback và `multiple`

Ví dụ:

```java
channel.addConfirmListener(
    (deliveryTag, multiple) -> {
        // ACK publish sequence #deliveryTag.
    },
    (deliveryTag, multiple) -> {
        // NACK publish sequence #deliveryTag.
    }
);
```

Nếu `multiple=false`, callback liên quan đến một sequence. Nếu `multiple=true`, nó áp dụng cho **các publish chưa được xác nhận có sequence <= deliveryTag** trên channel đó.

Một publisher throughput cao có thể lưu `NavigableMap<Long, PendingPublish>`:

```java
ConcurrentNavigableMap<Long, PendingPublish> outstanding =
        new ConcurrentSkipListMap<>();

channel.addConfirmListener(
    (seqNo, multiple) -> {
        if (multiple) {
            var confirmed =
                    outstanding.headMap(seqNo, true);
            // Xử lý tất cả entries trong phạm vi, rồi xóa.
        } else {
            // Xử lý outstanding.get(seqNo).
        }
    },
    (seqNo, multiple) -> {
        // Phân loại NACK trong cùng phạm vi.
    }
);
```

Code trên là **phác thảo**, chưa đầy đủ về atomicity và race. Khi cập nhật DB outbox, không chạy SQL I/O chậm trực tiếp trên callback thread nếu làm trì trệ nhận confirms; nên hand off kết quả sang worker nội bộ an toàn, nhưng **phải bảo đảm kết quả chưa commit vẫn có thể retry sau crash**.

### 5.2 Confirm không nhất thiết theo thứ tự từng message

RabbitMQ có thể gộp confirms bằng `multiple`, và khi các publish route tới queue khác loại/độ bền khác nhau, thời điểm xác nhận có thể khác thứ tự gửi. **Không** viết logic “ACK seq 50 nghĩa mọi seq 1..49 chắc chắn thành công” trừ khi flag `multiple=true` và phạm vi xử lý đúng.

### 5.3 Mất channel thì còn gì?

Giả sử outstanding:

```text
Channel A:
  seq=101 eventId=evt-A    ACK đã nhận
  seq=102 eventId=evt-B    chưa có confirm
  seq=103 eventId=evt-C    chưa có confirm
  seq=104 eventId=evt-D    NACK đã nhận
Connection lost
```

Khi reconnection:

- `evt-A` có thể được mark CONFIRMED nếu đã ghi kết quả bền vững.
- `evt-D` được ghi NACKED / retry theo policy.
- `evt-B` và `evt-C` là **UNKNOWN**, không phải tự động NACKED.
- Channel mới có sequence riêng; `evt-B` và `evt-C` khi retry dùng **cùng eventId** nhưng sequence mới.

Không dùng dữ liệu chỉ trong RAM làm nguồn sự thật duy nhất: khi process crash, bản đồ outstanding biến mất. DB outbox hoặc event store phải giữ event chưa được mark CONFIRMED.

## 6. Mandatory returns và alternate exchange

Publisher confirms trả lời “broker xác nhận xử lý publish”, còn **mandatory return** giúp nhận biết trường hợp không thể route message vào queue.

```mermaid
sequenceDiagram
    participant P as Publisher
    participant E as Topic exchange
    participant B as RabbitMQ
    P->>E: basic.publish(mandatory=true, routingKey=unmatched)
    E->>B: Không có binding phù hợp
    B-->>P: basic.return(NO_ROUTE)
    B-->>P: publisher confirm ACK có thể theo sau
    Note over P,B: Channel vẫn mở nếu chỉ bị unroutable
```

Cần phân biệt:

| Tình huống | `basic.return` | Publisher confirm | Channel |
|---|---|---|---|
| Exchange có queue phù hợp | Thường không. | ACK/NACK theo broker. | Thường mở. |
| Exchange tồn tại nhưng không có route, `mandatory=true` | `NO_ROUTE` nếu không có alternate route. | Có thể ACK dù đã return. | Thường mở. |
| Exchange tồn tại, `mandatory=false` và không route | Không có return yêu cầu. | Có thể ACK. | Thường mở. |
| Exchange không tồn tại | Không phải một return thông thường. | Channel bị đóng vì protocol exception. | **Đóng** với `404 NOT_FOUND`. |
| Có alternate exchange (AE) route được | Return phụ thuộc kết quả routing qua AE. | Theo broker. | Thường mở. |

Để **không mất message silently vì sai binding**, cân nhắc bật `mandatory` và return handling cùng confirm; hoặc thiết kế AE có queue giám sát. **Không** chỉ nhìn publisher confirm ACK rồi kết luận “Billing đã nhận”.

Trong producer nhiều message song song, cần **correlate return tới message cụ thể** (ví dụ `messageId`/`CorrelationData`) và ghép confirm đúng publish sequence. Không dùng một cờ global `wasReturned` cho nhiều publish đồng thời; nó có thể đánh nhầm kết quả.

## 7. Tại sao retry là cần thiết nhưng có thể sinh duplicate?

Sau timeout/lost connection, publisher có hai lựa chọn sai phổ biến:

- **Không retry** vì nghĩ message đã tới: nếu thực tế message chưa vào broker, nghiệp vụ bị mất.
- **Retry với eventId mới** vì nghĩ message chưa tới: nếu thực tế message đã vào broker, downstream xử lý **hai sự kiện khác nhau** dù chúng là cùng công việc.

Đường an toàn là **at-least-once publish + idempotent consumer**:

```text
DB transaction lưu eventId=evt-2026-0001
    ↓
Outbox publisher gửi M(eventId=evt-2026-0001)
    ↓
Timeout → giữ trạng thái UNKNOWN/PENDING
    ↓
Retry M(eventId=evt-2026-0001) qua channel mới
    ↓
RabbitMQ có thể có 1 hoặc 2 bản publish
    ↓
Consumer transaction dedupe bằng eventId
    ↓
Một tác dụng phụ nghiệp vụ
```

### 7.1 `messageId` và `eventId` có vai trò gì?

Khai báo ID ổn định trong payload và AMQP properties:

```json
{
  "eventId": "evt-2026-0001",
  "eventType": "commerce.order.created",
  "schemaVersion": 1,
  "orderId": "order-1001"
}
```

```java
AMQP.BasicProperties props =
        new AMQP.BasicProperties.Builder()
                .messageId(eventId)
                .contentType("application/json")
                .deliveryMode(2)
                .build();
```

`messageId` là metadata, **không phải cơ chế RabbitMQ tự dedupe generic queues**. Consumer nên có unique constraint/inbox theo `eventId`, trong cùng transaction với business side effect.

### 7.2 Consumer idempotency sau redelivery hoặc duplicate publish

Ví dụ schema:

```sql
CREATE TABLE processed_events (
  consumer_name VARCHAR(100) NOT NULL,
  event_id VARCHAR(120) NOT NULL,
  processed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (consumer_name, event_id)
);
```

Consumer xử lý:

```text
BEGIN
  INSERT processed_events(consumer_name, event_id)
  Nếu unique conflict:
      xác nhận payload/contract tương ứng, không làm lại nghiệp vụ
  Nếu mới:
      áp dụng thay đổi nghiệp vụ trong cùng transaction
COMMIT
basicAck(deliveryTag, false) trên channel nhận
```

Phạm vi `consumer_name` quan trọng: nếu Billing và Audit đều cần xử lý cùng event, **không** được dùng một khóa dedupe chung khiến Billing làm xong thì Audit bỏ qua. Nếu một event ID bị tái sử dụng với payload mâu thuẫn, phải phát hiện contract collision thay vì im lặng ACK và bỏ mất dữ liệu.

### 7.3 Không hứa “exactly-once” chỉ nhờ confirms

RabbitMQ publisher confirms giúp tăng độ tin cậy của **giai đoạn broker nhận publish**; consumer ACK giúp tăng độ tin cậy của **giai đoạn xử lý delivery**. Vì có khoảng trống giữa các hệ thống độc lập, **không có exactly-once end-to-end side effect tự động**.

Mục tiêu khả thi là:

1. Producer không đánh dấu event hoàn tất khi trạng thái còn UNKNOWN.
2. Retry dùng **cùng ID**.
3. Consumer commit idempotent.
4. Outbox/inbox giữ trạng thái bền vững.
5. Có quan sát lỗi và đối soát theo business key.

## 8. Thiết kế transactional outbox cho publisher khi confirm chưa xác định

Khi publish là kết quả của một transaction nghiệp vụ, ví dụ tạo đơn hàng, một thiết kế đáng tin cậy là lưu **sự kiện cần phát vào outbox trong cùng DB transaction** với cập nhật nghiệp vụ.

```mermaid
flowchart LR
    A["HTTP API: tạo order"] --> T["DB transaction"]
    T --> O[("orders + publisher_outbox\ncùng COMMIT")]
    O --> W["Outbox publisher worker"]
    W -->|"basic.publish + confirm mode"| R{"RabbitMQ"}
    R -->|"Confirm ACK"| W
    W -->|"Mark CONFIRMED"| O
    W -->|"Timeout / disconnect"| U["Giữ PENDING/UNKNOWN"]
    U -->|"Backoff + retry cùng eventId"| W
    R --> Q[("orders.events.q")]
    Q --> C["Consumer idempotent"]
```

### 8.1 Schema tối thiểu

```sql
CREATE TABLE publisher_outbox (
    event_id VARCHAR(120) PRIMARY KEY,
    event_type VARCHAR(120) NOT NULL,
    routing_key VARCHAR(120) NOT NULL,
    payload CLOB NOT NULL,
    state VARCHAR(24) NOT NULL,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_error VARCHAR(500)
);
```

Giải thích:

| Trường | Vai trò |
|---|---|
| `event_id` | Khóa bền vững dùng xuyên retries/reconnection. |
| `event_type`, `routing_key`, `payload` | **Giữ nguyên một sự kiện nghiệp vụ** khi publish lại. Không tạo body mới từ trạng thái có thể đã thay đổi. |
| `state` | `PENDING`, `UNKNOWN`, `CONFIRMED`, `UNROUTABLE`, `NEEDS_REVIEW`... do ứng dụng quản lý. |
| `attempt_count` | Số lần thử, giúp giới hạn retry và alert. |
| `next_attempt_at` | Lịch backoff để không tạo retry storm khi broker lỗi. |
| `last_error` | Mã lỗi/nguồn lỗi đã sanitize, dùng để phân loại. |

**Không ghi trạng thái CONFIRMED chỉ vì `basicPublish` đã trả về.** Ghi trạng thái sau khi xác nhận điều kiện thành công ở giai đoạn broker publish. Nếu ứng dụng cần xác nhận **queue được định tuyến**, theo dõi mandatory returns/alternate exchange và contract routing.

### 8.2 Đảm bảo outbox và thay đổi nghiệp vụ được commit cùng nhau

```sql
BEGIN;

INSERT INTO orders(order_id, status)
VALUES ('order-1001', 'CREATED');

INSERT INTO publisher_outbox (
    event_id, event_type, routing_key, payload, state
) VALUES (
    'evt-order-1001-created',
    'commerce.order.created',
    'commerce.order.created',
    '{"eventId":"evt-order-1001-created","orderId":"order-1001"}',
    'PENDING'
);

COMMIT;
```

Đoạn SQL là minh họa (giả định bảng `orders` đã tồn tại), không phải DDL đầy đủ cho mọi DB. Điều cốt lõi là **một transaction** commit cả thay đổi order lẫn event. Nếu chỉ commit order rồi mới đưa event vào memory queue, process crash giữa hai thao tác làm mất event.

### 8.3 Mark CONFIRMED cũng là một failure window

Đừng hiểu outbox “xóa sạch mọi duplicate”. Nếu broker confirm thành công nhưng producer chết trước khi DB ghi `CONFIRMED`, outbox vẫn còn `PENDING`. Worker restart sẽ retry và có thể tạo bản publish thứ hai. **Outbox giúp không mất event, đổi lại cần consumer idempotency.**

### 8.4 Nhiều worker đọc outbox

Lab bên dưới dùng một worker duy nhất cho dễ quan sát. Hệ thống nhiều instance cần:

- Transactionally claim row qua `SELECT ... FOR UPDATE SKIP LOCKED` (nếu DB hỗ trợ) hoặc cơ chế lease/optimistic locking phù hợp.
- Có `lease_until`, `owner` và cơ chế lấy lại công việc khi worker chết.
- Không đánh dấu `CONFIRMED` từ callback của channel khác/attempt khác một cách mù quáng; dùng attempt ID/lease token.
- Thời hạn lease phải phù hợp timeout publish; dù có lease, duplicate vẫn có thể xảy ra khi lease hết hạn → consumer idempotency tiếp tục bắt buộc.
- Giới hạn batches/concurrency/outstanding confirms, backpressure và số connection/channel.
- Có retention/archival, audit và thao tác replay an toàn theo event ID.

### 8.5 Trạng thái UNKNOWN có phải lỗi vĩnh viễn không?

**Không.** UNKNOWN là tình trạng **thiếu bằng chứng xác nhận kết quả của lần publish**, không đủ thông tin để kết luận đã thành công hay thất bại. Chính sách thường dùng:

1. Đặt thời điểm retry bằng exponential backoff + jitter.
2. Giữ `eventId`/payload nguyên bản.
3. Sửa lỗi cấu hình nếu đã có tín hiệu như exchange missing, wrong vhost, permissions.
4. Tạo channel/connection mới theo lifecycle an toàn.
5. Gửi lại có publisher confirms và mandatory returns.
6. Chỉ mark CONFIRMED khi có bằng chứng đủ mạnh; sau nhiều lần thất bại chuyển `NEEDS_REVIEW`/alert, **không xóa payload**.

## 9. Lab Java 17: xác nhận bình thường, không route được và UNKNOWN

Lab xây một **producer có H2 outbox file** và một consumer demo dùng DB để dedupe. Bạn sẽ tự nhìn thấy việc publish thành công, response return, cũng như trường hợp tự cắt connection ngay sau publish mà **không đợi confirm**.

**Mục đích học tập:** phân biệt trạng thái mà **publisher biết** với số message **broker thực sự có**. Một thử nghiệm disconnect có thể khiến message đã được enqueue hoặc chưa; đây chính là tính **không xác định** cần quan sát.

### 9.1 Topology

```text
Vhost lab (/ hoặc vhost do bạn cấp)
Topic exchange: lab.confirm.009.events
Binding: order.created
Queue: lab.confirm.009.orders.q (durable)
Publisher outbox H2 file: ./lab-confirm-publisher
Consumer inbox H2 file: ./lab-confirm-consumer
```

```mermaid
flowchart TB
    O[("H2 publisher_outbox")] --> P["Java publisher"]
    P -->|"order.created"| E{"lab.confirm.009.events\nTopic exchange"}
    E -->|"order.created"| Q[("lab.confirm.009.orders.q")]
    Q --> C["Manual ACK consumer"]
    C --> I[("H2 processed_events\n+ business_jobs")]
```

Queue không có TTL/length limit trong lab; không chạy consumer khác. Nếu topology cùng tên đã tồn tại nhưng khác arguments/type, tránh xóa resource đang được sử dụng; đổi tiền tố lab trong code.

### 9.2 Project Maven

```text
rabbitmq-publish-unknown-lab/
├── pom.xml
└── src/main/java/demo/PublishUnknownLab.java
```

`pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>demo</groupId>
    <artifactId>rabbitmq-publish-unknown-lab</artifactId>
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
        <dependency>
            <groupId>com.fasterxml.jackson.core</groupId>
            <artifactId>jackson-databind</artifactId>
            <version>2.18.3</version>
        </dependency>
        <dependency>
            <groupId>com.h2database</groupId>
            <artifactId>h2</artifactId>
            <version>2.3.232</version>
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

Dependency versions dùng để minh họa cho bài; dự án thật nên dùng BOM/version đã được quản lý, kiểm tra security/compatibility với broker.

### 9.3 Mã Java — khai báo class, H2 và topology

Lưu mọi block mã Java **từ 9.3 đến 9.6** liên tiếp trong **một file `PublishUnknownLab.java`**. Block đầu mở class, các block tiếp nối nằm bên trong class, block cuối đóng class.

```java
package demo;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicBoolean;

public final class PublishUnknownLab {

    private static final String EXCHANGE =
            "lab.confirm.009.events";
    private static final String QUEUE =
            "lab.confirm.009.orders.q";
    private static final String ROUTING_KEY = "order.created";

    private static final String PUBLISHER_DB =
            "jdbc:h2:file:./lab-confirm-publisher";
    private static final String CONSUMER_DB =
            "jdbc:h2:file:./lab-confirm-consumer";

    private static final ObjectMapper JSON = new ObjectMapper();

    private record Outbound(
            String eventId, String routingKey, String body) {}

    private static String env(String key, String fallback) {
        String value = System.getenv(key);
        return value == null || value.isBlank() ? fallback : value;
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

        // Lab tập trung vào việc ứng dụng tự giải quyết UNKNOWN
        // và tạo connection/channel mới sau lỗi.
        cf.setAutomaticRecoveryEnabled(false);
        return cf;
    }

    private static java.sql.Connection publisherDb()
            throws SQLException {
        return DriverManager.getConnection(PUBLISHER_DB, "sa", "");
    }

    private static java.sql.Connection consumerDb()
            throws SQLException {
        return DriverManager.getConnection(CONSUMER_DB, "sa", "");
    }

    private static void setupDatabase() throws SQLException {
        try (java.sql.Connection db = publisherDb();
             Statement s = db.createStatement()) {
            s.execute("""
                    CREATE TABLE IF NOT EXISTS publisher_outbox (
                      event_id VARCHAR(120) PRIMARY KEY,
                      routing_key VARCHAR(120) NOT NULL,
                      payload CLOB NOT NULL,
                      status VARCHAR(20) NOT NULL,
                      attempt_count INTEGER NOT NULL DEFAULT 0,
                      last_error VARCHAR(500)
                    )
                    """);
        }

        try (java.sql.Connection db = consumerDb();
             Statement s = db.createStatement()) {
            s.execute("""
                    CREATE TABLE IF NOT EXISTS processed_events (
                      event_id VARCHAR(120) PRIMARY KEY,
                      order_id VARCHAR(120) NOT NULL
                    )
                    """);
            s.execute("""
                    CREATE TABLE IF NOT EXISTS business_jobs (
                      event_id VARCHAR(120) PRIMARY KEY,
                      order_id VARCHAR(120) NOT NULL
                    )
                    """);
        }
    }

    private static void setupBroker() throws Exception {
        try (Connection connection = factory().newConnection();
             Channel channel = connection.createChannel()) {
            channel.exchangeDeclare(
                    EXCHANGE, BuiltinExchangeType.TOPIC, true);
            channel.queueDeclare(
                    QUEUE, true, false, false, null);
            channel.queueBind(QUEUE, EXCHANGE, ROUTING_KEY);
        }
    }

    private static String eventBody(String eventId) throws Exception {
        return JSON.writeValueAsString(Map.of(
                "eventId", eventId,
                "eventType", "commerce.order.created",
                "schemaVersion", 1,
                "orderId", "order-demo-1001"
        ));
    }

    private static void enqueue(String eventId) throws Exception {
        if (!eventId.matches("[A-Za-z0-9._-]{1,100}")) {
            throw new IllegalArgumentException("Invalid eventId");
        }

        String body = eventBody(eventId);
        try (java.sql.Connection db = publisherDb();
             PreparedStatement ps = db.prepareStatement("""
                     INSERT INTO publisher_outbox(
                       event_id, routing_key, payload, status
                     ) VALUES (?, ?, ?, 'PENDING')
                     """)) {
            ps.setString(1, eventId);
            ps.setString(2, ROUTING_KEY);
            ps.setString(3, body);
            ps.executeUpdate();
            System.out.println("ENQUEUED " + eventId);

        } catch (SQLException uniqueError) {
            // Demo không tự ghi đè một event cùng ID.
            // Đảm bảo retry dùng payload đã lưu, không tạo event mới.
            if ("23505".equals(uniqueError.getSQLState())) {
                System.out.println(
                        "Event ID already in outbox: " + eventId);
            } else {
                throw uniqueError;
            }
        }
    }

    private static Outbound loadPending() throws SQLException {
        try (java.sql.Connection db = publisherDb();
             PreparedStatement ps = db.prepareStatement("""
                     SELECT event_id, routing_key, payload
                     FROM publisher_outbox
                     WHERE status IN ('PENDING', 'UNKNOWN')
                     ORDER BY event_id LIMIT 1
                     """);
             ResultSet rs = ps.executeQuery()) {

            if (!rs.next()) return null;
            return new Outbound(
                    rs.getString(1),
                    rs.getString(2),
                    rs.getString(3)
            );
        }
    }

    private static Outbound loadById(String eventId)
            throws SQLException {
        try (java.sql.Connection db = publisherDb();
             PreparedStatement ps = db.prepareStatement("""
                     SELECT event_id, routing_key, payload
                     FROM publisher_outbox WHERE event_id=?
                     """)) {
            ps.setString(1, eventId);

            try (ResultSet rs = ps.executeQuery()) {
                return rs.next()
                        ? new Outbound(rs.getString(1),
                                rs.getString(2), rs.getString(3))
                        : null;
            }
        }
    }

    private static void updateStatus(
            String eventId, String status, String error)
            throws SQLException {

        try (java.sql.Connection db = publisherDb();
             PreparedStatement ps = db.prepareStatement("""
                     UPDATE publisher_outbox
                     SET status=?, attempt_count=attempt_count+1,
                         last_error=?
                     WHERE event_id=?
                     """)) {
            ps.setString(1, status);
            ps.setString(2, error);
            ps.setString(3, eventId);
            ps.executeUpdate();
        }
    }

    private static AMQP.BasicProperties props(String eventId) {
        return new AMQP.BasicProperties.Builder()
                .deliveryMode(2)
                .contentType("application/json")
                .contentEncoding("UTF-8")
                .messageId(eventId)
                .type("commerce.order.created")
                .build();
    }
```

### 9.4 Mã Java tiếp theo — gửi với confirms và mô phỏng disconnect

Các phương thức dưới đây thuộc **cùng class `PublishUnknownLab`**:

```java
    private static void sendOne(boolean cutConnection,
                                long confirmTimeoutMillis)
            throws Exception {

        Outbound event = loadPending();
        if (event == null) {
            System.out.println("No PENDING/UNKNOWN outbox rows");
            return;
        }

        System.out.println("Attempting eventId=" + event.eventId());

        try (Connection connection = factory().newConnection();
             Channel channel = connection.createChannel()) {

            channel.addShutdownListener(signal ->
                    System.err.println(
                            "[CHANNEL SHUTDOWN] " + signal));

            AtomicBoolean returned = new AtomicBoolean(false);

            channel.addReturnListener(reply -> {
                // One publish per channel in this demo;
                // production must correlate each return to messageId.
                returned.set(true);
                System.err.println("[BASIC.RETURN] "
                        + reply.getReplyCode() + " "
                        + reply.getReplyText()
                        + ", messageId="
                        + reply.getProperties().getMessageId());
            });

            channel.confirmSelect();

            long seqNo = channel.getNextPublishSeqNo();
            System.out.println(
                    "Channel publish sequence=" + seqNo);

            channel.basicPublish(
                    EXCHANGE,
                    event.routingKey(),
                    true,  // mandatory
                    props(event.eventId()),
                    event.body().getBytes(StandardCharsets.UTF_8)
            );

            if (cutConnection) {
                // KHÔNG chờ confirm: tình huống status UNKNOWN.
                // abort() tạo mất kết nối từ phía client.
                // Broker CÓ THỂ đã nhận hoặc CHƯA nhận message.
                connection.abort();

                updateStatus(
                        event.eventId(), "UNKNOWN",
                        "No publisher confirm observed; aborted");
                System.out.println(
                        "Connection aborted before waiting; UNKNOWN");
                return;
            }

            try {
                // waitForConfirms trả boolean: false nghĩa là đã có
                // publisher NACK; timeout lại là kết quả UNKNOWN.
                boolean allAcked =
                        channel.waitForConfirms(confirmTimeoutMillis);

                if (!allAcked) {
                    updateStatus(
                            event.eventId(), "NACKED",
                            "Publisher confirm NACK observed");
                    System.out.println(
                            "NACKED by broker; schedule retry");
                } else if (returned.get()) {
                    updateStatus(
                            event.eventId(), "UNROUTABLE",
                            "BASIC.RETURN observed");
                    System.out.println(
                            "UNROUTABLE (do not mark CONFIRMED)");
                } else {
                    updateStatus(
                            event.eventId(), "CONFIRMED", null);
                    System.out.println(
                            "CONFIRMED by broker, no return observed");
                }

            } catch (TimeoutException e) {
                updateStatus(
                        event.eventId(), "UNKNOWN",
                        "Confirm timeout");
                System.out.println(
                        "UNKNOWN: timeout does not prove message lost");

            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                updateStatus(
                        event.eventId(), "UNKNOWN",
                        "Interrupted while waiting for publisher confirm");
                throw e;

            } catch (RuntimeException e) {
                // Chẳng hạn channel/connection đã bị đóng.
                // Không tự coi đó là NACK khi chưa thấy confirm.
                updateStatus(
                        event.eventId(), "UNKNOWN",
                        "Confirm unavailable: "
                        + e.getClass().getSimpleName());
                System.out.println(
                        "UNKNOWN: connection/channel error");
            }
        } catch (Exception e) {
            // Nếu trạng thái chưa được ghi do exception xảy ra
            // TRƯỚC lúc wait, row vẫn PENDING và được retry.
            System.err.println(
                    "Send attempt not conclusively confirmed: " + e);
            throw e;
        }
    }

    // Thí nghiệm có chủ đích: gửi lại một event đã lưu.
    // Chỉ gọi trên LAB; sản xuất không replay bản đã CONFIRMED
    // trừ khi có kế hoạch đối soát chính thức.
    private static void replay(String eventId) throws Exception {
        Outbound event = loadById(eventId);
        if (event == null) {
            throw new IllegalArgumentException(
                    "Unknown event ID: " + eventId);
        }

        try (Connection connection = factory().newConnection();
             Channel channel = connection.createChannel()) {
            channel.confirmSelect();
            channel.basicPublish(
                    EXCHANGE, event.routingKey(), true,
                    props(event.eventId()),
                    event.body().getBytes(StandardCharsets.UTF_8));
            channel.waitForConfirmsOrDie(5_000);
            System.out.println("REPLAYED same eventId=" + eventId);
        }
    }

    // Đối chứng: exchange có thật nhưng key không khớp binding.
    private static void unroutable() throws Exception {
        try (Connection connection = factory().newConnection();
             Channel channel = connection.createChannel()) {

            CountDownLatch returned = new CountDownLatch(1);
            channel.addReturnListener(reply -> {
                System.out.println(
                        "BASIC.RETURN code=" + reply.getReplyCode()
                        + ", text=" + reply.getReplyText());
                returned.countDown();
            });

            channel.confirmSelect();
            String eventId = UUID.randomUUID().toString();

            channel.basicPublish(
                    EXCHANGE,
                    "does.not.match",
                    true, // mandatory
                    props(eventId),
                    eventBody(eventId)
                            .getBytes(StandardCharsets.UTF_8));

            channel.waitForConfirmsOrDie(5_000);
            boolean sawReturn =
                    returned.await(2, TimeUnit.SECONDS);

            System.out.println(
                    "Publisher confirm returned without exception");
            System.out.println("basic.return observed? " + sawReturn);
            System.out.println("Channel open? " + channel.isOpen());
        }
    }
```

**Giới hạn mô phỏng:** `sendOne(true, ...)` gọi `connection.abort()` sau lệnh publish. Điều đó **không** cho bạn biết broker đã có message hay chưa; kết quả thực tế phụ thuộc network/buffer/scheduling. Khi chạy lại, có thể chỉ nhận một bản hoặc hai bản; mục tiêu là hiểu **UNKNOWN**, không phải ép ra đúng hai bản.

**Giới hạn return correlation trong lab:** `sendOne` chỉ gửi **một** message trên mỗi channel rồi chờ confirm, nên `AtomicBoolean` có ích để minh họa. Ứng dụng production có nhiều in-flight publishes cần ghép `basic.return` theo message ID/correlation ID và confirm theo sequence number; callback có thể chạy bất đồng bộ, vì vậy không dùng một cờ boolean global làm quyết định bền vững cho nhiều messages. Nếu thứ tự callback/DB update tạo race, hãy dùng cơ chế phối hợp sự kiện/confirm rõ ràng, không coi ví dụ lab là cơ chế publishing throughput cao.

### 9.5 Mã Java tiếp theo — consumer idempotent

Với `basic.get(queue, false)`, consumer đọc một delivery, ghi dấu `eventId` và tác dụng phụ nghiệp vụ trong **cùng H2 transaction**, sau đó ACK. Trạng thái dedupe nằm ở `lab-confirm-consumer`, tồn tại sau khi process kết thúc.

```java
    private static String committedOrder(String eventId)
            throws SQLException {
        try (java.sql.Connection db = consumerDb();
             PreparedStatement ps = db.prepareStatement(
                     "SELECT order_id FROM processed_events"
                     + " WHERE event_id=?")) {
            ps.setString(1, eventId);
            try (ResultSet rs = ps.executeQuery()) {
                return rs.next() ? rs.getString(1) : null;
            }
        }
    }

    // true: tạo nghiệp vụ mới, false: duplicate cùng eventId/orderId.
    private static boolean commitOnce(
            String eventId, String orderId) throws SQLException {

        try (java.sql.Connection db = consumerDb()) {
            db.setAutoCommit(false);

            try {
                try (PreparedStatement inbox =
                        db.prepareStatement("""
                                INSERT INTO processed_events
                                  (event_id, order_id) VALUES (?, ?)
                                """)) {
                    inbox.setString(1, eventId);
                    inbox.setString(2, orderId);
                    inbox.executeUpdate();
                }

                try (PreparedStatement job =
                        db.prepareStatement("""
                                INSERT INTO business_jobs
                                  (event_id, order_id) VALUES (?, ?)
                                """)) {
                    job.setString(1, eventId);
                    job.setString(2, orderId);
                    job.executeUpdate();
                }

                db.commit();
                return true;

            } catch (SQLException e) {
                db.rollback();

                if ("23505".equals(e.getSQLState())) {
                    String previous = committedOrder(eventId);
                    if (orderId.equals(previous)) {
                        return false;
                    }
                    if (previous != null) {
                        throw new IllegalArgumentException(
                                "Same eventId with a different orderId");
                    }
                }
                throw e;
            }
        }
    }

    private static void consumeOnce() throws Exception {
        try (Connection connection = factory().newConnection();
             Channel channel = connection.createChannel()) {

            GetResponse response = channel.basicGet(QUEUE, false);
            if (response == null) {
                System.out.println("No Ready message");
                return;
            }

            long tag = response.getEnvelope().getDeliveryTag();
            String body = new String(
                    response.getBody(), StandardCharsets.UTF_8);

            try {
                JsonNode json = JSON.readTree(body);
                if (json == null || !json.isObject()
                        || !"commerce.order.created".equals(
                                json.path("eventType").asText())
                        || json.path("schemaVersion").asInt(-1) != 1) {
                    throw new IllegalArgumentException("Invalid event");
                }

                String eventId = json.path("eventId").asText();
                String orderId = json.path("orderId").asText();
                if (eventId.isBlank() || orderId.isBlank()) {
                    throw new IllegalArgumentException("Missing IDs");
                }

                boolean newJob = commitOnce(eventId, orderId);
                System.out.println(
                        "eventId=" + eventId
                        + ", new business job=" + newJob
                        + ", redelivered="
                        + response.getEnvelope().isRedeliver());

                // Manual ACK SAU khi đã commit nghiệp vụ/dedupe.
                channel.basicAck(tag, false);

            } catch (IOException | IllegalArgumentException invalid) {
                // Demo nhận diện dữ liệu lỗi, không tạo hot loop.
                System.err.println("Invalid payload: "
                        + invalid.getMessage());
                channel.basicReject(tag, false);
                // Lab queue không có DLX; reject không requeue
                // đồng nghĩa có thể loại message này. Không dùng
                // cách này cho dữ liệu production chưa được quarantine.
            }
            // SQLException không bị catch ở đây:
            // channel đóng và broker requeue delivery chưa ACK.
        }
    }
```

**Ghi nhớ:** `redelivered=false` không chứng minh đây là lần đầu nghiệp vụ được xử lý. Một publisher có thể **publish hai message độc lập** có cùng `eventId` sau UNKNOWN, và cả hai lần giao đều có thể không mang cờ redelivered. Inbox unique constraint mới là cơ chế chống tác dụng phụ trùng.

### 9.6 Mã Java cuối — inspect và command-line

```java
    private static void inspect() throws Exception {
        try (java.sql.Connection db = publisherDb();
             Statement s = db.createStatement();
             ResultSet rs = s.executeQuery("""
                     SELECT event_id, status, attempt_count,
                            last_error
                     FROM publisher_outbox ORDER BY event_id
                     """)) {
            while (rs.next()) {
                System.out.printf(
                        "OUTBOX %s status=%s attempts=%d error=%s%n",
                        rs.getString(1),
                        rs.getString(2),
                        rs.getInt(3),
                        rs.getString(4));
            }
        }

        try (java.sql.Connection db = consumerDb();
             Statement s = db.createStatement();
             ResultSet rs = s.executeQuery(
                     "SELECT COUNT(*) FROM business_jobs")) {
            rs.next();
            System.out.println(
                    "Committed business jobs=" + rs.getInt(1));
        }

        try (Connection conn = factory().newConnection();
             Channel channel = conn.createChannel()) {
            AMQP.Queue.DeclareOk info =
                    channel.queueDeclarePassive(QUEUE);
            System.out.println(
                    "RabbitMQ Ready=" + info.getMessageCount()
                    + " Consumers=" + info.getConsumerCount());
            System.out.println(
                    "For Unacked/Total use Management UI/API/CLI");
        }
    }

    private static void usage() {
        System.out.println(
                "Usage: PublishUnknownLab "
                + "setup | enqueue <eventId> | send | send-short "
                + "| send-cut | unroutable | replay <eventId> "
                + "| consume | inspect");
    }

    public static void main(String[] args) throws Exception {
        if (args.length < 1 || args.length > 2) {
            usage();
            return;
        }

        String mode = args[0];
        setupDatabase();

        if ((mode.equals("enqueue") || mode.equals("replay"))
                && args.length == 2) {
            if (mode.equals("enqueue")) {
                enqueue(args[1]);
            } else {
                replay(args[1]);
            }
            return;
        }

        if (args.length != 1) {
            usage();
            return;
        }

        switch (mode) {
            case "setup" -> {
                setupBroker();
                System.out.println("Lab topology and DB ready");
            }
            case "send" -> sendOne(false, 5_000);
            case "send-short" -> sendOne(false, 1);
            case "send-cut" -> sendOne(true, 5_000);
            case "unroutable" -> unroutable();
            case "consume" -> consumeOnce();
            case "inspect" -> inspect();
            default -> usage();
        }
    }
} // End of PublishUnknownLab.
```

**Giới hạn lab:** `loadPending` chọn một row theo `eventId`, không dùng atomic claim/lease; chỉ chạy **một publisher instance** khi thực hành. `updateStatus` đếm attempts khi ghi trạng thái, không phản ánh chuẩn xác toàn bộ số lần thử nếu process chết trước khi UPDATE; monitoring production phải tách attempt creation và finalization, có timestamps/lease. Không xem mã lab là publisher concurrency-ready.

### 9.7 Vì sao consumer demo không mất nghiệp vụ khi publish lặp?

Giả sử producer đã gửi `evt-replay-001` và được confirm; sau đó operator chạy `replay evt-replay-001` để tạo bản sao cố ý:

```text
RabbitMQ queue:
  Message A: eventId=evt-replay-001
  Message B: eventId=evt-replay-001

Consumer:
  A → INSERT processed_events + business_jobs, COMMIT, ACK
  B → unique key conflict, xác minh orderId, không tạo job thứ hai, ACK
```

Tổng số message nhận là 2, nhưng số job tăng **1**. Cách làm này mô phỏng hệ quả có thể xuất hiện khi producer retry sau UNKNOWN; `replay` chỉ phục vụ test, không phải hướng dẫn resend mọi message đã CONFIRMED trong production.

## 10. Chạy lab và đối chiếu các kết quả publish

### 10.1 Chuẩn bị môi trường

Điều kiện:

- RabbitMQ AMQP listener tại `127.0.0.1:5672` hoặc host test được cấp quyền.
- Java 17+, Maven 3.9+ và RabbitMQ Management Plugin nếu muốn xem dashboard.
- Vhost test (mặc định `/`), tài khoản được cấp `configure` exchange/queue, `write` publish và `read` consumer.
- Không dùng queue có dữ liệu production hoặc tài nguyên do team khác sở hữu.
- Chỉ có một publisher/consumer lab dùng queue tại thời điểm quan sát.

Biến môi trường, ví dụ trên Bash:

```bash
export RABBITMQ_HOST=127.0.0.1
export RABBITMQ_PORT=5672
export RABBITMQ_VHOST=/
export RABBITMQ_USER=lab-admin
read -r -s -p "RabbitMQ password: " RABBITMQ_PASS
echo
export RABBITMQ_PASS
```

PowerShell:

```powershell
$env:RABBITMQ_HOST = "127.0.0.1"
$env:RABBITMQ_PORT = "5672"
$env:RABBITMQ_VHOST = "/"
$env:RABBITMQ_USER = "lab-admin"
$env:RABBITMQ_PASS = Read-Host "RabbitMQ password"
```

Tài khoản RabbitMQ `guest` mặc định thường chỉ được phép kết nối qua loopback. Trên môi trường thật hãy dùng secret manager và TLS, không commit password vào source code hoặc lịch sử shell.

### 10.2 Kịch bản A — publish được confirm bình thường

Từ thư mục chứa `pom.xml`:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.PublishUnknownLab \
  -Dexec.args=setup

mvn -q compile exec:java \
  -Dexec.mainClass=demo.PublishUnknownLab \
  -Dexec.args="enqueue evt-confirm-001"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.PublishUnknownLab \
  -Dexec.args=send

mvn -q compile exec:java \
  -Dexec.mainClass=demo.PublishUnknownLab \
  -Dexec.args=inspect
```

Dự kiến:

```text
ENQUEUED evt-confirm-001
Attempting eventId=evt-confirm-001
Channel publish sequence=1
CONFIRMED by broker, no return observed

OUTBOX evt-confirm-001 status=CONFIRMED attempts=1 error=null
RabbitMQ Ready=1 Consumers=0
Committed business jobs=0
```

Kết quả `Ready=1` chỉ đúng nếu queue test ban đầu trống, chỉ publish một message và chưa có consumer. Nếu chạy nhiều lần, so sánh message ID và số tăng thêm, **không purge queue đang phục vụ ứng dụng khác để ép số liệu**.

Sau đó tiêu thụ:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.PublishUnknownLab \
  -Dexec.args=consume
```

Consumer commit một `business_job` với event ID, rồi ACK. Queue về Ready=0 nếu không còn message khác.

**Điều cần nhận ra:** producer nhận publisher confirm **trước hoặc độc lập** với việc consumer xử lý. `CONFIRMED` của outbox **không** nghĩa `business_jobs` đã tăng.

### 10.3 Kịch bản B — exchange tồn tại nhưng không có binding

Chạy:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.PublishUnknownLab \
  -Dexec.args=unroutable
```

Kỳ vọng:

```text
BASIC.RETURN code=312, text=NO_ROUTE
Publisher confirm returned without exception
basic.return observed? true
Channel open? true
```

Lỗi không route khác với timeout. Publisher có thể nhận ACK dù message đã bị return; một logic chỉ xét confirms có nguy cơ đánh dấu thành công **sai**. Trong lab, `unroutable` dùng key `does.not.match` không khớp binding `order.created`; không có alternate exchange.

### 10.4 Kịch bản C — kết quả UNKNOWN khi không đợi confirm

Đầu tiên thêm một event chưa gửi:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.PublishUnknownLab \
  -Dexec.args="enqueue evt-unknown-001"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.PublishUnknownLab \
  -Dexec.args=send-cut
```

Chương trình `basicPublish` rồi `connection.abort()`, không đợi confirm. DB outbox ghi `UNKNOWN`:

```text
Attempting eventId=evt-unknown-001
Channel publish sequence=1
Connection aborted before waiting; UNKNOWN
```

Bây giờ kiểm tra `inspect` và Management UI. **Có hai kết quả đều hợp lệ**:

- Message đã được RabbitMQ xử lý kịp → Ready có thể tăng thêm 1.
- Connection bị cắt trước khi broker nhận đầy đủ → Ready không tăng.

**Không suy luận từ riêng `basicPublish` hoặc `abort()` rằng trường hợp nào đã xảy ra.** Trong production, có thể ACK confirm đã được broker gửi nhưng mất trước khi client thấy; khi đó publisher cũng không có bằng chứng cuối.

Chạy lại `send` để retry row UNKNOWN:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.PublishUnknownLab \
  -Dexec.args=send

mvn -q compile exec:java \
  -Dexec.mainClass=demo.PublishUnknownLab \
  -Dexec.args=inspect
```

Nếu topology ổn định, sau retry sẽ nhận confirm. **Số message hiện có thể là 1 hoặc 2** cho cùng `eventId`. Outbox đổi sang CONFIRMED; điều đó chỉ chứng minh lần thử mới được confirm, không phủ nhận broker có thể đã nhận lần trước.

Dùng `consume` đủ số lần để xử lý mọi message còn Ready. Nhờ unique constraint `processed_events(event_id)`, `business_jobs` chỉ tăng **một** đối với `evt-unknown-001` dù queue chứa hai bản.

### 10.5 Kịch bản D — duplicate có chủ đích và dễ tái hiện

Vì `send-cut` có kết quả không xác định, bạn không thể bắt buộc phải thấy hai message từ trường hợp đó. Để kiểm chứng **idempotency một cách xác định**, dùng mode `replay` trên một event đã được confirm:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.PublishUnknownLab \
  -Dexec.args="enqueue evt-duplicate-001"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.PublishUnknownLab \
  -Dexec.args=send

mvn -q compile exec:java \
  -Dexec.mainClass=demo.PublishUnknownLab \
  -Dexec.args="replay evt-duplicate-001"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.PublishUnknownLab \
  -Dexec.args=consume

mvn -q compile exec:java \
  -Dexec.mainClass=demo.PublishUnknownLab \
  -Dexec.args=consume
```

Với queue rỗng trước bài test, một publisher và không có consumer khác:

```text
Sau send + replay: Ready=2, hai payload cùng eventId.
Consume lần 1: new business job=true
Consume lần 2: new business job=false
Số business_jobs tăng đúng 1.
```

Mode `replay` phục vụ **giáo dục và test**, không phải khuyến nghị operator phát lại mọi event đã CONFIRMED.

### 10.6 Kịch bản E — timeout 1 ms không bảo đảm sẽ timeout

Thử:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.PublishUnknownLab \
  -Dexec.args="enqueue evt-timeout-001"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.PublishUnknownLab \
  -Dexec.args=send-short
```

Mode này dùng `waitForConfirmsOrDie(1)`. **Có thể** timeout, nhưng trên broker local nhanh vẫn có thể xác nhận trong 1 ms. Cả hai đều hợp lệ:

- Nhận confirm kịp → `CONFIRMED`.
- Không nhận confirm trong ngưỡng 1 ms → `UNKNOWN`, **không** phải `NACKED` hoặc “message chắc chắn mất”.

Sau UNKNOWN, tăng timeout hợp lý rồi chạy `send` để retry; event ID và payload được tái sử dụng từ H2.

**Không dùng timeout 1 ms trong production.** Timeout thực cần dựa vào queue type, publisher load, độ trễ mạng, tốc độ lưu đĩa/replication và SLO; vượt timeout nên có chính sách retry thay vì làm nghẽn vô thời hạn.

### 10.7 Lệnh PowerShell tương đương

```powershell
mvn -q compile exec:java "-Dexec.mainClass=demo.PublishUnknownLab" "-Dexec.args=setup"

mvn -q compile exec:java "-Dexec.mainClass=demo.PublishUnknownLab" "-Dexec.args=enqueue evt-confirm-001"

mvn -q compile exec:java "-Dexec.mainClass=demo.PublishUnknownLab" "-Dexec.args=send"

mvn -q compile exec:java "-Dexec.mainClass=demo.PublishUnknownLab" "-Dexec.args=unroutable"

mvn -q compile exec:java "-Dexec.mainClass=demo.PublishUnknownLab" "-Dexec.args=send-cut"

mvn -q compile exec:java "-Dexec.mainClass=demo.PublishUnknownLab" "-Dexec.args=inspect"

mvn -q compile exec:java "-Dexec.mainClass=demo.PublishUnknownLab" "-Dexec.args=consume"
```

Lưu ý H2 lưu trên đĩa giữa các lần chạy. Nếu bạn đã xử lý `eventId` trước đó, consumer sẽ coi nó là duplicate. Để lab dễ kiểm chứng, dùng event ID **mới, duy nhất cho mỗi kịch bản**, không xóa dữ liệu đang cần cho việc đối soát.

### 10.8 Bảng nghiệm thu thực hành

| Kịch bản | Publisher biết điều gì? | Queue có message? | Hành động đúng |
|---|---|---|---|
| `send` và confirm ACK | Broker confirm cho lần publish. | Có nếu routing đúng, chưa bị consumer/policy tác động. | Mark outbox CONFIRMED. |
| `unroutable` | Có return `NO_ROUTE`; confirm ACK vẫn có thể có. | Không theo key không khớp. | Sửa binding/key, không coi ACK là routed. |
| `send-cut` | **UNKNOWN**, không đợi ACK. | Có thể 0 hoặc 1 bản từ lần đầu. | Retry cùng event ID, consumer dedupe. |
| `send-short` timeout | Confirm chưa tới trong deadline. | Có thể đã tới queue. | Giữ UNKNOWN, backoff/retry. |
| `replay` sau confirm | Hai publish có cùng event ID. | Có thể hai bản. | Consumer commit side effect một lần. |
| `consume` lần thứ hai với ID trùng | Consumer thấy inbox đã xử lý. | Delivery mới cần được ACK. | Không tạo job thứ hai, ACK sau xác minh. |

## 11. Spring AMQP: correlated confirms, returns và timeout

Spring AMQP cung cấp `RabbitTemplate`, `CachingConnectionFactory` và `CorrelationData` để ghép kết quả publish về logical event.

### 11.1 Cấu hình confirm type và returns

```java
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

// Trong @Configuration, tạo bean hợp lệ và quản lý lifecycle đúng cách.
CachingConnectionFactory cf =
        new CachingConnectionFactory("127.0.0.1");
cf.setUsername("lab-admin");
cf.setPassword(System.getenv("RABBITMQ_PASS"));

cf.setPublisherConfirmType(
        CachingConnectionFactory.ConfirmType.CORRELATED);
cf.setPublisherReturns(true);

RabbitTemplate template = new RabbitTemplate(cf);
template.setMandatory(true);

template.setReturnsCallback(returned -> {
    System.err.println(
            "BASIC.RETURN key=" + returned.getRoutingKey()
            + ", reason=" + returned.getReplyText());
});

template.setConfirmCallback((correlationData, ack, cause) -> {
    String id = correlationData == null
            ? "<no-correlation>"
            : correlationData.getId();
    System.out.println(
            "Publish confirm id=" + id
            + ", ack=" + ack + ", cause=" + cause);
});
```

Trong production, credentials đến từ secret manager, TLS được cấu hình khi cần, connection factory và RabbitTemplate là beans do Spring quản lý. Không tạo một `CachingConnectionFactory` mới cho mỗi publish.

### 11.2 Gửi message với `CorrelationData`

Ví dụ một service có sẵn `RabbitTemplate`:

```java
import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

public final class SpringConfirmedPublisher {

    private final RabbitTemplate template;

    public SpringConfirmedPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void sendOne(
            String eventId, String json) throws Exception {

        MessageProperties props = new MessageProperties();
        props.setMessageId(eventId);
        props.setContentType(
                MessageProperties.CONTENT_TYPE_JSON);
        props.setContentEncoding("UTF-8");

        Message message = new Message(
                json.getBytes(StandardCharsets.UTF_8), props);

        CorrelationData correlation = new CorrelationData(eventId);

        // send() trả về không đồng nghĩa broker đã confirm.
        template.send(
                "lab.confirm.009.events",
                "order.created",
                message,
                correlation);

        try {
            CorrelationData.Confirm confirm =
                    correlation.getFuture().get(5, TimeUnit.SECONDS);

            if (!confirm.isAck()) {
                // Broker NACK: không mark outbox CONFIRMED.
                throw new IllegalStateException(
                        "Publisher NACK: " + confirm.getReason());
            }

            // Với correlated confirms/returns và mandatory,
            // kiểm tra returned message tương ứng.
            if (correlation.getReturned() != null) {
                throw new IllegalStateException(
                        "Unroutable publish: "
                        + correlation.getReturned().getReplyText());
            }

            // Đây là điểm có thể mark outbox CONFIRMED.
            System.out.println("CONFIRMED eventId=" + eventId);

        } catch (TimeoutException unknown) {
            // Chưa nhận confirm đúng hạn ≠ message đã mất.
            System.err.println(
                    "UNKNOWN eventId=" + eventId
                    + ": confirm timeout");
            throw unknown;
        }
    }
}
```

**Quan trọng:** đoạn trên minh họa API của Spring AMQP có correlated publisher confirms. Khi thực hiện thật, hãy dùng đúng phiên bản Spring AMQP và kiểm tra lifecycle/callback contracts (`CorrelationData.getFuture()`, `getReturned()`). Kết quả từ future không tự commit một DB outbox; application vẫn phải cập nhật state và retry. Ngoại lệ từ `template.send`, đóng connection hoặc Future hoàn tất bất thường **cũng không được tự quy thành “message chắc chắn đã mất”**.

### 11.3 Vì sao Spring không tự bảo đảm exactly-once?

`RabbitTemplate`, correlated confirms và `@Transactional` có thể giúp code rõ ràng hơn, nhưng:

- DB transaction của publisher không tự atomic với RabbitMQ publish.
- Confirm ACK có thể đến nhưng process chết trước khi mark DB outbox.
- Future timeout có thể xảy ra sau khi broker đã nhận message.
- Spring recovery/caching không sửa lỗi contract như exchange không tồn tại hoặc wrong vhost.
- Consumer `@RabbitListener` vẫn có thể nhận duplicate publish hoặc redelivery.

Mẫu dùng trong production thường là **transactional outbox + producer confirms/returns + consumer inbox/idempotency**. Các công cụ này kết hợp để tăng độ tin cậy, không tạo một giao dịch phân tán ngầm.

### 11.4 `RabbitTemplate` gửi nhiều message đồng thời

Nếu nhiều event cùng được gửi, mỗi event cần **CorrelationData ID riêng**; không dùng một biến boolean cho toàn bộ returns và callbacks. Giữ metadata `eventId` → `CorrelationData` → outbox row và định nghĩa rõ cách chờ future/callback, thu hồi outstanding khi connection mất, giới hạn concurrency và đánh dấu kết quả từ callback.

Khi sử dụng `ConfirmCallback` hoặc `ReturnsCallback`, tránh làm truy vấn SQL nặng ở thread callback mà không có thiết kế; một cơ chế handoff kết quả an toàn và cập nhật bền vững giúp callback không bị tắc. Nhưng nếu process chết trước khi kết quả callback được commit, outbox row vẫn phải có thể được retry, không bị mất vì chỉ lưu thành công trong RAM.

## 12. Quorum queues, persistence và độ trễ publisher confirm

Cách RabbitMQ phát confirm có thể phụ thuộc vào loại queue đích và trạng thái xử lý:

| Thành phần | Ảnh hưởng tới quyết định publish |
|---|---|
| **Durable exchange/queue** | Giúp topology tồn tại theo cấu hình, không đủ để bảo đảm mọi message đều bền vững. |
| **Persistent message** (`deliveryMode=2`) | Yêu cầu lưu bền vững theo semantics queue, nhưng nên kết hợp publisher confirms để biết broker đã xử lý. |
| **Classic queue** | Confirm liên quan đến tiến trình broker xử lý message theo semantics queue/persistence và trạng thái thực tế. |
| **Quorum queue** | Replication/consensus ảnh hưởng độ trễ và khả năng confirm; cần quan sát Raft leader, quorum availability, disk/network. |
| **Flow control/resource alarms** | Có thể làm publisher bị block/chậm, tăng độ trễ confirm; timeout client không đồng nghĩa broker đã bỏ message. |
| **Broker/network partition** | Có thể khiến một số channel mất kết nối và outstanding confirms không về kịp. |
| **Consumer backlog** | Queue Ready cao không trực tiếp chứng minh producer chưa được confirm; publish/consume là các giai đoạn khác nhau. |

### 12.1 Đặt confirm timeout thế nào?

Không có một timeout đúng cho mọi cluster. Cần đo:

- Phân phối latency publish-to-confirm (`p50`/`p95`/`p99` và tail).
- Kích thước message, số queue nhận mỗi publish, queue type và replication.
- Thời điểm node recovery/quorum leader failover.
- Disk I/O, network RTT, resource alarms và connection blocked notifications.
- SLA và retry budget của nghiệp vụ.
- Rủi ro amplification khi hàng loạt worker cùng retry sau timeout.

Timeout quá ngắn có thể tạo nhiều **false UNKNOWN** và duplicate. Timeout quá dài có thể giữ quá nhiều outstanding messages, tăng tail latency và làm chậm phát hiện sự cố. Lựa chọn thường đi cùng **backoff, jitter, concurrency limits và circuit breaker**.

### 12.2 `confirmSelect` có thể thay thế consumer ACK không?

**Không.** Publisher confirm ACK nói về broker chấp nhận publish; consumer ACK nói về consumer xử lý delivery. Quorum queue cũng không làm hai cơ chế này thành một. Nếu consumer mất kết nối trước ACK, message có thể được redeliver dù producer đã confirm; consumer vẫn cần dedupe.

### 12.3 Confirm ACK và queue routing

Khi message được publish vào một **topic exchange**, một routing key có thể khớp nhiều queue; một publish có thể cần được xử lý ở nhiều queue và có confirm theo semantics broker. Mỗi queue sẽ có vòng đời Ready/Unacked/ACK riêng; publisher confirm không chứng minh **từng consumer** đã hoàn tất công việc.

## 13. Khi connection tự động phục hồi, có nên tự retry publish không?

RabbitMQ Java Client hỗ trợ **automatic connection recovery**. Tuy nhiên:

1. Auto recovery giúp tái lập connection/channels theo cơ chế hỗ trợ; nó **không tự hoàn tất logic application** cho các publish chưa được xác nhận.
2. Khi connection mất, có thể có outstanding messages mà confirm không đến.
3. Channel mới có sequence namespace mới; không ghép nhầm publish sequence cũ và mới.
4. Một publish xảy ra đúng lúc recovery có thể ném exception hoặc không có confirm; cần chính sách UNKNOWN.
5. Topology recovery có phạm vi riêng; không thay thế việc sửa lỗi exchange name, binding, vhost hoặc permission.
6. **Không tạo publish lại từ dữ liệu RAM đã mất** nếu process crash. Đó là lý do cần outbox/event store.

Trong lab đã tắt auto recovery để học dễ hơn. Với ứng dụng thật, bạn có thể bật auto recovery nhưng **vẫn cần outbox, event ID ổn định, confirm tracking và consumer idempotency**. Không coi “connection đã reconnect” đồng nghĩa “message trước đó chắc chắn chưa được broker nhận”.

### 13.1 Graceful shutdown của publisher

Khi deploy/restart:

- Ngừng nhận sự kiện mới vào bộ nhớ tạm.
- Flush các event đang được ghi vào outbox.
- Đợi outstanding confirms trong deadline hợp lý.
- Mark những event đã confirmed theo bằng chứng đã nhận.
- Những event chưa có confirm cuối phải giữ **PENDING/UNKNOWN** để worker sau restart xử lý.
- Đóng channel/connection theo cơ chế client.
- Không xóa pending events chỉ để tiến trình tắt nhanh.

**Đừng dùng `connection.abort()` như một đường shutdown bình thường**; mode `send-cut` chỉ dành cho fault injection trong lab.

## 14. Quan sát và cảnh báo kết quả UNKNOWN

### 14.1 Management UI, CLI, HTTP API

Management UI (thường `http://127.0.0.1:15672`) cho biết exchange/queue/binding và queue metrics:

- `messages_ready`: message chờ consumer.
- `messages_unacknowledged`: message đã giao nhưng chưa consumer ACK.
- `messages`: tổng tồn đọng ở queue.
- Publish/confirm/return/ack rates (tùy màn hình/version).
- Connection/channel count, blocked connections, resource alarms.
- Quorum queue leader và trạng thái node theo công cụ thích hợp.

CLI trên RabbitMQ node:

```bash
rabbitmqctl list_exchanges -p / name type durable

rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged messages consumers

rabbitmqctl list_connections \
  name state channels send_pend
```

Nếu chạy container `rabbitmq-lab`:

```bash
docker exec rabbitmq-lab rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged messages consumers
```

HTTP API, vhost `/` URL-encoded `%2F`:

```bash
curl --user lab-admin \
  "http://127.0.0.1:15672/api/queues/%2F/lab.confirm.009.orders.q"
```

**Lưu ý:** API/UI/CLI cho biết trạng thái broker, không cho bạn một cơ chế truy ngược chính xác mọi publish sequence của một channel **đã biến mất**. Queue Ready=0 không chứng minh message chưa vào broker (consumer có thể đã ACK). Queue Ready>0 không chứng minh publisher có nhận được confirm (confirm có thể bị mất).

### 14.2 Outbox metrics là nguồn quan trọng để đánh giá publisher

| Metric | Ý nghĩa và cảnh báo |
|---|---|
| `publisher_outbox_pending_total` | Event chưa được mark CONFIRMED. |
| `publisher_outbox_unknown_total` | Event mất kết luận do timeout/disconnect; cần retry/đối soát. |
| `publisher_outbox_oldest_pending_age_seconds` | Thời gian sự kiện bị chậm phát; theo SLO. |
| `publisher_confirm_ack_total` | Số confirms ACK nhận được, không phải số consumer xử lý. |
| `publisher_confirm_nack_total` | Số NACK nhận từ broker. |
| `publisher_return_total{reason=...}` | Số message unroutable hoặc returned. |
| `publisher_confirm_latency_seconds` | Phân phối publish-to-confirm và tail latency. |
| `publisher_confirm_timeout_total` | Số lần vượt deadline client. |
| `publisher_outstanding_count` | Số publish chưa có kết quả trên các channels. |
| `publisher_retry_total{cause=...}` | Tần suất retry và nguyên nhân; phát hiện retry storm. |
| `publisher_connection_close_total` | Theo dõi connection/channel failures. |
| `consumer_duplicate_event_total` | Số event nhận lặp nhưng đã được dedupe. |

Không dùng `eventId`/routing key chứa PII làm **metric label cardinality cao**. Gắn event ID trong structured logs/traces có retention và quyền phù hợp; metrics nên dùng nhóm trạng thái/lỗi có giới hạn.

### 14.3 Quy trình điều tra khi UNKNOWN tăng đột biến

1. Xác nhận thời điểm, version ứng dụng và broker/vhost/cluster đích.
2. Đối chiếu connection reset, heartbeat timeouts, broker restart, queue leader changes, disk/memory alarms, blocked connections.
3. Xem confirm latency p95/p99 so với timeout; nếu timeout quá ngắn thì sửa sau khi đo.
4. Phân loại error: channel protocol exception (`404/406/403`), `NO_ROUTE`, NACK, timeout, TCP loss. Không gộp tất cả thành “broker down”.
5. Đánh giá backlog outbox PENDING/UNKNOWN, attempts và oldest age.
6. Giới hạn retry concurrency, tăng backoff/jitter khi cluster bất ổn.
7. Kiểm tra consumer idempotency/DB unique constraint trước khi replay hàng loạt.
8. Sau khi broker ổn định, retry từ durable outbox và quan sát confirms/returns/consumer duplicates.
9. Đối soát số event nghiệp vụ đã commit ở nguồn với số outbox rows và kết quả downstream theo event IDs.

### 14.4 Vì sao thống kê không có nghĩa xác thực lịch sử?

Các counters và snapshots là **dữ liệu quan sát tổng hợp**. Một message `evt-A` có thể được publish, broker route, consumer ACK trong chưa tới một giây; đến lúc bạn mở UI, queue vẫn Ready=0. Không thể dựa vào đó kết luận publish chưa tới. Đối chiếu logs/correlation IDs, outbox state, consumer inbox và business DB.

## 15. Những lỗi thường gặp

| Sai lầm | Tại sao sai? | Cách sửa |
|---|---|---|
| “`basicPublish` không ném exception → thành công.” | Publish AMQP bất đồng bộ; broker có thể chưa confirm. | Dùng publisher confirms/returns, outbox. |
| “Timeout chắc chắn message đã mất.” | Broker có thể đã lưu và chỉ mất confirm. | Đặt UNKNOWN, retry cùng event ID. |
| “Reconnect xong tức là publish cũ chưa đến.” | Reconnect không phủ định những publish đã vào queue. | Giữ outstanding state, retry idempotent. |
| “ACK confirm đồng nghĩa consumer đã ACK.” | Hai cơ chế thuộc hai chặng khác nhau. | Theo dõi broker accept và consumer processing riêng. |
| “Confirm ACK là luôn có queue nhận.” | Unroutable message có thể được ACK và return. | Mandatory returns/alternate exchange + routing contract. |
| “NACK confirm là consumer từ chối delivery.” | Publisher NACK và consumer NACK là hai giao thức khác nhau. | Đặt tên/metrics phân biệt. |
| “Không thấy `basic.return` nên mọi publish chắc chắn route.” | Callback có thể thiếu, AE có thể route khác, client không bật mandatory. | Cấu hình return tracking, ghép correlation, verify bindings. |
| “Publish sequence number là ID sự kiện.” | Sequence per-channel, reset/new namespace khi channel mới. | Dùng `eventId` bền vững riêng. |
| “Confirm seq 100 nghĩa 1..99 đã ACK.” | Chỉ đúng khi `multiple=true` và phạm vi outstanding thích hợp. | Xử lý flag `multiple` chính xác. |
| “Retry tạo UUID mới cho mỗi attempt.” | Consumer không nhận ra duplicate event. | Reuse eventId/payload. |
| “Outbox loại bỏ hoàn toàn duplicate.” | Crash sau confirm trước DB update khiến retry. | Inbox/idempotency downstream. |
| “Giữ event chỉ trong RAM tới khi confirm.” | Process crash mất event chưa xác nhận. | Transactional outbox/durable storage. |
| “Ngắt connection là cách an toàn để hủy publish.” | Broker có thể đã nhận message. | Chỉ fault injection ở lab, production dùng state/retry. |
| “Quorum queue bảo đảm exactly-once side effect.” | Replication không bao trùm DB/API khác. | Consumer transaction + idempotency. |
| “Tăng timeout vô hạn sẽ tránh UNKNOWN.” | Làm treo outstanding, che sự cố và chặn throughput. | Đo latency, timeout có giới hạn, backoff. |
| “Đổi exchange mà không migration.” | Missing exchange/NO_ROUTE và channel errors. | Deploy topology trước, contract tests, audit. |
| “Mỗi worker có thể đọc và gửi cùng một outbox row.” | SELECT không lock tạo duplicate attempts. | Atomic claim/lease, cùng consumer dedupe. |
| “Đã confirm thì xóa mọi log.” | Khó đối soát khi consumer hoặc API phía sau lỗi. | Audit eventId, retention phù hợp, không lộ PII. |

## 16. Bài tập và bài kiểm tra vận dụng

### Bài tập A — Phân loại kết quả

Với mỗi tình huống, chọn `CONFIRMED`, `NACKED`, `UNROUTABLE` hoặc `UNKNOWN`:

1. `basicPublish` trả về, connection mất trước khi có confirm.
2. Confirm ACK đã nhận, nhưng exchange có return `NO_ROUTE` khi `mandatory=true`.
3. Confirm NACK nhận rõ cho seqNo của message.
4. Publisher đợi 10 giây rồi `waitForConfirmsOrDie` timeout.
5. Confirm ACK nhận thành công và binding đã route tới queue theo contract.
6. Channel bị đóng vì exchange thiếu, chưa có confirm cho hàng loạt publish trước đó.
7. Broker đã ACK nhưng process chết trước khi mark outbox `CONFIRMED`.

**Đáp án gợi ý:** (1) UNKNOWN. (2) UNROUTABLE theo tiêu chí queue có đích. (3) NACKED. (4) UNKNOWN. (5) CONFIRMED ở tầng publish, không phải consumer hoàn tất. (6) Missing exchange của publish gây lỗi xác định; những publish khác outstanding cần phân loại theo bằng chứng từng message, phần chưa có confirm là UNKNOWN. (7) DB outbox có thể vẫn PENDING/UNKNOWN và retry tạo duplicate; consumer cần idempotent.

### Bài tập B — Kịch bản connection abort

1. Chạy `setup`, `enqueue evt-homework-001`.
2. Dùng `send-cut` để publish mà không đợi confirm.
3. Đọc trạng thái outbox và queue.
4. Giải thích vì sao số message có thể là 0 hoặc 1 ở broker.
5. Chạy `send` để retry.
6. Chạy consumer tới khi queue hết Ready; đối chiếu `business_jobs`.

**PASS:** kết luận đúng trạng thái UNKNOWN và biết vì sao consumer không tạo hai job khi broker nhận cả hai attempt.

### Bài tập C — Timeout và callback

1. Chạy `enqueue evt-homework-002` rồi `send-short`.
2. Nếu nhận timeout, ghi lại tại sao điều đó **không** chứng minh message đã mất.
3. Retry bằng `send` với cùng event ID.
4. Nếu confirm quá nhanh, giải thích vì sao `1ms` cũng không tạo một phép thử timeout có kết quả tất định.
5. So sánh với `unroutable`, nơi có tín hiệu `basic.return`.

### Bài tập D — Publisher callbacks bất đồng bộ

Giả sử outstanding:

```text
seq=21 → eventId=evt-A
seq=22 → eventId=evt-B
seq=23 → eventId=evt-C
seq=24 → eventId=evt-D
```

Broker gửi `basic.ack(deliveryTag=23, multiple=true)`, sau đó connection bị mất trước khi có confirm cho seq=24.

**Yêu cầu:** xác định trạng thái từng event, đề xuất dữ liệu cần lưu bền vững, mô tả cách retry seq=24 qua channel mới mà **không** dùng seqNo làm dedupe key.

**Gợi ý:** A/B/C đã có confirm ACK, D UNKNOWN. Nếu outbox update ACK trước khi crash chưa commit, ứng dụng vẫn có thể replay A/B/C; consumer cần idempotency.

### Bài tập E — Thiết kế retry policy

Thiết kế publisher có 10.000 events đang PENDING. Cluster quorum queue đang failover, confirm latency tăng từ 30 ms lên 5 giây.

Hãy chọn:

- Timeout client theo phân phối latency/SLO thay vì một con số quá thấp cố định.
- Max outstanding, concurrency, circuit breaker và backoff/jitter.
- Số lần thử và điều kiện chuyển `NEEDS_REVIEW`.
- Dashboard: pending age, unknown count, confirms p99, return rate, broker alarms.
- Cách đảm bảo message không biến mất khi process restart.
- Cách consumer xử lý duplicate do retry.

**PASS:** không nói “tắt confirms để hết timeout”; thay vào đó điều chỉnh tải và cơ chế khôi phục có dữ liệu bền vững.

### Mẫu biên bản thực hành

```text
Ngày giờ:
RabbitMQ broker/version/vhost:
Exchange / queue / binding:
Queue type:
Event ID và messageId:
Publisher channel/sequence:
Mode: send / send-short / send-cut / unroutable / replay
basicPublish trả về / exception:
Confirm ACK/NACK/timeout:
basic.return code/text (nếu có):
Channel/connection shutdown:
Outbox trước: PENDING / UNKNOWN:
Outbox sau: CONFIRMED / UNKNOWN / UNROUTABLE:
Queue Ready/Unacked/Total sau publish:
Consumer processed_events/biz jobs:
Số lần publish đã thử:
Số side effects sau consume:
Lỗi còn chưa xác định:
Biện pháp retry và dedupe:
Bằng chứng logs/UI/CLI/DB:
Kết luận PASS/FAIL:
```

## 17. Câu hỏi tự kiểm tra

1. `basicPublish` trả về bình thường đã đủ để mark DB outbox CONFIRMED chưa?
2. Publisher confirm ACK có đồng nghĩa một consumer đã ACK delivery không?
3. Timeout chờ confirm nói gì và không nói gì?
4. Khi network đứt sau khi broker đã lưu message nhưng trước khi producer nhận ACK, trạng thái producer là gì?
5. Có nên tạo event ID mới khi retry cùng sự kiện nghiệp vụ không?
6. RabbitMQ có tự dedupe generic queue theo AMQP `messageId` không?
7. Tại sao cần unique constraint hoặc transactional inbox ở consumer?
8. `basic.return(NO_ROUTE)` có thể đi kèm confirm ACK không?
9. `mandatory=true` có biến một missing exchange thành routable exchange không?
10. Publish sequence number có phạm vi toàn cluster hay theo channel?
11. Ý nghĩa `multiple=true` trong publisher confirms là gì?
12. Connection mới có thể dùng sequence number cũ để truy vấn publish đã mất không?
13. Nếu broker confirm ACK nhưng process chết trước khi update outbox, vì sao duplicate có thể xuất hiện?
14. Outbox transaction giúp tránh mất sự kiện ở thời điểm nào?
15. Tại sao outbox không thay thế idempotent consumer?
16. Khi quorum queue leader failover, timeout có thể tăng nhưng message vẫn đã được nhận không?
17. Một lần `send-cut` có bắt buộc tạo hai bản khi retry không?
18. Với Spring `CorrelationData.getFuture()`, timeout của future có nghĩa gì?
19. Quorum queues có giúp tránh consumer side effect trùng mà không cần DB transaction không?
20. Khi UNKNOWN tăng đột biến, nên xem những tín hiệu broker/application nào?
21. Vì sao chỉ có metric queue Ready là không đủ để điều tra một event ID?
22. Nên xử lý thế nào nếu exchange tồn tại nhưng routing key không khớp binding?
23. Sau khi bắt `IOException` do connection reset, có thể gọi lại `basicPublish` trên channel đã chết không?
24. Khi chạy nhiều publisher đồng thời từ một outbox, cần cơ chế gì để hạn chế tranh chấp row?
25. Vì sao event `CONFIRMED` ở tầng publish vẫn có thể chưa được nghiệp vụ xử lý?

**Đáp án gợi ý:** (1) Chưa. (2) Không. (3) Chưa nhận confirm trong deadline; không kết luận broker đã mất message. (4) UNKNOWN. (5) Không. (6) Không mặc định. (7) Tránh tác dụng phụ trùng do retry/redelivery. (8) Có. (9) Không. (10) Theo channel. (11) Xác nhận nhiều outstanding publishes có seq <= deliveryTag. (12) Không. (13) Outbox còn pending và được retry. (14) Giữa DB commit nghiệp vụ và lần publish. (15) Crash sau confirm trước outbox update vẫn tạo duplicate. (16) Có. (17) Không, phụ thuộc broker đã nhận lần đầu chưa. (18) Chưa thấy confirm trong hạn; UNKNOWN. (19) Không. (20) Confirms latency, retries, reset/heartbeat, alarms, outbox pending. (21) Consumer có thể đã ACK hoặc queue khác/vhost khác. (22) Sửa routing, theo dõi return/AE, không đánh dấu routed. (23) Không; tạo channel mới sau khi phục hồi. (24) Claim/lease atomic. (25) Consumer là giai đoạn độc lập.

## 18. Tài liệu tham khảo

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms) — confirm mode, ACK/NACK, multiple flag, thời điểm broker xác nhận và consumer ACK.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide) — `confirmSelect`, `waitForConfirmsOrDie`, asynchronous confirms, client recovery.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability) — mất kết nối, outstanding confirms và publisher retry.
- [RabbitMQ — Publisher Confirms tutorial (Java)](https://www.rabbitmq.com/tutorials/tutorial-seven-java) — đồng bộ, batching và asynchronous publisher confirms.
- [RabbitMQ — AMQP 0-9-1 Concepts](https://www.rabbitmq.com/tutorials/amqp-concepts) — exchange, binding, routing key và queue.
- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges) — exchange types, routing và alternate exchange.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues) — xác nhận theo đặc tính quorum, replication và HA.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring) — publish/confirm rates, queue metrics, blocked connections, resource alarms.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx) — xử lý message bị reject/hết hạn và DLQ.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/) — publisher correlated confirms, returns, `CorrelationData`, `RabbitTemplate`.
- [Microservices.io — Transactional Outbox Pattern](https://microservices.io/patterns/data/transactional-outbox) — persist event cùng DB transaction, relay publish và duplicate handling.

> **Ghi nhớ:** **mất connection hoặc hết hạn chờ publisher confirm không chứng minh message chưa tới RabbitMQ**. Nếu confirm không quan sát được, trạng thái là **UNKNOWN**. Giữ payload/event ID ở nguồn bền vững, retry cùng ID trên channel hợp lệ, kết hợp **publisher confirms + mandatory returns + transactional outbox + consumer idempotency** để không mất công việc và tránh tác dụng phụ trùng. Xác nhận broker nhận publish **không** thay cho xác nhận nghiệp vụ đã xử lý.





