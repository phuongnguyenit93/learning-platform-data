# basic.reject, basic.nack và khả năng từ chối một hay nhiều delivery

**Chương:** Xác nhận xử lý  
**Module:** RabbitMQ — hệ thống nhắn tin bất đồng bộ sử dụng exchange, queue, binding và routing; thực hành Java/Spring AMQP, publisher confirm, consumer acknowledgement, retry, dead-letter, quorum queue, giới hạn tải và vận hành cụm.

Một consumer đã nhận sự kiện `OrderCreated` nhưng gặp lỗi: JSON thiếu trường bắt buộc, database tạm thời không kết nối được, hoặc một lô gồm mười delivery đang chờ xử lý phải được dừng vì ứng dụng shutdown. Consumer cần thông báo thế nào cho RabbitMQ? Nó nên **trả lại một message**, **từ chối vĩnh viễn**, hay **từ chối một loạt delivery** chưa được xác nhận?

Trong AMQP 0.9.1, hai phương thức quan trọng là:

- **`basic.reject`:** từ chối **đúng một delivery**.
- **`basic.nack`:** mở rộng của RabbitMQ, cho phép từ chối **một delivery hoặc nhiều delivery cùng lúc** bằng cờ `multiple`.

Cả hai đều có cờ `requeue` để lựa chọn message được đưa trở lại queue hay bị loại khỏi queue nguồn và **có thể dead-letter**. Tuy giống nhau ở nhiều tình huống, **từ RabbitMQ 4.3 chúng có khác biệt đáng kể đối với bộ đếm thất bại trên quorum queue**: `basic.reject` báo xử lý thất bại, trong khi `basic.nack` báo consumer chưa xử lý và không tăng delivery count theo cơ chế poison message. Vì thế không thể chỉ thay tên API mà không kiểm tra queue type, phiên bản và chính sách retry.

> **Mục tiêu cốt lõi:** chọn chính xác **delivery nào** được từ chối, **từ chối bằng lý do gì**, và **sau từ chối broker sẽ làm gì**; đồng thời tránh ACK/NACK nhầm những tác vụ chưa hoàn thành hoặc tạo vòng lặp requeue vô hạn.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt consumer `basic.ack`, `basic.reject` và `basic.nack` với publisher confirms.
2. Giải thích phạm vi **delivery tag theo channel** và hậu quả khi xác nhận trên channel khác.
3. Xác định tác dụng của `multiple=false` so với `multiple=true`; hiểu tại sao `basic.reject` **không có** tham số `multiple`.
4. Kết hợp `requeue=true/false` với DLX, retry có backoff và chính sách xử lý lỗi.
5. Giải thích chính xác tập delivery bị ảnh hưởng khi có những tag đã ACK hoặc reject trước đó.
6. Biết sự khác biệt **RabbitMQ 4.3+** giữa `basic.reject` và `basic.nack` đối với `x-delivery-count`/`delivery-limit` ở quorum queue.
7. Viết Java client dùng `basicGet` để kiểm chứng reject một message và nack nhiều message.
8. Dùng Spring AMQP với `@RabbitListener(ackMode="MANUAL")` và hiểu các chế độ lỗi của container.
9. Thiết kế idempotency, giám sát Ready/Unacked/DLQ và tránh poison-message loop.
10. Chọn cơ chế xác nhận phù hợp cho message quan trọng, lô công việc và shutdown.

## 2. Bối cảnh: message đã được giao cho consumer

RabbitMQ không thể biết một nghiệp vụ đã cập nhật tồn kho, thanh toán hoặc gửi email thành công chỉ từ việc message rời queue Ready. Với **manual consumer acknowledgements**, message sau khi được giao vẫn ở trạng thái **Unacked** cho tới khi broker nhận một thao tác xác nhận hoặc channel/connection bị đóng.

```mermaid
flowchart LR
    P["Publisher"] --> X{"Exchange / routing"}
    X --> Q[("Queue: Ready")]
    Q --> D["Consumer nhận delivery"]
    D --> U["Trạng thái Unacked"]
    U -->|"basic.ack"| OK["Hoàn tất delivery"]
    U -->|"basic.reject/nack<br/>requeue=true"| Q
    U -->|"basic.reject/nack<br/>requeue=false"| DL{"DLX nếu cấu hình"}
    DL --> DLQ[("DLQ / quarantine")]
    DL -.->|"Không có đích hợp lệ"| LOST["Có thể bị loại bỏ"]
```

### 2.1. Ready, Unacked và ACK khác nhau ra sao?

| Thành phần | Ý nghĩa | Điều chưa được chứng minh |
|---|---|---|
| **Ready** | Message đang chờ được giao từ queue | Consumer có xử lý thành công hay không |
| **Unacked** | Broker đã giao nhưng chưa nhận xác nhận hoàn tất/từ chối | Handler thực sự đang chạy hay đang kẹt |
| **Consumer ACK** | Consumer yêu cầu broker hoàn tất delivery | Business transaction chắc chắn không có bug |
| **Consumer reject/nack** | Consumer báo delivery không được xử lý thành công hoặc không được tiếp tục giữ theo cách đang dùng | Message chắc chắn đã tới DLQ hay không |
| **Publisher confirm ACK** | Broker xác nhận một lần publish theo confirm semantics | Consumer đã hoàn thành nghiệp vụ |

**Không nhầm:** `basic.nack` từ **consumer → broker** để xử lý delivery khác với `basic.nack` từ **broker → publisher** trong publisher-confirm mode. Cùng tên frame nhưng **ngữ cảnh và trách nhiệm khác nhau**.

### 2.2. Auto acknowledgement và manual acknowledgement

Java client có thể đăng ký consumer bằng:

```java
// Broker tự coi delivery đã được xác nhận khi giao:
channel.basicConsume(queueName, true, callback, cancelCallback);

// Ứng dụng quyết định ACK/REJECT/NACK:
channel.basicConsume(queueName, false, callback, cancelCallback);
```

Nếu `autoAck=true`, application không thể dựa vào manual reject/nack cho cùng delivery như trong bài. Với công việc có side effect, thông thường dùng `autoAck=false` hoặc listener container quản lý ACK **sau khi handler thành công**.

**Lưu ý Spring:** `AcknowledgeMode.AUTO` của Spring **không phải** `autoAck=true` ở broker. Spring AUTO thường dùng manual acknowledgement ở mức giao thức nhưng tự quyết định ACK hoặc reject sau khi listener hoàn tất hay ném lỗi.

## 3. So sánh trực tiếp basic.ack, basic.reject và basic.nack

Java client thể hiện ba lệnh:

```java
channel.basicAck(deliveryTag, false);
channel.basicReject(deliveryTag, false);
channel.basicNack(deliveryTag, false, false);
```

| AMQP operation | API Java client | Ý nghĩa mặc định theo tham số ví dụ |
|---|---|---|
| `basic.ack` | `basicAck(tag, multiple)` | Xác nhận đã xử lý; message không cần ở queue nguồn nữa |
| `basic.reject` | `basicReject(tag, requeue)` | Từ chối **một** delivery |
| `basic.nack` | `basicNack(tag, multiple, requeue)` | Từ chối **một hoặc nhiều** delivery |
| `basic.qos` | `basicQos(prefetch)` | Giới hạn số delivery Unacked; không phải ACK/NACK |
| `basic.cancel` | `basicCancel(consumerTag)` | Hủy đăng ký consumer; không tự ACK các delivery chưa xử lý |

Điểm khác biệt ở **số lượng delivery**:

- `basic.reject` **không có `multiple`**: chỉ một tag.
- `basic.nack(..., false, ...)`: chỉ một tag.
- `basic.nack(..., true, ...)`: mọi delivery **hiện đang Unacked** trên **cùng channel**, với tag **≤ tag chỉ định**.
- `basic.ack(..., true)` có quy tắc batch tương tự về phạm vi, nhưng **xác nhận thành công**, không phải từ chối.

