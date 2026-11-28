# Xác nhận thủ công sau khi nghiệp vụ hoàn tất

> **Chương:** Xác nhận xử lý  
> **Bài học:** Xác nhận thủ công sau khi nghiệp vụ hoàn tất  
> **Module:** INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ — xây dựng hệ thống nhắn tin bất đồng bộ với RabbitMQ, nắm exchange, queue, binding, routing và cách gửi/nhận bằng Java hoặc Spring AMQP; thực hành publisher confirm, consumer acknowledgement, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích chính xác **manual consumer acknowledgement** trong RabbitMQ và vì sao ACK nên gửi **sau** khi nghiệp vụ hoàn tất theo tiêu chí đã định.
2. Tách biệt ba thời điểm: broker **giao message**, ứng dụng **commit kết quả**, và broker **nhận ACK**; đọc được các chỉ số Ready, Unacked, Total.
3. Biết dùng `basicAck(deliveryTag, false)` trên **đúng channel** và tránh ACK nhầm, ACK hai lần, sử dụng `multiple=true` không an toàn.
4. Phân loại lỗi nghiệp vụ thành thành công, dữ liệu không hợp lệ, lỗi tạm thời; chọn ACK, NACK, reject, retry hoặc dead-letter một cách có chủ đích.
5. Giải thích failure window **commit thành công nhưng ACK thất lạc** và thiết kế consumer **idempotent** bằng `eventId`/inbox hoặc unique constraint.
6. Thực hành Java 17 với RabbitMQ Client, transaction database giả lập bằng H2 file, publisher confirms và lab Ctrl+C trước ACK; liên hệ với `@RabbitListener` của Spring AMQP.
7. Thiết lập prefetch, timeout, giám sát Unacked và kế hoạch xử lý poison message phù hợp với vận hành.

**Kết quả nghiệm thu:** một sự kiện `order.created` được xử lý và commit vào database. Message vẫn ở **Unacked** trước khi gọi `basicAck`. Nếu đóng consumer sau commit nhưng trước ACK, broker có thể giao lại message; consumer kiểm tra `eventId` rồi ACK mà không tạo thêm tác dụng phụ. Lần xử lý thành công bình thường phải ACK sau khi transaction đã commit.

> **Nguyên tắc trung tâm:** *Chỉ xác nhận delivery khi ứng dụng đã hoàn thành phần việc mà delivery đó đại diện.* Nếu cần nhiều thao tác nghiệp vụ, định nghĩa rõ điều kiện “hoàn thành” và bền vững của từng thao tác. Đừng ACK chỉ vì đã đọc/parse JSON hoặc vì muốn làm giảm Unacked trên dashboard.

## 2. Message đi qua những trạng thái nào?

Producer publish vào exchange; exchange route đến queue theo binding. Với một queue:

```mermaid
flowchart LR
    P["Publisher"] -->|"basic.publish"| X{"Exchange"}
    X --> Q[("orders.created.q")]
    Q --> R["Ready\nchưa giao"]
    R -->|"basic.consume / basic.get,\nautoAck=false"| U["Unacked\nđã giao, chờ xử lý"]
    U -->|"Commit nghiệp vụ xong\nbasic.ack"| OK["Rời queue"]
    U -->|"nack/reject,\nrequeue=true"| R
    U -->|"nack/reject,\nrequeue=false"| D{"DLX nếu cấu hình"}
    D --> DLQ[("Dead-letter queue\nnếu route thành công")]
```

| Trạng thái | Tên chỉ số | Ý nghĩa |
|---|---|---|
| **Ready** | `messages_ready` | Message đã vào queue, hiện đang chờ giao tới consumer. |
| **Unacked** | `messages_unacknowledged` | Broker đã giao message bằng chế độ yêu cầu ACK nhưng chưa nhận xác nhận cuối cùng. |
| **Total** | `messages` | Tổng số message còn ở queue; trong một snapshot nhất quán thường bằng Ready + Unacked. |

Giả sử chỉ có **một message**:

| Mốc | Ready | Unacked | Total |
|---|---:|---:|---:|
| Queue rỗng | 0 | 0 | 0 |
| Message được route vào queue | 1 | 0 | 1 |
| Consumer nhận với `autoAck=false` | 0 | 1 | 1 |
| Consumer ghi DB xong, **chưa ACK** | 0 | 1 | 1 |
| Broker nhận `basic.ack` | 0 | 0 | 0 |
| Hoặc channel đóng trước ACK | Có thể trở lại 1 | Về 0 sau khi broker requeue | 1 |

**Điểm dễ bỏ sót:** tại thời điểm DB đã commit nhưng chưa ACK, **broker vẫn chỉ biết message đang Unacked**. Broker không tự thấy transaction của cơ sở dữ liệu và cũng không tự xác nhận message thay ứng dụng.

### 2.1 Một queue với nhiều consumer

Với **competing consumers**, nhiều worker cùng subscribe một queue để chia tải. Một message thường được giao cho một worker tại một thời điểm; nếu worker chết trước ACK, broker có thể giao lại cho worker khác.

Một message được exchange định tuyến vào nhiều **queue khác nhau** lại có các bản sao độc lập: ACK ở `billing.q` không làm message tương ứng ở `audit.q` biến mất. Mọi ví dụ ACK trong bài này chỉ nói về delivery và queue của **consumer đang nhận**.

### 2.2 Khi consumer nhận bằng `basic.get`

`basic.get(queue, false)` lấy một delivery với manual acknowledgement. Nó có thể khiến `Unacked=1` mà `Consumers=0`, bởi `basic.get` không tạo consumer subscription dài hạn. Còn `basic.consume(queue, false, ...)` đăng ký push consumer và phù hợp hơn cho ứng dụng chạy liên tục.

## 3. Quy tắc “commit trước, ACK sau”

Hãy xét consumer Fulfillment nhận một sự kiện đơn hàng:

```json
{
  "eventId": "evt-order-1001-created",
  "eventType": "order.created",
  "schemaVersion": 1,
  "orderId": "order-1001",
  "occurredAt": "2026-11-28T04:00:00Z"
}
```

Ứng dụng muốn tạo một công việc chuẩn bị hàng. Thứ tự xử lý an toàn thường là:

1. Nhận delivery bằng `autoAck=false`; broker đặt message vào **Unacked**.
2. Parse/validate contract: `eventId`, `eventType`, `schemaVersion`, `orderId` và các ràng buộc.
3. Bắt đầu **database transaction**.
4. Kiểm tra/ghi dấu `eventId` để chống xử lý trùng, **trong cùng transaction** với việc tạo công việc chuẩn bị hàng.
5. Commit transaction thành công; nếu transaction rollback, **không ACK thành công**.
6. Gửi `basicAck(deliveryTag, false)` trên **đúng AMQP channel nhận delivery**.
7. Theo dõi lỗi ACK, redelivery, độ trễ và số message chưa xác nhận.

```mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant C as Consumer
    participant DB as Business DB
    B->>C: Deliver M(autoAck=false, tag=17)
    Note over B: M ở Unacked
    C->>C: Parse + validate + kiểm tra eventId
    C->>DB: BEGIN, ghi inbox + nghiệp vụ
    DB-->>C: COMMIT thành công
    C-->>B: basic.ack(tag=17, multiple=false)
    Note over B: M rời queue
```

### 3.1 ACK trước transaction commit có gì sai?

```text
Nhận M → ACK → Ghi DB → DB lỗi/crash
```

Broker có thể đã loại M khỏi queue; consumer thất bại sau ACK thì **không có delivery cần giao lại**. Nếu ứng dụng chưa có lưu trữ/bù trừ riêng, công việc nghiệp vụ có nguy cơ bị mất.

### 3.2 Đã commit rồi ACK, có bảo đảm exactly-once không?

**Không.** Đây là hướng an toàn hơn về mất công việc, nhưng có một khoảng thời gian không thể xóa chỉ bằng AMQP ACK:

```text
Nhận M → DB COMMIT thành công → mạng mất trước ACK
                                 └→ broker có thể requeue M
                                     └→ M được giao lần nữa
```

Vì vậy consumer phải thiết kế **idempotent**, tức cùng sự kiện được giao nhiều lần vẫn không tạo tác dụng phụ nghiệp vụ lặp lại ngoài mong muốn. Sự kết hợp phổ biến là:

- **At-least-once processing**: retry/redelivery khi chưa ACK.
- **Idempotent effects**: unique constraint hoặc **inbox/processed_events** cho `eventId`.
- **ACK sau commit**: ACK chỉ khi đã có bằng chứng nghiệp vụ hoàn tất hoặc đã được xử lý trước đó.

### 3.3 Nếu một handler gọi nhiều hệ thống thì sao?

Ví dụ handler vừa ghi DB vừa gửi email hoặc gọi API vận chuyển. Một transaction DB **không** tự bao trùm side effect của HTTP/email.

