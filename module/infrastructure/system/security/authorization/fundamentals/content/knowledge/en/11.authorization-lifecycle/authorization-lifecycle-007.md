# Revoke Permission — Terminating Access Rights in the Authorization Lifecycle

## Learning Objectives

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, every authorization decision must evaluate **principal**, **action**, **resource**, and **context**. The **Revoke permission** lesson, in the **Authorization lifecycle** chapter, explains what must happen from the moment a permission is no longer needed until the system actually stops allowing that action.

After this lesson, you can:

1. Distinguish revoking a **grant**, **role assignment**, **group membership**, **tenant membership**, **role permission**, **delegated scope**, and **token/credential**.
2. Identify effective permissions that may persist across multiple RBAC, ABAC, direct ACL, resource hierarchy, and object-level sources.
3. Design a workflow with request, approval, change commit, propagation, verification, and auditing.
4. Handle caches, JWTs, sessions, service principals, asynchronous jobs, and direct resource download paths after revocation.
5. Write server-side security checks, describe TOCTOU risks, define revocation latency, and test abuse scenarios.

## 1. What Is Permission Revocation?

**Permission revocation** is the process of terminating or narrowing an existing permission grant so that a principal can no longer perform a given action on a defined resource or resource scope.

For example, user **usr-17** was granted **invoice.export** in tenant **org-a** to complete a project. When the project ends, an authorized manager revokes that export permission. The goal is that no valid request can continue using the **revoked grant** to export data.

~~~text
authorize(principal, action, resource, context)
     -> ALLOW | DENY

Before revocation: usr-17 + invoice.export + org-a/invoice-81 -> ALLOW
After revocation:  usr-17 + invoice.export + org-a/invoice-81 -> DENY
                   if no other valid granting path remains.
~~~

The condition on the last line is critical: **revoking one grant does not guarantee losing effective access**. The user might still be able to export via another role, group, or ACL.

**Authentication** identifies who the user/service is; **authorization** decides what they may do. A user may continue logging in and reading data after losing export access. Disabling the entire account is unnecessary to revoke a single action.

## 2. Identifying Exactly What Is Being Revoked

The word "permission" can refer to a defined permission or a grant relationship. These two are different.

| Operation | Example | Impact |
| --- | --- | --- |
| **Revoke direct grant** | Remove `document.delete` for `usr-17` on `doc-81` | Only one grant source on the exact resource |
| **Remove role assignment** | Remove `project_editor` from `usr-17` in project A | Loses permissions conferred by that assignment |
| **Remove group membership** | Remove user from `finance-export` | Loses permissions flowing through that group |
| **Change role definition** | Remove `invoice.export` from `finance_analyst` | Affects all principals holding that role |
| **Revoke ACL/inherited permission** | Remove ALLOW on parent folder | May affect entire child subtree |
| **Revoke tenant membership** | Remove user from `org-a` | Affects grants tied to tenant membership |
| **Revoke delegated consent** | Withdraw scopes for an app acting on user's behalf | Affects granted delegation |
| **Revoke service grant** | Remove `customer.write` from `sync-worker` | Narrows workload permissions |
| **Revoke credential/token** | Invalidate API key, refresh token, or session | Blocks one authentication method; other grants may persist |
| **Disable principal** | Lock user/service account | May block many actions per policy without necessarily deleting grants |

Revoking an **ALLOW** also differs from adding an **explicit DENY**. In deny-overrides policies, DENY can block all ALLOW sources, yet it does not replace managing the lifecycle of stale grants and may create a broader blast radius than intended.

So before acting, ask: **Revoke which action, for which principal, in which tenant and resource, from which grant source, effective as of when?**

## 3. Milestones in the Revocation Lifecycle

A grant can be modeled with these states:

~~~mermaid
stateDiagram-v2
    [*] --> Requested: Request permission
    Requested --> Approved: Approved
    Requested --> Rejected: Rejected
    Approved --> Active: Effective
    Active --> Expired: Reached expiry
    Active --> Suspended: Suspended
    Suspended --> Active: Reactivation approved
    Active --> Revoked: Revoked
    Suspended --> Revoked: Revoked
    Expired --> [*]
    Revoked --> [*]
    Rejected --> [*]
