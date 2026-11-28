# Poison message và queue cách ly để điều tra

> **Chương:** Thử lại và thông điệp lỗi  
> **Bài học:** Poison message và queue cách ly để điều tra  
> **Module:** `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` — xây dựng hệ thống nhắn tin bất đồng bộ với RabbitMQ: exchange, queue, binding, routing; gửi nhận bằng Java/Spring AMQP; publisher confirms, consumer acknowledgements, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm.

## 1. Bài toán, mục tiêu và ranh giới

Một service xử lý `order.created` nhận message có `schemaVersion=99` nhưng hệ thống chỉ hỗ trợ version 1. Lỗi này **không tự hết** khi thử lại 10 lần. Nếu consumer liên tục `basicNack(requeue=true)`, cùng message có thể quay lại ngay, lấp đầy consumer slots, tăng CPU/network, tạo noise trong logs và kéo chậm các message hợp lệ phía sau.

Trong hệ thống tin cậy, **poison message** cần được phân loại, **cách ly** vào một queue có giám sát và xử lý theo quy trình điều tra. Không nên âm thầm ACK và bỏ qua, cũng không nên lặp retry vô hạn.

Sau bài này, người học có thể:

1. Định nghĩa **poison message**, phân biệt lỗi dữ liệu vĩnh viễn, lỗi nghiệp vụ không thể phục hồi, lỗi hạ tầng tạm thời và **unknown outcome**.
2. Giải thích vì sao requeue nóng có thể tạo **redelivery loop** và làm sụt throughput của những message tốt.
3. Chọn `basicAck`, `basicReject(tag,false)`, `basicNack(tag,false,false)` và `basicNack(tag,false,true)` đúng với trách nhiệm dữ liệu.
4. Thiết kế flow **work queue → DLX → quarantine DLQ**, retry có backoff và ngân sách thử lại hữu hạn.
5. Biết quorum queue `delivery-limit` mặc định từ RabbitMQ 4.0, và thay đổi **đếm `basic.nack`/`basic.reject` trong 4.3**.
6. Phân biệt `x-death`, `x-delivery-count`, `x-acquired-count`, AMQP `redelivered` và retry counter của ứng dụng.
7. Tạo **quarantine queue có thể điều tra**: lưu event ID, message ID, reason, schema version, timestamps, correlation ID và sanitized error context.
8. Thực hành **Java 17 + RabbitMQ Java Client + H2** với message hợp lệ, JSON hỏng, schema không hỗ trợ, lỗi DB giả lập và idempotent processing.
9. Dùng **Spring AMQP** để phân loại ngoại lệ, cấu hình listener và tránh mặc định requeue vô tận.
10. Quan sát bằng Management UI/CLI/HTTP API, thiết kế alert, redrive an toàn, retention, bảo mật và checklist kiểm thử.

**Tiêu chí nghiệm thu:** cùng một source queue, message JSON hợp lệ được commit rồi ACK; JSON hỏng hoặc schema không hỗ trợ được **reject với `requeue=false`**, được DLX định tuyến tới quarantine queue, có `x-death.reason=rejected`; lỗi transient chỉ thực hiện **một lần requeue có kiểm soát trong lab**, không chạy vòng lặp tự động; đọc quarantine phải biết đó là thao tác có thể làm thay đổi trạng thái.

> **Phạm vi:** chỉ thao tác trên queue/exchange có tên `lab.poison.007.*` ở vhost test. Không tự xóa/purge queue production, không thay policy chung và không đưa thông tin cá nhân/secret vào message demo hoặc logs.

## 2. Poison message là gì, và điều gì KHÔNG phải poison?

**Poison message** là message không thể được consumer xử lý thành công theo contract/logic hiện tại; khi cứ giao lại nó tiếp tục gây lỗi, có nguy cơ cản trở các message khác. Không phải mọi exception hay mọi redelivery đều chứng minh message là poison.

| Tình huống | Phân loại ban đầu | Nên làm gì? |
|---|---|---|
| JSON không parse được; encoding sai | **Permanent / poison** | Reject không requeue → quarantine, ghi reason dạng mã. |
| `schemaVersion` không được hỗ trợ | **Permanent với consumer hiện tại** | Quarantine, đối chiếu producer rollout/schema registry; có thể redrive sau khi nâng consumer. |
| Thiếu `eventId`/`orderId` bắt buộc | **Permanent / invalid contract** | Quarantine, không retry nóng. |
| Event ID đã có nhưng payload khác | **Integrity/collision** | Quarantine, alert; không coi là duplicate hợp lệ. |
| DB unavailable/connection timeout | **Transient** | Retry có delay/backoff/budget, tạm dừng nguồn khi outage diện rộng. |
| DB deadlock/serialization conflict | **Transient có giới hạn** | Retry transaction an toàn, kiểm soát concurrency/budget. |
| External API trả HTTP 429/503 | **Transient hoặc quá tải** | Backoff/jitter, tuân thủ Retry-After nếu áp dụng. |
| External API trả 400 vì yêu cầu sai | **Thường permanent** | Phân loại theo contract; quarantine, không retry vô hạn. |
| HTTP timeout sau lệnh chuyển tiền | **Unknown outcome** | Tra trạng thái theo idempotency key; không mặc định thử lại với operation ID mới. |
| Consumer crash sau DB commit, trước ACK | **Redelivery hợp lệ** | Dedupe theo event ID trong DB, ACK delivery mới khi xác nhận effect đã commit. |
| Message đã hết TTL | **Hết hạn vận chuyển** | Dead-letter với reason `expired` nếu DLX hợp lệ; chưa chắc dữ liệu sai. |
| Queue quá `max-length` | **Overflow** | Dead-letter/drop theo policy, reason `maxlen`; chưa chắc consumer/producer sai. |

### 2.1 Không đánh đồng “message bị đưa DLQ” với “message poison”

DLQ còn có thể chứa message **expired**, **maxlen**, **delivery_limit**. Lỗi hợp đồng vĩnh viễn thường cho reason `rejected` nếu consumer đã chủ động loại. Đọc `x-death` **và** application logs/validation outcome trước khi kết luận nguyên nhân gốc.

### 2.2 Đặc trưng của một lỗi không thể tự phục hồi

Ví dụ một message:

```json
{
  "eventId": "evt-bad-0001",
  "eventType": "job.created",
  "schemaVersion": 999,
  "jobId": "job-0001"
}
```

Consumer chỉ hỗ trợ `schemaVersion=1`; retry message 100 lần không đổi payload hay consumer code nên **không có cơ sở để thành công**. Cần nâng schema compatibility, sửa producer hoặc cô lập dữ liệu để xem xét.

Ngược lại, một event hợp lệ thất bại do DB timeout có thể thành công khi database khôi phục. Điều tra **mức độ tất định của lỗi**, khả năng phục hồi và trạng thái commit, không chọn hành động chỉ theo số lần exception.

## 3. Hậu quả của poison message nếu không có queue cách ly

```mermaid
flowchart LR
    P["Producer"] --> X{"Exchange"}
    X --> Q[("Work queue")]
    Q --> C["Consumer"]
    C -->|"Poison: parse failed"| R["basicNack\nrequeue=true"]
    R --> Q
    Q --> V["Hàng đợi có thể bị kẹt\ncác message khác chậm"]
```

Các rủi ro chính:

- **Redelivery storm:** nhận → lỗi → requeue → nhận lại ngay; tốn CPU, network, broker scheduling và log ingestion.
- **Head-of-line interference:** message hỏng chiếm delivery slots, gây tail latency lớn cho những message tốt; trên nhiều consumers, lỗi có thể chuyển qua lại.
- **Prefetch saturation:** nhiều message đang Unacked và handler bị kẹt/requeue, làm các consumer không nhận được message mới.
- **Thao tác thủ công thiếu bằng chứng:** nếu ACK/drop luôn, không còn message/body để kiểm tra producer schema hay lỗi mapping.
- **Duplicate business effects:** xử lý nửa chừng hoặc commit xong trước ACK rồi redeliver khiến side effect có nguy cơ lặp.
- **Vận hành không kiểm soát:** dead letters tích tụ nhưng không có ownership/SLA/redrive khiến DLQ thành kho chứa vĩnh viễn.
- **Mất dữ liệu:** nguồn không có DLX hoặc DLX route sai; `requeue=false` có thể xóa message mà không chuyển vào queue nào.

Một **quarantine queue** không tự sửa lỗi. Nó tạo **điểm bàn giao và điều tra có kiểm soát**, tách message chưa xử lý được ra khỏi luồng tiêu thụ bình thường để hệ thống vẫn tiếp tục phục vụ các message hợp lệ.

## 4. Kiến trúc retry và quarantine

```mermaid
flowchart TD
    P["Publisher\nconfirm + outbox nếu cần"] --> X{"Work exchange"}
    X --> W[("Work queue\nmanual ACK")]
    W --> C["Consumer\nvalidate + business TX"]
    C --> K{"Kết quả"}
    K -->|"Commit hoặc dedupe"| A["ACK"]
    K -->|"Permanent"| R["REJECT\nrequeue=false"]
    R --> DLX{"Quarantine DLX"}
    DLX --> DLQ[("Quarantine queue")]
    DLQ --> OP["Điều tra có kiểm soát\nfix, audit, redrive"]
    K -->|"Transient"| B["Bounded retry\nbackoff + jitter"]
    B -->|"Có budget"| W
    B -->|"Exhausted"| R
    K -->|"Commit outcome unknown"| I["Reconcile eventId\ntrước khi thử lại"]
```

### 4.1 Work queue, retry queue và quarantine queue không phải một

| Thành phần | Trách nhiệm | Chính sách điển hình |
|---|---|---|
| **Work queue** | Delivery tác vụ bình thường. | Durable theo SLA; consumer ACK sau transaction. |
| **Retry queue/delay state** | Chờ lần thử tiếp theo đối với lỗi transient. | Delayed retry, TTL+DLX hoặc scheduling có backoff và giới hạn. |
| **Quarantine DLQ** | Giữ message lỗi để điều tra. | Ít hoặc không có consumer tự động; hạn chế quyền; alert oldest age. |
| **Error registry** | Ghi phân loại lỗi/nhật ký điều tra liên quan event ID. | Sanitized metadata, audit, mã lỗi và version. |
| **Publisher outbox** | Giữ publish chưa chắc chắn. | Confirm ACK mới mark sent theo contract; timeout là unknown. |
| **Consumer inbox** | Ghi event đã commit nghiệp vụ. | Unique `(handler,eventId)` cùng transaction với effect. |

Nếu retry queue hết TTL và DLX quay về work queue, đó là **lịch retry có delay**, không phải DLQ cuối cùng. Đừng gán cùng một queue vừa làm quarantine điều tra vừa tự động chuyển toàn bộ message về work ngay lập tức.

### 4.2 Quy trình quyết định khi nhận delivery

1. **Validate syntax/contract** trước khi gọi DB/API: JSON parse, version, IDs, required fields, enum, size, signatures.
2. **Kiểm tra idempotency**: event ID đã commit với cùng payload/meaning → ACK lại mà không lặp business effect.
3. **Thực hiện nghiệp vụ trong transaction** và chỉ ACK sau commit.
4. Nếu **permanent**, reject không requeue; ghi sanitized failure reason + event ID.
5. Nếu **transient**, chọn retry có budget/backoff hoặc pause consumer; không quay vòng nóng.
6. Nếu **UNKNOWN** (DB commit/network timeout, external API outcome mơ hồ), đối soát trước khi retry.
7. Nếu message đã về quarantine, không tự redrive trừ khi có remediation và approval phù hợp.

## 5. Consumer acknowledgement: một boolean có thể đổi cả chiến lược

RabbitMQ manual acknowledgement có các lệnh quan trọng:

| Java Client call | Ý nghĩa | Có dead-letter ngay không? |
|---|---|---|
| `channel.basicAck(tag,false)` | Hoàn tất delivery; xóa khỏi work queue. | Không. |
| `channel.basicReject(tag,false)` | Từ chối **một** delivery, không requeue. | Có thể, nếu DLX và binding hợp lệ. |
| `channel.basicNack(tag,false,false)` | Từ chối delivery, không requeue. | Có thể dead-letter như reject. |
| `channel.basicNack(tag,false,true)` | Trả delivery về queue. | **Không ngay**; tùy delivery-limit/TTL khác sau đó. |
| `channel.basicReject(tag,true)` | Trả delivery về queue theo AMQP reject semantics. | Không ngay; quan trọng với quorum 4.3 delivery counters. |
| `basicAck(tag,true)` | ACK nhiều delivery theo tag. | Nguy hiểm nếu một số delivery trước chưa commit. |

**Không đảo thứ tự** `multiple` và `requeue` trong `basicNack(long tag, boolean multiple, boolean requeue)`. Nếu chỉ muốn xử lý một message, mặc định `multiple=false`.

### 5.1 Đừng dùng `autoAck=true` cho tác vụ có trách nhiệm bền vững

Trong Java Client, `basicGet(queue,true)` và `basicConsume(queue,true,...)` khiến broker coi message đã được xử lý khi gửi, trước khi ứng dụng commit. Nếu parser/crash sau đó, message có thể mất. Lab dùng `basicGet(queue,false)` rồi ACK/REJECT rõ ràng.

Trong Spring AMQP, `AcknowledgeMode.AUTO` thường được container ACK **sau khi listener thành công**, không tương đương Java Client `autoAck=true`. Spring `AcknowledgeMode.NONE` mới tương ứng no-ack ở broker.

### 5.2 Một delivery tag không phải event ID

Delivery tag chỉ có ý nghĩa **trên channel đã nhận**; không dùng để dedupe qua restart/another consumer. Khi channel đóng trước ACK, message có thể được giao lại trên channel mới với **tag mới**. Business idempotency cần `eventId` ổn định + DB unique constraint.

