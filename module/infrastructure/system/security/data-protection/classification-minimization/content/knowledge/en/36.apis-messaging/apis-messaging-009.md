# PII trong queue: Giảm thiểu và bảo vệ dữ liệu cá nhân trong hệ thống messaging

Một hệ thống đặt lịch dùng Spring Boot gửi sự kiện `AppointmentConfirmed` lên message broker để các dịch vụ thông báo, phân tích và hỗ trợ khách hàng xử lý bất đồng bộ. Để “phòng khi cần”, producer gửi nguyên `CustomerDTO` gồm họ tên, email, số điện thoại, địa chỉ, ghi chú hỗ trợ, mã định danh và các trường khác. Message được lưu ở topic có retention dài; consumer lỗi khiến payload bị chuyển sang **dead-letter queue (DLQ)**, APM chụp một bản request trong error log, còn một đối tác BI đồng bộ tất cả sự kiện sang warehouse. Sau đó khách hàng đổi email hoặc yêu cầu xóa một trường dữ liệu, nhưng bản cũ vẫn xuất hiện khi đội vận hành replay các message thất bại.

Lỗi gốc không phải cứ dùng message broker là sai. Lỗi là **đưa dữ liệu cá nhân vượt mục đích vào một cơ chế lưu, phát lại và nhân bản**, rồi chỉ quản lý quyền ở producer mà quên payload, metadata, consumers, retry, DLQ, logs, snapshots và downstream copies.

**PII trong queue** là chủ đề nhận diện, tối thiểu hóa và bảo vệ **thông tin cá nhân/định danh và dữ liệu có thể liên kết đến cá nhân** khi được đưa vào hệ thống hàng đợi, event bus, topic, stream và các thành phần liên quan. Rủi ro tồn tại không chỉ ở body: message key, headers, partition key, correlation ID, error details, trace baggage, retry payload, offset logs và môi trường thử nghiệm cũng có thể chứa PII.

Bài thuộc chương **API và message** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, với mục tiêu kiểm kê, phân loại dữ liệu, gắn nhãn nhạy cảm, giới hạn mục đích/phạm vi chia sẻ, masking, retention, xóa, bảo vệ log, bản sao và dữ liệu kiểm thử xuyên suốt vòng đời. Nội dung áp dụng cho event-driven systems và message brokers phổ biến; những ví dụ Kafka, RabbitMQ, SQS và Spring Boot chỉ minh họa, cần đối chiếu cấu hình thực tế. Không có yêu cầu học thuật bổ sung trong SPECIAL_NOTE.

Sau bài, người học có thể:

- Xác định PII trong **value/payload, message key, headers, attributes, trace context và error/DLQ envelopes**.
- Phân biệt **event notification, event-carried state transfer, command, task/work item, CDC/changelog** và mục đích chuyển dữ liệu.
- Thiết kế message contract tối thiểu theo **purpose, classification, field allowlist, tenant/record scope, recipient và retention**.
- Phân tích đánh đổi giữa **gửi ID rồi tra cứu theo quyền hiện hành** và **gửi dữ liệu tối thiểu để xử lý không phụ thuộc nguồn**.
- Hiểu giới hạn của **Kafka retention/compaction/tombstone, RabbitMQ ack/TTL/DLX, SQS visibility/retention/DLQ và broker replicas/backups**.
- Quản **retry, poison messages, DLQ, replay, consumer lag, stale PII, consent/purpose changes và deletion propagation**.
- Phân tách **transport confidentiality, field-level encryption, pseudonymization, hashing, anonymization và deletion evidence**.
- Thiết kế **schema governance, broker ACLs, least privilege, tenant isolation, observability tối thiểu và vendor/region review**.
- Triển khai ví dụ **JSON schemas, SQL outbox/inbox, Spring Boot Java, YAML policy và Mermaid**.
- Xây **threat model, ma trận kiểm thử 100 tình huống, incident runbook, KPI, bài tập và checklist nghiệm thu**.

> **Giới hạn:** “PII” là cách gọi kỹ thuật thường gặp; phạm vi dữ liệu cá nhân/nhạy cảm và nghĩa vụ xóa/giữ/chia sẻ được quyết định theo luật, hợp đồng và chính sách áp dụng. Không có một TTL, cơ chế mã hóa hay cách xóa áp dụng đúng cho mọi queue. Các định danh, địa chỉ, policy và dữ liệu trong ví dụ đều giả lập.

## 1. Queue không chỉ là đường truyền: nó còn là nơi lưu dữ liệu

Nhiều kiến trúc sư hình dung message như gói tin “đi qua rồi biến mất”. Trên thực tế, broker có thể:

- Lưu payload vào disk/memory/segment hoặc storage dịch vụ quản lý.
- Nhân dữ liệu tới replicas và availability zones/regions.
- Cho nhiều consumer groups đọc độc lập.
- Giữ message để replay hoặc xử lý chậm.
- Tạo retry topics, delay queues, DLQs hoặc parking-lot queues.
- Giữ metadata trong logs, tracing, metrics, dashboards.
- Sao chép qua mirror/connector/CDC vào analytics, search hoặc SaaS.
- Tạo snapshots, backups, archive hoặc export test fixtures.

Do đó, khi producer đưa email vào topic, câu hỏi không chỉ là “consumer nào hiện đang đọc?”, mà còn **ai có thể đọc trong tương lai và nội dung còn tồn ở đâu**.

### 1.1. Nhầm lẫn thường gặp

| Nhận định | Thực tế cần hiểu |
|---|---|
| “Consumer đã ACK nên dữ liệu bị xóa” | ACK/offset chỉ nói việc xử lý hoặc tiến độ theo broker; không chứng minh mọi bản đã được xóa |
| “Queue là memory-only” | Tùy broker và cấu hình; có thể persistent, replicated, archived |
| “Message đã mã hóa, nên cứ gửi full DTO” | Mã hóa không giải quyết purpose/field minimization và quyền của consumers |
| “Không có tên/email trong body nên anonymous” | Key/headers/quasi-identifiers có thể liên kết tới cá nhân |
| “TTL 24 giờ chắc chắn xóa ngay sau 24 giờ” | TTL/retention có điều kiện, độ trễ cleanup, replica/backup khác nhau |
| “DLQ dành cho debug, không cần policy” | DLQ thường giữ nguyên hoặc nhiều PII hơn bản gốc |
| “Read-only consumer không gây rò” | Consumer có thể copy toàn bộ message ra file hoặc vendor |
| “Xóa database row là xóa message cũ” | Broker/history/consumers có lifecycle riêng |
| “Tombstone là secure erasure” | Tombstone có semantics logic/compaction; không bảo đảm mọi bản vật lý đã biến mất |

### 1.2. Data minimization bắt đầu trước lệnh publish

Nếu notification chỉ cần thông tin rằng **appointment có thay đổi**, có thể gửi một event có scoped reference và version; consumer có quyền sẽ đọc trạng thái hiện hành từ hệ nguồn. Nếu cần gửi ngay email và template để thực thi notification, phải chứng minh **từng field** được sử dụng cho mục đích, thời điểm và recipient đó, không lấy nguyên customer object.

## 2. Phân loại loại message và nhu cầu dữ liệu

| Message type | Ý nghĩa | Rủi ro về PII |
|---|---|---|
| **Domain event / notification** | Thông báo sự kiện đã xảy ra | Dễ gửi snapshot đầy đủ dù consumer chỉ cần biết có thay đổi |
| **Event-carried state transfer** | Gửi dữ liệu để downstream duy trì state | PII lan rộng, correction/deletion khó propagate |
| **Command** | Yêu cầu một hành động có quyền | Payload có thể chứa contact/secret ngoài nhu cầu |
| **Work item/job** | Việc cần xử lý sau | Retry/DLQ giữ dữ liệu khi job fail |
| **CDC/changelog** | Chuyển thay đổi từ database | Before/after images, row keys, tombstones, snapshots |
| **Integration/webhook** | Gửi sự kiện sang bên thứ ba | Recipient, region, subprocessor, contract và replay |
| **Audit/security event** | Ghi nhận hành vi | Có thể chứa identifiers, actor metadata, raw error |
| **Analytics event** | Đo lường hoạt động | Cross-context tracking và high-cardinality IDs |
| **AI/RAG processing job** | OCR, embedding, infer | Raw notes, files, prompts, model/provider copies |

### 2.1. Event notification và state transfer là hai lựa chọn có đánh đổi

**Notification:** Gửi `appointmentRef`, `eventType`, `version`. Consumer tra source hiện hành, được kiểm tra quyền và có thể không lấy dữ liệu cũ khi policy đổi. Nhưng cách này cần source lookup, xử lý latency/availability và source state có thể đã thay, không phù hợp cho tất cả nghiệp vụ lịch sử/audit.

**State transfer:** Gửi đủ dữ liệu tối thiểu cho consumer xử lý độc lập hoặc xây projection. Tuy nhiên dữ liệu đã phát là một bản sao phải có classification, version, recipient, retention, sửa/xóa và evidence riêng.

Không có quy tắc “luôn chỉ gửi ID” cho mọi hệ thống. **Quyết định dựa trên mục đích, consistency, autonomy, data sensitivity và khả năng kiểm soát bản sao**.

### 2.2. Command cần quyền hiện hành

Một `SendReminderCommand` không nên chỉ chứa `email` và `sendNow=true` từ nguồn không đáng tin, khiến consumer không biết ai phê duyệt việc gửi. Command cần workflow identity/purpose/permission refs; consumer recheck các điều kiện hiện hành khi có khả năng thay đổi.

### 2.3. CDC không tự là sự cho phép sử dụng dữ liệu

Có quyền truy cập CDC của database không có nghĩa mọi subscriber được phép nhận before/after toàn bộ customer data. CDC connector, publication/filter, schema registry, topic ACL và recipient contracts vẫn phải ràng buộc mục đích.

## 3. PII có thể nằm ở đâu trong một message?

Một message thực tế có các phần:

~~~text
topic/queue name
partition / shard
key / routing key / group ID
headers / attributes / trace baggage
payload / envelope / nested JSON
timestamps / offsets / delivery metadata
error / retry / dead-letter details
audit, logs, backups, metrics, exports
~~~

### 3.1. Payload

Body có thể chứa tên, email, điện thoại, địa chỉ, tài khoản, notes, tệp đính kèm, dữ liệu tài chính, thuộc tính nhạy cảm hoặc dữ liệu suy luận. Với nested JSON, policy phải kiểm soát **từng path**, không chỉ những fields top-level.

### 3.2. Message key và partition key

Một key dùng email hoặc số điện thoại có thể tồn trong log, partition metadata và topic ngay cả khi payload được mask. Dùng **opaque internal reference có kiểm soát** khi thật sự cần partition ordering; reference có thể vẫn là dữ liệu cá nhân có khả năng liên kết, không tự được gọi anonymous.

### 3.3. Headers/attributes

Headers có thể mang `tenantId`, `userId`, `Authorization`, cookie, session token, trace ID, request path hoặc original destination. Không gửi secret hoặc raw identity fields trong headers chỉ để debug. Message attributes cũng có thể được broker/log/monitor lưu hoặc forward.

### 3.4. Trace context và baggage

Các standard trace IDs thường được dùng để correlate, nhưng **baggage** do ứng dụng gắn có thể chứa email/account ID và được tự động truyền sang nhiều systems. Tracing không có nghĩa được phép lan truyền mọi business attribute.

### 3.5. Error envelope và DLQ metadata

Một exception có thể chứa toàn bộ JSON malformed, raw customer row hoặc API response. DLQ có thể chứa **original message + stack trace + raw payload copy**, nên nhạy cảm hơn message gốc. Cần safe error code, metadata refs, controls và retention.

### 3.6. Topic/queue names và resource labels

Tên topic như `contact-email-jane...` hoặc cloud object path chứa user ID làm lộ identity qua control plane. Tên resources nên theo service/domain, không theo subject cụ thể; ACL và audit metadata vẫn cần bảo vệ.

## 4. Quy trình quyết định message payload tối thiểu

Trước khi định nghĩa một event, hỏi:

1. **Purpose:** Tác vụ nghiệp vụ nào cần message này?
2. **Owner:** Ai chịu trách nhiệm source, producer, broker, consumer và recipient?
3. **Recipient:** Những consumer groups/tenants/vendors nào được đọc?
4. **Data categories:** Payload có PII trực tiếp, quasi-identifiers, text tự do, secret hoặc inferred data không?
5. **Field necessity:** Từng field có được consumer sử dụng thật không?
6. **Timing:** Consumer cần snapshot tại event-time hay giá trị mới nhất?
7. **Authorization:** Quyền/purpose có thể bị thu hồi trước khi xử lý không?
8. **Retention:** Message, retry, DLQ, archive, replay và downstream copies giữ bao lâu?
9. **Deletion/correction:** Dữ liệu thay đổi thì message cũ được hạn chế/xử lý ra sao?
10. **Alternative:** Có thể gửi reference, safe category hoặc aggregate thay raw values không?
11. **Failure handling:** Nếu source unavailable, job lỗi, replay hay vendor timeout thì điều gì xảy ra?
12. **Evidence:** Làm sao chứng minh field/recipient/retention đúng ở actual broker và downstream?

### 4.1. Một message contract theo mục đích

| Thuộc tính | Ý nghĩa |
|---|---|
| event_ref/version | Loại event và phiên bản schema |
| purpose_ref | Mục đích đã được phê duyệt |
| producer_ref | Identity producer |
| allowed_consumers | Danh sách consumer groups/workloads |
| source_asset_refs | Data lineage |
| payload_field_allowlist | Paths được phép gửi |
| key/header_allowlist | Metadata được phép |
| classification | Mức nhạy cảm sau transformation |
| tenant/record scope | Phạm vi truy cập |
| event_time + source_version | Semantics thời gian |
| retention_policy_refs | Topic/retry/DLQ/backup |
| correction/delete behavior | Propagation và replay guard |
| external_recipient_refs | Vendor/region/contract |
| approval/version | Governance |
| audit_evidence_ref | Bằng chứng tối thiểu |

### 4.2. Consumer mới không tự có quyền đọc topic cũ

Một topic được tạo cho notification không mặc nhiên phù hợp dùng cho marketing hoặc AI training. **Consumer subscription là một quyết định chia sẻ dữ liệu**: đánh giá purpose, field classes, retention và vùng xử lý trước khi cấp ACL.

## 5. Thiết kế payload: raw DTO so với minimal event

### 5.1. Phản ví dụ: toàn bộ thông tin khách hàng

~~~json
{
  "eventType": "AppointmentConfirmed",
  "tenantId": "tenant-demo-a",
  "customer": {
    "customerRef": "customer-demo-11",
    "fullName": "Khách hàng giả lập",
    "email": "contact.demo@example.test",
    "phone": "000-000-0000",
    "postalAddress": "fictional-test-address",
    "supportNotes": "synthetic notes",
    "marketingProfile": "demo"
  },
  "appointment": {
    "appointmentRef": "appointment-demo-72",
    "startAt": "2026-12-01T09:00:00Z",
    "status": "CONFIRMED"
  }
}
~~~

Nếu consumer chỉ cần bật cờ reminder job, nhiều trường trên không có necessity. Chúng vẫn bị broker, DLQ, consumer logging hoặc connector giữ lại.

### 5.2. Lựa chọn A: event thông báo tối thiểu

~~~json
{
  "eventType": "AppointmentConfirmed",
  "eventVersion": 2,
  "eventRef": "event-demo-009",
  "appointmentRef": "appointment-demo-72",
  "sourceVersion": 19,
  "occurredAt": "2026-12-01T08:00:00Z"
}
~~~

`appointmentRef` là internal reference **vẫn cần bảo vệ**; consumer phải dùng trusted identity/tenant scope để fetch source và recheck quyền/purpose. Không tự coi message anonymous.

### 5.3. Lựa chọn B: command có tối thiểu thông tin thực thi

Trong một số workflow, notification worker phải nhận contact address đã được phép tại thời điểm xử lý và không thể tra source. Có thể cần message riêng của **delivery purpose**, mã hóa/giới hạn retention/access cụ thể và recheck về quyền gửi. Không biến message đó thành public domain event.

~~~json
{
  "commandType": "DispatchApprovedReminder",
  "commandVersion": 1,
  "jobRef": "reminder-job-demo-18",
  "appointmentRef": "appointment-demo-72",
  "purposeRef": "APPROVED_BOOKING_REMINDER",
  "recipientHandleRef": "managed-contact-handle-demo",
  "sourceVersion": 19
}
~~~

Handle có thể resolve qua vault/service có thẩm quyền và có expiry; **không phải phép màu xóa dữ liệu**, vì handle, lookup và delivery logs đều là các bản sao/đường truy cập cần kiểm soát.

### 5.4. Chọn phương án phù hợp

