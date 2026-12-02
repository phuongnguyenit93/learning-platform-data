# Queue authorization: Phân quyền producer, consumer và công việc bất đồng bộ

## 1. Queue authorization là gì?

**Queue authorization** là việc kiểm soát ai được **gửi, nhận, quản trị, phát lại hoặc xử lý message** trong hệ thống hàng đợi/sự kiện, đồng thời xác minh một message có được phép gây ra **hành động nghiệp vụ cụ thể** trên đúng tài nguyên và tenant hay không. Đây là hai lớp phân quyền liên quan nhưng **không thay thế nhau**:

1. **Broker-level authorization:** workload có được `publish`, `subscribe`, `consume`, `ack/delete`, `redrive`, `manage` đối với queue/topic/consumer group cụ thể hay không?
2. **Business-level authorization:** request hoặc job chứa message có được phép thực hiện `invoice:approve`, `report:export`, `member:grant-role` trên object thuộc tenant nào, theo danh tính và ngữ cảnh nào, tại thời điểm nào?

Ví dụ SaaS tài chính:

```text
Người dùng u17 (tenant T1)
    |
    | POST /invoices/INV-42/export
    v
API / PEP  --authorize enqueue--> queue report-export
                                        |
                                        v
                            export-worker / consumer
                                        |
                            --authorize execution-->
                                        |
                                        v
                              Invoice INV-42@T1
```

`export-worker` có quyền đọc queue và truy cập dịch vụ lưu trữ không có nghĩa user u17 được export mọi hóa đơn. Ngược lại, u17 được phép export INV-42 cũng **không có quyền gửi message tùy ý vào queue nội bộ**. Producer và consumer cần các quyết định riêng, dựa trên dữ liệu đáng tin và chính sách được định nghĩa rõ.

Bài nằm trong chương **Message và event** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**: củng cố mô hình **subject – action – resource – context**, phân biệt xác thực với quyết định cấp quyền, kết hợp RBAC/ABAC, quyền object/tenant, PEP–PDP–PIP–PAP, quản lý chính sách, kiểm toán và kiểm thử truy cập trái phép.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt quyền broker và quyền nghiệp vụ, giữa **command** yêu cầu hành động với **event** thông báo sự kiện đã xảy ra.
2. Mô hình hóa producer, broker, queue/topic, subscription, consumer group, worker, actor gốc và resource.
3. Thiết kế ACL/IAM theo nguyên tắc **least privilege** cho publish, consume, ack, DLQ, replay và quản trị.
4. Quyết định khi nào cần authorize tại **enqueue**, tại **execution** hoặc dùng một **capability đã được phê duyệt**.
5. Bảo vệ tenant isolation, object permission, field/classification, SoD, MFA, delegation và impersonation xuyên qua message.
6. Xác minh envelope, provenance, routing, hạn dùng, replay và chống confused deputy trong consumer.
7. Kết hợp idempotency, transaction, outbox, retries, DLQ, revoke và audit mà không giả định delivery đúng một lần.
8. Viết code mẫu TypeScript/SQL, kiểm thử các đường bypass và hoàn thiện checklist triển khai.

## 2. Những thành phần chính

| Thành phần | Vai trò | Quyền cần quản lý |
| --- | --- | --- |
| **Producer** | Tạo/gửi command hoặc event | Được gửi loại message nào, tới destination nào |
| **Broker** | Nhận, lưu và chuyển message | ACL/IAM đối với queue, topic, subscription |
| **Queue/topic** | Đích lưu trữ và phân phối | Scope tenant, nhãn dữ liệu, retention, ACL |
| **Subscription/consumer group** | Quan hệ đọc message theo nhóm | Quyền subscribe/read, group membership và offset |
| **Consumer/worker** | Xử lý message và tác động hệ thống | Quyền đọc queue **và** quyền thực thi action |
| **Root actor** | User hoặc service thực sự khởi tạo công việc | Quyền nghiệp vụ tại tenant/object |
| **Acting workload** | Service đang thực thi bước cuối | Workload identity và quyền hệ thống phù hợp |
| **Resource owner service** | Nguồn dữ liệu và điểm ghi có thẩm quyền | Object/tenant/state/field authorization |
| **PDP/PIP** | Đánh giá policy, cung cấp entitlement và context | Quyết định đáng tin với phiên bản và tính nhất quán |
| **DLQ/replay operator** | Xem, phát lại hoặc xóa message lỗi | Đặc quyền quản trị có audit, không mặc định cho producer |

Một message có thể đi qua nhiều service. **Danh tính producer** không nhất thiết là **danh tính người đã yêu cầu công việc**, và cũng không phải **danh tính worker**. Nếu chỉ giữ `userId` trong payload mà không biết ai thực sự phát hành message, consumer có thể bị lừa thực hiện thay một actor không đủ quyền.

## 3. Authentication, broker authorization và business authorization

Ba quyết định độc lập:

```text
1. Authentication:
   Kết nối này là export-api-service đã được xác minh?

2. Broker authorization:
   export-api-service được publish vào queue export-requests@T1?

3. Business authorization:
   Có thể export invoice INV-42 cho actor u17 tại tenant T1,
   theo dữ liệu invoice/membership/policy hợp lệ?
```

| Câu hỏi | Ví dụ kiểm soát | Điều nó **không** chứng minh |
| --- | --- | --- |
| Có kết nối TLS/mTLS/IAM hợp lệ? | `export-worker` đã xác thực với broker | Được duyệt hóa đơn INV-42 |
| Có quyền đọc `export-requests`? | Broker cho `consume` | Message chứa tenant/action hợp lệ |
| Có quyền `invoice:export`? | PDP cho actor u17 | Worker được publish/ack queue bất kỳ |
| Có quyền đọc object? | API cho `invoice:read` | Được export, gửi email hoặc chia sẻ file |
| Message có chữ ký issuer hợp lệ? | Nội dung được nguồn đáng tin phát | Policy người dùng vẫn còn hiệu lực lúc chạy |

**Không dùng network trust thay quyền nghiệp vụ.** Một consumer nằm trong mạng nội bộ hoặc chạy với DB service account rộng vẫn phải kiểm soát action, resource, tenant, ngữ cảnh và giới hạn delegation thích hợp.

## 4. Command khác event: tránh kiểm sai điểm

Phân biệt bản chất message trước khi quyết định nơi authorize:

| Tiêu chí | **Command / job request** | **Event / fact** |
| --- | --- | --- |
| Ý nghĩa | Đề nghị một action **chưa được thực hiện** | Thông báo sự kiện **đã xảy ra** |
| Ví dụ | `ExportInvoiceRequested` | `InvoiceApproved` |
| Ai phát hành? | API/workflow đã kiểm soát producer | Service owner của transaction sau commit |
| Consumer làm gì? | Quyết định có thực thi action không | Xử lý fact theo nhiệm vụ riêng được phép |
| Business authorization | Thường xét yêu cầu enqueue và quyền khi dùng | Xác minh publisher/provenance; consumer authorize side effects mới |
| Replay | Có thể gây action lặp hoặc vượt quyền cũ | Có thể gây duplicate projection/notification |

**Không biến event thành command bằng tên gọi.** `InvoiceApproved` chỉ là fact đáng tin khi **invoice owner service** thật sự đã commit approval hợp lệ và phát event bằng cơ chế có thẩm quyền. Nếu client tự gửi JSON `"type":"InvoiceApproved"` vào broker, tên event không chứng minh invoice đã được duyệt.

Ngược lại, một analytics consumer xử lý event `InvoiceApproved` từ service đáng tin **không nhất thiết phải kiểm tra user approver còn role sau nhiều ngày**: nó đang tái tạo một sự kiện đã commit, không xin phép approver duyệt lần nữa. Tuy nhiên, nếu consumer tạo **side effect mới** (chuyển tiền, công bố file, cấp quyền, gửi thông tin nhạy cảm), hành động mới ấy cần chính sách và thẩm quyền phù hợp.

## 5. Ví dụ xuyên suốt: SaaS hóa đơn đa tenant

Giả định có hai tenant `T1` và `T2`, các đối tượng:

| Actor | Scope | Quyền liên quan |
| --- | --- | --- |
| `u17` | `finance_viewer@T1` | Đọc invoice được phép, không export |
| `u18` | `finance_exporter@T1` | Export invoice cho phép trong T1 |
| `u19` | `finance_approver@T1` | Approve đúng state/hạn mức/MFA/SoD |
| `u90` | `finance_exporter@T2` | Chỉ xuất dữ liệu thuộc T2 |
| `export-api` | Service identity | Nhận request và publish queue export |
| `export-worker` | Service identity | Consume queue và gọi invoice/files service |
| `invoice-service` | Resource owner | Thẩm quyền đối với invoice, policy và state |

| Resource | Tenant | State | Creator |
| --- | --- | --- | --- |
| `INV-42` | T1 | `approved` | `u17` |
| `INV-43` | T1 | `draft` | `u18` |
| `INV-90` | T2 | `approved` | `u90` |

Policy minh họa: chỉ exporter còn membership hợp lệ trong tenant và quyền object được phép mới có thể export invoice `approved`; file export chỉ được công bố cho actor/recipient được phê duyệt. Quyền `invoice:approve` **không** tự có từ quyền `invoice:export`; phê duyệt còn phải xét creator, state, MFA và giới hạn tiền.

## 6. Luồng end-to-end từ HTTP đến queue và file

```mermaid
sequenceDiagram
    actor U as u18 / Browser
    participant A as Export API / PEP
    participant P as PDP + PIP
    participant DB as Invoice DB + Outbox
    participant B as Broker
    participant W as Export Worker
    participant F as File Service / PEP
    U->>A: POST /tenants/T1/invoices/INV-42/export
    A->>P: invoice:request-export, subject u18, object INV-42
    P-->>A: PERMIT / DENY
    alt PERMIT hợp lệ
        A->>DB: Tạo job và outbox với verified actor/tenant
        DB-->>A: Commit
        DB-->>B: Outbox relay publish command
        B-->>W: Deliver ExportInvoiceRequested
        W->>P: Xác minh job/provenance, authorize execution
        P-->>W: PERMIT / DENY
        alt PERMIT tại lúc dùng
            W->>F: Tạo file đúng tenant/object/recipient
            F-->>W: File ID và trạng thái có thẩm quyền
            W->>DB: Commit result/audit
            W-->>B: Ack sau khi xử lý bền vững
        else Không PERMIT
            W->>DB: Ghi denied/cancelled
            W-->>B: Ack theo policy lỗi vĩnh viễn
        end
    else Không PERMIT
        A-->>U: Từ chối; không enqueue
    end
```

Sơ đồ giả định **outbox relay** có cơ chế retry và consumer có idempotency. `Ack` sau khi kết quả được ghi bền vững không chứng minh broker sẽ không gửi lại message; phải xử lý duplicate. File service cần kiểm **scope nghiệp vụ** hoặc một capability được cấp hợp lệ, không chỉ tin rằng caller là export-worker.

## 7. Threat model: actor, queue, worker và trust boundary

Kẻ tấn công có thể là user đăng nhập nhưng thiếu quyền, producer bị chiếm quyền, workload có broker credential quá rộng hoặc thành viên nội bộ nhầm cấu hình. Các điểm cần nhận diện:

```mermaid
flowchart LR
    U["User T1"] -->|"HTTP request"| API["API / PEP"]
    API -->|"publish được phép"| Q["Queue export"]
    X["Producer khác / compromised"] -.->|"forged message?"| Q
    Q -->|"deliver"| W["Worker service identity"]
    W -->|"business action"| S["Invoice / File service"]
    S -->|"object T1/T2"| DB[("Tenant data")]
    P["PDP/PIP"] --> API
    P --> W
    P --> S
```

Các trust boundary quan trọng:

1. **Client → API:** path/body chứa tenant/object/action là đầu vào chưa đáng tin.
2. **API/service → broker:** chỉ producer được phê duyệt có quyền gửi đúng destination/type.
3. **Broker → consumer:** nhận từ broker không có nghĩa nội dung đã được authorize.
4. **Consumer → owner service:** workload credential không thay quyền actor/tenant.
5. **Retry/DLQ → live queue:** redrive là hành động có thể làm sống lại yêu cầu nhạy cảm.
6. **Output → recipient:** xuất file/email/webhook phải giới hạn người nhận và dữ liệu.

## 8. Broker IAM/ACL phải dùng least privilege

Các quyền broker phổ biến, với tên gọi tùy sản phẩm:

| Thao tác | Producer | Consumer | Queue admin / security |
| --- | --- | --- | --- |
| `publish/send` | Chỉ queue/topic thuộc nghiệp vụ | Thường không cần trên input queue | Theo nhiệm vụ |
| `subscribe/receive/read` | Không mặc định | Chỉ queue/group được phân công | Quyền đặc biệt nếu điều tra |
| `ack/delete/commit-offset` | Không cần | Chỉ trong consumer scope | Theo chính sách |
| `create/delete queue/topic` | Không | Không | Hạn chế cho infrastructure automation |
| `change ACL/policy` | Không | Không | Admin độc lập, audit thay đổi |
| `purge` | Không | Không | Đặc quyền nguy hiểm, phê duyệt/audit |
| `DLQ inspect/redrive` | Không | Không mặc định | Operator chuyên trách |
| `decrypt` (nếu có KMS) | Tối thiểu theo luồng | Chỉ dữ liệu cần xử lý | Role phân lập |

**Publish, consume, ack, purge, redrive và policy administration không nên gộp thành một role `queue_admin` cho mọi service.** Một publisher không cần quyền xóa message người khác; consumer không tự được publish `InvoiceApproved` hoặc redrive mọi DLQ.

### Ví dụ policy khái niệm

```yaml
brokerPolicy:
  principals:
    export-api:
      allow: [queue:send]
      resources: [queue:invoice-export-requests]
    export-worker:
      allow: [queue:receive, queue:ack]
      resources: [queue:invoice-export-requests]
    queue-ops:
      allow: [queue:inspect-dlq, queue:redrive]
      resources: [queue:invoice-export-dlq]
      requireApproval: true
  defaultDecision: DENY
```

Đây là **pseudocode**, không phải IAM JSON của Kafka/RabbitMQ/SQS hay cloud cụ thể. Broker có thể dùng ACL topic/group, resource-based policy, IAM role, SASL/mTLS hay các primitive khác. Phải map đúng vào **capability mà hệ thống broker thực tế hỗ trợ**, rồi test trên deployment.

## 9. Queue-level quyền không phải row/object-level quyền

Một queue có thể chứa nhiều invoice trong T1 hoặc nhiều tenant. Broker ACL thường không biết:

```json
{
  "tenantId": "T1",
  "invoiceId": "INV-42",
  "requestedAction": "invoice:export",
  "requestedBy": "u18"
}
```

Ngay cả khi `export-worker` có quyền `receive` queue, nó **không thể tin** rằng u18 đã được phép export INV-42. Các thuộc tính trên chỉ là dữ liệu payload. Consumer phải biết **producer nào phát hành**, **nguồn job record nào đã được commit**, và **policy nào áp vào action hiện tại**.

### Các lớp kiểm soát độc lập

```text
Broker IAM: service được consume queue này?
      AND
Envelope: message do producer được phép phát hành đúng schema/type?
      AND
Tenant: target object thuộc tenant đã được xác minh?
      AND
Business action: actor/service có thẩm quyền tại điểm thực thi?
      AND
Output: recipient/field/file được phép công bố?
```

Nếu thiếu một lớp bắt buộc, **không cho thực thi**. Mặc định từ chối khi dữ liệu bất thường hoặc PDP/PIP không thể đánh giá không có nghĩa phải xóa message ngay; xử lý retry/quarantine phụ thuộc phân loại lỗi.

## 10. Multi-tenant queue: dùng chung hay tách queue?

| Mô hình | Lợi ích | Rủi ro và điều kiện |
| --- | --- | --- |
| **Queue riêng mỗi tenant** | Ranh giới vận hành, quota/ACL rõ hơn | Chi phí quản trị, broker ACL chưa thay object checks |
| **Queue dùng chung, message mang tenant** | Vận hành tập trung, linh hoạt scale | Consumer phải kiểm tenant của từng message/resource |
| **Topic chung, subscription theo tenant** | Phân phối theo nhóm linh hoạt | Filter/routing config sai có thể gửi chéo tenant |
| **Queue theo classification/action** | Tách message nhạy cảm khỏi tác vụ thường | Vẫn cần permission cho producer, consumer và output |

Không có thiết kế mặc định luôn đúng. Nếu queue dùng chung, worker có thể đọc message nhiều tenant ở tầng hạ tầng nhưng phải **giữ `verifiedTenantId` cho từng job** và ràng buộc mọi DB query, file path, cache, audit, output theo tenant đó. Không dùng một biến global `currentTenant` chung giữa nhiều job song song.

### Bất biến tenant

```text
verifiedTenantId
  == authoritativeJob.tenantId
  == invoice.tenantId
  == authorizedOutput.tenantId

Nếu hệ thống không có policy chia sẻ cross-tenant tường minh:
  => Bất kỳ mismatch nào cũng không thực thi action.
```

Nếu tenant nằm trong `message.attributes.tenantId`, phải đối chiếu với **job record/resource từ nguồn tin cậy**. Không để producer dùng `tenantId=T2` tự khai để worker truy vấn T2.

## 11. Khi nào authorize: enqueue, execute hay capability?

**Không có một lựa chọn áp dụng cho mọi loại message.** Cần định nghĩa rõ hợp đồng quyền:

| Mô hình | Khi đánh giá | Ưu điểm | Điều cần kiểm soát |
| --- | --- | --- | --- |
| **Authorize-at-enqueue** | Khi nhận lệnh/đặt job | UX phản hồi nhanh, ngăn queue chứa job trái quyền | Quyền/state có thể thay đổi trước xử lý |
| **Authorize-at-use** | Worker kiểm ngay trước side effect | Phù hợp revoke và object state mới | PIP/PDP phải khả dụng, xử lý stale context |
| **Cả hai** | Lúc enqueue và khi chạy | Phòng thủ nhiều lớp | Phải định nghĩa hai action và snapshot/consistency |
| **Scoped capability** | Cấp một quyền độc lập có hạn khi enqueue | Hỗ trợ hoàn thành công việc đã duyệt sau revoke | Scope, audience, TTL, recipient, revocation rõ |
| **Event committed fact** | Phát sau transaction owner; consumer xác minh provenance | Phù hợp projection, notifications, analytics | Consumer không tự tạo action mới không có quyền |

Ví dụ: job `report:export` có tác động công bố dữ liệu nhạy cảm thường cần **xác minh lại ở execution**; còn event `InvoiceApproved` đã được commit có thể được consumer dùng để cập nhật projection idempotent mà không tái yêu cầu approver cũ còn role.

**Không lấy `authorized=true` trong payload làm bằng chứng mới.** Quyết định đã được kiểm tại enqueue là dữ kiện lịch sử; nếu muốn quyền tiếp tục có hiệu lực sau revoke, phải có **capability được phát bởi nguồn có thẩm quyền**, với điều kiện được phê duyệt tường minh.

## 12. Identity và delegation qua queue

Một request đi qua queue có thể bao gồm:

- **Original actor:** u18 đã yêu cầu export trong phiên thật.
- **Producer workload:** `export-api` phát message.
- **Consumer workload:** `export-worker` đọc message và gọi file service.
- **Effective/delegated authority:** quyền được phép thực hiện thay u18 theo mô hình đã duyệt.
- **Recipient:** user hoặc service được nhận kết quả.

Trong audit và PDP, không được thay toàn bộ những chủ thể này bằng một biến `userId` mơ hồ. Một worker có credential đặc quyền rộng nhưng **không giữ actor thật** có thể vô tình bỏ qua điều kiện người tạo không tự duyệt (SoD) hoặc tenant ownership.

Ví dụ:

```text
workerPrincipal = svc-export-worker
originalActor = u18
requestedAction = invoice:export
resource = INV-42@T1
authoritySource = job J-901 được export-api phát hợp lệ
```

Nếu dùng delegation chain, cần xác minh **root, từng hop, quyền subdelegate, scope, audience và expiry**. Nếu dùng service principal tự động thực thi quy trình định kỳ, cần policy riêng cho **automation principal**; không giả nó là user độc lập để vượt SoD.

## 13. Message envelope: metadata nào được mang qua queue?

Một envelope giúp định tuyến, correlate và truy nguyên công việc, nhưng **không tự chứng minh authorization**:

```json
{
  "schemaVersion": 1,
  "messageId": "msg-902",
  "type": "invoice.export.requested",
  "jobId": "J-901",
  "tenantId": "T1",
  "resourceType": "invoice",
  "resourceId": "INV-42",
  "requestedByActorId": "u18",
  "producerService": "export-api",
  "createdAtUtc": "2026-11-28T09:20:00.000Z",
  "correlationId": "req-880",
  "idempotencyKey": "export:J-901"
}
```

Các giá trị này giúp phát hiện mismatch và phục vụ audit. **Worker không được tin `producerService`, `requestedByActorId`, `tenantId` hoặc `idempotencyKey` chỉ vì chúng nằm trong JSON**. Cần có bằng chứng nguồn như:

1. Broker xác thực producer và áp ACL send tới destination cụ thể.
2. Chỉ publisher/relay đáng tin có thể tạo event/command loại này.
3. Worker tra cứu **job record J-901 đã commit** và so sánh tenant/object/action/actor.
4. Với tích hợp liên miền hoặc message đi qua hạ tầng không tin cậy hoàn toàn, có thể cần **chữ ký message**, issuer/audience, proof-of-possession hoặc cơ chế xác nhận nguồn riêng.

Một queue message ID hoặc job ID **không phải bearer capability** theo mặc định. Nếu hệ thống chủ ý dùng token/capability, phải định nghĩa authority, key, audience, scope, expiry và revocation; không tự coi chuỗi ID có entropy cao là bằng chứng quyền đầy đủ.

### Giảm dữ liệu nhạy cảm trong message

Đừng nhúng nguyên invoice, tài khoản ngân hàng, session cookie, access token, mật khẩu hoặc signed URL dài hạn khi worker chỉ cần `jobId`. Broker thường có log, DLQ, dashboard và retention riêng; payload càng nhiều dữ liệu nhạy cảm càng tăng phạm vi rò rỉ. Có thể lưu dữ liệu nghiệp vụ trong store có phân quyền và để message chỉ chứa **tham chiếu đã xác minh**.

## 14. Producer authorization: chỉ enqueue khi có quyền

