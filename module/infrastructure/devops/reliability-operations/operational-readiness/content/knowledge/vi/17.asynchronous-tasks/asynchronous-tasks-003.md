# Kiểm chứng hành vi khi thông điệp trùng, trễ hoặc sai định dạng

Hệ thống xử lý bất đồng bộ phải chấp nhận rằng một thông điệp có thể được giao nhiều lần, đến không đúng thứ tự, xuất hiện sau thời hạn nghiệp vụ hoặc không còn phù hợp với schema mà consumer đang hỗ trợ. Đây là các tình huống bình thường trong môi trường phân tán: producer có thể gửi lại sau timeout, broker có thể redeliver khi consumer mất kết nối, partition có thể xử lý song song và một phiên bản ứng dụng mới có thể phát payload mà consumer cũ chưa hiểu. Nếu không thiết kế và kiểm chứng các tình huống này, hệ thống có thể tạo giao dịch trùng, bỏ qua cập nhật mới, xử lý dữ liệu hết hạn hoặc làm một message lỗi chặn cả hàng đợi.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, khả năng xử lý bất đồng bộ liên quan đến tính toàn vẹn dữ liệu, capacity, observability, dependency và ứng phó sự cố. Bài học này hướng dẫn cách xác định delivery semantics, thiết kế idempotency và deduplication, xử lý ordering và late arrival, xác thực schema/payload, phân loại retry, cách ly poison message, quản lý dead-letter queue và replay có kiểm soát. Mục tiêu là chứng minh service xử lý đúng thông điệp trùng, trễ hoặc sai định dạng mà không làm mất dữ liệu quan trọng, tạo side effect lặp hoặc khiến backlog vượt giới hạn.

## 1. Vì sao thông điệp không luôn đến đúng một lần và đúng thứ tự?

Một message broker hoặc event transport thường cung cấp một số bảo đảm về lưu trữ và giao nhận, nhưng kết quả nghiệp vụ end-to-end còn phụ thuộc producer, consumer, database và các hệ thống bên ngoài.

Các tình huống phổ biến:

- Producer gửi message nhưng không nhận được acknowledgement vì timeout; producer gửi lại dù broker đã nhận bản đầu.
- Broker giao message cho consumer, consumer ghi database xong nhưng mất kết nối trước khi acknowledge; broker redeliver message.
- Consumer xử lý lâu hơn visibility timeout hoặc lease; message được giao cho consumer khác khi consumer đầu vẫn đang chạy.
- Consumer xử lý song song nhiều partition hoặc message cùng key, làm thứ tự hoàn tất khác thứ tự phát.
- Retry delay khiến message cũ đến sau message mới.
- Producer và consumer triển khai không đồng thời, dẫn đến payload version mới đến consumer cũ.
- Message bị trễ do backlog, partition rebalance, dependency chậm hoặc retry nhiều lần.
- Payload thiếu field, sai kiểu dữ liệu, sai encoding hoặc vi phạm business rule.

Vì vậy, cần phân biệt ba lớp:

1. **Delivery:** broker giao message bao nhiêu lần, theo thứ tự nào và khi nào được xem là đã xử lý.
2. **Processing:** consumer xác thực, deduplicate, kiểm tra version và thực hiện logic ra sao.
3. **Business effect:** database, payment provider, email service hoặc hệ thống khác có thể bị tác động bao nhiêu lần.

Một broker có thể cung cấp cơ chế exactly-once trong phạm vi transaction hoặc stream processing nhất định, nhưng điều đó không tự bảo đảm mọi side effect ngoài broker chỉ xảy ra đúng một lần. Consumer vẫn cần idempotency, transaction boundary và reconciliation phù hợp.

### 1.1. Các kiểu delivery semantics

| Semantics | Ý nghĩa | Hệ quả với consumer |
|---|---|---|
| At-most-once | Message có thể bị mất nhưng không được giao lại sau khi đã xác nhận theo semantics của transport. | Consumer cần chấp nhận khả năng thiếu event hoặc có cơ chế đối soát nguồn. |
| At-least-once | Message được giao lại cho đến khi acknowledgement hoặc chính sách kết thúc được thỏa mãn. | Duplicate là điều phải dự kiến; handler cần idempotent. |
| Exactly-once trong phạm vi được hỗ trợ | Hệ thống bảo đảm một kết quả xử lý trong một transaction/boundary cụ thể. | Phải hiểu rõ boundary; side effect ngoài phạm vi vẫn cần bảo vệ riêng. |

Đừng chỉ ghi “broker hỗ trợ exactly-once” trong thiết kế. Hãy nêu rõ semantics áp dụng cho producer, broker, consumer offset, database transaction và external API. Nếu một bước nằm ngoài transaction boundary, cần thiết kế để chịu retry hoặc reconcile.

## 2. Thiết kế message contract có thể kiểm chứng

Một consumer chỉ có thể xử lý an toàn khi message có định danh, version và metadata đủ để xác định nguồn gốc, thứ tự và thời điểm nghiệp vụ.

### 2.1. Các trường metadata nên có

