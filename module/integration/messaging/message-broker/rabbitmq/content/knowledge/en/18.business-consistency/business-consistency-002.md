# Chọn khóa chống trùng từ `messageId` hoặc định danh nghiệp vụ

RabbitMQ có thể **giao lại** một message khi consumer chết trước khi ACK, khi connection mất hoặc khi ứng dụng publish lại vì không nhận được publisher confirm đúng hạn. Vì thế, ngay cả một hệ thống dùng durable queue, publisher confirms, manual consumer acknowledgements và quorum queue vẫn cần chuẩn bị cho **duplicate delivery** và đôi khi **duplicate publish**. Nếu consumer tạo hóa đơn, ghi nhận thanh toán, trừ tồn kho hoặc gửi thông báo mỗi lần nhận message, một nghiệp vụ có thể bị thực hiện nhiều lần.

Cơ chế chống trùng (deduplication) và xử lý lặp an toàn (idempotent processing) thường bắt đầu bằng câu hỏi: **“Đâu là định danh thể hiện cùng một công việc cần được thực hiện đúng một lần về mặt nghiệp vụ?”** Có hai ứng viên quen thuộc:

- **`messageId`**: thuộc tính `BasicProperties.messageId` của AMQP 0-9-1 do **publisher cung cấp**, có thể ổn định giữa các lần phát lại *nếu publisher chủ động giữ nguyên*.
- **Định danh nghiệp vụ**: `eventId`, `commandId`, `paymentRequestId`, `orderId + operation`, `invoiceId`, hoặc một **idempotency key được cấp khi yêu cầu được tiếp nhận**.

Hai khóa này có thể trùng giá trị nhưng **không mặc nhiên có cùng ngữ nghĩa**. Chọn sai có thể khiến consumer **xử lý trùng side effect** hoặc ngược lại **bỏ qua một nghiệp vụ hợp lệ** vì tưởng nó là duplicate.

Bài thuộc chương **Nhất quán nghiệp vụ** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`, tập trung phát triển ứng dụng RabbitMQ qua exchange, queue, binding, routing và Java/Spring AMQP; đặt việc chọn khóa trong mối liên hệ với publisher confirms, consumer acknowledgements, retry, dead-letter, quorum queue, giới hạn tải và vận hành cụm.

> **Thông điệp cốt lõi:** `messageId` chỉ hữu ích khi **publisher kiểm soát và duy trì nó ổn định**. Định danh nghiệp vụ chỉ hữu ích khi **thực sự biểu diễn một thao tác duy nhất**, không đơn giản là ID của đối tượng. Để đúng đắn dưới đồng thời và crash, cần **khóa duy nhất có scope rõ ràng + ràng buộc bền vững/transaction + chính sách ACK và side effect**; kiểm tra một tập ID trong RAM không đủ.

## 1. “Nhận đúng một lần” không phải lời hứa của RabbitMQ

Một ví dụ với hai delivery của cùng event:

```mermaid
sequenceDiagram
    participant P as Publisher
    participant MQ as RabbitMQ
    participant A as Consumer A
    participant DB as Database
    participant B as Consumer B
    P->>MQ: publish messageId=m-42
    MQ-->>P: publisher confirm ACK
    MQ-->>A: basic.deliver m-42 (tag=21)
    A->>DB: COMMIT invoice=INV-42
    Note over A,MQ: A chết trước consumer ACK
    MQ-->>B: Redelivery m-42 (tag=8)
    B->>DB: Dedup / kiểm invoice operation
    DB-->>B: Đã xử lý, không tạo thêm
    B->>MQ: basic.ack(tag=8)
```

Trong ví dụ, broker làm đúng: khi A chưa ACK mà connection mất, message có thể được giao lại. B không thể suy từ delivery tag để biết tác vụ đã hoàn thành: **delivery tag chỉ có ý nghĩa trên consuming channel tương ứng**; `21` trên channel A và `8` trên channel B không phải ID nghiệp vụ.

### 1.1. Những nguồn duplicate phổ biến

| Nguồn lặp | Ví dụ | Vì sao một event xuất hiện nhiều lần? |
| --- | --- | --- |
| Consumer ACK thất lạc | DB commit thành công, consumer chết trước ACK | Broker redeliver message cũ |
| Connection/channel bị ngắt | Handler đang xử lý, connection mất | Broker không biết outcome nghiệp vụ |
| Publisher confirm thất lạc | Broker đã nhận message nhưng publisher timeout | Publisher retry một lần publish mới |
| Outbox relay crash | Broker confirm rồi relay chết trước ghi DB `SENT` | Outbox replay cùng event |
| Retry từ DLQ | Operator re-drive event sau khi sửa lỗi | Một sự kiện cũ được publish lại |
| HTTP client retry | Client gửi lại POST do timeout | Hai lệnh khác message, cùng yêu cầu |
| Batch import/reconciliation | Reprocess dữ liệu lịch sử | Event đã xử lý xuất hiện lại |
| Nhiều producer cùng phát sự kiện | Hai service cùng suy ra “gửi hóa đơn cho order A” | Hai event IDs có thể khác nhưng side effect trùng |

Không phải tất cả dòng trong bảng đều là **cùng một AMQP message**. Nhóm cuối có thể là **trùng nghiệp vụ dù message IDs khác nhau**.

### 1.2. Ba câu hỏi kiểm tra tính đúng

1. **Delivery nào đã được nhận?** Kiểm envelope/channel/routing và broker redelivery.
2. **Business request nào đã được chấp nhận?** Kiểm `eventId`, `commandId`, idempotency key hoặc `orderId + business operation`.
3. **Side effect nào đã xảy ra?** Kiểm database, hóa đơn, thanh toán, email hoặc downstream ledger.

Ba câu trả lời này liên quan nhau nhưng **không phải một**. Có thể nhận hai deliveries và chỉ một business effect; cũng có thể nhận hai messageId khác nhau nhưng vẫn chỉ được phép tạo một hóa đơn cho cùng kỳ thanh toán.

## 2. Hiểu chính xác `messageId` của RabbitMQ

Trong AMQP 0-9-1, `messageId` là một **message property do publisher đặt**. RabbitMQ **không tự cấp một ID toàn cục ổn định cho mọi message** khi publisher bỏ trống thuộc tính này.

Ví dụ Java:

```java
import com.rabbitmq.client.AMQP;
import java.nio.charset.StandardCharsets;

String eventId = "evt-order-42-paid-v3";
AMQP.BasicProperties properties = new AMQP.BasicProperties.Builder()
        .messageId(eventId)
        .deliveryMode(2)
        .contentType("application/json")
        .build();

channel.basicPublish(
        "orders.events",
        "order.paid",
        true,
        properties,
        jsonBody.getBytes(StandardCharsets.UTF_8));
```

Ở đây `channel`, `jsonBody` được ứng dụng tạo; code chỉ minh họa **cách publisher gán messageId**. Chỉ đặt `messageId` **không** làm RabbitMQ tự động dedupe message đã có cùng property ấy: broker vẫn có thể lưu và deliver **hai bản sao** nếu publisher publish hai lần.

### 2.1. `messageId` không đồng nghĩa với các ID khác

| Trường | Ai cấp? | Phạm vi/ý nghĩa | Có nên dùng làm dedup key? |
| --- | --- | --- | --- |
| `BasicProperties.messageId` | Publisher | Định danh message theo hợp đồng publisher | **Có điều kiện**: ổn định và duy nhất trong scope |
| `deliveryTag` | Broker theo channel | Số thứ tự ACK/NACK trên channel nhận | **Không**: thay theo delivery/channel |
| `consumerTag` | Client/broker khi subscribe | Đăng ký consumer | **Không**: một consumer xử lý nhiều messages |
| `correlationId` | Publisher/requester | Liên hệ request/response/tracing | Không mặc nhiên: một correlation có thể bao nhiều events |
| Routing key | Publisher/queue DLX | Chọn queue theo exchange binding | **Không**: rất nhiều messages cùng key |
| `redelivered` | Broker | Cờ delivery có thể từng giao trước | **Không**: không phải định danh/số lần |
| Publisher sequence number | Publishing channel | Correlate publisher confirms | **Không**: theo channel/session, thay khi reconnect |
| `x-death.count` | Broker khi dead-letter | Lịch sử dead-letter theo semantics queue/reason | **Không**: không phải ID/số lần business |
| `eventId` trong payload | Hệ thống phát sự kiện | ID của một domain event | Thường **phù hợp** nếu contract đúng |
| `paymentRequestId`/`commandId` | API/domain | Một yêu cầu/thao tác nghiệp vụ | Phù hợp cho **same-operation dedup** |
| `orderId` | Domain | Đối tượng đơn hàng, có nhiều sự kiện | **Không dùng một mình** nếu nhiều sự kiện hợp lệ |

**Không suy luận:** nếu `messageId` là UUID thì nó tự động an toàn. Độ ngẫu nhiên/unique của UUID chỉ giải quyết **va chạm giữa message IDs**, không giải quyết việc **publisher tạo UUID mới cho cùng một nghiệp vụ lúc retry**.

### 2.2. Điều kiện để dùng `messageId` đáng tin cậy

Nên dùng `messageId` cho **transport/event deduplication** khi cùng lúc thỏa:

1. Mọi publisher tuân thủ hợp đồng **bắt buộc có `messageId`**.
2. ID **duy nhất** trong domain, tenant/producer/stream hoặc phạm vi được quy định.
3. **Retry, redelivery, outbox replay và manual re-drive** vẫn giữ **cùng ID cho cùng một logical event**.
4. Một event **mới hợp lệ** sẽ nhận **ID mới** (không reuse bừa bãi).
5. Consumer xác định **scope** dedup rõ: thường theo `(consumerGroup, messageId)` hoặc `(tenantId, consumerGroup, messageId)`.
6. Consumer ghi nhận đã xử lý **trong một nguồn bền vững và ràng buộc atomic**, không chỉ `HashSet` trong process.

Nếu publisher **mỗi lần thử lại lại gọi `UUID.randomUUID()`**, điều kiện 3 thất bại dù từng ID riêng biệt rất tốt.

### 2.3. Ba cách đặt `messageId` khác nhau

```text
Đúng khi muốn dedupe cùng event:
  Publish lần 1:  messageId=evt-42
  Timeout → retry: messageId=evt-42

Sai nếu cần dedupe nhưng thay ID:
  Publish lần 1:  messageId=uuid-A
  Timeout → retry: messageId=uuid-B

Sai nếu gộp mọi event của cùng order:
  order.created: messageId=order-42
  order.paid:    messageId=order-42
  order.shipped: messageId=order-42
```

Trường hợp cuối sẽ khiến consumer dedup bằng `messageId` **bỏ nhầm các cập nhật hợp lệ** nếu dùng chung scope.

## 3. “Định danh nghiệp vụ” có nhiều cấp độ khác nhau

Định danh nghiệp vụ không nhất thiết là `orderId`. Một domain entity thường có **nhiều thao tác hợp lệ**.

```text
orderId = order-42
  ├── CreateOrder(commandId=cmd-A)
  ├── PayOrder(paymentRequestId=pay-7)
  ├── ShipOrder(shipmentId=ship-2)
  └── RefundOrder(refundRequestId=refund-9)
```

Nếu chỉ lưu `processed_orders(orderId)` thì sau `CreateOrder` mọi bước tiếp theo đều có nguy cơ bị bỏ qua. Khóa đúng phụ thuộc **cái gì được phép thực hiện tối đa một lần**.

### 3.1. Phân biệt identity của entity, event và operation

| Khóa | Định danh gì? | Ví dụ | Ý nghĩa chống trùng |
| --- | --- | --- | --- |
| `orderId` | Một entity | `order-42` | Không đủ cho mọi transitions |
| `eventId` | Một sự kiện đã xảy ra | `evt-42-paid` | Dedupe phát lại **cùng event** |
| `commandId` | Một lệnh được yêu cầu | `cmd-capture-7` | Dedupe retry cùng command |
| `paymentRequestId` | Một yêu cầu thanh toán | `pay-7` | Dedupe **cùng giao dịch thu tiền** |
| `invoiceId` | Một hóa đơn duy nhất | `INV-2026-0042` | Invariant “không tạo cùng invoice hai lần” |
| `(orderId, invoiceType, period)` | Một business operation trong scope | `(order-42, FINAL, 2026-11)` | Có thể chống hai event IDs cùng ra một hóa đơn |
| `(aggregateId, version)` | Một phiên bản thay đổi của entity | `(order-42, 3)` | Chống áp dụng lại phiên bản, đồng thời kiểm thứ tự |
| `customerId` | Một khách hàng | `customer-7` | Thường quá rộng; một khách có nhiều transactions |

### 3.2. Một messageId mới vẫn có thể là duplicate nghiệp vụ

Giả sử một HTTP client gửi `POST /payments` rồi timeout. Client thử lại với **request ID khác**, hai lần tạo hai domain events:

```text
First request:
  messageId = msg-a
  eventId   = evt-a
  paymentRequestId = pay-42

Repeated request:
  messageId = msg-b
  eventId   = evt-b
  paymentRequestId = pay-42
```

Dedup theo `messageId` hoặc `eventId` **không phát hiện hai yêu cầu đang muốn cùng thực hiện `pay-42`**. Đối với side effect thanh toán, `paymentRequestId` hoặc một **idempotency key của yêu cầu thanh toán** mới biểu diễn đúng nghĩa “chỉ một lần capture”. Cần kèm kiểm tra payload amount/currency/order để tránh cùng khóa nhưng nội dung mâu thuẫn.

### 3.3. Cùng `orderId` không có nghĩa cùng một payment

Đơn hàng có thể hỗ trợ nhiều khoản thu hợp lệ (cọc, thanh toán nốt, thanh toán từng kỳ, nhiều lần capture theo hợp đồng). Nếu dùng **mỗi `orderId` làm khóa chống trùng thanh toán**, có thể bỏ nhầm nghiệp vụ thật. Khi domain cho phép nhiều payments, scope phải phân biệt **payment request/attempt thuộc business model**, chứ không đơn giản `orderId`.

**Quy tắc chọn:** ưu tiên **ID của thao tác cần “at-most-once business effect”**, không phải ID chung của đối tượng tham gia thao tác.

## 4. Hai lớp chống trùng nên được phân biệt

```mermaid
flowchart TB
    MQ["RabbitMQ delivery"] --> K1{"Transport/event dedup<br/>consumerGroup + eventId/messageId"}
    K1 -->|"Đã xử lý cùng event"| ACK["ACK, không apply lại"]
    K1 -->|"Event mới với ID hợp lệ"| K2{"Business uniqueness<br/>paymentRequestId/invoiceKey"}
    K2 -->|"Operation đã hoàn thành"| REUSE["Đọc kết quả cũ<br/>không tạo side effect"]
    K2 -->|"Operation mới hợp lệ"| TX["Transaction + invariant<br/>commit effect + markers"]
    REUSE --> ACK
    TX --> ACK
