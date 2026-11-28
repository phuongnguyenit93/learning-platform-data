# Kết hợp mandatory returns với confirms để phát hiện sai định tuyến trong RabbitMQ

## 1. Vấn đề: publisher nhận ACK nhưng queue nghiệp vụ vẫn trống

Một dịch vụ đặt hàng gửi sự kiện `OrderCreated` đến RabbitMQ:

```text
Exchange:     orders.events (direct)
Routing key:  orders.created
Queue đích:   orders.notifications.q
```

Publisher bật **publisher confirms** và nhận `basic.ack`. Dịch vụ ghi log “Đã gửi thành công”. Tuy nhiên, một lỗi cấu hình làm binding trên exchange đang là `order.created` (thiếu chữ `s`), nên queue không nhận được message. Vì sao **broker vẫn ACK**?

Vì có **hai câu hỏi khác nhau**:

1. **Broker đã xử lý lần publish và xác nhận trách nhiệm theo cơ chế publisher confirm chưa?** Đây là phạm vi của `basic.ack`/`basic.nack` trong **publisher confirms**.
2. **Message có được định tuyến đến ít nhất một queue hay không?** Đây là điều có thể phát hiện bằng **`mandatory=true` + `basic.return`**, khi không có đường routing hợp lệ.

Nếu chỉ xem publisher confirm, ứng dụng có thể bỏ qua message **unroutable**. Nếu chỉ nghe return, ứng dụng lại thiếu thông tin broker đã confirm hay nack lần publish. Cần kết hợp **hai tín hiệu độc lập nhưng có quan hệ thời điểm**, và tiếp tục hiểu rằng cả hai vẫn **không xác nhận consumer đã hoàn tất nghiệp vụ**.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích chức năng riêng của `mandatory`, `basic.return`, publisher confirm `ack` và `nack`.
2. Dự đoán kết quả publish theo binding, exchange, alternate exchange và loại queue.
3. Hiểu thứ tự **return trước confirm** của một message không định tuyến được khi dùng mandatory và confirms.
4. Xây dựng state machine phân biệt `ROUTED_AND_CONFIRMED`, `UNROUTABLE`, `NACKED` và `UNKNOWN`.
5. Thực hành Java RabbitMQ Client và Spring AMQP với correlation ID, xử lý `multiple`, return và timeout.
6. Thiết kế kiểm thử, giám sát, retry/outbox, bảo mật và vận hành để tránh khẳng định sai rằng một message đã đến đúng dịch vụ.

## 2. Từ publisher đến queue: có ít nhất hai điểm kiểm tra

```mermaid
sequenceDiagram
    autonumber
    participant P as Publisher
    participant X as Exchange
    participant Q as Queue
    participant C as Consumer
    P->>X: basic.publish(exchange, routingKey, mandatory=true)
    alt Binding phù hợp
        X->>Q: Route message
        X-->>P: Publisher confirm basic.ack
        Q->>C: Deliver message
        C-->>Q: Consumer basic.ack sau xử lý
    else Không có queue đích
        X-->>P: basic.return(NO_ROUTE)
        X-->>P: Publisher confirm basic.ack (có thể vẫn ACK)
    end
```

Sơ đồ đơn giản hóa đường đi của message, chưa thể hiện publisher confirm có thể trễ vì persistence/replication. `basic.return` áp dụng cho những message **không thể định tuyến đến queue** theo semantics của `mandatory`; publisher confirm báo kết quả xử lý publish **không đồng nghĩa** với acknowledgement của consumer.

### 2.1. Các khái niệm không được trộn lẫn

| Thuật ngữ | Thuộc về | Ý nghĩa | Không bảo đảm |
|---|---|---|---|
| `routingKey` | Lệnh publish | Dữ liệu dùng cho exchange routing | Payload phải khớp với business tenant/event |
| Binding key | Topology ở broker | Quy tắc nối exchange với queue | Queue thực sự còn khỏe hoặc consumer đã xử lý |
| `mandatory` | Cờ của từng publish | Yêu cầu broker trả lại message không đến được queue | Broker sẽ giữ message hoặc retry cho đến khi có route |
| `basic.return` | Broker → publisher | Thông báo message không route được, kèm reason/message | Publisher attempt đã được confirm/nack |
| Publisher `basic.ack` | Broker → publisher khi bật confirm | Broker xác nhận lần publish theo semantics liên quan | Có queue đích nếu không xét returns; consumer đã commit |
| Publisher `basic.nack` | Broker → publisher khi bật confirm | Broker không xác nhận attempt thành công | Chắc chắn message chưa từng xuất hiện ở đâu |
| Consumer `basic.ack` | Consumer → broker | Consumer xác nhận delivery đã xử lý theo hợp đồng ứng dụng | Publisher tự biết doanh nghiệp đã commit nếu không có kênh thông báo khác |

**Một message có thể được route tới nhiều queue** (ví dụ qua topic/fanout hoặc nhiều binding khớp). Với mandatory, **chỉ cần có ít nhất một queue đích nhận theo routing**, broker không trả lại toàn bộ message vì một queue nghiệp vụ mong đợi bị thiếu binding. Đây là giới hạn quan trọng: `mandatory` phát hiện **không có route**, chứ **không phát hiện mọi kiểu định tuyến sai**.

## 3. Mandatory flag và `basic.return` hoạt động thế nào?

### 3.1. Cờ mandatory trên lệnh publish

Trong RabbitMQ Java Client:

```java
channel.basicPublish(
    "orders.events",       // exchange phải tồn tại
    "orders.created",      // routing key
    true,                  // mandatory = true
    properties,
    body
);
```

Khi `mandatory=true` và không có queue nào được định tuyến thành công từ exchange (kể cả những đường routing thay thế nếu có), RabbitMQ có thể trả lại message cho publisher bằng `basic.return`. Nếu `mandatory=false`, message không có đích có thể bị broker bỏ, **trong khi publisher confirm vẫn có thể ACK**.

**Cờ mandatory không tạo queue hay binding**, không kiểm tra tên service được mong đợi và không giữ message để chờ consumer. Publisher phải đăng ký return listener hoặc cơ chế return callback tương ứng; nếu không thì ứng dụng có thể không nhận được thông tin unroutable ở tầng nghiệp vụ.

### 3.2. Các trường của một returned message

Callback `basic.return` thường cung cấp:

| Trường | Ví dụ | Giá trị chẩn đoán |
|---|---|---|
| `replyCode` | `312` | Mã lỗi routing; `NO_ROUTE` thường là mã 312 |
| `replyText` | `NO_ROUTE` | Lý do message không route được |
| `exchange` | `orders.events` | Exchange đích đã publish |
| `routingKey` | `orders.cretaed` | Phát hiện typo hoặc không khớp binding |
| `properties` | `messageId`, `correlationId` | Ghép return với business event/publish attempt |
| `body` | JSON/binary gốc | Nội dung được broker trả về; **không log dữ liệu nhạy cảm** |

Trong Java client, `ReturnCallback` xử lý đối tượng `Return` chứa các trường trên. Trong Spring AMQP, returned message cũng có thể được gắn vào `CorrelationData` nếu publisher returns/correlation được cấu hình đúng.

### 3.3. Return không phải là nack

Một returned message **vẫn có thể** được broker xác nhận bằng publisher `ack` cho lần publish. Đây là kết quả **hợp lệ**:

```text
PUBLISH: exchange=orders.events, key=orders.unknown, mandatory=true
RETURN: 312 NO_ROUTE (không có queue đích)
CONFIRM: ACK          (broker đã xử lý lần publish)
```

Ứng dụng phải đánh dấu attempt này là **không đến được queue** thay vì “đã publish thành công tới business consumer”. `confirm ACK` không xóa ý nghĩa của `basic.return`.

Nếu broker `nack` vì không thể nhận trách nhiệm với một publish, đó là loại thất bại khác. Nếu publisher mất kết nối trước khi biết kết quả, đó là trạng thái **không chắc chắn**, cần reconcile chứ không tự coi là chắc chắn chưa gửi.

## 4. Publisher confirms: ACK/NACK và phạm vi của chúng

### 4.1. Bật confirm mode trên channel

```java
channel.confirmSelect();
```

Sau khi bật confirm mode, broker có thể phát `basic.ack` hoặc `basic.nack` cho các lần publish **trên chính channel đó**. Delivery tag trong publisher confirm là **publish sequence number** của channel, không phải **consumer delivery tag**.

Một channel có thể có nhiều publish đang chờ confirm. Broker có thể gộp xác nhận qua cờ `multiple=true`:

```text
ack(tag=15, multiple=false) → chỉ publish sequence 15
ack(tag=20, multiple=true)  → mọi publish CHƯA confirm có seq <= 20
```

