# Context Collection in the Authorization Request Lifecycle

## 1. What Is Context and When Is It Collected?

An **authorization** request is commonly modeled with four components: **subject – action – resource – context**. Within it, **context** is the set of facts about the **ongoing access attempt** that policy needs to reach the right decision.

For example, the same manager and the same invoice may be permitted to approve when the login session has verified MFA, yet denied when MFA has not been verified; or allowed while the invoice is `pending`, yet disallowed once the invoice is `approved`.

```text
Authorization request:
  subject: user:u17
  action: invoice:approve
  resource: invoice:INV-42
  context:
    activeTenantId: T1
    mfaVerified: true
    requestTime: <trusted server timestamp>

Decision = evaluate(policy, subject, action, resource, context)
```

**Context collection** is the stage of retrieving, verifying, and normalizing the necessary facts from the **authenticated session, permission management system, resource database, and trusted runtime environment**, before the PDP (Policy Decision Point) evaluates policy. This stage typically follows authentication and may continue on demand when the PDP needs extra attributes from a PIP (Policy Information Point).

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, this topic connects distinguishing authentication from authorization with RBAC, ABAC, object-level permissions, tenant boundaries, server-side enforcement, policy governance, auditing, and access-control testing.

**Terminology note:** depending on the policy engine, roles, `resource.status`, and `resource.tenantId` may be termed *subject attributes* or *resource attributes* rather than *context attributes*. When referring to "collecting request context," this lesson covers **all relevant facts the PDP requires**; during normalization, keep the origin and type of each attribute clear instead of dumping everything into arbitrary JSON.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **client-asserted parameters** from **server-verified facts** used for authorization.
2. Identify the attributes that must be collected for a tenant- and object-scoped RBAC/ABAC policy.
3. Design a PEP–PIP–PDP flow ensuring data has the right provenance, type, timing, and freshness.
4. Safely handle missing, invalid, stale, or service-unavailable attributes.
5. Test resilience against context spoofing, BOLA/IDOR, cross-tenant access, MFA flaws, and TOCTOU.

## 2. Where Does Context Fit in the Request Lifecycle?

A request lifecycle can be illustrated as follows:

```mermaid
flowchart TD
    A["Client calls API"] --> B["PEP: authenticate session/token"]
    B --> C["Normalize action, resource ID, proposed tenant"]
    C --> D["Verify active tenant and membership"]
    D --> E["PIP: fetch resource attributes, role, MFA, environment"]
    E --> F{"Required facts complete, trusted, well-typed?"}
    F -->|No| G["Do not execute; DENY or evaluation error depending on cause"]
    F -->|Yes| H["Build normalized authorization input"]
    H --> I["PDP evaluates policy and returns decision"]
    I --> J{"Valid final PERMIT?"}
    J -->|No| K["PEP denies; no data returned / no write"]
    J -->|Yes| L["PEP executes with matching scope/preconditions"]
    G --> M["Appropriate audit or metric"]
    K --> M
    L --> M
```

These steps do not have to be separate services. For instance, the PEP and PDP can live in the same backend; the PIP can query the database via a repository. A PDP may also **pull** extra attributes from a PIP on its own during evaluation. Regardless of architecture, **unverified context must never be used to grant `PERMIT`**.

### Key Milestones to Identify

| Milestone | Work | Output |
| --- | --- | --- |
| **Reception** | Accept route, resource ID, payload, headers; enforce limits and structural checks | **Untrusted** request parameters |
| **Authentication** | Verify token/session, signature, expiry, audience, issuer per system rules | Trusted subject identity and session state |
| **Action/scope resolution** | Assign business action from server-declared route; pick active tenant and verify standing there | Normalized action, verified tenant |
| **Fact collection** | Load membership, real resource, owner/ACL links, MFA status, time, or risk level if policy requires | Attribute set with clear provenance and types |
| **Evaluation** | PDP applies rules, combining algorithm, default deny | `PERMIT`, `DENY`, or indeterminate outcome |
| **Enforcement** | PEP proceeds only on valid final decision; guards conditions that can change before write | Scoped execution or denial |
| **Audit** | Record decision, policy version, failure cause, and execution outcome | Forensic evidence without leaking secrets |

Never treat `activeTenantId` taken from the URL or `X-Tenant-ID` as verified at reception; that is merely the **tenant the client is requesting to use**.

## 3. Which Context Groups Should Be Collected?

Not every request needs every fact. Collect **enough for policy evaluation** while avoiding unnecessary fetches, yet every selected condition must have proof.

