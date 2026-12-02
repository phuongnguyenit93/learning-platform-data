# Direct Reply-To và những đánh đổi của phản hồi không qua queue thông thường

Giả sử ứng dụng đặt hàng cần kiểm tra hạn mức tín dụng trước khi xác nhận đơn. Service `orders-api` gửi một yêu cầu RPC qua RabbitMQ đến `credit-service`, chờ vài giây để nhận đáp án `APPROVED` hay `DECLINED`. Cách truyền thống là tạo một **reply queue**, đưa tên queue vào thuộc tính `reply-to` của request, rồi để responder publish kết quả tới queue đó. Tuy nhiên, khi hàng chục nghìn clients chỉ gửi vài requests, việc tạo/xóa reply queues gây thêm metadata, quản lý queue processes và tải trên broker.

**RabbitMQ Direct Reply-To** cho phép requester nhận phản hồi **mà không cần khai báo một reply queue thực**. Responder vẫn publish qua RabbitMQ, nhưng broker chuyển kết quả trực tiếp giữa các AMQP channels/sessions với một địa chỉ đặc biệt `amq.rabbitmq.reply-to`. Đổi lại, phản hồi **không được buffer hoặc lưu bền vững**, có thể bị bỏ nếu requester đã rời đi và không có consumer acknowledgement để redeliver.

Điểm quyết định kiến trúc: **Direct Reply-To giảm chi phí quản lý phản hồi, không tăng độ tin cậy RPC**. Nếu mất phản hồi dẫn đến mất tiền, giao dịch trùng hoặc kết quả không thể truy lại, cần thay đổi hợp đồng ứng dụng hoặc dùng một **reply queue thật, có lifecycle và durability phù hợp**.

Bài thuộc chương **RPC và mẫu tích hợp** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. Module tập trung xây dựng hệ thống nhắn tin bất đồng bộ với exchange, queue, binding, routing, Java/Spring AMQP, publisher confirms, consumer acknowledgements, retry, dead-letter, quorum queue, điều tiết tải, bảo mật và vận hành cụm. Ở đây trọng tâm là sự khác biệt giữa request đi qua **queue thông thường** với reply đi qua **địa chỉ Direct Reply-To không có queue thực**, cùng các đánh đổi về data safety và quản trị.

