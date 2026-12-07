# Đầu ra có giao dịch, ghi lặp an toàn và chống trùng

## 1. Vì sao một output có thể được ghi nhiều lần?

Trong **Dataflow Programming**, một event đi qua graph gồm source, operator có state và sink. Khi xử lý thành công, hệ thống cần ghi kết quả ra database, message broker, object storage hoặc một dịch vụ bên ngoài. Nếu lỗi xảy ra ở ranh giới giữa xử lý và ghi output, runtime thường retry để không làm mất dữ liệu.

Retry bảo vệ khả năng hoàn tất, nhưng có thể tạo bản ghi trùng. Ví dụ:

1. Worker nhận event `order-paid-17`.
2. Worker cập nhật doanh thu trong database.
3. Database commit thành công.
4. Worker chết trước khi xác nhận offset hoặc checkpoint.
5. Sau khi khôi phục, source phát lại event đó.
6. Worker cập nhật doanh thu lần nữa.

Nếu phép cập nhật là `total = total + amount`, doanh thu bị cộng hai lần. Nếu output là một bản ghi có khóa ổn định và thao tác upsert ghi cùng một giá trị, retry có thể an toàn hơn.

**Transactional output (đầu ra có giao dịch)**, **idempotent write (ghi có tính lặp an toàn)** và **deduplication (chống trùng)** là ba kỹ thuật liên quan nhưng có vai trò khác nhau:

- Transaction bảo đảm một nhóm thay đổi cùng commit hoặc cùng rollback trong một ranh giới được hỗ trợ.
- Idempotency bảo đảm thực hiện lại cùng một thao tác không tạo thêm tác động nghiệp vụ.
- Deduplication nhận diện một event/command đã được xử lý để không áp dụng nó lần nữa.

```mermaid
sequenceDiagram
    participant S as Source
    participant W as Dataflow worker
    participant DB as Sink database
    S->>W: Event E
    W->>DB: Update business state
    DB-->>W: Commit OK
    Note over W: Worker fails before checkpoint/ack
    S->>W: Replay event E
    W->>DB: Retry update
    Note over DB: Without idempotency, effect may be duplicated
```

Mục tiêu không phải là giả định mạng hoặc worker không bao giờ lỗi. Mục tiêu là thiết kế để hệ thống vẫn cho ra kết quả đúng khi một thao tác được gửi lại, phản hồi bị mất hoặc tiến trình khởi động lại giữa chừng.

## 2. Phân biệt delivery semantics

Ba mức delivery thường gặp:

| Semantics | Ý nghĩa | Rủi ro |
| --- | --- | --- |
| **At-most-once** | Một event được thử xử lý tối đa một lần; lỗi có thể làm mất event. | Có thể mất dữ liệu. |
| **At-least-once** | Hệ thống retry cho tới khi xác nhận; event có thể được giao nhiều lần. | Có thể tạo duplicate. |
| **Exactly-once** | Kết quả được phản ánh đúng một lần trong một phạm vi được định nghĩa. | Cần phối hợp transaction/state/source/sink; không phải bảo đảm toàn hệ thống tự động có. |

At-least-once thường là lựa chọn thực tế khi ưu tiên không mất event. Duplicate được xử lý bằng idempotency hoặc deduplication. At-most-once có thể phù hợp với telemetry không quan trọng nếu chấp nhận mất mẫu.

### 2.1. Exactly-once phải nêu rõ phạm vi

Một runtime có thể bảo đảm state trong pipeline được cập nhật đúng một lần khi khôi phục từ checkpoint. Điều đó không tự bảo đảm một lời gọi HTTP bên ngoài, email hoặc lệnh thanh toán chỉ xảy ra một lần.

Hãy luôn hỏi:

- Exactly-once đối với source offset, operator state hay sink output?
- Source và sink có tham gia cùng transaction không?
- Sink có hỗ trợ transaction/idempotency không?
- Nếu phản hồi commit bị mất, worker có thể xác định kết quả đã commit không?
- Khi replay sau thời gian dài, deduplication key còn được giữ không?

Một tuyên bố “exactly-once pipeline” mà không nêu ranh giới thường gây hiểu nhầm. Cần mô tả chính xác các thành phần và failure case được bảo vệ.

## 3. Failure window giữa xử lý, commit và acknowledgement

Một event thường đi qua các mốc:

```text
1. Read event from source
2. Apply operator/state update
3. Write output to sink
4. Commit sink transaction
5. Commit source offset/checkpoint
6. Acknowledge completion
```

Lỗi ở mỗi vị trí tạo tình huống khác nhau:

| Thời điểm lỗi | Điều có thể xảy ra khi retry | Biện pháp |
| --- | --- | --- |
| Trước khi ghi sink | Event được xử lý lại từ đầu. | Retry thường an toàn nếu chưa có side effect. |
| Trong transaction, trước commit | Transaction rollback hoặc connection bị đóng. | Sink phải xác định transaction chưa commit hoặc kiểm tra kết quả. |
| Sau commit, trước khi worker nhận phản hồi | Commit có thể đã thành công dù worker tưởng thất bại. | Idempotency key hoặc transaction ID có thể tra cứu. |
| Sau sink commit, trước source offset commit | Event được replay và sink có thể nhận lại. | Commit phối hợp hoặc sink idempotent/deduplicate. |
| Source offset commit trước sink commit | Event có thể bị bỏ qua sau restart dù output chưa bền vững. | Không commit offset sớm; phối hợp trong checkpoint/transaction. |
| Sau khi phát side effect ngoài nhưng trước ghi nhận hoàn tất | Side effect có thể bị gửi lại. | API idempotency, outbox/inbox hoặc compensation. |

Điểm khó nhất là **ambiguous outcome**: worker gửi lệnh commit, kết nối bị đứt trước khi nhận phản hồi. Worker không biết transaction đã commit hay chưa. Retry mù có thể nhân đôi tác động; bỏ retry có thể làm mất tác động nếu commit chưa xảy ra.

## 4. Transactional output và ranh giới atomicity

Transaction gom nhiều thao tác thành một đơn vị:

- Tất cả thay đổi được commit; hoặc
- Tất cả thay đổi bị rollback.

Ví dụ một event thanh toán có thể cần:

1. Đánh dấu event đã xử lý.
2. Cập nhật trạng thái đơn hàng.
3. Ghi bút toán doanh thu.
4. Ghi thông báo cần phát cho downstream.

Nếu các thay đổi này nằm trong cùng một database, có thể đặt chúng trong một transaction. Nếu chúng nằm ở nhiều hệ thống độc lập, một transaction database thông thường không tự bao phủ tất cả.

### 4.1. Atomicity không tự bao gồm source offset

Database transaction có thể commit business row và inbox row. Nhưng source broker offset thường thuộc một hệ thống khác. Nếu sink transaction commit trước rồi worker chết trước khi commit offset, event vẫn được replay. Inbox/dedup xử lý lần replay đó.

Một số nền tảng hỗ trợ transaction kết hợp output và offset trong cùng cơ chế checkpoint/transaction. Khi đó runtime có thể cung cấp bảo đảm mạnh hơn, nhưng phải tuân theo semantics, timeout và giới hạn của connector.

### 4.2. Transactional sink

Transactional sink thường có các bước:

1. Mở transaction hoặc tạo transaction ID.
2. Ghi các record output vào transaction.
3. Khi checkpoint/barrier thành công, commit transaction.
4. Nếu checkpoint thất bại, abort transaction.

Các transaction cần được liên kết với checkpoint hoặc epoch để tránh worker cũ commit sau khi worker mới đã tiếp quản. Sink phải có cơ chế fencing hoặc transaction ownership phù hợp.

### 4.3. Two-phase commit (2PC)

Two-phase commit phối hợp nhiều participant qua hai pha:

```mermaid
sequenceDiagram
    participant C as Coordinator
    participant A as Participant A
    participant B as Participant B
    C->>A: PREPARE
    C->>B: PREPARE
    A-->>C: READY
    B-->>C: READY
    C->>A: COMMIT
    C->>B: COMMIT
    Note over A,B: Both participants commit
```

Nếu participant không thể prepare, coordinator có thể yêu cầu abort. Sau khi tất cả participant báo sẵn sàng, coordinator ghi quyết định commit và yêu cầu các participant hoàn tất.

2PC có chi phí và rủi ro vận hành:

- Participant có thể giữ lock/resource trong lúc chờ quyết định.
- Coordinator trở thành thành phần quan trọng cần phục hồi.
- Transaction kéo dài có thể gây timeout và giảm throughput.
- Tất cả participant phải hỗ trợ giao thức và khôi phục trạng thái transaction.

Không nên tự triển khai 2PC bằng vài lệnh gọi API nếu các hệ thống không hỗ trợ prepare/commit bền vững.

## 5. Idempotency: thực hiện lại mà không nhân tác động

Một thao tác `f` là idempotent nếu áp dụng nhiều lần cùng input tạo cùng kết quả quan sát được như áp dụng một lần:

\[
f(f(x))=f(x)
\]

Ví dụ:

- Ghi `order.status = PAID` nhiều lần vẫn cho trạng thái `PAID`.
- Upsert bản ghi có cùng primary key và cùng payload có thể cho cùng trạng thái cuối.
- Đặt cấu hình `enabled = true` nhiều lần không làm tăng số lần kích hoạt.

Ngược lại:

- `balance = balance + 100` không idempotent.
- Tạo một invoice mới với ID ngẫu nhiên mỗi lần gọi không idempotent.
- Gửi email mỗi lần retry không idempotent.

### 5.1. Idempotent assignment và increment

| Thao tác | Idempotent? | Lý do |
| --- | --- | --- |
| `SET status = 'PAID'` | Có, nếu cùng entity/version và điều kiện hợp lệ. | Ghi cùng giá trị. |
| `SET balance = 500` | Có về phép gán, nhưng cần version để tránh ghi đè cập nhật mới hơn. | Cùng input cho cùng giá trị. |
| `balance = balance + 100` | Không. | Mỗi lần gọi cộng thêm. |
| `INSERT` với ID ngẫu nhiên | Không. | Retry có thể tạo row mới. |
| `UPSERT` với key ổn định | Có thể. | Cùng key cập nhật cùng logical record. |
| `DELETE WHERE id = ?` | Thường idempotent về trạng thái cuối. | Xóa lần nữa không thay đổi trạng thái đã xóa. |

