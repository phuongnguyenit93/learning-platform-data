# Event payload minimization: Chỉ phát dữ liệu cần thiết qua API và message

> **Chương:** API và message  
> **Chủ đề:** Event payload minimization  
> **Phạm vi mô-đun:** SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION — Thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm đến xác định mục đích sử dụng và phạm vi chia sẻ. Người học áp dụng masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời.

## Mục tiêu học tập

Sau khi học xong, người học có thể:

1. Giải thích **event payload minimization** và phân biệt event notification, domain event, integration event, event-carried state transfer, command, CDC record và webhook.
2. Lập bản đồ **source → producer → broker → consumer → DLQ/replay → downstream copies**, xác định purpose, recipient, tenant, data category và mức nhạy cảm ở từng chặng.
3. Thiết kế **envelope, message key, headers và body** có hợp đồng field-level; biết rằng PII có thể nằm ngoài JSON body.
4. Quyết định khi nào chỉ gửi **event type, opaque resourceRef, version**; khi nào cần kèm một projection trạng thái đã được phê duyệt để giảm coupling và độ trễ.
5. Tránh serializing **full entity, nested customer object, free text, signed URL, access token, credential, request headers, debug object** vào messages.
6. Triển khai **tenant/resource authorization, message source authentication, workload identity, row/field minimization và recipient-specific projections** tại producer hoặc consumer boundary.
7. Hiểu cách **outbox, CDC, schema registry, partition key, trace context, idempotency, ordering, retries, dead-letter queue, compacted topic và replay** ảnh hưởng đến rủi ro lưu/lan truyền dữ liệu.
8. Phân biệt **mã hóa, tokenization, masking, pseudonymization và thực sự không thu/phát một field**; đánh giá khả năng tái nhận diện qua kết hợp dữ liệu.
9. Thực hành **Java/Spring Boot, SQL outbox, Avro/JSON schema, pseudocode orchestration, policy-as-code, kiểm thử producer–broker–consumer** và case study nền tảng giao vận.
10. Kiểm chứng **đã giảm nội dung payload, không còn bypass/recipient ngoài scope, xử lý retention/deletion/replay** mà không nhầm ACK từ broker là bằng chứng mọi bản sao đã an toàn.

## 1. Event payload minimization là gì?

**Event payload minimization** là nguyên tắc thiết kế để mỗi message hoặc event chỉ chứa **thông tin thật sự cần cho một mục đích xử lý cụ thể** ở bên nhận, với độ chính xác, số trường, số bản ghi, phạm vi tenant và thời gian tồn tại phù hợp. Nó áp dụng cho body, key, headers, metadata, attachments và bản dẫn xuất.

Trong hệ thống giao vận, khi một đơn chuyển sang trạng thái DELIVERED, producer có thể phát sự kiện:

~~~json
{
  "eventType": "ShipmentStatusChanged",
  "eventId": "EVT-SYN-000041",
  "shipmentRef": "SHP-SYN-000041",
  "newStatus": "DELIVERED",
  "occurredAt": "2026-11-30T09:00:00Z"
}
~~~

Các giá trị là **hư cấu phục vụ minh họa**. Nếu consumer chỉ làm báo cáo số lượng đơn giao thành công, nó có thể không cần recipientPhone, deliveryAddress, deliveryNote, customerProfile hay PDF chứng từ.

Ví dụ **không nên dùng** cho use case này:

~~~json
{
  "eventType": "ShipmentStatusChanged",
  "entireOrderEntity": {
    "customer": {
      "fullName": "Example Person",
      "phone": "FAKE-NOT-CALLABLE",
      "email": "example@example.test",
      "homeAddress": "SYNTHETIC-ADDRESS"
    },
    "deliveryNote": "Could contain free-text personal details",
    "paymentDetails": {
      "cardOrToken": "DO-NOT-SEND"
    },
    "evidenceDocumentBytes": "DO-NOT-EMBED"
  },
  "requestHeaders": {
    "authorization": "DO-NOT-COPY",
    "cookie": "DO-NOT-COPY"
  }
}
~~~

Điểm sai không nằm ở định dạng JSON, mà ở **độ rộng dữ liệu** so với purpose. Một lần phát full entity có thể tạo nhiều bản sao trên broker, logs, DLQ, backup, monitoring, data warehouse và bên thứ ba.

### 1.1. Không có “payload nhỏ nhất” áp cho mọi event

Một notification chỉ gồm resourceRef có thể buộc consumer gọi lại API, tạo phụ thuộc đồng bộ, tăng tải và khiến việc replay khó tái hiện. Với một consumer có nhu cầu thực sự, **status mới, version và thời điểm** có thể là projection tối thiểu hợp lý. Mục tiêu là **đủ dùng với rủi ro thấp nhất**, không phải cứ cắt trường bất kể correctness.

### 1.2. Tên event không chứng minh nội dung an toàn

Một topic tên **public-events** có thể chứa embedded PII; một message key tên **customerId** có thể làm lộ định danh dù body đã được redact. Phải đánh giá **bytes thực tế và mục đích nhận**, không dựa vào tên topic hoặc lời mô tả của developer.

## 2. Sự kiện đi qua những đâu?

~~~mermaid
flowchart LR
    A[(Primary source)] --> B[Producer / outbox]
    B --> C[(Broker or event bus)]
    C --> D[Consumer A]
    C --> E[Consumer B]
    C --> F[Retry / DLQ / archive]
    D --> G[(Projection / search index)]
    E --> H[Partner API / webhook]
    F --> I[Replay processor]
    B --> J[Logs / APM]
    C --> K[Broker replicas / backup]
    L[Classification + purpose policy] --> B
    L --> D
    L --> E
~~~

Một message có thể tạo **nhiều bản có vòng đời khác nhau**, ngay cả khi producer chỉ tạo một event. Producer, broker, CDC connector, consumer và SaaS recipient phải được inventory như những đường xử lý dữ liệu.

### 2.1. Các chặng cần có câu trả lời

| Chặng | Câu hỏi minimization | Bằng chứng cần |
| --- | --- | --- |
| Nguồn | Những field và records nào hợp lệ cho purpose? | Source schema/classification |
| Producer | DTO nào được tạo, có auto-serialize entity không? | Payload contract + test |
| Outbox | Có lưu full raw payload và bao lâu? | Outbox schema/retention |
| Broker | Topic access/replication/retention/compaction? | ACL, config, topology |
| Headers/key | Có identifiers, tokens, baggage nhạy cảm? | Header/key allowlist |
| Consumer | Có xử lý/bỏ các fields thừa và đúng tenant? | Consumer contract/ACL |
| Retry/DLQ | Có giữ nguyên raw body/error message? | Queue rules + cleanup |
| Projections | Search/warehouse/cache có copies mới? | Data lineage |
| Third party | Recipient, region, onward copies? | Contract + verification |
| Observability | Log/traces có raw payload không? | Sanitization tests |
| Backup/restore | Có hồi sinh message cũ? | Restore reconciliation |

### 2.2. Producer minimization là điểm chặn sớm nhất

Một consumer bỏ phone khỏi JSON trước khi lưu vẫn không thay đổi việc **phone đã đi qua broker, retry, logs hoặc những consumers khác**. Giảm dữ liệu tại producer thường hiệu quả hơn “ai không cần thì tự bỏ qua”.

## 3. Các loại message và mức dữ liệu phù hợp

| Loại | Mục đích | Payload thường nên chứa |
| --- | --- | --- |
| **Domain event** | Biểu diễn sự kiện nghiệp vụ bên trong bounded context | Facts có nghĩa đối với domain, không nhất thiết public |
| **Integration event** | Cung cấp thông tin theo contract giữa hệ thống | Stable recipient-specific facts/projections |
| **Notification event** | Báo rằng resource/state đã thay đổi | Event ID, type, opaque reference, version |
| **Event-carried state transfer** | Consumer cập nhật local read model không gọi ngược | Chỉ state cần để duy trì projection |
| **Command message** | Yêu cầu một hành động cụ thể | Inputs cần cho hành động, quyền tại recipient |
| **CDC event** | Phát thay đổi DB từ log nguồn | Before/after hoặc changed fields tùy connector/config |
| **Audit/security event** | Ghi actor/action/outcome/evidence | Metadata có integrity; không dump raw hồ sơ |
| **External webhook** | Thông báo đối tác | Fields theo recipient contract, không full entity |
| **Replay/control event** | Tái đồng bộ, backfill hoặc lifecycle decision | Keys, version, scope, action, không raw dư thừa |
| **Batch event** | Nhiều thay đổi trong một message | Scope rõ; không trộn tenants hoặc categories tùy tiện |

### 3.1. Domain event nội bộ chưa chắc hợp cho external bus

Một event trong domain Order có thể chứa nhiều dữ liệu để đáp ứng invariants. **Không publicize trực tiếp domain entity/event object**. Tạo **integration event DTO** được review để chuyển qua boundary.

### 3.2. Notification và state transfer là lựa chọn kiến trúc

Một event mỏng kiểu **OrderUpdated(orderRef, version)** giảm payload nhưng consumer cần truy vấn nguồn. Một event có **status và updatedAt** giúp consumer cập nhật projection mà không phải gọi lại. Chọn theo **consistency, latency, authorization, availability và dữ liệu thật sự cần**.

### 3.3. Command không tự được phép mang dữ liệu rộng

Một command gửi SMS có thể cần nội dung hoặc recipient contact. Nhưng Notification Worker không nhất thiết cần **toàn bộ hồ sơ người dùng**. Nếu thông tin contact phải được dùng, xử lý trong service có quyền và TTL phù hợp, không đưa raw contact vào bus fan-out rộng.

## 4. Data minimization theo purpose và recipient

Sự kiện **ShipmentDelivered** có thể được nhiều consumer dùng:

| Consumer | Purpose | Dữ liệu có thể đủ | Không cần mặc định |
| --- | --- | --- | --- |
| BI count aggregator | Thống kê số đơn hoàn tất | eventId, status, coarse zone/time bucket nếu được duyệt | Phone, name, address, note |
| Notification Service | Gửi thông báo | opaqueShipmentRef + eventType/version; tra contact qua boundary được duyệt | Full CustomerEntity |
| Inventory Service | Giải phóng tài nguyên | orderRef/warehouseRef/version | Contact, chứng từ |
| Partner status webhook | Đồng bộ trạng thái | recipient-scoped shipmentRef/status/time | Internal IDs, entire order |
| Fraud signal pipeline | Phát hiện mẫu hành vi được duyệt | Feature projection được review | Full payment/contact raw |
| Support case service | Cập nhật case | caseRef, eventRef, status | PDF toàn bộ khi case không cần |
| Search index | Cập nhật trường được phép tìm | approved indexed fields, change version | Raw free text/OCR nếu không cần |
| Security audit | Theo dõi hành động truy cập | Actor/workloadRef, action, objectRef, decision/outcome | Payload và token |
| External analytics/AI | Chức năng được phê duyệt | Aggregate/synthetic hoặc minimized features | Event đầy đủ với PII |

### 4.1. Không nhất thiết một topic phục vụ mọi consumer

Nếu consumers khác nhau về purpose và sensitivity, có thể thiết kế **hai projections/topics**: operational-status.v1 có status-only và restricted-notification-control.v1 trong trust boundary riêng. Tuy nhiên, nhân bản topics phải kèm **owner, retention, ACL, schema, evidence và cleanup**; không tạo thêm copies vô chủ.

### 4.2. Phạm vi consumer thay đổi theo thời gian

Một consumer ban đầu chỉ đọc status, sau đó được bổ sung AI classification. Không tự grant subscribe toàn topic nhạy cảm vì “đã từng dùng topic này”. Khi thay purpose, field list, region, vendor hoặc retention, cần **review consumer contract**.

### 4.3. Producer cannot infer unlimited consent

Không có lý do để producer phát full PII chỉ vì “consumers có thể cần sau này”. Nhu cầu tương lai phải được xử lý bằng **schema/event version mới hoặc authorized fetch** sau khi được phê duyệt.

## 5. Anatomy của message: Không chỉ JSON body

Một message thường có các phần:

~~~text
Broker record:
  topic / stream: shipment-status-v1
  partition: 4
  key: opaqueShipmentPartitionRef
  timestamp: 2026-11-30T09:00:00Z
  headers:
    event-type: ShipmentStatusChanged
    schema-version: 1
    correlation-id: randomTechnicalRef
    traceparent: W3C technical context, if approved
  payload:
    eventId
    shipmentRef
    status
    statusVersion
    occurredAt
~~~

### 5.1. Body

Body có thể là JSON, Avro, Protobuf, CloudEvents payload, XML, bytes hoặc file reference. Chỉ serialize fields được contract cho phép; không dùng framework serializer để tự đi qua toàn object graph.

### 5.2. Message key

Key có thể ảnh hưởng **partitioning, ordering, compaction và indexes**. Nếu dùng raw customer email/phone làm key, dữ liệu nhạy cảm xuất hiện trong broker metadata, logs, offsets diagnostics và consumer traces. Ưu tiên **opaque stable key theo resource/scope** có quản trị linkability.

### 5.3. Headers

