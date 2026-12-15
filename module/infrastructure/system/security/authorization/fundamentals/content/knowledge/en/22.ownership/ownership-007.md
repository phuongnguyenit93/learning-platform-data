# Orphan resource — Detecting and handling unowned resources

## Learning objectives

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, authorization always evaluates **principal, action, resource, and context**. In the **Ownership** chapter, an owner may participate in RBAC/ABAC decisions or object-level permission relations. However, users leave tenants, get locked, get deleted, change teams, or lose permissions; when that happens, the resource may persist while no longer having an eligible owner under policy.

The **Orphan resource** lesson equips learners to:

1. Distinguish **no owner**, **invalid/ineligible owner**, and **missing accountable contact** from resources that **by design do not require an individual owner**.
2. Identify orphan root causes across users, groups, service principals, tenants, ownership transfers, data imports, and asynchronous sync.
3. Design subject–action–resource–context permission checks that **never auto-ALLOW** when an owner is absent.
4. Build detection, quarantine, authorized recovery/transfer, and end-of-lifecycle handling.
5. Apply SQL, TypeScript, transactions, auditing, and testing to prevent **dangling owners**, **last-owner removal**, races/TOCTOU, and wrong-tenant permissions.
6. Analyze multi-owner, group owner, service owner, retention/legal holds, independent grants, and stale caches/replicas.

## 1. What is an orphan resource?

In security and authorization, an **orphan resource** is a resource that no longer has a **valid owner or accountable contact required by the system's mandatory ownership model**.

For example, project **project-17** in tenant **north** requires an active tenant user as owner:

~~~text
Before:
  project:project-17
      ownerUserId = usr-81

  user:usr-81
      active = true
      membership(tenant:north) = active

After offboarding:
  project:project-17
      ownerUserId = usr-81       (stale reference remains)
  user:usr-81
      membership(tenant:north) = revoked

Questions:
  Is the current owner still valid?
  Who may take over and under which permission?
  How are the resource and data protected while awaiting recovery?
~~~

**A remaining owner ID in the database does not prove the owner is valid.** Conversely, **`ownerUserId=null` does not automatically indicate a bug** if that resource type is **tenant-owned** or **system-owned** and does not require an individual owner.

### 1.1. Easily confused states

| State | Example | Meaning |
| --- | --- | --- |
| **Unassigned** | Resource requires an owner yet none assigned | Orphan candidate |
| **Dangling reference** | `ownerId` points to a hard-deleted principal | Integrity error and likely orphan |
| **Owner ineligible** | User still exists yet lost required tenant membership | Potentially orphaned per policy |
| **Owner suspended** | User temporarily locked | May need recovery; not always treated as lost owner |
| **Owner group empty** | Owner group has no eligible members left | Requires checking responsibility rules; not automatically orphaned |
| **Other owner remains valid** | One of two co-owners leaves | Not orphaned if minimum owner threshold still holds |
| **Ownerless by design** | Shared tenant-managed configuration | Not an error when policy allows it |
| **Lost a single grant** | User loses editor role while valid owner exists | Not necessarily orphaned |
| **Inaccessible to everyone** | Policy DENY or system outage despite valid owner | Availability/authorization issue, not lost owner |
| **Storage orphan** | Blob with no referencing document | Different from ownership orphan, though needing lifecycle cleanup |

**Orphan is a conclusion derived from resource type and policy**, not merely a SQL check `owner_id IS NULL`.

### 1.2. Owner vs. creator, admin, and custodian

- **Creator/createdBy:** who initially created the resource, usually historical metadata.
- **Owner:** subject assigned accountability or policy-defined permissions.
- **Administrator:** scoped governance role; does not automatically own every resource.
- **Custodian/steward:** operations, recovery, or compliance contact; may lack content-read access.
- **Tenant owner:** organizational scope holding the data; does not grant every tenant user access.
- **Service principal:** workload identity creating or managing resources within granted scope; not a human owner by default.

**Never auto-assign owner to the creator, last editor, API caller, or first admin found.** Those shortcuts create unintended access.

## 2. Causes of orphan resources

| Cause | Scenario | Consequence |
| --- | --- | --- |
| Offboarding | Sole owner of a workspace leaves the tenant | Missing governance contact |
| Hard-delete principal | Resource record retains deleted ID | Dangling owner reference |
| Account deactivation | Principal locked while relation stays stale | Owner-derived policies risk trusting stale state |
| Membership revoked | Owner stays active globally yet leaves source tenant | Cross-tenant leakage risk |
| Group deleted | Folder owned by a dissolved group | No valid owner relation remains |
| Empty owner group | Group exists with zero remaining managers | Potentially no accountable human |
| Service principal retired | Integration/job owner disabled | Technical resource remains without active owner |
| Non-atomic transfer | Removing old owner succeeds, adding new owner fails | Ownership gap |
| Two concurrent requests | Both owners self-remove after seeing another owner | Last owner lost |
| Import/migration | Resource carries unmapped owner ID | Orphan discovered late |
| Tenant merge/split | Principal moves to another tenant | Relation scope breaks |
| Policy change | Policy newly mandates ownership/different owner kind | Existing resources become orphaned under new rules |
| Async propagation lag | DB updates while graph/authz cache remains stale | Old rights linger or new owner lacks effect |
| Partial create | Resource commits while ownership insert fails | Live resource without assigned owner |

### 2.1. Multiple meanings of ownership can coexist

~~~text
resource: financial-report-17
    tenantOwner = north
    businessOwner = department:finance
    custodian = service:storage
    approvalOwner = user:usr-81
~~~

If **approvalOwner** leaves the organization, the report becomes orphaned for the **approval workflow**, while retaining valid tenant ownership and technical custodianship.

Model **ownership types and their associated permissions** instead of using one owner field and assuming "owner holds every permission".

## 3. Ownership data models

### 3.1. Single direct owner

~~~text
documents(
  id,
  tenant_id,
  owner_user_id,
  lifecycle_status,
  version
)
~~~

Advantage: simple. Limitations:

- **owner_user_id** can become null or dangling if schema allows;
- a foreign key to `users` **does not enforce active membership in the right tenant**;
- cannot express co-owners, group owners, or fallback responsibility;
- updating owner still requires authorization and successor validation.

### 3.2. Multiple owners via relationship table

