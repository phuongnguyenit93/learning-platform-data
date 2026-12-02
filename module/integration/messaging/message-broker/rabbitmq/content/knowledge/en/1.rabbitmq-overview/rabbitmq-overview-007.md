# Phân biệt lệnh, sự kiện và thông điệp phản hồi trong RabbitMQ

## 1. Vì sao cần phân biệt?

Khi xây dựng hệ thống nhắn tin bất đồng bộ với RabbitMQ, ta thường gặp ba câu nói có vẻ giống nhau:

- **Lệnh (command):** “Hãy giữ 2 sản phẩm cho đơn hàng O-102.”
- **Sự kiện (event):** “Đơn hàng O-102 đã được tạo.”
- **Thông điệp phản hồi (reply/response):** “Yêu cầu kiểm tra tồn kho của O-102 đã trả về kết quả `AVAILABLE`.”

Cả ba đều có thể được biểu diễn bằng một AMQP message và chuyển qua exchange, queue, binding. **RabbitMQ không tự phân loại message thành command, event hay reply.** Sự khác biệt đến từ *ý định nghiệp vụ, hợp đồng dữ liệu, phía nhận và cách xử lý*, chứ không phải từ một loại queue hay một trường bắt buộc riêng của broker.

Nhận diện đúng ba loại thông điệp giúp thiết kế rõ trách nhiệm giữa các dịch vụ, chọn routing phù hợp, xác định ai cần xử lý, biết khi nào cần chờ kết quả và tránh xử lý trùng khi RabbitMQ giao lại message.

### Kết quả học tập

Sau bài này, bạn có thể:

1. Nhận ra command, event và reply từ câu diễn đạt cùng ngữ cảnh nghiệp vụ.
2. Giải thích ai là người nhận có trách nhiệm với từng loại message.
3. Chọn mô hình exchange–queue–binding hợp lý để gửi lệnh, phát sự kiện và trả lời request.
4. Minh họa cả ba loại bằng Java/Spring AMQP.
5. Phân biệt phản hồi nghiệp vụ với publisher confirm và consumer acknowledgement.
6. Xử lý các tình huống thường gặp: message trùng, thiếu reply, timeout, retry và nhiều subscriber.

## 2. Nhắc lại cách RabbitMQ chuyển message

Trong AMQP 0-9-1, publisher thường gửi message đến **exchange** cùng **routing key**; exchange dựa vào các **binding** để định tuyến đến một hoặc nhiều **queue**. Consumer nhận message từ queue và xử lý. Với mô hình dùng exchange mặc định, publisher cũng có thể gửi trực tiếp theo tên queue qua routing key.

~~~text
Publisher ──(message + routing key)──> Exchange
                                         │
                                (binding/routing)
                                         │
                                  Queue A / Queue B
                                         │
                                      Consumer
~~~

Ba exchange thường gặp:

| Exchange | Cách định tuyến | Ví dụ sử dụng |
| --- | --- | --- |
| `direct` | Routing key phải khớp binding key | Gửi yêu cầu đến queue của dịch vụ tồn kho |
| `topic` | Routing key khớp mẫu như `order.*` hoặc `order.#` | Chia sẻ sự kiện cho các dịch vụ quan tâm |
| `fanout` | Phát đến tất cả queue được bind, bỏ qua routing key | Phát thông báo cho nhiều nhóm độc lập |

**Lưu ý:** Exchange không phải nơi các consumer thường trực tiếp lấy message; consumer đọc từ **queue**. Hai consumer cùng đọc *một queue* thường chia nhau các lượt giao message (competing consumers). Nếu **hai dịch vụ đều phải nhận mỗi sự kiện**, mỗi dịch vụ cần một queue riêng được bind đến exchange phát sự kiện.

## 3. So sánh nhanh ba loại thông điệp

