# Delegation Duration: Time Bounds on Delegated Authority

Lan manages financial documents for tenant `T1`. While on leave, Lan wants to delegate `invoice:approve` to Binh for certain invoices in project `P7` **from 09:00 on 01/12 until before 18:00 on 03/12**. If the system only stores `delegateTo=binh` without an expiration timestamp, Binh could continue approving invoices after Lan returns. If the system stores an expiration but checks it only once at login, a task started before 18:00 could continue executing after the permission has expired.

**Delegation duration** is the set of rules defining **when a delegated permission becomes effective, until when it remains effective, within what limits it may be extended, and how it must be blocked once expired or revoked**. Duration is an attribute of the **delegation grant**, not merely the lifetime of a session, an access token, a support ticket, or a line of text in the UI.

This lesson belongs to the **Delegation** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. We apply the **subject – action – resource – context** model and distinguish authentication from authorization; combining RBAC, ABAC, object-level and tenant-level permissions, server-side enforcement, policy administration, auditing, and testing privilege-escalation paths.

> **Principle:** A delegation grants authority only when **the authorized recipient, exact action, exact tenant/resource, valid time interval, and all other conditions are satisfied**. Authority must never be extended simply because a session is alive, a token has not expired, a cache still holds `PERMIT`, or a job is already queued.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **delegation duration**, **role assignment duration**, **session/token lifetime**, **MFA freshness**, and **approval/ticket expiry**.
2. Design validity intervals with `notBefore` and `expiresAt` using **inclusive start, exclusive end** semantics: `notBefore <= now < expiresAt`.
3. Bound duration by the **delegator's source authority**, tenant policy, action/resource, and onward delegation chains.
4. Handle extensions, shortening, revocation, source-authority changes, caching, clocks, async jobs, and **TOCTOU**.
5. Model data and implement authorization decisions with SQL, TypeScript, and a server-side PEP.
6. Build audits and a test matrix covering time boundaries, state transitions, and cross-tenant access.

## 2. What Is Delegation and Where Does Duration Live?

**Delegation** is when an authorized principal (**delegator**) grants another principal (**delegatee**) the ability to perform one or more actions within permitted scope and conditions. The system must check **what the delegator is authorized to delegate**, not merely whether the delegator holds the business permission themselves.

Example:

```text
Lan (delegator) --delegates--> Binh (delegatee)

Action:      invoice:approve
Tenant:      T1
Resource:    project/P7 (eligible invoices in P7)
Effective:   2026-12-01T02:00:00Z
Expires:     2026-12-03T11:00:00Z
Permission:  active only within [notBefore, expiresAt)
```

The UTC timestamps correspond to 09:00 and 18:00 Vietnam time (UTC+07:00) on the example dates. Never compare local time strings lacking timezone offsets and assume they represent the same instant.

### 2.1. Entities and Relationships to Distinguish

| Concept | Meaning | Authorization Question |
| --- | --- | --- |
| **Delegator** | Party/account granting authority | Does it hold valid source authority and `delegate` permission? |
| **Delegatee** | Party/account receiving authority | Is it authenticated, active, and within allowed scope? |
| **Delegated action** | Specific action | Is it `invoice:approve` rather than `invoice:*`? |
| **Resource/tenant scope** | Resources the permission applies to | Only invoices of project `P7` in `T1`, or the whole tenant? |
| **Not before** | Start instant | Has the request reached the effective start time? |
| **Expires at** | **Exclusive** end instant | Has the permission expired? |
| **Grant state/version** | Active, revoked, version... | Was the grant revoked or modified after issuance? |
| **Policy/context** | MFA, invoice status, source authority, SoD | Are all other conditions still satisfied? |

### 2.2. Delegation Is Not Automatically a Tenant-Wide Role

Binh may hold the `viewer` role in `T1` while simultaneously holding an `invoice:approve` delegation on project `P7` for three days. This **does not mean** Binh becomes `finance_approver` for all projects or is granted `role:assign`.

Conversely, a user with a direct `finance_approver` role must still satisfy tenant, object, status, and Separation of Duties (SoD) checks. Delegation does not bypass those constraints.

## 3. Validity Time Interval: One Clear Convention

For a grant `g`, standardize:

```text
g.notBefore   = effective start timestamp
g.expiresAt   = effective end timestamp, excluded

timeValid(g, now) =
    g.notBefore <= now AND now < g.expiresAt
```

The **half-open interval** `[notBefore, expiresAt)` prevents two adjacent grants from both being active at the exact handoff instant, and allows precise boundary tests at expiration time.

| Request Time | Grant Starts 09:00, Expires 18:00 | Time Check Result Alone |
| --- | --- | --- |
| 08:59:59.999 | Not started yet | **DENY** |
| 09:00:00.000 | Exact start time | Passes time check |
| 12:00:00.000 | Within interval | Passes time check |
| 17:59:59.999 | Just before end | Passes time check |
| 18:00:00.000 | Exact expiration time | **DENY** |
| 18:00:00.001 | After expiration | **DENY** |

Passing the **time** check is only **one necessary condition**. If Binh has been removed from the tenant or the invoice is no longer in an approvable state, the request must still be blocked even at 12:00.

### 3.1. Store Canonical Timestamps Instead of Ambiguous Dates/Times

Store UTC timestamps with consistent precision and semantics, for example:

```json
{
  "notBefore": "2026-12-01T02:00:00Z",
  "expiresAt": "2026-12-03T11:00:00Z",
  "requestedTimeZone": "Asia/Ho_Chi_Minh"
}
```

The API may accept times with offsets, then parse/validate and convert them into a canonical instant. User timezones serve input and display, whereas authorization comparisons must rely on **instants with offsets or UTC**. In regions with DST, a local hour may not exist or may occur twice; handle ambiguous input intentionally.

Never trust `now` from the client as authorization proof. The PDP/PEP obtains time from a **trusted server clock**, with a policy for handling clock errors or skew.