Headers có thể chứa **traceparent, tracestate, baggage, user/tenant ID, Authorization, JWT hoặc retry error text**. Cần allowlist keys, giới hạn size và không đưa secrets/PII vào headers. Baggage có thể được propagate qua nhiều services, nên càng cần thu hẹp.

### 5.4. Topic name và partition metadata

Không đưa customer name, user email, government ID hoặc case secret vào **topic name, partition key, consumer group, DLQ name**. Names có thể xuất hiện ở monitoring, access logs và control planes với quyền khác data plane.

### 5.5. Attachments và pointers

Gửi **objectRef** thay raw PDF có thể giảm kích thước bus, nhưng một **pre-signed URL** là bearer capability; nếu nhét vào event fan-out, vẫn là chia sẻ dữ liệu. Dùng **opaque documentRef** và một gateway kiểm tra recipient/tenant/purpose tại thời điểm truy cập.

## 6. Field-level classification: Từ bảng nguồn tới contract

Một schema nguồn có thể là:

~~~text
orders:
  tenant_ref
  order_ref
  customer_ref
  recipient_name
  recipient_phone
  delivery_address
  delivery_note
  status
  status_changed_at
  payment_reference
  evidence_document_ref
  deleted_at
~~~

Thiết kế event theo **field purpose matrix**:

| Field | Category/rủi ro | Status projection | Support event | Nhận xét |
| --- | --- | --- | --- | --- |
| tenant_ref | Boundary và metadata liên kết | Có thể nội bộ, không public raw | Có trong serving scope | Không tin client-supplied tenant |
| order_ref | Linkable business identifier | Opaque/recipient-specific nếu cần | Case-scoped reference | Không mặc định anonymous |
| customer_ref | Personal linkable | Bỏ | Hạn ở authorized case | Mapping có quyền |
| recipient_name | Personal identity | Bỏ | Chỉ khi thực sự cần | Không gửi broadcast |
| recipient_phone | Contact | Bỏ | Không gửi qua status topic | Tra cứu an toàn khi cần |
| delivery_address | Location | Bỏ | Trả theo assignment/case | Không cần cho BI status |
| delivery_note | Unstructured/sensitive unknown | Bỏ | Chỉ sau content review | Có thể chứa PII bất ngờ |
| status | Operational state | Giữ | Giữ | Theo contract |
| status_changed_at | Time/linkable | Giữ hoặc bucket | Giữ nếu cần | Độ chính xác theo purpose |
| payment_reference | Linkable/financial | Bỏ | Bỏ nếu không liên quan | Không là payment secret |
| evidence_document_ref | Document pointer | Bỏ | Scoped reference, không signed URL | Auth at fetch |
| deleted_at | Lifecycle signal | Không phát raw timestamp nếu không cần | Có control event riêng | Tránh stale replay |

Các sensitivity categories là **ví dụ minh họa**, phải căn cứ classification taxonomy và bản chất dữ liệu của tổ chức.

### 6.1. Không coi column naming là phân loại thực tế

Một field delivery_note có thể chứa email, số điện thoại, địa chỉ chi tiết hoặc dữ liệu sức khỏe dù database schema không gắn nhãn. Content scan và human review phù hợp có thể cần thiết; ưu tiên **không phát field này** nếu không cần.

### 6.2. Field giữ lại vẫn có thể liên kết cá nhân

OrderRef, tenantRef, trạng thái hiếm và thời gian chính xác có thể được join để nhận diện người. **Không tự hạ nhãn Public chỉ vì event không còn phone**.

## 7. Contract mẫu: Status event thay vì full entity

### 7.1. Contract tối thiểu được đề xuất

~~~json
{
  "eventId": "EVT-SYN-0041",
  "eventType": "ShipmentStatusChanged",
  "schemaVersion": 2,
  "tenantScopeRef": "TENANT-SYN-01",
  "shipmentRef": "SHIPMENT-SYN-0041",
  "statusVersion": 17,
  "newStatus": "DELIVERED",
  "occurredAt": "2026-11-30T09:00:00Z"
}
~~~

Không có **full customer profile, address, note, image, PDF bytes, security credentials**. Version dùng cho idempotency/ordering; eventId dùng cho deduplication. Nếu tenantScopeRef nhạy cảm hoặc recipient không cần, không nên gửi nguyên nó ra ngoài trust boundary; thay bằng mapping/scope kiểm tra ở gateway.

### 7.2. Một mẫu không nên phát

~~~json
{
  "eventId": "EVT-SYN-0041",
  "type": "ShipmentStatusChanged",
  "payload": {
    "orderEntity": {
      "tenantRef": "TENANT-SYN-01",
      "customer": {
        "id": "CUSTOMER-SYN-55",
        "name": "Synthetic Example",
        "email": "synthetic@example.test"
      },
      "contact": {
        "phone": "NOT-A-REAL-NUMBER",
        "address": "FICTIONAL-PLACE"
      },
      "freeText": "Unreviewed note",
      "payment": {
        "token": "DO-NOT-EMIT"
      },
      "internalDebugHeaders": {
        "authorization": "DO-NOT-EMIT"
      }
    }
  }
}
~~~

Ví dụ sử dụng giá trị giả nhưng cho thấy **anti-pattern**: đưa cả nested domain aggregate vào bus để mỗi consumer tự chọn dữ liệu. Trong production nó rất dễ trở thành bản sao PII dài hạn.

### 7.3. Nếu một recipient thật sự cần thêm field?

Tạo **recipient-specific contract** với owner approval, field sensitivity, version và TTL; không thêm phone vào status event chung. Hạn chuyển đổi ở boundary mà recipient có quyền, thay vì “trong JSON có sẵn cho tiện”.

## 8. Thin event và event-carried state transfer: Quyết định có cân nhắc

Hai lựa chọn thường gặp:

~~~text
Notification event:
  OrderStatusChanged(orderRef, version)

Event-carried status:
  OrderStatusChanged(orderRef, status, changedAt, version)
~~~

| Tiêu chí | Thin notification | Event-carried minimal state |
| --- | --- | --- |
| Payload | Ít fields | Chứa state cần thiết |
| Consumer coupling | Phải gọi nguồn để fetch | Đọc và cập nhật projection local |
| Tính đúng khi replay | Fetch hiện tại có thể khác lịch sử event | Có snapshot tại thời điểm event |
| Availability | Phụ thuộc source API | Có thể giảm call dependency |
| Privacy | Broker chứa ít nội dung | Broker chứa thêm state |
| Consistency | Source có thể đã thay đổi | Dùng event version, apply ordering |
| Retention | Ít stored fields | State copies cần lifecycle |
| Access | Fetch phải authorize theo recipient/purpose | Subscribe và downstream ACL quyết định |
| Throughput | Thêm traffic đồng bộ | Payload/consumer copies lớn hơn |
| Backfill | Cần nguồn/lịch sử phù hợp | Có thể rebuild projection nếu đủ history |

### 8.1. Không làm mất correctness vì giảm trường

Nếu consumer cần biết **oldStatus/newStatus và event version** để tính chính xác một state machine, không được bỏ hết rồi dựa vào API fetch current state trong mọi trường hợp. Có thể chọn **state delta/projection nhỏ nhưng đầy đủ**.

### 8.2. Snapshot vs delta

Một event **statusChanged(old,new)** chứa đúng delta, nhưng consumer mất event có thể khó tự chữa. Một event có **current state + sequence** hỗ trợ replay, song không cần kèm phone/address. **Minimization và recoverability** cần thiết kế chung.

### 8.3. Lựa chọn khác: Command theo workflow

Thay vì phát contact tới cả bus, producer có thể gửi **NotificationRequested(notificationIntentRef)** tới service riêng, nơi authorized worker tra contact qua API có row/field/purpose policy và gửi qua approved provider. Đây không tự loại bỏ mọi copy (provider nhận phone), nhưng **giới hạn recipient và thời gian contact xuất hiện**.

## 9. Tenant boundary, recipient identity và authorization

Một event có tenantRef **không chứng minh producer được phép gửi cho tenant đó**. Payload có thể do client, webhook, external app hoặc compromised publisher tạo. Consumer phải phân biệt **message metadata** với **nguồn identity đã xác thực**.

### 9.1. Nguồn tin cậy

- Producer workload identity từ broker auth/mTLS/IAM.
- Approved topic/namespace + producer authorization.
- Trusted source asset/tenant mapping trong database/catalog.
- Event schema/version được ký hoặc xác minh theo trust model khi cần.
- Consumer-specific policy, principal/recipient và record ownership.
- Signed domain decision/eventRef nếu thực sự cần integrity/provenance.

Không lấy tenantId trong **baggage, HTTP header do client gửi hoặc message body** làm toàn bộ authorization.

### 9.2. Broker ACL là ranh giới coarse-grained

Quyền subscribe topic là cần thiết, nhưng khi topic chứa nhiều tenants, consumer có thể đọc tất cả messages trong topic. Một broker ACL **không tự enforce row/field purpose** bên trong JSON. Phân vùng topics, per-tenant scopes, projections hoặc consumer service với server-side PEP có thể cần thiết.

### 9.3. Multi-tenant fan-out

Một shared topic có thể phù hợp khi consumer là service internal đáng tin và có kiểm soát rộng được phê duyệt. Với external partners, ưu tiên **partner-specific event projection hoặc API/webhook gateway**; tránh cấp quyền raw shared topic.

### 9.4. Không dùng customer identifiers làm partition key nếu không cần

Partition ordering có thể dựa trên **opaqueShipmentRef** hoặc mapped surrogate key. Nhưng surrogate key còn liên kết được theo thời gian, nên vẫn cần review ACL/retention; không coi “hash” hoặc “UUID” đồng nghĩa không có dữ liệu cá nhân.

## 10. Free text, files, OCR và nội dung đa phương thức

Event payload không chỉ gồm các trường cấu trúc. Tài liệu/chứng từ, ảnh, audio, PDF, OCR text, vector embedding và free-text notes có thể chứa **dữ liệu nhạy cảm ngoài taxonomy schema ban đầu**.

### 10.1. Những anti-pattern thường gặp

- Đưa Base64 PDF chứng từ vào Kafka event để consumer tiện lấy.
- Đưa OCR text của CMND/hóa đơn vào message status chung.
- Copy chat transcript hoặc deliveryNote vào retry headers.
- Đính kèm image URL chứa bearer signature vào event fan-out.
- Gắn exception stack cùng request body vào dead-letter event.
- Phát embeddings/vector chunks và coi đó là anonymous.
- Chuyển raw AI prompt/completion vào pipeline debug/analytics.
- Serializing generic “attachments” array từ domain entity không qua field allowlist.

### 10.2. Dùng reference nhưng không dùng bearer public capability

Một event có thể chứa **documentRef** chỉ là locator; consumer sau đó gọi authenticated document gateway kiểm tra **recipient, tenant, purpose, asset version, field/redaction profile và current lifecycle**. Không đưa pre-signed URL còn hiệu lực vào topic broad subscription.

### 10.3. Metadata ẩn trong tài liệu

Một PDF đã che hình ảnh có thể còn text layer, annotations, metadata, embedded files hoặc QR/raw links. Nếu phải phát object reference, hệ thống document phải kiểm tra **actual bytes, OCR/search derivatives, labels và versions** trước khi cho recipient xem.

### 10.4. Khi nào không nên phát reference?

Nếu recipient không cần tài liệu mà chỉ cần xác nhận **evidenceAvailable=true** hoặc **status=DELIVERED**, ngay cả documentRef cũng có thể không cần. Hãy tối thiểu hóa **cả quyền khám phá tài sản**, không chỉ bytes.

## 11. Schema registry và field-level contract

Một schema giúp producer và consumer thống nhất **dữ liệu nào được phép tồn tại trong payload**, chứ không chỉ liệu JSON có parse được. Phải có **owner, version, purpose, allowedFields, forbiddenFields, category/label, retention và recipient scope**.

### 11.1. Ví dụ JSON Schema cho status event

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "ShipmentStatusChangedV2",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "eventId",
    "eventType",
    "schemaVersion",
    "shipmentRef",
    "statusVersion",
    "newStatus",
    "occurredAt"
  ],
  "properties": {
    "eventId": {"type": "string", "maxLength": 80},
    "eventType": {"const": "ShipmentStatusChanged"},
    "schemaVersion": {"const": 2},
    "shipmentRef": {"type": "string", "maxLength": 100},
    "statusVersion": {"type": "integer", "minimum": 1},
    "newStatus": {
      "enum": ["CREATED", "ASSIGNED", "DELIVERING", "DELIVERED", "CANCELLED"]
    },
    "occurredAt": {"type": "string", "format": "date-time"}
  }
}
~~~

Đây là **schema minh họa**; các constraints cụ thể cần điều chỉnh theo nghiệp vụ. Keyword **format** có semantics validation phụ thuộc implementation/configuration; không dựa vào format alone để chứng minh timestamp đáng tin. JSON Schema **không tự enforce tenant authorization hay classification**, cần policy bên cạnh.

### 11.2. Không dùng additionalProperties không giới hạn

Một schema cho phép tùy ý thêm fields có thể khiến developer bổ sung customerPhone, rawCustomerObject hoặc debugHeaders mà consumers cũ vẫn parse thành công. **additionalProperties=false** với schema/validator thích hợp giúp phát hiện bất ngờ, nhưng không thay semantic review.

