# Entitlement inheritance: inheriting usage rights without unsafe privilege expansion

## 1. What problem does entitlement inheritance solve?

In the **Entitlement Rules** chapter of the **SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY** module, this lesson examines how usage rights are inherited across organizations, workspaces, projects, or resources. The focus is on protecting business rules during granting, revocation, structural changes, and concurrent request execution.

An entitlement represents the right to use a feature, capability, or service tier under specific conditions. For example, an organization purchases report export; workspaces inside it are allowed to use that feature without manually creating separate entitlements for each one.

Inheritance reduces administrative overhead but introduces several security questions:

- Does a parent's right apply to every child and every feature type?
- Does the right to use a feature also allow reading all underlying data?
- Can a restricted branch grant itself rights directly to bypass the restriction?
- When a grant source expires or is revoked, do derived rights lose validity on time?
- When moving a resource to another branch, might old rights persist via caches or background jobs?
- When multiple resources inherit the same quota, are they sharing one budget or accidentally each receiving their own copy?

A classic vulnerability is copying `canExport = true` from the organization down to every project and treating the copies as independent rights. When the organization has the feature revoked, un-updated copies continue permitting data export.

Safe inheritance must preserve **grant source, applicability path, conditions, and validity period**. It is not merely copying a boolean flag down to child records.

## 2. Separating entitlement, membership, and object-level permissions

Three check layers often appear together yet carry distinct meanings:

| Check layer | Question to answer | Example |
| --- | --- | --- |
| Membership | Does the caller have a valid relationship with the tenant or organization? | User is an active member of company A |
| Object-level permission | Is the caller allowed to perform the action on this resource? | Permitted to read project P and export P's data |
| Entitlement | Is the operating scope permitted to use the feature per product terms? | Project P may use PDF export from the organization's plan |

The condition for an action may be:

```text
canExport(actor, project) =
    membership is active within the project's tenant
    AND EXPORT permission on the exact project is allowed
    AND entitlement EXPORT_PDF is effective at the project
    AND action limits and conditions are satisfied
```

An entitlement granted at the organization does not make every member an administrator. Someone permitted to use a feature also does not automatically gain permission to edit grant sources, switch plans, or grant features to other tenants.

Similarly, a `PROJECT_ADMIN` role may allow configuring a project yet does not automatically allow enabling a paid feature lacking granting grounds. Entitlement inheritance and role inheritance must be modeled and tested separately even though both participate in a final decision.

## 3. Choosing an inheritance model and explicit combination rules

### 3.1. Tree model in this lesson

Example using a resource tree within a tenant:

```mermaid
flowchart TD
    T[Tenant A] --> O[Organization A]
    O --> W1[Workspace Research]
    O --> W2[Workspace Operations]
    W1 --> P1[Project Alpha]
    W1 --> P2[Project Beta]
    W2 --> P3[Project Gamma]
```

Each node has one parent within the same tenant, except the root. Parent relationships come from authoritative server-side data; a client-supplied `parentId` in the request must not be used to prove rights without verification.

A grant should carry attributes such as source, target node, feature, beneficiary if any, state, validity period, inheritance-allowed flag, and limits. Not every feature is inheritable: report usage rights may flow down to projects, whereas a service purchased solely for a specific workspace might not propagate further.

### 3.2. Illustrative policy: union of allowing sources, blocked by applicable denies

No single allow/deny combination rule fits every product. This lesson selects the following policy for analysis:

1. Deny by default if no valid grant source is found.
2. A grant at a parent node applies downward to children only if the feature and every traversed edge allow inheritance.
3. A deny applicable to the subject and feature along the path from root to resource blocks the action, even if the resource has a direct grant.
4. When no applicable deny exists, a single valid grant source suffices for a boolean entitlement.
5. Mandatory scope limits still constrain every grant source; do not waive them simply because a child has a direct grant.

An `inheritance_blocked` boundary in this model blocks only downward propagation of **allow**. It does not erase mandatory denies applying down the branch. If a product needs a different boundary type, give it a separate name and semantics.

```text
effectiveEntitlement(subject, resource, feature) =
    within the same valid tenant boundary
    AND no applicable deny along the ancestor path
    AND there exists a valid grant reachable to resource
```

`subject` must match the grant's condition. A grant issued individually to one person must not become a grant for everyone under a node merely because that node has children.

### 3.3. Cases to distinguish

