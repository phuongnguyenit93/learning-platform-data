# Command authorization: Authorizing when sending and executing commands over messages

In an ordering system, employee An can view order `O-42` but lacks permission to **approve** it. The REST API `POST /orders/O-42/approve` blocks An using permission `order:approve`. However, if An manages to send a message `{"type":"ApproveOrder","orderId":"O-42","requestedBy":"manager"}` to a queue where a worker uses a service account to approve immediately, An still achieves the unauthorized result. The vulnerability does not lie in the broker's name or the HTTP protocol: **the same business action bypassed the authorization checkpoint**.

**Command authorization** verifies **who is authorized to request and execute a specific command on a specific resource**, in the right tenant, state, and context — **before the command creates a side effect**. In message/event-driven architectures, this decision must hold consistently from the **request ingestion point**, across the **queue**, to the **executing consumer/handler**; a message self-declaring `userId` or arriving from an “internal” queue is not proof of permission.

This lesson belongs to the **Messaging and events** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module. It integrates the **subject – action – resource – context** model, RBAC/ABAC, object-level and tenant-level permissions, server-side enforcement, policy governance, auditing, and BFLA/BOLA testing. The focus is not on configuring a specific broker, but on the **command authorization contract** across asynchronous flows, retries, schedules, automation, and event consumers.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish **commands**, **events**, **queries**, and **message envelopes**; explain why an event that already happened does not automatically grant permission to emit new commands.
2. Identify the **actual actor**, **source principal**, **producer**, **consumer**, **action**, **resource**, **tenant**, and **context** of a command.
3. Design authorization checks **at ingestion** and **right before execution**, with an explicit contract for freshness, grants, and permission changes between the two points.
4. Distinguish **service identity** permissions from user business permissions; prevent confused deputy and command injection over queues.
5. Construct trustworthy command envelopes without relying on client-declared `requestedBy`, `role`, `tenantId`, or `authorized=true`.
6. Combine functional permissions, RBAC/ABAC, owner/ACL rules, tenant, state, limits, and **conditional writes** to prevent BFLA/BOLA/TOCTOU.
7. Apply idempotency, deduplication, transactions/outbox, retries, dead-letter queues, auditing, and negative test suites for message pipelines.

## 2. Commands differ from events and queries

Three common interaction types:

| Type | Example | Meaning | Authorization question |
|---|---|---|---|
| **Command** | `ApproveOrder(O-42)` | **Requests** the system to perform an action; may be denied | Who is allowed to request `order:approve` on O-42? |
| **Event** | `OrderApproved(O-42)` | **Fact that already occurred** after valid business commit | Who may emit/consume the event? Is the consumer authorized for subsequent side effects? |
| **Query** | `GetOrder(O-42)` | Requests reading data | Who may read O-42, and which fields? |

Commands are usually imperative, such as `TransferOwnership`, `RefundPayment`, `DeleteReport`. Events are historical facts under the source contract, such as `OwnershipTransferred`, `PaymentRefunded`, `ReportDeleted`. **Naming a message an event does not turn a side-effect request into an already-authorized action.**

An `InvoiceSubmitted` event may prompt an internal workflow to propose a `NotifyApprover` command. The consumer must still verify whether it is allowed to **send notifications to the exact recipients** with only permitted data; an event from an untrusted producer must never become an “admin command.”

### Why separate commands from events?

```text
User An ── ApproveOrder? ──▶ Command handler ──▶ Policy
                                      │
                               Permit + DB commit
                                      │
                                      ▼
                              OrderApproved event
                                      │
                                      ▼
                              Notification consumer
```

If `OrderApproved` is emitted **before** checking permissions or before the transaction commits, consumers may send notifications, transfer funds, or update indexes for a state **that was never valid**. Systems should emit events based on **real commits**, typically via a transactional outbox.

## 3. Identities involved in a command

For an `ApproveOrder` command processed over a queue, distinguish:

| Identity/component | Example | What does it prove? |
|---|---|---|
| **Actor** | `user:mai` | Who actually initiated the action, verified by AuthN at ingress |
| **Source principal** | `user:mai` or delegated user per contract | Which subject's business permissions to evaluate |
| **Producer service** | `order-api` | Which service **published** the message to the broker |
| **Consumer/worker** | `order-approval-worker` | Which workload executes the command |
| **Grant/authorization intent** | `intent:cmd-873` | Evidence the server recorded the request scope; **not a permanent Permit** |
| **Resource owner/assignee** | `order.ownerId`, `order.approverId` | Object-level rule from the database |
| **Tenant** | `alpha` | Boundary for memberships, permissions, and resources |

In user-initiated commands, **producer identity and actor identity differ**: `order-api` having permission to publish messages does not mean Mai has permission to approve orders. Likewise, a consumer using technical credentials to write to the database **does not mean** it can represent every user in the tenant.

### Two principal modes must be specified separately

1. **User-initiated command:** a logged-in user initiates the command. Check user permissions and object within the tenant; if processed later, define whether user/grant status must be rechecked.
2. **System-initiated command:** an explicitly authorized automation, such as `svc:retention` deleting expired records per retention policy. Check **system principal**, action, resource/tenant scope, state, and job policy. Never fake `userId=admin` to skip checks.

When **delegation/impersonation** occurs, retain both the **real actor** and the **original principal/effective user** along with issued grant evidence; commands must not erase dual-identity traceability.

## 4. What in a message is data, and what is evidence?

A client might propose:

```json
{
  "command": "ApproveOrder",
  "orderId": "O-42",
  "tenantId": "alpha",
  "requestedBy": "user:mai",
  "role": "approver",
  "authorized": true
}
```

**Not a single field in the JSON above proves authority on its own.** A client can tamper with `requestedBy`, `role`, or `tenantId`. Even if the broker delivers the message to the consumer over TLS, TLS only protects transport; broker access and business authority remain two distinct matters.

A different design is: a **trusted server** authenticates the original request, decides the action/scope, persists a **command intent** with verifiable origin, and publishes a reference:

```json
{
  "messageType": "order.approve.requested.v1",
  "commandId": "cmd-873",
  "intentRef": "intent-873",
  "schemaVersion": 1,
  "correlationId": "req-588"
}
```

These fields are **pointers**, not permissions. The consumer must still verify the message arrived through an authorized publish channel, load the **server-created intent** from a trusted store, match action/resource/tenant/actor/version, and verify authorization under the execution-time contract. If an actor can push messages directly to the broker, broker ACLs and handlers alike must prevent them from fabricating or abusing references.

### Do not trust self-declared field names, IDs, or signatures

- `role:"admin"` is worthless unless it comes from the entitlement service.
- `userId`/`onBehalfOf` in payloads do not replace identity/authorization proofs.
- `tenantId` is merely a **scope request** until verified against membership and resource tenant.
- Self-declared `signature` in JSON is meaningless unless the consumer verifies cryptography, issuer, audience, expiry, and payload binding.
- Hard-to-guess `commandId` prevents guessing but **does not grant permission**. A valid ID can still be replayed or forwarded.
- `authorizedAt` storing a past decision timestamp **is not** proof that permissions still exist when the worker runs.

## 5. Decision model: Subject – Action – Resource – Context

An `ApproveOrder` command can be evaluated as follows:

```text
Subject:
  user:mai, active, verified identity, membership @alpha
Action:
  order:approve       // selected by command type/server handler
Resource:
  order:O-42, tenantId=alpha, status=submitted,
  createdById=user:an, assignedApproverId=user:mai, version=8
Context:
  verified tenant=alpha, entitlement revision, grant/intent validity,
  approval limit, policy version, execution timestamp

Permit when:
  caller/consumer identity and command intent are trusted
  AND subject/principal matches intent scope
  AND has order:approve permission in tenant alpha
  AND order.tenantId == verified tenant alpha
  AND order.assignedApproverId == subject.id
  AND order.status == submitted
  AND order.createdById != subject.id   // maker-checker if policy requires
  AND order.amount <= subject.approvalLimit
  AND assurance/approval/grant context satisfied
  AND no unhandled Deny/Indeterminate
```

**Function-level authorization** stops viewers from using the approve command; **object-level authorization** stops approvers from approving unassigned orders; **tenant isolation** blocks cross-tenant access; **ABAC/workflow** enforces maker-checker, limits, and state; **conditional writes** block concurrent mutations.