Nếu xử lý confirm bất đồng bộ, phải xóa các pending sequence đúng một lần; không release chỉ một permit khi `multiple=true` hoặc release lặp cho sequence đã hoàn tất.

### 4.2. Những điều confirm không nói

**Publisher confirm `ack` không đồng nghĩa:**

- Queue tên `orders.notifications.q` chắc chắn đã nhận được message.
- Consumer đang online.
- Consumer đã nhận, xử lý hoặc gửi acknowledgement.
- Transaction database của consumer đã commit.
- Không thể có message trùng nếu publisher retry khi mất confirm.
- Message sẽ tồn tại mãi mãi: TTL, max length, overflow, consumer ack, DLX hoặc xóa queue có thể khiến trạng thái thay đổi sau confirm.

Với message gửi tới durable classic queue hay quorum queue, thời điểm broker confirm liên quan tới semantics lưu trữ của loại queue, nhưng **xác nhận broker không là transaction với business database**. Khi cần đầu-cuối tin cậy, sử dụng durable topology, persistent messages/quorum phù hợp, confirms, consumer ack/idempotency và outbox.

## 5. Bảng chân trị: ghép return với confirm

Giả định publish tới **exchange đã tồn tại**, `confirmSelect` đã bật, client có callback return và publish không bị lỗi protocol khác:

| Mandatory | Có queue đích sau routing? | Return | Confirm có thể thấy | Kết luận ở publisher |
|---|---|---|---|---|
| `false` | Có | Không | `ack` | Broker chấp nhận publish; không có tín hiệu bắt buộc về route |
| `false` | Không | Không | **Vẫn có thể `ack`** | Message có thể bị bỏ; chỉ confirm không phát hiện unroutable |
| `true` | Có | Không | `ack` | Publish được broker chấp nhận, có ít nhất một queue đích theo routing |
| `true` | Không | **Có** (`NO_ROUTE`) | **Vẫn có thể `ack`** | **UNROUTABLE**: phải xử lý lỗi định tuyến |
| `true` | Không hoặc lỗi publish khác | Có/không tùy thực tế | `nack` | **NACKED**: broker không xác nhận lần publish; cần đối soát |
| `true` | Chưa biết | Chưa biết | Chưa nhận vì timeout/mất kết nối | **UNKNOWN**: không khẳng định có hay không có route |

Mọi hàng với `ack` vẫn chịu các điều kiện về queue/broker và vòng đời message sau publish. `ack` không có nghĩa là ACK của consumer.

### 5.1. State machine khuyến nghị cho một lần publish

```mermaid
flowchart TD
    P["Publish có mandatory=true<br/>đăng ký pending + correlation"] --> W["WAITING_CONFIRM"]
    W -->|"basic.return"| R["Ghi returned/unroutable=true<br/>vẫn chờ confirm"]
    W -->|"confirm ACK, không return"| OK["ROUTED_AND_CONFIRMED"]
    R -->|"confirm ACK"| UR["UNROUTABLE_CONFIRMED"]
    W -->|"confirm NACK"| N["NACKED"]
    R -->|"confirm NACK"| N
    W -->|"timeout / disconnect"| U["UNKNOWN"]
    R -->|"timeout / disconnect"| U
```

Các trạng thái là **hợp đồng ứng dụng**, không phải tên RabbitMQ tự cung cấp. Với return nhưng chưa confirm, bạn **đã biết message không có queue đích**, nhưng còn thiếu kết quả xác nhận của broker. Khi nhận confirm `ack`, kết quả cuối vẫn là **unroutable**, không biến thành success.

**Chỉ đánh dấu publish accepted có route khi đồng thời:**

1. Broker trả publisher confirm `ack`.
2. Không nhận `basic.return` cho attempt đó, **với mandatory và returns được cấu hình đúng**.
3. Hệ thống chấp nhận định nghĩa “đúng route” là **có ít nhất một queue đích**, hoặc có thêm quy trình kiểm tra topology/đích mong đợi nếu cần chặt hơn.

Nếu exchange có route đến **queue sai**, điều kiện (1)–(2) vẫn có thể đúng. Khi đó phải kiểm thử binding, vhost, schema, tenant authorization và queue name để phát hiện sai định tuyến về mặt nghiệp vụ.

## 6. Khi nào return xuất hiện, và khi nào không?

### 6.1. Direct exchange: so khớp chính xác

Giả sử exchange `lab.orders.direct` có một binding:

```text
lab.orders.direct --[orders.created]--> lab.orders.created.q
```

| Routing key khi publish | Mandatory | Kết quả |
|---|---|---|
| `orders.created` | `true` | Route tới `lab.orders.created.q`, không return |
| `orders.cretaed` | `true` | Không có binding khớp, `basic.return` |
| `Orders.created` | `true` | Không khớp vì phân biệt hoa/thường, `basic.return` |
| `orders.*` | `true` | Không khớp: `*` không là wildcard ở direct |
| `orders.cretaed` | `false` | Không route; không có return vì mandatory tắt |

**Binding key** là cấu hình của broker; **routing key** là tham số của mỗi lần publish. Broker không đọc trường `eventType` bên trong JSON body để tìm queue.

### 6.2. Topic/fanout: “có route” không đồng nghĩa “đúng service”

Với topic exchange, binding `orders.*` có thể nhận `orders.created`, `orders.cancelled` và những event có đúng một từ sau `orders.`. Nếu developer viết nhầm binding quá rộng `orders.#`, một queue báo cáo có thể nhận cả event lẽ ra chỉ dành cho consumer khác.

Với fanout exchange, routing key thường không ảnh hưởng routing. Chỉ cần có một queue được bind, message có route; sẽ **không có `basic.return`** dù publisher chọn sai routing key nghiệp vụ.

Mandatory **không kiểm tra đúng danh sách queue mục tiêu**, chỉ giúp nhận biết không route được tới queue nào. Những yêu cầu như “cả billing và audit phải nhận” cần integration tests/kiểm tra topology và có thể cần downstream business acknowledgement riêng.

### 6.3. Alternate exchange làm thay đổi ý nghĩa “unroutable”

RabbitMQ có thể cấu hình **alternate exchange (AE)** cho exchange chính. Message không khớp binding ở exchange chính sẽ được thử định tuyến qua AE:

```mermaid
flowchart LR
    P["Publisher: orders.unknown"] --> X{"Direct exchange<br/>orders.events"}
    X -->|"Không khớp binding chính"| AE{"Alternate exchange<br/>orders.unrouted"}
    AE -->|"route thành công"| PARK[("orders.unrouted.q")]
    X -->|"binding đúng"| NORMAL[("orders.created.q")]
```

Nếu AE đưa message vào `orders.unrouted.q`, publish **đã có queue đích**, nên thường **không phát `basic.return`**. Confirm có thể ACK. Nhưng message **không vào business queue mong đợi**.

Điều này rất hữu ích nếu chủ động thiết kế **parking queue** cho message không khớp. Tuy nhiên:

- Publisher cần biết AE có thể hấp thụ lỗi routing thay vì `basic.return`.
- Hệ thống phải giám sát queue AE và có quy trình điều tra/replay.
- Nếu AE cũng không có đường routing thành công, message cuối cùng có thể bị return khi mandatory bật.
- Không gọi `basic.return` là “dead-letter”: **alternate routing của exchange** và **dead-letter của queue** là hai cơ chế khác nhau.

### 6.4. Exchange không tồn tại: không phải NO_ROUTE thông thường

Nếu publisher gửi tới một exchange **không tồn tại trong vhost**, broker có thể đóng channel với lỗi `NOT_FOUND`. Đây là **lỗi giao thức/topology**, không phải exchange hợp lệ nhưng không có binding. `mandatory=true` không biến lỗi exchange không tồn tại thành `basic.return(NO_ROUTE)` bảo đảm.

Tương tự, exchange tồn tại nhưng user không có quyền publish có thể gây lỗi `ACCESS_REFUSED`/channel hoặc connection bị ảnh hưởng. Khai báo lại exchange với type không tương đương có thể gây `PRECONDITION_FAILED`. Luôn phân biệt lỗi protocol, lỗi quyền, lỗi routing và message bị loại sau routing.

### 6.5. Queue đã nhận rồi nhưng sau đó message biến mất

Publisher có thể nhận ACK không kèm return cho một message đã được route hợp lệ. Nhưng sau đó:

- Consumer nhận rồi ACK rất nhanh nên queue `Ready=0`.
- TTL hết hạn trước khi người vận hành mở UI.
- Queue áp dụng max length/overflow, hoặc message bị dead-letter.
- Worker ACK sai thời điểm, message bị loại khỏi queue nhưng chưa hoàn thành nghiệp vụ.
- Operator purge hoặc xóa queue trong lab.

