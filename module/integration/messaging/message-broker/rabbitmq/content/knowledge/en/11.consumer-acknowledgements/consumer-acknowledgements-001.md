# Consumer acknowledgement xác nhận điều gì và không xác nhận điều gì

Giả sử `Payment Consumer` nhận sự kiện `payment.authorized` từ RabbitMQ, cập nhật đơn hàng rồi gửi lệnh **ack**. Khi nào RabbitMQ được phép bỏ message khỏi queue? Nếu consumer đã ghi database nhưng mất kết nối trước khi ack đến broker, thông điệp có thể được giao lại không? Và nếu consumer ack trước khi xử lý, có bảo đảm nghiệp vụ đã thành công không?

Những câu hỏi này là trọng tâm của **consumer acknowledgement (consumer ack)**: một tín hiệu **consumer gửi về RabbitMQ** để xác nhận **một hoặc nhiều delivery**, không phải chứng thư rằng mọi tác dụng nghiệp vụ đã hoàn tất đúng một lần.

Bài thuộc chương **Xác nhận xử lý** của module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ**. Trong hành trình xây dựng hệ thống nhắn tin bất đồng bộ bằng Java hoặc Spring AMQP, chúng ta sẽ tìm hiểu ack, nack/reject, requeue, redelivery, publisher confirm, retry/dead-letter, quorum queue, giới hạn tải và vận hành một cách có hệ thống. Ví dụ sử dụng RabbitMQ với **AMQP 0-9-1**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phát biểu **chính xác điều consumer ack xác nhận** và những bảo đảm nó **không** cung cấp.
2. Phân biệt **auto acknowledgement** và **manual acknowledgement**, cùng hệ quả khi tiến trình bị crash.
3. Giải thích vai trò của `deliveryTag`, channel, `multiple`, `requeue` và `redelivered`.
4. Phân biệt **consumer ack** với **publisher confirm**, **publisher return** và xác nhận nghiệp vụ.
5. Xây dựng consumer Java/Spring AMQP ack **sau khi xử lý**, tránh ack sai channel, double-ack và vòng lặp retry.
6. Thiết kế cách chống trùng lặp với **idempotency**, giao dịch database và quan sát `messages_unacknowledged`.

## 2. Consumer ack nằm ở đâu trên đường đi của message?

Publisher gửi message **đến exchange**; exchange dùng binding để định tuyến tới queue. Broker sau đó giao message từ queue cho consumer. Trong chế độ **manual ack**, broker giữ delivery ở trạng thái chưa được xác nhận cho đến khi nhận tín hiệu thích hợp hoặc xử lý việc consumer/channel rời đi.

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant B as RabbitMQ broker
    participant Q as Queue
    participant C as Consumer
    participant DB as Database
    P->>B: basic.publish(exchange, routingKey, body)
    B->>Q: Route message qua binding
    B->>C: basic.deliver(deliveryTag=12)
    Note over B,C: Delivery chưa được ack
    C->>DB: Ghi kết quả nghiệp vụ
    DB-->>C: Transaction commit thành công
    C->>B: basic.ack(deliveryTag=12, multiple=false)
    Note over B: Broker xử lý ACK và kết thúc delivery này
~~~

**Ack là lời xác nhận của consumer với broker** rằng delivery được consumer xem là đã xử lý xong và broker có thể giải phóng trách nhiệm giao lại bản message trong queue **cho consumer đó**. Broker không tự kiểm tra transaction database hoặc việc gọi API bên ngoài của consumer.

### Các trạng thái dễ quan sát

| Trạng thái | Diễn giải | Consumer ack có liên quan? |
| --- | --- | --- |
| `messages_ready` | Message còn sẵn để được giao trong queue | Chưa có delivery đang chờ ack |
| `messages_unacknowledged` | Message đã được giao nhưng chưa được broker xác nhận | Có: ack/nack/reject hoặc đóng channel làm trạng thái thay đổi |
| Đã ack | Broker đã xử lý lệnh xác nhận một delivery | Message không còn chờ ở queue đó vì delivery đã được xác nhận |
| Bị requeue | Message được đưa lại trạng thái có thể được giao | Có thể do nack/reject với requeue hoặc mất channel |
| Bị dead-letter | Message bị đưa theo đường DLX nếu thỏa điều kiện và cấu hình | Có thể do nack/reject không requeue, nhưng không phải `basicAck` |

**Lưu ý:** một queue không phải bảng lịch sử lưu mọi lần xử lý. Sau khi ack, message có thể rời queue; muốn audit kết quả nghiệp vụ, ứng dụng phải lưu trạng thái trong hệ thống nghiệp vụ của mình.

## 3. Consumer acknowledgement thực sự xác nhận điều gì?

Với **manual acknowledgement** và một `deliveryTag` hợp lệ, `basicAck(tag, false)` gửi tới RabbitMQ thông điệp:

> Consumer xác nhận delivery có tag này trên channel nhận và broker có thể coi delivery đó là hoàn tất.

Từ góc nhìn broker, khi ACK hợp lệ đã được **broker xử lý**:

- Delivery tương ứng không còn nằm trong danh sách **unacknowledged** của channel.
- Broker không phải giữ delivery đó để **giao lại từ queue ấy** vì thiếu ack.
- Tài nguyên liên quan đến delivery (ví dụ một phần giới hạn prefetch) có thể được giải phóng để giao tiếp message mới.
- Queue có thể xóa message sau khi đã hoàn tất giao/ack theo ngữ nghĩa queue và các bản sao liên quan; không thể dựa vào trạng thái `ready` cũ để lấy lại một message đã ack.

**Đây là cơ chế điều khiển vòng đời delivery.** RabbitMQ tin vào tín hiệu consumer; nó không chạy truy vấn tới database của ứng dụng để xác thực kết quả.

### Điều kiện quan trọng: “consumer gọi ack” khác “broker đã xử lý ack”

`basicAck` trong AMQP 0-9-1 là một **lệnh một chiều** từ consumer đến broker, **không có một consumer-ack confirmation riêng** cho mỗi lệnh ack. Nếu connection đứt ngay sau khi client gọi `basicAck`, consumer có thể **không biết chắc** frame ACK đã đến broker hay chưa.

Vì vậy hãy phân biệt:

~~~text
Ứng dụng gọi channel.basicAck(tag, false)  -> ACK_REQUESTED
Broker nhận và xử lý ACK                 -> DELIVERY_ACKNOWLEDGED
Ứng dụng ghi nhận nghiệp vụ thành công   -> BUSINESS_COMMITTED (bằng chứng riêng)
~~~

Các trạng thái này không phải field RabbitMQ tự công bố cho từng message; đây là mô hình tư duy và cách đặt tên log.

## 4. Consumer ack **không** xác nhận điều gì?

| Nhầm tưởng | Sự thật |
| --- | --- |
| “Ack nghĩa là database đã commit.” | Broker không thể biết DB transaction thành công; consumer phải thực hiện và kiểm chứng trước khi ack. |
| “Ack nghĩa là email/thanh toán đã thực hiện đúng một lần.” | Tác dụng ở hệ thống khác có thể lỗi hoặc bị lặp; cần idempotency và cơ chế giao dịch phù hợp. |
| “Ack là xác nhận trả về publisher.” | Consumer ack đi **consumer → broker**, không phải broker → publisher. |
| “Ack chứng minh message được route đúng queue nghiệp vụ.” | Nếu đã có delivery thì message đã tới **queue đang consume**, không chứng minh đó là đích nghiệp vụ mong muốn trong toàn topology. |
| “Ack giữ message vĩnh viễn.” | Ngược lại: ack cho phép broker kết thúc trách nhiệm với delivery và bỏ message khỏi queue theo ngữ nghĩa xử lý. |
| “Ack bảo đảm exactly-once.” | Không. Cửa sổ lỗi giữa commit nghiệp vụ và ack vẫn có thể gây redelivery. |
| “Ack trên queue A cũng xác nhận bản ở queue B.” | Không. Các queue nhận bản sao riêng có vòng đời consumer acknowledgement độc lập. |
| “Đã ack thì mọi bước downstream đều thành công.” | Nếu consumer chỉ gửi một HTTP request rồi ack, downstream có thể thất bại sau đó; cần hợp đồng kết quả rõ ràng. |
| “Không nhận được lỗi khi gọi ack chứng tỏ broker đã lưu ack.” | Lệnh ACK không có per-ack confirm; mất kết nối có thể tạo trạng thái không chắc chắn. |

**Quy tắc thực hành:** chỉ ack sau khi **điều kiện hoàn tất được định nghĩa rõ** và đã đạt. Ví dụ với consumer ghi database, điều kiện thường là transaction đã commit. Với consumer điều phối một tác vụ bất đồng bộ tiếp theo, điều kiện có thể là **đã lưu bền một công việc chuyển tiếp** chứ không phải công việc cuối đã chạy xong.

## 5. Auto ack và manual ack khác nhau như thế nào?

AMQP 0-9-1 cho consumer chọn phương án acknowledgement khi nhận message:

| Tiêu chí | **Auto acknowledgement** (`autoAck=true`) | **Manual acknowledgement** (`autoAck=false`) |
| --- | --- | --- |
| Khi broker coi delivery đã hoàn tất | Khi giao message theo cơ chế auto-ack; không đợi ứng dụng xử lý | Khi broker xử lý ack do consumer gửi |
| Consumer có gọi `basicAck` không? | **Không** | **Có**, sau khi đạt điều kiện hoàn tất |
| Nếu ứng dụng crash sau khi được giao nhưng trước khi xử lý | Có thể mất công việc vì delivery đã được tự xác nhận | Message chưa ack có thể được đưa lại để giao |
| Số unacked cần quản lý | Không quản lý manual ack cho delivery đó | Có, và chịu ảnh hưởng prefetch/timeout |
| Mức bảo vệ thường mong muốn | Phù hợp việc có thể bỏ qua; gần mô hình **at-most-once delivery** | Phù hợp **at-least-once processing** khi kết hợp lưu trữ/retry/idempotency |
| Rủi ro chính | Mất xử lý nếu consumer thất bại | Xử lý trùng khi broker phải giao lại |

Ví dụ RabbitMQ Java Client:

~~~java
// Auto ack: broker không đợi consumer gọi basicAck.
channel.basicConsume(queueName, true, deliverCallback, cancelCallback);

// Manual ack: consumer phải quyết định ACK/NACK.
channel.basicConsume(queueName, false, deliverCallback, cancelCallback);
~~~

**Không được gọi `basicAck` cho một delivery trong chế độ `autoAck=true`** như thể nó vẫn đang chờ ack. Việc gửi ACK với tag không hợp lệ có thể gây lỗi giao thức và đóng channel.

### Manual ack không tự tạo exactly-once

Manual ack giúp broker **không hoàn tất delivery trước khi consumer chủ động xác nhận**. Nó **không có cơ chế transaction phân tán tự động** giữa RabbitMQ, database, HTTP API hay email. Vì thế manual ack thường là nền tảng cho **at-least-once**, chứ không bảo đảm “mỗi nghiệp vụ chỉ xảy ra một lần”.

## 6. Publisher confirm khác consumer ack

Hai cơ chế đều có từ `ack` nhưng khác nhau hoàn toàn:

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant B as RabbitMQ
    participant C as Consumer
    P->>B: basic.publish
    B-->>P: publisher confirm ACK (nếu bật confirms)
    B->>C: basic.deliver
    C->>C: Xử lý nghiệp vụ
    C->>B: consumer basic.ack
~~~

| Tiêu chí | **Publisher confirm** | **Consumer acknowledgement** |
| --- | --- | --- |
| Chiều tín hiệu | **Broker → Publisher** | **Consumer → Broker** |
| Bật bằng gì? | `channel.confirmSelect()` / Spring publisher confirms | `autoAck=false`, manual acknowledgement / Spring listener ack mode |
| Tập trung vào | Kết quả broker xử lý lần publish | Vòng đời delivery tới consumer |
| Định danh giao thức | Publish sequence number theo publishing channel | Delivery tag theo consuming channel |
| Có nghĩa message đã xử lý nghiệp vụ? | **Không** | **Không tự chứng minh**; chỉ là lời xác nhận của consumer |
| Có nghĩa message chắc chắn route tới queue mong muốn? | Không: publish unroutable vẫn có thể được confirm | Chứng minh đã có delivery tới queue consumer đang đọc, không bảo đảm route đúng kỳ vọng kinh doanh |
| Có thay thế nhau không? | **Không** | **Không** |

