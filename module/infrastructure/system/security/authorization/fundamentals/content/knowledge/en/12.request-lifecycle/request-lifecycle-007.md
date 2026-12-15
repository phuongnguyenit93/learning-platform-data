# Enforce Decision — Enforcing Authorization Decisions in the Request Lifecycle

## Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **evaluating an authorization decision** (evaluate/decide) from **enforcing a decision** (enforce), recognizing the PEP's responsibility in a request lifecycle.
2. Design the principle **only a trustworthy final Permit proceeds**, bound to the exact subject, action, resource, tenant, and context; fail closed on Deny, NotApplicable, Indeterminate, timeouts, and malformed responses.
3. Properly fulfill **obligations**, filter returned data, and guard side-effecting operations on the server instead of relying on UI hiding.
4. Mitigate **time-of-check/time-of-use (TOCTOU)** via query conditions, versions, transactions, and appropriate permission revocation rules.
5. Test enforcement across REST, GraphQL, exports, attachments, and background jobs; record audits distinguishing the decision from the execution outcome.

## 1. What Does Enforcing a Decision Mean?

In authorization, the **Policy Decision Point (PDP)** evaluates a request and determines whether to **Permit** it or not; the **Policy Enforcement Point (PEP)** is the component that **applies that decision to the actual behavior of the system**. Put differently, the PDP answers *"Is this request allowed?"*, while the PEP guarantees *"The system performs only what was authorized."*

Consider a multi-tenant document management application:

- **Subject:** Minh, authenticated, an active `editor` in tenant `T-A`.
- **Action:** `document.update`.
- **Resource:** document `D-101`, tenant `T-A`, owner Minh, status `draft`.
- **Context:** session is valid; policy allows editing draft documents owned by the editor.

The PDP may return `Permit`. Yet if the handler then accepts the whole body and modifies `ownerId`, `tenantId`, and `status`, **enforcement is still broken**: a decision to edit content has been widened into ownership transfer, tenant transfer, or document approval.

**Enforcing a decision is not just writing `if (allow)`.** The PEP must constrain the exact **action, resource, allowed attributes, dataset, timing, and side effects** covered by the decision.

### Distinctions Across Request Lifecycle Steps

| Step | Responsibility | Example |
| --- | --- | --- |
| **Authenticate** | Establish the real caller and session state | Verify Minh via session/token |
| **Resolve request** | Map route to action and fetch real resource | `PATCH /documents/D-101` → `document.update` |
| **Collect attributes** | Load role, membership, owner, tenant, status | Retrieve `D-101.tenantId` from database |
| **Decide** | PDP evaluates RBAC/ABAC/relationship rules | `Permit` for Minh to edit `D-101` |
| **Enforce** | PEP blocks or restricts operation to granted scope | Update only allowed fields on that exact document |
| **Execute and audit** | Perform business logic, persist results and trail | Conditional update, audit, outbox |

**Authentication does not replace authorization.** A logged-in user may still be prohibited from editing a colleague's document, even within the same tenant and role.

## 2. Which Entry Paths Must the PEP Protect?

A real system can have many entry points:

- REST endpoints like `GET /documents/:id`, `PATCH /documents/:id`, `POST /documents/:id/share`.
- GraphQL queries/mutations, gRPC, WebSocket messages, or internal CLIs.
- File attachments, signed URLs, search/count/export APIs, and reporting tools.
- Background workers, schedulers, message consumers, or operations via service accounts.

Hiding a button in the UI improves UX, **it is not security enforcement**. Clients can craft HTTP requests, alter IDs, or call endpoints with no corresponding UI button.

Enforcement points may sit in middleware, controllers, command handlers, service layers, query filters, or the database layer. Responsibilities should be clearly assigned:

| Layer | Appropriate controls | Limitation if used alone |
| --- | --- | --- |
| **Gateway / API middleware** | Authentication, coarse route/action blocks, rate limits | Often lacks knowledge of resource owner and state |
| **Service / command handler** | Enforce policy on real action and resource, business guards | Bypassed if jobs/gRPC call repositories directly |
| **Repository / database** | Enforce tenant, owner, status, version, and row filtering | Cannot alone cover full approval workflows or obligations |
| **Worker / file service** | Check job scope, download permission, data exports | Easy to treat service accounts as all-powerful if requester context is missing |