### Permission to create a command differs from permission to execute in the future

The API accepting `POST /orders/O-42/approve-request` may **check and accept the intent**, returning `202 Accepted`. That only means **the request was accepted**, not that the order is approved. The consumer may still deny if roles or states change before execution. UIs need job/command states `queued/processing/applied/rejected`, never presenting `202` as `OrderApproved`.

## 6. Two-stage checks: at ingestion and at execution

The two stages serve different purposes:

| Stage | Checks to perform | Result/bounds |
|---|---|---|
| **Ingress (receiving request)** | Authenticate actor, functional permission, tenant, resource/owner/ACL, schema, quotas, rate limits | Creates only valid intents/jobs; prevents unauthorized queue spam |
| **Consumer (executing)** | Verify intent origin, worker identity, canonical action/resource, valid grant, current permissions or authorized snapshot, state/version/tenant | Commits side effects only when contract holds |

**Do not assume an active HTTP session must still exist when the worker runs.** For instance, a job authorized by a user to run overnight can be valid **without an open browser tab** if backed by a **validly issued grant/snapshot** with explicit scope and expiry under an offline execution policy. Conversely, if the system enforces **current authority**, the worker must re-evaluate active actor status, membership, entitlements, and current resources even though the request was permitted at enqueue time.

### Three authority models at execution time

| Model | Meaning | Risk/control |
|---|---|---|
| **Reauthorize current authority** | Read subject status and current permissions at T-execute | Requires consistency/timeout strategy; commands may be Denied after acceptance |
| **Bounded authorization grant** | Issuer mints narrow, expiring, revocable proof; handler checks grant at runtime | Must bind actor/tenant/action/resource/audience, check revocation and TTL |
| **Approved immutable workflow/snapshot** | Decision approved per workflow; worker executes within snapshot scope | Policy must allow it; tamper-proof evidence, time-bound, anti-replay, and current state still valid |

Never use “permissions at enqueue time” as an **indefinite** default. Document explicitly **how long authority lives**, whether owner/tenant/role changes invalidate it, and who may revoke or cancel commands.

## 7. PEP/PDP/PIP/PAP in the command pipeline

```mermaid
sequenceDiagram
    autonumber
    participant U as User / Client
    participant A as API / Ingress PEP
    participant P as PDP / PIP
    participant I as Intent store / Outbox
    participant B as Broker
    participant W as Worker / Command PEP
    participant D as Domain DB
    U->>A: POST /orders/O-42/approve-request
    A->>A: Authn actor; action order:approve; validate request
    A->>P: CanRequestApprove(actor, O-42, tenant)?
    P-->>A: Permit / Deny / Indeterminate
    alt Permit
        A->>I: Store scoped intent + outbox in transaction
        A-->>U: 202 Accepted + commandId
        I-->>B: Outbox publisher sends command reference
        B-->>W: Delivery (may duplicate/arrive late)
        W->>W: Verify origin + load trusted intent + idempotency
        W->>P: Reauthorize/verify bounded grant + current state
        P-->>W: Permit / Deny / Indeterminate
        alt Permit and conditional write succeeds
            W->>D: Approve order by tenant/state/approver/version
            D-->>W: Commit + outbox OrderApproved
        else Deny or stale
            W->>D: Record rejected/conflict status, do not approve
        end
    else Not Permit
        A-->>U: Reject; create no effective intent
    end
```

- **Ingress PEP:** blocks under-privileged requests, creates narrow-scoped intents, prevents clients from building trusted contexts.
- **Consumer/command PEP:** re-checks permissions/grant origins before side effects; **brokers do not replace PEPs**.
- **PDP:** evaluates actor, action, resource, context, and policy combining rules; returns `Permit`, `Deny`, or `Indeterminate`.
- **PIP:** provides actor status, memberships, permissions, grants, owner/ACLs, resource state, and revisions from authoritative sources.
- **PAP:** governs the permission catalog, permitted system commands, delegations, proof lifetimes, retry rules, and policy versions.

If a worker only sees `commandId` while the intent store is unreachable, it must never “reconstruct the intent” from the payload and allow it. That is an **unprovable authority** case; fail closed, perform controlled retries, or park per error handling.

## 8. Designing command intents and message envelopes

A contract must separate **business intent** from **authorization evidence** and **transport metadata**:

| Field | Example | Security rule |
|---|---|---|
| `commandId` | `cmd-873` | Server-generated ID; for idempotency and audit, not permission |
| `type/action` | `ApproveOrder` / `order:approve` | Server-defined; handlers never accept free-form actions to downgrade guards |
| `actorId` | `user:mai` | Derived from ingress AuthN, locked in server-side intent |
| `tenantId` | `alpha` | Verified membership; real resource must share tenant |
| `resourceId/type` | `O-42` / `order` | Canonical object loaded from domain service |
| `purpose` | `approval-workflow` | May require purpose policies; never trust client-entered reasons |
| `issuedBy/audience` | `order-api` / `order-approval-worker` | Only permitted service emits, only right consumer accepts |
| `createdAt/expiresAt` | Server timestamps | Old/expired commands do not stay valid automatically |
| `expectedVersion` | `8` | Prevents applying commands after resource changed while queued |
| `authzMode` | `current-authority` | Defines whether to recheck or use scoped grant/snapshot |
| `grantRef` | `null` or verified ID | With offline grants, check issuer, scope, TTL, revocation |
| `status` | `queued/processing/applied/rejected` | Drives retries/duplicates; durable state |
| `correlation/causation` | `req-588` | Links source request/events; grants no permissions |

Example of a **server-persisted intent**:

```json
{
  "id": "cmd-873",
  "action": "order:approve",
  "actorId": "user:mai",
  "tenantId": "alpha",
  "resourceType": "order",
  "resourceId": "O-42",
  "issuedBy": "order-api",
  "audience": "order-approval-worker",
  "createdAt": "2026-11-28T09:10:00Z",
  "expiresAt": "2026-11-28T09:20:00Z",
  "expectedResourceVersion": 8,
  "authzMode": "current-authority",
  "grantRef": null,
  "policyVersionAtRequest": "orders-v4",
  "status": "queued"
}
```

The example uses fixed dates for readability; **this is not a default lifetime for real systems**. Workers must use server clocks, validate runtime data, and query intent state at the source. Never store Mai's bearer/refresh tokens in the queue merely to prove she logged in.

### Options for conveying authority across queues

**Option A – trusted intent reference:** broker carries `commandId`. Worker reads the DB/store holding the intent issued by the API after authz, then **rechecks**. Suitable when fast revocation is required and current authority stores are reachable.

**Option B – issuer-minted authorization grant:** worker verifies a grant bound to actor, action, resource, tenant, audience, and expiry, with revocation/introspection mechanisms. Suitable for offline jobs permitted by policy.

**Option C – signed assertion/snapshot:** usable across distributed services when decisions must hold for a bounded period, **but** requires defining issuer, algorithm, audience, replay protection, field bindings, max TTL, and revocation status. Never treat a validly signed JWT automatically as current object-level permission.

No single option fits every scenario. What matters most is a **verifiable authority contract** at commit time.

## 9. TypeScript: pure policy for the ApproveOrder command

This example selects **current-authority** and a human user actor. The ingress API only issues intents if permitted at receipt; the worker loads the server-side intent and checks permissions **again** at execution. Commands must be issued by `order-api` for `order-approval-worker`, with no multi-hop delegation grants. This is a sample policy, not exhaustive for all systems.

### 9.1. Verified data types

