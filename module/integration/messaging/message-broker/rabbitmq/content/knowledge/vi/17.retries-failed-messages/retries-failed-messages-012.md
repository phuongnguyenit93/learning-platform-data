# Phát lại thông điệp từ queue cách ly có kiểm soát và lưu dấu vết

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **message đang ở queue cách ly/parking/DLQ**, **message được phê duyệt phát lại**, **message đã được broker nhận ở đích** và **nghiệp vụ đã xử lý xong**.
- Xây dựng một quy trình **redrive/replay có kiểm soát**: tìm đúng message, phân loại nguyên nhân, xác minh hợp đồng, cấp quyền, giới hạn tốc độ, thử canary, xuất bản lại an toàn, đối soát và kết thúc yêu cầu.
- Thiết kế **audit trail bền vững, có thể truy vết** qua `eventId`, `replayRequestId`, `attemptId`, nguồn, đích, người phê duyệt, fingerprint payload, timestamps và outcome.
- Dùng RabbitMQ Java Client hoặc Spring AMQP với **publisher confirms, `mandatory=true` và returns**, **consumer ACK thủ công sau khi đích được xác nhận**; xử lý tình huống ACK/confirm mất, message trùng và kết quả không rõ.
- Không phụ thuộc `x-death.count`, delivery tag, số lần redelivery hay chỉ số queue depth để xác định business event đã thành công.
- Giải thích giới hạn không có transaction nguyên tử mặc định giữa **database audit, RabbitMQ republish và consumer ACK**, đồng thời chọn transactional outbox/idempotency khi cần mức tin cậy cao.
- Vận hành replay theo batch, deadline, rate cap, pause/rollback, phân quyền, bảo mật dữ liệu và kiểm thử failure scenarios trong môi trường lab.

## 1. Vì sao không nên “chọn tất cả trong DLQ rồi requeue”?

Billing Service đang dùng RabbitMQ để nhận `order.created.v1`. Do một bản triển khai chưa hỗ trợ `schemaVersion=2`, 500 message bị reject không requeue và chuyển vào queue `billing.parking`. Một giờ sau đội phát triển đã sửa code.

Phương án hấp tấp là lấy hết 500 message, publish lại vào main exchange và ACK source DLQ. Nhưng còn nhiều câu hỏi:

1. Consumer mới **thực sự** đã hỗ trợ schema version 2 chưa?
2. Có message bị lỗi **vĩnh viễn** (sai orderId, thiếu quyền, dữ liệu xung đột) lẫn trong batch không?
3. Trong lúc sửa lỗi, một số order đã được **xử lý bù bằng tay**; phát lại có gây lập hóa đơn hai lần không?
4. Main exchange/routing key mới có giống contract cũ không? Message có thể được route sang **một queue không mong muốn**?
5. Nếu RabbitMQ nhận publish nhưng worker mất kết nối trước khi ACK parking, lần chạy sau có tạo **duplicate**?
6. Ai đồng ý cho replay, ở phạm vi nào, và có bằng chứng message nào thực sự được xử lý?

**Replay là một thao tác điều khiển lại tác dụng phụ nghiệp vụ, không chỉ là di chuyển byte giữa hai queue.**

```mermaid
flowchart LR
    P["Producer / Outbox"] --> X{"Main exchange"}
    X --> W[("Work queue")]
    W --> C["Consumer"]
    C -->|"Lỗi → reject không requeue"| W
    W --> DLX{"Dead Letter Exchange"}
    DLX --> Q[("Quarantine / Parking queue")]
    Q --> R["Kiểm tra • phê duyệt • lọc"]
    R -->|"Replay có kiểm soát"| X
    R --> A[("Audit ledger")]
    X --> WC["Consumer phiên bản đã sửa"]
    WC --> DB[("Business DB")]
```

### 1.1. Các thuật ngữ

| Khái niệm | Ý nghĩa | Có nên tự động tiêu thụ? |
|---|---|---|
| **Work queue** | Queue tiếp nhận công việc bình thường | Có, theo consumer contract |
| **DLX** | Exchange broker dùng khi dead-letter message khỏi source queue | Không phải một queue lưu dữ liệu |
| **DLQ/parking/quarantine queue** | Queue giữ message chưa giải quyết hoặc đã vượt retry policy | Thường **không** bật auto-consumer chỉ để log rồi ACK |
| **Replay/redrive** | Đưa lại message vào pipeline xử lý theo yêu cầu được chấp thuận | Có kiểm soát, không mặc định replay mọi message |
| **Replay request** | Một yêu cầu phê duyệt có phạm vi, thời hạn, quota và người chịu trách nhiệm | Phải lưu bền vững |
| **Replay attempt** | Một lần thực hiện publish lại có ID và outcome riêng | Có thể lặp khi kết quả chưa rõ |
| **Business outcome** | Kết quả thực sự ở DB/ứng dụng đích | Cần đo độc lập với broker ACK |

Tên `DLQ` và `parking` thường chỉ cùng loại **queue RabbitMQ thông thường** về mặt kỹ thuật. Khác biệt là **chính sách vận hành**: retry tự động hữu hạn khác với nơi cách ly cần xem xét và phê duyệt trước khi tiếp tục.

### 1.2. Bốn ranh giới thành công phải ghi riêng

```text
1. APPROVED      Reviewer cho phép replay event/version/đích cụ thể
2. PUBLISHED     Broker ACK lần publish lại; không bị mandatory return
3. SOURCE_SETTLED Client gửi ACK cho delivery lấy từ parking queue
4. APPLIED       Consumer xử lý nghiệp vụ và commit idempotently
```

Không được dùng một cột `status=SUCCESS` mơ hồ để thay cả bốn. Ví dụ **broker confirm ACK** là bằng chứng về việc publish; nó **không chứng minh** Billing đã phát hành hóa đơn.

## 2. Quá trình hình thành queue cách ly và nguồn dữ liệu đáng tin

Một message có thể đến parking vì:

- Consumer `basicReject(tag,false)` hoặc `basicNack(tag,false,false)`.
- Message TTL hết hạn ở source/retry queue.
- Queue loại message do vượt max-length theo chính sách overflow.
- Quorum queue chạm `delivery-limit`.
- Ứng dụng **tự publish** bản message lỗi sang parking (không phải dead-lettering nội bộ của RabbitMQ).

### 2.1. Không dùng `x-death` làm toàn bộ audit trail

RabbitMQ có thể thêm headers:

```text
x-death:
  queue   = billing.work
  reason  = rejected
  count   = 1
x-first-death-queue = billing.work
x-first-death-reason = rejected
```

Tuy nhiên:

- `x-death` được **gộp theo queue và reason**, không phải nhật ký mỗi lần callback chạy.
- Consumer tự republish có thể tạo một message mới mà history không còn phản ánh đầy đủ chặng cũ.
- Message có thể được publish lại vì publisher confirm timeout nhưng **không có redelivered=true**.
- Các trường/kiểu AMQP trong headers khác nhau theo RabbitMQ version; không coi chúng là JSON chuẩn.
- `x-death` không ghi ai phê duyệt, ai thao tác, checksum payload trước/sau, target, deployment đã sửa và kết quả cuối cùng.

**Kết luận:** lưu `x-death` như **dữ kiện chẩn đoán** trong audit, không dùng nó làm nguồn sự thật của quyền replay hoặc retry budget.

### 2.2. Một message trong parking có thể đã hoàn tất nghiệp vụ

Ví dụ worker Billing:

```text
T1: DB COMMIT invoice#123 thành công.
T2: ACK tới broker thất bại do đứt connection.
T3: RabbitMQ redeliver message.
T4: Một worker cũ đánh giá lỗi và park message.
```

Khi operator nhìn thấy DLQ, **chỉ có nghĩa đang có một delivery chưa được kết thúc theo kỳ vọng**, không phải chắc chắn invoice chưa tạo. Trước replay phải **đối soát business state theo eventId/orderId**.

### 2.3. Quarantine không tự an toàn vĩnh viễn

Một parking queue vẫn có thể:

- Hết TTL/retention hoặc bị `purge`/`delete`.
- Bị consumer khác `ACK` sau khi chỉ log body.
- Bị đầy và áp dụng overflow.
- Mất dữ liệu nếu durability/replication không đáp ứng yêu cầu.
- Chứa body nhạy cảm cần kiểm soát quyền đọc.

Nếu yêu cầu kiểm toán cao, cần **lưu chứng cứ tối thiểu trong database/object store có kiểm soát**, backup và retention phù hợp; chỉ dựa vào DLQ như “kho lưu hồ sơ vĩnh viễn” là không đủ.

## 3. Quy tắc bất biến trước khi phát lại

Một quy trình replay an toàn phải giữ các điều kiện sau:

1. **Không replay chưa phê duyệt.** Phạm vi được duyệt phải gắn với request ID, source, event IDs/điều kiện chọn, đích, hạn dùng, số lượng và người phê duyệt.
2. **Không ACK parking trước bằng chứng nhận ở đích.** Khi dùng client republish, cần publisher confirm ACK **và** kiểm tra mandatory returns/routing.
3. **Không suy từ confirm rằng nghiệp vụ xong.** Consumer downstream phải chống trùng và có outcome riêng.
4. **Không mất dấu vết khi process crash.** Ghi audit/intent bền vững trước thao tác rủi ro; mọi kết quả `UNKNOWN` có quy trình reconciliation.
5. **Không thay ID nghiệp vụ chỉ để đánh lừa dedupe.** Giữ `eventId` gốc nếu đang replay **cùng business event**; tạo ID riêng cho **replay attempt**.
6. **Không tự ý thay payload.** Nếu phải transform, tạo version/provenance/checksum mới và có phê duyệt rõ ràng.
7. **Không tạo retry loop vô hạn.** Giới hạn số attempts, deadline, tốc độ, concurrent work, và có điều kiện dừng/circuit breaker.
8. **Không dùng tài khoản quyền quá rộng.** Viewer, approver, executor và business owner có vai trò tách biệt khi cần.

```mermaid
flowchart TD
    Q[("Quarantine")] --> I["Khảo sát, fingerprint, phân loại"]
    I --> V{"Valid + business chưa hoàn tất?"}
    V -->|"Không"| BLOCK["Giữ cách ly + ghi lý do"]
    V -->|"Có"| A{"Phê duyệt còn hiệu lực?"}
    A -->|"Không"| BLOCK
    A -->|"Có"| D["Dry-run / canary / limit"]
    D --> P["Publish target với confirms + returns"]
    P --> R{"Target ACK, không returned?"}
    R -->|"Không/timeout"| U["UNKNOWN / RETRY_LATER + audit"]
    R -->|"Có"| C["Ghi CONFIRMED bền vững"]
    C --> K["ACK source parking delivery"]
    K --> S["Ghi ACK_SENT / đối soát"]
    S --> B["Theo dõi business outcome"]
    U --> Q
```

**Không có transaction AMQP + PostgreSQL nguyên tử mặc định**: từng mũi tên vẫn có failure window. Do đó **at-least-once delivery + idempotency** là mục tiêu thực tế, không phải lời hứa exactly-once end-to-end.

## 4. Tìm và phân loại đúng message cần replay

### 4.1. Danh sách thông tin tối thiểu cho mỗi candidate

| Nhóm | Trường | Mục đích |
|---|---|---|
| Identity | `eventId`, `orderId`/`aggregateId`, schema version | Nhận diện và đánh giá nghiệp vụ |
| Broker | Vhost, parking queue, source queue, original exchange/routing key | Xác định message đang ở đâu và xuất phát từ đâu |
| Error | `x-death.reason`/first death, error category, worker version | Phân loại tại sao bị park |
| Payload | SHA-256 body, byte length, content type/encoding | Kiểm tra payload không bị đổi bất ngờ |
| Timing | First failed time, parked time, replay deadline | TTL/SLO/độ cũ |
| Business | Trạng thái DB/order, duplicate/processed flag | Tránh tác dụng phụ lặp |
| Policy | Allowed destinations, max attempts, rate/concurrency | Bảo đảm replay đúng phạm vi |
| Security | Data classification, owner, reviewers | Giới hạn quyền và lưu log |

Không cần ghi **toàn bộ body** vào audit ledger nếu nó chứa PII/tokens; fingerprint + reference được cấp quyền là đủ cho nhiều workflow. Nếu cần lưu raw payload vì pháp lý/vận hành, phải mã hóa, giới hạn retention và bảo vệ quyền truy cập.

### 4.2. Queue không hỗ trợ “SELECT WHERE eventId=...” như SQL

RabbitMQ work queue không phải một cơ sở dữ liệu có secondary index. `basic.get` lấy **message ready tiếp theo**; không có thao tác chuẩn “đọc message thứ 127 theo eventId nhưng giữ mọi message khác tại chỗ”.

Một inspector có thể làm thay đổi trạng thái delivery và thứ tự, nhất là khi polling rồi requeue. Vì vậy:

- Dùng Management API/metrics để khảo sát **độ sâu và tuổi queue**, không coi đó là API query payload an toàn quy mô lớn.
- Đối với chọn chính xác, ưu tiên có **quarantine index** bền vững ở ứng dụng ngay lúc park, hoặc một worker review có kiểm soát để lập index.
- Tránh viết vòng `basicGet → NACK(requeue=true)` nhanh chỉ để “tìm đúng ID”; nó có thể tạo requeue loop và không đảm bảo tiến tới message mong muốn.
- Đối với batch lớn, tách **quét/tạo manifest** và **replay có phê duyệt**; không để executor tùy tiện đảo thứ tự/ACK nhầm.

### 4.3. Phân loại trước khi duyệt

| Loại message trong parking | Có nên replay ngay? | Quy trình đúng |
|---|---|---|
| Schema v2 nay đã được consumer hỗ trợ | Có thể, sau kiểm thử schema và business state | Duyệt canary rồi tăng batch |
| JSON corrupt/thiếu định danh không thể khôi phục | Không | Điều tra producer, sửa hoặc quyết định hủy có audit |
| Lỗi DB transient đã phục hồi | Có thể | Xác minh DB health, retry budget, idempotency |
| Lỗi quyền truy cập/authorization | Không cho tới khi có phương án an toàn | Sửa quyền/contract, không bypass validation |
| Message bị park do TTL không còn giá trị | Thường không | Kiểm tra business deadline và hủy có lý do |
| `eventId` đã xử lý thành công | Không tạo tác dụng phụ lại | Đánh dấu duplicate/resolved, giữ dấu vết |
| Message thuộc phiên bản API đã ngừng hỗ trợ | Chỉ sau transform được duyệt | Schema migration và fingerprint trước/sau |
| Sự kiện “cancel” đến trước sự kiện “created” | Không replay bừa theo thứ tự queue | Kiểm tra version/sequence và causal dependency |

### 4.4. Thực hành dry-run không được sửa trạng thái

Một **dry-run** chỉ nên:

1. Kiểm tra approver, hạn dùng, target allowlist.
2. Đọc metadata/manifest có kiểm soát.
3. Decode/validate schema trong môi trường không side effect.
4. Đối soát business idempotency state.
5. Ước lượng số message đủ điều kiện, thời lượng và tác động downstream.
6. Xuất báo cáo `ELIGIBLE`, `BLOCKED`, `DUPLICATE`, `NEEDS_REPAIR`.