| Scenario | Outcome under this lesson's policy |
| --- | --- |
| Parent has inheritable allow, child has no restriction | Child may receive the entitlement |
| Parent has allow, but grant forbids inheritance | Child does not receive rights from that grant |
| Parent has allow, allow-blocking boundary in between | Parent rights do not cross the boundary |
| Applicable deny at parent, child adds direct allow | Still blocked |
| Source G is revoked, independent source H remains valid | May continue to be allowed thanks to H |
| Ancestor path indeterminate due to corrupted data | Do not infer allow from partially read path |

Revoking a grant source is not equivalent to placing a global deny. If business rules want to forbid a feature across an entire branch unconditionally, use an explicitly scoped deny rule rather than deleting only one of several sources.

## 4. Inheriting conditions must preserve source limits

### 4.1. Effective validity is the intersection of intervals

Suppose a source grant is valid from day 1 to day 30, while project conditions permit usage only from day 5 to day 20. Derived rights cannot outlast either condition.

With half-open intervals `[valid_from, valid_until)`:

```text
effective_from  = max(applicable start times)
effective_until = min(applicable end times)

Effective when:
    effective_from <= now < effective_until
```

If `effective_from >= effective_until`, the intersection is empty and no right is granted. The end bound excludes the exact end timestamp, avoiding overlap between adjacent periods at the boundary.

Use time determined by the server or a trusted system time source. Do not let clients send `now` to extend trials. If time-dependent conditions live in another service, define acceptable freshness and clock-skew bounds.

### 4.2. Scope constraints apply concurrently

For example, a source allows exporting data in region X, while a project permits exporting only datasets classified as Y. Effective rights must satisfy both conditions. Do not take a union letting data in either X or Y be exported.

Conditions like read-only, resource type, environment, or user group also require explicit combination rules. When the engine does not understand a mandatory condition from a new policy version, do not ignore that condition and allow the rest.

### 4.3. Quotas do not multiply with the number of child nodes

Suppose an organization has 1,000 exports per month, workspace W has a 300-export limit, and project P has a 100-export limit. An export in P must satisfy the organization, workspace, and project budgets alike.

```text
Additional consumption capacity at P is bounded by:
    remaining budget of organization
    AND remaining budget of W
    AND remaining budget of P
```

Do not copy a 1,000 quota into an independent budget for each project. With 10 projects, doing so accidentally turns 1,000 exports into 10,000 exports.

Also do not automatically sum quotas across multiple grant sources. Two sources both enabling a boolean feature do not prove their budgets may be merged. The product must define which sources share a pool, which are independent, whether pooling is additive, and consumption ordering.

## 5. Preserving provenance of derived rights

A derived record or evaluation result may store information like:

```json
{
  "tenant_id": "tenant-a",
  "resource_id": "project-alpha",
  "feature": "EXPORT_PDF",
  "source_grant_id": "grant-org-41",
  "source_grant_version": 7,
  "source_node_id": "organization-a",
  "inheritance_path": [
    "organization-a",
    "workspace-research",
    "project-alpha"
  ],
  "hierarchy_epoch": 12,
  "policy_version": "entitlement-policy-v3",
  "valid_until": "2026-02-01T00:00:00Z",
  "quota_pool_id": "org-export-pool"
}
```

This is an example of provenance data explaining the entitlement source, not a token a client may forge to claim access. If passed to another service, the recipient needs appropriate authentication, scope, version, and freshness checks.

### 5.1. Materialized records are not independent grant sources

For speed, systems may precompute entitlements on child nodes. Precomputed records must preserve links to the source and required versions. Do not allow admin tools to edit one into `DIRECT_GRANT` to escape dependency on the parent grant.

Deleting a derived record only alters derived data. If the source still permits it, the next computation may recreate it. To ban a branch, use a deny rule or change inheritance settings per policy.

Conversely, when a source ceases to be valid, a derived record remaining in the database does not mean the entitlement is still permitted. Enforcement points must know whether that record still matches current grant sources.

### 5.2. Inheriting usage rights is not authority to re-grant

Someone enjoying a feature from an organization does not automatically have permission to create new grants or share the feature with other organizations. If sub-delegation is supported, verify separately:

- The actor has delegation authority over that source.
- The target scope lies within permitted scope.
- New validity periods and conditions are no broader than the source.
- Whether sub-delegation rights themselves can be passed further.
- Whether revoking the source invalidates dependent grants per policy.

For a dependent grant, never set an end date later than the source and treat the excess time as an independent right. Issuing new independent rights requires its own business grounds and authority.