Vì vậy, **queue trống sau khi publish không chứng minh message từng unroutable**. Xem publisher returns, exchange/binding, deliver/ack rates, queue policies và logs thay vì chỉ nhìn `Ready`.

## 7. Thứ tự sự kiện: return trước publisher confirm

### 7.1. Vì sao có thể ghép hai tín hiệu?

RabbitMQ xác định thứ tự gửi các frame trên cùng publish/channel: **nếu một message mandatory được trả lại vì không có route, `basic.return` được gửi trước publisher confirm tương ứng**. Nhờ đó, client có thể ghi trạng thái returned trước khi đánh giá kết quả cuối khi confirm đến.

```mermaid
sequenceDiagram
    autonumber
    participant APP as Publisher app
    participant B as RabbitMQ broker
    APP->>B: basic.publish(seq=51, mandatory=true)
    Note over B: Không có binding đích
    B-->>APP: basic.return(NO_ROUTE)
    Note over APP: Mark attempt as returned
    B-->>APP: basic.ack(deliveryTag=51)
    Note over APP: Confirm ACK + returned = UNROUTABLE
```

Lưu ý thứ tự là một **bảo đảm ở cấp giao thức/broker cho các frame tương ứng**. Trong ứng dụng nhiều thread hoặc framework có callback bất đồng bộ, cần sử dụng cấu trúc đồng bộ/thread-safe và không tự diễn giải log ở các thread khác nhau như một timeline tuyệt đối.

### 7.2. `basic.return` không chứa publish sequence number

Đây là thách thức quan trọng khi **gửi nhiều message đồng thời trên cùng channel**:

- Publisher confirm mang **sequence number** (delivery tag của confirm).
- `basic.return` mang **properties, body, exchange và routing key**, nhưng **không có publish confirm sequence number trực tiếp**.

Do đó, không thể ghép return với confirm chỉ bằng “đếm số return gần nhất” khi có nhiều outstanding publishes. Cách tiếp cận thực tế:

1. Gán **`eventId` ổn định** cho nghiệp vụ, ví dụ `evt-order-1001`.
2. Gán **`publishAttemptId` duy nhất cho từng lượt publish**, kể cả retry, ví dụ UUID.
3. Trước publish, ánh xạ `publishSeqNo → PendingAttempt` và `publishAttemptId → PendingAttempt`.
4. Đưa `publishAttemptId` vào một message property được return giữ nguyên, ví dụ `correlationId`, và giữ `eventId` trong `messageId`.
5. Return callback tra attempt theo `correlationId`, đánh dấu returned. Confirm callback tra theo sequence number, chốt kết quả ACK/NACK.
6. Với `multiple=true`, xử lý **mọi sequence chưa hoàn tất ≤ tag**, giải phóng memory/permit đúng một lần.

```text
Business event ID: evt-order-1001       (giữ nguyên khi retry)
Publish attempt 1: correlationId=A1    (seq=51 trên channel này)
Publish attempt 2: correlationId=A2    (seq=79 trên channel mới)

Return của A1: lookup by correlationId=A1
Confirm seq=51: lookup pendingBySeq[51]
```

Không dùng một `correlationId` chung cho mọi lần retry của cùng `eventId` nếu các attempt vẫn có thể outstanding đồng thời; sẽ không biết return thuộc attempt nào.

### 7.3. Một state machine đủ chặt

| Event vừa đến | Trạng thái trước | Xử lý đúng |
|---|---|---|
| Return cho attempt A | `WAITING_CONFIRM` | Đánh dấu `returned=true`, lưu reply code/key, **chưa giải phóng pending confirm** |
| Confirm ACK của A | `WAITING_CONFIRM`, chưa return | Hoàn tất `ROUTED_AND_CONFIRMED` trong phạm vi mandatory/returns |
| Confirm ACK của A | Đã `returned=true` | Hoàn tất `UNROUTABLE_CONFIRMED`; không coi là thành công |
| Confirm NACK của A | Bất kỳ trạng thái chưa chốt nào | Hoàn tất `NACKED`; đưa vào workflow reconcile/retry |
| Timeout hoặc connection đóng | Chưa có kết quả cuối | Chuyển `UNKNOWN`, ngừng/reconcile thế hệ channel cũ |
| Return không tìm thấy attempt | Không có correlation tương ứng | Cảnh báo mismatch, không đoán message đích bằng thứ tự callback |

Chỉ xóa `PendingAttempt` khỏi map khi đã xác định kết quả cuối hoặc chuyển sang một **durable recovery store**. Nếu timeout, việc giải phóng bộ nhớ **không đồng nghĩa** broker chưa nhận; cần dừng/supervise channel và reconcile bằng outbox.

## 8. Java RabbitMQ Client: lab tối thiểu với mandatory + confirms

Ví dụ dùng Java 17+ và `com.rabbitmq:amqp-client` (dòng API 5.x). Broker/vhost lab phải cho phép declare exchange/queue/binding và publish. `RABBITMQ_URI` là biến môi trường; **không commit mật khẩu vào source**.

Ví dụ chỉ có **một publisher thread và một publish đang chờ mỗi lần**; do đó có thể dùng `waitForConfirmsOrDie` để đối chiếu return rất rõ ràng. Một callback return được đăng ký **một lần** trên channel; mỗi lượt publish có `messageId` riêng để ghép kết quả.

### 8.1. Chương trình hoàn chỉnh

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

public class MandatoryConfirmLab {
    private static final String EXCHANGE = "lab.mandatory.orders.x";
    private static final String QUEUE = "lab.mandatory.orders.q";
    private static final String CORRECT_KEY = "orders.created";

    private static void publishOnce(
        Channel channel,
        String routingKey,
        ConcurrentMap<String, String> returns
    ) throws Exception {
        String eventId = UUID.randomUUID().toString();
        String body = "{\"eventId\":\"" + eventId + "\"}";

        AMQP.BasicProperties properties =
            new AMQP.BasicProperties.Builder()
                .messageId(eventId)
                .contentType("application/json")
                .deliveryMode(2)
                .build();

        channel.basicPublish(
            EXCHANGE,
            routingKey,
            true, // mandatory: yêu cầu basic.return nếu không route được
            properties,
            body.getBytes(StandardCharsets.UTF_8)
        );

        // Đồng bộ từng lượt: broker có thể gửi return trước confirm.
        // Nếu NACK/timeout, method ném exception, KHÔNG coi là success.
        channel.waitForConfirmsOrDie(5_000);

        String reason = returns.remove(eventId);
        if (reason != null) {
            System.out.printf(
                "UNROUTABLE eventId=%s key=%s reason=%s%n",
                eventId, routingKey, reason
            );
        } else {
            System.out.printf(
                "CONFIRMED_WITH_ROUTE eventId=%s key=%s%n",
                eventId, routingKey
            );
        }
    }

    public static void main(String[] args) throws Exception {
        String uri = System.getenv("RABBITMQ_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException("Thiếu RABBITMQ_URI");
        }
        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(uri);

        ConcurrentMap<String, String> returnedByMessageId =
            new ConcurrentHashMap<>();

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare(
                EXCHANGE, BuiltinExchangeType.DIRECT, true
            );
            channel.queueDeclare(
                QUEUE, true, false, false, null
            );
            channel.queueBind(QUEUE, EXCHANGE, CORRECT_KEY);

            channel.confirmSelect();
            channel.addReturnListener(returned -> {
                AMQP.BasicProperties p = returned.getProperties();
                String id = p == null ? null : p.getMessageId();
                if (id == null) {
                    System.err.println("Return thiếu messageId");
                    return;
                }
                returnedByMessageId.put(
                    id,
                    returned.getReplyCode() + " " +
                    returned.getReplyText()
                );
                // Không log toàn bộ returned.getBody() hay secrets.
            });

            publishOnce(
                channel, "orders.created", returnedByMessageId
            );
            publishOnce(
                channel, "orders.cretaed", returnedByMessageId
            );
        }
    }
}
```

### 8.2. Kết quả dự kiến

Với topology như code khai báo và không có alternate exchange:

```text
CONFIRMED_WITH_ROUTE eventId=<UUID-1> key=orders.created
UNROUTABLE eventId=<UUID-2> key=orders.cretaed reason=312 NO_ROUTE
```

Trên RabbitMQ Management UI, nếu chưa có consumer và queue không có TTL/overflow policy khác, `lab.mandatory.orders.q` nhận **một message** (key đúng). Message typo **không được đặt vào queue**. Cả hai lần publish có thể nhận publisher confirm ACK ở broker.

**Giới hạn chính xác của demo:**

- Có **một outstanding publish tại một thời điểm**, vì `waitForConfirmsOrDie` được gọi ngay sau publish. Nếu gửi song song, dùng cách ghép return/confirm theo attempt ID ở phần 9.
- `messageId` được chọn duy nhất cho mỗi lượt demo để return có thể tra cứu; production có thể giữ event ID gốc và dùng `correlationId` riêng cho từng attempt.
- Kết quả `CONFIRMED_WITH_ROUTE` chỉ chứng minh **có queue nhận theo routing**, không xác nhận đó là **queue nghiệp vụ mong đợi** nếu topology sai.
- Nếu confirm timeout, connection mất hoặc channel bị đóng, code ném exception. Không được âm thầm retry với `eventId` mới và coi hai lần gửi là hai nghiệp vụ độc lập.
- Để đo số returned messages trong ứng dụng, **phải đăng ký return listener**; chỉ bật `mandatory=true` mà không có callback không đủ cho workflow xử lý lỗi.

## 9. Java Client nâng cao: ghép return và confirm bất đồng bộ

Trong ứng dụng có throughput lớn, gửi một message rồi `waitForConfirmsOrDie` sẽ khiến pipeline bị chờ từng lượt. Có thể dùng **publisher confirms bất đồng bộ** kết hợp **in-flight window hữu hạn**. Mẫu dưới đây tập trung vào **correlation đúng** chứ không cố thay thế toàn bộ hệ thống retry/recovery production.

### 9.1. Hai bản đồ cần thiết

```text
pendingBySeq:
    101 -> Attempt(eventId="evt-1", attemptId="uuid-A", returned=false)
    102 -> Attempt(eventId="evt-2", attemptId="uuid-B", returned=false)

