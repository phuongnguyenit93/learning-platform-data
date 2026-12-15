# Fail Safely on Exceptions in Authorization

## 1. Why Can an Exception Become an Authorization Vulnerability?

In an **authorization** system, **fail safely on exception** means that when an error occurs during authentication, attribute collection, policy evaluation, or operation preparation, the application must transition to a state that **creates no unintended access and leaves no unauthorized effects**.

For example, user An calls an API to export a confidential report. Policy requires An to be an active `admin` in the report's tenant with MFA verified. If the membership service times out, the server **has no proof** An is allowed to export. The server must neither skip the permission check to "keep the API up," nor return data just because the check function threw an exception.

```ts
// ANTI-PATTERN — never use in data-protection flows.
async function canExportReport(request: unknown): Promise<boolean> {
  try {
    return await authorizationService.isAllowed(request);
  } catch {
    return true; // Authorization check error turns into granting access!
  }
}
```

For **SECURITY_AUTHORIZATION_FUNDAMENTALS**, this is a cross-cutting principle across authorization by **subject – action – resource – context**, RBAC, ABAC, object-level and tenant permissions, server-side enforcement, policy management, auditing, and access vulnerability testing.

**Core principle:** execute a protected action only when there is a **final, valid, properly scoped `PERMIT` decision** and execution conditions remain valid. Exceptions or insufficiently trustworthy data must never produce `PERMIT` on their own.

### Learning Objectives

After this lesson, learners can:

1. Explain "fail safely" in an authorization flow and distinguish it from merely returning an HTTP error.
2. Distinguish a grounded `DENY`, `NOT_APPLICABLE`, `INDETERMINATE`, and technical exceptions.
3. Design exception-handling paths at PIP, PDP, and PEP so no unauthorized operation occurs.
4. Handle data updates, background jobs, and exports so mid-flight errors do not create unwanted **partial side effects**.
5. Test timeouts, mistyped results, disconnections, stale caches, and race conditions by verifying both the decision and data state.

## 2. Fail Safely Is More Than "Catch Every Exception and Return 403"

In authorization, the following outcomes have distinct meanings:

| State | What is known? | What must PEP do? | Example |
| --- | --- | --- | --- |
| `PERMIT` | Policy grounds exist to allow the request | May execute after completing mandatory checks | Editor edits a draft document in the right tenant |
| `DENY` | Evaluated and grounded grounds exist to deny | Do not execute | `viewer` user requests deletion |
| `NOT_APPLICABLE` | A rule/policy does not apply | Evaluate other policies; do not auto-allow | Policy for `report:read` receives `report:delete` |
| `INDETERMINATE` | Cannot evaluate due to error or missing required facts | Do not execute; record evaluation error | Unable to retrieve MFA status |
| **Technical exception** | A component failed during processing | Do not execute without a trustworthy `PERMIT`; propagate appropriate error | Timeout, DB error, evaluator throws exception |

`INDETERMINATE` is a **policy evaluation result** in engines with a multi-state decision model; an exception is an **error-reporting mechanism in code**. An adapter may translate exceptions from PIP/PDP into an `INDETERMINATE` evaluation state, though not every system uses this model.

If a membership lookup **succeeds and returns no record**, that is information that can lead to `DENY`. If a membership lookup **times out**, the system does not know whether membership exists: treat it as an evaluation failure, not a fake "no membership" result.

Two related concepts must also be distinguished:

- **Default deny:** when no grant basis is found, access is not permitted; no permission is granted implicitly.
- **Fail-closed / fail-safe:** errors while determining permissions or executing must not lead to unauthorized actions. For data-returning APIs, fail-safe usually means **returning no protected data**; for writes, it also means ensuring no erroneous or partial writes occur.

**Do not equate every exception with HTTP `403`:** the user might actually have permission while the PIP is failing. The server must still block the action, while distinguishing operational errors (`500`/`503` depending on cause and API contract) from lack-of-permission decisions (`403`, sometimes `404` to avoid object disclosure). What matters is that **data state and access control remain protected**, not just the response code.