### 3.2. Validation Before Creating a Grant

A duration issuance request must be validated:

- `notBefore` and `expiresAt` are valid timestamps with explicit offset/UTC semantics, not `NaN` or unparseable strings.
- `notBefore < expiresAt`; empty or inverted intervals must be rejected.
- `expiresAt - notBefore` does not exceed the **max duration** set by the action/tenant policy.
- Start/end times do not exceed the authority bounds the delegator is actually permitted to pass onward.
- Resource/tenant/action in the grant are verified, not merely taken from the request body.
- The new grant does not violate limits on count, tier, risk level, SoD, or delegation chains.

Depending on policy, you may forbid grants starting too far in the future, forbid grants starting in the past, or restrict overly short grants; these are **operational rules to define explicitly**, not mandatory properties of every system.

### 3.3. Duration and Token TTL Are Not the Same

| Time Type | Applies To | Must Not Be Inferred |
| --- | --- | --- |
| **Delegation duration** | A scoped delegated permission | Session is alive therefore delegation is alive |
| **Session lifetime** | Authentication session | Valid session means holding `invoice:approve` |
| **Access token `exp`** | Token is rejected after expiry | Unexpired token means grant has not been revoked |
| **MFA freshness** | Recency of step-up authentication proof | Just completed MFA means extra permissions granted |
| **Approval/ticket expiry** | Workflow basis/condition | Open ticket means grant is still active |
| **Cached PERMIT TTL** | Duration a decision may be reused | Cache may outlive delegation expiry |

For example, Binh's token expires at 20:00 while the delegation expires at 18:00. Starting at 18:00, the API must deny `invoice:approve` via delegation. Never wait for the token to expire or for the user to re-login.

## 4. Duration Must Be Bounded by Source Authority

Suppose Lan may only approve invoices in `T1` until 15:00 because Lan's role assignment is temporary. Lan **cannot create a delegation for Binh until 18:00** to extend authority past her own limit, unless policy explicitly permits a separately approved independent grant type.

The safe default design is **attenuation**:

```text
DelegatedActions   ⊆ DelegatorDelegableActions
DelegatedResources ⊆ DelegatorDelegableResources
DelegatedTenants   ⊆ DelegatorAllowedTenants
DelegatedTime      ⊆ DelegatorAuthorityTime
DelegatedDepth      <= PolicyMaxDepth

Additionally: delegatee must be valid; constraints/SoD/ABAC still apply.
```

### 4.1. Intersection of Time Intervals

If Lan's source authority spans `[09:00, 15:00)` and Lan requests a delegation `[10:00, 18:00)`, the intersection is only:

```text
Parent authority:   [09:00 ---------------- 15:00)
Requested child:           [10:00 ---------------------- 18:00)
Intersection:              [10:00 ------- 15:00)
```

Two valid strategies depending on design:

1. **Reject** out-of-bounds requests, returning a clear error `DURATION_EXCEEDS_PARENT`. This is easy to audit and avoids confusion.
2. **Clamp** the grant down to the intersection if the API contract explicitly documents it and the user is informed of the **actual granted duration**. Never silently return success through 18:00 while the grant works only until 15:00.

If the intersection is empty, **never issue an active grant**.

### 4.2. What If Source Authority Is Revoked Early?

Suppose Lan was granted authority until 15:00, but an admin revokes it at 11:00. Two different semantics can exist:

- **Dependent delegation:** Binh's grant depends continuously on Lan's source authority; when Lan loses authority, Binh also loses authority within the committed revocation window.
- **Independently approved grant:** Binh's grant was converted into a standalone authorization by a competent authority, no longer dependent on Lan. This must be a **distinct policy and approval workflow**, not an implicit behavior.

**Choose and document clear semantics.** Examples in this lesson use **dependent delegation**: when source authority, a parent grant, or required membership is revoked, child authority is no longer a valid basis for permit. This prevents a user from "handing off permissions" to retain access after being revoked.

### 4.3. Multi-Level Onward Delegation

For example, Lan delegates to Binh, and Binh is allowed to delegate onward to An. Duration cannot be extended at any step:

```text
Lan -> Binh: [09:00, 17:00), action read+comment, project P7
Binh -> An:  [10:00, 15:00), action read, project P7

Valid if Binh holds onward-delegation right and policy allows this depth.

Binh -> An:  [10:00, 20:00) => DENY / must narrow before 17:00.
Binh -> An:  action delete => DENY if parent does not allow delete.
Binh -> An:  project P8    => DENY if parent covers only P7.
```

When checking An's permissions, the server must verify **the entire active grant chain**, parents/ancestors, depth, and active policy; looking only at the leaf grant's valid `expiresAt` is insufficient. Disallow cycles, invalid self-delegation, or grants to unverified principals.

## 5. When and Where Is Duration Checked?

The **PEP** (Policy Enforcement Point) intercepts operations on the server. The **PDP** (Policy Decision Point) evaluates grants and policies. The **PIP** (Policy Information Point) supplies membership, roles, resources, grant chains, and revocation status. The **PAP** (Policy Administration Point) publishes policies on scope, max duration, delegation depth, and audit obligations.

```mermaid
flowchart TD
    A[Invoice approve request] --> B[Authentication: principal and session]
    B --> C[PEP identifies action, tenant, invoice]
    C --> D[PIP loads grant, parent, membership, resource]
    E[PAP: policy version and max duration] --> F[PDP evaluates]
    D --> F
    F --> G{Grant matches scope, active, and unexpired?}
    G -->|No, missing data, error| X[Do not execute, audit]
    G -->|Yes| H{ABAC, SoD, invoice state satisfied?}
    H -->|No| X
    H -->|Yes| I[Execute conditionally at commit]
    I --> J[Audit outcome]
```

### 5.1. Evaluating at Three Different Points in Time

