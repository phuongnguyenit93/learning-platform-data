# SSE Authorization — Authorization for Server-Sent Events Streams

> **Chapter:** Web authorization  
> **Module:** `SECURITY_AUTHORIZATION_FUNDAMENTALS`  
> **Topic:** Protecting **Server-Sent Events (SSE)** connections from initialization, during individual event delivery, and on reconnect/replay—even when a user's permissions are revoked while the connection remains open.

A SaaS application lets users track project status in real time:

~~~js
const source = new EventSource("/tenants/t1/projects/p1/events");
source.addEventListener("document.updated", (e) => {
  const payload = JSON.parse(e.data);
  updateTimeline(payload);
});
~~~

If the backend only checks that the user is logged in and emits every event for tenant `t1`, a user permitted to view only project `p1` could receive updates from project `p2`, restricted documents, or internal notes. If `p1` permissions are revoked while the connection remains open, new events can keep leaking if the server only checked permissions at handshake.

**SSE authorization** is the set of decisions and enforcement mechanisms **when opening a stream, subscribing to a channel, receiving each event, and replaying past events**. Decisions rely on **subject – action – resource – context**, combining RBAC/ABAC, tenant/object/field scoping, server-side enforcement, auditing, and access vulnerability testing.

### Learning Objectives

After this lesson, learners will be able to distinguish `events.connect`, `events.subscribe`, `events.receive`, and `events.replay`; protect sessions/cookies/CORS; prevent data leaks caused by wrong tenant or ACL fan-out; handle `Last-Event-ID`, reconnects, revoked permissions, and expired tokens; and implement TypeScript, SQL replay guards, auditing, connection limits, and negative tests.

## 1. How Does SSE Work?

SSE uses a long-lived HTTP response with MIME type `text/event-stream`. Browsers can use native `EventSource`. The server writes multiple ordered events over the same response:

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

SSE structure includes:

| Field | Purpose | Watch out |
|---|---|---|
| `data:` | Event payload, possibly multi-line | Must check permissions and filter PII |
| `event:` | Event type for listeners | Not proof of permission |
| `id:` | Cursor for resume/reconnect | Not a token/capability |
| `retry:` | Suggested reconnect delay | Not a session TTL |
| Blank line | Terminates an event | Must encode properly per spec |

SSE is primarily **unidirectional server → client**. It is not a command-sending API. If the client wants to archive or approve a document, it must call a separate HTTP endpoint with its own authorization. An `invoice.ready` event does not grant `invoice.approve`.

## 2. How Do SSE and WebSockets Differ?

| Criterion | SSE | WebSocket |
|---|---|---|
| Data flow | Server → client | Bidirectional |
| Channel | HTTP streaming | WebSocket protocol |
| Browser API | `EventSource` | `WebSocket` |
| Reconnect | Browser `EventSource` auto-reconnects | Typically custom-implemented |
| Resume | `id` and `Last-Event-ID` | App-defined |
| Permission checks | Handshake, subscribe, per event, replay | Handshake, per message, per action |
| Best suited for | Progress, notifications, activity feeds | Chat and two-way interaction |

Neither protocol automatically solves RBAC, ABAC, or resource permissions. **An authorized connection does not mean every message/event on that connection is authorized.**

## 3. Risks Specific to Long-Lived Connections

Suppose:

~~~text
T0: u17 holds project_viewer@t1/p1.
T1: SSE GET is authenticated and opened.
T2: Admin revokes u17's viewer role.
T3: doc42 in p1 has a sensitive update.
T4: Broker still delivers doc42 event over the old subscription.
~~~

Checking only at T1 turns T4 into **stale authorization**.

Risk categories:

- **BOLA/IDOR:** Using another user's project/document ID to subscribe or replay.
- **BFLA:** Calling admin/audit stream endpoints without functional permission.
- **Cross-tenant:** Faulty fan-out sends tenant t2 events to a t1 session.
- **Stale ACL/session:** Connection survives revocation, logout, or disabled user.
- **Replay abuse:** Supplying arbitrary `Last-Event-ID` to retrieve unauthorized history.
- **Payload overexposure:** Sending full documents, secrets, or private notes.
- **Metadata leaks:** Event IDs, topic names, counts, or errors reveal resource details.
- **Credential confusion:** Downstream accepts sessions/tokens with the wrong audience.
- **Resource exhaustion:** Opening hundreds of streams or reconnecting continuously.
- **Session confusion:** Switching user/account in browser while an old stream stays open.

Because transport is server → client, the primary risk is usually the **server sending the wrong data**, rather than clients sending bad commands over SSE.

## 4. Four Authorization Decisions That Must Not Be Collapsed

A solid policy separates:

~~~text
events.connect   -- permitted to open the SSE endpoint?
events.subscribe -- permitted to follow this tenant/project/channel?
events.receive   -- permitted to receive this event on this resource right now?
events.replay    -- permitted to receive historical events from this cursor?
~~~

Suppose an actor is allowed to subscribe to project `p1`; inside it sits a restricted document the user cannot read. `PERMIT subscribe` **does not grant `PERMIT receive`** on the restricted document.

Formula for checking an event:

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

For replay, also require:

~~~text
AND CursorBelongsToRequestedStream
AND EventIsInRetentionWindow
AND ReplayPolicyAllowsHistoricalRead
~~~

**Never treat an event ID as access permission.** IDs only mark stream position; they do not prove the caller has permission on items emitted at that position.

## 5. Multi-Tenant SaaS Scenario

~~~text
Tenant t1:
  u17: viewer project p1
  u18: editor project p1
  u19: member t1 with no p1 permissions
  u20: security auditor t1 (separate permission)

Tenant t2:
  u30: owner project p2
  u17: viewer tenant t2 with no p2 permissions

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

