# Quản lý thời gian lưu khóa chống trùng và dữ liệu outbox trong RabbitMQ

## 1. Vì sao retention là một phần của tính đúng đắn nghiệp vụ?

Giả sử dịch vụ thanh toán phát sự kiện `PaymentCaptured` với `eventId=evt-pay-501` và `paymentOperationId=payop-501` qua RabbitMQ. Consumer nhận event, cập nhật trạng thái đơn hàng và ghi dấu `evt-pay-501` vào **transactional inbox** trong cùng PostgreSQL transaction. Nếu RabbitMQ giao lại message sau khi consumer đã commit nhưng ACK thất lạc, dấu inbox giúp bỏ qua side effect trùng.

Tuy nhiên, sáu tuần sau một nhân viên vận hành replay message từ dead-letter queue (DLQ) để khôi phục dữ liệu. Nếu ứng dụng đã xóa dấu inbox ở ngày thứ 30 trong khi vẫn cho phép replay đến ngày thứ 60, một bản cũ có thể bị xem là **event mới**.

```mermaid
sequenceDiagram
    autonumber
    participant P as Publisher/Outbox
    participant R as RabbitMQ
    participant C as Consumer
    participant DB as PostgreSQL Inbox + Business
    participant O as Operator/DLQ
    P->>R: Publish evt-pay-501
    R->>C: Deliver event
    C->>DB: BEGIN; INSERT inbox + UPDATE order; COMMIT
    C-->>R: ACK
    Note over DB: Sau 30 ngày: cleanup xóa inbox
    O->>R: Ngày 42: replay cùng eventId
    R->>C: Deliver lại evt-pay-501
    C->>DB: Không thấy dấu inbox
    Note over DB: Có nguy cơ lặp business effect nếu không có invariant khác
```

**Bài toán retention không chỉ là tiết kiệm dung lượng database.** Nó quyết định hệ thống còn đủ bằng chứng để xử lý một bản message cũ hay không.

Ở phía producer cũng có nguy cơ đối xứng. Transactional outbox lưu event chưa publish hoặc chưa nhận publisher confirm. Nếu job cleanup xóa một outbox row chỉ vì nó đã tồn tại hơn 7 ngày trong khi broker đang lỗi, event có thể **mất vĩnh viễn dù transaction nghiệp vụ đã commit**. Nếu xóa row ngay sau gọi `basicPublish` nhưng trước khi biết confirm, kết quả cũng không chắc chắn.

### Mục tiêu học tập

Sau bài này bạn có thể:

1. Phân biệt **inbox dedup key**, business operation key, mutex/lock ngắn hạn, outbox event, DLQ và audit retention.
2. Tính **replay horizon** và một thời điểm `safe_delete_after` hợp lý thay vì chọn TTL tùy tiện.
3. Giữ một khóa chống trùng ít nhất bằng khoảng thời gian hệ thống **còn chấp nhận cùng operation/event quay lại**.
4. Quản lý outbox từ `PENDING` qua `IN_FLIGHT` và `CONFIRMED`, bao gồm publisher confirm thất lạc.
5. Viết PostgreSQL schema, SQL claim/confirm/cleanup theo lô và tích hợp Java/Spring AMQP.
6. Thiết kế retention hold, archival, partition, audit, bảo vệ dữ liệu nhạy cảm và quan sát backlog.
7. Thử nghiệm crash, replay sau khi xóa dấu, cleanup đồng thời với dispatcher và điều kiện dừng an toàn.

Đây là bài học trong chương **Nhất quán nghiệp vụ** thuộc mô-đun RabbitMQ, gắn với exchange/queue/binding/routing, publisher confirms, manual consumer acknowledgement, retry/DLX, quorum queues, kiểm soát tải và vận hành cụm bằng Java hoặc Spring AMQP.

## 2. Sáu loại dữ liệu có vòng đời khác nhau

| Loại dữ liệu | Ví dụ | Mục đích | Khi nào được cân nhắc dọn? |
|---|---|---|---|
| **Inbox dedup marker** | `(tenant, consumer, eventId)` | Biết event đã được áp dụng cho consumer nào | Khi **mọi đường replay còn được chấp nhận** đã kết thúc hoặc có guard khác tương đương |
| **Business operation ledger** | `(tenant, paymentOperationId)` | Không thực hiện cùng ý định thu tiền/giữ hàng hai lần | Theo lifetime của business operation, kiểm toán và chính sách pháp lý; thường **dài hơn inbox** |
| **Lock/lease ngắn hạn** | `lease_owner`, `lease_expires_at` | Một worker được quyền xử lý một lượt | Khi lease hết hiệu lực/worker nhường quyền; **không phải dấu dedup thành công** |
| **Transactional outbox row** | `eventId`, payload, `status=PENDING` | Bảo đảm event đã commit cùng business state sẽ được publish | Chỉ sau publisher confirm hợp lệ và hết yêu cầu audit/replay; **không xóa PENDING/UNKNOWN vì quá tuổi** |
| **Broker message / DLQ copy** | Một bản `basic.deliver` hoặc message dead-lettered | Chuyển giao, retry, điều tra | Theo queue TTL, queue limits, DLQ retention và chính sách redrive riêng |
| **Audit/archive/backup** | Immutable event reference, tombstone, backups | Điều tra/tuân thủ/khôi phục | Theo retention, legal hold, quyền riêng tư và quy trình xóa ở từng storage |

Đây là **những nghĩa khác nhau của “thời gian lưu”**. Không được lấy `x-message-ttl=7d` của RabbitMQ queue rồi kết luận dedup key trong PostgreSQL cũng chỉ cần 7 ngày; message có thể bị outbox giữ trước publish, bị DLQ giữ lâu hơn, được replay thủ công hoặc được gửi lại do publisher confirm không rõ kết quả.

### 2.1. Inbox marker khác một distributed lock

Một lệnh Redis kiểu:

```text
SET lock:evt-pay-501 worker-A NX PX 30000
```

có thể tránh hai workers cùng chạy **trong 30 giây**, nhưng khi TTL hết, lock biến mất. Nó không chứng minh business operation đã commit. Với consumer chạy 45 giây, lock còn có thể hết hạn **trước khi công việc hoàn thành**, cho worker thứ hai vào cùng lúc.

Ngược lại, một inbox row có unique constraint và được commit **cùng business update** là dấu kết quả bền vững; nó phải sống qua retry/redelivery horizon. Không xóa nó chỉ vì đã hết thời hạn của lock.

### 2.2. Inbox marker khác transaction processing state

Một số hệ thống dùng các trạng thái `RECEIVED`, `PROCESSING`, `PROCESSED`, `FAILED`. Nếu `PROCESSING` được commit **trước khi business effect**, worker crash có thể để lại một khóa “đang chạy” vĩnh viễn, còn worker khác không biết nên tiếp tục hay bỏ qua.

Hai hướng phổ biến:

- **Transactional inbox đơn giản:** chỉ ghi dấu đã xử lý trong cùng transaction với business effect. Nếu rollback, không có dấu `PROCESSED` committed.
- **Durable workflow/claim state:** dùng lease, fencing token, heartbeat và recovery riêng cho bước chạy dài. `PROCESSING` không được hiểu là `SUCCESS`, và không thay thế operation ledger.

Đừng dùng một cột `expires_at` duy nhất cho cả “quyền claim worker” và “đủ an toàn để quên dedup ID”; hai khái niệm có thời hạn và failure mode khác hẳn nhau.

### 2.3. Outbox confirmed khác consumer processed

```text
Producer DB COMMIT + outbox row
  → dispatcher basicPublish
  → RabbitMQ publisher confirm ACK
  → outbox status=CONFIRMED
  → RabbitMQ có thể vẫn giữ message trong Ready/Unacked
  → downstream consumer COMMIT + consumer ACK
```

`CONFIRMED` trong outbox **chỉ chứng minh broker đã nhận trách nhiệm về publish theo semantics tương ứng**, không chứng minh downstream consumer đã commit. Nếu yêu cầu đầu-cuối phải biết dịch vụ B đã hoàn tất, cần **completion event, business workflow state hoặc reconciliation** độc lập, không suy từ publisher confirm.

## 3. Cách tính thời gian lưu dedup key từ các đường phát lại

### 3.1. Lập timeline trước khi đặt số ngày

```text
T0: nghiệp vụ nguồn COMMIT và INSERT outbox
T1: outbox dispatcher publish thành công
T2: RabbitMQ đưa event tới queue đích
T3: consumer COMMIT và INSERT inbox
T4: consumer ACK; broker có thể còn bản khác/DLQ
T5: operator có thể replay bản cũ được lưu ở DLQ
T6: nguồn dữ liệu bên ngoài có thể chạy reconciliation/backfill
```

Thời gian từ T0 đến T3 **không cố định**. Publisher có thể chờ DB/cluster hồi phục; message có thể chờ Ready nhiều ngày; consumer có thể retry qua TTL/DLX; một DLQ được giữ lâu dài. Thời điểm T5/T6 là nơi xuất hiện những duplicates rất muộn.

**Replay horizon** của một event là mốc muộn nhất mà hệ thống **vẫn cho phép** cùng event/operation quay lại một consumer và đòi bảo toàn idempotency. Không có horizon được định nghĩa thì không thể chứng minh một TTL dedup hữu hạn là an toàn.

### 3.2. Công thức thiết kế hữu ích

Với các chặng có thể xảy ra **nối tiếp** trên một đường đi, xây dựng upper bound:

\[
H_{path}=H_{outbox\_delay}+H_{broker\_wait}
 +H_{consumer\_retry}+H_{DLQ\_redrive}+H_{external\_replay}.
\]

Nếu các con đường là **thay thế hoặc chồng lấn**, lấy `max(H_path)` giữa những đường có thể xảy ra, không cộng máy móc các khoảng diễn ra song song. Sau đó thêm một biên an toàn `S` cho clock skew, delayed jobs và vận hành:

\[
R_{dedup}\ge \max(H_{path,1},H_{path,2},\ldots)+S.
\]

Đây là **mô hình thiết kế**, không phải một công thức do RabbitMQ tự cưỡng chế. Phải định nghĩa rõ các khoảng đo **từ mốc nào**, ai có quyền redrive, nguồn nào còn có thể tái phát cùng event ID và các giới hạn có được giám sát/enforce thực sự không.

### 3.3. Ví dụ số liệu minh họa

Giả định một sự kiện thông báo:

| Giai đoạn tuần tự | Giới hạn được nghiệp vụ cam kết |
|---|---:|
| Outbox có thể chờ dispatch | 7 ngày |
| RabbitMQ queue/backlog | 2 ngày |
| Consumer retry và delayed attempts | 3 ngày |
| DLQ cho phép redrive sau lần thất bại cuối | 30 ngày |
| Biên an toàn vận hành | 7 ngày |

Một upper bound bảo thủ là **49 ngày kể từ T0**: `7+2+3+30+7`. Nếu inbox được tạo tại T3, một cách đơn giản là giữ ít nhất **49 ngày tính từ `processed_at`**; cách này thường dư thời gian nhưng tránh quên những khoảng trước/sau process.

Trong một thiết kế tinh hơn, tính `safe_delete_after` theo **mốc replay tuyệt đối** và `processed_at + minimumRetention`, rồi lấy mốc muộn hơn. Nếu DLQ redrive được mở rộng từ 30 lên 90 ngày, phải **gia hạn dấu dedup hoặc giữ một business tombstone** trước khi operator cho phép replay rộng hơn.

Những con số trên **chỉ là bài toán minh họa**, không phải SLA phù hợp mặc định với mọi sản phẩm.

### 3.4. Replay không giới hạn có nghĩa gì?

Nếu chính sách viết “operator có thể replay sự kiện bất cứ lúc nào, dù 5 năm sau”, không thể đặt dedup TTL **30 ngày** rồi hứa side effect không bao giờ lặp. Có ba lựa chọn có tính nhất quán:

1. Giữ **business operation ledger/tombstone lâu dài** ở mức cần thiết để ngăn operation trùng.
2. Giới hạn/quy định **replay cutoff**: không chấp nhận event cũ ngoài horizon, trừ khi đi qua workflow backfill/reconciliation đặc biệt.
3. Thiết kế side effect vốn **idempotent theo current state/invariant** và có audit đủ để chống lặp ngay cả khi inbox row cũ đã bị compact.

Với financial ledger hoặc payment capture, business operation ID thường phải bền vững lâu hơn raw inbox payload. Các yêu cầu pháp lý/bảo mật có thể mâu thuẫn với lưu lâu mọi dữ liệu; hãy giữ **tối thiểu metadata bảo vệ correctness**, mã hóa/pseudonymize phù hợp và tuân theo retention policy.

### 3.5. “Sliding TTL” có thể làm retention tăng vô hạn

Nếu mỗi duplicate delivery đều cập nhật `last_seen_at` và `expires_at=now()+30d`, một nguồn phát lỗi có thể giữ dấu dedup tồn tại mãi bằng cách gửi lại liên tục. Điều đó có thể chủ ý nếu chính sách cần giữ trong `30 ngày kể từ duplicate cuối`; nhưng đây là **retention không có upper bound** khi có retry storm.

Hãy định nghĩa rõ chính sách:

- **Fixed horizon** tính từ event creation hoặc successful processing, không tự gia hạn mỗi lần nhận lại.
- **Sliding horizon** chỉ khi nghiệp vụ yêu cầu và có giới hạn/max retention, metrics, quota.
- **Business ledger lâu dài** tách khỏi raw event/inbox để không phải giữ PII/payload đầy đủ chỉ vì duplicates muộn.

## 4. Nguyên tắc lựa chọn retention cho từng lớp

### 4.1. Phân loại theo mức rủi ro nghiệp vụ

| Use case | Dedupe marker | Business operation ID | Outbox confirmed row | Vì sao |
|---|---|---|---|---|
| Notification có giá trị ngắn | Qua retry/replay window, có cutoff rõ | Có thể không cần ledger dài | Dọn sau confirm + audit ngắn | Gửi muộn có thể không còn giá trị; vẫn tránh spam duplicate trong horizon |
| Cache invalidation | Thời gian ngắn hơn nếu thao tác idempotent | Thường current version/snapshot đủ | Sau confirm và policy vận hành | Invalidate lặp thường an toàn nhưng stale event vẫn cần version |
| Order status projection | Qua replay horizon; version guard bổ sung | Aggregate/version record bền vững | Sau confirm + khả năng reconstruct event | Event cũ không được ghi đè state mới |
| Inventory reservation | Dedupe theo event và reservation ID | Reservation operation ledger lâu dài | Giữ đến khi chắc publish và audit đáp ứng | Không trừ hàng hai lần |
| Payment/financial posting | Phục vụ replay và điều tra dài hạn | **Bền vững theo nghĩa vụ tài chính** | Payload raw có thể archive/compact nhưng giữ reference | Không thu tiền/ghi sổ hai lần |
| Data pipeline batch có backfill | Phụ thuộc chính sách backfill | Batch/version checkpoint | Tùy source-of-truth/reprocess policy | Backfill sau nhiều tháng có thể đưa event cũ trở lại |

