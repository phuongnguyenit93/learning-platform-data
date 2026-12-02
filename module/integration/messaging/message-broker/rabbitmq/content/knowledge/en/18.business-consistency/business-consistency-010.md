# Tính lũy đẳng cho thanh toán, thông báo và các tác dụng phụ

Trong RabbitMQ, một message có thể đến consumer **nhiều lần** dù publisher chỉ muốn thực hiện một nghiệp vụ. Điều này có thể xảy ra khi consumer đã ghi database nhưng chưa kịp `basicAck`, publisher phát lại sau publisher-confirm timeout, outbox relay restart, hoặc operator re-drive message từ dead-letter queue (DLQ). Nếu message đại diện cho hành động **thu tiền**, **gửi email/SMS**, **trừ tồn kho**, **cấp voucher**, **gọi webhook** hoặc **ghi dữ liệu vào dịch vụ khác**, xử lý lại không kiểm soát có thể tạo hậu quả khó đảo ngược.

Khái niệm **tính lũy đẳng (idempotency)** mô tả khả năng lặp lại *cùng một thao tác logic* mà **kết quả quan sát được của nghiệp vụ không bị nhân đôi**. Đó là một hợp đồng ứng dụng, không phải tính năng RabbitMQ tự bật bằng `durable`, `persistent`, publisher confirms, consumer acknowledgements hay quorum queue.

Bài thuộc chương **Nhất quán nghiệp vụ** trong module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`: triển khai nhắn tin bất đồng bộ với exchange, queue, binding và routing qua Java hoặc Spring AMQP; thực hành publisher confirms, consumer acknowledgement, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm. Trọng tâm ở đây là *business side effects* khi RabbitMQ và hệ thống bên ngoài không có cùng một transaction.

> **Nguyên tắc điều khiển:** Mỗi thao tác quan trọng phải có **định danh ổn định**, **định nghĩa thế nào là “một lần”**, **hàng rào chống thực thi đồng thời**, **cơ chế xác minh kết quả**, và **đường phục hồi cho trạng thái chưa rõ**. Chỉ đánh dấu message đã xử lý sau khi chứng minh hiệu ứng nghiệp vụ đã hoàn tất, hoặc sau khi đã chuyển giao trách nhiệm tới một trạng thái bền vững có khả năng khôi phục.

## 1. Tác dụng phụ là gì và vì sao retry có thể gây hại?

Trong ứng dụng bất đồng bộ, **tác dụng phụ (side effect)** là thay đổi có ảnh hưởng ra ngoài phép tính thuần túy: ghi database, trừ tiền, gửi email, đẩy SMS, phát webhook, cập nhật kho hàng, tạo lệnh vận chuyển hoặc gọi API đối tác.

Ví dụ:

```text
Event: OrderPaid(orderId=order-42)

Consumer Billing:
  createInvoice(order-42)

Consumer Notifications:
  sendEmail("Thanh toán thành công", order-42)

Consumer Loyalty:
  grantRewardPoints(order-42)
```

Nếu một event được xử lý hai lần:

- Billing có thể tạo **hai hóa đơn** cho một kỳ.
- Notifications có thể gửi **hai email hoặc hai SMS**.
- Loyalty có thể cộng **hai lượt điểm thưởng**.
- Một consumer thực hiện payment capture có thể **thu tiền hai lần**.

**Ngược lại**, không phải hai email cho cùng user luôn là lỗi. Một người có thể được gửi nhắc thanh toán vào hai ngày khác nhau; điều quyết định là **ý nghĩa tác vụ** và **idempotency key**, không phải chỉ `customerId`, `emailAddress` hay `orderId`.

### Phân biệt ba phạm vi

| Phạm vi | Câu hỏi chính | Ví dụ khóa |
| --- | --- | --- |
| **Message/event identity** | Hai delivery có là cùng domain event không? | `(consumerGroup, eventId)` |
| **Business-operation identity** | Hai event có cùng yêu cầu tác vụ không được lặp không? | `(merchantId, CAPTURE, paymentRequestId)` |
| **External-effect identity** | Hệ thống đích có nhận ra hai request là một operation không? | Gateway `Idempotency-Key`, provider-specific request ID |

Mỗi phạm vi có thể cần một rào chắn riêng. Hai message có `messageId` khác nhau vẫn có thể cùng muốn capture một khoản tiền. Hai consumer groups nhận cùng event lại có thể **được phép tạo hai tác dụng phụ khác nhau**.

## 2. RabbitMQ giao message, không giao “exactly-once business effect”

`basicPublish` gửi message qua exchange tới queue theo binding. Publisher confirms phản ánh việc broker đã xử lý publish theo semantics áp dụng; consumer acknowledgement phản ánh việc client đã xác nhận **một delivery**, không phải một distributed transaction với database hoặc bên thứ ba.

```mermaid
sequenceDiagram
    participant P as Publisher
    participant Q as RabbitMQ queue
    participant C as Payment consumer
    participant G as Gateway
    P->>Q: Publish CapturePayment(eventId=evt-42)
    Q-->>P: Publisher confirm ACK
    Q-->>C: Deliver evt-42 (tag=7)
    C->>G: Capture(pay-42)
    G-->>C: CAPTURED
    Note over C,Q: Consumer connection chết trước ACK
    Q-->>C: Redelivery evt-42 (tag mới)
    Note over C: Nếu capture lại không idempotent: nguy cơ double charge
```

Không nên dùng `deliveryTag`, `redelivered`, `x-death.count` hay publisher confirm sequence number làm business ID. Chúng mô tả quá trình giao/chuyển message, không biểu diễn một lệnh thu tiền hoặc gửi thông báo có hiệu lực nghiệp vụ.

### Cửa sổ lỗi căn bản

| Thời điểm lỗi | Điều có thể xảy ra | Biện pháp |
| --- | --- | --- |
| Trước khi handler làm gì | Broker redeliver | Idempotent consumer, retry hữu hạn |
| Sau DB commit, trước consumer ACK | Cùng message được giao lại | Processed marker + business effect cùng DB transaction |
| Sau external API thành công, trước ghi result | Side effect đã xảy ra nhưng DB không biết | External idempotency key + status reconciliation |
| Sau publish retry được broker nhận, trước ACK nguồn | Có cả bản cũ và bản retry | Stable operation ID + dedupe |
| Publisher confirm bị mất | Publisher không biết broker đã nhận chưa | Outbox replay cùng event ID |
| DLQ được re-drive sau thời gian dài | Event cũ có thể lặp lại sau retention marker | Business invariant + retention/reconciliation |

**At-least-once delivery** tạo khả năng nhận lại; **at-most-once transport** có thể làm mất công việc nếu ACK quá sớm; **exactly-once business effect** đòi hỏi giải pháp ở **cấp nghiệp vụ và nguồn lưu trạng thái**, thường là hiệu ứng lũy đẳng hoặc giao thức đối soát. Không nên mô tả AMQP là một transaction exactly-once xuyên RabbitMQ, PostgreSQL và payment gateway.

## 3. Định nghĩa idempotency bằng bất biến nghiệp vụ

Một hàm thuần túy \(f\) được gọi là lũy đẳng nếu \(f(f(x))=f(x)\). Với xử lý bất đồng bộ, ý nghĩa thực tế cần cụ thể hơn: **cùng logical operation được lặp lại trong các điều kiện hợp lệ sẽ không tạo thêm effect ngoài hợp đồng**.

Ví dụ:

```text
CAPTURE paymentRequestId=pay-42 amount=125000 VND
  attempt #1 → captured transaction txn-91
  attempt #2 → trả lại kết quả txn-91, không capture thêm

CREATE invoice key=(order-42, FINAL, 2026-11)
  attempt #1 → invoice INV-42
  attempt #2 → trả lại INV-42, không tạo invoice mới

SEND notification key=(user-7, campaign-2026, WELCOME)
  attempt #1 → provider accepted send-88
  attempt #2 → chỉ trả lại send-88 nếu provider đã thật sự nhận
```

Ví dụ notification cuối phụ thuộc **provider có API idempotency hay trạng thái xác minh được**. Nếu SMTP/email provider không hỗ trợ dedupe đáng tin và phản hồi bị mất, ứng dụng **không thể luôn chắc chắn** email đã gửi hay chưa. Phải chọn chính sách thiên về **có thể gửi trùng** hoặc **có thể không gửi**, rồi theo dõi `UNKNOWN`/reconciliation.

### 3.1. “Một lần” theo key nào?

| Side effect | Business invariant | Khóa lũy đẳng thường phù hợp |
| --- | --- | --- |
| Capture một payment request | Một request không tạo hai lần thu tiền | `(merchantId, CAPTURE, paymentRequestId)` |
| Authorize thanh toán | Một lệnh authorize không phát hai authorization độc lập | `(merchantId, AUTHORIZE, authorizationRequestId)` |
| Refund | Một refund request không hoàn hai lần | `(merchantId, REFUND, refundRequestId)` |
| Phát hành hóa đơn cuối | Một hóa đơn cuối cho một order/kỳ nếu domain quy định | `(tenantId, orderId, invoiceType, billingPeriod)` |
| Gửi welcome email | Một lần theo chiến dịch/đối tượng/kênh | `(tenantId, recipientId, campaignId, purpose, channel)` |
| Gửi thông báo trạng thái từng sự kiện | Một lần theo event/effect cụ thể | `(notificationType, eventId, recipientId)` |
| Gửi reminder định kỳ | Mỗi lần lịch gửi là operation riêng | `(reminderId, scheduledOccurrenceId)` |
| Trừ tồn kho khi chốt đơn | Một reservation/fulfillment operation không trừ thêm | `(warehouseId, reservationId, operationType)` |
| Cộng điểm thưởng | Một reward grant cho source business transaction | `(loyaltyAccountId, sourceTransactionId, grantRuleId)` |
| Xử lý webhook | Một provider event chỉ áp dụng một lần trong consumer scope | `(provider, endpointAccount, providerEventId)` |
| Gửi webhook cho subscription | Một delivery intent theo event và subscriber | `(subscriberId, eventId, webhookPurpose)` |

Các khóa trên là **mẫu cần tùy chỉnh theo hợp đồng domain**. Ví dụ một đơn có thể có nhiều captures hoặc nhiều partial refunds hợp lệ; dùng `orderId`/`paymentId` đơn lẻ sẽ **chặn sai** những thao tác mới.

### 3.2. Lũy đẳng không đồng nghĩa “bỏ qua mọi bản lặp”

Nếu một request retry đến với cùng key nhưng **amount/currency khác**, hệ thống phải báo **conflict**, không coi nó là retry vô hại. Nếu một notification campaign có lần gửi mới đúng lịch, phải tạo **occurrence ID mới** thay vì dùng lại key của lần trước.

Do đó cần xác định trước:

1. **Operation identity:** cái gì được xem là cùng thao tác?
2. **Payload equivalence:** các trường nào phải giống nhau giữa các retries?
3. **Result reuse:** khi duplicate đến, trả về kết quả cũ hay trạng thái đang chạy?
4. **Retry window:** key còn hiệu lực trong bao lâu?
5. **Unknown semantics:** nếu external outcome chưa rõ, ai đối soát và lúc nào?
6. **Authorization:** ai có quyền yêu cầu/thử lại/tra cứu operation ấy?

## 4. Phân biệt event dedup và operation idempotency

```mermaid
flowchart TD
    M["RabbitMQ delivery"] --> E{"(consumerGroup, eventId)<br/>đã completed?"}
    E -->|Đã completed| SKIP["Skip duplicate event<br/>ACK hợp lệ"]
    E -->|Chưa| B{"Business operation key<br/>đã có trạng thái?"}
    B -->|COMPLETED cùng payload| RES["Reuse business result<br/>record event completion"]
    B -->|IN_PROGRESS| HOLD["Chờ/claim theo lease<br/>không thực thi song song"]
    B -->|UNKNOWN| REC["Reconcile external effect"]
    B -->|CONFLICT| ERR["Quarantine/alert"]
    B -->|NEW| RUN["Claim + perform once<br/>durable result"]
    RES --> ACK["ACK sau durable outcome"]
    RUN --> ACK
```

**Tầng sự kiện** thường chống việc broker giao lại **cùng logical event**, ví dụ `(billing-consumer,evt-42)`. **Tầng operation** chống việc **hai logical events khác nhau** nhưng cùng muốn capture `pay-42` hoặc gửi email WELCOME cho cùng campaign/recipient.

| Tình huống | `messageId` / `eventId` | Operation ID | Hệ quả |
| --- | --- | --- | --- |
| Consumer redelivery | Giống | Giống | Event dedup hữu ích |
| Outbox relay replay cùng event | Giống nếu publisher giữ ID | Giống | Event dedup + operation invariant |
| HTTP client tạo hai events mới từ cùng payment request | Khác | Giống | **Operation idempotency bắt buộc** |
| Order được thanh toán rồi hoàn tiền | Khác | Khác operation type/key | Hai việc **đều hợp lệ** |
| Hai welcome emails khác campaign | Khác | Khác campaign | Có thể gửi cả hai |
| Một reminder lặp theo tháng | Khác | Khác occurrence | Có thể gửi mỗi tháng |
| Billing và Audit cùng đọc một event | Cùng eventId | Khác effect/consumer group | Mỗi nhóm được làm việc của mình |

Một `HashSet` chứa `eventId` trong RAM không đủ: mất khi restart, không chia sẻ giữa replicas và không được commit atomic cùng business effect.

## 5. Chọn business key có namespace và quy tắc conflict

Một key như `pay-42` có thể lặp giữa hai merchants; `welcome-2026` có thể lặp giữa hai tenants. Chống trùng cần scope:

```text
Payment:
  tenantId = tenant-blue
  merchantId = merchant-12
  operationType = CAPTURE
  paymentRequestId = pay-42

Effective business key:
  (tenant-blue, merchant-12, CAPTURE, pay-42)
```

Không nên ghép các cột bằng dấu phân cách tùy tiện rồi mặc định không có va chạm; ưu tiên **unique composite constraints** trên các cột domain. Nếu serialize thành string, quy định chuẩn hóa/escape/versioning rõ ràng.

### 5.1. Bảng quyết định khi key được dùng lại

| Operation key | Payload canonical | Trạng thái đã lưu | Phản ứng |
| --- | --- | --- | --- |
| Mới | Hợp lệ | Chưa có | Claim và xử lý |
| Giống | Tương đương | `COMPLETED` | Trả lại result cũ, không gây effect mới |
| Giống | Tương đương | `PROCESSING` còn lease | Không chạy song song; trả pending/đợi có giới hạn |
| Giống | Tương đương | `UNKNOWN` | Reconcile, không blind retry |
| Giống | **Khác** amount/recipient/purpose | Bất kỳ | `IDEMPOTENCY_CONFLICT`, không tạo effect |
| Giống | Tương đương | `FAILED_FINAL` | Không tự retry nếu chưa có quyết định re-drive |
| Giống | Tương đương | `RETRY_READY` | Claim có budget và deadline |

Một chuỗi `Idempotency-Key` **không phải access token**. Trước khi trả lại result cũ, vẫn kiểm tenant/merchant/principal có quyền đọc operation đó không.

### 5.2. Canonical payload phải theo nghiệp vụ

Với thanh toán, các trường bắt buộc so khớp có thể là **merchant, account/payee, amount minor units, currency, operation type, source transaction**. Với email, có thể là **recipient, purpose, campaign, template family/version theo contract, locale và nội dung quan trọng**.

`SHA-256(raw JSON)` không nên là business operation ID mặc định vì hai ý định độc lập có thể có body giống, còn cùng ý định có thể thay timestamp/tracing fields. Hash/canonical fingerprint chỉ là **bằng chứng kiểm conflict cho key đã chọn**, phải được version hóa và bảo vệ nếu payload nhạy cảm.

## 6. State machine cho external side effect

Khi hiệu ứng nằm ở **một hệ thống bên ngoài database**, không nên dùng một boolean `processed=true` gắn ngay trước API call. Cần trạng thái đủ biểu diễn tiến trình và sự không chắc chắn:

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> PROCESSING: Atomic claim + lease
    PROCESSING --> COMPLETED: External outcome verified + commit result
    PROCESSING --> RETRY_READY: Chắc chắn retryable và còn budget
    PROCESSING --> UNKNOWN: Timeout / lost reply / ambiguous outcome
    PROCESSING --> FAILED_FINAL: Permanent failure, chưa có effect
    UNKNOWN --> RECONCILING: Query status / reconcile
    RECONCILING --> COMPLETED: External effect đã thành công
    RECONCILING --> RETRY_READY: Xác minh an toàn để retry
    RECONCILING --> MANUAL_REVIEW: Không đủ bằng chứng
    RETRY_READY --> PROCESSING: Claim thế hệ mới
    FAILED_FINAL --> MANUAL_REVIEW: Operator triage
    MANUAL_REVIEW --> PENDING: Re-drive được phê duyệt
    COMPLETED --> [*]
```

