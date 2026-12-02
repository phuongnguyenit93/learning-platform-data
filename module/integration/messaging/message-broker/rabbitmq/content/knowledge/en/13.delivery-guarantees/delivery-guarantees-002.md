# At-most-once và at-least-once trong cấu hình ứng dụng thực tế

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **at-most-once** (có thể mất, không chủ động phát lại) và **at-least-once** (thử giao/xử lý lại cho đến khi được xác nhận theo chính sách) theo **từng ranh giới** của hệ thống RabbitMQ.
- Giải thích cách `autoAck`/`basicAck`, publisher confirms, `mandatory`/`basic.return`, queue durable, message persistent và quorum queue tác động đến khả năng mất hoặc nhận lặp thông điệp.
- Phân tích **cửa sổ sự cố** khi publish, khi consumer xử lý và giữa **DB commit → consumer ACK**; tránh nhầm publisher confirm với consumer acknowledgement.
- Cấu hình RabbitMQ Java Client và Spring AMQP cho hai chế độ thực hành; xây dựng **consumer idempotent**, retry có giới hạn và dead-letter có thể khôi phục.
- Chọn mức bảo đảm phù hợp từng nghiệp vụ (telemetry, email, lập hóa đơn, thanh toán), hiểu giới hạn của các phát biểu **“exactly once”**, và lập kế hoạch kiểm thử/giám sát.

## 1. Bảo đảm giao nhận là một hợp đồng, không phải một cờ bật

Trong hệ thống tích hợp bất đồng bộ, Order Service phát sự kiện:

```json
{
  "eventId": "evt-1001",
  "eventType": "commerce.order.created.v1",
  "orderId": "ord-9001",
  "schemaVersion": 1,
  "totalVnd": 125000
}
```

Exchange định tuyến thông điệp đến queue Billing; Billing lập hóa đơn trong PostgreSQL. Câu “message đã gửi thành công” có ít nhất **bốn** cách hiểu:

1. Producer đã gọi `basicPublish` thành công ở phía client.
2. RabbitMQ đã xác nhận **publisher confirm** cho lần publish.
3. Queue đã giao message và nhận được **consumer ACK**.
4. Billing đã **commit hóa đơn** đúng một lần trong database.

Đây là **các sự kiện khác nhau**. Không có một tham số RabbitMQ nào làm cho cả bốn ranh giới trở thành một transaction phân tán.

```mermaid
flowchart LR
    P["Order Service<br/>Publisher"] -->|"basic.publish"| E{"Exchange"}
    E -->|"binding"| Q[("Billing queue")]
    Q -->|"basic.deliver"| C["Billing consumer"]
    C -->|"INSERT + COMMIT"| DB[("Billing DB")]
    E -.->|"publisher confirm<br/>ACK / NACK"| P
    C -.->|"consumer ACK"| Q
```

**Trong bài này**, “at-most-once” và “at-least-once” trước hết mô tả **chiến lược gửi/nhận và xác nhận delivery**. Muốn phát biểu về *kết quả nghiệp vụ*, cần bổ sung transaction, idempotency và những giả định về thời gian lưu/khả năng khôi phục.

### 1.1. Định nghĩa thực hành

| Tiêu chí | At-most-once | At-least-once |
|---|---|---|
| Ý nghĩa mục tiêu | Một message không được chủ động giao lại khi đã coi là hoàn tất; **có thể mất** | Message có thể được giao lại nếu chưa xác nhận; **có thể trùng** |
| Khi consumer chết giữa xử lý | Message có thể đã bị bỏ khỏi queue | Delivery chưa ACK có thể được đưa lại queue |
| Bảo vệ mặc định trước xử lý trùng | Ít redelivery ở consumer, **không chặn producer publish trùng** | **Phải** chống trùng khi có tác dụng phụ |
| Độ phức tạp | Thấp | Cao hơn: ack, retry, DLQ, idempotency, giám sát |
| Lựa chọn điển hình | Dữ liệu giá trị thấp, chấp nhận mất mẫu | Công việc quan trọng cần phục hồi qua sự cố |
| Có bảo đảm xử lý thành công vô hạn không? | Không | **Không tự động**: cần đủ nguồn lực, retention/retry và chính sách lỗi |

**At-most-once không đồng nghĩa chắc chắn xử lý đúng một lần.** Nó cho phép **0 hoặc 1 lần** trong một phạm vi được xác định; message có thể bị mất. **At-least-once cũng không đồng nghĩa “không bao giờ mất dữ liệu”** khi queue bị xóa, TTL/overflow loại message, thiếu DLX hoặc message bị bỏ qua do lỗi ứng dụng.

### 1.2. Phải nêu rõ phạm vi

Trong review kiến trúc, thay vì chỉ ghi “RabbitMQ at-least-once”, hãy chỉ rõ:

- **Producer → broker:** có publisher confirms, xử lý returns, retry khi chưa rõ kết quả và nguồn dữ liệu để phát lại không?
- **Broker → queue:** queue có tồn tại/binding đúng, durable/persistent, quorum replication khi cần, không bị xóa bởi TTL/overflow không?
- **Queue → consumer:** dùng manual ack, xử lý redelivery và prefetch đúng không?
- **Consumer → kết quả nghiệp vụ:** transaction và idempotency có chặn hóa đơn/email/thanh toán trùng không?

Một kiến trúc có thể là “**at-least-once delivery** tới Billing” nhưng chỉ “**at-most-once side effect**” nếu Billing dùng unique constraint/idempotency để chặn tạo hóa đơn lặp. Hai mệnh đề này **không mâu thuẫn**.

## 2. At-most-once ở consumer: nhận xong coi như hoàn tất

Trong AMQP 0-9-1, có thể đăng ký consumer với `autoAck=true` (còn gọi là **automatic acknowledgement/no-ack**):

```java
channel.basicConsume(
        "lab.guarantee.atmost",
        true,             // AMQP automatic acknowledgement
        deliverCallback,
        cancelCallback);
```

Khi broker giao message theo chế độ này, nó **không chờ callback xử lý nghiệp vụ hoặc `basicAck` từ ứng dụng**. Vì vậy callback nhận body, bắt đầu xử lý, nhưng JVM có thể crash trước khi lưu kết quả. Broker **không có delivery outstanding** để phát lại vì delivery đã được xem là xác nhận.

```mermaid
sequenceDiagram
    participant Q as RabbitMQ queue
    participant C as Consumer autoAck=true
    participant DB as Database
    Q-->>C: basic.deliver (no-ack)
    Note over Q: Không chờ manual ACK
    C->>DB: Bắt đầu ghi
    C--xDB: JVM crash trước COMMIT
    Note over Q,DB: Không có redelivery dựa trên ACK đang chờ
```

### 2.1. Khi nào có thể chấp nhận?

Ví dụ:

- Một mẫu telemetry hoặc trạng thái UI được gửi liên tục; mất một vài mẫu không gây thiệt hại nghiệp vụ.
- Thông tin cập nhật mà giá trị mới nhất sẽ thay thế giá trị cũ, **đã xác nhận rõ** có thể mất mẫu.
- Một đường thu thập thử nghiệm chỉ đo lường xu hướng, không tính tiền hay lập chứng từ.

Không nên chọn chỉ vì `autoAck=true` làm code ngắn hơn hoặc trông có vẻ nhanh hơn. No-ack có thể khiến broker đẩy nhiều delivery khi consumer xử lý chậm; cần **giới hạn tải ở ứng dụng**, bởi prefetch dựa trên outstanding ACK không còn là hàng rào giống chế độ manual.

### 2.2. Những điều at-most-once không bảo vệ

- Producer có thể tự publish **hai lần** cùng event do retry hoặc bug, nên hai message *khác nhau* vẫn có thể gây duplicate.
- Một lần publish tới topic/fanout exchange có thể được route đến **nhiều queue** theo binding; at-most-once không có nghĩa chỉ tồn tại một bản sao trên toàn broker.
- Queue vẫn có thể bị xóa, hết hạn hoặc vượt giới hạn, ngay cả khi consumer chưa đọc.
- Nếu ứng dụng ACK sớm bằng **manual ack**, hiệu ứng mất công việc khi crash sau ACK **tương tự** no-ack dù về mặt giao thức nó gọi `basicAck` thủ công.

Vì vậy, hãy mô tả chính xác: *“Consumer chấp nhận mất delivery khi crash trong xử lý; không dùng redelivery làm cơ chế phục hồi.”*

## 3. At-least-once ở consumer: xác nhận **sau** xử lý

Với `autoAck=false`, RabbitMQ ghi nhận những delivery **chưa ACK**. Nếu channel hoặc connection đóng trước khi broker nhận `basicAck`, các delivery đó có thể được giao lại, theo khả năng và trạng thái queue.

```java
channel.basicQos(10);

channel.basicConsume(
        "lab.guarantee.atleast",
        false,           // manual ack
        (consumerTag, delivery) -> {
            long tag = delivery.getEnvelope().getDeliveryTag();
            processAndCommit(delivery);   // giả định commit thành công
            channel.basicAck(tag, false); // ACK sau commit
        },
        consumerTag -> System.err.println("Cancelled: " + consumerTag));
```

`processAndCommit` là hàm nghiệp vụ **minh họa**, cần được triển khai với transaction/idempotency. Nếu hàm đó throw exception, callback **không đến lệnh ACK**, nhưng cũng phải có chiến lược xử lý exception và retry thay vì bỏ mặc delivery unacked vĩnh viễn.