Ở HTTP boundary:

```text
POST /tenants/T1/invoices/INV-42/export
    |
    ├─ Xác thực session u18
    ├─ Xác minh membership u18@T1
    ├─ Tải invoice INV-42 thuộc T1
    ├─ PDP xét invoice:request-export
    ├─ Tạo job J-901 với actor/tenant từ server
    ├─ Ghi transactional outbox
    └─ Commit, trả job reference
```

Nếu caller chỉ là `u17` không có export permission, **không ghi job hoặc outbox**. Nếu `u18` chọn invoice `INV-90` thuộc T2, không thể mượn role T1 để enqueue. Nếu hệ thống có API `POST /jobs`, không cho caller chọn `type="tenant.grant-role"` hoặc `destination=admin-queue` tùy ý.

### Producer identity khác actor identity

`export-api` có thể là producer được broker cho send vào `invoice-export-requests`. Điều này **không chứng minh** request đến từ user đủ quyền. Bảo vệ HTTP/GraphQL/gRPC endpoint tương ứng và giới hạn loại job được producer đó tạo; audit phải lưu cả **user actor** và **producer workload**.

### Không cấp quyền qua tên destination

Sai:

```json
{
  "queue": "payments-release",
  "action": "payment:release",
  "tenantId": "T2",
  "resourceId": "PAY-90",
  "authorized": true
}
```

Cho client chọn queue/action/tenant và chỉ dựa vào service account của API để gửi là **confused deputy**. Routing phải do service quyết định từ operation đã match và policy được review; các field nhạy cảm không được do client tự định nghĩa quyền.

## 15. Consumer authorization: xác minh trước khi thực thi

Worker khi nhận message không nên nhảy thẳng tới `exportInvoice(message.resourceId)`. Quy trình:

1. Xác thực workload của chính worker để truy cập broker và owner service.
2. Xác minh nguồn transport/destination theo trust model, parse **schema version và type allowlist**.
3. Tra `jobId` trong authoritative job store; so khớp tenant, object, actor, action và trạng thái.
4. Kiểm message có bị phát lại, quá hạn, bị hủy hoặc đã xử lý bền vững không.
5. Theo **authorization contract**: tải membership/permission hiện tại hoặc capability đã được cấp hợp lệ.
6. Tải resource thực với tenant predicate, state/classification/owner/SoD.
7. Xác minh destination/recipient được phép nhận file hoặc side effect.
8. Chỉ thực thi dưới scope tối thiểu; bảo vệ write bằng precondition/idempotency/fencing.
9. Ghi kết quả, audit/outbox rồi ack theo chính sách retry.

### Worker phải phân biệt những lỗi nào?

| Nhóm kết quả | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| **PERMIT + side effect thành công** | File được tạo/công bố hợp lệ | Persist outcome, ack |
| **DENY bền vững** | Actor không có quyền, tenant mismatch | Đánh dấu denied, ack/quarantine theo policy |
| **Invalid envelope/provenance** | Sai issuer, type lạ, job ID giả | Không thực thi, quarantine/alert |
| **Lỗi tạm thời** | PIP/store timeout, network | Không cấp quyền; retry bounded/backoff |
| **Resource state conflict** | Invoice đã deleted hoặc version đổi | Resolve policy, thường không retry vô hạn |
| **Duplicate delivery** | Cùng J-901 nhận lại | Trả lại outcome cũ, không tạo side effect lặp |

**Fail closed không đồng nghĩa xóa mọi message lỗi.** Một lỗi PIP timeout cần từ chối **thực thi lúc đó** nhưng có thể retry hợp lệ; một message forged nên quarantine chứ không tự thực hiện sau một retry.

## 16. Policy-as-data cho queue và job

Một chính sách đầy đủ nên mô tả cả **broker operation** và **business decision**, ví dụ pseudocode YAML:

```yaml
policyId: invoice-export-queue
policyVersion: 6
defaultDecision: DENY

broker:
  producers:
    export-api:
      operations: [send]
      destinations: [invoice-export-requests]
  consumers:
    export-worker:
      operations: [receive, acknowledge]
      destinations: [invoice-export-requests]

commands:
  invoice.export.requested:
    authoritativeJobType: invoice-export
    expectedProducer: export-api
    requiredWorker: export-worker
    businessActionAtEnqueue: invoice:request-export
    businessActionAtExecution: invoice:export
    resourceType: invoice
    requiredConditions:
      - activeTenantMembership
      - verifiedJobProvenance
      - invoiceTenantMatchesJob
      - invoiceApproved
      - actorCanExportInvoice
      - recipientAllowed
      - noMandatoryDeny
    maximumJobAge: 15m
    onMissingAttribute: DO_NOT_PERMIT
    onEvaluationError: DO_NOT_PERMIT

events:
  invoice.approved:
    expectedPublisher: invoice-service
    factMustFollowCommittedTransaction: true
    consumers: [analytics-projector, notification-service]
```

Một policy như trên **không chạy được trực tiếp** ở một cloud provider; app cần adapter/PDP để thực thi các điều kiện nghiệp vụ. `maximumJobAge: 15m` chỉ là ví dụ cấu hình TTL, không phải mặc định cho mọi tác vụ.

### Hạn chế quyền sửa policy

PAP và quy trình thay đổi policy phải kiểm soát ai được tạo publisher mới, mở rộng destination, đổi timeout, bỏ `actorCanExportInvoice` hoặc thêm consumer DLQ. Một operator có quyền quan sát queue **không mặc nhiên được chỉnh security policy**. Mọi thay đổi quan trọng cần version, review, approval, tests và rollback.

## 17. TypeScript: kiểu dữ liệu cho envelope, job và authority

Ví dụ mã phía server sau tập trung vào mô hình **authorize-at-use**. Các adapter như `loadCommittedJob`, `loadInvoice` hoặc `verifyProducerContext` sẽ được triển khai tùy hạ tầng.

```ts
const MESSAGE_TYPE = "invoice.export.requested" as const;
type MessageType = typeof MESSAGE_TYPE;

type ExportEnvelope = {
  schemaVersion: 1;
  messageId: string;
  type: MessageType;
  jobId: string;
  tenantId: string;
  resourceId: string;
  requestedByActorId: string;
  createdAtUtc: string;
};

type ExportJob = {
  id: string;
  type: "invoice-export";
  tenantId: string;
  invoiceId: string;
  requestedByActorId: string;
  requestedRecipientId: string;
  state: "pending" | "running" | "completed" | "denied" | "cancelled";
  validUntilUtc: string;
  revision: number;
  policyVersionAtRequest: string;
};

type Invoice = {
  id: string;
  tenantId: string;
  status: "draft" | "submitted" | "approved" | "deleted";
  classification: "internal" | "restricted";
  version: number;
};

type VerifiedMembership = {
  actorId: string;
  tenantId: string;
  active: boolean;
  permissions: readonly string[];
  sourceVerified: boolean;
};

type WorkerContext = {
  actualWorkerPrincipal: string;
  expectedWorkerPrincipal: "export-worker";
  verifiedProducerPrincipal: string;
  expectedProducerPrincipal: "export-api";
  deliveredDestination: string;
  expectedDestination: "invoice-export-requests";
  trustedNowMs: number;
  membership: VerifiedMembership | null;
  invoice: Invoice | null;
  jobSnapshotComplete: boolean;
  policyVersion: string;
};

type Decision =
  | { effect: "PERMIT"; reasonCode: string }
  | { effect: "DENY"; reasonCode: string };

function parseCanonicalUtc(value: string): number {
  if (typeof value !== "string" ||
      !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$/.test(value)) {
    throw new Error("invalid-utc-time");
  }
  const ms = Date.parse(value);
  if (!Number.isFinite(ms) || new Date(ms).toISOString() !== value) {
    throw new Error("invalid-utc-time");
  }
  return ms;
}
```

`verifiedProducerPrincipal` không được lấy bằng cách copy `message.producerService`; nó phải đến từ **transport/trust chain hoặc lookup đã xác minh**. Nếu broker delivery không đưa chứng cứ của publisher nguồn tới consumer, hãy dựa vào **trusted outbox/job record, chữ ký message hoặc hệ thống relay** có kiểm soát và ghi rõ giới hạn của phương án.

## 18. TypeScript: parse envelope theo allowlist

Message là dữ liệu đầu vào không tin cậy cho tới khi được xác minh. Tránh dùng `const msg = JSON.parse(body) as ExportEnvelope` rồi tin ngay vì TypeScript type assertion **không kiểm tra runtime**.

```ts
function parseExportEnvelope(raw: unknown): ExportEnvelope {
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) {
    throw new Error("invalid-message-shape");
  }
  const x = raw as Record<string, unknown>;
  const keys = new Set([
    "schemaVersion", "messageId", "type", "jobId",
    "tenantId", "resourceId", "requestedByActorId", "createdAtUtc",
  ]);
  if (Object.keys(x).some(key => !keys.has(key))) {
    throw new Error("unexpected-message-field");
  }
  for (const id of [
    x.messageId, x.jobId, x.tenantId, x.resourceId,
    x.requestedByActorId,
  ]) {
    if (typeof id !== "string" || id.length < 1 || id.length > 160) {
      throw new Error("invalid-message-identifier");
    }
  }
  if (x.schemaVersion !== 1 || x.type !== MESSAGE_TYPE) {
    throw new Error("unsupported-message-contract");
  }
  parseCanonicalUtc(x.createdAtUtc as string);
  return {
    schemaVersion: 1,
    messageId: x.messageId as string,
    type: MESSAGE_TYPE,
    jobId: x.jobId as string,
    tenantId: x.tenantId as string,
    resourceId: x.resourceId as string,
    requestedByActorId: x.requestedByActorId as string,
    createdAtUtc: x.createdAtUtc as string,
  };
}
```

Ở đây parser reject unknown field để minh họa contract chặt. Một hệ thống có backward-compatible schema evolution có thể cho phép **extension fields theo version**, nhưng phải xác định rõ field nào ảnh hưởng quyền và không cho client tự thêm `authorized`, `tenantAdmin`, `token` hoặc `destination` rồi được tin.

`parseCanonicalUtc` phải chạy trước khi dùng timestamp; nếu timestamp là `undefined`, nó báo lỗi đánh giá thay vì nhận giá trị mặc định. Parser này cũng không tự xác minh **issuer/audience/signature, broker headers, job ID, business entitlement hay semantic field constraints**.

## 19. TypeScript: evaluator cho quyền thực thi job

Sau khi nạp **job record đã commit** và resource từ owner store, PDP có thể dùng một hàm thuần:

```ts
function authorizeExportExecution(
  msg: ExportEnvelope,
  job: ExportJob,
  ctx: WorkerContext,
): Decision {
  const deny = (reasonCode: string): Decision =>
    ({ effect: "DENY", reasonCode });

  if (!ctx.jobSnapshotComplete ||
      !Number.isFinite(ctx.trustedNowMs) ||
      !ctx.policyVersion) {
    throw new Error("incomplete-authorization-context");
  }
  if (ctx.actualWorkerPrincipal !== ctx.expectedWorkerPrincipal ||
      ctx.verifiedProducerPrincipal !== ctx.expectedProducerPrincipal ||
      ctx.deliveredDestination !== ctx.expectedDestination) {
    return deny("untrusted-worker-producer-or-destination");
  }

  if (job.type !== "invoice-export" ||
      job.id !== msg.jobId ||
      job.tenantId !== msg.tenantId ||
      job.invoiceId !== msg.resourceId ||
      job.requestedByActorId !== msg.requestedByActorId) {
    return deny("message-does-not-match-authoritative-job");
  }
  if (!Number.isSafeInteger(job.revision) || job.revision < 0 ||
      typeof job.requestedRecipientId !== "string" ||
      job.requestedRecipientId.length === 0 ||
      typeof job.policyVersionAtRequest !== "string" ||
      job.policyVersionAtRequest.length === 0) {
    throw new Error("invalid-job-attributes");
  }
  if (job.state !== "pending" && job.state !== "running") {
    return deny("job-not-executable");
  }
  if (ctx.trustedNowMs >= parseCanonicalUtc(job.validUntilUtc)) {
    return deny("job-expired");
  }
  const createdAtMs = parseCanonicalUtc(msg.createdAtUtc);
  if (createdAtMs > ctx.trustedNowMs ||
      ctx.trustedNowMs - createdAtMs > 15 * 60 * 1000) {
    return deny("message-outside-valid-time-window");
  }

  const m = ctx.membership;
  if (!m || m.sourceVerified !== true || m.active !== true ||
      m.actorId !== job.requestedByActorId ||
      m.tenantId !== job.tenantId ||
      !Array.isArray(m.permissions)) {
    return deny("membership-not-verified-or-invalid");
  }
  if (!m.permissions.includes("invoice:export")) {
    return deny("actor-lacks-export-permission");
  }

  const invoice = ctx.invoice;
  if (!invoice || invoice.id !== job.invoiceId ||
      invoice.tenantId !== job.tenantId) {
    return deny("invoice-not-in-authorized-tenant");
  }
  if (!Number.isSafeInteger(invoice.version) || invoice.version < 0 ||
      !["draft", "submitted", "approved", "deleted"]
        .includes(invoice.status) ||
      !["internal", "restricted"].includes(invoice.classification)) {
    throw new Error("invalid-invoice-attributes");
  }
  if (invoice.status !== "approved") return deny("invoice-not-approved");
  // Policy mẫu: export qua queue này không hỗ trợ restricted.
  if (invoice.classification !== "internal") {
    return deny("restricted-export-policy-required");
  }
  if (job.requestedRecipientId !== job.requestedByActorId) {
    return deny("recipient-needs-separate-share-authorization");
  }
  return { effect: "PERMIT", reasonCode: "verified-export-job" };
}
```

**Hàm này chỉ mô phỏng một policy**: 15 phút là thời hạn minh họa, chỉ cho actor nhận file của chính họ và chỉ với invoice `internal/approved`. Nó không hỗ trợ đầy đủ ACL, impersonation, delegation, MFA, download authorization hoặc nhiều role; cần bổ sung rule theo sản phẩm. `ctx` và `job` phải được nạp **từ nguồn có thẩm quyền**, không lấy nguyên từ message.

Một chi tiết quan trọng: `PERMIT` tại evaluator **không đồng nghĩa side effect đã commit**. Phải dùng cơ chế ở consumer và owner service để ngăn duplicate, state race và quyền bị thu hồi trong lúc xử lý.

## 20. TypeScript: consumer handler an toàn với retry/idempotency

Pseudocode theo mô hình **at-least-once delivery**:

```ts
async function handleExportDelivery(delivery: BrokerDelivery) {
  // 1. Kiểm broker transport, workload identity, schema.
  const transport = await verifyTrustedDeliveryContext(delivery);
  const msg = parseExportEnvelope(JSON.parse(delivery.bodyText));
  if (transport.queueName !== "invoice-export-requests") {
    throw new QuarantineError("unexpected-queue");
  }

  // 2. Nguồn quyền là committed job, không phải payload.
  const job = await loadCommittedJob(msg.jobId);
  if (!job) {
    await quarantineUnrecognizedJob(delivery, msg.messageId);
    return;
  }
  const claim = await claimJobWithLeaseAndFencing(job.id);
  if (claim.effect === "ALREADY_COMPLETED") {
    await acknowledge(delivery);
    return;
  }
  if (claim.effect !== "CLAIMED") {
    throw new RetryableJobClaimError();
  }

  // 3. Tải dữ kiện theo authority và quyết định ở lúc dùng.
  const ctx = await loadTrustedExportContext({
    jobId: job.id,
    verifiedWorkerPrincipal: transport.workloadPrincipal,
    deliveredQueue: transport.queueName,
    authenticatedPublisher: transport.verifiedPublisher,
    trustedNowMs: trustedServerTimeMs(),
  });
  const decision = authorizeExportExecution(
    msg, await loadCurrentJob(job.id), ctx
  );
  if (decision.effect !== "PERMIT") {
    await persistDeniedJobAndAudit(job.id, claim.fencingToken, decision);
    await acknowledge(delivery);
    return;
  }

  // 4. Owner service tự bảo vệ object/recipient và idempotency.
  const output = await invoiceExportService.exportInvoice({
    verifiedTenantId: job.tenantId,
    invoiceId: job.invoiceId,
    requestedByActorId: job.requestedByActorId,
    recipientId: job.requestedRecipientId,
    businessIdempotencyKey: job.id,
    fencingToken: claim.fencingToken,
  });

  // 5. Lưu outcome bền vững; không ack trước khi trạng thái đã được ghi.
  await completeJobWithFenceAndOutbox(
    job.id, claim.fencingToken, output.fileId
  );
  await acknowledge(delivery);
}
```

Đây là **pseudocode cấu trúc**, không phải mã chạy được và không thể mặc định mọi broker hỗ trợ `verifiedPublisher` cho từng message. Adapter phải bảo đảm nguồn bằng trust model thực tế: signed envelope, trusted relay/outbox hoặc quyền publish bị khóa chặt và provenance được ràng buộc. `claimJobWithLeaseAndFencing` cần deadline, retry và bảo vệ stale worker; `exportInvoice` cần idempotency riêng vì có thể đã tạo file rồi worker crash trước `complete`.

### Đừng catch mọi lỗi rồi ack

Một lỗi authorization không rõ (PIP timeout, policy chưa nạp) phải **không thực thi action**, nhưng có thể chuyển sang retry. Một lỗi bảo mật bền vững (tenant mismatch, message forged) cần quarantine/alert và không retry vô hạn. Việc ack/reject phụ thuộc **đã ghi bền vững kết quả/quarantine hay chưa** để tránh mất bằng chứng và bỏ sót công việc.

## 21. Transactional outbox: không để enqueue và DB commit tách rời

Nếu API ghi job vào DB thành công rồi crash trước khi publish, job có thể mất. Nếu publish trước khi DB commit, consumer có thể thấy message cho job chưa tồn tại hoặc transaction sẽ rollback:

```text
SAI:
  publish(queue, job)   // Thành công.
  insert job into DB    // Rollback.
  => Worker xử lý công việc không có record hợp lệ.

SAI:
  insert job into DB    // Commit.
  publish(queue, job)   // Timeout/crash.
  => Job không được xử lý dù API đã nhận.
```

**Transactional outbox** ghi job và bản ghi sự kiện cần gửi **trong một DB transaction**. Relay publish sau commit và đánh dấu outbox sent theo mô hình retry; có thể gửi trùng, vì vậy consumer cần idempotent.

```sql
BEGIN;

-- :verified_tenant_id, :verified_actor_id đã được PEP kiểm quyền.
-- Các điều kiện actor/resource/policy phải được đánh giá theo contract.
INSERT INTO export_jobs (
  id, tenant_id, invoice_id, requested_by_actor_id,
  recipient_id, state, valid_until_utc, revision
) VALUES (
  :new_job_id, :verified_tenant_id, :verified_invoice_id,
  :verified_actor_id, :approved_recipient_id,
  'pending', :approved_expiry, 1
);

INSERT INTO outbox_events (
  id, tenant_id, event_type, aggregate_id, payload, state
) VALUES (
  :new_outbox_id, :verified_tenant_id,
  'invoice.export.requested', :new_job_id,
  :validated_envelope_json, 'pending'
);

COMMIT;
```

Đây là **mẫu transaction rút gọn**. Production cần unique constraints, foreign keys theo tenant, authorization/tenant/object preconditions tại ghi, payload schema, retention, idempotency, audit và outbox dispatcher xử lý concurrent relay. `transactional outbox` giúp tránh mất bước **giữa DB và publish**, nhưng **không tạo exactly-once end-to-end** và không bảo đảm tự động bên nhận chỉ xử lý một lần.

## 22. Idempotency và delivery không bảo đảm đúng một lần

Nhiều broker dùng **at-least-once delivery**: một message có thể được gửi lại sau timeout, worker crash, rebalance hoặc lỗi mạng. Ngay cả trong hệ thống có một số bảo đảm exactly-once ở tầng log/stream, **side effect tại DB, email hoặc file service** không tự động chỉ xảy ra đúng một lần.

| Tình huống | Sai sót thường gặp | Cách bảo vệ |
| --- | --- | --- |
| Consumer xử lý xong nhưng crash trước ack | Message được giao lại | Idempotency theo **business job ID** |
| Relay publish outbox hai lần | Hai message IDs khác cho cùng job | Dedup theo `jobId`/operation ID ổn định |
| Hai worker nhận cùng job do retry | Hai file xuất hoặc hai lần giải ngân | Claim/lease/fencing + idempotent owner service |
| Worker retry sau timeout file service | Tệp đã tạo nhưng response mất | File service dùng cùng key idempotency |
| Event được replay để dựng projection | Projection cộng tiền hai lần | Processed-event ledger/version |

**Message ID không phải lúc nào cũng là idempotency key phù hợp**. Relay có thể tạo một message ID mới khi gửi lại cùng một job. Với export, dùng `exportJobId` làm key nghiệp vụ; với thanh toán, dùng payment instruction ID hoặc operation ID phù hợp. Đừng dùng một key toàn cục chung cho nhiều tenant nếu ID có thể trùng.

### Schema dedup minh họa

```sql
CREATE TABLE processed_jobs (
  tenant_id TEXT NOT NULL,
  consumer_name TEXT NOT NULL,
  job_id TEXT NOT NULL,
  outcome TEXT NOT NULL,
  committed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (tenant_id, consumer_name, job_id)
);
```

Nếu business action và insertion ledger nằm **cùng một DB transaction**, unique key có thể ngăn commit trùng trong phạm vi đó. Nếu side effect gọi một hệ thống ngoài (email, PSP, object storage), **transaction DB nội bộ không bảo vệ được tất cả**; cần idempotency ở downstream, công việc bù hoặc reconciliation theo rủi ro.

## 23. Lease, visibility timeout và fencing stale worker

Với queue cạnh tranh, message có thể được đưa lại cho worker khác khi **visibility timeout/lease** hết hạn. Worker cũ có thể vẫn đang chạy:

```text
10:00 W1 nhận J-901, lease token=11.
10:02 Lease hết hạn vì W1 bị treo.
10:03 W2 nhận J-901, lease token=12.
10:04 W1 tỉnh lại, cố ghi kết quả file cũ.
```

Chỉ kiểm `job.state=running` không đủ nếu cả W1 và W2 đều nghĩ mình sở hữu job. **Fencing token tăng đơn điệu** được downstream có thẩm quyền kiểm tại commit, để token=11 không thể ghi đè token=12.