| Tiêu chí | Reference-only | State trong message |
|---|---|---|
| PII trên broker | Có thể giảm đáng kể | Tăng theo fields |
| Source lookup | Thường cần | Có thể không cần |
| Historical snapshot correctness | Phụ thuộc source/version handling | Có thể tự đủ nhưng chứa PII cũ |
| Revocation/correction trước xử lý | Dễ recheck current state | Cần replay guard/revalidation |
| Offline consumer autonomy | Hạn chế hơn | Có thể cao hơn |
| Retention/deletion burden | Ít payload, vẫn có refs/logs | Nhiều nơi phải dọn dữ liệu cụ thể |
| Recipient sharing | Vẫn phải xét | Càng cần hạn consumer ACL |
| Data residency | Topic metadata vẫn được xử lý | Raw fields có thể ra thêm region |

## 6. Data classification và derived/correlated identifiers

Thông tin định danh không chỉ là email hay số giấy tờ. Trong queue có thể có:

- Direct identifiers: email, phone, name, account identifier.
- Stable pseudonyms: hashed customer ID, UUID map được về cá nhân.
- Quasi-identifiers: exact timestamp, geo, rare device, location.
- Sensitive content: free-text support notes, uploaded files, medical/payment details khi tồn tại.
- Inferred labels: scoring, preferences, segmentation hoặc risk flags.
- Secret/auth credentials: tokens, session values, API keys.
- Metadata: message keys, partitioning, correlation, routing và trace.
- Aggregates: group nhỏ hoặc combinations gây re-identification.

### 6.1. Hashing không tự anonymous

Hash email không key/salt đúng thiết kế có thể bị dictionary attack. Hash ID ổn định còn tạo cross-topic linkage. Nếu dùng pseudonymization, cần **mapping/key controls, allowed joins, purpose và deletion**; đánh giá tính anonymous cần threat model ngữ cảnh.

### 6.2. Có thể giảm độ chính xác nhưng vẫn còn PII

Thay timestamp giây thành date bucket, bỏ IP chi tiết, chỉ dùng error codes hoặc capped counts có thể giảm rủi ro. Nhưng nếu message key giữ customerRef bền vững, một số output vẫn liên kết được. Mức nhãn sau transform phải được đánh giá, không auto hạ.

### 6.3. Classification propagation

Nếu source là CONFIDENTIAL_PERSONAL, một event chứa cùng raw fields không được tự gắn INTERNAL chỉ vì đưa qua broker. Các transforms tạo derived fields hoặc embeddings cũng cần classification theo content và inference risk.

### 6.4. Một topic hỗn hợp làm mở rộng quyền đọc

Một topic chứa cả public operational events và message chứa sensitive support notes khiến consumer muốn đọc public events phải có quyền tới channel có PII. **Phân tách topic theo data class, purpose và recipient scope** khi thích hợp để tránh grant rộng. Không phân topic per-person/PII trong tên làm lộ identity.

## 7. Luồng dữ liệu và các bản sao của queue

~~~mermaid
flowchart TD
    A["Trusted source + purpose/classification"] --> B["Producer projection + authz"]
    B --> C["Outbox/CDC/producer retry"]
    C --> D["Broker topic/queue"]
    D --> E["Partition/replica/segment"]
    D --> F["Consumer A: notification"]
    D --> G["Consumer B: analytics"]
    D --> H["Consumer C: integration"]
    F --> I["Recipient provider + logs"]
    G --> J["Warehouse/feature store/BI"]
    H --> K["SaaS/vendor region"]
    D --> L["Retry/delay queue"]
    L --> M["Dead-letter/parking-lot queue"]
    M --> N["Ops inspection/replay tools"]
    D --> O["Audit/APM/trace/cache"]
    E --> P["Snapshots/backups/mirror"]
    Q["Correction/deletion/authorization change"] --> R["Current-state replay guards"]
    R --> F
    R --> G
    R --> H
    R --> M
    R --> J
    R --> K
~~~

### 7.1. Source → outbox cũng là bản sao

Transactional outbox có thể giúp nhất quán giữa database và publish event, nhưng outbox table lưu payload/metadata. Nếu nguyên customer DTO nằm trong outbox, dữ liệu thừa tồn ở database trước khi vào broker. **Outbox cũng cần field minimization và retention/cleanup**.

### 7.2. Producer retry buffer

SDK/client producer có thể buffer messages trong memory/disk trong thời gian retry. Nếu ứng dụng crash, có thể có diagnostic dump. Cần xem behavior thực tế và không log nguyên message khi send fail.

### 7.3. Replication và broker persistence

Khi replication factor lớn hơn một hoặc dịch vụ queue giữ nhiều copies, **một publish có thể tạo nhiều bản vật lý**. Chỉ xóa record từ view một consumer chưa chứng minh các copies đã xóa.

### 7.4. Replay mở lại khả năng đọc lịch sử

Một consumer group có thể reset offset để đọc từ trước, hoặc một backup phục hồi topic. Access grant mới cho một group có thể mở quyền đọc **message lịch sử**, không chỉ message sinh sau approval. Quyết định chia sẻ phải tính backlog và historical data class.

## 8. Tenant isolation và consumer authorization

### 8.1. Producer phải xác minh scope trước khi gửi

Một API nhận `tenantId` và `customerRef` do client nhập không được dùng trực tiếp để publish record của tenant khác. Backend phải xác thực actor, tenant/record, purpose và consumer destination, rồi dựng message từ verified source.

### 8.2. Topic ACL không luôn đủ cho từng tenant

Broker thường quản quyền ở cluster/topic/queue/group/account hoặc resource; **không tự biết user trong payload thuộc tenant nào**. Nếu nhiều tenants dùng chung topic, cần trust-boundary rõ và consumer enforce tenant scope. Khi rủi ro cao, cân nhắc tách channel/account và giảm data class theo recipient. Không mặc định tách topic là đủ nếu credentials rộng.

### 8.3. Message tenantRef vẫn có thể bị giả

Nếu consumer tin header `tenantId` như bằng chứng quyền, một producer không đáng tin có thể tạo cross-tenant command. Consumers phải xác thực producer identity và tính toàn vẹn, đối chiếu record source/tenant/version theo workflow đáng tin. **Metadata trong message không tự là authorization**.

### 8.4. Consumer group access và replay

Một user có quyền xem consumer lag metrics không nên mặc định có quyền browse payload DLQ. Một engineer có quyền restart consumer không tự có quyền export PII. Phân tách **operate, inspect metadata, inspect payload by approval, replay, delete, audit**.

### 8.5. Shared DLQ là điểm vượt tenant

Nếu nhiều tenants hoặc security classes dùng chung DLQ, support tool có thể hiện raw message của tenant khác. Hạn quyền theo queue/purpose, scrub UI, segregate khi cần và kiểm tra lineage/backlog trước khi cấp quyền.

## 9. Broker authorization, network và secret handling

Các lớp kỹ thuật cần kết hợp:

| Lớp | Mục tiêu | Giới hạn |
|---|---|---|
| Broker identity | Phân biệt producer/consumer/admin | Identity không quyết định business purpose |
| ACL/IAM | Restrict topic/queue/group/operations | Có thể rộng hơn record/field scope |
| Network segmentation | Hạn endpoint có thể kết nối | Không chặn authorized mass export |
| TLS và peer verification | Bảo vệ transport | Không ngăn consumer plaintext logging |
| At-rest encryption | Hạn một số rủi ro storage | Không thay minimization |
| Producer/schema policy gate | Chặn fields ngoài scope trước publish | Cần runtime enforcement/coverage |
| Consumer current-state checks | Chặn sử dụng data cũ/trái quyền | Cần availability/freshness thiết kế |
| DLP/content validation | Phát hiện payload nhạy cảm | Có false positives/negatives |
| Audit | Truy vết quyền/action | Không ghi raw PII/secret |
| Retention/DLQ policy | Quản vòng đời bản sao | Không xóa tự động mọi downstream copy |

### 9.1. Per-workload credentials

Đừng để all services dùng một `broker-admin` credential. Producer chỉ cần publish approved topics; consumer chỉ cần đọc subscription được duyệt; monitoring có thể xem metadata mà không đọc messages; ops replay cần quyền tách biệt và approval theo risk.

### 9.2. Không đặt secret trong headers

Header `Authorization: Bearer ...` hoặc cookie phiên làm một message có thể trở thành credential leak. Nếu consumer cần gọi API, dùng **workload identity hoặc token scoped/short-lived được cấp tại thời điểm call**, không mang client credentials trong queue.

### 9.3. Mã hóa payload có giới hạn

Field/payload encryption có thể phù hợp khi broker/ops không cần đọc plaintext; phải quản keys, rotation, decrypt permissions, recipients và error handling. **Không coi encrypted PII là anonymous hoặc được phép chia sẻ tới mọi tenant/vendor**.

### 9.4. Producer/consumer plugin và middleware

Framework serializers, interceptors, schema registry clients, exception handlers và observability agents có thể tự copy headers/body. Khi thêm middleware/SDK, review actual payload/retention/egress, không chỉ code business producer.

## 10. Kafka: retention, compaction, consumer offsets và PII

Apache Kafka là distributed log; records có thể tồn sau khi một consumer đọc xong. Kafka topic retention là cơ chế **quản log**, không đồng nghĩa business event acknowledgement hoặc per-person deletion guarantee.

### 10.1. Retention theo thời gian/dung lượng

Kafka có thể cấu hình retention time/size, cleanup policy và segment behavior. Việc xóa thường diễn ra theo segment/async housekeeping; **không bảo đảm một record biến mất đúng thời điểm expiry hay khỏi mọi backup/mirror**.

### 10.2. Consumer offset không xóa record

Commit offset nghĩa là consumer group đã ghi tiến độ theo semantics ứng dụng; record vẫn có thể được consumer group khác đọc hoặc replay trong retention window. Không đánh đồng “đã xử lý” với “đã purge PII”.

### 10.3. Log compaction không phải xóa bảo mật tức thì

Compacted topic có thể giữ record cuối cho từng key, các bản cũ có thể tồn cho tới khi compactor chạy. **Tombstone** giúp mô tả logical deletion theo key và có cơ chế retention/compaction riêng; các record trước đó, backups, caches và downstream stores có thể vẫn còn. Không dùng tombstone như bằng chứng mọi raw bytes đã xóa.

### 10.4. Record keys có thể là dữ liệu cá nhân

Nếu key là email hoặc stable customer identifier, compaction và partition ordering làm key xuất hiện xuyên nhiều records. Cân nhắc opaque per-purpose key, nhưng cũng quản linkability và xóa/mapping lifecycle.

### 10.5. Topic partitions, replicas và mirroring

Cùng một record có thể nằm trên các broker replicas và được replicate cross-cluster hoặc mirror sang region/vendor. Từng topology component cần inventory, ACL/retention, region approval, restore và deletion evidence.

### 10.6. Retention policy theo topic, không theo người

Với log topic shared nhiều customers, không có thao tác đơn giản “xóa ngay mọi message của một khách” tương đương DELETE SQL row mà vẫn giữ semantics cho người khác. Thiết kế **ngay từ đầu** giảm PII, chia topic theo purpose/risk, versioned lookup hoặc short-lived delivery channel. Nếu cần per-subject deletion, phải có architecture/workflow phù hợp và giới hạn của broker.

### 10.7. Exactly-once không giải quyết privacy

Kafka transactions/idempotence có thể hỗ trợ các bảo đảm xử lý trong một scope nhất định; không tự loại dữ liệu thừa, ngăn raw log, hoặc làm action bên ngoài (email/vendor/API) exactly once trên toàn hệ thống. Data retention và privacy compliance là vấn đề độc lập.

## 11. RabbitMQ: ACK/NACK, TTL và dead-letter

RabbitMQ thường dùng queues/exchanges/bindings và consumer acknowledgments. Cách lưu và expire tùy queue type, durability/persistence và cấu hình cụ thể.

### 11.1. ACK chỉ xác nhận xử lý queue

Khi message được ACK, nó thường không còn là message chờ xử lý trong queue đó theo broker semantics, nhưng điều này không chứng minh message không tồn ở **quorum replicas, backup, retry, DLQ, logs hoặc consumer state**. Không đưa ra claim physical erasure từ một ACK.

### 11.2. TTL/expiry khác disposal của mọi bản

Message TTL, queue TTL, dead-letter exchange (DLX) và policies có thể điều khiển vòng đời. Message expired có thể được discard hoặc dead-letter theo cấu hình; một số đường cleanup có timing phụ thuộc queue type/position. **Chuyển sang DLQ không có nghĩa đã loại PII**.

### 11.3. NACK/requeue và vòng lặp vô hạn

Một poison message chứa PII có thể bị requeue liên tục, gây CPU churn và kéo dài thời gian tồn. Thiết kế retry count, backoff, poison handling và per-stage retention/owner; không log raw payload ở mỗi retry.

### 11.4. Delivery payload với thông tin liên hệ

Nếu chỉ một notification worker cần email, đừng route full contact events tới fanout exchange mà nhiều analytics/support queues đều nhận. Routing topology phải phản ánh **approved recipients và data classes**.

### 11.5. Quorum queues/replication cũng là data copies

Queue có nhiều replicas nâng availability nhưng tăng storage locations. Quản ACL, node disks, backup, disposal, cluster region và keys theo data classification; read-only ops tools không tự an toàn.

## 12. SQS và cloud-managed queue: visibility, retention, DLQ

Cloud-managed queues như Amazon SQS có semantics khác Kafka hoặc RabbitMQ, nhưng rủi ro privacy tương tự.

### 12.1. Visibility timeout không xóa message

Khi consumer nhận message, message có thể trở nên tạm thời invisible với consumer khác. Nếu xử lý thất bại hoặc không delete theo API, message có thể được giao lại sau visibility timeout. **Receive != delete**.

### 12.2. Xóa message thành công vẫn cần scope

Delete operation có thể loại message khỏi active queue theo semantics provider, nhưng không chứng minh mọi backups, debug copies, downstream consumers và vendor logs đã xóa. Đừng báo “PII erased globally” chỉ vì delete API success.

### 12.3. DLQ có vòng đời riêng

SQS DLQ có retention, access và redrive controls riêng; khi chuyển từ source sang DLQ, thời gian/tuổi message có semantics khác theo queue type và dịch vụ. Phải **kiểm tra tài liệu/cấu hình hiện hành của loại queue**, không giả định tất cả loại queue reset expiry giống nhau.

### 12.4. Queue policy/IAM theo resource

Cloud IAM thường kiểm soát send/receive/delete/redrive/attribute read. Không tự enforce field-level record authorization, nên producer và consumer phải đảm bảo business-purpose scope. Hạn `PurgeQueue` và DLQ redrive quyền riêng, không trao cho mọi người chỉ cần xem metrics.

### 12.5. Cross-account/region DLQ

Dead-letter channel có thể nằm ở account/region khác tùy cấu hình. Đây là **data sharing/location change** cần owner, recipient, encryption, retention và review. Không coi vendor-managed queue tự đạt mọi nghĩa vụ chỉ vì là cloud service.

## 13. Retry, delay queue, DLQ và parking-lot: nơi PII dễ bị quên

Một workflow có thể tạo nhiều lớp dữ liệu từ một message duy nhất:

~~~mermaid
flowchart TD
    A["Producer: approved minimal event"] --> B["Main topic/queue"]
    B --> C["Consumer: authenticate + current policy"]
    C --> D{"Processing result"}
    D -- "Success" --> E["Commit/ACK + safe metadata"]
    D -- "Transient failure" --> F["Bounded retry/backoff"]
    F --> C
    D -- "Permanent/unknown" --> G["Quarantine / restricted DLQ"]
    G --> H["Triage by authorized operators"]
    H --> I{"Safe reprocess?"}
    I -- "Yes, policy current" --> J["Revalidate + replay scoped event"]
    J --> C
    I -- "No" --> K["Dispose/retain under approved policy"]
    B --> L["Broker replicas/backups"]
    F --> M["Retry copies"]
    G --> N["DLQ copies/logs"]
~~~

### 13.1. DLQ phải có classification không thấp hơn source

Khi serialize error, DLQ có thể chứa nguyên payload cộng stack trace hoặc raw request làm **mức nhạy cảm tăng**. Hãy áp allowlist ở error envelope, hạn quyền browse/redrive, riêng retention và audit, không gán DLQ là INTERNAL mặc định.

### 13.2. Bản gốc và bản retry có thể cùng tồn

Tùy broker/framework, retry có thể được publish sang topic khác trước khi offset nguồn commit, hoặc giữ một bản trong broker cùng lúc. Đếm số message đã ACK không đo được tổng số copies.

### 13.3. Retry không nên log nội dung mỗi lần lỗi

Một message lỗi 100 lần có thể tạo 100 bản payload trong APM logs nếu exception handler in `record.value()`. Thay bằng **safe eventRef, schemaVersion, errorCode, attemptCount và consumerRef**, có log retention.

