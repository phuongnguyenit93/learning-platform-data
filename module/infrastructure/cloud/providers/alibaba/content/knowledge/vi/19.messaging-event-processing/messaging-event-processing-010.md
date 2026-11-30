# Idempotent consumer và xử lý thông điệp trùng trên Alibaba Cloud

## 1. Bối cảnh, mục tiêu và phạm vi

Trong chương **Nhắn tin và xử lý sự kiện** của module **CLOUD_PROVIDERS_ALIBABA**, một ứng dụng Spring Boot có thể phát sự kiện từ RDS/PolarDB/OceanBase, chuyển qua **ApsaraMQ for RocketMQ, ApsaraMQ for Kafka, Simple Message Queue (trước đây là MNS), EventBridge** và kích hoạt consumer chạy trên **ACK/ECS/Function Compute**. Các hàng đợi này giúp tách dịch vụ, giảm độ trễ đồng bộ và chịu lỗi tạm thời. Đổi lại, **cùng một sự kiện có thể đến nhiều lần**.

Giả sử thanh toán cho đơn ORD-1001 được xác nhận một lần, nhưng thông điệp PaymentCaptured được chuyển hai lần. Nếu consumer cứ nhận sự kiện rồi cộng điểm thưởng 100, người mua có thể nhận **200 điểm**. Nếu consumer gửi email liên tục, khách sẽ nhận thông báo trùng. Nếu consumer tạo ledger entry hoặc gọi PSP hoàn tiền lần nữa, sai sót còn nghiêm trọng hơn.

**Idempotent consumer** là consumer được thiết kế để việc xử lý lại một sự kiện **không tạo thêm tác động nghiệp vụ ngoài mong muốn**. Điều này phải được kiểm chứng ngay cả khi:
- ACK bị mất sau khi database đã commit.
- Consumer bị kill/restart/rebalance giữa chừng.
- Broker gửi lại theo retry policy.
- Producer gửi lại do timeout hoặc phát cùng business event hai lần.
- Người vận hành replay từ DLQ/offset cũ.
- Hai consumer instances xử lý cùng khóa đồng thời.

Sau bài học, bạn có thể:
1. Phân biệt **at-most-once, at-least-once, exactly-once** và ranh giới bảo đảm của từng dịch vụ.
2. Chọn **event identity/idempotency key** theo business semantics; phân biệt với broker Message ID, Kafka offset và MNS ReceiptHandle.
3. Thiết kế **dedup ledger / inbox table** có unique constraint, và đặt nó **cùng DB transaction** với cập nhật nghiệp vụ.
4. Thực hiện đúng thứ tự **receive → validate → commit business+dedup → ACK**.
5. Tránh race condition **SELECT trước rồi INSERT**, xử lý concurrent consumers và unknown commit outcome.
6. Kết hợp **transactional outbox, inbox, optimistic concurrency/version** khi consumer phát sự kiện tiếp.
7. Xử lý external side effects như email, SMS, thanh toán, webhook bằng idempotency và state machine.
8. Cấu hình retry/visibility/offset/DLQ theo RocketMQ, Kafka, SMQ/MNS, EventBridge và Function Compute.
9. Thiết kế các test fault injection, replay, metrics và runbook.
10. Đánh giá trade-off về lưu idempotency keys, TTL, chi phí và quyền truy cập.

**Phạm vi phiên bản:** Nội dung đối chiếu tài liệu Alibaba Cloud đến **29/11/2026**. RocketMQ **4.x và 5.x** có SDK, message types và retry semantics khác nhau; Kafka client configs, MNS queue options, EventBridge stream/rule và Function Compute invocation mode cũng không đồng nhất. Các thông số ví dụ là **giả định cho sandbox**, không phải SLA/hạn mức áp dụng cho mọi region/edition.

## 2. Idempotency là tính chất của tác động, không phải số lần chạy hàm

Một mô hình toán học cho một phép xử lý T trên trạng thái S:

\[
T(T(S, m), m)=T(S, m)
\]

Nghĩa là xử lý lại **cùng thông điệp m** không làm trạng thái cuối khác với xử lý một lần, trong phạm vi business invariant đã định nghĩa.

Ví dụ:
- **Tương đối dễ idempotent:** SET order.status = 'PAID' nếu đã PAID đúng payment_id; UPSERT resource bằng ID duy nhất và version được kiểm soát.
- **Không idempotent mặc định:** balance = balance + 100; INSERT một ledger entry với ID mới ngẫu nhiên; gửi email/SMS mỗi lần callback.
- **Nguy hiểm hơn tưởng tượng:** “Nếu chưa PAID thì cập nhật và gửi email” không atomic giữa DB và email provider.

### 2.1. Ba tầng idempotency

| Tầng | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Transport** | Có thể phát/giao lại cùng record | Broker retries, Kafka replay, MNS visibility |
| **Application processing** | Consumer phân biệt đã xử lý và chưa xử lý | Unique key trong processed_events |
| **Business side effect** | Một hành động nghiệp vụ chỉ xảy ra khi hợp lệ | Một lần cộng điểm theo payment_id, một lần hoàn tiền theo refund_id |

Một key trong Redis có thể giảm duplicate work, nhưng nếu mất key hoặc DB/Redis cập nhật không atomic thì không đủ chứng minh **business exactly-once effect**.

### 2.2. Idempotent không đồng nghĩa bỏ qua mọi event có cùng orderId

Một order có thể phát:
- OrderCreated
- PaymentCaptured
- ItemPacked
- Shipped
- Delivered
- Refunded

Nếu dùng **orderId duy nhất** làm dedup key cho *mọi* sự kiện, bạn sẽ vô tình bỏ qua những chuyển trạng thái hợp lệ. Cần phân biệt **event ID** (mỗi sự kiện duy nhất), **entity ID** (orderId) và **operation ID** (paymentId/refundId).

## 3. Nguồn gốc thông điệp trùng trong hệ thống phân tán

~~~mermaid
sequenceDiagram
    participant P as Producer
    participant B as Broker
    participant C as Consumer
    participant DB as Business database
    P->>B: Publish PaymentCaptured(eventId=e-01)
    B-->>P: ACK publish
    B->>C: Deliver e-01
    C->>DB: Commit điểm thưởng + processed(e-01)
    DB-->>C: COMMIT OK
    C--xB: ACK consumption bị mất
    B->>C: Redeliver e-01
    C->>DB: Đọc/ghi dedup ledger, phát hiện đã xử lý
    C-->>B: ACK duplicate an toàn
~~~

**Một event được broker giao hai lần không chứng minh producer có bug.** Một lần xử lý có thể thành công ở DB nhưng ACK chưa đến broker.

### 3.1. Những cửa sổ lỗi phổ biến

| Điểm lỗi | Kết quả | Khả năng giao lại |
| --- | --- | --- |
| Publish timeout nhưng broker đã lưu | Producer retry, tạo hai messages | Có |
| Consumer nhận rồi crash trước xử lý | Không có effect, broker có thể retry | Có |
| Consumer cập nhật DB rồi crash trước ACK | Effect đã commit, broker retry | Có |
| ACK được gửi nhưng network mất | Broker không nhận ACK | Có |
| Kafka rebalance trước offset commit | Partition được consumer khác đọc từ offset cũ | Có |
| SMQ visibility timeout hết khi worker còn chạy | Worker khác nhận cùng message | Có, thậm chí đồng thời |
| EventBridge target trả lỗi/timeout | Event retry theo policy | Có |
| Function Compute async invocation lỗi | Function được gọi lại theo mode/policy | Có |
| Operator reset offsets/replay DLQ | Messages cũ được đọc lại | Có |
| Producer lặp business operation nhưng đổi eventId | Hai events khác ID cho một nghiệp vụ | Dedup theo eventId không đủ |

### 3.2. Có hai kiểu “trùng” cần phân biệt

**Transport duplicate:** Cùng event ID/broker message được giao lại; dedup ledger theo event identity thường xử lý được.

**Business duplicate:** Hai thông điệp mang **eventId khác nhau** nhưng cùng **payment capture/refund/business intent** do upstream retry sai. Muốn ngăn cần **business uniqueness** như payment_id, refund_id, order_transition_id, idempotency key tại API; không chỉ đọc eventId.

### 3.3. Không thể chọn “chỉ ACK trước” để loại bỏ duplicate

Nếu ACK trước khi business transaction commit, tiến trình có thể crash sau ACK và **mất tác động nghiệp vụ**. Hệ thống không tự biết phải làm lại. Cần ưu tiên **at-least-once + idempotent effect**, thay vì đổi lấy “không trùng” bằng mất thông điệp.

## 4. Delivery semantics và ranh giới exactly-once

| Semantics | Mô tả khái quát | Rủi ro | Cách dùng |
| --- | --- | --- | --- |
| **At-most-once** | Có thể giao một lần hoặc không giao | Có thể mất khi crash | Telemetry không trọng yếu |
| **At-least-once** | Retry cho đến khi thành công trong điều kiện và giới hạn hệ thống | Có thể giao nhiều lần | Phổ biến với business queues; cần idempotent consumer |
| **Exactly-once trong một phạm vi cụ thể** | Một transaction/logical effect chỉ xảy ra một lần trong ranh giới broker/processor hỗ trợ | Không bao phủ tự động DB/API bên ngoài | Dùng với cấu hình và invariant rõ |
| **Exactly-once business effect** | Không tạo hai entries/charges/points cho cùng business operation | Phải thiết kế ở app/database/side-effect provider | Mục tiêu của bài |

ApsaraMQ for RocketMQ công khai nói **không bảo đảm không có thông điệp trùng** và sử dụng at-least-once; Kafka consumer cũng có thể nhận lại khi offset chưa được commit. Một số cơ chế Kafka transactions hoặc Flink exactly-once kiểm soát **Kafka→Kafka/stream state** trong phạm vi của chúng, **không tự làm email, PostgreSQL, RDS hoặc HTTP payment API idempotent**.

### 4.1. “Exactly-once delivery” khác “exactly-once side effect”

Mong muốn thực tế:

\[
\#(\text{business effect for operation }k)\leq1
\]

Với operations bắt buộc hoàn thành, ta còn cần **liveness** (nếu không có lỗi vĩnh viễn thì cuối cùng effect xảy ra) và recovery/runbook. Dấu **≤1** bảo vệ khỏi duplicate, không tự bảo đảm message không bị mất hoặc bị đưa vào DLQ.

### 4.2. Các cam kết phụ thuộc phạm vi

- Kafka idempotent producer giảm trùng khi producer retry theo broker protocol, nhưng **không** xử lý consumer ghi RDS hai lần.
- RocketMQ transactional messages phối hợp publish và local transaction ở phía **producer**, nhưng consumer vẫn phải xử lý retries.
- Function Compute asynchronous TaskID giúp ngăn **duplicate task submission** cho cùng task identity trong mode hỗ trợ, không thay DB unique/business idempotency ở mọi downstream side effect.
- Ordered/FIFO messages giải quyết thứ tự **trong group/partition** được hỗ trợ, không loại bỏ redelivery.