**`UNKNOWN` là trạng thái chính thức**, không phải `FAILED` mặc định. Nếu gateway đã thu tiền nhưng HTTP response mất, retry bằng một request ID mới có thể double charge. Nếu email provider đã nhận nhưng API trả timeout, không thể chắc chắn “chưa gửi” chỉ từ timeout.

### 6.1. Outcome nào được coi đã hoàn tất?

Với payment, chỉ coi `COMPLETED` khi có **bằng chứng từ gateway/ledger** cho đúng `paymentRequestId` và amount/currency; một HTTP 202 `ACCEPTED` chưa chắc có nghĩa tiền đã captured. Với notification, phải định nghĩa **"completed" là đã ghi gửi, provider accepted, delivered, hay user đã đọc**. Đây là các mốc khác nhau.

### 6.2. Cửa sổ crash vẫn tồn tại

```text
Worker gọi external API → external effect thành công
Worker crash trước khi lưu COMPLETED
Queue message redeliver / job được claim lại
```

Không có transaction PostgreSQL nào **rollback được charge hoặc email đã gửi**. Biện pháp là provider idempotency key, status lookup, correlation, durable intent, và reconciliation/compensation theo khả năng hệ thống đích.

## 7. Kiến trúc đề xuất: Inbox → business transaction → Outbox → effect worker

Với side effect bên ngoài, cách tiếp cận thực tế là **tách việc chấp nhận event khỏi lúc gọi external API**. Consumer RabbitMQ chỉ làm một transaction ngắn, bền vững. Worker riêng tiếp tục external operation với operation ID ổn định.

```mermaid
flowchart LR
    P["Publisher + outbox relay"] --> MQ["RabbitMQ"]
    MQ --> C["Spring AMQP consumer"]
    C --> DB["PostgreSQL transaction<br/>inbox + business operation + outbox intent"]
    DB -->|"COMMIT rồi ACK"| MQ
    DB --> R["Outbox/effect worker"]
    R -->|"Idempotency-Key=pay-42"| API["Payment / notification provider"]
    API -->|"result / status query"| R
    R --> DB
    DB --> OBS["Status API / metrics / reconciliation"]
```

### 7.1. Cần giữ những bất biến gì?

1. Event đã ACK chỉ khi **trách nhiệm tiếp tục xử lý đã được lưu bền vững**, hoặc business effect đã commit.
2. Với một `(tenant, effectType, operationId)`, **một logical operation** được ghi nhận; mọi duplicate events cùng operation tham chiếu đến trạng thái đó.
3. Outbox intent chỉ được tạo **cùng transaction** với business operation/processed marker; không có trường hợp message ACK nhưng ý định tạo effect bị mất.
4. External worker dùng **cùng external idempotency key** qua retries, không cấp key mới sau timeout.
5. Worker cũ sau khi lease hết **không ghi đè** trạng thái mới; dùng fencing token/generation.
6. `UNKNOWN` có đường **status query, retry có điều kiện hoặc manual review**, không kết thúc im lặng.
7. State/attempts/retention có quota, metrics và owner; không giữ queue/RAM vô hạn.

### 7.2. Inbox và outbox không phải một bảng thay thế nhau

| Thành phần | Ghi khi nào | Lợi ích |
| --- | --- | --- |
| `consumer_inbox` / `processed_events` | Khi chấp nhận event và tạo business intent trong cùng transaction | Chống cùng event làm lại intent |
| `business_operations` | Khi một business operation được chấp nhận hoặc cập nhật state | Chống hai events khác ID tạo cùng effect |
| `effect_outbox` | Cùng transaction với operation được yêu cầu | Bền vững hóa việc gọi hệ thống bên ngoài |
| `effect_attempts`/audit (tùy chọn) | Khi claim/gọi provider/reconcile | Điều tra retry và trạng thái không chắc chắn |
| Business ledger/projection | Khi kết quả được chứng minh | Nguồn sự thật nội bộ cho trạng thái nghiệp vụ |

Nếu side effect chỉ là **cập nhật trong cùng PostgreSQL database**, có thể bỏ worker ngoài và thực hiện marker + business update trong một transaction trực tiếp. Tách outbox đặc biệt hữu ích khi có **payment API, email provider, webhook, hoặc nhiều service databases**.

## 8. PostgreSQL: schema mẫu cho idempotent side effects

Ví dụ dưới đây cố ý đơn giản hóa phần domain nhưng giữ các điểm cần thiết để thảo luận crash/duplicate. Các ID là **business identifiers**, không suy từ RabbitMQ delivery tag.

```sql
CREATE TABLE consumer_inbox (
    tenant_id        VARCHAR(80) NOT NULL,
    consumer_group   VARCHAR(120) NOT NULL,
    event_id         VARCHAR(160) NOT NULL,
    received_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, consumer_group, event_id)
);

CREATE TABLE business_operations (
    tenant_id         VARCHAR(80) NOT NULL,
    effect_type       VARCHAR(80) NOT NULL,
    operation_id      VARCHAR(160) NOT NULL,
    request_reference VARCHAR(160) NOT NULL,
    payload_digest    VARCHAR(128) NOT NULL,
    status            VARCHAR(40) NOT NULL,
    provider_key      VARCHAR(200) NOT NULL,
    provider_result   VARCHAR(200),
    attempts_used     INTEGER NOT NULL DEFAULT 0,
    next_attempt_at   TIMESTAMPTZ,
    deadline_at       TIMESTAMPTZ,
    lease_owner       VARCHAR(120),
    lease_until       TIMESTAMPTZ,
    generation        BIGINT NOT NULL DEFAULT 0,
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, effect_type, operation_id),
    CHECK (attempts_used >= 0)
);

CREATE TABLE effect_outbox (
    intent_id        UUID PRIMARY KEY,
    tenant_id        VARCHAR(80) NOT NULL,
    effect_type      VARCHAR(80) NOT NULL,
    operation_id     VARCHAR(160) NOT NULL,
    status           VARCHAR(30) NOT NULL DEFAULT 'PENDING',
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, effect_type, operation_id)
);

CREATE INDEX ix_effect_ops_retry
ON business_operations (next_attempt_at, status);
```

Đây là **schema giảng dạy**, chưa có tất cả FK, index multi-tenant, encryption, retention partition, authorization, foreign-key business data hay audit constraints. `request_reference` phải trỏ tới **bản ghi yêu cầu thanh toán bất biến đã commit trong business database** (lưu merchant, authorization, amount/currency, operation type và những trường cần để gọi provider); effect worker tải dữ liệu từ đó. Nếu không có bảng request riêng, phải lưu **immutable request snapshot được bảo vệ** trong transaction tạo operation. **Không được** giả định delivery đã ACK còn giữ payload cho worker. Cần bổ sung cách kiểm tra provider result và payload digest, xử lý `FAILED_FINAL` và migration schema tương ứng với hệ thống thật.

### 8.1. Inbox insert và effect intent phải cùng transaction

```sql
BEGIN;

INSERT INTO consumer_inbox (tenant_id, consumer_group, event_id)
VALUES (:tenant_id, 'payment-capture', :event_id)
ON CONFLICT (tenant_id, consumer_group, event_id)
DO NOTHING;

-- Nếu inbox insert affected_rows = 1, tiếp tục:
-- 1. Xác minh requestId/amount/currency/schema và authorization.
-- 2. INSERT business_operations với unique business operation key.
-- 3. Nếu operation đã tồn tại: kiểm payload_digest/result.
-- 4. Chỉ khi operation thực sự mới: INSERT effect_outbox.
-- 5. Commit tất cả cùng transaction.

COMMIT;
-- Sau COMMIT mới consumer ACK RabbitMQ.
```

Tuy nhiên, một `eventId` mới có thể yêu cầu **operation đã tồn tại**. Khi ấy vẫn cần lưu inbox marker của event mới (sau khi xác minh operation/payload hợp lệ) để lần redelivery tiếp theo không tạo thêm công việc; không tự ghi một **outbox intent mới** chỉ vì event ID khác.

### 8.2. Unique constraint là cổng atomic dưới hai workers

Giả sử A và B đồng thời xử lý hai event IDs khác nhau nhưng đều có `(merchant-1,CAPTURE,pay-42)`. Cả hai có thể thấy `SELECT` trả “chưa có”, nhưng chỉ một transaction được insert business operation duy nhất. Worker còn lại phải kiểm **trạng thái của row đã commit và payload equivalence**; nếu conflict, không được chạy API.

**Không làm `SELECT exists → gọi gateway → INSERT marker`**. Khi hai threads chạy đồng thời, cả hai có thể qua `SELECT` rồi cùng gọi gateway trước khi unique constraint phát hiện cạnh tranh.

### 8.3. `PROCESSING` không phải `COMPLETED`

Một marker đã commit với `status=PROCESSING` chỉ chứng minh **có worker từng claim**, không chứng minh side effect hoàn tất. Nếu duplicate consumer thấy row và ACK event sau khi đã có durable outbox, đó là ACK của **trách nhiệm xử lý đã chuyển sang outbox**, không phải báo API cho khách rằng tiền đã thu. Cần phân biệt:

```text
EVENT_ACCEPTED      → inbox/outbox transaction committed
EFFECT_PROCESSING   → worker đã claim
PROVIDER_ACCEPTED   → provider nhận request (chưa chắc settled/delivered)
EFFECT_COMPLETED    → outcome đúng contract đã được chứng minh
EFFECT_UNKNOWN      → chưa đủ bằng chứng
```

API caller hoặc downstream khác chỉ nên nhận **business completed** khi state thực sự đạt trạng thái đó.

## 9. Payment idempotency: Authorization, Capture và Refund là các operation khác nhau

Một payment lifecycle có thể bao gồm:

```mermaid
flowchart LR
    ORDER["Order placed"] --> AUTH["AUTHORIZE<br/>authorizationRequestId=auth-42"]
    AUTH --> CAP1["CAPTURE<br/>captureRequestId=cap-1"]
    AUTH --> CAP2["CAPTURE<br/>captureRequestId=cap-2<br/>(nếu partial capture hợp lệ)"]
    CAP1 --> REF["REFUND<br/>refundRequestId=ref-9"]
```

Không dùng một key `orderId=order-42` cho cả authorization, capture và refund. Một order có thể có **nhiều captures hoặc refunds hợp lệ** theo provider/business contract. Nếu dùng `(merchantId, paymentId)` cho mọi refund, lần refund hợp lệ thứ hai có thể bị chặn sai.

### 9.1. Payment key contract

```json
{
  "eventId": "evt-42",
  "commandId": "cmd-capture-42",
  "merchantId": "merchant-7",
  "paymentRequestId": "cap-42",
  "operationType": "CAPTURE",
  "authorizationReference": "auth-provider-991",
  "amountMinor": 125000,
  "currency": "VND",
  "deadlineAt": "2026-11-28T12:00:00Z"
}
```

Khóa nội bộ ví dụ: `(merchant-7,CAPTURE,cap-42)`. Khóa gửi provider ví dụ: `"merchant-7:CAPTURE:cap-42"` **chỉ khi provider cho phép** định dạng và phạm vi tương ứng. `commandId`/`eventId` dùng chống message duplicate, nhưng **business effect** còn bị ràng buộc bởi `paymentRequestId`.

### 9.2. `amountMinor` và canonical request

Lưu số tiền bằng đơn vị nhỏ nhất **phù hợp currency** và quy tắc của provider, tránh số thực nhị phân. Đừng giả định mọi currency đều có hai chữ số thập phân. Khóa cùng nhưng khác amount/currency/merchant/payee phải là **conflict**, không trả “success” chỉ vì row đã có.

### 9.3. Provider idempotency semantics phải được kiểm chứng

Các provider có thể khác nhau về:

- Phạm vi khóa (account, endpoint, merchant, API operation).
- TTL/retention của cache hoặc request history.
- Trạng thái được trả khi cùng key đang `IN_PROGRESS`.
- Cách xử lý cùng key nhưng payload khác.
- Việc retry sau timeout hoặc mạng gián đoạn.
- Hỗ trợ status query theo provider request ID.
- Ý nghĩa `ACCEPTED`, `AUTHORIZED`, `CAPTURED`, `SETTLED`, `REFUNDED`.

Không thể tuyên bố “gửi cùng header là exactly-once” khi chưa xác minh hợp đồng provider. Idempotency cache của provider có thể hết hạn **trước** khi DLQ được re-drive; ứng dụng cần giữ record/ledger và đối soát nếu retry muộn.

## 10. Payment timeout: tại sao `UNKNOWN` là một kết quả thật

Một ví dụ thanh toán:

```mermaid
sequenceDiagram
    participant W as Capture worker
    participant G as Payment gateway
    participant DB as Application DB
    W->>DB: Claim op (merchant,CAPTURE,cap-42)
    DB-->>W: generation=12, status=PROCESSING
    W->>G: POST capture, key=cap-42
    G->>G: Execute CAPTURE successfully
    Note over W,G: HTTP response bị mất
    W->>DB: Persist UNKNOWN, reason=RESPONSE_LOST
    W->>G: Query status by key/reference
    G-->>W: CAPTURED, txn=txn-88
    W->>DB: Complete op with txn-88 (fenced)
```

Nếu worker nhận `SocketTimeoutException`, có ít nhất ba khả năng:

1. Request **chưa tới gateway**.
2. Gateway đã nhận nhưng **chưa thực hiện** hoặc đang xử lý.
3. Gateway đã **capture thành công**, chỉ response không quay lại.

Chỉ exception của Java client **không phân biệt được ba trường hợp**. Để không double charge:

- Ghi `UNKNOWN` bền vững, với `providerKey`, `operationId`, request correlation và deadline.
- Hỏi provider status API hoặc đối soát ledger/webhook đã xác thực.
- Chỉ retry theo **cùng idempotency key** nếu provider cho phép và nằm trong retention/hợp đồng.
- Nếu không có bằng chứng đủ, chuyển **manual review** chứ không phát request mới với UUID khác.
- Khi kết quả cuối được xác nhận, cập nhật `COMPLETED`/`FAILED_FINAL` với provider transaction ID và unique constraints.

