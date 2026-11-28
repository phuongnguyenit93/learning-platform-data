# `basic.ack` và phạm vi delivery tag trong một channel

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích **consumer acknowledgement** trong RabbitMQ và phân biệt nó với **publisher confirm**.
- Hiểu `delivery tag` là số định danh delivery **trong phạm vi một AMQP channel**, không phải ID toàn cục của message, queue hay consumer.
- Sử dụng đúng `basic.ack(deliveryTag, multiple)`, nhất là sự khác biệt giữa `multiple=false` và `multiple=true`.
- Phát hiện các lỗi **ack sai channel**, **double ack**, **unknown delivery tag**, ack trước khi commit nghiệp vụ và ack nhiều delivery khi xử lý song song.
- Viết consumer RabbitMQ **Java Client** hoặc **Spring AMQP** có manual acknowledgement, prefetch, xử lý lỗi và shutdown phù hợp.
- Dự đoán redelivery khi connection/channel lỗi và thiết kế idempotency, retry/DLQ, logging, metrics để vận hành tin cậy.

## 1. Vì sao cần xác nhận delivery?

Một publisher tạo sự kiện `commerce.order.created.v1` và gửi đến exchange. RabbitMQ định tuyến vào queue của Billing Service, sau đó **đẩy delivery** đến consumer đã đăng ký bằng `basic.consume`.

Nếu message được giao nhưng Billing Service chết ngay trước lúc ghi hóa đơn, RabbitMQ phải biết liệu delivery đã **hoàn tất** hay chưa. Consumer acknowledgement cho phép ứng dụng thông báo: *“Tôi đã xử lý delivery này đến điểm mà hệ thống có thể loại nó khỏi queue theo hợp đồng xử lý của tôi.”*

```mermaid
sequenceDiagram
    participant P as Order Service
    participant E as Exchange
    participant Q as Billing Queue
    participant C as Billing Consumer
    participant DB as Database
    P->>E: basic.publish(order.created.v1)
    E->>Q: Định tuyến theo binding
    Q-->>C: basic.deliver, deliveryTag=12
    C->>DB: Validate, kiểm tra trùng, commit hóa đơn
    DB-->>C: Commit thành công
    C->>Q: basic.ack(deliveryTag=12, multiple=false)
    Note over Q,C: Delivery số 12 đã được xác nhận trên channel này
```

Ba điểm cần tách bạch:

1. **Publish được broker xác nhận** không có nghĩa consumer đã nhận.
2. **Message đã được giao cho consumer** không có nghĩa xử lý nghiệp vụ đã hoàn thành.
3. **Consumer gửi ACK** không tạo một transaction chung giữa RabbitMQ và database; ứng dụng phải tự đảm bảo thứ tự commit rồi ACK và chống xử lý trùng.

Trong AMQP 0-9-1, một consumer có thể dùng **automatic acknowledgements** hoặc **manual acknowledgements**. Bài này tập trung manual ACK để giải thích chính xác `basic.ack` và `delivery tag`.

## 2. `basic.ack` là gì?

Trong chế độ manual acknowledgement, broker gửi delivery nhưng **chưa coi delivery được xử lý xong**. Client xác nhận bằng phương thức AMQP:

```text
basic.ack(delivery-tag, multiple)
```

RabbitMQ Java Client biểu diễn:

```java
channel.basicAck(deliveryTag, false);
```

| Thành phần | Ý nghĩa |
|---|---|
| `channel` | Chính AMQP channel đã nhận delivery |
| `deliveryTag` | Mã delivery do **broker cấp trên channel đó** |
| `multiple=false` | Chỉ ACK delivery có tag bằng `deliveryTag` |
| `multiple=true` | ACK **các delivery outstanding có tag không vượt quá** `deliveryTag` trên cùng channel |

ACK ở đây là **khẳng định của consumer**, không phải RabbitMQ tự xác minh rằng database đã commit hay email đã được gửi. Hành vi ứng dụng sau khi ghi DB, xử lý HTTP, ghi outbox… phải được thiết kế rõ.

### 2.1. Khi nào một message đang ở trạng thái unacked?

```text
Queue: M1 M2 M3 M4
    │
    ├── deliver M1 (tag=1) ──> consumer xử lý
    ├── deliver M2 (tag=2) ──> consumer xử lý
    └── deliver M3 (tag=3) ──> consumer xử lý

Broker theo dõi: unacked = {1, 2, 3}
Queue còn ready: M4
```

Nếu client gửi `basicAck(2, false)`, chỉ delivery tag 2 được xác nhận:

```text
Trước ACK : {1, 2, 3}
ACK(2,false)
Sau ACK   : {1, 3}
```

Nếu client gửi `basicAck(2, true)` và cả tag 1, 2 còn outstanding:

```text
Trước ACK : {1, 2, 3}
ACK(2,true)
Sau ACK   : {3}
```

**Nhầm lẫn phổ biến:** `multiple=true` **không có nghĩa “ACK mọi delivery cùng message ID”, “ACK tất cả queue” hoặc “ACK mọi consumer”**. Nó chỉ nói đến các delivery tag đã được giao và chưa được ACK **trên một channel**.

### 2.2. ACK không phải một lần lấy message

`basic.consume` là đăng ký consumer để broker gửi delivery; `basic.get` là một lần hỏi queue. Cả hai cách **đều có thể manual ACK** nếu tham số `autoAck` được đặt `false`.

```java
// Pull một message; cần ACK nếu response != null.
GetResponse response =
        channel.basicGet("lab.ack.billing", false);

if (response != null) {
    long tag = response.getEnvelope().getDeliveryTag();
    // Xử lý nghiệp vụ...
    channel.basicAck(tag, false);
}
```

Không phải vì `basic.get` là pull mà message không cần ACK. Điểm quyết định là **acknowledgement mode** của lần nhận delivery.

## 3. Delivery tag có phạm vi **channel**, không phải toàn hệ thống

Đây là quy tắc quan trọng nhất của bài: **delivery tag là số tăng theo chuỗi delivery được broker gửi trên một AMQP channel**.

Nó không phải:

- Message ID toàn hệ thống do publisher gắn.
- Mã của một queue.
- Consumer tag dùng để hủy subscription.
- Correlation ID trong request/reply.
- Offset của RabbitMQ Stream.
- Mã có thể lưu vào database để nhận ra cùng một sự kiện sau redelivery.

### 3.1. Hai channel có thể có cùng số tag

Giả sử cùng một connection tạo **Channel A** và **Channel B**:

| Lần giao | Channel | Queue/consumer | Delivery tag |
|---|---|---|---:|
| A nhận delivery đầu tiên | A | Billing worker 1 | 1 |
| B nhận delivery đầu tiên | B | Billing worker 2 | 1 |
| A nhận delivery tiếp theo | A | Billing worker 1 | 2 |
| B nhận delivery tiếp theo | B | Billing worker 2 | 2 |

Các số `1` và `2` ở hai channel **không chỉ cùng một delivery**. Không thể nhận message trên A rồi gửi:

```java
channelB.basicAck(deliveryTagFromChannelA, false);
```

Nếu Channel B không có delivery outstanding với tag đó, RabbitMQ có thể trả **`PRECONDITION_FAILED - unknown delivery tag`** và đóng Channel B. Nếu B tình cờ có một delivery **khác** cùng số tag, lời gọi còn nguy hiểm hơn: nó có thể ACK **nhầm delivery trên B**, khiến công việc trên B bị coi là đã hoàn tất trước khi xử lý.

**Kết luận:** luôn ACK qua **chính Channel đã nhận delivery**. Không truyền một số `deliveryTag` đơn lẻ qua thread, queue nội bộ hoặc service khác mà không giữ đúng quan hệ với channel sở hữu delivery.

### 3.2. Cùng một channel có thể phục vụ nhiều consumer

Nếu ứng dụng đăng ký **hai consumer trên một Channel A**, các delivery được gửi trên channel đó dùng **chung không gian delivery tag**:

```text
Channel A
  Consumer Billing      nhận tag=21
  Consumer Notification nhận tag=22
  Consumer Billing      nhận tag=23
```