Illustrative policy: users must hold `events.subscribe` on the project, `document.read` on the resource, plus `document.readRestricted` to see restricted payloads. Auditors do not automatically gain access to project streams containing full document data; audits have separate action/field scopes.

| Request by u17 | Outcome |
|---|---|
| Subscribe `t1/p1` | May PERMIT |
| Receive evt101 | May PERMIT with field scope |
| Receive evt102 | DENY or strip fields/metadata per policy |
| Receive evt103 | DENY due to tenant/project |
| Receive evt104 | DENY due to project p3 |
| Replay evt103 from t2 | DENY |
| Receive evt101 after p1 revocation | DENY |
| u19 subscribes p1 solely via t1 membership | DENY |

**Tenant membership does not automatically grant visibility into every project or document in that tenant.**

## 6. Applying Subject – Action – Resource – Context

A PDP input:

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

Actor/session come from authentication; project/document memberships and event metadata come from the PIP; subscription scope is established by the backend; policy version belongs to the PAP. Never accept a client-supplied object with self-assigned `actorId` or `tenantId` as proof of authorization.

**Actions differ**: `project.events.read`, `document.events.read`, `document.restrictedEvents.read`, `billing.events.read`, and `security.auditStream.read` can require distinct roles and safeguards. An event `security.roleChanged` does not become public just because it flows over an endpoint also carrying `project.heartbeat`.

## 7. Route, Handshake, and Granted Connection

Example:

~~~http
GET /api/tenants/t1/projects/p1/events
Accept: text/event-stream
Cookie: __Host-session=...
~~~

On the server:

1. Validate session/token via authentication.
2. Resolve actor, tenant membership, real project, and channel scope.
3. Verify `events.connect` + `project.events.subscribe` in the right tenant.
4. Check resource state, account restrictions, and consent/context if policy requires.
5. Create the subscription and return `200 text/event-stream` only upon PERMIT.
6. Bind actor/session/tenant/project/policy revision to the server-side subscription.
7. Every subsequent event still passes per-event enforcement.

Illustrative response:

~~~http
HTTP/1.1 200 OK
Content-Type: text/event-stream; charset=utf-8
Cache-Control: no-store
X-Content-Type-Options: nosniff

: connected

event: ready
data: {"status":"connected"}

~~~

Emit no events before checking permissions. Use `Cache-Control: no-store` to reduce storing sensitive content; configure proxies/CDNs not to buffer/cache streams unintentionally. `ready` events and heartbeat comments must also reveal no out-of-scope resources.

## 8. Native `EventSource` and Authentication

On the same origin, `EventSource` sends cookies per browser/cookie policies:

~~~js
const es = new EventSource(
  "/api/tenants/t1/projects/p1/events"
);
es.addEventListener("document.updated", (e) => {
  const data = JSON.parse(e.data);
  renderAuthorizedData(data);
});
~~~

Cross-origin, when cookie credentials are genuinely needed:

~~~js
const es = new EventSource(
  "https://events.example.invalid/tenants/t1/projects/p1",
  { withCredentials: true }
);
~~~

Native `EventSource` **has no standard API to set arbitrary `Authorization: Bearer ...` headers**. Approaches include secure session cookies, or using `fetch` streaming with a bearer header and custom parser/reconnect logic.

**Never place long-lived access tokens in the URL** like `/events?token=SECRET` because query strings enter access logs, browser history, monitoring, Referer headers, and analytics. If a URL ticket is unavoidable, give it a very short TTL, narrow scope, single-use or revocation controls, and suppress credential logging.

## 9. CORS, Cookies, SameSite, and CSRF

- **Authentication:** Cookies/bearer tokens must be validated, yet remain insufficient for authorization.
- **CORS:** Restricts which web origins may read responses; not a mechanism deciding user resource permissions.
- **Cookie SameSite:** Reduces some cross-site cookie attachment scenarios; does not replace full CSRF controls.
- **Origin/Fetch Metadata:** Can block unwanted cross-site requests and prevent exhausting stream slots.
- **CSRF:** State-changing HTTP endpoints (mark-read, change-subscription, admin actions) require protections suited to the cookie/session model.
- **XSS:** Scripts on a legitimate origin can read stream contents granted to that user; apply output encoding/CSP and data checks.
- **Credentials+CORS:** Never use wildcard origins with credentialed cross-origin SSE; use explicit origin allowlists.

Browsers may initiate cross-origin GETs depending on cookie/origin policies, yet **never rely on CORS in place of authorization**: non-browser clients are not bound by the same-origin policy in the same way.

The `GET /events` path should primarily read data and manage internal connection state—never hide role changes, payment confirmations, or deletions inside it. If the SSE UI triggers business state changes, use dedicated command APIs with proper authz/CSRF.

## 10. PEP/PDP/PIP/PAP and Decision Flow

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

The **PEP** gates both the handshake and every event before sending bytes; the **PDP** computes decisions; the **PIP** loads identities/roles/ACLs/resources; the **PAP** manages action policies, deny rules, and versions. Brokers forward messages—they **do not grant authority**. Serializers must project fields per recipient's permissions.

In small apps, these roles may share a process, yet `connect PERMIT` must never collapse into a permanent `receive PERMIT`.

## 11. Subscriptions Are Scoped Grants, Not Anonymous Connections

A server-managed subscription may hold:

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

**Invariant:** Callers must never modify `actorId`, `tenantId`, `projectId`, or `allowedEventTypes` via body/headers after a subscription is granted. Requesting a different stream requires creating a new subscription and re-checking permissions.

States to manage:

| State | Meaning | Send new events? |
|---|---|---|
| `REQUESTED` | Permissions unverified if approval workflow exists | No |
| `ACTIVE` | Connected within scope and lifetime | Only when per-event policy passes |
| `CLOSING` | Server disconnecting; accepts no more events | No |
| `CLOSED` | Connection/client ended | No |
| `REVOKED` | Subscribe permission revoked | No |
| `EXPIRED` | Passed TTL/session expiry | No |

A subscription can live as connection-bound in-memory state or a durable record across coordinating nodes. Either way, ensure permissions are rechecked and revocation/expiry are handled per architecture.

### Connections Are Not Unlimited Capabilities

Obtaining a connection or subscription ID does not grant unlimited permissions. Subscription IDs **do not grant authority**. If subscription management APIs exist (`GET /subscriptions/:id` or `DELETE /subscriptions/:id`), verify actor/tenant/owner—never rely on unguessable IDs as authorization.

## 12. Connection Policy vs. Event-Delivery Policy

A general policy:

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

The `document.read` condition is an object-level example. For `project.memberJoined`, the resource might be a membership; for `billing.invoiceCreated`, an invoice; **not every event carries a document ID**. Catalog the matching resource and permission for each event type.

### Distinguishing Events from Their Payloads

A user might be allowed to know "there is a new update" without reading full content. Policy could permit a minimal event:

~~~json
{"type":"project.activity","hasNewUpdates":true}
~~~

while denying:

~~~json
{
  "type":"document.updated",
  "documentId":"doc43",
  "title":"Restricted acquisition plan",
  "ownerEmail":"private@example.invalid",
  "internalNotes":"confidential"
}
~~~

Even `documentId`, title, owner, and update timestamp can be restricted metadata. Define **explicitly permitted fields** rather than merely stripping `internalNotes` and assuming everything else is safe.

## 13. TypeScript: Data Model for SSE Authorization

The following example uses this exercise's projects and documents. The code is a pedagogical PDP model, not a complete HTTP server with authentication/session stores.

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

### Trusted Data Sources

- `Actor`/`authSessionId` come from authentication/session verifiers.
- `Membership` and `ProjectGrant` come from PIP/DB with trusted source versions.
- `Project` and `DocumentResource` are fetched via tenant-scoped repositories.
- `Subscription` is server-created; users never choose scopes freely.
- `EventEnvelope` comes from an event store/broker with provenance and integrity; never trust client-forged events.
- `POLICY_VERSION` is managed by the PAP; policy changes require an invalidation/re-evaluation strategy.

## 14. TypeScript: Deciding Subscribe Permissions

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

`decideSubscribe` illustrates project RBAC subscription rights only. Real systems may include groups, direct ACLs, explicit denies, consent, device assurance, quotas, and MFA for sensitive streams. Never copy `requestedTypes` straight into `allowedTypes` without validation.

## 15. TypeScript: Rechecking Permissions Before Each Event

Assume `isDocumentReadable` and `isSessionValid` are **results from authoritative server sources**, not client-claimed booleans.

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

### Why Not Check Grants Only at Subscribe?

`ctx.projectGrantActive` and `ctx.documentReadable` are evaluated at **delivery time** per consistency SLAs; if a grant is revoked post-handshake, new events must be blocked.

An efficient approach uses ACL revisions/permission caches with reliable invalidation, yet never caches `ALLOW` forever per user/channel. Every event must bind to its **exact object and policy scope**.

**Deny by default:** if the session store, PDP, or PIP errors, the backend must never rely on unverified cached ALLOWs; suppress the event, pause, or close the stream per contract.

## 16. Unit Tests for Event Decisions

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

Unit tests do not prove SSE HTTP implementations, event brokers, replays, caches, and stream disconnects enforce properly. Those require integration tests.

## 17. TypeScript: SSE Route with Server-Side PEP

The following TypeScript pseudocode focuses on the **secure flow**, keeping interfaces like `loadSubscribeContext` and `loadAuthoritativeEvent` abstract so the example is not mistaken for a complete framework:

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

    // Server resolves project, tenant, membership, grant.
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

    // Events pass through a bounded sequential queue;
    // never dispatch concurrently if ordering/revisions matter.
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

**This is security-boundary pseudocode, not a complete production server.** Production must handle errors/rejections, stream ends, backpressure, bounded queues, heartbeats/rechecks, timeouts, revocation races, `finally` cleanup, broker ordering, and event ID validation. Never call `res.write` before a per-event PERMIT, and never run callbacks concurrently unchecked when event ordering matters.

### Encoding and Injection

SSE is a text protocol; never concatenate raw user input into `event:` or `id:` lines. Use opaque IDs validated against a character allowlist, event types from a registry, and safely encoded `JSON.stringify` data. To prevent newline injection, sanitize all protocol fields and never allow raw payloads to inject `id:`, `event:`, or `retry:` lines.

Clients parsing JSON and inserting it into the DOM must guard against **XSS**: never assign untrusted text via `innerHTML`.

## 18. Fan-Out: Broker Topics Are Not Security Boundaries

A broker design:

~~~text
broker topic = tenant:t1:project:p1
subscribers = u17, u18, ...
event = doc42.updated
~~~

Topics are delivery mechanisms; **they do not prove a user may view every event on them**. Two users subscribed to `p1` still hold different object permissions; one may be barred from restricted documents.

Architectures:

| Delivery pattern | What to verify |
|---|---|
| Shared broadcast payload | High leak risk unless every subscriber filters |
| Per-subscriber projection | Check each recipient/resource/field before sending |
| Permission-cohort channels | Update cohorts on ACL changes; never rely on stale cohorts |
| Querying event store on delivery | Safer with scoped queries; watch performance/backpressure |
| Materialized per-user inbox | Stores eligibility results, yet must account for revocation/replay |

