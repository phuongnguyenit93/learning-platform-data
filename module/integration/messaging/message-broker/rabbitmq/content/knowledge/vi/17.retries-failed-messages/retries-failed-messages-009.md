# Gửi lại sang queue lỗi và kiểm chứng kết quả publish

Giả sử consumer của dịch vụ hóa đơn nhận sự kiện `invoice.created`, đã thử gọi một API ba lần nhưng vẫn thất bại. Để không chặn các hóa đơn khác, ứng dụng quyết định chuyển sự kiện sang **queue lỗi** (`error queue`/`parking queue`) để vận hành kiểm tra và xử lý lại sau. Code dưới đây nhìn rất ngắn:

~~~java
// PHẢN VÍ DỤ: không dùng làm quy trình đáng tin cậy.
rabbitTemplate.convertAndSend("errors.x", "invoice.failed", message);
channel.basicAck(deliveryTag, false);
~~~

Vấn đề là `convertAndSend` hoặc `basicPublish` **trả về mà không ném exception** chưa chứng minh RabbitMQ đã lưu message ở queue lỗi. Exchange có thể không có binding, target queue có thể đầy hoặc bị từ chối, broker có thể đóng channel, hoặc kết nối mất đúng lúc cần nhận xác nhận. Nếu ACK message gốc quá sớm, bạn có thể **mất cả bản gốc lẫn bản ở queue lỗi**.

Ngược lại, nếu broker đã xác nhận bản ở queue lỗi nhưng ứng dụng bị crash **trước khi ACK message gốc**, message gốc có thể được giao lại. Lần chạy tiếp theo sẽ **publish thêm một bản vào error queue**. Đây là vấn đề **at-least-once và idempotency**, không phải lỗi của một lệnh AMQP cụ thể.

Bài thuộc chương **Thử lại và thông điệp lỗi** của module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ**. Trong bối cảnh hệ thống nhắn tin bất đồng bộ với RabbitMQ (exchange, queue, binding, routing, Java/Spring AMQP), nội dung tập trung vào **gửi lại message lỗi và kiểm chứng kết quả publish**, phối hợp publisher confirms, mandatory returns, consumer acknowledgement, retry, dead-letter, quorum queue, điều tiết tải, bảo mật và vận hành cluster.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **broker dead-letter qua DLX** với **application republish** sang exchange/queue lỗi.
2. Giải thích vì sao `basicPublish` và `RabbitTemplate.convertAndSend` không đồng nghĩa **message đã lưu ở queue đích**.
3. Phân biệt **publisher confirm ACK**, **confirm NACK**, **mandatory return**, **channel exception** và **timeout/UNKNOWN**.
4. Sắp xếp đúng thứ tự **publish bản lỗi → kiểm tra confirms/returns → ACK bản gốc**, hiểu rõ giới hạn atomicity.
5. Phân tích các cửa sổ crash dẫn tới **mất message**, **duplicate** hoặc **chưa biết kết quả**.
6. Xây dựng ví dụ Java Client có hai channel, error exchange/queue bền và publisher confirms.
7. Cấu hình Spring AMQP **`RepublishMessageRecovererWithConfirms`** trong listener retry.
8. Thiết kế lab kiểm tra **happy path, thiếu binding, target queue từ chối, crash sau confirm và mất kết nối**.
9. Biết khi nào nên dùng **quorum queue at-least-once dead-lettering**, outbox, idempotency và reconciliation.

## 2. Ba khái niệm dễ bị trộn lẫn

| Khái niệm | Ai thực hiện? | Kết quả cần kiểm chứng |
| --- | --- | --- |
| **Consumer NACK/reject, `requeue=false`** | Consumer yêu cầu broker xử lý delivery đã nhận | Broker sẽ loại hoặc dead-letter **nếu source queue có DLX hợp lệ** |
| **Broker DLX/dead-lettering** | RabbitMQ tự republish message **đã ở source queue** qua dead-letter exchange | Target có nhận được không phụ thuộc topology và dead-letter strategy |
| **Application republish vào error exchange** | Java/Spring consumer đóng vai trò **publisher mới** | Phải bật publisher confirms, xử lý returns/UNKNOWN, rồi quyết định ACK source |

~~~mermaid
flowchart TD
    Q[("orders.work.q")] --> C{"Consumer xử lý"}
    C -->|"Thành công"| OK["Commit nghiệp vụ<br/>→ ACK source"]
    C -->|"Lỗi có thể retry"| R["Backoff/retry có giới hạn"]
    C -->|"Lỗi terminal"| D{"Chọn cách chuyển lỗi"}
    D -->|"Broker-driven"| DLX["Reject, requeue=false<br/>→ source DLX"]
    D -->|"Application-driven"| PUB["Publish tới errors.x<br/>→ confirm + return check"]
    PUB -->|"Target được broker xác nhận"| ACK["ACK source"]
    PUB -->|"NACK / return / UNKNOWN"| HOLD["KHÔNG ACK source sớm<br/>đưa vào recovery policy"]
~~~

**Cảnh báo:** `basicReject(tag,false)` **không phải** câu lệnh “gửi đảm bảo tới DLQ”. Nó chỉ yêu cầu broker không requeue delivery. Nếu queue không có DLX, target thiếu binding hoặc chiến lược dead-letter không bảo đảm chuyển đích, message có thể bị loại.

## 3. Topology cơ bản: source queue và error queue

Một luồng application republish nên có các thành phần tách biệt:

~~~mermaid
flowchart LR
    P["Publisher chính"] --> I{"invoices.x"}
    I -->|"invoice.created"| S[("invoices.work.q")]
    S --> C["Invoice consumer"]
    C -->|"Sau max retries"| EP["Error publisher<br/>confirms + mandatory"]
    EP --> E{"invoices.errors.x"}
    E -->|"invoice.failed"| D[("invoices.errors.q<br/>durable")]
    D --> O["Operator / repair worker<br/>có audit"]
    EP -.->|"Confirm ACK/NACK,<br/>basic.return"| EP
    C -.->|"ACK source sau khi<br/>error publish được xác nhận"| S
~~~

Điều kiện tối thiểu để mô hình này có ý nghĩa:

- **Source queue**, **error queue** và exchanges đã khai báo, bindings khớp routing key.
- Error queue **durable**, message republish có `deliveryMode=2` (`PERSISTENT`) khi cần tồn tại sau restart; còn phải xét mức bảo đảm theo queue type.
- Publisher dùng **confirm mode**; với `mandatory=true` và **return handler** để phát hiện không route tới queue nào.
- Source consumer dùng **manual ACK** hoặc listener container có semantics ACK theo kết quả recoverer.
- **Event ID ổn định** qua các lần publish/retry để target consumer hoặc quá trình replay loại duplicate.
- Có **retry budget, timeout, rate limit**, monitoring và phương án khi error exchange/queue bị lỗi.

Đừng nhầm **đã publish vào exchange** với **đã vào queue lỗi**. Exchange định tuyến; nó không phải một queue lưu message vĩnh viễn.

## 4. Publisher confirms xác nhận điều gì?

Trong AMQP 0-9-1, publishing channel bật confirm mode bằng `confirmSelect()` **trước khi publish**. Broker sau đó gửi:

- **`basic.ack` (publisher confirm ACK)**: broker đã tiếp nhận/xử lý publish theo semantics của các queue được route tới.
- **`basic.nack` (publisher confirm NACK)**: publish attempt không được broker chấp nhận theo điều kiện lỗi; có thể có phần route đã được nhận trong trường hợp nhiều queue.
- **Không nhận confirm trong timeout**: kết quả **UNKNOWN**, không được giả định ACK hay NACK.

Với **persistent message đến durable queue**, confirm ACK thường được gửi sau khi broker đã bảo đảm persisting theo semantics queue; với **quorum queue**, còn cần quorum members chấp nhận. Nhưng publisher confirm **không** xác nhận error consumer đã xử lý, không phải kết quả transaction database và không thay backup/reconciliation.

### Một publish đi tới nhiều queue

Nếu `errors.x` route tới hai queue nhưng **một queue từ chối** (chẳng hạn `overflow=reject-publish`), một confirm NACK **không có nghĩa** bản message chưa đến queue còn lại. Ứng dụng retry cùng `eventId` có thể tạo duplicate ở queue đã nhận.

## 5. `mandatory` và publisher returns: vì sao ACK chưa đủ?

Nếu exchange **tồn tại** nhưng không có binding dẫn tới queue nào và publisher không dùng `mandatory`, RabbitMQ có thể bỏ message mà vẫn gửi **publisher confirm ACK** vì exchange đã xử lý xong publish.

Với `mandatory=true`, broker gửi **`basic.return`** cho publish **không route được tới queue nào**, và sau đó vẫn có thể gửi **publisher confirm ACK**. Theo RabbitMQ, khi message được return theo mandatory, **return được gửi trước confirm** của publish ấy.

~~~mermaid
sequenceDiagram
    participant P as Error publisher
    participant B as RabbitMQ
    participant E as errors.x
    P->>B: basic.publish(mandatory=true)
    B->>E: Route
    Note over E: Không có queue nào khớp binding
    B-->>P: basic.return(NO_ROUTE)
    B-->>P: publisher basic.ack
    Note over P: Kết quả là UNROUTABLE,<br/>không phải stored safely
~~~

| Tín hiệu | Cách hiểu | Hành động với source delivery |
| --- | --- | --- |
| Confirm **ACK**, **không return**, route/queue đúng | Error publish được broker chấp nhận | Có thể ACK source sau kiểm tra khác |
| Confirm **ACK** **và return** | Exchange xử lý nhưng **không có queue đích** | **Không ACK source** dựa trên lần publish này |
| Confirm **NACK** | Broker không xác nhận việc nhận đầy đủ | Giữ trách nhiệm với source, retry có kiểm soát |
| Channel đóng vì exchange không tồn tại | Lỗi publish/protocol, không phải basic.return | Giữ source, sửa topology/permission |
| Timeout/mất connection | **UNKNOWN** | Không tự khẳng định thất bại, tránh ACK sớm; dự phòng duplicate |