Một thao tác có trạng thái cuối idempotent vẫn có thể tạo side effect lặp như trigger, audit event hoặc notification. Cần kiểm tra toàn bộ tác động quan sát được, không chỉ row cuối.

### 5.2. Idempotency key

Client hoặc producer tạo một khóa ổn định cho một ý định nghiệp vụ. Mọi lần retry cùng ý định phải gửi lại cùng khóa.

Ví dụ:

```text
tenant = tenant-8
operation = capture-payment
idempotencyKey = payment-command-901

First request:
  key=payment-command-901, amount=250000

Retry after timeout:
  key=payment-command-901, amount=250000
```

Server lưu kết quả theo khóa đó. Khi nhận lại cùng key:

- Nếu payload tương đương, trả kết quả đã lưu.
- Nếu payload khác, từ chối vì cùng một idempotency key đang đại diện cho hai ý định khác nhau.

Idempotency key nên được scope theo tenant/client và loại operation để tránh collision. Không tạo key mới mỗi lần retry.

### 5.3. Event ID và command ID

Event ID nhận diện một event đã được phát. Command ID nhận diện một yêu cầu/ý định cần thực hiện. Chúng có thể khác nhau:

- Một command có thể phát ra nhiều event.
- Một event có thể được chuyển qua nhiều consumer.
- Mỗi consumer cần dedup riêng vì cùng event có thể cần được xử lý bởi nhiều consumer khác nhau.

## 6. Deduplication và bảng inbox

Deduplication phát hiện event đã được xử lý trước đó. Một consumer có thể duy trì bảng inbox:

```sql
CREATE TABLE processed_event (
    consumer_name TEXT NOT NULL,
    event_id TEXT NOT NULL,
    payload_hash TEXT NOT NULL,
    processed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
);
```

Khóa chính `(consumer_name, event_id)` bảo đảm một consumer chỉ ghi nhận event ID đó một lần. Khi nhận event:

1. Thử insert inbox row.
2. Nếu insert thành công, tiếp tục business update.
3. Nếu key đã tồn tại, kiểm tra payload hash.
4. Nếu hash giống, xem đây là duplicate và trả kết quả đã xử lý.
5. Nếu hash khác, báo conflict; không âm thầm bỏ event.

**Insert inbox và cập nhật business state phải nằm trong cùng transaction.** Nếu ghi inbox commit trước rồi business update thất bại, lần retry sau có thể bị coi là duplicate và bỏ qua business update chưa hoàn tất.

```mermaid
flowchart TB
    E["Receive event"] --> I["Insert inbox key"]
    I --> D{"Unique key inserted?"}
    D -->|"No"| H["Compare payload hash"]
    H -->|"Same"| ACK["Return duplicate result"]
    H -->|"Different"| C["Conflict / quarantine"]
    D -->|"Yes"| U["Update business state"]
    U --> O["Commit inbox + business update"]
    O --> ACK2["Acknowledge source"]
```

### 6.1. Deduplication phải atomic với business update

Ví dụ không an toàn:

```text
INSERT processed_event(event_id)  -- commit
UPDATE account SET balance = balance + 100
-- worker crashes before UPDATE commits

Retry sees processed_event already exists
Retry skips event
=> business update is lost
```

Ví dụ an toàn hơn:

```text
BEGIN
  INSERT processed_event(event_id)
  UPDATE account SET balance = balance + 100
COMMIT

If either statement fails:
  ROLLBACK both
```

Nếu transaction rollback, cả inbox marker lẫn business update đều không tồn tại; retry có thể thực hiện lại. Nếu commit thành công nhưng acknowledgement bị mất, retry thấy inbox key và không áp dụng business update lần nữa.

### 6.2. Payload hash và conflict

Không nên chỉ kiểm tra event ID rồi bỏ qua mọi lần trùng. Nếu cùng event ID nhưng amount, account hoặc loại operation khác, có thể producer đã tái sử dụng ID sai hoặc dữ liệu bị thay đổi.

Có thể lưu hash của canonical payload hoặc các trường nghiệp vụ quan trọng. Canonicalization phải ổn định: cùng nội dung logic phải tạo cùng hash dù thứ tự field serialization khác nhau.

## 7. Transactional outbox cho producer

Một lỗi phổ biến ở phía producer:

1. Cập nhật đơn hàng trong database.
2. Gửi event `OrderPaid` tới broker.

Nếu database commit nhưng gửi broker thất bại, downstream không nhận event. Nếu gửi broker thành công nhưng database transaction rollback, downstream nhận event không tương ứng với business state.

**Transactional outbox** giải quyết bằng cách ghi business state và một outbox record trong cùng database transaction:

```mermaid
flowchart TB
    C["Business command"] --> T["Database transaction"]
    T --> B["Update business row"]
    T --> O["Insert outbox row"]
    B --> COM["Commit"]
    O --> COM
    COM --> R["Outbox relay"]
    R --> Q["Message broker"]
    Q --> CON["Consumer inbox + business transaction"]
```

Một bảng outbox có thể chứa:

```sql
CREATE TABLE outbox_event (
    event_id TEXT PRIMARY KEY,
    aggregate_id TEXT NOT NULL,
    aggregate_version BIGINT NOT NULL,
    event_type TEXT NOT NULL,
    payload TEXT NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    published_at TIMESTAMP NULL,
    UNIQUE (aggregate_id, aggregate_version)
);
```

Relay đọc các row chưa publish, gửi tới broker rồi đánh dấu đã publish. Nếu relay gửi thành công nhưng chết trước khi cập nhật `published_at`, nó sẽ gửi lại event. Vì vậy outbox bảo đảm không mất sự kiện giữa business transaction và việc phát event, nhưng relay vẫn thường hoạt động at-least-once; consumer vẫn cần inbox/idempotency.

### 7.1. Polling relay và CDC

- **Polling relay:** định kỳ query outbox row chưa publish, claim theo batch và gửi đi. Cần lock/lease để nhiều relay không tranh cùng row.
- **Change Data Capture (CDC):** đọc transaction log của database để phát hiện outbox insert. Giảm polling nhưng cần connector, offset và vận hành log retention.

Dù dùng cách nào, cần quản lý ordering theo aggregate nếu event của cùng entity phải phát theo sequence. `created_at` có thể không đủ để phân biệt thứ tự commit trong mọi tình huống; có thể cần aggregate sequence/version.

## 8. Inbox và outbox kết hợp

Một kiến trúc đáng tin cậy thường dùng:

- Outbox ở producer để gắn business commit với event cần phát.
- Broker truyền at-least-once.
- Inbox ở consumer để chống xử lý trùng.
- Business update và inbox marker cùng transaction.
- Outbox mới nếu consumer cần phát tiếp event sang hệ thống khác.

```mermaid
flowchart LR
    P["Producer DB<br/>business + outbox"] --> R["Outbox relay"]
    R --> B["Broker<br/>at-least-once"]
    B --> I["Consumer inbox"]
    I --> T["Business transaction"]
    T --> O["Consumer outbox"]
    O --> R2["Next relay"]
```

Chuỗi này không tạo một transaction phân tán duy nhất xuyên mọi hệ thống. Nó tạo ra các transaction cục bộ có thể retry và idempotent, nối với nhau qua message bền vững.

## 9. Idempotency cho API và side effect bên ngoài

Khi gọi một API thanh toán, worker có thể timeout sau khi gửi request. Timeout không chứng minh server chưa xử lý. Retry với cùng idempotency key cho phép server trả lại kết quả của lần đầu thay vì tạo giao dịch mới.

Một hợp đồng API idempotent nên quy định:

- Header/field chứa idempotency key.
- Phạm vi key: tenant, account, endpoint hoặc operation.
- Payload hash và hành vi khi payload khác.
- Thời gian lưu kết quả.
- Response được replay khi request trùng.
- Cách xử lý request đồng thời cùng key.

### 9.1. Request đồng thời cùng idempotency key

Hai request cùng key có thể tới hai server khác nhau cùng lúc. Server cần unique constraint hoặc atomic claim để chỉ một request thực hiện operation. Request còn lại phải chờ, nhận trạng thái đang xử lý hoặc nhận kết quả đã hoàn tất.

Không nên chỉ dùng cache local hoặc `synchronized` trong một process; nhiều replica có thể xử lý cùng key.

### 9.2. Lưu request và response của idempotency API

Với API nhận command, server thường cần lưu cả request hash và response để trả lại đúng kết quả khi client retry:

```sql
CREATE TABLE api_idempotency (
    tenant_id TEXT NOT NULL,
    operation TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    request_hash TEXT NOT NULL,
    status TEXT NOT NULL,
    response_status INTEGER NULL,
    response_body JSONB NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, operation, idempotency_key)
);
```

Một luồng xử lý điển hình:

1. Atomically claim khóa `(tenant_id, operation, idempotency_key)`.
2. Nếu khóa đã tồn tại, so sánh `request_hash`.
3. Nếu hash khác, trả conflict.
4. Nếu request đã hoàn tất, trả lại status/body đã lưu.
5. Nếu request đang xử lý, chờ kết quả hoặc trả trạng thái in-progress theo API contract.
6. Nếu là request mới, thực hiện business transaction rồi lưu response.

Nếu business state và idempotency row nằm trong cùng database, có thể commit chúng cùng transaction để không lưu response thành công khi business update rollback. Nếu side effect nằm ở provider bên ngoài, local transaction không thể bao trùm provider; cần truyền cùng idempotency key sang provider hoặc dùng outbox/reconciliation.

