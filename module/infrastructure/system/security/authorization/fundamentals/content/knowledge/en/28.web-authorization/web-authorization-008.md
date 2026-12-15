# WebSocket Authorization

## Learning Objectives

After this lesson, learners will be able to:

1. Explain how **WebSocket authorization** differs from ordinary HTTP requests, especially between **handshake authentication** and **authorizing individual messages, subscriptions, resources, and outbound events**.
2. Distinguish **authentication** (which actor a socket belongs to), **authorization** (which actions that actor may perform on which objects/tenants), and **Origin validation** (mitigating Cross-Site WebSocket Hijacking).
3. Design **subject – action – resource – context** controls combining RBAC, ABAC, owner/ACLs, field-level policies, and tenant isolation on the server, never trusting client-supplied room/channel IDs, user IDs, or roles.
4. Handle **permission changes while connections stay open**: session expiry, membership/ACL revocation, tenant switching, unsubscribe/close, reconnects, workers, and multi-instance fan-out.
5. Apply TypeScript PEP/PDP, safe transactions and event delivery, analyze BOLA/IDOR, BFLA, CSWSH, and broadcast/presence data leaks, and build test matrices.

## 1. What Is WebSocket Authorization?

WebSocket is a protocol enabling **bidirectional** message exchange over a long-lived connection, typically starting with an **HTTP Upgrade** before switching to WebSocket frames. Chat apps, document collaboration, notifications, real-time dashboards, and presence commonly use WebSockets.

Example multi-tenant document collaboration platform:

```text
Tenant North:
  D42: owner=Lan, viewers=[Bình], editors=[Lan]
  D43: owner=Minh, viewers=[], editors=[Minh]

Tenant South:
  D99: owner=Hòa, viewers=[Hòa], editors=[Hòa]

Bình's socket (viewer@North) sends:
  {"type":"document.subscribe","tenantId":"North","documentId":"D42"}
  -> may receive D42 updates per read permission

Same socket sends:
  {"type":"document.subscribe","tenantId":"North","documentId":"D43"}
  -> DENY if lacking D43 permission

Socket sends:
  {"type":"document.comment.create","tenantId":"North",
   "documentId":"D42","text":"Edit content"}
  -> DENY if Bình only has read access, not comment permission
```

An authenticated socket **does not mean every message on that socket is permitted**. One socket might be allowed to read D42 but not D43, receive notifications but not post comments, or operate in North but not South.

**Two control layers must exist together:**

- **Connection-level:** permits establishing and maintaining a connection for an authenticated principal with valid origin/session/audience and active status.
- **Operation-level:** on **every message**, verify action, resource ID, tenant, object state, and current roles/ACLs; on **every outbound event**, guard the recipient list and emitted fields.

## 2. WebSockets Do Not Automatically Inherit All HTTP Checks

Traditional HTTP can run middleware on **every request**. With WebSockets, HTTP middleware normally runs **only at Upgrade**; subsequent messages arrive via callbacks like `on("message", ...)`.

| Step | HTTP API | WebSocket API |
| --- | --- | --- |
| Connect/login | Token/cookie per request | Verified at handshake and re-evaluated across socket lifetime |
| Action selection | HTTP method + route | Message `type`/event name, must map to server-defined action |
| Resource selection | Path/query/body IDs | Message payload, subscription ID, channel/room; all untrusted selectors |
| Permission check | Middleware/service PEP per request | **Message-level PEP** plus subscribe/publish/delivery controls |
| Permission changes | Next request can fetch fresh permissions | Existing socket can outlive revocation unless revalidated |
| Returning data | Request response | **Push** to multiple sockets; requires authorizing **each recipient** |
| Errors | HTTP 401/403/404 | HTTP errors pre-upgrade; post-upgrade uses controlled protocol errors/closes |

**Common mistake:** "The gateway checked the JWT when opening the socket, so all subsequent `join-room`, `send-message`, and `broadcast` calls are safe." Wrong: messages can target other resources, and permissions or sessions can be revoked between events.

## 3. Handshake and Trust Boundaries

Browsers usually initiate connections via:

```js
// Browser WebSocket API: provides no mechanism to set arbitrary custom headers.
const socket = new WebSocket("wss://app.example.test/realtime");
socket.onopen = () => {
  socket.send(JSON.stringify({
    type: "document.subscribe",
    tenantId: "North",
    documentId: "D42",
  }));
};
```

In classic WebSockets, the browser starts with an HTTP request carrying Upgrade/Connection and **Origin** headers. If the server accepts, the connection switches to WebSocket.

```text
Browser
  |
  | HTTPS/WSS TLS + HTTP Upgrade
  | Origin: https://app.example.test
  | Cookie: <secure-session-cookie if browser sends it>
  v
Gateway / WebSocket endpoint
  | 1. Verify TLS, Host/trusted proxy, Origin allowlist
  | 2. Verify session / one-time ticket / appropriate token
  | 3. Create server-side ConnectionContext
  v
WebSocket message loop
  | 4. Validate schema + size + rate limit
  | 5. Map message.type -> action
  | 6. Load tenant, membership, object facts
  | 7. PDP and PEP for subscribe/publish
  v
Authorized data / events
```

**Never trust `userId`, `role`, `isAdmin`, `tenantId`, or `ownerId` inside messages as proof of permission.** Actor identity comes from the verified session/token; tenant/document IDs are only what the client *requests* to use and must be scope-verified via PIP/DB.

### WSS Is Necessary but Insufficient

`wss://` protects transport via TLS against eavesdropping and tampering. It **does not** replace session authentication, origin checks, memberships, or object ACLs. Never pass bearer tokens in URL query strings, as URLs easily appear in server/proxy logs, analytics, crash reports, and telemetry.

## 4. Cross-Site WebSocket Hijacking (CSWSH)

**CSWSH** occurs when another origin can open a WebSocket to the application, **the browser automatically attaches matching authentication cookies**, and the server fails to verify the connection's origin. The attacking page can then read pushed events or send messages on the logged-in user's behalf.

Example:

```text
1. Lan is logged into app.example.test (active session cookie).
2. Lan visits malicious.example.
3. That page calls new WebSocket("wss://app.example.test/realtime").
4. If the browser sends the cookie and the server skips Origin checks,
   the socket authenticates as Lan.
5. If the server also omits message/subscription permissions,
   the attacker can receive private data or trigger actions.
```

**Layered mitigations:**

1. Accept only **Origins on an explicit allowlist** when browsers use cookie/session auth; compare **scheme, host, and port** after safe normalization—never use `endsWith("example.com")` or arbitrary wildcards.
2. Configure `Secure`, `HttpOnly`, and `SameSite` cookies suited to your same-site/cross-site model and CSRF policy. **SameSite does not replace Origin checks**; "same-site" differs from "same-origin."
3. Bind connections to real sessions, CSRF/one-time tickets if needed, and never auto-allow solely because a cookie exists.
4. **Authorize messages and subscriptions** post-handshake; a valid origin grants no tenant/object rights.
5. Control proxy/gateway overriding or stripping of untrusted headers, and protect direct connection endpoints.

**The `Origin` header is not authentication.** Non-browser clients can forge Origin. A valid Origin from a script/curl does not prove the caller is Lan. Origin validation defends against browser cookie abuse; identity still comes from verified tokens/sessions.

### CORS Is Not a Substitute

