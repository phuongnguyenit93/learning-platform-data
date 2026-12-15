# Deleting Old Policies: Safely Ending the Authorization Policy Lifecycle

Suppose a system initially has policy `invoice-approval-v1`: anyone holding the `manager` role in a tenant may approve invoices. After discovering self-approval risks, the security team publishes policy `invoice-approval-v2` with added conditions: cannot approve invoices they created, must match the tenant, and invoice status must be `pending`. If you merely delete the `v1` policy file from a repository without checking APIs, PDPs, caches, and background workers still using the old version, some requests may **continue getting authorized under outdated rules**.

**Deleting old policies** is the lifecycle-ending step for a policy definition or version, not a simple file deletion. Proper work includes finding dependencies, defining replacement policies, stopping decisions from the old version, handling remaining data/versions, verifying, and auditing. The goal is **preventing old permissions from persisting unintentionally** and never letting missing-policy errors turn into `ALLOW`.

This lesson belongs to the **Authorization lifecycle** chapter of module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. We apply the **subject – action – resource – context** model to govern RBAC/ABAC policy changes, object-level and tenant permissions, server-side enforcement, auditing, and access failure testing.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **deprecating**, **retiring/deactivating**, and **deleting** a policy; distinguish deleting a policy from revoking user grants.
2. Inventory references to an old policy across APIs, PDPs, PEPs, PAPs, PIPs, roles/grants, tenants, caches, tokens, jobs, and exported files.
3. Design a cutover workflow to a new policy, block stale PDPs, and verify **no unintended privilege expansion**.
4. Handle rollbacks, missing policies, multi-service synchronization, audit data, and permission revocation.
5. Practice a TypeScript example and write tests confirming the old policy **no longer makes decisions** after retirement.

## 2. What Does "Deleting a Policy" Actually Mean?

A policy is a set of rules defining **when a subject may or may not perform an action on a resource in a given context**. A policy can exist as code, config files, database rows, engine rule sets, or bundles published by the PAP to PDPs.

| Operation | Meaning | What May Still Exist? |
| --- | --- | --- |
| **Deprecate** – mark for removal | Discourage new references; plan replacement | Old version may still evaluate until cutover |
| **Retire/Deactivate** – end effect | Old policy version no longer makes new decisions | Historical archives, audit references, or artifacts may persist |
| **Delete/Purge** – remove from active store | Remove old policy contents from active config sources per process | Valid logs/audits and archives may be retained separately |
| **Revoke grant** – withdraw granted permission | Remove/disable permissions, role bindings, or grants for subjects | The policy definition may remain active for others |

**Never equate deleting a policy with revoking every permission it ever granted.** A user may hold the same action via **another policy, role, group, or direct grant**. Conversely, deleting an active policy without migrating configurations can leave the application without decisions, causing outages or dangerous error-handling paths.

### 2.1. Distinguishing Three Types of Data

```text
Policy definition  : What conditions permit invoice:approve?
Grant / role       : Is user Lan assigned the approver role in tenant T1?
Runtime decision   : May Lan approve invoice INV-42 right now?
```

To delete a **policy definition**, ensure referencing grants/bindings are explicitly migrated or disabled. To revoke **one user's permissions**, modify the corresponding grant/membership and check other grant paths; you do not necessarily delete a system-wide policy.

### 2.2. Not Every Old Policy Should Be Physically Purged Immediately

Systems often need historical policies for investigations: why was `INV-42` approved at a given time, which policy version applied, and who approved the change? Therefore, **separate the active policy store** from a **tightly access-controlled read-only historical archive**. Historical archives must never automatically reload as active policies.

Retention periods, secret scrubbing, and physical deletion rules depend on organizational retention/legal policies; **never delete audits to hide old decisions**. When mandatory data deletion applies, handle historical audits per the applicable data policy without blindly assuming indefinite retention.

## 3. Where Old Policies May Still Be Used