| Công việc | Điều cần làm trước ACK |
|---|---|
| Chỉ ghi dữ liệu vào một relational DB | Commit thành công, xử lý trùng bằng unique key/inbox. |
| Ghi DB và phát event mới | Cân nhắc **transactional outbox**: commit bản ghi nghiệp vụ + outbox trong cùng DB transaction; worker khác phát event bằng publisher confirms. |
| Gọi HTTP downstream | Gửi idempotency key/correlation ID; xác định timeout/unknown outcome và cơ chế reconcile. |
| Gửi email/notification | Ghi intent vào DB/outbox hoặc dùng API idempotent; chấp nhận/giải quyết khả năng duplicate. |
| Thực hiện thanh toán | Dùng ID giao dịch/idempotency key do hệ thanh toán hỗ trợ; đối soát kết quả trước khi ACK, không retry nóng lệnh tính tiền. |

**“Nghiệp vụ hoàn tất”** phải là một điều kiện quan sát và kiểm chứng được, không chỉ là callback không ném exception.

## 4. API `basicAck` và delivery tag

Với RabbitMQ Java Client:

```java
long tag = delivery.getEnvelope().getDeliveryTag();

// Sau khi nghiệp vụ hoàn tất:
channel.basicAck(tag, false);
```

Chữ ký:

```java
void basicAck(long deliveryTag, boolean multiple) throws IOException;
```

### 4.1 Delivery tag khác event ID

| Giá trị | Ví dụ | Phạm vi và mục đích |
|---|---|---|
| **Delivery tag** | `17` | Broker cấp cho **delivery trên một AMQP channel**. Dùng trong `basicAck`/`basicNack`/`basicReject`. |
| `eventId` | `evt-order-1001-created` | ID nghiệp vụ ổn định qua publish retry/redelivery, dùng để deduplicate và trace. |
| `messageId` property | `evt-order-1001-created` | Metadata publisher tùy chọn; có thể liên hệ với event ID nếu quy ước rõ. |
| Consumer tag | `amq.ctag-...` | Định danh subscription `basic.consume`, **không phải** tag của một delivery. |

**Không dùng delivery tag làm khóa chống xử lý trùng** trong DB. Sau khi reconnect, channel mới có sequence delivery tag khác; cùng sự kiện có thể được delivery nhiều lần với tag khác. Ngược lại, không dùng `eventId` để gọi `basicAck` vì API yêu cầu số delivery tag của channel.

### 4.2 ACK trên đúng channel

RabbitMQ yêu cầu delivery được ACK trên **cùng channel mà nó được gửi đến consumer**. Nếu gửi tag lên channel khác, ACK lại tag đã xử lý, hoặc ACK một tag chưa tồn tại, broker có thể trả `406 PRECONDITION_FAILED` do **unknown delivery tag** và đóng channel.

```java
// ĐÚNG: dùng channel và tag của delivery này.
long tag = delivery.getEnvelope().getDeliveryTag();
channel.basicAck(tag, false);

// SAI: lấy tag của delivery trên channel A rồi ACK qua channel B.
// channelB.basicAck(tag, false);
```

Một channel bị đóng vì ACK sai có thể khiến những delivery khác đang Unacked trên channel đó bị requeue. Điều này tạo thêm redelivery và đôi khi làm sự cố lan rộng.

### 4.3 Ý nghĩa `multiple=false` và `multiple=true`

- `multiple=false` ACK **một delivery** với tag chỉ định.
- `multiple=true` ACK **tất cả delivery chưa ACK trên channel có tag đến giá trị chỉ định**, không chỉ một message.

Ví dụ channel đang có delivery tag `11`, `12`, `13`, nhưng công việc xử lý song song khiến message 12 hoàn tất trước 11:

```text
Tag 11: đang xử lý (CHƯA xong)
Tag 12: xử lý xong
Tag 13: đang xử lý

basicAck(12, true)  → KHÔNG AN TOÀN:
    ACK cả tag 11 và 12 theo phạm vi multiple.
basicAck(12, false) → chỉ ACK tag 12.
```

Trong ứng dụng nhiều worker/callback bất đồng bộ, **ưu tiên `multiple=false`** và quản lý channel/delivery rõ ràng. Chỉ dùng ACK theo lô khi bạn thực sự biết **toàn bộ delivery trong phạm vi đó đã hoàn tất**.

### 4.4 Cẩn thận khi xử lý song song và chia sẻ channel

RabbitMQ Java Client `Channel` **không nên được dùng đồng thời không có điều phối từ nhiều thread** cho các thao tác publish/consume/ack. Nếu chuyển xử lý nghiệp vụ ra thread pool:

- Không ACK nhầm bằng channel khác.
- Không gửi ACK theo lô từ các task hoàn tất không theo thứ tự.
- Bảo đảm cách sử dụng channel thread-safe theo khuyến cáo client; tránh đóng channel khi vẫn còn task chuẩn bị ACK.
- Quản lý prefetch và áp lực in-flight theo số worker thực.
- Đừng ACK chỉ vì đã **submit** task vào executor; ACK sau khi task thực sự commit.

## 5. Phân loại kết quả xử lý: ACK, NACK và reject

Manual acknowledgement không chỉ là gọi ACK trong mọi trường hợp. Consumer cần quyết định dựa trên kết quả và khả năng khôi phục.

| Kết quả | Ví dụ | Hành động phù hợp |
|---|---|---|
| **Xử lý thành công** | Tạo công việc trong DB, transaction commit | `basicAck(tag, false)`. |
| **Đã xử lý trước đó** | `eventId` đã có trong inbox/processed_events với cùng ý nghĩa | Không tạo tác dụng phụ mới, **ACK** sau khi xác nhận duplicate. |
| **Message không hợp lệ/vĩnh viễn** | JSON sai schema, `eventType` không hỗ trợ | `basicReject(tag, false)` hoặc `basicNack(tag, false, false)`; đi DLX nếu được cấu hình. |
| **Lỗi tạm thời** | DB timeout, API `503`, rate limit | Retry **có backoff và giới hạn**; không ACK thành công khi chưa xử lý. |
| **Kết quả downstream không xác định** | HTTP timeout sau khi đã gửi request có side effect | Đối soát qua idempotency key/trạng thái downstream trước khi quyết định retry hay ACK. |
| **Consumer bị dừng trước ACK** | Process crash/channel close | Broker có thể requeue và giao lại; consumer phải idempotent. |

### 5.1 API từ chối message

```java
// Lỗi vĩnh viễn: không requeue; có thể dead-letter nếu queue có DLX.
channel.basicReject(tag, false);

// Từ chối một delivery, không requeue:
channel.basicNack(tag, false, false);

// Yêu cầu đưa message trở lại queue:
channel.basicNack(tag, false, true);
```

`basicNack(tag, multiple, requeue)` có **ba** tham số; đừng nhầm tham số `multiple` với `requeue`. `basicReject(tag, requeue)` có **hai** tham số và không hỗ trợ multiple.

### 5.2 Vì sao không `nack(requeue=true)` liên tục?

Nếu consumer gặp lỗi luôn lặp lại và RabbitMQ giao lại ngay, vòng lặp có thể xảy ra:

```text
Deliver → DB unavailable → NACK requeue=true
   ↑                                |
   └────────────── redeliver ───────┘
```

Điều này tiêu tốn CPU, mạng, log và có thể khiến consumer xử lý mãi một message. Với lỗi tạm thời, thiết kế **retry queue/delay** hoặc cơ chế retry ứng dụng có backoff, số lần thử tối đa và DLQ cuối cùng. Với lỗi vĩnh viễn, không requeue vô hạn.

### 5.3 DLX không phải mặc định an toàn

Queue nguồn chỉ dead-letter message bị reject/nack với `requeue=false` nếu được cấu hình dead-letter exchange và exchange đó định tuyến tới queue đích hợp lệ; còn có thể có rủi ro chuyển tiếp theo kiểu queue và cấu hình. Không khẳng định `basicReject(tag, false)` **chắc chắn** để lại message trong DLQ nếu không kiểm tra topology và khả năng chuyển tiếp.

**ACK thành công không dead-letter.** Purge queue, delete queue và consumer ACK cũng không tự chuyển message sang DLQ.

## 6. ACK, prefetch và consumer acknowledgement timeout

### 6.1 Prefetch hạn chế lượng Unacked

Với push consumer `basic.consume`, cài đặt:

```java
channel.basicQos(10);
```

Trong RabbitMQ, prefetch của chế độ phổ biến `global=false` áp dụng theo **mỗi consumer** (semantics RabbitMQ), giới hạn số delivery chưa ACK được gửi tới consumer ấy. Ví dụ một consumer prefetch=10 có thể giữ tới khoảng 10 Unacked; khi ACK giải phóng chỗ, broker có thể giao message Ready tiếp theo.

| Prefetch | Tác dụng thực tế | Rủi ro |
|---|---|---|
| `1` | Dễ kiểm soát số message đang xử lý; hữu ích cho xử lý lâu/đòi thứ tự. | Throughput có thể thấp nếu latency cao. |
| `10` | Giữ nhiều delivery in-flight để giảm thời gian chờ broker. | Có thể làm Unacked tăng, cần đủ worker/DB capacity. |
| `100` | Phù hợp vài workload throughput cao đã được đo/kiểm thử. | Nhiều delivery cần requeue nếu worker chết, tốn bộ nhớ và recovery. |
| `0` | Thường không có giới hạn prefetch. | Rủi ro dồn quá nhiều Unacked khi consumer chậm. |