**Không đưa một TTL “7 ngày” vào tất cả consumers** chỉ để thống nhất dashboard. Cần xét business consequence nếu dấu mất. Một exception hiếm gặp sau 60 ngày vẫn có thể là lỗi nghiêm trọng với payment.

### 4.2. Retention có ba đầu ra khác nhau

- **Không còn ở hot table**: chuyển dữ liệu sang archive/tombstone để giảm latency/space nhưng vẫn có thể kiểm tra duplicate.
- **Không còn cần cho idempotency**: một policy và các invariants khác chứng minh event cũ không thể tạo effect trùng nữa.
- **Đã xóa thật khỏi mọi storage**: hot DB, archive, backups, logs, DLQ và external services phải xét riêng; hard delete trong một bảng không bảo đảm xóa khỏi backups.

Một row không còn trong `processed_inbox` **không nhất thiết có nghĩa đã quên ID** nếu một operation ledger/tombstone độc lập còn giữ đủ thông tin kiểm tra. Nhưng nếu mọi lớp bằng chứng đều xóa, phải chấp nhận rủi ro replay hoặc từ chối bản cũ theo cutoff.

## 5. PostgreSQL schema: lưu thời điểm được phép dọn, không chỉ thời điểm tạo

### 5.1. Transactional inbox và nghiệp vụ

```sql
CREATE TABLE IF NOT EXISTS orders (
    tenant_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    status TEXT NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    last_payment_operation_id TEXT,
    PRIMARY KEY (tenant_id, order_id)
);

CREATE TABLE IF NOT EXISTS processed_inbox (
    tenant_id TEXT NOT NULL,
    consumer_name TEXT NOT NULL,
    event_id TEXT NOT NULL,
    business_operation_id TEXT NOT NULL,
    payload_hash CHAR(64) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    safe_delete_after TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (tenant_id, consumer_name, event_id),
    CHECK (safe_delete_after >= processed_at)
);

CREATE INDEX IF NOT EXISTS processed_inbox_cleanup_idx
ON processed_inbox (safe_delete_after);
```

`safe_delete_after` là **quyết định retention do chính sách nghiệp vụ cấp** tại thời điểm xử lý thành công hoặc sau khi mở rộng replay horizon. Không cho user chưa xác thực tự đặt một thời điểm trong quá khứ để ép xóa dấu.

### 5.2. Business operation ledger độc lập

```sql
CREATE TABLE IF NOT EXISTS business_operation_ledger (
    tenant_id TEXT NOT NULL,
    operation_id TEXT NOT NULL,
    operation_type TEXT NOT NULL,
    aggregate_id TEXT NOT NULL,
    result_status TEXT NOT NULL,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    retention_class TEXT NOT NULL DEFAULT 'BUSINESS',
    PRIMARY KEY (tenant_id, operation_id)
);
```

Nếu một event đã bị xóa khỏi inbox nhưng `operation_id` vẫn nằm trong ledger, consumer có thể bảo vệ cùng **ý định nghiệp vụ** không áp dụng lần thứ hai. Tuy nhiên ledger phải lưu **đủ dữ liệu so sánh** (tenant, aggregate, operation type và fingerprint/result reference khi cần); một ID trơ không đủ để phát hiện ID bị tái sử dụng với nội dung khác.

**Không tạo TTL ngắn cho ledger thanh toán chỉ vì inbox đã có một index riêng.** Lifetime của ledger được quyết định bởi khả năng operation quay lại và nghĩa vụ kế toán.

### 5.3. DDL cho outbox có trạng thái và lease

```sql
CREATE TABLE IF NOT EXISTS outbox_events (
    id UUID PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    aggregate_id TEXT NOT NULL,
    aggregate_version BIGINT NOT NULL,
    exchange_name TEXT NOT NULL,
    routing_key TEXT NOT NULL,
    payload JSONB NOT NULL,
    status TEXT NOT NULL DEFAULT 'PENDING',
    attempts INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    lease_owner TEXT,
    claim_token UUID,
    lease_expires_at TIMESTAMPTZ,
    published_confirmed_at TIMESTAMPTZ,
    safe_delete_after TIMESTAMPTZ,
    last_error_category TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, event_id),
    CHECK (status IN ('PENDING', 'IN_FLIGHT', 'CONFIRMED', 'QUARANTINED')),
    CHECK (attempts >= 0),
    CHECK (aggregate_version >= 0),
    CHECK (safe_delete_after IS NULL OR
           (published_confirmed_at IS NOT NULL
            AND safe_delete_after >= published_confirmed_at))
);

CREATE INDEX IF NOT EXISTS outbox_dispatch_idx
ON outbox_events (next_attempt_at, created_at)
WHERE status IN ('PENDING', 'IN_FLIGHT');

CREATE INDEX IF NOT EXISTS outbox_cleanup_idx
ON outbox_events (safe_delete_after)
WHERE status = 'CONFIRMED';
```

`safe_delete_after` trên outbox **được để NULL khi PENDING/IN_FLIGHT/QUARANTINED**; chỉ xác định sau khi publisher confirm hợp lệ và có chính sách lưu hậu xác nhận. `NULL` ở đây có nghĩa **chưa đủ điều kiện cleanup**, không có nghĩa xóa ngay.

Hai cột `lease_owner` và `claim_token` giúp worker xác định lượt dispatch hiện tại. Nếu worker A giữ message quá lâu, lease hết hạn và B claim lại, kết quả confirm muộn của A **không được tùy ý ghi đè** trạng thái đang do B quản lý.

### 5.4. Một hợp đồng dữ liệu minh họa

```json
{
  "tenantId": "tenant-a",
  "eventId": "evt-pay-501",
  "operationId": "payop-501",
  "aggregateId": "ORD-501",
  "aggregateVersion": 2,
  "eventType": "PaymentCaptured",
  "schemaVersion": 1
}
```

Event ID và operation ID phải được tạo/giữ **ổn định** qua mọi lần publish/retry; `claim_token`, publisher sequence number hoặc retry attempt ID là **định danh của một lần thực thi**, không được dùng thay business identity. Việc dọn outbox payload không được làm mất những operation references cần thiết cho audit và business idempotency.

## 6. Vòng đời outbox: state machine, publisher confirm và tình huống chưa rõ

### 6.1. Outbox không phải chỉ có cột `sent=true`

Một row outbox cần phân biệt **chưa gửi**, **đang được worker claim**, **đã có broker confirm** và **cần người vận hành xem xét**:

```mermaid
stateDiagram-v2
    [*] --> PENDING: Business transaction COMMIT + outbox INSERT
    PENDING --> IN_FLIGHT: Dispatcher claim + lease
    IN_FLIGHT --> CONFIRMED: Confirm ACK và không có mandatory return
    IN_FLIGHT --> PENDING: NACK / return / timeout / UNKNOWN
    IN_FLIGHT --> PENDING: Lease hết hạn, worker khác claim lại
    PENDING --> QUARANTINED: Lỗi payload/schema/routing cần sửa
    QUARANTINED --> PENDING: Operator approve retry
    CONFIRMED --> [*]: Safe retention + cleanup/archival
```

Một hệ thống khác có thể đặt tên `NEW`, `SENDING`, `SENT`, `FAILED`; tên không quan trọng bằng **nghĩa chính xác và cách bảo toàn sự kiện qua lỗi**. `SENT` nếu chỉ có nghĩa `basicPublish()` trả về không exception thì **chưa đủ an toàn** để cleanup.

### 6.2. Khi nào được đổi sang `CONFIRMED`?

Với RabbitMQ AMQP 0-9-1:

1. Dispatcher publish đúng exchange/routing key, message identity giữ nguyên.
2. Publisher channel đã bật confirms.
3. Nếu cần chắc chắn message có đích, publish với `mandatory=true` và bật **publisher returns**.
4. Đã nhận **publisher confirm ACK** cho publish attempt tương ứng.
5. Không có `basic.return` cho attempt đó khi chính sách bắt buộc phải route tới queue đích.
6. Ghi kết quả `CONFIRMED` vào outbox DB trong một transaction, kèm thời điểm xác nhận và mốc giữ lại.

RabbitMQ có thể xác nhận một publish **không route được tới queue**; nếu `mandatory=true`, broker trả `basic.return` rồi vẫn gửi confirm. Vì vậy **confirm ACK không đủ chứng minh đã vào queue mục tiêu** nếu ứng dụng bỏ qua returns.