### 13.4. Retry policy theo mục đích và chi phí rủi ro

Transient lỗi mạng có thể retry theo policy. Nhưng một message đã hết purpose hoặc recipient bị revoke thì việc retry **không còn hợp lệ chỉ vì còn trong queue**. Re-evaluate authorization, retention và sourceVersion trước action; không kéo dài PII vô hạn bằng exponential backoff.

### 13.5. Poison message và manual inspection

Nếu payload malformed chứa PII, đừng gắn raw JSON trong Slack ticket để debug. Ops UI có thể hiển thị metadata/minimized preview; truy cập raw có thể yêu cầu break-glass approval, hạn thời gian, audit và secured workspace.

### 13.6. DLQ không phải archive mặc định

DLQ là công cụ hỗ trợ xử lý lỗi, không phải nơi giữ bản sao vĩnh viễn cho mục đích “phòng khi cần”. Mỗi DLQ cần owner, maximum retention từ policy, triage cadence, disposition, delete/hold semantics và closed-loop monitoring.

## 14. Replay: phát lại lịch sử mà không tái lộ thông tin cũ

Replay có thể cần để phục hồi consumer, tái dựng projection hoặc sửa lỗi dữ liệu. Nhưng event lịch sử có thể mang:

- Email/phone trước khi được cập nhật.
- Identity của người đã bị xóa hoặc hạn chế xử lý.
- Processing purpose đã kết thúc.
- Consent/notification preference cũ.
- Tenant ownership hoặc account authorization đã đổi.
- Schema/classification cũ không còn được phép.
- Vendor endpoint cũ hoặc credential đã revoke.

### 14.1. Event-time khác processing-time

Một event được tạo vào ngày A nhưng replay vào ngày B. Quyết định sử dụng PII phải xét **event facts có ý nghĩa lịch sử** và **current purpose/authorization**. Hệ thống dựng sổ cái pháp lý có thể cần xử lý một trạng thái lịch sử có căn cứ; marketing replay hoặc gửi lại email cũ thường không thể tự coi hợp lệ. Phải có policy theo use case, không áp một hướng cho tất cả.

### 14.2. Idempotency không đồng nghĩa permission

Một consumer loại duplicate bằng eventRef tránh gửi hai email; nhưng nếu event không còn đúng recipient/purpose, một lần gửi vẫn sai. **Check current-state trước side effect**, rồi áp idempotency để tránh duplicate.

### 14.3. Replay phải có phạm vi

Operator không được tùy ý reset offset của sensitive topic và cho mọi service đọc lại từ đầu. Replay request nên có:

- Business/incident purpose và approver.
- Source topic, partitions, offset/time range, sourceVersion.
- Consumer identity, tenant/cohort/field scope.
- Destination, region, deadline và quotas.
- Current deletion/revocation policy gate.
- Output/audit minimization.
- Owner và bằng chứng closure.

### 14.4. Restore từ backup cần chặn recontamination

Sau restore broker/database, old events có thể trở lại. Trước mở consumers, cần reapply current deletion/retention/recipient policies và xác định events không được replay. Không dùng sự kiện cũ để tái tạo bản ghi đã xóa trong warehouse, cache, AI index hoặc SaaS.

### 14.5. Không tin event headers như authorization authority

Một `policyApproved=true` trong message cũ không chứng minh quyền xử lý lúc replay còn hiệu lực. Dùng trusted current policy registry và kiểm tra signature/source authenticity khi phù hợp, không cho data payload tự mở quyền.

## 15. Transactional outbox và dữ liệu cá nhân

Transactional outbox giải quyết một phần vấn đề **database update thành công nhưng message publish thất bại** bằng cách ghi business change và outbox event trong cùng database transaction, rồi relay publish ra broker.

~~~mermaid
sequenceDiagram
    participant API as Spring API
    participant DB as Business DB + Outbox
    participant Relay as Outbox Relay
    participant Broker as Message Broker
    participant Consumer as Approved Consumer
    API->>DB: Transaction: business change + minimal outbox event
    DB-->>API: Commit
    Relay->>DB: Fetch pending scoped events
    DB-->>Relay: Minimal event payload
    Relay->>Broker: Publish with stable eventRef
    Broker-->>Relay: Broker acknowledgment
    Relay->>DB: Mark delivery/attempt state
    Broker->>Consumer: Deliver event
    Consumer->>Consumer: Current authorization + version + idempotency
~~~

### 15.1. Outbox không tự là mô hình riêng tư

Một row outbox chứa full CustomerDTO là bản copy PII. Outbox tables, indexes, CDC streams, audit logs và backups phải có classification, owner, TTL/retention, ACL và cleanup. Chọn **minimal event ngay từ transaction**.

### 15.2. Không xóa outbox quá sớm

Xóa khi publisher chưa xác nhận delivery có thể làm mất event cần thiết. Giữ lâu vô hạn lại làm tồn PII thừa. Quản **delivery state, idempotency, retry policy, source version và retention** theo purpose; tránh đánh dấu SENT chỉ vì gọi API.

### 15.3. Transactional outbox thường là at-least-once

Sau khi broker đã nhận event nhưng relay crash trước khi đánh dấu SENT, relay có thể gửi trùng. Consumer cần idempotency/dedup trong phạm vi rõ, và side effects như email/payment/vendor cần cơ chế riêng. **Không quảng cáo end-to-end exactly-once** khi chưa chứng minh ranh giới.

### 15.4. Message chứa reference có thể thay đổi ý nghĩa

Producer commit state tại sourceVersion 19, nhưng consumer đọc sourceVersion 21; current state có thể khác historical event. Định nghĩa business semantics: consumer cần **latest authorized state**, **state as-of version** hay **immutable historical fact**? Việc lookup theo ID chỉ giảm payload, không tự giải quyết ordering/correctness.

## 16. CDC/change data capture: before/after images và tombstone

CDC producer có thể gửi dữ liệu raw từ database logs, bao gồm old/new values và metadata phục vụ replication.

### 16.1. Những trường có thể gây lộ

- Before image chứa email cũ đã được sửa.
- After image chứa trường mới thêm trong schema.
- Primary key chứa customer/account identifier.
- Schema/DDL metadata tiết lộ internal names.
- Snapshot bootstrap copy toàn bộ source table.
- CDC connector retry/DLQ giữ raw change records.
- Kafka compacted topic giữ latest row state.
- Warehouse consumer dùng CDC cho mục đích ngoài scope.

### 16.2. Field filtering phải đúng tầng

Khi thiết kế topic analytics chỉ cần `status`, `monthBucket`, `count`, ưu tiên **projection được phê duyệt trước khi publish tới channel tiếp cận rộng**. Một SMT/transform ở downstream không bảo đảm raw CDC payload chưa đi qua broker, connector buffer hoặc logs. Xác minh điểm chính xác việc lọc diễn ra.

### 16.3. DELETE/tombstone không đủ cho mọi sink

Một record bị xóa tại source có thể cần tombstone để downstream loại key, nhưng các hệ thống có thể giữ retry backlog, snapshots, old versions hoặc model artifacts. Cần lineage, policy và deletion coordinator. Không tự dùng tombstone làm claim physical erase.

### 16.4. Snapshot và incremental stream phải phối hợp

CDC bootstrap snapshot có thể đọc record trước khi quyền/retention thay đổi; incremental changes cần được ghép đúng thứ tự/version. Tránh source correction/delete bị mất giữa snapshot và streaming handoff, và không mở raw snapshot cho consumer không có quyền.

### 16.5. PII trong database replication log

Ngay cả khi event được lọc ở output, database WAL/changelog vẫn có thể chứa dữ liệu nguồn. Nếu data residency/prohibition yêu cầu raw không được vào vùng đích, phải xem **connector location/source transport**, không chỉ topic payload sau transform.

## 17. Ordering, duplicate, stale event và identity changes

Messaging thường có at-least-once delivery và phân vùng. Ordering guarantee có thể chỉ nằm trong partition/message group, không phải toàn bộ system.

### 17.1. Out-of-order cập nhật liên hệ

~~~text
event-18: contact changed to A (sourceVersion 18)
event-19: contact changed to B (sourceVersion 19)
consumer receives event-19 first
consumer receives event-18 afterward
~~~

Nếu consumer ghi A sau B, sẽ phục hồi thông tin cũ. **Version compare hoặc authoritative lookup** cần ngăn stale updates; không dựa hoàn toàn vào event timestamp do client gửi.

### 17.2. Deletion state phải thắng stale upsert khi thích hợp

Một delete/tombstone có sourceVersion 21 không được bị upsert version 19 đến muộn làm sống lại dữ liệu. Consumer có thể giữ **minimal deletion/version ledger** để từ chối stale events, với retention và bảo vệ ledger riêng.

### 17.3. Idempotency key không chứa raw identity

Có thể dùng eventRef/jobRef ngẫu nhiên được server phát. Nếu idempotency key là `email+timestamp`, PII đi vào cache, logs và DLQ. Dù là opaque key, nó vẫn có thể link tới record nên cần access và expiry.

### 17.4. Sequence/ordering không tạo quyền dùng

Một event mới hơn nhưng gửi đến wrong tenant hoặc consumer chưa approved vẫn phải bị chặn. **Version correctness** và **authorization correctness** là hai điều kiện độc lập.

### 17.5. Policy data có thể thay giữa processing

Consumer bắt đầu với approved scope, nhưng job kéo dài và business permission bị revoke. Các side effects nhạy cảm cần xác định recheck point; không để acknowledgment của broker thay business authorization.

## 18. Retention của topic, retry, DLQ, logs và backup

Cần tách lifecycle của từng bản:

| Copy/location | Purpose | End trigger và evidence cần xem |
|---|---|---|
| Source business row | Nghiệp vụ gốc | Business retention/correction/delete policy |
| Outbox row | Reliable publication | Publish/dedup + outbox retention |
| Main topic/queue | Định tuyến và xử lý | Broker policy, segment/queue cleanup |
| Retry topic | Chờ xử lý transient failure | Attempt limit, deadline/expiry |
| DLQ/parking lot | Triage lỗi có hạn | Owner resolution, approved disposal |
| Consumer cache/state | Business projection | Source-version guard, expiry |
| Analytics/warehouse | Reporting được duyệt | Dataset-specific retention |
| Search/AI/embedding | Retrieval/inference | Source ACL, lineage, deletion |
| Application logs/APM | Debug/monitor | Metadata minimization, retention |
| Broker snapshots/backups | Recovery | Restore policy/versions |
| Vendor/SaaS copy | External processing | Data agreement/attestation |
| Test fixtures | QA | Synthetic source, CI artifact lifecycle |

### 18.1. Đừng đặt một TTL cứng cho toàn bộ luồng

Main topic, retry, DLQ và backup có những mục đích/vòng đời khác nhau. Thời hạn phải do **purpose, risk, processing requirements, contract, nghĩa vụ giữ và khả năng phục hồi** xác định. Không tự cho 24 giờ hoặc 7 ngày là chuẩn pháp lý.

### 18.2. Broker TTL không thay deletion policy của người dùng

Một user có yêu cầu xóa/correction hợp lệ có thể đòi hạn chế xử lý trước khi broker segment hết hạn. Thay vì chỉ hứa “đợi retention tự xóa”, cần **read/replay suppression, downstream propagation và evidence** theo policy.

### 18.3. Backup và immutable storage

Backup có thể không hỗ trợ immediate per-message deletion. Cần xác định backup retention, access, restore safeguards và limitation; không phá dữ liệu đang chịu hold/nghĩa vụ có thẩm quyền. Không tuyên bố đã xóa vật lý mọi bản chỉ vì queue Purge success.

### 18.4. DLQ có thể sống lâu hơn source event

Nếu retry hoặc DLQ có policy dài hơn main topic, dữ liệu cá nhân có thể tồn lâu hơn dự định. Governance review phải xét **tổng vòng đời dài nhất của các bản** và dữ liệu còn tại vendor/analytics, không chỉ main topic retention.

### 18.5. Expiry không đồng nghĩa toàn bộ bytes đã bị xóa

Broker có thể delete theo segment/async housekeeping, replicas/storage snapshots còn tồn. Ghi **disposal method, verification scope và uncertainty**; không đưa ra guarantee ngoài khả năng xác minh.

## 19. Xóa, sửa và hạn chế xử lý PII khi message vẫn còn

Một action ở source có thể là:

- Sửa email/số điện thoại.
- Xóa record/field hết purpose.
- Chặn dùng contact cho notification.
- Thu hồi quyền subscription/consent trong bối cảnh áp dụng.
- Chuyển dữ liệu sang retention-only/hold.
- Hạn chế chia sẻ với external consumer.
- Xóa cache/index/analytics derivative.

### 19.1. Trước khi xử lý message nhạy cảm

Consumer nên xác định, theo policy:

1. Producer/event có đáng tin và đúng schema?
2. Actor/workload/consumer có quyền với purpose này?
3. Tenant và record scope có đúng không?
4. SourceVersion có còn hợp lệ không?
5. Current deletion/notification preference/hold state có cấm action không?
6. Message có còn trong approved processing window không?
7. Output có chỉ chứa field cần thiết không?
8. Side effect có idempotent và destination được phép không?

**Không** lấy `allowed=true` từ body làm bằng chứng duy nhất.

### 19.2. Data deletion ledger

Một minimal ledger có thể lưu `recordRef`, `policyDecisionVersion`, `effectiveAt`, `scopedDisposition` và evidence để chặn stale replays. Bản thân ledger vẫn có thể liên kết tới cá nhân và phải được phân loại, cấp quyền, retention phù hợp. Nó không phải nơi lưu raw deleted record.

### 19.3. Khi cần xử lý historical fact theo nghĩa vụ

Một audit/legal workflow có thể cần giữ một số event lịch sử dưới scope được duyệt. Điều đó **không tự cho phép** mọi consumer chạy marketing/analytics từ các event cũ. Tách preservation store/consumer permissions và hạn chế xử lý ngoài mục đích.

### 19.4. Khó xóa từng message trong shared log

Nhiều log-based brokers không hỗ trợ chọn arbitrary record để secure-delete ngay mọi copies. Vì vậy **minimize payload từ thiết kế**, dùng short-lived domain channels và approved access control, hạn replay; nếu yêu cầu per-subject deletion nghiêm ngặt, cần chọn kiến trúc khác hoặc cơ chế được chứng minh theo risk.

### 19.5. Không nhầm suppress với erase

Chặn consumer xử lý message chứa PII cũ có thể đáp ứng một phần mục tiêu **không sử dụng sai nữa**, nhưng raw bytes vẫn có thể tồn tới retention/disposal. Báo tách các chiều: **USE_RESTRICTED**, **SOURCE_DELETED**, **BROKER_COPY_DISPOSAL_PENDING**, **DOWNSTREAM_PARTIAL**.

## 20. Data residency và SaaS/vendor messaging

Một message thường đi qua:

- Producer trong region A.
- Broker cluster hoặc managed queue ở region B.
- Mirror/replica ở region C.
- Consumer microservice ở region D.
- Vendor notification/analytics/SaaS.
- Support dashboards trong region khác.
- Backups/archives và model training data copies.

### 20.1. Broker region không bao trùm mọi đường đi

Một topic ở region A nhưng producer sends payload to observability SaaS ở region B; hoặc DLQ nằm trong account/region C. Bản đồ dữ liệu phải bao gồm **client/broker/logging/backup/vendor**.

### 20.2. Subprocessors và external consumers

Cấp consumer credentials cho đối tác hoặc mirror topic sang cluster khác là một hành động chia sẻ dữ liệu; cần **purpose, data categories, processors/subprocessors, destination, encryption, retention, incident handling, return/delete và evidence**.

### 20.3. Region change trigger approval

Nếu managed queue chuyển vùng hoặc kiến trúc thêm cross-region mirror, đánh giá data transfer/contract và security review trước khi mở PII topics. Không mặc định mọi transfer ngoài quốc gia đều bị cấm hoặc hợp lệ; nghĩa vụ cụ thể cần cơ quan phụ trách pháp lý/chính sách.

### 20.4. Vendor đã nhận message không thể thu hồi bằng local ACK

Một email vendor hoặc AI provider đã nhận payload có thể lưu riêng theo contract. Kafka offset commit, RabbitMQ ACK hay SQS DeleteMessage không xóa bản copy bên thứ ba. Cần recipient process và assurance riêng.

## 21. Observability và error handling không làm lộ body

### 21.1. Log metadata thay raw content

Một event log có thể gồm:

~~~json
{
  "eventType": "queue_consumer_error",
  "eventTime": "2026-11-30T08:20:00Z",
  "messageRef": "event-demo-009",
  "topicRef": "approved-reminder-events",
  "consumerRef": "reminder-worker",
  "purposeRef": "APPROVED_BOOKING_REMINDER",
  "schemaVersion": 2,
  "policyVersion": 4,
  "attemptNumber": 3,
  "errorCode": "UPSTREAM_TEMPORARILY_UNAVAILABLE",
  "payloadLogged": false,
  "tenantScopeRef": "authorized-scope-demo",
  "disposition": "RETRY_SCHEDULED"
}
~~~

