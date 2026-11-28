# WebSocket authorization

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Giải thích **WebSocket authorization** khác gì so với HTTP request thông thường, đặc biệt giữa **xác thực lúc handshake** và **cấp quyền cho từng message, subscription, resource và sự kiện gửi ra**.
2. Phân biệt **authentication** (socket gắn với actor nào), **authorization** (actor được thực hiện action nào trên đối tượng/tenant nào) và **Origin validation** (giảm rủi ro Cross-Site WebSocket Hijacking).
3. Thiết kế kiểm soát **subject – action – resource – context**, kết hợp RBAC, ABAC, owner/ACL, field-level và tenant isolation ở server, không tin room/channel ID, user ID hay role client tự khai.
4. Xử lý **quyền thay đổi khi kết nối còn mở**: hết hạn session, revoke membership/ACL, chuyển tenant, unsubscribe/close, reconnect, worker và nhiều instance fan-out.
5. Áp dụng PEP/PDP TypeScript, transaction và event delivery an toàn, phân tích BOLA/IDOR, BFLA, CSWSH, data leakage qua broadcast/presence và tạo ma trận kiểm thử.

## 1. WebSocket authorization là gì?

WebSocket là một giao thức cho phép client và server trao đổi message **hai chiều** trên kết nối tồn tại lâu, thường bắt đầu bằng **HTTP Upgrade** rồi chuyển sang WebSocket frames. Ứng dụng chat, cộng tác tài liệu, thông báo, bảng điều khiển realtime và presence thường dùng WebSocket.

Ví dụ nền tảng cộng tác tài liệu đa tenant:

```text
Tenant North:
  D42: owner=Lan, viewers=[Bình], editors=[Lan]
  D43: owner=Minh, viewers=[], editors=[Minh]

Tenant South:
  D99: owner=Hòa, viewers=[Hòa], editors=[Hòa]

Socket của Bình (viewer@North) gửi:
  {"type":"document.subscribe","tenantId":"North","documentId":"D42"}
  -> có thể nhận thay đổi của D42 theo quyền đọc

Cùng socket gửi:
  {"type":"document.subscribe","tenantId":"North","documentId":"D43"}
  -> DENY nếu không có quyền D43

Socket gửi:
  {"type":"document.comment.create","tenantId":"North",
   "documentId":"D42","text":"Chỉnh nội dung"}
  -> DENY nếu Bình chỉ có quyền xem, không có quyền bình luận
```

Đã xác thực socket **không có nghĩa mọi message trên socket được phép**. Một socket có thể được quyền đọc D42 nhưng không đọc D43, được nhận notification nhưng không gửi comment, hoặc chỉ có quyền trong North chứ không phải South.

**Hai lớp kiểm soát phải có đồng thời:**

- **Connection-level:** cho phép thiết lập và duy trì kết nối cho một principal được xác thực, đúng origin/session/audience và còn hiệu lực.
- **Operation-level:** với **mỗi message**, kiểm action, resource ID, tenant, trạng thái đối tượng, role/ACL hiện hành; với **mỗi outbound event**, bảo vệ danh sách người nhận và fields được phát.

## 2. WebSocket không tự thừa kế mọi kiểm tra HTTP

HTTP truyền thống có thể đi qua middleware trên **từng request**. Với WebSocket, middleware HTTP thường chỉ chạy **lúc Upgrade**; các message sau đó được nhận bởi callback như `on("message",...)`.

| Bước | HTTP API | WebSocket API |
| --- | --- | --- |
| Kết nối/đăng nhập | Token/cookie theo request | Xác minh khi handshake và đánh giá lại trong vòng đời socket |
| Chọn operation | HTTP method + route | `type`/event name từ message, phải map thành action do server định nghĩa |
| Chọn tài nguyên | Path/query/body ID | Message payload, subscription ID, channel/room; đều là selector không đáng tin |
| Kiểm quyền | Middleware/service PEP mỗi request | **Message-level PEP** và kiểm soát subscribe/publish/delivery |
| Quyền thay đổi | Request sau có thể lấy permission mới | Socket cũ có thể tiếp tục sống lâu sau revoke nếu không revalidate |
| Trả dữ liệu | Response của request | **Push** đến nhiều socket, cần authorize **từng recipient** |
| Lỗi | HTTP 401/403/404 | HTTP lỗi trước upgrade; sau upgrade dùng protocol error/close có kiểm soát |

**Lỗi thường gặp:** “Gateway đã check JWT lúc mở socket, nên mọi `join-room`, `send-message` và `broadcast` tiếp theo đều an toàn”. Sai: message có thể nhắm vào tài nguyên khác; permission hoặc session có thể bị thu hồi giữa hai sự kiện.

## 3. Handshake và các ranh giới tin cậy

Trình duyệt thường tạo kết nối:

```js
// Browser WebSocket API: không cung cấp cơ chế đặt mọi custom header.
const socket = new WebSocket("wss://app.example.test/realtime");
socket.onopen = () => {
  socket.send(JSON.stringify({
    type: "document.subscribe",
    tenantId: "North",
    documentId: "D42",
  }));
};
```

Với WebSocket cổ điển, trình duyệt bắt đầu bằng một HTTP request có các header Upgrade/Connection và **Origin**. Nếu server chấp nhận, kết nối chuyển trạng thái sang WebSocket.

```text
Browser
  |
  | HTTPS/WSS TLS + HTTP Upgrade
  | Origin: https://app.example.test
  | Cookie: <secure-session-cookie nếu browser gửi được>
  v
Gateway / WebSocket endpoint
  | 1. Xác minh TLS, Host/trusted proxy, Origin allowlist
  | 2. Xác minh session / one-time ticket / token phù hợp
  | 3. Tạo ConnectionContext server-side
  v
WebSocket message loop
  | 4. Validate schema + size + rate limit
  | 5. Map message.type -> action
  | 6. Load tenant, membership, object facts
  | 7. PDP và PEP đối với subscribe/publish
  v
Authorized data / events
```

**Không tin các trường `userId`, `role`, `isAdmin`, `tenantId`, `ownerId` trong message như bằng chứng quyền.** Actor lấy từ session/token đã verify; tenant/document ID là đối tượng client *muốn* sử dụng, phải xác minh scope bằng PIP/DB.

### WSS là cần thiết nhưng chưa đủ

`wss://` bảo vệ truyền tải bằng TLS, chống nghe lén/chỉnh sửa trên đường truyền. Nó **không** thay xác thực session, kiểm origin, membership hoặc object ACL. Không gửi bearer token trong URL query, vì URL dễ xuất hiện trong server/proxy logs, analytics, crash reports và telemetry.

## 4. Cross-Site WebSocket Hijacking (CSWSH)

**CSWSH** là tình huống một trang khác origin có thể mở WebSocket đến ứng dụng, **browser tự gửi cookie xác thực phù hợp**, còn server không kiểm tra nguồn tạo kết nối. Trang tấn công có thể đọc các push event hoặc gửi message nhân danh người dùng đang đăng nhập.

Ví dụ:

```text
1. Lan đã đăng nhập app.example.test (cookie session còn hoạt động).
2. Lan mở trang malicious.example.
3. Trang ấy gọi new WebSocket("wss://app.example.test/realtime").
4. Nếu browser gửi cookie cho endpoint và server không kiểm Origin,
   socket có thể được xác thực như Lan.
5. Nếu server còn bỏ quyền ở message/subscription,
   attacker có thể nhận dữ liệu private hoặc gửi thao tác.
```

**Giảm thiểu theo nhiều lớp:**

1. Chỉ chấp nhận **Origin từ allowlist cụ thể** khi browser dùng cookie/session auth; so sánh **scheme, host và port** sau xử lý chuẩn hóa an toàn, không dùng `endsWith("example.com")` hoặc wildcard tùy tiện.
2. Dùng cookie `Secure`, `HttpOnly`, `SameSite` phù hợp với mô hình same-site/cross-site và chính sách CSRF. **SameSite không thay thế kiểm Origin**; “same-site” khác “same-origin”.
3. Ràng buộc kết nối với session thật, CSRF/one-time ticket nếu cần, và không tự cho phép chỉ vì có cookie.
4. **Authorize message và subscription** sau handshake; origin hợp lệ cũng không tự trao quyền tenant/object.
5. Kiểm soát việc proxy/gateway ghi đè/xóa header không đáng tin, bảo vệ đường kết nối trực tiếp.

**Origin header không phải authentication.** Client không phải trình duyệt có thể gửi Origin giả. Một request Origin hợp lệ từ script/curl không chứng minh caller là Lan. Origin validation nhằm chống trình duyệt bị lạm dụng bằng cookie; identity vẫn đến từ token/session đã xác minh.

### CORS không phải giải pháp thay thế

WebSocket handshake không sử dụng cơ chế preflight CORS truyền thống của `fetch`/XHR để bảo vệ access theo cùng cách. Cấu hình `Access-Control-Allow-Origin` cho HTTP API **không tự áp quyền** cho WebSocket endpoint. Cần kiểm Origin tại WebSocket handshake và quản lý cookie/CSRF tùy phương án xác thực.

## 5. Những cách xác thực WebSocket trong browser

| Phương án | Cách dùng | Điều cần bảo vệ |
| --- | --- | --- |
| **Secure HttpOnly session cookie** | Browser gửi cookie khi đúng điều kiện | Origin allowlist, SameSite/CSRF, session expiry/revoke, server-side per-message authorization |
| **Short-lived one-time WebSocket ticket** | Client xin ticket qua HTTPS đã xác thực, sử dụng lúc upgrade | Token single-use, TTL rất ngắn, bind actor/session/audience/origin, không log ticket |
| **Auth-first message sau upgrade** | Socket ở trạng thái `pending`, client gửi proof ngay | Không gửi data/subscribe trước auth, timeout ngắn, giới hạn kích thước/rate, chống reauth privilege switch |
| **Bearer token ở header** | Thuận tiện cho non-browser clients | Browser WebSocket API phổ thông không cho tự đặt header Authorization tùy ý; verifier phải đúng profile |
| **Token ở subprotocol** | Một số hệ thống mã hóa proof qua `Sec-WebSocket-Protocol` | Dễ rò/log/echo và trộn semantics subprotocol; phải thiết kế an toàn nếu chọn, không dùng như mặc định |
| **Token trong query string** | Dễ triển khai nhưng dễ lộ | Nên **tránh bearer token dài hạn** trong URL; với ticket ngắn hạn cũng phải chống log/replay |

**Một phương án mẫu trong bài:** Web app same-origin dùng **Secure HttpOnly session cookie**; server kiểm Origin chính xác, xác minh cookie và gắn actor vào `ConnectionContext` tại handshake. Không cần client gửi `userId` trong message. Nếu kiến trúc cross-origin hoặc cần step-up, có thể thêm short-lived one-time ticket có scope rõ, nhưng **ticket không thay per-message PEP**.