~~~

The diagram is illustrative; not every platform exposes every state. Distinguish **grant state at the source** from **permissions actually enforced at the PEP**.

A revocation typically passes through these milestones:

1. **Requested:** Revocation requested, not yet necessarily approved.
2. **Authorized/approved:** System verifies actor holds revoke authority in scope and obtains required approvals.
3. **Committed:** Grant/policy is updated in the authoritative data store.
4. **Propagated:** PDPs, PIPs, caches, or related services receive the change.
5. **Enforced/verified:** A check at the PEP proves requests no longer receive ALLOW within the target scope.

~~~mermaid
sequenceDiagram
    participant Admin as Manager
    participant PAP as PAP / Grant manager
    participant DB as Grant store
    participant EV as Event / Outbox
    participant PDP as PDP / PIP / Cache
    participant API as PEP / API

    Admin->>PAP: Request to revoke grant
    PAP->>PAP: Authenticate and authorize grant.revoke
    PAP->>DB: Commit revoke + audit
    DB-->>PAP: New grant version
    PAP->>EV: Reliably distribute change
    EV-->>PDP: Invalidate/sync
    API->>PDP: Check permission for new request
    PDP-->>API: DENY if no other ALLOW remains
    PAP-->>Admin: Actual workflow status
~~~

Never report "fully revoked" solely because the database status is **revoked**. Know which PEPs are using fresh data, which tokens remain valid, and whether another grant path still yields ALLOW.

**Effective timing** must be clearly defined: must requests starting after commit be blocked, or must mutations committing after revoke also be blocked? The second commitment requires stronger concurrency control.

## 4. Revoking One Source While Access Persists via Another

Suppose `usr-17` holds **invoice.export** in `org-a` via both a direct grant and a group.

~~~mermaid
flowchart TD
    U["usr-17"] --> D["Direct grant: invoice.export"]
    U --> G["Group finance-ops"]
    G --> R["Role finance_analyst"]
    R --> P["Permission invoice.export"]
    D --> A["Effective export permission"]
    P --> A
~~~

| Change | Direct Path | Group/Role | Effective Result |
| --- | --- | --- | --- |
| Not revoked | ALLOW | ALLOW | Can ALLOW |
| Revoke direct grant | Gone | ALLOW | Can still ALLOW |
| Remove from group | ALLOW | Gone | Can still ALLOW |
| Revoke both paths | Gone | Gone | DENY if no other path remains |
| Add explicit DENY | Varies | Varies | Depends on combining; deny-overrides blocks |

With RBAC and nested groups, preserve permission **provenance**: user → group → role → permission; user → direct ACL; user → tenant membership → role; or permissions inherited from parent resources.

### 4.1. Hierarchical Resources

A parent folder can grant read access to child documents. Removing a direct ACL on a child document does not guarantee DENY if the parent grant still applies. Conversely, revoking ALLOW at the parent can cut off access to thousands of documents.

Check inheritance semantics, inheritance boundaries, and moving resources to different parents. A reference link does not implicitly imply inheritance.

### 4.2. Tenant and Object Scope

Revoking **invoice.export** in tenant A must never delete valid grants in tenant B. Tenant A administrators must never modify grants belonging to B by swapping URL IDs.

Documents **doc-81** and **doc-82**, even in the same tenant, are separate objects. An object-scoped revocation targets only the exact object and permission source verified on the server.

### 4.3. ABAC and Principal Status

Even when a grant remains active, ABAC may deny because the account is disabled, resource is locked, classification changed, or time expired. When an account is reactivated, leftover grants can cause permissions to "resurrect".

Offboarding should therefore never just temporarily lock an account and skip reviewing residual grants. Manage **grant lifecycle** separately from **principal status**.

## 5. Who Is Allowed to Revoke Permissions?

Revocation is an **action requiring authorization**, such as **grant.revoke**, **permission.manage**, or the corresponding business action.

~~~http
POST /api/tenants/org-a/grants/grant-204/revoke HTTP/1.1
Authorization: Bearer <admin-access-token>
Content-Type: application/json

{"reason":"assignment_ended"}
~~~

The server must:

1. Authenticate the actor from a verified token/session, never accepting **isAdmin** from the body.
2. Load the grant by ID, verifying target principal, action, resource scope, and real tenant.
3. Verify the actor holds **grant.revoke** on the exact tenant and grant scope.
4. Enforce approval, SoD, or sensitive-identity protections as needed.
5. Record reason, actor, timestamp, version, and server-confirmed outcome.

**Revoke permission does not necessarily equal grant or policy.publish permission.** These can be separated so administrators cannot self-grant, self-approve, or erase trails.

An API allowing revocation of a credential does not necessarily allow modifying every permission of the service principal owning that credential.

## 6. Roles of PEP, PDP, PAP, and PIP

| Component | Responsibility in Revocation |
| --- | --- |
| **PAP / grant management** | Controls who can edit grants/policies, approvals, and version changes |
| **Grant/policy store** | Holds authoritative permission state, grant source, and history |
| **PIP** | Provides current membership, role, owner, ACL, tenant, and principal/resource status |
| **PDP** | Evaluates effective permissions per policy and attributes; deny by default |
| **PEP** | Checks decision and **blocks execution** when no valid PERMIT exists |

If the PDP already returns DENY yet the PEP still runs a read query or write operation, revocation fails despite accurate policy. If the PIP still serves a stale membership snapshot, the PDP may keep returning PERMIT.

When required permission data cannot be retrieved, apply **fail closed**. Never convert PDP/PIP failures or unknown states into ALLOW.

## 7. Revoking Roles, Groups, and Permission Definitions

Operations differ in blast radius:

| Operation | Impact | Must Check |
| --- | --- | --- |
| Remove a role assignment | Usually one principal in one scope | Does another role or ACL still grant the action? |
| Remove user from group | Permissions flowing through group | Nested groups or other groups still granting? |
| Remove permission from role definition | All members of the role affected | Will legitimate users/services break? |
| Remove document ACL | One object, possibly children | ALLOW from parent or another share? |
| Revoke tenant membership | Tenant-dependent permissions | Are there independent grants/delegations to handle? |
| Revoke delegated consent | App/tenant/user in delegation scope | Are issued tokens still valid? |

Before modifying permissions of a shared role, run **impact analysis** across affected principals, tenants, workloads, and operations. To revoke one user's permission, editing a global role is usually too broad.

## 8. Tokens, Sessions, and Credentials After Revocation

Self-contained JWTs can remain valid in **signature, issuer, audience, and expiration** after the database grant has been revoked. Distinguish **a token valid for authentication** from **permissions still effective under current policy**.

- Revoking a refresh token prevents minting new access tokens, yet does not automatically invalidate already-issued access tokens.
- Revoking an API key blocks one authentication method; if the principal holds other keys or workload identities, it can still authenticate.
- Logging out or locking a session does not automatically clean up account grants in roles/ACLs.
- Access tokens carrying stale role claims may still be accepted if APIs rely purely on claims without checking current permission state.

### 8.1. Strategies Supporting Revocation

| Strategy | Mechanism | Trade-off |
| --- | --- | --- |
| **Short-lived access tokens** | Old permissions expire when token expires | Window remains until expiry if PEP relies only on claims |
| **Online authorization** | Every sensitive request queries PDP/current grant store | Reduces revocation latency, increases dependency and latency |
| **Token introspection** | Checks token status at authoritative source | Must manage caching and availability |
| **Authorization epoch/version** | Compares token/decision version against current version | Requires sync and ensuring enforcement points know the new version |
| **Token denylist** | Blocks revoked token IDs | Requires list distribution and TTL management |
| **Event-driven invalidation** | Emits events for PEP/PDP to clear caches | Has propagation lag, lost events, requires reconciliation |

No single option fits all systems. For **delete**, **sensitive data export**, **identity management**, and **policy changes**, prefer checking current permission state with tighter revocation SLAs.

**Never claim permissions disappear immediately** if valid access tokens continue to be accepted without supplemental revocation checks.

## 9. Caches and Freshness of Permission Decisions

Applications may cache PERMITs to reduce PDP calls. Upon revocation, stale decisions must be controlled.

~~~text
Wrong:
    cache[resourceId] = PERMIT