**Defense in depth** combines these layers rather than placing one gate at the edge and assuming all downstream code is safe.

## 3. Contract Between PDP and PEP: Which Results May Execute?

Some policy engines produce these outcomes:

| Final outcome | Meaning | PEP behavior |
| --- | --- | --- |
| **Permit** | Valid basis under applicable policy | Proceed **only if** trustworthy, unexpired, bound to exact request, and obligations can be met |
| **Deny** | Policy actively denies | Do not execute |
| **NotApplicable** | No policy applies in evaluation scope | Do not execute without a final Permit |
| **Indeterminate** | Evaluation failed or lacked required facts | Do not execute, log evaluation failure |
| **No response** | PDP timeout, disconnect, or protocol error | Do not execute, return appropriate error |

Not every engine uses these exact four effect names. Regardless of representation, **without a valid final Permit, the protected action must not run**. This is **deny by default / fail closed**.

### A Permit Must Match the Exact Request

Illustrative decision payload:

~~~json
{
  "requestId": "req-71a",
  "subjectId": "user-minh",
  "action": "document.update",
  "resourceId": "D-101",
  "tenantId": "T-A",
  "effect": "Permit",
  "policyId": "document.update-owned-draft.v3",
  "expiresAtMs": 1795860000000,
  "obligations": ["audit"]
}
~~~

The PEP must never read only `effect` and ignore the remaining fields. Ensure:

1. **Trusted provenance:** decision comes from the configured PDP over an authenticated inter-service channel (such as mTLS) or with proper integrity verification—never JSON sent by a browser.
2. **Subject match:** decision applies to the request's actual caller/effective subject.
3. **Action match:** `document.read` cannot be reused as `document.update`.
4. **Resource and tenant match:** a decision for `D-101`/`T-A` cannot be applied to `D-202`/`T-B`.
5. **Freshness:** decision is unexpired and satisfies requirements for policy version, membership, and evaluated attributes.
6. **Mandatory obligations:** PEP understands and executes every required obligation; never ignore unsupported constraints.

`requestId` helps prevent asynchronous responses from being mispaired; **a `requestId` alone does not replace verifying subject/action/resource/tenant**.

### Deny vs. Infrastructure Errors Are Different

If the PDP returns `Deny` because Minh is not the owner, that is a **grounded policy decision**. If the PDP disconnects, the PEP lacks a valid decision: it **still blocks the action**, yet logs an evaluation/transport error and the API may return `503` instead of `403`. This aids diagnostics without opening access.

A Permit also **does not guarantee the action succeeded**: the record may change state or version before update; record `authorizationDecision = Permit` separately from `executionOutcome = Conflict`.

## 4. Step-by-Step Decision Enforcement Workflow

~~~mermaid
sequenceDiagram
    participant C as Client
    participant E as API / PEP
    participant DB as Database / PIP
    participant D as PDP
    C->>E: PATCH /documents/D-101
    E->>E: Authenticate + determine canonical action
    E->>DB: Resolve real resource and tenant
    DB-->>E: Owner, status, tenant, version
    E->>DB: Load role and membership in exact tenant
    DB-->>E: Trusted attributes
    E->>D: Evaluate subject/action/resource/context
    D-->>E: Decision + scope + obligations
    E->>E: Verify provenance, bindings, validity
    alt No trustworthy Permit
        E-->>C: 403/404/503; no side effects
    else Permit, obligations satisfied
        E->>DB: Conditional update in transaction
        alt Write succeeded
            DB-->>E: Updated record + audit/outbox
            E-->>C: 200/204
        else Conditions no longer hold
            DB-->>E: Not updated
            E-->>C: 409 or other safe outcome
        end
    end
~~~

### Step 1 — Authenticate Actor and Map Canonical Action