```ts
type Action = "order:read" | "order:approve";

type ApproverFacts = Readonly<{
  id: string;
  active: boolean;
  memberTenantIds: readonly string[];
  permissionsByTenant: Readonly<Record<string, readonly Action[]>>;
  approvalLimitMinorByTenant: Readonly<Record<string, number>>;
}>;

type VerifiedSession = Readonly<{
  subjectId: string;
  activeTenantId: string;
  valid: boolean;
  recentMfa: boolean; // verified by IdP/session authority
}>;

type Order = Readonly<{
  id: string;
  tenantId: string;
  createdById: string;
  assignedApproverId: string;
  status: "draft" | "submitted" | "approved" | "cancelled";
  amountMinor: number;
  version: number;
}>;

type CommandIntent = Readonly<{
  id: string;
  actorId: string;
  tenantId: string;
  resourceType: "order";
  resourceId: string;
  action: "order:approve";
  issuedBy: "order-api";
  audience: "order-approval-worker";
  authzMode: "current-authority";
  createdAtMs: number;
  expiresAtMs: number;
  expectedResourceVersion: number;
  policyVersionAtRequest: string;
  status: "queued" | "processing" | "applied" | "rejected";
}>;

type Decision = Readonly<{
  effect: "Permit" | "Deny" | "Indeterminate";
  reason: string;
}>;

const deny = (reason: string): Decision => ({ effect: "Deny", reason });
const uncertain = (reason: string): Decision =>
  ({ effect: "Indeterminate", reason });
const permit = (): Decision =>
  ({ effect: "Permit", reason: "order_approval_permitted" });

function decideOrderApproval(
  actor: ApproverFacts,
  order: Order,
  tenantId: string,
): Decision {
  if (!actor.id || !order.id || !order.tenantId ||
      !order.createdById || !order.assignedApproverId ||
      !Array.isArray(actor.memberTenantIds) ||
      !Number.isSafeInteger(order.amountMinor) || order.amountMinor < 0 ||
      !Number.isSafeInteger(order.version) || order.version < 0)
    return uncertain("required_attribute_invalid");

  if (!actor.active || !actor.memberTenantIds.includes(tenantId) ||
      order.tenantId !== tenantId)
    return deny("actor_or_tenant_not_eligible");

  const permissions = actor.permissionsByTenant[tenantId];
  const limit = actor.approvalLimitMinorByTenant[tenantId];
  if (!Array.isArray(permissions) ||
      !Number.isSafeInteger(limit) || limit < 0)
    return uncertain("entitlement_or_limit_unavailable");
  if (!permissions.includes("order:approve"))
    return deny("function_permission_missing");

  if (order.status !== "submitted")
    return deny("order_not_submitted");
  if (order.assignedApproverId !== actor.id)
    return deny("not_assigned_approver");
  if (order.createdById === actor.id)
    return deny("maker_checker_violation");
  if (order.amountMinor > limit)
    return deny("approval_limit_exceeded");

  return permit();
}
```

`decideOrderApproval` combines **tenant + action permissions**, object-level assignee, state, maker-checker, and limits. These checks are not authentication; **actor facts must be loaded by the PIP from authoritative sources**. In multi-currency products, limits must be checked with matching currency/units—never compare amounts across different currencies simply because both are integer minor units.

### 9.2. Checking at ingress and when the worker uses the intent

```ts
const MAX_COMMAND_AGE_MS = 10 * 60_000;
const CURRENT_POLICY_VERSION = "orders-v4";

function authorizeEnqueueApprove(
  actor: ApproverFacts,
  session: VerifiedSession,
  order: Order,
): Decision {
  if (!session.valid || !session.recentMfa ||
      session.subjectId !== actor.id)
    return deny("ingress_session_or_mfa_invalid");
  return decideOrderApproval(actor, order, session.activeTenantId);
}

function authorizeExecuteApprove(
  actor: ApproverFacts,
  intent: CommandIntent,
  order: Order,
  nowMs: number,
): Decision {
  if (!Number.isFinite(nowMs) ||
      !Number.isFinite(intent.createdAtMs) ||
      !Number.isFinite(intent.expiresAtMs))
    return uncertain("invalid_time");
  if (intent.issuedBy !== "order-api" ||
      intent.audience !== "order-approval-worker" ||
      intent.authzMode !== "current-authority" ||
      intent.action !== "order:approve" ||
      intent.resourceType !== "order" ||
      intent.resourceId !== order.id ||
      intent.actorId !== actor.id ||
      intent.tenantId !== order.tenantId)
    return deny("command_binding_mismatch");

  if (intent.status !== "queued" && intent.status !== "processing")
    return deny("intent_not_executable");
  if (intent.createdAtMs > nowMs ||
      nowMs >= intent.expiresAtMs ||
      intent.expiresAtMs - intent.createdAtMs > MAX_COMMAND_AGE_MS)
    return deny("command_expired");

  // Sample strategy: obsolete policies do not continue automatically.
  if (intent.policyVersionAtRequest !== CURRENT_POLICY_VERSION)
    return deny("intent_policy_version_obsolete");
  if (!Number.isSafeInteger(intent.expectedResourceVersion) ||
      intent.expectedResourceVersion !== order.version)
    return deny("resource_version_changed");

  // Does not require browser session still open at execution: uses current
  // user authority and intent provenance, not an old refresh token.
  return decideOrderApproval(actor, order, intent.tenantId);
}
```

**At ingress**, the worker or API does not trust `mfa:true` from the payload: `recentMfa` comes solely from the IdP/session authority. **At execution**, the example checks current authority without requiring the browser session to stay open. If an action demands live user presence **at execution time** (e.g., very high-value disbursements), this model **is insufficient**; use shorter grant lifetimes, step-up/approval, or synchronous operations per policy.

### 9.3. Authorization invariants

| Invariant | Enforcement step |
|---|---|
| Actor authenticated at ingress | `VerifiedSession.subjectId == actor.id` |
| User holds `order:approve` in real tenant | `permissionsByTenant[tenant]` from PIP |
| Order is assigned, not self-created | `assignedApproverId`, `createdById` from DB |
| Command came only from right issuer to right audience | `issuedBy`/`audience` **verified at adapter layer**, never trusted from strings alone |
| Command resource/tenant/action untampered | Intent from server store and exact binding in `authorizeExecuteApprove` |
| Permissions revoked before execution cannot be used | `decideOrderApproval` reads current entitlements per freshness SLA |
| Old commands do not live forever | Timestamps/TTL, policy version, and intent status |
| Order changed while queued cannot be blindly approved | `expectedResourceVersion` and DB write predicate |

**Never use `as CommandIntent` type assertions to trust broker messages.** Inputs from queues/DBs/services must be runtime-validated; only authoritative adapters may mark data as verified. `issuedBy="order-api"` in data **is meaningful only** when the record was written by a trusted source or carries verified issuer proof.

## 10. Ingress PEP: creating intents instead of authorizing payloads

The controller below illustrates the HTTP ingestion path. The handler forbids clients from choosing `actorId`, `action`, `tenantId`, `approverId`, or `status`. It accepts only the order ID, valid business parameters, and an idempotency key bound to owner/scope.

```ts
// Pseudocode: helpers supplied by framework, authn service, and repositories.
async function requestOrderApproval(req: HttpRequest) {
  const session = await requireVerifiedUserSession(req);
  const actor = await subjectPip.loadCurrentFacts(session.subjectId);
  const orderId = validateOrderId(req.params.orderId);
  const order = await orders.getInTenant(
    orderId, session.activeTenantId,
  );
  if (!actor || !order) return genericNotFoundOrDenied();

  const decision = authorizeEnqueueApprove(actor, session, order);
  await auditDecision({
    actorId: actor.id, action: "order:approve",
    tenantId: session.activeTenantId, resourceId: order.id,
    decision, requestId: req.requestId,
  });
  if (decision.effect !== "Permit") return denyOrUnavailable(decision);

  // Inside transaction: bind request identity/action/scope;
  // recheck required revision and save intent + outbox consistently.
  const command = await intents.createAndPublishViaOutbox({
    actorId: actor.id,
    action: "order:approve",       // SERVER-chosen, not from body
    tenantId: session.activeTenantId,
    orderId: order.id,
    expectedVersion: order.version,
    authorizationMode: "current-authority",
    idempotencyKey: validateIdempotencyKey(req),
    maxDurationMs: MAX_COMMAND_AGE_MS,
  });
  return command.created
    ? accepted({ commandId: command.id, state: "queued" })
    : conflictOrExistingCommand(command);
}
```

This is **pseudocode**, not a platform-provided function. `createAndPublishViaOutbox` must handle races/versions and idempotency; performing separate uncoordinated steps like inserting intent, publishing to the broker, and then committing can create “ghost commands” or lost commands. If pre-side-effect auditing is a mandatory obligation, audit write failures must block enqueueing.

### 202 Accepted is not an approval certificate

A `202 Accepted` response only confirms acceptance for **asynchronous processing** per contract. Clients may poll `GET /commands/:id` for progress, yet that endpoint also needs **object-level authorization on the command intent/job**. Knowing a `commandId` must not let another user view actor, order, amount, or sensitive error details.

## 11. Consumer PEP: every delivery must pass authorization

