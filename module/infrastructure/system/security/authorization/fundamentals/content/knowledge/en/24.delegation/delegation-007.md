# Revoking Delegation: Safely Revoking Delegated Authority

Lan holds invoice-approval permissions in tenant A and temporarily delegates approving invoices in project A1 to Minh while Lan is on leave. Later, Lan revokes the delegation early. If the system only flips `delegation.status` to `REVOKED` while the approval API still trusts old tokens, workers still run queued jobs, or caches still retain `PERMIT` decisions, Minh could keep approving invoices despite the delegation having been revoked.

**Revoking delegation** means **terminating or narrowing the validity of a delegation grant** for the exact scope, principals, actions, resources, and cutoff defined by policy, while ensuring **every enforcement point** stops honoring that grant in line with the revocation commitment. This is not merely a CRUD update on a table row: it involves identity, tenant principals, policy, sessions/tokens, caches, workflows, async tasks, and auditing.

This lesson belongs to the **Delegation** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. It applies the **subject – action – resource – context** model, distinguishing authentication from authorization decisions, combining RBAC/ABAC, object/tenant permissions, server-side enforcement, policy governance, and testing BOLA/BFLA, cross-tenant flaws, confused deputy, and revocation bugs.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **delegator**, **delegatee**, **actor**, **effective principal**, **delegation grant**, **delegated action**, **scope**, **revocation**, and **expiry**.
- Explain how **revoking delegation differs** from disabling an account, revoking a direct role, revoking a token, changing ownership, and reversing committed transactions.
- Design policies for **who may revoke**, full vs. partial revocation, tenant/object/action bounds, and cascading effects across multi-level chains.
- Define state machines, sources of truth, commit/effective cutoffs, and revocation latency commitments.
- Enforce live grant validation at the PEP/PDP, never trusting client-declared `delegated=true` claims or delegator roles.
- Protect revocation with SQL transactions, locks/versions, optimistic concurrency, idempotency, and audit/outbox.
- Handle access tokens, capability links, long-lived sessions, cached `PERMIT`s, queues, export jobs, and workers post-revocation.
- Design tests verifying **zero unauthorized side effects or data disclosure** past the revocation boundary per contract.

## 2. Running Scenario

Assume:

```text
Tenant: tenant-A
Project: project-A1

Delegator: Lan (principal tp-A-17, invoice approver)
Delegatee: Minh (principal tp-A-24)

Delegation D-101:
  action: invoice:approve
  scope: project-A1
  maxAmount: 50,000,000 VND
  validFrom: 2026-11-01T00:00:00Z
  validUntil: 2026-12-31T00:00:00Z
  status: ACTIVE

Resource: invoice-A-42
  tenant: tenant-A
  project: project-A1
  amount: 23,000,000 VND
  state: SUBMITTED
```

At `t1`, Minh can receive Permit for `invoice:approve` via D-101 if **all** other conditions hold: valid issuer/actor, grant matches tenant/action/scope, delegator is allowed to delegate that action, Minh is eligible to use delegation, SoD rules are not violated, and the invoice is in an approvable state.

At `t2`, Lan revokes D-101. From the published effective cutoff onward, new requests from Minh **must not rely on D-101 to obtain Permit**. However, Minh may still hold **another independent permission**: for example, a direct `invoice_approver` role in A. Revoking D-101 **does not automatically ban Minh from approving all invoices**; the final decision must evaluate all remaining valid authority sources.

## 3. Vocabulary and Trust Boundaries

| Term | Meaning | Security Note |
| --- | --- | --- |
| **Delegator** | Principal delegating a slice of authority to another | Cannot delegate beyond grantable authority |
| **Delegatee** | Principal receiving authority under the grant | Distinct from actor if impersonation/workload is involved |
| **Actor** | Identity actually calling the API / initiating operation | Derived from trusted authentication |
| **Effective subject** | Subject evaluated after delegation | May encompass actor and delegation chain |
| **Delegation grant** | Grant record with scope, duration, conditions | Has ID/version/status from source of truth |
| **Action** | Business operation to perform | `invoice:approve`, `document:export` |
| **Scope** | Permitted tenant, project, object, resource type, or attributes | Must be a valid sub-scope |
| **Constraint** | Additional restrictions | Amount, MFA, SoD, classification, risk |
| **Revoker** | Actor requesting revocation | May be delegator/admin/security operator |
| **Revocation** | Change rendering the grant unusable | Needs post-commit enforcement and invalidation |
| **Delegation chain** | D1 → D2 → D3 (re-delegation) | Requires descendant handling and no-amplification |
| **Authorization decision** | PDP output for subject/action/resource/context | An ACTIVE grant does not automatically mean `PERMIT` |

### Illustrative Authority Structure

```text
Authenticated actor: Minh
Tenant principal: tp-A-24
Requested action: invoice:approve
Requested object: invoice-A-42
Delegation evidence: D-101 (Lan → Minh)
Context: MFA, risk, policy version, current time

Final Permit requires:
  valid actor/session;
  D-101 exists and is effective;
  issuer/delegator still authorized per contract;
  tenant, action, object, amount within D-101 scope;
  SoD, classification, workflow, explicit deny, obligations satisfied.
```

**Authentication** answers "who is calling?" **Delegation** explains "why can the actor perform an action on behalf of / using authority from another party?" **Authorization** evaluates permission **on the exact object** at execution time. Never collapse all three questions into `if (delegated) allow`.

## 4. What Revoking Delegation Is Not

| Operation | Actual Effect | How It Differs from Revoking Delegation |
| --- | --- | --- |
| Revoke delegation D-101 | D-101 ceases to be a valid authorization path | Direct permissions or other grants may remain |
| Natural expiration | Grant passes `validUntil` | Requires no manual revocation request |
| Revoke Lan's role | Changes delegator's entitlements | Effect on delegation depends on revalidation policy |
| Revoke Minh's direct role | Reduces Minh's role-based rights | Does not automatically invalidate D-101 if grant is separate authority |
| Disable Minh's account | No valid actor/session remains | Blocks more broadly than D-101 alone |
| Revoke OAuth access token | Specific credential/token rejected per supported mechanism | Grant record may persist and a new token could be issued |
| Purge `PERMIT` cache | Forces decision re-evaluation | Does not alter source of truth if grant remains active |
| Change invoice/document owner | Changes resource relationship | Does not auto-cancel every delegation unless policy states |
| Reverse committed approval | A compensating business workflow | **History cannot be erased solely via revocation** |

**Principle:** administrative operations must specify **the target being revoked** (grant ID, scope, principal, action, lineage) and which effective permissions are actually impacted. Never claim "the user lost all access" if the user still has an independent `Allow` path.

## 5. Who Is Allowed to Revoke?

Define a separate action, such as `delegation:revoke` or `permission:revoke_delegation`. Never assume anyone allowed to read a grant is allowed to cancel it.

| Principal | May Be Allowed to Revoke? | Suggested Conditions |
| --- | --- | --- |
| **Delegator** | Usually yes | Grant issued by themselves, exact tenant, within grantable scope |
| **Delegatee** | May be allowed to decline/relinquish grant | `delegation:decline`/`relinquish` has its own contract |
| **Scoped tenant admin** | Yes if granted | Exact tenant/project, defined revoke permission |
| **Security operator** | May hold emergency revoke right | Approval/step-up, audit, scope |
| **Resource owner** | Not by default | Only if policy permits managing sharing/grants |
| **Service principal** | For specific lifecycle jobs | Valid workload identity and scope |
| **Unrelated user** | No | Prevent guessing IDs to shut off others' access |

**Revocation is itself a sensitive operation:** it disrupts workflows and could cause denial of service or hide activity. The PEP must protect the revoke action by tenant, grant, actor, and policy.

### Never Trust `revokedBy` in the Request Body

```http
POST /api/tenants/tenant-A/delegations/D-101/revoke
Authorization: Bearer <token-of-actor>
Content-Type: application/json

{"revokedBy":"tenant_admin","reason":"Business need"}
```

`revokedBy` does not prove the caller is a tenant admin. The server uses the actor from the verified credential, loads the delegation by tenant + ID, checks `delegation:revoke`, and only then records the event. `reason` may be user-supplied metadata, yet must be validated/bounded and must never elevate privileges.

## 6. Full Revocation vs. Partial Revocation

### Full Revocation

Revoking all authority belonging to a grant:

```text
D-101: invoice:approve, project-A1, maxAmount=50M
-> status=REVOKED
-> no action can receive Permit based on D-101.
```

### Partial Revocation or Scope Narrowing

The business may wish to narrow D-101:

```text
Before:
  action=[invoice:read, invoice:approve]
  project=A1
  maxAmount=50M

After:
  action=[invoice:read]
  project=A1
  maxAmount=10M
```

Never treat "partial revocation" as editing a broad grant in place and hoping caches figure it out. Model it cleanly:

1. **Versioned update:** increment `grant.version`, persist the narrower state/scope, and invalidate stale decisions.
2. **Revoke and replace:** revoke the old grant; issue a new grant with a distinct ID/version and narrower scope once authorized.

The second option cleanly separates evidence and blocks old tokens pointing to the old grant, though it requires handling chain links, audits, and idempotency. Either way, **never let an older version granting broader permissions continue to be used** after the effective cutoff.

