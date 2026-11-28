# Mô hình AMQP 0-9-1 và phần mở rộng của RabbitMQ

> **Chương:** Kiến trúc và giao thức  
> **Chủ đề:** Mô hình AMQP 0-9-1 và phần mở rộng của RabbitMQ  
> **Bối cảnh học tập:** Xây dựng hệ thống nhắn tin bất đồng bộ với RabbitMQ, từ exchange, queue, binding và routing đến publisher confirm, consumer acknowledgement, retry, dead-letter, quorum queue, giới hạn tải và vận hành an toàn.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích luồng truyền thông `publisher → exchange → binding → queue → consumer`, vai trò của `connection`, `channel` và `virtual host` trong AMQP 0-9-1.
2. Chọn đúng loại exchange (`direct`, `fanout`, `topic`, `headers`), viết routing key và binding key cho một tình huống thực tế.
3. Phân biệt chức năng chuẩn của AMQP 0-9-1 với các phần mở rộng và đặc điểm triển khai của RabbitMQ.
4. Phân biệt `publisher confirm`, `basic.return` và `consumer acknowledgement` để thiết kế truyền nhận đáng tin cậy.
5. Đọc và giải thích một ví dụ Java AMQP client có khai báo topology, gửi message, xử lý lỗi và dead-letter.

## 1. AMQP 0-9-1 định nghĩa điều gì?

**AMQP 0-9-1 (Advanced Message Queuing Protocol 0-9-1)** là giao thức nhắn tin nhị phân ở tầng ứng dụng. Với RabbitMQ, client giao tiếp với broker qua các lệnh của giao thức để khai báo exchange/queue, thiết lập binding, gửi thông điệp và tiêu thụ thông điệp. AMQP 0-9-1 còn định nghĩa định dạng khung truyền (frame), vòng đời kết nối và những thuộc tính của thông điệp.

Đối tượng gửi thông điệp gọi là **publisher**; đối tượng nhận và xử lý thông điệp gọi là **consumer**. Publisher công bố thông điệp vào **exchange** kèm **routing key**; exchange dựa trên các **binding** để định tuyến vào một hoặc nhiều **queue**. Consumer nhận thông điệp từ queue.

Khái niệm quan trọng: **publisher thông thường gửi đến exchange, không gửi trực tiếp vào queue**. Việc đặt routing key trùng tên queue khi dùng *default exchange* chỉ là một trường hợp định tuyến đặc biệt.

```mermaid
flowchart LR
    P["Publisher / Java service"] -->|"basic.publish(exchange, routingKey)"| E{"Exchange"}
    E -->|"Binding A"| Q1[("Queue: payment")]
    E -->|"Binding B"| Q2[("Queue: analytics")]
    Q1 -->|"basic.deliver"| C1["Payment consumer"]
    Q2 -->|"basic.deliver"| C2["Analytics consumer"]
    C1 -.->|"basic.ack / basic.nack"| Q1
    C2 -.->|"basic.ack / basic.nack"| Q2
```

*Ví dụ:* Dịch vụ đặt hàng phát sự kiện `orders.payment.requested` vào topic exchange `orders.events`. Queue thanh toán đăng ký binding `orders.payment.*` để nhận loại sự kiện liên quan; queue phân tích có thể đăng ký `orders.#` để nhận nhiều nhóm sự kiện. Mỗi queue có vòng đời thông điệp và nhóm consumer độc lập.

**Không nhầm AMQP 0-9-1 với AMQP 1.0:** đây là hai giao thức khác nhau về mô hình và wire protocol; phiên bản 1.0 không đơn thuần là bản nâng cấp tương thích ngược. Một client AMQP 0-9-1 không thể tự đổi cổng hay cấu hình để trở thành client AMQP 1.0. RabbitMQ có thể hỗ trợ cả hai nhưng cần chọn đúng thư viện và cách lập trình cho mỗi giao thức.

## 2. Các thành phần của mô hình