**`mandatory=true` không phải phép kiểm tra cho mọi tình huống target đã lưu bền.** Nó chủ yếu phát hiện **không route được tới queue nào**; còn queue đầy/reject, disk/quorum lỗi cần publisher confirms và broker monitoring.

## 6. Trình tự bàn giao đúng cho application republish

~~~mermaid
sequenceDiagram
    participant S as Source queue
    participant C as Source consumer
    participant E as Error exchange / queue
    C->>S: Nhận delivery D, autoAck=false
    C->>C: Xử lý thất bại sau retry budget
    C->>E: Publish error record (mandatory, persistent)
    E-->>C: Return? Confirm ACK/NACK?
    alt ACK confirm và không return
        C->>S: basicAck(D.deliveryTag,false)
    else NACK / return / UNKNOWN
        C->>C: Không xác nhận source thành công
        Note over C,S: Đưa vào recovery có backoff,<br/>có thể requeue hoặc đóng channel
    end
~~~

Nguyên tắc là:

> **Chỉ giải phóng trách nhiệm với delivery nguồn sau khi việc gửi bản lỗi đã có tín hiệu xác nhận phù hợp.**

Tuy vậy, publish target và ACK source **không phải một transaction atomic**. Dù tuân thủ thứ tự trên, duplicate vẫn có thể xảy ra. Mục tiêu của quy trình này là **tránh mất message do ACK quá sớm**, chứ không tạo exactly-once một cách thần kỳ.

## 7. Ma trận lỗi: thời điểm crash thay đổi kết quả

| Thời điểm lỗi | Trạng thái target error queue | Trạng thái source delivery | Hệ quả |
| --- | --- | --- | --- |
| Crash **trước khi publish** | Chưa có bản lỗi từ attempt này | Chưa ACK | Source có thể redeliver khi connection đóng |
| Publish đã gửi, **chưa nhận confirm** | **UNKNOWN** | Chưa ACK | Retry có thể trùng; phải idempotent |
| Broker return vì không route | Không có queue đích cho attempt | Chưa ACK nếu code đúng | Sửa DLX/binding; không ACK sớm |
| Broker confirm **NACK** | Có thể chưa nhận hoặc nhận một phần ở nhiều queue | Chưa ACK | Retry/reconcile theo eventId |
| Confirm **ACK**, **trước source ACK** | Có bản đã được broker nhận ở error queue | Chưa ACK | Crash → source redeliver → có thể **hai bản lỗi** |
| **Đang gửi source ACK**, connection đứt | Bản lỗi đã confirm | ACK source **UNKNOWN** | Source có thể redeliver; không double-ack tag mù |
| Source ACK được broker xử lý | Bản lỗi đã confirm | Source được loại khỏi unacked | Handoff hoàn tất ở **mức broker**, chưa phải error handling business |
| Source ACK **trước** confirm target | Target có thể thất bại | Source đã bị loại | **Nguy cơ mất dữ liệu** — anti-pattern |

### Vì sao “đảm bảo 100% một bản ở error queue” khó?

RabbitMQ consumer ACK và publisher confirm dùng **cơ chế độc lập**, có thể trên **hai channels khác nhau**. Không có giao dịch XA phân tán sẵn giữa source ACK, error publish và database side effects. Dùng `txSelect/txCommit` trên một AMQP channel cũng **không tự tạo giao dịch atomic xuyên DB hoặc mọi queue/channel** như nhiều người tưởng.

Thực hành đúng là **at-least-once transfer + idempotent error sink** hoặc chuyển trách nhiệm qua **transactional outbox**.

## 8. Khi không biết kết quả, không được “chọn đại” ACK hoặc NACK

`waitForConfirmsOrDie(timeout)` và Spring `CorrelationData.getFuture().get(timeout)` có thể timeout. **Timeout nói rằng application chưa quan sát được xác nhận**, không khẳng định broker không lưu message.

~~~text
Publish error record E1
Broker lưu E1 vào errors.q
Broker gửi confirm ACK
Mạng đứt trước khi client đọc ACK

Ứng dụng thấy TIMEOUT
Nhưng errors.q có thể đã có E1
~~~

Do đó:

1. **Không ACK source** chỉ vì `basicPublish` không ném exception.
2. Khi confirm timeout, giữ trạng thái **UNKNOWN** trong log/outbox; nếu source chưa ACK, để redeliver/retry theo backoff.
3. Không tạo `eventId` mới cho cùng event gốc mỗi lần retry. Tách `eventId` ổn định và `publishAttemptId` thay đổi.
4. Error queue processor phải **deduplicate theo identity nghiệp vụ**, không dựa trên delivery tag hoặc số lần x-death.
5. Với sự cố kéo dài, **tạm dừng consumer/circuit-breaker** thay vì requeue tức thì vô hạn.

## 9. DLX broker và republish application có lịch sử khác nhau

| Đặc điểm | Broker DLX | Application republish |
| --- | --- | --- |
| Trigger | Message bị broker dead-letter vì `rejected`, `expired`, `maxlen`, `delivery_limit` | Code chủ động gửi một publish attempt mới |
| Cấu hình | `x-dead-letter-exchange`/policy trên source queue | Exchange/routing key trong code |
| `x-death` | Broker tạo và cập nhật/nén theo `(queue,reason)` | Không tự là một bước x-death mới |
| Nơi kiểm tra publish | Do broker nội bộ xử lý; consumer không nhận per-DLX publisher confirm | Application publisher nhận confirm/return |
| Có thể chờ target confirm nội bộ? | Với **quorum at-least-once DLX** được cấu hình phù hợp | Khi application bật publisher confirms |
| ACK source | Consumer `reject(...,false)`; broker chịu trách nhiệm theo DLX semantics | Consumer chỉ ACK sau khi xác minh publish bản lỗi |
| Exception headers | Broker `x-death`, first/last-death | App/Spring recoverer có thể thêm `x-exception-*`, `retry_count` |

Đặc biệt, từ **RabbitMQ 4.0**, broker không dùng lịch sử `x-death` do client tự gửi như thể đó là broker dead-letter history. Không copy nguyên headers của một delivery rồi kỳ vọng message application-republish tiếp tục tăng `x-death.count` ở queue đích.

## 10. Chọn cơ chế nào trong từng tình huống?

| Yêu cầu | Cách tiếp cận phù hợp |
| --- | --- |
| Consumer reject không requeue và source đã có DLX | **Broker DLX**; cân nhắc quorum at-least-once nếu nguồn là quorum |
| Cần tạo error record tùy biến, route theo loại lỗi/tenant | **Application republish** + confirms/returns + idempotent error sink |
| Cần đảm bảo error record đồng thời với transaction nghiệp vụ DB | **Transactional outbox trong cùng DB transaction**, relay publish có confirm |
| Chỉ cần loại message không còn giá trị | Broker reject/TTL và audit theo hợp đồng, không tự tạo DLQ vô hạn |
| Cần replay lỗi sau khi sửa code, có operator phê duyệt | Parking queue có retention, ACL, audit và replay bounded |
| Cần nhận biết poison message do quorum delivery limit | DLX/quorum policies, xử lý `delivery_limit` và log theo version |

**Đừng dùng queue lỗi thay cho log/audit và đừng dùng log lỗi thay cho nguồn message bền.** Hai loại dữ liệu có vòng đời, quyền truy cập và nhu cầu đối soát khác nhau.

## 11. Thiết kế error message: ID, ngữ cảnh và dữ liệu nhạy cảm

Một **error record** nên đủ để điều tra và replay, nhưng không được nhân bản không kiểm soát payload nhạy cảm:

~~~json
{
  "eventId": "invoice-evt-1042",
  "errorRecordId": "invoice-consumer:invoice-evt-1042",
  "originalExchange": "invoices.x",
  "originalRoutingKey": "invoice.created",
  "sourceQueue": "invoices.work.q",
  "errorCode": "PAYMENT_PROVIDER_UNAVAILABLE",
  "failedAtEpochMs": 1795842000000,
  "schemaVersion": 1
}
~~~

**`eventId`** phải ổn định qua retry. **`errorRecordId`** có thể dùng cặp `(consumerGroup,eventId)` khi chỉ cần một terminal error record cho một nhóm consumer; nếu nghiệp vụ cho phép nhiều loại lỗi terminal cho cùng event, khóa phải phản ánh điều đó rõ ràng. **`publishAttemptId`** dùng riêng để trace lần gửi, không dùng làm khóa dedup error queue.

### Mức dữ liệu nên ghi

| Trường | Nên có | Lưu ý |
| --- | --- | --- |
| `eventId`, `consumerGroup` | Có | ID nghiệp vụ / nhóm xử lý ổn định |
| Source exchange/queue/routing key | Có | Phục vụ truy nguyên route |
| `errorCode`, `errorClass` | Có | Enum/nhóm lỗi có kiểm soát |
| Timestamps/attempts | Có | Chỉ rõ attempt count từ application hay broker |
| Original body | Tùy hợp đồng | Redact/encrypt, retention, PII/access controls |
| Full stack trace | Không mặc định | Dễ rò secrets và làm header quá lớn |
| Broker `x-death` raw | Không dựa làm audit bất biến | Đọc log riêng nếu cần; không tự giả lịch sử |

Nếu cần lưu original body để replay, bảo đảm schema validation, kích thước tối đa, ACL/TLS và TTL/retention rõ ràng. Đừng đưa credentials hay stack trace chứa token vào header lỗi.

## 12. Lỗi tạm thời khác lỗi terminal

**Không đưa mọi exception sang queue lỗi ngay lần đầu**. Một chính sách thông thường:

~~~mermaid
flowchart TD
    M["Received message"] --> V{"Valid schema/identity?"}
    V -->|"Không"| T["Terminal/quarantine<br/>theo policy"]
    V -->|"Có"| X["Thực hiện nghiệp vụ"]
    X -->|"Success"| OK["Commit → ACK"]
    X -->|"Transient failure"| B{"Còn retry budget<br/>và deadline?"}
    B -->|"Có"| R["Backoff + jitter<br/>retry được kiểm soát"]
    B -->|"Không"| T
    X -->|"Permanent failure"| T
    T --> P["Publish error record + confirm/returns"]
    P -->|"Confirmed"| A["ACK source"]
    P -->|"Unknown/failure"| H["Chưa ACK source<br/>recovery có giới hạn"]
~~~

Các ví dụ:

- **Transient**: API 503, connection timeout, deadlock DB có thể retry với jitter và giới hạn.
- **Permanent**: schema sai, object không tồn tại theo hợp đồng, nghiệp vụ vi phạm rule không thay đổi.
- **Expired deadline**: có thể không còn giá trị để retry, nhưng vẫn cần audit/terminal path tùy hợp đồng.
- **Broker error queue unavailable**: lỗi **hạ tầng chuyển terminal**, không phải lý do ACK bỏ message gốc.

Phân loại lỗi phải khớp **quyết định kinh doanh**, không chỉ dựa trên tên exception.

## 13. Java Client: topology cho bài lab gửi sang error queue

Ví dụ sử dụng **RabbitMQ Java Client** (`com.rabbitmq:amqp-client`), **Java 11+**, broker `localhost:5672` và vhost `error-handoff-lab` đã được tạo. Cần tài khoản lab có quyền khai báo, publish và consume; credentials lấy từ `RABBITMQ_USER`/`RABBITMQ_PASSWORD`.

Ta dùng **application republish** ở phần code sau nên source queue **không khai báo DLX**. Điều này giúp lab phân biệt rõ thao tác publish của client với broker dead-letter.

| Thành phần | Tên | Vai trò |
| --- | --- | --- |
| Direct exchange nguồn | `lab.invoice.events.x` | Nhận sự kiện gốc |
| Source queue durable | `lab.invoice.work.q` | Chứa message gốc chờ xử lý |
| Direct exchange lỗi | `lab.invoice.errors.x` | Nhận error publish attempt |
| Error queue durable | `lab.invoice.errors.q` | Parking/error queue |
| Source routing key | `invoice.created` | Binding vào work queue |
| Error routing key | `invoice.failed` | Binding vào error queue |

~~~mermaid
flowchart LR
    P["Seed publisher"] --> S{"lab.invoice.events.x"}
    S -->|"invoice.created"| Q[("lab.invoice.work.q")]
    Q --> H["VerifiedErrorHandoff<br/>consumer + error publisher"]
    H --> E{"lab.invoice.errors.x"}
    E -->|"invoice.failed"| D[("lab.invoice.errors.q")]
~~~

### File `ErrorHandoffTopology.java`

~~~java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import java.io.IOException;

final class ErrorHandoffTopology {
    static final String SOURCE_EXCHANGE = "lab.invoice.events.x";
    static final String SOURCE_QUEUE = "lab.invoice.work.q";
    static final String ERROR_EXCHANGE = "lab.invoice.errors.x";
    static final String ERROR_QUEUE = "lab.invoice.errors.q";
    static final String SOURCE_KEY = "invoice.created";
    static final String ERROR_KEY = "invoice.failed";

    private ErrorHandoffTopology() {}

    static void declare(Channel ch) throws IOException {
        ch.exchangeDeclare(
            SOURCE_EXCHANGE, BuiltinExchangeType.DIRECT, true);
        ch.exchangeDeclare(
            ERROR_EXCHANGE, BuiltinExchangeType.DIRECT, true);

        ch.queueDeclare(
            SOURCE_QUEUE, true, false, false, null);
        ch.queueDeclare(
            ERROR_QUEUE, true, false, false, null);

        ch.queueBind(
            SOURCE_QUEUE, SOURCE_EXCHANGE, SOURCE_KEY);
        ch.queueBind(
            ERROR_QUEUE, ERROR_EXCHANGE, ERROR_KEY);
    }
}
~~~

**Lưu ý về durability:** exchange/queue bền + message persistent + publisher confirms giúp tăng mức bảo đảm khi broker restart, nhưng vẫn cần xét đặc tính queue type và cluster. **Classic durable queue** không tự replication giữa các node như quorum queue. Lab này chọn classic/durable để dễ bắt đầu; phần quorum xét riêng ở mục sau.

## 14. Java Client: publisher tạo sự kiện gốc với confirms

Publisher sau khai báo topology, gửi một sự kiện mới có `eventId` duy nhất, dùng `mandatory=true` và chờ publisher confirm.

### File `ErrorSeedPublisher.java`

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicInteger;

public final class ErrorSeedPublisher {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("error-handoff-lab");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            ErrorHandoffTopology.declare(channel);
            AtomicInteger returns = new AtomicInteger();
            channel.addReturnListener(returned -> {
                returns.incrementAndGet();
                System.err.println(
                    "RETURN original message: "
                    + returned.getReplyText());
            });

            channel.confirmSelect();
            String eventId = "invoice-event-" + UUID.randomUUID();
            String json = "{\"eventId\":\"" + eventId
                + "\",\"simulateFailure\":true}";
            AMQP.BasicProperties properties =
                new AMQP.BasicProperties.Builder()
                    .messageId(eventId)
                    .contentType("application/json")
                    .deliveryMode(2) // persistent
                    .build();

            channel.basicPublish(
                ErrorHandoffTopology.SOURCE_EXCHANGE,
                ErrorHandoffTopology.SOURCE_KEY,
                true, properties,
                json.getBytes(StandardCharsets.UTF_8));

            channel.waitForConfirmsOrDie(5_000L);
            if (returns.get() > 0) {
                throw new IllegalStateException(
                    "Original event was unroutable");
            }
            System.out.println(
                "BROKER_CONFIRMED source eventId=" + eventId);
        }
    }
}
~~~

Trong code, confirm chỉ chứng minh broker đã xử lý **publish ban đầu**. Nó **không** chứng minh source consumer đã xử lý, cũng không bảo đảm message lỗi sau này được chuyển thành công. Không dùng `messageId` do RabbitMQ tự tạo: `eventId` ở ví dụ do publisher sinh và phải được quản lý ổn định trong production.

## 15. Java Client: bàn giao message lỗi có kiểm chứng

Lớp sau minh họa **một lần lấy message bằng `basicGet(..., false)`**, không polling liên tục. Đây là lab dễ kiểm soát failure windows, **không phải thiết kế consumer throughput cao**.

Các quyết định kỹ thuật:

1. Dùng **hai channel**: một channel **consume/ACK source**, một channel **publish error**.
2. Chỉ publish **một error message outstanding** trên publishing channel, để return callback và confirm của nó dễ ghép.
3. `confirmSelect()` phải gọi trước `basicPublish`.
4. Error message giữ **`messageId=eventId` gốc** và có `publishAttemptId` riêng trong header.
5. **Không sao chép nguyên `x-death`/headers không tin cậy** vào error message; tạo metadata mới tối thiểu.
6. **Chỉ ACK source khi đã nhận publisher confirm ACK và không có mandatory return**.
7. Nếu ACK source đã được *gửi* nhưng kết nối lỗi, **không gửi thêm NACK trên cùng delivery tag**.

### File `VerifiedErrorHandoff.java`

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicReference;

public final class VerifiedErrorHandoff {
    public static void main(String[] args) throws Exception {
        boolean exitAfterConfirm = args.length > 0
            && args[0].equals("exit-after-confirm");

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("error-handoff-lab");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel source = connection.createChannel();
             Channel errorPublisher = connection.createChannel()) {

            // Topology phải được tạo từ bước seed trước đó.
            // Không tự tạo lại binding ở đây để có thể thử NO_ROUTE.
            errorPublisher.confirmSelect();
            AtomicReference<String> returned =
                new AtomicReference<>();
            errorPublisher.addReturnListener(ret -> {
                returned.set(
                    "code=" + ret.getReplyCode()
                    + " text=" + ret.getReplyText());
            });

            GetResponse original = source.basicGet(
                ErrorHandoffTopology.SOURCE_QUEUE, false);
            if (original == null) {
                System.out.println("Source queue is empty");
                return;
            }

            long tag = original.getEnvelope().getDeliveryTag();
            boolean sourceAckAttempted = false;

            try {
                String eventId =
                    original.getProps().getMessageId();
                if (eventId == null || eventId.isBlank()) {
                    throw new IllegalArgumentException(
                        "Missing stable eventId");
                }

                String attemptId = UUID.randomUUID().toString();
                long failedAt = System.currentTimeMillis();
                var headers = Map.<String, Object>of(
                    "errorRecordId",
                    "invoice-consumer:" + eventId,
                    "originEventId", eventId,
                    "sourceQueue", ErrorHandoffTopology.SOURCE_QUEUE,
                    "sourceExchange",
                    original.getEnvelope().getExchange(),
                    "sourceRoutingKey",
                    original.getEnvelope().getRoutingKey(),
                    "errorCode", "SIMULATED_TERMINAL_FAILURE",
                    "publishAttemptId", attemptId,
                    "failedAtEpochMs", failedAt);

                AMQP.BasicProperties errorProps =
                    new AMQP.BasicProperties.Builder()
                        .messageId(eventId)
                        .contentType("application/json")
                        .deliveryMode(2)
                        .headers(headers)
                        .build();

                returned.set(null);
                errorPublisher.basicPublish(
                    ErrorHandoffTopology.ERROR_EXCHANGE,
                    ErrorHandoffTopology.ERROR_KEY,
                    true, // mandatory
                    errorProps,
                    original.getBody());

                // NACK/timeout sẽ ném exception.
                errorPublisher.waitForConfirmsOrDie(5_000L);
                if (returned.get() != null) {
                    throw new IllegalStateException(
                        "Error publish was RETURNED: "
                        + returned.get());
                }

                System.out.println(
                    "TARGET_CONFIRMED eventId=" + eventId);

                if (exitAfterConfirm) {
                    // LAB ONLY: cố tình thoát trước source ACK.
                    // Dùng để chứng minh duplicate ở error queue.
                    System.err.println(
                        "LAB INJECTION: exit before source ACK");
                    System.exit(42);
                }

                sourceAckAttempted = true;
                source.basicAck(tag, false);
                System.out.println(
                    "SOURCE_ACK_REQUESTED eventId=" + eventId);
            } catch (Exception failure) {
                System.err.println(
                    "HANDOFF_FAILED_OR_UNKNOWN: " + failure);

                if (!sourceAckAttempted && source.isOpen()) {
                    // Chỉ một lần requeue ở lab; process thoát sau lỗi.
                    // Production phải có backoff/circuit breaker.
                    try {
                        source.basicNack(tag, false, true);
                    } catch (Exception nackFailure) {
                        System.err.println(
                            "NACK unknown: " + nackFailure);
                    }
                }
                // Nếu ACK đã thử, KHÔNG double-NACK cùng tag.
                // Broker có thể đã nhận ACK; kết quả là UNKNOWN.
                throw failure;
            }
        }
    }
}
~~~