`messageRef`, `tenantScopeRef` vẫn là references có thể liên kết, không phải public data. Audit có owner/ACL/retention riêng.

### 21.2. Những điều phải tránh

- Log `ConsumerRecord.toString()` hoặc raw `record.value()`.
- Dump `Message<?> payload` trong exception handler.
- Ghi email/phone vào MDC, OpenTelemetry baggage hoặc span attributes.
- Cho APM ingest body và headers mặc định.
- Ghi `Authorization`, cookie, webhook secret vào error envelope.
- Sử dụng customer email làm correlation/idempotency key.
- Paste raw DLQ message vào issue tracker/chat.
- Đẩy request/response samples chứa PII sang monitoring vendor không duyệt.

### 21.3. Structured errors có thể đủ để debug

Ghi error category, stack/frame an toàn, topic/partition/offset khi cần, schema/policy versions, retry count, broker location, app version và safe eventRef. Khi phải inspect raw để giải quyết sự cố, sử dụng **case-scoped break-glass approval và workspace hạn quyền**.

### 21.4. Mã hóa APM logs không thay minimization

Một logging service mã hóa dữ liệu vẫn có thể cho quá nhiều nhân viên hoặc vendor truy cập. Cần data labels, field masking, sampling policy, retention, access review và output redaction.

### 21.5. Metrics cardinality và privacy

Không dùng email/customer ID làm label metrics; vừa gây cardinality explosion vừa đưa PII vào TSDB. Dùng service, topic, schema, disposition, error class hoặc cohort hợp lệ.

## 22. Schema evolution: không để trường PII mới tự lan ra consumer

Message schemas cần được version/validate như API contracts. Một phiên bản mới có thể thêm `customerEmail`, `supportNote` hoặc nested fields mà consumer không cần.

### 22.1. Kiểm tra allowlist tại producer boundary

Serializer không nên nhận raw domain entity và tự serialize toàn bộ properties. Dùng explicit event DTO, nested field allowlist và test **unknown fields rejected/quarantined**, không chỉ “consumer ignore extra fields”.

### 22.2. Backward/forward compatibility khác privacy compatibility

Một Avro/JSON/Protobuf schema có thể backward-compatible về cấu trúc mà vẫn **thêm dữ liệu cá nhân ngoài purpose**. Schema registry compatibility checks không thay data owner approval và field classification.

### 22.3. Sensitive schema fields cần metadata riêng

Một data contract nên có annotation/registry mapping cho data class, purpose, consumer allowlist, retention, masking, source lineage và change approval. Không dựa vào tên field có chữ `email` để phát hiện mọi PII; free text, nested JSON và inferred data cũng có risk.

### 22.4. Enum/category có thể tiết lộ nhạy cảm

Một enum như `supportReason` có thể chứa các tình huống hiếm hoặc loại vấn đề riêng tư. Không coi mọi numeric/enum field là an toàn; review khả năng liên kết, inference và consumer purpose.

### 22.5. Contract testing phải theo actual serialized bytes

Một Java DTO có 3 trường nhưng framework tự thêm `traceBaggage`, object serializer hoặc envelope từ middleware có PII thì payload cuối vẫn có thể sai. Kiểm tra **value, key, headers và DLQ handler output** trên broker integration test, không chỉ unit test mapper.

## 23. Kiến trúc: enforce trước publish và trước side effect

Một kiến trúc giảm PII trong queue cần nhiều cổng kiểm soát, không chỉ producer mapper.

~~~mermaid
flowchart TD
    A["API/business command"] --> B["Trusted identity/tenant/purpose"]
    B --> C{"Authorized current scope?"}
    C -- "No/unknown" --> D["DENY / REVIEW"]
    C -- "Yes" --> E["Approved event DTO projection"]
    E --> F["Value + key + header schema gate"]
    F --> G["Safe transactional outbox"]
    G --> H["Broker with scoped ACL/TLS/retention"]
    H --> I["Consumer identity + purpose"]
    I --> J["Current state/deletion/version gate"]
    J --> K{"Still allowed/valid?"}
    K -- "Yes" --> L["Idempotent business action"]
    K -- "No/unknown" --> M["Suppress/restrict + safe disposition"]
    L --> N["ACK/offset by broker semantics"]
    H --> O["Bounded retry / restricted DLQ"]
    O --> J
    H --> P["Broker/backup/mirror copies"]
    L --> Q["Destination / vendor / derived data"]
    R["Data lineage/retention/holds"] --> G
    R --> H
    R --> O
    R --> Q
    S["Metadata-only evidence"] --> F
    S --> J
    S --> N
~~~

### 23.1. Producer gate

- Đúng workload identity và source record authorization.
- Purpose được duyệt và consumer recipient đã đăng ký.
- Payload fields/nested paths đúng allowlist.
- Message key/headers không chứa secret hoặc direct identifiers không cần.
- Data classification và source version được quản bằng metadata tin cậy.
- Schema/policy version hợp lệ, không có raw business DTO.
- Không tạo full DTO trong outbox rồi mới strip ở consumer.

### 23.2. Broker gate

- Per-workload account chỉ produce/consume topics được phép.
- Không mở anonymous/public read/list/export.
- Network, TLS, authentication và storage encryption theo risk.
- Retention/retry/DLQ/replication/archive đã inventory.
- Consumer groups và mirror destinations có owners.
- Quota, query/egress anomalies và access logging an toàn.
- Control plane operations (create/delete/purge/redrive) tách quyền.

### 23.3. Consumer gate

- Xác minh origin/schema và current purpose.
- Tenant/record scope không suy từ header không đáng tin.
- SourceVersion và current deletion/correction state được kiểm tra.
- Chỉ fetch fields đủ để hoàn thành action.
- Ngăn duplicate/stale side effects.
- Không log raw payload trong lỗi.
- Không forward original event đến broad DLQ/vendor ngoài scope.

### 23.4. Evidence phải tách các chiều

Một message có thể **PUBLISHED**, **CONSUMER_ACKED**, **BROKER_DISPOSAL_PENDING**, **DLQ_COPY_PRESENT** và **VENDOR_COPY_UNKNOWN** cùng lúc. Không gộp thành một cờ success rồi suy ra dữ liệu đã bị xóa.

## 24. YAML policy: PII trong queue

Schema dưới đây **minh họa cho tài liệu học**, không phải cấu hình có sẵn của Spring Kafka, RabbitMQ, SQS hay bất kỳ policy engine. Các references/version chỉ là ví dụ, không phải approval thực.

~~~yaml
policy_id: BOOKING_QUEUE_PII_MINIMIZATION_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: API và message
topic: PII trong queue
policy_version: 1
state: APPROVED_EXAMPLE

governance:
  data_owner_ref: team/booking-data
  business_purpose_owner_ref: team/booking-business
  producer_owner_ref: team/booking-api
  broker_owner_ref: team/platform-messaging
  consumer_owner_ref: team/reminder-service
  privacy_retention_authority_ref: team/privacy-records
  security_reviewer_ref: team/security
  missing_owner: RESTRICT_AND_ESCALATE

source:
  source_asset_registry_ref: BOOKING_DATA_ASSETS_V3
  classification_registry_ref: BOOKING_CLASSIFICATION_V4
  require_verified_actor_and_record_scope: true
  require_current_purpose: true
  unknown_classification: RESTRICT_AND_REVIEW

messages:
  allowed_events:
    - event_type: AppointmentConfirmed
      schema_version: 2
      purpose_ref: APPROVED_BOOKING_REMINDER
      message_mode: REFERENCE_ONLY
      allowed_payload_paths:
        - eventType
        - eventVersion
        - eventRef
        - appointmentRef
        - sourceVersion
        - occurredAt
      permitted_key_ref: OPAQUE_APPOINTMENT_REF
      permitted_headers:
        - schemaRef
        - traceRef
      disallowed_payload_paths:
        - customer.email
        - customer.phone
        - customer.fullName
        - customer.freeTextNotes
        - customer.marketingProfile
        - credentials
        - accessToken
      unknown_paths: REJECT_AND_REVIEW
  reject_raw_customer_dto: true
  reject_unapproved_free_text: true
  reject_sensitive_baggage_and_headers: true
  stable_identifier_remains_linkable: true
  content_validation_before_publish: true

broker:
  approved_resource_ref: messaging/booking-reminder-events
  approved_region_ref: BROKER_REGION_APPROVAL_V2
  access_policy_ref: BROKER_LEAST_PRIVILEGE_V3
  network_policy_ref: PRIVATE_BROKER_NETWORK_V2
  transport_security_ref: BROKER_TLS_IDENTITY_V2
  storage_encryption_ref: BROKER_STORAGE_ENCRYPTION_V2
  retention_policy_ref: BOOKING_MAIN_EVENT_RETENTION_V2
  backup_and_mirror_policy_ref: BROKER_COPY_LIFECYCLE_V2
  consumer_registry_ref: APPROVED_BOOKING_CONSUMERS_V3
  new_consumer_requires_review: true

outbox:
  data_contract_ref: BOOKING_MINIMAL_OUTBOX_V2
  source_transaction_version_required: true
  payload_minimized_before_write: true
  cleanup_policy_ref: BOOKING_OUTBOX_RETENTION_V2
  idempotent_publish_required: true
  no_raw_customer_snapshot: true

retry_and_dlq:
  bounded_retry_policy_ref: BOOKING_RETRY_POLICY_V3
  dlq_resource_ref: messaging/booking-restricted-dlq
  dlq_access_policy_ref: DLQ_BREAK_GLASS_V2
  dlq_retention_ref: BOOKING_DLQ_RETENTION_V2
  safe_error_code_only: true
  no_raw_exception_message_in_metadata: true
  recheck_current_policy_before_redrive: true
  no_unbounded_requeue: true
  quarantine_unknown_schema: true

consumer:
  workload_ref: service/reminder-worker
  purpose_ref: APPROVED_BOOKING_REMINDER
  trust_current_source_authorization: true
  require_source_version_or_freshness_review: true
  require_deletion_and_consent_policy_gate: true
  enforce_tenant_and_record_scope: true
  idempotency_ref: REMINDER_DELIVERY_IDEMPOTENCY_V2
  external_destination_ref: APPROVED_NOTIFICATION_PROVIDER_V2
  raw_message_logging: false
  unapproved_consumer: DENY

lifecycle:
  correction_and_deletion_ledger_ref: BOOKING_DATA_LIFECYCLE_V3
  suppress_stale_replays: true
  retry_retention_ref: BOOKING_RETRY_RETENTION_V2
  archive_retention_ref: BROKER_ARCHIVE_RETENTION_V2
  vendor_copy_policy_ref: REMINDER_VENDOR_DATA_HANDLING_V2
  source_delete_propagation_required: true
  unknown_copy: PARTIAL_WITH_OWNER_AND_REVIEW
  legal_hold_ref: DATA_HOLD_REGISTRY_V2

observability:
  metadata_only_audit: true
  allowed_audit_fields:
    - eventRef
    - eventType
    - schemaVersion
    - consumerRef
    - topicRef
    - policyVersion
    - errorCode
    - disposition
    - attemptCount
  no_raw_payload_or_secret_logging: true
  no_customer_email_as_metric_label: true
  audit_retention_ref: MESSAGING_AUDIT_RETENTION_V2

review_triggers:
  - new_event_schema_or_field
  - new_consumer_or_recipient
  - new_broker_region_or_replica
  - new_dlq_or_retry_topic
  - new_cdc_connector_or_vendor
  - change_in_retention_or_backup_policy
  - source_data_classification_change
  - correction_or_deletion_incident
  - unexpected_raw_pii_in_trace_or_export
  - high_volume_replay_or_redrive
~~~

### 24.1. YAML không thay enforcement

Một cờ raw_message_logging=false không ngăn exception handler của framework in full payload. Phải kiểm thử **serialized bytes, headers, broker ACL, log sink, DLQ output và external delivery**.

### 24.2. Không gắn TTL tùy ý

Các retention references phải liên kết policy thật theo mục đích/nghĩa vụ. Time/size settings, cleanup và backups có semantics riêng. Không tự cho 24 giờ, 7 ngày là thời hạn pháp lý mặc định.

### 24.3. Không lạm dụng exception

Ngoại lệ gửi raw PII cho support/debug cần purpose, owner, recipient, duration, approval và audit cụ thể. “Temporary exception” không expiry làm hỏng toàn bộ chính sách.

## 25. JSON: event contract và DLQ metadata

### 25.1. Event contract registry

~~~json
{
  "contractRef": "appointment-confirmed-reference-v2",
  "eventType": "AppointmentConfirmed",
  "eventVersion": 2,
  "purposeRef": "APPROVED_BOOKING_REMINDER",
  "sourceAssetRef": "booking/appointments",
  "classificationRef": "LINKABLE_INTERNAL_REFERENCE",
  "allowedConsumerRefs": [
    "reminder-worker"
  ],
  "payloadFields": [
    "eventType",
    "eventVersion",
    "eventRef",
    "appointmentRef",
    "sourceVersion",
    "occurredAt"
  ],
  "allowedHeaders": [
    "schemaRef",
    "traceRef"
  ],
  "disallowedFields": [
    "customerEmail",
    "phoneNumber",
    "freeTextNotes",
    "accessToken"
  ],
  "unknownFieldBehavior": "REJECT",
  "sourceStatePolicyRef": "CURRENT_AUTHORIZATION_AND_VERSION_V2",
  "mainRetentionRef": "BOOKING_MAIN_EVENT_RETENTION_V2",
  "retryRetentionRef": "BOOKING_RETRY_RETENTION_V2",
  "dlqRetentionRef": "BOOKING_DLQ_RETENTION_V2",
  "policyVersion": 4
}
~~~

### 25.2. Safe DLQ/error metadata

~~~json
{
  "eventRef": "event-demo-009",
  "originalEventType": "AppointmentConfirmed",
  "schemaVersion": 2,
  "consumerRef": "reminder-worker",
  "safeTopicRef": "booking-events",
  "attemptNumber": 3,
  "errorCode": "CONTACT_SOURCE_TEMPORARILY_UNAVAILABLE",
  "disposition": "RESTRICTED_RETRY_PENDING",
  "payloadIncludedInErrorMetadata": false,
  "reviewOwnerRef": "team/reminder-operations",
  "policyVersion": 4
}
~~~

**Quan trọng:** Nhiều DLQ của broker/framework mặc định **chứa nguyên original message**; JSON này chỉ đại diện **safe metadata projection** của thiết kế do ứng dụng kiểm soát. Không coi error record metadata là bằng chứng đã loại PII khỏi DLQ thật nếu original payload còn.

### 25.3. EventRef vẫn cần phân quyền

Một eventRef có thể liên kết tới booking/customer qua registry nội bộ. Opaque reference giảm lộ trực tiếp nhưng vẫn cần ACL, consumer scope và retention.

## 26. SQL: outbox tối thiểu và consumer inbox

Ví dụ PostgreSQL quản message metadata và payload đã được phê duyệt.

~~~sql
CREATE TABLE messaging_outbox (
    event_ref TEXT PRIMARY KEY,
    event_type TEXT NOT NULL,
    schema_version INTEGER NOT NULL,
    source_asset_ref TEXT NOT NULL,
    source_version BIGINT NOT NULL,
    scope_ref TEXT NOT NULL,
    purpose_ref TEXT NOT NULL,
    classification_ref TEXT NOT NULL,
    payload_minimal JSONB NOT NULL,
    state TEXT NOT NULL,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL,
    published_at TIMESTAMPTZ
);

CREATE TABLE messaging_consumer_inbox (
    consumer_ref TEXT NOT NULL,
    event_ref TEXT NOT NULL,
    source_version BIGINT NOT NULL,
    disposition TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (consumer_ref, event_ref)
);

CREATE TABLE messaging_lifecycle_barrier (
    scoped_record_ref TEXT PRIMARY KEY,
    current_policy_version BIGINT NOT NULL,
    current_source_version BIGINT NOT NULL,
    current_disposition TEXT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL
);
~~~

Schema **giáo dục**, chưa có đầy đủ indexes, partitioning, tenant RLS, relay lease, retention/holds và secure identity. Các refs còn khả năng liên kết người dùng; tables cần bảo vệ theo classification.

### 26.1. Ghi outbox trong cùng business transaction

~~~sql
-- Giả định app đã xác minh identity, tenant và record scope.
BEGIN;

UPDATE appointments
SET status = 'CONFIRMED',
    source_version = source_version + 1
WHERE appointment_id = :verified_appointment_ref
  AND tenant_id = :verified_tenant_id
  AND status = 'PENDING';