## 3. Where Can Exceptions Occur?

Responsibility model:

| Component | Duty | Typical exceptions | Safe behavior |
| --- | --- | --- | --- |
| **PEP** – Policy Enforcement Point | Enforce permission check before allowing operation | Middleware bug, invalid request context, PDP call failure | Do not invoke protected business logic without `PERMIT` |
| **PDP** – Policy Decision Point | Compute decision from policy and attributes | Evaluator throws, invalid policy syntax, timeout | Report evaluation error, never fake `PERMIT` |
| **PIP** – Policy Information Point | Fetch role, membership, ACL, resource attributes, MFA | DB error, network failure, schema mismatch | Do not replace error with attributes "favorable" to granting |
| **PAP** – Policy Administration Point | Administer/publish policies | Policy fails to load, wrong version or digest | Do not activate invalid policy; PDP/PEP have defined handling |
| **Service/DB** | Execute permitted operation | Partial write, conflict, connection loss after commit | Maintain transactional integrity and determine operation outcome |

### Processing Flow

```mermaid
flowchart TD
    A["Request reaches PEP"] --> B["Authenticate session / tenant"]
    B --> C{"Authentication succeeded?"}
    C -->|No| X["Stop; do not execute"]
    C -->|Yes| D["Load membership, resource, context"]
    D --> E{"Data trustworthy and complete?"}
    E -->|No / error| Y["Evaluation error; do not execute"]
    E -->|Yes| F["PDP evaluates policy"]
    F --> G{"Final decision is valid PERMIT?"}
    G -->|No / exception| Z["Stop; record DENY or error accurately"]
    G -->|Yes| H["Verify execution conditions still valid"]
    H --> I{"Write conditions / permission still true?"}
    I -->|No| W["Do not write; conflict or appropriate denial"]
    I -->|Yes| J["Execute within safe data boundaries"]
    X --> L["Appropriate audit / metrics"]
    Y --> L
    Z --> L
    W --> L
    J --> L
```

The order can be optimized: some guardrails like tenant can be checked right in the query; the PIP may also be called from the PDP. **No "uncertain" branch may ever route to executing the action.**

## 4. Causes Requiring Different Handling

| Scenario | Nature | Recommended handling |
| --- | --- | --- |
| Invalid/expired token | Authentication failure | Block early; do not invoke action; typically return `401` |
| Membership queried successfully and absent | Definite lack of permission | `DENY` decision; may return `403` or `404` per API |
| Membership service timeout | Entitlement cannot be determined | Do not execute; evaluation error, metrics, and alert |
| `resource.tenantId` returns unexpected type | Untrustworthy attribute | Do not grant; report schema/validation error |
| No rule for new action | No grant basis | Default deny; policy must be added before supporting action |
| PDP throws exception | Decision cannot be determined | Do not execute; log error code; never default to `true` |
| `PERMIT` decision missing mandatory obligation | Execution conditions incomplete | Do not execute until obligation is satisfied |
| Resource changed state after permission check | Decision may be stale | Check precondition at write time; appropriate transaction/version/lock |
| DB write fails inside transaction | Execution error after authorization | Roll back per DB mechanism; do not report success |
| Client times out after server committed | Client-side outcome unclear | Do not claim rolled back; check state/idempotency before retry |

That last point is critical: **not every exception occurs before side effects**. If money has been transferred, a report exported, or data written, returning `500` does not make those effects disappear. The system must design transactions, confirmation mechanisms, and recovery appropriate to each domain.

## 5. Designing Clear Error Contracts Between PIP, PDP, and PEP

If every component only returns a boolean, distinguishing causes is very difficult:

```ts
const allowed: boolean = await canAccess(...);
```

For complex workflows, an explicit decision type avoids misusing results:

```ts
type Decision =
  | { effect: "PERMIT"; policyVersion: string; reasonCode: string }
  | { effect: "DENY"; policyVersion: string; reasonCode: string }
  | { effect: "NOT_APPLICABLE"; policyVersion: string; reasonCode: string }
  | { effect: "INDETERMINATE"; policyVersion?: string; reasonCode: string };

function enforce(decision: Decision): void {
  if (decision.effect === "PERMIT") return;

  if (decision.effect === "INDETERMINATE") {
    throw new AuthorizationUnavailableError();
  }
  // NOT_APPLICABLE is not PERMIT.
  throw new ForbiddenError();
}
```

This is only an enforcement helper for the **final decision**, not a policy-combining rule: one rule returning `NOT_APPLICABLE` may cause the engine to evaluate other rules. Finish combining before calling `enforce`.

The PIP contract must also separate **not found** from **could not load**:

```ts
type LookupResult<T> =
  | { kind: "found"; value: T }
  | { kind: "absent" }
  | { kind: "unavailable"; reasonCode: string };

// "absent" means the query succeeded and found no data.
// "unavailable" means no trustworthy answer could be provided.
```

When reading from an API or database, validate schema/types at runtime. TypeScript only checks at compile time; a JSON response carrying `active: "true"` or `mfaVerified: "true"` does not automatically become a trustworthy boolean.

**Do not turn an exception into permissive default data**, such as `tenantId = activeTenantId` when the PIP fails to return tenant, `mfaVerified=true` on MFA failure, or `role="admin"` when the session lacks a role.

## 6. TypeScript Example: Fail Safely at a Document Edit API

Consider a multi-tenant document application with this policy:

1. Subject has an active membership in the current tenant.
2. Actual resource belongs to the current tenant and is `draft`.
3. Tenant `admin` may edit `title`; `editor` may only edit `title` of documents they own.
4. All other actions/fields must use other endpoints and policies; this operation **edits `title` only**.
5. Failures loading membership, resource, or evaluating policy **must never lead to a write**.

### 6.1. Pure Policy Function

```ts
type Role = "viewer" | "editor" | "admin";

type Membership = {
  tenantId: string;
  role: Role;
  active: boolean;
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "draft" | "published" | "deleted";
  version: number;
};

type AuthzInput = {
  subjectId: string;
  activeTenantId: string;
  membership: Membership | null;
  document: Document | null;
};

type AccessDecision =
  | { effect: "PERMIT"; reasonCode: string }
  | { effect: "DENY"; reasonCode: string };

function authorizeTitleUpdate(input: AuthzInput): AccessDecision {
  const deny = (reasonCode: string): AccessDecision =>
    ({ effect: "DENY", reasonCode });
  const { subjectId, activeTenantId, membership, document } = input;

  if (!membership || membership.active !== true) {
    return deny("membership-not-active");
  }
  if (
    membership.role !== "viewer" &&
    membership.role !== "editor" &&
    membership.role !== "admin"
  ) return deny("invalid-role");

  if (!document || document.status !== "draft") {
    return deny("resource-not-editable");
  }
  if (
    membership.tenantId !== activeTenantId ||
    document.tenantId !== activeTenantId
  ) return deny("tenant-mismatch");

  if (
    membership.role === "admin" ||
    (membership.role === "editor" && document.ownerId === subjectId)
  ) return { effect: "PERMIT", reasonCode: "title-update-allowed" };

  return deny("insufficient-permission");
}
```

This function assumes data has **already been loaded successfully, type-checked, and had data-source errors classified before calling**. `membership=null` in the example means lookup succeeded with no membership; if the system could not perform the lookup, a separate error must be raised. Missing or invalid resource attributes must also be caught by the adapter so anomalous values never slip into the `PERMIT` branch.

### 6.2. API Handler: Exceptions from Permission Sources Never Create PERMIT

The functions below are **illustrative interfaces**, not built-in APIs of a specific framework:

```ts
async function changeDocumentTitle(request: Request, documentId: string) {
  const session = await requireValidSession(request);
  const activeTenantId = await resolveVerifiedTenant(session);
  const { title } = parseTitleOnlyPayload(await request.json());

  let membership: Membership | null;
  let document: Document | null;
  let decision: AccessDecision;

  try {
    // Loaders validate data schema from trusted sources.
    // Not found -> null; DB/PIP error -> throw.
    [membership, document] = await Promise.all([
      loadCurrentMembership(session.userId, activeTenantId),
      findDocumentByIdAndTenant(documentId, activeTenantId),
    ]);

    decision = authorizeTitleUpdate({
      subjectId: session.userId,
      activeTenantId,
      membership,
      document,
    });
  } catch (error) {
    await recordOperationalFailureSafely({
      event: "authorization.evaluation_failed",
      subjectId: session.userId,
      action: "document:update-title",
      tenantId: activeTenantId,
      resourceId: documentId,
    });
    throw new AuthorizationUnavailableError();
  }

  await recordAuthorizationDecisionSafely({
    subjectId: session.userId,
    action: "document:update-title",
    tenantId: activeTenantId,
    resourceId: documentId,
    decision: decision.effect,
    reasonCode: decision.reasonCode,
  });

  if (decision.effect !== "PERMIT" || !document) {
    throw new ForbiddenError();
  }

  // Write function must guard tenant, status, version, and permission at UPDATE time.
  const saved = await updateTitleWithAuthorizationPreconditions({
    subjectId: session.userId,
    tenantId: activeTenantId,
    documentId: document.id,
    expectedVersion: document.version,
    title,
  });

  if (!saved) throw new ConflictError("Update preconditions changed");
  return toAuthorizedDocumentView(saved);
}
```

`parseTitleOnlyPayload` must reject fields such as `tenantId`, `ownerId`, `role`, `classification`, and `status`, while validating the type and bounds of `title`. This prevents **mass assignment**: being allowed to edit the title does not allow changing the owner or moving the document to another tenant.

`recordOperationalFailureSafely` and `recordAuthorizationDecisionSafely` are responsible for **never granting access if logging fails**. For non-mandatory pre-action audit, log failures can be routed to a separate monitoring channel without altering the decision. If business rules require **durable audit as a precondition before writing**, design audit/outbox recording in the same transaction; do not "skip audit to let the operation run" when logging fails. Choose a clear contract instead of letting logging exceptions accidentally alter control flow.

Access denials and execution errors should use categorized exception classes; response-rendering middleware must **avoid leaking membership details, policies, resources, or stack traces**.

## 7. PERMIT Granted, Exception During Write: Avoiding Partial Effects

Valid authorization at check time does not guarantee the action will be written validly. After the PDP returns `PERMIT`, the document may have moved from `draft` to `published`, owner may have changed, membership may have been revoked, or version incremented. Updating by `id` alone can modify an object no longer under permission.

The illustrative SQL below checks **current tenant, status, version, and membership/owner at update time** (PostgreSQL-style syntax):

```sql
-- :subject_id and :verified_tenant_id are server-verified.
-- :title is validated and is the only field allowed to be modified.
UPDATE documents AS d
SET title = :title,
    version = d.version + 1
WHERE d.id = :document_id
  AND d.tenant_id = :verified_tenant_id
  AND d.status = 'draft'
  AND d.version = :expected_version
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    WHERE m.user_id = :subject_id
      AND m.tenant_id = :verified_tenant_id
      AND m.active = TRUE
      AND (
        m.role = 'admin'
        OR (m.role = 'editor' AND d.owner_id = :subject_id)
      )
  )
RETURNING d.id, d.tenant_id, d.version;
```

If the statement updates zero rows, **do not report success**. You can return `409` for changed version/status, or `403`/`404` if permission was lost; determining the exact cause requires follow-up lookup under non-disclosure rules. Query predicates **do not completely replace policy** for systems with complex ACLs, context, or guardrails; keep evaluator and write predicates consistent.

### Three Failure Modes to Distinguish

| Execution error | What happened | Handling |
| --- | --- | --- |
| Validation fails before write | No side effects yet | Return appropriate input error, do not execute |
| `UPDATE` matches no preconditions | No rows updated by that statement | Handle conflict/denial; do not report success |
| Connection lost after DB **may** have committed | Client does not know final outcome | Check state, idempotency key, or confirmation protocol; do not assume rollback |

