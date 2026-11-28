# SSE authorization — Phân quyền cho luồng Server-Sent Events

> **Chương:** Web authorization  
> **Module:** `SECURITY_AUTHORIZATION_FUNDAMENTALS`  
> **Chủ đề:** Bảo vệ kết nối **Server-Sent Events (SSE)** từ lúc khởi tạo, khi gửi từng sự kiện và khi reconnect/replay, kể cả khi quyền người dùng bị thu hồi trong lúc kết nối còn mở.

Một ứng dụng SaaS cho người dùng theo dõi trạng thái dự án theo thời gian thực:

~~~js
const source = new EventSource("/tenants/t1/projects/p1/events");
source.addEventListener("document.updated", (e) => {
  const payload = JSON.parse(e.data);
  updateTimeline(payload);
});
~~~

Nếu backend chỉ kiểm user đã đăng nhập rồi phát mọi sự kiện của tenant `t1`, user chỉ có quyền xem project `p1` có thể nhận cả cập nhật từ project `p2`, tài liệu bị hạn chế hoặc thông tin nội bộ. Nếu quyền `p1` bị thu hồi trong khi kết nối vẫn mở, những event mới có thể tiếp tục lộ nếu server chỉ kiểm quyền lúc handshake.

**SSE authorization** là tập quyết định và cơ chế thực thi quyền **khi mở luồng, đăng ký channel, nhận từng event và replay event cũ**. Các quyết định dựa trên **subject – action – resource – context**, kết hợp RBAC/ABAC, tenant/object/field scope, thực thi phía server, kiểm toán và kiểm thử lỗ hổng truy cập.

### Mục tiêu học tập

Sau bài, người học có thể phân biệt `events.connect`, `events.subscribe`, `events.receive` và `events.replay`; bảo vệ session/cookie/CORS; ngăn rò dữ liệu do fan-out sai tenant hoặc ACL; xử lý `Last-Event-ID`, reconnect, quyền bị thu hồi, token hết hạn; triển khai TypeScript, SQL replay guard, audit, giới hạn kết nối và negative tests.

## 1. SSE hoạt động thế nào?

SSE sử dụng một HTTP response kéo dài với MIME `text/event-stream`. Trình duyệt có thể dùng native `EventSource`. Server ghi nhiều sự kiện theo thứ tự qua cùng response:

~~~http
HTTP/1.1 200 OK
Content-Type: text/event-stream; charset=utf-8
Cache-Control: no-store

id: evt101
event: document.updated
data: {"documentId":"doc42","status":"review"}

id: evt102
event: notification
data: {"message":"A new update is available"}

~~~

Cấu trúc SSE có:

| Trường | Mục đích | Chú ý |
|---|---|---|
| `data:` | Nội dung event, có thể nhiều dòng | Phải kiểm quyền và lọc PII |
| `event:` | Loại event cho listener | Không phải bằng chứng quyền |
| `id:` | Cursor để resume/reconnect | Không phải token/capability |
| `retry:` | Gợi ý thời gian reconnect | Không phải TTL session |
| Dòng trống | Kết thúc một event | Cần encode đúng chuẩn |

SSE chủ yếu **server → client một chiều**. Nó không phải API gửi command. Nếu client muốn archive hoặc approve document, phải gọi một HTTP endpoint khác có authorization tương ứng. Event `invoice.ready` không cấp `invoice.approve`.

## 2. SSE và WebSocket khác nhau ra sao?

| Tiêu chí | SSE | WebSocket |
|---|---|---|
| Dữ liệu | Server → client | Hai chiều |
| Kênh | HTTP streaming | WebSocket protocol |
| Browser API | `EventSource` | `WebSocket` |
| Kết nối lại | Browser EventSource tự reconnect | Thường tự triển khai |
| Resume | `id` và `Last-Event-ID` | App định nghĩa riêng |
| Kiểm quyền | Handshake, subscribe, từng event, replay | Handshake, từng message, từng action |
| Phù hợp | Progress, notification, activity feed | Chat và tương tác hai chiều |

Không giao thức nào tự giải quyết RBAC, ABAC hoặc kiểm quyền resource. **Một kết nối được phép không đồng nghĩa mọi message/event trong kết nối đó đều được phép.**

## 3. Nguy cơ đặc thù của kết nối lâu dài

Giả sử:

~~~text
T0: u17 có role project_viewer@t1/p1.
T1: SSE GET được xác thực và mở.
T2: Admin thu hồi viewer role của u17.
T3: doc42 trong p1 có cập nhật nhạy cảm.
T4: Broker vẫn gửi event doc42 qua subscription cũ.
~~~

Chỉ kiểm ở T1 khiến T4 có thể thành **stale authorization**.

Các nhóm rủi ro:

- **BOLA/IDOR:** Dùng project/document ID của người khác để subscribe hoặc replay.
- **BFLA:** Gọi endpoint admin/audit stream khi không có quyền chức năng.
- **Cross-tenant:** Fan-out sai làm gửi event tenant t2 cho session t1.
- **Stale ACL/session:** Connection tồn tại sau revoke, logout, user disabled.
- **Replay abuse:** Tự khai `Last-Event-ID` để lấy lịch sử không có quyền.
- **Payload overexposure:** Gửi full document, secret hoặc private notes.
- **Metadata leak:** Event ID, topic name, count, error giúp suy đoán tài nguyên.
- **Credential confusion:** Downstream nhận session/token không đúng audience.
- **Resource exhaustion:** Mở hàng trăm streams hoặc reconnect liên tục.
- **Session confusion:** Đổi user/account trong trình duyệt nhưng stream cũ vẫn hoạt động.

Vì transport là server → client, rủi ro trọng tâm thường là **server gửi nhầm dữ liệu**, không phải client gửi lệnh sai qua SSE.

## 4. Bốn quyết định phân quyền không được gộp

Một chính sách tốt có thể có:

~~~text
events.connect   -- có được mở endpoint SSE không?
events.subscribe -- có được theo dõi tenant/project/channel này không?
events.receive   -- có được nhận event trên resource này ở hiện tại không?
events.replay    -- có được nhận các event lịch sử từ cursor này không?
~~~

Giả sử actor được subscribe project `p1`; bên trong có một document restricted mà user không được đọc. `PERMIT subscribe` **không tự tạo PERMIT receive** trên document restricted.

Công thức kiểm một event:

~~~text
MAY_DELIVER =
  AuthenticatedActiveActor
  AND SessionAndSubscriptionAreCurrent
  AND TenantAndChannelMatch
  AND EventTypeAllowed
  AND ActorAuthorizedForEventResource
  AND FieldAndClassificationPolicySatisfied
  AND NoExplicitDeny
~~~

Với replay còn cần:

~~~text
AND CursorBelongsToRequestedStream
AND EventIsInRetentionWindow
AND ReplayPolicyAllowsHistoricalRead
~~~

**Không coi event ID là quyền truy cập.** ID chỉ xác định vị trí tiến trình, không chứng minh người gửi có quyền trên item được phát ở vị trí đó.

## 5. Bài toán SaaS đa tenant

~~~text
Tenant t1:
  u17: viewer project p1
  u18: editor project p1
  u19: member t1 nhưng không có quyền p1
  u20: security auditor t1 (permission riêng)

Tenant t2:
  u30: owner project p2
  u17: viewer tenant t2 nhưng không có quyền project p2

Documents:
  doc42: tenant=t1, project=p1, internal
  doc43: tenant=t1, project=p1, restricted
  doc44: tenant=t2, project=p2, internal
  doc45: tenant=t1, project=p3, internal

Events:
  evt101: doc42.updated@t1/p1
  evt102: doc43.updated@t1/p1
  evt103: doc44.updated@t2/p2
  evt104: doc45.updated@t1/p3
~~~

Policy minh họa: user phải có `events.subscribe` ở project, `document.read` tại resource và thêm `document.readRestricted` để thấy payload restricted. Auditor không mặc nhiên được dùng project stream chứa dữ liệu đầy đủ; audit có action/field scopes riêng.

| Yêu cầu của u17 | Kết quả |
|---|---|
| Subscribe `t1/p1` | Có thể PERMIT |
| Nhận evt101 | Có thể PERMIT với field scope |
| Nhận evt102 | DENY hoặc loại bỏ field/metadata theo policy |
| Nhận evt103 | DENY do tenant/project |
| Nhận evt104 | DENY do project p3 |
| Replay evt103 từ t2 | DENY |
| Nhận evt101 sau revoke p1 | DENY |
| u19 subscribe p1 chỉ vì membership t1 | DENY |