The worker receives only a reference; **every delivery**, including retries, must look up the valid intent and verify actor/resource/policy. Illustrative flow:

```ts
// Pseudocode: broker transport already verified publish origin and message schema.
async function handleApproveCommand(message: BrokerMessage) {
  const commandId = validateCommandId(message.commandId);
  const intent = await intentStore.loadVerified(commandId);
  if (!intent) return rejectUntrustedOrMissingCommand(commandId);

  // Duplicate delivery: do not repeat already-committed operations.
  if (intent.status === "applied")
    return acknowledgeAlreadyApplied(intent.id);
  if (intent.status === "rejected")
    return acknowledgeTerminalRejection(intent.id);

  // Never use actorId/tenantId self-declared by the message.
  const actor = await subjectPip.loadCurrentFacts(intent.actorId);
  const order = await orders.getInTenant(
    intent.resourceId, intent.tenantId,
  );
  if (!actor || !order)
    return markCommandDeniedWithoutEffects(intent.id);

  const decision = authorizeExecuteApprove(
    actor, intent, order, Date.now(),
  );
  await auditDecision({
    actorId: actor.id,
    action: "order:approve",
    tenantId: intent.tenantId, resourceId: order.id,
    commandId: intent.id, decision,
  });

  if (decision.effect === "Indeterminate")
    return retryOrParkWithoutEffects(intent.id);
  if (decision.effect !== "Permit")
    return markCommandDeniedWithoutEffects(intent.id);

  // Must be transactional/atomic; intent lock/idempotency
  // plus conditional write and event outbox. Never bare updateById.
  return commandTransaction.applyApprovalIfCurrent({
    commandId: intent.id,
    tenantId: intent.tenantId,
    orderId: order.id,
    actorId: actor.id,
    expectedOrderVersion: order.version,
    authorizedMaxAmountMinor:
      actor.approvalLimitMinorByTenant[intent.tenantId],
  });
}
```

**This code must not be copied verbatim to production**: the adapters do not yet implement message/issuer verification, validation, locking, system permissions, tenant active checks, timeouts, or transactions. It illustrates the security gate **before side effects**. The terminal-state checks above are an optimization; the transaction/lock **must still re-verify** to stop two workers from applying the same command simultaneously; see the state and transaction sections below.

### Why must the consumer still authenticate message origin?

An attacker might gain control of a publish topic, emit schema-invalid JSON, or replay an old message if broker ACLs are misconfigured. Even when the store only takes an ID, the consumer must check **broker ACLs/mTLS/producer identity** and rely exclusively on **server-written intents**. The broker proves “where the message was transported from”; the intent/PDP proves “which actor is permitted to do what.” The two layers complement rather than replace one another.

## 12. PostgreSQL: storing scoped command intents and preventing replay

A simple schema can separate the **command intent** table from the **outbox** and domain tables. Key fields include source actor, tenant, immutable action/resource, TTL, expected version, status, and idempotency:

```sql
CREATE TABLE order_approval_intents (
  id                      TEXT PRIMARY KEY,
  tenant_id               TEXT NOT NULL,
  actor_id                TEXT NOT NULL,
  order_id                TEXT NOT NULL,
  action                  TEXT NOT NULL
                           CHECK (action = 'order:approve'),
  issuer_service          TEXT NOT NULL
                           CHECK (issuer_service = 'order-api'),
  audience                TEXT NOT NULL
                           CHECK (audience = 'order-approval-worker'),
  authz_mode              TEXT NOT NULL
                           CHECK (authz_mode = 'current-authority'),
  expected_order_version  BIGINT NOT NULL
                           CHECK (expected_order_version >= 0),
  policy_version          TEXT NOT NULL,
  idempotency_key         TEXT NOT NULL,
  request_fingerprint     TEXT NOT NULL,
  status                  TEXT NOT NULL
                           CHECK (status IN (
                             'queued', 'processing', 'applied', 'rejected'
                           )),
  created_at              TIMESTAMPTZ NOT NULL,
  expires_at              TIMESTAMPTZ NOT NULL,
  updated_at              TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CHECK (expires_at > created_at),
  UNIQUE (tenant_id, actor_id, action, idempotency_key)
);

CREATE INDEX order_approval_intents_pending_idx
ON order_approval_intents (tenant_id, status, expires_at);
```

`request_fingerprint` is a digest/canonical hash of the **critical business parameters** (resource, action, tenant, normalized body) so the same idempotency key cannot **switch to a different command**. When an existing key arrives, return the prior command's status only if the fingerprint and scope/actor match; otherwise reject with conflict. Never expose another actor's command metadata just because a key was guessed.

This schema is illustrative: add constraints/foreign keys to resources and tenants when DB layout allows, key size/format limits, identity namespace controls, write-layer immutability, retention, partitioning, and monitoring. `UNIQUE` curbs duplicate commands at **ingress**, but does not replace idempotency/locking checks at the **consumer**.

### Creating intent and outbox in the same transaction

A trustworthy sequence:

```text
BEGIN TRANSACTION
  Validate conditions enforceable in transaction / compare versions
  INSERT command_intent with verified actor/action/tenant/resource
  INSERT outbox_event("order.approve.requested.v1", commandId)
COMMIT

Outbox publisher reads event after commit and publishes to broker.
```

If commit fails, **no valid event** enters the outbox. If the broker is temporarily unreachable, the outbox event persists for the publisher to retry. If the publisher sends and crashes before marking sent, duplicates can occur: **consumers need idempotency**. Outbox gives “emit event after commit,” which is stronger than publishing pre-commit; it **does not automatically guarantee end-to-end exactly-once delivery across the broker**.

### Producer controls

Only authorized services/roles may insert into intent/outbox tables or publish to command topics. If clients can call an admin API to insert `order_approval_intents` with an arbitrary `actor_id`, the “intent from DB” mechanism is still spoofable. Restrict database roles, networks, topic publish ACLs, verify mTLS, and **lock down direct write paths** to command tables. Never confuse a schema-valid row with an authorized row.

## 13. Command application transaction: blocking TOCTOU, duplicates, and double side effects

Suppose a worker reads O-42 at `version=8` with Mai as assigned approver. Before writing, another service changes the approver or cancels the order. If code does:

```ts
// WRONG: checks stale snapshot, writes without state predicates.
if (oldOrder.assignedApproverId === actor.id) {
  await db.orders.updateById(oldOrder.id, { status: "approved" });
}
```

the command can approve the order after policy/object state changed. Repositories need write-time predicates:

```sql
UPDATE orders AS o
SET status = 'approved',
    approved_by = :verifiedActorId,
    approved_at = CURRENT_TIMESTAMP,
    version = o.version + 1
WHERE o.id = :canonicalOrderId
  AND o.tenant_id = :verifiedTenantId
  AND o.assigned_approver_id = :verifiedActorId
  AND o.created_by_id <> :verifiedActorId
  AND o.status = 'submitted'
  AND o.amount_minor <= :verifiedApprovalLimitMinor
  AND o.version = :expectedOrderVersion
RETURNING o.id, o.tenant_id, o.version;
```

**This SQL does not replace checking the actor's `order:approve` permission.** The user must be verified by PIP/PDP to hold permission in the tenant before the worker uses DB credentials. Limits, MFA, or group permissions in external services can change between PDP and commit: enforce consistency/epochs/rechecks commensurate with risk, since a database transaction cannot lock permission data in another service.

### Minimal transaction to apply and emit event

```sql
BEGIN;

-- Lock command row so two workers cannot apply the same command concurrently.
SELECT id, tenant_id, actor_id, order_id, status,
       expected_order_version, expires_at
FROM order_approval_intents
WHERE id = :verifiedCommandId
  AND tenant_id = :verifiedTenantId
FOR UPDATE;

-- Application must abort if no row, terminal status,
-- expired, identity/intent binding invalid, or policy is not Permit.
-- Then execute conditional UPDATE orders above.
-- If UPDATE does not return exactly one row, do not create OrderApproved;
-- record rejected/conflict status per contract.

-- ONLY when conditional UPDATE returns exactly one row:
INSERT INTO outbox_events (
  event_id, event_type, tenant_id, aggregate_id,
  correlation_id, created_at
)
VALUES (
  :serverEventId, 'OrderApproved', :verifiedTenantId,
  :canonicalOrderId, :verifiedCommandId, CURRENT_TIMESTAMP
);

UPDATE order_approval_intents
SET status = 'applied', updated_at = CURRENT_TIMESTAMP
WHERE id = :verifiedCommandId
  AND tenant_id = :verifiedTenantId
  AND status IN ('queued', 'processing');

COMMIT;
```