## 6. Revocation and expiration must affect the exact dependency chain

A simple lifecycle of a source grant:

```mermaid
stateDiagram-v2
    [*] --> SCHEDULED
    SCHEDULED --> ACTIVE: Start time reached
    SCHEDULED --> REVOKED: Revoked prior to effect
    ACTIVE --> EXPIRED: End time reached
    ACTIVE --> REVOKED: Validly revoked
```

Do not rely solely on a background job transitioning `ACTIVE` to `EXPIRED` to block usage. If the worker lags, time checks at the evaluation point must still expire the right on schedule.

When revoking a grant:

1. Update the authoritative source in a transaction and increment the appropriate version or epoch.
2. Record audit and outbox alongside the source change.
3. Make enforcement points aware the source lost validity at the required consistency level.
4. Update or clean up materialized records and caches via retryable workflows.

If millions of child nodes exist, updating all of them inside one long transaction is unnecessary. You can revoke the source first and use a source/epoch gate to block immediately while cleaning up derived data afterward.

This achieves immediate revocation only if enforcement points actually check current state or generation. A `REVOKED` row in the database does not automatically invalidate an unexpired offline token or an unchecked allow cache.

### 6.1. Distinguishing three changes

| Change | Meaning |
| --- | --- |
| Revoke grant G | Can no longer rely on source G |
| Add applicable deny for feature F at branch N | Blocks F within the deny's scope per combination policy |
| Remove user U's membership | U can no longer act via the lost membership relationship |

These three changes may produce the same denial for one request, yet are not equivalent in scope. Overly broad revocation can strip valid rights from another source; overly narrow revocation can leave a banned user with another granting path.

### 6.2. Never resurrect old sources on late events

A consumer receiving `grant_activated(version=7)` after `grant_revoked(version=8)` must not reactivate the source merely because the message arrived later.

Check source versions or corresponding state-machine rules. Retain revocation markers or version watermarks long enough per the reprocessing protocol; never wipe all traces and treat an old event as a new source. If re-granting, use a new grant or clearly identified lifecycle rather than ambiguously reusing the ended source's ID.

## 7. Tree restructuring is a security-sensitive change

### 7.1. Reparenting changes both rights and limits

Suppose Project Alpha moves from workspace Research to Operations. After moving, it may:

- Lose grant sources present only on Research.
- Inherit grant sources or denies from Operations.
- Become subject to new quotas and constraints.
- Render derived records along the old path invalid.

Do not merely update `parent_id` and let old rights linger indefinitely. Also do not allow an actor to pick an entitlement-rich parent to unlock features when they lack authority to move the resource.

Move commands must verify permissions on the resource, source location, destination location, and relevant product rules. The backend must verify the tenant of all three objects. In this lesson's model, direct cross-tenant moves are rejected; if a product supports cross-tenant migration, that is a separate workflow with data boundaries and mutual consent.

### 7.2. Preventing cycles and race conditions

Before making A a child of B, prove B is not inside A's subtree. Yet an isolated check is insufficient when two concurrent commands move A into B and B into A.

A simple design uses a tenant-scoped topology control record:

```text
Structure change command:
    Lock tenant topology write gate
    → re-read paths and check permissions, cycles, depth
    → update parent relationship
    → increment hierarchy_epoch
    → record audit and outbox
    → commit
```

Operations needing assurance that the inheritance path has not changed until commit must coordinate with this gate, such as taking a read lock within an appropriate transaction. Choose and test mechanisms matching the actual database; an in-process lock variable does not synchronize multiple instances.

If using another algorithm like node-set locking or optimistic validation, prove it prevents both race-induced cycles and decisions based on stale paths.

### 7.3. When multiple parents exist

If the model is a DAG rather than a tree, define which paths a grant propagates along, whether a deny blocks all paths to the target or just one path, and how quotas are deduplicated. Following an alternate path must not accidentally bypass a mandatory ban.

Do not naively extend a tree algorithm by looping over all parents and OR-ing all results. Preserve per-path provenance, detect cycles, bound traversal depth, and handle duplicate sources. A pool encountered along two paths may still be a single budget.

When hitting graph-traversal limits or encountering invalid structure, return a decision error or deny per policy; do not return allow from partially computed results.

## 8. Evaluating rights at the enforcement point

### 8.1. Do not evaluate using client-supplied hierarchy data

Requests may contain target resource IDs and business options, but the following fields are not evidence:

```json
{
  "resourceId": "project-alpha",
  "parentId": "organization-with-pro-plan",
  "inheritedFeatures": ["EXPORT_PDF"],
  "ignoreParentDeny": true,
  "quotaRemaining": 100000
}
```

The backend must obtain tenant, ancestor path, grant sources, and quota counters from authoritative sources. Hiding a button in the UI does not protect the endpoint when users craft HTTP requests directly.

### 8.2. Java pseudocode for explainable decisions

The following is **pseudocode** describing the engine's contract; the functions are not concrete library APIs:

```java
EntitlementDecision evaluate(
        Actor actor, ResourceId resourceId, Feature feature, Instant now) {
    var resource = resources.loadAuthoritative(resourceId);
    membership.requireActive(actor, resource.tenantId());
    objectAuthorization.requireAction(actor, resource, feature.requiredAction());

    // Snapshot must be consistent under the chosen version/locking protocol.
    var context = entitlementContexts.loadConsistent(resource, actor, now);
    context.requireValidTopology();
    context.requireSupportedPolicy();

    if (context.hasApplicableDeny(feature)) {
        return EntitlementDecision.denied("APPLICABLE_DENY", context.versions());
    }

    var candidates = context.grantsFor(feature).stream()
        .filter(g -> g.matchesSubject(actor))
        .filter(g -> g.isActiveAt(now))
        .filter(g -> context.canReachTargetWithInheritance(g))
        .filter(g -> context.conditionsSatisfied(g, actor, resource))
        .toList();

    if (candidates.isEmpty()) {
        return EntitlementDecision.denied("NO_VALID_SOURCE", context.versions());
    }

    // If quotas apply, select source and pool per policy; do not auto-sum all.
    var proof = context.selectAndBuildProof(candidates, feature);
    return EntitlementDecision.allowed(proof);
}
```

`EntitlementDecision` should carry the reason, chosen source, validity period, and dependent versions. This supports explainability and re-verification; it does not turn into a perpetual usage right.

`now` in the example is time supplied by a trusted server layer. Public APIs must not let clients control this parameter.

### 8.3. A decision valid at check time may not hold at usage time

If you check allow and wait long before writing data, the source may have been revoked or the resource moved branches. This is TOCTOU between entitlement check and usage action.

For operations requiring guarantees through commit, the transaction must hold conditions via appropriate locks or atomic version checks coordinated with mutation paths. Checking a version and then writing in two unprotected steps still leaves a race window.

For long jobs, define when rights are pinned and which points must re-check. For example, require checks at job acceptance, when starting to read data, and when delivering the output file. Never assume a queued job may run forever even after membership or grant sources are revoked.

## 9. Inherited quotas require transactions and idempotency

Suppose the organization has only 1 export left. Two projects inheriting that pool receive concurrent requests to export one run each.

```text
Project A reads remaining = 1 → allow.
Project B reads remaining = 1 → allow.
Both run → organization uses 2 runs despite having only 1 left.
```

Project-level locks alone do not resolve contention on the organization pool. Every consuming command must coordinate at the same authoritative budget counter.

An illustrative flow:

```text
BEGIN
    Verify actor, resource, and current inheritance context.
    Claim command idempotency lock within business scope.
    If command already completed and actor may still view, return old receipt.

    Lock mandatory pools and counters in a fixed order.
    Re-check source, path, validity, and conditions needed until commit.
    Verify each limit suffices for the requested reservation.
    Create unique reservation for the command.
    Reserve corresponding amount in all mandatory counters.
    Write audit and job outbox.
    Save receipt.
COMMIT
```

This is a business description; lock ordering across permission gates, topology, pools, and command records must be standardized across intersecting paths to minimize deadlocks. Do not implement each endpoint with an arbitrary ordering.

If the root pool reserved 1 unit and the project counter fails, the entire reservation must roll back. Upon job completion, transition the reservation to consumed; upon valid cancellation, release exactly once per counting policy.

A reservation should store the selected pool, quota window, quantity, command, and relevant source version. Do not switch to another pool on retry and let both pools be deducted.

If counters live across multiple services, local transactions do not guarantee cross-service atomicity. Use a reservation protocol with stable identifiers, pending states, and explicit recovery; start irreversible effects only after commit conditions are met.

When moving a project to another branch, define which period and pool own already-consumed or reserved units. Do not automatically refund history at the source and allow full re-consumption at the destination unless policy allows it.

## 10. Caches and async updates must preserve guarantees

### 10.1. Cache keys need full context

