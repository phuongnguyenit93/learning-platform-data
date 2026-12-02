# Chọn thời điểm xác nhận khi có cơ sở dữ liệu hoặc dịch vụ ngoài

> **Chương:** Xác nhận xử lý  
> **Bài học:** Chọn thời điểm xác nhận khi có cơ sở dữ liệu hoặc dịch vụ ngoài  
> **Module:** INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ — xây dựng hệ thống nhắn tin bất đồng bộ với RabbitMQ, hiểu exchange, queue, binding và routing; gửi/nhận qua Java hoặc Spring AMQP; thực hành publisher confirm, consumer acknowledgement, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm.

## 1. Mục tiêu và phạm vi quyết định

Trong hệ thống bất đồng bộ, việc consumer đọc một message **chưa đồng nghĩa** với nghiệp vụ đã hoàn tất. Thời điểm gửi acknowledgement (ACK) có thể quyết định message bị mất, được giao lại hay được xử lý trùng khi database hoặc dịch vụ ngoài gặp lỗi.

Sau bài này, bạn có thể:

1. Xác định **điều kiện ACK** theo hợp đồng nghiệp vụ: sau commit local database, sau khi biết external API thực sự hoàn tất, hoặc sau khi đã **bàn giao bền vững** vào transactional inbox/outbox.
2. Phân biệt ba ranh giới không có chung transaction mặc định: **RabbitMQ broker**, **database của consumer**, **dịch vụ ngoài qua HTTP/gRPC**.
3. Phân tích **failure window** trước/sau DB commit, trước/sau API call, và trước/sau broker nhận `basic.ack`.
4. Chọn giữa xử lý **đồng bộ trước ACK** và **commit inbox/outbox → ACK → worker gọi dịch vụ ngoài** theo yêu cầu độ trễ, độ bền và tính độc lập.
5. Thiết kế **idempotency key**, cách phân loại HTTP timeout/`5xx`/`409`/`4xx`, retry có backoff, status query và quy trình đối soát trạng thái **không xác định**.
6. Xử lý ACK/NACK đúng delivery tag và channel, tránh ACK trước commit hoặc lặp `requeue=true` vô hạn.
7. Thực hành Java + RabbitMQ Client + H2 + HTTP mock có lưu trạng thái qua restart; liên hệ Spring AMQP `AcknowledgeMode.AUTO` và `MANUAL`, `@Transactional`, listener container và outbox.
8. Giám sát Ready/Unacked, số việc trong outbox, độ trễ API, retry và DLQ mà không nhầm **queue đã rỗng** với **nghiệp vụ downstream đã xong**.

**Kết quả cần chứng minh:** (A) đối với việc chỉ ghi database, ACK sau commit, chưa ACK thì message còn Unacked; (B) đối với tác dụng phụ dịch vụ ngoài, nếu ACK sau khi **commit một intent vào outbox**, worker độc lập có thể gọi HTTP sau đó. Ngay cả khi HTTP đã thực hiện hiệu ứng nhưng response thất lạc, retry cùng idempotency key **không tạo thêm hiệu ứng**.

> **Giới hạn:** ví dụ là môi trường lab, không thực hiện thanh toán thật. RabbitMQ consumer ACK không phải một transaction xuyên hệ thống; không hứa hẹn *exactly-once end-to-end* chỉ nhờ đặt ACK “đúng chỗ”. Không thao tác purge/delete/stop consumer trên queue production để mô phỏng lỗi.

## 2. Ba ranh giới xác nhận độc lập

Giả sử queue nhận `commerce.order.created` và consumer cần:

1. Ghi thông tin giao việc vào PostgreSQL.
2. Gọi hệ thống vận chuyển bên ngoài để tạo yêu cầu giao hàng.
3. Báo RabbitMQ rằng delivery đã xử lý.

```mermaid
flowchart LR
    P["Order publisher"] --> X{"RabbitMQ exchange"}
    X --> Q[("orders.created.q")]
    Q --> C["Consumer"]
    C -->|"Transaction COMMIT"| D[("Local database")]
    C -->|"HTTP POST /shipments"| S["External shipping service"]
    C -.->|"basic.ack"| Q
```

Cần phân biệt:

| Tín hiệu | Phía phát | Điều thực sự được xác nhận | Điều **không** được bảo đảm |
|---|---|---|---|
| **Publisher confirm ACK** | RabbitMQ → publisher | Broker xử lý/chấp nhận publish theo semantics liên quan. | Consumer đã xử lý xong hoặc dịch vụ ngoài đã thành công. |
| **Database commit** | Database → consumer | Transaction local đã commit theo bảo đảm của DB. | Message RabbitMQ đã ACK; HTTP request đã thành công. |
| **HTTP `2xx`** | Dịch vụ ngoài → consumer | Service báo request được chấp nhận/hoàn thành **theo API contract**. | Broker đã nhận ACK; API chắc chắn đã commit nếu `202 Accepted` chỉ nghĩa là đã xếp hàng. |
| **Consumer `basic.ack`** | Consumer → RabbitMQ | Consumer yêu cầu broker kết thúc delivery trên queue đó. | Database hay HTTP side effect tự động được bảo đảm bởi broker. |
| **Outbox commit** | Database → consumer | Intent gọi dịch vụ ngoài đã lưu bền vững vào DB theo hợp đồng outbox. | Dịch vụ ngoài đã thực thi. |

**Không có giao dịch nguyên tử mặc định nối cả RabbitMQ, local DB và HTTP service.** Nếu dùng RabbitMQ transaction trên channel và transaction database trong Spring, cũng không tự động tạo **distributed transaction** với commit nguyên tử trên tất cả hệ thống. HTTP request càng không có cơ chế rollback chung chỉ vì consumer nhận `SQLException`.

### 2.1 Ready và Unacked vẫn nói về delivery, không nói về nghiệp vụ

Với manual ACK:

```text
Ready=1, Unacked=0, Total=1     Message đang chờ giao
Ready=0, Unacked=1, Total=1     Consumer đã nhận, đang xử lý
Ready=0, Unacked=1, Total=1     DB commit xong, nhưng chưa ACK
Ready=0, Unacked=0, Total=0     Broker đã nhận ACK
```

Một queue `Total=0` **không** chứng minh external service đã được gọi thành công khi consumer thiết kế theo **durable handoff**: message rời RabbitMQ nhưng công việc còn ở trạng thái `PENDING` trong outbox. Đây là hành vi đúng nếu outbox thật sự được lưu bền vững và có worker theo dõi/retry.

### 2.2 "Hoàn tất" phải được định nghĩa trong hợp đồng

Các tiêu chí hợp lệ có thể khác nhau:

- **DB-only consumer:** “đã commit bản ghi nghiệp vụ và dấu đã xử lý của `eventId`”.
- **Direct synchronous consumer:** “đã nhận xác nhận terminal success từ external service, trạng thái idempotency nhất quán và đã commit local state cần thiết”.
- **Inbox/outbox consumer:** “đã commit bền vững sự kiện vào inbox và yêu cầu thực thi phía ngoài vào outbox”; việc gọi HTTP là **một bước tiếp theo** được theo dõi độc lập.
- **Long-running workflow/saga:** “đã ghi bước tiến của saga và lịch tác vụ tiếp theo vào nơi lưu trữ bền vững”; workflow kết thúc nhiều bước sau.

Không thể chọn vị trí ACK chỉ bằng quy tắc “càng muộn càng tốt”: ACK giữ quá lâu cũng làm tăng Unacked, prefetch saturation, timeout, và làm tăng số delivery phải xử lý lại nếu connection mất.

## 3. Chọn thời điểm ACK: bảng quyết định theo từng cách xử lý

| Kiến trúc | Thời điểm ACK hợp lý | Nếu crash ngay sau ACK | Điều kiện bắt buộc |
|---|---|---|---|
| **Chỉ ghi một database** | Sau commit transaction đã chứa nghiệp vụ + dedupe marker. | Kết quả đã nằm trong DB. | Transaction và unique constraint/event ID. |
| **Gọi HTTP đồng bộ trong consumer** | Sau khi có **kết quả terminal** được xác minh và local state cần thiết đã commit. | External effect đã được xác nhận hoặc đối soát. | Idempotency key, timeout, phân biệt unknown outcome, xử lý redelivery. |
| **DB + transactional outbox** | Sau commit **inbox + outbox intent** trong cùng transaction; **trước** HTTP call của worker riêng. | Worker còn intent để thực hiện/retry. | DB bền vững, outbox dispatcher hoạt động, monitoring/replay. |
| **Consumer làm bước đầu của saga** | Sau khi trạng thái saga và công việc tiếp theo đã commit bền vững. | Saga tiếp tục từ trạng thái đã lưu. | State machine/idempotency/compensation. |
| **Nhận message rồi đưa vào queue RAM trong process** | **Không ACK ở thời điểm này** nếu không được phép mất tác vụ. | Process crash làm mất công việc trong RAM. | Cần durable handoff thay vì RAM-only queue. |
| **Bỏ qua sự kiện duplicate đã commit** | Sau khi xác minh ID và nội dung tương ứng đã xử lý/bàn giao. | Không tạo side effect mới. | Dedupe atomic và xử lý trường hợp ID trùng nhưng payload khác. |
| **Dữ liệu không hợp lệ vĩnh viễn** | Không “ACK thành công” nếu nghiệp vụ đòi điều tra; chọn reject/NACK không requeue hoặc lưu quarantine có xác nhận. | Không tạo vòng xử lý lỗi vô hạn. | DLX/quarantine được cấu hình, quyền và retention đúng. |

**Hai chiến lược chính để nhớ:**

**Cách A — Đồng bộ trước ACK**

```mermaid
sequenceDiagram
    participant Q as RabbitMQ
    participant C as Consumer
    participant DB as Local DB
    participant E as External API
    Q->>C: Deliver M (manual ACK)
    C->>DB: Validate + commit local state
    C->>E: POST with Idempotency-Key
    E-->>C: Terminal success (theo API contract)
    C->>DB: Commit external result if required
    C-->>Q: basic.ack
```

**Cách B — Bàn giao bền vững trước ACK**

```mermaid
sequenceDiagram
    participant Q as RabbitMQ
    participant C as Consumer
    participant DB as Local DB
    participant W as Outbox worker
    participant E as External API
    Q->>C: Deliver M (manual ACK)
    C->>DB: BEGIN; inbox + outbox intent
    DB-->>C: COMMIT thành công
    C-->>Q: basic.ack
    Note over Q,C: Delivery RabbitMQ kết thúc
    W->>DB: Lấy outbox PENDING
    W->>E: POST + stable Idempotency-Key
    E-->>W: 2xx / timeout / unknown
    W->>DB: DONE hoặc giữ PENDING để retry/đối soát
```

**Không nhầm “ACK trước HTTP” trong cách B với ACK sớm nguy hiểm:** trước ACK đã có **một nơi chịu trách nhiệm bền vững** về bước HTTP chưa hoàn tất. Nếu chỉ giữ intent trong biến Java hoặc bộ nhớ executor, ACK trước HTTP vẫn có thể làm mất công việc.

### 3.1 Khi nào nên chọn đồng bộ?

Phù hợp khi external operation ngắn, cho phép retry/idempotency, connection ổn định, consumer cần chờ kết quả cuối và lượng message đủ nhỏ. Cần cân nhắc:

- API response chỉ `202 Accepted` có thể **không phải hoàn tất**, phải hiểu contract và có API status query/callback.
- Long HTTP timeout tăng thời gian message Unacked, có thể vượt consumer ack timeout.
- Mỗi crash hoặc network error trước ACK có thể gây redelivery và gọi HTTP lặp.
- Một consumer xử lý tuần tự có thể trở thành nút thắt khi downstream chậm.

### 3.2 Khi nào nên chọn inbox/outbox?