```

**Lớp A — Message/event dedup:** cùng logical event được broker giao lại, publisher replay hoặc operator re-drive, thường nhận ra bằng `eventId` ổn định; `messageId` có thể ánh xạ trực tiếp từ event ID.

**Lớp B — Business operation idempotency:** hai logical events **khác ID** nhưng đều đề nghị cùng một thao tác (ví dụ capture cùng paymentRequestId). Tầng này cần **unique business key/constraints**, không chỉ so message property.

| Trường hợp | Event key giống? | Operation key giống? | Kết quả |
| --- | --- | --- | --- |
| RabbitMQ redelivery | Có nếu ID ổn định | Có | Chống ở cả hai lớp |
| Publisher timeout rồi replay cùng outbox event | Có | Có | Event dedup thường đủ cho event này |
| Hai HTTP requests trùng ý định, mỗi request tạo event khác | Không | Có | **Business dedup** bắt buộc |
| Cùng order được trả tiền rồi giao hàng | Không | **Khác** | Cả hai phải được xử lý |
| Một invoice draft được sửa thành invoice final | Có thể khác | Tùy quy tắc invoice | Cần business contract cụ thể |
| Hai consumers Billing và Audit xử lý cùng event | Có | **Khác side effect/consumer group** | Mỗi group được xử lý một lần |

Không nên bỏ một trong hai lớp nếu hệ thống có cả **transport retries** và **duplicate business requests**. Dedupe theo eventId tránh replay event; business constraints tránh nhiều event cùng tạo một kết quả nghiệp vụ không được phép trùng.

## 5. Ma trận quyết định chọn khóa

Trước khi code, trả lời: *“Khi nào hai deliveries phải được xem là cùng một tác vụ?”*

| Bài toán | Khóa chính nên cân nhắc | Khóa phụ/invariant | Sai lầm thường gặp |
| --- | --- | --- | --- |
| Event `OrderPaid` replay qua RabbitMQ | `(consumerGroup, eventId)` hoặc stable `messageId` | `(orderId, version)` cho state transition | Dùng `deliveryTag` |
| REST create order được client retry | `(tenantId, requestId/idempotencyKey)` | Validate request fingerprint, unique order reference | Tạo ID mới khi timeout |
| Capture thanh toán | `(merchantId, paymentRequestId)` | Unique gateway idempotency + amount/currency | Dùng mỗi `orderId` |
| Phát hành invoice cho một kỳ | `(tenantId, orderId, invoiceType, billingPeriod)` | Unique invoice business constraint | Dedupe bằng event ID nhưng hai event khác nhau |
| Gửi welcome email “tối đa một lần cho campaign” | `(customerId, campaignId, templateVersion?)` | Unique send record theo contract | Dùng mỗi `customerId` |
| Cập nhật projection theo version | `(projectionName, aggregateId, version)` | Conditional update `currentVersion=N-1` | Chỉ có messageId, vẫn apply version 9 trước 8 |
| Tính analytics theo sự kiện | `(consumerGroup, eventId)` | Counter update cùng transaction | RAM cache dedup rồi process |
| Gửi notification được phép nhiều lần | `(notificationRequestId)` | Xác định mỗi gửi lại là mới hay retry | Chặn mọi notification cho cùng user |
| Refund có thể thực hiện một phần nhiều lần | `(merchantId, refundRequestId)` | Unique operation; amount/account validation | Dùng cả `paymentId` làm khóa duy nhất |
| Multi-tenant cùng messageId | `(tenantId, consumerGroup, eventId)` | Tenant isolation + unique constraints | Dedupe toàn hệ thống bằng một chuỗi không có namespace |

Các gợi ý là **mẫu thiết kế**, không phải một công thức cố định. Đặc biệt, dấu `?` ở `templateVersion?` có nghĩa chỉ thêm version nếu **business contract cho phép coi gửi cùng campaign bằng template mới là một công việc mới**. Thêm một chiều tùy tiện có thể vô hiệu hóa dedupe mong muốn.

### Checklist chọn key

1. **Identity:** key có phản ánh đúng một logical event hay một business operation?
2. **Stability:** tất cả retry/redrive/reconnect giữ cùng key không?
3. **Uniqueness:** hai thao tác hợp lệ khác nhau có bị dùng nhầm cùng key không?
4. **Scope:** tenant, merchant, consumer group, handler/effect, source system có cần tham gia không?
5. **Lifetime:** cần nhớ key bao lâu so với lịch sử replay/settlement?
6. **Atomicity:** có unique constraint và transaction bảo đảm dưới concurrency không?
7. **Conflict:** cùng key nhưng payload khác thì làm gì?
8. **Downstream:** side effect ngoài DB có dùng cùng idempotency key hay phải reconcile?

Nếu câu trả lời của một mục chưa rõ, chưa nên chọn `messageId` chỉ vì nó có sẵn trong API client.

## 6. Namespace, scope và định dạng khóa chống trùng

Một giá trị ID đơn lẻ thường không đủ để thể hiện **ai** đang xử lý và **ý nghĩa** của ID. Ví dụ các producer khác nhau có thể phát `messageId="42"`; Billing và Audit đều được phép xử lý event `evt-7` một lần, nhưng chúng thực hiện **hai side effects độc lập**.

### 6.1. Chọn scope theo consumer effect

```text
incoming:
  tenantId   = tenant-blue
  source     = orders
  eventId    = evt-007

Effective event-dedup key:
  (tenant-blue, billing-invoice-projection, evt-007)

Một consumer khác:
  (tenant-blue, audit-log-projection, evt-007)
```

Nếu dùng **chung một bảng `processed_messages` với unique(`eventId`) toàn hệ thống**, Billing ghi nhận xong có thể khiến Audit bỏ qua cùng event, dù Audit chưa hoàn tất nhiệm vụ của mình.

### 6.2. Các cách scope hợp lệ

| Scope | Nên dùng khi | Cần cảnh giác |
| --- | --- | --- |
| `(consumerGroup, eventId)` | `eventId` duy nhất toàn hệ thống và group được quản lý rõ | Tên consumer group thay đổi sau deploy |
| `(tenantId, consumerGroup, eventId)` | Event IDs có thể lặp giữa tenants; phải tách dữ liệu | Tenant phải được xác thực, không tin raw header |
| `(sourceSystem, consumerGroup, eventId)` | Nhiều upstream tự cấp ID với namespace riêng | Thay đổi `sourceSystem` lúc retry làm mất dedup |
| `(effectName, operationId)` | Một event có nhiều side effects độc lập | Mỗi effect cần một marker riêng hoặc transaction bảo đảm chung |
| `(aggregateId, version, projectionName)` | Event sourcing/projection theo chuỗi version | Thiếu version hoặc publisher cấp version không nhất quán |
| `(merchantId, paymentRequestId)` | Capture/refund theo business request | Cần xác minh merchant, amount, currency, operation type |

**Tên của scope là một phần của dữ liệu:** nếu phiên bản service đổi tên từ `billing-v1` sang `billing-v2`, mà bảng dedup dùng group name làm key, cùng event có thể được xử lý lại. Nếu muốn **migration/replay để rebuild projection**, có thể chủ ý dùng **scope mới**; nếu không muốn thực hiện lại side effect thật, giữ effect identity ổn định xuyên versions.

### 6.3. Nên lưu tuple, không phải ghép string tùy tiện

Không nên tạo khóa:

```text
tenant + "|" + consumerGroup + "|" + eventId
```

... mà không escape/canonicalization, vì `a|b`, `c` và `a`, `b|c` có thể tạo ambiguity khi các thành phần không được kiểm soát. Tốt hơn, lưu thành **các cột riêng** với unique index composite; hoặc serialize bằng định dạng có độ dài/escaping chuẩn, được version hóa.

Tương tự, cần thống nhất **chữ hoa/chữ thường, Unicode normalization, null, whitespace, timezone, số thập phân** nếu business key được dựng từ các trường text. `Invoice-01` và `invoice-01` có nên coi là cùng hóa đơn không phải vấn đề RabbitMQ, mà là hợp đồng domain.

### 6.4. `tenantId` phải được xác thực

Nếu dùng `tenantId` từ header không đáng tin, một publisher có thể gắn ID tenant khác để gây va chạm hoặc vượt qua dedup boundary. Đường vào nên xác thực sender/vhost/principal và kiểm tra `tenantId` thuộc quyền gửi. **Namespace không thay thế authorization**.

## 7. Giữ ID ổn định từ API, transactional outbox tới RabbitMQ

Một trong những cách phòng lỗi hiệu quả nhất là tạo **logical event ID đúng một lần** khi ghi outbox cùng transaction nghiệp vụ, rồi **sử dụng lại chính ID ấy** trong mọi publisher attempt.

```mermaid
flowchart LR
    API["HTTP request<br/>Idempotency-Key=req-42"] --> DB["Business transaction"]
    DB --> O["Outbox row<br/>eventId=evt-42"]
    O --> R["Outbox relay"]
    R -->|"messageId=evt-42"| MQ["RabbitMQ"]
    MQ -. "Confirm timeout" .-> R
    R -->|"Retry SAME messageId=evt-42"| MQ
    MQ --> C["Consumer"]
    C --> K["Unique (consumerGroup,eventId)"]
```

### 7.1. Phân biệt `requestId` và `eventId`

Một request `PayOrder(req-42)` có thể phát sinh nhiều domain events:

```text
Request idempotency key: req-42
  ├── evt-100: PaymentAuthorized
  ├── evt-101: OrderPaid
  └── evt-102: ReceiptRequested
```

Trong trường hợp này, **không dùng `req-42` làm `messageId` cho cả ba events** nếu consumer dedup theo `messageId` trong cùng scope. Có thể:

- `requestId=req-42` dùng ở API layer để dedupe **yêu cầu**.
- Mỗi event có `eventId` riêng (`evt-100/101/102`) và `messageId=eventId`.
- `correlationId=req-42` hoặc header `causationId` giúp liên kết chuỗi sự kiện.
- Business operation key `paymentRequestId=pay-7` kiểm soát việc thu tiền **một lần theo request**.

Các khóa cùng tồn tại, không có khóa nào thay thế mọi khóa khác.

### 7.2. Ví dụ bảng outbox

```sql
CREATE TABLE outbox_events (
    event_id         UUID PRIMARY KEY,
    aggregate_id     VARCHAR(100) NOT NULL,
    event_type       VARCHAR(120) NOT NULL,
    aggregate_version BIGINT,
    correlation_id   VARCHAR(120),
    payload_json     JSONB NOT NULL,
    status           VARCHAR(30) NOT NULL DEFAULT 'PENDING',
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_attempt_at  TIMESTAMPTZ
);
```

Lần đầu nghiệp vụ commit, tạo `event_id` cùng row outbox trong **cùng DB transaction**. Relay chỉ **đọc `event_id` đã lưu**; không cấp UUID mới khi `basicPublish` timeout, channel reconnect hay Pod restart.

### 7.3. Java publisher dùng ID outbox

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import java.io.IOException;

record OutboxEvent(String eventId, String eventType, byte[] payload) {}

final class OutboxPublisher {
    private final Channel channel;

    OutboxPublisher(Channel channel) {
        this.channel = channel;
    }

    void publish(OutboxEvent event) throws IOException {
        AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
                .messageId(event.eventId())
                .type(event.eventType())
                .deliveryMode(2)
                .contentType("application/json")
                .build();

        channel.basicPublish(
                "orders.events",
                "order.paid",
                true,
                props,
                event.payload());
    }
}
```

Code này minh họa **bất biến `messageId=outbox.eventId`**, chưa có publisher confirms, mandatory returns correlation, connection recovery, backpressure hay cập nhật trạng thái outbox. Trong production phải bổ sung những thành phần đó trước khi đánh dấu outbox `BROKER_CONFIRMED`.

### 7.4. Khi publish bị timeout

```text
Outbox eventId=evt-42  [PENDING]
        |
        +-- Attempt A: publish(evt-42) → timeout trước confirm
        |
        +-- Attempt B: publish(evt-42) → confirm ACK
        |
        +-- Có thể broker đã nhận cả A và B
        |
        +-- Consumer thấy evt-42 hai lần; dedup chỉ commit effect một lần
```

**Publisher confirm ACK không chứng minh consumer đã thực hiện nghiệp vụ**, và timeout cũng không chứng minh broker **chưa nhận**. Đây là lý do outbox sử dụng ID ổn định và consumer phải idempotent.

## 8. Tại sao cache hoặc `Set` trong RAM không đủ

Một cách viết đơn giản thường thấy:

```java
Set<String> processed = ConcurrentHashMap.newKeySet();

void onMessage(String messageId, byte[] body) {
    if (processed.add(messageId)) {
        applyBusinessEffect(body);
    }
}
```

Mẫu này **không an toàn cho business consistency**:

1. Pod restart làm mất `processed`.
2. Hai replicas có **hai Sets khác nhau**, cùng xử lý ID nếu message xuất hiện trên nhiều queues hoặc được publish lại.
3. `processed.add` có thể thành công **trước** khi `applyBusinessEffect` thất bại, khiến event bị bỏ nhầm khi retry.
4. Set không có giới hạn sẽ tăng RAM; nếu eviction thì ID cũ có thể được xử lý lại.
5. Set không tạo giao dịch với database, payment gateway hoặc source acknowledgement.

Kể cả dùng **Redis `SETNX`**, nếu đánh dấu processed trước khi effect commit, crash giữa hai bước có thể gây **lost work**. Nếu đánh dấu sau khi effect commit, hai workers vẫn có thể cùng tạo effect trước khi marker xuất hiện. Cần một **transaction với effect cùng kho dữ liệu**, hoặc workflow có state/lease/idempotency/reconciliation khi effect ở bên ngoài.

### Cache vẫn có ích khi nào?

Cache có thể **giảm số lần truy vấn DB** để lọc một phần duplicates đã xử lý, nhưng không nên là **nguồn sự thật** cho xử lý tiền, tồn kho hay kết quả không được phép nhân đôi. Khi cache báo miss, vẫn cần cơ chế bền vững và atomic ở phía sau. Khi cache báo hit, có thể cần xác minh marker bền vững tùy mức độ tin cậy của cache.

## 9. Database uniqueness: bảo vệ dưới concurrency và crash

Giải pháp thường hiệu quả nhất cho consumer có side effect trong **cùng database** là tạo **unique constraint** trên dedup key, thực hiện claim và business update trong **cùng DB transaction**, rồi ACK delivery **sau commit**.

### 9.1. Thiết kế bảng cho event dedup

Ví dụ PostgreSQL:

```sql
CREATE TABLE processed_events (
    tenant_id       VARCHAR(80) NOT NULL,
    consumer_group  VARCHAR(120) NOT NULL,
    event_id        VARCHAR(160) NOT NULL,
    processed_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, consumer_group, event_id)
);
```

Với consumer Billing:

```text
tenant_id      = tenant-blue
consumer_group = billing-invoice
event_id       = evt-42
```