| Thành phần | Vai trò | Điểm dễ nhầm |
|---|---|---|
| **Broker** | Máy chủ RabbitMQ tiếp nhận, định tuyến, lưu giữ và giao thông điệp. | Broker có thể gồm nhiều node trong cluster; AMQP không tự bảo đảm HA cho từng queue. |
| **Virtual host (vhost)** | Không gian tên và ranh giới phân quyền cho exchange, queue, binding. | Hai queue trùng tên ở hai vhost là hai tài nguyên khác nhau. |
| **Connection** | Kết nối mạng dài hạn của client tới broker, thường qua TCP/TLS. | Không nên tạo một TCP connection mới cho mỗi message. |
| **Channel** | Phiên logic được ghép kênh trên một connection; hầu hết lệnh AMQP thực thi trên channel. | Delivery tag và publisher confirm sequence được đánh số trong phạm vi channel; không dùng chung một `Channel` Java giữa các luồng đồng thời. |
| **Exchange** | Điểm nhận message để quyết định nơi định tuyến. | Exchange không phải kho chứa backlog như queue. |
| **Queue** | Nơi message chờ consumer và giữ trạng thái delivery/ack. | Một queue có thể có nhiều consumer cạnh tranh nhận message, không phải mỗi consumer nhận một bản sao. |
| **Binding** | Quy tắc nối exchange tới queue; có thể gắn binding key hoặc arguments. | Binding key không đồng nghĩa với routing key: chúng được so khớp theo loại exchange. |
| **Routing key** | Chuỗi do publisher gửi cùng thông điệp. | Ý nghĩa phụ thuộc exchange type; fanout bỏ qua khóa này. |
| **Message** | Payload dạng byte cùng properties/headers (ví dụ `content-type`, `message-id`, `delivery-mode`). | Broker không tự hiểu cấu trúc JSON hay business semantics của payload. |
| **Consumer** | Subscription nhận delivery từ một queue và xử lý nó. | `basic.consume` đăng ký dòng delivery; `basic.get` chỉ lấy một lần và không nên dùng để polling liên tục. |

### 2.1 Connection, channel và các frame

Client thường mở một connection, thực hiện bắt tay giao thức và xác thực, sau đó tạo một hoặc nhiều channel. Một connection có thể multiplex nhiều channel; mỗi channel có vòng đời và điều kiện lỗi riêng. Hành động khai báo một queue đã tồn tại nhưng có thuộc tính không tương thích có thể gây lỗi `PRECONDITION_FAILED` và broker đóng **channel** liên quan.

Ở mức wire protocol, lệnh AMQP 0-9-1 được đóng vào các frame chính: **method frame** (thao tác như `basic.publish`, `queue.declare`), **content header frame** (properties, kích thước body), **content body frame** (các mảnh payload) và **heartbeat frame** (phát hiện kết nối không hoạt động). Một message lớn có thể dùng nhiều body frame; ứng dụng thường không cần tự ghép các frame này vì thư viện client đã làm.

Lý do cần channel: tái sử dụng connection giúp giảm chi phí tạo TCP/TLS, đồng thời vẫn cô lập nhiều luồng giao tiếp logic. Trong Java client, nhiều thread có thể chia sẻ connection, nhưng **nên dùng channel riêng cho mỗi thread hoặc thành phần có thao tác đồng thời**.

### 2.2 Chu trình gửi và nhận

1. Ứng dụng khai báo exchange và queue bằng các lệnh `exchange.declare`, `queue.declare`; sau đó tạo binding qua `queue.bind`. Trong thực tế, topology có thể do ứng dụng hoặc hệ thống triển khai tạo trước.
2. Publisher gửi message bằng `basic.publish`, chỉ định exchange, routing key, properties và body.
3. Exchange duyệt các binding phù hợp để đưa message tới **0, 1 hoặc nhiều queue**. Một queue được định tuyến tới bởi nhiều binding phù hợp vẫn không vì thế nhận nhiều bản sao của cùng một lần publish.
4. Broker giao message tới consumer bằng `basic.deliver` sau khi client đăng ký `basic.consume`. Consumer có thể xử lý thành công, từ chối hoặc yêu cầu phát lại.
5. Khi bật manual acknowledgement, consumer gửi `basic.ack` sau khi xử lý thành công; nếu kết nối/channel mất trước khi ack, những delivery chưa ack có thể được giao lại.

Hai khái niệm **durable** và **persistent** cần xét riêng. `durable=true` ở queue/exchange nói về tài nguyên sau khi broker khởi động lại; `delivery_mode=2` đánh dấu message persistent trong AMQP 0-9-1. Để bảo vệ dữ liệu khi có lỗi, cần kết hợp cấu hình queue phù hợp với publisher confirm và xử lý ack/idempotency ở ứng dụng.

## 3. Bốn loại exchange cơ bản

| Exchange type | Quy tắc định tuyến | Tình huống điển hình |
|---|---|---|
| `direct` | Routing key phải khớp **chính xác** binding key. | Định tuyến theo tác vụ hay sự kiện cụ thể: `invoice.created`. |
| `fanout` | Gửi tới mọi queue được bind; không xét routing key. | Phát thông báo cùng lúc cho nhiều dịch vụ độc lập. |
| `topic` | Ghép các phân đoạn ngăn bằng dấu chấm; `*` khớp đúng một phân đoạn, `#` khớp không hoặc nhiều phân đoạn. | Nhóm sự kiện: `orders.created`, `orders.payment.failed`. |
| `headers` | So khớp headers theo arguments của binding, thường dùng `x-match=all` hoặc `x-match=any`. | Định tuyến theo metadata khi routing key không thuận tiện. |