Publisher còn có thể dùng `mandatory=true` và **publisher returns** để phát hiện message không có queue đích (trong điều kiện routing phù hợp), hoặc **alternate exchange** để route sang queue dự phòng. Các cơ chế này không quyết định việc consumer có gửi ack sau khi xử lý hay không.

**Ví dụ:** `Order Service` nhận publisher confirm ACK cho `order.created`, nhưng `Notification Service` đang tắt. Message có thể chờ trong queue durable; publisher confirm không thay lời xác nhận của consumer. Ngược lại, một consumer có thể ack message đã nhận từ trước trong lúc publisher gốc không còn kết nối.

## 7. Delivery tag: ACK phải đi đúng channel

Khi broker giao message ở chế độ manual ack, nó cấp một **`deliveryTag`** cho delivery trên **consuming channel**. Tag là số tăng theo ngữ cảnh channel; nó **không phải message ID toàn cục**.

~~~mermaid
flowchart LR
    Q[("orders.created.q")] -->|"tag=1"| A["Consumer A<br/>Channel A"]
    Q -->|"tag=1"| C["Consumer B<br/>Channel B"]
    A -.->|"basicAck(1,false)"| B["RabbitMQ broker<br/>xử lý ACK của channel A"]
    C -.->|"basicAck(1,false)"| D["RabbitMQ broker<br/>xử lý ACK của channel B"]
~~~

Hai channel khác nhau **có thể đều có tag=1** nhưng đó là **hai delivery khác nhau**. Broker phân biệt bằng channel.

~~~java
long tag = delivery.getEnvelope().getDeliveryTag();

// Dùng đúng channel đã giao delivery này:
channel.basicAck(tag, false);
~~~

### `multiple=false` so với `multiple=true`

| Lệnh | Ý nghĩa |
| --- | --- |
| `basicAck(tag, false)` | Ack **một delivery** với tag đó |
| `basicAck(tag, true)` | Ack **mọi delivery chưa ack có tag ≤ tag đó** trên cùng channel |
| `basicNack(tag, false, requeue)` | Nack một delivery, chọn requeue hay không |
| `basicNack(tag, true, requeue)` | Nack nhiều delivery chưa ack có tag tới và gồm tag đó |
| `basicReject(tag, requeue)` | Reject **một** delivery; không có `multiple` |

**Không dùng `multiple=true` chỉ vì muốn tăng tốc** nếu các tác vụ hoàn tất không đúng thứ tự. Ví dụ tag 10 đã xử lý xong nhưng tag 8 vẫn ghi database: `basicAck(10,true)` có thể xác nhận tag 8 **quá sớm**, gây mất tác vụ khi tag 8 lỗi sau đó.

Nếu ack sai channel, ack lặp hoặc dùng tag không còn outstanding, broker có thể đóng channel với lỗi dạng **`PRECONDITION_FAILED - unknown delivery tag`**. Khi channel đóng, những delivery chưa ack khác có thể được requeue và giao lại.

## 8. NACK, reject, requeue và dead-letter không phải ACK thành công

Consumer **không phải lúc nào cũng xử lý thành công**. Có hai hướng từ chối delivery:

- `basicNack(tag, multiple, requeue)`: cho phép nack một hoặc nhiều delivery.
- `basicReject(tag, requeue)`: từ chối **một** delivery.

~~~java
long tag = delivery.getEnvelope().getDeliveryTag();

// THÀNH CÔNG: chọn một trong các phương án khi phù hợp.
channel.basicAck(tag, false);

// LỖI TẠM THỜI: phương án thay thế, yêu cầu broker requeue.
// channel.basicNack(tag, false, true);

// LỖI KHÔNG NÊN REQUEUE: phương án thay thế, có thể dead-letter.
// channel.basicNack(tag, false, false);
// channel.basicReject(tag, false);
~~~

**Các lệnh trên là các phương án thay thế, không được gọi liên tiếp cho cùng một tag.** Khi broker xử lý một lựa chọn, delivery sẽ không còn chờ xác nhận ở trạng thái cũ.

| Hành động | Sau khi broker xử lý | Tác động cần chú ý |
| --- | --- | --- |
| `basicAck(tag,false)` | Delivery được xác nhận và loại khỏi danh sách unacked | Không retry chỉ vì consumer đã báo xong |
| `basicNack(tag,false,true)` | Broker có thể đưa message trở lại queue để giao lại | Có thể sinh **requeue loop** và redelivery |
| `basicReject(tag,true)` | Requeue một delivery | Không có `multiple` |
| `basicNack(tag,false,false)` | Không requeue; có thể chuyển đến DLX nếu có cấu hình phù hợp | Không có DLX hoặc không có route có thể làm message bị loại |
| `basicReject(tag,false)` | Tương tự hướng reject không requeue cho một delivery | Phải có chiến lược DLQ nếu muốn giữ lỗi để điều tra |
| Không ack/nack trong khi channel vẫn mở | Delivery có thể ở trạng thái unacked, chịu timeout/giới hạn | Có thể giữ prefetch và làm consumer ngừng nhận thêm |

### Dead-letter exchange (DLX) khác alternate exchange (AE)

- **DLX** được cấu hình cho **queue**; message đã vào queue có thể bị dead-letter khi consumer reject/nack không requeue, hết TTL hoặc gặp điều kiện khác.
- **AE** được cấu hình cho **exchange**; nó thử định tuyến khi message **chưa có queue đích** ở bước routing.

Không được coi `nack(requeue=false)` là “đã đưa vào DLQ chắc chắn” nếu queue không có DLX/binding hợp lệ hoặc đường dead-lettering không đáp ứng mức tin cậy yêu cầu.

## 9. Điều gì xảy ra khi consumer mất kết nối trước ACK?

Giả sử `Payment Consumer` đang xử lý `eventId=E-1001` với `autoAck=false`:

~~~mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant C1 as Consumer A
    participant DB as Database
    participant C2 as Consumer B
    B->>C1: Deliver E-1001, tag=7
    C1->>DB: Commit payment status
    DB-->>C1: COMMIT OK
    Note over C1,B: Kết nối mất trước ACK tới broker
    B->>C2: Redeliver E-1001, tag=3, redelivered=true
    C2->>DB: Kiểm tra eventId E-1001 đã xử lý
    DB-->>C2: Đã xử lý: bỏ qua tác dụng phụ
    C2->>B: basicAck(tag=3)