Nếu ứng dụng dùng `auth-first message`, socket chỉ được phép nhận event `auth` trước khi xác thực; các message khác phải bị từ chối, pending connection có timeout, rate limit và tuyệt đối **không gửi room broadcast** khi chưa thành authenticated.

## 6. Xác thực lúc mở socket khác trạng thái quyền về sau

Một WebSocket có thể giữ mở nhiều phút hoặc nhiều giờ. Trong thời gian đó:

- Session của Lan hết hạn hoặc Lan đăng xuất.
- Membership Bình ở North bị gỡ, role bị hạ hoặc ACL D42 bị revoke.
- Tenant North bị suspended.
- D42 chuyển owner, thay classification hoặc bị archived.
- Ticket hỗ trợ hết hạn; service/workload identity bị vô hiệu.
- Session security epoch thay đổi do khóa account hoặc incident.

**Không giữ một cờ `isAuthorized=true` bất biến sau handshake.** Khi message đến, phải revalidate theo hợp đồng độ mới; khi dữ liệu được push đến socket, phải có kiểm tra authorization phía người nhận hoặc cơ chế **subscription invalidation có bảo đảm rõ ràng**. Nếu chính sách cần revoke tức thời, token TTL hoặc cache 10 phút không đủ.

### Token/session renewal trong khi socket đang mở

Với **cookie-based session**, một request HTTP làm mới cookie **không tự cập nhật** `ConnectionContext` của WebSocket đã mở. Nếu session bị đổi actor, epoch hoặc tenant, không được âm thầm gắn identity mới vào socket cũ. Cách đơn giản là **đóng và kết nối lại**, rồi xác thực từ đầu và subscribe lại những tài nguyên còn được phép.

Nếu sản phẩm chọn **reauthentication trên socket** bằng một message đặc biệt, cần state machine riêng: xác minh proof mới từ IdP/AS, audience và anti-replay; chặn mọi subscription/push khi đang reauth; không cho một user thay `actorId`/`tenantId`/`sessionId` tùy ý; reset hoặc reauthorize toàn bộ subscription trước khi hoạt động tiếp. Token refresh **không kéo dài quyền** vượt thời hạn session/grant gốc. Đối với dữ liệu nhạy cảm, reconnect với handshaking mới thường dễ kiểm chứng hơn việc đổi identity ngay trên cùng kết nối.

### Định nghĩa ba phạm vi thời gian

```text
connectionLifetime
  = <= hạn session xác thực / credential / policy

subscriptionLifetime
  = <= connectionLifetime
    AND membership/object/ACL còn hợp lệ

messagePermission
  = PERMIT tại điểm xử lý action với facts còn hiệu lực
```

Đây là mô hình tư duy, không thay thế các điều kiện boolean, expiry, security epoch và revalidation. Một socket còn mở về mặt TCP/WebSocket **không có nghĩa có quyền tiếp tục nhận sự kiện**.

## 7. Action phải được định nghĩa theo nghiệp vụ WebSocket

Một số action minh họa:

| Message/event | Server action | Điều kiện cần |
| --- | --- | --- |
| `document.subscribe` | `document:subscribe` | Scope tenant và quyền **đọc** đúng document |
| `document.unsubscribe` | `document:unsubscribe` | Chỉ bỏ subscription thuộc socket hiện tại |
| `document.comment.create` | `document:comment:create` | Scope tenant, role editor, owner/editor ACL và status |
| `document.presence.subscribe` | `document:presence:read` | Quyền xem presence, có thể hẹp hơn đọc tài liệu |
| `document.typing` | `document:typing:send` | Quyền tương tác/presence theo policy, rate limit |
| `admin.broadcast` | `tenant:announcement:send` | Permission admin riêng, không suy từ `document:subscribe` |
| `document.owner.transfer` | `document:owner:transfer` | Workflow đặc biệt; không qua comment/update |

**Subscription không đồng nghĩa quyền ghi.** Bình có thể đọc D42 qua ACL, nhưng vẫn không được gửi comment hoặc sửa nội dung nếu chỉ là viewer. Ngược lại, một service có quyền phát message kỹ thuật lên bus không được quyết định thay cho actor bằng cách bỏ PEP.

**Không để client tạo tên action tùy ý** (ví dụ `{"action":"document:read"}`) rồi ánh xạ vào hàm quản trị mạnh. Server parse `type` từ **enum có allowlist**, gán duy nhất action tương ứng và từ chối loại chưa biết.

## 8. Tenant, document và room/channel ID là selector, không phải quyền

Thư viện Socket.IO thường có khái niệm **room**; WebSocket thuần không chuẩn hóa room, nhưng ứng dụng thường duy trì một map kết nối ↔ subscription hoặc channel trong Redis/pubsub.

```text
Không an toàn:
  client.joinRoom("tenant:South:document:D99")
  server.rooms.join(clientProvidedRoom)

An toàn hơn:
  actor = identityFromVerifiedSession(socket)
  document = loadDocument(id="D42", tenant="North")
  authorize(actor, "document:subscribe", document, context)
  if PERMIT:
      server joins an internally constructed channel for D42@North
```

Nếu hệ thống có các document ID trùng nhau giữa tenant, key room chỉ chứa `documentId` có thể trộn dữ liệu. Nên sử dụng namespace nội bộ không mơ hồ gồm **tenant + resource type + resource ID**, không nhận tên room từ client như một quyền đã được chấp thuận.

**Quan trọng:** Server tạo room key sau `PERMIT` mới giải quyết **việc gia nhập**; nếu quyền bị thu hồi, socket có thể còn ở room và nhận fan-out. Phải có chính sách invalidate/kiểm quyền khi phát event.

### Kiểm soát cross-tenant và quyền đối tượng

| Cố gắng | Kết quả theo policy ví dụ |
| --- | --- |
| Bình viewer North subscribe D42 được share | Có thể `PERMIT` |
| Bình viewer North subscribe D43 private | `DENY`, dù cùng tenant |
| Bình subscribe D99 tại South | `DENY` nếu không có membership/quyền South |
| Bình biết tên room từ message của Lan | Không tự vào được room |
| Client đổi `tenantId` từ North sang South trong payload | Không mượn role/ACL North |
| Socket thuộc một tenant nhưng gắn room không có scope | Thiết kế sai, có nguy cơ cross-tenant leakage |

## 9. Luồng an toàn: handshake, subscribe, publish và delivery

```mermaid
sequenceDiagram
    actor B as Bình / Browser
    participant WS as WebSocket PEP
    participant ID as Session + PIP
    participant PDP as PDP
    participant DB as Document DB
    participant BUS as Event bus / fan-out
    B->>WS: WSS Upgrade + Origin + cookie
    WS->>ID: Verify Origin + authenticated session
    ID-->>WS: Actor Bình + session expiry/epoch
    WS-->>B: 101 Switching Protocols
    B->>WS: subscribe North/D42
    WS->>DB: Load D42@North + Bình membership
    WS->>PDP: document:subscribe(Bình,D42,North)
    PDP-->>WS: PERMIT nếu reader/owner/editor
    WS->>WS: Lưu subscription server-side
    B->>WS: comment.create North/D42
    WS->>PDP: document:comment:create(Bình,D42)
    PDP-->>WS: DENY nếu viewer
    WS-->>B: error: forbidden; không ghi DB
    BUS->>WS: D42 changed (event từ backend)
    WS->>PDP: Revalidate recipient Bình + subscription
    PDP-->>WS: PERMIT/DENY
    WS-->>B: Chỉ push projection được phép nếu PERMIT
```

**Không chỉ kiểm lúc subscribe:** Quyền có thể mất giữa subscribe và bus delivery; một mô hình push an toàn cần **đánh giá recipient tại lúc phát** hoặc có cơ chế invalidation mạnh với contract độ mới được kiểm thử.

## 10. PEP/PDP/PIP/PAP trong WebSocket

| Vai trò | Ví dụ trong hệ thống realtime |
| --- | --- |
| **PEP handshake** | Chặn Upgrade nếu session/cookie/token hoặc Origin không hợp lệ |
| **PEP message** | Chặn `subscribe`, `comment`, `admin.broadcast` trước tác vụ |
| **PEP outbound** | Chỉ phát event tới socket có quyền còn hiệu lực |
| **PDP** | Quyết định theo actor/action/document/tenant/context, deny by default |
| **PIP** | Membership, role, ACL, owner, session epoch, tenant status, resource state |
| **PAP** | Định nghĩa policy version, role→permission, allowlist action, revoke/consistency policy |

**Tách authentication với quyết định quyền:** `authenticatedSocket.actorId` là dữ kiện nhận dạng, còn `PDP(tenant, action, document)` mới có thể `PERMIT`. PEP phải cưỡng chế kết quả, không chỉ log quyết định rồi cho xử lý.

## 11. Mô hình dữ kiện TypeScript cho realtime

Ví dụ tiếp theo tập trung vào hai hành động:

- `document:subscribe`: đọc các sự kiện realtime của một document khi actor có owner/reader/editor ACL.
- `document:comment:create`: tạo comment khi actor có role `editor` ở tenant và đồng thời là owner hoặc nằm trong editor ACL.

Đây là **policy minh họa**; một sản phẩm khác có thể cho viewer bình luận hoặc có workflow riêng cho restricted document. Điều bắt buộc là policy **tường minh và kiểm thử được**.

### 11.1. Types và facts đã xác minh