| Tiêu chí | Command (lệnh) | Event (sự kiện) | Reply/Response (phản hồi) |
| --- | --- | --- | --- |
| Ý nghĩa | Yêu cầu một hành động **chưa thực hiện** | Thông báo một việc **đã xảy ra** | Trả kết quả cho **một yêu cầu trước đó** |
| Cách đặt tên | Động từ mệnh lệnh: `ReserveInventory`, `CreateInvoice` | Sự thật ở quá khứ: `OrderPlaced`, `InventoryReserved` | Tên/kết quả yêu cầu: `InventoryLookupResult` |
| Ai phát? | Bên cần người khác thực hiện việc | Bên sở hữu sự thật nghiệp vụ | Bên xử lý request |
| Ai nhận? | Một **vai trò xử lý logic** chịu trách nhiệm; có thể có nhiều instance dùng chung queue | Không hoặc nhiều subscriber quan tâm; mỗi subscriber độc lập có queue riêng | Bên gửi request tương ứng |
| Kỳ vọng | Công việc được xử lý hoặc báo thất bại theo hợp đồng | Subscriber tự phản ứng nếu cần; publisher không yêu cầu họ trả lời | Có thể đối chiếu với request nhờ `correlationId` |
| Kiểu kết nối | Thường gửi một chiều, có thể có kết quả bất đồng bộ | Phát thông tin một chiều, thường hỗ trợ mở rộng subscriber | Request/reply; có timeout và đôi khi phải chờ |
| Rủi ro điển hình | Thực hiện lặp khi retry, lệnh không có nơi xử lý | Subscriber bỏ sót hoặc xử lý sự kiện hai lần | Reply đến muộn, mất reply, timeout, nhầm reply giữa các request |

Một quy tắc đọc nhanh:

- **“Hãy làm X”** → thường là *command*.
- **“X đã xảy ra”** → thường là *event*.
- **“Đây là kết quả cho yêu cầu Y”** → thường là *reply*.

Tên message gợi ý ý nghĩa nhưng **không đủ để xác định ngữ nghĩa**. Ví dụ, `PaymentCompleted` có thể là event hợp lệ; nếu producer gửi `PaymentCompleted` để *ra lệnh* cho dịch vụ thanh toán thực hiện giao dịch, cách đặt tên đang gây hiểu lầm.

## 4. Command — yêu cầu một bên thực hiện hành động

### 4.1. Bản chất và chủ thể chịu trách nhiệm

Giả sử `Order Service` cần dịch vụ kho giữ hàng cho đơn O-102. Nó gửi command `ReserveInventory` có thể chứa:

~~~json
{
  "messageId": "cmd-8f31",
  "type": "ReserveInventory",
  "orderId": "O-102",
  "sku": "SKU-RED-01",
  "quantity": 2,
  "requestedAt": "2026-11-28T04:20:00Z"
}
~~~

Trong ví dụ này, **Inventory Service** là bên có trách nhiệm xử lý. Hệ thống có thể chạy nhiều instance Inventory Service cùng đọc queue `inventory.reserve` để tăng công suất; mỗi lần giao message từ queue sẽ chỉ được giao cho một consumer tại một thời điểm, dù RabbitMQ vẫn có thể giao lại khi chưa được acknowledgement.

Command thường mô tả *điều cần làm*, nên các câu hỏi cần trả lời là:

- Dịch vụ nào có quyền và trách nhiệm thực thi?
- Nếu lệnh được gửi lại hoặc RabbitMQ giao lại, hành động có an toàn không?
- Người gửi cần biết “đã nhận yêu cầu”, “đã xử lý xong” hay chỉ biết kết quả cuối ở bước khác?
- Thất bại do dữ liệu nghiệp vụ (`OUT_OF_STOCK`) khác gì lỗi tạm thời (mất kết nối cơ sở dữ liệu)?

**Một command không mặc định đảm bảo thành công.** Ví dụ `ReserveInventory` có thể bị từ chối do hết hàng. Handler có thể phát `InventoryReservationRejected` như một event, trả response thất bại, hoặc dùng cơ chế kết quả khác đã được thống nhất.

### 4.2. Routing thường dùng

Một thiết kế đơn giản:

~~~text
Order Service
    │  command: ReserveInventory
    │  routing key: inventory.reserve
    ▼
Direct exchange: app.direct
    │  binding: inventory.reserve
    ▼