Vì vậy `basicAck(23, true)` trên Channel A có thể ACK **cả ba delivery outstanding** (và những tag thấp hơn còn outstanding trên channel), **không chỉ message của Consumer Billing**. Việc cùng channel hay khác channel **quan trọng hơn tên consumer** khi bàn đến phạm vi ACK.

Trong ứng dụng nhiều service độc lập, thường mỗi nhóm có queue và consumer riêng; Java Client/Spring container nên quản lý channel sao cho không vô tình xác nhận delivery của luồng khác.

### 3.3. So sánh delivery tag với các ID khác

| ID hoặc tag | Ai cấp? | Phạm vi | Dùng để làm gì? |
|---|---|---|---|
| **Delivery tag** | RabbitMQ broker | **Channel** nhận delivery | ACK/NACK/reject delivery |
| **Consumer tag** | Broker hoặc client đề xuất | Subscription trên channel | `basic.cancel`, quan sát consumer |
| **Message ID** | Thường do publisher đặt | Hợp đồng ứng dụng, **không tự bảo đảm duy nhất** | Tracing, deduplication nếu được xác thực |
| **Event ID** | Hệ thống nghiệp vụ | Sự kiện theo hợp đồng | Idempotency giữa những lần gửi/giao |
| **Correlation ID** | Ứng dụng | Một workflow/request | Liên kết log và request/reply |
| **Publisher confirm sequence number** | Broker/channel phía publisher | Channel publish trong confirm mode | Tương quan các publish đã confirm |

Một số trường sử dụng cùng kiểu số nguyên, nhưng **không được hoán đổi ý nghĩa**. Ví dụ ACK do **broker gửi về publisher** trong publisher confirm mode cũng dùng một delivery-tag-like sequence, nhưng đó là **số thứ tự publish trên channel phía publisher**, không phải tag mà Billing consumer dùng ACK message từ queue.

## 4. `multiple=false` và `multiple=true` trong thực tế

### 4.1. `multiple=false`: mặc định an toàn cho xử lý độc lập

Khi từng callback hoàn tất riêng và thứ tự hoàn tất **không chắc giống thứ tự nhận**, dùng:

```java
channel.basicAck(tag, false);
```

Ví dụ ba job được broker giao theo thứ tự tag 7, 8, 9, nhưng job 9 nhẹ nhất hoàn tất trước:

| Thời điểm | Sự kiện | Tag chưa ACK |
|---|---|---|
| T0 | Broker giao 7, 8, 9 | 7, 8, 9 |
| T1 | Job 9 hoàn tất → `basicAck(9,false)` | 7, 8 |
| T2 | Job 7 hoàn tất → `basicAck(7,false)` | 8 |
| T3 | Job 8 hoàn tất → `basicAck(8,false)` | Không còn |

Mỗi ACK chỉ áp dụng cho job đã hoàn tất. Đây là lựa chọn dễ kiểm soát nhất trong đa số worker.

### 4.2. `multiple=true`: ACK tích lũy, chỉ khi biết các job trước đã xong

```java
channel.basicAck(tag, true);
```

Giả sử tag 7, 8, 9 đều đã được xử lý và commit. Thay vì ba lệnh, ứng dụng có thể dùng `basicAck(9,true)` để ACK mọi delivery outstanding có tag đến 9.

**Điều kiện bắt buộc:** các delivery outstanding trước tag 9 mà lệnh sẽ bao phủ **đều đã đạt trạng thái có thể ACK**. Nếu tag 7 còn đang ghi DB, `basicAck(9,true)` có thể khiến broker coi tag 7 đã hoàn tất trước khi transaction commit.

### 4.3. Ví dụ sai nghiêm trọng khi xử lý song song

```text
T0: Broker giao A(tag=41), B(tag=42) cùng channel
T1: Worker B xong trước
T2: Worker B gọi basicAck(42, true)
T3: Broker đánh dấu hoàn tất A(tag=41) và B(tag=42)
T4: Worker A crash khi chưa commit dữ liệu
Kết quả: A đã bị ACK sớm, không còn được redeliver theo delivery này
```

**Cách sửa:** Worker B dùng `basicAck(42,false)`; Worker A chỉ ACK tag 41 sau khi đã commit. Hoặc thiết kế điều phối ACK theo thứ tự liên tục nếu thực sự cần batch ACK. Không dùng `multiple=true` để “tiết kiệm một vài lệnh” khi chưa hiểu chính xác trạng thái mọi delivery.

### 4.4. Trường hợp deliveryTag=0 với `multiple=true`

Trong AMQP 0-9-1, `deliveryTag=0` kết hợp với `multiple=true` có ý nghĩa đặc biệt: ACK **mọi delivery outstanding trên channel**. Đây là thao tác bao quát, **không phải ACK “tag số 0”**.

Không sử dụng tùy tiện trong worker có nhiều message in-flight hoặc nhiều consumer trên một channel. Chỉ cân nhắc khi hệ thống đã xác minh **mọi delivery outstanding trên channel đều hoàn tất**, và đã kiểm thử hành vi với thư viện/broker được dùng.

## 5. ACK đặt trước hay sau transaction?

Trong một consumer lập hóa đơn:

```text
1. basic.deliver(eventId=evt-1001, tag=18)
2. Parse JSON, validate schema/totalVnd
3. Kiểm tra eventId đã xử lý chưa
4. Begin DB transaction
5. Tạo hóa đơn + lưu processed_event
6. Commit DB
7. basic.ack(tag=18, multiple=false)
```

**Chỉ ACK sau khi commit thành công** hoặc sau khi đã xác định chắc chắn event thuộc trường hợp có thể bỏ qua (ví dụ đã xử lý và xác minh bằng trạng thái nghiệp vụ).

### 5.1. Mất kết nối ở khoảng commit → ACK

```mermaid
sequenceDiagram
    participant Q as RabbitMQ
    participant C as Billing Consumer
    participant DB as Billing Database
    Q-->>C: Delivery tag=18, eventId=evt-1001
    C->>DB: Commit invoice + processed_event
    DB-->>C: OK
    C--xQ: basic.ack(tag=18) không tới do mất kết nối
    Note over Q: Message vẫn có thể chưa được ACK
    Q-->>C: Redelivery cùng eventId, tag mới
    C->>DB: Kiểm tra processed_event
    DB-->>C: Đã commit trước đó
    C->>Q: ACK delivery mới, không lập lại hóa đơn
```

**Delivery tag có thể thay đổi khi redelivery**, kể cả khi body và `eventId` vẫn giống nhau. Vì vậy không sử dụng delivery tag để chống trùng trong database.

### 5.2. Idempotency bằng khóa nghiệp vụ

Một cách triển khai với PostgreSQL:

```sql
CREATE TABLE processed_events (
    consumer_group TEXT NOT NULL,
    event_id TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_group, event_id)
);

CREATE TABLE invoices (
    invoice_id BIGSERIAL PRIMARY KEY,
    order_id TEXT NOT NULL UNIQUE,
    total_vnd BIGINT NOT NULL CHECK (total_vnd >= 0)
);
```

Trong cùng transaction: insert dấu `(billing, eventId)` (với cơ chế unique constraint), nếu mới thì insert hóa đơn; commit cả hai. Nếu trùng event, không tạo tác dụng phụ nữa rồi ACK delivery mới. Nếu lỗi trước commit, rollback cả dấu processed và hóa đơn, **không ACK sớm**.

Một unique key trên `order_id` cũng bảo vệ tình huống **hai event ID khác nhau cùng yêu cầu lập hóa đơn cho một đơn hàng**. Nếu dữ liệu của hai event mâu thuẫn, đưa vào luồng điều tra thay vì lặng lẽ cập nhật dữ liệu sai.

**Không thể đạt exactly-once xuyên RabbitMQ + database + dịch vụ HTTP chỉ nhờ `basicAck`.** Các tác dụng phụ bên ngoài (gửi email, thanh toán) cần idempotency key, transactional outbox hoặc đối soát theo thiết kế.

## 6. ACK sai channel, double ACK và `PRECONDITION_FAILED`