### Scope Narrowing Must Never Expand Authority

A "modify delegation" request must never sneak in changing `project=A1` to `project=A1,A2` or `maxAmount=10M` to `100M`. That is **privilege expansion**, requiring dedicated issuance actions/policies rather than passing through a simple revoke API.

## 7. Delegation Lifecycle and State Machine

A grant may use states:

```mermaid
flowchart LR
  C["CREATED"] --> P["PENDING_ACCEPTANCE"]
  P --> A["ACTIVE"]
  P --> X["CANCELLED / DECLINED"]
  A --> R["REVOKED"]
  A --> E["EXPIRED"]
  A --> S["SUSPENDED"]
  S --> A
  S --> R
```

This is an **illustrative state machine**, not a mandatory standard. `EXPIRED` can be **a derived state from time** rather than updated by a background job; `SUSPENDED` may be used only when the business supports temporary suspension and resumption.

### Crucial Rules

- `ACTIVE` is only **one condition**; still verify `validFrom <= now < validUntil`, memberships, tenant, action/scope, and policy.
- `REVOKED` is a terminal state per contract; **never reactivate the same ID/version** merely via `REVOKED → ACTIVE` if that could revive stale tokens/grants. Re-granting should normally issue a new grant.
- `PENDING_ACCEPTANCE` does not implicitly authorize the delegatee.
- An expired grant must not be silently "refreshed" by an already-issued token without proper reauthorization.
- Repeated revoke requests may return an idempotent outcome, yet must still **verify caller authorization** and protect metadata before responding.

### Time-Aware State Evaluation

```text
EligibleDelegation(grant, now) =
  grant.status == ACTIVE
  AND grant.validFrom <= now
  AND (grant.validUntil IS NULL OR now < grant.validUntil)
  AND grant.scope/action constraints valid
  AND grant.tenant/principal bindings valid
  AND required chain/policy conditions hold
```

Evaluation clocks must come from a trusted source, never from a client-supplied `now`. When multiple services run across regions, account for clock skew and `effectiveAt` semantics.

## 8. What Does "Revocation Has Taken Effect" Mean?

Consider the timeline:

```text
t0: D-101 ACTIVE, Minh can use the grant.
t1: Lan sends revoke request.
t2: Database commits REVOKED state.
t3: Invalidation event reaches caches/workers.
t4: PDP replicas/edge nodes receive the new version.
```

If a system claims "revocation takes effect immediately," it must define **from which milestone**, across **which execution paths**, and under **which consistency bounds**. Returning HTTP `200` at t2 **does not guarantee** that all PDP replicas, CDNs, or self-contained JWTs have stopped honoring the grant at t2.

### Two Common Commitment Levels

| Model | Illustrative Contract | What Must Be Guaranteed |
| --- | --- | --- |
| **Strong/strict revocation** | No new decisions rely on the grant after the chosen commit point | Online check against a sufficiently consistent source / version fence; check at use time |
| **Bounded revocation delay** | Execution paths stop honoring the grant no later than a published bound | TTL, propagation monitoring, fail closed if freshness unmet |

For sensitive transactions (approving funds, publishing policies, granting roles), require checking the grant **near commit time** without stale cached Allows. For lower-sensitivity operations, short TTLs with measured latency may be a business choice; **never describe an eventually consistent model as instant revocation**.

### In-Flight Requests

A request may receive Permit **before** revocation yet commit **after**:

```text
t1: Minh Check(D-101) -> PERMIT.
t2: Lan revokes D-101 successfully.
t3: Minh commits invoice approval based on t1 PERMIT.
```

If the contract requires "no approvals after revoke commit," synchronize authority usage with revocation using **locks, revisions, revalidation, or transactional fencing**. Checking only at the start of the request will not satisfy this.

If policy permits requests authenticated **before the effective cutoff** to complete, document that exception explicitly with bounds rather than implicitly letting all queued jobs continue.

## 9. Affected Tenants and Objects

A delegation in tenant A must never be checked against permissions/revocation authority from tenant B:

```text
Delegator: tp-A-17 (Lan)
Delegatee: tp-A-24 (Minh)
Grant: D-101 in tenant-A
Resource: invoice-A-42
```

When revoking, the server:

1. Authenticates the actor.
2. Resolves the **revoker's tenant principal** in the requested tenant.
3. Loads the grant by **`(tenant_id, delegation_id)`**, not ID alone.
4. Identifies delegator/delegatee and which tenant the scope belongs to.
5. Verifies `delegation:revoke` on that exact grant, not merely a general role.
6. Writes state and audit in the exact tenant; never touches a colliding grant ID in another tenant.

### Cross-Tenant Delegation

If a product supports delegating to external guests, it needs an explicit model for **external principals, resource-owning tenant, and concrete grant**. Never drop tenant checks to "let any outsider revoke." Guest/recipient-org authority and resource-owner authority must be managed independently; audits must capture actor, source tenant, target tenant/resource, and approved scope.

## 10. Multi-Level Delegation: Revoking a Parent Grant

Suppose policy permits re-delegation:

```text
Lan ->(D-101, approve project A1)-> Minh
Minh ->(D-202, subset invoices amount <= 10M)-> Hoa
Hoa ->(D-303, subset invoice-A-42)-> An
```

When Lan revokes D-101, Hoa and An **cannot continue using permissions derived solely from D-101**, even though D-202 and D-303 still read `ACTIVE`. Two common models:

- **Derived validity:** a child grant is valid only while **every ancestor grant** remains valid, within scope and duration. Revoking a parent immediately invalidates child paths when evaluated against the current graph.
- **Cascading revoke:** updates affected child grants to `REVOKED`/`INVALIDATED` with events/audits; still check ancestors to guard against propagation lag.

**Never emit a "revoke descendants" event and let child grants keep Allowing until a background worker runs** if the contract demands immediate revocation.

### No-Amplification Principle

```text
Actions(child) ⊆ Actions(parent)
Objects(child) ⊆ Objects(parent)
AmountLimit(child) <= AmountLimit(parent)
ValidUntil(child) <= ValidUntil(parent)
Tenant(child) == Tenant(parent) (except approved external model)
```

A child grant can add further restrictions; the expressions above show **subsetting** intuition, while general ABAC predicate scopes require proper logical implication checks rather than string ID comparisons.

### Do Not Confuse Independent Authority Paths

Hoa may hold D-202 **via Lan → Minh** while also holding a direct `invoice_approver` role. Revoking D-101 must invalidate the D-202 path, **without automatically revoking Hoa's direct role**. When the PDP evaluates, distinguish the provenance of each Allow; if the business wants to **block all of Hoa's permissions**, that is a separate restriction action rather than relying on canceling one delegation lineage.

## 11. Revoking a Single Edge in a Chain

If Minh revokes D-202:

```text
Lan --D-101--> Minh       (remains valid)
Minh --D-202--> Hoa       (revoked)
Hoa --D-303--> An         (invalidated because ancestor revoked)
```

Lan retains source authority and Minh can still use D-101. Canceling D-202 does not cancel D-101 unless policy specifies a broader trigger.

### Who May Revoke Downstream Grants?

In a chain, the direct issuer of D-202 may be allowed to revoke D-202. Root delegator Lan or a tenant security admin may hold authority to revoke **all descendants** per policy. However, an arbitrary actor in the chain does not automatically hold authority to revoke **ancestors** or sibling grants. Every action must check grant ID, actor, tenant, and grantable/revocable relations.

### Forbidding Cycles in Chains

A cycle `A→B→A` or cyclic parent pointer can cause unbounded recursion, corrupt provenance, and forge grants. Require:

- Validating parent exists, same tenant/compatible scope.
- Depth bounds and cycle checks at grant creation.
- Traversing with a visited set / depth budget; whenever valid ancestors cannot be proven, **never Permit**.
- Never accepting client-supplied parent references without verification.

## 12. When the Delegator Loses Source Authority

Lan delegates `invoice:approve` to Minh while Lan holds the approver role. Later an admin revokes Lan's role. What happens to D-101?

**There is no universal default across all systems**: explicitly define the nature of delegation:

| Policy | Behavior When Lan Loses Source Authority | Notes |
| --- | --- | --- |
| **Continuous authority** | D-101 becomes unusable once Lan lacks grantable authority | Requires rechecking delegator entitlement or dependency version |
| **Grant remains until expiry/revoke** | D-101 may remain effective per approved rules | Appropriate only when grants are legally separated authority with explicit guards |
| **Authority with independent approval** | D-101 was separately approved by security/admin | Validity depends on approval/authority source, not solely Lan's role |

Under the "delegated authority cannot outlive delegator's current authority" model, **continuous authority** is the conservative choice; role revocation must affect chains within the freshness SLA. If choosing another model, prove business semantics and ensure grants cannot become unintended backdoors retaining revoked privileges.

### Disabled Delegator or Delegatee

- Delegatee suspended/revoked: actor cannot use delegations even if grants read `ACTIVE`.
- Delegator suspended/revoked: grant validity depends on **continuous authority / approval policy**.
- Tenant suspended: normal actions must be blocked by tenant policy; grants never bypass it.
- Resource changes tenant, project, owner, state: grant must be **re-checked for scope** against trusted source data.

## 13. Revoke Does Not Undo Completed Actions

If Minh validly approved invoice-A-42 at `t1`, and Lan revokes D-101 at `t2`:

```text
t1: APPROVED invoice-A-42 (decision valid at execution)
t2: D-101 REVOKED
```

**Revoking a delegation does not erase an approval committed at t1**. If the business needs to retract an approval, reverse a transaction, or reconcile, that is a **separate action/workflow** (e.g., `invoice:reopen`, `payment:cancel`, compensation) with its own permissions, state checks, and audits.

Conversely, if the approval committed **after** the contract's revocation cutoff due to a stale cached Permit, that is a violation requiring incident response; never rationalize it by saying "delegation was active when the request started" if the contract requires commit-time checking.

## 14. Flows Needing Revalidation After Revocation

| Flow | Why Easily Missed? | Protective Control |
| --- | --- | --- |
| **REST/GraphQL/gRPC** | Handler mapped action yet cached grant is stale | Check grant at PEP/PDP with appropriate freshness |
| **WebSocket** | Permission checked only at connection open | Re-evaluate commands after revocation |
| **Long-running HTTP request** | Permit occurred before revoke, commit after | Recheck/version fence per contract |
| **Queue/worker** | Job sits waiting with old initiator/grant | Re-check at execution time |
| **Scheduled export** | File contains out-of-scope data post-revoke | Recheck object/field scope and artifact download rights |
| **Signed URLs** | Already-issued URL works until TTL | Proxy/short TTL/appropriate invalidation |
| **Search/RAG** | Index/cached authorized IDs unupdated | Keep out-of-scope chunks out of prompts/responses |
| **Analytics/reporting** | Aggregates/counts may leak data | Compute over currently authorized set |
| **Shared cache/CDN** | Response cached tenant-wide | Principal/tenant/grant-version key, no public cache |
| **Privileged service** | Worker uses system credential for user | Authenticate executor and recheck initiator delegation |

**Audit every permission consumption point**, not just `POST /delegations/:id/revoke`. A single gateway check does not guarantee internal services know a grant was just revoked.

## 15. PEP/PDP Post-Revocation: Without Valid Permit, Never Execute

```mermaid
flowchart TD
    A["Actor uses delegated action"] --> B["Authentication + trusted tenant principal"]
    B --> C["Load resource/action from trusted source"]
    C --> D["Resolve delegation ID, grant chain, and versions"]
    D --> E{"Grant/ancestors ACTIVE, valid time/scope?"}
    E -- "No" --> X["Do not rely on delegation; evaluate independent path if any"]
    E -- "Unverifiable" --> Y["Fail closed / authorization unavailable"]
    E -- "Yes" --> F["PDP: RBAC/ABAC/ACL/SoD/tenant/object context"]
    F --> G{"PERMIT and obligations met?"}
    G -- "No" --> Z["DENY; zero side effects"]
    G -- "Yes" --> H["Conditional check at usage point"]
    H --> I{"Version/scope still valid?"}
    I -- "No" --> Z
    I -- "Yes" --> J["Execute + audit"]
```

**Distinguish "cannot use D-101" from "actor holds zero permissions."** If the system combines multiple authorization sources, the PDP may still consider a valid **independent** permission. However, failure to verify **mandatory** conditions must never turn into Permit. If policy uses **explicit deny**, that can override independent permissions per defined precedence.

### Grant and Resource Must Share Scope

An `ACTIVE` grant solely for `invoice:read` cannot be used for `invoice:approve`. A grant issued for project A1 must not apply to an invoice in A2; a tenant A grant cannot be used in B. If an invoice moves projects, check the **current resource** in the DB rather than trusting a client-supplied `projectId`.

## 16. SQL Data Model: Revocable Grants

An illustrative PostgreSQL schema (delegator/delegatee are tenant principals, grant has one primary action/scope):

```sql
CREATE TABLE tenant_principals (
    tenant_id UUID NOT NULL,
    principal_id UUID NOT NULL,
    account_id UUID NOT NULL,
    status TEXT NOT NULL CHECK (
      status IN ('ACTIVE', 'SUSPENDED', 'REVOKED')
    ),
    entitlement_version BIGINT NOT NULL DEFAULT 1,
    PRIMARY KEY (tenant_id, principal_id)
);

CREATE TABLE delegations (
    tenant_id UUID NOT NULL,
    id UUID NOT NULL,
    parent_id UUID,
    delegator_principal_id UUID NOT NULL,
    delegatee_principal_id UUID NOT NULL,
    action_code TEXT NOT NULL,
    scope_project_id UUID NOT NULL,
    max_amount_minor_units BIGINT,
    valid_from TIMESTAMPTZ NOT NULL,
    valid_until TIMESTAMPTZ NOT NULL,
    status TEXT NOT NULL CHECK (
      status IN ('PENDING', 'ACTIVE', 'SUSPENDED', 'REVOKED')
    ),
    version BIGINT NOT NULL DEFAULT 1,
    revoked_at TIMESTAMPTZ,
    revoked_by_principal_id UUID,
    revocation_reason TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (tenant_id, id),
    FOREIGN KEY (tenant_id, parent_id)
      REFERENCES delegations (tenant_id, id),
    FOREIGN KEY (tenant_id, delegator_principal_id)
      REFERENCES tenant_principals (tenant_id, principal_id),
    FOREIGN KEY (tenant_id, delegatee_principal_id)
      REFERENCES tenant_principals (tenant_id, principal_id),
    FOREIGN KEY (tenant_id, revoked_by_principal_id)
      REFERENCES tenant_principals (tenant_id, principal_id),
    CHECK (valid_until > valid_from),
    CHECK (max_amount_minor_units IS NULL OR max_amount_minor_units >= 0)
);

CREATE TABLE delegation_events (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    delegation_id UUID NOT NULL,
    event_type TEXT NOT NULL,
    actor_principal_id UUID NOT NULL,
    old_version BIGINT NOT NULL,
    new_version BIGINT NOT NULL,
    reason_code TEXT NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (tenant_id, delegation_id)
      REFERENCES delegations (tenant_id, id)
);

CREATE INDEX delegations_delegatee_active_idx
  ON delegations (tenant_id, delegatee_principal_id, action_code, status);

CREATE INDEX delegations_parent_idx
  ON delegations (tenant_id, parent_id);
```

**Educational schema limitations:**

- It does not define `tenants`, `projects`, permission catalogs, external principals, approvals, multi-action grants, exclusions, or distributed sources of truth. `scope_project_id` needs a composite FK or validation against projects in the same tenant in production.
- FKs guarantee a principal record exists, **not that it is ACTIVE**, holds grantable roles, or is eligible as a delegatee.
- `parent_id` enforces same-tenant, yet **does not prevent cycles** or prove child scope is a subset of parent.
- `status=REVOKED` is not yet forced by the database to pair with `revoked_at`. Add a CHECK or state-transition service to maintain the invariant.
- Define policies for history retention, personal data erasure, event retention, immutable audits, and duplicate events.
- For bulk scope revocations across millions of grants, use a **revocation epoch/version** per tenant/principal/scope rather than updating every row; define semantics and test thoroughly.

### Do Not Physically Delete Grants Immediately Upon Revocation

`DELETE FROM delegations` can destroy provenance, hinder investigating Permits issued before revocation, and break chains/history. Many systems prefer **`REVOKED` tombstones + versioning + audits**, purging data per retention policies. If laws require deleting personal data, still design audits with appropriate identifiers/pseudonymization rather than retaining raw PII indefinitely.

## 17. Transaction to Revoke a Grant

Conditional SQL update pattern:

```sql
UPDATE delegations AS d
SET status = 'REVOKED',
    revoked_at = CURRENT_TIMESTAMP,
    revoked_by_principal_id = :verified_revoker_principal_id,
    revocation_reason = :validated_reason,
    version = d.version + 1
WHERE d.tenant_id = :effective_tenant_id
  AND d.id = :delegation_id
  AND d.status IN ('ACTIVE', 'SUSPENDED', 'PENDING')
  AND d.version = :expected_version
RETURNING d.id, d.status, d.version, d.revoked_at;
```

**Do not use the UPDATE above as standalone authorization.** Beforehand and at commit time, verify:

1. Actor is authenticated and tenant membership is active.
2. Actor holds `delegation:revoke` and a revocable relationship to **exact D-101**.
3. Grant exists, matches tenant, and policy allows revoking from its current state.
4. Grant ID, actor, scope, reason, and expected version come from trusted/validated sources.
5. If revoker's authority changes concurrently, lock/revalidate or apply an appropriate consistency contract.
6. Write audit/outbox events in the same transaction as the state change if mandatory.

An orchestration flow:

```text
BEGIN
  authenticate actor, resolve tenant principal
  SELECT delegation D-101 FOR UPDATE
  validate canRevoke(actor, D-101) against authoritative state
  guarded UPDATE D-101 from expected version
  INSERT delegation_events (old/new version, actor, reason)
  INSERT outbox ("delegation.revoked", tenant, id, version)
COMMIT
return authoritative result
```

This is a **logical diagram**, not complete SQL. If the PDP lives outside the DB, you cannot hold a DB transaction open across long network calls; pre-evaluate and then **revalidate critical conditions at commit** via versions/locks or a designed protocol. If revocation commits yet invalidation event publishing fails, use outbox/retry/reconciliation; never hinge strict revocation correctness on **best-effort** events.