WebSocket handshakes do not use traditional `fetch`/XHR CORS preflight protections in the same way. Configuring `Access-Control-Allow-Origin` for HTTP APIs **does not automatically secure** WebSocket endpoints. Enforce Origin checks on WebSocket handshakes and manage cookies/CSRF per your authentication scheme.

## 5. Approaches to Authenticating WebSockets in Browsers

| Approach | Usage | What to protect |
| --- | --- | --- |
| **Secure HttpOnly session cookie** | Browser attaches cookie when rules allow | Origin allowlist, SameSite/CSRF, session expiry/revocation, server-side per-message authz |
| **Short-lived one-time WebSocket ticket** | Client fetches ticket over authenticated HTTPS, uses at upgrade | Single-use token, very short TTL, bound to actor/session/audience/origin, never logged |
| **Auth-first message post-upgrade** | Socket enters `pending` state, client sends proof immediately | Send no data/subscriptions pre-auth, short timeout, size/rate caps, prevent reauth privilege switching |
| **Bearer token in header** | Convenient for non-browser clients | Standard browser WebSocket API cannot set arbitrary Authorization headers; verifier must match profile |
| **Token in subprotocol** | Some systems encode proof in `Sec-WebSocket-Protocol` | Easy to leak/log/echo and conflate subprotocol semantics; design carefully if chosen, not default |
| **Token in query string** | Easy to implement yet easily exposed | **Avoid long-lived bearer tokens** in URLs; even short-lived tickets need log/replay protection |

**Pattern used in this lesson:** a same-origin web app uses **Secure HttpOnly session cookies**; the server verifies Origin exactly, validates the cookie, and binds the actor to `ConnectionContext` at handshake. Clients never need to send `userId` in messages. For cross-origin architectures or step-up needs, add a scoped short-lived one-time ticket—while remembering **tickets do not replace per-message PEPs**.

If using an `auth-first message`, pending sockets may accept only `auth` events prior to authentication; reject all other messages, enforce pending timeouts and rate limits, and **never send room broadcasts** before authentication succeeds.

## 6. Authentication at Connect Differs from Later Permission State

A WebSocket can stay open for minutes or hours. Meanwhile:

- Lan's session expires or Lan logs out.
- Bình's membership in North is removed, role downgraded, or D42 ACL revoked.
- Tenant North is suspended.
- D42 changes owner, classification, or becomes archived.
- A support ticket expires; a service/workload identity is disabled.
- The session security epoch increments due to account lock or incident.

**Never maintain an immutable `isAuthorized=true` flag after handshake.** When messages arrive, revalidate per freshness contract; when pushing data to sockets, check recipient authorization or enforce **subscription invalidation with clear guarantees**. If policy requires immediate revocation, long token TTLs or 10-minute caches are insufficient.

### Token/Session Renewal While a Socket Is Open

With **cookie-based sessions**, an HTTP request refreshing the cookie **does not automatically update** an already-open WebSocket's `ConnectionContext`. If the session changes actor, epoch, or tenant, never silently bind the new identity to the old socket. A simpler pattern is **closing and reconnecting**, authenticating fresh and re-subscribing to still-permitted resources.

If a product implements **in-socket reauthentication** via a special message, build a dedicated state machine: verify fresh proof from IdP/AS, audience, and anti-replay; pause all subscriptions/pushes during reauth; forbid arbitrary `actorId`/`tenantId`/`sessionId` swaps; reset or reauthorize every subscription before resuming. Token refresh **never extends permissions** past the original session/grant limits. For sensitive data, reconnecting with a fresh handshake is easier to verify than swapping identities mid-connection.

### Defining Three Time Scopes

```text
connectionLifetime
  = <= auth session / credential / policy lifetime

subscriptionLifetime
  = <= connectionLifetime
    AND membership/object/ACL remain valid

messagePermission
  = PERMIT at action processing time with valid facts
```

This is a mental model, not a substitute for boolean checks, expiry, security epochs, and revalidation. An open TCP/WebSocket connection **does not mean continued permission to receive events**.

## 7. Actions Must Be Defined by WebSocket Business Semantics

Illustrative actions:

| Message/event | Server action | Required conditions |
| --- | --- | --- |
| `document.subscribe` | `document:subscribe` | Tenant scope and **read** permission on exact document |
| `document.unsubscribe` | `document:unsubscribe` | Remove only subscriptions owned by current socket |
| `document.comment.create` | `document:comment:create` | Tenant scope, editor role, owner/editor ACL, and status |
| `document.presence.subscribe` | `document:presence:read` | Presence-viewing right, possibly narrower than reading document |
| `document.typing` | `document:typing:send` | Interaction/presence permission per policy, rate limit |
| `admin.broadcast` | `tenant:announcement:send` | Dedicated admin permission, never inferred from `document:subscribe` |
| `document.owner.transfer` | `document:owner:transfer` | Special workflow; never via comment/update |

**Subscription does not imply write permission.** Bình can read D42 via ACL yet still cannot post comments or edit content as a mere viewer. Conversely, a service permitted to publish technical messages onto a bus must not decide on the actor's behalf by skipping the PEP.

**Never let clients supply arbitrary action names** (like `{"action":"document:read"}`) mapped straight into privileged handlers. The server parses `type` from an **allowlisted enum**, assigns the sole corresponding action, and rejects unknown types.

## 8. Tenant, Document, and Room/Channel IDs Are Selectors, Not Permissions

Libraries like Socket.IO offer **rooms**; raw WebSockets do not standardize rooms, though apps commonly map connections ↔ subscriptions or Redis/pubsub channels.

```text
Unsafe:
  client.joinRoom("tenant:South:document:D99")
  server.rooms.join(clientProvidedRoom)

Safer:
  actor = identityFromVerifiedSession(socket)
  document = loadDocument(id="D42", tenant="North")
  authorize(actor, "document:subscribe", document, context)
  if PERMIT:
      server joins an internally constructed channel for D42@North
```

If document IDs can collide across tenants, a room key using only `documentId` can mix data. Use unambiguous internal namespaces combining **tenant + resource type + resource ID**, never accepting client-supplied room names as approved permissions.

**Important:** Constructing room keys after `PERMIT` only secures **joining**; if permissions are revoked later, the socket may still sit in the room and receive fan-out. Enforce invalidation or per-event permission checks at delivery.

### Cross-Tenant and Object Access Controls

| Attempt | Outcome per example policy |
| --- | --- |
| Bình viewer North subscribes to shared D42 | May `PERMIT` |
| Bình viewer North subscribes to private D43 | `DENY`, even in same tenant |
| Bình subscribes to D99 in South | `DENY` lacking South membership/permission |
| Bình learns room name from Lan's message | Cannot join room independently |
| Client changes `tenantId` from North to South in payload | Cannot borrow North role/ACL |
| Socket belongs to one tenant yet joins unscoped room | Broken design, cross-tenant leak risk |

## 9. Secure Flow: Handshake, Subscribe, Publish, and Delivery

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
    PDP-->>WS: PERMIT if reader/owner/editor
    WS->>WS: Store subscription server-side
    B->>WS: comment.create North/D42
    WS->>PDP: document:comment:create(Bình,D42)
    PDP-->>WS: DENY if viewer
    WS-->>B: error: forbidden; DB untouched
    BUS->>WS: D42 changed (backend event)
    WS->>PDP: Revalidate recipient Bình + subscription
    PDP-->>WS: PERMIT/DENY
    WS-->>B: Push only permitted projection if PERMIT