### 11.3. Metadata kèm schema

~~~yaml
eventContractRef: shipment_status_changed_v2
producerRef: delivery-domain-service
approvedPurposeRefs:
  - operational_status_projection
  - approved_delivery_status_notification
allowedConsumers:
  - order-status-projection
  - approved-notification-dispatch
dataCategoryRefs:
  - business.opaque_reference
  - operational.status
allowedFields:
  - eventId
  - eventType
  - schemaVersion
  - shipmentRef
  - statusVersion
  - newStatus
  - occurredAt
forbiddenFields:
  - customerRef
  - recipientName
  - recipientPhone
  - deliveryAddress
  - deliveryNote
  - paymentDetails
  - signedEvidenceUrl
  - authorizationHeader
classificationDecisionRef: EVENT-CLASSIFICATION-DEMO
retentionPolicyRef: STATUS-EVENT-LIFECYCLE
ownerRef: DELIVERY-EVENT-OWNER
reviewOnConsumerOrSchemaChange: true
~~~

Đây là metadata governance, **không phải cấu hình Kafka/Avro đã áp vào runtime**. Phải gắn rule với producer serialization, CI schema checks, broker access và consumer policy.

## 12. Avro, Protobuf, JSON và CloudEvents: Định dạng không thay minimization

| Định dạng/chuẩn | Giá trị | Cần kiểm tra |
| --- | --- | --- |
| JSON | Dễ đọc/debug, schema optional | Unknown fields, logging raw JSON, expansion |
| JSON Schema | Validate shape/rules | Bảo mật nội dung, purpose và auth nằm ngoài |
| Avro | Schema-based binary, evolution theo công cụ | Fields mới, nullable/default và registry ACL |
| Protobuf | Typed fields, evolution theo field numbers | Unknown fields, generated object toàn domain |
| CloudEvents | Chuẩn hóa metadata event type/source/id/time | data payload vẫn có thể đầy PII |
| Custom binary | Có thể nhỏ và nhanh | Khó inspect/DLP nếu thiếu tooling |
| Envelope + objectRef | Tránh raw blob trong bus | Document gateway phải authorize |
| CDC format | Ghi insert/update/delete changes | Before/after, keys, snapshot/metadata leakage |

### 12.1. CloudEvents metadata vẫn cần review

Các thuộc tính như **source, subject, type, id, time và extensions** có thể tiết lộ URL, tenant, resourceRef hoặc business identifiers. Không đặt subject là email/phone hoặc path chứa government ID. Việc dùng đúng CloudEvents spec **không đồng nghĩa payload có privacy**.

### 12.2. Avro/Protobuf unknown fields

Tùy serializer và version, unknown fields có thể bị bỏ qua, bảo toàn hoặc chuyển tiếp. Một service proxy **không nên tự forward toàn bộ message object** chỉ vì schema mới vẫn tương thích; nó có thể đưa PII tới consumer không được duyệt. Tạo **DTO/projection theo explicit allowlist** tại egress.

### 12.3. Code generation phải tách domain và integration DTO

Dùng generated Avro/Proto class cho event contract, **không tái sử dụng JPA/ORM CustomerEntity** để auto-serialize mọi nested relation. Sự an toàn của payload cần thể hiện ngay trong type/schema và tests.

## 13. Schema evolution không được âm thầm mở rộng dữ liệu

Backward/forward compatibility chỉ trả lời “consumer có đọc được schema mới không?”, **không trả lời “field mới có được phép phát không?”**.

### 13.1. Một thay đổi schema cần đi qua các cổng

1. Ai đề xuất field mới và purpose nào?
2. Nó thuộc data category, sensitivity và joinability nào?
3. Consumer nào cần field, đã được approve chưa?
4. Có alternative như **opaqueRef, status code, enum hoặc derived band** không?
5. Topic và recipient hiện tại có phù hợp với field nhạy cảm hơn không?
6. Retention/replication/backup/replay có cần đổi không?
7. Logs, DLQ, search/BI/AI downstream có lưu field mới không?
8. Có cần **event version/topic riêng** và data migration không?
9. Có negative tests cho unknown/excess fields và field forbidden không?
10. Rollback có phát lại data cũ hoặc mở grants rộng không?

### 13.2. Ví dụ một thay đổi sai

~~~text
V1: status, occurredAt
V2: status, occurredAt, customerPhone
Reason given: a new consumer might need phone later
~~~

Điều này có thể hợp lệ về mặt schema nhưng **không hợp lệ về minimization** nếu topic được nhiều consumer/retained lâu. Tốt hơn tạo **notification intent/authorized contact lookup** riêng, hoặc một projection chỉ cho consumer cụ thể với review.

### 13.3. Không tái sử dụng field number/name sai

Với Protobuf, việc xóa và tái dùng field numbers/names có thể tạo ambiguity hoặc security bugs ở consumers cũ; thực hiện **reserve/deprecation** theo quy tắc encoding và schema governance cụ thể. Với Avro/JSON, review defaults, unions và optional fields vì **optional không đồng nghĩa data được phép gửi**.

### 13.4. Version đóng vai trò evidence

Audit cần lưu **contract version, producer build/version, deployed schema ID, classification decision và verification result**, không chỉ text “schema validated”. Một deployment có thể dùng schema cũ dù registry đã publish version mới.

## 14. Transactional outbox: Tránh lưu full entity trong bảng outbox

Outbox giúp liên kết việc thay đổi database và ghi một record event trong cùng transaction, rồi một relay phát event tới broker. Nó không tự làm sạch payload; nếu outbox chứa full customer JSON, dữ liệu raw đã được sao chép ngay trong database.

~~~mermaid
flowchart TD
    A[Authorized business transaction] --> B[(Business tables)]
    A --> C[Build minimal integration event]
    C --> D[(Outbox minimal payload)]
    D --> E[Relay / schema validator]
    E --> F[(Approved topic)]
    F --> G[Consumer-specific projection]
    H[Data category and purpose policy] --> C
    H --> E
    I[Outbox cleanup / retention] --> D
~~~

### 14.1. Mẫu SQL outbox tối giản

~~~sql
-- Ví dụ PostgreSQL cho môi trường sandbox.
CREATE TABLE integration_outbox (
    event_id          TEXT PRIMARY KEY,
    tenant_scope_ref  TEXT NOT NULL,
    event_type        TEXT NOT NULL,
    aggregate_ref     TEXT NOT NULL,
    aggregate_version BIGINT NOT NULL,
    schema_version    INTEGER NOT NULL,
    payload_json      JSONB NOT NULL,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    published_at      TIMESTAMPTZ NULL
);
~~~

Không lưu access token, user profile, evidence bytes trong outbox. Các trường aggregateRef/tenantScopeRef có thể liên kết người nên cần **ACL/retention/classification**.

### 14.2. Atomicity và concurrency

Trong cùng DB transaction, cập nhật trạng thái đơn và insert một outbox record có **eventId/version**. Relay sau đó có thể phát **ít nhất một lần** tùy cơ chế: crash sau publish nhưng trước mark published có thể gây duplicate. Consumer cần **idempotency** thay vì yêu cầu outbox ghi raw entity để tự sửa.

### 14.3. Outbox không phải audit repository vĩnh viễn

Nếu business cần lưu lịch sử giao dịch, xây **domain event/audit storage** với mục đích riêng; không giữ outbox vô thời hạn “để tiện debug”. TTL/cleanup chỉ được chạy sau khi đảm bảo **delivery semantics, retention obligations và recovery**.

### 14.4. Outbox và encrypted data

Mã hóa outbox có thể giảm rủi ro khi lưu, nhưng người có DB read hoặc service decrypt có thể vẫn thấy raw values. **Không copy field không cần** là biện pháp khác và thường ưu tiên hơn.

## 15. CDC và event payload: Before/after thường rộng hơn consumer cần

CDC tools có thể đọc transaction log và phát **row changes**. Tùy connector/mode, payload có thể chứa **before/after images, primary key, transaction metadata, source database identifiers, snapshot markers** hoặc toàn row.

### 15.1. Ví dụ rủi ro

~~~json
{
  "op": "u",
  "before": {
    "orderRef": "SYN-ORDER-041",
    "recipientPhone": "PLACEHOLDER-DO-NOT-EMIT",
    "status": "ASSIGNED"
  },
  "after": {
    "orderRef": "SYN-ORDER-041",
    "recipientPhone": "PLACEHOLDER-DO-NOT-EMIT",
    "status": "DELIVERED"
  }
}
~~~

Nếu purpose chỉ cần status transition, CDC raw trước/sau có thể phát phone hai lần cho mỗi update, và nhiều bản thêm trong log/queue. **Không tự coi CDC là một integration event đã qua minimization**.

### 15.2. Giảm dữ liệu trong CDC pipeline

- Ưu tiên **source projection/table riêng** hoặc connector field filtering đáng tin khi phù hợp.
- Chỉ gửi **changed fields** hoặc status projection theo contract, không cả row.
- Khi cần full data cho replication/DR hợp lệ, **tách topic restricted** khỏi consumer analytics/notifier.
- Hạn **snapshot/backfill và schema history topics** theo source data categories.
- Review **before/after, delete/tombstone, row keys, transaction metadata, headers**.
- DLP trên payload thực tế; encrypted/binary data có thể cần scanner tương thích.
- Không cho BI consumer subscribe raw CDC topic để “dễ dựng view”.
- Quản trị **connector credentials, database permissions, topic ACL, retention/compaction, DLQ và retries**.

### 15.3. Raw CDC có mục đích chính đáng nhưng boundary hẹp

Database recovery hoặc authorized warehouse ingestion có thể cần state rộng. Khi đó phải dùng **restricted data plane với recipient, location, encryption/key scope, retention và field policies riêng**; không public một raw stream đa mục đích.

### 15.4. Snapshot connector không đồng nghĩa chỉ capture event mới

Một connector có thể bắt đầu bằng snapshot toàn bảng rồi stream changes. Cần review **initial snapshots, catch-up logs, restart behavior và schema migrations** để không vô tình phát lịch sử dữ liệu ngoài mục đích.

## 16. Routing, fan-out và recipient-specific projections

Một event chung gửi tới nhiều systems gây **broadest-recipient risk**. Nếu chỉ một consumer cần field nhạy cảm, việc đưa field đó vào topic chung khiến mọi subscriber có thể tiếp cận nó.

### 16.1. Tách public/minimal và restricted data flows

~~~mermaid
flowchart TD
    A[Shipment changed] --> B[Approved event mapper]
    B --> C[Status-only topic]
    B --> D[Restricted workflow intent]
    C --> E[BI count projection]
    C --> F[Partner status gateway]
    D --> G[Authorized notification worker]
    G --> H[Contact vault / permitted lookup]
    H --> I[Approved delivery provider]
    J[Classification, recipient and purpose policy] --> B
    J --> F
    J --> G
~~~

Trong mô hình này, contact không cần đi qua status-only topic. Restricted intent vẫn có thể chứa opaque refs nên cần ACL/retention. Gateway ngoài hệ thống phải chuyển **opaque IDs theo recipient**, không chuyển internal tenant/customer IDs không cần.

### 16.2. Tránh copy rồi strip ở consumer

Thiết kế producer phát raw vào cùng topic và nhờ Consumer B “tự bỏ phone” không ngăn **broker storage, DLP alerts, debug consumer, DLQ và data lake sink** nhận raw. Một topic chỉ cần status phải **không có phone ngay trong bytes đã publish**.

### 16.3. Topic-per-tenant không phải giải pháp mặc định

Tạo một topic riêng mỗi tenant có thể tăng operational cost, metadata complexity và error surface. Chọn **partition strategy, ACL, stream privacy boundaries và recipient-specific egress** dựa tenant count/trust model; không đánh đổi isolation lấy vô số artifacts vô chủ.

### 16.4. Routing có thể vô tình leak metadata

Nếu topic name chứa raw client email hoặc tenant legal name, control plane logs vẫn có PII. Dùng **opaque tenant code/approved service namespace** và hạn catalog visibility.

## 17. Message broker permissions và encryption

Giảm payload không thay **bảo mật đường vận chuyển và quyền subscribe**. Cần phối hợp:

| Control | Giúp gì? | Không tự đảm bảo |
| --- | --- | --- |
| mTLS/SASL/managed identity | Xác thực kết nối/workload | Consumer có đúng purpose |
| Topic ACL | Hạn publish/subscribe | Field/row-level auth trong payload |
| Network isolation | Giảm exposure endpoints | Authorized service không leak raw |
| Encryption in transit | Chống nghe lén trên mạng | Broker/consumer không thấy plaintext |
| Encryption at rest | Bảo vệ lưu trữ/broker disks | Người có quyền đọc topic không thấy raw |
| Message payload encryption | Giới hạn người có key decrypt | Mục đích/retention đúng và metadata ẩn |
| Separate keys per sensitivity | Hạn blast radius | Không phát dữ liệu thừa |
| Schema validation | Bắt sai định dạng/fields | Không chứng minh permissions |
| DLP/content filtering | Bắt một số dữ liệu nhạy cảm | False negatives/unstructured payload |
| Broker quotas | Hạn abuse và chi phí | Không chặn disclosure hợp lệ nhưng quá rộng |
| Audit | Điều tra principal/action | Không tự xóa external copies |

