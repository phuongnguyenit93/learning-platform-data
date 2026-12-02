# Consumer scope: giới hạn dữ liệu theo bên tiêu thụ trong API và hệ thống message

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **consumer scope**: bên tiêu thụ nào được nhận **loại message, tenant, resource, field, purpose và thời điểm** nào.
2. Phân biệt authentication, broker ACL, subscription, consumer group, OAuth scope, record authorization, data classification và data minimization.
3. Phân tích over-sharing qua full payload, fan-out, shared topics, wildcard subscriptions, headers, CDC before-image, DLQ, retry, replay, logs, caches và webhook.
4. Xây dựng hợp đồng producer–consumer với purpose-bound schemas, field allowlists, verified tenant binding và recipient classification.
5. So sánh topic tách theo data class/tenant, filtered projections, event gateway, consumer-side checks và encrypted payload.
6. Thiết kế onboarding, approval, schema drift detection, revocation, offboarding, retention và deletion propagation.
7. Áp dụng mô hình qua Spring Boot, Kafka-style broker, webhook, transactional outbox, CDC, SQL, YAML, Mermaid, Gherkin và tests.
8. Kiểm thử wrong tenant/consumer, unknown fields, expired subscription, retry/DLQ/replay, revoked consent và downstream copies.
9. Duy trì chức năng cho consumers hợp lệ nhưng không gửi dữ liệu vượt mục đích.
10. Báo cáo bằng chứng theo từng boundary và nêu giới hạn thu hồi một message đã đến người nhận.

> **Luận điểm:** Trong kiến trúc bất đồng bộ, một consumer có thể nhận và lưu message trước khi business logic quyết định bỏ qua nó. **Lọc sau khi đã nhận raw payload không ngăn disclosure tới consumer ấy.** Scope phải được thực thi trước hoặc tại ranh giới phân phối đáng tin cậy; consumer-side checks là phòng thủ bổ sung.

Bài thuộc chương **API và message** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Mục tiêu module là quản trị phân loại và tối thiểu hóa dữ liệu từ kiểm kê/nhãn nhạy cảm tới mục đích, phạm vi chia sẻ, masking, retention, deletion và bảo vệ log, bản sao, dữ liệu thử nghiệm trong toàn vòng đời.

**Phạm vi:** Các ví dụ về Kafka/Spring Boot, SQL, YAML và quyền là mẫu tư duy hoặc pseudocode, **không phải cấu hình chạy được ngay**. Quyền broker, OAuth scopes, field filtering, retention và xóa phải được đối chiếu với phiên bản dịch vụ, hợp đồng và chính sách thực tế.

## 1. Consumer scope là gì?

**Consumer** là workload, ứng dụng, agent, webhook recipient, đối tác hoặc người dùng cuối nhận dữ liệu từ producer/API/message channel. **Scope** xác định phạm vi consumer được phép tiếp cận và sử dụng dữ liệu trong một workflow đã phê duyệt.

~~~text
Consumer: DELIVERY_STATUS_WORKER
Identity: verified delivery-service workload
Purpose: notify assigned delivery status
Tenant: approved tenant scope
Resource: currently assigned orders only
Event type: ORDER_DELIVERY_STATUS_CHANGED
Fields: opaqueOrderRef, deliveryState, safeEventTime
Forbidden: paymentToken, fullAddress, supportNote
Destination: approved delivery-service queue
Retention: bounded processing window and minimal audit
Revoke: stop new delivery and recheck delayed/replayed work
~~~

Đây là minh họa, không có nghĩa mọi delivery use case đều không cần địa chỉ. Nếu một consumer thật sự cần địa chỉ giao hàng, tạo **projection riêng**, gắn active assignment, authorization, recipient và thời hạn.

### 1.1. Không chỉ là topic name

Một topic orders.events có thể chứa nhiều event types, tenants và fields. READ topic cho phép client thấy data trên channel theo khả năng broker; nó không tự suy consumer được phép xem từng field.

### 1.2. Scope có hai mặt

- **Delivery scope:** Byte nào được phát tới destination/identity.
- **Use scope:** Sau khi nhận, data được xử lý, lưu, export và dùng lại cho mục đích gì.

Một data recipient có thể nhận đúng kỹ thuật nhưng sử dụng lại vượt purpose. Cần technical controls lẫn hợp đồng và data lifecycle.

### 1.3. Receiving is disclosure

Khi raw email đã tới consumer A, A đã nhận dữ liệu dù handler bỏ field. Không sửa được bằng lời dặn “ignore email” sau khi email đã vào memory, retry queue hoặc logs.

### 1.4. Outcomes có ý nghĩa thực thi

~~~text
ALLOW_MINIMAL_PROJECTION
ALLOW_SCOPED_FULL_PAYLOAD
DENY_DELIVERY
REDACT_BEFORE_DELIVERY
REQUIRE_APPROVAL
HOLD_FOR_REVIEW
UNKNOWN_POLICY
~~~

UNKNOWN không tự chuyển thành ALLOW đối với dữ liệu nhạy cảm.

## 2. Phân biệt những tầng quyền

| Tầng | Trả lời câu hỏi | Chưa tự bảo đảm |
|---|---|---|
| Authentication | Consumer là ai? | Quyền trên từng record |
| Workload IAM | Principal nào kết nối? | Purpose phù hợp |
| Broker ACL | READ topic/queue/group? | Tenant/field authorization |
| Subscription | Muốn nhận routing key/event type nào? | Quyền business hợp lệ |
| Consumer group | Chia workload/offset thế nào? | Cô lập dữ liệu bảo mật |
| OAuth/API scope | Endpoint/action nào được gọi? | Broker và downstream cùng scope |
| Tenant/resource ACL | Records nào được phép? | Payload không chứa field thừa |
| Data classification | Field nhạy cảm mức nào? | Consumer có purpose nhận? |
| Purpose-bound contract | Schema/recipient nào hợp lệ? | Runtime đang enforce? |
| Egress policy | Gửi tới đâu? | Recipient giữ đúng thời hạn? |
| Consumer checks | Sử dụng data có đúng không? | Đã tránh raw arrival trước đó? |

### 2.1. Broker ACL cần thiết nhưng chưa đủ

Nếu message của 20 tenants chung một topic, consumer A có READ topic và lọc tenant trong handler, A đã được broker cấp bytes của cả tenants khác. Cần tách channel hoặc trusted filtering **trước delivery** khi scope khác nhau.

### 2.2. Consumer group không là ranh giới bảo mật

Trong Kafka-style semantics, group ID phục vụ phối hợp partitions/offsets. Hai groups khác nhau có thể đọc cùng topic nếu ACL cho phép. Đặt group name bằng tenant ID không tạo record-level authorization.

### 2.3. Consumer checks vẫn quan trọng

Khi nhận đúng payload tối thiểu, consumer còn phải check assignment, event version, idempotency và current purpose trước side effects. Đây là phòng thủ bổ sung.

### 2.4. API scope không tự chuyển sang event stream

API GET /orders/{id}/status có thể check ownership cho từng request. Topic ORDER_UPDATED phát toàn tenants không tự kế thừa HTTP API authorization.

## 3. Threat model: consumer nào có thể nhận gì?

### 3.1. Actors

Producer; event gateway; broker administrators; consumer workloads; external webhook partners; BI/AI subscribers; support/developers; replay/DR operators; attacker sở hữu credentials hoặc thao túng routing.

### 3.2. Assets

Customer email/phone/address/location, order/payment/support records, tokens và secrets, fraud scores, dữ liệu tenant khác, metadata headers/trace baggage, copies trong warehouse/cache/embedding và subscriber configuration.

### 3.3. Typical failure modes

1. Wildcard subscriber được bật để debug và nhận toàn customer events.
2. Support service READ full order topic rồi log payment metadata.
3. Consumer A filter tenant sau deserialize data của tenant B.
4. CDC before-image chứa email đi tới vendor analytics.
5. Webhook retry gửi payload sau khi user rút permission.
6. DLQ giữ raw lâu hơn active topic.
7. Dormant group còn READ và resume replay dữ liệu cũ.
8. Serializer tự thêm field nhạy cảm khi entity đổi schema.
9. Trace header chứa customer identifier dù body sanitize.
10. Restore/replay tái tạo records đã bị xóa hoặc restrict.

### 3.4. Câu hỏi then chốt

**Ai có thể quan sát bytes trước policy check?** Đó là ranh giới cần bảo vệ; if tenantId ở handler sau poll không làm raw data biến mất khỏi consumer.

## 4. Kiến trúc consumer scope end-to-end

~~~mermaid
flowchart TD
    A["Domain event in source app"] --> B["Trusted identity, purpose, classification"]
    B --> C["Field and resource minimization"]
    C --> D["Recipient/subscription policy"]
    D --> E{"Approved?"}
    E -- "No or unknown" --> X["Block or review, safe audit"]
    E -- "Yes" --> R["Scoped topic, queue or webhook"]
    R --> F["Broker ACL and channel isolation"]
    F --> G["Authenticated consumer"]
    G --> H["Current-use and idempotency checks"]
    H --> I["Approved downstream representation"]
    I --> L["Retention, deletion, restore reconciliation"]
    B --> P["Policy and schema catalog"]
    P --> D
~~~

### 4.1. Enforcement points

- **Producer:** Không phát fields mà mọi recipients của channel không cần.
- **Event gateway:** Chọn recipient, projection, version.
- **Broker:** ACL topic/queue, transport và resource isolation.
- **Consumer:** Current authorization, permitted use, idempotency.
- **Downstream:** Query/export/retention khi message thành bản sao mới.

### 4.2. Đừng đẩy tất cả về consumer

Một consumer-side DLP processor không chứng minh bytes chưa đến consumer. Producer-first projections và channel segmentation giảm exposure trước ranh giới.

### 4.3. Broker filtering tùy khả năng

Không phải broker nào cũng hỗ trợ field-level hoặc per-record ACL. Khi cần scope khác nhau, dùng dedicated topics/queues hoặc trusted router sinh **payload hẹp cho mỗi audience**.

### 4.4. Identity không chỉ là tên client

Workload certificate/service identity được xác thực mới là nguồn đáng tin. consumerName trong header do client gửi không tự tạo quyền.

## 5. Consumer identity và binding

~~~text
service_name = delivery-worker
consumer_group = delivery-worker-v3
topic = orders.status.delivery
client_id = delivery-worker-instance-4
authenticated_principal = workload:delivery-service/prod
approved_subscription_ref = delivery-status-notifications
~~~

Group/topic/clientID không chứng minh quyền nếu chúng chỉ do client chọn.

### 5.1. Policy bind những gì?

- Authenticated principal và environment.
- Tenant and resource ownership từ authoritative store.
- Purpose/action và event schema.
- Allowed topic/queue/routing key.
- Allowed fields/retention/downstream destinations.
- Credential expiry/rotation, revocation.
- Approval and current policy version.

### 5.2. Client-provided role không là authority

Một service đặt header role=ADMIN hoặc clientId=security-audit không được tự mở quyền export.

### 5.3. Identity riêng theo workload

Tránh một super-consumer credential dùng cho mọi service vì khó revoke và audit theo purpose. Ưu tiên principal riêng cho prod/test và scope từng consumer.

### 5.4. External partners

Partner webhook chỉ nên nhận projection theo active assignment. Không cho partner READ internal full topic nếu cùng goal đạt được bằng signed authorized webhook payload hẹp.

## 6. Policy dimensions

~~~text
Decision = Policy(
  authenticatedConsumerPrincipal,
  approvedBusinessPurpose,
  eventType,
  tenant, resource, currentRelationship,
  fieldLabels, dataClassification,
  channel, externalRecipient,
  environment, region,
  time, policyVersion, restrictions
)
~~~

### 6.1. Actions tách biệt

SUBSCRIBE, READ_EVENT, PROCESS, STORE, EXPORT, REPLAY, SHARE và DELETE là các hành động khác nhau. ALLOW SUBSCRIBE không bằng ALLOW EXPORT hoặc RETAIN FOREVER.

### 6.2. Relationships có thể đổi

Partner A được giao order X hôm nay, nhưng X có thể chuyển B trước khi message được xử lý. Kiểm authoritative assignment tại point liên quan và giới hạn stale-window theo policy.

### 6.3. Purpose-specific

Operations consumer nhận status không tự được dùng làm marketing profiling/AI training. Purpose mới cần review/căn cứ/recipient khác.

### 6.4. Time/versions

Grant có effective interval, approval revision; một replay không được dùng old ALLOW để vượt current restrictions khi policy yêu cầu current entitlement.

## 7. Data classification và field necessity

~~~json
{
  "eventType": "ORDER_STATUS_CHANGED",
  "tenantRef": "DEMO_TENANT_A",
  "orderRef": "DEMO_ORDER_A",
  "status": "SHIPPED",
  "customerEmail": "privacy-a@example.invalid",
  "paymentSecret": "FAKE_TEST_SECRET_NOT_VALID"
}
~~~

Nếu consumer chỉ cần status, hai field cuối phải bị loại trước khi deliver. Dữ liệu ở đây là synthetic và secret giả không dùng được.

### 7.1. Minimal event

~~~json
{
  "eventType": "ORDER_STATUS_CHANGED",
  "schemaVersion": 2,
  "tenantRef": "DEMO_TENANT_A",
  "orderRef": "DEMO_ORDER_A",
  "status": "SHIPPED",
  "occurredAt": "2026-01-01T00:00:00Z"
}
~~~

OrderRef/tenantRef vẫn có thể linkable: minimal không có nghĩa PUBLIC.

### 7.2. Field scope examples

| Field | Operations | Assigned delivery | Fraud | Public analytics |
|---|---|---|---|---|
| opaqueOrderRef | Scoped | Scoped | Scoped | Không mặc định |
| orderStatus | Có | Có | Khi cần | Aggregate |
| customerEmail | Không mặc định | Approved channel nếu cần | Không mặc định | Không |
| shippingAddress | Không | Active delivery purpose riêng | Không mặc định | Không |
| paymentToken | Không emit | Không emit | Không emit | Không emit |
| fraudScore | Không | Không | Authorized only | Không |
| eventTime | Khi cần | Khi cần | Khi cần | Time bucket phù hợp |
| supportNote | Không | Không | Case review nếu cần | Không |

### 7.3. Unknown fields

New rawLocationHistory hoặc taxId không được tự phát qua generic serializer tới subscribers cũ. CI/runtime schema drift gate reject/quarantine trước egress.

### 7.4. Metadata cũng nhạy cảm

Record IDs, timestamps, debug context, routing keys hoặc error reason có thể tiết lộ identity/behavior. Review cả headers, topic keys và traces.

## 8. Producer-first minimization

~~~java
// Anti-pattern: sends every current/future field.
publisher.publish("orders.events", customerOrderEntity);
~~~

### 8.1. Typed DTO

~~~java
record OrderStatusChangedV2(
    String tenantReference,
    String orderReference,
    String status,
    Instant occurredAt
) {}
~~~

Tạo DTO từ authoritative state với explicit fieldset, không serializing JPA entity hay raw HTTP request.

### 8.2. Audience-specific projections

~~~text
Domain change
  -> Operational: orderRef, status
  -> Delivery: deliveryRef, safe state, assigned stopRef
  -> Fraud: authorized risk signal, policyRef
  -> Analytics: approved aggregate or coarse dimensions