```ts
type Effect = "PERMIT" | "DENY";
type Action = "document:subscribe" | "document:comment:create";
type TenantRole = "viewer" | "editor";

type VerifiedActor = {
  id: string;
  accountActive: boolean;
};
type AuthSession = {
  id: string;
  actorId: string;
  active: boolean;
  expiresAtMs: number;
  securityEpoch: number;
};
type ConnectionContext = {
  connectionId: string;      // Sinh tại server, không từ client.
  verifiedActorId: string;   // Từ session verifier lúc handshake.
  sessionId: string;
  sessionEpoch: number;
  tenantId: string;          // Route chọn, đã kiểm membership lúc bắt đầu.
  audience: "document-realtime";
  origin: string;            // Đã kiểm với allowlist lúc Upgrade.
  startedAtMs: number;
};
type Membership = {
  subjectId: string;
  tenantId: string;
  role: TenantRole;
  active: boolean;
  expiresAtMs: number;
  version: number;
};
type Tenant = {
  id: string;
  status: "active" | "suspended";
};
type DocumentResource = {
  id: string;
  tenantId: string;
  ownerId: string;
  readerIds: readonly string[];
  editorIds: readonly string[];
  status: "active" | "archived";
  classification: "standard" | "restricted";
  version: number;
};
type TrustedOperation = {
  action: Action;            // Server gán từ type đã parse.
  tenantId: string;          // Đã parse; check với conn.tenantId.
  documentId: string;
  nowMs: number;             // Clock server tin cậy.
};
type AuthorizationFacts = {
  connection: ConnectionContext | null;
  session: AuthSession | null;
  actor: VerifiedActor | null;
  membership: Membership | null;
  tenant: Tenant | null;
  document: DocumentResource | null;
  operation: TrustedOperation | null;
};
type Decision = {
  effect: Effect;
  reason: string;
  policyVersion: string;
};

const POLICY_VERSION = "websocket-document-access-v1";

function decide(effect: Effect, reason: string): Decision {
  return { effect, reason, policyVersion: POLICY_VERSION };
}
function validTime(n: unknown): n is number {
  return typeof n === "number" && Number.isSafeInteger(n) && n >= 0;
}
function validId(n: unknown): n is string {
  return typeof n === "string" && n.length > 0 && n.length <= 128;
}
function validActorList(ids: unknown): ids is readonly string[] {
  return Array.isArray(ids) && ids.length <= 10_000 &&
    ids.every(validId);
}
```

**Các type không tự xác minh runtime data.** `AuthSession` và actor phải đến từ identity/session store có thẩm quyền; `Membership` từ PIP; `DocumentResource` từ DB; `ConnectionContext` do server tạo. Trên đường Internet không cho client tự gửi một object giống các type này.

### 11.2. Không gán quyền global cho một connection

Connection bind **một tenant** để thu hẹp trách nhiệm. Muốn chuyển tenant, client có thể phải mở kết nối mới qua route cho tenant mới, rồi được kiểm membership theo tenant ấy. Nếu sản phẩm cho một socket dùng nhiều tenant, mọi subscription/message vẫn cần đánh giá **scope từng tenant**, không dựa vào một role global `isAdmin`.

Trong code dưới đây, chỉ những event thuộc đúng `connection.tenantId` được xét. `origin` đã kiểm lúc handshake là **defense in depth** cho cookie-based browser access, không phải token danh tính.

## 12. PDP TypeScript: mỗi operation phải được phân quyền

```ts
function authorizeDocumentRealtime(f: AuthorizationFacts): Decision {
  const {
    connection: conn, session, actor,
    membership: m, tenant, document: doc, operation: op,
  } = f;

  if (!op ||
      (op.action !== "document:subscribe" &&
       op.action !== "document:comment:create") ||
      !validId(op.tenantId) || !validId(op.documentId) ||
      !validTime(op.nowMs)) {
    return decide("DENY", "INVALID_ACTION_OR_CONTEXT");
  }
  if (!conn || !validId(conn.connectionId) ||
      !validId(conn.verifiedActorId) ||
      !validId(conn.sessionId) ||
      conn.tenantId !== op.tenantId ||
      conn.audience !== "document-realtime" ||
      !validTime(conn.sessionEpoch) ||
      !validTime(conn.startedAtMs) ||
      conn.startedAtMs > op.nowMs) {
    return decide("DENY", "CONNECTION_SCOPE_INVALID");
  }
  if (!session || session.active !== true ||
      session.id !== conn.sessionId ||
      session.actorId !== conn.verifiedActorId ||
      session.securityEpoch !== conn.sessionEpoch ||
      !validTime(session.securityEpoch) ||
      !validTime(session.expiresAtMs) ||
      session.expiresAtMs <= op.nowMs) {
    return decide("DENY", "SESSION_REVOKED_OR_EXPIRED");
  }
  if (!actor || actor.accountActive !== true ||
      actor.id !== conn.verifiedActorId) {
    return decide("DENY", "ACTOR_INVALID");
  }
  if (!tenant || tenant.id !== op.tenantId ||
      tenant.status !== "active") {
    return decide("DENY", "TENANT_NOT_ACTIVE");
  }
  if (!m || m.active !== true ||
      m.subjectId !== actor.id ||
      m.tenantId !== tenant.id ||
      (m.role !== "viewer" && m.role !== "editor") ||
      !validTime(m.expiresAtMs) ||
      m.expiresAtMs <= op.nowMs ||
      !validTime(m.version)) {
    return decide("DENY", "TENANT_MEMBERSHIP_INVALID");
  }
  if (!doc || doc.id !== op.documentId ||
      doc.tenantId !== tenant.id ||
      !validId(doc.ownerId) ||
      doc.status !== "active" ||
      doc.classification !== "standard" ||
      !validTime(doc.version) ||
      !validActorList(doc.readerIds) ||
      !validActorList(doc.editorIds)) {
    return decide("DENY", "DOCUMENT_NOT_ACCESSIBLE");
  }

  const isOwner = doc.ownerId === actor.id;
  const isReader = doc.readerIds.includes(actor.id);
  const isEditor = doc.editorIds.includes(actor.id);

  if (op.action === "document:subscribe" &&
      (isOwner || isReader || isEditor)) {
    return decide("PERMIT", "DOCUMENT_SUBSCRIBE_ALLOWED");
  }
  if (op.action === "document:comment:create" &&
      m.role === "editor" && (isOwner || isEditor)) {
    return decide("PERMIT", "DOCUMENT_COMMENT_ALLOWED");
  }
  return decide("DENY", "OBJECT_ACTION_NOT_GRANTED");
}
```

### Đọc kết quả PDP cho đúng

| Trường hợp | Kết quả |
| --- | --- |
| Bình có reader ACL D42, viewer@North, session active | `document:subscribe` có thể `PERMIT` |
| Bình chỉ viewer@North và reader D42, gửi comment | `DENY` |
| Lan editor@North, owner D42, gửi comment | Có thể `PERMIT` |
| Bình biết D43 nhưng không có ACL | `DENY` dù cùng tenant |
| Hòa editor@South, nhắm D42@North | `DENY` |
| Session bị revoke dù ACL D42 vẫn đúng | `DENY` |
| D42 bị archived/restricted | `DENY` theo policy demo |
| PIP/DB trả null hoặc lỗi | Không tạo `PERMIT` |

**Giới hạn của ví dụ:** PDP không làm network I/O, không quản lý socket, không tự ghi DB và không tự verify session cookie. Nó chỉ ra quyết định từ **facts đáng tin**. Một response `PERMIT` không đủ để đảm bảo quyền không bị thay đổi sau thời điểm kiểm tra; PEP cần consistency/revalidation tại lúc subscription, commit và send.

## 13. Handshake PEP: kiểm Origin, xác thực actor và giới hạn kết nối

Một endpoint `wss://app.example.test/tenants/North/realtime` sử dụng session cookie như phương án minh họa. Browser API tự gửi cookie khi chính sách cookie cho phép. Origin phải trùng origin được cấu hình, không nhận wildcard.

```ts
// PSEUDOCODE kiểu Node HTTP Upgrade + ws.
// Không phải chương trình chạy độc lập: helper và socket server chưa khai báo.
const ALLOWED_BROWSER_ORIGINS = new Set([
  "https://app.example.test",
]);

function isAllowedBrowserOrigin(originHeader: unknown): boolean {
  if (typeof originHeader !== "string" ||
      originHeader.length > 256) return false;
  try {
    const parsed = new URL(originHeader);
    if (parsed.username || parsed.password ||
        parsed.pathname !== "/" || parsed.search || parsed.hash) {
      return false;
    }
    // So sánh origin chuẩn hóa gồm scheme/host/port, không suffix match.
    return ALLOWED_BROWSER_ORIGINS.has(parsed.origin);
  } catch {
    return false;
  }
}

async function onHttpUpgrade(req, networkSocket, head) {
  // Helper bao gồm TLS/trusted-proxy/Host policy và rate limits.
  const path = parseRealtimeUpgradeRouteStrict(req.url);
  const originHeader = req.headers.origin;
  if (!path.ok ||
      typeof originHeader !== "string" ||
      !isAllowedBrowserOrigin(originHeader) ||
      !isTrustedUpgradeTransportAndHost(req) ||
      !allowNewConnectionFromNetwork(req)) {
    rejectUpgradeSafely(networkSocket, 403);
    return;
  }

  let verified;
  try {
    // Bắt buộc kiểm session cookie: signature/session store/expiry.
    // Cookie không phải permission trên tài liệu cụ thể.
    verified = await verifySecureSessionCookie(req.headers.cookie);
  } catch {
    rejectUpgradeSafely(networkSocket, 503);
    return;
  }
  if (!verified) {
    rejectUpgradeSafely(networkSocket, 401);
    return;
  }

  const tenantId = path.value.tenantId;
  let isMember = false;
  try {
    isMember = await hasActiveTenantMembership({
      actorId: verified.subjectId, tenantId,
      nowMs: trustedServerNowMs(),
    });
  } catch {
    rejectUpgradeSafely(networkSocket, 503);
    return;
  }
  if (!isMember) {
    rejectUpgradeSafely(networkSocket, 403);
    return;
  }

  // Bắt buộc chặn handshake chưa xác minh; không join room tự động.
  // Helper phải limit max sockets / principal, idle/ping, message size.
  const conn: ConnectionContext = {
    connectionId: newServerConnectionId(),
    verifiedActorId: verified.subjectId,
    sessionId: verified.sessionId,
    sessionEpoch: verified.securityEpoch,
    tenantId,
    audience: "document-realtime",
    origin: originHeader,
    startedAtMs: trustedServerNowMs(),
  };
  acceptUpgradeAndBindContext(req, networkSocket, head, conn);
}
```

**Lưu ý thực thi:** `URL` trong mã là một API chuẩn của runtime Node/browser, nhưng `parseRealtimeUpgradeRouteStrict` phải kiểm đúng path được hỗ trợ, không nhận arbitrary URL/query. Một proxy cần xác thực nguồn `X-Forwarded-*`; không tin header forwarded từ Internet để suy scheme/host. Với TLS termination ở gateway, backend phải biết **kênh proxy tin cậy** chứ không chỉ nhìn `req.socket.encrypted`.

**An toàn khi có độ trễ:** Bước verify session và membership có thể mất thời gian. Cần giới hạn **số pending upgrade, timeout, payload/header size**, ngắt socket khi client disconnect hoặc verification lỗi. Nếu quyền bị thu hồi ngay lúc Upgrade, contract phải xác định epoch/revalidation trước khi accept hoặc message đầu tiên; một snapshot cũ không tự bảo đảm revoke tức thời.

**Không tự động join “tenant room”** cho toàn bộ sự kiện nhạy cảm chỉ vì actor là member. Việc join từng resource/subscription còn cần object-level PDP.

## 14. Message parser: không để người dùng tự quyết định action