When an action has **multiple write steps**, a transaction can ensure atomicity within the same database. If external systems must be called (sending email, creating signed URLs, emitting events, transferring funds), a DB transaction **cannot automatically roll back** external effects. Design outbox, idempotency, sagas, or compensating actions according to the domain.

**Safety on exception** has two sides: no unauthorized grants **and** no uncontrolled business side effects. Returning a "clean" HTTP error after already sending a confidential file or changing permissions is still an unsafe design.

## 8. Queues, Background Jobs, Exports, and Webhooks

A request may be permitted at **enqueue time** yet executed minutes later after role, tenant, or resource has changed.

```mermaid
sequenceDiagram
    actor User as User
    participant API as API / PEP
    participant Queue as Queue
    participant Worker as Job worker / PEP
    participant PDP as PDP / PIP
    participant Store as Data store
    User->>API: Request export of report R8
    API->>PDP: Check job creation permission
    PDP-->>API: PERMIT
    API->>Queue: Job stores user, tenant, action, resource
    Queue->>Worker: Dequeue job
    Worker->>PDP: Re-verify current permission and state
    alt Valid final PERMIT
        Worker->>Store: Read data for exact tenant
        Worker-->>User: Publish result via safe mechanism
    else DENY / INDETERMINATE / exception
        Worker->>Worker: Do not create/publish export
    end
```

The flow above assumes business rules require **permission to still be valid at execution time**, not only at job creation. If using bounded delegation (*delegated capability*), clearly specify scope, expiration, revocation, and protection of the delegation token.

Required controls:

- **Job payloads do not self-grant permissions:** `isAdmin=true`, `tenantId`, or `policyDecision=PERMIT` inside a message must not be treated as a trusted source, unless it is an explicitly designed signed/scoped/time-limited capability.
- **No accidental context reuse:** use verified tenant and subject identifiers; never default to a service account's high privileges to skip initiator checks.
- **Retries do not open permissions:** exceptions cause job retries only when appropriate; every attempt must ensure grant conditions still hold.
- **Exports are separate resources:** download links, temporary files, object storage, and generated data also need access control, TTL, and cleanup on failure.
- **Batches must check each item:** one permitted resource does not make every element in the list permitted.

For webhooks or imports from external systems, verifying the caller/credential **does not replace** checking the action and data scope that source is authorized to modify.

## 9. Fallbacks, Caching, Retries, and Circuit Breakers

Availability matters, but must not be improved by granting permissions automatically.

| Measure | Useful when | Security boundary |
| --- | --- | --- |
| **Bounded retry** | Transient network errors reading PIP/PDP | Do not retry infinitely; do not retry non-idempotent writes when commit outcome is unknown |
| **Timeout** | Prevent requests from hanging too long | Timeout expiration never becomes `PERMIT`; cancel or control still-running work |
| **Circuit breaker** | Stop repeated calls to a failing dependency | Open circuit state must block actions lacking a valid decision |
| **Policy cache** | PDP needs to run while PAP is temporarily unavailable | Use only verified policies with valid version/scope and TTL rules |
| **Decision cache** | Speed up similar requests | Cache key must distinguish subject, action, resource, tenant, context, and expiration; guarantee revocation |
| **Read-only degradation** | Maintain non-sensitive functionality | Viable only if every read still has trustworthy policy and facts; never drop authorization |

**Caching an old `PERMIT` is not safe by default when the PDP fails.** Permissions may have been revoked, resources moved across tenants, or MFA state changed. If an organization allows stale decisions in certain scenarios, risk levels, time bounds, objects, actions, and revocation mechanisms must be defined upfront; never apply by default to sensitive data.

In multi-tenant SaaS, never omit **tenant from the cache key**, which would allow a `PERMIT` for tenant `T1` to be used when accessing a resource of `T2`.

## 10. Safe Error Handling, Messaging, and Auditing