The actor must come from a server-verified session/token. The PEP maps the route/command to `document.update` as defined in policy. Never let the client declare `action = document.read` to bypass edit rules, nor infer permissions solely from the HTTP `PATCH` method.

With **impersonation/delegation**, distinguish the real actor, effective subject, and delegation bounds. A Permit for the effective subject does not itself prove the actor is allowed to represent them.

### Step 2 — Resolve Resource and Trusted Attributes

The client's `documentId` is an identifier to look up, **not proof of ownership**. The PEP loads owner, tenant, classification, state, and needed relationships from authoritative sources. Query the actor's membership **in the document's real tenant**, not merely the tenant shown in the UI.

### Step 3 — Receive the Final Decision

The PDP evaluates RBAC, ABAC, ownership/relationships, tenant, and context, then applies the combining algorithm across multiple rules. The PEP uses only the **post-combining result**. A Permit from a role rule must never override a Deny from tenant-isolation or document-lock rules.

### Step 4 — Enforce Obligations and Scope

A Permit result may require:

- Recording an audit with appropriate durability.
- Requiring step-up authentication before a sensitive action.
- Masking `salary`, `secret`, or sensitive fields.
- Scoping returned records to subject/tenant.
- Bounding the action by version, expiry, or usage count.

The PEP must execute obligations **at the right time**. If a mandatory obligation is unsupported, neither return unmasked data nor execute the action out of compliance. Non-mandatory *advice* must be clearly distinguished from *obligations* in the policy contract.

### Step 5 — Execute with Write-Time Constraints

After Permit, execution must still honor boundaries on action, fields, and resource state. For writes, consider transactions, locks, versions, or `UPDATE ... WHERE` to mitigate **TOCTOU**. For reads, filter rows/fields before returning the response rather than sending everything and hoping the client hides sensitive parts.

### Step 6 — Audit Decision and Outcome

Record actor, action, resource, tenant, policy, effect, safe reason, and execution outcome. Never log `Succeeded` when you have only received `Permit`. When external side effects exist (email/webhook), use mechanisms such as transactional outboxes and idempotent consumers according to consistency needs.

## 5. TypeScript Example: Checking Decisions in the PEP

The following illustrates an **internal contract between server and PDP**. It is not a turnkey authorization SDK; service authentication, PDP transport, and repositories must be built for the real system.

~~~ts
type Action = "document.read" | "document.update";
type Effect = "Permit" | "Deny" | "NotApplicable" | "Indeterminate";

type AuthzInput = {
  requestId: string;
  subjectId: string;
  action: Action;
  resourceId: string;
  tenantId: string;
};

type PdpDecision = AuthzInput & {
  effect: Effect;
  policyId: string;
  expiresAtMs: number;
  obligations: string[];
};

type EnforcementResult =
  | { kind: "allowed"; obligations: string[]; policyId: string }
  | { kind: "denied"; reason: string }
  | { kind: "unavailable"; reason: string };

const MAX_DECISION_TTL_MS = 5000; // Illustrative; real value per policy.
const SUPPORTED_OBLIGATIONS = new Set(["audit", "require-step-up"]);

