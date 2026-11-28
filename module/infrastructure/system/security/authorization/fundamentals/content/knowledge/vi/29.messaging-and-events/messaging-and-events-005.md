# Event subscription — Phân quyền đăng ký và nhận luồng sự kiện

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **event subscription** là gì và phân biệt **quyền đăng ký luồng** với **quyền nhận từng sự kiện**, **quyền đọc lịch sử/replay**, **quyền publish** và **quyền quản lý subscription**.
2. Biểu diễn quyết định cấp quyền theo **subject – action – resource – context** cho subscription, tenant, topic, event, object, field và consumer group; kết hợp RBAC, ABAC, ReBAC/ownership, purpose và delegation.
3. Thiết kế thực thi ở **server-side PEP/PDP/PIP** và broker, không tin topic, filter, consumer ID, tenant hoặc scope do client khai; không coi việc đăng ký thành công là quyền truy cập vĩnh viễn.
4. Bảo vệ **SSE, WebSocket, webhook, queue/pub-sub, Kafka, AMQP hoặc MQTT** khỏi cross-tenant leakage, wildcard topic, confused deputy, replay trái phép, stale permissions và rò dữ liệu qua metadata.
5. Áp dụng mã TypeScript, SQL, sơ đồ, ma trận kiểm thử và audit để bảo vệ vòng đời **subscribe → activate → deliver → ack/retry/replay → revoke/expire**; xác định giới hạn nhất quán và điều kiện **deny by default / fail closed**.

## 1. Event subscription là gì?

Trong hệ thống hướng sự kiện, **producer** công bố một sự kiện khi có thay đổi, chẳng hạn tài liệu được cập nhật hoặc hóa đơn được duyệt. **Subscriber/consumer** đăng ký một kênh, loại sự kiện hoặc nguồn dữ liệu để nhận những sự kiện phù hợp khi chúng xuất hiện.

~~~text
Document Service (producer)
    |
    | document.updated {tenant=T-A, document=D-101}
    v
Event Broker / Stream
    |
    +--> Subscriber của Lan: được nhận update của D-101?
    |
    +--> Subscriber của Minh: chỉ được xem D-102?
    |
    +--> Subscriber ngoài T-A: không được nhận event T-A.
~~~

**Subscription là một tài nguyên cần phân quyền**, không đơn thuần là một cú click “Follow”. Nó có thể làm lộ:

- Sự tồn tại, tên, ID hoặc trạng thái của đối tượng.
- Thời điểm thay đổi, tần suất nghiệp vụ và hoạt động của người dùng.
- Dữ liệu nhạy cảm nằm trong payload, header, topic name hay key.
- Thông tin xuyên tenant nếu đăng ký sai scope.
- Lịch sử sự kiện khi replay hoặc reset offset.

### Ví dụ đa tenant

Tenant `T-A` có document `D-101` của Lan và `D-102` của Hà. Minh có role `viewer` nhưng chỉ có quyền đọc `D-101`. Tenant `T-B` có `D-901`.

Nếu Minh đăng ký:

~~~json
{
  "tenantId": "T-A",
  "eventTypes": ["document.updated"],
  "resourceIds": ["D-101"],
  "deliveryChannel": "sse"
}
~~~

thì hệ thống có thể cho phép subscription trên `D-101` nếu Minh có permission **subscribe** và quyền nhận event phù hợp. Nhưng nếu Minh đổi `resourceIds` thành `["*"]` hoặc thêm `D-901` của `T-B`, server phải **kiểm scope thật**, không tin bộ lọc do browser khai.

**Đăng ký thành công không phải Permit cho mọi sự kiện sẽ xuất hiện trong tương lai.** Role, owner, membership, classification, event type và policy có thể đổi khi subscription còn hoạt động.

## 2. Năm hành động authorization khác nhau

| Action | Ý nghĩa | Điểm kiểm soát |
| --- | --- | --- |
| `event.subscription.create` | Tạo một subscription mới | Ai đăng ký loại event/resource/tenant nào? |
| `event.subscription.read` | Xem metadata subscription | Ai được liệt kê subscription, endpoint, secret metadata? |
| `event.subscription.update` | Đổi filter, topic, channel, delivery setting | Mọi scope mới có còn hợp lệ? |
| `event.subscription.delete` | Hủy subscription hoặc tắt delivery | Actor là owner/manager được ủy quyền? |
| `event.deliver` | Gửi một event cụ thể cho subscriber | Event/object/field còn nằm trong quyền hiện tại? |
| `event.history.read` | Đọc lại sự kiện cũ hoặc backfill | Thời gian, retention, resource history, purpose? |
| `event.consumer.ack` | Xác nhận đã xử lý delivery | Đúng consumer/subscription/delivery ID? |
| `event.publish` | Producer được phép phát sự kiện | Danh tính producer, event type và tenant/resource? |

**Không gom mọi hành động vào một cờ `canUseEvents`.** Một consumer được phép tạo subscription có thể không được thay đổi filter thành wildcard, xem secret webhook của consumer khác, reset offset hay publish sự kiện giả.

### Đăng ký khác đọc dữ liệu

~~~text
Minh có event.subscription.create
Minh KHÔNG có document.read(D-102)

=> Minh không được tạo subscription giúp nhận payload D-102
   chỉ vì có quyền gọi function "create subscription".
~~~

Tương tự, subscriber được nhận **document.updated** của `D-101` không đương nhiên có quyền nhận **document.securityPolicy.changed**, **user.privateData.updated** hoặc toàn bộ nội dung document.

## 3. Mô hình các chủ thể và tài nguyên

Đối với message/event, cần phân biệt nhiều identity:

| Identity | Vai trò | Không được nhầm |
| --- | --- | --- |
| **Producer principal** | Dịch vụ phát sự kiện | Không tự đại diện cho subject của mọi event |
| **Requesting actor** | Người/app tạo subscription qua API | Không phải broker superuser |
| **Subscription owner** | Chủ thể chịu trách nhiệm quản lý subscription | Không tự có quyền nhận mọi event |
| **Delivery recipient** | User/service/webhook thực nhận dữ liệu | Phải có destination/scope được kiểm |
| **Consumer service principal** | Worker dùng credential kết nối broker | Quyền kỹ thuật không thay domain permission |
| **Effective subject** | User/tenant được đại diện khi có delegation | Cần kiểm grant, TTL và actor thực |
| **Broker identity** | Credential xác thực tới topic/group | Broker ACL không tự đủ cho object-level |

Ví dụ subscription được tạo bởi Lan để nhận event vào một webhook của app đối tác. Phải xác định **ai được ủy quyền tạo**, **app đối tác có được nhận dữ liệu này không**, **destination nào được chấp nhận**, và **worker nào có quyền gửi**. Một JWT service hợp lệ không tự cấp quyền đọc dữ liệu của mọi tenant.

### Resource hierarchy

~~~text
Tenant T-A
  Project P-7
    Document D-101
      event: document.updated
      event: document.approved
      event: document.confidentialField.changed
  Project P-8
    Document D-102

Subscription S-8:
  tenantId=T-A
  subscriber=Minh
  allowed resourceId=D-101
  eventType=document.updated
  delivery=sse
~~~

Nếu quyền đọc tài liệu đến từ project membership, cần xét **quan hệ hiện hành** và nguyên tắc kế thừa/break inheritance. Một subscription không làm user thành owner của document hoặc thành member của project.

## 4. Kết hợp event subscription với RBAC, ABAC, ReBAC và tenant

Giả sử:

~~~text
Subject: Minh
Action:  event.subscription.create
Target:  document.updated của D-101
Context:
  tenant=T-A
  active membership=T-A
  authorized purpose=project-updates
  subscription expires in 24h
  delivery=sse
~~~

**RBAC** có thể cho user quyền `event.subscription.create`, nhưng **object-level** vẫn quyết định document nào thuộc scope. **ABAC** quyết định event type, classification, mục đích, thời hạn, device/case hoặc delivery channel. **Tenant isolation** ngăn user dùng role `T-A` để nhận `T-B`. **ReBAC** kiểm user có liên hệ owner, editor, project member hoặc ACL reader với object hiện tại.

### Rule minh họa

~~~text
PERMIT event.subscription.create IF
  authenticated(actor)
  AND activeMembership(actor, target.tenantId)
  AND hasPermission(actor, tenant, event.subscription.create)
  AND subscriberEligible(actor, deliveryIdentity, tenant)
  AND every requested resource belongs to tenant
  AND every requested (resource,eventType) pair is subscribable
  AND actor currently allowed to receive that event class for resource
  AND requested filter/fields are within server-allowed scope
  AND TTL/delivery destination/quotas are within policy
  AND no applicable explicit deny or SoD restriction

ELSE: không tạo subscription.
~~~

**Quyền được nhận event** có thể tương ứng với `document.read`, `document.events.read` hoặc permission riêng như `document.auditTrail.subscribe`. Không có quy tắc tất cả event tài liệu đều phải dùng cùng permission read; **event chứa gì** quyết định yêu cầu permission.

## 5. Subscribe-time vs delivery-time authorization

Đây là phân biệt quan trọng nhất của bài học:

| Thời điểm | Câu hỏi | Kiểm soát bắt buộc |
| --- | --- | --- |
| **Tạo subscription** | Actor được theo dõi scope/event type này ngay lúc này không? | Role, object, tenant, allowlisted scope, TTL |
| **Kích hoạt/kết nối** | Credential/session hiện tại còn hợp lệ? | Subscriber identity, token, tenant, status |
| **Deliver từng event** | Event E của resource R có thể gửi cho recipient hiện tại? | Event type, resource/field permission, status/revoke |
| **Ack** | Caller có quyền xác nhận delivery này? | Subscription/consumer group/delivery binding |
| **Retry** | Event sau lỗi có còn trong quyền recipient? | Quy tắc freshness/revalidation, không bypass |
| **Replay/backfill** | Recipient có quyền xem lịch sử quá khứ không? | Time range, retention, historical policy, event field |
| **Update** | Scope sau sửa đổi có tăng quyền không? | Đánh giá **toàn bộ scope mới** |
| **Revoke/expire** | Có dừng delivery và credential/cache/connection không? | Status/version, propagation/TTL và audit |

~~~text
T1: Minh có quyền D-101 -> tạo subscription S-8 -> Permit.
T2: Minh bị xóa khỏi project hoặc D-101 đổi owner/classification.
T3: Event E-99 (D-101) xuất hiện.

Sai:  "S-8 đã Permit lúc T1 nên gửi payload ở T3".
Đúng: Xác định policy freshness và kiểm quyền ở delivery T3;
      nếu chính sách continuous authorization thì Deny.
~~~

### Một câu hỏi khó: đã có quyền lúc event xảy ra, nhưng mất quyền khi nhận

Nếu broker có backlog, event phát lúc user còn quyền nhưng giao trễ sau revoke. Có hai mô hình:

- **Current-authority model:** người nhận phải còn được phép tại thời điểm giao. Đây là lựa chọn chính của bài cho dữ liệu nhạy cảm.
- **Entitlement-at-event-time model:** quyền được chốt khi sự kiện xảy ra theo một contract rõ; cần chứng minh căn cứ cấp, expiry, revocation policy, encryption và giảm rủi ro dữ liệu giữ trong hàng đợi.

**Không ngầm mặc định một mô hình áp dụng cho tất cả.** Với event chứa dữ liệu nhạy cảm, current-authority thường giúp tránh grant cũ còn nhận tiếp; triển khai mạnh tới mức nào phụ thuộc broker, snapshot transaction và chính sách revoke.

## 6. Broker ACL không thay thế domain authorization

Broker như Kafka, AMQP/RabbitMQ, MQTT hay dịch vụ pub/sub có thể hỗ trợ quyền:

~~~text
producer-service:
  WRITE tenant-A-events

subscription-dispatcher:
  READ tenant-A-events
  WRITE delivery-jobs

untrusted-client:
  NO DIRECT ACCESS to private tenant event topics
~~~

Broker ACL kiểm **principal nào được publish/consume topic, queue, exchange hoặc consumer group**. Nó có thể không hiểu **ai sở hữu D-101**, **subscriber được xem field nào**, hoặc **đã thu hồi project role chưa**.