| Trường | Mục đích | Lưu ý |
|---|---|---|
| `message_id` / `event_id` | Định danh duy nhất một sự kiện logic. | Không tạo ID mới khi retry cùng một event. |
| `event_type` | Cho biết loại sự kiện và handler tương ứng. | Dùng tên ổn định, tránh suy luận chỉ từ tên topic. |
| `schema_version` | Xác định cấu trúc và semantics payload. | Có compatibility policy và registry nếu phù hợp. |
| `aggregate_id` / `entity_id` | Xác định entity hoặc aggregate bị tác động. | Thường dùng làm partition key khi cần ordering theo entity. |
| `aggregate_version` / `sequence` | Thể hiện thứ tự thay đổi trong một entity. | Phải được tạo từ nguồn có thẩm quyền. |
| `occurred_at` | Thời điểm sự kiện xảy ra trong miền nghiệp vụ. | Không nhất thiết bằng thời điểm message được publish. |
| `published_at` | Thời điểm producer gửi message. | Hữu ích đo producer delay. |
| `correlation_id` / `trace_id` | Liên kết các bước của một workflow. | Tránh đưa dữ liệu cá nhân hoặc secret vào metadata. |
| `causation_id` | Truy vết command/event gây ra sự kiện hiện tại. | Giúp điều tra chuỗi nhân quả. |
| `idempotency_key` | Khóa chống lặp cho một thao tác nghiệp vụ. | Scope và thời gian lưu phải được xác định. |
| `expires_at` / `deadline` | Thời điểm sau đó message không còn giá trị xử lý. | Dùng theo policy nghiệp vụ, không chỉ TTL của broker. |
| `tenant_id` | Phân vùng dữ liệu và chính sách theo tenant. | Phải được xác thực, không tin giá trị do client tự khai báo. |

### 2.2. Ví dụ event envelope

```json
{
  "message_id": "evt-01JEXAMPLE8W2",
  "event_type": "OrderStatusChanged",
  "schema_version": 3,
  "aggregate_id": "order-48291",
  "aggregate_version": 17,
  "occurred_at": "2026-12-01T09:14:22Z",
  "published_at": "2026-12-01T09:14:23Z",
  "correlation_id": "checkout-req-7f21",
  "causation_id": "cmd-approve-order-128",
  "idempotency_key": "order-48291:status:17",
  "expires_at": "2026-12-01T10:14:22Z",
  "payload": {
    "previous_status": "PENDING",
    "new_status": "CONFIRMED"
  }
}
```

Đây là ví dụ minh họa. ID, timestamp và payload thực tế phải tuân theo data contract của tổ chức. Không dùng `occurred_at` làm thứ tự tuyệt đối giữa nhiều producer nếu đồng hồ có thể lệch; sequence do nguồn chuẩn cấp thường phù hợp hơn để kiểm soát thứ tự trong một aggregate.

### 2.3. Contract cần định nghĩa semantics, không chỉ kiểu dữ liệu

Schema có thể hợp lệ về cấu trúc nhưng payload vẫn sai nghiệp vụ. Ví dụ `amount` là số hợp lệ nhưng âm trong event thu tiền; `new_status` là string nhưng không thuộc state machine. Contract nên nêu:

- Required/optional field và default semantics.
- Kiểu dữ liệu, format, enum và giới hạn kích thước.
- Quy tắc null, empty và unknown field.
- Đơn vị đo, currency, timezone và precision.
- Ý nghĩa timestamp, sequence và version.
- Quy tắc backward/forward compatibility.
- Invariant nghiệp vụ và điều kiện từ chối.
- Chính sách dữ liệu nhạy cảm và masking.

## 3. Xử lý message trùng: idempotency và deduplication

Consumer nên được thiết kế sao cho xử lý lại cùng một message không tạo thêm hiệu ứng nghiệp vụ. Đây là tính idempotency: thực hiện cùng một thao tác nhiều lần cho cùng một định danh logic cho ra kết quả cuối tương đương với một lần.

### 3.1. Phân biệt event ID và idempotency key

- `event_id` định danh một message/event cụ thể trong luồng.
- `idempotency_key` định danh một ý định hoặc thao tác nghiệp vụ cần chống lặp.

Hai message có thể có event ID khác nhau nhưng cùng idempotency key nếu producer tạo lại event cho cùng một thao tác. Ngược lại, cùng event ID được gửi lại nhiều lần vẫn phải được xem là một event logic.

Scope của idempotency key cần rõ: global, tenant, aggregate, operation hoặc API endpoint. Nếu key chỉ duy nhất trong tenant, dedup store phải bao gồm tenant trong unique key để tránh xung đột giữa các tenant.

### 3.2. Inbox/deduplication table

Một mẫu phổ biến là consumer lưu event ID đã xử lý trong database và đặt unique constraint. Việc ghi dấu đã xử lý và cập nhật business data cần nằm trong cùng transaction nếu cùng database hỗ trợ.

```sql
CREATE TABLE processed_messages (
    consumer_name VARCHAR(100) NOT NULL,
    message_id VARCHAR(200) NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    result_reference VARCHAR(200),
    PRIMARY KEY (consumer_name, message_id)
);
```

Luồng xử lý khái niệm:

```text
BEGIN TRANSACTION
  INSERT processed_messages(consumer_name, message_id, processed_at)
  Nếu unique conflict: message đã xử lý -> không lặp business effect
  Nếu insert thành công:
      validate business preconditions
      update business records
      lưu result/reference nếu cần
COMMIT
ACK message
```

Nếu database commit thành công nhưng ACK thất bại, broker có thể giao lại; unique constraint khiến consumer nhận ra message đã được xử lý. Nếu ACK trước commit rồi consumer crash, message có thể mất khỏi luồng dù business transaction chưa hoàn tất. Vì vậy, thứ tự commit/ack và transaction boundary phải được kiểm chứng.

### 3.3. Atomicity giữa dedup và business effect

Không nên ghi dedup marker ở một transaction rồi cập nhật business data ở transaction khác nếu không có cơ chế recovery. Nếu consumer crash sau khi marker commit nhưng trước business update, lần giao lại có thể bị bỏ qua dù business effect chưa xảy ra.

Ưu tiên:

- Dedup marker và business update trong cùng database transaction.
- Unique constraint để chống race giữa nhiều consumer.
- Lưu trạng thái processing/completed rõ nếu công việc dài cần nhiều bước.
- Với side effect ngoài database, dùng outbox hoặc API hỗ trợ idempotency key.
- Có reconciliation để phát hiện trạng thái trung gian hoặc kết quả không xác định.

### 3.4. Idempotency với external API

Nếu consumer gọi payment provider, email service hoặc đối tác, transaction database không thể bao trùm request HTTP bên ngoài. Hãy truyền idempotency key ổn định nếu provider hỗ trợ, lưu request/result reference và có quy trình truy vấn trạng thái khi timeout.