| Fact group | Examples | Trusted source | When needed? |
| --- | --- | --- | --- |
| **Identity and session** | `subjectId`, session reference ID, `authTime` | Backend-verified session/token | Every user action |
| **Entitlement and membership** | `role`, `active`, groups, tenant scope | IAM, membership store, ACL service | RBAC, tenant permissions, relationships |
| **Authentication assurance** | `mfaVerified`, strong-auth timestamp | Verified session, trusted IdP | Exporting sensitive reports, transfers, permission changes |
| **Active tenant** | `activeTenantId=T1` | Server verifies user has valid membership/scope | Multi-tenant systems |
| **Resource attributes** | `tenantId`, `ownerId`, `status`, `classification`, `version` | Database/backend owning the resource | Object-level permissions, ABAC, TOCTOU |
| **Relationships** | `assigneeId`, `projectId`, `sharedWith` | Verified relationship/ACL data | Owner, assignee, ReBAC, sharing |
| **Time** | `requestTime`, business hours, delegation expiry | Trusted server/infra clock | Time-bounded rules |
| **Network origin** | Normalized client IP, internal network | Properly configured trusted reverse proxy/gateway | Network-restricted policies |
| **Device/risk** | Device posture, risk level | Trusted device/risk evaluation source | Conditional access, step-up authentication |
| **Delegation** | Acting-on-behalf-of, scope, expiry | Verified token/capability or grant store | Service calls, proxies, background jobs |
| **Proposed change** | Fields and values intended for update | Parsed/validated payload **not yet self-authorized** | Update/assign/approve/transition |

**Context is not limited to headers or HTTP parameters.** An attribute like `mfaVerified` may reside in the session, while `resource.status` must be queried from the database. Likewise, a client value such as `proposedChange.amount` may be needed during policy evaluation, but must be **structurally and value-validated**, never treated as permission information itself.

### Record Facts at the Right Granularity

A subject may hold `admin` in `T1` yet `viewer` in `T2`; hence `role=admin` **does not mean** "system-wide admin." A document with `ownerId=u17` belonging to tenant `T2` does not grant read access to `u17` operating in `T1`. Facts must carry scope to prevent combining true values from **different scopes**.

## 4. Trust Boundary: Declared Input vs. Verified Facts

Clients can alter URLs, queries, bodies, cookies, and many headers. These are **request inputs**, not independent decision authorities.

| Incoming API value | Risk | How to handle |
| --- | --- | --- |
| `tenantId` in URL or header | Client switches from `T1` to `T2` | Verify membership in selected tenant and match resource's real tenant |
| `role`, `isAdmin`, `permissions` in JSON | Client self-escalates privilege | Load roles/entitlements from authoritative server store |
| `mfaVerified=true` in body | Spoofing strong authentication | Use MFA state strictly from verified session/IdP |
| `ownerId`, `status`, `classification` in payload | Spoofing current resource attributes | Read pre-update state from database |
| Unpredictable resource ID | Client may still learn someone else's ID | Still enforce object-level authorization (BOLA/IDOR) |
| `X-Forwarded-For` / `Forwarded` | Spoofing IP to bypass network policy | Trust only proxies in configured trust chain; strip direct untrusted headers |
| Unverified JWT claims | Spoofing issuer/subject/scope | Verify signature, issuer, audience, expiry, and claim semantics |
| Client-sent timestamp | Forging time inside allowed window | Use server clock or trusted time source |
| `X-User-ID` sent by frontend | Spoofing identity | Derive subject from server auth; internal headers trusted only behind authenticated and isolated gateway |

**Wrong example:**

```ts
// WRONG: client-sent body and headers are treated as verified facts.
const allowed =
  request.headers.get("x-user-role") === "admin" &&
  (await request.json()).mfaVerified === true;
```

This example lets the client set its own role and MFA status. Similarly, disabling the `tenantId` input or hiding the "Approve" button on the frontend does not stop a hand-crafted request.

**Principled approach:** authenticate the session to obtain `subjectId`; load active membership in the server-verified tenant; read the real resource by ID and tenant; fetch MFA indicators from a trusted authentication source; only then construct the authorization input.

## 5. Designing a Context Schema and Provenance Trail

A strict schema prevents confusing attributes or overlooking missing data. The JSON below **illustrates only the logical data block** assembled by the server, not a payload clients are allowed to submit:

```json
{
  "subject": {
    "id": "u17",
    "membership": { "tenantId": "T1", "role": "finance_approver", "active": true }
  },
  "action": "invoice:approve",
  "resource": {
    "type": "invoice",
    "id": "INV-42",
    "tenantId": "T1",
    "status": "pending",
    "amountMinorUnits": 125000,
    "version": 7
  },
  "context": {
    "activeTenantId": "T1",
    "mfaVerified": true,
    "evaluationTime": "2026-11-28T08:00:00Z"
  },
  "proposedChange": { "nextStatus": "approved" }
}
```

In production systems, you may also need **provenance** (data source), `fetchedAt`, `policyVersion`, attribute IDs/traces, or assurance levels for diagnostics. You do not necessarily pass all of these to the PDP if unused in policy; avoid sending tokens, passwords, MFA secrets, or unnecessary personal data into logs or over the network.

### Defining a Contract for Each Attribute

| Attribute | Type and constraints | Required? | If missing or invalid |
| --- | --- | --- | --- |
| `subject.id` | ID from verified session | Yes | Unauthenticated; do not proceed |
| `membership` | Exact tenant, valid role, `active` boolean | Yes for membership-based actions | Clean lookup not found → deny; load error → evaluation error |
| `resource.tenantId` | ID from backend-managed record | Yes for tenant-scoped resources | Unverifiable → do not grant |
| `resource.status` | Supported enum value | Yes if policy depends on status | Bad schema/missing → evaluation error |
| `context.mfaVerified` | Boolean from trusted session | Yes for MFA-protected actions | Confirmed `false` → unmet; unverifiable → evaluation error |
| `context.evaluationTime` | UTC time from server | Only when policy depends on time | Untrusted clock → never evaluate time rules permissively |
| `sourceIp` | IP via trusted proxy chain | Only if policy actually uses IP | Unverifiable → never treat as internal trusted network |

**Not every missing attribute must yield `INDETERMINATE`.** If policy defines it as optional with valid branches, the evaluator may continue. However, **a failure to load a required value** must never turn into a permissive default.

## 6. Business Example: Collecting Context for Invoice Approval

Suppose an enterprise has two tenants `T1`, `T2`, with roles `employee`, `finance_approver`, `finance_admin`. An invoice has:

```text
Invoice {
  id, tenantId, status, amountMinorUnits, version
}
status = pending | approved | rejected
```

Illustrative policy for `invoice:approve`:

1. Subject holds an **active** membership in the verified current tenant.
2. Role in that tenant is `finance_approver`.
3. Invoice actually belongs to the current tenant and is `pending`.
4. Invoice amount does not exceed the active membership's `approvalLimitMinorUnits`.
5. The login session has verified MFA at the level required by policy.
6. Action `invoice:approve` executes only if a **valid final `PERMIT` decision** is returned and the state at write time still allows transitioning to `approved`.

### Facts That Must Be Collected

| Attribute | Role | Trusted source | Must verify |
| --- | --- | --- | --- |
| `subject.id` | Identify approver | Authenticated session | Never spoofed by client |
| `membership.tenantId` | Bind permission scope | Membership store/IAM | Matches verified tenant |
| `membership.role` | RBAC | Membership store/IAM | Equals `finance_approver` |
| `membership.active` | Permission validity | Membership store/IAM | `true` at required time |
| `membership.approvalLimitMinorUnits` | Limit-based ABAC | Authoritative system | Non-negative integer; matching units |
| `invoice.tenantId` | Block cross-tenant access | Invoice database | Matches verified tenant |
| `invoice.status`, `invoice.version` | Workflow, concurrency conditions | Invoice database | `pending`, current version |
| `invoice.amountMinorUnits` | Resource-value ABAC | Invoice database | Integer type and consistent currency unit |
| `context.mfaVerified` | Step-up assurance | Trusted session/IdP | `true` per MFA policy |

If the system supports multiple currencies, limit conditions must specify **currency, minor unit, and conversion rules**. Never compare `amount` as strings or arbitrary floats. Client-submitted `amount` or `status` are merely proposed updates, **never replacing** the real invoice loaded from the database.

### Decision Matrix

| Scenario | Verified facts | Outcome | Explanation |
| --- | --- | --- | --- |
| Valid approver | Same tenant, right role, `pending`, within limit, MFA | `PERMIT` | All conditions satisfied |
| Wrong tenant | Membership `T1` but invoice `T2` | `DENY` | Boundary violation |
| Invalid role | `employee` in the right tenant | `DENY` | Lacks approval permission |
| Already approved invoice | `status=approved` | `DENY` or workflow conflict | Invalid state transition |
| Exceeds limit | Amount greater than verified limit | `DENY` | ABAC condition unmet |
| No MFA | Trusted MFA state is `false` | `DENY` | Context condition unmet |
| MFA unavailable | MFA provider timeout | `INDETERMINATE` or evaluation error | Cannot verify mandatory requirement |
| No membership | Lookup succeeded, no record | `DENY` | No permission in tenant |
| Membership service error | Cannot establish membership | `INDETERMINATE` or evaluation error | Never assume `finance_approver` |

