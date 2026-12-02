# Độ bền exchange khác độ bền queue và body như thế nào?

Khi xây dựng hệ thống nhắn tin bất đồng bộ với RabbitMQ, lập trình viên thường nhìn thấy cùng một từ **`durable`** ở exchange, queue và thuật ngữ **persistent message** rồi cho rằng chỉ cần bật một cờ là message không thể mất. Thực tế, đây là **ba lớp bảo đảm khác nhau**:

1. **Durable exchange**: định nghĩa **exchange** được lưu để có thể tồn tại sau lần khởi động lại broker. Exchange là nơi **định tuyến** message, không phải kho giữ các message đang chờ xử lý.
2. **Durable queue**: **định nghĩa và sự tồn tại của queue** được duy trì qua broker restart theo cơ chế của loại queue, nhưng không đồng nghĩa mọi message bên trong queue đều đã được lưu bền vững.
3. **Persistent message**: thuộc tính delivery mode của **message** yêu cầu broker xử lý message như dữ liệu cần lưu bền vững khi được route vào queue có khả năng lưu bền vững. Nó không làm một exchange hay queue transient tự trở thành durable.

Ba lựa chọn phối hợp với **bindings, loại queue, publisher confirms, consumer acknowledgements, TTL/retention và khả năng chịu lỗi của cluster** để hình thành bảo đảm giao nhận thực tế. Bài thuộc chương **Bảo đảm giao nhận** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`, bám sát kiến trúc exchange–queue–binding–routing và ví dụ Java client/Spring AMQP.

> **Ghi nhớ nhanh:** Exchange durable giữ **đường định tuyến**, queue durable giữ **cấu trúc hàng đợi**, message persistent phục vụ **lưu trữ nội dung message**. **Không cờ nào trong ba cờ tự chứng minh consumer đã xử lý thành công**, và không cờ nào thay thế publisher confirms hay xử lý lỗi.

## 1. Định tuyến và lưu trữ là hai nhiệm vụ khác nhau

```mermaid
flowchart LR
    P["Publisher<br/>basic.publish"] --> X["Exchange orders.events<br/>durable=true"]
    X -->|"Binding: order.paid"| Q["Queue billing.jobs<br/>durable=true"]
    X -->|"Binding: order.#"| A["Queue audit.jobs<br/>durable=true"]
    Q --> B["Billing consumer"]
    A --> C["Audit consumer"]
```

Publisher gửi một message, ví dụ có routing key `order.paid`, **tới exchange**. Exchange kiểm tra các binding để tìm **queue đích**. Khi hai queue có tuyến khớp, mỗi queue nhận **một bản sao của lần publish** và có backlog, consumer, ACK/retry độc lập.

### Exchange làm gì?

Exchange quyết định **đưa message tới đâu**. Với AMQP 0-9-1, exchange loại `direct`, `topic`, `fanout`, `headers` có quy tắc routing khác nhau. Exchange **thông thường không chứa một danh sách message đang chờ consumer** như queue. Vì vậy, khi thấy `exchangeDeclare(..., durable=true)`, phải hiểu đây là thuộc tính **vòng đời của exchange**, không phải lệnh “lưu mọi body message được publish qua đây vào disk”.

### Queue làm gì?

Queue là thực thể nhận message được route, lưu và phân phối delivery cho consumer theo khả năng/type của queue. Khi khai báo `durable=true`, ứng dụng yêu cầu **queue tồn tại qua broker restart**. Tuy nhiên, những message bên trong có thể:

- Được publish với delivery mode **non-persistent**.
- Hết TTL, chịu giới hạn chiều dài hoặc chính sách overflow.
- Đã được ACK và loại khỏi queue.
- Bị reject/dead-letter hoặc queue bị xóa trong quá trình vận hành.
- Chịu ảnh hưởng loại queue, số node, replication và sự cố hạ tầng.

Durable queue **không có nghĩa backlog bất biến**.

### Body là gì?

Trong một lần `basic.publish`, message gồm **body** (payload bytes) và các **properties**, chẳng hạn `deliveryMode`, `contentType`, `messageId`, `correlationId`, headers, expiration. Thuộc tính **persistence là metadata của message**, **không phải kiểu dữ liệu bên trong body**:

```text
Message:
  properties:
    deliveryMode: 2   # persistent
    contentType: application/json
    messageId: evt-42
  body:
    {"eventId":"evt-42","orderId":"ord-123","type":"ORDER_PAID"}
```

Không có trường `durable` riêng bên trong JSON body mà RabbitMQ tự diễn giải thành cơ chế lưu bền vững. Nội dung có key `"durable": true` cũng **không** thay đổi delivery mode; broker chỉ dựa vào metadata/giao thức và cấu hình tài nguyên.

## 2. Bảng phân biệt ba loại độ bền

| Tiêu chí | Durable exchange | Durable queue | Persistent message/body |
| --- | --- | --- | --- |
| Đối tượng | Định nghĩa **exchange** | Định nghĩa **queue** | Message gồm body và properties |
| Khai báo tại | `exchangeDeclare(..., durable=true)` | `queueDeclare(..., durable=true, ...)` | AMQP `deliveryMode=2` |
| Mục đích chính | Exchange vẫn có thể dùng để routing sau restart | Queue vẫn tồn tại sau restart | Message đã được route có thể được lưu/khôi phục theo cơ chế queue |
| Có giữ message đang chờ không? | **Không**, exchange không phải queue | Queue có trách nhiệm giữ, nhưng durability riêng chưa bảo đảm body | Thuộc tính của message cần kết hợp queue và confirms |
| Có quyết định routing key không? | Exchange **type** + binding quyết định routing, không phải cờ durable | Không | Không; delivery mode không làm đổi binding |
| Liên quan publisher confirms? | Cần kiểm broker có chấp nhận publish không | Queue đích ảnh hưởng điều kiện xác nhận | Persistence ảnh hưởng thời điểm/độ bền confirm theo loại queue |
| Có chứng minh consumer hoàn tất? | Không | Không | Không |
| Phụ thuộc thêm | Exchange type, bindings, vhost, policies | Queue type, TTL, queue deletion, replication | Queue đích, confirms, TTL, retention, khả năng chịu lỗi |

**Đặc biệt:** `durable=true` **không đồng nghĩa** `exclusive=false`, `autoDelete=false`, hay `persistent=true` cho message. Đây là những thuộc tính khác nhau, dù một thiết kế queue production thường chọn phối hợp chúng theo một cấu hình phù hợp.

## 3. Durable exchange: giữ metadata định tuyến, không lưu backlog

Ví dụ khai báo:

```java
channel.exchangeDeclare(
        "orders.events",
        com.rabbitmq.client.BuiltinExchangeType.TOPIC,
        true,   // durable exchange
        false,  // autoDelete
        null);
```

Sau khi broker restart đúng quy trình, exchange durable dự kiến được phục hồi để tiếp tục định tuyến **những message publish mới**. Thông tin của exchange gồm tên, type, durable flag, auto-delete, internal và arguments tùy trường hợp.

### 3.1. Exchange transient

Với exchange `durable=false`, định nghĩa exchange **không có bảo đảm sống qua broker restart**. Sau restart, publisher có thể gặp lỗi nếu vẫn gửi vào tên exchange không còn tồn tại. Vì thế:

- Không dùng transient exchange cho topology production đòi hỏi hoạt động ổn định sau restart nếu không có cơ chế khai báo lại rõ ràng.
- Không tự động coi “publisher reconnect thành công” là “mọi exchange và binding được phục hồi đúng”.
- Nếu auto-declaration/recovery được dùng, phải kiểm tra **ai quản lý topology**, lúc nào khai báo lại và các publisher có thể gửi trước khi topology sẵn sàng hay không.

### 3.2. Exchange durable không làm message unroutable được lưu

Giả sử:

```text
Exchange: orders.events   type=topic, durable=true
Queue:    billing.jobs    durable=true
Binding:  order.paid

Publisher gửi routingKey=order.unknown
```

Nếu không có queue nào khác có binding khớp và không có alternate exchange áp dụng, message có thể **không vào bất kỳ queue nào**. Dù exchange durable và message persistent, RabbitMQ **không tự giữ body trong exchange để đợi binding tương lai**.

Với `mandatory=true`, RabbitMQ có thể trả **`basic.return`** khi message không route tới queue. Một **publisher confirm ACK** vẫn có thể đi kèm tình huống unroutable; cần xem cả return và confirm, không chỉ ACK.

### 3.3. Binding có được giữ sau restart không?

Binding cũng là một phần của **topology**. Trong cấu hình thông thường, **binding giữa exchange durable và queue durable** có thể được duy trì cùng topology bền vững; nhưng cần tránh giả định binding sẽ vẫn tồn tại nếu exchange/queue ở hai đầu là transient, auto-delete, exclusive hoặc bị xóa.

Không có một cờ `deliveryMode` nào trên message có thể **bảo vệ binding** khỏi bị thay đổi. Khi dùng Infrastructure as Code hoặc `RabbitAdmin`, hãy kiểm tra **exchange + queue + binding**, không chỉ hai entity đầu mút.

### 3.4. Default exchange và alternate exchange

**Default exchange** có tên `""`, là direct exchange đặc biệt của RabbitMQ với cơ chế binding tự động cho tên queue. Đây là một thành phần broker định nghĩa sẵn, không giống exchange do ứng dụng tùy ý xóa/tạo. Khi publish tới default exchange, `routingKey` thường là **tên queue**; việc tồn tại của queue và persistence của message vẫn quyết định chuyện dữ liệu được giữ.

**Alternate exchange (AE)** có thể định tuyến message không được exchange chính route tới queue đích thay vì để message unroutable. AE **cũng cần topology đúng**, và message có thể mất nếu cuối cùng không có nơi nhận. AE không biến một exchange durable thành kho lưu mọi message.

## 4. Durable queue: queue sống qua restart nhưng message có thể không

Khai báo classic queue thường gặp:

```java
channel.queueDeclare(
        "billing.jobs",
        true,   // durable queue
        false,  // exclusive
        false,  // autoDelete
        null);
