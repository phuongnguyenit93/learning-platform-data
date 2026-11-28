# Thiết kế vòng xử lý nhận, kiểm tra, thực thi và xác nhận

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Thiết kế một **vòng xử lý message hoàn chỉnh** trong RabbitMQ: nhận delivery → kiểm tra dữ liệu → kiểm tra đã xử lý → thực thi nghiệp vụ → xác nhận delivery.
- Hiểu ranh giới của **AMQP consumer acknowledgement** và **transaction nghiệp vụ**; đặt thời điểm `basic.ack` đúng để hạn chế mất công việc.
- Phân biệt **message không hợp lệ**, **sự kiện xử lý trùng**, **lỗi nghiệp vụ vĩnh viễn** và **lỗi hạ tầng tạm thời**; chọn ack, nack, retry hoặc dead-letter phù hợp.
- Xây dựng mẫu Java Client dùng `basic.consume` và Spring AMQP dùng `@RabbitListener` với manual ack, validation, idempotency, error handling và prefetch.
- Xác định các kịch bản lỗi ở ranh giới commit/ack, publish/confirm, network và triển khai lại để **chống trùng, giám sát và phục hồi** một cách có kiểm soát.

## 1. Vì sao chỉ “nhận được message” là chưa đủ?

Trong hệ thống thương mại điện tử, Order Service phát sự kiện `commerce.order.created.v1`. RabbitMQ chuyển message đến queue của Billing Service để lập hóa đơn:

```json
{
  "eventId": "evt-1001",
  "orderId": "ord-9001",
  "schemaVersion": 1,
  "totalVnd": 125000
}
```

Nếu consumer đơn thuần in JSON rồi `ack`, broker sẽ coi message đã hoàn tất trên queue **ngay cả khi hóa đơn chưa được ghi vào database**. Ngược lại, nếu consumer đã ghi hóa đơn thành công nhưng mất kết nối trước `ack`, message có thể được giao lại, dẫn đến nguy cơ **lập hóa đơn hai lần**.

Một vòng xử lý tốt cần giải quyết **cả dữ liệu và trạng thái nghiệp vụ**, không chỉ gọi API nhận:

```mermaid
flowchart TD
    Q[("RabbitMQ queue")] --> A["1. NHẬN delivery"]
    A --> B["2. KIỂM TRA codec, schema, nghiệp vụ"]
    B -->|Không hợp lệ| P["Reject / parking queue / DLQ"]
    B -->|Hợp lệ| C["3. KIỂM TRA eventId đã xử lý?"]
    C -->|Đã xử lý| E["5. ACK đúng delivery"]
    C -->|Chưa xử lý| D["4. THỰC THI + commit + đánh dấu đã xử lý"]
    D -->|Thành công| E
    D -->|Lỗi tạm thời| R["Retry có giới hạn / backoff"]
    R -->|Hết lượt| P
```

**Invariants cần giữ:**

1. **Không ack trước khi công việc bắt buộc hoàn tất** hoặc message đã được xử lý đúng theo chính sách (ví dụ xác định chắc chắn là duplicate).
2. **Không xử lý lại tác dụng phụ một cách mù quáng** khi cùng event bị redeliver hoặc publisher gửi lặp.
3. **Không retry nóng mãi mãi** đối với một message không thể parse hoặc schema không hỗ trợ.
4. **Một kết quả nhận/ack thành công ở broker không thay thế kết quả transaction ở database**.
5. **Mỗi consumer group quản lý trạng thái riêng**: Billing đã xử lý event không có nghĩa Notification cũng đã xử lý event đó.

## 2. Bốn ranh giới cần hiểu rõ

| Ranh giới | Câu hỏi | Cơ chế |
|---|---|---|
| Publisher → broker | Broker đã xác nhận thao tác publish chưa? | Publisher confirms và xử lý unroutable/returns |
| Exchange → queue | Message đã được định tuyến tới queue đúng nhóm chưa? | Exchange, routing key, binding, queue topology |
| Queue → consumer | Consumer đã nhận và có delivery nào chưa ack? | `basic.consume`, `basic.deliver`, prefetch, acknowledgement |
| Consumer → database/dịch vụ ngoài | Công việc nghiệp vụ đã commit/thực thi thành công chưa? | Transaction, idempotency, outbox, timeout và logging |

Các ranh giới này **không phải một transaction toàn hệ thống**. RabbitMQ không tự mở một database transaction, và một lệnh `basicAck` không commit dữ liệu trong MySQL/PostgreSQL.

### 2.1. Timeline lý tưởng

```mermaid
sequenceDiagram
    participant P as Publisher
    participant Q as RabbitMQ
    participant C as Billing Consumer
    participant DB as Billing Database
    P->>Q: basic.publish(eventId=evt-1001)
    Q-->>P: publisher confirm
    Q-->>C: basic.deliver(deliveryTag=42)
    C->>C: Decode + validate schema
    C->>DB: Begin transaction
    C->>DB: INSERT processed_event + invoice
    DB-->>C: Commit thành công
    C->>Q: basic.ack(deliveryTag=42)
    Note over Q,C: Broker hoàn tất delivery của queue Billing
```

**Thứ tự quan trọng là commit nghiệp vụ trước, ack sau**. Nếu ack trước DB commit và DB thất bại, broker có thể đã loại message khỏi queue trong khi công việc chưa hoàn thành.

### 2.2. Timeline có lỗi ở khoảng commit → ack

```mermaid
sequenceDiagram
    participant Q as RabbitMQ
    participant C as Consumer
    participant DB as Database
    Q-->>C: basic.deliver(evt-1001)
    C->>DB: Commit hóa đơn + processed_event
    DB-->>C: Thành công
    C--xQ: Connection mất trước khi ack tới broker
    Note over Q: Delivery chưa được xác nhận
    Q-->>C: Redelivery(evt-1001)
    C->>DB: Kiểm tra processed_event
    DB-->>C: Đã xử lý
    C->>Q: Ack không tạo thêm hóa đơn
```

Đó là lý do **manual ack + idempotency** phải đi cùng nhau. Tăng độ bền của queue (chẳng hạn dùng quorum queue) không tự loại bỏ khoảng rủi ro giữa DB commit và ACK.

## 3. Bước 1 — Nhận delivery có kiểm soát

Trong AMQP 0-9-1, consumer thường đăng ký bằng `basic.consume`, sau đó broker chủ động gửi delivery khi queue có message và consumer còn đủ credit. Với RabbitMQ Java Client:

```java
channel.basicQos(10);

String consumerTag = channel.basicConsume(
        "lab.pipeline.billing",
        false,         // autoAck = false → dùng manual acknowledgement
        deliverCallback,
        cancelCallback
);
```

Các trường cần quan sát:

| Dữ liệu | Nguồn | Mục đích |
|---|---|---|
| `consumerTag` | Subscription | Định danh consumer đang đăng ký, dùng để `basicCancel` |
| `deliveryTag` | Delivery envelope | Dùng `basicAck`/`basicNack` trên **chính channel nhận** |
| `redeliver` | Delivery envelope | Gợi ý delivery đã có lần giao trước; **không phải** bộ đếm retry |
| `exchange` và `routingKey` | Delivery envelope | Truy vết đường publish, đối chiếu contract |
| `messageId`, `contentType`, headers | Message properties | Truy vết và quyết định cách giải mã |
| `body` | `byte[]` | Payload để kiểm tra rồi xử lý |

**Delivery tag không phải message ID.** Nó chỉ có ý nghĩa trên channel nhận message và không phải khóa idempotency lưu trong database.

### 3.1. Prefetch và backpressure

`channel.basicQos(10)` giới hạn số delivery **chưa ack đồng thời** theo semantics RabbitMQ áp dụng cho consumer. Khi đã có 10 delivery outstanding, broker thường tạm ngừng push thêm cho consumer đó cho đến khi có ack/nack làm giải phóng credit.