**Membership tenant không tự tạo quyền thấy mọi project hoặc document trong tenant.**

## 6. Áp dụng subject – action – resource – context

Một input PDP:

~~~json
{
  "subject": {"actorId":"u17","tenantId":"t1","sessionId":"sess17"},
  "action": "events.receive",
  "resource": {
    "type":"document",
    "id":"doc42",
    "tenantId":"t1",
    "projectId":"p1",
    "classification":"internal"
  },
  "context": {
    "subscriptionId":"sub42",
    "channel":"project:p1",
    "eventType":"document.updated",
    "phase":"LIVE"
  }
}
~~~

Thông tin actor/session lấy từ authentication; project/document membership và event metadata lấy từ PIP; subscription scope do backend xác lập; policy version thuộc PAP. Không nhận một object với `actorId` hoặc `tenantId` do client tự gán làm bằng chứng cấp quyền.

**Các action khác nhau**: `project.events.read`, `document.events.read`, `document.restrictedEvents.read`, `billing.events.read` và `security.auditStream.read` có thể cần roles và safeguards riêng. Một event `security.roleChanged` không tự trở thành public chỉ vì được gửi qua endpoint cũng chứa `project.heartbeat`.

## 7. Route, handshake và kết nối được cấp

Ví dụ:

~~~http
GET /api/tenants/t1/projects/p1/events
Accept: text/event-stream
Cookie: __Host-session=...
~~~

Ở server:

1. Validate session/token từ authentication.
2. Resolve actor, tenant membership, project thật và channel scope.
3. Kiểm `events.connect` + `project.events.subscribe` tại đúng tenant.
4. Kiểm resource state, account restrictions, consent/context nếu policy yêu cầu.
5. Chỉ khi PERMIT mới tạo subscription và trả `200 text/event-stream`.
6. Gắn actor/session/tenant/project/policy revision vào subscription server-side.
7. Mọi event sau đó vẫn qua per-event enforcement.

Response minh họa:

~~~http
HTTP/1.1 200 OK
Content-Type: text/event-stream; charset=utf-8
Cache-Control: no-store
X-Content-Type-Options: nosniff

: connected

event: ready
data: {"status":"connected"}

~~~

Không phát event trước khi kiểm quyền. Dùng `Cache-Control: no-store` để giảm nguy cơ lưu nội dung nhạy cảm; cấu hình proxy/CDN để không cache/đệm stream ngoài ý định. `ready` và comment heartbeat cũng không được tiết lộ resource nằm ngoài scope.

## 8. Native EventSource và authentication

Trên cùng origin, EventSource dùng cookie theo chính sách cookie/browser:

~~~js
const es = new EventSource(
  "/api/tenants/t1/projects/p1/events"
);
es.addEventListener("document.updated", (e) => {
  const data = JSON.parse(e.data);
  renderAuthorizedData(data);
});
~~~

Với cross-origin, khi thực sự cần cookie credentials:

~~~js
const es = new EventSource(
  "https://events.example.invalid/tenants/t1/projects/p1",
  { withCredentials: true }
);
~~~

Native `EventSource` **không có API chuẩn để tự đặt header `Authorization: Bearer ...` tùy ý**. Các cách tiếp cận gồm cookie session an toàn, hoặc dùng `fetch` streaming với bearer header và tự triển khai parser/reconnect.

**Không đặt token truy cập dài hạn trên URL** như `/events?token=SECRET` vì query string có thể vào access logs, browser history, monitoring, Referer hoặc analytics. Nếu buộc dùng một ticket trong URL, cần TTL rất ngắn, scope hẹp, tính sử dụng một lần hoặc cơ chế revoke và chống log credential.

## 9. CORS, cookie, SameSite và CSRF

- **Authentication:** Cookie/bearer token phải được validate, chưa đủ cho authorization.
- **CORS:** Hạn chế origin web nào đọc response; không phải cơ chế xác định user có quyền resource.
- **Cookie SameSite:** Giảm một số tình huống cross-site gửi cookie; không thay toàn bộ kiểm soát CSRF.
- **Origin/Fetch Metadata:** Có thể chặn những cross-site requests không mong muốn và ngăn tiêu tốn stream slots.
- **CSRF:** Các HTTP endpoints thay đổi dữ liệu (mark-read, change-subscription, admin actions) phải có bảo vệ theo mô hình cookie/session.
- **XSS:** Script trên origin hợp lệ có thể đọc nội dung stream mà user được cấp; cần output encoding/CSP và kiểm dữ liệu.
- **Credentials+CORS:** Không dùng wildcard origin với credentialed cross-origin SSE; phải dùng allowlist origins cụ thể.

Browser có thể mở cross-origin GET tùy cookie/origin policies, nhưng **không được dựa vào CORS để thay authorization**: non-browser clients không bị bảo vệ bởi same-origin policy tương tự.

Đường `GET /events` chủ yếu đọc dữ liệu và quản lý kết nối nội bộ, không được ẩn hành động đổi role, xác nhận thanh toán hoặc xóa dữ liệu. Nếu SSE UI cần thay đổi trạng thái nghiệp vụ, dùng API command riêng có authz/CSRF phù hợp.

## 10. PEP/PDP/PIP/PAP và luồng quyết định

~~~mermaid
flowchart TD
    A[EventSource GET] --> B[PEP authenticate]
    B --> C[PIP actor membership project]
    D[PAP subscribe receive replay policy] --> E[PDP evaluate subscribe]
    C --> E
    E --> F{PERMIT subscribe?}
    F -- No --> G[DENY no stream]
    F -- Yes --> H[Create scoped subscription]
    H --> I[Broker receives event]
    I --> J[PIP event resource current ACL]
    J --> K[PDP evaluate receive]
    K --> L{PERMIT event?}
    L -- Yes --> M[Project safe fields and send SSE]
    L -- No --> N[Suppress or revoke subscription]
    M --> O[Audit outcome]
    N --> O
~~~

**PEP** chặn handshake và từng event trước khi gửi bytes; **PDP** tính quyết định, **PIP** tải identity/roles/ACL/resource, **PAP** quản lý action policy/deny rules/version. Broker chuyển messages, **không ban thẩm quyền**. Serializer phải project các fields theo quyền người nhận.

Trong app nhỏ, các vai trò có thể cùng process nhưng không được gộp `connect PERMIT` thành `receive PERMIT` vĩnh viễn.

## 11. Subscription là một grant có phạm vi, không phải kết nối vô danh

Một subscription được server quản lý có thể chứa:

~~~text
subscriptionId = sub42
actorId = u17
authSessionId = sess17
tenantId = t1
channelType = project
projectId = p1
allowedEventTypes = [document.updated, document.deleted]
createdAt = server timestamp
expiresAt = server timestamp + bounded TTL
policyVersion = sse-v4
state = ACTIVE
~~~

**Bất biến:** Người gọi không được thay `actorId`, `tenantId`, `projectId` hoặc `allowedEventTypes` bằng body/header sau khi subscription đã được cấp. Nếu yêu cầu stream khác, phải tạo subscription mới và kiểm lại quyền.

Có thể quản lý states:

| State | Ý nghĩa | Có gửi event mới? |
|---|---|---|
| `REQUESTED` | Chưa xác minh quyền nếu có approval workflow | Không |
| `ACTIVE` | Được kết nối theo scope và thời hạn | Chỉ khi per-event policy đạt |
| `CLOSING` | Server đang ngắt, không nhận thêm event | Không |
| `CLOSED` | Connection/client đã kết thúc | Không |
| `REVOKED` | Quyền subscribe bị thu hồi | Không |
| `EXPIRED` | Vượt TTL/session expiry | Không |

Một subscription có thể tồn tại dưới dạng in-memory state gắn connection hoặc durable record nếu nhiều node cần phối hợp. Dù ở đâu, cần bảo đảm quyền được tái kiểm và có cơ chế revoke/expiry phù hợp kiến trúc.

### Kết nối không phải capability vô thời hạn

Lấy được connection và subscription ID không có nghĩa user có quyền vô hạn. Subscription ID **không tự cấp quyền**. Nếu API quản lý subscriptions có `GET /subscriptions/:id` hoặc `DELETE /subscriptions/:id` thì phải kiểm actor/tenant/owner, không coi ID khó đoán là authorization.

## 12. Policy kết nối và policy nhận event