**`UNKNOWN` không phải `FAILED_FINAL`** và cũng không phải lý do để ACK rồi bỏ không lưu trách nhiệm. Một worker có thể ACK một RabbitMQ delivery **sau khi** trạng thái UNKNOWN đã được lưu vào durable inbox/outbox mà reconciliation worker sở hữu.

### 10.1. Webhook từ gateway có thể đến trước response HTTP

Một số gateway trả kết quả bất đồng bộ qua webhook. Webhook `CAPTURED` có thể tới trước khi worker nhận HTTP response, hoặc được retry nhiều lần. Dùng `(provider, providerEventId)` để chống trùng webhook, đồng thời chuyển trạng thái payment operation dựa trên **paymentRequestId/provider transaction reference** với transaction/transition guard. Một webhook event ID đơn lẻ chưa bảo đảm đúng business operation nếu provider gửi **hai events khác nhau cùng báo một trạng thái**.

### 10.2. Không tạo refund tự động chỉ vì nghi double charge

Khi phát hiện nghi duplicate captures, đừng tự động refund một transaction bất kỳ nếu chưa đối soát. Hoàn tiền là **một side effect riêng**, có business/refund request ID và kiểm amount, beneficiary, authorization, ledger. Compensation cũng phải idempotent và có audit.

## 11. Idempotent payment result: từ provider đến business ledger

Payment operation record cần gắn kết với **trạng thái domain**, không chỉ cache response:

```text
operationId=cap-42
effectType=CAPTURE
state=COMPLETED
providerTransactionId=txn-88
amountMinor=125000
currency=VND
merchantId=merchant-7
resultVersion=1
```

Các bất biến ví dụ:

1. `(merchant, CAPTURE, captureRequestId)` là duy nhất.
2. `providerTransactionId` không bị ánh xạ sai tới hai internal captures khi provider cam kết uniqueness.
3. Kết quả cùng operation ID có cùng **amount, currency, payee, authorization**.
4. Duplicate consumer chỉ trả lại/ghi nhận **kết quả cũ**.
5. Lệnh refund mới có **refundRequestId riêng**, không reuse key capture.
6. `COMPLETED` không thể bị worker stale ghi ngược về `PENDING` hoặc `FAILED` vì timeout của một HTTP attempt cũ.

Với hệ thống tài chính, nên duy trì **append-only ledger/audit trail** cho các chuyển trạng thái quan trọng; một cột boolean “paid” không giải thích được hai captures, partial captures hoặc reversals.

## 12. Java/Spring AMQP: consumer nhận lệnh capture mà không gọi gateway ngay

Ví dụ dùng Spring Boot, Spring AMQP, Spring JDBC và PostgreSQL; Java 17 trở lên cho records/text blocks. Tầng RabbitMQ chỉ **xác minh danh tính và ghi ý định bền vững** trước khi trả về. Tầng worker xử lý side effect riêng (mục 13).

### 12.1. DTO và event identity

```java
public record CaptureRequested(
        String eventId,
        String tenantId,
        String merchantId,
        String paymentRequestId,
        String authorizationReference,
        long amountMinor,
        String currency) {}
```

Đây là DTO minh họa; với dữ liệu thực cần validate nonblank/format, currency/minor units theo ISO 4217/provider, authorization và quan hệ order/payment. Trong production, `tenantId`/`merchantId` cần được đối chiếu với nguồn gửi có quyền, không lấy nguyên header/body không xác thực làm khóa cô lập dữ liệu.

### 12.2. Service transaction: event marker + business operation + outbox intent

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.util.UUID;

@Service
public class CaptureIngressService {
    private final JdbcTemplate jdbc;

    public CaptureIngressService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    // Fingerprint phải canonicalize đúng các business fields và được
    // version hóa. Chỉ là hàm miền do ứng dụng phải tự định nghĩa.
    private String payloadDigest(CaptureRequested command) {
        return CanonicalPaymentFingerprint.sha256v1(command);
    }

    @Transactional
    public void acceptOnce(CaptureRequested command) {
        String tenant = command.tenantId();
        String eventId = command.eventId();
        String operationId = command.paymentRequestId();
        String digest = payloadDigest(command);

        int inboxInserted = jdbc.update("""
            INSERT INTO consumer_inbox(tenant_id, consumer_group, event_id)
            VALUES (?, 'payment-capture', ?)
            ON CONFLICT DO NOTHING
            """, tenant, eventId);

        if (inboxInserted == 0) {
            // Với marker + intent trong cùng transaction, marker đã
            // commit nghĩa là trách nhiệm nhận event đã được lưu.
            // Production: kiểm thêm event payload digest để phát hiện
            // cùng eventId nhưng nội dung bị sửa.
            return;
        }

        String providerKey = command.merchantId()
                + ":CAPTURE:" + operationId;
        int opInserted = jdbc.update("""
            INSERT INTO business_operations(
                tenant_id, effect_type, operation_id, request_reference,
                payload_digest,
                status, provider_key, attempts_used
            )
            VALUES (?, 'CAPTURE', ?, ?, ?, 'PENDING', ?, 0)
            ON CONFLICT (tenant_id, effect_type, operation_id)
            DO NOTHING
            """, tenant, operationId, command.paymentRequestId(),
            digest, providerKey);

        if (opInserted == 0) {
            String oldDigest = jdbc.queryForObject("""
                SELECT payload_digest FROM business_operations
                WHERE tenant_id=? AND effect_type='CAPTURE'
                  AND operation_id=?
                """, String.class, tenant, operationId);
            if (!digest.equals(oldDigest)) {
                throw new IdempotencyConflictException(
                    "Same payment request, different payload");
            }
            // Cùng operation đã được chấp nhận; không tạo outbox mới.
            return;
        }

        jdbc.update("""
            INSERT INTO effect_outbox(
                intent_id, tenant_id, effect_type, operation_id, status
            )
            VALUES (?, ?, 'CAPTURE', ?, 'PENDING')
            """, UUID.randomUUID(), tenant, operationId);
    }
}
```

`CanonicalPaymentFingerprint` và `IdempotencyConflictException` là các class **cần tự triển khai**. `payloadDigest` phải phản ánh merchant/account, operation, authorization, amount/currency và các trường định nghĩa cùng payment request; code chỉ thể hiện điểm tích hợp, **không tự cung cấp fingerprint**.

**Vì sao một event mới nhưng cùng operation lại không tạo outbox khác?** Vì operation key (business identity) đã có. Transaction vẫn lưu event marker mới vào inbox để lần giao lại không phải lặp công việc, nhưng không tăng số tác vụ capture được thực thi.

**Điểm cần nhớ:** `command.paymentRequestId()` chỉ là `request_reference` hợp lệ nếu **một bản ghi payment request bất biến đã tồn tại và được xác thực** dưới tenant/merchant tương ứng; ở ứng dụng thật phải kiểm FK/business key hoặc ghi snapshot trong cùng transaction. Mã mẫu cũng chưa đối chiếu **cùng eventId nhưng khác event payload**: production nên bổ sung canonical event digest vào inbox và kiểm khi conflict, không bỏ qua payload mâu thuẫn. `IdempotencyConflictException` phải là unchecked exception (hoặc cấu hình `rollbackFor`) để Spring rollback transaction theo chủ đích. Outbox row có thể được worker xử lý nhiều lần (do crash/lease); bảng operation và external key vẫn là nơi bảo vệ side effect. Nếu `acceptOnce` ném exception, transaction phải rollback cả inbox marker; không đánh dấu event đã nhận rồi làm mất intent.

### 12.3. Spring `@RabbitListener`

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class CaptureRequestedListener {
    private final ObjectMapper mapper;
    private final CaptureIngressService ingress;

    public CaptureRequestedListener(
            ObjectMapper mapper, CaptureIngressService ingress) {
        this.mapper = mapper;
        this.ingress = ingress;
    }

    @RabbitListener(queues = "payments.capture.commands")
    public void handle(Message message) throws Exception {
        String messageId =
                message.getMessageProperties().getMessageId();
        CaptureRequested command = mapper.readValue(
                message.getBody(), CaptureRequested.class);

        if (messageId == null ||
                !messageId.equals(command.eventId())) {
            throw new InvalidEventException(
                    "Missing/mismatching stable eventId");
        }

        // Method bean khác: @Transactional proxy có hiệu lực.
        ingress.acceptOnce(command);
        // Spring AcknowledgeMode.AUTO: return sau transaction commit;
        // container mới ACK delivery khi method thành công.
    }
}
```

`InvalidEventException` là kiểu lỗi ứng dụng. Ví dụ giả định Spring `AcknowledgeMode.AUTO`, Jackson converter/config phù hợp, listener ở vhost đúng. Với lỗi không parse được hoặc không hợp lệ, container cần **error handler/retry policy hữu hạn** hoặc `AmqpRejectAndDontRequeueException` để đưa tới quarantine đã cấu hình; không được `requeue=true` vô hạn.

Spring **`AcknowledgeMode.AUTO` khác AMQP `autoAck=true`**. Ở chế độ AUTO, container quyết định ACK khi listener trả về thành công; không gọi `basicAck` thêm trong cùng listener. Nếu listener fire-and-forget async rồi return sớm **trước DB commit**, hệ thống có thể mất công việc khi Pod chết; hãy giữ transaction ngắn và hoàn tất trước return.

### 12.4. Mô hình không cần outbox khi effect cùng một DB

Nếu consumer chỉ cập nhật bảng invoice trong chính PostgreSQL chứa inbox:

```sql
BEGIN;
INSERT INTO processed_events(consumer_group, event_id)
VALUES ('invoice', :event_id)
ON CONFLICT DO NOTHING;

-- Nếu marker mới:
--   INSERT invoice với unique business key;
--   kiểm amount/currency;
--   update projection nếu version hợp lệ;
-- tất cả nằm trong CÙNG transaction.

COMMIT;
-- ACK sau commit.
```

Khi effect và marker cùng DB transaction, duplicate redelivery sau commit sẽ thấy marker và không tạo invoice mới. Nhưng nếu invoice insert và marker commit **riêng**, crash giữa hai transaction vẫn có thể gây mất hoặc lặp side effect.

## 13. Effect worker gọi payment gateway với key ổn định

Một outbox worker chọn operation `PENDING`/`RETRY_READY`, **claim atomic** rồi gọi gateway. Không gọi API khi chưa có quyền claim, cũng không giữ DB transaction mở suốt HTTP request.

### 13.1. Atomic claim có lease và generation

```sql
-- PostgreSQL, khái niệm :bind params.
-- Cần thêm maxAttempts/deadline/nextAttemptAt constraints ở production.
UPDATE business_operations
SET status = 'PROCESSING',
    attempts_used = attempts_used + 1,
    lease_owner = :worker_id,
    lease_until = now() + INTERVAL '45 seconds',
    generation = generation + 1,
    updated_at = now()
WHERE tenant_id = :tenant_id
  AND effect_type = 'CAPTURE'
  AND operation_id = :operation_id
  AND (
      status IN ('PENDING', 'RETRY_READY')
      OR (status = 'PROCESSING' AND lease_until < now())
  )
  AND (next_attempt_at IS NULL OR next_attempt_at <= now())
  AND (deadline_at IS NULL OR deadline_at > now())
RETURNING provider_key, attempts_used, generation, status;
```

Nếu không trả row, worker không có quyền chạy side effect. Nếu trả row, `generation` là fencing token. **Tăng `attempts_used` lúc claim** có nghĩa crash ngay sau claim vẫn tính một attempt: đây là lựa chọn safety/liveness cần ghi rõ.

### 13.2. Provider interface có bốn kết quả

```java
public interface PaymentGateway {
    GatewayResult capture(
            String authorizationReference,
            long amountMinor,
            String currency,
            String idempotencyKey) throws Exception;

    GatewayResult lookup(
            String idempotencyKey) throws Exception;
}

public record GatewayResult(
        GatewayState state,
        String providerTransactionId) {}

public enum GatewayState {
    CAPTURED, PENDING, NOT_FOUND, FAILED_PERMANENT
}
```

Những API này là **interface miền minh họa**, không phải một payment SDK cụ thể. `NOT_FOUND` **không luôn chứng minh capture chưa xảy ra**: provider có thể cập nhật trạng thái chậm, API lookup có eventual consistency, hoặc key đã hết retention. Chỉ retry khi hợp đồng provider cho phép kết luận an toàn.

### 13.3. Worker pseudocode: không đánh đồng timeout với failure

```java
void runCapture(OperationKey key) {
    Lease lease = operations.claimIfReady(key);
    if (lease == null) {
        return;  // already done / leased / not due / deadline
    }
    try {
        GatewayResult result = gateway.capture(
                lease.authorizationReference(),
                lease.amountMinor(),
                lease.currency(),
                lease.providerKey()); // không đổi qua retries

        switch (result.state()) {
            case CAPTURED ->
                operations.completeIfGenerationMatches(
                        lease, result.providerTransactionId());
            case PENDING ->
                operations.markUnknownForReconciliation(lease);
            case NOT_FOUND ->
                operations.markUnknownForReconciliation(lease);
            case FAILED_PERMANENT ->
                operations.failFinalIfGenerationMatches(lease);
        }
    } catch (java.net.SocketTimeoutException
             | java.net.SocketException ambiguous) {
        operations.markUnknownForReconciliation(lease);
    } catch (Exception failure) {
        // Phân loại từng gateway exception:
        // không phải mọi 5xx đều chắc chắn chưa gây side effect.
        operations.scheduleOrReconcileIfCurrent(lease, failure);
    }
}
```

`OperationKey`, `Lease`, `operations` và `gateway` là các thành phần ứng dụng **phải tự cài đặt** với timeout, retry/backoff, `maxAttempts`, trạng thái bền vững, payload validation, metrics, error classification và transaction. Pseudocode nhấn mạnh **idempotency key bất biến, fencing và trạng thái UNKNOWN**.

**Lưu ý quan trọng:** nếu cùng key đang `PROCESSING` mà lease hết, worker thế hệ mới phải **tra cứu external status trước khi phát lại** nếu lần trước có thể đã chạm provider. Fencing chỉ chặn **DB updates của worker cũ**, không chặn một HTTP request cũ đã gửi đi; vì thế external idempotency vẫn cần.

### 13.4. Stale worker sau lease timeout

```text
Worker A claims pay-42 generation=12, gọi gateway chậm.
Lease hết; Worker B claims generation=13.
Worker A nhận kết quả CAPTURED, cố DB update generation=12 → 0 rows.
Worker B tra trạng thái provider bằng cùng key và ghi CAPTURED với gen=13.
```

Không nên để B **capture bằng key mới**, vì gateway đã có thể thực hiện capture của A. B cần idempotency/status query; nếu provider không bảo đảm, chuyển `UNKNOWN`/manual reconciliation theo policy.

## 14. Retry, DLQ và vòng đời của payment operation

Retry một **message delivery** và retry **external capture operation** không phải cùng nghĩa. Một event có thể được broker giao hai lần, nhưng chỉ có một business operation cần xử lý; một external capture operation có thể cần nhiều lần **status queries** thay vì nhiều lần capture.

### 14.1. Quy tắc retry hữu hạn