Ví dụ lệnh claim dùng optimistic/transactional concurrency:

```sql
-- Một cách nhận lease khi job pending hoặc lease cũ đã hết.
-- Application phải giữ token RETURNING và kiểm quyền job trước side effect.
UPDATE export_jobs AS j
SET state = 'running',
    lease_owner = :verified_worker_id,
    lease_until = CURRENT_TIMESTAMP + INTERVAL '90 seconds',
    fencing_token = j.fencing_token + 1,
    revision = j.revision + 1
WHERE j.id = :job_id
  AND j.tenant_id = :verified_tenant_id
  AND j.valid_until_utc > CURRENT_TIMESTAMP
  AND (
    j.state = 'pending'
    OR (j.state = 'running' AND j.lease_until < CURRENT_TIMESTAMP)
  )
RETURNING j.id, j.fencing_token, j.revision;
```

`UPDATE` không có row nghĩa worker chưa claim được và **không được thực hiện side effect**. Nếu trường `fencing_token` chưa tồn tại, cần schema, default, constraints và overflow strategy thích hợp. Việc dùng token chỉ có tác dụng nếu **file/payment service từ chối token thấp hơn ở chính điểm ghi**; so sánh trong RAM của worker không đủ.

### Reauthorize sau khi claim

Claim chỉ chứng minh worker có quyền độc quyền xử lý job theo lease, **không chứng minh actor được export invoice**. Sau claim vẫn phải kiểm producer/job provenance, membership, tenant, object policy và TTL, rồi tái kiểm precondition quan trọng ở điểm công bố file.

## 24. Retries không được kéo dài quyền vô hạn

Khi xử lý thất bại, broker có thể retry sau vài giây, phút hoặc ngày. Hệ thống phải phân biệt **thời hạn message**, **thời hạn job/capability** và **quyền người yêu cầu**:

| Điều kiện lúc chạy lại | Hành vi theo authorize-at-use |
| --- | --- |
| Actor còn quyền, object đúng state | Đánh giá tiếp và có thể thực hiện |
| Actor đã bị thu hồi export role | Không export |
| Job đã hết `validUntilUtc` | Không export |
| Tenant membership bị hủy | Không dùng quyền cũ |
| Invoice đã deleted/chuyển trạng thái | Không thực hiện action không còn hợp lệ |
| PIP tạm timeout | Không thực thi, retry bounded |
| Object đã export thành công trước đó | Dùng kết quả idempotent, không xuất lần hai |

Đặt `maxAttempts`, backoff, jitter và loại lỗi có thể retry. **Retry không được sửa payload `authorized=true`, kéo dài expiry hoặc đổi actor để “khắc phục lỗi quyền”.**

### At-least-once và việc công bố file

Nếu worker tạo file nhưng chưa ghi job completed, lần retry cần tìm **output đã được commit theo job ID**, không tạo file mới có quyền truy cập rộng hơn. Signed URL phải được phát theo chính sách của **lần nhận kết quả**; việc file đã tồn tại không tạo quyền tải file cho mọi actor.

## 25. Dead-letter queue (DLQ) và quyền redrive

**DLQ** chứa message không xử lý được sau số lần retry hoặc do lỗi vĩnh viễn. Đây là **bề mặt bảo mật**: có thể chứa ID tenant, cấu trúc nghiệp vụ, lý do DENY, đôi khi dữ liệu nhạy cảm chưa được tối thiểu hóa.

| Thao tác DLQ | Quyền gợi ý |
| --- | --- |
| Xem số lượng và metrics tổng hợp | Monitoring role với dữ liệu được lọc |
| Đọc payload lỗi | Operator có quyền riêng, audit, least privilege |
| Sửa payload/quarantine record | Không mặc định; workflow sửa dữ liệu có review |
| Redrive sang live queue | `queue:redrive` riêng, approval theo rủi ro |
| Purge DLQ | Admin đặc quyền và retention/approval rõ |
| Export payload DLQ | Data export/field policy và DLP nếu cần |

**Redrive không phải khôi phục `PERMIT` cũ.** Job bị từ chối vì actor không có quyền không trở nên hợp lệ khi operator đẩy lại message. Nếu business yêu cầu retry sau khi **cấp quyền mới**, phải tạo lại request hoặc kiểm lại theo chính sách có audit; không tái sử dụng quyết định cũ một cách ngầm định.

### Quy trình redrive có kiểm soát

```mermaid
flowchart TD
    A["DLQ message"] --> B["Operator xác thực"]
    B --> C["Kiểm quyền inspect/redrive đúng queue và tenant"]
    C --> D["Phân loại lỗi + review provenance/schema"]
    D --> E{"Được redrive theo policy?"}
    E -->|Không| F["Giữ quarantine hoặc xử lý sự cố"]
    E -->|Có| G["Tạo lượt xử lý mới có correlation/audit"]
    G --> H["Worker reauthorize job tại execution"]
    H --> I{"PERMIT cuối hợp lệ?"}
    I -->|Có| J["Xử lý idempotent"]
    I -->|Không| F
```

Một operator có `redrive` không mặc định được tự tạo một hóa đơn, thay `tenantId` hoặc cho phép thanh toán. Quyền **quản trị queue** và quyền **phê duyệt hành động nghiệp vụ** phải tách biệt, có thể cần SoD hoặc dual approval.

## 26. Event provenance, schemas và phát lại lịch sử

Với event `InvoiceApproved`, quyền phát event cần được giới hạn cho **invoice owner service** hoặc outbox relay được phát hành có thẩm quyền:

```text
User u19
  -> API invoice:approve (PDP + SoD + MFA)
  -> DB transaction cập nhật invoice approved
  -> Outbox record InvoiceApproved
  -> Trusted relay publish
  -> Analytics/notification consumers
```

Consumer có thể xác minh các thuộc tính:

- Event type/schema version được hỗ trợ.
- Event ID, aggregate ID, tenant và version theo nguồn có thẩm quyền.
- Publisher hoặc outbox provenance được tin cậy, không cho client tự phát.
- Idempotency và ordering của từng aggregate.
- Mục đích xử lý của chính consumer có quyền với dữ liệu được cung cấp.

### Events khác action requests

Việc replay một event lịch sử để dựng lại read model **không có nghĩa phải phê duyệt lại invoice**. Nhưng nếu handler của event lại tự gọi `payment:release`, đó là **một hành động mới** và phải có rule/approval riêng. Không lấy `event.type="InvoiceApproved"` làm giấy phép vĩnh viễn cho mọi side effect.

### Schema evolution và producer versions

Nếu schema v1 không có tenant mà v2 thêm tenant, không thể mặc định mọi event v1 thuộc tenant hiện tại. Cần một migration/backfill có nguồn dữ liệu tin cậy hoặc tách consumer tương thích. Unknown event type/field có tác động quyền phải **không được đánh giá theo default allow**.

## 27. Ordering, partition key và quyền theo từng aggregate

Broker có thể bảo đảm thứ tự **trong một partition/stream**, nhưng không nhất thiết thứ tự toàn cục. Hai message:

```text
InvoiceSubmitted(INV-42, version=4)
InvoiceApproved(INV-42, version=5)
```

có thể được xử lý trùng, trễ hoặc lệch thứ tự tại một số consumer. Để bảo đảm projection:

```text
if event.version <= projection.lastAppliedVersion:
  duplicate/older event -> không áp lại
else if event.version == lastAppliedVersion + 1:
  apply idempotently
else:
  xử lý gap theo policy (retry/rebuild từ owner)
```

`aggregateVersion` phải xuất phát từ owner store/producer đáng tin; version do client tự gửi không ngăn giả event. Đừng dựa vào ordering để **bỏ authorization**. Một lệnh `InvoiceApproved` đến trước `InvoiceSubmitted` vẫn cần policy và state transition đúng tại resource owner.

### Partition key không phải security boundary

Routing theo `tenantId` hoặc `invoiceId` giúp locality/order, nhưng **partition key do client chọn không được dùng làm nguồn xác minh tenant**. Consumer group rebalance cũng không tự bảo đảm một worker chỉ xử lý tenant được phép nếu cùng group dùng shared topic.

## 28. Quyền ack/delete/offset và rủi ro mất bằng chứng

Một actor có quyền **ack/delete** một message có thể khiến công việc biến mất khỏi hàng đợi nếu hệ thống không lưu record bền vững. Quyền **purge** còn nguy hiểm hơn vì có thể phá toàn bộ chuỗi sự kiện cần xử lý.

Các nguyên tắc:

1. Chỉ consumer được phân công mới có quyền ack/commit offset theo broker.
2. Không ack thành công trước khi outcome đã được lưu bền vững (hoặc chuyển quarantine bền vững theo policy).
3. Retry/backoff không làm bypass schema/provenance/business authorization.
4. Purge/redrive là đặc quyền vận hành riêng, có audit, approval và mức độ giám sát cao.
5. Nếu broker sử dụng offset thay vì per-message ack, phải cân nhắc thứ tự, failure handling và checkpoint tránh bỏ message chưa xử lý.
6. Các thao tác sửa retention, topic policy hoặc consumer group ACL phải được kiểm như **function-level admin authorization**.

Không nên đồng nhất “message đã ack” với “nghiệp vụ thành công”: một command có thể bị từ chối vĩnh viễn, được ghi kết quả `DENIED`, rồi được ack để tránh poison loop.

## 29. Encryption, data minimization và quyền KMS

Queue có thể lưu dữ liệu nhiều tenant, đi qua nhiều vùng vận hành và được ghi log trong lỗi/trace. **Encryption in transit/at rest** hỗ trợ bảo mật nhưng không thay permission:

| Kiểm soát | Giá trị | Giới hạn |
| --- | --- | --- |
| TLS/mTLS tới broker | Bảo vệ kênh và xác thực workload khi cấu hình đúng | Không tự xác minh business action |
| At-rest encryption | Giảm rủi ro lộ dữ liệu lưu trữ | Consumer có decrypt vẫn có thể đọc sai tenant |
| KMS/key policy | Hạn chế ai giải mã và quản trị khóa | Một khóa chung có thể mở nhiều tenant |
| Message signing | Xác minh nguồn và tính toàn vẹn khi được triển khai đúng | Không làm grant có hiệu lực vô hạn |
| Payload minimization | Ít PII và secret đi qua DLQ/log | Worker vẫn phải authorize object |
| Retention/TTL | Giới hạn tồn tại message/capability | Không tự xóa bản sao đã xuất |

Đừng ghi access token, cookie, mật khẩu, secret key, thông tin ngân hàng hoặc nguyên signed URL vào message trừ khi **thực sự cần và đã được review**. Ưu tiên ID/tham chiếu cùng quyền truy xuất ngắn hạn tại downstream. Queue admin và DLQ operator không mặc định được cấp KMS decrypt cho mọi dữ liệu nhạy cảm.

## 30. Tenant isolation ở DB, object storage và output

Một worker xử lý message từ queue chung:

```sql
-- ID job không tự đủ quyền: phải kèm tenant đã xác minh.
SELECT id, tenant_id, invoice_id, requested_by_actor_id, state
FROM export_jobs
WHERE id = :job_id
  AND tenant_id = :verified_job_tenant_id;

SELECT id, tenant_id, status, classification, version
FROM invoices
WHERE id = :invoice_id
  AND tenant_id = :verified_job_tenant_id;
```