Một policy tổng quát:

~~~text
SUBSCRIBE_PERMIT :=
  actor.active
  AND authSession.valid
  AND actor.memberOf(tenant)
  AND project.belongsTo(tenant)
  AND actor.has("project.events.subscribe", project)
  AND requestedChannelType.allowed
  AND requestedEventTypes subsetOf allowedTypes
  AND NoExplicitDeny

RECEIVE_PERMIT :=
  subscription.active AND notExpired
  AND actor/sessionStillValid
  AND event.tenant = subscription.tenant
  AND event.channelProject = subscription.project
  AND event.eventType in subscription.allowedTypes
  AND actor.has("document.read", event.document)
  AND event.classificationAllows(actor)
  AND fieldsAreProjectedToAllowedSet
~~~

Điều kiện `document.read` là ví dụ object-level. Với `project.memberJoined` có thể resource là membership, với `billing.invoiceCreated` là invoice; **không phải mọi event đều có document ID**. Mỗi loại event cần xác định resource và permission tương ứng trong catalog.

### Phân biệt sự kiện với dữ liệu của nó

Một user có thể được biết “có cập nhật mới” nhưng không được đọc full content. Policy có thể cho phép một event tối thiểu:

~~~json
{"type":"project.activity","hasNewUpdates":true}
~~~

trong khi từ chối:

~~~json
{
  "type":"document.updated",
  "documentId":"doc43",
  "title":"Restricted acquisition plan",
  "ownerEmail":"private@example.invalid",
  "internalNotes":"confidential"
}
~~~

Ngay cả `documentId`, title, owner, update timestamp cũng có thể là metadata không được công bố. Phải định nghĩa **các field được tiết lộ** thay vì chỉ bỏ `internalNotes` rồi coi mọi thứ còn lại an toàn.

## 13. TypeScript: mô hình dữ liệu cho SSE authorization

Ví dụ sau sử dụng dự án và tài liệu của bài tập. Code là mô hình PDP để học, không phải một HTTP server có đầy đủ authentication/session store.

~~~ts
type Actor = {
  id: string;
  suspended: boolean;
  authSessionId: string;
};

type Membership = {
  actorId: string;
  tenantId: string;
  active: boolean;
};

type ProjectGrant = {
  actorId: string;
  tenantId: string;
  projectId: string;
  role: "viewer" | "editor";
  active: boolean;
};

type Project = {
  id: string;
  tenantId: string;
  archived: boolean;
};

type DocumentResource = {
  id: string;
  tenantId: string;
  projectId: string;
  classification: "internal" | "restricted";
  archived: boolean;
};

type Subscription = {
  id: string;
  actorId: string;
  authSessionId: string;
  tenantId: string;
  projectId: string;
  state: "ACTIVE" | "REVOKED" | "CLOSED" | "EXPIRED";
  allowedTypes: readonly string[];
  expiresAtMs: number;
  policyVersion: string;
};

type EventEnvelope = {
  id: string;
  tenantId: string;
  projectId: string;
  documentId: string;
  eventType: string;
  eventCreatedAtMs: number;
};

type Decision = {
  effect: "PERMIT" | "DENY";
  reasonCode: string;
  policyVersion: string;
};

const POLICY_VERSION = "sse-v4";
const ALLOWED_PROJECT_EVENTS = new Set([
  "document.updated", "document.deleted"
]);

const PERMIT = (reasonCode: string): Decision => ({
  effect: "PERMIT",
  reasonCode,
  policyVersion: POLICY_VERSION
});
const DENY = (reasonCode: string): Decision => ({
  effect: "DENY",
  reasonCode,
  policyVersion: POLICY_VERSION
});
~~~

### Các nguồn dữ liệu tin cậy

- `Actor`/`authSessionId` do authentication/session verifier cung cấp.
- `Membership` và `ProjectGrant` lấy từ PIP/DB có source version tin cậy.
- `Project`, `DocumentResource` lấy bằng tenant-scoped repository.
- `Subscription` do server tạo; người dùng không tự chọn scope.
- `EventEnvelope` lấy từ event store/broker có provenance và integrity, không tin event giả từ client.
- `POLICY_VERSION` do PAP quản lý, thay đổi policy phải có chiến lược invalidate/re-evaluate.

## 14. TypeScript: quyết định cho quyền subscribe

~~~ts
function decideSubscribe(
  actor: Actor,
  tenantId: string,
  project: Project | null,
  membership: Membership | null,
  grant: ProjectGrant | null,
  requestedTypes: readonly string[]
): Decision {
  if (actor.suspended) return DENY("ACTOR_SUSPENDED");
  if (!membership?.active ||
      membership.actorId !== actor.id ||
      membership.tenantId !== tenantId) {
    return DENY("TENANT_MEMBERSHIP_REQUIRED");
  }
  if (!project || project.tenantId !== tenantId ||
      project.archived) {
    return DENY("PROJECT_NOT_ACCESSIBLE");
  }
  if (!grant?.active ||
      grant.actorId !== actor.id ||
      grant.tenantId !== tenantId ||
      grant.projectId !== project.id ||
      !["viewer", "editor"].includes(grant.role)) {
    return DENY("PROJECT_SUBSCRIPTION_DENIED");
  }
  if (requestedTypes.length === 0 ||
      requestedTypes.some(t => !ALLOWED_PROJECT_EVENTS.has(t))) {
    return DENY("EVENT_TYPES_NOT_ALLOWED");
  }
  return PERMIT("SUBSCRIPTION_ALLOWED");
}
~~~

`decideSubscribe` chỉ minh họa quyền subscribe theo RBAC project. Hệ thống thật có thể có nhóm, direct ACL, explicit deny, consent, device assurance, quota và MFA cho streams nhạy cảm. Không lấy requestedTypes trực tiếp làm `allowedTypes` nếu chưa validate.

## 15. TypeScript: kiểm quyền lại trước từng event

Giả sử `isDocumentReadable` và `isSessionValid` là **kết quả từ nguồn server có thẩm quyền**, không phải Boolean do client khai.

~~~ts
type DeliveryContext = {
  nowMs: number;
  sessionValid: boolean;
  memberActive: boolean;
  projectGrantActive: boolean;
  documentReadable: boolean;
  canReadRestricted: boolean;
};

function decideDelivery(
  actor: Actor,
  sub: Subscription,
  event: EventEnvelope,
  resource: DocumentResource | null,
  ctx: DeliveryContext
): Decision {
  if (actor.suspended || !ctx.sessionValid ||
      !ctx.memberActive || !ctx.projectGrantActive) {
    return DENY("ACTOR_OR_GRANT_REVOKED");
  }
  if (sub.state !== "ACTIVE" ||
      sub.policyVersion !== POLICY_VERSION ||
      sub.actorId !== actor.id ||
      sub.authSessionId !== actor.authSessionId ||
      !Number.isFinite(ctx.nowMs) ||
      ctx.nowMs >= sub.expiresAtMs) {
    return DENY("SUBSCRIPTION_NOT_ACTIVE");
  }
  if (sub.tenantId !== event.tenantId ||
      sub.projectId !== event.projectId ||
      !sub.allowedTypes.includes(event.eventType) ||
      !ALLOWED_PROJECT_EVENTS.has(event.eventType)) {
    return DENY("EVENT_OUTSIDE_SUBSCRIPTION");
  }
  if (!resource ||
      resource.id !== event.documentId ||
      resource.tenantId !== sub.tenantId ||
      resource.projectId !== sub.projectId) {
    return DENY("EVENT_RESOURCE_MISMATCH");
  }
  if (!ctx.documentReadable || resource.archived) {
    return DENY("DOCUMENT_ACCESS_DENIED");
  }
  if (resource.classification === "restricted" &&
      !ctx.canReadRestricted) {
    return DENY("CLASSIFICATION_DENIED");
  }

  return PERMIT("EVENT_DELIVERY_ALLOWED");
}
~~~

### Vì sao không chỉ kiểm grant lúc subscribe?

`ctx.projectGrantActive` và `ctx.documentReadable` được đánh giá tại **thời điểm delivery** theo SLA consistency; nếu grant bị thu hồi sau handshake, event mới phải bị chặn.

Một phương án hiệu quả là dùng ACL revision/permission cache có invalidation đáng tin, nhưng không thể cache `ALLOW` vĩnh viễn theo user/channel. Mỗi event phải được ràng buộc **đúng object và policy scope**.