Phù hợp với luồng nhiều thao tác, external API chậm/không ổn định, yêu cầu không mất tác vụ và muốn tách tốc độ tiêu thụ RabbitMQ khỏi tốc độ dịch vụ ngoài.

- Inbox dedupe bảo đảm cùng `eventId` không tạo hai yêu cầu.
- Outbox lưu intent và trạng thái `PENDING`/`DONE`/`NEEDS_REVIEW`; worker có thể retry sau restart.
- Cần monitoring outbox **ngoài** RabbitMQ; `queue Ready=0` vẫn có thể còn hàng nghìn intent pending.
- Worker phải dùng idempotency key ổn định cho tác dụng phụ HTTP.
- Thông thường vẫn chỉ đạt **at-least-once attempts** đến external service; cần API idempotency hoặc reconciliation để hạn chế side effect trùng.

### 3.3 Chọn kiến trúc không thay thế hợp đồng nghiệp vụ

Nếu quy định pháp lý hoặc nghiệp vụ yêu cầu “chỉ ACK khi provider đã trừ tiền thành công”, không nên coi một outbox commit là đã **hoàn thành thanh toán**. Cách B chỉ có nghĩa RabbitMQ đã **bàn giao trách nhiệm** cho workflow bền vững; trạng thái order/payment phải phản ánh `PENDING` cho đến khi có kết quả cuối. Đừng gửi `payment.completed` hoặc `shipment.dispatched` trước khi nguồn sự thật xác nhận điều đó.

## 4. Failure windows: những khoảng trống gây mất hoặc trùng

### 4.1 Chỉ có database

```text
T0: broker giao event M, đưa vào Unacked
T1: consumer BEGIN DB transaction
T2: ghi inbox processed_events + business row
T3: DB COMMIT
T4: consumer gửi basic.ack
T5: broker nhận ACK, message rời queue
```

| Sự cố | Broker có thể làm gì? | Consumer mới cần làm gì? |
|---|---|---|
| Crash trước T1 | M chưa ACK → redelivery. | Xử lý M lần đầu. |
| Crash giữa T1–T2 | DB transaction rollback, M chưa ACK → redelivery. | Thử lại transaction; tránh ghi trạng thái ngoài transaction. |
| Crash sau T3 nhưng trước T5 | M chưa được ACK ở broker → có thể redelivery dù DB đã commit. | Tra inbox bằng `eventId`, xác minh cùng ý nghĩa, không ghi business row lần hai; ACK delivery mới. |
| Sau T5 | Broker loại M khỏi queue. | Dữ liệu đã bền vững; không cần redelivery. |

**ACK sau commit ngăn ACK quá sớm, nhưng không loại bỏ khả năng duplicate.**

### 4.2 Có external HTTP service

```text
T0: nhận M
T1: local DB commit một số trạng thái
T2: gửi HTTP POST /external-action
T3: external service có thể commit side effect
T4: HTTP response được client nhận
T5: local DB ghi nhận kết quả
T6: consumer gửi ACK
T7: broker nhận ACK
```

| Sự cố | Điều biết chắc | Điều **chưa biết** | Xử lý an toàn |
|---|---|---|---|
| Crash trước T2 | Chưa gửi HTTP trong lần chạy đó. | Tác dụng phụ trước đó với cùng ID có tồn tại không, nếu từng retry? | Kiểm tra idempotency ledger/inbox và trạng thái trước khi gọi. |
| Network timeout sau T2 | Client không nhận được kết quả đúng hạn. | **Có thể** external đã commit ở T3. | Retry với **cùng idempotency key**, hoặc query status/reconcile; không tạo ID mới. |
| HTTP 200 ở T4, crash trước T5 | Client từng thấy success. | Local DB có thể chưa ghi trạng thái DONE. | Redelivery/outbox retry cùng key; provider trả kết quả idempotent/tra cứu. |
| Local DONE ở T5 nhưng mất trước T7 | DB đã ghi DONE. | Broker chưa chắc nhận ACK. | Redelivery tra DB, **không gọi external lại khi DONE**, ACK tag mới. |
| HTTP 202 Accepted | Provider chỉ xác nhận đã nhận/xếp việc. | Thao tác cuối có thể vẫn `PENDING`. | Poll status/callback theo API contract; chưa đánh dấu completed nghiệp vụ. |
| HTTP 409 Conflict | Provider từ chối do conflict. | Có thể idempotency key trùng với payload khác. | Dừng retry mù quáng, chuyển `NEEDS_REVIEW`/đối soát. |

**Không đồng nhất HTTP 2xx với thành công cuối cùng nếu contract không nói vậy.** `201 Created` và `202 Accepted` có ý nghĩa khác; nhiều API có mã trạng thái riêng, idempotency TTL và cách truy vấn operation. Thiết kế theo tài liệu của **dịch vụ cụ thể**, không suy đoán.

### 4.3 Vì sao external timeout là “unknown outcome”?

Đây là một sai lầm nguy hiểm:

```text
Client POST → external đã ghi dữ liệu → response bị mất
Client nhận timeout → giả định FAILED → POST mới với key MỚI
Kết quả: external thực hiện hai lần
```

Đường an toàn:

```text
Client POST with Idempotency-Key=event-123
External ghi thành công nhưng response mất
Client timeout
Client query status, hoặc retry Idempotency-Key=event-123
External trả cùng kết quả/đã xử lý, KHÔNG tạo hiệu ứng thứ hai
```

**Idempotency key phải ổn định qua retries và restart.** Lưu key trong DB/outbox theo event ID hoặc operation ID đã thỏa thuận; không tạo UUID mới trên mỗi lần gọi lại HTTP.

## 5. Xử lý idempotency với database và external service

### 5.1 Atomic inbox trong database consumer

Mô hình đơn giản:

```sql
CREATE TABLE processed_events (
    event_id VARCHAR(120) PRIMARY KEY,
    order_id VARCHAR(120) NOT NULL,
    processed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE fulfillment_jobs (
    event_id VARCHAR(120) PRIMARY KEY,
    order_id VARCHAR(120) NOT NULL
);
```

Consumer bắt đầu một transaction, cố insert `event_id` vào inbox, và nếu mới thì ghi `fulfillment_jobs` **cùng transaction**. Nếu event đã tồn tại với cùng `order_id`, coi là duplicate; **ACK sau khi xác nhận** DB đã xử lý. Nếu cùng `eventId` nhưng `orderId` khác, đó là **contract collision** cần báo lỗi/quarantine, không nên nuốt và ACK im lặng.

```mermaid
flowchart TD
    A["Nhận eventId"] --> B{"Insert inbox trong transaction"}
    B -->|"Event mới"| C["Insert business row + outbox intent"]
    C --> D["COMMIT"]
    B -->|"Unique conflict"| E{"Dữ liệu trước đây khớp?"}
    E -->|"Có"| F["Không tạo lại side effect"]
    E -->|"Không"| G["Quarantine / điều tra contract"]
    D --> H["ACK RabbitMQ"]
    F --> H
```

**Kiểm tra trước rồi insert mà không có unique constraint là không đủ.** Hai consumer có thể cùng nhìn thấy “chưa xử lý”, rồi cùng tạo side effect. Unique constraint/atomic UPSERT hoặc khóa transaction là hàng rào chịu race.

### 5.2 Inbox + outbox trong cùng DB transaction

```sql
CREATE TABLE inbound_events (
    event_id VARCHAR(120) PRIMARY KEY,
    order_id VARCHAR(120) NOT NULL,
    accepted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE pending_external_actions (
    operation_id VARCHAR(120) PRIMARY KEY,
    order_id VARCHAR(120) NOT NULL,
    status VARCHAR(20) NOT NULL,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    last_error VARCHAR(500)
);
```

Khi consumer nhận `order.created`, transaction:

1. Insert `inbound_events(eventId, orderId)`; unique constraint loại duplicate.
2. Insert `pending_external_actions(operationId=eventId, orderId, status=PENDING)`.
3. **COMMIT** cả hai.
4. **ACK RabbitMQ**.

Nếu crash giữa 1 và 2, transaction rollback cả hai; broker redeliver và consumer làm lại. Nếu crash sau 3 nhưng trước 4, broker redeliver; unique key cho biết đã nhận event, outbox intent vẫn còn; consumer ACK delivery mới mà không insert lần hai.

**Chỉ commit inbox mà không commit outbox là lỗi thiết kế** nếu external action bắt buộc phải xảy ra. Bài lab bên dưới giữ cả hai bảng trong **cùng transaction** để bảo đảm có việc bền vững sau ACK.

### 5.3 External idempotency key và retention

Một provider có hỗ trợ idempotency thường lưu **(key, request identity/payload, result)**. Khi gặp cùng key:

- Payload tương đương → trả kết quả cũ hoặc trạng thái đã xử lý, **không tạo side effect lần nữa**.
- Payload khác → từ chối/conflict, không chọn ngẫu nhiên một bản.
- Key hết hạn theo TTL → có thể **không còn** được chống trùng; client cần hiểu retention, reconciliation/ledger và thời hạn retry tương ứng.
- API không hỗ trợ idempotency → cần tra cứu theo business operation ID, hoặc xây lớp adapter/ledger; **không thể** chỉ retry POST rồi tuyên bố exactly-once.

Mỗi external action cần một **operation ID** đủ ổn định và có phạm vi. Nếu một event kích hoạt hai lệnh riêng (ví dụ tạo shipment và ghi notification), không nên dùng cùng một idempotency key không phân biệt operation; có thể chọn `eventId:shipment-create` và `eventId:notification-send` theo hợp đồng provider.

### 5.4 External operation có thể không đảo ngược

Lệnh “trừ tiền”, “đặt hàng thật” hoặc “gửi email” không thể rollback chỉ vì DB transaction thất bại. Đối với workflow nhiều bước, dùng **saga / compensation**:

- Ghi tiến độ bền vững và operation ID của từng bước.
- Thực hiện bước mới với idempotency/retry rõ ràng.
- Nếu bước sau thất bại, có thể phát bước **bù trừ** (hoàn tiền, hủy giữ hàng) theo nghiệp vụ.
- Compensation cũng có thể thất bại và cần retry/reconcile; nó không phải undo transaction nguyên tử.

ACK RabbitMQ có thể diễn ra **sau khi lưu state saga/outbox**, không nhất thiết chờ toàn bộ saga hoàn tất. Nhưng trạng thái nghiệp vụ công khai phải phân biệt `PENDING`, `COMPLETED` và `FAILED/NEEDS_REVIEW`.

## 6. Phân loại kết quả API và chính sách retry

| Kết quả external call | Có thể hiểu gì? | Hành động đề xuất |
|---|---|---|
| `200/201` terminal success theo API | Provider xác nhận hoàn tất (phải đọc contract). | Lưu kết quả `DONE` bền vững; không gọi lại, kết thúc workflow. |
| `202 Accepted` | Provider nhận/xếp việc, chưa chắc làm xong. | Lưu operation ID/`PENDING`, dùng status query hoặc callback. |
| `400/422` invalid request | Lỗi contract có thể vĩnh viễn. | Dừng retry như cũ, `NEEDS_REVIEW`/quarantine, không coi là thành công. |
| `401/403` | Cấu hình auth/permission sai hoặc token hết hạn. | Cảnh báo cấu hình, không tạo vòng retry nóng; sửa credential/quyền rồi retry có giới hạn nếu thích hợp. |
| `404` | Tài nguyên đích không tìm thấy, semantics tùy API. | Kiểm tra URL/ID/version và hợp đồng; không mặc định retry vô hạn. |
| `409` | Conflict; có thể key cũ với payload khác hoặc operation đang xử lý. | Đọc response và query status; đưa vào `NEEDS_REVIEW` nếu bất nhất. |
| `408/429/5xx` | Có thể tạm thời hoặc kết quả chưa chắc chắn. | Backoff + jitter và `Retry-After` khi phù hợp; giữ idempotency key. |
| Network timeout/reset | **Unknown outcome**: có thể đã ghi thành công ở provider. | Không suy “chưa làm”; query status/retry **cùng key**. |