~~~

RabbitMQ **có thể giao lại** message chưa ack khi channel/connection consumer đóng; consumer kế tiếp không nhất thiết là instance cũ. Delivery mới có **tag của consuming channel mới**.

**Điểm cốt lõi:** Consumer A có thể đã commit thành công nhưng không kịp ack. Consumer B phải tự nhận biết trùng lặp; `redelivered=true` chỉ là dấu hiệu delivery được giao lại, **không chứng minh nghiệp vụ đã thực hiện**.

### Nếu không ack mà connection vẫn mở?

Message có thể tiếp tục ở trạng thái `unacknowledged`, chiếm khả năng nhận thêm khi đạt giới hạn prefetch. RabbitMQ hỗ trợ **delivery acknowledgement timeout / consumer timeout** trên những cấu hình và phiên bản nhất định: delivery không được ack quá lâu có thể khiến broker đóng channel và requeue các delivery liên quan. Hãy kiểm tra chính sách/phiên bản broker; không giả định một thời hạn cố định cho mọi hệ thống.

## 10. Ba “cửa sổ lỗi” cần hiểu trước khi chọn chỗ ACK

Giả sử mục tiêu của consumer là cập nhật trạng thái đơn hàng trong database.

| Thời điểm lỗi | Nếu dùng manual ack đúng cách | Rủi ro / biện pháp |
| --- | --- | --- |
| **Trước khi xử lý nghiệp vụ** | Chưa ack; broker có thể giao lại sau khi channel đóng | Có thể xử lý sau; tránh bỏ message âm thầm |
| **Trong transaction, trước commit** | Chưa ack; có thể rollback rồi nack/requeue theo chính sách | Dùng transaction DB, retry có giới hạn |
| **Sau commit nhưng trước khi broker nhận ACK** | Broker có thể redeliver message | **Idempotency** để tránh cập nhật hai lần |
| **Sau khi broker xử lý ACK** | Broker không còn trách nhiệm redeliver từ queue đó | Nếu logic thật ra chưa làm xong, message có thể không còn để phục hồi |

### ACK quá sớm: nguy cơ mất nghiệp vụ

~~~text
1. Consumer nhận payment.authorized
2. Consumer gọi basicAck(tag, false)
3. Ứng dụng bắt đầu ghi database
4. Database lỗi / ứng dụng crash

=> Broker đã được yêu cầu kết thúc delivery trước khi công việc thành công.
=> Không có cơ sở mong chờ broker giao lại message đã ack.
~~~

### ACK quá muộn hoặc bị thất lạc: nguy cơ trùng nghiệp vụ

~~~text
1. Consumer nhận payment.authorized
2. Database commit thành công
3. Consumer gửi basicAck nhưng connection hỏng
4. Broker không nhận được ACK
5. Message được giao lại

=> Công việc có thể được thực hiện hai lần nếu thiếu idempotency.
~~~

**Không thể giải quyết cả hai vấn đề chỉ bằng cách dịch thời điểm ACK.** Mẫu phổ biến là **xử lý nghiệp vụ idempotent trong transaction**, rồi ack sau khi transaction commit.

## 11. Idempotency: để redelivery không thành lỗi nghiệp vụ

Với mô hình **at-least-once**, một sự kiện có thể đến consumer nhiều lần dù hệ thống hoạt động đúng thiết kế. Giải pháp là bảo đảm tác dụng nghiệp vụ của cùng một sự kiện được áp dụng **tối đa một lần theo khóa ứng dụng**.

Ví dụ publisher đặt `eventId` ổn định:

~~~json
{
  "eventId": "evt-payment-1001",
  "eventType": "payment.authorized",
  "paymentId": "PAY-1001",
  "orderId": "ORD-1001",
  "amount": 550000
}
~~~

Một bảng idempotency có thể dùng khóa kết hợp giữa tên consumer và `eventId`:

~~~sql
CREATE TABLE processed_message (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(128) NOT NULL,
    processed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

### Mẫu transaction cần giữ nguyên tính nguyên tử

~~~text
BEGIN TRANSACTION
    INSERT processed_message(consumer_name, event_id)
        -- Nếu đã tồn tại: nhận biết duplicate theo unique constraint
    UPDATE orders SET payment_status = 'AUTHORIZED'
        WHERE order_id = :orderId
COMMIT

Sau khi commit thành công:
    basicAck(deliveryTag, false)
~~~

**Bản ghi chống trùng và thay đổi nghiệp vụ nên thuộc cùng một transaction database** khi dùng chung DB. Nếu đặt cờ “đã xử lý” trước rồi cập nhật dữ liệu sau trong một transaction khác, một lỗi giữa chừng có thể khiến sự kiện bị đánh dấu đã xử lý **khi nghiệp vụ chưa hoàn tất**.

Khi duplicate đã được xác nhận chắc chắn (ví dụ unique constraint chỉ ra sự kiện này đã được xử lý và giao dịch gốc đã commit), consumer có thể **ack bản giao lại** mà không áp dụng tác dụng phụ lần nữa.

### Lưu ý với side effect bên ngoài database

Gửi email, gọi dịch vụ thanh toán hoặc gọi HTTP API khác không tự nằm trong transaction của database ứng dụng. Cần cân nhắc:

- **Outbox** để ghi bền công việc phát tiếp trước khi ack.
- **Idempotency key** khi gọi API downstream có hỗ trợ.
- Quy trình **reconciliation/compensation** với tác vụ không thể bảo đảm transaction phân tán.
- Theo dõi trạng thái `PENDING`, `COMPLETED`, `UNKNOWN` riêng cho nghiệp vụ.

Consumer ack chỉ kết thúc delivery của RabbitMQ; nó không biến một chuỗi hệ thống phân tán thành transaction nguyên tử.

## 12. RabbitMQ Java Client: consumer manual ack đầy đủ

Ví dụ dưới đây dùng **RabbitMQ Java Client** (`com.rabbitmq:amqp-client`) với Java 11+, broker tại `localhost:5672`, vhost `ack-lab` đã được tạo. User có quyền tạo exchange/queue/binding và consume trong vhost này. Mã chạy ở môi trường **lab**; `processBusiness` chỉ kiểm tra dữ liệu và in log, **chưa phải transaction idempotent thật**.

Để message lỗi không bị loại bỏ khi `nack(requeue=false)`, ví dụ tạo **DLX fanout + DLQ** riêng.

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;
import com.rabbitmq.client.CancelCallback;
import java.nio.charset.StandardCharsets;
import java.util.Map;

public final class AckLabConsumer {
    private static final String QUEUE = "lab.ack.q";
    private static final String DLX = "lab.ack.dlx";
    private static final String DLQ = "lab.ack.dlq";

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("ack-lab");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare(DLX, "fanout", true);
            channel.queueDeclare(DLQ, true, false, false, null);
            channel.queueBind(DLQ, DLX, "");
            channel.queueDeclare(
                QUEUE, true, false, false,
                Map.of("x-dead-letter-exchange", DLX));
            channel.basicQos(5); // Giới hạn delivery chưa ack.

            DeliverCallback handler = (consumerTag, delivery) -> {
                long tag = delivery.getEnvelope().getDeliveryTag();
                AMQP.BasicProperties props = delivery.getProperties();
                String body = new String(
                    delivery.getBody(), StandardCharsets.UTF_8);

                System.out.printf(
                    "tag=%d redelivered=%s messageId=%s body=%s%n",
                    tag, delivery.getEnvelope().isRedeliver(),
                    props.getMessageId(), body);

                try {
                    processBusiness(body);
                } catch (IllegalArgumentException badMessage) {
                    System.err.println(
                        "Invalid message: " + badMessage.getMessage());
                    // Không requeue; nếu DLX/binding hợp lệ, đi DLQ.
                    channel.basicNack(tag, false, false);
                    return;
                }

                // Chỉ tới đây khi xử lý giả lập thành công.
                channel.basicAck(tag, false);
            };

            CancelCallback cancelled = consumerTag ->
                System.err.println("Cancelled: " + consumerTag);

            channel.basicConsume(QUEUE, false, handler, cancelled);
            System.out.println("Đang nhận; nhấn Enter để thoát...");
            System.in.read();
        }
    }

    private static void processBusiness(String body) {
        // Lab: mô phỏng kết quả kiểm tra dữ liệu.
        if (body.isBlank() || body.contains("invalid")) {
            throw new IllegalArgumentException("Invalid payload");
        }
        System.out.println("Processed in lab: " + body);
    }
}
~~~

### Phân tích những chỗ dễ sai

1. `basicConsume(QUEUE, false, ...)` bật **manual ack**; `true` ở vị trí này sẽ khiến ví dụ ack thủ công không hợp lệ.
2. `delivery.getEnvelope().getDeliveryTag()` trả tag của **channel đang nhận**.
3. `processBusiness` chạy trước `basicAck`. Ở production, hàm này phải bảo đảm transaction/idempotency thay vì chỉ in log.
4. Khi có **lỗi dữ liệu được nhận diện là vĩnh viễn**, ví dụ chọn `basicNack(..., requeue=false)` và dùng DLX. Không áp dụng chính sách này mù quáng cho mọi lỗi tạm thời như mất kết nối database.
5. Nếu `basicAck` gửi thất bại sau khi xử lý, không nên tự gọi `basicNack` cho cùng tag trong nhánh catch rồi cho rằng trạng thái được khôi phục; channel có thể đã đóng.
6. Một channel Java Client không nên bị nhiều thread sử dụng đồng thời thiếu phối hợp. Nếu chuyển việc xử lý sang thread pool, cần chiến lược ack an toàn trên channel sở hữu delivery.
7. Mã có thể gặp `PRECONDITION_FAILED` khi queue tên `lab.ack.q` đã tồn tại nhưng có arguments/thuộc tính khác. Dùng vhost/queue lab mới thay vì xóa dữ liệu production.

**Đoạn code không tự sinh message**, mà đợi publisher gửi đến queue. Nếu bạn publish từ chương trình khác trước khi chạy consumer, phải khai báo queue/DLX trước (có thể chạy consumer một lần để tạo topology).

## 13. Java Client: publisher thử nghiệm và kết quả consumer ACK

Publisher lab sau đây khai báo cùng topology trước khi publish (để có thể chạy độc lập), gửi message **persistent** qua **default exchange** và đợi **publisher confirm**. Nó dùng `messageId` minh họa và không nhầm confirm với ACK từ consumer.

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.Map;

public final class AckLabPublisher {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("ack-lab");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare("lab.ack.dlx", "fanout", true);
            channel.queueDeclare(
                "lab.ack.dlq", true, false, false, null);
            channel.queueBind(
                "lab.ack.dlq", "lab.ack.dlx", "");
            channel.queueDeclare(
                "lab.ack.q", true, false, false,
                Map.of("x-dead-letter-exchange", "lab.ack.dlx"));

            String eventId = "evt-ack-1001";
            byte[] body =
                "{\"eventId\":\"evt-ack-1001\",\"type\":\"order.created\"}"
                    .getBytes(StandardCharsets.UTF_8);

            AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
                .messageId(eventId)
                .contentType("application/json")
                .deliveryMode(2)
                .build();

            channel.confirmSelect();
            channel.basicPublish(
                "", "lab.ack.q", props, body);
            channel.waitForConfirmsOrDie(5_000);
            System.out.println("Publisher confirmed " + eventId);
        }
    }
}
~~~

Khi chạy publisher trước rồi chạy consumer:

- Publisher có thể in **`Publisher confirmed evt-ack-1001`** trước khi có consumer hoạt động.
- Consumer log delivery, gọi `processBusiness`, rồi yêu cầu broker **ack delivery**.
- Nếu consumer xử lý xong và ack được broker xử lý, queue có thể trở về `messages_ready=0`, `messages_unacknowledged=0`.

**Publisher confirm được xác định độc lập với consumer ack.** Code publisher chỉ chứng minh broker đã confirm publish theo ngữ nghĩa của RabbitMQ, không thể khẳng định `processBusiness` của consumer đã chạy.

## 14. Spring AMQP: AUTO và MANUAL acknowledgement

Spring AMQP hỗ trợ consumer dưới dạng `@RabbitListener`, cùng các chế độ ACK của listener container. Tên `AUTO` trong Spring **không đồng nghĩa** `autoAck=true` ở Java Client:

| Chế độ Spring listener | Hành vi điển hình |
| --- | --- |
| **`AUTO`** (thường là mặc định) | Container dùng acknowledgement theo kết quả listener: sau khi hàm xử lý hoàn tất thành công, framework gửi ack; khi có lỗi, chính sách retry/reject/requeue phụ thuộc cấu hình. |
| **`MANUAL`** | Ứng dụng tự gọi `basicAck`, `basicNack` hoặc `basicReject` trên channel/delivery tag. |
| **`NONE`** | Không dùng consumer acknowledgements ở tầng container; tương ứng kiểu auto-ack của broker. |

**Điểm cần ghi nhớ:** `AUTO` của Spring không phải “broker coi message đã ack ngay khi vừa giao”. Spring listener `AUTO` là **framework quản lý khi nào ACK**, khác với AMQP `autoAck=true` và Spring `NONE`.

### 14.1. Spring listener ở chế độ AUTO

Ví dụ cấu hình `application.yml`:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: ack-lab
    username: ${RABBITMQ_USER}
    password: ${RABBITMQ_PASSWORD}
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 5
~~~

Listener:

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class AutoAckOrderListener {
    @RabbitListener(queues = "lab.ack.q")
    public void onMessage(String body) {
        // Framework sẽ ACK khi hàm hoàn tất thành công theo cấu hình.
        // Production: cần transaction/idempotency.
        System.out.println("Handled by AUTO listener: " + body);
    }
}
~~~

Khi listener ném exception, framework xử lý theo retry/requeue/reject đã cấu hình; **không nên nuốt exception rồi trả về bình thường** nếu công việc vẫn chưa hoàn thành.

### 14.2. Spring listener ở chế độ MANUAL

Đổi `acknowledge-mode: manual` (và **không bật cùng lúc cả listener AUTO và MANUAL trên một queue trong lab**):

~~~yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 5
~~~

Ví dụ listener:

~~~java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ManualAckOrderListener {
    @RabbitListener(queues = "lab.ack.q")
    public void onMessage(Message message, Channel channel)
            throws IOException {
        long tag = message.getMessageProperties().getDeliveryTag();
        String body = new String(
            message.getBody(), StandardCharsets.UTF_8);

        try {
            // Lab: thay bằng transaction nghiệp vụ có idempotency.
            if (body.isBlank()) {
                throw new IllegalArgumentException("Empty body");
            }
            System.out.println("Processed: " + body);
        } catch (IllegalArgumentException invalid) {
            channel.basicNack(tag, false, false);
            return;
        }

        // Chỉ ACK sau khi nghiệp vụ thực sự hoàn tất.
        channel.basicAck(tag, false);
    }
}
~~~

Nếu bạn dùng manual ack, cần chính sách cho **mọi lỗi**: lỗi tạm thời, lỗi dữ liệu, lỗi bất ngờ và sự cố khi chính lệnh ACK/NACK được gửi. Mẫu ví dụ chỉ bắt lỗi dữ liệu đã biết; với lỗi khác, để cơ chế container/channel quản lý sự cố nhưng phải thiết kế retry và quan sát phù hợp. Không tự mặc định framework sẽ ACK các delivery trong chế độ MANUAL khi phương thức trả về.

**Đừng dùng manual ACK và để Spring container cũng ACK cùng delivery**. Trong chế độ `AUTO`, việc tự gọi `basicAck` có thể tạo **double-ack**, dẫn đến lỗi unknown delivery tag và đóng channel.

### 14.3. Những yếu tố ảnh hưởng kết quả Spring

- **Listener container type**: `simple` và `direct` có cấu hình concurrency/prefetch khác nhau.
- **Transaction management**: nếu listener gọi service `@Transactional`, đảm bảo ACK chỉ gửi sau khi transaction thực sự commit theo hợp đồng đã thiết kế; không nuốt lỗi làm transaction sai.
- **Retry/interceptor/error handler**: Spring có thể retry trước khi quyết định reject/requeue. Tránh cấu hình không giới hạn khiến một message lỗi chiếm tài nguyên.
- **DLX/DLQ**: là đường xử lý message bị dead-letter, không tự thay bằng consumer ACK.
- **Quyền truy cập**: tài khoản listener cần quyền `read` trên queue, không nhất thiết phải có quyền `configure` khi topology được triển khai trước.

## 15. Lab kiểm chứng 5 tình huống consumer ack

**Phạm vi:** vhost `ack-lab` và các queue riêng của bài học, không thực hiện trên production. Có thể dùng hai chương trình Java ở mục 12–13 hoặc cấu hình Spring tương đương. Theo dõi `messages_ready` và `messages_unacknowledged` trên Management UI.

### Ca A — Consumer ACK sau khi xử lý thành công

1. Bảo đảm queue lab trống, không có consumer khác.
2. Publish một message persistent vào `lab.ack.q`.
3. Chạy consumer manual ACK.
4. Quan sát message được giao; trong lúc xử lý có thể tăng `unacknowledged`, sau khi broker nhận ack chỉ số này giảm.

**Kỳ vọng:** message đã ack không tự được giao lại chỉ vì bạn restart consumer sau đó.

### Ca B — Crash hoặc đóng channel trước ACK

Trong một bản thử nghiệm riêng, sửa code lab để nhận message nhưng **không gọi `basicAck`**; giữ channel mở đủ để quan sát `unacknowledged=1`, sau đó đóng connection/channel. Mở một consumer mới.

**Kỳ vọng:** broker có thể requeue message chưa ack và giao lại; `redelivered` thường là `true`. `deliveryTag` ở channel mới **không phải** ID duy nhất của message. Không thử bằng cách cố ack trên channel đã đóng.

### Ca C — ACK trước xử lý và mô phỏng lỗi

Trong lab tách biệt, đảo thứ tự để gọi `basicAck` trước rồi cho `processBusiness` ném exception.

**Kỳ vọng:** khi ACK đã được broker xử lý, message có thể **biến mất khỏi queue** dù nghiệp vụ thất bại. Đây là lý do không ack sớm đối với công việc quan trọng.

### Ca D — Lỗi dữ liệu và `nack(requeue=false)`