### 17.1. Mã hóa không phải minimization

Một message có full CustomerEntity nhưng được encrypt vẫn là **một bản sao của full CustomerEntity**. Recipient có key có thể đọc. Muốn chia sẻ ít hơn, phải bỏ fields hoặc tách data plane theo purpose.

### 17.2. ACL với shared principal

Nếu mọi consumers dùng chung broker credential, khó biết service nào subscribe vào topic. Dùng **per-workload identities**, scoped privileges, rotation và periodic review. Không cho read-all topic groups chỉ vì dễ vận hành.

### 17.3. KMS và key sharing

Nếu dùng encrypted sensitive events, review **producer key, recipient decrypt scope, key rotation, backup, holds và revocation**. Destroy một key dùng cho nhiều archived topics có thể phá dữ liệu cần giữ hợp lệ; plaintext đã tải không biến mất khi key revoked.

## 18. Trace context, correlation và metadata minimization

Observability rất cần để theo dõi event qua producer–broker–consumer, nhưng tracing metadata có thể tạo **kênh tiết lộ phụ**.

### 18.1. Những thứ nên hạn trong headers

| Header | Rủi ro |
| --- | --- |
| traceparent | Correlation kỹ thuật; không là authentication |
| tracestate | Opaque vendor state có thể chứa metadata không nên lan |
| baggage | Có thể mang customerEmail, tenantId hoặc dữ liệu khác |
| authorization | Token/credential, không copy |
| session-id | Có thể là credential/linkable identifier |
| customer-email | PII không cần cho tracing |
| orderRef/customerRef raw | Linkability và metadata scope |
| debug-request-body | Sao chép full raw payload |
| message-error | Exception có thể chứa request data |
| producer-build-id | Thường phục vụ debug, vẫn cần inventory |

### 18.2. Không tin tenant trong baggage

Một client có thể gửi **baggage: tenant=other-tenant**; propagation không xác thực. Broker/consumer authorization phải dựa vào **authenticated producer identity và trusted domain scope**, không lấy baggage làm quyền.

### 18.3. Audit và distributed traces phục vụ mục đích khác nhau

Trace có thể được sampled và thiếu sự kiện. Nếu cần bằng chứng về publish/revoke/delete, xây **audit có actor/workload, eventRef, decision, target và outcome** theo policy; không coi trace ID là audit record đầy đủ.

### 18.4. Không log raw payload để sửa lỗi nhất thời

Khi một consumer parse fail, nhiều đội dùng logger.error(message.toString()). Điều đó có thể copy PII tới SIEM/APM, logs và tickets. Tốt hơn ghi **eventId, schemaId, topicRef, error code, sanitized field path**, rồi chỉ truy cập raw evidence trong restricted investigation process khi thực sự cần.

## 19. Idempotency, ordering và payload minimization

Một integration event nên đủ dữ liệu để xử lý duplicate/out-of-order mà không cần full entity.

### 19.1. Event IDs và per-aggregate versions

~~~json
{
  "eventId": "EVT-SYN-0042",
  "shipmentRef": "SHIPMENT-SYN-0041",
  "statusVersion": 18,
  "newStatus": "DELIVERED",
  "occurredAt": "2026-11-30T09:01:00Z"
}
~~~

- **eventId** nhận diện lần publish/business change cho dedup.
- **shipmentRef** là khóa aggregate được phép theo contract.
- **statusVersion** do source có authority tăng đơn điệu trong scope aggregate.
- **occurredAt** giúp hiển thị/điều tra, không luôn đủ để xác định thứ tự do clock skew.
- **schemaVersion** và policy version nên tồn tại nếu cần parse/verify.

### 19.2. Receiver idempotency

Consumer giữ **processed eventId** hoặc **lastAppliedVersion per resource** phù hợp semantics. Nếu event bị phát lại, không gửi thêm SMS hoặc ghi lùi status. Nhưng cần chọn dedup duration/retention theo replay window và business contract; quá ngắn có thể cho duplicate cũ đi qua.

### 19.3. Không so version độc lập

Một **source statusVersion** không thể trực tiếp so với **deletion decision ledgerVersion** nếu chúng thuộc hai sequence khác nhau. Cần precedence logic dựa domain decision/current ledger, không so số rồi quyết định sai dữ liệu phải xóa hay phát lại.

### 19.4. Message keys và ordering

Kafka-like partition ordering phụ thuộc partition/key và producer conditions. Một event stream có thể reorder khi đổi key, retry, multi-producer, failover hoặc consume song song. **Versioned events** giúp phát hiện stale updates, không tự đảm bảo đúng business state nếu một số sự kiện bị thiếu.

## 20. Retry, DLQ, replay và dữ liệu nhạy cảm lưu lâu

Retry và dead-letter queue là **bản sao**, không chỉ một kỹ thuật reliability. Một raw event có thể xuất hiện đồng thời trong main topic, retry topic, DLQ, consumer logs và backup.

### 20.1. Anti-pattern error envelope

~~~json
{
  "errorType": "CONSUMER_FAILED",
  "originalEvent": {
    "fullCustomerObject": "DO-NOT-DUMP-HERE"
  },
  "exception": {
    "rawMessage": "Could include name, phone, address or token"
  },
  "requestHeaders": {
    "authorization": "DO-NOT-COPY"
  }
}
~~~

Tốt hơn:

~~~json
{
  "eventRef": "EVT-SYN-0042",
  "topicRef": "STATUS-TOPIC-V2",
  "schemaVersion": 2,
  "failureCode": "INVALID_STATUS_TRANSITION",
  "attempt": 3,
  "sourceDecisionRef": "DECISION-SYN-041",
  "evidenceRef": "EVIDENCE-SYN-042"
}
~~~

Đây là **safe error metadata example**, không có raw payload. Nếu cần giữ nguyên event để replay, nó phải nằm trong **restricted payload store/queue** có purpose/ACL/retention riêng, không copy lần nữa vào error logs.

### 20.2. Trước khi replay

1. Validate **schema/version** và source provenance.
2. Check **current tenant/resource permission**.
3. Check **retention/deletion/hold decisions** và whether old payload may be processed.
4. Detect stale event by version/ledger.
5. Apply idempotently, không tạo side effects lặp ngoài chủ đích.
6. Chọn recipient/field contract hiện hành; không forward old raw fields.
7. Ghi outcome/evidence và xử lý retention của replay copies.
8. Nếu không thể xác minh, đặt **QUARANTINED/REVIEW**, không fail-open.

### 20.3. Retry và duplication có thể tăng số nơi chứa PII

Message quá giàu dữ liệu tạo privacy cost mỗi khi retry. **Payload tối thiểu giảm blast radius** ở các failure modes, đồng thời giúp DLQ ít chứa dữ liệu liên hệ/chứng từ hơn.

### 20.4. Không dùng DLQ như data warehouse

DLQ giữ sự kiện thất bại để điều tra và sửa, không phải nguồn export raw lâu dài. Cần TTL/owner/retention theo risk, tránh xóa mù khi cần forensic hold nhưng cũng không giữ vô thời hạn “phòng khi cần”.

## 21. Retention và log compaction: Xóa thông điệp không đơn giản

Một broker có thể giữ messages theo **thời gian, kích thước, compaction, tiered storage, mirror/replication hoặc snapshot**. Độ dài retention thực tế chịu cấu hình provider, consumer lag, segment lifecycle và archival policy.

### 21.1. Tách mục tiêu lifecycle

| Bản sao | Mục đích | Điều cần quản trị |
| --- | --- | --- |
| Main status topic | Event delivery/replay | Retention và subscriber list |
| Outbox table | Reliable publish | Cleanup sau publish/ack theo thiết kế |
| Consumer inbox/dedup table | Idempotency | Chỉ refs/version và TTL phù hợp replay |
| Retry queue | Retry có kiểm soát | Max attempts, backoff, TTL |
| DLQ | Quarantine lỗi | Restricted access, review deadline |
| Compact topic | Last value per key theo compaction semantics | Old records tồn tại trước cleanup, keys/linkability |
| Stream archive | Backfill/forensic | Owner, field classification, retention |
| Broker replica | High availability | Region/key/admin access |
| Search/BI projection | Consumer result | Data minimization, deletion/correction |
| Metrics/logs/APM | Quan sát pipeline | Metadata allowlist, no raw payload |
| External webhook provider | Recipient receives data | Contract, onward copies, delete plan |
| DR backup | Recovery | Restore gate cho stale events/permissions |

### 21.2. Log compaction không phải xóa mọi dấu vết

Trong Kafka-style compacted topics, compaction thường chỉ giữ hoặc hợp nhất records theo **key** trong quá trình dọn dẹp bất đồng bộ. Việc publish một tombstone và nhìn consumer thấy delete **không chứng minh mọi segment, replica, backup, log export đã bị xóa ngay**. Key có thể còn ở hệ thống ngoài.

### 21.3. Không giữ messages cho mục đích dự đoán tương lai

Câu “để 10 năm phòng khi AI cần” không tự là purpose. Retention phải có **owner, approved need, backup lifecycle, data categories và recipient**. Không khẳng định mốc ngày chung khi pháp luật/chính sách chưa được xác minh.

### 21.4. Time-to-live và late consumers

Giảm retention quá ngắn có thể làm consumer chậm bị thiếu events. Thay vì giải quyết bằng cách giữ full PII lâu hơn, cân nhắc **periodic sanitized snapshots, minimal state events, authorized re-sync API hoặc targeted backfill** có lifecycle riêng.

## 22. Deletion, tombstone và correction propagation

Khi nguồn có quyết định xóa hoặc sửa thông tin, message pipeline cần tránh **phát lại dữ liệu cũ** hoặc cho một consumer rehydrate giá trị đã bị dispose.

### 22.1. Control events tối thiểu

~~~json
{
  "eventId": "EVT-SYN-DELETE-041",
  "eventType": "ResourceDispositionChanged",
  "resourceRef": "SHIPMENT-SYN-0041",
  "decisionRef": "DISPOSITION-SYN-041",
  "decisionKind": "DELETE_APPROVED",
  "decisionVersion": 3,
  "occurredAt": "2026-11-30T09:10:00Z"
}
~~~

Không phát raw phone/address trong message xóa chỉ để giải thích sẽ xóa cái gì. **resourceRef** phải được giải quyết theo trusted domain mapping; không biến message này thành API cho user tùy ý xóa tài nguyên khác tenant.

### 22.2. Tombstone và semantic deletion khác nhau

| Khái niệm | Ý nghĩa | Không thể suy |
| --- | --- | --- |
| Domain deletion event | Quyết định có authority theo business/privacy workflow | Mọi copy đã xóa |
| Kafka tombstone (null value theo key) | Thường dùng để xóa key khỏi compacted state | Mọi segment/backup sạch ngay |
| TTL expiration | Record hết hạn theo storage policy | Đã xử lý external copies |
| Consumer delete | Local projection được xóa | Raw event trên broker còn không |
| Key revocation | Không còn decrypt qua key path xác định | Plaintext đã xuất biến mất |
| Access revoke | Người nhận không còn quyền theo đường test | Bytes đã xóa vật lý |
| Backup expiry | Snapshot không còn theo lifecycle | Còn copies ngoài inventory không |

### 22.3. Out-of-order và “hồi sinh” dữ liệu

~~~text
source order version=21: address corrected
source disposition ledger=8: delete approved

consumer receives:
  DELETE decision
  then stale address update from retry/DLQ

Unsafe:
  UPSERT stale address -> customer data reappears

Required:
  authorize/reconcile with current decision ledger
  reject stale or forbidden upsert
  verify serving and downstream targets
~~~

Không so **version 21** của aggregate với **version 8** của deletion ledger như thể chung một sequence. Cần precedence và watermark của từng nguồn, với contract rõ ràng.

### 22.4. Legal hold và xử lý khác nhau theo copy

Một hold có thể yêu cầu giữ đúng chứng từ/version trong vault nhưng **không cho phép status topic tiếp tục phát phone hoặc BI tiếp tục truy cập raw address**. Preserve, restrict processing và delete là các quyết định khác nhau theo scope.

### 22.5. Sửa dữ liệu sai

Khi orderRef bị gắn nhầm tenant hoặc address sai, có thể cần phát **correction/retraction event** tối thiểu và xử lý downstream. Đừng phát lại toàn bộ profile để yêu cầu consumer tự so; gửi decisionRef/resourceRef/version và replacement fields đã được duyệt.

## 23. Privacy-aware replay và restore gates

Một backup topic chứa events cũ có thể được khôi phục sau khi dữ liệu nguồn đã thay đổi hoặc bị xóa. **Replay không được coi là miễn quy tắc retention và authorization hiện hành**.

### 23.1. Runbook replay an toàn

~~~text
1. Authenticate replay operator/workload
2. Verify approved purpose and target scope
3. Inventory source topic versions and sensitive fields
4. Resolve current schema/classification/consumer contracts
5. Load current deletion, correction, revoke and hold decisions
6. Validate event provenance, keys and source versions
7. Map old payload into current minimal projection
8. Skip or quarantine forbidden/stale events
9. Write to restricted replay target, not default public bus
10. Rate-limit side effects and deduplicate
11. Verify downstream data/authorization outcomes
12. Record per-target evidence and purge temporary artifacts
~~~