```

**Do not check only at subscribe:** permissions can disappear between subscribing and bus delivery; a safe push model either **re-evaluates recipients at send time** or enforces strong invalidation with a tested freshness contract.

## 10. PEP/PDP/PIP/PAP in WebSockets

| Role | Example in realtime systems |
| --- | --- |
| **Handshake PEP** | Blocks Upgrade if session/cookie/token or Origin is invalid |
| **Message PEP** | Blocks `subscribe`, `comment`, `admin.broadcast` prior to execution |
| **Outbound PEP** | Pushes events only to sockets with currently valid permissions |
| **PDP** | Decides by actor/action/document/tenant/context, deny by default |
| **PIP** | Membership, role, ACL, owner, session epoch, tenant status, resource state |
| **PAP** | Defines policy versions, role→permission, action allowlists, revocation/consistency policy |

**Separate authentication from permission decisions:** `authenticatedSocket.actorId` identifies the caller, whereas only `PDP(tenant, action, document)` can issue `PERMIT`. The PEP must enforce the result, never merely log and proceed.

## 11. TypeScript Fact Model for Realtime

The next example focuses on two actions:

- `document:subscribe`: read realtime events for a document when the actor has owner/reader/editor ACL.
- `document:comment:create`: create a comment when the actor holds the `editor` role in the tenant and is owner or in the editor ACL.

This is an **illustrative policy**; another product might let viewers comment or enforce distinct workflows for restricted documents. What is mandatory is an **explicit, testable policy**.

### 11.1. Types and Verified Facts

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
  connectionId: string;      // Server-generated, never from client.
  verifiedActorId: string;   // From session verifier at handshake.
  sessionId: string;
  sessionEpoch: number;
  tenantId: string;          // Route-selected, membership checked at start.
  audience: "document-realtime";
  origin: string;            // Checked against allowlist at Upgrade.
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
  action: Action;            // Server-assigned from parsed type.
  tenantId: string;          // Parsed; checked against conn.tenantId.
  documentId: string;
  nowMs: number;             // Trusted server clock.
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

**Types do not validate runtime data by themselves.** `AuthSession` and actors must come from authoritative identity/session stores; `Membership` from PIP; `DocumentResource` from DB; `ConnectionContext` created by the server. Never accept client-submitted objects resembling these types over the Internet.

### 11.2. Never Grant Global Permissions to a Connection

Binding a connection to **one tenant** narrows blast radius. To switch tenants, clients may need to open a new connection via the new tenant's route and pass membership checks for that tenant. If a product allows multi-tenant sockets, every subscription/message must still evaluate **per-tenant scope**, never relying on a global `isAdmin` role.

In the code below, only events belonging to `connection.tenantId` are evaluated. Handshake-verified `origin` provides **defense in depth** for cookie-based browser access, not an identity token.

## 12. TypeScript PDP: Every Operation Must Be Authorized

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

### Interpreting PDP Outcomes Correctly

| Scenario | Outcome |
| --- | --- |
| Bình has D42 reader ACL, viewer@North, active session | `document:subscribe` may `PERMIT` |
| Bình is only viewer@North with D42 reader ACL, sends comment | `DENY` |
| Lan editor@North, owner D42, sends comment | May `PERMIT` |
| Bình knows D43 but lacks ACL | `DENY` despite same tenant |
| Hòa editor@South, targets D42@North | `DENY` |
| Session revoked even while D42 ACL remains | `DENY` |
| D42 archived/restricted | `DENY` per demo policy |
| PIP/DB returns null or errors | Never produces `PERMIT` |

**Example limitation:** the PDP performs no network I/O, does not manage sockets, writes nothing to DB, and does not verify session cookies itself. It only decides from **trusted facts**. A `PERMIT` response does not guarantee permissions won't change after check time; the PEP needs consistency/revalidation at subscription, commit, and send time.

## 13. Handshake PEP: Checking Origin, Authenticating Actor, and Limiting Connections

An endpoint `wss://app.example.test/tenants/North/realtime` uses session cookies as the illustrative mechanism. The browser API attaches cookies when cookie policy permits. Origin must match the configured origin, rejecting wildcards.

```ts
// PSEUDOCODE styled like Node HTTP Upgrade + ws.
// Not a standalone program: helpers and socket server undeclared.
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
    // Compare normalized origin (scheme/host/port), not suffix match.
    return ALLOWED_BROWSER_ORIGINS.has(parsed.origin);
  } catch {
    return false;
  }
}

async function onHttpUpgrade(req, networkSocket, head) {
  // Helpers cover TLS/trusted-proxy/Host policies and rate limits.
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
    // Mandatory session cookie check: signature/session store/expiry.
    // Cookie is not permission on any specific document.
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

  // Must block unverified handshakes; never auto-join rooms.
  // Helpers must cap max sockets / principal, idle/ping, message size.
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

**Implementation note:** `URL` is a standard Node/browser runtime API, yet `parseRealtimeUpgradeRouteStrict` must check supported paths strictly and reject arbitrary URLs/queries. Proxies must authenticate `X-Forwarded-*` sources; never trust Internet-supplied forwarded headers for scheme/host. With TLS termination at a gateway, the backend must verify the **trusted proxy channel** rather than relying solely on `req.socket.encrypted`.

**Safety under latency:** verifying sessions and memberships takes time. Cap **pending upgrades, timeouts, and payload/header sizes**, tearing down sockets on client disconnect or verification error. If permissions are revoked mid-Upgrade, contracts must define epoch/revalidation before accepting or handling the first message; stale snapshots do not guarantee instant revocation.

**Never auto-join a "tenant room"** broadcasting all sensitive events merely because the actor is a member. Joining each resource/subscription still requires an object-level PDP.

## 14. Message Parser: Never Let Users Choose Actions

Design a small, explicit protocol:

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

// PSEUDOCODE: strict parser validates decoded UTF-8/JSON and every field.
function parseRealtimeMessageStrict(
  raw: unknown
): { ok: true; value: ClientRealtimeMessage } |
   { ok: false; reason: string } {
  // 1. Accept only text WebSocket frames <= 16 KiB.
  // 2. JSON object, not null/array, no duplicate keys.
  // 3. type must be one of the 3 defined literal types.
  // 4. requestId/tenantId/documentId have explicit format + length bounds.
  // 5. For comment: text <= 2000 chars, valid clientMessageId.
  // 6. Reject unknown fields like actorId, role, ownerId, isAdmin,
  //    channelName, recipients, action, eventType, tenantOverride.
  // 7. On parser/decoder error: return {ok:false}, zero side effects.
  return trustedRealtimeSchemaParser.parse(raw);
}
```

**TypeScript types are not runtime validators.** Enforce real schema validation (and frame-size caps right at the WebSocket library/proxy) to prevent memory/CPU abuse before JSON parsing. If a JSON parser resolves duplicate keys via last-wins, reject duplicates at the parsing layer or enforce a canonical contract to avoid field confusion.

For `type="document.comment.create"`, the server assigns `action="document:comment:create"`. If a client sends `{"type":"document.subscribe","action":"document:owner:transfer"}`, reject the forbidden field rather than honoring body-supplied actions.

## 15. Message PEP: Fetching Facts for the Exact Socket, Tenant, and Document