### 5.3 ACK trước COMMIT và COMMIT trước ACK

```text
Sai (có nguy cơ mất việc):
  basicAck -> DB transaction -> crash trước commit

Đúng theo at-least-once + idempotency:
  DB transaction COMMIT -> basicAck

Cửa sổ không tránh hoàn toàn:
  COMMIT thành công -> crash trước broker nhận ACK
  -> redelivery -> inbox dedupe -> ACK delivery mới
```

Quarantine cũng không bỏ qua ranh giới này: nếu consumer đã commit job nhưng sau đó ném exception, **không** được reject như poison một message đã có effect mà chưa đối soát.

## 6. Phân loại exception và ngân sách retry

### 6.1 Taxonomy ứng dụng

Có thể đặt một bảng classification rõ ràng:

| Mã lỗi ứng dụng | Loại | Retry budget gợi ý | Hành động hết budget |
|---|---|---|---|
| `INVALID_JSON` | Permanent | 0 | Quarantine ngay. |
| `UNSUPPORTED_SCHEMA` | Permanent theo consumer hiện tại | 0 | Quarantine, chờ nâng consumer/compatibility. |
| `MISSING_REQUIRED_FIELD` | Permanent | 0 | Quarantine. |
| `EVENT_ID_COLLISION` | Integrity | 0 | Quarantine và alert nghiêm trọng. |
| `DB_DEADLOCK` | Transient | 2–5 có backoff | Quarantine hoặc delayed manual review nếu kéo dài. |
| `DB_UNAVAILABLE` | Transient diện rộng | Rate limit/pause thay vì từng message retry nóng | Giữ message bền vững, cảnh báo. |
| `UPSTREAM_503` / `429` | Transient | Theo Retry-After/budget | Quarantine hoặc workflow bù. |
| `UNKNOWN_EXTERNAL_OUTCOME` | Unknown | **Query trạng thái trước** | Reconcile/saga, không gọi side effect với ID mới. |
| `BUG_NULL_POINTER` | Chưa rõ: có thể deterministic | Phân loại và alert | Quarantine có context; không retry vô hạn. |

Các con số retry là **minh họa thiết kế**, không phải default RabbitMQ. Mỗi domain cần định nghĩa thời hạn, deadline, cost và liệu retry có gây side effect.

### 6.2 Công thức backoff

Một phương án exponential backoff có cap:

\[
d_n=\min(d_{\max},d_0\cdot 2^{n-1})
\]

Trong đó `n` là số lần thử lại sau lần thất bại đầu; thêm **jitter** để nhiều consumers không quay lại cùng lúc. Ví dụ `d0=1s`, `dmax=30s`: 1s, 2s, 4s, 8s ... tới 30s. Không dùng `Thread.sleep` nhiều phút ngay trong consumer khi có hàng nghìn delivery; thay bằng delayed queue/scheduler/broker delayed retry phù hợp.

### 6.3 Đếm lần thử bằng nguồn nào?

- **Ứng dụng retry counter**: nằm trong một durable attempt registry hoặc message header do ứng dụng quản lý, có semantics ổn định khi republish; phải bảo vệ khỏi client input và duplicate.
- **`x-death.count`**: ghi nhận **các lần dead-letter cùng queue/reason**; không bằng số lần `basicNack(requeue=true)` nói chung.
- **Quorum `x-delivery-count`**: đếm lần delivery thất bại theo semantics broker/version, **không** bao phủ mọi business retry.
- **`redelivered` flag**: chỉ dấu có giao lại, không là số lần và **không** thể chứng minh “chưa xử lý nghiệp vụ”.
- **Publisher attempt count**: số lần gửi lên broker (có thể duplicate publish độc lập); khác consumer delivery count.

**Không** mặc định dùng một header trong bảng trên thay thế mọi counter. Những bản republish thủ công có thể được coi là **message mới đối với broker**, trong khi `eventId` và operation ID nghiệp vụ vẫn phải ổn định.

## 7. Quorum queue: poison-message handling khác nhau theo phiên bản

RabbitMQ quorum queue có **delivery limit** để xử lý message liên tục được nhận rồi giao lại không thành công. Cấu hình và cách đếm đã thay đổi đáng kể qua phiên bản — phải kiểm tra RabbitMQ version thực tế trước khi viết logic.

| Phiên bản RabbitMQ | Delivery limit mặc định | `basic.nack(requeue=true)` tính vào limit? | `basic.reject(requeue=true)` tính failure? |
|---|---|---|---|
| **3.13 và các bản trước 4.0** | Không có giới hạn mặc định như 4.x | Phụ thuộc semantics cũ/limit được cấu hình | Kiểm tra docs đúng version; không suy theo 4.3. |
| **4.0–4.2** | **20** | **Có**; các lần requeue được tính vào limit theo cơ chế cũ | Có. |
| **4.3+** | **20** | **Không**; NACK return không đánh dấu failed delivery | **Có**; reject đánh dấu failed delivery. |

**Đặc biệt 4.3:** nếu consumer `basicNack(tag,false,true)` liên tục và chỉ dựa vào `delivery-limit=20` để đưa poison message vào DLQ, nó **có thể lặp vô hạn** vì NACK requeue không tăng failed-delivery count. Nếu muốn broker đếm failure, dùng `basicReject(tag,true)` trong trường hợp phù hợp; còn nếu đã biết message poison permanent, `basicReject(tag,false)` để quarantine ngay.

Từ RabbitMQ 4.3:
- `x-delivery-count` phản ánh **các failed deliveries**.
- `x-acquired-count` phản ánh số lần broker gán delivery cho consumer, có thể cao hơn và **không chứng minh callback đã thực sự chạy**.
- Consumer/channel crash với message Unacked có thể tính failed delivery; các trường hợp return không báo failure có thể không tăng delivery count.
- Cờ `redelivered` vẫn chỉ là boolean, không là attempt counter.