**Dry-run không publish vào main exchange và không ACK/xóa parking message.** Nếu một công cụ gọi `basicGet` trong dry-run, nó phải quản lý manual requeue/lifecycle rất cẩn thận; ưu tiên dựa trên manifest/snapshot thay vì tiêu thụ queue thật.

## 5. Định danh, lineage và xử lý headers khi replay

### 5.1. Một event, nhiều lần delivery hoặc replay

Giả sử `orderId=ord-9001` được tạo ở Order Service:

```json
{
  "eventId": "evt-order-9001-created",
  "eventType": "order.created.v1",
  "orderId": "ord-9001",
  "aggregateSequence": 1,
  "schemaVersion": 1
}
```

Khi cùng event được thử phát lại, **`eventId` và `orderId` không đổi**. Các định danh điều khiển replay mới được tạo riêng:

| ID | Ai cấp? | Đổi khi replay? | Dùng cho |
|---|---|---|---|
| `eventId` | Producer hợp đồng nghiệp vụ | **Không** nếu là cùng event | Idempotency, tracing, deduplication |
| `aggregateSequence` | Nguồn trạng thái có thẩm quyền | **Không** | Chặn áp dụng thay đổi sai thứ tự |
| `replayRequestId` | Hệ thống quản trị replay | Một request có một ID | Quyền phê duyệt, quota, audit |
| `attemptId` | Executor của mỗi lần publish | **Có**, cho mỗi attempt | Correlate confirms/timeout |
| `deliveryTag` | Broker theo channel | Có thể thay đổi | ACK/NACK delivery hiện tại |
| Publisher confirm sequence number | Publisher channel | Có thể thay đổi | Theo dõi broker confirms của lần publish |

**Không dùng** `deliveryTag` hay `x-death.count` làm unique key của business event. Khi đóng/mở channel, delivery tag có thể bắt đầu lại từ 1.

### 5.2. Đừng phát lại nguyên các AMQP headers một cách mù quáng

Message ở DLQ thường mang:

- `x-death`, `x-first-death-*`, `x-last-death-*`: dấu vết do broker quản lý.
- `expiration`/TTL gốc (có thể đã được broker thay đổi hoặc xóa khi dead-letter).
- Routing metadata cũ, `CC`/`BCC`, custom headers, `replyTo`, `priority`.
- `contentType`, `contentEncoding`, `messageId`, `correlationId`.

Không sao chép toàn bộ headers/properties từ parking sang main, vì:

1. `x-death` không phải retry counter của ứng dụng và không nên được client tự “tạo lại”.
2. `expiration` cũ có thể khiến replay vừa vào work queue đã hết hạn tiếp.
3. Routing metadata `CC/BCC` có thể khiến publish mới đến đích ngoài phạm vi đã duyệt.
4. `replyTo`/trace/authorization headers cũ có thể không còn hợp lệ hoặc gây lộ dữ liệu.
5. Priority quá cao có thể cho phép replay vượt hàng các sự kiện mới, trái SLA.

**Thực hành:** tạo **AMQP.BasicProperties mới từ allowlist**, giữ message ID nghiệp vụ/correlation cần thiết, gán `contentType` chính xác, `deliveryMode=2` cho công việc cần persistent, và chỉ thêm vài headers mới:

```json
{
  "app-replay-request-id": "9439c28b-4d5e-4300-9f82-38888b35505e",
  "app-replay-attempt": 1,
  "app-original-queue": "lab.replay.parking"
}
```

Lưu **original x-death snapshot** trong audit DB; không dựa vào việc copy nó sang bản publish mới.

### 5.3. Khi nào transform payload?

Trường hợp lỗi do consumer cũ không đọc được `schemaVersion=2`, nếu consumer mới đã hỗ trợ version 2 thì **không cần sửa body**. Nhưng nếu payload hỏng thực sự, replay nguyên body sẽ chỉ tạo poison message lần nữa.

Một quyết định **transform có phê duyệt** cần lưu:

- SHA-256 của body gốc.
- Phiên bản transform/script và người duyệt.
- SHA-256 của body đã sửa.
- `schemaVersion` mới.
- Event ID và chính sách xác định **same event** hay **new compensating event**.
- Dữ liệu test/đối soát business state trước khi publish.

Không tự sửa `eventId` chỉ để một consumer bỏ qua bộ lọc idempotency. Nếu nội dung sửa **đổi bản chất nghiệp vụ**, phát một sự kiện hiệu chỉnh mới có contract rõ, tham chiếu sự kiện gốc, thay vì ngụy trang thành lần replay của event cũ.

### 5.4. SHA-256 là fingerprint, không phải bằng chứng quyền

`SHA-256(body)` có thể phát hiện body đã thay đổi so với bản được duyệt. Nhưng hash:

- Không chứng minh ai phê duyệt.
- Không thay cho chữ ký hoặc kiểm soát quyền DB.
- Không tự giải thích meaning của JSON.
- Có thể giống nhau cho hai sự kiện khác nhau nếu body giống nhau; cần ghép `eventId` và nguồn.

Nên kết hợp hash với **approval, authentication, append-only audit và event identity**.

## 6. Phê duyệt và phạm vi replay

### 6.1. Một replay request phải đủ cụ thể

Ví dụ một yêu cầu:

```json
{
  "replayRequestId": "9439c28b-4d5e-4300-9f82-38888b35505e",
  "reason": "Billing consumer đã hỗ trợ schemaVersion=2",
  "sourceVhost": "rabbitmq_lab",
  "sourceQueue": "lab.replay.parking",
  "eventIds": ["evt-order-9001-created"],
  "targetExchange": "lab.replay.main",
  "targetRoutingKey": "order.created",
  "expectedPayloadSha256": "<64 ký tự hex của body đã kiểm>",
  "maxMessages": 1,
  "maxAttempts": 2,
  "ratePerSecond": 1,
  "expiresAt": "2026-12-01T12:00:00Z",
  "approvedBy": "billing-oncall-reviewer",
  "businessOwner": "billing-service"
}
```

Giá trị `expectedPayloadSha256` ở đây là **mô tả dạng dữ liệu**, không phải hash thực tế. Trong SQL/Java lab sau, chúng ta dùng fingerprint SHA-256 cụ thể được tính từ message body và điền vào yêu cầu trước khi phát lại.

### 6.2. Phân vai

| Vai trò | Được làm | Không nên mặc định được làm |
|---|---|---|
| **Viewer/Analyst** | Xem metadata, error category, thống kê | Đọc raw PII nếu chưa có quyền |
| **Business owner** | Quyết định message còn cần áp dụng không | Tự bỏ qua kiểm soát security |
| **Approver** | Phê duyệt IDs, target, số lượng, deadline | Sửa log audit để che dấu kết quả |
| **Executor** | Chạy phiên replay nằm trong phạm vi được duyệt | Đổi target rộng hơn hoặc tăng quota tùy ý |
| **SRE/Security** | Giám sát broker, ACL, policy và incident | Dùng tài khoản `administrator` cho mọi consumer |
| **Reconciliation worker** | Đối chiếu kết quả không rõ và business state | Tự replay không cần approval khi thấy timeout |

Với dữ liệu tài chính/nhạy cảm, nên tách **người đề xuất** và **người phê duyệt**. Với dữ liệu ít rủi ro có thể giảm số bước nhưng vẫn cần một nguồn quyền và audit có thể truy xuất.

### 6.3. Điều kiện dừng phiên replay

Dừng/pause tự động nếu:

- Hết thời gian cho phép, vượt số lượng hoặc attempt budget.
- Consumer downstream lỗi tiếp hoặc tỷ lệ quay lại parking vượt ngưỡng.
- Database/API downstream báo quá tải, p95 latency tăng mạnh.
- Publisher confirm NACK/timeout liên tiếp hoặc returns tăng.
- DLX/main binding thay đổi so với manifest đã duyệt.
- Phát hiện event ID/payload hash không khớp.
- Tài khoản executor mất quyền, approval bị thu hồi hoặc policy đổi.

**Không coi “đã nhấn Start” là ủy quyền vô hạn để tự replay tới khi queue trống.**

## 7. Audit ledger bền vững

Một log `System.out.println("replayed")` không đủ: process có thể crash, file log có thể bị xoay/xóa, và không chứng minh ai phê duyệt. Mẫu tối thiểu gồm **ba bảng**: request, attempt và append-only audit events.

### 7.1. PostgreSQL DDL cho request

```sql
CREATE TABLE replay_requests (
    request_id UUID PRIMARY KEY,
    source_vhost TEXT NOT NULL,
    source_queue TEXT NOT NULL,
    event_id TEXT NOT NULL,
    expected_sha256 CHAR(64) NOT NULL,
    target_exchange TEXT NOT NULL,
    target_routing_key TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN (
        'DRAFT', 'APPROVED', 'IN_PROGRESS', 'TARGET_CONFIRMED',
        'ACK_SENT', 'UNKNOWN', 'NEEDS_REVIEW', 'RECONCILED', 'CANCELLED'
    )),
    requested_by TEXT NOT NULL,
    approved_by TEXT,
    approved_at TIMESTAMPTZ,
    expires_at TIMESTAMPTZ NOT NULL,
    max_attempts INTEGER NOT NULL CHECK (max_attempts BETWEEN 1 AND 10),
    attempts_used INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (attempts_used >= 0 AND attempts_used <= max_attempts),
    CHECK (status <> 'APPROVED' OR approved_by IS NOT NULL)
);

CREATE INDEX replay_requests_active
    ON replay_requests (status, expires_at);
```

Một `replayRequestId` có thể chỉ cho phép **một event** trong mẫu tối giản. Với batch lớn, tạo `replay_request_items(request_id,event_id,hash,state)` để duyệt manifest từng message, thay vì ghi một regex quá rộng và chấp nhận mọi body.

### 7.2. Bảng attempts

```sql
CREATE TABLE replay_attempts (
    attempt_id UUID PRIMARY KEY,
    request_id UUID NOT NULL REFERENCES replay_requests(request_id),
    attempt_number INTEGER NOT NULL CHECK (attempt_number > 0),
    event_id TEXT NOT NULL,
    started_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    target_confirmed_at TIMESTAMPTZ,
    source_ack_sent_at TIMESTAMPTZ,
    finished_at TIMESTAMPTZ,
    outcome TEXT NOT NULL CHECK (outcome IN (
        'STARTED', 'BLOCKED', 'RETURNED', 'NACKED', 'CONFIRMED',
        'ACK_SENT', 'UNKNOWN', 'FAILED'
    )),
    error_category TEXT,
    error_detail TEXT,
    UNIQUE (request_id, attempt_number)
);

CREATE INDEX replay_attempts_request
    ON replay_attempts(request_id, started_at);
```

`outcome=ACK_SENT` là **lời ghi ứng dụng đã yêu cầu ACK source**, không phải một consumer-ACK confirm từ RabbitMQ: giao thức không có xác nhận riêng rằng broker đã xử lý `basic.ack`. Nếu ACK mất, original parking message có thể redeliver.

### 7.3. Append-only audit events

```sql
CREATE TABLE replay_audit_events (
    audit_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    request_id UUID NOT NULL REFERENCES replay_requests(request_id),
    attempt_id UUID REFERENCES replay_attempts(attempt_id),
    event_id TEXT NOT NULL,
    actor TEXT NOT NULL,
    action TEXT NOT NULL,
    payload_sha256 CHAR(64) NOT NULL,
    event_time TIMESTAMPTZ NOT NULL DEFAULT now(),
    details JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE INDEX replay_audit_event_lookup
    ON replay_audit_events (event_id, event_time);
```

Các actions nên gồm `REQUESTED`, `VALIDATED`, `APPROVED`, `CLAIMED`, `PUBLISH_SENT`, `TARGET_RETURNED`, `TARGET_CONFIRMED`, `SOURCE_ACK_SENT`, `PUBLISH_UNKNOWN`, `BUSINESS_APPLIED`, `CANCELLED`, `RECONCILED`. Khi event bị hủy/đánh dấu không replay, **cũng phải có lý do và actor**.

Để có lịch sử thực sự bất biến, hãy cấp DB role executor quyền **INSERT/SELECT** cần thiết, không cho `UPDATE/DELETE` trên audit table; quản lý retention, backup và quyền admin riêng. Tên `append-only` trong thiết kế **không tự tạo bảo đảm bất biến** nếu mọi tài khoản có quyền xóa bảng.

### 7.4. Audit không đồng nghĩa sao chép body

Ví dụ một row `details`:

```json
{
  "sourceQueue": "lab.replay.parking",
  "targetExchange": "lab.replay.main",
  "targetRoutingKey": "order.created",
  "originalDeathReason": "rejected",
  "consumerVersion": "billing-2.4.1",
  "approvalRef": "CHANGE-1234",
  "confirmLatencyMs": 89,
  "bodyBytes": 122
}
```

Không lưu mật khẩu, JWT, PII hoặc raw payload tùy tiện trong `details`. Nếu cần raw body để điều tra, giữ **object reference được mã hóa/kiểm soát quyền và retention** thay vì copy vào mọi audit row.

## 8. State machine của một replay request

Một yêu cầu không nên có trạng thái `DONE` ngay sau khi gọi `basicPublish`.

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> APPROVED: reviewer ký duyệt
    DRAFT --> CANCELLED: không đủ điều kiện
    APPROVED --> IN_PROGRESS: claim atomically
    IN_PROGRESS --> TARGET_CONFIRMED: confirms ACK + không returned
    IN_PROGRESS --> UNKNOWN: timeout / connection lost
    IN_PROGRESS --> NEEDS_REVIEW: payload/routing/approval mismatch
    TARGET_CONFIRMED --> ACK_SENT: client gửi ACK parking
    TARGET_CONFIRMED --> UNKNOWN: chưa biết đã ACK parking chưa
    ACK_SENT --> RECONCILED: đối chiếu queue + business state
    UNKNOWN --> NEEDS_REVIEW: đối soát yêu cầu
    NEEDS_REVIEW --> APPROVED: reviewer duyệt thử lại
    APPROVED --> CANCELLED: hết hạn/thu hồi
    RECONCILED --> [*]
    CANCELLED --> [*]
```

### 8.1. Ý nghĩa các trạng thái

| Status | Điều đã biết | Bước tiếp theo |
|---|---|---|
| `DRAFT` | Chưa được cấp quyền | Review, validate, phê duyệt hoặc hủy |
| `APPROVED` | Được replay trong hạn mức | Chọn executor, dry-run/canary |
| `IN_PROGRESS` | Có worker đã claim, attempt đang mở | Không cho worker khác chạy đồng thời |
| `TARGET_CONFIRMED` | Broker confirm ACK, không nhận mandatory return cho attempt đó | Ghi audit bền vững rồi mới ACK parking |
| `ACK_SENT` | Client đã gửi ACK parking | Đối soát; ACK có thể mất, không gọi là exact success |
| `UNKNOWN` | Không xác định đích đã nhận/ACK parking chưa | Dừng auto retry, reconciliation |
| `NEEDS_REVIEW` | Không hợp lệ, conflict hoặc cần quyết định người | Giữ/quản lý message cách ly |
| `CANCELLED` | Không còn hiệu lực replay | Không publish thêm |
| `RECONCILED` | Có bằng chứng hậu kiểm về tình trạng source/target/business | Đóng request với reason và actor |

Với batch, trạng thái `RECONCILED` của request phải tổng hợp **từng item**; không thể coi cả batch xong vì 99/100 publishes confirmed.

### 8.2. Claim phải bền vững và không trùng worker

Ví dụ transaction PostgreSQL:

```sql
BEGIN;