Queue: inventory.reserve
    │
    ├── Inventory instance 1
    └── Inventory instance 2     (cùng một nhóm xử lý logic)
~~~

Dùng `direct` exchange thường dễ hiểu vì command hướng đến một khả năng cụ thể. Tuy nhiên, RabbitMQ không bắt buộc command phải dùng `direct`; topology cụ thể có thể khác miễn là hợp đồng rõ ràng.

**Tránh broadcast một command có tác động phụ** đến nhiều queue độc lập nếu chủ đích chỉ là thực hiện hành động một lần. Ví dụ fanout `ChargeCreditCard` cho ba dịch vụ có thể dẫn đến ba lần thu tiền.

### 4.3. Cần chống trùng lặp

RabbitMQ có thể giao lại một command chưa được consumer xác nhận xử lý. Vì vậy, command có tác động như trừ tiền, giữ hàng, xuất hóa đơn cần **idempotency**: xử lý lặp cùng một yêu cầu không gây thêm tác động.

Một cách phổ biến là sử dụng `messageId` hoặc `idempotencyKey` ổn định, lưu dấu yêu cầu đã xử lý trong cơ sở dữ liệu của consumer và phối hợp việc lưu dấu với thao tác nghiệp vụ trong một transaction. Không nên dựa vào việc consumer “chắc chỉ nhận một lần”.

## 5. Event — thông báo một sự thật đã xảy ra

### 5.1. Bản chất và tính mở rộng

Sau khi Order Service lưu đơn hàng thành công, nó có thể phát `OrderPlaced`:

~~~json
{
  "eventId": "evt-61a2",
  "type": "OrderPlaced",
  "version": 1,
  "orderId": "O-102",
  "totalAmount": 450000,
  "currency": "VND",
  "occurredAt": "2026-11-28T04:20:03Z"
}
~~~

Đây là **sự thật đã xảy ra**; publisher không chỉ đạo subscriber phải làm việc cụ thể nào. Billing Service có thể tạo hóa đơn, Notification Service có thể gửi email, Analytics Service có thể cập nhật dashboard. Các subscriber có thể được thêm sau mà không phải sửa luồng tạo đơn hàng, miễn là hợp đồng sự kiện đủ ổn định.

~~~text
Order Service
    │  event: OrderPlaced
    │  routing key: order.placed
    ▼
Topic exchange: domain.events
    ├── binding: order.placed ──> billing.order.placed ──> Billing Service
    ├── binding: order.placed ──> notify.order.placed  ──> Notification Service
    └── binding: order.#      ──> analytics.orders     ──> Analytics Service
~~~

Ba queue nhận **ba bản phân phối độc lập** của sự kiện. Nếu Billing Service mở thêm một instance và cả hai instance cùng đọc queue `billing.order.placed`, chúng **chia việc** trong queue đó; đó không phải hai subscriber độc lập cùng xử lý mọi sự kiện.

### 5.2. Event không phải lời mời gọi xử lý bắt buộc

Một subscriber có thể bỏ qua một loại event, xử lý theo nghiệp vụ riêng hoặc tạm ngừng hoạt động. Publisher không nên chờ đồng bộ cho đến khi tất cả subscriber hoàn tất mới xem một event là “đã xảy ra”.

Cần phân biệt:

- `OrderPlaced`: đơn hàng đã được tạo, là event.
- `SendOrderConfirmationEmail`: yêu cầu hệ thống email gửi xác nhận, là command.
- `OrderConfirmationEmailSent`: email đã được gửi, là event.
- `SendEmailResult` trả trực tiếp cho request gốc: reply.

Một event đôi khi có tên giống kết quả của command, chẳng hạn `InventoryReserved` sau `ReserveInventory`. **Nó vẫn là event** nếu thông báo một trạng thái đã xảy ra cho các bên quan tâm, không phải một reply chỉ dành riêng cho người yêu cầu.

### 5.3. Hợp đồng sự kiện

Event nên mang đủ dữ liệu cho subscriber hiểu ngữ cảnh, nhưng tránh chia sẻ thông tin nhạy cảm hoặc nội bộ không cần thiết. Các trường thường hữu ích gồm:

| Trường | Vai trò |
| --- | --- |
| `eventId` | Phát hiện sự kiện xử lý trùng |
| `type`, `version` | Xác định loại và phiên bản schema |
| `aggregateId` / `orderId` | Liên kết với đối tượng nghiệp vụ |
| `occurredAt` | Thời điểm sự kiện xảy ra trong nghiệp vụ |
| `correlationId` / `causationId` (nếu cần) | Truy vết một chuỗi xử lý qua nhiều dịch vụ |

Không nên sửa ý nghĩa một event cũ theo cách làm subscriber đang chạy hiểu sai. Khi cần, quản lý phiên bản schema và quy tắc tương thích.

**Chú ý mốc “đã xảy ra”:** nếu chỉ mới gửi yêu cầu tạo đơn nhưng chưa lưu thành công thì phát `OrderPlaced` là sai ý nghĩa. Với hệ thống phải cập nhật database và phát event bền vững, có thể dùng **transactional outbox** để tránh trường hợp database đã commit nhưng tiến trình chết trước khi publish.

## 6. Reply/Response — kết quả cho một request cụ thể

### 6.1. Reply khác với event ở điểm nào?

Một request có thể hỏi tồn kho hiện tại:

~~~json
{
  "requestId": "req-903",
  "type": "LookupInventory",
  "sku": "SKU-RED-01"
}
~~~

Dịch vụ kho trả kết quả:

~~~json
{
  "requestId": "req-903",
  "type": "InventoryLookupResult",
  "sku": "SKU-RED-01",
  "availableQuantity": 15
}
~~~

Reply **đối chiếu với một request**, vì vậy không nhất thiết cần phát cho mọi subscriber. Bên gửi request thường chờ đúng kết quả tương ứng và giới hạn thời gian chờ.

Các thuộc tính AMQP thường dùng là:

- `reply-to`: địa chỉ mà requester muốn nhận reply.
- `correlation-id`: giá trị giúp requester biết reply thuộc request nào.
- `message-id`: định danh riêng của message nếu ứng dụng cần theo dõi.
- `expiration` / thời hạn ứng dụng và timeout phía requester: giúp kiểm soát request đã quá hạn (phải cấu hình phù hợp, không coi là bảo đảm tuyệt đối).

`reply-to` và `correlation-id` là **thuộc tính AMQP message**; trường `requestId` trong JSON ở ví dụ trên là **trường hợp đồng nghiệp vụ**. Hai mức có thể phối hợp nhưng không bắt buộc có tên hoặc giá trị giống nhau.

### 6.2. Luồng request/reply qua RabbitMQ

~~~mermaid
sequenceDiagram
    participant O as Order Service
    participant R as RabbitMQ
    participant I as Inventory Service
    O->>R: Request LookupInventory (reply-to, correlation-id)
    R->>I: Giao request từ inventory.lookup
    I->>I: Tra cứu tồn kho
    I->>R: Reply InventoryLookupResult
    R-->>O: Chuyển reply tới reply-to
    Note over O: Ghép reply với request và kiểm tra timeout
~~~

Trong RPC thủ công, requester gửi request kèm `reply-to` và `correlation-id`. Responder đọc `reply-to` để biết địa chỉ gửi kết quả và trả lại `correlation-id` để requester ghép cặp. **Không thể suy luận hoàn thành xử lý chỉ từ consumer ack hoặc publisher confirm.**

Spring AMQP cung cấp `RabbitTemplate.convertSendAndReceive(...)` để quản lý request/reply và liên hệ reply với request. Khi broker hỗ trợ, Spring AMQP mặc định có thể dùng **Direct Reply-To** (`amq.rabbitmq.reply-to`), không cần tự tạo queue reply cho từng request.

**Giới hạn quan trọng:** Direct Reply-To có ngữ nghĩa truyền reply **at-most-once**: nếu requester ngắt kết nối, reply có thể mất. Khi cần lưu reply bền vững, cân nhắc queue reply thông thường hoặc chuyển sang cơ chế kết quả bất đồng bộ có trạng thái, thay vì mặc định mọi reply đều sẽ được nhận.