**Deny by default:** Nếu session store, PDP hay PIP gặp lỗi, backend không được tự dùng cached ALLOW không bảo đảm; cần suppress event, tạm ngừng hoặc đóng stream theo contract.

## 16. Unit tests cho quyết định event

~~~ts
const now = 1_800_000_000_000;

const actor: Actor = {
  id: "u17", suspended: false,
  authSessionId: "sess17"
};
const sub: Subscription = {
  id: "sub42", actorId: "u17",
  authSessionId: "sess17", tenantId: "t1",
  projectId: "p1", state: "ACTIVE",
  allowedTypes: ["document.updated"],
  expiresAtMs: now + 600_000,
  policyVersion: POLICY_VERSION
};
const event: EventEnvelope = {
  id: "evt101", tenantId: "t1",
  projectId: "p1", documentId: "doc42",
  eventType: "document.updated",
  eventCreatedAtMs: now - 1000
};
const doc: DocumentResource = {
  id: "doc42", tenantId: "t1", projectId: "p1",
  classification: "internal", archived: false
};
const ctx: DeliveryContext = {
  nowMs: now,
  sessionValid: true, memberActive: true,
  projectGrantActive: true,
  documentReadable: true,
  canReadRestricted: false
};

expect(decideDelivery(actor, sub, event, doc, ctx).effect)
  .toBe("PERMIT");

expect(decideDelivery(
  actor, sub, { ...event, tenantId: "t2" }, doc, ctx
).effect).toBe("DENY");

expect(decideDelivery(
  actor, sub, event,
  { ...doc, classification: "restricted" }, ctx
).effect).toBe("DENY");

expect(decideDelivery(
  actor, { ...sub, state: "REVOKED" }, event, doc, ctx
).effect).toBe("DENY");

expect(decideDelivery(
  actor, sub, event, doc,
  { ...ctx, projectGrantActive: false }
).effect).toBe("DENY");

expect(decideDelivery(
  actor, { ...sub, expiresAtMs: now }, event, doc, ctx
).effect).toBe("DENY");
~~~

Unit tests chưa chứng minh SSE HTTP implementation, event broker, replay, cache và stream disconnect đều enforce đúng. Các phần đó cần integration tests.

## 17. TypeScript: SSE route với server-side PEP

Pseudocode TypeScript sau tập trung vào **đường an toàn**, giữ các interface như `loadSubscribeContext` và `loadAuthoritativeEvent` ở mức trừu tượng để không nhầm ví dụ là một framework đầy đủ:

~~~ts
app.get("/tenants/:tenantId/projects/:projectId/events",
  requireAuthenticatedSession,
  async (req, res) => {
    const actor = req.authenticatedActor;
    const tenantId = parseTenantId(req.params.tenantId);
    const projectId = parseProjectId(req.params.projectId);

    if (!actor || !tenantId || !projectId) {
      return res.sendStatus(400);
    }

    // Server resolve project, tenant, membership, grant.
    const start = await loadSubscribeContext({
      actorId: actor.id, tenantId, projectId
    });
    const decision = decideSubscribe(
      actor, tenantId, start.project,
      start.membership, start.grant,
      ["document.updated"]
    );
    if (decision.effect !== "PERMIT") {
      await auditDeniedSubscribe(actor.id, tenantId);
      return res.sendStatus(403);
    }

    const sub = await createScopedSubscription({
      actorId: actor.id,
      authSessionId: actor.authSessionId,
      tenantId, projectId,
      types: ["document.updated"],
      expiresAtMs: serverClock.now() + 15 * 60_000,
      policyVersion: POLICY_VERSION
    });

    res.status(200);
    res.setHeader("Content-Type", "text/event-stream; charset=utf-8");
    res.setHeader("Cache-Control", "no-store");
    res.setHeader("X-Content-Type-Options", "nosniff");
    res.flushHeaders?.();

    // Mọi event được đưa qua một hàng đợi tuần tự có giới hạn;
    // không được dispatch song song khiến order/revision bị đảo.
    const unsubscribe = await broker.subscribeScoped(
      sub.tenantId, sub.projectId, async (candidateId) => {
        const envelope = await loadAuthoritativeEvent(candidateId);
        if (!envelope) return;
        const { resource, context } =
          await loadCurrentDeliveryContext(actor, sub, envelope);

        const d = decideDelivery(
          actor, sub, envelope, resource, context
        );
        if (d.effect !== "PERMIT") {
          await auditSuppressedEvent(actor.id, sub.id, envelope.id);
          return;
        }

        // Serialize only fields that this recipient may read.
        const safe = await projectEventForRecipient(
          actor, resource, envelope, context
        );
        if (!safe) return;

        // safe.type and safe.id must be allowlisted/validated.
        res.write("id: " + safe.id + "\n");
        res.write("event: " + safe.type + "\n");
        res.write("data: " + JSON.stringify(safe.payload) + "\n\n");
        await auditDeliveredEvent(actor.id, sub.id, envelope.id);
      }
    );

    req.on("close", async () => {
      unsubscribe();
      await closeSubscription(sub.id);
    });
  }
);
~~~

**Đây là pseudocode về ranh giới bảo mật, chưa phải server production hoàn chỉnh.** Production cần xử lý errors/rejections, stream end, backpressure, bounded queue, heartbeat/recheck, timeouts, race with revoke, cleanup trong `finally`, broker ordering và event ID validation. Không đặt `res.write` trước khi per-event PERMIT, và không gọi callback song song không kiểm soát nếu thứ tự event quan trọng.

### Encoding và injection

SSE là protocol text; không nối raw user input vào các dòng `event:` hoặc `id:`. Dùng ID opaque có validate theo allowlist ký tự, event type lấy từ registry, dữ liệu JSON.stringify và encode an toàn. Để tránh newline injection, phải chuẩn hóa mọi trường protocol và không cho payload raw chèn dòng `id:`, `event:` hoặc `retry:`.

Client nhận JSON rồi đưa vào DOM cần xử lý **XSS**: không gán text không tin cậy bằng `innerHTML`.

## 18. Fan-out: broker topic không phải security boundary

Một thiết kế broker:

~~~text
broker topic = tenant:t1:project:p1
subscribers = u17, u18, ...
event = doc42.updated
~~~

Topic là cơ chế chuyển phát, **không chứng minh user được xem toàn bộ event trên đó**. Hai user cùng subscribe p1 vẫn có quyền object khác nhau; một user có thể không được xem tài liệu restricted.

Các kiến trúc:

| Cách phát | Điểm cần kiểm |
|---|---|
| Broadcast chung payload | Dễ lộ data nếu mỗi subscriber không được lọc |
| Per-subscriber projection | Kiểm từng recipient/resource/field trước gửi |
| Channel theo permission cohort | Phải cập nhật cohort sau ACL changes; không dựa vào cohort stale |
| Truy vấn event store khi delivery | Có thể an toàn hơn nếu query scoped, cần performance/backpressure |
| Materialized per-user inbox | Có thể lưu kết quả eligibility nhưng phải xét revoke/replay |

Để tránh **confused deputy**, service publisher cần identity/provenance; event `tenantId`, `resourceId` và `classification` phải được kiểm khi nhận từ nguồn bên ngoài hoặc từ service nội bộ chưa đáng tin như authority. Không cho client publish event giả rồi server fan-out toàn tenant.

## 19. Per-event filtering và field-level authorization

Một document event có thể được tạo bởi service với payload lớn:

~~~json
{
  "documentId":"doc43",
  "title":"Highly restricted plan",
  "ownerEmail":"private@example.invalid",
  "editedBy":"u18",
  "internalNotes":"Secret negotiation",
  "changedFields":["title","internalNotes"]
}
~~~

Server không nên phát toàn bộ payload rồi hy vọng frontend ẩn fields. Cần **projection riêng cho mỗi recipient**, ví dụ:

~~~json
{
  "documentId":"doc42",
  "eventType":"document.updated",
  "changedFields":["title"]
}
~~~

Với user không có quyền đọc doc43, nhiều khi **không nên gửi event gì cả**, kể cả `documentId` hoặc `changedFields`.

### Các trường hợp dễ lộ

- `document.created`: title/owner reveal resource mới ngoài scope.
- `document.deleted`: tombstone chứa tên object bị cấm.
- `permission.changed`: danh sách principals/roles có thể nhạy cảm.
- `invoice.paid`: amount/customer/payment metadata cần permission riêng.
- `user.online`: trạng thái hiện diện có thể là dữ liệu riêng tư.
- `audit.event`: security logs đòi action khác project events.
- `error`: chi tiết backend, resource existence, exception stack không nên stream ra client.