**Không ACK sớm để giải phóng prefetch** nếu nghiệp vụ chưa commit; thay vào đó đo năng lực xử lý thực, tối ưu concurrency và giới hạn nguồn vào.

### 6.2 Vì sao Unacked cao?

Unacked tăng khi broker đã giao message nhưng consumer chưa ACK. Nguyên nhân có thể là:

- DB transaction/HTTP dependency chậm, lock hoặc treo.
- Consumer chưa gọi ACK ở nhánh thành công/lỗi.
- Prefetch quá cao so với số tác vụ có thể xử lý.
- Có nhiều worker cùng giữ delivery.
- Client đang shutdown, channel bị hỏng hoặc acknowledgement timeout.
- Handler nhận message rồi chờ thao tác bên ngoài nhưng không thiết kế timeout.

Khi chẩn đoán, xem **Ready, Unacked, Total, consumer count, prefetch, processing duration, ACK rate, redelivery rate và DB/API metrics**. Một snapshot Unacked cao không tự chứng minh broker có lỗi.

### 6.3 Consumer delivery acknowledgement timeout

RabbitMQ có cơ chế **delivery acknowledgement timeout** để bảo vệ broker khi consumer giữ message quá lâu không xác nhận, tùy cấu hình/phiên bản. Nếu quá hạn, broker có thể đóng channel với exception và requeue các delivery chưa ACK trên channel đó.

Không nên giải quyết bằng cách tăng timeout vô hạn. Cần xác định worker thực hiện việc gì, throughput, timeout downstream, số task in-flight và chiến lược tách công việc dài thành workflow nhỏ có trạng thái bền vững.

### 6.4 Manual ACK và thứ tự message

Với nhiều consumer, prefetch lớn và redelivery, **thứ tự commit/ACK** có thể khác thứ tự message được đưa vào queue. Để xử lý đúng theo từng aggregate, cần thiết kế thêm sequence number, single-active consumer hoặc chiến lược phân vùng/khóa nghiệp vụ phù hợp. Bản thân việc ACK sau commit không đảm bảo global exactly-once hay strict FIFO qua mọi lần lỗi.

## 7. Failure window: đã commit nhưng broker chưa nhận ACK

Đây là tình huống quan trọng nhất để thiết kế độ tin cậy:

```mermaid
sequenceDiagram
    participant Q as RabbitMQ
    participant A as Consumer A
    participant DB as Database
    participant B as Consumer B
    Q->>A: Deliver eventId=evt-101, tag=5
    Note over Q: M ở Unacked
    A->>DB: BEGIN + kiểm tra inbox + tạo fulfillment job
    DB-->>A: COMMIT thành công
    Note over A,Q: Crash/mất kết nối trước basic.ack
    Q->>Q: Requeue delivery chưa ACK
    Q->>B: Redeliver eventId=evt-101
    B->>DB: Kiểm tra processed_events(eventId)
    DB-->>B: Đã xử lý, không tạo job thứ hai
    B-->>Q: basic.ack cho delivery mới
```

**Kết quả đúng:** một sự kiện có thể được **delivery hai lần**, nhưng chỉ tạo **một công việc nghiệp vụ**.

### 7.1 Inbox/processed_events cần cùng transaction với nghiệp vụ

Ví dụ DB đơn giản:

```sql
CREATE TABLE processed_events (
    event_id VARCHAR(120) PRIMARY KEY,
    order_id VARCHAR(120) NOT NULL,
    processed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE fulfillment_jobs (
    event_id VARCHAR(120) PRIMARY KEY,
    order_id VARCHAR(120) NOT NULL
);
```

Quy trình:

1. Bắt đầu DB transaction.
2. Thử insert `event_id` vào `processed_events` (unique constraint), hoặc thực hiện thao tác tương đương có tính atomic.
3. Nếu event mới, ghi `fulfillment_jobs` trong **cùng transaction**.
4. Commit hai thay đổi cùng nhau.
5. Nếu `event_id` đã tồn tại và thông tin nghiệp vụ khớp, coi sự kiện đã được xử lý; không tạo job mới.
6. ACK delivery mới **sau** khi trạng thái DB đã bền vững.

**Không** đánh dấu processed rồi gọi một HTTP API bên ngoài mà không có cơ chế idempotency/đối soát: unique key DB một mình chỉ bảo vệ side effect nằm trong cùng transaction.

### 7.2 Điều gì xảy ra nếu ACK thất bại sau commit?

Consumer có thể ném `IOException` khi gửi ACK hoặc channel bị đóng trước khi ACK tới broker. **Không rollback** một transaction DB đã commit chỉ vì ACK thất bại. Khi broker giao lại cùng event, consumer dùng dấu `processed_events` để bỏ qua tạo job và ACK lại trên **delivery tag mới, channel mới**.

ACK của AMQP không phải một transaction phối hợp với DB. Mục tiêu thực tế là **at-least-once delivery + idempotent business effects**, không tuyên bố exactly-once chỉ từ các API cơ bản.

### 7.3 Lỗi publisher confirm và trùng sự kiện

Publisher gửi M, broker chấp nhận nhưng confirm thất lạc, publisher retry. Queue có thể chứa hai publish độc lập có **cùng eventId**. Redelivery flag của message **không nhất thiết** báo duplicate cho trường hợp này. Dedupe bằng `eventId` chứ không chỉ cờ `redelivered`.

### 7.4 Nếu cùng `eventId` nhưng payload khác?

Đây là **vi phạm contract** hoặc lỗi producer. Consumer không nên tự động coi đó là một duplicate an toàn rồi ACK mà không phát hiện: cùng `eventId` được dùng cho hai ý nghĩa nghiệp vụ có thể che giấu dữ liệu bị mất. Có thể lưu thêm aggregate ID/hash hoặc các thuộc tính cần thiết trong inbox; nếu đã xử lý ID nhưng nội dung quan trọng khác, đưa ra cảnh báo/quarantine theo chính sách thay vì xử lý tiếp hai lần.

## 8. Lab Java: commit database trước rồi ACK sau

Lab này tạo **một queue nghiệp vụ giả lập**, một DLQ cho dữ liệu sai và một database H2 **lưu trên đĩa** để quan sát tình huống consumer chết sau commit nhưng trước ACK. Đây là **thí nghiệm an toàn trên dữ liệu lab** chứ không phải một ứng dụng thanh toán production.

### 8.1 Kịch bản cần chứng minh

- **`setup`:** khai báo queue `lab.ack.after-commit.q` và DLQ, tạo bảng `processed_events` và `fulfillment_jobs`.
- **`publish evt-demo-001`:** publish một event `order.created` có `eventId` ổn định.
- **`receive-hold`:** nhận message bằng manual ACK, commit DB, **chờ Enter trước khi ACK**. Lúc chờ, queue có **Unacked=1**.
- **Nhấn Enter:** ACK thành công, queue trở về trống.
- **Hoặc Ctrl+C trước Enter:** connection đóng trước ACK, message được requeue. Chạy `receive` lần nữa: DB cho biết đã xử lý `eventId`; không tạo job mới, rồi ACK delivery mới.
- **`publish-invalid`:** gửi message sai JSON, consumer reject không requeue, có thể quan sát DLQ.

**Điều kiện chạy:** RabbitMQ AMQP tại `127.0.0.1:5672` (hoặc môi trường lab của bạn), vhost `/` hoặc vhost lab riêng, Java 17+, Maven 3.9+ và tài khoản đủ quyền tạo exchange/queue/binding, publish, consume. Chỉ dùng tài nguyên bắt đầu bằng `lab.ack.`.

### 8.2 Cấu trúc dự án

```text
rabbitmq-manual-ack-lab/
├── pom.xml
└── src/main/java/demo/ManualAckAfterCommitLab.java
```

**`pom.xml`**:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>demo</groupId>
    <artifactId>rabbitmq-manual-ack-lab</artifactId>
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

Version chỉ mang tính minh họa; trong dự án thật dùng dependency được quản lý theo chính sách bảo mật và tương thích broker. Database H2 được sử dụng để tạo **một giao dịch thật trong lab**; môi trường production có thể dùng PostgreSQL/MySQL hoặc hệ lưu trữ khác, nhưng phải áp dụng các nguyên tắc transaction và uniqueness tương ứng.

### 8.3 Mã `ManualAckAfterCommitLab.java`