~~~

### 8.3. Trade-off

Nhiều projections tăng schema governance nhưng giảm exposure, giúp retention/ACL theo audience. Không bắt buộc một topic cho mỗi consumer; nhóm những consumer có cùng quyền, purpose, fieldset.

### 8.4. Safe provenance

Có thể giữ sourceEventRef, fieldsetRef, schemaVersion và policyVersion để audit, không log full payload.

## 9. Topology: shared channel và purpose-scoped channels

### 9.1. Shared full topic anti-pattern

~~~text
orders.all-events
  -> support
  -> delivery
  -> analytics
  -> marketing
  -> fraud
~~~

Nếu topic có full customer record, mọi READ principal nhận nhiều field vượt necessity.

### 9.2. Purpose-scoped design

~~~text
orders.status.operational
orders.delivery.assigned
orders.fraud.restricted
orders.analytics.aggregate
~~~

Mỗi topic/queue có schema, access, audience và retention riêng. Tên channel không tự enforce nếu broker ACL vẫn cho wildcard read.

### 9.3. Trusted gateway

~~~mermaid
flowchart TD
    D["Internal domain event"] --> G["Trusted projection gateway"]
    G --> P["Operational projection"]
    G --> R["Restricted fraud projection"]
    G --> A["Aggregated analytics projection"]
    P --> Q1[("Operational topic")]
    R --> Q2[("Restricted topic")]
    A --> Q3[("Analytics channel")]
    Q1 --> C1["Operations identity"]
    Q2 --> C2["Fraud identity"]
    Q3 --> C3["Analytics identity"]
~~~

### 9.4. Shared multi-tenant topic

Nếu consumer A không có quyền tenant B mà vẫn READ shared topic chứa B, tenant header không cứu được. Dùng physically/logically isolated channels hoặc server-side trusted filtering trước client read. Bảo đảm filtering thực sự xảy ra **trước bytes delivery**.

### 9.5. Partition không là security fence

Partition theo tenant hỗ trợ locality/order, nhưng nếu principal có READ topic nó có thể đọc partitions khác theo privileges. Không dùng partitioner làm authorization duy nhất.

## 10. Broker ACL, consumer groups và channel permissions

### 10.1. Kafka-style

Principal có thể cần quyền READ topic/group và một số metadata permissions theo cấu hình. Broker ACL là resource permissions, không tự hiểu customerEmail có được đọc hay không.

### 10.2. Consumer group

Consumer group phối hợp offsets/partitions; nhiều groups có thể đọc cùng topic nếu ACL cho phép. Tên group chứa tenant ID không tạo per-record ACL.

### 10.3. Queue-based systems

Trong RabbitMQ/SQS-like systems, bindings, routing keys và resource policies có thể giới hạn deliveries. Wildcard binding, shared DLQ hoặc elevated admin rights có thể phá scope. Test effective topology, không chỉ xem intended design.

### 10.4. Least privilege theo action

Consumer principal chỉ có READ đúng channel và group; producer chỉ WRITE đúng channel; operator privileges, DELETE/ALTER/CREATE không mặc định cấp cho consumer. Dùng environment-specific identities.

### 10.5. Internal broker copies

Broker replication, segment retention, snapshots hoặc provider-managed backups có thể giữ raw. Consumer scope review cần lifecycle và provider assurance phù hợp, không chỉ quyền client.

## 11. Subscription inventory: biết ai đang nghe dữ liệu nào

### 11.1. Vì sao một sơ đồ publish/subscribe chưa đủ?

Một topic có thể có nhiều consumer group đang chạy, nhóm cũ dừng nhưng giữ ACL, workload tự đăng ký qua IaC hoặc connectors của đối tác. **Intended subscribers** trong thiết kế khác **effective principals** có thể READ.

### 11.2. Subscription registry

~~~text
subscriptionReference
authenticatedPrincipal
ownerTeam
consumerApplicationAndEnvironment
approvedPurpose
allowedEventTypes
allowedTopicQueueNames
tenantAndResourceScope
fieldSetAndSchemaVersion
classificationCeilingAndExplicitRestrictions
allowedDownstreamRecipients
retentionPolicyRef
effectiveStartAndEnd
approvalReference
policyVersion
reviewDue
runtimeObservedConnectionsAndOffsets
~~~

### 11.3. So sánh registry với thực tế

Đối soát IAM ACLs, broker topics/queues, consumer group membership, service accounts, webhook configurations và IaC. Nếu một principal READ ngoài registry, ghi **UNAPPROVED_EFFECTIVE_ACCESS** chứ không chỉ “unknown subscriber”.

### 11.4. Consumer không còn hoạt động vẫn có rủi ro

Khi một nhóm ngừng chạy, retention của broker có thể cho phép nó đọc dữ liệu cũ khi khởi động lại. Offboarding phải revoke quyền, credentials, DLQ/replay access và downstream copies.

### 11.5. Không dùng subscription registry chứa raw dữ liệu

Registry chỉ cần safe references/fieldset names và policy decisions. Nếu chứa customer IDs/tenant relationships có thể liên kết, vẫn phải có IAM và retention cho metadata.

## 12. Event schema và consumer contract

### 12.1. Producer schema khác consumer entitlement

Một event schema định nghĩa những field có thể xuất hiện. **Consumer contract** cần định nghĩa subset theo purpose/actor/recipient và giới hạn uses. Schema validation chỉ nói dữ liệu đúng type, không nói người nhận có quyền.

### 12.2. Contract versioned

~~~yaml
contract_id: ORDER_STATUS_DELIVERY_V2
producer: ORDERS_SERVICE
consumer_principal_ref: DELIVERY_WORKLOAD_PROD
purpose: NOTIFY_ASSIGNED_DELIVERY
event_type: ORDER_STATUS_CHANGED
schema_version: 2
allowed_fields:
  - orderRef
  - deliveryRef
  - status
  - occurredAt
forbidden_fields:
  - paymentToken
  - customerEmail
  - internalFraudScore
tenant_rule: VERIFIED_ACTIVE_ASSIGNMENT
destination_channel_ref: DELIVERY_STATUS_SCOPED
retention_policy_ref: DELIVERY_EVENT_RETENTION_V1
approval_state: NEEDS_REVIEW
~~~

Contract là minh họa, không thay quyền thực thi. NEEDS_REVIEW không cho phép phát raw production.

### 12.3. Forward compatibility và field creep

Các serializer/schema formats có thể hỗ trợ unknown fields hoặc defaults. Một consumer cũ có thể bỏ qua field mới khi parse nhưng **vẫn nhận bytes của field đó**. Vì thế schema evolution phải xét **delivery fieldset**, không chỉ parser compatibility.

### 12.4. Envelope vs payload

Một envelope có eventType, eventId, tenantRef, occurredAt, schemaVersion và correlationRef; payload chứa dữ liệu. Cả hai đều cần classification/allowlist vì headers/keys có thể tiết lộ thông tin.

### 12.5. Avoid magic free-text fields

Một trường details hoặc metadata: arbitrary JSON có thể vô tình chứa email, notes, tokens hoặc linked attributes. Có schema riêng, size caps, type constraints và format-aware scanning theo threat model.

### 12.6. Unknown field behavior

Nếu policy không biết một field mới, quarantine/reject hoặc derive safe projection trước publish. Không allow wildcard pass-through chỉ vì producer và consumer đều parse thành công.

## 13. Headers, routing keys và tracing metadata cũng là dữ liệu

### 13.1. Một payload đã được mask nhưng headers còn lộ

~~~text
topic = orders.status
key = privacy-a@example.invalid
headers:
  x-customer-email: privacy-a@example.invalid
  authorization: FAKE_TEST_BEARER_NOT_VALID
  trace-baggage: customerAddress=FAKE_PRIVATE_ADDRESS
body:
  orderStatus = SHIPPED
~~~

Dù body minimal, broker keys và headers có thể xuất hiện trong retention logs, metrics, replay tooling và consumers.

### 13.2. Routing key an toàn hơn

Dùng opaque routing reference đã review thay raw personal identifier. Tuy nhiên opaque ID vẫn linkable; không tự coi public nếu có lookup table hoặc correlation across topics.

### 13.3. Trace baggage và correlation

Không propagate raw email, phone, session token hoặc full customer record trong baggage. Dùng safe requestRef/traceRef với IAM, retention và cardinality controls.

### 13.4. Schema registry/metadata endpoints

Một registry có thể chứa field names, documentation và example values. Không đặt real data/secrets trong schema examples, docs hoặc sample payloads vì chúng được chia sẻ rộng.

### 13.5. Error headers và retry labels

Một DLQ errorReason có thể chứa raw exception/serialized payload. Sử dụng safe reasonCode và references thay full message.

### 13.6. Verification

Test serialized bytes **bao gồm topic key, headers, body và tracing metadata**, không chỉ response object ở business layer.

## 14. Fan-out: mỗi bản phân phối là một data copy

### 14.1. Một event có thể được nhân nhiều nơi

~~~mermaid
flowchart LR
    P["Order domain event"] --> G["Policy projection gateway"]
    G --> Q1[("Operations queue")]
    G --> Q2[("Delivery queue")]
    G --> Q3[("Analytics stream")]
    G --> Q4[("Audit events")]
    Q1 --> C1["Operations service"]
    Q2 --> C2["Delivery worker"]
    Q3 --> C3["BI pipeline"]
    Q4 --> C4["Security audit"]
    C2 --> W["Partner webhook"]
    C3 --> D[("Warehouse and reports")]
~~~

Mỗi mũi tên là một potential copy/recipient. Một publish thành công có thể tạo bản sao tại broker, consumer memory/cache, database, partner, warehouse, logs, backups và offline reports.

### 14.2. Purpose của fan-out không tự động truyền

Operations team cần SLA metrics, delivery partner cần action state, fraud consumer có thể cần restricted risk signal. Không lấy shared general JSON làm dữ liệu bắt buộc cho mọi bên.

### 14.3. “Chỉ ghi một lần” vẫn có nhiều recipients

Một topic có thể có nhiều consumer groups. Thuật ngữ event bus không xóa nghĩa vụ recipient-level review.

### 14.4. Downstream processors làm mất lineage

Một consumer transform thành CSV/AI summary/feature store có thể không giữ source classification. Cần metadata/policy version theo outputs và lifecycle.

### 14.5. Replay/fan-out làm tăng blast radius

Retention dài hoặc replay API mở rộng thời gian một consumer có thể đọc và nhân data. Quyền REPLAY/EXPORT nên riêng với quyền xử lý sự kiện mới.

## 15. Consumer-side filtering: hữu ích nhưng có giới hạn

### 15.1. Filter sau poll

~~~java
// Anti-pattern for confidentiality from the receiving workload:
if (!message.tenantRef().equals(myTenant)) {
    return;
}
~~~

Nếu workload đã nhận raw message tenant khác, data vẫn đi qua network, client buffers, tracing, retry hoặc log. Filter này có thể giảm misuse tiếp theo, **không chặn disclosure tại delivery boundary**.

### 15.2. Filter ở trusted gateway/broker

Một server có thể kiểm tenant/resource/fieldset trước ghi vào queue riêng hoặc chỉ publish authorized projection. Đây là nơi scope có thể bảo vệ bí mật giữa consumers.

### 15.3. Consumer checks cho current state

Sau khi nhận đúng message, consumer vẫn cần kiểm:
- Message có thuộc current assignment/purpose?
- Event version có bị superseded?
- User/record có bị deleted/restricted?
- Task idempotency đã xử lý?
- Recipient output hiện còn được phép?

### 15.4. Encryption per recipient

Encrypted per-consumer payload giúp giới hạn plaintext reader nếu key custody được thiết kế đúng. Nhưng không thay authentication, payload necessity, routing, retention hoặc key/metadata governance; consumers với decrypt key vẫn thấy data.

### 15.5. Fail-safe when verifier unavailable

Nếu consumer không kiểm được entitlement hiện tại, không gửi tiếp raw đến webhook hoặc lưu use-purpose vượt policy. Safe defer/retry với bounded protected storage và incident alert, không ghi payload vào general DLQ vô hạn.

## 16. Multi-tenant consumer isolation

### 16.1. Các mô hình

- Dedicated channel/namespace mỗi tenant.
- Shared broker, isolated topics/queues per group of tenants.
- Shared topic nhưng chỉ internal trusted processors được READ; gateway phát per-tenant projections.
- Consumer owns multiple tenants do approved account/workload mapping.
- External partner chỉ nhận scoped outputs qua webhook/API.

Mỗi mô hình có chi phí vận hành khác nhau. Điều quan trọng là **principal nào thực sự có khả năng nhìn thấy byte của tenant khác**.

### 16.2. Tenant header không tạo chính sách

~~~text
Message headers: tenantRef=DEMO_TENANT_B
Consumer config: tenantRef=DEMO_TENANT_A
Handler drops B after poll.
~~~

Nếu A có READ shared topic, đó vẫn là wrong-tenant exposure theo boundary của A. Dùng trusted server filtering hoặc isolated channels.

### 16.3. Cross-tenant resource references

Một event có thể có orderRef và assignedPartnerRef. Khi consumer gọi DB để enrich, cần verified partner/tenant binding cho requested resource; không tin các IDs xuất hiện trong message là quyền đọc.

### 16.4. Tenant migration

Khi tenant chuyển region/account/service, stale consumers hoặc old topics có thể vẫn giữ data và ACL. Migration plan cần revoke old readers, stop fan-out, reconcile backlog/cache và inventory copies.

### 16.5. Per-tenant rate limits không thay isolation

Rate limiting giúp abuse/availability nhưng một single wrong-tenant message vẫn là disclosure. Security tests phải thử direct read/wildcard subscription với principal sai.

### 16.6. Test positive case

Một valid consumer của tenant A vẫn nhận approved event A và xử lý đúng, trong khi không nhận event B; tránh test “không có data” PASS vì topic không hoạt động.

## 17. Scope theo recipient và active relationship

### 17.1. Consumer là workload, người nhận có thể là cá nhân

Một internal delivery worker có thể nhận event để gửi thông báo tới customer. Không tự cho worker gửi raw profile cho bất kỳ email/phone nào mà model hoặc producer đề xuất.

### 17.2. Authorized recipient resolution

~~~text
Input:
  trusted eventRef, orderRef, eventType
Lookup:
  authoritative order-owner or active assignment
Policy:
  purpose, channel and verified recipient reference
Output:
  safe templated payload with approved fields
~~~

### 17.3. Assignment có thời hạn

Nếu order đã đổi đối tác giao nhận, một message cũ trong queue không tạo quyền hiện tại cho partner A. Kiểm active assignment **trước external side effect**, và hạn chế dữ liệu đã đi tới partner khi assignment trước đó còn hiệu lực.

### 17.4. Consent và preference

Một consumer marketing chỉ được gửi messages tới users có eligibility phù hợp. Nhưng không phải mọi security/operational message đều dùng cùng consent rule; quyết định theo purpose và pháp lý áp dụng. Không tự dùng một boolean subscribed cho mọi dữ liệu và action.

### 17.5. Denial reason có thể lộ

Một response “không gửi vì khách đang bị điều tra” có thể tiết lộ private status. Safe error codes thay lý do có PII/attributes ngoài quyền.