## 5. Alibaba Cloud: dịch vụ nào có thể phát lại?

| Dịch vụ | Cơ chế giao/ACK | Tình huống trùng | Điểm cấu hình cần quan tâm |
| --- | --- | --- | --- |
| **ApsaraMQ for RocketMQ 5.x** | Consumer success/failure hoặc ACK theo Push/Simple Consumer | Retry lỗi, timeout, ACK mất, send retry | Message key, consumer group, retry policy, DLQ, message group |
| **ApsaraMQ for Kafka** | Partition offset commit theo consumer group | Crash/rebalance trước commit, producer retry, offset reset | enable.auto.commit, commitSync, max.poll.interval.ms, group |
| **Simple Message Queue (SMQ/MNS)** | Receive → invisible → DeleteMessage(ReceiptHandle) | Visibility hết, crash trước delete, delete fail | VisibilityTimeout, ChangeMessageVisibility, receive count, DLQ |
| **EventBridge** | Event delivery tới target qua retry/DLQ | Target timeout/failure, event re-drive | Event source+id, rule/stream retry, DLQ |
| **Function Compute** | Sync/async/task invocation | Retry async errors, repeated trigger, submission retry | Invocation type, retries, TaskID, destinations |
| **DTS/CDC trigger** | Chuyển thay đổi theo connector semantics | Replay sau checkpoint/reconnect | Source log position, PK, event sequence |
| **MNS→FC / MQ→FC** | Hai lớp trigger và invocation | Cả nguồn và Function Compute có retry | End-to-end idempotency ở function + sink |

Không áp một retry limit chung cho tất cả các dịch vụ. Ví dụ RocketMQ 4.x và 5.x có khác biệt ở behavior ordered/concurrent consumers; EventBridge **event stream** có policy riêng so với từng loại **event rule target**.

## 6. Thiết kế message envelope ngay từ producer

Idempotency phải bắt đầu từ **định danh nghiệp vụ ổn định**. Một event contract nên có:

~~~json
{
  "eventId": "evt-pay-90001-captured-v1",
  "eventType": "payment.captured",
  "eventVersion": 1,
  "source": "payments-service",
  "tenantId": "merchant-test-01",
  "aggregateType": "payment",
  "aggregateId": "payment-90001",
  "aggregateVersion": 7,
  "occurredAt": "2026-11-29T04:00:00Z",
  "correlationId": "checkout-demo-123",
  "data": {
    "paymentId": "payment-90001",
    "orderId": "order-1001",
    "amountMinor": 125000,
    "currency": "VND"
  }
}
~~~

Đây là **contract minh họa**, không phải schema bắt buộc của RocketMQ/MNS/Kafka. Không đặt thông tin thẻ, mật khẩu, token thanh toán hoặc PII nhạy cảm vào event nếu consumer không cần.

### 6.1. Ý nghĩa các trường

- **eventId:** định danh duy nhất, ổn định khi phát lại *cùng sự kiện*; không sinh UUID mới trên retry cùng intent.
- **eventType:** loại sự kiện; định nghĩa phạm vi business effect.
- **source:** nơi phát sự kiện; tránh xung đột event ID giữa nhiều producers.
- **tenantId:** ranh giới đa khách hàng, xác thực/ủy quyền riêng.
- **aggregateId:** tài nguyên nghiệp vụ chính, không đồng nghĩa eventId.
- **aggregateVersion:** xử lý replay sai thứ tự và update monotonic.
- **correlationId:** tracing xuyên service, **không phải dedup key** mặc định.
- **occurredAt:** event time; không dùng trực tiếp làm key vì timestamp có thể trùng.
- **data:** tối thiểu đủ để consumer thực hiện, với schema version và validation.

### 6.2. CloudEvents của EventBridge

EventBridge sử dụng CloudEvents; tài liệu quy định **tổ hợp source + id** phải duy nhất cho từng event khác nhau. Consumer có thể dùng hai trường này để phân biệt transport duplicates. Nếu hai business events hợp lệ từ cùng nguồn mà lỡ dùng chung id, consumer có thể loại nhầm dữ liệu.

~~~json
{
  "specversion": "1.0",
  "id": "evt-pay-90001-captured-v1",
  "source": "payments-service",
  "type": "payment.captured",
  "time": "2026-11-29T04:00:00Z",
  "data": {
    "paymentId": "payment-90001",
    "orderId": "order-1001"
  }
}
~~~

Nếu EventBridge nhận sự kiện từ Alibaba Cloud services có id được cấp sẵn, hãy xác minh **id ổn định qua cùng đường retry và transformation**; không tự ghép id từ thời gian nhận tại consumer.

## 7. Chọn idempotency key đúng theo consumer

Một cách thiết kế tổng quát:

\[
K=(\text{consumer namespace},\text{event source},\text{event ID})
\]

Ví dụ:
- Consumer namespace = **loyalty-points-v2**.
- Event source = **payments-service**.
- Event ID = **evt-pay-90001-captured-v1**.

**Vì sao cần consumer namespace?** Hai microservices khác nhau (email và loyalty) đều cần xử lý cùng PaymentCaptured event. Nếu cùng dùng một bảng dedup với khóa chỉ eventId, email consumer có thể bị “cướp quyền” bởi loyalty consumer và bỏ qua event hợp lệ.

### 7.1. Những khóa thường bị dùng sai

| Khóa | Có dùng làm dedup không? | Vì sao |
| --- | --- | --- |
| Broker-generated Message ID | Chỉ khi broker/documentation bảo đảm ổn định qua đường retry cụ thể | Producer resend có thể tạo message khác ID cho cùng nghiệp vụ |
| Kafka (topic, partition, offset) | Có thể chống xử lý lại cùng **record** trong một group/pipeline | Không chống hai records khác offset cho cùng payment |
| MNS ReceiptHandle | **Không** | ReceiptHandle mới được cấp cho mỗi lần nhận; có thể hết hạn |
| Correlation ID | Thường không | Một checkout có nhiều events |
| orderId | Không cho tất cả event types | Một order có nhiều trạng thái hợp lệ |
| paymentId + operationType | Rất hữu ích cho business invariant tương ứng | Đảm bảo một PaymentCaptured hoặc RefundIssued theo scope đúng |
| eventId + source + consumer | Hợp lý cho transport replay | Phải có business uniqueness bổ sung nếu producer phát lại với eventId mới |
| Payload hash | Không đủ khi đứng một mình | Hai sự kiện hợp lệ có payload giống nhau; có thể lộ thông tin qua hash |
| Timestamp | **Không** | Không duy nhất, phụ thuộc clock và granularity |

### 7.2. Tách khóa event và khóa nghiệp vụ

Ví dụ customer có thể thanh toán order hai lần nếu payment đầu hoàn/tái thanh toán, nhưng một **paymentId cụ thể** chỉ được cộng điểm một lần.

- **Event dedup key:** (loyalty-consumer, payment-service, event-0001).
- **Business uniqueness:** (tenant_id, payment_id, reward_type).

Ngay cả khi upstream phát **event-0002** cho cùng payment_id, unique business key vẫn ngăn cộng hai lần.

### 7.3. Scope của event ID phải được đặc tả

Một migration có thể tái dùng eventId ở topic cũ và mới; một service redeploy có thể vô tình reset counter. Hãy ghi rõ:
- ID được phát bởi hệ thống nào?
- Unique trong account/tenant/topic/source hay toàn tổ chức?
- Có được tái sử dụng sau retention không?
- Khi schema/eventType đổi, cùng business fact có giữ ID không?
- Khi replay qua DLQ, có giữ event ID gốc không?

Nếu không có hợp đồng định danh, dedup table đúng SQL vẫn có thể lọc sai.

## 8. ACK/commit phải xảy ra sau khi business database commit

Cơ chế khuyến nghị cho DB mutation có thể tham gia cùng transaction:

~~~mermaid
flowchart TD
    RECEIVE["Nhận message m"] --> VALID["Parse, authenticate, validate schema"]
    VALID --> TX["BEGIN DB transaction"]
    TX --> CLAIM["INSERT processed_events unique key"]
    CLAIM --> UNIQUE{"Đã có key?"}
    UNIQUE -->|Có| ROLLOP["Không áp dụng business effect lần nữa"]
    UNIQUE -->|Chưa| ACT["Business INSERT/UPDATE + outbox cùng transaction"]
    ACT --> COMMIT["COMMIT DB transaction"]
    ROLLOP --> COMMIT
    COMMIT --> ACK["ACK broker / DeleteMessage / commit offset"]
    COMMIT -. "Lỗi commit/DB" .-> FAIL["Không ACK; cho broker retry"]
    ACK --> END["Hoàn thành"]
~~~

**Thứ tự chuẩn:** **nhận → validate → transaction chứa dedup+business effects → commit → ACK**.

### 8.1. Failure windows

| Điểm crash | DB có effect? | Broker đã ACK? | Kết quả mong muốn |
| --- | --- | --- | --- |
| Trước BEGIN | Không | Không | Retry thực hiện lần đầu |
| Sau insert dedup nhưng trước business update, chưa COMMIT | Không (rollback cả transaction) | Không | Retry thực hiện đúng |
| Sau business update nhưng trước COMMIT | Không sau rollback transaction | Không | Retry thực hiện đúng |
| Ngay sau COMMIT, trước ACK | Có đúng một lần | Không | Retry bị unique key chặn; ACK |
| ACK bị broker mất | Có đúng một lần | Chưa ghi nhận | Retry bị dedup chặn; ACK |
| Duplicate tới hai workers cùng lúc | Một transaction thắng unique insert | Chưa chắc | Worker thua không nhân đôi effect |
| DB COMMIT outcome chưa biết vì network timeout | Có thể có, có thể không | Không | Retry và kiểm tra business key/ledger |
| Consumer ACK trước COMMIT rồi crash | Không | Có | **Mất effect**, lỗi thiết kế |

Điều kiện tiên quyết: **dedup record và business mutation ở cùng database/transaction manager** hoặc có cơ chế atomic khác đã được chứng minh. Nếu dedup ở Redis và business update ở RDS độc lập, bảng trên không còn đảm bảo.

### 8.2. Vì sao không ACK trước?

~~~text
receive event
ACK broker       <-- message bị loại khỏi luồng retry
update balance   <-- crash / timeout
~~~

Với cách này, một lần giao có thể biến thành **mất cập nhật**. Idempotent consumer không được xây bằng cách đánh đổi đúng một lần tác động sang at-most-once processing.

### 8.3. “Không ACK” cũng cần giới hạn

