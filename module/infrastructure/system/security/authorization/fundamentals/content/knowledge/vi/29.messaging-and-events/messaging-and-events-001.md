# Message producer identity: xác minh ai thực sự phát message và event

Trong một nền tảng hóa đơn nhiều tenant, An là nhân viên tenant A và có quyền yêu cầu xuất hóa đơn I-10. Sau khi An bấm **Export**, API lưu một job và phát message `invoice.export.requested` vào broker; worker nhận message và tạo file PDF. Một kẻ tấn công không có quyền xuất hóa đơn có thể thử gửi một message giả:

```json
{
  "type": "invoice.export.requested",
  "tenantId": "tenant-B",
  "invoiceId": "I-99",
  "initiatedBy": "admin-B",
  "authorized": true
}
```

Nếu worker chỉ nhìn `authorized: true` và `initiatedBy` trong payload rồi dùng service account có quyền database rộng để xuất I-99, việc phân quyền ở HTTP API đã bị **vượt qua qua đường message**.

Vấn đề không dừng ở event giả. Ngay cả một message do service thật phát ra cũng có thể chứa `tenantId` sai, một lệnh đã hết hiệu lực, người khởi tạo bị thu hồi quyền, hoặc dữ liệu thay đổi sau khi được kiểm tra. Hệ thống cần biết **producer nào đã phát message**, **ai khởi tạo ý định nghiệp vụ**, và **quyền nào được phép dùng tại thời điểm consumer thực hiện**.

**Message producer identity** là danh tính đã được xác thực và ràng buộc với **chủ thể kỹ thuật thực sự publish** một message hoặc event. Đây là điểm khởi đầu của việc xác minh **nguồn gốc (provenance)**, nhưng không tự chứng minh mọi claim trong payload là đúng hoặc mọi side effect của consumer đều được cho phép.

Bài nằm trong chương **Message và event**, thuộc module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Người học áp dụng mô hình **subject–action–resource–context**, phân biệt authentication với authorization, kết hợp **RBAC, ABAC, object-level, tenant isolation**, thực thi tại server, quản trị chính sách, kiểm toán và kiểm thử lỗ hổng truy cập ở các luồng bất đồng bộ.

## 1. Producer là ai? Đừng nhầm với người tạo dữ liệu

Trong một hệ thống event-driven, có ít nhất bốn danh tính cần phân biệt:

| Danh tính | Vai trò | Ví dụ |
| --- | --- | --- |
| **Authenticated producer principal** | Service/account thực sự kết nối và publish đến broker hoặc trusted ingress | `svc-invoice-outbox-relay` |
| **Application event source / emitter** | Thành phần nghiệp vụ tạo nội dung sự kiện hoặc quyết định cần publish | `invoice-api` |
| **Original initiator / business actor** | Người hoặc service đã khởi tạo thao tác nghiệp vụ trước đó | `user-an` |
| **Consumer principal** | Worker/service đang đọc và xử lý message | `svc-invoice-export-worker` |

Có thể còn các danh tính khác:

- **Delegator / represented subject:** người được service hoặc delegate hành động thay, nếu đã có delegation hợp lệ.
- **Approver / checker:** người phê duyệt một hành động cần maker-checker.
- **Resource owner:** chủ thể có quan hệ sở hữu hiện tại đối với đối tượng.
- **Broker operator:** quản trị viên vận hành broker; không tự là actor khởi tạo mọi event.
- **Retry/replay operator:** chủ thể yêu cầu phát lại sự kiện từ DLQ hoặc hệ lưu trữ.

Với mô hình **transactional outbox**, database/API tạo bản ghi outbox, nhưng **relay** mới là producer thực sự kết nối tới broker. Do đó:

```text
An (user) -> Invoice API -> DB outbox -> Outbox Relay -> Broker
    |             |              |             |
 business actor  event source    durable fact  technical producer

Broker -> Export Worker
             |
       consumer principal
```

Nếu audit chỉ ghi `actor=user-an`, sẽ không biết relay nào publish message. Nếu chỉ ghi `producer=outbox-relay`, sẽ không biết ai yêu cầu xuất hóa đơn. **Cả hai đều quan trọng, nhưng chứng minh những điều khác nhau.**

### Phân biệt event và command

- **Event** mô tả một sự kiện đã xảy ra, ví dụ `invoice.approved` sau khi giao dịch approve đã commit.
- **Command/message yêu cầu** đề nghị một hành động, ví dụ `invoice.export.requested` hoặc `payment.execute.requested`. Consumer **chưa được phép tự thực thi chỉ vì có message**.
- **Notification** có thể chỉ báo thông tin; vẫn cần kiểm tra người nhận và dữ liệu trước khi gửi.

Tên event không quyết định security semantics. Một string `user.admin.granted` giả cũng không biến một grant thành hợp lệ. Hãy định nghĩa **ai được phát loại message nào, từ nguồn nào, với phạm vi nào, và consumer được phép làm gì khi nhận**.

## 2. Ba câu hỏi bắt buộc về producer identity

Khi nhận một message, hệ thống cần lần lượt trả lời:

1. **Ai publish?** Kết nối hoặc envelope có xác thực được service principal thực sự không?
2. **Service đó được publish gì?** Principal được phép publish vào topic/queue/exchange, event type, tenant/resource scope nào?
3. **Consumer có được thực hiện side effect này không?** Message gắn với resource thật, người khởi tạo, action, state và quyền tại mốc được quy định chưa?

Một câu trả lời đúng cho câu 1 **không tự là Permit** cho câu 2 hoặc 3.

Ví dụ:

```text
Authentication:
  producer = svc-invoice-outbox-relay  [VERIFIED]

Publish authorization:
  canPublish(producer, topic=invoice-events, type=invoice.export.requested)
  -> PERMIT nếu thuộc allowlist

Business authorization:
  canExecuteExport(initiator=An, invoice=I-10/A, job=J-17, now)
  -> PERMIT hoặc DENY theo policy và job state
```

Đặc biệt, producer có thể bị cấu hình quyền quá rộng hoặc bị xâm nhập. Một producer hợp lệ **cũng có thể tạo message sai**. Vì thế consumer không nên tin mọi field tự khai ngay cả khi service gửi là thành phần nội bộ.

## 3. Khác biệt giữa authentication và authorization ở broker

Broker như Kafka, RabbitMQ hoặc một messaging platform có thể xác thực principal qua **mTLS, SASL hoặc cơ chế danh tính được hỗ trợ**. Sau authentication, ACL hoặc policy broker kiểm soát quyền publish/consume theo resource tương ứng.

### Hai lớp kiểm soát

| Lớp | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Broker authentication** | Ai đang kết nối broker? | `svc-invoice-api-publisher` được xác minh |
| **Broker authorization** | Principal này được publish/subscribe vào đâu? | Có quyền write `invoice.events` |
| **Message provenance** | Event này thực sự bắt nguồn từ service/transaction nào? | `invoice-api` đã commit event outbox E-501 |
| **Business authorization** | Action trong message được phép trên object nào? | An được request export I-10, worker còn được thực thi |
| **Data authorization** | Consumer được đọc/trả những field nào? | Xuất PDF không chứa trường restricted trái quyền |

**Quan trọng:** trong Kafka thông thường, consumer đọc một record **không tự nhận được một trường producer principal đã được broker chứng thực**. Broker xác thực producer trên kết nối, nhưng các **headers của record có thể do producer tự ghi**. Với các broker khác, cũng không nên giả định `X-Producer-Id` trong payload/header là danh tính có chứng cứ, nếu chưa xác định rõ cơ chế broker thực sự bảo vệ trường đó.

Để chứng minh nguồn gốc từng event, có thể cần:

- **Topic/queue có writer allowlist rất hẹp**, chỉ một dịch vụ tin cậy phát loại event đó.
- **Trusted ingress/relay** xác thực producer và gắn provenance trong một envelope được bảo vệ.
- **Message-level signature/MAC** hoặc chứng cứ tương đương gắn payload với service publisher được cấp key.
- **Outbox origin** có kiểm soát từ DB giao dịch, event ID và dấu vết commit.

Mỗi cách có trust assumption riêng. Topic chỉ có một writer là một bảo đảm vận hành dựa trên cấu hình ACL, **không phải chữ ký cho từng bản tin**. Chữ ký từ service chứng minh service/key đã ký nội dung, **không chứng minh user con người tự ký phê duyệt** nếu workflow không có bằng chứng đó.

### Đừng tin producer name do client nhập

```json
{
  "producer": "trusted-payment-service",
  "initiatedBy": "admin",
  "tenantId": "tenant-A",
  "type": "payment.approved"
}
```

Các field trên **chỉ là lời khai** nếu được gửi qua kênh không bảo vệ hoặc service không được xác minh. Không dùng:

```ts
// SAI: trường producer do người gửi chọn.
if (message.headers["x-producer"] === "trusted-payment-service") {
  await executePayment(message.data);
}
```

Đúng hơn: lấy danh tính producer từ **kênh hoặc envelope được xác thực**, so với registry producer được phép cho event type/topic đó, sau đó vẫn áp policy nghiệp vụ cho message.

## 4. Trust boundary đi qua các thành phần nào?

```mermaid
flowchart TD
    U["User / external caller"] --> API["API / PEP: AuthN + object/action policy"]
    API --> DB["Database transaction"]
    DB --> OUT["Outbox: event + verified initiator + scope"]
    OUT --> RELAY["Outbox relay: authenticated producer"]
    RELAY --> BROKER["Broker: authenticate + topic write ACL"]
    BROKER --> INGRESS["Consumer ingress: verify provenance + schema"]
    INGRESS --> PDP{"PDP: tenant/resource/action/job policy"}
    PDP -->|DENY / INDETERMINATE| REJECT["Reject / quarantine / record denial"]
    PDP -->|PERMIT| WORK["Worker PEP: claim job, scoped work"]
    WORK --> DATA["Resource DB / file storage"]
    WORK --> AUD["Audit + idempotent outcome"]
    DATA --> AUD
```