pendingByAttemptId:
    "uuid-A" -> chính object Attempt của seq 101
    "uuid-B" -> chính object Attempt của seq 102
```

Với return:

```text
basic.return(properties.correlationId="uuid-B")
  → pendingByAttemptId["uuid-B"].returned = true
```

Với confirm:

```text
basic.ack(deliveryTag=102, multiple=true)
  → chốt cả seq 101 và 102 còn pending
  → seq 101: ACK + not returned = ROUTED_AND_CONFIRMED
  → seq 102: ACK + returned = UNROUTABLE_CONFIRMED
```

### 9.2. Mã theo dõi publish attempt

Ví dụ sau giả định `Channel` đã bật `confirmSelect()` **trước khi** tạo tracker. **Chỉ một publisher thread sử dụng channel**; return/confirm callbacks có thể đến bất đồng bộ. `Semaphore` giữ tối đa 128 pending attempts. Không nhét toàn bộ body lớn vào pending map.

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.ConcurrentNavigableMap;
import java.util.concurrent.ConcurrentSkipListMap;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

public final class AsyncMandatoryTracker {
    private static final String EXCHANGE = "lab.mandatory.orders.x";
    private static final int MAX_PENDING = 128;
    private static final int MAX_BODY_BYTES = 128 * 1024;

    private final Channel channel;
    private final Semaphore slots = new Semaphore(MAX_PENDING);
    private final ConcurrentNavigableMap<Long, Attempt> bySeq =
        new ConcurrentSkipListMap<>();
    private final ConcurrentMap<String, Attempt> byAttemptId =
        new ConcurrentHashMap<>();
    private volatile boolean accepting = true;

    private static final class Attempt {
        final String eventId;      // giữ ổn định qua retries
        final String attemptId;    // mới cho từng lần gửi
        volatile boolean returned;
        volatile String returnReason;

        Attempt(String eventId, String attemptId) {
            this.eventId = eventId;
            this.attemptId = attemptId;
        }
    }

    public AsyncMandatoryTracker(Channel channel) throws Exception {
        this.channel = channel;

        channel.addReturnListener(r -> {
            AMQP.BasicProperties properties = r.getProperties();
            String id = properties == null
                ? null : properties.getCorrelationId();
            Attempt attempt =
                id == null ? null : byAttemptId.get(id);
            if (attempt == null) {
                System.err.println(
                    "Return không ghép được attempt, phải điều tra"
                );
                return;
            }
            attempt.returned = true;
            attempt.returnReason =
                r.getReplyCode() + " " + r.getReplyText();
        });

        channel.addConfirmListener(
            (tag, multiple) -> settle(tag, multiple, true),
            (tag, multiple) -> settle(tag, multiple, false)
        );
    }

    private void settle(long tag, boolean multiple, boolean ack) {
        List<Long> sequences = multiple
            ? new ArrayList<>(bySeq.headMap(tag, true).keySet())
            : List.of(tag);

        for (Long seq : sequences) {
            Attempt a = bySeq.remove(seq);
            if (a == null) {
                continue; // Đã được chốt trước đó: không release hai lần
            }
            byAttemptId.remove(a.attemptId, a);
            slots.release();

            String outcome = !ack
                ? "NACKED"
                : a.returned ? "UNROUTABLE" : "ROUTED_CONFIRMED";
            System.out.println(
                "eventId=" + a.eventId +
                " attemptId=" + a.attemptId +
                " result=" + outcome
            );
            // Production: ghi trạng thái vào workflow/outbox;
            // callback phải nhanh, không retry blocking tại đây.
        }
    }

    // Gọi từ duy nhất một thread sở hữu Channel publish.
    public void publish(
        String eventId, String routingKey, String json
    ) throws Exception {
        if (!accepting) {
            throw new IllegalStateException("Publisher đang tạm dừng");
        }
        byte[] bytes = json.getBytes(StandardCharsets.UTF_8);
        if (bytes.length > MAX_BODY_BYTES) {
            throw new IllegalArgumentException("Message quá lớn");
        }
        if (!slots.tryAcquire(5, TimeUnit.SECONDS)) {
            throw new IllegalStateException("In-flight window đã đầy");
        }
        if (!accepting) {
            slots.release();
            throw new IllegalStateException("Publisher vừa bị tạm dừng");
        }

        String attemptId = UUID.randomUUID().toString();
        Attempt a = new Attempt(eventId, attemptId);
        long seq = channel.getNextPublishSeqNo();
        bySeq.put(seq, a);
        byAttemptId.put(attemptId, a);

        AMQP.BasicProperties props =
            new AMQP.BasicProperties.Builder()
                .messageId(eventId)
                .correlationId(attemptId)
                .contentType("application/json")
                .deliveryMode(2)
                .build();
        try {
            channel.basicPublish(
                EXCHANGE, routingKey, true, props, bytes
            );
        } catch (Exception error) {
            // Frame có thể đã được gửi: kết quả là UNKNOWN.
            // Dừng nhận thêm và yêu cầu supervisor xử lý
            // channel generation cũ trước khi tạo generation mới.
            accepting = false;
            if (bySeq.remove(seq, a)) {
                byAttemptId.remove(attemptId, a);
                slots.release();
            }
            throw error;
        }
    }

    public int pendingCount() {
        return bySeq.size();
    }

    public void stopAccepting() {
        accepting = false;
    }
}
```

### 9.3. Điều kiện sử dụng đúng mẫu async

1. Bật confirm mode trước khi tạo tracker:

   ```java
   channel.confirmSelect();
   AsyncMandatoryTracker tracker =
       new AsyncMandatoryTracker(channel);
   tracker.publish(
       "evt-1001", "orders.created",
       "{\"eventId\":\"evt-1001\"}"
   );
   ```

2. **Không có thread khác** gọi `basicPublish` trên cùng channel; publish sequence number và frame phải được quản lý nhất quán.
3. **Đăng ký map trước `basicPublish`** để tránh confirm/return đến trước khi client biết attempt nào đang chờ.
4. Với `multiple=true`, xử lý mọi pending sequence trong khoảng xác nhận. `ConcurrentSkipListMap` giữ thứ tự, `remove` giúp ngăn release slot lặp.
5. Returned message được ghép theo `correlationId=attemptId` do broker trả lại từ message properties. `eventId` vẫn ổn định khi retry; không dùng seq number như ID bền vững giữa các channel.
6. **Timeout/mất connection** chưa có logic recovery đầy đủ trong lớp mẫu. Không tiếp tục publish trên channel bị lỗi chỉ vì đã giải phóng một permit; supervisor phải dừng, đóng generation cũ, ghi nhận các pending attempts là `UNKNOWN`, đối soát outbox rồi mới tạo channel/tracker mới.
7. Window 128 giới hạn **số attempt**, chưa giới hạn tổng byte nếu các payload đều gần 128 KiB. Production nên thêm **byte budget**, bounded executor/ingress và metric pending bytes.

Trong thực tế, return và confirm callbacks nên được xử lý nhanh, không thực hiện I/O ngoài chậm hoặc retry blocking trong thread dispatch của RabbitMQ Java Client. Tách workflow retry sang một bộ phận có giới hạn tải/bảo đảm bền vững.

## 10. Spring AMQP: dùng CorrelationData cho returns và confirms