### 23.2. Replay không nên kích hoạt lại tác vụ bên ngoài

Một NotificationRequested cũ có thể khiến worker gửi lại email/SMS cho khách sau nhiều tháng. Consumer phải phân biệt **projection rebuild** với **side-effectful delivery**, và kiểm tra current purpose/consent/status/idempotency trước khi gọi provider. Có thể tạo **replay mode** chỉ dựng state, không phát tác vụ bên ngoài.

### 23.3. Data classification sau khi đổi field

Một field được nâng nhãn từ Internal lên Restricted kể từ lần phát cũ; restore event V1 phải dùng **current protection requirements** khi phục vụ/egress. Không chỉ đọc label tag cũ trong message để hạ kiểm soát.

### 23.4. Không mở bulk reader chỉ vì backfill

Backfill cần khối lượng lớn nhưng không có nghĩa cấp SELECT entire topics/raw CDC cho developer account. Dùng **service identity riêng, timeboxed access, recipient-specific re-projection, output verification và audit**.

## 24. Consumer-side safeguards: Không tin payload đến từ broker là hợp lệ

Broker xác thực producer và kiểm tra ACL giúp giảm rủi ro, nhưng consumer phải giả định một message có thể **stale, malformed, unexpected, malicious hoặc bị phát bởi compromised authorized publisher**.

### 24.1. Các bước kiểm tra tại consumer

1. Validate trusted source topic/workload/producer identity.
2. Validate eventType, schemaId/schemaVersion và maximum payload size.
3. Enforce recipient-specific **allowed event types và fields**.
4. Resolve tenant/resource scope từ trusted registry khi cần.
5. Authorize domain action ở thời điểm xử lý, đặc biệt khi dùng contact, document, payment hoặc cross-tenant reference.
6. Check **status version, duplicate eventId và current disposition**.
7. Limit logging/debug fields.
8. Project only approved fields vào local store/search/index.
9. Restrict nonprod test output và outbound integration targets.
10. Produce evidence/metrics metadata-only.

### 24.2. Consumer không nên bỏ qua fields thừa và mặc định an toàn

Nếu producer phát phone ngoài contract mà consumer chỉ đọc status, dữ liệu thừa **vẫn đã được publish**. Consumer có thể reject/quarantine unexpected fields, report contract violation và ngăn further relay, nhưng source-side minimization vẫn phải sửa.

### 24.3. Không tin header do client gửi là auth

Traceparent, baggage và custom tenant header **không phải user identity**. Authenticated workload và domain permission phải được tách khỏi correlation, có lifecycle riêng.

### 24.4. Tách service identity và end-user identity

Một Kafka consumer thường chạy bằng service account. Nếu processing hành động thay user, cần **approved delegation/purpose representation** từ hệ thống đáng tin, không đưa raw JWT access token của end user vào message để dùng nhiều giờ sau. Token có thể hết hạn, bị revoke hoặc lộ ở bus.

## 25. External webhook và recipient-specific payloads

Khi message được chuyển sang webhook hoặc third-party API, nó trở thành **data sharing qua trust boundary**. Đối tác có thể không cần internal orderRef/tenantRef, càng không cần raw customer profile.

### 25.1. Một webhook tối thiểu

~~~json
{
  "eventId": "EVT-PARTNER-SYN-041",
  "eventType": "ShipmentStatusChanged",
  "recipientShipmentRef": "PARTNER-REF-SYN-41",
  "status": "DELIVERED",
  "occurredAt": "2026-11-30T09:00:00Z"
}
~~~

**recipientShipmentRef** là reference đã map theo hợp đồng; không dùng trực tiếp customer ID nội bộ. Nếu partner không cần eventId toàn cục, có thể dùng recipient-scoped id để tránh correlation xuyên partner.

### 25.2. Gateway phải enforce recipient contract

- Verify partner identity (mTLS, signed webhook, OAuth/app credential theo thiết kế).
- Resolve tenant/partner mapping từ server, không tin payload tự nhận.
- Chọn **approved fields** theo contract/schema version.
- Chặn field có category nhạy cảm vượt purpose.
- Hạn volume/bulk export và retry.
- Ngăn redirect/forward credential tới host lạ.
- Kiểm tra provider region, retention, onward sharing và lifecycle.
- Không in raw callback URLs chứa secrets vào log.
- Có phương án revoke/disposition với external recipient.
- Không cho replay gửi lại side effects trái workflow.

### 25.3. ACK không chứng minh quyền xử lý dữ liệu

Webhook HTTP 200 chỉ chứng minh một mức nhận/xử lý theo protocol, **không chứng minh đối tác đã lưu an toàn, xóa dữ liệu thừa hoặc cấm onward sharing**. Phải có contract và evidence phù hợp khi yêu cầu.

### 25.4. Không lấy “ký payload” làm lý do gửi quá rộng

HMAC/signature hỗ trợ integrity/authenticity khi áp đúng, nhưng payload chứa full PII vẫn bị bên nhận đọc. **Minimization và authentication là hai lớp khác nhau**.

## 26. Masking, tokenization, encryption và precision reduction

Một event có thể cần mang thông tin liên quan người nhận, nhưng hãy chọn **hình thức ít nhạy cảm đủ dùng** và phân biệt các kỹ thuật:

| Kỹ thuật | Tác dụng | Giới hạn |
| --- | --- | --- |
| Omit field | Không phát dữ liệu không cần | Consumer có thể phải fetch riêng |
| Projection | Chỉ fields/rows phục vụ use case | Ids có thể vẫn liên kết |
| Coarsening | Zone thay address; day thay exact time | Nhóm nhỏ vẫn có inference risk |
| Aggregation | COUNT/status totals | Differencing/rare groups có thể leak |
| Masking | Che một phần raw value | Metadata/partial value còn linkable |
| Pseudonymization | Thay id bằng surrogate/token | Mapping và cross-system linkage tồn tại |
| Tokenization | Tách raw value và mapping vault | Token/mapping still sensitive; ACL cần thiết |
| Hashing | Giá trị biến đổi một chiều kỹ thuật | Low entropy/reidentification/dictionary attacks |
| Encryption | Bảo vệ trong truyền/lưu với keys | Người có key có thể xem; vẫn full data |
| Synthetic data | Mô phỏng nguồn/hành vi | Model-trained outputs có thể memorize |
| DLP filtering | Detect/block một số nội dung | False negatives, binary/encoded evasion |

### 26.1. Thứ tự quyết định

Ưu tiên **bỏ field → giảm độ chi tiết → projection/correct recipient → bảo vệ transport/storage/keys**. Không bắt đầu bằng “mã hóa full customer entity rồi phát cho mọi topic”; encryption không trả lời câu hỏi **vì sao cần dữ liệu đó**.

### 26.2. Reference có thể trở thành surrogate identity

Một opaque stable ID được dùng xuyên Notification, BI, Fraud và Partner có thể cho phép join theo người trong thời gian dài. Có thể cần **recipient-scoped aliases, lifecycle-bound IDs hoặc safe mapping layer**; chọn theo domain constraints và authorization.

### 26.3. Không copy raw vào metadata để giảm body

Bỏ phone khỏi JSON body nhưng đặt phone làm Kafka key, correlation ID, header hoặc topic name **không phải minimization**. Review **envelope, broker metadata và telemetry** cùng với payload.

## 27. Logging, tracing, metrics và DLP cho event data

Producer/consumer thường được debug bằng logs hoặc traces; một serialization exception có thể dump entire object. Đó là đường **nhân bản payload không chủ đích**.

### 27.1. Fields an toàn hơn cho observability

~~~json
{
  "eventRef": "EVT-SYN-0041",
  "eventType": "ShipmentStatusChanged",
  "schemaVersion": 2,
  "producerService": "delivery-service",
  "consumerService": "order-projection",
  "resultCode": "APPLIED",
  "processingLatencyMs": 14,
  "payloadSizeBand": "small",
  "policyVersion": "EVENT-MIN-V5"
}
~~~

Đây là ví dụ metadata kỹ thuật, không có raw customer/recipient details. EventRef và service identifiers vẫn cần ACL và retention nếu liên kết được với cá nhân/case.

### 27.2. Không log những gì?

- Full event JSON/Avro body hoặc CustomerEntity.ToString().
- Request/response payload chứa phone/address/free text.
- Signed evidence URL, access/refresh token, Authorization, Cookie.
- Headers baggage mang identifiers, session info hoặc secret.
- Raw exception text/stack được trộn dữ liệu người dùng.
- Kafka message key nếu nó là raw customer ID.
- DLP scanner matched excerpts chứa dữ liệu nguồn.
- SQL binds và broker credentials.
- AI prompt/completion dùng để enrich event.
- Retry/dead-letter payload được gửi sang SIEM có recipient rộng.

### 27.3. Metrics cardinality

Không dùng eventId/customerRef/orderRef/email làm metrics label khi chỉ cần **service, eventType, consumer group class, policy version, error code, count bands**. High-cardinality labels làm tăng chi phí và có thể lộ identifiers qua dashboards.

### 27.4. DLP có thể cần dữ liệu, nhưng chỉ đúng scope

Nếu DLP scanner đọc raw payload, đó cũng là một **processor/recipient** cần purpose, region, ACL và retention. Cần ưu tiên **producer contract/schema validation**, dùng content scan như defense-in-depth cho free text/unstructured data.

## 28. Monitoring và đo hiệu quả minimization

Một team có thể nói “đã giảm payload 70%”, nhưng nếu 30% còn lại chứa full phone và signed URLs, mục tiêu privacy chưa đạt. Cần đo **field-level exposure, recipient scope và bytes thực**.

| Chỉ số | Ý nghĩa | Giới hạn |
| --- | --- | --- |
| Avg/P95 event bytes by type | Chi phí/kích thước | Nhỏ không đồng nghĩa an toàn |
| Forbidden field detection rate | Có raw fields bị cấm xuất hiện? | DLP có false negatives |
| Unexpected schema fields | Producer lỡ thêm field? | Semantic values có thể thay đổi |
| Full-entity serialization findings | Có auto DTO spread/nested entity? | Static scan không bao quát runtime |
| Sensitive events on broad topics | Topic ACL so với sensitivity | Cần owner/purpose context |
| Consumers per topic | Fan-out exposure | Số ít vẫn có thể có unapproved recipient |
| Raw CDC feed subscriptions | Ai đọc before/after? | Connection privileges còn khác |
| DLQ sensitive backlog | Có bao nhiêu stuck raw events? | Counter không nói content trực tiếp |
| Retry/replay volume | Copy amplification | Legitimate retry vẫn cần minimization |
| Retention/compaction lag | Dữ liệu tồn tại bao lâu? | Không chứng minh external copies sạch |
| Unverified external exports | Recipient nào thiếu evidence? | ACK không phải verified |
| Schema change approvals | Field additions có review? | Approval không chứng minh deployment |
| Unexpected identifier/linkability | Có correlation xuyên boundary? | Cần risk assessment |
| Deletion/correction propagation lag | Stale state ở đâu? | Source decision không là per-target proof |
| Event ingestion payload in logs | Có raw message dump? | Query không thấy không chứng minh không có |
| Duplicate side effects | Replay gây phát SMS lặp? | Idempotency scope/tracking |
| Time to quarantine policy breach | Containment có kịp không? | SLA theo risk, không chung |
| Synthetic fixture coverage | Có test không dùng production? | Synthetic chưa đủ cho mọi scenario |

### 28.1. Đừng đo bằng raw event samples trong metrics

Metrics có thể lấy **length, eventType, schema ID, policy version, field-presence flags** đã review. Không gửi raw payload vào một pipeline telemetry khác chỉ để thống kê.

### 28.2. Phân biệt controls trước và sau broker

Thống kê **producer emission tests** (đã hạn ở nguồn), **broker sampling/scan** (bytes thực sự phát), **consumer projection tests** (dữ liệu downstream) và **lifecycle tests** (copies/retention) riêng. Một cổng PASS không thay cả chuỗi.

## 29. Policy-as-code cho Event payload minimization

Pseudo YAML sau diễn đạt hợp đồng bảo vệ dữ liệu, **không phải cấu hình Kafka/RabbitMQ/Confluent chạy trực tiếp**:

~~~yaml
policy_id: event_payload_minimization
version: 5
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION

defaults:
  unclassified_field: reject_or_review
  unknown_consumer_purpose: deny_subscribe_or_export
  raw_entity_serialization: forbidden
  client_supplied_tenant_identity: untrusted
  raw_authorization_or_cookie_header: forbidden
  signed_url_in_message: forbidden
  full_payload_logging: forbidden
  unknown_schema_version: quarantine
  replay_after_deletion_without_review: deny