| Point | Example | Control |
| --- | --- | --- |
| **Creation** | Lan requests delegating Binh until 18:00 | Verify Lan can delegate, scope, max duration, source authority |
| **Usage** | Binh calls `invoice:approve` at 14:00 | Verify grant active, unexpired, matching tenant/invoice/action, parent, MFA |
| **Execution/commit** | Request reaches DB at 18:00:01 | Guard invariants at commit; never blindly rely on a pre-18:00 permit |

A request receiving `PERMIT` at 17:59:59.900 yet writing data at 18:00:00.200 is a **time-of-check to time-of-use (TOCTOU)** scenario. For high-risk operations, policy must define **the effective decision timestamp** and corresponding enforcement mechanism. The safe pattern in this lesson requires the grant to remain valid at the **guarded commit point**, or have a dedicated, transparently designed transactional reserve/lease/authorization mechanism. Never assume "started before expiry means allowed to finish anytime."

### 5.2. What If the PDP/PIP Cannot Retrieve Time or the Grant?

If `notBefore`, `expiresAt`, parent authority, or revoked status cannot be verified, there is **no permit**. The PDP may return `INDETERMINATE` and the PEP must block (fail closed), never allowing access simply because the expiration check timed out.

Never rely on `Date.now()` from a browser, a clock header in an HTTP request, or a timestamp declared by a job producer. Server clocks must be synchronized; if severe clock skew occurs, never turn the error into unbounded permission.

## 6. Extending and Modifying Duration Are Not Arbitrary Operations

**Extending delegation** is a sensitive operation: someone able to extend a grant could retain permissions after the initial approval expired.

| Operation | Meaning | Control Principle |
| --- | --- | --- |
| `delegation:create` | Create new grant | Check delegator and scope/TTL |
| `delegation:extend` | Push `expiresAt` later | Re-verify source authority, max duration, approval, audit |
| `delegation:shorten` | Move `expiresAt` earlier | Do not create new permissions outside old interval |
| `delegation:revoke` | Terminate early | Record state/epoch, invalidate caches and dependent child grants |
| `delegation:redelegate` | Create child delegation | Check forwarding authority and depth limit |
| `delegation:change-scope` | Change action/tenant/resource | Treat as permission change, not merely editing dates |

### 6.1. Extensions Must Be Evaluated Like Fresh Grants

Never expose a generic PATCH endpoint allowing Binh to submit `{"expiresAt":"2099-01-01T00:00:00Z"}` and update the DB. If a delegatee can self-extend indefinitely, the original `expiresAt` is merely decorative.

A safe design may require the **delegator**, an independent manager, or an authoritative workflow to approve extensions. Every extension must check:

- Requester holds the appropriate `delegation:extend` action.
- Grant is not revoked; state and policy permit extension.
- New duration fits within source authority, action duration limit, and approval scope.
- Parent authority and memberships remain valid, including chains if any.
- Required MFA/SoD or additional review is satisfied for risky operations.
- Grant is updated **atomically by version**, auditing old/new expiry.

**Never reactivate a revoked grant by changing its expiry.** If policy allows resuming work after revocation, a new grant must be created through the proper approval workflow.

### 6.2. A Rolling Window Is Not Infinite Authority

Some products limit each grant issuance to 24 hours while allowing users to request extensions repeatedly. If extensions are auto-approved endlessly, the 24-hour cap **does not actually bound total access duration**. Policy may require **maximum total lifetime**, max extension count, mandatory cool-off periods, fresh approval, and periodic review.

### 6.3. Relative vs. Absolute Duration

Users may request "delegate for 8 hours" or "until 18:00 on 03/12." The API must turn the request into an explicit pair of instants. If computing `expiresAt = notBefore + 8 hours`, clarify whether that means **8 hours of elapsed real time** or **8 calendar hours in a timezone**; in timezones with DST transitions, the two meanings can differ.

In authorization examples, store **UTC instants** and compute time arithmetic with a reliable time library, avoiding manual local string arithmetic or passing ambiguous formats to `Date.parse`.

## 7. SQL Data Model for Time-Bounded Delegation

A delegation table should not store only `delegatorId` and `delegateeId`. At minimum, retain **scope**, **validity window**, **state**, **parent relation if re-delegated**, and **version for concurrent updates**.

### 7.1. Illustrative PostgreSQL Schema

```sql
CREATE TABLE delegation_grants (
  id VARCHAR(64) PRIMARY KEY,
  tenant_id VARCHAR(64) NOT NULL,
  delegator_id VARCHAR(64) NOT NULL,
  delegatee_id VARCHAR(64) NOT NULL,
  action VARCHAR(128) NOT NULL,
  resource_type VARCHAR(32) NOT NULL,
  resource_id VARCHAR(64) NOT NULL,
  parent_grant_id VARCHAR(64) NULL,
  allow_redelegate BOOLEAN NOT NULL DEFAULT FALSE,
  state VARCHAR(16) NOT NULL,
  not_before TIMESTAMPTZ NOT NULL,
  expires_at TIMESTAMPTZ NOT NULL,
  grant_version BIGINT NOT NULL DEFAULT 1,
  policy_version VARCHAR(64) NOT NULL,
  approval_ref VARCHAR(64) NULL,
  reason_ref VARCHAR(64) NOT NULL,
  created_at TIMESTAMPTZ NOT NULL,
  revoked_at TIMESTAMPTZ NULL,
  UNIQUE (tenant_id, id),
  FOREIGN KEY (tenant_id, parent_grant_id)
    REFERENCES delegation_grants(tenant_id, id),
  CHECK (delegator_id <> delegatee_id),
  CHECK (state IN ('ACTIVE', 'REVOKED')),
  CHECK (not_before < expires_at),
  CHECK (grant_version > 0),
  CHECK (revoked_at IS NULL OR state = 'REVOKED')
);

CREATE INDEX delegation_by_delegatee
  ON delegation_grants(tenant_id, delegatee_id, action, resource_type, resource_id);
```