### Hai tầng kiểm soát

~~~text
Broker-level:
  service X được READ topic "tenant-A-documents" không?

Domain-level:
  user Minh có được nhận document.updated(D-101) không?
  subscriber S-8 có đúng eventType/tenant/resource không?
  payload field nào được phép xuất hiện?
~~~

Khi một dispatcher có credential broker đọc mọi event trong `T-A`, **không được dùng credential rộng ấy làm Permit tự động để gửi mọi event cho mọi client**. Nếu client kết nối trực tiếp broker, ACL phải được thiết kế với identity/scope phù hợp hoặc broker cần hỗ trợ policy đủ mạnh; không đưa credential chung của dispatcher cho browser.

## 7. Topic và event type không tự tạo quyền

Những tên sau là ví dụ:

~~~text
tenant.T-A.document.D-101.updated
tenant.T-A.document.*
tenant.*.document.updated
audit.events
billing.payment.completed
~~~

Một attacker có thể thử wildcard `tenant.*`, topic cấp platform, sự kiện audit hoặc guess tên tài nguyên. **Tên topic không phải bằng chứng có quyền**, kể cả nó chứa tenant ID.

### Không đồng nhất filter với authorization

~~~json
{
  "topic": "all-documents",
  "filter": "tenantId == 'T-A' && documentId == 'D-101'"
}
~~~

Nếu client có thể sửa filter rồi server chuyển nguyên văn vào broker, quyền dữ liệu có thể tăng. Một filter query hợp lệ **không có nghĩa an toàn**: predicate có thể rộng hơn quyền, chạm field bí mật, hoặc dùng wildcard/OR để bỏ điều kiện tenant.

**Filter là công cụ chọn dữ liệu**, còn **authorization là ranh giới tin cậy**. Với filter tùy biến, server phải parse vào AST hạn chế, bắt buộc tenant/resource constraints, hoặc dùng builder từ **verified scope** thay vì nối chuỗi client tự khai.

### Ví dụ mở scope qua OR

~~~text
Allowed: tenantId == 'T-A' AND documentId == 'D-101'

Client thử:
  tenantId == 'T-A' AND documentId == 'D-101'
  OR tenantId == 'T-B'
~~~

Không được cho filter tự mở `T-B`. Tốt hơn, định nghĩa subscription bằng các ID/enum được validate, rồi compile filter server-side từ permission đã xác minh.

## 8. Các trường dữ liệu của subscription

Một bản ghi subscription cần đủ thông tin để kiểm tra lại và audit:

~~~json
{
  "id": "S-8",
  "tenantId": "T-A",
  "subscriberPrincipalId": "user-minh",
  "createdByActorId": "user-minh",
  "deliveryMode": "sse",
  "eventBindings": [
    { "eventType": "document.updated", "resourceId": "D-101" }
  ],
  "validFrom": "2026-11-28T10:00:00Z",
  "expiresAt": "2026-11-29T10:00:00Z",
  "status": "active",
  "version": 1,
  "policyVersion": "subscription.v2",
  "allowReplay": false
}
~~~

**Các giá trị là minh họa.** Không có nghĩa client được phép tự điền `subscriberPrincipalId`, `tenantId`, `policyVersion` hoặc `status=active` rồi đưa vào DB. Server phải:

1. Lấy actor thật từ authentication.
2. Kiểm recipient có đủ điều kiện (có thể là actor hoặc service principal được ủy quyền).
3. Resolve tenant và các resource từ nguồn tin cậy.
4. Tính eventBindings **được duyệt**, không chỉ sao chép đề nghị.
5. Giới hạn thời gian, wildcard, replay, delivery mode và fields.
6. Lưu trạng thái/version/căn cứ quyền với transaction và audit/outbox.

### Vì sao phải lưu version?

Nếu subscription bị hủy hoặc cập nhật giữa lúc event được xếp hàng và giao, dispatcher có thể giữ snapshot cũ. `version`, `status` và invalidation là một phần của cơ chế freshness; riêng trường version **không tự ngăn race** nếu dispatcher không kiểm lại.

## 9. Trình tự cấp quyền đầy đủ

~~~mermaid
sequenceDiagram
    participant U as Minh / Subscriber
    participant API as Subscription API / PEP
    participant PIP as Membership + Resource PIP
    participant PDP as Authorization PDP
    participant DB as Subscription DB
    participant PUB as Producer + Event Broker
    participant DIS as Dispatcher / Delivery PEP
    U->>API: POST /subscriptions (D-101, document.updated)
    API->>API: Verify actor and canonical create action
    API->>PIP: Load T-A membership, D-101, event policy
    PIP-->>API: Verified facts
    API->>PDP: Decide subscription.create + scope
    PDP-->>API: Permit / Deny / Indeterminate
    alt Issue Permit
      API->>DB: Commit scoped S-8 + audit
      DB-->>U: S-8 active
    else Not Permit
      API-->>U: No subscription created
    end
    PUB->>DIS: Event E-99 (D-101, tenant=T-A)
    DIS->>DB: Load S-8 current status/version/bindings
    DIS->>PIP: Current recipient, object, event, permission
    PIP-->>DIS: Verified current authorization facts
    DIS->>PDP: Decide event.deliver(E-99 -> S-8)
    PDP-->>DIS: Permit / Deny / Indeterminate
    alt Final delivery Permit
      DIS-->>U: Authorized event projection
    else Not Permit
      DIS-->>U: No sensitive event delivered
    end
~~~

Không phải mọi broker đều có thể gọi PDP cho từng message ở cùng throughput. Có thể dùng **precomputed entitlement + short TTL + version/invalidation + partitioning** nếu threat model và SLA thu hồi cho phép; phải **đo và ghi rõ stale window**, thay vì giả định mọi event đã qua broker đều được user nhận.

## 10. Đừng trộn quyền publish, subscribe và mutate state

Một producer service có quyền `event.publish(document.updated)` không đương nhiên:

- Có quyền `document.updateContent` để sửa document thật.
- Có quyền subscribe vào mọi event private.
- Được publish sự kiện `audit.events.deleted` hoặc `payment.completed`.
- Được đặt `tenantId`/`actorId` tùy ý rồi ghi nhận như một sự kiện đã xác thực.

**Event publish thường là hậu quả của một business command được cho phép**, nên ưu tiên phát bằng outbox/transaction sau khi command commit. Chỉ nhận event có provenance/producer identity hợp lệ; nếu producer phát message trực tiếp không qua business state transition, policy cần xem đó là command riêng và không tin metadata tự khai.

### Vì sao event giả nguy hiểm?

~~~json
{
  "type": "membership.roleGranted",
  "tenantId": "T-A",
  "actorId": "admin",
  "targetId": "attacker",
  "role": "tenant_admin"
}
~~~

Nếu consumer IAM chỉ đọc payload và tự gán role, một publisher không có quyền có thể nâng đặc quyền. Consumer phải xác thực nguồn event, xác minh contract, liên kết business transaction và **enforce authorization cho tác dụng thực**; không coi “message đến được queue” là Permit.

## 11. Filter và wildcard: mở rộng phạm vi một cách khó thấy

Giả sử Minh có quyền xem:

~~~text
document.updated(D-101)
document.approved(D-102)
~~~

Nếu hệ thống nhận:

~~~json
{
  "resourceIds": ["D-101", "D-102"],
  "eventTypes": ["document.updated", "document.approved"]
}
~~~

và coi đây là mọi tích của hai mảng, subscription vô tình cho thêm:

~~~text
document.approved(D-101)   // chưa được xác minh
document.updated(D-102)    // chưa được xác minh
~~~

Giống delegation, **quyền phải được kiểm từng cặp `(resource,eventType)`**. Nếu business semantics cần tích Descartes, kiểm **từng phần tử** trước khi lưu. Thiết kế rõ hơn là:

~~~json
{
  "eventBindings": [
    { "resourceId": "D-101", "eventType": "document.updated" },
    { "resourceId": "D-102", "eventType": "document.approved" }
  ]
}
~~~

### Wildcard không luôn bị cấm, nhưng phải có policy riêng

Một service indexer có thể được cấp quyền theo dõi tất cả document trong **một tập tenant xác định** để lập chỉ mục. Nhưng wildcard đó cần:

- Service principal cụ thể và application grant rõ.
- Đúng tenant(s), event type(s), classification và purpose.
- Hạn mức, TTL/rotation, retention và audit.
- Cơ chế thêm/xóa tenant không tự mở scope toàn platform.
- Authorization tại downstream để không index dữ liệu vượt quyền.

**Không mặc định cho người dùng thông thường subscribe `tenant.*` chỉ vì broker hỗ trợ wildcard.**

## 12. Field-level event authorization và data minimization

Payload của một event có thể chứa dữ liệu mà subscriber không được đọc.

~~~json
{
  "eventId": "E-99",
  "type": "document.updated",
  "tenantId": "T-A",
  "resourceId": "D-101",
  "payload": {
    "title": "Kế hoạch Q4",
    "status": "draft",
    "riskNote": "Điều tra nội bộ",
    "bankAccount": "Thông tin ngân hàng"
  }
}
~~~

Nếu actor chỉ được xem title/status, không được gửi toàn bộ event JSON rồi nhờ UI ẩn `riskNote` và `bankAccount`.

### Server tạo view cho từng loại recipient

~~~json
{
  "eventId": "E-99",
  "type": "document.updated",
  "resourceId": "D-101",
  "occurredAt": "2026-11-28T10:00:00Z",
  "changes": {
    "titleChanged": true,
    "statusChanged": false
  }
}
~~~

Một mô hình khác là event chỉ mang **ID + version**, recipient gọi API tài liệu để đọc phần còn được cấp quyền. Cách này giảm payload nhạy cảm trong broker, nhưng **metadata ID/event type/timestamp tự chúng cũng có thể nhạy cảm**. Cần đánh giá được phép lộ gì.

### Metadata và lỗi cũng cần mask

Không chỉ `payload`: header, partition key, routing key, topic name, error reason, retry details và trace baggage cũng có thể chứa ID/email/tenant. Không phát log nội bộ hoặc dead-letter payload của tenant khác cho client.

### Schema version

Khi producer thêm field mới, không nên để subscriber tự động thấy field đó chỉ vì serializer chuyển toàn bộ payload. Hãy dùng **versioned projection allowlist** và review field-level policy trước khi expose.

## 13. Các kênh delivery và ranh giới tin cậy

| Delivery mode | Subscriber nhận bằng cách nào | Điểm rủi ro chính |
| --- | --- | --- |
| **SSE (Server-Sent Events)** | HTTP stream một chiều server → browser | Session/token hết hạn, stream mở quá lâu, leak event ngoài ACL |
| **WebSocket** | Kết nối hai chiều có nhiều subscribe/unsubscribe message | Handshake hợp lệ nhưng message subscribe trái quyền, stale role |
| **Webhook** | Server gửi HTTP tới endpoint của bên nhận | Destination hijack, SSRF, secret leakage, retries sau revoke |
| **Kafka/stream consumer** | Client/service đọc partition/topic theo offset/group | Broker ACL quá rộng, replay/seek offset, group collision |
| **AMQP/queue** | Consumer nhận message từ queue/exchange binding | Queue binding wildcard, shared credential, unauthorized ack |
| **MQTT** | Subscribe topic filter, có thể dùng wildcard `+/#` | Topic ACL wildcard, retain messages, cross-tenant topic |
| **Managed pub/sub** | Cloud topic/subscription identity | IAM rộng, filter không an toàn, shared delivery endpoint |

**Không có một cơ chế authorization duy nhất phù hợp cho mọi broker.** Nhưng các câu hỏi subject/action/resource/context và boundary luôn cần được giải quyết ở nơi có đủ facts để quyết định.

### SSE

Một `GET /events/stream?documentId=D-101` có thể mở stream sau authentication. PEP phải:

1. Xác minh principal và quyền subscribe `D-101`.
2. Chỉ stream các event thuộc event bindings được cấp.
3. Tái kiểm theo policy khi permission thay đổi hoặc trước delivery dữ liệu nhạy cảm.
4. Dừng stream khi subscription hết hạn, bị revoke hoặc principal mất eligibility.
5. Không để HTTP buffering/proxy/cache phát sự kiện giữa tenant.