### Những bảo đảm và giới hạn thực tế

- `waitForConfirmsOrDie` **không kiểm tra routing**; callback `basic.return` làm phần đó.
- Vì chỉ một publish outstanding trên error publishing channel, không cần map sequence → eventId; production publish nhiều event song song phải theo dõi sequence/CorrelationData riêng.
- `source.basicAck` sau target confirm chỉ là yêu cầu ACK được client gửi, **không có receipt consumer ACK độc lập**. Nếu connection đứt, kết quả ACK nguồn là UNKNOWN.
- Code `basicNack(...,requeue=true)` chỉ chạy **một lần trong một process** rồi thoát; production không được dùng vòng requeue nóng khi error queue lỗi.
- `System.exit(42)` là **điểm fault injection duy nhất của lab**, chỉ chạy khi truyền đối số `exit-after-confirm`. Không chép vào production.
- Source message body được **giữ nguyên** cho error queue trong lab. Production cần validate, redact/encrypt, giới hạn body size và thời gian lưu.
- `messageId` không phải cơ chế dedup tự động của RabbitMQ. Error queue vẫn có thể chứa hai bản cùng `messageId`; consumer/parking processor mới là nơi kiểm tra.

**Thực hành này đã làm giảm rủi ro mất dữ liệu do ACK sớm, nhưng không tạo một thao tác atomic giữa hai channels.** Muốn exactly-once side effect trong DB, cần transaction/idempotency ở error processor hoặc outbox/reconciliation.

## 16. Kịch bản kiểm chứng khi source và error exchange khác nhau

Chạy từ thư mục chứa các file Java đã được biên dịch, với RabbitMQ Java Client có trong classpath:

~~~text
# 1. Seed publisher khai báo topology và gửi một event.
java ErrorSeedPublisher

# 2. Consumer/republisher lấy một event và chuyển sang errors.q.
java VerifiedErrorHandoff
~~~

### Điều phải kiểm tra, không chỉ nhìn log

| Trước | Sau khi bàn giao thành công |
| --- | --- |
| `lab.invoice.work.q` ready=1 | Ready=0, unacknowledged=0 |
| `lab.invoice.errors.q` ready=0 | Ready=1 (nếu không có error consumer khác) |
| Source chưa ACK | Source đã được yêu cầu ACK sau khi target confirm |
| Chưa có error record | Error record có `messageId` gốc và `publishAttemptId` |

~~~bash
rabbitmqctl list_queues -p error-handoff-lab name messages_ready messages_unacknowledged consumers
~~~

Không coi `ready=0` một mình là thành công: source có thể đang `unacknowledged`, error queue có thể đã được consumer khác nhận, hoặc routing sang sai queue. Trong lab, đảm bảo **không có consumer khác** trên source và error queue để phép đo đơn giản.

## 17. Lab A — happy path: target confirm rồi source ACK

**Mục tiêu:** xác minh thứ tự sự kiện trong lần bàn giao không lỗi.

1. Bắt đầu với **vhost/queue lab trống**, không có consumer khác.
2. Chạy `ErrorSeedPublisher`.
3. Chạy `VerifiedErrorHandoff` **không truyền đối số**.
4. Quan sát `TARGET_CONFIRMED` **trước** `SOURCE_ACK_REQUESTED`.
5. Đọc queue counts từ CLI; kiểm tra error message `messageId` và các headers.
6. Không ACK/consume message error queue khi chưa hoàn tất inspection cần thiết.

Kỳ vọng là một message chuyển từ source sang error queue, nhưng **đây là kết quả cần tự đo trên lab**, không phải phép chạy đã thực hiện trong bài viết.

### Câu hỏi

Nếu `source.basicAck(tag,false)` không ném exception, ta có thể nói chắc rằng database của error processor đã ghi audit hay chưa? **Không**. Error processor là giai đoạn tiếp theo; confirm chỉ ở phía broker.

## 18. Lab B — exchange tồn tại nhưng thiếu binding: ACK vẫn có thể kèm return

**Mục tiêu:** thấy vì sao chỉ chờ confirm là chưa đủ.

1. Chạy seed để khai báo topology và gửi một event mới.
2. Trong **RabbitMQ Management UI của vhost lab**, tạm **unbind** `lab.invoice.errors.q` khỏi `lab.invoice.errors.x` với routing key `invoice.failed`.
3. Chạy `VerifiedErrorHandoff`. Code cố tình **không tự khai báo/re-bind** target topology, nên cấu hình sai không bị che.
4. Broker có thể gửi `basic.return(NO_ROUTE)` rồi publisher confirm ACK; code phát hiện return và **không ACK source**.
5. Source message được requeue một lần và process thoát; kiểm tra error queue **không có** bản mới từ attempt này.
6. **Khôi phục binding** của vhost lab, sau đó chạy lại handoff để hoàn tất.

**Không áp dụng thao tác unbind trên hệ thống production.** Một exchange **không tồn tại** là loại lỗi khác: broker đóng channel với protocol exception, không phải `basic.return(NO_ROUTE)` thông thường.

## 19. Lab C — error queue từ chối nhận publish

**Mục tiêu:** mô phỏng `publisher confirm NACK` khi target đầy.

1. Tạo **một error queue mới** trong vhost lab với `max-length=1` và `overflow=reject-publish`.
2. Chuyển binding `errors.x/invoice.failed` sang queue mới, tránh binding đồng thời sang nhiều queue nếu muốn xét một đích duy nhất.
3. Publish sẵn một message vào target để đạt length limit.
4. Seed một source event rồi chạy `VerifiedErrorHandoff`.
5. Theo dõi publisher confirms; khi broker từ chối publish ở target, code sẽ không ACK source, message có thể được giao lại sau một lần requeue.
6. Khôi phục capacity và binding, xác minh error record được chuyển thành công khi thử lại.

| Kết quả | Điều nó **không** khẳng định |
| --- | --- |
| NACK từ publisher confirm | Target queue không còn message nào |
| Return | Broker đã chấp nhận đầy đủ việc lưu target |
| `basicPublish` không ném exception | Publish đã được broker confirm |
| Source được requeue | Không có bản error trùng ở lần retry sau |

Nếu error exchange đồng thời route tới nhiều queues, một queue nhận còn một queue reject, producer có thể nhận **NACK cho lần publish** dù queue kia đã lưu message. Cần idempotency/reconciliation theo từng nhóm nhận.

## 20. Lab D — crash sau confirm, trước source ACK: duplicate là có thể

**Mục tiêu:** mô phỏng cửa sổ lỗi mà cả xác nhận đúng thứ tự vẫn không tránh duplicate.

~~~text
# Đảm bảo topology/binding đúng và source có một message.
java ErrorSeedPublisher

# Chỉ chạy flag này trong LAB:
java VerifiedErrorHandoff exit-after-confirm

# Process thoát trước basicAck source. Sau khi broker
# nhận ra connection đóng, source có thể được requeue.
java VerifiedErrorHandoff
~~~

Quan sát dự kiến:

- Lần thứ nhất **target error queue đã nhận một bản có `eventId=E`**, source chưa được ACK.
- Sau khi process thoát và connection đóng, source delivery chưa ACK có thể requeue.
- Lần thứ hai publish **một bản error khác có cùng eventId**, nhưng `publishAttemptId` mới.
- Source được ACK sau lần thứ hai; error queue có thể có **hai bản**.

**Kết luận:** đường chuyển là **at-least-once**, không phải exactly-once. Error processor phải dedup theo `errorRecordId`/`eventId` và kiểm tra transaction nếu tác dụng nghiệp vụ cần đúng một lần.

## 21. Lab E — confirm timeout hoặc mất kết nối: trạng thái UNKNOWN

Mục tiêu là phân biệt **“không nhận xác nhận”** với **“broker từ chối publish”**.

Trong một **vhost lab có kiểm soát**, dùng network fault injection hoặc tạm ngắt connection của **chính process lab** sau khi nó gửi error publish, trước khi confirm quay về. Không ngắt broker production hoặc làm mất kết nối của ứng dụng khác.

### Kịch bản dự kiến

~~~text
1. Source consumer nhận eventId=E.
2. Error publisher gửi E tới errors.x.
3. Connection đứt / confirm timeout.
4. Application KHÔNG ACK source.
5. Sau reconnect, source E có thể redeliver.
6. Error queue có thể đã lưu E từ attempt #1.
7. Attempt #2 có thể tạo thêm E.
~~~