### 6.3. Timeout không chứng minh request thất bại

Giả sử requester chờ ba giây và hết thời gian chờ. Có ít nhất ba khả năng:

1. Request chưa đến được dịch vụ xử lý.
2. Dịch vụ đã xử lý thành công nhưng reply chưa đến hoặc bị mất.
3. Dịch vụ đang xử lý chậm và sẽ gửi reply sau khi requester đã timeout.

Vì thế, **timeout nghĩa là “chưa biết kết quả”**, không có nghĩa là “thao tác chắc chắn thất bại”. Nếu retry một command có tác động phụ, phải kèm idempotency key và có cách đối soát kết quả để tránh làm hai lần.

Request/reply qua broker vẫn khiến phía requester **phải chờ** khi dùng API đồng bộ; không nên dùng RPC kéo dài cho quy trình mất nhiều phút. Với công việc dài, gửi command, lưu trạng thái công việc và phát event kết quả sau đó thường hợp lý hơn.

## 7. Ví dụ Spring AMQP: ba mô hình trong cùng hệ thống

Ví dụ sau dùng Spring Boot với `spring-boot-starter-amqp`. Để tập trung vào luồng truyền tin, payload được rút gọn thành `String`; trong ứng dụng thực tế, hãy dùng DTO/JSON có schema và metadata như các ví dụ phía trên. Các dịch vụ nghiệp vụ trong listener là mã ứng dụng minh họa.

### 7.1. Khai báo exchange, queue, binding

~~~java
import org.springframework.amqp.core.*;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MessagingTopology {
    @Bean
    Declarables topology() {
        DirectExchange direct = new DirectExchange("app.direct", true, false);
        TopicExchange events = new TopicExchange("domain.events", true, false);

        Queue reserve = QueueBuilder.durable("inventory.reserve").build();
        Queue lookup = QueueBuilder.durable("inventory.lookup").build();
        Queue billing = QueueBuilder.durable("billing.order.placed").build();
        Queue notification = QueueBuilder.durable("notify.order.placed").build();

        return new Declarables(
            direct, events, reserve, lookup, billing, notification,
            BindingBuilder.bind(reserve).to(direct).with("inventory.reserve"),
            BindingBuilder.bind(lookup).to(direct).with("inventory.lookup"),
            BindingBuilder.bind(billing).to(events).with("order.placed"),
            BindingBuilder.bind(notification).to(events).with("order.placed")
        );
    }
}
~~~

`app.direct` phục vụ hai request hướng đích: command `inventory.reserve` và truy vấn `inventory.lookup`. `domain.events` phát `order.placed` tới **hai queue riêng**, nên cả Billing lẫn Notification đều nhận được mỗi sự kiện. Tên exchange không quyết định message là command hay event; **payload và hợp đồng mới quyết định**.

### 7.2. Gửi command, phát event và hỏi–đáp

~~~java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
class OrderMessaging {
    private final RabbitTemplate rabbit;

    OrderMessaging(RabbitTemplate rabbit) {
        this.rabbit = rabbit;
    }

    // Command: yêu cầu Inventory thực hiện việc giữ hàng.
    void reserveInventory(String orderId) {
        rabbit.convertAndSend("app.direct", "inventory.reserve", orderId);
    }

    // Event: chỉ phát sau khi đơn hàng thực sự đã được tạo.
    void publishOrderPlaced(String orderId) {
        rabbit.convertAndSend("domain.events", "order.placed", orderId);
    }

    // Request/reply: trả về đúng kết quả của một lần truy vấn.
    String lookupInventory(String sku) {
        Object result = rabbit.convertSendAndReceive(
            "app.direct", "inventory.lookup", sku
        );
        if (result == null) {
            throw new IllegalStateException("Inventory lookup timed out");
        }
        return (String) result;
    }
}
~~~

Ở đây `reserveInventory` và `publishOrderPlaced` chỉ gửi thông điệp; việc `convertAndSend` trả về **không chứng minh business handler đã xử lý**. `lookupInventory` dùng API đồng bộ để chờ reply; `RabbitTemplate` xử lý cơ chế `reply-to` và correlation tương ứng. Có thể cấu hình timeout, ví dụ:

~~~yaml
spring:
  rabbitmq:
    template:
      reply-timeout: 3s
~~~

### 7.3. Consumer command và request/reply

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class InventoryListeners {
    private final InventoryService inventoryService;

    InventoryListeners(InventoryService inventoryService) {
        this.inventoryService = inventoryService;
    }

    @RabbitListener(queues = "inventory.reserve")
    public void reserve(String orderId) {
        inventoryService.reserveOnce(orderId);
    }

    @RabbitListener(queues = "inventory.lookup")
    public String lookup(String sku) {
        return inventoryService.availabilityOf(sku);
    }
}
~~~

`reserveOnce` đại diện cho thao tác giữ hàng **có kiểm soát trùng lặp** theo khóa nghiệp vụ. Với message đầy đủ, nên dùng idempotency key rõ ràng thay vì giả định mọi đơn chỉ có một yêu cầu giữ hàng. `availabilityOf` là thao tác tra cứu. Spring AMQP sử dụng giá trị trả về từ listener `lookup` để gửi reply khi request có địa chỉ `reply-to` thích hợp.

Nếu bật chế độ acknowledgement `AUTO` của **Spring listener container**, framework thường chỉ ack khi listener xử lý thành công. Chữ `AUTO` ở đây **khác** với `auto-ack/no-ack` của broker: không có nghĩa broker xóa message trước khi ứng dụng xử lý.

### 7.4. Các subscriber nhận event độc lập

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class OrderEventListeners {
    private final BillingService billing;
    private final NotificationService notification;

    OrderEventListeners(BillingService billing,
                        NotificationService notification) {
        this.billing = billing;
        this.notification = notification;
    }

    @RabbitListener(queues = "billing.order.placed")
    public void onOrderForBilling(String orderId) {
        billing.createInvoiceOnce(orderId);
    }

    @RabbitListener(queues = "notify.order.placed")
    public void onOrderForNotification(String orderId) {
        notification.sendConfirmationOnce(orderId);
    }
}
~~~

Hai listener cùng nhận `OrderPlaced`, nhưng mỗi bên xử lý theo trách nhiệm của mình. Những method `*Once` là thao tác nghiệp vụ minh họa cần tự cài đặt trong ứng dụng, không phải method có sẵn của Spring AMQP. Với hệ thống nhiều dịch vụ, mỗi listener thuộc service tương ứng và triển khai độc lập.

**Giới hạn của đoạn mã:** Đây là ví dụ trọng tâm về topology và API, chưa tích hợp database, transaction, outbox, xác nhận publish, xử lý lỗi, DLQ, xác thực hoặc các lớp `InventoryService`, `BillingService`, `NotificationService`. Không dùng bản tối giản này làm cấu hình production nguyên trạng.

## 8. Phân biệt reply với các loại “xác nhận” của RabbitMQ

Đây là nhầm lẫn gây lỗi thiết kế phổ biến nhất:

| Tín hiệu | Bên phát tín hiệu | Xác nhận điều gì? | Có phải kết quả nghiệp vụ? |
| --- | --- | --- | --- |
| **Publisher confirm** (`basic.ack` / `basic.nack` ở kênh publisher) | Broker → publisher | Broker đã nhận/xử lý publish ở mức broker/queue theo điều kiện tương ứng | **Không** |
| **Consumer acknowledgement** (`basic.ack` ở kênh consumer) | Consumer → broker | Consumer xác nhận lượt giao message đã xử lý xong theo hợp đồng của consumer | **Không** |
| **Business reply** (`InventoryLookupResult`) | Service xử lý → requester | Kết quả của một request có ngữ nghĩa nghiệp vụ | **Có** |
| **Business event** (`InventoryReserved`) | Service sở hữu dữ liệu → subscriber | Một sự thật nghiệp vụ đã xảy ra | Là **thông báo sự thật**, không phải reply riêng cho requester |