Spring Boot/Spring AMQP hỗ trợ xác nhận publish có correlation và trả message không định tuyến được. Ví dụ phù hợp với **Spring AMQP hiện đại có `CorrelationData.getFuture()` trả về `CompletableFuture`**; cần kiểm tra API phiên bản đang dùng nếu dự án cũ.

### 10.1. Cấu hình đủ ba yếu tố

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

| Cấu hình | Vai trò |
|---|---|
| `publisher-confirm-type: correlated` | Theo dõi publisher ACK/NACK theo `CorrelationData` |
| `publisher-returns: true` | Cho phép trả về message không được định tuyến |
| `template.mandatory: true` | Yêu cầu broker phát return cho mandatory publish không có đích |

Chỉ bật một hoặc hai trong ba **không đủ** cho quy trình kết hợp returns + confirms đáng tin cậy. Khi có `CorrelationData` đi cùng send và returns được cấu hình, Spring AMQP cung cấp `getReturned()` để truy vấn returned message tương ứng. Trong những phiên bản được hỗ trợ, returned message được điền **trước khi confirm future tương ứng hoàn tất**, giúp callback cuối cùng phân loại đúng kết quả.

### 10.2. Cấu hình topology cho bài thực hành

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MandatoryTopologyConfig {
    @Bean
    public Declarables mandatoryTopology() {
        DirectExchange exchange = new DirectExchange(
            "lab.mandatory.orders.x", true, false
        );
        Queue queue = QueueBuilder
            .durable("lab.mandatory.orders.q").build();

        return new Declarables(
            exchange, queue,
            BindingBuilder.bind(queue).to(exchange)
                .with("orders.created")
        );
    }
}
```

Các bean này cần `RabbitAdmin`/topology provisioning được cấu hình phù hợp. Không chạy ứng dụng tự declare lên một exchange đã tồn tại với type khác hoặc xóa queue thật chỉ để sửa `PRECONDITION_FAILED`.

### 10.3. Publisher có callback xác định kết quả

```java
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class MandatoryOrderPublisher {
    private final RabbitTemplate template;

    public MandatoryOrderPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public CompletableFuture<String> send(
        String eventId, String routingKey, String json
    ) {
        // Attempt ID phải khác nhau ở mỗi lần publish/retry.
        CorrelationData data = new CorrelationData(
            UUID.randomUUID().toString()
        );
        CompletableFuture<String> result = new CompletableFuture<>();

        // Đăng ký trước khi gửi để không bỏ sót confirm đến nhanh.
        data.getFuture().whenComplete((confirm, error) -> {
            if (error != null || confirm == null) {
                result.complete("UNKNOWN");
                return;
            }
            if (!confirm.isAck()) {
                result.complete("NACKED");
                return;
            }
            if (data.getReturned() != null) {
                // Không log body của returned message.
                result.complete("UNROUTABLE");
                return;
            }
            result.complete("ROUTED_AND_CONFIRMED");
        });

        try {
            template.convertAndSend(
                "lab.mandatory.orders.x",
                routingKey,
                json,
                message -> {
                    var p = message.getMessageProperties();
                    p.setMessageId(eventId);
                    p.setContentType("application/json");
                    p.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                    return message;
                },
                data
            );
        } catch (RuntimeException publishError) {
            // Không chắc frame đã tới broker hay chưa.
            result.complete("UNKNOWN");
        }
        return result;
    }
}
```

Sử dụng:

```java
publisher.send(
    "evt-1001",
    "orders.created",
    "{\"eventId\":\"evt-1001\"}"
).thenAccept(System.out::println);

publisher.send(
    "evt-1002",
    "orders.cretaed",
    "{\"eventId\":\"evt-1002\"}"
).thenAccept(System.out::println);
```

Khi không có alternate exchange/binding khác, kết quả mong đợi: `ROUTED_AND_CONFIRMED` cho khóa đúng, `UNROUTABLE` cho typo, kể cả nếu cả hai confirm ACK. `CorrelationData.id` phân biệt từng attempt, còn `MessageProperties.messageId` giữ business event ID khi retry.

**Giới hạn của ví dụ Spring:**

- `send` trả `CompletableFuture`, không chặn đến khi broker xác nhận. Caller không được đánh dấu outbox “sent” ngay sau `send`; chỉ chốt dựa trên kết quả future.
- Không có timeout/supervisor và không có giới hạn số future chờ confirm. Production cần **bounded in-flight count/bytes**, timeout theo SLA, trạng thái `UNKNOWN`, đóng/recover generation cũ và đối soát outbox.
- Khi publish ném exception, kết quả được ghi `UNKNOWN` để tránh khẳng định frame chưa tới broker. Không tự retry tức thì bằng ID mới.
- Spring có callback cho returns độc lập nếu cần metric toàn cục; khi đã dùng `CorrelationData.getReturned()`, vẫn phải bảo đảm cấu hình mandatory, returns và correlation đúng, tránh đăng ký callbacks mâu thuẫn trên cùng `RabbitTemplate`.
- `ROUTED_AND_CONFIRMED` vẫn **không xác nhận consumer đã xử lý** hoặc queue nhận là queue nghiệp vụ được kỳ vọng nếu binding sai.

## 11. Retry, timeout, durability và transactional outbox

### 11.1. Không coi timeout là NACK

Giả sử publisher gửi event `evt-2001`, nhưng connection đứt khi broker đang xử lý:

```mermaid
sequenceDiagram
    autonumber
    participant A as Business service
    participant B as RabbitMQ
    participant Q as Durable queue
    A->>B: Publish evt-2001, mandatory=true
    B->>Q: Đã đưa vào queue
    B--xA: ACK bị mất do connection đứt
    Note over A: Không biết ACK có tới hay không
    A->>B: Retry evt-2001 sau reconnect
    B->>Q: Có thể đưa thêm một bản cùng eventId
    B-->>A: Publisher confirm ACK
```

Nhìn từ publisher, **timeout hoặc connection shutdown không chứng minh message chưa vào queue**. Broker có thể đã xác nhận nhưng frame ACK bị mất trên đường truyền. Nếu retry ngay với một `eventId` mới và consumer không idempotent, dữ liệu nghiệp vụ có thể bị tạo trùng.

Vì vậy:

- Giữ **business `eventId` ổn định** qua retries.
- Tạo **`publishAttemptId` mới** cho correlation mỗi lần publish.
- Ghi trạng thái attempt `UNKNOWN` để đối soát; không tự khẳng định đã gửi hay chưa gửi.
- Nếu dùng outbox, retry từ bản ghi gốc sau khi đánh giá trạng thái và chính sách backoff.
- Consumer phải khử trùng bằng `eventId` hoặc khóa nghiệp vụ thích hợp; nếu ID chỉ duy nhất theo tenant, khóa dedup nên bao gồm tenant.

### 11.2. Chiến lược theo từng kết quả

| Kết quả attempt | Nên làm | Không nên làm |
|---|---|---|
| `ROUTED_AND_CONFIRMED` | Đánh dấu broker-accepted với phạm vi routing đã kiểm tra; tiếp tục theo dõi consumer nếu SLA yêu cầu | Đánh dấu business completed chỉ từ publisher ACK |
| `UNROUTABLE_CONFIRMED` | Cảnh báo routing, xác minh exchange/key/binding/vhost, sửa topology rồi mới retry/replay | Retry ngay cùng key sai trong vòng lặp |
| `NACKED` | Ghi failure/reconciliation, retry có giới hạn theo lỗi và broker health | Giả định broker chắc chắn chưa ghi bất kỳ bản nào |
| `UNKNOWN` | Tạm ngừng hoặc giới hạn retries, recreate channel generation đúng cách, reconcile durable outbox | Coi timeout là “không gửi” và phát event ID mới |
| Route qua alternate exchange | Theo dõi parking queue, thông báo lỗi business routing nếu phù hợp | Coi không có return là đã tới business queue |

Với một event có ý nghĩa quan trọng, **không dùng RAM-only retry queue vô hạn**. Khi broker chậm, tăng batch/heap không làm nghiệp vụ an toàn hơn; cần bounded in-flight, byte budget, admission control và nơi lưu bền như outbox.

### 11.3. Transactional outbox giữ nguyên ý nghĩa sự kiện

Khi ứng dụng tạo order trong database và cần publish event:

```mermaid
sequenceDiagram
    autonumber
    participant API as Order API
    participant DB as Orders DB + Outbox
    participant D as Outbox dispatcher
    participant MQ as RabbitMQ
    participant C as Consumer
    API->>DB: Commit order + event outbox (một DB transaction)
    D->>DB: Lấy batch hữu hạn pending events
    D->>MQ: Publish mandatory, correlation attempt ID
    alt Có route và broker confirm ACK
        MQ-->>D: Confirm ACK, không return
        D->>DB: Đánh dấu accepted by broker
    else Không route
        MQ-->>D: basic.return(NO_ROUTE)
        MQ-->>D: Confirm ACK
        D->>DB: Đánh dấu routing failure để điều tra
    end
    MQ->>C: Deliver nếu có queue đích
    C->>C: Commit nghiệp vụ idempotent
    C-->>MQ: Consumer acknowledgement