```java
package demo;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicBoolean;

public final class ManualAckAfterCommitLab {

    private static final String QUEUE = "lab.ack.after-commit.q";
    private static final String DLX = "lab.ack.after-commit.dlx";
    private static final String DLQ = "lab.ack.after-commit.dead.q";
    private static final String DEAD_KEY = "invalid";

    // H2 lưu trên đĩa trong thư mục dự án, giữ kết quả qua JVM restart.
    private static final String JDBC_URL = "jdbc:h2:file:./lab-ack-db";
    private static final ObjectMapper JSON = new ObjectMapper();

    private record OrderEvent(String eventId, String orderId) {}

    private static String env(String key, String fallback) {
        String value = System.getenv(key);
        return value == null || value.isBlank() ? fallback : value;
    }

    private static ConnectionFactory factory() {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(env("RABBITMQ_HOST", "127.0.0.1"));
        factory.setPort(
                Integer.parseInt(env("RABBITMQ_PORT", "5672")));
        factory.setVirtualHost(env("RABBITMQ_VHOST", "/"));
        factory.setUsername(env("RABBITMQ_USER", "guest"));
        factory.setPassword(env("RABBITMQ_PASS", "guest"));
        return factory;
    }

    private static java.sql.Connection openDb() throws SQLException {
        return DriverManager.getConnection(JDBC_URL, "sa", "");
    }

    private static void setupDb() throws SQLException {
        try (java.sql.Connection db = openDb();
             Statement statement = db.createStatement()) {
            statement.execute("""
                    CREATE TABLE IF NOT EXISTS processed_events (
                      event_id VARCHAR(120) PRIMARY KEY,
                      order_id VARCHAR(120) NOT NULL,
                      processed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    )
                    """);
            statement.execute("""
                    CREATE TABLE IF NOT EXISTS fulfillment_jobs (
                      event_id VARCHAR(120) PRIMARY KEY,
                      order_id VARCHAR(120) NOT NULL
                    )
                    """);
        }
    }

    private static void setupQueue(Channel channel) throws Exception {
        channel.exchangeDeclare(
                DLX, BuiltinExchangeType.DIRECT, true);
        channel.queueDeclare(DLQ, true, false, false, null);
        channel.queueBind(DLQ, DLX, DEAD_KEY);

        channel.queueDeclare(
                QUEUE,
                true,   // durable queue
                false,  // non-exclusive
                false,  // không auto-delete
                Map.of(
                        "x-dead-letter-exchange", DLX,
                        "x-dead-letter-routing-key", DEAD_KEY)
        );
    }

    private static byte[] validBody(String eventId) {
        String json = """
                {"eventId":"%s",
                 "eventType":"order.created",
                 "schemaVersion":1,
                 "orderId":"order-1001"}
                """.formatted(eventId);
        return json.getBytes(StandardCharsets.UTF_8);
    }

    private static AMQP.BasicProperties props(String eventId) {
        return new AMQP.BasicProperties.Builder()
                .contentType("application/json")
                .contentEncoding("UTF-8")
                .deliveryMode(2) // persistent message
                .messageId(eventId)
                .type("order.created")
                .build();
    }

    private static void publish(
            Channel channel, String eventId, boolean invalid)
            throws Exception {

        if (!eventId.matches("[A-Za-z0-9._-]{1,100}")) {
            throw new IllegalArgumentException("Invalid event ID");
        }

        byte[] bytes = invalid
                ? "{broken-json".getBytes(StandardCharsets.UTF_8)
                : validBody(eventId);

        AtomicBoolean returned = new AtomicBoolean(false);
        channel.addReturnListener(reply -> {
            returned.set(true);
            System.err.println("UNROUTABLE: "
                    + reply.getReplyText());
        });

        channel.confirmSelect();
        channel.basicPublish(
                "", // default exchange, routing key là tên queue
                QUEUE,
                true, // mandatory
                props(eventId),
                bytes
        );
        channel.waitForConfirmsOrDie(5_000);

        if (returned.get()) {
            throw new IllegalStateException(
                    "Broker confirmed an unroutable message");
        }
        System.out.println("Published eventId=" + eventId);
    }

    private static String requiredText(JsonNode node, String key) {
        JsonNode value = node.get(key);
        if (value == null || !value.isTextual()
                || value.asText().isBlank()) {
            throw new IllegalArgumentException(
                    "Missing/invalid " + key);
        }
        return value.asText();
    }

    private static OrderEvent parse(byte[] body)
            throws JsonProcessingException {

        JsonNode node = JSON.readTree(body);
        if (node == null || !node.isObject()) {
            throw new IllegalArgumentException("Expected JSON object");
        }

        if (!"order.created".equals(
                requiredText(node, "eventType"))) {
            throw new IllegalArgumentException(
                    "Unexpected eventType");
        }

        JsonNode version = node.get("schemaVersion");
        if (version == null || !version.canConvertToInt()
                || version.asInt() != 1) {
            throw new IllegalArgumentException(
                    "Unsupported schemaVersion");
        }

        String eventId = requiredText(node, "eventId");
        String orderId = requiredText(node, "orderId");

        if (eventId.length() > 120 || orderId.length() > 120) {
            throw new IllegalArgumentException("ID exceeds DB limit");
        }
        return new OrderEvent(eventId, orderId);
    }

    private static String lookupCommittedOrder(String eventId)
            throws SQLException {

        try (java.sql.Connection db = openDb();
             PreparedStatement ps = db.prepareStatement(
                     "SELECT order_id FROM processed_events"
                     + " WHERE event_id = ?")) {

            ps.setString(1, eventId);
            try (ResultSet result = ps.executeQuery()) {
                return result.next()
                        ? result.getString("order_id") : null;
            }
        }
    }

    // Transaction gồm BOTH inbox marker và nghiệp vụ.
    // true: đã tạo job; false: cùng eventId đã xử lý trước đó.
    private static boolean commitBusiness(OrderEvent event)
            throws SQLException {

        try (java.sql.Connection db = openDb()) {
            db.setAutoCommit(false);

            try {
                try (PreparedStatement inbox = db.prepareStatement(
                        "INSERT INTO processed_events"
                        + "(event_id, order_id) VALUES (?, ?)")) {
                    inbox.setString(1, event.eventId());
                    inbox.setString(2, event.orderId());
                    inbox.executeUpdate();
                }

                try (PreparedStatement job = db.prepareStatement(
                        "INSERT INTO fulfillment_jobs"
                        + "(event_id, order_id) VALUES (?, ?)")) {
                    job.setString(1, event.eventId());
                    job.setString(2, event.orderId());
                    job.executeUpdate();
                }

                db.commit(); // COMMIT xong mới trả về cho code ACK.
                return true;

            } catch (SQLException failure) {
                db.rollback();

                // SQLState 23505 = unique constraint violation (H2).
                // Khi worker trước đã commit cùng eventId,
                // xem đây là duplicate nếu orderId cũng khớp.
                if ("23505".equals(failure.getSQLState())) {
                    String previousOrder =
                            lookupCommittedOrder(event.eventId());

                    if (event.orderId().equals(previousOrder)) {
                        return false; // Đã xử lý, không tạo job nữa.
                    }

                    if (previousOrder != null) {
                        throw new IllegalArgumentException(
                                "Same eventId but different orderId");
                    }
                }
                throw failure;
            }
        }
    }

    private static void receive(Channel channel, boolean hold)
            throws Exception {

        // basic.get cho phép một delivery ổn định để học Unacked.
        // Trong production, dùng basic.consume / @RabbitListener.
        GetResponse response = channel.basicGet(QUEUE, false);

        if (response == null) {
            System.out.println("No READY message");
            return;
        }

        long tag = response.getEnvelope().getDeliveryTag();

        System.out.println("DeliveryTag=" + tag);
        System.out.println("Redelivered="
                + response.getEnvelope().isRedeliver());

        try {
            OrderEvent event = parse(response.getBody());

            boolean newlyProcessed = commitBusiness(event);
            System.out.println(
                    "DB COMMIT finished. New job? " + newlyProcessed);
            System.out.println("Event ID=" + event.eventId());

            if (hold) {
                System.out.println(
                        "Message is UNACKED. Observe queue now.");
                System.out.println(
                        "Press Enter to ACK; Ctrl+C before Enter "
                        + "to simulate crash after DB COMMIT.");
                System.in.read();
            }

            // ACK chỉ sau khi transaction đã COMMIT hoặc phát hiện
            // eventId từng được commit với cùng ý nghĩa.
            channel.basicAck(tag, false);
            System.out.println("ACK sent after DB COMMIT");

        } catch (JsonProcessingException | IllegalArgumentException e) {
            System.err.println(
                    "Permanent/invalid message: " + e.getMessage());
            // DLX đã được khai báo, có binding đến DLQ lab.
            channel.basicReject(tag, false);

        } catch (SQLException e) {
            System.err.println(
                    "Database failure; do NOT ACK: " + e.getMessage());
            // Không ACK. try-with-resources trong main đóng channel,
            // broker sẽ requeue delivery chưa ACK khi kết thúc.
            // Production: retry trì hoãn có giới hạn, không hot-loop.
        }
    }

    private static void inspect(Channel channel) throws Exception {
        AMQP.Queue.DeclareOk info =
                channel.queueDeclarePassive(QUEUE);
        System.out.println("Ready=" + info.getMessageCount());
        System.out.println("Consumers=" + info.getConsumerCount());
        System.out.println(
                "Use UI/CLI/API to inspect Unacked and Total");

        try (java.sql.Connection db = openDb();
             Statement statement = db.createStatement();
             ResultSet result = statement.executeQuery(
                     "SELECT COUNT(*) FROM fulfillment_jobs")) {
            if (result.next()) {
                System.out.println(
                        "Committed fulfillment jobs=" + result.getInt(1));
            }
        }
    }

    private static void usage() {
        System.out.println(
                "Usage: ManualAckAfterCommitLab "
                + "setup|publish [eventId]|publish-invalid|"
                + "receive|receive-hold|inspect");
    }

    public static void main(String[] args) throws Exception {
        if (args.length < 1 || args.length > 2) {
            usage();
            return;
        }

        String mode = args[0];
        if (!(mode.equals("setup")
                || mode.equals("publish")
                || mode.equals("publish-invalid")
                || mode.equals("receive")
                || mode.equals("receive-hold")
                || mode.equals("inspect"))) {
            usage();
            return;
        }

        if (args.length == 2 && !mode.equals("publish")) {
            usage();
            return;
        }

        try (Connection amqp = factory().newConnection();
             Channel channel = amqp.createChannel()) {

            if (mode.equals("inspect")) {
                // Không tự tạo queue nếu đang chỉ kiểm tra.
                inspect(channel);
                return;
            }

            setupQueue(channel);

            if (mode.equals("setup")) {
                setupDb();
                System.out.println("Lab topology + DB ready");
                return;
            }

            if (mode.equals("publish")) {
                String eventId = args.length == 2
                        ? args[1] : UUID.randomUUID().toString();
                publish(channel, eventId, false);
                return;
            }

            if (mode.equals("publish-invalid")) {
                publish(channel, UUID.randomUUID().toString(), true);
                return;
            }

            setupDb();
            receive(channel, mode.equals("receive-hold"));
        }
    }
}
```