### 6.1 Retry budget không chỉ là số lần

Một chính sách tốt cần có:

- **Maximum attempts** hoặc maximum age theo yêu cầu nghiệp vụ.
- **Exponential backoff với jitter**, tránh thundering herd.
- **Circuit breaker/bulkhead** khi provider đang lỗi rộng.
- **Deadline** cho việc xử lý và cảnh báo nếu outbox pending quá lâu.
- **Idempotency key retention** của provider đủ dài so với retry window.
- **Dead-letter/quarantine** cho lỗi vĩnh viễn và workflow `NEEDS_REVIEW` cho kết quả không xác định kéo dài.
- **Observability**: event ID, operation ID, attempt count, last error (đã sanitize), next retry và provider status.

**Đừng ACK message chỉ vì đã thử HTTP ba lần** nếu chưa có kết quả cuối hoặc chưa có durable handoff. Trường hợp cần cách ly khỏi hàng đợi chính, có thể commit intent kèm trạng thái cần xử lý trong DB hoặc đưa vào retry/DLQ **mà phải kiểm tra độ bền của bước bàn giao**.

### 6.2 Chọn NACK và DLX cho từng loại lỗi

Trong manual ACK:

```java
channel.basicAck(tag, false);           // nghiệp vụ/điểm bàn giao đã hoàn tất
channel.basicNack(tag, false, true);     // yêu cầu requeue: dễ hot-loop nếu lỗi vĩnh viễn
channel.basicNack(tag, false, false);    // không requeue, DLX nếu cấu hình hợp lệ
channel.basicReject(tag, false);        // từ chối một delivery, không requeue
```

Nếu DB transaction lỗi trước commit, **không ACK**. Bạn có thể ngừng consumer có kiểm soát để broker requeue, hoặc chuyển vào một luồng retry có backoff/retention rõ ràng. Không dùng `basicNack(requeue=true)` ngay lập tức trong một vòng lặp nhanh khi database/downstream đang down.

**Dead-letter không phải là một transaction end-to-end được bảo đảm ở mọi cấu hình.** Queue nguồn cần DLX/binding phù hợp, và việc dead-letter có thể chịu ràng buộc về độ tin cậy và queue type. Phải xác nhận message thực sự đến DLQ trước khi coi đó là bàn giao an toàn.

### 6.3 Consumer delivery acknowledgement timeout

Giữ delivery Unacked trong lúc gọi API chậm nhiều phút có thể khiến broker đóng channel theo cơ chế consumer acknowledgement timeout (tùy RabbitMQ version/config). Khi đó message có thể redeliver trong lúc request HTTP cũ vẫn chạy, gia tăng tác dụng phụ trùng.

**Biện pháp chính** không phải tăng timeout vô hạn, mà là chọn **durable handoff** cho quy trình dài, chia thành bước bền vững, giới hạn prefetch/concurrency và dùng idempotency key; chỉ điều chỉnh timeout sau khi hiểu thời gian xử lý thực.

## 7. Câu hỏi quyết định: ACK trước, trong hay sau lời gọi HTTP?

**Không có đáp án duy nhất cho mọi hệ thống.** Tuy nhiên có ba cách nhận diện quyết định sai:

1. **ACK trước khi gửi HTTP nhưng không lưu intent bền vững:** consumer crash làm mất việc bên ngoài → **sai** nếu công việc bắt buộc phải hoàn tất.
2. **Giữ Unacked hàng giờ trong khi bên ngoài xử lý bất đồng bộ:** tăng timeout/backlog và duplicate; nếu provider chỉ trả `202`, chờ trên delivery có thể không đem lại xác nhận cuối → cần saga/outbox.
3. **ACK khi HTTP timeout với giả định lỗi chắc chắn:** có thể provider đã commit; hoặc provider chưa thực hiện gì → message bị loại trong khi trạng thái chưa xác định.

Một quy tắc thực hành:

> **ACK tại thời điểm đã có bằng chứng bền vững rằng trách nhiệm của consumer đối với delivery này đã được hoàn thành hoặc bàn giao an toàn.** “Bàn giao an toàn” đòi nơi nhận có lưu trữ/retry/monitoring thực sự; “đã gửi request” không đủ.

Hãy xem thêm **RPO, SLA, loại side effect, throughput, quyền kiểm soát API idempotency, và tính liên tục của outbox worker** trước khi quyết định kiến trúc.

## 8. Lab tích hợp: RabbitMQ + H2 inbox/outbox + HTTP mock có idempotency

Bài thực hành xây dựng **một pipeline giả lập gọi dịch vụ ngoài**. Consumer chỉ ACK sau khi đã commit một yêu cầu làm việc vào H2 local; dispatcher khác gọi API mock với **Idempotency-Key cố định**. API mock cũng có H2 riêng để ghi dấu tác dụng phụ và hỗ trợ thử **response bị mất sau khi server đã commit**.

Mục tiêu không phải tạo một bộ xử lý thanh toán thật, mà là **quan sát chính xác ranh giới ACK** và failure windows.

### 8.1 Topology và trách nhiệm từng thành phần

```mermaid
flowchart LR
    P["Publisher Java"] -->|"default exchange / queue name"| Q[("lab.ack.external.inbox.q")]
    Q -->|"manual delivery"| C["Consumer"]
    C -->|"Transaction COMMIT"| DB[("Local H2\ninbound_events + external_outbox")]
    C -.->|"ACK sau commit"| Q
    DB -->|"PENDING"| W["Dispatcher"]
    W -->|"HTTP POST\nIdempotency-Key"| S["Mock external service"]
    S --> RDB[("Remote H2\napplied_actions")]
    S -->|"200 / timeout"| W
    W -->|"DONE / RETRY / NEEDS_REVIEW"| DB
```

Các mode của một class Java độc lập:

| Lệnh | Vai trò |
|---|---|
| `setup` | Khai báo queue lab, DLX/DLQ, tạo schema local H2. |
| `publish evt-api-001` | Publish một event có ID ổn định; dùng publisher confirms. |
| `receive` | Nhận bằng `basic.get(autoAck=false)`, commit inbox + outbox rồi ACK. |
| `receive-hold` | Giống `receive` nhưng chờ Enter **sau commit, trước ACK**; dùng để mô phỏng crash. |
| `server` | Chạy HTTP mock ở `127.0.0.1:8765`; mỗi key được apply tối đa một lần trong remote H2. |
| `server-drop-first` | Chạy mock như trên nhưng **lần đầu thực sự apply một operation**, server commit rồi đóng response. Client nhận lỗi/timeout nhưng remote effect đã được ghi. |
| `dispatch` | Lấy một outbox action `PENDING` tới hạn, gửi POST với stable key; cập nhật DONE hoặc retry/review. |
| `inspect` | Xem số inbox/outbox theo trạng thái và số message Ready trong queue. |

**Dữ liệu demo:** tất cả queue/exchange có tiền tố `lab.ack.external.`; file H2 được lưu **trong thư mục dự án local**. Không chạy trên broker production, không dùng thông tin cá nhân, không thanh toán/gọi nhà vận chuyển thật.

### 8.2 Chuẩn bị Maven

Cấu trúc:

```text
rabbitmq-ack-external-lab/
├── pom.xml
└── src/main/java/demo/ExternalAckLab.java
```

`pom.xml` cho Java 17 và RabbitMQ Client 5.x:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>demo</groupId>
    <artifactId>rabbitmq-ack-external-lab</artifactId>
    <version>1.0-SNAPSHOT</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>com.rabbitmq</groupId>
            <artifactId>amqp-client</artifactId>
            <version>5.25.0</version>
        </dependency>
        <dependency>
            <groupId>com.fasterxml.jackson.core</groupId>
            <artifactId>jackson-databind</artifactId>
            <version>2.18.3</version>
        </dependency>
        <dependency>
            <groupId>com.h2database</groupId>
            <artifactId>h2</artifactId>
            <version>2.3.232</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.5.1</version>
            </plugin>
        </plugins>
    </build>
</project>
```

Dependency versions chỉ để minh họa API; dự án thực phải dùng phiên bản đã được quản lý, kiểm tra CVE/tương thích broker và tuân theo chính sách vận hành.

### 8.3 Mã `ExternalAckLab.java` — phần cấu hình và database

Trong **một file Java duy nhất**, đặt toàn bộ các phần mã từ mục 8.3 đến 8.6 vào class `ExternalAckLab` theo đúng thứ tự. Khối đầu tiên khai báo class và helper; các khối tiếp theo là **phần tiếp nối bên trong class**, không phải các file/class riêng.

```java
package demo;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;

import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.sql.Timestamp;
import java.time.Duration;
import java.time.Instant;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicBoolean;

public final class ExternalAckLab {

    private static final String QUEUE =
            "lab.ack.external.inbox.q";
    private static final String DLX =
            "lab.ack.external.dlx";
    private static final String DLQ =
            "lab.ack.external.dead.q";

    private static final String LOCAL_DB =
            "jdbc:h2:file:./lab-local-inbox-outbox";
    private static final String REMOTE_DB =
            "jdbc:h2:file:./lab-remote-effects";
    private static final String API_URL =
            "http://127.0.0.1:8765/demo/external-action";

    private static final ObjectMapper JSON = new ObjectMapper();

    private record Event(String eventId, String orderId) {}
    private record Pending(String operationId,
                           String orderId,
                           int attempts) {}

    private static String env(String name, String fallback) {
        String value = System.getenv(name);
        return value == null || value.isBlank() ? fallback : value;
    }

    private static ConnectionFactory factory() {
        ConnectionFactory cf = new ConnectionFactory();
        cf.setHost(env("RABBITMQ_HOST", "127.0.0.1"));
        cf.setPort(Integer.parseInt(
                env("RABBITMQ_PORT", "5672")));
        cf.setVirtualHost(env("RABBITMQ_VHOST", "/"));
        cf.setUsername(env("RABBITMQ_USER", "guest"));
        cf.setPassword(env("RABBITMQ_PASS", "guest"));
        return cf;
    }

    private static java.sql.Connection localDb() throws SQLException {
        return DriverManager.getConnection(LOCAL_DB, "sa", "");
    }

    private static java.sql.Connection remoteDb() throws SQLException {
        return DriverManager.getConnection(REMOTE_DB, "sa", "");
    }

    private static void setupLocalDb() throws SQLException {
        try (java.sql.Connection db = localDb();
             Statement stmt = db.createStatement()) {
            stmt.execute("""
                    CREATE TABLE IF NOT EXISTS inbound_events (
                        event_id VARCHAR(120) PRIMARY KEY,
                        order_id VARCHAR(120) NOT NULL,
                        received_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    )
                    """);
            stmt.execute("""
                    CREATE TABLE IF NOT EXISTS external_outbox (
                        operation_id VARCHAR(160) PRIMARY KEY,
                        order_id VARCHAR(120) NOT NULL,
                        status VARCHAR(20) NOT NULL,
                        attempt_count INTEGER NOT NULL DEFAULT 0,
                        next_attempt_at TIMESTAMP NOT NULL
                            DEFAULT CURRENT_TIMESTAMP,
                        last_error VARCHAR(500)
                    )
                    """);
        }
    }

    private static void setupRemoteDb() throws SQLException {
        try (java.sql.Connection db = remoteDb();
             Statement stmt = db.createStatement()) {
            stmt.execute("""
                    CREATE TABLE IF NOT EXISTS applied_actions (
                        operation_id VARCHAR(160) PRIMARY KEY,
                        order_id VARCHAR(120) NOT NULL,
                        applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    )
                    """);
        }
    }