SELECT request_id, status, expires_at, max_attempts, attempts_used
FROM replay_requests
WHERE request_id = :request_id
FOR UPDATE;

-- Ứng dụng kiểm tra:
-- status = 'APPROVED', expires_at > now(),
-- attempts_used < max_attempts, approver hợp lệ.

UPDATE replay_requests
SET status = 'IN_PROGRESS',
    attempts_used = attempts_used + 1,
    updated_at = now()
WHERE request_id = :request_id
  AND status = 'APPROVED'
  AND expires_at > now()
  AND attempts_used < max_attempts;

-- Require affected rows = 1; cùng transaction:
-- INSERT replay_attempts(STARTED)
-- INSERT replay_audit_events(CLAIMED)
COMMIT;
```

Đây là **pseudocode SQL transaction** có placeholder `:request_id`; `BEGIN/COMMIT` do service/JDBC quản lý. Không giữ một PostgreSQL row lock suốt thời gian RabbitMQ publish có thể bị timeout; claim atomically rồi thả DB transaction, sau đó mới publish.

**Quan trọng:** nếu worker chết khi request vẫn `IN_PROGRESS`, **không tự động đổi lại `APPROVED` và publish tiếp chỉ vì lease timeout**. Lease expiry chỉ đánh dấu **cần reconciliation**: lần publish cũ có thể đã đến target, nhưng worker crash trước khi ghi receipt.

### 8.3. Audit sự kiện theo đúng thứ tự

Một attempt điển hình:

```text
2026-11-28T10:00:00Z  APPROVED            req=R by=reviewer
2026-11-28T10:02:01Z  CLAIMED             req=R attempt=A1
2026-11-28T10:02:01Z  PAYLOAD_VALIDATED   event=E hash=...
2026-11-28T10:02:02Z  PUBLISH_SENT        target=lab.replay.main
2026-11-28T10:02:02Z  TARGET_CONFIRMED    ack=true returned=false
2026-11-28T10:02:02Z  SOURCE_ACK_SENT     parking=lab.replay.parking
2026-11-28T10:02:06Z  BUSINESS_APPLIED    downstream confirms DB commit
2026-11-28T10:02:10Z  RECONCILED          owner closes request
```

Đây là một **timeline minh họa**, không phải log thực đo. Trong thực tế `SOURCE_ACK_SENT` có thể có mà `BUSINESS_APPLIED` chưa có, hoặc `TARGET_CONFIRMED` có nhưng client chưa ACK parking vì crash.

## 9. Publish lại an toàn: confirms, returns, ACK và các khe hở

### 9.1. Quy tắc tối thiểu

Khi một worker manual-consume parking:

1. Nhận delivery với `autoAck=false` trên **source channel**.
2. Validate event ID, hash, schema, approval và target allowlist.
3. Ghi `CLAIMED/PUBLISH_INTENT` bền vững.
4. Publish **message mới** tới target exchange bằng **publisher channel riêng**, `confirmSelect()` và `mandatory=true`.
5. Kiểm tra `basic.return` nếu message **không route tới queue nào**; chờ confirm ACK/NACK/timeout.
6. Nếu target confirm ACK và không returned, **ghi `TARGET_CONFIRMED` bền vững**.
7. Gửi `basicAck` đúng tag trên **source channel**.
8. Ghi `SOURCE_ACK_SENT`, thực hiện hậu kiểm với business outcome.

```mermaid
sequenceDiagram
    participant DB as Audit DB
    participant S as Parking source channel
    participant R as Replay worker
    participant P as Publisher channel
    participant X as Target exchange
    participant W as Work queue
    R->>DB: Claim APPROVED + audit STARTED
    S-->>R: basic.get / delivery, autoAck=false
    R->>R: Validate eventId/hash/schema/route
    R->>P: basic.publish(mandatory=true)
    P->>X: Publish mới
    X-->>W: Route
    W-->>P: Broker confirms (via channel)
    P-->>R: ACK + không có return
    R->>DB: Audit TARGET_CONFIRMED (commit)
    R->>S: basic.ack(originalTag,false)
    R->>DB: Audit SOURCE_ACK_SENT
```

**Lưu ý:** các mũi tên từ queue tới publisher channel trong sơ đồ là minh họa cho luồng xác nhận broker, không biểu diễn chính xác từng packet AMQP.

### 9.2. `mandatory=true` và publisher confirm giải quyết hai câu hỏi khác nhau

- **`mandatory=true` + `basic.return`:** phát hiện publish không route tới **bất kỳ queue nào** theo semantics broker.
- **Publisher confirm:** cho biết broker đã ACK/NACK publish trên channel.

**Confirm ACK không đồng nghĩa routed đến đúng tất cả queue bạn mong muốn.** Ví dụ exchange topic có binding tới Analytics nhưng Billing binding bị thiếu: message vẫn route tới Analytics; có thể không `basic.return`. Vì vậy approved destination còn cần **kiểm thử topology/binding và consumer group nhận đúng**.

### 9.3. Vì sao không ACK parking trước publish?

```text
Sai:
  basicAck(parkingTag)
  basicPublish(mainExchange, event)
  ... publisher channel mất kết nối
```

Message đã rời parking nhưng publish mới chưa chắc đến target. Đây là lỗi **at-most-once replay do ứng dụng tự tạo**.

### 9.4. Vì sao publish rồi ACK chưa tạo exactly-once?

```text
Publish tới main thành công, broker confirm ACK
    ↓
Worker crash trước khi ACK parking
    ↓
Original parking delivery được requeue/redeliver
    ↓
Worker retry publish cùng event
    ↓
Main work queue có thể nhận hai bản của cùng eventId
```

Vì RabbitMQ publisher confirms và consumer acknowledgements **không tạo transaction nguyên tử cùng PostgreSQL audit**, replay cần **idempotent downstream**. Đừng xử lý sự cố bằng cách tự tạo `eventId` mới ở attempt thứ hai, vì như vậy consumer có thể coi đó là một business event mới.

### 9.5. Thời điểm crash và hành động đúng

| Điểm crash/lỗi | Tình trạng có thể xảy ra | Hành động an toàn |
|---|---|---|
| Trước claim DB | Chưa có attempt | Có thể xét request còn hiệu lực |
| Sau claim, trước lấy parking | Request `IN_PROGRESS`; message còn trong parking | Reconcile/đánh dấu chưa publish trước khi cấp phép lại |
| Sau nhận parking, trước publish | Chưa có publish; delivery sẽ requeue nếu channel đóng | Ghi UNKNOWN nếu chưa chứng minh được trạng thái |
| Sau `basicPublish`, trước confirm | Đích **có thể đã nhận** | Không ACK source; ghi `UNKNOWN` và đối soát |
| Confirm NACK | Broker không xác nhận publish thành công | Không ACK source; retry theo policy sau khi điều tra |
| Mandatory return | Không route tới queue nào | Không ACK source, sửa binding/target |
| Confirm ACK, DB ghi `TARGET_CONFIRMED` thất bại | Đích có thể đã nhận, audit thiếu receipt | Không ACK source; ưu tiên reconciliation, có thể duplicate khi thử lại |
| Sau DB `TARGET_CONFIRMED`, trước ACK parking | Đích đã có publish confirm, parking còn | Không tự coi là DONE; replay lại có thể duplicate |
| Sau gửi ACK parking, trước audit `ACK_SENT` | ACK có thể đã được broker nhận | Hậu kiểm; không sửa audit giả `ACK_SENT` |
| Sau ACK parking, downstream lỗi | Message có thể dead-letter lại ở work queue | Theo dõi business result/DLQ, không coi publish là applied |
| Business DB commit, consumer ACK work mất | Event có thể redeliver | Unique key/idempotency phải chống side effect trùng |

**Từ khóa `UNKNOWN` phải là trạng thái được phép tồn tại.** Khi không thể xác minh một thao tác AMQP đã được broker nhận hay chưa, **không tự suy diễn thành FAILED hoặc SUCCESS** để chạy lại ngay.

### 9.6. Không nhầm các ACK

| ACK | Nơi phát sinh | Xác nhận điều gì? |
|---|---|---|
| Publisher confirm của replay | Broker → publisher channel của replay worker | Lần publish mới đã được broker xử lý theo confirms |
| Consumer `basicAck` của parking | Replay worker → source channel | Message gốc ở parking được xác nhận hoàn tất delivery |
| Consumer `basicAck` của work | Business consumer → work channel | Business consumer xác nhận delivery ở queue đích |
| ACK internal của quorum DLX | Broker nội bộ khi dead-letter từ quorum source | Chặng broker dead-letter được xác nhận, **khác client replay** |

**Replay thủ công bằng client không kế thừa native quorum at-least-once dead-letter strategy**. Đó là một publisher mới của ứng dụng, với ranh giới trách nhiệm riêng.

## 10. Điều tiết tải, canary, thứ tự và chính sách dừng

### 10.1. Canary trước batch

Một phiên replay có 10.000 message không nên publish 10.000 message trong một vòng lặp ngay khi được duyệt. Ví dụ rollout:

```text
Phase 0 — Dry-run:
  kiểm tra toàn bộ manifest (không side effects)

Phase 1 — Canary 5 events:
  1 msg/s, concurrency=1, quan sát business outcomes

Phase 2 — Small batch 100:
  5 msg/s, concurrency=2, đo returns/acks/latency/DLQ

Phase 3 — Remaining eligible:
  tăng dần theo capacity và giới hạn được duyệt

Phase 4 — Reconcile:
  đối soát từng event, xử lý UNKNOWN, đóng request
```

Các con số là **ví dụ**, không phải khuyến nghị chung cho mọi RabbitMQ/DB. Hệ thống thanh toán có thể cần từng event một với xác minh theo orderId.

### 10.2. Replay làm tăng tải thật

Nếu main queue đang nhận 500 event/s từ publisher bình thường và consumer xử lý tối đa 550 event/s, replay thêm 100 event/s có thể khiến backlog tăng:

\[
\Delta backlog \approx 500 + 100 - 550 = 50\ \text{event/giây}
\]

Tốc độ publish replay phải tính trên **headroom còn lại** của consumer/DB/API, không chỉ trên tốc độ RabbitMQ nhận publish. Cần giám sát ready/unacked, p95 DB latency, connection pool, retries, disk/memory alarms và số event lại quay về DLQ.

### 10.3. Thứ tự replay không mặc nhiên là thứ tự nghiệp vụ

Message trong parking có thể được dead-letter theo thứ tự khác với thứ tự xuất hiện trong main queue vì concurrency, retry, TTL và requeue.

```text
Order ord-1:
  seq=3 vào parking trước
  seq=2 vào parking sau

Replay theo thứ tự queue parking:
  seq=3 → seq=2 (sai quan hệ nhân quả)
```

Nếu event có phụ thuộc, cần:

- `aggregateId` và `sequence/version` do nguồn có thẩm quyền cấp.
- Gom theo khóa nghiệp vụ, sắp đúng causal order hoặc buffer gap.
- Không replay seq=3 khi seq=2 chưa được xử lý nếu contract yêu cầu.
- Dùng idempotent versioned updates cho snapshot, nhưng không bỏ các delta không giao hoán.

**Single Active Consumer hoặc prefetch=1 không sửa thứ tự payload đã sai trước khi replay**.

### 10.4. Khi nào tự động pause?

Ví dụ ngưỡng:

- Target return > 0 trong canary.
- Nhiều confirm timeout liên tiếp.
- Business consumer error rate > 2% trong 5 phút.
- Độ trễ DB p95 gấp 3 lần baseline.
- Parking queue nhận lại nhiều event vừa replay.
- Số item `UNKNOWN` vượt mức operator kiểm soát.

Các ngưỡng phải được phê duyệt theo SLO/đặc thù nghiệp vụ. Khi pause, không được xóa audit hoặc tự ACK những message còn ở parking.

## 11. Thiết kế topology cho replay có kiểm soát

Để thực hành an toàn, chia nguồn lỗi và nơi xử lý bình thường:

```mermaid
flowchart LR
    P["Lab publisher"] --> X{"lab.replay.main<br/>direct"}
    X --> W[("lab.replay.work")]
    W --> C["Business consumer"]
    C -->|"Lỗi vĩnh viễn: reject false"| W
    W --> D{"lab.replay.dlx<br/>direct"}
    D --> Q[("lab.replay.parking")]
    Q --> I["Review / approval"]
    I --> R["Replay executor<br/>manual ACK"]
    R -->|"Confirm + return check"| X
    R --> A[("Audit DB")]
    X --> C
```

### 11.1. DLX/parking tách biệt với retry queue tự động

Trong một hệ thống lớn có thể có:

```text
Main exchange → Work queue
                    │
                    ├─ transient failure → Retry delay queues / scheduler
                    │                           │
                    │                           └─ quay lại Work (giới hạn)
                    │
                    └─ permanent / exhausted → Parking DLQ
                                                  │
                                                  └─ manual approved replay
```

Nếu retry TTL được thiết kế Work → Retry → Work, phải xác định max attempts/deadline để tránh vòng lặp vô hạn. **Parking** là nhánh cần quyết định của con người hoặc quy tắc có audit, không phải một queue tự động quay lại work ngay khi hết TTL.

### 11.2. Vấn đề broker dead-letter transfer guarantee

Message đi từ Work tới Parking qua **DLX nội bộ của RabbitMQ**. Với classic source, chuyển nội bộ thường **at-most-once**, có thể mất nếu DLX/target không sẵn sàng. Với **quorum source**, có thể chọn **at-least-once dead lettering** nếu đủ prerequisites như `dead-letter-strategy=at-least-once`, `overflow=reject-publish` và broker hỗ trợ.

Nhưng **replay từ Parking về Work bằng code Java/Spring là một lần publish mới của ứng dụng**, không tự được bảo vệ bởi cơ chế internal DLX. Nó cần **publisher confirms, returns, source manual ACK và idempotency** như phần 9.

### 11.3. Đích phê duyệt phải rõ ở cấp business consumer

Nếu main exchange có binding tới nhiều queue:

```text
Main exchange
  ├─ work.billing
  ├─ work.analytics
  └─ work.notification