Caching by `(userId, feature)` may return tenant A's rights when the same person acts in tenant B. Caching solely by `(tenantId, feature)` may ignore workspace denies or per-user rights.

Depending on what is cached, keys and evidence need tenant, resource or scope, subject when subject-dependent, feature, policy, and relevant versions. An allow result typically depends at least on grant sources, tree topology, and blocking conditions.

TTLs must not extend validity past the source's `valid_until`. Yet short TTLs still do not guarantee immediate revocation before the TTL expires.

### 10.2. Epochs help only when checked

You can increment `hierarchy_epoch`, `grant_epoch`, or entitlement versions on changes. Yet if requests read stale cache entries without verifying current epochs, the cached version field does not block stale rights.

For sensitive operations needing immediate revocation, enforcement points must check current sources or version gates using an appropriate consistency mechanism. If that gate is unreachable, do not auto-allow based on an unverified allow.

For operations tolerating bounded lag, TTLs, invalidation events, and token lifetimes can be used. Explicitly state allowed lag and outage behavior rather than calling it immediate revocation.

### 10.3. Consumers must handle duplicates and out-of-order events

- Deduplicate by event identifier within the appropriate source scope.
- Apply only newer versions per each source's rules; do not use a single global timestamp to infer all ordering.
- Never let an old grant event overwrite a newer revocation state.
- When sequences are missing or versions are unknown, reconcile from the authoritative source rather than guessing allow.
- Treat materialized records as derived data rebuildable from snapshots and explicit watermarks.

Transactional outbox prevents losing events after source changes, yet does not make all consumers update simultaneously. Security design must account for the lag between commit and derived data updates.

## 11. Common logic abuse patterns

| Abuse pattern | Flaw exploited | Control needed |
| --- | --- | --- |
| Send `parentId` of an org on a higher plan | Trusting hierarchy relationships from client | Use authoritative topology and check move permissions |
| Create grant on child to bypass parent deny | Unclear combination rules | Enforce mandatory denies across defined scope |
| Use tenant A rights on tenant B resource | Missing tenant boundary or bad cache key | Check object, tenant, and cache context |
| Edit derived record into direct grant | Confusing materialized rows with grant sources | Separate models, restrict write paths, keep provenance |
| Extend expiration date of child grant | Not enforcing source constraints | Intersect validity and check bounds on sub-grants |
| Split quota across projects to multiply budget | Each child gets a duplicated pool | Use shared budget sources and transactions |
| Replay commands to reserve extra runs | Missing idempotency and unique reservations | Deduplicate commands and protect data |
| Repeatedly switch branches to reuse rights or quotas | Missing epoch and active-pool tracking | Check move permissions, versions, and quota policy |
| Send old activation event after revocation | Consumer applies in arrival order | Source versions, revocation markers, and reconciliation |
| Create cycle to crash engine and hit fallback allow | Unprotected topology | Prevent cycles, bound traversal, deny when indeterminate |
| Use project admin role to enable paid plan | Conflating admin roles with entitlements | Separate operational roles from service-granting grounds |

Admin paths, imports, batch jobs, and internal APIs must uphold these invariants too. Blocking public requests while letting support tools freely alter `parent_id`, source states, or quotas still creates rule-bypass paths.

## 12. Testing by invariants and race scenarios

### 12.1. Test dataset

Create two tenants, A and B. Within A, create two workspaces, each with projects. Create an inherited grant from the organization, a direct grant on a project, a deny on a workspace, and a user belonging to both A and B with different roles.

Multi-tenant and multi-source setups catch overly broad OR logic or over-revocation bugs. Do not test only an all-allow tree.

### 12.2. Decision evaluation matrix

| Scenario | Outcome to verify |
| --- | --- |
| Valid org grant, inheritable path, actor has object permission | Permitted with explainable source and path |
| Source grant forbids inheritance | Child node does not receive rights from that source |
| Allow-blocking boundary between source and target | Does not use sources above the boundary |
| Applicable deny at workspace, project has direct allow | Blocked under this lesson's policy |
| Source G revoked, independent H still valid | Relies only on H, uses no proof from G |
| Valid grant, actor lacks export permission on project | Cannot export based solely on entitlement |
| Grant specific to one user, another user on same node calls API | Rights do not leak to wrong subject |
| Exact timestamp `valid_until` | No longer entitled in the ended interval |
| Empty validity intersection | No entitlement granted |
| Target ID belongs to another tenant | Does not infer rights from UI-selected tenant |
| Policy has mandatory condition unsupported by engine | Does not skip condition to allow |