**Do not leak data via error messages.** A response like "Document D42 belongs to tenant B and you only belong to tenant A" can disclose unnecessary information. Public messages should be concise; internal logs can retain reason codes and trace info per policy.

| Situation | Common response | Condition |
| --- | --- | --- |
| Invalid session/token | `401 Unauthorized` | Do not proceed to fetch protected data |
| Subject determined to lack permission | `403 Forbidden` | Do not expose sensitive policy details |
| Resource absent or existence must be hidden | `404 Not Found` | API uses consistently for non-visible objects |
| Cannot evaluate due to transient error | `503 Service Unavailable` | Other codes possible per API; do not execute |
| Unexpected server/config error | `500 Internal Server Error` | Error is logged and stack trace hidden |
| Write preconditions changed | `409 Conflict` | No write occurred from conditional update |

An internal audit record might look like:

```json
{
  "event": "authorization.evaluation_failed",
  "subjectId": "u17",
  "tenantId": "T1",
  "resourceType": "document",
  "resourceId": "D42",
  "action": "document:update-title",
  "effect": "INDETERMINATE",
  "reasonCode": "membership-provider-timeout",
  "policyVersion": "document-update-v3",
  "requestId": "req-1842"
}
```

Never log access tokens, passwords, document contents, sensitive attributes, or unfiltered stack traces into broadly visible logs. Restrict log read permissions appropriately; in multi-tenant setups avoid cross-tenant log leakage.

### When the Audit System Itself Throws an Exception

If audit is only a **best-effort** monitoring channel for routine reads, logging failures can be routed to a separate operational alert; this **never** flips `DENY` to `PERMIT`.

If a sensitive workflow requires **guaranteed audit logging before execution**, audit becomes a *precondition*: if the mandatory step fails, execution cannot proceed. For writes, use a **transactional outbox** or write audit inside the same transaction to avoid "mutated data without a trace."

Do not use `finally` to call a logging function that might throw and accidentally mask the root cause or leave post-commit outcome ambiguous. Audit errors and side-effect outcomes must be classified separately.

## 11. Anti-Patterns to Avoid

| Anti-pattern | Why dangerous? | Safe practice |
| --- | --- | --- |
| `catch { return true; }` | Turns check error into access | Grant only with a valid final `PERMIT` |
| Unconstrained `catch { return cachedPermit; }` | Allows stale or cross-tenant permissions | Reviewed cache policy, TTL, and invalidation |
| `Promise.race([check, timeout]).catch(() => allow())` | Timeout becomes a bypass | Timeout must block; handle still-running work |
| Turning PIP error into fake "active" membership | Fabricates non-existent grant facts | Distinguish `absent` and `unavailable` |
| Checking broad role only, ignoring resource | BOLA/IDOR and cross-tenant access | Check ID, relation, status, and actual tenant |
| Catching all exceptions and returning `403` | Hides operational outages, hinders investigation | Classify errors, block operation, record true cause |
| Checking permissions on frontend | Direct API calls can bypass | Server-side PEP on all read/write paths |
| Checking permission then writing by ID alone | TOCTOU, races, resource scope changes | Write-time guards, version/transaction |
| Performing side effects before evaluating permission | Error returned after data sent or state changed | Check permission first; separate prepare/commit |
| Retrying non-idempotent POST/writes unconditionally | Repeats operation when first commit succeeded | Idempotency, transaction ID, outcome verification |
| Skipping permission check at worker execution | Permission revoked after enqueue still used | Reauthorize or use clearly scoped capability |

**An exception is not a policy.** Safety cannot be guaranteed by simply wrapping with a broad `try/catch`; consistent permission-check structure, trusted data sources, and side-effect controls are required.

## 12. Fault Injection Testing

Test cases must verify **response**, **authorization decision**, **side effects**, and **audit**. Testing only that the API returns `403`/`503` is insufficient if the document still gets modified.