### Duplicate Revoke Requests for an Already-Revoked Grant

Depending on the API, you may return the same `REVOKED` state (idempotent) without bumping version again, or return `409`/`410` per contract. **Before disclosing whether a grant exists or its status**, still verify the actor is authorized to inspect/act in the tenant. Never use idempotency as an excuse to skip authentication or leak out-of-scope grants.

## 18. SQL for Checking Chains and Invalidation

A simple parent-child graph can store `parent_id`. To discover descendants needing handling after revocation:

```sql
WITH RECURSIVE descendants AS (
  SELECT
    d.tenant_id, d.id, d.parent_id,
    0 AS depth,
    ARRAY[d.id] AS path
  FROM delegations d
  WHERE d.tenant_id = :tenant_id
    AND d.id = :revoked_grant_id

  UNION ALL

  SELECT
    child.tenant_id, child.id, child.parent_id,
    parent.depth + 1,
    parent.path || child.id
  FROM descendants parent
  JOIN delegations child
    ON child.tenant_id = parent.tenant_id
   AND child.parent_id = parent.id
  WHERE parent.depth < :max_depth
    AND NOT (child.id = ANY(parent.path))
)
SELECT tenant_id, id, parent_id, depth
FROM descendants
ORDER BY depth, id;
```

**This query only finds descendant edges**; it does not prove all descendant authority should vanish, handle independent grants, or perform updates. If the graph exceeds depth or hits a cycle leaving incomplete results, **never treat child grants as valid merely because traversal missed them**. Validate chains at creation, bound traversal, enforce ancestor checks, or use a trusted revocation epoch.

### Checking Ancestors When Using a Grant

```text
CanUseGrant(D-303, now):
  D-303 ACTIVE/valid
  AND D-202 ACTIVE/valid
  AND D-101 ACTIVE/valid
  AND every child scope is a valid subset of its parent
  AND tenant, actor, role, action, resource/context policies satisfied
```

**Key difference:** a background task updating descendant `status` aids administration/performance, whereas the actual security path must verify parent validity before returning Permit. If ancestor lookup times out or exceeds budget, treat evidence as insufficient rather than returning `ALLOW`.

## 19. TypeScript: Revocation Endpoint

Typed example using illustrative interfaces:

```ts
type RevocationInput = {
  expectedVersion: number;
  reason: string;
};

async function revokeDelegation(req: Request, res: Response) {
  const actor = await authentication.requireVerifiedActor(req);
  const tenantId = parseTenantId(req.params.tenantId);
  const delegationId = parseDelegationId(req.params.delegationId);
  const input: RevocationInput = validateRevocationInput(req.body);

  const revoker = await tenantPrincipals.findActiveForActor({
    tenantId, actorId: actor.id
  });
  if (!revoker) throw new ForbiddenError();

  // Never look up grants by ID alone; record must match tenant.
  const grant = await delegations.findOne({
    tenantId, delegationId
  });
  if (!grant) throw new NotFoundError();

  let rawDecision: unknown;
  try {
    rawDecision = await pdp.evaluate({
      subject: {
        actorId: actor.id,
        tenantId,
        tenantPrincipalId: revoker.id
      },
      action: "delegation:revoke",
      resource: {
        type: "delegation",
        id: grant.id,
        tenantId: grant.tenantId,
        delegatorPrincipalId: grant.delegatorPrincipalId,
        delegateePrincipalId: grant.delegateePrincipalId,
        actionCode: grant.actionCode,
        scopeProjectId: grant.scopeProjectId,
        status: grant.status,
        version: grant.version
      },
      context: { requestId: req.id }
    });
  } catch (error) {
    await audit.recordAuthorizationDependencyFailure({
      requestId: req.id, tenantId, delegationId
    });
    throw new ServiceUnavailableError();
  }

  const decision = parseValidatedDecision(rawDecision);
  if (decision.effect !== "PERMIT") {
    throw new ForbiddenError();
  }
  const obligations =
    obligationEnforcer.validate(decision.obligations);
  await obligationEnforcer.ensurePrerequisites(obligations);

  const changed = await delegationService.revokeIfAuthorized({
    tenantId,
    delegationId,
    revokerPrincipalId: revoker.id,
    actorId: actor.id,
    expectedVersion: input.expectedVersion,
    reason: input.reason,
    obligations,
    requestId: req.id
  });
  if (!changed) throw new ConflictError();

  return res.status(200).json({
    delegationId: changed.id,
    status: changed.status,
    version: changed.version,
    revokedAt: changed.revokedAt
  });
}
```

**Code illustrates trust boundaries, not a drop-in production API.** `delegationService.revokeIfAuthorized` must recheck revoker permission/grant status/version within the consistency boundary at commit, write mandatory audit/outbox, guard repeated requests, and never return success before the change takes effect per contract. If obligations include audit, step-up MFA, or approval, never check "obligations list present" and skip executing them.

### Behavior When Grant Does Not Exist / Unauthorized

You may choose consistent `403` or `404` to curb enumeration; error bodies must not reveal delegator/delegatee/action/scope to callers lacking `delegation:inspect`. Internal audits may log access-controlled reason codes.

## 20. TypeScript: Checking the Grant on the Usage Path

The revoke path is only **half the solution**. The `invoice:approve` endpoint must verify D-101 **at usage time** and prevent TOCTOU.

```ts
async function approveInvoiceUsingDelegation(
  req: Request,
  res: Response
) {
  const actor = await authentication.requireVerifiedActor(req);
  const tenantId = parseTenantId(req.params.tenantId);
  const invoiceId = parseInvoiceId(req.params.invoiceId);

  const principal = await tenantPrincipals.findActiveForActor({
    actorId: actor.id, tenantId
  });
  if (!principal) throw new ForbiddenError();

  const invoice = await invoices.findOne({ tenantId, invoiceId });
  if (!invoice) throw new NotFoundError();

  const delegationId = parseDelegationId(req.body.delegationId);
  const proof = await delegationVerifier.checkCurrentChain({
    tenantId,
    delegationId,
    delegateePrincipalId: principal.id,
    requestedAction: "invoice:approve",
    resource: {
      type: "invoice",
      id: invoice.id,
      tenantId: invoice.tenantId,
      projectId: invoice.projectId,
      amountMinorUnits: invoice.amountMinorUnits,
      state: invoice.state,
      version: invoice.version
    }
  });

  if (proof.kind === "UNAVAILABLE") {
    throw new ServiceUnavailableError();
  }
  if (proof.kind !== "VALID") throw new ForbiddenError();

  const decision = parseValidatedDecision(await pdp.evaluate({
    subject: {
      actorId: actor.id,
      tenantPrincipalId: principal.id,
      tenantId,
      delegatedAuthority: proof.verifiedGrantContext
    },
    action: "invoice:approve",
    resource: invoice,
    context: { requestId: req.id }
  }));
  if (decision.effect !== "PERMIT") throw new ForbiddenError();

  const approved = await invoiceWorkflow.approveWithLiveGrantFence({
    tenantId,
    invoiceId,
    initiatorPrincipalId: principal.id,
    delegationId: proof.grantId,
    expectedGrantVersion: proof.grantVersion,
    expectedChainRevision: proof.chainRevision,
    expectedInvoiceVersion: invoice.version,
    requiredObligations: decision.obligations,
    requestId: req.id
  });
  if (!approved) throw new ConflictError();

  return res.status(200).json({
    invoiceId: approved.id,
    state: approved.state
  });
}
```

**Interfaces and `proof` are conceptual models.** `checkCurrentChain` must validate all ancestors, action, scope, duration, status, and actor binding from trusted sources. `approveWithLiveGrantFence` **must** genuinely verify the grant remains unrevoked when side effects commit; merely passing `expectedGrantVersion` as an argument is **insufficient** for security.

If grants and invoices reside in **two separate services**, atomicity cannot be achieved by two plain HTTP calls. Use authority/version fencing with consistency semantics, a transaction coordinator, or a workflow rejecting stale decisions. Specifically, never invoke `approve()` after observing a proof version mismatch.

## 21. SQL Guarding Against Revoke–Use Races in the Same Database

When grants and invoices share PostgreSQL, coordinate a consistent locking protocol:

```text
Revoke transaction:
  lock D-101 FOR UPDATE
  verify revoker
  update D-101 to REVOKED
  write audit/outbox
  commit

Approve transaction:
  lock/read D-101 with a conflicting lock until approval commits
  verify D-101 ACTIVE, valid, correct scope and chain
  lock/read invoice-A-42 state/version and SoD
  verify principal and policy at agreed consistency point
  update invoice + record approval/audit
  commit
```

If approve holds a lock on the grant until commit, a revoke needing a conflicting lock will wait. When approve begins **after** revoke commits, serialization follows the protocol. Once revoke commits first, approve cannot read the old grant to obtain Permit. **Define a clear lock ordering across grants, ancestor grants, invoices, and memberships** to reduce deadlocks; this example alone does not cover roles/ABAC residing in external stores.

### A Guard Query Alone Is Insufficient

```sql
SELECT d.version, d.status, d.valid_until
FROM delegations AS d
WHERE d.tenant_id = :tenant_id
  AND d.id = :grant_id
  AND d.delegatee_principal_id = :principal_id
  AND d.status = 'ACTIVE'
  AND CURRENT_TIMESTAMP < d.valid_until
FOR SHARE;
```