Cùng có tên giao thức `basic.ack` nhưng **publisher confirm** và **consumer ack** nằm ở hai phía độc lập. Publisher confirm không có nghĩa một consumer đã hoàn thành xử lý; consumer ack cũng không bảo đảm toàn bộ quy trình liên dịch vụ đã thành công.

Trường hợp publish tới exchange mà **không có queue nào khớp routing key**, publisher confirm vẫn có thể là ack cho publish đó. Nếu cần phát hiện unroutable message, dùng kết hợp tùy chọn `mandatory` và cơ chế publisher returns phù hợp, ngoài việc kiểm tra publisher confirms.

## 9. Độ tin cậy, retry và vận hành theo từng kiểu message

| Vấn đề | Command | Event | Reply |
| --- | --- | --- | --- |
| Trùng lặp | Dùng idempotency key, tránh trừ tiền/giữ hàng hai lần | Dùng `eventId` hoặc khóa xử lý để tránh áp dụng lại | Dùng `correlationId`, bỏ qua reply đã hoàn tất/không còn chờ |
| Lỗi tạm thời | Retry có kiểm soát; sau ngưỡng đưa vào DLQ hoặc quy trình xử lý lỗi | Retry riêng theo subscriber; DLQ của subscriber không ảnh hưởng queue khác | Timeout và đối soát trạng thái; retry request chỉ khi an toàn |
| Mất message | Xem xét durable queue, persistent message, publisher confirm, outbox | Tương tự, thêm cơ chế replay nếu nghiệp vụ cần | Direct Reply-To có thể làm mất reply; chọn queue reply nếu cần lưu |
| Quá tải | Hạn chế prefetch, concurrency; bảo vệ downstream | Scale consumer theo từng queue/subscriber | Giới hạn số RPC đang chờ và timeout |
| Thứ tự | Chỉ giả định thứ tự trong phạm vi có điều kiện đã kiểm soát | Thiết kế chịu được đến muộn/đảo thứ tự nếu có nhiều producer/consumer | Ghép bằng correlation, không dựa vào thứ tự reply |

Một số nguyên tắc áp dụng chung:

1. **At-least-once delivery không có nghĩa exactly-once business processing.** Tăng độ bền bằng queue durable/persistent message và publisher confirm vẫn cần ứng dụng xử lý trùng.
2. **Retry phải có giới hạn.** `nack(requeue=true)` lặp liên tục với lỗi không thể khắc phục có thể tạo vòng lặp nóng; thường dùng retry có delay/backoff và dead-letter exchange/queue để cô lập message lỗi.
3. **Quorum queue tăng khả năng chịu lỗi ở tầng queue**, nhưng không thay thế idempotency, hợp đồng nghiệp vụ hoặc xử lý timeout. Cần cân nhắc tải, dung lượng và chính sách lưu trữ phù hợp.
4. **Prefetch và số lượng consumer quyết định áp lực xử lý**: tăng đồng thời quá mức có thể gây quá tải database hoặc API downstream.
5. **Bảo mật:** cấp quyền vhost, exchange, queue theo nguyên tắc quyền tối thiểu, dùng TLS và tài khoản riêng cho service; không để dữ liệu nhạy cảm trong payload nếu các subscriber không cần biết.
6. **Quan sát hệ thống:** log và trace theo `messageId`, `correlationId`, `orderId`; theo dõi queue depth, tốc độ ack, redelivery, DLQ và timeout của request/reply.

Những biện pháp này liên hệ trực tiếp với mục tiêu vận hành RabbitMQ ở quy mô thực tế: publisher confirm, consumer acknowledgement, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và cụm broker. Chúng hỗ trợ việc chuyển message đáng tin cậy nhưng không tự quyết định message thuộc loại nghiệp vụ nào.

## 10. Chọn đúng kiểu message trong tình huống thực tế

Xét một quy trình tạo đơn và thanh toán:

~~~mermaid
sequenceDiagram
    participant O as Order Service
    participant R as RabbitMQ
    participant I as Inventory Service
    participant B as Billing Service
    participant N as Notification Service
    O->>R: Command ReserveInventory
    R->>I: Giao lệnh qua inventory.reserve
    I->>I: Giữ hàng, chống xử lý trùng
    I->>R: Event InventoryReserved
    R-->>O: Phân phối event tới queue quan tâm (nếu đã bind)
    O->>O: Lưu trạng thái đơn hàng
    O->>R: Event OrderPlaced
    R->>B: OrderPlaced qua queue Billing
    R->>N: OrderPlaced qua queue Notification
    O->>R: Request LookupInventory (reply-to + correlation-id)
    R->>I: Giao request tra cứu
    I-->>R: Reply InventoryLookupResult
    R-->>O: Reply cho đúng request
~~~

Lược đồ thể hiện **hai cách nhận kết quả khác nhau**:

- `InventoryReserved` là **event** để các dịch vụ quan tâm cập nhật trạng thái bất đồng bộ. Order Service chỉ nhận được event nếu có queue/binding dành cho nó; RabbitMQ không tự “trả event về” cho người phát command.
- `InventoryLookupResult` là **reply** gửi về địa chỉ `reply-to` của request và khớp bằng correlation. Nó không được phát cho tất cả subscriber.

Khi thiết kế, hãy trả lời tuần tự:

1. **Message đang yêu cầu thay đổi trạng thái hay mô tả trạng thái đã thay đổi?** Nếu yêu cầu làm việc, chọn command; nếu công bố sự thật, chọn event.
2. **Có một vai trò xử lý chịu trách nhiệm hay nhiều bên tự quan tâm?** Một vai trò thường dùng command queue; nhiều subscriber cần queue riêng cho event.
3. **Người gửi có cần kết quả cho từng request cụ thể không?** Nếu có, dùng reply với correlation và timeout; nếu không, gửi một chiều và quan sát kết quả bằng event/trạng thái.
4. **Khi message lặp lại hoặc đến muộn, hệ thống có xử lý an toàn không?** Thiết kế idempotency, retry và trạng thái nghiệp vụ ngay trong hợp đồng.

### Những nhầm lẫn cần tránh

- **“Dùng RabbitMQ tức là mọi thứ đều bất đồng bộ.”** Không đúng: `convertSendAndReceive` vẫn khiến luồng gọi chờ kết quả, dù dữ liệu đi qua broker.
- **“Một queue có hai consumer thì cả hai đều nhận mọi event.”** Không đúng: hai consumer cùng queue thường chia lượt giao. Cần hai queue riêng nếu cả hai phải nhận.
- **“Publisher confirm là nghiệp vụ đã hoàn tất.”** Không đúng: confirm chỉ nói về việc broker tiếp nhận/xử lý publish.
- **“Lệnh xử lý thành công thì message kết quả luôn là reply.”** Không đúng: `InventoryReserved` có thể là event công bố trạng thái, trong khi `ReserveInventoryResult` gửi qua `reply-to` là reply.
- **“Timeout thì gửi lại command sẽ an toàn.”** Không nhất thiết: lần đầu có thể đã thành công; cần idempotency hoặc tra cứu trạng thái trước khi quyết định retry.

## 11. Tổng kết

**Command** thể hiện ý định *“hãy thực hiện việc này”*, hướng tới một trách nhiệm xử lý logic. **Event** thể hiện sự thật *“việc này đã xảy ra”*, để các subscriber độc lập phản ứng. **Reply** thể hiện *“đây là kết quả của request đó”*, cần ghép cặp và xử lý timeout.

RabbitMQ cung cấp các cơ chế **exchange, queue, binding, routing, acknowledgement, publisher confirm và request/reply** để truyền ba loại thông điệp; ứng dụng chịu trách nhiệm gán **ngữ nghĩa nghiệp vụ**, bảo đảm tính nhất quán, chống lặp và xử lý thất bại. Khi tách bạch ba ý nghĩa này ngay từ tên message, schema và routing, kiến trúc Java/Spring AMQP trở nên dễ hiểu, dễ mở rộng và dễ vận hành hơn.

### Tài liệu tham khảo

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Direct Reply-To](https://www.rabbitmq.com/docs/direct-reply-to)
- [Spring AMQP — Request/Reply Messaging](https://docs.spring.io/spring-amqp/reference/amqp/request-reply.html)