To avoid **confused deputy** issues, publisher services need identity/provenance; event `tenantId`, `resourceId`, and `classification` must be verified when coming from external sources or internal services not acting as authorities. Never let clients publish forged events that the server fans out across a tenant.

## 19. Per-Event Filtering and Field-Level Authorization

A document event might be produced by a service with a large payload:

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

The server must never push the entire payload hoping the frontend hides fields. Build a **per-recipient projection**, for example:

~~~json
{
  "documentId":"doc42",
  "eventType":"document.updated",
  "changedFields":["title"]
}
~~~

For users lacking read permission on `doc43`, often **no event at all should be sent**, not even `documentId` or `changedFields`.

### Easily Leaked Cases

- `document.created`: title/owner reveals a new out-of-scope resource.
- `document.deleted`: tombstone contains a forbidden object's name.
- `permission.changed`: lists of principals/roles can be sensitive.
- `invoice.paid`: amounts/customers/payment metadata require separate permissions.
- `user.online`: presence status can be private data.
- `audit.event`: security logs require different actions from project events.
- `error`: backend details, resource existence, and exception stacks must never stream to clients.

**Never create a `generic.updated` event type and let every UI inspect metadata itself.** Classifying types/resources/fields is part of authorization.

## 20. Permission Revocation, Session Expiry, and Connection Termination

Changes such as:

~~~text
u17's t1 membership is deactivated.
u17's viewer@p1 grant is revoked.
Document doc42 changes classification internal -> restricted.
User u17 is suspended.
Auth session sess17 logs out or expires.
PAP publishes policy v5 disallowing project events.
~~~

can all require blocking the **next event** on an already-open stream.

A multi-layered strategy:

1. Server tracks `actorId`, `authSessionId`, `tenantId`, `projectId`, and policy revision on the subscription.
2. Event dispatch rechecks current actor/role/ACL/classification per designed consistency guarantees.
3. Authority systems emit **revocation notifications** to close streams or invalidate subscriptions promptly.
4. Periodic revalidation/heartbeats catch cases where notifications were dropped.
5. Token/session expiry sets an upper bound; never keep streams open past valid lifetimes.
6. Policy/version drift is handled: invalidate or re-evaluate under the new policy.
7. Connections losing permission must never receive buffered events waiting in queues.
8. Audit disconnect reasons without revealing detailed ACLs to out-of-scope clients.
9. Never assume closing a stream **recalls already-sent bytes**; preventing future events and data TTLs are distinct concerns.

**Revocation SLA:** "Revocation takes effect immediately" holds only if event delivery, caches, queues, replicas, and connections all align consistently; if lag remains, define and test the bound, especially for sensitive data.

## 21. Reconnects and `Last-Event-ID` Are Untrusted Inputs

Native `EventSource` automatically reconnects after certain errors/drops. If the server sent `id: evt101`, the client may send that cursor in `Last-Event-ID` on the next request:

~~~http
GET /api/tenants/t1/projects/p1/events
Last-Event-ID: evt101
Cookie: __Host-session=...
~~~

**`Last-Event-ID` is solely a client-requested resume position**, not proof that:

- The client actually received that event.
- The client is allowed to read events before or after it.
- The cursor belongs to the current tenant/project.
- The current session holds the same user/permissions as when the event was emitted.
- The event at that cursor exists or lies within retention.

An arbitrary HTTP client can send `Last-Event-ID: evt999` to probe history. Treat it like any request parameter: parse, cap length, check syntax, bind to the stream, and **authorize replay**.

### Reconnect Procedure

~~~text
1. Authenticate current session.
2. Re-authorize events.connect and events.subscribe.
3. Validate Last-Event-ID syntax and length.
4. Map cursor within the exact authorized tenant/project stream.
5. Determine retention window/replay policy and cap event count.
6. Query event store with tenant/channel/object guards.
7. Recheck per-event authorization and field projection.
8. Stream only PERMITted events; audit replay.
9. Transition to live events without unintentional drops or duplicates.
~~~

A client switching accounts from `u17` to `u19` while keeping the old cursor **must not receive events just because `Last-Event-ID` exists**. Every reconnect is a new permission request.

### Invalid Cursor Scenarios

A safe option is returning a generic error or a non-disclosing `resync-required` event, prompting the client to fetch the current snapshot via an **authorized API**. Never automatically replay the **entire history** just because the client's cursor was not found.

## 22. Permission Semantics for History and Timing

Two separate questions exist:

1. Is the user currently permitted to read the resource?
2. Is the user permitted to read **historical events from before their permission was granted**?

Example:

~~~text
T0: evt100 on project p1 occurs before u17 holds viewer role.
T1: u17 is granted viewer@p1.
T2: u17 reconnects and requests replay from evt90.
~~~

Checking only current permissions at T2 lets `u17` see `evt100` despite lacking permission at T0. That may be intentional under a full-history policy, or forbidden under an "only from share time" policy.

### Two Common Models

| Policy | Meaning | Check |
|---|---|---|
| **Current-access history** | Anyone currently permitted to read the resource can view retained history | Current ACL + replay scope |
| **Access-from-grant-time** | Emits only events from when the grant became active | Current ACL + grant start/event time + policy |

For confidential data or items whose classification changed, **current ACLs alone may be insufficient**; event-time policy snapshots, grant history, or dedicated rules may be needed.

Once permission is revoked, **do not default to allowing replay of previously seen events**. Letting users read "already viewed history" post-revocation is a distinct product requirement requiring explicit specification.

**Never try to reconstruct historical permissions from event IDs alone.** Rely on integrity-protected grant histories or PAP-defined access contracts.

## 23. Cursors Must Bind to Streams and Resist Enumeration

A solid cursor is designed as an **opaque scoped cursor**, for example:

~~~text
cursor = random token or opaque ID
server record:
  tenantId = t1
  channelType = project
  projectId = p1
  sequence = 101
  createdAt = ...
  expiresAt = ...
~~~

You can use signed cursors containing stream identity, sequence, version, and expiry, yet a signature only proves the server minted the cursor—**it grants zero read rights**. Even when signed, the server must still check user/tenant/object/action and replay limits.

A cursor like `evt-t1-p1-101` can leak tenant/project/volume or enable predicting event IDs. Opaque IDs curb metadata leakage, yet **never replace authorization**.

### Preventing Cross-Stream Replay

~~~text
User subscribes: t1/p1
Header: Last-Event-ID from t2/p2
=> DENY or handle invalid cursor safely;
   never switch the stream to t2/p2.
~~~

Never look up an event globally by `id`, infer tenant/project from it, and **trust that backward** as the subscription scope. Scope is established beforehand from actor/route; the cursor is resolved **strictly within that scope**.

## 24. SQL: Fetching Cursor/Replay Data by Tenant and Object Permission

Suppose PostgreSQL stores:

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

The server maps `Last-Event-ID` to `seq` within the exact stream:

~~~sql
-- $1 tenantId from authenticated/server context
-- $2 authorized projectId
-- $3 validated opaque cursor ID
SELECT e.seq
FROM project_events AS e
WHERE e.tenant_id = $1
  AND e.project_id = $2
  AND e.id = $3;
~~~

**Finding the cursor does not grant access.** If missing or past retention, treat as an invalid cursor/resync per policy, returning no sensitive event metadata.

Example query for candidate events under a current-access policy:

~~~sql
-- $1 trusted tenantId, $2 projectId,
-- $3 authenticatedActorId, $4 resolvedCursorSeq,
-- $5 server-supplied maxItems (already bounded)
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

**This is only an illustrative predicate** for internal-document events under project grants. It does not express direct document ACLs, resource-specific denies, event-time visibility, actions outside `document.updated`, or deleted-document history. Systems with finer permissions must **add object-level PDP checks** before serializing and sending each event.

For deleted documents, the INNER JOIN finds no document and suppresses the event (fail closed). If a product wants tombstones shown, define an explicit **historical policy/provenance**, never dropping joins/checks to emit all tombstones.

### Difference Between Query and Payload

The query above returns only **metadata candidates**. If event payloads reside in an event store, never load full data and emit blindly. After per-event PDP PERMIT, apply **recipient-specific projection** and field-level permissions before transmission.

## 25. Avoiding Dropped or Leaked Events During Replay → Live Handoff

A race condition:

~~~text
T0: Server queries events with seq <= 101.
T1: Event seq 102 is published.
T2: Server subscribes live after query finishes.
T3: Seq 102 is neither in replay nor in live.
~~~

Infrastructure-dependent solutions:

- Register live subscription first with bounded buffer, replay up to a high-water mark, then deduplicate.
- Read continuously from a durable ordered log/stream starting at the cursor.
- Switch subscriptions using a snapshot offset or transactionally recorded position.
- When a gap is unrecoverable, send `resync-required` directing the client to an authorized snapshot API.

For events suppressed due to missing permissions, never accidentally treat a `sequence gap` as granting rights to inspect skipped metadata. A `last delivered` cursor can diverge from `last processed`; resume designs must be clear, idempotent, and avoid infinite replay loops.

### Duplicates

SSE/reconnects do not guarantee exactly-once client processing. Clients may receive old event IDs again and should deduplicate by **stream-scoped ID**, never treating event IDs as authority. A notification must never charge money, grant permissions, or alter state simply because the client received the event twice.

## 26. HTTP Errors, 204, Disconnects, and Client Behavior

Before the stream starts:

| Condition | Server action |
|---|---|
| Unauthenticated | 401 or challenge per authentication contract |
| Authenticated, lacks subscribe permission | 403/404 per existence policy |
| Target channel non-existent/unreadable | Consistent 404/403, leaking no metadata |
| Session expired/revoked | Reject, return no stream |
| Rate limit / too many streams | 429 or policy-specific response |
| Server/PDP/PIP error | Fail closed, e.g. 503 and retry policy |
| Out-of-scope cursor | Non-disclosing reject/resync |
| Valid subscribed connection | 200 `text/event-stream` |

Per the `EventSource` mechanism, **HTTP 204 No Content** can instruct the user agent to **stop reconnecting**. Client handling of other statuses can vary across platforms; never rely on clients to protect the server. **Every reconnect must re-authenticate and re-authorize on the server.**

### When Revoked Mid-Stream

Options:

1. Close the connection immediately upon receiving the revocation signal.
2. Send a non-disclosing generic status event if policy allows, then close.
3. Halt all deliveries and force the client to reconnect and re-authenticate.
4. Audit the disconnect reason without exposing ACL/tenant details to out-of-scope clients.

Never keep flushing queued payloads just because they entered a buffer pre-revocation. Purge unsent events once permissions are lost.

### Never Treat Heartbeats as PERMIT

The server may send heartbeat comments:

~~~text
: heartbeat

~~~

Heartbeats prevent idle proxy timeouts, yet **do not prove permissions remain valid**. If a heartbeat interval triggers revalidation, it must genuinely recheck session/membership/revisions; a bare comment is insufficient.

## 27. Resource Exhaustion and Backpressure

A single tab opening many `EventSource` connections, multiple tabs, or rapid reconnect scripts can exhaust connections, file descriptors, memory, CPU, and PDP/PIP capacity.

Limits to consider:

| Control | Goal |
|---|---|
| Streams per actor/session/tenant | Prevent excessive subscriptions |
| Connection duration/TTL | Force periodic re-evaluation |
| Handshake/reconnect rate limits | Prevent reconnect storms |
| Replay limits and retention | Prevent unbounded history queries |
| Bounded event queues | Prevent unbounded memory accumulation |
| Backpressure / slow-consumer policy | Stop slow clients from hogging resources |
| Per-event authorization budget | Prevent unbounded PDP fan-out calls |
| Heartbeat/idle timeouts | Reclaim zombie connections |
| Max event payload size | Prevent PII leaks / DoS via huge payloads |
| Broker consumer lag monitoring | Alert on delays/scope inconsistencies |

In Node.js, `res.write` returning `false` signals backpressure; handle `drain`, queue bounds, or close the stream so clients reconnect/replay per contract. **Never skip per-event authorization just to shave latency.**

SSE over HTTP/1.1 faces practical browser/origin concurrent-connection limits; HTTP/2 multiplexing eases that limit without reducing permission or quota requirements.

## 28. Caches, CDNs, Proxies, and Multi-Node Deployments

A reverse proxy can:

- Buffer responses, delaying notifications.
- Erroneously cache user A's stream for user B.
- Terminate connections on idle timeouts.
- Route reconnects to a different node lacking subscription state.
- Coalesce/migrate streams and break `Last-Event-ID` semantics.

What to check:

- Exact `Content-Type: text/event-stream` and working HTTP streaming.
- `Cache-Control: no-store`/product cache directives and CDN/proxy rules blocking caching of private SSE.
- Never enable shared caching for personalized streams.
- Proper `Vary`/cookie/CORS semantics where needed, remembering **cache keys do not replace authorization**.
- Never let authorization context stick across requests in connection pools or workers.
- Cross-node session/subscription/revocation stores have explicit consistency.
- Broker channel namespaces bind tenant/project IDs and trusted identities.
- Reconnects hitting any node still re-authorize and replay in the right scope.
- Publishers/consumers handle duplicate events and ordering cleanly.

**Transport headers do not replace application security.** `Cache-Control` reduces wrong storage without stopping a server from emitting an out-of-scope event directly.

## 29. Auditing and Monitoring for SSE

Audits must separate **decisions** from **bytes written to the stream**. Example stream open:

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

Permitted event written:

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

If `res.write` succeeds in handing data to the transport buffer, **we cannot conclude the browser received or processed the event**. Use outcome names like `WRITTEN_TO_STREAM` rather than assuming the user read it. On write failures or closed connections, log the matching outcome.

### Monitoring Signals

- Streams opened/closed/revoked/expired by actor, tenant, project.
- Events suppressed for lacking object/field permissions.
- Connections remaining open post-logout/revocation.
- Repeated replay cursors targeting wrong tenants or expired retention.
- Excessive connections, replay bursts, reconnect storms.
- Broker fan-out exceeding allowed recipients/tenants.
- PDP/PIP error rates during dispatch.
- Sequence gaps, duplicates, late events, and backpressure drops.
- Policy version rollouts leaving un-revalidated streams.
- Audits missing actor/tenant/subscription metadata.

Protect logs; never record raw cookies/tokens, full payloads, unneeded PII, or secret fields. Event and subscription IDs can also be sensitive per policy.

## 30. Distinguishing SSE from Data Snapshot and Command APIs

Three surfaces require distinct policies:

~~~text
GET /documents/doc42
    action=document.read
    -> current snapshot

GET /projects/p1/events
    action=project.events.subscribe + events.receive
    -> updates over time

POST /documents/doc42/archive
    action=document.archive
    -> business state change
~~~

Receiving `document.updated` does not prove the client may download the full document. The UI may fetch `GET /documents/doc42` after an event, yet that snapshot API must **re-authorize**. An event payload containing a download link must not grant broad URL capabilities.

Conversely, a user with `document.read` does not automatically receive `security.auditStream.read` or `billing.events.read`. Event streaming is a feature with its own action and risk scope.

### Decision Checklist

~~~text
Who?   actor u17 from authentication.
What?  events.receive(document.updated).
Which? doc42 in tenant t1/project p1.
Why?   subscription sub42 and business need.
When?  session/role/ACL remain valid at dispatch.
How?   PEP checks PDP, filters fields, writes SSE, and audits.
~~~

## 31. Attack Scenarios Against SSE Authorization

**A. Client selects channel t2:** User `u17` is only viewer@t1/p1 yet calls `GET /tenants/t2/projects/p2/events`. If the server subscribes directly to a broker topic from the URL, the t1 user can receive t2 events. **Mitigation:** Resolve project/tenant in DB, check membership and subscribe permissions, and still enforce per-event tenant/object checks.

**B. Broadcasting restricted payloads:** Topic `p1` holds both `u17` and `u18`, yet only `u18` may read restricted `doc43`. If the publisher emits the raw payload to both, `u17` receives unauthorized data. **Mitigation:** Per-recipient `events.receive`, classification checks, and field projection.

**C. Stream stays open post-revocation:** T0 subscribe PERMITs, T1 `u17`'s viewer role is revoked, T2 broker publishes `doc42`, T3 old stream still delivers. **Mitigation:** Revalidation/invalidation/revocation notifications, purge pending post-revocation events, and define SLAs.

**D. Out-of-scope `Last-Event-ID`:** Client subscribes to `t1/p1` yet sends a `t2/p2` cursor. **Mitigation:** Resolve cursors solely within the authorized tenant/project stream; replay rechecks per-event policy.

**E. Support impersonation:** Support admin impersonates `u18`; downstream sees only `sub=u18` and streams security events. **Mitigation:** Keep real actor, effective subject, mode, and support scope in the PDP; never unlock audit streams with the target's privileges.