Nếu cả hai pods cùng cố xử lý một event, **unique index và transaction của DB** là nơi quyết định chỉ một transaction có thể ghi marker mới. Không dựa vào `if (!exists) insert` gồm hai câu SQL không có transaction/locking vì có race giữa **check** và **insert**.

### 9.2. Transaction “marker + effect”

```sql
BEGIN;

INSERT INTO processed_events (
    tenant_id, consumer_group, event_id
)
VALUES (:tenant_id, 'billing-invoice', :event_id)
ON CONFLICT (tenant_id, consumer_group, event_id)
DO NOTHING;

-- Chỉ nếu INSERT affected_rows = 1:
--   validate business constraints;
--   create/update invoice trong CÙNG transaction.
-- Nếu INSERT affected_rows = 0:
--   event đã được một transaction commit trước đó xử lý;
--   không thực hiện effect lại.

COMMIT;
-- Chỉ ACK RabbitMQ delivery sau commit thành công.
```

**Tính đúng đắn phụ thuộc business effect nằm trong cùng transaction**. Nếu ghi marker xong commit rồi mới tạo invoice, crash có thể khiến retry bị bỏ qua dù invoice chưa có. Nếu transaction rollback (validation lỗi, DB timeout trước commit), marker **không tồn tại**, nên event có thể được xử lý lại theo retry policy.

### 9.3. Hai event khác ID, cùng business effect

Thêm **business constraint** vào bảng invoice:

```sql
CREATE TABLE invoices (
    id               UUID PRIMARY KEY,
    tenant_id        VARCHAR(80) NOT NULL,
    order_id         VARCHAR(120) NOT NULL,
    invoice_type     VARCHAR(30) NOT NULL,
    billing_period   VARCHAR(20) NOT NULL,
    amount_cents     BIGINT NOT NULL,
    currency         VARCHAR(3) NOT NULL,
    UNIQUE (tenant_id, order_id, invoice_type, billing_period)
);
```

Giả sử `evt-a` và `evt-b` cùng yêu cầu hóa đơn `(tenant-blue,order-42,FINAL,2026-11)`:

- **Event dedup** cho phép cả `evt-a` và `evt-b` đi qua vì chúng có IDs khác.
- **Unique business constraint** ngăn tạo hai hóa đơn cùng business key.
- Consumer cần kiểm **amount/currency/schema/operation identity**: nếu hai event cùng key nhưng nội dung mâu thuẫn thì không được im lặng coi một trong hai là duplicate vô hại.
- Nếu effect đã tồn tại với cùng payload/contract, có thể ghi nhận event mới là **already applied** theo transaction và ACK nó mà không tạo invoice thứ hai.

Đó là khác biệt giữa **nhận trùng event** và **nhận trùng ý định nghiệp vụ**.

## 10. Atomic insert, transaction isolation và trường hợp tranh chấp

### 10.1. Vì sao không dùng “select rồi insert” thiếu khóa?

```text
Worker A: SELECT eventId=evt-42 → chưa có
Worker B: SELECT eventId=evt-42 → chưa có
Worker A: tạo invoice
Worker B: tạo invoice
Worker A: INSERT marker
Worker B: INSERT marker → unique conflict
```

Nếu invoice đã được tạo ở một hệ thống ngoài DB hoặc đã commit độc lập, unique conflict **đến quá muộn** để đảo tác động của B. Cần **atomic claim trước effect với transaction**, hoặc external idempotency với cùng operation ID.

### 10.2. `ON CONFLICT DO NOTHING` không tự tạo business invariant

Một insert `processed_events` thành công chỉ xác định **quyền xử lý một event**. Nếu handler cho phép `amount=-1000`, áp dụng version 9 trước version 8 hoặc ghi lùi order state, event vẫn có thể **được xử lý chính xác một lần nhưng sai nghiệp vụ**. Bắt buộc kết hợp:

- Business validation và authorization.
- Unique business key/constraints phù hợp.
- Conditional version transition nếu cần ordering.
- Transaction với tất cả thay đổi trong cùng database.
- ACK sau commit hoặc durable handoff.

### 10.3. Isolation level và concurrent duplicate

Trong PostgreSQL, unique index là rào chắn concurrency quan trọng. Hai transactions `INSERT ... ON CONFLICT` cùng key có thể phải **chờ transaction còn dang dở** rồi một transaction mới biết có conflict khi transaction kia commit/rollback. Đừng đọc `0 affected rows` rồi kết luận **hệ thống đã hoàn thành business effect** nếu logic của bạn sử dụng marker ở trạng thái `PROCESSING` đã commit trước effect. Với mẫu **marker + effect cùng transaction**, một marker committed chỉ xuất hiện sau khi effect cùng transaction đã commit.

Nếu workflow phải giữ state `PENDING/PROCESSING` qua nhiều transactions (vì external API), cần **state machine, lease, fencing, recovery và reconciliation**; không thể áp dụng nguyên xi quy tắc “row exists = success”.

### 10.4. Việc một event xuất hiện lại không phải lỗi cần báo động

Nhận duplicate là **tình huống bình thường có thể xảy ra** dưới at-least-once delivery. Nếu dedup chính xác và effect đã commit:

1. Không thực hiện effect lần hai.
2. ACK delivery mới trên **đúng consuming channel**.
3. Tăng metric `duplicate_skipped`, ghi log event ID có kiểm soát.
4. Không throw exception/requeue vô hạn cho một duplicate hợp lệ.

Nhưng nếu duplicate mang **payload khác cùng ID**, hoặc marker báo `PROCESSING` chưa có kết quả, đó là trường hợp **conflict/in-flight**, không được tự ACK như một completed duplicate.

## 11. Java client: lấy `messageId`, kiểm hợp đồng rồi ACK đúng thời điểm

RabbitMQ Java client cho phép đọc `messageId` từ `Delivery.getProperties()`. Ví dụ sau diễn đạt **quy trình nhận**: chỉ một consumer/channel sở hữu ACK; phần xử lý đồng bộ có một transaction database thông qua interface tự định nghĩa.

### 11.1. Luồng consumer

```mermaid
sequenceDiagram
    participant MQ as RabbitMQ
    participant C as Java consumer
    participant S as IdempotentOrderService
    participant DB as Database
    MQ-->>C: deliver m-42, tag=17
    C->>C: Validate messageId/event schema
    C->>S: applyOnce(tenant, group, eventId, event)
    S->>DB: BEGIN
    S->>DB: INSERT processed_events (unique key)
    alt Marker inserted
        S->>DB: Business update + invariant
    else Marker already committed
        S->>DB: Skip duplicate effect
    end
    S->>DB: COMMIT
    S-->>C: APPLIED or DUPLICATE
    C->>MQ: basic.ack(tag=17, multiple=false)
```

Nếu transaction lỗi, consumer **không ACK thành công**; nhánh lỗi phải phân loại permanent/transient, đưa sang retry/DLQ hoặc durable hold theo chính sách. Không sử dụng `basicNack(..., requeue=true)` vô hạn như một cơ chế sửa lỗi.

### 11.2. Ví dụ Java RabbitMQ callback

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.DeliverCallback;
import java.nio.charset.StandardCharsets;

public final class IdempotentConsumer {
    private final Channel channel;
    private final OrderEventProcessor processor;

    public IdempotentConsumer(
            Channel channel, OrderEventProcessor processor) {
        this.channel = channel;
        this.processor = processor;
    }

    public void start() throws java.io.IOException {
        channel.basicQos(10);

        DeliverCallback callback = (consumerTag, delivery) -> {
            long tag = delivery.getEnvelope().getDeliveryTag();
            String messageId = delivery.getProperties().getMessageId();
            byte[] body = delivery.getBody();

            try {
                if (messageId == null || messageId.isBlank()) {
                    throw new InvalidEventException(
                            "Missing stable messageId");
                }

                // Parser phải xác minh schema, tenant, eventId, operation.
                OrderPaidEvent event =
                        OrderPaidEvent.parse(body, StandardCharsets.UTF_8);

                if (!messageId.equals(event.eventId())) {
                    throw new InvalidEventException(
                            "messageId differs from payload eventId");
                }

                ProcessingResult result = processor.applyOnce(
                        event.tenantId(),
                        "billing-invoice",
                        event.eventId(),
                        event);

                // applyOnce chỉ return sau DB commit; DUPLICATE cũng ACK.
                System.out.println("eventId=" + event.eventId()
                        + " result=" + result);
                channel.basicAck(tag, false);
            } catch (InvalidEventException permanent) {
                // Source queue phải có DLX/DLRK phù hợp để đi quarantine.
                channel.basicReject(tag, false);
            } catch (Exception transientOrUnknown) {
                // LAB: không ACK bừa. Production cần retry scheduler,
                // bounded backoff/attempt budget và lưu trạng thái bền vững.
                channel.basicNack(tag, false, false);
            }
        };

        channel.basicConsume(
                "orders.paid.work",
                false, // manual consumer ACK
                callback,
                consumerTag -> System.err.println(
                        "Consumer cancelled: " + consumerTag));
    }
}
```

**Các kiểu tự định nghĩa:** `OrderEventProcessor`, `OrderPaidEvent`, `ProcessingResult`, `InvalidEventException`. Chúng là phần hợp đồng minh họa, chưa phải thư viện RabbitMQ có sẵn. `OrderPaidEvent.parse` cũng phải xử lý JSON/charset/size/schema/tenant validation an toàn.

**Không sao chép nguyên xi sang production:**

- `catch (Exception)` gộp mọi lỗi thành reject-to-DLX, có thể gửi cả lỗi DB tạm thời vào DLQ. Cần **classifier + retry budget + reconciliation**.
- Nếu DLX/DLRK/binding của source không đúng, `basicReject(..., false)` có thể làm message không được giữ ở DLQ theo độ tin cậy của đường dead-letter hiện hành.
- `messageId` do publisher đặt; nếu contract không yêu cầu `messageId=eventId` thì phải đọc identity từ nguồn đã được xác thực thay vì tự suy đoán.
- `Channel` không được chia tùy tiện giữa nhiều threads; ACK trên **channel nhận delivery**. Khi channel mất, delivery tag cũ không dùng được trên channel mới.
- `basicQos(10)` giới hạn outstanding deliveries, **không** bảo đảm business serialization hoặc đúng thứ tự commit. Handler đồng bộ ở ví dụ làm đơn giản hóa.
- Với dữ liệu nhạy cảm, không log toàn bộ body; chỉ log IDs, trạng thái và lỗi đã phân loại.

### 11.3. Khi `messageId` thiếu phải làm sao?

Không nên tạo UUID mới ngay trong consumer rồi gọi đó là ID chống trùng: khi broker redeliver, một UUID khác sẽ được tạo, biến duplicate thành event mới. Các lựa chọn:

1. **Hợp đồng bắt buộc ID:** reject/quarantine message thiếu `messageId` hoặc `eventId`, thông báo upstream sửa publisher.
2. **Business key có hợp đồng rõ:** lấy `paymentRequestId` hoặc `invoiceKey` đã được xác minh từ payload, chống trùng nghiệp vụ.
3. **Legacy integration:** một adapter ở ingress **gắn ID ổn định có khả năng replay** và lưu mapping ở nguồn bền vững.
4. **Fingerprint có phạm vi rõ:** chỉ cân nhắc nếu domain xác nhận hai payload có cùng canonical form **thật sự là cùng logical event**; không dùng hash body tùy tiện làm default.

Hash body có thể nhầm hai message hợp lệ trùng nội dung nhưng là hai thao tác riêng biệt; cũng có thể cho hai bản sao cùng ý định thành **hash khác** vì timestamp, thứ tự JSON fields hoặc metadata.

## 12. Spring AMQP: transaction + marker trong service khác listener

Trong Spring Boot/Spring AMQP, `@RabbitListener` là cổng nhận delivery. Logic dedup nên nằm trong một **service transaction độc lập**, để có thể unit/integration test và bảo đảm Spring AOP `@Transactional` hoạt động đúng trên lời gọi qua bean.

### 12.1. Service idempotent với PostgreSQL/JdbcTemplate

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.util.UUID;

enum ApplyResult {
    APPLIED, EVENT_ALREADY_PROCESSED, BUSINESS_ALREADY_APPLIED
}

@Service
public class InvoiceApplyService {
    private final JdbcTemplate jdbc;

    public InvoiceApplyService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public ApplyResult applyOnce(
            String tenantId, String eventId, OrderPaidEvent event) {

        int markerInserted = jdbc.update(
                """
                INSERT INTO processed_events
                    (tenant_id, consumer_group, event_id)
                VALUES (?, 'billing-invoice', ?)
                ON CONFLICT (tenant_id, consumer_group, event_id)
                    DO NOTHING
                """,
                tenantId, eventId);

        if (markerInserted == 0) {
            return ApplyResult.EVENT_ALREADY_PROCESSED;
        }

        // Định danh invoice áp dụng cho cả hai logical event IDs
        // cùng yêu cầu tạo FINAL invoice của một order trong một kỳ.
        UUID invoiceId = UUID.randomUUID();
        int invoiceInserted = jdbc.update(
                """
                INSERT INTO invoices
                  (id, tenant_id, order_id, invoice_type,
                   billing_period, amount_cents, currency)
                VALUES (?, ?, ?, 'FINAL', ?, ?, ?)
                ON CONFLICT
                  (tenant_id, order_id, invoice_type, billing_period)
                DO NOTHING
                """,
                invoiceId,
                tenantId,
                event.orderId(),
                event.billingPeriod(),
                event.amountCents(),
                event.currency());

        if (invoiceInserted == 1) {
            return ApplyResult.APPLIED;
        }

        // Business key đã có; PHẢI kiểm hợp đồng business result
        // (amount/currency/schema) trước khi xem là duplicate vô hại.
        Integer matches = jdbc.queryForObject(
                """
                SELECT COUNT(*) FROM invoices
                WHERE tenant_id = ?
                  AND order_id = ?
                  AND invoice_type = 'FINAL'
                  AND billing_period = ?
                  AND amount_cents = ?
                  AND currency = ?
                """,
                Integer.class,
                tenantId,
                event.orderId(),
                event.billingPeriod(),
                event.amountCents(),
                event.currency());

        if (matches == null || matches != 1) {
            throw new IllegalStateException(
                    "Same invoice key, conflicting business payload");
        }
        return ApplyResult.BUSINESS_ALREADY_APPLIED;
    }
}
```

**Giả định:** PostgreSQL, hai bảng `processed_events` và `invoices` đã được khai báo theo mục 9, `OrderPaidEvent` là DTO có `orderId`, `billingPeriod`, `amountCents`, `currency`. Đây là ví dụ tập trung vào **dedup trong cùng database**; nó chưa có service validation đầy đủ, ledger, hoàn tiền, transaction isolation tùy domain hoặc audit trường hợp conflict.

Điểm quan trọng: khi `InvoiceApplyService.applyOnce` trả về, transaction đã commit thành công (nếu không có ngoại lệ và transaction manager hoạt động đúng). Nếu `INSERT invoice` hoặc `SELECT` lỗi, transaction rollback, **marker insert cũng rollback**, nên lần giao sau có thể thử lại.

