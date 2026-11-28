# Kết hợp cập nhật nghiệp vụ với ghi dấu đã xử lý trong một giao dịch

## 1. Vì sao một lần giao RabbitMQ không tương đương một lần cập nhật nghiệp vụ?

Giả sử dịch vụ `order-payment-projector` nhận sự kiện `PaymentRecorded` qua RabbitMQ. Khi nhận message, consumer cập nhật đơn hàng từ `UNPAID` sang `PAID`, tăng `paid_transition_count`, sau đó gửi acknowledgement (ACK) về broker. Hệ thống dùng **durable queue**, publisher confirms và manual consumer ACK, nhưng vẫn có thể gặp tình huống:

```text
RabbitMQ giao evt-pay-501
  → Consumer ghi DB: ORD-501 chuyển sang PAID
  → Database COMMIT thành công
  → Consumer chết ngay trước khi RabbitMQ nhận basic.ack
  → RabbitMQ giao lại evt-pay-501
  → Consumer mới có nguy cơ thực hiện side effect lần nữa
```

RabbitMQ không tham gia cùng một giao dịch nguyên tử với PostgreSQL. Publisher confirms xác nhận broker xử lý **publish**, consumer acknowledgement xác nhận một **delivery** đã được consumer xử lý, còn database commit là trạng thái **nghiệp vụ**. Ba ranh giới này độc lập.

Kỹ thuật trọng tâm của bài là **transactional inbox (hoặc processed-message table)**: trong **cùng một database transaction**, ứng dụng:

1. Ghi dấu `eventId` đã được xử lý bằng một **unique constraint**.
2. Áp dụng thay đổi dữ liệu nghiệp vụ tương ứng.
3. **COMMIT cả hai cùng nhau**, hoặc **ROLLBACK cả hai cùng nhau** nếu có lỗi.
4. Chỉ sau commit thành công mới gửi consumer ACK.

Nếu message được giao lại, dấu đã xử lý giúp consumer nhận diện duplicate và **không thực hiện lại business effect**. Điều này tạo khả năng **business effect áp dụng một lần trong phạm vi database/invariant đã thiết kế** mặc dù RabbitMQ có thể giao message nhiều lần.

### Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt delivery acknowledgement, transaction commit và business idempotency.
- Giải thích vì sao ghi dấu trước hoặc sau cập nhật nghiệp vụ **ở hai transaction khác nhau** đều có failure window.
- Thiết kế bảng inbox có khóa duy nhất theo consumer, tenant và event, kiểm tra fingerprint để không che giấu xung đột dữ liệu.
- Viết một giao dịch PostgreSQL atomic dùng `INSERT ... ON CONFLICT DO NOTHING`, conditional `UPDATE` và `COMMIT/ROLLBACK`.
- Triển khai consumer bằng Java JDBC + RabbitMQ Java Client hoặc Spring AMQP + `@Transactional`.
- Kiểm chứng tình huống duplicate delivery, crash trước/sau commit và hai consumers chạy đồng thời.
- Hiểu giới hạn của transaction này đối với payment provider, email, publish ra broker khác, retry/DLX, quorum queue và ordering.

Bài thuộc chương **Nhất quán nghiệp vụ** của mô-đun **RabbitMQ**: ứng dụng xây dựng luồng asynchronous messaging với exchange, queue, binding, routing, Java/Spring AMQP, publisher confirms, consumer acknowledgements, retry/dead-letter, quorum queues, giới hạn tải và bảo mật.

## 2. Một giao dịch phải bao phủ chính xác những thay đổi nào?

### 2.1. Định nghĩa invariant cần bảo vệ

Ví dụ một event có các trường:

```json
{
  "eventId": "evt-pay-501",
  "tenantId": "tenant-a",
  "orderId": "ORD-501",
  "paymentOperationId": "payop-501",
  "amountMinor": 250000,
  "currency": "VND"
}
```

Mục tiêu:

- Cùng `eventId` được nhận bao nhiêu lần cũng chỉ tạo **một** transition `UNPAID → PAID` trong database.
- Hai events có `eventId` khác nhau nhưng cùng `paymentOperationId` cũng không gây **hai lần áp dụng cùng operation**.
- Nếu event thiếu dữ liệu, sai tenant, sai amount/currency, không tìm thấy order hoặc order không ở trạng thái mong muốn, **không** lưu dấu “đã xử lý thành công”.
- Nếu database transaction rollback, lần delivery sau có thể thực hiện lại từ đầu; không bị chặn bởi inbox record đã commit nhầm.
- Đối với một lần duplicate hợp lệ, consumer được phép ACK delivery mới **sau khi kiểm tra** dấu inbox/business operation và không thay đổi nghiệp vụ.

### 2.2. Đường xử lý đúng

```mermaid
sequenceDiagram
    autonumber
    participant R as RabbitMQ queue
    participant C as Java/Spring consumer
    participant DB as PostgreSQL
    R->>C: basic.deliver(eventId)
    C->>DB: BEGIN
    C->>DB: INSERT inbox + unique key
    DB-->>C: INSERT mới hoặc CONFLICT
    alt Sự kiện mới hợp lệ
        C->>DB: Conditional business UPDATE
        DB-->>C: Một row được cập nhật
        C->>DB: COMMIT cả inbox và UPDATE
    else Duplicate hợp lệ
        C->>DB: Xác minh identity/fingerprint đã lưu
        C->>DB: COMMIT transaction chỉ đọc/no-op
    else Lỗi hoặc vi phạm invariant
        C->>DB: ROLLBACK
        Note over C: Không ACK như thành công
    end
    opt Chỉ khi xử lý đã hoàn tất an toàn
        C-->>R: basic.ack(deliveryTag)
    end
```

**Atomic ở database không có nghĩa RabbitMQ và database là một distributed transaction.** Điểm giữa `COMMIT` và `basic.ack` vẫn tồn tại; giao lại message chính là lý do inbox cần thiết.

### 2.3. Phạm vi của giao dịch

| Thao tác | Có nằm trong cùng một PostgreSQL transaction? | Ý nghĩa |
|---|---|---|
| `INSERT processed_events` | Có | Dấu dedup được lưu bền cùng state |
| `UPDATE orders` | Có | Business state thay đổi hoặc rollback đồng thời |
| `INSERT payment_applications` | Có | Bảo vệ một payment operation dù event ID đổi |
| `INSERT outbox_events` nếu cần phát event tiếp | Có | Chuẩn bị thông điệp đi tiếp không bị thất lạc sau commit |
| `channel.basicAck` | **Không** | ACK gửi tới RabbitMQ sau commit |
| `RabbitTemplate.convertAndSend` | **Không tự động** | Publish sang broker không thuộc transaction PostgreSQL |
| HTTP `capturePayment` | **Không** | Side effect ngoài DB, cần idempotency/reconciliation riêng |

Điều kiện “cùng transaction” đòi các bước database thực sự dùng **cùng connection/transaction manager và một nguồn dữ liệu giao dịch phù hợp**. Hai bảng nằm ở hai databases riêng hoặc hai transaction managers không được atomic chỉ vì code cùng gọi một method Java.

## 3. Ba cách làm sai và failure window tương ứng

### 3.1. Sai: ghi dấu thành công trước khi chạy nghiệp vụ

```text
TX 1: INSERT processed_events(evt-501) → COMMIT
                 ↓
       Consumer process crash
                 ↓
TX 2: UPDATE orders SET status='PAID'  (chưa chạy)
                 ↓
       RabbitMQ redeliver
                 ↓
       Inbox đã có evt-501 → bỏ qua UPDATE
```

Kết quả: message bị **đánh dấu đã xử lý nhưng business effect chưa xảy ra**. Đây là dạng **mất công việc** dù consumer có dedup.

### 3.2. Sai: cập nhật nghiệp vụ trước, sau đó mới ghi inbox ở transaction khác

```text
TX 1: UPDATE orders → COMMIT
                 ↓
       Consumer crash
                 ↓
TX 2: INSERT processed_events(evt-501) (chưa chạy)
                 ↓
       RabbitMQ redeliver
                 ↓
       Không thấy inbox → UPDATE lần thứ hai
```

Kết quả: business effect có thể **lặp**, ví dụ trừ tồn kho lần hai hoặc cộng tiền/điểm thưởng lần hai. Nếu `UPDATE` sử dụng conditional state transition chặt, một số trường hợp lặp có thể bị chặn; nhưng điều đó là **business invariant bổ sung**, không chứng minh cách tách transactions an toàn.

### 3.3. Sai: ACK trước khi transaction commit

```java
// ANTI-PATTERN: CỐ Ý SAI.
channel.basicAck(deliveryTag, false);
businessService.updateDatabase();
```

Nếu broker xử lý ACK rồi process chết trước database commit, broker có thể xóa delivery khỏi hàng chờ; **không còn một lần redelivery tự động** để sửa missing effect.

### 3.4. Đúng: một DB transaction, ACK sau commit

```text
BEGIN
  INSERT inbox(evt-501)
  UPDATE business state
COMMIT
basic.ack
```

- Crash **trước commit**: database rollback cả inbox và business UPDATE; RabbitMQ có thể giao lại → retry áp dụng được.
- Crash **sau commit, trước ACK**: database đã có cả inbox và business UPDATE; RabbitMQ có thể giao lại → duplicate branch không UPDATE.
- ACK bị mất hoặc connection đóng: không biết broker đã nhận ACK hay chưa; inbox làm cả hai kết quả đều an toàn với business effect trong DB.

Đây là kỹ thuật thường được gọi là **idempotent consumer / transactional inbox**. Nó dựa vào **database atomicity + uniqueness**, không dựa vào việc RabbitMQ loại bỏ duplicate.

## 4. Thiết kế khóa dedup và hợp đồng sự kiện

### 4.1. Đừng dùng delivery tag làm event ID

| Giá trị | Phạm vi và vai trò | Có phù hợp khóa dedup nghiệp vụ? |
|---|---|---|
| `eventId` trong event payload | Định danh ổn định do producer tạo | **Có**, với uniqueness contract rõ |
| AMQP `BasicProperties.messageId` | Metadata publisher có thể gắn | Có thể dùng nếu contract đảm bảo **ổn định và đáng tin** |
| `paymentOperationId` | Ý định thanh toán nghiệp vụ | **Có** cho business operation, đặc biệt nếu event IDs khác nhau |
| RabbitMQ delivery tag | Định danh **delivery trên channel** | **Không**, thay đổi khi giao lại/channel khác |
| Publisher confirm sequence | Định danh một publish attempt trên publisher channel | **Không**, không đại diện business event |
| `redelivered` flag | Dấu hiệu broker đã có một delivery trước | **Không**, bản publish trùng mới có thể `redelivered=false` |
| Timestamp/arrival time | Metadata về thời gian | **Không đủ**, clock skew và trùng thời gian |

Một consumer có thể xử lý **nhiều loại side effect khác nhau** đối với cùng event: ví dụ `billing-projector` cập nhật doanh thu còn `email-notifier` gửi hóa đơn. Vì vậy, khóa inbox thường có `consumer_name`/subscription identity; nếu dùng một PK chỉ trên `eventId`, bạn có thể vô tình chặn consumer khác vốn phải xử lý cùng event.

### 4.2. Tenant scope và khóa business operation

Nếu `eventId` chỉ duy nhất trong từng tenant, khóa như:

```text
(tenant_id, consumer_name, event_id)
```

là hợp lý. Khi một operation có thể xuất hiện dưới **hai event IDs** do producer tạo nhầm, inbox theo event ID không đủ; cần thêm **unique business-operation key** `(tenant_id, payment_operation_id)` hoặc conditional state transition để bảo vệ double charge/double reservation.

Đừng tự tin rằng `tenantId` trong JSON đã được xác thực. Consumer cần dùng quyền broker/vhost, nguồn sự kiện được tin cậy, schema validation và authorization/business ownership checks khi apply state.

### 4.3. Phát hiện cùng event ID nhưng payload khác

Nếu consumer nhận:

```json
{"eventId":"evt-501","orderId":"ORD-501","amountMinor":250000}
```

và sau đó:

```json
{"eventId":"evt-501","orderId":"ORD-999","amountMinor":999999}
```

việc chỉ thấy inbox `evt-501` rồi ACK ngay có thể **che giấu xung đột hoặc tấn công**. Nên lưu `payload_hash`/canonical business fields và so sánh khi duplicate:

- **Same key + same canonical payload**: duplicate hợp lệ, không side effect.
- **Same key + different canonical payload**: conflict, audit/terminal quarantine; không xem là một lần xử lý thành công.
- **Different event ID + same business operation ID**: kiểm tra operation ledger, không tự áp dụng lại business effect.

Hash phải tính trên định dạng ổn định/canonical: cùng một JSON đổi thứ tự fields hoặc whitespace có thể tạo hash khác nếu hash trực tiếp bytes. Chọn canonicalization đã định nghĩa theo event schema hoặc lưu và so sánh các **business fields quan trọng**.

### 4.4. Dấu xử lý phải sống đủ lâu

Nếu DLQ được replay sau 30 ngày nhưng inbox xóa sau 24 giờ, event cũ có thể được coi là mới. Chính sách retention phải xét:

- Thời gian retry/backoff tối đa.
- Độ trễ outbox/consumer, replay thủ công và thời gian khôi phục.
- Thời gian business operation có thể bị gửi lại.
- Audit/legal retention và dữ liệu nhạy cảm.
- Invariant bền vững ngay cả sau khi inbox được compact.