~~~text
resource_owners(
  resource_id,
  tenant_id,
  subject_type,    # user / group / service
  subject_id,
  active,
  expires_at,
  granted_by,
  version
)
~~~

A resource may require one or more valid owners. **Counting rows with `active=true` is insufficient** if the principal is locked, membership was revoked, the group was deleted, or the grant expired.

### 3.3. Organization-level ownership

A resource may always belong to the tenant per policy without needing an individual owner. Here **`ownerUserId=null` is normal**. Still, management/read/delete permissions must flow through **properly scoped** roles/permissions rather than opening access to every tenant user.

### 3.4. Resource-type invariants

Suppose an active project must have at least one eligible owner:

~~~text
project.ownerRequired == true

INVARIANT:
  owner subject type is supported;
  owner is currently active and authorized in the exact tenant;
  owner relation is neither revoked nor expired;
  valid owner count >= 1 while project is active;
  transfer_pending exception has an explicit workflow and deadline.
~~~

This business invariant must be enforced **at data mutation time** or via a consistent synchronization mechanism. If the system allows a transition window, define its states and deadlines; never let a pending-transfer exception persist indefinitely.

## 4. Ownership is not an unconditional grant path

An **unsafe** rule:

~~~text
PERMIT document.read IF principal.id == resource.ownerUserId
~~~

If `usr-81` left tenant `north` yet their `userId` still exists, this rule lets them keep reading `north` documents, bypassing tenant membership, account status, and revocation.

A tighter illustrative rule:

~~~text
PERMIT document.read IF
  principal.active == true
  AND resource.tenantId is server-verified
  AND principal holds valid tenant membership/delegation
  AND owner relationship remains valid for this resource
  AND owner relation is permitted to grant document.read
  AND no DENY/ABAC condition blocks access
~~~

**Never infer an owner holds full privileges.** An owner may manage sharing while still being forbidden from deleting records under legal hold, exporting restricted data, or transferring tenants without approval.

### 4.1. When the owner becomes invalid

- Never treat the resource as **public** merely because owner is null.
- Never grant permissions to whoever makes the request.
- Never auto-transfer ownership to the creator or a default admin.
- May continue honoring **independent** grants such as viewer/reader if policy explicitly permits and conditions hold.
- May block update/delete/share while quarantined.
- Allow **recovery** via a dedicated permission scoped strictly to that tenant/resource.
- Never delete data solely for being orphaned; respect retention, legal holds, and business obligations.

**Fail closed means refusing protected actions when a trustworthy PERMIT is absent**, not deleting resources or blocking authorized inventory/recovery operations.

## 5. Classifying orphan conditions

| Status | What was verified | Appropriate action |
| --- | --- | --- |
| **healthy** | Owner remains eligible | Evaluate normal policy |
| **unassigned** | No owner on resource requiring one | Route to assignment/recovery |
| **dangling_owner** | Owner ID fails to resolve | Refuse owner grant, inspect data |
| **owner_inactive** | Owner suspended/deactivated | Follow lifecycle policy, recover if needed |
| **owner_outside_tenant** | Required membership no longer exists | Grant no access via old owner |
| **empty_owner_group** | Group has no accountable members | Check ownership rules; may need custodian |
| **transfer_pending** | Awaiting recipient and approval | Temporary rules, bounded deadline |
| **quarantined** | Risk detected requiring isolation | Authorized recovery actions only |
| **recovered** | New owner assigned and verified | Re-evaluate permissions, invalidate caches |
| **unknown** | PIP/relationship service error | INDETERMINATE, never treat as healthy |

**Known missing** differs from **unknown**: querying and confirming zero owners is distinct from failing to query due to timeout. Never turn unknown into **`owner = currentUser`** or guess an owner.

## 6. Losing an owner during offboarding or tenant changes

An offboarding workflow should inventory resources owned by the user before stripping memberships/roles, except in emergencies requiring immediate credential revocation.

~~~mermaid
flowchart TD
    A["Offboarding principal"] --> B["Inventory resources/ownership"]
    B --> C["Check tenant, legal hold, subject type"]
    C --> D{"Another valid owner remains?"}
    D -->|"Yes"| E["Verify invariant still holds"]
    D -->|"No"| F["Open transfer/recovery workflow"]
    F --> G{"Accepted and approved?"}
    G -->|"Yes"| H["Commit new owner atomically"]
    G -->|"No"| I["Quarantine or hold under restricted governance"]
    E --> J["Revoke membership/credentials/grants"]
    H --> J
    I --> J
    J --> K["Invalidate authz cache/index"]
    K --> L["Audit, reconcile, close workflow"]
~~~

If a principal is compromised, **revoking login access immediately** outweighs keeping the user active solely to transfer owners. Lock first and transition affected resources into controlled recovery.

### 6.1. Tenant closure, merge, or split

Tenant shutdown, merge, or split requires workflows for exports, legal holds, deletion, retention, and permission transfer. Never move resources to another tenant merely because an owner user changed tenants. Require **authoritative mapping**, scope, and approval; matching group names or `userId`s alone does not establish valid relations.

## 7. Relationship to RBAC, ABAC, ACL, and ReBAC

| Model | Impact of absent owner | What must be checked |
| --- | --- | --- |
| **RBAC** | Former owner still holds roles in another tenant | Role binding scoped to exact tenant; never reuse global roles |
| **ABAC** | Condition `ownerId == principal.id` may match stale owner | Active principal, membership, authoritative owner relation |
| **ACL** | Independent viewer grants may persist | Never auto-promote a viewer to owner |
| **ReBAC** | Owner is a group/chain; group loses members | Effective owner set and inheritance rules |
| **Field-level** | Recovery admin may change owner yet not read salary/secrets | Separate recovery permission from content-read |
| **Service principal** | Workload owner retired | Scoped recovery and credential rotation |
| **Delegation** | Job queued before owner lost permissions | Live permissions or bounded delegated grants |
| **Tenant** | Owner user moved to another tenant | Real tenant and cross-tenant policy; never infer rights |

Never assign orphans to the **last editor** or a **broad reader**. A viewer may read without holding permission to transfer ownership.

### 7.1. Dedicated recovery permissions

Example permissions:

~~~text
resource.owner.inspect_metadata
resource.owner.recover
resource.owner.transfer
resource.owner.quarantine
resource.owner.release_quarantine
resource.owner.audit
~~~