Ví dụ, gọi payment provider bị timeout không có nghĩa giao dịch thất bại. Consumer không nên gửi charge mới với key mới. Cần tra cứu giao dịch bằng key/reference cũ hoặc retry đúng hợp đồng provider để tránh thu tiền hai lần.

### 3.5. Outbox pattern cho producer

Producer thường cần cập nhật business state và phát event. Nếu commit database thành công nhưng publish thất bại, consumer không nhận được event; nếu publish thành công nhưng transaction database rollback, event có thể mô tả trạng thái không tồn tại.

Transactional outbox ghi business update và outbox record trong cùng transaction. Một relay đọc outbox và publish message; relay có thể publish lại nếu crash trước khi đánh dấu sent, do đó consumer vẫn cần idempotency.

```mermaid
flowchart LR
    C[Command] --> T[Database transaction]
    T --> B[(Business state)]
    T --> O[(Outbox record)]
    O --> R[Outbox relay]
    R --> Q[(Message broker)]
    Q --> I[Consumer inbox/dedup]
    I --> D[(Consumer business state)]
```

## 4. Xử lý message đến trễ và sai thứ tự

Trong hệ thống phân tán, thời điểm message đến consumer không nhất thiết phản ánh thứ tự sự kiện xảy ra. Retry, partitioning, parallelism và network delay có thể làm message cũ đến sau message mới.

### 4.1. Phân biệt các loại thời gian

- **Event time / occurred time:** lúc sự kiện xảy ra trong nghiệp vụ.
- **Publish time:** lúc producer phát message.
- **Ingest time:** lúc broker nhận message.
- **Processing time:** lúc consumer bắt đầu hoặc hoàn tất xử lý.

Chênh lệch giữa các mốc giúp đo producer delay, broker delay và consumer lag. Không thay thế sequence bằng timestamp nếu ordering là yêu cầu quan trọng.

### 4.2. Ordering theo key/aggregate

Nếu các sự kiện của cùng một đơn hàng phải theo thứ tự, producer có thể dùng `aggregate_id` làm partition key để giữ chúng trong cùng partition, tùy semantics của broker. Consumer vẫn cần kiểm tra `aggregate_version` vì retry, replay hoặc nhiều nguồn có thể tạo tình huống ngoài dự kiến.

Ordering toàn cục thường tốn kém và giới hạn concurrency. Hãy xác định phạm vi cần thứ tự: theo aggregate, account, tenant, partition hay toàn hệ thống. Với phần lớn workflow, ordering theo entity là đủ.

### 4.3. Sequence/version để phát hiện stale event

Giả sử consumer đã áp dụng version 18 của order. Một event version 17 đến trễ. Consumer có thể:

- Bỏ qua nếu semantics cho phép và version 18 đã bao hàm trạng thái mới hơn.
- Đưa vào reconciliation nếu event có side effect không thể suy ra từ trạng thái hiện tại.
- Cách ly nếu sequence gap hoặc version không hợp lệ.

Không tự động bỏ mọi event có version thấp hơn. Một số event biểu diễn giao dịch riêng biệt, không chỉ snapshot trạng thái; bỏ qua có thể làm mất audit hoặc side effect. Contract phải nêu rõ event là state snapshot, delta hay fact bất biến.

### 4.4. Xử lý sequence gap

Nếu consumer nhận version 20 trong khi đang ở version 18, có thể thiếu version 19. Tùy domain:

- Tạm giữ message 20 trong một buffer/queue có giới hạn để chờ 19.
- Yêu cầu producer/source phát lại hoặc truy vấn authoritative state.
- Chuyển aggregate sang trạng thái cần reconciliation.
- Cách ly message nếu vượt thời gian chờ hoặc gap không thể khắc phục.

Buffer phải có giới hạn count, bytes và age; nếu không, một gap kéo dài có thể làm memory/backlog tăng không giới hạn.

### 4.5. Late event và business deadline

Một message đến trễ có thể vẫn hợp lệ để cập nhật lịch sử nhưng không còn được phép thực hiện hành động. Ví dụ sự kiện hủy đơn đến sau khi đơn đã giao; hệ thống có thể ghi nhận sự kiện để audit nhưng không được tự động hoàn tiền hoặc thay đổi trạng thái theo cách trái state machine.

Phân biệt:

- **Late but valid:** đến trễ nhưng vẫn có thể áp dụng theo quy tắc nghiệp vụ.
- **Expired:** đã qua deadline và không còn được thực hiện side effect.
- **Stale:** version thấp hơn trạng thái đã biết.
- **Out-of-order:** đến sai thứ tự so với sequence/causality.
- **Unprocessable:** không thể xử lý vì thiếu dữ liệu hoặc contract không hợp lệ.

Consumer cần kiểm tra `expires_at` hoặc deadline nghiệp vụ theo clock đáng tin cậy, nhưng không dùng TTL của broker làm quy tắc nghiệp vụ duy nhất. Khi expired, có thể đánh dấu kết quả `expired`, phát event kết quả hoặc đưa vào quarantine theo policy thay vì âm thầm xóa.

## 5. Kiểm tra message sai định dạng hoặc không hợp lệ

Payload sai có thể lỗi ở nhiều tầng. Cần phân biệt lỗi parse/schema với lỗi validation nghiệp vụ và lỗi môi trường để chọn hành động đúng.

### 5.1. Các nhóm lỗi