function parseDecision(
  raw: unknown,
  input: AuthzInput,
  nowMs: number
): EnforcementResult {
  if (typeof raw !== "object" || raw === null) {
    return { kind: "unavailable", reason: "MALFORMED_DECISION" };
  }

  const v = raw as Record<string, unknown>;
  const knownEffect = v.effect === "Permit" ||
    v.effect === "Deny" ||
    v.effect === "NotApplicable" ||
    v.effect === "Indeterminate";

  if (!knownEffect ||
      v.requestId !== input.requestId ||
      v.subjectId !== input.subjectId ||
      v.action !== input.action ||
      v.resourceId !== input.resourceId ||
      v.tenantId !== input.tenantId) {
    return { kind: "unavailable", reason: "DECISION_SCOPE_MISMATCH" };
  }

  if (v.effect === "Deny") {
    return { kind: "denied", reason: "POLICY_DENIED" };
  }
  if (v.effect === "NotApplicable") {
    return { kind: "denied", reason: "NO_EXPLICIT_ALLOW" };
  }
  if (v.effect === "Indeterminate") {
    return { kind: "unavailable", reason: "POLICY_INDETERMINATE" };
  }

  // Permit requires full metadata so the PEP can trust the outcome.
  if (typeof v.policyId !== "string" || !v.policyId ||
      typeof v.expiresAtMs !== "number" ||
      !Number.isSafeInteger(v.expiresAtMs) ||
      v.expiresAtMs <= nowMs ||
      v.expiresAtMs > nowMs + MAX_DECISION_TTL_MS ||
      !Array.isArray(v.obligations) ||
      !v.obligations.every((o: unknown) =>
        typeof o === "string" && SUPPORTED_OBLIGATIONS.has(o))) {
    return { kind: "unavailable", reason: "INVALID_PERMIT" };
  }

  return {
    kind: "allowed",
    policyId: v.policyId,
    obligations: v.obligations as string[]
  };
}
~~~

`parseDecision` demonstrates three layers of verification: **final effect**, **request binding**, and **Permit validity/freshness plus obligations**. Production systems must also verify **PDP provenance** via trusted channels, policy versions, signatures if decision tokens are used, and business-required freshness conditions.

If policy requires matching context versions (e.g., membership or owner version), add those attributes to the contract and verify them; this minimal example binds only IDs and expiry.

### Enforcing Inside a Command Handler

Assume the data structures are defined:

~~~ts
type Actor = {
  id: string;
  stepUpVerified: boolean;
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "draft" | "approved";
  version: number;
};

type Membership = {
  userId: string;
  tenantId: string;
  role: "viewer" | "editor";
  active: boolean;
};
~~~

Illustrative handler:

~~~ts
async function patchDocument(request: Request, documentId: string) {
  // requireActor, db, pdp, audit, and responses are illustrative APIs.
  const actor: Actor = await requireActor(request);
  const requestId = trustedRequestId(request);

  // Resolve resource on server; never use owner/tenant from body.
  let doc: Document | null;
  let membership: Membership | null;
  try {
    doc = await db.findDocument(documentId);
    if (!doc) return notFound();
    membership = await db.findMembership(actor.id, doc.tenantId);
  } catch {
    return serviceUnavailable();
  }

  // Local defense-in-depth check.
  if (!membership ||
      membership.userId !== actor.id ||
      membership.tenantId !== doc.tenantId ||
      !membership.active ||
      membership.role !== "editor" ||
      doc.ownerId !== actor.id ||
      doc.status !== "draft") {
    return forbidden();
  }

  const input: AuthzInput = {
    requestId,
    subjectId: actor.id,
    action: "document.update",
    resourceId: doc.id,
    tenantId: doc.tenantId
  };

  let raw: unknown;
  try {
    raw = await pdp.evaluate(input);
  } catch {
    await auditBestEffortFailure(input, "PDP_UNAVAILABLE");
    return serviceUnavailable();
  }

  const outcome = parseDecision(raw, input, Date.now());
  if (outcome.kind === "denied") {
    await auditBestEffortDecision(input, "Deny");
    return forbidden();
  }
  if (outcome.kind !== "allowed") {
    await auditBestEffortFailure(input, outcome.reason);
    return serviceUnavailable();
  }

  // Handle explicit obligations before execution.
  if (outcome.obligations.includes("require-step-up") &&
      !actor.stepUpVerified) {
    return forbidden();
  }

  // PATCH allows updating only validated content fields.
  const changes = validateEditableDocumentFields(request);

  try {
    return await db.transaction(async (tx) => {
      const updated = await tx.updateOwnedDraftIfCurrent({
        id: doc.id,
        tenantId: doc.tenantId,
        ownerId: actor.id,
        version: doc.version,
        changes
      });
      if (!updated) return conflict();

      // Mandatory audit lives in the same transaction as business writes.
      // Fulfills PDP's "audit" obligation; this internal policy also
      // requires auditing every update even if PDP does not list it.
      await tx.insertAudit({
        actorId: actor.id,
        action: input.action,
        resourceId: doc.id,
        tenantId: doc.tenantId,
        policyId: outcome.policyId,
        decision: "Permit",
        execution: "Succeeded"
      });
      await tx.insertOutbox({
        type: "document.updated",
        documentId: doc.id,
        tenantId: doc.tenantId
      });
      return ok({ id: doc.id, version: updated.version });
    });
  } catch {
    // Never return success when the transaction does not complete.
    return serviceUnavailable();
  }
}
~~~