```ts
// PSEUDOCODE: helper names represent contracts to implement.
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
  // Use trusted sources; never load session/membership from message body.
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

**`Promise.all` does not make separate fact stores atomically consistent.** If a membership or ACL is revoked during parallel reads, snapshots can come from slightly different times. For sensitive actions or strict revocation requirements, perform **rechecks/epoch/CAS at write time or prior to sending data**.

### Distinguishing Errors

- **PDP `DENY`:** create no subscription/comment; return a generic `FORBIDDEN` error event and audit the internal reason.
- **PIP/DB timeout:** never `PERMIT`; return a safe service error or close the socket per policy.
- **Malformed message schema:** never call PIP/PDP on a client-fabricated action; return `INVALID_MESSAGE` or close the connection on abuse.
- **Session expired/revoked:** reject and proactively close the socket after cleanup; an existing TCP connection grants zero rights.

## 16. Subscribe and Unsubscribe: Server-Side Recipient Management

```ts
// Socket/subscriptionStore APIs are pseudocode.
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

  // Create internal subscription only after PERMIT.
  // Bind connectionId, tenantId, documentId, actorId, and versions.
  // Helper rechecks permission/epoch at creation if policy requires.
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
    // Never emit fake ACK; backend needs transaction/rollback so
    // storage errors never leave an unauthorized subscription behind.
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
  // Must never delete another socket's/user's subscription.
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

**Distinguishing unsubscribe from revocation:** an actor may unsubscribe from their **own socket's** subscription without still holding read permission on the object; this aids cleanup even after losing access. Never allow `unsubscribe` to remove another user's room/subscription, cross tenants, or alter DB ACLs.

**Never embed history/snapshots inside subscribe ACKs** without enforcing object/field policies; ACKs should simply confirm status. If joining a room also sends a snapshot, ensure **both the snapshot and subsequent events** are authorized and properly ordered.

## 17. Publish/Comment: Authorizing Before Write and at Commit Time

A comment request:

```json
{
  "type": "document.comment.create",
  "requestId": "req-42",
  "clientMessageId": "cm-017",
  "tenantId": "North",
  "documentId": "D42",
  "text": "Reviewed the description section"
}
```

**Bình cannot post comments** merely because he subscribed to D42. The viewer role with reader ACL satisfies only `document:subscribe`, not `document:comment:create`.

```ts
// PSEUDOCODE; transaction helper must be implemented for real.
async function createDocumentComment(socket, conn, message) {
  // 1. Parser already bounded text/clientMessageId and rejected extra fields.
  // 2. actorId always comes from conn, never from message.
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
    // Inside transaction helper: lock/conditionally verify tenant/doc,
    // actor membership, owner/editor ACL, doc status/version,
    // session status/epoch still valid per consistency contract.
    // INSERT comment only after commit-time reauthorization.
    // INSERT comment + audit/outbox in the same transaction.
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

    // ACK post-commit; never push bus events directly pre-commit.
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

**This is a contract example**, not a DB-backed implementation. `createCommentWithAuthorizationRecheck` must re-verify key facts at write time; **passing expected versions alone does not prove reauthorization**. When the session store, membership PIP, document DB, and outbox sit across separate systems, a single DB transaction cannot provide global atomicity; use authorization epochs, authoritative source checks, and explicit consistency design.

### Illustrative SQL Transaction

```sql
BEGIN;

-- Load document in right tenant; lock to verify current ACL/owner/status.
SELECT id, tenant_id, owner_id, status, version
FROM documents
WHERE id = :document_id
  AND tenant_id = :tenant_id
FOR UPDATE;

-- Service reauthorizes actor/session/role/ACL within a transaction
-- protocol providing guaranteed freshness (details depend on architecture).
-- Never rely solely on clientMessageId, body roles, or stale tokens.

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

This is a **sequence skeleton**, not standalone runnable code, and does not itself show the application-level reauthorization/guard step prior to `INSERT`. If permission/ACL/version checks fail, **ROLLBACK** and **never insert the comment or outbox record**. Add a uniqueness constraint on `(actor, tenant, document, clientMessageId)` or a suitable fingerprint to prevent duplicates on client retries; policy must bound idempotency scope and TTL.

**Text is untrusted input**: cap length, handle encoding, escape/render safely against stored XSS on clients, govern mentions/URLs/file attachments, and never log raw secrets. XSS can hijack sessions or open authenticated sockets, undermining authorization.

## 18. Outbound Authorization: Fan-Out Is Where Leaks Happen Easily

Many systems check only `subscribe` and `publish`, and then do:

```ts
// WRONG: permission changes may occur after joining the room.
const room = "tenant:North:document:D42";
roomManager.broadcast(room, fullDocumentRow);
```

Risks:

- Bình's D42 ACL was revoked while his socket remains in the room.
- Lan has permission for sensitive fields while Bình sees only metadata; `fullDocumentRow` leaks PII/secrets.
- Room caches mix `tenantId` or the message bus accepts untrusted resource IDs.
- An event originating in tenant South is misrouted into North.
- A subscription lingers after the session closes or socket disconnects.

### Safe Delivery Strategy

1. Consume **trusted source events** from transactional outboxes/domain services with valid tenant/resource/sequence; never trust bus payloads from arbitrary producers.
2. Read subscribers from a **scoped server-side subscription store**, never client-provided recipients.
3. Before sending to **each socket**, verify that session, tenant, membership, object ACL, and subscribe rights remain valid (or enforce **invalidation/leases with guaranteed freshness** meeting requirements).
4. Compute **per-recipient projections**, never reusing sensitive responses built for another actor.
5. Without `PERMIT`, **send nothing**, remove the stale subscription, and consider closing the socket if the session is invalid.
6. Apply queue/backpressure limits, bounded buffers, and rate limits; never let slow subscribers hold sensitive data queued indefinitely.

```ts
// PSEUDOCODE: fan-out consuming events from verified internal source.
async function deliverDocumentEvent(trustedEvent) {
  const e = await verifyAndLoadCommittedDocumentEvent(trustedEvent);
  if (!e || e.eventType !== "document.comment.created") {
    return; // Ignore unknown event types or sources.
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

      // Never take fullDocumentRow/event payload from publisher directly.
      // Load projection from trusted store per recipient's permissions.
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
      // Never send event when PIP/PDP/DB cannot verify.
    }
  }
}
```

**Limitations of the illustrative code:** `loadAuthorizedEventProjection` must genuinely enforce permissions/fields when reading data, and `sendWithBoundedQueue` must handle revocations occurring between enqueue and network flush. Calling the PDP and pushing onto an async queue does not guarantee **zero frames leave the server after a committed revocation**. When strictness demands it, drop queued frames upon revocation, recheck versions/epochs right before flushing, close subscriptions, and publish the effective cutoff.

**Sent data cannot be recalled.** Revocation can only block subsequent reads/deliveries per contract; events delivered to the client prior to revocation cannot be "unsent" by removing the room afterward.

## 19. Revocation and Long-Lived Connection Lifecycles

| Event | Required outcome |
| --- | --- |
| User logs out or server session revoked | Accept no new messages, push no events; clean up subscriptions/close |
| User account disabled | Never `PERMIT` even if WebSocket stays open |
| North membership revoked | No further subscribe/publish in North; drop existing subscriptions |
| D42 ACL deleted | Receive no D42 events and perform no D42 operations |
| D42 archived/restricted | Matching actions denied, rooms cleaned up |
| Tenant North suspended | Block all operations lacking policy exceptions |
| Session `securityEpoch` incremented | Connection contexts bound to older epochs become invalid |
| Bình role viewer → editor | Do not auto-enable comments if other token/session scopes restrict; PDP re-evaluates |
| Tenant switch in UI | Do not reuse North permissions for South; create new context/reauthorize |
| Socket disconnected | Server cleans up subscriptions and socket state, preventing ghost rooms |