```text
retry(paymentOperation) khi:
  lỗi được phân loại retryable
  AND operation chưa COMPLETED/FAILED_FINAL
  AND attemptsUsed < maxAttempts
  AND now < deadline
  AND provider idempotency vẫn có hiệu lực / có cách reconcile
  AND retry scheduler còn capacity
```

Nếu gateway HTTP timeout sau request, đây là **ambiguity**, thường phải **reconcile** trước. Nếu business deadline hết nhưng outcome vẫn UNKNOWN, cần manual owner; không tự coi là chưa thu tiền rồi thử một payment mới.

### 14.2. Dead-lettering là chuyển tuyến lỗi, không phải xác nhận effect chưa xảy ra

Source queue có thể khai báo `x-dead-letter-exchange` và `x-dead-letter-routing-key`, để message `basicReject(tag,false)` tới DLQ. Nhưng:

- DLQ chứa message lỗi **không chứng minh** gateway chưa charge.
- Source message được ACK **không chứng minh** đã charge.
- Publisher confirm ACK **không chứng minh** consumer đã thực hiện payment.
- `x-death.count` **không phải** số lần payment capture.
- Re-drive cùng event phải giữ **business operation key** và đối soát trạng thái.

Dead-lettering mặc định còn có **giới hạn độ tin cậy khi internal republish**; với dữ liệu quan trọng cân nhắc durable error cases hoặc quorum at-least-once dead-lettering theo điều kiện/version hỗ trợ. Không trộn terminal `FAILED_FINAL` với `UNKNOWN`.

### 14.3. Manual re-drive có audit

Một operation đã `FAILED_FINAL` chỉ được thử lại nếu owner phê duyệt sau khi sửa lỗi nguyên nhân. Lưu `retryEpoch`, policy version, operator, reason và giữ **business operation ID**; nếu có **một operation mới hợp lệ** (ví dụ refund), tạo **operation ID/type mới** theo hợp đồng domain, không tái sử dụng capture ID để che dấu lịch sử.

## 15. Thông báo: xác định “gửi một lần” theo mục đích, người nhận và lần phát

Thông báo có nhiều kênh (email, SMS, mobile push, in-app). Một event `OrderShipped` có thể tạo **một email**, **một push notification** và một record trong **notification center**. Cùng user nhận ba effects này là hợp lệ; cùng welcome email gửi hai lần từ cùng campaign có thể không hợp lệ.

### 15.1. Không dùng chỉ `userId` làm dedup key

```text
user-42:
  WELCOME campaign=2026-Q4, channel=EMAIL
  PASSWORD_RESET requestId=reset-77, channel=EMAIL
  ORDER_SHIPPED eventId=evt-99, channel=PUSH
  PAYMENT_REMINDER scheduledOccurrence=2026-11-28, channel=SMS
```

Chặn mọi thông báo sau lần đầu vì `userId=user-42` là **sai nghiệp vụ**. Ngược lại, chỉ chống trùng bằng `messageId` có thể bỏ lọt hai events khác ID đều yêu cầu welcome email cùng campaign.

### 15.2. Bảng thiết kế operation key cho thông báo

| Mục đích | Operation key gợi ý | Lưu ý |
| --- | --- | --- |
| Welcome email theo campaign | `(tenant, user, campaign, WELCOME, EMAIL)` | Định nghĩa thay template có được gửi lại không |
| Reset password | `(tenant, resetRequestId, EMAIL)` | Hai reset requests khác nhau có thể hợp lệ |
| Order shipped | `(tenant, orderId, shipmentId, SHIPPED, channel, recipient)` | Một order có thể có nhiều shipments |
| Payment receipt | `(tenant, paymentRequestId, RECEIPT, channel, recipient)` | Không phát lại khi broker redeliver |
| Daily reminder | `(tenant, reminderId, occurrenceDate, channel)` | Ngày/lần lịch mới là operation mới |
| SMS OTP | `(tenant, challengeId, channel, recipient)` | Hạn dùng ngắn, không giữ mã thô trong logs |
| Web push campaign | `(tenant, campaignId, audienceMemberId, pushType)` | Retry đến nhiều devices cần device/message scope |
| In-app activity record | `(tenant, eventId, notificationType, recipientId)` | Unique DB row bảo vệ insert |

**Không gộp tất cả channel vào một marker** khi email và push là hai nghĩa vụ khác nhau; nhưng cũng **không tạo cùng notificationId mới** mỗi khi retry gửi cùng email.

### 15.3. “Đã gửi” có nhiều tầng kết quả

```text
PENDING → SENDING → PROVIDER_ACCEPTED → DELIVERED (nếu có receipt)
                   ├───────────────→ BOUNCED
                   └───────────────→ UNKNOWN (timeout/lost receipt)
```

- `PROVIDER_ACCEPTED`: provider đã tiếp nhận yêu cầu, chưa chắc email/SMS đến được user.
- `DELIVERED`: nhận callback/receipt theo semantics provider; một số email chỉ báo đã chuyển tới server nhận.
- `OPENED`/`READ`: tracking hoặc hành vi người dùng, **không** phải chứng cứ mọi user đều đọc.
- `UNKNOWN`: không biết send request đã được provider nhận chưa; không mặc định retry bằng send ID mới.

Nếu business requirement là **“chỉ tạo một email send request”**, có thể đánh dấu completed ở `PROVIDER_ACCEPTED`. Nếu requirement là **“đảm bảo thông báo đến”**, cần receipt/reconciliation và retry policy riêng, chấp nhận tính không chắc chắn của kênh thông báo. Không ghi `DELIVERED=true` chỉ từ RabbitMQ ACK.

## 16. Email/SMS không hỗ trợ idempotency: lựa chọn rủi ro có ý thức

Một số provider có API idempotency theo message ID; một số chỉ cung cấp `send` và trả **provider message ID**; SMTP thuần không có giao thức chống gửi trùng nghiệp vụ end-to-end. Khi mạng mất phản hồi sau send, **không thể vừa đảm bảo chắc chắn không gửi trùng, vừa đảm bảo chắc chắn không bỏ sót** nếu không có cách xác minh provider đã nhận.

### 16.1. Hai chính sách khác nhau

| Chính sách | Hành vi khi send result UNKNOWN | Lợi ích | Rủi ro |
| --- | --- | --- | --- |
| **Thiên at-most-once** | Không gửi lại tự động khi chưa thể đối soát | Giảm trùng thông báo | Có thể bỏ sót thông báo |
| **Thiên at-least-once** | Retry bounded sau timeout | Tăng xác suất được gửi | Có thể gửi trùng |
| **Provider idempotency + status API** | Query/retry cùng key theo contract | Cân bằng tốt hơn | Phụ thuộc provider semantics/retention |
| **Manual review** | Giữ `UNKNOWN` và nhờ người xử lý | Phù hợp nội dung nhạy cảm | Tăng thời gian/công vận hành |

Ví dụ thông báo khuyến mãi có thể chấp nhận một số trường hợp gửi trùng hơn thông báo chứa mã OTP; OTP yêu cầu thêm **expiry, rate limiting, attempt budget và chống lộ bí mật**. Không có một chính sách phù hợp mọi thông báo.

### 16.2. Đừng nhầm RFC Message-ID với provider dedup contract

Gán cùng email `Message-ID` header có thể hữu ích cho đối soát/tracing, nhưng **không bảo đảm** các mail servers hoặc provider sẽ tự động bỏ email được gửi lần hai. Chỉ coi một API idempotent khi **tài liệu/provider contract xác nhận rõ**.

### 16.3. Mẫu workflow thông báo an toàn ở mức nội bộ

```mermaid
flowchart TB
    E["RabbitMQ OrderShipped"] --> T["DB transaction"]
    T --> U["UNIQUE notification intent<br/>recipient+shipment+purpose+channel"]
    U --> O["Notification outbox"]
    O --> W["Send worker"]
    W --> P{"Provider outcome"}
    P -->|Accepted + providerId| A["Persist PROVIDER_ACCEPTED"]
    P -->|Permanent reject| F["Persist FAILED_FINAL"]
    P -->|Lost response| Q["Persist UNKNOWN"]
    Q --> R["Status lookup / reconcile<br/>hoặc policy retry hữu hạn"]
    R --> A
    R --> F
```

Không ACK input trước khi DB transaction lưu notification intent. Khi outbox worker gửi email nhưng process chết trước khi lưu provider result, intent vẫn chờ/UNKNOWN; nếu không có external idempotency, không được hứa sẽ không bao giờ gửi trùng.

### 16.4. Nội dung thông báo thay đổi giữa các retries

Một message `ORDER_SHIPPED` gửi email ngày hôm nay nhưng retry ba ngày sau có thể sử dụng template khác hoặc thông tin shipping đã đổi. Phải quyết định:

- **Snapshot content lúc tạo intent** và retry **đúng cùng nội dung**.
- Hay **render content mới** theo trạng thái hiện tại, được coi là **một operation mới** có semantics rõ?

Với hóa đơn/biên lai, thường cần giữ **snapshot/phiên bản nội dung chính xác** cho audit; với reminder theo trạng thái hiện tại, có thể hủy tác vụ cũ khi không còn cần thiết. Không thay payload dưới cùng một idempotency key mà không có quyết định nghiệp vụ.

## 17. Java/Spring AMQP: tạo notification intent bằng unique constraint

Ví dụ PostgreSQL định danh một thông báo cụ thể:

```sql
CREATE TABLE notification_intents (
    notification_id     UUID PRIMARY KEY,
    tenant_id           VARCHAR(80) NOT NULL,
    recipient_id        VARCHAR(120) NOT NULL,
    source_reference    VARCHAR(160) NOT NULL,
    purpose             VARCHAR(80) NOT NULL,
    channel             VARCHAR(30) NOT NULL,
    template_version    VARCHAR(60) NOT NULL,
    payload_reference   VARCHAR(160),
    status              VARCHAR(40) NOT NULL DEFAULT 'PENDING',
    provider_message_id VARCHAR(160),
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (
        tenant_id, recipient_id, source_reference, purpose, channel
    )
);
```

`source_reference` có thể là `shipmentId`, `paymentRequestId` hoặc `scheduledOccurrenceId` tùy mục đích. Nếu business muốn **gửi template version mới như một notification riêng**, phải xác định lại unique key; không đơn giản thêm `template_version` rồi vô tình gửi trùng email khi deploy.

### 17.1. Service Spring tạo intent

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.util.UUID;

@Service
public class NotificationIntentService {
    private final JdbcTemplate jdbc;

    public NotificationIntentService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void scheduleOrderShipped(
            String tenant, String eventId,
            String recipientId, String shipmentId,
            String templateVersion) {

        int marker = jdbc.update("""
            INSERT INTO consumer_inbox(tenant_id, consumer_group, event_id)
            VALUES (?, 'shipment-notifications', ?)
            ON CONFLICT DO NOTHING
            """, tenant, eventId);
        if (marker == 0) {
            return; // cùng event đã tạo durable intent trước đó
        }

        jdbc.update("""
            INSERT INTO notification_intents(
                notification_id, tenant_id, recipient_id,
                source_reference, purpose, channel, template_version
            )
            VALUES (?, ?, ?, ?, 'ORDER_SHIPPED', 'EMAIL', ?)
            ON CONFLICT (
                tenant_id, recipient_id, source_reference, purpose, channel
            ) DO NOTHING
            """,
            UUID.randomUUID(), tenant, recipientId,
            shipmentId, templateVersion);
    }
}
```

`notification_intents` tự đóng vai trò **durable work queue** cho send worker, hoặc tạo một outbox row bổ sung **trong cùng transaction** nếu dùng kiến trúc relay riêng. Việc retry email không cần tạo notification intent ID mới. Mã chỉ minh họa dedup logic; triển khai production cần **kiểm same-key payload conflict**, customer preferences, privacy, template/snapshot, indexes, due-time và lease/fencing.

### 17.2. Trước khi gửi có nên kiểm opt-out không?

Cần tuân thủ loại notification và quy tắc pháp lý/nghiệp vụ:

- Marketing emails/SMS: kiểm opt-in/opt-out và suppression list theo chính sách hiện hành **tại thời điểm send** nếu yêu cầu.
- Transactional notification: xác định yêu cầu thông báo bắt buộc, ngôn ngữ, lựa chọn kênh và retention.
- OTP/password reset: kiểm **challenge còn hiệu lực**, rate limit và không lộ OTP trong logs.
- Webhooks tới khách hàng: kiểm subscription/callback URL còn hiệu lực và các điều kiện bảo mật.

Nếu người dùng đã hủy đăng ký, worker có thể hoàn tất intent ở trạng thái **`SUPPRESSED`**, một terminal business result hợp lệ, không phải “email đã gửi thành công”. Duplicate event nên trả lại trạng thái SUPPRESSED thay vì cố gửi lại.

### 17.3. Consumer ACK sau khi tạo intent, không sau khi email đến nơi

```text
RabbitMQ OrderShipped
  → Spring @RabbitListener
  → notification_intents INSERT ... ON CONFLICT
  → COMMIT
  → Spring AUTO ACK delivery
  → Send worker xử lý notification intent sau đó
```

Hệ thống đã **chuyển giao trách nhiệm bền vững** sang database. API tracking/UX phải phân biệt `NOTIFICATION_SCHEDULED`, `PROVIDER_ACCEPTED`, `DELIVERED`, `FAILED_FINAL` và `UNKNOWN`.

## 18. Webhook: một event có nhiều subscribers và nhiều delivery attempts

Một service phát webhook cho khách hàng có hai chiều lũy đẳng:

1. **Nhận webhook từ provider**: cùng provider event có thể được gửi nhiều lần → dedup khi apply nghiệp vụ.
2. **Gửi webhook tới subscribers**: cùng domain event có thể phải gửi tới nhiều subscriptions; một subscriber có thể nhận retry nhiều lần.

### 18.1. Webhook inbound

```text
Provider: payments-gateway-A
Account: merchant-7
ProviderEventId: gateway-event-991
```

Khóa xử lý inbound hợp lý: `(provider, account, providerEventId)`. Nhưng nếu provider phát hai event IDs khác nhau cùng báo `CAPTURED` của `providerTransactionId=txn-42`, business operation phải kiểm trạng thái capture để không ghi ledger hai lần.

**Security:** xác minh signature/timestamp/replay window theo provider trước khi tin event ID và account. Signature valid **không tự cung cấp** durable dedup hoặc business idempotency; vẫn cần DB uniqueness/transition guards.

### 18.2. Webhook outbound

```text
domainEventId=evt-42
subscriptionId=sub-A -> deliveryIntentId=(sub-A,evt-42)
subscriptionId=sub-B -> deliveryIntentId=(sub-B,evt-42)
```

Đây là **hai effects hợp lệ**, không phải trùng. Khi `sub-A` trả HTTP 503, retry chỉ thuộc **delivery intent của A**; không phát lại tới B chỉ vì retry A. Giữ `deliveryId` ổn định qua HTTP attempts, gắn `attemptNumber`/timestamp riêng cho tracing; không tùy tiện đổi domain event ID.

### 18.3. Giao thức giữa hai hệ thống

| Hợp đồng webhook | Cách kiểm |
| --- | --- |
| Sender có delivery ID ổn định | Retry giữ cùng `deliveryId` |
| Receiver dedup | Unique `(sender, deliveryId)` hoặc `(provider,eventId)` |
| Receiver ACK HTTP | Chỉ trả success sau durable inbox/commit phù hợp |
| Payload authenticity | Signature/TLS/secret rotation |
| HTTP timeout | Sender có thể retry; receiver phải idempotent |
| Permanent 4xx | Policy stop/quarantine/manual review, không retry vô hạn |
| Backoff/rate limit | Bounded retries, jitter, dead-letter delivery intent |
| Multiple subscribers | Per-subscriber scope, không dedup xuyên subscription |

**HTTP 200 của webhook receiver không nhất thiết bằng “nghiệp vụ đã hoàn thành”** nếu receiver chỉ ACK sau khi ghi durable inbox. Hai phía phải thống nhất rõ semantics.

### 18.4. SSRF, quyền truy cập và retries

Webhook sender không nên cho người không được phép đặt callback URL rồi gửi tới địa chỉ nội bộ. Dùng allowlist/validation DNS/IP, TLS, secret management và timeouts, không làm lỏng các kiểm soát này khi retry. Một retry storm cũng có thể làm cạn outbound sockets hoặc ảnh hưởng các subscribers khác; áp **per-subscription concurrency/rate caps**.

## 19. Những tác dụng phụ khác: tồn kho, điểm thưởng, quota, file và analytics

Không phải hiệu ứng nào cũng giống thanh toán. Một số phép gán trạng thái mang tính lũy đẳng tự nhiên; phép cộng/trừ thì thường **không lũy đẳng** nếu thực hiện lại.

### 19.1. Phép gán trạng thái so với phép cộng dồn

```sql
-- Có thể lũy đẳng nếu version/state là hợp đồng chính xác:
UPDATE shipping_projection
SET status = 'DELIVERED'
WHERE shipment_id = :shipment_id
  AND current_version = :expected_version;