contracts:
  - eventType: ShipmentStatusChanged
    schemaVersion: 2
    approvedPurposeRefs:
      - operational_status_projection
    allowedBodyFields:
      - eventId
      - eventType
      - schemaVersion
      - shipmentRef
      - statusVersion
      - newStatus
      - occurredAt
    forbiddenFields:
      - recipientPhone
      - customerProfile
      - deliveryAddress
      - deliveryNote
      - evidenceBytes
      - signedEvidenceUrl
      - paymentToken
      - requestHeaders
    headerAllowlist:
      - event-type
      - schema-id
      - correlation-id
      - traceparent
    keyPolicyRef: opaque_per_resource_reference
    classificationDecisionRef: EVENT-CLASS-DEMO-V2
    topicRef: STATUS-TOPIC-V2
    allowedConsumerRefs:
      - order-status-projection
      - approved-status-gateway
    retentionPolicyRef: STATUS-TOPIC-LIFECYCLE
    subjectAuthorizationRequiredAtExternalEgress: true

    lifecycle:
      deletionLedgerReconciliation: required
      correctionAndVersionCheck: required
      replaySideEffectsDisabledByDefault: true
      dlqScopeAndExpiryRequired: true

governance:
  sourceInventoryAndOwnerApproval: true
  validateActualSerializedBytes: true
  requireSchemaFieldDiffReview: true
  testBrokerKeyAndHeaders: true
  providerRegionAndRecipientReview: true
  auditMetadataOnly: true
  perTargetVerification: true
~~~

### 29.1. Rule nào thực thi ở đâu?

| Rule | Enforcement point |
| --- | --- |
| AllowedFields | DTO/serializer + CI contract tests |
| No unexpected headers | Publisher adapter + broker interceptor nếu có |
| Producer/workload identity | Broker auth/IAM/ACL |
| Event provenance/version | Consumer validator |
| Tenant/resource permission | Trusted domain policy/PDP, never baggage |
| External recipient fields | Webhook/API gateway |
| Topic retention and DLQ | Broker/worker storage configs |
| Deletion/replay protection | Lifecycle ledger + serving gate |
| No raw logs | Logger/APM SDK/collector sanitization |
| Model/provider copy policy | External data recipient governance |
| Schema evolution approval | CI/CD registry and owner reviews |

### 29.2. Không đưa business secrets vào YAML contract

Hợp đồng lưu **refs, rule IDs, purpose codes và field names**; không lưu bearer tokens, raw phone, real customer emails hoặc keys để tạo ví dụ. Metadata governance cũng cần quyền nếu disclosure có thể tiết lộ cấu trúc nội bộ.

### 29.3. Chính sách hiệu lực khác tài liệu chính sách

Được approve trong catalog không chứng minh producer thực sự không serializes extra fields hoặc connector không dùng raw CDC. Phải **capture emitted bytes trong isolated test, inspect schema/headers/keys, verify broker ACL và per-consumer output**.

## 30. Java/Spring Boot: DTO event không chứa domain entity

Ví dụ Java sau minh họa **explicit projection**. Mã nhấn vào việc xây DTO tối thiểu thay vì serializing JPA entity. Các interface domain là **giả định**, không phải ứng dụng Spring Boot hoàn chỉnh.

~~~java
import java.time.Instant;
import java.util.Set;

public record ShipmentStatusChangedV2(
        String eventId,
        String eventType,
        int schemaVersion,
        String shipmentRef,
        long statusVersion,
        String newStatus,
        Instant occurredAt
) {
    public ShipmentStatusChangedV2 {
        if (!"ShipmentStatusChanged".equals(eventType)) {
            throw new IllegalArgumentException("invalid eventType");
        }
        if (schemaVersion != 2) {
            throw new IllegalArgumentException("unsupported schemaVersion");
        }
        if (shipmentRef == null || shipmentRef.isBlank()) {
            throw new IllegalArgumentException("missing shipmentRef");
        }
        if (!Set.of("CREATED", "ASSIGNED", "DELIVERING",
                    "DELIVERED", "CANCELLED").contains(newStatus)) {
            throw new IllegalArgumentException("invalid status");
        }
        if (statusVersion < 1 || occurredAt == null) {
            throw new IllegalArgumentException("invalid version/time");
        }
    }
}

public interface MinimalEventPublisher {
    void publish(ShipmentStatusChangedV2 event);
}

public interface ApprovedShipmentEventPolicy {
    void requirePublishAllowed(
            AuthenticatedWorkload workload,
            String sourceShipmentRef,
            String intendedEventType);
}

public final class ShipmentStatusEventService {
    private final ApprovedShipmentEventPolicy policy;
    private final MinimalEventPublisher publisher;

    public ShipmentStatusEventService(
            ApprovedShipmentEventPolicy policy,
            MinimalEventPublisher publisher) {
        this.policy = policy;
        this.publisher = publisher;
    }

    public void sendStatusUpdate(
            AuthenticatedWorkload workload,
            String shipmentRef,
            long sourceVersion,
            String newStatus,
            Instant occurredAt,
            String trustedEventId) {
        policy.requirePublishAllowed(
                workload, shipmentRef, "ShipmentStatusChanged");
        var event = new ShipmentStatusChangedV2(
                trustedEventId,
                "ShipmentStatusChanged",
                2,
                shipmentRef,
                sourceVersion,
                newStatus,
                occurredAt);
        publisher.publish(event);
    }
}
~~~

### 30.1. Những gì mã minh họa chưa làm

- Không cung cấp transaction/outbox và DB persistence thực.
- Chưa xác minh **aggregate existence, tenant mapping và source version** — đó là phần của domain policy có authority.
- Không có serializer-specific header/size limits, topic ACL, authentication implementation.
- Không có idempotency/retry/replay/dedup và DLQ recovery.
- Không xử lý content classification khi thêm field mới.
- Không chứng minh exactly-once delivery hoặc total ordering.
- Không tạo external webhook/projection riêng.
- Không phải code có thể compile độc lập vì **AuthenticatedWorkload** cần định nghĩa trong ứng dụng.

Trong production, business update và ghi outbox nên có transaction phù hợp; publisher relay phải dùng **service identity**, serialization tests và schema registry/version pinning theo stack được chọn.

### 30.2. Tại sao không phát domain entity?

Nếu lập trình viên gọi **publish(order)**, một property mới hoặc lazy relation trong ORM có thể thêm PII tự động vào JSON. Record DTO với fields liệt kê tường minh giúp **review và regression tests** dễ hơn.

### 30.3. Không ghi payload trong error handler

Một exception khi serialize có thể làm logger in event.toString(). Dù DTO hiện tại ít fields, future version có thể có identifiers nhạy cảm. Ghi **eventId, schemaVersion, failureCode** thay raw object.

## 31. SQL và transactional outbox: Chỉ lưu projection cần thiết

Một outbox table có thể trở thành nơi lưu thêm PII nếu lập trình viên ghi **to_json(full_entity)**. Dùng event contract để quyết định fields trước khi insert.

### 31.1. DDL với schema và kích thước phù hợp

~~~sql
-- Ví dụ PostgreSQL minh họa; chạy trong sandbox.
CREATE TABLE shipment_status_outbox (
    event_id         TEXT PRIMARY KEY,
    shipment_ref     TEXT NOT NULL,
    source_version   BIGINT NOT NULL CHECK (source_version > 0),
    event_type       TEXT NOT NULL
                     CHECK (event_type = 'ShipmentStatusChanged'),
    schema_version   INTEGER NOT NULL CHECK (schema_version = 2),
    payload_json     JSONB NOT NULL,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    published_at     TIMESTAMPTZ,
    publish_attempts INTEGER NOT NULL DEFAULT 0,
    CONSTRAINT payload_is_object
        CHECK (jsonb_typeof(payload_json) = 'object')
);
~~~

**JSONB object check không tự bảo vệ field privacy.** Trong production, cần schema/contract validator ở producer và có thể thêm DB constraints/triggers được review, cùng database user quyền hạn chế.

### 31.2. Ghi atomically với domain change

~~~sql
-- Giá trị là minh họa dữ liệu giả; transaction policy và
-- tenant authorization được hệ thống tin cậy xử lý trước.
BEGIN;

UPDATE shipments
SET status = 'DELIVERED',
    status_version = status_version + 1
WHERE shipment_ref = 'SHIPMENT-SYN-0041'
  AND status_version = 16;

-- App cần xác minh UPDATE đúng một row và lấy version
-- từ transaction outcome; đoạn dưới không dùng như
-- transaction production độc lập.
INSERT INTO shipment_status_outbox (
    event_id,
    shipment_ref,
    source_version,
    event_type,
    schema_version,
    payload_json
)
VALUES (
    'EVT-SYN-0041',
    'SHIPMENT-SYN-0041',
    17,
    'ShipmentStatusChanged',
    2,
    jsonb_build_object(
        'eventId', 'EVT-SYN-0041',
        'eventType', 'ShipmentStatusChanged',
        'schemaVersion', 2,
        'shipmentRef', 'SHIPMENT-SYN-0041',
        'statusVersion', 17,
        'newStatus', 'DELIVERED',
        'occurredAt', '2026-11-30T09:00:00Z'
    )
);

COMMIT;
~~~

Bảng **shipments** chỉ giả định tồn tại trong sandbox. Câu SQL minh họa ranh giới transaction và payload field list; code production phải dùng **parameter binding, checked affected-row count, authoritative version, proper event ID, unique constraints và rollback khi preconditions không đạt**. Không hardcode statusVersion từ client hoặc lấy occurredAt không tin cậy.

### 31.3. Relay và idempotency

Relay có thể thực hiện:

~~~text
poll a bounded batch of un-published outbox rows
  -> validate schema/allowed fields
  -> publish with approved key/headers
  -> await broker acknowledgment according to client protocol
  -> mark successful publish in DB
  -> on timeout/uncertain outcome: retry with same eventId
  -> consumer deduplicates and checks resource version
  -> cleanup only after retention/recovery conditions
~~~

Tình huống publisher **gửi thành công nhưng chưa ghi published_at** có thể làm retry phát duplicate. Không hứa exactly-once business side effects chỉ vì broker hỗ trợ transaction/idempotent producer; cần **consumer-level idempotency và external provider semantics**.

### 31.4. Outbox cleanup

Một job dọn outbox nên cân nhắc **published status, retry/repair window, approved retention, legal/preservation hold và recovery plan**. Xóa đúng scope và ghi evidence; không giữ JSONB vĩnh viễn như data lake hoặc tự xóa sự kiện còn pending.

## 32. Kiểm thử producer serialization và headers bằng Java

Các loại unit tests chỉ kiểm tra record.toString() hoặc Java class fields là chưa đủ. Cần kiểm tra **bytes thực được gửi tới publisher/broker**, bao gồm serializer options, custom headers và message key.

### 32.1. Kiểm thử JSON body không chứa field cấm

Ví dụ dùng Jackson/JUnit 5 (cần dependencies thích hợp):

~~~java
import static org.junit.jupiter.api.Assertions.*;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;
import java.time.Instant;
import java.util.Set;
import org.junit.jupiter.api.Test;

class ShipmentStatusPayloadTest {
    private final ObjectMapper mapper =
        new ObjectMapper().registerModule(new JavaTimeModule());

    @Test
    void statusEventHasOnlyApprovedFields() throws Exception {
        var event = new ShipmentStatusChangedV2(
            "EVT-SYN-041",
            "ShipmentStatusChanged",
            2,
            "SHIPMENT-SYN-041",
            17,
            "DELIVERED",
            Instant.parse("2026-11-30T09:00:00Z"));

        JsonNode data = mapper.readTree(
                mapper.writeValueAsBytes(event));

        Set<String> allowed = Set.of(
            "eventId", "eventType", "schemaVersion",
            "shipmentRef", "statusVersion",
            "newStatus", "occurredAt");

        var actualFields = new java.util.HashSet<String>();
        data.fieldNames().forEachRemaining(actualFields::add);
        assertEquals(allowed, actualFields);

        String serialized = data.toString();
        for (String forbidden : Set.of(
                "recipientPhone",
                "deliveryAddress",
                "deliveryNote",
                "customerProfile",
                "authorization",
                "signedEvidenceUrl")) {
            assertFalse(serialized.contains(forbidden));
        }
    }
}
~~~

Test sử dụng **synthetic values**, không gọi mạng. Sản phẩm thực cần test **Actual ProducerRecord/AMQP message**, headers, key, serializer bytes và broker test instance; một object JSON serialization test chỉ chứng minh một phần đường truyền.

### 32.2. Kiểm thử dữ liệu âm tính

Gửi một **synthetic payload** có extra field recipientPhone, một header baggage chứa email giả và một signed URL placeholder vào validator. Hệ thống nên **reject/quarantine** theo contract; kiểm tra log/DLQ không in raw bytes. Không sử dụng token thật hoặc dữ liệu khách hàng thật để kiểm chứng detector.

### 32.3. Kiểm thử schema update

Khi model thêm field mới, CI phải detect **diff of serialized fields** và require owner approval; nếu field được phép cho recipient A nhưng không cho B, các contract/projection tests cần độc lập.

### 32.4. Test đầy đủ với broker

Sử dụng embedded/isolated broker hoặc testcontainers phù hợp stack, subscribe bằng reader identities khác nhau và capture actual records: **topic, key, headers, payload, timestamp, schemaId, size, retention metadata**. Đảm bảo producer không thể publish sang unapproved topic và consumer không thể subscribe restricted topics.

## 33. Rollout từ full entity events sang minimal contracts