    private static void setupQueue(Channel channel) throws IOException {
        channel.exchangeDeclare(DLX, BuiltinExchangeType.DIRECT, true);
        channel.queueDeclare(DLQ, true, false, false, null);
        channel.queueBind(DLQ, DLX, "invalid");

        channel.queueDeclare(
                QUEUE, true, false, false,
                Map.of(
                        "x-dead-letter-exchange", DLX,
                        "x-dead-letter-routing-key", "invalid")
        );
    }

    private static String requiredText(JsonNode json, String name) {
        JsonNode value = json.get(name);
        if (value == null || !value.isTextual()
                || value.asText().isBlank()) {
            throw new IllegalArgumentException(
                    "Missing/invalid field: " + name);
        }
        return value.asText();
    }

    private static Event parse(byte[] body)
            throws JsonProcessingException {
        JsonNode json = JSON.readTree(body);
        if (json == null || !json.isObject()) {
            throw new IllegalArgumentException("Expected JSON object");
        }

        if (!"demo.external.requested".equals(
                requiredText(json, "eventType"))) {
            throw new IllegalArgumentException("Wrong eventType");
        }

        JsonNode version = json.get("schemaVersion");
        if (version == null || !version.canConvertToInt()
                || version.asInt() != 1) {
            throw new IllegalArgumentException(
                    "Unsupported schemaVersion");
        }

        Event event = new Event(
                requiredText(json, "eventId"),
                requiredText(json, "orderId")
        );

        if (!event.eventId().matches("[A-Za-z0-9._-]{1,100}")
                || !event.orderId().matches("[A-Za-z0-9._-]{1,100}")) {
            throw new IllegalArgumentException("Invalid ID format");
        }

        return event;
    }

    private static String opId(String eventId) {
        return eventId + ":external-action";
    }

    private static String lookupLocalOrder(
            String table, String keyColumn, String id)
            throws SQLException {

        // Internal constants only: not interpolated from user input.
        try (java.sql.Connection db = localDb();
             PreparedStatement ps = db.prepareStatement(
                     "SELECT order_id FROM " + table
                     + " WHERE " + keyColumn + " = ?")) {
            ps.setString(1, id);
            try (ResultSet rs = ps.executeQuery()) {
                return rs.next() ? rs.getString(1) : null;
            }
        }
    }

    // Một transaction bền vững ghi cả inbox lẫn outbox intent.
    // true: event mới; false: đã commit event tương đương trước đó.
    private static boolean acceptEvent(Event event)
            throws SQLException {
        try (java.sql.Connection db = localDb()) {
            db.setAutoCommit(false);

            try {
                try (PreparedStatement ps = db.prepareStatement(
                        "INSERT INTO inbound_events"
                        + "(event_id, order_id) VALUES (?, ?)")) {
                    ps.setString(1, event.eventId());
                    ps.setString(2, event.orderId());
                    ps.executeUpdate();
                }

                try (PreparedStatement ps = db.prepareStatement(
                        "INSERT INTO external_outbox"
                        + "(operation_id, order_id, status)"
                        + " VALUES (?, ?, 'PENDING')")) {
                    ps.setString(1, opId(event.eventId()));
                    ps.setString(2, event.orderId());
                    ps.executeUpdate();
                }

                db.commit();
                return true;

            } catch (SQLException e) {
                db.rollback();

                if ("23505".equals(e.getSQLState())) {
                    String previous = lookupLocalOrder(
                            "inbound_events", "event_id",
                            event.eventId());
                    String outbox = lookupLocalOrder(
                            "external_outbox", "operation_id",
                            opId(event.eventId()));

                    // Bảo vệ bất biến: inbox và outbox phải tồn
                    // tại đồng thời và có cùng orderId.
                    if (event.orderId().equals(previous)
                            && event.orderId().equals(outbox)) {
                        return false;
                    }
                    if (previous != null) {
                        throw new IllegalArgumentException(
                                "Duplicate eventId with different "
                                + "payload or missing outbox");
                    }
                }
                throw e;
            }
        }
    }
```

### 8.4 Mã tiếp theo — RabbitMQ publish, consume và ACK

**Tiếp nối bên trong cùng class** `ExternalAckLab` sau phương thức `acceptEvent` ở mục 8.3:

```java
    private static void publish(Channel channel, String eventId)
            throws Exception {

        Event event = new Event(eventId, "order-demo-001");
        if (!event.eventId().matches("[A-Za-z0-9._-]{1,100}")) {
            throw new IllegalArgumentException("Invalid eventId");
        }

        byte[] body = JSON.writeValueAsBytes(Map.of(
                "eventId", event.eventId(),
                "eventType", "demo.external.requested",
                "schemaVersion", 1,
                "orderId", event.orderId()
        ));

        AMQP.BasicProperties props =
                new AMQP.BasicProperties.Builder()
                        .contentType("application/json")
                        .contentEncoding("UTF-8")
                        .deliveryMode(2)
                        .messageId(event.eventId())
                        .build();

        AtomicBoolean returned = new AtomicBoolean(false);
        channel.addReturnListener(msg -> {
            returned.set(true);
            System.err.println(
                    "BASIC.RETURN: " + msg.getReplyText());
        });

        channel.confirmSelect();
        channel.basicPublish(
                "", QUEUE, true, props, body);
        channel.waitForConfirmsOrDie(5_000);

        if (returned.get()) {
            throw new IllegalStateException("Unroutable publish");
        }
        System.out.println("PUBLISHED eventId=" + event.eventId());
    }

    private static void receive(Channel channel, boolean hold)
            throws Exception {

        // basic.get cho lab: một delivery Unacked dễ quan sát.
        // Production thường dùng basic.consume hoặc @RabbitListener.
        GetResponse delivery = channel.basicGet(QUEUE, false);
        if (delivery == null) {
            System.out.println("No Ready message");
            return;
        }

        long tag = delivery.getEnvelope().getDeliveryTag();
        System.out.println("DeliveryTag=" + tag
                + ", redelivered="
                + delivery.getEnvelope().isRedeliver());

        try {
            Event event = parse(delivery.getBody());
            boolean newEvent = acceptEvent(event);

            System.out.println(
                    "LOCAL COMMIT done. New inbox/outbox? " + newEvent);
            System.out.println("External action remains PENDING/DONE"
                    + " independently of queue ACK.");

            if (hold) {
                System.out.println(
                        "Now UNACKED. Observe the queue; "
                        + "press Enter to ACK, or Ctrl+C to crash.");
                System.in.read();
            }

            // ACK SAU khi DB đã ghi bền vững cả inbox/outbox.
            // Không gọi HTTP trực tiếp trong consumer này.
            channel.basicAck(tag, false);
            System.out.println("ACK sent after durable handoff");

        } catch (JsonProcessingException | IllegalArgumentException e) {
            System.err.println(
                    "Invalid event: " + e.getMessage());
            channel.basicReject(tag, false); // lab DLX → DLQ

        } catch (SQLException e) {
            System.err.println(
                    "Local DB transaction failed: " + e.getMessage());
            // Không ACK/NACK ngay để tránh hot retry khi DB lỗi.
            // try-with-resources đóng channel cuối lần chạy;
            // broker sẽ requeue delivery chưa được ACK.
        }
    }

    private static Pending dueAction() throws SQLException {
        try (java.sql.Connection db = localDb();
             PreparedStatement ps = db.prepareStatement("""
                     SELECT operation_id, order_id, attempt_count
                     FROM external_outbox
                     WHERE status = 'PENDING'
                       AND next_attempt_at <= CURRENT_TIMESTAMP
                     ORDER BY next_attempt_at, operation_id
                     LIMIT 1
                     """);
             ResultSet rs = ps.executeQuery()) {

            if (!rs.next()) {
                return null;
            }
            return new Pending(
                    rs.getString("operation_id"),
                    rs.getString("order_id"),
                    rs.getInt("attempt_count"));
        }
    }

    private static void markDone(String operationId)
            throws SQLException {
        try (java.sql.Connection db = localDb();
             PreparedStatement ps = db.prepareStatement("""
                     UPDATE external_outbox
                     SET status='DONE', last_error=NULL
                     WHERE operation_id=?
                     """)) {
            ps.setString(1, operationId);
            ps.executeUpdate();
        }
    }

    private static void markReview(String operationId, String reason)
            throws SQLException {
        try (java.sql.Connection db = localDb();
             PreparedStatement ps = db.prepareStatement("""
                     UPDATE external_outbox
                     SET status='NEEDS_REVIEW', last_error=?
                     WHERE operation_id=?
                     """)) {
            ps.setString(1, reason);
            ps.setString(2, operationId);
            ps.executeUpdate();
        }
    }

    private static void scheduleRetry(Pending action, String reason)
            throws SQLException {

        int nextAttempt = action.attempts() + 1;
        if (nextAttempt >= 5) {
            markReview(action.operationId(),
                    "Retry budget exhausted: " + reason);
            System.err.println(
                    "NEEDS_REVIEW: retry budget exhausted");
            return;
        }

        // Demo backoff 2, 4, 8, 16 giây; production thêm jitter
        // và Retry-After/deadline của từng external API.
        long delaySeconds = 1L << nextAttempt;
        Timestamp nextAt = Timestamp.from(
                Instant.now().plusSeconds(delaySeconds));

        try (java.sql.Connection db = localDb();
             PreparedStatement ps = db.prepareStatement("""
                     UPDATE external_outbox
                     SET attempt_count=attempt_count+1,
                         next_attempt_at=?,
                         last_error=?
                     WHERE operation_id=?
                     """)) {
            ps.setTimestamp(1, nextAt);
            ps.setString(2, reason);
            ps.setString(3, action.operationId());
            ps.executeUpdate();
        }
        System.out.println(
                "PENDING retry in " + delaySeconds + " seconds");
    }
```

**Vì sao consumer này ACK dù remote chưa nhận request?** `acceptEvent` commit **inbox và outbox trong cùng transaction**. Khi RabbitMQ nhận ACK và loại message khỏi queue, ý định gọi remote vẫn nằm trong database bền vững dưới trạng thái `PENDING`. Dispatcher chịu trách nhiệm tiếp theo; nếu nó down thì outbox backlog tăng và phải được giám sát, **không** được lặng lẽ coi là hoàn tất.

### 8.5 Mã tiếp theo — dispatcher gọi HTTP và phân loại kết quả

```java
    private static void dispatchOnce() throws Exception {
        Pending action = dueAction();
        if (action == null) {
            System.out.println(
                    "No due PENDING outbox action");
            return;
        }

        System.out.println("Dispatching operationId="
                + action.operationId());

        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .build();

        // Không tạo key ngẫu nhiên trên mỗi retry.
        String requestJson = JSON.writeValueAsString(Map.of(
                "operationId", action.operationId(),
                "orderId", action.orderId()
        ));

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create(API_URL))
                .timeout(Duration.ofSeconds(3))
                .header("Content-Type", "application/json")
                .header("Idempotency-Key", action.operationId())
                .POST(HttpRequest.BodyPublishers.ofString(
                        requestJson, StandardCharsets.UTF_8))
                .build();

        try {
            HttpResponse<String> response = client.send(
                    request,
                    HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8)
            );

            int code = response.statusCode();
            System.out.println("HTTP status=" + code);