RabbitMQ kiểm tra các delivery tag mà một channel đang giữ ở trạng thái **outstanding/unacked**. Những thao tác ACK không hợp lệ có thể khiến broker trả lỗi cấp channel, thường có dạng:

```text
PRECONDITION_FAILED - unknown delivery tag 7
```

Những nguyên nhân thường gặp:

| Lỗi trong code | Vì sao sai? | Rủi ro hoặc triệu chứng |
|---|---|---|
| Nhận trên Channel A, ACK trên Channel B | Tag thuộc channel A | ACK nhầm một delivery B hoặc `unknown delivery tag` |
| Gọi `basicAck(tag,false)` **hai lần** | Tag lần thứ hai không còn outstanding | Có thể đóng channel |
| Consumer đăng ký với `autoAck=true` rồi vẫn `basicAck` | Broker không còn chờ manual ack | Tag không có trong tập unacked |
| ACK một tag chưa từng được giao | Không có delivery tương ứng | `unknown delivery tag` |
| Dùng tag của channel trước khi reconnect sau khi đã mất channel | Tag cũ không thuộc channel/lifecycle mới | ACK sai hoặc không hợp lệ |
| Gọi `basicAck(tag,true)` sau khi các worker hoàn tất không theo thứ tự | ACK cả tag thấp hơn dù job chưa hoàn tất | **Mất khả năng redelivery** cho việc chưa commit |
| Cùng code vừa để container AUTO ack vừa tự ACK trên channel | Có nguy cơ double ack | Channel exception và hành vi lỗi |

### 6.1. Ví dụ double ACK

```java
long tag = delivery.getEnvelope().getDeliveryTag();

channel.basicAck(tag, false);  // Hợp lệ nếu delivery còn unacked
channel.basicAck(tag, false);  // SAI: tag đã được ACK
```

Lần gọi thứ hai có thể gây lỗi protocol. Chỉ vì ứng dụng gọi phương thức mà không thấy exception đồng bộ ngay lúc đó **không bảo đảm broker đã chấp nhận**: AMQP là giao thức bất đồng bộ; broker có thể đóng channel và lỗi xuất hiện qua shutdown listener hoặc lần thao tác tiếp theo.

### 6.2. Vì sao ACK nhầm channel đôi khi còn nguy hiểm hơn một exception?

Giả sử:

```text
Channel A: đang giữ order-101 (tag=5)
Channel B: đang giữ order-202 (tag=5)

Code xử lý order-101 hoàn tất, nhưng gọi:
channelB.basicAck(5, false)
```

Trên Channel B, tag 5 **có thể hoàn toàn hợp lệ** và đại diện cho order-202. Broker sẽ coi delivery của order-202 đã được ACK **dù order-202 chưa được xử lý**. Trong trường hợp đó không nhất thiết có `unknown delivery tag` để cảnh báo.

Đây là lý do phải giữ quan hệ **(channel nhận, delivery tag của lần giao đó)**; truyền số tag đơn lẻ đến một API ack dùng channel khác có thể tạo lỗi dữ liệu khó phát hiện.

### 6.3. Một lỗi ACK có thể ảnh hưởng các delivery khác trên channel

Khi broker đóng channel do lỗi protocol, những delivery **chưa được ACK thành công** trên channel đó có thể được đưa lại vào queue/redeliver theo cơ chế RabbitMQ. Một lỗi double ACK ở một job vì thế có thể khiến các job khác cùng channel bị giao lại, làm tăng duplicate.

Trong chương trình thực, hãy:

1. Ghi lại **channel/consumer context**, delivery tag, event ID và lỗi protocol.
2. Kiểm tra **tất cả đường ACK/NACK**; đặc biệt là error handler, thread pool, retry wrapper và shutdown.
3. Không dùng catch rồi gọi ACK/NACK tiếp trên channel đã bị đóng.
4. Dùng idempotency để tránh xử lý lặp khi broker phát lại các delivery chưa xác nhận.
5. Chỉ khôi phục/re-subscribe sau khi đã sửa nguyên nhân, không tạo vòng reconnect vô hạn để che lỗi lập trình.

## 7. Prefetch và trạng thái unacked liên quan thế nào đến `basic.ack`?

Với manual acknowledgement, **prefetch** (`basic.qos`) đặt giới hạn số delivery được giao mà chưa được xác nhận theo semantics RabbitMQ.

```java
channel.basicQos(3);
channel.basicConsume(
        "lab.ack.billing",
        false,                 // manual ack
        deliveryCallback,
        cancelCallback);
```

Ví dụ consumer có prefetch=3:

```text
RabbitMQ đẩy: tag 1, 2, 3
Outstanding: {1, 2, 3} → đạt giới hạn

Consumer xử lý tag=2 xong → basicAck(2, false)
Outstanding: {1, 3}

RabbitMQ có credit → có thể đẩy tag=4
Outstanding: {1, 3, 4}

Consumer xử lý tag=1 xong → basicAck(1, false)
Outstanding: {3, 4}
```

Đây là lý do một queue có message `ready` nhưng broker không đẩy thêm cho consumer: consumer có thể đã dùng hết **credit do prefetch** vì callback xử lý chậm hoặc **quên ACK**.

### 7.1. Điều cần tránh khi tăng throughput

- **Prefetch quá nhỏ:** ít message in-flight, có thể chưa tận dụng được CPU/I/O.
- **Prefetch quá lớn:** nhiều message nằm unacked tại một consumer; tốn memory, giữ việc trên worker chậm và có thể giảm công bằng khi nhiều worker cạnh tranh.
- **Không ACK:** với prefetch hữu hạn, khi đủ số delivery outstanding, consumer có thể ngừng nhận mới.
- **`basicAck(tag,true)` để “xả credit” nhanh:** chỉ đúng khi mọi tag thấp hơn trong phạm vi ACK đều đã hoàn tất; không được dùng để bỏ qua bước xử lý.

Trong RabbitMQ, `basicQos(n)` thường được áp dụng **theo consumer** cho những đăng ký sau đó, khác cách diễn giải theo channel trong AMQP 0-9-1 nguyên bản. Nếu cùng channel có nhiều consumer, phải hiểu cấu hình QoS và `global` được dùng; nhưng **ACK multiple vẫn theo phạm vi channel**, không trở thành “multiple theo consumer”.

### 7.2. `basic.get` không cùng cơ chế prefetch với push consumer

Với polling `basic.get`, mỗi lần gọi lấy tối đa một delivery; `basic.qos` không giới hạn những lời gọi `basic.get` theo cùng cách nó giới hạn message được đẩy tới consumer `basic.consume`. Tuy vậy, nếu `basicGet(queue,false)` trả delivery thì **vẫn cần ACK/NACK đúng tag trên channel nhận**.

## 8. Khi nào dùng ACK, NACK hoặc reject?

`basicAck` xác nhận **thành công** (hoặc message đã được xử lý an toàn/idempotently). Khi không thể hoàn tất, có những lựa chọn khác:

```java
// Thành công; một delivery.
channel.basicAck(tag, false);

// Thất bại tạm thời; yêu cầu requeue (không có delay tự động).
channel.basicNack(tag, false, true);

// Thất bại vĩnh viễn; không requeue.
channel.basicReject(tag, false);

// NACK một delivery, không requeue.
channel.basicNack(tag, false, false);
```

| Kết quả xử lý | Quyết định thường dùng | Giải thích |
|---|---|---|
| DB transaction đã commit | `basicAck(tag,false)` | Delivery có thể hoàn tất |
| Event ID đã được consumer group xử lý trước | `basicAck(tag,false)` | Không tạo tác dụng phụ lần hai |
| JSON sai cú pháp hoặc schema không hỗ trợ | `basicReject(tag,false)` | Không requeue nóng; cần DLQ/parking theo policy |
| DB tạm mất kết nối | Retry có giới hạn/backoff | Có thể dùng retry queue/scheduler; không nack requeue ngay vô hạn |
| Kết quả thanh toán/HTTP chưa rõ | Kiểm tra trạng thái, idempotency | Không coi timeout là bằng chứng thao tác chưa xảy ra |
| ACK thất bại do mất channel | Để vòng đời/recovery xử lý delivery chưa được xác nhận | **Không** tự ACK lại tag cũ trên channel mới |