Điều này giúp tránh consumer “ôm” hàng nghìn message chưa xử lý. Với nhiều consumer trên cùng queue, mỗi consumer chia tải theo khả năng nhận; không có cam kết số message luôn chia đều tuyệt đối.

**Không dùng `autoAck=true` cho công việc cần bảo vệ khi JVM crash**: ở chế độ no-ack, broker coi message đã được xác nhận khi giao mà không chờ ứng dụng xử lý xong. Spring AMQP `acknowledge-mode=AUTO` lại có nghĩa khác: listener container thường ack **sau khi** listener hoàn tất thành công.

### 3.2. Chọn queue theo nhóm nghiệp vụ

Billing, Notification và Analytics muốn nhận cùng một sự kiện phải có **queue riêng cho từng consumer group**, cùng binding vào exchange phù hợp. Để tăng năng lực Billing, có thể chạy **nhiều instance Billing cạnh tranh trên cùng queue Billing**; không tạo một queue riêng cho mỗi pod nếu mục tiêu là chia job chứ không phải fanout.

## 4. Bước 2 — Kiểm tra trước khi thực thi nghiệp vụ

Không nên coi message nhận từ broker là input đã đáng tin. Một publisher lỗi, client cũ hoặc một nguồn gửi không được giới hạn quyền có thể tạo payload sai schema, kích thước quá lớn hoặc chứa dữ liệu nguy hiểm.

**Thứ tự kiểm tra đề xuất:**

1. **Giới hạn kích thước:** độ dài `body` nằm trong ngưỡng đã thỏa thuận; phòng DoS và memory pressure.
2. **Metadata:** `contentType=application/json`, charset/`contentEncoding` hợp đồng; kiểm tra event type/version nếu có.
3. **Codec:** parse JSON UTF-8 an toàn; không deserialize Java native từ input không tin cậy.
4. **Schema:** các trường bắt buộc, kiểu dữ liệu, `schemaVersion` được hỗ trợ, header/body khớp nếu chứa version ở cả hai nơi.
5. **Semantic:** `eventId` và `orderId` hợp lệ, `totalVnd >= 0`, đơn vị tiền tệ/ý nghĩa nghiệp vụ không thay đổi lặng lẽ.
6. **Quyền và ranh giới:** bảo đảm nhóm xử lý thực sự hỗ trợ sự kiện đó và dữ liệu không xâm phạm phân vùng tenant nếu có.

Ví dụ JSON hoàn chỉnh:

```json
{
  "eventId": "evt-1001",
  "eventType": "commerce.order.created.v1",
  "schemaVersion": 1,
  "orderId": "ord-9001",
  "totalVnd": 125000
}
```

### 4.1. JSON hợp lệ chưa chắc đúng hợp đồng

Payload `{"schemaVersion":1,"totalVnd":-1}` parse thành JSON được nhưng thiếu `eventId`, `orderId` và có số tiền không hợp lệ.

Payload `{"eventId":"evt-1001","totalVnd":125000,"schemaVersion":2,...}` không được consumer V1 hiểu đúng nếu contract V2 đã đổi đơn vị hoặc tên trường. **Không chuyển version không hỗ trợ thành V1 chỉ để quá trình parse “chạy được”.**

### 4.2. Chọn chính sách cho validation error

| Lỗi | Có ích khi retry ngay cùng message? | Gợi ý |
|---|---|---|
| JSON sai cú pháp | Thường **không** | Reject/dead-letter/điều tra publisher |
| Thiếu `eventId` bắt buộc | Thường **không** | Park message, sửa hợp đồng/nguồn gửi |
| `schemaVersion` không hỗ trợ | Thường **không** | DLQ hoặc luồng xử lý phiên bản mới |
| Content type không được hỗ trợ | Thường **không** | Reject có kiểm soát |
| Database tạm mất kết nối | Có thể | Retry có giới hạn/backoff |
| Dịch vụ ngoài timeout | Có thể, nhưng kết quả chưa rõ | Dedupe/idempotency và kiểm tra trạng thái trước retry |

**Lỗi cố định không tự hết sau 1.000 lần `basicNack(..., true)`.** Vòng requeue nóng tạo tải và chặn message tốt; cần phân biệt lỗi vĩnh viễn với lỗi tạm thời.

### 4.3. Không log body chứa dữ liệu nhạy cảm bừa bãi

Để điều tra, ưu tiên log có cấu trúc gồm `eventId`, `messageId`, `queue`, `routingKey`, `schemaVersion`, loại lỗi, thời điểm và correlation/tracing ID. Nếu body có thông tin khách hàng hoặc thanh toán, chỉ lưu theo chính sách bảo vệ dữ liệu và phân quyền phù hợp.

## 5. Bước 3 — Kiểm tra idempotency trước khi tạo tác dụng phụ

Trong hệ thống bất đồng bộ, duplicate không phải một tình huống hiếm gặp: publisher có thể gửi lại do chưa nhận confirm; broker có thể redeliver khi consumer mất kết nối trước ACK.

### 5.1. Khóa chống trùng nào nên dùng?

Một hợp đồng có thể dùng:

```text
consumerGroup = billing
eventId       = evt-1001
dedupeKey     = (billing, evt-1001)
```

**Không dùng chung trạng thái `processed(evt-1001)` cho tất cả nhóm dịch vụ** nếu điều đó khiến Billing xử lý xong rồi Notification cũng bị coi là đã xử lý. Mỗi consumer group cần ghi nhận tiến độ của **chính nhóm đó**.

Nếu một đơn hàng chỉ được tạo một hóa đơn, thêm **unique constraint nghiệp vụ** trên `orderId` hoặc invoice reference để chặn hai sự kiện khác ID nhưng cùng yêu cầu tạo hóa đơn.

### 5.2. Ghi nhận dấu đã xử lý và kết quả nghiệp vụ trong cùng transaction

Ví dụ PostgreSQL:

```sql
CREATE TABLE processed_messages (
    consumer_group VARCHAR(80) NOT NULL,
    event_id VARCHAR(120) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_group, event_id)
);

CREATE TABLE invoices (
    invoice_id BIGSERIAL PRIMARY KEY,
    order_id VARCHAR(120) NOT NULL UNIQUE,
    total_vnd BIGINT NOT NULL CHECK (total_vnd >= 0)
);
```

Trong **một database transaction**:

1. Thử insert `(billing, evt-1001)` vào `processed_messages` bằng unique key.
2. Nếu insert **không thành công vì đã tồn tại**, chỉ xác nhận đã xử lý trước đó; không lập hóa đơn lần hai.
3. Nếu insert thành công, ghi hóa đơn với `orderId` và số tiền tương ứng.
4. Commit cả hai. Nếu ghi hóa đơn lỗi, **rollback cả dấu đã xử lý** để không chặn một lần xử lý hợp lệ sau đó.
5. Sau khi transaction đã commit, consumer mới **ack** delivery RabbitMQ.

**Không thực hiện `SELECT exists` riêng rồi `INSERT` ở ngoài transaction** như cách chống trùng duy nhất: hai worker có thể cùng thấy “chưa tồn tại” rồi cùng thực hiện. Unique constraint cộng transaction mới tạo ranh giới đồng thời đủ chặt cho trường hợp này.

### 5.3. Tác vụ ra hệ thống ngoài cần thêm thiết kế

Gửi email, gọi cổng thanh toán hoặc API bên ngoài **không tự nằm trong transaction PostgreSQL**. Nếu email đã gửi mà consumer crash trước khi ghi `processed_messages`, retry có thể gửi lại email.

Các hướng triển khai:

- Dùng **idempotency key** khi API ngoài có hỗ trợ.
- Dùng **transactional outbox**: commit trạng thái nghiệp vụ và thông điệp cần phát trong cùng DB transaction, một publisher riêng phát ra với confirms.
- Ghi trạng thái workflow, đối soát kết quả sau timeout, phân loại tình huống **chưa biết thành công hay thất bại**.
- Với email, có thể dùng khóa nghiệp vụ duy nhất và cơ chế tránh gửi trùng ở tầng notification provider hoặc ứng dụng.

**Không tuyên bố exactly-once xuyên broker, database và HTTP chỉ vì dùng manual ack.** Giới hạn thực tế cần ghi rõ trong hợp đồng.

## 6. Bước 4 — Thực thi và commit trước khi ACK

Sau khi validate và loại trừ duplicate, consumer thực hiện nghiệp vụ trong một **ranh giới giao dịch rõ ràng**:

```text
receive delivery
    |
    v
decode / validate
    |
    v
begin transaction
    |-- thử ghi processed_messages (unique consumer_group, event_id)
    |-- nếu mới: ghi hóa đơn (unique order_id)
    |
commit transaction
    |
    v
basic.ack(deliveryTag)
```

Nếu nghiệp vụ trả về thất bại trước commit, transaction phải rollback. Consumer **chưa ack**, nên còn cơ hội phục hồi công việc thông qua retry/dead-letter tùy chính sách.

| Vị trí xảy ra lỗi | Trạng thái nghiệp vụ có thể có | Quyết định cần thiết |
|---|---|---|
| Trước khi parse xong | Chưa thực thi | Reject/DLQ để điều tra dữ liệu |
| Sau validate, trước transaction | Chưa thực thi | Retry có giới hạn nếu lỗi tạm thời |
| Trong transaction, trước commit | Rollback nếu transaction được thiết kế đúng | Retry theo loại lỗi |
| Sau commit, trước ACK | **Đã commit**, broker chưa chắc biết | Redelivery phải được idempotency xử lý |
| Trong lúc gửi ACK | Kết quả ACK **có thể không rõ** khi connection lỗi | Không tự ghi hóa đơn lần nữa khi redelivery |
| Sau ACK | Broker coi delivery của queue đã hoàn tất | Không có cơ chế “undo ACK” chỉ vì hệ thống downstream bị lỗi về sau |

### 6.1. Nếu phải gọi API ngoài

Giả sử Billing gọi cổng thanh toán và nhận timeout. Timeout **không chứng minh yêu cầu thanh toán chưa thành công**. Không thể retry lệnh thu tiền vô hạn rồi ack ở lần thành công đầu tiên theo góc nhìn client.

Cần dùng **business idempotency key**, truy vấn trạng thái phía nhà cung cấp (nếu hỗ trợ), giới hạn thời gian thử và luồng đối soát. Có thể dùng **outbox** để tách “ghi nhận yêu cầu” và “phát thông điệp gọi dịch vụ khác” thành các bước có trạng thái; consumer chỉ ack khi công việc thuộc **hợp đồng nhận** đã được commit đúng.

### 6.2. Xử lý theo thứ tự nào khi nghiệp vụ là nhiều bước?

Nếu một message yêu cầu cả ghi DB và gửi email:

- Tránh thực hiện email bên trong transaction DB dài mà không có kế hoạch timeout.
- Ưu tiên ghi DB + outbox event/command cần gửi email trong cùng transaction.
- Sau commit, ack message gốc.
- Publisher outbox phát lệnh email với publisher confirms; Notification Service xử lý idempotent ở queue riêng.

Kiến trúc này giúp **thu hẹp vùng atomic** vào database local, thay vì giả vờ broker, database và provider email cùng dùng một giao dịch phân tán.

## 7. Bước 5 — Quyết định ACK, NACK, reject hay chuyển sang DLQ

Khi `autoAck=false`, consumer phải kết thúc vòng đời của từng delivery:

```java
// Xử lý thành công hoặc xác định chắc chắn đã xử lý:
channel.basicAck(tag, false);

// Thất bại tạm thời, requeue ngay (chỉ dùng nếu có kiểm soát):
channel.basicNack(tag, false, true);

// Lỗi cố định hoặc cần đưa sang luồng điều tra:
channel.basicReject(tag, false);

// Tương đương reject một delivery, không requeue:
channel.basicNack(tag, false, false);
```

**Tham số thứ hai của `basicAck` là `multiple`**, không phải requeue. `basicAck(tag, true)` ack mọi delivery outstanding có tag không vượt quá `tag` trên channel đó; nguy hiểm khi xử lý song song hoàn tất khác thứ tự. Dùng `multiple=false` cho từng delivery trừ khi có chiến lược batch ack được kiểm chứng.

`basicNack(tag, false, true)` yêu cầu requeue. Requeue **không tự có delay/backoff**; message có thể được giao lại ngay. `basicReject(tag, false)` không requeue; **dead-letter chỉ xảy ra nếu queue được cấu hình DLX phù hợp**, và DLX có đường định tuyến tương ứng. Nếu không có, message có thể bị loại.

### 7.1. Bảng quyết định

| Kết quả xử lý | ACK/NACK đề xuất | Lý do |
|---|---|---|
| Transaction commit thành công | `basicAck(tag,false)` | Delivery hoàn tất |
| Event ID đã xử lý bởi **cùng consumer group** | `basicAck(tag,false)` | Không cần tạo tác dụng phụ lần hai |
| Body không hợp lệ hoặc version không hỗ trợ | `basicReject(tag,false)` | Parking/DLQ để điều tra, không retry nóng |
| Lỗi hạ tầng tạm thời, đã có retry scheduler an toàn | Chuyển sang nhánh retry rồi xử lý ACK với trạng thái publish đã xác nhận | Tránh vòng requeue ngay |
| Lỗi tạm thời nhưng chưa có retry scheduler | Tùy chính sách: giữ unacked có giới hạn, đóng channel để redelivery, hoặc dead-letter cho xử lý lại | Không có một API ack/nack tự cung cấp backoff |
| Không rõ transaction đã commit hay chưa | Không được suy luận thất bại rồi tạo lại tác dụng phụ | Đối soát và dựa trên idempotency |
| ACK thất bại vì channel đã đóng | Không gửi reject “bù” trên channel khác | Delivery có thể redeliver; xử lý chống trùng |

**Không nên dùng `catch(Exception) { basicReject(tag,false); }` bao trùm cả `basicAck`**. Nếu ACK đã được broker nhận nhưng client thấy IOException, gửi reject lần nữa có thể là double-ack/unknown delivery tag hoặc không thể gửi trên channel đóng. Hãy tách lỗi parse/thực thi khỏi lỗi khi gọi ACK.

### 7.2. Retry có độ trễ và giới hạn

Một lựa chọn kiến trúc là tạo **retry queue** có TTL rồi dead-letter trở lại exchange xử lý, hoặc dùng scheduler/outbox. Cần:

1. Đếm lần thử trong **trạng thái ứng dụng đáng tin**, không chỉ suy luận từ `redeliver=true`.
2. Đặt backoff/jitter và số lần tối đa; khi quá giới hạn chuyển sang parking/DLQ.
3. Nếu consumer **tự republish** message mới vào retry exchange, phải xử lý publisher confirms trước khi ack message gốc; nếu mất kết nối giữa hai bước, vẫn có khả năng gửi trùng.
4. Đảm bảo không tạo vòng DLX vô hạn giữa queue chính và queue retry.
5. Đo retry rate và nguyên nhân, không chỉ đo số message trong DLQ.

Một số queue quorum hỗ trợ **delivery limit** và các cơ chế dead-letter đáng tin cậy hơn tùy phiên bản/cấu hình; chúng hữu ích nhưng **không thay thế chiến lược retry nghiệp vụ**, đặc biệt với lỗi ngoại vi có thời gian khôi phục khác nhau.

## 8. Java Client — ví dụ vòng nhận, validate, xử lý và ACK