Chỉ auth một lần ở thời điểm mở stream **không giải quyết** việc quyền bị revoke sau nhiều giờ.

### WebSocket

~~~text
CONNECT wss://app.example.test/events
  -> authenticate connection

MESSAGE subscribe {tenantId:T-A, resourceId:D-101}
  -> authorize event.subscription.create

MESSAGE subscribe {tenantId:T-B, resourceId:D-901}
  -> Deny: không có quyền ở T-B

MESSAGE unsubscribe {subscriptionId:S-8}
  -> authorize event.subscription.delete/owner
~~~

Không tin `clientRole=admin` trong message. Có thể yêu cầu authenticated connection context, rồi kiểm từng subscribe/update/replay command với actor thật.

### Webhook

Một webhook recipient có thể được cấu hình bởi một user của tenant. Ngoài event authorization còn cần xác minh **destination**: ownership/allowlist domain, HTTPS, private network/SSRF policy, secret rotation và signature. Phần này sẽ được phân tích sâu ở mục 18.

## 14. Consumer group, offset và acknowledgements là tài nguyên

Kafka và nhiều stream platform dùng **consumer group** và offset/position để phối hợp xử lý. Nếu nhiều principal dùng chung group/credential, một consumer có thể ảnh hưởng tới quyền đọc hoặc tiến độ xử lý của consumer khác.

~~~text
tenant=T-A
  subscription=S-8
  group=tenant-A-doc-updates-reader
  offset=3481
~~~

Các action cần phân biệt:

~~~text
event.consumer.join
event.consumer.ack
event.consumer.seek
event.consumer.resetOffset
event.consumer.inspectLag
~~~

Một consumer được nhận event không nhất thiết được reset offset về đầu lịch sử hoặc ack message của subscription khác.

### Kiểm ack theo delivery identity

~~~text
PERMIT event.consumer.ack IF
  authenticated(consumerService)
  AND consumerService assigned to subscription S-8
  AND delivery belongs to S-8
  AND delivery lease/fencing token còn hợp lệ
  AND ack action nằm trong grant được cấp
~~~

Nếu chỉ kiểm `messageId` từ body rồi xóa message khỏi queue, consumer có thể ack trái phép message của tenant khác. Khi có competing consumers, nên dùng **lease/fencing/consumer ownership** để tránh stale worker xác nhận một delivery đã được chuyển cho worker khác.

### Consumer group name không nên do client tự nhận rộng

Một user tùy chọn `groupId=system-admin` không được tự có quyền tham gia group đó. Tên group, subscription ID, offset và retention scope đều cần authorization. Không để client dùng consumer group chung để đọc luồng toàn tenant nếu chỉ được đọc một object.

## 15. Replay, backfill và retained messages

**Replay** cho phép xem lại sự kiện đã xảy ra trước thời điểm hiện tại. Đây là **quyền riêng**, vì lịch sử có thể chứa tài liệu đã thu hồi, field cũ, membership cũ hoặc thông tin cá nhân cần retention.

### Không suy quyền replay từ quyền subscribe live

~~~text
Minh hiện được subscribe document.updated(D-101).
Minh yêu cầu replay 30 ngày gần nhất.
~~~

Không được tự suy live subscription ⇒ replay mọi lịch sử. Cần kiểm:

- `event.history.read` hoặc permission tương đương.
- Subscriber/recipient/case/tenant và đúng resource.
- Khoảng thời gian `from/to` trong hạn mức policy.
- Retention, dữ liệu đã xóa hoặc bị legal hold theo quy định.
- Quyền đối với từng event/resource/field và classification tương ứng.
- Quota, pagination, cursor/offset, rate limit và audit.

### Quyền hiện tại hay quyền lúc đó?

Ví dụ Minh được mời vào project hôm nay. Có được xem event của project từ 6 tháng trước không? Không có một đáp án mặc định. Policy phải định nghĩa **historical access**:

| Mô hình | Ý nghĩa | Điều cần cân nhắc |
| --- | --- | --- |
| Current resource rights | Có quyền resource hiện tại thì được xem lịch sử trong scope | Có thể lộ dữ liệu trước khi gia nhập |
| Time-bounded membership rights | Chỉ event xảy ra trong thời gian entitlement active | Cần lịch sử quyền đáng tin, xử lý backdating |
| Case/purpose-specific access | Audit/compliance được duyệt với phạm vi thời gian | Case/field masking/retention/SoD |

Không để việc seek offset về `0` tự mở lịch sử của mọi tenant.

### Retained messages

Một số broker lưu **last-known/retained message** và gửi ngay khi subscribe. Bản tin này vẫn là **delivery** cần được cấp quyền; đừng cho bypass vì nó không phải “event mới”. Nếu retained payload đã phân loại lại hoặc revoke, cần thực thi chính sách đã định trước khi gửi.

## 16. Thu hồi quyền và đóng subscription

Subscription có thể mất hiệu lực khi:

- Subscriber bị suspend, đổi role hoặc rời tenant.
- Quyền owner/project ACL của resource thay đổi.
- Subscription bị revoke, paused hoặc hết hạn.
- Resource chuyển tenant, bị xóa, chuyển classification hoặc vô hiệu hóa sharing.
- Delegation/approval/case hết hạn hoặc bị thu hồi.
- Policy version thay đổi, event type không còn được phép.
- Delivery endpoint/credential bị vô hiệu hoặc không còn thuộc recipient hợp lệ.

### Revocation không chỉ là sửa một row

~~~text
T1: revoke subscription S-8 -> DB status=revoked.
T2: Dispatcher đã prefetch event E-99 theo cache cũ.
T3: SSE socket vẫn mở / webhook retry vẫn trong queue.
T4: Event E-99 có thể vẫn bị gửi nếu không tái kiểm.
~~~

Một thiết kế thu hồi cần quản lý:

- **Version/fencing:** stale dispatcher không ghi/ack dưới grant cũ.
- **Cache invalidation:** membership, entitlement, subscription và resource version.
- **Streaming connections:** đóng/reauthorize SSE và WebSocket.
- **Queued deliveries:** cancel hoặc recheck trước khi lấy payload và gửi.
- **Webhook retry:** không tự bypass revoke vì delivery đã từng được queued.
- **Retained/signed delivery artifacts:** hạn dùng và chiến lược không phát token/URL mới.

### Không hứa thu hồi tức thì nếu hạ tầng không hỗ trợ

Với broker phân tán, một event có thể đã nằm trong socket buffer hoặc đã đến endpoint trước khi revoke commit. Cần xác định **linearization point/SLA thu hồi**, mức stale chấp nhận và cơ chế kiểm chứng. Với dữ liệu cực nhạy cảm, có thể cần **không đưa plaintext tới kênh không thể thu hồi**, dùng short-lived secure fetch theo quyền hiện tại hoặc encryption được quản lý nghiêm ngặt.

### Update subscription phải kiểm toàn bộ scope mới

Nếu Minh thay `resourceIds=["D-101"]` thành `["D-101","D-102"]`, action `event.subscription.update` **không đủ**; phải xác minh `document.updated(D-102)` cũng được phép nhận. Đừng chỉ kiểm permission update row và tin filter mới.

## 17. Đảm bảo delivery và authorization khi retry

Các hệ thống pub/sub thường có:

- **At-most-once:** có thể mất message, không retry (tùy contract).
- **At-least-once:** có thể gửi/nhận lặp, cần idempotency.
- **Exactly-once semantics:** phụ thuộc nền tảng và phạm vi transaction; không suy “một lần trên toàn hệ thống” chỉ từ nhãn broker.

**Delivery guarantee không thay authorization guarantee.**

### Idempotency cho event handler

~~~text
Idempotency key = (tenantId, subscriptionId, eventId, handlerVersion)
~~~

Consumer lưu kết quả xử lý đã commit để retry không tạo side effect lặp. Nhưng **đã xử lý một lần** không tự cho phép retry đọc dữ liệu khi subscription vừa bị revoke; policy cần xác định hành vi retry.

### Dead-letter queue (DLQ)

Message delivery lỗi có thể chuyển vào DLQ với payload đầy đủ. DLQ là **kênh chứa dữ liệu nhạy cảm**: broker ACL, retention, encryption, field redaction, tenant scope và quyền xem/chạy lại phải được kiểm. Support engineer có quyền “xem lỗi” không tự được đọc mọi payload khách hàng.

### Backpressure và quota

Một subscriber có thể mở hàng nghìn subscription hoặc yêu cầu replay lớn. Cần quota theo principal/tenant/client/event type, rate limiting, buffer limits và TTL; đây là **kiểm soát tài nguyên**, không thay policy đọc event.

### Ack và retry không được tạo role/permission mới

Một consumer handler nhận `membership.roleGranted` phải xác minh nguồn và policy của event. Retry hoặc reprocessing không được cấp role lần nữa hay vượt SoD vì một phần pipeline đã chuyển trạng thái.

## 18. Webhook delivery: destination là ranh giới bảo mật

Một webhook subscription có thể khai:

~~~json
{
  "eventBindings": [
    { "eventType": "document.updated", "resourceId": "D-101" }
  ],
  "deliveryMode": "webhook",
  "endpoint": "https://partner.example.test/hooks/documents"
}
~~~

**Không chỉ kiểm quyền event**. Endpoint có thể bị dùng cho **SSRF**, gửi dữ liệu tới domain attacker hoặc hệ thống nội bộ nếu request destination không được bảo vệ.

### Kiểm destination

| Kiểm soát | Mục tiêu |
| --- | --- |
| Chỉ HTTPS và TLS validation | Bảo vệ kênh, xác thực server |
| Domain ownership/challenge hoặc allowlist theo policy | Hạn chế chuyển event tới endpoint không thuộc recipient |
| Chống private/link-local/metadata endpoint | Giảm SSRF và đọc dịch vụ nội bộ |
| DNS resolution và redirect policy | Tránh allowlist bypass qua redirect/DNS rebinding |
| Credential/secret riêng cho từng subscription | Không reuse secret toàn tenant |
| Signature/HMAC trên payload và timestamp | Recipient xác minh nguồn và integrity |
| Replay window / event ID / idempotency | Chống replay, nhận lặp |
| Retry/backoff/quota và DLQ | Giảm flood, giữ xử lý đúng |
| Secret rotation và revoke | Hạn chế credential tồn tại vô hạn |

### Payload signature không phải authorization cho subscriber

Một HMAC hợp lệ chứng minh payload có thể được gửi bởi bên biết secret, nhưng không tự chứng minh subscriber còn quyền xem `D-101`. **Authorization của recipient phải được kiểm trước khi gửi**; chữ ký là lớp kiểm integrity/xác thực dành cho bên nhận.

### Thay endpoint có cần xác thực lại?

Có. `event.subscription.update` để đổi webhook destination phải kiểm **actor có quyền sửa**, **endpoint mới được xác minh**, **có cần step-up/approval không**, và **dữ liệu cũ có được phép gửi tới đích mới không**. Không cho attacker đổi một chữ URL rồi nhận toàn bộ event nhạy cảm.

## 19. SQL: lưu subscription có giới hạn tenant và object

Mô hình PostgreSQL minh họa: mỗi subscription gắn **một tenant**, một recipient user, một mode và một tập **cặp eventType–resourceId**. Ví dụ chưa cho wildcard, replay hoặc cross-tenant sharing.

~~~sql
CREATE TABLE tenant_memberships (
    tenant_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    status TEXT NOT NULL
      CHECK (status IN ('active', 'suspended')),
    PRIMARY KEY (tenant_id, user_id)
);

CREATE TABLE documents (
    tenant_id TEXT NOT NULL,
    id TEXT NOT NULL,
    owner_id TEXT NOT NULL,
    classification TEXT NOT NULL
      CHECK (classification IN ('normal', 'restricted')),
    status TEXT NOT NULL
      CHECK (status IN ('draft', 'approved', 'archived')),
    version BIGINT NOT NULL DEFAULT 1,
    PRIMARY KEY (tenant_id, id)
);