Ví dụ với topic exchange `orders.events`:

| Binding key | `orders.created` | `orders.payment.requested` | `orders.payment.failed` |
|---|:---:|:---:|:---:|
| `orders.*` | ✓ | ✗ | ✗ |
| `orders.payment.*` | ✗ | ✓ | ✓ |
| `orders.#` | ✓ | ✓ | ✓ |
| `orders.payment.#` | ✗ | ✓ | ✓ |

`orders.*` không nhận `orders.payment.failed` vì thông điệp có ba phân đoạn; ký tự `*` chỉ khớp **một** phân đoạn. Dùng `#` khi thật sự cần nhận mọi mức con; binding quá rộng dễ tăng lưu lượng ngoài dự kiến.

### Default exchange

RabbitMQ có một exchange mặc định kiểu `direct` với **tên chuỗi rỗng** (`""`). Khi khai báo queue, queue được tự động bind với default exchange bằng chính tên queue làm routing key. Do đó:

```java
channel.basicPublish("", "orders.payment.q", null, payload);
```

sẽ định tuyến tới queue tên `orders.payment.q` nếu queue đó tồn tại và việc publish được cho phép. Đây vẫn là **publish đến exchange**, dù mã có cảm giác như gửi trực tiếp tới queue. Ví dụ dùng default exchange thuận tiện cho tác vụ đơn giản; với kiến trúc sự kiện, exchange có tên riêng thường làm topology dễ mở rộng hơn.

### Khi không có binding phù hợp

- Nếu publisher bật cờ `mandatory=true`, RabbitMQ có thể gửi `basic.return` để báo message không được định tuyến tới queue nào. Ứng dụng phải đăng ký return callback để quan sát.
- Nếu `mandatory=false` và không có cơ chế định tuyến thay thế, message không định tuyến được có thể bị loại bỏ.
- Nếu exchange có **alternate exchange** (một phần mở rộng của RabbitMQ), message không khớp binding có thể được định tuyến tiếp sang exchange dự phòng.
- **Publisher confirm ACK không chứng minh consumer đã xử lý message**. Một message không định tuyến được vẫn có thể được broker confirm sau khi broker xử lý việc định tuyến.

## 4. Các thao tác AMQP 0-9-1 cần nhớ

| Lệnh/khái niệm | Hướng | Công dụng |
|---|---|---|
| `exchange.declare` / `queue.declare` / `queue.bind` | Client → broker | Khai báo topology và nối exchange với queue. |
| `basic.publish` | Publisher → broker | Gửi message tới exchange cùng routing key. |
| `basic.consume` | Client → broker | Đăng ký consumer để broker đẩy các delivery về. |
| `basic.deliver` | Broker → consumer | Giao một message đã được queue chọn cho consumer. |
| `basic.get` | Client ↔ broker | Lấy từng message theo yêu cầu; không phù hợp làm cơ chế tiêu thụ liên tục. |
| `basic.qos` | Consumer client → broker | Giới hạn số delivery chưa ack được phép nhận (prefetch). |
| `basic.ack` | Consumer → broker | Thừa nhận message đã xử lý; trong chế độ publisher confirm, broker cũng dùng tên method này để confirm phía publisher. |
| `basic.reject` | Consumer → broker | Từ chối một delivery, có thể yêu cầu requeue. |
| `basic.return` | Broker → publisher | Trả message không định tuyến được khi điều kiện `mandatory` tương ứng. |

**Ý nghĩa của một message không do AMQP áp đặt.** Ví dụ payload `{"orderId":"A123","event":"PaymentRequested"}` chỉ là bytes; ứng dụng quyết định cách serialize, schema, xử lý trùng và tính nhất quán với cơ sở dữ liệu.

## 5. Ba tín hiệu dễ nhầm: confirm, return và ack

```mermaid
sequenceDiagram
    participant P as Publisher
    participant B as RabbitMQ
    participant C as Consumer
    P->>B: basic.publish(exchange, routingKey, mandatory=true)
    Note over B: Kiểm tra binding; chuyển message vào queue
    B-->>P: Publisher confirm: basic.ack
    B->>C: basic.deliver(deliveryTag, body)
    Note over C: Xử lý nghiệp vụ / lưu DB
    C-->>B: Consumer basic.ack(deliveryTag)
```