Các ranh giới cần phân biệt:

1. **Client → API:** client không tự khai mình là admin, người duyệt hoặc producer.
2. **API → outbox DB:** ứng dụng phải ghi `initiatedBy` từ principal đã xác thực và chỉ tạo event sau action hợp lệ.
3. **Relay → broker:** relay dùng service identity riêng, có **quyền publish tối thiểu** vào topic được chỉ định.
4. **Broker → consumer ingress:** consumer chỉ nhận sự kiện từ luồng có trust policy tương ứng; payload/header vẫn được validate.
5. **Consumer → resource/side effect:** worker có service credential nhưng **không được bỏ authorization cho tenant/object/action**.
6. **Worker → downstream systems:** file, email, webhook hoặc RPC đều cần scope và quyền, tránh confused deputy.

Một event có thể vượt qua nhiều trust boundary khác nhau. **“Nội bộ” không có nghĩa “đáng tin toàn bộ”**; đặc biệt không dùng một superuser account cho tất cả producers/consumers.

## 5. Thiết kế danh tính trong message envelope

Một envelope minh họa:

```json
{
  "schemaVersion": 1,
  "eventId": "evt-501",
  "eventType": "invoice.export.requested",
  "sourceService": "invoice-api",
  "producerServiceId": "svc-invoice-outbox-relay",
  "tenantId": "tenant-A",
  "resourceType": "invoice",
  "resourceId": "I-10",
  "jobId": "J-17",
  "initiatedByPrincipalId": "user-an",
  "originatingRequestId": "req-907",
  "occurredAt": "2026-11-28T10:00:00Z",
  "resourceVersion": 8,
  "payload": {
    "format": "pdf"
  }
}
```

**Các field trong envelope là nội dung**, không phải bằng chứng tự xác minh. Độ tin cậy phải đến từ:

- Event được tạo từ **transaction/use case đáng tin** và không cho client sửa các field server-owned.
- Relay producer được xác thực; topic/event-type policy hạn chế quyền phát.
- Consumer xác minh nguồn (trusted ingress metadata, signed envelope hoặc cấu hình nguồn độc quyền) **trước khi tin producer claim**.
- Resource, job, tenant, initiator và version được đối chiếu với **dữ liệu có thẩm quyền** trước side effect.

| Field | Mục đích | Cạm bẫy |
| --- | --- | --- |
| `eventId` | Correlation và dedup/idempotency | Không dùng làm chứng cứ quyền chỉ vì ID khó đoán |
| `eventType` | Chọn handler/action được đăng ký | Không cho payload tự chọn method tùy ý |
| `sourceService` | Nguồn nghiệp vụ dự kiến | String này chưa phải attestation |
| `producerServiceId` | Technical publisher claim | Chỉ đáng tin sau khi bind với verified publisher |
| `tenantId` | Scope được claim, phải đối chiếu | Không biến ID tenant trong payload thành trusted tenant |
| `resourceId` | Selector cho object thật | ID bị tráo có thể dẫn tới BOLA |
| `jobId` | Liên kết yêu cầu đã commit | Phải có job trong DB và đúng tenant/initiator |
| `initiatedByPrincipalId` | Người tạo yêu cầu nghiệp vụ | Phải lấy từ API authentication, không từ request body |
| `resourceVersion` | Hỗ trợ chống xử lý bản cũ | Không thay kiểm tra phiên bản thực |
| `occurredAt` | Thứ tự/ngữ cảnh thời gian | Không tự xác minh giờ phát hay thời điểm đủ quyền |
| `payload` | Dữ liệu cho use case | Validate schema, size, field allowlist và semantics |

**Không nên nhúng JWT truy cập của người dùng vào event**. Token có thể hết hạn hoặc bị rò; worker không cần mang một bearer credential rộng chỉ để biết `initiatedBy`. Dùng reference đến job/authorization record có scope hoặc credential delegated được thiết kế riêng khi thực sự cần.

### Enrichment và event forwarding

Một service khác có thể tiêu thụ `invoice.export.requested` rồi phát `export.render.queued`. Producer của event thứ hai là **service trung gian**, không phải producer ban đầu. Nếu cần chuỗi provenance, lưu:

```text
currentProducer = svc-export-orchestrator
originatingProducer = svc-invoice-outbox-relay
initiatedBy = user-an
causationId = evt-501
correlationId = req-907
```

Không thay `currentProducer` bằng `initiatedBy` để log trông giống người dùng trực tiếp gửi event.

## 6. Producer identity, RBAC/ABAC và quyền publish

Một policy publish nên xét:

```text
authorize(
  subject = verifiedProducerService,
  action = "message.publish",
  resource = topic + eventType + tenant/domain scope,
  context = environment + service identity + policy version
)
```

Ví dụ:

| Service principal | Topic / event type | Quyết định ví dụ |
| --- | --- | --- |
| `svc-invoice-outbox-relay` | `invoice.events` / `invoice.export.requested` | PERMIT |
| `svc-invoice-outbox-relay` | `invoice.events` / `invoice.approved` | PERMIT **chỉ nếu workflow API phát event này sau commit approve** |
| `svc-notification-worker` | `invoice.events` / `invoice.approved` | DENY |
| `svc-notification-worker` | `notification.jobs` / `email.send.requested` | Có thể PERMIT theo scope |
| `svc-export-worker` | `invoice.events` / `payment.executed` | DENY |
| `anonymous-client` | Bất kỳ protected topic | DENY |
| `svc-invoice-outbox-relay` ở staging | Topic production | DENY nếu environment tách biệt |

Hãy cấp quyền theo **least privilege**:

- Tài khoản publisher chỉ có **write** tới các topic/exchange cần thiết.
- Consumer chỉ có **read/subscription** tới các stream cần.
- Không chia sẻ một producer secret cho mọi service; rotate credential và quản lý key riêng từng environment.
- Một ACL cho phép write cả topic vẫn chưa có granular event-type permission: cần **publisher API/ingress policy** để hạn chế type, hoặc tổ chức topic phù hợp.
- Quyền admin cấu hình topic, policy, ACL không được gộp chung với quyền publish thông thường.
- User có quyền `invoice.export` không tự có quyền `message.publish` vào broker.

**Broker ACL là một lớp hạ tầng**, còn policy nghiệp vụ phải xét tenant, object, trạng thái, classification, amount và SoD.

### Topic name không phải authorization

Một topic `tenant-A.events` hoặc partition key `A` không tự chứng minh event thuộc tenant A. Nếu producer có write access topic này mà ghi `tenantId=B`, consumer vẫn phải từ chối hoặc đối chiếu với DB.

Tương tự, Kafka partition/offset, RabbitMQ routing key hoặc message key **không phải security principal**. Chúng phục vụ định tuyến, thứ tự hoặc hiệu năng, trừ khi hệ thống xây một cơ chế bảo vệ riêng có chứng minh được scope.

## 7. Nguồn gốc từ API đến outbox: đừng để client ghi claim

Mô hình đáng tin:

```mermaid
sequenceDiagram
    actor A as An (user)
    participant API as Invoice API / PEP
    participant DB as Invoice + job + outbox DB
    participant R as Authenticated outbox relay
    participant B as Broker
    participant W as Export worker / PEP
    A->>API: POST /invoices/I-10/export
    API->>API: AuthN An, tenant, invoice, export policy
    alt DENY
        API-->>A: 403 / không tạo job
    else PERMIT
        API->>DB: TX: insert job J-17 + outbox E-501 + audit
        DB-->>API: COMMIT
        API-->>A: 202 Accepted, job J-17
        R->>DB: Read committed outbox E-501
        R->>B: Publish with service identity + narrow ACL
        B-->>W: Deliver event (có thể lặp)
        W->>DB: Validate job/tenant/invoice/initiator + use-time policy
        alt DENY / expired / stale
            W->>DB: Mark denied/cancelled + audit
        else PERMIT
            W->>DB: Claim job theo version/idempotency
            W->>W: Generate authorized export
        end
    end
```

Điều quan trọng là event **phát ra từ một record đã được commit** theo policy, không phải từ JSON tùy ý user đẩy trực tiếp tới broker.

### Vì sao transactional outbox hữu ích?

Nếu API thực hiện:

```text
1. UPDATE invoice hoặc tạo export job trong DB
2. publish broker trực tiếp
```

có thể có trạng thái **DB đã commit nhưng publish lỗi**, hoặc publish thành công nhưng transaction DB rollback, khiến event không tương ứng với nghiệp vụ.

**Transactional outbox** ghi dữ liệu nghiệp vụ và event cần phát **cùng một DB transaction**; relay publish sau commit. Tuy vậy outbox **không tự tạo exactly-once delivery giữa DB và broker**: relay có thể publish xong rồi crash trước khi đánh dấu đã gửi, làm broker nhận lại. Vì thế consumer cần **idempotency/dedup**.

### Dữ liệu outbox phải là server-owned

Không nhận từ client:

```json
{
  "tenantId": "tenant-B",
  "initiatedBy": "admin-B",
  "approved": true,
  "producerServiceId": "svc-trusted",
  "eventType": "invoice.approved"
}
```

thay vào đó API tự gắn principal, action, nguồn dữ liệu và event type theo handler. Nếu tính năng cho user gửi nội dung tùy ý lên bus, phải thiết kế **ingestion API riêng**, schema và quyền publish; không map mọi field vào event nội bộ có thẩm quyền.

## 8. SQL schema: job, outbox và audit liên kết với tenant

Giả định hệ thống có:

```text
invoices(
  tenant_id, id, project_id, owner_id, status,
  classification, version, deleted_at
)
tenant_memberships(
  tenant_id, principal_id, active, role
)
export_jobs(
  tenant_id, id, invoice_id, initiated_by, status,
  invoice_version, created_at, expires_at, version
)
outbox_events(
  id, tenant_id, aggregate_type, aggregate_id,
  event_type, schema_version, payload_json, created_at,
  published_at
)
processed_events(
  consumer_name, event_id, processed_at, outcome
)
```

Ví dụ DDL PostgreSQL rút gọn:

```sql
CREATE TABLE invoices (
  tenant_id UUID NOT NULL,
  id UUID NOT NULL,
  project_id UUID NOT NULL,
  owner_id UUID NOT NULL,
  status TEXT NOT NULL,
  classification TEXT NOT NULL,
  version BIGINT NOT NULL DEFAULT 1,
  deleted_at TIMESTAMPTZ,
  PRIMARY KEY (tenant_id, id)
);

CREATE TABLE export_jobs (
  tenant_id UUID NOT NULL,
  id UUID NOT NULL,
  invoice_id UUID NOT NULL,
  initiated_by UUID NOT NULL,
  status TEXT NOT NULL
    CHECK (status IN ('queued', 'processing', 'completed',
                     'denied', 'failed', 'cancelled')),
  invoice_version BIGINT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL,
  expires_at TIMESTAMPTZ NOT NULL,
  version BIGINT NOT NULL DEFAULT 1,
  PRIMARY KEY (tenant_id, id),
  FOREIGN KEY (tenant_id, invoice_id)
    REFERENCES invoices (tenant_id, id)
);

CREATE TABLE outbox_events (
  id UUID PRIMARY KEY,
  tenant_id UUID NOT NULL,
  aggregate_type TEXT NOT NULL,
  aggregate_id UUID NOT NULL,
  event_type TEXT NOT NULL,
  schema_version INTEGER NOT NULL,
  payload_json JSONB NOT NULL,
  created_at TIMESTAMPTZ NOT NULL,
  published_at TIMESTAMPTZ,
  CHECK (schema_version > 0)
);

CREATE TABLE processed_events (
  consumer_name TEXT NOT NULL,
  event_id UUID NOT NULL,
  processed_at TIMESTAMPTZ NOT NULL,
  outcome TEXT NOT NULL,
  PRIMARY KEY (consumer_name, event_id)
);
```

Đây là schema **minh họa**, không phải hướng dẫn lưu từng broker offset trong cùng DB. Unique key ở `processed_events` chỉ giúp deduplicate **trong phạm vi consumer đó**; hiệu ứng ngoài DB (email, object storage, payment) vẫn cần cơ chế idempotency hoặc hợp đồng thực thi riêng. Nếu hệ thống cần chống hai request khác `eventId` nhưng cùng job, phải có invariant theo **`jobId`/business operation** nữa.

### Đọc job và invoice theo tenant

```sql
SELECT
  j.id AS job_id, j.status AS job_status,
  j.initiated_by, j.invoice_version, j.expires_at,
  i.id AS invoice_id, i.tenant_id, i.project_id,
  i.status AS invoice_status, i.classification,
  i.version AS current_invoice_version
FROM export_jobs AS j
JOIN invoices AS i
  ON i.tenant_id = j.tenant_id
 AND i.id = j.invoice_id
WHERE j.tenant_id = :trustedTenantId
  AND j.id = :jobId
  AND j.invoice_id = :invoiceId;
```

`:trustedTenantId` **không phải giá trị được tin chỉ vì có trong payload**. Nó phải được đối chiếu trong quy trình xác minh event source/tenant hoặc từ job/resource canonical theo scope mà consumer được phép đọc. Với consumer đa tenant, có thể dùng tenant selector từ message để tra cứu an toàn bằng **tenant-scoped DB access**, nhưng không được biến selector đó thành permission.

Một consumer có service credential truy cập nhiều tenant vẫn cần policy và dữ liệu thật để tránh một event ở A bị dùng để đọc B. Khóa ghép và foreign key hạn chế lỗi nối nhầm giữa các tenant.

## 9. TypeScript: định nghĩa identity và policy producer

Ví dụ minh họa sử dụng các service principals:

- `svc-invoice-relay` được phát `invoice.export.requested` vào `invoice.export.commands`.
- `svc-notifier` không được phát action này.
- Consumer `svc-export-worker` nhận message và cần đối chiếu job thật.
- Originating user có thể là An, nhưng **không trở thành authenticated producer**.

### 9.1. Kiểu dữ liệu đã được xác minh

```ts
type EventType = "invoice.export.requested";
type Topic = "invoice.export.commands";

type VerifiedServiceIdentity = {
  principalId: string;
  environment: "production" | "staging";
  // Được rút ra từ mTLS/SASL/trusted ingress, không từ header payload.
  authMethod: "mtls" | "sasl" | "trusted-ingress";
};

type TrustedMessageProvenance = {
  producer: VerifiedServiceIdentity;
  topic: Topic;
  ingressVerified: boolean;
  // Bảo đảm body được gắn với publisher theo hợp đồng trust.
  payloadIntegrityVerified: boolean;
};

type ExportRequestedEnvelope = {
  schemaVersion: 1;
  eventId: string;
  eventType: EventType;
  producerServiceId: string; // Claim phải khớp verified producer.
  tenantId: string;
  invoiceId: string;
  jobId: string;
  initiatedByPrincipalId: string;
  resourceVersion: number;
  occurredAtMs: number;
  payload: { format: "pdf" };
};

type PublishDecision =
  | { effect: "PERMIT"; reason: "PRODUCER_ALLOWED" }
  | { effect: "DENY"; reason: string };

function denyPublish(reason: string): PublishDecision {
  return { effect: "DENY", reason };
}
```

**Lưu ý thiết kế:** kiểu `TrustedMessageProvenance` là giá trị **do adapter ở trust boundary tạo ra**, không được deserialize từ message JSON. Một Kafka record đọc trực tiếp không tự cung cấp `producer` đã được broker chứng thực; nếu adapter chỉ copy `headers["producer"]` vào đây thì toàn bộ chứng cứ là giả.

### 9.2. PDP publish theo producer identity

```ts
function authorizeProducer(input: {
  provenance: TrustedMessageProvenance | null;
  claimedEvent: ExportRequestedEnvelope | null;
}): PublishDecision {
  const { provenance, claimedEvent } = input;
  if (!provenance || !claimedEvent ||
      !provenance.ingressVerified ||
      !provenance.payloadIntegrityVerified) {
    return denyPublish("PROVENANCE_UNVERIFIED");
  }
  if (provenance.producer.environment !== "production") {
    return denyPublish("ENVIRONMENT_DENIED");
  }
  if (provenance.producer.principalId !== "svc-invoice-relay" ||
      provenance.topic !== "invoice.export.commands") {
    return denyPublish("PUBLISHER_OR_TOPIC_DENIED");
  }
  if (claimedEvent.schemaVersion !== 1 ||
      claimedEvent.eventType !== "invoice.export.requested" ||
      claimedEvent.producerServiceId !==
        provenance.producer.principalId) {
    return denyPublish("EVENT_TYPE_OR_PRODUCER_MISMATCH");
  }
  return { effect: "PERMIT", reason: "PRODUCER_ALLOWED" };
}
```

Đây là **policy minh họa cho một event type và một producer**, không phải giải pháp chứng minh nguồn gốc sẵn có. Trong hệ thống thật, nguồn publisher/event-type policy có thể lấy từ registry có phiên bản và áp tại ingress/publisher service. Consumer chỉ được tin provenance khi có **cơ chế chứng minh độc lập với payload**.

**Dù `authorizeProducer` trả PERMIT, worker vẫn chưa được xuất hóa đơn**. Nó mới xác định nguồn sự kiện nằm trong allowlist, chưa xác minh nội dung, job hay quyền nghiệp vụ.

### 9.3. Hai cách xây `TrustedMessageProvenance`

- **Trusted ingress:** producer gửi tới ingress bằng mTLS/credential riêng; ingress kiểm tra ACL + schema rồi ký/bọc envelope và gắn authenticated producer identity. Consumer xác minh chữ ký/audience của ingress và các claim đã được ingress kiểm tra.
- **Signed envelope trực tiếp:** producer ký toàn bộ canonical envelope (gồm tenant/event type/resource/action/id/time), consumer xác minh key theo producer registry, algorithm allowlist, signature và policy event-type. Key phải được quản lý, rotate và giới hạn theo environment.

Không đưa ví dụ `verify = true` gán tay cho message không xác thực. Nếu chỉ có topic ACL với một publisher, consumer có thể dựa vào **trust contract của topic đó** nhưng phải thừa nhận không có attestation riêng cho từng record; mọi writer/administrator có khả năng inject là một phần mô hình đe dọa.

Với signature:

- `kid` chỉ chọn key từ registry tin cậy, không cho payload dẫn tải key tùy ý.
- Xác minh **algorithm allowlist** và binding đúng producer/audience/event type/tenant.
- Chống sửa/tráo **toàn bộ field ảnh hưởng authorization**; không chỉ ký phần `payload`.
- Timestamps, expiry và nonce/eventId cần policy chống replay phù hợp với tính chất message.
- Event có thể cần replay hợp lệ nhiều ngày sau: **không áp TTL vài giây một cách mù quáng** vào domain event bền vững; dùng retention, epoch, idempotency và revalidation theo contract.
- Signature từ service không bảo đảm dữ liệu nghiệp vụ đúng nếu service bị compromise; vẫn cần DB/policy checks.

## 10. API producer: tạo event từ actor đã xác thực và transaction

Giả sử endpoint:

```http
POST /tenants/A/invoices/I-10/export
Authorization: Bearer <access-token>
Content-Type: application/json

{ "format": "pdf" }
```

Client không được tự gửi `initiatedBy`, `producerServiceId`, `tenantId`, `approved` hay `eventType`. API phải tự đặt giá trị từ principal/route/resource thật.

### 10.1. Policy request export