| Nhóm | Ví dụ | Hành động thường phù hợp |
|---|---|---|
| Encoding/serialization | JSON không parse được, byte sequence sai UTF-8. | Quarantine/DLQ; không retry liên tục cùng payload. |
| Schema mismatch | Thiếu required field, sai kiểu, version không hỗ trợ. | Từ chối có kiểm soát; kiểm tra producer/contract; DLQ nếu không thể xử lý. |
| Semantic validation | Amount âm, trạng thái không hợp lệ, currency không được hỗ trợ. | Reject/quarantine và chuyển owner nghiệp vụ. |
| Referential validation | Entity không tồn tại hoặc reference không hợp lệ. | Retry có giới hạn nếu dữ liệu có thể đến sau; nếu không thì quarantine. |
| Authorization/tenant | Tenant không hợp lệ, principal không được phép thực hiện event. | Security handling; không retry như lỗi tạm thời. |
| Resource/size limit | Payload quá lớn, nesting quá sâu, attachment không được phép. | Reject/quarantine; bảo vệ parser và memory. |
| Transient dependency | Database timeout, network reset, rate limit từ provider. | Retry có backoff/jitter và budget. |
| Consumer defect | Bug trong handler hoặc mapping. | Dừng/reduce consumer, fix code và replay có kiểm soát. |

### 5.2. Validation nhiều lớp

Một consumer nên kiểm tra theo thứ tự giúp từ chối sớm và bảo vệ tài nguyên:

1. **Transport envelope:** message có metadata tối thiểu, kích thước và encoding hợp lệ.
2. **Authentication/trust:** producer identity, signature hoặc nguồn topic/queue có hợp lệ không.
3. **Schema:** version, field, type, enum và required constraint.
4. **Semantic validation:** giá trị có hợp lệ theo nghiệp vụ không.
5. **Authorization/tenant:** event có được phép tác động đến aggregate/tenant này không.
6. **State transition:** trạng thái hiện tại có cho phép chuyển sang trạng thái mới không.
7. **Idempotency/ordering:** event đã xử lý, stale hoặc có sequence gap không.
8. **Execution precondition:** dependency, resource và business lock sẵn sàng không.

Không ghi toàn bộ payload không hợp lệ vào log nếu nó có thể chứa thông tin cá nhân, token hoặc dữ liệu nhạy cảm. Lưu message ID, schema version, lỗi đã phân loại và payload reference có quyền truy cập hạn chế; dùng redaction/masking theo policy.

### 5.3. Schema evolution và unknown field

Consumer có thể nhận field mới từ producer đã deploy trước. Nếu schema policy cho phép, consumer cũ nên bỏ qua unknown field không ảnh hưởng semantics. Nhưng unknown enum hoặc giá trị mới trong field trạng thái có thể ảnh hưởng logic; không nên tự gán về default mà không có quy tắc.

Quản lý schema cần:

- Compatibility policy rõ (backward, forward hoặc full).
- Versioning và schema registry/contract repository.
- Consumer-driven contract test khi phù hợp.
- Quy trình rollout producer/consumer tương thích.
- Thời gian overlap và kế hoạch loại bỏ version cũ.
- Xử lý unknown enum/field an toàn.

### 5.4. Giới hạn parser và bảo vệ tài nguyên

Đặt giới hạn payload size, nesting depth, collection length, decompressed size và processing time. Không tin `Content-Length` hoặc metadata do producer gửi nếu transport không bảo đảm. Chống zip bomb, deeply nested payload và message có số phần tử gây cạn memory/CPU.

## 6. Retry có phân loại, backoff và giới hạn

Retry phù hợp với lỗi tạm thời. Retry một message sai schema hoặc vi phạm business invariant thường không làm nó tự đúng, mà chỉ kéo dài backlog và tạo thêm tải.

### 6.1. Phân loại retryable và non-retryable

| Lỗi | Retry? | Ghi chú |
|---|---|---|
| Network timeout/reset | Có giới hạn | Kết quả có thể không xác định; cần idempotency. |
| Database unavailable/deadlock | Có giới hạn | Backoff; kiểm tra transaction đã commit chưa. |
| Provider 429/temporary 503 | Theo hợp đồng | Tôn trọng Retry-After và quota. |
| Consumer process crash | Broker redelivery | Handler phải idempotent và có visibility/lease phù hợp. |
| Invalid JSON/schema | Thường không retry tự động | Quarantine/DLQ và sửa producer/contract. |
| Business rule rejected | Thường không retry | Ghi kết quả từ chối hoặc chờ command mới hợp lệ. |
| Unauthorized/tenant mismatch | Không retry như transient | Security review và audit. |
| Missing reference có thể đến muộn | Có thể retry có thời hạn | Dùng delay/deadline và giới hạn số lần. |
| Unknown internal error | Retry thận trọng | Giới hạn attempt; cảnh báo bug và tránh retry storm. |

### 6.2. Exponential backoff và jitter

Khoảng chờ có thể tăng theo số lần thử:

\[
delay_n = min(maxDelay, baseDelay \times 2^n) + jitter
\]

Jitter giúp các consumer không retry đồng loạt sau khi dependency phục hồi. Cần giới hạn tổng thời gian retry và số lần thử; công thức thực tế có thể dùng full jitter hoặc equal jitter tùy thư viện.

### 6.3. Retry budget và deadline

Retry budget giới hạn lượng tải bổ sung do retry. Nếu budget cạn, message có thể được giữ lại, chuyển DLQ hoặc đánh dấu cần điều tra theo policy. Không để retry chiếm hết năng lực dành cho message mới.

Mỗi message cần deadline hoặc TTL phù hợp. Nếu công việc không còn giá trị sau một thời điểm, tiếp tục retry vô hạn chỉ làm backlog tăng. Khi hết hạn, ghi rõ kết quả expired và thực hiện compensation hoặc thông báo theo hợp đồng nghiệp vụ.

### 6.4. Tránh retry nhiều tầng

Nếu producer retry publish 5 lần, broker redelivery 5 lần và consumer lại retry API 5 lần, số lần gọi downstream có thể nhân lên. Cần xác định retry owner ở từng boundary, ngân sách tổng và attempt metadata. Tránh retry đồng thời ở nhiều lớp mà không có coordination.

## 7. Poison message, quarantine và dead-letter queue