```

**Ý nghĩa:** broker giữ định nghĩa queue qua restart theo đặc tính loại queue. Nó không nói rằng **mọi message mới publish đều persistent**. Nếu publisher gửi message transient vào queue durable, message có thể không được phục hồi sau broker restart.

### 4.1. Queue transient

```java
channel.queueDeclare("lab.temporary", false, false, false, null);
```

Queue `durable=false` thường không sống qua broker restart. Nếu publish **persistent message** (`deliveryMode=2`) vào queue này, message **không biến queue trở thành durable**. Khi queue biến mất trong restart, những message mà nó lưu cũng không còn ở queue đó.

### 4.2. Durable không phải replicated

Một **classic queue durable** không tự nhân bản dữ liệu qua nhiều RabbitMQ nodes chỉ vì broker chạy thành **cluster**. Nếu queue chỉ có một bản dữ liệu trên một node, sự cố mất node/disk lưu dữ liệu đó có thể khiến queue không phục hồi như người dùng kỳ vọng. Phải phân biệt:

- **Durability:** khả năng tồn tại qua restart theo hợp đồng tài nguyên.
- **Replication/high availability:** nhiều bản sao có khả năng chống một số sự cố node.
- **Acknowledgement:** broker/consumer xác nhận các mốc publish và delivery.

Khi cần khả năng chịu lỗi node tốt hơn, cân nhắc **quorum queue** và thiết lập đủ members/quorum. Quorum queue cũng cần publisher confirms, consumer ACK, giám sát và bảo vệ dữ liệu ở tầng nghiệp vụ.

### 4.3. Auto-delete, exclusive và TTL là các quy tắc vòng đời khác

| Cờ/cơ chế | Tác động | Có tương đương `durable`? |
| --- | --- | --- |
| `durable=true` | Giữ định nghĩa queue qua restart | Là cờ độ bền queue |
| `exclusive=true` | Queue gắn với connection khai báo, được xóa khi connection đó chấm dứt | **Không**, thường dành cho queue tạm |
| `autoDelete=true` | Queue được broker xóa sau khi consumer cuối cùng hủy **sau khi từng có consumer** | **Không** |
| `x-expires` | Queue có thể bị xóa sau thời gian không được dùng theo semantics queue expiration | **Không** |
| Message TTL | Message bị hết hạn theo thời gian cấu hình | **Không** |
| Max-length/overflow | Giới hạn số message/bytes, có thể drop/dead-letter/reject tùy policy | **Không** |

Một queue có `durable=true` vẫn có thể bị **xóa thủ công**, hoặc bị tác động bởi expiration/retention phù hợp; durability không khóa chặt queue chống mọi thay đổi topology.

## 5. Persistent message: delivery mode quyết định cách lưu body

AMQP 0-9-1 có thuộc tính **`deliveryMode`** cho message:

```text
deliveryMode = 1  → non-persistent / transient
deliveryMode = 2  → persistent
```

Trong RabbitMQ Java client, có thể dùng:

```java
import com.rabbitmq.client.MessageProperties;

channel.basicPublish(
        "orders.events",
        "order.paid",
        true, // mandatory: phát hiện hoàn toàn không route được
        MessageProperties.PERSISTENT_TEXT_PLAIN,
        bodyBytes);
```

`MessageProperties.PERSISTENT_TEXT_PLAIN` đặt delivery mode `2` và content type phù hợp với văn bản. Với JSON, nên khai báo properties riêng:

```java
import com.rabbitmq.client.AMQP;
import java.nio.charset.StandardCharsets;

AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
        .deliveryMode(2) // persistent
        .contentType("application/json")
        .contentEncoding("utf-8")
        .messageId(eventId)
        .build();

channel.basicPublish(
        "orders.events",
        "order.paid",
        true,
        props,
        jsonBody.getBytes(StandardCharsets.UTF_8));
```

`eventId` và `jsonBody` là dữ liệu nghiệp vụ do ứng dụng tạo. Nếu body là **JSON được encode UTF-8** hoặc một binary payload khác, điều đó **không quyết định persistence**; chỉ các properties/queue liên quan mới ảnh hưởng cơ chế này.

### Message persistent có được đảm bảo không mất tuyệt đối?

**Không.** Persistence phải được xem cùng:

- **Queue đích phù hợp**, thường durable queue (classic) hoặc quorum queue.
- **Publisher confirm** để publisher biết broker đã xác nhận publish theo semantics tương ứng.
- **Loại queue/cluster:** một classic queue single-node không tương đương quorum replication.
- **TTL, overflow, deletion, DLX, policies:** message có thể rời queue theo hợp đồng.
- **Consumer acknowledgement:** message có thể bị ACK trước khi nghiệp vụ hoàn thành.
- **Lỗi hạ tầng ngoài giả định** như mất dữ liệu vật lý, sai cấu hình, xóa nhầm tài nguyên.

Đừng biến `deliveryMode=2` thành lời cam kết **exactly-once processing**, **lưu body mãi mãi** hoặc **có thể khôi phục mọi message từng gửi**. Nếu cần lịch sử có thể replay, phải có nguồn dữ liệu/retention tương ứng, ví dụ database outbox hoặc stream có chính sách lưu giữ phù hợp.

## 6. Ma trận cấu hình: bật cờ nào thì điều gì tồn tại?

Để phân tích, giả sử broker đang dùng **classic queue**, không có TTL, queue auto-delete, max-length, xóa thủ công, alternate exchange hay sự cố disk vật lý. Publisher gửi **một lần**, routing key khớp đúng binding, và chưa có consumer ACK. Bảng sau mô tả khả năng dữ liệu còn sau một **broker restart**; chỉ là cách suy luận từ cấu hình, không phải thay thế kiểm thử hoặc publisher confirm.

| Exchange `durable` | Queue `durable` | Message `deliveryMode` | Exchange sau restart | Queue sau restart | Body đang chờ sau restart |
| :---: | :---: | :---: | --- | --- | --- |
| `false` | `false` | `1` (transient) | Không được bảo đảm | Không được bảo đảm | **Không được bảo đảm** |
| `false` | `false` | `2` (persistent) | Không được bảo đảm | Không được bảo đảm | **Không được bảo đảm** |
| `false` | `true` | `1` (transient) | Không được bảo đảm | Dự kiến có | **Không được bảo đảm** |
| `false` | `true` | `2` (persistent) | Không được bảo đảm | Dự kiến có | Có thể được lưu theo queue, nhưng **topology định tuyến thiếu** |
| `true` | `false` | `1` (transient) | Dự kiến có | Không được bảo đảm | **Không được bảo đảm** |
| `true` | `false` | `2` (persistent) | Dự kiến có | Không được bảo đảm | **Không được bảo đảm** |
| `true` | `true` | `1` (transient) | Dự kiến có | Dự kiến có | **Không được bảo đảm** |
| `true` | `true` | `2` (persistent) | Dự kiến có | Dự kiến có | **Mục tiêu cấu hình lưu bền vững**; cần publisher confirm và điều kiện vận hành phù hợp |

**Cách đọc đúng:**

- Các hàng có exchange transient nhưng queue durable **không phải một khuyến nghị triển khai**. Đây là cấu hình không nhất quán về tính bền vững của topology; các binding liên quan có thể không được phục hồi theo mong đợi. Việc message cũ còn trong queue (nếu được lưu) cũng **không tự khôi phục exchange nguồn** để nhận message mới.
- Dòng cuối là cấu hình **thường gặp** cho classic queue cần vượt qua broker restart, nhưng không bảo vệ khỏi **queue deletion, TTL, overflow, mất disk hoặc ACK quá sớm**.
- **Quorum queue có semantics durability/replication riêng**; không dùng ma trận classic queue như một mô hình chi tiết cho mọi queue type.
- Bảng không nói rằng message sẽ chắc chắn nằm ở queue: publisher có thể gửi vào exchange với routing key **không khớp**. Đó là một điều kiện độc lập.

### Không nhân ba các cờ thành một tính năng duy nhất

```mermaid
flowchart TD
    P["Publisher: body + deliveryMode=2"] --> X{"Exchange tồn tại<br/>và routing hợp lệ?"}
    X -->|Không| U["Không vào queue mong muốn<br/>Return/AE tùy topology"]
    X -->|Có| Q{"Queue đích<br/>có tồn tại?"}
    Q -->|Không| U
    Q -->|Có| D{"Queue có cơ chế lưu<br/>theo yêu cầu?"}
    D -->|Không| R["Không có bảo đảm phục hồi body<br/>qua restart"]
    D -->|Có| CF["Chờ publisher confirm<br/>theo semantics queue"]
    CF --> C["Consumer xử lý / ACK riêng"]
```

Exchange và queue đã durable **không có nghĩa** publisher có thể bỏ qua việc kiểm định **binding**. Ngược lại, message đã persistent cũng không có nghĩa mọi consumer nhận được bản sao nếu topology thiếu queue cần thiết.

## 7. Publisher confirms nối từ việc gửi đến việc broker nhận

Trong RabbitMQ Java client, việc `basicPublish()` trả về **không** đồng nghĩa broker đã lưu message thành công. Cần bật publisher confirms:

```java
channel.confirmSelect();