**Không thể khẳng định “attempt #1 thất bại” chỉ vì client thấy timeout.** Kể cả khi lỗi phía broker là tạm thời, retry liên tục không backoff có thể làm error queue quá tải hơn.

### Điều nên đo

| Số liệu | Vai trò |
| --- | --- |
| `publishAttemptId` | Phân biệt những lần thử gửi khác nhau |
| `eventId` và `errorRecordId` | Nối các bản sao vào một sự kiện nghiệp vụ |
| `confirmAck/Nack/Timeout` | Kết quả quan sát tại publisher |
| `sourceAckRequested` | Ứng dụng đã yêu cầu ACK source chưa |
| Source `ready/unacknowledged` | Bản nguồn đang chờ hay đang được giữ |
| Error queue `ready/unacknowledged` | Bản lỗi có xuất hiện và được xử lý chưa |
| Error processor unique constraint | Đã loại side effect lặp chưa |

## 22. Lab F — so sánh broker DLX và application republish

Tạo **một topology test khác** dùng broker DLX:

~~~java
// Source queue mới, chưa được tạo với bộ x-arguments khác.
channel.exchangeDeclare(
    "lab.broker.dlx", com.rabbitmq.client.BuiltinExchangeType.DIRECT,
    true);
channel.queueDeclare(
    "lab.broker.failed.q", true, false, false, null);
channel.queueBind(
    "lab.broker.failed.q", "lab.broker.dlx", "failed");
channel.queueDeclare(
    "lab.broker.work.q", true, false, false,
    java.util.Map.of(
        "x-dead-letter-exchange", "lab.broker.dlx",
        "x-dead-letter-routing-key", "failed"));
~~~

Consumer nhận một delivery từ `lab.broker.work.q` rồi gọi:

~~~java
channel.basicReject(
    delivery.getEnvelope().getDeliveryTag(),
    false // không requeue
);
~~~

Khi broker thật sự dead-letter, message đi vào `lab.broker.failed.q` có thể có:

~~~text
x-death[queue=lab.broker.work.q,reason=rejected,count=1]
x-first-death-queue=lab.broker.work.q
x-last-death-reason=rejected
~~~

Ngược lại, Java `VerifiedErrorHandoff` **application republish** tạo **message publish mới** ở `errors.x`. Đừng mặc định nó có `x-death` từ broker. Nếu muốn biết vì sao chuyển sang error queue, application phải lưu **errorCode, sourceQueue, originalRoutingKey, eventId, attempt** rõ ràng.

**Quan trọng:** `basicReject(...,false)` với broker DLX **không chờ một publisher confirm do consumer tự nhận**. Nếu business contract cần khả năng chuyển DLX at-least-once từ **source quorum queue**, xem mục quorum ở phần sau.

## 23. Spring AMQP: bật correlated confirms và returns

Với Spring Boot 3 / Spring AMQP 3.2 (Java 17+), cấu hình tham khảo:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: error-handoff-lab
    username: ${RABBITMQ_USER}
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        concurrency: 1
        max-concurrency: 1
        prefetch: 1
        retry:
          enabled: false
~~~

Trong Spring:

- `publisher-confirm-type: correlated` cho phép theo dõi confirm theo `CorrelationData`.
- `publisher-returns: true` + `template.mandatory: true` cho phép phát hiện message không route tới target queue.
- `acknowledge-mode: auto` nghĩa **Spring container ACK sau khi listener/recoverer hoàn tất thành công** theo semantics của nó; **khác AMQP `autoAck=true`** trong Java Client.
- `prefetch: 1` đơn giản hóa lab và hạn chế message bị giữ nếu error queue không sẵn sàng.
- `retry.enabled: false` tránh thêm một interceptor retry khác **ngoài interceptor cấu hình thủ công ở phần tiếp theo**.

**Khi môi trường có nhiều rabbit connection factories hoặc RabbitTemplates**, cần chắc chắn confirm/returns được cấu hình trên **đúng `RabbitTemplate` dùng để republish**, không chỉ trên một template mặc định khác.

## 24. Spring AMQP: `RepublishMessageRecovererWithConfirms`

Spring có **`RepublishMessageRecoverer`** để đẩy message lỗi sang exchange khác sau khi hết retry. Nhưng **`RepublishMessageRecoverer` thông thường không đủ để chờ publisher confirm**; recoverer có thể return sau thao tác send mà chưa biết broker đã nhận.

Spring AMQP cung cấp **`RepublishMessageRecovererWithConfirms`**, hỗ trợ:

- Với `ConfirmType.CORRELATED`: chờ confirm; phát hiện publisher NACK và mandatory return bằng exception phù hợp khi template đã cấu hình.
- Với `ConfirmType.SIMPLE`: đợi xác nhận qua `waitForConfirmsOrDie` ở channel.
- Có thể cấu hình **confirm timeout**, mặc định API là khoảng 10 giây.

### Ví dụ Spring: interceptor + recoverer đã bật confirms

~~~java
import org.aopalliance.aop.Advice;
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.rabbit.retry.RepublishMessageRecovererWithConfirms;
import org.springframework.boot.autoconfigure.amqp.SimpleRabbitListenerContainerFactoryConfigurer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class VerifiedRepublishConfig {
    @Bean
    Advice verifiedRetryAdvice(RabbitTemplate rabbitTemplate) {
        var recoverer = new RepublishMessageRecovererWithConfirms(
            rabbitTemplate,
            "lab.invoice.errors.x",
            "invoice.failed",
            CachingConnectionFactory.ConfirmType.CORRELATED);
        recoverer.setConfirmTimeout(5_000L);

        return RetryInterceptorBuilder.stateless()
            .maxAttempts(3) // Bao gồm lần xử lý đầu tiên.
            .backOffOptions(500L, 2.0, 2_000L)
            .recoverer(recoverer)
            .build();
    }

    @Bean
    SimpleRabbitListenerContainerFactory verifiedContainerFactory(
            SimpleRabbitListenerContainerFactoryConfigurer configurer,
            ConnectionFactory connectionFactory,
            Advice verifiedRetryAdvice) {
        var factory = new SimpleRabbitListenerContainerFactory();
        configurer.configure(factory, connectionFactory);
        factory.setAdviceChain(verifiedRetryAdvice);
        factory.setPrefetchCount(1);
        factory.setConcurrentConsumers(1);
        // Khi recoverer THẤT BẠI, không được ACK source.
        // requeue=true có thể tạo hot loop nếu target vẫn down:
        // production cần circuit breaker/consumer pause/backoff.
        factory.setDefaultRequeueRejected(true);
        return factory;
    }
}
~~~

### Listener dùng factory riêng

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class FailedInvoiceListener {
    private final InvoiceService invoiceService;

    public FailedInvoiceListener(InvoiceService invoiceService) {
        this.invoiceService = invoiceService;
    }

    @RabbitListener(
        queues = "lab.invoice.work.q",
        containerFactory = "verifiedContainerFactory")
    public void onInvoice(byte[] payload) {
        // Service giả định, có transaction/idempotency.
        // Trong lab có thể ném exception để thử maxAttempts.
        invoiceService.applyIdempotently(payload);
    }
}
~~~

`InvoiceService` là service nghiệp vụ cần triển khai riêng; ví dụ tập trung vào cấu hình retry/recoverer.

### Khi recoverer xử lý xong

Khi listener thất bại **ba lần trong lần xử lý do interceptor quản lý**, recoverer nhận message và nguyên nhân lỗi:

1. Recoverer republish message sang `lab.invoice.errors.x` với routing key `invoice.failed`.
2. Recoverer **chờ publisher confirm** thay vì return ngay sau send.
3. Nếu target được confirm phù hợp và không return, recoverer **return thành công**.
4. Container có thể **ACK source** theo Spring AUTO.
5. Nếu recoverer ném exception vì NACK/return/timeout, đường xử lý lỗi của container quyết định requeue/reject theo cấu hình.

**Đây không phải bảo đảm exactly-once**: nếu target confirm thành công nhưng source ACK thất lạc, source có thể redeliver và recoverer có thể tạo duplicate. Error queue processor vẫn cần idempotency.

### Những giới hạn phải kiểm tra trước production

- `factory.setDefaultRequeueRejected(true)` giúp tránh việc auto-discard mọi exception recoverer thất bại, **nhưng có thể tạo hot requeue loop** khi target down. Đặt circuit breaker, pause consumer và backoff ngoài luồng cần thiết.
- Spring `ConditionalRejectingErrorHandler` có cơ chế xử lý fatal exceptions; không giả định mọi lỗi luôn tuân theo `defaultRequeueRejected` nếu bị phân loại fatal. Kiểm thử ở framework/version thật.
- Không bật **hai retry interceptors** không kiểm soát (Boot retry + factory custom retry).
- Spring recoverer có thể thêm exception metadata trong headers. Tránh chứa PII/secrets hoặc full stack trace; cấu hình redaction/retention.
- Với **stateless retry**, retry thực hiện trong cùng quá trình xử lý listener; nếu mất connection, cần xác định lại attempt budget/durable retry state. Đừng coi `maxAttempts(3)` là tổng số lần business event có thể chạy trên mọi lần redelivery.
- Dùng **dedicated error RabbitTemplate/connection factory** khi topology, quota, channel cache hoặc quyền xuất bản đòi hỏi cô lập; cấu hình confirm/return trên template thực sự dùng.

## 25. So sánh Spring recoverers: có xác nhận và không có