-- App phải xác minh UPDATE thành công và lấy version mới
-- trong cùng transaction trước khi INSERT outbox.
INSERT INTO messaging_outbox (
    event_ref, event_type, schema_version,
    source_asset_ref, source_version, scope_ref,
    purpose_ref, classification_ref, payload_minimal,
    state, created_at, updated_at
) VALUES (
    :server_issued_event_ref, 'AppointmentConfirmed', 2,
    :source_asset_ref, :verified_source_version, :verified_scope_ref,
    'APPROVED_BOOKING_REMINDER', 'LINKABLE_INTERNAL_REFERENCE',
    CAST(:payload_minimal_json AS JSONB),
    'PENDING', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
);

COMMIT;
~~~

Ví dụ không tự bảo đảm tính nhất quán nếu UPDATE ảnh hưởng 0 rows, app lấy sourceVersion sai hoặc concurrently retry. Production cần affected-row checks, locking/concurrency control và idempotency.

### 26.2. Relay worklist

~~~sql
SELECT
    event_ref,
    event_type,
    schema_version,
    source_version,
    purpose_ref,
    payload_minimal
FROM messaging_outbox
WHERE state IN ('PENDING', 'RETRYABLE')
ORDER BY created_at
LIMIT :approved_batch_size;
~~~

Đây **chưa phải queue worker production**: nhiều relay cần coordination/locking (ví dụ FOR UPDATE SKIP LOCKED trong transaction phù hợp), lease, retry/backoff, poison handling và publish confirmation. Không mark SENT trước broker ack theo semantics đã kiểm tra.

### 26.3. Audit outbox chỉ dùng metadata

~~~sql
SELECT
    event_ref,
    event_type,
    purpose_ref,
    state,
    attempt_count,
    created_at,
    updated_at
FROM messaging_outbox
WHERE state IN ('FAILED', 'RETRYABLE', 'PENDING')
ORDER BY created_at;
~~~

Không in payload_minimal vào common dashboards. Dù tối giản, payload vẫn có thể chứa linkable identifiers.

### 26.4. Inbox không tự cho end-to-end exactly once

Inbox giúp dedup eventRef theo consumer nhưng phải xử lý business state trong transaction phù hợp và external side effects có idempotency/reconciliation riêng. Nếu gửi email trước khi ghi inbox rồi crash có thể gửi lại; nếu ghi trước rồi provider fail có thể mất action.

### 26.5. Lifecycle barrier cần retention riêng

Ledger/version guard ngăn stale replay; bản thân scoped_record_ref vẫn có thể liên kết đến cá nhân. Data owner phải xác định thời hạn, giới hạn quyền và deletion workflow cho ledger, không giữ vô hạn chỉ vì cần chống replay.

## 27. Spring Boot producer: định nghĩa DTO thay vì publish Customer

Đây là **Java skeleton cho Spring Boot**, không phải ứng dụng chạy độc lập; các interfaces domain giả định phải triển khai và test thật.

~~~java
public record AppointmentConfirmedEvent(
        String eventType,
        int eventVersion,
        String eventRef,
        String appointmentRef,
        long sourceVersion,
        Instant occurredAt
) {}

@Service
public final class BookingEventService {

    private final BookingAuthority bookingAuthority;
    private final BookingRepository bookingRepository;
    private final ApprovedMessageContract messageContract;
    private final MinimalOutboxRepository outbox;

    public BookingEventService(
            BookingAuthority bookingAuthority,
            BookingRepository bookingRepository,
            ApprovedMessageContract messageContract,
            MinimalOutboxRepository outbox) {
        this.bookingAuthority = bookingAuthority;
        this.bookingRepository = bookingRepository;
        this.messageContract = messageContract;
        this.outbox = outbox;
    }

    @Transactional
    @PreAuthorize("hasAuthority('booking:confirm')")
    public String confirmAppointment(
            Authentication principal,
            String appointmentRef) {

        VerifiedBookingScope scope =
                bookingAuthority.requireCurrent(
                        principal,
                        appointmentRef,
                        "APPROVED_BOOKING_REMINDER"
                );

        BookingCommitResult changed =
                bookingRepository.confirmWithinScope(scope);

        AppointmentConfirmedEvent event =
                new AppointmentConfirmedEvent(
                        "AppointmentConfirmed",
                        2,
                        changed.serverIssuedEventRef(),
                        changed.appointmentRef(),
                        changed.newSourceVersion(),
                        changed.committedEventTime()
                );

        // Contract kiểm tra fields, schema, purpose,
        // key/header policy và data classification.
        messageContract.requireApproved(event, scope);

        // Không ghi CustomerDTO/email/phone/notes vào outbox.
        // Business mutation và outbox dùng cùng transaction.
        outbox.appendMinimal(event, scope.safeScopeRef());

        return event.eventRef();
    }
}
~~~

### 27.1. Các thành phần bắt buộc phải triển khai

- Authentication/authorization và tenant/record scope đáng tin.
- Data owner purpose/consumer approval.
- Database transaction thật cho business row và outbox.
- Unique eventRef/version và concurrency/idempotency.
- Contract/serializer test actual message value, key và headers.
- Outbox ACL/retention và trusted relay.
- Secure broker identity, topic/queue permissions, network/TLS.
- No raw payload logging và downstream copy inventory.

Một annotation `@Transactional` không làm broker publish atomically trong ví dụ: publish diễn ra **sau** qua relay riêng.

### 27.2. Không serialize raw business DTO

Một class `CustomerDTO` có thể thêm `secondaryEmail` về sau. Nếu KafkaTemplate gửi nguyên object, một serializer có thể tự mở rộng payload. Explicit event record + strict output contract giúp tránh bất ngờ từ schema drift.

### 27.3. Tenant/record scope không đến từ header do client gán

Producer tạo event sau khi `BookingAuthority` đã xác minh actor, record và purpose. Consumer vẫn cần kiểm current state, không mặc định message từ broker là chứng cứ business authorization đầy đủ.

## 28. Spring Boot consumer: xác minh trước side effect

Consumer dùng reference-only event, query current source/policy và hạn chế logging.

~~~java
@Component
public final class ReminderEventConsumer {

    private final ReminderPolicyAuthority policy;
    private final ReminderIdempotencyService idempotency;
    private final AuthorizedReminderDispatcher dispatcher;
    private final SafeConsumerAudit audit;

    public ReminderEventConsumer(
            ReminderPolicyAuthority policy,
            ReminderIdempotencyService idempotency,
            AuthorizedReminderDispatcher dispatcher,
            SafeConsumerAudit audit) {
        this.policy = policy;
        this.idempotency = idempotency;
        this.dispatcher = dispatcher;
        this.audit = audit;
    }

    @KafkaListener(
        topics = "booking-reminder-events",
        groupId = "approved-reminder-worker"
    )
    public void onEvent(AppointmentConfirmedEvent event) {

        // Schema/error handlers phải chặn fields ngoài contract.
        policy.requireTrustedContract(event);

        CurrentReminderDecision decision =
                policy.requireCurrentPermittedReminder(
                        event.appointmentRef(),
                        event.sourceVersion(),
                        "APPROVED_BOOKING_REMINDER"
                );

        if (decision.isSuppressedOrExpired()) {
            audit.recordMetadataOnly(
                    event.eventRef(),
                    "SUPPRESSED_BY_CURRENT_POLICY"
            );
            return;
        }

        if (idempotency.alreadyCompleted(
                event.eventRef(),
                decision.actionRef())) {
            return;
        }

        // Dispatcher kiểm soát recipient/purpose và có
        // idempotency/reconciliation riêng với provider.
        dispatcher.sendApprovedReminder(decision);

        idempotency.recordCompletion(
                event.eventRef(),
                decision.actionRef());
        audit.recordMetadataOnly(
                event.eventRef(),
                "ACTION_COMPLETED"
        );
    }
}
~~~

### 28.1. Ví dụ chưa bảo đảm exactly-once external delivery

Giữa `sendApprovedReminder` và `recordCompletion` có crash window. Khi retry, email có thể gửi trùng; ghi completion trước send lại có rủi ro mất action. Production cần state machine, provider idempotency nếu hỗ trợ, bounded retry, reconciliation và business policy cho duplicates/unknown.

### 28.2. ACK/offset phụ thuộc container config

Ví dụ không tự quản manual acknowledgment. Spring Kafka acknowledgment/commit behavior phụ thuộc listener container, error handler, transaction và config. Cần integration test lúc throw/suppress/timeout/restart, không tự suy return là broker erased.

### 28.3. Dead letter handler có thể copy original payload

Một số framework tạo DLT record với original key/value/headers và thêm error metadata. Kiểm tra `DeadLetterPublishingRecoverer`, serializer và header behavior theo phiên bản; DLQ có classification/ACL/retention riêng. Nếu yêu cầu metadata-only DLQ, phải thiết kế/kiểm thử **actual transformation**, không chỉ log errorCode.

### 28.4. Stale version và current authorization

Nếu event sourceVersion 19 nhưng source hiện version 22, action có thể phải suppress, coalesce hoặc lấy authorized current state tùy purpose. Không lấy email cũ từ replay rồi gửi vì event từng hợp lệ khi publish.

### 28.5. DLQ content là untrusted data

Poison message có thể chứa cấu trúc bất thường, untrusted fields hoặc payload cố lừa workflow. Redrive phải kiểm origin/schema/tenant/version/current rights; không thực thi mệnh lệnh từ string trong message.

## 29. Pseudocode: publish, retry, redrive và deletion

~~~text
publishMinimalEvent(actor, recordRef, purpose):
    principal = authenticate(actor)
    source = sourceRegistry.requireAuthorized(principal, recordRef, purpose)
    contract = eventContracts.requireApproved(purpose, source.classification)

    payload = contract.projectApprovedFields(source)
    key = contract.makeApprovedOpaqueRoutingKey(source)
    headers = contract.buildSafeHeadersWithoutSecrets()

    if anyUnknownFieldOrUnauthorizedRecipient(payload, key, headers):
        return DENY("UNAPPROVED_MESSAGE_CONTENT")

    writeBusinessChangeAndMinimalOutboxInOneTransaction(
        source, payload, contract.version
    )
    return ACCEPTED_WITH_EVENT_REF

consumeMinimalEvent(event, workload):
    verifyTrustedWorkloadAndEventOrigin(workload, event)
    schema = eventContracts.requireCurrentAcceptedVersion(event)
    rights = currentAuthority.requireConsumerPurpose(workload, schema.purpose)
    state = authoritativeSource.requireCurrentScopedState(
        event.recordRef, rights
    )

    if state.deletedOrRestricted or event.sourceVersion is staleForbidden:
        auditSafeMetadata("SUPPRESSED_STALE_OR_RESTRICTED")
        return DISPOSITION_SUPPRESSED

    if state.holdOnly and businessUseNotPermitted:
        return DISPOSITION_RESTRICTED

    if inbox.seenValidAction(event.eventRef, workload):
        return ALREADY_HANDLED

    action = prepareIdempotentSideEffect(state, schema)
    result = executeWithApprovedRecipient(action)
    recordOutcomesWithoutPayload(result)
    return SUCCESS_OR_UNKNOWN_BY_PROVENANCE

handleFailure(event, failure):
    reason = sanitizeErrorToCode(failure)

    if transient and retryBudgetAvailable and purposeStillValid:
        enqueuePolicyBoundRetry(event.safeRef, reason)
    else:
        quarantineInRestrictedDeadLetterLifecycle(event, reason)

    neverPublishRawStackTraceOrSecretAsHeader()
    reportPerLocationCopyInventory()

redriveDeadLetter(caseApproval):
    requireAuthorizedOperatorAndScopedApproval(caseApproval)
    event = restrictedDlq.loadBySafeReference(caseApproval.eventRef)
    verifyActualPayloadSchemaTenantProducerAndPurpose(event)
    verifySourceVersionDeletionLedgerAndAllowedRecipient(event)
    if staleOrUnauthorized:
        suppressAndDispositionUnderRetentionPolicy(event)
    else:
        reenqueueWithBoundedIdempotencyAndAudit(event)

onCorrectionOrDeletion(recordRef, changeVersion):
    commitAuthoritativeSourceChange(changeVersion)
    updateTrustedCurrentPolicyOrDeletionLedger(changeVersion)
    blockStaleSensitiveConsumerActions()
    notifyDerivedStoresVendorsAndCacheOwnersForCleanup()
    reviewBrokerRetryDlqAndBackupCopiesUnderActualConstraints()
    recordScopedVerificationAndUnknowns()
~~~

### 29.1. Hai quyền độc lập

Producer quyết định **fields được phép phát**, consumer quyết định **action còn được phép thực hiện**. Broker ACL không quyết định đầy đủ business purpose.

### 29.2. Không biến DLQ thành API lấy raw data

`loadBySafeReference` phải hạn quyền và audit. Operator thông thường chỉ cần metadata. Raw inspection có thể phải qua case approval và môi trường hạn chế.

### 29.3. Broker log chưa xóa vẫn cần suppression

Khi PII vẫn còn trong log theo retention, consumer có thể bị chặn tiếp tục sử dụng sai. Đó là **USE_RESTRICTED** chứ không phải **ERASED**; báo riêng những bản chờ disposal.

## 30. Broker-specific checklist và giới hạn cấu hình

### 30.1. Kafka

- Topic classification, consumer groups và ACL.
- Keys/headers không chứa unnecessary direct PII.
- Topic retention time/size, segment cleanup.
- Cleanup policy `delete`, `compact` hoặc kết hợp đúng thiết kế.
- Tombstone, compaction delay và historic records.
- Producer retry/transaction/consumer offset và replays.
- Replication factor, mirroring, cross-region.
- DLT/retry topics và error serializer.
- CDC/Connect tasks, bootstrap snapshots.
- Backup/archive, metadata-only log, schema versions.

### 30.2. RabbitMQ

- Exchanges/queue bindings/consumer identities.
- Durable queue, persistent message và queue-type behavior.
- ACK/NACK/requeue.
- Message/queue TTL, dead-letter policies và expiration.
- Quorum replicas, disk persistence, backups.
- Retry loops và poison handling.
- Monitoring/admin UI privileges vs raw message browse.

### 30.3. SQS và managed queues

- IAM send/receive/delete/purge/redrive scoped roles.
- Queue encryption, KMS access và TLS.
- Body/attributes/group/deduplication IDs.
- Visibility timeout, redelivery và DeleteMessage.
- DLQ redrive, age/retention semantics theo queue type.
- Account/region/cross-region policy và vendor logging.
- Retention/disposal claims theo evidence/provider semantics.

### 30.4. Không chép config giữa các brokers

Kafka consumer commit, RabbitMQ ACK và SQS DeleteMessage có ngữ nghĩa khác nhau. TTL, payload visibility, replay và backup khác nhau. Chỉ nhận bảo đảm từ **đúng broker/version/config và integration tests**.

### 30.5. Managed service default không tự là retention hợp lệ

Owner cần biết current config và giới hạn, các alternatives, backup policy, admin access và thời gian xóa có thể xác minh. Không dùng giá trị mặc định do cloud vendor đặt làm quy định tổ chức.

## 31. Evidence: đã dọn tới đâu và còn bản sao ở đâu?

| Vị trí | Evidence có thể dùng | Không suy ra |
|---|---|---|
| Producer payload | Serialized contract test | Consumers không log payload |
| Outbox | Scoped row cleanup/status | WAL/backups đã erased |
| Kafka topic | Segment/retention evidence trong scope | ACK = delete |
| Compacted topic | Tombstone/compaction progress | Secure erase tức thời |
| RabbitMQ queue | Queue/ACK/disposal semantics | Không có backup/log copy |
| SQS queue | API/disposition evidence | Toàn downstream đã xóa |
| Retry/DLQ | Per-message disposition/retention | Main expiry dọn DLQ |
| Consumer cache | Purge/version verification | Broker data cũng hết |
| Analytics/search | Dataset/index verification | Model weights tự quên |
| Vendor | Contractual attestation | ACK request là verify erase |
| Backup/snapshot | Policy/restore guard tests | Per-record immediate deletion |
| Audit/APM | Metadata-only inspection/expiry | Encryption cho phép log raw PII |

### 31.1. Status đa chiều

~~~json
{
  "eventRef": "event-demo-009",
  "sourceState": "CORRECTED",
  "consumerUseState": "SUPPRESSED_STALE",
  "mainBrokerState": "RETENTION_PENDING",
  "retryQueueState": "VERIFIED_ABSENT_FOR_SCANNED_SCOPE",
  "deadLetterState": "CLEANUP_PARTIAL",
  "vendorCopyState": "UNKNOWN",
  "backupCopyState": "RETAINED_UNDER_APPROVED_BACKUP_POLICY",
  "overallDeletionClaim": "PARTIAL_WITH_LIMITATIONS",
  "policyVersion": 4
}
~~~