Repository functions here are **illustrative** and cannot run standalone without implementations. `tx.updateOwnedDraftIfCurrent` must protect tenant, owner, draft status, version, and active membership per consistency rules; otherwise updates remain possible after permission revocation.

If the connection drops **after the database commits**, an HTTP 503 does not prove the action never happened. For operations needing duplicate prevention, use idempotency keys, transaction IDs, and reconciliation. Same-transaction auditing assumes the database supports atomic business + audit writes; if auditing lives in another service, use an outbox or equivalent durable design.

## 6. Guarding Conditions at Write Time: Preventing TOCTOU

**Time-of-check/time-of-use (TOCTOU)** occurs when authorization conditions hold at PDP evaluation time yet change before the resource is modified.

~~~text
T1: PEP/PDP lets Minh edit D-101 while still draft.
T2: Another request transitions D-101 to approved.
T3: Naive code still updates D-101 because it trusted T1's Permit.
~~~

Depending on the system, combine **initial authorization checks** with **conditional updates**, versioning, and transactions:

~~~sql
UPDATE documents AS d
SET title = :validated_title,
    version = version + 1
WHERE d.id = :document_id
  AND d.tenant_id = :verified_tenant_id
  AND d.owner_id = :authenticated_actor_id
  AND d.status = 'draft'
  AND d.version = :expected_version
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    WHERE m.tenant_id = d.tenant_id
      AND m.user_id = :authenticated_actor_id
      AND m.role = 'editor'
      AND m.status = 'active'
  )
RETURNING d.id, d.version;
~~~

If zero rows are returned, never treat the operation as successful; return `409 Conflict` or a response aligned with your resource-concealment policy. Depending on isolation level and how memberships change, this SQL **does not automatically prevent** every concurrent revocation race in another transaction. Define when permission changes take effect and apply locks, versions, or synchronization as needed.

### Conditions Changing After Permit Does Not Necessarily Mean the PDP Was Wrong

The PDP may have evaluated accurately at T1. The failed write at T3 is an **execution conflict**; history should not be rewritten as `Deny`. Audits and metrics should reflect both facts: Permit was granted, and the command was not applied because write-time conditions changed.

## 7. Enforcing on Reads: Filtering Rows and Fields

Not only writes require enforcement. A `GET /documents` can return lists, filenames, counts, and metadata of other tenants' documents if it checks only "user is logged in."

Suppose read policy allows active tenant members to view `normal` documents, while `restricted` documents are visible only to active owners. Query-layer protection:

~~~sql
SELECT d.id, d.title, d.status
FROM documents AS d
JOIN tenant_memberships AS m
  ON m.user_id = :authenticated_actor_id
 AND m.tenant_id = d.tenant_id
 AND m.status = 'active'
WHERE d.tenant_id = :verified_tenant_id
  AND (
    d.classification = 'normal'
    OR d.owner_id = :authenticated_actor_id
  )
ORDER BY d.created_at DESC
LIMIT :limit OFFSET :offset;
~~~

**These SQL conditions express this specific example's policy**, not a universal rule for all documents. When sharing, project memberships, other classifications, or field-masking obligations exist, queries and serializers must reflect the full ruleset.

Check the following:

- **Row-level:** retrieve only resources within the permission set; never fetch everything and filter in the browser.
- **Field-level:** never serialize `salary`, `secret`, or private metadata without permission; masking obligations must run before the response.
- **Count/search:** compute counts, autocomplete, aggregates, and pagination over the filtered set, avoiding leaking out-of-scope counts or names.
- **Nested resolvers:** in GraphQL or nested structures, access to a parent object does not grant access to all child objects.
- **File downloads:** before issuing a signed URL, check `attachment.download` on the real file and its link to the parent resource.

Query-layer enforcement can use database row-level security (RLS) for extra protection, provided user/tenant context is set from trusted data and service-account bypasses are accounted for; **RLS does not replace business policies in the service layer**.

## 8. Bulk Actions, Background Jobs, and External Side Effects

### Bulk: Check Every Object Instead of One ID

For `POST /documents/bulk-update`, the PEP must never check only the first ID and update the entire list. Two valid models if designed explicitly:

| Model | Enforcement rule | Outcome |
| --- | --- | --- |
| **All-or-nothing** | All resources must have Permit and pass write guards | One invalid item → whole batch does not commit |
| **Partial success** | Evaluate each resource individually, write only allowed items | Return controlled outcomes without leaking details of unauthorized resources |

Even if all IDs come from a client-claimed tenant, the server must verify each resource's real tenant and enforce row-level bounds within the transaction/query.

### Async Jobs and Service Accounts

For `report.export`:

1. API authenticates actor, decides `report.export`, and binds allowed dataset scope.
2. Job stores actor/effective subject if needed, tenant, action, scope, policy/version, and appropriate expiry.
3. Worker running under a service account **never uses broad database privileges to widen** the requester's scope.
4. When permissions or ownership are revoked, apply defined validity rules: re-evaluate at run time, drop unauthorized data, or cancel the job per business rules.
5. Downloading results is a separate action `export.download`, requiring permission and tenant checks for the downloader before issuing a URL.

A `202 Accepted` response means **the job was accepted for processing**, not that the job or every internal step succeeded or may use broader privileges.

### Side Effects and Retries

Never send emails, issue refunds, fire webhooks, or generate files before obtaining an authorization decision and valid business conditions. For database + external systems, a **transactional outbox** writes events in the same transaction and dispatches after commit. Consumers still must handle duplicates and idempotency.

When a client retries after a timeout, distinguish **re-reading an already completed result** from **performing a new action**. Idempotency keys must bind to exact actor/action/resource/tenant; never reuse someone else's key to fetch data or replay an expired Permit.

## 9. Response Matrix: Block Properly Without Leaking Information

| Scenario | Common HTTP code | Explanation |
| --- | --- | --- |
| Missing valid authentication | `401 Unauthorized` | Cannot establish trusted actor |
| Authenticated but no Permit | `403 Forbidden` | Lacks permission under policy |
| Not allowed to know resource exists | `404 Not Found` | Can conceal object existence |
| PDP/PIP timeout or invalid response | `503 Service Unavailable` | No trustworthy decision; do not execute |
| Permit yet status/version changed | `409 Conflict` | Execution preconditions changed |
| Permit and update succeeded | `200 OK` or `204 No Content` | Synchronous action outcome |
| Job accepted | `202 Accepted` | Permissions still required at execution/result download |

These are **design suggestions**, not the only mandatory mapping. What matters is never leaking owner, tenant, internal reasons, or unauthorized data through bodies, headers, public logs, or telling metadata differences.

When returning `404` to hide a resource, internal audits can still record reasons like `CROSS_TENANT` or `NOT_OWNER` if known from trusted data; the API should not return those reasons to unauthorized callers.

## 10. Auditing and Monitoring at the Enforcement Point

To trace both decisions and execution outcomes, audit events should capture:

~~~json
{
  "event": "authorization.enforcement",
  "requestId": "req-71a",
  "actorId": "user-minh",
  "action": "document.update",
  "resourceType": "document",
  "resourceId": "D-101",
  "tenantId": "T-A",
  "decision": "Permit",
  "policyId": "document.update-owned-draft.v3",
  "executionOutcome": "Succeeded",
  "timestamp": "2026-11-28T10:00:00Z"
}
~~~