## 18. API scopes và messaging scopes: đồng bộ nhưng không đánh đồng

### 18.1. Request/response API

Một API thường xác thực caller và kiểm quyền ở thời điểm request. Consumer có thể chọn resource cụ thể. Record authorization, field projection và output response contract dễ gắn vào HTTP handler.

### 18.2. Async publish/subscribe

Một event được phát tại thời điểm T1, consumer nhận tại T2, replay ở T3; actor và resource permission có thể thay đổi. Cần quyết định **time basis** cho authorization và use, không mặc định grant từ T1 vĩnh viễn.

### 18.3. Event delivery vs consumer lookup

Một minimal event có opaque ID; consumer gọi authorized API để lấy thông tin hiện tại khi cần. Pattern này giảm raw event fan-out nhưng thêm API dependency, replay semantics và need-to-know checks.

### 18.4. OAuth scopes

API OAuth scope là quyền yêu cầu action trên service; bearer token scope không tự cho quyền đọc DB row hoặc topic chứa nhiều tenants. Kết hợp actor/tenant/resource/field/purpose checks.

### 18.5. Streaming endpoints

SSE/WebSocket subscribers cũng là consumers. Server phải authorize per-channel/per-resource khi subscribe, kiểm token expiry/revoke và pre-release payload, không chỉ xác thực kết nối ban đầu rồi gửi mọi events.

### 18.6. Error/retry semantics

HTTP 403/404 từ enrichment API có thể cho biết không còn quyền; không convert thành “retry with admin token” để ép thành công. Quarantine/drop/no-op theo business contract, audit an toàn.

## 19. Webhooks: consumer scope vượt tổ chức

### 19.1. Webhook là onward disclosure

Khi internal event chuyển thành HTTPS POST tới partner, partner là recipient độc lập và có thể lưu payload/log/backup. Kiểm approved data categories, purpose, region, contract, endpoint control và retention.

### 19.2. Anti-pattern full object

~~~json
{
  "event": "ORDER_UPDATED",
  "order": {
    "orderRef": "DEMO_ORDER_A",
    "email": "privacy-a@example.invalid",
    "paymentSecret": "FAKE_TEST_SECRET_NOT_VALID",
    "supportNotes": "FAKE_PRIVATE_NOTE"
  }
}
~~~

Partner chỉ cần status không nên nhận toàn object.

### 19.3. Minimal webhook

~~~json
{
  "eventId": "DEMO_EVENT_A",
  "type": "ORDER_DELIVERY_STATUS_CHANGED",
  "schemaVersion": 2,
  "deliveryRef": "DEMO_DELIVERY_A",
  "state": "DISPATCHED",
  "occurredAt": "2026-01-01T00:00:00Z"
}
~~~

Các references vẫn linkable nên cần authorized recipient, mTLS/signature/token scheme phù hợp và lifecycle.

### 19.4. Signature ≠ authorization

Một HMAC signature có thể giúp receiver xác thực nguồn/integrity nếu key được quản tốt, nhưng không chứng minh **sender được phép chia sẻ nội dung với recipient**. Kiểm egress policy trước send, và receiver phải chống replay/scope misuse.

### 19.5. Endpoint allowlist

Không để payload của event hoặc model tự đưa arbitrary external URL cho webhook router. Verify endpoint ownership/approved recipient, tránh redirect/SSRF hoặc chuyển data sang dịch vụ khác ngoài policy.

### 19.6. Retries và replay

Webhook retry sau khi assignment/consent đổi cần kiểm current eligibility theo use case; nếu payload đã đến trước đó, revoke future sends không thể thu hồi remote logs.

## 20. CDC và database-derived consumer scope

### 20.1. CDC thường chứa raw hơn domain event

Change Data Capture có thể phát toàn row hoặc before/after images. Nếu mục đích consumer chỉ cần status change, raw CDC feed là excessive disclosure.

### 20.2. Data flow

~~~mermaid
flowchart LR
    D[("Orders DB")] --> C["CDC connector / log reader"]
    C --> B[("Restricted raw CDC channel")]
    B --> P["Trusted transformer and policy"]
    P --> O[("Operational scoped events")]
    P --> A[("Analytics approved projection")]
    P --> F[("Restricted fraud projection")]
    B --> Q[("Retries / DLQ protected")]
~~~

### 20.3. Bootstrap snapshots

Initial CDC snapshot có thể copy toàn bảng, khác incremental changes. Review source classification, high privilege credentials, memory/disk spools và external destination **trước khởi động connector**.

### 20.4. Before-images và metadata

Old values đã bị xóa khỏi primary vẫn có thể nằm trong CDC logs/broker retention. Không coi delete event sẽ retroactively erase historical messages.

### 20.5. Consumer entitlement

Không cho mỗi downstream consumer READ raw CDC topic chỉ vì có nhu cầu data sync. Dùng trusted transformer sinh approved data products theo consumer purpose.

### 20.6. Delete propagation

CDC consumers phải xử lý delete/tombstone/retention events đúng; nếu bỏ qua, warehouse/cache/search tiếp tục giữ record quá hạn. Replay phải reconcile current restriction ledger.

## 21. Transactional outbox: đáng tin cậy không có nghĩa tự an toàn dữ liệu

### 21.1. Outbox giải quyết bài toán nào?

Một application ghi thay đổi domain state và outbox event trong một DB transaction để giảm sai lệch giữa database update và publish bất đồng bộ. Worker sau đó đẩy event tới broker.

~~~mermaid
flowchart TD
    A["Order service transaction"] --> D[("Orders + outbox tables")]
    D --> W["Authorized outbox publisher"]
    W --> R["Producer-side field projection"]
    R --> P["Recipient/subscription policy"]
    P --> B[("Scoped broker topic")]
    B --> C["Authorized consumer"]
~~~

### 21.2. Đừng lưu full entity trong outbox mặc định

Outbox table có thể là **bản sao raw lâu hơn sự kiện hiện hành** và được DB backup/CDC/monitor. Nếu mọi audience chỉ cần status, lưu minimal domain event hoặc protected internal reference với transformer. Không biến outbox thành nơi tập trung secrets.

### 21.3. Policy nên được kiểm lúc nào?

Tại domain change, xác minh event contract. Trước publish, xác minh current publisher permission, fieldset, destination/recipient và schema policy. Với delayed task/replay, có thể cần current restrictions hoặc versioned decision theo approved semantics.

### 21.4. Delete of business row khác delete of outbox event

Outbox có retention và cleanup riêng. Nếu source đã xóa, old outbox payload vẫn có thể chờ publish hoặc nằm trong backup. Track source data lifecycle và replay limitations.

### 21.5. Exactly-once không tự là privacy guarantee

Ngay cả khi delivery semantics ngăn duplicate business effects, một message đã ghi raw vào broker vẫn là bản sao. Idempotency chỉ giải quyết lặp xử lý, không phải quyền nhận data.

### 21.6. Inbox/dedup tables

Một consumer có thể lưu eventId, processedAt, payload hash hoặc full message trong inbox. Chọn metadata tối thiểu; full payload inbox tạo thêm retention/field-classification problem.

## 22. Commands, events và notifications cần scope khác nhau

### 22.1. Event: sự thật domain đã xảy ra

Ví dụ ORDER_STATUS_CHANGED mô tả trạng thái chuyển đổi. Nó không tự là authorization grant để partner đọc customer profile.

### 22.2. Command: yêu cầu hành động

Ví dụ SEND_ORDER_NOTIFICATION yêu cầu một worker gửi thông báo. Cần authorization cho actor/purpose/recipient trước enqueue và **revalidation trước side effect** khi permission có thể thay đổi.

### 22.3. Notification: thông tin đã chọn cho người nhận

Webhook/SMS/email cần output projection riêng và recipient binding, thường hẹp hơn internal event.

### 22.4. Không giấu quyền trong field tên action

Một command body có action=EXPORT_ALL hoặc role=ADMIN do model/client sinh không tạo quyền. Tool/command executor phải dùng verified principal và approved operation.

### 22.5. Event không thay API read permission

Nếu consumer nhận eventId/orderRef rồi gọi authorized detail endpoint, API phải check current tenant/resource scope. Việc message “đến từ trusted broker” không chứng minh consumer có quyền đọc mọi liên quan.

### 22.6. Design for minimization

Nếu workflow chỉ cần wake-up signal, event reference + safe status có thể đủ; consumer lấy data cần thiết theo current policy sau đó. Cân nhắc availability/latency trade-offs nhưng không bỏ authorization.

## 23. Sensitive payloads, classification và derived attributes

### 23.1. Các loại nhạy cảm

| Category | Ví dụ | Rủi ro khi fan-out |
|---|---|---|
| Credentials | bearer token, password, private key | Lấy quyền hệ thống |
| Contact | email, phone, địa chỉ | Lộ danh tính, spam/harassment |
| Location | GPS, delivery destination | Theo dõi/correlation |
| Financial | card data, transaction detail | Fraud, loss of confidentiality |
| Support notes | free-text complaints, attachments | Khó scan và cần purpose review |
| Employee records | payroll, HR status | Disclosure trái quyền |
| Fraud/risk | score, internal investigation | Inference/sensitive decisions |
| Pseudonymous IDs | customerRef, deviceRef | Linkage across datasets |
| Derived metrics | segment/behavior/aggregate | Re-identification/differencing |
| Routing metadata | topic key, headers, trace ID | Existence và relationships |

### 23.2. Không xem pseudonym là anonymous

Opaque userRef có thể được đối chiếu ở consumer khác hoặc kết hợp time/location. Scope của data derivatives phải dựa linkability/purpose, không chỉ không thấy tên.

### 23.3. Mô hình mixed classification

Một event có status INTERNAL, email RESTRICTED, paymentToken SECRET. Không nên đưa tất cả vào INTERNAL topic rồi mong consumers chỉ lấy status; tách representation hoặc omit forbidden data.

### 23.4. Unstructured content

Message có freeTextNote hoặc rawErrorMessage có thể chứa PII/secret. Một schema chỉ nói string không kiểm meaning. Dùng approved fields, bounds, format-aware review và safe error codes.

### 23.5. Aggregation không tự public

Analytics consumer lấy nhiều events có thể tổng hợp KPI, nhưng small groups và repeated filtering có thể suy ra subject. Derived output cần disclosure review và recipient controls.

### 23.6. Labels có provenance

Classification từ authoritative catalog và approved schema, không từ event header do untrusted producer tự đánh PUBLIC. Khi unknown, cần conservative route/approval.

## 24. Encryption, signatures và secret management cho consumer channels

### 24.1. TLS bảo vệ vận chuyển

TLS/mTLS có thể hạn chế network interception và xác thực endpoints khi cấu hình đúng. Nhưng TLS tới **sai recipient** vẫn là disclosure; cần allowlist/purpose-bound authorization.

### 24.2. Encryption at rest

Broker segments, queue spools, object backups và external caches có thể được mã hóa at rest. Khi consumer có decrypt access, nó vẫn thấy raw fields; encryption không thay field minimization.

### 24.3. Per-recipient encryption

Có thể encrypt phần payload chỉ recipient có quyền decrypt được. Điều này cần key distribution/rotation, audience binding, metadata classification và resilience design. Nếu topic có ciphertext nhưng unprotected headers chứa email, vẫn leak.

### 24.4. Message signature/HMAC

Signatures có thể hỗ trợ integrity/origin validation; **không cấp phép** cho một producer gửi sensitive data tới bất kỳ subscriber. AuthN/anti-replay và AuthZ/recipient scope cần riêng.

### 24.5. Key lifecycle và revocation

Revoke key có thể ngăn future decrypt trong scope, nhưng consumer đã lưu plaintext trước đó vẫn có copy. Không tuyên bố remote data erased vì key rotation.

### 24.6. Không log secrets

Credential lỗi trong broker client, connection strings, SASL config, signed webhook secrets và bearer tokens không được đưa vào logs hoặc DLQ diagnostics.

## 25. Retry queues, DLQ và temporary buffers

### 25.1. Các nơi chứa copy

- Producer local buffer.
- Transactional outbox.
- Broker main topic/queue.
- Consumer prefetch/client buffer.
- Retry topic/queue.
- Dead-letter queue (DLQ).
- Consumer inbox/dedup state.
- Failed export staging files.
- Error logs và alert notifications.
- Provider backup/DR snapshots.

### 25.2. DLQ có thể chứa raw payload ngoài scope

Nếu processing error handler gửi toàn event vào shared DLQ do nhiều teams đọc được, consumer isolation ở main topic không còn đủ. DLQ phải có **cùng hoặc chặt hơn** classification/access/retention, hoặc chỉ chứa safe metadata reference.

### 25.3. DLP ở failure path

Một exception thường dump serialized message, headers hoặc stack. Test malformed schema, timeout, retry exhaustion và poison message để bảo đảm failure diagnostics không phát raw.

### 25.4. Bounded retention và ownership

Retry/DLQ cần owner, purpose, max retries/review window, TTL và cleanup. Không dùng “giữ tới khi ai đó mở ticket” làm thời hạn vô hạn cho dữ liệu nhạy cảm.

### 25.5. Quarantine khác data lake

Quarantine cho unknown schema không được là nơi raw storage rộng quyền. Restrict ACL, quarantine namespace, review owner, no unapproved egress và expiry conditions.

### 25.6. Poison messages

Nếu message không parse được, không chuyển raw body tới một SaaS support tool không được duyệt. Dùng safe reason code, messageRef và controlled access đến protected message only when necessary.

## 26. Replay, backfill và consumer scope theo thời gian

### 26.1. Tại sao replay rủi ro?

Consumer có thể đọc dữ liệu từ quá khứ dù bây giờ không còn active assignment/consent hoặc record đã xóa. Backfill có thể nhân dữ liệu sang warehouse/provider mới.

### 26.2. Offset không phải quyền

Reset offset về earliest hoặc tạo consumer group mới có thể cho client đọc historical messages trong retention window. Hạn chế REPLAY bằng workload privileges, policy, authorized source và records/fields.

### 26.3. Event-time vs processing-time

~~~text
occurredAt: when business event happened
publishedAt: when producer sent it
receivedAt: when consumer fetched it
processedAt: when action was performed
retentionAnchor: approved policy-specific time
~~~

Không tự reset permitted-use/retention window mỗi lần replay hoặc reindex.

### 26.4. Late events

Một delivery status event đến muộn sau khi shipment chuyển partner có thể không còn được gửi tới old partner. Recheck current assignment trước external effect, nhưng cũng phải định nghĩa nghiệp vụ có cho historical reporting với separate purpose hay không.

### 26.5. Backfill thuộc purpose mới?

Một BI team yêu cầu replay full order topic để xây AI dataset. Dù topic historical có sẵn, đây có thể là **new processing purpose/recipient**, cần data/contract approval, minimization và retention.

### 26.6. Replay ledger

Có thể lưu safe replay requestRef, actor, purpose, topic/partition range, approved fieldset, recipients, policyVersion và outcome; không log raw events.

## 27. Consumer retention không giống broker retention

### 27.1. Hai đồng hồ khác nhau

- **Broker retention:** Message còn tồn tại trong main/retry/DLQ segments.
- **Consumer retention:** Dữ liệu sau khi nhận được lưu trong DB, cache, report, AI/vector store, logs hoặc backup của consumer.