channel.basicPublish(
        "orders.events",
        "order.paid",
        true, // mandatory
        persistentProperties,
        jsonBodyBytes);

channel.waitForConfirmsOrDie(10_000);
```

`persistentProperties` ở đây cần có `deliveryMode=2`; `jsonBodyBytes` là payload đã encode. `waitForConfirmsOrDie` chờ kết quả xác nhận của các publish trong phạm vi lệnh chờ trên **channel publisher**. Trong hệ thống nhiều publish bất đồng bộ, nên dùng confirm listener/sequence hoặc API future/callback phù hợp.

### Ba trường hợp cần tách

| Kết quả publisher quan sát | Điều có thể kết luận | Không được kết luận |
| --- | --- | --- |
| **Confirm ACK** và không có return ngoài ý muốn | Broker đã xác nhận publish theo queue đích thực tế | Mọi consumer xử lý xong; dữ liệu chắc chắn tồn tại vĩnh viễn |
| **Confirm NACK** | Broker không xác nhận publish thành công | Chắc chắn mọi nơi đều chưa nhận; chắc chắn nghiệp vụ thất bại |
| **Timeout hoặc mất connection** | Kết quả **không rõ** từ phía publisher | Chắc chắn message chưa đến broker |

Publisher confirm thường được gửi theo mức đảm bảo của queue thực sự nhận message. Với classic durable queue và persistent message, broker cần đáp ứng semantics lưu bền vững tương ứng trước khi xác nhận; với quorum queue, cơ chế xác nhận liên quan tới replication/commit theo quorum. **Thời gian confirm có thể tăng** do disk I/O, thiếu quorum hoặc resource alarm.

### `mandatory=true` và `basic.return` còn là một chiều khác

Ví dụ exchange `orders.events` durable, queue `billing.jobs` durable, publisher gửi persistent message với routing key `order.paid`. Nếu **binding bị xóa**, message có thể không đến queue, mặc dù broker vẫn **confirm ACK** cho việc xử lý publish.

- **`mandatory=false`**: message không route có thể bị loại bỏ mà publisher vẫn nhận confirm ACK.
- **`mandatory=true`**: broker có thể gửi **`basic.return` trước confirm** khi message hoàn toàn không có tuyến theo ngữ nghĩa routing/AE.
- **Đã route tới Billing nhưng thiếu Audit**: publisher không nhất thiết nhận return. Cần **routing contract test** để phát hiện một queue bắt buộc bị thiếu.

**Publisher confirms không kiểm tra mọi queue nghiệp vụ đã nhận**, càng không chứng minh consumer đã ACK. Nên kiểm tra cả topology dự kiến, returned messages và confirm outcome.

## 8. Consumer acknowledgements là một tầng hoàn toàn khác

Sau khi queue giữ một message, RabbitMQ phát delivery tới consumer. Nếu dùng **manual consumer acknowledgement**, handler xử lý rồi gọi:

```java
long tag = delivery.getEnvelope().getDeliveryTag();

processIdempotently(delivery.getBody());

channel.basicAck(tag, false);
```

`deliveryTag` chỉ hợp lệ trên **channel nhận delivery**. Nó **không phải** publisher sequence number hay `messageId`. Nếu channel mất trước ACK, message chưa được xác nhận có thể được **requeue/redeliver**, nếu queue và message vẫn tồn tại. Để tránh hiệu ứng nghiệp vụ bị lặp, consumer cần idempotency theo `eventId`/business key.

### Đặt ACK trước commit DB nguy hiểm như thế nào?

```mermaid
sequenceDiagram
    participant Q as RabbitMQ queue
    participant C as Consumer
    participant DB as Database
    Q->>C: Delivery evt-42
    C->>Q: basic.ack ngay khi nhận
    C->>DB: Bắt đầu tạo hóa đơn
    Note over C,DB: JVM crash trước khi DB commit
    Note over Q: Broker đã coi delivery hoàn tất
    Note over DB: Hóa đơn chưa được tạo
```

Durable exchange + durable queue + persistent message **không cứu được lỗi ACK quá sớm**. Broker đã có quyền loại delivery khỏi queue vì consumer đã xác nhận.

### Commit DB trước ACK cũng cần idempotency

```text
Consumer nhận evt-42
    ↓
DB commit thành công
    ↓
Channel mất trước khi broker nhận basic.ack
    ↓
Broker có thể redeliver evt-42
    ↓
Consumer mới dùng eventId để nhận ra đã xử lý, không tạo hóa đơn lần hai
```

Độ bền broker giúp message có thể được giao lại sau sự cố phù hợp; **tính đúng nghiệp vụ** phải được bảo vệ bằng transaction/idempotency và quy tắc ACK. Không gọi đây là exactly-once end-to-end chỉ vì ba lớp persistence được bật.

## 9. Classic queue và quorum queue khác nhau ở đâu?

RabbitMQ có nhiều loại queue. **Classic queue** và **quorum queue** có cơ chế lưu trữ/replication và điều kiện hoạt động khác nhau.

| Tiêu chí | Classic queue | Quorum queue |
| --- | --- | --- |
| Đặc tính chính | Queue thông dụng, có thể durable hoặc transient theo cấu hình hỗ trợ | Queue replicated dựa trên Raft, phục vụ khả năng chịu lỗi theo quorum |
| Độ bền định nghĩa | `durable=true` cho queue cần sống qua restart | **Durable**; không dùng quorum queue làm exclusive/auto-delete queue tạm |
| Message persistence | Với classic, phân biệt persistent và non-persistent qua delivery mode | Cơ chế ghi/replication của quorum queue có semantics riêng; không áp dụng máy móc ma trận classic |
| Replication | Durable **không tự đồng nghĩa** nhiều bản sao trên nhiều node | Nhiều members; hoạt động phụ thuộc **quorum majority** |
| Publisher confirm | Cần cho publisher biết broker đã xác nhận publish | Cần; thời điểm xác nhận chịu ràng buộc quorum commit/availability |
| Consumer ACK | Vẫn cần xử lý thành công rồi ACK | Vẫn cần; replication không thay thế xác nhận xử lý |
| Sự cố | Classic single-node có rủi ro khi node/disk chứa dữ liệu mất | Khi thiếu đa số members, queue có thể không đáp ứng việc publish/consume như bình thường |

Không nên hứa “quorum queue không bao giờ mất message”: nó tăng khả năng chịu lỗi **trong giới hạn kiến trúc và cấu hình**, không chống được xóa queue, lỗi operator, mất đồng thời quá nhiều members, dữ liệu bị xóa theo policy hoặc lỗi nghiệp vụ.

### Một cluster ba node không tự nhân ba mọi classic queue

```text
RabbitMQ cluster:
  node A  ← classic durable queue billing.jobs được host ở đây
  node B
  node C

Publisher gửi tới cluster → route đến queue trên A.
```

Nếu node A mất dữ liệu vật lý, **durable flag** không chứng minh node B hay C có bản sao đầy đủ của queue. Với quorum queue, các members tham gia replication theo mô hình khác; phải cấu hình/giám sát đầy đủ quorum và tài nguyên.

### Tại sao message persistent vẫn có thể bị mất khi node chết?

Phải hỏi: **Message đã được broker xác nhận chưa?** **Queue ở node nào?** **Có bản sao khác không?** **Node chỉ restart hay disk bị xóa?** **Quorum còn đa số không?**

Một lỗi mất disk của classic queue single-node khác một **restart bình thường với disk nguyên vẹn**. Không đánh đồng tất cả sự kiện “node down” với cùng mức bảo đảm chỉ từ `durable=true`.

## 10. Java client: khai báo cả exchange, queue, binding và persistent body

Ví dụ sau sử dụng RabbitMQ Java client với một **topology test riêng**. Một message JSON có `deliveryMode=2` được publish vào **durable direct exchange**, định tuyến qua binding tới **durable classic queue**; publisher bật confirms và `mandatory=true`.

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;

public class DurablePublishLab {

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("/durability-lab");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        String exchange = "lab.orders.events";
        String queue = "lab.billing.jobs";
        String routingKey = "order.paid";
        String eventId = UUID.randomUUID().toString();

        try (Connection connection = factory.newConnection("durability-lab-pub");
             Channel channel = connection.createChannel()) {

            // Định nghĩa exchange (metadata) bền vững.
            channel.exchangeDeclare(
                    exchange, BuiltinExchangeType.DIRECT, true);

            // Định nghĩa classic queue bền vững (cùng vhost).
            channel.queueDeclare(
                    queue, true, false, false, null);

            // Binding định tuyến message tới queue mong muốn.
            channel.queueBind(queue, exchange, routingKey);

            // Mỗi publish sử dụng deliveryMode=2 để yêu cầu persistence.
            AMQP.BasicProperties properties =
                    new AMQP.BasicProperties.Builder()
                            .deliveryMode(2)
                            .contentType("application/json")
                            .contentEncoding("utf-8")
                            .messageId(eventId)
                            .build();
            String json = "{\"eventId\":\"" + eventId
                    + "\",\"type\":\"ORDER_PAID\"}";

            var returns = ConcurrentHashMap.<String>newKeySet();
            channel.addReturnListener(
                    (replyCode, replyText, ex, key, props, body) -> {
                        returns.add(props.getMessageId());
                        System.err.println("Returned: " + replyText);
                    });
            channel.confirmSelect();
            channel.basicPublish(
                    exchange,
                    routingKey,
                    true, // mandatory: giúp nhận biết unroutable message
                    properties,
                    json.getBytes(StandardCharsets.UTF_8));

            channel.waitForConfirmsOrDie(10_000);
            if (returns.contains(eventId)) {
                throw new IllegalStateException(
                        "Message was not routed to any queue");
            }
            System.out.println("Broker confirmed eventId=" + eventId);
            System.out.println("Queue to inspect after restart: " + queue);
        }
    }
}
```