**Chính sách conflict:** code ném exception khi cùng business key nhưng amount/currency không khớp. Production cần phân loại thành **PERMANENT_CONFLICT**, lưu case ở **error store/quarantine** và alert, tránh requeue vô hạn. Không xem `COUNT(*)=1` là đủ để phân biệt mọi revision hợp lệ nếu domain cho phép sửa hóa đơn; phải cập nhật contract theo nghiệp vụ thật.

### 12.2. Spring listener đọc cả message property và payload

```java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingInvoiceListener {
    private final InvoiceApplyService service;

    public BillingInvoiceListener(InvoiceApplyService service) {
        this.service = service;
    }

    @RabbitListener(queues = "orders.paid.work")
    public void onMessage(Message message) {
        String messageId =
                message.getMessageProperties().getMessageId();

        // Parser/schema/tenant resolver do ứng dụng triển khai.
        OrderPaidEvent event =
                OrderPaidEvent.fromJson(message.getBody());

        if (messageId == null ||
                !messageId.equals(event.eventId())) {
            throw new InvalidEventException(
                    "Missing/mismatching event identity");
        }

        ApplyResult result = service.applyOnce(
                event.tenantId(), event.eventId(), event);
        // Không gọi basicAck ở đây với Spring AUTO:
        // container ACK khi listener return thành công.
    }
}
```

`OrderPaidEvent.fromJson`, `InvalidEventException` và các class domain là **mẫu cần triển khai**, không phải API Spring AMQP tự cung cấp. `event.tenantId()` phải được xác minh theo principal/source chứ không tin tùy tiện body.

### 12.3. Phân biệt Spring AUTO và AMQP autoAck

Với Spring `AcknowledgeMode.AUTO`, listener container thường ACK sau khi method **trả về thành công**. Điều này khác hẳn `autoAck=true` của AMQP (broker xem delivery được nhận không chờ ứng dụng ACK). Khi listener ném lỗi:

- Error handler và retry advice quyết định reject/requeue theo cấu hình.
- Với permanent identity/schema conflict, dùng `AmqpRejectAndDontRequeueException`/custom recoverer theo policy, **đưa tới quarantine đã provision**.
- Với transient DB failure, dùng retry hữu hạn/backoff, không biến lỗi thành **ACK thành công**.
- Nếu listener trả về ngay rồi xử lý async fire-and-forget, container có thể ACK **trước DB commit**, làm hỏng logic bảo toàn message. Dùng async acknowledgement contract phù hợp hoặc xử lý đồng bộ cho ví dụ cơ bản.

### 12.4. Tại sao `@Transactional` trên listener chưa đủ?

`@Transactional` chỉ quản lý những tài nguyên được transaction manager hỗ trợ. Một handler vừa cập nhật PostgreSQL vừa gọi external payment API và ACK RabbitMQ không tự trở thành một distributed atomic transaction. Mẫu an toàn hơn là:

```text
RabbitMQ message
    ↓
DB transaction:
    - processed_events marker
    - business state update
    - outbox intent cho external side effect
    ↓
COMMIT
    ↓
Consumer ACK
    ↓
Outbox relay → external API với stable idempotency key
```

Đừng gọi payment gateway rồi ghi `processed_events` sau đó mà giả định transaction PostgreSQL sẽ rollback được charge ở gateway nếu DB commit lỗi.

## 13. Hai message với ID khác nhau: business uniqueness là hàng rào cuối

Một ví dụ thường gặp ở hệ thống xuất hóa đơn:

```json
{
  "messageId": "evt-A",
  "eventId": "evt-A",
  "tenantId": "tenant-blue",
  "orderId": "order-42",
  "invoiceType": "FINAL",
  "billingPeriod": "2026-11",
  "amountCents": 125000,
  "currency": "USD"
}
```

Message tiếp theo:

```json
{
  "messageId": "evt-B",
  "eventId": "evt-B",
  "tenantId": "tenant-blue",
  "orderId": "order-42",
  "invoiceType": "FINAL",
  "billingPeriod": "2026-11",
  "amountCents": 125000,
  "currency": "USD"
}
```

Khi hai messages vào `billing.work`:

| Lớp | `evt-A` | `evt-B` | Kết quả |
| --- | --- | --- | --- |
| Event dedup `(group,eventId)` | Chưa có → xử lý | Khác ID → cũng chưa có | Cả hai được xem là event mới |
| Unique invoice business key | Chưa có → insert | Đã có → không insert | **Chỉ một invoice** |
| Payload consistency | Amount/currency đúng | Cùng amount/currency | Có thể coi business already applied |
| ACK | Sau commit | Sau xác nhận invariant trong transaction | Không vòng retry vô hạn |

Nếu `evt-B` thay `amountCents=999999`, kết quả khác: **cùng business operation key nhưng nội dung mâu thuẫn**. Không tự bỏ qua vì “ID trùng”, và cũng không tự tạo invoice mới. Cần **conflict/quarantine, audit và quyết định nghiệp vụ**.

## 14. Key contract nên được ghi vào schema/sự kiện

Một hợp đồng event rõ ràng:

```json
{
  "eventId": "evt-42",
  "eventType": "OrderPaid",
  "schemaVersion": 3,
  "source": "order-service",
  "tenantId": "tenant-blue",
  "aggregateId": "order-42",
  "aggregateVersion": 8,
  "correlationId": "req-99",
  "causationId": "cmd-pay-77",
  "operation": {
    "type": "CAPTURE_PAYMENT",
    "paymentRequestId": "pay-77"
  },
  "payload": {
    "amountCents": 125000,
    "currency": "USD"
  }
}
```

### Contract khuyến nghị

- `eventId`: duy nhất theo scope định nghĩa; **không đổi khi replay cùng domain event**.
- `BasicProperties.messageId=eventId`: quy ước nhất quán nếu consumer dùng `messageId` để event dedup.
- `aggregateId/aggregateVersion`: phục vụ sequencing/projection; **không dùng aggregateId một mình** làm event dedup.
- `paymentRequestId`: khóa cho **payment operation** nếu nghiệp vụ yêu cầu một capture cho request đó.
- `correlationId/causationId`: để trace quan hệ giữa các bước; **không mặc định là dedup key**.
- `schemaVersion`: giúp parser hiểu định dạng; thay schemaVersion **không tự biến một business event thành event mới**.
- `source`/`tenantId`: namespace nếu cần; xác minh authorization từ nguồn thực.

**Schema evolution:** nếu event cũ được replay sau nâng cấp schema, nên giữ `eventId` ban đầu. Nếu mục tiêu là **rebuild projection** từ events cũ, sử dụng `projectionVersion/rebuildScope` riêng để cho phép tính toán lại, thay vì đổi ID domain event bất chấp downstream side effects.

## 15. External side effect: thanh toán, email và HTTP không cùng transaction với DB

Nếu consumer cập nhật database **và** gọi một hệ thống ngoài, chỉ dùng `processed_events` chưa chắc đủ để tránh side effect lặp. Một trong những cửa sổ lỗi khó nhất:

```mermaid
sequenceDiagram
    participant MQ as RabbitMQ
    participant C as Payment consumer
    participant PG as Payment gateway
    participant DB as Application DB
    MQ-->>C: Deliver evt-42
    C->>PG: Capture payment pay-7
    PG-->>C: HTTP 200 CAPTURED
    Note over C: Process crash trước DB commit/ACK
    MQ-->>C: Redelivery evt-42
    C->>DB: Chưa có processed marker
    Note over C: Nếu gọi capture ID mới, có nguy cơ trừ tiền lần hai
```

Ngay cả khi messageId giống nhau, **không có marker DB** vì transaction chưa commit. Nếu API gateway không hỗ trợ idempotency hoặc truy vấn trạng thái, hệ thống không thể suy một cách chắc chắn chỉ từ RabbitMQ rằng lần capture đầu đã xảy ra hay chưa.

### 15.1. Giữ ổn định external idempotency key

Nếu gateway hỗ trợ idempotency theo một key, ứng dụng nên dùng **business operation ID** ổn định:

```text
paymentRequestId = pay-7
external idempotency key = merchant-12:CAPTURE:pay-7

RabbitMQ lần 1:
  messageId=evt-A
  paymentRequestId=pay-7

RabbitMQ lần 2 / re-drive:
  messageId=evt-A hoặc evt-B
  paymentRequestId=pay-7

Gateway requests đều dùng CÙNG external idempotency key.
```

Key `merchant-12:CAPTURE:pay-7` là minh họa; cần đảm bảo giới hạn độ dài/charset, thời gian lưu idempotency và semantics response của gateway thực tế. **Không phải API nào cũng giữ idempotency key vĩnh viễn**: nếu provider hết thời hạn cache, một retry muộn vẫn có thể tạo charge mới, nên ứng dụng cần reconciliation/ledger.

### 15.2. Workflow kết hợp state store và external API

```mermaid
flowchart TD
    D["RabbitMQ delivery"] --> L["Claim operationId<br/>durable state + lease"]
    L --> S{"Operation status?"}
    S -->|COMPLETED| A["ACK delivery, không gọi lại"]
    S -->|PROCESSING bởi worker khác| H["Defer/hold có giới hạn<br/>không tự ACK bừa"]
    S -->|NEW/RETRYABLE| E["Call external API<br/>stable idempotency key"]
    E --> R{"External response"}
    R -->|Success| COM["Commit COMPLETED + result"]
    COM --> A
    R -->|Timeout/unknown| U["Persist UNKNOWN<br/>query status/reconcile"]
    U --> A2["ACK chỉ sau durable handoff"]
    R -->|Permanent conflict| F["Persist FAILED_FINAL<br/>quarantine"]
    F --> A2
```

**Điểm dừng quan trọng:** khi external side effect ở trạng thái `UNKNOWN`, không coi HTTP timeout là chắc chắn thất bại; đừng tạo một idempotency key khác để “thử mới”. Nếu external API không hỗ trợ khóa chống trùng, chỉ có thể xây các quy trình nghiệp vụ giảm rủi ro/đối soát/compensation, không hứa exactly-once tuyệt đối.

### 15.3. API hỗ trợ idempotency thường cần cả payload consistency

Một payment request có cùng idempotency key nhưng lần sau thay `amount=125000` thành `amount=500000` **không** được tự động xem là cùng tác vụ hợp lệ. Nên lưu **request fingerprint và expected result** cho business operation. Khi một key được dùng lại với payload khác, trả lỗi conflict và alert thay vì thực hiện yêu cầu mới.

### 15.4. Email và webhook cũng có business uniqueness

Một message `CustomerRegistered` có thể được gửi lại. Nếu yêu cầu “chỉ gửi một welcome email trong campaign X”, ID nghiệp vụ phù hợp là **`(customerId, campaignId, messagePurpose)`**, không nhất thiết `eventId`. Nhưng nếu cùng customer được phép nhận **nhiều thông báo hợp lệ**, sử dụng `customerId` đơn lẻ sẽ làm mất những lần gửi sau.

Với email provider không có idempotent send API, lưu **send intent** và theo dõi provider message/status; khi timeout sau lệnh send, chuyển sang reconciliation hoặc chấp nhận một chiến lược at-least-once có thể gửi trùng theo thỏa thuận nghiệp vụ. Không dùng `messageId` để tuyên bố chắc chắn không thể gửi email hai lần.

## 16. In-progress marker, lease và fencing: khi effect không thể nằm cùng transaction

Mẫu **marker + effect trong một DB transaction** của mục 9 rất mạnh, nhưng một lần gọi external API có thể kéo dài nhiều giây hoặc timeout không rõ. Không nên giữ PostgreSQL transaction mở qua toàn bộ network call. Khi phải chia nhiều transactions, lưu trạng thái rõ:

```text
NEW → PROCESSING → COMPLETED
           ├────→ UNKNOWN → RECONCILING → COMPLETED/FAILED_FINAL
           ├────→ RETRY_READY
           └────→ FAILED_FINAL
```

### 16.1. Bảng operation idempotency

```sql
CREATE TABLE business_operations (
    tenant_id         VARCHAR(80) NOT NULL,
    operation_type    VARCHAR(80) NOT NULL,
    operation_id      VARCHAR(160) NOT NULL,
    payload_digest    VARCHAR(128) NOT NULL,
    status            VARCHAR(30) NOT NULL,
    result_reference  VARCHAR(160),
    lease_owner       VARCHAR(120),
    lease_until       TIMESTAMPTZ,
    generation        BIGINT NOT NULL DEFAULT 0,
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, operation_type, operation_id)
);
```

Ở đây `payload_digest` chỉ hỗ trợ **phát hiện cùng key nhưng payload khác**, không phải nguồn chính tạo ID. Digest phải tính trên **canonical business fields**, dùng thuật toán và phiên bản canonicalization được kiểm soát; nếu dữ liệu có bí mật dễ đoán, cân nhắc HMAC hoặc lưu các trường đã mã hóa thay vì công bố hash ra ngoài.

### 16.2. Phân biệt ba trạng thái marker

| Marker state | Ý nghĩa | Consumer nhận lại cùng operation ID nên làm gì? |
| --- | --- | --- |
| `COMPLETED` | Kết quả nghiệp vụ đã được commit/đối soát | Không thực hiện side effect lại, trả/ghi nhận kết quả cũ |
| `PROCESSING` (lease còn hiệu lực) | Có worker đang giữ quyền xử lý | Không tự chạy song song; defer/đợi có giới hạn |
| `PROCESSING` (lease hết) | Owner có thể chết hoặc bị treo | Claim thế hệ mới có fencing; đối soát effect cũ trước retry |
| `UNKNOWN` | Side effect có thể đã thực hiện | Truy vấn downstream/idempotency status, không gửi lại mù |
| `FAILED_FINAL` | Đã có kết luận không tự retry | Quarantine/manual review theo policy |
| `RETRY_READY` | Đã xác định được phép thử lại | Claim trong budget, dùng cùng business operation ID |

**Không bao giờ coi `PROCESSING` committed marker là “đã xử lý xong”**. Nếu ACK mọi duplicate khi thấy row tồn tại, công việc đang dở có thể bị mất khi worker owner thực tế đã chết.

### 16.3. Lease và fencing generation

```text
Operation pay-7:
  Generation=12, owner=worker-A
  Lease timeout

Worker B claim:
  Generation=13, owner=worker-B

Worker A tỉnh dậy, thử ghi result với generation=12
  UPDATE ... WHERE generation=12 → 0 rows
  Không được ghi đè trạng thái của worker B
```

Fencing bảo vệ **state store**, nhưng **không tự ngăn một request HTTP cũ đang chạy** tiếp tục tác động lên gateway. Vì thế vẫn cần stable gateway idempotency key/reconciliation. Lease quá ngắn có thể tạo overlap; lease quá dài khiến recovery chậm. Chọn theo timeout/heartbeat thực tế và theo dõi expired leases.

### 16.4. Outbox và inbox phối hợp