            // HTTP mock trong bài chỉ trả 200 khi effect đã
            // thật sự được apply hoặc đã được apply trước đó.
            if (code == 200 || code == 201) {
                markDone(action.operationId());
                System.out.println(
                        "OUTBOX DONE: " + action.operationId());

            } else if (code == 408 || code == 429
                    || code >= 500) {
                scheduleRetry(action, "HTTP " + code);

            } else {
                // 202/409/4xx khác cần đọc API contract, status
                // query/đối soát. Không giả định đã hoàn tất.
                markReview(action.operationId(), "HTTP " + code);
                System.err.println(
                        "NEEDS_REVIEW (not confirmed terminal success)");
            }

        } catch (IOException e) {
            // Timeout/reset sau khi gửi: UNKNOWN OUTCOME.
            // KHÔNG đánh dấu DONE, cũng không dùng key mới.
            scheduleRetry(action,
                    "Unknown HTTP outcome: "
                    + e.getClass().getSimpleName());

        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw e; // PENDING vẫn còn để lần chạy sau retry.
        }
    }

    private static void inspect(Channel channel) throws Exception {
        AMQP.Queue.DeclareOk info =
                channel.queueDeclarePassive(QUEUE);
        System.out.println("RabbitMQ Ready="
                + info.getMessageCount()
                + ", consumers=" + info.getConsumerCount());
        System.out.println(
                "Check Unacked/Total using Management UI/CLI/API");

        try (java.sql.Connection db = localDb();
             Statement stmt = db.createStatement()) {

            try (ResultSet rs = stmt.executeQuery(
                    "SELECT COUNT(*) FROM inbound_events")) {
                rs.next();
                System.out.println("Local inbox count=" + rs.getInt(1));
            }

            try (ResultSet rs = stmt.executeQuery("""
                    SELECT status, COUNT(*) AS total
                    FROM external_outbox GROUP BY status
                    ORDER BY status
                    """)) {
                while (rs.next()) {
                    System.out.println(
                            "Outbox " + rs.getString("status")
                            + "=" + rs.getInt("total"));
                }
            }
        }
    }
```

**Giới hạn trong demo:** dispatcher `dispatchOnce` chỉ lấy một hàng `PENDING` trên **một tiến trình duy nhất**. Nếu nhiều dispatcher cùng chạy, việc `SELECT` rồi POST không đủ để ngăn hai tiến trình chọn một hàng. Production nên **atomic claim/lease** bằng transaction, optimistic locking hoặc `FOR UPDATE SKIP LOCKED` theo DB; external idempotency vẫn cần thiết vì request có thể lặp khi lease hết hạn, commit kết quả thất bại hoặc network timeout.

**Retry budget:** sau một số lỗi, code chuyển action sang `NEEDS_REVIEW` để người vận hành đối soát. **Không tự xóa action**, không tự cho rằng external chưa apply. Đối với hệ thống thật, hãy đặt lịch chạy dispatcher, thêm metrics và chọn chính sách retry theo SLA, provider status API, idempotency retention.

### 8.6 Mã tiếp theo — HTTP service giả lập, command-line và đóng class

```java
    private static void writeJson(
            HttpExchange exchange, int code, String json)
            throws IOException {

        byte[] data = json.getBytes(StandardCharsets.UTF_8);
        exchange.getResponseHeaders().set(
                "Content-Type", "application/json");
        exchange.sendResponseHeaders(code, data.length);

        try (OutputStream out = exchange.getResponseBody()) {
            out.write(data);
        }
    }

    private static String lookupRemoteOrder(String operationId)
            throws SQLException {
        try (java.sql.Connection db = remoteDb();
             PreparedStatement ps = db.prepareStatement(
                     "SELECT order_id FROM applied_actions"
                     + " WHERE operation_id=?")) {
            ps.setString(1, operationId);
            try (ResultSet rs = ps.executeQuery()) {
                return rs.next() ? rs.getString(1) : null;
            }
        }
    }

    // true: operation mới được apply;
    // false: operation có cùng key và payload đã apply trước đó.
    private static boolean applyRemote(
            String operationId, String orderId) throws SQLException {

        try (java.sql.Connection db = remoteDb()) {
            try (PreparedStatement ps = db.prepareStatement(
                    "INSERT INTO applied_actions"
                    + "(operation_id, order_id) VALUES (?, ?)")) {
                ps.setString(1, operationId);
                ps.setString(2, orderId);
                ps.executeUpdate();
                return true;

            } catch (SQLException e) {
                if ("23505".equals(e.getSQLState())) {
                    String previous = lookupRemoteOrder(operationId);
                    if (orderId.equals(previous)) {
                        return false; // Idempotent duplicate.
                    }
                    throw new IllegalArgumentException(
                            "Same idempotency key, different payload");
                }
                throw e;
            }
        }
    }

    private static void runServer(boolean dropFirst) throws Exception {
        setupRemoteDb();

        AtomicBoolean dropFirstApplied =
                new AtomicBoolean(dropFirst);

        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 8765), 0);

        server.createContext("/demo/external-action", exchange -> {
            try {
                if (!"POST".equals(exchange.getRequestMethod())) {
                    writeJson(exchange, 405,
                            "{\"error\":\"method not allowed\"}");
                    return;
                }

                String key = exchange.getRequestHeaders().getFirst(
                        "Idempotency-Key");
                if (key == null
                        || !key.matches("[A-Za-z0-9._:-]{1,160}")) {
                    writeJson(exchange, 400,
                            "{\"error\":\"invalid idempotency key\"}");
                    return;
                }

                byte[] bytes = exchange.getRequestBody().readAllBytes();
                JsonNode json = JSON.readTree(bytes);
                if (json == null || !json.isObject()) {
                    writeJson(exchange, 400,
                            "{\"error\":\"expected object\"}");
                    return;
                }

                String operationId = requiredText(
                        json, "operationId");
                String orderId = requiredText(json, "orderId");

                if (!key.equals(operationId)) {
                    writeJson(exchange, 409,
                            "{\"error\":\"key mismatch\"}");
                    return;
                }

                boolean newlyApplied;
                try {
                    newlyApplied = applyRemote(operationId, orderId);
                } catch (IllegalArgumentException mismatch) {
                    writeJson(exchange, 409,
                            "{\"error\":\"key reused for another order\"}");
                    return;
                }

                System.out.println(
                        "[REMOTE] operation=" + operationId
                        + ", newlyApplied=" + newlyApplied);

                // Mô phỏng: remote đã commit, nhưng response bị mất.
                // Chỉ làm với action MỚI, lần retry dùng lại key sẽ
                // trả 200 mà không ghi hiệu ứng lần hai.
                if (newlyApplied
                        && dropFirstApplied.compareAndSet(true, false)) {
                    System.err.println(
                            "[REMOTE] Dropped first response AFTER apply");
                    exchange.close();
                    return;
                }

                writeJson(exchange, 200,
                        "{\"status\":\"applied\"}");

            } catch (IllegalArgumentException invalid) {
                writeJson(exchange, 400,
                        "{\"error\":\"invalid request\"}");
            } catch (Exception e) {
                System.err.println("Remote mock error: " + e);
                try {
                    writeJson(exchange, 500,
                            "{\"error\":\"server failure\"}");
                } catch (IOException ignored) {
                    exchange.close();
                }
            }
        });

        server.createContext("/demo/applied-count", exchange -> {
            if (!"GET".equals(exchange.getRequestMethod())) {
                writeJson(exchange, 405,
                        "{\"error\":\"method not allowed\"}");
                return;
            }
            try (java.sql.Connection db = remoteDb();
                 Statement stmt = db.createStatement();
                 ResultSet rs = stmt.executeQuery(
                         "SELECT COUNT(*) FROM applied_actions")) {
                rs.next();
                writeJson(exchange, 200,
                        "{\"appliedCount\":" + rs.getInt(1) + "}");
            } catch (SQLException e) {
                writeJson(exchange, 500,
                        "{\"error\":\"database unavailable\"}");
            }
        });

        Runtime.getRuntime().addShutdownHook(
                new Thread(() -> server.stop(0)));

        server.start();
        System.out.println("Mock server at 127.0.0.1:8765");
        System.out.println(
                "Stop server with Ctrl+C (interactive terminal)");
        new CountDownLatch(1).await();
    }

    private static void usage() {
        System.out.println("Usage: ExternalAckLab "
                + "setup|publish <eventId>|receive|receive-hold"
                + "|dispatch|inspect|server|server-drop-first");
    }

    public static void main(String[] args) throws Exception {
        if (args.length < 1 || args.length > 2) {
            usage();
            return;
        }

        String mode = args[0];
        if (mode.equals("server")
                || mode.equals("server-drop-first")) {
            if (args.length != 1) {
                usage();
                return;
            }
            runServer(mode.equals("server-drop-first"));
            return;
        }

        if (mode.equals("dispatch") || mode.equals("inspect")) {
            if (args.length != 1) {
                usage();
                return;
            }
            setupLocalDb();
            if (mode.equals("dispatch")) {
                dispatchOnce();
            } else {
                try (Connection connection = factory().newConnection();
                     Channel channel = connection.createChannel()) {
                    inspect(channel);
                }
            }
            return;
        }

        if (!mode.equals("setup") && !mode.equals("publish")
                && !mode.equals("receive")
                && !mode.equals("receive-hold")) {
            usage();
            return;
        }

        if ((mode.equals("publish") && args.length != 2)
                || (!mode.equals("publish") && args.length != 1)) {
            usage();
            return;
        }

        try (Connection connection = factory().newConnection();
             Channel channel = connection.createChannel()) {

            setupQueue(channel);
            setupLocalDb();

            switch (mode) {
                case "setup" ->
                        System.out.println("Lab topology and DB ready");
                case "publish" -> publish(channel, args[1]);
                case "receive" -> receive(channel, false);
                case "receive-hold" -> receive(channel, true);
                default -> throw new IllegalStateException(mode);
            }
        }
    }
} // Hết class ExternalAckLab.
```

**Ý nghĩa của HTTP mock:** `applied_actions` ở **H2 remote riêng** mô phỏng tác dụng phụ của provider, không bị rollback bởi transaction inbox/outbox local. Nếu server đã ghi `applied_actions` rồi mất response, dispatcher vẫn không biết chắc thành công; lần retry **cùng `Idempotency-Key`** sẽ trả `200` mà **không tăng số hiệu ứng ở remote DB**.

**Không dùng trực tiếp ví dụ server mock cho môi trường thật:** nó chỉ mở ở loopback, không có TLS/auth, không có request size limit đầy đủ, thiếu concurrency controls/robustness. Dùng nó để học cơ chế idempotency, không phải để thay thế một payment/shipping provider thực tế.

## 9. Chạy lab: ba tình huống ACK và external result

### 9.1 Chuẩn bị tài khoản

Code Java mặc định kết nối `127.0.0.1:5672`, vhost `/`, `guest/guest`. RabbitMQ thường hạn chế user `guest` ở loopback. Nếu dùng tài khoản lab riêng, đặt biến môi trường, không ghi mật khẩu vào code.

**Bash:**

```bash
export RABBITMQ_HOST=127.0.0.1
export RABBITMQ_PORT=5672
export RABBITMQ_VHOST=/
export RABBITMQ_USER=lab-admin
read -r -s -p "RabbitMQ password: " RABBITMQ_PASS
echo
export RABBITMQ_PASS
```

**Windows PowerShell:**

```powershell
$env:RABBITMQ_HOST = "127.0.0.1"
$env:RABBITMQ_PORT = "5672"
$env:RABBITMQ_VHOST = "/"
$env:RABBITMQ_USER = "lab-admin"
$env:RABBITMQ_PASS = Read-Host "RabbitMQ password"
```

Chạy các lệnh Maven từ **thư mục dự án `rabbitmq-ack-external-lab`** chứa `pom.xml`. Đảm bảo không có tiến trình khác đang sử dụng queue lab và port 8765.

### 9.2 Kịch bản A — ACK sau khi bàn giao bền vững

**Bước 1.** Khai báo queue và tạo schema:

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.ExternalAckLab -Dexec.args=setup
```