**Meaning:** `TIMESTAMPTZ` stores an instant with unambiguous timezone semantics in PostgreSQL; display formatting varies by connection timezone, while comparisons operate on the instant. `parent_grant_id` enables tracing onward delegation, and the composite foreign key prevents referencing a parent in **another tenant**.

This is an illustrative schema, not a substitute for production design. The following constraints **cannot be proven by single-row CHECK constraints alone**: recipient still holds valid membership, delegator holds `delegate` permission, parent is unrevoked, child duration falls within parent, child action/resource is no broader, chain depth, approval workflow, and SoD. Those require a policy evaluator and controlled transaction/consistency mechanisms.

### 7.2. Querying Currently Valid Direct Grants

```sql
SELECT id, tenant_id, delegator_id, delegatee_id, action,
       resource_type, resource_id, parent_grant_id,
       not_before, expires_at, grant_version
FROM delegation_grants
WHERE tenant_id = :verified_resource_tenant_id
  AND delegatee_id = :authenticated_subject_id
  AND action = :required_action
  AND resource_type = :verified_resource_type
  AND resource_id = :verified_resource_id
  AND state = 'ACTIVE'
  AND not_before <= CURRENT_TIMESTAMP
  AND CURRENT_TIMESTAMP < expires_at;
```

This query filters only the **leaf grant**: a matching row is insufficient to conclude `PERMIT`. The server must check the parent chain, current source authority, membership, resource status, deny policies, and other conditions. `verified_resource_tenant_id`/`verified_resource_id` must come from a resource loaded by the server in the proper scope; `authenticated_subject_id` comes from the authenticated principal.

**PostgreSQL timing note:** `CURRENT_TIMESTAMP` reflects the start time of the transaction. In long transactions, it is not necessarily the real instant just before commit; if expiration must be verified at actual execution time, use an appropriate time-retrieval strategy such as `clock_timestamp()` and handle it consistently per design. Never think that merely adding `expires_at > CURRENT_TIMESTAMP` at the start of a transaction solves TOCTOU.

### 7.3. Create / Extend / Revoke Need Transactions

A delegation creation flow can execute:

1. Authenticate actor and target, select the exact tenant/resource/action.
2. Lock or verify source authority version and parent grant within an appropriate transaction.
3. Validate `notBefore/expiresAt`, max duration, scope, depth, approver, and policy version.
4. Write the grant in `ACTIVE` state with initial version, plus audit/outbox in the same transaction if needed.
5. Invalidate permission/chain caches and notify the PEP per the revocation contract.

Extension or revocation must use **compare-and-set** on `grant_version`, preventing two operations from overwriting different expirations:

```sql
-- Illustrative revocation of a leaf grant; write permission and parent
-- dependencies have been verified earlier in the appropriate transaction.
UPDATE delegation_grants
SET state = 'REVOKED',
    revoked_at = clock_timestamp(),
    grant_version = grant_version + 1
WHERE id = :grant_id
  AND tenant_id = :tenant_id
  AND state = 'ACTIVE'
  AND grant_version = :expected_version;
```

Check the updated row count; `0` means the grant already changed state or the version mismatched—never report a baseless revocation success. With **dependent delegation**, revoking a parent must render descendants **unusable** even if `REVOKED` has not yet been materialized on every child grant.

### 7.4. Concurrency Control at the Invoice Approval Point

After a `PERMIT`, the business operation must still be conditional on the resource:

```sql
-- Illustrates optimistic concurrency for the invoice only.
-- Delegation and parent-chain checks remain in the PDP/transaction.
UPDATE invoices
SET status = 'approved',
    approved_by = :authenticated_actor_id,
    version = version + 1
WHERE tenant_id = :verified_tenant_id
  AND id = :verified_invoice_id
  AND project_id = :authorized_project_id
  AND status = 'pending'
  AND created_by <> :authenticated_actor_id
  AND version = :expected_invoice_version;
```

This statement prevents certain invoice races and enforces **no self-approval**, but does not by itself prove the delegation remained valid at commit. For immediate revocation commitments or strict time bounds, design a corresponding transaction/fence or verification mechanism. **Grant version and invoice version are two different things.**

## 8. TypeScript Example: Checking Duration and Delegation Chains

The illustrative example uses a **fixed scope down to a single document/invoice**, to focus on duration rather than wildcard handling. The model can be extended to projects or resource sets, but when extending you must precisely define a trusted **subset** check on the delegation scope.

### 8.1. Defining Structures

```ts
type Action = "invoice:read" | "invoice:approve";

type VerifiedSubject = Readonly<{
  id: string;
  authenticated: boolean;
  active: boolean;
  activeTenantIds: readonly string[];
}>;

type Invoice = Readonly<{
  id: string;
  tenantId: string;
  projectId: string;
  createdBy: string;
  status: "draft" | "pending" | "approved" | "void";
  classification: "standard" | "restricted";
  version: number;
}>;

type DelegationGrant = Readonly<{
  id: string;
  parentId: string | null;
  delegatorId: string;
  delegateeId: string;
  tenantId: string;
  resourceId: string;
  action: Action;
  state: "ACTIVE" | "REVOKED";
  allowRedelegate: boolean;
  notBeforeMs: number;
  expiresAtMs: number;
  grantVersion: number;
}>;

type AuthorizationContext = Readonly<{
  nowMs: number;                       // Server clock.
  verifiedMfaAtMs: number | null;      // Verified by IdP/session.
  rootAuthorityValidNow: boolean;      // PIP verifies source authority.
  policyMaxDurationMs: number;
  policyMaxDepth: number;
}>;

type Decision =
  | { effect: "PERMIT"; grantId: string }
  | { effect: "DENY"; reason: string };

function intervalValid(grant: DelegationGrant, nowMs: number): boolean {
  return Number.isFinite(nowMs) &&
    Number.isFinite(grant.notBeforeMs) &&
    Number.isFinite(grant.expiresAtMs) &&
    grant.notBeforeMs < grant.expiresAtMs &&
    grant.notBeforeMs <= nowMs &&
    nowMs < grant.expiresAtMs;
}

function hasFreshMfa(atMs: number | null, nowMs: number): boolean {
  return atMs !== null &&
    Number.isFinite(atMs) && atMs <= nowMs &&
    Number.isFinite(nowMs) && nowMs - atMs <= 5 * 60_000;
}
```