Gửi một body có chữ `invalid` (cho Java Client ví dụ mục 12). Chương trình sẽ nack không requeue. Vì topology đã gắn DLX và binding tới `lab.ack.dlq`:

**Kỳ vọng:** message lỗi được dead-letter sang DLQ nếu broker xử lý theo cấu hình đó. Nếu DLQ không nhận, kiểm tra DLX, binding, chính sách, queue và log; **đừng chỉ xem nack như lời bảo đảm đã lưu vào DLQ**.

### Ca E — Cùng eventId nhưng hai lần publish

Publish hai bản message có cùng `eventId` với hai lần `basicPublish` riêng. Mỗi bản đều có thể được broker giao với `redelivered=false` ở delivery đầu tiên, vì **đây là hai message riêng**, không phải redelivery của một delivery chưa ack.

**Kỳ vọng:** consumer dùng bảng idempotency để xác nhận lần đầu và bỏ qua tác dụng nghiệp vụ ở bản thứ hai, nhưng **vẫn ack delivery duplicate** sau khi kiểm tra an toàn.

### Bảng tổng hợp

| Ca | Kết quả nghiệp vụ | Trạng thái delivery | Bài học |
| --- | --- | --- | --- |
| A | Thành công | ACK sau xử lý | Broker không cần giao lại |
| B | Chưa biết | Chưa ACK, mất channel | Có thể redelivery |
| C | Thất bại sau ACK | ACK sớm | Nguy cơ mất việc |
| D | Dữ liệu lỗi | NACK không requeue | Có thể đi DLQ |
| E | Cùng eventId xuất hiện 2 lần | Hai delivery riêng | Phải chống trùng bằng ID nghiệp vụ |

## 16. Prefetch, timeout và vấn đề “unacked tăng mãi”

**Prefetch** là số delivery chưa ack tối đa broker có thể cung cấp theo ngữ nghĩa QoS đang cấu hình. Ví dụ một consumer có `prefetch=5` có thể giữ tối đa khoảng 5 delivery đang chờ ack theo giới hạn tương ứng:

~~~mermaid
flowchart LR
    Q[("Queue<br/>100 messages ready")] -->|"prefetch=5"| C["Consumer A<br/>tối đa 5 unacked"]
    Q -->|"prefetch=5"| D["Consumer B<br/>tối đa 5 unacked"]
    C -.->|"ACK/NACK"| B["RabbitMQ broker"]
    D -.->|"ACK/NACK"| B
~~~

Nếu consumer nhận mà **không ack/nack**, nó có thể dần đạt giới hạn prefetch; broker không giao thêm delivery cho consumer ấy cho đến khi có chỗ trống. Queue có thể tồn tại backlog lớn ngay cả khi ứng dụng vẫn kết nối.

| Chỉ số/triệu chứng | Có thể phản ánh | Cần kiểm tra |
| --- | --- | --- |
| `messages_ready` tăng | Consumer không đủ thông lượng hoặc không có consumer | Số consumer, khả năng xử lý, routing |
| `messages_unacknowledged` tăng | Consumer giữ nhiều delivery chưa ack | Prefetch, transaction chậm, deadlock, lỗi thiếu ack |
| `consumers=0` | Không có consumer đang đăng ký | Kết nối, quyền, deploy, queue name |
| `redeliver` rate tăng | Message bị giao lại nhiều | Requeue loop, crash, timeout, retry |
| DLQ tăng | Nhiều message bị loại khỏi đường xử lý bình thường | Lỗi dữ liệu, mapping, DLX, policy |
| Channel đóng vì timeout hoặc unknown tag | Consumer xử lý/ack không phù hợp | Timeout, sai channel, double-ack, ack rất trễ |

**Không tăng prefetch vô hạn để “giải quyết” backlog**: làm vậy có thể khiến nhiều message nằm unacked trong RAM/tiến trình consumer và kéo dài recovery khi crash. Cần kiểm thử throughput, memory, latency và sự công bằng giữa consumer.

## 17. Quorum queue, delivery limit và dead-letter ở tải thực

**Quorum queue** dùng replication theo nguyên tắc quorum để cải thiện chịu lỗi node và có các tính năng xử lý poison message theo phiên bản/cấu hình, chẳng hạn **delivery limit** và metadata đếm lần giao phù hợp. Tuy vậy:

- Consumer vẫn phải **ACK/NACK đúng channel**; queue type không thay quy tắc delivery tag.
- `redelivered=true` là **boolean**, không phải số lần xử lý nghiệp vụ.
- Khi vượt delivery limit, message có thể bị dead-letter hoặc bị loại tùy cấu hình; nên kiểm thử và giám sát queue/DLQ.
- Một message đã được consumer ACK không được giữ lại chỉ vì quorum queue có nhiều replica.
- Cần publisher confirms, consumer idempotency và quy trình khôi phục khi mất node/replica; quorum queue **không tự cung cấp exactly-once processing**.

**DLQ cũng cần được thiết kế độ bền riêng.** Nếu dùng dead-lettering cho các sự kiện quan trọng, hãy xem xét cơ chế chuyển tiếp dead-letter tin cậy, queue đích, persistence/replication, giới hạn lưu trữ và cách cảnh báo khi DLX không route được.

## 18. Những sai lầm thường gặp

| Sai lầm | Vì sao sai? | Cách khắc phục |
| --- | --- | --- |
| ACK ngay khi callback bắt đầu | Công việc chưa hoàn tất, crash sẽ làm mất xử lý | Ack sau commit/điều kiện hoàn thành |
| “Broker nhận ACK tức là DB commit” | Broker không quan sát transaction | DB transaction và log nghiệp vụ |
| Dùng `autoAck=true` cho tác vụ bắt buộc xử lý | Consumer crash có thể làm mất message | Manual ack hoặc chế độ framework phù hợp |
| Nhầm Spring `AUTO` với AMQP autoAck | Spring `AUTO` quản lý ack sau listener; Spring `NONE` mới là auto-ack broker | Chọn và kiểm tra đúng chế độ |
| Ack tag của channel khác | Tag chỉ hợp lệ theo consuming channel | Giữ đúng channel sở hữu delivery |
| ACK hai lần hoặc ACK sau khi channel đóng | Tag không còn hợp lệ | Không double-ack, quản lý lifecycle |
| Dùng `multiple=true` khi xử lý song song không theo thứ tự | Ack nhầm delivery chưa xử lý | `multiple=false` hoặc điều phối an toàn |
| Nack `requeue=true` liên tục | Poison message hot loop, tắc nghẽn | Retry giới hạn/backoff/DLQ |
| Nack không requeue nhưng không có DLX | Message có thể bị loại | Thiết kế và kiểm tra DLX/binding |
| Tin `redelivered=false` là message không trùng | Publisher có thể publish lại cùng eventId | Idempotency theo khóa nghiệp vụ |
| Chỉ có publisher confirm | Chưa biết consumer đã làm xong | Quan sát consumer, ACK và kết quả nghiệp vụ |
| Chỉ kiểm tra queue `ready=0` | Message có thể đang `unacknowledged` hoặc đã được xử lý | Xem ready, unacked, ack rate và logs |