Trong ví dụ trên, **hai lệnh `basic.ack` không cùng ý nghĩa** dù trùng tên ở wire protocol:

- **Publisher confirm** trả lời câu hỏi: broker đã nhận trách nhiệm đối với lần publish này chưa? RabbitMQ mở chế độ confirm bằng `confirm.select` (phần mở rộng RabbitMQ so với AMQP 0-9-1 gốc); broker trả ACK/NACK theo số thứ tự publish trên channel. Xử lý publish không phải phép chờ consumer xử lý xong.
- **Consumer acknowledgement** trả lời câu hỏi: consumer có xác nhận đã xử lý delivery không? Với `autoAck=false`, consumer phải gửi `basic.ack` sau bước xử lý thành công hoặc xử lý từ chối có kiểm soát.
- **`basic.return`** trả lời câu hỏi khác: message có bị *unroutable* khi bật `mandatory` không? Với message được return, RabbitMQ gửi `basic.return` **trước** publisher confirm của publish đó. Một publisher cần theo dõi **cả return lẫn confirm** để biết kết quả gửi thực tế.

| Kịch bản | Tín hiệu | Hành động ứng dụng |
|---|---|---|
| Publish đã được queue tiếp nhận | Publisher confirm ACK | Đánh dấu lần gửi đã được broker xử lý; chờ xử lý ở consumer theo quy trình riêng. |
| Broker không thể chịu trách nhiệm publish | Publisher confirm NACK hoặc không có confirm do mất kết nối | Xác định trạng thái chưa biết, retry có kiểm soát; thiết kế chống trùng. |
| Không queue nào nhận và `mandatory=true` | `basic.return`, rồi có thể là confirm ACK | Sửa routing/binding hoặc chuyển thông điệp tới nhánh xử lý lỗi. |
| Consumer xử lý thành công | Consumer `basic.ack` | Broker giải phóng delivery tương ứng. |
| Consumer lỗi tạm thời | `basic.nack`/`basic.reject`, tùy chiến lược | Có thể requeue hoặc chuyển sang retry path có backoff. |
| Consumer không thể xử lý | `basic.reject(requeue=false)` / `basic.nack(requeue=false)` | Nếu queue có DLX, message được dead-letter; nếu không, có thể bị loại bỏ. |

### Delivery tag và quy tắc ack

Mỗi delivery gửi tới consumer có `deliveryTag` tăng trong phạm vi **channel**. Phải ACK/NACK bằng **đúng channel đã nhận delivery**; ack tag từ channel khác là lỗi giao thức. Cờ `multiple=true` trên `basic.ack` có thể thừa nhận hàng loạt delivery chưa ack đến tag được chỉ định; chỉ dùng khi ứng dụng thực sự biết tất cả delivery trước đó đã hoàn tất.

`autoAck=true` giải phóng trách nhiệm giao hàng ngay khi broker giao message cho client, làm tăng rủi ro mất công việc khi process chết giữa lúc xử lý. `autoAck=false` cộng với ack đúng thời điểm giúp hệ thống tiến tới **at-least-once delivery**, đồng nghĩa consumer **có thể nhận trùng**. Vì vậy các thao tác quan trọng nên **idempotent**, ví dụ dùng `messageId`/`eventId` để ghi nhận đã xử lý trong transaction của ứng dụng.

## 6. Phần mở rộng của RabbitMQ nằm ở đâu?

AMQP 0-9-1 cung cấp *extension points* như arguments trong `queue.declare`, headers hoặc các method bổ sung. RabbitMQ dùng các cơ chế đó để cung cấp tính năng ngoài phần lõi của AMQP 0-9-1. Không phải mọi broker AMQP 0-9-1 đều hiểu những tính năng dưới đây.