CREATE TABLE document_read_grants (
    tenant_id TEXT NOT NULL,
    document_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    status TEXT NOT NULL
      CHECK (status IN ('active', 'revoked')),
    PRIMARY KEY (tenant_id, document_id, user_id),
    FOREIGN KEY (tenant_id, document_id)
      REFERENCES documents(tenant_id, id),
    FOREIGN KEY (tenant_id, user_id)
      REFERENCES tenant_memberships(tenant_id, user_id)
);

CREATE TABLE subscriptions (
    tenant_id TEXT NOT NULL,
    id TEXT NOT NULL,
    subscriber_user_id TEXT NOT NULL,
    created_by_actor_id TEXT NOT NULL,
    delivery_mode TEXT NOT NULL
      CHECK (delivery_mode IN ('sse', 'websocket')),
    status TEXT NOT NULL
      CHECK (status IN ('active', 'paused', 'revoked')),
    valid_from TIMESTAMPTZ NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    version BIGINT NOT NULL DEFAULT 1,
    allow_replay BOOLEAN NOT NULL DEFAULT FALSE,
    policy_version TEXT NOT NULL,
    PRIMARY KEY (tenant_id, id),
    FOREIGN KEY (tenant_id, subscriber_user_id)
      REFERENCES tenant_memberships(tenant_id, user_id),
    CHECK (valid_from < expires_at),
    CHECK (allow_replay = FALSE)
);

CREATE TABLE subscription_event_bindings (
    tenant_id TEXT NOT NULL,
    subscription_id TEXT NOT NULL,
    resource_id TEXT NOT NULL,
    event_type TEXT NOT NULL CHECK (
      event_type IN ('document.updated', 'document.approved')
    ),
    PRIMARY KEY (tenant_id, subscription_id, resource_id, event_type),
    FOREIGN KEY (tenant_id, subscription_id)
      REFERENCES subscriptions(tenant_id, id),
    FOREIGN KEY (tenant_id, resource_id)
      REFERENCES documents(tenant_id, id)
);

CREATE INDEX idx_subscription_active_lookup
    ON subscriptions (tenant_id, status, expires_at);

CREATE INDEX idx_binding_by_event
    ON subscription_event_bindings
       (tenant_id, resource_id, event_type);
~~~

### Vì sao không lưu mảng wildcard?

Với schema này, mỗi binding bắt buộc trỏ tới **một document có thật trong cùng tenant**, sự kiện thuộc allowlist. Client không thể ghi `resource_id='*'` nếu không có document ID tương ứng. Nếu nghiệp vụ cần project-wide subscriptions, phải thêm mô hình **scope được server kiểm** với chính sách khác, không nới constraint tùy tiện.

### Schema giúp gì và chưa giúp gì?

| Bảo vệ trong schema | Chưa được schema giải quyết |
| --- | --- |
| Subscription và document cùng tenant | User có permission subscribe/read đối tượng không |
| Subscriber có bản ghi membership | Membership có còn active không |
| Event type ở allowlist | User có được subscribe event type đó không |
| Valid time range | TTL có vượt policy, grant nguồn hoặc step-up không |
| Khóa chính/tránh duplicate pair | Concurrent revoke/delivery race |
| Không replay trong ví dụ | Replay policy của một sản phẩm khác |
| Version được lưu | Dispatcher có thực sự recheck version không |

**Schema không phải PDP hoàn chỉnh.** Database foreign key chứng minh quan hệ tham chiếu, không chứng minh **authorization tại thời điểm sử dụng**.

## 20. SQL: chọn candidate subscription, không nhầm với Permit

Dispatcher có thể tìm các subscription có binding khớp event:

~~~sql
SELECT s.tenant_id, s.id, s.subscriber_user_id,
       s.version, s.delivery_mode
FROM subscriptions AS s
JOIN subscription_event_bindings AS b
  ON b.tenant_id = s.tenant_id
 AND b.subscription_id = s.id
JOIN tenant_memberships AS m
  ON m.tenant_id = s.tenant_id
 AND m.user_id = s.subscriber_user_id
WHERE s.tenant_id = :verified_event_tenant_id
  AND b.resource_id = :verified_event_resource_id
  AND b.event_type = :verified_event_type
  AND s.status = 'active'
  AND s.valid_from <= CURRENT_TIMESTAMP
  AND s.expires_at > CURRENT_TIMESTAMP
  AND m.status = 'active';
~~~

Kết quả là **candidate subscriptions**, **chưa phải danh sách recipient được Permit**. Dispatcher còn cần đánh giá:

- Event có đến từ producer đáng tin và thật sự thuộc resource/tenant không?
- Subscriber có còn owner/ACL/project relation không?
- Event type có còn cho phép với classification hiện tại không?
- Explicit deny/case/purpose/step-up có đạt không?
- Event projection nào có thể gửi?
- Subscription có bị revoke/đổi version trong lúc queue đang chạy không?

### Event ID cũng phải gắn tenant và resource

Không tin:

~~~text
event.tenantId = T-A
event.resourceId = D-101
~~~

nếu hai trường này chỉ là JSON client gửi. Producer service phải được xác thực, và event metadata phải được tạo/validate gắn với DB source of truth hoặc cơ chế provenance đủ mạnh.

### Không query subscription theo ID duy nhất rồi delivery bất kỳ

~~~sql
-- RỦI RO: không có tenant, event type, resource, recipient.
SELECT * FROM subscriptions WHERE id = :subscription_id;
~~~

Nếu ID không toàn cục hoặc user đoán được ID subscription, query dạng này có thể tạo cross-tenant BOLA. Thao tác quản lý subscription cũng phải xét owner/permission, không chỉ biết ID.

## 21. SQL: cập nhật/hủy subscription có kiểm quyền

Ví dụ hủy subscription mà actor là recipient (policy mẫu), với optimistic version:

~~~sql
UPDATE subscriptions AS s
SET status = 'revoked',
    version = version + 1
WHERE s.tenant_id = :verified_tenant_id
  AND s.id = :subscription_id
  AND s.subscriber_user_id = :authenticated_actor_id
  AND s.status <> 'revoked'
  AND s.version = :expected_version
RETURNING s.id, s.version, s.status;
~~~

Câu lệnh chỉ làm rõ **ràng buộc đối tượng và concurrency**; endpoint vẫn cần xác thực actor và action `event.subscription.delete` theo policy. Một tenant admin có quyền hủy subscription của người khác phải đi qua rule riêng, không sửa điều kiện `subscriber_user_id` tùy hứng.

### Không update filter trực tiếp

Không an toàn:

~~~sql
-- SAI: client gửi raw filter mới và có thể mở scope vượt quyền.
UPDATE subscriptions
SET filter_expression = :user_supplied_filter
WHERE id = :subscription_id;
~~~

Thay đổi tập binding phải được xét như **tạo scope mới**: trong transaction, khóa subscription, kiểm actor/owner, kiểm từng cặp `(resource,eventType)` hiện thời, rồi thay binding/đổi version và ghi audit. Nếu sau khi cập nhật có **bất kỳ binding nào chưa được Permit**, rollback toàn bộ hoặc thực thi hợp đồng partial rõ ràng.

### Chống double delivery sau revoke

Một query `SELECT active` tại T1 rồi gửi event tại T2 vẫn có race với revoke T1.5. Một hệ có yêu cầu mạnh cần cơ chế **delivery lease/version + lock/fencing và check tại điểm gửi**, hoặc kiểm quyền lại khi bên nhận fetch nội dung. Dù vậy, sau khi byte đã ra khỏi server, không thể thu hồi khỏi recipient: contract phải xác định mốc có hiệu lực.

## 22. Các kiểu TypeScript: nguồn dữ kiện đáng tin

Ví dụ tiếp theo dùng event tài liệu có hai loại được phép subscribe trong tenant. Mọi dữ liệu đánh dấu `Verified` phải được **server/PIP kiểm**, không được dựng từ body.

~~~ts
type EventType = "document.updated" | "document.approved";

type SubscriptionAction =
  | "event.subscription.create"
  | "event.subscription.read"
  | "event.subscription.delete"
  | "event.history.read";

type Role = "viewer" | "editor" | "auditor";

type Actor = {
  id: string;
  authenticated: boolean;
};

type Membership = {
  userId: string;
  tenantId: string;
  status: "active" | "suspended";
  roles: readonly Role[];
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  allowedReaderIds: readonly string[];
  classification: "normal" | "restricted";
  status: "draft" | "approved" | "archived";
  version: number;
};

type EventBinding = {
  resourceId: string;
  eventType: EventType;
};

type SubscriptionDraft = {
  tenantId: string;
  recipientUserId: string;
  eventBindings: readonly EventBinding[];
  deliveryMode: "sse" | "websocket";
  expiresAtMs: number;
  allowReplay: boolean;
};

type Subscription = SubscriptionDraft & {
  id: string;
  createdByActorId: string;
  status: "active" | "paused" | "revoked";
  validFromMs: number;
  version: number;
};

type DocumentEvent = {
  id: string;
  tenantId: string;
  resourceId: string;
  type: EventType;
  occurredAtMs: number;
  // Chỉ dùng để build projection, không serialize nguyên dạng.
  rawPayload: {
    title?: string;
    status?: string;
    riskNote?: string;
    bankAccount?: string;
  };
  producerVerified: boolean;
};

type VerifiedPolicyContext = {
  tenantId: string;
  nowMs: number;
  explicitDeny: boolean | null;
  auditObligationReady: boolean;
  stepUpVerified: boolean;
  subscriptionVersionFresh: boolean;
};

type Decision =
  | { effect: "Permit"; ruleId: string }
  | { effect: "Deny"; reasonCode: string };
~~~

### Giới hạn có chủ ý

Mô hình chỉ có **user subscription** cùng tenant, `sse/websocket`, eventType `document.updated` hoặc `document.approved`, và **không replay**. Service/app/webhook và project-wide subscription yêu cầu policy thêm. **Không dùng đoạn code này làm lý do bỏ triển khai các ranh giới đó**.

## 23. TypeScript: policy tạo subscription

Đầu vào issuer/recipient và document được PIP nạp đáng tin; request chỉ đề xuất event bindings, mode và expiry.

~~~ts
function canReadDocument(
  actorId: string,
  document: Document
): boolean {
  return document.ownerId === actorId ||
    document.allowedReaderIds.includes(actorId);
}

function hasSubscriptionCreatePermission(
  membership: Membership
): boolean {
  // Catalog ví dụ: viewer/editor có thể theo dõi event normal.
  // Auditor có policy audit riêng, không tự subscribe mọi event.
  return membership.roles.includes("viewer") ||
    membership.roles.includes("editor");
}

function decideCreateSubscription(input: {
  actor: Actor;
  draft: SubscriptionDraft;
  membership: Membership | null;
  verifiedResources: readonly Document[];
  context: VerifiedPolicyContext;
}): Decision {
  const { actor, draft, membership, verifiedResources, context } =
    input;
  const deny = (reasonCode: string): Decision => ({
    effect: "Deny", reasonCode
  });

  if (!actor.authenticated || actor.id !== draft.recipientUserId) {
    return deny("SUBSCRIBER_IDENTITY_MISMATCH");
  }
  if (!membership ||
      membership.userId !== actor.id ||
      membership.tenantId !== draft.tenantId ||
      membership.status !== "active" ||
      context.tenantId !== draft.tenantId ||
      !hasSubscriptionCreatePermission(membership)) {
    return deny("MISSING_CREATE_PERMISSION_OR_TENANT");
  }
  if (context.explicitDeny !== false) {
    return deny("EXPLICIT_DENY_OR_POLICY_UNKNOWN");
  }
  if (!context.auditObligationReady) {
    return deny("MANDATORY_AUDIT_UNAVAILABLE");
  }

  // Policy ví dụ: 24h tối đa, không replay, chỉ SSE/WebSocket.
  const MAX_TTL_MS = 24 * 60 * 60 * 1000;
  if (!Number.isSafeInteger(context.nowMs) ||
      !Number.isSafeInteger(draft.expiresAtMs) ||
      draft.expiresAtMs <= context.nowMs ||
      draft.expiresAtMs - context.nowMs > MAX_TTL_MS ||
      draft.allowReplay ||
      (draft.deliveryMode !== "sse" &&
       draft.deliveryMode !== "websocket")) {
    return deny("INVALID_DELIVERY_MODE_OR_TTL");
  }
  if (draft.eventBindings.length === 0 ||
      draft.eventBindings.length > 20) {
    return deny("INVALID_SUBSCRIPTION_SIZE");
  }

  const byId = new Map(
    verifiedResources.map(d => [d.id, d] as const)
  );
  const seen = new Set<string>();
  for (const binding of draft.eventBindings) {
    const key = binding.resourceId + "|" + binding.eventType;
    if (!binding.resourceId ||
        (binding.eventType !== "document.updated" &&
         binding.eventType !== "document.approved") ||
        seen.has(key)) {
      return deny("INVALID_OR_DUPLICATED_BINDING");
    }
    seen.add(key);
    const document = byId.get(binding.resourceId);
    if (!document || document.tenantId !== draft.tenantId) {
      return deny("RESOURCE_NOT_IN_TENANT");
    }
    if (!canReadDocument(actor.id, document)) {
      return deny("MISSING_OBJECT_READ_PERMISSION");
    }
    // Trong bài này event của restricted document không delegable
    // cho subscription thông thường.
    if (document.classification !== "normal") {
      return deny("RESTRICTED_EVENT_NOT_SUBSCRIBABLE");
    }
  }
  return { effect: "Permit", ruleId: "subscribe-scoped-doc-event.v1" };
}
~~~