### 8.4 Giải thích cách code bảo đảm commit trước ACK

Điểm quan trọng nhất nằm trong phương thức `receive`:

```java
OrderEvent event = parse(response.getBody());
boolean newlyProcessed = commitBusiness(event); // DB COMMIT ở đây
channel.basicAck(tag, false);                    // ACK ở SAU commit
```

`commitBusiness` thực hiện **hai câu INSERT** trong cùng một transaction:

1. Thêm `event_id` vào bảng `processed_events` (định danh sự kiện đã được xử lý).
2. Tạo một hàng trong `fulfillment_jobs` (tác dụng phụ nghiệp vụ của demo).
3. Commit cả hai; nếu lỗi, rollback.
4. Nếu insert đụng unique constraint `23505` và DB đã có **cùng eventId + orderId**, coi đó là duplicate, không tạo công việc thứ hai; consumer vẫn có thể ACK.

Bảng `processed_events` và `fulfillment_jobs` trong H2 được lưu trên file `./lab-ack-db`. Nhờ đó, khi bạn đóng JVM rồi khởi động lại, dấu “event đã xử lý” **không bị mất theo process** như một `HashSet` trong RAM.

**Giới hạn học thuật:** H2 embedded file chỉ là DB thực hành, không thay thế một database HA/quản lý transaction trong hệ thống thật. Với nhiều worker chạy trên nhiều máy, hãy dùng database chung và unique constraint; nếu đồng thời xảy ra collision/timeout phức tạp, cần chính sách phân loại lỗi DB cụ thể.

### 8.5 Quy tắc khi gặp lỗi trong code

- **Invalid JSON/schema:** reject `requeue=false`. Queue lab có DLX định tuyến sang `lab.ack.after-commit.dead.q`; cần kiểm tra DLQ thực tế thay vì mặc định mọi dead-letter đều được lưu thành công.
- **Lỗi DB tạm thời:** code **không ACK** và kết thúc lần chạy; việc đóng channel dẫn đến requeue. Không triển khai cách này thành vòng retry nóng, vì production cần backoff, retry quota và cơ chế DLQ.
- **Duplicate event ID đã commit:** không tạo `fulfillment_jobs` thứ hai; ACK sau khi đã xác nhận DB.
- **ACK exception sau commit:** transaction DB đã bền vững; nếu broker giao lại, logic `processed_events` giúp tránh tác dụng phụ trùng.

### 8.6 Chạy từng bước

**Bash:**

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.ManualAckAfterCommitLab -Dexec.args=setup

mvn -q compile exec:java -Dexec.mainClass=demo.ManualAckAfterCommitLab -Dexec.args="publish evt-demo-001"

mvn -q compile exec:java -Dexec.mainClass=demo.ManualAckAfterCommitLab -Dexec.args=receive-hold
```

**Windows PowerShell:**

```powershell
mvn -q compile exec:java "-Dexec.mainClass=demo.ManualAckAfterCommitLab" "-Dexec.args=setup"

mvn -q compile exec:java "-Dexec.mainClass=demo.ManualAckAfterCommitLab" "-Dexec.args=publish evt-demo-001"

mvn -q compile exec:java "-Dexec.mainClass=demo.ManualAckAfterCommitLab" "-Dexec.args=receive-hold"
```

Trong môi trường lab ở loopback, code mặc định `guest/guest`. Nếu broker dùng user riêng, đặt biến môi trường theo hướng dẫn:

```bash
export RABBITMQ_HOST=127.0.0.1
export RABBITMQ_PORT=5672
export RABBITMQ_VHOST=/
export RABBITMQ_USER=lab-admin
read -r -s -p "RabbitMQ password: " RABBITMQ_PASS
echo
export RABBITMQ_PASS
```

Với PowerShell:

```powershell
$env:RABBITMQ_HOST = "127.0.0.1"
$env:RABBITMQ_PORT = "5672"
$env:RABBITMQ_VHOST = "/"
$env:RABBITMQ_USER = "lab-admin"
$env:RABBITMQ_PASS = Read-Host "RabbitMQ password"
```

Không dùng `guest` cho kết nối từ xa; mặc định RabbitMQ hạn chế tài khoản này ở loopback. Với production, dùng secret manager/TLS và tài khoản có quyền theo vhost.

**Kiểm tra trong lúc `receive-hold` chờ Enter:** nếu trước đó queue rỗng và chỉ publish một message:

| Mốc | Ready | Unacked | Total | DB jobs |
|---|---:|---:|---:|---:|
| Sau `setup`, chưa publish | 0 | 0 | 0 | 0 |
| Sau `publish evt-demo-001` | 1 | 0 | 1 | 0 |
| Sau khi consumer đã commit và chờ Enter | 0 | 1 | 1 | **1** |
| Sau Enter và broker nhận ACK | 0 | 0 | 0 | **1** |

Bạn có thể mở terminal riêng chạy `inspect` để xem **Ready** và số job DB đã commit. Management UI/CLI sẽ cho biết **Unacked**. Trong lab `basic.get` không tạo consumer subscription, vì vậy số `Consumers` có thể vẫn là **0** lúc Unacked bằng 1.

### 8.7 Mô phỏng crash sau commit nhưng trước ACK

Để kiểm chứng idempotency:

1. Trên môi trường lab mới, chạy `setup` và `publish evt-demo-002`.
2. Chạy `receive-hold` trong terminal tương tác; đợi console in **`DB COMMIT finished`** và lời nhắc Enter.
3. **Không nhấn Enter.** Đóng tiến trình bằng Ctrl+C. Đây là mô phỏng broker không nhận ACK dù DB đã commit.
4. Khi broker xác nhận connection/channel đã đóng, message chưa ACK được requeue. Queue có thể hiện `Ready=1, Unacked=0` (khi chưa có consumer khác).
5. Chạy `receive` để lấy message vừa được giao lại. `commitBusiness` gặp unique event ID, xác nhận cùng order ID, in **`New job? false`**, rồi gửi ACK.
6. Chạy `inspect` và quan sát số job **không tăng thêm** bởi redelivery.

Lưu ý nếu bạn đã xử lý các sự kiện khác trong DB trước đó, tổng số jobs có thể lớn hơn 1. Hãy đối chiếu **mức tăng** và event ID, không đòi database file luôn trống. Không xóa file H2 chứa dữ liệu bạn cần để chứng minh lịch sử duplicate.

**Nếu môi trường chạy Maven không truyền stdin tương tác** để giữ `receive-hold`, hãy dùng terminal hỗ trợ stdin đúng cách hoặc đặt breakpoint/sử dụng debugger trong code lab; không thay `System.in.read()` bằng sleep cố định rồi coi kết quả được bảo đảm về thời điểm.

### 8.8 Kiểm tra duplicate publish độc lập với redelivery

Để cho thấy **publisher cũng có thể tạo hai message có cùng event ID**, khi queue trống hãy chạy hai lần:

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.ManualAckAfterCommitLab -Dexec.args="publish evt-demo-003"
mvn -q compile exec:java -Dexec.mainClass=demo.ManualAckAfterCommitLab -Dexec.args="publish evt-demo-003"
```

Nếu không có consumer, `Ready` tăng 2. Chạy `receive` hai lần. Lần đầu tạo job (nếu event ID chưa xử lý), lần sau in `New job? false` và ACK. Đây là **hai lần publish** riêng, không nhất thiết có cờ `redelivered` ở lần nhận thứ hai; idempotency vẫn hoạt động nhờ `eventId` ổn định.