| Nhóm | Phần mở rộng hoặc hành vi RabbitMQ | Ý nghĩa thực tế |
|---|---|---|
| Tin cậy phía publisher | **Publisher confirms** (`confirm.select`) | ACK/NACK bất đồng bộ cho lần publish, thường hiệu quả hơn giao dịch AMQP khi truyền message. |
| Điều khiển phía consumer | **Negative acknowledgements** (`basic.nack`) | Từ chối một hoặc nhiều delivery; `basic.reject` chuẩn chỉ xử lý một delivery. |
| Điều khiển phía consumer | **Consumer cancellation notification** | Broker thông báo consumer bị hủy từ phía server; client hỗ trợ qua capability `consumer_cancel_notify`. |
| Cân bằng tiêu thụ | **Consumer priorities**, **single active consumer** | Ưu tiên consumer hoặc giữ đúng một consumer đang nhận delivery tại mỗi thời điểm (tính năng, điều kiện phụ thuộc queue type). |
| Điều khiển tải | **Consumer prefetch theo consumer** | RabbitMQ diễn giải `basic.qos(prefetchCount)` theo từng consumer mới trên channel, khác cách hiểu shared prefetch của AMQP 0-9-1 gốc. |
| Điều khiển tài nguyên | **Connection blocked/unblocked notifications** | Broker báo connection bị chặn/tạm mở lại khi áp dụng cơ chế bảo vệ tài nguyên. |
| Định tuyến | **Exchange-to-exchange bindings** | Bind exchange nguồn sang exchange đích để phân tầng định tuyến. |
| Định tuyến | **Alternate exchange** | Chuyển tiếp message không định tuyến được ở exchange chính sang exchange dự phòng. |
| Vòng đời message | **TTL, dead-letter exchange (DLX), queue length limit** | Hết hạn, từ chối hoặc vượt giới hạn có thể dẫn tới loại bỏ/dead-letter. |
| Vòng đời message | **Message priority, queue types** | Cung cấp chính sách ưu tiên và các kiểu lưu giữ khác nhau tùy queue. |
| RPC | **Direct Reply-To** | Nhận phản hồi RPC nhẹ mà không cần tự khai báo một reply queue tạm cho từng request. |
| Hệ sinh thái | **Plugin exchange type** như delayed-message, consistent-hash | Thêm kiểu exchange nếu plugin tương ứng được cài và hỗ trợ; không mặc định thuộc lõi AMQP 0-9-1. |

Khi bắt tay kết nối, RabbitMQ và một số client có thể trao đổi capability như `publisher_confirms`, `basic.nack`, `consumer_cancel_notify`, `exchange_exchange_bindings`. Thư viện RabbitMQ Java client thường che giấu phần lớn chi tiết này sau API. Không nên mặc định một tính năng phần mở rộng chạy tương tự trên mọi broker hỗ trợ AMQP 0-9-1.

### 6.1 Prefetch: khác biệt giao thức và triển khai

Trong mô hình AMQP 0-9-1 gốc, `basic.qos` thường được hiểu là đặt prefetch chung cho các consumer trên channel. RabbitMQ với `global=false` áp giới hạn **riêng cho từng consumer** được đăng ký sau lời gọi tương ứng.

```java
channel.basicQos(20);                // RabbitMQ: tối đa 20 delivery chưa ack cho mỗi consumer
channel.basicConsume("orders.payment.q", false, deliverCallback, cancelCallback);
```

Giới hạn này giúp consumer không bị broker đẩy số message vượt xa khả năng xử lý. Đặt prefetch quá cao có thể làm tăng RAM, kéo dài thời gian giữ message chưa ack và khiến việc phân phối giữa consumer kém đều. **Global/channel prefetch** đã bị RabbitMQ loại khỏi đường khuyến nghị; trong các phiên bản RabbitMQ hiện hành, cấu hình này bị vô hiệu theo mặc định. Vì vậy ví dụ và hệ thống mới nên dùng prefetch theo consumer.

### 6.2 Dead-letter và retry: cơ chế khác nhau

**DLX là exchange thông thường** được gắn làm đích dead-letter của một queue. Khi có sự kiện như reject/nack với `requeue=false`, message hết TTL, queue vượt giới hạn độ dài hoặc một số điều kiện của quorum queue, broker có thể republish message qua DLX.

```mermaid
flowchart LR
    X["orders.events"] --> Q[("orders.payment.q")]
    Q --> C["Payment consumer"]
    C -->|"ACK"| OK["Hoàn tất"]
    C -->|"Reject / NACK requeue=false"| D{"orders.dlx"}
    D --> DLQ[("orders.payment.dlq")]
    DLQ --> OPS["Kiểm tra / xử lý lại có kiểm soát"]
```

**Dead-letter không tự động đồng nghĩa với retry sau vài giây.** Muốn thử lại có backoff cần thiết kế một retry path (ví dụ queue TTL + DLX ngược về queue xử lý, scheduler, hoặc cơ chế trì hoãn được queue/plugin hỗ trợ), đếm số lần thử và có ngưỡng dừng. Requeue ngay liên tục có thể tạo vòng lặp gây nóng CPU và làm nghẽn queue.

RabbitMQ khuyến nghị cấu hình DLX bằng **policy** thay vì hardcode các `x-arguments` khi triển khai lâu dài, vì policy có thể thay đổi mà không phải khai báo lại queue. Một số tham số mang tính cấu trúc (ví dụ queue type, single active consumer) vẫn phải đặt khi tạo queue.