```

Outbox giúp không mất sự kiện chỉ vì process crash sau khi commit database. Tuy nhiên, mark `sent` trong outbox nên dựa trên **kết quả đã được broker xác nhận và không bị return** (trong phạm vi routing chấp nhận được); không dựa trên việc lời gọi `basicPublish` hoặc `RabbitTemplate.convertAndSend` trả về.

Khi yêu cầu “message vào **đúng queue**”, outbox dispatcher cần được kết hợp với **hợp đồng topology** (exchange, binding/queue được quản lý và kiểm thử), vì absence of return không cho biết tên queue đích. Có thể tách trạng thái `BROKER_ACCEPTED`, `DELIVERED_TO_BUSINESS` và `BUSINESS_COMPLETED` nếu hệ thống có callback nghiệp vụ từ consumer.

### 11.4. Publisher confirms khác consumer acknowledgements

Một kiến trúc giao tin cậy vẫn cần:

1. Exchange, queue, binding đúng vhost và quyền.
2. Queue durable và persistent messages khi dùng classic; hoặc quorum queue phù hợp replication/quorum để chịu lỗi node.
3. Publisher **mandatory + returns + confirms** để nhận biết broker chấp nhận và có ít nhất một đường routing.
4. Consumer manual ack hoặc Spring AUTO ack **sau khi commit**.
5. Idempotency (inbox/unique constraint) để chịu publisher retry hoặc consumer redelivery.
6. Retry có backoff, DLX/DLQ và cảnh báo nếu nghiệp vụ không xử lý được.

Không chọn giữa returns và confirms như hai giải pháp thay thế: **chúng bổ sung cho nhau**.

## 12. Lab Management UI: tự tạo các trường hợp sai định tuyến

### 12.1. Chuẩn bị môi trường

Chạy trên RabbitMQ **lab riêng**, có Management UI (môi trường local thường ở `http://localhost:15672` khi plugin management được bật), Java Client/Spring AMQP và user có quyền `configure`, `write`, `read` trên cùng vhost.

**Không thử xóa, purge hoặc đổi exchange type trên môi trường sản xuất.** Đặt tên exchange/queue riêng cho bài; không gửi payload chứa dữ liệu khách hàng thật hoặc token.

Trong UI, chọn vhost và tạo:

```text
Exchange:  lab.mandatory.orders.x   type=direct, durable=true
Queue:     lab.mandatory.orders.q   durable=true
Binding:   lab.mandatory.orders.x --[orders.created]-->
           lab.mandatory.orders.q
```

Đảm bảo chưa có consumer đang chạy khi muốn quan sát số `Ready` tăng; một consumer có thể ACK ngay khiến queue trống dù routing đúng.

### 12.2. Phép thử A — Routing key đúng, mandatory=true

1. Chạy chương trình `MandatoryConfirmLab` hoặc publisher có callback tương đương.
2. Publish message với `exchange=lab.mandatory.orders.x`, `routingKey=orders.created`, `mandatory=true`.
3. Ghi `messageId/eventId`, kết quả return và publisher confirm.
4. Kiểm tra `lab.mandatory.orders.q` nhận message, khi không có consumer/TTL/limit ảnh hưởng.

**Dự kiến:** Không có `basic.return`; broker confirm ACK. Điều này nói có đường routing tới queue, **chưa nói consumer đã xử lý**.

### 12.3. Phép thử B — Typo routing key, mandatory=true

1. Giữ topology nguyên vẹn.
2. Publish `orders.cretaed` (cố ý viết sai) với `mandatory=true`.
3. Quan sát callback return có mã `312 NO_ROUTE`, exchange và routing key tương ứng.
4. Quan sát publisher **vẫn có thể nhận ACK**.
5. Queue nghiệp vụ không tăng vì message typo.

**Dự kiến:** Phân loại `UNROUTABLE_CONFIRMED`, không đánh dấu publish thành công tới business queue. Đây là lý do dùng **return + confirm cùng lúc**.

### 12.4. Phép thử C — Cùng typo nhưng mandatory=false

1. Gửi `orders.cretaed` với `mandatory=false`, vẫn bật confirm mode.
2. Theo dõi return callback và publisher confirm.
3. Kiểm tra queue nghiệp vụ.

**Dự kiến:** Không return, broker có thể confirm ACK, message không vào queue. Thí nghiệm cho thấy **confirm đơn lẻ không phát hiện NO_ROUTE**. Nếu dùng Management UI nút Publish message, cần đọc chính xác tùy chọn mandatory mà UI của phiên bản đang dùng cho phép; để kiểm thử chuẩn, dùng Java client hoặc Spring AMQP có callback.

### 12.5. Phép thử D — Exchange không tồn tại

Trong một **channel riêng của lab**, publish tới `lab.mandatory.exchange.not-exist` (không khai báo). Quan sát lỗi protocol/channel và logs.

**Dự kiến:** Lỗi `NOT_FOUND` và channel có thể đóng, **không phải** return `NO_ROUTE` thông thường. Không tiếp tục dùng channel đã bị đóng cho lượt publish khác; tạo channel mới sau khi sửa topology.

### 12.6. Phép thử E — Có alternate exchange, không return

Tạo **hai exchange mới** để không sửa arguments của exchange đang có:

```java
import com.rabbitmq.client.BuiltinExchangeType;
import java.util.Map;

channel.exchangeDeclare(
    "lab.ae.fallback",
    BuiltinExchangeType.FANOUT,
    true
);
channel.queueDeclare(
    "lab.ae.parking.q", true, false, false, null
);
channel.queueBind(
    "lab.ae.parking.q", "lab.ae.fallback", ""
);
channel.exchangeDeclare(
    "lab.ae.primary",
    BuiltinExchangeType.DIRECT,
    true,
    false,
    Map.of("alternate-exchange", "lab.ae.fallback")
);
```

Khi publish message với routing key không có binding trực tiếp ở `lab.ae.primary`, `mandatory=true` và confirms:

- Message có thể được route qua AE tới `lab.ae.parking.q`.
- Publisher confirm ACK, **không có `basic.return`** nếu AE tìm được queue đích.
- Message **không tới queue nghiệp vụ trực tiếp** vì không có binding phù hợp ở exchange chính.

Đây là tình huống “**không return nhưng không đúng business destination**”. Queue AE cần theo dõi số lượng, phân loại lỗi, quyền xem/replay và chính sách giữ dữ liệu.

### 12.7. Phép thử F — Binding sai nhưng vẫn có queue nhận

Tạo thêm queue `lab.mandatory.unexpected.q`, rồi cố ý bind routing key `orders.updated` vào queue này. Publish `orders.updated` với mandatory và confirms, trong khi bài toán mong đợi service `orders.audit.q` nhận.

**Dự kiến:** Broker vẫn có một queue đích nên **không return**; confirm ACK vẫn có thể đến. Kết quả không thể hiện ý nghĩa nghiệp vụ “đã vào audit queue”, chỉ nói có route. Muốn phát hiện phải kiểm tra **topology contract** hoặc xác nhận từ consumer nghiệp vụ.

### 12.8. Bảng kiểm kết quả lab

| Bài thử | Có queue đích? | Mandatory | Return? | Confirm kỳ vọng | Nhận định |
|---|---|---|---|---|---|
| A: đúng key | Có | true | Không | ACK | Có đường routing |
| B: typo key | Không | true | `NO_ROUTE` | Vẫn có thể ACK | Unroutable |
| C: typo key | Không | false | Không | Vẫn có thể ACK | Confirm không đủ |
| D: exchange không tồn tại | Không áp dụng | true | Không theo NO_ROUTE thông thường | Channel error | Lỗi topology |
| E: AE đưa vào parking queue | Có qua AE | true | Không | ACK | Có route, nhưng không phải business queue |
| F: binding tới queue không mong đợi | Có | true | Không | ACK | Sai đích nghiệp vụ, mandatory không phát hiện |

Chú ý: metrics của RabbitMQ Management UI thường được cập nhật theo chu kỳ, consumer có thể ACK rất nhanh, và TTL/queue limits có thể làm các chỉ số biến động. Đừng dùng `Ready=0` như bằng chứng duy nhất của unroutable; luôn ghép **return/confirm + topology + deliver/ack metrics**.

## 13. Quan sát, cảnh báo và chẩn đoán routing failure

### 13.1. Metrics tối thiểu tại publisher