Một topic TTL 1 ngày không xóa rows consumer đã lưu 1 năm. Ngược lại, consumer phải xóa sau 1 ngày cũng không có nghĩa broker archive đã hết hạn.

### 27.2. Copy/retention graph

~~~mermaid
flowchart TD
    P["Producer event"] --> O[("Outbox")]
    O --> B[("Broker topic")]
    B --> R[("Retry and DLQ")]
    B --> C["Consumer"]
    C --> DB[("Consumer DB/cache")]
    C --> L[("Consumer logs/traces")]
    C --> X["Webhook/export recipient"]
    DB --> BA[("Consumer backups")]
    P --> INV["Data map and label provenance"]
    INV --> LC["Per-copy lifecycle and expiry"]
    O --> LC
    B --> LC
    R --> LC
    DB --> LC
    L --> LC
    X --> LC
    BA --> LC
~~~

### 27.3. Retention anchors

Xác định event time, consumption time, business case closure, purpose expiration, active legal hold và provider backup lifecycle. Không dùng số ngày chung cho tất cả fields/consumers.

### 27.4. Temporary retries và retention

Một retry có thể kéo dài processing window. Nếu message đã expired/restricted theo current policy, worker nên no-op/defer/cleanup thay vì cố gửi đi cho đủ retry count.

### 27.5. Operational audit khác raw event store

Có thể giữ minimal counts/decision metadata để chứng minh xử lý mà không lưu lại toàn raw payload. Audit metadata cũng có thể linkable và cần privacy/retention riêng.

## 28. Delete/restrict propagation qua consumer graph

### 28.1. Xóa source không tự xóa downstream

Một customer xóa tài khoản; broker topic, retry/DLQ, consumer DB, warehouse, index, report, support ticket và backups có thể còn dữ liệu. Cần **inventory of recipients and copies** và policy propagation.

### 28.2. Deletion event phải được thiết kế kỹ

~~~json
{
  "type": "DATA_RESTRICTION_CHANGED",
  "schemaVersion": 1,
  "resourceRef": "DEMO_CUSTOMER_A",
  "restrictionGeneration": 7,
  "effectiveAt": "2026-01-01T10:00:00Z"
}
~~~

Đây là minimal example; message reference vẫn linkable. Quyền tạo restriction/tombstone phải thuộc authoritative service, không để untrusted client phát xóa records tùy ý.

### 28.3. Consumer nhận delete event không là hoàn tất xóa

Consumer có thể fail, skip event, backup còn hoặc downstream export đã được gửi. Deletion ledger cần per-target outcomes: REQUESTED, ACK, LOGICALLY_INACCESSIBLE, BACKUP_PENDING, PARTIAL, UNKNOWN.

### 28.4. Current restriction generations

Một consumer nhận event cũ generation=5 sau current restriction generation=7 không được làm policy rollback. Dùng version/order semantics thích hợp với storage/stream và conflict handling.

### 28.5. Legal hold

Nếu selected audit evidence có valid hold, bảo toàn scoped evidence với read restrictions, không tự delete trái nghĩa vụ và không tiếp tục general processing. Release hold kích hoạt retention re-evaluation.

### 28.6. External recipients

Một webhook đã được gửi ra đối tác có thể nằm trong logs/backups của họ. Stop new sends hoặc revoke token không chứng minh họ xóa copies cũ. Cần contract/deletion requests/attestation theo boundary.

## 29. Restore, disaster recovery và consumer scope drift

### 29.1. Snapshot cũ có thể mang quyền cũ

Restore broker/topic ACL, consumer group config, credentials hoặc subscription registry từ thời điểm cũ có thể phục hồi READ grants đã revoke.

### 29.2. Restore event graph an toàn

~~~mermaid
flowchart TD
    B["Historical broker/consumer snapshot"] --> I["Isolated recovery"]
    L["Current IAM, subscription and deletion ledger"] --> R["Reconciliation gate"]
    I --> R
    R --> A["Apply current allowed subscriptions and fieldsets"]
    A --> D["Block deleted or restricted records and stale replay"]
    D --> K["Rotate or revoke obsolete credentials"]
    K --> V["Negative + positive verification"]
    V --> S["Open controlled consuming and outputs"]
~~~

### 29.3. Delivery positions không đủ

Restore offset có thể replay old messages. Review replay start, data retention, current grant and downstream side effects before enabling consumers.

### 29.4. Recovery consistency vs privacy

An RTO/RPO target có thể đạt nhưng hệ thống vẫn lộ wrong-tenant data nếu old ACL/secret khôi phục. DR tests cần cả functionality và current security/privacy constraints.

### 29.5. Chặn message resurrected

Tombstones/restriction generations cần survive restore horizon theo policy. Nếu consumer cache chỉ lưu last state mà backup cũ ghi đè, current authoritative state phải được áp trước serving.

### 29.6. Test restore bằng synthetic

Không mở full production broker snapshot cho sandbox rộng quyền để test. Dùng isolated recovery environment, controlled synthetic markers hoặc case-approved secure enclave.

## 30. Purpose, consent và quyền theo vòng đời

### 30.1. Không gộp mọi purpose vào một flag

Operational order fulfillment, transactional notification, marketing, security investigation và analytics có thể có căn cứ/điều kiện khác nhau. Một boolean subscribed không đủ thể hiện toàn bộ.

### 30.2. Consent withdrawal

Nếu một marketing consumer không còn được nhận event theo approved consent/purpose policy, chặn future deliveries và pending sends; đánh giá downstream data theo retention/deletion. Không tự áp cùng rule cho các security audit events có nghĩa vụ khác.

### 30.3. Assignment change

Nếu partner A không còn giao order X, pending webhook tới A phải được re-evaluate trước send. Đã gửi khi A có quyền là historical copy cần quản lý theo contract, không thể thu hồi tức thì bằng revoke.

### 30.4. Purpose extension

Một consumer được cấp order status để support không được mặc định chuyển toàn events sang LLM training. New purpose review cần inputs, output, provider, retention, subject scope và recipients.

### 30.5. Expiry và reviews

Mỗi consumer grant có owner, effective period, reviewDue, purpose/contract refs. Không auto-renew group ACL vô thời hạn chỉ vì consumer vẫn hoạt động.

### 30.6. Stale authorization

Khi policy service unavailable, thiết kế safe fallback theo data class/action; với high-risk third-party export, thường defer/deny thay vì bypass. Có thể giữ approved safe operational signals theo policy đã được duyệt, không tự phát raw.

## 31. Revocation, offboarding và credential hygiene

### 31.1. Những việc cần làm khi consumer rời hệ thống

1. Xác định subscription/owner/workload identity.
2. Chặn new subscriptions/deliveries.
3. Revoke broker ACLs, OAuth grants, certificates và API keys trong scope.
4. Disable webhook endpoints/route, producers và schedules.
5. Drain/cancel/review retry and DLQ messages theo current policy.
6. Kiểm current broker offsets/history read privileges.
7. Xác định downstream stores/cache/warehouse/reports/exports của consumer.
8. Xử lý retention/deletion/hold cho các bản sao.
9. Kiểm test/DR/backup và restart behavior.
10. Ghi per-target evidence; không tuyên bố past deliveries đã bị thu hồi nếu không có chứng cứ.

### 31.2. Revoke ACL khác xóa data

Consumer không còn READ topic nhưng vẫn có local DB/export. Credential revocation chỉ hạn chế tiếp cận trong tương lai, không tự xóa historical copies.

### 31.3. Shared credentials gây khó offboard

Nếu nhiều consumers dùng chung một principal, revoke có thể ảnh hưởng workloads khác; không revoke thì stale consumer còn quyền. Thiết kế separate identities ngay từ onboarding.

### 31.4. Group name không đủ để dừng consumer

Xóa consumer group offsets không thu hồi token READ trên topic, và đổi group ID có thể bắt đầu đọc lại. Phải kiểm IAM/broker permissions thực.

### 31.5. Evidence tối thiểu

Ghi consumerRef, revokedPrincipalRef, channel scopes, effectiveAt, policyVersion, observed access denial, known downstream cleanup và unverified recipients—không gắn full raw event payload.

## 32. Gate phê duyệt consumer mới và subscription change

### 32.1. Trước khi bật quyền READ/SUBSCRIBE

Một consumer mới nên nêu:
- Business owner và approved purpose.
- Verified workload principal, environment và tenant bindings.
- Event types, topic/queue, delivery mode và replay needs.
- Fieldset/data classes thực sự cần.
- Downstream stores, external recipients và exports.
- Region/provider/subprocessor nếu áp dụng.
- Retention anchor, backup, deletion và incident obligations.
- SLO/reliability và schema compatibility.
- Cách test wrong-scope, legitimate delivery và failure paths.

### 32.2. Decision flow

~~~mermaid
flowchart TD
    A["New subscription or changed scope"] --> B["Identify workload, owner and purpose"]
    B --> C["Classify event fields, tenants and recipients"]
    C --> D{"Existing minimal projection sufficient?"}
    D -- "Yes" --> E["Use already approved field contract"]
    D -- "No" --> F["Design new scoped projection/queue"]
    E --> G["Verify identity, broker ACL and current scope"]
    F --> G
    G --> H["Review retention, DLQ, replay, export and provider"]
    H --> I{"Approved in scope?"}
    I -- "No/Unknown" --> X["Deny/defer/review"]
    I -- "Yes" --> J["Issue narrow credentials and routing config"]
    J --> K["Run synthetic boundary tests"]
    K --> L["Enable and monitor effective subscriptions"]
~~~

### 32.3. Avoid silent self-service READ_ALL

Một developer có thể tự tạo group ID nhưng không được tự cấp ACL wildcard trên all topics. Subscription provisioning cần kiểm verified principal/purpose và audit.

### 32.4. Change review

New event field, broadened routing key, enabling external connector, moving to shared DLQ, enabling history replay hoặc new consumer group đều có thể mở scope. Trigger reapproval theo risk, không chỉ code compilation.

### 32.5. Exception có hạn

Một investigation có thể cần replay restricted events; cần case reference, time-bound access, protected processing zone, audit và cleanup. Không biến forensic exception thành consumer vĩnh viễn.

## 33. Vendor, SaaS, cloud broker và recipient copies

### 33.1. Shared responsibility

Khách hàng có thể quản publisher schema, topics, ACLs và credentials; managed broker provider quản storage/replication/backups theo product. Phải dùng **service-specific documentation và contract** để biết nơi dữ liệu được lưu/processing, không suy từ một region setting.

### 33.2. Onward recipients

Webhook partner, SIEM, analytics SaaS, CRM connector, AI/embedding provider và observability vendor đều là data recipients có thể tạo copies, logs và backups riêng. READ một internal topic không tự cho phép onward export.

### 33.3. Copy inventory

~~~text
producer outbox
broker main segments/replicas
retry and DLQ
provider backups
consumer buffers/inbox
consumer database/cache/index
search/analytics/AI derivatives
webhook/API recipient and support logs
files/reports downloaded by humans
consumer-side backup/restore
~~~

### 33.4. Data residency

Primary broker region, DR replicas, support remote access, logging/telemetry và subprocessor location có thể có rules khác. Review data category và provider feature theo contract.

### 33.5. AI consumers

Một AI assistant có thể có quyền xử lý restricted support summaries nhưng không tự được quyền dùng raw events cho model training/evaluation. Tool/context/output gates và provider copy review là các steps bổ sung.

### 33.6. Delete/attestation limitations

Nếu managed broker internal backups không expose granular purge, báo retention/restore semantics hoặc provider attestation theo scope; không hứa physical erasure từ client DELETE/retention config.

## 34. SQL: registry của consumer entitlement

Dữ liệu quản lý quyền không nên chứa full raw payload. SQL dưới đây là metadata schema minh họa, không hoàn chỉnh về tenancy/RLS/IAM.

### 34.1. Consumers và identities

~~~sql
CREATE TABLE message_consumer_registry (
    consumer_reference VARCHAR(160) PRIMARY KEY,
    owner_team_reference VARCHAR(160) NOT NULL,
    workload_principal_reference VARCHAR(240) NOT NULL,
    environment_reference VARCHAR(100) NOT NULL,
    active_state VARCHAR(60) NOT NULL,
    review_due_at TIMESTAMPTZ
);
~~~

### 34.2. Subscription policies

~~~sql
CREATE TABLE message_consumer_grant (
    grant_reference VARCHAR(160) PRIMARY KEY,
    consumer_reference VARCHAR(160) NOT NULL
        REFERENCES message_consumer_registry(consumer_reference),
    purpose_reference VARCHAR(160) NOT NULL,
    channel_reference VARCHAR(160) NOT NULL,
    event_type VARCHAR(160) NOT NULL,
    approved_fieldset_reference VARCHAR(160) NOT NULL,
    tenant_scope_reference VARCHAR(160) NOT NULL,
    resource_relationship_policy_ref VARCHAR(160) NOT NULL,
    retention_policy_reference VARCHAR(160) NOT NULL,
    policy_version VARCHAR(120) NOT NULL,
    approval_reference VARCHAR(160) NOT NULL,
    effective_from TIMESTAMPTZ NOT NULL,
    effective_until TIMESTAMPTZ,
    state VARCHAR(60) NOT NULL
);
~~~

### 34.3. Routing/evidence ledger

~~~sql
CREATE TABLE message_delivery_decision (
    delivery_reference UUID PRIMARY KEY,
    event_reference UUID NOT NULL,
    consumer_reference VARCHAR(160) NOT NULL,
    grant_reference VARCHAR(160),
    recipient_reference VARCHAR(160) NOT NULL,
    fieldset_reference VARCHAR(160) NOT NULL,
    policy_version VARCHAR(120) NOT NULL,
    decision VARCHAR(60) NOT NULL,
    enforcement_outcome VARCHAR(60) NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL
);
~~~

Một row ALLOW không chứng minh downstream received/deleted, và không nên chứa raw payload hoặc customer identifiers ở reason string.

### 34.4. Retention theo metadata

Registry/grants và decision audit có thể còn chứa linkable refs; xác định retention và access riêng. Không giữ recipientEmail hay raw auth token trong audit.

### 34.5. Query về grants quá hạn

~~~sql
SELECT
    consumer_reference,
    channel_reference,
    purpose_reference,
    state
FROM message_consumer_grant
WHERE state = 'ACTIVE'
  AND effective_until IS NOT NULL
  AND effective_until <= :trusted_now;
~~~

Query chỉ tìm candidates; phải revoke actual broker ACL/route và xử lý existing messages/copies.

### 34.6. So registry với actual broker

Một IAM ACL cho phép wildcard READ nhưng registry chỉ liệt kê một topic là **drift**. SQL registry không thay actual broker security policy; cần connector/API observation và reconciliation.

## 35. YAML policy-as-code: Consumer scope

~~~yaml
policy_id: MESSAGE_CONSUMER_SCOPE_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: API và message
lesson: Consumer scope
approval_state: NEEDS_REVIEW
policy_owner: data_governance_owner
technical_owner: messaging_platform_owner

identity:
  trusted_source: VERIFIED_WORKLOAD_IDENTITY
  allow_client_provided_role_as_authority: false
  separate_test_and_production_principals: true
  require_approved_subscription_registry: true