**Bước 2.** Gửi một event có ID ổn định:

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.ExternalAckLab -Dexec.args="publish evt-api-001"
```

Nếu queue trước đó trống và không có consumer khác, RabbitMQ hiển thị `Ready=1, Unacked=0, Total=1`.

**Bước 3.** Giao cho consumer nhưng **chưa ACK**:

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.ExternalAckLab -Dexec.args=receive-hold
```

Console in `LOCAL COMMIT done` rồi chờ Enter. **Đừng nhấn Enter ngay.** Ở thời điểm này:

```text
RabbitMQ:
  Ready=0
  Unacked=1
  Total=1

Local H2:
  inbound_events = 1
  external_outbox PENDING = 1

Remote HTTP service:
  Chưa được gọi; applied_actions chưa tăng
```

**Bước 4.** Nhấn Enter ở consumer. Broker nhận ACK, queue về Total=0, **nhưng external outbox vẫn PENDING**. Đây là hành vi **đúng**, bởi đã bàn giao bền vững mà chưa hoàn tất external step.

**Bước 5.** Ở terminal riêng, mở HTTP mock:

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.ExternalAckLab -Dexec.args=server
```

Service chạy tại `http://127.0.0.1:8765`; để terminal này mở, Ctrl+C khi kết thúc bài. Trong terminal khác gọi dispatcher:

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.ExternalAckLab -Dexec.args=dispatch
```

Nếu response `200`, dispatcher cập nhật local outbox `DONE`. Chạy:

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.ExternalAckLab -Dexec.args=inspect

curl "http://127.0.0.1:8765/demo/applied-count"
```

Kỳ vọng:

```text
Local inbox count=1
Outbox DONE=1
Remote: {"appliedCount":1}
RabbitMQ: Ready=0, Unacked=0, Total=0
```

**Không nên cố tình purge queue để được số Ready=0** nếu lab có event cũ. Khi chạy nhiều lần, so sánh mức tăng theo `eventId` thay vì yêu cầu tổng số global phải bằng 1.

### 9.3 Kịch bản B — Consumer chết sau commit nhưng trước ACK

Để chứng minh ACK không thể atomic với DB:

1. Gửi event mới `evt-api-002`.
2. Chạy `receive-hold`; đợi log **`LOCAL COMMIT done`**.
3. **Ctrl+C trước khi nhấn Enter**. Process bị dừng, channel/connection đóng khi broker phát hiện.
4. Quan sát message có thể được requeue về Ready. Đồng thời H2 local đã có inbox/outbox cho `evt-api-002`.
5. Chạy `receive`. Lần này `acceptEvent` gặp unique event ID và kiểm tra cả inbox + outbox, in **`New inbox/outbox? false`**, rồi ACK.
6. Chạy `inspect`; số inbox/outbox không tăng thêm bởi redelivery.
7. Gọi `dispatch` và quan sát external effect của event mới.

**Diễn giải:** RabbitMQ thực hiện **at-least-once delivery** ở đây; consumer **idempotent** biến nhiều delivery của cùng một event thành **một intent bền vững**.

### 9.4 Kịch bản C — Remote đã thực hiện, nhưng response bị mất

Đây là thử nghiệm khác biệt so với chỉ mô phỏng DB commit–ACK.

1. Không chạy mode `server` cùng lúc. Dừng server bình thường bằng Ctrl+C.
2. Khởi động mock ở mode **`server-drop-first`**:

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.ExternalAckLab -Dexec.args=server-drop-first
```

3. Publish event ID mới, ví dụ `evt-api-003`, rồi `receive`:

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.ExternalAckLab -Dexec.args="publish evt-api-003"
mvn -q compile exec:java -Dexec.mainClass=demo.ExternalAckLab -Dexec.args=receive
```

4. Gọi dispatcher. HTTP mock **ghi `applied_actions` và commit**, rồi cố tình đóng response của operation **mới đầu tiên**:

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.ExternalAckLab -Dexec.args=dispatch
```

5. Client thường nhận `IOException`/response error; outbox vẫn **PENDING** với `next_attempt_at` trong tương lai. Trên terminal remote sẽ có log:

```text
[REMOTE] operation=evt-api-003:external-action, newlyApplied=true
[REMOTE] Dropped first response AFTER apply
```

6. Kiểm tra remote:

```bash
curl "http://127.0.0.1:8765/demo/applied-count"
```

Remote count đã tăng **1** cho event mới, mặc dù client không nhận được response thành công. Đợi qua backoff (lần đầu khoảng 2 giây) rồi chạy `dispatch` lần nữa với **cùng operation ID**.

7. Mock đọc unique operation key đã có, in `newlyApplied=false` và trả `200`. Dispatcher đánh dấu local outbox `DONE`. Remote **không** tạo thêm action thứ hai cho event đó.

**Kết luận kịch bản C:** HTTP timeout/connection reset **không chứng minh provider chưa làm gì**. Retry giữ nguyên idempotency key và một ledger ở phía external giúp tránh thực thi side effect hai lần.

### 9.5 PowerShell chạy các mode

Trong PowerShell, nên quote tham số Maven:

```powershell
mvn -q compile exec:java "-Dexec.mainClass=demo.ExternalAckLab" "-Dexec.args=setup"

mvn -q compile exec:java "-Dexec.mainClass=demo.ExternalAckLab" "-Dexec.args=publish evt-api-001"

mvn -q compile exec:java "-Dexec.mainClass=demo.ExternalAckLab" "-Dexec.args=receive-hold"

mvn -q compile exec:java "-Dexec.mainClass=demo.ExternalAckLab" "-Dexec.args=server-drop-first"

mvn -q compile exec:java "-Dexec.mainClass=demo.ExternalAckLab" "-Dexec.args=dispatch"

mvn -q compile exec:java "-Dexec.mainClass=demo.ExternalAckLab" "-Dexec.args=inspect"

curl.exe "http://127.0.0.1:8765/demo/applied-count"
```

**Thời gian thử nghiệm:** các chế độ `server`/`server-drop-first` là **long-running**; chạy trong terminal riêng rồi Ctrl+C để dừng. Code dùng H2 file để lưu kết quả qua restart. Dữ liệu của những lần chạy trước còn trong DB nên số tổng có thể lớn hơn kỳ vọng; theo dõi event IDs mới, đừng xóa file database nếu còn cần điều tra.

### 9.6 Bảng kết quả cần đối chiếu

| Mốc | Ready | Unacked | Local outbox | External effect |
|---|---:|---:|---|---|
| Publish event mới, chưa consume | +1 | Không đổi | Chưa có intent mới | Chưa có action mới |
| Consumer đã commit inbox/outbox, chờ ACK | -1 | +1 | PENDING thêm 1 | Chưa gọi |
| Sau ACK | 0 (trong queue riêng một event) | 0 | **PENDING** | Chưa gọi |
| Remote xử lý thành công và nhận 200 | 0 | 0 | **DONE** | Đã ghi 1 action |
| Remote commit nhưng response mất | 0 | 0 | **PENDING / retry** | Đã ghi 1 action |
| Retry cùng idempotency key | 0 | 0 | **DONE** nếu 200 | **Vẫn chỉ 1 action** |
| Consumer chết trước ACK, message redelivery | Có thể Ready trở lại | Tùy thời điểm | Inbox/outbox đã commit, không nhân đôi | Không cần nhân đôi |

**Ghi nhớ:** RabbitMQ `Total=0` sau ACK chỉ thể hiện **consumer đã bàn giao trách nhiệm vào local outbox**. External effect có hoàn tất hay không phải xem **outbox status và remote ledger**, không suy từ queue depth.

## 10. Spring AMQP: ACK sau local transaction và workflow external

Spring AMQP sử dụng `RabbitTemplate`, `@RabbitListener` và listener containers. Dù dùng framework, thứ tự commit và thời điểm ACK vẫn là quyết định nghiệp vụ.

### 10.1 Phân biệt ba ACK modes

| Chế độ | Ai ACK? | Ý nghĩa thực tế |
|---|---|---|
| RabbitMQ Java Client `autoAck=true` | Broker coi delivery được xác nhận ngay khi giao, không chờ xử lý. | Nguy cơ mất tác vụ nếu consumer crash. |
| Spring AMQP `AcknowledgeMode.AUTO` | Container thường ACK sau khi listener trả về thành công. | Khi listener xử lý đồng bộ, có thể kết hợp transaction/error handling. |
| Spring AMQP `AcknowledgeMode.MANUAL` | Listener tự gọi `basicAck`/`basicNack` bằng channel và delivery tag. | Cho phép định nghĩa điểm ACK sau commit/handoff rõ ràng. |
| Spring AMQP `AcknowledgeMode.NONE` | Chế độ không chờ manual acknowledgement. | Không phù hợp khi cần xử lý bền vững trước ACK. |

**`AUTO` của Spring không tương đương `autoAck=true` của Java Client.** Spring AUTO thường còn giữ delivery Unacked trong thời gian listener làm việc và container ACK khi callback thành công; Java `autoAck=true` thì broker không chờ callback.

### 10.2 Cấu hình listener factory MANUAL

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class DurableHandoffListenerConfig {

    @Bean("durableHandoffFactory")
    public SimpleRabbitListenerContainerFactory handoffFactory(
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory f =
                new SimpleRabbitListenerContainerFactory();
        f.setConnectionFactory(connectionFactory);
        f.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        f.setPrefetchCount(10);
        f.setConcurrentConsumers(2);
        f.setMaxConcurrentConsumers(2);
        return f;
    }
}
```

Prefetch=10 và 2 consumers chỉ là điểm bắt đầu cho lab; throughput/DB/API capacity thực tế quyết định sizing. Với 2 consumers, tổng Unacked có thể lớn hơn 10 theo semantics prefetch per-consumer của RabbitMQ.

### 10.3 DB service: transaction chứa cả inbox và outbox

Ví dụ minh họa **Spring JDBC + PostgreSQL**. Bảng phải tồn tại với unique constraint cho `event_id`, `operation_id`. Thứ tự statement giúp duplicate không sinh thêm outbox; `ON CONFLICT` là cú pháp PostgreSQL, không phải SQL chuẩn cho mọi hệ.

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class InboundHandoffService {

    private final JdbcTemplate jdbc;

    public InboundHandoffService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void acceptOnce(String eventId, String orderId) {
        int inserted = jdbc.update("""
                INSERT INTO inbound_events(event_id, order_id)
                VALUES (?, ?)
                ON CONFLICT (event_id) DO NOTHING
                """, eventId, orderId);

        if (inserted == 0) {
            String previousOrder = jdbc.queryForObject(
                    "SELECT order_id FROM inbound_events"
                    + " WHERE event_id=?",
                    String.class, eventId);

            String operation = eventId + ":external-action";
            String outboxOrder = jdbc.queryForObject(
                    "SELECT order_id FROM external_outbox"
                    + " WHERE operation_id=?",
                    String.class, operation);

            if (!orderId.equals(previousOrder)
                    || !orderId.equals(outboxOrder)) {
                throw new IllegalArgumentException(
                        "Duplicate ID conflict or outbox missing");
            }
            return; // Đã accept trước đó; không insert lần hai.
        }

        jdbc.update("""
                INSERT INTO external_outbox
                    (operation_id, order_id, status)
                VALUES (?, ?, 'PENDING')
                """, eventId + ":external-action", orderId);

        // Spring transaction interceptor COMMIT khi method return
        // về phía caller qua @Transactional proxy.
    }
}
```

Khi `acceptOnce` được gọi qua **Spring-managed proxy** từ bean khác, `@Transactional` commit transaction trước khi lời gọi quay lại listener. Nếu insert outbox lỗi, transaction rollback cả inbound event marker; listener **không được ACK thành công**.

### 10.4 Listener ACK sau khi service commit

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.dao.DataAccessException;
import org.springframework.stereotype.Service;

@Service
public class HandoffConsumer {

    private final InboundHandoffService business;
    private final ObjectMapper mapper;

    public HandoffConsumer(
            InboundHandoffService business,
            ObjectMapper mapper) {
        this.business = business;
        this.mapper = mapper;
    }

    @RabbitListener(
            queues = "lab.ack.external.inbox.q",
            containerFactory = "durableHandoffFactory")
    public void onEvent(Message message, Channel channel)
            throws IOException {

        long tag = message.getMessageProperties().getDeliveryTag();

        try {
            JsonNode json = mapper.readTree(message.getBody());
            if (json == null
                    || !json.isObject()
                    || !"demo.external.requested".equals(
                            json.path("eventType").asText())
                    || json.path("schemaVersion").asInt(-1) != 1) {
                throw new IllegalArgumentException("Invalid schema");
            }

            String eventId = json.path("eventId").asText();
            String orderId = json.path("orderId").asText();
            if (eventId.isBlank() || orderId.isBlank()) {
                throw new IllegalArgumentException("Missing IDs");
            }

            // Transaction local + outbox commit trước khi return.
            business.acceptOnce(eventId, orderId);
            channel.basicAck(tag, false);

        } catch (JsonProcessingException
                | IllegalArgumentException permanent) {
            // Ví dụ: queue đã cấu hình DLX tới quarantine.
            channel.basicReject(tag, false);

        } catch (DataAccessException temporaryDbFailure) {
            // Không ACK. Để container/error strategy xử lý
            // recovery có backoff; tránh requeue nóng.
            // Không nuốt lỗi rồi để delivery Unacked mãi.
            throw temporaryDbFailure;
        }
    }
}
```