Với thanh toán hoặc tồn kho, có thể cần một **business operation ledger bền vững** dài hơn inbox raw-event retention. Không dùng `redelivered=false` để suy đoán đã an toàn xóa dấu dedup.

## 5. DDL PostgreSQL: ba bảng có một invariant chung

Chọn ví dụ `OrderPaid` **được tạo sau khi nguồn thanh toán đã xác nhận kết quả**, consumer chỉ cập nhật **read model tại PostgreSQL**; nó **không thực hiện charge HTTP**.

### 5.1. Bảng đơn hàng

```sql
CREATE TABLE IF NOT EXISTS orders (
    tenant_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    payment_status TEXT NOT NULL DEFAULT 'UNPAID',
    expected_amount_minor BIGINT NOT NULL,
    currency CHAR(3) NOT NULL,
    paid_transition_count INTEGER NOT NULL DEFAULT 0,
    last_payment_operation_id TEXT,
    PRIMARY KEY (tenant_id, order_id),
    CHECK (expected_amount_minor > 0),
    CHECK (paid_transition_count >= 0),
    CHECK (payment_status IN ('UNPAID', 'PAID', 'CANCELLED'))
);
```

`paid_transition_count` chỉ dùng để **chứng minh** side effect không lặp trong lab. Ở production, business state machine phải có trạng thái hợp lệ, audit trail, ràng buộc amount/currency và logic refund/chargeback riêng.

### 5.2. Bảng processed events (transactional inbox)

```sql
CREATE TABLE IF NOT EXISTS processed_events (
    consumer_name TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    payment_operation_id TEXT NOT NULL,
    payload_hash CHAR(64) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, tenant_id, event_id)
);
```

Khóa duy nhất thực thi bằng **PostgreSQL index/constraint**, không chỉ bằng `if (!cache.contains(eventId))` trong Java. Hai instances ở hai pods vẫn dùng chung constraint để phân xử concurrent inserts.

### 5.3. Bảng nghiệp vụ chống trùng operation ID

```sql
CREATE TABLE IF NOT EXISTS payment_applications (
    tenant_id TEXT NOT NULL,
    payment_operation_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    amount_minor BIGINT NOT NULL,
    currency CHAR(3) NOT NULL,
    applied_event_id TEXT NOT NULL,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, payment_operation_id)
);
```

Một `payment_operation_id` không thể được apply hai lần cho cùng tenant, kể cả producer phát sự kiện khác `eventId` nhưng trỏ cùng payment operation. Khi gặp conflict, consumer phải **đọc lại order/amount/currency của operation đã ghi** để phân biệt duplicate hợp lệ với dữ liệu trái nhau.

### 5.4. Chuẩn bị bản ghi test

```sql
INSERT INTO orders (
    tenant_id, order_id, payment_status,
    expected_amount_minor, currency,
    paid_transition_count
) VALUES (
    'tenant-a', 'ORD-501', 'UNPAID',
    250000, 'VND', 0
)
ON CONFLICT (tenant_id, order_id) DO NOTHING;
```

**Chạy chỉ trên DB lab** và kiểm tra `orders` có đúng một row UNPAID trước khi thử. Nếu đã chạy lab trước đó, không dùng `ON CONFLICT DO NOTHING` để giả định bản ghi đã được reset.

### 5.5. Invariant kiểm chứng sau xử lý

```sql
SELECT tenant_id, order_id, payment_status,
       paid_transition_count, last_payment_operation_id
FROM orders
WHERE tenant_id='tenant-a' AND order_id='ORD-501';

SELECT consumer_name, tenant_id, event_id,
       payment_operation_id, processed_at
FROM processed_events
WHERE tenant_id='tenant-a'
ORDER BY processed_at;

SELECT tenant_id, payment_operation_id, order_id,
       amount_minor, currency
FROM payment_applications
WHERE tenant_id='tenant-a';
```

Sau khi xử lý nhiều bản lặp của **cùng** event/operation, `paid_transition_count` phải bằng **1**, không phải số lần broker giao delivery. Nếu business transaction lỗi, **không** được tồn tại một inbox record vừa commit mà order vẫn chưa có transition tương ứng.

## 6. Thuật toán xử lý transaction và các nhánh kết quả

### 6.1. Bốn kết quả cần phân biệt

| Kết quả | Điều đã xảy ra trong DB | Consumer nên làm gì? |
|---|---|---|
| `APPLIED` | Inbox mới, operation mới, UPDATE thành công và tất cả đã COMMIT | ACK sau commit |
| `DUPLICATE_EVENT` | Inbox đã có cùng `eventId`, fingerprint/business fields khớp; không UPDATE | ACK delivery lặp |
| `DUPLICATE_OPERATION` | Event ID mới nhưng `paymentOperationId` đã có với đúng order/amount/currency | Ghi nhận event ID mới trong inbox rồi COMMIT, ACK |
| `CONFLICT` | Cùng ID nhưng payload khác, sai order/tenant/amount hoặc state transition bị từ chối | ROLLBACK, phân loại lỗi và đưa terminal/reconcile; không giả ACK thành công |
| `TRANSIENT_DB_FAILURE` | Transaction chưa xác nhận commit, connection/lock/timeout có lỗi | Kiểm tra kết quả chưa rõ; không ACK mù, retry có giới hạn và idempotency |

**Tình huống commit chưa rõ:** `COMMIT` có thể đã được PostgreSQL thực hiện nhưng response bị mất trước khi JDBC biết. Consumer không thể kết luận chắc là rollback. Cách an toàn là **không ACK như thành công**, để message được giao lại; transaction tiếp theo sẽ thấy inbox/operation nếu commit trước đã thành công, hoặc thực thi nếu nó chưa thành công.

### 6.2. Pseudocode đầy đủ

```text
handle(event):
  validate event schema + trusted tenant + signature/ownership
  BEGIN single DB transaction

  insertedInbox = INSERT processed_events(eventId, fingerprint)
                  ON CONFLICT (consumer,tenant,eventId) DO NOTHING

  if not insertedInbox:
      compare stored fingerprint, orderId, paymentOperationId
      if mismatch: ROLLBACK; raise conflict
      COMMIT
      return DUPLICATE_EVENT

  insertedOperation = INSERT payment_applications(operationId,...)
                      ON CONFLICT (tenant,operationId) DO NOTHING

  if not insertedOperation:
      compare existing operation order/amount/currency
      if mismatch: ROLLBACK; raise conflict
      COMMIT newly inserted inbox record
      return DUPLICATE_OPERATION

  updated = UPDATE orders
            SET status='PAID', count=count+1
            WHERE tenant/order match
              AND status='UNPAID'
              AND expected_amount/currency match

  if updated != 1:
      ROLLBACK entire transaction (inbox + operation)
      raise business conflict

  COMMIT entire transaction
  return APPLIED

consumer:
  result = handle(event)
  basicAck(tag,false)       # chỉ sau successful COMMIT
```

Điểm đáng chú ý là nhánh `DUPLICATE_OPERATION` **có thể** commit một inbox record mới cho event ID thứ hai, nhưng **không** thay đổi order/operation lần thứ hai. Cách này chỉ hợp lý khi business operation record đã được xác minh là cùng ý định và cùng dữ liệu quan trọng.

### 6.3. Vì sao INSERT trước UPDATE?

`INSERT ... ON CONFLICT DO NOTHING` trên một unique key giúp:

1. Phân xử race của các consumers **cùng event ID** bằng database constraint.
2. Chặn duplicate sớm trước khi UPDATE.
3. Chỉ cần một DB transaction; nếu UPDATE lỗi, inbox INSERT chưa commit sẽ bị rollback.

Nếu muốn UPDATE trước INSERT trong **cùng transaction**, vẫn có thể atomic, nhưng cần đặc biệt chú ý race side effect và row locking. Pattern **claim inbox trước, apply effect sau** thường dễ chứng minh correctness hơn, miễn không có một transaction khác commit dấu `PROCESSING` trước effect.

### 6.4. Không dùng check-then-act trong RAM

```java
// ANTI-PATTERN: hai process có thể cùng thấy event chưa xử lý.
if (!localCache.contains(eventId)) {
    updateOrder();
    localCache.add(eventId);
}
```

Hai consumers trên hai pods không chia sẻ cache. Dù chia sẻ Redis, một lệnh `SETNX` ngoài PostgreSQL transaction cũng không làm thao tác `UPDATE orders` atomic với dấu dedup. Không nên dùng distributed lock như giải pháp thay thế duy nhất; **database uniqueness, conditional update và transaction** mới là ràng buộc bền vững của phạm vi DB này.

## 7. Java JDBC: một transactional inbox có thể chạy được

Ví dụ dùng **Java 17+, PostgreSQL JDBC Driver 42.x**, RabbitMQ Java Client 5.x ở phần tiếp theo. `PaymentEvent` được serialize bằng một format đơn giản, có `|` làm delimiter, **chỉ dùng cho lab**. Production nên dùng JSON/Avro/Protobuf có schema/versioning và canonicalization rõ ràng.

### 7.1. Cấu trúc event và kiểm tra đầu vào

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.HexFormat;

public final class TransactionalInboxJdbc {
    public static final String CONSUMER =
        "order-payment-projector";

    public record PaymentEvent(
        String tenantId,
        String eventId,
        String orderId,
        String paymentOperationId,
        long amountMinor,
        String currency
    ) {
        public String encode() {
            return String.join("|",
                tenantId, eventId, orderId,
                paymentOperationId,
                Long.toString(amountMinor), currency
            );
        }

        public static PaymentEvent parse(String wire) {
            String[] fields = wire.split("[|]", -1);
            if (fields.length != 6) {
                throw new IllegalArgumentException(
                    "Sai số trường trong message"
                );
            }
            long amount = Long.parseLong(fields[4]);
            PaymentEvent e = new PaymentEvent(
                fields[0], fields[1], fields[2],
                fields[3], amount, fields[5]
            );
            for (String id : new String[] {
                    e.tenantId(), e.eventId(), e.orderId(),
                    e.paymentOperationId()
                }) {
                if (!id.matches("[A-Za-z0-9._:-]{1,100}")) {
                    throw new IllegalArgumentException(
                        "ID không hợp lệ"
                    );
                }
            }
            if (e.amountMinor() <= 0 ||
                !e.currency().matches("[A-Z]{3}")) {
                throw new IllegalArgumentException(
                    "Amount/currency không hợp lệ"
                );
            }
            return e;
        }
    }

    public enum Outcome {
        APPLIED, DUPLICATE_EVENT, DUPLICATE_OPERATION
    }

    public static final class BusinessConflict
            extends RuntimeException {
        public BusinessConflict(String message) {
            super(message);
        }
    }

    private static String sha256(String canonical) {
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(canonical.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(digest);
        } catch (NoSuchAlgorithmException impossible) {
            throw new IllegalStateException(impossible);
        }
    }