Khi DB lỗi, broker retry theo giới hạn; nếu lỗi vĩnh viễn (schema không hợp lệ, entity không tồn tại, permission sai), retry vô hạn gây **poison message**. Cần phân loại lỗi, backoff và DLQ/recovery, không trả success giả để làm topic “sạch”.

## 9. Race condition: SELECT rồi INSERT không đủ

Mã sai thường thấy:

~~~text
if NOT EXISTS (select event_id from processed_events):
    update balance += 100
    insert into processed_events(event_id)
ack()
~~~

Hai workers chạy đồng thời:

~~~mermaid
sequenceDiagram
    participant A as Worker A
    participant B as Worker B
    participant DB as RDS
    A->>DB: SELECT event_id -> not found
    B->>DB: SELECT event_id -> not found
    A->>DB: UPDATE points += 100
    B->>DB: UPDATE points += 100
    A->>DB: INSERT processed_events
    B->>DB: INSERT processed_events (duplicate?)
~~~

Dù bảng ledger có UNIQUE, nếu business UPDATE đã commit ở transaction khác hoặc lỗi bị nuốt, **điểm vẫn tăng hai lần**. “Đầu tiên kiểm tra rồi mới xử lý” không bảo vệ khỏi race nếu không có atomic claim/constraint.

### 9.1. Điều kiện cần

- Unique constraint trên **consumer namespace + event source + event ID**.
- Claim và business effect trong **một transaction**.
- Duplicate conflict được xử lý **mà không thực hiện business effect**.
- Sau commit, ACK bình thường cho duplicate.
- Cách xử lý event ID trùng nhưng payload khác: log cảnh báo, quarantine hoặc từ chối theo policy; không âm thầm coi như replay hợp lệ.

### 9.2. Không dùng read-before-write làm trọng tài

Có thể read trước để tối ưu thống kê nhưng **quyết định cuối cùng vẫn do unique constraint/DB transaction quyết định**. Một khóa Redis SETNX độc lập cũng chỉ phù hợp optimization nếu bạn chấp nhận mất/nhân đôi effect khi Redis/DB transaction phân kỳ.

## 10. Bảng processed_events / inbox ledger trong RDS PostgreSQL

Ví dụ sử dụng **RDS PostgreSQL sandbox** để minh họa atomic transaction. Nếu dùng MySQL, cú pháp upsert/constraint khác; không sao chép nguyên SQL sang MySQL hoặc Hologres.

~~~sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(128) NOT NULL,
    event_source  VARCHAR(128) NOT NULL,
    event_id      VARCHAR(256) NOT NULL,
    event_type    VARCHAR(128) NOT NULL,
    processed_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_source, event_id)
);

CREATE INDEX idx_processed_events_time
ON processed_events (processed_at);

CREATE TABLE orders (
    order_id VARCHAR(80) PRIMARY KEY,
    tenant_id VARCHAR(80) NOT NULL,
    payment_id VARCHAR(80),
    status VARCHAR(30) NOT NULL,
    amount_minor BIGINT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE loyalty_awards (
    tenant_id VARCHAR(80) NOT NULL,
    payment_id VARCHAR(80) NOT NULL,
    reward_type VARCHAR(40) NOT NULL,
    points INT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, payment_id, reward_type)
);
~~~

**Lưu ý:** Những bảng trên **không chứa PII/credential**. Hệ thống production có thể cần partitioning, data isolation, audit, retention, migration và quy tắc khóa chính khác. Tránh lưu raw event payload trong processed_events nếu không cần.

### 10.1. Atomic insert với ON CONFLICT DO NOTHING

~~~sql
-- Chạy trong transaction nghiệp vụ tại RDS PostgreSQL.
INSERT INTO processed_events (
    consumer_name, event_source, event_id, event_type
) VALUES (
    'loyalty-consumer', 'payments-service',
    'evt-pay-90001-captured-v1', 'payment.captured'
)
ON CONFLICT (consumer_name, event_source, event_id)
DO NOTHING
RETURNING event_id;
~~~

- Trả **1 row**: transaction này claim event thành công.
- Trả **0 rows**: đã có cùng key; consumer không làm thêm effect và ACK sau khi chắc chắn transaction đã hoàn tất.
- Concurrent insert cùng key sẽ được DB unique index/locking điều phối; không thể cả hai thắng.
- **Không commit riêng INSERT processed_events rồi xử lý business ở transaction khác.**

### 10.2. Atomic business uniqueness để chống business duplicate

~~~sql
INSERT INTO loyalty_awards (
    tenant_id, payment_id, reward_type, points
) VALUES (
    'merchant-test-01', 'payment-90001', 'capture_bonus', 100
)
ON CONFLICT (tenant_id, payment_id, reward_type)
DO NOTHING
RETURNING payment_id;
~~~

Dù **hai event IDs khác nhau** cho cùng payment, khóa business chỉ cho một award cùng scope. Consumer nên xác định liệu duplicate business operation là hợp lệ hay upstream bug; nếu ID giống nhưng amount khác, phải **raise conflict** chứ không lặng lẽ ghi “success”.

### 10.3. Tại sao processed_events phải cùng database?

Nếu RDS giữ orders nhưng processed_events nằm ở Redis:
1. Redis SETNX(key) thành công.
2. RDS update fail.
3. Broker retry, Redis key vẫn tồn tại.
4. Consumer bỏ qua và ACK → **mất effect**.

Đổi thứ tự:
1. RDS update thành công.
2. Redis write fail.
3. Broker retry.
4. RDS update lần nữa → **double effect**.

Do đó, khi nghiệp vụ thực hiện trong RDS, dedup ledger cần tham gia **cùng local DB transaction** hoặc một mô hình khác có bằng chứng atomicity tương đương.

## 11. Spring Boot consumer: transaction + dedup + business write

Ví dụ Java sau mô tả **service-level atomic processing**. Broker adapter (RocketMQ/Kafka/MNS) chỉ ACK **sau khi phương thức transaction trả về thành công và Spring đã commit**.

### 11.1. DTO và kết quả

~~~java
public record PaymentCapturedEvent(
    String source,
    String eventId,
    String eventType,
    String tenantId,
    String paymentId,
    String orderId,
    long amountMinor,
    String currency
) {}

public enum ProcessingResult {
    APPLIED, DUPLICATE, ALREADY_AWARDED
}
~~~

### 11.2. Service dùng JdbcTemplate và PostgreSQL

~~~java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.util.List;

@Service
public class PaymentLoyaltyConsumerService {
    private final JdbcTemplate jdbc;

    public PaymentLoyaltyConsumerService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public ProcessingResult process(PaymentCapturedEvent event) {
        // Validate schema/authorization/amount trước khi bắt đầu transaction.
        if (!"payment.captured".equals(event.eventType())
                || event.amountMinor() <= 0) {
            throw new IllegalArgumentException("Invalid payment event");
        }

        List<String> claims = jdbc.query(
            """
            INSERT INTO processed_events
              (consumer_name, event_source, event_id, event_type)
            VALUES (?, ?, ?, ?)
            ON CONFLICT (consumer_name, event_source, event_id)
            DO NOTHING RETURNING event_id
            """,
            (rs, rowNum) -> rs.getString(1),
            "loyalty-consumer", event.source(), event.eventId(), event.eventType()
        );
        if (claims.isEmpty()) {
            return ProcessingResult.DUPLICATE;
        }

        // Cùng RDS PostgreSQL transaction. DB uniqueness chống
        // cả hai event IDs khác nhau cho một business payment.
        List<String> awards = jdbc.query(
            """
            INSERT INTO loyalty_awards
              (tenant_id, payment_id, reward_type, points)
            VALUES (?, ?, 'capture_bonus', 100)
            ON CONFLICT (tenant_id, payment_id, reward_type)
            DO NOTHING RETURNING payment_id
            """,
            (rs, rowNum) -> rs.getString(1),
            event.tenantId(), event.paymentId()
        );

        // Có thể thêm INSERT outbox ở đây trong cùng transaction.
        // Không gửi email/SMS hoặc gọi PSP đồng bộ ở đây.
        return awards.isEmpty()
            ? ProcessingResult.ALREADY_AWARDED
            : ProcessingResult.APPLIED;
    }
}
~~~

**Điều kiện triển khai:** Service cần transaction manager thực sự cho **cùng DataSource**, gọi qua Spring proxy (không self-invocation bypass), đúng PostgreSQL dialect và unique keys. Đoạn code tập trung vào idempotency, chưa kiểm tra amount/currency với canonical payment record hoặc tenant authorization. Trong production phải kiểm tra business state và payload contract **trước khi tạo award**.

### 11.3. Broker adapter gọi service rồi ACK

~~~java
// PSEUDOCODE ADAPTER: ký hiệu ACK/RETRY tượng trưng.
// Phải map sang SDK/version thực tế (RocketMQ, Kafka, MNS hoặc EventBridge).
void onMessage(BrokerMessage raw) {
    try {
        PaymentCapturedEvent event = validateAndParse(raw);
        ProcessingResult result = service.process(event);
        // Hàm @Transactional trả về sau khi COMMIT thành công.
        // APPLIED và DUPLICATE đều là kết quả ACK an toàn.
        raw.ack();
    } catch (TransientInfrastructureException ex) {
        raw.retryLater(); // Không ACK; policy broker sẽ thử lại.
    } catch (Exception ex) {
        raw.failForRetryOrDlq(); // Đừng ACK lỗi vĩnh viễn không giám sát.
    }
}
~~~

Trong ứng dụng thật, với **Kafka**, ACK nghĩa commit offsets theo partition; với **SMQ/MNS**, ACK là DeleteMessage dùng ReceiptHandle còn hiệu lực; với **RocketMQ 5.x PushConsumer**, đó là **trả ConsumeResult.SUCCESS** sau commit. Không dùng một interface giả này như API thật.

### 11.4. Chuyện gì xảy ra nếu COMMIT thành công nhưng JDBC trả timeout?

Có thể DB đã commit nhưng network đứt ngay trước khi ứng dụng nhận kết quả. Exception khiến broker retry; transaction mới gặp unique processed_events và bỏ effect. **Đây chính là tình huống idempotency ledger giải quyết.**

Tuy nhiên nếu event ID bị tái sử dụng sai cho payload khác, unique ledger sẽ che lỗi nguồn; nên có cơ chế phát hiện **same key/different semantic content** bằng business cross-check hoặc fingerprint được kiểm soát.

## 12. Transaction boundaries và những giả định sai

### 12.1. Tách transaction là lỗi nghiêm trọng

Sai:

~~~text
BEGIN;
INSERT processed_events(eventId);
COMMIT;

BEGIN;
UPDATE points = points + 100;
COMMIT; -- crash trước update
~~~