Ví dụ dùng Java 17+, `com.rabbitmq:amqp-client` và `com.fasterxml.jackson.core:jackson-databind`. Code chạy trong một RabbitMQ lab với:

- Broker `localhost:5672`, vhost `rabbitmq_lab`, user `lab_student` có quyền trên các tài nguyên tên `lab.*`.
- Biến môi trường `RABBITMQ_PASSWORD` giữ mật khẩu; không hardcode credential.
- Một **direct exchange** dành cho command, queue công việc và một **DLX/DLQ** để giữ message bị reject.

Để tập trung vào vòng ACK, ví dụ ghi kết quả lên console và dùng một `Set` **trong bộ nhớ** để mô phỏng phát hiện duplicate. **Đây không phải idempotency bền vững**: khi process restart hoặc nhiều worker chạy, dấu đã xử lý trong RAM không thể thay database transaction ở phần 5.

### 8.1. Chương trình minh họa có topology và publisher test

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;

import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public class MessageProcessingLoopLab {
    private static final String EXCHANGE = "lab.pipeline.commands";
    private static final String QUEUE = "lab.pipeline.billing";
    private static final String DLX = "lab.pipeline.dlx";
    private static final String DLQ = "lab.pipeline.dlq";
    private static final ObjectMapper MAPPER = new ObjectMapper();

    record OrderEvent(String eventId, String orderId, long totalVnd) {}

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

        // Chỉ dùng trong demo trong một tiến trình.
        Set<String> processedInMemory = ConcurrentHashMap.newKeySet();
        CountDownLatch oneDelivery = new CountDownLatch(1);

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare(EXCHANGE, BuiltinExchangeType.DIRECT, true);
            channel.exchangeDeclare(DLX, BuiltinExchangeType.DIRECT, true);
            channel.queueDeclare(DLQ, true, false, false, null);
            channel.queueBind(DLQ, DLX, "invalid");

            channel.queueDeclare(QUEUE, true, false, false, Map.of(
                    "x-dead-letter-exchange", DLX,
                    "x-dead-letter-routing-key", "invalid"
            ));
            channel.queueBind(QUEUE, EXCHANGE, "order.created");

            // Tạo một message thử trên cùng queue trước khi consume.
            byte[] payload = """
                    {"eventId":"evt-1001","orderId":"ord-9001",
                     "schemaVersion":1,"totalVnd":125000}
                    """.getBytes(StandardCharsets.UTF_8);

            AMQP.BasicProperties props =
                    new AMQP.BasicProperties.Builder()
                            .contentType("application/json")
                            .contentEncoding("utf-8")
                            .messageId("evt-1001")
                            .deliveryMode(2)
                            .build();

            channel.confirmSelect();
            channel.basicPublish(EXCHANGE, "order.created",
                    true, props, payload);
            channel.waitForConfirmsOrDie(5_000);

            channel.basicQos(5);

            DeliverCallback onDelivery = (consumerTag, delivery) -> {
                long tag = delivery.getEnvelope().getDeliveryTag();
                try {
                    OrderEvent event = decodeAndValidate(
                            delivery.getBody(),
                            delivery.getProperties().getContentType());

                    if (processedInMemory.contains(event.eventId())) {
                        System.out.println("Duplicate event: " + event.eventId());
                    } else {
                        // LAB: một tác dụng phụ minh họa, không ghi DB.
                        System.out.printf("Invoice order=%s totalVnd=%d%n",
                                event.orderId(), event.totalVnd());
                        processedInMemory.add(event.eventId());
                    }
                } catch (JsonProcessingException
                         | IllegalArgumentException validationFailure) {
                    System.err.println(
                            "Reject invalid payload: "
                                    + validationFailure.getMessage());
                    // Không requeue; chuyển DLQ nhờ cấu hình ở trên.
                    channel.basicReject(tag, false);
                    oneDelivery.countDown();
                    return;
                }

                // ACK TÁCH KHỎI catch(validation):
                // nếu ACK thất bại, không reject lại một delivery
                // có thể đã được broker xác nhận.
                try {
                    channel.basicAck(tag, false);
                } finally {
                    oneDelivery.countDown();
                }
            };

            String consumerTag = channel.basicConsume(
                    QUEUE, false, onDelivery,
                    tag -> {
                        System.err.println("Consumer cancelled: " + tag);
                        oneDelivery.countDown();
                    });

            // Lab chỉ nhận tối đa một delivery hoặc chờ tới 30 giây.
            oneDelivery.await(30, TimeUnit.SECONDS);
            if (channel.isOpen()) {
                channel.basicCancel(consumerTag);
            }
        }
    }

    private static OrderEvent decodeAndValidate(byte[] body, String contentType)
            throws JsonProcessingException {
        if (!"application/json".equals(contentType)) {
            throw new IllegalArgumentException("Unsupported contentType");
        }
        if (body.length == 0 || body.length > 64 * 1024) {
            throw new IllegalArgumentException("Invalid body size");
        }

        JsonNode json = MAPPER.readTree(body);
        if (json == null || !json.isObject()
                || !json.path("schemaVersion").isIntegralNumber()
                || !json.path("schemaVersion").canConvertToInt()
                || json.path("schemaVersion").intValue() != 1
                || !json.path("eventId").isTextual()
                || json.path("eventId").asText().isBlank()
                || !json.path("orderId").isTextual()
                || json.path("orderId").asText().isBlank()
                || !json.path("totalVnd").isIntegralNumber()
                || !json.path("totalVnd").canConvertToLong()
                || json.path("totalVnd").longValue() < 0) {
            throw new IllegalArgumentException("Invalid order schema");
        }

        return new OrderEvent(
                json.path("eventId").asText(),
                json.path("orderId").asText(),
                json.path("totalVnd").longValue());
    }
}
```

### 8.2. Điều cần quan sát

1. `exchangeDeclare`, `queueDeclare` và `queueBind` tạo đường đi của message; queue có DLX để message bị reject **không bị mất âm thầm** trong lab này.
2. `channel.confirmSelect` kiểm tra **publisher confirm** cho message thử; đây là câu hỏi khác với `basicAck` từ consumer.
3. `basicQos(5)` giới hạn lượng delivery outstanding.
4. `basicConsume(..., false, ...)` chọn manual ack; callback thực hiện **validate → xem đã xử lý → mô phỏng nghiệp vụ → ack**.
5. Nhánh invalid dùng `basicReject(tag,false)`; queue đã có DLX và binding `invalid` tới DLQ.
6. Code tách lỗi `basicAck` khỏi nhánh catch parse/validation để tránh **double-ack/reject**.
7. `CountDownLatch` chỉ giữ chương trình lab hoạt động cho một delivery. Trong hệ thống thực, consumer chạy theo lifecycle service, có shutdown và recovery rõ ràng.

**Hai giới hạn cần nhớ:** (a) dấu `processedInMemory` sẽ mất khi JVM khởi động lại, không an toàn với nhiều instance và không có atomic transaction; (b) trong lab, lệnh publish dùng `mandatory=true` nhưng chưa đăng ký `basic.return` callback. Một hệ thống thực phải xử lý returned messages và trạng thái publish chưa rõ kết quả; bài đang tập trung vào **vòng consumer**.

**Nếu chạy lại với queue còn message cũ**, lần `basicConsume` đầu có thể nhận message đã tồn tại thay vì message vừa publish. Hãy kiểm tra `eventId`, `messages_ready` và không dùng queue production để thử.

### 8.3. Tránh chia sẻ channel tùy tiện giữa các thread

RabbitMQ Java Client không khuyến nghị nhiều thread thao tác tùy tiện trên cùng `Channel`. Ack phải sử dụng **delivery tag trên channel nhận**; nếu chuyển xử lý sang thread pool, cần phối hợp ack/channel ownership. `basicAck(tag,true)` từ những worker hoàn tất khác thứ tự đặc biệt dễ gây double-ack và đóng channel.

Trong ví dụ, callback được client dispatch và ACK trên channel nhận. Để triển khai xử lý song song thực sự, cần giới hạn concurrency, quyết định chiến lược ack và bảo vệ các thao tác trên channel. Với Spring Boot, listener container có các cơ chế concurrency thuận tiện hơn nhưng vẫn cần kiểm soát transaction.

## 9. Spring AMQP — nhận, validate, transaction, ACK

Với Spring Boot và `spring-boot-starter-amqp`, `@RabbitListener` cho phép dùng **listener container** quản lý đăng ký AMQP, prefetch, concurrency và vòng đời consumer. Nếu cần kiểm soát ACK tường minh, cấu hình `AcknowledgeMode.MANUAL` và nhận `Channel` trong method listener.

Ví dụ này dùng:

- Java 17+, Spring Boot/Spring AMQP, Jackson.
- `spring-jdbc` và JDBC driver PostgreSQL để thực thi transaction đơn giản.
- Hai bảng `processed_messages` và `invoices` đã tạo ở phần 5.
- Named direct exchange `lab.pipeline.commands`, queue `lab.pipeline.billing` và DLX `lab.pipeline.dlx`.

**Bốn đoạn mã dưới đây cùng thuộc một ứng dụng Spring Boot**. Mục đích là chỉ ra rõ vị trí transaction và ACK; một hệ thống thực cần bổ sung migration database, metrics, logs, user permissions và quy trình vận hành DLQ.

### 9.1. Khai báo topology cho queue chính và DLQ

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class PipelineTopology {
    @Bean
    Declarables pipelineDeclarations() {
        DirectExchange commands =
                new DirectExchange("lab.pipeline.commands", true, false);
        DirectExchange deadLetters =
                new DirectExchange("lab.pipeline.dlx", true, false);

        Queue jobs = QueueBuilder.durable("lab.pipeline.billing")
                .deadLetterExchange("lab.pipeline.dlx")
                .deadLetterRoutingKey("invalid")
                .build();
        Queue parking = QueueBuilder.durable("lab.pipeline.dlq").build();

        return new Declarables(
                commands, deadLetters, jobs, parking,
                BindingBuilder.bind(jobs).to(commands).with("order.created"),
                BindingBuilder.bind(parking).to(deadLetters).with("invalid")
        );
    }
}
```