Better-scoped key:
    cache[principalId, actor/delegatedScope, action,
          tenantId, resourceId, resourceVersion,
          policyVersion, relevantContext] = decision
~~~

Even a good key can hold a stale PERMIT during its TTL. Combine:

1. **Invalidation** by affected principal, grant, tenant, or resource set.
2. **Version/epoch** so PEPs reject stale decisions when policies/grants change.
3. **Bounded TTL** matching action sensitivity.
4. **Reliable event delivery with retries and reconciliation**, preventing a consumer that missed an event from retaining stale cache indefinitely.
5. **Fail closed** when required freshness cannot be verified.

Do not invalidate cache only on the main API while forgetting gateways, sidecars, other services, or backup PDPs.

If a nested group changes, a version solely on direct grants will not reflect all affected principals. Manage dependency graphs and invalidation scope appropriately.

## 10. Asynchronous Jobs, Service Principals, and Secondary Access Paths

A revoked permission can still be exercised through non-synchronous paths.

| Path | Risk | Control |
| --- | --- | --- |
| **Background job** | Job queued while permitted, executes post-revoke | Re-check permissions at runtime or use designed bounded delegation |
| **Delegated access** | Service keeps acting for user who lost rights | Check actor, effective user, scope, tenant, delegation status |
| **Pre-signed URL** | URL stays usable until expiry even after user ACL changed | TTL, suitable revocation capability, or routing through PEP |
| **Batch/GraphQL** | Side path skips per-object permission check | Verify every action and resource server-side |
| **Direct object storage** | API blocks yet storage still serves file | Control capabilities, buckets, and URL lifecycles |
| **Shared service account** | Old worker uses still-valid credentials | Separate workload principals, narrow grants, revoke credentials |

**Export job example:** A user creates a job while holding export permission, then gets revoked before the worker runs. If policy requires permission **at execution time**, the worker must re-check and deny. If the organization permits delegation locked at job creation, require delegation proof specifying action, tenant, resource, expiry, and revocation rules.

A **pre-signed URL** is a standalone access capability for its lifetime. Revoking a user role may not invalidate that URL; include these paths in revocation SLAs from design time.

## 11. Grant Model and Revocation Evidence

Example grant prior to revocation:

~~~json
{
  "grantId": "grant-204",
  "principalId": "usr-42",
  "tenantId": "north",
  "action": "document.read",
  "resourceScope": "document:doc-70",
  "sourceType": "direct",
  "status": "active",
  "version": 4,
  "grantedAt": "2026-11-01T09:00:00Z",
  "expiresAt": null
}
~~~

Record after revocation may look like:

~~~json
{
  "grantId": "grant-204",
  "principalId": "usr-42",
  "tenantId": "north",
  "action": "document.read",
  "resourceScope": "document:doc-70",
  "status": "revoked",
  "version": 5,
  "revokedAt": "2026-11-28T10:00:00Z",
  "revokedBy": "usr-security-admin",
  "revocationReason": "assignment_ended"
}
~~~

These JSON blocks describe **authoritative server data** only. Clients must never send actor, tenant, version, or self-declared status to alter out-of-scope permissions.

Do not erase all traces of a grant upon revocation: audits must prove **who was granted what, when, and who revoked it**. Use a `revoked` status plus append-only audits, or a controlled event-sourced architecture.

## 12. PostgreSQL Example: Conditional Revoke and Outbox

Suppose **authorization_grants** has id, status, version, revoked_at, revoked_by alongside principal, tenant, action, and scope. **authorization_events** stores audits; **authorization_outbox** stores events to update caches/PDPs.

The SQL below illustrates the **commit step**. Before running it, the server must **authenticate the actor** and **verify `grant.revoke` permission on the real grant**, never relying on client-supplied tenant IDs.

~~~sql
BEGIN;

-- $1: grant_id
-- $2: expected_version
-- $3: verified_actor_principal_id

UPDATE authorization_grants AS g
SET
    status = 'revoked',
    version = g.version + 1,
    revoked_at = CURRENT_TIMESTAMP,
    revoked_by = $3
WHERE g.id = $1
  AND g.version = $2
  AND g.status = 'active'