### 3.1. Hai timeline đối lập

**Xử lý bình thường:**

```text
Broker deliver tag=7
  → consumer validate message
  → INSERT invoice + processed_event
  → DB commit
  → consumer basicAck(7,false)
  → broker hoàn tất delivery ở queue này
```

**Crash trước ACK:**

```text
Broker deliver tag=7
  → consumer ghi DB / hoặc đang xử lý
  → JVM hoặc connection lỗi trước ACK
  → broker vẫn xem delivery chưa xác nhận
  → redelivery (có thể trên channel khác, delivery tag khác)
  → consumer kiểm tra eventId; xử lý/ack an toàn
```

### 3.2. ACK sau commit vẫn có thể tạo xử lý lặp

Giả sử transaction đã commit nhưng gói `basicAck` bị mất trên mạng. Broker không biết ứng dụng đã hoàn tất, nên có thể phát lại message. **Đây không phải lỗi thiết kế RabbitMQ**: broker không nhìn được transaction trong database ứng dụng.

```mermaid
sequenceDiagram
    participant Q as RabbitMQ
    participant C as Billing
    participant DB as Billing DB
    Q-->>C: Delivery eventId=evt-1001, tag=7
    C->>DB: Commit invoice + processed-event
    DB-->>C: OK
    C--xQ: basic.ack mất do connection lỗi
    Q-->>C: Redelivery eventId=evt-1001, tag mới
    C->>DB: Kiểm tra processed-event
    DB-->>C: Đã xử lý
    C->>Q: ACK delivery mới, không tạo invoice trùng
```

**At-least-once delivery dẫn tới yêu cầu idempotency.** Một ứng dụng lập hóa đơn không nên bỏ bảo vệ unique key vì “queue bền vững” hoặc “quorum đã replication”.

### 3.3. ACK, NACK và reject khác nhau

| Thao tác consumer | Ý nghĩa | Tác động với at-least-once |
|---|---|---|
| `basicAck(tag,false)` | Xử lý thành công/duplicate đã xác minh | Broker hoàn tất delivery |
| `basicNack(tag,false,true)` | Yêu cầu requeue | Có thể giao lại, **không tự có backoff** |
| `basicReject(tag,true)` | Từ chối và requeue một delivery | Có thể giao lại nhanh |
| `basicReject(tag,false)` | Từ chối, không requeue | Có thể dead-letter nếu cấu hình phù hợp, hoặc bị loại |
| Đóng channel/connection khi delivery chưa ACK | Delivery mất subscription đang sở hữu | Broker có thể requeue/redeliver |

**Không dùng `basicNack(...,requeue=true)` vô hạn** với JSON luôn sai, vì sẽ tạo vòng lặp nóng và làm backlog không tiến. At-least-once có ý nghĩa khi **lỗi tạm thời được thử lại có giới hạn và lỗi vĩnh viễn được cô lập/điều tra**, không phải retry bằng mọi giá.

## 4. Không chỉ ACK: publisher và queue cũng quyết định khả năng mất message

Một consumer dùng manual ACK **không cứu được** message chưa từng tới queue. Để xây dựng at-least-once ở nhiều ranh giới, phải xét cả publisher và broker.

### 4.1. Publisher confirms và trạng thái chưa rõ

```java
channel.confirmSelect();
channel.basicPublish(
        "lab.guarantee.events", "commerce.order.created.v1",
        true, properties, body);
channel.waitForConfirmsOrDie(5_000);
```

Ở đây:

- `confirmSelect` bật **publisher confirms** trên channel.
- `waitForConfirmsOrDie` chờ broker xác nhận các publish outstanding.
- **ACK** từ broker không có nghĩa consumer đã ACK, cũng không chứng minh Billing đã ghi hóa đơn.
- **Timeout hoặc connection loss** chỉ cho biết kết quả publish **chưa xác định**; broker có thể đã nhận message và ACK bị mất trên đường về.

Nếu producer retry sau timeout, message có thể xuất hiện **hai lần**. Muốn at-least-once ở producer, phải giữ **event ID ổn định**, có cơ chế retry sau sự cố và consumer idempotent.

### 4.2. `mandatory` và `basic.return`: ACK không bảo đảm đúng đích

Exchange đã nhận publish nhưng **không có binding phù hợp** vẫn có thể tạo publisher confirm ACK. Với `mandatory=true`, broker gửi `basic.return` khi message không định tuyến được theo cơ chế áp dụng; publisher phải xử lý **cả confirms và returns**.

| Tình huống | Confirm | Return khi mandatory | Ý nghĩa |
|---|---|---|---|
| Có binding vào queue Billing và queue chấp nhận | Thường ACK | Không | Đã được broker chấp nhận theo semantics |
| Không queue nào nhận | Vẫn có thể ACK | Có, nếu không có route thay thế | Không được đánh dấu đã tới Billing |
| Exchange bị sai tên/không tồn tại | Channel có thể đóng `404 NOT_FOUND` | Không phải NO_ROUTE thông thường | Sửa topology trước khi retry |
| Chỉ Notification nhận, Billing thiếu binding | Có thể ACK | Thường không | **Không** chứng minh Billing nhận |

**Mandatory return chỉ phát hiện trường hợp không có queue đích theo cơ chế định tuyến áp dụng**, không xác minh đầy đủ danh sách consumer group. Nếu yêu cầu cả Billing và Notification đều nhận sự kiện, cần **hai queue riêng, binding đúng và kiểm thử topology**.

### 4.3. Queue durable, message persistent và quorum

Một queue `durable=true` giúp tài nguyên queue tồn tại qua broker restart theo điều kiện hỗ trợ; message `deliveryMode=2` yêu cầu chế độ **persistent** của AMQP. Với dữ liệu quan trọng, thường cần **cả queue durable và message persistent**, đồng thời bật publisher confirms.

Với **quorum queue**, message được replication theo nhóm thành viên và confirm phản ánh điều kiện chấp nhận/quorum tương ứng, giúp chống lỗi node khi cluster đủ replica. Tuy nhiên:

- **Quorum queue một node không tạo khả năng chịu lỗi node**.
- Quorum không sửa routing/binding sai hoặc message chưa publish.
- Quorum không ngăn callback consumer tạo hóa đơn trùng sau redelivery.
- TTL, max-length, overflow, DLX, deletion và chính sách vận hành vẫn có thể ảnh hưởng retention/loss.

Đừng suy luận từ cụm từ “persistent + durable” rằng **không thể mất message trong mọi hoàn cảnh**, nhất là nếu broker/đĩa gặp sự cố không thể phục hồi hoặc ứng dụng xóa queue.

### 4.4. Các điểm có thể làm mất bảo đảm at-least-once

- Publisher **không xử lý returned-message** hoặc không lưu event để retry khi chưa nhận confirm.
- Producer đã commit order vào DB nhưng process chết trước khi gọi `basicPublish`.
- Queue/binding chưa tồn tại lúc publish; tạo queue sau **không tự replay** message cũ.
- Consumer ACK **trước khi** xử lý/commit.
- Consumer reject với `requeue=false` nhưng **chưa có DLX/parking queue**.
- TTL/max-length/overflow loại message trước khi xử lý; tài nguyên queue bị xóa/purge.
- Retry có giới hạn kết thúc ở DLQ nhưng **không có quy trình khôi phục**, trong khi nghiệp vụ yêu cầu cuối cùng phải xử lý thành công.
- Vận hành không đủ dung lượng/quorum, consumer không chạy lại hoặc chính sách giữ dữ liệu không đáp ứng thời gian gián đoạn.

**Kết luận phần này:** RabbitMQ cung cấp các cơ chế để xây dựng mức bảo đảm, **không tự bảo đảm toàn bộ vòng đời** chỉ vì một tham số được bật.

## 5. Ma trận sự cố: lúc nào mất, lúc nào trùng?

Hãy xem từng cửa sổ có thể xảy ra trong một workflow tạo hóa đơn. Giả sử publisher gửi một sự kiện qua exchange tới queue Billing và Billing ghi PostgreSQL.

| Điểm xảy ra sự cố | At-most-once (không chờ xác nhận xử lý) | At-least-once có manual ACK và phục hồi | Rủi ro còn lại |
|---|---|---|---|
| Producer crash **trước publish**, sau DB commit order | Event có thể không hề được gửi | **Vẫn mất** nếu không có outbox/nguồn phát lại | Khoảng hở DB → publish |
| Producer mất connection **sau publish**, trước confirm | Nếu không retry: có thể mất | Retry từ outbox theo cùng event ID | Có thể publish trùng |
| Exchange không có binding | Message không đến Billing | Manual ACK ở Billing **không giúp được** | Cần mandatory/returns + kiểm thử topology |
| Broker/queue mất dữ liệu trước khi giữ bền vững | Có thể mất | Durable/persistent/confirm/quorum giảm rủi ro | Giới hạn cấu hình, độ bền phần cứng và cluster |
| Consumer crash **trước xử lý** | No-ack: có thể mất | Delivery chưa ACK có thể redeliver | Cần broker và queue còn hoạt động |
| Consumer crash **giữa DB transaction** | No-ack: có thể mất | Transaction rollback; delivery chưa ACK được thử lại | Nếu gọi dịch vụ ngoài, trạng thái có thể chưa rõ |
| DB commit **xong nhưng ACK chưa tới broker** | Phụ thuộc chiến lược ACK sớm hay muộn | Redelivery có thể xảy ra | Phải idempotent để không ghi trùng |
| Consumer nhận payload luôn lỗi | Có thể bỏ qua/mất | Retry nóng không làm lỗi biến mất | DLQ/parking và cơ chế khôi phục |
| Queue đầy, TTL hết hạn hoặc policy loại message | Có thể mất | **Vẫn có thể mất** dù manual ACK | Kiểm soát retention, overflow, DLX |
| Consumer group thêm sau khi message đã publish | Không có backlog lịch sử | **Không tự nhận lại lịch sử** | Event store, stream hoặc backfill riêng |