**F. Browser account switch:** Tab retains cursor after logging out `u17` and logging in `u19`. **Mitigation:** Bind subscriptions to `authSessionId`, invalidate on logout, re-authenticate on every reconnect.

**G. Enumeration:** Event IDs/responses expose tenant names, project names, or global sequences. **Mitigation:** Opaque scoped cursors, generic errors, replay bounds, never treating cursors as authority.

**H. Reconnect storm:** Blocked user loops reconnects, overloading auth service and DB. **Mitigation:** Reject handshakes, apply quotas/rate limits, backoff, and client-side stop when unauthorized.

## 32. SSE Authorization Test Matrix

| Test case | Expected outcome |
|---|---|
| Actor with valid session and p1 grant | Can subscribe to p1 |
| Unauthenticated | Stream does not open |
| Logged in, lacks connect/subscribe permission | DENY |
| Tenant membership only, no project grant | DENY |
| Route t2/p2 when actor holds only t1/p1 | DENY |
| Broker injects t2 event onto t1 stream | Not delivered |
| Internal doc42 event with object permission | Filtered payload delivered |
| Restricted doc43 event lacking permission | Not delivered / no metadata leaked |
| Event doc45 belonging to project p3 | Never delivered over p1 |
| Subscribed to p1 yet denied read on doc42 | doc42 event suppressed |
| Role revoked mid-stream | Zero events delivered past effective revocation |
| Session/logout/token expired | Delivery stops |
| Document switches internal to restricted | Rechecked prior to delivery |
| Policy version v4 becomes v5 | Invalidated or re-evaluated |
| Broker buffer holds pre-revocation event | Unauthorized event suppressed post-revocation |
| PIP/PDP timeout | Fail closed |
| Browser reconnects | Re-authenticates and re-authorizes |
| Non-existent `Last-Event-ID` | Safe resync/reject |
| Cursor pointing to another tenant/project | No cross-stream replay |
| Overly long / malformed cursor | Rejected, no SQL injection |
| User granted access today replays older events | Follows historical access policy |
| Revoked user tries replaying previously seen events | DENY unless policy explicitly permits |
| Replay tombstone of deleted document | Never skips policy guards |
| Duplicate event post-reconnect | Client dedupes, zero side effects |
| CORS credentials from disallowed origin | Browser cannot read data |
| Non-browser client omits Origin | Still enforces server authorization |
| Forged actor/tenant headers | Do not alter trusted identity |
| `security.audit` event type inside project stream | Requires dedicated permission |
| Payload holds secret/`privateNotes` | Forbidden fields omitted |
| Newline injection in event ID/type | Encoded/validated |
| Browser renders HTML-laden data | No XSS |
| Excessive streams or replay requests | Quota/rate-limited |
| Slow client causes `res.write` backpressure | Bounded queue/close/reconnect |
| Proxy/CDN caches private stream | Zero cross-user data leaks |
| Reconnect hits a different node | Scope and replay stay accurate |
| Worker publishes event for wrong tenant | Provenance/tenant validation blocks |
| Dropped revocation signal | Periodic/current permission checks catch it |
| Audit write succeeds yet client disconnected | Never claim client read it |

### Sample Unit Tests

~~~ts
describe("SSE receive policy", () => {
  it("never delivers cross-tenant events", () => {
    expect(decideDelivery(
      actor, sub, { ...event, tenantId: "t2" }, doc, ctx
    ).effect).toBe("DENY");
  });

  it("never delivers after revocation", () => {
    expect(decideDelivery(
      actor, { ...sub, state: "REVOKED" }, event, doc, ctx
    ).effect).toBe("DENY");
  });

  it("never delivers restricted documents", () => {
    expect(decideDelivery(
      actor, sub, event,
      { ...doc, classification: "restricted" }, ctx
    ).effect).toBe("DENY");
  });

  it("never delivers once expiry is reached", () => {
    expect(decideDelivery(
      actor, { ...sub, expiresAtMs: ctx.nowMs },
      event, doc, ctx
    ).effect).toBe("DENY");
  });
});
~~~

Unit tests do not prove real browser/server streams are secure. **Integration tests** must open real SSE streams, publish via the broker, revoke permissions mid-connection, reconnect with `Last-Event-ID`, inspect proxies/caches/workers, and verify **zero forbidden data bytes are written over the connection**, not merely HTTP status codes.

## 33. Hands-On Exercise

Suppose:

~~~text
User u17:
  authenticated, member of t1
  viewer of project p1
  lacks document.readRestricted
  has no grants on projects p2/p3

Subscription sub42:
  actor=u17, authSession=sess17
  tenant=t1, project=p1, state=ACTIVE
  policy=sse-v4, expires in 10 minutes

Events:
  evt101: doc42 internal@t1/p1
  evt102: doc43 restricted@t1/p1
  evt103: doc44 internal@t2/p2
  evt104: doc45 internal@t1/p3
~~~

**Questions:**