Sau khi ledger đã commit, message retry sẽ bị coi là duplicate và **không bao giờ cộng điểm**. Phải gộp cả hai trong cùng transaction hoặc dùng state machine/inbox với recovery rõ.

### 12.2. Dùng @Transactional nhưng gửi email bên trong không tạo atomicity

~~~text
BEGIN RDS transaction
INSERT loyalty_award
sendEmail() -> email provider sends successfully
ROLLBACK RDS because DB error
~~~

Email đã gửi không thể rollback cùng RDS. Có thể mất/nhân đôi email nếu callback lỗi. Dùng **outbox và một notification consumer idempotent** thay vì HTTP call không thể hoàn tác trong transaction.

### 12.3. Khi có nhiều databases?

Nếu consumer ghi đồng thời RDS và OceanBase/Hologres/OSS, **không thể chứng minh all-or-nothing** chỉ bằng @Transactional trên một DataSource. Chọn một primary transactional state, ghi outbox trong cùng DB, để downstream cập nhật theo at-least-once + inbox và reconciliation/saga. Đặc biệt Hologres analytical DML không có rollback giống PostgreSQL OLTP; không dùng làm primary dedup transaction giả.

### 12.4. Lời hứa “đã xử lý” phải có nghĩa cụ thể

Nếu consumer chỉ đưa một job vào queue nội bộ, rồi ACK message gốc, “đã xử lý” có thể nghĩa là **đã lưu việc cần làm một cách bền vững** chứ chưa có final business effect. Cần đảm bảo job nội bộ/outbox **được ghi bền vững trước ACK**, có retry và observability tới kết quả cuối.

## 13. Transactional outbox và consumer inbox

Consumer cần chống **nhận lặp**, nhưng producer cũng cần bảo đảm **DB commit và event phát ra không bị tách rời**. Mô hình **transactional outbox** tạo bản ghi nghiệp vụ cùng bản ghi sẽ publish trong một local database transaction.

~~~mermaid
flowchart LR
    API["API tạo đơn"] --> DB["RDS: orders + outbox, 1 TX"]
    DB --> RELAY["Relay / CDC"]
    RELAY --> MQ["RocketMQ / Kafka / SMQ"]
    MQ --> CON["Idempotent consumer"]
    CON --> INBOX["RDS consumer: inbox + effect, 1 TX"]
~~~

### 13.1. SQL outbox minh họa

~~~sql
-- RDS PostgreSQL sandbox.
CREATE TABLE outbox_events (
    outbox_id VARCHAR(160) PRIMARY KEY,
    aggregate_id VARCHAR(160) NOT NULL,
    event_type VARCHAR(120) NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at TIMESTAMPTZ
);

BEGIN;
UPDATE orders
SET status='PAID', updated_at=now()
WHERE order_id='order-1001' AND status='PENDING';
-- Business service phải kiểm tra affected rows = 1 trước khi phát event.
INSERT INTO outbox_events(outbox_id, aggregate_id, event_type, payload)
VALUES ('evt-order-1001-paid-v2', 'order-1001', 'order.paid',
        '{"orderId":"order-1001"}'::jsonb);
COMMIT;
~~~

**Đoạn SQL chỉ minh họa transaction boundary**: production phải kiểm tra UPDATE đúng một row, xác minh source/payment/tenant/amount và rollback nếu business condition không đạt.

### 13.2. Outbox relay vẫn có thể gửi trùng

Nếu relay publish thành công nhưng crash trước khi cập nhật published_at, nó sẽ publish lại cùng outbox record. Vì vậy:
- Dùng outbox_id **ổn định** làm eventId.
- Consumer phải giữ inbox/processed_events để chặn double effect.
- published_at chỉ xác nhận publish, **không** chứng minh loyalty/email/search đã xử lý.
- Mỗi downstream consumer có own namespace và trạng thái theo dõi.

### 13.3. Transactional messages của RocketMQ là lựa chọn khác

RocketMQ 5.x có **transactional messages**: gửi half-message chưa visible, thực thi local transaction, quyết định commit/rollback và có checker khi kết quả không rõ. Cơ chế hỗ trợ consistency giữa **producer local transaction và message availability**, nhưng downstream consumer vẫn cần idempotency/retries. Dùng topic MessageType=Transaction, SDK/checker và timeout đúng theo docs 5.x; không nhầm đây là XA bao trùm mọi DB/HTTP API.

## 14. Business idempotency: state machine và version

Inbox theo eventId chặn cùng event được xử lý lặp. Nhưng producer có thể phát hai eventIds khác nhau cho cùng **payment/refund business intent**. Cần business unique key và state machine.

### 14.1. Chuyển trạng thái có điều kiện

~~~sql
UPDATE orders
SET status='PAID', payment_id='payment-90001', updated_at=now()
WHERE order_id='order-1001'
  AND tenant_id='merchant-test-01'
  AND status='PENDING'
RETURNING order_id;
~~~

Khi trả 0 rows:
- Order chưa có: event đến trước entity, có thể retry.
- Đã PAID với cùng paymentId: duplicate action, có thể ACK an toàn.
- PAID với paymentId khác: conflict nghiêm trọng.
- CANCELLED/REFUNDED: business state violation hoặc out-of-order event.

Không coi mọi zero-row update là đã xử lý hợp lệ.

### 14.2. Version fencing

~~~sql
-- PSEUDOCODE SQL, bảng order_projection có cột version.
UPDATE order_projection
SET status=:incoming_status, version=:incoming_version
WHERE order_id=:order_id
  AND version < :incoming_version;
~~~

Nếu version 8 đã ghi, event version 7 không làm lùi status. Còn phải xử lý insert-if-absent, version gaps và same-version payload conflict. **Idempotency** và **ordering** là hai vấn đề riêng biệt: OrderShipped v3 và OrderDelivered v4 có IDs khác nhau nên đều qua inbox, nhưng có thể đến ngược thứ tự.

### 14.3. Hot documents / rows

Mỗi event unique vẫn có thể cùng ghi một hot balance row, tạo lock contention. Thêm workers/shards không loại bỏ tranh chấp trên cùng entity; cần thiết kế queueing/partitioning/batching đúng business semantics.

## 15. Nhiều consumer groups, namespace và multi-region

~~~mermaid
flowchart TD
    TOP["payment.captured topic"] --> L["Loyalty group"]
    TOP --> E["Email group"]
    TOP --> S["Search projection group"]
    L --> LD["loyalty_inbox + awards"]
    E --> ED["notification_inbox + jobs"]
    S --> SD["search_inbox + index updates"]
~~~

Một event **phải được xử lý bởi cả ba consumers**; đó không phải duplicate trên toàn hệ thống. Dùng:
- **consumer_name=loyalty-v2** giống nhau cho mọi replicas cùng business effect.
- Không dùng pod name/instance name làm dedup namespace.
- Consumer logic mới cần rebuild read model có thể dùng namespace riêng, không gửi payment/email lại.
- Business key có thể thêm tenantId theo scope thật, với tenant identity được xác thực.

**Multi-region:** Nếu hai regions ghi vào hai DB độc lập, unique inbox local không bảo đảm uniqueness toàn hệ thống. Active-active cần global authority/fencing/replication consistency hoặc reconciliation rõ. Không tuyên bố exactly-once toàn cầu chỉ với local unique key.

## 16. Side effects ngoài DB: email, SMS, PSP và webhook

### 16.1. Email/SMS qua notification outbox

1. PaymentCaptured consumer ghi inbox và notification_job unique (tenant,order,notificationType).
2. Commit rồi ACK broker.
3. Worker gửi notification với provider idempotency key nếu API hỗ trợ.
4. Lưu provider reference và trạng thái SENDING/DELIVERED/UNKNOWN/FAILED.
5. Khi timeout, tra cứu trạng thái trước khi retry.
6. Giới hạn retry, log metadata, bảo vệ PII.

Nếu provider không hỗ trợ idempotency hoặc lookup, **không thể bảo đảm tuyệt đối chỉ một email được gửi** khi kết quả request bị mất.

### 16.2. Thanh toán/hoàn tiền

Một refund request phải có refundId ổn định và unique business key. Gửi **cùng idempotency key** sang PSP ở mọi retry theo hợp đồng provider. Timeout không chứng minh charge/refund chưa xảy ra. Reconcile provider statements và ledger; không tạo refundId mới, không retry permanent business errors. DB transaction không thể rollback một chuyển khoản ở hệ thống ngoài.

### 16.3. HTTP webhook

Consumer xác thực source/signature, validate event và durable inbox, rồi trả HTTP success **sau commit**. Khi database transient failure, trả lỗi để sender retry. Không trả 2xx rồi giữ công việc duy nhất trong memory, bởi process crash sẽ làm mất tác động. Invalid/malicious payload cần quarantine/alert theo policy.

## 17. ApsaraMQ for RocketMQ 5.x: retry và ACK

RocketMQ cung cấp **at-least-once delivery**. Consumer bị lỗi/timeout hoặc broker không nhận ACK có thể dẫn tới redelivery. Producer send timeout cũng có thể khiến producer retry và tạo thêm một broker message mới cho cùng nghiệp vụ.

### 17.1. Consumer modes

| Mode | Cách ACK | Cần nhớ |
| --- | --- | --- |
| PushConsumer 5.x | Listener trả ConsumeResult.SUCCESS/FAILURE | SUCCESS **sau DB commit** |
| SimpleConsumer 5.x | Receive và ACK rõ ràng | Quản lý invisibility/receive attempts |
| Ordered/FIFO | MessageGroup và ordered consume | Retry có thể block group, vẫn có duplicates |
| RocketMQ 4.x SDK | API/TCP/HTTP khác | Không copy 5.x listener vào 4.x |

### 17.2. Callback minh họa

~~~java
// PSEUDOCODE theo SDK RocketMQ 5.x, chưa có builder/import.
ConsumeResult consume(MessageView message) {
    try {
        Event event = validateAndParse(message);
        service.processInTransaction(event);
        return ConsumeResult.SUCCESS; // Commit DB đã hoàn thành.
    } catch (Exception ex) {
        recordFailureMetadataOnly(message, ex);
        return ConsumeResult.FAILURE; // Broker retry theo policy.
    }
}
~~~

Phân loại permanent/transient errors, cấu hình DLQ và giám sát. Theo docs 06/2026, retry không thứ tự dùng stepwise backoff (10 s, 30 s, 1 phút...), FIFO có behavior riêng; mặc định và max retry tùy SDK/group/SKU, một số tham số 5.x mặc định 16 và tối đa 1.000. **Retries không phải flow control.**

### 17.3. Producer send retries

Nếu SDK không nhận publish ACK, broker **có thể đã lưu**. Retry tạo bản ghi mới với broker Message ID khác; hãy giữ **eventId/business key ổn định** và để consumer inbox xử lý. Không suy từ timeout rằng broker chắc chắn không nhận.