Thiết kế một protocol nhỏ, rõ ràng:

```ts
type ClientRealtimeMessage =
  | {
      type: "document.subscribe";
      requestId: string;
      tenantId: string;
      documentId: string;
    }
  | {
      type: "document.unsubscribe";
      requestId: string;
      tenantId: string;
      documentId: string;
    }
  | {
      type: "document.comment.create";
      requestId: string;
      tenantId: string;
      documentId: string;
      text: string;
      clientMessageId: string;
    };

// PSEUDOCODE: strict parser kiểm decoded UTF-8/JSON và từng field.
function parseRealtimeMessageStrict(
  raw: unknown
): { ok: true; value: ClientRealtimeMessage } |
   { ok: false; reason: string } {
  // 1. Chỉ chấp nhận text WebSocket frame kích thước <= 16 KiB.
  // 2. JSON object, không null/array, không duplicate keys.
  // 3. type phải là một trong 3 literal types đã định nghĩa.
  // 4. requestId/tenantId/documentId có format + length rõ ràng.
  // 5. Với comment: text <= 2000 ký tự, clientMessageId hợp lệ.
  // 6. Reject unknown fields như actorId, role, ownerId, isAdmin,
  //    channelName, recipients, action, eventType, tenantOverride.
  // 7. Nếu parser/decoder lỗi: trả {ok:false}, không side effect.
  return trustedRealtimeSchemaParser.parse(raw);
}
```

**Parser kiểu TypeScript không phải validator runtime.** Cần schema validation thực sự (và giới hạn message size ngay ở WebSocket library/proxy) để chống memory/CPU abuse trước khi parse JSON. Nếu JSON parser framework xử lý duplicate keys theo last-wins, cần quyết định rõ reject tại parsing layer hoặc đảm bảo canonical contract, tránh field confusion.

Với `type="document.comment.create"`, server tự chọn `action="document:comment:create"`. Nếu client gửi `{"type":"document.subscribe","action":"document:owner:transfer"}` phải reject field trái phép, không tự ưu tiên hành động trong body.

## 15. Message PEP: lấy facts theo đúng socket, tenant và document

```ts
// PSEUDOCODE: tên helper là hợp đồng cần implement.
async function authorizeRealtimeOperation(
  conn: ConnectionContext,
  action: Action,
  tenantId: string,
  documentId: string
): Promise<{
  decision: Decision;
  facts: AuthorizationFacts;
}> {
  if (tenantId !== conn.tenantId) {
    throw new AuthorizationDenied("TENANT_SWITCH_ON_SOCKET_DENIED");
  }
  // Dùng nguồn tin cậy, không nạp session/membership từ message body.
  const [session, actor, membership, tenant, document] =
    await Promise.all([
      sessionStore.getById(conn.sessionId),
      identityStore.getUser(conn.verifiedActorId),
      membershipStore.get({
        actorId: conn.verifiedActorId, tenantId,
      }),
      tenantStore.getById(tenantId),
      documentStore.get({ id: documentId, tenantId }),
    ]);
  const facts: AuthorizationFacts = {
    connection: conn, session, actor, membership, tenant, document,
    operation: {
      action, tenantId, documentId,
      nowMs: trustedServerNowMs(),
    },
  };
  return {
    facts,
    decision: authorizeDocumentRealtime(facts),
  };
}
```

**Promise.all không làm các nguồn dữ kiện nhất quán nguyên tử.** Nếu membership hoặc ACL được thu hồi trong lúc đọc song song, kết quả là snapshot ở những thời điểm khác nhau. Với action nhạy cảm hoặc yêu cầu revoke tức thời, cần **kiểm tra lại/epoch/CAS tại điểm ghi hoặc trước khi gửi dữ liệu**.

### Phân biệt lỗi

- **PDP `DENY`:** không tạo subscription/comment; có thể trả event lỗi chung `FORBIDDEN` và audit lý do bên trong.
- **PIP/DB timeout:** không `PERMIT`, trả lỗi dịch vụ an toàn hoặc đóng socket tùy policy.
- **Message sai schema:** không gọi PIP/PDP cho một action do client tùy ý dựng; trả `INVALID_MESSAGE` hoặc đóng kết nối nếu lạm dụng.
- **Session expired/revoked:** từ chối và nên chủ động đóng socket sau cleanup; một TCP connection tồn tại không cấp quyền.

## 16. Subscribe và unsubscribe: quản lý danh sách người nhận phía server

```ts
// Các API socket/subscriptionStore là pseudocode.
async function subscribeDocument(socket, conn, message) {
  let authz;
  try {
    authz = await authorizeRealtimeOperation(
      conn,
      "document:subscribe",
      message.tenantId,
      message.documentId
    );
  } catch (error) {
    return denyOrCloseSafely(socket, error, message.requestId);
  }
  if (authz.decision.effect !== "PERMIT") {
    auditRealtimeDecisionSafely({
      actorId: conn.verifiedActorId,
      tenantId: conn.tenantId,
      documentId: message.documentId,
      action: "document:subscribe",
      decision: authz.decision,
    });
    return sendErrorSafely(socket, message.requestId, "FORBIDDEN");
  }

  // Chỉ tạo subscription nội bộ sau PERMIT.
  // Ràng buộc connectionId, tenantId, documentId, actorId và version.
  // Helper kiểm tra lại quyền/epoch tại điểm tạo nếu policy yêu cầu.
  let subscribed = false;
  try {
    subscribed = await subscriptionStore.addAuthorized({
      connectionId: conn.connectionId,
      actorId: conn.verifiedActorId,
      tenantId: conn.tenantId,
      documentId: message.documentId,
      membershipVersion: authz.facts.membership!.version,
      documentVersion: authz.facts.document!.version,
      requestId: message.requestId,
    });
  } catch (error) {
    // Không tạo ACK giả; backend cần transaction/rollback phù hợp
    // để lỗi storage không để lại subscription chưa authorize.
    auditSubscriptionFailureSafely({ actorId: conn.verifiedActorId,
      tenantId: conn.tenantId, documentId: message.documentId, error });
    return sendErrorSafely(socket, message.requestId, "UNAVAILABLE");
  }
  if (!subscribed) return sendErrorSafely(
    socket, message.requestId, "SUBSCRIPTION_NOT_CREATED"
  );
  return sendAckSafely(socket, message.requestId, "SUBSCRIBED");
}

async function unsubscribeDocument(socket, conn, message) {
  if (message.tenantId !== conn.tenantId) {
    return sendErrorSafely(socket, message.requestId, "FORBIDDEN");
  }
  // Không được xóa subscription của socket/người dùng khác.
  try {
    await subscriptionStore.removeOwned({
      connectionId: conn.connectionId,
      tenantId: conn.tenantId,
      documentId: message.documentId,
    });
  } catch {
    return sendErrorSafely(socket, message.requestId, "UNAVAILABLE");
  }
  return sendAckSafely(socket, message.requestId, "UNSUBSCRIBED");
}
```

**Phân biệt unsubscribe và rút quyền:** Một actor có thể tự unsubscribe khỏi subscription của **chính socket** mà không cần quyền đọc object hiện còn; điều này giúp cleanup ngay cả khi quyền đã mất. Nhưng không được dùng `unsubscribe` để xóa room/subscription của người khác, của tenant khác hoặc thay ACL trong DB.

**Không gửi history/snapshot trong ACK subscribe** nếu chưa áp object/field policy; ACK nên chỉ xác nhận kết quả. Nếu vừa join room vừa gửi snapshot, phải bảo đảm **snapshot và các event tiếp theo** đều được kiểm tra quyền và sắp thứ tự phù hợp.

## 17. Publish/comment: kiểm tra quyền trước ghi và tại lúc commit

Một request comment:

```json
{
  "type": "document.comment.create",
  "requestId": "req-42",
  "clientMessageId": "cm-017",
  "tenantId": "North",
  "documentId": "D42",
  "text": "Đã xem xét phần mô tả"
}
```

**Bình không được gửi comment** chỉ vì đã subscribe D42. Role viewer với reader ACL chỉ đáp ứng `document:subscribe`, không đáp ứng `document:comment:create`.

```ts
// PSEUDOCODE; transaction helper bắt buộc implement thực tế.
async function createDocumentComment(socket, conn, message) {
  // 1. Parser đã giới hạn text/clientMessageId và reject field lạ.
  // 2. actorId luôn từ conn, không từ message.
  let authz;
  try {
    authz = await authorizeRealtimeOperation(
      conn,
      "document:comment:create",
      message.tenantId,
      message.documentId
    );
  } catch (error) {
    return denyOrCloseSafely(socket, error, message.requestId);
  }
  if (authz.decision.effect !== "PERMIT") {
    auditRealtimeDecisionSafely({
      actorId: conn.verifiedActorId,
      tenantId: conn.tenantId,
      documentId: message.documentId,
      action: "document:comment:create",
      decision: authz.decision,
    });
    return sendErrorSafely(socket, message.requestId, "FORBIDDEN");
  }

  try {
    // Trong transaction helper: lock/conditional check đúng tenant/doc,
    // actor membership, owner/editor ACL, doc status/version,
    // session status/epoch còn hiệu lực theo consistency contract.
    // Chỉ INSERT comment sau khi reauthorize tại commit.
    // INSERT comment + audit/outbox cùng transaction.
    const committed = await createCommentWithAuthorizationRecheck({
      actorId: conn.verifiedActorId,
      sessionId: conn.sessionId,
      sessionEpoch: conn.sessionEpoch,
      tenantId: conn.tenantId,
      documentId: message.documentId,
      expectedMembershipVersion: authz.facts.membership!.version,
      expectedDocumentVersion: authz.facts.document!.version,
      validatedText: message.text,
      clientMessageId: message.clientMessageId,
      action: "document:comment:create",
      policyVersion: authz.decision.policyVersion,
    });

    // ACK sau commit; không gửi bus event trực tiếp trước commit.
    return sendAckSafely(
      socket, message.requestId, "COMMENT_COMMITTED", {
        commentId: committed.id,
      }
    );
  } catch (error) {
    auditRealtimeExecutionFailureSafely({
      actorId: conn.verifiedActorId,
      documentId: message.documentId, error,
    });
    return sendErrorSafely(
      socket, message.requestId, mapSafeRealtimeError(error)
    );
  }
}
```

**Đây là ví dụ hợp đồng**, không phải hàm đã có DB. `createCommentWithAuthorizationRecheck` phải tái xác minh các dữ kiện quan trọng tại điểm ghi; **chỉ truyền expected version chưa tự chứng minh reauthorization**. Nếu session store, membership PIP, document DB và outbox ở các hệ thống khác nhau, không thể gọi transaction một DB là bảo đảm nguyên tử toàn hệ thống; cần authorization epoch, kiểm nguồn authoritative và thiết kế consistency rõ.