```ts
type VerifiedActor = {
  principalId: string;
  tenantId: string;
  active: boolean;
  projectIds: readonly string[];
  permissions: readonly string[];
};

type Invoice = {
  id: string;
  tenantId: string;
  projectId: string;
  status: "draft" | "approved" | "cancelled";
  classification: "internal" | "restricted";
  version: number;
};

type RequestDecision =
  | { effect: "PERMIT"; reason: "EXPORT_REQUEST_ALLOWED" }
  | { effect: "DENY"; reason: string };

function authorizeExportRequest(input: {
  actor: VerifiedActor | null;
  invoice: Invoice | null;
  format: string;
  purposeApproved: boolean;
}): RequestDecision {
  const { actor, invoice, format, purposeApproved } = input;
  if (!actor || !actor.active || !invoice) {
    return { effect: "DENY", reason: "IDENTITY_OR_RESOURCE_MISSING" };
  }
  if (actor.tenantId !== invoice.tenantId ||
      !actor.projectIds.includes(invoice.projectId)) {
    return { effect: "DENY", reason: "TENANT_OR_PROJECT_DENIED" };
  }
  if (!actor.permissions.includes("invoice.export") ||
      format !== "pdf" || !purposeApproved ||
      invoice.status !== "approved" ||
      invoice.classification === "restricted") {
    return { effect: "DENY", reason: "EXPORT_POLICY_DENIED" };
  }
  return { effect: "PERMIT", reason: "EXPORT_REQUEST_ALLOWED" };
}
```

Ví dụ này chủ ý đơn giản hóa ACL, MFA, field-level và consent. Dữ liệu `purposeApproved` phải đến từ workflow/policy được xác minh, **không phải body `{ approved: true }`**. Với hóa đơn restricted, sản phẩm khác có thể cho export bằng một approval chuyên biệt; ở đây policy minh họa **Deny**.

### 10.2. PEP ghi job và outbox atomically

```ts
async function requestInvoiceExportEndpoint(request: Request) {
  const principal = await authenticate(request);
  if (!principal) return unauthorized();

  // Chỉ allowlist các trường user được đặt.
  const format = parseAllowedExportFormat(request.body);
  if (format !== "pdf") return badRequest();

  try {
    return await db.transaction(async (tx) => {
      const actor = await tx.memberships.loadVerifiedActor({
        principalId: principal.id,
        selectedTenantId: request.params.tenantId,
      });
      if (!actor) return forbidden();

      const invoice = await tx.invoices.findScopedForUpdate({
        tenantId: actor.tenantId,
        id: request.params.invoiceId,
      });
      if (!invoice) return notFound();

      const purposeApproved = await tx.exportPurposes
        .isApprovedForActorAndInvoice({
          actorId: principal.id,
          tenantId: invoice.tenantId,
          invoiceId: invoice.id,
        });

      const decision = authorizeExportRequest({
        actor, invoice, format, purposeApproved,
      });
      if (decision.effect !== "PERMIT") return forbidden();

      const nowMs = Date.now();
      const jobId = newSecureJobId();
      const eventId = newSecureEventId();

      await tx.exportJobs.insert({
        id: jobId,
        tenantId: invoice.tenantId,
        invoiceId: invoice.id,
        initiatedBy: principal.id, // Server-derived actor.
        invoiceVersion: invoice.version,
        status: "queued",
        createdAtMs: nowMs,
        expiresAtMs: nowMs + 10 * 60 * 1000,
      });

      await tx.outbox.insert({
        id: eventId,
        tenantId: invoice.tenantId,
        aggregateType: "invoice",
        aggregateId: invoice.id,
        eventType: "invoice.export.requested",
        schemaVersion: 1,
        // Server-owned fields; không copy raw request body.
        payloadJson: {
          jobId,
          invoiceId: invoice.id,
          initiatedByPrincipalId: principal.id,
          resourceVersion: invoice.version,
          format: "pdf",
          occurredAtMs: nowMs,
        },
      });

      await tx.audit.insert({
        eventId,
        actorId: principal.id,
        tenantId: invoice.tenantId,
        invoiceId: invoice.id,
        action: "invoice.export.request",
        outcome: "JOB_AND_OUTBOX_COMMITTED",
      });
      return accepted({ jobId, status: "queued" });
    });
  } catch (error) {
    await reportFailureWithoutSensitivePayload(error);
    return serviceUnavailable(); // Không khẳng định kết quả commit khi chưa xác minh.
  }
}
```

Đây là **pseudocode TypeScript**; các repository/helper không thuộc API chuẩn của một thư viện. Trong triển khai thật, nếu transaction commit thành công nhưng response mất, cần **idempotency key ràng actor/tenant/action/payload** để retry HTTP không tạo nhiều job. Cần phân biệt lỗi sau commit với lỗi trước commit, không tuyên bố chắc chắn “không tạo job” khi kết quả commit không xác định.

**Đừng publish trực tiếp tới broker trước khi transaction commit** nếu consumer có thể chạy trên dữ liệu chưa tồn tại. Outbox bảo đảm event chỉ được phát từ record đã commit theo luồng này, còn consumer phải chống message lặp.

## 11. Outbox relay: technical producer phải có service identity riêng

Relay dùng **credential của chính relay**, không mang access token của user An. Relay chỉ được đọc các bản ghi outbox hợp lệ và publish event type được cấu hình.

```ts
async function publishExportOutboxRow(row: CommittedOutboxRow) {
  // Row đọc từ outbox DB với DB identity của relay, không phải
  // HTTP JSON do client nhập vào publish API.
  if (row.eventType !== "invoice.export.requested" ||
      row.schemaVersion !== 1 ||
      row.aggregateType !== "invoice") {
    throw new Error("OUTBOX_EVENT_TYPE_NOT_ALLOWED");
  }

  const event = buildAndValidateExportEnvelope({
    outboxRow: row,
    serviceProducerId: "svc-invoice-relay",
  });

  await brokerClient.publish({
    topic: "invoice.export.commands",
    key: event.tenantId + ":" + event.invoiceId,
    value: signOrProtectEnvelopeWithServiceIdentity(event),
    eventId: event.eventId,
  });
  // Chỉ đánh dấu published theo semantics sau broker ACK.
  await outbox.markPublishedConditionally(row.id);
}
```

**Key dùng để partition không phải authorization**. `brokerClient` phải được cấu hình mTLS/SASL/credential service với ACL tối thiểu; `signOrProtectEnvelopeWithServiceIdentity` là abstraction bảo vệ provenance, không có nghĩa chỉ “thêm trường producer ID”.

Nếu relay publish thành công nhưng `markPublishedConditionally` lỗi, lần chạy sau có thể gửi lại. Consumer phải idempotent. Không xóa hoặc đánh dấu đã publish **trước** khi broker xác nhận theo contract.

### Khóa service và vận hành

- Credential producer riêng cho mỗi service, environment, workload.
- TLS/mTLS hoặc cơ chế broker hỗ trợ để xác thực peer và bảo vệ kênh.
- ACL write chỉ topic cần, không grant quyền admin toàn broker.
- Quản lý secret trong secret manager, rotate, không ghi ra log.
- Khi service account bị compromise, revoke credential, kiểm tra message đã publish và đối soát state.
- Giám sát topic ACL drift, producer principal lạ, volume bất thường và event schema không hợp lệ.

Producer vẫn là **service**, kể cả khi bản ghi outbox chứa `initiatedBy=user-an`.

## 12. Consumer ingress: xác minh nguồn trước khi chạy handler

Consumer thường nhận dữ liệu qua adapter:

```ts
async function onBrokerRecord(record: BrokerRecord) {
  const incoming = await verifiedMessageIngress.accept(record, {
    expectedTopic: "invoice.export.commands",
    expectedEventType: "invoice.export.requested",
    requiredSchemaVersion: 1,
    allowedPublishers: ["svc-invoice-relay"],
  });
  if (!incoming) {
    await quarantineInvalidRecord(record);
    return;
  }

  const decision = authorizeProducer({
    provenance: incoming.verifiedProvenance,
    claimedEvent: incoming.event,
  });
  if (decision.effect !== "PERMIT") {
    await recordDeniedMessageSafely(incoming, decision.reason);
    return;
  }

  await handleExportRequestedUseCase(incoming.event, {
    authenticatedProducer:
      incoming.verifiedProvenance.producer.principalId,
    receivedAtMs: Date.now(),
  });
}
```

**Không có thư viện `verifiedMessageIngress` mặc định được giả định ở đây**; đội triển khai phải tạo hoặc cấu hình một adapter **thật sự xác minh** nguồn bằng signed envelope, authenticated gateway hoặc trust policy broker cụ thể. Nếu chỉ dựng `verifiedProvenance` bằng cách copy từ JSON, ví dụ đã bị vô hiệu.

### Schema validation là cần nhưng chưa đủ

Hãy validate:

- Event type/version cho handler; không cho unknown type tự chạy.
- IDs, tenant ID, tài nguyên và format có dạng hợp lệ, giới hạn độ dài.
- Event size, số field, cấu trúc nested, kiểu dữ liệu và encoding.
- Không có duplicate ambiguous fields, prototype pollution hay deserialization không an toàn.
- Timestamp, version, job ID có hợp đồng semantics.
- Không chạy code do payload mô tả, không chấp nhận callback URL tùy ý để tránh SSRF hoặc exfiltration nếu không có kiểm soát riêng.

Một JSON đúng schema có thể vẫn chứa `tenantId=B`, `invoiceId=I-99` trái quyền. **Business authorization phải tiếp tục**.

### Một lưu ý quan trọng về quyền tiêu thụ

Consumer có quyền **read** từ topic không tự được phép đọc mọi dữ liệu và thực thi mọi side effect trong DB. Consumer service nên dùng database role tối thiểu, tenant scoping và action-specific PDP. Nếu một service có superuser DB quyền rộng để tiện xử lý, mỗi event giả hoặc sai scope càng nguy hiểm.

## 13. Consumer PEP: đối chiếu job thực và quyền use-time

Đối với `invoice.export.requested`, consumer phải ràng message với **job đã được API tạo hợp lệ**:

```text
event.jobId = J-17
event.tenantId = A
event.invoiceId = I-10
event.initiatedBy = An
event.resourceVersion = 8
         |
         v
DB export_jobs(J-17, A, I-10, initiatedBy=An, invoiceVersion=8)
         |
         v
DB invoices(I-10, tenant=A, current status/version/classification)
         |
         v
Policy: action invoice.export còn được phép không?
         |
         v
Claim job theo state/version; xuất dữ liệu đúng scope
```