## 18. Simple Message Queue (MNS/SMQ): visibility và ReceiptHandle

Trong SMQ (trước đây MNS), ReceiveMessage làm message tạm invisible. Nếu quá visibility timeout mà chưa DeleteMessage, message có thể đến worker khác. Mỗi lần receive cấp một **ReceiptHandle** mới; handle cũ có thể hết hạn.

~~~mermaid
sequenceDiagram
    participant Q as SMQ
    participant A as Worker A
    participant B as Worker B
    participant DB as RDS
    Q->>A: Receive m + H1
    A->>DB: Commit inbox + effect
    Note over A,Q: H1 hết visibility
    Q->>B: Redeliver m + H2
    B->>DB: Duplicate key -> no effect
    B->>Q: DeleteMessage(H2)
    A->>Q: DeleteMessage(H1)
    Q-->>A: H1 expired
~~~

### 18.1. Đúng thứ tự

~~~text
Receive -> validate -> BEGIN RDS
  -> INSERT processed_events unique
  -> business mutation -> COMMIT
  -> DeleteMessage(current ReceiptHandle)
~~~

ReceiptHandle **không phải idempotency key**. Nếu DeleteMessage fail sau commit, message redeliver và unique inbox chặn double effect. Không lặp delete vô hạn với expired handle.

### 18.2. Chọn timeout

Tài liệu SMQ 03/2026 nêu default visibility timeout 30 giây. Đặt timeout dựa trên p99 processing+ACK margin, hoặc gọi **ChangeMessageVisibility** trước khi hết hạn. Timeout quá ngắn gây concurrent redelivery; quá dài làm recovery chậm. Không coi visibility như distributed lock tuyệt đối.

### 18.3. DLQ và retention

SMQ hỗ trợ DLQ khi receive count vượt policy; retention **không tự reset** khi message chuyển DLQ theo docs 06/2026. Kiểm tra quyền, encryption, thời hạn và giữ business eventId ổn định khi redrive.

## 19. ApsaraMQ for Kafka: offsets và rebalance

Kafka consumer group lưu committed offsets theo partition. Crash/rebalance trước offset commit khiến record cũ được xử lý lại.

### 19.1. Auto commit và manual commit

| Kiểu | Lợi điểm | Rủi ro |
| --- | --- | --- |
| enable.auto.commit=true | Dễ dùng | Offset có thể vượt DB progress, hoặc chưa commit khi crash |
| enable.auto.commit=false | App chọn thời điểm | Commit sai vẫn mất hoặc lặp |
| Kafka transactions / EOS | Mạnh trong phạm vi Kafka-to-Kafka theo hỗ trợ | Không tự atomic với RDS |
| RDS inbox + commitSync sau DB commit | Chặn business double effect | Transport vẫn replay |

### 19.2. Cấu hình lab

~~~properties
# Sandbox consumer: auth, TLS, hosts/group lấy từ ApsaraMQ Console.
enable.auto.commit=false
auto.offset.reset=earliest
max.poll.records=100
~~~

**earliest chỉ dành cho lab/replay có kiểm soát**; production phải cân nhắc latest/earliest/none và dữ liệu khi offset hết retention.

### 19.3. Consumer loop minh họa

~~~java
// PSEUDOCODE; xử lý tuần tự và không commit offset của record lỗi.
while (running) {
    ConsumerRecords<String, byte[]> records = consumer.poll(timeout);
    for (ConsumerRecord<String, byte[]> r : records) {
        Event event = parse(r.value());
        service.processInTransaction(event); // Commit RDS trước.
    }
    consumer.commitSync(); // Chỉ offsets xử lý xong liên tục.
}
~~~

Trong thực tế, quản lý per-partition contiguous completed offsets và partition revocation khi rebalance; không dùng KafkaConsumer từ nhiều threads tùy ý.

### 19.4. Cửa sổ lỗi

Đọc offset 15 → RDS commit → crash trước commit offset 16 → consumer mới đọc lại 15 → inbox duplicate → commit offset 16. **Exactly-once business effect trong RDS scope, at-least-once transport**.

### 19.5. Reset offset

Theo ApsaraMQ for Kafka docs 03/2026, cần dừng consumers của group trước khi reset offset qua Console để tránh group sống ghi đè vị trí. Đánh giá replay volume, inbox retention, cost, lag và business invariants; không reset production group để thử không có phê duyệt.

## 20. EventBridge: CloudEvents, retries và DLQ

EventBridge định tuyến events qua rules/streams tới các targets. Khi target không tiếp nhận hoặc xử lý lỗi, retry policy có thể **giao lại cùng event**.

### 20.1. Dùng cặp source + id

Theo tài liệu EventBridge CloudEvents, **source + id** phải duy nhất cho mỗi event khác nhau. Ví dụ:

~~~json
{
  "specversion": "1.0",
  "id": "evt-order-1001-paid-v2",
  "source": "orders-service",
  "type": "order.paid",
  "time": "2026-11-29T04:00:00Z",
  "data": {
    "orderId": "order-1001",
    "version": 2
  }
}
~~~

Consumer key có thể dùng (consumer_name, source, id). Nếu EventBridge transformation/cross-service forwarding thay định danh, cần một **businessEventId** ổn định riêng để dedup end-to-end; không tự đoán ID được giữ qua mọi hình thức routing.

### 20.2. Retry policy và fault tolerance

Theo tài liệu EventBridge **event streams** 03/2026:
- Backoff retry mặc định có thể thử lại **3 lần**, cách nhau ngẫu nhiên 10–20 giây.
- Exponential-decay policy có thể thử nhiều lần (tài liệu nêu tối đa 176 attempts trong khoảng một ngày).
- **Fault tolerance allowed:** sau khi hết retries, gửi DLQ nếu có hoặc có thể discard; stream tiếp tục.
- **Fault tolerance prohibited:** stream có thể block cho tới khi khắc phục lỗi.

**Không lấy những thông số này áp dụng cho mọi EventBridge rule targets hoặc integration mode**; config/version/region cần xác minh.

### 20.3. HTTP targets

- Xác thực EventBridge/sender, validate schema/event identity.
- Commit inbox và business effect trước HTTP success.
- Với transient database failure, trả lỗi để retry.
- Với permanent invalid event, quarantine/alert theo policy; tránh retry storm và discard không audit.
- Ghi result metadata và source+id; không đưa PII/secrets vào log.

### 20.4. DLQ bảo vệ khả năng phục hồi

Nếu business không chấp nhận mất event, bật DLQ theo policy và alarm khi có message. Không chỉ cấu hình 3 retries rồi cho phép discard. Khi redrive, giữ eventId và audit kết quả. Xem giới hạn retention/cost/encryption của target DLQ.

## 21. Function Compute: async retries và TaskID

Một luồng **EventBridge/SMQ/MQ → Function Compute (FC) → RDS** có thể có hơn một tầng retry, gồm source trigger, async invocation và application DB.

### 21.1. Phân biệt sync, async và async task

Theo Function Compute docs 2026:
- **Synchronous invocation:** không tự động retry theo async mechanism; caller có thể retry.
- **Asynchronous invocation:** tự retry một số lỗi theo cấu hình, tài liệu nêu mặc định **3 retries** cho handled/unhandled invocation errors; lỗi quota/infra có xử lý khác.
- **Asynchronous Task Mode:** theo dõi queued/running/succeeded/failed và dùng **TaskID** chống duplicate task submission trong mode hỗ trợ.

### 21.2. TaskID không thay consumer inbox

Khi client timeout trong lúc submit async task, gửi lại **cùng TaskID** giúp tránh hai lần tạo task trong cơ chế hỗ trợ. Nhưng khi function:
1. Chạy và commit RDS.
2. Crash trước khi báo succeeded.
3. Được trigger/retry lại theo mode.

Business effect vẫn cần DB unique key/idempotency. FC TaskID là **submission/task tracking boundary**, không bảo đảm arbitrary downstream HTTP/PSP exactly once.

### 21.3. Handler minh họa

~~~python
# PSEUDOCODE, không có SDK/DB secrets/trigger metadata cụ thể.
def handler(event, context):
    message = verify_and_parse(event)
    result = service.process_in_transaction(message)
    # Trả success khi transaction DB đã COMMIT,
    # hoặc durable inbox/outbox đã được ghi thành công.
    return {"result": result}
~~~

Trong function thật, tối ưu cold start/connection pooling, timeout/visibility của trigger, IAM least privilege và circuit breaker cho downstream.

### 21.4. Retry amplification

Nếu SMQ redeliver 3 lần, FC async layer retry 3 lần và HTTP client retry PSP 3 lần, số attempts có thể **lớn hơn dự tính**. Không lấy tích 3×3×3 làm số chắc chắn, vì mỗi lớp có deadline/triggers khác nhau; điều quan trọng là **ngân sách retry tổng**, idempotency key chung và telemetry theo trace.

## 22. Ordered delivery không đồng nghĩa chống trùng

Một order có events CREATED(v1), PAID(v2), PACKED(v3), SHIPPED(v4). Nếu v2 được redeliver sau v4:
- Inbox key có thể bỏ qua duplicate v2.
- Nếu upstream gắn eventId mới, version gating ngăn ghi lùi.
- Nếu bắt buộc thực hiện *mọi* transition, cần ordered consumer/holdback khi thiếu prior version.

### 22.1. RocketMQ FIFO MessageGroup

Theo tài liệu 5.x:
- Sử dụng cùng **MessageGroup** cho events cần serial order, ví dụ orderId.
- Producer phải bảo đảm serial sending hoặc thứ tự do broker nhận có thể khác business order.
- Consumer phải follow receive/process/ACK theo ordered semantics; async fan-out có thể phá thứ tự.
- Retry một message có thể **chặn messages sau trong cùng group**.
- Group quá lớn như “all-orders” làm nghẽn throughput; nên chọn granularity entity/orderId hợp lý.

### 22.2. Kafka partition ordering

Kafka giữ thứ tự **trong partition**; nếu events cùng orderId được gửi với cùng key/partitioner, chúng thường vào một partition. Tuy nhiên:
- Producer concurrency và retries cần cấu hình để bảo vệ intended ordering.
- Consumer side parallel tasks có thể hoàn thành ngược thứ tự.
- Không có global order giữa partitions.
- Thay partition count/partitioning scheme có thể ảnh hưởng key placement.

### 22.3. At-least-once + FIFO vẫn cần inbox

Ordered message có thể bị giao lại khi ACK lost hoặc process crash. Idempotency key và business state machine vẫn là yêu cầu, không được loại bỏ chỉ vì topic ghi FIFO.

## 23. Retry: phân loại lỗi và backoff