```

Replay một event cũ vào main exchange có thể khiến **cả ba consumer groups** nhận lại, kể cả khi chỉ Billing từng thất bại. Đây là một rủi ro tác dụng phụ quan trọng.

Tùy hợp đồng, có thể chọn:

1. Phát lại vào **exchange chuyên dụng** chỉ định tuyến tới Billing work queue.
2. Dùng routing key/replay binding được cấp phép riêng để chỉ tới nhóm cần xử lý.
3. Nếu phải broadcast lại toàn bộ, lấy **phê duyệt của các owner liên quan** và đảm bảo mỗi consumer idempotent.

Không trực tiếp publish vào **default exchange** chỉ vì biết tên queue, trừ khi đội vận hành đã phê duyệt topology đó. Việc phát vào một đích “đúng queue” nhưng bỏ qua cơ chế kiểm soát của service có thể phá routing contract.

## 12. Java Client lab — tạo một message cách ly có nguồn gốc rõ ràng

Lab sử dụng **Java 17+**, dependency:

```xml
<dependencies>
    <dependency>
        <groupId>com.rabbitmq</groupId>
        <artifactId>amqp-client</artifactId>
        <version>5.26.0</version>
    </dependency>
    <dependency>
        <groupId>com.fasterxml.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
        <version>2.18.3</version>
    </dependency>
    <dependency>
        <groupId>org.postgresql</groupId>
        <artifactId>postgresql</artifactId>
        <version>42.7.5</version>
    </dependency>
</dependencies>
```

Các version trên **chỉ là ví dụ pin dependency**, không khẳng định là bản mới nhất hay tương thích với mọi RabbitMQ/Spring stack. Trong dự án thực tế, theo BOM và security patch đã được kiểm thử.

Yêu cầu broker:

- RabbitMQ AMQP 0-9-1 ở `localhost:5672`.
- Vhost `rabbitmq_lab`, user `lab_student` được cấp permission tối thiểu cho `lab.replay.*`.
- Biến môi trường `RABBITMQ_PASSWORD`.
- Source work queue dùng **classic queue** trong lab để topology dễ quan sát.
- Một PostgreSQL riêng cho audit nếu chạy phần executor ở bước tiếp.

**Không chạy lab trên production hoặc xóa/purge queue chứa dữ liệu thật.** Với một queue đã tồn tại khác arguments, redeclare có thể trả `PRECONDITION_FAILED`; dùng tên/vhost lab mới thay vì xóa dữ liệu để sửa.

### 12.1. Class tạo topology, seed, park và preview

Chương trình sau dùng bốn mode:

```text
ReplayTopologyLab setup
ReplayTopologyLab seed
ReplayTopologyLab park
ReplayTopologyLab preview
```

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.HexFormat;
import java.util.Map;
import java.util.concurrent.atomic.AtomicBoolean;

public class ReplayTopologyLab {
    static final String MAIN = "lab.replay.main";
    static final String DLX = "lab.replay.dlx";
    static final String WORK = "lab.replay.work";
    static final String PARKING = "lab.replay.parking";
    static final String EVENT_ID = "evt-order-lab-9001";
    static final ObjectMapper MAPPER = new ObjectMapper();

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: setup|seed|park|preview");
        }
        ConnectionFactory factory = connectionFactory();
        try (Connection conn = factory.newConnection();
             Channel ch = conn.createChannel()) {
            switch (args[0]) {
                case "setup" -> setup(ch);
                case "seed" -> seed(ch);
                case "park" -> park(ch);
                case "preview" -> preview(ch);
                default -> throw new IllegalArgumentException(args[0]);
            }
        }
    }

    static ConnectionFactory connectionFactory() {
        String password = System.getenv("RABBITMQ_PASSWORD");
        if (password == null || password.isBlank()) {
            throw new IllegalStateException("Missing RABBITMQ_PASSWORD");
        }
        ConnectionFactory f = new ConnectionFactory();
        f.setHost("localhost");
        f.setPort(5672);
        f.setVirtualHost("rabbitmq_lab");
        f.setUsername("lab_student");
        f.setPassword(password);
        f.setRequestedHeartbeat(20);
        return f;
    }

    static void setup(Channel ch) throws Exception {
        ch.exchangeDeclare(MAIN, BuiltinExchangeType.DIRECT, true);
        ch.exchangeDeclare(DLX, BuiltinExchangeType.DIRECT, true);

        // Work queue có DLX, parking không có TTL auto-replay.
        ch.queueDeclare(WORK, true, false, false,
                Map.of(
                    "x-queue-type", "classic",
                    "x-dead-letter-exchange", DLX,
                    "x-dead-letter-routing-key", "dead.order"
                ));
        ch.queueDeclare(PARKING, true, false, false, null);

        ch.queueBind(WORK, MAIN, "order.created");
        ch.queueBind(PARKING, DLX, "dead.order");
        System.out.println("Replay lab topology declared");
    }

    static void seed(Channel ch) throws Exception {
        AtomicBoolean returned = new AtomicBoolean(false);
        ch.addReturnListener((code, reason, exchange, key, props, body) -> {
            returned.set(true);
            System.err.println("RETURNED main publish: " + reason);
        });
        ch.confirmSelect();

        String body = """
                {"eventId":"evt-order-lab-9001",
                 "orderId":"ord-lab-9001",
                 "schemaVersion":1,
                 "eventType":"order.created.v1"}
                """;
        byte[] bytes = body.getBytes(StandardCharsets.UTF_8);
        AMQP.BasicProperties props =
                new AMQP.BasicProperties.Builder()
                        .messageId(EVENT_ID)
                        .contentType("application/json")
                        .contentEncoding("utf-8")
                        .deliveryMode(2)
                        .build();

        ch.basicPublish(MAIN, "order.created", true, props, bytes);
        ch.waitForConfirmsOrDie(10_000);
        if (returned.get()) {
            throw new IllegalStateException("Seed was not routed");
        }
        System.out.println("Seed event=" + EVENT_ID);
        System.out.println("Expected SHA256=" + sha256(bytes));
    }

    static void park(Channel ch) throws Exception {
        GetResponse delivery = ch.basicGet(WORK, false);
        if (delivery == null) {
            System.out.println("No ready work message");
            return;
        }
        long tag = delivery.getEnvelope().getDeliveryTag();
        String id = delivery.getProps().getMessageId();
        if (!EVENT_ID.equals(id)) {
            ch.basicNack(tag, false, true);
            throw new IllegalStateException(
                    "Unexpected event on work queue: " + id);
        }

        // Mô phỏng consumer cũ không xử lý được schema;
        // message bị broker dead-letter tới parking queue.
        ch.basicReject(tag, false);
        System.out.println("Parked event=" + id);
    }

    static void preview(Channel ch) throws Exception {
        GetResponse delivery = ch.basicGet(PARKING, false);
        if (delivery == null) {
            System.out.println("Parking queue empty");
            return;
        }
        long tag = delivery.getEnvelope().getDeliveryTag();
        try {
            byte[] body = delivery.getBody();
            JsonNode json = MAPPER.readTree(body);
            System.out.println(
                    "eventId=" + delivery.getProps().getMessageId());
            System.out.println(
                    "bodySha256=" + sha256(body));
            System.out.println(
                    "schemaVersion=" + json.path("schemaVersion"));
            Map<String, Object> headers =
                    delivery.getProps().getHeaders();
            System.out.println("x-death=" +
                    (headers == null ? null : headers.get("x-death")));
        } finally {
            // Lab: giữ message trong parking, nhưng NACK/requeue vẫn là
            // một thao tác delivery, không dùng để scan liên tục.
            ch.basicNack(tag, false, true);
        }
    }

    static String sha256(byte[] body) throws Exception {
        return HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(body));
    }
}
```

### 12.2. Chạy lab theo thứ tự

1. `ReplayTopologyLab setup` — tạo DLX, source work queue, parking queue và bindings.
2. `ReplayTopologyLab seed` — gửi **một** event có định danh ổn định, in SHA-256.
3. `ReplayTopologyLab park` — consumer mô phỏng lỗi và reject `requeue=false`.
4. `ReplayTopologyLab preview` — đọc event ID, hash, schema và `x-death`, rồi đưa lại parking.
5. Kiểm tra business DB/môi trường đã sửa, lập **request approval** với chính event ID và SHA-256 đó.
6. Chỉ sau khi có approval hợp lệ, chạy **executor** ở phần tiếp.

**Không chạy `seed` nhiều lần mà không giải quyết message cũ.** Nếu work/parking queue đã có dữ liệu, `park`/`preview` chỉ lấy message tiếp theo; chúng không có API SQL SELECT theo message ID.

### 12.3. Quan sát topology bằng RabbitMQ CLI

Với container broker tên `rabbitmq-lab`:

```powershell
docker exec rabbitmq-lab rabbitmqctl list_exchanges -p rabbitmq_lab name type durable
docker exec rabbitmq-lab rabbitmqctl list_bindings -p rabbitmq_lab source_name destination_name routing_key
docker exec rabbitmq-lab rabbitmqctl list_queues -p rabbitmq_lab name type consumers messages_ready messages_unacknowledged
```

Đây là kiểm tra broker, **chưa phải audit nghiệp vụ**. Không dùng riêng `messages_ready=0` để khẳng định yêu cầu replay đã được giải quyết.

## 13. Java Client — phát lại một message đã phê duyệt, có audit PostgreSQL

Phần này triển khai một **executor một message/một request** để cố ý giảm bề mặt rủi ro:

- Không tự quét mọi message trong parking.
- Không nhận approval qua đối số `--force`.
- Không cho executor tự chọn exchange/routing key ngoài **DB request + allowlist**.
- Mỗi request có trạng thái, attempt count, actor và SHA-256.
- Chỉ ACK original delivery **sau confirm ACK + không returned + DB đã ghi `TARGET_CONFIRMED`**.
- Khi xảy ra timeout/kết quả chưa rõ, **không tự publish lại ngay**.

### 13.1. Chuẩn bị một request thực sự được duyệt

Sau khi chạy `ReplayTopologyLab preview`, một nhân sự có quyền review có thể tạo request tương ứng trong database lab. Dưới đây là **SQL mẫu dùng biến thay thế** (không copy chạy nguyên xi khi chưa có SHA đúng):

```sql
-- Chạy qua công cụ SQL hỗ trợ named parameters,
-- hoặc thay :hash_tu_preview bằng digest SHA-256 thật.
INSERT INTO replay_requests (
    request_id, source_vhost, source_queue, event_id,
    expected_sha256, target_exchange, target_routing_key,
    status, requested_by, approved_by, approved_at,
    expires_at, max_attempts
) VALUES (
    '9439c28b-4d5e-4300-9f82-38888b35505e',
    'rabbitmq_lab', 'lab.replay.parking',
    'evt-order-lab-9001',
    :hash_tu_preview,
    'lab.replay.main', 'order.created',
    'APPROVED',
    'billing-operator',
    'billing-reviewer',
    now(),
    now() + interval '1 hour',
    2
);
```

Trong production, `approved_by` phải được ghi bởi **dịch vụ phê duyệt có xác thực**, không do bất kỳ executor nào tự điền; nên có separation of duties và audit event `APPROVED`. SQL trên chỉ thiết lập dữ liệu thử nghiệm đã qua review thủ công.

**Điều kiện trước khi chạy:** target `lab.replay.work` có consumer đã sửa hoặc có thể chờ message an toàn; các queue từ lab trước chỉ chứa event thử nghiệm; không có worker khác đang phát lại cùng request.

### 13.2. Executor có kiểm tra quyền và audit

Biến môi trường: `RABBITMQ_PASSWORD`, `REPLAY_DB_URL` (ví dụ `jdbc:postgresql://localhost:5432/replay_lab`), `REPLAY_DB_USER`, `REPLAY_DB_PASSWORD`. Sử dụng driver PostgreSQL JDBC và Jackson đã nêu ở phần 12.

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.Timestamp;
import java.time.Instant;
import java.util.HashMap;
import java.util.HexFormat;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicBoolean;

public class ReplayApprovedOnce {
    private static final ObjectMapper MAPPER = new ObjectMapper();
    private static final String ALLOWED_SOURCE = "lab.replay.parking";
    private static final String ALLOWED_EXCHANGE = "lab.replay.main";
    private static final String ALLOWED_KEY = "order.created";