Như vậy **at-least-once không phải chỉ số “luôn thành công 100%”**. Nó mô tả chiến lược **không tự bỏ delivery chưa xác nhận**, với giả định nguồn dữ liệu, queue và khả năng thử lại còn tồn tại. Nếu nghiệp vụ yêu cầu mọi hóa đơn cuối cùng đều được lập, phải thêm **SLO, cảnh báo, DLQ/replay và đối soát**.

### 5.1. Hai phản ví dụ quan trọng

**Phản ví dụ 1 — manual ACK nhưng mất message trước queue:**

```text
Order DB COMMIT
    ↓
Producer gửi vào exchange với routing key sai
    ↓
Broker confirm ACK (không có queue đích; mandatory=false)
    ↓
Không có delivery để consumer manual ACK
```

Sửa bằng quản lý topology, `mandatory=true`, xử lý `basic.return` và dùng outbox/nguồn retry.

**Phản ví dụ 2 — queue bền vững nhưng hóa đơn trùng:**

```text
Billing nhận evt-1001, transaction tạo invoice và COMMIT
    ↓
Connection mất trước basicAck
    ↓
Quorum queue phát lại delivery
    ↓
Consumer khác tạo invoice lần nữa nếu không dedupe
```

Sửa bằng **unique constraint trên khóa nghiệp vụ + processed event ID trong transaction**, không phải bằng cách bỏ manual ACK.

## 6. Chọn mức bảo đảm theo nghiệp vụ

Không có cấu hình nào vừa đơn giản như no-ack, vừa đảm bảo phục hồi và không có duplicate tuyệt đối mà không phải trả chi phí thiết kế.

| Workload | Mất một phần thông điệp có chấp nhận? | Xử lý trùng có gây hại? | Hướng thiết kế |
|---|---|---|---|
| Telemetry hiển thị cập nhật liên tục | Có thể | Thường ít | At-most-once khi đã định nghĩa rõ chấp nhận mất mẫu; có thể dùng batching |
| Email thông báo | Tùy loại email | Có, gửi lặp gây phiền | At-least-once + dedupe theo notification ID, retry backoff/DLQ |
| Đồng bộ chỉ mục tìm kiếm | Thường có thể khôi phục từ nguồn chính | Trùng thường có thể xử lý idempotent | At-least-once + upsert theo version, có reindex/backfill |
| Lập hóa đơn | **Không** theo hợp đồng nghiệp vụ | Rất nghiêm trọng | Publisher confirm/outbox, durable/quorum phù hợp, manual ACK, DB transaction + unique |
| Thanh toán | **Không** | **Cực kỳ nghiêm trọng** | At-least-once delivery nhưng API idempotency key, đối soát trạng thái và giới hạn retry |
| Phân tích sự kiện cần replay lâu dài | Tùy retention | Thường dedupe được | Stream/event log với retention/offset; không suy luận queue classic là kho lịch sử vô hạn |

**Cách chọn:** xác định sự kiện nào có thể bỏ mất, yêu cầu phục hồi sau bao lâu, chi phí duplicate, thời hạn xử lý và mức độ chịu lỗi node. Sau đó mới chọn auto/manual ACK, queue type, retry/DLQ và lượng replica.

### 6.1. “Exactly-once” nên hiểu theo phạm vi nào?

Ở mức tích hợp nhiều hệ thống, **exactly-once end-to-end** thường không thể đạt chỉ bằng một chế độ ACK. Có thể xây dựng **effectively-once business effect**:

1. Message có thể được giao **nhiều lần**.
2. Consumer nhận diện cùng `eventId`/khóa nghiệp vụ.
3. Transaction + unique constraint bảo đảm **không ghi hóa đơn hai lần**.
4. Sau khi xác định thành công/đã xử lý, consumer ACK từng delivery.

Đây là “một tác dụng phụ nghiệp vụ” theo phạm vi ràng buộc đã triển khai, **không phải tuyên bố RabbitMQ chỉ giao message một lần**.

## 7. Lab: hai queue nhận cùng sự kiện, hai chế độ ACK khác nhau

Để nhìn thấy sự khác biệt mà không ảnh hưởng hệ thống thật, dùng **hai queue riêng**:

```mermaid
flowchart LR
    P["Publisher<br/>một eventId"] --> E{"Topic exchange<br/>lab.guarantee.events"}
    E -->|"commerce.order.created.v1"| A[("lab.guarantee.atmost")]
    E -->|"commerce.order.created.v1"| B[("lab.guarantee.atleast")]
    A --> C1["Consumer A<br/>autoAck=true"]
    B --> C2["Consumer B<br/>autoAck=false"]
```

Mỗi lần publish `commerce.order.created.v1` đến **cả hai queue**. Điều này giúp quan sát **hai chiến lược nhận độc lập**; không nhầm với việc hai consumer cạnh tranh cùng một queue. Một message cùng `eventId` xuất hiện ở hai queue là **đúng thiết kế pub/sub**, không phải redelivery trùng.

### 7.1. Điều kiện thực hành

- RabbitMQ đang chạy ở `localhost:5672` và vhost `rabbitmq_lab` đã có.
- Tài khoản `lab_student` có quyền `configure/write/read` phù hợp với tên `lab.*` trong vhost này.
- Mật khẩu trong biến môi trường `RABBITMQ_PASSWORD`.
- Java 17+, dependency `com.rabbitmq:amqp-client` và `com.fasterxml.jackson.core:jackson-databind` nếu chạy parser ở consumer.
- Chỉ làm trên queue lab cô lập; **không purge, xóa hay cố ý crash** ứng dụng đang giữ dữ liệu quan trọng.

Nếu Java chạy trong một container khác, `localhost` trỏ về chính container Java; đổi host thành địa chỉ RabbitMQ có thể truy cập từ mạng của ứng dụng.

### 7.2. Publisher dùng confirms và return callback

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicBoolean;

public class DeliveryGuaranteePublisher {
    private static final String EXCHANGE = "lab.guarantee.events";
    private static final String KEY = "commerce.order.created.v1";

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

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare(
                    EXCHANGE, BuiltinExchangeType.TOPIC, true);
            channel.queueDeclare(
                    "lab.guarantee.atmost", true, false, false, null);
            channel.queueDeclare(
                    "lab.guarantee.atleast", true, false, false, null);
            channel.queueBind(
                    "lab.guarantee.atmost", EXCHANGE, KEY);
            channel.queueBind(
                    "lab.guarantee.atleast", EXCHANGE, KEY);

            AtomicBoolean returned = new AtomicBoolean(false);
            channel.addReturnListener(
                    (replyCode, replyText, exchange, routingKey,
                     properties, body) -> {
                        returned.set(true);
                        System.err.println(
                                "Unroutable: " + routingKey + " " + replyText);
                    });

            channel.confirmSelect();

            String eventId = "evt-" + java.util.UUID.randomUUID();
            String json = """
                    {"eventId":"%s","orderId":"ord-9001",
                     "schemaVersion":1,"totalVnd":125000}
                    """.formatted(eventId);

            byte[] body = json.getBytes(StandardCharsets.UTF_8);
            AMQP.BasicProperties properties =
                    new AMQP.BasicProperties.Builder()
                            .contentType("application/json")
                            .contentEncoding("utf-8")
                            .messageId(eventId)
                            .deliveryMode(2) // persistent
                            .build();

            channel.basicPublish(
                    EXCHANGE, KEY, true, properties, body);
            channel.waitForConfirmsOrDie(5_000);

            if (returned.get()) {
                System.err.println(
                        "Broker confirmed publish, BUT no queue received it");
            } else {
                System.out.println(
                        "Broker confirmed publish " + eventId);
            }
        }
    }
}
```

**Đọc kết quả đúng:**

- Với hai queue/binding đúng, publisher nhận ACK theo confirm mode; sự kiện được định tuyến vào hai queue theo semantics RabbitMQ.
- Nếu thay key thành một key không khớp và không có route thay thế, publisher có thể nhận **basic.return + publisher confirm ACK**. Không đánh dấu “đã được xử lý” chỉ vì có ACK.
- Trong lab này message ID được tạo mới mỗi **lần gọi main** để dễ phân biệt. **Trong production, retry cùng một sự kiện phải giữ event ID gốc**, không tạo UUID mới khi confirm timeout.
- Code dùng một publish mỗi channel, nên biến `returned` đơn giản vẫn phân biệt được trường hợp thiếu route. Với nhiều publish đồng thời, phải **tương quan return/confirm theo từng message**, ví dụ publisher seqNo, correlation ID và outbox.

### 7.3. Consumer A: at-most-once với `autoAck=true`

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public class AtMostOnceConsumer {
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

        CountDownLatch observed = new CountDownLatch(1);

        try (Connection conn = factory.newConnection();
             Channel channel = conn.createChannel()) {
            String consumerTag = channel.basicConsume(
                    "lab.guarantee.atmost",
                    true,  // broker không đợi basicAck
                    (tag, delivery) -> {
                        System.out.println(
                                new String(delivery.getBody(),
                                        StandardCharsets.UTF_8));
                        // Thử xử lý hoặc mô phỏng lỗi tại đây.
                        // Không gọi basicAck: subscription là no-ack.
                        observed.countDown();
                    },
                    tag -> observed.countDown());

            observed.await(30, TimeUnit.SECONDS);
            if (channel.isOpen()) {
                channel.basicCancel(consumerTag);
            }
        }
    }
}
```