Khi message bị `basicReject(..., requeue=false)` hoặc `basicNack(..., requeue=false)`, nó **chỉ** được dead-letter nếu queue và broker được cấu hình DLX/đường định tuyến phù hợp. **`basic.reject` không tự tạo dead-letter queue.**

### 8.1. Không đặt `basicAck` trong catch bao trùm mọi lỗi

Một anti-pattern:

```java
// SAI: catch này có thể bắt cả lỗi trong basicAck.
try {
    processAndCommit(delivery);
    channel.basicAck(tag, false);
} catch (Exception ex) {
    channel.basicReject(tag, false);
}
```

Nếu nghiệp vụ đã commit nhưng `basicAck` ném lỗi do channel đóng hoặc không rõ kết quả, nhánh catch sẽ cố reject **một delivery có thể đã được broker ACK hoặc không còn hợp lệ**.

Tách **lỗi payload/nghiệp vụ** khỏi **lỗi của chính thao tác ACK**:

```java
try {
    processAndCommit(delivery);
} catch (InvalidPayloadException ex) {
    channel.basicReject(tag, false);
    return;
}

// Ngoài catch xử lý nghiệp vụ:
channel.basicAck(tag, false);
```

`processAndCommit` và `InvalidPayloadException` là các thành phần ứng dụng minh họa; khi triển khai phải có chiến lược riêng cho lỗi tạm thời, không chỉ catch lỗi payload.

### 8.2. Tại sao `requeue=true` không phải retry có backoff?

`basicNack(tag,false,true)` yêu cầu đưa message trở lại queue. Broker có thể phân phối lại gần như ngay lập tức, tạo **vòng lặp nóng** nếu code luôn lỗi.

Một retry an toàn hơn thường có:

1. Phân biệt transient/permanent failures.
2. Số lần thử tối đa, delay/backoff/jitter.
3. Retry exchange/queue, TTL/DLX hoặc scheduler phù hợp.
4. Trạng thái publish retry đã xác nhận trước khi ACK message gốc nếu ứng dụng tự republish.
5. Idempotency theo event ID/khóa nghiệp vụ khi message bị gửi lại hoặc redeliver.
6. Parking/DLQ để điều tra khi hết lượt thử.

## 9. Thực hành Java Client: ACK đúng trên channel nhận

Bài lab dùng Java 17+, thư viện `com.rabbitmq:amqp-client` và `com.fasterxml.jackson.core:jackson-databind` (để parse JSON). Môi trường giả định:

- RabbitMQ tại `localhost:5672`.
- Virtual host `rabbitmq_lab`, user `lab_student` được cấp quyền trên tài nguyên tiền tố `lab.`.
- Mật khẩu đặt trong biến môi trường `RABBITMQ_PASSWORD`.
- Exchange `lab.ack.events` kiểu direct, queue `lab.ack.billing`, routing key `order.created`.

Để không xóa hay ghi đè message của bài khác, ví dụ **không purge queue** và không thay policy ngoài phạm vi lab.

### 9.1. Publisher tạo message thử

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;

public class AckLabPublisher {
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

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            channel.exchangeDeclare(
                    "lab.ack.events", BuiltinExchangeType.DIRECT, true);
            channel.queueDeclare(
                    "lab.ack.billing", true, false, false, null);
            channel.queueBind(
                    "lab.ack.billing", "lab.ack.events", "order.created");

            String payload = """
                    {"eventId":"evt-101","orderId":"ord-9001",
                     "schemaVersion":1,"totalVnd":125000}
                    """;
            AMQP.BasicProperties properties =
                    new AMQP.BasicProperties.Builder()
                            .contentType("application/json")
                            .contentEncoding("utf-8")
                            .messageId("evt-101")
                            .deliveryMode(2)
                            .build();

            // Xác nhận từ broker tới PUBLISHER là cơ chế riêng.
            channel.confirmSelect();
            channel.basicPublish(
                    "lab.ack.events", "order.created", true,
                    properties, payload.getBytes(StandardCharsets.UTF_8));
            channel.waitForConfirmsOrDie(5_000);
            System.out.println("Broker confirmed publish evt-101");
        }
    }
}
```

Ở đây publisher dùng confirm mode, nhưng nó **không trực tiếp ACK delivery của Billing**. Nếu muốn kiểm soát message không có route, producer còn phải đăng ký `basic.return` callback và xử lý trả về khi dùng `mandatory=true`. Bài tiếp theo tập trung consumer side, không dùng publisher confirm thay kết quả nghiệp vụ.

### 9.2. Consumer nhận delivery và ACK trên đúng channel

Code sau sử dụng Java Client và Jackson. Để học được cú pháp, consumer xử lý **tối đa một delivery** rồi kết thúc; một service production cần giữ listener chạy dài hạn, có recovery/graceful shutdown và **database-backed idempotency**.

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public class AckLabConsumer {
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

        CountDownLatch finished = new CountDownLatch(1);

        try (Connection connection = factory.newConnection();
             Channel receivingChannel = connection.createChannel()) {

            // Queue phải được Publisher/topology tạo sẵn.
            // Không cần declare lại nếu consumer chỉ có quyền read.
            receivingChannel.basicQos(5);

            DeliverCallback onDelivery = (consumerTag, delivery) -> {
                // Tag gắn với CHÍNH receivingChannel.
                long tag = delivery.getEnvelope().getDeliveryTag();
                OrderEvent event;

                try {
                    event = decodeAndValidate(
                            delivery.getBody(),
                            delivery.getProperties().getContentType());
                } catch (JsonProcessingException
                         | IllegalArgumentException invalidPayload) {
                    System.err.println(
                            "Invalid delivery tag=" + tag
                            + ", reason=" + invalidPayload.getMessage());

                    // Demo: reject và KHÔNG requeue ngay.
                    // Queue phải có DLX nếu muốn giữ message lỗi.
                    try {
                        receivingChannel.basicReject(tag, false);
                    } finally {
                        finished.countDown();
                    }
                    return;
                }

                try {
                    // DEMO: tượng trưng cho nghiệp vụ đã hoàn tất.
                    // Production: ghi DB + idempotency cùng transaction.
                    System.out.printf(
                            "eventId=%s orderId=%s tag=%d redeliver=%s%n",
                            event.eventId(), event.orderId(), tag,
                            delivery.getEnvelope().isRedeliver());

                    // Chỉ ACK đúng delivery hiện tại, đúng channel.
                    receivingChannel.basicAck(tag, false);
                } finally {
                    finished.countDown();
                }
            };

            String consumerTag = receivingChannel.basicConsume(
                    "lab.ack.billing",
                    false, // manual acknowledgement
                    onDelivery,
                    tag -> {
                        System.err.println("Consumer cancelled: " + tag);
                        finished.countDown();
                    }
            );

            System.out.println("Subscribed consumerTag=" + consumerTag);
            finished.await(30, TimeUnit.SECONDS);

            if (receivingChannel.isOpen()) {
                receivingChannel.basicCancel(consumerTag);
            }
        }
    }

    private static OrderEvent decodeAndValidate(
            byte[] body, String contentType) throws JsonProcessingException {
        if (!"application/json".equals(contentType)) {
            throw new IllegalArgumentException("Unexpected contentType");
        }
        if (body.length == 0 || body.length > 64 * 1024) {
            throw new IllegalArgumentException("Invalid body length");
        }

        JsonNode json = MAPPER.readTree(body);
        if (json == null || !json.isObject()
                || !json.path("eventId").isTextual()
                || json.path("eventId").asText().isBlank()
                || !json.path("orderId").isTextual()
                || json.path("orderId").asText().isBlank()
                || !json.path("schemaVersion").isIntegralNumber()
                || !json.path("schemaVersion").canConvertToInt()
                || json.path("schemaVersion").intValue() != 1
                || !json.path("totalVnd").isIntegralNumber()
                || !json.path("totalVnd").canConvertToLong()
                || json.path("totalVnd").longValue() < 0) {
            throw new IllegalArgumentException("Invalid event schema");
        }

        return new OrderEvent(
                json.path("eventId").asText(),
                json.path("orderId").asText(),
                json.path("totalVnd").longValue());
    }
}
```