RabbitMQ thêm `basic.nack` làm phần mở rộng AMQP 0.9.1 vì `basic.reject` không hỗ trợ từ chối theo lô. Không giả định các broker AMQP 0.9.1 khác đều hỗ trợ extension này giống RabbitMQ.

### 3.1. Bảng tham số quan trọng

| Lệnh | `multiple` | `requeue` | Tác động |
|---|---:|---:|---|
| `basicAck(7, false)` | false | Không áp dụng | ACK đúng tag 7 |
| `basicAck(7, true)` | true | Không áp dụng | ACK các tag Unacked ≤7 trên channel |
| `basicReject(7, true)` | Không có | true | Reject tag 7, requeue |
| `basicReject(7, false)` | Không có | false | Reject tag 7, DLX nếu cấu hình; nếu không có đích thì bỏ |
| `basicNack(7, false, true)` | false | true | NACK tag 7, requeue |
| `basicNack(7, false, false)` | false | false | NACK tag 7, dead-letter/discard |
| `basicNack(7, true, true)` | true | true | NACK **mọi Unacked tag ≤7** rồi requeue |
| `basicNack(7, true, false)` | true | false | NACK **mọi Unacked tag ≤7** rồi dead-letter/discard |

**Chú ý:** tên `multiple` không có nghĩa “từ chối tất cả message đang có trong queue”. Nó chỉ liên quan những **delivery đã được giao nhưng chưa xác nhận trên cùng channel**.

## 4. Delivery tag là gì và có phạm vi nào?

Mỗi lần broker giao message trên channel theo AMQP 0.9.1, delivery mang một `deliveryTag`. Tag là số nguyên tăng dần theo channel, dùng để xác định message nào đang được ACK/NACK/reject.

```text
Channel C1
  tag=1 -> E-101
  tag=2 -> E-102
  tag=3 -> E-103

Channel C2
  tag=1 -> E-201
  tag=2 -> E-202
```

`tag=1` trên C1 và `tag=1` trên C2 là **hai delivery khác nhau**. Consumer của C1 không thể dùng C2 để ACK/NACK cho tag của C1.

### 4.1. Điều gì xảy ra nếu dùng sai channel?

Nếu gửi ACK/NACK cho tag không hợp lệ hoặc không còn outstanding trong phạm vi channel, RabbitMQ có thể đóng channel với lỗi `PRECONDITION_FAILED - unknown delivery tag`. Điều đó có thể khiến những delivery khác trên channel bị requeue.

Ví dụ sai:

```java
// Message nhận trên consumerChannelA:
long tag = delivery.getEnvelope().getDeliveryTag();

// Không dùng channel khác để reject tag của A:
consumerChannelB.basicReject(tag, false); // SAI
```

Mẫu đúng:

```java
Channel receivingChannel = consumerChannelA;
receivingChannel.basicReject(tag, false);
```

### 4.2. Delivery tag không phải event ID

`deliveryTag` chỉ mô tả lần giao message trên channel, không phải khóa nghiệp vụ:

- Một message bị requeue có thể được giao lại với **tag mới**.
- Sau reconnect, consumer dùng channel mới với dãy tag riêng.
- Publisher có `messageId`/`eventId` do ứng dụng quy định; RabbitMQ không mặc định deduplicate.
- Delivery tag publisher confirms là **publish sequence** trên channel publish, **khác** delivery tag trên channel consumer.

Để chống xử lý trùng, dùng `eventId` hoặc idempotency key theo nghiệp vụ, **không dùng delivery tag**.

## 5. Vì sao basic.reject chỉ từ chối một delivery?

Cú pháp Java:

```java
channel.basicReject(deliveryTag, requeue);
```

Ví dụ consumer nhận ba delivery đang Unacked:

```text
Unacked trên C1: {tag=1:A, tag=2:B, tag=3:C}
```

Nếu chạy:

```java
channel.basicReject(2, false);
```

kết quả logic:

```text
B được từ chối, sẽ dead-letter hoặc bị loại tùy DLX.
A và C VẪN Unacked trên channel C1.

Trước: {1:A, 2:B, 3:C}
Sau:   {1:A,      3:C}
```

Đây là thao tác **một delivery**, không ảnh hưởng các tag liền trước hay liền sau.

### 5.1. Khi nào nên basic.reject?

- Message bị lỗi schema không thể tự hết, bạn muốn từ chối **chính message đó** với `requeue=false`.
- Một delivery không thể xử lý ở worker hiện tại và bạn muốn **requeue** bằng `requeue=true`, có chính sách chống lặp.
- Bạn cần phân biệt **lỗi xử lý** với **chưa xử lý** trên quorum queue RabbitMQ 4.3+ để bộ đếm delivery failure hoạt động như thiết kế.

### 5.2. Khi nào không nên reject ngay?

Nếu message hợp lệ và nghiệp vụ xử lý thành công, dùng **ACK**, không reject.

Nếu DB tạm thời bị lỗi, reject/requeue ngay có thể giao lại sau vài mili giây rồi tiếp tục thất bại; thường phù hợp hơn với **retry có backoff và giới hạn** hoặc một pipeline retry/DLX được thiết kế.

Nếu business result là “không đủ hàng”, đó có thể là kết quả nghiệp vụ **bình thường**: ghi trạng thái và phát sự kiện kết quả, rồi ACK. Không bắt hệ thống retry vô hạn một trạng thái không thể đổi chỉ vì thiếu hàng.

## 6. basic.nack: một hoặc nhiều delivery

Cú pháp Java:

```java
channel.basicNack(deliveryTag, multiple, requeue);
```

Ý nghĩa của cờ `multiple`:

- **`false`:** chỉ tag tương ứng; tương tự phạm vi `basicReject`.
- **`true`:** mọi **delivery vẫn đang Unacked** có tag không lớn hơn tag chỉ định **trên cùng channel**.

Ví dụ:

```mermaid
flowchart LR
    A["Trên C1 còn Unacked<br/>1:A, 2:B, 3:C, 4:D, 5:E"] --> N{"basicNack(4,<br/>multiple=true,<br/>requeue=false)"}
    N --> OUT["A, B, C, D<br/>bị từ chối"]
    N --> KEEP["E vẫn Unacked"]
```

### 6.1. NACK theo lô chỉ ảnh hưởng delivery chưa được xác nhận

Giả sử có các tag 1 đến 7, nhưng bạn đã ACK tag 2 và reject tag 5:

```text
Đã nhận:   1:A, 2:B, 3:C, 4:D, 5:E, 6:F, 7:G
ACK trước:      2:B
Reject trước:                 5:E

Hiện Unacked: {1:A, 3:C, 4:D, 6:F, 7:G}
```

Lúc này:

```java
channel.basicNack(6, true, false);
```

Chỉ những tag **đang Unacked** và **≤6** bị tác động: **1, 3, 4, 6**. Tag 2 và 5 đã được giải quyết, không bị “reject lần hai”; tag 7 vẫn Unacked.

| Tag | Trạng thái trước lệnh | Sau `basicNack(6,true,false)` |
|---:|---|---|
| 1 | Unacked | NACK, requeue=false |
| 2 | Đã ACK | Không thay đổi |
| 3 | Unacked | NACK, requeue=false |
| 4 | Unacked | NACK, requeue=false |
| 5 | Đã reject | Không thay đổi |
| 6 | Unacked | NACK, requeue=false |
| 7 | Unacked | **Vẫn Unacked** |

Không dựa vào giả định các tag luôn liên tiếp trong outstanding set; cần **theo dõi những delivery nào chưa được xác nhận**.

### 6.2. Điều gì xảy ra nếu có nhiều consumer trên cùng một channel?