### Supporting Mechanisms

**Connection expiry:** the server stores `session.expiresAtMs` and runs timers/heartbeats/ticks to proactively close connections near deadlines. **Timers do not replace per-message revalidation**, because timers can fire late under heavy load or across node restarts.

**Revocation events:** IAM/PIP can emit revocation messages so WS nodes leave rooms and close sessions. **Event bus lag** creates a staleness window; for sensitive data, enforce online checks or strong epoch/lease validation at send time.

**Periodic reauthorization:** useful for sparse pushes or long sessions to catch changed grants; **does not replace** checks on sensitive actions. Frequency is a risk decision that must be tested.

**Reconnect:** a new TCP socket must run a fresh handshake and policy check—never copy `isAuthorized` or room lists from the old socket without revalidating.

### Example Invalidation on Revocation

```ts
// PSEUDOCODE: verified revocation event from IAM/DB.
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

**WebSocket close code `1008`** can signal policy violations; keep close reasons concise and never leak resource/tenant/private ACL details. For dependency/server failures, use an appropriate contract code (such as `1011` for server errors). `1006` is reserved for observing abnormal closures and must **never be sent** in a close frame.

## 20. Rate Limiting, Backpressure, and Protocol Controls

Authorization protects **who may do what**; availability controls cap **how much and how fast**. Because WebSockets are long-lived, one actor could hold many sockets, spam messages, join excessive rooms, or grow memory queues unboundedly.

| Threat | Appropriate control |
| --- | --- |
| Opening thousands of concurrent handshakes | Limit per IP/client/session/tenant, pending-upgrade timeouts |
| Sending huge JSON or fragmented frames | Cap decoded/decompressed sizes, frame/message limits |
| Compression bombs | Disable/limit `permessage-deflate` per risk; enforce post-decompression size caps |
| Sending thousands of `subscribe` messages | Quotas on subscriptions per socket/tenant; check permissions before adding |
| Comment spamming | Rate limits per actor/tenant/document, anti-abuse, idempotency |
| WebSocket reconnect storms | Client exponential backoff; server rate limits and auth rechecks |
| Slow subscribers | Bounded send queues, drop/close per policy, never buffer unboundedly |
| Ping/pong keeping permissions alive forever | Ping measures liveness only, never refreshes sessions/authorization |
| Many events hitting same document | Authenticated, scoped sequence/version/replay cursors |

**Rate limiting does not replace authorization.** A client permitted to subscribe to D42 once must not abuse rate-limit gaps to bypass D43's ACL. Meanwhile, an authorized actor can still cause DoS if the backend lacks payload size and rate bounds.

**Message formats:** when supporting binary frames, file uploads, or compression, add dedicated protocol validators/allowlists. Never blindly parse binary bytes as JSON or rely on `Content-Type` (WebSocket messages lack HTTP request `Content-Type` headers).

## 21. Distributed Systems: Rooms/Pubsub Are Not Permission Databases

In production, WebSockets typically run across multiple instances:

```mermaid
flowchart TD
    B1[Bình's Browser] --> WS1[WS Node 1]
    B2[Lan's Browser] --> WS2[WS Node 2]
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

**Never treat Redis pub/sub, Kafka topics, or socket rooms as a permission system.** Messaging systems transport events, while PEP/PDP must govern who may receive which event.

- **Partition keys:** namespace by tenant + resource type + resource ID plus appropriate authorization context. Prevent key collisions when IDs repeat across tenants.
- **Trusted producers:** verify producer/workload identity and schema; topics outside the trust boundary cannot assert authorized events.
- **Replay:** if clients request missed events from a `cursor/offset`, authorize historical data just like regular reads; cursors are not capabilities to read arbitrary events.
- **Deduplication:** event buses can deliver at-least-once; use `eventId`/versions and prevent duplicate side-effect processing.
- **Ordering:** per-document sequence may matter; reconnect/replay must preserve tenant and policy bounds without emitting cross-tenant history.
- **Offline queues:** never buffer private messages indefinitely and flush upon reconnect without rechecking permissions at delivery time.
- **Fan-out consistency:** if multiple nodes receive revocation events at slightly different times, explicitly document the staleness window and enforce stricter checks for sensitive data.

### Private Messages, Presence, and Notifications

Not all events share document permissions. `user.online`, `typing`, `read-receipt`, and `participant-joined` can leak identity, activity times, or project structure.

**Example:** Bình can read D42's content while policy forbids revealing **who else is viewing** D42. Then `document:subscribe` does not grant `document:presence:read`. Presence events require their own action, audience, recipient ACL, and minimal payload.

For direct messages, the server must verify **sender may message recipient**, **recipient may receive**, block/membership/conversation status, and field projections—never trusting a client-sent `socketId` to message arbitrary users.

## 22. Error Protocols and Safe Connection Closure

During HTTP Upgrade, return standard HTTP errors and **do not** upgrade to WebSocket:

| Handshake case | Response |
| --- | --- |
| Origin not on browser allowlist | HTTP `403`; do not upgrade |
| Missing/invalid session/cookie | HTTP `401`; do not upgrade |
| No membership in target tenant | HTTP `403`/`404` per contract; do not upgrade |
| Trusted verifier/PIP unavailable | HTTP `503`; fail closed |
| Rate/connection limit exceeded | HTTP `429`/`503` per policy; allocate no further resources |
| Invalid route/Host | HTTP `400`/`404`; create no socket |

Post-handshake, there are no per-frame HTTP responses. Define a **protocol error event** carrying `requestId` and a safe code:

```json
{
  "type": "error",
  "requestId": "req-42",
  "code": "FORBIDDEN"
}
```

Never return `ownerId`, `readers`, membership details, approvals, policy expressions, or cross-tenant document existence. On session expiry/revocation, close sockets with `1008` (Policy Violation) and clean up subscriptions; on server errors, close with `1011`. Error names/codes are **application contracts**, not mandatory WebSocket standards.

**Avoiding enumeration:** if a client queries private D43, returning `DOCUMENT_NOT_FOUND` vs. `FORBIDDEN` can reveal object existence. Use generic error codes externally while keeping detailed reasons in protected audits. Safe responses depend on the threat model, yet must never return unauthorized data.

## 23. Auditing WebSockets: Connections, Operations, and Delivery Outcomes

Long-lived WebSockets require **multi-stage auditing**, not just `connection opened`:

| Event | Minimum metadata | Why |
| --- | --- | --- |
| `ws.connection.accepted` | actorId, sessionId fingerprint, tenant, origin, connectionId, issuedAt | Who connected and from where |
| `ws.connection.denied` | origin category, reason, requestId, safe network/rate metadata | Detect CSWSH and probing |
| `ws.subscription.allowed/denied` | actor, tenant, document, action, decision, policyVersion | Trace which rooms/records were subscribed |
| `ws.message.allowed/denied` | actor, action, target, requestId, reason | Detect BOLA/BFLA |
| `ws.comment.committed` | serverCommentId, actor, document, tenant, transaction/eventId | Separate PERMIT from commit |
| `ws.delivery.sent/blocked` | recipient, eventId, tenant/document, permission version, outcome | Track per-recipient pushes |
| `ws.subscription.revoked` | actor, resource, epoch/revocation reason | Permissions changed |
| `ws.connection.closed` | connectionId, actor, code, reason category | Why it terminated |

**Never log** raw cookies, Authorization tokens, one-time tickets, full comments/documents, private presence data, or unneeded message bodies. Event payloads may contain PII or accidentally pasted credentials; minimize/redact across tracing and error logs.

Audits should record:

- **Real actor** (server-verified) and workload when workers act for users—never spoofed `authorId` from JSON.
- Real **tenant/action/resource**, not just room names.
- **Decision** (PERMIT/DENY) separated from **execution outcome** (`committed`, `not-sent`, `sent`, `failed`).
- **Policy version, membership/ACL version, or authorization epoch** where available to investigate stale permissions.
- Normalized **correlation IDs**: `connectionId`, `requestId`, `eventId`, `clientMessageId`.

If the `PDP PERMIT` succeeds yet the comment insert rolls back or outbound send fails, never misreport the outcome as `comment committed` or `delivered`. For critical events, DB comments and audit/outbox writes should share a transaction; asynchronous audit shipping can lag and needs monitoring and reconciliation.

## 24. WebSocket-Specific Authorization Anti-Patterns

| Flawed design | Consequence | Fix |
| --- | --- | --- |
| Checking cookie/JWT only at handshake | Stale permissions live for socket lifetime | Revalidate messages/subscriptions/deliveries and revoke |
| Omitting Origin check with cookie auth | CSWSH from cross-origin browsers | Origin allowlist + session/CSRF defense |
| Relying on HTTP CORS config as WS proof | WebSocket upgrade lacks XHR preflight protection | Validate Origin at handshake |
| Treating valid Origin as authentication | Non-browser clients spoof Origin | Dedicated session/token verifier |
| Trusting message-supplied `userId`/`role` | Impersonation/escalation | Principal from verified connection context |
| Accepting client-chosen `roomId` | Joining private/cross-tenant rooms | Scoped lookup + PDP, then internal room key |
| Subscription permission equals publish permission | Viewer posts comments unlawfully | Separate actions and role/object permissions |
| Global `isAdmin` on socket | North admin modifies South | Per-tenant/action/resource membership checks |
| Room key is `documentId` alone | Colliding IDs mix across tenants | Namespace tenant + type + resource |
| Checking ACL at join, not push | Revoked user keeps receiving events | Recipient PEP or guaranteed invalidation |
| `broadcast(room, fullEntity)` | Sensitive fields leaked to viewers | Per-recipient authorized projection |
| Publishing to event bus pre-DB commit | Consumers see events for rolled-back writes | Transactional outbox |
| Worker trusts arbitrary event sources | Dispatches forged or cross-tenant events | Authenticate producers, schemas, and domain events |
| Caching `getAuthorized=true` forever | Stale memberships/ACLs | Scoped caches + epoch/expiry/revalidation |
| Passing tokens/cookies in URL query | Credentials exposed in logs | Secure cookies or short-lived one-time tickets |
| Auth-first socket receives room events pre-auth | Private pushes leaked | Pending state receives no data |
| Ping/pong refreshes security session | Keeps expired permissions alive | Ping checks liveness only, never grants access |
| WebSocket parser accepts unbounded JSON | Memory/CPU DoS | Strict schemas, max payload/frames/backpressure |
| Unsubscribe takes arbitrary `connectionId` | Drops another user's subscriptions | Remove only current socket's subscriptions |
| Enforcing authz on HTTP REST while GraphQL/WS skips | BFLA on realtime endpoints | Shared service-level PEP |
| Reconnect auto-restores old socket's rooms | Stale privileges post-logout/revoke | Fresh auth + reauthorize subscriptions |
| Presence/typing broadcast across whole tenant | Leaks activity/identities | Separate presence action/recipient permissions |
| Returning `403` after INSERT/comment/broadcast | Unauthorized side effects | Authorize beforehand and rollback/guard |

**Architectural question:** After Bình loses read access to D42, does he still receive `document.changed` or `comment.preview` simply because his socket remains open? If yes, handshake authorization is insufficient.

## 25. WebSocket Authorization Test Matrix

**Fixtures:** Lan active, `editor@North`, owns D42 with editor ACL on D42. Bình active, `viewer@North` with reader ACL on D42, no ACL on D43. Minh owns D43@North. Hòa active, `editor@South` and owns D99@South. North/South tenants active, documents `status=active/classification=standard`, sessions valid unless noted. Browser WebSocket endpoint `wss://app.example.test/tenants/North/realtime` allows only Origin `https://app.example.test` with verified session cookies; server binds sockets to one tenant with per-message PDP. Every negative case must assert **zero unauthorized data/events/side effects**.

| Case | Scenario | Expected outcome |
| --- | --- | --- |
| 1 | Bình handshakes North with valid cookie + Origin + membership | Accepts connection; does not auto-subscribe D42 |
| 2 | Bình subscribes D42 with active session | `PERMIT`, internal subscription bound to actor/North/D42 |
| 3 | Bình subscribes private D43 in North | `DENY`, receives no D43 events |
| 4 | Bình subscribes D99 in South on North socket | `DENY` due to tenant mismatch |
| 5 | Hòa South editor uses North socket / South role | `DENY` without North membership |
| 6 | Bình uses room key learned from Lan to join D43 | Gains no access via room key |
| 7 | Bình sends comment to D42 as viewer | `DENY`, DB inserts nothing |
| 8 | Lan editor/owner of D42 sends valid comment | Commits with audit/outbox |
| 9 | Lan sends `type=document.subscribe` with `action=owner.transfer` | Rejects unknown field; owner unchanged |
| 10 | Bình sends message with `role=editor` or `actorId=Lan` | Rejected; principal stays Bình |
| 11 | User opens socket without session cookie | HTTP `401`, no upgrade |
| 12 | Forged cookie / invalid signature | Rejected before upgrade |
| 13 | Valid session cookie, North membership revoked | Reject handshake or deny operations; zero permissions |
| 14 | Cookie auth from Origin `https://malicious.example` | Handshake rejected, mitigates CSWSH |
| 15 | Origin `https://app.example.test.evil.example` | Rejected, no suffix match |
| 16 | Origin `http://app.example.test` vs. HTTPS allowlist | Rejected |
| 17 | Missing Origin on browser cookie endpoint | Rejected per endpoint policy |
| 18 | Non-browser client spoofs allowed Origin with no credentials | Rejected; Origin is not authentication |
| 19 | Server configures HTTP CORS without WS Origin check | Fails CSWSH requirement |
| 20 | Untrusted TLS/Host/proxy context | Does not accept self-declared forwarded headers |
| 21 | Browser tries unsupported custom `Authorization` header | Do not rely on absent browser capability |
| 22 | Token in query URL gets logged | Fails secrecy requirement; use safer auth model |
| 23 | Auth-first socket sends subscribe before `auth` | Rejected; no private events sent |
| 24 | Auth-first hangs indefinitely with no rate limit | Fails; needs pending-auth timeout/quota |
| 25 | Bình's session expires while socket stays open | Blocks new messages/deliveries; closes/cleans up |
| 26 | Bình's security epoch increments post-revocation | Old-epoch socket rejected |
| 27 | Bình unsubscribes own socket from D42 | Removes own subscription; does not alter ACL |
| 28 | Bình sends unsubscribe with Lan's `connectionId` | Does not drop Lan's subscription |
| 29 | Bình's D42 ACL revoked post-subscribe | Stops receiving D42 events per consistency contract |
| 30 | Bình's North membership removed post-subscribe | Neither receives nor publishes in North |
| 31 | Tenant North suspended | Operations/deliveries denied per policy |
| 32 | D42 archived or restricted | Further subscribe/comment denied per demo policy |
| 33 | D42 owner/ACL changes mid-comment | Transaction recheck or conflict; no unauthorized write |
| 34 | Comment inserted yet outbox insert fails | Rolls back if transactional and audit mandatory |
| 35 | Event published pre-DB commit then rolled back | Fails, phantom event |
| 36 | Client retries same `clientMessageId` after lost ACK | Does not duplicate comment beyond idempotency contract |
| 37 | Client sends oversized comment text | Frame/message rejected, no write |
| 38 | Client sends malformed/null/array JSON | Safely rejected, no action called |
| 39 | Client sends un-allowlisted type | Rejected, no arbitrary handler dispatch |
| 40 | Duplicate keys/encoded payload causes parser confusion | Rejected or canonicalized per contract; no bypass |
| 41 | One actor opens 100,000 subscriptions | Quotas/rate limits/backpressure block abuse |
| 42 | Compressed message exceeds limit post-decompression | Blocked without exhausting memory |
| 43 | Client sends steady pings after auth session expires | Pings never extend permissions |
| 44 | Client disconnects abruptly | Cleans up socket/subscriptions, no ghost rooms |
| 45 | Reconnect after logout; client attempts restoring D42 room | Never restores without re-verifying |
| 46 | Event bus receives `tenantId=South` from untrusted publisher | Never fans out cross-tenant |
| 47 | D42 event pushed to revoked Bình | Fails; recipient check/invalidation required |
| 48 | D42 event pushes secret-laden `fullDocumentRow` to viewer Bình | Fails; per-recipient projection required |
| 49 | WS node 1 revokes, WS node 2 lags invalidation | Staleness window must match contract; never claim instant |
| 50 | D42 subscription misused to receive D43 events | Fails; bind resource ID/type |
| 51 | Room key uses `documentId` only, colliding across North/South | Fails; requires namespacing and tenant check |
| 52 | Slow client grows outbound queue unboundedly | Bounded queue, drops/closes per policy |
| 53 | Others' presence pushed when Bình lacks presence rights | Fails; separate `presence:read` action |
| 54 | WebSocket comment saved with body-claimed author | Fails; actor must come from session |
| 55 | PIP/DB times out at subscribe | Never `PERMIT`, adds no subscription |
| 56 | PIP times out during fan-out | Suppresses unverified event |
| 57 | PIP times out during comment commit | Writes neither comment nor outbox |
| 58 | API sends `COMMENT_COMMITTED` ACK pre-DB commit then DB fails | Fails; ACK only post-commit |
| 59 | HTTP REST blocks comment while WS comment bypasses policy | Fails; service authorization must be consistent |
| 60 | D42 replay cursor used to fetch D43 history | `DENY`; cursor is not capability |
| 61 | Server audit log contains raw cookie/WS ticket | Fails, credential exposure |
| 62 | Subscribe `PERMIT` logged as `event delivered` when send fails | Fails, decision differs from execution outcome |
| 63 | WebSocket sends `1006` in close frame | Violates protocol; send valid close code |
| 64 | Another user uses Lan's `sessionId`/`connectionId` for stop/room ops | Cannot hijack/control Lan's socket via ID alone |

### Layered Testing Strategy

1. **Handshake/security:** exact-match Origin, cookie/token validation, SameSite/cross-site tests, TLS/trusted proxy, invalid Host, upgrade timeouts, and connection quotas.
2. **PDP unit:** actor/session/epoch, tenant membership, owner/ACL, object status, subscribe vs. comment, unknown actions, missing facts.
3. **Protocol integration:** real WebSocket frames, JSON parser/schema, binary/compression, IDs, duplicate fields, unauthorized rooms, ACKs/errors.
4. **Business DB:** comment transactions, CAS/rechecks on revocation, idempotency, rollbacks/outboxes, no write-on-deny.
5. **Fan-out/delivery:** event provenance, recipient revalidation, per-recipient field projections, revoked subscriptions, cross-tenant/pubsub.
6. **Concurrency:** role/ACL revocation between handshake-subscribe, subscribe-send, PDP-commit, and node invalidation; network disconnects/reconnects.
7. **Cross-entry:** REST, WebSockets, GraphQL, gRPC, queues/workers, and replay APIs must enforce equivalent authorization.
8. **Privacy/availability:** presence, typing/read receipts, 403 enumeration, rate limits, slow consumers, trace/log/secret exposure.

**Never stop at status codes or error frames.** For denied requests, observe **DB, outboxes, room lists, frames arriving at every socket, caches, and files/jobs**. A socket returning `FORBIDDEN` while still broadcasting forbidden content is a critical vulnerability.

## 26. Automating Tests by Invariants

### 26.1. Testing the PDP with an Implementation-Independent Oracle

Example test dataset where `makeTrustedRealtimeFixture` supplies principal/session/membership/tenant/document **from synthetic fixtures**, never self-declared message JSON:

```ts
// PSEUDOCODE unit test: helpers/assert must be implemented in test framework.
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

**Limitation:** PDP tests do not prove handshake, parser, room storage, transactions, or actual socket delivery work. Integration tests using two or more WebSocket clients against an independent DB and bus are required to observe each client's outbound events.

### 26.2. Two-Socket End-to-End Test

```text
Connection A: Lan@North, editor/owner of D42
Connection B: Bình@North, viewer/reader of D42

1. A and B complete handshake with valid Origin/cookies.
2. B subscribes D42 -> ACK SUBSCRIBED.
3. A sends valid comment -> DB comment + outbox commit.
4. B receives expected "document.comment.created" projection.
5. Admin revokes Bình's reader ACL on D42 and commits.
6. A sends a second comment.
7. B DOES NOT receive the second comment; subscription removed or denied.
8. B attempts to comment -> FORBIDDEN, DB untouched.
9. B reconnects -> D42 subscription is not auto-restored.
```

**Verify against DB and queues**, rather than waiting 100 ms and assuming no event arrived. Use test clocks/event barriers and confirm revocation takes effect per contract; negative delivery tests need clear observation windows and explicit system outcomes.

### 26.3. Property-Based / Metamorphic Invariants

- **Actor binding:** holding all other facts constant, changing `conn.verifiedActorId` to a principal mismatching session/actor → **never PERMIT**.
- **Tenant monotonicity:** changing `op.tenantId` or `doc.tenantId` outside the socket's tenant → never PERMIT.
- **Object isolation:** when Bình lacks D43 ACL, changing `documentId=D42` to `D43` never preserves PERMIT.
- **Action non-equivalence:** `PERMIT document:subscribe` never implies `PERMIT document:comment:create`.
- **Expiry/revocation:** `session.active=false`, epoch mismatch, expired membership, or suspended tenant → never PERMIT.
- **Field minimization:** adding a new field to entity/event schemas never exposes ungranted fields to viewers.
- **No write on deny:** any unauthorized comment request creates zero comment rows, outbox events, or committed ACKs.
- **No delivery on deny:** if a recipient lacks permission at send time, zero private events/frames leave after the guaranteed revocation point.
- **Room containment:** every internal subscription carries verified `connectionId + tenantId + documentId`; client strings never directly name privileged rooms.
- **Fail closed:** auth/session/PIP/PDP timeouts or exceptions when handling sensitive data never produce `PERMIT`.

Fuzz `Origin` with subdomains, default ports, punycode/case normalization, URLs with userinfo/paths, and malformed handshakes; fuzz payloads with duplicate JSON keys, deep nesting, long UTF-8, binary frames, compression, unknown message types, encoded tenant IDs, and spoofed `actorId`; fuzz concurrency between `subscribe` and ACL revocation, `publish` and document state changes, and `fan-out` and session expiry.

## 27. Case Study Exercise

A collaboration app has tenants North and South. Lan's D42 is in North; Bình may view D42 but cannot comment. Minh's D43 is also in North and private. Hòa's D99 is in South. Bình's WebSocket opens with a valid cookie and Origin `https://app.example.test`; the socket binds to North. Policy checks permissions on messages and during fan-out, never granting write access from subscribe.

Answer the following:

1. Bình opens a socket and sends `document.subscribe` for D42. What must be checked at handshake and on the message?
2. Bình changes `documentId` to D43 while staying in North. What happens?
3. Bình sends `{"type":"document.comment.create","documentId":"D42","role":"editor"}`.
4. A site `https://evil.example` attempts to open `wss://app.example.test/...` while the browser holds Bình's session cookie. What is the risk and what stops it?
5. Bình has subscribed to D42. Admin deletes Bình's reader ACL while the server has not yet removed him from the room. Lan posts a new comment on D42. Should it be pushed to Bình?
6. The bus sends an event with `tenantId=South`, `documentId=D99` to a North WS node; the message lacks producer authentication.
7. The WS node broadcasts `fullDocumentRow` containing tokens/PII to a room shared by Lan and Bình.
8. Bình logs out on the web, yet the socket stays open another 30 minutes. A heartbeat every 10 seconds keeps TCP active.
9. Bình is permitted to subscribe to D42, yet sends `unsubscribe` with Lan's `connectionId`.
10. A worker receives a queue job to send a D42 notification after Bình's North membership is revoked; the worker uses a high-privilege DB service account.
11. Lan's comment ACK is lost, so the client retries the same `clientMessageId`. How do we avoid creating duplicate comments?
12. When PIP times out during `fan-out`, should the backend push the event first and audit the error afterward?

**Reference Answers:**

| Question | Conclusion | Reason |
| --- | --- | --- |
| 1 | Handshake checks Origin/session/membership; message checks D42 action/ACL/tenant | Connection authentication does not replace object authorization |
| 2 | `DENY` | BOLA/IDOR; Bình lacks D43 permissions |
| 3 | Schema reject or `DENY` | Client-claimed roles carry zero weight; viewers cannot comment |
| 4 | CSWSH | Cookies can attach automatically; exact Origin allowlist and cookie/session/CSRF controls |
| 5 | **Must not send** past the contract revocation point | Stale room membership does not prove current read permission |
| 6 | Do not fan out | Event producer/source, tenant, and resource must be verified |
| 7 | Fails | Requires per-recipient projection, never broadcast confidential entities |
| 8 | Must not stay authorized | Ping/heartbeat does not override session auth expiry/revocation |
| 9 | Does not drop Lan's subscription | Only operate on current socket's state |
| 10 | Revalidate permission at execute/delivery | Service credentials never amplify user grants |
| 11 | Use scoped idempotency key and transaction/outbox | Retries do not duplicate side effects |
| 12 | **No** | Unverifiable PIP → never PERMIT, disclose no data |

### Extended Practice

Design `document.presence.subscribe` separately from `document.subscribe`. Presence payloads contain only `displayName`, online status, and coarsened activity timestamps. Specify: the new permission, how recipients are verified, tenant/field restrictions, event TTL, how to avoid leaking viewer counts on private documents, tests when ACLs are revoked, and how to prevent leaking presence via `list rooms`.

Another advanced exercise: provide a `cursor` so reconnecting clients receive missed events. Design cursor verification, **per-event/row** history read permissions, data retention bounds, and defenses against replaying events from another tenant's document.

## 28. Pre-Production WebSocket Authorization Checklist

- [ ] Define **trusted handshakes** with WSS/TLS, Host/proxy policy, Origin allowlist, and session/token verifier.
- [ ] For browser cookie auth, account for **CSWSH, SameSite, and CSRF**; never treat Origin as authentication.
- [ ] Never place long-lived bearer tokens in URLs/logs; one-time tickets (if used) must be short-lived and single-use.
- [ ] Actor/server session/epoch come from trusted sources; never read `userId`/`role` from messages.
- [ ] Sockets bind to the right tenant/audience with connection limits and bounded session lifetimes.
- [ ] Every `type` has a **server action mapping**; strict schema parsers and message-size/rate limits enforced.
- [ ] `subscribe` verifies actor/membership/object/tenant/ACL; clients cannot join arbitrary rooms.
- [ ] `publish/comment` verifies a **separate action** and reauthorizes at commit; never inferred from subscribe.
- [ ] `unsubscribe` removes only the current socket's subscription, never modifying ACLs or others' rooms.
- [ ] Queries/transactions enforce tenant+resource scope, optimistic/concurrency guards, and idempotency.
- [ ] Comments/events/outboxes commit together when atomic audit/delivery is required; ACKs follow commits.
- [ ] Bus producers are trusted, event schemas/tenants verified, raw client payloads never fanned out.
- [ ] **Outbound PEP** confirms recipient still holds permission and projects allowed fields at send time.
- [ ] Presence/typing/read receipts enforce distinct permissions and privacy rules.
- [ ] Role/ACL/tenant/session revocation invalidates subscriptions; expired sessions clean up and close.
- [ ] Reconnects/resubscribes/replays **re-authorize**, never restoring stale permissions.
- [ ] Cache/room/pubsub keys never mix principal/tenant/resource/action/version; verify TTLs.
- [ ] Backpressure and bounded queues enforced; never retain private messages unboundedly for slow/disconnected clients.
- [ ] Gateway and service-level WS PEPs guard direct paths too, not only REST middleware.
- [ ] Audit actor, tenant, document, action, decision, and **execution outcome** separately; never log credentials.
- [ ] Test CSWSH, BOLA, BFLA, cross-tenant, revoked subscribers, field leaks, concurrency, queues, and error paths.
- [ ] Negative tests verify **DB + event bus + per-socket outbound frames**, not merely error responses.

## 29. Key Takeaways

**WebSocket authorization must protect the entire connection lifecycle, not just the HTTP Upgrade.** Verifying sessions/tokens and checking Origin establishes initial trust, yet **every message** still requires PDP/PEP evaluation by **subject – action – resource – context**, RBAC/ABAC, tenant, owner/ACL, and current state. `subscribe` permission **never** grants `publish`; client-supplied room/channel IDs are only selectors. When the server **pushes** events, it must verify **each recipient's** permissions, field projections, revocations, and validity windows. Gateways, cookies, WSS, rooms/pubsub, and service accounts do not replace object/field authorization. A secure system requires **deny by default, commit- and delivery-time revalidation/consistency, auditing, token/session revocation, rate limits, and testing for CSWSH/BOLA/BFLA/cross-tenant/fan-out leakage** across both WebSockets and related REST/worker paths.