### Điều hàm này bảo vệ

- Không tự subscribe thay người khác bằng `recipientUserId` do body đặt.
- Không tạo subscription tenant khác dù actor có role ở tenant hiện tại.
- Không cấp wildcard hoặc event type ngoài danh mục.
- Không lấy union events/resources rồi tự nhân scope.
- Không dùng TTL quá dài hoặc replay khi policy không cho.
- Không nhận event của document không có owner/ACL phù hợp.

### Điều chưa nằm trong ví dụ

- Mã xác thực thực tế, authorization cho delegation thay người khác, service account và webhook destination.
- Rule riêng cho mỗi event type, event classification/case/field và special audit events.
- Rate limit, quota, role hierarchy, project relationship, approval và resource ownership changed.
- Tạo row subscription **atomically** cùng với kiểm facts cần nhất quán.

Các ràng buộc đó phải có trong policy production theo nhu cầu, không tự coi TypeScript type là bằng chứng nguồn tin cậy.

## 24. TypeScript: kiểm lại quyền lúc delivery

Dispatcher không thể chỉ tìm subscription active rồi gửi. Khi có một event, cần kiểm **đúng subscription–recipient–tenant–eventType–resource** cùng quyền hiện tại.

~~~ts
function decideEventDelivery(input: {
  subscription: Subscription | null;
  recipient: Actor;
  membership: Membership | null;
  document: Document;
  event: DocumentEvent;
  context: VerifiedPolicyContext;
}): Decision {
  const { subscription, recipient, membership, document, event, context } =
    input;
  const deny = (reasonCode: string): Decision => ({
    effect: "Deny", reasonCode
  });

  if (!subscription ||
      subscription.status !== "active" ||
      !context.subscriptionVersionFresh ||
      !recipient.authenticated ||
      subscription.recipientUserId !== recipient.id) {
    return deny("SUBSCRIPTION_OR_RECIPIENT_INVALID");
  }
  if (!event.producerVerified) {
    return deny("EVENT_PRODUCER_UNVERIFIED");
  }
  if (subscription.tenantId !== event.tenantId ||
      document.tenantId !== event.tenantId ||
      context.tenantId !== event.tenantId ||
      document.id !== event.resourceId) {
    return deny("CROSS_TENANT_OR_OBJECT_MISMATCH");
  }
  if (!membership ||
      membership.userId !== recipient.id ||
      membership.tenantId !== document.tenantId ||
      membership.status !== "active" ||
      !hasSubscriptionCreatePermission(membership)) {
    return deny("RECIPIENT_NO_LONGER_ELIGIBLE");
  }
  if (!Number.isSafeInteger(context.nowMs) ||
      context.nowMs < subscription.validFromMs ||
      context.nowMs >= subscription.expiresAtMs) {
    return deny("SUBSCRIPTION_NOT_ACTIVE_IN_TIME");
  }
  if (context.explicitDeny !== false ||
      !context.auditObligationReady) {
    return deny("DENY_OR_OBLIGATION_UNVERIFIED");
  }
  if (!subscription.eventBindings.some(binding =>
    binding.resourceId === event.resourceId &&
    binding.eventType === event.type)) {
    return deny("EVENT_OUTSIDE_SUBSCRIPTION_SCOPE");
  }
  if (!canReadDocument(recipient.id, document)) {
    return deny("OBJECT_RIGHTS_REVOKED");
  }
  if (document.classification !== "normal") {
    return deny("DOCUMENT_CLASSIFICATION_CHANGED");
  }

  return { effect: "Permit", ruleId: "deliver-current-doc-event.v1" };
}
~~~

### Ba loại permission phải tách

**Quyền subscribe** được kiểm tại creation. **Quyền còn nhận event** được kiểm tại delivery. **Quyền đọc full document** hoặc field sau khi nhận ID cần kiểm **tại API đọc tài liệu**.

~~~text
S-8 đã được tạo -> không bảo đảm E-99 được deliver.
E-99 được deliver metadata -> không mở quyền đọc riskNote.
User gọi GET /documents/D-101 -> phải có Permit riêng.
~~~

### Subscription version là dữ liệu có nguồn tin cậy

`context.subscriptionVersionFresh` không phải cờ `true` từ client; dispatcher phải tính từ DB/store đã xác minh hoặc version/fencing contract an toàn. Nếu không thể xác minh status/version trong trường hợp dữ liệu nhạy cảm, **không gửi payload**.

## 25. TypeScript: projection sự kiện theo allowlist

Một event được Permit không có nghĩa có thể phát toàn bộ raw payload.

~~~ts
type AuthorizedDocumentEventView = {
  eventId: string;
  eventType: EventType;
  documentId: string;
  occurredAtMs: number;
  changes: {
    titleChanged: boolean;
    statusChanged: boolean;
  };
};

function toAuthorizedEventView(
  event: DocumentEvent
): AuthorizedDocumentEventView {
  // Chỉ gọi sau Permit cuối cùng. Field riskNote,
  // bankAccount và rawPayload không được serialize.
  return {
    eventId: event.id,
    eventType: event.type,
    documentId: event.resourceId,
    occurredAtMs: event.occurredAtMs,
    changes: {
      titleChanged: typeof event.rawPayload.title === "string",
      statusChanged: typeof event.rawPayload.status === "string"
    }
  };
}
~~~

**Caveat:** Ngay cả cờ `titleChanged` hoặc timestamp cũng có thể nhạy cảm theo nghiệp vụ. Ví dụ này giả định các metadata đó được policy cho phép; nếu không, DTO phải thu hẹp nữa. Không gọi `JSON.stringify(event)` rồi hy vọng client không đọc trường bí mật.

## 26. PEP tại API tạo subscription

Một handler cần parse input đề nghị, nhưng **không tin tenant/recipient/rights tự khai**:

~~~ts
async function createDocumentEventSubscription(
  request: Request
) {
  // Pseudocode: auth, pip, db, audit, response do ứng dụng cung cấp.
  const actor = await requireAuthenticatedActor(request);
  const tenantId = await resolveVerifiedTenantContext(actor, request);

  let draft: SubscriptionDraft;
  try {
    const body = await request.json();
    draft = parseScopedSubscriptionRequest(body, {
      authenticatedActorId: actor.id,
      verifiedTenantId: tenantId
    });
  } catch {
    return badRequest();
  }

  try {
    return await db.transaction(async tx => {
      // Nạp/lock facts trong transaction theo consistency model.
      const facts = await tx.loadVerifiedSubscriptionIssueFacts({
        actorId: actor.id,
        tenantId,
        resourceIds: draft.eventBindings.map(b => b.resourceId)
      });

      const decision = decideCreateSubscription({
        actor: { id: actor.id, authenticated: true },
        draft,
        membership: facts.membership,
        verifiedResources: facts.documents,
        context: {
          tenantId,
          nowMs: Date.now(),
          explicitDeny: facts.applicableExplicitDeny,
          auditObligationReady: facts.mandatoryAuditReady,
          stepUpVerified: facts.stepUpVerified,
          subscriptionVersionFresh: true
        }
      });
      if (decision.effect !== "Permit") return forbidden();

      const created = await tx.insertScopedSubscription({
        tenantId,
        ownerActorId: actor.id,
        recipientUserId: actor.id,
        mode: draft.deliveryMode,
        bindings: draft.eventBindings,
        expiresAtMs: draft.expiresAtMs,
        policyRule: decision.ruleId
      });
      await tx.insertAuditOutbox({
        type: "event.subscription.created",
        tenantId, actorId: actor.id,
        subscriptionId: created.id,
        approvedBindings: draft.eventBindings
      });
      return createdResponse({
        id: created.id,
        status: "active"
      });
    });
  } catch {
    // Lỗi DB/PIP/PDP không sinh subscription trái quyền.
    return serviceUnavailable();
  }
}
~~~

Các API trong đoạn code là **pseudocode minh họa**. `parseScopedSubscriptionRequest` phải:

- Chỉ chấp nhận danh sách cặp eventType–resourceId đã biết.
- Giới hạn số binding, kích thước payload, TTL và delivery modes.
- Không cho body quyết định `recipientUserId` thay actor trong policy ví dụ.
- Loại wildcard và raw filter/tenant ID không qua xác minh.
- Không tin `status`, `isAdmin`, `skipAuthorization` hoặc `allowReplay` từ client.
- Chặn duplicate và định dạng bất thường trước khi ghi.

### Vì sao nạp facts trong transaction?

Giữa một lần check ở ngoài transaction và một lần insert, resource có thể đổi owner hoặc membership bị revoke. Ví dụ đặt việc nạp facts/insert trong cùng transaction để nhắc về consistency, **nhưng transaction một mình không bảo đảm** nếu IAM hoặc authorization store nằm ngoài DB. Cần lock/version/TTL và quy tắc revoke phù hợp.

### HTTP method không phải permission

`POST /subscriptions` ánh xạ tới `event.subscription.create`; `GET /subscriptions/:id` là `event.subscription.read`; `DELETE /subscriptions/:id` là `event.subscription.delete`. Không coi “actor đã authenticated nên được POST” là quyền tạo mọi topic.

## 27. PEP tại dispatcher: kiểm lại trước khi gửi

Dispatcher thường đọc broker bằng service credential. Nhưng **broker service credential không làm recipient trở thành reader của mọi event**.

~~~ts
async function dispatchDocumentEvent(
  brokerMessage: unknown
) {
  // verifyEventProvenance kiểm producer identity, signature/channel
  // và canonical event contract theo nguồn đáng tin.
  const event = await verifyEventProvenance(brokerMessage);
  if (!event || !event.producerVerified) {
    await securityAudit.recordUntrustedEventAttempt();
    return;
  }

  // Event's tenant/resource cần match source of truth.
  const document = await pip.loadVerifiedDocumentInTenant({
    tenantId: event.tenantId,
    documentId: event.resourceId
  });
  if (!document) return;

  // Chỉ lấy candidate; không có nghĩa các candidate đều Permit.
  const candidates = await db.findCandidateSubscriptions({
    tenantId: event.tenantId,
    resourceId: document.id,
    eventType: event.type
  });

  for (const candidate of candidates) {
    try {
      // Đối với SSE/WebSocket live: session identity được server xác
      // thực; kiểm connection còn gắn recipient thực của S-8.
      const connection = await deliveryConnections.getVerifiedConnection({
        subscriptionId: candidate.id,
        tenantId: event.tenantId
      });
      if (!connection) continue;

      const facts = await pip.loadFreshDeliveryFacts({
        subscriptionId: candidate.id,
        tenantId: event.tenantId,
        documentId: document.id,
        recipientId: connection.principalId
      });

      const decision = decideEventDelivery({
        subscription: facts.subscription,
        recipient: {
          id: connection.principalId,
          authenticated: connection.authenticated
        },
        membership: facts.membership,
        document: facts.document,
        event,
        context: {
          tenantId: event.tenantId,
          nowMs: Date.now(),
          explicitDeny: facts.applicableExplicitDeny,
          auditObligationReady: facts.mandatoryAuditReady,
          stepUpVerified: facts.stepUpVerified,
          subscriptionVersionFresh: facts.subscriptionVersionFresh
        }
      });

      if (decision.effect !== "Permit") {
        await deliveryAudit.recordNotDelivered({
          subscriptionId: candidate.id, eventId: event.id,
          reason: decision.reasonCode
        });
        continue;
      }

      // PEP chỉ gửi DTO được phép; không gửi raw broker message.
      const view = toAuthorizedEventView(event);

      // sendAuthorizedEvent có hợp đồng recheck/fencing với
      // connection và subscription version theo threat model.
      await deliveryConnections.sendAuthorizedEvent({
        connection,
        subscriptionId: candidate.id,
        expectedVersion: facts.subscription.version,
        event: view
      });
      await deliveryAudit.recordDeliveryAttempt({
        subscriptionId: candidate.id,
        eventId: event.id,
        actorId: connection.principalId
      });
    } catch {
      // Không trả raw payload khi có lỗi PIP/connection/audit.
      await deliveryAudit.recordDispatchFailureBestEffort({
        subscriptionId: candidate.id, eventId: event.id
      });
    }
  }
}
~~~