Không nên để row `IN_PROGRESS` tồn tại vĩnh viễn nếu worker chết. Cần lease/owner token, timeout phục hồi và cách tra cứu outcome trước khi cho phép thực thi lại.

### 9.3. Email, SMS và webhook

Nếu provider hỗ trợ idempotency key, dùng khóa ổn định xuyên retry. Nếu provider không hỗ trợ, hệ thống không thể bảo đảm chắc chắn exactly-once chỉ bằng cách ghi một marker local:

- Ghi marker trước khi gửi: crash sau marker nhưng trước send có thể làm mất thông báo.
- Gửi trước rồi ghi marker: crash sau send nhưng trước marker có thể gửi trùng.

Có thể chọn at-least-once và chấp nhận duplicate, at-most-once và chấp nhận mất, hoặc dùng provider có idempotency/delivery receipt. Với webhook, phía nhận nên xử lý idempotent theo event ID.

## 10. Optimistic concurrency, version và stale write

Idempotency không tự giải quyết việc một retry cũ ghi đè trạng thái mới hơn.

Ví dụ:

1. Event version 7 đặt trạng thái đơn hàng `PAID`.
2. Event version 8 đặt trạng thái `REFUNDED`.
3. Retry trễ của version 7 tới sau version 8.
4. Nếu sink ghi đè không kiểm tra version, trạng thái bị lùi về `PAID`.

Có thể dùng conditional upsert:

```sql
UPDATE order_state
SET status = :status,
    version = :incoming_version
WHERE order_id = :order_id
  AND version < :incoming_version;
```

Hoặc dùng `INSERT ... ON CONFLICT ... DO UPDATE ... WHERE existing.version < excluded.version` tùy database.

Version phải được cấp theo một quy tắc đáng tin cậy, chẳng hạn sequence của aggregate. Timestamp máy gửi không phải lúc nào cũng là version tốt vì clock có thể lệch.

## 11. Retry, backoff và poison event

Retry là một phần của delivery semantics. Không phải mọi lỗi đều nên retry vô hạn:

| Loại lỗi | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| Transient | Timeout, connection reset, rate limit tạm thời. | Retry có backoff và jitter. |
| Conflict | Version không khớp, idempotency key cùng payload khác. | Đọc lại/reconcile hoặc đưa vào nhánh xử lý conflict. |
| Permanent validation | Schema sai, thiếu field bắt buộc. | Dead-letter/quarantine; không retry liên tục. |
| Resource overload | Queue đầy, sink quá tải. | Backpressure, giảm concurrency hoặc retry sau thời gian chờ. |
| Unknown outcome | Không biết remote commit đã thành công chưa. | Tra cứu theo transaction/idempotency key trước khi gửi lại. |

### 11.1. Exponential backoff và jitter

Một lịch retry có thể tăng thời gian chờ:

\[
delay_n=\min(maxDelay, baseDelay\times 2^n)+jitter
\]

Jitter giúp nhiều worker không cùng retry đúng một thời điểm sau khi một dependency phục hồi. Cần giới hạn tổng số lần retry hoặc tổng thời gian retry, và tôn trọng `Retry-After` nếu API cung cấp.

### 11.2. Poison event

Poison event là event luôn làm xử lý thất bại, ví dụ payload không hợp lệ hoặc vi phạm invariant. Retry vô hạn có thể chặn partition và làm backlog tăng.

Sau số lần thử có giới hạn, chuyển event sang dead-letter queue/quarantine cùng metadata:

- Event ID và source offset.
- Error class/message đã loại thông tin nhạy cảm.
- Số lần retry và thời điểm.
- Schema/logic version.
- Trace/correlation ID.

Việc đưa vào DLQ cũng phải idempotent để retry bước chuyển DLQ không tạo nhiều bản ghi.

## 12. Retention của idempotency key và dedup state

Deduplication chỉ hiệu quả trong khoảng thời gian key còn được lưu. Nếu inbox row bị xóa sau 24 giờ nhưng source có thể replay event cũ sau 7 ngày, event có thể được xử lý lại.

Retention cần căn cứ vào:

- Thời gian tối đa source có thể replay.
- Thời gian retry tối đa của producer/relay.
- Thời gian khôi phục backup/checkpoint.
- Yêu cầu audit và pháp lý.
- Kích thước inbox/outbox và chi phí index.

Các chiến lược:

- Giữ event ID lâu dài trong bảng ledger nếu số lượng cho phép.
- Partition inbox theo thời gian và xóa sau khi vượt replay horizon.
- Lưu compacted dedup marker hoặc high-watermark theo sequence nếu event order cho phép.
- Giữ business unique key như `payment_command_id` làm ràng buộc lâu dài.

Không thể xóa dedup state chỉ vì “event đã xử lý xong” nếu nguồn vẫn có thể phát lại event đó.

## 13. Java 17: consumer inbox và business update trong một transaction

Ví dụ sau dùng JDBC và PostgreSQL. Bảng `processed_event` có unique key theo consumer và event ID. Insert inbox marker và cộng số dư được thực hiện trong cùng transaction.

Schema tối giản:

```sql
CREATE TABLE processed_event (
    consumer_name TEXT NOT NULL,
    event_id TEXT NOT NULL,
    payload_hash TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE account_balance (
    account_id TEXT PRIMARY KEY,
    balance_cents BIGINT NOT NULL
);
```

Mã Java 17+, lưu thành `TransactionalInboxConsumer.java`:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;

public final class TransactionalInboxConsumer {
    public record CreditEvent(
            String eventId,
            String accountId,
            long amountCents,
            String payloadHash) {}

    private final DataSource dataSource;
    private final String consumerName;

    public TransactionalInboxConsumer(
            DataSource dataSource, String consumerName) {
        this.dataSource = Objects.requireNonNull(dataSource);
        this.consumerName = Objects.requireNonNull(consumerName);
    }

    /**
     * @return true if the event changed business state; false if duplicate.
     */
    public boolean handle(CreditEvent event) throws SQLException {
        validate(event);

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            try {
                boolean inserted;
                try (PreparedStatement insert = connection.prepareStatement("""
                        INSERT INTO processed_event
                            (consumer_name, event_id, payload_hash)
                        VALUES (?, ?, ?)
                        ON CONFLICT (consumer_name, event_id) DO NOTHING
                        RETURNING event_id
                        """)) {
                    insert.setString(1, consumerName);
                    insert.setString(2, event.eventId());
                    insert.setString(3, event.payloadHash());
                    try (ResultSet result = insert.executeQuery()) {
                        inserted = result.next();
                    }
                }

                if (!inserted) {
                    verifyDuplicatePayload(connection, event);
                    connection.commit();
                    return false;
                }

                try (PreparedStatement update = connection.prepareStatement("""
                        UPDATE account_balance
                        SET balance_cents = balance_cents + ?
                        WHERE account_id = ?
                        """)) {
                    update.setLong(1, event.amountCents());
                    update.setString(2, event.accountId());
                    if (update.executeUpdate() != 1) {
                        throw new SQLException("Account not found");
                    }
                }

                connection.commit();
                return true;
            } catch (SQLException | RuntimeException error) {
                connection.rollback();
                throw error;
            }
        }
    }

    private void verifyDuplicatePayload(
            Connection connection, CreditEvent event) throws SQLException {
        try (PreparedStatement query = connection.prepareStatement("""
                SELECT payload_hash
                FROM processed_event
                WHERE consumer_name = ? AND event_id = ?
                """)) {
            query.setString(1, consumerName);
            query.setString(2, event.eventId());
            try (ResultSet result = query.executeQuery()) {
                if (!result.next()
                        || !event.payloadHash().equals(result.getString(1))) {
                    throw new SQLException(
                            "Event ID reused with a different payload");
                }
            }
        }
    }

    private static void validate(CreditEvent event) {
        Objects.requireNonNull(event, "event");
        Objects.requireNonNull(event.eventId(), "eventId");
        Objects.requireNonNull(event.accountId(), "accountId");
        Objects.requireNonNull(event.payloadHash(), "payloadHash");
        if (event.eventId().isBlank()
                || event.accountId().isBlank()
                || event.payloadHash().isBlank()
                || event.amountCents() <= 0) {
            throw new IllegalArgumentException("Invalid credit event");
        }
    }
}
```

Hành vi:

- Lần đầu: inbox insert thành công, số dư được cộng và cả hai thay đổi commit cùng nhau.
- Retry sau commit: unique constraint ngăn insert lần hai; consumer kiểm tra payload hash rồi trả `false`, không cộng lại.
- Lỗi trước commit: rollback cả inbox marker và số dư; retry có thể xử lý lại.
- Cùng event ID nhưng payload khác: phát hiện conflict thay vì âm thầm bỏ dữ liệu.

### 13.1. Giới hạn của ví dụ

- SQL `ON CONFLICT ... RETURNING` là cú pháp PostgreSQL; database khác có thể dùng cú pháp khác.
- Ví dụ giả định `payloadHash` đã được tính từ payload canonical đáng tin cậy.
- Đây là transaction cục bộ trong một database; source offset/broker acknowledgement chưa nằm trong transaction.
- Consumer chỉ được acknowledge source sau khi `handle` commit thành công hoặc trả duplicate đã xác minh.
- Production cần xử lý deadlock, serialization failure, connection loss sau commit và retry theo policy.
- Nếu nghiệp vụ cần kiểm tra số dư không âm hoặc giới hạn hạn mức, điều kiện đó phải được kiểm tra nguyên tử trong cùng transaction.

## 14. Java 17: mẫu transactional outbox

Producer cần cập nhật business row và ghi event cần phát trong cùng transaction:

```sql
BEGIN;

UPDATE orders
SET status = 'PAID',
    version = version + 1
WHERE order_id = 'order-17'
  AND status = 'PENDING';

INSERT INTO outbox_event (
    event_id, aggregate_id, aggregate_version, event_type, payload
) VALUES (
    'order-17-paid-v3',
    'order-17',
    3,
    'OrderPaid',
    '{"orderId":"order-17","version":3}'
);