### 8.9 Message sai schema và DLQ

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.ManualAckAfterCommitLab -Dexec.args=publish-invalid
mvn -q compile exec:java -Dexec.mainClass=demo.ManualAckAfterCommitLab -Dexec.args=receive
```

Consumer gặp JSON sai, dùng `basicReject(tag, false)`. Nếu DLX và binding lab hoạt động, message sẽ chuyển khỏi `lab.ack.after-commit.q` và xuất hiện trong `lab.ack.after-commit.dead.q`.

**Không nhầm:** đây là lỗi **vĩnh viễn** đã được phân loại để dead-letter; nó không chứng minh có một hệ thống retry tự động. Lỗi DB trong demo được xử lý bằng việc không ACK rồi đóng channel; ở hệ thống production phải xây dựng cơ chế retry có delay/backoff và hạn mức rõ ràng.

## 9. Xác nhận thủ công trong consumer `basic.consume`

`basic.get` phù hợp để quan sát một delivery trong lab. Ứng dụng thật thường sử dụng **push consumer** với `basic.consume`:

```java
channel.basicQos(5);  // Tối đa 5 delivery chưa ACK/consumer ở mode phổ biến.

channel.basicConsume(
        "lab.ack.after-commit.q",
        false, // manual ACK
        (consumerTag, delivery) -> {
            long tag = delivery.getEnvelope().getDeliveryTag();

            try {
                OrderEvent event = parse(delivery.getBody());

                // Một service nghiệp vụ commit transaction tại đây:
                // commitBusiness(event) phải thật sự trả về SAU COMMIT.
                boolean newlyProcessed = commitBusiness(event);

                System.out.println(
                        "Committed; new job=" + newlyProcessed);
                channel.basicAck(tag, false);

            } catch (JsonProcessingException | IllegalArgumentException e) {
                // Dữ liệu không hợp lệ, không requeue vô hạn.
                channel.basicReject(tag, false);

            } catch (SQLException e) {
                // Ví dụ minh họa: chuyển lỗi DB sang luồng điều tra
                // vì queue lab đã cấu hình DLX.
                // Production cần luồng retry có backoff và giới hạn.
                channel.basicNack(tag, false, false);
            }
        },
        consumerTag ->
                System.out.println("Cancelled: " + consumerTag)
);
```

Đây là **đoạn minh họa** để thay phần `basic.get` của lab, sử dụng lại `OrderEvent`, `parse` và `commitBusiness` trong class `ManualAckAfterCommitLab`. Những method/record này trong ví dụ đầy đủ có phạm vi `private`; nếu đặt consumer vào class khác, cần tạo service/DTO với visibility phù hợp.

Điểm cần giải thích:

- `autoAck=false` khiến broker chờ acknowledgement.
- ACK chỉ được gửi **sau** `commitBusiness`.
- Nếu xử lý hợp lệ nhưng DB đã xử lý event trước đó, service trả về kết quả duplicate; consumer vẫn ACK delivery đó.
- Invalid JSON bị reject không requeue, theo topology DLX của lab.
- Với lỗi DB tạm thời, code ví dụ **chọn chuyển vào DLQ** để tránh requeue nóng, không phải tự động retry. Ứng dụng thực cần thiết kế retry queue có TTL/delay hoặc cơ chế retry ứng dụng với backoff, giới hạn số lần thử và xử lý unknown outcome.
- Consumer callback có thể được gọi từ luồng được Java Client quản lý. Khi xử lý lâu hoặc cần xử lý song song, phải tuân theo quy tắc sử dụng Channel, ACK đúng delivery tag, và phối hợp graceful shutdown.
- Không gọi `basicAck(tag, true)` nếu các delivery trước chưa chắc đã commit.

**Một lỗi phổ biến:** viết code nhận message rồi đặt vào executor:

```java
executor.submit(() -> processBusiness(body));
channel.basicAck(tag, false); // SAI: task mới chỉ được submit, chưa commit.
```

Nếu worker pool bị đóng hoặc task lỗi trước khi commit, broker đã nhận ACK và không thể redeliver. Muốn xử lý bất đồng bộ, dùng future/callback sau khi transaction hoàn tất, bảo đảm ACK được thực hiện an toàn trên đúng channel, quản lý in-flight tasks và channel lifecycle.

## 10. Spring AMQP: `AcknowledgeMode.MANUAL` sau commit

Spring Boot thường dùng `@RabbitListener` cùng listener container. Đây là hai khái niệm thường bị nhầm:

| Chế độ | Ngữ nghĩa ACK |
|---|---|
| RabbitMQ Java Client `basicConsume(queue, true, ...)` | **Auto ACK theo AMQP**: broker không đợi callback hoàn tất. |
| Spring `AcknowledgeMode.AUTO` | **Container ACK sau listener hoàn tất thành công**; có thể có Unacked khi xử lý. |
| Spring `AcknowledgeMode.MANUAL` | **Ứng dụng tự gửi `basicAck`/`basicNack`** trên channel của delivery. |
| Spring `AcknowledgeMode.NONE` | Listener dùng no-ack semantics với broker; không chờ manual ACK. |

**`AUTO` của Spring không phải `autoAck=true` của RabbitMQ Java Client**. Nếu muốn tự kiểm soát “commit xong rồi ACK”, chọn `MANUAL` và viết logic ACK rõ ràng.

### 10.1 Cấu hình listener container MANUAL

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ConsumerManualAckConfig {

    @Bean("businessManualAckFactory")
    public SimpleRabbitListenerContainerFactory manualFactory(
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        factory.setPrefetchCount(5);
        factory.setConcurrentConsumers(1);
        factory.setMaxConcurrentConsumers(1);
        return factory;
    }
}
```

Với Bean factory này, Spring chỉ quản lý registration/lifecycle của listener. **Code nghiệp vụ phải giải quyết mỗi delivery**: ACK, NACK, reject hoặc xử lý lỗi thông qua chính sách container đã chủ ý cấu hình.

### 10.2 Tách service transaction khỏi listener

Ví dụ sau dùng **Spring JDBC và PostgreSQL** với hai bảng như mục 7.1. Phần SQL `ON CONFLICT` là cú pháp PostgreSQL, **không phải SQL chung cho mọi database**:

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderBusinessService {

    private final JdbcTemplate jdbc;

    public OrderBusinessService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void commitOnce(String eventId, String orderId) {
        // PostgreSQL: unique(event_id) giữ event chỉ xử lý một lần.
        int inserted = jdbc.update("""
                INSERT INTO processed_events(event_id, order_id)
                VALUES (?, ?)
                ON CONFLICT (event_id) DO NOTHING
                """, eventId, orderId);

        if (inserted == 0) {
            String previous = jdbc.queryForObject(
                    "SELECT order_id FROM processed_events WHERE event_id = ?",
                    String.class, eventId);

            if (!orderId.equals(previous)) {
                throw new IllegalArgumentException(
                        "eventId reused with different orderId");
            }
            return; // Duplicate đã commit; không tạo job mới.
        }

        jdbc.update("""
                INSERT INTO fulfillment_jobs(event_id, order_id)
                VALUES (?, ?)
                """, eventId, orderId);

        // Transaction interceptor COMMIT sau khi method return.
        // Listener chỉ ACK khi proxy @Transactional trả về thành công.
    }
}
```

Một transaction này ghi dấu processed và công việc nghiệp vụ atomically. Nếu insert job lỗi, transaction rollback cả dấu event ID. Nếu một lần giao lại dùng cùng event ID, unique constraint ngăn tạo job lặp.

**Quan trọng:** method `@Transactional` cần được gọi qua **Spring-managed proxy**, không phải một method tự gọi trong cùng bean khiến transaction advice không được áp dụng. `commitOnce` được inject vào listener ở bean khác là một cách phù hợp.

### 10.3 Listener ACK sau khi service transaction thành công

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.dao.DataAccessException;
import org.springframework.stereotype.Service;

@Service
public class OrderManualAckListener {

    private final OrderBusinessService business;
    private final ObjectMapper json;

    public OrderManualAckListener(
            OrderBusinessService business,
            ObjectMapper json) {
        this.business = business;
        this.json = json;
    }

    @RabbitListener(
            queues = "lab.ack.after-commit.q",
            containerFactory = "businessManualAckFactory")
    public void onDelivery(Message message, Channel channel)
            throws IOException {

        long tag = message.getMessageProperties().getDeliveryTag();

        try {
            JsonNode root = json.readTree(message.getBody());
            if (root == null
                    || !"order.created".equals(
                            root.path("eventType").asText())
                    || root.path("schemaVersion").asInt(-1) != 1) {
                throw new IllegalArgumentException("Invalid event");
            }

            String eventId = root.path("eventId").asText();
            String orderId = root.path("orderId").asText();
            if (eventId.isBlank() || orderId.isBlank()) {
                throw new IllegalArgumentException("Missing IDs");
            }

            // Bean @Transactional khác: commit thành công
            // trước khi dòng kế tiếp chạy.
            business.commitOnce(eventId, orderId);
            channel.basicAck(tag, false);

        } catch (com.fasterxml.jackson.core.JsonProcessingException
                | IllegalArgumentException invalid) {
            // Message hỏng: DLX nếu cấu hình và định tuyến được.
            channel.basicReject(tag, false);

        } catch (DataAccessException temporaryDbFailure) {
            // Ví dụ chọn quarantine/DLQ thay cho requeue nóng.
            // Production nên thay bằng retry delay có số lần thử giới hạn.
            channel.basicNack(tag, false, false);
        }
    }
}
```