Đọc code theo trình tự:

1. `receivingChannel` là channel tạo consumer và nhận delivery. **Dùng chính biến này khi ACK**.
2. `basicConsume(queue,false,...)` đăng ký manual ACK. Client trả về **consumer tag**, không phải delivery tag.
3. `onDelivery` nhận `delivery.getEnvelope().getDeliveryTag()` mỗi lần broker giao.
4. JSON được kiểm tra trước khi xử lý; nhánh payload lỗi sử dụng `basicReject(tag,false)`. Nếu queue chưa có DLX, message lỗi có thể bị loại: **chỉ thực hành trên queue lab**.
5. Nhánh xử lý thành công gọi `basicAck(tag,false)` **ngoài catch parse/validation**, tránh bắt nhầm lỗi ACK rồi reject một delivery có thể đã được xác nhận.
6. `CountDownLatch` chỉ nhằm giữ connection mở trong ví dụ. Không đặt timeout 30 giây như điều kiện chấm dứt worker production.

**Điểm giới hạn cố ý:** chương trình chỉ in log thay cho transaction lập hóa đơn. Trong ứng dụng thật, không coi `System.out.printf` là commit nghiệp vụ; cần service có transaction, unique constraint/deduplication và xử lý lỗi tạm thời. Nếu callback không hoàn tất vì channel/ACK lỗi, broker có thể redeliver message chưa được ACK; dấu hiệu cần quan sát là channel shutdown, unacked/redelivery, không chỉ log console.

### 9.3. Quan sát delivery tag và prefetch trong RabbitMQ

Nếu RabbitMQ lab nằm trong container `rabbitmq-lab`:

```powershell
docker exec rabbitmq-lab rabbitmqctl list_queues -p rabbitmq_lab name consumers messages_ready messages_unacknowledged
docker exec rabbitmq-lab rabbitmqctl list_consumers -p rabbitmq_lab
docker exec rabbitmq-lab rabbitmqctl list_channels connection number consumer_count messages_unacknowledged prefetch_count
```

Trong lúc consumer đang chạy, quan sát:

- `messages_ready`: message chưa được giao.
- `messages_unacknowledged`: delivery đang chờ ACK.
- `consumers`: số đăng ký consumer đang hoạt động.
- `list_channels`: số lượng unacked/consumer count theo channel.

Các số liệu có thể thay đổi rất nhanh. Một queue có `messages_ready=0` **không có nghĩa** producer chưa gửi message; consumer có thể đã nhận/ACK. Để quan sát trạng thái unacked, thêm xử lý giả lập chậm **trên vhost lab riêng**, không cố ý làm nghẽn queue sản xuất.

### 9.4. Thực hành an toàn tình huống hai channel

**Không cần gửi ACK sai vào broker đang chứa dữ liệu** để chứng minh lỗi. Chỉ cần chạy hai consumer với **hai channel** và in:

```java
System.out.printf(
        "channel=%s consumer=%s deliveryTag=%d messageId=%s%n",
        channelLabel,
        consumerTag,
        delivery.getEnvelope().getDeliveryTag(),
        delivery.getProperties().getMessageId());
```

Bạn có thể quan sát cả Channel A và Channel B có delivery tag 1, 2… dù message khác nhau. Sau đó kiểm tra code đang gọi ACK **qua channel tương ứng**, không lấy tag của A đưa sang B.

Trong production, đừng dùng `System.identityHashCode(channel)` hay delivery tag như định danh bền vững của job; chúng chỉ phục vụ debug trong vòng đời process/channel. Để liên kết sự kiện xuyên retry, dùng `eventId`/`messageId` theo hợp đồng.

## 10. Spring AMQP: listener `MANUAL` và phạm vi channel

Spring Boot với `spring-boot-starter-amqp` dùng listener container để duy trì consumer. Container quản lý channel; khi chọn `AcknowledgeMode.MANUAL`, method listener có thể nhận `Channel` và gọi `basicAck` bằng delivery tag do message cung cấp.