Tham khảo: [RabbitMQ Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues), [RabbitMQ 4.2 Quorum Queues](https://www.rabbitmq.com/docs/4.2/quorum-queues), [RabbitMQ 4.3 Release](https://www.rabbitmq.com/blog/2026/04/23/rabbitmq-4.3-release).

### 7.1 Cấu hình delivery-limit bằng policy

Ví dụ **chỉ trên một quorum queue lab**:

```bash
rabbitmqctl set_policy -p / lab-poison-007-quorum-limit \
  '^lab\.poison\.007\.quorum\.work\.q$' \
  '{"delivery-limit":3,"dead-letter-exchange":"lab.poison.007.quarantine.dlx","dead-letter-routing-key":"quarantine"}' \
  --apply-to quorum_queues --priority 5
```

Sau khi vượt delivery limit theo semantics đang chạy, broker dead-letter nếu DLX/binding hợp lệ; **nếu thiếu DLX có thể drop message**. `delivery-limit=3` chỉ dùng để dễ thử trong lab; production cần sizing theo nghiệp vụ.

Từ RabbitMQ 4.0, nếu không cấu hình DLX, message vượt default limit 20 có thể bị **loại mất**, vì vậy nên đặt DLX/quarantine cho quorum work queues và giám sát reason `delivery_limit`.

### 7.2 `x-delivery-limit=-1` không phải phương án chữa poison

`x-delivery-limit=-1` (hoặc policy limit tương đương theo hỗ trợ phiên bản) vô hiệu hóa giới hạn. Điều này dễ tạo retry vô tận/queue instability; **không** dùng chỉ để tránh message bị dead-letter, trừ khi có chiến lược thay thế đã được kiểm soát và duyệt.

Quorum `delivery-limit` khác retry budget ở ứng dụng. Nếu một worker cố publish lại message mới mỗi lần thay vì requeue delivery cũ, delivery count của broker có thể reset, nên ứng dụng vẫn cần **stable event ID** và durable attempt policy.

### 7.3 Prefetch >1 và nhóm Unacked

Khi consumer với prefetch lớn crash nhiều lần, nhiều delivery Unacked có thể bị requeued như một nhóm và đạt delivery limit cùng nhau, **kể cả khi một số message không phải poison**. Vì thế không dùng reason `delivery_limit` như bằng chứng chắc chắn rằng JSON/business logic của từng message sai.

### 7.4 Quorum 4.3 native delayed retry

RabbitMQ 4.3+ hỗ trợ **quorum delayed retry** với policy keys:

```bash
rabbitmqctl set_policy -p / lab-poison-007-quorum-delay \
  '^lab\.poison\.007\.quorum\.delay\.q$' \
  '{"delayed-retry-type":"all","delayed-retry-min":1000,"delayed-retry-max":30000}' \
  --apply-to quorum_queues
```

`delayed-retry-type` có các chế độ như `disabled`, `all`, `failed`, `returned`. Đây là ví dụ một queue **khác** với queue giới hạn ở mục 7.1 để tránh các regular policies chồng pattern. Delayed retry sử dụng **linear backoff dựa trên delivery count**, có thể được cap; không nhầm với công thức exponential backoff của ứng dụng ở mục 6.

**Không có tính năng này trước 4.3.** Không tự xây một vòng TTL/DLX nếu broker version/requirements cho phép cơ chế native đơn giản hơn; nhưng cũng không cho rằng mọi NACK trong 4.3 sẽ tăng `x-delivery-count`: cùng một kiểu return có thể duy trì độ trễ tối thiểu.

## 8. Quarantine DLX/DLQ: topology và độ tin cậy

```mermaid
flowchart LR
    P["Publisher"] -->|"default exchange"| W[("lab.poison.007.work.q\nclassic durable")]
    W -->|"permanent reject / maxlen / expired"| X{"lab.poison.007.quarantine.dlx\ndirect"}
    X -->|"routing key quarantine"| D[("lab.poison.007.quarantine.q\nclassic durable")]
    D --> F["Forensic inspect\napproval-based redrive"]
```

### 8.1 Cấu hình bằng queue arguments cho lab

```java
Map<String, Object> args = Map.of(
    "x-queue-type", "classic",
    "x-dead-letter-exchange",
        "lab.poison.007.quarantine.dlx",
    "x-dead-letter-routing-key", "quarantine"
);

channel.queueDeclare(
    "lab.poison.007.work.q",
    true, false, false, args);
```

### 8.2 Cấu hình bằng regular policy cho production

RabbitMQ khuyến nghị policy để thay DLX động:

```bash
rabbitmqctl set_policy -p / lab-poison-007-dlx \
  '^lab\.poison\.007\.policy\.work\.q$' \
  '{"dead-letter-exchange":"lab.poison.007.quarantine.dlx","dead-letter-routing-key":"quarantine"}' \
  --apply-to queues --priority 5
```

Đây là **queue tên khác** dành cho ví dụ policy. **Không** áp policy vào `lab.poison.007.work.q` đã hardcode `x-dead-letter-exchange` rồi kỳ vọng policy ghi đè; client x-arguments thắng regular policy cho các DLX keys tương ứng. Nếu cần đổi một queue đang chạy từ x-arguments sang policy, phải thiết kế cutover/migration.

### 8.3 Thứ tự khai báo và quyền

**Provisioning gợi ý:** declare DLX exchange → declare quarantine queue → bind target → declare source queue → chạy consumer.

DLX nằm trong **cùng vhost** với source queue; user khai báo source cần quyền configure queue, read source và write DLX. Binding key phải trùng `quarantine` trong ví dụ. Nếu exchange không tồn tại, không có binding hoặc target không nhận, at-most-once dead-lettering có thể **mất message**.

### 8.4 Classic at-most-once và quorum at-least-once

Dead-lettering mặc định thường không dùng internal publisher confirms để đảm bảo target đã nhận trước khi source loại message. Với **source quorum queue**, có thể cấu hình at-least-once DLX để giữ message nguồn tới khi target confirms:

```bash
rabbitmqctl set_policy -p / lab-poison-007-safe-dlx \
  '^lab\.poison\.007\.quorum\.safe\.q$' \
  '{"dead-letter-exchange":"lab.poison.007.quarantine.dlx","dead-letter-routing-key":"quarantine","dead-letter-strategy":"at-least-once","overflow":"reject-publish"}' \
  --apply-to quorum_queues --priority 5
```

Để có hiệu lực cần thỏa điều kiện broker version/feature flags, **source quorum**, `overflow=reject-publish`, DLX hợp lệ và target confirms. Khi target không sẵn sàng, messages pending được giữ ở source, làm tăng tài nguyên/backlog; chiến lược này **vẫn có thể tạo duplicates** trong quarantine khi confirm thất lạc.

**Không** đổi strategy sang at-most-once hoặc overflow sang `drop-head` khi có retained dead letters mà chưa có kế hoạch dữ liệu; thay đổi có thể làm mất phần pending. Quorum không hỗ trợ mode overflow `reject-publish-dlx`; đừng nhầm nó với `dead-letter-strategy=at-least-once`.

## 9. Dữ liệu phục vụ điều tra: message và nhật ký bổ sung

### 9.1 Headers RabbitMQ thường hữu ích

| Trường | Ý nghĩa | Không nên suy |
|---|---|---|
| `messageId` | Message ID do publisher cung cấp. | Không tự bảo đảm globally unique; cần producer contract. |
| `eventId` trong payload | Stable business event ID để dedupe. | Không lấy delivery tag thay thế. |
| `correlationId` | Liên kết trace/request/workflow. | Không đính PII/credential làm ID. |
| `x-death` | Dead-letter events, nén theo cặp queue/reason. | Không bằng tổng số mọi retry/callback. |
| `x-first-death-queue/reason/exchange` | Thông tin lần chết đầu. | Không được ứng dụng giả mạo để thay lịch sử broker. |
| `x-last-death-*` | Thông tin lần chết gần nhất. | Không nhất thiết nói root cause nghiệp vụ. |
| `x-delivery-count` (quorum) | Broker-side failed delivery count theo version. | Không bằng số lần business API đã gọi. |
| `x-acquired-count` (quorum 4.3+) | Số lần được gán cho consumer. | Không chứng minh consumer đã chạy callback. |
| `redelivered` | Có giao lại delivery. | `false` không chứng minh event business chưa từng publish trùng. |
| `schemaVersion` | Schema contract version. | Không tự nói app nào tạo lỗi. |

Ví dụ khi một consumer reject message từ work queue:

```text
messageId: evt-poison-001
body: {"eventId":"evt-poison-001","schemaVersion":99,...}
x-first-death-queue: lab.poison.007.work.q
x-first-death-reason: rejected
x-last-death-reason: rejected
x-death:
  - queue: lab.poison.007.work.q
    reason: rejected
    count: 1
```

Đây là **minh họa ý nghĩa**, không phải JSON exact của Java Client/Management API. Trong AMQP 0-9-1, headers được trả về dưới dạng tables/lists và các kiểu AMQP của client library.

### 9.2 `x-death` không phải nguồn sự thật của mọi retry

- `basicNack(...,true)` / `basicReject(...,true)` giữ message trong source, không tạo một dead-letter record ngay.
- Republish từ ứng dụng có thể được broker coi là **message mới** với counters/history khác.
- RabbitMQ 4.x xử lý các `x-*` headers gửi từ client theo quy tắc bảo vệ riêng; **không gửi/giả mạo `x-death`** như cách “tăng retry count”.
- Giữ retryCount ứng dụng trong một field/header riêng hoặc durable record có quyền kiểm soát; Spring AMQP versions mới hỗ trợ trường retry count chuyên dụng.
- Nếu cần forensic đáng tin cậy, kết hợp broker headers, logs và business DB, không chỉ một số đếm.

### 9.3 Quarantine record cần gì?

Một cách lưu metadata điều tra (ngoài message gốc, có phân quyền):

```json
{
  "incidentId": "inc-poison-007-0001",
  "eventId": "evt-poison-001",
  "sourceQueue": "lab.poison.007.work.q",
  "errorCode": "UNSUPPORTED_SCHEMA",
  "schemaVersion": 99,
  "consumerVersion": "consumer-v2",
  "attemptsObserved": 1,
  "firstSeenAt": "2026-11-28T10:20:00Z",
  "lastSeenAt": "2026-11-28T10:20:00Z",
  "status": "QUARANTINED",
  "ownerTeam": "integration",
  "redriveApproved": false
}
```

Các giá trị trên là **dữ liệu giả lập**. Không nhất thiết tạo một DB phụ cho mọi hệ thống; một log/incident record có audit cũng có thể phù hợp. Nhưng **không trông chờ DLQ tự biết** exception class/stack trace: broker chỉ ghi lý do kỹ thuật vì sao message rời queue.

### 9.4 Bảo mật và retention

DLQ có thể giữ payload lỗi lâu hơn queue chính, chứa thông tin khách hàng, token hoặc request độc hại. Cần:

- Phân quyền **read DLQ** và **redrive** tách khỏi consumer bình thường.
- TLS giữa client và broker, secrets manager, least-privilege vhost permissions.
- Có retention/quota riêng và alert trước `max-length`/disk alarm.
- Log error code, event ID an toàn, schema version, exception class; **không** log raw PII, token, thẻ thanh toán, authorization header hoặc toàn bộ stack trace trong message headers.
- Tạo hash/checksum của payload để đối soát **không cần phơi toàn bộ nội dung** khi phù hợp.
- Kiểm tra file attachment hoặc binary payload trước khi xuất ra máy của operator; không chạy mã/script từ message quarantined.

## 10. Lab: giữ message lỗi để điều tra, xử lý message tốt một lần

Bài lab dùng **Java 17 + RabbitMQ Java Client + Jackson + H2 file database** để kết hợp hai mục tiêu:

- **Cách ly poison:** JSON không parse được, schema không hỗ trợ hoặc `eventId` mâu thuẫn → `basicReject(tag,false)` → quarantine DLX → quarantine queue, có metadata `x-death`.
- **Không lặp nghiệp vụ:** event hợp lệ được commit vào H2 cùng với inbox marker, sau đó ACK; cùng event ID + payload được giao lại không tạo thêm job.

### 10.1 Topology

```mermaid
flowchart TB
    P["Java publisher\nconfirmSelect()"] -->|"default exchange"| W[("lab.poison.007.work.q\nclassic durable")]
    W -->|"basicGet(autoAck=false)"| C["Java consumer\nvalidate + H2 TX"]
    C -->|"Valid/deduped"| A["DB COMMIT → basicAck"]
    C -->|"Invalid"| R["basicReject(requeue=false)"]
    C -->|"DB tạm lỗi"| NR["basicNack(requeue=true)\nchỉ một lần ở lab"]
    NR --> W
    R --> X{"lab.poison.007.quarantine.dlx\ndirect"}
    X -->|"binding quarantine"| Q[("lab.poison.007.quarantine.q\nclassic durable")]
    Q --> V["Review một message\nNACK requeue=true\nkhông xóa khỏi DLQ"]
```

| Tài nguyên | Cấu hình | Vai trò |
|---|---|---|
| `lab.poison.007.work.q` | Classic durable, manual ACK, DLX arguments. | Nhận việc hợp lệ/lỗi từ publisher. |
| `lab.poison.007.quarantine.dlx` | Direct durable exchange. | Nhận dead letters từ source. |
| `lab.poison.007.quarantine.q` | Classic durable, binding key `quarantine`. | Giữ message để điều tra. |
| H2 `processed_events` | Primary key `(handler_name,event_id)`. | Dedupe business event. |
| H2 `business_jobs` | Primary key `(handler_name,event_id)`. | Lưu tác dụng phụ mô phỏng trong cùng transaction. |

**Điểm thiết kế:** H2 database được lưu trên đĩa trong thư mục thực hành. Chạy lại Java process không xóa inbox hay business records, vì vậy có thể quan sát duplicate suppression sau reconnect/retry. Đây là lab **một process tại một thời điểm**, chưa phải topology HA.

### 10.2 Kịch bản

| Lệnh | Tác dụng |
|---|---|
| `setup` | Tạo exchange, source/quarantine queues, binding và H2 schema; không purge. |
| `publish valid <eventId> <jobId>` | Gửi JSON hợp lệ schema version 1. |
| `publish malformed <eventId> <jobId>` | Gửi JSON cố ý hỏng, message ID vẫn có. |
| `publish unsupported <eventId> <jobId>` | Gửi JSON parse được nhưng `schemaVersion=99`. |
| `receive-one` | Nhận **một** message, phân loại rồi ACK/REJECT/NACK. |
| `inspect` | Xem Ready của work/quarantine và số records H2. |
| `review-quarantine` | Lấy **một** delivery từ quarantine để in metadata, rồi `NACK requeue=true` (không xóa, nhưng thay đổi delivery state). |

Để mô phỏng lỗi hạ tầng tạm thời, đặt environment variable `LAB_SIMULATE_DB_DOWN=true` **cho một lần `receive-one`**. Code NACK requeue=true rồi process kết thúc; chạy lại không đặt biến sẽ commit và ACK thành công. **Không** tạo vòng lặp `while(true)` retry trong lab.

### 10.3 Điều kiện môi trường

- RabbitMQ AMQP listener trên `127.0.0.1:5672` hoặc broker test được phép truy cập.
- Java 17+, Maven 3.9+.
- RabbitMQ user có configure/read/write cho exchange/queues tương ứng ở vhost test.
- Không có consumer khác đọc work queue trong lúc thử nghiệm.
- Có thể mở Management UI (thường `127.0.0.1:15672`) để xem Ready/Unacked.
- Tên queue lab chưa được dùng với arguments không tương đương; nếu đã có, kiểm tra trước khi declare để tránh `406 PRECONDITION_FAILED`.

**Không dùng payload thật.** Toàn bộ lệnh mẫu tạo event IDs/job IDs giả lập. Đừng chạy `review-quarantine` trên DLQ production vì nó có thể thay đổi trạng thái delivery, prefetch/metrics và thứ tự.

## 11. Maven project cho Java lab

### 11.1 Cấu trúc thư mục

```text
poison-quarantine-lab/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── demo/
                └── PoisonQuarantineLab.java
```

### 11.2 `pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>demo</groupId>
    <artifactId>poison-quarantine-lab</artifactId>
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
            <version>2.19.2</version>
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

Các phiên bản dependency chỉ là ví dụ có cú pháp rõ ràng cho bài học, **không** phải lời khuyên dùng chúng mãi trong production. Dự án thật nên dùng dependency management/BOM và quy trình cập nhật security patch. Module đang được biên soạn **không chạy Maven build hoặc Gradle**; đoạn code dưới dùng để người học thực hành riêng.

## 12. Mã Java hoàn chỉnh, có transaction inbox + quarantine

Lưu nối tiếp **ba block Java ở mục 12.1, 12.2 và 12.3** vào **một file** `src/main/java/demo/PoisonQuarantineLab.java`. Block đầu mở class, block cuối đóng class; đừng đặt ba block thành ba class có cùng tên.

### 12.1 Imports, topology và publisher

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

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.HexFormat;
import java.util.Map;
import java.util.concurrent.atomic.AtomicBoolean;

public final class PoisonQuarantineLab {

    private static final String PREFIX = "lab.poison.007.";
    private static final String WORK = PREFIX + "work.q";
    private static final String DLX = PREFIX + "quarantine.dlx";
    private static final String QUARANTINE = PREFIX + "quarantine.q";
    private static final String QUARANTINE_KEY = "quarantine";
    private static final String HANDLER = "lab-job-processor";

    private static final String JDBC_URL =
            "jdbc:h2:file:./poison-007-h2-db";
    private static final ObjectMapper MAPPER =
            new ObjectMapper();

    private record Event(String eventId, String jobId) {}

    private static class InvalidEvent extends RuntimeException {
        InvalidEvent(String message) {
            super(message);
        }
    }

    private static String env(String name, String fallback) {
        String value = System.getenv(name);
        return value == null || value.isBlank()
                ? fallback : value;
    }

    private static ConnectionFactory factory() {
        ConnectionFactory cf = new ConnectionFactory();
        cf.setHost(env("RABBITMQ_HOST", "127.0.0.1"));
        cf.setPort(Integer.parseInt(
                env("RABBITMQ_PORT", "5672")));
        cf.setVirtualHost(env("RABBITMQ_VHOST", "/"));
        cf.setUsername(env("RABBITMQ_USER", "guest"));
        cf.setPassword(env("RABBITMQ_PASS", "guest"));
        cf.setRequestedHeartbeat(30);

        // Lab chỉ chạy một lệnh/lần, recovery có chủ đích.
        cf.setAutomaticRecoveryEnabled(false);
        return cf;
    }

    private static void setup(Channel channel) throws Exception {
        channel.exchangeDeclare(
                DLX, BuiltinExchangeType.DIRECT, true);
        channel.queueDeclare(
                QUARANTINE, true, false, false,
                Map.of("x-queue-type", "classic"));
        channel.queueBind(
                QUARANTINE, DLX, QUARANTINE_KEY);

        channel.queueDeclare(
                WORK, true, false, false,
                Map.of(
                        "x-queue-type", "classic",
                        "x-dead-letter-exchange", DLX,
                        "x-dead-letter-routing-key",
                        QUARANTINE_KEY
                ));

        try (java.sql.Connection db =
                     DriverManager.getConnection(
                             JDBC_URL, "sa", "")) {

            try (java.sql.Statement st =
                         db.createStatement()) {

                st.execute("""
                    CREATE TABLE IF NOT EXISTS processed_events(
                      handler_name VARCHAR(80) NOT NULL,
                      event_id VARCHAR(100) NOT NULL,
                      job_id VARCHAR(100) NOT NULL,
                      body_sha256 VARCHAR(64) NOT NULL,
                      PRIMARY KEY(handler_name, event_id)
                    )
                    """);

                st.execute("""
                    CREATE TABLE IF NOT EXISTS business_jobs(
                      handler_name VARCHAR(80) NOT NULL,
                      event_id VARCHAR(100) NOT NULL,
                      job_id VARCHAR(100) NOT NULL,
                      PRIMARY KEY(handler_name, event_id)
                    )
                    """);
            }
        }

        System.out.println(
                "Topology and persistent H2 schema ready.");
    }

    private static void validateId(
            String label, String value) {

        if (value == null
                || !value.matches("[A-Za-z0-9._-]{1,100}")) {
            throw new IllegalArgumentException(
                    label + " must be safe 1..100 chars");
        }
    }

    private static void publish(
            Connection connection,
            String kind,
            String eventId,
            String jobId) throws Exception {

        validateId("eventId", eventId);
        validateId("jobId", jobId);

        if (!kind.equals("valid")
                && !kind.equals("malformed")
                && !kind.equals("unsupported")) {
            throw new IllegalArgumentException(
                    "kind must be valid|malformed|unsupported");
        }

        String body;
        if (kind.equals("malformed")) {
            body = "{\"eventId\":"; // JSON cố ý sai
        } else {
            int schemaVersion =
                    kind.equals("unsupported") ? 99 : 1;

            body = """
                {"eventId":"%s","eventType":"job.created",
                 "schemaVersion":%d,"jobId":"%s"}
                """.formatted(
                    eventId, schemaVersion, jobId).trim();
        }

        try (Channel publisher = connection.createChannel()) {
            publisher.confirmSelect();
            AtomicBoolean returned = new AtomicBoolean(false);

            publisher.addReturnListener(message -> {
                returned.set(true);
                System.err.println(
                        "BASIC.RETURN messageId="
                        + message.getProperties().getMessageId());
            });

            AMQP.BasicProperties props =
                    new AMQP.BasicProperties.Builder()
                            .messageId(eventId)
                            .type("job.created")
                            .contentType("application/json")
                            .contentEncoding("UTF-8")
                            .deliveryMode(2)
                            .build();

            publisher.basicPublish(
                    "", WORK, true, props,
                    body.getBytes(StandardCharsets.UTF_8));

            publisher.waitForConfirmsOrDie(5_000);

            if (returned.get()) {
                throw new IllegalStateException(
                        "Publish was unroutable");
            }

            System.out.println(
                    "PUBLISH CONFIRMED kind=" + kind
                    + " eventId=" + eventId);
        }
    }
```

**Giải thích:** `setup` tạo DLX rồi DLQ/binding trước source, tránh thiếu routing lúc reject. `publish` dùng một channel cho mỗi message, bật confirms và mandatory. Confirm ACK chỉ cho biết **publish ban đầu**, không là bằng chứng consumer đã xử lý hoặc message đã được chuyển vào quarantine sau này.

### 12.2 Validate, transaction bền vững và xử lý một delivery

```java
    private static Event parseEvent(
            byte[] raw, String messageId) {

        final JsonNode root;

        try {
            root = MAPPER.readTree(raw);
        } catch (JsonProcessingException invalidJson) {
            throw new InvalidEvent("INVALID_JSON");
        } catch (Exception invalidEncoding) {
            throw new InvalidEvent("INVALID_PAYLOAD");
        }

        if (root == null || !root.isObject()) {
            throw new InvalidEvent("INVALID_JSON_ROOT");
        }

        if (root.path("schemaVersion").asInt(-1) != 1) {
            throw new InvalidEvent("UNSUPPORTED_SCHEMA");
        }

        if (!"job.created".equals(
                root.path("eventType").asText())) {
            throw new InvalidEvent("UNSUPPORTED_EVENT_TYPE");
        }

        String eventId = root.path("eventId").asText("");
        String jobId = root.path("jobId").asText("");

        if (!eventId.matches("[A-Za-z0-9._-]{1,100}")
                || !jobId.matches("[A-Za-z0-9._-]{1,100}")) {
            throw new InvalidEvent("INVALID_REQUIRED_ID");
        }

        if (!eventId.equals(messageId)) {
            throw new InvalidEvent("EVENT_ID_MESSAGE_ID_MISMATCH");
        }

        return new Event(eventId, jobId);
    }

    private static String sha256(byte[] raw) throws Exception {
        byte[] digest = MessageDigest
                .getInstance("SHA-256").digest(raw);
        return HexFormat.of().formatHex(digest);
    }

    private static boolean commitOnce(
            Event event, byte[] raw) throws Exception {

        String hash = sha256(raw);

        try (java.sql.Connection db =
                     DriverManager.getConnection(
                             JDBC_URL, "sa", "")) {

            db.setAutoCommit(false);

            try {
                try (PreparedStatement marker =
                             db.prepareStatement("""
                                 INSERT INTO processed_events(
                                     handler_name, event_id,
                                     job_id, body_sha256
                                 ) VALUES (?, ?, ?, ?)
                                 """)) {

                    marker.setString(1, HANDLER);
                    marker.setString(2, event.eventId());
                    marker.setString(3, event.jobId());
                    marker.setString(4, hash);
                    marker.executeUpdate();
                }

                try (PreparedStatement job =
                             db.prepareStatement("""
                                 INSERT INTO business_jobs(
                                     handler_name, event_id, job_id
                                 ) VALUES (?, ?, ?)
                                 """)) {

                    job.setString(1, HANDLER);
                    job.setString(2, event.eventId());
                    job.setString(3, event.jobId());
                    job.executeUpdate();
                }

                // Inbox marker + business effect cùng transaction.
                db.commit();
                return true;

            } catch (SQLException sql) {
                db.rollback();

                if (!"23505".equals(sql.getSQLState())) {
                    throw sql;
                }

                // Có thể duplicate event, hoặc DB integrity issue.
                try (PreparedStatement find =
                             db.prepareStatement("""
                                 SELECT job_id, body_sha256
                                 FROM processed_events
                                 WHERE handler_name=? AND event_id=?
                                 """)) {

                    find.setString(1, HANDLER);
                    find.setString(2, event.eventId());

                    try (ResultSet rs = find.executeQuery()) {

                        if (!rs.next()) {
                            throw new InvalidEvent(
                                    "DB_INTEGRITY_CONFLICT");
                        }

                        String oldJob = rs.getString(1);
                        String oldHash = rs.getString(2);

                        if (!oldJob.equals(event.jobId())
                                || !oldHash.equals(hash)) {
                            throw new InvalidEvent(
                                    "EVENT_ID_COLLISION");
                        }

                        // Marker hợp lệ nhưng hãy xác nhận cả
                        // business record đã tồn tại.
                        try (PreparedStatement check =
                                     db.prepareStatement("""
                                         SELECT COUNT(*)
                                         FROM business_jobs
                                         WHERE handler_name=?
                                           AND event_id=?
                                           AND job_id=?
                                         """)) {

                            check.setString(1, HANDLER);
                            check.setString(2, event.eventId());
                            check.setString(3, event.jobId());

                            try (ResultSet count =
                                         check.executeQuery()) {
                                count.next();

                                if (count.getInt(1) != 1) {
                                    throw new InvalidEvent(
                                            "MISSING_BUSINESS_EFFECT");
                                }
                            }
                        }

                        // Duplicate hợp lệ, không insert thêm job.
                        return false;
                    }
                }

            } catch (RuntimeException e) {
                db.rollback();
                throw e;
            }
        }
    }

    private static void receiveOnce(Channel channel)
            throws Exception {

        GetResponse delivery = channel.basicGet(
                WORK, false); // manual acknowledgement

        if (delivery == null) {
            System.out.println("Work queue has no Ready message");
            return;
        }

        long tag = delivery.getEnvelope().getDeliveryTag();
        String messageId =
                delivery.getProps().getMessageId();

        System.out.println(
                "RECEIVED messageId=" + messageId
                + " redelivered="
                + delivery.getEnvelope().isRedeliver());

        try {
            Event event = parseEvent(
                    delivery.getBody(), messageId);

            // Mô phỏng dependency down CHỈ trong một lần chạy.
            if ("true".equalsIgnoreCase(
                    env("LAB_SIMULATE_DB_DOWN", "false"))) {
                throw new SQLException(
                        "Simulated transient DB outage",
                        "08006");
            }

            boolean created = commitOnce(
                    event, delivery.getBody());

            System.out.println(
                    "DB COMMIT/dedupe complete. "
                    + "new job created=" + created);

            channel.basicAck(tag, false);
            System.out.println("ACK after DB commit/dedupe");

        } catch (InvalidEvent invalid) {
            // Không requeue poison; source queue sẽ DLX.
            System.err.println(
                    "QUARANTINE messageId=" + messageId
                    + " errorCode=" + invalid.getMessage());
            channel.basicReject(tag, false);

        } catch (SQLException dbError) {
            // Một lần NACK để minh hoạ; không while-loop!
            System.err.println(
                    "TRANSIENT messageId=" + messageId
                    + " sqlState=" + dbError.getSQLState());
            channel.basicNack(tag, false, true);
            System.out.println(
                    "Requeued ONE time; use delayed retry "
                    + "with budget in production.");
        }
    }
```

**Giải thích idempotency:**

- `processed_events` và `business_jobs` được ghi **cùng transaction**.
- Nếu cùng `eventId` + đúng raw bytes đã commit, lần xử lý sau trả `created=false` và ACK, không thêm job.
- Nếu cùng `eventId` nhưng body khác, code phân loại `EVENT_ID_COLLISION` và quarantine; không coi là duplicate vô hại.
- Giả lập `LAB_SIMULATE_DB_DOWN=true` phát sinh trước transaction, consumer NACK requeue=true đúng **một lần theo command invocation**, không tạo automatic hot loop.
- Cửa sổ **DB COMMIT xong nhưng ACK thất lạc** vẫn tồn tại; inbox cho phép redelivery an toàn. `basicAck` trên channel không có cơ chế “ack of consumer ACK”.
- Với integration đa consumer, unique constraint bảo vệ race, nhưng còn phải thiết kế isolation/transaction retry và chỉ ACK sau kết quả xác nhận; lab chưa giả lập network partition/DB uncertain commit.

**Giới hạn forensic:** SHA-256 ở đây trên **raw body**, nên hai JSON khác whitespace nhưng cùng meaning sẽ được phân loại collision. Đây là lựa chọn cố ý của lab để phát hiện publish cùng event ID nhưng không cùng nội dung bytes. Production có thể dùng canonical payload/hash hợp đồng, không chỉ so sánh chuỗi raw nếu format JSON có biến đổi hợp lệ.

### 12.3 Inspect work/quarantine, review metadata và command line

```java
    private static void inspect(Channel channel)
            throws Exception {

        for (String queue : new String[] {
                WORK, QUARANTINE
        }) {
            AMQP.Queue.DeclareOk info =
                    channel.queueDeclarePassive(queue);

            System.out.printf(
                    "%s: Ready=%d, Consumers=%d%n",
                    queue,
                    info.getMessageCount(),
                    info.getConsumerCount());
        }

        try (java.sql.Connection db =
                     DriverManager.getConnection(
                             JDBC_URL, "sa", "");
             java.sql.Statement st =
                     db.createStatement()) {

            for (String table : new String[] {
                    "processed_events", "business_jobs"
            }) {
                try (ResultSet rs = st.executeQuery(
                        "SELECT COUNT(*) FROM " + table)) {
                    rs.next();
                    System.out.println(
                            table + " rows=" + rs.getInt(1));
                }
            }

            try (ResultSet rs = st.executeQuery("""
                    SELECT event_id, job_id
                    FROM business_jobs ORDER BY event_id
                    """)) {

                while (rs.next()) {
                    System.out.println(
                            "COMMITTED eventId=" + rs.getString(1)
                            + " jobId=" + rs.getString(2));
                }
            }
        }

        System.out.println(
                "Ready != Total; use UI/CLI for Unacked.");
    }

    private static void reviewOneQuarantine(
            Channel channel) throws Exception {

        // KHÔNG tự động ACK. Lệnh này chỉ để inspect lab.
        GetResponse msg = channel.basicGet(
                QUARANTINE, false);

        if (msg == null) {
            System.out.println(
                    "Quarantine has no Ready message");
            return;
        }

        long tag = msg.getEnvelope().getDeliveryTag();

        try {
            System.out.println(
                    "QUARANTINE messageId="
                    + msg.getProps().getMessageId());
            System.out.println(
                    "redelivered="
                    + msg.getEnvelope().isRedeliver());

            // Chỉ lab mới in body giả lập.
            System.out.println("Synthetic body="
                    + new String(
                        msg.getBody(),
                        StandardCharsets.UTF_8));

            Map<String, Object> h =
                    msg.getProps().getHeaders();

            if (h != null) {
                System.out.println(
                        "x-death=" + h.get("x-death"));
                System.out.println(
                        "first-death-queue="
                        + h.get("x-first-death-queue"));
                System.out.println(
                        "first-death-reason="
                        + h.get("x-first-death-reason"));
                System.out.println(
                        "last-death-reason="
                        + h.get("x-last-death-reason"));
            }

        } finally {
            // NACK requeue=true giữ message trong quarantine.
            // Không hoàn toàn là peek: delivery state thay đổi.
            channel.basicNack(tag, false, true);
        }
    }

    private static void usage() {
        System.out.println("""
            Usage:
              PoisonQuarantineLab setup
              PoisonQuarantineLab publish valid <eventId> <jobId>
              PoisonQuarantineLab publish malformed <eventId> <jobId>
              PoisonQuarantineLab publish unsupported <eventId> <jobId>
              PoisonQuarantineLab receive-one
              PoisonQuarantineLab inspect
              PoisonQuarantineLab review-quarantine

            Transient failure simulation:
              LAB_SIMULATE_DB_DOWN=true + receive-one
              (then unset variable and call receive-one again)
            """);
    }

    public static void main(String[] args)
            throws Exception {

        if (args.length < 1 || args.length > 4) {
            usage();
            return;
        }

        String mode = args[0];

        if ((mode.equals("publish") && args.length != 4)
                || (!mode.equals("publish")
                    && args.length != 1)) {
            usage();
            return;
        }

        try (Connection broker =
                     factory().newConnection();
             Channel channel =
                     broker.createChannel()) {

            switch (mode) {
                case "setup" -> setup(channel);

                case "publish" -> publish(
                        broker, args[1], args[2], args[3]);

                case "receive-one" -> receiveOnce(channel);

                case "inspect" -> inspect(channel);

                case "review-quarantine" ->
                        reviewOneQuarantine(channel);

                default -> usage();
            }
        }
    }
}
```

### 12.4 Điều code lab CHƯA bảo đảm

- **Không có retry scheduler/budget production**: `receive-one` chỉ xử lý một delivery. `NACK requeue=true` chỉ để quan sát tác động, không phải chính sách cho outage kéo dài.
- **Không có automatic quarantine repair**: consumer lỗi permanent dùng broker DLX, còn operator cần sửa root cause và quyết định redrive.
- **Không có SQL connection pool/HA**: H2 local file giữ trạng thái qua các process, không thay thế PostgreSQL/cluster DB trong production.
- **Không có exactly-once toàn hệ thống**: publisher confirms, broker DLX transfer, DB commit và consumer ACK là những bước độc lập.
- **Không đảm bảo duplicate payload bytes luôn giống**: hash raw bytes phù hợp lab, production cần business contract/canonicalization và content-signature strategy.
- **Không lưu error stack trace vào message header** để tránh payload tăng đột biến và lộ dữ liệu. Log chỉ error code, event ID và trạng thái cần thiết.
- **Không có cơ chế quản trị DLQ**: `review-quarantine` trả message về queue thay vì xóa; tác nghiệp thực cần UI/forensic pipeline/approval.

## 13. Chạy lab từng bước và đối chiếu bằng chứng

### 13.1 Cấu hình môi trường

Mặc định Java code dùng `127.0.0.1:5672`, vhost `/`, `guest/guest`. RabbitMQ user `guest` thông thường chỉ được đăng nhập từ loopback. Với user test riêng:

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

Không ghi credentials vào `pom.xml` hoặc Git. Nếu có TLS/quản lý credentials, thêm cấu hình TLS phù hợp với RabbitMQ server, không copy ví dụ cleartext tới production.

### 13.2 Setup

Từ thư mục chứa `pom.xml`:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.PoisonQuarantineLab \
  -Dexec.args=setup

mvn -q compile exec:java \
  -Dexec.mainClass=demo.PoisonQuarantineLab \
  -Dexec.args=inspect
```

Kỳ vọng lần đầu, không có backlog:

```text
Topology and persistent H2 schema ready.
lab.poison.007.work.q: Ready=0, Consumers=0
lab.poison.007.quarantine.q: Ready=0, Consumers=0
processed_events rows=0
business_jobs rows=0
```

Nếu queue đã tồn tại với arguments khác, broker có thể đóng channel do `406 PRECONDITION_FAILED`; **không xóa queue đang có dữ liệu của người khác**. Chọn vhost test mới hoặc rename prefix trong một bản lab riêng. Nếu đã chạy trước đó, H2 có thể có records cũ; đọc theo **event ID và số tăng thêm**, không đòi tất cả về 0.

### 13.3 Kịch bản A — message JSON hỏng bị cách ly

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.PoisonQuarantineLab \
  -Dexec.args="publish malformed evt-poison-001 ignored-job"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.PoisonQuarantineLab \
  -Dexec.args=receive-one

mvn -q compile exec:java \
  -Dexec.mainClass=demo.PoisonQuarantineLab \
  -Dexec.args=inspect
```

Ví dụ logs:

```text
PUBLISH CONFIRMED kind=malformed eventId=evt-poison-001
RECEIVED messageId=evt-poison-001 redelivered=false
QUARANTINE messageId=evt-poison-001 errorCode=INVALID_JSON
lab.poison.007.work.q: Ready=0
lab.poison.007.quarantine.q: Ready=1
processed_events rows=0
business_jobs rows=0
```

**Nghiệm thu:** message hỏng không đi vào H2; work queue có thể nhận tiếp message mới; quarantine giữ message cho điều tra. Đừng dựa duy nhất vào số Ready nếu có consumer khác.

### 13.4 Kịch bản B — JSON parse được nhưng schema không hỗ trợ

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.PoisonQuarantineLab \
  -Dexec.args="publish unsupported evt-schema-001 job-unknown"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.PoisonQuarantineLab \
  -Dexec.args=receive-one
```

Kỳ vọng error code `UNSUPPORTED_SCHEMA`. Quarantine có **thêm một** message; `x-death.reason` kỹ thuật vẫn là `rejected`, không phải `UNSUPPORTED_SCHEMA` — muốn tìm root cause này phải xem app log/incident metadata theo event ID.

### 13.5 Kịch bản C — message hợp lệ được commit rồi ACK

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.PoisonQuarantineLab \
  -Dexec.args="publish valid evt-good-001 job-001"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.PoisonQuarantineLab \
  -Dexec.args=receive-one

mvn -q compile exec:java \
  -Dexec.mainClass=demo.PoisonQuarantineLab \
  -Dexec.args=inspect
```

Kỳ vọng:

```text
RECEIVED messageId=evt-good-001 redelivered=false
DB COMMIT/dedupe complete. new job created=true
ACK after DB commit/dedupe

processed_events rows=1
business_jobs rows=1
COMMITTED eventId=evt-good-001 jobId=job-001
```

Đây là ví dụ trong môi trường không có records cũ. Nếu đã chạy các event khác, H2 rows tổng có thể cao hơn; chỉ cần xác nhận `evt-good-001` tạo **một** job.

### 13.6 Kịch bản D — cùng event ID/payload không tạo business job trùng

Lặp publish **giống hệt** event hợp lệ:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.PoisonQuarantineLab \
  -Dexec.args="publish valid evt-good-001 job-001"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.PoisonQuarantineLab \
  -Dexec.args=receive-one
```

Kỳ vọng:

```text
DB COMMIT/dedupe complete. new job created=false
ACK after DB commit/dedupe
```

H2 không tạo business job thứ hai. **Không coi đây là một poison message:** cùng event ID và cùng nội dung đã commit là duplicate hợp lệ, chỉ cần ACK sau khi đối chiếu.

### 13.7 Kịch bản E — cùng event ID nhưng payload khác phải điều tra

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.PoisonQuarantineLab \
  -Dexec.args="publish valid evt-good-001 job-CONFLICT"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.PoisonQuarantineLab \
  -Dexec.args=receive-one
```

Kỳ vọng:

```text
QUARANTINE messageId=evt-good-001 errorCode=EVENT_ID_COLLISION
```

Job gốc `job-001` vẫn giữ nguyên, không tạo job mới. Đây là lỗi **integrity** cần điều tra producer/event ID contract; **không** redrive tự động ngay.

### 13.8 Kịch bản F — DB tạm thời lỗi, NACK một lần, sau đó phục hồi

Publish message hợp lệ mới:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.PoisonQuarantineLab \
  -Dexec.args="publish valid evt-temp-001 job-temp-001"
```

**Bash:** mô phỏng outage chỉ cho một lần receive:

```bash
LAB_SIMULATE_DB_DOWN=true \
  mvn -q compile exec:java \
  -Dexec.mainClass=demo.PoisonQuarantineLab \
  -Dexec.args=receive-one
```

**PowerShell:**

```powershell
$env:LAB_SIMULATE_DB_DOWN = "true"

mvn -q compile exec:java "-Dexec.mainClass=demo.PoisonQuarantineLab" "-Dexec.args=receive-one"

Remove-Item Env:LAB_SIMULATE_DB_DOWN
```

Kỳ vọng lần đầu:

```text
TRANSIENT messageId=evt-temp-001 sqlState=08006
Requeued ONE time; use delayed retry with budget in production.
```

Khi không còn biến `LAB_SIMULATE_DB_DOWN`, chạy lại:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.PoisonQuarantineLab \
  -Dexec.args=receive-one
```

Kỳ vọng lần sau `new job created=true` và ACK. Lỗi giả lập không phải poison, không đi quarantine. **Không viết loop tự động** gọi `receive-one` liên tục khi DB vẫn down; đây là phần lab giúp nhận ra vì sao retry policy cần delay/budget.

### 13.9 Review quarantine và xem `x-death`

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.PoisonQuarantineLab \
  -Dexec.args=review-quarantine
```

Ví dụ:

```text
QUARANTINE messageId=evt-poison-001
redelivered=false
Synthetic body={"eventId":
x-death=[{reason=rejected, queue=lab.poison.007.work.q, count=1, ...}]
first-death-queue=lab.poison.007.work.q
first-death-reason=rejected
last-death-reason=rejected
```

**Quan trọng:** chương trình lấy delivery từ quarantine với `autoAck=false`, in dữ liệu giả lập rồi `basicNack(tag,false,true)` để đưa lại vào quarantine. Đây **không phải peek không tác dụng phụ**: `redelivered`/vị trí queue có thể thay đổi, và nếu queue type là quorum, delivery counters có semantics riêng. Với DLQ production, ưu tiên công cụ forensic có quyền/read-only audit hợp lý thay vì lặp `basicGet`.

### 13.10 PowerShell commands không có Bash line continuation

```powershell
mvn -q compile exec:java "-Dexec.mainClass=demo.PoisonQuarantineLab" "-Dexec.args=setup"

mvn -q compile exec:java "-Dexec.mainClass=demo.PoisonQuarantineLab" "-Dexec.args=publish malformed evt-poison-001 ignored-job"

mvn -q compile exec:java "-Dexec.mainClass=demo.PoisonQuarantineLab" "-Dexec.args=receive-one"

mvn -q compile exec:java "-Dexec.mainClass=demo.PoisonQuarantineLab" "-Dexec.args=publish unsupported evt-schema-001 job-unknown"

mvn -q compile exec:java "-Dexec.mainClass=demo.PoisonQuarantineLab" "-Dexec.args=receive-one"

mvn -q compile exec:java "-Dexec.mainClass=demo.PoisonQuarantineLab" "-Dexec.args=publish valid evt-good-001 job-001"

mvn -q compile exec:java "-Dexec.mainClass=demo.PoisonQuarantineLab" "-Dexec.args=receive-one"

mvn -q compile exec:java "-Dexec.mainClass=demo.PoisonQuarantineLab" "-Dexec.args=inspect"

mvn -q compile exec:java "-Dexec.mainClass=demo.PoisonQuarantineLab" "-Dexec.args=review-quarantine"
```

Nếu message còn backlog từ lần chạy trước, thứ tự `receive-one` sẽ phụ thuộc queue Ready hiện tại; không suy ngay code sai. Giải pháp an toàn là dùng vhost/queue tên lab mới hoặc xử lý tuần tự các message lab đã có **với sự cho phép của người sở hữu dữ liệu**.

### 13.11 Bảng nghiệm thu một vòng sạch

| Kịch bản | H2 business job mới | Quarantine thêm | Source action | Nguyên nhân |
|---|---:|---:|---|---|
| Malformed JSON | 0 | +1 | REJECT(false) | `INVALID_JSON` |
| Schema 99 | 0 | +1 | REJECT(false) | `UNSUPPORTED_SCHEMA` |
| Valid event lần đầu | +1 | 0 | COMMIT → ACK | Thành công |
| Same ID + same body | **0 thêm** | 0 | Dedupe → ACK | Duplicate hợp lệ |
| Same ID + different body | 0 | +1 | REJECT(false) | `EVENT_ID_COLLISION` |
| Simulated DB down (lần đầu) | 0 | 0 | NACK(true) một lần | Transient |
| Retry sau khi DB phục hồi | +1 | 0 | COMMIT → ACK | Phục hồi |
| Review quarantine | 0 | 0 | NACK(true) trên DLQ | Không phải xóa bản điều tra |

Đây là **thay đổi tăng thêm theo event ID** cho từng scenario, không phải tổng cộng cứng nếu đã chạy những lần trước. Không nhầm `x-death.reason=rejected` của message JSON lỗi với error code app `INVALID_JSON`: broker chỉ biết consumer reject, không tự parse payload.

## 14. Spring AMQP: phân loại lỗi, bounded retry và quarantine

Spring AMQP cho phép xử lý message qua `@RabbitListener` và listener container. **Không mặc định** việc ném exception sẽ đưa message vào DLQ: `defaultRequeueRejected` mặc định là `true` trong nhiều listener container configurations, có thể requeue mãi nếu không có recovery policy.

### 14.1 Cách 1: exception vĩnh viễn → reject không requeue

Với `AcknowledgeMode.AUTO`, container ACK sau khi listener thành công (theo cấu hình) và reject/NACK khi listener ném exception. Spring có exception chuyên dụng `AmqpRejectAndDontRequeueException` để yêu cầu **không requeue**:

```java
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class PoisonListener {

    private final EventValidator validator;
    private final TransactionalJobService jobs;

    public PoisonListener(
            EventValidator validator,
            TransactionalJobService jobs) {

        this.validator = validator;
        this.jobs = jobs;
    }

    @RabbitListener(
            queues = "lab.poison.007.spring.work.q",
            containerFactory = "poisonListenerFactory")
    public void onMessage(byte[] body) {

        final Event event;

        try {
            event = validator.validate(body);
        } catch (InvalidPayloadException permanent) {
            throw new AmqpRejectAndDontRequeueException(
                    "INVALID_PAYLOAD", permanent);
        }

        // jobs là bean RIÊNG dùng @Transactional proxy.
        // Transaction COMMIT trước khi method return.
        jobs.commitOnce(event);
    }
}
```

Ở snippet này, `EventValidator`, `InvalidPayloadException`, `Event` và `TransactionalJobService` là **types thuộc ứng dụng**, cần được định nghĩa rõ trong một project thực. `TransactionalJobService.commitOnce` phải ghi inbox và business effect cùng transaction, không tự gọi qua method khác trong cùng bean làm mất Spring transaction advice.

Nếu không có retry advice, `AmqpRejectAndDontRequeueException` giúp broker `basic.reject(requeue=false)` để source DLX route vào quarantine. Nếu **có retry advice bọc listener**, cách interceptor phân loại exception quyết định liệu exception permanent có bị retry vài lần trước khi reject; đừng mặc định exception chuyên dụng sẽ bypass mọi retry interceptor.

### 14.2 Cách 2: bounded retries rồi REJECT cuối cùng

Ví dụ listener container dùng Spring Retry interceptor có **3 attempts tối đa** (một lần gốc + các lần retry theo policy). Khi hết attempts, `RejectAndDontRequeueRecoverer` yêu cầu không requeue:

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.retry.interceptor.RetryOperationsInterceptor;

@Configuration
public class PoisonConsumerConfig {

    @Bean("boundedPoisonRetry")
    RetryOperationsInterceptor boundedPoisonRetry() {
        return RetryInterceptorBuilder.stateless()
                .maxAttempts(3)
                .backOffOptions(250, 2.0, 1000)
                .recoverer(new RejectAndDontRequeueRecoverer())
                .build();
    }

    @Bean("poisonListenerFactory")
    SimpleRabbitListenerContainerFactory poisonFactory(
            ConnectionFactory connectionFactory,
            RetryOperationsInterceptor boundedPoisonRetry) {

        SimpleRabbitListenerContainerFactory f =
                new SimpleRabbitListenerContainerFactory();

        f.setConnectionFactory(connectionFactory);
        f.setAcknowledgeMode(AcknowledgeMode.AUTO);
        f.setPrefetchCount(5);

        // Fallback: nếu listener cuối cùng thất bại,
        // không mặc định đưa message quay vòng vô tận.
        f.setDefaultRequeueRejected(false);

        // Retry ngắn, hữu hạn, trong consumer thread.
        f.setAdviceChain(boundedPoisonRetry);
        return f;
    }
}
```

**Quan trọng khi chọn Spring Retry:**

- `maxAttempts(3)` nghĩa tối đa ba lần gọi listener trong một recovery cycle của ví dụ; đây là **in-process short retry**, không phải ba lần broker redelivery có delay.
- `backOffOptions(250,2.0,1000)` là delay bằng mili-giây giữa các attempts; làm **consumer thread chờ**, nên không phù hợp outages dài hoặc hàng nghìn messages cùng fail.
- `RejectAndDontRequeueRecoverer` là đường đưa message về **broker DLX/quarantine** khi exhausted, nếu source DLX có topology hợp lệ.
- Nếu không cấu hình recoverer, default recoverer có thể **log và consume** message lỗi; cần kiểm tra framework version/config thực tế.
- Ví dụ builder ở đây retry cả exception permanent nếu không có exception classifier. Trong production phải phân loại/skip retry cho `InvalidPayloadException`, hoặc tách validation trước retry business layer và quản lý retry policy riêng.
- Với transaction đang tồn tại bên ngoài callback và cần rollback/retry theo message identity, cân nhắc **stateful retry** và yêu cầu message ID ổn định. Không tự chọn stateless cho mọi transaction context.
- Nếu dùng `AcknowledgeMode.MANUAL` thay vì AUTO, code phải **tự ACK/NACK/REJECT từng delivery**; recoverer/container behavior cần kiểm thử riêng, không giả định nó tự settle như AUTO.

### 14.3 `RepublishMessageRecoverer` không giống broker DLX

Spring AMQP có `RepublishMessageRecoverer` để **publisher ứng dụng gửi một bản sao** sang error exchange sau khi retry exhausted. Nó có thể thêm error/original routing metadata. Nhưng:

- Broker không nhất thiết tạo `x-death` cho message được **ứng dụng republish** như với broker dead-letter.
- Sau khi recoverer xử lý thành công, container thường **ACK delivery nguồn**, không tạo broker reject(false) như path DLX.
- Nếu error publish thất bại hoặc confirm outcome UNKNOWN, có thể có nguy cơ mất/trùng nếu không thiết kế thích hợp.
- Khi yêu cầu confirm, xem `RepublishMessageRecovererWithConfirms` và correlated publisher confirms/returns theo Spring AMQP version.
- Không tự chép stack trace/secret vào headers lớn; trace có thể chứa PII, body và làm vượt frame limit.

Chọn **broker DLX** nếu muốn tận dụng `x-death` và routing server-side; chọn **application republish** khi cần enrich incident metadata hay chuyển exchange có logic riêng và đã xử lý publish confirms/ACK một cách an toàn.

### 14.4 Spring topology cho source và quarantine

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class PoisonTopologyConfig {

    static final String DLX =
            "lab.poison.007.spring.quarantine.dlx";
    static final String DLQ =
            "lab.poison.007.spring.quarantine.q";
    static final String WORK =
            "lab.poison.007.spring.work.q";

    @Bean
    DirectExchange springQuarantineDlx() {
        return new DirectExchange(DLX, true, false);
    }

    @Bean
    Queue springQuarantineQueue() {
        return QueueBuilder.durable(DLQ).build();
    }

    @Bean
    Binding quarantineBinding(
            Queue springQuarantineQueue,
            DirectExchange springQuarantineDlx) {

        return BindingBuilder
                .bind(springQuarantineQueue)
                .to(springQuarantineDlx)
                .with("quarantine");
    }

    @Bean
    Queue springWorkQueue() {
        return QueueBuilder.durable(WORK)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey("quarantine")
                .build();
    }
}
```

RabbitAdmin/AmqpAdmin có thể khai báo các beans khi app được cấu hình để auto-declare và có quyền phù hợp. Không deploy đồng thời ứng dụng khác declare queue cùng tên với attributes khác nhau; có thể gây `406 PRECONDITION_FAILED`. Với production, ưu tiên DLX qua **RabbitMQ policies** để thay đổi động, tránh hardcoded x-arguments gây khó migration.

## 15. Quan sát poison/quarantine: UI, CLI, HTTP API

### 15.1 Management UI

Trong RabbitMQ Management UI (thường `http://127.0.0.1:15672`), chọn **Queues and Streams**, đúng vhost, mở `lab.poison.007.work.q` và `lab.poison.007.quarantine.q`.

| Cần xem | Ý nghĩa |
|---|---|
| Queue type | Classic hay quorum; delivery-limit/poison counting phụ thuộc version. |
| Source arguments/policy | Có `dead-letter-exchange`, `dead-letter-routing-key` hợp lệ không? |
| Ready / Unacked / Total | Backlog nguồn, delivery in-flight và quarantine backlog. |
| Publish / deliver / ack / redeliver rates | Phát hiện hot-loop và consumer throughput suy giảm. |
| Quarantine Ready / oldest age | Tốc độ phát sinh poison và thời gian chưa xử lý. |
| DLX exchange bindings | Direct key `quarantine` route đúng DLQ? |
| Quorum delivery limit | Giới hạn failure attempts và dead-letter policy. |
| Quorum delayed retries (4.3+) | Delayed message count/backoff state và consumer effects. |

**Không nhầm `quarantine Ready=0` với “không có poison”**: DLQ consumer có thể đã lấy message vào Unacked, operator đã ACK, message bị TTL/limit hoặc routing thất bại.

### 15.2 CLI trên broker/vhost test

```bash
rabbitmqctl version

rabbitmqctl list_queues -p / \
  name type arguments policy messages_ready \
  messages_unacknowledged messages consumers

rabbitmqctl list_exchanges -p / name type durable

rabbitmqctl list_bindings -p / \
  source_name destination_name routing_key

rabbitmqctl list_policies -p /
rabbitmqctl list_operator_policies -p /
```

Các fields CLI có thể khác giữa phiên bản. Nếu broker chạy trong Docker container tên `rabbitmq-lab`:

```bash
docker exec rabbitmq-lab rabbitmqctl list_queues -p / \
  name type messages_ready messages_unacknowledged messages
```

**Consumers=0** là bình thường khi code lab dùng `basicGet` từng lần; API này không tạo một `basic.consume` subscription lâu dài.

### 15.3 Management HTTP API

Vhost `/` phải URL-encode thành `%2F`:

```bash
curl --user lab-admin \
  "http://127.0.0.1:15672/api/queues/%2F/lab.poison.007.work.q"

curl --user lab-admin \
  "http://127.0.0.1:15672/api/queues/%2F/lab.poison.007.quarantine.q"

curl --user lab-admin \
  "http://127.0.0.1:15672/api/policies/%2F"
```

Ví dụ response **rút gọn, không phải snapshot thực**:

```json
{
  "name": "lab.poison.007.quarantine.q",
  "vhost": "/",
  "type": "classic",
  "messages_ready": 2,
  "messages_unacknowledged": 0,
  "messages": 2,
  "consumers": 0
}
```

Để kiểm tra message headers, sử dụng consumer `review-quarantine` trong **lab riêng**, hoặc công cụ quan sát do đơn vị vận hành cho phép. Management API `/api/queues/.../get` là **GET message operation** dù HTTP method là POST; nó có thể requeue/ACK/xóa hoặc thay đổi delivery state theo tham số và **không phải truy vấn read-only**. Đừng gọi nó tùy tiện để “peek” DLQ production.

### 15.4 Bốn lớp bằng chứng

1. **Producer**: event ID, schema version, publish confirm ACK/NACK/UNKNOWN, routing key.
2. **Consumer**: error code, exception class (không tiết lộ PII), transaction outcome, ACK/NACK/REJECT, redelivered flag.
3. **Broker**: source queue Ready/Unacked, DLX/target binding, `x-death`, quorum `delivery-count/acquired-count` và version.
4. **Business/incident**: inbox/business record, remediation owner, correction version, redrive approval và SLA.

**RabbitMQ không biết root cause Java exception**: `x-death.reason=rejected` chỉ nói consumer từ chối, không nói vì schema 99, DB invalid hay một rule nghiệp vụ.

## 16. Các chỉ số và cảnh báo vận hành

| Metric khuyến nghị | Phát hiện |
|---|---|
| `quarantine_ready_total` / `quarantine_unacked_total` | Tồn đọng chưa được xử lý ở DLQ. |
| `quarantine_oldest_age_seconds` | Message cách ly lâu hơn incident SLA. |
| `poison_classification_total{error_code}` | Tăng lỗi JSON/schema/collision theo loại. |
| `source_redelivery_rate` | Requeue hot loop hoặc consumer crash. |
| `consumer_permanent_reject_total` | Tỷ lệ message có lỗi vĩnh viễn. |
| `consumer_transient_retry_total` | DB/API outages và retry budget. |
| `consumer_retry_budget_exhausted_total` | Lỗi không phục hồi trong ngân sách. |
| `quorum_delivery_limit_deadletter_total` | Broker tự dead-letter khi vượt limit. |
| `quarantine_redrive_attempt_total` | Khối lượng replay đang kiểm soát. |
| `quarantine_redrive_unknown_total` | Publish redrive outcome UNKNOWN cần đối soát. |
| `consumer_duplicate_suppressed_total` | Duplicate hợp lệ được inbox dedupe. |
| `consumer_event_id_collision_total` | Integrity issue cần điều tra nghiêm túc. |
| `source_oldest_ready_age_seconds` | Tắc nghẽn nguồn chưa gây poison DLQ. |
| `dlx_transfer_error_total` / broker logs | Missing DLX, unroutable, target reject/unavailable. |
| `dlq_bytes` / node disk alarms | Quarantine retention/capacity risk. |

Các tên metric trên là **gợi ý naming ở exporter/ứng dụng**, không khẳng định RabbitMQ xuất sẵn tất cả series. Tránh label event ID/trace ID có cardinality cao; dùng structured logs/traces với retention và quyền truy cập thích hợp.

### 16.1 Ví dụ ngưỡng alert

- **Khẩn cấp:** bất kỳ `EVENT_ID_COLLISION` hoặc message kiểu security-critical bị quarantine.
- **Cảnh báo:** `quarantine_ready_total` tăng liên tục 15 phút hoặc `poison_rate` vượt baseline.
- **SLA:** `quarantine_oldest_age_seconds` lớn hơn thời hạn xử lý của team sở hữu message.
- **Nguồn:** redelivery rate tăng mạnh, consumer ACK rate giảm, DB error tăng đồng thời.
- **Quorum:** số message `delivery_limit` tăng sau rollout/restart, đặc biệt khi prefetch cao.

Ngưỡng/tần suất phải theo workload và business SLO thật. Đừng dùng số lượng DLQ tuyệt đối làm tín hiệu duy nhất: 1 message payment lỗi integrity có thể nghiêm trọng hơn 100 telemetry samples có thể bỏ.

## 17. Runbook điều tra một poison message

### 17.1 Nhận diện và khoanh vùng

1. **Xác minh vhost/source/queue type**; chụp Ready/Unacked/Total, dead-letter rates và DLQ backlog.
2. Kiểm tra recent deploys, schema changes, producer/consumer versions, database migrations và broker upgrades.
3. Tách lỗi **message-specific** khỏi lỗi diện rộng: nếu 90% valid messages cũng thất bại do DB down, đó không phải 90% poison.
4. Ghi event ID, error code, first/last seen, retry counters có semantics rõ và message age.
5. Đảm bảo DLQ còn capacity, đúng routing/binding, không có auto consumer đang xóa evidence.

### 17.2 Thu thập forensic không phá chứng cứ

- Ưu tiên logs/trace, Management queue metadata và sanitized incident records.
- Nếu cần xem raw body, dùng quyền riêng, môi trường cô lập, masking; tránh in token/PII ra terminal chung.
- Ghi SHA-256/hash để đối chiếu payload; không xem hash là mã hóa dữ liệu.
- Kiểm tra `x-death.reason`: `rejected` thường do consumer quyết định; `expired`, `maxlen`, `delivery_limit` có thể là vấn đề cấu hình/tải.
- Với quorum 4.3, đối chiếu `x-acquired-count` và `x-delivery-count`; đừng kết luận `basicNack(requeue=true)` đã tiêu hao delivery limit.
- **Không** gọi `basicGet(queue,true)` để “xem thử” vì autoAck làm mất message khỏi quarantine.

### 17.3 Phân loại và sửa nguyên nhân gốc

| Kết luận | Hành động trước khi redrive |
|---|---|
| Schema mismatch | Nâng consumer, sửa producer/backward compatibility, contract test. |
| JSON malformed | Sửa serialization/encoding, cân nhắc tạo event corrected có audit. |
| Event ID collision | Điều tra producer identity/idempotency, không ghi đè job cũ. |
| DB deadlock | Cải thiện transaction/isolation/lock order, bounded retry. |
| Downstream outage | Khôi phục capacity, rate limit, backoff và circuit breaker. |
| Unknown external outcome | Reconcile provider status/idempotency key, tránh side effect lặp. |
| Delivery limit sau restart | Đối chiếu consumers prefetch và channel shutdown, không mặc định payload sai. |
| DLX missing/binding sai | Sửa topology và alert trước, đánh giá thông điệp đã mất do at-most-once. |

### 17.4 Kết thúc incident

Chốt incident record với cause, số lượng ảnh hưởng, backlog DLQ còn lại, quyết định **redrive/discard/retain**, người phê duyệt, version xử lý và bằng chứng consumer commit/dedupe. Có thể phải tạo task bồi hoàn nếu message đã bị mất mà không thể replay từ publisher outbox/source of truth.

**Không tự động “xử lý thành công” mọi poison bằng ACK trong work consumer.** Việc quyết định bỏ một event phải có domain owner và audit, đặc biệt với thanh toán, kho, kiểm toán, thông báo pháp lý.

## 18. Redrive an toàn: chuyển từ quarantine về nguồn

Một quy trình replay phổ biến:

```mermaid
flowchart LR
    Q[("Quarantine DLQ")] --> R["Redrive worker\napproval + budget"]
    R --> P["Publish corrected/original event\npublisher confirms + mandatory"]
    P --> W[("Work queue")]
    P -->|"Confirmed và route hợp lệ"| A["ACK DLQ delivery"]
    P -->|"NACK/timeout/UNKNOWN"| U["Giữ DLQ hoặc durable unknown state\nđối soát rồi retry"]
    W --> C["Idempotent consumer"]
```

### 18.1 Các bước bắt buộc

1. Phải biết **vì sao message lỗi**; nếu code/schema chưa sửa, redrive ngay chỉ tạo vòng poison mới.
2. Phân biệt **phát lại nguyên event** với **sửa đổi payload**. Nếu thay đổi meaning, đừng lén giữ event ID cũ trong khi hệ thống dedupe theo raw hash; phải có contract rõ cho corrected event ID/version và link tới incident cũ.
3. Kiểm tra event đã được business DB xử lý chưa; inbox unique constraint bảo vệ side effects khi retry.
4. Gửi vào đúng exchange/routing key/queue mới, có producer confirms + mandatory returns.
5. **Chỉ ACK delivery ở DLQ sau khi publish/redrive đã được bàn giao bền vững**; timeout là outcome UNKNOWN, không tự cho rằng không publish được.
6. Nếu confirm thất lạc dù source nhận message, redrive lần sau có thể tạo duplicate; consumer phải idempotent.
7. Giới hạn redrive rate, concurrency, retry budget và theo dõi downstream capacity.
8. Ghi audit operator, ticket, original message ID, new/corrected event ID nếu có, thời gian, kết quả và số pending.

### 18.2 Sai lầm thường gặp

```java
// SAI: xóa delivery ở DLQ trước khi biết source đã nhận.
channel.basicAck(dlqTag, false);
publisher.basicPublish(
        "", "work.queue", props, body);
```

Nếu publish thất bại sau ACK DLQ, message đã mất khỏi quarantine. Hãy đảo thứ tự có kiểm soát và xử lý confirmed/unknown outcomes. Tuy nhiên **publish trước rồi ACK DLQ cũng không tạo atomic transaction** giữa hai bước; dedupe ở consumer vẫn bắt buộc.

### 18.3 Không republish giả mạo `x-death`

`x-death` là metadata do broker quản lý khi dead-letter; RabbitMQ phiên bản mới hạn chế/không chấp nhận các `x-*` headers từ client theo semantics bảo vệ. Khi redrive, đừng copy header bảng lịch sử broker như một retry budget đáng tin cậy hoặc chỉnh sửa count bằng tay. Sử dụng **application retry metadata** và audit record riêng, bảo đảm không lộ thông tin nhạy cảm từ exception stack trace.

### 18.4 Khi KHÔNG nên redrive

- Message đã quá deadline nghiệp vụ và replay sẽ gây tác động sai (ví dụ coupon hết hiệu lực, giao dịch đã được hoàn tiền).
- Payload độc hại/PII vi phạm retention/security policy.
- Consumer chưa nâng version để hiểu schema.
- Hệ thống downstream vẫn quá tải hoặc outage.
- Event ID collision/unknown outcome chưa được reconcile.
- Không có business owner phê duyệt cho hành động có thể tạo side effect.

Redrive không phải mục tiêu cuối cùng; mục tiêu là **đưa hệ thống về trạng thái đúng** và có bằng chứng tác vụ đã được hoàn tất/bồi hoàn hoặc được bỏ theo quyết định có căn cứ.

## 19. Chẩn đoán các tình huống khó

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý đúng |
|---|---|---|
| Một message bị delivery liên tục nhiều lần/giây | `basicNack(requeue=true)` ngay lập tức, không backoff. | Phân loại lỗi; tạm dừng tiêu thụ khi outage; delayed retry/budget. |
| Quarantine tăng mạnh sau khi deploy | Schema/version/validator không tương thích, producer rollout lỗi. | So sánh producer/consumer versions, contract tests, incident remediation. |
| Quarantine Ready không tăng dù consumer reject | Missing DLX/binding, source policy không hiệu lực, target bị consume. | Kiểm tra source args/policy, exchange/binding, DLQ Ready+Unacked. |
| `x-death.reason=expired` nhưng ai cũng gọi poison | Message TTL hết hạn, không phải parse error. | Kiểm tra TTL/queue age và business deadline. |
| `x-death.reason=maxlen` | Queue length overflow, không tự nói consumer sai. | Capacity/overflow policy, ingress throttle, confirm results. |
| Quorum 4.0–4.2 message đến DLQ sau nhiều `basicNack(true)` | Requeues có thể tăng delivery-count theo semantics cũ. | Đối chiếu broker version/delivery-limit. |
| Quorum 4.3 poison không bao giờ đạt `delivery-limit` khi `basicNack(true)` | NACK return không đánh dấu failure trong 4.3. | Chọn `basicReject(true)` nếu muốn broker đếm failure, hoặc reject(false) nếu đã xác định permanent; thêm budget ở ứng dụng. |
| Quorum 4.3 `x-acquired-count` cao, `x-delivery-count` thấp | Nhiều acquisitions/returns không được tính failed delivery. | Không suy message không từng được gán; kiểm tra outcome policy. |
| Delivery-limit xuất hiện ngay sau consumers crash nhiều lần | Các delivery Unacked có thể bị requeue/đếm như nhóm; chưa chắc mọi message poison. | Xem prefetch và shutdown/failover logs trước khi phân loại. |
| Một event ID có hai message quarantine | Producer retry/republish or source dead-letter duplicates. | Đối chiếu payload hash, x-death, event ID và broker confirms. |
| Event ID đã commit nhưng consumer tiếp tục xử lý lại | Không có inbox/unique key hoặc ACK thất lạc. | Atomic unique marker+business transaction; ACK sau dedupe. |
| Job đã tạo rồi message bị quarantine là poison | Logic catch-all bắt exception sau DB commit rồi reject. | Xác minh DB outcome trước khi reject; xử lý COMMIT→ACK window đúng. |
| Quarantine có message malformed nhưng không có error code | Broker `x-death` chỉ ghi technical reason, ứng dụng không log mã lỗi. | Structured logs/incident records với sanitized error code. |
| Mọi message hợp lệ bị reject sau DB outage | Retry budget/circuit breaker không phân biệt outage với permanent. | Chặn nguồn, backoff, recovery; không làm DLQ thành bãi rác cho outage. |
| `basicAck`/`basicReject` gây channel close `406` | ACK sai delivery tag/channel, double settlement. | Settlement trên đúng channel/tag, `multiple=false` cho từng message. |
| Đọc DLQ bằng basicGet rồi không thấy lại | Có thể đã dùng `autoAck=true` hoặc xử lý ACK nhầm. | Forensic read có chính sách, không dùng autoAck, audit tác động. |
| Spring listener ném exception rồi quay vòng mãi | `defaultRequeueRejected=true` hoặc thiếu retry recoverer. | Dùng classification, bounded retry và reject-without-requeue. |
| Spring retry xong mà broker DLQ không có message | Recoverer **log-and-discard** hoặc `RepublishMessageRecoverer` ACK nguồn và gửi app error exchange, không broker DLX. | Kiểm tra recoverer, error exchange/target, confirms và behavior sau exhaustion. |
| DLQ giữ message vô hạn, disk alarm | Không có retention/ownership/capacity/oldest-age alert. | Retention policy, triage SLA, audit quyết định và capacity. |
| Quorum source pending dead letters tăng | At-least-once DLX target chưa confirm, target đầy/mất quorum. | Khôi phục target và bindings; không đổi strategy bỏ pending. |
| Quarantine có PII/credentials | Logging/body retention vượt mục tiêu bảo mật. | Redaction, access control, TLS, retention và incident data handling. |
| Redrive làm double-charge/double-email | External outcome unknown hoặc retry với operation ID mới. | Stable idempotency key, provider status query, reconciliation/saga. |
| Redrive xong event tiếp tục vào quarantine | Root cause chưa sửa hoặc corrected event cùng ID bị collision. | Dừng batch, kiểm tra schema/contract và mapping identity. |

### 19.1 Cây quyết định khi quarantine tăng đột ngột

```mermaid
flowchart TD
    A["Quarantine depth/rate tăng"] --> B{"x-death.reason?"}
    B -->|"rejected"| C{"Application error code?"}
    C -->|"INVALID_JSON / SCHEMA"| D["Producer/consumer contract\nfix + canary"]
    C -->|"DB / 503 / timeout"| E["Outage/transient\nbackoff + circuit breaker"]
    C -->|"EVENT_ID_COLLISION"| F["Integrity incident\nreconcile before redrive"]
    B -->|"delivery_limit"| G["Broker version\nprefetch + failure counters"]
    B -->|"expired"| H["TTL + backlog age\nbusiness deadline"]
    B -->|"maxlen"| I["Queue limit + overflow\ncapacity and load shedding"]
```

**Phân loại theo cả broker reason và lỗi ứng dụng.** `rejected` không nhất thiết nghĩa payload malformed; consumer có thể reject lỗi transient sau khi retry budget exhausted.

## 20. Checklist thiết kế và triển khai

### 20.1 Consumer correctness

- [ ] Có classification rõ permanent, transient, unknown; không catch-all rồi requeue mãi.
- [ ] Validate syntax/schema/required fields và giới hạn payload trước side effects.
- [ ] Message ID/event ID được gán ổn định theo contract, không dựa vào delivery tag.
- [ ] Consumer manual ACK (hoặc Spring AUTO đúng semantics) sau **transaction commit**.
- [ ] Inbox marker và business effect cùng transaction, unique constraint bảo vệ race.
- [ ] Duplicate same event ID/payload được dedupe và ACK, không tạo job trùng.
- [ ] Same ID/different payload được điều tra integrity; không ghi đè job đã commit.
- [ ] Không ACK/REJECT như poison khi database commit outcome chưa biết.
- [ ] Retry transient có **budget, backoff/jitter, timeout** và breaker/pause khi outage diện rộng.
- [ ] Không làm `basicNack(...,true)` nóng trong một vòng lặp không giới hạn.
- [ ] Sử dụng đúng channel và delivery tag cho ACK/NACK/REJECT.

### 20.2 RabbitMQ topology

- [ ] DLX **exchange** tồn tại trước khi message bị reject; DLQ target/binding hợp lệ.
- [ ] Source queue đặt `dead-letter-exchange` qua policy hoặc `x-dead-letter-*` qua args đúng.
- [ ] Chính sách regex match đúng vhost/queue, không áp `.*` lên production nhầm.
- [ ] Permission configure/read source, write DLX và quyền DLQ được cấp tối thiểu.
- [ ] Biết queue type và RabbitMQ broker version thật, không chỉ client library version.
- [ ] Quorum từ 4.0 default delivery-limit 20 được tính đến khi thiết kế quarantine.
- [ ] Với quorum 4.3, `basicNack(requeue=true)` không tiêu hao delivery-limit như 4.2; thử riêng `basicReject(true)`.
- [ ] Quorum at-least-once DLX có `overflow=reject-publish`, feature prerequisites và target capacity.
- [ ] Không đổi at-least-once → at-most-once hoặc overflow drop-head khi còn pending mà chưa đánh giá rủi ro.
- [ ] Retry/DLX không tạo vòng chuyển tiếp vô hạn giữa source/retry/quarantine.
- [ ] Quarantine có retention và bảo vệ storage, không tự động purge message chưa được duyệt.

### 20.3 Monitoring, incident và security

- [ ] Có metrics broker Ready/Unacked, redelivery, quarantine depth, oldest age và dead-letter reasons.
- [ ] Structured logs ghi event ID, error code, schema version, consumer version và commit outcome.
- [ ] Không log raw PII, tokens, passwords, toàn bộ exception stack trace vào shared logs.
- [ ] Quarantine read/replay có quyền riêng và audit.
- [ ] Quy trình lấy message để điều tra không tự động ACK/xóa bằng `basicGet(autoAck=true)`.
- [ ] Có owner xử lý incident và SLA triage cho message quan trọng.
- [ ] Redrive có approvals, publisher confirms, stable IDs, idempotency, throttling và rollback.
- [ ] Test fault injection: DB down, malformed JSON, unsupported schema, ACK lost, target DLX unavailable, broker failover.
- [ ] Test integration với queue type/version thực tế trước khi nâng broker hoặc đổi Spring retry policy.

## 21. Bài tập thực hành và tiêu chí PASS

### Bài tập A — Nhận diện poison và transient

Phân loại sáu sự kiện: JSON không hợp lệ; schema 99; DB deadlock; external timeout sau thanh toán; duplicate same ID/body đã commit; same ID/payload khác.

Hãy chọn **ACK, REJECT(false), delayed retry hay reconcile** cho mỗi trường hợp và giải thích vì sao. Viết một bảng phân loại error code/owner.

**PASS:** không coi mọi exception là poison; duplicate hợp lệ không tạo business effect thứ hai.

### Bài tập B — Cách ly hai loại poison

1. Chạy `setup`.
2. `publish malformed evt-homework-bad-001 test`.
3. `receive-one` → work Ready giảm, quarantine tăng.
4. `publish unsupported evt-homework-schema-001 job-001`.
5. `receive-one` → thêm message bị quarantine.
6. `review-quarantine` trên message giả lập, xem `x-first-death-reason`/`queue`.
7. Dùng Management UI hoặc CLI xác nhận DLX exchange/binding.

**PASS:** quarantine messages giữ nguyên event IDs, reason `rejected`, H2 không có business job từ hai event.

### Bài tập C — Không chặn consumer khi DB lỗi tạm thời

1. Publish `valid evt-homework-db-001 job-db-001`.
2. Chạy một `receive-one` với `LAB_SIMULATE_DB_DOWN=true`.
3. Kiểm tra work Ready, quarantine không tăng, H2 job chưa có.
4. Bỏ biến giả lập, chạy `receive-one` lại.
5. Chứng minh job được commit đúng một lần.

**PASS:** retry không chạy nóng và được xử lý sau khi outage hết; đề xuất policy delayed retry cho production.

### Bài tập D — Dedupe và integrity

1. Publish `valid evt-homework-ok-001 job-ok-001`, nhận một lần.
2. Publish **giống hệt**, nhận tiếp.
3. Publish cùng ID nhưng `jobId=job-DIFFERENT`, nhận tiếp.
4. So sánh `business_jobs`, `processed_events` và quarantine.
5. Trình bày vì sao không ACK như duplicate với payload conflict.

**PASS:** business job vẫn một, duplicate giống hệt ACK, collision bị quarantine.

### Bài tập E — Quorum 4.2 vs 4.3

Trên **broker lab tương ứng** (không thực hiện trên production):

1. Xác định quorum default delivery-limit từ RabbitMQ 4.0.
2. Mô tả `basicNack(tag,false,true)` được đếm thế nào ở 4.2.
3. Mô tả thay đổi ở 4.3, phân biệt `x-acquired-count`/`x-delivery-count`.
4. Chọn cách xử lý khi biết message permanent ngay.
5. Đặt policy `delivery-limit=3` và DLX trên một quorum queue **lab riêng**; thảo luận việc prefetch cao có thể làm nhiều messages cùng chạm limit sau crashes.
6. Thử delayed retry policy 4.3 chỉ nếu version hỗ trợ.

**PASS:** không tuyên bố `basicNack(true)` ở quorum 4.3 sẽ tự làm poison đi DLQ sau 20 lần.

### Bài tập F — Forensic và security

Một message quarantine có `x-death.reason=rejected`, event ID và toàn bộ user profile gồm email, access token trong body.

Hãy thiết kế:

- Quyền ai được đọc message body, ai chỉ xem metadata.
- Cách ghi sanitized error record, payload hash và retention SLA.
- Cách triage mà không in raw token ra shared logs.
- Khi nào cần security incident khác với business poison incident.
- Cách audit thao tác review/redrive và xử lý message vượt retention.

**PASS:** forensic không làm lộ secrets, không xóa evidence trước khi có quyết định hợp lệ.

### Bài tập G — Redrive không mất và không double-process

Quarantine chứa 500 event; root cause đã sửa. Viết pseudocode redrive:

1. Chọn batch nhỏ có approval.
2. Kiểm tra event chưa xử lý hoặc đã được business dedupe.
3. Publish lại tới correct route, bật confirms và mandatory returns.
4. Khi ACK publish và route hợp lệ, mới ACK DLQ delivery.
5. Khi NACK/timeout/UNKNOWN, giữ state điều tra và retry với stable event ID.
6. Rate limit theo downstream capacity; audit PASS/FAIL.

**PASS:** không ACK DLQ trước publish, không cho rằng publisher confirm timeout nghĩa chắc chắn mất message, và không hứa exactly-once qua hai hệ thống.

### Bài tập H — Incident sau broker upgrade

Sau nâng quorum 4.2 → 4.3, số message `delivery_limit` giảm mạnh nhưng redelivery tăng. Worker thường xuyên gửi `basicNack(requeue=true)` khi DB down.

Yêu cầu:

- Giải thích thay đổi `delivery-count` từ 4.3.
- Xác định vì sao poison có thể lặp lâu hơn trước.
- Chọn phương án tạm dừng consumer/circuit breaker/delayed retry/bounded budget.
- Đề xuất metrics và kiểm thử regression.
- Ghi kế hoạch rollback/forward fix khi hệ thống cần uptime.

**PASS:** giải thích đúng phiên bản, không sửa bằng cách tăng `delivery-limit` vô hạn.

### Mẫu biên bản nghiệm thu

```text
Thời điểm:
RabbitMQ version, queue type, node/vhost:
Source queue / DLX / quarantine queue:
Source DLX arguments / regular policy / operator policy:
Bindings và routing key:
Event ID / message ID / schema version:
Publisher confirm/return outcome:
Classification errorCode:
Consumer action (ACK / REJECT(false) / NACK(true)):
DB transaction outcome / inbox marker:
Ready/Unacked/Total trước:
Ready/Unacked/Total sau:
Quarantine count / oldest age:
x-death queue/reason/count:
Quorum x-delivery-count / x-acquired-count (nếu có):
Application retry count / retry budget:
Đã có payload hash / sanitized error record?:
Cần redrive? owner, approval, deadline:
Bằng chứng CLI/UI/API/logs:
PASS/FAIL và các uncertainty:
```

## 22. Tự kiểm tra kiến thức

1. Poison message là gì?
2. Vì sao database timeout không đủ để kết luận message là poison?
3. JSON parse lỗi có nên requeue nóng vô hạn không?
4. Lỗi `schemaVersion=99` có thể xử lý như thế nào?
5. Tại sao một message lỗi có thể làm chậm những message hợp lệ?
6. Quarantine queue khác retry queue thế nào?
7. DLX là exchange hay loại queue đặc biệt?
8. `basicAck(tag,false)` dẫn tới điều gì?
9. `basicReject(tag,false)` có requeue không?
10. `basicNack(tag,false,true)` có dead-letter ngay không?
11. Thứ tự `multiple` và `requeue` trong `basicNack` thế nào?
12. Vì sao consumer nên ACK sau DB commit?
13. COMMIT thành công nhưng ACK thất lạc gây rủi ro gì?
14. Inbox marker phải đặt transaction như thế nào so với business effect?
15. Delivery tag có thể dùng làm business event ID không?
16. Cùng event ID/body đã xử lý thì consumer nên làm gì?
17. Cùng event ID nhưng body khác nghĩa thì làm gì?
18. `x-death.reason=rejected` có chứng minh JSON hỏng không?
19. `x-death.reason=expired` có chứng minh poison không?
20. `x-death.count` có đếm mọi lần `basicNack(true)` không?
21. `redelivered=false` có chứng minh producer chưa từng publish event trùng không?
22. Quorum queue bắt đầu có default delivery-limit=20 từ phiên bản nào?
23. Quorum 4.2 có đếm `basicNack(requeue=true)` vào limit không?
24. Quorum 4.3 có đếm `basicNack(requeue=true)` vào failed-delivery count không?
25. Quorum 4.3 có header nào mới theo dõi số lần message được gán cho consumer?
26. `x-delivery-count` khác `x-acquired-count` ở đâu?
27. Quorum 4.3 muốn đánh dấu failure khi requeue nên cân nhắc call nào?
28. Khi đã biết message permanent, cách chuyển ngay tới quarantine là gì?
29. Nếu quorum queue vượt delivery-limit mà không có DLX, điều gì có thể xảy ra?
30. Quorum 4.3 có hỗ trợ delayed retry native không?
31. DLX default có bảo đảm transfer at-least-once không?
32. Quorum muốn at-least-once DLX thường cần `overflow` nào?
33. At-least-once DLX có thể tạo duplicate không?
34. Chỉ có DLX exchange nhưng không binding tới quarantine thì sao?
35. Vì sao `basicGet(queue,true)` nguy hiểm khi điều tra DLQ?
36. Spring `AcknowledgeMode.AUTO` có tương đương Java Client `autoAck=true` không?
37. `RejectAndDontRequeueRecoverer` và `RepublishMessageRecoverer` giống nhau hoàn toàn không?
38. Retry interceptor stateless chờ ngắn có giải quyết được outage DB 3 giờ không?
39. Vì sao không copy `x-death` thủ công để làm application retry counter?
40. Redrive cần xử lý publisher confirm timeout như thế nào?
41. Redrive có thể tạo duplicate nếu confirm thất lạc không?
42. Khi nào phải dừng redrive và điều tra lại?
43. DLQ có nên lưu payload PII lâu dài không?
44. Metric nào phát hiện poison loop, metric nào phát hiện quarantine backlog?
45. Vì sao message `delivery_limit` chưa chắc hỏng payload?
46. Một hệ thống queue trống có chứng minh toàn bộ business effects hoàn tất không?

**Đáp án gợi ý:** (1) Message liên tục làm consumer lỗi và không thể xử lý theo contract hiện tại. (2) Lỗi transient. (3) Không. (4) Quarantine, sửa compatibility/producer/consumer trước replay. (5) Chiếm consumer slots, hot redelivery. (6) Retry trì hoãn thử lại, quarantine giữ điều tra. (7) Exchange. (8) Hoàn tất delivery. (9) Không. (10) Không ngay, requeue. (11) `(tag,multiple,requeue)`. (12) Tránh mất nghiệp vụ. (13) Redelivery, cần idempotency. (14) Cùng transaction. (15) Không, tag chỉ trong channel. (16) Dedupe, ACK. (17) Integrity quarantine. (18) Không, chỉ biết consumer reject. (19) Không, TTL hết hạn. (20) Không. (21) Không. (22) 4.0. (23) Có. (24) Không. (25) `x-acquired-count`. (26) Acquired assignment vs failed deliveries. (27) `basicReject(tag,true)` theo semantics 4.3. (28) `basicReject(tag,false)` với DLX đúng. (29) Drop/loss. (30) Có, 4.3+. (31) Không mặc định. (32) `reject-publish` cùng prerequisites. (33) Có. (34) Unroutable/dead letter có thể mất. (35) AutoAck xóa delivery. (36) Không. (37) Không: broker DLX vs app republish. (38) Không phù hợp, cần async delay/pause. (39) Broker quản lý lịch sử; app dùng counter riêng. (40) UNKNOWN, reconcile/retry idempotent. (41) Có. (42) Root cause còn, collisions, downstream overload. (43) Chỉ theo retention/bảo mật nghiêm ngặt. (44) Redelivery rate vs DLQ depth/oldest age. (45) Crash/prefetch có thể gây group requeue. (46) Không; có Unacked, outbox và lost/drop.

## 23. Tài liệu tham khảo

- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues) — poison message handling, `x-delivery-count`, `x-acquired-count`, delivery limit, delayed retry từ 4.3 và at-least-once dead-lettering.
- [RabbitMQ — Quorum Queues 4.2](https://www.rabbitmq.com/docs/4.2/quorum-queues) — delivery-limit và semantics requeue trước thay đổi 4.3.
- [RabbitMQ — 4.3 Release Highlights (23/04/2026)](https://www.rabbitmq.com/blog/2026/04/23/rabbitmq-4.3-release) — acquired/delivery counters và unlimited returns qua NACK.
- [RabbitMQ — 4.0 Quorum Queue Features](https://www.rabbitmq.com/blog/2024/08/28/quorum-queues-in-4.0) — default delivery-limit 20 và lý do nên cấu hình DLX.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx) — `rejected`, `expired`, `maxlen`, `delivery_limit`, DLX policy/arguments, `x-death` và routing.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms) — consumer ACK/NACK/REJECT, redelivery, requeue loop, publisher confirms.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch) — Unacked in-flight limit và consumer capacity.
- [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength) — overflow và loss risk, không nhầm với poison.
- [RabbitMQ — Time-To-Live and Expiration](https://www.rabbitmq.com/docs/ttl) — expiry không tự chứng minh poison.
- [RabbitMQ — Policies](https://www.rabbitmq.com/docs/policies) — `delivery-limit`/DLX và operator/regular policy precedence.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring) — queue metrics, incidents, broker alarms.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide) — `basicGet`, delivery tags, ACK/NACK, queue/exchange declaration.
- [Spring AMQP — Resilience and Recovery](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html) — bounded retry, stateful/stateless, `RejectAndDontRequeueRecoverer`, `RepublishMessageRecovererWithConfirms` và hồi phục.
- [Spring AMQP — Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html) — `AmqpRejectAndDontRequeueException` và container error handling.
- [Microservices.io — Idempotent Consumer](https://microservices.io/patterns/communication-style/idempotent-consumer.html) — atomic inbox dedupe khi redelivery/replay.
- [Microservices.io — Transactional Outbox](https://microservices.io/patterns/data/transactional-outbox) — đảm bảo publisher không bỏ event khi broker outcome chưa chắc chắn.

> **Ghi nhớ:** **Poison message cần cách ly và điều tra, không requeue nóng vô hạn.** Hãy tách lỗi permanent khỏi transient và unknown outcome; ACK sau commit, ghi inbox idempotent, reject permanent với `requeue=false` tới **quarantine DLX/DLQ có binding hợp lệ**, rồi giám sát `x-death`, error codes và oldest age. Trên quorum queue, **RabbitMQ 4.3 thay đổi cách tính `basicNack(requeue=true)` so với 4.0–4.2**, vì vậy không dựa mù quáng vào delivery-limit để dừng poison loop. Redrive chỉ sau khi sửa nguyên nhân, có publisher confirms, stable IDs, audit và kế hoạch xử lý duplicate.