### 31.2. Không dùng “empty queue” làm bằng chứng toàn hệ

Queue count 0 có thể do message invisible/inflight, consumer chuyển nó sang nơi khác hoặc quyền quan sát thiếu. Một DLQ trống không chứng minh backup/replica/vendor copies biến mất; verification method phải nêu actor, scope và thời điểm.

### 31.3. Record disposal và quyền sử dụng là độc lập

Một Kafka message còn trong segment do retention nhưng consumer bị policy gate chặn là **không còn được dùng sai**; kiểm soát hữu ích đó không chứng minh raw bytes đã erased.

### 31.4. Evidence không được sao chép payload

Audit nên giữ event/policy/consumer/verification references, error categories và outcomes, không export full raw DLQ để minh họa. Khi raw inspection bắt buộc có case-scoped controls và approved disposal.

## 32. Threat model: PII trong queue bị lộ bằng những cách nào?

Threat model cần ghi **asset, actor, trust boundary, data flow, purpose, threat/accidental failure, controls và residual risk**. Không chỉ tìm kẻ xấu: một retry handler vô tình log body cũng tạo exposure.

| Kịch bản | Nguyên nhân | Tác động | Kiểm soát |
|---|---|---|---|
| Full CustomerDTO vào domain event | Serialize nguyên entity | Nhiều services nhận PII thừa | Explicit minimal DTO |
| Email trong Kafka key | Partition theo address | Stable cross-topic identity | Opaque scoped routing key |
| Token trong message header | Forward HTTP headers | Credential leak | Strict header allowlist |
| PII trong trace baggage | Automatic propagation | Lan sang APM/vendor | Safe trace context |
| Wrong tenant message | Untrusted tenantId | Cross-tenant side effects | Current trusted scope |
| Broad consumer ACL | Shared read-all role | Bulk topic export | Least privilege |
| New consumer được cấp toàn topic | Không review backlog | Historical PII sharing | Consumer purpose approval |
| Topic mirror sang vùng khác | DR configuration | Unreviewed transfer | Region/vendor registry |
| Broker backup public | Storage ACL sai | Full data copy exposed | Backup access/security |
| DLQ chứa original raw JSON | Default error handler | PII tồn lâu | Restricted DLT/metadata policy |
| Exception message chứa raw note | Debug pattern | Log/issue leak | Safe error codes |
| Infinite retry | No bounded policy | Long PII lifetime | Deadline/owner/quarantine |
| Replay event sau delete | Offset reset | Reappearance/wrong email | Deletion ledger/version gate |
| Old event overrides new data | Out-of-order processing | Stale PII restored | SourceVersion monotonic guard |
| CDC before image | Changelog default | Old email disclosed | Producer-side filtering |
| CDC bootstrap snapshot | Full table transfer | Mass exposure | Snapshot/source scope review |
| Hash stable customer ID | Pseudonym misunderstood | Linkage attacks | Key/purpose scope |
| Metrics label dùng email | Debug convenience | PII in TSDB | Low-cardinality safe labels |
| Outbox stores raw entity | “Reliable publish” shortcut | Database copy ngoài scope | Minimal outbox payload |
| DLT operator UI mở raw | Over-privileged ops | Insider/accidental read | JIT break-glass access |
| Consumer ignores unknown field | Forward serializer rộng | Schema drift exposure | Strict producer contract |
| Topic compaction mistaken for delete | Async compaction | False deletion evidence | Scope-limited verification |
| Consumer commit mistaken for purge | Offset semantics sai | Old data retrievable | Broker lifecycle awareness |
| SQS visibility mistaken for delete | Redelivery semantics | Duplicate processing/PII | Correct ack/delete workflow |
| RabbitMQ requeue loop | Poison message | Long-lived copies/log spam | Bounded retries |
| Broker encryption considered enough | Focus on transport | Authorized over-sharing | Purpose/minimization |
| Source revoke during retry | Stale approval | Unauthorized action | Re-evaluation before effect |
| Provider timeout after send | Missing outcome | Repeated external sends | Idempotency/reconciliation |
| Backup restore replays tombstone-old data | Stale snapshot | Deleted PII revived | Restore current policy ledger |
| AI provider receives support raw | Purpose creep | Inferred sensitive exposure | Pre-ingest projection |
| Log retention longer than source | Blind observability | Unneeded PII copies | Metadata-only logging |
| Topic type change | New broker semantics | TTL/cleanup assumptions wrong | Config regression tests |
| Legal hold ignored by purge | Bulk operations | Evidence destroyed | Hold-aware disposal |
| Secret in DLQ original payload | Default exception path | Credential exposure | Safe DLQ plus rotation incident |
| Vendor ACK used as proof deleted | Unsupported claim | Compliance evidence wrong | Per-recipient attestation |
| Partition key leaks identity | User-driven routing | Metadata disclosure | Stable opaque names with lifecycle |
| Queue export to test environment | Production fixture reuse | PII at CI/dev | Synthetic data controls |
| Unowned broker mirror | Missing inventory | Unknown copy | Discovery/owner workflow |

### 32.1. Rủi ro theo mỗi trường và toàn envelope

Một value chỉ có `appointmentRef` có thể ít trực tiếp hơn email, nhưng nếu key, baggage hoặc error envelope vẫn chứa email, **message thực tế không tối thiểu**. Kiểm tra toàn envelope và các biến thể retry/DLT.

### 32.2. Không tự suy sự cố từ khả năng đọc

Một ACL cấp quyền rộng là exposure risk; có thật sự bị đọc ngoài scope hay không cần log/audit/network evidence. Không tự báo toàn bộ khách đã bị lộ, và cũng không khẳng định không lộ nếu logging thiếu.

### 32.3. Redrive và restore là hành động rủi ro cao

Operator có thể phục hồi hàng triệu records vào một hệ consumer mới. Replay phải có purpose, scope, owner, limit, current policy check và downstream monitoring; không coi “chỉ chạy lại messages” là hoạt động không có data transfer.

## 33. Bộ kiểm thử PII trong queue — 100 tình huống

Test bằng **dữ liệu synthetic, tenant giả, broker/test topics và provider giả được phê duyệt**. Không dump raw production payload vào CI. Mỗi PASS cần nêu môi trường và phạm vi, tránh suy từ sandbox sang production.

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| T01 | Producer chưa xác thực | Không publish |
| T02 | Actor không có purpose tương ứng | DENY |
| T03 | Tenant A gửi record tenant B | DENY |
| T04 | Client tự khai tenantId | Không tạo quyền |
| T05 | Consumer mới không approved purpose | Không được cấp ACL |
| T06 | Service account dùng read-all topics | Least privilege fail |
| T07 | Monitoring account browse raw payload | DENY |
| T08 | Operator có quyền restart nhưng đòi raw DLQ | Need separate approval |
| T09 | Topic bị tạo trong region chưa duyệt | Policy gate block |
| T10 | Kafka mirror mới không có recipient registry | Review |
| T11 | Producer gửi full CustomerDTO | Contract fail |
| T12 | Value event chứa contact_email ngoài allowlist | Reject |
| T13 | Payload chứa phone trong nested JSON | Reject |
| T14 | Message key là email | Reject |
| T15 | Partition key dùng stable advertising ID | Linkability review |
| T16 | Header chứa access token | Reject/incident |
| T17 | Header chứa raw customer name | Reject |
| T18 | Trace baggage có email | Safe tracing test fail |
| T19 | Topic name chứa user email | Resource naming policy fail |
| T20 | EventRef có thể truy user qua registry | Treat as linkable ref |
| T21 | Hashed email được gọi anonymous | Claim rejected |
| T22 | Free-text note chứa PII không rõ schema | Restrict/review |
| T23 | Producer thêm secondaryEmail sau schema change | Unknown field rejected |
| T24 | Consumer ignores unknown fields nhưng raw broker payload chứa PII | Producer gate fail |
| T25 | Serializer tự gắn request metadata | Actual envelope test fails |
| T26 | Old event schema không còn được approved | Review/restrict old version |
| T27 | Before-image CDC chứa old email | Filtering/privacy review |
| T28 | CDC source thêm nhạy cảm field | Connector schema drift alert |
| T29 | CDC snapshot toàn customers không cần | Scope/minimization fail |
| T30 | Logical tombstone vẫn giữ raw key | Key classification test |
| T31 | Outbox full raw customer JSON | Fail |
| T32 | Outbox minimal nhưng logging raw payload | Logging fail |
| T33 | Outbox row publish rồi relay crash | Duplicate handled safely |
| T34 | Relay ACK broker trước khi mark published | Idempotent retry |
| T35 | Relay mark published trước broker receive | Reliability test fail |
| T36 | Consumer nhận duplicate eventRef | Idempotent business effect |
| T37 | External email send thành công nhưng client timeout | UNKNOWN/reconcile, no blind repeat |
| T38 | Inbox record được ghi trước khi provider fail | No permanent lost action by design |
| T39 | Provider không hỗ trợ idempotency | Bounded/reconciled delivery |
| T40 | Event v19 tới sau v21 | Stale event suppressed |
| T41 | Source delete v22 nhưng upsert v20 tới sau | No reappearance |
| T42 | Producer eventTime từ client giả | Trusted version/time semantics |
| T43 | Consumer chỉ tin header policyApproved | Current authority required |
| T44 | Notification preference vừa bị revoke | No stale reminder action |
| T45 | Contact email vừa sửa, event cũ còn trong broker | Current authorized recipient |
| T46 | Consumer source lookup gặp outage | Fail safely/retry within purpose |
| T47 | Consumer dùng arbitrary SQL không tenant scope | DENY/test fail |
| T48 | Cùng topic nhiều tenants, consumer credentials rộng | Partition/ACL review |
| T49 | DLQ đa tenant có raw browse UI | Segregation/authorization fail |
| T50 | Business event có embedded credentials | Reject + secret incident handling |
| T51 | Kafka consumer offset committed | Không gọi payload deleted |
| T52 | Kafka topic log retention hết nhưng segment còn | Scoped disposal pending |
| T53 | Kafka compacted topic còn old record | Do not claim immediate erase |
| T54 | Tombstone được gửi nhưng backup còn raw | Deletion PARTIAL |
| T55 | Key bị compaction nhưng analytics cache vẫn giữ | Downstream review |
| T56 | Kafka partition replica khác vùng | Region/retention review |
| T57 | RabbitMQ ACK success | Không claim all copies erased |
| T58 | RabbitMQ NACK requeue loop | Bounded retry/poison policy |
| T59 | RabbitMQ DLX forward raw body | DLQ is sensitive |
| T60 | RabbitMQ TTL expired nhưng DLQ nhận original | Separate retention check |
| T61 | SQS ReceiveMessage không DeleteMessage | Message may redeliver |
| T62 | SQS visibility timeout hết khi job đang chạy | Duplicates handled |
| T63 | SQS DeleteMessage thành công | Do not claim vendor/log erase |
| T64 | SQS DLQ retention assumptions sai theo queue type | Config-specific tests |
| T65 | SQS redrive role quá rộng | IAM deny/review |
| T66 | SQS queue attributes có raw email | Metadata minimization |
| T67 | Message lỗi vào retry topic không có owner | Restrict/escalate |
| T68 | DLQ giữ PII lâu hơn policy | Retention review |
| T69 | Exception handler lưu raw payload trong stack trace | Logging fail |
| T70 | Retry handler ghi record.value trong logs | Logging fail |
| T71 | Error envelope chứa original Authorization header | Reject/rotate as needed |
| T72 | DLT serializer sao chép raw headers | Restricted/dedicated controls |
| T73 | Operator paste raw DLQ vào ticket | Incident containment/training |
| T74 | Poison message được redrive chưa approval | Deny |
| T75 | Replay offset toàn topic sau consent revoke | Current policy suppress |
| T76 | Replay historical event qua consumer mới | Consumer purpose review |
| T77 | Restore Kafka topic từ backup cũ | Deletion/version policy reapply |
| T78 | Broker archive chứa old deleted email | Evidence PARTIAL |
| T79 | Consumer cache vẫn dùng stale contact | Version/invalidation fail |
| T80 | BI warehouse re-import deleted records | Ledger guard |
| T81 | AI/RAG index giữ chunk từ old support note | Downstream deletion review |
| T82 | Embedding được coi anonymous | Classification challenge |
| T83 | Vendor nhận raw event ngoài data schedule | Transfer policy fail |
| T84 | Cloud DLP scanner giữ original message sample | New processor lifecycle |
| T85 | Broker cluster endpoint public | Network policy fail |
| T86 | Broker TLS thiếu peer verification | Connection test fail |
| T87 | Consumer workload dùng broker admin credential | Least privilege fail |
| T88 | KMS rotation được gọi secure deletion | False-claim test |
| T89 | Unapproved broker snapshot shared account | Storage access incident |
| T90 | Backup restore consumer DLQ redrives mọi event | Policy/approval gate |
| T91 | Audit dùng email làm metric label | Privacy/cardinality fail |
| T92 | Tracing captures customer IDs in baggage | Sanitization fail |
| T93 | Debug sampling log full request/response | Logging policy fail |
| T94 | Empty DLQ được coi mọi copies gone | Reject ungrounded claim |
| T95 | Verifier không quyền xem protected broker topic | UNKNOWN not VERIFIED |
| T96 | Legal hold active nhưng janitor purge | Hold-aware block |
| T97 | Data retention-only bị AI consumer xử lý | Purpose gate denies |
| T98 | Test chỉ kiểm Kafka main topic, bỏ retry/DLQ | Coverage PARTIAL |
| T99 | Test dùng production PII fixtures trong CI | Synthetic policy fail |
| T100 | Consumer ACK, broker archive, vendor copy vẫn tồn | Multi-dimensional status PARTIAL |

### 33.1. Phân lớp tests

**Policy tests:** purpose, classification, actor, consumer, tenant, allowed field/key/header, retention và recipient.

**Serializer/schema tests:** actual bytes, nested JSON, new fields, trace headers, error envelope và DLT serialization.

**Broker integration tests:** ACL/TLS, Kafka retention/compaction/offset, RabbitMQ ACK/NACK/TTL/DLX, SQS visibility/delete/redrive.

**Workflow tests:** outbox/relay crash, consumer duplicate, ordering, sourceVersion, consent/correction/delete, provider timeout, idempotency.

**Lifecycle tests:** DLQ/retry, backups/archive, vendor copies, restore, replay, holds và data lineage.

### 33.2. Bằng chứng của một test có giới hạn

~~~text
TEST_ID: T45
ENVIRONMENT: isolated-reminder-messaging-test
DATA: synthetic booking, contact.demo@example.test
SOURCE_VERSION: 22
STORED_EVENT_VERSION: 19
EXPECTED: outdated recipient not used after correction
OBSERVED: current-state gate suppressed stale payload
RESULT: PASS_FOR_STAGED_CONSUMER_VERSION_GATE
LIMITATIONS: production provider, broker archives and backups not inspected
~~~

Không gọi một test consumer PASS là bằng chứng toàn bộ PII đã được xóa vật lý khỏi topic, DLQ, log và vendor.

### 33.3. Negative tests cần nhiều actors

Thử với producer không phép, consumer role read-all, tenant sai, operator chỉ có monitoring permission, DLQ redrive actor chưa approved và workflow khi provider timeout. Không tự gửi message chứa PII thật để “chứng minh người không phép có thể đọc”.

### 33.4. Synthetic data có thể kiểm tra PII leak

Dùng email ở miền .test, số điện thoại/ID giả, free-text giả có mẫu nhạy cảm, event v19/v22 và nhiều tenant giả. CI/log outputs vẫn cần retention; dữ liệu giả không làm cho secret credentials thực trở nên an toàn để đưa vào test.

## 34. Incident runbook: khi PII bị đưa sai vào queue

### 34.1. Sự cố A — Producer gửi CustomerDTO đầy đủ thay vì minimal event

**Tình huống:** Bản release mới thay `AppointmentConfirmedEvent` bằng serialize nguyên `CustomerDTO`; message chứa email, phone và ghi chú, trong khi các consumers chỉ cần appointment reference.

**Containment**

1. Chặn/rollback producer path gây over-sharing theo thẩm quyền và risk.
2. Không tự xóa toàn bộ topic hoặc DLQ nếu có message/hold cần bảo toàn.
3. Hạn cấp consumer credentials mới và kiểm tra các consumers đã đọc.
4. Tránh paste raw event vào issue tracker hoặc chat.
5. Bảo toàn metadata eventRef, schema version, topic, offset/range, deployment, policy và access history phù hợp.

**Scope và impact**

1. Xác định các field nhạy cảm đã thực sự được serialize trong **value, key, headers và middleware envelopes**.
2. Xác định thời điểm bắt đầu/kết thúc, topics, partitions, replicas và broker mirrors.
3. Kiểm tra retry/DLQ, outbox, APM, audit, ETL, BI, analytics và vendor recipients.
4. Xác định tenants/records và những data classes bị ảnh hưởng bằng phương pháp có quyền, không dump data thêm.
5. Security/privacy/legal/data owner đánh giá nghĩa vụ và mức độ exposure theo thông tin thực.