`rootAuthorityValidNow` represents a **server-side check result**: the root delegator currently holds source authority for the action/resource and delegation authority per policy. It is **not data from an HTTP body**, and cannot be replaced by `actor.isAdmin` or a boolean saved when the grant was created. For resources delegated via a project, the PIP must prove the current project–invoice relation.

### 8.2. Decision Engine with Chain from Leaf Grant to Root Grant

We require the `chain` loaded by the PIP in **leaf → parent → root** order. A real system must construct the chain from verified stores rather than trusting the client to supply these elements.

```ts
function authorizeDelegatedInvoiceAction(
  subject: VerifiedSubject | null,
  action: Action,
  invoice: Invoice,
  chain: readonly DelegationGrant[],
  context: AuthorizationContext,
): Decision {
  const deny = (reason: string): Decision => ({ effect: "DENY", reason });
  const now = context.nowMs;

  if (!subject?.authenticated || !subject.active || !Number.isFinite(now)) {
    return deny("INVALID_SUBJECT_OR_TIME");
  }
  if (!subject.activeTenantIds.includes(invoice.tenantId)) {
    return deny("NO_ACTIVE_TENANT_MEMBERSHIP");
  }
  if (!Number.isSafeInteger(context.policyMaxDepth) ||
      context.policyMaxDepth < 1 ||
      !Number.isFinite(context.policyMaxDurationMs) ||
      context.policyMaxDurationMs <= 0) {
    return deny("INVALID_DELEGATION_POLICY");
  }
  if (chain.length === 0 || chain.length > context.policyMaxDepth) {
    return deny("INVALID_DELEGATION_DEPTH");
  }
  if (!context.rootAuthorityValidNow) return deny("ROOT_AUTHORITY_REVOKED");
  if (invoice.status === "void") return deny("INVOICE_VOID");
  if (invoice.classification !== "standard") {
    return deny("CLASSIFICATION_REQUIRES_OTHER_POLICY");
  }

  const leaf = chain[0];
  if (leaf.delegateeId !== subject.id) {
    return deny("LEAF_NOT_ASSIGNED_TO_SUBJECT");
  }
  const visited = new Set<string>();

  for (let i = 0; i < chain.length; i += 1) {
    const current = chain[i];
    if (!current.id || visited.has(current.id)) {
      return deny("DELEGATION_CYCLE_OR_DUPLICATE");
    }
    visited.add(current.id);

    // Every link must be active, match action/object/tenant, and be unexpired.
    if (current.state !== "ACTIVE" ||
        current.tenantId !== invoice.tenantId ||
        current.resourceId !== invoice.id ||
        current.action !== action ||
        !intervalValid(current, now) ||
        current.expiresAtMs - current.notBeforeMs >
          context.policyMaxDurationMs ||
        !Number.isSafeInteger(current.grantVersion) ||
        current.grantVersion < 1) {
      return deny("GRANT_INVALID_OR_EXPIRED");
    }

    if (i + 1 < chain.length) {
      const parent = chain[i + 1];
      if (current.parentId !== parent.id ||
          current.delegatorId !== parent.delegateeId ||
          !parent.allowRedelegate ||
          current.notBeforeMs < parent.notBeforeMs ||
          current.expiresAtMs > parent.expiresAtMs) {
        return deny("PARENT_CHAIN_OR_DURATION_VIOLATION");
      }
    } else if (current.parentId !== null) {
      // Root must not have a parent unreturned by the PIP.
      return deny("INCOMPLETE_PARENT_CHAIN");
    }
  }

  if (action === "invoice:approve") {
    if (invoice.status !== "pending") return deny("INVOICE_NOT_PENDING");
    if (invoice.createdBy === subject.id) {
      return deny("SELF_APPROVAL_FORBIDDEN");
    }
    if (!hasFreshMfa(context.verifiedMfaAtMs, now)) {
      return deny("FRESH_MFA_REQUIRED");
    }
  }

  return { effect: "PERMIT", grantId: leaf.id };
}
```

**The illustrative policy set is intentionally conservative:** every link must share the same tenant, resource ID, action, and remain unexpired. It **does not support** delegating from a broader set of actions or resources down to a narrower set; if an application needs that, replace the exact equality checks with **trusted subset checks** while verifying object conditions of the resource on every request.

Inputs `chain`, `subject`, `invoice`, and `context` are assumed to have passed runtime validation / authoritative PIP loading. To be production-ready, you must additionally check root authority by **exact scope and version**, the status of each intermediary, revoked accounts/grants, SoD, audit, deny policies, consistency controls, and limits on grant count/depth. This is an example of **duration evaluation**, not a complete IAM library.

### 8.3. Testing Timestamps and Inheritance Cases