Poison message là message liên tục làm consumer thất bại hoặc không thể xử lý an toàn. Nguyên nhân có thể là payload lỗi, schema không tương thích, bug trong handler hoặc dữ liệu tham chiếu không tồn tại.

### 7.1. Phân biệt retry queue, quarantine và DLQ

- **Retry queue/delayed retry:** giữ message để thử lại sau khoảng chờ.
- **Quarantine:** cách ly message cần kiểm tra, không cho đi tiếp vào luồng xử lý bình thường.
- **Dead-letter queue (DLQ):** nơi lưu message đã vượt chính sách retry hoặc bị từ chối theo quy tắc.

Tên và cơ chế cụ thể tùy broker. Điều quan trọng là message không bị mất âm thầm và người có trách nhiệm có thể tìm, phân loại, sửa nguyên nhân và quyết định redrive.

### 7.2. Metadata cần lưu trong DLQ

- Original message ID, event type, schema version và aggregate key.
- Source topic/queue, partition và offset/sequence nếu có.
- First seen, last attempt, dead-letter timestamp.
- Attempt count và retry history.
- Error category/code đã chuẩn hóa.
- Consumer name, handler version và correlation/trace ID.
- Payload hoặc secure reference đến payload gốc.
- Redrive status, operator/approval và reason nếu đã xử lý lại.

Payload DLQ có thể chứa dữ liệu nhạy cảm. Áp dụng encryption, access control, retention, audit và masking; không mở quyền đọc DLQ rộng cho mọi developer.

### 7.3. Không để poison message chặn partition

Một message lỗi có thể liên tục được giao lại và chặn các message sau cùng partition nếu consumer không có policy cách ly. Cần quyết định khi nào retry, khi nào chuyển DLQ, có giữ thứ tự hay không và ảnh hưởng của việc bỏ qua message.

Nếu message cùng aggregate cần ordering, việc chuyển một event sang DLQ rồi xử lý event sau có thể tạo trạng thái sai. Có thể cần pause partition/aggregate, giữ các event sau trong buffer có giới hạn hoặc yêu cầu reconciliation trước khi tiếp tục.

### 7.4. Redrive an toàn

Trước khi redrive:

1. Xác định nguyên nhân gốc và xác nhận đã được sửa.
2. Kiểm tra message còn hợp lệ theo deadline và business state.
3. Xác nhận schema/consumer version tương thích.
4. Kiểm tra event đã tạo side effect hay chưa.
5. Giữ nguyên event ID/idempotency key khi redrive cùng sự kiện logic.
6. Chọn phạm vi, tốc độ, partition và batch size giới hạn.
7. Có approval/owner nếu dữ liệu critical hoặc side effect bên ngoài.
8. Theo dõi duplicate, error, lag và business invariant trong quá trình replay.

Không sửa payload trong DLQ rồi redrive mà không lưu bản gốc, lý do thay đổi và audit. Nếu cần chuyển đổi payload, tạo transformation có version và bằng chứng kiểm thử.

## 8. Xử lý message hết hạn hoặc không còn phù hợp

Message có thể đúng schema nhưng không còn đúng thời điểm. Ví dụ reminder đã qua giờ gửi, reservation đã hết hạn hoặc lệnh cập nhật trạng thái đã bị thay thế bởi một trạng thái mới hơn.

Consumer cần xác định:

- Deadline được định nghĩa ở producer hay business owner?
- Dùng event time, expiry time hay authoritative state để quyết định?
- Nếu hết hạn, có cần phát event expired/cancelled không?
- Có phải hoàn tác reservation hoặc giải phóng tài nguyên không?
- Có cần giữ message cho audit hay có thể xóa theo retention policy?
- Late event có thể cập nhật lịch sử mà không gây side effect không?

TTL của broker thường kiểm soát thời gian lưu hoặc thời điểm message bị loại bỏ theo cơ chế transport; nó không thay thế quy tắc nghiệp vụ. Một message bị broker hết TTL có thể biến mất mà không chạy compensation. Với tác vụ critical, cần explicit expiry handling và metric cho expired message.

## 9. Quan sát và cảnh báo cho message bất thường

Chỉ theo dõi queue depth là chưa đủ. Cần biết message nào đang trễ, lỗi vì lý do gì, bị giao lại bao nhiêu lần và có ảnh hưởng nghiệp vụ không.

Các metric hữu ích:

- Published, consumed, acknowledged và failed rate.
- Redelivery/duplicate rate theo consumer và event type.
- Processing latency và end-to-end event age.
- Oldest message age, queue depth và consumer lag.
- Retry attempts, retry delay và retry budget usage.
- DLQ/quarantine count, oldest age và ingress rate.
- Invalid schema/payload count theo error category và schema version.
- Stale/out-of-order/sequence-gap count.
- Expired message count và business outcome.
- Idempotency conflict/dedup hit rate.
- Consumer concurrency, saturation và dependency latency.
- Redrive/replay rate, duplicate side effect và reconciliation result.

Không tạo metric label theo từng message ID hoặc user ID nếu cardinality không được kiểm soát. Dùng event type, consumer, topic, partition group, tenant tier hoặc error category; dùng log/trace có sampling và quyền hạn chế để điều tra từng message.

### 9.1. Cảnh báo có thể hành động

Các tình huống nên có alert:

- Oldest message age vượt deadline nghiệp vụ hoặc freshness objective.
- Consumer lag tăng liên tục và không drain được.
- DLQ ingress tăng đột biến hoặc có message critical mới vào DLQ.
- Duplicate rate vượt baseline hoặc idempotency conflict tăng bất thường.
- Schema validation failure tăng sau một release producer.
- Sequence gap hoặc out-of-order event ảnh hưởng aggregate critical.
- Retry budget cạn hoặc dependency trả 429/503 kéo dài.
- Expired message tăng khiến workflow không hoàn tất.
- Audit cho thấy redrive không được phê duyệt hoặc DLQ access bất thường.