| Loại | Ví dụ | Ứng xử |
| --- | --- | --- |
| Transient DB/network | Connection timeout, leader election | Retry/backoff, không ACK |
| Temporary throttle | 429/503 có Retry-After | Retry có giới hạn + provider key |
| Serialization/deadlock | Transaction conflict | Retry **toàn transaction**, không retry một câu giữa transaction đã rollback |
| Entity chưa xuất hiện | Event đến sớm | Retry/buffer có deadline |
| Invalid schema | Malformed JSON, missing eventId | Quarantine/DLQ, không retry vô hạn |
| Untrusted event | Auth/signature fail | Reject/alert |
| Permanent business conflict | Currency/amount sai, transition bất hợp lệ | Manual review/DLQ |
| Unknown COMMIT outcome | Timeout sau DB write | Retry với same key, đọc authority |
| Duplicate event | Inbox key đã tồn tại, semantics khớp | ACK, không thêm effect |
| Same ID/different payload | Event contract violation | Alert/quarantine, không silent skip |

### 23.1. Exponential backoff và jitter

Một công thức lập retry trong ứng dụng:

\[
d_n = \min(d_{\max},d_0\cdot2^n)+J_n
\]

Với n là lần retry, d_0 là base delay, J_n là jitter được kiểm soát. Ví dụ d_0=1 giây, d_max=30 giây: các base delays 1,2,4,8,...,30 giây. Đây là **mẫu ứng dụng**, không nhất thiết trùng lịch retry cố định của RocketMQ/EventBridge.

### 23.2. Deadline và retry budget

- Tổng thời gian được phép trước khi DLQ.
- Số retries ở broker và ở application.
- QPS tối đa vào DB/PSP.
- Timeout của SDK và visibility leases.
- Chính sách khi down toàn bộ downstream.
- Ai được quyền redrive và trong thời hạn nào.

Không đặt retry vô hạn cho poison messages và không dùng message retry như một cơ chế rate limiting. Khi downstream chết, dùng backpressure/circuit breaker để tránh retry storm.

### 23.3. ACK/skip với permanent errors

Đừng trả success để “xóa lỗi” nếu event thực sự chưa được xử lý mà business không cho mất. Nếu policy là skip invalid event, phải có **durable quarantine record/DLQ/audit**, business owner chấp thuận và metrics để biết bị bỏ qua bao nhiêu.

## 24. Dead-letter queue (DLQ) và redrive an toàn

DLQ giữ events không xử lý được sau retries, phục vụ diagnosis và recovery.

~~~mermaid
flowchart TD
    F["Retry exhausted"] --> D["DLQ"]
    D --> ALERT["Alarm, ticket, owner"]
    ALERT --> ROOT["Phân loại schema / config / business / dependency"]
    ROOT --> FIX["Sửa lỗi và test sandbox"]
    FIX --> GATE{"Duyệt redrive?"}
    GATE -->|Không| HOLD["Quarantine, không phát lại"]
    GATE -->|Có| REPLAY["Redrive với ID gốc + throttle"]
    REPLAY --> VERIFY["Kiểm tra inbox/business effect/metrics"]
    VERIFY --> CLOSE["Đóng incident và cleanup"]
~~~

### 24.1. Phân biệt ba kết quả khi replay

- **Effect chưa từng commit:** redrive áp dụng lần đầu.
- **Effect đã commit, ACK từng fail:** redrive gặp duplicate inbox và ACK.
- **Event sai schema:** sau khi sửa, cần xác định có giữ original eventId hay tạo correction event mới theo contract. Không sửa semantic payload cùng ID một cách tùy ý.

### 24.2. MNS và EventBridge specifics

- SMQ/MNS dead-letter khi receive count vượt threshold, **retention không reset** khi chuyển DLQ theo docs 06/2026.
- EventBridge event stream fault tolerance allowed có thể discard khi không có DLQ; không chấp nhận điều này nếu yêu cầu business không mất sự kiện.
- RocketMQ DLQ/retry cần xem consumer group/message type theo 5.x, không nhầm với **Message Integration** DLQ có policy riêng.

### 24.3. Replay checklist

1. Kiểm kê message count, age, DLQ retention và payload security.
2. Xác minh idempotency ledger/business key retention đủ bao phủ.
3. Đo DB, PSP và broker quotas.
4. Test một sample sandbox, đo expected effects vs duplicates.
5. Duyệt plan, rate limit và rollback/stop conditions.
6. Replay theo batch có monitoring.
7. Đối chiếu source of truth và business totals.
8. Audit thao tác và đóng ticket.

Không reset Kafka offsets hoặc redrive DLQ production để thử nghiệm tùy tiện.

## 25. Dùng Tair/Redis dedup cache: nhanh nhưng chưa chắc đúng

Một cache key theo eventId có thể giảm DB reads và duplicate work, nhưng **SETNX của Tair/Redis và UPDATE của RDS không thuộc cùng transaction**.

### 25.1. Cửa sổ gây mất effect

~~~text
Redis SETNX(id)=success
RDS update thất bại
Broker retry
Redis key tồn tại => consumer skip và ACK
=> Mất business effect
~~~

Nếu làm RDS update trước, Redis SETNX sau, crash giữa hai bước có thể làm duplicate RDS effect khi retry.

### 25.2. Vai trò hợp lý của cache

- **RDS unique inbox** là authority cho business-critical effects.
- Cache có thể hỗ trợ metrics, rate limiting và lọc duplicates *sau khi đã có trạng thái durable*, nhưng phải tránh ACK false positive.
- Khi cache miss/expire vẫn kiểm tra RDS.
- TTL cache không được ngầm xác định correctness retention.
- Nếu toàn bộ business effect nằm trong **một Redis atomic operation** và durability phù hợp, có thể dùng script/atomics theo điều kiện sản phẩm; không suy ra atomic với external DB/API.

## 26. Retention của idempotency keys và replay horizon

Một câu hỏi thực tế: **giữ processed_events trong bao lâu?**

Nếu xóa inbox key quá sớm, một message cũ được replay có thể **lặp lại effect**. Thời gian cần xét:
- Broker/topic retention.
- Maximum delivery delay và retry lifetime.
- DLQ retention và thời gian manual redrive.
- Kafka offset reset historical range.
- Backup/restore và cross-region catch-up.
- Business regulatory/audit horizon.
- Thời hạn provider webhook có thể resend.

### 26.1. Một bất đẳng thức thiết kế

\[
TTL_{\text{inbox}} \ge
H_{\text{longest allowed replay}}
\]

Trong nhiều hệ thống, **H** lớn hơn tổng broker retention nếu operator có thể đọc lại từ archive/OSS. Nếu cho phép backfill nhiều năm, TTL vài ngày có thể không đủ. Với ledger/payment, **business unique constraint lâu dài** thường an toàn hơn chỉ dựa vào một inbox TTL ngắn.

### 26.2. Không xóa theo ngày mà bỏ qua business keys

Nếu processed_events được partition theo ngày:
- Có thể drop partitions cũ để giảm storage.
- Nhưng chỉ khi không còn replay gây effect của events đó.
- Với business invariant, giữ bảng loyalty_awards/payment_operations unique lâu dài hoặc theo compliance.
- Khi retention thay đổi, phải cập nhật runbook replay/offset reset.
- Đừng xóa keys trước khi một nhóm consumer mới được phép rebuild lịch sử.

### 26.3. Payload fingerprint và contract violation

Một bản ghi key trùng nhưng payload khác không đơn giản là duplicate. Có thể lưu metadata/fingerprint **được kiểm soát** hoặc đối chiếu business record tại authority DB, tránh lưu raw PII. Fingerprint không thay chữ ký nguồn; nếu dùng hash trên payload chứa secret/PII có domain nhỏ, cần đánh giá leakage/dictionary risk.

### 26.4. Dung lượng và chi phí

Giả sử 50 triệu **unique events/ngày**, giữ inbox 30 ngày:

\[
Rows_{\text{inbox}}=50.000.000\times30
=1.500.000.000\ \text{rows}
\]

Đây là bài toán lớn về index/storage, writes, vacuum/compaction và backup. Các con số là giả định; cần benchmark. Giải pháp có thể:
- Tách ledger theo logical consumer.
- Partition theo processed_at.
- Dùng business key compact, không lưu full payload.
- Chọn retention theo replay horizon.
- Batch cleanup theo maintenance windows.
- Cân nhắc bloom filter/cache như optimization, **không thay authority** khi effect phải đúng.

## 27. Observability: đo duplicate và hiệu quả dedup

### 27.1. Các metrics tối thiểu

| Metric | Ý nghĩa | Alert khi |
| --- | --- | --- |
| messages_received_total | Tổng deliveries, kể cả retries | Tăng bất thường |
| unique_events_applied_total | Events thực sự tạo effect | Giảm so với expected business count |
| duplicate_detected_total | Inbox conflicts hoặc dedup hits | Tỷ lệ tăng nhanh |
| business_conflict_total | Cùng intent nhưng state/payload không khớp | Bất kỳ trong payment-sensitive path |
| processing_error_total | Transient/permanent theo cause | Error budget vượt |
| db_transaction_latency | p50/p95/p99 của atomic claim+effect | p99 tăng |
| ack_failure_total | ACK/Delete/offset commit errors | Bùng nổ |
| retry_attempt_total | Số lần xử lý lại | Retry storm |
| DLQ_depth và oldest_age | Events chưa xử lý được | Oldest vượt incident threshold |
| consumer_lag | Kafka/RocketMQ backlog | Lag vượt freshness SLO |
| MNS visibility_expired_total | Redelivery do timeout | Quá nhiều |
| inbox_storage_bytes | Ledger/index size | Dung lượng/cost cao |
| outbox_unpublished_oldest_age | Producer event chưa phát | Chậm eventual consistency |
| external_effect_unknown_total | PSP/email status không rõ | Cần manual reconciliation |

Một công thức theo window:

\[
DuplicateRate =
\frac{\text{duplicate\_detected}}
{\text{messages\_received}}\times100\%
\]

Không dùng duplicate rate một mình làm KPI thành công: có thể nó thấp vì **consumer ACK trước DB commit và làm mất events**. Cần theo dõi **business completeness** và reconciliation với nguồn.

### 27.2. Logs/traces không chứa payload nhạy cảm

Nên log:
- eventId/source/type/consumerName.
- orderId/paymentId đã được xử lý theo chính sách logging.
- broker messageId, partition/offset hoặc receive attempt metadata.
- outcome APPLIED/DUPLICATE/CONFLICT/RETRY/DLQ.
- DB transaction time và ack duration.
- correlationId/traceId cho OpenTelemetry/CloudMonitor/SLS.

Không log password, Authorization headers, token thanh toán, full customer payload. Tránh logging raw MNS receipt handles nếu không cần.

### 27.3. SLO ví dụ