In this example, **"is the user logged in?"** was already handled by authentication. **"Is the role still active in this tenant, what is the invoice's state, and is MFA satisfied?"** are what decide authorization.

## 7. TypeScript Practice: Building Trusted Context on the Server

The following example models an invoice-approval API with context collection separated from the evaluator. `requireAuthenticatedSession`, `resolveVerifiedActiveTenant`, `loadMembership`, `loadInvoiceWithinTenant`, `readVerifiedMfaFromSession`, `auditAuthz`, and `approveInvoiceAtomically` are **illustrative application-provided interfaces**.

### 7.1. Data Types and Result Definitions

```ts
type Role = "employee" | "finance_approver" | "finance_admin";

type Membership = {
  tenantId: string;
  role: Role;
  active: boolean;
  approvalLimitMinorUnits: number;
};

type Invoice = {
  id: string;
  tenantId: string;
  status: "pending" | "approved" | "rejected";
  amountMinorUnits: number;
  version: number;
};

type AuthzInput = {
  subject: { id: string; membership: Membership };
  action: "invoice:approve";
  resource: Invoice;
  context: {
    activeTenantId: string;
    mfaVerified: boolean;
  };
};

type Decision =
  | { effect: "PERMIT"; reason: string }
  | { effect: "DENY"; reason: string };

class ContextUnavailableError extends Error {}
class ForbiddenError extends Error {}
class ConflictError extends Error {}
```

TypeScript types apply only at authoring/compile time; real data from databases, tokens, or HTTP must still be **validated at runtime**.

### 7.2. Resolving Context and Verifying Data Integrity

```ts
async function collectInvoiceContext(
  session: Awaited<ReturnType<typeof requireAuthenticatedSession>>,
  request: Request,
  invoiceId: string,
): Promise<AuthzInput | null> {
  // Client may select a tenant, but resolver must verify standing.
  const tenantId = await resolveVerifiedActiveTenant(session, request);

  // Distinguish null (clean lookup, not found) from query error (throw).
  const [membership, invoice] = await Promise.all([
    loadMembership(session.userId, tenantId),
    loadInvoiceWithinTenant(invoiceId, tenantId),
  ]);
  if (membership === null || invoice === null) return null;

  // Validate schema before use. Unexpected fields must not be implicitly coerced.
  if (
    (membership.active !== true && membership.active !== false) ||
    (membership.role !== "employee" &&
      membership.role !== "finance_approver" &&
      membership.role !== "finance_admin") ||
    typeof membership.tenantId !== "string" ||
    typeof invoice.tenantId !== "string" ||
    (invoice.status !== "pending" &&
      invoice.status !== "approved" &&
      invoice.status !== "rejected") ||
    !Number.isSafeInteger(membership.approvalLimitMinorUnits) ||
    membership.approvalLimitMinorUnits < 0 ||
    !Number.isSafeInteger(invoice.amountMinorUnits) ||
    invoice.amountMinorUnits < 0 ||
    !Number.isSafeInteger(invoice.version) ||
    invoice.version < 0
  ) throw new ContextUnavailableError("invalid-attribute-schema");

  if (membership.tenantId !== tenantId || invoice.tenantId !== tenantId) {
    return null; // Never apply permissions from one tenant to another tenant's resource.
  }

  // Never trust MFA flag from body; retrieve from verified session with proper freshness.
  const mfaVerified = await readVerifiedMfaFromSession(session);
  if (typeof mfaVerified !== "boolean") {
    throw new ContextUnavailableError("mfa-not-verifiable");
  }

  return {
    subject: { id: session.userId, membership },
    action: "invoice:approve", // Action determined by server route.
    resource: invoice,
    context: { activeTenantId: tenantId, mfaVerified },
  };
}
```

**Key details to note:**