**Điểm cần nhớ về transaction boundary:** `@Transactional` đặt trong service tách biệt; khi proxy method `commitOnce` trả về thành công, transaction interceptor đã xử lý commit trước khi listener gửi ACK. Nếu commit ném exception, listener không nên ACK thành công.

**Giới hạn code mẫu:** đây là ví dụ cho ngữ nghĩa manual ACK, giả định bảng `processed_events` và `fulfillment_jobs` cùng một PostgreSQL datasource, bean `ObjectMapper`/`JdbcTemplate` đã được cấu hình, và queue topology đã được sở hữu/khai báo bởi thành phần thích hợp. Trường hợp transaction trả một lỗi không phải `DataAccessException` hoặc xảy ra lỗi ACK/channel cần có error handling/monitoring ở tầng listener container. Đừng coi snippet là bộ retry production hoàn chỉnh.

### 10.4 Khi nào dùng Spring AUTO thay vì MANUAL?

Nếu listener xử lý đồng bộ, transaction boundary rõ ràng và bạn muốn container quản lý ACK sau callback thành công, `AcknowledgeMode.AUTO` có thể giảm boilerplate. Tuy nhiên phải cấu hình error handler, requeue mặc định, retry advice và DLQ để tránh poison-loop. Bài học này chọn `MANUAL` để bạn hiểu và kiểm soát chính xác thời điểm ACK sau commit.

**Không bật Spring `AcknowledgeMode.NONE` hoặc Java `autoAck=true` chỉ để Unacked bằng 0** nếu hệ thống yêu cầu bảo toàn đơn hàng/tác vụ.

## 11. Quan sát trạng thái ACK bằng UI, CLI và HTTP API

### 11.1 Management UI

Khi chạy lab `receive-hold`, mở RabbitMQ Management UI (thường `http://127.0.0.1:15672`) → **Queues and Streams** → `lab.ack.after-commit.q`.

Quan sát:

- **Ready:** message chờ broker giao; sau `publish` có thể là 1.
- **Unacked:** message đã giao nhưng broker chưa nhận ACK; khi `receive-hold` đang chờ Enter có thể là 1.
- **Total:** tổng tồn đọng; trong mốc trên là 1.
- **Consumers:** trong lab dùng `basic.get` nên **có thể là 0 dù Unacked=1**. `basic.get` không phải consumer subscription dài hạn.
- **Rates:** publish, deliver/get, ack, redeliver. ACK rate chỉ tăng sau khi ACK; không suy từ Ready giảm rằng nghiệp vụ đã xong.

Nếu message bị reject và đã cấu hình DLX như lab, quan sát thêm `lab.ack.after-commit.dead.q`. Dead-lettering và retry là hai hành vi khác nhau; nhìn DLQ tăng không phải minh chứng message đã được retry.

### 11.2 CLI trên broker

```bash
rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged messages consumers
```

Nếu đang chạy RabbitMQ trong Docker container `rabbitmq-lab`:

```bash
docker exec rabbitmq-lab rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged messages consumers
```

Ví dụ:

```text
name                            messages_ready messages_unacknowledged messages consumers
lab.ack.after-commit.q          0              1                       1        0
lab.ack.after-commit.dead.q     0              0                       0        0
```

Đây là trạng thái trong lúc H2 **đã commit** nhưng Java chưa gửi ACK. Kết quả thực tế phụ thuộc message/consumer khác, nhịp cập nhật thống kê và chính sách queue.

### 11.3 Management HTTP API

Vhost `/` phải URL encode thành `%2F`:

```bash
curl --user lab-admin \
  "http://127.0.0.1:15672/api/queues/%2F/lab.ack.after-commit.q"
```

Các trường trong JSON cần đối chiếu là `messages_ready`, `messages_unacknowledged`, `messages` và `consumers`. Ví dụ rút gọn:

```json
{
  "messages_ready": 0,
  "messages_unacknowledged": 1,
  "messages": 1,
  "consumers": 0
}
```

Management UI/API cập nhật theo chu kỳ, do đó không lấy một lần chụp dashboard rồi kết luận ACK bị mất. Kết hợp với log Java, tình trạng DB, channel shutdown và thời điểm broker ghi nhận ACK.

### 11.4 Mỗi loại vấn đề có một chỉ số

| Triệu chứng | Có thể liên quan | Điều tra trước |
|---|---|---|
| Ready tăng nhanh, Unacked thấp | Consumer không chạy hoặc throughput thấp | Consumer count, binding, deliver rate, backlog age. |
| Ready thấp, Unacked cao kéo dài | Consumer giữ delivery chưa ACK | Processing time, DB locks, prefetch, ACK timeout, missing ACK. |
| Unacked tăng rồi Ready tăng lại sau restart | Channel/connection đóng, message requeue | Shutdown logs, redeliveries, idempotency records. |
| Ready giảm và Unacked giảm về 0 | Có thể consumer ACK, auto-ack, TTL/overflow/purge | Kiểm tra ACK rate/consumer mode và policies. |
| DLQ tăng | Reject/NACK không requeue, TTL hoặc delivery limit | `x-death` headers, error logs, retry policy, DLQ retention. |
| DB đã commit nhưng queue vẫn Unacked | ACK chưa được gửi/nhận | Kiểm tra chỗ gửi ACK, channel, confirmation of processing, connection state. |
| Tạo hai job cho cùng một `eventId` | Dedupe không atomic hoặc tác dụng phụ ngoài transaction | Unique constraints, transaction, inbox/outbox, concurrency tests. |

## 12. Bảo mật, quorum queue và vận hành lâu dài

Manual ACK bảo vệ quá trình giao việc nhưng **không thay thế** các cơ chế tin cậy khác:

- **Durable queue + persistent message + publisher confirms:** giúp xử lý an toàn phía publisher theo queue type/điều kiện broker. Không chứng minh consumer đã hoàn thành nghiệp vụ.
- **Classic/quorum queue:** cùng cung cấp manual ACK; quorum queue bổ sung replication theo Raft và delivery-limit khi cấu hình/hỗ trợ. Một quorum queue không khiến transaction DB và AMQP ACK trở thành atomic.
- **Retry/DLX:** consumer có thể NACK hoặc reject message; chỉ đi DLQ khi queue đã cấu hình DLX có route hợp lệ và dead-lettering thực tế thành công.
- **Prefetch/concurrency:** cần giới hạn số delivery in-flight theo năng lực consumer/DB, nhất là khi một lỗi connection có thể buộc nhiều message chưa ACK phải giao lại.
- **Monitoring:** đo Ready/Unacked, consumer count, ack/redelivery rates, processing duration, DB/outbox backlog, DLQ và broker memory/disk alarms.
- **Vhost/permissions:** publisher có quyền write exchange, consumer có read trên queue; thành phần khai báo topology cần configure đúng phạm vi. Cấp quyền tối thiểu và bảo vệ connection/TLS.
- **Dữ liệu nhạy cảm:** không để PII/secrets trong routing key, event ID, logs hay DLQ nếu không cần; quản lý retention/quyền đọc DLQ riêng.

Nếu nghiệp vụ có yêu cầu RPO/RTO nghiêm ngặt, hãy kiểm thử mất một node, restart consumer, timeout database và replay có chủ đích. Không suy rằng bật quorum, publisher confirms và manual ACK là đủ cho **exactly-once end-to-end**.

## 13. Những lỗi phổ biến và cách sửa

| Sai lầm | Tại sao nguy hiểm | Hướng xử lý |
|---|---|---|
| ACK ngay khi nhận message | Process crash sau ACK làm mất cơ hội giao lại công việc. | Xử lý/commit nghiệp vụ trước ACK. |
| ACK sau khi parse JSON nhưng trước khi ghi DB | Parse thành công chưa phải hoàn thành nghiệp vụ. | Đặt ACK sau transaction commit. |
| Dùng `autoAck=true` để giảm Unacked | Broker không chờ nghiệp vụ thành công. | Manual ACK hoặc Spring AUTO có error handling đúng. |
| Dùng `deliveryTag` làm dedupe key | Tag chỉ tồn tại trong phạm vi channel và đổi khi redelivery. | Lưu `eventId` ổn định/unique DB. |
| ACK bằng channel khác hoặc ACK hai lần | Có thể `406 PRECONDITION_FAILED`, đóng channel và requeue delivery khác. | Giữ đúng channel/tag và state. |
| `basicAck(tag, true)` khi xử lý song song | Có thể ACK cả delivery chưa commit. | Dùng `multiple=false` trừ khi nắm chắc phạm vi đã hoàn tất. |
| ACK sau khi đưa task vào thread pool | Task chưa chạy/commit, nguy cơ mất công việc. | ACK từ completion sau commit, quản lý thread-safe. |
| Đánh dấu `processed_events` nhưng nghiệp vụ ghi ngoài transaction | Marker có thể commit trước khi tác dụng phụ thực sự thành công. | Đặt marker + side effect DB trong cùng transaction; dùng outbox cho hệ khác. |
| Không lưu unique constraint cho `eventId` | Hai worker có thể cùng kiểm tra “chưa xử lý” rồi cùng tạo kết quả. | Transaction + unique constraint/atomic insert. |
| Không kiểm tra payload khi event ID trùng | Event ID bị tái sử dụng với nội dung khác có thể bị che giấu. | So sánh thuộc tính/aggregate ID quan trọng, quarantine nếu mâu thuẫn. |
| NACK `requeue=true` vô hạn khi DB down | Redelivery nóng, CPU/log tăng không giải quyết lỗi. | Retry delay/backoff, hạn mức thử, DLQ và circuit breaker khi cần. |
| Tin rằng `basicReject(tag,false)` chắc chắn lưu DLQ | DLX/binding có thể thiếu hoặc chuyển tiếp không thành công. | Kiểm tra DLX, queue đích, dead-letter reliability và giám sát. |
| Coi publisher confirm là consumer ACK | Hai phía xác nhận những giai đoạn khác nhau. | Theo dõi publish confirmations và consumer processing riêng. |
| Tắt consumer đang giữ nhiều Unacked mà không có kế hoạch | Hàng loạt redelivery, duplicate processing, tăng tải. | Graceful shutdown, giảm prefetch nếu cần, idempotency và capacity plan. |