Với consumer này, RabbitMQ **không chờ kết quả của callback**. Nếu crash sau khi message được giao nhưng trước khi tác dụng phụ hoàn tất, queue không giữ trạng thái unacked để phát lại. **Không dùng chương trình này để xử lý hóa đơn hoặc thanh toán thật.**

### 7.4. Consumer B: at-least-once với manual ACK

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public class AtLeastOnceConsumer {
    private static final ObjectMapper MAPPER = new ObjectMapper();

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

        CountDownLatch observed = new CountDownLatch(1);

        try (Connection conn = factory.newConnection();
             Channel channel = conn.createChannel()) {
            channel.basicQos(5);

            String consumerTag = channel.basicConsume(
                    "lab.guarantee.atleast",
                    false, // manual ACK
                    (tag, delivery) -> {
                        long deliveryTag =
                                delivery.getEnvelope().getDeliveryTag();
                        try {
                            String eventId = validate(
                                    delivery.getBody(),
                                    delivery.getProperties().getContentType());

                            // DEMO: chỉ log. Production cần DB transaction,
                            // dedupe bằng eventId và COMMIT trước ACK.
                            System.out.println(
                                    "Processed " + eventId
                                    + " redeliver="
                                    + delivery.getEnvelope().isRedeliver());
                        } catch (JsonProcessingException
                                 | IllegalArgumentException invalid) {
                            System.err.println(
                                    "Invalid message: " + invalid.getMessage());
                            // Trong lab, reject không requeue.
                            // Nếu chưa có DLX, message sẽ bị loại.
                            try {
                                channel.basicReject(deliveryTag, false);
                            } finally {
                                observed.countDown();
                            }
                            return;
                        }

                        // ACK tách khỏi catch validate, tránh double ACK.
                        try {
                            channel.basicAck(deliveryTag, false);
                        } finally {
                            observed.countDown();
                        }
                    },
                    tag -> observed.countDown());

            observed.await(30, TimeUnit.SECONDS);
            if (channel.isOpen()) {
                channel.basicCancel(consumerTag);
            }
        }
    }

    private static String validate(byte[] body, String contentType)
            throws JsonProcessingException {
        if (!"application/json".equals(contentType)) {
            throw new IllegalArgumentException("Invalid content type");
        }
        if (body.length == 0 || body.length > 64 * 1024) {
            throw new IllegalArgumentException("Invalid payload length");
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
            throw new IllegalArgumentException("Invalid event contract");
        }
        return json.path("eventId").asText();
    }
}
```

**Giới hạn quan trọng:** callback chỉ log message; đó **không phải DB commit**, và chương trình chưa triển khai idempotency bền vững. Đây là demo **cơ chế manual ACK**, không phải một consumer tài chính at-least-once hoàn chỉnh. Với dữ liệu lỗi, `basicReject(tag,false)` có thể loại message nếu queue chưa có DLX; phải cấu hình parking/DLQ trước khi dùng vào nghiệp vụ quan trọng.

**Lỗi của chính thao tác ACK** cần được theo dõi riêng. Không viết `catch(Exception) { basicReject(tag,false); }` bao quanh cả `basicAck`, vì khi ACK đã đến broker nhưng client bị mất kết nối, lệnh reject tiếp có thể dùng tag đã xử lý hoặc channel đã đóng.

### 7.5. Quan sát hai queue

Với broker lab trong container `rabbitmq-lab`:

```powershell
docker exec rabbitmq-lab rabbitmqctl list_exchanges -p rabbitmq_lab name type
docker exec rabbitmq-lab rabbitmqctl list_bindings -p rabbitmq_lab source_name destination_name routing_key
docker exec rabbitmq-lab rabbitmqctl list_queues -p rabbitmq_lab name type consumers messages_ready messages_unacknowledged
```

**Thực hành theo thứ tự:**

1. Chạy `DeliveryGuaranteePublisher` tạo topology và gửi một event.
2. Chạy `AtMostOnceConsumer`, quan sát queue `lab.guarantee.atmost`.
3. Chạy `AtLeastOnceConsumer`, quan sát queue `lab.guarantee.atleast`.
4. Lặp lại với event ID mới; thêm một bước xử lý chậm trong lab để quan sát unacked ở consumer manual.
5. Trong vhost cô lập, thử **kết thúc consumer khi đang xử lý nhưng trước ACK**: message manual-ack có thể được giao lại; message no-ack không có trạng thái unacked tương đương.

Nếu queue có message từ lần thử trước, consumer có thể đọc message cũ trước. **Không purge queue để đạt kết quả đẹp** nếu queue đang lưu dữ liệu có giá trị. Với ứng dụng thực, cần shutdown/recovery và quan sát toàn bộ quá trình thay vì một chương trình demo chờ tối đa 30 giây.

## 8. Spring AMQP: `NONE`, `AUTO` và `MANUAL` không được đánh đồng

Spring Boot với `spring-boot-starter-amqp` cung cấp `@RabbitListener` và listener container. Cần phân biệt ba **acknowledgement mode** của Spring:

| Spring container mode | Nghĩa thực tế | Khi nào RabbitMQ coi delivery hoàn tất? |
|---|---|---|
| `NONE` | Consumer dùng **AMQP no-ack** | Không chờ listener xử lý hoặc manual ACK; gần mô hình at-most-once |
| `AUTO` | Spring container quyết định ACK/NACK sau khi listener trả về hoặc throw | Thường ACK khi listener chạy thành công, với retry/error policy của container |
| `MANUAL` | Method listener hoặc logic ứng dụng gọi `basicAck`/`basicNack` | Tại thao tác ACK/NACK của code trên **channel nhận delivery** |

**Spring `AUTO` không giống AMQP `autoAck=true`.** Đây là nhầm lẫn thường khiến người mới nghĩ Spring listener mặc định có thể mất job ngay sau khi broker đẩy. Trong Spring, `AUTO` thường dùng **manual acknowledgements ở tầng AMQP bên dưới**, nhưng framework chủ động gửi ACK sau method trả về thành công.

### 8.1. Khai báo hai listener container trong Spring

Nếu dùng Spring Boot/Spring AMQP theo cấu hình mẫu bên dưới:

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class DeliveryGuaranteeListenerConfig {
    @Bean
    SimpleRabbitListenerContainerFactory atMostFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.NONE);
        factory.setConcurrentConsumers(1);
        return factory;
    }

    @Bean
    SimpleRabbitListenerContainerFactory atLeastFactory(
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

**Thận trọng:** factory `NONE` không đợi consumer ACK; prefetch của manual ACK không tạo cùng giới hạn unacked khi dùng no-ack. Factory `MANUAL` với 2–4 consumer có thể xử lý nhiều delivery song song trên **cùng queue**; đó là cạnh tranh xử lý trong một consumer group, không tạo bản sao message cho từng instance.

### 8.2. At-most-once Spring listener

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class BestEffortTelemetryListener {
    @RabbitListener(
            queues = "lab.guarantee.atmost",
            containerFactory = "atMostFactory")
    public void onEvent(Message message) {
        String text = new String(
                message.getBody(), StandardCharsets.UTF_8);
        System.out.println("Best-effort event: " + text);

        // KHÔNG gọi basicAck:
        // AcknowledgeMode.NONE = AMQP no-ack.
        // Nếu xử lý thất bại, không kỳ vọng RabbitMQ redeliver.
    }
}
```

Ví dụ chỉ log telemetry, **không an toàn cho hóa đơn**. Việc listener ném exception sau khi broker giao message sẽ không làm delivery tự có cơ chế manual-ack redelivery, vì subscription đã chọn `NONE`.

### 8.3. DDL cho idempotent Billing consumer

Để nhận at-least-once mà **không tạo hóa đơn trùng**, ví dụ PostgreSQL:

```sql
CREATE TABLE processed_messages (
    consumer_group VARCHAR(80) NOT NULL,
    event_id VARCHAR(120) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_group, event_id)
);

CREATE TABLE invoices (
    invoice_id BIGSERIAL PRIMARY KEY,
    order_id VARCHAR(120) NOT NULL UNIQUE,
    total_vnd BIGINT NOT NULL CHECK (total_vnd >= 0)
);
```

**Vai trò từng ràng buộc:**

- `PRIMARY KEY(consumer_group,event_id)` ngăn cùng consumer group xử lý một event hai lần.
- `UNIQUE(order_id)` bảo vệ nghiệp vụ **một đơn hàng chỉ có một hóa đơn**, kể cả khi hai event ID khác nhau yêu cầu tạo hóa đơn cho cùng `orderId`.
- Hai thao tác lưu processed ID và hóa đơn phải ở **cùng DB transaction** để rollback cùng nhau khi lỗi.