**Remediation**

1. Trở lại explicit approved event schema, source-side projection.
2. Reconcile consumers, topic/segment retention và các bản sao theo policy, hold và broker constraints.
3. Nếu có secret trong payload, kích hoạt secret rotation/incident workflow thích hợp.
4. Hạn/correct downstream copies và yêu cầu vendor xử lý theo contract.
5. Thêm actual serialized bytes test, schema drift gate và strict allowed consumers.
6. Ghi per-sink VERIFIED_FOR_SCOPE/PARTIAL/UNKNOWN, owner và next action.

### 34.2. Sự cố B — DLQ chứa PII trong stack trace và error headers

1. Hạn quyền browse/redrive DLQ, kiểm tra reader roles và shared dashboards.
2. Ngăn exception handler tiếp tục tạo bản raw nếu có thẩm quyền.
3. Không xóa message hàng loạt trước khi xét obligations/hold và recovery requirements.
4. Inventory original payload, headers, broker replicas, logs, screenshots, incident tickets.
5. Thay error envelope bằng safe code/metadata; đánh giá có cần hạn redrive.
6. Thiết kế DLQ retention và disposal có owner, hạn thời gian theo policy.
7. Test poison message, nested JSON, serializer behavior và instrumentation.
8. Báo cleanup đúng scope, không gọi “DLQ trống” là đã xóa toàn bộ copies.

### 34.3. Sự cố C — Replay gửi reminder tới email cũ sau correction

1. Hạn replay/redrive hoặc notification dispatch bị ảnh hưởng.
2. Xác minh source correction time/version và những message versions đã xử lý.
3. Kiểm tra current authorization/notification preference và record scope.
4. Xác định provider side effects và người nhận thực tế theo evidence, không đoán từ Kafka ACK.
5. Thiết kế source-version/current-state gate và idempotency; không dùng cố định sleep.
6. Kiểm thử out-of-order updates, duplicate/retry và failover.
7. Nếu data đã gửi sai recipient, phối hợp security/privacy/incident owner theo nghĩa vụ áp dụng.
8. Giữ logs/evidence metadata tối thiểu, không phổ biến old/new email.

### 34.4. Sự cố D — Kafka topic đã hết retention nhưng mirror/vendor vẫn giữ message

1. Inventory source topic, mirrors, replicas, Connect jobs, analytics sinks và backups.
2. Đối chiếu broker cleanup semantics với từng copy; phân biệt segment delete và downstream records.
3. Kiểm tra region/subprocessor/contract và người có quyền.
4. Hạn access hoặc pause external sync nếu data use ngoài policy.
5. Tạo scoped cleanup request cho từng sink đúng retention/hold.
6. Nếu không hỗ trợ per-record erase, xác định alternate controls và limitations.
7. Verification theo actual method, không dựa vào main topic offset.
8. Ghi PARTIAL khi vendor/backup chưa đủ evidence.

### 34.5. Sự cố E — Consumer dùng credentials read-all và đọc sai tenant

1. Chặn hoặc thu hồi compromised/broad consumer credential theo change plan.
2. Xác định consumers, topics, read history và potential exports.
3. Kiểm tra producer tenant scope, consumer identity/purpose, broker ACL và query path.
4. Hạn cross-tenant access bằng per-workload/topic ACL hoặc topology phù hợp, cùng current-state authorization.
5. Điều tra external destinations/warehouse/BI nếu có.
6. Test actor tenant A/B, forged header, shared DLQ, replay historical messages.
7. Rotate secrets và tăng detection cho unusual reads.
8. Công bố đúng exposure risk và evidence; không khẳng định đã bị đọc hết hoặc không có sự cố nếu logs thiếu.

### 34.6. Sự cố F — Broker restore hồi sinh PII đã xóa

1. Cách ly restore environment và tạm dừng consumers/CDC replays.
2. Đọc current correction/deletion/retention/hold ledger từ nguồn đáng tin.
3. Xác định snapshot time, topics/partitions, subscribers và outstanding retries.
4. Chặn events cũ tái tạo source records, cache, index hoặc gửi email.
5. Áp version barriers, scoped suppression và lifecycle cleanup được phê duyệt.
6. Test bằng synthetic old-upsert + new-delete sequence.
7. Verify per-topic, DLQ và downstream stores với phương pháp có quyền.
8. Chỉ resume sau khi đủ security/data owner signoff và ghi rõ unknown copies.

### 34.7. Sự cố G — SQS DLQ redrive dẫn đến gửi duplicate ra vendor

1. Pause redrive/side effect path đang tạo duplicate nếu có thẩm quyền.
2. Xác định message/group/deduplication refs và provider request IDs.
3. Đánh giá visibility timeouts, consumer acknowledgment và current policy.
4. Xem provider có nhận và xử lý lần nào; timeout không chứng minh thất bại.
5. Thêm provider-side idempotency khi hỗ trợ, hoặc reconciliation/bounded retry.
6. Hạn raw recipient information trong DLQ và tracing.
7. Kiểm thử crash windows, redrive nhiều lần và old recipient correction.
8. Báo kết quả khác nhau: queue disposition, external action outcome và PII copy handling.

### 34.8. Sự cố H — PII tràn vào OpenTelemetry/APM

1. Xác định field nào trong span attributes, baggage, exception logs, sampling/exporter.
2. Vô hiệu hoặc sửa injection path, không chặn toàn quan sát một cách không cần thiết.
3. Inventory affected log stores, provider regions, exports và user access.
4. Xử lý bản đã lưu theo retention/privacy/incident policy và vendor contract.
5. Thay bằng safe eventRef, topic, schema, errorCode, retry status.
6. Cấm email/customer ID làm metrics labels.
7. Thêm tests auto instrumentation, exception handling, MDC propagation.
8. Ghi scope/evidence và limitations khi provider không cho per-record purge.

### 34.9. Closure note mẫu

> Hệ thống đã thay producer bằng approved minimal event; broker ACL và DLQ access được giới hạn. Đã xác minh staging topic và restricted DLQ trong declared scope, nhưng APM vendor logs, broker backups và các message đã chuyển sang BI còn đang được kiểm tra. **Incident status: PARTIAL_WITH_OWNER_AND_REVIEW.** Chưa thể kết luận mọi bản đã bị xóa vật lý.

## 35. Case study: nền tảng đặt lịch đa tenant với Kafka và notification vendor

**Kiến trúc giả định:** Spring Boot booking API, PostgreSQL, transactional outbox, Kafka, RabbitMQ cho một số tác vụ nội bộ, SQS ở tích hợp cloud, Redis, notification provider, data warehouse/BI và RAG/search. Hệ thống đa tenant có dữ liệu:

~~~text
appointments(
    appointment_id,
    tenant_id,
    customer_ref,
    start_at,
    status,
    source_version,
    contact_email,
    phone_number,
    free_text_notes
)

notification_preferences(
    customer_ref,
    tenant_id,
    reminder_allowed,
    updated_at,
    policy_version
)

messaging_outbox(
    event_ref,
    purpose_ref,
    source_version,
    payload_minimal,
    state
)
~~~

### 35.1. Thiết kế ban đầu có điểm yếu

- Booking API publish `AppointmentConfirmed` kèm full `CustomerDTO`.
- Kafka key dùng `email`, topic gồm nhiều tenants.
- Service account BI có read access toàn `booking.events`.
- Retry handler chuyển raw record + stack trace tới DLQ có retention dài.
- Log error in `record.value()` và trace baggage chứa `customerRef`.
- Notification worker dùng contact address từ event cũ.
- Kafka Connect mirror raw events sang analytics cluster khác region.
- Consumer rebuild từ backup replays events trước correction/deletion.
- Test team tải production DLQ về laptop để debug.
- Không có owner cho mirror, DLQ, APM vendor và CDC topic.

### 35.2. Business purposes phải tách

| Consumer/purpose | Dữ liệu thực sự cần | Không cần |
|---|---|---|
| Booking confirmation | EventRef, appointmentRef, version | Full customer profile |
| Reminder scheduler | Authorized appointment summary, approved reminder preference | Marketing data, raw support notes |
| Notification delivery | Contact được xác minh tại thời điểm gửi | Full history hoặc identity document |
| Reporting BI | Aggregate status/time bucket | Raw email và phone |
| Support case workflow | Case-specific technical fields | All customers, unrelated notes |
| AI/RAG support | Approved textual context sau kiểm tra ACL | Raw all-ticket CDC stream |
| Messaging monitor | Topic, consumer lag, safe error classes | Entire payload |
| Privacy lifecycle coordinator | Record/version/decision refs | Raw deleted personal data |

### 35.3. Payload mới và phạm vi xử lý

Producer chuyển sang reference-only event:

~~~json
{
  "eventType": "AppointmentConfirmed",
  "eventVersion": 2,
  "eventRef": "evt-demo-21",
  "appointmentRef": "appt-demo-44",
  "sourceVersion": 19,
  "occurredAt": "2026-11-30T08:00:00Z"
}
~~~

Broker topic chỉ mở cho approved consumers. Reminder worker có permission để lookup **contact và reminderAllowed hiện hành**, nhưng không forward email qua public domain topic. BI subscriber nhận curated aggregate khác; không được subscribe trực tiếp vào raw booking state.

### 35.4. Chuyển dữ liệu liên hệ tại delivery boundary

Tại thời điểm gửi reminder:

1. Worker xác thực service identity.
2. Resolve appointmentRef, tenant/record current scope.
3. Đọc authorized contact và preference theo policy.
4. So sánh sourceVersion và event state; suppress stale action khi cần.
5. Gọi approved notification provider với **fields tối thiểu cần thực sự gửi**.
6. Dùng idempotency/reconciliation cho external action.
7. Audit safe eventRef, provider request reference, outcome và policy version.
8. Không log raw email/phone hoặc full provider response.

Email vẫn có thể cần cho **delivery purpose**, nhưng không vì vậy được phát tán vào mọi queue hoặc BI/AI pipeline.

### 35.5. Một message đi qua retry và DLQ

~~~mermaid
sequenceDiagram
    participant API as Booking API
    participant DB as DB + Minimal Outbox
    participant Relay as Event Relay
    participant K as Kafka
    participant W as Reminder Worker
    participant P as Current Policy/Source
    participant N as Approved Provider
    participant DLQ as Restricted DLQ

    API->>DB: Commit change + minimal event
    Relay->>DB: Read pending event
    Relay->>K: Publish eventRef, appointmentRef, sourceVersion
    K-->>Relay: Broker ack
    K->>W: Deliver event
    W->>P: Check current tenant, consent/purpose, version
    alt Allowed
        P-->>W: Current approved contact
        W->>N: Send minimal authorized reminder
        N-->>W: Outcome or ambiguous timeout
        W->>W: Idempotency/reconciliation decision
    else Not allowed or stale
        P-->>W: Suppress/restrict
    end
    opt Permanent processing failure
        W->>DLQ: Restricted message/error disposition
    end
    W-->>K: Commit offset per container semantics
~~~

**Sơ đồ này không khẳng định atomic exactly-once giữa Kafka và notification provider.** Kết quả external call có thể UNKNOWN khi timeout.

### 35.6. Khi khách hàng đổi email sau khi producer publish

Giả sử event version 19 còn trong Kafka; source current version 22 đã cập nhật contact. Consumer không dùng email cũ nằm trong payload (vì không có), mà lấy contact hiện hành theo quyền và xác định reminder có còn phù hợp. Nếu source cấm action, suppress. Nếu workflow cần historical snapshot vì một nghĩa vụ khác, đó là purpose/consumer riêng với review và retention riêng.

### 35.7. Khi user muốn xóa một số thông tin

Lifecycle coordinator:

1. Xác định current purpose/retention/legal hold.
2. Commit source change và trusted lifecycle version.
3. Chặn consumers dùng stale PII vượt quyền.
4. Rà outbox, main topic, retry/DLQ và backup constraints.
5. Rà Redis/BI/feature store/search/RAG/vendor copies theo lineage.
6. Thực hiện approved cleanup/restriction và ghi per-sink evidence.
7. Kiểm tra replay/restore không tái tạo record cũ.
8. Giữ PARTIAL/UNKNOWN khi broker backup hoặc provider chưa đủ evidence.

### 35.8. Ba quyết định kiến trúc cần cân nhắc

**Một:** Nếu chỉ cần notify event, reference-only payload giảm bản sao hơn full state.

**Hai:** Nếu consumer ngoại tuyến thực sự cần một snapshot, dùng purpose-specific, minimal schema, restricted topic và lifecycle; không tự chuyển full CustomerDTO sang mọi group.

**Ba:** Nếu điều kiện xóa từng người yêu cầu khả năng kiểm soát dữ liệu nghiêm, đừng mặc định một shared append-only log chứa raw PII là kiến trúc phù hợp. Xem xét source lookup, scoped transient channel, curated projections và phương án dữ liệu ít nhạy cảm hơn.

### 35.9. Kết quả báo cáo trung thực

~~~json
{
  "useCaseRef": "APPROVED_BOOKING_REMINDER",
  "producerContract": "VERIFIED_MINIMAL_FOR_TESTED_VERSION",
  "consumerCurrentStateGate": "PASSED_STAGED_TEST",
  "mainTopicRetention": "CONFIGURED_AND_REVIEWED",
  "restrictedDlq": "VERIFIED_FOR_TEST_SCOPE",
  "historicalRawEvents": "PARTIAL_LEGACY_BACKLOG",
  "brokerBackups": "REVIEW_PENDING",
  "notificationVendorCopies": "UNKNOWN_PENDING_OWNER",
  "overallDataProtectionStatus": "PARTIAL",
  "limitations": [
    "No claim of physical erasure across all replicas and backups",
    "No blanket assertion that external vendors deleted copies"
  ]
}
~~~

## 36. KPI, SLO và trách nhiệm vận hành

| Chỉ số | Điều cần biết | Cảnh báo diễn giải |
|---|---|---|
| Minimal contract coverage | Events có approved schema/field allowlist | Contract tồn tại chưa bảo đảm serializer đúng |
| Direct PII publication count | Email/phone/notes có lọt broker | Detector có false negatives |
| Sensitive key/header incidence | PII trong key, baggage, attributes | Body sạch chưa đủ |
| Unknown classification events | Message thiếu nhãn/owner | Zero có thể do thiếu scanning |
| New consumer approval coverage | Consumer groups đúng purpose | Approval không thay ACL |
| Cross-tenant negative test pass | Có chặn sai scope không | Test một path không đủ |
| Broker ACL drift alerts | Grants mới/broad accounts | Không tự quy kết malicious intent |
| Unexpected topic mirroring | New data region/recipient | Có thể còn hidden provider copies |
| Retry backlog size/age | Messages chậm và kéo dài exposure | Không chỉ nhìn main topic |
| DLQ age/owner coverage | Failure copies có lifecycle | Một DLQ trống chưa chứng minh purge |
| Poison replay incidents | Redrive gây repeated failures | Không dùng raw payload để debug |
| Stale event suppression rate | Current-state gate chặn action cũ | Không đồng nghĩa broker đã xóa |
| Out-of-order correction incidents | Version handling hiệu quả? | Cần domain-specific behavior |
| Duplicate external action rate | Idempotency/reconciliation | ACK không giải quyết external timeout |
| CDC before-image exposure | Raw old values có ra downstream | Cần kiểm bootstrap snapshot |
| Schema drift policy violations | Fields mới ngoài purpose | Compatibility pass không bảo đảm privacy |
| Audit/APM raw PII rate | Logs có nhân sensitive data | Audit metadata cũng có scope |
| Broker retention evidence | Main/retry/DLQ/backup lifecycle | Không khẳng định per-record physical wipe |
| Deletion propagation coverage | Downstream copies xử lý được | Dữ liệu đã train trong model có giới hạn |
| Restore reappearance test pass | Old data có bị replay trái quyền? | Test production coverage riêng |
| Vendor attestation backlog | Provider copies chưa clear | ACK không phải verified erase |
| Unknown copy backlog | Data inventory gaps | 0 unknown có thể vì monitoring thiếu |
| Safe notification success | Business workflow vẫn đúng | Hiệu quả không cho phép over-sharing |
| Topic data volume reduction | Minimalization hiệu quả? | Volume nhỏ vẫn có thể chứa secret |
| Cost/latency benefit | Vận hành tối ưu? | Không thay mục đích hợp lệ |

### 36.1. SLO phải tách nghiệp vụ và privacy

**Message delivery SLO** có thể đo event đến consumer đúng hạn; **current-policy gate SLO** đo chặn stale action; **DLQ review SLO** đo giải quyết failure copies; **cleanup evidence** đo disposal theo scope. Không lấy throughput nhanh làm lý do bỏ authorization hoặc lưu full PII ở broker.