**Không tạo một event type `generic.updated` rồi cho mọi UI tự kiểm metadata.** Phân loại type/resource/fields là một phần authorization.

## 20. Thu hồi quyền, hết hạn phiên và đóng kết nối

Các thay đổi:

~~~text
Membership t1 của u17 bị deactivate.
Grant viewer@p1 của u17 bị revoke.
Document doc42 đổi classification internal -> restricted.
User u17 bị suspended.
Auth session sess17 bị logout hoặc expire.
PAP phát policy v5 cấm project events.
~~~

Tất cả có thể yêu cầu chặn **event tiếp theo** trên stream đã mở.

Một chiến lược nhiều lớp:

1. Server giữ `actorId`, `authSessionId`, `tenantId`, `projectId` và policy revision cho subscription.
2. Event dispatch recheck current actor/role/ACL/classification theo cơ chế nhất quán được thiết kế.
3. Hệ thống quyền phát **revocation notification** để đóng stream/invalidate subscription nhanh.
4. Có periodic revalidation/heartbeat để phát hiện trường hợp notification bị mất.
5. Token/session expiry có upper bound; không cho mở stream giữ quyền vượt hạn hợp lệ.
6. Policy/version drift được xử lý: invalidate hoặc re-evaluate theo policy mới.
7. Kết nối đã mất quyền không được tiếp tục nhận buffered events đang chờ phát.
8. Audit disconnect reason, nhưng không tiết lộ ACL chi tiết cho client ngoài quyền.
9. Không giả rằng close stream có thể **thu hồi bytes đã gửi**; việc ngăn event tương lai và TTL dữ liệu là hai việc khác nhau.

**SLA thu hồi:** “Revoke có hiệu lực ngay” chỉ đúng khi cơ chế event delivery, cache, queue, replica và connection đều đáp ứng nhất quán; nếu còn độ trễ phải xác định và kiểm thử giới hạn, đặc biệt với dữ liệu nhạy cảm.

## 21. Reconnect và `Last-Event-ID` là đầu vào không đáng tin

Native EventSource có cơ chế tự kết nối lại sau một số lỗi/ngắt kết nối. Nếu server gửi `id: evt101`, client có thể mang cursor đó trong `Last-Event-ID` ở request tiếp theo:

~~~http
GET /api/tenants/t1/projects/p1/events
Last-Event-ID: evt101
Cookie: __Host-session=...
~~~

**Last-Event-ID chỉ là vị trí được client yêu cầu resume**, không phải bằng chứng:

- Client đã thực sự nhận sự kiện đó.
- Client được phép đọc các sự kiện trước/sau nó.
- Cursor thuộc tenant/project hiện hành.
- Session hiện tại có cùng user/quyền như lúc event được phát.
- Event ở cursor tồn tại hoặc nằm trong retention.

Một client HTTP tùy ý có thể gửi `Last-Event-ID: evt999` để dò lịch sử. Phải coi nó giống request parameter: parse, giới hạn size, kiểm cấu trúc, ràng buộc stream và **authorize replay**.

### Quy trình reconnect

~~~text
1. Authenticate session hiện tại.
2. Authorize lại events.connect và events.subscribe.
3. Validate Last-Event-ID syntax và length.
4. Map cursor vào đúng stream tenant/project đã authorize.
5. Xác định retention window/replay policy và giới hạn số events.
6. Query event store với tenant/channel/object guards.
7. Recheck per-event authorization và field projection.
8. Chỉ stream những event PERMIT; ghi audit replay.
9. Chuyển sang nhận live events không làm mất/nhân đôi vô ý.
~~~

Client đổi tài khoản từ u17 sang u19 nhưng giữ cursor cũ **không được nhận events vì `Last-Event-ID` tồn tại**. Mọi reconnect là một lần yêu cầu quyền mới.

### Tình huống cursor không hợp lệ

Một lựa chọn an toàn là trả lỗi chung hoặc sự kiện `resync-required` không chứa dữ liệu ngoài scope, rồi client tải snapshot hiện tại bằng **API có phân quyền**. Không tự động phát **toàn bộ lịch sử** vì client gửi cursor không tìm thấy.

## 22. Semantics quyền với lịch sử và thời điểm

Có hai câu hỏi riêng:

1. User hiện có quyền đọc resource không?
2. User được phép đọc **sự kiện lịch sử trước khi quyền được cấp** không?

Ví dụ:

~~~text
T0: evt100 về dự án p1 khi u17 chưa có role viewer.
T1: u17 được cấp viewer@p1.
T2: u17 reconnect và xin replay từ evt90.
~~~

Nếu chỉ kiểm quyền hiện tại ở T2, u17 có thể xem `evt100` dù chưa có quyền ở T0. Điều này có thể đúng với policy cho phép xem full history, hoặc bị cấm với policy “chỉ từ thời điểm được chia sẻ”.

### Hai mô hình thường gặp

| Chính sách | Ý nghĩa | Kiểm tra |
|---|---|---|
| **Current-access history** | Ai được đọc resource hiện tại có thể xem lịch sử trong phạm vi retention | Current ACL + replay scope |
| **Access-from-grant-time** | Chỉ cho events từ thời điểm grant có hiệu lực | Current ACL + grant start/event time + policy |

Đối với dữ liệu bí mật hay thông tin được đổi classification, **current ACL đơn thuần có thể chưa đủ**; có thể cần event-time policy snapshot, grant history hoặc policy đặc thù.

Khi quyền bị revoke, **không mặc định cho replay các events từng nhận**. Nếu muốn cho user truy cập “lịch sử đã xem” sau revoke, đây là yêu cầu sản phẩm khác phải được xác định rõ.

**Không nên cố reconstruct permission quá khứ từ event ID đơn độc**. Cần dữ liệu grants/history có tính toàn vẹn hoặc contract truy cập được PAP ban hành.

## 23. Cursor phải gắn với stream và chống enumeration

Một cursor tốt nên được thiết kế như **opaque scoped cursor**, ví dụ:

~~~text
cursor = token ngẫu nhiên hoặc opaque ID
server record:
  tenantId = t1
  channelType = project
  projectId = p1
  sequence = 101
  createdAt = ...
  expiresAt = ...
~~~

Có thể dùng signed cursor chứa stream identity, sequence, version và expiry, nhưng chữ ký chỉ chứng minh server tạo cursor, **không cấp quyền xem data**. Dù signed, server vẫn phải kiểm user/tenant/object/action và giới hạn replay.

Một cursor dạng `evt-t1-p1-101` có thể tiết lộ tenant/project/volume hoặc giúp dự đoán event IDs. Opaque IDs giúp giảm lộ metadata, nhưng **không thay authorization**.

### Chống replay cross-stream

~~~text
User subscribe: t1/p1
Header: Last-Event-ID từ t2/p2
=> DENY hoặc xử lý cursor không hợp lệ an toàn;
   tuyệt đối không đổi stream sang t2/p2.
~~~

Không được tìm event theo `id` global rồi suy tenant/project từ event và **tin ngược** thông tin đó làm subscription scope. Scope đã được server xác nhận từ actor/route trước, cursor chỉ được tra **bên trong scope**.

## 24. SQL: lấy cursor/replay data theo tenant và object permission

Giả sử PostgreSQL lưu:

~~~text
project_events:
  id, tenant_id, project_id, seq, event_type,
  document_id, created_at

documents:
  id, tenant_id, project_id, classification

tenant_memberships:
  user_id, tenant_id, active

project_grants:
  actor_id, tenant_id, project_id, role, active
~~~

Cursor do server map từ `Last-Event-ID` sang `seq` trong đúng stream:

~~~sql
-- $1 tenantId từ authenticated/server context
-- $2 projectId đã authorize
-- $3 opaque cursor ID đã validate
SELECT e.seq
FROM project_events AS e
WHERE e.tenant_id = $1
  AND e.project_id = $2
  AND e.id = $3;
~~~

**Việc tìm được cursor chưa tạo quyền truy cập.** Nếu không thấy hoặc hết retention, xử lý như invalid cursor/resync theo policy, không trả event metadata nhạy cảm cho caller.

Ví dụ query candidates theo current-access policy:

~~~sql
-- $1 tenantId tin cậy, $2 projectId,
-- $3 authenticatedActorId, $4 resolvedCursorSeq,
-- $5 maxItems từ server (đã giới hạn)
SELECT e.id, e.seq, e.event_type,
       e.document_id, e.created_at