Inspect responses alongside actual data and side effects: was a job created, was quota reserved, which source is in the proof, and does audit have the right reason? An HTTP error alone proves nothing if a job already hit the outbox beforehand.

### 12.3. Testing shared quotas

```text
Given:
    Root pool has 1 run remaining
    Projects A and B both use that root pool
    Each command needs 1 run reserved with its own idempotency key

When:
    Two transactions contend at the budget reservation step

Then:
    At most one command reserves a run
    Total reserved does not exceed budget
    Only the job with a valid reservation may start
```

Use barriers or coordination mechanisms to create real contention. Run against a database whose locking semantics match production; mock repositories do not prove transaction behavior.

Other concurrency and recovery cases:

- Source revocation racing with usage: outcome follows the designed serialization point.
- Branch move racing with authorization evaluation: never combine a grant from the old path with limits from the new path.
- Two reparent commands forming a cycle if run independently: synchronization must block at least one command.
- Retry of the same command after lost response: same receipt, one reservation, one business job.
- Same key with changed resource or quantity: conflict, no new effect.
- Inject failure after reserving root pool but before reserving project pool: entire reservation rolls back.
- Receiving old activation event after new revocation event: source does not resurrect.
- Cache still holds allow after epoch change: operations requiring immediate checks are blocked once old proof is invalid.
- Job created before revocation yet runs after revocation: obeys published re-check rules.

### 12.4. Useful properties for generative testing

Under this lesson's policy, verify these properties across varied trees and operation sequences:

- Removing an allow source never creates a new allow source.
- Adding an applicable deny never turns a blocked action into allowed.
- Dependent rights never have broader validity than the source they rely on.
- No valid decision relies on a path crossing tenant boundaries.
- Every derived entitlement can explain its source and applicability path.
- Total consumption and reservations respect every mandatory pool.

These are properties of the chosen model. If a product uses different precedence or exception rules, adapt properties to the formal policy rather than assuming all engines share identical semantics.

## 13. Audits and explaining inheritance decisions

When denied, users need an appropriate message; operations teams need deep enough details to distinguish missing plan, missing object permission, expired source, branch deny, or exhausted quota.

Audits of significant changes should capture real actor, tenant, source/target nodes, grant, before/after versions, `hierarchy_epoch`, policy, validity period, reason, and correlation ID. For quotas, log command, reservation, pool, and quota window.

For decision explanations, codes like these help:

```text
NO_VALID_SOURCE
SOURCE_EXPIRED
SOURCE_REVOKED
APPLICABLE_DENY
INHERITANCE_BLOCKED
SUBJECT_NOT_ELIGIBLE
STALE_HIERARCHY_CONTEXT
SHARED_QUOTA_EXHAUSTED
```

Do not return the entire organization hierarchy, contracts, or another party's grants to clients just to explain an error. Detailed contents require appropriate view privileges and should avoid logging tokens or unnecessary sensitive data.

Audits of committed operations should commit in the same transaction as the change. Unauthorized attempts or malformed structures may need a separate security event channel so they do not vanish on business transaction rollback.

Reconciliation can find derived records lacking sources, paths with stale epochs, rights granted across blocked boundaries, reservations on wrong pools, or nodes in wrong tenants. Drifted materialized records should be fixed from authoritative sources; never alter sources to legitimize a bad cache.

## 14. Design self-checklist

Before shipping entitlement inheritance, answer clearly:

1. Is the structure a tree or a DAG, where are tenant boundaries, and who may change parents?
2. Which features are inherited, which boundaries block allows, and what is the scope of denies?
3. Are entitlements being confused with data read permissions or administrative roles?
4. Can every allow outcome explain its source, path, subject, validity, and conditions?
5. Does revoking one source affect exact dependent rights without mistakenly deleting independent sources?
6. Do child grants preserve source bounds, or can they self-extend, widen, or sub-grant improperly?
7. Are quotas shared pools or separate budgets, and do transactions protect shared sources properly?
8. Do concurrent reparenting, revocation, and usage have a clear serialization point?
9. Do caches, tokens, and consumers enforce the accepted revocation latency bounds?
10. Can retries, partial failures, or old events multiply rights or resurrect ended sources?

Safe entitlement inheritance preserves source constraints while allowing rights to apply down to the right scope. Authoritative sources, explicit combination rules, and consistent enforcement prevent turning an administrative convenience into an unintended privilege-escalation path.