COMMIT;
```

Ứng dụng phải kiểm tra câu UPDATE thay đổi đúng một row trước khi insert outbox; nếu không, cần rollback thay vì phát một event cho thay đổi không xảy ra. `aggregate_version` và unique constraint giúp giữ một event cho mỗi phiên bản aggregate theo hợp đồng đã chọn.

Nếu transaction rollback, cả trạng thái đơn hàng và outbox event đều không tồn tại. Nếu commit, relay có thể phát event sau đó, kể cả khi producer đã kết thúc.

Relay có thể gửi event nhiều lần nếu crash sau publish trước khi đánh dấu row đã publish. Consumer inbox ở phần trước giúp xử lý trường hợp đó.

## 15. Ordering và idempotency khi có nhiều phiên bản

Một event trùng không phải lúc nào cũng giống event cũ về thứ tự. Ví dụ version 5 đến trước version 4 do retry hoặc nhiều partition:

```text
Order O-7:
  version 4 -> PAID
  version 5 -> REFUNDED

Arrival:
  version 5
  version 4 (late retry)
```

Dedup theo event ID ngăn xử lý cùng một event hai lần. Nhưng nó không ngăn event version 4 ghi đè version 5 nếu hai event có ID khác nhau. Cần cả:

- Dedup theo event ID.
- Kiểm tra version/sequence theo aggregate.
- Quy tắc chuyển trạng thái hợp lệ.
- Conditional update hoặc optimistic concurrency.

Nếu có hai event cùng version nhưng payload khác, nên xem là conflict và đưa vào reconciliation thay vì chọn ngẫu nhiên.

## 16. Quan sát và vận hành transactional output

Các chỉ số cần theo dõi:

| Metric | Ý nghĩa | Dấu hiệu cần chú ý |
| --- | --- | --- |
| Duplicate rate | Tỷ lệ event bị nhận lại. | Tăng sau lỗi source/sink hoặc checkpoint. |
| Idempotency hit rate | Số request trả kết quả đã lưu. | Tăng bất thường có thể là retry storm. |
| Inbox/outbox backlog | Số record chưa xử lý/phát. | Tăng liên tục, relay/consumer chậm. |
| Transaction duration | Thời gian transaction mở. | Transaction dài giữ lock và resource. |
| Commit/abort count | Số transaction thành công/thất bại. | Abort tăng hoặc commit timeout. |
| Retry attempts | Số lần thử lại theo dependency. | Có thể gây tải khuếch đại. |
| Conflict count | Payload hash/version/CAS conflict. | Producer tái sử dụng ID hoặc ordering sai. |
| DLQ count | Event chuyển sang quarantine. | Schema/logic hoặc dependency có lỗi kéo dài. |
| Oldest unprocessed age | Tuổi event chưa hoàn tất. | Có nguy cơ vượt retention/replay window. |
| Dedup storage size | Dung lượng inbox/ledger. | Retention hoặc partition cleanup chưa phù hợp. |

Log/trace nên có event ID, idempotency key, transaction/checkpoint ID, aggregate key, version, retry attempt và sink result. Tránh ghi payload nhạy cảm hoặc key thô vào metric label có cardinality cao.

## 17. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Commit source offset trước sink | Event có thể mất khi sink chưa ghi. | Chỉ commit offset sau output bền vững hoặc dùng checkpoint transaction. |
| Ghi sink rồi ack nhưng không chống replay | Crash trước ack làm output bị ghi lặp. | Inbox/idempotency hoặc transactional sink. |
| Ghi inbox trước business update ở transaction riêng | Retry bị bỏ qua dù business update chưa hoàn tất. | Cùng transaction cho inbox và business state. |
| Tạo idempotency key mới ở mỗi retry | Server xem retry là operation mới. | Dùng key ổn định cho cùng ý định nghiệp vụ. |
| Cùng key nhưng payload khác vẫn trả success | Hai command khác nhau bị gộp âm thầm. | Lưu payload hash và báo conflict. |
| Dedup retention ngắn hơn replay horizon | Event cũ được xử lý lại sau khi marker bị xóa. | Retention theo thời gian replay tối đa. |
| Cho rằng outbox relay chỉ publish một lần | Crash sau publish có thể gửi lại. | Consumer idempotent/inbox. |
| Cho rằng HTTP timeout nghĩa là server chưa xử lý | Retry có thể tạo side effect trùng. | Tra cứu/retry cùng idempotency key. |
| Chỉ dedup, không kiểm tra version | Event cũ ghi đè state mới. | Conditional update theo version/sequence. |
| Retry mọi lỗi vô hạn | Poison event chặn partition và backlog tăng. | Phân loại lỗi, retry có giới hạn, DLQ. |
| Gọi external side effect trong transaction DB | Transaction kéo dài nhưng không atomic với provider. | Outbox và API idempotency ở provider/consumer. |

## 18. Quy trình thiết kế output an toàn khi retry

### Bước 1 — Liệt kê side effect

Ghi rõ event có cập nhật database, phát message, gọi HTTP, gửi email, tạo file hay thay đổi state nào. Xác định từng side effect có transaction/idempotency hỗ trợ hay không.

### Bước 2 — Xác định delivery semantics

Chọn at-most-once, at-least-once hoặc exactly-once trong phạm vi cụ thể. Xác định source offset, checkpoint và sink commit được phối hợp ra sao.

### Bước 3 — Tạo identity ổn định

Chọn event ID hoặc idempotency key, scope theo consumer/tenant/operation và giữ nguyên qua mọi lần retry. Định nghĩa canonical payload hash.

### Bước 4 — Đặt transaction boundary

Gom inbox marker và business update vào một transaction. Ở producer, gom business change và outbox insert. Chỉ acknowledge sau khi transaction commit.

### Bước 5 — Bảo vệ ordering và version

Dùng aggregate sequence/version, conditional update và state transition rule. Dedup event ID không thay thế version check.

### Bước 6 — Thiết kế retention

Giữ inbox/idempotency marker lâu ít nhất bằng replay/retry horizon hoặc dùng business unique key lâu dài. Có kế hoạch partition và cleanup an toàn.

### Bước 7 — Phân loại retry

Retry lỗi transient với backoff/jitter. Conflict cần reconcile. Validation error chuyển quarantine/DLQ. Unknown outcome cần tra cứu transaction/idempotency key trước khi gửi lại.

### Bước 8 — Kiểm thử failure injection

Chủ động dừng worker sau sink commit nhưng trước ack; ngắt mạng trong lúc commit; retry đồng thời cùng key; phát lại event cũ; gửi cùng ID với payload khác; làm relay crash sau publish; khôi phục từ checkpoint.

### Bước 9 — Đo và đối soát

Theo dõi duplicate, backlog, commit/abort, retry, conflict và state version. Đối chiếu business ledger với source event để xác minh không mất hoặc nhân đôi tác động.

## 19. Bài tập tự đánh giá

**Bài A — Failure window.** Sink commit thành công nhưng worker chết trước khi commit source offset. Khi restart, điều gì có thể xảy ra và cần cơ chế nào?

**Gợi ý:** Source có thể replay event. Dùng transactional checkpoint nếu hỗ trợ hoặc inbox/idempotent sink để không áp dụng side effect lần nữa.

**Bài B — Idempotency.** Vì sao `balance = balance + 100` không idempotent trong khi `status = PAID` thường idempotent?

**Gợi ý:** Increment thay đổi state mỗi lần thực hiện; assignment cùng giá trị giữ cùng state cuối, nhưng vẫn cần version/điều kiện để tránh ghi đè cập nhật mới hơn.

**Bài C — Inbox transaction.** Nếu insert inbox marker commit trước khi cập nhật account, worker crash ở giữa, retry sẽ gây lỗi gì?

**Gợi ý:** Retry thấy marker đã tồn tại và bỏ event, trong khi business update chưa xảy ra. Phải commit inbox marker và business update cùng transaction.

**Bài D — Outbox.** Relay publish event thành công rồi crash trước khi đánh dấu outbox row đã publish. Consumer cần xử lý thế nào?

**Gợi ý:** Relay sẽ publish lại. Consumer dùng inbox/event ID và business transaction để xử lý idempotent.

**Bài E — Idempotency key conflict.** Hai request cùng idempotency key nhưng amount khác nhau. Server nên làm gì?

**Gợi ý:** So sánh payload hash/canonical request và trả conflict; không trả kết quả cũ như thể hai request giống nhau.

**Bài F — Dedup retention.** Source có thể replay 14 ngày nhưng inbox chỉ giữ 3 ngày. Rủi ro là gì?

**Gợi ý:** Event cũ replay sau ngày thứ 3 có thể bị xử lý như mới. Retention phải bao phủ replay horizon hoặc có business unique key bền vững.

**Bài G — Version và duplicate.** Event version 8 đã cập nhật state, sau đó event version 7 với ID khác đến. Dedup event ID có đủ không?

**Gợi ý:** Không. Cần kiểm tra version/sequence và từ chối stale write.

**Bài H — Exactly-once side effect.** Worker gọi API gửi email thành công nhưng timeout trước khi nhận response. Có thể bảo đảm không gửi email trùng chỉ bằng transaction database local không?

**Gợi ý:** Không. Cần provider hỗ trợ idempotency/delivery dedup hoặc chấp nhận at-least-once/at-most-once với trade-off rõ ràng.

## 20. Ghi nhớ

**Transactional output** gom các thay đổi vào ranh giới commit/rollback; **idempotency** làm cho retry cùng một ý định không nhân tác động; **deduplication** nhận diện event/command đã được xử lý. At-least-once thường đi cùng inbox/outbox và idempotent sink để chống duplicate.

Hãy đồng bộ inbox marker với business update trong cùng transaction, đồng bộ business change với outbox insert ở producer, giữ idempotency key ổn định qua retry và kiểm tra version để ngăn stale write. Exactly-once chỉ có ý nghĩa trong phạm vi source/state/sink thực sự phối hợp; các side effect bên ngoài vẫn cần hợp đồng idempotency hoặc cơ chế bù phù hợp.