FROM project_events AS e
JOIN documents AS d
  ON d.id = e.document_id
 AND d.tenant_id = e.tenant_id
 AND d.project_id = e.project_id
WHERE e.tenant_id = $1
  AND e.project_id = $2
  AND e.seq > $4
  AND EXISTS (
    SELECT 1 FROM tenant_memberships AS m
    WHERE m.tenant_id = e.tenant_id
      AND m.user_id = $3
      AND m.active = TRUE
  )
  AND EXISTS (
    SELECT 1 FROM project_grants AS g
    WHERE g.tenant_id = e.tenant_id
      AND g.project_id = e.project_id
      AND g.actor_id = $3
      AND g.active = TRUE
      AND g.role IN ('viewer', 'editor')
  )
  AND d.classification = 'internal'
ORDER BY e.seq
LIMIT LEAST($5, 100);
~~~

**Đây chỉ là một predicate minh họa** cho events của tài liệu internal với grant project. Nó chưa biểu diễn direct document ACL, resource-specific deny, event-time visibility, các action ngoài `document.updated` hoặc lịch sử của document đã xóa. Hệ thống có quyền chi tiết phải **bổ sung object-level PDP** trước khi serialize và gửi từng event.

Với event của document đã bị xóa, phép INNER JOIN không tìm được document và sẽ loại event (fail closed). Nếu sản phẩm muốn hiển thị tombstone, cần **policy/provenance lịch sử riêng**, không bỏ join/permission để trả tất cả tombstones.

### Khác biệt giữa query và payload

Query trên chỉ trả **metadata candidates**. Nếu payload event lưu trong event store, không được load toàn bộ dữ liệu rồi gửi ngay. Sau khi per-event PDP PERMIT, dùng **recipient-specific projection** và kiểm field-level quyền trước truyền.

## 25. Không mất event hoặc lộ event khi chuyển replay → live

Một race:

~~~text
T0: Server query events có seq <= 101.
T1: Event seq 102 được publish.
T2: Server subscribe live sau khi query xong.
T3: Seq 102 không còn ở replay, cũng không vào live.
~~~

Giải pháp phụ thuộc hạ tầng:

- Đăng ký live trước, buffer có giới hạn, replay đến một high-water mark rồi de-duplicate.
- Dùng một durable log/stream đọc liên tục từ cursor với thứ tự xác định.
- Chuyển subscription bằng một snapshot offset/transactionally recorded position.
- Khi gap không thể bù, gửi `resync-required` và hướng client tới API snapshot được authorize.

Đối với các event bị suppress do thiếu quyền, đừng vô tình coi `sequence gap` là quyền được xem các metadata bị bỏ qua. Một cursor `last delivered` có thể lệch khỏi `last processed`; thiết kế resume cần rõ, idempotent và không tạo vòng lặp replay vô hạn.

### Duplicates

SSE/reconnect không bảo đảm client xử lý chính xác một lần. Client có thể nhận lại event ID cũ và nên deduplicate theo **ID có stream scope**, không dùng event ID làm thẩm quyền. Một notification không được trừ tiền, cấp quyền hoặc thay trạng thái chỉ vì client nhận event lần nữa.

## 26. HTTP errors, 204, disconnect và client behavior

Trước khi stream bắt đầu:

| Điều kiện | Hành động server |
|---|---|
| Không authenticated | 401 hoặc challenge theo authentication contract |
| Authenticated nhưng thiếu subscribe permission | 403/404 theo existence policy |
| Target channel không tồn tại/không được xem | 404/403 nhất quán, không lộ metadata |
| Session expired/revoked | Reject, không trả stream |
| Rate limit/too many streams | 429 hoặc policy-specific response |
| Server/PDP/PIP lỗi | Fail closed, có thể 503 và retry policy |
| Cursor ngoài scope | Reject/resync một cách không tiết lộ |
| Kết nối đã subscribe hợp lệ | 200 `text/event-stream` |

Theo cơ chế EventSource, **HTTP 204 No Content** có thể được dùng để yêu cầu user agent **ngừng reconnect**. Việc client xử lý các status khác có thể khác nhau theo platform; không dựa vào client để bảo vệ server. **Mọi lần reconnect server vẫn phải authenticate và authorize lại.**

### Khi bị revoke lúc đang stream

Có thể:

1. Đóng connection ngay khi nhận revoke signal.
2. Phát một event trạng thái chung không tiết lộ chi tiết nếu policy cho phép, rồi đóng.
3. Dừng mọi delivery và buộc client reconnect để re-authenticate.
4. Ghi audit disconnect reason, không nhét chi tiết ACL/tenant vào error cho client ngoài scope.

Đừng tiếp tục gửi queued payloads chỉ vì chúng đã vào buffer trước khi revoke. Cần loại bỏ các event chưa phát khi quyền đã mất.

### Không coi heartbeat là PERMIT

Server có thể gửi comment heartbeat:

~~~text
: heartbeat

~~~

Heartbeat giúp tránh idle proxy timeout, nhưng **không chứng minh quyền vẫn hợp lệ**. Nếu heartbeat interval được dùng để revalidate, nó phải thực sự kiểm session/membership/revision; một comment đơn thuần không đủ.

## 27. Resource exhaustion và backpressure

Một tab mở nhiều EventSource connections, nhiều tab đồng thời hoặc script reconnect liên tục có thể gây quá tải connections, file descriptors, memory, CPU và PDP/PIP calls.

Các giới hạn nên cân nhắc:

| Kiểm soát | Mục tiêu |
|---|---|
| Số stream trên actor/session/tenant | Tránh quá nhiều subscriptions |
| Connection duration/TTL | Buộc reevaluate định kỳ |
| Rate limit handshake/reconnect | Ngăn reconnect storm |
| Replay limit và retention | Không trả vô hạn lịch sử |
| Bounded event queue | Không tích tụ payload trong memory |
| Backpressure/slow consumer policy | Ngăn client chậm chiếm tài nguyên |
| Per-event authorization budget | Không để fan-out vô hạn PDP calls |
| Heartbeat/idle timeout | Giải phóng zombie connections |
| Max event payload size | Tránh PII/DoS qua payload quá lớn |
| Broker consumer lag monitoring | Cảnh báo delay/scope inconsistency |

Với Node.js, `res.write` trả false có nghĩa đang chịu backpressure; server cần xử lý `drain`, queue bounds hoặc đóng stream để client reconnect/replay theo contract. **Không bỏ per-event authorization chỉ vì muốn giảm latency**.

SSE trên HTTP/1.1 có giới hạn thực tế về số connections đồng thời theo browser/origin; HTTP/2 multiplexing có thể giảm ràng buộc này nhưng không làm giảm yêu cầu permission/quota.

## 28. Cache, CDN, proxy và multi-node deployment

Một reverse proxy có thể:

- Buffer response khiến notifications đến muộn.
- Cache nhầm data stream của user A cho user B.
- Cắt kết nối sau idle timeout.
- Thử reconnect tới node khác không có subscription state.
- Gộp/migrate streams và mất `Last-Event-ID` semantics.

Các điều cần kiểm:

- `Content-Type: text/event-stream` chính xác, HTTP streaming hoạt động.
- `Cache-Control: no-store`/Cache-Control theo sản phẩm và cấu hình CDN/proxy không cache private SSE.
- Không bật shared cache cho personalized streams.
- Response có `Vary`/cookie/CORS semantics phù hợp nếu cần, nhưng **cache keys không thay authorization**.
- Không để authorization context bị giữ sai trong connection pool hoặc worker.
- Cross-node session/subscription/revocation store có consistency rõ.
- Broker channel namespace gắn tenant/project ID và identity đáng tin.
- Reconnect tới node bất kỳ vẫn phải reauthorize và replay đúng scope.
- Publisher/consumer xử lý duplicate events và thứ tự rõ ràng.

**Transport headers không thay bảo mật ứng dụng**. Cache-control giảm khả năng lưu sai nhưng không tự chặn việc server gửi nhầm event cho user ngoài scope.

## 29. Audit và monitoring cho SSE

Audit cần phân biệt **quyết định** và **bytes đã đưa ra stream**. Ví dụ mở kết nối:

~~~json
{
  "eventType":"authorization.sse_subscribe",
  "actorId":"u17",
  "tenantId":"t1",
  "channel":"project:p1",
  "subscriptionId":"sub42",
  "action":"project.events.subscribe",
  "decision":"PERMIT",
  "outcome":"SUBSCRIPTION_OPENED",
  "policyVersion":"sse-v4"
}
~~~

Một event được phép ghi:

~~~json
{
  "eventType":"authorization.sse_event",
  "actorId":"u17",
  "tenantId":"t1",
  "subscriptionId":"sub42",
  "eventId":"evt101",
  "resourceId":"doc42",
  "action":"events.receive",
  "decision":"PERMIT",
  "outcome":"WRITTEN_TO_STREAM",
  "policyVersion":"sse-v4"
}
~~~

Nếu `res.write` thành công theo nghĩa đưa data vào transport buffer, **không thể kết luận browser đã nhận hoặc xử lý event**. Nên dùng tên outcome như `WRITTEN_TO_STREAM` thay vì giả định người dùng đã đọc. Khi write fail/connection closed, ghi outcome tương ứng.

### Các tín hiệu giám sát

- Stream được mở/đóng/revoked/expired theo actor, tenant, project.
- Số event suppressed vì không đủ object/field permission.
- Kết nối còn mở sau logout/revoke.
- Cursor replay liên tục sai tenant hoặc ngoài retention.
- Excessive connections, replay bursts, reconnect storms.
- Broker fan-out vượt allowed recipients/tenant.
- Error rate PDP/PIP khi dispatch.
- Gap, duplicates, late events và backpressure drops.
- Thay policy version nhưng streams chưa revalidate.
- Audit thiếu actor/tenant/subscription metadata.

Log cần được bảo vệ; không ghi raw cookies/tokens, full payload, PII không cần thiết hoặc secret fields. ID event và subscription cũng có thể là dữ liệu nhạy cảm theo chính sách.

## 30. Phân biệt SSE với data snapshot và command APIs

Ba thành phần nên có policy riêng:

~~~text
GET /documents/doc42
    action=document.read
    -> snapshot hiện tại

GET /projects/p1/events
    action=project.events.subscribe + events.receive
    -> updates theo thời gian

POST /documents/doc42/archive
    action=document.archive
    -> thay đổi trạng thái nghiệp vụ
~~~

Nhận event `document.updated` không chứng minh client được quyền tải full document. UI có thể gọi `GET /documents/doc42` sau event, nhưng API snapshot phải **authorize lại**. Một event payload chứa đường link download không được tự tạo URL/capability rộng.

Ngược lại, một user được `document.read` không tự được nhận `security.auditStream.read` hoặc `billing.events.read`. Event streaming là một chức năng có action và risk scope riêng.

### Checklist một quyết định

~~~text
Who?   actor u17 từ authentication.
What?  events.receive(document.updated).
Which? doc42 thuộc tenant t1/project p1.
Why?   subscription sub42 và business need.
When?  session/role/ACL còn hiệu lực lúc dispatch.
How?   PEP kiểm PDP, filter fields, write SSE và audit.
~~~

## 31. Kịch bản tấn công đối với SSE authorization

**A. Client tự chọn channel t2:** User `u17` chỉ có viewer@t1/p1 nhưng gọi `GET /tenants/t2/projects/p2/events`. Nếu server đăng ký broker topic trực tiếp từ URL, user t1 có thể nhận event t2. **Khắc phục:** Resolve project/tenant tại DB, kiểm membership và permission subscribe, mỗi event vẫn cần tenant/object check.

**B. Broadcast payload restricted:** Cùng topic p1 có u17 và u18 nhưng chỉ u18 được xem doc43 restricted. Nếu publisher phát raw payload cho cả hai, u17 nhận dữ liệu trái quyền. **Khắc phục:** Per-recipient `events.receive`, kiểm classification và field projection.

**C. Stream còn mở sau revoke:** T0 subscribe PERMIT, T1 role viewer của u17 bị thu hồi, T2 broker publish doc42, T3 stream cũ vẫn nhận. **Khắc phục:** Revalidation/invalidation/revocation notifications, ngăn pending event sau revoke và định nghĩa SLA.

**D. Last-Event-ID ngoài scope:** Client subscribe t1/p1 nhưng gửi cursor của t2/p2. **Khắc phục:** Chỉ resolve cursor trong stream tenant/project đã authorize; replay recheck per-event policy.

**E. Support impersonation:** Support admin mô phỏng u18, downstream chỉ nhìn `sub=u18` rồi gửi security events. **Khắc phục:** Giữ actor thật, effective subject, mode và support scope trong PDP; không mở audit stream bằng quyền target.

**F. Đổi tài khoản browser:** Tab vẫn giữ cursor sau khi logout u17/login u19. **Khắc phục:** Bind subscription với authSessionId, invalidate khi logout, xác thực lại mỗi reconnect.

**G. Enumeration:** Event ID/response tiết lộ tenant, tên project hoặc sequence global. **Khắc phục:** Opaque scoped cursors, error chung, giới hạn replay, không dùng cursor làm authority.

**H. Reconnect storm:** User bị chặn nhưng script reconnect liên tục khiến auth service và DB quá tải. **Khắc phục:** Reject handshake, quota/rate limit, backoff và client close khi không có quyền.

## 32. Ma trận kiểm thử SSE authorization

| Ca kiểm thử | Kết quả mong đợi |
|---|---|
| Actor có session và grant p1 | Có thể subscribe p1 |
| Chưa authentication | Không mở stream |
| Có login nhưng thiếu connect/subscribe permission | DENY |
| Chỉ có tenant membership, không có project grant | DENY |
| Route t2/p2 khi actor chỉ có t1/p1 | DENY |
| Broker đưa event t2 vào stream t1 | Không gửi |
| Event doc42 internal, đúng object permission | Gửi payload đã lọc |
| Event doc43 restricted, thiếu permission | Không gửi/lộ metadata |
| Event doc45 thuộc project p3 | Không gửi qua p1 |
| Có subscribe p1 nhưng không được đọc doc42 | Không gửi doc42 event |
| Role bị revoke trong stream | Không phát event sau revoke hiệu lực |
| Session/logout/token expired | Không tiếp tục gửi |
| Document chuyển internal thành restricted | Tái kiểm trước delivery |
| Policy version v4 thành v5 | Invalidate hoặc re-evaluate |
| Broker buffer chứa event trước revoke | Không phát event trái quyền sau revoke |
| PIP/PDP timeout | Fail closed |
| Browser reconnect | Authenticate và authorize lại |
| Last-Event-ID không tồn tại | Xử lý resync/reject an toàn |
| Cursor trỏ tenant/project khác | Không cross-stream replay |
| Cursor quá dài/không hợp lệ | Reject, không SQL injection |
| User được grant hôm nay replay event cũ | Theo historical access policy |
| Đã mất quyền mà replay events đã từng xem | DENY trừ khi policy khác cho phép |
| Replay tombstone document đã xóa | Không bỏ policy guard |
| Duplicate event sau reconnect | Client dedupe, không side effect |
| CORS credentials đến origin không cho phép | Browser không đọc dữ liệu |
| Non-browser client không gửi Origin | Vẫn cần server authorization |
| Header giả actor/tenant | Không thay trusted identity |
| Event type security.audit trong project stream | Cần permission riêng |
| Payload có secret/privateNotes | Không gửi field cấm |
| Newline injection trong event ID/type | Encode/validate |
| Browser render data chứa HTML | Không XSS |
| Rất nhiều streams hoặc replay requests | Quota/rate limit |
| Slow client làm res.write bị backpressure | Bounded queue/close/reconnect |
| Proxy/CDN cache private stream | Không cross-user data leak |
| Reconnect từ node khác | Scope và replay vẫn chính xác |
| Worker publish event tenant sai | Provenance/tenant validation |
| Revoke signal bị mất | Periodic/current permission check |
| Audit write thành công nhưng client chưa nhận | Không khẳng định client đã đọc |

### Một số unit tests

~~~ts
describe("SSE receive policy", () => {
  it("không gửi event tenant khác", () => {
    expect(decideDelivery(
      actor, sub, { ...event, tenantId: "t2" }, doc, ctx
    ).effect).toBe("DENY");
  });

  it("không gửi sau revoke", () => {
    expect(decideDelivery(
      actor, { ...sub, state: "REVOKED" }, event, doc, ctx
    ).effect).toBe("DENY");
  });

  it("không gửi restricted document", () => {
    expect(decideDelivery(
      actor, sub, event,
      { ...doc, classification: "restricted" }, ctx
    ).effect).toBe("DENY");
  });

  it("không gửi khi expiry đã đến", () => {
    expect(decideDelivery(
      actor, { ...sub, expiresAtMs: ctx.nowMs },
      event, doc, ctx
    ).effect).toBe("DENY");
  });
});
~~~