Các truy vấn vẫn chưa đủ để xác minh quyền user; chúng chỉ là **rào chắn tenant**. Với `S3`/object storage hoặc file service, cần bảo vệ output:

```text
file.tenantId == verifiedTenantId
file.jobId == authoritativeJob.id
file.invoiceId == authoritativeInvoice.id
file.recipient == authorizedRecipient
file.expiresAt <= approvedLimit
```

Object key như `T1/INV-42.pdf` **không tự là cơ chế bảo mật**; cấu hình bucket/ACL, issuer signed URL, kiểm tra file metadata và app PEP mới quyết định. Không gửi file T1 vào email/webhook của T2 chỉ vì payload có `recipientId` tự khai.

### Tách ngữ cảnh giữa concurrent jobs

**Không lưu `currentTenantId` trong biến global/module singleton** để dùng chung mọi message. Một worker có thể xử lý J-901@T1 và J-902@T2 đồng thời; context phải được truyền riêng qua function/request scope, query và telemetry. Cache key cũng phải chứa tenant/object/actor/permission context phù hợp.

## 31. Revocation, SoD và quyền thay mặt user trong job nền

Job có thể tồn tại lâu hơn session của người tạo, role hoặc grant đã được thu hồi. Nếu chọn **authorize-at-use**, worker cần lấy quyền hiện tại từ nguồn có thẩm quyền:

| Thay đổi trong lúc chờ | Cách xử lý |
| --- | --- |
| u18 mất `invoice:export@T1` | Không export nếu action cần live permission |
| u18 bị loại khỏi T1 | Không dùng role/tenant trước đó |
| Object INV-42 bị chuyển restricted | Policy mới có thể từ chối export |
| Grant delegation hết hạn | Không dùng grant cũ để thực thi |
| Impersonation bị STOPPED | Không dùng quyền của phiên impersonation đã chấm dứt |
| Một approver đã tạo chính khoản thanh toán | Worker không được phê duyệt hộ để né SoD |
| Policy version thay đổi | Theo mô hình effective policy, re-evaluate hoặc chặn khi version không hợp lệ |

### Quyền khởi tạo job khác quyền thực thi ngay

Có thể định nghĩa:

```text
invoice:request-export  -- user có thể yêu cầu tạo job
invoice:export          -- tác vụ được thực hiện/công bố
invoice:download-export -- người nhận được lấy kết quả
```

Một user có quyền request-export không tự có quyền chia sẻ file cho người khác. Một worker có quyền export theo mục đích nghiệp vụ không tự được cấp `tenant:grant-role`, `payment:release` hoặc `invoice:approve`.

### SoD trong chuỗi event/command

Giả sử user tạo payment rồi gửi `payment.release.requested`. Nếu worker sử dụng service account `svc-payment` và chỉ so sánh `payment.createdBy != svc-payment`, nó có thể **tự phê duyệt gián tiếp**. SoD phải xét **người tạo/người yêu cầu thực, lịch sử chỉnh sửa và quan hệ ủy quyền** theo policy.

```text
realActor = u17
workloadPrincipal = svc-payment
payment.createdBy = u17

canReleaseByDelegation = DENY
  khi policy yêu cầu independent maker/checker
```

Nếu hệ thống có **automation approval** hợp pháp, nó phải có actor/principal và policy riêng, approval/quorum rõ, không giả một service account là “người thứ hai”.

## 32. Quyết định fail safely khi dữ kiện không đầy đủ

Một message đến lúc 16:30 nhưng PIP bị timeout. **Không được tự cho phép vì job đã ở queue**. Quy tắc phân loại:

| Tình huống | PDP/PEP | Hàng đợi |
| --- | --- | --- |
| Producer không có thẩm quyền phát message | Reject/quarantine | Không thực thi |
| Schema version lạ hoặc field critical sai kiểu | Error/quarantine | Không thực thi |
| Actor thiếu business permission | `DENY` | Persist denied, ack/quarantine tùy policy |
| Tenant/object mismatch | `DENY` | Chặn, audit, cảnh báo phù hợp |
| Message/job expired | `DENY` | Không gia hạn tùy tiện |
| Object đã completed/idempotent | Không thực thi lần nữa | Ack kết quả bền vững |
| PIP tạm ngừng hoạt động | Không có `PERMIT` | Retry bounded/backoff |
| Policy không nạp được | Không có `PERMIT` | Retry/alert; không fallback allow |
| DB commit thất bại | Không ghi outcome thành công | Retry hoặc reconcile |
| DLQ redrive không được duyệt | Chặn redrive | Giữ nguyên record |

**DENY, NOT_APPLICABLE, INDETERMINATE hoặc lỗi** không được biến thành `PERMIT` bởi các nhánh `catch`. Tuy nhiên lỗi không nhất thiết trả `DENY` vĩnh viễn trong business record: timeout có thể được đánh dấu **evaluation unavailable** và được retry; quyền có thể được cấp/thu hồi khác nhau ở lần sau.

### Không đẩy message sang queue đặc quyền hơn để xử lý lỗi

Sai:

```text
Consumer invoice-export bị DENY do actor thiếu quyền.
Fallback publish message sang queue admin-export.
Admin worker bỏ qua business PDP và tạo file.
```

Đây là **privilege escalation qua retry routing**. DLQ hoặc fallback worker không được có cơ chế “nới quyền để job chạy được”; nếu cần override theo quy trình khẩn cấp, đó phải là **exception có approval, expiry, scope và audit riêng**.

## 33. Audit: ai gửi, ai xử lý và điều gì đã thực sự xảy ra?

Audit trong messaging có nhiều lớp. Một event quyết định enqueue không đủ chứng minh job đã hoàn thành; một broker ack không đủ chứng minh file đã được tạo đúng quyền.

### Ví dụ audit enqueue

```json
{
  "event": "authorization.queue_enqueue_decision",
  "requestId": "req-880",
  "jobId": "J-901",
  "actorId": "u18",
  "producerPrincipal": "export-api",
  "tenantId": "T1",
  "action": "invoice:request-export",
  "resourceId": "INV-42",
  "decision": "PERMIT",
  "policyVersion": 6,
  "transactionResult": "JOB_AND_OUTBOX_COMMITTED"
}
```

### Ví dụ audit xử lý

```json
{
  "event": "authorization.queue_job_result",
  "jobId": "J-901",
  "messageId": "msg-902",
  "correlationId": "req-880",
  "originalActorId": "u18",
  "consumerPrincipal": "export-worker",
  "tenantId": "T1",
  "businessAction": "invoice:export",
  "resourceId": "INV-42",
  "decision": "PERMIT",
  "policyVersion": 6,
  "fencingToken": 12,
  "executionResult": "FILE_CREATED",
  "ackResult": "ACKNOWLEDGED"
}
```

Nếu `PERMIT` được trả nhưng file service lỗi, `executionResult` phải ghi thất bại/unknown/pending; không được tự ghi `FILE_CREATED`. Nếu file đã tạo nhưng ack thất bại, audit và idempotency cần ghi rõ khác biệt **side effect thành công / delivery chưa hoàn tất**.

### Những trường giúp điều tra

| Trường | Lý do |
| --- | --- |
| `actorId`, `workloadPrincipal` | Phân biệt người yêu cầu, producer, worker |
| `tenantId`, `resourceId`, `action` | Xác định scope và object bị tác động |
| `messageId`, `jobId`, `correlationId` | Nối HTTP, outbox, broker, consumer |
| `policyVersion`, `entitlementRevision` | Xem trạng thái chính sách/quyền |
| `deliveryAttempt`, `fencingToken` | Điều tra duplicate và stale worker |
| `decision`, `reasonCode` | Phân biệt DENY và lỗi đánh giá |
| `executionResult`, `ackResult` | Phân biệt hành động thật và broker state |
| `redriveApprovalId` | Truy nguyên tái xử lý thủ công |

**Không log raw access tokens, message payload chứa PII, ngân hàng/số thẻ, mật khẩu, secret hoặc signed URL.** Đối với DLQ, payload phục vụ điều tra cũng cần phân quyền và retention; audit store không nên trở thành hệ thống xuất dữ liệu trái phép.

### Chỉ số theo dõi có ích

- Số message `DENY` do actor, tenant, resource, type, producer hoặc destination mismatch.
- Tỷ lệ PIP/PDP errors/fail-closed và tuổi của retry backlog.
- Số duplicate delivery; tỷ lệ idempotent skip.
- Số stale fencing token bị từ chối ở owner service.
- Số job xử lý sau khi actor role bị revoke hoặc job hết hạn bị chặn.
- Số DLQ redrive được phê duyệt, số lần redrive lặp và outcome.
- Độ trễ từ revoke tới khi mọi consumer ngừng dùng quyền.
- Tỷ lệ job có decision nhưng chưa có outcome/ack, giúp phát hiện sự cố phân tán.

Metrics không tự chứng minh tấn công: duplicate delivery thường là đặc tính hạ tầng; nhiều `DENY` có thể do client stale hoặc cấu hình sai. Cần điều tra theo đối tượng và lịch sử.

## 34. Các anti-pattern về queue authorization

| Anti-pattern | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Worker có quyền đọc queue thì được xử lý mọi message | Bypass business authorization | Enforce action/resource tại consumer/owner |
| Tin `message.tenantId` không so DB | Truy cập chéo tenant | Đối chiếu authoritative job + object |
| Tin `requestedByActorId` trong body | Giả mạo actor | Verify provenance/job record |
| Token/role trong queue dùng vô hạn | Revoke không có tác dụng | At-use hoặc scoped capability rõ TTL |
| Chỉ authorize khi enqueue | Job chạy sau quyền/state đổi | Thêm at-use hoặc hợp đồng capability được duyệt |
| Chỉ authorize khi worker chạy, API nhận mọi enqueue | Spam queue/DoS, tạo job trái quyền | Producer-side guard và quotas |
| Broker ACL `*` cho mọi producer | Giả publisher/route sang queue nhạy cảm | Least privilege theo principal/destination |
| Consumer có quyền purge/redrive | Lạm dụng/ẩn bằng chứng | Phân lập operator/admin |
| Tự lấy `event.type` làm sự thật | Forged event kích hoạt side effect | Verify owner service/outbox provenance |
| Coi Kafka partition key là tenant permission | Shared topic bị rò dữ liệu | PEP tenant/object độc lập |
| Job payload có `authorized:true` | Client tự gắn cờ cấp quyền | Tái đánh giá từ nguồn có thẩm quyền |
| Worker dùng service admin để vượt actor scope | Confused deputy | Ràng buộc real actor/delegation và object |
| Một global `currentTenantId` trong worker | Context leak giữa jobs | Job-scoped immutable context |
| Không kiểm recipient trước khi gửi file | Data exfiltration | Recipient/field/output authorization |
| Retry kéo dài job expiry tự động | Grant sống ngoài policy | Hạn dùng bất biến và kiểm lúc chạy |
| DLQ redrive giữ PERMIT cũ | Replay yêu cầu đã mất quyền | Reauthorize khi redrive/execution |
| Ack trước DB commit | Mất job/không thể phục hồi | Persist outcome rồi ack |
| Có outbox nên bỏ idempotency | Duplicate message vẫn gây side effect | Business idempotency ở consumer/downstream |
| Chỉ dedup theo broker message ID | Relay retry có message ID mới | Stable job/business operation ID |
| Lease hết hạn nhưng W1 vẫn ghi | Stale worker ghi đè | Fencing tại resource owner |
| Cache quyền chỉ theo queue name | Dùng PERMIT chéo actor/resource | Key/context/revocation phù hợp |
| Event chứa raw credentials/PII | DLQ/log leakage | Payload minimization + encryption/ACL |
| PIP lỗi rồi fallback privileged | Fail-open | Không có PERMIT thì không thực thi |
| Audit chỉ log consumer identity | Mất actor/root provenance | Log actor + producer + worker + outcome |
| CORS/HTTP guard mà worker không check | Bypass qua messaging | Domain authorization boundary |