**resource.owner.recover** does not automatically grant **resource.read_content**, **credential.export**, or delete rights. Ownership can be transferred using metadata and approvals without inspecting sensitive contents.

## 8. Safe recovery workflows

### 8.1. Options

| Measure | When used | Conditions |
| --- | --- | --- |
| **Reassign owner** | Successor person/group available | Actor holds recover/transfer, valid successor, audit |
| **Co-owner / multi-owner** | Continuity needed | Cardinality, roles, and duties defined |
| **Tenant custodian** | Holds resources lacking individual owners | Custodian holds strictly scoped management rights |
| **Quarantine** | Untrusted owner, sensitive data | Block risky actions, require approval to exit |
| **Archive** | Resource retired yet retained | Retention, archive access rules, legal holds |
| **Delete** | Resource legitimately eligible for destruction | Verify retention/hold, confirm authority |
| **Investigation** | Owner indeterminate due to PIP failure | Never guess-assign |

### 8.2. Controlled transfer

~~~mermaid
sequenceDiagram
    participant M as Authorized manager
    participant E as Recovery API / PEP
    participant P as PDP
    participant S as Resource + ownership store
    participant A as Audit
    participant C as Cache / Search

    M->>E: POST recovery request
    E->>S: Load resource, tenant, owner state, version
    S-->>E: Trusted metadata
    E->>P: authorize owner.recover
    P-->>E: PERMIT / DENY / INDETERMINATE
    alt PERMIT + approved successor
        E->>S: Conditional ownership transfer
        S-->>E: committed or conflict
        E->>A: old/new owner, actor, outcome
        E->>C: invalidate/reconcile revisions
    else no valid authorization
        E->>A: blocked and reason
    end
    E-->>M: Actual result
~~~

A **PERMIT for transfer** does not prove the transfer committed. If the DB returns conflict, audit logs must record conflict; if caches are not yet synced, never claim ownership is active across all enforcement points.

### 8.3. Break-glass is not arbitrary bypass

When a resource lacks any valid owner, an organization may maintain an **emergency recovery** mechanism for an authorized team. It must still require:

- Permission scoped to the exact tenant and resource type.
- Explicit reason, approval, or defined emergency trigger.
- Strong authentication, time limits, accountability, and independent auditing.
- Restricted content access when only ownership needs changing.
- Post-action review.

**Break-glass is a separate controlled policy path**, not arbitrary skipping of authorization.

## 9. SQL to detect orphan candidates from authoritative data

For illustration, assume the application has **one user owner** per document and requires an owner when active.

~~~text
documents(
  id, tenant_id, owner_user_id,
  owner_required, lifecycle_status, version
)

tenant_users(
  tenant_id, user_id, status
)
~~~

**tenant_users** represents user membership in the tenant. **`status = active`** is the eligibility rule here. Another product might let temporarily suspended owners retain responsibility; adjust the definition rather than copying this active rule verbatim.

~~~sql
SELECT
    d.id,
    d.tenant_id,
    d.owner_user_id,
    d.version,
    CASE
      WHEN d.owner_user_id IS NULL
        THEN 'unassigned'
      WHEN m.user_id IS NULL
        THEN 'owner_membership_missing'
      WHEN m.status <> 'active'
        THEN 'owner_ineligible'
      ELSE 'healthy'
    END AS ownership_state
FROM documents AS d
LEFT JOIN tenant_users AS m
  ON m.tenant_id = d.tenant_id
 AND m.user_id = d.owner_user_id
WHERE d.owner_required = TRUE
  AND d.lifecycle_status = 'active'
  AND (
    d.owner_user_id IS NULL
    OR m.user_id IS NULL
    OR m.status <> 'active'
  )
ORDER BY d.tenant_id, d.id;
~~~

**Meaning:** This query lists **candidates for review or recovery** under the single-active-user-owner rule. It **grants no permissions**, modifies no owners, and cannot confirm a resource is truly orphaned if other owner kinds or special workflows apply.

### 9.1. Query limitations

- If group/service principals or co-owners are supported, check the **full set of valid owners**, not just `owner_user_id`.
- Missing membership differs from a missing global user record; this query does not distinguish them.
- Offboarding tenants, pending transfers, or archived items may alter `ownerRequired` rules.
- Statuses can change concurrently; a scan reflects one snapshot, not commit-time authorization.
- Never log document content when inventorying orphans.
- If the PIP times out, the query fails, or results are incomplete, report **scan incomplete** rather than treating an empty list as zero orphans.

### 9.2. Checking multi-owner resources

With a **resource_owners** table, a sound metric asks:

~~~text
eligibleOwnerCount(resource) =
  count of distinct principals
  holding an active owner relationship,
  matching tenant/resource,
  matching subject type,
  where principal/group/service meets policy eligibility,
  not expired/revoked.
~~~

Invariant: **`eligibleOwnerCount >= minRequiredOwners`** while the resource is active.

`COUNT(*)` rows is insufficient: an owner group may be deleted, two tuples may reference the same principal, or a user principal may be disabled. For group owners, define whether an empty group counts as valid for business purposes. An empty group may remain a meaningful legal/governance entity; never declare it orphaned until policy says so.

## 10. Safe owner updates: atomicity, concurrency, and the last-owner rule

A race condition:

~~~text
Initially: owners = {An, Binh}

Request A: An removes herself; sees Binh still owns -> OK.
Request B: Binh removes himself; sees An still owns -> OK.

Both commit:
  owners = {}
  => resource loses its last owner
~~~

If the application requires at least one owner at all times, **checking `COUNT` in application code before two separate transactions is insufficient**. Handle concurrency at commit time—via shared resource row locks, suitable transaction isolation, or designed data constraints.

### 10.1. Cannot remove the last owner

At the owner-mutation API:

1. Authenticate actor and verify **resource.owner.transfer/manage** permission.
2. Verify resource ID, real tenant, owner set, and status server-side.
3. Verify successor or remaining owners are eligible within the tenant.
4. Verify version, owner relation, and minimum owner count **inside a consistent transaction**.
5. Write changes and audit/outbox in the same transaction when possible.
6. Commit before returning success; on conflict, require reloading state.
7. Invalidate/reconcile permission caches, search indexes, group graphs, and affected tokens.