### 6.3 Quorum queue, classic queue và stream

Ba cấu trúc phục vụ mục đích khác nhau:

- **Classic queue:** queue truyền thống, phù hợp workload thông thường với cấu hình độ bền và tính năng tương ứng; không coi một classic queue đơn lẻ là queue được nhân bản giữa các node.
- **Quorum queue:** queue bền vững và được nhân bản theo đồng thuận **Raft**, thích hợp với các hàng đợi nghiệp vụ quan trọng cần HA. Có thể khai báo bằng `x-queue-type=quorum`. Publisher confirm chỉ được phát sau khi điều kiện chấp nhận của quorum được đáp ứng; cần cân nhắc chi phí lưu trữ và độ trễ.
- **Stream:** log append-only dùng offset để đọc lại và phân phối dữ liệu theo mô hình stream; khác với semantics xóa công việc sau ack của queue thông thường. Có thể tích hợp với AMQP 0-9-1 cho một số thao tác, nhưng cần phân biệt giới hạn của giao thức này với **RabbitMQ Stream Protocol**.

**Single active consumer** trên classic/quorum queue có thể bật bằng `x-single-active-consumer=true` khi khai báo queue, giúp chỉ một consumer nhận message tại một thời điểm và chuyển vai trò khi consumer đó mất. Với stream, tính năng tương đương có semantics khác và cần dùng client giao thức stream phù hợp; không áp cùng một `x-argument` AMQP 0-9-1 lên stream rồi kỳ vọng có SAC.

## 7. Ví dụ Java: khai báo topology và publish có confirm

Giả sử hệ thống thanh toán có topology:

- `orders.events`: durable topic exchange nhận sự kiện đơn hàng.
- `orders.payment.q`: durable quorum queue bind bằng `orders.payment.*`.
- `orders.dlx`: durable direct exchange tiếp nhận dead-letter.
- `orders.payment.dlq`: durable queue lưu message không xử lý được, bind bằng `dead.payment`.

Sử dụng thư viện **RabbitMQ Java Client** (`com.rabbitmq:amqp-client`). Ví dụ dưới đây chạy với broker thử nghiệm tại `localhost:5672`; trong hệ thống thực, cấu hình host, credentials, TLS và vhost từ môi trường triển khai.

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.Map;

public class PublishOrderEvent {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            // Khai báo nguồn và đích của dead-letter trước.
            channel.exchangeDeclare("orders.events", BuiltinExchangeType.TOPIC, true);
            channel.exchangeDeclare("orders.dlx", BuiltinExchangeType.DIRECT, true);
            channel.queueDeclare("orders.payment.dlq", true, false, false, null);
            channel.queueBind("orders.payment.dlq", "orders.dlx", "dead.payment");

            Map<String, Object> queueArgs = new HashMap<>();
            queueArgs.put("x-queue-type", "quorum");
            queueArgs.put("x-dead-letter-exchange", "orders.dlx");
            queueArgs.put("x-dead-letter-routing-key", "dead.payment");

            channel.queueDeclare("orders.payment.q", true, false, false, queueArgs);
            channel.queueBind("orders.payment.q", "orders.events", "orders.payment.*");

            // Confirm: RabbitMQ xác nhận việc tiếp nhận lần publish.
            channel.confirmSelect();

            // Return: thông báo khi mandatory publish không tìm thấy queue đích.
            channel.addReturnListener(returned ->
                System.err.println("Unroutable routingKey=" + returned.getRoutingKey())
            );

            String json = "{\"eventId\":\"evt-001\",\"orderId\":\"A123\"}";
            byte[] body = json.getBytes(StandardCharsets.UTF_8);

            AMQP.BasicProperties properties = new AMQP.BasicProperties.Builder()
                .contentType("application/json")
                .deliveryMode(2)       // persistent message
                .messageId("evt-001")  // consumer dùng để chống xử lý trùng
                .build();

            channel.basicPublish(
                "orders.events",
                "orders.payment.requested",
                true,                // mandatory
                properties,
                body
            );