| Metric đề xuất | Ý nghĩa | Cảnh báo gợi ý |
|---|---|---|
| `publisher.publish.attempts` | Tổng số lượt publish đã thử gửi | Lưu lượng bất thường hoặc tăng đột biến |
| `publisher.confirm.ack` | Số lượt được broker ACK | Tỷ lệ thấp hơn publish attempts trong thời gian dài |
| `publisher.confirm.nack` | Số lượt bị broker NACK | Tăng dù broker trước đó khỏe |
| `publisher.return.no_route` | Số message mandatory bị return do không route | **Bất kỳ tăng mới** sau deploy topology đáng điều tra |
| `publisher.confirm.latency` p50/p95/p99 | Thời gian từ publish đến broker confirm | p99 tăng, queue/quorum/disk/network có vấn đề |
| `publisher.pending.count` | Số publish chưa có kết quả cuối | Tiệm cận in-flight window |
| `publisher.pending.bytes` | Số byte đang chờ broker xác nhận | Tiệm cận memory budget |
| `publisher.confirm.timeout` | Số attempt chuyển `UNKNOWN` | Tăng cùng connection churn hoặc alarm |
| `publisher.route.accepted` | ACK không return, theo định nghĩa route đã biết | Đối chiếu với traffic business queue |
| `publisher.route.unroutable` | Return kết hợp confirm để ghi lỗi routing | Bất kỳ giá trị bất thường |
| `publisher.return.unmatched` | Return không ghép được attempt correlation | Có bug callback/ID hoặc đăng ký sai |

Đây là **tên metric khuyến nghị do ứng dụng xuất**, không phải tuyên bố RabbitMQ có sẵn tất cả các tên này. Không dùng `eventId` hoặc `attemptId` làm label của mọi time series vì cardinality quá lớn. Đưa ID vào structured logs/traces có quyền truy cập, masking và retention thích hợp.

### 13.2. Từ Management UI và broker

Quan sát song song:

- Exchange/routing: loại exchange, binding, vhost, publish rate và các counter returned/unroutable nếu phiên bản UI hoặc exporter hỗ trợ.
- Queue: `messages_ready`, `messages_unacknowledged`, consumer count, deliver/ack rate, TTL, overflow, DLX và tình trạng lưu trữ.
- Connection/channel: reconnect, publisher confirms, channel errors (`NOT_FOUND`, `PRECONDITION_FAILED`, `ACCESS_REFUSED`) và `connection.blocked`.
- Node/cluster: disk/memory alarms, network partitions, quorum queue leader/replica health và confirm latency.
- Alternate exchange: parking queue depth, tuổi message chờ xử lý, số bản được replay và kết quả sau replay.

Với `mandatory=true`, nếu application log số `basic.return` tăng đột ngột sau khi triển khai một routing key mới, cần ưu tiên kiểm tra **topology migration** (đã tạo binding chưa, đúng vhost/queue name chưa) trước khi chỉ tăng số publisher threads.

### 13.3. Chẩn đoán theo triệu chứng

| Triệu chứng | Khả năng cao cần kiểm tra | Cách phân biệt |
|---|---|---|
| Confirm ACK, không message trong queue | Unroutable không mandatory, consumer ACK nhanh, TTL/overflow, queue sai hoặc AE | Kiểm tra mandatory/returns, binding, AE và metrics deliver/ack |
| Return `312 NO_ROUTE` rồi confirm ACK | Exchange hợp lệ, không có queue đích phù hợp | Kiểm tra routing key, binding key, exchange type và vhost |
| Không return nhưng business queue vẫn trống | Có route tới queue khác/AE hoặc consumer đã tiêu thụ | Kiểm tra topology contract, queue AE và consumer delivery |
| Confirm future mãi chưa hoàn tất | Broker/network/channels gặp sự cố, callbacks chưa thiết lập đúng | Theo dõi connection, alarms, timeout và pending state |
| NACK dù routing đúng | Broker không xác nhận publish, có thể có lỗi nội bộ hoặc áp lực lưu trữ | Xem broker logs, queue limits và trạng thái node |
| `NOT_FOUND` và channel đóng | Publish tới exchange không tồn tại | Khai báo topology trước khi gửi, đúng vhost |
| `PRECONDITION_FAILED` khi declare | Exchange/queue có thuộc tính không tương đương | Migration topology thay vì tái khai báo khác type |
| Return callback ghép sai message | Nhiều attempt cùng `correlationId`, thiếu ID hoặc map không thread-safe | Tạo attempt ID duy nhất, ghép return theo property và confirm theo seq |
| Confirm `multiple=true` làm pending không giảm | Code chỉ xóa một sequence | Xóa tất cả sequence chưa confirm trong khoảng tương ứng |
| CPU/heap publisher tăng khi broker chậm | Pending future/payload hoặc executor queue không giới hạn | Bounded in-flight count/bytes, backpressure về nguồn |
| Consumer xử lý trùng | Publisher retry sau lost confirm hoặc consumer redelivery | `eventId`, transactional inbox và ack sau commit |

### 13.4. Một quy trình điều tra tối thiểu

Khi nghe báo “publisher báo gửi thành công nhưng consumer không có event”, hãy kiểm tra theo thứ tự:

1. Log publish attempt có **exchange, routing key, vhost, event ID, attempt ID** không?
2. Publisher đã bật **confirm mode, mandatory và return callback** hay chưa?
3. Kết quả cuối là `ACK+NO_RETURN`, `ACK+RETURN`, `NACK` hay `UNKNOWN`?
4. Exchange có tồn tại trong **đúng vhost**; binding key có khớp theo quy tắc direct/topic/fanout không?
5. Có **alternate exchange** hoặc exchange-to-exchange routing đưa message tới queue khác không?
6. Queue business có nhận delivery và consumer đã ACK, hoặc message bị TTL/overflow/DLX không?
7. Có channel error, quyền bị từ chối, broker alarm hoặc quorum leader transition không?
8. Nếu event thiếu ở database nghiệp vụ, consumer có lỗi xử lý, DLQ, retry hoặc thiếu idempotency không?

Không có bước nào được thay thế hoàn toàn bằng “đợi vài giây rồi nhìn `Ready`”: queue có thể trống ngay cả khi routing hoàn toàn đúng.

## 14. Bảo mật, tenant và tính đúng của topology

### 14.1. Mandatory không xác thực người gửi

Một publisher có thể gửi routing key `tenants.acme.orders.created` mặc dù request HTTP thực tế thuộc tenant `nova`, nếu application chỉ nối dữ liệu người dùng tùy ý thành key. RabbitMQ sẽ **route theo routing key**, không đọc JWT hay tự đối chiếu `tenantId` trong JSON body.

Mandatory không phát hiện tình huống này nếu đã có queue đích `acme`: message vẫn có route, không return, confirm có thể ACK. Cần:

- Lấy tenant identity từ **authentication/authorization context đã kiểm chứng**.
- Chuẩn hóa tenant key, không để người dùng tự chèn dấu `*`/`#` hoặc các segment ảnh hưởng wildcard.
- Dùng vhost/RabbitMQ permissions và **topic permissions** nếu phù hợp để giảm quyền publish/consume quá rộng.
- Consumer kiểm tra tenant ID, schema, quyền truy cập downstream và tách dữ liệu đúng tenant.
- Kiểm thử integration các binding và routing key theo hợp đồng của từng ứng dụng.

### 14.2. Returned message có thể chứa dữ liệu nhạy cảm

`basic.return` chứa **body gốc**; nếu callback log `new String(returned.getBody())`, dữ liệu khách hàng, token hoặc thông tin thanh toán có thể lộ qua logs, traces và SIEM.

Để điều tra routing:

```text
NÊN log: attemptId, eventId, exchange, routingKey đã scrub,
         replyCode, replyText, thời điểm, correlation trace.

KHÔNG log: plaintext password, full AMQP URI, API token,
           body của message nhạy cảm hoặc thông tin định danh
           không cần thiết.
```

Khi cần giữ message để replay, một **parking queue/alternate exchange** hoặc outbox có quyền truy cập và retention phù hợp an toàn hơn việc giữ toàn bộ returned body trong heap/log không kiểm soát.

### 14.3. Topology contracts là lớp kiểm chứng bổ sung

Trong deployment có nhiều producer/consumer, nên kiểm thử trước hoặc trong rollout:

1. Exchange đúng tên, type, durable và vhost.
2. Queue đích tồn tại, có đúng loại classic/quorum/stream cần thiết.
3. Binding key chính xác; khi dùng topic, wildcard không quá rộng hoặc quá hẹp.
4. Alternate exchange có được chủ động cấu hình hay không, parking queue có ai quản lý.
5. Publisher có quyền `write`; consumer có quyền `read`; provisioning có quyền `configure` tối thiểu.
6. Integration test publish một event hợp lệ với unique ID, quan sát **đúng queue mong đợi**, không chỉ đợi confirm ACK.