Nếu Billing xử lý xong `evt-1001`, Notification **không được** lấy trạng thái đó để kết luận chính nó đã gửi thông báo: mỗi consumer group ghi nhận tiến độ riêng.

### 8.4. Transaction service có dấu chống trùng

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

record OrderCreated(
        String eventId, String orderId, long totalVnd) {}

@Service
class BillingTransactionService {
    private final JdbcTemplate jdbc;

    BillingTransactionService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void apply(OrderCreated event) {
        int inserted = jdbc.update(
                """
                INSERT INTO processed_messages (consumer_group, event_id)
                VALUES (?, ?)
                ON CONFLICT (consumer_group, event_id) DO NOTHING
                """,
                "billing", event.eventId());

        if (inserted == 0) {
            // Trùng eventId trong cùng consumer group:
            // không lập hóa đơn lần nữa.
            return;
        }

        jdbc.update(
                "INSERT INTO invoices (order_id, total_vnd) VALUES (?, ?)",
                event.orderId(), event.totalVnd());

        // Khi INSERT invoice lỗi, @Transactional rollback
        // cả dấu processed_messages, không ACK oan.
    }
}
```

`@Transactional` trên bean service riêng có hiệu lực khi được gọi qua Spring proxy và transaction manager được cấu hình đúng. Trong production, phải có database migration, giới hạn kết nối, timeout, phân loại `DataAccessException` và kiểm thử cạnh tranh hai worker.

### 8.5. At-least-once Spring listener: validate → commit → ACK

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.dao.TransientDataAccessException;
import org.springframework.stereotype.Component;

class InvalidMessageException extends RuntimeException {
    InvalidMessageException(String reason) { super(reason); }
    InvalidMessageException(String reason, Throwable cause) {
        super(reason, cause);
    }
}

@Component
class BillingAtLeastOnceListener {
    private final ObjectMapper mapper;
    private final BillingTransactionService service;

    BillingAtLeastOnceListener(
            ObjectMapper mapper, BillingTransactionService service) {
        this.mapper = mapper;
        this.service = service;
    }

    @RabbitListener(
            queues = "lab.guarantee.atleast",
            containerFactory = "atLeastFactory")
    public void onEvent(Message message, Channel channel) throws Exception {
        long tag = message.getMessageProperties().getDeliveryTag();
        OrderCreated event;
        try {
            event = parse(message);
        } catch (InvalidMessageException invalid) {
            // Chỉ dùng khi queue có DLX/parking phù hợp.
            // Nếu chưa có DLX, message có thể bị loại.
            channel.basicReject(tag, false);
            return;
        }

        try {
            // Gọi bean khác, để DB commit trước khi return.
            service.apply(event);
        } catch (TransientDataAccessException transientDbProblem) {
            // Chỉ lab: nhóm lỗi DB tạm thời có thể retry.
            // Production PHẢI có backoff/giới hạn retry để tránh loop.
            channel.basicNack(tag, false, true);
            return;
        }

        // Thành công hoặc duplicate đã được xác minh:
        // ACK đúng delivery trên CHÍNH channel nhận.
        // Không catch lỗi ACK rồi reject delivery lần nữa.
        channel.basicAck(tag, false);
    }

    private OrderCreated parse(Message message) {
        var props = message.getMessageProperties();
        if (!"application/json".equals(props.getContentType())
                || !"utf-8".equalsIgnoreCase(props.getContentEncoding())) {
            throw new InvalidMessageException("Unsupported content format");
        }
        byte[] body = message.getBody();
        if (body.length == 0 || body.length > 64 * 1024) {
            throw new InvalidMessageException("Invalid body length");
        }

        JsonNode json;
        try {
            json = mapper.readTree(body);
        } catch (JsonProcessingException ex) {
            throw new InvalidMessageException("Malformed JSON", ex);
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
            throw new InvalidMessageException("Invalid event contract");
        }

        return new OrderCreated(
                json.path("eventId").asText(),
                json.path("orderId").asText(),
                json.path("totalVnd").longValue());
    }
}
```

**Trình tự quyết định:**

1. Listener nhận delivery trên queue `lab.guarantee.atleast`.
2. Đọc `deliveryTag` của **delivery hiện tại**, không lấy tag từ message trước.
3. Parse JSON/schema; payload cố định lỗi sẽ reject không requeue **theo chính sách cần có DLX**.
4. `service.apply` chèn dấu event và hóa đơn cùng transaction; nếu duplicate sẽ không tạo hóa đơn nữa.
5. Sau commit, listener gọi `basicAck(tag,false)`.
6. Với lỗi database thuộc nhánh được minh họa, code requeue. **Trong production không nên dùng requeue tức thì như chính sách retry duy nhất**; dùng delay/backoff, giới hạn số lần và nhánh DLQ.

**Giới hạn của code:** chỉ `TransientDataAccessException` được bắt để thử lại ngay trong lab. Các lỗi như vi phạm unique constraint, ngoại lệ nghiệp vụ, kết quả transaction DB chưa rõ, lỗi ACK/channel và graceful shutdown cần **error handler/parking/retry policy riêng**; không để delivery unacked vĩnh viễn hoặc retry nóng. Đây là bài lab minh họa ranh giới xử lý, không phải một hệ thống tài chính production hoàn chỉnh.

### 8.6. Cấu hình kết nối, acknowledgement và confirms

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: rabbitmq_lab
    username: lab_student
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Các listener ở trên chọn **factory tường minh** qua `containerFactory`. Nếu thay bằng Spring Boot auto-configured `simple` container, có thể cấu hình `spring.rabbitmq.listener.simple.acknowledge-mode`, `prefetch`, `concurrency` v.v. Không để cấu hình YAML và factory riêng mâu thuẫn rồi không biết listener đang dùng mode nào.

### 8.7. Spring publisher: confirm và return là hai kết quả khác nhau

Với `RabbitTemplate`, tạo `CorrelationData` để theo dõi từng publish:

```java
import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

// Đặt trong bean publisher có RabbitTemplate được inject.
String eventId = "evt-1001";
String json = """
        {"eventId":"evt-1001","orderId":"ord-9001",
         "schemaVersion":1,"totalVnd":125000}
        """;

MessageProperties props = new MessageProperties();
props.setContentType("application/json");
props.setContentEncoding("utf-8");
props.setMessageId(eventId);
props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);

CorrelationData correlation = new CorrelationData(eventId);
template.send(
        "lab.guarantee.events",
        "commerce.order.created.v1",
        new Message(json.getBytes(StandardCharsets.UTF_8), props),
        correlation);

CorrelationData.Confirm confirm =
        correlation.getFuture().get(10, TimeUnit.SECONDS);

if (!confirm.isAck()) {
    throw new IllegalStateException(
            "Broker NACK: " + confirm.getReason());
}
if (correlation.getReturned() != null) {
    throw new IllegalStateException(
            "Broker ACK nhưng message không route được");
}
// Đã qua bước xác nhận broker/routing tối thiểu,
// KHÔNG suy ra Billing đã ghi hóa đơn.
```

Đây là **mảnh code trong một phương thức** có biến `template`; không phải class Java độc lập. Timeout của `get` phải được đưa vào trạng thái **UNKNOWN**, không kết luận message chắc chắn chưa được broker nhận. Khi publish nhiều message cùng lúc, mỗi lần publish cần correlation ID riêng để không nhầm confirm/return.

Nếu dùng `MessageDeliveryMode.PERSISTENT` trong Spring, nên đặt nó tường minh khi hợp đồng yêu cầu; không phụ thuộc một giả định chưa được kiểm tra về message converter. Đồng thời cần consumer idempotency và transactional outbox khi cần độ tin cậy xuyên DB/publisher.

## 9. Retry và dead-letter: bảo đảm giao nhận không phải vòng lặp vô hạn

Consumer xử lý message at-least-once có thể đối mặt với hai nhóm lỗi rất khác nhau:

- **Lỗi cố định:** JSON sai định dạng, schema version không hỗ trợ, thiếu khóa nghiệp vụ bắt buộc.
- **Lỗi tạm thời:** DB mất kết nối, cổng email bị giới hạn tốc độ, API timeout, hệ thống phụ thuộc tạm quá tải.

Nếu mọi exception đều dẫn đến `basicNack(tag,false,true)`, một payload lỗi cố định có thể được giao lại gần như ngay lập tức, chiếm CPU và gây **retry storm**.

### 9.1. Ma trận quyết định trong consumer

| Trạng thái nghiệp vụ | Quyết định điển hình | Vì sao? |
|---|---|---|
| Xử lý và DB commit thành công | `basicAck(tag,false)` | Trách nhiệm consumer đã hoàn tất |
| Event đã xử lý bởi đúng consumer group | `basicAck(tag,false)` | Dedupe thành công, không tạo tác dụng phụ lần hai |
| JSON/contract sai vĩnh viễn | `basicReject(tag,false)` **nếu DLX đã có** | Chuyển parking/DLQ để điều tra thay vì requeue nóng |
| Phụ thuộc tạm lỗi, có retry scheduler | Đưa vào retry có backoff và lưu trạng thái/confirm | Tách thời gian chờ khỏi queue chính |
| Phụ thuộc tạm lỗi, chưa có retry có độ trễ | Chọn giải pháp an toàn theo policy; không tự ACK mất message | Cần thiết kế trước khi chạy production |
| Quá số lần thử hoặc quá deadline | Parking/DLQ + alert và replay theo hợp đồng | Không chiếm dụng vô hạn tài nguyên |
| ACK/connection mất sau DB commit | Để broker redeliver nếu cần, dedupe lần sau | Không ACK lại tag cũ trên channel khác |