            // Cách đơn giản để học; production thường dùng confirm bất đồng bộ.
            channel.waitForConfirmsOrDie(5_000);
            System.out.println("Broker đã confirm lần publish");
        }
    }
}
```

**Đọc kết quả:** message `orders.payment.requested` khớp binding `orders.payment.*` nên được định tuyến tới `orders.payment.q`. Khi consumer từ chối với `requeue=false`, RabbitMQ dùng DLX đã cấu hình để đưa message sang `orders.payment.dlq`.

Ví dụ hardcode `x-dead-letter-*` nhằm minh họa trực tiếp quan hệ giữa queue và DLX; khi vận hành nên ưu tiên policy. **Không khai báo lại queue hiện có với bộ arguments khác**: RabbitMQ có thể từ chối khai báo do sai tính tương đương thuộc tính và đóng channel. Với quy trình triển khai thực, topology nên do một thành phần quản lý nhất quán.

### Consumer dùng manual acknowledgement

Đoạn sau giả định queue đã được tạo. Consumer giữ connection/channel trong suốt vòng đời nhận message; việc in payload chỉ đại diện cho khối xử lý nghiệp vụ, cần thay bằng thao tác thật có idempotency.

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;

public class ConsumePayment {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        Connection connection = factory.newConnection();
        Channel channel = connection.createChannel();
        channel.basicQos(20);

        channel.basicConsume("orders.payment.q", false, (consumerTag, delivery) -> {
            long tag = delivery.getEnvelope().getDeliveryTag();

            try {
                String payload = new String(
                    delivery.getBody(), StandardCharsets.UTF_8
                );

                // Demo: thay bằng xử lý nghiệp vụ + kiểm tra idempotency.
                if (payload.isBlank()) {
                    throw new IllegalArgumentException("Empty payload");
                }
                System.out.println("Processed: " + payload);
                channel.basicAck(tag, false);

            } catch (Exception e) {
                // requeue=false: message đi tới DLX nếu queue được cấu hình.
                System.err.println("Processing failed: " + e.getMessage());
                channel.basicNack(tag, false, false);
            }
        }, consumerTag -> System.out.println("Consumer cancelled: " + consumerTag));

        System.out.println("Đang nhận message. Nhấn Enter để kết thúc.");
        System.in.read();
        channel.close();
        connection.close();
    }
}
```

**Vì sao phải ACK sau xử lý?** Nếu ACK trước khi lưu giao dịch và process chết, broker đã coi công việc hoàn tất. ACK sau khi xử lý làm hệ thống chịu được lỗi tốt hơn nhưng có tình huống giao dịch đã commit rồi kết nối mất trước ACK; broker có thể giao lại. Hãy dùng `eventId`/`messageId` để kiểm tra trùng trong cùng cơ chế nhất quán với nghiệp vụ.

**Vì sao không retry bằng `basicNack(tag, false, true)` mãi mãi?** Việc này đưa message trở lại queue mà không có thời gian chờ, có thể lặp vô hạn với dữ liệu lỗi. Cần phân biệt lỗi vĩnh viễn (DLQ) và lỗi tạm thời (retry có backoff và giới hạn).

## 8. Tình huống thiết kế: nhiều dịch vụ cùng quan tâm một sự kiện

Yêu cầu: khi đơn hàng hoàn tất thanh toán, dịch vụ giao hàng và dịch vụ phân tích đều cần biết. Nhưng mỗi hệ thống có tốc độ xử lý và rủi ro lỗi khác nhau.

**Thiết kế:** publisher đưa `orders.payment.completed` vào topic exchange `orders.events`. Tạo hai queue khác nhau:

| Queue | Binding | Consumer | Lợi ích |
|---|---|---|---|
| `shipping.payment.q` | `orders.payment.completed` | Shipping service | Có thể retry/DLQ độc lập nếu gọi đơn vị vận chuyển lỗi. |
| `analytics.orders.q` | `orders.#` | Analytics service | Nhận nhiều sự kiện đơn hàng để cập nhật thống kê; tải không làm mất delivery đang chờ ở Shipping. |

Nếu thay hai queue bằng **một queue có hai consumer**, mỗi message thông thường chỉ đến **một trong hai** consumer (competing consumers), khiến Shipping hoặc Analytics thiếu dữ liệu. Với pub/sub, dùng **queue riêng cho mỗi nhóm nghiệp vụ**.

Thêm một consumer thứ hai cho `shipping.payment.q` giúp phân phối tải giữa các worker vận chuyển; nó không tạo một bản sao sự kiện cho mỗi worker.

## 9. Các lỗi thiết kế thường gặp và cách phát hiện