This is a **conditional SQL sequence with application branching**, not a standalone verbatim script: the application inspects the `SELECT ... FOR UPDATE` row, the `UPDATE orders` and `UPDATE intent` results, and **rolls back if any mandatory step fails**. To stop distinct duplicates from creating side effects, business unique/invariant constraints or idempotent downstream event handlers are also required; terminal status blocks **the same command ID**.

Across separate databases/services, payments, inventory, and emails cannot be wrapped in a single local ACID transaction. Use **sagas/compensation, idempotency, outbox/inbox**, and authorization policies at each side-effect-owning service; never claim “a single transaction handles all distributed side effects.”

### State machine preventing re-execution

```mermaid
stateDiagram-v2
    [*] --> queued: Ingress Permit + commit
    queued --> processing: Worker claim / lock
    processing --> applied: Authorization + DB commit
    processing --> rejected: Deny / stale / conflict
    processing --> queued: Transient error + controlled retry
    queued --> rejected: Expired / cancelled / permissions revoked
    applied --> [*]
    rejected --> [*]
```

For `processing` stuck due to a dead worker, design leases/timeouts, fencing tokens, and recovery so two workers cannot both commit. **At-least-once delivery** and retries can duplicate messages; applications should aim for **effectively-once side effects** using atomic states + idempotency rather than assuming brokers guarantee exactly-once for every resource.

## 14. Idempotency, replays, and command injection

A message may arrive twice or more due to network timeouts, broker redeliveries, consumer crashes, or repeated user clicks. **Authorization and idempotency protect two different things**:

- Authorization answers: is the actor/principal allowed to perform the action on the resource?
- Idempotency answers: may **the same valid request** be applied repeatedly to cause duplicate side effects?

For `ApproveOrder`, an order may be allowed to transition `submitted → approved` only once. For `RefundPayment`, repeating a command risks **refunding twice**; idempotency by payment/refund ID, transaction state, and downstream contract is essential.

Control points:

1. **Protect ingress:** rate limit, validate schema/type/size, authenticated producers, action permissions, never allow clients to publish directly to privileged topics.
2. **Bind idempotency keys:** tie to subject/tenant/action/resource/body; conflict if an existing key is reused with different contents.
3. **Atomic lock/claim:** two workers receiving the message cannot both commit; track status and fencing/revisions when needed.
4. **Re-enforce on retry:** roles/tenants/objects can change after the first attempt; never reuse a cached `Permit` from hours ago.
5. **Event outbox/inbox:** downstream consumers also deduplicate; event IDs are not permissions for new side effects.
6. **Audit correlation:** record `commandId`, `messageId`, `attempt`, and outcome; separate retries of transient errors from new commands with new user intents.

### “Retry” must never become a bypass mechanism

Never let handlers set `skipAuthorization=true` when `deliveryCount > 1` or `retry=true`. If the consumer cannot reach the PDP during a retry, it must **pause/park** or act under a policy-approved proof—never apply because “it was probably checked earlier.”

## 15. Deadlines, TTLs, revocation, and consistency

Example:

```text
T1: Mai has order:approve; command is enqueued.
T2: Admin revokes Mai's approver role.
T3: Consumer pulls command off queue.
T4: Worker tries to approve order.
```

Under the **current-authority** model in this lesson, at T3/T4 the worker must re-read Mai's permissions and **Deny**. If a product allows an **approved immutable intent** to proceed despite Mai losing her role, it requires explicit policy, approval, scope, expiry, audit, and revocation rules—never an assumption inferred from the queue having accepted the message.

| Attribute/event | Impact under sample current-authority |
|---|---|
| Actor locked or no longer a tenant member | Must not apply command |
| `order:approve` role/permission revoked | Must not apply |
| Order changes tenant or assignee | Binding/predicate fails |
| Order approved/cancelled or version changed | Stale command; never retry bypassing version |
| Intent past expiry | Must not apply even if actor regains permissions |
| Intent cancelled or rejected | Duplicate delivery only acknowledges terminal state |
| Policy version changed | Revalidate/migrate/reissue per policy; strict example denies |
| PDP timeout | `Indeterminate`, zero side effects, retry/park per contract |

**Expiration of a user login token** does not necessarily cancel a valid offline job, nor does an expired token let workers reuse it indefinitely. Separate **user login evidence at ingress**, **authority grants for offline execution**, and **the principal's authority state at execution time**.

### Authorization caching in workers

Cache keys must include at least actor/principal, action, resource, tenant, policy/entitlement revision, and critical context (grants/sessions, expiry, assurance). A cached `Permit` keyed only by `actorId` or `commandType` can be misapplied to another object or tenant. Cache TTL must not exceed proof expiry and must support invalidation/rechecks matching the revocation SLA; **never** fall back to stale caches when PIP/PDP is unavailable.

## 16. Events creating new commands: never propagate implicit permissions through workflows

A valid event can be a **trigger**, yet does not implicitly grant permissions for every side effect:

```text
OrderApproved event
   │
   ├── Inventory service  → ReserveStock command
   ├── Billing service    → CapturePayment command
   └── Notification svc   → SendApprovalEmail command
```

The three resulting commands are handled by **three services owning different resources**. Each service must protect its own actions:

| Triggered command | Suitable principal/authority | What must never be done |
|---|---|---|
| `ReserveStock` | System workflow principal allowed to hold stock for approved orders | Trusting any unverified event to deduct arbitrary inventory |
| `CapturePayment` | Payment workflow with dedicated authorization/transaction policy | Treating `OrderApproved` as unlimited user consent to charge |
| `SendApprovalEmail` | Notification worker allowed to send to purpose-scoped recipients | Extracting emails/sensitive files from events without field policies |

A service can use a **system principal** for automated steps if policy allows, yet that system principal must have specific permissions, tenant scopes, resource contexts, states, and limits. **Never impersonate the approving user to make the payment service bypass new policies.**

### Distinguish event provenance from authorization

Even when an event comes from the authenticated order service, the payment service may still need to verify the order remains approved, currency/amount match, payment intent was approved, and funds are uncaptured. Event producer identity proves **event origin**, not that `CapturePayment` is unconditionally authorized.

Events arriving late, twice, or **out of order** are normal in distributed architectures:

```text
OrderCancelled(version=10) arrives at consumer first
OrderApproved(version=9) arrives at consumer second
```

Consumers must not use old events to **restore approved state** or emit commands causing side effects against current state. Use aggregate/versions, state machines, deduplication, and business transition rules. Adding `version` alone does not guarantee ordering unless the consumer compares and enforces it properly.

### Sagas are not bypass paths

Sagas split workflows across services and may issue **compensating commands** like `ReleaseStock` after `CapturePayment` fails. Compensation may require a dedicated system workflow policy, never `skipAuth` letting workers call arbitrary reversals. Bind saga ID, tenant, order, committed source step, item/amount bounds, idempotency, and audit.

## 17. Admin commands, tenant isolation, and resource permissions

Privileged commands require separate permissions:

| Command | Action to evaluate | Example checks beyond functional permission |
|---|---|---|
| `AssignRole` | `user_role:assign` | Granted role on grantability allowlist, target in right tenant |
| `TransferOrderOwner` | `order:transfer_owner` | Actor has can-transfer, valid recipient, version |
| `DeleteReport` | `report:delete` | Owner/ACL, retention hold, status, tenant |
| `RefundPayment` | `payment:refund` | Limits, currency, payment state, approval |
| `ReplayDeadLetterMessage` | `queue:replay` | Who may replay which messages; **replay never skips command authz** |
| `CancelCommand` | `command:cancel` | Initiator/scoped admin only; command not yet applied |

An admin holding `queue:replay` does not gain authority to create unauthorized `payment:refund` commands; replays must verify command existence, trusted origin, scope, and authorization at the consumer. Likewise, an operator allowed to **inspect** a DLQ does not automatically gain access to view PII payloads of other tenants.

### Tenant context in background work

Workers have no browser `activeTenantId`. They must take the tenant from **server-issued intents**, verify tenant/actor/resource alignment, and use isolated transactions/data access:

```sql
-- Read only orders matching the authoritative intent's tenant.
SELECT id, tenant_id, assigned_approver_id, status, version
FROM orders
WHERE id = :trustedOrderId
  AND tenant_id = :trustedIntentTenantId;
```

Never run `WHERE id=:id` and trust a tenant name in a broker header, nor reuse a DB connection pool carrying the previous job's tenant context. When using PostgreSQL RLS, set tenant context **transaction-locally** and clean/reset scopes properly; RLS adds defense in depth without replacing functional or workflow permissions.

### Batch commands and commands on collections

`ApproveOrders(["O-42","O-99"])` must verify **each order individually**, never checking the first order and approving the whole batch. Policies must specify **all-or-nothing** or **authorized subset**; when returning partial results, avoid disclosing out-of-scope objects. For large batches, queries/streams must preserve tenant, row-level, state, and limit checks before generating per-record events. `order:bulk_approve` may also need a separate permission beyond `order:approve` if bulk impact carries higher risk.

## 18. Handling Deny, Indeterminate, errors, and dead-letter queues

Not every unapplied command shares the same cause:

| Result | Appropriate behavior | Must never do |
|---|---|---|
| **Deny** due to missing permission / wrong actor / wrong tenant | Mark rejected, audit safe reason; zero side effects | Retry forever hoping permissions “open up” |
| **Deny** due to changed resource state/version | Conflict/stale; may require user to re-submit after review | Drop version predicates to “force completion” |
| **Indeterminate** due to PIP/PDP timeout | Retry with backoff, deadlines, circuit breakers, or park | Fall back to `allow=true` or stale cached Permits |
| **Malformed schema or unauthenticated origin** | Reject/quarantine/DLQ per operational security; block parser bombs | Write directly to DB from partial fields |
| **DB error before commit** | Safe idempotent retry; no domain event emitted yet | Report `applied` before transaction succeeds |
| **Lost response after commit** | Read intent/outbox status to determine outcome | Submit new command without idempotency |
| **Consumer crashes while processing** | Controlled lease/fencing/recovery | Let two workers claim ownership and commit twice |
| **Proof expired or revoked** | Reject; create new proof/intent via proper workflow if needed | Extend TTL or skip grant checks in worker |

**DLQs are not “authorization-free zones.”** Replaying from a DLQ must check the operator, message origin, schema, intent terminal state, tenant, and replay-time policy. A command Denied for lacking permissions should not be requeued until roles happen to change and then auto-execute; require an explicit re-grant/new command registration with a clear audit trail if the business wants to rerun it.

### What if a command is already applied before discovering the principal was revoked?

Revocation after a **valid commit** does not automatically undo actions that already occurred. Systems must separate effective revocation time, application time, and consistency guarantees. If reversal is needed, issue a **compensating command** with its own policy and audit; never rewrite `OrderApproved` history as though it never happened. For irreversible actions like sent emails or downloaded data, tight pre-side-effect checks are all the more critical.

## 19. Auditing and monitoring command authorization

Audits must answer **who requested**, **which service processed**, **which policy decided**, **which resource was affected**, and **whether side effects actually committed**.

### Audit at ingress

```json
{
  "eventType": "command.request_decision",
  "requestId": "req-588",
  "commandId": "cmd-873",
  "actorId": "user:mai",
  "action": "order:approve",
  "tenantId": "alpha",
  "resourceType": "order",
  "resourceId": "O-42",
  "policyVersion": "orders-v4",
  "decision": "Permit",
  "outcome": "intent_committed"
}
```

### Audit at consumer

```json
{
  "eventType": "command.execution_decision",
  "commandId": "cmd-873",
  "attempt": 2,
  "producerService": "order-api",
  "consumerService": "order-approval-worker",
  "actorId": "user:mai",
  "action": "order:approve",
  "tenantId": "alpha",
  "resourceId": "O-42",
  "resourceVersionChecked": 8,
  "policyVersion": "orders-v4",
  "decision": "Permit",
  "operationOutcome": "order_committed_version_9"
}
```

Audit **decision** and **operation outcome** are two distinct concepts. A `Permit` can accompany a DB conflict; a `202 Accepted` request can later become `rejected`. Never log tokens, signing secrets, passwords, OTPs, full orders/PII, broker credentials, or financial contents beyond audit needs. Restrict who can read audits, retention periods, and cross-tenant/service log correlation.

### Monitoring targets

- Ratios of `queued/processing/applied/rejected` commands, queue wait times, and age near expiry.
- `Deny` counts by function type, actor/tenant mismatch, expired grants, and resource version conflicts.
- `Indeterminate`/PDP timeouts, DLQ depth, retry counts, and expired processing leases.
- Duplicate deliveries, failed outbox publishes, duplicate apply attempts, and missing/out-of-order events.
- Anomalous access to privileged command topics, spoofed producers, and bulk command replays.
- Revocation lag and cached `Permit` staleness beyond SLA; worker RLS/tenant context errors.

Monitoring needs sensible thresholds/alerts so it neither floods logs nor becomes a dump for sensitive command payloads.

## 20. Common mistakes and mitigations

| Mistake | Vulnerability | Mitigation |
|---|---|---|
| Protecting only HTTP endpoints, skipping worker authz | BFLA via queue/RPC | Mandatory service/consumer PEP before side effects |
| Trusting `requestedBy`/`role` in messages | Spoofed actor | AuthN at ingress; server-issued actor/proof |
| Using broad service account in place of user rights | Confused deputy | Separate service identity from business principal |
| Producer may publish topic so has all permissions | Confusing broker ACL with RBAC | Require both producer trust and object/action policy |
| Scoping action only without checking resource ID | BOLA/IDOR | Canonical resource/tenant/ACL at consumer |
| Using tenant alpha role on beta resource | Cross-tenant access | Pin tenant from intent and verify membership/resource |
| Enqueued command stays Permitted forever | Privilege persistence | Recheck/short-lived grant/snapshot per policy |
| Skipping resource version check at write | TOCTOU | Conditional writes and state machines |
| Retries skip authz to raise success rate | Fail-open | Every retry evaluates permissions per SLA |
| Treating Command ID as credential | Replay/forced execution | Intent lookup, actor binding, issuer, and idempotency |
| Worker emits events before commit | Phantom events for unhappened state | Transactional outbox |
| Two workers apply same command twice | Double refund/approval/email | Locks/status/idempotency/outbox/inbox |
| Admin replays DLQ skipping policy | Operational privilege escalation | Dedicated replay action and consumer guards |
| Catching timeouts and returning allow | Indeterminate becomes Permit | Fail closed; park/retry without side effects |
| Logging full payloads/headers | PII/token leaks | Minimal audit metadata, protected logs |
| Treating `OrderApproved` as payment approval | Invalid privilege propagation | Authorize new commands at effect-owning services |
| Batch checks first object and processes all | Unauthorized batch mutations | Per-object decisions, explicit all-or-nothing/subset |
| Job reads live browser active tenant at runtime | Wrong tenant after switch | Trusted immutable intent tenant + DB predicates |

### Final rule of the messaging layer

**“A message arrived” does not mean “an action is allowed.”** Queues, brokers, topics, schemas, signatures, IdPs, and service credentials are only **parts** of the evidence. A complete decision also requires the exact action, right subject, canonical resource, tenant, object permissions/state, context, and freshness. Only when all conditions are proven may the consumer execute.

## 21. Command authorization testing matrix

Fixture setup:

- Tenant `alpha` has order `O-42`: createdBy `user:an`, assignedApprover `user:mai`, `submitted`, version 8, amount below limit. Order `O-99` has approver `user:binh`, and `O-77` is already `approved`.
- Tenant `beta` has order `B-17`; Mai lacks approve permission in beta.
- Mai holds `order:approve@alpha`, active, alpha membership, and fresh MFA at ingress. An holds only `order:read@alpha`.
- `order-api` is a registered producer; `order-approval-worker` is a valid consumer. Intent `cmd-873` binds Mai, alpha, O-42, version 8, 10-minute TTL, `current-authority`.
- Policy forbids Mai from approving self-created orders; `refund`, `bulk_approve`, `assign_role`, and `replay_dlq` have separate permissions.