**Chuẩn bị:** tạo vhost `/durability-lab` trên RabbitMQ development/test, cấp đúng quyền và cài RabbitMQ Java client phù hợp; không chạy trên vhost production. Để dùng với cấu hình hệ thống thực, cần dùng TLS nếu yêu cầu, secret manager, structured logging và chính sách retry/timeout rõ ràng.

### Phân tích từng dòng quan trọng

| Dòng khái niệm | Đảm bảo cung cấp | Nếu bỏ qua |
| --- | --- | --- |
| `exchangeDeclare(..., true)` | Định nghĩa exchange durable | Exchange do app tạo có thể không còn qua restart nếu transient |
| `queueDeclare(..., true, false, false, null)` | Classic queue durable, không exclusive/auto-delete | Queue transient không được bảo đảm tồn tại sau restart |
| `queueBind(...)` | Đường routing từ exchange tới queue | Persistent message có thể không vào queue khi thiếu binding |
| `.deliveryMode(2)` | Message persistent | Message transient trong classic durable queue không được bảo đảm phục hồi |
| `.messageId(eventId)` | ID ứng dụng để tracing/idempotency | Không làm tăng độ bền; cần tự sinh ID ổn định |
| `mandatory=true` + return callback | Nhận biết trường hợp hoàn toàn không route được | Confirm ACK có thể xảy ra dù không queue nào nhận |
| `confirmSelect` + `waitForConfirmsOrDie` | Publisher quan sát broker confirm | `basicPublish` trả về chưa chắc broker đã xử lý publish |

**Giới hạn của bài lab:** nếu một message có `mandatory` return thì publish không đáp ứng hợp đồng routing dù broker confirm ACK. `waitForConfirmsOrDie` không đợi consumer xử lý và không chứng minh có thể chịu mọi dạng sự cố. Trạng thái `returns` chỉ nằm ở RAM của tiến trình demo; một ứng dụng thực cần ghi trạng thái gửi theo `eventId` vào nguồn bền vững.

### Bài thử biến đổi từng cờ

Tại môi trường test, thử thay đổi **từng tài nguyên có tên mới**, không redeclare cùng tên từ `durable=true` sang `durable=false`, vì một exchange/queue có định nghĩa không tương thích có thể bị broker từ chối với **`406 PRECONDITION_FAILED`**.

```text
Run A:
  exchange=lab.orders.dur.01  durable=true
  queue=lab.billing.dur.01    durable=true
  message deliveryMode=2

Run B:
  exchange=lab.orders.dur.02  durable=true
  queue=lab.billing.tmp.02    durable=false
  message deliveryMode=2

Run C:
  exchange=lab.orders.dur.03  durable=true
  queue=lab.billing.dur.03    durable=true
  message deliveryMode=1
```

Giữ consumer **chưa chạy** để message còn ở queue trước restart; sau đó khởi động lại broker test có kiểm soát, kiểm tra queue/message được phục hồi. Không xóa disk volume/container của lab khi mục tiêu là mô phỏng **restart với dữ liệu còn nguyên**: xóa volume là một loại sự cố khác.

## 11. Consumer Java: ACK sau khi thực hiện nghiệp vụ

Đây là đoạn code **phía nhận**, độc lập với publisher ở mục 10. Trong môi trường test, có thể dùng để kiểm tra message còn trong queue sau restart. Không dùng `basicGet` để đọc queue production có consumer thật.

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import java.nio.charset.StandardCharsets;

public class DurableConsumeLab {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setVirtualHost("/durability-lab");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection("durability-lab-con");
             Channel channel = connection.createChannel()) {
            // Không tự tạo queue khác thuộc tính chỉ để consume.
            channel.queueDeclarePassive("lab.billing.jobs");
            GetResponse response = channel.basicGet("lab.billing.jobs", false);
            if (response == null) {
                System.out.println("No ready message in test queue");
                return;
            }

            long deliveryTag = response.getEnvelope().getDeliveryTag();
            String id = response.getProps().getMessageId();
            String body = new String(
                    response.getBody(), StandardCharsets.UTF_8);
            System.out.println("Received eventId=" + id + " body=" + body);

            // LAB: giả lập một transaction nghiệp vụ thành công.
            // Production: processIdempotently(...) và commit DB trước ACK.
            channel.basicAck(deliveryTag, false);
            System.out.println("ACKed delivery on consuming channel");
        }
    }
}
```

**Ý nghĩa:** `basicAck` chỉ xác nhận **delivery** với đúng tag trên đúng channel. Dù queue và message đều durable/persistent, consumer ACK trước khi hoàn thành nghiệp vụ vẫn có thể làm mất cơ hội redelivery. Ví dụ này chỉ in log để học cơ chế, **không phải** một handler idempotent production.

Khi thử để message tồn tại qua broker restart, **đừng chạy đoạn consume trước restart** vì nó sẽ ACK và loại message. Chạy `DurableConsumeLab` **sau** khi broker test đã trở lại; nếu message không còn thì xem cấu hình, confirm, TTL và môi trường trước khi quy nguyên nhân.

## 12. Spring AMQP: định nghĩa topology và message persistence

Trong Spring Boot/Spring AMQP, exchange/queue/binding thường được mô tả bằng Spring beans và khai báo qua `RabbitAdmin` khi cấu hình cho phép. Những bean này vẫn đại diện **các tài nguyên broker**, không thay thế việc quản lý persistence của message.

### 12.1. Cấu hình durable exchange và queue

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class BillingTopologyConfig {
    @Bean
    DirectExchange billingExchange() {
        return new DirectExchange("orders.events", true, false);
    }

    @Bean
    Queue billingQueue() {
        return QueueBuilder.durable("billing.jobs").build();
    }

    @Bean
    Binding billingBinding(
            Queue billingQueue,
            DirectExchange billingExchange) {
        return BindingBuilder.bind(billingQueue)
                .to(billingExchange)
                .with("order.paid");
    }
}
```

Mã trên minh họa một **direct exchange**. Nó khai báo **exchange và queue durable** cùng binding, nhưng **không tự bảo đảm publisher gửi persistent message** nếu một client khác phát với `deliveryMode=1`. Khi sử dụng Spring AMQP, phải kiểm tra `RabbitAdmin` đang dùng đúng `ConnectionFactory`, vhost, quyền và thời điểm khai báo.

### 12.2. Đặt delivery mode rõ ràng khi publish

```java
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class DurableBillingPublisher {
    private final RabbitTemplate rabbitTemplate;

    public DurableBillingPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public CorrelationData sendOrderPaid(String eventId, Object event) {
        CorrelationData correlation = new CorrelationData(eventId);
        rabbitTemplate.convertAndSend(
                "orders.events",
                "order.paid",
                event,
                message -> {
                    message.getMessageProperties()
                            .setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                    message.getMessageProperties().setMessageId(eventId);
                    return message;
                },
                correlation);
        return correlation; // Future/callback mới xác nhận publish.
    }
}
```

Đây là **mẫu publisher**, chưa phải triển khai outbox hoặc wait/retry hoàn chỉnh. Nó yêu cầu cấu hình `publisher-confirm-type=correlated`, xử lý confirm/return, message converter hợp lệ và `eventId` có nguồn bền vững. Mặc dù một số converter mặc định sử dụng persistent mode, **việc đặt rõ** mode khi hợp đồng yêu cầu persistence giúp tránh phụ thuộc mặc định hoặc processor khác vô tình thay đổi property.

### 12.3. Cấu hình confirms và returns

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Thuộc tính và cách hoạt động phải được xác nhận với phiên bản Spring Boot/Spring AMQP và `ConnectionFactory` thực tế. `CorrelationData.getFuture()` hoặc callback tương ứng báo **publisher confirm**, không báo consumer đã xử lý thành công.

Ví dụ logic phản hồi:

```java
CorrelationData correlation = publisher.sendOrderPaid(eventId, event);

correlation.getFuture().whenComplete((confirm, error) -> {
    if (error != null || confirm == null) {
        markUnknown(eventId);           // Không rõ broker đã nhận chưa.
    } else if (!confirm.isAck()) {
        markNeedsRetry(eventId);        // Broker không xác nhận thành công.
    } else if (correlation.getReturned() != null) {
        markRoutingFailed(eventId);     // Confirm ACK nhưng không route được.
    } else {
        markBrokerConfirmed(eventId);   // Chưa phải BUSINESS_COMPLETED.
    }
});
```

`publisher`, `eventId`, `event` và các phương thức `mark...` là thành phần nghiệp vụ cần tự cài đặt. **Callback ghi DB có thể lỗi**, nên phải có cơ chế outbox/reconciliation; không nên xóa trạng thái pending trong RAM rồi tin rằng hệ thống đã commit kết quả.