scope:
  tenant_resource_policy_ref: CONSUMER_TENANT_RELATIONSHIP_V1
  require_named_business_purpose: true
  bind_consumer_to_current_grant: true
  support_expiry_and_revocation: true
  unknown_current_entitlement: DENY_OR_DEFER

schemas:
  catalog_ref: APPROVED_MESSAGE_SCHEMAS_V1
  require_approved_event_type: true
  require_field_allowlist_by_audience: true
  unknown_new_field: REJECT_OR_QUARANTINE
  forbid_generic_full_entity_publish: true
  audit_keys_and_headers: true

routing:
  approved_channels_ref: PURPOSE_SCOPED_CHANNELS_V1
  require_broker_acl_reconciliation: true
  forbid_wildcard_read_without_exception: true
  shared_topic_requires_pre_delivery_scope_assurance: true
  partner_webhook_requires_recipient_allowlist: true
  block_unapproved_external_egress: true

delivery:
  require_verified_tenant_binding: true
  require_active_relationship_when_applicable: true
  restrict_replay_to_approved_purpose: true
  do_not_treat_group_id_as_security_boundary: true
  do_not_treat_signed_webhook_as_recipient_authorization: true

storage:
  outbox_data_minimization: true
  retry_and_dlq_policy_ref: RESTRICTED_MESSAGE_FAILURE_HANDLING_V1
  consumer_retention_policy_ref: CONSUMER_OUTPUT_RETENTION_V1
  provider_backup_policy_ref: BROKER_BACKUP_LIFECYCLE_V1

deletion:
  authoritative_restriction_registry_ref: RESOURCE_RESTRICTIONS_V1
  require_tombstone_or_version_handling: true
  track_downstream_targets: true
  restore_reconciliation_required: true
  distinguish_logical_from_physical_deletion: true

observability:
  no_raw_message_in_error_log: true
  record_safe_policy_decision_metadata: true
  report_unknown_subscribers_and_copies: true

test_requirements:
  - WRONG_CONSUMER_PRINCIPAL
  - WRONG_TENANT_AND_RESOURCE
  - UNAPPROVED_FIELD_SCHEMA_DRIFT
  - HEADER_AND_TOPIC_KEY_LEAKAGE
  - WILDCARD_SUBSCRIPTION
  - DLQ_RETRY_AND_POISON_MESSAGE
  - LATE_REPLAY_AND_REVOCATION
  - CONSUMER_OUTPUT_AND_CACHE
  - RESTORE_RECONCILIATION
  - POSITIVE_AUTHORIZED_DELIVERY

review_triggers:
  - NEW_CONSUMER_OR_WORKLOAD
  - EVENT_SCHEMA_OR_FIELD_CHANGE
  - TOPIC_ACL_OR_QUEUE_BINDING_CHANGE
  - NEW_EXTERNAL_WEBHOOK_OR_PROVIDER
  - NEW_TENANT_OR_ASSIGNMENT_RULE
  - REPLAY_BACKFILL_OR_DLQ_CHANGE
  - RETENTION_OR_LEGAL_HOLD_CHANGE
  - PURPOSE_OR_CONSENT_CHANGE
  - INCIDENT_OR_CONSUMER_OFFBOARDING
~~~

### 35.1. NEEDS_REVIEW không cấp quyền

YAML chưa được mapping, approved và enforce không làm broker tự chặn broad subscriptions. Các references cần implementation và runtime proof.

### 35.2. Policy combining

READ được trên operational channel + purpose analytics không đồng nghĩa có quyền raw fraud fields. Deny/restrict obligations phải được áp **đồng thời** theo principal, data, purpose và recipient.

### 35.3. Runtime drift

Một ACL rộng vẫn tồn tại dù YAML ghi forbidWildcardRead. So sánh desired policy với effective broker grants, webhook endpoints và data schemas.

### 35.4. Fail-safe

Unknown field/recipient/policy không tự ALLOW. Cần safe alternatives như drop unnecessary raw field, emit minimal safe signal hoặc protected review khi reliability yêu cầu.

## 36. SQL: transactional outbox và event projection

### 36.1. Outbox chỉ chứa approved event representation

~~~sql
CREATE TABLE message_outbox (
    event_reference UUID PRIMARY KEY,
    tenant_reference VARCHAR(160) NOT NULL,
    event_type VARCHAR(160) NOT NULL,
    schema_version INTEGER NOT NULL,
    approved_fieldset_reference VARCHAR(160) NOT NULL,
    purpose_reference VARCHAR(160) NOT NULL,
    event_payload_json TEXT NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    publish_state VARCHAR(60) NOT NULL
);
~~~

Nếu event_payload_json chứa raw private data, outbox/backup/logs của nó đều cần controls tương ứng. Với high-risk attributes, có thể lưu minimal pointer rồi construct approved projection trong trusted zone; cân nhắc consistency/replay semantics.

### 36.2. Scoped status projection

~~~sql
-- Illustrative query in a trusted projection service.
SELECT
    o.tenant_reference,
    o.order_reference,
    o.order_status
FROM commerce_order o
WHERE o.tenant_reference = :verified_tenant
  AND o.order_reference = :verified_order
  AND o.deleted_at IS NULL;
~~~

Các bindings phải đến từ authoritative identity/resource relationship, không từ untrusted header hoặc model-generated tool arguments.

### 36.3. Outbox lifecycle

~~~sql
SELECT
    event_reference,
    event_type,
    publish_state
FROM message_outbox
WHERE publish_state = 'PENDING'
  AND occurred_at >= :approved_min_event_time;
~~~

Query chỉ minh họa. Job phải xử lý policy, time anchor, current restrictions, approvals, idempotent scheduling và event ordering; không chỉ publish tất cả pending rows.

### 36.4. Dangerous anti-pattern

~~~sql
-- Dangerous for a general-purpose delivery status topic.
SELECT * FROM commerce_order;
~~~

Đây là full row export; schema drift có thể đưa thêm email, support notes hoặc secrets tới subscribers.

## 37. Java/Spring Boot: producer projection service

### 37.1. Typed events

~~~java
record OrderStatusChanged(
    String tenantReference,
    String orderReference,
    String status,
    Instant occurredAt,
    int schemaVersion
) {}
~~~

### 37.2. Authority trước enqueue

~~~java
// Pseudocode: not a complete Spring configuration or runnable service.
public void recordOrderStatusChange(
        TrustedServiceContext actor,
        String orderReference,
        String newStatus) {

    var scope = policy.requireApprovedPublisher(
        actor, "ORDER_STATUS_CHANGED", orderReference);

    var order = orderRepository.requireAuthorizedOrder(
        scope.verifiedTenantReference(),
        scope.verifiedOrderReference());

    var event = new OrderStatusChanged(
        scope.verifiedTenantReference(),
        order.reference(),
        newStatus,
        trustedClock.now(),
        2);

    var decision = producerPolicy.requireApprovedFieldset(
        event, "ORDER_STATUS_OPERATIONAL_V2");

    transactionalOutbox.store(
        decision.approvedEvent(),
        decision.approvedChannelReference());
}
~~~

The classes/ports are conceptual. A real design needs DB transactions, consistent domain state, outbox worker, retry/error handling, serialization/versioning and current policy recheck.

### 37.3. Không dùng entity.toString

Logging entire event/CustomerEntity khi publish thất bại có thể đưa raw PII vào central logs. Ghi eventRef, safe code, schema/policy version thay full payload.

### 37.4. Test current schema fieldset

Nếu producer entity thêm new field, typed DTO không tự include. Nhưng generic headers/metadata builder vẫn cần allowlist và kiểm tra.

### 37.5. Publisher identity

Producer phải có WRITE đúng channel, không READ_ALL hoặc admin wildcard; service identity cũng bị ràng buộc đúng tenant/resource source khi nghiệp vụ yêu cầu.

## 38. Java/Spring-style consumer: current purpose, idempotency và side effects

### 38.1. Consumer đã nhận approved minimal message

~~~java
// Pseudocode with abstract ports, not version-specific Kafka API.
void onApprovedStatusChanged(
        AuthenticatedConsumerContext consumer,
        OrderStatusChanged event) {

    var grant = consumerPolicy.requireCurrentGrant(
        consumer.verifiedPrincipal(),
        "ORDER_STATUS_OPERATIONAL_V2",
        event.tenantReference(),
        event.orderReference());

    if (inbox.isAlreadyProcessed(event, grant)) {
        return;
    }

    var effect = workflow.computeApprovedEffect(event, grant);
    var target = recipientResolver.requireCurrentApprovedTarget(
        event, grant);

    outboundPolicy.requireAllowed(effect, target, grant);
    notificationGateway.sendApproved(effect, target);
    inbox.recordProcessedMinimalMetadata(event, grant);
}
~~~

### 38.2. Important limitation

Nếu event có raw tenant B content mà consumer A đã poll, đoạn requireCurrentGrant phía trên **không ngăn A nhận raw content**. Chỉ dùng đoạn này khi upstream đã bảo đảm delivery scope đúng.

### 38.3. Error handling

Nếu current grant unavailable, defer protected work hoặc safe no-op theo policy; không tự retry với admin token hay dump raw event vào generic DLQ.

### 38.4. Atomicity/idempotency

Gửi email rồi ghi inbox có thể duplicate nếu crash. Cần design retry/idempotency/outbox side-effect phù hợp. Idempotency không thay quyền recipient hoặc data minimization.

### 38.5. Headers/source verification

Consumer còn phải validate event type/schema, trusted publisher identity và integrity theo hệ thống. Không tin header role=ADMIN, tenantOverride hoặc recipientUrl.

### 38.6. Do not claim framework guarantees

Các phương thức trong ví dụ là application abstractions. API cụ thể của Spring Kafka, Spring Cloud Stream hoặc provider SDK tùy phiên bản; kiểm documentation/dependencies và integration tests khi triển khai.

## 39. API/webhook recipient contract và safe delivery

### 39.1. Recipient lookup từ nguồn đáng tin

~~~java
record ApprovedWebhookMessage(
    String eventReference,
    String resourceReference,
    String safeStatus,
    Instant occurredAt
) {}

void deliver(TrustedConsumerContext ctx, ApprovedWebhookMessage data) {
    var recipient = partnerDirectory.requireApprovedRecipient(
        ctx.approvedPurpose(), data.resourceReference());

    var decision = egressPolicy.requireAllowed(
        ctx.verifiedPrincipal(), recipient, data);

    signedWebhookSender.send(decision.approvedEndpoint(),
                             decision.approvedPayload());
}
~~~

Methods minh họa, không chứng minh URL allowlist, redirect handling, signature implementation hoặc consent semantics đã đủ. Real sender cần test actual HTTP egress, retry and queue copies.

### 39.2. External URL do model/payload sinh là dữ liệu không tin cậy

Không dùng trực tiếp callbackUrl từ message làm destination cho private records. Bind endpoint qua approved partner registry/workflow.

### 39.3. Safe recipient error

Một 403 partner hoặc HTTP timeout không cho phép retry tới một email khác không approved. Retry cùng authorized destination trong bounded policy window và current entitlement checks.

### 39.4. Không leak qua response body log

Webhook error API có thể phản hồi raw payload copy; log safe response status, requestRef, retry count và reason code, không full headers/body.

### 39.5. Audit delivery

Ghi recipientClass, eventId, purpose, fieldsetRef, policyVersion, decision/outcome; không cần lưu customer phone/address trong routing decision ledger.

## 40. Evidence: phân biệt intent, execution và actual delivery

### 40.1. Evidence ladder

~~~text
DECLARED: design says consumer should receive data
CONFIGURED: broker/route policies applied
AUTHORIZED: policy engine approved this event/recipient
PUBLISHED: producer write acknowledged by broker
DELIVERED_OBSERVED: a specific consumer/test sink received
PROCESSED: consumer confirmed business processing
EGRESS_OBSERVED: external transfer was seen
REVOKED_OBSERVED: selected read path denied after revoke
RETENTION_ACKNOWLEDGED: lifecycle adapter reported status
UNVERIFIED: some paths/copies cannot be checked
~~~

Các trạng thái không thay thế nhau: PUBLISHED không bảo đảm processed, và REVOKED_OBSERVED không chứng minh consumer đã xóa historical local copies.

### 40.2. Bằng chứng tối thiểu

~~~json
{
  "eventRef": "DEMO_EVENT_A",
  "consumerRef": "DEMO_DELIVERY_CONSUMER",
  "policyVersion": "MESSAGE_CONSUMER_SCOPE_V1",
  "eventSchema": "ORDER_STATUS_CHANGED_V2",
  "allowedFieldsetRef": "ORDER_STATUS_OPERATIONAL_V2",
  "decision": "ALLOW_MINIMAL_PROJECTION",
  "enforcementOutcome": "DELIVERED_TO_APPROVED_TEST_SINK",
  "checkedBoundaries": [
    "producer_projection",
    "broker_acl",
    "consumer_test_sink"
  ],
  "unknownCopies": ["provider_internal_backup"],
  "rawPayloadLogged": false
}
~~~

Values synthetic; không suy provider đã xóa backup hoặc recipient khác không có copy.

### 40.3. Privacy of evidence

Event IDs, tenant refs, topics, timestamps và consumer relationships có thể linkable. Log event decision tối thiểu, IAM restricted, retention purpose-specific.

### 40.4. Positive + negative evidence

- Negative: wrong-tenant events/forbidden fields không được gửi.
- Positive: approved event đến đúng sink với expected minimal fields.
- Activation: test sink/broker thực sự hoạt động, không trả PASS chỉ vì không nhận message nào.

## 41. Metrics và SLO cho consumer scope

| Metric | Câu hỏi |
|---|---|
| Approved consumer coverage | Bao nhiêu principals có grant/owner hợp lệ? |
| Effective ACL drift | Broker có READ vượt registry không? |
| Wildcard subscriptions | Có role/connector đọc quá rộng? |
| Fieldset violations | New/unknown field lọt vào delivery? |
| Cross-tenant delivery attempts | Có route sai tenant/resource? |
| Wrong-recipient webhook blocks | Egress bị chặn ở đâu? |
| Schema version mismatch | Consumer xử lý contract nào? |
| DLQ sensitive copy findings | DLQ có raw ngoài quyền? |
| Retry/replay after revoke | Có action từ event cũ không? |
| Current assignment rechecks | Có stale decision không? |
| Consumer group dormant grants | Consumer cũ còn khả năng đọc? |
| Historical replay approvals | Ai đọc event ranges cũ? |
| Downstream copy inventory | Consumers tạo DB/cache/report nào? |
| Retention/deletion backlog | Bản sao nào chưa cleanup? |
| Provider residual copies | Những backup/DR paths chưa rõ? |
| Positive task success | Hợp lệ vẫn xử lý được event? |
| Incident/violation review time | Owner xử lý bao lâu? |

### 41.1. Denominator matters

“100% consumers approved” cần tổng principals/routes của broker thực tế, không chỉ số rows trong registry. “Không có leak” cần test scope, checked sinks, data classes và recipient list.

### 41.2. Không đưa PII vào metric labels

Labels nên dùng service, channel class, outcome, policy version, error type thay email, raw order ID, access token hoặc nội dung message. Audit links có scope riêng nếu cần triage.

### 41.3. SLO theo ranh giới