Một job ID có thể khó đoán nhưng **không là bearer permission**. Nếu event khai `initiatedBy=admin-B` trong khi job thật do An tạo, phải Deny/quarantine, không sửa người khởi tạo trong DB cho khớp event.

### 13.1. Hàm quyết định dựa trên dữ liệu tin cậy

```ts
type ExportJob = {
  id: string;
  tenantId: string;
  invoiceId: string;
  initiatedBy: string;
  invoiceVersion: number;
  status: "queued" | "processing" | "completed" |
          "denied" | "failed" | "cancelled";
  expiresAtMs: number;
  version: number;
};

type TrustedMembership = {
  principalId: string;
  tenantId: string;
  active: boolean;
  allowedProjectIds: readonly string[];
  permissions: readonly string[];
};

type WorkerDecision =
  | { effect: "PERMIT"; reason: "JOB_EXECUTION_ALLOWED" }
  | { effect: "DENY"; reason: string };

function authorizeExportJob(input: {
  event: ExportRequestedEnvelope;
  job: ExportJob | null;
  invoice: Invoice | null;
  initiatorMembership: TrustedMembership | null;
  nowMs: number;
}): WorkerDecision {
  const { event, job, invoice, initiatorMembership, nowMs } = input;

  if (!job || !invoice || !initiatorMembership ||
      !Number.isSafeInteger(nowMs) || nowMs <= 0) {
    return { effect: "DENY", reason: "TRUSTED_DATA_UNAVAILABLE" };
  }

  if (job.tenantId !== invoice.tenantId ||
      event.tenantId !== job.tenantId ||
      event.invoiceId !== job.invoiceId ||
      event.jobId !== job.id ||
      event.initiatedByPrincipalId !== job.initiatedBy ||
      event.resourceVersion !== job.invoiceVersion ||
      event.payload.format !== "pdf") {
    return { effect: "DENY", reason: "EVENT_JOB_RESOURCE_MISMATCH" };
  }

  if (initiatorMembership.principalId !== job.initiatedBy ||
      initiatorMembership.tenantId !== invoice.tenantId ||
      !initiatorMembership.active ||
      !initiatorMembership.allowedProjectIds.includes(invoice.projectId) ||
      !initiatorMembership.permissions.includes("invoice.export")) {
    return { effect: "DENY", reason: "INITIATOR_AUTHORITY_REVOKED" };
  }

  if (job.status !== "queued" || job.expiresAtMs <= nowMs ||
      invoice.status !== "approved" ||
      invoice.classification === "restricted" ||
      invoice.version !== job.invoiceVersion) {
    return { effect: "DENY", reason: "JOB_STATE_OR_RESOURCE_CHANGED" };
  }
  return { effect: "PERMIT", reason: "JOB_EXECUTION_ALLOWED" };
}
```

Ở đây chọn **use-time authorization**: người khởi tạo phải còn quyền xuất lúc worker chuẩn bị thực thi. Một hệ thống khác có thể thiết kế **task-specific delegated grant** độc lập, có scope/hạn dùng/thu hồi rõ; nếu vậy policy phải dựa trên grant đó, không ngầm giữ Permit cũ từ thời enqueue.

**Phân biệt trạng thái duplicate:** event lặp cho job `completed` không nhất thiết là tấn công, nhưng không được thực hiện export lần hai. Consumer cần xử lý idempotent: ACK/skip theo contract, audit duplicate, không ghi “authorization denied” như lỗi của user nếu chỉ là phát lại hợp lệ.

### 13.2. Consumer handler trong transaction

```ts
async function handleExportRequestedUseCase(
  event: ExportRequestedEnvelope,
  trusted: { authenticatedProducer: string; receivedAtMs: number },
) {
  if (trusted.authenticatedProducer !== "svc-invoice-relay") {
    return rejectAndAudit("PRODUCER_NOT_ALLOWED");
  }

  // Những biến selector lấy từ event vẫn phải kiểm tra với DB thật.
  return db.transaction(async (tx) => {
    const job = await tx.exportJobs.findScopedForUpdate({
      tenantId: event.tenantId, jobId: event.jobId,
    });
    if (!job) return rejectAndAudit("JOB_NOT_FOUND");

    // Consumer phải idempotent khi broker phát lại event.
    if (job.status === "completed" || job.status === "processing") {
      return { result: "ALREADY_HANDLED" };
    }

    const invoice = await tx.invoices.findScopedForUpdate({
      tenantId: job.tenantId, id: job.invoiceId,
    });
    const initiatorMembership =
      await tx.memberships.findVerifiedForInvoiceExport({
        tenantId: job.tenantId,
        principalId: job.initiatedBy,
        invoiceId: job.invoiceId,
      });

    const decision = authorizeExportJob({
      event, job, invoice, initiatorMembership,
      nowMs: trusted.receivedAtMs,
    });
    if (decision.effect !== "PERMIT") {
      await tx.exportJobs.markDeniedIfQueued({
        tenantId: job.tenantId, jobId: job.id,
        expectedVersion: job.version,
        reasonCode: decision.reason,
      });
      await tx.audit.insertExportDenied({
        producerId: trusted.authenticatedProducer,
        eventId: event.eventId,
        jobId: job.id,
        tenantId: job.tenantId,
        reasonCode: decision.reason,
      });
      return { result: "DENIED" };
    }

    // Claim atomically; không thực hiện render/file I/O dài
    // khi vẫn giữ transaction mở.
    const updated = await tx.exportJobs.claimConditionally({
      tenantId: job.tenantId,
      jobId: job.id,
      expectedVersion: job.version,
      expectedStatus: "queued",
      expectedInvoiceVersion: invoice!.version,
    });
    if (updated !== 1) throw new Error("JOB_CONFLICT");

    await tx.audit.insertExportClaimed({
      producerId: trusted.authenticatedProducer,
      originalActorId: job.initiatedBy,
      tenantId: job.tenantId,
      invoiceId: job.invoiceId,
      jobId: job.id,
      eventId: event.eventId,
    });
    await tx.outbox.insertScopedRenderTask({
      tenantId: job.tenantId,
      jobId: job.id,
      invoiceId: job.invoiceId,
      invoiceVersion: invoice!.version,
      originalActorId: job.initiatedBy,
    });
    return { result: "CLAIMED" };
  });
}
```

Đây là **pseudocode**, không phải thiết kế xử lý lỗi hoàn chỉnh. `rejectAndAudit` không nên ghi dữ liệu bên ngoài transaction theo cách có thể gây kết quả commit sai, và phải phân biệt malformed/malicious event với job đã xử lý xong. Với đường Deny, nếu `markDeniedIfQueued` trả 0 vì conflict, cần xử lý lại/rollback phù hợp, không ghi kết quả sai.

**Ranh giới tiếp theo:** render worker nhận `insertScopedRenderTask` vẫn phải xác minh task token/lease, job state, tenant, version và chính sách use-time **trước khi truy cập file/dữ liệu nhạy cảm**, hoặc dùng một snapshot đã được phê duyệt và bảo vệ theo contract. Đừng coi `processing` là Permit vĩnh viễn, vì quyền có thể bị revoke trong lúc render. Với export dài, dùng checkpoint, scope-bound short-lived lease và kiểm tra trước khi phát URL/download thay vì giữ một database transaction mở hàng phút.

### Nếu trạng thái không xác định?

Khi membership store/DB/PDP lỗi, không gửi file. Phân biệt:

- **PERMISSION_DENIED:** đủ thông tin và policy từ chối; ghi trạng thái/job phù hợp.
- **TRANSIENT_UNAVAILABLE:** chưa thể xác minh; retry có giới hạn, không đánh dấu user vi phạm.
- **MALFORMED/UNTRUSTED_EVENT:** cách ly/quarantine hoặc DLQ theo chính sách; không retry vô hạn.
- **CONFLICT/DUPLICATE:** làm lại an toàn hoặc bỏ qua theo idempotency, không lặp side effect.

Không có nhánh nào nên biến lỗi xác minh thành `allow=true`.

## 14. Event “đã xảy ra” và message “hãy làm”: khác điểm ủy quyền

Ví dụ `invoice.approved` được phát **sau khi** `approve` commit. Nó là **sự kiện nghiệp vụ**; consumer có thể cập nhật read model hoặc gửi notification dựa trên một sự kiện có provenance hợp lệ.

Ngược lại, `invoice.approve.requested` hoặc `payment.execute.requested` yêu cầu side effect nhạy cảm. Không nên thực hiện approve/transfer funds dựa vào event claim `actorRole=approver`. Phải có:

- Actor/initiator đã xác thực ở nguồn.
- Quyền approve/execute cho **invoice/payment cụ thể**, tenant, amount và trạng thái.
- Maker-checker, approval revision và hạn mức khi cần.
- Job/request record có bằng chứng commit/authorization đúng scope.
- Idempotency để không chuyển tiền hai lần do at-least-once delivery.

Một consumer xử lý `invoice.approved` cũng phải phân biệt việc **tin một fact được service có thẩm quyền phát** với **thực hiện side effect mới đòi quyền riêng**, ví dụ tự cấp role quản trị hoặc thanh toán. Event nguồn đúng chưa tự cho phép mọi hành động phía sau.

### Event không được làm thay đổi chính sách bằng tên gọi

Nếu attacker phát `user.role.granted` trực tiếp, một consumer đồng bộ role mà tin payload có thể cấp admin. Consumer chỉ nên chấp nhận event từ **authoritative identity service**, đối chiếu grant record/version và policy cần thiết, không lấy string “granted” làm bằng chứng cấp quyền.

## 15. Multi-tenant và object-level authorization khi publish/consume

Một producer chuyên xử lý tenant A có thể dùng credentials riêng theo tenant; hoặc một service đa tenant có một identity chung và scope được xác minh tại API. Dù mô hình nào, phải kiểm tra **tenant trong resource thật**.