### 12.4. Phía Spring consumer

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingListener {
    private final BillingService service;

    public BillingListener(BillingService service) {
        this.service = service;
    }

    @RabbitListener(queues = "billing.jobs")
    public void onOrderPaid(OrderPaidEvent event) {
        // Thực hiện transaction và dedupe eventId.
        service.createInvoiceOnce(event.eventId(), event.orderId());
        // Với Spring AcknowledgeMode.AUTO, container ACK sau khi
        // listener hoàn tất bình thường.
    }
}
```

`OrderPaidEvent`, `BillingService` là kiểu nghiệp vụ cần định nghĩa; giả định message converter và `AcknowledgeMode.AUTO` phù hợp. **Spring AUTO khác AMQP `autoAck=true`**: container ACK sau handler thành công; không gọi `channel.basicAck` thủ công nếu vẫn dùng container AUTO.

Một publish confirmed có thể đang chờ Billing xử lý trong backlog rất lâu. Nếu API cần biết `invoiceStatus=CREATED`, phải nhận **completion event hoặc đọc business database** thay vì coi `CorrelationData` ACK là kết quả hóa đơn.

## 13. Tại sao ba lớp độ bền chưa tạo ra exactly-once?

Giả sử `orders-api` đã ghi trạng thái `PAID` vào database, sau đó publish `order.paid` lên một durable exchange có binding đến một durable queue, message persistent và publisher confirms đều bật. Hệ thống vẫn có hai **cửa sổ lỗi không được giải quyết chỉ bằng RabbitMQ**.

### 13.1. DB commit xong nhưng publisher chưa kịp gửi

```mermaid
sequenceDiagram
    participant API as Orders API
    participant DB as Orders DB
    participant MQ as RabbitMQ
    API->>DB: Commit order=PAID
    DB-->>API: COMMIT OK
    Note over API: Process crash trước basic.publish
    Note over MQ: Không có message nào để lưu
```

Không có exchange/queue durable nào tạo ra message mà publisher **chưa hề gửi**. Nếu cần cam kết không quên sự kiện sau commit nghiệp vụ, nên dùng **transactional outbox**.

### 13.2. Broker nhận nhưng publisher mất confirm

```mermaid
sequenceDiagram
    participant R as Outbox relay
    participant MQ as RabbitMQ
    participant Q as Durable queue
    R->>MQ: publish evt-42, persistent
    MQ->>Q: Lưu theo semantics của queue
    MQ-->>R: confirm ACK (mất trên mạng)
    Note over R: Timeout, không biết kết quả
    R->>MQ: Retry evt-42 sau reconnect
    MQ->>Q: Bản sao mới của cùng eventId
```

Publisher timeout không chứng minh message chưa vào queue. Retry có thể tạo **hai bản sao message** mang cùng `eventId`. Message persistence và durable queue không tự khử trùng lặp hai **lần publish riêng**.

### 13.3. Transactional outbox + idempotent consumer

```text
Orders DB transaction:
  - update order status
  - insert outbox(eventId=evt-42, status=PENDING)
  -> commit cùng lúc

Outbox relay:
  - claim evt-42
  - publish deliveryMode=2 tới durable/quorum queue
  - đợi confirm ACK + kiểm routing
  - cập nhật outbox=CONFIRMED

Consumer:
  - đọc delivery evt-42
  - trong transaction:
      kiểm tra eventId đã xử lý chưa
      thực hiện hiệu ứng nghiệp vụ nếu chưa
      lưu dấu đã xử lý
    -> commit
  - basicAck(deliveryTag) trên đúng consuming channel
```

Relay có thể phát lại record sau crash trước khi cập nhật `CONFIRMED`; vì vậy consumer cần **idempotency theo business key hoặc event ID**. Một mẫu PostgreSQL rút gọn:

```sql
BEGIN;

INSERT INTO processed_events(consumer_group, event_id)
VALUES ('billing', 'evt-42')
ON CONFLICT (consumer_group, event_id) DO NOTHING;

-- Chỉ tạo hóa đơn nếu INSERT thực sự thêm một hàng mới.
-- Tạo hóa đơn và đánh dấu đã xử lý phải cùng transaction.
-- Cần unique constraint (consumer_group, event_id).

COMMIT;
-- Sau đó consumer ACK delivery trên channel nguồn.
```

**Không** ghi dấu `processed_events` ở transaction tách rời rồi tạo hóa đơn sau: crash giữa hai bước có thể khiến event được coi là xử lý xong dù hóa đơn chưa được tạo. Nếu thực hiện side effect bên ngoài database (email/payment gateway), cần idempotency key ở hệ thống đích hoặc cơ chế reconciliation riêng.

### Khi cần thông báo nghiệp vụ thành công

**Publisher confirm ACK không phải completion event.** Với tác vụ như tạo hóa đơn, API có thể trả `202 Accepted` sau khi ghi ý định bền vững, sau đó trạng thái tiến triển:

```text
ACCEPTED → PUBLISH_PENDING → BROKER_CONFIRMED
                            → BUSINESS_PROCESSING → BUSINESS_COMPLETED
```

Các trạng thái đó là **mô hình ứng dụng**, không phải field của RabbitMQ. Consumer phải tạo **bằng chứng từ nghiệp vụ** (record DB, completion event, API tra cứu) để kết luận `BUSINESS_COMPLETED`. Nếu có nhiều consumer group như Billing và Audit, cần theo dõi trạng thái của **từng nhóm** thay vì dùng một publisher confirm cho tất cả.

## 14. Retention, TTL, overflow và DLX: vì sao message confirmed vẫn có thể biến mất?

Durability trả lời câu hỏi **có thể phục hồi qua một số sự cố hay không**. Nó không nói **giữ bao lâu** hoặc **sau khi xử lý lỗi thì đưa đi đâu**.

### 14.1. Message TTL

Message có thể hết hạn do **TTL ở queue policy/arguments** hoặc thời gian hết hạn trên message (nếu áp dụng). Với queue durable và persistent message, nếu TTL hết trước khi consumer đọc, message có thể bị xóa hoặc dead-letter theo cấu hình.

```text
T0  Persistent evt-42 tới durable queue, publisher confirm ACK.
T1  Consumer offline trong một thời gian dài.
T2  TTL hết, queue xử lý expiration.
T3  Consumer trở lại: evt-42 có thể không còn ở queue chính.
```

Không có mâu thuẫn: broker **đã xác nhận publish tại T0**, nhưng message sau đó tuân theo **chính sách vòng đời**.

### 14.2. Giới hạn queue

`max-length` và `max-length-bytes`/overflow policy có thể dẫn tới:

- **Drop-head**: message cũ bị loại theo chính sách, có thể dead-letter nếu cấu hình thích hợp.
- **Reject-publish** hoặc lựa chọn từ chối khác: publisher confirm/error sẽ phản ánh semantics của cơ chế và loại queue tương ứng.
- **Backpressure** và giới hạn tốc độ đưa message vào để tránh queue tăng mãi.

Không kết luận “publisher confirm ACK cho message X nên message X sẽ tồn tại trong queue bất kể queue length limit”. Phải đọc chính sách thực tế và monitor các trường hợp overflow.

### 14.3. Dead-letter exchange là một tuyến khác

DLX được dùng khi message rời queue do một **điều kiện dead-letter được hỗ trợ** như reject/nack không requeue, TTL hoặc một số giới hạn queue. DLX **không phải** một tính năng tự động sao lưu từng message từ exchange chính lúc publish.

```mermaid
flowchart LR
    P["Publisher persistent"] --> X["Exchange durable"]
    X --> Q["Queue durable"]
    Q -->|"NACK requeue=false, TTL, ... theo policy"| DLX["Dead-letter exchange"]
    DLX --> DQ["Dead-letter queue"]
```

Nếu **DLX/binding/queue đích sai hoặc thiếu**, việc chuyển message sang nơi dự phòng có thể không diễn ra như mong đợi. Với dữ liệu quan trọng, phải kiểm tra đường DLX, retention của DLQ và lựa chọn dead-lettering đáng tin cậy theo loại queue; không tự coi DLX là bằng chứng message không bao giờ mất.

### 14.4. Xóa queue và thay đổi binding

- **Xóa binding:** không tự xóa message đã nằm trong queue; có thể khiến **publish mới** không tới queue.
- **Xóa exchange:** không tự xóa các queue độc lập, nhưng message publish mới đến exchange đó có thể lỗi.
- **Xóa queue:** message trong queue có thể mất; tạo queue mới cùng tên không làm message cũ quay lại.
- **Queue auto-delete/exclusive/expiration:** có thể bị xóa theo vòng đời, bất kể đã từng có publisher confirm.

Nếu muốn replay lịch sử dài hạn, phải thiết kế một **nguồn sự thật có retention thích hợp**; không dùng durable queue như một archive vô hạn.

## 15. Kiểm tra metadata và backlog trong RabbitMQ

Để điều tra “đã bật durable rồi mà không thấy message”, cần quan sát **exchange, queue, bindings, mode của message và timeline gửi/nhận**.

### 15.1. RabbitMQ Management UI

Trong **RabbitMQ Management**, chọn đúng vhost rồi:

1. Vào trang **Exchanges**, tìm exchange, kiểm tra `type`, `durable`, `auto_delete`, `arguments` và danh sách bindings.
2. Vào trang **Queues and Streams**, tìm queue, kiểm tra `type`, `durable`, `auto_delete`, các giới hạn/TTL, consumers và leader/members nếu phù hợp.
3. Xem `messages_ready`, `messages_unacknowledged`, publish/deliver/ack rates và DLQ liên quan.
4. Đối chiếu logs phía publisher về `deliveryMode`, `mandatory return`, confirm ACK/NACK và `eventId`.
5. Đối chiếu logs phía consumer về xử lý/commit nghiệp vụ, ACK/NACK, retry và redelivery.

`messages_ready=0` không chứng minh “không có message được route”: consumer có thể đã ACK rất nhanh, message có thể đang unacked, đã TTL hoặc dead-letter. **Không dựa vào một ảnh chụp queue depth để kết luận độ bền**.

### 15.2. Lệnh CLI đọc trạng thái

Trong vhost `/durability-lab`:

```bash
rabbitmqctl list_exchanges -p /durability-lab \
  name type durable auto_delete arguments