```ts
const start = Date.parse("2026-12-01T02:00:00Z");
const end = Date.parse("2026-12-03T11:00:00Z");
const binh: VerifiedSubject = {
  id: "usr_binh", authenticated: true, active: true,
  activeTenantIds: ["T1"],
};
const invoice: Invoice = {
  id: "INV-42", tenantId: "T1", projectId: "P7",
  createdBy: "usr_lan", status: "pending",
  classification: "standard", version: 5,
};
const grant: DelegationGrant = {
  id: "DG-42", parentId: null,
  delegatorId: "usr_lan", delegateeId: "usr_binh",
  tenantId: "T1", resourceId: "INV-42",
  action: "invoice:approve", state: "ACTIVE",
  allowRedelegate: false, notBeforeMs: start, expiresAtMs: end,
  grantVersion: 1,
};
const ctx: AuthorizationContext = {
  nowMs: start,
  verifiedMfaAtMs: start - 60_000,
  rootAuthorityValidNow: true,
  policyMaxDurationMs: 7 * 24 * 60 * 60_000,
  policyMaxDepth: 2,
};

authorizeDelegatedInvoiceAction(binh, "invoice:approve",
  invoice, [grant], ctx);
// PERMIT: exact start instant, all other conditions satisfied.

authorizeDelegatedInvoiceAction(binh, "invoice:approve",
  invoice, [grant], { ...ctx, nowMs: start - 1 });
// DENY: GRANT_INVALID_OR_EXPIRED (before notBefore).

authorizeDelegatedInvoiceAction(binh, "invoice:approve",
  invoice, [grant], { ...ctx, nowMs: end, verifiedMfaAtMs: end - 60_000 });
// DENY: GRANT_INVALID_OR_EXPIRED, [start, end) excludes end.

authorizeDelegatedInvoiceAction(binh, "invoice:approve",
  { ...invoice, tenantId: "T2" }, [grant], ctx);
// DENY: NO_ACTIVE_TENANT_MEMBERSHIP.

authorizeDelegatedInvoiceAction(binh, "invoice:approve",
  invoice, [{ ...grant, state: "REVOKED" }], ctx);
// DENY: GRANT_INVALID_OR_EXPIRED.

authorizeDelegatedInvoiceAction(binh, "invoice:approve",
  invoice, [grant], { ...ctx, rootAuthorityValidNow: false });
// DENY: ROOT_AUTHORITY_REVOKED.
```

**Timestamps in the example are simulated snapshots.** In a real request, the server fetches fresh grant/membership state and a trusted `now` rather than relying on variables captured at login or in an earlier request. Also test a child grant with `expiresAt > parent.expiresAt`; policy must deny that chain even if the leaf appears unexpired.

## 9. PEPs for APIs and Asynchronous Workers

### 9.1. Approval API Must Independently Decide Permission

```ts
// Pseudocode: repository/identity/delegations/audit provided by system.
app.post("/tenants/:tenantId/invoices/:id/approve", requireAuthentication,
  async (req, res) => {
    try {
      const actor = await identity.currentVerifiedSubject(req.auth);
      const invoice = await invoices.findWithinTenant(
        req.params.tenantId, req.params.id
      );
      if (!invoice) return res.sendStatus(404);

      const chain = await delegations.currentChainFor({
        subjectId: actor?.id,
        tenantId: invoice.tenantId,
        resourceId: invoice.id,
        action: "invoice:approve",
      });
      const context = await authorizationContext.loadVerified({
        sessionId: req.auth.sessionId,
        rootGrantId: chain?.[chain.length - 1]?.id,
        tenantId: invoice.tenantId,
        resourceId: invoice.id,
        action: "invoice:approve",
        nowMs: Date.now(),
      });
      const decision = authorizeDelegatedInvoiceAction(
        actor, "invoice:approve", invoice, chain ?? [], context
      );
      await audit.recordDecision(actor?.id, invoice.id, decision);
      if (decision.effect !== "PERMIT") return res.sendStatus(403);

      // At commit: verify authority conditions / grant version / fence,
      // invoice status/version, tenant, and notBefore <= now < expiresAt.
      const committed = await invoices.approveConditionally({
        tenantId: invoice.tenantId,
        invoiceId: invoice.id,
        expectedInvoiceVersion: invoice.version,
        delegationId: decision.grantId,
        actorId: actor!.id,
      });
      if (!committed) return res.sendStatus(409);
      return res.sendStatus(204);
    } catch (err) {
      reportAuthorizationDependencyFailure(err);
      return res.sendStatus(503);
    }
  });
```

**This is integration pseudocode.** `approveConditionally()` does not become secure by name alone: the implementation must genuinely enforce grant/parent/actor conditions, scope, and timing at the committed consistency level. If auditing is mandatory, use a corresponding transaction/outbox mechanism; never return an error claiming failure if the DB already committed without traceability.

### 9.2. Jobs Enqueued Before Expiry Yet Executed After Expiry

Suppose Binh clicks `Generate report` at 17:59, the API returns `202 Accepted` and creates a job. The worker starts processing at 18:10, after the delegation expired at 18:00.

```text
17:59:00   API creates job with requestedBy=Binh, operation=report:export
18:00:00   Delegation expires
18:10:00   Worker picks up job

Never assume: "job created while permission was active => allowed forever."
```

Valid handling models must be **explicitly chosen**:

- **Evaluate at execution:** the worker verifies that role/tenant/resource/action/delegation remain valid at run time; if expired, reject, cancel, or require new approval.
- **Explicitly authorized execution lease:** at enqueue time, create a **separate** transactional authorization with explicit scope, duration, artifact binding, and revocation. The lease must not self-extend indefinitely; the worker must still verify the lease conditions.

In this foundational module, **evaluate at execution** is the clearer, lower-risk default. Never pass `authorized=true`, `canApprove=true`, or self-declared permissions in the queue as final proof.

### 9.3. Permissions on Derived Resources

An export generated while a delegation was valid may persist after the grant expires. Separately determine: who may download the file, how long signed URLs remain valid, whether they are revoked when the parent grant is revoked, whether the artifact contains cross-tenant data, and who may delete/cancel it. The duration of **permission to create an export** does not automatically define the **duration of permission to download the artifact**.

## 10. Caching, Clocks, and Tricky Edge Cases at Expiration

### 10.1. Cache Keys and `PERMIT` TTL

Results may depend on:

```text
subjectId + sessionId/assurance + action + tenantId + resourceId
+ leafGrantId/grantVersion + ancestorVersions
+ rootAuthorityVersion + policyVersion + resourceVersion
+ notBefore/expiresAt + MFA/risk context
```