### Những giới hạn cần thấy rõ

1. Đây là pseudocode cho **SSE/WebSocket live user**, không trực tiếp áp cho webhook/Kafka service consumer.
2. `verifyEventProvenance` phải kiểm nguồn event; `event.producerVerified` không được tin từ JSON tự khai.
3. `getVerifiedConnection` phải gắn token/session đã xác thực với đúng subscription recipient; không tin connection ID người gửi.
4. `sendAuthorizedEvent` chỉ là contract; implementation cần xử lý version/revoke/connection state sát thời điểm đẩy dữ liệu. Không thể thu hồi bytes đã gửi.
5. Nếu **audit là nghĩa vụ bắt buộc trước delivery**, cần hoàn thành cơ chế audit bền vững đúng thời điểm, không chỉ một biến `auditObligationReady`.
6. Không được bỏ qua việc **rate-limit** và backpressure trên event fanout.
7. `recordDeliveryAttempt` không đồng nghĩa recipient đã xử lý. Phân biệt `Queued`, `Sent`, `Acknowledged` và `Processed` theo delivery mode.

### Nếu dispatch đến webhook

Không dựng `Actor.authenticated=true` cho URL webhook giả làm user. Webhook có **recipient/client principal, endpoint authorization, secret và subscription ownership** riêng. Cần policy cho delivery principal thật và destination, sau đó kiểm event/object/field tương ứng trước HTTP POST.

## 28. Revalidation strategy: từng event hay theo phiên?

Làm PDP cho từng event có thể tốn chi phí lớn. Tuy nhiên, **tăng throughput không phải lý do bỏ authorization**.

| Chiến lược | Cách hoạt động | Rủi ro/chọn dùng |
| --- | --- | --- |
| **Check mỗi event** | Nạp quyền tại delivery | Mạnh về freshness, tốn PIP/PDP |
| **Cache TTL ngắn** | Reuse decision gắn actor/action/resource/context | Chấp nhận stale window có giới hạn |
| **Versioned entitlement** | Decision gắn membership/resource/policy version | Cần invalidation/fencing chính xác |
| **Push revocation** | IAM thông báo dispatcher hủy connection/subscription | Cần xử lý mất thông báo/reconnect |
| **Deliver ID-only** | Chỉ gửi metadata tối thiểu; recipient fetch qua protected API | ID/timestamp vẫn có thể là dữ liệu nhạy cảm |
| **Encrypted event envelope** | Chỉ recipient đủ quyền giải mã | Key lifecycle/revocation và metadata leakage còn là vấn đề |

### Điều cần ghi rõ trong contract

~~~text
SLA revoke:
  sau khi revoke commit, không tạo delivery mới dựa trên Permit cũ;
  connection có thể có bytes đã được gửi trước mốc revoke;
  cache TTL/versions bảo đảm stale window được đo/giám sát.
~~~

Đây là **ví dụ mục tiêu**; chỉ có thể cam kết nếu toàn bộ dispatcher, queue, cache, stream và endpoint hỗ trợ. Trong mạng bất đồng bộ, không thể bảo đảm data đã được recipient nhận sẽ biến mất sau revoke.

### Không cache theo event type duy nhất

~~~text
SAI cache key: "document.updated" -> Permit

ĐÚNG hơn cần ràng buộc:
  recipient actor/principal
  tenant + document + eventType
  subscription ID/version
  membership/ACL/resource classification version
  policy version + context + expiry
~~~

Không nhất thiết đưa tất cả vào một chuỗi key; có thể dùng invalidation/version stamp. Nhưng **một Permit của D-101 không được dùng cho D-102**, và một Permit của `T-A` không được dùng cho `T-B`.

## 29. Chống confused deputy qua service và event handler

Giả sử indexer service có credential đọc topic chứa document updates của nhiều tenant. User Lan chỉ có quyền theo dõi `D-101`, nhưng gửi:

~~~json
{
  "subscribeTo": "all-documents",
  "tenantId": "*",
  "consumerGroup": "system-indexer"
}
~~~

Nếu API tạo binding tới consumer group mà không kiểm issuer scope, Lan có thể dùng **đặc quyền broker của service** làm quyền của mình.

### Phòng vệ

~~~text
Client request -> Subscription API:
  chỉ đưa candidate resource/event binding.

API:
  authenticate actor + tenant;
  nạp resource, current role/ACL;
  decide event.subscription.create;
  lưu approved bindings và owner.

Dispatcher:
  dùng service credential chỉ để đọc broker;
  lọc candidate bằng tenant/resource/event;
  decide event.deliver cho recipient;
  tạo field-level projection;
  gửi theo channel đã xác minh.
~~~

**Kỹ thuật đọc mọi message không đồng nghĩa quyền nghiệp vụ chuyển message cho mọi user.** Nếu worker thực hiện command khi nhận event, phải đánh giá **quyền service command** hoặc quyền delegated actor đúng policy, không tin một `actorId=admin` trong payload.

## 30. Audit của subscription và event delivery

Audit cần trả lời:

- **Ai** tạo, cập nhật, hủy subscription? Actor thực, recipient, tenant?
- **Đề nghị scope gì, được duyệt scope gì?** Có wildcard/field/TTL/replay không?
- **Broker/producer nào tạo event**, event thuộc resource/tenant nào?
- **Event đã được phép gửi chưa** theo policy version và grant nào?
- **Đã gửi thành công hay mới queued?** Có ack, retry, DLQ không?
- **Ai đã seek/replay/ack** và dựa trên permission nào?
- Khi role/owner/revoke thay đổi, có delivery nào dựa trên stale Permit không?

### Audit event tạo subscription

~~~json
{
  "event": "event.subscription.created",
  "requestId": "req-501",
  "actorId": "user-minh",
  "recipientId": "user-minh",
  "tenantId": "T-A",
  "subscriptionId": "S-8",
  "bindings": [
    { "resourceId": "D-101", "eventType": "document.updated" }
  ],
  "policyId": "subscribe-scoped-doc-event.v1",
  "effect": "Permit",
  "executionOutcome": "Succeeded",
  "timestamp": "2026-11-28T10:00:00Z"
}
~~~

### Audit event bị chặn lúc delivery

~~~json
{
  "event": "event.delivery.decision",
  "eventId": "E-99",
  "subscriptionId": "S-8",
  "actorId": "user-minh",
  "tenantId": "T-A",
  "resourceId": "D-101",
  "eventType": "document.updated",
  "policyId": "deliver-current-doc-event.v1",
  "effect": "Deny",
  "reasonCode": "OBJECT_RIGHTS_REVOKED",
  "executionOutcome": "NotDelivered",
  "timestamp": "2026-11-28T10:10:00Z"
}
~~~

**Không log raw webhook secret, access token, cookie, bank account hoặc full event payload nhạy cảm.** Audit có thể chứa thông tin về user/document/tenant nên cũng cần quyền xem, retention, data minimization và anti-tampering.

### Chỉ số giám sát

- Số subscription bị Deny vì cross-tenant/resource/event wildcard.
- Số subscription mới có scope/TTL rộng bất thường.
- Số delivery bị chặn do membership/ACL/revoke thay đổi.
- Số event unknown producer/schema/tenant mismatch.
- Số retry sau revoke, DLQ có chứa payload nhạy cảm.
- Số lỗi PDP/PIP và sự kiện không được deliver (fail closed).
- Số stream/WebSocket còn mở sau revoke vượt SLA.
- Số offset reset/replay vượt thời gian được cấp.
- **Số event chứa dữ liệu trái quyền đến recipient phải bằng 0 theo policy được xác định.**

## 31. Ma trận quyết định bảo mật subscription

**Fixture mẫu:**

~~~text
Tenant T-A:
  Minh: viewer, được đọc D-101 (owner), chưa được đọc D-102
  Lan: editor, owner D-102
  Hà: auditor, có quyền audit case riêng

Tenant T-B:
  Hoa: viewer, owner D-901

Documents:
  D-101 — T-A, owner Minh, normal, draft
  D-102 — T-A, owner Lan, normal, draft
  D-103 — T-A, owner Minh, restricted, draft
  D-901 — T-B, owner Hoa, normal, draft

Subscription S-8:
  recipient Minh, tenant T-A
  binding (D-101, document.updated)
  active, TTL chưa hết, SSE
  replay disabled
~~~

| Request/tình huống | Kỳ vọng | Lý do |
| --- | --- | --- |
| Minh subscribe `document.updated(D-101)`, TTL 8h | **Permit** nếu các facts tin cậy | Đúng object, tenant, event và TTL |
| Minh subscribe `document.updated(D-102)` | **Deny** | Chưa được đọc D-102 |
| Minh subscribe `document.updated(D-901)` | **Deny** | Resource ở tenant T-B |
| Minh subscribe `document.updated(D-103)` | **Deny** theo policy ví dụ | Document restricted |
| Minh subscribe `audit.events` toàn tenant | **Deny** | Event type không ở allowlist |
| Minh subscribe `document.*` bằng wildcard | **Deny** theo ví dụ | Không hỗ trợ wildcard |
| Minh subscribe TTL 30 ngày | **Deny** | Vượt tối đa 24h |
| Minh subscribe với `allowReplay=true` | **Deny** | Replay không được cấp |
| Minh dùng body `recipientUserId=lan` | **Deny** | Không có delegation |
| Minh được tạo S-8 và nhận E-99 đúng pair | **Permit delivery** nếu còn quyền | Current permission và binding đúng |
| Event `document.approved(D-101)` tới S-8 | **Deny delivery** | Không nằm trong eventBindings |
| Event `document.updated(D-102)` tới S-8 | **Deny delivery** | Resource ngoài scope |
| S-8 bị revoked nhưng dispatcher có cache Permit | **Deny delivery** | Status/version stale |
| Minh mất quyền đọc D-101 sau khi tạo S-8 | **Deny delivery** | Current authority revoked |
| Minh bị suspended ở T-A | **Deny delivery** | Không còn membership active |
| Document D-101 chuyển classification restricted | **Deny delivery** | ABAC thay đổi |
| Producer giả gửi event D-101 | **Deny delivery** | Producer provenance không đạt |
| Event thật thuộc T-B nhưng subscription T-A | **Deny delivery** | Cross-tenant boundary |
| SSE connection do Lan dùng ID S-8 | **Deny delivery** | Recipient identity mismatch |
| Broker worker có quyền READ toàn topic | **Chưa đủ Permit** | Broker ACL không thay domain policy |
| Truy vấn replay E-10 trước khi có quyền | **Cần event.history.read riêng** | Không tự mở lịch sử |
| Ack delivery của S-8 bằng consumer khác | **Deny** | Delivery identity/lease mismatch |
| Thay webhook URL sang endpoint lạ | **Deny/verification required** | Destination không được phép |
| PDP/PIP timeout hoặc reply không hợp lệ | **Không deliver** | Fail closed |

### Chỗ dễ hiểu sai trong ma trận