When starting to remove `v1`, inventory dependencies before making changes. A PAP change **does not automatically ensure** every PEP has stopped using that policy.

| Dependency Point | Example | Risk If Missed |
| --- | --- | --- |
| **PAP / policy registry** | `invoice-approval-v1` still marked active | New PDPs continue loading v1 |
| **PDP service / sidecar** | Old pod retains v1 policy snapshot in memory | Some requests still evaluated under v1 |
| **PEP / route middleware** | Endpoint `/invoices/:id/approve` hardcodes `policyId=v1` | Calls to old route receive old permissions |
| **Role/group/grant** | `manager → invoice-approval-v1` or tenant override | Old permissions survive via grant links |
| **PIP / attribute cache** | Stale membership, invoice status, ACL | New policy is right yet evaluation data is wrong |
| **Decision cache** | `PERMIT` for An to approve invoices cached for 10 minutes | Old Permit keeps getting served post-retirement |
| **Access token/session** | Role or permission claims still unexpired | Rights inferred from stale claims if server trusts blindly |
| **Background job** | Queued job stores `isAllowed=true` or policy v1 | Approves invoice after v1 retired |
| **Data exports/signed URLs** | Export generated under v1, download link still valid | Derived resource remains exposed despite new policy bans |
| **Alternative API paths** | Admin API, GraphQL, batch, download, service-to-service | A path bypasses the new mechanism |

### 3.1. Dependency and Execution Path Diagram

```mermaid
flowchart TD
    A[PAP / policy registry] --> B[Primary PDP]
    A --> C[Local PDP / sidecar]
    D[Grants, roles, tenant memberships] --> B
    D --> C
    E[PIP: owner, state, MFA] --> B
    E --> C
    F[API PEP] --> B
    G[Background worker PEP] --> C
    B --> H[Decision cache]
    C --> H
    H --> I[Execute on data]
    J[Revocation and policy version fence] --> B
    J --> C
    J --> F
    J --> G
```

This diagram is illustrative; real designs may vary. When retiring `v1`, **every Permit-issuing path** (including caches/workers) must respect active policies and versions. If a path cannot verify the current version, it must **fail closed** rather than falling back to the old policy for availability.

## 4. Safe Workflow: Prepare → Migrate → Retire → Delete

### Step 1: Inventory and Scope Deletion

Identify `policyId`, `version` (if separate), owner, applicable tenants, affected actions/resources, binding lists, and referencing PEPs/PDPs. Answer:

- Is this an **old version** of the same policy or an **independent policy** no longer needed?
- Does the policy **permit**, **deny**, or **constrain** actions? Removing a `DENY` rule is sometimes even riskier than removing a `PERMIT` rule.
- Which policy replaces it? If none, where is **deny by default** enforced for the protected actions?
- Do any tenants use **custom overrides** or un-updated workflows/batches?
- Is the old version used by online paths, caches, background jobs, signed URLs, or pending decisions?

### Step 2: Define Target State and Security Invariants

Before deleting, explicitly state expected behavior of the replacement version. For example:

```text
Policy v1: managers in T1 can approve all T1 invoices

Policy v2: managers in T1 can only approve INV in T1 when
           INV.status = pending
           AND INV.createdBy != subject.id
           AND subject.accountActive = true

Actions without valid grants or policies: DENY
```

If `v2` is designed to **narrow permissions**, the security requirement is that no request permitted by `v1`/old caches yet denied by `v2` may execute after cutover. For policies intentionally elevating rights, separate review/approval is mandatory; never treat permission changes as an accidental byproduct of deleting a policy.

### Step 3: Prepare Replacement and Test Before Publishing

Author/update the new policy in PAP, validate schemas/semantics, combining algorithm (e.g., deny-overrides), tenant and object conditions, and required PIP attributes. Test both `ALLOW` and `DENY` cases:

- Right role yet invoice created by the approver themselves must be denied.
- Right role yet different tenant must be denied.
- Paid, canceled, or non-`pending` invoices must be denied.
- PIP timeout or missing `createdBy` must **not issue Permit**.
- A `DENY` rule blocking an action must not silently lose effect when `v1` is removed.

Consider **shadow evaluation**: evaluate `v1` and `v2` in parallel on authorized data in a safe environment, letting **only whichever authoritative `v2`/`v1` is active control execution**. Inspect requests with differing decisions to confirm intended changes. Never send sensitive data or policy copies to uncontrolled test environments.

### Step 4: Migrate References, Grants, and Enforcement Points

Explicitly migrate bindings in PAP/roles/grants, PEP configs, and per-tenant overrides from `v1` to the new policy. Never mass-migrate users from `v1` into a broader permission group just to "avoid errors". For policies with no replacement, detach grants and verify requests are denied as designed.

```text
Before: role manager, tenant T1 -> policy invoice-approval-v1
After : role manager, tenant T1 -> policy invoice-approval-v2

PDP/PEP not yet migrated? -> Must not use v1 Permits after cutover
```

Across multiple components, define a cutover strategy **creating no privilege-opening gap**. For example, publish `v2` ready first, then conditionally flip the authoritative version pointer; consumers must verify the current pointer or deny until updated. A brief period of denying access is more acceptable than reverting to a non-compliant old policy.

### Step 5: Deactivate and Block Old Versions

Mark `v1` **retired** in the authoritative store and update the **policy version fence** or equivalent mechanism so PEPs/PDPs reject decisions tagged `v1`. Invalidate Permit caches, old snapshots/sidecars, authorization sessions, or token mechanisms tied to `v1`. Watch for offline nodes or restarts restoring stale snapshots.

**Do not rely solely on pod rollout ACK counts.** Offline nodes can rejoin or running workers can retain in-memory configs. If system boundaries require immediate revocation, verify valid versions at the decision/enforcement point or trusted gateway and block non-compliant nodes; a simple deployment ACK **does not prove** zero `v1` execution paths remain.

### Step 6: Observe, Verify, Then Purge from Active Store

Confirm no endpoint/job/PDP issues decisions under `v1`, zero active bindings remain to `v1`, caches/TTLs are cleared, and all protected operations remain guarded. Only after technical criteria and change approvals are met should you delete/purge `v1` from the **active policy store** or deployment artifacts. Keep historical trails under separate retention policies.

```mermaid
flowchart TD
    A[Inventory and dependency analysis] --> B[Draft v2, test, and review]
    B --> C[Migrate bindings + PEPs + PDPs]
    C --> D[Cutover authoritative version]
    D --> E[Block v1 decisions, invalidate caches]
    E --> F{All execution paths verified?}
    F -->|No| G[Keep blocking old nodes and investigate]
    G --> F
    F -->|Yes| H[Retire/Purge v1 from active store]
    H --> I[Save audit and monitor post-change]
```

## 5. Invariants to Protect During Deletion

### 5.1. No Valid Policy Means No Permit

`NOT_APPLICABLE` (no matching policy), `INDETERMINATE` (unable to evaluate), timeouts, version mismatches, or missing PIP data are **not ALLOW**. The PEP must block requests to protected resources without a valid `PERMIT`. Never write handlers like:

```ts
// WRONG: missing old policy turns into allow.
const policy = await policyStore.findById("invoice-approval-v1");
if (!policy) return { effect: "ALLOW" };

// WRONG: PDP throws yet handler executes anyway.
try {
  await pdp.authorize(query);
} catch {
  logger.warn("policy not found");
}
await approveInvoice();
```

Proper design runs `approveInvoice()` only after the PEP receives and verifies **a permit decision from a currently effective policy**, all mandatory obligations are met, and write conditions still hold.

### 5.2. Never Accidentally Drop Critical DENY Rules