One approach is **binding every ownership-mutating transaction on a resource to a lock on that resource row** so two requests cannot both violate the last-owner invariant. Never rely solely on unique constraints; uniqueness prevents duplicates, yet **does not prevent zero owners**.

### 10.2. PostgreSQL single-owner transfer example

Assume a **single user owner** where the new owner must be active in the exact tenant. This illustrates a **controlled mutation**, not a complete authorization mechanism:

~~~sql
BEGIN;

-- Step 1: server already authenticated actor and checked recover/transfer;
-- to prevent concurrent revocation races, verify permission state
-- inside a matching transactional/sync domain, not just a stale PERMIT.

-- $1: resource_id
-- $2: verified real tenant_id
-- $3: expected_owner_user_id (may be NULL)
-- $4: validated proposed_new_owner_user_id
-- $5: expected_resource_version

SELECT id, owner_user_id, version
FROM documents
WHERE id = $1 AND tenant_id = $2
FOR UPDATE;

-- Application must check row exists and version/expected owner match.
-- Otherwise, ROLLBACK.

SELECT user_id
FROM tenant_users
WHERE tenant_id = $2
  AND user_id = $4
  AND status = 'active'
FOR SHARE;

-- If successor invalid: ROLLBACK.

UPDATE documents
SET owner_user_id = $4,
    version = version + 1
WHERE id = $1
  AND tenant_id = $2
  AND owner_user_id IS NOT DISTINCT FROM $3
  AND version = $5
RETURNING id, tenant_id, owner_user_id, version;

-- Must check UPDATE returned exactly 1 row.
-- If 0 rows: ROLLBACK, never log success.

INSERT INTO audit_outbox (
    event_id, event_type, resource_id, tenant_id,
    created_at
) VALUES (
    gen_random_uuid(), 'document_owner_transferred',
    $1, $2, CURRENT_TIMESTAMP
);

-- Minimal example: production also needs actor, old/new owner,
-- approval, requestId, revision, policyVersion, reason, schemaVersion.
COMMIT;
~~~

**Additions required before production use:**

- Do not assume `SELECT ... FOR SHARE` on membership blocks all status mutations as desired; transactions and offboarding operations must share a consistent locking/versioning protocol.
- If the actor received `PERMIT` from roles/relationships in another database, a `documents` transaction **does not solve TOCTOU on that grant**.
- If the current owner was hard-deleted and the ID no longer exists, still evaluate the recovery workflow; client-sent `expectedOwner` is never authorization evidence.
- Multi-owner or group-owner models require a different algorithm and schema; this statement fits only single-user-owner models.
- Outbox inserts must live **in the same transaction**; report success only after commit and define event delivery semantics clearly.
- Never drop legal holds or bypass retention when changing owner.

### 10.3. Foreign keys and unique constraints

Database invariants can protect parts of the model:

~~~sql
-- Illustrative structural example, not a complete migration.
-- Requires UNIQUE(tenant_id, user_id) on tenant_users.
ALTER TABLE documents
ADD CONSTRAINT owner_same_tenant_ref
FOREIGN KEY (tenant_id, owner_user_id)
REFERENCES tenant_users (tenant_id, user_id);
~~~

Foreign keys help reject nonexistent or cross-tenant references. However:

- If `owner_user_id` allows NULL, an FK **does not require an owner to exist**.
- FKs do not prove **`status='active'`**.
- FKs do not prove the subject is permitted to own or that the relation is unexpired.
- Hard-deleting memberships can be blocked by FKs; design offboarding/soft deletes appropriately.
- With multi-owner tables, preserving **at least one valid owner** needs business/transaction logic, not just foreign keys.

Treat FKs as **one integrity layer**, not a replacement for server-side authorization.

## 11. TypeScript: evaluating owner state from trusted evidence

The following code separates:

- **Owner state**: classifies owner status.
- **Authorization decision**: evaluates the specific action, including independent grants and recovery permissions.
- **Enforcement**: PEP executes only on a request-bound PERMIT.

Owner/resource fields are assumed to come from server-controlled repositories/PIPs.

### 11.1. Data model

~~~typescript
type Decision =
  | "PERMIT"
  | "DENY"
  | "NOT_APPLICABLE"
  | "INDETERMINATE";

type OwnerState =
  | "healthy"
  | "unassigned"
  | "dangling"
  | "inactive"
  | "outside_tenant"
  | "unknown";

type Evidence<T> =
  | { kind: "known"; value: T }
  | { kind: "unavailable" };

type Principal = {
  id: string;
  active: boolean;
  activeTenantId: string;
};

type Resource = {
  id: string;
  tenantId: string;
  type: "document";
  ownerRequired: boolean;
  ownerUserId: string | null;
  lifecycle: "active" | "quarantined" | "archived";
  legalHold: boolean;
  version: number;
};

type OwnerRecord = {
  id: string;
  active: boolean;
  tenantMembershipActive: boolean;
};

type Context = {
  approvedRecovery: boolean;
  mfaVerified: boolean;
};

type AuthorizationEvidence = {
  // Values must be produced by PDP/server adapters.
  directReadGrant: Evidence<boolean>;
  ownerReadAllowedByPolicy: Evidence<boolean>;
  recoveryGrant: Evidence<boolean>;
};

type Input = {
  principal: Principal;
  resource: Resource;
  owner: Evidence<OwnerRecord | null>;
  authz: AuthorizationEvidence;
  context: Context;
};
~~~

### 11.2. Classifying orphans

~~~typescript
function classifyOwner(input: Input): OwnerState {
  const { resource, owner } = input;

  if (!resource.ownerRequired) {
    // Resource does not require an individual owner.
    // Healthy here means only no violation of this invariant.
    return "healthy";
  }

  if (resource.ownerUserId === null) return "unassigned";
  if (owner.kind === "unavailable") return "unknown";

  const record = owner.value;
  if (record === null || record.id !== resource.ownerUserId) {
    return "dangling";
  }
  if (!record.active) return "inactive";
  if (!record.tenantMembershipActive) return "outside_tenant";
  return "healthy";
}
~~~

**This function does not distinguish temporary suspension from permanent offboarding.** That is a deliberate simplification. Production policies may keep a separate status and avoid marking resources orphaned during a short suspension.

### 11.3. Never turn owner state into an access bypass

~~~typescript
function knownTrue(value: Evidence<boolean>): boolean {
  return value.kind === "known" && value.value === true;
}