rabbitmqctl list_queues -p /durability-lab \
  name type durable auto_delete consumers \
  messages_ready messages_unacknowledged

rabbitmqctl list_bindings -p /durability-lab \
  source_name destination_name destination_kind routing_key arguments

rabbitmq-diagnostics status
rabbitmq-diagnostics alarms
```

Dấu `\` để nối dòng trong shell POSIX; trong PowerShell đặt lệnh trên một dòng. Các field có thể khác theo phiên bản RabbitMQ. **CLI trên không trực tiếp cho biết từng message bên trong queue có delivery mode 1 hay 2**; phải kiểm tra properties lúc publish hoặc quan sát một message trên queue test.

### 15.3. Management HTTP API

Ví dụ Management API:

```http
GET /api/exchanges/%2Fdurability-lab
GET /api/queues/%2Fdurability-lab
GET /api/bindings/%2Fdurability-lab
GET /api/queues/%2Fdurability-lab/lab.billing.jobs
```

`%2Fdurability-lab` biểu diễn vhost `/durability-lab` đã URL-encode. Chỉ nên dùng các endpoint đọc bằng tài khoản có quyền thích hợp, TLS và tuân thủ policy của môi trường. Nếu có API/CLI khác nhau theo phiên bản, đối chiếu tài liệu **RabbitMQ version đang chạy**.

### 15.4. Không dùng `basicGet` để “kiểm tra” queue production

`basicGet` thực sự lấy một delivery ra khỏi queue. Nếu dùng `autoAck=true` hoặc gọi ACK, việc kiểm tra có thể thay đổi dữ liệu thật; nếu dùng manual ACK mà xử lý không đúng có thể gây redelivery không mong muốn. Chỉ thử đọc body/properties trên **queue thử nghiệm độc lập**, hoặc dùng tracing/metrics/logs trong production. Không purge/delete queue thật chỉ để xem “sau restart có mất không”.

## 16. Failure matrix: sự cố nào được từng cờ bảo vệ?

| Sự cố/tình huống | Durable exchange | Durable queue | Persistent message | Còn phải làm gì? |
| --- | --- | --- | --- | --- |
| Broker restart, disk nguyên vẹn | Giữ định nghĩa exchange | Giữ queue | Giúp message được lưu/phục hồi trong queue phù hợp | Publisher confirms, kiểm tra bindings, vận hành đúng |
| Broker restart, message transient trong classic durable queue | Giữ exchange | Giữ queue | **Không bật** | Không thể dựa vào độ bền queue để giữ body |
| Broker restart, queue transient | Exchange có thể còn | **Không** bảo đảm queue còn | Không cứu được queue transient | Chọn queue durable nếu cần giữ backlog |
| Message unroutable | Không lưu message để chờ binding | Không nhận message | Không cứu message không đến queue | Mandatory returns, alternate route và topology test |
| Consumer offline | Exchange vẫn định tuyến | Có thể giữ backlog | Hỗ trợ lưu nội dung theo queue | Giám sát backlog/SLO và consumer recovery |
| Consumer ACK trước DB commit | Không giúp | Không giúp | Không giúp | Sửa ACK placement, durable handoff |
| Consumer commit rồi mất ACK | Không khử trùng lặp | Có thể redeliver | Có thể redeliver | Idempotency theo `eventId` |
| Publisher mất confirm | Không xác định kết quả publish | Có thể đã lưu | Có thể đã lưu | Outbox, retry/đối soát idempotent |
| Node lưu classic queue mất disk | Không tạo bản sao queue | Không tự replicate | Không tự replicate | Cân nhắc quorum/backup theo yêu cầu |
| Quorum queue thiếu majority | Exchange có thể còn | Queue metadata có thể còn | Không giúp vượt thiếu quorum | Phục hồi member/quorum, timeout/backpressure |
| Queue bị xóa bởi operator | Exchange có thể còn | Không bảo vệ khỏi delete | Không bảo vệ khỏi delete | Phân quyền, cảnh báo, outbox/source of truth |
| Message TTL/overflow | Không ngăn expiration | Không ngăn expiration | Không ngăn expiration | Retention/length policies và DLQ |

**Đọc bảng theo chặng:** durability ở **metadata**, message persistence ở **nội dung**, confirms ở **publisher ↔ broker**, ACK ở **consumer ↔ broker**, còn business completion ở **database/downstream**. Mỗi chặng có lỗi và biện pháp riêng.

## 17. Thực hành: quan sát restart và tính bền vững từng lớp

**Chỉ thực hiện với RabbitMQ development/test có vhost, tài nguyên và quyền độc lập.** Các bài liên quan broker restart cần một instance riêng; **không restart node, xóa queue, làm đầy disk hoặc tắt quorum production**. Trước mỗi bài, tạo tên exchange/queue riêng hoặc dọn lab được phép để không lấy nhầm message cũ.

### Bài 1 — Exchange durable nhưng queue transient

1. Tạo direct exchange `lab.ex.durable.1` với `durable=true`.
2. Tạo classic queue `lab.q.transient.1` với `durable=false`, `exclusive=false`, `autoDelete=false`.
3. Bind queue tới exchange với key `test.one`.
4. Publish persistent message có `messageId=lab-1`, bật publisher confirms.
5. Xác nhận message đã route tới queue, **chưa** chạy consumer để ACK.
6. Restart **broker test giữ nguyên disk volume**.
7. Kiểm tra exchange, queue và message còn/không còn.

**Kỳ vọng:** exchange có thể còn sau restart, còn queue transient **không có bảo đảm** tồn tại; message persistent không cứu được queue đã mất. Không phải cứ `deliveryMode=2` là body tồn tại độc lập ở một nơi khác.

### Bài 2 — Queue durable nhưng message transient

1. Tạo durable direct exchange `lab.ex.durable.2`.
2. Tạo classic durable queue `lab.q.durable.2`, bind `test.two`.
3. Publish message với **`deliveryMode=1`** (non-persistent), bật confirms.
4. Chờ publisher confirm và quan sát queue có message.
5. Restart broker test theo cách tương tự bài 1.
6. Kiểm tra queue có được phục hồi và message còn hay không.

**Kỳ vọng:** định nghĩa queue durable vẫn có thể tồn tại, nhưng **message transient không được bảo đảm phục hồi**. Nếu trong một thử nghiệm cụ thể tình cờ vẫn thấy message, **không** suy diễn RabbitMQ đã cam kết persistence cho loại message đó.

### Bài 3 — Cả exchange, queue và message được cấu hình bền vững

1. Tạo direct exchange durable `lab.ex.durable.3`.
2. Tạo classic durable queue `lab.q.durable.3`, bind `test.three`.
3. Publish persistent message (`deliveryMode=2`) với `messageId=lab-3`.
4. **Chờ publisher confirm ACK**; đồng thời kiểm tra không có return ngoài ý muốn.
5. Chưa có consumer, restart broker test với **disk volume nguyên vẹn**.
6. Kiểm tra exchange, binding, queue; dùng **consumer test** lấy message và ACK sau khi xác minh ID.
7. Dọn tài nguyên lab sau khi kiểm tra.

**Kỳ vọng:** các lớp được cấu hình phù hợp cho việc sống qua restart thông thường. Đây là **minh họa độ bền**, không phải bằng chứng chống được mất disk vật lý, xóa nhầm queue, mọi dạng partition hay exactly-once processing.

### Bài 4 — Exchange transient nhưng queue durable

1. Tạo exchange `lab.ex.transient.4` với `durable=false`.
2. Tạo queue classic durable `lab.q.durable.4`, bind routing key `test.four`.
3. Publish persistent message và chờ confirm.
4. Restart broker test.
5. Kiểm tra độc lập **queue**, **exchange**, **binding** và một lần publish mới.

**Kỳ vọng:** sự tồn tại của queue cũ (nếu được phục hồi) không đảm bảo **exchange transient** hay binding cũ còn dùng để route message mới. Ghi nhận rõ trạng thái từng tài nguyên, đừng chỉ kết luận “mọi thứ còn/mất” thành một boolean.

### Bài 5 — Persistent body nhưng không có binding

1. Tạo exchange durable `lab.ex.noroute.5`, nhưng **không bind** queue nào với key `missing.key`.
2. Publish persistent message với `mandatory=true`, bật confirms.
3. Ghi nhận returned message và publisher confirm theo giao thức.
4. Tạo binding **sau** lần publish đầu.
5. Kiểm tra message cũ có tự xuất hiện ở queue không.

**Kỳ vọng:** durable exchange và persistent body **không lưu message unroutable để chờ binding tương lai**. Publisher có thể đã nhận confirm ACK nhưng message không có queue đích.

### Bài 6 — Consumer ACK trước và sau xử lý

1. Tạo durable queue nhận persistent message `lab-6a`.
2. Thực hiện một consumer test **ACK trước**, rồi cố ý giả lập crash trước khi transaction nghiệp vụ hoàn tất.
3. Quan sát rằng broker đã có thể coi delivery được giải quyết, khó lấy lại chỉ bằng queue.
4. Với message mới `lab-6b`, thực hiện **commit nghiệp vụ trước rồi ACK**.
5. Mô phỏng channel bị đóng giữa commit và ACK; kiểm tra redelivery nếu queue còn.
6. Thêm idempotency theo `eventId`, xác minh side effect chỉ thực hiện một lần.

**Kỳ vọng:** ba lớp durability không thay cho **đặt thời điểm ACK đúng** và **idempotency**.

### Bài 7 — Publisher confirm mất sau khi broker đã nhận

1. Lưu `eventId=lab-7` trong một bảng outbox test.
2. Bắt đầu publish persistent message vào durable queue với publisher confirms.
3. Mô phỏng mất kết nối tại thời điểm confirm chưa tới publisher (trên broker test; không tắt node production).
4. Ghi outbox status `UNKNOWN`; không đánh dấu thất bại chắc chắn.
5. Retry cùng `eventId` sau reconnect.
6. Kiểm tra consumer idempotent ngăn hai hiệu ứng nghiệp vụ nếu broker đã nhận message ở lần publish đầu.

**Kỳ vọng:** publisher confirm xử lý khoảng cách client–broker, **không tự loại trừ publish lặp khi mạng lỗi**.

### Bài 8 — So sánh classic và quorum queue trong lab

1. Trên một RabbitMQ **cluster test** có cấu hình quorum hợp lệ, tạo quorum queue durable với số members phù hợp.
2. Publish message với confirm ACK, theo dõi confirm latency và trạng thái members/leader.
3. Thử sự cố node có kiểm soát **mà vẫn giữ quorum majority**, theo quy trình kiểm thử được cho phép.
4. Quan sát khả năng tiếp tục xử lý/khôi phục dữ liệu theo cơ chế quorum queue.
5. Thử thiếu quorum **chỉ trong lab cô lập**, theo dõi sự gián đoạn publish/confirm mà **không xóa queue** để “chữa”.
6. So sánh với classic durable queue không được replica cùng mức.

**Kỳ vọng:** replication của quorum queue là đặc tính **khác** cờ durable. Quorum tăng khả năng chịu lỗi node nhưng **cần majority** và vẫn cần consumer ACK/idempotency.

### Bài 9 — TTL và DLX sau publisher confirm

1. Tạo durable queue test có TTL ngắn và DLX/binding hợp lệ tới DLQ.
2. Publish persistent message, chờ publisher confirm ACK.
3. Không chạy consumer trong khoảng TTL, sau đó kiểm tra message bị expire/dead-letter theo cấu hình.
4. Đọc DLQ test để xác minh đường đi và properties có liên quan.
5. Thử bỏ binding của DLX trong **lab** để thấy rủi ro khi đường dead-letter thiếu.

**Kỳ vọng:** message được broker confirm vẫn có thể rời queue do chính sách. DLX cũng phải được thiết kế và kiểm thử, không tự bảo đảm mọi message đều được lưu vô hạn.

## 18. Runbook: “Đã durable nhưng message mất” nên kiểm tra gì?

Không kết luận “RabbitMQ không lưu bền vững” chỉ từ việc consumer báo thiếu message. Cần phân loại **mất trước routing**, **mất định nghĩa queue**, **mất body**, **message đã rời queue hợp lệ**, hoặc **lỗi nghiệp vụ sau ACK**.

### Bước 1 — Định danh đúng message và publish attempt

Ghi lại `eventId`, `messageId`, exchange, routing key, vhost, thời điểm publish, application instance, `deliveryMode`, `mandatory`, confirm outcome và correlation ID. Nếu có nhiều lần publish lại cùng `eventId`, cần phân biệt **publish attempt** và **business event**.

### Bước 2 — Xác nhận topology tại thời điểm xảy ra lỗi

Kiểm tra exchange có tồn tại, có `durable=true` đúng type không; queue có đúng tên/vhost/type/durability không; binding có khớp routing key không; có alternate exchange không. Một exchange durable nhưng **không có queue đích** không giúp giữ message.

### Bước 3 — Kiểm properties của lần publish

Kiểm `deliveryMode` của message thực tế, không chỉ comment trong code hoặc tên biến `persistentMessage`. Một hệ thống có thể có nhiều publisher libraries, converters và message post-processors; một đường gửi có thể vẫn dùng transient delivery mode.

### Bước 4 — Đối chiếu publisher confirm, return và timeline

- Có **confirm ACK** không?
- Có **basic.return** vì unroutable không?
- Publisher bị timeout hoặc mất connection trước confirm?
- Broker có resource alarm hoặc queue không khả dụng không?
- Có nhiều queue đích bắt buộc nhưng một binding bị thiếu không?

Nếu confirm chưa tới, đánh dấu **`UNKNOWN`**, không khẳng định message chưa được lưu. Nếu có return, xử lý lỗi routing theo `eventId` thay vì retry mù.

### Bước 5 — Kiểm queue và chính sách

`messages_ready=0` có thể do consumer đã nhận và ACK, TTL, DLX hoặc overflow. Kiểm `messages_unacknowledged`, consumers, queue type, retention, DLQ và log queue deletion. Đối với quorum queue, kiểm leader/members và quorum availability.

### Bước 6 — Kiểm consumer và nghiệp vụ

Đối chiếu database/tracing của consumer: đã commit hay chưa, ACK có gửi sớm không, message có bị reject/requeue/dead-letter, có redelivery và idempotency hoạt động không? Đây là tầng **hoàn tất nghiệp vụ**, không phải thuộc tính exchange/queue.

### Bước 7 — Recovery theo nguyên nhân

| Nguyên nhân thực tế | Hành động |
| --- | --- |
| Exchange/queue/binding transient mất sau restart | Khai báo lại đúng hợp đồng, sửa IaC/Spring config; phục hồi message bị ảnh hưởng từ nguồn dữ liệu |
| Publisher gửi transient message vào classic durable queue | Sửa message properties, bật confirms; replay từ outbox nếu còn record |
| Persistent message không route tới queue | Sửa binding, bật mandatory returns/kiểm định tuyến; replay có kiểm soát |
| Publisher timeout không biết broker đã nhận | Giữ `eventId`, retry idempotent và đối soát |
| Queue bị xóa | Xác định owner/sự kiện xóa, tạo lại đúng topology; **message cũ không tự quay lại** |
| Message expire/overflow | Đánh giá retention/length policy và DLQ, điều chỉnh theo SLO |
| Consumer ACK sớm | Sửa transaction → ACK; phục hồi công việc từ source of truth |
| Consumer commit rồi mất ACK | Idempotency và redelivery handling |
| Classic queue mất disk/node | Khôi phục dữ liệu từ backup/outbox và thiết kế queue type/replication phù hợp |
| Quorum queue thiếu majority | Phục hồi node/members/quorum; tránh xóa/redeclare để làm sạch lỗi |

### Nguyên tắc vận hành

**Không purge/delete queue production** để thử một giả thuyết persistence. Không đổi `durable`/type trên exchange/queue cùng tên đang tồn tại rồi hy vọng broker tự di chuyển dữ liệu: redeclare không tương thích thường gây **`406 PRECONDITION_FAILED`**. Cần lập kế hoạch migration/đổi tên topology và xử lý backlog.

## 19. Các sai lầm phổ biến

| Hiểu nhầm | Thực tế |
| --- | --- |
| “Exchange durable thì mọi message publish vào đều được lưu” | Exchange định tuyến; **queue** mới là nơi nhận và lưu backlog |
| “Queue durable là đủ, message transient cũng chắc chắn tồn tại qua restart” | Không có bảo đảm persistence cho transient message trong classic queue |
| “Message persistent thì queue transient vẫn giữ body qua restart” | Queue transient không được bảo đảm tồn tại; body không tách rời queue |
| “JSON có trường `durable=true` nên RabbitMQ lưu bền” | Delivery mode là **AMQP message property**, không phải key JSON |
| “`contentType=application/json` làm message persistent” | Content type chỉ mô tả định dạng; không điều khiển độ bền |
| “Broker cluster ba node đồng nghĩa classic queue có ba bản sao” | Durability và replication là hai thuộc tính khác nhau |
| “Quorum queue nghĩa là không thể mất message” | Vẫn có giới hạn quorum, deletion, retention và lỗi nghiệp vụ |
| “Publisher confirm ACK nghĩa consumer xử lý thành công” | Confirm là broker → publisher; consumer ACK và business completion là tầng khác |
| “Không thấy message trong queue sau restart chứng minh mất do disk” | Có thể đã ACK, expire, dead-letter, drop hoặc sai vhost/routing |
| “`mandatory=true` bảo đảm tất cả queue mong muốn đều nhận” | Chỉ phát hiện tình huống **hoàn toàn unroutable** theo semantics; cần topology verification |
| “Persistent message được broker confirmed thì không thể bị TTL/xóa” | Persistence không thay thế chính sách vòng đời |
| “Publisher retry sau timeout không tạo bản sao trùng” | Broker có thể đã nhận lần đầu, cần idempotency |
| “Consumer manual ACK là đã thực hiện nghiệp vụ đúng” | ACK có thể gửi trước transaction; cần kiểm trạng thái business |
| “Xóa rồi tạo lại queue khôi phục backlog cũ” | Queue mới không tự phục hồi những message đã mất do delete |

## 20. Bài tập thiết kế và câu hỏi ôn tập

### Câu 1 — Ba lớp độ bền

Hãy giải thích vì sao `exchangeDeclare("orders.events", durable=true)` **không** tương đương với `queueDeclare("billing.jobs", durable=true)` và **không** tương đương `.deliveryMode(2)`.

**Gợi ý:** xác định **đối tượng được duy trì qua restart**: exchange metadata, queue metadata hay message payload.

### Câu 2 — Queue durable, body transient

Một classic durable queue nhận message `deliveryMode=1`. Publisher đã nhận confirm ACK rồi broker được restart có kiểm soát. Có nên đảm bảo message ấy vẫn còn không? Điều gì vẫn được kỳ vọng đối với queue?

**Gợi ý:** durable queue giữ định nghĩa queue; non-persistent message không được bảo đảm phục hồi qua restart.

### Câu 3 — Body persistent, queue transient

Một publisher đặt `deliveryMode=2` nhưng queue được tạo `durable=false`. Vì sao không thể dựa vào persistent message để cam kết body sống qua broker restart?

### Câu 4 — Exchange durable nhưng không có binding

Message `order.shipped` được publish persistent vào durable topic exchange, nhưng không có queue nào bind routing key này. Điều gì xảy ra khi `mandatory=false`? `mandatory=true` thay đổi khả năng quan sát như thế nào? Có phải message sẽ được giữ tại exchange cho đến khi binding xuất hiện?

### Câu 5 — Cluster nhiều node

Một cluster ba node có classic durable queue chỉ host tại node A. Nếu disk của A mất, tại sao không thể nói “vẫn còn hai node B/C nên dữ liệu chắc chắn an toàn”? Nêu một phương án queue phù hợp hơn nếu cần chịu lỗi node.

### Câu 6 — Publisher confirm timeout

Producer gửi persistent `evt-42` tới durable queue rồi mất connection trước khi nhận publisher confirm. Có thể kết luận broker chưa nhận message không? Nếu retry, phải làm gì ở consumer?

### Câu 7 — ACK quá sớm

Một consumer vừa nhận `evt-42` đã `basicAck`, sau đó mới ghi DB nhưng process crash giữa chừng. Việc bật durable exchange, durable queue và persistent message có khôi phục được tác vụ đã ACK không? Đề xuất sửa thứ tự xử lý.

### Câu 8 — TTL sau confirm

Message được broker confirm khi publish vào durable queue. Một giờ sau nó hết TTL mà chưa được consumer nhận. Đây là lỗi durability không, hay là hành vi theo chính sách? Nếu dữ liệu cần xử lý bắt buộc, phải xem lại gì?

### Câu 9 — Quorum queue

Nêu sự khác nhau giữa **durability** và **replication/quorum availability**. Vì sao quorum queue vẫn cần publisher confirms, consumer acknowledgements và giới hạn tải?

### Câu 10 — Đọc bảng test

Hãy hoàn thiện kết quả kỳ vọng (với **classic queue**, chưa có consumer, restart giữ disk):

| Exchange | Queue | Message | Còn exchange? | Còn queue? | Còn body? |
| --- | --- | --- | --- | --- | --- |
| Durable | Durable | Persistent | ? | ? | ? |
| Durable | Transient | Persistent | ? | ? | ? |
| Durable | Durable | Transient | ? | ? | ? |
| Transient | Durable | Persistent | ? | ? | ? |

**Gợi ý:** đánh giá khả năng được bảo đảm, không chỉ quan sát một lần thử tình cờ thành công. Nhớ xét **binding** nếu publisher muốn tiếp tục gửi sau restart.

### Câu 11 — Spring AMQP

Trong Spring Boot, dự án có `DirectExchange` durable và `QueueBuilder.durable(...)`. Một client Java khác publish với `deliveryMode=1`. Các bean Spring có tự ép message client kia thành persistent không? Cần kiểm ở đâu?

### Câu 12 — DLQ và persistence

Message persistent bị consumer `basicNack(requeue=false)`. Nếu không có DLX hoặc binding DLQ phù hợp, có chắc message được chuyển vào một queue bền vững khác không? Cần kiểm định các điều kiện nào?

### Câu 13 — Mức hoàn tất nghiệp vụ

Publisher nhận confirm ACK, `billing.jobs` còn message ready, Billing consumer offline. API cần trả `INVOICE_CREATED` hay một trạng thái trung gian? Làm sao cập nhật thành `INVOICE_CREATED` đúng lúc?

### Câu 14 — Đối soát mất message

Một queue durable vừa biến mất sau deployment. Bạn có log publisher confirms ACK của ngày hôm qua. Có thể dựa vào các ACK này để tái tạo body message không? Hãy đề xuất kiến trúc lưu nguồn dữ liệu để có thể replay.

**Đáp án tóm tắt:** (1) ba loại đối tượng; (2) không đảm bảo body, queue durable có thể còn; (3) queue transient không được bảo đảm; (4) message có thể unroutable/discard, mandatory return; (5) classic durable không tự replicate, xem quorum; (6) không biết, retry idempotent; (7) không, commit trước ACK; (8) retention/TTL; (9) replication bảo vệ một số lỗi node chứ không thay ACK; (10) đánh giá riêng exchange/queue/body/binding; (11) không, kiểm message properties của mỗi publisher; (12) không, kiểm DLX/route/queue và policy; (13) trạng thái pending cho tới khi consumer commit; (14) không, cần outbox/source of truth hoặc backup phù hợp.

## 21. Checklist trước khi triển khai độ bền RabbitMQ

| Câu hỏi | Điều kiện nghiệm thu |
| --- | --- |
| Exchange có cần sống qua broker restart? | Durable exchange, type/arguments được quản lý |
| Queue có cần giữ backlog khi consumer offline/restart? | Durable queue phù hợp, không chọn queue tạm ngoài ý muốn |
| Publisher có đặt persistence ở **message properties** không? | `deliveryMode=2` hoặc Spring `PERSISTENT` đúng trên đường gửi thực |
| Queue type có phù hợp yêu cầu chịu lỗi node không? | Classic/quorum được chọn theo RPO/RTO, throughput và HA |
| Binding và vhost được kiểm tra khi deploy? | Có routing contract test, owner rõ ràng |
| Publisher có bật confirms và theo dõi NACK/timeout? | Có, phân biệt ACK/NACK/UNKNOWN |
| Publisher có xử lý `mandatory` returns khi cần? | Có, không coi confirm ACK là bằng chứng mọi queue đích |
| Có khả năng backpressure khi broker chậm/blocked? | Giới hạn in-flight, buffer, retry và alarm |
| Message TTL/expiration/overflow có hợp SLO? | Có, không để message quan trọng bị expire ngoài kế hoạch |
| DLX/DLQ có được khai báo, bind và kiểm thử? | Có, theo policy và giới hạn thời gian giữ rõ ràng |
| Consumer có xử lý idempotent trước khi ACK? | Có, transaction nghiệp vụ và event ID ổn định |
| ACK có được gửi trên đúng consuming channel? | Có, không ACK sớm/nhầm tag |
| Có outbox cho event bắt buộc không được quên sau DB commit? | Có, replay được khi publisher crash |
| Có cơ chế khôi phục khi queue bị xóa/mất disk? | Có backup/outbox/source of truth và quy trình vận hành |
| Có đo metrics publisher, broker/queue và business riêng? | Có confirm latency, returns, backlog, DLQ, completion rate |
| Đã thử broker restart giữ disk trên môi trường test? | Có ma trận bền vững và readback kết quả |
| Đã thử mất connection, ACK mất, queue/consumer offline? | Có, chứng minh retry/idempotency |
| Có bảo vệ quyền xóa/cấu hình tài nguyên? | Có phân quyền tối thiểu, tránh thao tác sai trên production |

## 22. Tổng kết

Độ bền trong RabbitMQ phải được hiểu **theo từng tầng độc lập**:

1. **Durable exchange** giúp **định nghĩa exchange** tồn tại qua broker restart để tiếp tục định tuyến. Nó **không giữ body message** để chờ consumer.
2. **Durable queue** giúp **queue tồn tại** qua restart theo semantics của loại queue. Nó **không tự ép message transient thành persistent**, không tự sao chép classic queue lên các node khác và không chống mọi thao tác xóa/TTL.
3. **Persistent message (`deliveryMode=2`)** là thuộc tính của **message**, phục vụ lưu bền vững body trong queue thích hợp. Một persistent message không cứu được queue transient, routing sai, ACK quá sớm hay message bị xóa theo chính sách.

Để xây dựng hệ thống nhắn tin bất đồng bộ đáng tin cậy bằng Java/Spring AMQP, cần kết hợp **exchange/queue/binding đúng**, persistence properties, **publisher confirms + mandatory returns**, **consumer ACK sau xử lý**, **idempotency/outbox**, queue type/replication phù hợp và chính sách giới hạn tải/TTL/DLQ. Các yếu tố này hình thành một hợp đồng thực tế có thể kiểm thử; **không có một cờ `durable=true` đơn lẻ nào tạo ra bảo đảm giao nhận end-to-end**.

### Tài liệu tham khảo

- [RabbitMQ – Exchanges](https://www.rabbitmq.com/docs/exchanges): exchange types, durable exchanges, bindings và routing.
- [RabbitMQ – Queues](https://www.rabbitmq.com/docs/queues): queue durability, classic/temporary queues và vòng đời queue.
- [RabbitMQ – Publishers](https://www.rabbitmq.com/docs/publishers): publisher behavior, mandatory returns, delivery modes và confirms.
- [RabbitMQ – Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): hai chặng xác nhận và các giới hạn của chúng.
- [RabbitMQ – Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): replicated durability và yêu cầu quorum.
- [RabbitMQ – Time-To-Live and Expiration](https://www.rabbitmq.com/docs/ttl): message/queue expiration.
- [RabbitMQ – Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): điều kiện dead-letter và định tuyến DLQ.
- [RabbitMQ – Reliability Guide](https://www.rabbitmq.com/docs/reliability): khả năng chịu lỗi kết nối, publish, consumer và recovery.
- [RabbitMQ Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): declaration, message properties, confirms và acknowledgements.
- [Spring AMQP – Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): Spring exchange/queue/binding beans và `RabbitAdmin`.
- [Spring AMQP – RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): message properties, confirms/returns và publishing template.