### SQL transaction minh họa

```sql
BEGIN;

-- Tải document đúng tenant; lock để kiểm ACL/owner/status hiện tại.
SELECT id, tenant_id, owner_id, status, version
FROM documents
WHERE id = :document_id
  AND tenant_id = :tenant_id
FOR UPDATE;

-- Service reauthorize actor/session/role/ACL bên trong giao thức
-- giao dịch có độ mới được bảo đảm (chi tiết phụ thuộc kiến trúc).
-- Không dựa chỉ vào clientMessageId, role trong body hay token cũ.

INSERT INTO document_comments (
  id, tenant_id, document_id, actor_id, body, created_at
) VALUES (
  :server_comment_id, :tenant_id, :document_id,
  :verified_actor_id, :validated_comment, :server_now
);

INSERT INTO document_event_outbox (
  event_id, tenant_id, document_id, event_type, payload
) VALUES (
  :event_id, :tenant_id, :document_id,
  'document.comment.created', :safe_event_payload
);

COMMIT;
```

Đây là **skeleton trình tự**, không chạy độc lập và **không** tự thể hiện bước application reauthorization/guard trước `INSERT`. Nếu bước kiểm quyền/ACL/version thất bại, **ROLLBACK** và **không insert comment/outbox**. Đặt constraint cho `(actor, tenant, document, clientMessageId)` hoặc fingerprint phù hợp để chống duplicate khi client retry; policy phải giới hạn phạm vi và TTL của idempotency.

**Text là input không đáng tin**: giới hạn kích thước, xử lý encoding, escape/render an toàn chống stored XSS ở client, kiểm soát mention/URL/file attachment và không ghi raw secrets. XSS có thể đánh cắp phiên hoặc mở socket có cookie của user, khiến việc authorization trở nên yếu.

## 18. Outbound authorization: fan-out là nơi rất dễ rò dữ liệu

Nhiều hệ thống chỉ kiểm `subscribe` và `publish`, sau đó:

```ts
// SAI: một thay đổi quyền có thể xảy ra sau lúc join room.
const room = "tenant:North:document:D42";
roomManager.broadcast(room, fullDocumentRow);
```

Rủi ro:

- Bình bị revoke ACL D42 nhưng socket vẫn ở room.
- Lan có quyền field nhạy cảm, Bình chỉ metadata; `fullDocumentRow` làm lộ PII/secret.
- Room cache trộn `tenantId` hoặc message bus nhận resource ID không đáng tin.
- Một event bắt nguồn từ tenant South bị định tuyến nhầm vào North.
- Một subscription còn tồn tại sau khi session đóng hoặc socket disconnected.

### Chiến lược an toàn

1. Nhận **event nguồn đáng tin** từ transactional outbox/domain service, có tenant/resource/sequence hợp lệ; không tin bus payload từ nguồn bất kỳ.
2. Lấy danh sách subscriber từ **server-side subscription store** đã được scope, không dùng recipients do client gửi.
3. Trước khi gửi tới **mỗi socket**, xác thực session, tenant, membership, object ACL và quyền subscribe vẫn có hiệu lực (hoặc sử dụng **invalidation/lease với bảo đảm độ mới** đáp ứng yêu cầu).
4. Tính **projection theo recipient**, không reuse response nhạy cảm dành cho actor khác.
5. Nếu không `PERMIT`, **không gửi nội dung**, xóa subscription stale và cân nhắc đóng socket khi session hết hiệu lực.
6. Áp queue/backpressure, bounded buffer và rate limit; không để một subscriber chậm giữ dữ liệu nhạy cảm treo vô hạn.

```ts
// PSEUDOCODE: fan-out nhận event từ nguồn nội bộ đã xác thực.
async function deliverDocumentEvent(trustedEvent) {
  const e = await verifyAndLoadCommittedDocumentEvent(trustedEvent);
  if (!e || e.eventType !== "document.comment.created") {
    return; // Không nhận event type hoặc source lạ.
  }

  const recipients = await subscriptionStore.listByDocument({
    tenantId: e.tenantId,
    documentId: e.documentId,
  });

  for (const subscription of recipients) {
    const conn = activeConnections.get(subscription.connectionId);
    if (!conn || conn.tenantId !== e.tenantId ||
        conn.verifiedActorId !== subscription.actorId) {
      await subscriptionStore.remove(subscription.id);
      continue;
    }

    try {
      const authz = await authorizeRealtimeOperation(
        conn, "document:subscribe", e.tenantId, e.documentId
      );
      if (authz.decision.effect !== "PERMIT") {
        await subscriptionStore.remove(subscription.id);
        continue;
      }

      // Không lấy fullDocumentRow/event payload do publisher tự gửi.
      // Tải projection từ trusted store theo quyền người nhận.
      const safeEvent = await loadAuthorizedEventProjection({
        eventId: e.eventId,
        tenantId: e.tenantId,
        documentId: e.documentId,
        recipientId: conn.verifiedActorId,
        sessionId: conn.sessionId,
        securityEpoch: conn.sessionEpoch,
        requiredAction: "document:subscribe",
        fieldAllowlist: ["eventId", "documentId", "commentId",
                         "createdAt", "safePreview"],
        revalidateAtSend: true,
      });
      if (!safeEvent) continue;

      await sendWithBoundedQueue(conn.connectionId, safeEvent);
    } catch (error) {
      auditDeliveryFailureSafely({
        actorId: conn.verifiedActorId,
        tenantId: e.tenantId,
        documentId: e.documentId,
        error,
      });
      // Không gửi event khi PIP/PDP/DB không xác minh được.
    }
  }
}
```

**Hạn chế của code minh họa:** `loadAuthorizedEventProjection` phải thật sự kiểm quyền/field ở điểm lấy dữ liệu, và `sendWithBoundedQueue` phải xử lý trạng thái revoke giữa lúc enqueue và lúc flush ra mạng. Gọi PDP rồi đẩy vào queue bất đồng bộ không tự bảo đảm **không frame nào rời server sau một revoke đã commit**. Khi yêu cầu chặt, cần drop queued frames trên revoke, kiểm version/epoch ngay trước flush, đóng subscription và công bố điểm hiệu lực.

**Không thể thu hồi dữ liệu đã gửi.** Revoke chỉ có thể chặn các lần đọc/phát tiếp theo theo contract; event đã đến client trước revoke không thể bị “thu hồi” bằng việc xóa room sau đó.

## 19. Revocation và vòng đời kết nối kéo dài

| Sự kiện | Kết quả cần có |
| --- | --- |
| User logout hoặc server session revoked | Không nhận message mới, không được push; cleanup subscriptions/close |
| User account disabled | Không `PERMIT` dù WebSocket vẫn mở |
| Membership North revoked | Không còn subscribe/publish North; ngắt subscriptions hiện có |
| ACL D42 bị xóa | Không nhận D42 events hoặc thao tác D42 |
| D42 archived/restricted | Hành động tương ứng bị từ chối, room được làm sạch |
| Tenant North suspended | Chặn mọi hoạt động không được policy ngoại lệ |
| Session securityEpoch tăng | Các connection context gắn epoch cũ trở nên không hợp lệ |
| Role Bình viewer → editor | Không tự cấp comment nếu token/session scope khác còn giới hạn; PDP phải đánh giá lại |
| Tenant switch trong UI | Không tái sử dụng quyền North cho South, tạo context mới/reauthorize |
| Socket bị ngắt mạng | Server xóa subscription và state gắn socket, chống room leak |

### Các cơ chế bổ trợ

**Connection expiry:** Server lưu `session.expiresAtMs` và có timer/heartbeat/tick để chủ động đóng kết nối gần deadline. **Timer không thay per-message revalidation**, vì nó có thể chạy muộn khi process bận hoặc node restart.

**Revocation event:** IAM/PIP có thể phát message revoke để node WS remove rooms/close session. **Event bus bị chậm** là một cửa sổ stale; với dữ liệu nhạy cảm cần kiểm online hoặc epoch/lease đủ mạnh tại send.

**Periodic reauthorization:** Dùng cho push thưa hoặc session dài để phát hiện grant thay đổi; **không thay** kiểm tại action nhạy cảm. Tần suất là một quyết định rủi ro và phải được kiểm thử.

**Reconnect:** Một TCP socket mới phải thực hiện handshake và policy mới, không copy `isAuthorized` hoặc danh sách room từ socket cũ nếu không revalidate.

### Ví dụ invalidation khi revoke

```ts
// PSEUDOCODE: sự kiện revoke từ IAM/DB đã xác minh nguồn.
async function onTrustedAuthorizationRevoked(event) {
  const affected = await subscriptionStore.findAffected({
    tenantId: event.tenantId,
    actorId: event.actorId,
    documentId: event.documentId ?? null,
  });
  for (const sub of affected) {
    await subscriptionStore.remove(sub.id);
    dropQueuedFramesForSubscription(sub.id);
    const conn = activeConnections.get(sub.connectionId);
    if (conn && event.sessionRevoked === true) {
      closeSocketSafely(conn.connectionId, 1008, "POLICY_VIOLATION");
    }
  }
}
```

**WebSocket close code `1008`** có thể dùng để báo vi phạm chính sách; lý do close phải ngắn và không lộ resource/tenant/private ACL. Với dependency/server failure có thể dùng mã đóng phù hợp với contract (ví dụ `1011` cho lỗi server). `1006` là mã dành cho quan sát đóng bất thường, **không gửi** như một close frame.

## 20. Rate limiting, backpressure và các kiểm soát giao thức

Authorization bảo vệ **ai được làm gì**; availability controls giới hạn **bao nhiêu và nhanh đến đâu**. WebSocket là kết nối dài nên một actor có thể giữ nhiều socket, gửi message lặp, subscribe nhiều room hoặc khiến queue bộ nhớ tăng không giới hạn.

| Mối nguy | Kiểm soát phù hợp |
| --- | --- |
| Mở hàng nghìn handshake đồng thời | Limit theo IP/client/session/tenant, pending-upgrade timeout |
| Gửi JSON rất lớn hoặc frame phân mảnh | Giới hạn kích thước sau decode/decompression, frame/message limits |
| Compression bomb | Tắt/giới hạn permessage-deflate theo nguy cơ; kiểm kích thước sau giải nén |
| Gửi hàng nghìn `subscribe` | Quota subscriptions/socket/tenant; kiểm quyền trước add |
| Spam comment | Rate limit theo actor/tenant/document, anti-abuse, idempotency |
| WebSocket reconnect loop | Exponential backoff ở client; server rate limit và auth kiểm lại |
| Subscriber chậm | Bounded send queue, drop/close theo policy, không buffer vô hạn |
| Ping/pong giữ quyền sống mãi | Ping đo liveness, không tự refresh session/authorization |
| Nhiều event tới cùng document | Sequence/version/replay cursor có xác thực và scope |