-- Không lũy đẳng nếu message bị xử lý lại:
UPDATE loyalty_wallet
SET points = points + 100
WHERE account_id = :account_id;
```

`SET status='DELIVERED'` hai lần có vẻ lũy đẳng, nhưng có thể **ghi lùi trạng thái** nếu event `DELIVERED` đến sau `RETURNED`. Muốn thật sự đúng đắn, cần version/transition guards, không chỉ dựa vào thao tác `SET` lặp lại.

### 19.2. Loyalty grant: dùng ledger và unique nguồn phát

```sql
CREATE TABLE loyalty_grants (
    grant_id         UUID PRIMARY KEY,
    account_id       VARCHAR(120) NOT NULL,
    source_type      VARCHAR(80) NOT NULL,
    source_id        VARCHAR(160) NOT NULL,
    rule_id          VARCHAR(80) NOT NULL,
    points           INTEGER NOT NULL,
    UNIQUE (account_id, source_type, source_id, rule_id)
);
```

Thực hiện **insert grant ledger + update aggregate wallet** trong cùng DB transaction, và chỉ cộng points khi insert thực sự tạo row mới. Nếu consumer redeliver `OrderPaid`, row unique đã có nên không cộng tiếp. Nếu công ty cho phép **hai grants khác nhau** cho cùng order từ hai promotions, `rule_id`/grant occurrence phải phân biệt đúng.

### 19.3. Inventory reservation/fulfillment

Một đơn có thể được giữ hàng (`RESERVE`), xác nhận xuất kho (`COMMIT`) và hoàn (`RELEASE`) theo các bước khác nhau. Key:

```text
(warehouseId, RESERVE, reservationId)
(warehouseId, COMMIT, fulfillmentId)
(warehouseId, RELEASE, releaseRequestId)
```

Đừng dùng một key `productId` hoặc `orderId` cho mọi tăng/giảm tồn kho. Đối với source version và concurrent reservations, thêm optimistic locking/stock invariant (`available >= requested`) và transaction. Lũy đẳng không thay thế kiểm tra **không âm kho** hoặc chống hai reservations vượt capacity.

### 19.4. Analytics counters

Một event được giao lại hai lần, nếu mỗi lần consumer `counter++` thì kết quả bị cộng gấp đôi. Có thể lưu `(consumerGroup,eventId)` unique marker và update aggregate trong **cùng transaction**; hoặc dùng stream processor có semantics state store/dedup được kiểm chứng. Các chỉ số có thể tái tính (rebuild) cần tách scope khỏi side effects không thể đảo ngược.

### 19.5. Tệp lớn, search index và hệ thống tài liệu

Khi message chỉ chứa `objectKey` trỏ tới object storage:

- `PUT` cùng object key có thể **thay thế** nội dung cũ; chỉ an toàn nếu version/ETag/content digest phù hợp.
- `CREATE` tệp mới với random filename mỗi retry có thể để lại nhiều bản.
- Search indexing theo `(documentId, version)` với upsert/conditional version có thể cho phép replay idempotent.
- Xóa object hoặc gửi lệnh hủy có thể phải kiểm **trạng thái hiện hành** và ownership trước khi lặp lại.

Một phương thức HTTP `PUT` được mô tả là idempotent ở cấp giao thức không tự bảo đảm side effect nghiệp vụ **đúng** nếu server tăng counter/log charge mỗi lần gọi hoặc object version thay đổi ngoài mong đợi. Kiểm tính lũy đẳng **tại hệ thống đích và business invariant**.

## 20. Operation key và thứ tự sự kiện: hai bài toán độc lập

Chống duplicate không đồng nghĩa giữ causal order. Xét:

```text
order-42 version 8 = PAID   (eventId=evt-8)
order-42 version 9 = SHIPPED (eventId=evt-9)
```

Nếu `evt-9` được giao trước `evt-8`, cả hai **đều là event mới** đối với event dedup. Một consumer chỉ kiểm marker có thể cập nhật `SHIPPED` rồi `PAID`, làm order bị ghi lùi. Với projection cần thứ tự:

```sql
UPDATE order_projection
SET status = :incoming_status,
    version = :incoming_version
WHERE order_id = :order_id
  AND version = :incoming_version - 1;
```

### 20.1. Khi version gap

Nếu DB đang version 7 nhưng nhận version 9:

1. Không apply 9 lên state 7.
2. Lưu 9 vào **durable hold/inbox** với key `(orderId, version)` trong DB transaction.
3. ACK RabbitMQ delivery **sau durable handoff**.
4. Khi version 8 đến, apply 8 rồi replay 9 từ inbox.
5. Nếu thiếu 8 quá lâu, đối soát source/outbox theo deadline, không requeue nóng vô hạn.

Nếu consumer giữ 9 unacked với `prefetch=1` trong khi 8 nằm **sau nó trong cùng queue**, có thể tự gây bế tắc. Durable hold là một phương án giúp giải phóng delivery mà không mất event.

### 20.2. Rebuild projection không có nghĩa gửi lại payment

Khi tạo projection mới từ lịch sử, có thể dùng:

```text
projectionScope = orders-report-v2-rebuild
eventId = evt-8
```

Việc apply lại events vào **projection scope mới** là hợp lệ. Nhưng **không chạy lại capture/email** vốn đã hoàn thành chỉ vì rebuild; external effect scope phải giữ nguyên hoặc được tách khỏi replay pipeline.

### 20.3. Single Active Consumer không đủ bảo toàn business effects

SAC chỉ giới hạn **một active consumer registration** cho một queue. `prefetch>1`, async workers và external APIs vẫn có thể xử lý song song. Failover vẫn có redelivery. Vì thế cần **unique operation key, state machine, version check và idempotency**, ngay cả khi queue bật SAC.

## 21. Retention: thời gian tồn tại của chứng cứ idempotency

Nếu `business_operations` hoặc `processed_events` bị xóa quá sớm, một message trong DLQ được re-drive nhiều tuần sau có thể được xem là **một operation hoàn toàn mới**.

```text
T0     Capture cap-42 hoàn thành, marker đã commit.
T0+7d  Cleanup xóa marker.
T0+21d Operator re-drive DLQ chứa evt-42.
        Consumer không còn marker → nguy cơ capture lại.
```

Đặt retention phù hợp **cửa sổ replay và vòng đời tác vụ**, không chỉ TTL của work queue.

### 21.1. Những khoảng thời gian cần so sánh

| Nguồn | Có thể đưa operation cũ trở lại khi nào? |
| --- | --- |
| RabbitMQ redelivery | Khi consumer crash/reconnect hoặc queue failover |
| Publisher outbox | Khi confirm unknown/replay sau outage |
| Retry queues | Sau TTL/backoff/deadline |
| DLQ/manual re-drive | Sau vài ngày, tuần, hoặc theo quy trình hỗ trợ |
| Batch import/rebuild | Có thể sau nhiều tháng/năm |
| External provider | Idempotency retention, settlement/audit window theo hợp đồng |
| Legal/compliance requests | Có chính sách lưu/truy xuất riêng |

**Không nhất thiết phải lưu mọi processed marker vô hạn.** Có thể giữ **business operation ledger** lâu hơn, archive/tombstone scoped keys hoặc buộc old-message manual review khi vượt supported replay window. Với thông báo marketing, retention có thể ngắn hơn financial operations; nhưng cần cân nhắc chiến dịch được re-run hoặc operator re-drive sau sự cố.

### 21.2. TTL của provider key khác TTL của idempotency DB

Một payment gateway có thể chỉ giữ request idempotency key trong một khoảng thời gian xác định. Nếu DB của ứng dụng nhớ `cap-42` 180 ngày, nhưng provider chỉ dedup 24 giờ theo hợp đồng của nó, retry external call ngày thứ 30 **không còn được bảo vệ bởi provider**. Ứng dụng phải dựa trên **ledger/status lookup/đối soát hoặc manual approval**, không tiếp tục gửi request rồi giả định cache của provider sẽ chặn.

### 21.3. Key scope thay đổi khi nâng cấp service

Nếu database key là `(consumerGroup,eventId)` và release đổi tên consumer group, marker cũ có thể không còn khớp. Tách **stable effect identity** khỏi Pod/deployment version. Nếu rebuild một projection mới thì cố ý dùng scope mới, nhưng không để việc đổi tên class/queue ngầm reset idempotency cho thanh toán.

## 22. Duplicate delivery, retries và backpressure

Một đợt broker resource alarm hoặc downstream outage có thể khiến retry rate tăng rất nhanh. Duplicates bản thân không luôn gây hại nếu consumer idempotent, nhưng vẫn chiếm **network, CPU, DB unique index locks, provider API quota và queue replication storage**.

### 22.1. Giới hạn tải song song

| Thành phần | Giới hạn cần có |
| --- | --- |
| RabbitMQ consumer | Prefetch và thread concurrency theo DB/provider capacity |
| Outbox/effect worker | Claim batch size, leases, in-flight provider calls |
| Gateway adapter | Connection pool, timeouts, rate limit, circuit breaker |
| Retry scheduler | Max attempts, deadline, exponential backoff + jitter |
| Outbox/inbox | Count/bytes quotas, oldest age alerts |
| DLQ/quarantine | Retention, owner triage, max backlog age |
| Publisher | Publisher confirms, bounded in-flight publishes và returns |

Đừng mở vô hạn connections khi RabbitMQ gửi `connection.blocked`. Giảm intake/publishing rate, giữ accepted work trong durable store có quota, và nâng tốc độ trở lại từ từ khi broker phục hồi.

### 22.2. Hạn chế nested retries

```text
Spring Retry: 3 attempts / listener invocation
HTTP client: 3 attempts / gateway call
Broker delayed retry: 4 message rounds

Worst-case requests nếu các tầng độc lập:
  3 × 3 × 4 = 36 outbound attempts
```

Nếu một operation cần `maxBusinessAttempts=5`, phải định nghĩa **đếm attempt ở tầng nào** và giới hạn tổng; đừng để mỗi tầng tự đếm riêng mà bỏ qua chi phí thực tế.

### 22.3. Dừng retry không đồng nghĩa xóa sự kiện

Khi hết attempts/deadline hoặc xảy ra permanent conflict:

- Lưu `FAILED_FINAL`, `UNKNOWN` hoặc `MANUAL_REVIEW` theo semantics.
- Thông báo owner, giữ correlation/provider IDs và reason.
- Chỉ ACK source sau khi result/terminal case/handoff bền vững.
- Đừng gọi `basicNack(tag,false,true)` vô hạn cho poison event.
- Không tự purge DLQ để giảm dashboard alerts.

## 23. Kiến trúc nhiều consumer groups: mỗi tác dụng phụ có owner riêng

```mermaid
flowchart TB
    EX["orders.events<br/>OrderPaid(evt-42)"] --> BQ["billing.jobs"]
    EX --> NQ["notification.jobs"]
    EX --> LQ["loyalty.jobs"]
    BQ --> B["Invoice effect<br/>key=(order,FINAL,period)"]
    NQ --> N["Receipt email effect<br/>key=(paymentRequest,RECEIPT,EMAIL)"]
    LQ --> L["Reward grant effect<br/>key=(account,sourceTransaction,rule)"]
```

Tất cả các consumer groups nhận **cùng eventId**, nhưng **khác business effect**. Nếu lưu unique marker chỉ theo `eventId` ở một bảng toàn hệ thống, Billing xử lý trước có thể làm Notification/Loyalty bỏ qua công việc hợp lệ.

Nên định danh event dedup theo `(consumerGroup, eventId)` hoặc `(tenant, consumerGroup, eventId)`; business operation key dùng **scope của từng effect**.

### 23.1. DLQ re-drive có thể phát lại cho nhiều nhóm

Nếu chỉ Notification thất bại, nhưng operator republish `OrderPaid` về **exchange gốc**, Billing và Loyalty cũng có thể nhận lại message. Khi tất cả consumers idempotent, họ sẽ skip tác dụng phụ đã hoàn tất. Dù vậy, nên thiết kế **re-drive theo group** để hạn chế tải và tránh kích hoạt những consumer groups không liên quan.

### 23.2. Saga và compensation cũng cần idempotency

Một workflow có thể có:

```text
Reserve inventory → Capture payment → Arrange shipping
                         |
                         +-- shipping failed → issue refund