## 35. Danh mục quyền theo hệ thống và nguồn bằng chứng

Để triển khai nhất quán, xây **permission catalog**:

| Permission | Subject | Resource và scope | Bằng chứng |
| --- | --- | --- | --- |
| `invoice:request-export` | Human/app actor | Invoice@tenant | Membership/ACL/state/context |
| `queue:send` | Producer workload | `invoice-export-requests` | Broker IAM/ACL |
| `queue:receive` | Consumer workload | Queue/subscription | Broker IAM/ACL |
| `queue:ack` | Consumer workload | Delivery/group tương ứng | Broker IAM/ACL |
| `job:execute-export` | Worker + root authority | Job/Invoice@tenant | Job provenance + PDP |
| `invoice:export` | Actor/service theo policy | Invoice@tenant | Object/ABAC/delegation |
| `file:create-export` | Worker/capability | File kết quả đúng scope | Owner-service PEP |
| `file:download-export` | Recipient | Export file@tenant | File ACL/expiry/actor |
| `queue:inspect-dlq` | Ops | DLQ cụ thể | Admin policy + audit |
| `queue:redrive` | Ops đã được phê duyệt | Message/queue nguồn–đích | Approval + policy |
| `queue:purge` | Admin hạn chế | Queue cụ thể | Change/incident approval |
| `policy:update-queue-acl` | Security/platform admin | Destination và principals | PAP/SoD/review |

Mỗi permission phải được gắn với **action và scope thực tế**, không phải một cờ `isAdmin` duy nhất. Nếu broker không hỗ trợ ràng buộc chi tiết tới message type, cần bổ sung phân tách destination và consumer/producer checks ở ứng dụng; không tự tuyên bố broker đang kiểm object-level permission.

## 36. Ma trận kiểm thử Queue authorization

Kiểm thử cần có **hai tenant, producer hợp lệ/không hợp lệ, worker và broker credentials riêng**, job store authoritative, resource store, fake clock, retry, DLQ và failure injection. Chỉ kiểm mã HTTP hoặc ack là **chưa đủ**; cần kiểm **database, file, event/outbox, audit và recipient**.

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| QA01 | u18 exporter@T1 yêu cầu export INV-42@T1 | Có thể enqueue khi đủ mọi rule |
| QA02 | u17 viewer@T1 yêu cầu export INV-42 | Không tạo job/outbox |
| QA03 | u90 exporter@T2 yêu cầu export INV-42@T1 | Không tạo job cross-tenant |
| QA04 | u18 gửi path T2 nhưng chỉ có membership T1 | Tenant resolver không cấp T2 |
| QA05 | Client tự thêm `authorized=true` trong body | Không đổi quyết định |
| QA06 | Client cố chọn destination `admin-purge-queue` | API không publish tùy chọn trái policy |
| QA07 | `export-api` gửi vào queue export được phép | Broker cho publish đúng destination |
| QA08 | `export-api` gửi vào queue payment-release | Broker ACL chặn |
| QA09 | User credential trực tiếp publish vào internal queue | Broker chặn nếu không được cấp |
| QA10 | `export-worker` consume queue được phân công | Được broker cho nhận message |
| QA11 | `export-worker` publish event `InvoiceApproved` | Broker chặn nếu không là publisher |
| QA12 | Worker thường thử `queue:purge` | Không có quyền |
| QA13 | Producer thường thử đọc/purge DLQ | Không có quyền |
| QA14 | Ops chỉ có inspect, cố redrive DLQ | Không redrive |
| QA15 | Ops redrive có approval đúng queue/scope | Có thể redrive, job vẫn phải authorize |
| QA16 | Message đúng schema, job ID tồn tại và thuộc T1 | Được xét tiếp, chưa mặc định PERMIT |
| QA17 | Message `tenantId=T2` nhưng job J-901 thuộc T1 | DENY/quarantine, không tạo file |
| QA18 | Message `resourceId=INV-90` nhưng job chỉ INV-42 | DENY |
| QA19 | Message giả `requestedByActorId=u19` | Không dùng quyền của u19 |
| QA20 | Message schema version không hỗ trợ | Không thực thi, quarantine |
| QA21 | Message type lạ `payment.release` ở export queue | Không gọi handler release |
| QA22 | Message ID bị dùng lại ở hai lần delivery khác nhau | Dedup/provenance theo contract, không dùng ID làm quyền |
| QA23 | Message thiếu tenant/job ID | Reject trước khi gọi owner service |
| QA24 | Producer bị giả ở trường `producerService` của JSON | Field không là bằng chứng nguồn |
| QA25 | Outbox/job record không tồn tại, message tồn tại | Không thực thi; xử lý điều tra/quarantine |
| QA26 | Message đã gửi bởi untrusted producer, dù body hợp lệ | Không chấp nhận theo trust model |
| QA27 | Job hết `validUntilUtc` | Không export |
| QA28 | Message vượt maximum age theo policy | Không export |
| QA29 | Worker clock/client timestamp bị giả | Dùng trusted clock, không mở rộng quyền |
| QA30 | u18 bị revoke exporter sau enqueue, trước execute | Chặn theo authorize-at-use |
| QA31 | u18 bị hủy T1 membership | Không export |
| QA32 | INV-42 chuyển thành deleted trước execute | Không export |
| QA33 | INV-42 chuyển classification restricted | Không export theo policy mẫu |
| QA34 | INV-43 còn draft, user có exporter role | Không export vì state không cho phép |
| QA35 | Resource thuộc T2 dù job/payload ghi T1 | Không dùng T1 để truy vấn/công bố T2 |
| QA36 | Worker dùng credential DB rộng và actor thiếu quyền | PEP owner service chặn |
| QA37 | u18 muốn gửi export tới recipient u90 của T2 | Chặn nếu không có share policy riêng |
| QA38 | Worker tạo file đúng invoice nhưng bucket/public ACL sai | Không công bố file trái quyền |
| QA39 | Token/signed URL cũ được phát lại ngoài TTL | Không cấp mới; enforce capability policy |
| QA40 | Hệ thống dùng scoped capability hợp lệ khi actor đã revoke | Theo capability contract đã phê duyệt, không ngầm mở quyền |
| QA41 | Impersonation STOPPED nhưng job dùng IMP ID cũ | Không dùng quyền IMP đã chấm dứt |
| QA42 | Creator thanh toán dùng worker tự approve giao dịch của mình | SoD vẫn chặn |
| QA43 | Group/role của actor đổi trong lúc queue backlog | At-use check dùng version hiện hành |
| QA44 | PIP timeout khi load membership | Không thực thi, retry có giới hạn |
| QA45 | PDP trả `INDETERMINATE` | Không biến thành PERMIT |
| QA46 | Policy version không nạp được | Fail closed; không thực thi |
| QA47 | Job đã completed, broker redeliver cùng message | Không tạo side effect lần hai |
| QA48 | Outbox relay publish hai lần với hai message IDs | Dedup theo business job ID |
| QA49 | Worker crash sau khi file tạo trước khi complete job | Retry idempotent, không tạo file thứ hai |
| QA50 | Worker crash trước ack nhưng outcome đã commit | Re-delivery trả outcome cũ và ack |
| QA51 | Worker ack trước DB commit rồi process crash | Test phát hiện khả năng mất job |
| QA52 | Hai worker claim J-901 đồng thời | Chỉ một lease/fencing winner được tác động |
| QA53 | W1 lease token=11 bị W2 token=12 thay thế | Owner không chấp nhận stale token=11 |
| QA54 | Worker nhận message sau visibility timeout | Retry tuân lease, TTL và policy |
| QA55 | Retry kéo expiry từ 15 phút thành 2 giờ | Không được tự sửa expiry |
| QA56 | DLQ redrive message khi actor không có quyền nữa | Không export |
| QA57 | DLQ operator sửa tenant/action để job thành công | Không chấp nhận sửa trái policy |
| QA58 | DLQ chứa PII/secret trong log/trace | Test phát hiện và cải thiện data minimization |
| QA59 | KMS decrypt không được cấp cho consumer khác | Không giải mã payload |
| QA60 | Message có chữ ký đúng nhưng object khác tenant | Chữ ký không thay object authz |
| QA61 | Event `InvoiceApproved` giả do client publish | Không coi là fact đã commit |
| QA62 | Invoice owner phát event sau commit từ outbox | Consumer có thể xử lý fact đáng tin |
| QA63 | Replaying `InvoiceApproved` cập nhật projection hai lần | Idempotency/version ngăn double apply |
| QA64 | Event version cũ tới sau version mới | Không rollback projection sai |
| QA65 | Event gap chưa đủ source data | Không đoán thiếu state để cấp quyền |
| QA66 | Consumer event dùng event để tự release payment | Action mới có policy/approval riêng |
| QA67 | Topic chung đưa message T1/T2 vào worker song song | Tenant context không lẫn |
| QA68 | Partition key giả `tenantId=T2` | Không thay verified tenant |
| QA69 | Consumer đổi offset bỏ message mà chưa lưu outcome | Test phát hiện data loss |
| QA70 | Audit nói `PERMIT` nhưng file service thất bại | Execution result không giả success |
| QA71 | API enqueue bị DENY nhưng outbox vẫn có message | Test FAIL, sửa atomic boundary |
| QA72 | API trả `403` nhưng worker vẫn xuất file | Test FAIL, tìm queue bypass |
| QA73 | Shared cache trả kết quả T1 cho actor ở T2 | Không rò file/metadata |
| QA74 | Xuất file đúng tenant nhưng field nhạy cảm không được phép | Field projection phải chặn |
| QA75 | Admin đổi ACL queue mà không review/audit | Test kiểm soát change governance |

### Bất biến dùng cho test tự động

```text
Producer không có quyền send destination
  => Broker không nhận message.

Actor không có business action trên resource/tenant
  => API không enqueue và worker không được thực thi theo contract.

message.attributes.tenantId != authoritativeJob.tenantId
  => Không dùng message để truy vấn hoặc xuất dữ liệu.

Business job đã hoàn thành với jobId=J-901
  => Duplicate delivery không tạo thêm side effect nghiệp vụ.

Job hoặc authority hết hạn/revoked theo authorize-at-use
  => Không có PERMIT mới cho execution.

PIP/PDP không trả PERMIT cuối hợp lệ
  => Không commit action hoặc phát file/event trái quyền.

Consumer bị mất lease/fencing quyền ghi
  => Không được owner service chấp nhận side effect cũ.

DLQ redrive được phép
  => Không tự khôi phục quyền nghiệp vụ cũ.
```

Không nên chỉ mock **PDP trả DENY** rồi coi mọi bước đúng. Phải có integration test với **DB, queue emulator/test instance, worker, owner service, outbox và object storage test**, bao gồm kiểm tra bytes/correlations và hậu quả sau commit.