Phạm vi `multiple=true` là **channel**, không phải consumer tag. Nếu nhiều consumer cùng được đăng ký trên channel đó, lệnh bulk nack có thể tác động đến delivery của **consumer khác** trên cùng channel.

Vì vậy, thiết kế dễ hiểu thường là:

- **Một consumer xử lý tuần tự trên mỗi channel**, nếu cần batch ACK/NACK.
- **Mỗi worker/consumer có channel riêng** khi xử lý song song.
- Nếu có nhiều tác vụ bất đồng bộ trên cùng channel, ưu tiên `multiple=false` trừ khi có bộ điều phối xác nhận chặt chẽ.

### 6.3. Bulk nack có bảo đảm một lần ghi DLQ nguyên tử không?

Không nên coi lệnh `basicNack(tag,true,false)` là “một giao dịch nguyên tử” bảo đảm mọi message đã **được lưu bền** vào DLQ. Nó chỉ yêu cầu broker từ chối một tập delivery theo phạm vi channel. Việc dead-letter phụ thuộc cấu hình DLX, khả năng route, loại queue và các failure mode. Với quorum at-least-once dead-lettering, phải đáp ứng điều kiện cấu hình riêng.

### 6.4. Khi nào bulk nack hữu ích?

- Consumer đang xử lý **một lô tuần tự**, phát hiện cả các delivery chưa hoàn tất trên channel đều cần trả lại khi shutdown.
- Một pipeline chỉ ra rằng một nhóm tác vụ hiện đang chưa xử lý và phải được chuyển sang DLQ theo chính sách đã chọn.
- Giảm số frame trên mạng so với gọi `basicNack` riêng từng tag.

**Nhưng:** nếu trong tập tag có message đã xử lý thành công nhưng chưa ACK, bulk nack sẽ khiến chúng có thể được giao lại. Với side effects không idempotent, điều này rất nguy hiểm. Chỉ bulk nack khi **đã nắm rõ trạng thái của toàn bộ outstanding deliveries trong phạm vi**.

## 7. requeue=true và requeue=false: quyết định số phận message

Cả `basicReject` và `basicNack` đều có cờ `requeue`:

| `requeue` | Broker được yêu cầu | Kết quả vận hành |
|---|---|---|
| **`true`** | Đưa delivery trở lại queue để có thể giao lại | Message có thể được consumer khác hoặc cùng consumer nhận; cần tránh hot retry |
| **`false`** | Không đưa message trở lại queue nguồn | Nếu có DLX/binding đúng, dead-letter; nếu không, bị loại |

### 7.1. requeue=true không bảo đảm ở đúng vị trí cũ

RabbitMQ cố gắng đưa message về **vị trí ban đầu** của nó nếu có thể. Với nhiều consumer và delivery/ACK xen kẽ, việc khôi phục đúng vị trí không phải lúc nào cũng khả thi; message có thể được đặt gần đầu queue.

**Không suy rằng requeue sẽ giữ trật tự xử lý FIFO tuyệt đối.** Consumer khác có thể xử lý message mới hơn trước message được requeue.

### 7.2. requeue=true có thể tạo vòng lặp nóng

```mermaid
flowchart TD
    Q[("orders.work")] --> C["Consumer nhận JSON lỗi"]
    C -->|"basicReject(tag,true)<br/>hoặc basicNack(tag,false,true)"| Q
    Q --> C
    C -.-> R["CPU / network / logs tăng<br/>Queue bị nghẽn"]
```

Nếu cùng payload luôn thiếu `orderId`, message sẽ **không tự sửa** sau requeue. Khi nhiều consumer cùng từ chối với `requeue=true`, broker có thể phân phối lại rất nhanh, tốn CPU, băng thông và tăng độ trễ cho message tốt.

Một chính sách thường phù hợp:

- **Lỗi dữ liệu vĩnh viễn:** `requeue=false`; DLQ/quarantine để điều tra.
- **Lỗi hạ tầng tạm thời:** retry **có delay/backoff và giới hạn**, không requeue nóng vô hạn.
- **Lỗi nghiệp vụ dự kiến:** ghi kết quả nghiệp vụ rồi ACK.
- **Đã xử lý trước đó (`eventId` trùng):** bỏ qua side effect lặp, ACK.
- **Lỗi chưa phân loại:** có chính sách bounded retry, telemetry và điểm dừng; không auto-requeue vô hạn.

### 7.3. requeue=false không tự bảo đảm message còn ở DLQ

Queue nguồn phải có DLX cấu hình phù hợp, exchange đích tồn tại và binding trỏ được đến queue cần giữ. Khi RabbitMQ thực hiện dead-letter, message có thể mang header `x-death` ghi nhận lý do `rejected`.

Nhưng:

- `basicReject(tag,false)` **không có nghĩa** consumer tự publish message sang DLQ.
- DLX là định tuyến bên trong broker; thiếu route, quyền hoặc tài nguyên đích có thể khiến message không được giữ như mong muốn.
- Một DLQ đang đầy hoặc không có quy trình triage cũng là rủi ro vận hành.
- Không nên khẳng định “message lỗi đã lưu bền ở DLQ” chỉ dựa trên việc gọi method mà không kiểm tra đích và semantics dead-letter tương ứng.

## 8. Điểm phiên bản rất quan trọng: quorum queue từ RabbitMQ 4.3