```

Refund là một **compensating side effect**, không phải thao tác đảo ngược tự động được bảo đảm bởi RabbitMQ ACK. Cấp `refundRequestId` ổn định, theo dõi `UNKNOWN`, dùng provider idempotency và audit. Nếu refund command bị redeliver, không được phát **hai refunds** cho cùng compensation intent.

## 24. Observability: đo business effects thay vì chỉ đếm ACK

Giả sử RabbitMQ Management báo queue `payments.capture.commands` trống và ACK rate cao. Điều đó **không đủ** để kết luận mọi payment capture thành công hoặc không có duplicate. Consumer có thể đã ACK sau khi ghi outbox, trong khi external gateway đang `UNKNOWN`.

### 24.1. Metric tối thiểu theo ba tầng

| Tầng | Tín hiệu | Câu hỏi trả lời |
| --- | --- | --- |
| RabbitMQ | `messages_ready`, `messages_unacknowledged`, deliver/redeliver rate | Message đang ở broker hay đã được giao/ACK? |
| Inbox/event | Dedupe hit, malformed event, message ID mismatch | Event đã được nhận lại hay định danh sai? |
| Business operations | `PENDING`, `PROCESSING`, `UNKNOWN`, `COMPLETED`, `FAILED_FINAL` | Tác dụng phụ thật đang ở đâu? |
| Concurrent workers | Lease owner/generation, stale write rejected | Có hai workers cùng claim operation không? |
| External API | Captures/sends attempted, provider accepted, timeouts | Provider có nhận request hay không rõ? |
| Reconciliation | Status-query success, oldest UNKNOWN age | Bao lâu mới giải quyết được outcome chưa rõ? |
| Notification | Scheduled, accepted, delivered, bounced, suppressed | “Đã gửi” nghĩa ở tầng nào? |
| Conflict | Same operation key, different payload | Có bug hoặc client lạm dụng key không? |
| Retention | Age của oldest replay, provider idempotency expiration | Có nguy cơ duplicate cũ lọt lại không? |
| Business invariant | Double charges, duplicate invoice, duplicate loyalty grants | Tính đúng nghiệp vụ có bị vi phạm? |

### 24.2. Metric names minh họa phía ứng dụng

```text
business_effect_requested_total{effect_type}
business_effect_completed_total{effect_type}
business_effect_unknown_current{effect_type}
business_effect_failed_final_total{effect_type,reason}
business_effect_duplicate_skipped_total{effect_type}
idempotency_payload_conflict_total{effect_type}
external_provider_requests_total{provider,operation,outcome}
external_reconciliation_total{effect_type,outcome}
external_reconciliation_oldest_age_seconds{effect_type}
notification_intents_current{channel,status}
notification_provider_accepted_total{channel}
notification_delivery_receipt_total{channel,outcome}
business_effect_lease_expired_total{effect_type}
```

Đây là **tên metric tùy ứng dụng**, không phải tất cả đều có sẵn từ RabbitMQ hoặc Spring AMQP. Tránh dùng `eventId`, `paymentRequestId`, email, số điện thoại, `orderId` làm nhãn Prometheus không giới hạn cardinality; ghi IDs vào structured logs/traces có retention và quyền phù hợp.

### 24.3. Log một operation thanh toán

```text
INFO event-accepted eventId=evt-42 consumerGroup=payment-capture
INFO capture-intent-created operationId=cap-42 status=PENDING
INFO capture-claimed operationId=cap-42 generation=12
WARN provider-timeout operationId=cap-42 providerKey=merchant-7:CAPTURE:cap-42
INFO capture-status-unknown operationId=cap-42
INFO reconciliation-started operationId=cap-42
INFO reconciliation-result operationId=cap-42 state=CAPTURED txn=txn-88
INFO capture-completed operationId=cap-42 generation=12
```

Mẫu log **không chứa số thẻ/tài khoản, token, OTP hoặc nguyên body**. Không xem `consumer ACK` là dòng `capture-completed`; hai mốc có semantics độc lập.

### 24.4. Alert quan trọng

- `business_duplicate_charge_detected > 0`: điều tra ngay theo quy trình tài chính.
- `UNKNOWN` payment vượt reconciliation SLA.
- Cùng operation key có payload conflict tăng.
- Notification `PROVIDER_ACCEPTED` nhưng không có receipts theo SLA/khả năng provider.
- Outbox pending age hoặc number of stale leases tăng.
- Retry amplification vượt quota, broker `connection.blocked`.
- DLQ re-drive sau thời gian lưu marker hoặc vượt provider idempotency retention.
- Hệ thống có nhiều consumer ACKs nhưng business completion rate giảm.

Alert phải dẫn đến một **owner và runbook**, không tự purge/re-drive/hủy transaction khi chưa đối soát.

## 25. Runbook: nghi ngờ double charge dù có idempotency key

Đây là sự cố có tác động tài chính. Không tự động refund, reverse hay xóa ledger chỉ vì alert; trước tiên cần xác minh evidence và làm việc với owner/gateway theo quy trình được phép.

### Bước 1 — Khoanh phạm vi nghiệp vụ

Thu thập:

- Merchant/tenant, `paymentRequestId`, `operationType`, amount/currency, provider reference.
- Domain `eventId`, AMQP `messageId`, `correlationId`, outbox intent ID.
- Các `providerTransactionId` liên quan, trạng thái gateway/ledger.
- `status`, `generation`, `attemptsUsed`, provider key của operation.
- Thời điểm gửi HTTP, nhận timeout, nhận webhook, DB commit và consumer ACK.

Không đưa dữ liệu bí mật hay full payment payload vào incident channel công khai.

### Bước 2 — Xác định là duplicate event hay duplicate operation

| Bằng chứng | Khả năng |
| --- | --- |
| Cùng `eventId`, cùng provider key, một gateway transaction | Broker redelivery/outbox replay nhưng effect có thể idempotent |
| Hai `eventId` khác, cùng `paymentRequestId` | Nhiều message cùng business request; cần operation dedup |
| Một `paymentRequestId` nhưng provider keys khác giữa attempts | Bug tạo external idempotency key mới |
| Cùng key, amount/currency khác | Payload conflict/identity reuse |
| Cùng provider key nhưng hai gateway transactions | Kiểm provider scope/TTL/API semantics, đối soát |
| Hai partial captures khác captureRequestIds | Có thể hai nghiệp vụ hợp lệ; kiểm hợp đồng |
| Một CAPTURE và một REFUND | Hai loại tác vụ khác nhau; không kết luận duplicate |

### Bước 3 — Xem DB states có phân biệt `PROCESSING`/`UNKNOWN`/`COMPLETED`

Ví dụ read-only SQL theo schema bài:

```sql
SELECT tenant_id, effect_type, operation_id,
       status, provider_key, provider_result,
       attempts_used, lease_owner, generation, updated_at
FROM business_operations
WHERE tenant_id = :tenant_id
  AND operation_id = :payment_request_id;

SELECT tenant_id, consumer_group, event_id, received_at
FROM consumer_inbox
WHERE tenant_id = :tenant_id
  AND event_id = :event_id;
```

Nếu `PROCESSING`/`UNKNOWN`, không được coi row tồn tại là business success. Nếu `COMPLETED`, đối chiếu chính xác provider transaction ID và business ledger, tránh tin một value được ghi từ request chưa được xác nhận.

### Bước 4 — Xem đường RabbitMQ và retry

- Có publisher confirm timeout rồi outbox relay phát lại không?
- Consumer ACK bị mất sau DB commit không?
- Message vào DLQ rồi được manual re-drive bằng event ID mới không?
- Có handler `@Async void` làm ACK trước durable commit không?
- Có hai replicas claim operation khi `lease_until` hết nhưng chưa dùng fencing không?
- Có Spring Retry/HTTP client retry bên trong làm nhiều requests với keys khác nhau không?

Không purge queue để “xóa duplicate”, vì đó có thể là công việc chưa hoàn tất. Nếu cần ngăn tác dụng phụ tiếp tục xảy ra, **pause effect worker/admission** có kiểm soát và giữ durable intents.

### Bước 5 — Đối soát provider

Tra cứu gateway theo **idempotency key/merchant/payment request/provider transaction IDs** bằng API/quy trình được phép. Phân biệt `AUTHORIZED`, `CAPTURED`, `SETTLED`, `REVERSED`, `REFUNDED`, `NOT_FOUND`, `PENDING`. Không mặc định `NOT_FOUND` có nghĩa chắc chắn không có giao dịch nếu provider eventual consistent hoặc đã hết retention.

Nếu xác minh **hai captures**, xử lý bù trừ theo approval, hợp đồng nhà cung cấp và quy trình kế toán. Một refund là side effect mới cần **refundRequestId và key riêng**.

### Bước 6 — Sửa nguyên nhân và regression

1. Tạo ID business request ổn định từ API entrypoint.
2. Outbox mọi retries giữ `eventId`, messageId.
3. Consumer inbox marker và business operation unique key có cùng transaction.
4. Gateway gọi cùng provider key; timeouts vào `UNKNOWN`.
5. Có query-status/reconciliation và deadline/manual review.
6. Worker claim atomic, lease/fencing và idempotency khi failover.
7. Kiểm retention provider và re-drive cũ.
8. Test crash tại mỗi ranh giới (trước/sau HTTP, DB commit, RabbitMQ ACK).

### Bước 7 — Đóng incident theo business result

Chỉ đóng khi mọi operation liên quan được đánh dấu `COMPLETED`, `FAILED_FINAL`, `UNKNOWN` có owner hoặc compensation có chứng cứ; ledger và gateway được đối soát và không còn worker có thể gửi request không đúng. Queue ready=0 **không đủ**.

## 26. Runbook: email/SMS gửi trùng hoặc không gửi

Một notification incident thường cần kiểm tra **cả chiều ngược**: có thật provider đã gửi hai lần, hay application chỉ nhận hai callbacks? Có thể broker deliver trùng nhưng provider send chỉ một lần; cũng có thể provider đã gửi nhưng HTTP response mất, khiến worker retry và gửi lần nữa.

### Bước 1 — Định danh một lần gửi

Thu thập `notificationId`, `tenantId`, `recipientId`, `purpose`, `campaignId` hoặc `scheduledOccurrenceId`, channel, templateVersion, provider message ID, eventId và timestamps.

Nếu hai emails có **khác scheduled occurrences** hoặc khác business purpose, chúng có thể là **hai thông báo hợp lệ**, không được tự chặn bằng userId đơn lẻ.

### Bước 2 — Kiểm unique intent và provider records

```sql
SELECT tenant_id, recipient_id, source_reference,
       purpose, channel, COUNT(*) AS intents
FROM notification_intents
GROUP BY tenant_id, recipient_id, source_reference,
         purpose, channel