If `v1` contained a `DENY` rule blocking `restricted` document exports, deleting `v1` without moving that constraint into the replacement policy can make another `document:export` grant overly broad. Deletion requires analyzing **policy combining**: deny-overrides, permit-overrides, first-applicable, or condition combinations. One inactive rule can alter the outcome of many others.

### 5.3. Never "Inherit" Another Tenant's Roles

A `manager` grant in `T1` must never spill into `T2` when migrating configurations from an old policy. `tenantId` must come from trusted resources and memberships, never from client route/body values as proof of permission. Object-level authorization (owner, creator, share relationships) must still be evaluated.

### 5.4. Never Use Stale Decisions for Fresh Data

A `PERMIT` computed at `t1` under `policy=v1`, `resource.status=pending` is stale at `t2` once `v2` activates or invoice status moves to `paid`. For writes, use transactions/conditional updates/record versions to stop **TOCTOU (time-of-check to time-of-use)**. Background jobs must re-evaluate at runtime or carry valid authorization evidence per current policy, never trusting a stale `approved=true` payload flag.

## 6. TypeScript Example: Blocking Deletion When Dependencies Remain and Rejecting Retired Policies

This example illustrates two layers: the **control plane** (policy lifecycle governance) verifies preconditions before marking retired; the **data plane** (PEP) accepts Permits only for the currently active version. Specific APIs/repositories are assumed system interfaces; this is not a standalone policy-deletion tool.

### 6.1. Checking Policy Retirement Preconditions

```ts
type PolicyState = "DRAFT" | "ACTIVE" | "DEPRECATED" | "RETIRED";

type PolicyRecord = Readonly<{
  id: string;
  version: string;
  state: PolicyState;
  successorVersion: string | null;
}>;

type DependencyReport = Readonly<{
  activeRoleBindings: number;
  activeTenantOverrides: number;
  activePepRoutes: number;
  activePdpConsumers: number;
  pendingWorkerJobs: number;
  outstandingPermits: number;
  reportComplete: boolean;
}>;

type CutoverEvidence = Readonly<{
  authoritativeVersion: string;
  activeVersionFenceVerified: boolean;
  allKnownConsumersGated: boolean;
  revocationPropagationVerified: boolean;
  changeApproved: boolean;
}>;

type CheckResult =
  | { ok: true }
  | { ok: false; reasons: string[] };

function mayRetirePolicy(
  oldPolicy: PolicyRecord,
  dependencies: DependencyReport,
  evidence: CutoverEvidence,
): CheckResult {
  const reasons: string[] = [];

  if (oldPolicy.state !== "DEPRECATED") {
    reasons.push("POLICY_NOT_DEPRECATED");
  }
  if (!oldPolicy.successorVersion ||
      evidence.authoritativeVersion !== oldPolicy.successorVersion ||
      evidence.authoritativeVersion === oldPolicy.version) {
    reasons.push("SUCCESSOR_NOT_ACTIVE");
  }
  if (!evidence.changeApproved) reasons.push("CHANGE_NOT_APPROVED");
  if (!evidence.activeVersionFenceVerified ||
      !evidence.allKnownConsumersGated ||
      !evidence.revocationPropagationVerified) {
    reasons.push("OLD_CONSUMERS_NOT_SAFELY_BLOCKED");
  }
  if (!dependencies.reportComplete) reasons.push("DEPENDENCY_SCAN_INCOMPLETE");

  const dependencyCounts = [
    dependencies.activeRoleBindings,
    dependencies.activeTenantOverrides,
    dependencies.activePepRoutes,
    dependencies.activePdpConsumers,
    dependencies.pendingWorkerJobs,
    dependencies.outstandingPermits,
  ];
  if (dependencyCounts.some(n => !Number.isSafeInteger(n) || n < 0)) {
    reasons.push("INVALID_DEPENDENCY_COUNTS");
  } else if (dependencyCounts.some(n => n !== 0)) {
    reasons.push("ACTIVE_DEPENDENCIES_REMAIN");
  }

  return reasons.length > 0 ? { ok: false, reasons } : { ok: true };
}
```