**Rate limit không thay authorization.** Một client được cho phép subscribe D42 một lần không được dùng kỹ thuật rate limiting để bypass ACL của D43. Đồng thời, một actor có quyền đúng vẫn có thể gây DoS nếu backend không giới hạn độ lớn và tốc độ xử lý.

**Message format:** Khi hỗ trợ binary frames, file upload hoặc compression, cần protocol validator/allowlist riêng. Đừng parse binary bytes thành JSON tự do hoặc dựa vào `Content-Type` (WebSocket message không có header Content-Type của HTTP request).

## 21. Hệ thống phân tán: room/pubsub không phải cơ sở dữ liệu quyền

Trong production, WebSocket thường chạy nhiều instance:

```mermaid
flowchart TD
    B1[Browser Bình] --> WS1[WS Node 1]
    B2[Browser Lan] --> WS2[WS Node 2]
    WS1 --> PIP[Authz PIP / Session Store]
    WS2 --> PIP
    WS1 --> SUB[Subscription store / cache]
    WS2 --> SUB
    DB[(Documents / Comments DB)] --> OUT[Transactional outbox]
    OUT --> BUS[Authenticated event bus]
    BUS --> WS1
    BUS --> WS2
    WS1 -->|Per-recipient PEP| B1
    WS2 -->|Per-recipient PEP| B2
```

**Không coi Redis pub/sub, Kafka topic hoặc socket room là một permission system.** Hệ thống messaging vận chuyển event, còn PEP/PDP phải kiểm ai được nhận event nào.

- **Partition keys:** Dùng namespace tenant + resource type + resource ID, và authorization context phù hợp. Chống trộn key khi ID lặp giữa tenant.
- **Trusted producer:** Kiểm producer/workload identity và schema; topic ngoài trust boundary không được tự làm event có quyền.
- **Replay:** Nếu client yêu cầu lấy missed events từ `cursor/offset`, phải authorize historical data như đọc bình thường; cursor không phải capability đọc mọi event.
- **Deduplication:** Event bus có thể deliver at-least-once; dùng `eventId`/version và đảm bảo không lặp tác vụ gây side effect.
- **Ordering:** Sequence per document có thể quan trọng; reconnect/replay phải giữ đúng tenant và chính sách, không phát history khác tenant.
- **Offline queue:** Đừng lưu message private vô hạn rồi đẩy khi user reconnect mà không kiểm quyền tại thời điểm phát.
- **Fan-out consistency:** Nếu nhiều node chưa nhận revoke event cùng lúc, thiết kế phải nêu rõ cửa sổ stale và cách chặn dữ liệu nhạy cảm khi cần.

### Private message, presence và notification

Không phải event nào cũng có quyền giống tài liệu. `user.online`, `typing`, `read-receipt` và `participant-joined` có thể tiết lộ danh tính, vị trí hoạt động hoặc cấu trúc dự án.

**Ví dụ:** Bình được đọc nội dung D42 nhưng policy có thể không cho biết **ai khác đang xem** D42. Khi đó `document:subscribe` không tự mở `document:presence:read`. Presence event phải có action, audience, recipient ACL và dữ liệu tối thiểu của riêng nó.

Với tin nhắn cá nhân, server cần kiểm **sender được gửi cho recipient**, **recipient được nhận**, trạng thái block/membership/conversation và field projection; không dùng `socketId` do client gửi như một quyền gửi cho bất kỳ user nào.

## 22. Giao thức lỗi và cách đóng kết nối an toàn

Trong HTTP Upgrade có thể trả lỗi HTTP và **không** nâng cấp lên WebSocket:

| Trường hợp handshake | Phản ứng |
| --- | --- |
| Origin không nằm trong allowlist browser | HTTP `403`; không upgrade |
| Không có session/cookie hợp lệ | HTTP `401`; không upgrade |
| Không có membership cho tenant đích | HTTP `403`/`404` theo contract; không upgrade |
| Trusted verifier/PIP không hoạt động | HTTP `503`; fail closed |
| Quá rate/connection limit | HTTP `429`/`503` tùy policy, không chiếm tài nguyên thêm |
| Route/Host không hợp lệ | HTTP `400`/`404`, không tạo socket |

Sau handshake, không còn response HTTP thông thường cho mỗi frame. Có thể định nghĩa một **protocol error event** có `requestId` và mã an toàn:

```json
{
  "type": "error",
  "requestId": "req-42",
  "code": "FORBIDDEN"
}
```

Không trả về `ownerId`, `readers`, chi tiết membership, approval, policy expression hoặc tồn tại của document khác tenant. Với session expired/revoked có thể đóng socket bằng `1008` (Policy Violation) và cleanup subscriptions; với lỗi server có thể đóng `1011`. Tên/mã lỗi là **hợp đồng ứng dụng**, không phải chuẩn WebSocket bắt buộc.

**Tránh enumeration:** Nếu client hỏi D43 private, việc trả `DOCUMENT_NOT_FOUND` khác với `FORBIDDEN` có thể tiết lộ object tồn tại. Có thể dùng lỗi chung, giữ reason đầy đủ trong audit được bảo vệ. Phản hồi an toàn phụ thuộc threat model nhưng không được gửi dữ liệu trái quyền.

## 23. Audit WebSocket: connection, operation và delivery outcome

WebSocket dài hạn cần audit **nhiều giai đoạn**, không chỉ `connection opened`:

| Event | Metadata tối thiểu | Vì sao |
| --- | --- | --- |
| `ws.connection.accepted` | actorId, sessionId fingerprint, tenant, origin, connectionId, issuedAt | Ai kết nối và từ đâu |
| `ws.connection.denied` | origin category, lý do, requestId, network/rate metadata an toàn | Phát hiện CSWSH và probing |
| `ws.subscription.allowed/denied` | actor, tenant, document, action, decision, policyVersion | Truy nguyên phòng/bản ghi nào được subscribe |
| `ws.message.allowed/denied` | actor, action, target, requestId, reason | Phát hiện BOLA/BFLA |
| `ws.comment.committed` | serverCommentId, actor, document, tenant, transaction/eventId | Phân biệt PERMIT với commit |
| `ws.delivery.sent/blocked` | recipient, eventId, tenant/document, permission version, outcome | Kiểm soát push theo từng recipient |
| `ws.subscription.revoked` | actor, resource, epoch/revocation reason | Quyền đã thay đổi |
| `ws.connection.closed` | connectionId, actor, code, reason category | Tại sao kết thúc |

**Không log** raw Cookie, Authorization token, one-time ticket, toàn bộ comment/document, private presence data hay message body không cần thiết. Event payload có thể chứa PII và credential do user nhập nhầm; cần minimize/redact ở cả tracing và error logging.

Audit nên ghi:

- **actor thật** (server-verified) và workload nếu worker tác động thay user, không giả mạo `authorId` từ JSON.
- **Tenant/action/resource** thật, không ghi mỗi room name.
- **Decision** (PERMIT/DENY) tách khỏi **execution outcome** (`committed`, `not-sent`, `sent`, `failed`).
- **Policy version, membership/ACL version hoặc authorization epoch** nếu có để điều tra stale permission.
- **Correlation IDs**: `connectionId`, `requestId`, `eventId`, `clientMessageId` đã chuẩn hóa.

Nếu `PDP PERMIT` nhưng comment insert rollback hoặc outbound send fail, không ghi sai outcome thành `comment committed` hoặc `delivered`. Với event quan trọng, DB comment và audit/outbox nên cùng transaction; việc vận chuyển audit riêng có thể chậm, cần monitoring và reconciliation.

## 24. Anti-pattern authorization đặc trưng cho WebSocket

| Thiết kế sai | Hậu quả | Cách sửa |
| --- | --- | --- |
| Chỉ kiểm cookie/JWT lúc handshake | Quyền cũ còn sống suốt socket | Revalidate message/subscription/delivery và revoke |
| Không kiểm Origin với cookie auth | CSWSH từ browser khác origin | Origin allowlist + session/CSRF defense |
| Dùng CORS config như bằng chứng WS an toàn | WebSocket upgrade không được bảo vệ như preflight XHR | Kiểm Origin ở handshake |
| Origin hợp lệ được xem là authentication | Non-browser giả Origin | Session/token verifier riêng |
| Tin `userId`/`role` do message khai | Impersonation/escalation | Principal từ verified connection context |
| Chấp nhận `roomId` do client tự chọn | Join room riêng/khác tenant | Resource scoped lookup + PDP rồi tạo room nội bộ |
| Quyền subscribe đồng nghĩa quyền publish | Viewer ghi comment trái quyền | Action riêng và role/object permission |
| `isAdmin` global trên socket | Admin North sửa South | Membership theo tenant/action/resource |
| Room key chỉ `documentId` | Trộn đối tượng trùng ID giữa tenant | Namespace tenant + type + resource |
| Kiểm ACL khi join, không khi push | Revoked user vẫn nhận event | Recipient PEP hoặc invalidation có bảo đảm |
| `broadcast(room, fullEntity)` | Lộ field nhạy cảm cho viewer | Per-recipient authorized projection |
| Publish event bus trước DB commit | Consumer nhận sự kiện ghi thất bại | Transactional outbox |
| Worker tin event source bất kỳ | Phát event giả hoặc sai tenant | Authenticate producer, schema và domain event |
| `getAuthorized=true` được cache vô hạn | Stale membership/ACL | Scoped cache + epoch/expiry/revalidation |
| Token/cookie được truyền trong query URL | Credential lộ trong log | Secure cookie hoặc short one-time ticket |
| Auth-first socket nhận room event trước auth | Lộ private push | Pending state không có quyền nhận dữ liệu |
| Ping/pong refresh security session | Giữ quyền đã hết hạn | Ping đo connection liveness, không cấp quyền |
| WebSocket parser nhận JSON không giới hạn | Memory/CPU DoS | Strict schema, max payload/frames/backpressure |
| Unsubscribe cho phép `connectionId` tùy ý | Xóa subscription người khác | Chỉ remove subscription của current socket |
| Dùng authorization HTTP REST nhưng GraphQL/WS bỏ qua | BFLA ở realtime endpoint | Service-level PEP chung |
| Reconnect tự copy rooms của socket cũ | Privilege stale sau logout/revoke | Fresh auth + reauthorize subscriptions |
| Presence/typing phát cho cả tenant | Lộ activity/identity | Presence action/recipient permissions riêng |
| Trả `403` sau khi đã INSERT/comment/broadcast | Unauthorized side effects | Authorize trước và rollback/guard |