HAVING COUNT(*) > 1;
```

Query chỉ tìm các **duplicate notification intents theo schema hiện tại**, không thể kết luận provider đã gửi hai emails. Cần đối chiếu `provider_message_id`, response/callback, message acceptance và trạng thái email thực tế theo hợp đồng.

### Bước 3 — Tách hai loại lỗi

| Dấu hiệu | Diễn giải | Hành động |
| --- | --- | --- |
| Hai intents cùng key | Unique key/transaction sai | Sửa DB constraint/creation flow |
| Một intent, hai provider message IDs | Có thể retry sau timeout | Kiểm external idempotency/status, chính sách UNKNOWN |
| Một provider ID, hai delivery receipts | Có thể provider callback duplicate | Dedup callback/event ID |
| Provider accepted nhưng user không nhận | Delivery/bounce/spam/địa chỉ | Kiểm receipt/provider suppression |
| User đã opt out nhưng vẫn gửi | Compliance/pre-send check sai | Khống chế worker, điều tra policy |
| `SUPPRESSED` nhưng user nhận email | Gửi ngoài intended workflow | Kiểm một worker/marketing provider khác |
| Duplicate `OrderShipped` nhưng một intent | Internal idempotency có thể đúng | Không kết luận send trùng chỉ từ broker |

### Bước 4 — Chọn chính sách recovery

- Nếu email nội dung quan trọng nhưng ít nguy hiểm khi trùng, bounded retry có thể phù hợp.
- Với mã OTP/notification nhạy cảm, không blindly resend nội dung cũ đã hết hạn.
- Nếu provider không hỗ trợ idempotency và outcome không rõ, cần **manual review** hoặc chính sách chấp nhận gửi trùng/bỏ sót được owner phê duyệt.
- Với marketing, kiểm consent/suppression lại theo policy trước mọi re-drive.

### Bước 5 — Ngăn tái diễn

Thêm unique notification intent key, provider message status tracking, retry budget, outbox/lease, `UNKNOWN` age alert, payload snapshot/version và kiểm thử callback duplicate. Không đổi `notificationId` khi retry cùng một send intent.

## 27. Ma trận lỗi: idempotency bảo vệ và không bảo vệ điều gì?

| Sự cố | Rào chắn đúng | Điều không thể suy ra |
| --- | --- | --- |
| Consumer chết trước ACK sau DB commit | Marker + effect cùng transaction | RabbitMQ đã biết business completed |
| Publisher confirm bị mất | Stable event ID + outbox | Publish attempt đầu chắc chắn thất bại |
| Hai events IDs khác cùng capture request | Unique operation key + gateway idempotency | MessageId-only dedup đủ |
| Hai captures khác nhau được phép cho partial payment | CaptureRequest IDs riêng | Mỗi order chỉ được capture một lần |
| Gateway timeout sau side effect | UNKNOWN + status query | Timeout nghĩa là không charge |
| Gateway idempotency key hết retention | Local ledger + reconcile | Provider vẫn nhớ key mãi |
| Worker lease hết trong lúc HTTP đang chạy | Fencing DB + external idempotency | Fencing ngừng được HTTP request đã gửi |
| Email provider không có dedup API | Chọn policy rủi ro + UNKNOWN | Có thể bảo đảm gửi đúng một lần tuyệt đối |
| Provider webhook callback hai lần | Unique provider event key | Có hai side effects thật |
| Same key, different payload | Conflict validation/quarantine | Là retry hợp lệ |
| Notification cùng user khác campaign | Purpose/occurrence-scoped key | Chỉ user ID là key đủ |
| Loyalty points event redeliver | Unique grant ledger + transaction | `points += 100` tự lũy đẳng |
| Version 9 đến trước 8 | Conditional update + durable gap inbox | Event dedup tự giữ ordering |
| Re-drive DLQ sau cleanup | Retention/business constraints | Marker ngắn hạn bảo vệ mãi |
| Multiple queues cùng event | Per-consumer effect scope | Global eventId marker đủ cho mọi groups |
| Quorum queue/SAC | Availability/consumer delivery semantics | Broker tự dedupe theo business ID |
| HTTP 202 từ provider | Provider status reconciliation | Side effect đã settled/delivered |
| Broker `connection.blocked` | Backpressure/outbox quotas | Mở connection mới sẽ giải quyết alarm |
| Compensation refund | RefundRequest ID + provider idempotency | RabbitMQ rollback được capture |

### Thử một phản ví dụ trước khi tuyên bố “idempotent”

Nếu thiết kế khẳng định “chỉ một payment”, hãy hỏi:

- Hai **messageIds khác nhau** nhưng cùng capture request thì sao?
- Hai **consumer Pods đồng thời** claim operation thì sao?
- HTTP gateway **thành công nhưng response mất** thì sao?
- Worker A lease hết, worker B chạy trong khi A còn HTTP in-flight thì sao?
- Provider idempotency key **hết hạn** rồi DLQ re-drive thì sao?
- Cùng operation key nhưng **amount khác** thì sao?
- Retry sau khi payment đã **refunded** thì sao?

Nếu không có câu trả lời dựa trên **business contract và durable state**, chưa nên khẳng định workflow thực sự lũy đẳng.

## 28. Bài thực hành kiểm thử idempotent side effects

**Môi trường bắt buộc:** RabbitMQ development/test hoặc container/broker cô lập; PostgreSQL test; payment gateway/email provider **mock**. Không thử charge/refund thật, không gửi email/SMS tới người dùng thật, không xóa queue production hoặc gây mất quorum ở cluster đang phục vụ. Mỗi bài dùng `eventId`, `operationId`, `providerKey` giả và lưu timeline **delivery → claim → external request → state commit → ACK**.

### Bài 1 — RabbitMQ redelivery sau DB commit

1. Publish `PaymentCaptureRequested(eventId=evt-1, paymentRequestId=cap-1)`.
2. Listener insert inbox + business operation + outbox trong một DB transaction.
3. Cho DB commit, rồi **đóng consuming connection test trước ACK**.
4. Để RabbitMQ redeliver trên channel/consumer khác.
5. Kiểm inbox unique marker làm listener skip tạo **outbox intent thứ hai**.
6. ACK delivery mới trên **channel mới**.

**PASS:** broker có thể deliver 2 lần; business operation và outbox intent chỉ có 1 row.

### Bài 2 — Publisher confirm timeout tạo hai bản message

1. Ghi `evt-2` vào transactional outbox.
2. Mock publish attempt #1 đã tới broker nhưng publisher không thấy confirm.
3. Outbox relay retry với **cùng `messageId=evt-2`**.
4. Cho consumer nhận hai deliveries.
5. Kiểm `consumer_inbox(consumerGroup,evt-2)` và intent uniqueness chỉ nhận một logical event.

**PASS:** không tạo `UUID.randomUUID()` mới cho cùng event tại mỗi lần publish.

### Bài 3 — Hai event IDs khác nhau, cùng paymentRequestId

1. Publish `evt-A` và `evt-B`, cả hai có `(merchant-7,CAPTURE,cap-42)`.
2. Cho hai consumer Pods nhận cùng lúc.
3. Kiểm unique business operation row ngăn tạo hai outbox intents.
4. Effect worker gọi mock gateway **một business operation**, không phải hai.
5. Đối chiếu inbox vẫn có hai event rows hợp lệ.

**PASS:** event dedup và business-operation idempotency là hai rào chắn khác nhau.

### Bài 4 — Same key, different amount

1. Gửi `(merchant-7,CAPTURE,cap-42,125000 VND)`.
2. Gửi lại cùng key nhưng amount `150000 VND`.
3. Fingerprint/business validation phải phát hiện conflict.
4. Không tạo effect mới và không báo yêu cầu thứ hai đã được capture.
5. Lưu `IDEMPOTENCY_CONFLICT` case/quarantine có owner.

**PASS:** cùng key không làm nội dung xung đột biến thành “duplicate thành công”.

### Bài 5 — Gateway capture thành công rồi response mất

1. Mock gateway nhận `key=merchant-7:CAPTURE:cap-42` và thực hiện capture.
2. Mock HTTP client ném `SocketTimeoutException` trước khi nhận response.
3. Worker ghi `UNKNOWN`, không ghi `FAILED` hoặc tạo capture ID mới.
4. Reconciliation query mock gateway theo key; nhận `CAPTURED, txn-88`.
5. Worker ghi `COMPLETED` và đối soát ledger.
6. Lặp lại message; kiểm gateway capture count giữ 1.

**PASS:** payment không double charge dù HTTP outcome mơ hồ.

### Bài 6 — Lease hết hạn, worker cũ trả kết quả muộn

1. Worker A claim operation generation=12.
2. Cho HTTP request của A còn chạy sau khi lease hết.
3. Worker B claim generation=13.
4. A cố commit `COMPLETED` với generation=12 → DB `UPDATE 0 rows`.
5. B lookup provider bằng **cùng key**, hoàn tất state thế hệ 13.
6. Kiểm không phát request bằng key mới và không overwrite result của worker khác.

**PASS:** fencing bảo vệ DB; provider idempotency bảo vệ external effect.

### Bài 7 — Chỉ một refund cho một compensation request

1. Mock capture `cap-42` đã hoàn tất.
2. Sinh `refundRequestId=refund-42` cho một quyết định hoàn tiền.
3. Publish refund command hai lần cùng request ID.
4. Kiểm refund operation có khóa riêng `(merchant,REFUND,refund-42)`.
5. Gateway chỉ xử lý một refund tương ứng.
6. Tạo một refund request khác **được phép** theo contract để chứng minh không khóa bằng mỗi `captureId`.

**PASS:** duplicate refund không xảy ra, partial refunds hợp lệ không bị chặn sai.

### Bài 8 — Notification intent bị publish lại

1. Tạo `OrderShipped(evt-8,shipment-8,recipient-8)`.
2. Publish event hai lần (simulated redelivery).
3. Listener ghi notification intent unique theo recipient+shipment+purpose+channel.
4. Kiểm chỉ một email intent.
5. Test retry send worker giữ cùng `notificationId`, không tạo intent mới.

**PASS:** một logical notification intent bất chấp delivery duplicates.

### Bài 9 — Một người dùng có hai thông báo hợp lệ

1. Tạo WELCOME campaign A, WELCOME campaign B cho user-42.
2. Kiểm hai operation keys khác nhau và cả hai được scheduled.
3. Tạo hai password-reset requests khác ID, cùng email address.
4. Kiểm không dedup chỉ theo userId/email address.
5. Replay cùng resetRequestId và kiểm chỉ một intent của request ấy.

**PASS:** khóa chống trùng không chặn nghiệp vụ khác hợp lệ.

### Bài 10 — Email provider không có idempotency API

1. Mock provider nhận email rồi **mất response**.
2. Worker ghi `UNKNOWN` và không kết luận `PROVIDER_ACCEPTED=false`.
3. Thử chính sách “không tự resend cho UNKNOWN” (thiên at-most-once).
4. Thử chính sách “resend bounded” (thiên at-least-once).
5. Đo số emails có thể gửi trùng/bị bỏ sót trong mock.
6. Viết tài liệu về tradeoff và escalation/manual review.

**PASS:** không hứa “exactly-once email” nếu provider không có dedup/status contract.

### Bài 11 — Provider callback trùng

1. Mock provider callback `DELIVERED` hai lần với cùng provider event ID.
2. Webhook receiver xác thực signature/timestamp.
3. Insert unique `(provider, account, providerEventId)` trong DB transaction.
4. Áp dụng notification state transition một lần.
5. Cho callback khác ID cùng báo DELIVERED, kiểm transition idempotent.

**PASS:** hai callbacks không tạo hai business effects hoặc trạng thái sai.

### Bài 12 — Webhook outbound có hai subscribers

1. Tạo domain event `evt-12` và subscribers A/B.
2. Ghi hai delivery intents `(A,evt-12)` và `(B,evt-12)`.
3. B thành công, A bị HTTP 503.
4. Retry **chỉ intent của A**, giữ same delivery ID.
5. Kiểm B không được gửi thêm vì retry của A.

**PASS:** per-subscriber scope, không dùng global event ID chặn/mở tất cả deliveries.

### Bài 13 — Loyalty points cộng hai lần

1. Tạo reward grant `sourceTransactionId=order-paid-13`.
2. Consumer xử lý event hai lần.
3. Chỉ `INSERT loyalty_grants` tạo row mới mới được `UPDATE points += 100`.
4. Đặt cả hai thao tác trong cùng transaction.
5. Kiểm wallet tăng **100, không phải 200**.
6. Tạo một grantRuleId khác hợp lệ để kiểm thưởng mới vẫn được cộng.

**PASS:** phép cộng không lũy đẳng được bảo vệ bằng grant ledger uniqueness.

### Bài 14 — Inventory với reserve/release riêng

1. Tạo reservation `res-14`, xử lý `RESERVE` hai lần.
2. Kiểm available stock chỉ giảm theo một operation.
3. Tạo `RELEASE(release-14)` hai lần; tồn kho chỉ tăng một lần.
4. Tạo một reservation mới hợp lệ cho order khác.
5. Kiểm stock invariant không âm và ledger records nhất quán.

**PASS:** không dùng `productId` hay `orderId` đơn lẻ làm khóa cho mọi biến động.

### Bài 15 — Version 9 tới trước version 8

1. DB projection order-42 đang version=7.
2. Publish `evt-v9` trước `evt-v8`.
3. Kiểm event dedup không ngăn được out-of-order commit nếu thiếu version guard.
4. Dùng SQL conditional update chỉ khi currentVersion=N-1.
5. Lưu v9 vào durable inbox, ACK sau commit inbox, xử lý v8 rồi v9.

**PASS:** business ordering và event idempotency được bảo đảm riêng.

### Bài 16 — DLQ re-drive sau khi marker hết retention

1. Tạo `cap-16` đã hoàn tất và inbox marker `evt-16`.
2. Giả lập cleanup marker cũ, nhưng giữ business operation ledger.
3. Re-drive `evt-16` từ DLQ test.
4. Kiểm business operation key vẫn chặn capture lại.
5. Cho provider idempotency retention trong mock đã hết, kiểm hệ thống **không blindly retry**.
6. Yêu cầu reconciliation/manual review nếu business outcome không còn xác minh được.

**PASS:** không đặt an toàn lâu dài vào processed-event marker ngắn hạn.

### Bài 17 — Chaos: crash quanh mọi điểm giao dịch

1. Inject crash **trước inbox commit**: RabbitMQ redeliver, không mất intent.
2. Inject crash **sau inbox commit nhưng trước ACK**: redelivery không tạo outbox thứ hai.
3. Inject crash **sau worker claim nhưng trước external HTTP**: lease recovery hữu hạn.
4. Inject crash **sau provider success nhưng trước DB result commit**: `UNKNOWN`/status lookup, không tạo double effect.
5. Inject crash **sau DB COMPLETED commit**: worker/consumer restart không thực hiện lại effect.
6. Test tất cả dưới hai consumer replicas và hai worker replicas.

**PASS:** business effect count không vượt giới hạn, mọi pending/UNKNOWN có owner/recovery.

### Bài 18 — Capacity và retry storm

1. Đặt quotas nhỏ cho effect outbox và worker in-flight.
2. Mock provider trả 503/429 kéo dài.
3. Kiểm backoff/jitter và `maxAttempts` có hạn.
4. Khi quota đầy, giảm admission hoặc pause scheduling mà **không drop accepted jobs**.
5. Khi provider phục hồi, ramp-up worker throughput theo rate limit.
6. Theo dõi oldest pending/UNKNOWN age và DLQ.

**PASS:** retry không khuếch đại tải vô hạn; công việc đã chấp nhận còn bền vững.

### Ma trận nghiệm thu thực hành

| Nhóm | Tiêu chí |
| --- | --- |
| Message identity | Stable eventId/messageId qua publisher retry |
| Business identity | Cùng paymentRequestId không tạo hai captures |
| Conflict | Same key/different payload không được coi success |
| Database atomicity | Inbox + operation + outbox commit cùng nhau |
| Consumer ACK | ACK chỉ sau DB commit/durable handoff |
| External API | UNKNOWN có reconciliation; key không đổi |
| Concurrent workers | Claim/lease/fencing không cho stale writes |
| Email/SMS | Provider accepted khác delivered; biết giới hạn dedup |
| Webhook | Per-provider inbound và per-subscriber outbound scope |
| Ledger/count | Reward/inventory không cộng/trừ lần hai |
| Causal ordering | Version gate ngoài event dedup |
| Retention | Old DLQ replay không tạo effect mới |
| Overload | Quota/backpressure/retry budget hữu hạn |
| Recovery | Chaos test tại mọi ranh giới commit/ACK |

## 29. Case study: một lần thanh toán, hai lần thu tiền và ba lần gửi email

Một hệ thống thương mại điện tử dùng RabbitMQ để tách Order API, Payment Service và Notification Service. Mỗi lệnh thanh toán được phát qua exchange `payments.commands`; sự kiện kết quả được fanout tới `orders.projection` và `notifications`.

**Thiết kế ban đầu:**

- HTTP client bấm thanh toán, Order API tạo `messageId=UUID.randomUUID()` trước mỗi publish attempt.
- Payment consumer gọi gateway với `idempotencyKey=UUID.randomUUID()` cho mỗi lần chạy handler.
- Sau khi gateway trả HTTP 200, consumer mới ghi DB và ACK RabbitMQ.
- Notification consumer gửi email trực tiếp trước khi ghi một cờ `emailSent=true`.
- Không có business operation key, no outbox/inbox, không có trạng thái `UNKNOWN`.

### 29.1. Timeline sự cố giả lập

```text
10:00:00.000  Client Pay(order-42, paymentRequestId=cap-77, 125000 VND).
10:00:00.050  API publish msg-A, broker nhận; publisher confirm response mất.
10:00:00.500  API retry publish msg-B (messageId mới).
10:00:01.000  Payment worker A nhận msg-A, gọi gateway key=random-A.
10:00:01.100  Gateway CAPTURED txn-A.
10:00:01.101  Worker A chết trước DB commit và consumer ACK.
10:00:01.200  Payment worker B nhận msg-B, gọi gateway key=random-B.
10:00:01.300  Gateway CAPTURED txn-B.
10:00:01.400  Worker B ghi payment COMPLETED, ACK msg-B.
10:00:01.500  Broker redeliver msg-A; worker C gọi gateway key=random-C.
10:00:01.600  Gateway có thể capture thêm nếu không có hợp đồng chặn.
10:00:02.000  Notifications nhận event kết quả và gửi email.
10:00:02.050  Notification provider accepted, worker mất response.
10:00:02.100  Worker retry với send ID mới và gửi lại email.
10:00:03.000  Một event result được re-drive, có thể gửi email lần nữa.
```

Các mốc thời gian/kết quả là **mô phỏng** để phân tích cơ chế, không khẳng định mọi gateway sẽ thực sự cho phép ba captures; provider có thể có các bất biến bổ sung theo authorization amount, partial capture hoặc transaction restrictions. Lỗi cấu trúc là ứng dụng **không giữ identity ổn định** và **không đối soát external outcome**.

### 29.2. Vì sao từng lớp kiểm soát đã thất bại?

| Thành phần | Lỗi | Giải pháp |
| --- | --- | --- |
| Publisher | Cấp UUID mới cho cùng command mỗi retry | Transactional outbox, stable event ID |
| Broker | Có thể deliver hai publish copies và redelivery | Coi duplicate là điều bình thường, không trách broker |
| Payment consumer | Chỉ dedup messageId, không có business operation ID | `(merchant,CAPTURE,paymentRequestId)` unique |
| Gateway adapter | Mỗi retry có external idempotency key khác nhau | Stable provider key và status reconciliation |
| Payment state | Không có `UNKNOWN` | Persist UNKNOWN, query provider |
| Consumer ACK | DB commit và ACK không nguyên tử | Inbox/outbox, ACK sau durable handoff |
| Notification | Gửi trực tiếp, lưu cờ sau send | Unique notification intent + outbox |
| Email provider | Không có/không dùng API dedup | Contract về rủi ro gửi trùng, status reconciliation |
| Observability | Chỉ đếm ACK và queue depth | Đo provider transactions, operation states, dedup/conflicts |

### 29.3. Kiến trúc sau chỉnh sửa

```mermaid
flowchart TD
    API["PayOrder<br/>requestId=cap-77"] --> DB["Order DB transaction<br/>unique capture intent + outbox"]
    DB --> R["Publisher relay<br/>eventId=evt-cap-77 stable"]
    R --> MQ["RabbitMQ"]
    MQ --> P["Payment inbox transaction"]
    P --> OP["Business operation<br/>CAPTURE cap-77 + effect outbox"]
    OP --> W["Payment worker<br/>lease + generation"]
    W --> G["Gateway idempotency<br/>merchant:CAPTURE:cap-77"]
    G --> STATE["COMPLETED / UNKNOWN + reconcile"]
    STATE --> EV["PaymentCaptured(evt-result-77)"]
    EV --> N["Notification inbox + unique intent"]
    N --> E["Email worker / provider"]
    E --> NS["ACCEPTED / DELIVERED / UNKNOWN"]