## 14. Bài tập vận dụng

### Bài tập A — Chứng minh ACK sau commit

1. Tạo queue lab và gửi `evt-demo-101`.
2. Chạy `receive-hold`, chờ log **`DB COMMIT finished`**.
3. Kiểm tra H2 đã có một fulfillment job và queue đang **Unacked=1**.
4. Nhấn Enter để ACK.
5. Quan sát queue về Total=0.

**PASS:** chỉ gọi ACK sau commit thành công; trong thời gian chờ, message vẫn thuộc trạng thái Unacked.

### Bài tập B — Crash ở khoảng commit–ACK

1. Gửi `evt-demo-102` và chạy `receive-hold`.
2. Khi DB đã commit, **Ctrl+C trước Enter**.
3. Kiểm tra broker requeue delivery chưa ACK.
4. Chạy `receive`, quan sát **`New job? false`**, rồi ACK delivery mới.
5. Xác nhận không sinh thêm job cho cùng `eventId`.

**PASS:** message có thể redeliver, nhưng tác dụng phụ nghiệp vụ chỉ được thực hiện một lần.

### Bài tập C — Phân biệt lỗi tạm thời và lỗi vĩnh viễn

1. Gửi một JSON sai schema bằng `publish-invalid`.
2. Chạy `receive`; kiểm tra consumer reject không requeue.
3. Kiểm tra DLQ `lab.ack.after-commit.dead.q` có message khi DLX định tuyến thành công.
4. Giả định DB tạm thời ngừng hoạt động; giải thích tại sao không ACK và không NACK requeue ngay trong vòng lặp vô hạn.

**PASS:** biết phân loại lỗi, nêu được cách thiết kế retry giới hạn và hiểu không phải mọi NACK đều an toàn.

### Bài tập D — ACK đúng delivery tag

Giả sử channel nhận các delivery tag 11, 12, 13; chỉ tag 12 xử lý thành công:

- Dự đoán hậu quả của `basicAck(12, true)`.
- Đưa ra lời gọi ACK đúng cho duy nhất tag 12.
- Giải thích vì sao dùng một channel khác để ACK tag 12 là sai.
- Nếu không chắc tag 11 đã commit, cần làm gì với message đó?

**PASS:** trả lời `basicAck(12, false)`, biết `multiple=true` có thể ACK cả tag 11 chưa hoàn tất.

### Bài tập E — Spring manual ACK

1. Cấu hình listener factory `AcknowledgeMode.MANUAL` với prefetch=5.
2. Gọi service `@Transactional` qua bean khác, thực hiện insert idempotency và nghiệp vụ.
3. Chỉ ACK khi service transaction trả về thành công.
4. Thiết kế nhánh JSON invalid và database unavailable; nêu rõ chúng sẽ reject/quarantine hay retry thế nào.
5. Đối chiếu với Spring `AUTO` và Java Client `autoAck=true`.

**PASS:** không nhầm ACK tự động của container sau callback với no-ack của broker.

### Mẫu biên bản lab

```text
Thời gian:
RabbitMQ version / node / vhost:
Queue: lab.ack.after-commit.q
Queue type:
Event ID:
Trước nhận: Ready=..., Unacked=..., Total=...
Sau DB COMMIT, trước ACK:
  Ready=..., Unacked=..., Total=...
  processed_events có event ID?: Có/Không
  fulfillment_jobs cùng event ID?: Có/Không
Hành động: Enter ACK / Ctrl+C / Reject invalid
Sau xử lý/recovery:
  Ready=..., Unacked=..., Total=...
  Số job tạo thêm sau redelivery:
Delivery tag (lần 1):
Delivery tag (lần 2 nếu có):
Redelivered flag (nếu có):
DLQ depth:
Bằng chứng UI/CLI/API/DB/log:
Kết luận PASS/FAIL:
```

## 15. Câu hỏi tự kiểm tra

1. Vì sao manual ACK nên gửi sau khi transaction nghiệp vụ commit?
2. Message đã giao consumer nhưng chưa ACK nằm ở Ready hay Unacked?
3. DB commit thành công nhưng process chết trước ACK, RabbitMQ có thể làm gì?
4. Tại sao cách “commit trước ACK” chưa tự bảo đảm exactly-once end-to-end?
5. `deliveryTag` và `eventId` khác nhau thế nào?
6. `basicAck(tag, false)` khác `basicAck(tag, true)` ở đâu?
7. Điều gì có thể xảy ra nếu ACK sai channel hoặc ACK hai lần?
8. Vì sao không ACK ngay sau khi `executor.submit` thành công?
9. Khi thấy cùng `eventId` đã xử lý trước đó, consumer nên xử lý thế nào?
10. Nếu cùng `eventId` nhưng `orderId` thay đổi, có nên im lặng bỏ qua?
11. `basicNack(tag, false, true)` có gì nguy hiểm khi message luôn thất bại?
12. `basicReject(tag, false)` có bảo đảm message hiện diện trong DLQ bất kể cấu hình không?
13. Spring `AcknowledgeMode.AUTO` có tương đương Java `autoAck=true` không?
14. Với prefetch=10, một consumer có thể giữ bao nhiêu delivery chưa ACK theo giới hạn thường dùng?
15. `basic.get` một lần có tạo consumer subscription dài hạn không?
16. Publisher confirm ACK có nói consumer đã commit nghiệp vụ không?
17. Vì sao cần unique constraint hoặc một thao tác dedupe atomic?
18. Nếu consumer gọi API bên ngoài có side effect, unique key của database mình có tự bảo vệ bên ngoài không?
19. Có thể dùng quorum queue để thay transaction + idempotency không?
20. Khi Unacked tăng lâu, những chỉ số và log nào nên kiểm tra?

**Gợi ý đáp án:** (1) Tránh ACK mất công việc chưa hoàn tất. (2) Unacked. (3) Requeue/redeliver. (4) ACK có thể thất lạc sau commit, duplicate delivery vẫn xảy ra. (5) Tag thuộc channel/delivery; event ID bền vững qua retry. (6) Một delivery so với nhiều delivery đến tag. (7) Protocol exception đóng channel, các delivery khác có thể requeue. (8) Submit chưa phải commit. (9) Xác minh đã xử lý và ACK, không tạo side effect mới. (10) Không, cần báo vi phạm contract/quarantine. (11) Hot requeue loop. (12) Không, phụ thuộc DLX/routing/độ tin cậy. (13) Không. (14) Tối đa khoảng 10 khi các điều kiện QoS tương ứng. (15) Không. (16) Không. (17) Tránh race của nhiều worker. (18) Không, cần idempotency/outbox/đối soát riêng. (19) Không. (20) Prefetch, ACK rate, consumer count, DB/downstream latency, channel timeouts, redeliveries, DLQ, alarms.

## 16. Tài liệu tham khảo

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms) — manual acknowledgements, ACK/NACK, delivery tags, publisher confirmations.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch) — `basic.qos` và số delivery chưa được ACK.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers) — consumer lifecycle, ACK timeout, client behavior.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability) — lỗi kết nối, redelivery và bảo đảm giao nhận.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx) — dead-letter khi reject/NACK hoặc TTL/delivery limit.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues) — replication và delivery-limit.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide) — `basic.consume`, `basic.get`, channel và callbacks.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring) — Ready, Unacked, Total, rates và resource alarms.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/) — `AcknowledgeMode.MANUAL`, listener containers, transaction và error handling.

> **Ghi nhớ:** **ACK sau khi nghiệp vụ đã commit** là nguyên tắc then chốt để không xóa message quá sớm. Nhưng khoảng trống giữa **DB commit** và **broker nhận ACK** có thể dẫn đến **redelivery**. Hãy dùng **transaction + idempotency bằng event ID**, ACK đúng channel/tag, retry có kiểm soát, DLQ và giám sát Unacked để đạt xử lý đáng tin cậy trong RabbitMQ.