Một đội đặt mục tiêu giả định:
- 99,9% hợp lệ được apply hoặc vào DLQ có audit trong 5 phút.
- Duplicate **business effects** = 0 trên các keys được quản lý.
- p95 business processing dưới 300 ms.
- DLQ oldest age dưới 30 phút đối với priority events.
- Outbox unpublished age dưới 1 phút.

Các mục tiêu là **ví dụ nghiệp vụ**, không phải SLA mặc định của RocketMQ/Kafka/FC.

## 28. Ma trận kiểm thử fault injection cho idempotency

Không đủ test “gửi hai message liên tiếp và thấy một row”. Cần kiểm tra các **cửa sổ lỗi** và concurrent consumers.

| ID | Tình huống | Kết quả mong muốn |
| --- | --- | --- |
| T01 | Một event hợp lệ | Một effect, một inbox key, ACK |
| T02 | Gửi lại cùng eventId | Không tạo effect mới, ACK duplicate |
| T03 | Hai workers claim cùng eventId | Một transaction thắng unique key |
| T04 | Crash sau claim trước business update | Rollback transaction, retry áp dụng đúng |
| T05 | Crash sau business update trước COMMIT | Cả inbox và effect rollback |
| T06 | Crash sau COMMIT trước ACK | Redelivery không nhân đôi effect |
| T07 | ACK lỗi hoặc mất trên mạng | Broker retry nhưng business chỉ một effect |
| T08 | Producer resend, broker ID mới nhưng eventId cũ | Inbox vẫn chặn |
| T09 | EventId mới, paymentId cũ | Business unique constraint chặn |
| T10 | Same eventId, amount khác | Detect contract conflict; không silent skip |
| T11 | Event version 7 đến sau version 8 | Projection không bị lùi |
| T12 | DB transient timeout | Không ACK trước commit; retry bounded |
| T13 | Message JSON hỏng | DLQ/quarantine, không retry vô tận |
| T14 | DLQ redrive sau sửa code | Áp dụng chỉ effect chưa hoàn tất |
| T15 | Kafka rebalance trước offset commit | Không mất business effect |
| T16 | SMQ visibility hết giữa xử lý | Worker thứ hai không double effect |
| T17 | FC async task được submit lại | TaskID và DB business key xử lý đúng phạm vi |
| T18 | Inbox key hết hạn rồi replay | Business constraint/replay horizon bảo vệ |
| T19 | Consumer v2 xây projection từ replay | Không gửi email/charge lại |
| T20 | Hai tenants có eventId giống nhau | Scope đúng, không cross-tenant data leak |

### 28.1. Fault hooks chỉ dành cho test

Có thể mô phỏng:
- Crash trước BEGIN, giữa DB transaction, sau COMMIT nhưng trước ACK.
- Delay ACK lâu hơn SMQ visibility timeout.
- Kafka test rebalance trong sandbox.
- PSP mock chấp nhận request nhưng trả timeout.
- Producer resend với event ID ổn định.
- DLQ redrive theo batch nhỏ.

**Không kill production database, reset production offsets hoặc gọi PSP thật** chỉ để kiểm tra. Dùng test broker/RDS/mock trong sandbox đã duyệt.

### 28.2. Assert business invariants

Không chỉ đọc logs. Phải xác minh:
- Đúng **một** loyalty award cho mỗi payment/reward type.
- Điểm tăng đúng 100 thay vì 200.
- Inbox key và business effect cùng commit hoặc cùng rollback.
- Event ACK sau commit.
- Duplicate conflict có metadata/alert khi payload sai.
- Provider mock chỉ nhận một logical refund theo idempotency key.
- Không bỏ sót event do commit offset/ACK sai.

## 29. Bài thực hành A: unique inbox trên RDS PostgreSQL

**Môi trường:** RDS PostgreSQL sandbox hoặc một PostgreSQL test instance được cho phép. Chạy với hai SQL sessions độc lập; tuyệt đối không dùng database production.

### 29.1. Chuẩn bị

Tạo **processed_events** và **loyalty_awards** theo mục 10. Sử dụng event giả **evt-pay-demo-1** và payment giả **payment-demo-1**.

### 29.2. Session A

~~~sql
BEGIN;
INSERT INTO processed_events
  (consumer_name, event_source, event_id, event_type)
VALUES
  ('lab-loyalty', 'lab-payment', 'evt-pay-demo-1', 'payment.captured')
ON CONFLICT (consumer_name, event_source, event_id)
DO NOTHING RETURNING event_id;

INSERT INTO loyalty_awards
  (tenant_id, payment_id, reward_type, points)
VALUES
  ('lab-tenant', 'payment-demo-1', 'capture_bonus', 100)
ON CONFLICT (tenant_id, payment_id, reward_type)
DO NOTHING RETURNING payment_id;

-- Giữ transaction chưa COMMIT để thử session B.
~~~

### 29.3. Session B

~~~sql
BEGIN;
INSERT INTO processed_events
  (consumer_name, event_source, event_id, event_type)
VALUES
  ('lab-loyalty', 'lab-payment', 'evt-pay-demo-1', 'payment.captured')
ON CONFLICT (consumer_name, event_source, event_id)
DO NOTHING RETURNING event_id;
~~~

Trong PostgreSQL, B có thể chờ kết quả transaction A vì unique conflict chưa commit:
- Nếu A COMMIT, B thường nhận **0 rows**, không được tạo award lần nữa.
- Nếu A ROLLBACK, B có thể claim thành công và thực hiện award **trong cùng transaction B**.
- Không chạy business mutation ở B khi kết quả claim là duplicate.

### 29.4. Kiểm tra kết quả

~~~sql
SELECT COUNT(*) AS inbox_count
FROM processed_events
WHERE consumer_name='lab-loyalty'
  AND event_source='lab-payment'
  AND event_id='evt-pay-demo-1';

SELECT COUNT(*) AS awards,
       COALESCE(SUM(points), 0) AS points
FROM loyalty_awards
WHERE tenant_id='lab-tenant'
  AND payment_id='payment-demo-1'
  AND reward_type='capture_bonus';
~~~

Sau một commit hợp lệ: **inbox_count=1, awards=1, points=100**. Tiếp tục gửi một eventId khác cho paymentId cũ: inbox có thể có thêm entry nhưng business award vẫn duy nhất.

## 30. Bài thực hành B: ApsaraMQ for RocketMQ 5.x

**Môi trường:** RocketMQ 5.x topic và consumer group **sandbox**, Spring Boot app trên ECS/ACK hoặc máy dev có quyền kết nối, RDS PostgreSQL test. Không dùng topic production.

~~~mermaid
flowchart LR
    P["Test producer"] --> MQ["RocketMQ topic"]
    MQ --> A["Consumer A"]
    MQ --> B["Consumer B"]
    A --> DB["RDS inbox + award"]
    B --> DB
~~~

### 30.1. Các bước

1. Tạo topic Normal và consumer group lab-loyalty theo Console/SDK 5.x.
2. Lấy private endpoint và credentials từ môi trường được cấp quyền; không hard-code.
3. Producer phát event với eventId và paymentId ổn định.
4. Hai consumers gọi service @Transactional ở mục 11 rồi trả ConsumeResult.SUCCESS sau commit.
5. Publish cùng eventId nhiều lần.
6. Bật test hook crash sau DB COMMIT trước broker ACK.
7. Quan sát broker retry, duplicateDetected và DB rows.
8. Publish event ID mới nhưng paymentId cũ; kiểm tra business uniqueness.
9. Publish malformed event **giả** để kiểm tra DLQ/rules.
10. Ghi metrics, cleanup resources theo ngân sách.

### 30.2. Mẫu báo cáo

| Test | Deliveries | New inbox keys | Awards | Result |
| --- | ---: | ---: | ---: | --- |
| Normal | ... | ... | ... | ... |
| Same eventId replay | ... | ... | ... | ... |
| Crash after COMMIT | ... | ... | ... | ... |
| New eventId/same payment | ... | ... | ... | ... |
| Malformed | ... | ... | ... | ... |

Không tự điền số đo khi chưa chạy.

## 31. Bài thực hành C: SMQ visibility và Kafka offsets

### 31.1. SMQ/MNS visibility

1. Tạo test queue với visibility timeout ngắn có kiểm soát.
2. Gửi eventId=lab-event-01.
3. Worker A ReceiveMessage, commit inbox+effect, cố ý chưa DeleteMessage.
4. Khi visibility hết, Worker B nhận cùng body với ReceiptHandle mới.
5. Worker B gặp duplicate inbox, không thực hiện thêm effect.
6. Worker B DeleteMessage bằng handle hiện tại.
7. Worker A thử handle cũ trong test và ghi nhận expired behavior.
8. Lặp lại với ChangeMessageVisibility để thấy ảnh hưởng.
9. Cấu hình DLQ trong sandbox, thử receive count có giới hạn.

### 31.2. Kafka offset

1. Tạo topic/group sandbox.
2. Consumer đặt enable.auto.commit=false.
3. Producer phát một event tại offset giả định N.
4. Consumer DB COMMIT nhưng crash trước commit offset N+1.
5. Consumer mới trong cùng group nhận lại record.
6. Inbox chặn duplicate business effect.
7. Commit offset mới sau khi duplicate được xác minh.
8. Thử reset offset **chỉ sau khi dừng tất cả consumers** trong sandbox.
9. Đo lag, số lần giao và trạng thái DB.

### 31.3. Câu hỏi

- Vì sao SMQ ReceiptHandle không ổn định qua redelivery?
- Vì sao Kafka offset không phải paymentId?
- Nếu commit offset trước DB, rủi ro gì?
- Khi hai workers claim cùng event, DB unique constraint giúp thế nào?
- Nếu producer phát hai event IDs cho cùng paymentId, business unique key xử lý ra sao?

## 32. Bài thực hành D: EventBridge và Function Compute

1. Tạo sandbox EventBridge event rule/stream phù hợp edition.
2. Tạo FC function nhận CloudEvents và ghi inbox trong RDS sandbox.
3. Gửi cùng cặp source+id nhiều lần qua luồng test.
4. Giả lập lỗi trước DB commit, quan sát retries.
5. Giả lập lỗi sau commit, function nhận lại nhưng không double effect.
6. Nếu dùng async Task Mode, submit hai lần **cùng TaskID** theo hướng dẫn và ghi kết quả.
7. Gửi một eventId khác cùng business paymentId và kiểm tra DB unique.
8. Cấu hình DLQ/failure destination, kiểm tra retention và quyền.
9. Cấm function test gọi PSP/email production; dùng mock endpoints.
10. Dọn resources và báo số messages processed/duplicate/conflict.

**TaskID chống duplicate task submissions trong phạm vi mode hỗ trợ**, không thay idempotent downstream database effects.

## 33. Case study: đơn hàng, thanh toán, điểm và email

### 33.1. Giả định