**Cần cấu hình Spring error handling đầy đủ:** với `MANUAL`, code ném exception trước ACK mà không có chính sách rõ có thể khiến delivery không được giải quyết như kỳ vọng; phải xác định listener container sẽ reject/requeue/đóng channel ra sao, và áp dụng retry advice, backoff, DLX hoặc một luồng dừng consumer có kiểm soát. Đoạn trên chỉ minh họa **vị trí ACK sau local transaction**, không phải cấu hình retry production hoàn chỉnh.

### 10.5 Dispatcher trong Spring

Một service khác (có thể chạy trong process khác) đọc outbox `PENDING`, **claim** action atomically, gọi `WebClient`/`RestClient`/`HttpClient` với idempotency key ổn định, rồi ghi DONE hoặc lịch retry.

```java
// Pseudocode minh họa; không phải class đầy đủ:
var job = outbox.claimOneDueAction(); // transaction/lease!
var key = job.operationId();

try {
    var result = externalClient.post(job.payload(), key);
    if (result.isTerminalSuccess()) {
        outbox.markDone(key);
    } else if (result.needsReconciliation()) {
        outbox.markReview(key, result.description());
    } else {
        outbox.scheduleRetry(key, backoff.next(job.attempt()));
    }
} catch (TimeoutException unknown) {
    outbox.scheduleRetryWithSameKey(key);
}
```

**Dispatcher không ACK RabbitMQ một lần nữa.** RabbitMQ delivery đã ACK khi transaction inbox/outbox commit. External effect sống trong lifecycle của **outbox action**. Khi external provider chưa chắc chắn đã commit, dùng status query hoặc retry cùng key; không mark DONE chỉ vì đã **gửi** request.

### 10.6 Vì sao `@Transactional` + RabbitMQ ACK không tự nguyên tử?

Một Spring `@Transactional` quản lý **transaction database** được cấu hình. `channel.basicAck` là một thao tác AMQP độc lập; không có distributed XA transaction mặc định giữa DB và broker. Kể cả dùng `channelTransacted=true` của RabbitTemplate/container hoặc transaction synchronization, vẫn phải đọc semantics cụ thể: **điểm commit DB và điểm commit AMQP có thể hỏng ở hai thời điểm khác nhau**.

**Giải pháp thiết kế:** giữ consumer idempotent và commit inbox/outbox bền vững, rồi ACK sau khi DB transaction thành công. Chấp nhận redelivery khi ACK thất lạc và xử lý duplicate theo event ID. Không viết tài liệu “Spring tự đảm bảo exactly-once” chỉ vì có annotation `@Transactional`.

## 11. Giám sát theo hai backlog: queue và outbox

### 11.1 Chỉ số RabbitMQ

Trong Management UI → **Queues and Streams** → queue:

- `Ready`: còn chờ giao.
- `Unacked`: consumer đã nhận nhưng chưa ACK.
- `Total`: hiện còn trong queue tại thời điểm đo.
- `Publish, Deliver/Get, Ack, Redeliver rates`: luồng hoạt động, không chỉ snapshot.
- `Consumers`, prefetch và channel lifecycle: năng lực tiêu thụ, khả năng retry.
- `DLQ depth`: message bị reject/TTL/delivery limit và đã được route vào queue cách ly.

Quan sát CLI:

```bash
rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged messages consumers
```

Trong Docker container `rabbitmq-lab`:

```bash
docker exec rabbitmq-lab rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged messages consumers
```

Với Management HTTP API, vhost `/` encode thành `%2F`:

```bash
curl --user lab-admin \
  "http://127.0.0.1:15672/api/queues/%2F/lab.ack.external.inbox.q"
```

JSON chứa `messages_ready`, `messages_unacknowledged`, `messages` và `consumers`. Các số liệu có chu kỳ cập nhật và biến động cùng producer/consumer; không dùng một lần chụp duy nhất để kết luận về hiệu quả ACK.

### 11.2 Chỉ số outbox và external API

Cách B yêu cầu một bộ metric **ngoài RabbitMQ**:

| Metric | Lý do quan trọng |
|---|---|
| `outbox_pending_total` | Số operation đã được ACK ở RabbitMQ nhưng **chưa hoàn tất bên ngoài**. |
| `outbox_oldest_pending_age_seconds` | Nguy cơ vi phạm SLA khi dispatcher/service ngoài chậm. |
| `outbox_done_total` | Số operation được provider xác nhận theo contract. |
| `outbox_needs_review_total` | Việc cần đối soát thủ công, không được lặng lẽ bỏ qua. |
| `external_attempt_total{result=...}` | Tỷ lệ thành công, `429`, `5xx`, timeouts/unknown. |
| `external_latency_seconds` | Cơ sở điều chỉnh timeout, concurrency và backoff. |
| `remote_duplicate_key_total` | Theo dõi các retry mà provider trả kết quả idempotent. |
| `consumer_redelivery_rate` | Tần suất giao lại do crash/ACK thất lạc. |
| `inbox_duplicate_total` | Số lần nhận cùng event ID, có thể từ publisher retry hoặc redelivery. |

Ví dụ khi hệ thống gặp sự cố:

```text
RabbitMQ:
  Ready=0, Unacked=0
Local outbox:
  PENDING=2000, oldest pending age=45 minutes
External API:
  5xx tăng, 429 tăng
```

**Không** kết luận hệ thống “đã xử lý hết” vì RabbitMQ trống. Thực tế 2.000 tác vụ đã được bàn giao bền vững nhưng **chưa thực hiện xong**.

### 11.3 Log và truy vết

Mỗi luồng nên liên kết được:

```text
eventId → RabbitMQ messageId
       → local inbound_events
       → outbox operationId
       → HTTP Idempotency-Key
       → external response/status
       → DONE / NEEDS_REVIEW
```

Không đưa mật khẩu, authorization header, số thẻ, PII hoặc nội dung nhạy cảm vào log, routing key hay metric labels cardinality cao. Quy định retention cho outbox/inbox và DLQ theo nghiệp vụ, kiểm soát quyền đọc dữ liệu ở các nơi này.

## 12. Tương tác với retry queue, dead-letter, quorum queue và tải hệ thống

### 12.1 ACK/NACK ảnh hưởng đến các tầng khác nhau

- **Consumer ACK:** xác nhận delivery của **queue nguồn**. Không đồng nghĩa external action đã được thực hiện nếu dùng outbox.
- **Consumer NACK requeue=true:** yêu cầu broker giao lại từ queue nguồn; có thể gây vòng requeue nóng.
- **Consumer NACK/reject requeue=false:** có thể dead-letter qua DLX đã cấu hình; không tự bảo đảm DLQ còn dữ liệu nếu route/chuyển tiếp lỗi.
- **Retry queue với TTL/DLX:** có thể đưa message vào một queue delay rồi định tuyến về nguồn; phải bảo vệ khỏi loop vô hạn và theo dõi số lần thử.
- **Outbox retry:** độc lập với RabbitMQ queue nguồn; dispatcher retry HTTP theo `next_attempt_at` và operation ID đã lưu.
- **Quorum queue:** thêm replication, delivery-limit và các đặc tính tin cậy theo version; **không** biến HTTP+DB+ACK thành distributed transaction.

### 12.2 Quorum không thay thế idempotency

Ngay cả với quorum queue và publisher confirms, ACK có thể không đến broker do network fault sau khi database/external provider đã commit. Message có thể redeliver. **Idempotency ở consumer và provider** vẫn là điều kiện bắt buộc nếu side effect không được lặp.

### 12.3 Prefetch và external API latency

Giữ external call đồng bộ trước ACK với API chậm có thể dẫn đến:

- Unacked tăng sát mức prefetch.
- Nhiều connection HTTP chờ, memory/thread pool bị giữ.
- Delivery acknowledgement timeout hoặc crash gây hàng loạt redelivery.
- Khi provider phục hồi, nhiều retry đồng thời gây quá tải.

Cách B (outbox) giảm thời gian giữ RabbitMQ Unacked nhưng phải giới hạn **dispatcher concurrency**, có rate limit/backoff riêng cho provider. Không đẩy toàn bộ backlog ra external API trong một đợt mà không có capacity plan.

## 13. Troubleshooting: ACK và external API

| Triệu chứng | Nguyên nhân có thể | Kiểm tra/khắc phục |
|---|---|---|
| Queue trống nhưng khách hàng chưa thấy kết quả | Consumer đã ACK sau outbox commit; dispatcher chưa hoàn tất. | Xem `outbox PENDING`, oldest age, external errors, retry schedule. |
| Ready=0, Unacked cao kéo dài | Chờ HTTP đồng bộ, DB lock/slow, thiếu ACK, prefetch cao. | Đo handler latency, thread dump, timeout và ack rate. |
| DB đã commit nhưng message được giao lại | Broker chưa nhận ACK trước channel/connection close. | Kiểm tra `eventId` inbox, không làm side effect hai lần, ACK delivery mới. |
| External provider đã thực thi hai lần | Retry dùng **idempotency key mới**, provider không hỗ trợ dedupe hoặc key hết hạn. | Ổn định key, status query, provider retention, reconciliation. |
| External trả timeout nhưng sau đó thấy effect đã tạo | Response bị mất sau commit. | Coi là unknown outcome; retry same key hoặc query status, không tự tạo operation mới. |
| Outbox có cùng event thành hai hàng | Không có unique constraint/transaction hoặc operation key được tạo lại. | Atomic inbox/outbox, operation ID ổn định và unique key. |
| Hai dispatcher cùng gửi một operation | `SELECT` rồi POST không có claim/lock. | Atomic claim/lease và external idempotency; retry khi lease hết hạn. |
| HTTP `202` nhưng outbox đã DONE | Nhầm “accepted” với “completed”. | Phân tích API contract; lưu `PENDING_EXTERNAL` và poll/callback. |
| Lỗi `409` lặp lại | Cùng idempotency key nhưng payload khác, hoặc API semantics riêng. | Dừng retry mù, ghi `NEEDS_REVIEW`, đối soát payload/operation. |
| Consumer bị đóng channel sau ACK | ACK sai delivery tag/channel, ACK hai lần, protocol exception. | `multiple=false`, đúng channel, kiểm tra `406 PRECONDITION_FAILED` logs. |
| NACK requeue liên tục | DB/API down hoặc message poison. | Retry có backoff, hạn mức và DLQ/quarantine. |
| DLQ trống dù đã reject | Thiếu DLX/binding, queue type/transfer errors. | Xác minh topology, chính sách DLX và broker logs/metrics. |
| “Đã nhận confirm ACK” nhưng consumer chưa xử lý | Nhầm publisher confirm với consumer acknowledgement. | Theo dõi publish confirms/returns riêng với consumer ACK và business state. |
| H2 file bị khóa giữa hai process | Cùng database file bị truy cập theo chế độ embedded từ hai JVM. | Lab tách local H2 cho consumer/dispatcher tuần tự và remote H2 cho server; không mở remote file trực tiếp từ dispatcher. Production dùng DB server chung. |
| Cleanup làm mất bằng chứng sự cố | Purge queue hoặc xóa outbox/remote ledger khi vẫn đang điều tra. | Giữ retention và audit; chỉ dọn dữ liệu lab thuộc quyền sở hữu sau khi đã ghi nhận kết quả. |