For example, if `activeRoleBindings=1`, retirement cannot proceed safely under this workflow; migrate or disable that binding first. `pendingWorkerJobs=1` must be canceled, updated, or routed through permission re-evaluation — **never delete the policy and let jobs run unchecked**.

**Key limitation:** `DependencyReport` and `CutoverEvidence` must be **collected and verified from trusted control sources**, never arbitrary admin-submitted flags. Even `allKnownConsumersGated=true` cannot guarantee discovering unregistered nodes. Production requires enforcement-point version fencing and conditional/transactional state updates to avoid races while the report is gathered. If an old policy has **no successor** and the intent is eliminating the action entirely, a separate flow must prove callers get denied and enforce matching preconditions; this sample requires a successor to keep the migration scenario focused.

### 6.2. PEP Rejecting Permits from Retired Versions

```ts
type Effect = "PERMIT" | "DENY" | "INDETERMINATE";

type EvaluatedDecision = Readonly<{
  effect: Effect;
  policyId: string;
  policyVersion: string;
  subjectId: string;
  action: string;
  resourceId: string;
}>;

type VerifiedEnforcementContext = Readonly<{
  policyId: string;
  requiredVersion: string; // From authoritative source, never from request.
  subjectId: string;
  action: string;
  resourceId: string;
}>;

function canEnforcePermit(
  decision: EvaluatedDecision | null,
  expected: VerifiedEnforcementContext,
): boolean {
  return decision !== null &&
    decision.effect === "PERMIT" &&
    decision.policyId === expected.policyId &&
    decision.policyVersion === expected.requiredVersion &&
    decision.subjectId === expected.subjectId &&
    decision.action === expected.action &&
    decision.resourceId === expected.resourceId;
}

// Cutover: invoice-approval-v2 is now the authoritative version.
const expected: VerifiedEnforcementContext = {
  policyId: "invoice-approval",
  requiredVersion: "v2",
  subjectId: "usr_lan",
  action: "invoice:approve",
  resourceId: "INV-42",
};

canEnforcePermit({
  effect: "PERMIT", policyId: "invoice-approval", policyVersion: "v1",
  subjectId: "usr_lan", action: "invoice:approve", resourceId: "INV-42",
}, expected);
// false: stale permit must not be used after cutover.
```

This function **illustrates only version/context compatibility checks**; by itself it **does not prove a Permit is valid**. Real PEPs must also authenticate PDP origin, integrity, object/tenant bounds, validity windows, current memberships/ACLs, mandatory obligations, and related constraints. `requiredVersion` must come from an authoritative system, avoiding stale caches or client spoofing. If the active version cannot be retrieved, the PEP must **fail closed** on protected resources.

### 6.3. State Transitions Require Concurrency Control

For policy stores, never use logic like:

```text
1. Read dependency count == 0.
2. Wait a moment.
3. DELETE policy.
```

Between steps 1 and 3, a new binding could be created or a worker could load the old version. **Lock changes by policy epoch**, mark deprecated to reject new references, re-verify under locked records or transactions, then retire/purge consistently. If a distributed system lacks cross-component transactions, use authoritative epoch states, synchronization, and **fail-closed PEPs** on un-updated consumers.

## 7. Versions, Rollouts, Caches, and Tokens: Residual Risks

### 7.1. Multiple PDPs Running Different Versions

During a rolling update, PDP A has `v2` while PDP B still has `v1`. If both issue Permits without version fencing, callers experience inconsistent results behind a load balancer or target the stale instance.

Solution: distribute authoritative policy versions/epochs; PDPs/PEPs verify the authoritative version and **reject old versions past cutover**. Monitor policy distribution and block/drain traffic from non-compliant consumers. A `deployed=true` flag means nothing if runtimes retain stale in-memory snapshots.

### 7.2. Decision Caches and PIP Caches