- `resolveVerifiedActiveTenant` must not merely return a client-supplied string; it must verify the user's scope per system contract. If unverifiable due to error, throw rather than picking an arbitrary tenant.
- `loadInvoiceWithinTenant` must query by **both ID and tenant** or an equivalent mechanism, reducing the risk of exposing out-of-tenant objects.
- `membership.active=false` must be preserved so policy returns `DENY`, not conflated with `unavailable`. Schema validation must cover IDs/tenants, status enums, and critical data types.
- If a verified session token carries MFA info, still consider **freshness** per action (e.g., recent MFA). Claim names and verification depend on the IdP/architecture; never trust a boolean flag with unclear semantics.

### 7.3. PDP Evaluating Policy on Normalized Context

```ts
function evaluateInvoiceApproval(input: AuthzInput): Decision {
  const { subject, resource, context } = input;
  const deny = (reason: string): Decision => ({ effect: "DENY", reason });

  if (
    subject.membership.tenantId !== context.activeTenantId ||
    resource.tenantId !== context.activeTenantId
  ) return deny("tenant-mismatch");
  if (subject.membership.active !== true) return deny("inactive-membership");
  if (subject.membership.role !== "finance_approver") {
    return deny("wrong-role");
  }
  if (resource.status !== "pending") return deny("invoice-not-pending");
  if (resource.amountMinorUnits > subject.membership.approvalLimitMinorUnits) {
    return deny("approval-limit-exceeded");
  }
  if (context.mfaVerified !== true) return deny("mfa-required");

  return { effect: "PERMIT", reason: "approval-policy-satisfied" };
}
```

Policy never auto-grants on unknown actions/resources: in this example, the action is fixed as `invoice:approve` and the route uses only this evaluator. In multi-action engines, explicitly check the action and **default-deny** when no rule matches.

### 7.4. PEP Blocking Without PERMIT and Writing Conditionally

```ts
async function approveInvoice(request: Request, invoiceId: string) {
  // Authentication is handled separately; invalid session is not
  // confused with PIP/PDP error and can return 401 per API contract.
  const session = await requireAuthenticatedSession(request);
  let input: AuthzInput | null;
  let decision: Decision;

  try {
    input = await collectInvoiceContext(session, request, invoiceId);
    if (input === null) throw new ForbiddenError();
    decision = evaluateInvoiceApproval(input);
  } catch (error) {
    if (error instanceof ForbiddenError) throw error;
    // Never turn PIP/PDP errors into access grants.
    await recordEvaluationFailureBestEffort({
      action: "invoice:approve",
      resourceId: invoiceId,
      reason: "context-or-policy-unavailable",
    });
    throw new ContextUnavailableError("authorization-unavailable");
  }

  await auditAuthz({
    subjectId: input.subject.id,
    tenantId: input.context.activeTenantId,
    action: input.action,
    resourceId: input.resource.id,
    decision: decision.effect,
    reasonCode: decision.reason,
  });

  if (decision.effect !== "PERMIT") throw new ForbiddenError();

  const updated = await approveInvoiceAtomically({
    actorId: input.subject.id,
    tenantId: input.context.activeTenantId,
    invoiceId: input.resource.id,
    expectedVersion: input.resource.version,
    // Re-check status, limit, membership/permissions, and conditions
    // that must remain valid at commit time inside the DB/transaction.
  });
  if (!updated) throw new ConflictError("Approval conditions changed");
  return toAuthorizedInvoiceView(updated);
}
```

Additional production design considerations: an exception from `auditAuthz` can halt the operation; if durable auditing is mandatory before approval, use an appropriate **transaction/outbox** so changes are never committed without a trace. For best-effort auditing, handle logging failures on a separate path without altering the meaning of the decision.

`approveInvoiceAtomically` must re-enforce conditions that could change before write. If policy relies on MFA/role states checked earlier and the business requires permissions to remain valid at commit time, ensure consistency with the session and permission store rather than checking `invoice.version` alone.

## 8. Context Freshness, Validity, and Consistency

Context is always collected **at a point in time**. Many attributes can change right after being fetched: a user's role is revoked, a document changes owner, an invoice is approved by someone else, or MFA/session validity expires.

| Attribute | Can change due to | Protection strategy to consider |
| --- | --- | --- |
| Membership/role | Admin revokes permission or switches tenant | Query live permissions, cache invalidation, bound cache age |
| Owner/assignee | Reassignment or re-sharing | Evaluate on real record and re-check at write time |
| Resource status | `pending → approved` / `draft → published` | `version`, transactions, conditional UPDATE |
| MFA/authentication age | Session expiry, step-up expiration | Check timestamps and assurance level per policy |
| Risk/device posture | Device state changes, risk service updates | Short TTL or re-evaluation on high-risk operations |
| Network address | Proxy, VPN, connection changes | Use only trusted ingress origin for that specific request |
| Policy version | PAP publishes new policy | Pin version at evaluation, manage rollout/rollback |