`FOR SHARE` is a row lock that conflicts with updating grant state, **if held within the same transaction**. Never check the grant, release the transaction, and update the invoice in a separate transaction. For chains, verify and guard ancestors as well as resource/permission context per actual semantics. In PostgreSQL, `CURRENT_TIMESTAMP` reflects transaction start time; in very long transactions with strict expiry, use an appropriate clock (`clock_timestamp()` or explicit expiry rules) rather than assuming transaction start equals commit time.

### Locks Do Not Replace Authorization

A revoke transaction holding a valid lock must still check that the actor has revoke permission. An approve transaction holding a grant lock must still check `invoice:approve`, state, amount, tenant, SoD, and all ABAC conditions. Locks ensure **consistency**, not authorization.

## 22. Illustrative Rego v1 for Valid Grant Conditions

A partial **Rego v1** policy example; inputs must be constructed by a trusted PEP/PIP:

```rego
package delegation.approval

import rego.v1

default allow := false

valid_tenant if {
  input.subject.membership_active == true
  input.subject.tenant_id == input.resource.tenant_id
  input.subject.tenant_id == input.delegation.tenant_id
}

valid_grant if {
  input.delegation.status == "ACTIVE"
  input.delegation.delegatee_principal_id == input.subject.principal_id
  input.delegation.action == input.action
  input.delegation.scope_project_id == input.resource.project_id
  input.context.now_epoch >= input.delegation.valid_from_epoch
  input.context.now_epoch < input.delegation.valid_until_epoch
  input.context.chain_verified == true
}

allow if {
  input.action == "invoice:approve"
  valid_tenant
  valid_grant
  input.resource.amount_minor_units <= input.delegation.max_amount_minor_units
  input.resource.state == "SUBMITTED"
  input.context.mfa_verified == true
  input.context.sod_verified == true
}
```

**This is a simplified policy**, insufficient for production. It assumes clear `valid_until` and amount limits, and omits delegator authority, explicit denies, owner/ACL, permission catalogs, obligations, version freshness, multi-action grants, and token audiences. `chain_verified`, `mfa_verified`, and `sod_verified` must be verified by the server; **never trust client-sent Booleans**. If the PIP returns stale data, Rego may wrongly Permit despite sound policy logic. Protection relies on **source of truth + consistency + PEP**.

## 23. Tokens Carrying Delegated Authority After Revocation

A system may mint a **delegated access token** for Minh. The token may contain:

```json
{
  "iss": "trusted-issuer",
  "sub": "account-24",
  "aud": "invoice-api",
  "tenant_id": "tenant-A",
  "delegation_id": "D-101",
  "scope": "invoice:approve",
  "exp": 1796122800
}
```

This is an **illustrative payload**: claims follow the system's token contract. A validly signed JWT proves only that the token was not tampered with outside authority and was minted by the issuer; **it does not prove delegation D-101 remains active** when the token is used.

### The Self-Contained JWT Problem

If the API verifies only signature and `exp` without checking the live grant, an issued JWT can remain accepted until expiration even after D-101 is revoked.

Solutions depending on requirements:

| Mechanism | How It Supports Revocation | Limitations |
| --- | --- | --- |
| **Online introspection / grant check** | Checks `delegation_id` and version on every sensitive action | Latency/dependency; must fail closed |
| **Opaque access token** | Looks up token/grant status on the server | Store/replica consistency still matters |
| **Short-lived token** | Bounds stale-token exposure window | Does not achieve "immediate" without extra checks |
| **Denylist token ID (`jti`)** | Blocks specific revoked tokens | Requires denylist sync, TTL, and anti-fail-open |
| **Grant/tenant revocation epoch** | Tokens older than epoch become invalid | Needs live version verification at usage point |
| **Session-based token exchange** | Mints new tokens only while delegation is active | Existing tokens still need rejection / bounded expiry |

**Distinguish revoking a token from revoking a delegation:** multiple tokens may reference **the same D-101**. Revoking one token ID does not automatically cancel other tokens or the grant; conversely, revoking the grant must block **every token depending on that grant** per contract.

### Revoking Refresh Tokens Is Still Insufficient

Blocking new access token issuance via refresh tokens does not make **existing access tokens** vanish immediately. If sensitive actions must be blocked immediately upon grant revocation, the resource server needs live grant/token status checks or an equivalent mechanism meeting the commitment.

### Bounding Token Authority

Tokens exchanged from a delegation must bind `audience`, action/scope, tenant, expiry, principal, and delegation evidence. Never let a token with scope `invoice:read` invoke `invoice:approve`, never trust self-declared `on_behalf_of`, and never accept a token intended for another service.

## 24. Sessions, Caches, and Revocation Versions

A familiar bug:

```text
t1: PDP Check(D-101, invoice:approve) -> PERMIT.
t2: Authz cache stores key "Minh:invoice:approve" = true.
t3: Lan revokes D-101.
t4: Minh keeps using cached PERMIT.
```

Cache key `Minh:invoice:approve` omits tenant, resource, grant ID, version, time, session, and policy. It does not represent the same authorization decision.

A cached decision may depend on:

```text
actor/account
tenant principal + tenant
action + concrete resource/object scope
delegation grant ID + grant version + ancestor chain revision
policy version + membership/role/ACL versions
context: authn strength, time bound, risk, device/session
```

These are **dimensions to consider**, not a universal key formula for every system. Even an accurate key/version can serve stale decisions if not invalidated properly; a new session token could also carry a reference to a revoked grant.

### Invalidation Strategy

1. After revocation commits, outbox emits `delegation.revoked` with `tenantId`, `grantId`, `newVersion`.
2. Caches/PDP replicas consume events to purge or advance their known revision.
3. Sensitive paths verify **minimum revision/freshness** before honoring a cached Permit.
4. If required revision cannot be verified, **never fall back to a stale Permit**.
5. Monitor queue lag, cache lag, and stale decision rates.

If the product accepts bounded delay, cap every cache TTL within the contract and ensure observability. If strict revocation is required, async invalidation alone **is not the sole mechanism** guaranteeing correctness.

### Negative Caching

Caching `DENY` too long can block a delegatee from using a newly re-issued valid grant; that is an availability issue, never an excuse for stale Allows. Re-issuance policies should create a new grant/version and handle caches cleanly in both directions.

## 25. Queues, Workers, Workflows, and Scheduled Actions

A job is created while D-101 is active:

```json
{
  "type": "InvoiceApprovalRequested",
  "jobId": "job-928",
  "tenantId": "tenant-A",
  "invoiceId": "invoice-A-42",
  "initiatorAccountId": "account-24",
  "initiatorTenantPrincipalId": "tp-A-24",
  "delegationId": "D-101",
  "delegationVersionAtEnqueue": 7,
  "requestedAction": "invoice:approve"
}
```

**Payload is illustrative only.** Queue messages do not become authorization proof simply by residing inside an internal system. Producers must be authenticated, messages must reference a protected canonical job record, and client-set actor/scope data must never be trusted.

### What Happens If Revoked While Queued?

```text
t1: Minh creates job, D-101 ACTIVE.
t2: Lan revokes D-101.
t3: Worker picks up job.
```

If the contract checks authority at execution time, the worker must **reject the job** at t3, record the reason, and not approve the invoice. Never treat `delegationVersionAtEnqueue=7` as a permanent Permit ticket.

### Safe Worker Flow

1. Authenticate the **executor service principal** and permission to handle the job type.
2. Load the job by `tenantId + jobId` from an authoritative store, verifying producer/integrity.
3. Separate executor, initiator, delegatee, delegator, and effective subject.
4. Load the live invoice; check tenant, state, version, amount, and SoD.
5. Verify the delegation chain is **currently valid**, matching action/scope and supplementary permissions.
6. Commit only with a transaction/version fence meeting the revocation SLA.
7. Write audit/notification/outbox; handle retries/idempotency safely.

### Job Already Running Before Revocation Yet Before Returning Results

Distinguish **actually committed** from "worker started." If the approval committed before the revocation cutoff and policy allows, revocation does not undo it automatically. If uncommitted, obey in-flight semantics. A system may define **cancellation checkpoints** in long workflows, especially large exports or batch jobs; identify which checkpoints guard critical data emissions/side effects.

### Retries and Dead-Letter Queues

When a job retries after grant revocation, never reuse a cached approval decision from the initial attempt. Dead-letter replay tools also require admin authorization and must not arbitrarily alter `tenantId`/`delegationId` to bypass checks. Namespace idempotency keys by tenant, job, action, and initiator to avoid replaying completed commands.

## 26. Exports, Download Links, Search, and Released Data

Suppose Minh was delegated `document:export` for project A1. Lan revokes right after Minh requests an export.

Checkpoints to verify:

| Checkpoint | Authority to Prove |
| --- | --- |
| API creating export job | Export action and properly scoped grant |
| Worker querying data | Delegation/initiator still valid per execution contract |
| Filtering objects/fields | Only authorized tenant/project/object data |
| Storing temporary file | Private storage, not yet exposed to caller |
| Issuing artifact/download URL | Recipient still authorized per download contract |
| Repeated file downloads | Re-check per TTL/revocation policy |

**Never check only `document:list` and allow export.** Export is a separate sensitive action; even when revocation does not destroy an already-created file, the download path must specify who may access it and until when.