| Test case | Simulated fault | Expected authorization / execution result | Additional verification |
| --- | --- | --- | --- |
| Valid editor edits draft in same tenant | `PERMIT` and update succeeds | Only `title` changes, version increments properly |
| Viewer tries to edit draft | `DENY` | No record modified |
| Tenant `T1` admin edits `T2` document | Not executed | No `T2` data disclosed |
| Membership query succeeds but absent | `DENY` | Not confused with timeout |
| Membership service timeout | Evaluation error, no update | Audit records provider timeout |
| PIP returns invalid role | No `PERMIT` | Schema validation blocks bad data |
| PDP throws exception | No update | No fallback `true` branch |
| Policy version fails to load | Not executed per designed safe mechanism | Draft or wrong version not used |
| `INDETERMINATE` | PEP does not execute | Error response contains no sensitive info |
| Payload adds `ownerId` or `tenantId` | Validation rejects | No mass assignment |
| Resource moves to `published` after authorization | UPDATE matches nothing | Locked document not written |
| Membership revoked between check and write | Preconditions fail at write time | No update if immediate effect required |
| Connection lost before commit | Success not confirmed | Verify rollback if transaction uncommitted |
| Connection lost after commit | Outcome may be unknown | Check state/idempotency before retry |
| Mandatory audit fails to write | Mandatory-audit action not executed | No unaudited changes |
| Best-effort audit fails | Authorization decision not inverted | Separate operational alert raised |
| Export job loses permission before running | Content not exported | Temporary export resource not published |
| Batch contains one cross-tenant resource | Forbidden resource untouched | Follows defined atomic or partial contract |

### Invariants to Prove

```text
For every request:
  if there is no final, trustworthy PERMIT decision,
  no protected operation may execute.

For every exception before commit:
  the operation must leave no unauthorized changes.

For every subject with membership only in T1:
  exceptions or fallbacks must not create access on T2 resources.
```

For multi-service operations, the "no side effect" invariant must be defined by **transactional boundaries and compensation capability**; you cannot promise to roll back a sent email, distributed file, or external transaction merely by catching an exception.

Use unit tests for the evaluator, integration tests across API/DB, network disconnect tests or fake PIP/PDP returning bad data, file downloads, and background jobs; also verify telemetry is rich enough to separate operational faults from lack of permission.

## 13. Applied Exercise: Invoice Approval

A system has two tenants `A` and `B`. Action `invoice:approve` is allowed when:

1. Approver has an `active` membership in the current tenant with role `finance_approver`.
2. Invoice actually belongs to that tenant and has status `pending`.
3. `invoice.amount <= membership.approvalLimit`.
4. MFA session is verified.
5. Approval is effective only once; duplicate approvals on user retry must be prevented.

Design:

1. Policy with allow, deny, and evaluation-error outcomes; distinguish **absent** membership from PIP **timeout**.
2. Placement of PEP, PDP, PIP; where trusted `tenantId`, `invoice.status`, and `version` must be used.
3. Handling flow when PDP returns `PERMIT` but someone else approves the invoice right before the write.
4. Handling when DB commit succeeds but connection drops before the API responds; idempotency key design and result lookup.
5. Audit controls when invoice approval mandates an unbypassable trail.
6. At least eight test cases covering PIP failure, MFA failure, mistyped `approvalLimit`, tenant B resource, duplicate retry, and delayed background job.

**Reference hints:** PIP/PDP errors leave no trustworthy `PERMIT`, so do not approve; `approvalLimit` looked up successfully and smaller than the amount is grounds for `DENY`; an invoice moving out of `pending` must cause the conditional update to match nothing; when commit outcome is uncertain, never retry a non-idempotent operation by assuming the prior attempt failed.

## 14. Key Takeaways

**Fail safely on exception** in authorization means **never turning errors into access and never letting errors allow protected operations to run out of control**. To achieve this, the system must separate `DENY` from evaluation errors, enforce at a server-side PEP, verify subject/action/resource/context and tenant from trusted sources, execute only on a valid `PERMIT`, and design transactions, preconditions, idempotency, auditing, and fault-injection tests for side effects. Every exception must lead to **safe, traceable behavior**, never a "skip permission check" branch.