### Một anti-pattern đặc biệt nguy hiểm

~~~java
try {
    processPayment(message);
} catch (Exception ex) {
    logger.error("Failed", ex);
}
channel.basicAck(tag, false); // Sai nếu payment vẫn thất bại!
~~~

Việc **nuốt exception rồi ACK** khiến broker tin delivery đã hoàn tất, dù nghiệp vụ thất bại. Thay vào đó, cần phân loại lỗi, chỉ ACK khi thành công hoặc duplicate đã được xác minh, và NACK/reject theo chính sách khi lỗi.

## 19. Checklist kiểm tra consumer trước production

- [ ] Xác định rõ **điều kiện nào được coi là xử lý hoàn tất**; ACK chỉ gửi sau điều kiện đó.
- [ ] Chọn `autoAck`/Spring `AUTO`, `MANUAL`, `NONE` theo semantics thực, không theo tên gọi cảm tính.
- [ ] ACK đúng **channel** và đúng `deliveryTag`; không double-ack.
- [ ] Không dùng `multiple=true` với các delivery xử lý song song thiếu điều phối.
- [ ] Xử lý trường hợp crash **sau commit nhưng trước ACK** bằng idempotency.
- [ ] Có `eventId` hoặc khóa nghiệp vụ ổn định, không dùng `deliveryTag` làm idempotency key.
- [ ] Có chính sách retry giới hạn, backoff, phân loại lỗi tạm/vĩnh viễn và DLX/DLQ.
- [ ] Kiểm thử `nack(requeue=true)`, `nack(requeue=false)`, consumer crash và redelivery trên môi trường lab.
- [ ] Phân biệt publisher confirm/return với consumer acknowledgement.
- [ ] Có metrics `ready`, `unacknowledged`, consumer count, ack/redelivery rate, DLQ và thời gian xử lý.
- [ ] Thiết lập prefetch, concurrency, timeout theo khả năng thực tế.
- [ ] Kiểm tra queue type, persistence, quorum/replica, disk/memory alarm và phương án phục hồi.
- [ ] Áp dụng vhost/ACL ít quyền, TLS khi cần, bảo vệ secret và hạn chế log payload chứa PII.

## 20. Câu hỏi tự đánh giá

1. Consumer `basicAck` nói gì với broker? Broker có tự kiểm chứng transaction database không?
2. Vì sao `channel.basicAck(tag,false)` trả về bình thường vẫn không phải một consumer-ack confirmation riêng từ broker?
3. Nếu ACK trước khi gửi email rồi ứng dụng crash, điều gì có thể xảy ra với message và nghiệp vụ?
4. Nếu DB commit thành công nhưng connection RabbitMQ bị đứt trước khi broker nhận ACK, consumer sau cần làm gì?
5. Khác biệt giữa AMQP `autoAck=true` và Spring listener `AUTO` là gì? Chế độ Spring nào gần với broker auto-ack?
6. Khi `deliveryTag=7` trên channel A, có thể dùng nó để ack message nhận trên channel B không?
7. `basicAck(tag,true)` có thể gây mất xử lý như thế nào khi các delivery hoàn thành không cùng thứ tự?
8. `nack(requeue=false)` có chắc chắn đưa message vào DLQ không? Cần kiểm tra những tài nguyên nào?
9. Publisher confirm ACK có chứng minh consumer đã xử lý hay ack không?
10. Tại sao `redelivered=false` không loại trừ khả năng cùng `eventId` đã được xử lý trước đó?
11. Trong một consumer Spring, vì sao không nên gọi `basicAck` thủ công khi container đang dùng `AUTO`?
12. Thiết kế một transaction với `processed_message(consumer_name,event_id)`, thay đổi trạng thái đơn hàng và ACK; nếu crash sau commit trước ACK, kết quả sẽ thế nào?

## 21. Tài liệu tham khảo

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): semantics của ACK/NACK, delivery tag, publisher confirm và consumer acknowledgement.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): consumer lifecycle, acknowledgement timeout, prefetch và delivery.
- [RabbitMQ — Negative Acknowledgements](https://www.rabbitmq.com/docs/nack): `basic.nack`, requeue và tham số `multiple`.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): điều kiện dead-letter và cấu hình DLX.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): delivery limit, replication và poison-message handling.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): các cửa sổ lỗi kết nối và cách phục hồi.
- [RabbitMQ Java Client API](https://rabbitmq.github.io/rabbitmq-java-client/api/current/): `Channel.basicAck`, `basicNack`, `basicConsume` và `Envelope`.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/): listener container, acknowledgement mode, exception handling và `@RabbitListener`.

### Ghi nhớ

**Consumer acknowledgement là tín hiệu consumer gửi tới RabbitMQ để xác nhận một delivery theo đúng consuming channel; khi broker xử lý ACK, delivery có thể được kết thúc và message không phải giao lại từ queue đó vì thiếu xác nhận.** ACK **không tự chứng minh** database commit, downstream thành công, publisher nhận kết quả hoặc nghiệp vụ được thực hiện đúng một lần. Với công việc quan trọng, hãy dùng manual ack hoặc Spring listener có chính sách ACK phù hợp, **xử lý idempotent và commit trước khi ACK**, kết hợp retry/DLQ có giới hạn. Phân biệt consumer ACK với publisher confirm, quản lý `deliveryTag` đúng channel, quan sát `unacknowledged`/redelivery và kiểm thử các cửa sổ lỗi trước khi đưa vào production.