## 37. Ví dụ test TypeScript cho job bị từ chối và duplicate delivery

Đoạn sau là **pseudocode kiểm thử** dùng helper giả định, không phải package có sẵn. Mỗi test cần fixture độc lập hoặc database transaction/reset.

```ts
describe("queue authorization", () => {
  test("viewer cannot create an export job", async () => {
    const before = await testDb.exportJobCount("T1");
    const outboxBefore = await testDb.outboxCount("T1");
    const response = await testApi.post(
      "/tenants/T1/invoices/INV-42/export",
      { session: fixtures.u17ViewerT1 }
    );
    expect([403, 404]).toContain(response.status);
    expect(await testDb.exportJobCount("T1")).toBe(before);
    expect(await testDb.outboxCount("T1")).toBe(outboxBefore);
  });

  test("cross-tenant forged message cannot export invoice", async () => {
    const committedJob = await fixtures.createAuthorizedExportJob({
      actorId: "u18",
      tenantId: "T1",
      invoiceId: "INV-42",
    });
    const tamperedMessage = {
      ...fixtures.validEnvelopeFor(committedJob),
      tenantId: "T2",
    };
    const before = await testFiles.listForTenant("T2");
    const result = await testWorker.deliver(tamperedMessage);
    expect(["DENIED", "QUARANTINED"]).toContain(result.outcome);
    expect(await testFiles.listForTenant("T2")).toEqual(before);
  });

  test("replay after permission revocation cannot run", async () => {
    const job = await fixtures.createAuthorizedExportJob({
      actorId: "u18", tenantId: "T1", invoiceId: "INV-42",
    });
    await fixtures.revokeRole("u18", "finance_exporter", "T1");
    const before = await testFiles.listForJob(job.id);
    const result = await testWorker.deliver(
      fixtures.validEnvelopeFor(job)
    );
    expect(result.outcome).toBe("DENIED");
    expect(await testFiles.listForJob(job.id)).toEqual(before);
  });

  test("at-least-once redelivery does not create duplicate file", async () => {
    const job = await fixtures.createAuthorizedExportJob({
      actorId: "u18", tenantId: "T1", invoiceId: "INV-42",
    });
    const envelope = fixtures.validEnvelopeFor(job);
    await testWorker.deliver(envelope);
    await testWorker.deliver(envelope);
    const files = await testFiles.listForJob(job.id);
    expect(files).toHaveLength(1);
    expect(await testDb.jobState(job.id)).toBe("completed");
  });
});
```

Ở test role revoke, cần bảo đảm hạ tầng kiểm thử thực sự áp **revocation consistency contract** trước khi delivery; nếu không, kết quả có thể phụ thuộc độ trễ IAM. Ở test duplicate, cần **tạo cùng business job ID** và kiểm **file/recipient/outbox**, không chỉ `ackCount`.

### Test cạnh tranh W1/W2 bằng barrier

```text
1. W1 claim J-901, fencing=11, tạm dừng ngay trước output commit.
2. Advance clock/expire lease theo hạ tầng test.
3. W2 claim J-901, fencing=12 và hoàn tất một lần.
4. Thả W1 tiếp tục.
5. Kiểm owner service từ chối output với fencing=11.
6. Đối chiếu files, job outcome, audit và delivery retries.
```

Nếu file service không hỗ trợ fencing mà chỉ có idempotency key, phải thử tình huống W1 và W2 nhận **hai snapshot quyền khác nhau**: cùng job ID có thể giúp tránh tạo hai file nhưng vẫn cần **bảo đảm việc công bố file tuân chính sách quyền cuối**. Không tuyên bố strict revoke chỉ dựa trên dedup.

## 38. Bài tập thực hành: Queue authorization cho SaaS thanh toán

Một công ty xây portal thanh toán có hai tenant A và B:

```text
Role:
  payment_maker, payment_checker, report_exporter, tenant_admin

Object:
  Payment {
    id, tenantId, createdBy, beneficiaryAccountId,
    status, amountMinorUnits, version, approvalHistory
  }

Destinations:
  payments-submit-commands
  payments-release-commands
  payment-events
  payments-dead-letter
```

Người dùng **Lan** là `payment_maker@A`, tạo `PAY-A1`; **Minh** là `payment_checker@A`, được phép release một số thanh toán trong hạn mức và có MFA. **Phúc** có role `payment_checker@B` nhưng không có membership A. Một `payments-worker` dùng service credential có thể đọc database đa tenant; event `PaymentReleased` chỉ được phát bởi payment owner service sau khi commit.

Đội vận hành muốn retry command khi broker lỗi, có DLQ để redrive và một job batch để export các payment đã release. Quản trị viên broker có quyền đổi ACL nhưng **không tự có quyền release payment**.

**Nhiệm vụ:**

1. Lập ma trận **principal × broker operation × queue/topic** cho producer, consumer, security admin, DLQ operator.
2. Định nghĩa **command** `PaymentReleaseRequested` và **event** `PaymentReleased`; giải thích khi nào dùng mỗi loại.
3. Mô tả quyền `payment:request-release`, `payment:release`, `queue:send` và `queue:redrive` là các action riêng.
4. Xây policy kết hợp RBAC, tenant, state, hạn mức, MFA và **SoD**: Lan không tự release PAY-A1.
5. Thiết kế envelope tối thiểu không chứa tài khoản ngân hàng, session token hoặc quyền tự khai.
6. Chọn cách xác minh publisher/issuer, cùng authoritative job record hoặc chữ ký theo trust model.
7. Quyết định job thanh toán cần authorize-at-enqueue và at-use như thế nào; giải thích độ trễ revoke.
8. Viết handler worker kiểm quyền **actor thật**, không dùng `payments-worker` làm checker độc lập.
9. Chống việc Phúc ở B sửa `tenantId=A` để release PAY-A1.
10. Thiết kế SQL tenant predicate, state/version guard và transaction outbox phát `PaymentReleased` **chỉ sau commit**.
11. Xây idempotency key cho release payment và cam kết external payment provider ở tình huống timeout.
12. Thiết kế lease/fencing để W1 stale không ghi đè W2 khi queue redeliver.
13. Định nghĩa DLQ inspect/redrive/purge ACL, approval và lịch sử kiểm toán.
14. Giải thích vì sao retry lại một command sau khi actor bị revoke có thể bị chặn, còn replay `PaymentReleased` cho projection không phải duyệt payment lần nữa.
15. Viết checklist tránh gửi message chứa PII/secret sang queue/log/DLQ.
16. Viết **ít nhất 20 ca test** bao gồm forged producer, forged tenant, missing permission, SoD, expired job, duplicate delivery, W1 stale, policy outage và output side effect.
17. Đề xuất audit nối `requestId`, `jobId`, `messageId`, actor, producer, consumer, policy, commit và ack.
18. Định nghĩa quy trình incident nếu job release bị DENY nhưng tài khoản vẫn bị trừ tiền.

**Gợi ý đối chiếu:** Broker cho `payments-worker` consume không tự cấp quyền giải ngân thay Lan; `PaymentReleased` là fact từ giao dịch đã commit, không phải lệnh client được quyền tự phát; redrive một command cũ phải **đánh giá lại thẩm quyền**, và nếu side effect tài chính đã hoàn thành trước crash, retry cần idempotency/reconciliation thay vì chuyển tiền lần nữa.

## 39. Checklist triển khai Queue authorization

- [ ] Phân biệt quyền broker với quyền nghiệp vụ trên từng job/event.
- [ ] Có inventory producer, broker, destination, subscription, consumer group, worker, DLQ và owner service.
- [ ] Workload identity được xác thực; không dùng chung superuser credential cho mọi service.
- [ ] ACL broker giới hạn send, receive, ack, purge, redrive và policy admin theo scope.
- [ ] Queue/topic/consumer group khác nhau được quản trị đúng permission; không suy quyền từ tên queue.
- [ ] Chỉ publisher đã được review phát event sự thật từ owner/outbox đáng tin.
- [ ] Phân biệt command yêu cầu action với event sau commit; không dùng tên event làm quyền.
- [ ] API producer kiểm user, action, tenant/object và context **trước enqueue**.
- [ ] Routing/action/destination do server quyết định, không lấy từ payload tự khai.
- [ ] Envelope có schema version, job ID, message type và correlation; hạn chế dữ liệu nhạy cảm.
- [ ] Consumer xác minh nguồn, schema, job store, tenant, resource và worker/destination.
- [ ] `requestedByActorId` và `producerService` trong message không tự là identity đã xác minh.
- [ ] Authorize-at-enqueue, authorize-at-use hoặc scoped capability được lựa chọn **tường minh**.
- [ ] Job TTL, role revocation, impersonation/delegation expiry được áp theo contract đã duyệt.
- [ ] Tenant/job/resource/output/recipient scope được đối chiếu tại nguồn có thẩm quyền.
- [ ] RBAC, ABAC, object permission, field policy, MFA và SoD vẫn áp qua queue.
- [ ] Consumer/owner-service PEP không bị bypass bởi service account đặc quyền.
- [ ] Không dùng biến global tenant hoặc cache decision thiếu actor/resource/policy context.
- [ ] Có transactional outbox/inbox hoặc cơ chế nhất quán tương đương cho business records.
- [ ] Duplicate delivery được xử lý bằng idempotency key nghiệp vụ ổn định.
- [ ] Lease, visibility timeout và fencing xử lý stale worker ở điểm side effect.
- [ ] Ack/offset chỉ hoàn tất sau outcome hoặc quarantine bền vững theo policy.
- [ ] Retry có backoff, attempt budget, expiry, phân biệt lỗi vĩnh viễn/tạm thời.
- [ ] DLQ payload có ACL, retention, redrive approval; replay không tự khôi phục PERMIT.
- [ ] Event projector có idempotency, aggregate version và xử lý out-of-order/gap.
- [ ] TLS/KMS và bảo vệ dữ liệu nghỉ/đang truyền; queue/DLQ không chứa secret không cần thiết.
- [ ] File/email/webhook recipient được authorize, không chỉ job creation.
- [ ] Policy/PIP/PDP thiếu dữ kiện hoặc lỗi không fallback privileged allow.
- [ ] Audit nối actor–producer–worker–job–tenant–policy–outcome–ack và không ghi secret.
- [ ] Kiểm thử broker IAM lẫn business PDP, tenant, revoked/expired authority, DLQ, duplicate, concurrency.
- [ ] Negative tests kiểm tra **không có side effect**: DB, file, payment, outbox, event và recipient.
- [ ] Policy/ACL updates có review, version, approval, rollback và kiểm tra sau triển khai.

## 40. Ghi nhớ

**Queue authorization không dừng ở câu hỏi “worker có được đọc queue không?”.** Một hệ thống an toàn phải áp dụng **least-privilege broker IAM** cho producer/consumer/admin và **business authorization** trên đúng actor, action, resource, tenant, context ở những điểm được policy yêu cầu. Command chưa thực thi không giống event đã commit; payload không tự chứng minh actor, nguồn phát hay quyền. Khi job đi qua retry, DLQ hoặc nhiều service, phải giữ **provenance, quyền được thu hẹp, revocation, idempotency, tenant isolation và kiểm soát side effect tại owner service**. **Không có `PERMIT` cuối hợp lệ thì không được thực thi hành động bảo vệ; message được nhận hoặc ack thành công chưa đủ chứng minh nghiệp vụ được phép hoặc đã thành công.**