Những điểm này dựa trên semantics chính thức của [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms) và [RabbitMQ — Reliability](https://www.rabbitmq.com/docs/reliability).

### 6.3. Những failure windows làm outbox có thể publish trùng

| Điểm gián đoạn | Broker đã có event? | Trạng thái DB có thể thấy | Hành động an toàn |
|---|---|---|---|
| Crash trước khi claim outbox | Chưa publish | `PENDING` | Worker khác claim |
| Crash sau claim, trước publish | Chưa publish | `IN_FLIGHT`, lease hết hạn sau đó | Recover claim và publish |
| Publish đến broker, trước khi confirm tới client | **UNKNOWN** | `IN_FLIGHT`/`PENDING` | Retry **cùng event ID**, consumer dedup |
| Broker confirm ACK, trước khi mark `CONFIRMED` | Có thể đã nhận bền vững | `IN_FLIGHT` | Retry có thể tạo duplicate; **không xóa** |
| Mark `CONFIRMED` thành công | Broker đã confirm publish | `CONFIRMED` | Giữ row tới khi đủ archive/retention |
| Xóa `CONFIRMED` quá sớm | Publish đã xác nhận nhưng downstream có thể chưa xử lý | Không còn payload/outbox audit | Có thể mất khả năng redrive/reconcile |

**At-least-once publishing thường tạo duplicates** khi confirm thất lạc. Không được chuyển outbox sang `CONFIRMED` chỉ vì timeout rồi suy đoán broker đã nhận; cũng không được xóa `IN_FLIGHT` vì worker mất kết nối lâu.

### 6.4. `CONFIRMED` chưa phải business delivered

```mermaid
sequenceDiagram
    autonumber
    participant DB as Producer DB / Outbox
    participant D as Dispatcher
    participant R as RabbitMQ
    participant C as Consumer
    participant B as Consumer DB / Inbox
    DB->>D: Claim outbox row
    D->>R: basicPublish eventId=evt-501
    R-->>D: Publisher confirm ACK
    D->>DB: Set CONFIRMED + safe_delete_after
    Note over R,C: Message có thể còn Ready, Unacked hoặc retry
    R->>C: basic.deliver evt-501
    C->>B: BEGIN inbox + business UPDATE; COMMIT
    C-->>R: Consumer ACK
```

Nếu service A phải **biết chắc** service B đã hoàn tất trước khi thực hiện bước khác, cần confirmation ở tầng **workflow/business** (ví dụ `OrderProjectionApplied` event hoặc status query), không dùng cột outbox `CONFIRMED` làm bằng chứng.

## 7. Transactional outbox ở producer: tạo message đúng lúc và giữ đến khi xác nhận

### 7.1. Ghi business state và outbox trong cùng DB transaction

Ví dụ một service Spring JDBC tạo `OrderPaid` state và event `OrderPaidRecorded` **trong cùng PostgreSQL database**:

```java
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderPaymentEventWriter {
    private final JdbcTemplate jdbc;

    public OrderPaymentEventWriter(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public UUID recordPaidAndEnqueue(
        String tenantId,
        String orderId,
        String operationId,
        long expectedVersion
    ) {
        int updated = jdbc.update(
            "UPDATE orders SET status='PAID', version=version+1, " +
            "last_payment_operation_id=? " +
            "WHERE tenant_id=? AND order_id=? AND status='UNPAID' " +
            "AND version=?",
            operationId, tenantId, orderId, expectedVersion
        );
        if (updated != 1) {
            throw new IllegalStateException(
                "Order state/version không hợp lệ"
            );
        }

        UUID rowId = UUID.randomUUID();
        String eventId = "evt-" + rowId;
        String payload = String.format(
            "{\"eventId\":\"%s\",\"orderId\":\"%s\",\"operationId\":\"%s\"}",
            eventId, orderId, operationId
        );

        jdbc.update(
            "INSERT INTO outbox_events " +
            "(id,tenant_id,event_id,aggregate_id,aggregate_version," +
            "exchange_name,routing_key,payload,status) " +
            "VALUES (?,?,?,?,?,?,?,CAST(? AS jsonb),'PENDING')",
            rowId, tenantId, eventId, orderId, expectedVersion + 1,
            "orders.events.x", "orders.paid", payload
        );
        return rowId;
        // Spring COMMIT sau khi method hoàn tất qua proxy;
        // nếu outbox INSERT lỗi thì UPDATE orders cũng ROLLBACK.
    }
}
```

Đây là **minh họa giao dịch**, không phải JSON serializer production: `String.format` ghép trực tiếp dữ liệu có thể tạo JSON sai hoặc không an toàn khi input chứa dấu đặc biệt. Production dùng Jackson/Protobuf/Avro serializer đã kiểm tra schema, version, tenant identity và định danh event được cấp **ổn định** trong business transaction.

**Điểm chính:** không `basicPublish` trực tiếp từ method transaction rồi coi broker đã có event. `INSERT outbox` và `UPDATE orders` phải COMMIT hoặc ROLLBACK cùng nhau. Dispatcher độc lập chịu trách nhiệm publish sau.

### 7.2. Vì sao không xóa PENDING theo tuổi?

Một cron job như:

```sql
-- ANTI-PATTERN: có thể xóa vĩnh viễn event chưa publish.
DELETE FROM outbox_events
WHERE created_at < now() - INTERVAL '7 days';
```

có thể xóa cả `PENDING`, `IN_FLIGHT` và `QUARANTINED` trong một broker outage kéo dài. Kết quả là **business database đã commit nhưng event không còn nguồn để phát**.

Nguyên tắc mạnh hơn:

> **Sự kiện chưa có publish confirm hợp lệ thì tuổi cao phải tạo cảnh báo/escalation, không tự tạo điều kiện xóa.**

`QUARANTINED` có thể là payload invalid hoặc routing sai: nếu chưa có completion/compensation/reconciliation hợp lệ, không được tự xóa chỉ vì đã ở terminal state kỹ thuật.

### 7.3. Trạng thái theo dấu transaction, không theo hàm trả về

```text
Business transaction COMMIT  → outbox PENDING
Dispatcher lấy lease          → outbox IN_FLIGHT
RabbitMQ confirm ACK + route → outbox CONFIRMED
Retention/hold kết thúc       → archive/cleanup CONFIRMED
```

Nếu ứng dụng gọi `rabbitTemplate.send()` và method trả về không lỗi, **không đủ** để đánh dấu publish confirmed. Nếu confirm timeout, kết quả **UNKNOWN**, cần cho retry trong khi vẫn giữ `eventId`. Khi retry có hai bản trong RabbitMQ, downstream transactional inbox/business ledger xử lý duplicate.

## 8. Dispatcher an toàn hơn: claim bằng lease rồi publish ngoài transaction

### 8.1. Không giữ DB transaction mở trong lúc chờ mạng

Dispatcher không nên:

```text
BEGIN
SELECT ... FOR UPDATE
basicPublish + waitForConfirms(30s)
UPDATE status
COMMIT
```

Điều này giữ DB row locks và connections trong suốt network timeout, dễ gây lock contention, pool starvation và làm các aggregate khác bị nghẽn. Thay bằng **claim transaction ngắn**, publish sau commit, rồi **ghi kết quả bằng transaction ngắn khác**.

### 8.2. Claim một batch bằng PostgreSQL `SKIP LOCKED`

```sql
-- Trong MỘT transaction ngắn. Các :param là bind variables
-- do ứng dụng truyền, không phải cú pháp SQL literal của psql.
WITH candidates AS (
    SELECT id
    FROM outbox_events
    WHERE (
        status = 'PENDING'
        OR (status = 'IN_FLIGHT'
            AND lease_expires_at < clock_timestamp())
    )
      AND next_attempt_at <= clock_timestamp()
    ORDER BY next_attempt_at, created_at
    LIMIT 50
    FOR UPDATE SKIP LOCKED
)
UPDATE outbox_events o
SET status = 'IN_FLIGHT',
    lease_owner = :worker_id,
    claim_token = CAST(:claim_token AS uuid),
    lease_expires_at = clock_timestamp() + INTERVAL '45 seconds',
    attempts = attempts + 1
FROM candidates c
WHERE o.id = c.id
RETURNING o.id, o.event_id, o.tenant_id,
          o.exchange_name, o.routing_key,
          o.payload, o.claim_token;
```

Luồng:

1. Worker tạo **UUID claim token mới** cho batch.
2. Claim tối đa 50 rows trong một DB transaction, **COMMIT ngay**.
3. Publish từng event ngoài DB transaction, với giới hạn số message/bytes in-flight.
4. Theo dõi confirm và return **theo từng publish attempt**.
5. Chỉ worker còn giữ `claim_token` hợp lệ mới được cập nhật trạng thái của row đã claim.

`FOR UPDATE SKIP LOCKED` tránh nhiều workers claim cùng một row tại cùng thời điểm. Nó **không** loại khả năng publish duplicate nếu lease hết hạn khi worker cũ vẫn đang publish, hoặc confirm đã tới nhưng DB update thất bại. Idempotency downstream vẫn bắt buộc.

### 8.3. Ghi kết quả publish khi đã được broker confirm

```sql
UPDATE outbox_events
SET status = 'CONFIRMED',
    published_confirmed_at = clock_timestamp(),
    safe_delete_after = clock_timestamp() + INTERVAL '45 days',
    lease_owner = NULL,
    claim_token = NULL,
    lease_expires_at = NULL,
    last_error_category = NULL
WHERE id = CAST(:outbox_id AS uuid)
  AND status = 'IN_FLIGHT'
  AND claim_token = CAST(:claim_token AS uuid);
```

Nếu `UPDATE` tác động **0 hàng**, worker đã mất quyền claim hoặc row đã đổi state. Không được ghi đè trạng thái mới bằng một confirm cũ. Cần log/metric stale confirmations để hiểu publish trùng, không tự kết luận outbox row đã xóa an toàn.

**45 ngày là ví dụ retention sau confirm**, không phải mặc định của RabbitMQ. Giá trị thật cần xét audit, redrive, nguồn dữ liệu có thể replay và privacy policy.

### 8.4. Với `NACK`, `RETURN` hoặc `UNKNOWN`

```sql
UPDATE outbox_events
SET status = 'PENDING',
    next_attempt_at = clock_timestamp() + INTERVAL '30 seconds',
    lease_owner = NULL,
    claim_token = NULL,
    lease_expires_at = NULL,
    last_error_category = :error_category
WHERE id = CAST(:outbox_id AS uuid)
  AND status = 'IN_FLIGHT'
  AND claim_token = CAST(:claim_token AS uuid);
```

`UNKNOWN` khi mất confirm **không** có nghĩa broker chưa nhận event. Retry với **cùng event ID**; nếu broker thực sự đã nhận lần trước, consumer phải dedup. Với lỗi không sửa được (schema invalid, exchange chưa khai báo, ACL sai), có thể đưa row vào `QUARANTINED` có cảnh báo/runbook, **không xóa** và không retry nóng vô hạn.

### 8.5. Lease expiration không tương đương job đã chết

Nếu thời gian chờ confirms 60 giây nhưng lease chỉ 45 giây, worker B có thể claim lại khi worker A **vẫn đang làm việc**. Vì vậy:

- Chọn publisher timeout và lease duration có quan hệ hợp lý.
- Nếu gửi batch lâu, có thể cần **gia hạn lease** bằng `claim_token` hiện tại.
- Mỗi heartbeat/confirm update đều kiểm tra status và claim token để ngăn worker cũ ghi đè.
- Một publish lặp vẫn có thể xảy ra khi crash/network partition; cần inbox và business operation ledger.

Không dùng lease để đạt exactly-once publication. Lease chỉ ngăn **claim đồng thời trong trạng thái bình thường**, không ngăn duplicates qua các failure windows.

### 8.6. `SKIP LOCKED` không bảo đảm thứ tự per-aggregate

Với hai outbox rows:

```text
ORD-501 version=1 đang bị dispatcher A lock/claim
ORD-501 version=2 đang chờ dispatcher B
```

Dispatcher B dùng `SKIP LOCKED` có thể **bỏ qua version 1 rồi publish version 2 trước**. Nếu business yêu cầu per-`orderId` ordering, cần bổ sung per-key serialization hoặc điều kiện **không claim version mới hơn khi version trước của cùng key chưa CONFIRMED**.

Một điều kiện ý tưởng:

```sql
-- Bổ sung vào bộ lọc candidate; giả định version được cấp
-- chính xác trong cùng DB transaction tại producer.
AND NOT EXISTS (
    SELECT 1
    FROM outbox_events earlier
    WHERE earlier.tenant_id = o.tenant_id
      AND earlier.aggregate_id = o.aggregate_id
      AND earlier.aggregate_version < o.aggregate_version
      AND earlier.status <> 'CONFIRMED'
)
```

Đây chỉ là fragment minh họa dùng alias `o`, không thể paste trực tiếp vào CTE trên nếu chưa alias bảng `outbox_events o`. Khi đưa vào production cần xử lý những event cùng version, rows đã archive, version gaps, claim race và indexes. **Mục tiêu là enforce business order**, không phải chỉ sắp `ORDER BY created_at` trên nhiều workers.

## 9. Spring AMQP: dispatcher ghi nhận confirms nhưng không tự xóa row

### 9.1. Publisher confirms/returns phải gắn đúng một publish attempt

Spring AMQP có `RabbitTemplate`, `CorrelationData`, publisher confirms và returns. Trong Spring Boot có thể cấu hình cho deployment tương thích:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

`publisher-confirm-type=correlated` cho phép ghép kết quả broker với `CorrelationData`; `publisher-returns=true` và `mandatory=true` giúp phát hiện trường hợp exchange nhận message nhưng **không có queue đích**. Với mỗi outbox row phải có một correlation ID cho **lần publish cụ thể**, không chỉ dùng một global boolean `returned` khi có nhiều sends đang in-flight.

### 9.2. Ví dụ dispatcher trên một row đã claim

Đoạn Java sau tập trung vào ranh giới publisher; `OutboxStateStore` là **interface ứng dụng** phải hiện thực bằng các SQL claim/confirm/retry ở phần 8. Không coi đây là ứng dụng Spring chạy độc lập nếu chưa có repository, bean và topology.

```java
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

record ClaimedOutbox(
    UUID rowId,
    UUID claimToken,
    String eventId,
    String exchange,
    String routingKey,
    String payloadJson
) {}

interface OutboxStateStore {
    // UPDATE bảo vệ bằng row ID + claim token, transactional.
    void confirmed(UUID rowId, UUID claimToken);
    void retryLater(UUID rowId, UUID claimToken, String category);
}

@Service
public class ConfirmedOutboxDispatcher {
    private final RabbitTemplate template;
    private final OutboxStateStore store;

    public ConfirmedOutboxDispatcher(
        RabbitTemplate template, OutboxStateStore store
    ) {
        this.template = template;
        this.store = store;
    }

    public void publishOne(ClaimedOutbox row) {
        MessageProperties props = new MessageProperties();
        props.setMessageId(row.eventId());
        props.setContentType("application/json");
        props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);

        Message message = new Message(
            row.payloadJson().getBytes(StandardCharsets.UTF_8), props
        );
        // ID của attempt không làm thay đổi eventId nghiệp vụ.
        CorrelationData correlation = new CorrelationData(
            row.rowId() + ":" + row.claimToken()
        );

        try {
            template.send(
                row.exchange(), row.routingKey(), message, correlation
            );

            CorrelationData.Confirm confirmation =
                correlation.getFuture().get(20, TimeUnit.SECONDS);
            if (!confirmation.isAck()) {
                store.retryLater(row.rowId(), row.claimToken(), "NACK");
                return;
            }
            if (correlation.getReturned() != null) {
                store.retryLater(
                    row.rowId(), row.claimToken(), "UNROUTABLE"
                );
                return;
            }

            // Chỉ ở đây mới mark CONFIRMED theo token.
            store.confirmed(row.rowId(), row.claimToken());
        } catch (Exception publishOrDatabaseFailure) {
            // Có thể broker ĐÃ nhận publish nhưng kết quả
            // confirm/DB update bị mất => UNKNOWN.
            store.retryLater(
                row.rowId(), row.claimToken(), "UNKNOWN"
            );
        }
    }
}
```

**Lưu ý failure handling thực tế:** `store.retryLater(...)` có thể cũng thất bại khi database bị outage. Nếu vậy worker cần ghi metric/log an toàn, để **lease hết hạn** và một worker khác claim lại. Không để một exception thứ hai trong catch che giấu nguyên nhân và không xác nhận đã “retry scheduled” trước khi DB update thành công. Hệ thống production cần supervisor, timeout hợp lý, backpressure và kiểm soát dữ liệu bí mật trong logs.

### 9.3. Vì sao không thể chỉ publish một lần “cho chắc”?

Giả sử `RabbitTemplate.send(...)` trả về không lỗi, broker thực sự đã nhận event, nhưng confirm đến quá muộn hoặc connection đứt. Nếu dispatcher xóa row để tránh duplicate, nó có thể **làm mất event** trong kịch bản broker chưa nhận.

Nếu dispatcher giữ row và retry, nó có thể tạo **hai bản publish** trong kịch bản broker đã nhận. Phương án có tính đúng đắn hơn là:

```text
Producer outbox: at-least-once publish
      +
Consumer inbox/operation ledger: idempotent apply
      +
Business version/invariant: không ghi đè sai trạng thái
```

Không được hứa “outbox + confirms tạo exactly-once RabbitMQ delivery”. Chúng giải quyết **mất publish sau DB commit**, còn duplicate được xử lý ở downstream.

### 9.4. Khi publisher bị blocked hoặc broker giảm tốc

RabbitMQ có memory/disk alarms và flow control. Trong lúc `connection.blocked`, publisher latency tăng, confirm pending có thể lớn; dispatcher cần **giới hạn số messages/bytes in-flight**, không claim 100.000 outbox rows vào RAM rồi hy vọng broker nhận hết.

Nếu confirm timeout, giữ row và retry sau backoff. Nếu lease hết hạn khi worker còn đợi broker, có thể xảy ra concurrent attempts; consumer phải chịu duplicate, và `claim_token` giúp worker cũ không ghi đè trạng thái DB.

## 10. Consumer transactional inbox: tính retention trong cùng transaction

### 10.1. Schema mẫu và invariant

Một consumer `order-payment-projector` nhận `PaymentCaptured`, thực hiện:

```text
BEGIN PostgreSQL
    INSERT processed_inbox với unique (tenant,consumer,eventId)
       safe_delete_after = max(processed_at + minRetention, replayCutoff)
    Nếu duplicate: so payload hash và business operation ID
    Nếu mới: conditional UPDATE orders, INSERT operation ledger nếu cần
COMMIT PostgreSQL
ACK RabbitMQ delivery sau COMMIT
```

Tại đây `replayCutoff` là **giá trị policy được tin cậy**, không phải timestamp người gửi message tự tuyên bố nhằm rút ngắn retention. Trong hệ thống multi-tenant, contract retention có thể khác giữa event types, nhưng không để tenant tự xóa bằng một request tùy ý khi business obligation còn tồn tại.

### 10.2. PostgreSQL INSERT và guard trong một transaction

```sql
-- Fragment dành cho transaction xử lý message mới.
INSERT INTO processed_inbox (
    tenant_id, consumer_name, event_id,
    business_operation_id, payload_hash,
    safe_delete_after
)
VALUES (
    :tenant_id, :consumer_name, :event_id,
    :operation_id, :payload_hash,
    GREATEST(
        clock_timestamp() + INTERVAL '45 days',
        CAST(:trusted_replay_cutoff AS timestamptz)
    )
)
ON CONFLICT (tenant_id, consumer_name, event_id) DO NOTHING;

-- Nếu INSERT = 1, tiếp tục conditional UPDATE và operation
-- ledger trong cùng transaction; nếu lỗi, ROLLBACK cả inbox.
-- Nếu INSERT = 0, SELECT dấu cũ và so identity/fingerprint.
```

Nếu có business operation ledger, nên `INSERT` vào đó trong **cùng transaction** và bảo vệ bằng unique `(tenant_id, operation_id)`. Nếu cùng event ID được replay nhưng payload hash khác, phải phân loại **ID conflict**, không ACK như duplicate hợp lệ. Nếu khác event ID nhưng cùng operation ID, không chạy effect lần thứ hai.

### 10.3. Spring JDBC service

Ví dụ sau xử lý một event đơn giản cập nhật `orders.status`, giả định `business_operation_ledger` đã được thiết kế đúng và event đã được validate ở lớp API. Hàm được gọi đồng bộ từ `@RabbitListener` qua **Spring transactional proxy**:

```java
import java.time.OffsetDateTime;
import java.util.Objects;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class RetainedInboxService {
    private final JdbcTemplate jdbc;
    private static final String CONSUMER = "order-payment-projector";

    public record Event(
        String tenantId,
        String eventId,
        String orderId,
        String operationId,
        String payloadSha256
    ) {}

    public enum Outcome {
        APPLIED, DUPLICATE_EVENT, DUPLICATE_OPERATION
    }

    public RetainedInboxService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public Outcome apply(
        Event e, OffsetDateTime trustedReplayCutoff
    ) {
        int inserted = jdbc.update(
            "INSERT INTO processed_inbox " +
            "(tenant_id,consumer_name,event_id," +
            "business_operation_id,payload_hash,safe_delete_after) " +
            "VALUES (?,?,?,?,?,GREATEST(" +
            "clock_timestamp()+INTERVAL '45 days',?)) " +
            "ON CONFLICT (tenant_id,consumer_name,event_id) " +
            "DO NOTHING",
            e.tenantId(), CONSUMER, e.eventId(),
            e.operationId(), e.payloadSha256(),
            trustedReplayCutoff
        );

        if (inserted == 0) {
            var prior = jdbc.queryForObject(
                "SELECT business_operation_id,payload_hash " +
                "FROM processed_inbox " +
                "WHERE tenant_id=? AND consumer_name=? AND event_id=?",
                (rs, row) -> new String[] {
                    rs.getString(1), rs.getString(2).trim()
                },
                e.tenantId(), CONSUMER, e.eventId()
            );
            if (prior == null ||
                !Objects.equals(prior[0], e.operationId()) ||
                !Objects.equals(prior[1], e.payloadSha256())) {
                throw new IllegalStateException(
                    "Event ID bị tái sử dụng với payload khác"
                );
            }
            return Outcome.DUPLICATE_EVENT;
        }

        int newOp = jdbc.update(
            "INSERT INTO business_operation_ledger " +
            "(tenant_id,operation_id,operation_type," +
            "aggregate_id,result_status) " +
            "VALUES (? ,? ,'PAYMENT_CAPTURE',?,'APPLIED') " +
            "ON CONFLICT (tenant_id,operation_id) DO NOTHING",
            e.tenantId(), e.operationId(), e.orderId()
        );
        if (newOp == 0) {
            var oldAggregate = jdbc.queryForObject(
                "SELECT aggregate_id FROM business_operation_ledger " +
                "WHERE tenant_id=? AND operation_id=?",
                String.class, e.tenantId(), e.operationId()
            );
            if (!Objects.equals(oldAggregate, e.orderId())) {
                throw new IllegalStateException(
                    "Operation ID conflict"
                );
            }
            return Outcome.DUPLICATE_OPERATION;
        }

        int updated = jdbc.update(
            "UPDATE orders SET status='PAID',version=version+1, " +
            "last_payment_operation_id=? " +
            "WHERE tenant_id=? AND order_id=? AND status='UNPAID'",
            e.operationId(), e.tenantId(), e.orderId()
        );
        if (updated != 1) {
            // Rollback cả inbox INSERT và operation INSERT.
            throw new IllegalStateException(
                "Order chưa ở trạng thái hợp lệ"
            );
        }
        return Outcome.APPLIED;
        // Spring proxy COMMIT trước khi caller ACK RabbitMQ.
    }
}
```

Ví dụ chỉ so `aggregate_id` khi thấy operation ledger trùng để tập trung retention. Trong ứng dụng thanh toán thật **phải** đối chiếu thêm operation type, amount/currency, provider reference, result và fingerprint nếu các fields đó quyết định semantics. Một record `PAYMENT_CAPTURE` không được dùng để hợp thức hóa một event refund có cùng ID.

### 10.4. Consumer acknowledgement sau DB commit

```java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class RetainedInboxListener {
    private final RetainedInboxService service;
    private final ReplayPolicy replayPolicy;

    public RetainedInboxListener(
        RetainedInboxService service, ReplayPolicy replayPolicy
    ) {
        this.service = service;
        this.replayPolicy = replayPolicy;
    }

    @RabbitListener(
        queues = "orders.payment-events.q"
        // Container configured with Spring AcknowledgeMode.AUTO.
    )
    public void receive(Message message) {
        RetainedInboxService.Event e =
            EventDecoder.validateAndDecode(message); // app code
        service.apply(
            e, replayPolicy.safeThrough(e.tenantId(), e.eventId())
        );
        // Spring AUTO ACK sau khi listener return thành công;
        // nếu service rollback/throw, error handler xử lý retry.
    }
}
```

`ReplayPolicy` và `EventDecoder` là **abstractions ứng dụng cần triển khai**; đoạn listener minh họa cách ghép, không phải một class compile độc lập. Cần configure error handler để phân biệt lỗi transient và identity conflict; không requeue nóng vô hạn khi PostgreSQL outage.

**Lưu ý Spring:** `AcknowledgeMode.AUTO` của Spring container ACK sau khi listener hoàn thành thành công; nó khác AMQP `autoAck=true`. Khi `@Transactional` service được gọi qua bean proxy, commit xảy ra trước khi caller nhận kết quả, nhưng broker ACK vẫn là transaction khác. Consumer phải chấp nhận redelivery khi ACK thất lạc.

### 10.5. Khi inbox row bị dọn nhưng operation ledger còn

Nếu event cũ quay lại sau lúc inbox bị archive/xóa, nhánh `INSERT processed_inbox` có thể trở thành “mới”. Business operation ledger còn `operation_id` sẽ cho `DUPLICATE_OPERATION`, ngăn `UPDATE orders` lần thứ hai.

**Đó là defense-in-depth, không phải giấy phép xóa inbox tùy ý.** Nếu có consumer khác với side effect riêng, operation ledger có thể không bảo vệ side effect đó. Nếu event ID bị reuse cho nghiệp vụ khác, một ledger thiếu fingerprints có thể che lỗi. Chỉ cleanup khi policy đã định nghĩa rõ tầng nào còn đảm nhiệm correctness.

## 11. Dọn inbox an toàn: eligibility, retention hold và xóa theo batch

### 11.1. Không chọn điều kiện `processed_at < now() - 7 days` một cách mù quáng

Một câu SQL nguy hiểm:

```sql
-- ANTI-PATTERN nếu còn có DLQ/manual replay ngoài 7 ngày.
DELETE FROM processed_inbox
WHERE processed_at < now() - INTERVAL '7 days';
```

Nó không kiểm tra **replay horizon**, tình huống đang điều tra, retention hold hay business operation lifetime. Có thể làm hàng nghìn events cũ trông như “chưa từng xử lý” khi operator replay vào tuần thứ hai.

Thay vì thế, cần:

1. `safe_delete_after` đã được policy tính và **gia hạn trước khi mở rộng replay window**.
2. Không có **legal/incident/manual-redrive hold** đang hoạt động.
3. Không có lý do nghiệp vụ yêu cầu giữ fingerprint/reference trong inbox nóng.
4. Nếu row là bằng chứng duy nhất của idempotency, phải có cutoff **từ chối message cũ** hoặc archive/tombstone bảo vệ tương đương.
5. Cleanup chạy theo batch ngắn và có metric/report, không xóa toàn bảng bằng một transaction khổng lồ.

### 11.2. Retention hold cần được lưu bền

```sql
CREATE TABLE IF NOT EXISTS inbox_retention_holds (
    id UUID PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    consumer_name TEXT NOT NULL,
    event_id TEXT NOT NULL,
    reason TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    released_at TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS inbox_active_holds_idx
ON inbox_retention_holds (tenant_id, consumer_name, event_id)
WHERE released_at IS NULL;

CREATE TABLE IF NOT EXISTS outbox_retention_holds (
    id UUID PRIMARY KEY,
    outbox_id UUID NOT NULL,
    reason TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    released_at TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS outbox_active_holds_idx
ON outbox_retention_holds (outbox_id)
WHERE released_at IS NULL;
```

Một event có thể có nhiều holds (điều tra incident, legal audit, manual replay). Cleanup chỉ được chạy khi **không còn hold nào chưa release** cho khóa tương ứng. Khi release hold, không nên tự động xóa ngay; job cleanup vẫn phải kiểm tra `safe_delete_after` và chính sách.

### 11.3. Batch cleanup cho inbox

```sql
-- Chỉ chạy sau khi chính sách xác nhận replay cutoff.
-- Một batch tối đa 250 rows, trong transaction ngắn.
WITH eligible AS (
    SELECT i.tenant_id, i.consumer_name, i.event_id
    FROM processed_inbox i
    WHERE i.safe_delete_after < clock_timestamp()
      AND NOT EXISTS (
          SELECT 1
          FROM inbox_retention_holds h
          WHERE h.tenant_id = i.tenant_id
            AND h.consumer_name = i.consumer_name
            AND h.event_id = i.event_id
            AND h.released_at IS NULL
      )
    ORDER BY i.safe_delete_after
    LIMIT 250
    FOR UPDATE OF i SKIP LOCKED
)
DELETE FROM processed_inbox i
USING eligible e
WHERE i.tenant_id = e.tenant_id
  AND i.consumer_name = e.consumer_name
  AND i.event_id = e.event_id
RETURNING i.tenant_id, i.consumer_name, i.event_id;
```

`RETURNING` có thể ghi **số lượng đã xóa và batch audit** trong logging bảo mật; không bắt buộc in từng event ID ra logs công khai. Nếu cần chứng cứ không thể xóa, archive hoặc operation tombstone phải được tạo/kiểm tra **trước** khi xóa hot row.

`SKIP LOCKED` giúp cleanup không chờ lâu trên inbox rows đang được transaction khác xử lý. Nó **không** thay thế cơ chế phối hợp với người vận hành khi replay window được gia hạn: phải xem phần 11.4.

### 11.4. Tránh race giữa cleanup và quyết định replay thủ công

Một quy trình sai:

```text
10:00:00 Operator nhấn "Replay evt-501"
10:00:01 Cleanup xóa inbox evt-501 vì retention hết
10:00:02 Tool tạo hold trong bảng khác
10:00:03 Tool publish event cũ → không còn inbox guard
```

**Không thể bảo đảm chỉ bằng `NOT EXISTS holds` nếu tool replay tạo hold quá muộn.** Một cách phối hợp là transaction **khóa inbox row trước khi cấp phép replay**, rồi vừa tạo hold vừa gia hạn `safe_delete_after`:

```sql
BEGIN;

-- Phải tìm được row trước khi cấp phép replay theo đường thông thường.
SELECT safe_delete_after
FROM processed_inbox
WHERE tenant_id = :tenant
  AND consumer_name = :consumer
  AND event_id = :event_id
FOR UPDATE;

-- Nếu SELECT không trả row: KHÔNG tự replay theo workflow này.
-- Chuyển sang quy trình backfill/reconciliation với business ledger.

UPDATE processed_inbox
SET safe_delete_after = GREATEST(
    safe_delete_after,
    CAST(:new_replay_cutoff AS timestamptz)
)
WHERE tenant_id = :tenant
  AND consumer_name = :consumer
  AND event_id = :event_id;

INSERT INTO inbox_retention_holds (
    id, tenant_id, consumer_name, event_id, reason
) VALUES (
    CAST(:hold_id AS uuid),
    :tenant, :consumer, :event_id, 'MANUAL_REPLAY'
);

COMMIT;
```

Nhờ khóa cùng inbox row, cleanup `FOR UPDATE ... SKIP LOCKED` sẽ bỏ qua row đang được operator transaction giữ. Nếu cleanup đã xóa **trước** lúc replay transaction lấy khóa, `SELECT` không có row: tool phải **từ chối việc replay thông thường**, không tiếp tục như thể marker vẫn còn.

**Điều kiện bắt buộc của implementation:** kiểm tra `SELECT` thực sự trả về row và kiểm tra số affected rows trước khi tạo hold/cấp phép; đừng chạy blind các statements rồi cứ COMMIT. Với replay ở phạm vi tenant/campaign lớn, dùng **retention freeze/barrier có audit** trước khi mở cửa replay; không cần một triệu holds tạo sau khi job cleanup đã bắt đầu.

### 11.5. Gate nhận event quá cũ ở consumer

Ngay cả khi cleanup đúng theo cutoff, một producer hoặc operator bị lỗi có thể publish một event 3 năm tuổi vào queue hôm nay. Nếu chính sách cho phép xóa inbox sau 90 ngày, consumer cần **kiểm tra event age/horizon từ nguồn tin cậy** trước khi áp dụng effect:

```text
Nếu event nằm trong accepted replay horizon:
  → xử lý qua inbox + business invariant
Nếu event nằm ngoài accepted replay horizon:
  → không tạo business effect mới tự động
  → quarantine/reconciliation hoặc từ chối theo contract
```

Đừng dùng header `createdAt` do bất kỳ publisher chưa xác thực tự cung cấp để được phép bỏ qua validation, hoặc để kéo dài retention vô hạn. Với bản event hợp lệ nhưng quá cũ, phải quyết định liệu event là **duplicate**, **business correction** hay **reconstruction** trước khi hành động.

### 11.6. Không xóa mọi marker trong một transaction khổng lồ

Một `DELETE` hàng triệu rows gây:

- Tăng WAL/replication lag, bloat MVCC, autovacuum pressure.
- Locks và I/O contention với consumer đang INSERT/check inbox.
- Transaction dài, khó rollback, nguy cơ timeout.
- Bùng bộ nhớ/hệ thống audit khi `RETURNING` toàn bộ rows.

Chạy batch 100–1.000 rows theo metrics DB, giới hạn thời gian/cadence, có pause switch, backoff, progress metrics. PostgreSQL `DELETE` không ngay lập tức trả mọi dung lượng vật lý về OS; `VACUUM/autovacuum` còn phải xử lý dead tuples.

## 12. Dọn outbox: chỉ các bản đã confirm và đủ retention

### 12.1. Outbox cleanup phải có guard chặt

Đối với outbox, điều kiện tối thiểu:

```text
status == CONFIRMED
AND published_confirmed_at IS NOT NULL
AND safe_delete_after < current_db_time
AND không có retention/legal/replay hold
AND (nếu policy yêu cầu archive) archive đã hoàn tất và được xác minh
```

Một row `PENDING` đã 200 ngày là **sự cố nghiêm trọng cần cảnh báo**, không phải row “hết hạn nên xóa”. Một row `QUARANTINED` đã 200 ngày có thể phải được xử lý terminal/compensated/audited rồi mới áp retention riêng.

### 12.2. Bổ sung dấu archive được xác minh

```sql
ALTER TABLE outbox_events
ADD COLUMN IF NOT EXISTS archived_at TIMESTAMPTZ;
```

Trong ví dụ, cleanup chỉ xóa `CONFIRMED` sau khi archive worker đã lưu và **xác minh** bản ghi ở storage có retention phù hợp, rồi cập nhật `archived_at`. Nếu hệ thống không cần archive payload, vẫn có thể áp policy khác; nhưng phải quyết định một cách tường minh, không bỏ guard đi vì “ít code hơn”.

### 12.3. Batch cleanup SQL

```sql
WITH eligible AS (
    SELECT o.id
    FROM outbox_events o
    WHERE o.status = 'CONFIRMED'
      AND o.published_confirmed_at IS NOT NULL
      AND o.safe_delete_after < clock_timestamp()
      AND o.archived_at IS NOT NULL
      AND NOT EXISTS (
          SELECT 1
          FROM outbox_retention_holds h
          WHERE h.outbox_id = o.id
            AND h.released_at IS NULL
      )
    ORDER BY o.safe_delete_after
    LIMIT 250
    FOR UPDATE OF o SKIP LOCKED
)
DELETE FROM outbox_events o
USING eligible e
WHERE o.id = e.id
RETURNING o.id, o.tenant_id, o.event_id;
```

Đặt `archived_at IS NOT NULL` là policy của **lab**, không phải RabbitMQ tự yêu cầu. Archive pipeline phải có integrity check (checksum/version/row count), encryption, access control, retention và cách phục hồi an toàn. Một lời gọi upload trả về không lỗi chưa chắc artifact đã sẵn sàng/được xác minh theo SLA.

### 12.4. Nếu archive cần chứa payload để replay

Cần quyết định rõ:

| Câu hỏi | Vì sao cần trả lời? |
|---|---|
| Archive payload có PII/payment data không? | Retention/authorization và encryption khác hot table |
| Có thể replay từ archive tới RabbitMQ không? | Nếu có, horizon dedup downstream phải bao phủ đường này |
| Replay giữ cùng `eventId`/operation ID hay tạo sự kiện mới? | Khác biệt giữa **retry cùng intent** và **business correction** |
| Nếu xóa archive, còn business operation ledger/tombstone không? | Tránh side effect lặp sau khi mất dedup evidence |
| Khi xóa vì privacy request, backup/log/DLQ có được xử lý riêng không? | Xóa một outbox row không xóa mọi bản sao |

Không cho công cụ redrive tự sinh `eventId` mới cho một operation cũ chỉ để vượt unique inbox key. Nếu muốn phát một **business correction mới**, phải có contract/state machine riêng và event ID mới chỉ cho **ý định mới**.

### 12.5. Outbox CONFIRMED vẫn có thể cần giữ metadata lâu hơn payload

Một mô hình tối ưu:

```text
Outbox hot table:
  PENDING/IN_FLIGHT/QUARANTINED + CONFIRMED gần đây

Archived confirmed events:
  encrypted payload / schema version / source references

Narrow publish receipt / tombstone:
  eventId, operationId, confirmed_at, archive reference
```

Điều này giúp giảm hot-table bloat mà vẫn có bằng chứng publish để kiểm toán. **Publish receipt không thay consumer inbox**: một nguồn đã confirm publish vẫn không biết downstream đã commit.

### 12.6. Cảnh báo trước khi xóa dữ liệu chưa confirm

Nếu `PENDING` vượt SLA, `IN_FLIGHT` lease không được thu hồi, hoặc `QUARANTINED` tăng liên tục, hệ thống cần cảnh báo theo tuổi và số lượng. Dọn chúng chỉ sau khi workflow quyết định **canceled/compensated** và có state/audit phù hợp; không dùng trực tiếp câu `DELETE WHERE status != 'CONFIRMED' AND created_at < ...`.

Thực tế production có thể cần thêm trạng thái `CANCELLED` với lý do/approver và retention riêng; ví dụ DDL ở phần 5 cố ý không tự cho phép “canceled” nếu chưa có contract. Không gọi một deletion là business cancellation khi chưa ghi rõ nó thay thế nghĩa vụ giao event ra sao.

## 13. Dung lượng, index, partition và bloat PostgreSQL

### 13.1. Ước lượng kích thước trước khi chọn retention

Giả sử consumer xử lý **200.000 distinct events mỗi ngày** và giữ inbox 90 ngày. Số rows xấp xỉ:

```text
200.000 rows/day × 90 days = 18.000.000 inbox rows
```

Đây mới là số rows, chưa gồm primary/secondary indexes, metadata, MVCC dead tuples, WAL, backup, replicas và payload hash. Với outbox, payload JSONB có thể nặng hơn nhiều; throughput 200.000 events/ngày chưa đủ để tính disk khi chưa đo kích thước event phân vị 95/99.

Một cấu trúc capacity plan nên xét **ingress peak**, successful outbox confirmations/day, pending backlog, average/percentile row bytes, index multiplier, write amplification và retention holds. Đừng đặt retention ngắn hơn mức an toàn chỉ để đạt giới hạn đĩa.

### 13.2. Index giúp query nhưng không quyết định thời gian được phép xóa

Các query hot path:

- Inbox uniqueness: `(tenant_id, consumer_name, event_id)`.
- Inbox cleanup: `safe_delete_after`.
- Outbox claim: `status`, `next_attempt_at`, `lease_expires_at`.
- Outbox cleanup: partial index theo `safe_delete_after` khi `status='CONFIRMED'`.
- Operation ledger: `(tenant_id, operation_id)`.

Index cleanup không **thay** replay policy. Một row có thể nằm cuối index `safe_delete_after` nhưng vẫn có retention hold hoặc pending reconciliation.

Nếu dispatcher thường tìm `IN_FLIGHT` lease hết hạn, cân nhắc index riêng:

```sql
CREATE INDEX IF NOT EXISTS outbox_expired_lease_idx
ON outbox_events (lease_expires_at)
WHERE status = 'IN_FLIGHT';
```

Kiểm tra `EXPLAIN (ANALYZE, BUFFERS)` trên staging với dữ liệu đại diện và giới hạn tải. Không áp hàng loạt indexes mà không đo write overhead của việc chuyển `PENDING → IN_FLIGHT → CONFIRMED`.

### 13.3. Partition theo tháng có một bẫy về uniqueness

PostgreSQL có thể partition dữ liệu theo thời gian để dễ dọn partitions cũ. Nhưng với **partitioned table**, unique/primary key trên parent phải **bao gồm các partition key columns** theo giới hạn PostgreSQL. Nếu partition `processed_inbox` theo `processed_at` mà chỉ yêu cầu unique `(tenant_id,consumer_name,event_id)`, một event ID cũ có thể xuất hiện ở partition mới sau khi khoảng thời gian thay đổi.

Không triển khai kiểu:

```text
processed_inbox partition by month(processed_at)
  → each monthly partition UNIQUE(eventId)
  → giả định global eventId unique across all months
```

Một unique constraint riêng trong từng tháng **không** bảo vệ cùng event ID ở hai tháng. Các lựa chọn:

1. Giữ **bảng khóa dedup hẹp không partition theo thời gian** với global unique key, còn payload/history partition theo tháng.
2. Partition theo **hash của identity key** để uniqueness được bảo vệ trong đúng partitioning scheme, chấp nhận khó drop theo thời gian.
3. Chuyển những dữ liệu lịch sử nặng sang archive nhưng **giữ operation tombstone** đủ lâu.
4. Chỉ partition theo thời gian nếu business **thực sự giới hạn uniqueness theo epoch** và replay cutoff chặn cross-epoch duplicates.

Tương tự với outbox: nếu partition theo `created_at`, unique `(tenant_id,event_id)` cần được bảo vệ **xuyên partitions** hoặc được thay bằng cơ chế key registry có lifetime phù hợp.

### 13.4. Drop một partition không đồng nghĩa mọi rows đã safe to delete

Trước khi `DETACH/DROP` partition cũ phải xác minh:

- Không còn inbox/outbox row có `safe_delete_after` trong tương lai.
- Không còn pending/unknown/quarantined outbox hoặc retention hold.
- Archive và business operation ledger đã có đầy đủ evidence.
- Backup, legal retention, privacy policy và replay cutoff cho toàn bộ partition đều đáp ứng.

Một partition chứa **một** outbox row `PENDING` quan trọng chưa publish cũng không thể drop chỉ vì những row còn lại đã confirmed. Thường cần **migrate row ngoại lệ** sang partition nóng/hold table trước khi drop và kiểm chứng referential/consistency invariants.

### 13.5. Cleanup và VACUUM

PostgreSQL dùng MVCC: `DELETE` tạo dead tuples cần `VACUUM/autovacuum` xử lý để tái sử dụng dung lượng. Cleanup batch giúp tránh spike I/O/locks, nhưng không có nghĩa file DB lập tức nhỏ đi trên disk.

Giám sát autovacuum lag, dead tuples, index bloat, WAL, replica lag và latency của query hot. `VACUUM FULL` cần lock mạnh và không phải công cụ chạy mỗi đêm trên bảng đang phục vụ traffic; chỉ chọn phương án compaction lớn khi có kế hoạch bảo trì và đánh giá tác động.

## 14. Đối chiếu retention của RabbitMQ, DLQ, streams và outbox

### 14.1. `x-message-ttl` không phải dedup TTL

RabbitMQ hỗ trợ:

- **Queue-level message TTL:** `x-message-ttl` hoặc policy `message-ttl`, tính theo mili giây.
- **Per-message TTL:** AMQP `BasicProperties.expiration` là **chuỗi số mili giây**.
- **Queue expiration:** `x-expires` hoặc policy `expires`, điều khiển thời gian sống **của queue không được sử dụng**, không phải dedup record trong DB.
- **DLX:** các message hết hạn/rejected có thể được đưa sang queue khác nếu cấu hình route hợp lệ.

Nếu event được route tới nhiều queues, TTL áp dụng theo **bản message trong từng queue**, không hủy mọi bản sao của một `eventId` trên toàn broker.

```mermaid
flowchart LR
    OB[("Producer outbox<br/>PENDING đến CONFIRMED")] --> X{"RabbitMQ exchange"}
    X --> A[("Main queue<br/>message TTL tùy policy")]
    A --> C["Consumer"]
    C --> IN[("Consumer inbox<br/>dedup retention riêng")]
    A -.->|"expired / rejected"| DX{"Dead-letter exchange"}
    DX --> DL[("DLQ<br/>có thể giữ lâu hơn main")]
    DL -.->|"manual replay"| X
```

**Cạm bẫy:** main queue đặt `message-ttl=2 ngày` không chứng minh event sẽ biến mất sau 2 ngày khỏi **DLQ**, outbox archive hoặc source backfill. Nếu DLQ giữ 90 ngày và cho manual replay, inbox cần policy bảo vệ cùng horizon hoặc consumer phải chặn/reconcile replay ngoài cửa sổ.

### 14.2. Một bảng rà soát retention giữa các lớp

| Lớp | Chính sách ví dụ | Liên hệ với dedup |
|---|---|---|
| Producer outbox `PENDING` | **Không auto-delete vì tuổi** | Có thể publish lần đầu rất muộn |
| Outbox `CONFIRMED` | Archive, rồi dọn hot row sau 45 ngày | Không xác nhận consumer đã xử lý |
| Main RabbitMQ queue | TTL 2 ngày, hoặc không TTL cho event quan trọng | Chỉ ràng buộc bản sao tại queue này |
| Retry wait queue | Các buckets 5s/30s/2m | Một event có thể quay lại nhiều lần |
| Terminal DLQ | Review/redrive tối đa 90 ngày | Có thể tạo duplicate sau 90 ngày nếu cutoff không được enforce |
| Consumer inbox | Ít nhất replay horizon + margin | Chặn event-level duplicate trong DB |
| Payment operation ledger | Theo nghĩa vụ thanh toán và audit | Chặn cùng business operation sau khi inbox raw được compact |
| Broker streams | Retention theo segment/age/bytes | Reader có thể replay offsets còn lưu; downstream vẫn cần idempotency |

Đây là **các giá trị ví dụ**, không phải khuyến nghị mặc định. Nếu event quan trọng không được phép mất, không dùng message TTL hoặc queue max length như một cách “tự xóa backlog cho khỏe” mà không có reconciliation.

### 14.3. Quorum queue không loại bỏ nhu cầu lưu dedup

Quorum queue có replication/majority, delivery limit và tùy version hỗ trợ at-least-once dead-lettering. Tuy nhiên:

- Consumer vẫn có thể **commit database rồi mất consumer ACK**, khiến broker giao lại.
- Publisher vẫn có thể bị **mất publisher confirm**, khiến outbox retry tạo bản publish trùng.
- DLX at-least-once có thể giữ pending dead letters trong queue nguồn khi target không xác nhận; lúc target phục hồi vẫn phải chấp nhận duplicates.
- Broker leader failover không tham gia vào transaction của PostgreSQL.

Vì vậy **quorum protects queue persistence**, còn inbox/operation ledger bảo vệ **business effect**. Thời gian dedup retention phải xét các đường replay thật sự, không giảm chỉ vì chuyển classic sang quorum.

### 14.4. RabbitMQ streams có retention riêng

RabbitMQ streams lưu records theo mô hình append-only log với retention theo segment, age/bytes và consumer offsets. Việc stream segment cũ bị dọn **không tự xóa inbox/outbox**; ngược lại, một stream còn giữ data có thể khiến batch reprocessing đưa cùng events trở lại consumer sau nhiều ngày.

Nếu dùng stream bên cạnh AMQP queues, hãy xác định replay horizon **theo stream retention và quyền seek offsets**. Không áp `x-message-ttl` của classic queue nguyên trạng cho stream và suy rằng offset replay đã hết.

### 14.5. Sự thay đổi policy phải đi theo đúng thứ tự an toàn

Giả sử DLQ replay window được tăng từ 30 lên 120 ngày. Quy trình an toàn:

1. **Đóng băng/điều phối cleanup** cho nhóm event có thể bị ảnh hưởng.
2. Xác định existing inbox markers và tombstones có đủ bảo vệ horizon mới không.
3. Gia hạn `safe_delete_after` hoặc bổ sung **business ledger/retention holds**.
4. Kiểm chứng cleanup không còn xóa các markers cần giữ.
5. Chỉ sau đó mới mở khả năng giữ DLQ/replay lâu hơn.

Thực hiện ngược lại — cho replay 120 ngày trước rồi gia hạn dedup — tạo **khoảng trống correctness**. Nếu markers 31–120 ngày trước đã bị xóa, không thể khôi phục bảo đảm idempotency chỉ bằng một `UPDATE safe_delete_after` trên những rows không còn tồn tại.

## 15. Privacy, backup, legal hold và multi-tenant retention

### 15.1. “Chỉ còn hash” không tự động có nghĩa vô danh

Một row dedup có thể chứa `eventId`, `tenantId`, `paymentOperationId` hoặc hash của payload. Nếu event ID chứa email/số điện thoại hoặc hash được tính từ dữ liệu ít khả năng, người có quyền truy cập vẫn có thể suy ra hoặc liên kết tới cá nhân.

Để giảm dữ liệu:

- Dùng **opaque random IDs**, tránh nhúng PII vào routing key, event ID hoặc correlation ID.
- Chỉ lưu fields thật sự cần để so identity và business outcome.
- Xem xét **HMAC với secret được bảo vệ** thay vì plaintext/hash trực tiếp cho định danh cần chống dò; việc rotate key phải có migration plan nếu dedup dựa trên HMAC.
- Tách retention của raw payload khỏi retention của narrow operation tombstone.
- Áp dụng encryption at rest/TLS, role-based access và audit cho thủ tục redrive/archival.

Không tự xem `SHA-256(email)` là anonymization chắc chắn. Và cũng không giữ thông tin thanh toán nhạy cảm mãi mãi chỉ vì “idempotency cần dài hạn” — cần chọn representation tối thiểu phù hợp pháp lý.

### 15.2. Xóa hot table không xóa hết mọi bản sao

Sau khi dọn `outbox_events`:

```text
outbox hot table          : đã xóa payload
broker Ready/Unacked/DLQ : có thể còn bản message
archive/object storage   : có thể còn bản đã sao lưu
application logs/traces  : có thể ghi payload/headers
database backups         : có thể chứa trạng thái cũ
analytics/warehouse      : có thể đã nhập sự kiện
```

Retention và erasure phải được quản lý **cho từng hệ thống**, theo nghĩa vụ pháp lý và hợp đồng dữ liệu. DDL `DELETE` trên PostgreSQL không tự truyền yêu cầu xóa đến RabbitMQ, backups, object storage hoặc downstream consumers.

### 15.3. Legal hold và incident hold

Nếu một business operation đang bị tranh chấp, operator có thể đặt hold:

```text
hold reason = PAYMENT_DISPUTE
scope = tenant-a / evt-pay-501 / order-payment-projector
approval = incident or legal owner
released_at = NULL
```

Cleanup dừng xóa row tương ứng cho tới khi hold được release và retention conditions đủ. Nhưng legal hold cần được quản lý **trong hệ thống có authority/audit phù hợp**, không cho mọi developer hoặc tenant tự đặt hold vô hạn.

Các trường còn cần tùy tổ chức: `ticket_id`, `approved_by`, `expires_on` nếu được phép, review cadence, archive reference, immutable audit. Nếu hold là yêu cầu pháp lý, không đặt `expires_on` tự động kết thúc mà không có phê duyệt.

### 15.4. Multi-tenant policies

Một tenant có thể yêu cầu retention lâu hơn cho financial evidence; tenant khác ưu tiên giảm PII. Dedupe key `(tenant_id, consumer_name, event_id)` giúp tránh nhầm một event ID giống nhau giữa tenants; nhưng phải xác minh `tenant_id` từ nguồn đáng tin cậy.

Không để một tenant gửi replay event của tenant khác qua routing key hợp lệ rồi đánh dấu operation sai. Permissions/vhost, producer identity, message signature/schema, DB row ownership và redrive authorization đều cần kiểm tra.

### 15.5. Không làm “right to erase” phá toàn bộ invariant

Nếu dữ liệu cần xóa vì privacy obligation trong khi hệ thống còn nghĩa vụ tránh thu tiền hai lần:

- Xác định **dữ liệu nào** có thể xóa ngay (raw payload, display fields).
- Dữ liệu nào cần giữ vì nghĩa vụ hợp pháp (business transaction reference, minimal tombstone).
- Cách giới hạn truy cập, mã hóa/pseudonymize hoặc tách storage theo retention class.
- Cách chứng minh một replay cũ không gây side effect, hoặc từ chối event ngoài cutoff.

Quy định cụ thể phụ thuộc pháp luật, hợp đồng và ngành; mô hình kỹ thuật không thay cho thẩm định pháp lý/tuân thủ của tổ chức.

## 16. Quan sát và runbook: đừng biến retention thành một job chạy thầm lặng

### 16.1. Metrics nên tách theo chức năng

| Nhóm | Metric hoặc tín hiệu minh họa | Điều cần phát hiện |
|---|---|---|
| Producer outbox | `outbox_pending_count`, `outbox_oldest_pending_age_seconds` | Events chưa được publish quá SLA |
| Claim/lease | `outbox_inflight_expired_lease_count` | Worker chết, broker chậm hoặc dispatcher bị kẹt |
| Confirm | `outbox_confirm_ack_total`, `outbox_confirm_nack_total`, `outbox_confirm_unknown_total` | Kết quả publish, retry/duplicate risk |
| Routing | `outbox_unroutable_total` | Exchange/binding/vhost bị sai dù broker có confirm |
| Cleanup outbox | `outbox_confirmed_cleanup_eligible_count`, `outbox_cleanup_deleted_total` | Backlog đã đủ điều kiện nhưng chưa được dọn |
| Archive | `outbox_archive_lag_seconds`, `outbox_archive_verification_failed_total` | Không thể xóa row vì archive chưa an toàn |
| Inbox | `inbox_duplicate_event_total`, `inbox_operation_duplicate_total` | Bản trùng đến từ RabbitMQ/replay |
| Collision | `inbox_event_identity_conflict_total` | Event ID bị tái sử dụng với payload khác |
| Retention | `inbox_cleanup_eligible_count`, `inbox_cleanup_deleted_total` | Job purge có hoạt động đúng không |
| Holds | `retention_active_hold_count`, `retention_hold_oldest_age_seconds` | Holds không được review/release |
| Policy | `replay_rejected_outside_horizon_total` | Event quá cũ đang được phát lại |
| Database | Lock waits, dead tuples, autovacuum lag, WAL/replica lag | Cleanup gây áp lực vận hành |
| RabbitMQ | Ready/Unacked, redelivery, DLQ oldest age, quorum health | Broker còn bản cũ và có thể gửi lại |

Các tên ở bảng là **tên do ứng dụng/monitoring chủ động instrument**, không khẳng định RabbitMQ hoặc Spring AMQP có sẵn đúng metric đó. Dùng labels cardinality thấp (service, event type, tenant tier hoặc shard khi số lượng kiểm soát được); không dùng mỗi `eventId` làm một label Prometheus.

### 16.2. SQL kiểm tra backlog theo trạng thái

```sql
-- Dành cho DB LAB hoặc scheduled diagnostics có budget.
SELECT status,
       COUNT(*) AS rows,
       MIN(created_at) AS oldest_created_at
FROM outbox_events
GROUP BY status
ORDER BY status;

SELECT COUNT(*) AS overdue_pending
FROM outbox_events
WHERE status = 'PENDING'
  AND created_at < clock_timestamp() - INTERVAL '15 minutes';

SELECT COUNT(*) AS expired_leases
FROM outbox_events
WHERE status = 'IN_FLIGHT'
  AND lease_expires_at < clock_timestamp();

SELECT COUNT(*) AS confirmed_ready_for_cleanup
FROM outbox_events
WHERE status = 'CONFIRMED'
  AND safe_delete_after < clock_timestamp()
  AND archived_at IS NOT NULL;
```

Trên bảng hàng trăm triệu rows, `COUNT(*)` và group-by liên tục có thể tốn tài nguyên; dùng cached rollups, index-compatible sampling hoặc exporter phù hợp. Số `confirmed_ready_for_cleanup` ở ví dụ **chưa trừ các retention holds**; không dùng nó trực tiếp làm lệnh DELETE.

### 16.3. SQL kiểm tra inbox/holds

```sql
SELECT COUNT(*) AS inbox_past_retention_date
FROM processed_inbox
WHERE safe_delete_after < clock_timestamp();

SELECT COUNT(*) AS active_inbox_holds
FROM inbox_retention_holds
WHERE released_at IS NULL;

SELECT tenant_id, consumer_name, event_id,
       safe_delete_after
FROM processed_inbox
WHERE safe_delete_after < clock_timestamp()
ORDER BY safe_delete_after
LIMIT 20;
```

Danh sách 20 rows là **candidates sơ bộ**, chưa tính holds và archive policy. Nếu đang điều tra một `eventId` cụ thể, đọc thêm operation ledger, DLQ/replay logs và nguồn event; không chỉ xem `processed_at` để quyết định xóa.

### 16.4. Runbook: outbox PENDING 60 ngày

1. Xác định row `PENDING` có phải event cần publish thật hay event đã bị business cancel theo contract được audit.
2. Kiểm tra exchange/routing key/vhost, producer identity và queue bindings; dùng mandatory returns và confirms đúng.
3. Kiểm tra broker alarms, queue leaders/quorum, publisher blocked/flow, network timeout.
4. Xác minh dispatcher claim/lease, retry count, last error và khả năng DB write sau confirm.
5. Nếu publisher confirm đã mất, **retry cùng `eventId`**, không tự sinh event ID khác.
6. Nếu payload invalid, chuyển **`QUARANTINED`** có lý do và yêu cầu sửa schema/reconciliation; đừng DELETE.
7. Sau khi confirm hợp lệ, đặt retention timestamp và archive policy; chỉ từ đó mới được xem xét cleanup.

**Tuyệt đối không** chạy `DELETE WHERE created_at < ...` cho cả outbox để chữa báo động dung lượng. Đó có thể là hành vi làm mất event của nhiều giao dịch đã commit.

### 16.5. Runbook: DLQ replay sau khi dedup retention hết

1. Xác nhận operator có **quyền replay**, lý do và batch size.
2. Tra cứu inbox marker, operation ledger/tombstone và last business state.
3. Nếu marker đã bị dọn, **không** mặc định event là mới; quyết định có đủ operation ledger/guard để tiếp nhận hay không.
4. Nếu không còn chứng cứ để idempotent an toàn, đưa qua **manual reconciliation** thay vì redrive trực tiếp.
5. Nếu vẫn đủ điều kiện, tạo hold/gia hạn retention **trước khi phát lại** (theo transaction/gate phần 11.4).
6. Publish theo batch có publisher confirms, mandatory returns, rate limit; giữ original event/operation ID cho cùng intent.
7. Theo dõi consumer duplicate/no-op/actual transition, update runbook và release hold có phê duyệt.

Nếu event đã bị mất giá trị nghiệp vụ (OTP quá hạn, order đã hủy, payment đã refunded), việc giữ được dedup key **không tự động cho phép** apply replay. Consumer vẫn cần business state/version/deadline checks.

### 16.6. Runbook: thay retention từ 30 lên 180 ngày

```text
Prepare:
  - liệt kê source replay, active DLQs, partitions, backups
  - đánh giá những markers 31..180 ngày đã bị xóa chưa
  - freeze cleanup theo phạm vi
  - tính disk/cost, privacy/legal impact

Migrate:
  - gia hạn safe_delete_after/holds cho rows còn tồn tại
  - bổ sung tombstone/ledger nếu cần
  - chuẩn hóa replay approval và time-of-event validation

Verify:
  - chạy cleanup dry-run, đảm bảo không chọn rows mới gia hạn
  - test duplicate replay, business effect vẫn một lần
  - mở lại cleanup và nới replay window theo thứ tự
```

**Khoảng dữ liệu đã bị xóa** không thể sửa bằng cách update rows còn lại. Khi thiếu chứng cứ, cần đối chiếu với archive/operation ledger hoặc giới hạn replay của các mốc cũ.

### 16.7. Khi cleanup làm chậm consumer

Kiểm tra transaction duration, autovacuum, index bloat, locks, WAL, replication lag, query plans và I/O. Giảm batch size/cadence, tách giờ dọn, tăng replica/capacity hợp lý, hoặc xét partition/archival sau khi xử lý **global uniqueness**. Đừng tạm vô hiệu hóa unique inbox constraint để tăng throughput vì nó chính là lớp bảo vệ race.

## 17. Bài lab PostgreSQL + RabbitMQ: kiểm chứng thời gian lưu

### 17.1. Điều kiện chuẩn bị

Chỉ thực hiện trên **database/vhost lab cô lập**, dùng payload giả, không có payment/tenant thật và không xóa row production. Có thể dùng PostgreSQL cục bộ và RabbitMQ Java/Spring AMQP của bài. Cấu trúc bảng từ phần 5, 11 và 12 là cơ sở.

Trước khi thử, cần:

- Chuẩn bị một producer có transactional outbox và dispatcher với confirms, returns, lease token.
- Chuẩn bị một consumer có transactional inbox `(tenant,consumer,eventId)`, cùng business update và ACK sau DB commit.
- Tạo một DLQ/parking queue lab và một cơ chế replay có approvals/hold.
- Có quyền xem SQL state, RabbitMQ Management UI và application metrics.
- Ghi lại thời điểm tạo event, publish, confirm, consumer commit, manual replay và cleanup.

Không thực hiện crash/kill, revoke permissions, drop partition hoặc giảm disk trên broker/DB dùng chung; chỉ mô phỏng các failure windows trong lab.

### 17.2. Test A — Duplicate trong retention window

1. Publish `evt-demo-1` với operation `demo-op-1`.
2. Consumer ghi inbox và business effect trong một DB transaction, rồi ACK.
3. Publish lại cùng event với **cùng event ID, operation ID và payload**.
4. Consumer thấy unique inbox, đối chiếu fingerprint, COMMIT no-op rồi ACK.
5. Query business counter/state.

**Kỳ vọng:** RabbitMQ có thể deliver hai lần, nhưng business transition chỉ **một lần**. `safe_delete_after` của dấu inbox không được rút ngắn chỉ vì bản duplicate vừa đến.

### 17.3. Test B — Xóa dedup quá sớm gây lỗi

Để nhìn rõ nguy cơ mà không cần dùng payment thật, tạo **một bảng đếm giả lập**:

```sql
CREATE TABLE IF NOT EXISTS retention_lab_counter (
    id TEXT PRIMARY KEY,
    applied_count INTEGER NOT NULL DEFAULT 0
);
INSERT INTO retention_lab_counter(id)
VALUES ('demo-counter')
ON CONFLICT (id) DO NOTHING;
```

Trong **một transaction lab**, khi `INSERT processed_inbox` có `eventId=evt-demo-2` thành công thì `UPDATE retention_lab_counter SET applied_count=applied_count+1` rồi COMMIT. Gửi lại event khi inbox còn → không UPDATE.

Sau đó trong **DB lab riêng**, cố ý xóa **duy nhất marker của `evt-demo-2`** rồi gửi lại event:

```sql
-- CỐ Ý LÀM SAI CHỈ TRÊN DB LAB.
DELETE FROM processed_inbox
WHERE tenant_id='tenant-demo'
  AND consumer_name='retention-demo'
  AND event_id='evt-demo-2';
```

**Kỳ vọng:** consumer không còn thấy marker; nếu business effect chỉ là phép cộng và **không có ledger/invariant khác**, counter sẽ tăng lần hai. Đây là bằng chứng rằng **xóa dấu dedup là thay đổi semantics**, không chỉ dọn ổ đĩa.

### 17.4. Test C — Business operation ledger chặn replay sau khi xóa inbox

Lặp lại B với hai keys:

```text
eventId=evt-demo-3
businessOperationId=reservation-demo-3
```

Giữ business operation ledger `(tenant,operationId)` dù xóa inbox marker. Khi gửi lại event cũ, consumer có thể thấy inbox INSERT mới nhưng **operation ledger đã có**, nên không cập nhật business counter nữa.

**Kỳ vọng:** counter giữ nguyên. Phải xác minh operation type/aggregate/payload identity, không tự coi bất cứ operation ID trùng nào là hợp lệ. Với một consumer khác có side effect riêng, operation ledger này có thể **không đủ**, nên test cần ghi rõ scope.

### 17.5. Test D — Outbox PENDING quá tuổi không được cleanup

Trong DB lab, tạo một outbox row với:

```text
status = PENDING
created_at = 120 ngày trước
published_confirmed_at = NULL
safe_delete_after = NULL
```

Chạy **dry-run cleanup** từ phần 12: row không được chọn, vì `status != CONFIRMED`. Chạy dispatcher/repair routing thích hợp, để broker nhận publish confirm hợp lệ, rồi chỉ khi đó mới đặt `published_confirmed_at` và `safe_delete_after`.

**Kỳ vọng:** tuổi cao làm tăng alert/lag nhưng không xóa nghĩa vụ publish. Nếu job nào đó xóa row chỉ theo `created_at`, test phải fail.

### 17.6. Test E — Confirm bị mất, dispatcher retry cùng ID

1. Tạo outbox event `evt-demo-4` và claim token A.
2. Mô phỏng broker đã nhận publish nhưng dispatcher **không ghi được** kết quả `CONFIRMED` vào DB.
3. Cho lease hết hạn; worker B claim lại với token B.
4. Worker B publish lại với `eventId=evt-demo-4`.
5. Consumer nhận một hoặc hai copies, dùng inbox/operation ledger để chỉ áp dụng effect một lần.
6. Cho worker A cố cập nhật outbox bằng token cũ.

**Kỳ vọng:** `UPDATE ... WHERE claim_token=A` của A tác động **0 hàng**, không ghi đè trạng thái B. Business effect một lần mặc dù broker đã có thể nhận hai publishes.

### 17.7. Test F — CONFIRMED nhưng chưa archive

Chuẩn bị một outbox row lab với:

```text
status=CONFIRMED
published_confirmed_at != NULL
safe_delete_after < now()
archived_at = NULL
```

Với policy cleanup yêu cầu archive, row **không** được xóa. Sau khi archive job đánh dấu `archived_at` chỉ sau khi kiểm chứng dữ liệu lưu bền, row mới có thể đủ điều kiện batch cleanup — trừ khi còn retention hold.

**Kỳ vọng:** trạng thái broker confirm và việc archive hoàn tất là **hai bằng chứng khác nhau**, không dùng cái này thay cái kia.

### 17.8. Test G — Hold bảo vệ inbox trong lúc replay

Hai database sessions trên **DB lab**:

1. Session A: `BEGIN`, `SELECT ... FOR UPDATE` khóa đúng inbox row, `UPDATE safe_delete_after` gia hạn, tạo hold.
2. Trước khi A commit, session B chạy batch cleanup với `FOR UPDATE SKIP LOCKED`.
3. B **không xóa** row A đang lock.
4. A COMMIT; B chạy lại cleanup, thấy hold active hoặc mốc delete đã gia hạn nên vẫn bỏ qua.

**Kỳ vọng:** replay approval chỉ hoàn tất khi hold và retention update đã COMMIT, sau đó tool mới được publish. Nếu row đã bị cleanup từ trước, session A phải phát hiện **không còn row** và chặn replay theo đường mặc định.

### 17.9. Test H — Thay chính sách DLQ từ 30 lên 120 ngày

1. Chọn một tập dữ liệu giả định có inbox markers đang giữ 45 ngày.
2. Mô phỏng đề xuất replay 120 ngày; **chưa bật replay**.
3. Freeze cleanup của scope, gia hạn `safe_delete_after` và/hoặc tạo tombstones.
4. Dùng dry-run kiểm tra những markers thuộc mốc 31–120 ngày không được chọn xóa.
5. Nếu thiếu markers đã bị xóa, đánh dấu cần reconciliation/không tự replay.
6. Chỉ mở cửa replay 120 ngày khi kiểm chứng correctness.

**Kỳ vọng:** chính sách mới được mở rộng **sau** lớp chống trùng, không ngược lại.

### 17.10. Test I — Partition/drop và uniqueness

Thiết kế staging có event `evt-demo-5` được xử lý vào **tháng A**, rồi cùng event ID bị replay vào **tháng B**. Nếu inbox chỉ có unique trong mỗi monthly partition, cả hai inserts có thể không conflict. Thử một thiết kế có **global dedup key registry** hoặc operation ledger không partition theo thời gian để đảm bảo thử lại không tạo effect lặp.

**Kỳ vọng:** kiến trúc được kiểm tra bằng **duplicate crossing retention/partition boundary**, không chỉ bằng hàng nghìn message gửi trong cùng ngày.

### 17.11. Bảng ghi kết quả

| Test | Invariant cần đạt |
|---|---|
| A | Duplicate trong retention → không business effect lần hai |
| B | Xóa dấu quá sớm và thiếu guard khác → **tái hiện nguy cơ effect lặp** |
| C | Business operation ledger còn giữ → không apply trùng sau inbox cleanup |
| D | `PENDING` cũ → cảnh báo, **không xóa** |
| E | Confirm UNKNOWN + lease stale → at-least-once publish, idempotent consumer |
| F | `CONFIRMED` nhưng chưa archive → chưa đủ điều kiện cleanup |
| G | Hold + row lock → cleanup không cướp mất marker trước replay |
| H | Nới replay horizon → gia hạn dedup trước khi mở replay |
| I | Duplicate xuyên partitions → không phá global uniqueness |

**Tiêu chí học tập:** phải giải thích được **vì sao** mỗi guard tồn tại và điều gì hỏng nếu bỏ nó. Không chỉ đo queue Ready giảm hay số rows dọn được; hãy đo cả **business effect count, publish confirmations, duplicate detections và replay policy decisions**.

## 18. Tự đánh giá và bài tập thiết kế

### 18.1. Câu hỏi tình huống có đáp án

**Câu 1.** RabbitMQ main queue đặt `x-message-ttl=7 ngày`. Inbox dedup TTL cũng 7 ngày là đủ chưa?

**Đáp án:** **Chưa chắc.** Event có thể được giữ trong outbox trước publish, bị chuyển sang DLQ lâu hơn, được operator replay hoặc được source backfill gửi lại. Cần tính horizon trên **tất cả đường phát lại hợp lệ** và business operation ledger.

**Câu 2.** Consumer đã xử lý `evt-1` thành công vào ngày 1, lưu inbox 30 ngày. DLQ cho phép replay đến ngày 90. Điều gì xảy ra khi replay vào ngày 60?

**Đáp án:** Nếu không có guard nào khác, inbox marker đã mất, consumer có thể thực hiện business effect lần hai. Giải pháp là gia hạn dedup, giữ tombstone/operation ledger hoặc **chặn replay ngoài supported horizon**.

**Câu 3.** Một Redis lock có TTL 30 giây, còn PostgreSQL transaction có thể chạy 50 giây. Lock đó có đủ làm khóa chống trùng lâu dài?

**Đáp án:** Không. Lock có thể hết hạn khi transaction chưa xong; worker thứ hai nhận quyền. Nó cũng không chứng minh success sau khi transaction commit. Cần unique DB key/transactional inbox và có thể thêm lease/fencing cho workflow chạy dài.

**Câu 4.** Outbox row `PENDING` đã 120 ngày, cleanup job muốn xóa để giảm disk. Có an toàn không?

**Đáp án:** Không nếu đó là event vẫn có nghĩa vụ publish. `PENDING` nghĩa là chưa có broker confirm thành công; row cũ phải được cảnh báo/repair/compensate theo contract, không tự xóa theo tuổi.

**Câu 5.** `RabbitTemplate.send()` trả về không exception. Có được set outbox `CONFIRMED` ngay không?

**Đáp án:** Không. Cần **publisher confirm tương ứng** và, nếu contract yêu cầu một queue nhận, **mandatory return handling**. Gọi send không chứng minh broker đã nhận trách nhiệm với message.

**Câu 6.** Publisher confirm ACK nhưng message bị `basic.return(NO_ROUTE)`. Có nên cleanup outbox?

**Đáp án:** Không. Broker confirm có thể đi cùng publish không route được. Với requirement phải vào queue, đó là `UNROUTABLE`; giữ row, sửa binding/routing, retry có kiểm soát.

**Câu 7.** Broker nhận publish, dispatcher chết trước khi update `CONFIRMED`. Worker mới làm gì?

**Đáp án:** Claim lại row khi lease hết hạn và retry **cùng event ID**, chấp nhận có thể tạo duplicate. Consumer downstream cần inbox/operation idempotency. Không xóa row khi kết quả chưa được lưu chắc chắn.

**Câu 8.** Worker A giữ token A, lease hết hạn; B claim token B. Khi confirm muộn của A tới, A có được mark `CONFIRMED` không?

**Đáp án:** Với mô hình này, **không** nếu `claim_token` đã là B. Guarded `UPDATE WHERE claim_token=A` phải tác động 0 hàng. Có thể broker đã nhận bản A, nên B vẫn có thể publish duplicate; đó là lý do downstream idempotency.

**Câu 9.** Khi outbox `CONFIRMED`, có được kết luận consumer B đã commit database chưa?

**Đáp án:** Không. Publisher confirms và consumer ACK độc lập. Cần completion event, business state/status query hoặc reconciliation để xác nhận downstream outcome.

**Câu 10.** Vì sao `SKIP LOCKED` giúp scale outbox mà vẫn có thể làm sai per-order ordering?

**Đáp án:** Dispatcher B có thể bỏ qua row version 1 đang bị A lock rồi claim/publish version 2. Cần serialization theo aggregate/version và không dispatch version sau khi version trước chưa confirmed.

**Câu 11.** PostgreSQL `processed_inbox` partition theo `processed_at` từng tháng, mỗi partition unique `eventId`. Có bảo vệ duplicate xuyên nhiều tháng không?

**Đáp án:** Không mặc định. Parent-level unique constraint phải đáp ứng giới hạn partition key; unique riêng từng tháng không ngăn cùng event ID trong tháng khác. Cần global key table, partition scheme phù hợp hoặc business cutoff/ledger rõ.

**Câu 12.** Một inbox row đã hết `safe_delete_after` nhưng đang có legal hold `released_at=NULL`. Cleanup được xóa không?

**Đáp án:** Không. Điều kiện phải bao gồm **không có active hold**. Khi release hold cũng vẫn cần kiểm tra mốc retention và bằng chứng archival/operation ledger.

**Câu 13.** Operator định replay event rồi mới tạo retention hold. Có race không?

**Đáp án:** Có. Cleanup có thể xóa marker giữa hai bước. Phải tạo hold/gia hạn retention trước khi replay, phối hợp trên cùng row/cleanup gate hoặc barrier. Nếu marker đã bị xóa, không tự replay theo luồng thông thường.

**Câu 14.** Outbox `CONFIRMED` đã qua mốc cleanup, nhưng archive chưa xác minh. Được xóa không?

**Đáp án:** Trong policy yêu cầu archive của bài, **không**. Chỉ xóa khi `archived_at` đã được ghi sau integrity verification và không có holds. Nếu tổ chức không yêu cầu archive, đó phải là policy khác có phê duyệt.

**Câu 15.** Một bản `PaymentCaptured` đã bị xóa khỏi inbox 1 năm nhưng operation ledger còn `payop-501`. Replay cùng operation nên làm gì?

**Đáp án:** Tra operation ledger, xác minh tenant, aggregate, type, amount/currency/provider reference, kết quả rồi trả **duplicate/no-op** nếu đúng cùng ý định. Không tạo thêm charge hoặc business update; khi thiếu bằng chứng cần reconciliation.

**Câu 16.** Hash payload đã được lưu, vậy toàn bộ row inbox có thể giữ vô hạn và được coi không chứa PII?

**Đáp án:** Không. Event ID/operation ID và hash có thể vẫn liên kết tới cá nhân. Retention và privacy classification phải dựa trên dữ liệu thực, khả năng re-identification, quyền truy cập và pháp luật.

**Câu 17.** Dọn 10 triệu inbox rows bằng một `DELETE` có thể làm server chậm vì sao?

**Đáp án:** WAL, MVCC dead tuples, index bloat, locks, replication lag và autovacuum. Nên xóa theo batch có giới hạn, đo I/O/latency và chỉ partition/drop khi chứng minh được uniqueness/holds/retention.

**Câu 18.** Message được broker delivery ba lần nhưng business database chỉ commit một lần. Có nhất thiết là lỗi hệ thống không?

**Đáp án:** Không. RabbitMQ có thể giao lại sau mất ACK hoặc publisher phát bản trùng khi confirm thất lạc. Mục tiêu là **business effect idempotent**, không phải tuyệt đối một lần delivery.

### 18.2. Bài tập thiết kế: một hệ thống đặt hàng có hai replay windows

Một nền tảng bán hàng có:

```json
{
  "eventId": "evt-order-784",
  "operationId": "payment-op-784",
  "tenantId": "tenant-shop",
  "aggregateId": "ORD-784",
  "aggregateVersion": 4,
  "eventType": "PaymentCaptured"
}
```

Điều kiện giả định:

- Producer có outbox `PENDING` khi RabbitMQ unavailable, chưa có hard deadline xóa.
- Main RabbitMQ queue có thể backlog tối đa 3 ngày.
- Consumer retry tối đa 2 ngày trước khi chuyển terminal DLQ.
- Terminal DLQ cho phép manual replay trong 60 ngày kể từ lúc dead-letter.
- Payment operation ledger phải tồn tại theo nghĩa vụ kế toán dài hơn inbox.
- SRE muốn cleanup inbox/outbox hằng giờ bằng batch 500 rows.
- Một nhóm sản phẩm muốn mở DLQ replay từ 60 lên 180 ngày sau sáu tháng vận hành.

**Yêu cầu thiết kế:**

1. Định nghĩa replay horizon và mốc `safe_delete_after` cho inbox; ghi rõ nguồn thời gian và biên an toàn.
2. Nêu điều kiện nào cho phép dọn outbox `CONFIRMED` và vì sao `PENDING` 200 ngày không được xóa.
3. Thiết kế `claim_token` và lease để hai dispatchers không overwrite cùng row khi confirm muộn.
4. Chỉ ra nơi cần unique `eventId` và nơi cần unique `operationId`.
5. Dựng flow manual replay có hold/batch throttle và nếu marker đã bị xóa thì phải làm gì.
6. Đề xuất cách archive, bảo vệ dữ liệu nhạy cảm và global uniqueness khi phân vùng PostgreSQL theo thời gian.
7. Định nghĩa dashboard/cảnh báo đủ phát hiện backlog, unknown confirms, retention holds và replay ngoài horizon.

**Gợi ý hướng giải:** use-case payment yêu cầu business operation ledger bền vững; producer outbox giữ row cho đến confirm hợp lệ; consumer inbox bảo vệ event-level duplicate; cho manual replay 60 ngày **sau khi event chết ở DLQ** nghĩa là cần tính cả thời gian trước khi vào DLQ, không chỉ 60 ngày từ ngày event được tạo. Khi tăng lên 180 ngày phải **gia hạn lớp dedup trước**, kiểm tra markers đã bị cleanup và dùng reconciliation với operation ledger cho phần dữ liệu thiếu.

### 18.3. Bài tập đọc code: phát hiện ba lỗi retention

```java
// CỐ Ý SAI — chỉ để thảo luận:
void publishAndForget(OutboxRow row) {
    rabbitTemplate.convertAndSend(
        row.exchange(), row.key(), row.payload()
    );
    outboxRepository.deleteById(row.id()); // A
}

void process(Event e) {
    if (!redis.setIfAbsent(e.eventId(), "1", 30)) {
        return;
    }
    businessRepository.apply(e);           // B
}

void nightlyCleanup() {
    inboxRepository.deleteOlderThanDays(7);  // C
}
```

**Nhận diện lỗi:**

- **A:** xóa outbox khi chưa có publisher confirms/returns và DB state chưa chắc phản ánh broker receipt.
- **B:** khóa Redis có TTL 30 (giả định giây) không cùng transaction với business repository; crash hoặc lock expiry có thể mất/nhân đôi effect.
- **C:** dọn inbox theo tuổi cứng 7 ngày mà không so replay horizon, holds, business operation ledger hay manual replay window.

**Sửa:** dùng outbox state/lease/confirms, transactional inbox và business operation ledger với unique DB constraints, `safe_delete_after`, hold/cleanup gate và audit. Không cố chữa A/B/C chỉ bằng tăng timeout hoặc số consumer threads.

## 19. Checklist production, tài liệu tham khảo và kết luận

### 19.1. Checklist phạm vi và hợp đồng retention

- [ ] Đã định nghĩa **event ID**, **business operation ID**, consumer scope và tenant scope rõ ràng.
- [ ] Dấu inbox được commit cùng business update; distributed lock TTL không bị nhầm thành processed marker.
- [ ] Có replay horizon rõ ràng cho producer retry, broker backlog, consumer retry, DLQ redrive, manual backfill và stream offsets.
- [ ] Khi các đường đi tuần tự, tính đủ tổng delay; khi độc lập, lấy upper bound phù hợp rồi cộng biên an toàn.
- [ ] Policy có mốc tuyệt đối `safe_delete_after` hoặc guard tương đương, không chỉ `processed_at < now()-N`.
- [ ] Nếu replay không giới hạn, có **business tombstone/operation ledger dài hạn** hoặc cơ chế từ chối/reconcile replay ngoài supported horizon.
- [ ] Inbox retention khác business operation ledger retention; không xóa cả hai khi vẫn còn khả năng cùng operation quay lại.
- [ ] Đã cân nhắc fingerprint/payload conflict, tenant authorization và quyền replay, không coi mọi ID trùng là duplicate hợp lệ.
- [ ] Thay đổi replay window được triển khai **sau khi gia hạn dedup/tombstones**, không mở rộng khả năng replay trước.

### 19.2. Checklist transactional outbox

- [ ] Business update và `INSERT outbox` xảy ra **trong cùng DB transaction**.
- [ ] Mỗi event có `eventId` ổn định qua confirm timeout và republish.
- [ ] `PENDING`, `IN_FLIGHT`, `CONFIRMED`, `QUARANTINED` có nghĩa và runbook riêng.
- [ ] Claim bằng DB transaction ngắn, dùng `FOR UPDATE SKIP LOCKED`, lease/claim token và bounded batch.
- [ ] Không giữ row lock/DB transaction mở trong lúc đợi RabbitMQ publish confirms.
- [ ] Publisher dùng correlated confirms và mandatory returns khi phải bảo đảm route tới queue.
- [ ] `CONFIRMED` chỉ được ghi sau broker ACK đúng publish attempt, **không có return** và DB update token hợp lệ.
- [ ] Publisher timeout/connection loss được ghi **UNKNOWN**, retry có backoff với cùng event ID, downstream idempotent.
- [ ] Không xóa `PENDING`, `IN_FLIGHT`, `QUARANTINED` theo `created_at` khi chưa có state transition/cancellation chính thức.
- [ ] Outbox `CONFIRMED` chỉ cleanup sau mốc `safe_delete_after`, holds released và archive verified nếu policy yêu cầu.
- [ ] Per-aggregate ordering được bảo vệ khi nhiều dispatchers dùng `SKIP LOCKED`.

### 19.3. Checklist dọn dữ liệu an toàn

- [ ] Cleanup có **dry-run, batch size, rate limit, pause switch, metrics, audit và rollback/recovery plan**.
- [ ] Inbox cleanup kiểm tra mốc retention và active holds, có chính sách cho event cũ được replay sau đó.
- [ ] Manual redrive đăng ký retention hold/gia hạn `safe_delete_after` **trước khi publish**, phối hợp với cleanup row lock hoặc barrier.
- [ ] Nếu marker đã bị xóa, manual replay được chặn hoặc chuyển sang reconciliation với operation ledger.
- [ ] Partitioning không phá unique key xuyên thời gian; kiểm tra giới hạn unique/partition key của PostgreSQL.
- [ ] Không drop partition chứa `PENDING`, `UNKNOWN`, legal holds hoặc records chưa an toàn để xóa.
- [ ] Autovacuum, WAL, replication lag, dead tuples và index bloat được theo dõi sau batch cleanup.
- [ ] Archive có integrity verification, encryption, access control, retention và recovery test.
- [ ] Raw payload, logs, backups, DLQ và downstream stores có retention riêng; xóa hot DB không được coi là xóa mọi bản sao.
- [ ] HMAC/hash/event IDs được phân loại dữ liệu nhạy cảm phù hợp; có rotation/migration strategy nếu dùng tokenized keys.

### 19.4. Checklist kiểm thử và vận hành RabbitMQ

- [ ] Đã tái hiện publisher confirm UNKNOWN, dispatcher crash trước/sau confirm, expired lease và stale claim token.
- [ ] Đã thử duplicate trong retention, duplicate sau marker cleanup, và operation ledger bảo vệ được đúng phạm vi.
- [ ] Đã thử outbox PENDING lâu ngày không bị xóa, CONFIRMED chưa archive không được xóa.
- [ ] Đã thử manual replay hold cạnh tranh với cleanup và thay đổi replay horizon.
- [ ] Đã thử event ID lặp qua ranh giới partition/tháng và phát hiện payload conflict.
- [ ] Có dashboard producer outbox, consumer inbox, RabbitMQ Ready/Unacked/DLQ/Redelivery, broker alarms và quorum health.
- [ ] Không nhầm RabbitMQ message TTL, queue `x-expires`, stream retention với dedup/business ledger retention.
- [ ] Có runbook riêng cho pending outbox quá SLA, unknown confirms, DLQ replay ngoài horizon và legal hold.
- [ ] Có security review cho tenant, broker vhost permissions, DB roles, PII masking, secret storage và manual redrive approvals.

### 19.5. Tài liệu chính thức và nguồn kiểm chứng

Các liên kết dưới đây dành cho việc đối chiếu **phiên bản RabbitMQ, Spring AMQP và PostgreSQL thực tế**:

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): confirm ACK/NACK, mandatory returns, consumer ACK và cửa sổ redelivery.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): lỗi mạng, publisher retransmission và nhu cầu consumer idempotency.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): chiến lược publisher confirms và bảo vệ dữ liệu khi gửi.
- [RabbitMQ — Time-to-Live and Expiration](https://www.rabbitmq.com/docs/ttl): message TTL, queue expiration, tác động lên từng queue và DLX.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-letter routing, rejected/expired messages, safety và các vòng DLX.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): replication, redelivery, delivery limit và at-least-once dead-lettering.
- [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams): append-only log, offsets và `max-age`/`max-length-bytes` retention theo segment.
- [Spring AMQP — RabbitTemplate / Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html): `CorrelationData`, mandatory returns, confirms future và callback.
- [Spring AMQP — Transactions](https://docs.spring.io/spring-amqp/reference/amqp/transactions.html): transactional listener/container và giới hạn transaction giữa DB/broker.
- [Spring Framework — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html): `@Transactional`, propagation, rollback và transaction boundaries.
- [PostgreSQL — INSERT / ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html): unique conflict handling cho inbox/operation IDs.
- [PostgreSQL — SELECT locking](https://www.postgresql.org/docs/current/sql-select.html): `FOR UPDATE SKIP LOCKED` phục vụ claim/cleanup theo batch.
- [PostgreSQL — DELETE](https://www.postgresql.org/docs/current/sql-delete.html): `DELETE ... USING ... RETURNING` và batch CTE.
- [PostgreSQL — Table Partitioning](https://www.postgresql.org/docs/current/ddl-partitioning.html): unique/primary key cần bao gồm partition key.
- [PostgreSQL — Routine Vacuuming](https://www.postgresql.org/docs/current/routine-vacuuming.html): MVCC dead tuples, autovacuum, reclaim và bloat.

Không có một con số retention chung do RabbitMQ quy định cho inbox/outbox. Đó là **hợp đồng ứng dụng** phụ thuộc cách publish, retry, redrive, business idempotency, archive và nghĩa vụ kiểm toán. Các câu SQL và code ở bài là minh họa kỹ thuật trên **database/vhost lab**; phải review schema, rollout/migration, load, security và failure handling trước khi triển khai thật.

### 19.6. Tóm tắt bằng sơ đồ quyết định

```mermaid
flowchart TD
    A["Có event đã COMMIT cùng business state?"] --> B[("Outbox PENDING")]
    B --> C["Dispatcher claim bằng lease/token"]
    C --> D{"Broker confirm ACK<br/>và không có mandatory return?"}
    D -->|Không/UNKNOWN| E["Giữ outbox, retry cùng eventId có backoff"]
    E --> C
    D -->|Có| F[("Outbox CONFIRMED")]
    F --> G{"Đã quá safe_delete_after?<br/>Không hold? Archive verified?"}
    G -->|Chưa| H["Tiếp tục giữ / giám sát"]
    G -->|Rồi| I["Cleanup confirmed theo batch"]
    B -.-> R["RabbitMQ deliver, redelivery, DLQ replay"]
    R --> J["Consumer transactional inbox + business ledger"]
    J --> K{"Còn replay horizon hoặc hold?"}
    K -->|Có| L["Giữ dedup key/tombstone"]
    K -->|"Không, có guard thay thế"| M["Có thể cleanup inbox theo batch"]
```

### 19.7. Kết luận

**Dấu chống trùng không được xóa chỉ vì đã “cũ”, và outbox không được xóa chỉ vì đã “gửi”.** Với RabbitMQ, delivery có thể được lặp do publisher confirm thất lạc, consumer ACK thất lạc, retry/DLX, quorum failover hoặc operator redrive. Thời gian lưu inbox phải gắn với **replay horizon được phép** và những business operations có thể tái xuất hiện.

Với **producer outbox**, giữ `PENDING/UNKNOWN` cho tới khi broker xác nhận publish hoặc workflow đi tới một kết quả terminal đã được audit; chỉ dọn `CONFIRMED` sau khi đủ retention, holds và archive. Với **consumer inbox**, commit dedup marker cùng business effect, duy trì một **business operation ledger/tombstone** khi cần bảo vệ side effect lâu hơn raw event history và phối hợp manual replay với cleanup.

Khi áp dụng cùng **unique constraints, publisher confirms/returns, manual hoặc Spring consumer ACK sau commit, idempotency, bounded retry, retention holds, safe batch cleanup và observability**, ứng dụng RabbitMQ/Java/Spring AMQP có thể vừa kiểm soát dung lượng lâu dài, vừa **không đánh đổi nhất quán nghiệp vụ lấy việc giảm số rows trong database**.