function authorize(
  input: Input,
  action: "document.read" | "document.recover_owner"
): Decision {
  const { principal, resource, authz, context } = input;

  if (!principal.active) return "DENY";
  if (resource.lifecycle === "archived") return "DENY";

  // Never use client-asserted tenant.
  if (principal.activeTenantId !== resource.tenantId) return "DENY";

  const ownerState = classifyOwner(input);
  if (ownerState === "unknown") return "INDETERMINATE";

  if (action === "document.recover_owner") {
    // Recovery applies only to resources confirmed needing recovery;
    // normal transfers must use dedicated transfer permissions/workflows.
    if (ownerState === "healthy") return "DENY";
    // Recovery permission is independent of owner; requires approval + MFA.
    if (authz.recoveryGrant.kind === "unavailable") {
      return "INDETERMINATE";
    }
    if (!knownTrue(authz.recoveryGrant)) return "DENY";
    if (!context.approvedRecovery || !context.mfaVerified) {
      return "DENY";
    }
    // Outside this example, validate successor and transaction.
    return "PERMIT";
  }

  // Document read never implies owner recovery.
  if (resource.lifecycle === "quarantined") return "DENY";

  if (
    authz.directReadGrant.kind === "unavailable" ||
    authz.ownerReadAllowedByPolicy.kind === "unavailable"
  ) return "INDETERMINATE";

  // An independent grant may allow reading even if orphaned,
  // if application policy permits and no other DENY applies.
  if (knownTrue(authz.directReadGrant)) return "PERMIT";

  if (
    ownerState === "healthy" &&
    resource.ownerUserId === principal.id &&
    knownTrue(authz.ownerReadAllowedByPolicy)
  ) {
    return "PERMIT";
  }

  return "NOT_APPLICABLE";
}
~~~

**Conditions of the example:**

1. Principal, tenant, resource, and owner must come from trusted sources. Client JSON **`ownerUserId`** must never be treated as authoritative metadata.
2. Recovery grant is a separate permission **on the exact resource/tenant**, not a client-created boolean. The illustrative function expresses semantics without proving grant validity by itself.
3. Production policies may enforce **explicit DENY, legal hold, classification, role bindings, field-level permissions, or other context** even when `directReadGrant=true`. PDP/adapters must combine these before returning PERMIT.
4. **`resource.ownerRequired=false`** classifies as `healthy` only for the mandatory-owner invariant; it **creates no owner grant** because `ownerUserId` is still checked for owner-based reads.
5. The sample omits approval storage, quotas, grant expirations, other disabled-account checks, and transfer races.
6. **Unknown owner state** yields `INDETERMINATE`; for actions requiring owner when data is missing, the PEP must fail closed.
7. If recovery must operate even when owner lookups fail, define an **authoritative independent recovery policy and data source** rather than changing the example to "unknown owner auto-PERMITs". That path still needs strict scoping, approvals, and audits.
8. For archived/quarantined documents, define allowed actions clearly. The example allows recovery while quarantined, not while archived.
9. **`legalHold`** forbids deletion; the example omits a delete action. Adding delete requires enforcing `legalHold` on the execution path.
10. Not directly applicable to multi-owner/group/service owners; use corresponding eligibility algorithms.

### 11.4. PEP and transactions are separate responsibilities

~~~typescript
type RecoveryRequest = {
  resourceId: string;
  nextOwnerUserId: string;
  expectedVersion: number;
};

interface RecoveryServices {
  loadTrustedInput(
    actor: Principal,
    resourceId: string
  ): Promise<Input>;

  isEligibleSuccessor(
    newOwnerId: string,
    tenantId: string
  ): Promise<boolean>;

  transferOwnerAtomically(
    actorId: string,
    resourceId: string,
    tenantId: string,
    nextOwnerId: string,
    expectedVersion: number
  ): Promise<"committed" | "conflict">;
}

async function recoverOwner(
  actor: Principal,
  req: RecoveryRequest,
  services: RecoveryServices
): Promise<"committed" | "conflict" | "denied"> {
  const input = await services.loadTrustedInput(actor, req.resourceId);
  if (input.principal.id !== actor.id ||
      input.resource.id !== req.resourceId) {
    return "denied";
  }

  if (authorize(input, "document.recover_owner") !== "PERMIT") {
    return "denied";
  }

  if (!await services.isEligibleSuccessor(
    req.nextOwnerUserId, input.resource.tenantId
  )) {
    return "denied";
  }

  return services.transferOwnerAtomically(
    actor.id,
    input.resource.id,
    input.resource.tenantId,
    req.nextOwnerUserId,
    req.expectedVersion
  );
}
~~~

**This is an illustrative contract.** Crucially, `transferOwnerAtomically` must re-verify required invariants/versions/approvals **at commit time** to prevent TOCTOU. Checking `isEligibleSuccessor` before the transaction is insufficient if the successor's membership can change immediately afterward.

The API must validate request payloads and actor permissions; the transaction must prevent modifying tenant/resource IDs from client data. Record `committed` in the audit log only once the transaction succeeds.

## 12. PEP, PDP, PIP, and PAP for orphan resources

| Component | Role |
| --- | --- |
| **PEP** | Blocks every action without a valid PERMIT; enforces quarantine/recovery states |
| **PDP** | Evaluates roles, grants, owner relations, scope, DENYs, ABAC, and separate recover permission |
| **PIP** | Supplies owner/tenant/resource metadata, memberships, statuses, graphs, and versions from trusted sources |
| **PAP** | Governs owner-eligibility policies, transfer permissions, approvals, break-glass, and deadlines |
| **Resource store** | Enforces owner/resource constraints, lifecycle states, versions, and transactions |
| **Audit/outbox** | Records changes, distinguishing authorization decisions from commits and propagation |
| **Reconciler** | Detects/reconciles orphan candidates and recovery status |

**Never treat `owner=null` as a reason to disable authorization middleware.** Even an endpoint dedicated solely to fixing owners is a sensitive action requiring its own permission.

### 12.1. An orphaned resource does not mean every request is blocked

For example, an orphaned document with a valid viewer ACL:

~~~text
principal usr-reader:
  document.read via active ACL -> may PERMIT per policy
  document.owner.transfer      -> DENY

principal usr-recovery:
  document.owner.recover in tenant north -> may PERMIT with approval
  document.read_content                  -> may DENY per field/data policy