**Chú ý:** `deadLetterExchange`/`deadLetterRoutingKey` tạo optional arguments lúc queue được khai báo. Trong production, việc quản lý DLX qua **RabbitMQ policy** có thể linh hoạt hơn; không khai báo lại một queue đã tồn tại với những arguments không tương đương. DLQ chỉ có ý nghĩa khi cấu hình exchange, queue, binding và quyền đầy đủ.

### 9.2. DTO nội bộ và transaction ở bean riêng

Định nghĩa DTO cho contract được hỗ trợ:

```java
record OrderCreated(String eventId, String orderId, long totalVnd) {}
```

Tạo service riêng có `@Transactional` để dấu processed-event và hóa đơn được commit/rollback cùng nhau:

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class BillingTransactionalService {
    private final JdbcTemplate jdbc;

    BillingTransactionalService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void apply(OrderCreated event) {
        // Ví dụ dùng PostgreSQL và PRIMARY KEY
        // (consumer_group, event_id) trên processed_messages.
        int inserted = jdbc.update(
                """
                INSERT INTO processed_messages (consumer_group, event_id)
                VALUES (?, ?)
                ON CONFLICT (consumer_group, event_id) DO NOTHING
                """,
                "billing", event.eventId());

        if (inserted == 0) {
            // Consumer group Billing đã commit event này.
            // Không lập thêm một hóa đơn.
            return;
        }

        // order_id có UNIQUE constraint ở bảng invoices.
        // Nếu dữ liệu mâu thuẫn, exception sẽ rollback
        // cả dấu processed_messages trong transaction này.
        jdbc.update(
                """
                INSERT INTO invoices (order_id, total_vnd)
                VALUES (?, ?)
                """,
                event.orderId(), event.totalVnd());
    }
}
```

**Tại sao tách bean?** Spring `@Transactional` thường có hiệu lực qua proxy khi method được gọi từ **bean khác**. Việc tự gọi method nội bộ `this.apply(...)` trong cùng class có thể bỏ qua proxy nếu không thiết kế đúng.

**Không dùng `ON CONFLICT DO NOTHING` vô điều kiện ở `invoices` để che mọi sai lệch.** Nếu hai sự kiện khác `eventId` lại yêu cầu hai tổng tiền khác nhau cho cùng `orderId`, constraint nghiệp vụ nên phát hiện và tạo nhánh điều tra, không âm thầm ghi dấu “đã xử lý” cho dữ liệu mâu thuẫn.

### 9.3. Listener validate và ACK sau khi service commit

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.dao.DataAccessException;
import org.springframework.stereotype.Component;

@Component
class BillingPipelineListener {
    private final ObjectMapper mapper;
    private final BillingTransactionalService service;

    BillingPipelineListener(ObjectMapper mapper,
                            BillingTransactionalService service) {
        this.mapper = mapper;
        this.service = service;
    }

    @RabbitListener(queues = "lab.pipeline.billing",
                    containerFactory = "manualPipelineFactory")
    public void handle(Message message, Channel channel) throws Exception {
        long tag = message.getMessageProperties().getDeliveryTag();
        OrderCreated event;

        try {
            event = parseAndValidate(message);
        } catch (JsonProcessingException | IllegalArgumentException ex) {
            // Payload cố định không hợp lệ: đưa tới DLQ đã cấu hình.
            channel.basicReject(tag, false);
            return;
        }

        try {
            // Bean khác: @Transactional commit hoặc rollback trước return.
            service.apply(event);
        } catch (DataAccessException ex) {
            // Demo bảo toàn lỗi bằng nhánh DLQ để điều tra và replay.
            // Production: phân loại lỗi tạm thời, dùng retry có backoff.
            channel.basicReject(tag, false);
            return;
        }

        // Thành công hoặc đã xử lý duplicate: chỉ ACK sau commit.
        // Nếu ACK thất bại, để container/lifecycle xử lý sự cố.
        // KHÔNG bắt lỗi ACK rồi reject lại cùng delivery.
        channel.basicAck(tag, false);
    }

    private OrderCreated parseAndValidate(Message message)
            throws JsonProcessingException {
        var props = message.getMessageProperties();
        if (!"application/json".equals(props.getContentType())
                || !"utf-8".equalsIgnoreCase(props.getContentEncoding())) {
            throw new IllegalArgumentException("Unsupported content format");
        }
        byte[] body = message.getBody();
        if (body.length == 0 || body.length > 64 * 1024) {
            throw new IllegalArgumentException("Invalid body size");
        }

        JsonNode json = mapper.readTree(body);
        if (json == null || !json.isObject()
                || !json.path("schemaVersion").isIntegralNumber()
                || !json.path("schemaVersion").canConvertToInt()
                || json.path("schemaVersion").intValue() != 1
                || !json.path("eventId").isTextual()
                || json.path("eventId").asText().isBlank()
                || !json.path("orderId").isTextual()
                || json.path("orderId").asText().isBlank()
                || !json.path("totalVnd").isIntegralNumber()
                || !json.path("totalVnd").canConvertToLong()
                || json.path("totalVnd").longValue() < 0) {
            throw new IllegalArgumentException("Invalid order schema");
        }

        return new OrderCreated(
                json.path("eventId").asText(),
                json.path("orderId").asText(),
                json.path("totalVnd").longValue());
    }
}
```

Luồng thực tế:

1. Spring listener container nhận delivery từ RabbitMQ, gọi `handle`.
2. `parseAndValidate` đảm bảo payload hợp lệ về codec/schema/miền giá trị.
3. `service.apply` **thử ghi dấu processed event và hóa đơn trong cùng DB transaction**.
4. Nếu event đã xử lý, transaction không tạo thêm hóa đơn nhưng vẫn hoàn tất thành công.
5. **Sau khi transaction đã commit**, method gọi `basicAck`.
6. Với lỗi cố định hoặc lỗi DB trong **demo**, message được reject và chuyển sang DLQ khi routing DLX hoạt động; ứng dụng thực phải có chiến lược phân loại lỗi tạm thời và replay có kiểm soát.

**Giới hạn:** đây là mẫu cho một database PostgreSQL. Nếu có thêm bước gọi API ngoài hoặc gửi email, thao tác đó không tự nằm trong transaction JDBC. Dùng outbox/idempotency/đối soát như phần 6.

### 9.4. Cấu hình container ở MANUAL mode

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class PipelineListenerConfig {
    @Bean
    SimpleRabbitListenerContainerFactory manualPipelineFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        factory.setPrefetchCount(10);
        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(4);
        return factory;
    }
}
```

Tại đây `AcknowledgeMode.MANUAL` cho phép listener quyết định ACK/NACK. Nếu dùng Spring container **AUTO** thay vì MANUAL, framework thường ack khi listener thành công hoặc chọn reject/requeue khi listener lỗi theo error handler; **không tự gọi `channel.basicAck` trong một listener AUTO** nếu chưa thiết kế tương thích với cơ chế container.

Mỗi consumer/channel cần quản lý delivery tag đúng phạm vi. Việc tạo **2–4 consumer** ở ví dụ giúp chia tải trên một queue, không tự tạo bản sao sự kiện cho các dịch vụ khác.

### 9.5. Kết nối và publisher tương ứng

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

Với publisher, tạo JSON từ DTO bằng Jackson, gửi vào `lab.pipeline.commands` với key `order.created`, `contentType=application/json`, `contentEncoding=utf-8` và `messageId=eventId`. Khi dùng `RabbitTemplate`, phải cấu hình và **xử lý confirm/returns callback hoặc cơ chế tương đương**; chỉ bật cấu hình YAML không chứng minh mọi message đã được route tới đúng queue.

Đối với consumer, nếu ứng dụng chạy trong container khác RabbitMQ, `localhost` cần được thay bằng hostname broker trên mạng có thể truy cập. Trong production, dùng account/service credentials và quyền `read` tối thiểu cho queue tương ứng thay vì mặc định chia sẻ một user giữa mọi dịch vụ.

### 9.6. Cần kiểm tra gì trước khi coi transaction là đã an toàn?

- Cả hai bảng phải có constraint đã nêu; `processed_messages` có **primary key ghép**, `invoices.order_id` có **UNIQUE**.
- `BillingTransactionalService.apply` phải được gọi qua Spring proxy để `@Transactional` có hiệu lực.
- JDBC driver và transaction manager phải cấu hình đúng datasource.
- Exception phải làm **rollback**, không bị catch và nuốt trong transaction khi thực sự cần rollback.
- Tính nhất quán phải được kiểm thử khi **hai instance** nhận cùng `eventId` hoặc cùng `orderId` khác ID.
- Message cần được ACK **sau khi transaction hoàn tất**, không sau khi chỉ kiểm tra dữ liệu đầu vào.
- Khi transaction không chắc kết quả do connection DB lỗi ở thời điểm commit, cần **đối soát và idempotency**, không giả định nó luôn rollback.

## 10. Xử lý lỗi có kiểm soát và thiết kế DLQ

### 10.1. Cơ chế dead-letter không phải vòng retry tự động

Trong RabbitMQ, queue có thể có **dead-letter exchange (DLX)**. Một message bị `basicReject(..., requeue=false)` hoặc `basicNack(..., requeue=false)` có thể được dead-letter theo cấu hình queue; RabbitMQ **không tự tạo DLQ** chỉ vì consumer ném exception.

Một ví dụ đơn giản:

```mermaid
flowchart LR
    P["Publisher"] --> E{"lab.pipeline.commands"}
    E --> Q[("lab.pipeline.billing")]
    Q --> C["Billing consumer"]
    C -->|"ACK nếu thành công"| Q
    C -->|"reject requeue=false"| DX{"lab.pipeline.dlx"}
    DX -->|"routing key invalid"| DLQ[("lab.pipeline.dlq")]
    DLQ --> I["Điều tra / replay có kiểm soát"]