### Signed URLs Cannot Always Be Revoked Immediately

An issued signed URL may remain valid until expiry depending on storage mechanics. For stronger revocation:

- Use very short TTLs and never expose raw object keys.
- Use a download proxy enforcing authorization on every request.
- Consider rotating object keys or invalidating credentials/links if the platform supports it.
- Govern artifact-sharing permissions independently from job-creation permissions if required.

Never claim "delegation was revoked so the downloaded file vanished." Data that has left the system boundary **cannot be revoked by policy**; use data governance, watermarking, DLP, or dedicated business procedures if needed.

### Search and RAG

A search index or vector store may retain stale ACLs/authorized IDs after revocation. Retrieval must check **live permissions before** titles, snippets, chunks, or document details enter model prompts, logs, or responses. UI filtering after the prompt has already ingested confidential data is too late.

### COUNT and Facets

After revocation, `COUNT(*)`, invoice totals, autocomplete, and facets must never use metadata outside the authorized set. A delegatee whose read delegation was revoked should not still see "52 pending invoices" if that count leaks out-of-scope data.

## 27. Multi-Tenant, RPC, and Confused Deputy

Delegated authority often traverses multiple services:

```mermaid
flowchart TD
  U["Minh / delegatee"] --> G["API gateway: authentication"]
  G --> A["Invoice API: trusted tenant context"]
  A --> D["Delegation service: current grant/chain"]
  A --> P["PDP: action + resource + context"]
  A --> Q["Queue: protected job record"]
  Q --> W["Worker: executor workload identity"]
  W --> D
  W --> P
  W --> DB["Invoice DB: conditional commit"]
  DB --> O["Audit/outbox"]
  O --> C["Cache invalidation / monitoring"]
```

A service with technical privileges to read across all tenants **must never assert on its own that the initiator is authorized**. Verify:

- Calling service identity, audience, and invoked operation.
- Effective tenant and actor/initiator from authenticated sources.
- Real delegation ID/chain, not merely an `X-Delegated-Admin=true` header.
- Matching resource tenant/scope/action.
- Executor permissions scoped only to running the workflow; data-beneficiary permissions checked separately.

### On-Behalf-Of Headers

```http
POST /internal/invoices/approve
X-Actor-Id: account-24
X-Tenant-ID: tenant-A
X-On-Behalf-Of: account-17
```

These headers **are not self-trustworthy**. Downstream services must authenticate upstream callers and integrity/audience-protected delegation evidence, or look up the canonical job. Proxies must strip client-spoofed headers. Never substitute an upstream global role for checking the initiator's permissions.

## 28. Revoking in Emergencies or Tenant Suspension

Token leaks or employee offboarding may require bulk revocation:

| Situation | Operational Action | Risk to Control |
| --- | --- | --- |
| Minh loses a device | Revoke sessions/tokens + related delegations | Other tokens may remain; independent grants may remain |
| Lan leaves tenant | Revalidate/cascade Lan-dependent grants per policy | Do not wipe out unrelated people's independent rights |
| Tenant is suspended | Block normal actions tenant-wide | Grants must never bypass tenant status |
| Signs of account compromise | Emergency revoke by scope, epoch/tokens | Authorized admins only, audit, alerts |
| Erroneously issued delegation | Revoke immediately and investigate executed actions | Revocation does not undo prior side effects |
| Graph/cache inconsistency | Block paths relying on stale decisions, reconcile | Never fall back to Allow when service unavailable |

### Break-Glass Is for Revoking, Not Opening Unbounded Access

A security operator may need `delegation:emergency_revoke` even when the delegator is absent. Require:

- Strong authentication, operator's real identity, purpose/incident ID.
- Tenant/grant scope, check applicable policy.
- Auditing and independent monitoring, bounded operator credential lifetime.
- Rate limiting, dual approval, or post-incident review depending on risk.
- Never grant extra permissions through an emergency revoke API.

To disable all delegated approvals in a tenant, use a **tenant authorization epoch / emergency deny policy** enforced at the PDP, rather than looping updates over millions of grants and claiming instant revocation while replicas remain out of sync.

## 29. Auditing: Who Revoked, Which Authority Paths Were Affected?

A revocation event should contain information explaining **why subsequent decisions must differ from earlier ones**:

```json
{
  "eventType": "delegation_revoked",
  "requestId": "req-A-901",
  "tenantId": "tenant-A",
  "delegationId": "D-101",
  "delegatorPrincipalId": "tp-A-17",
  "delegateePrincipalId": "tp-A-24",
  "revokerActorId": "account-17",
  "revokerTenantPrincipalId": "tp-A-17",
  "actionCode": "invoice:approve",
  "scopeProjectId": "project-A1",
  "oldVersion": 7,
  "newVersion": 8,
  "revokedAt": "2026-11-28T11:00:00Z",
  "policyVersion": "delegation-policy-v6",
  "reasonCode": "DELEGATOR_REQUEST",
  "enforcementOutcome": "COMMITTED"
}
```

This is an **illustrative internal event**, not a standard schema. Never log access/refresh tokens, secrets, full chains, or unnecessary PII. Delegator/delegatee, reason, and object scope can be sensitive; restrict audit read access, retention, and export.

### Separating Three Types of Evidence

1. **Revoke authorization:** was the actor authorized to perform `delegation:revoke`?
2. **Grant mutation:** were state/version/`revoked_at` committed?
3. **Downstream enforcement:** did APIs/workers/PDPs stop honoring the grant within the freshness SLA?

A `decision=DENY` log does not guarantee an invoice wasn't approved if the workflow wrote side effects before checking; a `REVOKED` log does not prove tokens/caches/workers have received the change.

### Recording Authority Provenance

When Minh approves an invoice using D-101, audits should link actor, grant ID, grant/chain revision, policy version, resource version, action, and enforcement outcome. When reviewing a misissued grant, you can locate **every action that actually used D-101**. Never log only the role `approver` and lose which grant created the authority.

## 30. Measuring Revocation Commitments

If an organization commits to revoking within a time bound, measure:

- **Time-to-commit:** from authenticated revoke request to DB/source-of-truth commit.
- **Time-to-propagate:** from commit until caches/PDP replicas receive the new version.
- **Time-to-enforce:** point at which all target execution paths stop returning Permit from the revoked grant.
- **Old-version decision count:** decisions still using the old grant version after commit.
- **Worker in-flight count:** unfinished jobs referencing the newly revoked grant.
- **Cache invalidation failures**, queue lag, dead-letter backlog.
- **Unauthorized side effects after revoke**, high severity.
- **Revoke API failure rate**, conflict/version mismatches, audit/write discrepancies.

### Never Treat Cache Invalidation Success as Final Proof

An event ACKed by a consumer while another replica still accepts old tokens is a failure of the enforcement contract. To measure accurately, use **synthetic tests**, tracing tied to decision revisions, and log analysis on sensitive paths, while protecting logs from leaking actor/resource IDs.

### Responding When Lag Exceeds Commitment

- Switch the authorization service to **fail-closed** mode for actions depending on stale data.
- Pause workers/exports at risk of releasing unauthorized data.
- Trigger appropriate revalidation/force-refresh/epoch bumps.
- Audit actions occurring during the exposure window.
- Escalate as an incident per process; never silently re-enable `ACTIVE`.

## 31. Common Mistakes When Revoking Delegation

**1. Only updating `status=REVOKED` in the DB.** PDP caches, JWTs, and workers continue returning Permit from the old grant.

**2. Only deleting the token.** The grant remains active, so the delegatee obtains a new token or uses another one.

**3. Conflating expiry with revocation.** TTL passed yet queries check only `status=ACTIVE`, or revocation isn't emitted and the system waits for jobs to expire.

**4. Revoking by grant ID without tenant.** Colliding IDs or cross-tenant resources get affected.

**5. Not checking who may revoke.** An attacker guesses IDs to shut off other users' access.

**6. Trusting `revokedBy=admin` in the body.** Caller self-declares admin status.

**7. Not checking revoker authority at commit.** Actor lost revoke permission while the request waited yet still altered the grant.

**8. Not incrementing grant version.** Cached Permits have no way to distinguish pre- from post-revocation.

**9. Relying on async invalidation events for "instant revoke."** Event lag still leaves a stale-authority window.

**10. Forgetting child grants.** Revoking D-101 leaves D-202/D-303 active because ancestors aren't checked.

**11. Revoking a child grant cancels all source authority.** Confusing lineage with independent grant paths.

**12. Not checking whether the delegator still holds source authority.** Source role was revoked yet the chain keeps returning Permit outside defined semantics.

**13. Confusing token revocation with grant revocation.** Revoking one refresh token is reported as blocking all credentials.

**14. Skipping audience/scope checks.** Delegatee token is used to invoke another sensitive function.

**15. In-flight approval uses stale Permit after revoke commit.** Missing version fence/locking.

**16. Worker treats a queued job as eternal permission.** Stale job exports data post-revocation.

**17. Overly long signed URL TTLs.** Artifacts remain downloadable despite grant revocation.

**18. RAG/search uses stale ACLs.** Confidential document chunks enter prompts.

**19. Skipping object-level/SoD checks.** Grant matches action yet invoice is outside project, exceeds amount, or was created by the delegatee.