```mermaid
flowchart LR
    MQ["RabbitMQ delivery"] --> IN["Inbox/processed_events<br/>consumerGroup + eventId"]
    IN --> TX["DB transaction<br/>business intent + op key"]
    TX --> OUT["Outbox command<br/>operationId=pay-7"]
    OUT --> RELAY["External API worker"]
    RELAY --> API["Gateway idempotency<br/>merchant:CAPTURE:pay-7"]
    API --> REC["Business result<br/>COMPLETED / UNKNOWN"]
```

Consumer chỉ ACK RabbitMQ sau khi **DB transaction lưu inbox/intent** thành công. Outbox worker sau đó thực hiện external side effect có idempotency. Cách tách này giảm phụ thuộc vào broker delivery lifecycle, nhưng tạo yêu cầu vận hành **outbox/inbox backlog, retention, leases và deadline**.

## 17. Ordering và version: `messageId` không đủ bảo vệ trạng thái

Cho dù event IDs được dedupe hoàn hảo, hai event hợp lệ khác ID vẫn có thể đến **sai thứ tự**:

```text
Order-42:
  evt-8  version=8  PAID
  evt-9  version=9  SHIPPED

RabbitMQ deliver evt-9 trước evt-8.
```

Nếu consumer chỉ kiểm `processed_events(eventId)`, cả hai là mới, và `SHIPPED` có thể commit trước `PAID`. Cần thêm **aggregate version/sequence**:

```sql
-- Ví dụ cập nhật projection đúng phiên bản:
UPDATE order_projection
SET status = :next_status,
    aggregate_version = :incoming_version
WHERE tenant_id = :tenant_id
  AND order_id = :order_id
  AND aggregate_version = :incoming_version - 1;
```

Kết quả affected rows:

- `1`: có thể áp dụng transition nếu business rules hợp lệ.
- `0`: cần phân biệt **duplicate/cũ**, **version gap**, **missing aggregate** hoặc **concurrent update conflict**; không tự ACK rồi bỏ event không có nguồn khôi phục.

### 17.1. Khi gặp version gap

Nếu version 9 đến trước 8 và consumer giữ 9 **unacked** với prefetch=1 trong khi 8 nằm phía sau cùng queue, có thể tạo **vòng chờ**. Thay vì chờ vô hạn:

1. Lưu event 9 vào **durable inbox/hold store theo `(aggregateId, version)`**.
2. ACK delivery 9 **chỉ sau inbox commit**.
3. Tiếp tục nhận version 8, áp dụng nó nếu hợp lệ.
4. Sau đó lấy event 9 từ inbox để áp dụng.
5. Nếu quá thời gian mà không có version 8, điều tra source/outbox và reconciliate.

### 17.2. Khi replay projection

Một projection mới có thể cần **đọc lại toàn bộ sự kiện cũ để tính lại trạng thái**; đó không phải “duplicate delivery cần bỏ hết”. Có thể dùng:

```text
Original effect scope: orders-projection-v1
Rebuild effect scope:  orders-projection-v2-rebuild
```

Trong scope rebuild, việc áp lại cùng eventId là **có chủ đích** cho projection mới. Nhưng **không tái chạy external payment/send-email** theo scope rebuild: chúng là side effects không cần replay. Tách **pure projections** khỏi **irreversible side effects** và định nghĩa scope của từng consumer effect rõ ràng.

## 18. Fanout nhiều queue: mỗi consumer group có quyền xử lý cùng event

RabbitMQ exchange `orders.events` có thể route `OrderPaid(evt-42)` tới nhiều queues:

```mermaid
flowchart TB
    EX["orders.events<br/>topic exchange"] -->|"order.paid"| BQ["billing.jobs"]
    EX -->|"order.paid"| AQ["audit.jobs"]
    EX -->|"order.paid"| NQ["notification.jobs"]
    BQ --> B["Billing effect<br/>scope=billing"]
    AQ --> A["Audit effect<br/>scope=audit"]
    NQ --> N["Notification effect<br/>scope=notification"]
```

Đây **không phải duplicate cần triệt tiêu giữa các queues**. Billing, Audit và Notification có **ba nghĩa vụ xử lý độc lập**. Nếu dùng một global unique marker chỉ trên `eventId=evt-42`, consumer đầu tiên commit có thể khiến hai consumer khác **bỏ công việc hợp lệ**.

| Queue / consumer effect | Dedup key hợp lệ | Business key bổ sung |
| --- | --- | --- |
| `billing.jobs` | `(tenant, billing, evt-42)` | `(tenant, paymentRequestId)` |
| `audit.jobs` | `(tenant, audit, evt-42)` | `(tenant, auditEventId)` theo contract |
| `notification.jobs` | `(tenant, notification, evt-42)` | `(customerId, campaignId, purpose)` |

Nếu một event phải gửi **hai loại notification** độc lập trong cùng consumer group, cần tách effect scope hoặc atomic transaction của cả hai effects; không đánh dấu chung `processed(evt-42)` thành công trước khi cả hai nghĩa vụ được ghi bền vững.

### Re-drive từ DLQ cũng có thể tạo bản sao ở các nhóm khác

Giả sử chỉ Audit thất bại, operator publish lại `evt-42` vào **exchange gốc**. Broker có thể route lại tới **Billing và Notification** dù hai nhóm đã thành công. Mỗi group phải có dedup độc lập; tốt hơn, **route retry có phạm vi đúng consumer group** khi nghiệp vụ yêu cầu chỉ replay Audit.

## 19. Retention: nhớ khóa chống trùng trong bao lâu?

Một thiết kế dedupe thường hoạt động tốt khi mới triển khai, nhưng sau vài tháng đội vận hành đặt job **xóa toàn bộ `processed_events` cũ hơn 7 ngày** để giảm dung lượng. Nếu một DLQ được re-drive sau 30 ngày, cùng event có thể được xử lý lại vì marker đã bị xóa.

### 19.1. Các mốc thời gian cần cộng vào bài toán

```text
T0               Event phát lần đầu
T0 + 1h          Consumer đã apply, ghi processed marker
T0 + 7d          Job dọn marker cũ
T0 + 30d         Operator re-drive event từ DLQ
                  -> Marker không còn, duplicate có thể apply lại
```

**Idempotency retention phải tương thích cửa sổ replay**, không chỉ thời gian message bình thường nằm trong queue. Những nguồn replay gồm:

- Consumer redelivery sau failover/restart.
- Publisher outbox giữ pending lâu vì broker resource alarm.
- DLQ/quarantine chờ operator triage hàng ngày/hàng tuần.
- Batch reprocessing, khôi phục backup, rebuild projections.
- Client retry theo hợp đồng API.
- Các side effects tài chính có vòng đời kiểm tra/settlement dài.

### 19.2. Phân biệt marker và business constraint

| Bằng chứng | Retention điển hình theo contract | Khi bị xóa |
| --- | --- | --- |
| `processed_events(eventId)` | Tối thiểu đủ cho replay window/SLAs | Event cũ có thể được xem như mới |
| `invoices` với unique invoice business key | Theo vòng đời hồ sơ nghiệp vụ | Không còn chứng cứ invoice đã tạo |
| `business_operations(paymentRequestId)` | Theo thời hạn idempotency/settlement | Payment operation cũ có thể chạy lại |
| API idempotency response cache | Theo retry window công bố cho clients | Client retry quá hạn có thể thành request mới |
| DLQ/quarantine record | Theo triage và compliance rules | Mất khả năng phục hồi sự kiện lỗi |
| Outbox event | Cho tới publish confirmed/replay audit theo chính sách | Có thể mất nguồn để phát lại |

**Business unique constraint có thể bền hơn marker ngắn hạn.** Ví dụ dù xóa `processed_events` sau 90 ngày, unique invoice key vẫn có thể chặn tạo hóa đơn trùng. Nhưng không vì vậy mà xóa hết markers khi còn những side effects khác **không có constraint tương đương**.

### 19.3. Chiến lược lưu trữ có giới hạn

- Dùng **partitioning theo thời gian/scope**, archive marker phù hợp thay vì giữ một bảng nóng vô hạn.
- Với side effect không thể lặp như thanh toán, lưu **business operation/result** lâu theo quy định domain.
- Nếu muốn xóa markers, xác định **max supported replay age** và chặn/manual review sự kiện quá cũ chưa thể đối soát.
- Giữ **schema version, event type/source/scope** đủ để hiểu key của dữ liệu lịch sử.
- Đảm bảo retention của **outbox/inbox/DLQ** không xung đột bất ngờ.
- Việc xóa/anonymize theo quyền riêng tư vẫn phải tuân thủ chính sách dữ liệu; có thể dùng reference/tombstone không chứa raw PII khi được phép.

**Không có thời hạn lưu chung cho mọi hệ thống.** Mỗi consumer effect cần một hợp đồng replay/retention cụ thể, đủ để chứng minh nguyên tắc chống trùng.

## 20. “Cùng khóa, khác payload” là conflict, không phải duplicate vô hại

Nếu một client gửi:

```json
{
  "idempotencyKey": "pay-42",
  "orderId": "order-7",
  "amountCents": 125000,
  "currency": "USD"
}
```

Sau đó gửi lại:

```json
{
  "idempotencyKey": "pay-42",
  "orderId": "order-7",
  "amountCents": 150000,
  "currency": "USD"
}
```

Cùng `idempotencyKey` nhưng số tiền khác nhau. Nếu code đơn giản “key đã có → trả success”, người dùng có thể tưởng yêu cầu `150000` đã được thu trong khi chỉ có giao dịch `125000`. Nếu code “key mới/đổi số tiền → chạy tiếp” thì vi phạm ý nghĩa idempotency key.

### 20.1. Phân loại ba trường hợp

| Key | Payload theo business contract | Xử lý |
| --- | --- | --- |
| **Chưa tồn tại** | Hợp lệ | Claim operation, thực hiện mới |
| **Đã tồn tại** | Tương đương về ý nghĩa nghiệp vụ | Trả kết quả cũ/ACK duplicate sau xác minh trạng thái |
| **Đã tồn tại** | Không tương đương / conflict | Báo lỗi `IDEMPOTENCY_KEY_CONFLICT`, không thực hiện side effect mới |

**Không dùng equality của raw JSON bytes** nếu các trường không quan trọng như `requestedAt`, order field hay whitespace có thể đổi mà vẫn là cùng yêu cầu. Ngược lại, không bỏ qua field quan trọng như `amount`, `currency`, `payee`, `invoiceType`. Nên định nghĩa canonicalization **có version** và kiểm logic tương đương theo domain.

### 20.2. Chuẩn hóa khóa trước khi lưu

Một số quy tắc cần quyết định:

- `pay-42` và `PAY-42`: **cùng hay khác**?
- `2026-11-01T00:00:00Z` và `2026-11-01T07:00:00+07:00`: có cùng một thời điểm không?
- `1250.00` và `1250`: cùng số tiền không? Nên dùng **integer minor units** khi nghiệp vụ cho phép.
- Unicode normalization trong external references.
- `null`/missing/empty string có cùng nghĩa không?
- `invoicePeriod` theo timezone nào? Có dùng khoảng [start,end) chuẩn không?

Không dùng `String.trim().toLowerCase()` cho mọi trường bất chấp semantics; ví dụ một số provider IDs hoặc token có phân biệt chữ hoa/thường.

### 20.3. Hash payload không giải quyết business identity

Một số hệ thống lấy `SHA-256(body)` làm dedup key. Cách này có rủi ro:

1. Hai yêu cầu **hợp lệ độc lập** có body giống hệt sẽ bị coi duplicate.
2. Cùng một yêu cầu có thêm timestamp/tracing field sẽ tạo hash khác.
3. Canonical JSON sai có thể làm kết quả không ổn định giữa languages.
4. Hash không có **scope/effect identity**, có thể gộp nhầm các consumers.
5. Công khai hash của dữ liệu dễ đoán có thể làm lộ thông tin qua dictionary attacks.

Dùng hash/fingerprint để **kiểm conflict cho một business idempotency key đã có**, không thay thế việc chọn logical operation ID.

## 21. DLX, retries, quorum queue và độ tin cậy của dedup

Dedup phải chịu được các cơ chế RabbitMQ mà người phát triển dùng để làm hệ thống tin cậy hơn:

### 21.1. Consumer manual ACK và redelivery

`basicAck(tag,false)` xác nhận **delivery** trên channel, không xác nhận business state. Quy trình đúng cho effect cùng database:

```text
Receive → validate → DB transaction (marker + business effect)
        → COMMIT OK → consumer basicAck
```

Nếu DB commit thành công nhưng ACK thất lạc, RabbitMQ có thể redeliver; unique marker giúp xử lý lại an toàn. Nếu ACK được gửi trước DB commit rồi process crash, broker có thể coi delivery đã xong và **không redeliver**, dù business effect chưa thực hiện.

### 21.2. Publisher confirms và outbox replay

Publisher ACK xác nhận broker tiếp nhận publish theo semantics, không phải consumer completed. Nếu ACK publisher thất lạc, relay retry có thể làm cùng `eventId` xuất hiện **nhiều message copies**; dedup theo stable event ID sẽ lọc ở ứng dụng.

### 21.3. Dead-letter, TTL retry và manual re-drive

RabbitMQ có thể thêm `x-death` khi message bị dead-letter, và TTL retry queue có thể đưa message trở lại source sau một khoảng chờ. Đừng thay business `eventId` khi đưa qua retry lane, **trừ khi thật sự tạo một business event mới theo contract**.

Đối với DLQ:

- Source queue có DLX/DLRK/binding đúng là điều kiện để message đến DLQ.
- DLQ phải có owner, retention và re-drive policy.
- Re-drive **giữ cùng logical event ID** cho replay của cùng event.
- Nếu thực chất là **compensating command** mới, tạo `commandId` mới, ghi `causationId` tới event cũ và bảo vệ business effect bằng key riêng.

### 21.4. Quorum queue không tự dedupe theo `messageId`

Quorum queue giúp quản lý replicated queue availability/durability theo semantics của nó; nó **không biến `BasicProperties.messageId` thành một unique key tự kiểm cho toàn broker**. Quorum `delivery-limit` chặn một số vòng redelivery, nhưng không biết invoice đã được tạo hay gateway đã capture payment. Business dedup vẫn phải nằm ở application/domain state.

### 21.5. SAC không thay business idempotency

Single Active Consumer giới hạn **một consumer registration active mỗi queue** nhưng một active consumer vẫn có thể xử lý nhiều deliveries song song (`prefetch>1` + async tasks). Nếu crash sau commit trước ACK, standby có thể nhận redelivery. Vẫn cần unique key/transaction/idempotency.

**Không có một switch RabbitMQ nào thay thế tất cả:** `durable`, `persistent`, `publisher confirms`, `consumer ACK`, `quorum`, `SAC`, `DLX` đều giải quyết **những lớp vấn đề khác nhau**. Chống trùng đúng cần **business identity + durable state + atomic effect**.

## 22. Monitoring: phải đo duplicate ở đúng lớp