Một đội đã có FullOrderChanged event không nên drop fields/rename topics đột ngột nếu nhiều consumers production phụ thuộc, nhưng cũng không thể giữ full payload vô thời hạn.

### 33.1. Giai đoạn 1 — Inventory and classify

- Liệt kê producers, topics, schemas, broker ACLs, partitions, keys và headers.
- Liệt kê consumer groups/services, purposes, owners và vùng xử lý.
- Tìm **nested entities, source CDC raw, unknown fields, logs, DLQ và long-lived archives**.
- Đối chiếu classification catalog với payload thực/consumer output.
- Xác định fields nào mỗi consumer sử dụng thật, không chỉ fields họ có thể parse.
- Đánh giá cleanup/retention và source deletion obligations.

### 33.2. Giai đoạn 2 — Thiết kế minimal projection

- Viết **consumer field-use matrix**.
- Chọn event semantic phù hợp: notification, status projection, restricted intent.
- Tạo **schema V2** không có full entity.
- Đặt **opaque IDs và key/header allowlist**.
- Ghi version/replay/idempotency semantics.
- Chọn channel cho fields cần xử lý trong restricted service.
- Đặt owner, approval, retention và security testing requirements.

### 33.3. Giai đoạn 3 — Dual production có kiểm soát

Có thể dùng một thời gian phát V1 và V2 song song để migration consumers, nhưng **dual publishing làm tăng copies**. Phải có giới hạn thời gian, loại recipients trên V1, retention, DLP/monitoring và điểm chấm dứt. Không tự gọi dual-write là mặc nhiên an toàn.

### 33.4. Giai đoạn 4 — Migrate theo consumer

Mỗi consumer:

1. Chuyển sang V2 và xác minh use case đủ fields.
2. Kiểm tra correct idempotency/ordering/replay.
3. Kiểm tra authorization, tenant/purpose và service identity.
4. Giảm/loại input fields không còn cần.
5. Cập nhật DLQ/error handling/metric labels.
6. Ghi result và contract version.
7. Revoke subscription và app credentials V1 nếu không cần.
8. Đối soát local projection/history và stale copies.

### 33.5. Giai đoạn 5 — Ngừng V1 và xử lý lịch sử

Không chỉ dừng publish V1. Cần kiểm tra **retained segments, compacted topics, archived data lake, DLQ, backup, APM, partner copies và CDC connectors** để áp retention/restriction/cleanup đúng policy. Một producer hết dùng V1 không có nghĩa mọi bản V1 đã mất.

### 33.6. Rollback không được mở lại field cấm

Nếu consumer V2 gặp lỗi, không tự fallback publish FullOrderEntity V1 cho mọi subscribers. Có thể sử dụng **authorized repair API, re-projection hoặc giữ tạm chức năng hạn chế** theo owner/incident decision, với scope và evidence.

## 34. Evidence và per-target verification

Một implementation đạt yêu cầu khi có bằng chứng **bytes đã phát đúng contract** và **các đường đọc/copy trong scope được xử lý**, không chỉ có một PR “remove phone”.

### 34.1. Mẫu evidence

~~~json
{
  "reviewRef": "EVENT-MIN-REVIEW-SYN-041",
  "sourceEventRef": "ShipmentStatusChanged",
  "contractVersion": 2,
  "classificationDecisionRef": "EVENT-CLASS-SYN-V2",
  "targets": [
    {
      "targetRef": "PRODUCER-SERIALIZER",
      "test": "ACTUAL_SERIALIZED_FIELDS",
      "result": "VERIFIED",
      "evidenceRef": "EV-PRODUCER-SYN"
    },
    {
      "targetRef": "BROKER-STATUS-V2",
      "test": "KEY_HEADER_BODY_ACL_RETENTION",
      "result": "VERIFIED",
      "evidenceRef": "EV-BROKER-SYN"
    },
    {
      "targetRef": "NOTIFICATION-PROJECTION",
      "test": "AUTHORIZED_CONTACT_LOOKUP",
      "result": "VERIFIED",
      "evidenceRef": "EV-NOTIFY-SYN"
    },
    {
      "targetRef": "LEGACY-V1-DLQ",
      "test": "DISPOSITION_RECONCILIATION",
      "result": "PENDING",
      "evidenceRef": null
    },
    {
      "targetRef": "EXTERNAL-WEBHOOK-RECIPIENT",
      "test": "RECIPIENT_COPY_RETENTION",
      "result": "PENDING_EXTERNAL_CONFIRMATION",
      "evidenceRef": null
    }
  ],
  "overallState": "PARTIAL"
}
~~~

Đây là bản ghi hư cấu. Không đưa **raw message/subject info/PII** vào evidence chung; nếu cần kiểm tra raw source, dùng restricted evaluator với safe evidenceRef.

### 34.2. Những trạng thái cần phân biệt

| State | Điều nó nói | Điều không được suy |
| --- | --- | --- |
| DESIGNED | Schema/policy đã được mô tả | Producer đã đổi |
| APPROVED | Owner cho phép contract | Broker đã nhận |
| DEPLOYED | Code/schema/config đã đưa lên | Bytes runtime đúng |
| EMITTED_VERIFIED | Sample/test path cho thấy bytes đúng | Mọi consumer/path đúng |
| CONSUMER_APPLIED | Đích đã áp event | Không có bản khác |
| ACCESS_ENFORCED | IAM/tenant/purpose policy có hiệu lực | Data đã xóa |
| REVOKE_REQUESTED | Đã yêu cầu thu quyền | Grant không còn |
| DISPOSITION_PENDING | Đang xử lý bản copy | Xóa đã hoàn thành |
| PARTIAL | Một hoặc nhiều targets chưa pass | Chương trình hoàn tất |
| VERIFIED | Kiểm tra mục tiêu/scope cụ thể đạt | Tất cả copies ngoài scope an toàn |
| UNKNOWN | Thiếu bằng chứng | Không có rủi ro |

### 34.3. Closure không dựa vào số message

Một pipeline xử lý 99,99% messages thành công vẫn có thể phát **phone trong 100% events**. Metrics reliability/throughput không thay privacy review.

## 35. Case study: Giảm payload khi giao hàng thành công

### 35.1. Bối cảnh

Một nền tảng giao vận có:

~~~text
Order Service
  -> OrderEntity / ShipmentEntity
  -> Kafka shipping-events-v1
      -> Notification Service
      -> BI Warehouse
      -> Partner Webhook Relay
      -> Search Indexer
      -> Risk Analytics

Other copies:
  Transactional outbox
  Kafka replicas / DLQ / retry
  Data lake archive / CDC mirror
  APM logs / trace exception events
  BI CSV exports / backups
  External partner storage
~~~

Đơn hàng gồm **tenant, customer profile, phone, địa chỉ, ghi chú giao nhận, trạng thái, thời gian, chứng từ, payment reference**. Tuy nhiên các recipients khác nhau về purpose.

### 35.2. Thiết kế cũ

Một class OrderChangedEvent kế thừa/copy nguyên OrderEntity rồi serialize thành JSON:

~~~json
{
  "type": "OrderUpdated",
  "order": {
    "orderRef": "SYN-ORDER-041",
    "tenantRef": "TENANT-SYN-A",
    "customerRef": "SYN-CUSTOMER-041",
    "recipientPhone": "PLACEHOLDER-NOT-REAL",
    "deliveryAddress": "FICTIONAL-ADDRESS",
    "deliveryNote": "Unreviewed free text",
    "status": "DELIVERED",
    "evidenceDocumentUrl": "DO-NOT-EMIT-SIGNED-URL",
    "paymentReference": "SYN-PAYMENT-041"
  }
}
~~~

Mặc dù giá trị demo đều giả, **shape này là anti-pattern cho production**. Producer gửi thừa PII và bearer URLs tới tất cả subscribers; retry/DLQ, metrics/error logs và data lake lưu tiếp.

### 35.3. Recipient-specific nhu cầu

| Recipient | Purpose thực tế | Thiết kế event mới |
| --- | --- | --- |
| Order Status Projection | Hiển thị status hiện tại | shipmentRef + status + version + time |
| Notification Service | Báo giao thành công | notificationIntentRef + event/version; contact lookup có quyền |
| BI Warehouse | Thống kê giao hàng | status/zone band/time bucket được review |
| Partner Relay | Đồng bộ với đối tác | recipient-scoped ref + status/time |
| Search Indexer | Tìm theo order thuộc user | Minimal approved index fields, auth at query |
| Risk Analytics | Feature/rule đã duyệt | Specific anonymization/coarsening review |
| Support Cases | Hiển thị chứng từ đúng case | Case-bound documentRef qua gateway |
| Backup/DR | Recovery theo policy | Restricted raw/source lane, không dùng chung status topic |

### 35.4. Event topology mới

~~~mermaid
flowchart TD
    A[(Shipment data with contacts)] --> B[Authorized status change]
    B --> C[Transactional minimal outbox]
    C --> D[(shipment-status-v2)]
    D --> E[Order projection]
    D --> F[BI aggregator]
    D --> G[Partner gateway projection]
    B --> H[(restricted notification intent)]
    H --> I[Authorized contact lookup]
    I --> J[Notification provider]
    K[Classification + purpose + tenant policies] --> C
    K --> F
    K --> G
    K --> I
    L[Deletion/correction ledger] --> E
    L --> F
    L --> G
    L --> I
~~~

Không có full customer/contact trong status topic. Notification lane vẫn có riêng **contact processing risk**, nhưng không sao chép contact cho tất cả subscribers. Nếu một consumer không cần documentRef, contract không phát documentRef.

### 35.5. Lộ trình triển khai

1. Inventory producer fields, body/key/headers, topic subscribers, versions, DLQ và exports.
2. Phân loại nguồn **personal.contact, location, free text, evidence, payment identifiers**, cùng các metadata có thể liên kết.
3. Xác nhận mỗi consumer purpose, tenant scope, recipient, fields và side effects.
4. Tạo status V2 rõ contract và validate serialized bytes.
5. Chuyển contact sang **authorized Notification Service** với no-bulk access, timebound workflow.
6. Cấu hình producer/outbox chỉ ghi approved event projection.
7. Dùng opaque resource keys, không raw customer email/phone trong broker key/header.
8. Quản lý schema registry/version change review và unknown fields rejection.
9. Cấp per-workload topic ACL; partner chỉ nhận webhook projection đã map.
10. Thực thi dedup/version checks và chống stale replay sau deletion.
11. Cấu hình retry/DLQ không dump raw exception/payload vào SIEM.
12. Quét/lint logs/APM/tracestate/baggage, tránh bearer URL/PII.
13. Đánh giá actual broker retention/compaction/tiered storage/DR copies.
14. Di chuyển consumers từ V1 sang V2 với dual-publish timebox.
15. Revoke V1 subscription và chặn new consumers dùng raw old topic.
16. Đối soát warehouse, archive, BI extracts, third-party copies và backups.
17. Test wrong tenant, schema injection, replay side effects, stale versions.
18. Diễn tập restore/replay và reapply current deletion/correction ledgers.
19. Ghi verification theo producer/broker/consumer/recipient/copy targets.
20. Đóng chương trình khi đủ evidence; giữ PARTIAL nếu external copies chưa xử lý.

### 35.6. Mẫu kết quả trung thực

~~~text
PRODUCER_V2_SERIALIZATION:   VERIFIED
STATUS_TOPIC_HEADERS_KEYS:  VERIFIED
BROKER_ACL_AND_RETENTION:   VERIFIED
NOTIFICATION_LOOKUP_AUTH:   VERIFIED
PARTNER_WEBHOOK_PROJECTION: VERIFIED
LEGACY_V1_DLQ_DISPOSITION:  PENDING
BI_ARCHIVE_OLD_COPIES:     PARTIAL
EXTERNAL_PARTNER_COPIES:   UNKNOWN
RESTORE_REPLAY_TEST:       PENDING
OVERALL:                   PARTIAL
~~~

Không được đánh dấu mọi dữ liệu an toàn chỉ vì production V2 không còn phone: **historical V1 records, backups và external copies** vẫn có thể chứa dữ liệu cũ.

### 35.7. Câu hỏi thực hành

1. Vì sao bỏ phone ở consumer không đạt minimization toàn pipeline?
2. Khi nào thin event tạo phụ thuộc API bất lợi?
3. Message key và headers có phải payload privacy scope không?
4. Tại sao CDC before/after khác integration event được phê duyệt?
5. Vì sao schema compatibility không đồng nghĩa field mới được phép?
6. Cách chọn opaqueRef so với pre-signed URL?
7. Một consumer service account có quyền topic có đồng nghĩa được xem mọi tenant không?
8. Tại sao replay có thể hồi sinh dữ liệu đã bị xóa?
9. Tại sao Kafka tombstone không chứng minh mọi backup sạch?
10. Khi nào trạng thái/version cần trong event dù muốn giảm payload?
11. Vì sao cần side-effect guard khi replay notification?
12. EventId và statusVersion xử lý vấn đề reliability khác nhau thế nào?
13. Vì sao một retained DLQ chứa full error object là rủi ro?
14. Khi nào nên tạo recipient-specific topic/webhook thay generic stream?
15. Producer ngoài schema field list còn phải kiểm tra gì?
16. Làm sao chứng minh field thừa không nằm trong actual broker bytes?