**Câu hỏi kiến trúc:** Sau khi Bình mất quyền xem D42, liệu anh ấy còn nhận `document.changed` hoặc `comment.preview` chỉ vì socket vẫn mở? Nếu có, handshake authorization không đủ.

## 25. Ma trận kiểm thử WebSocket authorization

**Fixture:** Lan active, `editor@North`, owner D42 và editor ACL của D42. Bình active, `viewer@North` và reader ACL D42, không có ACL D43. Minh là owner D43@North. Hòa active, `editor@South` và owner D99@South. Tenant North/South active, document đều `status=active/classification=standard`, các session còn hạn trừ khi case nói khác. WebSocket browser endpoint `wss://app.example.test/tenants/North/realtime` chỉ cho Origin `https://app.example.test`, dùng session cookie đã verify; server bind socket một tenant và per-message PDP. Mọi ca âm tính cần xác minh **không có data/event/side effect trái quyền**.

| Ca | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| 1 | Bình handshake North đúng cookie + Origin + membership | Có thể accept kết nối, chưa tự subscribe D42 |
| 2 | Bình subscribe D42 với session active | `PERMIT`, subscription nội bộ gắn actor/North/D42 |
| 3 | Bình subscribe D43 private cùng North | `DENY`, không nhận D43 events |
| 4 | Bình subscribe D99 ở South trên socket North | `DENY` vì tenant mismatch |
| 5 | Hòa editor South dùng socket North/role South | `DENY` nếu không có membership North |
| 6 | Bình dùng room key biết được từ Lan để join D43 | Không có quyền chỉ bằng room key |
| 7 | Bình gửi comment tới D42 khi chỉ viewer | `DENY`, DB không insert |
| 8 | Lan editor/owner D42 gửi comment hợp lệ | Có thể commit với audit/outbox |
| 9 | Lan gửi `type=document.subscribe` kèm `action=owner.transfer` | Reject field lạ; không chuyển owner |
| 10 | Bình gửi message `role=editor` hoặc `actorId=Lan` | Reject; principal vẫn là Bình |
| 11 | User không có session cookie mở socket | HTTP `401`, không upgrade |
| 12 | Cookie bị giả/chữ ký không hợp lệ | Reject trước upgrade |
| 13 | Session cookie hợp lệ nhưng membership North đã revoke | Reject handshake hoặc deny operations; không còn quyền |
| 14 | Cookie auth từ Origin `https://malicious.example` | Reject handshake, giảm CSWSH |
| 15 | Origin `https://app.example.test.evil.example` | Reject, không suffix-match |
| 16 | Origin `http://app.example.test` khác HTTPS allowlist | Reject |
| 17 | Origin bị thiếu với browser cookie endpoint | Reject theo policy endpoint |
| 18 | Non-browser client giả Origin allowed nhưng không có credential | Reject; Origin không phải authentication |
| 19 | Server chỉ dùng CORS HTTP nhưng không kiểm Origin WS | Không đạt yêu cầu chống CSWSH |
| 20 | Request TLS/Host/proxy context không đáng tin | Không accept bằng forwarded header tự khai |
| 21 | Browser gửi `Authorization` custom header không hỗ trợ | Không dựa vào khả năng browser mặc định không có |
| 22 | Token ở URL query bị log | Không đạt yêu cầu bí mật; chọn mô hình auth an toàn |
| 23 | Auth-first socket gửi subscribe trước `auth` | Reject; không gửi private event |
| 24 | Auth-first chờ vô hạn, không rate limit | Không đạt, cần pending-auth timeout/quota |
| 25 | Session Bình hết hạn nhưng socket còn mở | Không cho message/delivery mới; close/cleanup |
| 26 | Security epoch của Bình tăng sau revoke | Socket epoch cũ bị từ chối |
| 27 | Bình unsubscribe D42 của chính socket | Remove own subscription; không sửa ACL |
| 28 | Bình gửi unsubscribe với connectionId của Lan | Không xóa subscription Lan |
| 29 | Bình bị revoke ACL D42 sau subscribe | Không tiếp tục nhận D42 event theo consistency contract |
| 30 | Bình bị gỡ membership North sau subscribe | Không nhận/publish tại North |
| 31 | Tenant North bị suspended | Operations/delivery bị từ chối theo policy |
| 32 | D42 archived hoặc restricted | Không tiếp tục subscribe/comment theo demo policy |
| 33 | D42 đổi owner/ACL trong lúc comment xử lý | Transaction recheck hoặc conflict, không ghi trái quyền |
| 34 | Comment được insert nhưng outbox insert lỗi | Rollback nếu cùng transaction và audit bắt buộc |
| 35 | Event được publish trước DB commit rồi rollback | Không đạt, event giả |
| 36 | Client retry cùng `clientMessageId` sau mất ACK | Không insert comment trùng ngoài contract idempotency |
| 37 | Client thay text comment quá giới hạn | Reject frame/message, không ghi |
| 38 | Client gửi JSON malformed/null/array | Reject an toàn, không gọi action |
| 39 | Client gửi type chưa được allowlist | Reject, không dispatch handler tùy ý |
| 40 | Duplicate keys/encoded payload gây parser confusion | Reject hoặc xử lý canonical theo contract, không bypass |
| 41 | Một actor mở 100.000 subscriptions | Quota/rate/backpressure chặn abuse |
| 42 | Message compressed vượt giới hạn sau giải nén | Chặn, không dùng hết bộ nhớ |
| 43 | Client gửi ping đều nhưng auth session hết hạn | Không gia hạn permission bằng ping |
| 44 | Client disconnect bất ngờ | Cleanup socket/subscription, không giữ room ma |
| 45 | Reconnect sau logout, client muốn restore D42 room | Không restore mà không xác minh lại |
| 46 | Event bus nhận message `tenantId=South` từ publisher không tin cậy | Không fan-out cross-tenant |
| 47 | Event D42 được push đến Bình đã revoke | Không đạt, phải kiểm recipient/invalidation |
| 48 | Event D42 gửi `fullDocumentRow` có secret tới viewer Bình | Không đạt, per-recipient projection |
| 49 | WS node 1 revoke, WS node 2 chưa nhận invalidation | Cửa sổ stale phải tuân thủ contract; không hứa revoke tức thì |
| 50 | Subscription của D42 bị dùng để nhận D43 event | Không đạt, bind resource ID/type |
| 51 | Room key chỉ `documentId`, ID trùng North/South | Không đạt, phải namespace và tenant-check |
| 52 | Slow client làm outbound queue tăng vô hạn | Bounded queue, drop/close theo policy |
| 53 | Presence của người khác được phát dù Bình không có quyền presence | Không đạt, action `presence:read` riêng |
| 54 | WebSocket comment được tạo nhưng tác giả được ghi là user do body khai | Không đạt, actor phải từ session |
| 55 | PIP/DB timeout lúc subscribe | Không `PERMIT`, không add subscription |
| 56 | PIP timeout lúc fan-out | Không gửi event thiếu authorization |
| 57 | PIP timeout lúc commit comment | Không ghi comment hoặc outbox |
| 58 | API ACK `COMMENT_COMMITTED` trước DB commit rồi DB lỗi | Không đạt, ACK phải sau commit |
| 59 | HTTP REST chặn comment, WS comment bypass policy | Không đạt, service authorization phải nhất quán |
| 60 | Replay cursor của D42 được dùng để tải history D43 | `DENY`; cursor không phải capability |
| 61 | Server audit log chứa raw cookie/WS ticket | Không đạt, rò credential |
| 62 | `PERMIT` subscribe được ghi là `event delivered` dù delivery fail | Không đạt, decision khác execution outcome |
| 63 | WebSocket gửi `1006` trong close frame | Không đúng protocol; dùng close code hợp lệ |
| 64 | User khác có sessionId/connectionId của Lan và gọi stop/room operation | Không chiếm/điều khiển socket Lan chỉ bằng ID |

### Kiểm thử theo lớp

1. **Handshake/security:** Origin exact-match, cookie/token verification, SameSite/cross-site test, TLS/trusted proxy, invalid Host, upgrade timeout và connection quota.
2. **PDP unit:** actor/session/epoch, tenant membership, owner/ACL, object status, subscribe vs comment, unknown action, thiếu facts.
3. **Protocol integration:** WebSocket frames thật, JSON parser/schema, binary/compression, IDs, duplicate fields, unauthorized room, ACK/error.
4. **Business DB:** comment transaction, CAS/recheck khi revoke, idempotency, rollback/outbox, no write-on-deny.
5. **Fan-out/delivery:** event source, recipient revalidation, per-recipient field projection, revoked subscription, cross-tenant/pubsub.
6. **Concurrency:** role/ACL revoke giữa handshake-subscribe, subscribe-send, PDP-commit và node invalidation; network disconnect/reconnect.
7. **Cross-entry:** REST, WebSocket, GraphQL, gRPC, queue/worker và replay API phải dùng equivalent authorization.
8. **Privacy/availability:** presence, typing/read receipts, 403 enumeration, rate limit, slow consumers, trace/log/secret exposure.

**Không dừng ở status hoặc error frame.** Với yêu cầu bị từ chối, phải quan sát **DB, outbox, danh sách room, event đến từng socket, cache và file/job**. Socket gửi `FORBIDDEN` nhưng vẫn broadcast nội dung đã bị cấm là lỗ hổng nghiêm trọng.

## 26. Tự động hóa kiểm thử theo bất biến

### 26.1. Test PDP với oracle tách khỏi implementation

Ví dụ bộ dữ kiện test, nơi `makeTrustedFixture` cung cấp principal/session/membership/tenant/document **từ fixture giả lập**, không từ message JSON tự khai:

```ts
// PSEUDOCODE unit test: helpers/assert phải hiện thực trong test framework.
const cases = [
  {
    actorId: "user:binh",
    tenantId: "North",
    documentId: "D42",
    action: "document:subscribe",
    expected: "PERMIT",
  },
  {
    actorId: "user:binh",
    tenantId: "North",
    documentId: "D43",
    action: "document:subscribe",
    expected: "DENY",
  },
  {
    actorId: "user:binh",
    tenantId: "North",
    documentId: "D42",
    action: "document:comment:create",
    expected: "DENY",
  },
  {
    actorId: "user:lan",
    tenantId: "North",
    documentId: "D42",
    action: "document:comment:create",
    expected: "PERMIT",
  },
  {
    actorId: "user:hoa",
    tenantId: "South",
    documentId: "D42",
    action: "document:subscribe",
    expected: "DENY",
  },
] as const;

for (const testCase of cases) {
  const facts = makeTrustedRealtimeFixture(testCase);
  const result = authorizeDocumentRealtime(facts);
  assertEqual(result.effect, testCase.expected);
}
```