Decision cache keys should separate subject, action, resource, tenant, policy version, and context attributes affecting outcomes. When deleting a policy, invalidate caches or enforce TTLs and version fences so **stale Permits cannot be reused**. PIP caches for roles, memberships, owners, and resource state must update accordingly.

Never reuse a cached `invoice-approval-v1` Permit while PDP `v2` is unavailable under the excuse "it was recently ALLOW". Whenever revocation status is uncertain, the safe decision is **do not execute**.

### 7.3. Tokens and Login Sessions

An access token or session may remain valid for authentication even after embedded roles/permissions become stale. Valid authentication does not replace enforcement-time authorization checks. If tokens carry permission claims, align token TTL, revocation, supplemental lookups, or policy epochs with required revocation SLAs. Policy changes need not log out every user, yet **old tokens must never resurrect revoked permissions**.

### 7.4. Background Jobs and Derived Resources

Suppose a user submits `invoice:approve` before cutover, yet the worker runs after cutover. The worker must determine whether the request remains valid under `v2`, receives controlled grandfathering, or must be canceled. If grandfathering exceptions exist, they require **explicit policy with scope/duration**, never blindly running every old job. Exports and signed URLs issued under the old policy need matching expiry/revocation strategies; deleting a policy does not delete exported copies.

## 8. Rollback When a New Policy Causes Incidents

Suppose `v2` successfully blocked self-approval yet mistakenly prevented valid managers from approving invoices. Reverting to `v1` just to restore availability can **re-open self-approval that was intentionally closed**.

Instead of blind fallback:

1. Distinguish configuration bugs, PIP attribute errors, and intentional policy shifts.
2. Choose between patching `v2`, releasing `v3`, or rolling back **after a permission-impact review**, approved by the owner.
3. Identify non-negotiable security invariants: tenant isolation, anti-self-approval, object-level checks, critical deny rules.
4. Temporarily deny sensitive operations until proper protection is restored; communicate incidents per service agreements.
5. Verify all PDPs/PEPs use the authorized version with zero lingering cached Permits from retired versions.

**Rollback is an authoritative policy change**, not a backdoor for stale versions. Historical archives support comparisons and controlled recovery, yet must never auto-reactivate as `ACTIVE` when a service restarts.

## 9. Auditing and Evidence of Deleting Old Policies

Retiring/deleting policies is a sensitive administrative operation. Log **who did it, why, which policy changed, what scope, verification evidence, and rollout result**. Example control-plane audit event:

```json
{
  "event": "policy.retired",
  "policyId": "invoice-approval",
  "oldVersion": "v1",
  "authoritativeVersion": "v2",
  "affectedTenants": ["T1"],
  "changeTicket": "SEC-1842",
  "approvedBy": "security-owner",
  "dependencyScan": "PASS",
  "versionFence": "ENFORCED",
  "actorId": "usr_release_admin"
}
```

On the data plane, decision logs should capture `requestId`, subject, action, resource/tenant, `policyId`, version, effect, reason, execution outcome, and error code. Avoid logging tokens, cookies, secret keys, or sensitive document contents; protect logs against tampering and apply appropriate retention.

Operational signals to monitor post-cutover: decisions served by `v1` (**goal: zero executions**), clients/PDPs not yet on new policy, cache hits on old versions, abnormal `INDETERMINATE`/deny rates, unmigrated jobs, and cross-tenant or object-level bypass attempts. Any `v1` decision recorded after cutover demands investigation, **not simply deleting more files**.

## 10. Pre- and Post-Deletion Test Matrix

Combine policy unit tests, API/PEP/PDP/PIP integration tests, deployment tests, and fault injection. Compare behavior **before, during, and after** cutover, including in-flight requests.