Alert cần chỉ rõ consumer, topic, error class, dashboard và runbook. Một số DLQ message có thể là từ chối hợp lệ; không page chỉ vì DLQ count khác 0 nếu không có severity policy.

## 10. Ví dụ xử lý sự kiện đơn hàng

Giả sử Order Service phát `OrderStatusChanged` với aggregate version. Fulfillment consumer cập nhật trạng thái giao hàng; Notification consumer gửi email cho khách hàng.

### 10.1. Message bị giao trùng

Fulfillment consumer nhận event version 17, cập nhật database và commit, nhưng mất ACK. Broker redeliver cùng event ID. Consumer kiểm tra inbox table, phát hiện event đã xử lý và ACK mà không tạo thêm shipment hoặc trừ tồn kho lần nữa.

### 10.2. Message đến sai thứ tự

Consumer đã xử lý version 18 (`SHIPPED`) rồi nhận version 17 (`CONFIRMED`). Nếu event là state transition, version 17 đã stale; consumer không được chuyển đơn lùi về `CONFIRMED`. Nó ghi nhận stale event và kiểm tra authoritative order state. Nếu event chứa một side effect độc lập chưa thực hiện, phải đối chiếu semantics trước khi bỏ qua.

### 10.3. Message đến trễ

Notification event cho trạng thái `READY_FOR_PICKUP` đến sau khi đơn đã `DELIVERED`. Notification consumer kiểm tra deadline và state hiện tại; có thể ghi nhận event trễ nhưng không gửi thông báo pickup đã hết giá trị.

### 10.4. Payload sai định dạng

Producer phát `schema_version=5` nhưng consumer chỉ hỗ trợ đến version 4; hoặc `order_id` bị thiếu. Consumer phân loại lỗi schema, không retry vô hạn. Message được đưa vào quarantine/DLQ với metadata và payload reference có kiểm soát. Producer owner được thông báo để sửa contract.

### 10.5. Redrive sau khi sửa

Sau khi consumer hỗ trợ version 5, owner xác nhận message còn hợp lệ. Operator redrive một nhóm nhỏ, giữ event ID/idempotency key, kiểm tra deduplication và trạng thái đơn hàng, sau đó mới tăng tốc. Nếu event đã hết deadline, không redrive side effect; xử lý theo expiry policy.

## 11. Kiểm thử các tình huống trùng, trễ và sai định dạng

Kiểm thử cần mô phỏng cả delivery behavior lẫn business effect. Unit test handler không đủ nếu chưa kiểm tra broker redelivery, transaction/ack ordering và consumer concurrency.

| Tình huống | Cách thử | Kết quả mong đợi |
|---|---|---|
| Duplicate delivery | Gửi cùng message ID nhiều lần, kể cả song song. | Business effect chỉ xảy ra theo idempotency contract; duplicate được ACK/ghi nhận. |
| Crash sau DB commit trước ACK | Cố ý dừng consumer ở ranh giới này. | Broker redeliver; inbox/unique key ngăn xử lý lặp. |
| Crash trước DB commit | Dừng consumer trước commit. | Message được retry; không có business update dở dang. |
| Duplicate idempotency key khác event ID | Gửi hai message đại diện cùng thao tác nghiệp vụ. | Policy scope phát hiện trùng hoặc yêu cầu reconciliation. |
| Out-of-order | Phát version 18 trước version 17. | State không lùi; gap/stale policy được thực hiện. |
| Sequence gap | Bỏ version 19, phát version 20. | Consumer chờ, reconcile hoặc quarantine theo policy; buffer có giới hạn. |
| Late/expired | Gửi event sau deadline. | Không tạo side effect đã hết giá trị; kết quả expired được ghi nhận. |
| Invalid syntax/schema | Payload hỏng, thiếu field hoặc version không hỗ trợ. | Từ chối có phân loại; không retry vô hạn; DLQ/quarantine có metadata. |
| Invalid business value | Amount âm hoặc state transition bất hợp lệ. | Reject/quarantine; không cập nhật business state. |
| Transient dependency failure | Database/provider timeout, 429 hoặc 503. | Retry có backoff/jitter, budget và idempotency. |
| Poison message | Một message luôn làm handler crash. | Sau policy retry, message được cách ly; partition/aggregate không bị chặn ngoài thiết kế. |
| DLQ redrive | Sửa nguyên nhân rồi replay một batch nhỏ. | Event identity giữ nguyên, không tạo duplicate side effect, audit đầy đủ. |
| Consumer rebalance | Restart/rebalance khi đang xử lý. | Offset/ack không làm mất message; duplicate được xử lý an toàn. |
| Load/backlog | Tăng producer rate vượt consumer capacity. | Backpressure, queue bound và alert hoạt động; backlog phục hồi có kiểm soát. |

### 11.1. Kiểm tra race condition của deduplication

Gửi đồng thời cùng một event ID đến nhiều consumer instance. Unique constraint hoặc atomic claim phải bảo đảm chỉ một handler thực hiện business update. Nếu dùng lock/lease, thử trường hợp lease hết hạn trong khi handler cũ vẫn chạy; handler phải có fencing/version check hoặc cơ chế khác ngăn cả hai cùng commit.

### 11.2. Kiểm tra thời hạn lưu deduplication key

Nếu dedup record bị xóa quá sớm, một message replay sau vài ngày có thể tạo side effect lặp. TTL của dedup store cần dài hơn khoảng thời gian broker có thể redeliver/replay và phù hợp retention của event cùng yêu cầu nghiệp vụ. Với giao dịch tài chính, có thể cần lưu idempotency record lâu hơn thời gian queue giữ message.

### 11.3. Kiểm tra replay ở tốc độ giới hạn

Replay lượng lớn có thể làm consumer hoặc dependency quá tải. Thử giới hạn rate/concurrency, pause/resume và quan sát lag, error, retry và SLO của traffic trực tiếp. Replay phải có checkpoint và khả năng tiếp tục an toàn.