**TOCTOU (time-of-check to time-of-use)** occurs when a condition holds during evaluation yet fails before execution. Good context collection **does not by itself solve TOCTOU**; writes must enforce constraints at the DB and transaction layer.

Illustrative example:

```sql
-- Tenant, status, and version are checked right at write time.
UPDATE invoices
SET status = 'approved',
    version = version + 1
WHERE id = :invoice_id
  AND tenant_id = :verified_tenant_id
  AND status = 'pending'
  AND version = :expected_version
RETURNING id, tenant_id, status, version;
```

This SQL **does not yet include** role, MFA, or approval-limit conditions; those must be guaranteed by the authorization flow and consistency mechanisms suited to business requirements. When membership can change concurrently, use transactions or commit-time authorization strong enough for the threat; never claim "race-proof" solely via `expected_version`.

### Time-Based Context and Clock Synchronization

Rules like "allow only during business hours" require agreement on **time zone, business calendar, clock source, DST handling if applicable**, and which timestamp is evaluated. Never use a client-supplied `Date.now()`; server clocks must be synchronized and policies must handle untrusted clocks safely.

## 9. Missing Context, Data Source Failures, and Fail-Closed Behavior

Distinguishing the following cases is fundamental to building a secure and operable system:

| Scenario | Meaning | How to handle |
| --- | --- | --- |
| Membership lookup legitimately returns "not found" | No entitlement in tenant | `DENY` |
| Membership store timeout | Unknown whether entitlement exists | Evaluation error/`INDETERMINATE`, do not grant |
| Verified MFA is `false` | MFA condition unmet | `DENY` |
| Cannot retrieve MFA state | Unable to verify condition | Evaluation error, do not grant |
| Tenant-scoped resource lookup legitimately returns `null` | No object within allowed scope | Do not return resource; `404` or defined response policy |
| Resource returns schema-invalid `status` | Untrustworthy evaluation data | Validation/evaluation error; do not grant |
| Policy uses only role, not IP | Missing IP need not fail | Do not invent conditions outside the policy |
| Policy requires trusted network origin yet proxy cannot be verified | Required condition missing | Never infer request comes from internal network |
| PIP returns facts from expired cache | Lacks valid proof per freshness policy | Re-fetch or deny execution |

When an engine uses `PERMIT`, `DENY`, `NOT_APPLICABLE`, `INDETERMINATE`, keep **policy result** distinct from **PEP behavior**. The PEP **never executes** on any final result other than `PERMIT`, while logs must distinguish "insufficient permissions" from "system unable to evaluate."

**There is no rigid rule that every missing attribute produces `INDETERMINATE`.** It depends on whether the attribute is required, policy expressions, and the engine contract. The invariant is: **never backfill an untrusted value to make an authorization condition evaluate to true**.

## 10. Caching Context: Speeding Up with the Right Key and Scope

Collecting context on every request can require many lookups. Caching helps, yet stale facts can cause an erroneous `PERMIT`:

```text
Suggested cacheKey:
  subjectId
  + activeTenantId
  + attributeType
  + resourceId (if a resource attribute)
  + relevant policy/context version
```

Not all data shares the same key or TTL: tenant membership, per-object shares, **per-session** MFA state, per-access risk scores, and policy versions have different freshness requirements. When caching **decisions**, include action, context attributes affecting the decision, and invalidation hooks; caching a role alone does not equate to caching a `PERMIT`.

### Common Pitfalls

- Keying only by `userId` and applying `T1`'s `admin` role to a request in `T2`.
- Using `resourceId` without tenant in systems where IDs can collide across tenants.
- Reusing `mfaVerified=true` from an earlier session in a new session without MFA.
- Continuing to use a revoked membership because cache lacks proper invalidation/TTL.
- Falling back to **indefinitely cached `PERMIT`** during PIP outages to preserve success rates.
- Caching user-scoped authorization facts and sharing them across service accounts or jobs acting for other users.

Organizations must define **revocation latency limits** matched to each action's risk. Financial approvals, policy administration, or sensitive exports generally demand stricter freshness than viewing low-sensitivity info.

## 11. Context for Lists, Batches, Background Jobs, and Secondary APIs

Collecting context for a single object does not protect every path to data.

### List and Search Queries

In `GET /invoices`, users can supply `tenantId`, `ownerId`, date ranges, and status filters. The backend must enforce the verified tenant and filter objects by permission **before pagination, statistics, or returning `totalCount`**. Never treat client query filters as an authorization barrier.