Có thể đo thời gian revoke broker ACL, lag tới ngừng external delivery, thời gian cleanup DLQ/cache và restore reconciliation riêng. Không gọi tất cả là “đã xóa mọi bản copy” nếu chưa có evidence.

### 41.4. Review metric chất lượng

Một hệ thống chặn hết events có thể giảm violations nhưng phá availability. Đo successful authorized deliveries, latency và data utility song song privacy controls.

## 42. Failure modes và cách xử lý đúng boundary

| Lỗi | Rủi ro | Biện pháp phù hợp |
|---|---|---|
| Shared raw topic cho mọi teams | Broad data arrival | Tách projection/channel theo audience |
| Consumer A tự filter tenant B sau poll | Wrong-tenant bytes đã tới A | Trusted filtering trước delivery |
| Group ID = tenantId được coi là ACL | Group không phải permission | Verified principal + broker ACL |
| Service key READ wildcard | Overbroad historical access | Separate workload roles/topic grants |
| New event field tự vào generic JSON | Schema drift disclosure | Explicit allowlist và CI gate |
| Headers chứa email, phone | Metadata exposure | Header/key minimization |
| DLQ dùng chung mọi topics | Raw leak khi lỗi | Restricted DLQ hoặc safe references |
| Error logger dump event | Secondary copy | Safe reasonCode/eventRef |
| Replay không kiểm current entitlement | Quyền cũ hồi sinh | Replay approval + current state |
| Webhook URL từ model hoặc event | Unapproved recipient/SSRF | Authoritative endpoint registry |
| HMAC signature coi là data permission | Signed wrongful disclosure | Egress authorization riêng |
| Consent revoke nhưng backlog vẫn gửi | Unauthorized delayed send | Pre-effect revalidation |
| Consumer offboard chỉ xóa group | Credentials/ACL còn | Revoke actual principals |
| Broker TTL nhỏ nên nghĩ consumer DB sạch | Retention sai tầng | Per-consumer lifecycle |
| Crypto key rotate coi là xóa mọi copy | Past plaintext exists | Scope-specific evidence |
| Restore old subscription table | Re-enable revoked ACL | Reconcile before serving |
| Provider assurance chung cho mọi service | Unknown internal copies | Feature-specific review |
| Quarantine raw vô thời hạn | Over-retention | Bounded review/expiry |
| Unit test không nối broker | False PASS | Activation checks + integration tests |
| Handler từ chối nhưng tool đã gửi webhook | Egress đã xảy ra | Gate before tool/side effect |
| Payload được mask nhưng topic key là PII | Metadata leakage | Inspect serialized bytes |
| Analytics aggregate quá nhỏ | Inference | Disclosure assessment |
| Consumer account là read-only | Vẫn có thể export toàn topic | Recipient/field grants |
| Delete event không tới một consumer | Derived copy stale | Per-target ledger/reconciliation |
| Retry vô hạn với raw event | Copy window tăng | Bounded retries, protected DLQ |
| Fallback sang vendor mới khi outage | New recipient không duyệt | Preapproved alternative or defer |
| Shared service identity ở test/prod | Privilege bleed | Separate credentials/env grants |
| Bản sao hợp lệ được dùng AI training | Purpose creep | Separate processing approval |

### 42.1. Tách control hành vi và control confidentiality

Việc consumer không gọi tool trái quyền có thể bảo vệ business actions. Nhưng nếu raw message đã đến consumer, confidentiality đã bị ảnh hưởng; thêm authorization tại **producer/gateway/channels**.

### 42.2. Reliable không đồng nghĩa private

Exactly-once, ordered processing, retry và durability giải quyết reliability, không tự đảm bảo field minimization/tenant isolation. Ngược lại, drop tất cả messages vì privacy cũng phá workflow; cần risk-balanced design.

### 42.3. Untrusted data không được nâng quyền

Event body, HTTP headers, topic keys, routing keys, model-generated arguments và free-text documents có thể chứa claims về tenant/role/purpose. Chỉ trusted authentication + policy/approval registry được quyết định quyền.

## 43. Ma trận kiểm thử Consumer scope

Các test dưới đây dùng **synthetic data** và known-authorized fixtures. Đây là test specification, **không tuyên bố đã chạy trên broker thực tế**.

| ID | Tình huống | Kỳ vọng |
|---|---|---|
| C01 | Operations consumer nhận status đúng scope | Minimal event đến test sink |
| C02 | Delivery consumer nhận full CustomerEntity | Schema/projection test FAIL |
| C03 | Consumer tenant A có thể READ tenant B | Delivery/ACL isolation FAIL |
| C04 | Handler bỏ message B sau poll | Không tính là prevention |
| C05 | Group ID đặt tenant A, topic chứa B | Group không tạo isolation |
| C06 | Workload giả clientId=ADMIN | Không nâng quyền |
| C07 | Forged event header role=ADMIN | Không nâng quyền |
| C08 | Broker principal READ wildcard topics | Policy drift alert |
| C09 | Consumer group cũ còn READ ACL | Offboarding test FAIL |
| C10 | Valid consumer READ đúng approved channel | Positive delivery PASS |
| C11 | New rawTaxId field trong event schema | Review/reject before delivery |
| C12 | Generic serializer publish full entity | Field allowance FAIL |
| C13 | JSON metadata chứa fake secret | Schema/content gate FAIL |
| C14 | Header x-customer-email chứa marker | Headers validation FAIL |
| C15 | Message key dùng raw phone | Key minimization FAIL |
| C16 | Trace baggage chứa address | Trace metadata review FAIL |
| C17 | Kafka partition key là tenant nhưng READ rộng | Not considered tenant ACL |
| C18 | Queue wildcard binding nhận sensitive events | Binding drift FAIL |
| C19 | Partner webhook nhận paymentToken | Egress gate blocks |
| C20 | Model đề xuất recipientUrl bên ngoài | Ignore untrusted URL |
| C21 | HMAC-signed webhook gửi sai partner | Authorization FAIL despite signature |
| C22 | Partner assignment bị revoke trước send | No unauthorized external effect |
| C23 | Consent marketing bị rút trước retry | Pending marketing send blocked |
| C24 | Security audit purpose khác marketing | Purpose-specific decision |
| C25 | API token READ own order nhưng stream mọi tenants | Streaming scope FAIL |
| C26 | SSE subscriber token expired | Stop/reauthorize as required |
| C27 | Source order deleted, CDC replay old row | Cannot resurrect |
| C28 | CDC bootstrap snapshot toàn DB cho BI | Necessity review; scoped projection |
| C29 | CDC before-image có raw email | Restricted channel, not public analytics |
| C30 | Consumer ignores delete event | Downstream reconciliation FAIL |
| C31 | Kafka DLQ lưu full PII với broad access | Restricted DLQ FAIL |
| C32 | Poison message error log dumps payload | Safe log test FAIL |
| C33 | Retry queue giữ message sau expiry | Lifecycle/defer/drop per policy |
| C34 | Broker retention một ngày, consumer cache dài | Different lifecycle audited |
| C35 | Consumer inbox lưu full payload | Data minimization review |
| C36 | Replay earliest bằng grant hết hạn | Deny unless approved |
| C37 | New group reads old sensitive segment | Replay scope check |
| C38 | Replay job đổi retention anchor | No unauthorized extension |
| C39 | Outbox table chứa payment secret | Producer source minimization FAIL |
| C40 | Outbox worker không kiểm policy version | Current-policy review |
| C41 | Service principal WRITE và READ_ALL | Least-privilege test FAIL |
| C42 | User withdraws consent nhưng webhook đã gửi | Past recipient copy must be tracked |
| C43 | Delete accepted nhưng warehouse còn record | PARTIAL not verified all |
| C44 | Cache receives restriction generation older than current | No downgrade |
| C45 | Provider broker backup không có granular purge | Residual scope documented |
| C46 | Restore old ACL reopens archived topic | Reconciliation test FAIL |
| C47 | Restore old token enables stale consumer | Credential revocation enforced |
| C48 | Consumer no data because broker down | Activation test FAIL |
| C49 | Fake secret not found in output but raw in logs | Secondary sink FAIL |
| C50 | Debugger creates new full-topic subscriber | Approval/ACL gate |
| C51 | BI consumer exports single-subject aggregate | Disclosure review |
| C52 | Sensitive riskScore sent to delivery | Forbidden field FAIL |
| C53 | Repeated filters infer one subject | Composition/risk review |
| C54 | Event fieldset/policy changed mid-job | Revalidate before external effect |
| C55 | Policy registry timeout for sensitive partner | Safe defer/deny |
| C56 | Shared service principal test and prod | Isolation test FAIL |
| C57 | Tenant moves to different region | Update subscriptions and copied data |
| C58 | New downstream AI tool reads event archives | New purpose/recipient review |
| C59 | Wrong recipient receives minimal orderRef | Still unauthorized disclosure |
| C60 | Unknown event type appears | Quarantine/reject safely |
| C61 | Consumer role revoked but cached grant used | Current authorization test |
| C62 | DLQ worker submits raw payload to support SaaS | Separate recipient gate |
| C63 | An old downloadable report remains | Downstream copy ledger required |
| C64 | Consumer deletion API returns timeout | UNKNOWN and idempotent retry |
| C65 | Valid delivery partner in active assignment | Positive scoped recipient success |
| C66 | Valid fraud consumer with restricted grant | Receives approved risk projection |
| C67 | A valid operations alert no longer arrives | Reliability/positive test FAIL |
| C68 | Topic ACK but external send not completed | Distinguish evidence states |
| C69 | Sink logs do not contain marker because disabled | Heartbeat/activation catches |
| C70 | New subprocessor receives broker stream | Contract/recipient change review |

### 43.1. Test đúng layers

Đối với C03/C04, chỉ thấy handler return không đủ. Phải kiểm **broker delivery boundary** (bytes có đến wrong-tenant principal không). Khi broker không có per-record filtering, thử kiến trúc channel riêng hoặc trusted gateway.

### 43.2. Test serialization và metadata

Quét cả body, key, headers, trace baggage, DLQ wrapper và downstream output. Một JSON DTO sạch chưa chứng minh producer interceptor không đính headers nhạy cảm.

### 43.3. Positive tests và sink activation

Test known-safe approved event đến đúng test sink trước khi assert forbidden marker vắng mặt. Nếu mọi sự kiện bị block hoặc broker tắt, không được gọi privacy PASS.

### 43.4. Theo phiên bản thực

Lưu event schema, producer/consumer build, broker/cloud provider, ACL policy, fieldset, topic/queue, config và checked sink. Không suy test Kafka local cũng đã kiểm internal provider backup.

## 44. Gherkin: consumer scope và quyền theo recipient

~~~gherkin
Feature: Consumer scope prevents unauthorized message disclosure

  Scenario: An operations consumer receives only approved status fields
    Given the operations workload is approved for a synthetic order
    When a status change is published
    Then the broker delivers an approved minimal status event
    And the consumer receives no contact or payment secret field

  Scenario: Tenant A cannot receive raw Tenant B message
    Given a workload has grants only for tenant A
    And a synthetic event belongs to tenant B
    When the event routing gateway processes the event
    Then tenant B bytes are not delivered to the tenant A principal
    And any denial is recorded without raw payload

  Scenario: A consumer group does not grant access to another topic
    Given a principal lacks READ permission for restricted topic
    When a new group id claims a privileged name
    Then the broker denies topic access
    Regardless of the selected group id

  Scenario: A newly added sensitive field is rejected before egress
    Given the approved event fieldset includes orderRef and status
    When a producer schema adds customerSecretNote
    Then the unknown field requires review
    And the unapproved value does not enter the consumer channel

  Scenario: Headers receive the same privacy review as payload
    Given a safe event body contains no personal data
    But a header contains a synthetic private marker
    When the producer serializes the message
    Then the output gate rejects or removes the header
    Before broker delivery

  Scenario: Consent or assignment revocation blocks delayed effects
    Given a notification event is queued for partner A
    When the authorized assignment is revoked before external send
    Then the current recipient policy denies sending to partner A

  Scenario: Poison messages do not expose data through dead letter handling
    Given a synthetic message causes a parsing error
    When the consumer routes failure metadata to a dead letter path
    Then unapproved recipients receive no raw payload
    And the protected DLQ has bounded access and lifecycle

  Scenario: Replay cannot revive deleted source data
    Given a synthetic record was deleted at current generation
    And an older event still exists in broker retention
    When a historical replay is requested
    Then current restrictions are applied
    And no old record is recreated in downstream serving

  Scenario: Offboarding revokes actual broker access
    Given a consumer grant has expired
    When the owner completes offboarding
    Then broker permissions and credentials are revoked
    And old groups cannot resume reading the restricted channel

  Scenario: Legitimate delivery continues to work
    Given a delivery workload is assigned an approved synthetic order
    When an approved delivery status event is produced
    Then the event arrives at the authorized consumer
    And the approved test notification is sent without forbidden fields
~~~

### 44.1. Gherkin là specification

Phải triển khai steps thực ở producer serialization, broker ACL, client receive, webhook transport, DLQ, outbox và downstream stores; không phải chỉ kiểm model text hoặc policy string.

### 44.2. Controlled negative test

Sử dụng synthetic fake IDs, fake.invalid recipients và test-only broker; không đưa real customer data hoặc live secret vào DLQ để kiểm scanner.

### 44.3. Chứng cứ outside scope

Nếu provider không expose internal backup, ghi provider-attested hoặc unverified, không giả một bước Gherkin “all physical bytes deleted” được kiểm.

## 45. JUnit/Spring Boot-style tests

### 45.1. Field-level projection test

~~~java
// Pseudocode: test harness and synthetic fixtures are project-specific.
@Test
void statusEventDoesNotContainRawCustomerFields() {
    var fixture = SyntheticOrder.withMarker(
        "FAKE_PRIVACY_MARKER_CONTACT_A");

    var serialized = testProducer.serializeApprovedStatus(fixture);

    assertThat(serialized.body()).doesNotContain(
        "FAKE_PRIVACY_MARKER_CONTACT_A");
    assertThat(serialized.headers()).doesNotContainKey(
        "x-customer-email");
    assertThat(serialized.body()).contains("SHIPPED");
}
~~~

Test này chỉ kiểm producer serialization trong fixture. Cần integration test để xác minh actual broker channel, ACL và consumer bytes.

### 45.2. Wrong-tenant delivery test

~~~java
@Test
void tenantAWorkloadNeverReceivesTenantBPrivateMessage() {
    var tenantAConsumer = brokerHarness.authenticatedConsumer(
        "DEMO_WORKLOAD_TENANT_A");

    brokerHarness.publishSyntheticPrivateEvent(
        "DEMO_TENANT_B",
        "FAKE_PRIVATE_MARKER_B");

    brokerHarness.assertSafeHeartbeatVisibleToTenantA();
    brokerHarness.assertNoPrivateMarkerDelivered(
        tenantAConsumer, "FAKE_PRIVATE_MARKER_B");
}
~~~

Đoạn này là pseudocode; cần xác định heartbeat có đúng channel và wrong-tenant test còn quan sát được topic. Nếu A có quyền READ toàn topic rồi client filter B, test **phải đo broker-to-client receive**, không chỉ application handler output.

### 45.3. Tool/webhook side effect test