| Test Case | Condition | Expected Result Post-Cutover |
| --- | --- | --- |
| Valid manager | Same tenant, different creator, `pending` invoice | **PERMIT** under v2 |
| Self-approval | Manager is `createdBy` | **DENY** |
| Paid invoice | Manager has role yet status is `paid` | **DENY** |
| Cross-tenant | Manager in `T1` requests `T2` invoice | **DENY** |
| Revoked membership | Valid session, membership inactive | **DENY** |
| Missing owner data | PIP does not return `createdBy` | No Permit; error/`INDETERMINATE` |
| `v1` still in cache | Query previously got `PERMIT` under v1 | Do not enforce `v1` permit |
| PDP replica still on v1 | Request routed to stale replica | Block or update, never authorize with v1 |
| Endpoint hardcoding v1 | Unmigrated API binding | Integration test detects, never bypasses |
| Tenant override pointing to v1 | Tenant custom config on old version | Cutover blocked until migrated |
| Job queued pre-cutover | Worker executes after `v2` activates | Re-evaluate under new contract |
| Policy not found | PDP fails to load `v1` or `v2` | **Fail closed**, never allow by default |
| Old DENY rule dropped | Replacement policy omits deny condition | Regression test catches and blocks release |
| Old rollback copy | Service restarts and loads v1 | `v1` never auto-becomes active |
| Race during purge | New binding added after dependency scan | Block binding creation, re-scan, or abort purge |
| Old signed URL/export | Artifact remains post-deletion | Obeys defined validity/expiry/revocation policy |
| New action lacking policy | Undeclared `invoice:bulk-approve` | **DENY** by default |
| `v1` audits | Querying decision events from before cutover | Traceability evidence preserved per retention |

### 10.1. Testing the Invariant Against Using Retired Policies

```text
For every request r executed after cutover:
  if r is a protected operation:
    PEP must use the currently effective policy version
    and all required attributes must be valid;
    otherwise => do not execute.

For every decision d from PDP:
  if d.policyVersion is in RETIRED:
    PEP must never use d to allow execution.
```

Never check HTTP status alone. For denied or errored requests, verify **no invoice was approved, no private data returned, and no sensitive file exported**. A handler that writes to the DB before returning `403` is still an enforcement vulnerability.

### Practice Scenario

A system has policy `access-v1` allowing `editor` to view all documents in a tenant. Policy `access-v2` only permits viewing shared or self-owned documents. At 14:00, `v2` goes live. At 14:05, one API still uses a `v1` Permit cache, a background job still holds `policyVersion=v1`, and a `v1` policy copy sits in the historical archive.

**Questions:** Can the `v1` file be deleted from the active store immediately at 14:05? How should the three places using/holding `v1` be handled? If `v2` errors, should the system automatically fall back to `v1`?

**Answer:** Deletion cannot be considered complete while APIs/jobs can still execute under `v1`. The API must **not use the `v1` Permit cache**, and must be blocked or updated. The job must re-evaluate under current policy or follow an explicitly approved transition delegation; never trust stale flags. The **read-only historical archive** may remain per retention rules, yet must never reload as an active policy. When `v2` errors, **fail closed** on sensitive actions and fix/publish a new version or perform an approved rollback; automatically reverting to `v1` could expose restricted documents.

## 11. Key Takeaways

- **Deleting old policies is the final step of a cycle** — inventory → test/replace → migrate → cutover → block old version → verify → purge — never just deleting a config file.
- **Policy definitions differ from roles/grants and runtime decisions**: deleting a policy does not automatically revoke all permissions or clear cached `PERMIT` results.
- Watch **PEP/PDP/PAP/PIP, tenant overrides, APIs, background jobs, tokens, caches, and signed URLs**; every sensitive execution path must use valid current policies and trusted attributes.
- **Missing, wrong-version, or un-evaluatable policies must fail closed.** Never use cached Permits or last-known-good copies to re-open revoked permissions.
- **Rollbacks** require re-evaluating security boundaries; **audits/history** may be retained under access controls, yet must never silently resurrect retired policies.
- Test both **decision outputs and actual side effects**; catch IDOR/BOLA, wrong tenants, race conditions, dropped `DENY` rules, and consumers still holding old versions.