## 12. Runbook khi message lỗi hoặc backlog tăng

### Bước 1: Xác định phạm vi

Kiểm tra topic/queue, consumer group, event type, partition, tenant scope và thời điểm bắt đầu. Xác định chỉ một message/aggregate hay toàn bộ luồng bị ảnh hưởng.

### Bước 2: Phân loại lỗi

Đọc error category, schema version, attempt count và trace. Phân biệt transient dependency, invalid payload, business rejection, duplicate, stale event, sequence gap và consumer defect.

### Bước 3: Bảo vệ luồng xử lý

Nếu retry storm hoặc poison message, pause/reduce consumer hoặc route sang quarantine theo policy. Giữ message và checkpoint; không xóa backlog để làm queue xanh.

### Bước 4: Kiểm tra business effect

Tra inbox/dedup store, business record, external provider reference và audit. Xác định message đã commit, đã tạo side effect hay đang ở trạng thái không xác định.

### Bước 5: Khắc phục nguyên nhân

Sửa dependency, consumer bug, schema compatibility hoặc dữ liệu tham chiếu. Với message không hợp lệ, cần producer/data owner xác nhận cách sửa hoặc loại bỏ.

### Bước 6: Quyết định retry, quarantine hoặc redrive

Kiểm tra deadline, idempotency, ordering và trạng thái aggregate. Chỉ redrive khi nguyên nhân đã được sửa và có approval theo mức độ quan trọng.

### Bước 7: Replay theo batch giới hạn

Giữ event ID, checkpoint và audit. Bắt đầu với batch nhỏ; theo dõi duplicate, error, lag, dependency capacity và business invariant trước khi tăng tốc.

### Bước 8: Đối soát và đóng sự cố

Đối chiếu nguồn chuẩn, consumer state, DLQ, external side effect và workflow kết thúc. Ghi lại message bị bỏ, expired, replay hoặc compensation; cập nhật runbook và alert.

## 13. Bằng chứng cần có trong hồ sơ ORR

| Nhóm | Bằng chứng | Điều reviewer cần xác minh |
|---|---|---|
| Message contract | Envelope, schema version, required fields và semantics. | Message có ID, version, sequence và deadline phù hợp. |
| Delivery semantics | Broker/producer/consumer configuration và ACK model. | At-least-once/at-most-once/exactly-once scope được hiểu đúng. |
| Idempotency | Inbox/dedup schema, unique constraint và key retention. | Duplicate không tạo side effect lặp. |
| Transaction boundary | DB transaction, ACK ordering, outbox/inbox flow. | Crash giữa commit và ACK được xử lý an toàn. |
| Ordering/late handling | Partition key, sequence/version, expiry policy. | Stale, gap và late event có hành vi rõ. |
| Validation | Schema/semantic/authorization validation và payload limits. | Message sai được từ chối an toàn, không làm cạn tài nguyên. |
| Retry policy | Error classification, backoff, jitter, retry budget và deadline. | Retry chỉ dùng cho lỗi phù hợp và có giới hạn. |
| DLQ/quarantine | Routing, metadata, access, retention và owner. | Poison message không bị mất hoặc chặn luồng vô hạn. |
| Redrive | Approval, rate limit, checkpoint, identity preservation và audit. | Replay không tạo duplicate side effect hoặc quá tải. |
| Observability | Lag, age, duplicate, retry, DLQ, invalid payload và alert. | Người trực phát hiện được tình trạng và phạm vi. |
| Test evidence | Duplicate, crash, out-of-order, malformed, late và recovery tests. | Các failure mode quan trọng đã được diễn tập. |
| Runbook/ownership | Producer/consumer owner, escalation và response steps. | Có người chịu trách nhiệm và quy trình xử lý. |

Evidence cần ghi môi trường, broker/cluster, topic/queue, consumer version, schema version, thời điểm, test ID, kết quả và giới hạn. Không lưu payload nhạy cảm hoặc secret trong ticket; dùng payload đã masking hoặc reference có kiểm soát.

### 13.1. Mẫu consumer policy

```yaml
consumer_policy:
  name: fulfillment-order-events
  topic: order-events
  delivery_semantics: at_least_once
  idempotency:
    key: [consumer_name, message_id]
    atomic_with_business_update: true
    retention_days: 45
  ordering:
    key: aggregate_id
    sequence_field: aggregate_version
    on_gap: hold_and_reconcile
    max_gap_wait: 5m
  validation:
    supported_schema_versions: [3, 4]
    max_payload_bytes: 1048576
    invalid_payload_action: quarantine
  retry:
    max_attempts: 8
    strategy: exponential_backoff_with_jitter
    max_delay: 15m
  dead_letter:
    queue: order-events-dlq
    owner: fulfillment-oncall
    retention_days: 30
  redrive:
    approval_required: true
    rate_limit_per_second: 20
```

Đây là cấu trúc minh họa, không phải giá trị mặc định. Retention, retry count, gap wait, payload limit và redrive rate phải dựa trên deadline nghiệp vụ, broker, capacity, security policy và kết quả kiểm thử.

## 14. Điều kiện nghiệm thu cho message bất thường