```

**Các rào chắn:**

1. Request `cap-77` chỉ tạo một business capture intent trong scope merchant.
2. Outbox event `evt-cap-77` giữ nguyên `messageId` qua mọi publish attempts.
3. Inbox + business operation + effect outbox được commit trong một transaction; message ACK sau commit.
4. Payment worker có **stable provider idempotency key**, status query và `UNKNOWN` handling.
5. Nếu provider đã xử lý nhưng response mất, reconciliation ghi result cũ thay vì tạo capture khác.
6. `PaymentCaptured` domain event có ID riêng, **phát sau khi capture result được chứng minh**; relay vẫn có thể replay cùng event ID.
7. Notification intent unique theo `(recipient, paymentRequestId, RECEIPT, EMAIL)`; gửi có status/retention riêng.
8. Nếu email provider không có idempotency, hệ thống công bố rõ tradeoff và dùng policy `UNKNOWN` thay vì cam kết không có duplicate tuyệt đối.

### 29.4. Kết quả kiểm thử nghiệm thu

| Test | Kỳ vọng |
| --- | --- |
| Publisher confirm mất, replay outbox | Một capture operation |
| Two different messageIds, same cap-77 | Một capture operation |
| Gateway capture success, HTTP timeout | UNKNOWN → reconcile → một provider transaction |
| Worker crash trước ACK | Consumer redelivery không tạo intent/effect mới |
| Two worker leases overlap | Fencing không ghi đè DB; external idempotency giữ effect |
| Notification event redelivery | Một notification intent |
| Email provider timeout | UNKNOWN/retry theo policy, không báo delivered giả |
| Payment refund compensation | Một refund theo refundRequestId, tách capture |
| Manual DLQ re-drive sau retention | Local business ledger và provider reconciliation bảo vệ |

**Bài học:** “message chỉ được xử lý một lần” là cách diễn đạt quá mơ hồ. Phải phân biệt **event được chấp nhận**, **payment đã captured**, **email send được provider accepted** và **người nhận đã nhận email**; mỗi mốc có ID, status và chứng cứ riêng.

## 30. Câu hỏi ôn tập và bài tập thiết kế

1. Tính lũy đẳng trong một consumer RabbitMQ có nghĩa gì? Có phải broker không bao giờ redeliver?
2. Vì sao `publisher confirm ACK` không chứng minh payment đã captured?
3. Vì sao consumer ACK sau DB commit vẫn có thể khiến message redeliver?
4. Khác biệt giữa `eventId` và `paymentRequestId` trong chống trùng là gì?
5. Khi một order có hai partial captures hợp lệ, dùng `orderId` làm idempotency key duy nhất có nguy cơ gì?
6. Cùng `CAPTURE` key nhưng amount khác: nên trả kết quả cũ, tạo capture mới, hay conflict?
7. `UNKNOWN` xuất hiện khi nào? Vì sao timeout không đồng nghĩa side effect chưa xảy ra?
8. Tại sao một transaction PostgreSQL không thể rollback được payment gateway capture?
9. Transactional inbox và outbox giải quyết phần nào của cửa sổ lỗi ACK/commit?
10. Có nên giữ DB transaction mở trong lúc gọi payment API kéo dài 30 giây không?
11. Lease và fencing generation bảo vệ điều gì? Điều gì chúng không bảo vệ được?
12. Provider idempotency key cần giữ nguyên qua những trường hợp nào?
13. Vì sao cần biết idempotency retention của provider khi DLQ re-drive sau nhiều tuần?
14. `AUTHORIZED`, `CAPTURED`, `SETTLED` và `REFUNDED` có thể xem là cùng trạng thái không?
15. Refund có thể dùng lại idempotency key của capture không? Vì sao?
16. Một người dùng có WELCOME email và PASSWORD_RESET email, có nên dedup chỉ theo user ID không?
17. Reminder tháng 11 và reminder tháng 12 cần operation key phân biệt trường nào?
18. Email provider accepted có đồng nghĩa email đã tới inbox người dùng không?
19. SMTP `Message-ID` có tự bảo đảm người dùng không nhận email trùng không?
20. Nếu provider email mất response sau khi nhận send, ứng dụng có thể bảo đảm đồng thời không trùng và không bỏ sót không?
21. Cùng `notificationId` được retry nhiều lần, có nên cấp notification ID mới cho mỗi attempt không?
22. Vì sao cần kiểm user opt-out/suppression tại thời điểm gửi theo chính sách?
23. Inbound webhook provider event ID có cần xác thực signature trước khi tin không?
24. Vì sao outbound webhook delivery intent phải scope theo subscriber?
25. Hai callbacks `DELIVERED` khác provider event IDs cho cùng notification nên xử lý state như thế nào?
26. Vì sao `wallet.points += 100` không lũy đẳng? Làm sao dùng grant ledger?
27. Hai lệnh `RESERVE` và `RELEASE` trên cùng reservation nên dùng một ID không?
28. Cập nhật projection `status=SHIPPED` có luôn lũy đẳng và đúng ordering không?
29. SAC và quorum queue có tự cung cấp exactly-once business effects không?
30. `x-death.count` có thể dùng làm số lần capture payment không?
31. Vì sao `FAILED_FINAL` khác `UNKNOWN`?
32. Khi effect worker crash sau external success trước DB result commit, phải làm gì?
33. Nếu một notification đã `SUPPRESSED`, redelivery có nên tự gửi email không?
34. Khi publisher retry với một eventId mới, business-operation uniqueness có vai trò gì?
35. Vì sao không nên dùng eventId làm unique marker toàn hệ thống cho mọi consumer groups?
36. DLQ re-drive về exchange gốc có thể ảnh hưởng các consumer groups đã thành công không?
37. Khi `processed_events` bị dọn sau 7 ngày nhưng manual replay sau 30 ngày, cơ chế nào bảo vệ effect?
38. Các metric nào cần có để phân biệt broker duplicates và business double charge?
39. Retry storms làm cạn những tài nguyên nào ngoài CPU của consumer?
40. Một workflow chỉ có thể gọi external API không hỗ trợ status query/idempotency phải chọn và công bố đánh đổi gì?

**Gợi ý trả lời trọng tâm:** (1) cùng logical operation không nhân business effect; (2) confirms thuộc publish; (3) ACK mất có thể redeliver; (4) event identity khác operation identity; (5) chặn partial capture hợp lệ; (6) conflict; (7) response mất, không được retry mù; (8) external side effect ngoài DB transaction; (9) durable handoff; (10) không nên; (11) DB stale writes, không chặn HTTP in-flight; (12) mọi lần retry/replay cùng operation; (13) provider cache có hạn; (14) các business states khác nhau; (15) refund operation khác; (16) không; (17) scheduled occurrence; (18) không; (19) không; (20) không nếu thiếu provider contract; (21) không; (22) đúng consent/compliance; (23) có; (24) mỗi subscriber độc lập; (25) transition idempotent; (26) unique grant ledger + transaction; (27) operation type/ID riêng; (28) cần version transition guard; (29) không; (30) không; (31) chưa rõ outcome khác terminal; (32) status reconcile; (33) không trừ khi có decision mới; (34) chặn duplicate operation xuyên event IDs; (35) effects khác nhau; (36) có; (37) operation ledger/retention/reconciliation; (38) provider transaction count, operations, dedup/conflict/UNKNOWN; (39) DB/network/provider quota/disk; (40) at-most-once vs at-least-once và manual review.

## 31. Checklist production: tính lũy đẳng xuyên RabbitMQ và hệ thống bên ngoài

| Câu hỏi | Tiêu chí nghiệm thu |
| --- | --- |
| Đã định nghĩa “một business operation” là gì? | Có operation ID, type, scope và outcome |
| Có phân biệt message/event ID với business operation ID? | Có, không dùng chung vô điều kiện |
| Publisher retries giữ stable event ID không? | Có transactional outbox và messageId policy |
| Cùng paymentRequestId nhưng hai event IDs có bị chặn effect trùng? | Có unique business operation key |
| Capture và refund có ID/type riêng? | Có, cho phép partial operations hợp lệ |
| Amount/currency/payee có được validate khi key reuse? | Có canonical payload conflict handling |
| Có kiểm tenant/merchant ownership và authorization? | Có, key không thay thế quyền |
| Inbox marker có unique composite key theo consumer effect? | Có, tránh chặn Billing/Audit lẫn nhau |
| Inbox + operation + outbox intent cùng transaction? | Có, không có window ACK mất intent |
| Spring AUTO ACK hay Java manual ACK được dùng đúng? | Có, ACK sau commit/durable handoff |
| Worker gọi external API ngoài DB transaction? | Có, không giữ transaction qua network |
| Worker claim operation atomic với lease? | Có, không hai workers cùng xử lý không kiểm soát |
| Có fencing generation khi lease hết hạn? | Có, stale writes bị từ chối |
| External provider key có bất biến qua retries? | Có, không randomize mỗi HTTP attempt |
| Provider semantics/retention đã được xác minh? | Có tài liệu rõ, có status lookup khi khả dụng |
| Có trạng thái `UNKNOWN` với owner và deadline? | Có reconciliation/manual review |
| Có phân biệt ACCEPTED với COMPLETED/SETTLED/DELIVERED? | Có contract của từng side effect |
| Retry có max attempts, deadline, backoff/jitter? | Có, không tạo storm |
| Có stop policy khi permanent/ambiguous lỗi? | Có, không blind retry |
| Thanh toán có audit/ledger và unique external transaction mapping? | Có, có thể đối soát |
| Notification intent có unique key theo purpose/channel/recipient? | Có, không chặn các notifications hợp lệ |
| Notification template/content snapshot policy có rõ? | Có, same key không âm thầm đổi payload |
| Email/SMS provider thiếu idempotency được phản ánh đúng? | Có at-most/at-least-once tradeoff được owner phê duyệt |
| Notification provider accepted khác delivered được lưu? | Có trạng thái tách biệt |
| Consent/suppression/OTP expiry được kiểm lúc gửi? | Có theo loại thông báo và chính sách |
| Webhook inbound có signature và dedupe? | Có provider/account/event key riêng |
| Webhook outbound scope theo subscription? | Có deliveryId ổn định và per-subscriber retry |
| Loyalty/inventory cộng/trừ có ledger uniqueness? | Có marker + effect trong transaction |
| Ordering/projection có version guards? | Có nếu nghiệp vụ yêu cầu |
| SAC/quorum không bị dùng thay idempotency? | Có duplicate/failover tests |
| DLQ re-drive có đúng scope và stable identity? | Có audit, không tự reset business operation |
| Retention marker/ledger phù hợp replay window? | Có kiểm oldest DLQ age/provider key TTL |
| Outbox/inbox/worker quotas có backpressure? | Có, không giữ RAM/inflight vô hạn |
| Có metrics external effects và UNKNOWN duration? | Có alerts đúng SLO |
| Có runbook double charge và duplicate/missing email? | Có owner và thủ tục đối soát |
| Có chaos tests mất publisher confirm/consumer ACK/HTTP result? | Có, kiểm business effect count |
| Đã xác minh side effects khi restart/rolling deploy? | Có, lease recovery đúng |
| Có RBAC, TLS, secret rotation và không log payload nhạy cảm? | Có, dữ liệu idempotency được bảo vệ |
| Có quy trình compensation/partial refund được phê duyệt? | Có, compensation cũng idempotent |
| Có ghi giới hạn bảo đảm trong tài liệu API/SLO? | Có, không tuyên bố exactly-once vượt khả năng provider |

### Quy tắc review một pull request chứa side effect mới

Một reviewer nên đặt các câu hỏi theo thứ tự:

1. **Định danh thao tác không được thực hiện trùng là gì?** Nó có thay đổi khi retry không?
2. **Nếu hai event IDs khác nhau cùng muốn một effect**, có constraint nào chặn?
3. **Nếu consumer crash sau DB commit, trước RabbitMQ ACK**, điều gì xảy ra?
4. **Nếu provider thành công nhưng response mất**, code có làm lại bằng key khác không?
5. **Nếu hai workers cùng claim hoặc lease hết**, ai được ghi result? HTTP cũ có thể vẫn chạy?
6. **Kết quả nào được gọi là success**: intent persisted, provider accepted, captured, settled hay delivered?
7. **Nếu same key khác payload**, liệu có conflict/quarantine thay vì báo success giả?
8. **Nếu re-drive sau 30 ngày**, ID/ledger và provider contract còn bảo vệ không?
9. **Nếu provider không có idempotency**, rủi ro gửi trùng/bỏ sót đã được chấp nhận và ghi rõ chưa?
10. **Có metric và bài test chứng minh effect count đúng dưới crash/duplicate không?**

Nếu một trong các câu trả lời chưa rõ, chưa thể khẳng định side effect lũy đẳng trong production.

## 32. Tổng kết

**Tính lũy đẳng trong RabbitMQ là một đặc tính của quy trình nghiệp vụ**, không phải của `basicAck`, publisher confirm, delivery tag, durable queue hay quorum queue. RabbitMQ có thể redeliver và publisher có thể retry; hệ thống phải chấp nhận duplicate events mà **không nhân đôi side effects ngoài hợp đồng**.

Đối với **thanh toán**, dùng một business operation key ổn định cho từng `AUTHORIZE`, `CAPTURE`, `REFUND` và các thao tác hợp lệ khác; kiểm payload conflict; dùng database unique constraints, outbox/inbox, external idempotency key và trạng thái `UNKNOWN` khi gateway response chưa rõ. Không blind retry việc thu tiền; đối soát provider/ledger trước khi quyết định gửi lại.

Đối với **thông báo**, định danh send intent theo người nhận, mục đích, campaign/occurrence và kênh. Ghi durable notification intent trước ACK RabbitMQ, theo dõi `PROVIDER_ACCEPTED` riêng với `DELIVERED`, kiểm suppression/expiry và hiểu giới hạn khi email/SMS provider **không hỗ trợ idempotency**. Với webhook, giữ event/delivery IDs ổn định, dedupe inbound và retry riêng cho từng subscriber.

Với các tác dụng phụ **cộng/trừ tồn kho, điểm thưởng, tạo hóa đơn hay analytics**, dùng ledger/unique business keys và transaction atomic. Đồng thời, event dedup không tự giải quyết thứ tự phiên bản, retention hay hiệu ứng của stale workers: cần version guards, lease/fencing, durable gap inbox, backpressure và runbook.

**Tiêu chí cuối cùng:** mỗi logical business operation phải có một kết quả **đúng, bền vững, có thể quan sát và đối soát** — bất kể message được giao một lần, nhiều lần hay quay lại sau một đợt sự cố.

### Tài liệu tham khảo

- [RabbitMQ – Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ranh giới ACK/confirm, unacknowledged deliveries và redelivery.
- [RabbitMQ – Reliability Guide](https://www.rabbitmq.com/docs/reliability): failure windows, publisher confirm uncertainty và recovery.
- [RabbitMQ Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): message properties, manual acknowledgements và channel recovery.
- [RabbitMQ – Queues](https://www.rabbitmq.com/docs/queues): queues, durability, queue types và delivery semantics.
- [RabbitMQ – Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): replicated queue behavior, delivery-limit và failover.
- [RabbitMQ – Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-lettering, retry routing và độ tin cậy của internal republish.
- [RabbitMQ – Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): outstanding deliveries và consumer throughput.
- [RabbitMQ – Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms): publisher blocking/backpressure khi broker thiếu tài nguyên.
- [Spring AMQP – Listener Containers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): `@RabbitListener`, acknowledgement modes và lifecycle.
- [Spring AMQP – Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html): xử lý reject/requeue/recovery.
- [Spring AMQP – RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): publishing, publisher confirms và returns.
- [Spring Framework – Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html): `@Transactional` và transaction boundaries.
- [PostgreSQL – INSERT/ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html): atomic insert và xử lý unique conflicts.
- [PostgreSQL – Constraints](https://www.postgresql.org/docs/current/ddl-constraints.html): primary keys, composite unique constraints và invariants.
- [PostgreSQL – Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html): concurrency/locking để thiết kế state claim.