| Trường hợp | Quyết định an toàn |
| --- | --- |
| Event A/I-10 khớp job A/I-10 | Có thể tiếp tục đến PDP |
| Event A/I-10 nhưng job DB thuộc B | DENY/quarantine |
| Event A/I-10 nhưng invoice thật ở B | Không được xuất invoice B |
| Event A/I-10, actor đã rời A | DENY theo use-time policy của ví dụ |
| Event A/I-10, worker service có DB access toàn hệ thống | Vẫn phải giới hạn truy vấn và action |
| Producer A phát vào topic B | Broker/topic ACL hoặc ingress policy DENY |
| Tenant A/B cùng có invoice ID I-10 | Bắt buộc dùng `(tenant_id, invoice_id)` |
| Event của A chứa `callbackUrl` tới domain lạ | Không gọi URL nếu không có allowlist/SSRF policy |
| Event A được đưa sang B qua bridge | Revalidate provenance, scope, bridge identity và sharing policy |
| Cross-tenant sharing là tính năng hợp lệ | Cần hợp đồng chia sẻ, consent, classification và audit riêng |

### Topic-per-tenant hay shared topic?

- **Topic-per-tenant:** có thể hỗ trợ cô lập hạ tầng và ACL theo tenant, nhưng tăng số topic, cấu hình và vận hành. Vẫn cần kiểm tra `tenantId` ở event và DB.
- **Shared topic:** dễ vận hành hơn, yêu cầu consumer xử lý tenant isolation rất chặt; broker ACL thường không biết object nào trong payload.
- **Partition key theo tenant:** giúp phân phối/thứ tự tương đối, **không** cung cấp authorization.
- **Consumer group:** kiểm soát subscription/offset, **không** quyết định user nào được xem invoice nào.

Không có một lựa chọn topic layout nào thay thế được object-level/tenant-level checks trong use case.

## 16. Replay, duplicate, ordering và idempotency

Messaging systems thường có **at-least-once delivery** và message có thể đến lại khi consumer crash, timeout hoặc operator replay DLQ. Đừng gắn chính sách sai rằng “mọi eventId đã thấy lần hai đều là attacker”; cũng đừng xử lý side effect hai lần.

### Idempotency là kiểm soát nghiệp vụ, không chỉ chống replay

Ví dụ:

```text
E-501: invoice.export.requested, job J-17
Lần 1: worker claim J-17 -> completed, file được tạo
Lần 2: broker redeliver E-501
=> trả ALREADY_HANDLED, không tạo file lần hai
```

Có thể dùng:

- Unique `(consumerName, eventId)` cùng transaction của side effect DB.
- Invariant `jobId` và state machine `queued → processing → completed/denied`.
- Idempotency key ở downstream (email, storage, payment) theo **business operation**, không chỉ broker event ID.
- Conditional update theo tenant/job/version, không update chỉ theo ID.
- Replay operator có scope, action và audit riêng.

**Quan trọng:** một consumer có thể nhận hai event khác ID cho **cùng job**; unique eventId thôi chưa đủ. Ngược lại, một event có thể kích hoạt nhiều consumer; idempotency cần chia theo **consumer/side effect**.

### Thứ tự và event cũ

```text
E-100: user An được cấp report.export
E-101: quyền An bị revoke
E-100 đến consumer sau E-101
```

Không được dùng thứ tự nhận như bằng chứng quyền hiện tại. Broker có thể chỉ bảo đảm ordering **trong một partition/key nhất định**, không xuyên các topic/consumer. Khi xử lý permission snapshots, cần version/authorization epoch, sequence hoặc kiểm tra nguồn sự thật hiện hành.

Nếu event chứa `resourceVersion=8` mà DB đã sang version 9, policy phải quyết định Deny, reconcile hoặc xử lý lại từ snapshot đáng tin; không tự overwrite version mới.

### Signature và replay

Một event có chữ ký hợp lệ vẫn có thể bị **phát lại**. Cần idempotency/nonce/sequence/expiry theo tính chất event. Với event bền vững được lưu trữ/replay hợp lệ, expiry của signature phải được thiết kế khác các lệnh nhạy cảm tức thời; không áp một TTL ngắn khiến replay nghiệp vụ hợp lệ không thể hoạt động rồi tắt xác minh trong lúc khẩn cấp.

## 17. Revoke producer, quyền nguồn và xử lý backlog

Có **hai loại thu hồi** khác nhau:

1. **Producer revocation:** service `svc-invoice-relay` bị thu hồi credential hoặc topic write ACL. Từ thời điểm hiệu lực, broker/ingress không được chấp nhận publish từ identity đó.
2. **Business authorization revocation:** user An bị rút `invoice.export` hoặc grant trên I-10. Worker không được tiếp tục dựa vào quyền cũ nếu policy yêu cầu kiểm tra tại use-time.

Một producer credential bị revoke không nhất thiết làm mọi event **đã được phát hợp lệ trong lịch sử** trở thành sai. Cần chính sách xử lý backlog: event nguồn hợp lệ trước mốc revoke, event bị nghi giả mạo trong cửa sổ compromise, và job có quyền hiện tại.

Ngược lại, nếu service producer bị compromise, có thể phải:

- Dừng producer credential và writer ACL.
- Quarantine các event trong khoảng nghi ngờ, không cho consumer tự replay.
- Đối chiếu từng event với outbox/DB canonical và audit.
- Rotate key, cập nhật trust registry và policy version.
- Rà soát hậu quả đã thực thi và xử lý khắc phục theo quy trình.

### Cache và quyền sau revoke

Một worker cache `actorCanExport(An,I-10)=true` từ lúc enqueue không được giữ vô thời hạn. Dùng TTL, invalidation, epoch, recheck hoặc task capability có thời hạn hợp đồng. Khi auth service lỗi, **không fallback** sang event claim `authorized=true`.

## 18. DLQ, retry và bridge không được phá provenance

**Dead Letter Queue (DLQ)** giúp xử lý bản tin lỗi, nhưng nếu hệ thống cho operator thay payload rồi phát lại dưới identity có đặc quyền, nó có thể trở thành đường bypass.

| Luồng | Rủi ro | Kiểm soát |
| --- | --- | --- |
| Retry tự động | Chạy side effect lặp | Job state/idempotency |
| DLQ replay | Replay operator sửa tenant/resource/initiator | Chữ ký/provenance và scope review |
| Event bridge A → B | Metadata producer bị mất/ghi đè | Trust contract và verify lại |
| Stream processor tạo event mới | Mạo nhận original publisher | Giữ current producer + causation/origin |
| Migration/backfill | Phát event lịch sử như command live | Policy backfill riêng, dry-run, hạn mức |
| Schema transformation | Rơi mất tenant/resourceVersion | Reject thiếu field critical |
| Test publisher dùng topic production | Test message có side effect thật | Environment isolation và topic ACL |
| Operator replay tất cả DLQ | Hàng loạt payment/export/email lặp | Quorum/approval, scope, audit, idempotency |

Nếu replay từ DLQ với **event mới**, phải quyết định đây là **cùng business operation** hay một yêu cầu mới có authorization riêng; không tự reset `jobId` hoặc `eventId` để bypass dedup.

## 19. Audit producer và consumer: phải tách decision với outcome

Một record audit khi API tạo job:

```json
{
  "eventType": "EXPORT_REQUEST_COMMITTED",
  "actorPrincipalId": "user-an",
  "tenantId": "tenant-A",
  "invoiceId": "I-10",
  "jobId": "J-17",
  "eventId": "evt-501",
  "action": "invoice.export.request",
  "policyDecision": "PERMIT",
  "businessOutcome": "JOB_QUEUED",
  "requestId": "req-907"
}
```

Một record khi relay publish:

```json
{
  "eventType": "MESSAGE_PUBLISHED",
  "producerPrincipalId": "svc-invoice-relay",
  "sourceService": "invoice-api",
  "topic": "invoice.export.commands",
  "messageEventId": "evt-501",
  "tenantId": "tenant-A",
  "publishOutcome": "BROKER_ACK",
  "policyVersion": "producer-acl-v3"
}
```

Một record khi consumer xử lý:

```json
{
  "eventType": "MESSAGE_CONSUMPTION_DECIDED",
  "consumerPrincipalId": "svc-export-worker",
  "verifiedProducerPrincipalId": "svc-invoice-relay",
  "originalActorPrincipalId": "user-an",
  "tenantId": "tenant-A",
  "invoiceId": "I-10",
  "jobId": "J-17",
  "messageEventId": "evt-501",
  "decision": "DENY",
  "reasonCode": "INITIATOR_AUTHORITY_REVOKED",
  "businessOutcome": "NO_EXPORT",
  "policyVersion": "export-job-v4"
}
```

**Không ghi producer đã được xác minh** chỉ bằng cách copy trường `producerPrincipalId` của payload. Trường `verifiedProducerPrincipalId` phải đến từ chứng cứ ingress/verification thực; nếu không có chứng cứ, ghi trạng thái **UNVERIFIED** và từ chối theo policy.

### Những gì audit phải chứng minh

- Broker/ingress **xác thực principal publish** bằng cách nào, trong environment nào.
- Producer được phép topic/event type đó theo policy version nào.
- Ai là original initiator, service/emitter và relay; dữ liệu nào chỉ là claim.
- Event ID, job ID, correlation/causation ID và tenant/resource đã xác minh.
- Consumer đã thực thi action nào, trên resource/version nào.
- Decision (Permit/Deny/Indeterminate) **khác** business outcome (queued/claimed/committed/failed).
- Retry, duplicate, DLQ/replay hoặc event bị quarantine được xử lý thế nào.
- Khi user/producer bị revoke, message đã xử lý theo contract nhất quán nào.

Không log access token, producer secret, chữ ký key material, cookie, full invoice, dữ liệu tài khoản ngân hàng hoặc payload nhạy cảm chỉ để debug. Audit cũng cần quyền đọc theo tenant và vai trò; metadata sự kiện có thể nhạy cảm dù không chứa body.

## 20. Các lỗ hổng thường gặp