    public Outcome applyOnce(
        String jdbcUrl,
        String dbUser,
        String dbPassword,
        PaymentEvent event
    ) throws SQLException {
        // Demo dùng DriverManager/connection cho mỗi message;
        // production dùng DataSource/connection pool có giới hạn.
        try (Connection db = DriverManager.getConnection(
                jdbcUrl, dbUser, dbPassword
             )) {
            db.setAutoCommit(false);
            try {
                Outcome outcome = inTransaction(db, event);
                db.commit(); // ACK RabbitMQ phải ở SAU dòng này
                return outcome;
            } catch (SQLException | RuntimeException failure) {
                try {
                    db.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }

    private Outcome inTransaction(
        Connection db, PaymentEvent e
    ) throws SQLException {
        final String hash = sha256(e.encode());

        int newInbox;
        try (PreparedStatement ps = db.prepareStatement(
                "INSERT INTO processed_events " +
                "(consumer_name, tenant_id, event_id, " +
                "order_id, payment_operation_id, payload_hash) " +
                "VALUES (?,?,?,?,?,?) " +
                "ON CONFLICT (consumer_name,tenant_id,event_id) " +
                "DO NOTHING"
             )) {
            ps.setString(1, CONSUMER);
            ps.setString(2, e.tenantId());
            ps.setString(3, e.eventId());
            ps.setString(4, e.orderId());
            ps.setString(5, e.paymentOperationId());
            ps.setString(6, hash);
            newInbox = ps.executeUpdate();
        }

        if (newInbox == 0) {
            // Dấu inbox đã COMMIT từ một lần trước.
            // Phải kiểm tra payload/event identity.
            try (PreparedStatement ps = db.prepareStatement(
                    "SELECT order_id,payment_operation_id,payload_hash " +
                    "FROM processed_events " +
                    "WHERE consumer_name=? AND tenant_id=? " +
                    "AND event_id=?"
                 )) {
                ps.setString(1, CONSUMER);
                ps.setString(2, e.tenantId());
                ps.setString(3, e.eventId());
                try (ResultSet rs = ps.executeQuery()) {
                    if (!rs.next() ||
                        !e.orderId().equals(rs.getString(1)) ||
                        !e.paymentOperationId().equals(rs.getString(2)) ||
                        !hash.equals(rs.getString(3))) {
                        throw new BusinessConflict(
                            "Event ID trùng nhưng payload xung đột"
                        );
                    }
                }
            }
            return Outcome.DUPLICATE_EVENT;
        }

        int newOperation;
        try (PreparedStatement ps = db.prepareStatement(
                "INSERT INTO payment_applications " +
                "(tenant_id,payment_operation_id,order_id," +
                "amount_minor,currency,applied_event_id) " +
                "VALUES (?,?,?,?,?,?) " +
                "ON CONFLICT (tenant_id,payment_operation_id) " +
                "DO NOTHING"
             )) {
            ps.setString(1, e.tenantId());
            ps.setString(2, e.paymentOperationId());
            ps.setString(3, e.orderId());
            ps.setLong(4, e.amountMinor());
            ps.setString(5, e.currency());
            ps.setString(6, e.eventId());
            newOperation = ps.executeUpdate();
        }

        if (newOperation == 0) {
            try (PreparedStatement ps = db.prepareStatement(
                    "SELECT order_id,amount_minor,currency " +
                    "FROM payment_applications " +
                    "WHERE tenant_id=? AND payment_operation_id=?"
                 )) {
                ps.setString(1, e.tenantId());
                ps.setString(2, e.paymentOperationId());
                try (ResultSet rs = ps.executeQuery()) {
                    if (!rs.next() ||
                        !e.orderId().equals(rs.getString(1)) ||
                        e.amountMinor() != rs.getLong(2) ||
                        !e.currency().equals(rs.getString(3).trim())) {
                        throw new BusinessConflict(
                            "Operation ID trùng nhưng amount/order sai"
                        );
                    }
                }
            }
            // Commit inbox mới cho event ID khác của cùng operation.
            return Outcome.DUPLICATE_OPERATION;
        }

        int updated;
        try (PreparedStatement ps = db.prepareStatement(
                "UPDATE orders SET " +
                "payment_status='PAID', " +
                "paid_transition_count=paid_transition_count+1, " +
                "last_payment_operation_id=? " +
                "WHERE tenant_id=? AND order_id=? " +
                "AND payment_status='UNPAID' " +
                "AND expected_amount_minor=? AND currency=?"
             )) {
            ps.setString(1, e.paymentOperationId());
            ps.setString(2, e.tenantId());
            ps.setString(3, e.orderId());
            ps.setLong(4, e.amountMinor());
            ps.setString(5, e.currency());
            updated = ps.executeUpdate();
        }
        if (updated != 1) {
            // ROLLBACK sẽ xóa cả inbox và operation chưa COMMIT.
            throw new BusinessConflict(
                "Không thể apply: order/state/amount/currency sai"
            );
        }
        return Outcome.APPLIED;
    }
}
```

### 7.2. Phân tích những dòng bắt buộc phải đi cùng nhau

1. `db.setAutoCommit(false)`: JDBC mặc định có thể auto-commit từng statement; nếu bỏ dòng này, bạn **không** còn atomicity giữa inbox và UPDATE.
2. `INSERT ... ON CONFLICT (consumer_name,tenant_id,event_id) DO NOTHING`: sử dụng unique constraint của database để phân xử trùng giữa processes/instances.
3. `newInbox==0`: **đọc và đối chiếu** fingerprint/order/operation; không ACK một event ID bị tái sử dụng với body khác.
4. `payment_applications`: một business operation ID không được áp dụng hai lần, kể cả khi producer tạo hai event IDs.
5. `UPDATE ... WHERE payment_status='UNPAID' AND expected_amount_minor=? AND currency=?`: conditional transition bảo vệ invariant nghiệp vụ, không chỉ tăng counter mù.
6. `db.commit()`: chỉ khi return thành công thì consumer mới gửi RabbitMQ ACK.
7. `catch` và `rollback()`: **mọi** dấu inbox/operation chưa commit cũng mất nếu xảy ra business conflict hoặc SQL error.

Code demo hash **canonical string định dạng cố định** của lab. Nếu production đọc JSON, dùng schema normalization/canonicalization và chọn fields thật sự định nghĩa identity; không hash một chuỗi có whitespace/field order tùy ý rồi coi đó là chứng cứ hai event giống nhau.

### 7.3. Vì sao dữ liệu chưa commit từ consumer khác không đánh lừa inbox?

Nếu hai transactions ở PostgreSQL cùng cố `INSERT` một `eventId` vào unique index, database giải quyết xung đột **ngay trong hệ thống transaction/unique constraint**. Một transaction có thể phải đợi transaction kia commit hoặc rollback. Sau khi:

- **Transaction A commit** inbox + UPDATE → B nhận `ON CONFLICT DO NOTHING`, đọc bản đã commit và không UPDATE.
- **Transaction A rollback** → B có thể INSERT thành công và thực hiện UPDATE của nó.

Điều này mạnh hơn `SELECT COUNT(*)` rồi `INSERT`, vì hai readers có thể cùng thấy `COUNT=0` ở thời điểm trước khi một row được commit. PostgreSQL có thể phát sinh deadlock/serialization errors trong workloads phức tạp; consumer vẫn phải retry có giới hạn và idempotency, không khẳng định mọi transaction luôn thành công.

### 7.4. Một giới hạn có chủ đích

Trong code minh họa, `payment_applications` là business ledger trong **chính PostgreSQL database**. Nó **không** ghi chứng từ tài chính thật và không thực hiện HTTP charge. Nếu một event `PaymentRecorded` đáng tin cậy đã phát từ payment service, consumer projection được bảo vệ. Nếu consumer trực tiếp gọi payment gateway, cần cơ chế bổ sung ở phần 12, không thể dựa vào cùng DB transaction để bảo đảm remote gateway chỉ bị gọi một lần.

## 8. RabbitMQ Java Client: ACK sau khi JDBC đã COMMIT

Mục tiêu của phần này là **nối một AMQP consumer thật với `TransactionalInboxJdbc.applyOnce`**. Để tránh trùng tên queue với workload khác, hãy chỉ chạy trên RabbitMQ **lab/vhost riêng**. Các ví dụ sử dụng RabbitMQ Java Client 5.x, Java 17+ và `org.postgresql:postgresql` JDBC Driver.

### 8.1. Một exchange, một main queue và một terminal DLQ

```text
Direct exchange : lab.inbox.events.x
Routing key     : order.paid
Main queue      : lab.inbox.order-paid.q
Dead exchange   : lab.inbox.failed.x
Terminal DLQ    : lab.inbox.failed.q
```

Topology main queue có DLX trỏ **terminal DLQ** để đưa message sai schema/vi phạm business contract vào nơi điều tra. Ví dụ không bật vòng retry tự động cho mọi SQL error: khi database tạm chết, lab **để message chưa ACK và dừng consumer** để broker redeliver sau khi connection đóng. Production nên có retry/backoff/quorum/DLX theo taxonomy lỗi, không restart nóng vô hạn.

### 8.2. Java consumer hoàn chỉnh

```java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.sql.SQLException;
import java.util.Map;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicReference;

public final class InboxConsumerLab {
    static final String EVENTS_X = "lab.inbox.events.x";
    static final String MAIN_Q = "lab.inbox.order-paid.q";
    static final String FAILED_X = "lab.inbox.failed.x";
    static final String FAILED_Q = "lab.inbox.failed.q";
    static final String ROUTING_KEY = "order.paid";

    static void declare(Channel channel) throws Exception {
        channel.exchangeDeclare(
            EVENTS_X, BuiltinExchangeType.DIRECT, true
        );
        channel.exchangeDeclare(
            FAILED_X, BuiltinExchangeType.DIRECT, true
        );
        channel.queueDeclare(
            MAIN_Q, true, false, false,
            Map.of(
                "x-queue-type", "classic",
                "x-dead-letter-exchange", FAILED_X,
                "x-dead-letter-routing-key", "failed"
            )
        );
        channel.queueDeclare(
            FAILED_Q, true, false, false,
            Map.of("x-queue-type", "classic")
        );
        channel.queueBind(MAIN_Q, EVENTS_X, ROUTING_KEY);
        channel.queueBind(FAILED_Q, FAILED_X, "failed");
    }

    public static void main(String[] args) throws Exception {
        String amqpUri = System.getenv("RABBITMQ_URI");
        String jdbcUrl = System.getenv("JDBC_URL");
        String dbUser = System.getenv("DB_USER");
        String dbPassword = System.getenv("DB_PASSWORD");
        if (amqpUri == null || jdbcUrl == null ||
            dbUser == null || dbPassword == null) {
            throw new IllegalStateException(
                "Thiếu RABBITMQ_URI hoặc JDBC_URL/DB_USER/DB_PASSWORD"
            );
        }
        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(amqpUri);
        factory.setRequestedHeartbeat(30);
        factory.setAutomaticRecoveryEnabled(false); // chỉ lab

        TransactionalInboxJdbc processor =
            new TransactionalInboxJdbc();
        AtomicReference<Exception> fatal =
            new AtomicReference<>();
        CountDownLatch stop = new CountDownLatch(1);

        try (Connection rabbit =
                 factory.newConnection("inbox-consumer-lab");
             Channel channel = rabbit.createChannel()) {
            declare(channel);
            channel.basicQos(4);
            channel.basicConsume(
                MAIN_Q,
                false, // AMQP manual consumer ACK
                (consumerTag, delivery) -> {
                    long tag =
                        delivery.getEnvelope().getDeliveryTag();
                    try {
                        String wire = new String(
                            delivery.getBody(),
                            StandardCharsets.UTF_8
                        );
                        var event =
                            TransactionalInboxJdbc
                                .PaymentEvent.parse(wire);
                        String messageId =
                            delivery.getProperties().getMessageId();
                        if (!event.eventId().equals(messageId)) {
                            throw new IllegalArgumentException(
                                "messageId khác eventId"
                            );
                        }

                        var outcome = processor.applyOnce(
                            jdbcUrl, dbUser, dbPassword, event
                        );
                        // APPLY/DEDUP đã COMMIT ở PostgreSQL.
                        // ACK phải dùng delivery tag cùng channel.
                        channel.basicAck(tag, false);
                        System.out.println(
                            event.eventId() + " → " + outcome
                        );
                    } catch (
                        IllegalArgumentException |
                        TransactionalInboxJdbc.BusinessConflict bad
                    ) {
                        // LAB: lỗi vĩnh viễn → terminal DLX.
                        // Production: lưu nguyên nhân an toàn,
                        // kiểm tra quyền, không log full payload.
                        System.err.println(
                            "Message conflict/invalid: " +
                            bad.getClass().getSimpleName()
                        );
                        channel.basicNack(tag, false, false);
                    } catch (SQLException dbFailure) {
                        // Có thể là COMMIT UNKNOWN; KHÔNG ACK.
                        // Dừng consumer lab để close channel và
                        // broker tự redeliver sau khi connection đóng.
                        fatal.compareAndSet(null, dbFailure);
                        stop.countDown();
                    } catch (Exception unexpected) {
                        fatal.compareAndSet(null, unexpected);
                        stop.countDown();
                    }
                },
                consumerTag -> {
                    System.err.println(
                        "Consumer cancelled: " + consumerTag
                    );
                    stop.countDown();
                }
            );

            System.out.println(
                "Consuming " + MAIN_Q +
                "; terminate process to stop lab"
            );
            stop.await(); // chờ lỗi/stop; Ctrl+C cũng đóng process
            if (fatal.get() != null) {
                throw new IllegalStateException(
                    "DB/channel outcome cần reconcile",
                    fatal.get()
                );
            }
        }
    }
}
```

**Các ranh giới an toàn:**

- Mỗi delivery gọi `applyOnce` và **chờ JDBC return sau `COMMIT`** rồi mới ACK.
- Khi business conflict rõ ràng, ví dụ cùng eventId khác payload, code reject không requeue sang terminal queue. Việc điều tra/replay phải kiểm tra nguyên nhân trước.
- Khi `SQLException` hoặc kết quả `COMMIT` chưa rõ, code **không ACK**. Sau khi app đóng connection, broker có thể requeue Unacked. Consumer idempotent sẽ xử lý an toàn ở lần sau.
- Demo tắt automatic connection recovery để dễ nhìn failure window; production cần supervisor, backoff và reconnect strategy đúng version.
- `basicQos(4)` hạn chế Unacked delivery theo consumer; không tạo bốn transaction workers song song.
- Code mở JDBC connection cho mỗi delivery để độc lập và dễ học; production dùng **connection pool có giới hạn**, timeout, metrics và tránh giữ DB transaction trong lúc chờ API ngoài.

### 8.3. Publisher lab có confirms và mandatory returns

Dùng một Java process khác để publish ba bản message (hai `eventId` khác nhau nhưng cùng `paymentOperationId`):

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicBoolean;

public final class InboxPublisherLab {
    static void send(
        Channel channel,
        AtomicBoolean returned,
        TransactionalInboxJdbc.PaymentEvent event
    ) throws Exception {
        returned.set(false); // Một publish outstanding trong lab
        AMQP.BasicProperties properties =
            new AMQP.BasicProperties.Builder()
                .messageId(event.eventId())
                .contentType("text/plain")
                .deliveryMode(2)
                .build();

        channel.basicPublish(
            InboxConsumerLab.EVENTS_X,
            InboxConsumerLab.ROUTING_KEY,
            true, // mandatory
            properties,
            event.encode().getBytes(StandardCharsets.UTF_8)
        );
        channel.waitForConfirmsOrDie(5_000);
        if (returned.get()) {
            throw new IllegalStateException(
                "Unroutable: " + event.eventId()
            );
        }
        System.out.println("PUBLISHED " + event.eventId());
    }

    public static void main(String[] args) throws Exception {
        String uri = System.getenv("RABBITMQ_URI");
        if (uri == null) {
            throw new IllegalStateException("Thiếu RABBITMQ_URI");
        }
        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(uri);

        try (Connection conn =
                 factory.newConnection("inbox-publisher-lab");
             Channel channel = conn.createChannel()) {
            InboxConsumerLab.declare(channel);
            channel.confirmSelect();
            AtomicBoolean returned = new AtomicBoolean();
            channel.addReturnListener(
                r -> returned.set(true)
            );

            var e = new TransactionalInboxJdbc.PaymentEvent(
                "tenant-a", "evt-pay-501", "ORD-501",
                "payop-501", 250000L, "VND"
            );
            send(channel, returned, e);
            send(channel, returned, e); // bản publish thứ hai

            var sameOp = new TransactionalInboxJdbc.PaymentEvent(
                "tenant-a", "evt-pay-501-copy", "ORD-501",
                "payop-501", 250000L, "VND"
            );
            send(channel, returned, sameOp);
        }
    }
}
```

**Kết quả DB mong đợi sau cả ba publishes:** một `orders` row chuyển `PAID` với `paid_transition_count=1`, hai inbox rows (`evt-pay-501` và `evt-pay-501-copy`) và một `payment_applications` row `payop-501`. Số lần RabbitMQ deliver/callback có thể là ba hoặc nhiều hơn nếu xảy ra redelivery, nhưng business transition không tăng thêm.

### 8.4. Về độ tin cậy của publisher đầu vào

Publisher confirm ACK không đồng nghĩa consumer đã COMMIT. Ngược lại, nếu publisher gửi event rồi bị mất confirm, nó có thể **retry cùng eventId**, khiến broker có hai bản publish. Consumer dùng transactional inbox để chặn side effect lặp. Nếu event được tạo trong một transaction nghiệp vụ tại producer, nên dùng **transactional outbox** để không mất sự kiện sau producer DB commit trước khi publish.

Để dùng ví dụ trên production, cần thêm bounded publisher confirms/outbox, retry với backoff, queue durability/quorum phù hợp, tránh dùng `AtomicBoolean` shared cho nhiều concurrent publishes. Trong lab này mỗi `send` chờ confirm xong mới gửi bản tiếp theo nên phép đo routing đơn giản.

## 9. Spring AMQP: `@Transactional` ở service, ACK sau khi listener trả về

Trong Spring Boot/Spring AMQP, cách phổ biến là để listener **gọi đồng bộ một transactional service** cập nhật database, rồi trả về thành công. Với `AcknowledgeMode.AUTO` của **Spring container**, ACK thường được gửi **sau khi listener method hoàn thành không ném lỗi**. `AUTO` ở đây **không phải** AMQP `autoAck=true` (fire-and-forget).

### 9.1. Tách service transaction khỏi listener

```mermaid
sequenceDiagram
    autonumber
    participant R as RabbitMQ
    participant L as @RabbitListener
    participant S as @Transactional service bean
    participant DB as PostgreSQL
    R->>L: Deliver PaymentRecorded
    L->>S: apply(event) qua Spring proxy
    S->>DB: BEGIN + INSERT inbox
    S->>DB: INSERT operation + UPDATE orders
    S->>DB: COMMIT
    DB-->>S: Commit thành công
    S-->>L: APPLIED / DUPLICATE
    L-->>R: Listener return → Spring container ACK
```

Mối quan hệ đúng:

- DB transaction bao gồm **cả inbox và business UPDATE**.
- Listener gọi bean service qua **Spring AOP proxy**, để `@Transactional` thực sự bắt đầu và commit transaction.
- Listener **không nuốt lỗi transaction** rồi return thành công; nếu DB rollback/commit thất bại, listener phải cho container biết lỗi để tránh ACK như success.
- Cấu hình lỗi consumer phải chống **requeue nóng**; lựa chọn retry/DLX dựa vào lỗi tạm/vĩnh viễn, không phụ thuộc mỗi annotation `@Transactional`.

### 9.2. Ví dụ Spring JDBC transactional service

Đoạn sau là **một class độc lập trong ứng dụng Spring có `JdbcTemplate`, DataSource và transaction manager PostgreSQL phù hợp**. Để tránh lập lại code Java JDBC dài của phần 7, nó sử dụng cùng record lab `TransactionalInboxJdbc.PaymentEvent` (hoặc thay bằng DTO/schema validation thật).

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.HexFormat;
import java.util.Objects;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class SpringOrderPaymentService {
    private final JdbcTemplate jdbc;
    private static final String NAME = "order-payment-projector";

    public SpringOrderPaymentService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    private static String fingerprint(String wire) {
        try {
            byte[] bytes = MessageDigest.getInstance("SHA-256")
                .digest(wire.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(bytes);
        } catch (Exception impossible) {
            throw new IllegalStateException(impossible);
        }
    }

    public enum Outcome {
        APPLIED, DUPLICATE_EVENT, DUPLICATE_OPERATION
    }

    public static final class Conflict extends RuntimeException {
        public Conflict(String reason) { super(reason); }
    }

    @Transactional
    public Outcome apply(TransactionalInboxJdbc.PaymentEvent e) {
        String hash = fingerprint(e.encode());

        int inbox = jdbc.update(
            "INSERT INTO processed_events " +
            "(consumer_name,tenant_id,event_id,order_id," +
            "payment_operation_id,payload_hash) " +
            "VALUES (?,?,?,?,?,?) " +
            "ON CONFLICT (consumer_name,tenant_id,event_id) " +
            "DO NOTHING",
            NAME, e.tenantId(), e.eventId(), e.orderId(),
            e.paymentOperationId(), hash
        );
        if (inbox == 0) {
            var old = jdbc.queryForObject(
                "SELECT order_id,payment_operation_id,payload_hash " +
                "FROM processed_events " +
                "WHERE consumer_name=? AND tenant_id=? AND event_id=?",
                (rs, row) -> new String[] {
                    rs.getString(1), rs.getString(2), rs.getString(3)
                },
                NAME, e.tenantId(), e.eventId()
            );
            if (old == null ||
                !e.orderId().equals(old[0]) ||
                !e.paymentOperationId().equals(old[1]) ||
                !hash.equals(old[2])) {
                throw new Conflict("Event ID trùng, payload khác");
            }
            return Outcome.DUPLICATE_EVENT;
        }

        int operation = jdbc.update(
            "INSERT INTO payment_applications " +
            "(tenant_id,payment_operation_id,order_id," +
            "amount_minor,currency,applied_event_id) " +
            "VALUES (?,?,?,?,?,?) " +
            "ON CONFLICT (tenant_id,payment_operation_id) " +
            "DO NOTHING",
            e.tenantId(), e.paymentOperationId(), e.orderId(),
            e.amountMinor(), e.currency(), e.eventId()
        );
        if (operation == 0) {
            var old = jdbc.queryForObject(
                "SELECT order_id,amount_minor,currency " +
                "FROM payment_applications " +
                "WHERE tenant_id=? AND payment_operation_id=?",
                (rs, row) -> new Object[] {
                    rs.getString(1), rs.getLong(2),
                    rs.getString(3).trim()
                },
                e.tenantId(), e.paymentOperationId()
            );
            if (old == null ||
                !Objects.equals(old[0], e.orderId()) ||
                !Objects.equals(old[1], e.amountMinor()) ||
                !Objects.equals(old[2], e.currency())) {
                throw new Conflict("Operation ID có dữ liệu khác");
            }
            return Outcome.DUPLICATE_OPERATION;
        }

        int updated = jdbc.update(
            "UPDATE orders SET payment_status='PAID', " +
            "paid_transition_count=paid_transition_count+1, " +
            "last_payment_operation_id=? " +
            "WHERE tenant_id=? AND order_id=? " +
            "AND payment_status='UNPAID' " +
            "AND expected_amount_minor=? AND currency=?",
            e.paymentOperationId(), e.tenantId(), e.orderId(),
            e.amountMinor(), e.currency()
        );
        if (updated != 1) {
            // RuntimeException => Spring transaction rollback.
            throw new Conflict("Business invariant không hợp lệ");
        }
        return Outcome.APPLIED;
    }
}
```

Đây là **transaction trên một PostgreSQL DataSource**. Mọi `JdbcTemplate` statement chạy dưới Spring transaction manager tương ứng phải dùng **cùng transactional connection**. Tránh gọi `REQUIRES_NEW` cho việc INSERT inbox hoặc UPDATE trong ví dụ nếu mục đích là một transaction atomic; transaction mới có thể commit dấu và business update ở hai thời điểm khác nhau.

**Dấu inbox không được commit sớm:** khi `throw new Conflict(...)`, Spring mặc định rollback đối với unchecked exception; cả inbox và operation INSERT chưa commit bị rollback. Nếu dùng checked exceptions, phải hiểu chính sách rollback của Spring và cấu hình `rollbackFor` khi thích hợp.

### 9.3. Listener Spring và container factory

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.stereotype.Component;

@Configuration
class InboxListenerConfig {
    @Bean("inboxListenerFactory")
    SimpleRabbitListenerContainerFactory inboxFactory(
        ConnectionFactory cf
    ) {
        var f = new SimpleRabbitListenerContainerFactory();
        f.setConnectionFactory(cf);
        f.setConcurrentConsumers(2);
        f.setMaxConcurrentConsumers(2);
        f.setPrefetchCount(8);
        f.setAcknowledgeMode(AcknowledgeMode.AUTO);
        // LAB: không hot-requeue lỗi; DLX terminal được khai báo.
        // Production: phân loại SQL transient để delayed retry.
        f.setDefaultRequeueRejected(false);
        return f;
    }
}

@Component
class OrderPaidSpringListener {
    private final SpringOrderPaymentService service;

    OrderPaidSpringListener(SpringOrderPaymentService service) {
        this.service = service;
    }

    @RabbitListener(
        queues = "lab.inbox.order-paid.q",
        containerFactory = "inboxListenerFactory"
    )
    public void onMessage(Message message) {
        String wire = new String(
            message.getBody(), StandardCharsets.UTF_8
        );
        var event =
            TransactionalInboxJdbc.PaymentEvent.parse(wire);
        if (!event.eventId().equals(
                message.getMessageProperties().getMessageId()
            )) {
            throw new IllegalArgumentException("messageId mismatch");
        }
        // Spring proxy commit xong thì method này mới return.
        service.apply(event);
        // KHÔNG tự gọi basicAck trong AUTO mode.
    }
}
```

`AcknowledgeMode.AUTO` là auto acknowledgement **do container điều khiển sau handler**, không phải RabbitMQ `autoAck=true`. Để tránh hot retry khi DB outage, ví dụ đặt `defaultRequeueRejected=false` và main queue có terminal DLX. **Trong production**, SQL timeout thường là lỗi tạm thời và cần route sang **delayed retry với giới hạn**, không đẩy toàn bộ lỗi DB vào DLQ vĩnh viễn một cách máy móc.

### 9.4. Các lỗi tích hợp Spring cần tránh

| Sai lầm | Hậu quả | Cách tránh |
|---|---|---|
| `@Transactional` ở private method hoặc tự gọi `this.apply()` | Spring proxy có thể không mở transaction như mong muốn | Dùng service bean được inject và public method qua proxy |
| `@Transactional` chỉ bao phủ INSERT inbox; UPDATE dùng transaction khác | Dấu và effect không atomic | Dùng cùng transaction manager/connection |
| Catch DB exception trong listener rồi `return` | AUTO container có thể ACK bản chưa commit | Propagate exception và dùng error policy phù hợp |
| Listener gọi async `executor.submit` rồi `return` | ACK trước khi task thật sự COMMIT | Chờ completion hoặc thiết kế handoff bền vững/async acknowledgement đúng framework |
| Dùng `AcknowledgeMode.NONE` | Broker autoAck khi giao, có thể mất việc khi crash | Dùng AUTO hoặc MANUAL phù hợp |
| Dùng `RabbitTransactionManager` mà cho rằng DB cũng atomic | RabbitMQ và DB vẫn là hai resource managers | Tách DB transaction và consumer ACK, dùng inbox/outbox |
| Hai consumers cùng dùng check-then-act cache | Race giữa instances | Unique constraint/conditional update ở DB |
| Lỗi DB tạo immediate requeue liên tục | Retry storm/DB outage trầm trọng | Delay/backoff, circuit breaker, terminal policy |

### 9.5. Có cần `channelTransacted=true`?

Spring AMQP hỗ trợ AMQP channel transactions, nhưng **RabbitMQ channel transaction không tự tạo XA transaction với PostgreSQL**. Kể cả trong cấu hình Spring phối hợp database transaction và channel transaction theo phương án **best-efforts one-phase commit**, vẫn cần xem failure window của hai resource managers.

Đối với chủ đề của bài, một pattern rõ ràng và phổ biến hơn là:

```text
DB @Transactional {
   INSERT inbox
   UPDATE business
}
Spring AUTO ACK sau khi service đã commit
```

Không coi `channelTransacted` là cách loại bỏ nhu cầu idempotency. Nếu một business workflow cần transaction phân tán thật, phải đánh giá XA/2PC hoặc thiết kế saga/outbox theo khả năng hạ tầng và SLA; không tự suy đoán rằng `@Transactional` trên Java method bao phủ cả broker lẫn DB.

## 10. Hai consumers cùng xử lý một event: database phân xử thế nào?

### 10.1. Race với cùng `eventId`

```mermaid
sequenceDiagram
    autonumber
    participant A as Consumer A / Pod 1
    participant DB as PostgreSQL unique index
    participant B as Consumer B / Pod 2
    A->>DB: BEGIN; INSERT inbox(evt-pay-501)
    B->>DB: BEGIN; INSERT inbox(evt-pay-501)
    Note over DB,B: B có thể đợi A COMMIT hoặc ROLLBACK
    A->>DB: INSERT operation; UPDATE ORD-501
    A->>DB: COMMIT inbox + operation + order
    DB-->>B: ON CONFLICT DO NOTHING
    B->>DB: SELECT existing fingerprint/order/op
    B->>DB: COMMIT no-op
    A-->>A: ACK delivery riêng của A
    B-->>B: ACK delivery riêng của B
```

Hai deliveries có thể đến từ hai lần publish có cùng event ID hoặc redelivery. Database **không** cho hai transactions cùng commit cùng một primary key. Điều kiện correctness nằm ở **unique key đã chọn** và việc mọi side effect liên quan được giữ **trong cùng transaction**.

### 10.2. Nếu transaction A rollback

Nếu A INSERT inbox nhưng sau đó phát hiện `amountMinor` sai và rollback, dấu inbox từ A cũng biến mất. B có thể INSERT thành công hoặc xử lý lỗi tương ứng với event của B. Không được tạo trạng thái “đã xử lý” từ một row **chưa commit**.

**Ngược lại**, nếu A mở `REQUIRES_NEW` để ghi inbox và commit riêng, sau đó UPDATE business rollback, consumer B có thể thấy inbox đã có và bỏ qua event → mất công việc. Đây là lỗi ranh giới transaction chứ không phải lỗi của RabbitMQ.

### 10.3. Race với hai `eventId` nhưng cùng `paymentOperationId`

```text
evt-pay-501       → operationId=payop-501
evt-pay-501-copy  → operationId=payop-501
```

Hai inbox inserts không xung đột vì event IDs khác nhau. Tuy nhiên `payment_applications` unique key `(tenant_id,payment_operation_id)` chỉ cho phép một operation insert mới. Sau commit:

- Một transaction thắng và apply `UNPAID → PAID`.
- Transaction kia phát hiện operation đã có, đối chiếu order/amount/currency và trả `DUPLICATE_OPERATION`; nó có thể commit inbox row mới của event ID thứ hai, **không** UPDATE order.
- Nếu operation ID bị tái sử dụng với amount/order khác, đó là **business conflict**, phải rollback/investigate.

Nếu không có operation ledger, conditional `UPDATE status='UNPAID'` vẫn có thể ngăn lần tăng counter thứ hai, nhưng bạn khó phân biệt sự kiện trùng hợp lệ với một ý định thu tiền khác sai contract.

### 10.4. Isolation level và các lỗi SQL cần dự kiến

Ví dụ phù hợp với PostgreSQL **READ COMMITTED** thông thường và `ON CONFLICT`. Không cần bật `SERIALIZABLE` cho mọi event chỉ để chống duplicate theo một unique key, nhưng trong hệ thống thật vẫn phải:

1. Dùng primary/unique constraints đúng, không dùng `SELECT COUNT(*)` trong RAM như khóa.
2. Kiểm tra **số hàng cập nhật** khi thực thi business state transition.
3. Xử lý deadlock `40P01`, serialization failure `40001`, timeout/connection errors theo chính sách retry đã giới hạn.
4. Chấp nhận `COMMIT UNKNOWN`: sau mất connection, để consumer redeliver/reconcile thay vì giả định rollback.
5. Giữ transaction ngắn và không gọi HTTP provider/sleep chờ retry trong khi đang giữ database row locks.

**Điểm giới hạn:** inbox/idempotency chỉ ngăn xử lý lặp theo ID đã định nghĩa. Nó không tự ngăn hai business operations **thực sự khác nhau** làm sai số dư. Những invariant như tồn kho không âm, chuyển trạng thái hợp lệ, chống chi tiêu vượt hạn mức cần được enforce bằng constraints, conditional updates và locking phù hợp.

## 11. Failure windows: kết quả nào an toàn khi crash xảy ra?

### 11.1. Bảng thứ tự sự kiện

| Thời điểm lỗi | Inbox trong DB | Business effect trong DB | Tình trạng RabbitMQ | Khi redelivery |
|---|---|---|---|---|
| Trước `BEGIN` | Chưa có | Chưa có | Delivery chưa ACK | Xử lý từ đầu |
| Sau INSERT inbox nhưng trước UPDATE/COMMIT | **Chưa commit** | Chưa commit | Delivery chưa ACK | DB rollback rồi xử lý từ đầu |
| Sau UPDATE nhưng trước COMMIT | Chưa commit | Chưa commit | Delivery chưa ACK | DB rollback, không lặp effect đã commit |
| Trong COMMIT, JDBC mất response | **UNKNOWN** | **UNKNOWN** | Delivery chưa ACK nếu chưa gửi ACK | Kiểm tra qua inbox/unique key ở lần xử lý tiếp |
| Sau COMMIT nhưng trước ACK | **Đã commit** | **Đã commit** | Broker có thể giao lại | Nhánh duplicate, không UPDATE |
| ACK gửi đi nhưng mất kết nối trước khi biết broker nhận | Đã commit | Đã commit | Có thể đã ACK hoặc redeliver | Cả hai đều an toàn với DB effect |
| ACK **trước** COMMIT (anti-pattern) | Có thể không | Có thể không | Broker có thể xóa delivery | **Có nguy cơ mất business effect** |

### 11.2. Timeline quan trọng nhất

```mermaid
sequenceDiagram
    autonumber
    participant R as RabbitMQ
    participant A as Consumer A
    participant DB as PostgreSQL
    participant B as Consumer B
    R->>A: Deliver evt-pay-501
    A->>DB: BEGIN, INSERT inbox + UPDATE order
    DB-->>A: COMMIT OK
    Note over A: Crash trước basic.ack
    R->>B: Redeliver evt-pay-501
    B->>DB: INSERT inbox ON CONFLICT DO NOTHING
    DB-->>B: Duplicate + fingerprint hợp lệ
    B-->>R: basic.ack delivery mới
```

Không thể loại bỏ hoàn toàn failure window giữa DB commit và broker ACK nếu không có một cơ chế atomic xuyên cả hai resources. **Transactional inbox cố ý biến redelivery từ vấn đề sang thao tác no-op an toàn**.

### 11.3. Phân biệt `redelivered` và duplicate

RabbitMQ `Envelope.isRedeliver()` có thể báo message đã được giao trước, nhưng:

- `redelivered=true` **không chứng minh** lần xử lý trước đã COMMIT DB; có thể crash trước commit.
- `redelivered=false` **không chứng minh** event chưa từng được xử lý; publisher có thể gửi một **bản publish mới** với cùng event ID sau confirm timeout.
- Header `x-death` là lịch sử **dead-letter**, không phải sổ tất cả lần consumer gọi business handler.

Nguồn sự thật cho câu hỏi “event/operation này đã áp dụng business effect chưa?” phải là **inbox/ledger/invariant của database** và kết quả đối soát downstream, không phải AMQP delivery metadata.

### 11.4. Vì sao `basicAck` cũng có thể không chắc kết quả?

Consumer ACK là frame gửi một chiều. Client không nhận một ACK-of-ACK cho từng consumer acknowledgement. Nếu connection mất sau khi client gọi `basicAck`, ứng dụng không thể luôn biết broker đã xử lý frame chưa. Việc cố gửi ACK lần thứ hai trên channel mới hoặc dùng delivery tag cũ **không** giải quyết; delivery tags thuộc **channel nhận message**, ACK sai channel sẽ gây lỗi protocol.

Với manual ACK, hãy ACK **một lần trên đúng channel** sau commit, và chấp nhận khả năng broker redeliver nếu ACK thất lạc. Đừng dùng `multiple=true` trong handler xử lý tasks song song nếu những delivery có tag nhỏ hơn chưa COMMIT.

## 12. Khi side effect ở ngoài PostgreSQL: không phải cùng transaction

### 12.1. Payment provider là ranh giới khác

Giả sử consumer **trực tiếp gọi** `capturePayment`:

```text
BEGIN PostgreSQL
  INSERT inbox(eventId)
  HTTP POST /capture(paymentOperationId)
  UPDATE order
COMMIT PostgreSQL
```

Đây **không** phải transaction nguyên tử với payment provider. Nếu provider đã thu tiền nhưng HTTP response timeout và PostgreSQL rollback, inbox cũng rollback; lần retry có thể **thu tiền lần thứ hai** nếu không có idempotency ở provider.

Hãy phân biệt:

- **Duplicate event processing trong một database:** có thể bảo vệ bằng inbox + DB transaction + unique keys.
- **Một payment operation với provider bên ngoài:** cần **provider idempotency key, status lookup/reconciliation, state machine và audit trail**.
- **Một email gửi tới bên ngoài:** không thể rollback email đã gửi chỉ vì DB rollback; dùng outbox cho việc phát lệnh gửi và dedup/idempotency ở receiver khi có hỗ trợ.

### 12.2. Mô hình operation state machine

```text
NEW → REQUESTED → UNKNOWN → CONFIRMED / FAILED
             ↘ CONFIRMED / FAILED
```

Khi HTTP timeout sau request, lưu trạng thái `UNKNOWN` và tra cứu provider theo **cùng** `paymentOperationId`/idempotency key; không tạo operation ID mới rồi charge lại mù. Nếu provider không hỗ trợ idempotency/query status, phải thừa nhận **không thể chứng minh exactly-once external effect** chỉ bằng RabbitMQ và PostgreSQL.

### 12.3. Khi consumer còn cần phát sự kiện tiếp: transactional outbox

Ví dụ sau khi `OrderPaid` được apply, hệ thống cần phát `OrderReadyForShipment`. Không nên trong cùng method transaction:

```java
// ANTI-PATTERN: database và RabbitMQ publish không atomic.
database.updateOrderPaid();
rabbitTemplate.convertAndSend("shipping.x", "ship.ready", event);
```

Nếu database commit nhưng app chết trước publish, event shipment có thể bị mất. Nếu publish trước database commit rồi transaction rollback, downstream có thể nhận một event cho state chưa tồn tại.

Thay vào đó, ghi **outbox row cùng transaction với inbox + business UPDATE**:

```sql
CREATE TABLE IF NOT EXISTS outbox_events (
    event_id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    exchange_name TEXT NOT NULL,
    routing_key TEXT NOT NULL,
    payload JSONB NOT NULL,
    publish_status TEXT NOT NULL DEFAULT 'PENDING',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

```text
BEGIN DB TRANSACTION
  INSERT processed_events  (inbox)
  UPDATE orders             (business)
  INSERT outbox_events      (event cần publish tiếp)
COMMIT toàn bộ
ACK message nguồn

Outbox dispatcher:
  lấy row PENDING có giới hạn
  publish persistent event + mandatory/returns + publisher confirms
  cập nhật SENT khi broker nhận
```

Dispatcher có thể crash sau publisher confirm nhưng trước khi đánh dấu `SENT`, khiến event outbox được publish lại. Consumer downstream vẫn phải idempotent; outbox giải quyết **mất event sau DB commit**, không bảo đảm chỉ publish đúng một bản.

### 12.4. Saga và compensation khi có nhiều hệ thống

Nếu workflow gồm `Order DB → Inventory DB → Payment Provider → Shipment Service`, không nên giả một PostgreSQL transaction bao phủ tất cả. Dùng các bước saga/compensation, outbox/inbox ở từng ranh giới, idempotency key và trạng thái **pending/confirmed/compensated** được audit.

Compensation không luôn là rollback thực: “hoàn tiền sau khi đã thu” là một **giao dịch mới**, có identity, kiểm soát lỗi và đối soát riêng. Đừng coi dead-letter/retry hoặc rollback inbox là cách tự động hoàn tác tác dụng phụ bên ngoài.

## 13. RabbitMQ retry, dead-letter, quorum và thứ tự nghiệp vụ

### 13.1. Retry không thay thế transaction

Khi PostgreSQL bị timeout, consumer có thể:

1. Giữ delivery chưa ACK rồi đóng/recover channel có kiểm soát để broker redeliver.
2. Reject không requeue sang một **retry queue có TTL + DLX**, sau đó message quay lại main queue.
3. Dùng retry interceptor có delay hữu hạn ở ứng dụng hoặc built-in delayed retry của quorum queue khi phiên bản hỗ trợ.
4. Dừng/pause consumer và circuit breaker nếu DB thực sự đang outage, tránh phá tải thêm.

Mọi chiến lược vẫn cần **transactional inbox**, vì một lần xử lý trước có thể đã commit rồi mất ACK. Retry làm tăng xác suất duplicate delivery; nó không chứng minh side effect chưa từng xảy ra.

### 13.2. DLX, `nack` và terminal DLQ

```mermaid
flowchart TD
    Q[("Main orders.paid.q")] --> C["Consumer / DB transaction"]
    C -->|"Commit hoặc duplicate hợp lệ"| ACK["ACK source"]
    C -->|"Transient DB error"| DECIDE{"Retry budget + backoff"}
    DECIDE -->|"còn budget"| WAIT[("Retry wait queue<br/>TTL + DLX")]
    WAIT --> Q
    DECIDE -->|"hết budget"| FAIL[("Terminal DLQ / reconcile")]
    C -->|"Payload/tenant conflict"| FAIL
```

Nếu main queue có **một** DLX cố định, `basicNack(tag,false,false)` sẽ đi theo DLX đó; nó không tự chọn retry wait hay terminal tùy loại lỗi. Để phân nhánh đúng, cần application-managed republish có confirms + ACK nguồn sau handoff, topology riêng hoặc broker feature phù hợp.

Đừng dùng `basicNack(tag,false,true)` vô hạn khi DB down: RabbitMQ có thể giao lại ngay và tạo **hot redelivery loop**. Chọn retry hữu hạn, delay, circuit breaker, queue/consumer capacity và terminal runbook.

### 13.3. Vì sao quorum queue cũng cần inbox?

Quorum queue dùng replication/leader/majority để tăng độ bền của **trạng thái queue** trong điều kiện cấu hình phù hợp. Nhưng:

- Nó không tham gia PostgreSQL transaction.
- Khi consumer commit rồi mất ACK, delivery vẫn có thể được giao lại.
- Failover/leader transition có thể làm các unacknowledged messages được redeliver.
- Delivery limit và dead-letter strategy thay đổi hành vi poison messages, nhưng không tạo exactly-once business effect.
- Với quorum at-least-once dead-lettering, broker có thể giữ message pending để tăng an toàn khi target unavailable, đồng thời tạo khả năng duplicate ở target và cần giám sát resource usage.

Vì vậy **quorum replication bảo vệ message storage**, còn **transactional inbox bảo vệ business database effect**. Hai lớp bổ sung nhau.

### 13.4. Khi message đến khác thứ tự nghiệp vụ

Ví dụ:

```text
OrderCreated(orderId=ORD-501, version=1) → bị retry 30 giây
OrderPaid(orderId=ORD-501, version=2)    → consumer xử lý ngay
```

Transactional inbox chỉ nói version 2 đã từng xử lý hay chưa; nó **không** tự tạo ra order row và không đảm bảo thứ tự business. Trong JDBC ví dụ, `UPDATE orders` sẽ tác động 0 hàng nếu order chưa tồn tại/không UNPAID và transaction rollback. Muốn xử lý đúng cần:

- Chọn mô hình versioned aggregate và **conditional `last_version = incoming_version - 1`**.
- Khi thiếu version, park/reconcile event theo key với retry có giới hạn, không hot-loop.
- Dùng sharding hoặc một active serial processor theo `orderId` nếu domain đòi ordered processing.
- Đảm bảo publisher/outbox dispatcher phát đúng version order trong cùng key.

Không bỏ qua version 1 chỉ vì version 2 đã đến và inbox chưa có nó, trừ khi domain cho phép full-state snapshots thay vì events chứa side effect bắt buộc.

### 13.5. Prefetch và concurrent consumers chỉ quyết định số công việc đang nhận

`basicQos(8)` có thể cho một consumer giữ tám deliveries chưa ACK; hai consumers có thể giữ khoảng 16. Nếu database cần xử lý tuần tự theo một business key, tăng prefetch hoặc pod count không được xem là thay thế version guard/transaction.

Ngược lại, unique index và PostgreSQL row locks có thể giữ correctness ngay cả khi nhiều consumers xử lý concurrent duplicates, nhưng **throughput thực** vẫn phụ thuộc DB latency, transaction length, connection pool, CPU, quorum queue I/O và network. Tăng concurrency quá mức có thể gây lock contention, deadlocks hoặc DB pool starvation.

## 14. Vận hành: quan sát DB commit khác với broker ACK

### 14.1. Nhóm metrics cần có

| Metric/tín hiệu | Nguồn | Nó nói được gì? |
|---|---|---|
| `messages_ready` | RabbitMQ queue | Số messages đang chờ giao |
| `messages_unacknowledged` | RabbitMQ queue | Số deliveries broker đang chờ consumer ACK |
| Consumer deliver/ACK/redelivery rates | RabbitMQ | Tiến độ giao và xác nhận |
| `inbox_insert_applied_total` | Application/DB | Bao nhiêu event IDs mới được ghi trong committed DB transaction |
| `inbox_duplicate_event_total` | Application/DB | Bao nhiêu deliveries được xác nhận duplicate event |
| `inbox_duplicate_operation_total` | Application/DB | Bao nhiêu events khác ID cùng business operation |
| `inbox_payload_conflict_total` | Application | Bao nhiêu duplicate keys có dữ liệu xung đột |
| `business_transition_committed_total` | Application/DB | Bao nhiêu business transitions thật được commit |
| `business_transaction_rollback_total` | Application/DB | Số lần rollback do transient/invariant conflicts |
| `db_transaction_latency_seconds` | Application/DB | DB còn đủ throughput cho tải không? |
| `db_lock_wait_seconds` | PostgreSQL | Concurrency có gây contention ở unique index/order row không? |
| `consumer_commit_unknown_total` | Application | Những lần mất kết nối/COMMIT result chưa rõ |
| `outbox_pending_age_seconds` | Application/DB | Event đi tiếp đã commit nhưng chưa publish trong bao lâu? |
| DLQ age/terminal count | RabbitMQ/app | Event không tự hoàn tất cần điều tra |
| Provider UNKNOWN/reconciled counts | External integration | Có tác dụng phụ bên ngoài chưa rõ kết quả không? |

Các tên như `inbox_duplicate_event_total` là **đề xuất instrumentation của ứng dụng**, không phải RabbitMQ mặc định tự xuất tên đó. Không dùng `eventId`, `orderId` hoặc account ID làm label thời gian thực cho mọi event vì cardinality lớn; lưu trong structured logs/traces có retention và access control.

### 14.2. Một transaction thành công có thể vẫn thấy RabbitMQ redelivery

Nếu `business_transition_committed_total=1` nhưng `consumer_delivery_total=3`, đừng vội kết luận bug: có thể một event đã được publish hai lần và một lần ACK thất lạc. Hãy kiểm tra:

1. Hai/ba deliveries có cùng `eventId` hay không.
2. Dấu inbox và `payment_applications` đã commit ra sao.
3. `paid_transition_count` của order còn bằng 1 không.
4. Publisher có confirm timeout/retry/outbox replay không.
5. Có consumer reconnect/ACK lost/quorum failover không.

**Thành công không phải là chỉ có một lần delivery**. Thành công là **nghiệp vụ không bị lặp và không bị mất**, được chứng minh qua DB invariant, audit và đối soát.

### 14.3. Nếu Ready=0 mà database vẫn sai?

Queue Ready=0 có thể vì:

- Message đang nằm ở `Unacked`.
- Consumer ACK quá sớm, sau đó transaction rollback.
- Message bị reject/dead-letter/TTL expire/overflow/purge.
- Event không route tới queue (publisher không có mandatory return handling).
- Message được consume bởi một worker khác hoặc business transaction đã sai.

Không xóa dữ liệu inbox/DLQ hoặc sửa state production chỉ để thử làm queue trống. Điều tra bằng publisher outbox, broker routing/ACK metrics, transactional logs, DB query và business references.

### 14.4. Ma trận chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Kiểm tra |
|---|---|---|
| Một `eventId` tăng counter hai lần | Inbox thiếu unique constraint, transaction tách rời, code skip duplicate không đúng | DDL, transaction boundaries, ACK timing |
| Inbox có event nhưng order chưa cập nhật | Dấu inbox được commit riêng; hoặc code làm trước rồi rollback UPDATE | SQL transaction logs, Spring `REQUIRES_NEW`, JDBC auto-commit |
| Order đã PAID nhưng inbox không có | DB transaction tách rời, manual SQL sửa state, migrate lỗi | Query payment ledger, audit writes, trigger/job ngoài |
| Event mới cùng op ID làm state lặp | Chỉ dedup theo event ID; producer tạo nhiều event IDs | Unique operation ledger, business op key |
| Same event ID payload khác nhưng bị bỏ qua | Duplicate branch không đối chiếu fingerprint | Hash/canonicalization, producer contract |
| SQL timeout làm message requeue nóng | Listener error handler mặc định hoặc manual nack requeue=true | Container mode, retry/backoff/DLX policy |
| Nhiều transactions deadlock khi scale | Lock order khác nhau, transaction quá dài | PostgreSQL deadlock/lock wait logs, query plans |
| Business commit xong nhưng broker báo redelivery | ACK lost/channel closed trước khi broker xử lý | Inbox, connection logs, delivery timeline |
| Outbox event publish trùng | Confirm lost / dispatcher crash trước mark SENT | Outbox status, publish attempt history, downstream inbox |
| Provider charge hai lần dù DB inbox không lặp | Remote call xảy ra ngoài transaction, thiếu provider idempotency key | Payment operation ID, provider references, reconciliation |

### 14.5. Runbook xử lý nghi ngờ “xử lý trùng”

1. **Xác định phạm vi:** cùng `eventId`, cùng `paymentOperationId`, cùng `orderId` hay hai operations hợp lệ khác nhau?
2. **Đối chiếu publisher:** bao nhiêu publish attempts, confirm/returns, event identity có giữ nguyên qua retry không?
3. **Đối chiếu broker:** deliver/ACK/redelivery, queue type, consumer count, DLQ/replay và connection failures.
4. **Đối chiếu DB:** đếm inbox records, operation ledger, business transition và transaction commit/rollback history.
5. **Kiểm tra payload/tenant:** fingerprint, amount/currency, tenant ownership, schema version.
6. **Tìm failure window:** mất kết nối sau commit, trước ACK, hoặc giữa hai database transactions do cấu hình sai.
7. **Kiểm tra downstream:** payment provider/external service có operation idempotency và kết quả UNKNOWN không?
8. **Khoanh vùng và khắc phục:** chặn producer lỗi, sửa business invariant/migration, replay **có kiểm soát**; không purge dữ liệu hay tăng consumer concurrency mù.

### 14.6. Dữ liệu nhạy cảm và quyền truy cập

Bảng inbox, operation ledger và logs có thể chứa event IDs, order IDs, tenant IDs, timestamps, fingerprint, references thanh toán. Không lưu token/CVV/password trong inbox; dùng quyền DB tối thiểu, mã hóa/TLS, retention và audit đối với manual redrive.

Nếu hai tenants có `evt-501` giống nhau, khóa chỉ trên `eventId` có thể làm tenant B bị coi nhầm duplicate của A. Tenant identity phải được lấy từ **nguồn xác thực đáng tin**; RabbitMQ routing key không thay thế authorization.

## 15. Bài thực hành tái hiện duplicate, rollback và crash windows

### 15.1. Chuẩn bị an toàn

Thí nghiệm chỉ chạy trên **RabbitMQ vhost và PostgreSQL database lab riêng**, không sử dụng dữ liệu thanh toán thật, không kill consumer production và không purge queue dùng chung. RabbitMQ Management UI thường có tại `http://localhost:15672` khi management plugin được bật; cổng AMQP thường `5672`, nhưng môi trường TLS có thể khác.

Chuẩn bị:

1. Java 17+, RabbitMQ Java Client 5.x và PostgreSQL JDBC Driver 42.x.
2. Database lab với DDL `orders`, `processed_events`, `payment_applications` ở phần 5.
3. Seed order `tenant-a / ORD-501`, `UNPAID`, `250000 VND`, counter 0.
4. Biến môi trường `RABBITMQ_URI`, `JDBC_URL`, `DB_USER`, `DB_PASSWORD`. Không in secrets vào logs.
5. RabbitMQ topology được khai báo qua `InboxConsumerLab.declare`, broker/user có quyền exchange/queue/binding tương ứng.
6. Hai terminals: một chạy `InboxConsumerLab`, một chạy `InboxPublisherLab`. Không dùng consumers khác cùng queue nếu muốn đo kết quả đơn giản.

```text
Ví dụ môi trường cục bộ (chỉ placeholders):
RABBITMQ_URI = amqp://<user>:<password>@localhost:5672/%2F
JDBC_URL     = jdbc:postgresql://localhost:5432/inbox_lab
DB_USER      = <lab_database_user>
DB_PASSWORD  = <secret>
```

URI RabbitMQ phải encode đúng vhost, password và dùng TLS/CA/hostname verification phù hợp khi kết nối qua môi trường không đáng tin. Không copy placeholder làm credential production.

**Lưu ý dependencies:** các classes Java ở phần 7–8 cần được đặt trong cùng source set/module có RabbitMQ Client và PostgreSQL JDBC Driver; trong Spring variant cần Spring AMQP, Spring JDBC, Spring Tx và database driver tương ứng. Bài viết không tạo hoặc sửa build files theo quy trình worker.

### 15.2. Phép thử A — Publish ba bản đại diện cho một business operation

1. Chạy `InboxConsumerLab`.
2. Chạy `InboxPublisherLab`, publisher gửi:

```text
evt-pay-501       → payop-501
evt-pay-501       → payop-501  (duplicate publish)
evt-pay-501-copy  → payop-501  (different eventId, same operation)
```

3. Kiểm tra logs consumer: có thể có `APPLIED`, `DUPLICATE_EVENT`, `DUPLICATE_OPERATION` (thứ tự outcome tùy concurrency).
4. Kiểm tra DB:

```sql
SELECT payment_status, paid_transition_count,
       last_payment_operation_id
FROM orders
WHERE tenant_id='tenant-a' AND order_id='ORD-501';

SELECT event_id, payment_operation_id
FROM processed_events
WHERE tenant_id='tenant-a'
  AND consumer_name='order-payment-projector'
ORDER BY event_id;

SELECT payment_operation_id, order_id, amount_minor, currency
FROM payment_applications
WHERE tenant_id='tenant-a';
```

**Kỳ vọng:** `PAID`, `paid_transition_count=1`, hai inbox event IDs và một operation ledger record. Đây là business effect một lần, **không phải RabbitMQ giao đúng một lần**.

### 15.3. Phép thử B — Cùng event ID nhưng payload khác

Chỉ sau khi test A thành công, publisher lab có thể thử gửi thêm:

```java
// CHỈ LAB: eventId cũ nhưng amount thay đổi → conflict.
var conflicting = new TransactionalInboxJdbc.PaymentEvent(
    "tenant-a", "evt-pay-501", "ORD-501",
    "payop-501", 999999L, "VND"
);
```

Gửi qua `send(channel, returned, conflicting)` từ publisher lab có channel đã bật confirm. Consumer thấy unique inbox đã tồn tại nhưng fingerprint khác, ném `BusinessConflict`, **không UPDATE** và NACK không requeue sang terminal DLQ.

**Kỳ vọng:** counter vẫn 1, conflict message nằm trong terminal queue để phân tích; không coi đây là duplicate hợp lệ rồi bỏ qua âm thầm.

### 15.4. Phép thử C — Một operation ID nhưng trỏ sang order khác

Tạo một event ID mới, giữ `paymentOperationId=payop-501` nhưng đổi `orderId=ORD-999`. Nếu operation ledger đã có `payop-501` cho `ORD-501`, service phải phát hiện **operation ID conflict**, rollback inbox mới và đưa message vào workflow điều tra.

**Kỳ vọng:** không có inbox row committed cho event conflict mới, không có UPDATE vào `ORD-999`. Việc cùng operation ID với nội dung khác không được “xác nhận duplicate” bằng một câu SELECT sơ sài.

### 15.5. Phép thử D — Transaction rollback trước khi có ACK

Để không phải xóa dữ liệu, tạo **order test mới**:

```sql
INSERT INTO orders(
    tenant_id, order_id, payment_status,
    expected_amount_minor, currency, paid_transition_count
) VALUES (
    'tenant-a', 'ORD-502', 'UNPAID',
    100000, 'VND', 0
);
```

Gửi event `evt-pay-502` cho `ORD-502` với **amount sai** `200000` và operation ID `payop-502`.

**Kỳ vọng:** `UPDATE orders` tác động 0 hàng; transaction rollback cả inbox/operation, consumer không ACK như success và phân loại conflict. Query `processed_events` và `payment_applications` không có committed records cho `evt-pay-502/payop-502`.

Sau đó gửi **event ID mới hợp lệ** cho cùng order với đúng amount và operation ID do business contract cho phép; kiểm tra trạng thái có thể được apply. Nếu muốn **sửa cùng event ID** sau một payload conflict, phải coi đó là vấn đề producer contract/canonicalization, không âm thầm thay body của event đã phát.

### 15.6. Phép thử E — Crash trước COMMIT

1. Tạo một order lab mới `ORD-503` ở trạng thái UNPAID với đúng amount.
2. Đặt breakpoint ở `TransactionalInboxJdbc.applyOnce` **ngay trước `db.commit()`**.
3. Publish một event mới cho `ORD-503`; khi debugger tạm dừng, transaction đã có INSERT inbox/UPDATE **chưa commit**.
4. Chỉ trên consumer lab, force-stop process trước commit để PostgreSQL đóng session và rollback transaction.
5. Khởi động lại consumer, cho RabbitMQ redeliver delivery chưa ACK.

**Kỳ vọng:** trước redelivery không có inbox/operation row committed và order chưa PAID; sau redelivery **một** lần COMMIT tạo đủ ba thay đổi. Cờ `redelivered` có thể là true, nhưng không dùng cờ đó thay cho DB query.

### 15.7. Phép thử F — Crash sau COMMIT nhưng trước ACK

1. Tạo `ORD-504` mới, gửi `evt-pay-504`.
2. Đặt breakpoint ở `InboxConsumerLab` **sau khi `processor.applyOnce(...)` trả về nhưng ngay trước `channel.basicAck(tag,false)`**.
3. Kiểm tra DB đã có inbox + operation + trạng thái PAID, counter=1.
4. Force-stop **chỉ consumer lab**, trước khi ACK được gọi.
5. Khởi động lại consumer, chờ broker giao lại message chưa ACK.

**Kỳ vọng:** lần mới nhận message sẽ đi vào `DUPLICATE_EVENT`, không tăng `paid_transition_count`. Đây là phép thử quan trọng nhất chứng minh **một delivery có thể lặp nhưng business effect vẫn một lần**.

### 15.8. Phép thử G — Hai consumers cạnh tranh

1. Tạo order `ORD-505` mới và một `paymentOperationId=payop-505`.
2. Chạy **hai instances** `InboxConsumerLab` ở hai processes, cùng RabbitMQ queue và PostgreSQL.
3. Publish hai bản cùng `eventId` thật nhanh, hoặc hai event IDs khác nhau cùng `paymentOperationId`.
4. Đo logs outcomes, database unique conflicts và transaction commit count.

**Kỳ vọng:** chỉ một transaction thực hiện business transition; transaction còn lại nhận diện duplicate theo event/operation. Không yêu cầu một consumer nhất định phải “thắng”; đó là quyết định runtime của DB.

### 15.9. Phép thử H — ACK trước COMMIT (cố ý sai)

Trong một consumer **thử nghiệm riêng**, chỉ dùng event/order có thể xóa:

```java
channel.basicAck(deliveryTag, false); // CỐ Ý SAI
// Crash trước khi gọi database update:
processor.applyOnce(jdbcUrl, dbUser, password, event);
```

Nếu broker đã xử lý ACK nhưng process chết trước DB transaction, queue có thể không giao lại event, trong khi order vẫn UNPAID. **Kết luận:** ACK sớm có thể làm mất công việc, không phải một kỹ thuật giảm duplicate an toàn.

### 15.10. Phép thử I — Hết retention và replay DLQ

Không cần thực sự xóa bảng; hãy **mô phỏng chính sách retention** và xét điều gì xảy ra nếu một `eventId` cũ quay lại sau khi inbox row đã bị xóa:

- Nếu state/operation ledger vẫn còn với cùng `paymentOperationId`, nó có thể ngăn một lần apply trùng.
- Nếu **cả inbox và operation ledger** đã bị xóa, consumer không còn bằng chứng bền vững về business effect, dù broker redeliver hay manual DLQ replay.
- Nếu business state đã thay đổi hợp lệ (refund/chargeback), một predicate `status='UNPAID'` có thể không đủ để tái dựng lịch sử.

**Kết luận:** retention phải gắn với replay horizon và nghĩa vụ kiểm toán; không xóa dedup markers chỉ vì muốn giảm database size mà không có migration/compaction/ledger strategy.

### 15.11. Bảng kết quả nên ghi lại

| Thử nghiệm | Số business transitions hợp lệ | Inbox/operation ledger | Điều được chứng minh |
|---|---:|---|---|
| A: bản publish trùng | **1** | 2 event IDs / 1 operation | Khử trùng theo event + operation |
| B: cùng event ID, payload khác | Không thêm | Conflict rollback, terminal | Không che giấu data tampering |
| C: cùng operation ID, order khác | Không thêm | Conflict rollback | Operation uniqueness có ý nghĩa nghiệp vụ |
| D: UPDATE sai amount → rollback | 0 cho order lỗi | Không có mark đã xử lý | Inbox và business UPDATE cùng transaction |
| E: crash trước COMMIT | 1 sau retry | Chỉ commit ở lần hợp lệ | Rollback không để dấu giả |
| F: crash sau COMMIT trước ACK | 1 | Dấu cũ giúp no-op | Chống duplicate delivery |
| G: hai consumers | 1 | Unique DB phân xử race | Không phụ thuộc cache/process |
| H: ACK trước COMMIT | **Có thể 0** | Có thể không có | Rủi ro mất công việc |
| I: replay sau retention | Phụ thuộc ledger còn lại | Có thể mất chứng cứ | Retention là một phần correctness |

**Giới hạn thí nghiệm:** không chạy trên production, không ép broker/DB dùng dữ liệu thật, không coi một lần chạy thành công là bằng chứng mọi failure mode ngoài DB đã được giải quyết. Bài thực hành tập trung phạm vi transaction của một PostgreSQL database với RabbitMQ manual ACK.

## 16. Tự đánh giá: câu hỏi tình huống và đáp án

### Câu 1 — Tại sao không ghi dấu `processed` ở Redis trước khi UPDATE PostgreSQL?

**Đáp án:** Redis write và PostgreSQL UPDATE là **hai thao tác không nằm trong một transaction nguyên tử**. Nếu Redis ghi thành công rồi app crash trước PostgreSQL commit, event được đánh dấu đã xử lý nhưng business effect chưa xảy ra. Dùng unique inbox và business UPDATE trên **cùng DB transaction**; Redis có thể là optimization cache, không phải nguồn sự thật duy nhất.

### Câu 2 — Nếu SQL INSERT inbox thành công nhưng UPDATE orders thất bại thì dấu inbox phải thế nào?

**Đáp án:** Phải **ROLLBACK** cùng transaction để dấu inbox không xuất hiện dưới dạng committed record. Khi xử lý lại, consumer có thể thử đúng business operation nếu trạng thái sau đó hợp lệ.

### Câu 3 — Database đã commit `PAID`, nhưng consumer chết trước `basicAck`. Message có thể trở lại không?

**Đáp án:** Có. Broker chưa nhận ACK nên có thể redeliver. Consumer mới thấy inbox đã commit, kiểm tra identity rồi ACK delivery mới **không tăng counter lần hai**.

### Câu 4 — Vì sao `redelivered=false` không thể thay thế tra cứu inbox?

**Đáp án:** Publisher có thể gửi **bản publish mới** của cùng `eventId` khi mất publisher confirm; bản publish đó có thể có `redelivered=false`. Chỉ business identity/inbox/operation ledger mới cho biết side effect đã áp dụng chưa.

### Câu 5 — Hai consumers đồng thời `SELECT COUNT(*)` thấy event chưa có. Điều gì xảy ra nếu không có unique constraint?

**Đáp án:** Cả hai có thể chạy UPDATE và ghi dấu riêng. `SELECT` trước `INSERT` không atomic với transactions khác. Đặt unique key ở DB và dùng `INSERT ... ON CONFLICT` cùng business transaction.

### Câu 6 — Hai bản có `eventId` khác nhau nhưng `paymentOperationId` giống nhau. Inbox theo event ID có đủ không?

**Đáp án:** Không. Cần unique **business operation ID** hoặc domain invariant đủ mạnh. Ví dụ `payment_applications(tenant_id,payment_operation_id)` ngăn cùng payment operation được apply hai lần; đối chiếu amount/order/currency trước khi coi duplicate hợp lệ.

### Câu 7 — Cùng `eventId`, lần sau payload đổi amount nhưng consumer đã có inbox. Có được ACK luôn không?

**Đáp án:** Không nên ACK như duplicate hợp lệ. Đây là event identity conflict; so sánh fingerprint và fields có thẩm quyền, rollback/terminal/audit để điều tra, không âm thầm bỏ qua data corruption.

### Câu 8 — Ghi inbox rồi UPDATE trong cùng Java method nhưng `autoCommit=true`. Có an toàn không?

**Đáp án:** Không. JDBC có thể COMMIT từng statement độc lập. Phải `setAutoCommit(false)` và commit/rollback toàn bộ; với Spring phải có `@Transactional` thực sự dùng cùng transaction manager/connection.

### Câu 9 — `@Transactional` ở method `private` được gọi bởi `this.method()` có chắc áp dụng transaction không?

**Đáp án:** Không trong mô hình Spring proxy thông thường. Self-invocation có thể bỏ qua proxy. Hãy đặt business transaction ở **public method của một injected service bean** và xác minh transaction manager/rollback behavior.

### Câu 10 — Dùng `AcknowledgeMode.AUTO` của Spring có đồng nghĩa AMQP `autoAck=true` không?

**Đáp án:** Không. Spring AUTO container thường ACK **sau khi listener trả về thành công**. AMQP autoAck true coi delivery được xác nhận khi broker giao, không chờ business commit. Hai chế độ có semantics khác.

### Câu 11 — Sau `COMMIT`, consumer gửi `basicAck` nhưng mất TCP. Có được ACK lại tag cũ trên channel mới không?

**Đáp án:** Không. RabbitMQ delivery tag có phạm vi **channel**. ACK sai channel có thể dẫn tới `unknown delivery tag`. Hãy để broker redeliver khi cần, dùng inbox để không áp dụng business effect trùng.

### Câu 12 — Quorum queue có majority replication, vậy PostgreSQL transaction và broker ACK đã atomic chưa?

**Đáp án:** Chưa. Quorum bảo vệ trạng thái queue khi replica đủ majority; DB commit vẫn là một resource khác. Consumer có thể commit DB rồi mất ACK, vì vậy transactional inbox vẫn cần.

### Câu 13 — Consumer dùng cùng PostgreSQL transaction để INSERT inbox và gọi HTTP payment gateway. Có exactly-once charge chưa?

**Đáp án:** Chưa. HTTP side effect không rollback cùng PostgreSQL. Provider có thể xử lý request nhưng response timeout. Phải dùng **provider idempotency key, lookup/reconciliation và state machine**; không retry với operation ID mới mù quáng.

### Câu 14 — Consumer vừa update order vừa muốn publish `OrderReadyForShipment`. Nếu publish sau DB commit nhưng trước ACK có nguy cơ gì?

**Đáp án:** Nếu crash trước publish, downstream mất event dù order đã PAID. Dùng **transactional outbox** ghi cùng inbox + UPDATE; dispatcher publish sau, có confirms/returns và retries an toàn.

### Câu 15 — Vì sao không nên xóa dấu inbox sau một ngày khi DLQ giữ message ba mươi ngày?

**Đáp án:** Message replay sau một tuần có thể không còn dấu dedup, được coi là mới. Dedupe retention phải bao phủ **retry/replay horizon**, hoặc tồn tại business operation ledger bền vững và invariants khác bảo vệ.

### Câu 16 — Nếu nghiệp vụ đã UPDATE order đúng một lần nhưng publisher bị mất confirm và gửi lại message ba lần, có nên coi hệ thống thất bại?

**Đáp án:** Không nếu hợp đồng **at-least-once delivery + idempotent business effect** cho phép duplicate deliveries. Đo business outcome, counter/inbox và không yêu cầu số lần delivery luôn bằng một.

### Câu 17 — Khi consumer nhận `PaymentRecorded(v3)` trước `OrderCreated(v1)`, inbox có tự sửa đúng thứ tự không?

**Đáp án:** Không. Inbox chỉ chống xử lý trùng; yêu cầu ordering cần aggregate version/conditional state machine hoặc per-key processing/reconciliation. Một transaction atomic vẫn có thể reject event chưa đủ tiền điều kiện.

### Câu 18 — Vì sao `ON CONFLICT DO NOTHING` một mình chưa phải transactional inbox đầy đủ?

**Đáp án:** Còn phải đảm bảo **business UPDATE trong cùng transaction**, đúng unique scope, đối chiếu payload khi trùng ID, rollback nếu invariant fail, và ACK **sau commit**. Nếu chỉ INSERT/DO NOTHING rồi ACK, vẫn có thể bỏ sót nghiệp vụ hoặc che giấu conflict.

### Bài tập thiết kế

Thiết kế consumer `InventoryReservationApplied` cho nhiều tenants và nhiều SKUs. Một sự kiện gồm:

```json
{
  "eventId": "evt-stock-1001",
  "tenantId": "tenant-a",
  "warehouseId": "WH-01",
  "sku": "SKU-ABC",
  "reservationOperationId": "reserve-551",
  "quantity": 2,
  "aggregateVersion": 17
}
```

Yêu cầu:

1. Một `reservationOperationId` không được trừ tồn kho hai lần dù có hai event IDs khác nhau.
2. Nếu còn một sản phẩm mà cần giữ hai, phải rollback **cả inbox và inventory operation ledger**.
3. Nếu version 17 đến trước 16, không được áp dụng sai state.
4. Nếu DB commit nhưng ACK thất lạc, lần redelivery phải no-op an toàn.
5. Nếu cần thông báo `InventoryReserved` ra exchange khác, không được mất event sau DB commit.

**Gợi ý lời giải:** một database transaction gồm `INSERT inbox`, `INSERT reservation_operations` với unique `(tenant,operationId)`, conditional `UPDATE inventory SET available=available-quantity WHERE available>=quantity AND last_version=version-1`, và `INSERT outbox` nếu cần publish. Nếu affected rows không đúng, rollback toàn bộ; trường hợp gap cần park/reconcile có giới hạn. ACK consumer sau commit; provider/warehouse APIs ngoài vẫn cần idempotency và đối soát riêng.

## 17. Những lỗi thiết kế cần loại khỏi production

| Anti-pattern | Hậu quả | Thay bằng |
|---|---|---|
| `ack` trước SQL commit | Có thể mất business effect khi process crash | ACK sau commit/no-op duplicate an toàn |
| Ghi inbox `REQUIRES_NEW` trước business UPDATE | Ghi dấu đã xử lý nhưng business rollback | Một transaction duy nhất |
| Business UPDATE commit rồi mới INSERT inbox commit khác | Crash giữa hai commits gây duplicate side effect | Một transaction duy nhất |
| `SELECT NOT EXISTS` + UPDATE không unique constraint | Race concurrent consumers | Unique DB constraint + atomic INSERT |
| Dedup theo `deliveryTag` hoặc `redelivered` | Giao lại/publisher retry vẫn trùng | Stable event/business operation IDs |
| Dedupe cùng `eventId` nhưng không so fingerprint | Che giấu payload corruption hoặc sai tenant | Identity/payload conflict detection |
| Chỉ dedup eventId mà không xét operation ID | Hai event IDs cùng payment operation có thể lặp | Business operation ledger/conditional invariant |
| Ghi inbox và UPDATE ở hai databases khác | Không có atomic transaction đơn giản | Co-locate atomic state hoặc saga/outbox |
| Listener catch exception rồi return như success | Spring AUTO ACK bản chưa commit | Propagate error, dùng retry taxonomy |
| Dùng AMQP autoAck cho business quan trọng | Crash sau delivery gây mất việc | Manual ACK hoặc Spring AUTO sau listener |
| Gọi external payment API trong DB transaction | HTTP side effect không rollback cùng DB; giữ locks lâu | Operation idempotency + state machine/reconciliation |
| Publish event tiếp rồi kỳ vọng DB rollback sẽ thu hồi | Downstream nhận event cho state chưa commit | Transactional outbox |
| Bật Spring Retry và DLX retries không tính budget | Có thể nhân số lần gọi handler | One global retry budget và backoff hữu hạn |
| NACK requeue=true liên tục khi DB outage | Hot loop, gây quá tải | Delayed retry/circuit breaker, có terminal |
| Quorum queue = exactly-once DB update | Bỏ qua consumer redeliveries | Inbox/idempotency song song với quorum replication |
| Xóa inbox markers trước DLQ replay horizon | Replay làm side effect lặp | Retention gắn business ledger/audit |
| Log payload thanh toán nguyên bản | Lộ PII/secrets và vi phạm quyền tenant | Masking, least privilege, audit |

**Một nguyên tắc vận hành:** đừng dùng queue purge, TTL quá ngắn hoặc “ACK cho hết Unacked” để giải quyết một incident nhất quán nghiệp vụ. Queue trống không chứng minh những business operations đã được áp dụng đúng.

## 18. Checklist triển khai, tài liệu tham khảo và kết luận

### 18.1. Checklist atomic business transaction

- [ ] Xác định rõ **business effect** cần áp dụng một lần, không chỉ “một lần message delivery”.
- [ ] Có `eventId` ổn định và đúng scope, có `paymentOperationId`/business operation ID khi phù hợp.
- [ ] Inbox unique key có `consumer_name` và `tenant_id` nếu ứng dụng cần phân tách consumer/tenant.
- [ ] Duplicate branch **so payload identity/fingerprint** và fields nghiệp vụ, không chấp nhận ID trùng dữ liệu khác.
- [ ] Business operation ledger/conditional UPDATE bảo vệ hai event IDs khác nhau đại diện cùng operation.
- [ ] **Inbox INSERT + business UPDATE (+ operation ledger/outbox khi cần) nằm trong một database transaction**.
- [ ] Transaction manager/connection thực sự chung; không dùng auto-commit hoặc `REQUIRES_NEW` sai.
- [ ] SQL dùng unique constraints, `ON CONFLICT`, conditional UPDATE và kiểm tra `affectedRows`.
- [ ] Lỗi business invariant khiến rollback cả dấu inbox, không để row `processed` giả.
- [ ] ACK RabbitMQ **sau** DB commit, không ACK trước và không ACK sai channel/tag.
- [ ] Có idempotency cho commit-ACK failure window và `COMMIT UNKNOWN`, không mặc định “không nhận response = rollback”.

### 18.2. Checklist tích hợp RabbitMQ và Spring

- [ ] Publisher dùng confirms và mandatory returns, route đúng exchange/queue/binding/vhost.
- [ ] Consumer dùng manual ACK hoặc Spring `AcknowledgeMode.AUTO` đúng semantics; không lẫn với AMQP autoAck.
- [ ] Với Spring, `@Transactional` hoạt động qua proxy; exception cần làm rollback thật.
- [ ] Listener không return trước khi async business task hoàn tất hoặc có durable handoff.
- [ ] Retry tạm thời có backoff/giới hạn, không requeue nóng; conflict vĩnh viễn có terminal quarantine.
- [ ] Quorum/DLX policies được chọn theo độ bền cần thiết, nhưng **không coi broker replication là DB transaction**.
- [ ] Nếu consumer phát event tiếp, transactional outbox được ghi **cùng transaction**; dispatcher publish có confirms, idempotency ở downstream.
- [ ] Có giới hạn prefetch, connection pool, thread concurrency và publish in-flight để giảm overload.
- [ ] Với event cần ordering, có version guard/per-key scheduler/reconciliation.

### 18.3. Checklist vận hành và bảo mật

- [ ] Đã thử duplicate publish, concurrent consumers, rollback, crash trước/sau commit, ACK loss và conflicting payload trong lab riêng.
- [ ] Có metrics riêng cho inbox insert, duplicate event, duplicate operation, conflict, business transition commit, rollback và `COMMIT UNKNOWN`.
- [ ] Có dashboard RabbitMQ `Ready`/`Unacked`/redelivery/DLQ và PostgreSQL lock/transaction latency.
- [ ] Dedupe retention bao phủ retry, DLQ/manual replay hoặc có business operation ledger bền vững lâu hơn.
- [ ] Tenant identity và authorization được xác thực ở nguồn tin cậy; không tin một JSON field hoặc routing key bất kỳ.
- [ ] Sử dụng secret manager, TLS, least-privilege DB/RabbitMQ accounts; không log payment credentials hoặc full sensitive payload.
- [ ] Có runbook terminal redrive/reconciliation, audit ai replay sự kiện và business outcome sau replay.
- [ ] Không kết luận exactly-once cho external API/payment/email nếu provider không có idempotency/status reconciliation.

### 18.4. Nguồn tham khảo chính thức

Các nguồn sau cần được đối chiếu với **version RabbitMQ, Spring AMQP, PostgreSQL và driver thực tế**:

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): manual ACK, delivery tags, redelivery khi connection/channel đóng, quan hệ độc lập với publisher confirms.
- [RabbitMQ — Reliability](https://www.rabbitmq.com/docs/reliability): mạng lỗi, publisher confirm không rõ kết quả, consumer recovery, data safety.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): consumer lifecycle, callback/concurrency, acknowledgement timeout.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): giới hạn delivery chưa ACK và throughput.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): NACK/reject, DLX routing, at-most-once/at-least-once dead-lettering.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): replication, delivery limits, leader transition và dead-letter strategies.
- [Spring AMQP — Transactions](https://docs.spring.io/spring-amqp/reference/amqp/transactions.html): channel transactions, external transaction manager, best-efforts one-phase commit và rollback behavior.
- [Spring AMQP — Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): listener container acknowledgement, concurrency, error handling.
- [Spring Framework — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html): `@Transactional`, transaction manager, propagation, proxy và rollback rules.
- [PostgreSQL — INSERT / ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html): unique constraint conflict handling và atomic insert behavior.
- [PostgreSQL — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html): READ COMMITTED, concurrent transactions và các anomalous cases.

### 18.5. Một hình tóm tắt toàn bộ phương pháp

```mermaid
flowchart TD
    P["Publisher có confirms / outbox"] --> X{"RabbitMQ exchange"}
    X --> Q[("Queue có manual acknowledgements")]
    Q --> C["Consumer nhận eventId, operationId, tenant"]
    C --> V{"Schema / identity / ownership hợp lệ?"}
    V -->|Không| PARK[("Terminal quarantine / audit")]
    V -->|Có| TX["BEGIN PostgreSQL transaction"]
    TX --> I{"INSERT inbox theo unique eventId"}
    I -->|"Đã có, fingerprint khớp"| DUP["COMMIT no-op duplicate"]
    I -->|"Đã có, fingerprint khác"| ROLLBACK["ROLLBACK, conflict"]
    I -->|"Event mới"| OP{"INSERT unique business operation"}
    OP -->|"Operation đã có và khớp"| DUP2["COMMIT inbox mới, no-op effect"]
    OP -->|"Operation trùng nhưng khác"| ROLLBACK
    OP -->|"Operation mới"| UP["Conditional business UPDATE"]
    UP -->|"affected rows = 1"| CM["COMMIT inbox + operation + business"]
    UP -->|"không hợp lệ"| ROLLBACK
    CM --> ACK["ACK RabbitMQ sau commit"]
    DUP --> ACK
    DUP2 --> ACK
    ROLLBACK --> ERR["Retry giới hạn / DLQ / reconcile"]
```

**Lưu ý:** sơ đồ là workflow logic. Đường terminal quarantine cần cơ chế handoff an toàn (đặc biệt khi publish lại rồi ACK nguồn) và không nên ACK input invalid như business success trước khi việc lưu lỗi/điều tra được đảm bảo theo SLA.

### 18.6. Kết luận

Để xử lý message RabbitMQ an toàn khi có retry, redelivery, nhiều consumers và lỗi mạng, **không thể chỉ ghi dấu đã xử lý rồi hy vọng business UPDATE cũng thành công**. Dấu inbox và effect phải được **COMMIT hoặc ROLLBACK cùng nhau trong một database transaction**. Unique constraint xử lý race đồng thời, conditional business UPDATE giữ invariant, còn ACK được gửi **sau commit** để tránh mất công việc.

Mô hình đạt được là **at-least-once message delivery với business effect idempotent trong phạm vi đã định nghĩa**, không phải cam kết RabbitMQ chỉ giao một lần hoặc toàn bộ hệ thống distributed exactly-once. Nếu DB đã commit nhưng ACK mất, lần giao lại được xử lý như duplicate no-op; nếu transaction rollback, dấu xử lý cũng rollback để lần sau còn cơ hội thực hiện.

Khi workflow vượt ra ngoài một database — publish event tiếp, thanh toán, email hoặc gọi API — hãy dùng **transactional outbox, business operation identity, provider idempotency và reconciliation**. Cùng với retry có giới hạn, DLQ, bảo mật tenant và giám sát business outcome, cách thiết kế này giúp hệ thống RabbitMQ/Java/Spring AMQP vừa có throughput thực tế vừa giữ được **nhất quán nghiệp vụ khi lỗi xảy ra**.