~~~

Authorize per **action and object**, not via an **`isOrphan`** flag granting access across the board.

## 13. Caches, indexes, tokens, and leftover permissions

After an owner is disabled/revoked:

- **PDP cache** may still hold an owner-derived PERMIT.
- **Search index** may retain old owner IDs or ACLs, surfacing documents out of scope.
- **JWTs/claims** may contain login-time owner/grant claims that are now stale.
- **Saved exports/signed URLs** may remain active until TTL expiry.
- **Background jobs** may run on behalf of a user who lost access.
- **Webhooks/notifications** may send metadata about old owners to out-of-scope recipients.

A simple cache key:

~~~text
cache["doc-81"] = PERMIT
~~~

is unsafe because it omits principal, action, tenant, version, and context. Bind keys to the attributes influencing the decision, for example:

~~~text
principalId, action, resourceId, tenantId,
ownerRelationVersion, membershipVersion,
policyVersion, resourceVersion, authzEpoch,
relevantContext, delegatedScope
~~~

**Even a proper cache key needs invalidation or revalidation.** When permissions are revoked, stale entries must expire within the system's published latency commitment.

### 13.1. Revoking owner grants does not mean revoking all access

Post-transfer, the old owner may remain a viewer via a group or direct ACL. If policy mandates zero remaining access, revoke **every effective grant path** involved, not merely `owner_id`.

Conversely, the new owner does not gain every action if the owner relation only yields specific permissions in the model.

### 13.2. Jobs and service principals

A backup/export job may be queued while the old owner was valid. Before execution, the owner is revoked or the tenant closes. A worker holding broad technical privileges must not substitute for the user's effective permissions.

Pick an explicitly defined model:

- **Reauthorize at execution:** recheck the initiator's permissions and current resource state before executing.
- **Delegated authorization:** rely on a finalized delegation with bounded scope, expiry, and revocation.
- **System lifecycle job:** an independent operational action with its own system permissions that never exports data to unauthorized users.

A technical job may continue archiving to satisfy retention without using that as an excuse to deliver sensitive data to someone who left the tenant.

## 14. Detecting orphans and periodic reconciliation

Not every orphan surfaces immediately in live requests. Rarely accessed resources, slow ownership-graph updates, or legacy migrations can leave resources orphaned for months.

A **reconciler** can:

1. Query resources of types marked **`ownerRequired`**.
2. Read owner/relationships from authoritative sources, distinguishing **unowned** from **unable to query owner**.
3. Check each subject for tenant, status, owner kind, relation, expiration, and eligibility.
4. Count valid owners per policy.
5. Classify as `healthy`, `candidate_orphan`, `unknown`, `pending_transfer`, or `quarantined`.
6. Cross-check other active owner grants, resource lifecycle, legal holds, and tenant status.
7. Emit **findings** carrying request/run ID, data versions, and risk level; avoid auto-fixing without proper authority.
8. Route into an approved recovery workflow or quarantine per rules.
9. Reconcile again post-transfer; close findings only after verifying the new invariant.

~~~mermaid
flowchart TD
    A["Reconciler runs on schedule/event"] --> B["Read resource + owner source"]
    B --> C{"Data complete and trustworthy?"}
    C -->|"No"| U["UNKNOWN: retry + alert"]
    C -->|"Yes"| D["Evaluate owner eligibility"]
    D --> E{"Sufficient valid owners?"}
    E -->|"Yes"| H["HEALTHY or valid lifecycle state"]
    E -->|"No"| F["Candidate orphan + risk classification"]
    F --> G{"Auto-remediation permitted by policy?"}
    G -->|"No"| I["Approval / quarantine / review"]
    G -->|"Yes"| J["Scoped recovery workflow"]
    I --> K["Audit + track SLA"]
    J --> K
    K --> L["Re-read post-commit, verify invariant"]
~~~

**Never remediate with a super-privileged database account bypassing the permission model.** Inventory workers may hold broader **metadata-inspection** rights than ordinary users, yet **transfer/delete/quarantine** steps must be authenticated, bounded, audited actions.

### 14.1. Idempotency and duplicate findings

An `owner.revoke` event may be delivered multiple times. Never create multiple new owners per retry; use **`eventId`**, `resourceId`, `expectedVersion`, idempotency keys, or unique constraints. Distinguish:

- **Finding detected:** orphan signal observed.
- **Recovery requested:** workflow opened.
- **Recovery approved:** approved.
- **Transfer committed:** database persisted new owner.
- **Authorization propagation verified:** new/old permission paths updated within SLA.
- **Finding resolved:** invariant verified in live state.

A **202 Accepted** response creating a recovery job **does not mean ownership has been recovered**.

## 15. Ownership auditing and privacy

Audits must help answer:

- Who was the actor? Which user/service? Was there an effective principal being represented?
- Which resource, in which tenant, with what legal hold or retention?
- Who/what subject kind were the old and new owners, and at which versions?
- Was the action **assign, transfer, recover, revoke, quarantine, or delete**?
- Under which policy and approval was the principal authorized?
- Did the transaction commit? How far have caches/PDPs/searches synchronized?
- Why was the resource flagged as orphan or unknown?

Example:

~~~json
{
  "eventId": "audit-own-917",
  "requestId": "req-282",
  "occurredAt": "2026-11-28T10:40:00Z",
  "actorPrincipalId": "usr-recovery-admin",
  "action": "document.recover_owner",
  "resourceId": "doc-81",
  "resourceTenantId": "north",
  "oldOwnerReference": "user:usr-deactivated",
  "newOwnerReference": "user:usr-successor",
  "ownershipStateBefore": "owner_inactive",
  "ownershipStateAfter": "healthy",
  "policyVersion": "ownership-policy-v8",
  "approvalReference": "approval-29",
  "authorizationDecision": "PERMIT",
  "enforcementOutcome": "allowed",
  "executionOutcome": "committed",
  "resourceVersionAfter": 31,
  "propagationStatus": "pending"
}
~~~

This is illustrative metadata, not a universal log schema. If the transaction did not commit, **never log outcome as `committed`**. If caches remain unverified, **`propagationStatus=pending`** is far more honest than `"completed globally"`.

**Never log sensitive resource data** (document content, salaries, tokens, API keys, private keys) merely to explain ownership. Audit logs can reveal org charts and user/group identities, so audit read access needs tenant isolation and sensible retention.