    record Approval(
            UUID requestId, String sourceQueue, String eventId,
            String sha256, String exchange, String routingKey,
            int attemptNo) {}

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: ReplayApprovedOnce <approved-request-uuid>");
        }
        UUID requestId = UUID.fromString(args[0]);
        UUID attemptId = UUID.randomUUID();

        String url = required("REPLAY_DB_URL");
        String user = required("REPLAY_DB_USER");
        String pass = required("REPLAY_DB_PASSWORD");

        try (java.sql.Connection db =
                     DriverManager.getConnection(url, user, pass)) {
            Approval approval = claim(db, requestId, attemptId);

            ConnectionFactory factory =
                    ReplayTopologyLab.connectionFactory();
            try (com.rabbitmq.client.Connection mq =
                         factory.newConnection();
                 Channel source = mq.createChannel();
                 Channel publisher = mq.createChannel()) {
                execute(db, approval, attemptId, source, publisher);
            }
        }
    }

    static String required(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing " + key);
        }
        return value;
    }

    static Approval claim(
            java.sql.Connection db, UUID id, UUID attemptId)
            throws Exception {
        db.setAutoCommit(false);
        try {
            String sql = """
                SELECT source_vhost, source_queue, event_id,
                       expected_sha256, target_exchange, target_routing_key,
                       status, expires_at, attempts_used, max_attempts,
                       approved_by
                FROM replay_requests WHERE request_id = ? FOR UPDATE
                """;
            try (PreparedStatement ps = db.prepareStatement(sql)) {
                ps.setObject(1, id);
                try (ResultSet rs = ps.executeQuery()) {
                    if (!rs.next()) {
                        throw new IllegalStateException(
                                "Unknown replay request");
                    }
                    String status = rs.getString("status");
                    Timestamp expiry = rs.getTimestamp("expires_at");
                    int used = rs.getInt("attempts_used");
                    int max = rs.getInt("max_attempts");

                    if (!"APPROVED".equals(status)
                            || expiry == null
                            || !expiry.toInstant().isAfter(Instant.now())
                            || used >= max
                            || rs.getString("approved_by") == null) {
                        throw new IllegalStateException(
                                "Request not currently approved");
                    }

                    String vhost = rs.getString("source_vhost");
                    String queue = rs.getString("source_queue");
                    String exchange = rs.getString("target_exchange");
                    String key = rs.getString("target_routing_key");
                    if (!"rabbitmq_lab".equals(vhost)
                            || !ALLOWED_SOURCE.equals(queue)
                            || !ALLOWED_EXCHANGE.equals(exchange)
                            || !ALLOWED_KEY.equals(key)) {
                        throw new IllegalStateException(
                                "Destination/source outside allowlist");
                    }

                    Approval approved = new Approval(
                            id, queue, rs.getString("event_id"),
                            rs.getString("expected_sha256"),
                            exchange, key, used + 1);

                    try (PreparedStatement up = db.prepareStatement("""
                        UPDATE replay_requests
                        SET status='IN_PROGRESS',
                            attempts_used=attempts_used+1,
                            updated_at=now()
                        WHERE request_id=?
                        """)) {
                        up.setObject(1, id);
                        up.executeUpdate();
                    }
                    try (PreparedStatement ins = db.prepareStatement("""
                        INSERT INTO replay_attempts(
                            attempt_id,request_id,attempt_number,event_id,outcome)
                        VALUES (?,?,?,?,'STARTED')
                        """)) {
                        ins.setObject(1, attemptId);
                        ins.setObject(2, id);
                        ins.setInt(3, approved.attemptNo());
                        ins.setString(4, approved.eventId());
                        ins.executeUpdate();
                    }
                    appendAudit(db, approved, attemptId, "CLAIMED");
                    db.commit();
                    return approved;
                }
            }
        } catch (Exception error) {
            db.rollback();
            throw error;
        } finally {
            db.setAutoCommit(true);
        }
    }

    static void execute(
            java.sql.Connection db, Approval approval, UUID attemptId,
            Channel source, Channel publisher) throws Exception {
        GetResponse original =
                source.basicGet(approval.sourceQueue(), false);
        if (original == null) {
            updateOutcome(db, approval, attemptId,
                    "NEEDS_REVIEW", "BLOCKED", "PARKING_EMPTY");
            return;
        }

        long tag = original.getEnvelope().getDeliveryTag();
        boolean ackAttempted = false;
        boolean nackAttempted = false;
        boolean targetConfirmedDurably = false;
        try {
            try {
                validate(approval, original);
            } catch (Exception invalidPayload) {
                updateOutcome(db, approval, attemptId,
                        "NEEDS_REVIEW", "BLOCKED", "VALIDATION_FAILED");
                nackAttempted = true;
                source.basicNack(tag, false, true);
                return;
            }
            AtomicBoolean returned = new AtomicBoolean(false);
            publisher.addReturnListener(
                    (code, reason, exchange, routingKey, props, body) -> {
                        returned.set(true);
                        System.err.println(
                                "TARGET_RETURNED key=" + routingKey);
                    });
            publisher.confirmSelect();

            Map<String, Object> headers = new HashMap<>();
            headers.put(
                    "app-replay-request-id",
                    approval.requestId().toString());
            headers.put("app-replay-attempt", approval.attemptNo());
            headers.put("app-original-queue", approval.sourceQueue());

            AMQP.BasicProperties safeProps =
                    new AMQP.BasicProperties.Builder()
                            .messageId(approval.eventId())
                            .contentType("application/json")
                            .contentEncoding("utf-8")
                            .deliveryMode(2)
                            .headers(headers)
                            .build();

            appendAuditCommitted(
                    db, approval, attemptId, "PUBLISH_SENT");
            publisher.basicPublish(
                    approval.exchange(),
                    approval.routingKey(),
                    true, safeProps, original.getBody());

            publisher.waitForConfirmsOrDie(10_000);
            if (returned.get()) {
                updateOutcome(db, approval, attemptId,
                        "NEEDS_REVIEW", "RETURNED", "TARGET_RETURNED");
                // Không ACK original; giữ trong parking.
                nackAttempted = true;
                source.basicNack(tag, false, true);
                return;
            }

            // Quan trọng: LƯU BỀN VỮNG target confirmed TRƯỚC
            // khi gửi ACK parking; nếu DB fail thì không ACK.
            updateOutcome(db, approval, attemptId,
                    "TARGET_CONFIRMED", "CONFIRMED", "TARGET_CONFIRMED");
            targetConfirmedDurably = true;

            ackAttempted = true;
            source.basicAck(tag, false);
            updateOutcome(db, approval, attemptId,
                    "ACK_SENT", "ACK_SENT", "SOURCE_ACK_SENT");
            System.out.println(
                    "Replay sent and audited; reconciliation still required");
        } catch (Exception error) {
            if (!ackAttempted && !nackAttempted && source.isOpen()) {
                try {
                    source.basicNack(tag, false, true);
                } catch (Exception nackFailure) {
                    error.addSuppressed(nackFailure);
                }
            }
            // Timeout/connection loss có thể xảy ra sau khi target nhận.
            // Giữ audit history CONFIRMED nếu đã có; chỉ đánh dấu
            // state hiện tại UNKNOWN để operator đối soát.
            try {
                updateOutcome(db, approval, attemptId,
                        "UNKNOWN", "UNKNOWN",
                        targetConfirmedDurably
                            ? "SOURCE_ACK_OUTCOME_UNKNOWN"
                            : "PUBLISH_OUTCOME_UNKNOWN");
            } catch (Exception auditFailure) {
                error.addSuppressed(auditFailure);
            }
            throw error;
        }
    }

    static void validate(Approval approval, GetResponse source)
            throws Exception {
        byte[] body = source.getBody();
        if (body.length == 0 || body.length > 64 * 1024) {
            throw new IllegalArgumentException("Body size not approved");
        }
        if (!"application/json".equals(
                source.getProps().getContentType())) {
            throw new IllegalArgumentException("Content type mismatch");
        }
        if (!approval.eventId().equals(
                source.getProps().getMessageId())) {
            throw new IllegalArgumentException("Unexpected event ID");
        }

        String actualSha = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(body));
        if (!actualSha.equalsIgnoreCase(approval.sha256())) {
            throw new IllegalArgumentException("Payload SHA-256 mismatch");
        }

        JsonNode json = MAPPER.readTree(body);
        if (json == null || !json.isObject()
                || !json.path("eventId").isTextual()
                || !approval.eventId().equals(
                        json.path("eventId").asText())
                || !json.path("orderId").isTextual()
                || json.path("orderId").asText().isBlank()
                || !json.path("schemaVersion").isIntegralNumber()
                || !json.path("schemaVersion").canConvertToInt()
                || json.path("schemaVersion").intValue() != 1) {
            throw new IllegalArgumentException("Invalid event contract");
        }
    }

    static void appendAudit(
            java.sql.Connection db, Approval a, UUID attemptId, String action)
            throws Exception {
        try (PreparedStatement ps = db.prepareStatement("""
            INSERT INTO replay_audit_events(
                request_id,attempt_id,event_id,actor,action,payload_sha256)
            VALUES (?,?,?,'replay-executor',?,?)
            """)) {
            ps.setObject(1, a.requestId());
            ps.setObject(2, attemptId);
            ps.setString(3, a.eventId());
            ps.setString(4, action);
            ps.setString(5, a.sha256());
            ps.executeUpdate();
        }
    }

    static void appendAuditCommitted(
            java.sql.Connection db, Approval a, UUID attemptId, String action)
            throws Exception {
        appendAudit(db, a, attemptId, action);
        // JDBC autocommit=true sau claim; INSERT bền vững
        // trước basicPublish.
    }

    static void updateOutcome(
            java.sql.Connection db, Approval a, UUID attemptId,
            String requestState, String attemptState, String action)
            throws Exception {
        db.setAutoCommit(false);
        try {
            try (PreparedStatement ps = db.prepareStatement("""
                UPDATE replay_requests
                SET status=?, updated_at=now()
                WHERE request_id=?
                """)) {
                ps.setString(1, requestState);
                ps.setObject(2, a.requestId());
                ps.executeUpdate();
            }
            try (PreparedStatement ps = db.prepareStatement("""
                UPDATE replay_attempts
                SET outcome=?,
                    target_confirmed_at =
                      CASE WHEN ? = 'CONFIRMED'
                        THEN now() ELSE target_confirmed_at END,
                    source_ack_sent_at =
                      CASE WHEN ? = 'ACK_SENT'
                        THEN now() ELSE source_ack_sent_at END,
                    finished_at =
                      CASE WHEN ? IN ('ACK_SENT','UNKNOWN','BLOCKED','RETURNED')
                        THEN now() ELSE finished_at END
                WHERE attempt_id=?
                """)) {
                ps.setString(1, attemptState);
                ps.setString(2, attemptState);
                ps.setString(3, attemptState);
                ps.setString(4, attemptState);
                ps.setObject(5, attemptId);
                ps.executeUpdate();
            }
            appendAudit(db, a, attemptId, action);
            db.commit();
        } catch (Exception error) {
            db.rollback();
            throw error;
        } finally {
            db.setAutoCommit(true);
        }
    }
}
```

### 13.3. Bài toán gì chương trình này giải quyết?

1. Chỉ xử lý **một approved request** nằm trong DB, không chạy “consume tất cả DLQ”.
2. `SELECT ... FOR UPDATE` và chuyển `APPROVED→IN_PROGRESS` trong transaction để tránh **hai executor claim cùng request**.
3. Xác minh source vhost/queue, eventId, SHA-256, content type, schema và đích allowlist.
4. Tạo AMQP properties mới, giữ event ID gốc, chỉ thêm allowlisted replay headers.
5. Publish trên **publisher channel riêng**, sử dụng confirm mode và mandatory return callback.
6. Ghi `TARGET_CONFIRMED` bền vững **trước khi ACK parking**, giữ audit history khi ACK outcome chưa rõ.
7. Không tự retry khi còn `UNKNOWN`; operator cần reconciliation và một approval mới nếu cần.

### 13.4. Những giới hạn phải hiểu trước khi dùng production

Đây là **mã hướng dẫn cho một event/attempt**, chưa phải một dịch vụ replay được kiểm chứng production:

- Không hỗ trợ chọn message bất kỳ trong parking đông người dùng; `basicGet` chỉ lấy message ready tiếp theo. Nếu event ID không khớp, chương trình NACK/requeue và **dừng**, không tự scan vòng lặp.
- Chưa triển khai authentication/authorization cho reviewer UI, so khớp approval signatures hoặc RBAC database.
- Chưa có distributed lease, supervisor reconcile `IN_PROGRESS` sau worker crash, hay batch manifests.
- Callback return được dùng với **một publish trên publisher channel riêng**; khi phát hàng nghìn concurrent messages cần correlation theo publish sequence/request và kiểm thử race.
- Nếu confirm ACK được broker gửi nhưng bị mất trên đường, timeout vẫn là `UNKNOWN`; không thể biến thành khẳng định publish thất bại.
- Nếu `basicAck` đã gửi nhưng việc ghi audit sau ACK thất bại, **TARGET_CONFIRMED** trước đó vẫn còn và operator phải đối soát.
- Error category trong code được rút gọn thành `UNKNOWN` khi exception ngoài nhánh mandatory return; production nên phân biệt `BLOCKED_VALIDATION`, `BROKER_NACK`, `DB_ERROR`, `CONNECTION_LOSS` và `TIMEOUT` mà không làm mất bằng chứng.
- Nếu queue có TTL/overflow/policy làm message biến mất trong lúc chờ approval, executor sẽ không tự có quyền khôi phục; cần backup/quarantine index.
- Nên dùng connection pooling và structured logs/metrics sau khi đã chốt semantics; **không tối ưu throughput trước khi sửa safety**.

## 14. Spring AMQP — chứng minh nghiệp vụ nhận replay và chống trùng

Mục tiêu của consumer Spring dưới đây **không phải** thay thế executor có phê duyệt ở phần 13. Nó đóng vai **Billing Service đã được sửa**, nhận message replay qua `lab.replay.work`, kiểm tra business state, commit DB và ACK theo đúng delivery.

Nếu đặt `@RabbitListener` trực tiếp trên parking queue chỉ để in log, listener `AUTO` có thể **ACK/xóa message cách ly** sau khi method trả về. Vì vậy **không gắn một consumer tự động như vậy lên parking trong lab này**.

### 14.1. Spring Boot dependencies và cấu hình

Một dự án Spring Boot cần `spring-boot-starter-amqp`, `spring-boot-starter-jdbc`, PostgreSQL JDBC driver và Jackson (Spring Boot thường tự cấu hình ObjectMapper khi có starter phù hợp).

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: rabbitmq_lab
    username: lab_student
    password: ${RABBITMQ_PASSWORD}
    listener:
      simple:
        prefetch: 4
        concurrency: 1
        max-concurrency: 1
  datasource:
    url: ${REPLAY_DB_URL}
    username: ${REPLAY_DB_USER}
    password: ${REPLAY_DB_PASSWORD}
```

**Phân biệt:** `prefetch=4` chỉ quyết định số delivery unacked tối đa mỗi consumer theo RabbitMQ semantics thông thường. Nó **không phải replay rate limit**; executor phải giới hạn publish riêng.

### 14.2. Listener container MANUAL tường minh

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ReplayBusinessConsumerConfig {
    @Bean
    SimpleRabbitListenerContainerFactory businessManualFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        factory.setPrefetchCount(4);
        factory.setConcurrentConsumers(1);
        factory.setMaxConcurrentConsumers(1);
        return factory;
    }
}
```

Spring `AcknowledgeMode.MANUAL` yêu cầu listener tự ACK/NACK. Spring `AcknowledgeMode.AUTO` nghĩa container ACK sau khi listener thành công theo chính sách, **khác** AMQP `autoAck=true`.

### 14.3. Unique constraints cho nghiệp vụ Billing

```sql
CREATE TABLE IF NOT EXISTS billing_processed_events (
    consumer_group TEXT NOT NULL,
    event_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_group, event_id)
);