| Cách xử lý lỗi | Điều nó làm | Khi source có thể ACK |
| --- | --- | --- |
| `RepublishMessageRecoverer` thường | Republish lỗi, thêm metadata | Có thể recoverer return **trước publisher confirm** |
| `RepublishMessageRecovererWithConfirms` | Republish rồi **chờ broker confirm/return** | Sau recoverer thành công, container ACK theo mode |
| `RejectAndDontRequeueRecoverer` | Yêu cầu reject không requeue | Broker DLX/loại tùy source queue |
| Custom recoverer + `RabbitTemplate`/`CorrelationData` | Toàn quyền publish/confirm/routing/tracking | Chỉ sau khi custom code xác minh |
| Transactional outbox | Ghi trạng thái chuyển trách nhiệm vào DB bền | ACK source sau DB commit; relay publish error riêng |

Nếu yêu cầu **kiểm chứng publish sang queue lỗi**, **`RepublishMessageRecovererWithConfirms`** hoặc custom recoverer có confirms là lựa chọn sát mục tiêu hơn `RepublishMessageRecoverer` không chờ confirm. Tuy nhiên, framework không biến publish-target/ACK-source thành giao dịch atomic và vẫn cần duplicate handling.

## 26. Error queue processor phải idempotent

Application republish theo at-least-once có thể để lại **hai hoặc nhiều bản** của cùng một lỗi trong `errors.q`. Nếu error processor mỗi lần nhận lại gửi email cảnh báo, tạo ticket, ghi phí hoặc tự động replay event, duplicate sẽ tạo tác dụng lặp.

Một cách đơn giản là có **khóa duy nhất theo business identity** và commit trước ACK.

### Bảng PostgreSQL cho lab

~~~sql
CREATE TABLE IF NOT EXISTS lab_parked_errors (
    consumer_group VARCHAR(100) NOT NULL,
    event_id       VARCHAR(160) NOT NULL,
    first_seen_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    status         VARCHAR(32) NOT NULL DEFAULT 'PARKED',
    PRIMARY KEY (consumer_group, event_id)
);
~~~

### Spring service có dedup qua unique constraint