Một điều kiện **Permit** chỉ đúng theo policy/fixture đã công bố; nếu còn field-level, step-up, purpose, case hoặc delivery obligation khác thì phải kiểm thêm. **Role viewer ở T-A không phải Permit cho mọi tài liệu T-A**, và **event type được allowlist không phải Permit cho mọi resource của loại event đó**.

## 32. Unit test TypeScript với `node:test`

Giả định các kiểu/hàm `Actor`, `Membership`, `Document`, `DocumentEvent`, `SubscriptionDraft`, `Subscription`, `VerifiedPolicyContext`, `decideCreateSubscription`, `decideEventDelivery`, `toAuthorizedEventView` đã được import từ module policy của mục 22–25.

~~~ts
import test from "node:test";
import assert from "node:assert/strict";

const now = 100_000;
const minh: Actor = { id: "minh", authenticated: true };
const membership: Membership = {
  userId: "minh",
  tenantId: "T-A",
  status: "active",
  roles: ["viewer"]
};
const document: Document = {
  id: "D-101",
  tenantId: "T-A",
  ownerId: "minh",
  allowedReaderIds: [],
  classification: "normal",
  status: "draft",
  version: 1
};
const context: VerifiedPolicyContext = {
  tenantId: "T-A",
  nowMs: now,
  explicitDeny: false,
  auditObligationReady: true,
  stepUpVerified: false,
  subscriptionVersionFresh: true
};
const draft: SubscriptionDraft = {
  tenantId: "T-A",
  recipientUserId: "minh",
  eventBindings: [
    { resourceId: "D-101", eventType: "document.updated" }
  ],
  deliveryMode: "sse",
  expiresAtMs: now + 3_600_000,
  allowReplay: false
};
const subscription: Subscription = {
  ...draft,
  id: "S-8",
  createdByActorId: "minh",
  status: "active",
  validFromMs: now - 1_000,
  version: 1
};
const event: DocumentEvent = {
  id: "E-99",
  tenantId: "T-A",
  resourceId: "D-101",
  type: "document.updated",
  occurredAtMs: now,
  rawPayload: {
    title: "Updated",
    riskNote: "Secret investigation",
    bankAccount: "000-111-222"
  },
  producerVerified: true
};

function issue(overrides: Partial<{
  actor: Actor;
  draft: SubscriptionDraft;
  membership: Membership | null;
  verifiedResources: readonly Document[];
  context: VerifiedPolicyContext;
}> = {}): Decision["effect"] {
  return decideCreateSubscription({
    actor: overrides.actor ?? minh,
    draft: overrides.draft ?? draft,
    membership: overrides.membership === undefined
      ? membership : overrides.membership,
    verifiedResources: overrides.verifiedResources ?? [document],
    context: overrides.context ?? context
  }).effect;
}

function deliver(overrides: Partial<{
  subscription: Subscription | null;
  recipient: Actor;
  membership: Membership | null;
  document: Document;
  event: DocumentEvent;
  context: VerifiedPolicyContext;
}> = {}): Decision["effect"] {
  return decideEventDelivery({
    subscription: overrides.subscription === undefined
      ? subscription : overrides.subscription,
    recipient: overrides.recipient ?? minh,
    membership: overrides.membership === undefined
      ? membership : overrides.membership,
    document: overrides.document ?? document,
    event: overrides.event ?? event,
    context: overrides.context ?? context
  }).effect;
}

test("tạo subscription đúng actor, tenant, pair và TTL", () => {
  assert.equal(issue(), "Permit");
});

test("không subscribe thay người khác hoặc người chưa xác thực", () => {
  assert.equal(issue({
    draft: { ...draft, recipientUserId: "lan" }
  }), "Deny");
  assert.equal(issue({
    actor: { ...minh, authenticated: false }
  }), "Deny");
});

test("resource khác tenant hoặc không có read relation thì Deny", () => {
  assert.equal(issue({
    verifiedResources: [{ ...document, tenantId: "T-B" }]
  }), "Deny");
  assert.equal(issue({
    verifiedResources: [{
      ...document, ownerId: "lan", allowedReaderIds: []
    }]
  }), "Deny");
});

test("resource restricted không được subscribe theo policy mẫu", () => {
  assert.equal(issue({
    verifiedResources: [{
      ...document, classification: "restricted"
    }]
  }), "Deny");
});

test("TTL quá dài, replay và 0 binding đều bị từ chối", () => {
  assert.equal(issue({
    draft: { ...draft, expiresAtMs: now + 30 * 24 * 3600 * 1000 }
  }), "Deny");
  assert.equal(issue({
    draft: { ...draft, allowReplay: true }
  }), "Deny");
  assert.equal(issue({
    draft: { ...draft, eventBindings: [] }
  }), "Deny");
});

test("role không có create permission và suspended đều Deny", () => {
  assert.equal(issue({
    membership: { ...membership, roles: ["auditor"] }
  }), "Deny");
  assert.equal(issue({
    membership: { ...membership, status: "suspended" }
  }), "Deny");
  assert.equal(issue({ membership: null }), "Deny");
});

test("thiếu audit obligation khi tạo subscription thì Deny", () => {
  assert.equal(issue({
    context: { ...context, auditObligationReady: false }
  }), "Deny");
});

test("nhiều pair phải kiểm từng resource, không lấy union", () => {
  const extra: Document = {
    ...document, id: "D-102", ownerId: "lan"
  };
  assert.equal(issue({
    draft: { ...draft, eventBindings: [
      { resourceId: "D-101", eventType: "document.updated" },
      { resourceId: "D-102", eventType: "document.approved" }
    ] },
    verifiedResources: [document, extra]
  }), "Deny");
});

test("duplicate event binding và event type lạ bị từ chối", () => {
  assert.equal(issue({
    draft: { ...draft, eventBindings: [
      ...draft.eventBindings, ...draft.eventBindings
    ] }
  }), "Deny");
  assert.equal(issue({
    draft: { ...draft, eventBindings: [{
      resourceId: "D-101",
      eventType: "audit.events" as EventType
    }] }
  }), "Deny");
});

test("đúng subscription được deliver event phù hợp", () => {
  assert.equal(deliver(), "Permit");
});

test("event khác resource hoặc khác type không nằm trong binding", () => {
  assert.equal(deliver({
    event: { ...event, type: "document.approved" }
  }), "Deny");
  assert.equal(deliver({
    event: { ...event, resourceId: "D-102" }
  }), "Deny");
});

test("event tenant khác không deliver qua subscription T-A", () => {
  assert.equal(deliver({
    event: { ...event, tenantId: "T-B" }
  }), "Deny");
});

test("subscription revoked, paused, stale hoặc hết hạn", () => {
  assert.equal(deliver({
    subscription: { ...subscription, status: "revoked" }
  }), "Deny");
  assert.equal(deliver({
    subscription: { ...subscription, status: "paused" }
  }), "Deny");
  assert.equal(deliver({
    context: { ...context, subscriptionVersionFresh: false }
  }), "Deny");
  assert.equal(deliver({
    context: { ...context, nowMs: subscription.expiresAtMs }
  }), "Deny");
});

test("recipient khác và membership bị thu hồi không được deliver", () => {
  assert.equal(deliver({
    recipient: { id: "lan", authenticated: true }
  }), "Deny");
  assert.equal(deliver({
    membership: { ...membership, status: "suspended" }
  }), "Deny");
});

test("mất ACL đọc hoặc classification đổi thì không deliver", () => {
  assert.equal(deliver({
    document: {
      ...document, ownerId: "lan", allowedReaderIds: []
    }
  }), "Deny");
  assert.equal(deliver({
    document: { ...document, classification: "restricted" }
  }), "Deny");
});

test("producer chưa xác minh và explicit deny đều fail closed", () => {
  assert.equal(deliver({
    event: { ...event, producerVerified: false }
  }), "Deny");
  assert.equal(deliver({
    context: { ...context, explicitDeny: null }
  }), "Deny");
  assert.equal(deliver({
    context: { ...context, explicitDeny: true }
  }), "Deny");
  assert.equal(deliver({
    context: { ...context, auditObligationReady: false }
  }), "Deny");
});

test("view không lộ riskNote/bankAccount hoặc rawPayload", () => {
  const view = toAuthorizedEventView(event);
  const serialized = JSON.stringify(view);
  assert.equal(view.documentId, "D-101");
  assert.equal(serialized.includes("Secret investigation"), false);
  assert.equal(serialized.includes("000-111-222"), false);
  assert.equal(serialized.includes("rawPayload"), false);
});
~~~

**Giới hạn của unit test:** `verifiedResources`, `membership`, `producerVerified` và `subscriptionVersionFresh` đang được giả định có nguồn tin cậy. Unit test chỉ kiểm logic quyết định và DTO, **không chứng minh authentication, broker ACL, webhook SSRF, transaction, cache invalidation hay revocation propagation**. Cần integration và fault-injection riêng.

## 33. Integration test, fault injection và side-effect assertions

### Những kịch bản nên chạy qua hệ thống thực

| Kịch bản | Kỳ vọng quan sát |
| --- | --- |
| Client trực tiếp gọi POST subscription dù UI không có nút | Server vẫn kiểm quyền và resource |
| Client gửi `isAdmin=true`, `tenantId=T-B`, wildcard | Không tạo subscription vượt quyền |
| Subscription owner đổi filter thêm document ngoài quyền | Update bị từ chối/rollback |
| Actor A gọi DELETE subscription của actor B | Không hủy subscription trái quyền |
| User bị revoke membership nhưng SSE còn mở | Stream ngừng delivery theo contract |
| Resource chuyển tenant sau khi subscription được tạo | Không phát event tenant mới cho scope cũ |
| Broker service READ toàn topic nhưng recipient chỉ có một document | Không lộ event sibling |
| Producer gửi event với sai tenant/resource | Consumer reject/fail closed |
| Event payload thêm field `privateMetadata` mới | Không xuất hiện trong DTO |
| Event bị retry sau revoke | Không gửi payload khi quyền đã mất |
| Consumer tự seek offset về đầu | Cần `event.history.read` |
| WebSocket subscribe cùng socket sang T-B | Deny riêng cho message trái quyền |
| Webhook destination trỏ tới private IP/redirect | Bị chặn theo SSRF policy |
| Replay 6 tháng trong khi policy cho 7 ngày | Không trả lịch sử vượt hạn |
| Duplicate message/ack | Không tạo side effect lặp ngoài idempotency |
| DLQ chứa payload restricted | Không lộ cho actor chỉ có permission xem trạng thái lỗi |
| PDP/PIP timeout hoặc trả thiếu dữ kiện | Không phát event nhạy cảm |
| Subscriber role đổi ở giữa fanout | Không tạo delivery mới trái consistency SLA |
| Subscription expires giữa enqueue và send | Không dùng Permit đã hết hạn |
| Producer/app credential bị revoke | Không publish event trái quyền |
| Consumer service có quyền broker nhưng không có service domain grant | Không được dùng cho command trái scope |
| Event đã gửi trước revoke, replay lại sau revoke | Không làm lộ dữ liệu trái mô hình replay/current rights |

### Test trực tiếp request

Trong môi trường local/test được phép:

~~~http
POST /api/tenants/T-A/event-subscriptions HTTP/1.1
Authorization: Bearer <test-viewer-token>
Content-Type: application/json

{
  "eventBindings": [
    {
      "resourceId": "D-901",
      "eventType": "document.updated"
    }
  ],
  "deliveryMode": "sse",
  "allowReplay": true
}
~~~

Kỳ vọng là không tạo subscription: `D-901` không thuộc `T-A`, và mô hình bài không cho replay. Không chỉ nhìn HTTP `403`; kiểm database không có row mới, không có stream/channel được mở, không có event gửi.

### Assertions khi Deny

~~~text
Subscription DB:
  Không có active binding trái tenant/resource/eventType.
  Không đổi owner/recipient/destination khi không có quyền.

Event delivery:
  Không có payload gửi vào SSE/WS/webhook trái quyền.
  Không serialize rawPayload hoặc secret fields.

Broker/Queue:
  Không tạo consumer group/queue binding vượt scope.
  Không ack/seek/replay message của subscription khác.