| ID | Điều kiện nghiệm thu | Bằng chứng |
|---|---|---|
| ASYNC-DUP-01 | Giao trùng cùng event ID không lặp business effect. | Duplicate/concurrency test và inbox/dedup record. |
| ASYNC-ACK-02 | Crash quanh commit/ACK không làm mất hoặc nhân đôi xử lý. | Fault injection trước/sau commit và broker redelivery test. |
| ASYNC-KEY-03 | Idempotency key có scope, retention và unique constraint phù hợp. | Schema, policy và replay-after-TTL test. |
| ASYNC-ORDER-04 | Ordering theo aggregate/partition được xác định và kiểm tra sequence. | Partition key, version check và out-of-order test. |
| ASYNC-LATE-05 | Late/expired message không tạo side effect ngoài deadline. | Expiry test, state machine và business audit. |
| ASYNC-GAP-06 | Sequence gap có xử lý, buffer giới hạn và reconciliation. | Gap injection test và recovery record. |
| ASYNC-SCHEMA-07 | Payload sai schema/semantic được phân loại và cách ly an toàn. | Contract test, malformed payload test và DLQ record. |
| ASYNC-RETRY-08 | Retry có phân loại, backoff, jitter, deadline và budget. | Retry test, attempt metrics và dependency load. |
| ASYNC-DLQ-09 | Poison message đi vào quarantine/DLQ với metadata, owner và retention. | DLQ configuration, access review và alert test. |
| ASYNC-REDRIVE-10 | Redrive có approval, rate limit, checkpoint và giữ event identity. | Redrive rehearsal, audit và duplicate side-effect check. |
| ASYNC-OBS-11 | Lag, age, duplicate, retry, expired và DLQ được giám sát. | Dashboard, alert rule và notification exercise. |
| ASYNC-OPS-12 | Runbook cho phép phân loại, pause, resume, reconcile và đóng sự cố. | Runbook exercise và ORR owner sign-off. |

Các ngưỡng retry, deadline, retention và rate limit phải dựa trên yêu cầu dịch vụ. Không lấy giá trị minh họa trong bài làm cấu hình chung. Tiêu chí chỉ đạt khi thử nghiệm bao phủ consumer version, schema, broker configuration và dependency thực tế.

## 15. Những lỗi thường gặp

**Tin rằng broker chỉ giao message một lần.** Timeout và redelivery có thể tạo duplicate. Thiết kế consumer idempotent và thử crash quanh ACK.

**Dedup marker được commit riêng với business update.** Crash giữa hai transaction có thể làm mất xử lý hoặc tạo trạng thái không nhất quán. Đặt chúng trong cùng transaction hoặc dùng workflow có recovery rõ.

**Tạo event ID mới khi retry cùng thao tác.** Consumer không nhận ra duplicate logic. Giữ ID/idempotency key ổn định cho cùng event/operation.

**Dùng timestamp để quyết định thứ tự tuyệt đối.** Đồng hồ lệch và retry có thể làm thứ tự sai. Dùng sequence/version từ nguồn chuẩn trong phạm vi aggregate.

**Bỏ mọi event version thấp hơn.** Có thể làm mất fact hoặc side effect chưa được xử lý. Phân biệt snapshot với event delta/fact và reconcile khi cần.

**Retry payload sai vô hạn.** Message không tự sửa và có thể chặn partition. Phân loại lỗi và đưa poison message vào quarantine/DLQ.

**ACK trước khi business transaction commit.** Consumer crash có thể làm mất message. Kiểm tra commit/ack ordering và redelivery.

**Replay DLQ bằng event ID mới.** Dedup không còn tác dụng và side effect có thể lặp. Giữ event identity hoặc dùng replay reference được liên kết.

**Redrive toàn bộ DLQ cùng lúc.** Consumer/dependency có thể quá tải. Dùng batch, rate limit, checkpoint và theo dõi SLO.

**Xóa message hết hạn mà không ghi kết quả.** Workflow có thể mất dấu và không được đối soát. Ghi expired outcome hoặc compensation theo policy.

**Log toàn bộ payload lỗi.** Có thể làm lộ PII/secret và tăng chi phí. Mask payload, giới hạn access và lưu metadata cần thiết.

**Chỉ theo dõi queue depth.** Queue nhỏ vẫn có thể chứa message rất cũ hoặc poison. Theo dõi oldest age, lag, retry và DLQ.

## 16. Checklist thực hành trước ORR

- [ ] Message contract có event ID, schema version, aggregate key/sequence và timestamp semantics.
- [ ] Delivery semantics và transaction boundary của producer/broker/consumer được mô tả rõ.
- [ ] Consumer idempotency có unique key và được thử khi duplicate đồng thời.
- [ ] Dedup marker và business update có atomicity hoặc recovery strategy rõ.
- [ ] External side effect dùng idempotency key, outbox hoặc reconciliation phù hợp.
- [ ] Ordering scope, stale event, sequence gap và late event có policy.
- [ ] Deadline/expiry được xử lý theo nghiệp vụ, không phụ thuộc TTL transport đơn thuần.
- [ ] Payload được kiểm tra envelope, schema, semantics, authorization và size limit.
- [ ] Unknown field/enum và schema evolution có compatibility policy.
- [ ] Retry phân biệt transient/non-retryable, có backoff, jitter, budget và deadline.
- [ ] Poison message được quarantine/DLQ với metadata, retention và owner.
- [ ] Redrive có approval, rate limit, checkpoint và giữ nguyên event identity.
- [ ] Consumer xử lý crash trước/sau commit và ACK an toàn.
- [ ] Dashboard/alert có queue age, lag, duplicate, retry, expired và DLQ.
- [ ] Đã thử malformed payload, out-of-order, duplicate, sequence gap và dependency failure.
- [ ] Runbook có hướng dẫn pause, inspect, reconcile, redrive và resume.
- [ ] Evidence có test ID, broker/topic, consumer/schema version, timestamp và giới hạn.
- [ ] Producer/consumer owner và escalation path đã được xác nhận.

Một hệ thống bất đồng bộ sẵn sàng vận hành khi consumer chịu được redelivery, message đến trễ hoặc sai thứ tự, payload không hợp lệ và dependency tạm thời thất bại mà vẫn bảo toàn kết quả nghiệp vụ. Điều đó đòi hỏi contract có định danh và version, idempotency gắn với transaction boundary, retry có giới hạn, quarantine/DLQ có owner và replay được kiểm soát. Các hành vi này phải được thử bằng fault injection và lưu bằng chứng để người trực có thể xử lý message bất thường mà không làm mất dữ liệu hoặc tạo thêm sự cố.