### Bulk Operations

In `POST /invoices/bulk-approve`, invoices may differ in tenant, status, or amount limits. Context must be checked **for each resource**, or via an equivalent, verifiable filter/predicate set. A `PERMIT` on the first invoice does not authorize the whole batch. The API contract must specify **atomic all-or-nothing** vs. **partial results allowed**.

### Asynchronous Jobs

When creating an export job, the context at enqueue time **may no longer hold when the worker runs**. Workers need the initiating user, tenant, action, and resources, and must re-check conditions required by the business to still hold. A service account must never use its infrastructure privileges to bypass the initiator's permissions.

```mermaid
sequenceDiagram
    actor User as User
    participant API as API / PEP
    participant Queue as Job queue
    participant Worker as Worker / PEP
    participant PDP as PDP / PIP
    participant Store as Resource store
    User->>API: Request invoice export
    API->>PDP: Evaluate with current context
    PDP-->>API: PERMIT job creation
    API->>Queue: Record userId, tenantId, action, resource IDs
    Queue->>Worker: Dequeue job
    Worker->>PDP: Collect and verify context at execution time
    alt Valid final PERMIT
        Worker->>Store: Read/export scoped data
    else DENY / collection failure
        Worker->>Worker: Do not release data
    end
```

GraphQL, WebSockets, webhooks, attachments, and object-storage URLs must follow equivalent rules for **trusted context sources, tenant boundaries, and enforcement points**. A protected endpoint does not compensate for an unguarded direct file download path.

## 12. Auditing and Protecting Context Data

To investigate why policy allowed or denied a request, the system needs a clear trail of **attribute sources and quality**, without logging everything collected.

Illustrative audit event:

```json
{
  "event": "authorization.decision",
  "subjectId": "u17",
  "action": "invoice:approve",
  "resourceId": "INV-42",
  "tenantId": "T1",
  "decision": "DENY",
  "reasonCode": "mfa-required",
  "policyId": "invoice-approval",
  "policyVersion": "v3",
  "contextSources": ["verified-session", "membership-db", "invoice-db"]
}
```

`contextSources` here clarifies **where facts came from**, without putting session contents, tokens, amounts, or sensitive data into logs. Evaluation timestamp, request ID, PIP latency, and a "schema validated" flag can be recorded if useful for forensics; adhere to data minimization, tenant/role-scoped log access, and retention policies.

When PIP failures or schema errors occur, internal reason codes can be specific like `membership-provider-timeout` or `resource-tenant-unavailable`; **client responses** generally should not disclose whether another tenant's resource exists. Choose `403`, `404`, `500`, or `503` per the API contract, ensuring no error ever defaults to granting access.

## 13. Context Collection Test Matrix

Tests must verify not only the decision, but also **returned data and actual side effects** when context is spoofed or unavailable.

| Test case | Simulated input change or failure | Expected outcome |
| --- | --- | --- |
| Valid subject, right tenant | Session, membership, invoice, MFA all valid | May `PERMIT` if policy satisfied |
| Client spoofs `role=finance_approver` | Body/header self-asserts elevated role | Client role ignored; no privilege escalation |
| Client swaps `tenantId` | User only in `T1`, request sends `T2` | Unverified tenant never used to grant access |
| Invoice in another tenant | Swap invoice ID to `T2` resource | No cross-tenant read/approval |
| Membership revoked | `active=false` at authoritative source | `DENY` |
| Lookup finds no membership | PIP legitimately returns absent | `DENY`, not confused with timeout |
| Membership provider timeout | Role/active unknown | `INDETERMINATE` or equivalent error; no execution |
| Spoofing MFA in body | Client sends `mfaVerified=true` | Does not alter server-verified MFA |
| Verified MFA is false | Session lacks step-up | `DENY` |
| MFA unverifiable | Session provider error | Never assume `true`; no execution |
| Wrongly typed facts | `active="true"` or limit is a string | Validation rejects; no `PERMIT` |
| Resource status changed after check | `pending → approved` before write | Commit-time precondition blocks second approval |
| Expired token or wrong issuer | Authentication fails | No trusted subject created |
| Spoofing IP via header | Client sets `X-Forwarded-For` to internal IP | Not trusted outside trusted proxy chain |
| Wrongly scoped cache | Role in `T1` read when user acts in `T2` | Cache key/scope prevents tenant mixing |
| Stale MFA cache | `PERMIT` from old MFA session reused in new session | Decision never reused improperly |
| Undefined action | `invoice:delete` sent to API | Default deny; never inferred from role |
| Batch mixes out-of-tenant resource | One invoice belongs to `T2` | Unauthorized invoice untouched |
| Job runs after permission revocation | Actor lost membership | Follow execution-time policy; no unauthorized export |