Một hệ thống thương mại điện tử có:
- Payment service trên ACK, RDS làm source of truth.
- RocketMQ truyền PaymentCaptured.
- Loyalty service cộng điểm.
- Email service gửi biên nhận.
- Search consumer cập nhật order projection.
- EventBridge/FC tích hợp các workflow phụ.

Yêu cầu: **một payment chỉ có một loyalty award**, không lặp refund, không mất event khi retry, có DLQ và audit được.

### 33.2. Kiến trúc

~~~mermaid
flowchart TD
    API["Checkout"] --> PAY["Payment service"]
    PAY --> DB["RDS: payment + outbox"]
    DB --> RELAY["Outbox relay"]
    RELAY --> MQ["ApsaraMQ for RocketMQ"]
    MQ --> L["Loyalty consumer"]
    MQ --> E["Notification consumer"]
    MQ --> S["Search consumer"]
    L --> LDB["Inbox + award, RDS TX"]
    E --> NDB["Inbox + notification job, RDS TX"]
    NDB --> MAIL["Provider, idempotency/reconcile"]
    S --> SEARCH["Versioned search projection"]
    MQ --> DLQ["Dead-letter recovery"]
~~~

### 33.3. Các quyết định

- Producer outbox_id là eventId ổn định, không đổi khi relay retry.
- Loyalty inbox unique trên consumer+source+eventId.
- Business awards unique trên tenant+paymentId+rewardType.
- Notification inbox tạo job trước ACK; provider dùng idempotency key khi hỗ trợ.
- Search consumer xử lý aggregateVersion monotonic.
- DLQ có owner, retention, quyền, alerts và redrive runbook.
- Business reconciliation so payment source với awards/notifications/projections.

### 33.4. Các tình huống phải giải thích

| Tình huống | Xử lý |
| --- | --- |
| Same eventId được giao lại | Inbox chặn |
| EventId khác, paymentId giống | Business unique chặn award |
| Same eventId, amount khác | Schema/contract conflict, quarantine |
| Payment khác thật nhưng chung orderId | Business state cho phép hoặc từ chối theo payment logic |
| ACK mất sau commit | Retry được chặn mà không mất dữ liệu |
| Email provider timeout | Kiểm tra provider idempotency/lookup, không gửi lại mù |

## 34. Bảo mật và cách ly môi trường Alibaba Cloud

- RAM policy cho producer/consumer chỉ được publish/subscribe đúng topic/queue/consumer group.
- Dùng VPC private endpoints, Security Group và TLS/SASL theo sản phẩm, không mở public broker/DB tùy tiện.
- Credentials trong Secret Manager/Kubernetes Secret, không commit AccessKey vào source.
- Không đưa card token, mật khẩu, JWT hoặc PII không cần thiết vào event.
- Quản lý DLQ, outbox/inbox backups và SLS logs như dữ liệu có thể nhạy cảm.
- Chỉ dùng sandbox MQ/RDS/FC/PSP mock cho load/failure tests.
- Đặt retry/deadline để tránh tác động chi phí hoặc flood PSP trong sự cố.
- Nếu webhook đến từ Internet, xác minh signature/timestamp/source và rate-limit replay giả.
- Không coi eventId/payload hash là bằng chứng authentication.
- Multi-tenant cần kiểm tra tenant authorization và dedup key scope.

## 35. Troubleshooting và ngộ nhận

| Triệu chứng | Nguyên nhân hay gặp | Cách kiểm tra |
| --- | --- | --- |
| Điểm tăng hai lần | Race, business key thiếu | Unique constraint, transaction |
| Inbox có key nhưng effect thiếu | Claim commit trước business | Transaction boundaries |
| ACK rồi business fail | ACK trước COMMIT | Sửa ACK ordering |
| Event trùng sau restart | DB commit trước ACK/offset | Expected redelivery, inbox |
| Kafka rebalance lặp | max.poll.interval và client churn | Consumer group logs |
| MNS DeleteMessage expired | ReceiptHandle cũ | Visibility/current handle |
| RocketMQ FIFO bị block | Một message đang retry | MessageGroup/retry status |
| EventBridge target nhận lặp | Target timeout/retry | source+id + inbox |
| FC thực thi lặp side effect | Chỉ dùng TaskID | Business key/DB transaction |
| Same ID khác amount | Producer contract lỗi | Alert + quarantine |
| DLQ redrive tạo trùng | Inbox TTL quá ngắn | Replay horizon/business uniqueness |
| Redis SETNX có key nhưng DB thiếu effect | Redis/DB không atomic | Dùng DB authority |
| Email gửi trùng | Provider timeout, thiếu key | Lookup/reconcile |
| Consumer v2 bị skip | Chung namespace không đúng | Tách scope/namespace có chủ đích |
| Order status bị lùi | Event đến sai thứ tự | Version/CAS/FIFO |
| Retry storm | Không có budget/backpressure | Limit retries/circuit breaker |

**Ngộ nhận nguy hiểm:** FIFO không loại trừ duplicates; Kafka EOS không tự bảo đảm đúng một lần ghi RDS; MNS ReceiptHandle không phải eventId; SELECT-before-INSERT không atomic; @Transactional không rollback email/PSP; ACK sớm có thể làm mất effect; cache TTL ngắn không thay business unique constraint; DLQ trống không chứng minh không có message bị discard.

## 36. Checklist production

- [ ] Event envelope có eventId, source, type, business key, version/timestamp.
- [ ] Producer retry giữ eventId ổn định cho cùng logical event.
- [ ] Có outbox/transactional publish mechanism khi yêu cầu độ tin cậy.
- [ ] Inbox unique theo logical consumer namespace + source + event ID.
- [ ] Dedup claim và business effect ở cùng transactional DB.
- [ ] Có business unique key cho payment/refund/award.
- [ ] ACK hoặc commit offset **chỉ sau COMMIT**.
- [ ] Duplicate được ACK an toàn và được phân biệt với payload conflict.
- [ ] Có version/state machine xử lý out-of-order.
- [ ] Kafka offsets được commit theo contiguous processed records mỗi partition.
- [ ] MNS dùng current ReceiptHandle, visibility timeout/gia hạn phù hợp.
- [ ] RocketMQ 4.x/5.x SDK và retry/DLQ config đúng version.
- [ ] EventBridge source+id và fault tolerance/DLQ config rõ.
- [ ] FC async/task retries không thay consumer DB idempotency.
- [ ] External PSP/email có provider idempotency hoặc reconciliation.
- [ ] Có retry budget, deadline, jitter, circuit breaker và DLQ runbook.
- [ ] Inbox/business-key retention bao phủ replay horizon.
- [ ] Có metrics duplicate, applied, errors, DLQ, lag, ACK failures.
- [ ] Đã test crash after COMMIT, concurrent duplicates, Kafka rebalance, MNS visibility.
- [ ] Đã tách môi trường test/prod, dùng RAM least privilege/VPC/TLS/secrets.
- [ ] Không log PII/secrets trong event/DLQ/trace.
- [ ] Có reconciliation nguồn và on-call escalation.

## 37. Tài liệu chính thức Alibaba Cloud

Tham khảo các trang cập nhật trong năm **2026**. Giới hạn/retry policies theo service, version, edition và region; không thay kiểm chứng trong Console.

1. [RocketMQ 4.x: Duplicate delivery and at-least-once](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-4-x-series/getting-started/can-apsaramq-for-rocketmq-ensure-that-no-duplicate-messages-are-sent-to-consumers).
2. [RocketMQ 5.x: Consumption retries](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumption-retries).
3. [RocketMQ 5.x: Ordered messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/ordered-messages-1).
4. [RocketMQ 5.x: Sending retries and throttling](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/sending-retry-and-throttling).
5. [RocketMQ 5.x: Transactional messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/transactional-messages).
6. [RocketMQ 5.x: Consumer types](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumer-types).
7. [RocketMQ 5.x: Usage limits](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/product-overview/usage-limits).
8. [ApsaraMQ for Kafka: Best practices for consumers](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/use-cases/best-practices-for-consumers).
9. [ApsaraMQ for Kafka: Client parameters](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/support/rules-for-configuring-client-parameters).
10. [ApsaraMQ for Kafka: Manage consumer offsets](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/support/how-can-i-manage-consumer-offsets-in-the-console).
11. [SMQ/MNS: Prevent duplicate consumption](https://www.alibabacloud.com/help/en/mns/support/how-does-mns-prevent-message-loss-or-repeated-consumption-when-multiple-consumer-clients-attempt-to-retrieve-a-message-from-a-queue-at-the-same-time).
12. [SMQ/MNS: Message visibility](https://www.alibabacloud.com/help/en/mns/developer-reference/visible-messages).
13. [SMQ/MNS: ChangeMessageVisibility](https://www.alibabacloud.com/help/en/mns/developer-reference/changemessagevisibility).
14. [SMQ/MNS: Dead-letter queue](https://www.alibabacloud.com/help/en/mns/developer-reference/dead-letter-queue).
15. [SMQ/MNS: Message trace](https://www.alibabacloud.com/help/en/mns/user-guide/message-track).
16. [EventBridge: Event overview](https://www.alibabacloud.com/help/en/eventbridge/user-guide/event-overview).
17. [EventBridge: Retry and dead-letter](https://www.alibabacloud.com/help/en/eventbridge/user-guide/retry-and-dead-letter).
18. [Function Compute: Error handling and retries](https://www.alibabacloud.com/help/en/functioncompute/error-handling-1-2).
19. [Function Compute: Asynchronous Task Mode](https://www.alibabacloud.com/help/en/functioncompute/asynchronous-task).
20. [Function Compute: Async invocation](https://www.alibabacloud.com/help/en/functioncompute/fc-asynchronous-invocation).

**Ghi chú phiên bản:** Những con số retry thuộc từng mode cụ thể. Không dùng EventBridge event stream defaults cho mọi rule/target, hoặc RocketMQ 4.x settings cho 5.x. SQL/JDBC/Spring Boot và broker adapters trong bài minh họa logic, cần kiểm thử cùng SDK/engine thật.

**Kết luận:** **Thông điệp trùng là tình huống bình thường trong hệ thống at-least-once.** Một idempotent consumer đáng tin cậy cần **eventId và business key ổn định**, **unique inbox cùng transaction với business effect**, **ACK sau COMMIT**, kết hợp producer outbox, version/state guards, retry/DLQ và kiểm soát external effects. RocketMQ, Kafka, MNS/SMQ, EventBridge và Function Compute có cơ chế retry khác nhau nhưng **không tự bảo đảm exactly-once business effects** trên RDS/PSP/email. Chỉ khi kiểm thử được concurrent duplicates, crash windows, ACK loss, offset replay và reconciliation, ứng dụng mới có thể hoạt động đúng trong điều kiện lỗi thực tế.