### 15.1. Key metrics

| Metric | Tracks |
| --- | --- |
| **orphan_candidates_total** | Resources showing owner loss by type/tenant |
| **orphan_unknown_total** | Unassessable resources due to source error/incomplete snapshot |
| **orphan_age_seconds** | Time from detection to recovery |
| **ownership_transfer_conflicts_total** | Version/race conflicts during owner transfer |
| **owner_last_removal_denied_total** | Blocked attempts to remove last owner |
| **orphan_recovery_requests_total** | Recovery workflows opened |
| **orphan_recovery_committed_total** | Actually committed transfers/recoveries |
| **owner_ineligible_total** | Owners failing policy eligibility |
| **ownership_policy_errors_total** | PDP/PIP authorization evaluation failures |
| **owner_revocation_propagation_lag_seconds** | Delay until ownership changes reach enforcement points |
| **orphaned_sensitive_resources_total** | Sensitive resources awaiting stewardship |
| **quarantined_resource_age_seconds** | Duration resources remain quarantined |

Avoid putting individual `resourceId`s, `userId`s, or document titles into standard metric labels, as that causes high cardinality and metadata leakage. Details belong in controlled audit/incident stores.

### 15.2. Alerts are not automatically bugs

A spike in `owner_inactive` may stem from mass offboarding, new policies, migrations, or a data bug. Correlate **versions, tenants, resource types, event timestamps, and PIP data**. Avoid auto-assigning ownership to random users just to clear dashboard alerts.

## 16. Orphan resource test matrix

Hypothetical application setup:

- Tenants **north** and **south**.
- Document **doc-81** in north requires an active north user owner.
- User **An** is current owner of doc-81; **Binh** is viewer; **Chi** is recovery admin authorized for recovery in north.
- **doc-99** belongs to south.
- Object-level reads and recovery permissions are tested independently.
- Features soft deletes, approval workflows, PDP caches, search indexes, async jobs, and auditing.

| Case | Expected outcome |
| --- | --- |
| Owner An active, valid north membership | Owner state healthy |
| `owner_user_id=null` on owner-required resource | Orphan candidate: unassigned |
| `owner_user_id` points to nonexistent record | Dangling candidate; refuse owner grant |
| Owner An disabled | Owner-derived actions do not auto-PERMIT; state per policy |
| Owner has account yet left tenant north | No owner rights in north; trigger appropriate recovery |
| Owner temporarily suspended and policy retains responsibility | Do not auto-reassign prematurely |
| Resource ownerless by design | Do not mark orphaned merely because null |
| Two owners, one leaves tenant | Not orphaned if sufficient valid owners remain |
| Two owner rows for the same principal | Do not count as two independent owners if distinct owners required |
| Owner is an existing group with zero members | Handle per empty-group and accountability definition |
| Owner is a retired service | Check lifecycle/reassignment; never reuse old credentials |
| User An has owner ID while north membership revoked | Do not ALLOW merely because `ownerUserId` matches |
| Viewer Binh reads doc-81 while owner missing | May read if independent viewer ACL and policy permit |
| Viewer Binh tries transferring owner to himself | DENY |
| Chi recovers truly orphaned doc-81 with approval + MFA | May PERMIT; transaction decides committed |
| Chi recovers document with healthy owner | DENY under dedicated recovery permission; normal transfer uses another workflow |
| Chi recovers doc-99 in south | DENY |
| Client sends `ownerId=currentUser` in payload | Must not mint owner grant |
| Client alters `tenantId` in URL or body | Server uses real tenant; no cross-tenant access |
| Client adds `isOwner=true` in request | Must not make PDP grant access |
| PIP timeout checking owner | INDETERMINATE / fail closed |
| Reconciler receives incomplete snapshot | Unknown/retry, never conclude orphaned or healthy |
| Recovery chooses out-of-tenant successor | Must not commit |
| Successor disabled before commit | Consistent transaction/workflow blocks transfer |
| Two owners concurrently self-remove | Zero-owner invariant must be preserved |
| Two recovery requests share `expectedVersion` | One appropriate commit; conflicting request handled properly |
| Transfer commits while outbox insert fails | Transaction rolls back; never report committed |
| Transfer commits while search event lags | Track pending/invalidation and SLA |
| Policy flips `ownerRequired` from false to true | Reclassify and open review, do not auto-assign owner |
| Resource under legal hold; user requests delete due to orphan | DENY without permission / violating legal hold |
| Global admin lacks tenant recovery scope | Must not allow recovery by default |
| Break-glass triggered without reason/audit | Test detects and rejects per policy |
| Owner revoked while direct viewer grant persists | Effective permissions evaluated independently |
| Owner transferred while stale token carries owner grant | Reject stale PERMIT past SLA |
| Signed download URL outlives revocation | Test TTL/revocation per contract |
| Export worker runs post-offboarding | Follows reauthorization/delegation policy |
| Main REST API blocks while GraphQL leaks raw owner data | Integration test catches bypass |
| Audit records committed owner transfer when DB rolls back | Test catches false audit outcome |
| Search/index still surfaces restricted resource post-transfer | Verify sync, projection, tenant, and ACLs |
| Tenant north closes while data remains on hold | Do not delete/move tenants against retention/approval |
| Recovery admin holds metadata-inspect only | Must not view sensitive contents |
| Archived resource | Do not use active-recovery flow when policy specifies otherwise |
| Schema migration leaves dangling references | Detect and reconcile; never open permissions |
| Reconciler replays same event | Idempotent; never triggers duplicate owner changes |

**Tests must execute against server APIs and data stores**, not merely check whether the "Change owner" button is hidden in the UI. Beyond HTTP responses, verify **owner sets, unchanged data on DENY, audits, caches, workflow states, and permission freshness**.

### 16.1. Testing the last-owner invariant

Suppose a project needs at least one valid owner:

~~~text
Initial:
  owners = {An, Binh}
  minRequiredOwners = 1

Concurrent:
  request A removes An
  request B removes Binh

Required:
  across all committed states, eligibleOwnerCount >= 1
  or resource transitions through a dedicated, consistently guarded
  special lifecycle workflow.
~~~

Never accept **`owners={}`** on an active resource if policy forbids it. Test with genuine concurrency, not merely two sequential cases.

### 16.2. Testing source and status

Ensure clear separation between:

- **no owner** confirmed by PIP;
- **no result** due to PIP timeout;
- **owner record exists** yet account inactive;
- **active owner** lacking permission for the specific action;
- **new owner took over** while cache stays stale.

Never collapse these states into one permissive boolean favoring ALLOW or auto-reassignment.

## 17. Case study: Workspace loses owner after offboarding

**Context:** A SaaS platform hosts tenants **atlas** and **nova**. Tenant `atlas` owns **workspace-payroll** containing salary reports and scheduled integrations.

- **An** is the sole owner of `workspace-payroll`.
- **Binh** is a viewer on several reports, lacking share or owner-change rights.
- **Chi** is tenant recovery manager for `atlas`, holding **`workspace.owner.recover`** yet forbidden from reading salary contents.
- **Dung** administers another project in `atlas` without recovery permission on `workspace-payroll`.
- **`svc-payroll`** is a service principal running scheduled report exports with specific delegated actions.
- An transfers to tenant `nova`; her account still exists while her `atlas` membership is revoked.
- The workspace still holds An's `ownerUserId`; search index and PDP cache have not updated yet.
- An export job queued by An is sitting in the queue from before revocation.
- The workspace has a legal hold and an unexpired signed download URL.
- Chi wants to transfer ownership to **Em**, who belongs to `atlas` yet lacks owner approval.
- Endpoint **`PATCH /workspace-payroll`** lets clients send **`ownerUserId`**.

**Questions:**

1. Is `workspace-payroll` an orphan candidate even though `ownerUserId` still holds a value?
2. Why must `ownerUserId=An` not continue granting access in `atlas`?
3. Can Binh keep reading reports he has viewer ACLs for? Can he change the owner?
4. Why does Dung lack recovery authority despite holding an admin role in another project?
5. May Chi read salary reports while executing recovery?
6. If Em lacks approval, can ownership be transferred immediately?
7. Can **`ownerUserId`** from the PATCH body serve as evidence the caller can change ownership?
8. How must signed URLs and export jobs be handled after An leaves `atlas`?
9. How does legal hold affect deleting the workspace?
10. If two concurrent recovery requests attempt to assign different owners, what protection is needed?
11. Why is assigning ownership to the "last editor" unsafe?
12. If the owner lookup service fails, should the reconciler assign a default owner?
13. Which audit events and milestones confirm recovery is complete?
14. Once Em becomes owner while Binh's viewer grant remains, do Binh's permissions vanish automatically?

**Suggested answers:**

1. **Yes**; under the model requiring active `atlas` membership, An lost eligibility—an orphan candidate despite the ID remaining.
2. Owner equality is insufficient; requires active principal, valid membership/grants in the right tenant, and current policy.
3. **May read** under independent viewer grant if no DENY applies and policy allows. **Cannot** change owner merely by having read access.
4. Admin in one project does not imply recovery permission on a workspace in another scope.
5. **Not by default**; recover/metadata-inspect permissions differ from `salary.read`.
6. **No** when approval is mandatory; requires successor eligibility and approval.
7. **No**; body is a proposed change input. Actor, tenant, resource, and permissions must be verified server-side.
8. Re-verify permissions at job execution or enforce properly bounded delegations; signed URLs follow their own TTL/revocation rather than vanishing automatically on owner change.
9. **Cannot delete** while legal hold remains active per policy; being orphaned never overrides retention.
10. Use transactions, versions, locking/conditional writes, and auditing; commit only while the successor remains valid.
11. The last editor might be a viewer, service, cross-tenant user, or unapproved; auto-assigning escalates privileges.
12. **No.** Unknown from PIP timeout must retry/fail closed rather than masquerading as confirmed unassigned.
13. Record finding, approval, decision, before/after owners, commit, graph/cache propagation, invariant readback, timestamp, and `requestId`.
14. **Not automatically**; viewer ACLs can remain valid. If offboarding intends complete cutoff, inspect and revoke all relevant grant paths per policy.

## 18. Implementation checklist

- [ ] Each resource type clearly defines `ownerRequired`, supported owner kinds, and minimum owner count.
- [ ] Owner is distinguished from creator, tenant owner, admin, custodian, and service principal.
- [ ] Never diagnose orphans solely from `ownerId=null`; check resource type, lifecycle, and policy.
- [ ] Verify owner ID, tenant, principal status, membership, relationship, and expiry from authoritative sources.
- [ ] Distinguish known missing from PIP unavailable and handle unknown fail-closed.
- [ ] Owner equality grants no permissions unless principal/action/tenant/context all hold.
- [ ] Never auto-assign ownership to `currentUser`, `lastEditor`, creator, or unauthorized admin.
- [ ] Separate recover/transfer/quarantine permissions from read/export/delete and bind to scope.
- [ ] Enforce approval workflows, successor validation, and MFA/break-glass when policy requires.
- [ ] Protect transfers and last-owner removals inside transactions/locking/versioning.
- [ ] Maintain processes for offboarding, tenant merge/split, and group/service-principal lifecycles.
- [ ] Orphans never void legal holds, retention, or data-governance obligations.
- [ ] Handle independent grants across RBAC, ACL, ABAC, ReBAC, groups, and delegations.
- [ ] Track caches, tokens, search, signed URLs, and workers upon ownership/revocation changes.
- [ ] Reconcilers track states, retries, idempotency, SLAs, and avoid guessing on unclear data.
- [ ] Audits distinguish authorization, commit, event propagation, and verified recovery.
- [ ] Test cross-tenant, concurrent last-owner, TOCTOU, ineligible owners, recovery bypasses, and batches/jobs.
- [ ] System resolves orphans under least privilege without relying on default super-admins.

## Key takeaways

**An orphan resource is not simply a row with a null `ownerId`; it is a resource lacking an eligible owner or accountable steward under that resource type's ownership policy.** Owners lose eligibility when users leave tenants, groups dissolve, service principals retire, or transfers fail mid-way. Systems must evaluate **principal, action, resource, context**, real tenant, owner relationship validity, and independent grants. **Lacking a valid owner never creates a new ALLOW**: enforce deny-by-default/fail-closed for unbacked actions while running approved recovery/quarantine, last-owner-safe transactions, auditing, and tests. Never assign ownership to an arbitrary person just to silence alerts; the goal is **restoring governance accountability without privilege escalation or data loss**.