Unit tests chưa chứng minh browser/server stream thực bảo mật. **Integration tests** cần mở SSE thật, publish qua broker, revoke quyền lúc connection sống, reconnect với `Last-Event-ID`, kiểm proxy/cache/worker và xác nhận **không có byte dữ liệu bị cấm được phát qua kết nối**, không chỉ HTTP status.

## 33. Bài tập thực hành

Giả sử:

~~~text
User u17:
  authenticated, member t1
  viewer project p1
  không có document.readRestricted
  không có grant project p2/p3

Subscription sub42:
  actor=u17, authSession=sess17
  tenant=t1, project=p1, state=ACTIVE
  policy=sse-v4, expires còn 10 phút

Events:
  evt101: doc42 internal@t1/p1
  evt102: doc43 restricted@t1/p1
  evt103: doc44 internal@t2/p2
  evt104: doc45 internal@t1/p3
~~~

**Câu hỏi:**

1. Có `events.connect` có tự được xem tất cả event t1 không?
2. Vì sao subscribe p1 chưa đủ quyền nhận evt102?
3. Điều kiện nào cần đạt để u17 nhận evt101?
4. Vì sao evt102 phải bị suppress hoặc lọc?
5. Vì sao evt103 bị chặn dù u17 có membership t2?
6. Vì sao evt104 bị chặn dù cùng tenant t1?
7. Sau khi grant viewer@p1 bị revoke, stream làm gì?
8. Tại sao `Last-Event-ID` không là quyền đọc lịch sử?
9. Cursor từ t2/p2 được gửi vào URL t1/p1, cần làm gì?
10. User mới có grant hôm nay có thể replay sự kiện trước grant không?
11. Native EventSource có tự đặt arbitrary Bearer header không?
12. Access token dài hạn ở URL có rủi ro gì?
13. CORS có thay server-side authorization không?
14. `SameSite` thay toàn bộ CSRF protection không?
15. User được biết “có cập nhật” nhưng không được đọc title; payload phải ra sao?
16. Sequential event ID có thể lộ điều gì?
17. `res.write` hoàn tất có chứng minh browser xử lý event chưa?
18. Browser login lại u19, reconnect với cursor u17 có được không?
19. Replay tài liệu đã xóa có thể bỏ mọi ACL check không?
20. Cùng broker topic, hai subscribers khác field scope có nên nhận raw payload giống nhau?
21. PDP/PIP unavailable có được phát event để giảm độ trễ không?
22. Slow consumer làm buffer tăng, server xử lý thế nào?
23. Event `invoice.ready` có thay authorization của API approve không?
24. Vì sao phải test bytes từ stream chứ không chỉ status 200/403?
25. Session hết hạn khi stream mở, khi event mới đến phải làm gì?
26. Nếu revoke notification mất, cần cơ chế bổ sung gì?
27. Vì sao security/audit stream có permission riêng?
28. Reconnect nhận duplicate event có nên gọi lại lệnh thanh toán không?
29. Chuyển replay sang live tránh missing events bằng cách nào?
30. Opaque cursor vẫn phải check quyền vì sao?

### Đáp án gợi ý

1. **Không**, connect/subscribe/receive là các quyền khác nhau.
2. Document restricted có permission cấp object/classification riêng.
3. Session, subscription, tenant/project, document read và field scope đều đạt.
4. Thiếu `readRestricted`; không lộ payload hoặc metadata cấm.
5. Membership tenant không đủ p2/doc44, cũng sai stream.
6. Project p3 không thuộc scope subscription p1.
7. Revalidate/invalidate, ngăn events mới và đóng theo policy/SLA.
8. Cursor là đầu vào client, không phải credential/grant.
9. Chỉ tìm cursor trong t1/p1, reject/resync an toàn.
10. Tùy historical access policy, không suy tự động từ current grant.
11. **Không**, EventSource chuẩn không cho arbitrary headers.
12. Rò qua logs, browser history, Referer, analytics, observability.
13. Không, backend phải kiểm quyền dù client non-browser.
14. Không, command APIs cần CSRF controls phù hợp.
15. Event tối giản nếu policy cho hoặc không gửi.
16. Tenant/project, existence, thứ tự/số lượng hoạt động.
17. Không, chỉ xác định write/buffer ở server.
18. Re-authenticate/re-authorize session mới, không dùng cursor cũ làm quyền.
19. Không, tombstone có policy/provenance riêng.
20. Không nếu field/object permissions khác nhau.
21. **Không**, fail closed.
22. Bounded queue, xử lý backpressure, đóng rồi reconnect/resync.
23. **Không**, action command phải có authorization riêng.
24. Vì handshake có thể PERMIT nhưng gửi nhầm event sau đó.
25. Không gửi, xử lý expiry và đóng/revalidate theo policy.
26. Periodic revalidation và per-event permission check.
27. Audit/billing/security data nhạy cảm khác project events.
28. Không, events không là command; cần dedupe trong UI/consumer.
29. Durable log hoặc high-water mark + buffered live + dedupe.
30. Opaque ID giảm enumeration, không chứng minh actor có quyền.

## 34. Checklist triển khai SSE authorization

- [ ] Tách quyền `events.connect`, `events.subscribe`, `events.receive`, `events.replay`.
- [ ] Actor/session từ authentication; không tin user/tenant query hay header tự khai.
- [ ] Membership, project grant, object ACL, ABAC/context được resolve từ PIP/DB tin cậy.
- [ ] Tenant membership không tự cấp quyền mọi event trong tenant.
- [ ] Subscription giữ actor, session, tenant, channel, allowed types, policy version và expiry.
- [ ] Handshake phải PERMIT trước khi tạo stream.
- [ ] Per-event PDP/PEP kiểm tenant, channel, object, classification, fields và deny rules.
- [ ] Payload được project theo từng recipient, không broadcast raw data nhạy cảm.
- [ ] Broker/topic và worker publisher không tự đóng vai trò authorization authority.
- [ ] Event audit/billing/security yêu cầu permissions riêng.
- [ ] Native EventSource cookie/bearer transport được thiết kế phù hợp, không có long-lived token trên URL.
- [ ] CORS/Origin/cookie SameSite/CSRF được cấu hình, không thay authz phía server.
- [ ] Cross-origin credentials chỉ với allowlisted origins, không wildcard.
- [ ] SSE stream tránh cache/CDN cá nhân hóa bị dùng chung.
- [ ] `Last-Event-ID` parse/validate/ràng buộc đúng tenant/project; replay theo retention và per-event permission.
- [ ] Có historical access semantics rõ, không coi opaque/signed cursor là quyền.
- [ ] Reconnect authenticate/authorize lại và không fail-open.
- [ ] Logout, revoke role, ACL/classification change, expiry/policy change chặn future events.
- [ ] Queued/buffered events chưa gửi phải tôn trọng revoke.
- [ ] PIP/PDP lỗi thì suppress/close, không phát raw event.
- [ ] Bounded queue, backpressure, connection quotas, replay limits và reconnect rate limit.
- [ ] Encode SSE id/event/data chống protocol injection, render frontend chống XSS.
- [ ] Multi-node/broker/proxy giữ actor/tenant scope và ordering/replay.
- [ ] Audit subscribe/receive/replay/suppress/disconnect, không ghi raw token/payload bí mật.
- [ ] Không coi transport write thành công là bằng chứng browser đã đọc.
- [ ] Kiểm thử live revoke, cross-tenant, restricted object, replay sai stream và session expiry.
- [ ] Integration tests đọc SSE bytes thật qua broker/cache/proxy, không chỉ mock PDP.
- [ ] API snapshot/download/command vẫn có authorization riêng dù UI được thông báo qua SSE.

**Điểm ghi nhớ:** **Một kết nối SSE đã được phép không phải quyền nhận mọi event trong tương lai.** Server phải kiểm quyền **khi mở kết nối, subscribe, gửi từng event và replay**, theo **subject – action – resource – context**. Tenant, ACL, session hoặc policy thay đổi phải chặn payload trái quyền trước khi gửi; cursor, reconnect, broker, cache và audit cũng phải giữ nguyên ranh giới này.