CREATE TABLE IF NOT EXISTS billing_order_receipts (
    order_id TEXT PRIMARY KEY,
    created_from_event_id TEXT NOT NULL UNIQUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

Hai unique constraints có mục đích khác nhau:

- `(consumer_group,event_id)` chống xử lý lại **cùng event** sau lost ACK/publisher replay duplicate.
- `order_id` ngăn hai events khác nhau tạo **hai receipts** cho cùng đơn nếu nghiệp vụ chỉ cho phép một.

Nếu một order hợp lệ có nhiều hóa đơn, phải thiết kế lại business key theo `invoiceId`/cụm nghiệp vụ thay vì dùng unique `order_id` như ví dụ.

### 14.4. Transaction service

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

record OrderCreatedEvent(String eventId, String orderId, int schemaVersion) {}

@Service
class BillingReplayService {
    private final JdbcTemplate jdbc;

    BillingReplayService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public String process(OrderCreatedEvent event) {
        int inserted = jdbc.update(
                """
                INSERT INTO billing_processed_events
                    (consumer_group, event_id, order_id)
                VALUES ('billing', ?, ?)
                ON CONFLICT (consumer_group, event_id) DO NOTHING
                """,
                event.eventId(), event.orderId());

        if (inserted == 0) {
            return "DUPLICATE";
        }

        jdbc.update(
                """
                INSERT INTO billing_order_receipts
                    (order_id, created_from_event_id)
                VALUES (?, ?)
                """, event.orderId(), event.eventId());

        // Cả dấu processed và receipt thuộc một DB transaction.
        // Nếu INSERT receipt lỗi, transaction rollback toàn bộ.
        return "APPLIED";
    }
}
```

Nếu nghiệp vụ thực tế gọi payment API/email bên ngoài DB, `@Transactional` của PostgreSQL **không bao bọc** tác dụng phụ ngoài hệ thống. Cần idempotency key của API, transactional outbox hoặc saga/compensation tương ứng.

### 14.5. Listener nhận và xử lý message replay

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.dao.DataAccessException;
import org.springframework.stereotype.Component;

@Component
class BillingReplayListener {
    private final ObjectMapper mapper;
    private final BillingReplayService service;

    BillingReplayListener(
            ObjectMapper mapper, BillingReplayService service) {
        this.mapper = mapper;
        this.service = service;
    }

    @RabbitListener(
            queues = "lab.replay.work",
            containerFactory = "businessManualFactory")
    public void consume(Message message, Channel channel) throws Exception {
        long deliveryTag =
                message.getMessageProperties().getDeliveryTag();
        OrderCreatedEvent event;
        try {
            event = parseAndValidate(message);
        } catch (IllegalArgumentException invalid) {
            // Lỗi contract cố định: work queue có DLX -> parking.
            channel.basicReject(deliveryTag, false);
            return;
        }

        try {
            String outcome = service.process(event);
            // Audit/reconciliation có thể đối chiếu business DB,
            // không tự coi header replay là bằng chứng hoàn tất.
            System.out.printf(
                    "Billing %s event=%s order=%s%n",
                    outcome, event.eventId(), event.orderId());
        } catch (DataAccessException dbFailure) {
            // Demo: park để điều tra khi DB failure.
            // Production: delayed retry hữu hạn/backoff nếu transient.
            channel.basicReject(deliveryTag, false);
            return;
        }

        // Transaction đã commit hoặc là duplicate đã xử lý:
        channel.basicAck(deliveryTag, false);
    }

    private OrderCreatedEvent parseAndValidate(Message message) {
        if (!"application/json".equals(
                message.getMessageProperties().getContentType())) {
            throw new IllegalArgumentException("Expected JSON");
        }
        byte[] body = message.getBody();
        if (body.length == 0 || body.length > 64 * 1024) {
            throw new IllegalArgumentException("Invalid body size");
        }

        JsonNode root;
        try {
            root = mapper.readTree(body);
        } catch (JsonProcessingException parseError) {
            throw new IllegalArgumentException(
                    "Malformed JSON", parseError);
        }
        if (root == null || !root.isObject()
                || !root.path("eventId").isTextual()
                || root.path("eventId").asText().isBlank()
                || !root.path("orderId").isTextual()
                || root.path("orderId").asText().isBlank()
                || !root.path("schemaVersion").isIntegralNumber()
                || !root.path("schemaVersion").canConvertToInt()
                || root.path("schemaVersion").intValue() != 1) {
            throw new IllegalArgumentException("Invalid event schema");
        }

        String eventId = root.path("eventId").asText();
        String messageId =
                message.getMessageProperties().getMessageId();
        if (!eventId.equals(messageId)) {
            throw new IllegalArgumentException(
                    "Message ID/body event ID mismatch");
        }

        return new OrderCreatedEvent(
                eventId,
                root.path("orderId").asText(),
                root.path("schemaVersion").intValue());
    }
}
```

**Ý nghĩa của code:**

1. Lần nhận đầu có thể trả về `APPLIED` và commit receipt.
2. Bản replay duplicate có cùng `eventId` sẽ trả `DUPLICATE` và ACK mà không thêm receipt.
3. Nếu event khác ID nhưng cùng `orderId` cố tạo receipt thứ hai, unique `order_id` sẽ báo conflict để operator điều tra.
4. Message schema lỗi vẫn có thể bị đưa lại parking; nếu tỷ lệ re-park tăng sau canary, replay runner cần **pause** chứ không lặp vô hạn.
5. Header `app-replay-request-id` là thông tin tracing, **không phải quyền bypass validation** của Billing.

### 14.6. Đối soát kết quả từ DB

Khi có request đã có `TARGET_CONFIRMED`, kiểm tra:

```sql
SELECT event_id, order_id, processed_at
FROM billing_processed_events
WHERE consumer_group = 'billing'
  AND event_id = 'evt-order-lab-9001';

SELECT order_id, created_from_event_id, created_at
FROM billing_order_receipts
WHERE order_id = 'ord-lab-9001';
```

Nếu cả hai rows hiện diện và đúng business contract, operator có thêm bằng chứng **consumer đã commit trong DB**. Nếu không thấy, có thể event chưa được deliver, chưa đến lượt xử lý, đã DLX lại, hoặc lỗi downstream — cần tra logs, work queue/parking và trace ID.

**Không lấy `messages_ready=0` ở work queue làm bằng chứng duy nhất của business success.**

## 15. Reconciliation: xử lý trạng thái `UNKNOWN` mà không tạo retry storm

### 15.1. Các bằng chứng nên đối chiếu

1. Audit `CLAIMED/PUBLISH_SENT` của request và attempt.
2. Publisher confirms/returns đã ghi được, tương quan `attemptId`.
3. Parking source còn giữ event hay đã được ACK?
4. Main/work queue có message cùng `eventId`/body hash không? Lưu ý không có API SELECT theo ID trên RabbitMQ queue.
5. Business DB đã có row processed `eventId` hoặc business outcome chưa?
6. Downstream DLQ có nhận lại event không? `x-death` reason gì?
7. Có publisher/job khác xử lý cùng ID trong cùng khoảng thời gian không?

### 15.2. Ví dụ điều tra publish timeout

```text
Audit:
  CLAIMED R/A1
  PUBLISH_SENT R/A1
  Không có TARGET_CONFIRMED

RabbitMQ:
  Parking vẫn có event E

Billing DB:
  Đã tồn tại processed_event E
```

Đây là dấu hiệu event **có thể đã tới Billing và được xử lý**, dù executor chưa nhận confirm. **Không tự publish E lần nữa** trước khi đối soát và xác định tác dụng phụ idempotent. Có thể đánh dấu request `RECONCILED` với action “không cần replay thêm vì business đã thành công”, nhưng cần bằng chứng và approver phù hợp.

### 15.3. Ví dụ sau confirm nhưng parking vẫn có message

```text
Audit: TARGET_CONFIRMED + SOURCE_ACK_OUTCOME_UNKNOWN
Parking: event E vẫn còn
Business DB: E đã được xử lý
```

Có thể source ACK chưa tới broker. Ở lần kiểm tra sau, **không cần publish lại chỉ để dọn parking**. Sau khi đối soát đúng event ID/hash và business outcome, operator có thể dùng một **quy trình dọn/ACK riêng được duyệt**, ghi `RESOLVED_WITHOUT_REPUBLISH` và không làm mất chứng cứ.

Quy trình dọn cũng cần kiểm tra **đúng message**; không dùng `purge` xóa toàn queue để giải quyết một event.

### 15.4. Nếu business chưa xử lý, có được replay lại không?

Không tự động. Cần:

- Xác minh reason của lần publish trước (return, NACK, timeout hay target confirm).
- Xác minh còn approval, attempt budget, target route, schema, payload hash.
- Kiểm tra liệu message có thể đang ở work queue chờ xử lý.
- Duyệt lại request/attempt khi status `UNKNOWN` và ghi lý do quyết định.
- Đảm bảo downstream idempotency để chấp nhận trường hợp phát trùng.

**Reconciliation là một bước nghiệp vụ/audit**, không phải một vòng `while(!success) basicPublish(...)`.

### 15.5. Bằng chứng về ACK nguồn có giới hạn

Khi client gọi `source.basicAck(tag,false)`, RabbitMQ không phát một confirm packet riêng cho consumer ACK. Vì vậy trạng thái `SOURCE_ACK_SENT` chỉ là bằng chứng **client gửi ACK**. Khi connection đứt đúng lúc đó, trạng thái broker có thể khác.

Để đóng request:

1. Kiểm tra nguồn có tiếp tục redeliver cùng event hay không.
2. Kiểm tra business processed state.
3. Kiểm tra DLQ/parking dư thừa.
4. Ghi `RECONCILED` với người xác nhận, thời gian và bằng chứng.

Không có một bước nào tự bảo đảm exactly-once ở mọi hệ thống.

## 16. Runbook vận hành replay từ queue cách ly

Đây là trình tự đề xuất cho một incident có message quan trọng. Nó phải được điều chỉnh theo quyền, môi trường, mức độ tác động và SLO của tổ chức.

### 16.1. Trước khi được phép replay

- [ ] Xác định **owner nghiệp vụ** và mức độ quan trọng của event.
- [ ] Xác nhận producer, target exchange, bindings, queue, vhost, consumer group chính xác.
- [ ] Thu thập manifest: event ID, body fingerprint, schema version, error reason, parked time, business key, số lượng.
- [ ] Đối soát những event **đã xử lý thành công** hoặc đã có thao tác bù/compensation.
- [ ] Xác định nguyên nhân gốc đã được sửa: schema compatibility, database/API health, credentials, timeout hay business data.
- [ ] Kiểm tra không còn deployment cũ vẫn reject cùng event.
- [ ] Phân loại event cần **transform**, cần **manual repair** hoặc **không cần replay**.
- [ ] Đánh giá yêu cầu **thứ tự theo aggregate** và ảnh hưởng tới consumer groups khác khi publish lại.
- [ ] Reviewer ký duyệt phạm vi, target allowlist, thời hạn, max attempts và batch size.
- [ ] Chạy dry-run không side effect; lưu output manifest/report có kiểm soát.

### 16.2. Khi replay bắt đầu

- [ ] Chạy **canary nhỏ** trước khi mở batch.
- [ ] Thực thi với principal ít quyền nhất và request ID đã duyệt.
- [ ] Limit publish rate, concurrency và số messages in flight.
- [ ] Mỗi item ghi `CLAIMED` và attempt ID trước publish.
- [ ] Không copy bừa `x-death`/TTL/headers từ message cách ly.
- [ ] Chỉ publish qua **target exchange/routing key** đã duyệt.
- [ ] Chờ confirms; kiểm tra `mandatory` returns và target binding assumptions.
- [ ] Ghi `TARGET_CONFIRMED` trước khi ACK original parking.
- [ ] ACK đúng delivery tag trên source channel, không dùng `multiple=true` tùy tiện.
- [ ] Ghi `SOURCE_ACK_SENT` và correlation tới business outcome.
- [ ] Pause ngay khi return, unknown, schema mismatch, error rate hoặc downstream overload vượt chính sách.

### 16.3. Sau khi replay

- [ ] Đối chiếu `eventId` ở audit ledger, business DB và queue trạng thái hiện tại.
- [ ] Kiểm tra duplicate/compensated events, số event lại quay về parking.
- [ ] Xử lý `UNKNOWN` theo quy trình review; không tự publish lại hàng loạt.
- [ ] Ghi kết quả từng item: `APPLIED`, `DUPLICATE_RESOLVED`, `BLOCKED` hoặc `NEEDS_REVIEW`.
- [ ] Đóng request `RECONCILED` với owner/approval và bằng chứng.
- [ ] Đưa lỗi schema/validation/retry đầu nguồn thành action items để giảm DLQ phát sinh lần sau.
- [ ] Giữ audit/manifest theo retention, xóa dữ liệu nhạy cảm theo quy định.

### 16.4. Kế hoạch pause khác rollback

**Pause** nghĩa ngừng phát thêm event. Nó **không undo** các message đã được broker confirm, và không đảo ngược DB transaction đã commit. Nếu replay gây tác dụng phụ sai:

1. Dừng thêm publish.
2. Xác định chính xác các event và operations đã apply.
3. Dùng **compensation** theo hợp đồng (ví dụ sự kiện hủy yêu cầu mới) nếu nghiệp vụ cho phép.
4. Không “xóa message khỏi main queue” để giả vờ giao dịch đã bị thu hồi.
5. Lưu incident/change/audit và người phê duyệt compensation.

Với payment/invoice, compensation có thể cần quy trình kế toán/chứng từ riêng; **không tự ý đảo tiền chỉ bằng publish một event không được phê duyệt**.

### 16.5. Không dựa vào lệnh `purge` để dọn parking

`purge` loại **mọi message ready** trong queue, không chọn theo ID và có thể phá chứng cứ đang điều tra. Ngay cả khi replay batch đã hoàn tất phần lớn, có thể còn event:

- Chưa được duyệt.
- Đang `UNKNOWN`.
- Cần manual repair.
- Đã được xử lý nhưng chưa đối soát.

Việc “parking có ít message còn lại” không phải lý do an toàn để purge. Dọn từng message phải có **định danh và trạng thái audit tương ứng**.

## 17. Phân quyền, an toàn dữ liệu và chống lạm dụng replay

### 17.1. Phân quyền tối thiểu trên RabbitMQ

Trong production:

- Viewer/analyst không nhất thiết được quyền AMQP consume body từ mọi DLQ.
- Replay executor cần **read** trên queue cách ly và **write** trên **exchange được duyệt**, không cần write tới tất cả exchanges/vhosts.
- Chính sách configure queue, bindings, DLX và quyền admin do nhóm hạ tầng quản lý; executor không tự mở rộng routing.
- Target consumer group chỉ đọc queue của mình; không cho executor truy cập database nghiệp vụ vượt nhu cầu đối soát.

RabbitMQ permissions dựa trên configure/write/read với regex/vhost; thiết kế cùng authentication, network TLS, secret rotation và logging phù hợp. Không hardcode user/password thật trong source hoặc audit.

### 17.2. Phân quyền trên PostgreSQL

Nên tách DB roles:

| Role | Quyền gợi ý |
|---|---|
| `replay_viewer` | SELECT metadata đã lọc, không đọc raw PII tùy tiện |
| `replay_approver` | Tạo/sửa trạng thái approval qua service có xác thực |
| `replay_executor` | Claim approved requests, append attempts/audit, cập nhật outcome |
| `audit_reader` | Đọc lịch sử immutable để kiểm toán |
| `audit_admin` | Quản lý retention/backup theo quy trình riêng |

Nếu executor được phép `UPDATE replay_requests`, phải hạn chế nó **không thể tự sửa `approved_by`, `target_exchange` hoặc `expected_sha256`**. Trong hệ thống thật, dùng API có authorization checks, stored procedures/column privileges và record chữ ký phê duyệt, thay vì cấp UPDATE mọi cột rồi tin vào logic Java Client.

### 17.3. Payload có thể chứa dữ liệu độc hại

Message trong parking **không tự đáng tin hơn** message từ bên ngoài. Replay có thể đưa lại payload chứa:

- JSON quá lớn, deeply nested gây exhaustion.
- Schema lỗi, encoded binary không đúng content type.
- URL dẫn tới SSRF trong business consumer.
- Header có tên reserved/đánh lừa tracing.
- Thông tin nhận dạng khách hàng không còn được phép xử lý.

Cần giới hạn body size/depth, validate schema, ký/xác thực nguồn phù hợp, allowlist headers và **không biến replay thành đường bypass validator/security controls**.

### 17.4. Dấu vết kiểm toán nên chống sửa xóa

Append-only table chỉ là bước đầu. Có thể cần:

- Tách write/read permissions, không cho executor xóa audit.
- Audit đến một **log sink độc lập** hoặc WORM/object storage phù hợp.
- Chèn hash/checksum và correlation, không chỉ một dòng log “OK”.
- Time synchronization và actor ID từ identity provider.
- Retention và chính sách xóa PII hợp pháp.
- Đối soát định kỳ số claims, publishes, confirms, ACKs, business outcomes.

Không nên quảng bá audit là “tamper-proof” nếu một database administrator vẫn có thể xóa mọi row và không có cơ chế phát hiện.

## 18. Giám sát phiên replay

### 18.1. Tối thiểu cần những metrics sau

| Metric | Mục đích |
|---|---|
| `parking_messages_ready` và tuổi event già nhất | Biết tồn đọng cần người xử lý |
| `replay_requests{status}` | Nhìn số approved/in-progress/unknown/reconciled |
| `replay_attempts_total{outcome}` | Tỉ lệ confirmed/returned/nacked/unknown |
| `replay_publish_rate` | Giới hạn tải vào main |
| `replay_confirm_latency` | Phát hiện broker/target chậm |
| `replay_returns_total` | Nhận biết routing không đến queue nào |
| `work_messages_ready/unacked` | Backlog và áp lực consumer |
| `business_applied_total` | Kết quả thực tế sau commit |
| `business_duplicates_suppressed_total` | Nhận biết redelivery/replay trùng |
| `reparked_events_total` | Message vừa replay lại quay về parking |
| `replay_gap_age_seconds` | Event cần chờ predecessor theo aggregate |
| `downstream_db_p95_ms` | Bảo vệ DB khi replay quá nhanh |

**Các tên metric là đề xuất instrumentation**, không phải tên metric có sẵn mặc định trong RabbitMQ exporter. Cần implement trong service/telemetry pipeline và gắn labels có cardinality hợp lý; **không dùng eventId làm label Prometheus**.

### 18.2. Structured audit log mẫu

```json
{
  "service": "replay-executor",
  "action": "TARGET_CONFIRMED",
  "eventId": "evt-order-lab-9001",
  "replayRequestId": "9439c28b-4d5e-4300-9f82-38888b35505e",
  "attemptId": "b109f1cf-e0a9-4a96-8c4e-99354d53e79e",
  "sourceQueue": "lab.replay.parking",
  "targetExchange": "lab.replay.main",
  "targetRoutingKey": "order.created",
  "brokerConfirmed": true,
  "returned": false,
  "actor": "replay-executor",
  "at": "2026-11-28T10:02:02Z"
}
```

Không ghi rằng `businessApplied=true` vào log trên: xác nhận broker publish **không** phải business commit.

### 18.3. Alerts hữu ích

- Có bất kỳ request ở `UNKNOWN` quá SLA đối soát.
- `IN_PROGRESS` quá thời gian lease nhưng chưa có receipt.
- Mandatory return xuất hiện khi replay vào đích production.
- Tỷ lệ re-park của canary vượt mức được duyệt.
- Work queue backlog/DB latency tăng vượt safe cap.
- DLQ chứa event thanh toán quan trọng quá deadline, kể cả chỉ **một message**.
- Số `TARGET_CONFIRMED` không có kết quả business sau thời gian theo hợp đồng.
- Một principal cố replay exchange/routing key ngoài allowlist.

Đừng đặt alert duy nhất là “DLQ depth > 1.000”; một event tài chính quan trọng bị cách ly cũng có thể cần xử lý ngay.

### 18.4. Reconcile số lượng, không coi đó là bằng chứng tuyệt đối

Ví dụ:

```text
100 approved items
  95 target confirmed
   3 blocked validation
   2 unknown

Trong 95 confirmed:
  90 business applied
   4 duplicate already processed
   1 vẫn pending downstream
```

Không báo cáo “100% replay thành công” chỉ vì 95 publishers ACK và 5 message không còn ở parking. Phải thể hiện **mỗi trạng thái khác nhau** và ownership của 1 message còn pending/2 unknown.

## 19. Bảng lỗi thường gặp và hướng xử lý

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Replay publish confirm ACK nhưng Billing không có event | Binding route sang queue khác, consumer chưa xử lý | Xác minh topology theo consumer group, business status |
| RabbitMQ trả `basic.return` | Exchange có nhưng không route tới queue nào | Không ACK parking; sửa binding/key |
| `basicPublish` trả về không exception | Chưa chứng minh broker nhận/durable | Dùng confirm mode, mandatory returns |
| Timeout chờ confirms | Có thể broker đã nhận | Ghi `UNKNOWN`, reconciliation trước retry |
| Parking lại xuất hiện cùng `eventId` sau confirmed replay | ACK parking mất hoặc Billing reject lại | Đối soát DB/source/audit, không tự tạo event ID mới |
| Spring listener trên parking chỉ log rồi event biến mất | Container AUTO ACK | Không tự consume parking nếu chưa có audit/approval |
| Attempt 2 có body khác attempt 1 | Payload bị transform không được duyệt hoặc bị sửa | So SHA-256 và approval, block/review |
| Chỉ có `x-death.count=2` nhưng ứng dụng thử năm lần | `x-death` gộp broker deaths, không đếm mọi retry | Lưu replay attempt ledger riêng |
| Replay liên tục quay lại DLQ | Root cause chưa sửa, schema/consumer cũ còn chạy | Pause, phân loại, không tạo cycle |
| Nhiều message cùng `orderId` apply sai sequence | Replay theo thứ tự queue không phải causal order | Partition/buffer gap/sequence checks |
| Publish lại vào main làm Notification gửi email trùng | Replay broadcast tới nhiều consumer groups | Dùng targeted route hoặc idempotency toàn bộ |
| Queue không có event được duyệt ở đầu | Parking không hỗ trợ SELECT theo ID | Dừng, xây manifest/index; không scan requeue nóng |
| Audit `IN_PROGRESS` tồn tại quá lâu | Worker crash sau claim | Đánh dấu cần reconciliation, không auto reset APPROVED |
| Audit `TARGET_CONFIRMED` nhưng `ACK_SENT` thiếu | Crash giữa DB commit và ACK source | Đối soát source; đừng publish lại tự động |
| Target work queue đầy | Không đủ capacity/rate cap; overflow reject | Backoff, pause replay, theo dõi producer confirms |
| DLQ bị TTL xóa trước review | Retention quá ngắn | Thiết kế retention/cold archive, cảnh báo sớm |
| Event cũ hết giá trị nghiệp vụ | Deadline đã qua | Cancel với lý do, không replay |
| Source parking mất quorum | Quorum target/source không khả dụng | Khôi phục quorum, không purge xóa |
| Replay runner ACK nhầm tag | ACK trên channel khác hoặc `multiple=true` | ACK đúng channel/tag một delivery |
| Một bản replay được process hai lần | Lost ACK/confirm, duplicate publish | Unique business key/idempotent transaction |

**Chẩn đoán đúng phải bắt đầu từ ranh giới bị lỗi**: approval, routing, publisher confirmation, source ACK hay business outcome — không chỉ nhìn tên queue.

## 20. Ma trận kiểm thử replay từ queue cách ly

Ma trận dưới đây dùng event giả lập trên vhost/DB lab riêng. **Không cố ý xóa binding, làm mất quorum, ACK nhầm hoặc purge dữ liệu production để kiểm thử.**

| ID | Tình huống | Kết quả/điều phải kiểm tra |
|---|---|---|
| T1 | Message bị reject không requeue từ work, có DLX hợp lệ | Message tới parking, `x-death.reason=rejected` |
| T2 | Parking có message lỗi nhưng chưa có approval | Executor từ chối publish, giữ message và dấu audit |
| T3 | Approval đã hết hạn | Không claim/publish, ghi lý do từ chối |
| T4 | Approval target exchange không nằm allowlist | Không publish dù user nhập tên exchange khác |
| T5 | Approval eventId khác message ở đầu parking | Không ACK; giữ message, chuyển request NEEDS_REVIEW |
| T6 | Body SHA-256 khác fingerprint được duyệt | Không phát lại, ghi validation failed |
| T7 | ContentType hoặc schemaVersion sai | Không phát lại, không bypass validator |
| T8 | Dry-run trên manifest | Không tạo side effects, không ACK nguồn |
| T9 | Reviewer/actor thiếu quyền | Không tạo approval hợp lệ, lưu sự kiện truy cập bị từ chối |
| T10 | Claim cùng request từ hai workers | Chỉ một worker chuyển APPROVED→IN_PROGRESS |
| T11 | Worker crash sau claim trước publish | Reconcile IN_PROGRESS; không auto retry vì lease timeout |
| T12 | Publish tới exchange không tồn tại | Lỗi protocol/channel; original không được ACK |
| T13 | Exchange tồn tại, không binding | `mandatory/basic.return`; original giữ trong parking |
| T14 | Main exchange có binding Analytics nhưng thiếu Billing | Publish có thể được confirm và không returned; cần kiểm tra topology được duyệt |
| T15 | Publisher confirm ACK và không returned | Ghi TARGET_CONFIRMED bền vững trước ACK parking |
| T16 | Broker publisher confirm NACK | Không ACK parking; ghi kết quả thất bại/UNKNOWN phù hợp |
| T17 | Confirm timeout hoặc connection mất ngay sau publish | UNKNOWN; original có thể còn, đích có thể đã nhận |
| T18 | Publisher confirm ACK nhưng audit DB mất kết nối | Không ACK original; cần reconciliation trước thử lại |
| T19 | Crash sau TARGET_CONFIRMED, trước ACK parking | Original có thể redeliver; downstream chống trùng |
| T20 | ACK parking gửi đi nhưng audit ACK_SENT không lưu được | Lịch sử TARGET_CONFIRMED còn, phải đối soát |
| T21 | Original parking đã ACK, consumer đích chưa chạy | Replay chưa có business outcome; không gọi hoàn tất |
| T22 | Billing transaction commit rồi ACK work mất | Message có thể redeliver; unique event ID chống side effect trùng |
| T23 | Replay cùng eventId hai lần | DB processed event chỉ apply một lần |
| T24 | Replay đổi eventId để né duplicate | Block theo contract; event ID nghiệp vụ phải ổn định |
| T25 | Message gốc có header `x-death` | Log original history trong audit, không sao chép bừa vào publish mới |
| T26 | Message gốc có expiration đã cũ | Không copy TTL mù, chọn replay TTL phù hợp được duyệt |
| T27 | Message có `CC/BCC` route thêm nhiều queue | Không copy routing headers ngoài allowlist |
| T28 | Hai event cùng aggregate được replay sai sequence | Version/gap guard ngăn business state sai |
| T29 | Canaries lại rơi vào parking | Auto pause và điều tra consumer/schema |
| T30 | Replay rate > downstream capacity | Backlog tăng; throttle/circuit-breaker |
| T31 | Approval bị thu hồi khi batch đang chạy | Không claim thêm item; dừng theo cơ chế kiểm soát |
| T32 | Quorum DLQ mất quorum | Khôi phục availability; không tự purge/xóa |
| T33 | Parking TTL quá ngắn, message hết hạn trước khi duyệt | Phát hiện retention issue, không khẳng định message đã replay |
| T34 | Một request có 100 items, 2 UNKNOWN | Không đóng cả batch SUCCESS; reconcile từng item |
| T35 | Business DB đã có event trước khi replay | Đánh dấu duplicate/resolved, không tạo tác dụng phụ lần hai |
| T36 | Replay exchange broadcast tới nhiều consumer groups | Cần duyệt toàn bộ ảnh hưởng hoặc targeted replay routing |
| T37 | Operator chạy `purge` để dọn parking sau một replay | Không chấp nhận: mất message chưa được duyệt/đối soát |
| T38 | Runner thử lại ngay sau confirm timeout | Không chấp nhận nếu chưa reconcile; có thể duplicate |
| T39 | Replay body đã sửa nhưng hash approval vẫn là body cũ | Validation fail; cần transform approval mới |
| T40 | Replay vào work nhưng processor lại lỗi DB | Retry/delayed parking theo policy; không tự vòng mãi |
| T41 | Business event là snapshot mới nhất | Có thể versioned upsert theo contract; audit vẫn cần |
| T42 | Business event là delta tiền/tồn kho | Không bỏ predecessor; xử lý tuần tự/đối soát |
| T43 | Worker cũ và worker mới cùng consume work | Replay canary có thể lại lỗi; phải kiểm tra deployment mix |
| T44 | Một actor sửa approval target sau khi ký | Signature/immutable manifest hoặc column permissions phải phát hiện |
| T45 | Logs có message body nhạy cảm | Fail privacy/security review; chỉ log metadata an toàn |

### 20.1. Test bằng lỗi có thể khôi phục mà không xóa dữ liệu

Hai bài thử an toàn hơn việc phá broker:

**Test A — thiếu binding trong vhost lab:** tạo một exchange mới dành riêng cho test, chưa bind queue, thử publish `mandatory=true` bằng replay executor. Quan sát `basic.return`, confirm và việc **parking original chưa bị ACK**. Sau đó sửa binding rồi tạo một **attempt được phê duyệt lại**, không tự retry vô hạn.

**Test B — giả lập timeout/UNKNOWN:** trong một integration test cô lập, dùng publisher stub/proxy có kiểm soát để làm executor không nhận confirm sau khi đã gửi. Kiểm tra `UNKNOWN` được ghi, parking chưa ACK và reconciliation phải can thiệp. Không giả định “không nhận ACK” nghĩa broker không nhận message.

### 20.2. Test có business database

Chạy `ReplayTopologyLab seed/park`, tạo approval, chạy `ReplayApprovedOnce` và Spring consumer. Nếu replay cùng `eventId` bị thực thi lại sau một incident có kiểm soát:

```sql
SELECT event_id, COUNT(*)
FROM billing_processed_events
WHERE consumer_group = 'billing'
GROUP BY event_id;

SELECT order_id, COUNT(*)
FROM billing_order_receipts
GROUP BY order_id;
```

Vì primary/unique constraints, cùng business event không nên có hai processed rows và cùng order không nên có hai receipts theo mẫu này. **Điều đó không chứng minh toàn bộ hệ thống exactly-once** nếu còn external APIs/email; cần kiểm thử riêng các side effects đó.

### 20.3. Dự đoán kết quả thay vì trình bày như đã chạy

Mỗi testcase nên lưu:

```text
test_id
rabbitmq_version / queue_type
request_id / attempt_id / event_id
initial_source_state / target_binding
fault_injected
expected_publish_confirm / return
expected_source_ack_behavior
observed_source_target_counts
observed_business_outcome
audit_assertions
result PASS/FAIL
```

Các dòng **expected** trong bài là kỳ vọng học thuật, **không phải kết quả chạy live trên cluster của người học**. Khi thực hành, phải ghi thực tế, thời điểm và môi trường để tránh kết luận sai do message từ lần chạy trước.

## 21. Bài tập thực hành có đáp án

### Bài 1 — Giữ message ID hay tạo mới?

Một event có `eventId=E100` nằm parking vì consumer không hỗ trợ schema. Sau khi sửa consumer, operator muốn phát lại, đặt message ID mới `E200` để consumer “không coi là duplicate”.

**Đáp án:** Không nên. Nếu cùng một business event thì phải giữ `E100` và có `replayRequestId/attemptId` riêng. Tạo ID mới có thể kích hoạt hai tác dụng phụ cho cùng nghiệp vụ.

### Bài 2 — Publisher confirm và routing

Replay worker gọi `basicPublish` không có exception. Sau đó operator thấy main work queue không có event.

**Câu hỏi:** có thể tuyên bố publish thành công?

**Đáp án:** Chưa. Phải dùng confirms và `mandatory=true`/returns, kiểm tra routing key, exchange và **target binding đúng consumer group**; không exception chỉ chứng tỏ client đã gửi lời gọi cục bộ.

### Bài 3 — Confirm ACK nhưng return

Đích exchange tồn tại nhưng không có binding; broker trả `basic.return` rồi confirm ACK publish.

**Đáp án:** Không ACK parking. Confirm ACK và return không mâu thuẫn: broker đã xử lý publish, nhưng message **không route tới queue nào**. Sửa topology/approval và thử lại có kiểm soát.

### Bài 4 — Crash giữa confirm và source ACK

Broker đã confirm message replay; worker crash trước khi ACK parking.

**Câu hỏi:** một worker mới có thể thấy gì?

**Đáp án:** Parking có thể redeliver original, target work đã có bản replay. Nếu worker mới publish nữa sẽ có duplicate; cần đối soát `eventId` và idempotency.

### Bài 5 — Publish timeout

`waitForConfirmsOrDie(10_000)` hết thời gian chờ. Operator lập tức kết luận FAILED và thử lại 10 lần.

**Đáp án:** Sai. Message có thể đã được broker nhận nhưng confirm không tới client. Ghi `UNKNOWN`, giữ original, đối soát rồi duyệt attempt mới nếu cần.

### Bài 6 — Dùng `x-death.count` làm attempt budget

Một message có `x-death.count=1` nhưng từng được executor republish ba lần.

**Đáp án:** Điều đó có thể xảy ra. `x-death` ghi history dead-letter broker theo queue/reason, **không đếm mọi application publish**. Dùng `replay_attempts` bền vững.

### Bài 7 — Bản replay có body mới

Trong parking, body SHA-256 là `H1`; executor transform JSON thành body `H2` để tương thích consumer mới.

**Câu hỏi:** có được dùng approval cũ duyệt `H1`?

**Đáp án:** Không. Transform cần version/provenance và approval cho `H2`, lưu hai hashes và lý do sửa; nếu semantics thay đổi, cân nhắc event bù riêng.

### Bài 8 — Broadcast ngoài ý muốn

Main exchange đang route `order.created` tới Billing, Notification, Analytics. Chỉ Billing bị lỗi và cần replay.

**Đáp án:** Publish lại main có thể làm cả Notification/Analytics nhận event lần nữa. Dùng targeted replay exchange/key được duyệt hoặc chứng minh các consumer khác idempotent và được owner chấp thuận.

### Bài 9 — Queue không có SELECT theo ID

Parking có 1.000 message. Bạn cần replay chính xác `E500`, nhưng `basicGet` lấy `E001`.

**Đáp án:** Không NACK/requeue trong vòng while nóng để “tìm E500”. Dùng quarantine index/manifest và một quy trình drain/phân loại có kiểm soát; hoặc thiết kế parking phân nhóm/công cụ chọn nguồn khác.

### Bài 10 — ACK trước audit

Executor publish confirmed, ACK parking rồi mới ghi audit. DB audit không khả dụng.

**Đáp án:** Dữ liệu về thao tác có thể thiếu vĩnh viễn sau khi original đã rời parking. Nên ghi `TARGET_CONFIRMED` vào ledger bền vững trước ACK, sau đó ghi `SOURCE_ACK_SENT`. Không có 2PC, vẫn cần reconciliation.

### Bài 11 — ACK_SENT có chắc message khỏi parking?

Executor ghi `SOURCE_ACK_SENT` nhưng connection bị mất đúng thời điểm gửi `basicAck`.

**Đáp án:** Không chắc. RabbitMQ không có consumer-ack confirm; original có thể redeliver. Trạng thái là “client đã yêu cầu ACK”, phải đối soát.

### Bài 12 — Replay một delta đến sai thứ tự

Queue cách ly chứa `stock.decrement(seq=5)`, trong khi projection chỉ áp dụng tới `seq=3` và `seq=4` còn chưa nhận.

**Đáp án:** Không apply seq=5 bừa. Cần tìm/khôi phục seq=4, giữ gap trong durable buffer hoặc xử lý theo state machine/causal contract.

### Bài 13 — Canary làm DB quá tải

Replay runner thêm 200 msg/s, consumer bình thường đang gần capacity. Ready backlog và DB p95 tăng gấp ba.

**Đáp án:** Pause/throttle ngay, giảm concurrency/rate, bảo vệ publisher bình thường và downstream SLO. Không tăng prefetch vô tội vạ để ép throughput.

### Bài 14 — Một message thanh toán quá hạn

DLQ có một message tạo hóa đơn đã được operator giải quyết thủ công.

**Câu hỏi:** có nên replay để “dọn DLQ”?

**Đáp án:** Không trước khi đối soát. Nếu nghiệp vụ đã hoàn tất, đánh dấu resolved/duplicate với bằng chứng và dùng quy trình dọn đúng event ID, không republish hoặc purge cả queue.

### Bài 15 — Hủy một phiên đã phát một phần

Batch có 500 message, 80 đã confirmed, sau đó phát hiện consumer mới sai.

**Đáp án:** Pause không thể undo 80 publishes. Cần đối soát 80 events, đánh giá compensation nếu nghiệp vụ cho phép, giữ audit từng attempt; 420 item chưa phát không được chạy thêm khi approval bị thu hồi.

### Bài 16 — Thiết kế quyền

Replay executor cần đọc parking và publish tới một exchange. Team muốn cấp administrator cho tiện.

**Đáp án:** Không cần. Chỉ cấp quyền read trên parking, write trên approved target exchange và DB quyền claim/append audit cần thiết. Approval/security role tách biệt để executor không tự sửa đích hoặc hash.

## 22. Câu hỏi ôn tập nhanh

**Câu 1.** “Replay từ DLQ” là đổi trạng thái message hay publish lại?

**Đáp án:** Trong mẫu ứng dụng, worker **consume message cách ly rồi publish một message mới** vào exchange/queue đích đã duyệt, sau đó ACK original khi đủ bằng chứng. Nó không phải thao tác atomically “move” của AMQP.

**Câu 2.** Có nên gắn `@RabbitListener` AUTO chỉ để log mọi message trong parking?

**Đáp án:** Không. Container có thể ACK và loại message khỏi parking sau khi listener return, làm mất chứng cứ chưa được duyệt.

**Câu 3.** Vì sao phải có approval trước replay?

**Đáp án:** Replay có thể kích hoạt lại side effects nghiệp vụ, ảnh hưởng consumer groups khác và dữ liệu nhạy cảm; cần owner, scope, target, deadline, quota và audit.

**Câu 4.** `eventId` và `attemptId` có giống nhau không?

**Đáp án:** Không. `eventId` ổn định cho cùng business event; `attemptId` mới cho mỗi lần thử publish để trace confirms.

**Câu 5.** Vì sao phải giữ SHA-256 của body?

**Đáp án:** Để kiểm chứng payload thực tế trùng bản được phê duyệt; không thay thế business validation hoặc quyền reviewer.

**Câu 6.** Có nên sao chép `x-death` và `expiration` cũ vào publish mới?

**Đáp án:** Không mù quáng. `x-death` là broker metadata của chặng chết trước; TTL cũ có thể làm message replay hết hạn ngay. Tạo headers/properties mới theo allowlist.

**Câu 7.** Publisher confirm ACK có nghĩa Billing đã tạo hóa đơn không?

**Đáp án:** Không. Nó nói broker xử lý publish; cần business consumer DB commit/outcome riêng.

**Câu 8.** `mandatory=true` và returns giải quyết gì?

**Đáp án:** Phát hiện message không route tới queue nào. Vẫn cần kiểm tra topology có đúng **nhóm consumer mong muốn** khi exchange có nhiều bindings.

**Câu 9.** Nếu confirm timeout, có thể coi publish failed không?

**Đáp án:** Không. Kết quả có thể chưa rõ; ghi `UNKNOWN` và reconcile trước khi được phép retry.

**Câu 10.** Tại sao ACK original phải sau `TARGET_CONFIRMED`?

**Đáp án:** Nếu ACK original trước publish/confirm thành công, message có thể mất khi target chưa nhận. Audit confirmed bền vững trước ACK còn giữ bằng chứng khi worker crash.

**Câu 11.** ACK parking có packet confirm riêng không?

**Đáp án:** Không có consumer ACK confirm tương đương publisher confirms. Gửi `basicAck` không chứng minh broker đã nhận nó trong mọi failure window.

**Câu 12.** Vì sao một event có thể xuất hiện hai lần trong work queue sau replay?

**Đáp án:** Target nhận replay nhưng parking source ACK mất, hoặc publisher retry sau confirm timeout; cần idempotency.

**Câu 13.** `x-death.count` có cho biết tổng replay attempts không?

**Đáp án:** Không. Nó phản ánh history broker dead-letter theo queue/reason; manual republish và nhiều failure windows không được đếm đầy đủ.

**Câu 14.** Có thể tìm eventId bất kỳ trong DLQ bằng `basicGet` không?

**Đáp án:** Không có truy vấn ngẫu nhiên theo message ID. `basicGet` lấy một ready message tiếp theo; cần manifest/index hoặc quy trình scan có kiểm soát.

**Câu 15.** Cùng event nhưng đã được Billing xử lý thành công, có nên tạo ID mới để replay?

**Đáp án:** Không. Đánh dấu resolved/duplicate sau khi xác minh business state; ID mới có thể làm tác dụng phụ lặp.

**Câu 16.** Dry-run có được publish/ACK không?

**Đáp án:** Không. Nó chỉ kiểm tra metadata, schema, routing, approval và dự đoán kết quả mà không làm side effects.

**Câu 17.** Nếu replay thêm 100 msg/s trong khi consumer chỉ còn headroom 50 msg/s?

**Đáp án:** Backlog có thể tăng; phải throttle/canary và theo dõi DB/work queue chứ không chỉ nhìn broker có nhận publish.

**Câu 18.** Vì sao không nên replay theo thứ tự message đang nằm trong parking?

**Đáp án:** Dead-lettering/retry có thể làm parking order không trùng causal order; sự kiện theo aggregate cần sequence/version và gap handling.

**Câu 19.** Sau khi bấm Pause có thể rollback 100 publishes đã confirmed không?

**Đáp án:** Không. Pause chỉ chặn publishes tiếp; việc đã apply cần reconciliation/compensation theo hợp đồng nghiệp vụ.

**Câu 20.** Audit nên có những khóa nào?

**Đáp án:** Ít nhất `eventId`, `requestId`, `attemptId`, actor, approval, source/target, payload hash, status, timestamps, confirm/return/ACK outcome và business outcome reference.

**Câu 21.** Nếu audit DB down ngay sau target confirmed nên ACK parking cho sạch không?

**Đáp án:** Không trong mô hình yêu cầu audit trước ACK. Giữ original, trạng thái cần reconcile và chấp nhận duplicate nếu sau này thử lại.

**Câu 22.** Có nên dùng `multiple=true` khi ACK nhiều message parking đã được publish confirm không?

**Đáp án:** Không tự tiện. `basicAck(tag,true)` ACK tích lũy trên channel và có thể xác nhận message chưa đủ điều kiện. ACK từng delivery `multiple=false` hoặc thiết kế coordinator rất chặt.

**Câu 23.** Publisher xác nhận đến exchange với hai queues, chỉ một queue có quyền chấp nhận message. `basic.return` có giúp phát hiện thiếu queue còn lại không?

**Đáp án:** Không chắc. Return áp dụng khi không route tới **queue nào**; nếu vẫn route một queue, cần kiểm tra đích mong muốn riêng.

**Câu 24.** Một request `IN_PROGRESS` lâu quá, có nên tự chuyển lại `APPROVED` cho worker khác không?

**Đáp án:** Không. Worker cũ có thể đã publish thành công rồi crash; cần reconciliation và quyết định mới trước khi retry.

## 23. Tài liệu tham khảo

Các bảo đảm của RabbitMQ, Java Client và Spring AMQP phụ thuộc phiên bản/client/queue type; nên đối chiếu tài liệu chính thức:

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ACK/NACK, delivery tags, publisher confirms, các trường hợp xác nhận không rõ, hiệu lực của `multiple`.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): `mandatory`, `basic.return`, unroutable messages, publisher reliability.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): DLX/DLQ, `x-death`, routing, dead-letter causes, policy và dead-letter transfer safety.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): at-least-once DLX từ quorum source, delivery limit, retry, quorum constraints.
- [RabbitMQ — Time-To-Live and Expiration](https://www.rabbitmq.com/docs/ttl): message TTL, queue TTL, giới hạn khi dùng retry delay.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): giới hạn outstanding deliveries khi xử lý manual ACK.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): các failure windows, retransmission, network partitions và duplicate.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): `basicGet`, `basicConsume`, confirms/returns, connection/channel lifecycle.
- [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams): retention/offset/replay của Stream Protocol; không nhầm work queue redrive với stream offset replay.
- [Spring AMQP — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): manual/AUTO/NONE ACK mode, concurrency, prefetch và error handling.
- [Spring AMQP — Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html): xử lý lỗi listener, reject không requeue, lỗi schema.
- [Spring AMQP — RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): confirms, returns, `CorrelationData` và publish reliability.
- [PostgreSQL — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html): transaction/locking và hành vi truy cập đồng thời cho audit/claim.
- [PostgreSQL — Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html): `SELECT ... FOR UPDATE` và row locks.

### 23.1. Câu hỏi để kiểm chứng khi nâng phiên bản

| Thành phần | Điều cần xác minh |
|---|---|
| RabbitMQ broker | DLX source queue type/strategy, routing/permissions, confirms/returns, resource alarms |
| Java Client | API và callback ordering, reconnect/recovery, channel sharing/thread safety |
| Spring AMQP | Listener container factory nào hoạt động, MANUAL/AUTO ACK, error handler, publisher confirms |
| PostgreSQL | Transaction manager, row locks, unique constraints, audit role permissions |
| Event contract | `eventId` ổn định, schema versions, causal sequence, transform policy |
| Operations | Approval workflow, canary thresholds, replay batch/lease/reconciliation, retention |

**Đây là bài soạn STEP 4, chưa phải kết quả biên dịch/chạy live**. Mã ví dụ cần được thử trên Java/RabbitMQ/Spring/PostgreSQL phiên bản thực tế, đặc biệt tại các failure windows, trước khi dùng để phát lại message nghiệp vụ quan trọng.

## 24. Tổng kết

**Phát lại message từ queue cách ly là một workflow có quyền, trạng thái và bằng chứng, không phải thao tác “đọc DLQ rồi publish tất cả về main”.** Phải kiểm tra **nguyên nhân lỗi đã được sửa, business state, schema, eventId, payload fingerprint, causal order và đích được duyệt**. Một replay request có owner, approver, deadline, quota, canary và pause policy; từng attempt có ID và **audit trail bền vững**.

Với RabbitMQ Java Client hoặc Spring AMQP, đường replay an toàn cần **manual consume/ACK**, **publisher confirms + mandatory returns**, **ghi `TARGET_CONFIRMED` trước khi ACK parking**, và **đối soát `SOURCE_ACK_SENT` với trạng thái broker/nghiệp vụ**. Do không có transaction nguyên tử mặc định giữa PostgreSQL, publish mới và consumer ACK, phải chấp nhận **UNKNOWN, duplicate, retries có giới hạn và idempotent downstream**; không được quảng bá đây là exactly-once processing.

Giữ nguyên **business `eventId`**, dùng `replayRequestId`/`attemptId` riêng, không sao chép tùy tiện `x-death`/TTL/headers và không dùng `purge` để che message chưa giải quyết. Một quy trình vận hành đầy đủ kết thúc khi **đã biết điều gì được broker xác nhận, điều gì đã được xử lý thật, điều gì còn cần người chịu trách nhiệm đối soát**, chứ không phải lúc queue cách ly vừa trở thành rỗng.