Một hệ thống có **duplicate deliveries** nhiều nhưng **zero duplicate business effects** có thể hoạt động đúng theo thiết kế at-least-once. Ngược lại, một hệ thống không có flag `redelivered=true` vẫn có thể thực hiện **hai payment requests cùng ý định** vì publisher đã tạo hai messageIds mới.

### 22.1. Các chỉ số nên theo dõi

| Nhóm | Metric/biến quan sát | Diễn giải |
| --- | --- | --- |
| Broker delivery | Delivery rate, redelivery rate, ready/unacked | Có replay hoặc crash/ACK loss không? |
| Producer/outbox | Outbox retry count, publisher confirm timeout | Vì sao producer có thể publish duplicate? |
| Event dedup | `event_duplicate_skipped_total` | Cùng event ID được nhận nhiều lần ở một scope |
| Business dedup | `business_operation_already_applied_total` | Hai event IDs khác nhau cùng yêu cầu một operation |
| Identity quality | `message_id_missing_total`, `event_id_mismatch_total` | Publisher không tuân hợp đồng identity |
| Conflict | `idempotency_conflict_total` | Cùng operation key, payload/result không khớp |
| Transaction | Unique constraint conflict/retry count, commit latency | DB có race/lock contention không? |
| Processing state | `operation_inflight`, `operation_unknown`, stale leases | Có công việc bị treo hoặc kết quả chưa rõ? |
| Retention | Oldest processed marker, upcoming cleanup, replay age | Đang xóa marker trước replay window không? |
| External effects | Gateway idempotency hit/status reconciliation | Tác vụ bên ngoài có bị gọi lại không? |
| Business invariant | Double invoice/charge detected, version conflict | Có vi phạm **kết quả nghiệp vụ** không? |
| DLQ | DLQ ready/age/re-drive rate | Event cũ có thể quay về sau retention không? |

Tên metrics trong bảng là **khái niệm thiết kế**, không phải RabbitMQ tự xuất tất cả. Application phải instrument các quyết định dedup và state transitions.

### 22.2. Tên metric minh họa ở ứng dụng

```text
message_identity_missing_total{producer,consumer_group}
message_identity_conflict_total{consumer_group,error_type}
event_dedup_skipped_total{consumer_group}
business_operation_dedup_total{effect_type}
business_operation_unknown_total{effect_type}
business_operation_reconcile_total{effect_type,outcome}
consumer_transaction_conflict_total{consumer_group}
business_duplicate_effect_detected_total{effect_type}
processed_marker_retention_age_seconds{consumer_group}
dlq_redrive_replayed_total{consumer_group}
```

Không dùng `messageId`, `eventId`, `customerId`, `orderId` làm **Prometheus labels có cardinality không giới hạn**. Giữ các ID đó trong structured logs/traces có kiểm soát truy cập và retention phù hợp. Metric theo producer/consumer group/effect type nên có tập nhãn hữu hạn.

### 22.3. Log minh họa cho hai lớp chống trùng

```text
INFO event-received messageId=evt-42 eventId=evt-42
     consumerGroup=billing tenant=tenant-blue
INFO event-marker-inserted eventId=evt-42
INFO invoice-created invoiceKey=order-42:FINAL:2026-11
INFO transaction-committed eventId=evt-42
INFO delivery-acked eventId=evt-42

WARN event-duplicate-skipped eventId=evt-42
     consumerGroup=billing reason=marker-exists

INFO event-received messageId=evt-99 eventId=evt-99
INFO invoice-already-applied invoiceKey=order-42:FINAL:2026-11
     eventId=evt-99 reason=same-business-operation
```

Log là **minh họa do ứng dụng tự ghi**, không phải RabbitMQ tự log tất cả business events. Nếu có dữ liệu nhạy cảm, dùng reference/safe IDs hoặc masking theo chuẩn doanh nghiệp.

### 22.4. Alert nên phân biệt benign duplicates với bất thường

Đôi lúc số `event_dedup_skipped_total` tăng sau rolling deployment là hệ quả có thể đoán được của consumer crash sau commit, và không nhất thiết nghĩa mất dữ liệu. Nhưng cần điều tra nếu:

- `idempotency_conflict_total` tăng: **cùng key nhưng payload khác**.
- `message_id_missing_total` tăng đột biến sau release producer.
- Event replay age vượt thời gian retention marker.
- `business_duplicate_effect_detected_total > 0` đối với effect nghiêm trọng.
- Số operations `UNKNOWN` tăng và không được đối soát trong SLA.
- Duplicate publisher attempts tăng do broker blocked/confirm timeout.
- DLQ re-drive làm nhiều consumer groups xử lý lại.

**Giá trị success cuối cùng:** không chỉ “dedup hit rate cao”, mà là **mỗi business operation có kết quả hợp lệ và có thể đối soát**, kể cả dưới duplicate/retry/crash.

## 23. Runbook: phát hiện tạo hóa đơn trùng dù đã có `messageId`

Khi người vận hành báo `order-42` có hai hóa đơn, cần tìm xem đây là **duplicate message**, **duplicate operation** hay **business contract cho phép nhiều hóa đơn**.

### Bước 1 — Chọn nguồn sự thật của business effect

Thu thập:

- Hai `invoiceId`, `tenantId`, `orderId`, `invoiceType`, `billingPeriod`, amount/currency.
- Event IDs và `BasicProperties.messageId` từ structured logs nếu có.
- `paymentRequestId`/`commandId`, correlation/causation IDs.
- Source system, consumer group, deployments và thời điểm DB commit.
- Có một unique invoice key trong DB chưa? Nếu có, scope/columns đúng không?

Không chỉ xem RabbitMQ Management queue depth vì nó **không cho biết đã tạo bao nhiêu invoices**.

### Bước 2 — Đối chiếu các ID theo hai trục

| Phát hiện | Khả năng nguyên nhân | Hướng khắc phục |
| --- | --- | --- |
| Cùng `messageId`, cùng `eventId`, hai invoices | Marker không atomic với effect, scope sai hoặc retention mất | Transaction + unique constraint + audit |
| Khác `messageId`, cùng `eventId`, hai invoices | Producer không gắn property ổn định, consumer chỉ tin messageId | Dedupe theo stable eventId + contract |
| Khác `messageId`, khác `eventId`, cùng payment request | Business dedup thiếu | Unique operation ID + downstream idempotency |
| Cùng `orderId`, invoiceType/period khác | Có thể hai nghiệp vụ hợp lệ | Kiểm domain contract, không xóa nhầm |
| Cùng key, amount khác | Conflict, không phải benign duplicate | Quarantine/reconciliation |
| Billing và Audit cùng eventId | Hai consumer effects khác nhau | Scope marker theo consumerGroup |
| DLQ re-drive message cũ sau cleanup | Marker retention quá ngắn | Sửa retention, business constraint |
| External gateway charge hai lần nhưng DB marker một | Gateway call nằm ngoài transaction | External idempotency key/status reconciliation |

### Bước 3 — Kiểm luồng ACK và retry

1. Consumer ACK **trước hay sau** DB commit?
2. Publisher confirm bị timeout rồi outbox relay có tạo `messageId` mới không?
3. Spring listener có `@Async void` hoặc fire-and-forget dẫn tới ACK sớm không?
4. DLX/retry queue/re-drive có giữ `eventId` cũ không?
5. Có nhiều replicas kiểm `exists` rồi insert rời transaction không?
6. Có `Redis SETNX`/cache marker được đánh dấu trước effect không?
7. Có lỗi `406 unknown delivery tag`, channel reconnect, stale consumer làm lặp không?
8. Có source-of-truth để đối soát kết quả external API khi timeout không?

### Bước 4 — Kiểm constraints và schema

Với PostgreSQL, dùng các truy vấn **đọc-only** thích hợp trong môi trường được cấp quyền, ví dụ:

```sql
-- Kiểm các invoice theo business key.
SELECT tenant_id, order_id, invoice_type, billing_period,
       COUNT(*) AS invoice_count
FROM invoices
GROUP BY tenant_id, order_id, invoice_type, billing_period
HAVING COUNT(*) > 1;

-- Kiểm marker của đúng scope/event khi cần.
SELECT tenant_id, consumer_group, event_id, processed_at
FROM processed_events
WHERE event_id = :event_id;
```

Đây là queries theo **schema ví dụ** của bài, không phải bảng RabbitMQ. Khi hệ thống đã có dữ liệu trùng, **không tạo unique constraint bằng một script phá dữ liệu**; cần phân loại invoice nào là hợp lệ, audit, bù trừ theo chính sách kế toán và migration có kiểm soát.

### Bước 5 — Kiểm topology nếu đã re-drive hoặc có nhiều consumer groups

```bash
# Read-only examples, chỉnh vhost theo hạ tầng:
rabbitmqctl list_queues -p /orders \
  name type consumers messages_ready messages_unacknowledged
rabbitmqctl list_bindings -p /orders \
  source_name destination_name routing_key
rabbitmqctl list_policies -p /orders
```