### 9.2. Dead-letter queue phải có topology thực

Một queue chỉ đưa message vào DLQ nếu được cấu hình **dead-letter exchange** với đích phù hợp; `basicReject(...,false)` không tự tạo DLX/queue.

```mermaid
flowchart LR
    E{"Main exchange"} --> Q[("Work queue")]
    Q --> C["Consumer"]
    C -->|"success + ACK"| S["Business state committed"]
    C -->|"reject/no requeue"| DLX{"Dead-letter exchange"}
    DLX --> DLQ[("Parking / DLQ")]
    DLQ --> R["Điều tra, sửa lỗi,<br/>replay có kiểm soát"]
```

Những điều cần kiểm tra:

1. DLX/queue DLQ/binding đã có và đúng routing key.
2. Queue có DLX policy/arguments áp dụng như mong muốn.
3. Quyền, retention, giới hạn tải và độ bền của DLQ phù hợp.
4. Message bị dead-letter còn đủ `eventId`, schema/version, nguyên nhân để điều tra.
5. Có **quy trình replay** sau khi sửa nguồn lỗi hoặc nâng consumer.

Với một số queue type/cấu hình, RabbitMQ có cơ chế **at-least-once dead-lettering** để tăng độ tin cậy đường dead-letter; cần đối chiếu loại queue, phiên bản và điều kiện bật. Không mặc định mọi lần dead-letter đều là transaction bền vững không thể mất.

### 9.3. Retry trì hoãn thay vì requeue ngay

Có thể thiết kế retry bằng queue có TTL + DLX, scheduler hoặc một outbox retry. Luồng ý tưởng:

```text
Work queue → consumer gặp lỗi transient
     → ghi/truyền yêu cầu retry an toàn
     → retry queue/scheduler giữ đến thời điểm tiếp theo
     → route lại work queue
     → consumer xử lý lần tiếp theo

Nếu hết số lượt → parking/DLQ → cảnh báo/điều tra
```

**Cẩn thận khi consumer tự republish vào retry exchange:** nếu app ACK message gốc **trước khi** retry được broker xác nhận, có thể mất message. Nếu retry được broker xác nhận nhưng ACK message gốc bị mất, có thể có **hai bản sao**. Vì vậy cần publisher confirms, event ID ổn định, cơ chế lưu trạng thái và idempotency.

**Không có “exactly once republish + ack” tự động** chỉ bằng một cặp lệnh `basicPublish` và `basicAck` trên các channel.

### 9.4. Chính sách kết thúc retry

Với lỗi tạm thời, định nghĩa:

- Số lần thử tối đa và thời gian tối đa cho một yêu cầu.
- Backoff (có thể lũy tiến) và jitter.
- Khóa idempotency không đổi trong mọi lần thử cùng event.
- Những mã lỗi **không nên thử lại** (schema, quyền, yêu cầu nghiệp vụ sai).
- Parking queue/DLQ và đội/thiết bị cảnh báo chịu trách nhiệm.
- Quy trình đối soát trường hợp API ngoài timeout nhưng thực ra đã thành công.

Nếu retry dừng ở DLQ và không có người/worker sửa lỗi, **at-least-once delivery attempt không đồng nghĩa cuối cùng đã tạo hóa đơn**. Hợp đồng nghiệp vụ phải nêu rõ thời hạn và cơ chế hoàn tất.

## 10. Bảo đảm từ Order DB đến Billing DB: outbox và inbox

Chỉ có publisher confirms không giải quyết được trường hợp Order Service **commit đơn hàng thành công nhưng process crash trước khi bắt đầu publish**.

```text
Order DB: COMMIT order SUCCESS
          ↓
   process crash
          ↓
basicPublish chưa từng được gọi

Publisher confirms không có lần publish nào để xác nhận.
```

### 10.1. Transactional outbox

Một cách thiết kế:

1. Trong **một transaction Order DB**, ghi order và một record `outbox_events` chứa event.
2. Outbox worker lấy record `PENDING`, publish đến RabbitMQ và theo dõi confirm/return.
3. Chỉ đánh dấu `SENT` khi broker đã xác nhận theo điều kiện tối thiểu và không có return trái hợp đồng.
4. Nếu timeout/mất connection, record được giữ để retry cùng `eventId`.

```mermaid
flowchart LR
    O["Order Service"] --> TX["DB transaction:<br/>order + outbox record"]
    TX --> OD[("Order DB / Outbox")]
    OD --> W["Outbox publisher"]
    W -->|"publish + confirms/returns"| R{"RabbitMQ"}
    R --> BQ[("Billing queue")]
    BQ --> BC["Billing consumer"]
    BC --> BT["DB transaction:<br/>processed-event + invoice"]
    BT --> BD[("Billing DB")]
    BC -.->|"ACK sau commit"| BQ
```

Ví dụ PostgreSQL:

```sql
CREATE TABLE outbox_events (
    event_id VARCHAR(120) PRIMARY KEY,
    exchange_name VARCHAR(180) NOT NULL,
    routing_key VARCHAR(180) NOT NULL,
    payload_json TEXT NOT NULL,
    status VARCHAR(24) NOT NULL DEFAULT 'PENDING',
    attempts INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

Với bảng `orders` đã tồn tại theo hệ thống:

```sql
BEGIN;

INSERT INTO orders (order_id, status)
VALUES ('ord-9001', 'CREATED');

INSERT INTO outbox_events (
    event_id, exchange_name, routing_key, payload_json)
VALUES (
    'evt-1001', 'lab.guarantee.events',
    'commerce.order.created.v1',
    '{"eventId":"evt-1001","orderId":"ord-9001",'
    || '"schemaVersion":1,"totalVnd":125000}'
);

COMMIT;
```

*Lưu ý:* DDL `orders` và cách chọn record outbox không được trình bày trong snippet; hệ thống thực cần migration, worker lock/lease và giới hạn retry phù hợp.

### 10.2. Tại sao outbox vẫn phát trùng?

```text
Outbox PENDING
  → worker publish evt-1001
  → broker ACK
  → worker crash trước khi update SENT
  → worker khác publish lại evt-1001