| Dấu hiệu | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Publisher được confirm nhưng consumer không thấy message | Không có binding phù hợp; message không được route; consumer đang đọc queue/vhost khác. | Bật `mandatory` và return callback; kiểm tra exchange, binding, queue, vhost. |
| Message bị xử lý hai lần | Consumer đã commit nghiệp vụ nhưng ACK thất bại hoặc connection đứt. | Xử lý idempotent, dùng event ID/deduplication và transaction phù hợp. |
| `messages_unacknowledged` tăng kéo dài | Consumer xử lý chậm, quên ACK hoặc prefetch quá cao. | Kiểm tra thời gian xử lý, lỗi trong callback, prefetch và số worker. |
| Một message lỗi liên tục bị đưa lại | `requeue=true` không có backoff hoặc điều kiện dừng. | Retry có giới hạn, phân loại lỗi, DLQ và theo dõi số lần phát lại. |
| Channel đột ngột đóng sau khi khởi động | Khai báo exchange/queue trùng tên nhưng khác type, durability hoặc arguments. | So sánh cấu hình hiện hữu, quản lý topology tập trung và migrate có chủ đích. |
| Không gửi được khi broker thiếu tài nguyên | RabbitMQ áp dụng flow control/connection blocked do memory/disk alarm. | Theo dõi alarms, tồn đọng, tốc độ publish/consume; điều tiết publisher. |
| Triển khai thêm node nhưng queue vẫn mất khả dụng | Nhầm cluster với replication của từng queue. | Chọn queue type và replication phù hợp, kiểm tra quorum/leader và kế hoạch lỗi node. |

Trong vận hành, nên quan sát tốc độ publish/deliver/ack, `messages_ready`, `messages_unacknowledged`, redelivery, consumer count, channel/connection count, memory/disk alarms và trạng thái publisher confirms. Cấu hình **TLS**, tài khoản ứng dụng riêng và quyền `configure`/`write`/`read` theo vhost để tránh cho mọi dịch vụ quyền quản trị toàn bộ broker.

## 10. Tự kiểm tra hiểu bài

1. Vì sao `basic.publish("", "my-queue", ...)` vẫn là gửi tới exchange?
2. Queue bind bằng `orders.*` có nhận `orders.payment.failed` không? Cần binding nào nếu muốn nhận mọi sự kiện con của `orders`?
3. Publisher nhận confirm ACK nhưng không có consumer nào nhận được message: tình huống nào giải thích được?
4. Khi xử lý database thành công nhưng ACK mất trên đường truyền, vì sao consumer có thể nhận cùng message lần nữa?
5. `basic.nack(requeue=false)` khác gì với `basic.nack(requeue=true)` và DLX có vai trò gì?
6. Hai consumer của hai hệ thống khác nhau có nên cùng `basic.consume` trên một queue nếu cả hai đều cần mọi sự kiện?
7. Quorum queue khác gì classic queue trong bài toán chịu lỗi node, và vì sao vẫn cần publisher confirm?

**Gợi ý đáp án:** (1) Tên rỗng chỉ default direct exchange có binding theo tên queue. (2) Không; dùng `orders.#`. (3) Binding không khớp, sai vhost/queue, hoặc message bị định tuyến tới nơi khác; confirm không xác nhận consumer. (4) Redelivery trong semantics at-least-once, cần idempotency. (5) `false` dead-letter/loại bỏ, `true` requeue; DLX là exchange nhận message dead-letter. (6) Không, phải dùng queue riêng cho từng nhóm nghiệp vụ. (7) Quorum dùng Raft replication, nhưng publisher vẫn cần confirm để biết broker nhận trách nhiệm.

## Tài liệu tham khảo

Các tài liệu chính thức của RabbitMQ để đào sâu từng cơ chế:

- [AMQP 0-9-1 Model Explained](https://www.rabbitmq.com/tutorials/amqp-concepts) — mô hình exchange, binding, queue, routing.
- [AMQP 0-9-1 Protocol Extensions](https://www.rabbitmq.com/docs/extensions) — danh mục phần mở rộng của RabbitMQ.
- [Compatibility and Conformance](https://www.rabbitmq.com/docs/specification) — phân biệt AMQP 0-9-1 và AMQP 1.0.
- [Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms) — hai chiều xác nhận và điều kiện confirm.
- [Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch) — semantics prefetch của RabbitMQ.
- [Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx) — nguyên nhân dead-letter, cấu hình policy và arguments.
- [Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues) — queue dựa trên Raft, lưu trữ và tính sẵn sàng.
- [Consumers](https://www.rabbitmq.com/docs/consumers) — single active consumer và quản lý subscription.

> **Kết nối kiến thức:** AMQP 0-9-1 cung cấp ngôn ngữ giao tiếp giữa publisher, broker và consumer; RabbitMQ mở rộng ngôn ngữ đó và hiện thực các loại queue, chính sách định tuyến, cơ chế xác nhận và quản lý tài nguyên. Thiết kế đáng tin cậy đòi hỏi hiểu ranh giới trách nhiệm của cả **broker** lẫn **ứng dụng**.