Dấu `\` là cú pháp nối dòng POSIX shell; trên PowerShell đặt mỗi lệnh một dòng. Dùng Management UI/HTTP API đọc metadata để xác minh DLX/queues/bindings; **không purge/delete queue** để chứng minh bài toán chống trùng.

### Bước 6 — Khống chế sự cố và phục hồi

Nếu phát hiện side effect trùng:

1. **Giảm/tạm dừng nguồn tạo side effect** đang sai nhưng giữ event/outbox/inbox bền vững.
2. Chặn những business operations cùng key chưa rõ kết quả; chuyển sang `UNKNOWN`/manual review.
3. Sửa **identity contract hoặc unique constraints** và test trước khi mở lại.
4. Kiểm migration idempotency keys/payload digest/retention.
5. Đối soát/compensate các invoice/payment trùng theo quy trình nghiệp vụ được phê duyệt.
6. Re-drive có scope chính xác, không phát lại event qua mọi consumer groups một cách tùy tiện.
7. Xác nhận business invariants, completion và audit.

Không tự động **refund, xóa hóa đơn hoặc purge data** chỉ vì một duplicate alert; đây là các hành động có hậu quả nghiệp vụ cần quyết định của owner.

## 24. Ma trận sự cố: khóa nào bảo vệ được điều gì?

| Tình huống | Khóa phù hợp | Cần thêm gì? |
| --- | --- | --- |
| Consumer redelivery cùng messageId | Stable `(group,messageId)` hoặc `(group,eventId)` | Atomic processed marker |
| Publisher timeout rồi retry với ID khác | Business event ID ổn định/đọc từ outbox | Sửa publisher identity, không randomize mỗi attempt |
| HTTP create order retry với request ID cũ | `(tenant,requestId)` | Payload conflict validation, response replay |
| Hai domain events tạo cùng final invoice | `(tenant,order,invoiceType,period)` | Unique constraint ở invoice table |
| Payment capture có nhiều request retries | `(merchant,paymentRequestId)` | Gateway idempotency, status reconciliation |
| Một order có nhiều payments hợp lệ | `paymentRequestId`, không chỉ orderId | Domain contract cho nhiều operations |
| Billing và Audit cùng event | `(consumerGroup,eventId)` | Separate scopes/effects |
| Same ID, different payload | Operation key + canonical fingerprint | Conflict policy/quarantine |
| Event thiếu messageId | Payload eventId đã xác thực hoặc quarantine | Không tạo UUID mỗi delivery |
| DLQ re-drive sau 30 ngày | Stable eventId + business unique key | Retention/replay contract |
| Quorum consumer failover | Stable eventId | Dedup transaction sau redelivery |
| Version 9 đến trước 8 | `(aggregateId,version)` + eventId | Conditional transition/durable gap inbox |
| External API timeout sau charge | Payment operation key | Reconcile, không retry mù |
| Worker A lease hết, B xử lý lại | Operation ID + claim generation | Fencing/lease/idempotency |
| Projection rebuild | `(projectionScope,eventId)` | Rebuild scope riêng, không re-run external effects |
| Same `messageId` ở hai tenants | `(tenant,consumerGroup,messageId)` | Tenant authorization |
| Cùng body gửi hai lần hợp lệ | Distinct logical operation IDs | Không dùng hash body làm key mặc định |
| Source message có nhiều side effects | `(effectType,eventId)` hoặc atomic joint transaction | Không mark toàn event done khi effect còn pending |

## 25. Bảo mật và phân quyền của khóa idempotency

Idempotency key thường xuất hiện trong API headers, RabbitMQ properties và database. Nó có thể trở thành một **vùng tấn công** nếu người gửi được quyền tùy ý chọn key và kết quả được trả từ cache mà không xác thực scope.

### 25.1. Những nguyên tắc cần áp dụng

1. **Xác thực publisher/tenant** trước khi chọn namespace. Một sender tenant A không được dùng event ID của tenant B để nhận kết quả hoặc chặn công việc của B.
2. **Không dùng idempotency key làm access token**. Key là định danh thao tác, không chứng minh người gọi có quyền đối với tài nguyên đó.
3. Trước khi trả **kết quả đã xử lý cũ**, vẫn kiểm tra authorization, tenant isolation và payload consistency.
4. Giới hạn độ dài/charset của IDs để tránh DB index abuse, log injection, oversized properties và high-cardinality metrics.
5. Đặt quotas cho số unique requests/keys mà một tenant có thể tạo.
6. Không log payload nhạy cảm; hash/fingerprint cũng cần chính sách dữ liệu và bảo mật nếu nó tiết lộ thông tin dễ đoán.
7. Mã hóa/retention/backup bảng `processed_events`, `business_operations` theo phân loại dữ liệu.
8. Tách quyền `configure` queue/policy khỏi quyền business consumer `read` và publisher `write`.
9. Không dùng replay/re-drive như con đường né kiểm soát authorization hoặc business invariants.

### 25.2. Một key do client gửi không phải sự thật bất biến

Với public API, client có thể dùng lại cùng key nhưng đổi payload; server phải phát hiện conflict. Với internal publisher, có thể tin cậy hơn nếu được xác thực, nhưng vẫn cần **schema validation và unique constraints** để chịu được bug/rollout sai.

**Không đặt sự an toàn của hệ thống thanh toán chỉ vào lời hứa “producer sẽ không bao giờ tạo ID trùng”**. Các rào chắn bên dưới cần có kiểm soát độc lập.

## 26. Bài thực hành: chứng minh dedup đúng dưới những tình huống lỗi

**Môi trường:** RabbitMQ development/test hoặc container độc lập, vhost `dedup-lab`, database test và dữ liệu giả. Không xử lý thanh toán thật, không xóa queue production, không cố ý làm mất quorum trên cluster đang phục vụ. Các bài tập yêu cầu **kiểm tra database/side effects**, không chỉ đếm message đã ACK.

### Bài 1 — `messageId` ổn định khi publisher retry

1. Tạo outbox event `eventId=evt-lab-1`, body và type cố định.
2. Publish vào durable queue test với `messageId=evt-lab-1`.
3. Giả lập publisher không nhận confirm rồi **publish lại cùng eventId**.
4. Cho consumer nhận cả hai copies; ghi marker `(billing,evt-lab-1)` trong DB.
5. Kiểm event được apply đúng một lần, bản sao nhận lần hai được ACK sau khi tìm marker.

**PASS:** `messageId` giữ nguyên qua publish attempts, business effect count = 1, broker có thể deliver 2 lần.

### Bài 2 — Publisher retry tạo UUID mới gây duplicate event

1. Publish cùng logical event hai lần nhưng dùng `messageId=uuid-A` và `uuid-B`.
2. Chạy consumer chỉ dedup bằng messageId, quan sát **hai bản ghi processed markers**.
3. Đặt một business unique constraint trên invoice operation key.
4. Chạy lại và xác minh invoice count = 1 dù hai event IDs khác nhau.
5. Sửa publisher dùng **eventId từ outbox** thay vì UUID tại mỗi publish attempt.

**PASS:** nêu được hạn chế của message ID và vai trò bảo vệ của business uniqueness.

### Bài 3 — Dùng `orderId` một mình làm key làm mất nghiệp vụ hợp lệ

1. Tạo các events `OrderCreated`, `OrderPaid`, `OrderShipped` với cùng `orderId=order-42`.
2. Consumer test sử dụng dedup key `orderId` đơn lẻ, quan sát hai events cuối bị skip sai.
3. Thay bằng `(consumerGroup,eventId)` để chống replay và `(orderId,version)` cho state transition.
4. Kiểm database chuyển lần lượt CREATED → PAID → SHIPPED đúng contract.

**PASS:** ba events hợp lệ đều được xử lý, replay một event không tạo effect thứ hai.

### Bài 4 — Hai consumer groups cùng nhận một event

1. Bind `billing.jobs` và `audit.jobs` với `order.paid` trong exchange test.
2. Publish một event `evt-lab-4`.
3. Dùng **global unique(eventId)**, quan sát consumer group chạy sau có thể bị skip sai.
4. Sửa marker key thành `(consumerGroup,eventId)` và chạy lại.
5. Kiểm Billing tạo invoice **một lần**, Audit lưu audit record **một lần**.

**PASS:** cùng eventId có hai **side effects đúng chủ đích ở hai scopes**, không gây cross-group suppression.

### Bài 5 — Concurrent duplicates với PostgreSQL unique constraint

1. Tạo hai workers cùng nhận cùng event ID (hai publish copies trong lab).
2. Dùng barrier để hai transactions cùng chuẩn bị insert marker một lúc.
3. Thực hiện `INSERT ... ON CONFLICT DO NOTHING` và business update **trong một transaction**.
4. Quan sát một transaction insert marker; transaction kia chờ/nhận conflict theo DB semantics.
5. Kiểm invoice count = 1, marker count = 1, cả hai deliveries cuối được ACK hợp lệ.

**PASS:** tính đúng không phụ thuộc thread scheduling hoặc check-in-memory.

### Bài 6 — Crash giữa marker và business effect

1. Tạo handler test viết marker rồi cố tình throw exception **trước khi invoice insert** nhưng **trong cùng transaction**.
2. Kiểm transaction rollback cả marker.
3. Cho broker redeliver event.
4. Lần này handler hoàn tất marker + effect rồi commit.
5. Kiểm invoice count = 1 và marker được ghi đúng.

**PASS:** không có trạng thái marker `COMPLETED` nhưng business effect chưa tồn tại do commit rời nhau.

### Bài 7 — Crash sau commit, trước consumer ACK

1. Consumer nhận `evt-lab-7`, commit processed marker + business effect.
2. Đóng connection consumer test **trước khi ACK delivery**.
3. Để RabbitMQ redeliver trên connection/channel mới.
4. Handler kiểm marker, không tạo invoice thứ hai; ACK với **delivery tag mới**.
5. Kiểm duplicate-skipped metric tăng, invoice count giữ nguyên.

**PASS:** xử lý đúng at-least-once redelivery mà không nhân side effect.

### Bài 8 — Hai event IDs khác nhau, một invoice business key

1. Gửi `evt-A`, `evt-B` khác ID nhưng cùng `(tenant,orderId,invoiceType,period)`.
2. Đặt cùng amount/currency; kiểm chỉ một invoice được tạo.
3. Thay amount của `evt-B` bằng giá trị khác.
4. Kiểm phát hiện `IDEMPOTENCY_KEY_CONFLICT`, không tạo invoice mới.
5. Ghi quarantine case có owner thay vì requeue vô hạn.

**PASS:** phân biệt **business already applied** với **payload conflict**.

### Bài 9 — Message thiếu `messageId`

1. Publish một message không có `BasicProperties.messageId`.
2. Kiểm consumer không tự gọi UUID random rồi coi đó là stable ID.
3. Với policy bắt buộc ID, chuyển message vào queue quarantine test.
4. Thử adapter legacy với stable `eventId` nằm trong payload và mapping durable được xác minh.
5. Redeliver/replay, kiểm cùng logical event vẫn nhận diện đúng.

**PASS:** không có “ID mới trên mỗi delivery”; dữ liệu thiếu identity được báo rõ cho producer.

### Bài 10 — Same key, different payload

1. Tạo operation `paymentRequestId=pay-42`, amount=125000, currency=USD.
2. Client gửi lại cùng operation ID với amount=150000.
3. Kiểm policy trả conflict, không thực hiện payment mới/không báo thành công giả.
4. Gửi lại cùng key với payload tương đương nhưng thứ tự JSON fields khác.
5. Kiểm canonicalization nhận diện là cùng request khi domain cho phép.

**PASS:** khóa chống trùng luôn đi cùng kiểm tra nội dung/hợp đồng.

### Bài 11 — External payment timeout sau thành công

1. Mock gateway “capture thành công, nhưng HTTP response bị mất”.
2. Consumer đánh dấu `UNKNOWN`, giữ `paymentRequestId` ổn định.
3. Simulate message redelivery và publisher replay.
4. Không tạo capture request ID mới; gọi status API hoặc retry bằng **cùng idempotency key** theo hợp đồng mock gateway.
5. Đối soát `CAPTURED`, ghi `COMPLETED` và kiểm chỉ có một charge.

**PASS:** trạng thái `UNKNOWN` không bị coi là failed hay duplicate completed trước khi có bằng chứng.

### Bài 12 — Cleanup marker trước khi DLQ re-drive

1. Tạo marker `evt-lab-12` đã xử lý; đưa một bản sao vào DLQ test.
2. Giả lập chạy cleanup marker theo retention **ngắn hơn tuổi DLQ**.
3. Re-drive event; chứng minh event dedup không còn marker.
4. Kiểm business unique constraint còn giữ effect count = 1 nếu effect hỗ trợ.
5. Sửa retention theo replay window hoặc chặn/manual review events quá cũ.

**PASS:** nêu được mối quan hệ retention–replay và tránh side effects không thể phục hồi.

### Bài 13 — Replay vào consumer projection mới

1. Một event `evt-lab-13` đã được Billing và projection-v1 xử lý.
2. Tạo projection-v2 mới cần rebuild từ history.
3. Chọn scope `projection-v2`, cho phép event cũ cập nhật projection-v2.
4. Giữ Billing scope/operation key **không cho gọi lại gateway**.
5. Kiểm projection-v2 đúng và external side effects count không tăng.

**PASS:** việc rebuild có chủ đích không bị nhầm với duplicate ở một effect đã hoàn thành.

### Bài 14 — Lease hết hạn và stale worker

1. Worker A claim `pay-42` với `generation=7`, trạng thái `PROCESSING`.
2. Cho lease A hết hạn có kiểm soát rồi worker B claim `generation=8`.
3. Worker A cố commit kết quả bằng generation cũ; DB từ chối update.
4. Worker B reconcile external status trước khi thực hiện request khác.
5. Kiểm operation cuối `COMPLETED` một lần theo idempotency key.

**PASS:** fencing bảo vệ state DB; hệ thống không coi fencing là đủ để chặn side effect bên ngoài.

### Bài 15 — Re-drive qua exchange gốc tới nhiều queues

1. Publish `evt-lab-15` vào exchange fanout/topic: Billing và Audit cùng nhận.
2. Billing thành công, Audit thất bại và vào DLQ.
3. Re-drive event qua exchange gốc trong lab, quan sát cả hai groups có thể nhận lại.
4. Với per-group dedup, Billing skip bản sao, Audit có thể xử lý sau khi sửa lỗi.
5. So sánh với đường re-drive **chỉ tới Audit queue** đã thiết kế.

**PASS:** scope đúng và idempotency ngăn side effects lặp ở những nhóm đã thành công.

### Bài 16 — Ordering version không được thay bằng eventId

1. Tạo trạng thái projection `order-42 version=7`.
2. Publish `evt-v9` rồi `evt-v8`, IDs hoàn toàn khác nhau.
3. Chỉ dùng event dedup, chứng minh nguy cơ apply version 9 trước 8.
4. Bổ sung conditional update `currentVersion=incomingVersion-1`.
5. Lưu version 9 trong durable inbox, ACK sau commit inbox; apply 8 rồi 9.

**PASS:** dedup và ordered-state consistency được kiểm chứng **độc lập**.

### Ma trận nghiệm thu tổng hợp

| Tiêu chí | Bằng chứng |
| --- | --- |
| Message ID stability | Publisher retries/replay giữ cùng logical event ID |
| Event dedup | Một effect cho hai deliveries cùng eventId |
| Business dedup | Hai event IDs cùng operation không tạo effect hai lần |
| Multi-consumer scope | Billing và Audit cùng có thể hoàn tất event |
| Concurrency | Unique constraint/transaction thắng race |
| ACK placement | Commit trước ACK; redelivery sau commit an toàn |
| Identity validation | Missing/mismatching IDs không được bỏ qua |
| Payload conflict | Same key different payload không được báo success giả |
| External API | Timeout được reconcile, dùng stable provider idempotency key |
| Retention | Re-drive ngoài window không nhân side effect |
| Ordering | Version gate độc lập với event dedup |
| Recovery | Lease/fencing và restart/replay có khả năng khôi phục |
| Observability | Đo event duplicate và business duplicate riêng |

## 27. Case study: “đã chống trùng bằng messageId” nhưng vẫn thu tiền hai lần

Một hệ thống Checkout gửi lệnh thanh toán lên RabbitMQ. Đội phát triển chọn `BasicProperties.messageId=UUID.randomUUID()` mỗi khi publisher gọi `basicPublish` và consumer dùng bảng `processed_messages(messageId)` làm bộ lọc. Họ cho rằng như vậy là đủ chống trùng vì mỗi message có UUID riêng.

### 27.1. Timeline sự cố

```text
10:00:00.000  User bấm PayOrder(order-42, paymentRequestId=pay-777)
10:00:00.050  Checkout tạo messageId=msg-A, publish PaymentCaptureRequested.
10:00:00.070  RabbitMQ tiếp nhận message; publisher confirm bị mất do mạng.
10:00:00.500  Checkout timeout, retry bằng UUID mới: messageId=msg-B.
10:00:00.520  RabbitMQ tiếp nhận message thứ hai.
10:00:01.000  Consumer #1 xử lý msg-A: processed_messages chưa có msg-A.
10:00:01.200  Consumer #2 xử lý msg-B: processed_messages chưa có msg-B.
10:00:01.400  Hai consumer gọi gateway với request IDs khác nhau.
10:00:02.000  Gateway thực hiện 2 captures cho cùng paymentRequestId.
10:00:02.100  Mỗi consumer ghi marker riêng rồi ACK.
```

Tất cả các thao tác trong timeline là **mô phỏng**. RabbitMQ không có lỗi khi tiếp nhận hai messages có IDs khác nhau. `processed_messages(messageId)` cũng làm đúng điều được yêu cầu: `msg-A` khác `msg-B`. **Sai nằm ở định nghĩa danh tính của cùng một nghiệp vụ thanh toán** và trình tự effect/marker.

### 27.2. Bảng đánh giá

| Thiết kế ban đầu | Vấn đề |
| --- | --- |
| Cấp `messageId` mới ở mỗi lần `basicPublish` | Retry cùng event tạo message ID mới |
| Chỉ dedup theo `messageId` | Không phát hiện nhiều events cùng payment operation |
| Không có `(merchantId,paymentRequestId)` unique business key | Hai workers cùng quyết định thực hiện payment |
| Gateway requests dùng idempotency keys khác nhau | Gateway có thể coi là hai giao dịch hợp lệ |
| Marker ghi sau external side effect | Crash/timeout giữa effect và marker làm lặp |
| Chỉ đo broker redelivery flag | Duplicate publish không nhất thiết có `redelivered=true` |

### 27.3. Thiết kế sửa

```mermaid
flowchart TB
    A["PayOrder request<br/>paymentRequestId=pay-777"] --> V{"API identity + payload validation"}
    V --> OP["DB operation row<br/>unique(merchant,CAPTURE,pay-777)"]
    OP --> OUT["Transactional outbox<br/>eventId=evt-777"]
    OUT --> MQ["RabbitMQ<br/>messageId=evt-777"]
    MQ --> C["Billing consumer"]
    C --> E["Event dedup<br/>billing + evt-777"]
    E --> B["Business operation state<br/>merchant + pay-777"]
    B --> EXT["Gateway<br/>stable idempotency key"]
    EXT --> RESULT["COMPLETED / UNKNOWN + reconcile"]