| ID | Scenario | Mandatory outcome |
|---|---|---|
| C01 | Mai submits valid approve request, ingress checks Permit | Writes scoped intent/outbox; returns 202, not yet reported approved |
| C02 | Worker processes valid cmd-873, all current conditions hold | Order approved exactly once; intent applied; domain event emitted after commit |
| C03 | Viewer An tries sending ApproveOrder directly to API | Ingress Denies, zero effective commands created |
| C04 | Viewer An pushes message directly to broker with `role=approver` | Broker/consumer blocks; cannot fabricate trusted intent |
| C05 | Any actor sets `requestedBy=user:mai` in payload | Cannot impersonate Mai |
| C06 | Client sends `authorized=true` or `tenantId=alpha` | Client fields do not become permission proof |
| C07 | Valid service identity, but source user lacks `order:approve` | Worker rights do not substitute for business permissions |
| C08 | Worker receives message from producer unauthorized to publish topic | Reject/quarantine, zero side effects |
| C09 | Worker receives command ID missing from intent store | Never reconstructs authority from envelope |
| C10 | Message points to intent with different actor/tenant | Binding/lookup fails, does not apply |
| C11 | Mai has approve permission, but O-99 is assigned to Binh | Object-level Deny, O-99 unchanged |
| C12 | Mai attempts to approve B-17 in beta | Tenant membership/permission/resource boundary blocks |
| C13 | Mai attempts to approve already-approved O-77 | Workflow state blocks, no new event emitted |
| C14 | Mai attempts to approve an order Mai created herself | Maker-checker Deny |
| C15 | Amount exceeds Mai's granted limit | ABAC Deny, cannot raise limit via body |
| C16 | Mai submits command with expired/invalid browser session at ingress | No new intent created |
| C17 | Mai lacks fresh MFA when required at ingress | Command rejected or step-up required |
| C18 | Active intent runs after Mai closed her browser | May run under current-authority policy if execution conditions still hold |
| C19 | Mai's approver role revoked after enqueue, before execution | Current-authority recheck Denies |
| C20 | Mai's alpha membership revoked while command queued | Worker Denies, does not use old role |
| C21 | Mai locked out after enqueue | Worker Denies |
| C22 | Assigned approver changes from Mai to Binh before execution | Denied by object rule or version conflict |
| C23 | Order moves from submitted to cancelled before commit | Conditional UPDATE writes nothing and emits no OrderApproved |
| C24 | Command references O-42 while another envelope field claims O-99 | Worker trusts intent + canonical resource only |
| C25 | Intent passed TTL before delivery | Deny/reject, never self-extend |
| C26 | Message carries client timestamp or tampered payload clock | Trusted timestamps come from server/intent store |
| C27 | Wrong command issuer/audience edited in broker JSON | Rejected without trustworthy proof |
| C28 | Intent policy version obsolete/incompatible | Revalidate/migrate/reissue or Deny per policy |
| C29 | Duplicate delivery of cmd-873 after already applied | Idempotent acknowledge, no double approval/event |
| C30 | Two workers claim the same command simultaneously | Locks/fencing/atomic states stop double commit |
| C31 | Two different idempotency keys try approving O-42 | Domain status/version blocks second approval |
| C32 | Same key sent again with different payload (O-99) | Fingerprint conflict, does not mutate source command |
| C33 | Broker loses ACK and redelivers outbox message | Consumer dedupes cleanly, no duplicate side effects |
| C34 | Publisher emits event before DB commit rolls back | Design test catches phantom commit event |
| C35 | DB commits, consumer crashes before broker ACK | Redelivery does not re-execute command |
| C36 | PDP/PIP timeout at execution | Indeterminate, retry/park; zero side effects |
| C37 | PIP returns malformed permission/owner/tenant schema | Fail closed, never assume actor permitted |
| C38 | Queue payload oversized, schema invalid, or unknown type | Reject/quarantine, no default privileged dispatch |
| C39 | Admin replays Denied command from DLQ | Replay does not skip authz; requires valid new workflow/intent |
| C40 | Operator has `queue:replay` without `payment:refund` | Replay permission cannot perform refunds |
| C41 | `OrderApproved` v9 arrives after `OrderCancelled` v10 | Consumer does not resurrect stale state |
| C42 | `OrderApproved` event triggers `CapturePayment` | Payment service enforces its own policy/amount/status/idempotency |
| C43 | Notification consumer prepares email with restricted data | Field/recipient policy blocks unauthorized data |
| C44 | Batch approve O-42 + O-99, actor permitted only on O-42 | O-99 not approved; explicit all-or-nothing/subset semantics |
| C45 | Worker serves two tenants sequentially on same DB pool | Does not inherit tenant RLS context from previous job |
| C46 | System-retention command uses valid service principal | Permits only actions/resources in system policy scope |
| C47 | Service spoofs `userId=admin` during automated command | Self-declared impersonation rejected |
| C48 | Export/report download job uses read permission instead of export | BFLA blocks high-risk action, files not leaked |
| C49 | Another actor tries viewing cmd-873 status by ID alone | Command status API checks subject/tenant/object |
| C50 | Cached Permit for O-42 reused for O-99 or tenant beta | Cache scope/revision prevents misuse |
| C51 | Audit records Permit while DB conditional write returns 0 | Audit outcome says conflict/rejected, not approved |
| C52 | Mandatory audit fails before mutation | Do not apply if policy requires durable audit |
| C53 | `ReleaseStock` compensation triggered by fake saga ID | Service checks trusted saga state, tenant, resource, and workflow rights |
| C54 | Event handler processes notification twice on duplicate event | Inbox/idempotency stops unintended repeat emails |

### What must be asserted after every case

1. **Decision:** Permit/Deny/Indeterminate matches the **real** actor, tenant, action, and resource.
2. **Command state:** `queued/processing/applied/rejected` matches; no invalid terminal transitions.
3. **Domain DB:** only permitted orders change; status, approver, version, amount, and tenant remain untouched on Deny.
4. **Side effects:** no outbox/events, emails, payments, stock holds, or export files created without Permit.
5. **Audit:** includes actor/producer/consumer, resource, tenant, command ID, policy, and outcome; zero secrets.
6. **Runtime:** retries never loop forever; DLQ/quarantine never expose credentials or leak cross-tenant data.

**The test suite must include positive cases**, such as C01/C02/C46; an implementation that always Denies could pass all negative tests while failing business functionality. Beyond unit tests, use broker + DB integration tests injecting races, duplicates, revocations, and timeouts to prove protection at commit points.

## 22. TypeScript unit tests for policy and state

The examples below use the types/functions from section 9 and Jest/Vitest `expect` syntax. These are pure decision tests; they do not test broker ACLs, message signatures, real intent stores, transactions, RLS, or outbox mechanics.