Với các hệ thống có quy định “event phải đến **hai queue**”, điều kiện `no return` là **không đủ**. Cần kiểm tra topology và/hoặc có tín hiệu nhận/xử lý từ hai downstream tương ứng.

## 15. Những nhầm lẫn thường gặp

| Nhận định sai | Điều đúng |
|---|---|
| “Publisher ACK nghĩa là đã vào queue.” | ACK có thể xuất hiện cho message unroutable; cần mandatory + return để phát hiện không có đích. |
| “Một message bị `basic.return` sẽ luôn bị `basic.nack`.” | Message returned có thể được confirm **ACK** bình thường. |
| “Nếu `mandatory=true`, message không route sẽ chờ đến khi có binding.” | Broker trả lại message; không tự giữ để chờ binding hoặc retry. |
| “Bật `publisher-returns` là đủ.” | Cần mandatory flag và xử lý return; để phân loại cuối còn cần correlated confirms. |
| “Nếu không có return thì message đã vào queue A.” | Có thể vào queue B hoặc alternate exchange. |
| “Confirm ACK nghĩa consumer đã commit.” | Consumer acknowledgement là cơ chế khác và diễn ra sau delivery. |
| “`basic.return` chứa publish sequence number.” | Return có properties/body/key; phải ghép qua attempt correlation, không dựa trực tiếp vào confirm tag. |
| “`multiple=true` xác nhận một publish.” | Phải xử lý mọi publish sequence chưa confirm ≤ tag trên channel. |
| “Gọi `basicPublish` không ném exception nghĩa broker đã ACK.” | Lời gọi client và broker confirm là hai mốc khác nhau. |
| “Timeout xác nhận chắc chắn chưa có message ở broker.” | Kết quả có thể đã thành công nhưng confirm bị mất. |
| “Exchange không tồn tại sẽ phát `NO_ROUTE`.” | Có thể đóng channel với `NOT_FOUND`, khác exchange hợp lệ không có binding. |
| “DLX và alternate exchange là một.” | AE áp dụng ở exchange khi route ban đầu thất bại; DLX áp dụng khi message rời queue theo nguyên nhân dead-letter. |
| “Quorum queue giải quyết sai routing key.” | Quorum cải thiện durability/replication, không đổi quy tắc routing. |
| “Dùng mandatory thì không cần integration tests.” | Mandatory không phát hiện queue sai nhưng vẫn có route, sai tenant hoặc thiếu một trong nhiều queue bắt buộc. |

## 16. Câu hỏi tự đánh giá và checklist triển khai

### 16.1. Tình huống

**Câu 1.** Publisher gửi `orders.created` tới direct exchange có binding `orders.created`; mandatory bật, confirm ACK, không có return. Có thể khẳng định gì?

**Đáp án:** Broker đã chấp nhận publish theo confirms và message có ít nhất một đường routing nếu returns được cấu hình đúng. Không khẳng định consumer đã xử lý hoặc tất cả queue nghiệp vụ dự kiến đều nhận.

**Câu 2.** Publisher gửi `orders.cretaed`, mandatory bật, nhận `basic.return(312 NO_ROUTE)` rồi confirm ACK. Có phải gửi thành công?

**Đáp án:** Không thành công theo mục tiêu chuyển message tới queue. Đây là **UNROUTABLE_CONFIRMED**, dù broker đã ACK quá trình publish. Phải điều tra/sửa routing key hoặc binding, rồi retry/replay có kiểm soát.

**Câu 3.** Publisher gửi đúng routing key nhưng `mandatory=false`, nhận confirm ACK. Có chắc có queue nhận?

**Đáp án:** Không. Exchange có thể không có binding và broker vẫn ACK. Bật mandatory + return callback để phát hiện trường hợp không có đích.

**Câu 4.** Exchange chính có AE tới parking queue. Publisher gửi sai routing key, mandatory bật, không return và confirm ACK. Sai ở đâu?

**Đáp án:** Không nhất thiết có lỗi giao thức. AE có thể đã route message tới parking queue. **Không return không có nghĩa business queue đúng**; phải theo dõi AE và hợp đồng đích nhận.

**Câu 5.** Một channel gửi 20 message. Confirm `basic.ack(tag=20,multiple=true)` đến; một return đã đánh dấu attempt seq=17. Phân loại thế nào?

**Đáp án:** Mọi pending sequence ≤ 20 được confirm ACK. Attempt seq=17 là **UNROUTABLE**; những attempt còn lại không bị return và có route thì **ROUTED_AND_CONFIRMED**. Không coi toàn batch thành công chỉ vì confirm `multiple=true`.

**Câu 6.** Application đã publish nhưng mất kết nối trước khi nhận confirm. Có thể retry ngay với `eventId` mới để tránh duplicate?

**Đáp án:** Không. Dùng event ID nghiệp vụ **giữ nguyên**, attempt ID mới, reconcile outbox và consumer idempotency. Broker có thể đã ghi lần publish đầu.

**Câu 7.** Publisher không thấy return nhưng user nói service audit không nhận. Chỉ dựa vào confirms/returns có kết luận audit bị lỗi không?

**Đáp án:** Chưa. Message có thể vào queue khác/AE, đã được tiêu thụ, hết TTL hoặc lỗi ở consumer. Kiểm tra đúng topology contract và đường consumer/DB nghiệp vụ.

**Câu 8.** Vì sao phải tránh ghi toàn bộ returned body vào log?

**Đáp án:** `basic.return` có thể mang dữ liệu cá nhân, token hoặc nội dung giao dịch. Log metadata đã scrub/correlation là đủ cho nhiều bước chẩn đoán; dữ liệu replay cần kho lưu có kiểm soát.

### 16.2. Checklist trước production

- [ ] Publisher dùng đúng **exchange, routing key, vhost**; topology có integration tests và quy trình provisioning.
- [ ] Bật **`mandatory=true`** cho mọi publish cần phát hiện không route, và có return listener/callback.
- [ ] Bật **publisher confirms** (correlated nếu gửi bất đồng bộ), xử lý `ack`, `nack` và `multiple=true`.
- [ ] Trạng thái returned được ghép vào **đúng publish attempt** trước khi xử lý confirm kết quả cuối.
- [ ] Không xem `ACK + RETURN` là successful business routing.
- [ ] Đã kiểm tra **alternate exchange**, parking queue và trường hợp binding tới queue sai.
- [ ] Có **business event ID ổn định** và **attempt ID riêng** cho mỗi retry; không lẫn sequence number giữa channels.
- [ ] Timeout/connection failure được đánh dấu `UNKNOWN`, có reconcile/controlled retry chứ không retry mù.
- [ ] Có in-flight count/byte limits và bounded ingress/outbox dispatcher, không tạo buffer RAM vô hạn.
- [ ] Consumer ACK sau commit và có idempotency/inbox; publisher confirm không thay thế consumer ack.
- [ ] Ghi metric returns, confirm ACK/NACK, latency, pending, channel errors, DLQ/AE và queue delivery.
- [ ] Không log payload returned nhạy cảm, không lộ credentials; vhost permissions/TLS phù hợp.
- [ ] Đã chạy thí nghiệm đúng key, typo key, mandatory off, exchange mất, AE và binding sai trên **lab riêng**.

### 16.3. Tài liệu tham khảo

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): phạm vi xác nhận của publisher, thứ tự return và confirm, cách xử lý sequence number.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): routing, mandatory messages, publishers và xử lý unroutable.
- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges): loại exchange, bindings, default exchange và alternate exchanges.
- [RabbitMQ — Reliability](https://www.rabbitmq.com/docs/reliability): lỗi connection, confirms chưa nhận và tình huống retry tạo trùng.
- [Spring AMQP — Correlated Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html): `RabbitTemplate`, `CorrelationData`, returned messages và confirms.

**Kết luận:** **`mandatory`/returns trả lời câu hỏi message có được route tới queue nào hay không; publisher confirms trả lời broker đã chấp nhận lần publish thế nào.** Một returned message vẫn có thể đi cùng confirm ACK. Vì vậy cần ghép **return theo attempt ID** với **confirm theo publish sequence number**, phân biệt các trạng thái `ROUTED_AND_CONFIRMED`, `UNROUTABLE`, `NACKED`, `UNKNOWN`. Cuối cùng, không có return chỉ chứng minh có route, **không bảo đảm đúng queue nghiệp vụ hoặc consumer đã commit**. Kết hợp topology contracts, outbox, idempotency, giới hạn tải và giám sát để phát hiện sai định tuyến mà không đánh mất tính đúng khi gặp sự cố.