## 14. Checklist thiết kế trước khi triển khai

| Câu hỏi | Cần có câu trả lời rõ |
|---|---|
| Điều kiện “hoàn thành” là gì? | DB commit? Provider terminal success? Hay durable handoff? |
| Ai sở hữu transaction? | Database nào, schema nào, unique constraint nào? |
| Ai sở hữu queue và topology? | Vhost, exchange, binding, queue, DLX, type, policy, quyền. |
| ACK mode là gì? | Java manual/auto hay Spring `AUTO`/`MANUAL`? |
| ACK xảy ra ở đâu? | Sau commit của proxy transaction? Sau terminal API result? |
| Mất ACK sau commit thì sao? | Redelivery có dedupe eventId/operationId? |
| HTTP timeout thì sao? | Unknown outcome, status query/retry same key? |
| Provider có idempotency không? | Key scope, retention, payload conflict và status query. |
| HTTP `202` nghĩa gì? | Có operation ID, callback/poll và timeout cho workflow chưa? |
| Nếu provider không hoạt động 24 giờ? | Retry budget, outbox retention, alert và SLO? |
| Nếu consumer/dispatcher chạy nhiều bản sao? | Atomic claim/locking, prefetch, concurrency, uniqueness? |
| Nếu event dữ liệu sai? | Reject/DLX, quarantine, alert, không hot-loop? |
| Nếu gửi trùng từ producer? | Event ID ổn định và consumer dedupe? |
| Nếu business effect là payment/email? | Idempotency/compensation và đối soát downstream? |
| Nếu queue trống nhưng outbox pending? | Monitoring cả queue và outbox đã có chưa? |
| Nếu cluster/quorum gặp lỗi? | Recovery, RTO, retention, data safety và replay? |
| Bảo mật thế nào? | TLS, secret manager, least privilege, log redaction và PII. |

**Điều kiện nghiệm thu kỹ thuật** của bài: giải thích được vì sao **ACK sau commit local outbox** có thể an toàn ngay cả khi external chưa xong, chỉ khi intent đã bền vững và có dispatcher/recovery; đồng thời chứng minh external response bị mất không được giải thích sai là “chắc chắn thất bại”.

## 15. Bài tập vận dụng

### Bài tập A — Chọn điểm ACK

Cho bốn tác vụ:

1. Cập nhật một bảng local DB khi nhận `customer.updated`.
2. Trừ tiền qua API có idempotency key và `GET /payments/{id}`.
3. Tạo shipment qua API có thể trả `202 Accepted`.
4. Nhận event, ghi outbox `shipment-create-requested` và ACK trước khi worker chạy.

Với từng tác vụ, vẽ timeline gồm nhận message, lưu bền vững, gọi API, ACK, và thời điểm trạng thái nghiệp vụ `DONE`. Nêu failure window và dedupe policy.

**Gợi ý:** (1) ACK sau DB commit; (2) ACK sau khi có terminal success hoặc durable state workflow; (3) chưa coi 202 là completed; (4) ACK sau khi inbox/outbox commit, workflow vẫn PENDING đến khi provider xác nhận.

### Bài tập B — Crash sau DB commit, trước ACK

Dùng `receive-hold`:

1. Publish `evt-homework-001`.
2. Đợi `LOCAL COMMIT done`, kiểm tra outbox PENDING.
3. Ctrl+C trước Enter.
4. Xem message redeliver rồi chạy `receive`.
5. Chứng minh chỉ có **một inbox row và một outbox row** cho event này.

**PASS:** sau redelivery, console in `New inbox/outbox? false` và queue được ACK; không tạo intent trùng.

### Bài tập C — HTTP response thất lạc

Dùng `server-drop-first`:

1. Publish + receive `evt-homework-002`.
2. Chạy `dispatch`: remote commit nhưng response bị đóng.
3. Đọc `/demo/applied-count`.
4. Retry `dispatch` sau backoff cùng operation key.
5. Xác minh outbox DONE và remote applied count chỉ tăng **một lần** cho event mới.

**PASS:** mô tả được tại sao client nhìn thấy failure nhưng remote effect đã xảy ra, và vì sao phải dùng stable idempotency key.

### Bài tập D — Provider không hỗ trợ idempotency

Giả sử API tạo shipment không nhận `Idempotency-Key`, chỉ trả ID sau thành công; một timeout xảy ra sau POST.

Hãy thiết kế cách tránh tạo shipment trùng bằng business operation ID, API search/status nếu có, hoặc adapter có ledger và reconciliation. Nếu API không cho truy vấn hay dedupe, giải thích **giới hạn bảo đảm** và khi nào cần xử lý thủ công thay vì retry mù.

### Bài tập E — Sửa lỗi thiết kế

Đoạn code:

```java
channel.basicAck(tag, false);
executor.submit(() -> externalClient.post(createRequest(event)));
```

Giải thích hai failure windows của nó; sửa theo hai phương án: (A) đồng bộ + idempotency + ACK sau kết quả terminal; (B) transaction inbox/outbox rồi ACK, dispatcher riêng.

### Mẫu báo cáo lab

```text
Ngày giờ:
RabbitMQ node/version/vhost:
Queue / DLX / DLQ:
Event ID:
Idempotency key:
ACK strategy: synchronous / durable handoff
Trước nhận: Ready=..., Unacked=..., Total=...
Sau local commit, trước ACK:
  Inbox row tồn tại?: ...
  Outbox state: ...
Sau ACK:
  RabbitMQ state: ...
  Outbox state: ...
External API:
  Lần 1 HTTP result / timeout:
  Đã commit remote?: ...
  Lần retry HTTP result:
  Remote applied count thay đổi bao nhiêu?:
  Outbox DONE / NEEDS_REVIEW / PENDING:
Dedupe:
  Redelivery xảy ra?: ...
  Inbox/outbox duplicate?: ...
Phân tích failure window:
Bằng chứng UI/CLI/HTTP/DB/log:
Kết luận PASS/FAIL:
```

## 16. Câu hỏi tự kiểm tra

1. Tại sao “đã nhận message” chưa đủ điều kiện ACK?
2. Với DB-only consumer, nên ACK trước hay sau transaction commit?
3. Nếu DB commit thành công nhưng ACK không đến broker, điều gì xảy ra?
4. Tại sao `eventId` khác `deliveryTag`?
5. Với consumer gọi HTTP đồng bộ, response timeout có chứng minh provider chưa thực thi không?
6. Tại sao retry HTTP phải giữ nguyên idempotency key?
7. Provider trả `202 Accepted` có thể coi là “hoàn tất” khi nào?
8. ACK trước HTTP có thể an toàn trong trường hợp nào?
9. Tại sao chỉ đưa việc HTTP vào thread pool RAM rồi ACK là nguy hiểm?
10. Transaction inbox/outbox cần ghi hai bảng trong cùng hay khác transaction?
11. Nếu hai worker cùng nhận một event ID, unique constraint giúp gì?
12. Nếu cùng event ID nhưng order ID khác thì nên làm gì?
13. Queue Total=0 nhưng outbox PENDING=500 có nghĩa gì?
14. Spring `AUTO` khác Java Client `autoAck=true` thế nào?
15. `@Transactional` của Spring có tự tạo transaction atomic giữa DB và RabbitMQ ACK không?
16. `basicNack(tag, false, true)` liên tục có thể gây vấn đề gì?
17. Khi API `409 Conflict`, có nên tự động gửi POST mới với key khác không?
18. Nếu provider idempotency retention chỉ 24 giờ, retry sau 3 ngày cần cân nhắc gì?
19. Quorum queue có thay thế consumer idempotency không?
20. Dispatcher nhiều instance cần cơ chế gì trước khi chọn một outbox row?
21. Tại sao side effect HTTP có thể không rollback cùng DB?
22. Outbox cần những metric nào để phát hiện trạng thái “queue rỗng nhưng chưa xong việc”?

**Đáp án gợi ý:** (1) Chưa có durable outcome/handoff. (2) Sau commit. (3) Có thể redelivery, cần dedupe. (4) ID nghiệp vụ ổn định với delivery tag chỉ thuộc channel. (5) Không, outcome unknown. (6) Ngăn side effect trùng. (7) Khi hợp đồng provider nói 202 là terminal hoặc đã query/callback xác nhận. (8) Sau khi commit intent bền vững để worker tiếp tục. (9) Crash mất task trong RAM. (10) Cùng transaction. (11) Chống race và duplicate intent. (12) Contract collision/quarantine. (13) Delivery đã bàn giao nhưng external work chưa xong. (14) Spring AUTO ACK sau callback thành công, Java autoAck giao là kết thúc. (15) Không mặc định. (16) Hot-loop/requeue storm. (17) Không, phải query/đối soát conflict. (18) Provider có thể quên key; cần reconciliation hoặc hạn chế retry. (19) Không. (20) Claim/lease atomically và idempotency. (21) Không có distributed transaction mặc định. (22) PENDING count, oldest age, retries, failures, NEEDS_REVIEW, provider latency, DONE rate.

## 17. Tài liệu tham khảo

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms) — consumer manual ACK, delivery tags, NACK và publisher confirms.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch) — `basic.qos` và số delivery Unacked.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers) — consumer lifecycle, acknowledgement timeout.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability) — connection failures, redelivery và recovery.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx) — dead-letter khi reject/NACK và các yêu cầu về routing.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues) — replication, delivery limit, các bảo đảm liên quan.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide) — `basic.get`, `basic.consume`, ACK và channel behavior.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring) — queue depth, rates và resource alarms.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/) — `RabbitTemplate`, `RabbitAdmin`, `AcknowledgeMode`, listener containers, transaction và error handling.
- [Microsoft Azure Architecture Center — Transactional Outbox](https://learn.microsoft.com/en-us/azure/architecture/databases/guide/transactional-outbox-cosmos) — khái niệm outbox và đảm bảo lưu công việc trước khi publish/gửi bước sau.
- [Microservices.io — Transactional Outbox Pattern](https://microservices.io/patterns/data/transactional-outbox) — outbox và nhu cầu idempotent consumers.

> **Ghi nhớ:** khi consumer chạm tới **database hoặc dịch vụ ngoài**, câu hỏi không chỉ là “ACK sau hay trước HTTP?”, mà là **trách nhiệm đã được hoàn tất hoặc bàn giao bền vững chưa?** Với database, ACK sau commit. Với external API, ACK sau terminal success đã được xác minh, **hoặc** sau khi commit inbox/outbox và để worker bền vững xử lý tiếp. Giữ idempotency key ổn định, coi timeout là unknown outcome, giám sát outbox riêng và không tuyên bố exactly-once chỉ dựa vào RabbitMQ ACK.