### 36.2. Bảng phân công

| Vai trò | Trách nhiệm |
|---|---|
| Data owner | Classification, purpose, field necessity và lifecycle |
| Producer team | Minimal DTO, source authorization, outbox |
| Broker/platform | ACL/network/TLS, replication, retention, DLQ |
| Consumer owner | Current-state gate, tenant, idempotency, side effects |
| SRE | Backlog/lag, restore, retry, operator access |
| Security | Access drift, threat model, DLP, incident |
| Privacy/legal/records | Data processing, hold, vendor/lifecycle reviews |
| Analytics/BI team | Data contracts, derived copies, exports |
| AI/RAG team | Text/embedding/prompt minimization, deletion |
| Vendor/integration owner | Data schedule, external recipients, attestations |
| QA | Negative tests, chaos, source-change/replay tests |
| Auditor | Evidence interpretation đúng phạm vi |

### 36.3. Trigger phải review lại

Thêm event field, consumer, DLQ/retry topic, CDC connector, schema registry policy, Kafka cluster mirror, SQS account, RabbitMQ queue type, external provider, log exporter, retention policy hoặc source PII category đều là lý do review. Không coi approved schema v1 còn hợp lệ vĩnh viễn.

## 37. Những sai lầm phổ biến

1. **Serialize toàn bộ CustomerDTO vì sẽ có consumer cần sau.**
2. **Cho rằng queue chỉ truyền nên không giữ dữ liệu.**
3. **Cho rằng message ACK/offset commit xóa khỏi broker.**
4. **Cho rằng Kafka compaction/tombstone là immediate secure wipe.**
5. **Đặt raw email làm Kafka key/partition key.**
6. **Đưa token/cookie vào message headers.**
7. **Gắn email/customer ID vào trace baggage.**
8. **Không kiểm payload nested fields và free text.**
9. **Đổi email thành hash rồi gọi anonymous.**
10. **Hạ classification vì message chỉ là event.**
11. **Một topic mixed security classes cho mọi consumer.**
12. **Cấp read-all topic permission cho monitor hoặc BI.**
13. **Tin tenantId từ message header là quyền hợp lệ.**
14. **Không test cross-tenant producer/consumer và replay.**
15. **Không review consumer mới đọc historical backlog.**
16. **Dùng account broker admin trong app consumer.**
17. **Chỉ mã hóa storage mà không giảm payload.**
18. **Sao chép broker sang region khác mà không review.**
19. **Không inventory producer buffers, outbox, retries và DLQ.**
20. **Outbox lưu raw entity trước khi publish minimal.**
21. **Không xử lý relay crash sau broker ack.**
22. **Quảng cáo exactly-once end-to-end dù gọi external vendor.**
23. **Dùng eventRef/email làm idempotency key không có expiry/scope.**
24. **Ghi duplicate marker trước external action rồi mất message.**
25. **Không xử lý sourceVersion và events out of order.**
26. **Replay old event làm hồi sinh record đã xóa.**
27. **Tiếp tục gửi email dù notification permission đã revoke.**
28. **Đọc contact cũ trong payload thay authoritative current state.**
29. **Không phân biệt historical facts hợp lệ với action ngoài purpose.**
30. **Cấp redrive DLQ tùy ý cho developer account.**
31. **Cho DLQ retention vô hạn để debug.**
32. **Ghi raw exception/stack trace chứa payload trong DLT.**
33. **Log full record mỗi retry làm nhân PII.**
34. **Quên APM/exporter/metrics cũng là data recipients.**
35. **Dùng email làm high-cardinality metrics label.**
36. **Chỉ test DTO, không test serialized key/header/actual broker.**
37. **Schema backward-compatible được coi privacy-compliant.**
38. **CDC before image chứa old email không được review.**
39. **CDC bootstrap snapshot full source đi vào analytics.**
40. **Không truyền deletion/tombstone/retention decisions tới sinks.**
41. **Dùng broker TTL như cam kết xóa per-person ngay tức thì.**
42. **Không kiểm DLQ/backup/mirror khi báo đã xóa.**
43. **Tin RabbitMQ requeue loop tự ngừng.**
44. **Tin SQS visibility timeout xóa message.**
45. **Dùng SQS DeleteMessage success làm bằng chứng vendor erase.**
46. **Không xử lý legal hold trước purge/redrive cleanup.**
47. **Đưa production DLQ vào CI/test như sample data.**
48. **Không đánh giá provider quyền/retention/subprocessors.**
49. **Ẩn trạng thái UNKNOWN/PARTIAL để báo compliance xanh.**
50. **Tối ưu throughput bằng cách bỏ current permission check.**

## 38. Bài tập thực hành: bảo vệ PII trong queue

**Bối cảnh:** Ứng dụng Spring Boot đa tenant dùng PostgreSQL, Kafka cho booking events, RabbitMQ cho jobs hỗ trợ, SQS để giao tiếp cloud vendor, Redis, BI/warehouse, email provider và AI/RAG. Producer hiện gửi full customer data; nhiều consumers dùng chung broker credential, DLQ chứa raw JSON và error stack traces; replay đôi khi gửi email cũ sau khi customer đã sửa/xóa dữ liệu.

### Nhiệm vụ 1 — Message data map

Lập sơ đồ source → outbox → Kafka → consumers → retries/DLQ → vendor/BI/RAG → snapshots/logs. Nêu source, owner, classification, tenant scope, purpose, retention và method cleanup cho mỗi bản.

### Nhiệm vụ 2 — Phân loại PII trong envelope

Lập bảng body/key/headers/correlation/tracing/error. Cho ví dụ trực tiếp, quasi-identifiers, token, free-text, inferred data và những trường tưởng vô hại nhưng linkable.

### Nhiệm vụ 3 — Chọn kiểu event

So sánh reference-only notification với event-carried state transfer và command. Trình bày trade-off source lookup, consistency, replay, autonomy, privacy và data deletion.

### Nhiệm vụ 4 — Minimal JSON event

Thiết kế AppointmentConfirmed schema chỉ gồm approved eventRef, appointmentRef, version và occurredAt. Cần giải thích vì sao refs vẫn không tự anonymous.

### Nhiệm vụ 5 — Producer contract

Xây allowlist payload, headers/key policy, permitted consumers, classification, source version, schema evolution rule và reject unknown fields. Viết negative test khi thêm secondaryEmail vào CustomerDTO.

### Nhiệm vụ 6 — Tenant isolation

Thiết kế trusted producer authorization và current consumer tenant/record check. Test forged tenant header, same shared topic và DLQ operator từ tenant khác.

### Nhiệm vụ 7 — Kafka retention/compaction

Phân biệt consumer offset commit, time-based delete, log compaction và tombstones. Giải thích vì sao không thể dùng một thao tác như evidence mọi replicas/backups đã erasure.

### Nhiệm vụ 8 — RabbitMQ workflow

Thiết kế queue/exchange routing theo approved recipients, ACK/NACK, TTL, DLX, retry count, poison disposition và quyền browse DLQ.

### Nhiệm vụ 9 — SQS workflow

So sánh visibility timeout, DeleteMessage, DLQ/redrive và retention theo queue type. Viết case xử lý message duplicate khi consumer xử lý lâu.

### Nhiệm vụ 10 — Outbox và inbox

Viết SQL/pseudocode business transaction + minimal outbox, relay retry/idempotency và consumer inbox. Nêu crash windows gây duplicate/loss khi có external email provider.

### Nhiệm vụ 11 — Source correction

Một khách sửa email ở sourceVersion 22, còn event v19 trong topic. Thiết kế authoritative lookup, version gate, suppression hoặc current recipient resolution; không log old/new email.

### Nhiệm vụ 12 — Deletion và retention-only

Thiết kế policy cho record bị xóa, consumer purpose hết hiệu lực hoặc legal hold. Phân biệt `USE_RESTRICTED`, broker retention pending, source deletion và physical erasure chưa verified.

### Nhiệm vụ 13 — DLQ runbook

Một malformed payload chứa secret và email bị đưa vào DLQ cùng stack trace. Mô tả containment, authorized inspection, secret rotation theo risk, cleanup/retention, vendor logs và test prevention.

### Nhiệm vụ 14 — CDC filtering

Thiết kế pipeline chỉ phát approved fields thay vì before/after toàn database. Kiểm tra initial snapshot, schema drift, delete/tombstones, out-of-order và mirror region.

### Nhiệm vụ 15 — Spring Boot consumer

Viết consumer chỉ nhận minimal DTO, kiểm current purpose, tenant/record scope, source version và idempotency trước dispatch. Giải thích vì sao @KafkaListener không tự xác định ACK/exactly-once.

### Nhiệm vụ 16 — Broker ACL và secrets

Phân role producer/consumer/monitor/ops/redrive/cluster-admin; đặt TLS, storage encryption, secret rotation, key/headers policy và audit.

### Nhiệm vụ 17 — Metrics không lộ PII

Chọn metrics lag, retry age, DLQ backlog, stale suppression, schema violations, unauthorized consumers và vendor unknown. Tránh customer email trong labels.

### Nhiệm vụ 18 — Vendor/subprocessor

Lập data schedule cho notification provider: approved fields, purpose, region, retention, training restrictions, subprocessors, incident/deletion handling và assurance levels.

### Nhiệm vụ 19 — Test suite

Chọn ít nhất 25 tests trong bảng 100 tình huống, bắt buộc cross-tenant, raw payload/headers, schema drift, Kafka compaction, RabbitMQ ACK, SQS visibility, DLQ original copy, stale replay, outbox crash, provider timeout, legal hold và restore.

### Nhiệm vụ 20 — Một phương án không gửi PII

Đề xuất để BI chỉ nhận daily status counts thay vì raw booking events và notification worker chỉ nhận reference. Tính các bản sao được tránh tạo và cost/utility/consistency trade-offs.

### Nhiệm vụ 21 — Báo cáo có phạm vi

Viết closure report gồm topic/schema/policy version, dữ liệu đã giảm, consumers đã review, DLQ/provider/backup outcomes, test coverage, unknown copies, owner và next actions. Không tuyên bố mọi bản đã xóa nếu còn vùng chưa kiểm chứng.

### Gợi ý hướng giải

- **Purpose trước, payload sau**: chỉ chuyển field đủ dùng cho consumer được phép.
- **Value + key + headers** cùng chịu classification và allowlist.
- Reference-only có lợi nhưng vẫn cần authorization, source availability và version semantics.
- ACK, offset commit và consumer processing không tự xóa historical broker record.
- Retry, DLQ, CDC, APM, backup và vendor có lifecycle riêng.
- **Current-state guard** ngăn replay dữ liệu/permission cũ gây side effect.
- **PARTIAL/UNKNOWN là trạng thái hợp lệ** khi evidence chưa đủ.

## 39. Checklist nghiệm thu PII trong queue

### 39.1. Data inventory, purpose và scope

- [ ] Mọi topics/queues/streams/retry/DLQ có owner và approved purpose.
- [ ] Data classes gồm direct PII, quasi-identifiers, inferred data, secrets.
- [ ] Phân loại payload, message key, headers, attributes và trace baggage.
- [ ] Event consumer/recipient registry được cập nhật.
- [ ] Producer xác thực tenant/record/purpose từ nguồn đáng tin.
- [ ] Không có arbitrary consumer mới đọc sensitive backlog không review.
- [ ] Mỗi data sharing/vendor/mirror có recipient/region/contract approval.
- [ ] Không mặc định encrypted/hash data là anonymous.

### 39.2. Producer, broker và message contract

- [ ] Explicit approved DTO thay vì full business object serialization.
- [ ] Source-side field projection diễn ra trước outbox/publish.
- [ ] Nested payload schema paths được kiểm tra.
- [ ] Message keys không dùng direct identifiers không cần.
- [ ] Headers/attributes không mang access tokens, cookies hoặc raw PII thừa.
- [ ] Trace baggage đã được kiểm soát.
- [ ] Unknown/new fields bị reject/review, không auto-forward.
- [ ] Payload, key, headers và DLT output có actual serialized tests.
- [ ] Broker per-workload identities và least privilege ACL/IAM.
- [ ] Monitor role không tự được browse messages.
- [ ] Network, TLS, identity verification và at-rest encryption theo risk.
- [ ] Topic/queue mixed data classifications được review.
- [ ] Broker regions, replicas, mirrors, archives và backups được inventory.
- [ ] Không đặt user email/phone trong topic/queue resource name.

### 39.3. Reliability, retry, replay và DLQ

- [ ] Outbox payload đã được minimization và có ACL/retention.
- [ ] Business transaction/outbox consistency có test.
- [ ] Relay retry/idempotency và broker ack semantics rõ.
- [ ] Consumer duplicate/out-of-order event handling được kiểm tra.
- [ ] External side effects có idempotency/reconciliation riêng.
- [ ] Không tuyên bố exactly-once end-to-end khi không có bằng chứng.
- [ ] Retry có attempt/deadline/backoff và purpose recheck.
- [ ] DLQ chứa original payload được coi là sensitive nếu còn.
- [ ] DLQ có owner, hạn quyền, retention, triage và disposition.
- [ ] Redrive/replay cần authorization và recheck current source/purpose.
- [ ] Poison message không gây infinite requeue/log copies.
- [ ] Kafka offsets/compaction/tombstone semantics được hiểu.
- [ ] RabbitMQ ACK/NACK/TTL/DLX behavior được test theo queue type.
- [ ] SQS visibility/delete/redrive được test theo queue type.
- [ ] Provider timeout không bị tự coi là chưa nhận dữ liệu.
- [ ] No raw payload/stack trace in exception logs hoặc issue trackers.

### 39.4. Correctness và privacy lifecycle

- [ ] SourceVersion/ordering semantics được định nghĩa.
- [ ] Current authorization, tenant và purpose được recheck trước action nhạy cảm.
- [ ] Contact correction không bị event cũ ghi đè hoặc gửi sai recipient.
- [ ] Consent/preference changes được áp theo workflow có thẩm quyền.
- [ ] Delete/tombstone/retention decisions có downstream propagation.
- [ ] Retention-only/hold không bị purge trái thẩm quyền.
- [ ] Main topic, retry, DLQ, outbox, logs, backup có policy riêng.
- [ ] Broker disposal không bị diễn giải là physical erasure mọi copies.
- [ ] Cache, BI, AI/RAG, vendor và local exports có lineage/owner.
- [ ] Restore không tự replay dữ liệu đã hết quyền xử lý.
- [ ] Per-sink evidence ghi VERIFIED_FOR_SCOPE/PARTIAL/UNKNOWN.
- [ ] Không coi queue empty, offset committed hay ACK là “all deleted”.

### 39.5. Observability, security testing và governance

- [ ] Logs dùng safe eventRef/topic/schema/errorCode/status.
- [ ] Không log raw body, secret, contact hay message dumps mặc định.
- [ ] Tracing/APM và broker monitoring không nhân PII ngoài purpose.
- [ ] Metrics không dùng email/customer ID làm high-cardinality labels.
- [ ] Test synthetic multi-tenant data, không dùng production messages trong CI.
- [ ] Negative tests cho unauthorized producer/consumer và redrive.
- [ ] Schema evolution tests cho new PII fields/nested data.
- [ ] Integration tests kiểm actual broker/DLQ behavior.
- [ ] Chaos tests cho outbox crash, provider timeout, consumer restart.
- [ ] Retention/backup/restore tests theo platform/version.
- [ ] Vendor/copied data evidence có owner và review deadline.
- [ ] KPI phản ánh minimization, stale actions, retry backlog và unknown copies.
- [ ] Review triggers gồm consumer, schema, broker region, CDC, DLT và vendor changes.
- [ ] QA chuyên môn và điều kiện pháp lý/hợp đồng cụ thể được thực hiện ở vòng review riêng.

**Ghi nhớ:** *PII trong queue* không chỉ là email trong JSON body. **Message keys, headers, trace baggage, outbox, retries, DLQ, replay, broker replicas, backups, logs, connectors và external consumers** đều có thể lưu dữ liệu định danh hoặc dữ liệu có thể liên kết. Thiết kế tốt bắt đầu bằng **mục đích được phê duyệt, field/recipient minimization, explicit message contracts và trusted tenant/record authorization trước publish**, tiếp tục với **current-state/version checks, idempotency và kiểm soát data sharing trước side effect**. Kafka offset commit, RabbitMQ ACK, SQS DeleteMessage, Kafka compaction hay tombstone đều có **ngữ nghĩa riêng**, không phải cam kết đã xóa mọi bản vật lý. Chỉ kết luận **VERIFIED_FOR_SCOPE** khi có evidence đúng nơi, đúng phương pháp; nếu DLQ, provider, mirror hoặc backup chưa được xác minh, ghi **PARTIAL/UNKNOWN** kèm owner và kế hoạch xử lý.