| Lỗi | Tác động | Cách phòng ngừa |
| --- | --- | --- |
| Dùng `message.producerId` tự khai | Attacker mạo danh service | Verified producer from channel/envelope |
| Tin broker record header là authenticated principal | Header spoofing | Trusted ingress/signature/ACL trust contract |
| Broker xác thực được thì tin mọi event payload | Service compromise/mis-scoped action | Schema + tenant/object/business PDP |
| Mọi service dùng chung broker credential | Không truy được nguồn và khó revoke | Per-service credentials, least privilege |
| Producer có wildcard write toàn broker | Event giả trên topic nhạy cảm | Narrow topic ACL và event-type ingress policy |
| User role được map trực tiếp thành topic write | User bypass HTTP API | Publish chỉ qua server use case |
| Client gửi `initiatedBy=admin` | Forged business actor | Actor từ authenticated principal và outbox |
| Service relay dùng user bearer token dài hạn | Credential leak/stale audience | Dedicated producer identity |
| Chỉ kiểm tra `tenantId` trong payload | Cross-tenant resource leak | Canonical job/resource DB + scoped query |
| Topic-per-tenant được coi là đủ authz | Producer vẫn có thể ghi sai payload | Tenant binding ở consumer |
| Event type do payload chọn gọi handler tùy ý | Gây side effect ngoài role | Event registry/allowlist |
| `invoice.approved` được phát trước commit | Consumer tin fact chưa xảy ra | Transactional outbox |
| Event có `authorized=true` | Worker bỏ PDP | Use-time policy/job evidence |
| Consumer dùng service DB superuser mọi tenant | Confused deputy | Least privilege + service PEP |
| Retry tạo hai payment/file/email | Duplicate side effects | Job-state + idempotency |
| Chỉ dedup eventId, quên jobId | Hai event khác ID làm cùng tác vụ | Business-operation uniqueness |
| Replay event cũ ghi đè state mới | Stale authorization/TOCTOU | Version/epoch/state checks |
| ACL user revoke nhưng worker cache Permit | Quyền cũ tiếp tục hiệu lực | Recheck/fence/lease TTL |
| Outbox consumer tin jobId bất kỳ | Job substitution | Bind event/tenant/job/initiator/resource |
| DLQ replay không qua policy | Operator inject elevated command | Authz replay actor, provenance, audit |
| Bridge thay producer thành identity gốc | Lịch sử sai, có thể tạo trust giả | Record current producer và origin riêng |
| Chỉ audit original actor, quên producer | Không biết service nào phát | Audit multi-principal |
| Broker/DB/PDP timeout thì cho chạy | Fail-open | Không xử lý side effect khi thiếu chứng cứ |
| Signature chỉ ký payload, không ký tenant/action | Tráo security claims | Integrity toàn bộ authz-critical envelope |
| Tin signed event là con người đã approve | Nhầm service attestation với human approval | Approval evidence/SoD riêng |
| Message chứa raw JWT/PIN/secret | Rò credential trong queue/log/DLQ | Reference, scoped task grants, data minimization |

## 21. Kiểm thử Message producer identity

Fixture:

```text
Tenant A:
  An: active member P-10, có invoice.export I-10
  Bình: active viewer P-10, KHÔNG có invoice.export
  Mai: former exporter, quyền đã bị revoke
  I-10: tenant A/P-10, approved, internal, version 8
  I-20: tenant A/P-20, approved, internal, version 6
Tenant B:
  Hà: admin tenant B
  I-10: tenant B/P-30, approved (ID hiển thị trùng A)

Broker:
  svc-invoice-relay: write invoice.export.commands
  svc-notifier: write notification.jobs, không write invoice.export.commands
  svc-export-worker: read invoice.export.commands, không write invoice events

Job J-17:
  tenant=A, invoice=I-10, initiatedBy=An, version=8,
  status=queued, chưa hết hạn

Event E-501:
  producer claim=svc-invoice-relay, tenant=A,
  invoice=I-10, job=J-17, initiatedBy=An, version=8
```

| # | Tình huống | Kỳ vọng |
| --- | --- | --- |
| 1 | Producer relay được xác thực, topic/type đúng, job khớp | Qua producer policy, tiếp tục business PDP |
| 2 | Anonymous producer publish protected topic | Broker/ingress DENY |
| 3 | `svc-notifier` publish invoice export command | DENY dù payload khai relay |
| 4 | Header `X-Producer=svc-invoice-relay` tự gửi | Không chứng minh producer |
| 5 | Envelope claim producer khác verified principal | DENY/quarantine |
| 6 | Producer staging phát topic production | DENY theo environment |
| 7 | Producer hợp lệ gửi event type không cho phép | DENY |
| 8 | Producer hợp lệ gửi invoice thuộc tenant B trái job A | DENY |
| 9 | I-10/A và I-10/B trùng ID | Chỉ tra đúng tenant, không xuất B |
| 10 | Event khai `initiatedBy=admin-B` nhưng job An | DENY |
| 11 | Event khai `jobId=J-99` không tồn tại | Reject, không tạo job mới |
| 12 | Event chứa `authorized=true` | Bỏ qua; vẫn dùng PDP |
| 13 | User Bình không có export cố gọi API tạo job | DENY, không có outbox success |
| 14 | User An đổi `producerServiceId` trong body | Reject field, không tăng quyền |
| 15 | User An đổi `tenantId=B` trong body | Không ghi event B |
| 16 | User An được export I-10/A | Tạo job+outbox cùng transaction |
| 17 | Outbox insert bắt buộc thất bại | Rollback job và audit commit |
| 18 | DB commit thành công, relay tạm không kết nối broker | Retry từ outbox, không mất intent |
| 19 | Relay publish xong, lỗi markPublished | Có thể gửi lại; consumer idempotent |
| 20 | Hai event ID khác nhau cho J-17 | Job xử lý tối đa một lần theo business key |
| 21 | Redelivery E-501 sau completed | ACK/skip, không tạo file lần hai |
| 22 | E-501 khi J-17 đang processing | Không start lại job |
| 23 | Mai mất quyền export trước worker chạy | DENY theo use-time policy |
| 24 | Initiator đã inactive/rời tenant A | DENY |
| 25 | Invoice chuyển từ P-10 sang P-20 | Không dùng scope cũ |
| 26 | Invoice version từ 8 thành 9 sau enqueue | Không xuất bản 9 bằng phép duyệt bản 8 |
| 27 | Invoice bị cancel/deleted | DENY/không phát file |
| 28 | Invoice classification chuyển restricted | DENY theo policy ví dụ |
| 29 | Job đã hết hạn | Không dùng event cũ để xuất |
| 30 | Event thiếu `initiatedBy` | Reject schema, không suy admin mặc định |
| 31 | Event thiếu tenantId | Reject/không fallback sang default tenant |
| 32 | JSON có field bất thường hoặc payload quá lớn | Validate/reject không crash |
| 33 | Producer signature sai | Không chấp nhận provenance |
| 34 | Signature từ key không có trong trusted registry | Reject, không tải key tùy ý |
| 35 | Signature đúng nhưng event trỏ job khác | Business PDP DENY |
| 36 | JWT của người dùng trong message hết hạn | Không dựa vào raw JWT làm policy evidence |
| 37 | Producer credential đã revoke | Không publish tiếp sau mốc hiệu lực |
| 38 | Event phát trước revoke producer nhưng backlog còn | Xử lý theo trust policy, không suy mặc định tất cả sai |
| 39 | Producer compromised trong cửa sổ nghi vấn | Quarantine/reconcile với DB |
| 40 | Broker không có producer principal metadata per record | Không dùng header tự khai làm verified |
| 41 | Cross-tenant bridge làm mất tenant binding | DENY nếu không xác minh lại |
| 42 | DLQ operator sửa `invoiceId` rồi replay | Không bỏ source integrity và job checks |
| 43 | Replay command thanh toán đã completed | Không thi hành lần hai |
| 44 | Event cũ đến sau quyền revoke event mới | Version/epoch chặn dùng quyền cũ |
| 45 | Worker có DB superuser và event sai tenant | Service PDP/scoped query vẫn DENY |
| 46 | Worker không xác minh resource parent/project | Negative test bắt BOLA |
| 47 | Event hợp lệ nhưng event type là `user.role.granted` sai publisher | DENY; chỉ authoritative source |
| 48 | Consumer thiếu quyền topic read | Broker không cho đọc |
| 49 | Event của service thật nhưng không có matching outbox | Không mặc định Permit |
| 50 | Trusted ingress timeout | Fail closed, không xử lý dữ liệu |
| 51 | Membership service timeout | Không tự coi actor active |
| 52 | PDP trả INDETERMINATE | Không tạo export |
| 53 | Output file lưu với key của tenant khác | Storage scope check ngăn rò |
| 54 | Signed URL được phát sau revocation | Kiểm tra lại quyền/lease trước cấp |
| 55 | Audit chỉ ghi service, thiếu original actor | Test phát hiện thiếu provenance |
| 56 | Audit chỉ ghi original actor, thiếu producer | Test phát hiện thiếu technical source |
| 57 | Consumer ghi `COMPLETED` khi render thất bại | Audit/business outcome phải đúng |
| 58 | Topic writer ACL bị thêm wildcard | Config test phát hiện mở rộng quyền |
| 59 | Test publisher staging dùng production broker | Environment policy DENY |
| 60 | Worker xử lý direct message từ public client | Broker/ingress/trust boundary phải chặn |

### Pseudocode kiểm thử tích hợp