### 10.1. Cấu hình một queue và listener container

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ManualAckListenerConfig {
    @Bean
    SimpleRabbitListenerContainerFactory manualAckFactory(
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

Lưu ý:

- Đây là `SimpleRabbitListenerContainerFactory`. Nếu ứng dụng dùng **DirectMessageListenerContainer**, cấu hình số consumer/thuộc tính có thể khác.
- Với `MANUAL`, **ứng dụng chịu trách nhiệm xác nhận delivery**. Không để code đồng thời tự ACK và mặc định container AUTO ACK một delivery.
- Nhiều consumer trong cùng queue **chia nhau delivery**, không tự nhân mỗi message lên cho từng instance.
- Prefetch và concurrency ảnh hưởng số message có thể in-flight; **không làm delivery tag trở thành ID chung giữa các channel**.

### 10.2. Phân biệt `AUTO` của Spring với AMQP `autoAck=true`

| Chế độ | Ai quyết định ACK? | Khi nào ACK thường xảy ra? |
|---|---|---|
| Java Client `basicConsume(..., true, ...)` | AMQP no-ack | Message được coi là ack khi giao; không đợi callback |
| Java Client `basicConsume(..., false, ...)` | Ứng dụng gọi `basicAck` | Khi ứng dụng quyết định |
| Spring `AcknowledgeMode.AUTO` | Listener container | Thường sau khi method thành công theo policy |
| Spring `AcknowledgeMode.MANUAL` | Ứng dụng listener | Khi listener gọi ACK/NACK |
| Spring `AcknowledgeMode.NONE` | AMQP no-ack | Không yêu cầu ứng dụng ACK thủ công |

**Spring AUTO không đồng nghĩa với AMQP autoAck=true.** Đừng chuyển chế độ ACK của Spring chỉ vì thấy từ `AUTO` mà không hiểu cách container xác nhận delivery.

### 10.3. Listener manual ACK sau khi service hoàn tất

Ví dụ dưới dùng Jackson và `JdbcTemplate` (cần `spring-jdbc` cùng PostgreSQL driver). Giả sử hai bảng `processed_events` và `invoices` đã được tạo theo DDL ở phần 5. Service giao dịch là **bean riêng** để `@Transactional` có hiệu lực qua Spring proxy:

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

record OrderCreated(String eventId, String orderId, long totalVnd) {}

class InvalidPayloadException extends RuntimeException {
    InvalidPayloadException(String reason) { super(reason); }
    InvalidPayloadException(String reason, Throwable cause) {
        super(reason, cause);
    }
}

@Service
class BillingService {
    private final JdbcTemplate jdbc;

    BillingService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void processAndCommit(OrderCreated event) {
        int inserted = jdbc.update(
                """
                INSERT INTO processed_events (consumer_group, event_id)
                VALUES (?, ?)
                ON CONFLICT (consumer_group, event_id) DO NOTHING
                """,
                "billing", event.eventId());

        if (inserted == 0) {
            // Duplicate đã được nhóm Billing xử lý; không tạo invoice nữa.
            return;
        }
        jdbc.update(
                "INSERT INTO invoices (order_id, total_vnd) VALUES (?, ?)",
                event.orderId(), event.totalVnd());
        // Nếu INSERT invoice thất bại, transaction rollback
        // cả processed_events, không ghi nhận đã xử lý giả.
    }
}

@Component
class BillingAckListener {
    private final ObjectMapper mapper;
    private final BillingService service;

    BillingAckListener(ObjectMapper mapper, BillingService service) {
        this.mapper = mapper;
        this.service = service;
    }

    @RabbitListener(
            queues = "lab.ack.billing",
            containerFactory = "manualAckFactory")
    public void receive(Message message, Channel channel) throws Exception {
        long tag = message.getMessageProperties().getDeliveryTag();

        OrderCreated event;
        try {
            event = parseAndValidate(message);
        } catch (InvalidPayloadException ex) {
            // Chỉ dùng reject không requeue khi có DLX/parking phù hợp.
            channel.basicReject(tag, false);
            return;
        }

        // Bean @Service khác: transaction hoàn tất/commit trước khi return.
        // Khi DB lỗi, không chạy đến basicAck; container error policy
        // phải được cấu hình để tránh requeue nóng hoặc unacked vô hạn.
        service.processAndCommit(event);

        // Tag của CHÍNH delivery, ACK trên CHÍNH channel được truyền vào.
        channel.basicAck(tag, false);
    }

    private OrderCreated parseAndValidate(Message message) {
        var props = message.getMessageProperties();
        if (!"application/json".equals(props.getContentType())
                || !"utf-8".equalsIgnoreCase(props.getContentEncoding())) {
            throw new InvalidPayloadException("Unsupported content format");
        }
        byte[] body = message.getBody();
        if (body.length == 0 || body.length > 64 * 1024) {
            throw new InvalidPayloadException("Invalid body length");
        }

        JsonNode json;
        try {
            json = mapper.readTree(body);
        } catch (JsonProcessingException ex) {
            throw new InvalidPayloadException("Malformed JSON", ex);
        }

        if (json == null || !json.isObject()
                || !json.path("eventId").isTextual()
                || json.path("eventId").asText().isBlank()
                || !json.path("orderId").isTextual()
                || json.path("orderId").asText().isBlank()
                || !json.path("schemaVersion").isIntegralNumber()
                || !json.path("schemaVersion").canConvertToInt()
                || json.path("schemaVersion").intValue() != 1
                || !json.path("totalVnd").isIntegralNumber()
                || !json.path("totalVnd").canConvertToLong()
                || json.path("totalVnd").longValue() < 0) {
            throw new InvalidPayloadException("Invalid event schema");
        }

        return new OrderCreated(
                json.path("eventId").asText(),
                json.path("orderId").asText(),
                json.path("totalVnd").longValue());
    }
}
```

Trong mẫu này, `BillingService.processAndCommit` nằm ở bean khác và có transaction DB. Mỗi event mới chỉ tạo một hóa đơn; duplicate `eventId` được xử lý idempotent, **sau đó cả hai trường hợp mới ACK trên đúng channel**. Cần chuẩn bị PostgreSQL, các unique constraints ở phần 5, Jackson, JDBC driver, transaction manager, topology và phân quyền tương ứng trước khi chạy.

Nhánh payload lỗi có `basicReject(tag,false)` để minh họa xác nhận âm; **nếu queue `lab.ack.billing` chưa cấu hình DLX, message có thể bị loại**. Trong production phải cấu hình DLX/parking và error handler/retry cho lỗi DB tạm thời trước khi áp dụng; đừng dùng đoạn mã đơn lẻ này để xử lý dữ liệu hóa đơn thật.

Nếu service ném exception trước khi method tới `basicAck`, delivery chưa được ACK thủ công. Tùy listener container và cách xử lý exception, channel/consumer có thể được phục hồi hoặc delivery được xử lý theo chính sách; **không được để delivery unacked vô hạn**. Với dữ liệu quan trọng, tách rõ nhánh lỗi vĩnh viễn → DLQ và nhánh lỗi tạm thời → retry có backoff.

### 10.4. Java/Spring không tự sửa lỗi ack sai channel

Spring listener container thường gắn một consumer với channel của nó. Tuy nhiên, nếu bạn lấy delivery tag, truyền sang thread khác rồi ACK qua một channel lấy từ `RabbitTemplate` hoặc connection factory khác, **vẫn sai**.

**Quy tắc:** dùng `Channel` được cung cấp trong listener invocation nhận message (hoặc để container AUTO ACK), không tạo channel mới chỉ để gọi `basicAck` với tag của delivery cũ.

### 10.5. Cấu hình connection cho bài lab

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: rabbitmq_lab
    username: lab_student
    password: ${RABBITMQ_PASSWORD}
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 10
```

Chỉ dùng `lab_student` trên vhost đã được cấp quyền cho lab; trong sản xuất mỗi ứng dụng nên dùng credential riêng với quyền `read` trên đúng queue cần consume. Nếu Spring Boot chạy trong container khác, `localhost` là container ứng dụng, không nhất thiết là broker RabbitMQ.

**Không cấu hình cả `manualAckFactory` và YAML này với các giá trị mâu thuẫn** mà không kiểm tra factory nào được `@RabbitListener` sử dụng. Factory được chỉ định trực tiếp trên annotation quyết định cách quản lý subscription/ACK của listener đó.

## 11. Redelivery, channel đóng và automatic recovery

Khi consumer đã nhận một delivery nhưng **chưa được ACK**, RabbitMQ có thể phân phối lại message nếu channel hoặc connection của consumer đóng. Trong các tình huống khác, consumer cũng có thể chủ động `basicNack(...,requeue=true)` để yêu cầu redelivery.

### 11.1. Cùng một message, delivery tag có thể khác

```text
Lần 1:
  Channel A
  messageId=evt-101, deliveryTag=23
  process thành công nhưng channel mất trước ACK

Lần 2:
  Channel B (kết nối phục hồi)
  messageId=evt-101, deliveryTag=4
  redeliver có thể là true
  consumer kiểm tra idempotency rồi ACK(tag=4) trên Channel B
```

Trong lần hai, **không sử dụng tag 23 của Channel A để ACK delivery trên Channel B**. Nếu ID dùng để chống trùng là `evt-101`, consumer có thể nhận ra đây là cùng một sự kiện nghiệp vụ dù delivery tag khác.

**Không nên coi `redeliver` là bằng chứng tuyệt đối về trùng nghiệp vụ:** publisher có thể publish lặp cùng `eventId` dưới hai message mới; lần giao đầu của message thứ hai vẫn có thể mang `redeliver=false`. Cờ này cũng **không phải số lần retry** đáng tin cậy.

### 11.2. Automatic recovery không làm ACK cũ trở nên hợp lệ

RabbitMQ Java Client có automatic connection recovery và topology recovery trong các cấu hình/phiên bản phù hợp:

```java
factory.setAutomaticRecoveryEnabled(true);
factory.setTopologyRecoveryEnabled(true);
factory.setNetworkRecoveryInterval(5_000);
```

Recovery có thể mở lại connection/channel và đăng ký lại consumer, nhưng **không biến database commit và ACK thành một giao dịch**. Các delivery đang in-flight khi sự cố xảy ra có thể redeliver; code phải chấp nhận sự không chắc chắn của kết quả ACK.

Một số phiên bản Java Client có cơ chế xử lý/ánh xạ delivery tag khi channel được tự động phục hồi. Điều đó **không cho phép ứng dụng lưu một tag cũ rồi tự ACK trên channel khác sau reconnect**. Cách an toàn là xử lý **delivery mới với tag mới trong callback mới**, kết hợp event ID để nhận dạng nghiệp vụ.

### 11.3. `basic.cancel` và graceful shutdown

Khi muốn ngừng subscription:

```java
String consumerTag = channel.basicConsume(
        "lab.ack.billing", false,
        onDelivery, onCancel);

// Khi shutdown có kiểm soát:
channel.basicCancel(consumerTag);
```

`basicCancel` hủy đăng ký nhận delivery mới, **không tự ACK tất cả delivery chưa hoàn tất**. Một shutdown có kiểm soát nên dừng nhận mới, chờ xử lý in-flight hoàn tất trong giới hạn, ACK những transaction đã commit, rồi đóng channel/connection. Nếu phải đóng khi còn delivery chưa ACK, broker có thể đưa chúng vào luồng redelivery.

Không nên gọi `basicAck(0,true)` khi shutdown chỉ để “dọn sạch unacked” nếu còn bất kỳ job nào chưa xử lý.

## 12. Thread, channel và ACK khi xử lý song song

Một application Java thường muốn tách nhận message và xử lý công việc:

```text
RabbitMQ callback (Channel A)
    ├── submit job tag=31 → Worker pool 1
    ├── submit job tag=32 → Worker pool 2
    └── submit job tag=33 → Worker pool 3
```

Đây là chỗ dễ mắc hai lỗi:

1. Worker lấy tag 32 nhưng gọi ACK trên **Channel B** được tạo cho mục đích khác.
2. Worker tag 33 hoàn tất trước và gọi `basicAck(33,true)`, khiến tag 31/32 bị ACK sớm dù các worker còn chạy.

### 12.1. Hướng thiết kế an toàn

- **Ưu tiên ACK từng delivery** bằng `basicAck(tag,false)`.
- Duy trì **đúng quan hệ channel–delivery tag**; không chỉ truyền một con số `long` qua tầng xử lý rồi lấy channel bất kỳ để ACK.
- Nếu ack từ nhiều thread, thiết kế một thành phần **điều phối thao tác trên channel nhận** để tránh race và bảo đảm thread safety.
- Đảm bảo số message in-flight phù hợp prefetch, worker pool, DB connection pool và thời gian xử lý.
- Nếu cần batch ACK, chỉ ACK một **prefix liên tục các delivery đã hoàn tất**, không dựa vào tag lớn nhất của job vừa xong khi còn lỗ hổng chưa xử lý.
- Với Spring AMQP, sử dụng concurrency của listener container đúng API thay vì tự chia sẻ channel giữa các thread một cách không kiểm soát.

### 12.2. Ví dụ điều phối ACK theo tiền tố liên tục

Giả sử Channel A nhận các tag 10, 11, 12, 13; worker hoàn tất theo thứ tự 12, 10, 13, 11.

```text
T0: Outstanding {10, 11, 12, 13}
T1: Hoàn tất 12 → chưa thể ACK tích lũy tới 12
T2: Hoàn tất 10 → có thể ACK 10 (nếu chưa ACK)
T3: Hoàn tất 13 → chưa ACK tích lũy tới 13 vì 11 chưa xong
T4: Hoàn tất 11 → lúc này có thể ACK tới 13 theo cách
    phối hợp trạng thái outstanding phù hợp
```

Hãy nhớ: các tag đã được ACK riêng lẻ trước đó không còn outstanding; `multiple=true` xác nhận những delivery **còn outstanding** có tag thấp hơn hoặc bằng mốc. Tuy nhiên việc tự triển khai coordinator phức tạp hơn so với ACK từng job; **đối với nhiều service nghiệp vụ, `multiple=false` thường dễ hiểu và ít rủi ro hơn**.

### 12.3. Một channel cho nhiều consumer khác nhau?

Về kỹ thuật, một channel có thể có nhiều consumer registrations. Nhưng khi thiết kế hai nhóm độc lập (Billing và Notification), dùng **hai queue riêng** để mỗi bên nhận bản sao event. Không nên cố dùng `multiple=true` để ACK theo nhóm consumer trong cùng một channel: `multiple` không biết nhóm nghiệp vụ nào đã xử lý.

## 13. Kiểm tra lỗi ACK theo từng lớp

### 13.1. Bảng chẩn đoán

| Triệu chứng | Nguyên nhân khả dĩ | Điều cần kiểm tra |
|---|---|---|
| `PRECONDITION_FAILED - unknown delivery tag` | ACK sai channel, double ACK, tag không outstanding | Lời gọi `basicAck`, channel nhận, chế độ auto/manual |
| Channel liên tục đóng/mở | ACK sai hoặc exception giao thức khác | Shutdown listener, protocol close reason, logs |
| Message được nhận lại dù DB đã ghi | Mất ACK sau commit, consumer crash | Idempotency DB, event ID, connection lifecycle |
| `messages_unacknowledged` tăng cao | Quên ACK hoặc công việc bị kẹt | Callback, transaction timeouts, prefetch |
| `messages_ready` tăng, consumer vẫn kết nối | Consumer hết credit, xử lý chậm | Unacked, prefetch, DB/API latency |
| Message dường như “mất” sau JVM crash | AMQP `autoAck=true` hoặc ACK trước commit | Kiểm tra ack mode và thứ tự thao tác |
| Một job bị xử lý lại sau lỗi ACK | Broker chưa chắc đã nhận ACK | Chống trùng theo event ID, not delivery tag |
| Worker B kết thúc trước, job A bị mất | `multiple=true` ACK cả tag thấp hơn | Đổi thành ACK đơn lẻ, điều phối batch an toàn |
| Message bị reject nhưng không thấy trong DLQ | Chưa có DLX/đường route hoặc policy sai | Queue arguments, policies, DLX binding, limits |
| Spring listener tự ACK và code cũng ACK | Nhầm `AUTO` với `MANUAL` | Container factory, listener method, logs |
| Nhiều channel có tag=1 | Hoàn toàn bình thường | Phạm vi channel, không phải global |

### 13.2. Các bước điều tra `unknown delivery tag`

1. Xác định **channel nào** bị broker đóng và lỗi `406 PRECONDITION_FAILED` (nếu có).
2. Ghi nhận delivery tag, consumer tag và event ID của callback vừa xử lý.
3. Kiểm tra có **hai nơi gọi ACK** cho cùng delivery không: callback chính, error handler, finally, shutdown hoặc retry wrapper.
4. Xác nhận consumer có dùng `autoAck=false`/Spring MANUAL thật sự không.
5. Tìm đoạn code gọi ACK bằng channel khác hoặc dùng tag cũ sau recovery.
6. Kiểm tra `multiple=true` có bị dùng khi còn job chưa hoàn tất không.
7. Sửa và kiểm thử với nhiều delivery in-flight, **không chỉ một message**.

Không nên che lỗi này bằng catch rồi mở channel mới để gửi lại tag cũ: một channel mới không sở hữu delivery của channel trước.

### 13.3. Quan sát đồng thời broker và database

Trong vận hành, kết hợp:

- RabbitMQ: `messages_ready`, `messages_unacknowledged`, consumer count, ack rate, redelivery rate.
- Application: số callback nhận, latency xử lý, số ACK đã thử, số ACK lỗi, số event bị dedupe.
- Database: transaction latency, rollback rate, unique-constraint violations, số hóa đơn thực tế.
- Cluster: connection churn, channel shutdown, heartbeat, disk/memory alarms, health của quorum queue khi được dùng.

Không log chỉ `deliveryTag` rồi coi đó là khóa truy vết toàn hệ thống. Nên log **`eventId`/`messageId`**, queue, consumer tag, channel context và delivery tag để theo dấu cục bộ. Giữ an toàn cho dữ liệu nhạy cảm trong payload/log/DLQ.

## 14. Ma trận kiểm thử ACK và delivery tag

| ID | Kịch bản | Kết quả đúng |
|---|---|---|
| T1 | Nhận một message, commit rồi `basicAck(tag,false)` | Delivery hoàn tất, unacked giảm |
| T2 | Consumer đọc cùng queue bằng `autoAck=true` | Không gửi manual ACK cho delivery no-ack |
| T3 | Channel A và B đều nhận tag=1 | Hai tag độc lập, ACK trên đúng channel |
| T4 | ACK tag của A trên B khi B không có tag đó | Có thể `unknown delivery tag` và đóng B |
| T5 | ACK tag của A trên B khi B cũng có tag đó | Nguy cơ ACK **nhầm job của B**, không nhất thiết có lỗi |
| T6 | ACK cùng tag hai lần | Có thể `PRECONDITION_FAILED` |
| T7 | Tag 12 hoàn tất trước 10, 11; gọi `basicAck(12,true)` | **Sai**: ACK sớm 10/11 |
| T8 | Tag 12 hoàn tất trước; gọi `basicAck(12,false)` | Chỉ tag 12 được xác nhận |
| T9 | Tag 10–12 đều commit; `basicAck(12,true)` | ACK các delivery outstanding đến 12 |
| T10 | Channel đóng khi tag 10 còn unacked | Message có thể được giao lại, tag mới |
| T11 | DB commit nhưng connection mất trước ACK | Redelivery; dedupe tránh hóa đơn trùng |
| T12 | Prefetch=2, hai delivery chưa ACK | Broker thường chưa push thêm cho consumer đó |
| T13 | Consumer có hai subscription trên cùng channel | Tag chung phạm vi channel, `multiple` không phân nhóm |
| T14 | Spring container AUTO và listener tự `basicAck` | Có nguy cơ ACK trùng, cấu hình sai |
| T15 | Spring MANUAL, transaction commit rồi ACK | Đúng trình tự; DB lỗi phải có policy xử lý |
| T16 | Lỗi schema → reject `requeue=false` | Chỉ vào DLQ khi đã có DLX và binding thích hợp |

Khi kiểm thử các trường hợp sai (T4, T5, T6, T7), hãy **mô phỏng bằng bảng trạng thái hoặc queue riêng hoàn toàn trong lab**, không cố tình ACK nhầm message tài chính đang chờ xử lý. Những lỗi này có thể khiến job bị coi là hoàn tất hoặc channel đóng.

## 15. Bài tập thực hành

### Bài 1 — Phân biệt channel scope

Channel A nhận ba message với tag 1, 2, 3. Channel B nhận hai message với tag 1, 2.

**Câu hỏi:** có thể dùng `channelB.basicAck(2,true)` để xác nhận tag 1 và 2 trên Channel A không?

**Đáp án:** Không. Lệnh chỉ tác động trên Channel B, có thể ACK các delivery 1 và 2 của B.

### Bài 2 — Xác định trạng thái unacked

Channel A giữ outstanding `{5, 6, 7, 8}`. Thực hiện lần lượt:

```text
basicAck(7, false)
basicAck(6, true)
```

**Đáp án:** sau lệnh thứ nhất còn `{5,6,8}`. Sau lệnh thứ hai, ACK mọi outstanding có tag đến 6 nên còn **`{8}`**.

### Bài 3 — Vì sao batch ACK nguy hiểm?

Ba worker xử lý tag 21, 22, 23 trên cùng channel. Worker tag 23 hoàn tất trước, gọi `basicAck(23,true)`. Worker tag 21 bị crash trước commit.

**Câu hỏi:** RabbitMQ có redeliver job 21 do chưa xử lý xong không?

**Đáp án:** Không thể trông chờ vào điều đó: ACK tích lũy đã bao phủ tag 21 nếu nó còn outstanding, nên broker có thể coi job 21 đã hoàn tất. Sửa bằng ACK từng delivery hoặc coordinator chỉ ACK prefix đã hoàn tất.

### Bài 4 — Tìm lỗi từ logs

Giả sử log:

```text
Channel A received eventId=evt-101 deliveryTag=4
Channel B received eventId=evt-202 deliveryTag=4
App sent basicAck(4,false) using Channel B for evt-101
```

**Câu hỏi:** có chắc broker sẽ trả `unknown delivery tag` không?

**Đáp án:** Không. Channel B đang có một delivery hợp lệ mang tag 4, nên lệnh có thể ACK **evt-202** trước khi B xử lý xong. Đây là lỗi nguy hiểm dù broker không trả exception.

### Bài 5 — Commit/ACK và idempotency

Billing ghi hóa đơn cho `evt-101` rồi mất connection trước ACK. Broker giao lại message qua Channel mới với tag 1.

**Câu hỏi:** nên ACK lại tag cũ hay tag mới? Có lập lại hóa đơn không?

**Đáp án:** Dùng **tag mới trên channel nhận lại**. Kiểm tra `eventId`/khóa nghiệp vụ để không lập hóa đơn lần hai, sau đó ACK delivery mới.

### Bài 6 — Spring AUTO và MANUAL

So sánh hai listener cùng xử lý một queue trong hai chương trình lab **tách biệt**:

- Chương trình A dùng Spring `AUTO`, không gọi `channel.basicAck`.
- Chương trình B dùng Spring `MANUAL` và gọi `basicAck(tag,false)` sau transaction.

**Câu hỏi:** vì sao không để cả container AUTO và code cùng ACK?

**Đáp án:** Có thể dẫn đến double ACK hoặc channel error. Chỉ một tầng được giao trách nhiệm xác nhận delivery theo mode đã chọn.

### Bài 7 — Prefetch và nhiều instance

Hai consumer cùng queue, mỗi consumer prefetch=2, xử lý chậm. Publish 12 message.

**Dự đoán:** có thể có tới khoảng 4 delivery outstanding qua hai consumer khi mỗi consumer đã dùng hết credit, các message còn lại ở trạng thái ready cho đến khi có ACK. Kết quả thực tế còn phụ thuộc cơ chế container, queue và việc mỗi consumer đang nhận được bao nhiêu.

## 16. Câu hỏi ôn tập

**Câu 1.** `deliveryTag` có duy nhất trong toàn RabbitMQ cluster không?

**Đáp án:** Không. Delivery tag chỉ có phạm vi **channel**.

**Câu 2.** Có thể ACK message của Channel A bằng Channel B khi tag có cùng số không?

**Đáp án:** Không. Có thể ACK nhầm delivery của B hoặc gặp lỗi `unknown delivery tag`.

**Câu 3.** `basicAck(tag,true)` có nghĩa là gì?

**Đáp án:** ACK mọi delivery outstanding có tag nhỏ hơn hoặc bằng `tag` **trên cùng channel**, không chỉ một message.

**Câu 4.** Khi nào nên dùng `multiple=false`?

**Đáp án:** Khi xác nhận từng delivery riêng, đặc biệt lúc xử lý song song có thể hoàn tất khác thứ tự.

**Câu 5.** Có thể dùng delivery tag làm khóa idempotency trong database không?

**Đáp án:** Không. Cùng event có thể redeliver với tag khác, và các channel khác nhau có thể cùng tag số 1.

**Câu 6.** `basicAck` có bảo đảm database đã commit không?

**Đáp án:** Không. Ứng dụng cần commit trước và chỉ ACK khi đã xử lý đúng.

**Câu 7.** Vì sao một message được giao lại sau khi consumer đã ghi DB thành công?

**Đáp án:** ACK có thể chưa đến broker khi connection/channel gặp lỗi; cần idempotency.

**Câu 8.** Nếu quên ACK trong chế độ manual và prefetch=10, chuyện gì xảy ra?

**Đáp án:** Consumer có thể tích đủ 10 delivery outstanding rồi không nhận thêm cho đến khi có ACK/NACK hoặc thay đổi trạng thái channel.

**Câu 9.** `basicReject(tag,false)` có tự tạo DLQ không?

**Đáp án:** Không. Cần cấu hình DLX, binding, queue nhận và quyền phù hợp.

**Câu 10.** Khi Spring listener sử dụng `AcknowledgeMode.AUTO`, có cần tự gọi `basicAck` không?

**Đáp án:** Thông thường không. Container xác nhận theo chính sách xử lý; muốn tự ACK hãy dùng mode MANUAL được cấu hình đúng.

## 17. Tài liệu tham khảo

Các hành vi phụ thuộc phiên bản RabbitMQ và thư viện nên được đối chiếu với tài liệu chính thức:

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): delivery tags, positive/negative acknowledgements, `multiple`, publisher confirms.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): cách RabbitMQ áp dụng prefetch đối với consumer.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): subscriptions, consumer lifecycle và redelivery.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): `basicConsume`, manual ACK, channel/thread safety và automatic recovery.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): xử lý message reject và dead-letter.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/): listener containers, acknowledgement modes, concurrency và error handling.

## 18. Tổng kết

Trong RabbitMQ, **`basic.ack(deliveryTag,multiple)` xác nhận các delivery được broker giao trên một AMQP channel**. `deliveryTag` là định danh **trong phạm vi channel**, không phải ID toàn cục và không phải khóa chống trùng. Với `multiple=false`, ứng dụng xác nhận một delivery; với `multiple=true`, ACK bao trùm các delivery outstanding có tag không vượt quá mốc đó **trên chính channel**. Dùng ACK tích lũy khi xử lý song song chưa hoàn tất theo thứ tự có thể làm mất cơ hội redelivery của job.

Để bảo đảm dữ liệu nghiệp vụ đúng trong hệ thống RabbitMQ dùng Java hoặc Spring AMQP, hãy **validate → xử lý idempotent → commit → ACK trên đúng channel và đúng delivery tag**; tách lỗi ACK khỏi lỗi nghiệp vụ, không tự reject lại delivery có kết quả ACK chưa rõ. Kết hợp prefetch, retry/dead-letter, publisher confirms, quorum queue khi cần, quyền truy cập tối thiểu, giám sát và kế hoạch phục hồi để consumer có thể hoạt động tin cậy ngay cả khi mất kết nối hoặc nhận lại cùng sự kiện.