```

**Đường DLX/DLQ phải được kiểm tra:** exchange có tồn tại, DLQ có binding đúng routing key không, quyền có phù hợp không, queue có quá giới hạn/TTL hoặc bị xóa không. Một message được reject nhưng không thể được dead-letter có thể không tồn tại ở nơi bạn kỳ vọng.

### 10.2. Tách nơi giữ lỗi vĩnh viễn và nơi chờ thử lại

| Nhánh | Mục tiêu | Khi dùng |
|---|---|---|
| **Retry delay** | Thử lại sau khoảng nghỉ khi phụ thuộc tạm thời lỗi | Timeout, mất DB ngắn hạn, API quá tải |
| **Parking/DLQ** | Cô lập và điều tra message chưa thể xử lý | Schema sai, version không hỗ trợ, đã hết lần retry |
| **Manual replay** | Phát lại sau khi sửa code/dữ liệu và kiểm chứng | Dữ liệu đã được điều tra, có người phê duyệt |
| **Discard theo chính sách** | Loại message không còn giá trị/được phép mất | Chỉ khi hợp đồng nghiệp vụ quy định rõ |

Trong một luồng tài chính/hóa đơn, **không dùng discard theo mặc định**. Nếu một lỗi DB nhất thời đi thẳng vào DLQ như mẫu Spring phía trên, cần quy trình replay/điều tra; bài lab dùng cách đó để **không requeue nóng**, chứ không khẳng định DLQ là phương án retry tối ưu.

### 10.3. Khi replay phải chống trùng và giữ provenance

Một message trong DLQ có thể đã tạo ra **một phần hoặc toàn bộ tác dụng phụ** trước lúc ứng dụng gặp lỗi. Trước khi replay:

1. Xem `eventId`, loại lỗi, số lần thử và kết quả nghiệp vụ hiện tại.
2. Sửa dữ liệu/hợp đồng nếu cần; không tùy tiện đổi `eventId` để “qua” bộ lọc chống trùng.
3. Nếu replay thành message mới, bảo toàn **correlation/original event ID** và ghi nhận lịch sử tác nghiệp.
4. Publish có confirms/returns và xử lý trạng thái chưa rõ kết quả.
5. Giám sát transaction, ACK và số message vẫn còn DLQ sau khi thử lại.

**Nếu message chưa được xử lý nhưng bị ghi sai trạng thái đã xử lý,** replay có thể bị bỏ qua. Vì vậy thao tác “đánh dấu đã xử lý” phải đồng transaction với tác dụng phụ nghiệp vụ khi chúng cùng nằm trong DB.

## 11. Song song, thứ tự và vòng đời consumer

### 11.1. Nhiều consumer trên cùng queue

Với hai instance Billing Service trên `lab.pipeline.billing`, RabbitMQ phân phối delivery cho những consumer đang có khả năng nhận. **Hai instance không nhận mỗi bên một bản sao**. Điều này giúp scale throughput nhưng đặt yêu cầu:

- Database có **unique constraints** để chặn xử lý trùng giữa instance.
- Prefetch phù hợp số transaction thực sự xử lý được.
- Không giả định message được **commit theo đúng thứ tự publish** khi có concurrency, retry và redelivery.
- Khi scale out, giám sát DB pool, lock contention và dead-letter rate.

Nếu nghiệp vụ cần giữ thứ tự theo `orderId`, cần thiết kế phân vùng/serialization theo khóa, hoặc dùng cơ chế single active consumer khi phù hợp queue type/requirements. Chỉ gọi `basicConsume` hoặc đặt queue là FIFO **không đủ** để bảo đảm thứ tự **hoàn tất nghiệp vụ** trên nhiều worker.

### 11.2. Graceful shutdown

Một shutdown có kiểm soát nên:

1. Dừng subscription hoặc tạm dừng listener container để ngừng nhận delivery mới.
2. Chờ những transaction đang chạy hoàn tất trong giới hạn vận hành.
3. ACK những delivery đã commit; những delivery chưa commit cần được xử lý theo chính sách, không ack bừa.
4. Đóng channel và connection sau khi công việc đang chạy được giải quyết.
5. Quan sát redelivery nếu broker phải giao lại delivery chưa ack.

`basicCancel(consumerTag)` hủy subscription, **không xóa queue** và không tự commit transaction của những message đang xử lý. JVM bị kill đột ngột có thể khiến broker redeliver các delivery chưa ack.

### 11.3. Channel và delivery tag

Delivery tag chỉ có ý nghĩa trên **channel nhận**. Việc ack sai channel, ack hai lần hoặc dùng `basicAck(tag,true)` khi các worker hoàn tất khác thứ tự có thể gây `PRECONDITION_FAILED` và đóng channel.

**Khuyến nghị:** trong Java Client, điều phối ACK trên channel hợp lệ và tránh chia sẻ `Channel` tùy tiện giữa nhiều thread. Trong Spring AMQP, dùng listener container factory/concurrency theo mẫu được hỗ trợ, đồng thời bảo đảm mode `AUTO` hoặc `MANUAL` nhất quán với code.

### 11.4. Khi consumer bị broker cancel hoặc connection mất

Những nguyên nhân có thể gặp:

- Queue bị xóa hoặc ứng dụng đổi topology giữa lúc consumer đang hoạt động.
- Channel đóng do lỗi protocol/ACK sai tag.
- Connection bị ngắt do mạng, heartbeat timeout hoặc broker restart.
- Consumer không còn credit vì prefetch đã đầy và các delivery bị kẹt unacked.
- Hệ thống phụ thuộc (DB/API) bị treo khiến callback không thể hoàn thành.

Java Client có cancellation callback và connection recovery theo khả năng cấu hình; Spring listener container có lifecycle/recovery riêng. **Recovery kết nối không giải quyết kết quả DB commit chưa rõ** và không thay cho idempotency. Khi dùng Spring, tránh cấu hình recovery chồng chéo nhiều tầng mà không kiểm chứng.

## 12. Quan sát và vận hành vòng xử lý

Một dashboard hữu ích phải phản ánh **cả queue và nghiệp vụ**.

| Chỉ số | Đọc như thế nào? | Gợi ý điều tra |
|---|---|---|
| `messages_ready` | Message còn chờ giao | Consumer count, throughput, binding, backlog |
| `messages_unacknowledged` | Delivery đã giao nhưng chưa ACK | Transaction chậm, callback kẹt, prefetch quá cao |
| `consumers` | Số đăng ký nhận queue đang hoạt động | Connection, deployment, cancellation, permissions |
| Deliver/ack rate | Tốc độ giao và hoàn tất delivery | Lỗi xử lý, concurrency, pool DB |
| Redelivery rate | Delivery đang được phát lại | Mất kết nối, nack/requeue, consumer crash |
| DLQ depth/rate | Message không đi qua nhánh xử lý thành công | Lỗi schema, DB, quota, phiên bản ứng dụng |
| Database transaction latency | Thời gian thực thi nghiệp vụ | Lock contention, DB pool, truy vấn chậm |
| Duplicate detection rate | Tỷ lệ event ID đã xử lý | Retry publish, redelivery, chính sách dedupe |
| Publish confirm/return rate | Chất lượng phát thông điệp ở nguồn | Broker flow control, unroutable, timeout |
| Memory/disk alarms | Broker có thể áp dụng flow control, gây chậm | Capacity planning, queue growth, giới hạn tài nguyên |

Khi không thấy message trong queue, **`messages_ready=0` không chứng minh chưa có message**: consumer có thể đã nhận và ACK rất nhanh. Ngược lại, `messages_unacknowledged` lớn không tự chứng minh đã mất dữ liệu; cần xem thời gian xử lý, timeout và khả năng consumer tiếp tục tiến.

### 12.1. Các lệnh quan sát trong RabbitMQ lab

Giả sử RabbitMQ chạy trong container có tên `rabbitmq-lab` và virtual host `rabbitmq_lab`:

```powershell
docker exec rabbitmq-lab rabbitmqctl list_exchanges -p rabbitmq_lab name type
docker exec rabbitmq-lab rabbitmqctl list_bindings -p rabbitmq_lab source_name destination_name routing_key
docker exec rabbitmq-lab rabbitmqctl list_queues -p rabbitmq_lab name type consumers messages_ready messages_unacknowledged
docker exec rabbitmq-lab rabbitmqctl list_consumers -p rabbitmq_lab
```

Những lệnh này đòi quyền quản trị qua container/broker. Ở môi trường thực, nên dùng tài khoản giám sát hoặc Management API phù hợp; **không cấp tài khoản consumer quyền quản trị toàn hệ thống** chỉ để thu thập metrics.

### 12.2. Tracing và logging có cấu trúc

Một log xử lý hữu ích:

```json
{
  "service": "billing",
  "queue": "lab.pipeline.billing",
  "eventId": "evt-1001",
  "orderId": "ord-9001",
  "schemaVersion": 1,
  "outcome": "processed",
  "durationMs": 27
}
```

Không dùng `deliveryTag` làm định danh toàn cục trong log, vì nó chỉ có phạm vi channel. Có thể ghi delivery tag và consumer tag để debug cục bộ, nhưng **eventId và correlation ID của hợp đồng** mới giúp đối chiếu xuyên publisher/consumer và các lần redelivery.

Đừng log toàn bộ body của message có dữ liệu cá nhân, số thẻ hoặc secret. Nếu cần giữ payload lỗi trong DLQ, cần phân quyền, retention và quy trình truy cập/điều tra.

## 13. Ma trận kiểm thử vòng xử lý

| ID | Điều kiện thử | Kết quả mong đợi |
|---|---|---|
| T1 | JSON V1 hợp lệ, event mới | Một transaction ghi invoice + processed_messages, ACK sau commit |
| T2 | Gửi lại cùng `eventId` | Không lập thêm hóa đơn; ACK vì đã xử lý |
| T3 | Hai worker nhận event có cùng `eventId` do publisher gửi lặp | Unique constraint/transaction chặn tác dụng phụ trùng |
| T4 | Event khác ID nhưng cùng `orderId` đã có hóa đơn | Unique constraint nghiệp vụ phát hiện; điều tra thay vì lặng lẽ ghi đè |
| T5 | Thiếu `orderId` hoặc `totalVnd < 0` | Validation lỗi; không ghi DB; reject/parking theo policy |
| T6 | `schemaVersion=99` | Không parse như V1; không retry ngay vô hạn |
| T7 | DB unavailable trước commit | Không đánh dấu xử lý; retry có giới hạn hoặc vào DLQ để replay |
| T8 | DB commit xong, mất connection trước ACK | Redelivery; kiểm tra dedupe, không tạo thêm hóa đơn |
| T9 | ACK báo lỗi vì channel đóng | Không gửi reject lần hai một cách mù quáng; giám sát recovery |
| T10 | Consumer prefetch nhỏ, nhiều message | Delivery unacked có giới hạn, broker chờ consumer ACK để gửi tiếp |
| T11 | Queue không có DLX nhưng reject `requeue=false` | Có thể mất message; kiểm tra chính sách trước production |
| T12 | DLX có nhưng routing key không khớp DLQ | Message không ở parking như kỳ vọng; bắt lỗi topology |
| T13 | Consumer Spring ở chế độ AUTO | Framework xử lý ACK theo kết quả listener và cấu hình lỗi |
| T14 | Consumer Spring MANUAL | Code gọi ACK/NACK đúng delivery tag và channel, container không ack trùng |
| T15 | Hai consumer cùng queue Billing | Chia delivery, không phải mỗi instance nhận đủ tất cả event |
| T16 | Billing và Notification có queue riêng | Mỗi queue có trạng thái ACK độc lập với nhau |

**Lưu ý môi trường:** để mô phỏng mất kết nối, khởi động lại service hoặc chỉnh policy, chỉ sử dụng **vhost/queue lab cô lập**. Không xóa queue có message quan trọng hoặc dừng broker production để thực hành.

## 14. Bài tập thực hành

### Bài 1 — Vẽ lại đường đi đến ACK

Từ một event `order.created.v1`, hãy vẽ luồng gồm: publisher, topic/direct exchange, Billing queue, listener, validation, transaction, ACK, DLX/DLQ.

**Câu hỏi:** dấu processed-event phải ghi trước hay sau khi lưu invoice? Có được ghi ở transaction riêng không?

**Gợi ý:** thực hiện cả dấu processed-event và invoice trong **cùng DB transaction**, rollback cả hai nếu một bước thất bại; ACK chỉ sau commit.

### Bài 2 — Phân loại lỗi

Cho sáu message/job:

1. Body không parse được JSON.
2. Event V2 đến consumer chỉ hỗ trợ V1.
3. DB mất kết nối 10 giây.
4. Event `evt-1001` đã commit nhưng bị redeliver.
5. Cổng thanh toán timeout sau khi nhận request.
6. `totalVnd=-1`.

**Gợi ý:** (1), (2), (6) là lỗi cố định cần điều tra; (3) thường có thể retry có giới hạn; (4) nên ACK sau kiểm tra dedupe; (5) phải dùng idempotency/đối soát thay vì mặc định kết luận giao dịch chưa chạy.

### Bài 3 — Thử prefetch và concurrency

Tạo 20 message hợp lệ, đặt `prefetch=2` và hai consumer cùng queue, chèn xử lý có độ trễ trong lab. Quan sát `ready`, `unacked` và ack rate. Sau đó tăng `prefetch` lên 10 và giải thích khi nào throughput tăng, khi nào chỉ làm nhiều message in-flight hơn.

### Bài 4 — Replay từ DLQ

Đưa một message sai schema vào DLQ trong môi trường lab. Sau khi sửa consumer hoặc dữ liệu, xây dựng quy trình replay giữ nguyên `eventId`, có publisher confirms và log kết quả. Kiểm tra trường hợp message đã được xử lý trước đó để không tạo hóa đơn trùng.

### Bài 5 — Lỗi giữa DB commit và ACK

Giả lập event đã ghi invoice thành công nhưng ACK bị mất. Cho message được giao lại đến một instance Billing khác, rồi kiểm tra bảng `processed_messages` và hóa đơn.

**Kết quả kỳ vọng:** dấu unique/transaction ngăn ghi tác dụng phụ lần hai và consumer xác nhận delivery an toàn. Không dựa vào cờ `redeliver` làm bộ đếm nghiệp vụ.

### Bài 6 — So sánh Spring AUTO và MANUAL

Dùng hai listener lab riêng để kiểm tra:

- Với Spring `AUTO`, method ném exception và container chọn chính sách reject/requeue.
- Với Spring `MANUAL`, method xác nhận đúng tag **sau** transaction hoặc reject rõ ràng.

**Giải thích:** `AUTO` của Spring là chế độ container tự quyết định ACK dựa trên xử lý, **không phải** AMQP `autoAck=true`; trong MANUAL, ứng dụng phải bảo đảm mọi delivery có kết quả đúng.

## 15. Câu hỏi ôn tập

**Câu 1.** Vì sao không ACK ngay khi vừa nhận JSON?

**Đáp án:** Bởi vì chưa chắc đã validate và commit nghiệp vụ; ACK sớm có thể khiến broker hoàn tất delivery trong khi công việc thất bại.

**Câu 2.** Vì sao DB commit thành công rồi ACK vẫn có nguy cơ redelivery?

**Đáp án:** Connection có thể mất trước khi broker nhận ACK. Consumer phải dùng idempotency để tránh xử lý nghiệp vụ hai lần.

**Câu 3.** RabbitMQ có tự quản lý transaction PostgreSQL cùng `basicAck` không?

**Đáp án:** Không. Đây là hai ranh giới khác nhau, cần thiết kế commit rồi ack và chống trùng.

**Câu 4.** Có thể dùng `deliveryTag` làm khóa chống trùng xuyên service không?

**Đáp án:** Không. Delivery tag chỉ có phạm vi channel; cần event ID/khóa nghiệp vụ ổn định.

**Câu 5.** Tại sao unique constraint tốt hơn `SELECT exists` rồi `INSERT`?

**Đáp án:** Hai worker có thể cùng quan sát “chưa có” và cùng ghi; unique constraint kết hợp transaction xử lý cạnh tranh nguyên tử hơn.

**Câu 6.** `basicReject(tag,false)` có tự tạo DLQ không?

**Đáp án:** Không. Queue phải có cấu hình DLX và đường binding tới DLQ phù hợp; nếu không message có thể bị loại.

**Câu 7.** Có nên requeue ngay một JSON luôn sai?

**Đáp án:** Không. Lỗi cố định không tự hết, dễ tạo vòng lặp nóng; cần parking/điều tra.

**Câu 8.** Nếu Billing đã xử lý `evt-1001`, Notification có được bỏ qua cùng event ID không?

**Đáp án:** Không chỉ vì Billing đã xử lý. Mỗi consumer group có trạng thái idempotency riêng.

**Câu 9.** Manual ACK trong Spring có đồng nghĩa dùng một channel chung cho mọi thread không?

**Đáp án:** Không. Listener container quản lý consumer/channel; ACK phải dùng đúng channel/delivery tag được cung cấp và không chia sẻ tùy tiện giữa thread.

**Câu 10.** Prefetch=10 có nghĩa chỉ có 10 message trong queue?

**Đáp án:** Không. Nó giới hạn delivery outstanding theo phạm vi áp dụng; các message khác vẫn có thể ở trạng thái ready trong queue.

## 16. Tài liệu tham khảo

Đối chiếu các hành vi có thể khác theo phiên bản RabbitMQ, Java Client và Spring:

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ACK, NACK, delivery tags và publisher confirms.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): subscription, consumer lifecycle và delivery.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): cơ chế prefetch theo consumer.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): cách cấu hình DLX và dead-lettering.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): delivery limit và điều kiện độ bền phù hợp.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): basic.consume, channel, recovery và ACK.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/): listener containers, AUTO/MANUAL ack, retries và lỗi.

## 17. Tổng kết

Một vòng xử lý consumer đáng tin cậy cần rõ các bước **nhận → kiểm tra → chống trùng → thực thi/commit → ACK**. RabbitMQ giao delivery và nhận acknowledgement; ứng dụng chịu trách nhiệm **validate body, chọn hợp đồng, kiểm soát transaction và tác dụng phụ nghiệp vụ**. Vì commit DB và ACK không phải giao dịch nguyên tử, consumer phải hỗ trợ idempotency để xử lý an toàn khi redelivery.

Trong hệ thống tích hợp bất đồng bộ bằng RabbitMQ với Java hoặc Spring AMQP, hãy phối hợp **prefetch, concurrency, publisher confirms, consumer acknowledgements, retry có giới hạn, dead-letter queue, quorum queue khi cần, bảo mật và giám sát**. Mục tiêu không phải giả định mọi message chỉ đến đúng một lần, mà là làm cho **mỗi lần nhận và mỗi lần thử lại đều đưa hệ thống về trạng thái nghiệp vụ đúng và kiểm chứng được**.