~~~java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ParkedErrorStore {
    private final JdbcTemplate jdbc;

    public ParkedErrorStore(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void recordOnce(String eventId) {
        if (eventId == null || eventId.isBlank()) {
            throw new IllegalArgumentException("Missing eventId");
        }
        jdbc.update(
            "INSERT INTO lab_parked_errors(consumer_group,event_id) "
            + "VALUES (?,?) ON CONFLICT DO NOTHING",
            "invoice-consumer", eventId);
        // Khi đã tồn tại, INSERT bị bỏ qua nhưng không tạo
        // một ticket / side effect mới cho cùng consumerGroup,eventId.
    }
}
~~~

### Error listener chỉ bật khi cần xử lý trong lab

~~~java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

@Component
@Profile("error-processor-lab")
public class IdempotentErrorListener {
    private final ParkedErrorStore store;

    public IdempotentErrorListener(ParkedErrorStore store) {
        this.store = store;
    }

    @RabbitListener(queues = "lab.invoice.errors.q")
    public void onError(Message message) {
        String eventId =
            message.getMessageProperties().getMessageId();
        store.recordOnce(eventId); // Transaction COMMIT trước return.
        // Spring AUTO ACK sau listener thành công.
    }
}
~~~

**Đây chỉ là ví dụ DB idempotency cho lab.** Nếu side effect nằm ở hệ thống ngoài DB (gửi email, mở support ticket, gọi payment API), unique INSERT **chưa** bảo đảm đúng một lần ngoài DB. Cần outbox/workflow/idempotency key của dịch vụ đích và trạng thái hoàn thành được quản lý bền.

Khi cần lưu **nhiều bản lỗi hợp lệ** của cùng event theo nhiều giai đoạn, thay khóa thành `(consumer_group,event_id,error_type)` hoặc một identity cụ thể hơn theo nghiệp vụ; không tùy tiện dùng `publishAttemptId` làm khóa dedup.

## 27. Transactional outbox: chuyển trách nhiệm bền trước khi ACK source

Application republish trực tiếp từ consumer giải quyết tốt nhiều tình huống nhưng vẫn cần client duy trì cả kết nối nguồn và kết nối target trong một cửa sổ lỗi. Khi business yêu cầu **khả năng đối soát chắc chắn**, một lựa chọn là ghi ý định chuyển error record vào **outbox trong DB transaction** rồi ACK source sau khi commit.

~~~mermaid
sequenceDiagram
    participant Q as Source queue
    participant C as Consumer
    participant DB as Outbox DB
    participant R as Outbox relay
    participant E as Error queue
    Q->>C: Deliver eventId=E1
    C->>DB: INSERT error_outbox(E1) in transaction
    DB-->>C: COMMIT
    C->>Q: ACK source (sau COMMIT)
    R->>DB: Read pending E1
    R->>E: Publish E1, mandatory+confirms
    E-->>R: Confirm ACK (+ không return)
    R->>DB: Mark confirmed
~~~

### Schema minh họa

~~~sql
CREATE TABLE IF NOT EXISTS lab_error_outbox (
    error_record_id VARCHAR(240) PRIMARY KEY,
    event_id        VARCHAR(160) NOT NULL,
    consumer_group  VARCHAR(100) NOT NULL,
    error_code      VARCHAR(80) NOT NULL,
    payload_json    JSONB NOT NULL,
    state           VARCHAR(24) NOT NULL DEFAULT 'PENDING',
    attempts        INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMPTZ,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    confirmed_at    TIMESTAMPTZ
);
~~~

Consumer error branch, **trong một DB transaction**:

~~~sql
INSERT INTO lab_error_outbox (
    error_record_id, event_id, consumer_group,
    error_code, payload_json
) VALUES (
    'invoice-consumer:invoice-evt-1042',
    'invoice-evt-1042',
    'invoice-consumer',
    'TERMINAL_INVOICE_FAILURE',
    '{"eventId":"invoice-evt-1042"}'::jsonb
)
ON CONFLICT (error_record_id) DO NOTHING;
-- COMMIT thành công trước khi consumer ACK source.
~~~

Nếu source ACK thất lạc, event được giao lại: câu `ON CONFLICT DO NOTHING` giúp ngăn ghi trùng record outbox. Nếu outbox DB không commit được, **không ACK source**. Outbox relay xuất bản tới error queue với confirms/returns và chỉ đánh dấu `CONFIRMED` sau khi có tín hiệu phù hợp.

### Outbox vẫn phải xử lý UNKNOWN

Nếu relay publish E1 thành công ở broker nhưng connection lost trước confirm, outbox record vẫn `PENDING/UNKNOWN`. Lần relay tiếp theo có thể publish E1 lần nữa. Đây là at-least-once transfer; error sink phải dedup.

**Outbox không tự biến hai hệ thống DB/RabbitMQ thành một transaction atomic duy nhất**. Nó tạo **điểm chịu trách nhiệm bền** trong DB để không mất yêu cầu gửi khi process crash.

## 28. Quorum queue at-least-once dead-lettering là lựa chọn khác

Nếu ứng dụng muốn dùng **broker DLX** thay vì application republish, RabbitMQ có chế độ **at-least-once dead-lettering** cho **source quorum queue**. Broker sử dụng **internal dead-letter consumer** để chuyển message và chờ publisher confirms nội bộ trước khi xóa trách nhiệm tại source.

Điều kiện cấu hình chính theo tài liệu RabbitMQ:

1. Source queue là **quorum queue**.
2. Policy/arguments khai báo `dead-letter-strategy=at-least-once`.
3. `overflow=reject-publish`, **không** dùng mặc định `drop-head`.
4. Cấu hình `dead-letter-exchange` cùng routing/bindings tới target có thể nhận message.
5. Có các điều kiện feature flag/phiên bản tương ứng (tài liệu nhắc `stream_queue` khi chưa có) và đủ bộ nhớ/đĩa.

~~~mermaid
flowchart LR
    S[("source.quorum.q<br/>at-least-once DLX")] -->|"Consumer reject,<br/>requeue=false"| INT["Internal dead-letter consumer"]
    INT -->|"Publish + internal confirms"| E{"errors.x"}
    E --> D[("errors.quorum.q")]
    INT -.->|"Chỉ settle tại source<br/>sau target confirms"| S
~~~

### Chính sách minh họa trong vhost lab

~~~bash
# Chỉ minh họa; KHÔNG chạy trên queue production.
rabbitmqctl set_policy -p error-handoff-lab qq-dlx '^lab\.quorum\.source\.q$' '{"dead-letter-strategy":"at-least-once","overflow":"reject-publish","dead-letter-exchange":"lab.invoice.errors.x","dead-letter-routing-key":"invoice.failed"}' --apply-to queues
~~~

**Phải khai báo queue nguồn thực sự là quorum** trước khi thử; policy không tự biến classic queue thành quorum. Khi target mất khả dụng, các message đang chờ DLX có thể **được giữ ở source**, tiếp tục chiếm resource/length limit và gây backpressure cho publisher. Đây là đặc điểm của một bảo đảm mạnh hơn, không phải sự cố cần xóa bỏ bằng cách tăng limit vô hạn.

| Khía cạnh | Application republish + confirms | Source quorum at-least-once DLX |
| --- | --- | --- |
| Ai publish error message | Consumer Java/Spring | Broker internal consumer |
| Ai chờ confirms | Application | Broker |
| Consumer tự quyết định error body/route | Dễ tùy biến | Phụ thuộc DLX config, headers và routing |
| Cần application ACK source? | Có, sau publish confirmed | Consumer reject không requeue; broker quản lý dead-letter lifecycle |
| Khi target down | Consumer phải giữ source/retry/outbox | Pending dead-letter có thể giữ ở source quorum |
| Duplicate có thể xảy ra? | **Có** | **Có** (at-least-once) |
| Phù hợp cho | Error record logic riêng, nhiều business conditions | Broker DLX được quản lý với yêu cầu chuyển đích bền hơn |

**Không mặc định RabbitMQ dead-lettering thường đã at-least-once**: nhiều topology vẫn dùng **at-most-once DLX**, có nguy cơ mất message khi target lỗi. Cần kiểm tra queue type, chiến lược hiệu lực và test fault injection.

## 29. Bảo vệ error queue khỏi quá tải hoặc bị biến thành “hố dữ liệu”

Lưu message lỗi vô hạn làm disk/backup phình to; xóa chúng quá nhanh lại mất khả năng điều tra. Vì vậy error queue cần:

- **Retention policy** phù hợp dữ liệu và nghĩa vụ audit, có giới hạn byte/storage, theo dõi tuổi message.
- **Phân quyền riêng** cho error consumer/repair tool; không cho mọi service đều replay.
- **Dead-letter routing đã test** cho những tình huống cần terminal escalation, không tạo vòng lặp vô hạn.
- **Rate limit** trên repair/replay vì khi source hồi phục, phát đồng loạt message lỗi có thể gây retry storm.
- **Idempotent replay** theo eventId; error record có thể tồn tại cùng bản gốc hoặc bản đã xử lý xong.
- **PII redaction/encryption**, TTL và deletion theo quy định; không log raw payload nhạy cảm.
- **Capacity budget** theo kích thước body, confirm rate và số consumer thực.

Một queue `errors.q` cấu hình `max-length` và `drop-head` có thể **âm thầm làm rơi lỗi cũ**. Nếu dữ liệu là error records “must retain”, đừng dùng drop-head chỉ để giữ dashboard sạch; chọn `reject-publish`/outbox, storage capacity plan và alerts.

## 30. Quản lý prefetch, concurrency và thời gian chờ confirm

Ở application-republish từ consumer callback, một lần chờ confirm 5–10 giây có thể **giữ delivery source trong trạng thái unacknowledged**. Nếu nhiều consumer cùng bị block vì error exchange lỗi, số in-flight và RAM có thể tăng:

~~~text
8 consumers × prefetch 20 = tối đa khoảng 160 delivery
đang giữ/đợi ACK ở phía các consumer tương ứng
~~~

Đây là phép tính cửa sổ in-flight, **không phải số message đang được xử lý song song**. Cần xem số worker thật, payload size, DB pool và thread usage.

### Hướng vận hành

| Tham số | Khuyến nghị thiết kế |
| --- | --- |
| Prefetch | Giới hạn nhỏ/vừa theo memory và tốc độ xử lý |
| Concurrency | Không vượt capacity DB/API và broker publish channel |
| Confirms window | Giới hạn số outstanding republish; tránh dồn vô hạn |
| Timeout | Phù hợp latency broker và SLO, không dùng timeout rất ngắn để “tăng tốc” |
| Backoff/circuit breaker | Nếu error queue lỗi kéo dài, **pause/giảm consumer** thay vì hot requeue |
| Error body size | Validate size, reject/quarantine dữ liệu xấu |
| Quorum health | Theo dõi majority, leader failover và target disk |

**Đừng dùng chung một `Channel` để basicPublish từ nhiều worker threads một cách không được đồng bộ.** Delivery tags thuộc consuming channel; publisher sequence numbers thuộc publishing channel và phải được ghép confirm chính xác. Với Spring, template/cache quản lý channel nhưng vẫn cần giới hạn concurrency và quan sát channel usage.

## 31. Chỉ số và log để chứng minh đường chuyển đang hoạt động

Nếu chỉ đo **source ready giảm** hoặc **error queue ready tăng**, bạn không biết mỗi event được bàn giao an toàn đến mức nào. Tối thiểu cần:

| Chỉ số | Câu hỏi |
| --- | --- |
| `error_publish_attempts_total` | Ứng dụng đã thử gửi bao nhiêu bản lỗi? |
| `error_publisher_confirm_ack_total` | Bao nhiêu lần được broker ACK? |
| `error_publisher_confirm_nack_total` | Bao nhiêu lần bị broker NACK? |
| `error_publish_returned_total` | Bao nhiêu lần exchange không route tới queue? |
| `error_publish_unknown_total` | Bao nhiêu attempt timeout/connection lost? |
| `source_ack_requested_total` | Ứng dụng đã gửi ACK source ở giai đoạn nào? |
| `source_redelivery_total` | Có message nguồn được giao lại sau failover/crash không? |
| `error_queue_ready/unacked/age` | Error records có đến, bị giữ hoặc tồn lâu không? |
| `error_dedup_conflicts_total` | Có bao nhiêu duplicate được error store bỏ qua? |
| `outbox_pending/unknown_age` | Có event đang chờ gửi hoặc cần reconciliation không? |
| `recoverer_failures_total` | Spring recoverer có ném exception khi NACK/return/timeout không? |
| `dlx_transfer_failures / pending` | Broker at-least-once DLX có bị nghẽn vì target? |

### Log có cấu trúc mẫu

~~~json
{
  "service": "invoice-consumer",
  "eventId": "invoice-event-1042",
  "errorRecordId": "invoice-consumer:invoice-event-1042",
  "publishAttemptId": "attempt-34",
  "sourceQueue": "lab.invoice.work.q",
  "errorExchange": "lab.invoice.errors.x",
  "errorRoutingKey": "invoice.failed",
  "errorCode": "SIMULATED_TERMINAL_FAILURE",
  "targetPublishOutcome": "CONFIRMED",
  "mandatoryReturn": false,
  "sourceAckAction": "ACK_REQUESTED",
  "sourceRedelivered": false
}
~~~

Đây là **log minh họa do ứng dụng tổng hợp**, không phải RabbitMQ tự gửi cùng JSON. `ACK_REQUESTED` nói rằng ứng dụng đã gọi ACK source, **không phải receipt rằng broker chắc chắn đã xử lý ACK** nếu kết nối vừa hỏng.

**Không đưa `eventId`, `errorRecordId`, `publishAttemptId` hoặc delivery tag làm nhãn metric Prometheus cho từng message** vì cardinality cao. Dùng IDs trong structured logs/traces; metrics nên gộp theo queue, consumer group, errorCode và outcome.

### CLI kiểm tra trong lab

~~~bash
rabbitmqctl list_queues -p error-handoff-lab name messages_ready messages_unacknowledged consumers
rabbitmqctl list_bindings -p error-handoff-lab
~~~

Kết hợp **management UI, publisher logs và DB unique constraints** để đối soát. Một queue tạm thời trống có thể do error listener đã nhận message; không tự suy đoán bản lỗi bị mất khi `ready=0`.

## 32. Troubleshooting theo triệu chứng

| Triệu chứng | Khả năng xảy ra | Hướng kiểm tra |
| --- | --- | --- |
| `basicPublish` không lỗi nhưng `errors.q` không có message | Exchange không route, thiếu mandatory return handling | Bật `mandatory`, kiểm tra binding và return |
| Có publisher confirm ACK nhưng application ghi lỗi | Mandatory return xảy ra trước confirm | Xem return callback/`CorrelationData.getReturned()` |
| Confirm NACK khi errors.q đầy | Target có `reject-publish`/resource error | Kiểm tra queue policy, backpressure, outbox |
| Publish tới exchange không tồn tại | Broker đóng channel, không phải return bình thường | Đọc shutdown signal, kiểm tra exchange |
| Timeout nhưng errors.q vẫn có message | Confirm ACK mất trên đường về | Giữ eventId, retry an toàn và dedup |
| Source redeliver sau target confirmed | Crash/ACK source bị mất | Kiểm tra windows, dedup error records |
| Error queue có hai bản cùng messageId | Application republish at-least-once | Dùng errorRecordId/DB unique constraint |
| Error recoverer Spring vẫn ACK source khi publish không được xác nhận | Dùng recoverer không chờ confirm, sai confirm type/config | Xác minh `RepublishMessageRecovererWithConfirms` và returns |
| Source requeue nóng khi errors.x down | `defaultRequeueRejected=true`, retry loop không backoff | Pause consumer/circuit breaker, sửa topology |
| Source message bị loại sau Spring exception | Fatal error handler/requeue policy/DLX khác dự kiến | Kiểm tra error handler và broker delivery |
| Body bị thay đổi/thiếu headers khi republish | Recoverer xây message mới hoặc sanitize metadata | Thiết kế schema, versioning, errorCode |
| Không có `x-death` sau application republish | Không phải broker DLX; RabbitMQ 4.0+ không tin client x-death | Ghi error metadata ứng dụng riêng |
| DLQ không có bản mặc dù consumer reject false | Source không có DLX/binding hoặc target lỗi | Kiểm tra broker logs và chiến lược DLX |
| Source quorum full trong khi ready thấp | Pending at-least-once dead letters đang giữ capacity | Kiểm tra target health, internal DLX |
| Error queue đầy và relay retry liên tục | Không có retention/rate limit/backoff | Đặt quota và runbook xử lý terminal |

### Một cảnh báo tinh tế

Nếu một **application republish** có `mandatory=true` và **target exchange route tới hai queues**, chỉ cần **một queue** nhận là mandatory return có thể **không xảy ra**. Publisher confirm có thể NACK khi queue kia từ chối, hoặc ACK khi broker chấp nhận tất cả các queue được route; nó không cho bạn một **biên nhận độc lập theo từng consumer group**. Với hệ thống fan-out nhiều nhóm, cần đối soát riêng.

## 33. Runbook: error exchange hoặc error queue không khả dụng

**Bước 1 — xác nhận triệu chứng**

1. Đọc lỗi channel/connection; phân biệt **NO_ROUTE**, **confirm NACK** và **UNKNOWN**.
2. Xem exchange tồn tại, queue lỗi tồn tại, binding đúng routing key, permission theo vhost.
3. Đọc error queue length/overflow/TTL, trạng thái quorum leader/majority, disk/memory alarms.
4. Xác định bao nhiêu **source deliveries đang unacked** và ứng dụng có đang requeue nóng.

**Bước 2 — chặn khuếch đại sự cố**

1. Khi target down kéo dài, **pause/error circuit breaker** cho source consumer/republisher tương ứng.
2. Không tăng prefetch và concurrency để “đẩy cho nhanh” vào target đang hỏng.
3. Giữ outbox/event nguồn ở trạng thái durable; không ACK bỏ source để queue ready giảm.
4. Retry với **bounded backoff + jitter**, tránh mọi instance cùng retry đúng một thời điểm.
5. Nếu target DLQ bị đầy, không tự purge/xóa message lỗi chưa điều tra để mở chỗ.

**Bước 3 — khôi phục**

1. Sửa topology/permission/queue capacity/cluster quorum trên môi trường có thẩm quyền.
2. Thử **một message kiểm chứng** với mandatory + confirms, theo dõi return và queue đích.
3. Mở consumer/relay theo từng bước, có rate limit và quan sát error queue age.
4. Đối chiếu `CONFIRMED`/`UNKNOWN`/`PENDING` của outbox với IDs thực ở error store.
5. Dùng **idempotent replay** và audit để xử lý bản đã xác nhận nhưng nguồn redeliver.
6. Viết postmortem: nguyên nhân, số event đã xác minh, số còn UNKNOWN, duplicate, thời gian gián đoạn và biện pháp phòng ngừa.

**Không bao giờ kết luận “0 message mất” chỉ từ publisher confirm count nếu chưa đối chiếu error sink hoặc durable outbox.**

## 34. Bảo mật và giới hạn quyền khi chuyển message lỗi

- **Vhost/ACL:** nguồn consumer cần read trên source queue; error publisher cần write trên exchange lỗi; tách tài khoản và quyền configure nếu được.
- **TLS & credentials:** kết nối qua mạng cần mã hóa phù hợp; credentials từ secret manager/environment, không hardcode trong source.
- **Body & headers:** không để stack trace đầy đủ, access token, thông tin thanh toán, PII trong DLQ nếu chưa có chính sách rõ.
- **Schema validation:** không tin mọi header từ publisher ngoài; validate `eventId`/routing/error code và payload size.
- **Retention:** xác định TTL, backup, deletion policy và phân quyền đọc/replay đối với error queue.
- **Replay authorization:** replay có thể thực hiện lại side effect quan trọng; yêu cầu audit, approval khi phù hợp và idempotency.
- **DoS protection:** rate-limit error publishing/retry, giới hạn queue bytes, outstanding confirms và consumer concurrency.
- **Cluster operations:** thử failover/quorum-target unavailable trên staging, không cố ý ngắt broker production.

## 35. Checklist review trước production

- [ ] Đã xác định **broker DLX** hay **application republish** cho từng loại lỗi.
- [ ] Có phân loại transient/permanent, maxAttempts, backoff+jitter và deadline.
- [ ] Exchange lỗi, routing key, error queue, bindings và permissions đã được kiểm chứng.
- [ ] Error queue durable/quorum và message persistent theo hợp đồng.
- [ ] Republisher bật publisher confirms **trước publish**.
- [ ] `mandatory=true` và **return handler** được bật, kiểm tra riêng với confirm.
- [ ] Phân biệt `ACK/NACK/RETURN/UNKNOWN`, không coi `basicPublish` return là success.
- [ ] Chỉ ACK source **sau khi** error publish được xác nhận phù hợp hoặc outbox transaction đã commit.
- [ ] Không double-ack/double-nack một delivery tag khi source ACK đã gửi nhưng kết quả không chắc chắn.
- [ ] Có eventId/errorRecordId ổn định và publishAttemptId riêng.
- [ ] Error processor/durable store idempotent, có unique constraint hoặc cơ chế tương đương.
- [ ] Có retry/backpressure khi error queue bị full/down; không hot requeue vô hạn.
- [ ] Nếu dùng Spring, xác minh `RepublishMessageRecovererWithConfirms` và đúng `ConfirmType`/mandatory returns.
- [ ] Kiểm tra Spring listener `AUTO` vs AMQP autoAck, exception classification, error handler và container retry.
- [ ] Nếu yêu cầu nguồn DB bền, dùng outbox trong DB transaction và relay với confirms.
- [ ] Nếu dùng source quorum DLX at-least-once, kiểm tra overflow, feature/version, quorum health và pending DLX.
- [ ] Đã thử thiếu binding, NACK queue đầy, timeout UNKNOWN, crash sau confirm trước ACK.
- [ ] Có dashboard source/error ready+unacked, confirms, returns, UNKNOWN, DLQ age và dedup conflicts.
- [ ] Có chính sách retention, quyền điều tra/replay, audit và PII redaction.
- [ ] Không fault injection, purge hoặc thay binding production mà chưa có quy trình.

## 36. Câu hỏi và bài tập tự đánh giá

1. Vì sao `basicPublish` trả về bình thường **không** chứng minh message đã tới error queue?
2. Publisher confirm ACK xác nhận điều gì và không xác nhận điều gì?
3. Với `mandatory=true`, exchange không route được message: RabbitMQ có thể gửi những tín hiệu nào theo thứ tự?
4. Nếu confirm ACK mà có `basic.return(NO_ROUTE)`, có được ACK source không?
5. Publish tới **exchange không tồn tại** khác publish tới exchange không có binding thế nào?
6. Vì sao confirm NACK khi một message route tới hai queue không bảo đảm cả hai đều không nhận message?
7. Phân biệt `basicNack(tag,false,false)` ở consumer với publisher confirm NACK.
8. Crash sau target confirm nhưng trước source ACK có thể tạo duplicate như thế nào?
9. Vì sao không được NACK cùng delivery tag sau khi đã thử gửi source ACK nhưng channel bị lỗi?
10. `publishAttemptId` có nên dùng làm khóa dedup thay `eventId` không? Giải thích.
11. Application republish có mặc nhiên tăng `x-death.count` không?
12. Với Spring, `RepublishMessageRecoverer` khác `RepublishMessageRecovererWithConfirms` ở điểm nào?
13. Vì sao cấu hình `publisher-confirm-type=correlated` nhưng không bật returns/mandatory vẫn chưa đủ để phát hiện NO_ROUTE?
14. Khi recoverer ném exception vì confirm timeout, `defaultRequeueRejected=true` có rủi ro gì?
15. Spring `AUTO` ACK khác AMQP `autoAck=true` thế nào?
16. Nếu error processor dùng DB unique constraint, nó có tự chống gửi trùng email ở hệ thống ngoài DB không?
17. Transactional outbox giúp tránh cửa sổ mất nào, và vì sao vẫn có thể publish trùng?
18. Quorum at-least-once DLX có phải giải pháp thay thế hoàn toàn application republish cho mọi loại lỗi không?
19. Thiết kế một lab thiếu binding, nêu tín hiệu publisher và trạng thái source cần thấy.
20. Thiết kế một lab crash sau target confirm, xác minh hai bản error message có chung eventId.
21. Khi error queue đầy và nguồn còn 100.000 events, runbook đầu tiên cần xử lý điều gì?
22. Vì sao log `SOURCE_ACK_REQUESTED` không phải bằng chứng broker đã nhận consumer ACK?

## 37. Tài liệu tham khảo

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): confirm, ordering của `basic.return` với confirm, tính độc lập giữa publisher/consumer ACK.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): mandatory/unroutable, exchange không tồn tại, channel errors.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): broker DLX, `x-death`, hạn chế độ tin cậy của forwarding.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): at-least-once dead lettering và những điều kiện/caveat.
- [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength): target queue bị đầy, `reject-publish` và publisher confirms.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): duplicate, reconnect và các tình huống UNKNOWN.
- [RabbitMQ — Negative Acknowledgements](https://www.rabbitmq.com/docs/nack): `basicNack` và `requeue` semantics.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): số delivery chưa ACK ở consumer.
- [RabbitMQ Java Client — Channel API](https://rabbitmq.github.io/rabbitmq-java-client/api/current/com/rabbitmq/client/Channel.html): `confirmSelect`, `waitForConfirmsOrDie`, `basicReturn`, `basicAck`.
- [Spring AMQP — Resilience and Recovering from Errors](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): `RepublishMessageRecoverer`, `RepublishMessageRecovererWithConfirms` và container retry.
- [Spring AMQP — RepublishMessageRecovererWithConfirms API (3.2)](https://docs.spring.io/spring-amqp/docs/3.2.x/api/org/springframework/amqp/rabbit/retry/RepublishMessageRecovererWithConfirms.html): constructors với `ConfirmType`, confirm timeout.
- [Spring AMQP — RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): correlated confirms, mandatory returns và channel cache.
- [Spring AMQP — Listener Container Attributes](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): `defaultRequeueRejected`, error handler và listener ACK modes.

### Ghi nhớ

**Gửi lại sang queue lỗi không hoàn tất chỉ vì `basicPublish` hoặc `convertAndSend` không báo lỗi.** Với application republish, phải **publish persistent vào error exchange có binding đúng**, bật **publisher confirms**, dùng **`mandatory=true` và return handler**, rồi **chỉ ACK message nguồn sau khi xác minh confirm ACK và không có return**. Nếu confirm timeout thì trạng thái **UNKNOWN**; nếu target đã confirm nhưng source ACK mất, **duplicate ở queue lỗi có thể xảy ra**. Vì vậy cần eventId ổn định, idempotent error processor, bounded retry/backoff và reconciliation. Trong Spring AMQP, `RepublishMessageRecovererWithConfirms` hỗ trợ chờ confirms khi cấu hình chính xác; với broker-driven DLX, nguồn quorum có thể chọn **at-least-once dead lettering** để broker chờ internal confirms. Đối với nghiệp vụ đòi hỏi bàn giao bền qua process crash, **transactional outbox** tạo điểm chịu trách nhiệm trong DB, nhưng vẫn cần idempotency ở đích. Hãy coi source ACK, publisher confirm và error business processing là **ba kết quả khác nhau**.