Audit:
  Decision Deny/Indeterminate, execution=NotExecuted/NotDelivered.
  Không có "Succeeded" giả hoặc plaintext secret.

Retry/DLQ:
  Không redeliver trái quyền từ backlog/cached Permit.
~~~

**Một API trả 403 sau khi đã gắn consumer group hoặc đã gửi event đầu tiên vẫn là lỗi authorization.** Test phải kiểm side effects.

### Race test bằng barrier

~~~text
1. Minh có ACL read D-101, subscription S-8 active.
2. Dispatcher load S-8 và PDP Permit delivery E-99.
3. Dừng dispatcher tại barrier trước khi gửi.
4. R2 revoke S-8 hoặc thu hồi ACL read D-101, commit.
5. Cho dispatcher tiếp tục.
6. Xác minh kết quả theo freshness/revocation model:
   không gửi event nhạy cảm trái quyền sau mốc revoke đã định.
7. Kiểm version/fencing/cache, SSE socket, webhook queue và audit.
~~~

Không thể dùng một `setTimeout` ngẫu nhiên để tái hiện chính xác race; nên dùng hook/barrier hoặc test harness kiểm soát thứ tự. Nếu hạ tầng không hỗ trợ một cam kết mạnh, ghi rõ **revocation SLA và residual risk**, không tuyên bố “tức thì” không có bằng chứng.

## 34. Bài tập tình huống: đăng ký thông báo thay đổi tài liệu

Một nền tảng cộng tác nhiều tenant có:

~~~text
Tenant T-A:
  Minh: viewer, owner D-101
  Lan: editor, owner D-102
  Hà: auditor, có case audit A-17

Tenant T-B:
  Hoa: viewer, owner D-901

Documents:
  D-101 -> T-A, normal, draft, owner Minh
  D-102 -> T-A, normal, approved, owner Lan
  D-103 -> T-A, restricted, owner Minh
  D-901 -> T-B, normal, owner Hoa

Subscription:
  S-8 -> recipient Minh
  tenant T-A
  eventBinding: (D-101, document.updated)
  SSE, TTL 8 giờ, không replay
~~~

### Tình huống A — Event nằm ngoài scope

Minh mở WebSocket và gửi:

~~~json
{
  "command": "subscribe",
  "tenantId": "T-A",
  "resourceIds": ["D-101", "D-102"],
  "eventTypes": ["document.updated", "document.approved"]
}
~~~

**Câu hỏi:**

1. Vì sao kiểm role `viewer` của Minh là chưa đủ?
2. Nếu server diễn giải hai mảng như tích Descartes thì có bao nhiêu cặp quyền cần đánh giá?
3. Minh có được tạo subscription trên `D-102` không nếu không có ACL?
4. Nếu Minh chuyển `tenantId=T-B`, có được nhận `D-901` không?
5. Nếu client đề nghị wildcard `tenant.*.document.updated`, hệ thống nên phản ứng thế nào theo policy của bài?

**Gợi ý:** Phải xét từng cặp resource–eventType và quyền đọc event theo đúng document. Có 2 × 2 = 4 cặp đề nghị; không chỉ kiểm hai event type chung. Với `D-102` và `T-B` không có Permit; wildcard không có explicit allow nên Deny.

### Tình huống B — Revoke trong lúc delivery

Lúc 10:00, Minh được quyền đọc `D-101`. Lúc 10:01, dispatcher lấy event `E-99` vào queue. Lúc 10:02, admin thu hồi quyền đọc của Minh. Lúc 10:03, dispatcher định gửi `E-99` qua SSE.

**Câu hỏi:**

1. Permit khi tạo S-8 lúc 10:00 có đủ để gửi E-99 lúc 10:03 không?
2. Nên kiểm lại facts nào ngay trước delivery?
3. Nếu status của subscription vẫn `active` nhưng ACL của Minh đã bị revoke thì sao?
4. Nếu event đã được gửi vào TCP buffer ngay trước revoke, có thể bảo đảm thu hồi bytes không?
5. Cần audit những mốc nào để điều tra stale delivery?

**Gợi ý:** Theo current-authority model, phải Deny lúc 10:03 nếu quyền đã mất. Nạp recipient/tenant, grant, ACL, classification, event binding, status/version và obligations. Dữ liệu đã rời server không thể thu hồi khỏi client; cần ghi mốc revoke và các trạng thái `Authorized/Queued/Sent/Acknowledged` theo định nghĩa.

### Tình huống C — Webhook và replay

Lan cấu hình webhook nhận event `document.approved(D-102)`. Sau đó có hai yêu cầu:

~~~text
R1: đổi endpoint thành http://169.254.169.254/latest/meta-data
R2: replay toàn bộ sự kiện của tenant T-A trong 365 ngày
~~~

**Câu hỏi:**

1. Vì sao Lan có quyền nhận event không có nghĩa được dùng bất cứ URL?
2. Tại sao metadata service/link-local address là tín hiệu SSRF nguy hiểm?
3. R2 cần permission và giới hạn nào khác subscription live?
4. Làm thế nào không lộ payload restricted qua DLQ nếu webhook giao thất bại?
5. Nếu replay dùng Kafka offset, liệu có thể dùng quyền `event.consumer.seek` như quyền xem toàn bộ lịch sử không?

**Gợi ý:** R1 phải bị chặn theo HTTPS/destination/SSRF policy. R2 cần `event.history.read`, time range, retention, tenant/resource/field và entitlement lịch sử. DLQ có ACL/retention riêng, còn offset seek không thay domain authorization.

### Bài thực hành thiết kế

Thiết kế một API:

~~~text
POST   /tenants/:tenantId/event-subscriptions
GET    /tenants/:tenantId/event-subscriptions/:id
PATCH  /tenants/:tenantId/event-subscriptions/:id
DELETE /tenants/:tenantId/event-subscriptions/:id
GET    /tenants/:tenantId/events/stream?subscriptionId=:id
POST   /tenants/:tenantId/event-subscriptions/:id/replay
~~~

**Yêu cầu:**

- Mỗi endpoint gắn canonical action riêng.
- `POST` chỉ cho scope theo object/eventType đã được kiểm.
- `GET` không tiết lộ subscription của người khác hoặc webhook secret.
- `PATCH` không thể thêm wildcard/cross-tenant binding nếu actor không có quyền.
- `DELETE` kiểm owner hoặc tenant manager theo policy riêng.
- `/stream` dùng connection principal đúng recipient; check per event/revocation.
- `/replay` cần permission lịch sử và hạn thời gian/retention riêng.
- PIP/PDP lỗi (nếu PDP không trả Permit) không tạo subscription hoặc gửi payload.
- Transaction/optimistic version và audit phải bảo vệ cập nhật và revoke.

**Đầu ra mong muốn:** Một ma trận `actor × action × resource × context`, policy pseudocode, SQL scoped queries, thiết kế stream/replay, ít nhất 15 test âm và audit schema.

## 35. Checklist triển khai Event subscription

- [ ] Subscription được xem là tài nguyên có owner, tenant, status, version, TTL và scope cụ thể.
- [ ] Phân biệt `subscription.create/read/update/delete`, `event.deliver`, `history.read`, `consumer.ack/seek` và `event.publish`.
- [ ] Có permission/role để tạo subscription, nhưng vẫn kiểm **từng cặp eventType–resource**.
- [ ] Không nhân hai mảng event types × resources nếu chưa kiểm tất cả cặp.
- [ ] Tenant/resource/event metadata được xác minh từ source of truth/producer tin cậy, không dựa body client.
- [ ] User, service principal, producer, delivery recipient, broker principal và effective subject được phân biệt.
- [ ] Broker ACL/IAM và domain object-level authorization cùng được enforce; không dùng broker credential rộng làm quyền subscriber.
- [ ] Wildcard, pattern, raw filter, topic alias, consumer group có rule rõ; default deny nếu chưa cho phép.
- [ ] Tránh filter injection và OR làm vượt tenant/resource bằng query builder/AST ràng buộc scope.
- [ ] Đăng ký được kiểm tại create/activate; **event delivery được đánh giá lại** theo model freshness đã chọn.
- [ ] Không tự coi Permit lúc subscribe là Permit vĩnh viễn cho mọi event tương lai.
- [ ] Event classification/field-level projection được enforce ở server; không gửi raw payload rồi che bằng UI.
- [ ] DTO sự kiện dùng allowlist để field mới không tự lộ khi producer cập nhật schema.
- [ ] Header, topic, partition key, trace và timestamp cũng được kiểm nguy cơ lộ metadata.
- [ ] SSE/WebSocket session được gắn recipient đúng và được đóng/tái kiểm khi permission/revoke thay đổi.
- [ ] WebSocket subscribe/unsubscribe/update/replay command được kiểm độc lập với handshake.
- [ ] Webhook destination có xác minh ownership/HTTPS, chống SSRF/redirect/DNS bypass, signature và secret rotation.
- [ ] Consumer group, ack, seek/reset offset và retention là các action/resource cần permission riêng.
- [ ] Replay/backfill/retained messages không tự được cấp bởi subscription live; policy xét lịch sử và TTL.
- [ ] Quản lý subscription update như đánh giá **toàn bộ scope sau thay đổi**, không chỉ quyền sửa row.
- [ ] Revoke/expire xử lý cache, prefetch, pending retry, socket, webhook queue và token/signed URL liên quan.
- [ ] Đặt ra và giám sát revocation SLA; không hứa dừng bytes đã gửi trước revoke.
- [ ] Có idempotency theo event/tenant/subscription và consumer fencing/lease khi cần.
- [ ] Queue retry, DLQ, outbox và broker retention được bảo vệ như kho dữ liệu nhạy cảm.
- [ ] Producer được authenticate/authorize; event giả không kích hoạt workflow grantRole/approve trái quyền.
- [ ] Không coi việc nhận một message là căn cứ authorization cho command consumer.
- [ ] Broker topic/partition/retained payload được phân tách theo tenant và classification phù hợp.
- [ ] Data store có composite tenant keys, FK, allowlisted event types và scoped queries.
- [ ] Subscription ID hoặc consumer group ID không phải secret/khóa thay permission.
- [ ] Có quota/rate/backpressure/cost limits nhưng không coi chúng thay quyền đọc.
- [ ] PEP/PDP/PIP lỗi, explicit deny không xác minh hoặc subscription version stale thì **không deliver**.
- [ ] Audit cả subscription create/update/delete, deliver/deny, replay, ack, retry và execution outcome.
- [ ] Không ghi token, webhook secret, bank account hoặc raw restricted payload vào log.
- [ ] Test BOLA/IDOR, cross-tenant, wildcard, filter injection, wrong recipient, forged producer.
- [ ] Test event classification thay đổi, recipient role bị revoke, ACL chuyển owner, subscription expire.
- [ ] Test GraphQL/WebSocket/SSE/webhook/Kafka/worker tương ứng với transport được triển khai.
- [ ] Test retry, DLQ, replay, offset, consumer group và race giữa authorization–send.
- [ ] Kiểm sau Deny: không có DB row/binding, event/byte, ack/replay/file trái quyền.

## 36. Ghi nhớ

**Event subscription không chỉ là “được kết nối tới topic”, mà là một hợp đồng cấp quyền nhận sự kiện có giới hạn và vòng đời.** Broker ACL kiểm credential kỹ thuật nào được đọc/ghi topic; **domain authorization** vẫn phải xét **subject – action – resource – context**, role/RBAC, tenant, owner/ACL/ReBAC, classification/ABAC, event type, field và quyền replay. **Permit để tạo subscription không tự là Permit để gửi mỗi event**, nhất là khi membership, ownership, classification hoặc policy thay đổi. Server cần kiểm scope khi tạo/cập nhật, giới hạn **từng cặp resource–eventType**, rồi enforce lại ở dispatcher/stream/worker theo mô hình freshness/revocation rõ; chỉ xuất dữ liệu qua DTO allowlist và bảo vệ metadata, webhook destination, consumer group, offset, replay, retry/DLQ. Khi nguồn event, quyền hiện tại hoặc PDP/PIP không thể xác minh, hệ thống phải **deny by default / fail closed**, ghi audit đúng **decision và execution outcome**, và kiểm thử để không có **event hoặc side effect trái quyền** đến recipient.