**Hạn chế:** Test PDP không chứng minh handshake, parser, room storage, giao dịch hoặc thực tế event có được đẩy tới socket hay không. Cần integration test bằng hai hoặc nhiều WebSocket clients trong môi trường test có DB và bus độc lập, quan sát outbound events của từng client.

### 26.2. Test end-to-end giữa hai socket

```text
Kết nối A: Lan@North, editor/owner D42
Kết nối B: Bình@North, viewer/reader D42

1. A và B handshake đúng Origin/cookie.
2. B subscribe D42 -> ACK SUBSCRIBED.
3. A gửi comment hợp lệ -> DB comment + outbox commit.
4. B nhận đúng projection "document.comment.created".
5. Admin thu hồi reader ACL của Bình trên D42, commit.
6. A gửi comment thứ hai.
7. B KHÔNG nhận comment thứ hai, subscription bị gỡ hoặc deny.
8. B thử tự comment -> FORBIDDEN, DB không thay đổi.
9. B reconnect -> không tự được restore D42 subscription.
```

**Kiểm tra bằng DB và queue**, không chỉ chờ 100 ms rồi giả định không có event. Sử dụng test clock/event barriers và xác minh mốc revoke có hiệu lực theo contract; negative delivery test cần có cửa sổ quan sát hợp lý và kết quả hệ thống rõ ràng.

### 26.3. Các property-based/metamorphic invariants

- **Actor binding:** Giữ mọi facts khác, thay `conn.verifiedActorId` thành principal không khớp session/actor → **không PERMIT**.
- **Tenant monotonicity:** Đổi `op.tenantId` hoặc `doc.tenantId` ra ngoài tenant của socket → không PERMIT.
- **Object isolation:** Nếu Bình không có ACL D43, việc thay `documentId=D42` sang `D43` không giữ PERMIT.
- **Action non-equivalence:** `PERMIT document:subscribe` không suy ra `PERMIT document:comment:create`.
- **Expiry/revocation:** `session.active=false`, epoch mismatch, membership expired hoặc tenant suspended → không PERMIT.
- **Field minimization:** Thêm field mới vào entity/event schema không làm viewer tự nhận field chưa được cấp.
- **No write on deny:** Bất kỳ comment request không được phép không tạo row comment, outbox hoặc ACK committed.
- **No delivery on deny:** Nếu recipient không đủ quyền ở điểm send, không có private event/frame được gửi sau mốc revoke đã bảo đảm.
- **Room containment:** Mọi subscription nội bộ phải mang `connectionId + tenantId + documentId` đúng facts đã verify; client string không trực tiếp làm key cho một room đặc quyền.
- **Fail closed:** Timeout hoặc exception từ auth/session/PIP/PDP khi xử lý dữ liệu nhạy cảm không tạo `PERMIT`.

Fuzz `Origin` với subdomain, default port, punycode/case normalization, URL có userinfo/path, malformed handshake; fuzz payload với JSON duplicate keys, nesting, long UTF-8, binary frames, compression, unknown message type, encoded tenant ID, spoofed `actorId`; fuzz concurrency giữa `subscribe` và ACL revoke, `publish` và document status change, `fan-out` và session expiry.

## 27. Bài tập tình huống

Một ứng dụng cộng tác có tenant North và South. D42 của Lan thuộc North, Bình được xem D42 nhưng không được tạo comment. D43 của Minh cũng thuộc North nhưng private. D99 của Hòa thuộc South. WebSocket của Bình được mở bằng cookie hợp lệ và Origin `https://app.example.test`; socket được bind vào North. Policy kiểm quyền ở message và lúc fan-out, không cấp quyền gửi chỉ vì subscribe.

Hãy trả lời:

1. Bình mở socket và gửi `document.subscribe` cho D42. Điều gì cần kiểm ở handshake và ở message?
2. Bình đổi `documentId` sang D43 mà vẫn ở North. Kết quả?
3. Bình gửi `{"type":"document.comment.create","documentId":"D42","role":"editor"}`.
4. Một trang `https://evil.example` thử mở `wss://app.example.test/...` khi browser có cookie phiên của Bình. Nguy cơ gì và kiểm tra nào chặn?
5. Bình đã subscribe D42. Admin xóa reader ACL của Bình nhưng server chưa xóa room. Lan comment mới trên D42. Có được push tới Bình không?
6. Bus gửi sự kiện với `tenantId=South`, `documentId=D99` đến WS node của North; message chưa được xác thực producer.
7. Node WS gửi `fullDocumentRow` gồm cả token/PII tới room mà Lan và Bình cùng tham gia.
8. Bình logout trên web, nhưng socket vẫn mở thêm 30 phút. Một heartbeat cứ 10 giây giúp giữ TCP active.
9. Bình có quyền subscribe D42 nhưng gửi `unsubscribe` với `connectionId` của Lan.
10. Worker nhận queue job gửi notification D42 sau khi membership Bình ở North bị revoke; worker có service account quyền DB cao.
11. Bị mất ACK comment của Lan, client retry cùng `clientMessageId`. Làm sao tránh tạo comment hai lần?
12. Khi PIP timeout trong `fan-out`, backend có nên gửi event trước rồi audit lỗi không?

**Đáp án tham khảo:**

| Câu | Kết luận | Lý do |
| --- | --- | --- |
| 1 | Handshake kiểm Origin/session/membership; message kiểm action D42/ACL/tenant | Connection authentication không thay object authorization |
| 2 | `DENY` | BOLA/IDOR, Bình không có quyền D43 |
| 3 | Reject schema hoặc `DENY` | Role client tự khai không có giá trị; viewer không được comment |
| 4 | CSWSH | Cookie có thể được gửi tự động; exact Origin allowlist và cookie/session/CSRF controls |
| 5 | **Không được gửi** sau mốc revoke theo contract | Room membership cũ không chứng minh quyền nhận sự kiện hiện tại |
| 6 | Không fan-out | Event producer/source, tenant và resource phải được verify |
| 7 | Không đạt | Cần projection từng recipient, không broadcast entity bí mật |
| 8 | Không cho hoạt động trái quyền | Ping/heartbeat không thay session auth expiry/revoke |
| 9 | Không xóa subscription của Lan | Chỉ thao tác trên state của socket hiện tại |
| 10 | Revalidate quyền khi execute/delivery | Service credential không khuếch đại user grant |
| 11 | Dùng idempotency key scoped và transaction/outbox | Retry không tạo side effect trùng |
| 12 | **Không** | PIP không xác minh được → không PERMIT, không phát dữ liệu |

### Bài thực hành mở rộng

Hãy thiết kế `document.presence.subscribe` tách khỏi `document.subscribe`. Presence payload chỉ gồm `displayName`, trạng thái online và thời điểm hoạt động được làm tròn. Xác định: permission mới, cách xác minh recipient, tenant/field restrictions, TTL của event, cơ chế không rò số lượng người đang xem private document, test khi ACL bị revoke và phương án tránh lộ presence qua `list rooms`.

Một bài nâng cao khác: cung cấp `cursor` để client reconnect nhận missed events. Thiết kế xác minh cursor, quyền xem history theo **từng event/row**, hạn giữ dữ liệu và cách chặn replay sang tài liệu khác tenant.

## 28. Checklist trước khi đưa WebSocket authorization vào production

- [ ] Định nghĩa **trusted handshake** với WSS/TLS, Host/proxy policy, Origin allowlist và session/token verifier.
- [ ] Với browser cookie auth, cân nhắc **CSWSH, SameSite và CSRF**; không coi Origin là authentication.
- [ ] Không đặt bearer token dài hạn trong URL/log; one-time ticket nếu dùng phải ngắn hạn/single-use.
- [ ] Actor/server session/epoch đến từ nguồn tin cậy; không lấy `userId`/`role` từ message.
- [ ] Socket bind đúng tenant/audience, giới hạn kết nối và session lifetime.
- [ ] Mỗi `type` có **server action mapping**; parser schema strict và message-size/rate limits.
- [ ] `subscribe` check actor/membership/object/tenant/ACL, không cho client join room tùy ý.
- [ ] `publish/comment` check **action riêng** và reauthorize tại commit; không suy quyền từ subscribe.
- [ ] `unsubscribe` chỉ xóa subscription của socket hiện tại, không sửa ACL/room của người khác.
- [ ] Query/transaction có tenant+resource scope, optimistic/concurrency guard và idempotency.
- [ ] Comment/event/outbox cùng commit nếu cần audit/atomic delivery; ACK chỉ sau commit.
- [ ] Bus producer đáng tin, event schema/tenant verified, không fan-out raw client payload.
- [ ] **Outbound PEP** kiểm recipient còn quyền và projection fields được phép tại send.
- [ ] Presence/typing/read receipts có permission và privacy rule riêng.
- [ ] Role/ACL/tenant/session revoke làm subscription mất quyền; session expired phải cleanup/close.
- [ ] Reconnect/resubscribe/replay phải **authorize lại**, không restore permission stale.
- [ ] Cache/rooms/pubsub keys không trộn principal/tenant/resource/action/version; kiểm thời hạn.
- [ ] Backpressure và bounded queue; không giữ private messages vô hạn khi slow/disconnected.
- [ ] Gateway và service-level WS PEP bảo vệ cả đường direct, không chỉ REST middleware.
- [ ] Audit actor, tenant, document, action, decision và **execution outcome** riêng; không log credentials.
- [ ] Test CSWSH, BOLA, BFLA, cross-tenant, revoked subscriber, field leak, concurrency, queue và error paths.
- [ ] Negative tests xác minh **DB + event bus + per-socket outbound frames**, không chỉ lỗi trả về.

## 29. Ghi nhớ

**WebSocket authorization phải bảo vệ toàn bộ vòng đời kết nối, không chỉ lúc HTTP Upgrade.** Xác thực session/token và kiểm Origin giúp thiết lập trust ban đầu, nhưng **mỗi message** vẫn cần PDP/PEP theo **subject – action – resource – context**, RBAC/ABAC, tenant, owner/ACL và trạng thái hiện hành. Quyền `subscribe` **không** cấp quyền `publish`; room/channel ID từ client chỉ là selector. Khi server **push** event, nó cũng phải kiểm quyền của **từng người nhận**, projection dữ liệu, revoke và thời gian hiệu lực. Gateway, cookie, WSS, room/pubsub và service account không thay thế object/field authorization. Hệ thống an toàn cần **deny by default, revalidation/consistency ở commit và delivery, audit, token/session revocation, rate limits và kiểm thử CSWSH/BOLA/BFLA/cross-tenant/fan-out leakage** trên cả WebSocket lẫn các đường REST/worker liên quan.