RETURNING
    g.id, g.principal_id, g.tenant_id,
    g.action, g.resource_scope, g.version;

-- Application MUST verify UPDATE returned exactly one row.
-- If no row: ROLLBACK; do not report success.

INSERT INTO authorization_events (
    grant_id, actor_principal_id, event_type, created_at
)
VALUES ($1, $3, 'grant_revoked', CURRENT_TIMESTAMP);

INSERT INTO authorization_outbox (
    aggregate_id, event_type, created_at
)
VALUES ($1, 'authorization_grant_revoked', CURRENT_TIMESTAMP);

COMMIT;
~~~

**Implementation notes:**

- If UPDATE or INSERT into audit/outbox fails, the transaction must ROLLBACK. An already-revoked grant should be handled idempotently per API contract, never re-granting access.
- The SQL example **does not yet check** that the actor holds **grant.revoke**, nor show locking/transactions protecting concurrently changing governance conditions; real systems must include that.
- Outbox prevents the failure mode where a grant commits yet the process crashes before emitting events. Consumers must retry, deduplicate, and reconcile.
- Events must bind to trusted grant/version/scope. If a role/group change affects many principals, invalidating one grant ID alone is insufficient.
- Audit records store only necessary metadata; never log credentials or sensitive data.

## 13. TypeScript Example: Distinguishing Revoked Grants from Effective Permissions

The function below assumes the server has materialized grants (including role/group/ACL permissions) **for the exact principal and object**. It illustrates ignoring revoked grants; it does not imply implementing a complete RBAC/ABAC engine.

~~~typescript
type Action = "document.read" | "document.update" | "document.delete";

type Principal = {
  id: string;
  status: "active" | "disabled";
  activeTenantId: string;
};

type Resource = {
  id: string;
  tenantId: string;
  deleted: boolean;
};

type Membership = {
  principalId: string;
  tenantId: string;
  active: boolean;
};

type Grant = {
  id: string;
  principalId: string;
  action: Action;
  tenantId: string;
  resourceId: string;
  status: "active" | "revoked";
  expiresAtMs: number | null;
  source: "direct" | "role" | "group" | "object_acl";
};

function isGrantEffective(
  grant: Grant,
  principal: Principal,
  action: Action,
  resource: Resource,
  nowMs: number
): boolean {
  return (
    grant.status === "active" &&
    (grant.expiresAtMs === null || grant.expiresAtMs > nowMs) &&
    grant.principalId === principal.id &&
    grant.action === action &&
    grant.tenantId === resource.tenantId &&
    grant.resourceId === resource.id
  );
}

function authorizeWithMaterializedGrants(
  principal: Principal,
  action: Action,
  resource: Resource,
  membership: Membership | null,
  grants: readonly Grant[],
  nowMs: number
): boolean {
  if (principal.status !== "active" || resource.deleted) return false;
  if (principal.activeTenantId !== resource.tenantId) return false;
  if (
    !membership?.active ||
    membership.principalId !== principal.id ||
    membership.tenantId !== resource.tenantId
  ) return false;

  return grants.some(grant =>
    isGrantEffective(grant, principal, action, resource, nowMs)
  );
}
~~~

**Limitation:** This code returns ALLOW upon finding one active grant, without evaluating **explicit DENY**, ABAC conditions, policy combining, hierarchical inheritance, delegation, or snapshot versions. Production systems must use a complete decision engine; never bypass restrictive rules because a materialized grant says ALLOW.

If **grant-A** is revoked while **grant-B** remains active, the function can still return true. This is an important illustration of **not equating revoking one grant with losing effective access**.

The **grants**, **membership**, **principal**, and **resource** objects must be constructed or retrieved by a trusted server/PIP, never taken directly from the request body.

## 14. TOCTOU Risk During Concurrent Revocation

A classic race condition:

1. Request R checks permissions and receives **ALLOW**.
2. Administrator revokes the grant; the revoke transaction commits.
3. Request R proceeds to delete/update using the stale decision.

That is **time-of-check to time-of-use (TOCTOU)**. Mitigations depend on consistency requirements:

| Requirement | Approach | Limitation |
| --- | --- | --- |
| Bounded revocation lag | Short TTL, event invalidation, monitoring | Window remains where in-flight requests get ALLOW |
| Check right before mutation | Query current grant + conditional write | Still must handle races with revokes and indirect grants |
| Serialize revokes with sensitive actions | Transactions/isolation/consistent lock ordering | Performance cost and deadlock risk |
| Version binding | Verify authorization epoch and resource version at commit | Requires trusted, synchronized version source |

**Calling the PDP a second time does not solve every race by itself.** If revocation can still occur between check and write commit, use transaction/coordination mechanisms matching the commitment.

Distinguish two SLAs: "requests starting after revoke commits must DENY" vs. "all mutations committing after revoke must DENY." The second SLA is stronger, especially when authorization spans multiple databases and services.

## 15. Cross-System Revocation Workflow

Offboarding or tenant-wide revocation can involve identity providers, API gateways, applications, object storage, CI/CD, secrets managers, and partners.

Maintain an inventory, stratify by risk, execute against each authoritative source, and track status per system:

~~~text
requested -> authorized -> committed_local -> propagating
          -> verified_complete
          or -> partially_applied / failed_requires_action
~~~

Never assume all systems share a single transaction. If one step fails, show **pending** or **partial** with retries and alerts; never report full completion.

For sensitive permissions, temporary blocking at the PEP/gateway may be needed while downstream systems confirm revocation, but that measure must also have clear policy and scope.

### 15.1. Service Principals and Workload Replicas

Revoking a service's grant is insufficient if instances still hold credentials/tokens, or if the service inherits broad roles via another group. Check:

- Principal/workload owner across production and staging environments.
- All tokens and credentials that might still be valid.
- Running jobs and queue consumers using that principal.
- Tenant/action/resource scopes and indirect grant paths.
- Service actor and effective user if acting on a user's behalf.

Never allow a broad-privilege worker to use its own privileges on behalf of a user who lost rights without a valid delegated scope; that creates a **confused deputy** risk.

## 16. Auditing and Completion Criteria

A revocation record should contain:

| Field | Example | Purpose |
| --- | --- | --- |
| requestId | revoke-918 | Correlate logs across systems |
| actorPrincipalId | usr-security-admin | Who performed it |
| targetPrincipalId | usr-42 | Whose permissions changed |
| grantId/source | grant-204/direct | Which source was revoked |
| tenantId | north | Tenant scope |
| action/resourceScope | document.read/doc-70 | Permission scope |
| authorizationDecision | PERMIT | Was actor authorized to revoke |
| changeOutcome | committed | Source update result |
| propagationOutcome | acknowledged/pending | Synchronization status |
| verifiedOutcome | DENY/still-ALLOW/unknown | Checked effective permission |
| policyVersion/grantVersion | v18/5 | Version traceability |
| reason/timestamp | assignment_ended/timestamp | Business basis and investigation |

**An ALLOW decision on the revoke API does not mean revocation completed.** Conflicts, database errors, stale caches, or other ALLOW sources may exist.

Metrics to track: **time-to-commit**, **time-to-enforce**, propagation latency, partial revocations, residual permissions post-revoke, and permit caches/tokens exceeding allowed staleness windows.

Never log access tokens, refresh tokens, private keys, API keys, or sensitive document contents in audits. Permission viewers and logs must also be protected by authorization.

## 17. Revocation Test Matrix

Suppose two users, two tenants **north/south**, two documents, nested roles/groups, direct ACLs, and a service principal downloading data via tokens. Test through the **PEP/API**, not only the UI.