**20. Returning `200` before commit.** User believes revocation succeeded while DB/outbox failed.

**21. Revoking and reactivating the same ID/version.** Old tokens/cached Allows can resurrect.

**22. Leaving re-issuance endpoints unprotected.** Minh re-issues a new grant through a less-restricted API.

**23. Checking only REST.** GraphQL/RPC/WebSocket/cron expose paths lacking revalidation.

**24. Omitting actor/grant provenance.** Impossible to investigate who did what post-revocation.

## 32. Security Test Matrix for Revoking Delegation

### Sample Fixtures

- Tenant A: Lan `tp-A-17` holds approver rights in project A1; Minh `tp-A-24` is delegatee; Hoa `tp-A-31` may receive second-hop delegation; An `tp-A-40` is a scoped security operator.
- Tenant B: another principal and `invoice-B-9`; create partially colliding local grant/invoice IDs to test isolation.
- D-101: Lan → Minh, `invoice:approve` project A1, 50M limit, `ACTIVE`, version 7.
- D-202: Minh → Hoa, `invoice:approve` project A1, 10M limit, parent D-101.
- D-301: Minh holds an **independent** `invoice:read` grant validly issued by an admin, unrelated to D-101.
- `invoice-A-42` in A1 has amount 23M, state `SUBMITTED`; `invoice-A-43` is in A2; `invoice-A-44` is in A1 yet created by Minh.
- Simulate unexpired D-101 tokens, Permit caches, lagging PDP replicas, queued workers/jobs, pre/post-revocation approve requests, and changing memberships.

| Case | Scenario | Expected |
| --- | --- | --- |
| 1 | Lan has permission to revoke her own D-101 | Updates `REVOKED`, version/audit per contract |
| 2 | Minh as delegatee tries to **relinquish** D-101 | Allowed or denied per exact relinquish action/policy |
| 3 | Unrelated user calls revoke on D-101 | Deny; grant unchanged |
| 4 | Scoped tenant admin tries revoking grant outside project scope | Deny per resource scope |
| 5 | In-scope security operator uses emergency revoke | Per policy/approval; mandatory audit |
| 6 | Client sends `revokedBy="admin"` | Does not replace authenticated actor |
| 7 | Client swaps `tenantId=B` when revoking grant A | Cannot access/modify out-of-tenant grant |
| 8 | Nonexistent grant vs. unauthorized grant | Response leaks no metadata outside contract |
| 9 | Grant already `REVOKED`, authorized caller sends revoke again | Idempotent or conflict per contract, no resurrection |
| 10 | Two concurrent revoke requests with same version | Only one valid transition, no duplicate version/audit |
| 11 | Caller sends stale expectedVersion | Conflict/recheck; never overwrite newer state |
| 12 | Actor loses revoke permission while awaiting commit | Revalidation/fence per consistency contract |
| 13 | DB commit for revoke fails | Never report success; no half-written grant |
| 14 | Audit/outbox is mandatory obligation yet write fails | Transaction rollback or equivalent durability |
| 15 | Revoke unaccepted `PENDING` grant | Proper state transition; delegatee has no access |
| 16 | Revoke `SUSPENDED` grant | Does not unlock access; moves to `REVOKED` per contract |
| 17 | Revoke already-expired grant | Does not widen access; state/audit per policy |
| 18 | Full revoke D-101, Minh uses `invoice:approve` via D-101 | Deny after effective cutoff |
| 19 | Revoke only approve action, keep read via new grant | Read Permits only within remaining valid scope |
| 20 | Partial narrowing lowers amount 50M to 10M | 23M invoice no longer Permits via old version |
| 21 | Partial narrowing attempts expanding to project A2 | Blocked; revoke API cannot expand authority |
| 22 | D-101 revoked yet independent read D-301 stays active | Independent read remains valid if policy allows |
| 23 | Minh holds independent `invoice_approver` role | Do not blindly Deny all approvals just because D-101 revoked |
| 24 | Policy has actor-wide explicit deny | Independent permissions also blocked per deny precedence |
| 25 | Revoke D-101 while D-202 still reads ACTIVE | D-202 grants no authority via revoked ancestor |
| 26 | Revoke D-202 alone | Minh's D-101 remains valid; D-202 descendants invalidated |
| 27 | Chain D-101 → D-202 → D-303 exceeds depth budget | Never assume Permit without full verification |
| 28 | Child grant has broader project than parent | Reject at creation or disallow at evaluation |
| 29 | Child grant expires after parent | Cannot operate past parent's bound |
| 30 | Client injects forged parent grant | Reject/validate ancestor, tenant, scope, and chain |
| 31 | Graph has parent–child cycle | Never hang or Permit wrongly; safe error |
| 32 | Delegator Lan loses source role, continuous authority policy | D-101 loses validity per contract |
| 33 | Delegator loses role yet grant has independent approval | Decide per approved policy, never guess |
| 34 | Delegatee Minh is suspended | Cannot use D-101 even if status ACTIVE |
| 35 | Tenant A is suspended | Normal actions cannot bypass via delegation |
| 36 | Client sends fake clock before `validUntil` | Server uses trusted time; expired grant blocked |
| 37 | Invoice moves A1→A2 after grant issued | D-101 does not apply outside project A1 |
| 38 | Invoice belongs to tenant B, grant D-101 in A | Deny cross-tenant |
| 39 | Invoice amount exceeds 50M | Deny per constraint |
| 40 | Invoice created by Minh himself, policy forbids self-approve | Deny per SoD despite valid delegation |
| 41 | `invoice:read` action role used to invoke approve | Deny BFLA, never infer actions |
| 42 | Issued D-101 token still unexpired after revoke | Rejected per revocation SLA |
| 43 | Only refresh token revoked, access token still accepted | Test catches failure if contract requires blocking active tokens |
| 44 | One `jti` revoked yet another token for D-101 exists | Grant revocation blocks all D-101-dependent paths |
| 45 | JWT audience `reports-api` used at `invoice-api` | Reject despite ACTIVE grant |
| 46 | Client alters JWT `delegation_id` claim | Invalid signature/integrity; rejected |
| 47 | Edge positive cache still holds `PERMIT` after revoke | Must not exceed freshness commitment |
| 48 | PDP replica lags behind revocation event | Strict path checks revision or fails closed |
| 49 | Invalidation consumer ACKs yet API still Permits | Test detects stale enforcement |
| 50 | PDP/relationship store times out checking grant | Never fall back to stale cache Allow |
| 51 | Grant status field missing or malformed response | Never Permit from missing/unverified data |
| 52 | Client sends `chainVerified=true` to Rego | Client Boolean is not evidence |
| 53 | Approve precheck before revoke, commit after revoke | Blocked/fenced per in-flight contract |
| 54 | Concurrent revoke and approve with lock protocol | Consistent ordering; zero unauthorized side effects |
| 55 | Invoice version changes after PDP Permit | Abort/recheck; never approve stale data |
| 56 | Grant revoked after approval validly committed | Historical approval does not vanish |
| 57 | Worker picks up job after grant revoked | Do not approve/export unauthorized |
| 58 | Worker dequeued yet uncommitted when revoke happens | Enforce exact checkpoint/consistency contract |
| 59 | Queue replays old job after revoke | Recheck, never reuse stale Permit |
| 60 | Queue payload declares `initiator=admin` | Never trust forged initiator from payload |
| 61 | WebSocket connected before revoke | New commands cannot use D-101 past effective cutoff |
| 62 | GraphQL mutation calls use case bypassing PEP | Test detects bypass; denies like REST |
| 63 | Internal gRPC uses service authority instead of initiator | Never bypass delegation/tenant/SoD |
| 64 | Export job created, grant revoked before query | Do not release out-of-scope file per contract |
| 65 | Long-lived signed URL after revoke | System enforces TTL/proxy/revocation contract |
| 66 | Search/COUNT/facets rely on stale grant | Never leak metadata outside authorized set |
| 67 | RAG retrieval post-revoke | Forbidden chunks never enter prompt/log |
| 68 | Grant revoked then same ID/version reused | Never resurrect old tokens/cached Allows |
| 69 | User self-reissues grant after revocation | Must pass new grant action and policy |
| 70 | Actor lacking `delegation:inspect` views grant audit | Never leak chain, recipient, or sensitive reason |
| 71 | Revoke audit succeeds yet object approval commits past contract | Report serious bug/regression |
| 72 | Revocation propagation exceeds SLO | Monitoring detects, fail closed / incident response |

### Property-Based Invariants

```text
Invariant 1 — Exact grant:
  RevokingGrant(D) must not modify grant D' of another tenant/scope
  unless cascading is explicitly permitted by policy.

Invariant 2 — No resurrection:
  grant.status == REVOKED
  => never returns to ACTIVE with same authority identity/version
     merely from old tokens/cached decisions.

Invariant 3 — Chain:
  ChildUsesDelegatedAuthority
  => all mandatory ancestors remain valid at consistency point.

Invariant 4 — Independent authority paths:
  Revoke(D) => authority conferred by D ends;
  does not imply all other authority sources are revoked.

Invariant 5 — Tenant/action/object:
  Grant.tenant != Resource.tenant
  OR requestedAction not covered
  OR resource not in grant scope
  => never Permit via that grant.

Invariant 6 — Revoker:
  Actor lacking delegation:revoke on D
  => D.status/version unchanged, audit never fakes commit.

Invariant 7 — In-flight:
  Past the contract-defined effective-revoke cutoff,
  no new protected side effect commits based on D.

Invariant 8 — Freshness:
  Unable to prove grant/chain revision is sufficiently fresh
  => never use stale ALLOW as evidence.

Invariant 9 — Async:
  Queues/caches/tokens/jobs/signed URLs must never widen
  initiator authority or exceed revocation SLA.

Invariant 10 — Audit:
  Every committed grant mutation has accurate provenance;
  zero side effects occur after Deny/error.
```