IDs and timestamps are illustrative. For impersonation/delegation, record real actor and effective subject separately; never misattribute audits solely to the represented user.

Cases to distinguish:

- `Deny + NotExecuted`: policy blocked the request.
- `Indeterminate/Unavailable + NotExecuted`: no sufficiently trustworthy decision; record infrastructure/evaluation cause.
- `Permit + Conflict`: authorized, yet write preconditions changed.
- `Permit + Succeeded`: proof the operation completed.
- `Permit + Failed/Unknown`: execution error; reconcile if commit or side effects are uncertain.

Never log tokens, cookies, secrets, full document texts, or superfluous sensitive info. Internal audits need read access controls, retention periods, and reconciliation capability.

Key metric: requests without Permit that still produce data mutations, download URLs, jobs, or side effects **must equal 0**. Also monitor PDP latency/errors, Deny/Indeterminate counts, policy versions, conflicts, invalid decisions, and skipped-obligation rates.

## 11. Common Mistakes When Enforcing Decisions

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Blocking only in UI | Direct API calls still succeed | Enforce PEP on server/service |
| Checking only authentication | Logged-in user edits any document | Enforce exact action and resource |
| Checking only RBAC, skipping owner/tenant | **BOLA/IDOR** and cross-tenant access | Verify ownership, membership in resource's tenant |
| Trusting role, owner, or tenant from request | Client spoofs permission attributes | Obtain from trusted server sources |
| Reusing Permit across resources/actions | Privilege escalation via wrong scope or cache key | Verify subject/action/resource/tenant/requestId |
| Proceeding when PDP/PIP fails | Fail-open | Do not execute without final Permit |
| Ignoring obligations | Sensitive data leak or missing mandatory audit | Enforce all obligations; block if unhandled |
| PATCHing entire request body | **Mass assignment** changes owner/status | Field allowlist, separate actions for share/transfer |
| Checking only before write | TOCTOU when status/role/owner changes | Conditional updates, versions, transactions |
| Letting one ID represent an entire batch | Updates unauthorized resources | Evaluate per item or full set |
| Worker uses technical privileges instead of user's | Confused deputy, over-scoped exports | Propagate and verify actor/scope/tenant |
| Auditing Permit as "succeeded" | Fails to distinguish conflicts/failures | Separate decision and executionOutcome |
| Caching Permit too long | Old permissions persist after revocation | TTL, policy version, invalidation, freshness checks |

## 12. Practice Exercise: From Decision to Action

Hypothetical policy:

1. Active tenant members may read `normal` documents in that tenant.
2. `restricted` documents may be read only by an active owner in that tenant.
3. Active editors who are owners may edit documents only in `draft` state.
4. Sharing, ownership transfer, deletion, or export are separate actions; read/edit Permit does not imply them.
5. Missing data, no matching policy, or PDP errors **never grant access**.

**Data:**

| Resource | Tenant | Owner | Classification | Status |
| --- | --- | --- | --- | --- |
| `D-1` | `T-A` | Minh | normal | draft |
| `D-2` | `T-A` | Lan | restricted | draft |
| `D-3` | `T-A` | Minh | normal | approved |
| `D-4` | `T-B` | Hoa | normal | draft |

Minh is an active editor in `T-A`; Lan is an active viewer in `T-A`; Hoa is an active editor in `T-B`. No one holds membership outside their stated tenant.

| Request | Expected Decision / Enforcement | What to observe |
| --- | --- | --- |
| Minh reads `D-1` | Permit | Returns only permitted fields |
| Lan reads `D-1` | Permit | Viewer allowed to read normal in same tenant |
| Minh reads `D-2` | Deny | Restricted content not returned |
| Lan reads `D-2` | Permit | Lan is active owner in same tenant |
| Minh edits `D-1` | Permit then conditional update | Only valid fields change; accurate audit |
| Lan edits `D-2` | Deny | No update or event |
| Minh edits `D-3` | Deny | Approved state untouched |
| Hoa edits `D-1` | Deny | No cross-tenant access |
| Minh sends PATCH `ownerId` on `D-1` | Owner unchanged | Update field blocked by allowlist |
| PDP returns Permit for `D-4` when Minh edits `D-1` | Do not execute | Scope mismatch |
| PDP timeout | Do not execute | 503 or appropriate error, no side effects |
| PDP Permit with unsupported obligation | Do not execute | Never ignore obligations |
| Permit, then resource transitions to approved | Conflict, no update | Conditional update affects 0 rows |
| Minh calls `document.transferOwnership` with no rule | Deny | No new owner relationship |
| Export worker runs under service account | Strictly within granted user scope | Never exports outside tenant/permissions |