1. Does holding `events.connect` grant viewing all events in `t1`?
2. Why is subscribing to `p1` insufficient to receive `evt102`?
3. What conditions must pass for `u17` to receive `evt101`?
4. Why must `evt102` be suppressed or filtered?
5. Why is `evt103` blocked even though `u17` has `t2` membership?
6. Why is `evt104` blocked even though it is in the same tenant `t1`?
7. After `viewer@p1` is revoked, what should the stream do?
8. Why is `Last-Event-ID` not permission to read history?
9. A cursor from `t2/p2` is sent on a `t1/p1` URL; what must happen?
10. Can a user granted access today replay events from before their grant?
11. Can native `EventSource` attach arbitrary `Bearer` headers?
12. What risks do long-lived access tokens in URLs introduce?
13. Does CORS replace server-side authorization?
14. Does `SameSite` replace all CSRF protections?
15. A user may know "an update occurred" without reading the title; what should the payload look like?
16. What can sequential event IDs leak?
17. Does a completed `res.write` prove the browser processed the event?
18. If the browser logs in as `u19`, can it reconnect using `u17`'s cursor?
19. Can replaying a deleted document skip all ACL checks?
20. On the same broker topic, should two subscribers with different field scopes receive identical raw payloads?
21. If PDP/PIP is unavailable, may events be emitted to reduce latency?
22. When a slow consumer fills buffers, how should the server respond?
23. Does an `invoice.ready` event replace authorization on the approve API?
24. Why must tests inspect stream bytes rather than just 200/403 status codes?
25. If a session expires while the stream is open, what must happen when a new event arrives?
26. If a revocation notification is dropped, what backup control is needed?
27. Why do security/audit streams require separate permissions?
28. Should receiving a duplicate event on reconnect re-trigger a payment command?
29. How do we prevent missing events during the replay-to-live handoff?
30. Why must opaque cursors still pass permission checks?

### Suggested Answers

1. **No**, connect/subscribe/receive are separate permissions.
2. Restricted documents require dedicated object/classification permissions.
3. Session, subscription, tenant/project, document read, and field scope must all pass.
4. Missing `readRestricted`; leak neither payload nor forbidden metadata.
5. Tenant membership alone is insufficient for p2/doc44, and wrong stream.
6. Project p3 is outside subscription p1's scope.
7. Revalidate/invalidate, block new events, and close per policy/SLA.
8. Cursors are untrusted client inputs, not credentials/grants.
9. Look up cursors only within t1/p1; safely reject/resync.
10. Depends on historical access policy, never inferred automatically from current grants.
11. **No**, standard `EventSource` cannot set arbitrary headers.
12. Exposed in logs, browser history, Referer headers, analytics, and observability tools.
13. No, the backend must authorize even for non-browser clients.
14. No, command APIs still need appropriate CSRF controls.
15. Minimal event if policy permits, or send nothing.
16. Tenant/project names, existence, and activity ordering/volume.
17. No, it confirms only server-side write/buffering.
18. Re-authenticate/re-authorize the new session; never treat old cursors as permissions.
19. No, tombstones need their own policy/provenance.
20. No, whenever field/object permissions differ.
21. **No**, fail closed.
22. Bounded queues, backpressure handling, close then reconnect/resync.
23. **No**, action commands need their own authorization.
24. Because a Permitted handshake can still push unauthorized events afterward.
25. Do not emit, handle expiry, and close/revalidate per policy.
26. Periodic revalidation and per-event permission checks.
27. Audit/billing/security data sensitivity differs from project events.
28. No, events are not commands; deduplicate in UI/consumers.
29. Durable log or high-water mark + buffered live + deduplication.
30. Opaque IDs curb enumeration without proving actor authorization.

## 34. SSE Authorization Implementation Checklist

- [ ] Separate `events.connect`, `events.subscribe`, `events.receive`, and `events.replay` permissions.
- [ ] Actor/session come from authentication; never trust self-declared user/tenant query params or headers.
- [ ] Membership, project grants, object ACLs, and ABAC/context resolve from trusted PIP/DB.
- [ ] Tenant membership does not automatically grant all events in that tenant.
- [ ] Subscriptions retain actor, session, tenant, channel, allowed types, policy version, and expiry.
- [ ] Handshake must PERMIT before opening the stream.
- [ ] Per-event PDP/PEP checks tenant, channel, object, classification, fields, and deny rules.
- [ ] Payloads are projected per recipient; never broadcast raw sensitive data.
- [ ] Broker/topics and publisher workers never act as authorization authorities.
- [ ] Audit/billing/security events require separate permissions.
- [ ] Native `EventSource` cookie/bearer transport designed safely with no long-lived URL tokens.
- [ ] CORS/Origin/cookie SameSite/CSRF configured without replacing server-side authz.
- [ ] Cross-origin credentials restricted to allowlisted origins, never wildcards.
- [ ] SSE streams prevent personalized caching/shared CDNs.
- [ ] `Last-Event-ID` parsed/validated/bound to right tenant/project; replay enforces retention and per-event permissions.
- [ ] Explicit historical access semantics; never treat opaque/signed cursors as permissions.
- [ ] Reconnects re-authenticate/re-authorize and never fail open.
- [ ] Logout, role revocation, ACL/classification changes, and expiry/policy changes block future events.
- [ ] Unsent queued/buffered events honor revocation.
- [ ] PIP/PDP errors suppress/close streams; never emit raw events.
- [ ] Bounded queues, backpressure, connection quotas, replay limits, and reconnect rate limits.
- [ ] Encode SSE `id`/`event`/`data` against protocol injection; render frontend safely against XSS.
- [ ] Multi-node/broker/proxy setups preserve actor/tenant scope and ordering/replay.
- [ ] Audit subscribe/receive/replay/suppress/disconnect without logging raw tokens or secret payloads.
- [ ] Never treat successful transport writes as proof the browser read the event.
- [ ] Test live revocation, cross-tenant isolation, restricted objects, cross-stream replay, and session expiry.
- [ ] Integration tests read real SSE bytes through broker/cache/proxy, not just mocked PDPs.
- [ ] Snapshot/download/command APIs enforce independent authorization even when UI is notified via SSE.

**Key takeaway:** **An authorized SSE connection is not permission to receive every future event.** The server must check permissions **when opening the connection, subscribing, delivering each event, and replaying**, according to **subject – action – resource – context**. Changes to tenants, ACLs, sessions, or policies must block unauthorized payloads prior to transmission; cursors, reconnects, brokers, caches, and audits must uphold the same boundary.