## 36. Bộ kiểm thử end-to-end Event payload minimization

| Tình huống | Kết quả kỳ vọng |
| --- | --- |
| Producer status V2 serialize | Chỉ explicit allowed fields |
| JPA entity có phone mới | Không tự xuất hiện trong event |
| Unknown JSON property | Reject/quarantine theo contract |
| CloudEvents subject chứa raw customer email | Reject/sanitize source/subject |
| Avro/Proto schema thêm field PII | Governance review và test phát hiện |
| EventType đúng nhưng payload raw entity | Contract gate fail |
| Event body không có PII nhưng key là phone | Test fail |
| Header baggage chứa customerEmail | Drop/restrict theo policy |
| Request Authorization copied into header | Fail và chặn emission |
| Signed evidence URL trong payload | Deny; dùng scoped reference |
| Full document Base64 trong status topic | Fail minimization |
| OCR text trong event status | Fail nếu purpose không cần |
| Unknown classification field | Review, không default Public |
| Recipient purpose không có trong registry | DENY subscribe/export |
| Same shipmentRef cho tenants khác | Không cross-tenant data |
| Client tự gửi tenantScopeRef | Không dùng làm authority |
| Worker workload không có publish permission | Broker denies |
| Unapproved analytics consumer subscribe | Broker/egress policy denies |
| Event outdated version đến sau new version | Không ghi lùi state |
| Duplicate eventId sau producer retry | Idempotent; không duplicate side effect |
| Multi-producer sends out of order | Consumer version/consistency check |
| Partner webhook replay | Không gửi notification trùng ngoài policy |
| Signed webhook tới host redirect lạ | Không forward secrets |
| Outbox JSONB chứa full entity | Serialization test fail |
| Outbox publish crash before marking done | Retry same eventId, dedup |
| Raw CDC before+after chứa phone | Restricted route/filter và review |
| CDC initial snapshot toàn bảng | Deny unapproved consumer |
| DLP scanner gặp binary encoded PII | Coverage/uncertainty review |
| Retry DLQ gồm exception message raw | Sanitized failure metadata |
| DLQ giữ raw lâu hơn policy | Lifecycle test fail |
| Broker compaction tombstone được gửi | Không tự ghi deleted all copies |
| Source delete, stale CDC update đến | Reconciliation chặn rehydrate |
| Source correction và consumer projection | Apply approved correction |
| Hold đúng một asset | Không xóa mù các asset khác |
| Replay old topic sau data deletion | Skip/quarantine stale events |
| Replay NotificationRequested cũ | Không tự gửi SMS lần nữa |
| Restore archive với schema/label cũ | Apply current classification/grants |
| BI consumer ghi CSV từ event data | Per-copy retention/recipient review |
| AI consumer nhận full raw event | Deny hoặc minimal feature projection |
| Logs chứa entire event JSON | Logging guardrail fail |
| Metrics labels có orderRef/customerRef | Cardinality/privacy test fail |
| OpenTelemetry trace header chứa token | Header filtering test |
| External partner chỉ ACK receipt | Không mark all copies VERIFIED |
| Key encryption enabled nhưng payload quá rộng | Không coi minimization pass |
| Topic access revoked nhưng consumer copied data | Copy tracking riêng |
| Long-lived source status event | Owner/lifecycle approval cần thiết |
| Unknown source version | Quarantine, không fail-open |
| SDK serializer khác môi trường CI | Runtime payload/probe phát hiện |
| Event schema change tạo thêm nullable field | Data category/recipient review |
| Nonprod test dùng production raw messages | Test data policy chặn |
| Producer fail schema registry lookup | Safe handling/quarantine, không gửi full fallback |
| API fallback gọi raw OrderEntity | No overfetch/overshare |
| Delete topic với preserved backup scope | Disposition đúng lifecycle |
| Consumer group shared across tenants | Tenant/security verification riêng |
| Public debug endpoint trả DLQ contents | Deny |
| Reviewer kiểm tra output bằng ticket raw PII | Evidence minimization |
| Negative-case fixtures dùng fake token | Không gửi secret thật |
| Bulk replay tạo duplicate notifications | Idempotency/side-effect gate |
| Version/order test với timestamps sai | Dùng authoritative version |
| Partner contact purpose expired | Auth denies retrieval |
| Producer sửa event contract chưa reapproval | CI governance rejects |

### 36.1. Given–When–Then

~~~text
Given:
  - ShipmentEntity có customerPhone và deliveryAddress
  - producer phát ShipmentStatusChangedV2
When:
  - actual broker record được capture trong sandbox
Then:
  - body/key/headers chỉ chứa approved fields
  - không có raw phone, address, signed URL, JWT
  - topic ACL không cho unrelated consumers subscribe

Given:
  - Source đã xử lý một approved deletion decision
  - DLQ còn sự kiện update trước deletion
When:
  - replay processor chạy
Then:
  - kiểm tra current lifecycle ledger
  - không UPSERT dữ liệu cũ hoặc gọi outbound side effect
  - ghi per-target evidence mà không dump raw payload

Given:
  - External partner chỉ cần trạng thái đơn
  - producer đã có event nội bộ gồm nhiều fields
When:
  - partner webhook được phát
Then:
  - gateway dùng recipient-specific status DTO
  - không forward entire internal domain event
  - recipient/resource/tenant authorization được xác minh

Given:
  - Producer V3 thêm optional recipientEmail
  - V2 topic nhiều consumers đã dùng
When:
  - schema compatibility check PASS
Then:
  - privacy/field approval vẫn phải được thực hiện
  - build phải fail nếu recipient/topic không được duyệt
  - không dùng compatible làm đồng nghĩa allowed
~~~

### 36.2. Bộ fixture đề xuất

Tạo **tenant SYN-A, SYN-B có cùng local orderRef**, messages status ở versions 3/4/5, một out-of-order event, một duplicate, một event chứa forbidden synthetic field, một long baggage header, một tombstone, một expired purpose và một simulated partner outage. Không dùng hồ sơ hoặc token thật.

### 36.3. Kiểm tra từ nguồn tới đích

Không chỉ unit test mapper. Chạy **producer → outbox → broker → consumer → webhook/projection → log/metrics** trong môi trường cô lập, inspect emitted bytes và retained side copies, rồi xác minh authorization và deletion/replay outcome. Đây là cách chứng minh giảm dữ liệu thực tế chứ không chỉ có schema đẹp.

## 37. Những sai lầm phổ biến

**Sai lầm 1 — “Consumer tự bỏ field thừa là đủ.”** Broker, DLQ và consumers khác đã có data.

**Sai lầm 2 — “Sự kiện nhỏ là sự kiện không nhạy cảm.”** Một token/phone trong 100 byte vẫn nhạy cảm.

**Sai lầm 3 — “Không có PII trong JSON body là xong.”** Key, headers, topic names và logs có thể có.

**Sai lầm 4 — “Trace baggage là nơi truyền user profile.”** Baggage có thể đi xuyên mọi service; không là auth.

**Sai lầm 5 — “Full entity giúp phát triển linh hoạt.”** Nó tạo coupling và copy/privacy costs.

**Sai lầm 6 — “Schema backward compatible tức được phép thêm email.”** Compatibility khác data-purpose approval.

**Sai lầm 7 — “CDC events là integration events đã tối thiểu.”** Before/after có thể chứa mọi field nguồn.

**Sai lầm 8 — “Encrypted raw payload là đã minimization.”** Người có decrypt key vẫn nhận quá nhiều.

**Sai lầm 9 — “Hash customerId là anonymous.”** Stable IDs có thể liên kết qua streams.

**Sai lầm 10 — “EventId xử lý được mọi ordering.”** Cần source version và domain precedence.

**Sai lầm 11 — “Publish thành công đồng nghĩa exactly once.”** Relay/consumer/external effects có thể duplicate.

**Sai lầm 12 — “Tombstone là mọi bản sao đã xóa ngay.”** Broker segments, backups và external copies tồn tại khác nhau.

**Sai lầm 13 — “Retry/DLQ chỉ chứa lỗi kỹ thuật.”** Nó có thể chứa entire original payload.

**Sai lầm 14 — “Replay history luôn hợp lệ.”** Current deletion, consent/purpose, revocation có thể thay đổi.

**Sai lầm 15 — “Broker ACL bảo vệ tenant-level rows.”** ACL thường coarse-grained ở topic/resource level.

**Sai lầm 16 — “Webhook có HMAC nên gửi full OrderEntity không sao.”** Authentication không thay field minimization.

**Sai lầm 17 — “Partner HTTP 200 chứng minh dữ liệu được xử lý đúng.”** Đó chỉ là mức ACK.

**Sai lầm 18 — “AI cần dataset thật nên subscribe raw topic.”** Hãy đánh giá features/aggregates/synthetic.

**Sai lầm 19 — “Ghi raw event để debug không phải lưu trữ.”** Logs/APM là copies có recipient/retention.

**Sai lầm 20 — “Dừng topic V1 là dữ liệu lịch sử biến mất.”** Archives, DLQ, BI, backup cần đối soát.

## 38. Checklist triển khai trước production

- **Purpose:** Event có một nhiệm vụ/recipient contract được duyệt.
- **Source inventory:** Biết source fields, owner, categories, sensitivity, consent/retention context phù hợp.
- **Event semantics:** Chọn đúng notification/state transfer/command/CDC.
- **Producer projection:** Không tự serialize full entity hoặc nested profile.
- **Field allowlist:** Explicit fields và unknown-field handling.
- **Keys/headers:** Không dùng raw PII, auth tokens, signed URLs.
- **Identifiers:** Opaque refs có scope và rủi ro linkage được review.
- **Tenant security:** Actor/workload/topic permissions đáng tin; message field không là auth.
- **Recipient separation:** Broader status feed khác restricted contact workflow.
- **Schema:** JSON/Avro/Proto/CloudEvents metadata được phân loại và version.
- **Schema evolution:** New fields cần classification/approval, không chỉ compatibility.
- **Size/cardinality:** Payload budgets và broker/topic quotas phù hợp.
- **Outbox:** Minimal JSON, atomic change, idempotent relay, cleanup.
- **CDC:** Snapshot/before/after/keys được projection hoặc restricted riêng.
- **Transport:** Authenticated principals, TLS, topic ACLs, encryption/keys.
- **Consumer:** Validate source/schema/version, tenant, lifecycle và allowed fields.
- **Notifications:** Contact lookup có quyền; side effects deduplicated.
- **External webhooks:** Recipient DTO, signing/auth, redirect/region/retention review.
- **Observability:** Logs/traces/metrics không dump raw payload/headers.
- **DLP:** Scanner như lớp bổ sung; false negatives và vendor copies được xem xét.
- **Retry/DLQ:** ACL, schema, error metadata, retention và replay gates.
- **Compaction:** Không lấy tombstone làm chứng minh physical erasure.
- **Deletion:** Tombstone/domain decision, no stale rehydrate, per-target evidence.
- **Correction:** Retract/replace theo authoritative version.
- **Backup/restore:** Reconcile current policies và state trước serving.
- **Test data:** Synthetic fixtures, không copy production vào CI.
- **Integration tests:** Check actual emitted bytes, keys, headers, recipients.
- **Access tests:** Wrong tenant/unapproved consumer/deprecated topic bị chặn.
- **Monitoring:** Forbidden fields, schema drift, DLQ exposure, external copies.
- **Retention:** Main topic/outbox/retry/archives/search/projections có lifecycle.
- **Rollback:** Không fallback về full raw entity ngoài approved exception.
- **Evidence:** PASS/PENDING/UNKNOWN theo từng target, không raw data trong audit.
- **Next review:** Producer, schema, purpose, partner, consumer hoặc classification thay đổi.

## 39. Tổng kết

**Event payload minimization** đưa nguyên tắc “chỉ xử lý dữ liệu cần thiết” vào chính cấu trúc API/event/message. Producer nên phát **contract-specific facts hoặc state projection** thay vì sao chép full entity; các trường cần cho consumer khác phải đi qua một **trust boundary và mục đích được phê duyệt riêng**. Payload bao gồm cả **body, key, headers, file references, retry/DLQ, trace metadata và các bản sao downstream**, không chỉ JSON được hiển thị trong code.

Quy trình đáng tin cậy là **kiểm kê nguồn/consumer → xác nhận purpose/tenant/categories → chọn semantics của event → tạo DTO và field allowlist → xác minh schema/key/headers/actual emitted bytes → áp broker ACL, auth và encryption → xử lý outbox/CDC/retry/idempotency → hạn outbound projection → đối soát classification, retention, deletion/correction/replay/restore → ghi bằng chứng cho từng đường phát và bản sao**.

Kết quả tốt là **consumer nhận đủ dữ kiện để xử lý đúng nhưng không được cấp dữ liệu, quyền truy cập hay lịch sử không cần thiết**. Việc giảm payload ở V2 không tự chứng minh V1 archives, external copies hoặc backups đã an toàn; những phần chưa có bằng chứng phải được ghi **PENDING, PARTIAL hoặc UNKNOWN**, thay vì tuyên bố đã hoàn tất chỉ vì một schema hoặc một producer được sửa.