### Reasoning Questions

1. Why is `decision.effect === "Permit"` insufficient if the PDP response carries the wrong `resourceId`?
2. If a handler checks permission and sends the full JSON record, what can go wrong even when reading was Permitted?
3. A document-edit request received Permit, yet `UPDATE ... WHERE status = 'draft'` affected 0 rows. What should the audit record?
4. Why cannot `document.update` be used to change `ownerId`?
5. If the PEP sits only in REST middleware, how must worker queues and GraphQL mutations be protected?
6. If the PDP stops responding, can you use a cached Permit from last week to preserve uptime?
7. Why cannot a service account with read access to the entire database export all data at a user's request?

**Reference answers:**

1. Results must bind exact subject, action, resource, tenant, expiry, and trusted provenance; a response with mismatched scope does not prove permission for the current request.
2. The PEP must also enforce field scope and masking obligations; Permit on a resource does not automatically grant reading all attributes.
3. `Authorization = Permit`, `Execution = Conflict/NotExecuted`; never record "updated successfully."
4. Ownership transfer is `document.transferOwnership`, impacting future permissions and needing its own policy and handler; PATCH is strictly for valid content fields.
5. Place enforcement in shared command/service layers and at every appropriate boundary, not solely in REST middleware.
6. Not without guaranteed freshness/revocation contracts and risk analysis; default to fail closed.
7. A worker's technical privileges do not replace the actor's business permissions; preserve tenant/resource scope, checking both job and download.

## 13. PEP Testing Checklist

- [ ] Actor comes from trusted authentication; action is server-mapped from route/command.
- [ ] Resource and tenant/owner/status are resolved from database, never trusting body/query parameters.
- [ ] PDP returns final decision; PEP never acts on an intermediate Permit from a single rule.
- [ ] Deny, NotApplicable, Indeterminate, timeout, malformed response, and scope mismatch all **prevent execution**.
- [ ] Permit is unexpired, matches subject/action/resource/tenant, and meets policy version/freshness requirements.
- [ ] All mandatory obligations are executed; unsupported obligations cause denial, never leaking data.
- [ ] Write APIs use field allowlists and check status/version/tenant/owner within the write operation.
- [ ] Race tests: status, owner, and membership change between decision and commit.
- [ ] Read/list/search/count/export APIs return only authorized rows/fields prior to pagination and aggregation.
- [ ] Attachments/signed URLs and GraphQL resolvers cannot bypass enforcement.
- [ ] Bulk actions evaluate per resource or whole set per declared strategy.
- [ ] Background jobs, service accounts, retries, outboxes, and result downloads preserve exact actor, tenant, and scope.
- [ ] Audits distinguish decision, reason, and execution outcome without exposing sensitive data.
- [ ] Tests inspect not just status codes, but database state, queues, object storage, and real side effects.

## 14. Key Takeaway

**Enforcing a decision** is the responsibility of keeping **actual system behavior within the bounds of the authorization decision**. The PEP must receive a **trustworthy final Permit**, bound to exact **subject – action – resource – context**, verify obligations, and allow execution only within permitted fields, data rows, tenants, validity windows, and states. Without a valid Permit, **deny by default / fail closed**; when state can change, use transactions and write-time checks to stop TOCTOU. Enforcement must cover every entry point—from APIs and list/search to workers/exports—and be verified with audits and tests proving **no unauthorized data or side effects occur**.