**RabbitMQ 4.3 thay đổi cách đếm lỗi xử lý trên quorum queue.** Tài liệu [RabbitMQ — Negative Acknowledgements](https://www.rabbitmq.com/docs/nack) và [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues) nêu khác biệt sau:

| Thao tác requeue | RabbitMQ 4.3+ quorum queue | Ý nghĩa |
|---|---|---|
| `basicReject(tag, true)` | **Tăng số lần xử lý thất bại** / delivery count theo poison-message semantics | Có thể đưa message đến `delivery-limit` |
| `basicNack(tag, false, true)` | **Không tăng delivery count** theo semantics mới | Consumer báo chưa xử lý; dùng repeated nack không tự đạt poison limit |
| `basicNack(tag, true, true)` | **Không tăng delivery count** theo semantics mới | NACK một lô chưa xử lý; không tính từng lần là business failure |
| `basicReject(tag, false)` | Loại khỏi nguồn/đưa sang DLX nếu có | Không requeue nên delivery-limit không còn là cơ chế giữ message đó ở nguồn |
| `basicNack(tag, false, false)` | Loại khỏi nguồn/đưa sang DLX nếu có | Không requeue nên không dùng delivery count để quyết định sau đó |

**Trước RabbitMQ 4.3**, những lần requeue qua `basic.nack` trên quorum queue được tính vào delivery limit theo hành vi phiên bản cũ. Không lấy runbook của 4.2 áp thẳng cho 4.3 hoặc 4.4 khi chống poison message.

### 8.1. x-delivery-count và x-acquired-count

Trong 4.3+:

- `x-delivery-count` phản ánh **số lần xử lý thất bại theo quy tắc queue**; `basic.reject` requeue là một ví dụ làm tăng count.
- `x-acquired-count` ghi nhận số lần message được broker gán cho consumer; đây có thể nhiều hơn số lần code ứng dụng thật sự đã bắt đầu xử lý.
- `basic.nack` requeue làm tăng acquired count nhưng **không làm tăng delivery count** theo quy tắc mới.
- Hai header là **tín hiệu vận hành**, không phải khóa idempotency hay thay thế store retry theo nghiệp vụ.

Nếu ứng dụng kỳ vọng message lỗi được tự dead-letter sau nhiều lần xử lý thất bại, trên quorum queue 4.3+ nên **dùng `basic.reject(tag,true)` cho lỗi xử lý thật sự** khi dựa vào `delivery-limit`. Còn `basic.nack` thích hợp hơn khi message **chưa được xử lý**, ví dụ worker cần trả lại delivery lúc shutdown.

### 8.2. Delivery limit không là retry backoff

Quorum queue có `delivery-limit` (mặc định 20 trong những phiên bản hiện hành). Khi message vượt giới hạn, RabbitMQ có thể dead-letter hoặc loại nó theo cấu hình.

**Giới hạn số lần thất bại không tự tạo delay.** Nếu consumer liên tục reject/requeue rất nhanh, những lần giao lại vẫn có thể gây tải trước khi đạt limit. Với lỗi tạm thời cần backoff, hãy thiết kế retry có delay, ví dụ retry queue có TTL/DLX hoặc scheduler phù hợp.

### 8.3. Lưu ý với classic queue

Classic queue không dùng cùng cơ chế poison-message delivery limit của quorum queue. Không dựa vào `basic.reject` làm một bộ đếm retry mặc định cho classic queue; cần thiết kế **retry policy riêng** hoặc cơ chế lưu trạng thái bên ngoài.

### 8.4. Không đổi reject thành nack chỉ để “cho giống API”

Một refactor từ `basicReject(tag,true)` sang `basicNack(tag,false,true)` có thể **đổi tính chất poison-message handling** của quorum queue 4.3+. Khi nâng cấp broker hoặc client, phải kiểm thử lại:

- `x-delivery-count`/`x-acquired-count`.
- Số lần retry và thời gian giữa các lần retry.
- Thời điểm message vượt `delivery-limit`.
- Cấu hình DLX/DLQ và event `delivery_limit`.
- Tính đúng đắn của idempotency khi redelivery.

## 9. DLX cho delivery bị reject hoặc nack không requeue

Một topology dùng cho bài thực hành:

```mermaid
flowchart LR
    P["Publisher"] --> IN[("lab.ack.work")]
    IN --> C["Consumer manual ack"]
    C -->|"ACK thành công"| OK["Hoàn tất"]
    C -->|"Reject hoặc Nack<br/>requeue=false"| X{"lab.ack.dlx<br/>direct"}
    X -->|"routingKey=failed"| DLQ[("lab.ack.dlq")]
    C -->|"Nack requeue=true"| IN
```

Các điều kiện chính:

1. Tạo exchange dead-letter.
2. Tạo DLQ và binding từ DLX tới DLQ.
3. Cấu hình nguồn queue với `dead-letter-exchange` và `dead-letter-routing-key` qua policy (khuyến nghị) hoặc `x-dead-letter-*` arguments.
4. Đảm bảo quyền/vhost phù hợp và DLQ có khả năng lưu message.
5. Kiểm chứng bằng **Ready/Unacked ở nguồn và số message DLQ**, không chỉ bằng log gọi `basicReject`.

### 9.1. Ví dụ policy của broker

Với queue tên `orders.work` và direct DLX `orders.dlx`:

```bash
rabbitmqctl set_policy orders-dlx '^orders\.work$' \
  '{"dead-letter-exchange":"orders.dlx","dead-letter-routing-key":"failed"}' \
  --apply-to queues --priority 10
```

RabbitMQ khuyến nghị cấu hình dead-letter qua **policy** vì có thể thay đổi mà không cần khai báo lại queue. Ví dụ dùng quoting Bash; với PowerShell cần escaping tương ứng hoặc thao tác qua Management UI.

### 9.2. DLX không phân biệt “reject” với “nack” như mã nghiệp vụ

Khi hai lệnh có `requeue=false` dẫn đến dead-letter, RabbitMQ có thể ghi `x-death.reason=rejected`. Header này **không tự cho biết** lỗi là `INVALID_SCHEMA` hay `DB_TIMEOUT` hoặc phía ứng dụng đã dùng method nào.

Muốn phân loại nguyên nhân chi tiết cần log/trace có `eventId`/`messageId`, metric `reason` ổn định và workflow quarantine/retry. Không phụ thuộc vào việc đặt một header application ở message sau khi consumer nhận: consumer không thể sửa trực tiếp bản đã nằm trong queue chỉ bằng ACK/NACK.

## 10. Bài lab Java: reject một delivery rồi nack nhiều delivery

Mục tiêu kiểm chứng:

1. Publish **A, B, C** tới một source queue mới.
2. Nhận ba delivery qua **một consumer channel**, để cả ba **Unacked**.
3. Gọi `basicReject(tagB, false)`: chỉ B sang DLQ.
4. Gọi `basicNack(tagC, true, true)`: requeue A và C vì B đã được reject.
5. Lấy hai message được giao lại; ACK một, reject một.
6. Kiểm tra source Ready=0, DLQ Ready=2; không khẳng định thứ tự redelivery cố định.

Bài lab dùng **classic queue** để tập trung vào semantics phạm vi tag; phần quorum delivery count được thử riêng ở Mục 14.

### 10.1. Môi trường

Yêu cầu RabbitMQ AMQP 0.9.1 và Java 17+. Ví dụ một broker Docker **lab riêng**:

```bash
docker run -d --name rabbitmq-ack-lab \
  -p 127.0.0.1:5672:5672 \
  -p 127.0.0.1:15672:15672 \
  -e RABBITMQ_DEFAULT_USER=labuser \
  -e RABBITMQ_DEFAULT_PASS=labpass \
  rabbitmq:4.4.1-management
```

Nếu cổng đang được sử dụng, đổi host port và cập nhật client. Không tạo broker/container mới trên tài nguyên chung mà không kiểm soát. `labuser/labpass` chỉ dùng ở máy lab cô lập; production dùng secret, TLS và quyền tối thiểu.

Dependency Maven:

```xml
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.36.0</version>
</dependency>
```

Dependency trên là một ví dụ mốc phiên bản; khi triển khai hãy dùng release được tổ chức hỗ trợ, đối chiếu Java API và broker version tương ứng.

### 10.2. Mã Java có thể chạy như một lớp độc lập

```java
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

public final class RejectAndNackLab {

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername("labuser");
        factory.setPassword("labpass");

        String runId = UUID.randomUUID()
                .toString().substring(0, 8);
        String dlxName = "lab.ack.dlx." + runId;

        try (Connection connection =
                     factory.newConnection("reject-nack-lab");
             Channel setup = connection.createChannel();
             Channel publisher = connection.createChannel();
             Channel consumer = connection.createChannel()) {

            // Chỉ các tài nguyên lab riêng, không dùng queue thật.
            setup.exchangeDeclare(
                    dlxName, BuiltinExchangeType.DIRECT, false);

            // Server-generated, non-durable, exclusive, auto-delete.
            String dlq = setup.queueDeclare(
                    "", false, true, true, null).getQueue();
            setup.queueBind(dlq, dlxName, "failed");

            Map<String, Object> arguments = new HashMap<>();
            arguments.put("x-queue-type", "classic");
            arguments.put("x-dead-letter-exchange", dlxName);
            arguments.put("x-dead-letter-routing-key", "failed");

            String source = setup.queueDeclare(
                    "", false, true, true, arguments).getQueue();

            publisher.confirmSelect();
            for (String id : new String[]{"A", "B", "C"}) {
                AMQP.BasicProperties properties =
                        new AMQP.BasicProperties.Builder()
                                .messageId(id)
                                .contentType("text/plain")
                                .build();
                publisher.basicPublish(
                        "", source, properties,
                        id.getBytes(StandardCharsets.UTF_8));
            }
            publisher.waitForConfirmsOrDie(5000);

            // basicGet(..., false) = manual acknowledgement.
            // Cả ba delivery cùng thuộc channel 'consumer'.
            GetResponse a = getRequired(consumer, source);
            GetResponse b = getRequired(consumer, source);
            GetResponse c = getRequired(consumer, source);

            long tagA = a.getEnvelope().getDeliveryTag();
            long tagB = b.getEnvelope().getDeliveryTag();
            long tagC = c.getEnvelope().getDeliveryTag();

            System.out.printf("tags: A=%d B=%d C=%d%n",
                    tagA, tagB, tagC);

            // Chỉ từ chối delivery B và KHÔNG requeue.
            consumer.basicReject(tagB, false);

            // Từ chối mọi delivery CÒN Unacked có tag <= C.
            // Lúc này chỉ còn A và C, vì B đã reject.
            consumer.basicNack(tagC, true, true);

            // RPC trên cùng channel giúp đọc trạng thái sau khi
            // broker xử lý các frame reject/nack trước đó.
            int ready = consumer.queueDeclarePassive(source)
                    .getMessageCount();
            int deadReady = consumer.queueDeclarePassive(dlq)
                    .getMessageCount();

            require(ready == 2,
                    "Source phải có 2 message được requeue");
            require(deadReady == 1,
                    "DLQ phải có đúng message B ở giai đoạn này");
            System.out.println("After bulk NACK: ready=" + ready
                    + ", DLQ=" + deadReady);

            // Redelivery có thể không giữ nguyên thứ tự A/C.
            GetResponse again1 = getRequired(consumer, source);
            GetResponse again2 = getRequired(consumer, source);

            System.out.println("Redelivery 1 id="
                    + again1.getProps().getMessageId()
                    + " flag="
                    + again1.getEnvelope().isRedeliver());
            System.out.println("Redelivery 2 id="
                    + again2.getProps().getMessageId()
                    + " flag="
                    + again2.getEnvelope().isRedeliver());

            // ACK một, reject một: cuối cùng không còn source Ready.
            consumer.basicAck(
                    again1.getEnvelope().getDeliveryTag(), false);
            consumer.basicReject(
                    again2.getEnvelope().getDeliveryTag(), false);

            int finalReady = consumer.queueDeclarePassive(source)
                    .getMessageCount();
            int finalDlqReady = consumer.queueDeclarePassive(dlq)
                    .getMessageCount();

            require(finalReady == 0,
                    "Source không được còn message Ready");
            require(finalDlqReady == 2,
                    "DLQ phải có 2 message");
            System.out.println("PASS: source Ready="
                    + finalReady + ", DLQ Ready=" + finalDlqReady);

            // Hai queue exclusive/auto-delete tự dọn khi
            // connection đóng. Exchange lab tự đặt tên vẫn tồn tại;
            // xóa nó sau khi đã kiểm chứng nếu muốn dọn sạch.
            System.out.println("Lab DLX: " + dlxName);
        }
    }

    private static GetResponse getRequired(
            Channel channel, String queue) throws Exception {
        GetResponse response = channel.basicGet(queue, false);
        if (response == null) {
            throw new IllegalStateException(
                    "Không còn message ở " + queue);
        }
        return response;
    }

    private static void require(boolean condition, String reason) {
        if (!condition) {
            throw new IllegalStateException(reason);
        }
    }
}
```

**Điều cần hiểu khi đọc code:**

- `setup` khai báo topology; `publisher` gửi với publisher confirms; `consumer` nhận và ACK/NACK. **Không dùng tag từ publisher để xử lý delivery bên consumer**.
- Cả A/B/C dùng **cùng receiving channel**, nên `multiple=true` có phạm vi dễ quan sát.
- `basicReject(tagB,false)` giải quyết B trước; bulk NACK đến C chỉ ảnh hưởng **A và C** đang Unacked.
- `basicNack(tagC,true,true)` requeue A/C; **không thể làm B sống lại**.
- Khi lấy lại hai message, chúng có delivery tags mới. Không tái sử dụng tagA/tagC cũ.
- Hai queue server-named exclusive/auto-delete là tài nguyên **lab tạm**; named DLX là exchange **non-durable** vẫn có thể tồn tại đến khi bị xóa hoặc broker restart. Chỉ xóa exchange của **runId** bạn vừa tạo sau thí nghiệm.
- Source/DLQ được dùng trong phạm vi connection này; nếu muốn quan sát từ Management UI, có thể xem queue nhưng không dùng một connection khác để consume queue exclusive.
- Các bản tin trong lab dùng `AMQP.BasicProperties.Builder` để đặt `messageId` rõ ràng; các event ID được dùng để kiểm chứng message, không phải để thay delivery tag.

**Giới hạn có chủ ý của lab:** chương trình không gọi business database hay chứng minh độ bền sau crash. Lệnh `basicGet` dùng để kiểm chứng thứ tự tag thuận tiện, không phải lời khuyên thay push consumer bằng polling trong mọi hệ thống. Ở production, dùng `basicConsume` hoặc `@RabbitListener` phù hợp workload.

### 10.3. Bảng kết quả mong đợi

| Giai đoạn | Source Ready | Source Unacked | DLQ Ready |
|---|---:|---:|---:|
| Sau publish A/B/C, trước `basicGet` | 3 | 0 | 0 |
| Sau ba `basicGet(autoAck=false)` | 0 | 3 | 0 |
| Sau `basicReject(B,false)` | 0 | 2 | 1 |
| Sau `basicNack(C,true,true)` | 2 | 0 | 1 |
| Sau lấy lại A/C | 0 | 2 | 1 |
| Sau ACK một và reject một | 0 | 0 | 2 |

**Đây là kết quả kỳ vọng trong lab không có consumer khác, không TTL/overflow và topology ổn định.** Nếu bạn chạy nhiều lần trên queue cũ, hoặc dùng queue/chính sách khác, cần đo lại trạng thái thực tế.

### 10.4. Kiểm tra cờ redelivered

Sau bulk nack có requeue, khi broker giao lại A/C, cờ `redelivered` thường được đặt `true`. Đây là tín hiệu rằng message **đã từng được giao**, nhưng không phải số lần được xử lý thành công.

Không dùng `redelivered=false` để kết luận logical event chưa từng được xử lý: publisher có thể retry tạo message mới với cùng `eventId` và initial delivery vẫn có `redelivered=false`.

## 11. Sử dụng basicReject và basicNack trong consumer đẩy bằng callback

Trong ứng dụng thật, consumer nhận message bằng `basicConsume`. Ví dụ minh họa cách phân loại lỗi:

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.DeliverCallback;
import com.rabbitmq.client.Delivery;

final class ValidatingConsumer {
    private final OrderService service;
    private final OrderValidator validator;

    ValidatingConsumer(
            OrderService service, OrderValidator validator) {
        this.service = service;
        this.validator = validator;
    }

    void start(Channel channel) throws Exception {
        channel.basicQos(10);

        DeliverCallback callback = (consumerTag, delivery) -> {
            long tag = delivery.getEnvelope().getDeliveryTag();

            try {
                OrderCreated order =
                        validator.parse(delivery.getBody());

                // Hàm nghiệp vụ phải commit side effect và
                // idempotency marker trước khi ACK.
                service.processOnce(order);
                channel.basicAck(tag, false);

            } catch (InvalidPayloadException invalid) {
                // Payload vĩnh viễn sai; không retry nóng.
                channel.basicReject(tag, false);

            } catch (TransientProcessingException transientError) {
                // Lab: chuyển khỏi queue nguồn để pipeline DLX xử lý.
                // Production: cần phân biệt retry có backoff/DLQ.
                channel.basicNack(tag, false, false);
            }
        };

        channel.basicConsume(
                "orders.work", false, callback, consumerTag -> { });
    }
}
```

`OrderService`, `OrderValidator`, `OrderCreated` và hai loại exception là **thành phần nghiệp vụ cần tự triển khai**. Code chỉ minh họa nơi quyết định acknowledgement. Khi sử dụng tại production:

1. Bảo đảm `processOnce` thực sự có idempotency/transaction.
2. Chỉ ACK sau khi xử lý thành công.
3. Lỗi dữ liệu không được requeue vô hạn.
4. Lỗi transient cần retry có backoff/giới hạn, không chuyển vĩnh viễn sang DLQ mà bỏ quên.
5. Bắt và xử lý ngoại lệ ngoài dự kiến theo chính sách; không `catch(Exception)` rồi ACK để bỏ mất việc.
6. Đảm bảo không có hai thread đồng thời gọi ACK/NACK trên channel mà không có cơ chế phối hợp được kiểm thử.

### 11.1. Có nên dùng bulk NACK trong callback bất đồng bộ không?

Thông thường **không**, trừ khi consumer triển khai một **bộ điều phối lô** có thể biết chính xác tất cả delivery trước mốc tag đang ở trạng thái chưa xử lý.

Giả sử delivery tag 10 đang xử lý lâu, tag 11 đã xử lý xong nhưng chưa ACK, tag 12 thất bại. Lệnh `basicNack(12,true,false)` có thể **dead-letter cả 10 và 11**, dù tác vụ 11 đã side effect thành công. Vì vậy với handler chạy song song, mặc định dùng `multiple=false` và ACK/NACK từng delivery.

## 12. Spring AMQP: manual ack, reject và nack

Spring có hai cách chính:

- **Container AUTO:** framework nhận listener return thành công để ACK, hoặc phân loại exception để quyết định reject/requeue.
- **Container MANUAL:** code listener trực tiếp dùng `Channel.basicAck`, `basicReject`, `basicNack`.

### 12.1. Listener với manual acknowledgement

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;

import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderListener {
    private final OrderValidator validator;
    private final OrderService service;

    public OrderListener(
            OrderValidator validator, OrderService service) {
        this.validator = validator;
        this.service = service;
    }

    @RabbitListener(
            queues = "orders.work",
            ackMode = "MANUAL")
    public void onMessage(Message message, Channel channel)
            throws IOException {

        long tag = message.getMessageProperties().getDeliveryTag();

        try {
            OrderCreated event =
                    validator.parse(message.getBody());
            service.processOnce(event);
            channel.basicAck(tag, false);

        } catch (InvalidPayloadException invalid) {
            channel.basicReject(tag, false);

        } catch (TransientProcessingException transientError) {
            // Minh họa đưa sang DLX/retry pipeline;
            // không requeue trực tiếp vô hạn.
            channel.basicNack(tag, false, false);
        }
    }
}
```

**Không copy thẳng vào production khi chưa có retry topology**: hai nhánh lỗi trên đều có `requeue=false`, nghĩa là nếu queue không có DLX message có thể bị loại. Với lỗi DB tạm thời, cần pipeline retry được cấu hình và kiểm thử.

**Đừng vừa dùng MANUAL ack vừa để code khác ACK cùng tag.** Khi dùng manual mode, trách nhiệm ACK/NACK/reject thuộc listener/application. Nếu lỗi xảy ra trước khi method được gọi (converter, argument resolver), exception handling của container cũng phải được cấu hình để tránh message kẹt hoặc requeue không mong muốn.

### 12.2. Listener AUTO với chính sách exception

```java
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;

@RabbitListener(queues = "orders.work")
public void onEvent(OrderCreated event) {
    try {
        processBusiness(event);
    } catch (InvalidPayloadException invalid) {
        // Yêu cầu container reject không requeue khi handle exception.
        throw new AmqpRejectAndDontRequeueException(
                "Invalid event", invalid);
    }
}
```

Trong Spring AMQP, `AmqpRejectAndDontRequeueException` có thể buộc non-requeue **bất kể `defaultRequeueRejected`**; `ImmediateRequeueAmqpException`/tương đương theo phiên bản có thể dùng trong trường hợp cần requeue. Tuy nhiên, hành vi cuối cùng phụ thuộc error handler, retry interceptor và phiên bản Spring AMQP.

**Khác với manual method:** đoạn AUTO không tự gọi `basicReject`. Container sẽ phát lệnh acknowledgement/reject phù hợp theo kết quả method và exception policy.

### 12.3. Cấu hình container theo môi trường

Ví dụ Spring Boot AMQP 0.9.1:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: labuser
    # Secret từ SPRING_RABBITMQ_PASSWORD
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 10
        concurrency: 2
        max-concurrency: 4
```

- `acknowledge-mode: manual` yêu cầu code xử lý acknowledgement đầy đủ.
- `prefetch: 10` giới hạn số delivery đang Unacked theo consumer phù hợp.
- `concurrency` và `max-concurrency` điều khiển số consumer của **simple** container; **direct container** có thuộc tính khác.
- Nếu annotation listener đã đặt `ackMode="MANUAL"`, cần bảo đảm cách cấu hình trên không mâu thuẫn với listener factory khác.
- Không hard-code password production; sử dụng secret/environment và TLS phù hợp.

### 12.4. Khi Spring có asynchronous listener returns

Nếu listener trả về `CompletableFuture` hoặc kiểu bất đồng bộ khác được framework hỗ trợ, Spring có thể quản lý ACK/NACK sau khi future hoàn tất. Cần dùng acknowledge mode/exception handling theo reference của phiên bản Spring AMQP, không tự ACK quá sớm khi tác vụ async còn đang chạy.

Với listener có nhiều work items chạy song song, **không dùng `multiple=true` chỉ vì trả về nhiều future**. Mỗi delivery có tag riêng và trạng thái độc lập.

## 13. Xử lý theo lô: chọn basic.nack multiple khi nào?

### 13.1. Lô được xử lý tuần tự, tất cả chưa commit

Giả sử consumer đã nhận một lô gồm tag 101–110, chưa ACK và **chưa thực hiện side effect bền nào**. Nếu hệ thống đang dừng hoặc có lỗi môi trường chung, có thể trả lại cả lô trên cùng channel:

```java
long lastTag = 110;
channel.basicNack(lastTag, true, true);
```

Lệnh này yêu cầu requeue **mọi outstanding tag ≤110** trên channel, không giới hạn chỉ 101–110 nếu còn delivery cũ hơn chưa ACK. Vì vậy, nếu dùng kiểu này, phải kiểm tra không có outstanding từ các lô trước.

### 13.2. Một số message đã commit, một số chưa

Giả sử:

```text
Tag 201: đã commit DB, chưa ACK
Tag 202: chưa bắt đầu
Tag 203: đang xử lý
Tag 204: bị lỗi schema
```

**Không dùng** `basicNack(204,true,false)`, vì nó sẽ reject cả tag 201 đã commit và các tác vụ chưa được phân loại.

Hướng an toàn:

```java
channel.basicAck(201, false);        // Hoàn tất 201.
channel.basicNack(202, false, true); // Trả về 202 (theo policy).
// Chờ 203 hoàn tất hoặc xử lý shutdown an toàn.
channel.basicReject(204, false);     // Payload sai vĩnh viễn.
```

Khi code bất đồng bộ, phải có cơ chế bảo đảm những lời gọi này không đụng race với task đang chạy. Nếu không thể điều phối, đóng channel có thể khiến những delivery chưa ACK được requeue, nhưng vẫn cần idempotency cho side effect đã commit mà ACK bị mất.

### 13.3. Từ chối theo lô có ảnh hưởng thứ tự?

Có. Requeue nhiều delivery có thể thay đổi vị trí và lịch phân phối khi queue có nhiều consumer. Không nên hứa global FIFO processing chỉ vì NACK các tag theo thứ tự tăng dần.

Nếu thứ tự trong một aggregate là yêu cầu nghiệp vụ, cân nhắc phân vùng theo key, single active consumer hoặc kiểm soát version khi xử lý, không dựa vào một thao tác bulk nack để “quay về trạng thái trước đó”.

## 14. Thực hành nâng cao: thử delivery limit trên quorum queue

**Chỉ thực hiện trong lab cô lập**, trên RabbitMQ **4.3+**. Cần quorum queue được hỗ trợ và cluster/ứng dụng phù hợp; một quorum queue không đương nhiên trở thành HA trong single-node lab.

### 14.1. Kịch bản

Tạo một queue quorum mới, ví dụ `lab.quorum.poison`, có `delivery-limit=3` (qua policy phù hợp) và một DLX. Publish một message có `eventId` rõ ràng.

Dùng consumer manual ack, so sánh hai vòng thực hành **trên queue/message khác nhau**:

**Thử A:**

```java
channel.basicReject(tag, true);
```

Sau mỗi lần nhận lại, đọc headers liên quan. Với RabbitMQ 4.3+, rejected processing attempts có thể tăng delivery count và đến lúc vượt limit, message được DLX hoặc loại.

**Thử B:**

```java
channel.basicNack(tag, false, true);
```

Với RabbitMQ 4.3+, cách này không tăng poison-message delivery count theo semantics mới; không dựa vào delivery-limit để bảo đảm nó sẽ tự dừng vòng NACK. Dừng thí nghiệm chủ động sau vài lần giao lại.

### 14.2. Lưu ý đo counter

`x-acquired-count` cho biết broker đã gán message cho consumer bao nhiêu lần, **không bảo đảm callback ứng dụng đã chạy thành công từng lần**. `x-delivery-count` theo dõi failure count dùng trong delivery limit. Quan sát cả hai, cộng logs và DLQ status.

**Với RabbitMQ 4.2 trở xuống**, đừng áp dụng kết luận về `basic.nack` giống 4.3+: tài liệu chỉ rõ hành vi đã thay đổi từ 4.3.

### 14.3. Vì sao không biến delivery-limit thành retry scheduler?

Delivery limit là **giới hạn lỗi**, không phải bộ hẹn giờ. Khi tất cả consumer nhanh chóng reject với `requeue=true`, message có thể được giao lại rất nhanh, gây tải trước khi đạt ngưỡng. Dùng delay/backoff và quan sát riêng cho lỗi hạ tầng có thể phục hồi.

## 15. Kịch bản lỗi và cách chẩn đoán

| Hiện tượng | Nguyên nhân có thể | Cách xác minh/sửa |
|---|---|---|
| `PRECONDITION_FAILED - unknown delivery tag` | ACK/NACK trên channel sai, tag đã được xử lý hoặc double-ack | Log channel identity và tag; một delivery chỉ giải quyết một lần |
| Sau `basicReject(tag,false)` message không xuất hiện DLQ | Không có DLX, thiếu binding hoặc đích lỗi | Kiểm tra queue policy, exchange/binding, quyền và DLQ metrics |
| NACK một tag nhưng nhiều message bị mất khỏi Unacked | Vô tình dùng `multiple=true` | Kiểm tra lời gọi `basicNack(tag,true,...)` và tag/channel |
| NACK multiple không tác động message ở channel khác | Đây là semantics **đúng** | Phân biệt tag per-channel; xử lý từng channel riêng |
| Message quay vòng và CPU/log tăng | `requeue=true` cho lỗi vĩnh viễn | Chuyển fatal error sang DLQ, bounded retry/backoff |
| Quorum 4.3+ không hết poison message dù nack liên tục | `basic.nack` requeue không tăng delivery count | Dùng `basic.reject` cho lỗi xử lý thực sự nếu dựa vào delivery-limit |
| Message đã commit DB nhưng lại được giao | ACK mất hoặc channel đóng | Idempotency theo eventId; ACK sau commit |
| Ready rất thấp, Unacked cao | Consumer giữ quá nhiều delivery hoặc bị kẹt | Xem prefetch, concurrency, processing latency |
| Spring listener không chạy mà message cứ lỗi | Converter/argument resolution lỗi trước callback | Dùng raw Message hoặc cấu hình error handler phù hợp |
| Spring listener bị ACK hai lần | Manual ack cùng framework/interceptor tự ACK | Chọn một cơ chế chịu trách nhiệm acknowledgement |
| DLQ tăng vô hạn | Producer gửi invalid, retry sai hoặc xử lý DLQ thiếu | Cảnh báo, phân loại root cause, quota/retention |
| Bulk NACK trong worker đa luồng làm mất công việc | Có delivery đã side effect nhưng chưa ACK | Dùng `multiple=false` và điều phối trạng thái theo tag |

### 15.1. Đừng nhầm publisher confirm NACK với consumer NACK

Khi broker gửi `basic.nack` cho **publisher** trong confirm mode, điều đó báo broker không xử lý thành công một hoặc nhiều lần publish theo confirm semantics; trong ngữ cảnh publisher, `requeue` không phải lựa chọn consumer.

Khi **consumer** gọi `basicNack(...)`, nó tác động lên delivery đã nhận trong queue. Vì vậy metric/dashboard phải phân biệt:

```text
publisher_confirms_nack_total
consumer_negative_ack_total
consumer_requeue_total
dlx_rejected_total
```

Không gộp cả hai vào một số "nack count" rồi suy luận sai nguồn lỗi.

## 16. Quan sát và vận hành

Một hệ thống vận hành tốt cần theo dõi:

| Metric/chỉ số | Câu hỏi |
|---|---|
| `messages_ready` | Message còn chờ được giao có tích lũy không? |
| `messages_unacknowledged` | Delivery bị giữ chưa xác nhận quá lâu không? |
| `consumer_ack_rate` | Tốc độ hoàn tất nghiệp vụ đang giảm không? |
| `consumer_reject_rate` / `consumer_nack_rate` | Có nhiều lỗi/delivery chưa xử lý không? |
| `redeliver_rate` | Message bị giao lại nhiều không? |
| `dlq_ready`, `dlq_oldest_age` | Có thông điệp thất bại chưa triage không? |
| `x-delivery-count` / `x-acquired-count` với quorum | Poison-message policy có hoạt động đúng không? |
| `consumer_count`, `prefetch` | Có đủ worker và giới hạn in-flight hợp lý không? |
| `processing_latency_seconds` | Có bottleneck downstream nào đang gây timeout? |
| `consumer_ack_timeout`, channel closes | Có delivery giữ quá lâu hoặc ack sai tag không? |

Một số lệnh CLI **chỉ đọc**, chạy trên đúng broker/vhost lab:

```bash
rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged consumers
rabbitmqctl list_channels connection number consumer_count \
  messages_unacknowledged
rabbitmqctl list_policies -p /
```

Trên Windows PowerShell, viết một dòng hoặc dùng cú pháp tiếp dòng phù hợp; các dòng ở trên dành cho Bash. Nếu dùng Docker, tiền tố `docker exec rabbitmq-ack-lab` chỉ hợp lệ với container của lab đã tạo.

**Quan sát không nên tạo tải:** việc “Get messages” trong Management UI có thể làm thay đổi trạng thái delivery tùy chế độ ACK/requeue đã chọn. Khi cần kiểm tra chính xác, ưu tiên metric/snapshot và log ứng dụng; không vô tình lấy/ACK message nghiệp vụ thật để quan sát.

## 17. Bài tập và câu hỏi tự kiểm tra

### Bài tập A — Điền bảng tác động của lệnh

Giả sử một channel có các delivery Unacked:

```text
Tag: 10:A, 11:B, 12:C, 13:D, 14:E
```

Hãy dự đoán những message còn Unacked và những message bị tác động sau:

1. `basicReject(12,false)`.
2. `basicNack(14,true,true)`.
3. Một consumer khác dùng channel khác nhận lại một message vừa requeue.

**Đáp án:** bước 1 giải quyết riêng C. Bước 2 requeue A, B, D, E đang Unacked với tag ≤14; **không requeue C**. Bước 3 phát sinh delivery tag mới **trên channel nhận mới**, không dùng tag cũ để ACK.

### Bài tập B — Một lần reject hay nhiều lần nack?

Một worker đã nhận tag 101–110, nhưng tag 102, 104 và 108 đã ACK; tất cả còn lại chưa xử lý. Nếu gọi:

```java
channel.basicNack(110, true, false);
```

Hãy xác định các tag nào bị negative ACK. Vì sao gọi `basicReject(110,false)` cho kết quả khác?

**Đáp án:** 101,103,105,106,107,109,110 bị bulk NACK; 102,104,108 đã ACK nên không bị tác động. `basicReject(110,false)` chỉ xử lý tag 110.

### Bài tập C — Phân loại ba lỗi

Cho ba message:

- M1: `orderId` thiếu, JSON lỗi contract.
- M2: database timeout, message hợp lệ.
- M3: đơn đã hết hạn và nghiệp vụ quyết định từ chối.

Chọn ACK/reject/nack, requeue và DLQ/retry policy cho từng trường hợp, giải thích vì sao.

**Gợi ý:** M1 không tự sửa khi requeue; M2 cần retry có delay/backoff; M3 có thể là kết quả nghiệp vụ bình thường cần commit trạng thái và ACK.

### Bài tập D — So sánh RabbitMQ 4.2 và 4.4

Với quorum queue cùng delivery-limit, giả sử consumer luôn gọi `basicNack(tag,false,true)` cho message thất bại. Vì sao kết quả poison-message limit giữa hai phiên bản có thể khác? Khi nào cần chuyển sang `basicReject(tag,true)`?

### Bài tập E — Mô phỏng ACK bị mất

1. Publish một message và nhận manual.
2. Consumer commit DB rồi đóng connection **trước ACK** trong lab.
3. Consumer khác nhận lại message.
4. Thực hiện idempotency check.
5. ACK sau khi xác nhận side effect đã tồn tại.

Giải thích vì sao một queue không “broadcast hai copy” mà cùng logical event vẫn có thể chạy handler hai lần.

### Bài tập F — Xác minh DLX

1. Cấu hình DLX cho queue test.
2. Reject một message với `requeue=false`.
3. Kiểm tra DLQ Ready, `x-death` và message ID.
4. Gỡ binding DLX trong lab riêng, lặp lại.
5. Nêu vì sao không thể mặc định gọi reject nghĩa là dữ liệu đã được lưu bền ở DLQ.

### Bài tập G — Thiết kế shutdown

Có năm delivery Unacked trên một channel: hai message đã commit nhưng chưa ACK, một đang ghi DB, hai chưa bắt đầu. Bạn có được gọi `basicNack(lastTag,true,true)` ngay không? Viết một phương án shutdown có ACK chính xác, dừng nhận, chờ transaction và idempotency khi phải requeue.

## 18. Checklist production

- [ ] Consumer dùng manual ACK hoặc Spring AUTO quản lý hoàn tất rõ ràng, không bật broker autoAck tùy tiện.
- [ ] Phân biệt lỗi dữ liệu vĩnh viễn, lỗi hạ tầng tạm thời và kết quả nghiệp vụ dự kiến.
- [ ] Chọn `basic.reject` khi cần từ chối **một** delivery; `basic.nack` khi thực sự cần một hoặc nhiều.
- [ ] Cờ `multiple=true` chỉ áp dụng khi biết chính xác mọi outstanding tag ≤ mốc trên **cùng channel**.
- [ ] Không dùng `multiple=true` theo thói quen trong xử lý đa luồng.
- [ ] ACK/NACK/reject trên đúng receiving channel, không double-ack hoặc reuse tag cũ.
- [ ] `requeue=true` được kiểm soát bởi retry/backoff; không tạo vòng lặp nóng.
- [ ] `requeue=false` có DLX/DLQ được cấu hình, quyền/binding và capacity được kiểm thử.
- [ ] Với quorum queue 4.3+, đã xác minh khác biệt `basic.reject` vs `basic.nack` đối với delivery-limit.
- [ ] Khi nâng cấp từ RabbitMQ 4.2, đã kiểm thử lại poison-message behavior.
- [ ] Có idempotency theo eventId/consumer và commit trước ACK.
- [ ] Publisher confirms không bị nhầm với consumer ACK/NACK.
- [ ] Prefetch, concurrency và thời gian ACK được cấu hình theo khả năng downstream.
- [ ] DLQ có retention/ACL, dashboard và quy trình xử lý/replay có kiểm soát.
- [ ] Logs chứa eventId, deliveryTag, channel/consumer identity và error category mà không lộ payload nhạy cảm.
- [ ] Có diễn tập crash sau commit trước ACK, requeue, channel close và shutdown.
- [ ] Không xóa/purge queue hoặc volume production chỉ để thử nghiệm reject/nack.

## 19. Tổng kết và tài liệu chính thức

**Năm điều phải nhớ:**

1. **`basic.reject` chỉ từ chối một delivery; `basic.nack` có thể từ chối một hoặc nhiều delivery** với tham số `multiple`. Bulk NACK chỉ tác động các tag **chưa xác nhận** trên **cùng channel** và không lớn hơn tag chỉ định.
2. **`requeue=true` đưa message trở lại queue**, có thể gây redelivery và retry loop. **`requeue=false`** có thể dead-letter nếu DLX được cấu hình, nếu không message có thể bị loại.
3. **Từ RabbitMQ 4.3, quorum queue phân biệt lỗi xử lý với chưa xử lý:** `basic.reject` requeue tăng delivery failure count; `basic.nack` requeue không làm tăng counter đó. Điều này ảnh hưởng trực tiếp tới `delivery-limit`.
4. **ACK/NACK đúng tag chưa đủ cho exactly-once nghiệp vụ.** Mất kết nối giữa commit và ACK vẫn có thể redeliver; cần idempotency và quy trình xử lý lỗi phù hợp.
5. **Kết quả thật phải đo ở queue và DLQ.** Gọi phương thức từ chối không tự bảo đảm message đã lưu bền ở nơi khác, và số Unacked/Ready có thể thay đổi theo concurrency.

Tham khảo tài liệu chính thức, ưu tiên phiên bản tương ứng với hệ thống:

1. [RabbitMQ — Negative Acknowledgements](https://www.rabbitmq.com/docs/nack): khác nhau giữa `basic.reject` và `basic.nack`, bulk NACK, requeue và tác động tới quorum delivery count.
2. [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): delivery tags, ACK/NACK semantics, multiple, per-channel scope và publishers.
3. [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-letter khi reject/nack requeue=false, TTL, max length và delivery-limit.
4. [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): poison message handling, delivery count/acquired count và thay đổi từ 4.3.
5. [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): consumer lifecycle, acknowledgement timeout và redelivery.
6. [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): giới hạn delivery chưa ACK.
7. [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): sử dụng `Channel`, consume callbacks và channel thread safety.
8. [Spring AMQP — Resilience and Error Recovery](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): `AmqpRejectAndDontRequeueException`, error handlers và requeue policy.
9. [Spring AMQP — Asynchronous Listener Returns](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-returns.html): ACK/NACK khi listener hoàn tất bất đồng bộ.
10. [Spring AMQP — Reference](https://docs.spring.io/spring-amqp/reference/): `@RabbitListener`, MANUAL/AUTO modes và container configuration.

Hiểu chính xác **reject một delivery** và **nack nhiều delivery** là một phần thiết yếu của hệ thống RabbitMQ đáng tin cậy: nó giúp trả đúng message về queue, loại bỏ payload lỗi, quản lý các lô chưa xử lý và tránh vô tình làm mất hoặc xử lý lặp các tác vụ nghiệp vụ.