You do not necessarily put every raw field into the key, yet every factor capable of **changing the decision** must be reflected through the key, version, TTL, or invalidation. In particular, a cached `PERMIT` **must not outlive** the earliest `expiresAt` across the entire chain. If a parent is revoked early, TTL alone does not ensure immediate blocking.

### 10.2. Evaluation Time and Clock Skew

Across multiple services, unsynchronized clocks may cause PEP A to think 5 seconds remain while DB/worker B considers the grant expired. Design points needed:

1. Synchronize system clocks and monitor skew.
2. Standardize `[notBefore, expiresAt)` semantics and timestamp precision across services.
3. Use a single authoritative time source at the appropriate decision/commit point.
4. If skew exceeds the trust threshold for sensitive actions, **block rather than implicitly extend**.
5. Never add a `grace period` past expiry merely to hide clock bugs; if tolerance is needed, make it an explicit, risk-assessed policy reflected in the actual granted duration.

A **monotonic clock** suits measuring elapsed duration within a process, whereas `expiresAt` is an absolute calendar instant that must reference a trusted wall clock. Never swap them arbitrarily.

### 10.3. Never Let Caches or Retries Resurrect a Revoked Grant

If grant `DG-42` is revoked at 11:00, an extension request at 11:01 based on a stale read **must not transition it back to ACTIVE**. Use version/state compare-and-set and explicit policy: a revoked grant can only be replaced by a **new grant creation workflow**, properly authorized and audited.

For retries after a timeout, an idempotency key or unique grant ID prevents issuing multiple distinct grants that inadvertently extend total duration. However, idempotency **does not replace** authorization.

### 10.4. Tenant/Role Changes While the Grant Still Has Time Left

A grant expiring tomorrow may still **cease to be valid today** because:

- The delegatee is disabled or removed from the tenant.
- The delegator loses source authority in the dependent delegation model.
- A parent grant is revoked/expired or changes scope.
- The invoice is already approved/deleted/transitioned or moved to another project.
- Policy changes, classification sensitivity increases, or SoD is violated.
- The session is revoked or MFA is no longer fresh enough for the operation.

Remaining time must never be used to bypass those conditions.

## 11. Auditing, Policy Management, and Duration Monitoring

### 11.1. Events That Must Be Traceable

When creating, extending, shortening, or revoking a delegation, audits should record the **actual actor**, recipient, tenant/resource/action, before/after interval, source authority or parent ID, reason/ticket, approval, policy version, and commit outcome.

Example of a request denied due to expiration:

```json
{
  "event": "authorization.delegation_decision",
  "requestId": "req_8421",
  "actorId": "usr_binh",
  "tenantId": "T1",
  "resourceId": "INV-42",
  "action": "invoice:approve",
  "delegationId": "DG-42",
  "parentGrantId": null,
  "delegationVersion": 1,
  "policyVersion": "delegation-duration-v3",
  "notBefore": "2026-12-01T02:00:00Z",
  "expiresAt": "2026-12-03T11:00:00Z",
  "evaluatedAt": "2026-12-03T11:00:01Z",
  "decision": "DENY",
  "reason": "GRANT_EXPIRED",
  "enforcement": "NO_APPROVAL_COMMIT"
}
```

Reason codes can be more granular than in the minimal TypeScript function, provided they originate from trusted PDP/PIP state. Never log access tokens, session cookies, MFA codes, secrets, or invoice contents. Prevent users lacking permission to read audits from inferring private resources or permission structures of other tenants.

### 11.2. Managing Duration Policies

The Policy Administration Point must define:

- **Max duration by action and risk level:** read may be longer than approve, export, or publish policy.
- **Permitted scope:** tenant, project, document, or specific actions; never make `*` the default.
- **Redelegation:** allowed or not, max depth, parent bounds, and descendant invalidation.
- **Renewal:** who may request, who approves, maximum cumulative lifetime, extension count limit.
- **Revocation contract:** how soon after revocation the PEP must block; design tokens/caches/workers to meet it.
- **Policy version and migration:** when max duration is reduced, should existing grants exceeding the new limit be shortened/revoked or grandfathered by controlled decision?

**Never assume a policy change automatically revokes all old grants** or keeps all old grants. Behavior must be defined and tested; for sensitive permissions, prefer behavior that never implicitly widens authority.

### 11.3. Operational Monitoring

Useful signals: grants with no expiry or overly distant expiry, unusual extension counts, child grants broader than parents, post-expiry activity, requests executing right at time boundaries, PIP timeouts, stale caches, approvals after actor/parent revocation, jobs running past expiry, and break-glass usage counts. Monitoring helps detect issues, **yet never replaces the PEP**.

## 12. Delegation Duration Test Matrix

Tests must cover **exact boundaries**, parent/child durations, authority changes, and **data consequences**. For blocked requests, verify the invoice **is not approved** or report **is not exported**, rather than asserting HTTP `403` alone.