## 33. Negative and Race Condition Test Examples

Below is **test pseudocode**, depending on project-specific helpers:

```ts
it("rejects delegated approval after revocation", async () => {
  const before = await db.invoices.version("tenant-A", "invoice-A-42");

  await api.as("lan").post(
    "/tenants/tenant-A/delegations/D-101/revoke",
    { expectedVersion: 7, reason: "No longer needed" }
  ).expect(200);

  await api.as("minh").post(
    "/tenants/tenant-A/invoices/invoice-A-42/approve",
    { delegationId: "D-101" }
  ).expect(403);

  expect(await db.invoices.version("tenant-A", "invoice-A-42"))
    .toBe(before);
  expect(await db.approvalEvents.exists({
    tenantId: "tenant-A",
    invoiceId: "invoice-A-42",
    actor: "minh",
    authorityGrantId: "D-101"
  })).toBe(false);
});

it("does not revoke a different tenant's grant", async () => {
  const previous = await db.delegations.version("tenant-B", "D-101");
  await api.as("lan-tenant-A").post(
    "/tenants/tenant-A/delegations/D-101/revoke",
    { expectedVersion: 7, reason: "Scope A only" }
  );
  expect(await db.delegations.version("tenant-B", "D-101"))
    .toBe(previous);
});

it("blocks stale approval when revoke commits first", async () => {
  const scenario = await faults.pauseAfterAuthorizationCheck({
    action: "invoice:approve",
    invoiceId: "invoice-A-42"
  });
  const pendingApproval = api.as("minh").post(
    "/tenants/tenant-A/invoices/invoice-A-42/approve",
    { delegationId: "D-101" }
  );
  await scenario.waitUntilPaused();

  await api.as("lan").post(
    "/tenants/tenant-A/delegations/D-101/revoke",
    { expectedVersion: 7, reason: "Emergency revoke" }
  ).expect(200);

  scenario.resume();
  const result = await pendingApproval;
  expect([403, 409, 503]).toContain(result.status);
  expect(await db.invoices.state("tenant-A", "invoice-A-42"))
    .toBe("SUBMITTED");
});
```

**Critical requirement for race tests:** the helper must ensure revoke **committed and returned success before** the approval request is allowed to commit. If a locking protocol forces revoke to wait on approval, the test would deadlock or test the wrong ordering; in that case use another scenario with a controlled linearization order. Never assert status alone; assert **DB, queue/outbox, cache, artifacts, and audit**.

### Testing Remaining Independent Permissions

When D-101 is revoked, tests must verify:

```text
Minh calls approve with D-101  -> DENY if no other authority remains.
Minh calls read with D-301      -> PERMIT if D-301 is valid.
Minh holds direct approver role
  -> evaluated per that role, not blindly Denying every request.
Minh has actor-wide explicit-deny per security policy
  -> independent role/grant may also be blocked.
```

This is a **lesson in authority provenance**: revoking one delegation path must not turn "D-101 revoked" into a blanket ban on every operation of a principal unless policy has a broad deny rule.

## 34. Case Study: Revoke Succeeded Yet Permissions Still Work

An application uses:

```ts
async function revoke(req, res) {
  await db.delegations.update(req.params.id, {
    status: "REVOKED"
  });
  return res.json({ success: true });
}

async function approve(req, res) {
  const token = verifyJwtSignatureAndExpiry(req.headers.authorization);
  if (token.scope.includes("invoice:approve")) {
    return invoices.approve(req.body.invoiceId);
  }
  throw new ForbiddenError();
}
```

Identify at least ten flaws:

1. **Revoke does not authenticate the revoker** and does not check `delegation:revoke`.
2. **Revoke looks up the grant solely by ID**, missing tenant binding.
3. **No scope or revoker-authority check on the grant**, allowing canceling others' rights.
4. **No transition/version validation**, allowing concurrent requests to overwrite each other.
5. **No audit/`revoked_at`/outbox/invalidation**, lacking provenance and propagation.
6. **Returns success disconnected from real commit**, unclear error handling.
7. **Approve checks only token signature and expiry**, never querying D-101's revoked state.
8. **`scope.includes` may not be proper permission matching**, vulnerable to substring confusion or missing exact action checks.
9. **Approve takes invoice ID from client without resolving tenant/project**.
10. **Skips owner/ACL/ABAC/state/amount/SoD**, delegated scope is unchecked.
11. **No grant/chain version check**, child D-202 could remain usable.
12. **No TOCTOU defense**, resource/grant can change between token check and commit.
13. **Does not check authenticated delegatee principal**, creating confused deputy risk.
14. **Side effects unprotected**, invoices could be approved via another role/service privilege lacking policy.
15. **Ignores jobs/workers/caches/Search/GraphQL**, leaving non-REST entry points open.

### Architectural Fix Direction

```text
Revoke:
  authenticate actor
  -> resolve tenant principal
  -> load D-101 (tenant + grant ID)
  -> check delegation:revoke + grant scope
  -> transaction: guarded status/version update + audit/outbox
  -> commit
  -> ensure propagation/freshness contract

Approve:
  authenticate delegatee/executor
  -> resolve tenant + resource from authoritative store
  -> check current delegation grant + all ancestors + time/action/scope
  -> PDP: RBAC/ABAC/ACL/SoD, object state, policy
  -> commit with grant/chain/resource version fence
  -> audit actual side effect
```

A key design shift is **never turning a grant inside a JWT into unbounded authority**. Tokens may carry a grant reference, while sensitive decisions require live state/consistency proof at usage time.

## 35. Revoking Delegation Implementation Checklist

- Are **delegator, delegatee, actor, executor, effective subject, grant ID, and chain** clearly distinguished?
- Does delegation have explicit tenant, action, resource/object scope, ABAC bounds, validity window, status, and version?
- Is there a dedicated `delegation:revoke`/`emergency_revoke` action checking whether the actor may revoke **that exact grant**?
- Is revocation documented as distinct from expiry, token revocation, role revocation, and compensation of committed transactions?
- Are **effective cutoffs** and revocation SLAs defined for APIs, PDP replicas, caches, workers, and tokens?
- Do full revocation, partial revocation, and grant replacement preserve non-escalation without resurrecting old grant IDs/versions?
- Are grants in chains invalidated when an ancestor is revoked; are cycles, depth, and scope subsets checked?
- Are **independent remaining valid paths** distinguished from authority conferred by the revoked grant?
- Are semantics defined for when a delegator loses source authority, a delegatee is suspended, or a tenant is disabled?
- Does the database use tenant-scoped composite keys, guarded writes, optimistic versions/locks, audits, and outbox?
- Do concurrent revokes and delegated actions have checking/fencing protocols aligned with the in-flight contract?
- Do PDP/PEP verify grants/chains/status/validity from trusted PIPs without trusting client Booleans/`ownerId`/`scope`?
- Do JWTs, opaque tokens, refresh tokens, `jti` denylists, and introspection have a clear revocation strategy?
- Do cache keys/TTLs/invalidation reflect grant version, tenant, principal, action, object, and policy/context?
- Do workers/queues/cron/WebSocket/GraphQL/gRPC recheck initiator and authority at execution time?
- Do exports, file downloads, signed URLs, search/RAG, and COUNT/facets prevent leaking out-of-scope data post-revocation?
- Do emergency/offboarding revocations include audits, approval/incident scope, versions/epochs, and lag monitoring?
- Do PIP/PDP errors or stale replicas **fail closed** without falling back to cached `PERMIT`?
- Do audits log decisions, commits, real actors, grant/chain versions, and side effects while protecting PII/secrets?
- Do tests cover cross-tenant, BOLA/BFLA, chain ancestors, independent authority, unexpired tokens, revoke–use races, replay, stale jobs, and synthetic revocation latency?

## Summary

**Revoking delegation** is not merely changing a grant from `ACTIVE` to `REVOKED`. For revocation to **truly take effect**, the system must verify an actor authorized to revoke, the exact tenant/action/resource and grant scope; update the source of truth with versioning/auditing; and address **delegation chains**, tokens/sessions/caches, and every execution path relying on the grant. **Revoking a grant ends the authority path from that grant**, without automatically erasing other independent permissions or undoing actions validly committed before the effective cutoff.

For sensitive actions, **checking the grant at the start of a request is insufficient** if authority can be revoked before commit: you need a consistency contract, re-evaluation, transactions/locking, or version fencing against authoritative data. PEP/PDP must combine **RBAC, ABAC, owner/ACL/ReBAC, SoD, tenant principals, and object-level policies**, executing only upon a valid Permit with all mandatory obligations handled. Only with **fail closed, least privilege, provenance-rich audits, race testing, and revocation latency monitoring** can a system stand behind its promise that delegated authority stops being used once expired or revoked by policy.