```

Các thay đổi:

1. **API layer:** nhận `paymentRequestId`/idempotency key từ yêu cầu, kiểm authorization và các trường tiền tệ; cùng key nhưng amount/currency khác trả conflict.
2. **Producer/outbox:** tạo `eventId=evt-777` một lần trong transaction, mọi publisher attempt giữ `messageId=evt-777`.
3. **Consumer event dedup:** marker `(consumerGroup=payment-capture,eventId=evt-777)` để chịu broker redelivery/replay.
4. **Business operation:** unique key `(merchantId,CAPTURE,paymentRequestId)` để chặn hai event IDs cùng yêu cầu capture.
5. **Gateway:** dùng **cùng external idempotency key** trong mọi lần gọi lại theo hợp đồng provider.
6. **Timeout:** nếu gateway outcome chưa rõ, vào `UNKNOWN` và đối soát, không cấp một request ID mới rồi capture tiếp.
7. **ACK:** chỉ sau transaction hoặc durable handoff an toàn; callback publisher confirm không quyết định business completion.
8. **Monitoring:** đo event duplicates, business duplicates, idempotency conflicts, unknown operations và actual gateway captures.

### 27.4. Điều phải kiểm chứng sau sửa

- Publish hai lần **cùng eventId**: chỉ một payment side effect.
- Publish hai event IDs **khác nhau nhưng cùng `pay-777`**: vẫn chỉ một payment side effect.
- Retry cùng `pay-777` nhưng amount khác: conflict, **không charge**.
- Crash sau gateway success trước DB commit: gọi lại bằng key cũ/reconcile, không charge thêm.
- Consumer ACK mất: redelivery được dedupe; mọi group có marker riêng.
- Re-drive sau thời gian dài: business operation record/gateway contract vẫn bảo vệ effect.

**Bài học:** để chống trùng thanh toán, `messageId` ổn định là hữu ích nhưng **không phải khóa nghiệp vụ cuối cùng**. **Định danh yêu cầu thanh toán** và khả năng lưu/đối soát kết quả mới quyết định có tạo hai lần thu tiền hay không.

## 28. Những lỗi thiết kế thường gặp và cách sửa

| Sai lầm | Hậu quả | Phương án |
| --- | --- | --- |
| Coi `messageId` là broker-generated unique ID | Message có thể thiếu hoặc publisher đặt trùng | Hợp đồng producer cấp ID và validate |
| Tạo UUID mới mỗi publish retry | Cùng event thành hai IDs | ID nằm ở outbox/logical event, tái sử dụng |
| Dùng `deliveryTag` để chống trùng | Tag đổi theo channel/delivery | Stable event ID |
| Dùng `redelivered` để quyết định duplicate | Không thấy hai publish attempts khác nhau | Durable event/business dedup |
| Chỉ dùng `orderId` | Bỏ các transitions hợp lệ | Event ID hoặc operation ID có scope |
| Chỉ dùng `eventId` cho thanh toán | Hai events khác ID vẫn có thể cùng capture | `paymentRequestId`/business constraint |
| Global unique(eventId) cho mọi queues | Consumer group khác bị skip | Scope `(consumerGroup,eventId)` |
| Quên tenant/source namespace | Va chạm hoặc lộ thông tin liên tenant | Composite key + authorization |
| `if (!exists) insert` rời transaction | Hai workers cùng vượt qua check | Unique constraint + atomic transaction |
| Marker commit trước business effect | Crash làm event bị bỏ nhầm | Marker và effect cùng transaction |
| Marker chỉ ghi sau external API | Crash sau API tạo duplicate | Stable external key + operation state/reconcile |
| Redis/Set trong RAM là nguồn duy nhất | Restart/replicas làm mất trạng thái | Durable DB/inbox/idempotency store |
| Thấy row `PROCESSING` liền ACK duplicate | Có thể effect chưa hoàn tất | Lease/fencing/status policy |
| Same key different payload trả success | Trả kết quả sai và che conflict | Canonical fingerprint + conflict handling |
| Dùng hash body làm key mặc định | Gộp nhầm requests hợp lệ; hash đổi do metadata | Logical operation ID |
| ACK trước DB commit | Broker không redeliver dù effect chưa xong | ACK sau commit/handoff |
| Quorum/SAC được coi là exactly-once | Duplicate effects vẫn có thể xuất hiện | Business idempotency |
| DLQ re-drive đổi eventId tùy tiện | Mất dấu logical event | Giữ eventId khi replay cùng event |
| Quên DLQ retry route nhiều groups | Nhóm đã thành công nhận lại event | Per-group dedup + scoped replay |
| Xóa markers sau 7 ngày, replay sau 30 ngày | Old duplicate thành event mới | Retention/replay window, business constraint |
| Tự động retry external payment timeout | Có thể double charge | `UNKNOWN` + provider reconciliation |
| Không kiểm ordering | Event đúng một lần nhưng sai version | Conditional update + durable gap inbox |
| Đặt ID/Payload vào metric labels | High cardinality và rò thông tin | Labels hữu hạn, structured logs bảo vệ |
| Dùng idempotency key như access token | Lộ kết quả liên tenant | Xác thực quyền, tách key khỏi auth |

## 29. Câu hỏi ôn tập

1. `BasicProperties.messageId` được ai cấp? RabbitMQ có tự cấp một global unique ID nếu publisher không truyền không?
2. Vì sao `deliveryTag` không dùng làm dedup key xuyên consumer reconnect/failover?
3. Publisher retry sau confirm timeout phải giữ giá trị `messageId` nào để chống trùng cùng logical event?
4. Nếu mỗi publish retry tạo UUID mới, hệ thống dedup theo messageId sẽ gặp lỗi gì?
5. `eventId` khác `orderId` như thế nào? Vì sao không dùng `orderId` một mình cho mọi events?
6. Sự khác nhau giữa **event/message dedup** và **business-operation idempotency** là gì?
7. Hai events `evt-A` và `evt-B` khác ID cùng yêu cầu invoice `(order-42,FINAL,2026-11)`. Cần bảo vệ bằng ràng buộc nào?
8. Nếu một order được phép có nhiều payment requests, khóa nghiệp vụ có nên chỉ là `orderId` không?
9. Vì sao Billing và Audit không nên dùng một global unique(eventId) nếu chúng thực hiện hai tác vụ riêng?
10. Khi nào nên dùng `(tenantId,consumerGroup,eventId)` thay vì `(consumerGroup,eventId)`?
11. Tại sao `if (!exists) insert` không đủ chống concurrency?
12. Mẫu `INSERT processed_events ... ON CONFLICT DO NOTHING` bảo vệ điều gì?
13. Vì sao marker và invoice update phải nằm trong cùng transaction?
14. Nếu DB commit thành công nhưng RabbitMQ consumer ACK thất lạc, chuyện gì xảy ra và xử lý ra sao?
15. Nếu consumer ACK **trước** DB commit và process crash, RabbitMQ có chắc chắn redeliver không?
16. Cùng paymentRequestId nhưng amount/currency khác phải được coi là benign duplicate hay conflict?
17. Vì sao lấy SHA-256 của raw JSON làm dedup key có thể sai?
18. `correlationId`, `consumerTag`, `x-death.count` có phải business operation keys mặc định không?
19. Vì sao external payment capture không thể rollback bằng `@Transactional` PostgreSQL?
20. Timeout gateway sau capture thành công nên chuyển về trạng thái nào trước khi quyết định retry?
21. External idempotency key phải ổn định trong phạm vi nào và tại sao cần biết thời gian retention của provider?
22. `PROCESSING` marker khác `COMPLETED` marker như thế nào khi một event được nhận lại?
23. Fencing generation ngăn lỗi nào? Nó có tự ngăn external API tạo duplicate không?
24. Một event được replay để rebuild projection-v2, có nên reuse dedup scope của projection-v1 không?
25. Vì sao business unique constraint có thể vẫn bảo vệ được effect sau khi một event marker hết retention?
26. DLQ re-drive sau 30 ngày trong khi processed markers chỉ lưu 7 ngày gây nguy cơ gì?
27. SAC/Quorum queue có tự dedupe theo `messageId` ở broker không?
28. Một message version 9 đến trước version 8; eventId dedup có đảm bảo đúng thứ tự nghiệp vụ không?
29. Những metrics nào phân biệt broker redelivery với hai logical events trùng business request?
30. Trong incident “double invoice”, tại sao cần đối chiếu invoice business keys trước khi kiểm broker delivery tags?

**Gợi ý ngắn:** (1) Publisher cấp, không tự có global ID; (2) tag thuộc channel; (3) cùng event ID từ outbox; (4) duplicate lọt qua; (5) event khác entity; (6) cùng event khác cùng operation; (7) unique invoice business key; (8) không, dùng payment request/operation; (9) hai effects độc lập; (10) khi tenant scopes khác nhau; (11) check–insert race; (12) atomic event claim; (13) rollback cùng nhau; (14) redelivery, skip bằng marker; (15) không; (16) conflict; (17) body giống chưa chắc cùng operation, byte changes; (18) không; (19) gateway ngoài DB; (20) UNKNOWN/reconcile; (21) theo business request và provider contract; (22) chưa xong khác đã commit; (23) chặn stale DB writer, không đủ với gateway; (24) cần scope rebuild riêng; (25) invariant bền hơn marker; (26) replay tạo effect lại; (27) không; (28) không, cần version gate; (29) event dedup và business dedup + operation state; (30) vì side effect có thể trùng dù delivery hợp lệ.

## 30. Checklist triển khai production

| Câu hỏi kiểm tra | Tiêu chí nghiệm thu |
| --- | --- |
| Đã ghi rõ một logical event là gì? | Có ID/scope/version trong schema và tài liệu |
| `messageId` do producer gán có bắt buộc không? | Có contract và kiểm tra missing/invalid IDs |
| Publisher retry có giữ nguyên `messageId` không? | Có, lấy từ outbox event record |
| `messageId` có tương ứng `eventId` không? | Có mapping/quy tắc rõ, consumer validate |
| Có phân biệt `eventId`, `commandId`, `orderId` và `paymentRequestId`? | Có, không gộp sai các nghĩa |
| Khóa chống trùng có phản ánh đúng **operation**? | Có, tránh dùng entity ID một mình |
| Có scope tenant/source/consumerGroup/effectName phù hợp? | Có unique key composite rõ ràng |
| Có business unique constraints ở nơi ghi effect? | Có, tránh hai event IDs cùng tạo một invoice/charge |
| Có kiểm same key/different payload conflict? | Có, không trả success giả |
| Có quy tắc normalization và canonical fingerprint? | Có version và domain semantics |
| Consumer dùng durable marker thay vì RAM-only Set? | Có DB/inbox/idempotency store phù hợp |
| Marker và business update trong cùng DB transaction? | Có, rollback đồng bộ khi lỗi |
| Race hai workers trên cùng key được kiểm thử? | Có atomic insert/unique constraints |
| ACK RabbitMQ sau transaction commit? | Có, duplicate redelivery được ACK an toàn |
| Spring `AUTO`/Java manual ACK được hiểu đúng? | Có, không double ACK/ACK quá sớm |
| Có xử lý mất publisher confirm/ACK? | Có stable IDs + idempotency |
| Có phân biệt `PROCESSING`, `COMPLETED`, `UNKNOWN`? | Có, không xem row exists là done |
| Có lease/generation/fencing khi external effect? | Có recovery không ghi đè state |
| External API có idempotency key ổn định? | Có hoặc reconciliation/compensation policy |
| Có đo provider idempotency retention? | Có, không retry muộn bằng key hết hiệu lực |
| Có xử lý business conflict/unknown có owner? | Có terminal case/quarantine/alert |
| Outbox/inbox và retry store có quota/capacity? | Có, không tích lũy vô hạn |
| Retention marker tương thích DLQ/replay window? | Có, đã test replay message cũ |
| Có tránh replay external side effects khi rebuild? | Có scope projection riêng |
| Có version/order check ngoài event dedup? | Có nếu nghiệp vụ yêu cầu thứ tự |
| DLQ re-drive có giữ ID của cùng logical event? | Có, không tự randomize |
| Re-drive vào exchange gốc có ảnh hưởng queues khác? | Có phân tích và per-group dedup |
| Có metrics event duplicate và business duplicate riêng? | Có, alert conflict và double effect |
| Có runbook và bài test crash trước/sau commit? | Có, kiểm database result |
| Có RBAC/TLS/tenant authorization? | Có, idempotency key không làm auth token |
| Có retention, privacy, audit và backup dữ liệu dedup? | Có owner và lịch bảo trì |
| Có tài liệu “không bảo đảm exactly-once AMQP”? | Có giới hạn và cơ chế business consistency |

### Quy tắc review nhanh một pull request consumer

Khi review một handler mới, hỏi theo thứ tự:

1. **Khóa này định danh event hay business operation?**
2. **Nếu publisher retry với UUID mới, hiệu ứng còn được bảo vệ không?**
3. **Nếu consumer crash ngay sau DB commit nhưng trước ACK, hiệu ứng có lặp không?**
4. **Nếu hai Pod nhận cùng event ở cùng thời điểm, constraint nào ngăn xử lý trùng?**
5. **Nếu cùng key với payload khác, code có phát hiện conflict không?**
6. **Nếu có external API và timeout, code dựa vào gì để quyết định retry?**
7. **Nếu DLQ re-drive sau khi marker hết retention, còn business invariant nào bảo vệ không?**

Nếu không trả lời được, chưa thể kết luận hệ thống có idempotency đáng tin.

## 31. Tổng kết

Trong RabbitMQ, `BasicProperties.messageId` là **thuộc tính do publisher cung cấp**, không phải một khóa chống trùng broker tự thực thi. Nó là lựa chọn tốt cho **event/message dedup** khi ID được cấp **một lần cho logical event**, duy nhất trong scope đã định và **giữ nguyên qua outbox retry, connection failure, redelivery và DLQ re-drive**. Không được dùng `deliveryTag`, `consumerTag`, `redelivered`, `x-death.count` hoặc routing key làm ID chống trùng.

Đối với **tính đúng đắn nghiệp vụ**, phải chọn khóa biểu diễn **chính tác vụ không được thực hiện trùng**: `paymentRequestId`, `commandId`, unique invoice key hoặc `(aggregateId, version)` tùy contract. `orderId` đơn lẻ thường quá rộng vì một đơn hàng có nhiều thao tác hợp lệ; ngược lại hai eventIds khác nhau vẫn có thể cố thực hiện **cùng một payment/invoice operation**.

Thiết kế đáng tin cậy thường có **hai lớp kiểm soát bổ sung cho nhau**: event dedup theo `(tenant, consumerGroup, eventId)` và **business uniqueness theo operation key**. Marker và business update phải dùng **unique constraints/transaction atomic** khi nằm cùng database, với **ACK sau commit**. Khi side effect nằm ngoài DB, thêm **operation state, stable external idempotency key, durable outbox/inbox, lease/fencing và reconciliation cho trạng thái `UNKNOWN`**. Duy trì retention tương thích replay window và phân biệt duplicate hợp lệ với same-key payload conflict.

**Thước đo thành công không phải số message được ACK, mà là số business effects đúng hợp đồng:** mỗi thao tác quan trọng chỉ xảy ra số lần được cho phép, các event khác nhau vẫn được xử lý đúng, và hệ thống có khả năng kiểm chứng khi crash, retry, concurrent consumers hoặc replay lịch sử.

### Tài liệu tham khảo

- [RabbitMQ – Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ranh giới publisher confirms và consumer ACK, redelivery.
- [RabbitMQ – Reliability Guide](https://www.rabbitmq.com/docs/reliability): lost confirms, recovery và duplicate deliveries.
- [RabbitMQ – Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): `BasicProperties`, `basicPublish`, `basicConsume`, delivery tags và confirms.
- [RabbitMQ – Queues](https://www.rabbitmq.com/docs/queues): queue lifecycle, routing, durability.
- [RabbitMQ – Exchanges](https://www.rabbitmq.com/docs/exchanges): exchange/binding và nhiều queue cùng nhận sự kiện.
- [RabbitMQ – Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-letter route, retry/re-drive và `x-death`.
- [RabbitMQ – Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): replicated queues, delivery limit và delivery semantics.
- [RabbitMQ – Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): unacknowledged deliveries và concurrency.
- [Spring AMQP – RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): publishing message, headers/properties và correlated confirms.
- [Spring AMQP – Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): listener containers và acknowledgement modes.
- [Spring AMQP – Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html): handling/requeue/recovery.
- [Spring Framework – Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html): transaction boundaries và `@Transactional`.
- [PostgreSQL – INSERT / ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html): atomic unique conflict handling.
- [PostgreSQL – Constraints](https://www.postgresql.org/docs/current/ddl-constraints.html): unique constraints và primary keys.