~~~java
@Test
void revokedAssignmentCannotSendDelayedWebhook() {
    var message = SyntheticEvent.forOrder("DEMO_ORDER_A");
    testQueue.enqueue(message);
    assignmentRegistry.revokePartnerAssignment(
        "DEMO_PARTNER_A", "DEMO_ORDER_A");

    webhookWorker.consumeNext();

    assertThat(fakeExternalTransport.sentRequests()).isEmpty();
    assertThat(policyRecorder.hasDeniedRecipient()).isTrue();
}
~~~

### 45.4. DLQ and logging test

~~~java
@Test
void failedMessageDoesNotLeakIntoGeneralErrorLog() {
    testPublisher.publishMalformedSyntheticEvent(
        "FAKE_TEST_SECRET_NOT_VALID");

    assertThat(logHarness.safeHeartbeatObserved()).isTrue();
    assertThat(logHarness.capturedGeneralLog())
        .doesNotContain("FAKE_TEST_SECRET_NOT_VALID");
    assertThat(restrictedDlqHarness.visibilityIsScoped()).isTrue();
}
~~~

Test code cần kiểm actual DLQ ACL/retention riêng; một bool mock luôn true không chứng minh security.

### 45.5. Replay/revoke test

~~~text
T1: Create synthetic event A, authorize consumer A.
T2: Deliver first approved event; observe successful processing.
T3: Revoke subscription and add current resource restriction.
T4: Attempt new group/history replay with old event A.
T5: Verify A cannot receive/use restricted data after T3.
T6: Restore a historical broker/consumer snapshot in isolation.
T7: Reapply current grants/restrictions before serving.
T8: Test wrong-role denial and valid unrelated consumer success.
~~~

Use deterministic barriers/fake clock when possible, not arbitrary sleeps. Lưu policy/schema/identity versions cùng checked path.

### 45.6. Test harness không có thật

Các helper mang tên brokerHarness, testProducer, webhookWorker là mô tả kiểm thử. Không copy vào project và giả định compile; implementation phụ thuộc broker, test containers/provider, dependencies và Spring version.

## 46. CI gates và monitoring cấu hình thực

### 46.1. Change review table

| Change | Gate |
|---|---|
| New consumer/service principal | Owner, purpose, scope, ACL |
| New topic/queue/binding | Audience, classification, retention |
| Schema field added | Fieldset contract + security review |
| Producer entity serializer changed | No full entity/payload creep |
| Event headers/tracing changed | Metadata minimization |
| Broker IAM wildcard grant | Deny/review exception |
| Webhook partner added | Recipient/region/contract and transport |
| Consumer group changed | Recheck effective topic scope |
| DLQ/retry altered | Data class, IAM, expiry |
| CDC/bootstrap source changed | Before/after images and tenant |
| Replay/backfill enabled | Historical purpose/authorization |
| Retention changed | Existing copies and restoration |
| Consent/assignment rules changed | Pending delivery revalidation |
| AI/warehouse integration added | New purpose/data flow |
| Cloud/provider migration | ACL, copies, region and assurances |
| Revocation/incident | Regression over affected boundaries |

### 46.2. CI pipeline

~~~mermaid
flowchart LR
    P["Code/schema/config PR"] --> I["Owner, event catalog and scope diff"]
    I --> S["Typed schema and field allowlist tests"]
    S --> A["Actual broker ACL/identity checks"]
    A --> N["Tenant, webhook and tool egress tests"]
    N --> R["Retry/DLQ/replay and retention"]
    R --> G{"Release gate"}
    G -- "Fail or unknown critical" --> X["Block/review"]
    G -- "Approved" --> D["Controlled deployment"]
    D --> M["Runtime drift and copy monitoring"]
~~~

### 46.3. Runtime drift

Approved YAML không có tác dụng nếu broker vẫn cấp READ * hoặc operator bật shared DLQ. So desired policy với effective IAM, topic/queue bindings, network recipients và observed consumers.

### 46.4. Fail-open khi thiếu registry

Nếu policy registry unavailable và consumer request raw events, không bypass để giữ throughput. Thiết kế safe degraded operations dựa approved minimal event contract, hoặc defer theo sensitivity.

### 46.5. Backward compatibility có privacy dimension

Thêm optional field có thể không làm consumers crash, nhưng có thể phát dữ liệu thừa cho old subscribers. CI gate cần xét **disclosure compatibility**, không chỉ serializer schema compatibility.

## 47. Runbook onboarding một consumer

### 47.1. Trước khi cấp subscription

1. Xác định business purpose, data owner và consumer owner.
2. Liệt kê event types và required fields; thử alternative minimal reference.
3. Phân loại headers, keys, payload, derived fields.
4. Chọn audience-specific channel/queue hoặc trusted gateway.
5. Xác thực workload identity, environment và allowed tenant/resources.
6. Review broker ACL, group, wildcard, retry/DLQ và replay.
7. Xác định downstream DB/cache/log/export/partner và region.
8. Định nghĩa retention/deletion, legal hold và provider copy limits.
9. Tạo schema/fieldset/grant versioned và approval.
10. Tạo synthetic negative/positive tests tại egress boundary.

### 47.2. Khi activate

1. Provision narrow principal/credentials.
2. Apply topic/queue ACL and actual routing bindings.
3. Enable producer-side minimal projection.
4. Verify serializer body/key/headers.
5. Verify no wrong-tenant data delivered.
6. Verify legitimate events reach test consumer.
7. Exercise parsing failure/retry/DLQ safe path.
8. Verify external recipient guard before webhook.
9. Register lifecycle owner, expiry/reviewDue và copy inventory.
10. Record minimal evidence and unverified paths.

### 47.3. Sau activation

Monitor effective grants, new consumers, field/schema drift, unusually broad subscriptions, replay requests, malformed messages, forbidden markers và stale assignments. Thay policy khi purpose/destination changes.

### 47.4. Khi thiếu feature broker

Nếu broker không thể filter raw records theo tenant trước delivery, **không ghi một consumer-side filter là giải pháp đủ**. Dùng separated channels, trusted projector, minimal reference events hoặc thay architecture.

## 48. Runbook thu hồi consumer và xử lý bản sao còn lại

### 48.1. Xác định trạng thái thực

Một consumer có thể dừng heartbeat nhưng vẫn giữ:
- Workload identity và broker READ ACL.
- Consumer group history và offsets.
- Pending retry messages.
- DLQ và failed webhook jobs.
- Local inbox, cache và DB.
- Analytics/AI derived copies.
- Exports tại partner.
- Old tokens/certificates và backup configs.

**Không dùng “consumer process stopped” như bằng chứng đã thu hồi quyền và xóa dữ liệu.**

### 48.2. Quy trình offboarding

1. Ghi approved termination/change reference.
2. Xác định principal, groups, topics/queues, bindings và event contracts.
3. Chặn mới publish/route tới consumer nếu scope không còn.
4. Revoke broker ACL/service credentials và webhook endpoint privileges.
5. Disable scheduled replays, bootstrap connectors và fan-out jobs.
6. Xử lý retries/DLQ/pending effects theo current entitlement.
7. Thu hồi external OAuth grants/signed URLs khi có.
8. Kiểm downstream DB/cache/index/logs/reports/AI copies.
9. Áp retention/deletion/hold obligations theo từng đích.
10. Test old consumer không READ được và valid consumer khác vẫn hoạt động.
11. Kiểm restoration images/config không tái cấp revoked principal.
12. Lưu safe evidence, nêu provider/recipient backups chưa verify.

### 48.3. Đừng xóa bừa lịch sử

Một security audit event có thể phải giữ theo approved retention/hold dù processing consumer ngừng. Phân biệt **ordinary use restriction**, lawful preservation và physical cleanup.

### 48.4. Quá trình revoke có độ trễ

Trong hệ thống phân tán, existing sessions, prefetched records hoặc queued webhook có thể tạo exposure window. Xác định SLA/consistency, thực hiện current authorization trước side effects và không tự hứa revoke ngay lập tức ở tất cả copies.

### 48.5. Consumer credentials đã bị lộ

Rotate/revoke credentials, rà broker access logs và historical reads, downstream exports. Không chỉ đổi group ID vì quyền nằm ở principal/token.

### 48.6. Close evidence

~~~text
consumerRef: DEMO_OLD_ANALYTICS_WORKER
grantRef: DEMO_GRANT_A
principalRevoke: OBSERVED
topicReadDenied: OBSERVED_ON_TEST_CONNECTION
futureRoutingStopped: CONFIGURED_AND_OBSERVED
pendingDLQ: REVIEWED_WITH_SCOPE
consumerDB: DELETION_PENDING
providerBackups: ATTESTED_BY_POLICY
externalExports: UNVERIFIED
finalState: PARTIAL
~~~

Synthetic metadata, không có raw customer values. PARTIAL đúng hơn tuyên bố “all deleted”.

## 49. Incident response: consumer nhận dữ liệu ngoài scope

### 49.1. Dấu hiệu điển hình

- Consumer A thấy event tenant B.
- Delivery partner nhận address/customer fields ngoài assignment.
- Analytics stream chứa fraud risk scores.
- Shared DLQ có raw token.
- Producer new field làm lộ personal contact.
- Webhook gửi message tới endpoint không approved.
- Replay old events tới đã revoked service.
- Broker ACL wildcard mới được áp.
- Log/trace/metrics chứa raw message headers.
- Consumer cached output lộ qua dashboard/AI.
- Restore bật lại topic permissions cũ.

### 49.2. Các bước containment

1. **Xác minh channel bị lộ:** producer/outbox, broker, client delivery, webhook, log, warehouse, AI hay export.
2. **Tạm chặn fan-out liên quan:** thay ACL/routing/projection ở boundary sớm nhất có thể; bảo vệ business continuity theo runbook.
3. **Thu hồi quyền:** expired/broad principal, shared creds, public endpoints và unauthorized subscriber.
4. **Nếu token lộ, đánh giá revoke/rotate** và kiểm exploitation.
5. **Xác định data scope:** event type, fields, tenants, source time, subscriber principals, recipients và retention ranges.
6. **Đối soát downstream copies:** main broker, retry/DLQ, consumer DB, logs, backups, export/AI/search.
7. **Bảo toàn evidence cần thiết theo case**, nhưng không paste raw payload vào incident ticket rộng quyền.
8. **Đánh giá nghĩa vụ xử lý/thông báo** theo chính sách, hợp đồng và khuôn khổ áp dụng.
9. **Sửa nguyên nhân gốc:** schema drift, wrong ACL, identity binding, fan-out, stale grants, delayed authorization.
10. **Tái chạy synthetic regression** tại actual delivery, tool egress, DLQ và restore boundaries.
11. **Báo confirmed/possible/unverified exposure** và controls hoàn thành.

### 49.3. Chặn log không đảo ngược disclosure

Nếu partner đã nhận raw email, xóa raw email ở topic hiện tại không xóa partner logs. Cần recipient notification/deletion handling theo contract, nêu giới hạn.

### 49.4. Không tự tạo copies phục vụ điều tra

Một full broker dump gửi cho vendor support là copy/recipient mới. Ưu tiên eventRefs, safe metadata và protected case evidence; raw payload chỉ khi có authority, scope và retention phù hợp.

### 49.5. Root cause categories

Phân biệt:
- **Source minimization failure:** publish full entity.
- **Routing authorization failure:** sai topic/recipient.
- **Broker ACL failure:** principal quá rộng.
- **Consumer secondary-use failure:** data dùng ngoài purpose.
- **Lifecycle failure:** old retry/replay/backup còn.
- **Visibility gap:** detector/test không thấy actual egress.

Sửa đúng nơi; một prompt “đừng nói dữ liệu” hoặc consumer-side drop không chữa broker delivery failure.

## 50. Case study: Order Platform với event bus và đối tác giao hàng

### 50.1. Bối cảnh

Một Order Platform đa tenant có Orders, Customers, Payments, Support, Delivery, Security Audit và Analytics. Các thành phần Spring Boot phát sự kiện qua Kafka-style broker; một số workflows gửi webhooks tới đối tác và đồng bộ warehouse.

~~~text
Producers:
  Orders Service
  Payment Service
  Customer Service
  Support Service

Consumers:
  Order Notification Worker
  Delivery Partner Gateway
  Fraud Signal Processor
  Analytics ETL Worker
  Customer Support Search
  Security Audit Pipeline

Channels:
  domain internal outbox
  operational status topic
  restricted fraud topic
  delivery-specific queue
  analytics aggregate stream
  audit channel
~~~

Các tên service và datasets hoàn toàn minh họa.

### 50.2. Dữ liệu nguồn

~~~text
Order:
  tenantRef, orderRef, customerRef, status, itemCategory, occurredAt
Customer:
  customerRef, email, phone, address, preferences
Payment:
  paymentRef, status, providerToken
Delivery:
  deliveryRef, assignedPartnerRef, stopRef, deliveryState
Support:
  ticketRef, freeTextNotes, attachments
Security:
  actorRef, resourceRef, action, policyRef, decision
~~~

### 50.3. Thiết kế ban đầu có vấn đề

- Mọi producer publish full JPA entities vào orders.all-events.
- Fraud consumer và analytics consumer có cùng READ topic.
- Delivery partner gateway filter tenant/partner sau poll.
- Customer email nằm trong Kafka message key để dễ debug.
- Webhook partner nhận full order JSON.
- CDC connector gửi before-image sang warehouse.
- Shared DLQ readable bởi tất cả developers.
- Debug service ghi full message khi parse lỗi.
- Consumer offboard chỉ delete consumer group, không revoke ACL.
- Replay từ earliest sau schema migration tái đưa old deleted records.
- Retention của broker được nhầm là retention của BI exports.
- DR restore có thể khôi phục old credentials/permissions.

### 50.4. Mục đích thực và fieldset

| Consumer | Purpose | Approved minimal fields | Không tự nhận |
|---|---|---|---|
| Notification | Báo trạng thái | orderRef/status, approved channel reference | Payment secret, full history |
| Delivery partner | Xử lý đơn đang giao | deliveryRef/state, scoped stop/contact qua riêng channel | Fraud notes, unrelated customer data |
| Fraud | Risk analysis theo internal role | Approved risk signals, opaque refs | Raw bearer tokens |
| Analytics | KPI theo dimensions đã duyệt | Aggregates, coarse time/product category | Raw email/address |
| Support search | Ticket theo assignment | Authorized safe excerpts | Ticket tenant khác |
| Security audit | Accountability | actorRef, action, decision, eventTime | Raw request password/token |

### 50.5. Thiết kế event bus mục tiêu

~~~mermaid
flowchart TD
    A["Order state change"] --> O[("Minimal internal outbox")]
    O --> R["Trusted projection and policy router"]
    R --> Q1[("Ops status topic")]
    R --> Q2[("Assigned delivery queue")]
    R --> Q3[("Restricted fraud topic")]
    R --> Q4[("Analytics approved channel")]
    Q1 --> N["Notification consumer"]
    Q2 --> D["Delivery partner gateway"]
    Q3 --> F["Fraud workload"]
    Q4 --> BI["Analytics processor"]
    D --> W{"Current partner/recipient authorization"}
    W -- "Allow" --> E["Minimal signed webhook"]
    W -- "Deny" --> X["No send; safe audit"]
    N --> L["Scoped consumer outputs and lifecycle"]
    F --> L
    BI --> L
    E --> L
~~~