> **Phạm vi phiên bản:** các nguyên tắc và caveats AMQP 0-9-1 được đối chiếu với [RabbitMQ 4.4 — Direct Reply-To](https://www.rabbitmq.com/docs/direct-reply-to) và [Spring AMQP 4.2 — Request/Reply Messaging](https://docs.spring.io/spring-amqp/reference/amqp/request-reply.html) tại thời điểm biên soạn (28/11/2026). RabbitMQ cũng hỗ trợ Direct Reply-To cho **AMQP 1.0**, nhưng liên kết/session và settlement là mô hình riêng; các ví dụ Java/Spring trong bài dùng **RabbitMQ AMQP 0-9-1**. Kiểm tra chính xác phiên bản server và thư viện trước khi copy.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Trình bày request/reply thông thường: request queue, reply queue, `replyTo` và `correlationId`.
2. Giải thích vì sao Direct Reply-To dùng `amq.rabbitmq.reply-to` như **pseudo-queue**, không có metadata/queue process/buffer truyền thống.
3. Mô tả chính xác RabbitMQ AMQP 0-9-1: requester `basic.consume` **noAck=true**, gắn `replyTo`, broker rewrite thành `amq.rabbitmq.reply-to.<opaque-suffix>`, responder publish tới **default exchange** và routing key đã rewrite.
4. Nêu ràng buộc requester phải **consume và publish request trên cùng connection/channel** khi dùng Java AMQP 0-9-1 trực tiếp.
5. Phân biệt **at-most-once reply** với độ bền của **request queue**, publisher confirm và consumer acknowledgement.
6. Giải thích vì sao responder publish `mandatory=true` **không bảo đảm reply đến requester** theo RabbitMQ 4.4.
7. Chọn Direct Reply-To, temporary exclusive queue, per-requester classic reply queue hoặc durable reply queue theo tải và RPO/SLO.
8. Dùng `RabbitTemplate.convertSendAndReceive`, `replyTimeout` và cơ chế `DirectReplyToMessageListenerContainer` mà không tạo reply listener thừa.
9. Xử lý timeout, late replies, correlation, retry bằng **business operation ID ổn định** và idempotent responder.
10. Viết requester/responder mẫu với Java client, Spring AMQP, kiểm chứng lỗi mạng, backlog, observability và bảo mật `replyTo`.

## 2. Nhìn lại RPC trên message broker

Một RPC “qua broker” có ít nhất hai đường logic:

```mermaid
sequenceDiagram
    participant A as Requester / orders-api
    participant Q as RabbitMQ request queue
    participant S as Responder / credit-service
    participant R as Reply path
    A->>Q: Publish request (replyTo, correlationId)
    Q-->>S: Deliver request
    S->>S: Process + business transaction
    S->>R: Publish reply (same correlationId)
    R-->>A: Deliver reply
    A->>A: Correlate and finish RPC
```

**Một lần gọi RPC không biến RabbitMQ thành HTTP synchronous transport.** Request và reply đi qua broker, mỗi bên có thể mất kết nối, timeout hoặc crash ở thời điểm khác nhau. Nếu requester timeout, responder **có thể vẫn đang xử lý hoặc đã commit**. Nếu retry thiếu idempotency, nghiệp vụ có thể xảy ra hai lần.

### Bốn ID/địa chỉ không được trộn

| Field | Ai tạo | Dùng để làm gì | Phạm vi |
| --- | --- | --- | --- |
| `replyTo` / `reply-to` | Requester/client library | Địa chỉ responder phải gửi reply tới | Transport routing, không là business ID |
| `correlationId` | Requester hoặc `RabbitTemplate` | Ghép reply với **một request attempt đang chờ** | Request/reply transport correlation |
| `messageId` | Producer hoặc application | Định danh message instance; có thể dùng trace | Không mặc nhiên là business idempotency key |
| `operationId` / `idempotencyKey` | Application trước retries | Định danh **một nghiệp vụ xuyên nhiều attempts** | Business dedup/reconciliation |

Trong nhiều ví dụ đơn giản, `correlationId` và `operationId` có thể trùng, nhưng **không được coi đó là quy luật**. Khi retry request sau timeout, thường cần **correlation ID mới cho attempt mới**, trong khi **operation ID giữ nguyên** để responder biết đó là cùng một lệnh nghiệp vụ.

## 3. Phản hồi qua queue thông thường

Một requester truyền thống có thể:

1. Tạo **exclusive auto-delete queue** để nhận replies trong thời gian process còn sống; hoặc
2. Sử dụng **một reply queue cố định trên mỗi requester instance** để tái sử dụng giữa nhiều RPCs; hoặc
3. Dùng **reply queue durable/long-lived** cùng tracking/correlation nếu yêu cầu reply sống qua disconnect.

```mermaid
flowchart LR
    C["RPC client"] -->|"request"| Q[("rpc.requests / durable queue")]
    Q --> S["RPC service"]
    S -->|"reply"| R[("rpc.reply.client-42 / real queue")]
    R --> C
    META["Queue metadata + queue process + buffering"] -.-> R
```

**Lợi ích của reply queue thật:** broker có thể buffer khi consumer chậm/tạm disconnect (phụ thuộc durability, TTL/overflow, quyền và replication). Consumer có thể manual ACK và có backlog/queue metrics. **Chi phí:** tạo/quản lý queue, queue metadata, processes và tài nguyên cluster; một queue mới cho từng request làm chi phí này đặc biệt lớn.

### Vì sao không nên tạo một queue cho từng request?

Giả sử 20.000 clients đồng thời, mỗi client gửi RPC nhỏ và tạo một queue riêng cho **mỗi request**. RabbitMQ phải xử lý nhiều khai báo/xóa queue, metadata store updates, tracking và queue processes trong khi phần lớn reply queues chỉ sống vài mili giây/giây. Với cluster, thao tác metadata có thể tốn hơn nhiều so với dispatch một phản hồi nhỏ.

Giải pháp trung gian **một queue trên mỗi requester instance** thường đã giảm đáng kể overhead. Direct Reply-To tiếp tục loại bỏ queue metadata/process của reply path, nhưng **chấp nhận mất khả năng buffer**.

## 4. Direct Reply-To: không có reply queue thực

RabbitMQ cung cấp địa chỉ đặc biệt:

```text
amq.rabbitmq.reply-to
```

Requester **consume từ tên này** và gắn `replyTo=amq.rabbitmq.reply-to` khi publish request. Broker sau đó tạo một routing token dạng:

```text
amq.rabbitmq.reply-to.<opaque-suffix>
```

Responder nhìn thấy token đã rewrite trong request và publish reply tới **default exchange `""`**, routing key đúng bằng token. Broker chuyển message trực tiếp tới channel của requester; **không có một queue thật để declare, lưu durable reply hay consume bằng process khác**.

```mermaid
sequenceDiagram
    participant C as Requester AMQP channel
    participant B as RabbitMQ broker
    participant Q as rpc.requests (real queue)
    participant S as Responder
    C->>B: basic.consume("amq.rabbitmq.reply-to", autoAck=true)
    B-->>C: consume-ok
    C->>B: basic.publish(request, replyTo="amq.rabbitmq.reply-to")
    B->>Q: Route request to real queue
    B-->>S: Deliver request with rewritten replyTo=suffix
    S->>B: basic.publish("", rewrittenReplyTo, reply)
    B-->>C: Direct reply on requester channel
    Note over B,C: No real reply queue, no buffering or reply ACK
```

“Direct” **vẫn đi qua RabbitMQ broker**, không phải responder mở TCP connection trực tiếp tới requester. Đây là một **RabbitMQ-specific extension**, khác với một queue thực mang tên `amq.rabbitmq.reply-to` và khác với `Reply-To` header HTTP.

### Broker implementation: `rabbit_volatile_queue`

Tài liệu RabbitMQ 4.4 cho biết Direct Reply-To sử dụng một kiểu nội bộ `rabbit_volatile_queue` với semantics:

- **Non-durable**: reply không survive broker/requester disconnect như một message durable đã lưu.
- **Zero-buffer**: không có queue backlog cho reply; không thể “đợi consumer quay lại”.
- **At-most-once**: broker có thể chuyển một lần hoặc bỏ, không đảm bảo redelivery.
- **Không ghi queue metadata** vào Khepri và không cần queue process riêng.
- **Không xuất hiện** trong RabbitMQ Management queues view hoặc `rabbitmqctl list_queues`.
- Một số sự kiện được quan sát qua **global Prometheus metrics** gắn `queue_type="rabbit_volatile_queue"`, không phải normal per-reply-queue metrics.

Điểm này là đánh đổi **cốt lõi**, không phải chi tiết triển khai không quan trọng. Bạn giảm chi phí điều phối phản hồi bằng cách **bỏ cơ chế hàng đợi đang giúp buffer/recover**.

## 5. AMQP 0-9-1: quy trình wire-level phải đúng

Theo [RabbitMQ Direct Reply-To — Usage in AMQP 0.9.1](https://www.rabbitmq.com/docs/direct-reply-to#usage-in-amqp-091), requester phải:

1. Tạo một AMQP **connection và channel**.
2. Đăng ký `basic.consume("amq.rabbitmq.reply-to", autoAck=true)` trên channel đó.
3. Gửi request từ **chính connection/channel đó**, gắn `replyTo="amq.rabbitmq.reply-to"`.
4. Responder nhận request từ **request queue thật**, lấy `replyTo` đã rewrite và `correlationId`.
5. Responder publish reply qua `default exchange ("")` đến routing key `replyTo` nhận được.
6. Requester nhận delivery bằng consumer callback rồi so `correlationId` với request đang chờ.

**Hai ràng buộc dễ sai:** requester phải dùng **cùng connection và channel** cho `basic.consume` và `basic.publish(request)`; đồng thời mỗi channel chỉ có **tối đa một Direct Reply-To consumer**. RabbitMQ Java client channels không an toàn khi publish đồng thời tùy tiện từ nhiều threads, vì vậy dùng một channel/lane cho ví dụ đơn request hoặc để `RabbitTemplate` quản lý vòng đời.

### `autoAck=true` ở reply consumer là bắt buộc

Request vẫn có thể tiêu thụ bằng **manual ACK**, nhưng reply Direct Reply-To thì **requester phải consume no-ack**. Không có queue để broker giữ một reply “unacked” rồi redeliver khi client chết hoặc reject. Kết quả:

```text
Request queue consumer: basicConsume("rpc.requests", false, ...)
  -> manual ACK after business responsibility.

Direct Reply-To consumer: basicConsume("amq.rabbitmq.reply-to", true, ...)
  -> no ACK/NACK/requeue; at-most-once reply.
```

Đừng copy `basicAck(replyDeliveryTag)` vào callback Direct Reply-To. Nó không bổ sung durability và có thể dẫn đến lỗi channel vì broker không chờ ACK theo cách này.

### Không khai báo, purge, delete “queue” Direct Reply-To

`amq.rabbitmq.reply-to` là pseudo-queue. Không tạo nó bằng `QueueBuilder.durable("amq.rabbitmq.reply-to")`, không purge, không bind DLX hoặc kỳ vọng nó hiện trong queue list. Đặc biệt **không đọc `queue.depth` để quyết định reply có đang chờ hay không**: không có backlog kiểu queue thật.

## 6. Hợp đồng at-most-once của reply

Ở Direct Reply-To, phản hồi có thể bị loại nếu requester:

- Đã đóng connection/channel trước khi responder publish.
- Bị network partition, mất đường TCP hoặc broker/requester process restart.
- Không thể nhận/đọc đủ nhanh so với số replies đang đến.
- Đã timeout/cancel ở application, khiến correlation state không còn.
- Bị ảnh hưởng bởi resource limits, connection churn hoặc tải nhiều requests đồng thời.

`at-most-once` **không có nghĩa “mỗi lời gọi chắc chắn có một reply”**. Nó có nghĩa reply có thể được giao **0 hoặc 1 lần qua cơ chế này**, broker không cam kết redeliver reply đã bỏ. Request có thể được xử lý nhiều lần do retry/redelivery của **request queue**, nên tổng số replies được responder cố gắng gửi có thể lớn hơn một. Đừng suy hai semantics này là mâu thuẫn.

### Năm thời điểm sự cố

```mermaid
sequenceDiagram
    participant C as RPC Client
    participant Q as Durable request queue
    participant S as RPC Server
    participant B as Direct reply path
    C->>Q: Request E17
    Q-->>S: Deliver E17
    S->>S: Commit business effect E17
    Note over C: Client timeout, close connection
    S->>B: Reply success to old replyTo
    Note over B: No requester/no buffer -> reply dropped
    C->>Q: Retry E17 with new correlationId
    Q-->>S: Deliver E17 again
    S->>S: Deduplicate business operation E17
    S->>B: New reply
    B-->>C: Reply for new active request
```

**Điểm sống còn:** response timeout **không có nghĩa operation thất bại**. Nếu E17 là giao dịch trừ tiền hoặc tạo đơn, retry mù có thể thực hiện business effect lần hai. Cần application-level idempotency key và khả năng query trạng thái theo operation ID.

### So sánh request safety và reply safety

| Thành phần | Có thể thiết kế để durable? | Khi connection requester mất |
| --- | --- | --- |
| Request queue classic/quorum durable | Có, theo queue type/persistence/confirms/policy | Request có thể còn/được xử lý |
| Responder DB commit | Có, nếu transaction bền vững | Business effect **có thể đã thành công** |
| Direct Reply-To response | **Không**, no buffer/at-most-once | Reply có thể bị drop |
| Client pending correlation map | Thường chỉ RAM | Mất khi process restart |
| Application operation ledger | Có nếu thiết kế DB/idempotency | Có thể tra trạng thái/retry an toàn |

Tính durable của request queue và DB **không truyền tự động** sang reply path. Một pipeline “request durable, responder đã commit” vẫn có thể để caller nhận **UNKNOWN** vì response mất.

## 7. Reply `mandatory` không chứng minh người nhận còn sống

Trên RabbitMQ 4.4, khi responder publish một reply tới routing key `amq.rabbitmq.reply-to.<suffix>` qua default exchange, broker xem địa chỉ đó là **routable cho mục đích `mandatory`**; nó **không kiểm tra requester còn kết nối hay không tại thời điểm route**. Do đó:

```text
Responder:
    basic.publish(exchange="", routingKey=replyTo, mandatory=true)

Broker:
    Không phát basic.return chỉ vì requester đã biến mất.
    Reply vẫn có thể bị drop ở direct path.
```

**Đừng dùng “không có `basic.return`” hoặc “publisher confirm ACK” làm chứng cứ requester đã nhận reply.** [Tài liệu RabbitMQ Direct Reply-To 4.4](https://www.rabbitmq.com/docs/direct-reply-to#amqp-091-caveats-and-limitations) nói rõ điểm này. Các release cũ từng có mô tả khác về cách `mandatory` được xử lý cho địa chỉ đặc biệt; nếu đang chạy release cũ, **kiểm chứng behavior theo đúng version** chứ không suy từ bài hiện tại.

### Publisher confirms của responder có tác dụng gì?

Publisher confirm phản ánh broker xử lý publish theo semantics của message route; nó **không thay thế client ACK** (Direct Reply-To không có ACK) và không nói client đã đọc/decode/cập nhật business state. Với zero-buffer reply:

\[
\text{publish confirm ACK}\ \not\Rightarrow\
\text{reply đã đến requester}
\]

Ngay cả khi responder gửi reply, rồi ACK original request queue message, requester vẫn có thể timeout. Vì vậy **business operation status phải lưu ở nơi độc lập với Direct Reply-To reply** nếu cần recovery.

### `mandatory=true` vẫn hữu ích ở đâu?

Nó rất hữu ích khi **publish request vào exchange/queue thật** để phát hiện unroutable request. Nhưng không dùng một `mandatory=true` ở reply path như kiểm tra delivery tới requester. Phân biệt hai chặng:

| Chặng | `mandatory` có thể phát hiện | Không phát hiện |
| --- | --- | --- |
| Request → queue thật | Exchange không route tới queue nào | Server đã xử lý nghiệp vụ hay chưa |
| Reply → Direct Reply-To pseudo target | Không bảo đảm requester còn ở đó trên RabbitMQ 4.4 | Reply đã được consumer nhận/áp dụng |

## 8. Khi nào nên dùng Direct Reply-To?

Theo RabbitMQ, Direct Reply-To đặc biệt phù hợp khi:

- Nhiều clients (có thể hàng chục nghìn) thực hiện **các RPC nhỏ, không quá dày đặc trên từng client**.
- Clients thường kết nối/ngắt nhanh, tạo reply queues mỗi request gây overhead metadata.
- Reply nhỏ, cần độ trễ thấp, **có thể mất và requester biết timeout/retry an toàn**.
- Business operation **idempotent** hoặc có thể tra trạng thái sau timeout.
- Chỉ cần một reply ngắn để cải thiện UX, không phải một bản ghi kết quả bắt buộc phải lưu.

Ví dụ:

**Tra cứu trạng thái tồn kho:** requester hỏi “SKU A còn hàng không?”. Một reply mất có thể retry hoặc trả “tạm thời không xác định”. Server không thay đổi stock nên retry thường dễ an toàn.

**Gợi ý danh mục:** một reply tính toán nhanh, có TTL ngắn, có thể bỏ khi client đã rời đi.

**Kiểm tra quyền đọc trong tác vụ tạm thời:** miễn là policy có deadline và không coi timeout như “ALLOW”.

**Không phù hợp** cho “đã chuyển tiền”, “đã tính phí” hoặc “cấp license vĩnh viễn” nếu chỉ reply đó chứa bằng chứng duy nhất để đối soát.

## 9. Khi nào nên tránh?

Tài liệu RabbitMQ nêu các tình huống tránh Direct Reply-To:

1. **Cần at-least-once delivery của reply**, dù requester tạm ngắt.
2. Reply **phải buffer hoặc persist** trên broker.
3. Một requester đơn lẻ cần **reply throughput rất cao** (ví dụ hàng trăm+ messages/s) và có lúc xử lý chậm.
4. RPC lâu, requester có thể restart trước khi computation kết thúc.
5. Reply chứa một kết quả không có đường query/replay độc lập.
6. Cần theo dõi reply backlog, TTL, DLQ hay điều tiết theo consumer ACK.

Với clients long-lived và nhiều RPCs, **một classic reply queue tái sử dụng** có thể mang lại hiệu quả tương đương mà vẫn có buffer/observability tốt hơn. Direct Reply-To **không luôn nhanh hơn trong mọi benchmark**; cần đo theo workload, size, connection churn và server version.

## 10. Bảng chọn giải pháp reply path

| Tiêu chí | Queue tạm mỗi request | Queue riêng mỗi requester instance | Reply queue durable/long-lived | Direct Reply-To |
| --- | --- | --- | --- | --- |
| Cần queue thật | Có | Có | Có | **Không** |
| Metadata create/delete | Rất nhiều nếu RPC dày | Khi instance start/stop | Ít | **Không có** |
| Broker reply buffer | Có khi consumer chậm và queue còn sống | Có trong lifetime queue | Có, theo cấu hình | **Không** |
| Sống qua requester disconnect | Thường không, exclusive queue bị xóa | Tùy exclusive/non-exclusive | Có thể, nếu durability/consumer identity đúng | **Không** |
| Consumer manual ACK replies | Có | Có | Có | **Không** |
| Reply DLQ/TTL/metrics per queue | Có thể | Có thể | Có thể | **Không** |
| Reply throughput một requester | Phụ thuộc queue/consumer | Có buffer & tuning | Có buffer & tuning | Tránh high throughput làm consumer không theo kịp |
| Multi-instance routing risk | Mỗi requester own reply queue | Phải tách queue mỗi instance | Phải thiết kế routing/ownership | Broker token gắn requester channel |
| Best fit | Demo đơn giản/legacy | Long-lived requesters | Kết quả quan trọng và có recovery | Nhiều short RPC, chấp nhận timeout/retry |

**Reply queue durable** không tự bảo đảm end-to-end at-least-once nếu publisher không confirm, consumer autoAck, TTL/overflow làm drop hoặc caller không giữ correlation state sau restart. Khi yêu cầu data safety, cần thiết kế đầy đủ **request persistence, reply persistence, correlation registry, retry, TTL/DLX, idempotency và reconciliation**.

### Quy tắc ra quyết định nhanh

```mermaid
flowchart TD
    A["Reply bị mất có chấp nhận được không?"] -->|Không| Q["Dùng reply queue thật + persistence/ACK/recovery"]
    A -->|Có| B{"Reply throughput lớn tới cùng requester?"}
    B -->|Có| Q2["Ưu tiên queue có buffer, benchmark"]
    B -->|Không| C{"Rất nhiều requester/churn cao?"}
    C -->|Có| D["Cân nhắc Direct Reply-To + timeout + idempotency"]
    C -->|Không| E["So sánh Direct Reply-To và reusable reply queue"]
```

Không dùng một tiêu chí “nhanh hơn” để thay thế yêu cầu nghiệp vụ như audit, durability, deadline và khả năng phục hồi khi client đã rời đi.

## 11. Spring AMQP mặc định có thể dùng Direct Reply-To

Spring AMQP hỗ trợ RabbitMQ Direct Reply-To từ lâu. Theo [Spring AMQP — Request/Reply Messaging](https://docs.spring.io/spring-amqp/reference/amqp/request-reply.html):

- Nếu `RabbitTemplate` gọi `sendAndReceive`/`convertSendAndReceive` mà **không cấu hình một reply queue riêng**, nó kiểm tra khả năng Direct Reply-To trên broker; nếu hỗ trợ, thư viện thường **dùng Direct Reply-To theo mặc định**.
- Khi không được hỗ trợ, template có thể fallback sang một **temporary reply queue**.
- Không cần khai báo `Queue("amq.rabbitmq.reply-to")` hoặc gắn một `@RabbitListener` trên pseudo-queue.
- Từ Spring AMQP 2.0, `DirectReplyToMessageListenerContainer` quản lý/reuse các direct-reply consumers thay vì tạo/cancel một consumer riêng cho từng RPC.
- `RabbitTemplate` **tự quản lý correlation** giữa các lời gọi đồng thời.
- Dùng một **fixed reply queue** là một thiết kế khác: phải cấu hình reply listener container hoặc callback thích hợp; `RabbitTemplate` đơn thuần không tự nhận reply từ queue có tên tùy ý.

> **Quan trọng về lifecycle:** `DirectReplyToMessageListenerContainer` là cơ chế nội bộ dành cho RPC replies của `RabbitTemplate`. Đừng nhầm nó với một `@RabbitListener` nghiệp vụ thường xuyên consume request queue; cũng không nên tạo một consumer trên `amq.rabbitmq.reply-to` bằng Spring Boot `simple.auto-startup` rồi trông đợi RabbitTemplate tự đồng bộ.

### Quy tắc lựa chọn thực tế

| RabbitTemplate config | Reply path thường dùng |
| --- | --- |
| Không đặt `replyQueue` / `replyAddress`, server hỗ trợ | Direct Reply-To |
| Không đặt `replyQueue`, server không hỗ trợ | Temporary reply queue fallback |
| `setUseTemporaryReplyQueues(true)` | Temporary exclusive/auto-delete queue cho mỗi request |
| `setReplyAddress("named.reply.queue")` + reply listener wiring | Named/fixed reply queue |
| `setUseDirectReplyToContainer(false)` | Vẫn Direct Reply-To nhưng consumer per request kiểu cũ, **không đổi sang reply queue durable** |

`setUseTemporaryReplyQueues(true)` bị bỏ qua nếu `replyAddress` đã được đặt. Quyết định dùng Direct Reply-To của `RabbitTemplate` được đánh giá **lần đầu khi gửi request**; tránh thay config reply mode sau khi service đã xử lý RPCs và kỳ vọng chuyển đổi runtime không gián đoạn.

## 12. Spring Boot: request queue thật, reply path giả

Một cấu hình lab cơ bản:

```yaml
# application-local.yml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: rpc_local
    password: local-only
    virtual-host: /rpc-lab
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
      reply-timeout: 3s
      retry:
        enabled: false
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 10
        concurrency: 2

app:
  rpc:
    request-queue: rpc.credit.requests
```

Trong Spring Boot AMQP 0-9-1, `spring.rabbitmq.template.reply-timeout` điều khiển **thời gian caller chờ reply từ `sendAndReceive`**. Nó không phải publisher-confirm timeout, HTTP client socket timeout hay thời gian tối đa của transaction ở responder. Các giá trị trong YAML là **ví dụ lab**, không phải default nên copy vào production.

Với môi trường staging/prod, sử dụng `spring.rabbitmq.addresses`/TLS/Secret/vhost riêng; không commit credentials production. `rpc.credit.requests` phải được khai báo và tồn tại đúng vhost, có đúng queue type/durable/replication policy. **Không cần provisioning một reply queue mới cho Direct Reply-To.**

### Khai báo request queue chỉ trong lab

```java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration(proxyBeanMethods = false)
@Profile({"local", "test"})
public class LabRpcTopology {

    @Bean
    Queue labRpcRequestQueue() {
        // Queue request thật. Không tạo reply pseudo-queue.
        return QueueBuilder.durable("rpc.credit.requests").build();
    }
}
```

Mẫu chỉ thích hợp khi ứng dụng có `RabbitAdmin` đủ quyền tại lab/test. Trên production, thường provision topology bằng IaC/RabbitMQ Operator với service account configure riêng, rồi cấp runtime user quyền publish/consume. Queue durable không thay thế publisher confirms/idempotency.

## 13. Cấu hình RabbitTemplate minh bạch

Spring Boot có thể tự tạo `RabbitTemplate`. Nếu muốn điều khiển đúng reply mode và timeout một cách tường minh, có thể tự tạo template từ Spring AMQP `ConnectionFactory`:

```java
package example.rpc;

import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class RpcClientConfiguration {

    @Bean("creditRpcTemplate")
    RabbitTemplate creditRpcTemplate(ConnectionFactory factory) {
        RabbitTemplate template = new RabbitTemplate(factory);
        template.setReplyTimeout(3_000L);
        template.setUseTemporaryReplyQueues(false);
        template.setUseDirectReplyToContainer(true);
        // Không setReplyQueue hoặc setReplyAddress:
        // broker hỗ trợ -> Direct Reply-To.
        // Không tự basicConsume pseudo queue bằng @RabbitListener.
        return template;
    }
}
```

**Cảnh báo cấu hình:** khi tự cung cấp `@Bean RabbitTemplate`, cần xác minh những `spring.rabbitmq.template.*` mà Boot auto-config thường áp dụng có còn được áp dụng hay không; mã trên **đặt timeout/mode trực tiếp** nhưng chưa cấu hình message converter, observation, `mandatory`/reply error handler. Với service thật hãy dựa vào đúng `RabbitTemplateConfigurer`/customizer của Spring Boot release hoặc cấu hình các thuộc tính bắt buộc trực tiếp, rồi xác nhận bằng integration test. Không giả định mọi Boot template setting tự áp vào bean custom.

### Không bắt buộc tự cấu hình `DirectReplyToMessageListenerContainer`

Trong cấu hình mặc định, RabbitTemplate tạo/quản lý reply container khi cần. Khi RPC đang chờ, container giữ channel gắn với lời gọi; điều này ảnh hưởng **channel pool capacity**. Nếu ứng dụng dùng `PooledChannelConnectionFactory` hoặc channel cache checkout có giới hạn, **RPC concurrency × timeout** có thể gây channel starvation dù broker request queue không đông.

Không gọi `setUseDirectReplyToContainer(false)` để “tăng độ bền”. Nó chỉ đổi cách quản lý direct reply consumers (kiểu mỗi request một consumer), thường làm tăng churn và chi phí; vẫn là zero-buffer at-most-once reply.

## 14. Spring requester: request–reply đồng bộ với timeout rõ ràng

`RabbitTemplate.convertSendAndReceive` publish request, chuẩn bị reply-to/correlation và chờ kết quả. Ví dụ dùng SimpleMessageConverter với String payload:

```java
package example.rpc;

import org.springframework.amqp.AmqpException;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

import java.util.UUID;

@Service
public final class CreditRpcClient {
    private final RabbitTemplate template;

    public CreditRpcClient(
            @Qualifier("creditRpcTemplate") RabbitTemplate template) {
        this.template = template;
    }

    public enum Outcome {
        ANSWERED, UNKNOWN
    }

    public record Result(Outcome outcome, String reply) {}

    public Result check(String accountId, UUID operationId) {
        // Input validation, authz, body schema and size caps belong
        // outside this minimal transport example.
        String body = "CHECK|" + accountId;

        try {
            Object response = template.convertSendAndReceive(
                    "", "rpc.credit.requests", body,
                    message -> {
                        message.getMessageProperties().setMessageId(
                                UUID.randomUUID().toString());
                        message.getMessageProperties().setHeader(
                                "x-operation-id", operationId.toString());
                        return message;
                    });

            if (response == null) {
                // Timeout != operation failed.
                return new Result(Outcome.UNKNOWN, null);
            }
            if (!(response instanceof String answer)) {
                throw new IllegalStateException(
                        "Unexpected reply type from RPC server");
            }
            return new Result(Outcome.ANSWERED, answer);
        } catch (AmqpException connectivityOrRouteError) {
            // Classify returned/unroutable and other failures in prod.
            // An attempt may have reached broker before disconnect.
            return new Result(Outcome.UNKNOWN, null);
        }
    }
}
```

Ví dụ đặt `messageId` mới mỗi attempt, nhưng **`operationId` giữ nguyên qua retries**. Spring template có thể tự tạo transport `correlationId` để khớp reply; mã ứng dụng **không nên tự đặt/copy một correlation ID đã hoàn tất cho lần gọi mới** nếu không dùng đúng API `userCorrelationId`.

### Vì sao kết quả `UNKNOWN` là cố ý?

`RabbitTemplate` trả `null` khi quá `replyTimeout` (mặc định tài liệu Spring AMQP thường là 5 giây nếu không đổi). Tại thời điểm đó:

- Request có thể chưa được route.
- Request có thể đang chờ trong queue.
- Responder có thể đang tính toán.
- Responder có thể **đã commit business effect** và reply mất.
- Reply có thể đến muộn sau khi `RabbitTemplate` đã xóa correlation state.

**Timeout không phải một response nghiệp vụ `DECLINED`.** Bên gọi phải trả trạng thái riêng như `UNKNOWN/PENDING`, hoặc tra query status theo `operationId` trước khi retry tác vụ có tác dụng phụ.

### Nếu requester nhận request không route được

Theo Spring AMQP Request/Reply docs, khi dùng `mandatory=true`, connection factory bật publisher returns và không tự cài callback gây xung đột, `RabbitTemplate` có thể ném `AmqpMessageReturnedException` cho request không vào queue nào. Đó là tín hiệu **routing/configuration failure**, khác với timeout phản hồi. Nên phân loại thành `UNROUTABLE_REQUEST` thay vì gộp mọi `AmqpException` với UNKNOWN trong production.

Ví dụ hiện tại bắt generic `AmqpException` để minh họa contract bảo thủ, **không phải implementation phân loại lỗi đầy đủ**; cần log reason codes và alert topology thay vì retry nóng.

## 15. Spring responder: trả value là Spring gửi reply

Spring AMQP `@RabbitListener` có hỗ trợ request/reply: method trả về một giá trị khác `void`, adapter sẽ gửi nó tới **replyTo của request** (nếu có), đồng thời xử lý correlation theo Spring. Không cần một `@SendTo` cố định trong use case Direct Reply-To vì requester đã mang replyTo.

```java
package example.rpc;

import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

import java.nio.charset.StandardCharsets;
import java.util.UUID;

@Component
public final class CreditRpcResponder {
    private final CreditDecisionStore decisions;

    public CreditRpcResponder(CreditDecisionStore decisions) {
        this.decisions = decisions;
    }

    @RabbitListener(queues = "rpc.credit.requests")
    public String handle(Message request) {
        Object rawOperationId =
                request.getMessageProperties()
                       .getHeaders().get("x-operation-id");
        if (!(rawOperationId instanceof String value)) {
            // Production: classify invalid request and use a
            // bounded rejection/quarantine policy.
            throw new IllegalArgumentException(
                    "Missing operation ID");
        }
        UUID operationId = UUID.fromString(value);
        String body = new String(
                request.getBody(), StandardCharsets.UTF_8);

        // evaluateOnce must be idempotent across redelivery/retry;
        // it returns an already-stored decision on duplicates.
        return decisions.evaluateOnce(operationId, body);
    }

    public interface CreditDecisionStore {
        String evaluateOnce(UUID operationId, String requestBody);
    }
}
```

**Điểm quan trọng về code:** `CreditDecisionStore` không phải Spring AMQP built-in; application phải triển khai business validation, DB transaction, idempotent ledger và trả lại quyết định cũ cho cùng operation ID. `String` response là ví dụ, production nên dùng schema có version và status/error model ổn định.

Khi listener trả về String, Spring adapter gửi reply theo địa chỉ `replyTo`. Không cài thêm một `@RabbitListener` nhận reply ở `amq.rabbitmq.reply-to`. Nếu request không có replyTo, cần một default `@SendTo` hoặc một thiết kế one-way; **không tự gửi response tới queue không xác định**.

### Manual ACK hay Spring AUTO?

Ví dụ dùng Spring `AcknowledgeMode.AUTO` cho responder synchronous: container ACK **sau khi handler hoàn tất thành công** theo chính sách framework. Điều đó không biến DB + reply publish + request ACK thành một distributed transaction. Nếu response thất lạc sau DB commit, request có thể đã ACK và caller timeout; nếu handler ném exception, request có thể redeliver. **Idempotency của operation vẫn bắt buộc.**

Với async listener trả `CompletableFuture`/`Mono`, Spring AMQP có quy tắc ACK riêng; phải dùng container mode/async completion phù hợp, **không fire-and-forget** một background task rồi trả void khiến request được ACK trước khi business hoàn tất.

## 16. Transport correlation so với business idempotency

`RabbitTemplate` thường tự tạo correlation identifier cho mỗi synchronous RPC call và dọn pending state khi reply đến hoặc timeout. Khi dùng fixed reply queue, responder phải copy `correlationId` của request sang reply. Với Direct Reply-To, Spring quản lý chi tiết này.

```text
User action: "approve account A"
operationId = O-500                 (giữ nguyên mọi attempts)

Attempt #1:
  correlationId = C-1              (chỉ cho pending request #1)
  replyTo = amq.rabbitmq.reply-to
  timeout after 3s -> UNKNOWN

Attempt #2:
  correlationId = C-2              (pending request #2)
  replyTo = new current direct target
  same operationId = O-500

Responder:
  if O-500 not processed -> COMMIT once, store result
  if O-500 already processed -> return stored result, no repeat effect
```

**Correlation ID giải quyết ghép kết quả đúng cuộc gọi; operation ID giải quyết lặp nghiệp vụ.** Không suy một cơ chế thay thế cơ chế kia. Người trả lời không nên tự tạo correlationId mới tùy ý: phải **giữ correlation của request** cho reply tương ứng hoặc để Spring adapter thực hiện.

### `useChannelForCorrelation` của RabbitTemplate

Spring AMQP từ 2.3.7 có tùy chọn `useChannelForCorrelation`. Khi bật, framework có thể dùng channel đã phát request để correlate reply, không cần responder copy correlation ID trong một số tình huống. Đây là **tối ưu transport của Spring**, không thay đổi yêu cầu business operation ID và không khiến Direct Reply-To reply durable.

Không bật tùy chọn này chỉ vì muốn bỏ hoàn toàn correlation/trace ở tầng ứng dụng; nếu có nhiều clients ngôn ngữ khác, cần giữ protocol contract rõ ràng.

## 17. Thời điểm gửi reply, ACK request và cửa sổ trùng lặp

Một responder không thể đồng thời bảo đảm **DB commit**, **publish reply** và **ACK request** là một transaction nguyên tử chỉ bằng thứ tự ba lệnh. Ví dụ:

| Thứ tự | Failure window | Hệ quả |
| --- | --- | --- |
| ACK request → DB commit → reply | Crash sau ACK trước DB | Có thể **mất business work** |
| DB commit → ACK request → reply | Crash sau ACK trước reply | Client timeout dù DB đã commit |
| DB commit → reply → ACK request | Crash sau reply trước ACK | Request redeliver, có thể có hai replies |
| Reply → DB commit → ACK request | Crash sau reply trước DB | Client tưởng success nhưng effect chưa commit |

Một thứ tự thực dụng là **idempotent DB commit → cố gắng reply → ACK request** (hoặc dùng Spring adapter quản lý reply + container ACK theo listener contract), kèm **outbox/operation ledger** nếu cần quyết định lâu dài. Nhưng mọi thứ tự đều có cửa sổ UNKNOWN của Direct Reply-To.

**Khi request là lệnh có side effect**, tốt hơn nữa là tách contract thành:

```text
1. Client POST command with operationId.
2. Server atomically records accepted command.
3. Immediate RPC returns ACCEPTED / operationId (best-effort).
4. Client can GET /operations/{operationId} or consume durable event later.
5. Business final result stored in durable ledger.
```

Nếu reply mất, client tra kết quả theo `operationId`, không phát một lệnh nghiệp vụ mới.

## 18. Java Client AMQP 0-9-1: requester với một channel

Để nhìn rõ wire protocol, dùng `com.rabbitmq.client` mà không cần RabbitTemplate. Mẫu sau cố ý chỉ giữ **một request outstanding trên một channel**, không dùng channel đồng thời từ nhiều application threads:

```java
package example.rpc;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

public final class JavaDirectReplyToRequester {

    public static String callOnce(
            ConnectionFactory factory,
            UUID operationId,
            String requestBody) throws Exception {

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            String correlationId = UUID.randomUUID().toString();
            CompletableFuture<String> pending =
                    new CompletableFuture<>();

            // Consume before publishing; autoAck=true is required.
            String consumerTag = channel.basicConsume(
                    "amq.rabbitmq.reply-to",
                    true,
                    (tag, delivery) -> {
                        String receivedCorrelation =
                                delivery.getProperties()
                                        .getCorrelationId();
                        if (correlationId.equals(receivedCorrelation)) {
                            pending.complete(
                                    new String(delivery.getBody(),
                                            StandardCharsets.UTF_8));
                        } else {
                            // No way to NACK/requeue a direct reply.
                            System.err.println(
                                    "Unexpected RPC reply correlation");
                        }
                    },
                    tag -> {});

            // This return listener detects an unroutable REQUEST,
            // not whether the responder's direct reply arrived.
            channel.addReturnListener(
                    (code, reason, exchange, routingKey,
                     returnedProps, body) -> {
                        if (returnedProps != null
                                && correlationId.equals(
                                        returnedProps.getCorrelationId())) {
                            pending.completeExceptionally(
                                    new IllegalStateException(
                                            "Request unroutable: "
                                            + code + " " + reason));
                        }
                    });

            AMQP.BasicProperties props =
                    new AMQP.BasicProperties.Builder()
                            .replyTo("amq.rabbitmq.reply-to")
                            .correlationId(correlationId)
                            .messageId(UUID.randomUUID().toString())
                            .contentType("text/plain")
                            .contentEncoding("UTF-8")
                            .deliveryMode(2)
                            .headers(Map.of(
                                    "x-operation-id",
                                    operationId.toString()))
                            .build();

            // SAME channel used for direct-reply-to consume above.
            channel.basicPublish(
                    "", "rpc.credit.requests", true, props,
                    requestBody.getBytes(StandardCharsets.UTF_8));

            try {
                return pending.get(3, TimeUnit.SECONDS);
            } finally {
                channel.basicCancel(consumerTag);
            }
        }
    }
}
```

**Giới hạn rõ ràng:** `ConnectionFactory` phải được cấu hình host/port/vhost/TLS/secret; queue request thật phải tồn tại. Ví dụ tạo connection mỗi RPC để giải thích luật cùng channel, **không phải production pooling pattern**. `basicConsume(...,true)` chỉ dành cho reply; responder vẫn manual ACK request. Nếu `pending.get` timeout, kết quả nghiệp vụ là **UNKNOWN**, không phải NACK. Publisher code chưa triển khai durable outbox/publisher confirms; production cần thêm để phát hiện và reconcile một request publish không rõ kết quả.

### Vì sao không consume trên channel A rồi publish request trên channel B?

```java
// ANTI-PATTERN: do NOT use with AMQP 0-9-1 Direct Reply-To.
Channel replyChannel = connection.createChannel();
replyChannel.basicConsume("amq.rabbitmq.reply-to", true,
        (tag, delivery) -> {}, tag -> {});

Channel publishChannel = connection.createChannel();
publishChannel.basicPublish(
        "", "rpc.credit.requests", false,
        new AMQP.BasicProperties.Builder()
                .replyTo("amq.rabbitmq.reply-to").build(),
        "CHECK".getBytes(StandardCharsets.UTF_8));
```

RabbitMQ yêu cầu requester dùng **cùng connection và channel** để broker liên kết pseudo target. Khi một channel nhận nhiều RPC đồng thời, application phải đảm bảo channel thread safety và pending correlation map; dùng RabbitTemplate thường đơn giản, ít lỗi hơn.

## 19. Java responder: trả lời tới địa chỉ đã rewrite

Responder consume **request queue thật** rồi lấy `replyTo` đã được broker rewrite dạng `amq.rabbitmq.reply-to.<opaque-suffix>`, publish reply tới default exchange `""` với routing key bằng token đó:

```java
package example.rpc;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.UUID;

public final class JavaDirectReplyToResponder {
    public interface DecisionStore {
        // Idempotent DB commit/lookup before returning.
        String evaluateOnce(UUID operationId, byte[] requestBody)
                throws Exception;
    }

    public static void serve(
            ConnectionFactory factory,
            DecisionStore decisions) throws Exception {
        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            channel.basicQos(1);
            channel.basicConsume(
                    "rpc.credit.requests",
                    false, // manual ACK for REQUESTS
                    (consumerTag, delivery) -> {
                        long tag = delivery.getEnvelope().getDeliveryTag();
                        String replyTo =
                                delivery.getProperties().getReplyTo();
                        String correlationId =
                                delivery.getProperties().getCorrelationId();
                        Object rawOperationId =
                                delivery.getProperties().getHeaders()
                                        .get("x-operation-id");

                        if (replyTo == null
                                || !replyTo.startsWith(
                                    "amq.rabbitmq.reply-to.")
                                || correlationId == null
                                || rawOperationId == null) {
                            // Lab: hold unacked; supervisor must
                            // reject/quarantine with verified DLX.
                            System.err.println("Invalid RPC metadata");
                            return;
                        }

                        try {
                            UUID operationId = UUID.fromString(
                                    String.valueOf(rawOperationId));
                            String answer = decisions.evaluateOnce(
                                    operationId, delivery.getBody());
                            AMQP.BasicProperties replyProperties =
                                new AMQP.BasicProperties.Builder()
                                    .correlationId(correlationId)
                                    .contentType("text/plain")
                                    .contentEncoding("UTF-8")
                                    .build();

                            channel.basicPublish(
                                    "", replyTo, false,
                                    replyProperties,
                                    answer.getBytes(
                                        StandardCharsets.UTF_8));

                            // Not proof requester received reply.
                            channel.basicAck(tag, false);
                        } catch (Exception failure) {
                            // Production: bounded retry/quarantine
                            // and supervised channel recovery.
                            System.err.println(
                                    "RPC request requires recovery");
                        }
                    },
                    tag -> {});

            // Minimal laboratory lifetime only.
            Thread.currentThread().join();
        }
    }
}
```

**Chú ý:** ví dụ là skeleton lý giải routing, không phải server production. Một message invalid/failed đang để unacked cùng `prefetch=1` có thể làm consumer dừng tiến triển; cần supervisor stop/recreate channel và durable quarantine/DLX nếu có lỗi vĩnh viễn. `Thread.currentThread().join()` chỉ giữ chương trình ví dụ sống; ứng dụng thật dùng managed lifecycle/shutdown. Luồng `evaluateOnce → reply publish → ACK request` vẫn có cửa sổ mất reply hoặc ACK uncertain. `basicPublish` trả về bình thường **không chứng minh requester đã đọc**.

### Spring so với Java Client trực tiếp

| Việc | Spring RabbitTemplate | Java Client |
| --- | --- | --- |
| Pseudo-queue consumer | Template/direct reply container quản lý | Tự gọi `basicConsume(..., true)` |
| Transport correlation | Template tự quản lý pending calls | Tự quản lý future/map theo ID |
| Same channel constraint | Template điều phối | Tự phải tuân thủ |
| Responder | `@RabbitListener` với return value | `basicConsume` rồi `basicPublish` |
| Timeout | `replyTimeout` trả `null` | `Future.get(timeout)` |
| Late reply | Framework error handler/logs | Tự xử lý unknown correlation |
| ACK request | Theo Spring container ACK mode | `basicAck`/`basicNack` |

## 20. Fixed reply queue: có buffer nhưng cần thiết kế đầy đủ

Nếu reply **phải sống qua disconnect**, lựa chọn một queue thật `rpc.reply.orders-api.instance-42`. Spring docs yêu cầu khi dùng fixed reply queue, phải **wire reply listener container tới RabbitTemplate**:

```java
package example.rpc;

import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.rabbit.listener.SimpleMessageListenerContainer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.beans.factory.annotation.Qualifier;

@Configuration(proxyBeanMethods = false)
public class FixedReplyQueueExample {
    private static final String REPLY_QUEUE =
            "rpc.reply.orders-api.instance-42";

    @Bean
    Queue ownReplyQueue() {
        // Lab only; production uses controlled topology/IaC.
        return QueueBuilder.durable(REPLY_QUEUE).build();
    }

    @Bean("fixedReplyRabbitTemplate")
    RabbitTemplate fixedReplyRabbitTemplate(
            ConnectionFactory connectionFactory) {
        RabbitTemplate template =
                new RabbitTemplate(connectionFactory);
        template.setReplyAddress(REPLY_QUEUE);
        template.setReplyTimeout(5_000L);
        return template;
    }

    @Bean
    SimpleMessageListenerContainer fixedReplyListener(
            ConnectionFactory connectionFactory,
            @Qualifier("fixedReplyRabbitTemplate")
            RabbitTemplate replyTemplate) {
        SimpleMessageListenerContainer listener =
                new SimpleMessageListenerContainer(connectionFactory);
        listener.setQueueNames(REPLY_QUEUE);
        listener.setMessageListener(replyTemplate);
        return listener;
    }
}
```

Đây là **minh họa wiring**, không phải solution durable hoàn chỉnh. Reply queue phải riêng cho **mỗi requester instance** hoặc có reply router/ownership. Nếu nhiều pods dùng một queue với competing consumers, reply của pod A có thể giao cho pod B, nơi **không có pending future** của A. Durable queue cũng không đủ nếu responder reply transient, publisher không confirm hoặc pending correlation map bị mất khi requester restart. Cần queue TTL/DLX, durable operation registry, cleanup stale queues và replay status policy.

## 21. Temporary exclusive queue: lựa chọn trung gian

Spring `RabbitTemplate.setUseTemporaryReplyQueues(true)` yêu cầu tạo **temporary exclusive auto-delete reply queue** cho mỗi request. Nó có queue thật để nhận reply trong lifetime ngắn, nhưng **không thể trông đợi còn dữ liệu sau requester disconnect**.

| Vấn đề | Temporary reply queue | Direct Reply-To |
| --- | --- | --- |
| Metadata/queue process | Có, tạo/xóa theo request | Không |
| Reply buffer | Có trong lúc queue tồn tại | Không |
| Reply sống sau disconnect | Thường không do exclusive/auto-delete | Không |
| Consumer ACK | Có thể thiết kế theo queue semantics | Bắt buộc autoAck |
| Chi phí client churn | Cao hơn | Thấp |
| Phù hợp | Client legacy/cần temporary queue | Scale lớn, chấp nhận timeout/retry |

Để tránh queue-per-request overhead nhưng vẫn cần buffer, cân nhắc **một reply queue tái sử dụng riêng trên mỗi requester instance**.

## 22. Timeout là deadline phía caller, không phải cancel responder

Ví dụ:

```text
T0    Client publish RPC request.
T0+3s Client replyTimeout expired -> returns null / UNKNOWN.
T0+5s Responder completes business work and tries reply.
       Direct reply may be dropped or ignored as late.
```

`replyTimeout` **không tự xóa request khỏi queue**, không cancel DB transaction đang chạy, không rollback side effect và không yêu cầu responder stop. Nếu client đã trả lỗi HTTP `504 Gateway Timeout`, việc responder tiếp tục hoàn tất nghiệp vụ là hoàn toàn có thể.

### Ba deadline khác nhau

| Deadline | Ai kiểm soát | Ý nghĩa |
| --- | --- | --- |
| Caller `replyTimeout` | Client/RabbitTemplate | Đợi reply trong bao lâu |
| Request TTL | Broker queue policy/message expiration | Request còn chờ trên queue được giữ bao lâu |
| Business execution deadline | Responder/DB/downstream HTTP | Công việc được phép chạy/timeout ra sao |

Đặt request TTL=3s không có nghĩa một request **đã được consumer nhận** sẽ tự dừng sau 3s. Nếu request đã được lấy khỏi queue, TTL không tương đương cancellation. Tương tự, reply Direct Reply-To **không có queue TTL** do không có queue buffer.

### Client retry sau timeout cần quyết định gì?

1. Nếu operation **chỉ đọc, không side effect** và kết quả có thể tính lại, retry có kiểm soát thường chấp nhận được.
2. Nếu operation có side effect, trước tiên **tra trạng thái theo operation ID** nếu có API/ledger.
3. Nếu vẫn phải gửi lại, gửi với **cùng business operation ID**, có thể với **correlation ID mới**.
4. Responder phải detect duplicate operation ID, trả **cùng kết quả đã commit** hoặc trạng thái PENDING.
5. Đặt retry budget, exponential backoff/jitter và circuit breaker; không gửi hàng nghìn retries cùng lúc khi broker đang recovery.

## 23. Late replies, unknown correlation và orphan results

`RabbitTemplate` lưu pending state để ghép reply với request. Khi timeout, pending future có thể được dọn; một reply đến muộn sẽ không còn caller đang đợi. Với Direct Reply-To, late reply **không thể bị NACK/requeue vào pseudo-queue**.

Spring AMQP cung cấp `RabbitTemplate.setReplyErrorHandler(...)` cho những lỗi nhận reply (ví dụ late reply hoặc thiếu correlation) khi dùng `DirectReplyToMessageListenerContainer`:

```java
// Example applied while configuring RabbitTemplate.
template.setReplyErrorHandler(error -> {
    // error is Throwable, often ListenerExecutionFailedException.
    // Bounded metrics/log metadata, not raw sensitive reply body.
    System.err.println("RPC reply handler error type: "
            + error.getClass().getSimpleName());
});
```

Đây **không phải durable inbox**: nếu broker đã drop reply vì requester disconnect, callback này **không thấy reply đó**. Không coi số lần reply error handler chạy là tổng số replies đã mất.

### `userCorrelationId` và attempt ID

RabbitTemplate mặc định có thể tự tạo correlation ID, ngay cả khi application truyền một ID. Nếu bật `setUserCorrelationId(true)` để dùng ID do caller cấp, phải đảm bảo **không trùng giữa các in-flight attempts**.

```text
Business operationId = O-400        (stable across retries)

Attempt #1:
   correlationId = C-1
   timeout => UNKNOWN

Attempt #2:
   correlationId = C-2
   same operationId = O-400

Responder:
   evaluateOnce(O-400) => first commit or return stored result.
```

Nếu dùng `O-400` làm correlation ID cho cả hai attempts đang overlap, một late reply của #1 có thể nhầm với #2 trong cơ chế correlation tùy ứng dụng. **Tách attempt correlation khỏi business dedup** là cách dễ chứng minh đúng hơn.

## 24. Idempotent RPC responder: bảo vệ business side effect

Yêu cầu đối với responder có side effect:

- Một `operationId` ổn định, duy nhất trong business scope và không dựa vào connection/channel.
- Validate account/resource/tenant identity và quyền caller, không tin mỗi `operationId` là một authorization token.
- Store operation ID + request fingerprint/payload hash + trạng thái + quyết định cuối **durably**.
- Nếu duplicate operation ID cùng payload: trả **kết quả đã lưu**.
- Nếu duplicate operation ID khác payload: báo lỗi integrity/không thực hiện business effect khác.
- Nếu request có external side effect (thanh toán, email): cần downstream idempotency key hoặc durable outbox/reconciliation.

### PostgreSQL transaction minh họa

```sql
CREATE TABLE rpc_operations (
    tenant_id       text NOT NULL,
    operation_id    uuid NOT NULL,
    request_hash    text NOT NULL,
    status          text NOT NULL,
    result_json     jsonb,
    completed_at    timestamptz,
    PRIMARY KEY (tenant_id, operation_id)
);

-- Application transaction pseudocode:
BEGIN;

INSERT INTO rpc_operations
    (tenant_id, operation_id, request_hash, status)
VALUES
    (:tenant, :operation_id, :hash, 'IN_PROGRESS')
ON CONFLICT (tenant_id, operation_id) DO NOTHING;

-- IF insert created new row:
--     execute business DB update inside THIS SAME transaction,
--     UPDATE rpc_operations SET status='DONE', result_json=...
-- ELSE:
--     SELECT existing row; verify request_hash;
--     if DONE -> use stored result; if IN_PROGRESS ->
--         return status PENDING / wait within bounded deadline.

COMMIT;
```

**Lưu ý concurrency:** trong triển khai thật phải kiểm tra row-count của INSERT, xử lý race/concurrent transactions đúng PostgreSQL isolation/unique index và không bao giờ tạo side effect lần hai nếu operation đã DONE. Nếu `IN_PROGRESS` được commit trước rồi worker crash, cần leasing/recovery state machine rõ; transaction pseudocode ở đây không phải đầy đủ job scheduler.

### Ranh giới quan trọng nhất

Nếu ứng dụng ghi `rpc_operations.status='DONE'` **trước** khi business effect commit trong transaction khác, một duplicate request có thể bị bỏ qua dù business effect **chưa xảy ra**. Ngược lại, nếu external payment đã charge nhưng app crash trước khi ghi operation result, cần **idempotency key ở payment provider** và reconciliation. Không có flag Direct Reply-To nào tự giải quyết hai tình huống này.

## 25. Bounded concurrency, channel pool và caller-side backpressure

Mỗi RPC đang chờ chiếm một số tài nguyên: pending correlation, timeout task/future, connection/channel usage, response decoding và một thread bị block nếu dùng `convertSendAndReceive` synchronous.

Theo Spring AMQP docs, `DirectReplyToMessageListenerContainer` **giữ channel trong suốt thời gian một in-flight exchange**. Nếu đang dùng channel pool `PooledChannelConnectionFactory` hoặc channel cache checkout limit, số RPC đồng thời lớn có thể tạo **channel starvation** ngay cả khi RabbitMQ queue request vẫn khỏe.

Một ước lượng Little's Law:

\[
\operatorname{inflightRPCs}
\approx
\operatorname{arrivalRate}\times\operatorname{meanResponseTime}
\]

Ví dụ 500 RPC/s với mean 2 s:

\[
500\times2=1000\ \text{RPC đang chờ}
\]

Nếu mỗi RPC tương ứng tài nguyên channel tạm giữ, **một pool 100 channels không thể cho 1.000 concurrent calls đi qua mà không có chờ/backpressure**, kể cả Direct Reply-To không có queue metadata.

### Thiết kế bulkhead

```text
HTTP/API ingress
    |
    v
Bounded RPC semaphore / rate limiter
    |
    v
RabbitTemplate.convertSendAndReceive(...)
    |
    +--> response -> release permit
    +--> timeout  -> release permit + mark UNKNOWN
    +--> exception-> release permit + classify
```

**Giới hạn concurrent calls phải có timeout và finally release**. Không tạo một `CompletableFuture` vô hạn cho mọi request rồi coi đó là tăng throughput. Khi không thể nhận thêm RPC, trả lỗi overload có kiểm soát hoặc ghi command bền vững và trả `202 Accepted`.

### RPC đồng bộ không phải phép màu “bất đồng bộ”

Với Java servlet threads, `convertSendAndReceive` chặn thread trong thời gian đợi. Nếu 200 HTTP threads đều chờ reply 10 giây, một broker outage có thể làm API cạn thread pool. Có thể dùng `AsyncRabbitTemplate`/async completion nếu phù hợp, nhưng **vẫn cần concurrency cap và deadline**. Async không tự tăng broker capacity hay reply reliability.

`AsyncRabbitTemplate` trả `CompletableFuture` cho request/reply, và khi dùng direct reply-to nó cũng dùng reply listener container; không chọn nó chỉ để “có ACK đáng tin hơn”.

## 26. Bảo mật `replyTo` và nội dung phản hồi

Một request gửi tới responder có thể chứa `replyTo` do **bên gọi cung cấp**. Nếu responder mù quáng publish bí mật vào bất kỳ destination nào, một client độc hại (hoặc compromised account) có thể lợi dụng responder làm **open reply relay**.

### Các biện pháp

1. Dùng **RabbitMQ vhost + permissions** giới hạn exchange/queue theo service identity.
2. Validate caller authorization và request schema trước khi truy xuất dữ liệu nhạy cảm.
3. Nếu service **chỉ hỗ trợ Direct Reply-To**, validate pattern `amq.rabbitmq.reply-to.<opaque-suffix>`; không cho arbitrary exchange/routing key.
4. Nếu cần hỗ trợ named reply queues, dùng **allowlist/routing contract**, không cho caller tự chỉ định “queue bất kỳ” để lấy PII.
5. Không coi `correlationId`, `messageId`, `operationId` hoặc replyTo token là bằng chứng authentication.
6. Dùng TLS cho AMQP connections, credentials least-privilege và rotation.
7. Đặt payload size/schema validation, timeouts/rate-limits để ngăn abuse RPC như DDoS nội bộ.
8. Không log full reply body, raw auth headers, PII hoặc credentials vào error handler/tracing.
9. Dùng request/reply content type rõ và schema version, xử lý failed deserialization an toàn.

**Phân biệt routing contract với consumer identity:** replyTo là cách broker tìm đường trả kết quả trong cùng vhost, không phải định danh được phép nhận dữ liệu. Đối với thông tin bí mật, responder phải xác thực **người yêu cầu/tenant context** và dữ liệu được phép trả.

### Vhost và multi-tenancy

Một Direct Reply-To token do broker sinh không cho phép client tự nhiên đọc queue của vhost khác. Nhưng một responder có quyền write rộng trong vhost vẫn có thể bị lợi dụng để publish vào destinations không chủ đích nếu app trust `replyTo`. Hạn chế permissions ở broker và validate application-level routing.

## 27. Metrics: không có reply queue để quan sát backlog

Direct Reply-To pseudo-queues **không xuất hiện** trong Management UI danh sách queues hay `rabbitmqctl list_queues`. RabbitMQ 4.4 có global Prometheus counters, ví dụ:

```text
rabbitmq_global_messages_delivered_total{
  protocol="amqp091",
  queue_type="rabbit_volatile_queue"
}

rabbitmq_global_messages_dead_lettered_maxlen_total{
  queue_type="rabbit_volatile_queue",
  dead_letter_strategy="disabled"
}
```

Tên counter `dead_lettered_maxlen_total` nghe giống queue max-length nhưng tài liệu RabbitMQ dùng nó làm ví dụ **Direct Reply-To replies đã bị drop**. Đọc labels/version docs; không tự dịch nó thành “đã có DLQ thật”. Counters là **global**, không bảo đảm correlation tới từng request ID hoặc phản ánh toàn bộ **application timeouts**.

### Telemetry ứng dụng cần tự đo

| Metric | Cách dùng |
| --- | --- |
| `rpc_requests_submitted_total` | Số attempts được gửi vào RabbitMQ |
| `rpc_requests_unroutable_total` | Requests bị `basic.return`/routing error |
| `rpc_replies_received_total` | Replies caller đã nhận/correlate |
| `rpc_reply_timeout_total` | Caller hết deadline |
| `rpc_reply_late_or_unmatched_total` | Replies framework nhận nhưng không khớp pending calls |
| `rpc_pending_requests` | Số in-flight RPC futures/channels |
| `rpc_request_duration_seconds` | p50/p95/p99 caller-to-result, bao gồm timeout |
| `rpc_responder_processing_seconds` | Business duration tại responder |
| `rpc_operation_deduplicated_total` | Attempts được nhận diện là same business operation |
| `rpc_operation_unknown_total` | Operations đang cần status query/reconciliation |
| `rpc_response_payload_bytes` | Reply size, tránh đẩy reply quá lớn qua zero-buffer |
| `rpc_request_queue_ready_unacked` | Broker: backlog request, không phải backlog reply |
| `rpc_retry_attempts_total` | Load đến từ retry và recovery |

Các tên `rpc_*` là **đề xuất instrument**, không phải Prometheus metrics có sẵn của RabbitMQ. Không đặt `operationId`/`correlationId` thành labels có cardinality cao; dùng audit DB/tracing với retention. Ghi protocol, RabbitMQ release, connection state và request/reply type để phân biệt lỗi cấu hình với reply delivery drop.

## 28. Một bài toán công suất: nhiều replies đổ về một requester

Direct Reply-To không có queue buffer phía reply, nên **một requester chậm đọc reply** có nguy cơ mất kết quả. Không thể chỉ tăng `prefetch` của request queue để cải thiện: `prefetch` ở responder điều khiển requests đang được giao, **không tạo buffer cho direct reply**.

Ví dụ:

```text
Requester A:
   1,000 outstanding RPC attempts
   responder replies arrive in short burst
   A has one constrained connection/channel/consumer path

Potential outcomes:
   - pending futures accumulate
   - caller timeouts rise
   - channel pool exhaustion
   - volatile replies dropped if requester cannot receive
```

RabbitMQ khuyến nghị **tránh Direct Reply-To khi một requester cần throughput cao (hàng trăm+ replies/s)** và không thể nhận/giải mã ngay. Một queue thật có thể buffer và cung cấp consumer ACK/retry khi chậm; nó vẫn cần backlog/disk capacity planning.

### Bốn ngân sách cần quan sát

1. **Requests in flight:** số pending calls và deadlines.
2. **Channels/connections:** channel pool checkout wait, callbacks, network throughput.
3. **Reply processing:** decode, JSON parsing, business callback latency.
4. **Server/queue:** request queue ready/unacked và responder throughput.

Tăng thread count/số channels mà không giới hạn producer request rate sẽ chuyển bottleneck sang memory hoặc responder DB. Tăng concurrency phải đi cùng **bulkhead, timeout, rate limiting và overload response**.

## 29. Runbook: client timeout nhiều

### Bước chẩn đoán

1. Ghi correlation/operation IDs, request attempt time, `replyTimeout` và response size (không log PII).
2. Kiểm tra **request routed** vào đúng exchange/queue/vhost chưa (publisher returns/confirm).
3. Xem `rpc.credit.requests` ready/unacked, responder consumer count và business processing p95/p99.
4. Xem requester connection/channels có disconnect, timeout, channel pool exhaustion hay không.
5. Kiểm tra Direct Reply-To được chọn thật hay template đang dùng một reply queue cố định/temporary fallback.
6. Kiểm tra late/unmatched replies trong Spring `replyErrorHandler` và global `rabbit_volatile_queue` counters nếu version có.
7. Nếu responder đã commit, dùng **operation ledger** để xác định kết quả; **không phát operation mới**.
8. Nếu thiếu capacity, giới hạn requests ở caller hoặc tăng responder capacity có kiểm soát; đừng mặc định kéo timeout lên vô hạn.

### Ma trận nguyên nhân

| Hiện tượng | Khả năng | Phương án |
| --- | --- | --- |
| Request queue ready tăng | Responder chậm/không có consumer | Scale/cải thiện responder, tránh retry storm |
| Request queue unacked lâu | DB/API downstream chậm | Timeout, idempotency, bounded work |
| Request queue trống, operation DONE, client timeout | Reply drop/late/connection loss | Query status, retry cùng operation ID nếu cần |
| `basic.return` trên request | Exchange/binding/vhost sai | Sửa topology, không retry dữ liệu sai route |
| Client channel pool cạn | RPC concurrency × timeout lớn | Bulkhead, channel capacity phù hợp |
| Có nhiều unmatched replies | Correlation protocol mismatch/late replies | Check copy correlation ID, template settings |
| Responder báo publish reply success, client không nhận | Direct path zero-buffer/disconnect | Đây là failure model hợp lệ; dùng real reply queue nếu không chấp nhận |
| P99 tăng khi một requester burst lớn | Direct path không có buffer | Giới hạn burst hoặc real reply queue |

### Những “fix” sai

- Không coi `replyTimeout=0`/wait forever là giải pháp: có thể làm pending calls/channel resources cạn.
- Không tăng `spring.rabbitmq.listener.simple.prefetch` vô hạn để “đẩy reply về nhanh hơn” nếu bottleneck ở requester.
- Không tự tạo queue tên `amq.rabbitmq.reply-to` để mong giữ reply.
- Không dùng `mandatory=true` ở responder để khẳng định requester đã nhận.
- Không reset broker cluster hoặc purge request queue chỉ vì caller timeout.
- Không tự retry payment command mà đổi `operationId` mỗi lần.

## 30. Runbook: reply có correlation ID sai hoặc thiếu

**Nguyên nhân thường gặp:** responder tạo một correlation ID mới, request có header/property khác nhau, Spring template `userCorrelationId` không khớp assumptions, hai attempts reuse cùng ID hoặc message converter làm mất properties.

Quy trình:

1. Đọc thuộc tính AMQP `correlationId` của request và reply ở **trace an toàn**.
2. Xác nhận responder dùng **correlation ID của request** cho reply tương ứng.
3. Nếu Spring `@RabbitListener` trả return value, để adapter handle reply thay vì tự tạo một reply publish thứ hai.
4. Kiểm tra `setUseChannelForCorrelation(...)` và version của Spring nếu cơ chế correlation khác dự kiến.
5. Ghi số late/unmatched; không để unknown reply làm hỏng các pending requests khác.
6. Tách business operation ID khỏi correlation attempt ID.

**Không sửa bằng cách tắt kiểm tra correlation.** Khi nhiều RPC đồng thời, bỏ correlation có thể làm dữ liệu nhạy cảm của người này trả nhầm cho request khác.

## 31. Runbook: Direct Reply-To không “hiện queue” trong RabbitMQ UI

Đây **thường là hành vi đúng**. `amq.rabbitmq.reply-to` không phải ordinary queue, nên:

```bash
# Lab operator commands; không dùng để thay đổi queue.
rabbitmqctl list_queues -p /rpc-lab name messages_ready consumers

# Pseudo reply target không xuất hiện trong danh sách này.
```

Để xác minh Direct Reply-To:

1. Ghi RabbitMQ/server protocol và Spring AMQP client release.
2. Xác nhận `RabbitTemplate` không có fixed `replyQueue`/`replyAddress`.
3. Xem Spring debug logs/metrics của reply container nếu cần, không in secret.
4. Kiểm tra RabbitMQ global metrics gắn `queue_type="rabbit_volatile_queue"`.
5. Chạy một request/reply synthetic và kiểm tra correlation thành công.

**Không khai báo một queue thật tên giống pseudo address**. Làm vậy không tạo chỗ lưu cho Direct Reply-To, có thể gây lỗi hoặc che vấn đề thật.

## 32. Runbook: tăng độ tin cậy reply khi business đổi yêu cầu

Khi product từ “gợi ý tạm thời” chuyển thành “quyết định phải lấy lại được sau client restart”:

1. Làm rõ **business invariant**: reply có thể mất không, hồi đáp phải tồn tại trong bao lâu, deadline bao nhiêu?
2. Thêm durable operation result store ở responder; cho caller tra `operationId`.
3. Nếu vẫn cần broker-delivered result, provision **reply queue thật** và routing/ownership theo requester instance hoặc centralized reply router.
4. Cấu hình reply message persistence, publisher confirms và reply consumer manual ACK/idempotency theo RPO.
5. Đảm bảo pending correlation/operation state còn sau requester restart.
6. Test broker/reply queue disconnect, delayed replies, replay, TTL/DLX/overflow.
7. Canary rollout từ Direct Reply-To sang fixed reply path, theo dõi latency/queue metadata/consumer load.
8. Giữ backward compatibility trong thời gian migrations nếu clients cũ vẫn dùng Direct Reply-To.

**Chỉ chuyển sang real reply queue** chưa đủ để bảo đảm business correctness nếu client mất pending correlation hoặc server xử lý duplicate commands không an toàn.

## 33. AMQP 0-9-1 và AMQP 1.0: tên giống, API không giống

RabbitMQ 4.4 hỗ trợ Direct Reply-To cho cả AMQP 0-9-1 và AMQP 1.0, kể cả một số cross-protocol scenarios. Nhưng không sao chép code trực tiếp:

| Đặc tính | AMQP 0-9-1 | AMQP 1.0 |
| --- | --- | --- |
| Requester nhận reply | `basic.consume("amq.rabbitmq.reply-to", autoAck=true)` | Attach receiver link có volatile-queue capability |
| Địa chỉ reply | `amq.rabbitmq.reply-to.<suffix>` sau rewrite | Broker trả pseudo address qua attach |
| Giao tiếp requester | Connection + **same channel** | **Same connection/session** nhận link |
| Settlement | Không ACK direct reply | Replies settled; không nơi requeue |
| Flow control | Không dùng consumer prefetch để tạo reply buffer | Link credit/incoming window có thể khiến replies drop |
| Spring API bài này | `RabbitTemplate` AMQP 0-9-1 | AMQP 1.0 client/API khác |

Không dùng `spring.rabbitmq.*` (AMQP 0-9-1) và `com.rabbitmq.client.Channel` để suy code AMQP 1.0. Nếu hệ thống dùng RabbitMQ AMQP 1.0 mới, phải đọc mục [Usage in AMQP 1.0](https://www.rabbitmq.com/docs/direct-reply-to#usage-in-amqp-10) và áp dụng proper settlement/link credit.

## 34. Giới hạn phạm vi đo và cách đọc SLO

Một RPC caller có thể ghi:

```text
submitted_attempts = 10000
received_replies   = 9800
timeouts           = 200
responder_commits  = 9990
```

**Những con số giả định này không cho biết 200 timeouts là 200 business failures.** Phải đối chiếu unique operation IDs:

- Có operations chưa route/đang queue không?
- Có operations DONE nhưng direct reply mất không?
- Có retries tạo duplicate attempts nhưng vẫn một business commit không?
- Có response conversion errors hoặc expired deadlines không?

KPI nên gồm **RPC response success rate**, **operation completion rate**, **duplicate business effects**, **timeout/UNKNOWN reconciliation** và **end-to-end latency**; đừng lấy `reply received / requests submitted` làm chỉ số duy nhất.

### Đề xuất trạng thái nghiệp vụ

| State | Ý nghĩa |
| --- | --- |
| `RECEIVED` | Request được caller gửi, kết quả broker chưa chắc |
| `ACCEPTED` | Responder đã persist operation command |
| `IN_PROGRESS` | Đang xử lý |
| `DONE` | Business result đã commit, có thể tra lại |
| `FAILED_FINAL` | Lỗi nghiệp vụ vĩnh viễn đã ghi kết quả |
| `UNKNOWN` | Caller không biết kết quả; cần query/reconcile |

Các state là **application contract gợi ý**, không phải trạng thái RabbitMQ tự cấp. `UNKNOWN` có thể chuyển thành DONE sau khi query operation ledger; không được tự động chuyển thành FAILED chỉ vì reply timeout.

## 35. Integration test Spring AMQP với Testcontainers

Unit test mock `RabbitTemplate` có thể kiểm tra caller truyền arguments, nhưng **không xác thực** Direct Reply-To trên broker, message property rewrite hay timeout/late response. Integration test nên dùng một RabbitMQ container riêng, request queue thật và responder tự trả value.

### Happy-path RPC test

```java
package example.rpc;

import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Bean;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.assertEquals;

@Testcontainers
@SpringBootTest(classes = RpcDirectReplyToIT.TestApp.class)
class RpcDirectReplyToIT {

    @Container
    static RabbitMQContainer rabbit =
            new RabbitMQContainer("rabbitmq:4.4-management");

    @DynamicPropertySource
    static void rabbitConnection(DynamicPropertyRegistry registry) {
        registry.add("spring.rabbitmq.host", rabbit::getHost);
        registry.add("spring.rabbitmq.port", rabbit::getAmqpPort);
        registry.add("spring.rabbitmq.username",
                rabbit::getAdminUsername);
        registry.add("spring.rabbitmq.password",
                rabbit::getAdminPassword);
    }

    @SpringBootConfiguration
    @EnableAutoConfiguration
    @EnableRabbit
    static class TestApp {
        @Bean
        Queue rpcRequestQueue() {
            return QueueBuilder.durable(
                    "rpc.lab.requests").build();
        }

        @Bean
        EchoResponder responder() {
            return new EchoResponder();
        }
    }

    static class EchoResponder {
        @RabbitListener(queues = "rpc.lab.requests")
        public String reply(String input) {
            return "ACK:" + input;
        }
    }

    @Autowired RabbitTemplate template;

    @Test
    void receivesDirectReplyWithoutDeclaringReplyQueue() {
        Object response = template.convertSendAndReceive(
                "", "rpc.lab.requests", "E100");
        assertEquals("ACK:E100", response);
    }
}
```

**Giới hạn:** test này giả định RabbitMQ container version và Spring Boot/AMQP dependencies tương thích, Docker chạy được, Testcontainers tự lấy credentials và một ứng dụng TestApp không có thêm RPC listeners cạnh tranh. Nó chứng minh request/reply happy path, **chưa chứng minh zero-buffer drop dưới disconnect**, bởi không có fault injection. `@DynamicPropertySource` host/port sẽ **không thắng** một `spring.rabbitmq.addresses` còn sót trong runtime vì addresses có precedence với host/port; CI phải cô lập cấu hình.

Nếu môi trường không có image tag `4.4-management` tương ứng, pin một **RabbitMQ release đã được phê duyệt** và ghi version trong test report. Không sửa test sang staging host khi Docker không có sẵn.

### Đo Direct Reply-To thật

Sau khi test chạy:

1. Kiểm tra `rpc.lab.requests` tồn tại và có đúng listener.
2. Quan sát **không xuất hiện queue `amq.rabbitmq.reply-to`** trong queue list.
3. Nếu Prometheus plugin bật và có quyền, xem counters `rabbit_volatile_queue`.
4. Chạy một requester Java Client direct reply-to như mục 18 để kiểm tra cùng-channel rule ở mức protocol.
5. Với failure tests, capture timestamps/correlation IDs và business operation ledger.

Đừng dùng câu “không có reply queue nên test đã thành công” làm assertion duy nhất; một request có thể chưa được gửi hoặc response chưa về và cũng không có reply queue.

### Test kết quả UNKNOWN sau timeout

Tạo responder có latch: nó nhận request rồi **chờ** cho đến khi caller hết deadline; sau đó mới commit business result và trả reply. Kiểm tra:

- `RabbitTemplate` trả `null` do timeout.
- Responder vẫn có thể commit operation khi được giải phóng latch.
- Caller query `operationId` thấy DONE; không tạo effect lần hai khi gửi lại.
- Late reply không được gán vào pending request mới chỉ vì tên client giống nhau.
- Chỉ kiểm tra drops/late response qua metrics và ID logs; nếu không bắt được event do timing, test được đánh **INCONCLUSIVE**, không suy luôn là broker đã drop.

## 36. Bài thực hành theo kịch bản

Mỗi lab dùng synthetic events và broker/vhost riêng; xác minh **request queue thật**, protocol AMQP 0-9-1, client/server versions, producer confirm/return policy và end-to-end operation ledger. Không phá cluster production để thử timeout.

### Lab A — RPC với reply queue tạm

1. Triển khai một request queue `rpc.lab.requests` và requester dùng reply queue exclusive auto-delete.
2. Mỗi request tạo một queue, record queue creation/deletion và latency.
3. Thực hiện N request khi connection được giữ và khi mỗi call tạo connection mới.
4. **PASS:** giải thích overhead metadata và queue processes, không chỉ đo request processing time.

### Lab B — Direct Reply-To happy path

1. Dùng Java Client `basicConsume("amq.rabbitmq.reply-to",true)`.
2. Từ chính channel đó publish request có `replyTo` và correlation ID.
3. Responder lấy rewritten replyTo, publish default exchange, copy correlation.
4. **PASS:** caller nhận đúng reply, không có reply queue thật.

### Lab C — Vi phạm cùng-channel rule

1. Trong lab độc lập, consume pseudo-queue trên channel A.
2. Publish request trên channel B của cùng connection.
3. Ghi channel/protocol behavior, errors và observed reply (không giả định cụ thể mọi version).
4. Sửa bằng cách publish từ channel A.
5. **PASS:** nêu ràng buộc cùng connection/channel và chứng minh bằng behavior phiên bản đang chạy.

### Lab D — Direct reply phải autoAck

1. Thử `basicConsume("amq.rabbitmq.reply-to",false,...)` trong lab.
2. Quan sát server/channel error theo RabbitMQ release.
3. Chuyển sang `autoAck=true`, thử request/reply lại.
4. **PASS:** biết vì sao không có broker redelivery/consumer ACK cho direct reply.

### Lab E — Pseudo-queue không có metadata

1. Mở 100–1000 synthetic clients trong giới hạn lab, dùng Direct Reply-To.
2. Quan sát `rabbitmqctl list_queues`/Management queues.
3. Đo global volatile counters thay vì queue count.
4. **PASS:** không cố declare/purge `amq.rabbitmq.reply-to`.

### Lab F — Connection mất khi responder đang xử lý

1. Client gửi `operationId=O900`, responder latch giữ trước reply.
2. Client đóng connection/channel.
3. Responder commit ledger và publish reply theo token cũ.
4. Client kết nối lại, query trạng thái theo O900.
5. **PASS:** operation DONE dù reply bị mất; retry không lặp side effect.

### Lab G — `mandatory=true` trên reply không phải chứng cứ delivery

1. Bật `mandatory=true` trong responder chỉ trên môi trường lab.
2. Cho requester disconnect trước reply.
3. Ghi return listener/publisher confirm của responder theo RabbitMQ **exact patch version**.
4. **PASS:** không tuyên bố requester đã nhận chỉ vì không có `basic.return`; giải thích semantics RabbitMQ 4.4.

### Lab H — Spring RabbitTemplate Direct Reply-To mặc định

1. Dùng `RabbitTemplate.convertSendAndReceive` không đặt fixed reply queue.
2. Đặt một responder `@RabbitListener` trả String.
3. Ghi replyTimeout, correlation, reply received và queue metadata.
4. **PASS:** không cấu hình reply listener riêng trên pseudo target.

### Lab I — Fallback và temporary queue

1. Trên một test app, bật `setUseTemporaryReplyQueues(true)` trước request đầu.
2. Gửi synthetic request, quan sát temporary reply queue.
3. Chạy lượt khác với Direct Reply-To default.
4. So sánh queue churn và response latency.
5. **PASS:** phân biệt temporary queue với `setUseDirectReplyToContainer(false)` (vẫn Direct Reply-To).

### Lab J — Fixed reply queue per requester instance

1. Provision hai reply queues `rpc.reply.A` và `rpc.reply.B` trong vhost lab.
2. Mỗi requester có own `RabbitTemplate.setReplyAddress` và reply listener.
3. Gửi request đồng thời, verify responses đúng requester.
4. **PASS:** không dùng một queue chung khiến competing consumers lấy nhầm replies.

### Lab K — Shared reply queue anti-pattern

1. Chỉ trên lab, cấu hình hai requesters A/B cùng reply queue fixed.
2. Gửi concurrent RPCs; ghi correlation IDs của replies được consume.
3. Quan sát nguy cơ response đi nhầm consumer.
4. Sửa bằng queues riêng hoặc centralized reply router có durable correlation registry.
5. **PASS:** không tuyên bố correlation ID tự khiến RabbitMQ route đúng consumer.

### Lab L — Timeout không có nghĩa business thất bại

1. Responder sleep/latch lâu hơn `replyTimeout` trong lab.
2. Requester nhận `null`/UNKNOWN.
3. Sau khi responder commit, query ledger theo operation ID.
4. Retry với same operation ID, different correlation ID.
5. **PASS:** business side effect count = 1.

### Lab M — Late reply không ghép vào attempt khác

1. Tạo attempt #1 với correlation ID C1 và timeout ngắn.
2. Gửi attempt #2 với C2, cùng operation ID.
3. Thả reply C1 sau timeout rồi reply C2.
4. Quan sát `replyErrorHandler`/pending correlation.
5. **PASS:** caller #2 không nhận reply #1 như kết quả mới.

### Lab N — Responder crash giữa reply và ACK request

1. Dùng queue request durable và consumer manual ACK, synthetic ledger.
2. Commit operation, publish reply rồi terminate responder **trước request ACK**.
3. Khởi động responder khác, request có thể redeliver.
4. Responder dedup theo operation ID, trả stored result.
5. **PASS:** physical replies/requests có thể lặp, business effect không trùng.

### Lab O — Channel pool exhaustion dưới RPC burst

1. Giữ một số concurrent RPCs có latency cao trong app lab.
2. Giới hạn channel pool/checkout timeout theo cấu hình thí nghiệm.
3. Đo pending RPCs, blocked callers, p99, timeout và heap.
4. Áp bounded semaphore/bulkhead, so sánh.
5. **PASS:** overload được kiểm soát, không tích lũy vô hạn futures/threads.

### Lab P — Một requester có reply throughput cao

1. Gửi replies tới một requester đang xử lý chậm, có stop conditions.
2. So sánh Direct Reply-To với một named classic reply queue.
3. Đo reply success, p99 latency, drops, queue backlog/consumer lag.
4. **PASS:** chọn đường reply theo SLO/throughput và buffer requirement, không chỉ peak msg/s.

### Lab Q — Authorization và replyTo validation

1. Tạo responder trả synthetic thông tin nhạy cảm giả.
2. Gửi replyTo bất thường hoặc queue không thuộc allowlist.
3. Xác minh input bị từ chối/quarantine theo policy, không publish reply tùy ý.
4. **PASS:** không dùng correlation ID hoặc replyTo như authentication token.

### Lab R — Rollover khi requester mất connection

1. Tạo N operations có unique IDs và pending correlations.
2. Kill requester container trên staging lab khi N responses chưa tới.
3. Restart requester; đo mất pending RAM state và khả năng query durable operation status.
4. **PASS:** client không tin direct reply được broker giữ qua reconnect.

### Lab S — Quan sát metrics rabbit_volatile_queue

1. Bật exporter/prometheus plugin trong lab.
2. Ghi global delivered/dropped counters nếu release expose.
3. Sinh một số direct replies thành công và lỗi disconnect có kiểm soát.
4. So sánh với client timeout/operation ledger.
5. **PASS:** không coi global counters bằng từng eventId hoặc thay một queue metrics dashboard.

### Lab T — Thiết kế thay thế RPC đồng bộ

1. Đặt bài toán “đặt vé/charge tiền”, yêu cầu recovery sau 30 phút.
2. Thiết kế command queue + durable operation store + status query hoặc event-based completion.
3. So sánh Direct Reply-To chỉ trả `ACCEPTED` (best effort) với reply queue durable.
4. **PASS:** có cách biết operation DONE ngay cả khi direct reply mất; không double charge khi retry.

## 37. Mẫu báo cáo sau thí nghiệm

```text
RUN_ID:                       <uuid>
RABBITMQ_RELEASE:             <exact>
SPRING_AMQP_VERSION:          <exact>
PROTOCOL:                     AMQP 0-9-1
REQUEST_QUEUE:                rpc.lab.requests
REPLY_MODE:                   DIRECT_REPLY_TO | TEMP_QUEUE | FIXED_QUEUE
REQUESTER_COUNT:              <measured>
RESPONDER_COUNT:              <measured>
REQUEST_ATTEMPTS:             <measured>
UNIQUE_OPERATION_IDS:         <measured>
CONFIRMED_ROUTED_REQUESTS:    <measured>
REQUEST_RETURNS:              <measured>
REPLIES_RECEIVED:             <measured>
RPC_TIMEOUTS:                 <measured>
LATE_UNMATCHED_REPLIES:       <measured>
VOLATILE_REPLY_DROPS:         <metric if available>
OPERATION_DONE_COUNT:         <measured>
DUPLICATE_BUSINESS_EFFECTS:   <measured>
RPC_P99_DURATION_MS:          <measured>
MAX_PENDING_RPCS:             <measured>
CHANNEL_POOL_WAITS:           <measured>
CLIENT_DISCONNECTS:           <measured>
RESULT:                       PASS | FAIL | INCONCLUSIVE
EVIDENCE:                     logs, tracing, DB, broker metrics
```

**PASS** nếu RPC đáp ứng hợp đồng đã chọn: chấp nhận reply loss khi Direct Reply-To dùng cho truy vấn và có retry/query status an toàn, hoặc cung cấp durable reply path khi reply không được mất. **FAIL** nếu duplicate business effect, mất operation nghĩa vụ không thể khôi phục, hoặc SLO bắt buộc bị vi phạm. **INCONCLUSIVE** nếu chưa biết client có thật sự dùng Direct Reply-To, thiếu operation ID ledger hoặc không xác nhận được loại lỗi đã tiêm.

## 38. Câu hỏi tự kiểm tra

1. Một request/reply trong RabbitMQ gồm những chặng nào, và reply queue thường được dùng để làm gì?
2. Vì sao tạo một exclusive queue **mỗi request** có thể tốn metadata hơn gửi reply?
3. Điểm khác nhau giữa một reply queue tái sử dụng theo client và Direct Reply-To là gì?
4. `amq.rabbitmq.reply-to` có phải một queue thật có thể declare/durable không?
5. RabbitMQ 4.4 mô tả `rabbit_volatile_queue` bằng những đặc tính nào?
6. “Direct” có nghĩa responder nối TCP trực tiếp với requester không?
7. Khi publish request, requester đặt giá trị nào vào `replyTo`?
8. Vì sao responder thấy `amq.rabbitmq.reply-to.<opaque-suffix>` thay vì chỉ tên pseudo-queue?
9. Responder phải publish reply qua exchange nào và routing key nào trong AMQP 0-9-1?
10. Direct Reply-To reply đi qua consumer ACK mode nào?
11. Vì sao `basicAck` một reply Direct Reply-To không tăng độ tin cậy?
12. Requester phải dùng **cùng channel** cho hai hành động nào?
13. Một AMQP channel được phép có bao nhiêu consumer Direct Reply-To?
14. Vì sao không nên dùng Java Client `Channel` đồng thời từ nhiều threads một cách tùy tiện?
15. Nếu requester disconnect trước khi responder gửi reply, broker có giữ phản hồi đến khi reconnect không?
16. `at-most-once reply` có bảo đảm mỗi operation chỉ thực thi đúng một lần không?
17. Request queue durable và publisher confirms có làm direct reply durable không?
18. Nếu responder đã commit DB nhưng requester timeout, business operation có thể đã thành công không?
19. RabbitMQ 4.4 xử lý responder `mandatory=true` với Direct Reply-To token như thế nào?
20. Vì sao không có `basic.return` ở reply không chứng minh caller đã nhận response?
21. Publisher confirm ACK trên reply path có tương đương client nhận/decode reply không?
22. Trường hợp nào bạn nên tránh Direct Reply-To ngay từ bước thiết kế?
23. Vì sao RabbitMQ khuyến nghị tránh Direct Reply-To cho reply throughput lớn tới **cùng một requester**?
24. Vì sao một long-lived classic reply queue có thể hiệu quả gần Direct Reply-To trong một số workload?
25. Khi nào temporary exclusive reply queue thích hợp hơn Direct Reply-To?
26. Temporary exclusive auto-delete queue có bảo đảm reply còn sau disconnect không?
27. Nếu fixed reply queue được hai requester pods dùng chung, reply có thể đến nhầm ai?
28. Spring RabbitTemplate dùng đường reply nào khi broker hỗ trợ Direct Reply-To và bạn không cấu hình reply queue?
29. Spring AMQP sử dụng `DirectReplyToMessageListenerContainer` nhằm giảm overhead gì?
30. `setUseDirectReplyToContainer(false)` có chuyển reply sang durable queue không?
31. `setUseTemporaryReplyQueues(true)` đổi đường reply thế nào?
32. Tại sao không nên thiết lập một `@RabbitListener` trên `amq.rabbitmq.reply-to` khi dùng RabbitTemplate?
33. `RabbitTemplate.convertSendAndReceive` trả gì khi quá `replyTimeout`?
34. Default reply timeout trong tài liệu Spring AMQP là khoảng bao nhiêu?
35. `replyTimeout` có tự cancel DB transaction của responder không?
36. Request TTL có thể tự rollback một request đã được consumer nhận không?
37. Với async RPC trong Spring, `AsyncRabbitTemplate` có giúp reply được buffer/durable hơn không?
38. Vì sao DirectReplyToMessageListenerContainer giữ channel trong suốt một in-flight RPC có thể gây pool exhaustion?
39. Dùng Little's Law, nếu 500 RPC/s và mean response time 2s, có khoảng bao nhiêu in-flight calls?
40. `correlationId` khác `operationId` ở đâu?
41. Khi retry một operation sau timeout, nên giữ field nào ổn định?
42. Vì sao nên tạo correlation ID mới khi retry một request attempt?
43. `setUserCorrelationId(true)` cần cẩn thận điều gì khi nhiều requests cùng lúc?
44. Spring `@RabbitListener` có return value sẽ chọn reply address thế nào khi request có `replyTo`?
45. Responder tự tạo correlation ID reply mới có thể gây hậu quả gì?
46. Tại sao `@SendTo` cố định không cần thiết cho Direct Reply-To khi request đã chứa replyTo hợp lệ?
47. Việc `RabbitTemplate` trả `null` có đủ để kết luận operation thất bại không?
48. Nếu một reply đến sau timeout, Spring có thể gọi hook nào để ghi nhận lỗi?
49. Vì sao `setReplyErrorHandler(...)` không thay thế durable reply queue?
50. Vì sao transaction ghi `processed` marker **trước khi** thực hiện business effect ở transaction khác có thể gây mất nghiệp vụ?
51. Với payment provider ngoài DB, unique operation ID trong DB đã đủ chống double charge chưa?
52. Nếu một client gửi replyTo tùy ý, responder có thể bị lợi dụng theo cách nào?
53. Có thể dùng `correlationId` hoặc replyTo token để xác thực user/tenant không?
54. Direct Reply-To có xuất hiện trong `rabbitmqctl list_queues` và Management queues view không?
55. Những global metrics nào có thể giúp quan sát replies đã deliver/drop theo `rabbit_volatile_queue`?
56. Vì sao global metrics không thể thay thế operation ID reconciliation?
57. Nếu request queue ready tăng mà client timeout, nên điều tra phía nào đầu tiên?
58. Nếu request queue trống và operation DONE nhưng reply timeout, cần xử lý ra sao?
59. Direct Reply-To hỗ trợ AMQP 1.0 có cùng kiểu channel/ACK API như AMQP 0-9-1 không?
60. Điều kiện nào để một test Direct Reply-To đạt **PASS**, và khi nào phải ghi **INCONCLUSIVE**?

## 39. Tài liệu tham khảo chính thức

- [RabbitMQ — Direct Reply-To](https://www.rabbitmq.com/docs/direct-reply-to): kiến trúc, động lực, giới hạn, `rabbit_volatile_queue`, metric counters và các yêu cầu AMQP 0-9-1/AMQP 1.0.
- [RabbitMQ — Direct Reply-To, AMQP 0.9.1](https://www.rabbitmq.com/docs/direct-reply-to#usage-in-amqp-091): `basic.consume` autoAck, same channel/connection, pseudo target rewrite và default exchange.
- [RabbitMQ — Direct Reply-To Caveats](https://www.rabbitmq.com/docs/direct-reply-to#amqp-091-caveats-and-limitations): at-most-once/no buffer, `mandatory` behavior và một consumer per channel.
- [RabbitMQ — RPC Tutorial 6 (Java)](https://www.rabbitmq.com/tutorials/tutorial-six-java): request/reply cơ bản, replyTo, correlation ID, client duplicate reply handling và server restart race.
- [RabbitMQ — AMQP 0-9-1 Model Explained](https://www.rabbitmq.com/tutorials/amqp-concepts): exchange, queue, binding, delivery model và properties.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): scope ACK/NACK, consumer delivery tags, publisher confirm và giới hạn bảo đảm.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): connection failure, request retry, duplicate delivery và idempotency.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): durable/exclusive/auto-delete queues, buffer và queue lifecycle.
- [RabbitMQ — Classic Queues](https://www.rabbitmq.com/docs/classic-queues): khả năng và tradeoffs classic reply queue.
- [RabbitMQ — Virtual Hosts](https://www.rabbitmq.com/docs/vhosts): isolation/permissions và topology scope.
- [RabbitMQ — Access Control](https://www.rabbitmq.com/docs/access-control): quyền `configure/write/read`, principal và authz.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): Management/Prometheus metrics, global vs queue-level, memory/network alarms.
- [RabbitMQ Java Client — API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): connections/channels, thread safety, automatic recovery và publisher/consumer code.
- [Spring AMQP — Request/Reply Messaging](https://docs.spring.io/spring-amqp/reference/amqp/request-reply.html): `RabbitTemplate`, DirectReplyToMessageListenerContainer, reply timeouts, temporary/fixed queues, correlation và error handler.
- [Spring AMQP — RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): convert/send/receive, message conversion, publisher returns/confirm integration.
- [Spring AMQP — Reply Management](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/reply.html): `@RabbitListener` return value, replyTo, `@SendTo` và reply correlation.
- [Spring AMQP — Asynchronous Listener Return Types](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-returns.html): async ACK/NACK/completion semantics.
- [Spring AMQP — Listener Container Attributes](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): request consumer ACK/prefetch/retry, khác direct reply noAck.
- [Spring Boot — AMQP Integration](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): RabbitMQ auto-configuration và RabbitTemplate/Listener support.
- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/): `spring.rabbitmq.template.reply-timeout`, connection, publisher returns và AMQP 0-9-1 properties.
- [Testcontainers — RabbitMQ](https://java.testcontainers.org/modules/rabbitmq/): RabbitMQ ephemeral broker cho integration tests.
- [PostgreSQL — Transactions](https://www.postgresql.org/docs/current/tutorial-transactions.html): atomic business effect và operation ledger.

**Lưu ý phiên bản:** RabbitMQ 4.4 và tài liệu Spring AMQP 4.2 là cơ sở của các behavior trình bày ở đây; các release cũ có thể mô tả `mandatory` khác hoặc dùng client reply container API khác. Trong design review và bug report, luôn ghi **exact RabbitMQ broker patch version, Java Client/Spring AMQP version, protocol và network scenario**. Khi test liên quan tới mất reply, không suy semantics từ tài liệu của phiên bản không đang chạy.

## 40. Ghi nhớ

**Direct Reply-To là cơ chế trả kết quả không qua reply queue thông thường.** Request vẫn có thể đi vào request queue durable; requester AMQP 0-9-1 consume `amq.rabbitmq.reply-to` với `autoAck=true` và publish request **trên cùng channel**, broker rewrite replyTo thành token riêng. Responder publish qua default exchange tới token đó; broker chuyển reply trực tiếp giữa channels, không tạo queue metadata hoặc reply buffer.

**Ít tài nguyên metadata hơn đồng nghĩa chấp nhận một loại mất dữ liệu riêng.** Direct Reply-To là **non-durable, zero-buffer, at-most-once**: nếu requester rời đi, chậm nhận hoặc network hỏng, reply có thể mất. RabbitMQ 4.4 không bảo đảm `mandatory=true` trả lại một reply khi requester biến mất; publisher confirm của responder cũng không chứng minh requester đã đọc. Không tìm pseudo-queue trong `list_queues` hoặc cấu hình DLX cho nó.

**Timeout là UNKNOWN, không phải business failure.** Request có thể đã được responder xử lý/commit trước khi reply bị mất. Với RPC có side effect, dùng **operation ID ổn định, idempotent responder, durable result store và status query/reconciliation**. Correlation ID chỉ ghép từng response với pending call, không thay thế business idempotency. Spring `RabbitTemplate` có thể tự dùng Direct Reply-To và trả `null` khi quá `replyTimeout`; điều đó phải được phân loại đúng.

**Chọn reply path theo yêu cầu thay vì theo tên công nghệ.** Direct Reply-To phù hợp nhiều RPC ngắn, mất reply được chấp nhận và caller retry/query status an toàn. Nếu reply phải buffer, survive disconnect hoặc một requester nhận reply với throughput lớn, dùng **reply queue thật** với durability, publisher confirms, consumer ACK, routing ownership, correlation persistence và queue retention phù hợp.

Chỉ coi thiết kế RPC trên RabbitMQ là **đúng** khi có đủ bằng chứng rằng request đến đúng queue, operation thực hiện đúng một lần về mặt nghiệp vụ, timeout/late reply không gây hiệu ứng phụ trùng và data safety của reply path phù hợp SLO/RPO được công bố. Việc một lời gọi `convertSendAndReceive` trả về thành công trong happy path **không chứng minh hệ thống sẽ khôi phục đúng khi mất kết nối**.