| Test Case | Condition | Expected Result |
| --- | --- | --- |
| Just before start | `now = notBefore - 1 ms` | **DENY** |
| Exact start | `now = notBefore` | Time valid; may **PERMIT** if all conditions pass |
| Inside interval | `notBefore < now < expiresAt` | Time valid |
| Just before expiry | `now = expiresAt - 1 ms` | Time valid, does not guarantee post-expiry commit |
| Exact expiry | `now = expiresAt` | **DENY** |
| After expiry | `now > expiresAt` | **DENY** |
| Empty interval | `notBefore = expiresAt` | Grant cannot be created |
| Inverted interval | `notBefore > expiresAt` | Validation error, grant not created |
| Invalid timestamp | NaN, missing, string missing offset per contract | Validation error / **DENY** |
| Grant exceeds max duration | 90 days when policy allows 7 days | **DENY** |
| Grant in different timezone | Local time entered with another offset | Convert accurately to UTC and evaluate instant |
| Future-starting grant | Grant exists but notBefore not yet reached | **DENY** at usage time |
| Session outlives delegation | Token `exp` after `expiresAt` | **DENY** once grant expires |
| Fresh MFA but grant expired | Just completed MFA | **DENY**; MFA does not revive grant |
| Exact tenant/document scope | Actor, action, resource match | May **PERMIT** |
| Wrong tenant | Grant T1, request T2 | **DENY** |
| Wrong resource | Grant INV-42, request INV-99 | **DENY** |
| Wrong action | Grant read, request approve | **DENY** |
| Wrong delegatee | Binh's grant, An's request | **DENY** |
| Inactive delegatee | Grant unexpired yet user locked | **DENY** |
| Delegatee left tenant | No longer has tenant membership | **DENY** |
| Delegator lost source authority | Dependent grant, root authority revoked | **DENY** |
| Parent expires before child | Child expiry longer than parent | Reject issuance, or **DENY** at runtime |
| Parent revoked | Child still ACTIVE in DB | **DENY** per dependent delegation |
| Child starts before parent | `child.notBefore < parent.notBefore` | **DENY** |
| Parent forbids redelegate | Child exists with `allowRedelegate=false` | **DENY** |
| Child has wrong grantor | `child.delegator != parent.delegatee` | **DENY** |
| Missing parent chain | `parentId` set but PIP returns leaf only | **DENY** |
| Cyclic chain | Grant/parent form a cycle | **DENY**, no infinite loop |
| Exceeds max depth | Chain longer than policy allows | **DENY** |
| Self-extension | Delegatee modifies expiry without permission | **DENY**; DB unchanged |
| Extension beyond parent | New expiry exceeds source authority | **DENY** |
| Extending revoked grant | Update with old version or REVOKED state | Do not revive grant |
| Two concurrent extensions | Same expected version | Only valid update succeeds via compare-and-set |
| Max cumulative lifetime | Each extension adds 1 day, total exceeds policy | **DENY** if policy caps total |
| Cached PERMIT past expiry | Cache from a minute ago still within TTL | Never return stale permit |
| Parent revoked yet child cache stale | Ancestor edge removed | Invalidate/fence, **DENY** on time |
| Severe clock skew | PDP/DB disagree on time | Fail closed per policy |
| Self-approved invoice | Binh is the creator, grant still active | **DENY** per SoD |
| Invoice not pending | Grant unexpired yet invoice already approved | **DENY** |
| Expires before commit | Permit at t1, expiry occurs before t2 | Block commit violating policy |
| Job runs after expiry | Job enqueued before expiry | Re-evaluate; never export past expiry |
| Job wrong tenant | Worker switches resource/tenant | **DENY**, never trust queue payload |
| PDP/PIP failure | Cannot load chain or source authority | **Fail closed** |
| New policy published | Max duration reduced or action banned | Handle old grants per defined migration/deny rule |
| Other API skips check | GraphQL / legacy REST v1 / bulk route | Integration test detects bypass |
| Mandatory audit fails | Cannot persist log before side effect | Do not commit violating contract; durable audit |

**Unit tests** use a mocked clock to test `notBefore/expiresAt` down to the millisecond, max duration, parent chains, and role/tenant/object checks. **Integration tests** must exercise the API, PIP/PDP, tokens/sessions, caches, workers, database, transactions, and audits, including concurrency tests when roles/grants are revoked or resource states change.

### Case Study

Lan holds `invoice:approve` and `delegation:create` in tenant `T1` on `INV-42`, valid from 09:00 until before 17:00. Lan wants to delegate to Binh from 10:00 until 19:00. Policy allows at most 24 hours per grant, requires staying within source authority, and uses **dependent delegation**. Binh is an active member of `T1`, not allowed to redelegate. At 14:00, Lan's source authority is revoked. Binh creates an approval job at 13:59 and the worker runs at 14:02.

**Questions:** (1) Can the grant be issued until 19:00? (2) If the system clamps, what is the actual granted expiry? (3) After 14:00, can Binh still approve? (4) Can the 14:02 job rely on the 13:59 permit? (5) What if Binh modifies `expiresAt` to the next day?

**Answers:** (1) **No** as requested, because it exceeds the 17:00 source authority. (2) Maximum valid interval is `[10:00, 17:00)` if the API transparently supports clamping and all other conditions hold. (3) **No**, because dependent delegation loses its basis once Lan's source authority is revoked, regardless of the 17:00 expiry. (4) **Cannot automatically reuse the old permit**; the worker must re-evaluate or hold an independent execution lease with explicit scope, duration, and revocation. (5) **DENY** if Binh lacks the extend action and approval; the grant also cannot outlive its parent/source authority.

## 13. Key Takeaways

- **Delegation duration** is the **validity window of a scoped grant**, not the lifetime of a session, token, ticket, or cache. Use `notBefore <= now < expiresAt` with explicit UTC/offset timestamps.
- **Delegated authority must be bounded by source authority** in action, tenant, resource, duration, and onward delegation. Child grants cannot outlive parents; revoking a parent affects children under dependent delegation.
- **Extension is a permission change**, requiring authority, duration/cumulative lifetime limits, policy recheck, transactions, versioning, and audit. Never let recipients self-extend or revive revoked grants.
- **PEP/PDP evaluate on the server at usage time**, and sensitive operations must protect time bounds at commit. Requests or jobs started before expiry do not automatically remain authorized after expiry.
- **Caches/workers/clocks/revocation** must adhere to freshness and consistency contracts. When current time or grant status cannot be verified, **deny by default / fail closed**.
- **Tenant, object, SoD, and ABAC remain mandatory**, even while a delegation is active. Auditing and testing boundary times, parent chains, cross-tenant isolation, stale permits, and actual side effects are essential parts of a secure authorization system.