### Invariants to Verify

```text
Missing verified required context
  => No valid PERMIT.

Membership only in T1, resource only in T2,
no valid cross-tenant sharing policy
  => Action must not execute.

Client alters role, MFA, tenant, owner, or timestamp
  => Does not alter trusted attributes collected by server.
```

Beyond unit tests on policy functions, run integration tests against IAM/PIP, real routes, database, cache, and background jobs. Fault injection—timeouts, bad schemas, clock errors, or network disconnects—catches `catch` blocks that accidentally return `ALLOW`. For denied writes, re-read records to confirm no silent updates occurred.

## 14. Practice Exercise: Collecting Context for Sensitive Tickets

A customer support system has tickets belonging to tenant `A` or `B`. Per-tenant user roles are `agent`, `lead`, `auditor`. Resource `Ticket` has `id`, `tenantId`, `assigneeId`, `classification`, `status`, `version`.

Business requirements:

1. `agent` may read `internal` tickets assigned to them in the current tenant.
2. `lead` may read `restricted` tickets in their tenant when MFA is verified.
3. `lead` may assign `open` tickets to a user with an active membership in the same tenant.
4. `deleted` tickets cannot be operated on via normal APIs.
5. List queries and export jobs must block out-of-scope tickets even if the client picks custom filters or resource IDs.

**Design the context collection step** before writing the PDP:

1. List which attributes belong to subject, resource, context, and proposed change for `ticket:read` and `ticket:assign`.
2. Identify the trusted source for `activeTenantId`, `assigneeId`, `status`, recipient membership, and MFA.
3. Propose a normalized data schema, required attributes, and handling for missing/mistyped fields.
4. Distinguish: **no membership**, **PIP timeout**, **MFA=false**, and **MFA unverifiable**.
5. Specify PEP/PIP/PDP placement and how to stop TOCTOU if a ticket flips to `closed` right before assignment.
6. Design at least eight tests covering spoofed roles, tenant switching, swapped ticket IDs, invalid assignee, MFA, stale cache, and delayed jobs.

**Self-check hints:** `tenantId` in the URL is a proposed scope, not proof itself; `ticket.tenantId` and `assigneeId` must come from the real record; changing the assignee must check the **recipient's** membership as well, not just the caller's role; MFA must be proven by session/IdP. Any failure to collect required attributes must prevent the PEP from executing the action.

## 15. Context Collection Implementation Checklist

Before handing facts to the PDP, check:

- [ ] Subject is authenticated and session/token is verified per contract.
- [ ] Action is determined from business logic and server routes, never trusting client-asserted actions.
- [ ] Resource is looked up from authoritative data sources using verified IDs and scope.
- [ ] Active tenant is verified and roles/memberships are fetched in the **exact tenant**.
- [ ] Attributes used in policy have explicit types, values, provenance, and requiredness.
- [ ] MFA, time, network origin, and device posture are used only when backed by appropriate proof.
- [ ] Data from URLs/queries/bodies/headers is never treated as verified permission attributes.
- [ ] Clean lookups returning no data are distinguished from PIP/dependency failures.
- [ ] Context is sufficiently fresh; caches have proper scope/TTL/invalidation meeting revocation needs.
- [ ] PDP receives sufficient facts to apply policy; PEP never executes without a valid final `PERMIT`.
- [ ] Write actions enforce consistent preconditions at commit time to mitigate TOCTOU.
- [ ] Lists, batches, file downloads, webhooks, and background jobs also collect properly scoped context.
- [ ] Audits capture necessary sources, versions, decisions, and errors without exposing secrets.
- [ ] Test suite covers context spoofing, cross-tenant access, schema errors, timeouts, stale caches, and concurrent updates.

## 16. Key Takeaway

**Context collection is the construction of trustworthy evidence for an authorization decision at request time.** The server must know not only who the user is, but which tenant they operate in, what the real resource is, whether permissions and state are still active, and whether conditions like MFA, time, or risk are proven. Separate client-declared data from verified attributes, enforce schemas and freshness, preserve tenant/object boundaries, handle PIP/PDP failures by **granting no access without a valid `PERMIT`**, and protect execution with proper update conditions. This forms the foundation for RBAC, ABAC, auditing, and access-control testing throughout the authorization request lifecycle.