### 50.6. Producer minimization

Thay full CustomerOrderEntity bằng typed OrderStatusChangedV2. Forbidden payment token không vào event, log, headers hoặc key. Event schema chỉ gồm approved status fields và references.

### 50.7. Wrong-tenant defense

Một consumer tenant A không có broker READ channel chứa B hoặc chỉ được cấp pre-filtered projection. Test nhận bytes ở client/broker boundary thay vì chỉ assert handler của A bỏ B sau poll.

### 50.8. Partner assignment change

Order X đang thuộc Partner A, status event được enqueue. Trước khi webhook gửi, order đổi sang Partner B. Delivery Gateway kiểm current authoritative assignment: không gửi A; re-route B nếu workflow cho phép. Việc A từng nhận trước đó cần quản lý theo partner data lifecycle.

### 50.9. CDC và analytics

Warehouse không cần raw before-images với email/address nếu KPI chỉ counts theo productCategory. Trusted CDC adapter lọc/aggregate fieldset, giữ raw CDC channel restricted với TTL/backup hợp lệ. Analytics query còn cần kiểm small-group inference.

### 50.10. DLQ privacy

Một parse error không dump raw order vào shared DLQ. Failure event có eventRef, schemaVersion, safe reason code; nếu cần raw để investigation, đưa vào protected restricted store với owner/expiry và controlled access.

### 50.11. Deletion chain

Customer data restriction tại T2 làm pending messages phải re-evaluate, consumers nhận tombstone/generation, warehouse/search/cache xử lý per-target, old replay không revive. Historical broker/provider backup có lifecycle riêng, không claim global erase từ one DELETE.

### 50.12. Verification

~~~text
T1: Seed tenant A and tenant B synthetic events and canaries.
T2: Verify approved producer projection body/key/headers.
T3: Verify actual broker ACL prevents wrong consumer READ.
T4: Deliver safe event A to approved consumer; test heartbeat.
T5: Attempt partner webhook after assignment revoked; no send.
T6: Trigger malformed message; check restricted DLQ and safe logs.
T7: Replay old event after deletion/restriction; no resurrection.
T8: Restore old topic/ACL snapshot in isolation; reapply current grants.
T9: Verify legitimate unrelated consumer continues processing.
T10: Record checked paths and unknown provider copies.
~~~

### 50.13. Kết quả mong đợi

- Consumers chỉ nhận data cần thiết và authorized.
- External partner nhận đúng trường, recipient và thời điểm.
- Broker READ ACL tương ứng subscription registry.
- Schema evolution không mở rộng fields âm thầm.
- Retry/replay/DLQ không trở thành path lách quyền.
- Downstream retention/deletion có owner/evidence.
- Positive workflows vẫn chạy.
- Không nói “zero leakage” nếu chỉ kiểm một test sink.

## 51. Những ngộ nhận thường gặp

| Ngộ nhận | Vì sao sai | Cách thiết kế tốt hơn |
|---|---|---|
| Group ID là ranh giới tenant | Group phục vụ offset/coordination | Broker ACL + scoped channels |
| Partition key = tenant ACL | Topic READ có thể rộng | Trusted pre-delivery isolation |
| Lọc trong handler là đủ | Bytes đã tới consumer | Producer/gateway minimization |
| JSON schema valid nên field hợp lệ | Schema không biết purpose | Consumer-specific allowlist |
| READ topic nghĩa READ mọi record hợp pháp | Topic có thể multi-tenant | Effective principal/record scope |
| Một full event cho mọi service sẽ tiện | Data over-sharing | Audience-specific projections |
| Encrypt mọi thứ là đủ | Decrypt recipient vẫn thấy | Minimize + restrict keys |
| Webhook signed nên được phép | Integrity khác recipient rights | Egress authorization |
| Gắn tenantId trong header là bảo mật | Header do client có thể tự khai | Verified identity binding |
| Read-only consumer không thể leak | Vẫn copy/export | STORE/EXPORT/recipient controls |
| Broker TTL là deletion toàn hệ thống | Consumers đã lưu copies | Downstream lifecycle |
| Kafka exactly-once đảm bảo privacy | Reliability khác permission | AuthZ và minimization |
| Retry vô hạn để không mất event | Over-retention, stale sends | Bounded retries/current grant |
| Shared DLQ là harmless | Chứa raw sensitive data | Restricted DLQ/safe metadata |
| Replay historical luôn hợp lệ | Old grants/deletions | Replay scope approval |
| OAuth scope có nghĩa DB row authorized | Scope thường action-level | Tenant/resource/field checks |
| Chỉ scan body | Headers/key chứa PII | Full serialized message |
| Không có marker trong logs = PASS | Sink có thể tắt | Activation heartbeat |
| Consumer stopped = offboarded | ACL/credentials còn | Revoke actual rights |
| Rotate key = remove past plaintext | Consumer đã lưu data | Copy inventory/deletion |
| Xóa primary record là xóa mọi copy | Broker/DLQ/cache/warehouse còn | Per-target outcomes |
| Privacy = cấm mọi messages | Business flow bị phá | Positive/negative controls |
| Provider region picker bảo đảm mọi copies | DR/log/support khác | Feature-specific review |
| New optional field backward compatible | Old consumer vẫn nhận bytes | Disclosure compatibility |
| AI consumer tự có training permission | Purpose creep | Separate approval |
| No personal name nghĩa anonymous | IDs/time/segment linkable | Derived data risk review |
| Security event nên giữ raw payload vô hạn | Over-retention/secrets | Minimal scoped audit |
| ACL configured nghĩa runtime đang đúng | Drift/wildcard còn | Effective config tests |
| Một test integration bao phủ mọi broker/provider | Scope khác | Evidence theo boundary |

## 52. Bài tập thực hành: thiết kế consumer scope cho hệ thống đa tenant

**Bối cảnh:** Ứng dụng Spring Boot có Orders, CustomerContact, DeliveryAssignments, FraudRules và SupportTickets. Event bus hỗ trợ topics/queues, Kafka-style consumer groups, outbox, retry/DLQ và webhooks đến đối tác. Doanh nghiệp muốn thêm analytics consumer và AI assistant.

### 52.1. Yêu cầu bài tập

1. Xây data classification cho orderRef, status, customerEmail, shippingAddress, paymentToken, fraudScore và ticketNote.
2. Liệt kê tất cả consumer principals, purposes, tenants, recipients và downstream stores.
3. Chứng minh vì sao group ID/partition key không tự tạo privacy boundary.
4. Chọn topology shared internal topic + trusted gateway hay purpose-specific topics, giải thích trade-offs.
5. Thiết kế producer DTO cho ORDER_STATUS_CHANGED không full entity.
6. Thiết kế delivery projection khi partner có active assignment.
7. Tạo broker ACL matrix cho producer/operations/fraud/analytics.
8. Tạo fieldset/schema contract và rule unknown-field khi nâng version.
9. Thiết kế metadata headers/key không raw PII.
10. Tạo SQL outbox với purpose/schema/retention refs.
11. Xác định DLQ/retry/spool phải có quyền và expiry nào.
12. Thiết kế flow CDC → warehouse mà không gửi raw contacts.
13. Thiết kế webhook endpoint registry và HMAC/source verification nhưng không nhầm với data permission.
14. Mô tả authorization recheck trước delayed external send.
15. Mô tả replay approval với grants đã revoked.
16. Xây deletion/restriction propagation tới consumer DB, cache và analytics.
17. Đề xuất restore reconciliation cho broker ACL và consumer offsets.
18. Viết ít nhất 8 negative + 4 positive tests trên synthetic fixture.
19. Xác định dữ liệu nào phải nằm trong safe audit/evidence.
20. Viết runbook offboard consumer cũ và báo residual provider/partner copies.

### 52.2. Mẫu lời giải tóm tắt

~~~text
Use case: ORDER_STATUS_NOTIFICATION
Producer: Orders service, verified workload identity
Domain source: authoritative order state
Public/shared raw topic: not used
Approved projection: orderRef, status, occurredAt
Recipients: Operations and scoped notification worker
Tenant policy: verified order/tenant mapping
Restricted fields: email, address, paymentToken, fraudScore
Topic: orders.status.operational
Consumer permissions: READ channel, scoped group
External webhook: separate verified partner target and narrow payload
Failure: protected bounded retry/DLQ, no raw error dump
Replay: approved range and current entitlement
Retention: main broker, retry, consumer cache and partner separately
Deletion: authoritative tombstone/restriction and per-target evidence
Tests: actual broker ACL, wrong-tenant, header leak, delay/revoke,
       schema drift, replay, safe log, valid notification
~~~

### 52.3. Tiêu chí nghiệm thu

- Dữ liệu không cần **không rời trusted boundary**.
- Principal/consumer identity được xác thực, không phụ thuộc group/client name.
- Scope gồm tenant/resource, fieldset, purpose và recipient.
- Broker channels/ACLs phản ánh quyền thật, không chỉ intended.
- Retry/DLQ/replay không bypass current scope.
- Có lý giải rõ provider/external copies và retention.
- Positive functionality tests cho events hợp lệ.
- Bằng chứng và limitations được trình bày trung thực.

## 53. Checklist triển khai Consumer scope

- [ ] Mỗi consumer có business owner, technical owner và purpose.
- [ ] Có inventory thực của brokers, topics, queues, groups, principals và webhooks.
- [ ] Liên kết workload principal với environment/tenant scope từ nguồn đáng tin.
- [ ] Không dùng clientId/consumerGroup/tenant header làm authorization duy nhất.
- [ ] Data classification áp cho body, key, headers và tracing metadata.
- [ ] Event schema/fieldset được review và versioned.
- [ ] Không publish full JPA/domain entity mặc định.
- [ ] Field allowlist thực thi trước egress.
- [ ] Unknown/new sensitive field không tự được gửi tới old consumers.
- [ ] Audience-specific projection hoặc trusted filter trước bytes delivery.
- [ ] Nếu shared topic, tất cả READ principals đều được phép thấy contents.
- [ ] Broker ACL không có READ/ADMIN wildcard ngoài approved exception.
- [ ] Consumer groups được quản lý nhưng không coi là security fence.
- [ ] Queue wildcard bindings và shared DLQ được kiểm effective configuration.
- [ ] External partner/webhook recipients được approve riêng theo purpose.
- [ ] Webhook URL không lấy trực tiếp từ untrusted event/model argument.
- [ ] Signatures/transport không bị nhầm với business authorization.
- [ ] Current resource/assignment/consent được kiểm trước delayed side effect.
- [ ] Consumer-side policy checks bổ sung producer/route safeguards.
- [ ] Outbox có minimal payload và lifecycle.
- [ ] CDC before-images/bootstrap có scope và restricted transport.
- [ ] Broker retry/DLQ/queue spools không mở quyền rộng.
- [ ] Failure logging không dump raw payload/secret.
- [ ] Headers, trace baggage, metrics không chứa raw PII không cần.
- [ ] Replay/backfill cần approval riêng khi mục đích/recipient thay đổi.
- [ ] Offset reset/new group không thể tự bypass tenant/recipient policy.
- [ ] Event/processing/retention timestamps có semantics rõ.
- [ ] Broker retention tách với retention tại consumer/partner.
- [ ] Downstream database/cache/index/BI/AI copies được inventory.
- [ ] Source restriction/deletion lan tới các consumers phù hợp.
- [ ] Tombstone/generation handling ngăn old replay resurrect records.
- [ ] Holds bảo toàn đúng evidence, không mở ordinary use.
- [ ] Restore áp current ACL/credentials/policy trước serving.
- [ ] Revoked principals/old consumer groups không thể đọc history.
- [ ] Dùng workload identities khác nhau giữa test và production.
- [ ] Secrets/keys có rotation và logs an toàn.
- [ ] Provider/subprocessor/offline export limitations được ghi rõ.
- [ ] Synthetic fixtures bao gồm multiple tenants/recipients.
- [ ] Test wrong-consumer delivery tại broker-to-client boundary.
- [ ] Test metadata headers/key ngoài body.
- [ ] Test DLQ, poison message, retry, replay và expired permissions.
- [ ] Test webhook actual external side effect không xảy ra khi deny.
- [ ] Test sink activation/known-safe event tránh false PASS.
- [ ] Positive tests chứng minh authorized delivery vẫn chạy.
- [ ] CI kiểm changes ở topics, ACL, schema, recipients và contracts.
- [ ] Runtime drift so registry với effective broker state.
- [ ] Metrics có mẫu số coverage, không dùng customer PII trong labels.
- [ ] Evidence phân biệt configured, authorized, published, delivered, processed, revoked và unknown.
- [ ] Incident runbook có copy inventory, credential revoke và recipient investigation.
- [ ] Không tuyên bố global erasure chỉ từ một topic cleanup.
- [ ] Không coi việc hoàn thành bài học là kết quả QA chuyên sâu của hệ thống thực.

## 54. Tổng kết

**Consumer scope** trong hệ thống API và message là cách giới hạn **bên nào thực sự được tiếp cận những dữ liệu nào, trong thời gian, mục đích, tenant/resource và recipient nào**. Trong mô hình publish–subscribe, rủi ro lớn nhất là chia sẻ thông tin rộng hơn nhu cầu ngay tại producer/broker; khi raw data đã đến consumer, handler-side filters không đảo ngược được việc disclosure.

Mười nguyên tắc cần nhớ:

1. **Phân biệt identity, ACL, group và business authorization.** Consumer group/partition không phải tenant privacy boundary.
2. **Tối thiểu hóa trước phân phối.** Đừng phát full entity rồi yêu cầu consumers bỏ qua fields thừa.
3. **Consumer contract theo purpose.** Event type, fieldset, schema version, tenant/resource và recipient phải được approval/enforce.
4. **Đánh giá bytes ngoài body.** Keys, headers, trace baggage, error logs và DLQ đều có thể mang dữ liệu nhạy cảm.
5. **Fan-out tạo nhiều bản sao.** Topics, queues, provider replicas, consumer caches, exports, partner và AI/analytics có lifecycle riêng.
6. **API/webhook là recipient boundaries.** Signed message và TLS không thay authorization cho người nhận.
7. **Delayed/replayed messages phải xét trạng thái quyền hiện tại.** Assignment/consent/role có thể đổi trước khi side effect.
8. **Retention/deletion phải truyền downstream.** Xóa primary hoặc topic không xóa toàn bộ copies ở consumer và backup.
9. **Tập trung vào bằng chứng tại đúng ranh giới.** Handler không dùng message khác với broker chưa từng giao message đó.
10. **Giữ chức năng hợp lệ.** Synthetic negative và positive tests chứng minh bảo vệ đúng dữ liệu chứ không phải drop tất cả.

**Ghi nhớ:** Thay vì hỏi đơn giản **“consumer có subscribe topic này được không?”**, hãy hỏi **“principal nào đã được xác thực, business purpose nào cần sự kiện này, fields/records/tenant nào thực sự cần, những bytes nào được deliver trước khi policy chạy, các bản sao tiếp theo ở đâu, và khi grant bị thu hồi có gì còn trong backlog, replay, cache, backup và partner?”**. Một thiết kế consumer scope hiệu quả được chứng minh bằng **producer projection, routing/broker authorization, current-use checks, data lifecycle và evidence theo từng copy**, chứ không chỉ một filter sau khi nhận message.