```ts
test("không tin producer ID do client tự khai", async () => {
  const message = fakeRecord({
    topic: "invoice.export.commands",
    headers: { "x-producer": "svc-invoice-relay" },
    body: validLookingExportEvent("J-17"),
    // Nguồn thực không có authenticated producer.
    verifiedPeer: null,
  });

  const result = await exportConsumer.consume(message);

  expect(result).not.toBe("EXPORT_COMPLETED");
  expect(await exports.fileExists("A", "J-17")).toBe(false);
});

test("event source hợp lệ không cho xuất invoice sai tenant",
  async () => {
    const event = signedByAuthorizedRelay({
      eventId: "E-evil", tenantId: "B",
      invoiceId: "I-10", jobId: "J-17",
      initiatedByPrincipalId: "user-an",
    });
    const result = await exportConsumer.consume(event);

    expect(result).not.toBe("EXPORT_COMPLETED");
    expect(await exports.fileExists("B", "J-17")).toBe(false);
  }
);

test("producer permission không thay business authorization",
  async () => {
    await revokeExportPermission("user-an", "A", "I-10");
    const event = signedByAuthorizedRelay(
      validLookingExportEvent("J-17"),
    );

    await exportConsumer.consume(event);

    expect(await exports.fileExists("A", "J-17")).toBe(false);
    expect(await jobs.status("A", "J-17")).not.toBe("completed");
  }
);

test("at-least-once delivery không tạo file hai lần", async () => {
  const event = signedByAuthorizedRelay(
    validLookingExportEvent("J-17"),
  );

  await exportConsumer.consume(event);
  await exportConsumer.consume(event);

  expect(await exports.successCount("A", "J-17")).toBe(1);
});

test("API bị DENY không tạo job và outbox event", async () => {
  const res = await api.post("/tenants/A/invoices/I-10/export")
    .asUser("user-binh")
    .withBody({ format: "pdf" });

  expect(res.status).not.toBe(202);
  expect(await jobs.countNewFor("user-binh", "I-10")).toBe(0);
  expect(await outbox.countNew("invoice.export.requested", "I-10"))
    .toBe(0);
});

test("relay lỗi giữa ACK và mark published vẫn an toàn",
  async () => {
    await outboxRelay.publishThenSimulateCrash("E-501");
    await outboxRelay.retry("E-501");

    expect(await exports.successCount("A", "J-17"))
      .toBeLessThanOrEqual(1);
  }
);
```

Đây là **pseudocode test**: `signedByAuthorizedRelay` phải mô phỏng/chạy cơ chế xác minh thực chứ không chỉ gán `verified=true`; test broker ACL, identity và network boundary cần môi trường integration có cấu hình broker đúng. Unit test hàm PDP đơn lẻ không phát hiện sai ACL hoặc header spoofing trên đường thật.

## 22. Bài tập: công ty nhiều tenant có sự kiện cấp role admin

Hệ thống:

```text
Web -> Identity API -> Auth DB + outbox
                     -> Identity Relay -> Broker
Broker -> Role Projection Worker
       -> Audit Worker
```

Chính sách:

- `user.role.grant_admin` yêu cầu security admin có scope đúng tenant và **maker-checker** khi cấp role nhạy cảm.
- Chỉ `identity-api` sau commit grant hợp lệ mới được phát `user.admin_role.granted`.
- Relay publish bằng service identity `svc-identity-relay`; không mang token người yêu cầu.
- Consumer role projection phải đối chiếu grant record, user đích, tenant, role và version.
- Admin ở tenant A không được cấp role ở B, kể cả gửi event giả.
- Broker/consumer phải xử lý redelivery, replay/DLQ và audit.

Fixture:

| Đối tượng | Tình trạng |
| --- | --- |
| An | Security admin tenant A |
| Bình | Người đề xuất cấp admin cho Mai/A |
| Chi | Checker độc lập ở A |
| Mai | Người nhận role admin của A |
| Dũng | Security admin ở tenant B |
| Grant G-10 | Mai/A được cấp role theo proposal có approval của Chi |
| Event E-10 | `user.admin_role.granted`, tenant A, grant G-10, publisher relay A |
| Event E-20 | Claim cấp admin cho Dũng/B, không có grant DB hợp lệ |
| `svc-identity-relay` | Topic writer hợp lệ |
| `svc-notifier` | Không có quyền publish role grant event |

**Phân tích:**

| Tình huống | Kết quả gợi ý |
| --- | --- |
| E-10 từ publisher có chứng cứ, DB grant G-10 đúng revision | Có thể update projection nếu hợp đồng cho phép |
| E-10 được phát lại sau khi projection đã cập nhật | Idempotent skip |
| E-10 claim issuer là An nhưng event do notifier phát | Reject producer hoặc truy vấn nguồn; không tin issuer field |
| E-20 không có grant record, dù signature của relay hợp lệ | Không cấp admin theo payload |
| An/A gửi message claim `tenantId=B` | Deny cross-tenant theo nguồn quyền |
| User Bình tự gửi event `user.admin_role.granted` lên broker | Broker/ingress DENY |
| Grant G-10 bị revoke sau event E-10 nhưng E-10 đến muộn | Version/epoch không được khôi phục quyền đã revoke |
| E-10 được replay từ DLQ bằng service khác | Cần xác minh replay actor và provenance/causation |
| Relay credential bị xâm nhập | Revoke, quarantine event nghi vấn và reconcile DB |
| Consumer không có quyền xem trường nhạy cảm của user Mai | Projection/field policy chỉ dùng dữ liệu được phép |

### Câu hỏi 1: Event do identity relay publish có phải là sự đồng ý của Mai?

**Không.** Relay có thể chứng minh mình là technical producer; consent/approval của Mai hoặc checker là **bằng chứng nghiệp vụ riêng**. Service signature không thay chữ ký hoặc quyết định của con người theo policy.

### Câu hỏi 2: Vì sao không thể cho role worker xử lý event bằng superuser DB rồi bỏ PDP?

Vì bất kỳ event giả, trùng, bị sửa hoặc sai tenant nào cũng có thể biến thành **thay đổi quyền thật**. Consumer cần đối chiếu **grant canonical**, actor/approval/scope/revision và trạng thái hiện hành trước khi update projection. Service account chỉ là phương tiện thực thi, không phải giấy phép tự cấp role.

### Bài thực hành thiết kế

Thiết kế bảng `admin_role_grants`, `outbox_events` và `processed_events` với các field tenant, resource, revision, issuer, maker/checker, producer/relay và outcome. Sau đó trả lời:

1. Danh tính nào được lấy từ authentication ở API, danh tính nào từ broker?
2. Khi nào `issuedBy` khác `producerServiceId`?
3. Làm sao bảo đảm một grant bị Deny không có event “role granted”?
4. Làm sao kiểm tra event ID trùng nhưng grant đã bị revoke?
5. Nếu producer signature hợp lệ mà grant DB không có, consumer làm gì?
6. Tenant A và B có cùng `userId` thì dùng namespace/khóa ghép nào?
7. Nếu relay publish thành công rồi crash, làm sao bảo đảm không cấp role hai lần?
8. Những event nào cần audit và chúng chứng minh điều gì?
9. Nếu chỉ dùng topic ACL, thiếu bằng chứng publisher per-event, trust assumption là gì?
10. Làm sao test một message có header `producer=trusted` nhưng được gửi từ service chưa có quyền?

Một thiết kế tốt phải **ràng buộc danh tính nguồn đã xác minh, event type, tenant/object, nguồn quyền được commit và trạng thái hiện hành**, chứ không chỉ kiểm tra trường `producer` hoặc `authorized` trong JSON.

## 23. Checklist áp dụng cho producer và consumer

- [ ] Mỗi publisher dùng service identity riêng, bảo vệ credential và rotate định kỳ.
- [ ] Broker/ingress có authentication và **topic/queue write ACL tối thiểu**.
- [ ] Consumer hiểu rõ mình có hay không có **producer provenance đã được chứng thực từng event**.
- [ ] Header/body `producerId` chỉ được tin sau khi bind với verified publisher hoặc trusted ingress.
- [ ] Event type/schema/version có registry và allowlist; unknown type không chạy handler tùy ý.
- [ ] Original initiator được lấy từ request authentication, không từ client payload.
- [ ] Action nghiệp vụ được authorize ở API trước khi tạo event/job.
- [ ] Outbox và thay đổi business state được commit trong cùng transaction khi cần.
- [ ] Relay publish sau commit và xử lý ACK/retry an toàn.
- [ ] Consumer phân biệt event fact với command yêu cầu side effect.
- [ ] Consumer đối chiếu job/grant/invoice thực theo **tenant và resource ID**.
- [ ] Quyền source/user được kiểm tra theo hợp đồng grant-time hoặc use-time rõ ràng.
- [ ] ACL, RBAC, ABAC, classification, maker-checker và object/field policy không bị bỏ qua.
- [ ] Worker không coi queue payload hoặc service account quyền rộng là Permit.
- [ ] Consumer idempotent theo **eventId lẫn business operation/jobId**.
- [ ] Replay, out-of-order, resource version và revocation được giải quyết bằng state/version/epoch.
- [ ] DLQ/replay/bridge có authz operator, provenance và audit riêng.
- [ ] File/export/payment/email downstream không bị lặp hoặc vượt quyền.
- [ ] Lỗi broker/IAM/PDP/DB không thành Allow; retry có giới hạn và phân loại lỗi.
- [ ] Audit ghi technical producer, original actor, consumer, tenant/object và outcome.
- [ ] Có negative/integration tests cho spoof producer, cross-tenant, wrong job, stale permission và duplicate.

## Ghi nhớ

**Message producer identity** trả lời **service hoặc principal nào thực sự publish một message**, không đồng nghĩa với **user khởi tạo nghiệp vụ** và cũng không tự cấp quyền cho consumer. Cần xác thực producer ở broker/ingress, giới hạn topic/event type theo least privilege và chỉ tin provenance khi được ràng buộc với kênh hoặc envelope có chứng cứ; **header `producer` và payload `authorized=true` không phải bằng chứng**. Đối với mọi message có side effect, server phải kiểm tra **subject–action–resource–context**, tenant, object, grant/job, trạng thái và mốc quyền phù hợp; bảo vệ từ API transaction/outbox đến consumer PEP. Hãy thiết kế **idempotency, version/epoch, revocation, DLQ và audit** cho thực tế giao hàng lặp và bất đồng bộ. Khi không thể xác minh nguồn hoặc quyền thực thi, hệ thống phải **deny by default / fail closed**, không để một event giả hoặc cũ trở thành thao tác trái phép.