| Scenario | Outcome to Verify |
| --- | --- |
| Revoke direct grant while role still grants same permission | Do not claim access lost if ALLOW remains |
| Remove user from group while another group grants access | Detect and explain remaining ALLOW path |
| Revoke permission in north | Do not accidentally delete valid permission in south |
| User with only `grant.read` calls revoke API | Server DENY |
| Client swaps grantId to another tenant | Server verifies real scope and tenant |
| Role definition loses delete permission | Dependent principals re-evaluated |
| Remove child ACL while parent still grants ALLOW | Result follows inheritance policy, not blind DENY |
| Revoke membership while JWT remains valid | Obeys revocation policy; do not trust stale claims alone |
| Revoke refresh token while access token remains valid | Do not claim access token invalidated without proof |
| Invalidate cache on one PEP while another keeps ALLOW | Detect unsynchronized state |
| PDP/PIP fails during permission check | Fail closed on protected actions |
| Concurrent revoke alongside in-flight DELETE | Test commit ordering per defined SLA |
| Job queued before revoke, executes after revoke | Re-check per policy or bounded delegation |
| Signed URL issued before revoke | Verify TTL and revocation mechanics per contract |
| Read API blocked yet direct download still works | Revocation incomplete, bypass detected |
| Duplicate revoke on same grant | Idempotent, never re-grants access |
| Two admins revoke same grant with different versions | Conflict handled cleanly, no false audit |
| Invalidation event lost | Retry/reconciliation detects and repairs state |
| Downstream revoke fails | Record partial/pending, never report complete |
| Account locked then reactivated | Stale grants must not resurrect against policy |

## 18. Practice Scenario: Revoking Export After Department Transfer

**Context:** A SaaS platform has two tenants **alpha** and **beta**.

- User **usr-90** previously worked in finance at alpha, and now manages content at beta.
- usr-90 has a direct **invoice.export** grant in alpha, and is also a member of **alpha-finance**, which also grants export access.
- APIs use JWTs with stale role claims; some PEPs cache PERMITs.
- An export job created by usr-90 is queued and has not yet run.
- Service **export-worker** processes tenant jobs and operates in both alpha and beta.
- Alpha's admin needs to revoke usr-90's export access in alpha without impacting valid permissions in beta.

**Questions:**

1. Why is deleting the direct grant not enough?
2. Which permission sources must be identified and changed?
3. How do stale JWTs / cached PERMITs affect effective timing?
4. Should a job queued prior to revocation run after revocation?
5. May export-worker use service privileges to bypass user permissions?
6. What must be verified before marking completed?
7. If PDP/PIP is unavailable, may the system record `verified=DENY`?

**Suggested Answers:**

1. The user still gets ALLOW via group `alpha-finance` or other sources, so effective permissions may persist.
2. Remove the direct grant and related memberships/roles in alpha; inspect ACLs, delegations, nested groups, and tenant scopes. Leave beta untouched.
3. Unexpired tokens may carry stale claims; caches may retain PERMITs. Enforce TTL/version/introspection/online checks per revocation SLA.
4. If policy requires permission at execution time, the job must re-check and deny. If using pre-committed delegation, require clear scope, expiry, and revocation rules.
5. No. Evaluate actor, effective user, and delegated scope; avoid confused deputy.
6. Verify commit, propagation, PEP in alpha returning DENY for export, no other permission paths remaining, and valid permissions in beta still functioning. Audit the results.
7. No. Only record **unknown/pending** and block the action fail-closed; never claim verified without evidence.

## 19. Checklist for Closing a Revocation

- [ ] Accurately identified principal, action, resource, and tenant using trusted data.
- [ ] Actor holds revoke authority in exact scope; approval obtained when required.
- [ ] Reviewed all direct and indirect grant sources.
- [ ] Selected precise revocation scope, avoiding breaking other valid permissions.
- [ ] Committed change and audit consistently, checking version/idempotency.
- [ ] Handled sync or validity for caches, policies, tokens, sessions, and credentials.
- [ ] Checked jobs, delegations, signed URLs, and secondary APIs.
- [ ] Resolved races between revocation and sensitive actions per SLA.
- [ ] Verified at PEP/PDP in the exact tenant and object.
- [ ] Explicitly recorded verified, pending, partial, or failed rather than inferring from DB alone.
- [ ] Confirmed other valid permissions continue to work.

## Key Takeaways

**Permission revocation is an end-to-end process across the authorization lifecycle, not merely deleting a grant row.** The system must know where permissions originate, revoke with exact scope by **principal, action, resource, and context**, update PEP/PDP/PIP, and manage tokens, caches, jobs, and indirect grant paths. **Deny by default** and **fail closed** protect resources when no valid ALLOW remains or state cannot be verified. A revocation is complete within its committed scope only when **effective permissions at enforcement points** are verified, and any unsynchronized systems or exceptions are explicitly recorded.