```

Để không mất event, worker có thể phải retry; để không lập hai hóa đơn, Billing phải **idempotent**. Outbox không biến tổng thể thành exactly-once delivery. Nó thu hẹp nguy cơ mất event trước publish và hỗ trợ **at-least-once publication**, chấp nhận khả năng duplicate có kiểm soát.

### 10.3. Inbox/processed-event ở consumer

Trong Billing DB, dùng bảng `processed_messages` với khóa `(consumer_group,event_id)` như phần Spring AMQP. Khi cùng `evt-1001` đến lại:

- Nếu chưa có dấu processed, transaction tạo invoice và dấu.
- Nếu đã có dấu, consumer không tạo lại invoice; vẫn ACK delivery.
- Nếu insert invoice thất bại, transaction rollback cả dấu, để lần thử sau không bỏ qua tác vụ chưa hoàn tất.

**Không chỉ dùng `SELECT EXISTS` trước khi insert như bảo vệ duy nhất**: hai consumer có thể cùng nhìn thấy chưa có. Dùng unique constraint và transaction xử lý cạnh tranh.

### 10.4. Hệ thống ngoài DB thì sao?

Nếu consumer cần thu tiền qua cổng thanh toán:

- Dùng **idempotency key** phía provider khi được hỗ trợ.
- Khi HTTP timeout, **đối soát** kết quả trước khi quyết định thu lại.
- Ghi trạng thái workflow và dùng outbox cho lệnh cần gửi sau commit.
- Giới hạn retry, tránh tạo yêu cầu thanh toán mới với khóa khác cho cùng nghĩa vụ.

Không thể bao một HTTP call, RabbitMQ `basicAck` và PostgreSQL transaction thành một giao dịch toàn cục chỉ bằng chế độ ACK.

## 11. Những điểm dễ nhầm giữa at-most-once và at-least-once

| Nhận định | Đúng hay sai? | Giải thích |
|---|---|---|
| “`autoAck=true` giúp broker thử lại khi callback lỗi.” | **Sai** | Broker không đợi manual ACK để biết callback thành công |
| “Spring `acknowledge-mode: auto` tương đương AMQP `autoAck=true`.” | **Sai** | Spring AUTO thường ACK sau listener thành công |
| “Manual ACK sau commit thì không có duplicate.” | **Sai** | ACK có thể mất sau commit; redelivery cần dedupe |
| “Quorum queue bảo đảm producer gửi một lần duy nhất.” | **Sai** | Producer retry sau UNKNOWN có thể publish trùng |
| “Persistent message + durable queue + confirms là mọi thứ cần cho at-least-once end-to-end.” | **Sai** | Còn topology, outbox, ACK, consumer, retention, DLQ, idempotency |
| “Publisher confirm ACK chứng minh Billing đã xử lý.” | **Sai** | Confirm chỉ ở broker boundary |
| “Message bị return vẫn có thể nhận publisher confirm ACK.” | **Đúng** | Broker có thể ACK vì đã xử lý publish nhưng không route |
| “Có thể gửi đến nhiều queue bằng một topic exchange.” | **Đúng** | Khi nhiều binding khớp, mỗi queue phù hợp nhận bản sao |
| “Một queue có ba consumer làm cả ba nhận cùng message.” | **Sai** | Họ thường là competing consumers, chia delivery |
| “Không có DLX thì reject với requeue=false có thể làm mất message.” | **Đúng** | Message có thể bị loại |
| “At-least-once delivery và một hóa đơn được tạo đúng một lần có thể cùng tồn tại.” | **Đúng** | Nhờ idempotent business transaction |
| “Thêm queue mới có thể đọc lại mọi event tuần trước.” | **Sai** | Queue thông thường không tự replay lịch sử |

## 12. Vận hành và bảo mật khi dùng at-least-once

### 12.1. Theo dõi trạng thái queue/consumer

| Metric | Dấu hiệu | Câu hỏi cần điều tra |
|---|---|---|
| `messages_ready` tăng | Delivery còn chờ | Consumer có sống? Throughput xử lý có theo kịp? |
| `messages_unacknowledged` tăng | Đã giao nhưng chưa ACK | DB/API chậm, worker kẹt, prefetch lớn hay quên ACK? |
| Redelivery rate tăng | Message được phát lại nhiều | Lỗi mạng/consumer, nack/requeue loop, thời gian commit? |
| DLQ depth/rate tăng | Nhiều message bị từ chối/hết retry | Schema version, lỗi dữ liệu, quyền, phụ thuộc? |
| Publisher confirm timeout | Broker ACK chậm hoặc mất kết nối | Disk, quorum, network, outstanding, flow control? |
| `basic.return`/NO_ROUTE tăng | Không có queue đích phù hợp | Binding sai, queue mới chưa tạo, route đổi version? |
| Dedupe hit rate tăng | Sự kiện đã xử lý được gửi lại | Producer retry, loss of ACK, concurrency? |
| DB unique violation/rollback tăng | Nghiệp vụ bị cạnh tranh hoặc dữ liệu mâu thuẫn | Sự kiện trùng, lỗi producer, đồng bộ liên dịch vụ? |

Đừng chỉ nhìn `messages_ready=0` và kết luận “chưa bao giờ có message”: consumer có thể nhận/ACK rất nhanh. Ngược lại `messages_unacknowledged` cao không tự có nghĩa mất dữ liệu nhưng có thể báo quá tải hoặc bị kẹt.

### 12.2. Prefetch và số consumer

`basicQos(10)` với manual ACK thường giới hạn số delivery chưa xác nhận **theo consumer** trong RabbitMQ. Khi consumer đầy credit, broker tạm không push thêm cho consumer đó cho đến khi có ACK/NACK giải phóng chỗ.

Thiết kế nên xét cùng:

- Số consumer và thread xử lý.
- Số connection đến DB, latency transaction, rate limit của API ngoài.
- Dung lượng queue, throughput publisher và confirm latency.
- Memory/disk alarms, network, sức khỏe quorum cluster.
- Thời gian phục hồi khi một consumer bị kill hoặc một node broker mất.

**At-least-once không đồng nghĩa phải tăng prefetch thật lớn.** Prefetch quá cao có thể khiến một instance giữ nhiều message chưa xử lý, tăng tài nguyên in-flight và tạo đợt redelivery lớn khi nó chết.

### 12.3. Bảo mật và quyền truy cập

- Dùng **virtual host** để tách môi trường/nhóm ứng dụng.
- Cấp `write` trên exchange cho publisher, `read` trên queue cho consumer; chỉ cấp `configure` cho thành phần thực sự sở hữu topology.
- Không dùng `guest` để truy cập từ xa nếu broker đang áp dụng chính sách mặc định giới hạn localhost.
- Dùng TLS/credential quản lý qua secrets, không hardcode mật khẩu trong code/repo.
- Bảo vệ DLQ, logs và outbox vì chúng có thể chứa payload nhạy cảm.
- Giới hạn dữ liệu log: ưu tiên `eventId`, queue, routing key, schemaVersion, trạng thái confirm/ACK, loại lỗi; không in toàn bộ thông tin khách hàng.

### 12.4. Các lệnh quan sát trong vhost lab

Nếu RabbitMQ chạy trong container `rabbitmq-lab`:

```powershell
docker exec rabbitmq-lab rabbitmqctl list_exchanges -p rabbitmq_lab name type durable
docker exec rabbitmq-lab rabbitmqctl list_bindings -p rabbitmq_lab source_name destination_name routing_key
docker exec rabbitmq-lab rabbitmqctl list_queues -p rabbitmq_lab name type consumers messages_ready messages_unacknowledged
docker exec rabbitmq-lab rabbitmqctl list_consumers -p rabbitmq_lab
```

Chỉ chạy trên broker bạn có quyền quản trị và vhost lab được phép. Trong production, dùng Management API/monitoring chuyên dụng theo quyền tối thiểu, tránh cấp quyền quản trị toàn hệ thống cho app consumer.

## 13. Ma trận kiểm thử mức bảo đảm

Hãy ghi nhận **eventId, queue, delivery tag, cờ redeliver, confirm/return, trạng thái DB, số ACK và DLQ** ở từng kịch bản. Thực hành các tình huống lỗi trong **vhost và dữ liệu giả lập riêng**, không dùng broker/queue production.

| ID | Kịch bản | Kết quả kỳ vọng và điều cần kiểm tra |
|---|---|---|
| T1 | Message hợp lệ, consumer `autoAck=true` | Nhận callback, không gửi manual ACK; khi crash giữa xử lý có thể mất công việc |
| T2 | Message hợp lệ, consumer `autoAck=false`, commit thành công | ACK sau commit; message hoàn tất ở queue |
| T3 | Consumer manual crash **trước commit** và ACK | Transaction rollback; broker có thể redeliver delivery chưa ACK |
| T4 | Consumer manual crash **sau commit, trước ACK** | Có thể redeliver; processed-event/unique key ngăn hóa đơn trùng |
| T5 | Producer timeout nhưng broker thực tế đã nhận | Retry cùng `eventId` có thể tạo hai message; consumer dedupe |
| T6 | Producer nhận confirm ACK nhưng không binding | Có thể không queue nào nhận; `mandatory=true` giúp báo return |
| T7 | Chỉ Notification có binding, Billing thiếu | Không return chỉ vì thiếu Billing; test topology phải phát hiện |
| T8 | Persistent message trên durable queue | Confirm và broker durability được kiểm tra riêng; không đồng nghĩa consumer success |
| T9 | Quorum queue mất node trong cluster có đủ replica | Đo confirms, queue availability và redelivery theo tình trạng quorum |
| T10 | Queue TTL/max-length làm message bị loại | Mức bảo đảm bị ảnh hưởng; xem policy/DLX và hợp đồng mất dữ liệu |
| T11 | Consumer có prefetch=2, hai delivery chưa ACK | Broker hạn chế push thêm tới consumer đó theo QoS phù hợp |
| T12 | Payload JSON cố định lỗi, requeue ngay | Có nguy cơ retry nóng; kiểm tra khả năng chuyển parking/DLQ |
| T13 | Message reject không requeue, **không có DLX** | Message có thể bị loại, không thể tuyên bố khôi phục đầy đủ |
| T14 | Message reject với DLX/binding đúng | Message có thể sang parking; xác minh trạng thái/độ bền và quy trình replay |
| T15 | Outbox worker crash sau broker ACK, trước update `SENT` | Worker khác có thể publish lại; không làm hai hóa đơn |
| T16 | Spring listener `NONE` | Không có manual ACK; phù hợp lab best-effort |
| T17 | Spring listener `AUTO` | Container ACK khi method thành công theo cấu hình, không phải AMQP no-ack |
| T18 | Spring listener `MANUAL` | Method ACK đúng channel/tag, sau transaction |
| T19 | Hai instance Billing cùng xử lý event trùng | DB unique constraint giúp giữ một tác dụng phụ |
| T20 | Thêm queue Consumer Group mới sau publish | Queue mới không tự nhận lịch sử; cần backfill/event log nếu cần |

### 13.1. Phân tích một failure injection có kiểm soát

Ví dụ chỉ trên queue lab `lab.guarantee.atleast`:

1. Publish một event có `eventId=evt-test-1`.
2. Consumer manual nhận delivery và **mô phỏng dừng ngay trước ACK** (sau khi đánh dấu trạng thái xử lý thử nghiệm) trong môi trường cô lập.
3. Đóng connection/channel của consumer thay vì ACK; không xóa queue.
4. Khởi chạy lại consumer, quan sát event ID và delivery tag **có thể khác**.
5. Xác minh việc xử lý lặp **không tạo tác dụng phụ thứ hai**, nhờ processed-event hoặc unique key.

Nếu chưa có database/idempotency, chỉ thực hiện bước minh họa trên bản tin không gây side effect. Đừng cố ý làm mất confirm/kill node broker đang chứa dữ liệu có giá trị.

### 13.2. Một test kiểm tra end-to-end

Giả sử Order Service và Billing Service có database riêng, testcase cần khẳng định:

```text
Given:  Order DB chưa có ord-9001
When:   Tạo ord-9001 và outbox evt-1001 trong cùng transaction
And:    Outbox publisher gửi evt-1001 ít nhất một lần
And:    Billing có thể nhận evt-1001 nhiều lần vì retry/redelivery
Then:   Order DB có đúng một order ord-9001
And:    Billing DB có đúng một invoice cho ord-9001
And:    processed_messages có (billing, evt-1001)
And:    Mọi delivery đã xử lý thành công cuối cùng được ACK
And:    Không còn retry/DLQ chưa giải quyết cho event này
```

Điểm cuối **“cuối cùng”** cần đặt trong **thời hạn/SLO và giả định** đã thống nhất, ví dụ broker còn khả dụng, outbox worker tiếp tục chạy và lỗi thuộc nhóm có thể phục hồi. Đừng biến testcase có điều kiện thành tuyên bố không thể thất bại trong mọi hoàn cảnh.

## 14. Bài tập thực hành

### Bài 1 — Chọn mức bảo đảm

Hệ thống có ba luồng:

1. Cập nhật vị trí con trỏ trên dashboard mỗi 100 ms.
2. Gửi email xác nhận mua hàng.
3. Gửi lệnh thu tiền qua cổng thanh toán.

**Yêu cầu:** đề xuất at-most-once hay at-least-once cho từng luồng, nêu xử lý mất message và duplicate.

**Gợi ý:** (1) có thể dùng best-effort nếu chấp nhận mất mẫu, (2) nên có retry và dedupe theo notification ID, (3) cần at-least-once delivery có kiểm soát cộng idempotency key và đối soát của provider. Không áp dụng một chế độ cho cả ba chỉ vì dùng chung RabbitMQ.

### Bài 2 — Dự đoán hậu quả ACK sớm

Consumer nhận `evt-1001` với `autoAck=false` nhưng gọi `basicAck(tag,false)` **trước khi** insert hóa đơn. Sau đó DB báo lỗi.

**Đáp án:** Broker có thể đã hoàn tất delivery; không còn cơ chế tự redeliver delivery đó để lập hóa đơn. Đây là thiết kế không đáp ứng mục tiêu at-least-once xử lý nghiệp vụ.

### Bài 3 — Dự đoán hậu quả ACK muộn

Consumer commit hóa đơn rồi mất kết nối trước ACK. Broker phát lại `evt-1001`.

**Đáp án:** Đây là hành vi phù hợp với manual ACK. Consumer phải nhận ra `(billing,evt-1001)` đã xử lý, **không ghi hóa đơn thứ hai**, rồi ACK delivery mới trên đúng channel.

### Bài 4 — Publisher confirm nhưng không có queue đích

Publisher publish tới topic exchange đúng tên nhưng binding chỉ khớp `commerce.order.cancelled.v1`. Publisher gửi `commerce.order.created.v1`, bật confirm mode và `mandatory=true`.

**Đáp án:** Có thể nhận `basic.return(NO_ROUTE)` rồi **confirm ACK**. Trạng thái publish không được đánh dấu “đến Billing”. Kiểm tra routing/binding và lưu event cho retry có kiểm soát.

### Bài 5 — Hai nhóm xử lý cùng một sự kiện

Billing và Notification đều cần `order.created.v1`. Có nên để cả hai consumer đọc queue `orders.shared`?

**Đáp án:** Không. Consumer cùng một queue thường **chia delivery**; mỗi consumer group cần queue và binding riêng để có bản sao/ACK độc lập. Trong mỗi nhóm có thể có nhiều instance để chia tải.

### Bài 6 — Tìm đường mất message

Một ứng dụng có queue durable, message persistent, publisher confirms và manual ACK. Nhưng consumer lỗi schema và gọi `basicReject(tag,false)` khi chưa có DLX.

**Đáp án:** Message có thể bị loại; hệ thống vẫn không đạt cam kết khôi phục mọi sự kiện. Phải thiết kế parking/DLQ và quy trình xử lý lỗi schema.

### Bài 7 — Thiết kế retry không tạo bão

DB Billing mất kết nối 20 phút. Hiện consumer nhận message, gọi `basicNack(tag,false,true)` liên tục; CPU, logs và redelivery rate tăng.

**Gợi ý:** Retry có backoff/jitter và giới hạn, cảnh báo, DLQ khi hết thời gian, điều tiết prefetch/concurrency. Nếu tự gửi message sang retry queue, phối hợp publisher confirms và ack của message gốc, chấp nhận duplicate bằng idempotency.

### Bài 8 — Kiểm thử outbox/inbox

Thiết kế test trong đó outbox publisher đã nhận broker ACK nhưng process chết trước khi cập nhật `SENT`. Worker mới publish lại cùng event ID, Billing nhận hai lần.

**Đáp án:** Outbox có thể phát hai message nhưng Billing có **một hóa đơn** nhờ unique constraint/transaction. Đó là at-least-once publication và effectively-once business effect trong phạm vi DB.

## 15. Câu hỏi ôn tập nhanh

**Câu 1.** At-most-once có nghĩa một message chắc chắn được xử lý đúng một lần?

**Đáp án:** Không. Message có thể **không được xử lý lần nào** khi gặp lỗi; mục tiêu là không chủ động giao lại trong phạm vi đã định.

**Câu 2.** At-least-once có cho phép consumer nhìn thấy duplicate?

**Đáp án:** Có. Duplicate/redelivery là hệ quả cần dự kiến khi chưa rõ kết quả ACK/publish.

**Câu 3.** `basicConsume(queue,true,...)` có chờ callback xong mới ACK?

**Đáp án:** Không. Đây là AMQP automatic acknowledgement/no-ack.

**Câu 4.** Spring `AcknowledgeMode.AUTO` có giống AMQP no-ack?

**Đáp án:** Không. Container thường ACK sau listener thành công theo cấu hình.

**Câu 5.** Tại sao manual ACK trước DB commit là sai cho job quan trọng?

**Đáp án:** Nếu DB lỗi sau ACK, broker có thể đã hoàn tất delivery và không biết cần thử lại.

**Câu 6.** Vì sao manual ACK sau DB commit vẫn cần chống trùng?

**Đáp án:** ACK có thể mất sau commit; broker có thể redeliver.

**Câu 7.** Publisher confirm ACK có chứng minh message được route tới Billing?

**Đáp án:** Không. Broker có thể ACK message không route được hoặc đã route tới một queue khác; cần returns/topology validation.

**Câu 8.** Durable queue và persistent message có làm producer khỏi cần retry/outbox?

**Đáp án:** Không. Nếu producer chưa publish hoặc chưa rõ confirm, broker chưa thể giúp dữ liệu không hề đến nó.

**Câu 9.** `basicReject(tag,false)` có tự tạo DLQ?

**Đáp án:** Không. Phải có DLX, binding và queue nhận được cấu hình phù hợp.

**Câu 10.** Message redelivery có luôn mang cùng delivery tag?

**Đáp án:** Không. Delivery tag có phạm vi channel và có thể thay đổi khi giao lại.

**Câu 11.** Có thể dùng một cờ `processed(eventId)` chung cho mọi consumer group?

**Đáp án:** Không nếu nó khiến Billing xử lý xong rồi Notification bị coi là hoàn tất. Cần tách theo consumer group.

**Câu 12.** Hệ thống có một hóa đơn cho mỗi order dù nhận event hai lần có phải RabbitMQ exactly-once delivery?

**Đáp án:** Không. Đây là kết quả của **idempotent business processing** trên các delivery có thể trùng.

**Câu 13.** Tại sao không đổi event ID mỗi lần producer retry?

**Đáp án:** Điều đó làm consumer khó nhận ra các bản sao của **cùng một sự kiện nghiệp vụ**.

**Câu 14.** Có at-least-once delivery thì chắc chắn consumer sẽ xử lý thành công trước deadline?

**Đáp án:** Không. Còn phụ thuộc thời hạn retry, khả năng broker/consumer, DLQ, dữ liệu hợp lệ và quy trình phục hồi.

## 16. Tài liệu tham khảo

Tham khảo tài liệu chính thức để xác minh hành vi theo phiên bản RabbitMQ, Java Client và Spring AMQP:

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): `basic.ack`, auto/manual ACK, publisher confirms và ranh giới bảo đảm.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): network failures, retransmission, acknowledgements và duplicate.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): giới hạn delivery chưa ACK theo consumer.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): durability, optional arguments, queue lifecycle.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): replication, dead-lettering và giới hạn delivery.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): `basic.reject/nack`, TTL và dead-letter routing.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): `basicConsume`, recovery, publisher confirm và channel safety.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/): `@RabbitListener`, acknowledgement modes và publisher confirms/returns.

## 17. Tổng kết

**At-most-once** ưu tiên đơn giản và chấp nhận nguy cơ message không được xử lý khi gặp sự cố; **at-least-once** ưu tiên khả năng thử lại những delivery chưa xác nhận, nhưng phải chấp nhận **duplicate**. Với RabbitMQ, `autoAck=true`/Spring `NONE` minh họa at-most-once consumer; `autoAck=false` và ACK **sau khi nghiệp vụ commit** là nền tảng cho at-least-once consumer. **Spring AUTO không phải AMQP no-ack**.

Muốn tin cậy xuyên **publisher → broker → queue → consumer → database**, cần thiết kế thêm **publisher confirms, xử lý mandatory returns, queue durable/message persistent, quorum queue khi cần, transactional outbox, idempotent consumer transaction, retry có giới hạn, dead-letter/parking queue và giám sát**. Không một cơ chế riêng nào tự tạo exactly-once end-to-end. Mục tiêu có thể kiểm chứng là **không bỏ sót âm thầm những sự kiện nghiệp vụ quan trọng và không tạo tác dụng phụ trùng khi thông điệp được gửi hoặc giao lại**.