```ts
const NOW = 1_800_000_000_000;

const mai: ApproverFacts = {
  id: "user:mai",
  active: true,
  memberTenantIds: ["alpha"],
  permissionsByTenant: {
    alpha: ["order:read", "order:approve"],
  },
  approvalLimitMinorByTenant: { alpha: 10_000_000 },
};

const session: VerifiedSession = {
  subjectId: "user:mai",
  activeTenantId: "alpha",
  valid: true,
  recentMfa: true,
};

const order42: Order = {
  id: "O-42",
  tenantId: "alpha",
  createdById: "user:an",
  assignedApproverId: "user:mai",
  status: "submitted",
  amountMinor: 6_000_000,
  version: 8,
};

const intent: CommandIntent = {
  id: "cmd-873",
  actorId: "user:mai",
  tenantId: "alpha",
  resourceType: "order",
  resourceId: "O-42",
  action: "order:approve",
  issuedBy: "order-api",
  audience: "order-approval-worker",
  authzMode: "current-authority",
  createdAtMs: NOW - 1_000,
  expiresAtMs: NOW + 60_000,
  expectedResourceVersion: 8,
  policyVersionAtRequest: "orders-v4",
  status: "queued",
};

// A. Ingress: Actor must be logged in with proper session/assurance.
expect(authorizeEnqueueApprove(mai, session, order42).effect)
  .toBe("Permit");
expect(authorizeEnqueueApprove(
  mai, { ...session, recentMfa: false }, order42,
).effect).toBe("Deny");
expect(authorizeEnqueueApprove(
  mai, { ...session, subjectId: "user:an" }, order42,
).effect).toBe("Deny");

// B. Object and function: Right tenant role, insufficient object rights.
expect(decideOrderApproval(
  mai, { ...order42, assignedApproverId: "user:binh" }, "alpha",
).effect).toBe("Deny");
expect(decideOrderApproval(
  mai, { ...order42, createdById: "user:mai" }, "alpha",
).effect).toBe("Deny");
expect(decideOrderApproval(
  mai, { ...order42, amountMinor: 30_000_000 }, "alpha",
).effect).toBe("Deny");
expect(decideOrderApproval(
  mai, { ...order42, tenantId: "beta" }, "alpha",
).effect).toBe("Deny");
expect(decideOrderApproval(
  { ...mai, permissionsByTenant: { alpha: ["order:read"] } },
  order42, "alpha",
).effect).toBe("Deny");

// C. Execution: current-authority, scope/TTL/version must still hold.
expect(authorizeExecuteApprove(
  mai, intent, order42, NOW,
).effect).toBe("Permit");
expect(authorizeExecuteApprove(
  mai, { ...intent, resourceId: "O-99" }, order42, NOW,
).effect).toBe("Deny");
expect(authorizeExecuteApprove(
  mai, { ...intent, tenantId: "beta" }, order42, NOW,
).effect).toBe("Deny");
expect(authorizeExecuteApprove(
  mai, { ...intent, audience: "order-approval-worker" },
  { ...order42, version: 9 }, NOW,
).effect).toBe("Deny");
expect(authorizeExecuteApprove(
  mai, { ...intent, expiresAtMs: NOW - 1 }, order42, NOW,
).effect).toBe("Deny");
expect(authorizeExecuteApprove(
  mai, { ...intent, status: "applied" }, order42, NOW,
).effect).toBe("Deny");
expect(authorizeExecuteApprove(
  mai, { ...intent, policyVersionAtRequest: "orders-v3" },
  order42, NOW,
).effect).toBe("Deny");
expect(authorizeExecuteApprove(
  { ...mai, active: false }, intent, order42, NOW,
).effect).toBe("Deny");
expect(authorizeExecuteApprove(
  { ...mai, permissionsByTenant: { alpha: ["order:read"] } },
  intent, order42, NOW,
).effect).toBe("Deny");
```

### Integration tests matter more than pure unit tests

Run a real or transaction-backed database pipeline:

```text
Given:
  Mai has permission to approve O-42 version=8, order belongs to alpha.
  API creates intent cmd-873 with action order:approve.

When:
  Enqueue command.
  Before execution, admin revokes Mai's permission.
  Broker delivers and redelivers cmd-873.

Then:
  No order transitions to approved.
  No OrderApproved event is emitted.
  Intent is rejected or parked per policy, never marked applied.
  Audit records separate ingress Permit and execution Deny.
  Broker retries never turn Deny into Permit.
```

Another test: have worker A lock the intent, worker B receive a duplicate, and worker A commit DB/outbox before crashing prior to ACK. Worker B reads `applied` status and **does not apply twice**. Inspect order version, outbox event count, and command state directly rather than just handler return codes.

## 23. Case study: Refund approval queue

A multi-tenant financial service has:

| Refund | Tenant | Creator | Approver | State |
|---|---|---|---|---|
| `F-101` | `north` | An | Mai | `submitted` |
| `F-102` | `north` | Mai | Mai | `submitted` |
| `F-103` | `north` | Nam | Binh | `submitted` |
| `F-201` | `south` | An | Mai in south | `submitted` |

Mai has `refund:approve` in `north`, but lacks that permission in `south`. Policy requires MFA at issuance, maker-checker, limits, and worker permission recheck before commit. The API provides `POST /refunds/:id/approve-request` and publishes `ApproveRefund`.

Existing code:

```ts
// Intentionally WRONG for analysis.
async function enqueueRefund(req: HttpRequest) {
  await queue.publish("ApproveRefund", {
    refundId: req.params.id,
    userId: req.body.userId,
    tenantId: req.body.tenantId,
    approved: true,
  });
  return accepted();
}

queue.on("ApproveRefund", async message => {
  await database.refunds.update(message.refundId, {
    status: "approved",
  });
});
```

**Tasks:**

1. Identify all **authorization flaws** at ingress and consumer: missing AuthN, missing functional permissions, object policy, tenant boundary, actor binding, and state/version.
2. Distinguish **user Mai**, **API producer**, and **refund worker**. Why does the worker holding DB credentials not allow it to approve every refund?
3. For F-101, F-102, F-103, and F-201, what should the decision be in north/south assuming all other conditions hold?
4. Design a server-issued command intent including actor, action, tenant, resource, expiry, expectedVersion, policy mode, and idempotency key.
5. Write pseudocode checking authorization **at both times**: receiving the request and when the consumer prepares to commit.
6. Write SQL conditional updates scoped by tenant, approver, maker-checker, `submitted`, limits, and version; explain why updating by `refundId` alone is unsafe.
7. While the message waits, Mai's role is revoked or the refund changes approver: what must the worker do?
8. Two workers receive the same command; one commits and dies before ACK. Design dedup/locks/outbox so the refund is not paid twice.
9. `RefundApproved` triggers `SendPayment`. May the payment service treat the event itself as authorization to transfer money? Which policies and states are needed?
10. Create at least **12 test cases**, covering spoofed actor, cross-tenant, self-approval, stale version, replay, PIP timeout, spoofed broker producer, DLQ replay, auditing, and one positive case.

**Hints:** Mai can be permitted for F-101 if permissions, limits, session, and object pass; F-102 violates maker-checker; F-103 is not assigned to Mai; F-201 is in another tenant where Mai lacks approval permission. `ApproveRefund` is only a **command request**; only after a fresh Permit decision, conditional DB commit, and outbox event emission can the refund be considered approved. The payment service must enforce its own rules/authority for disbursing funds.

## 24. Implementation checklist and key takeaways

Before shipping an asynchronous command to production, verify:

1. **Commands have canonical actions:** the server decides `order:approve` or `refund:approve`, never trusting lower-privileged action names chosen by clients.
2. **Clear actor provenance:** user/service identities come from AuthN; separate actor, principal, producer, and consumer; never use self-declared `requestedBy`.
3. **Ingestion-time authorization:** check RBAC/ABAC, functional permissions, object/tenant, state, and assurance before issuing intents/jobs.
4. **Trustworthy intent/proof:** actor–action–resource–tenant–audience–TTL–version scope is server-minted and validated; never store raw client JSON alone.
5. **Execution-time authorization:** reauthorize or verify bounded grants/snapshots per contract; never treat enqueue-time Permit as infinite.
6. **Mandatory consumer PEP:** every delivery, retry, RPC, and DLQ replay goes through the same policy, never relying solely on broker ACLs/service accounts.
7. **Conditional DB writes:** verify canonical resource ID, tenant, owner/assignee/ACL, state, limits, and version right at commit.
8. **True idempotency:** bind keys by subject/scope/payload; use locks/leases/fencing, terminal statuses, and outbox/inbox dedup against double side effects.
9. **Transactional outbox:** emit `OrderApproved` only after commit; events must never assert states that never occurred.
10. **Event consumers have dedicated policies:** event provenance does not authorize arbitrary payments, notifications, inventory, or compensation.
11. **System commands are explicitly authorized:** service principals perform only actions within approved tenant/resource scopes and purposes.
12. **Timeouts/revocations fail closed:** PIP/PDP errors, expired grants, revoked roles, and stale commands never yield Permit via stale caches.
13. **Keep sensitive data safe:** minimize queue payloads, store no tokens/secrets; restrict access to logs/audits and DLQs.
14. **Protect command status/cancel/replay:** intents/jobs themselves are resources requiring object authorization; operators never bypass business rules.
15. **Test the full pipeline:** two tenants, two owners, changing permissions/roles, concurrency, duplicate delivery, broker spoofing, retries, DLQs, and saga/outbox.
16. **Audit and track outcomes:** record ingress decision, execution decision, and DB commit/event outcome separately; never claim `202` means executed.

**Key takeaway:** **Command authorization is the boundary between “a message requesting an action exists” and “the action is allowed to execute.”** A secure command requires a trustworthy actor/principal, functional permission, exact resource/tenant, valid scope and proof, valid business state, and **consumer-side checks before side effects**. Brokers, service credentials, intent IDs, events, or cached `Permit`s cannot replace that decision. Transactions, conditional writes, idempotency, and outboxes keep execution accurate when messages arrive late, duplicate, or permissions change.
