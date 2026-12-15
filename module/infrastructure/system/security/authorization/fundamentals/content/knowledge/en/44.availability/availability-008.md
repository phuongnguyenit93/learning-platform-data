# Version consistency: Ensuring enforcement points use the right authorization policy version

## 1. Why does version consistency matter?

In an authorization system, ALLOW or DENY outcomes depend on the active policy. When policies update, APIs, workers, gateways, and Policy Decision Points (PDPs) may receive the new version at different times. During a rollout window, a request hitting node A might evaluate against policy v12 while an identical request hitting node B still runs v11.

**Version consistency** is the capability to ensure decision components evaluate using policy versions and permission facts that satisfy defined consistency requirements. The goal is avoiding unintended divergent decisions caused by nodes, caches, regions, or services running mismatched versions.

Example:

~~~text
08:00  Policy v11 permits role REPORT_VIEWER to read reports.
08:10  Security team publishes v12 revoking that permission.
08:11  PDP-A activates v12.
08:11  PDP-B still runs v11 due to rollout lag.
08:12  Same user calls the same API:
       request via A -> DENY
       request via B -> ALLOW
~~~

This divergence can leak sensitive data or produce inconsistent business state. For high-risk actions, a lagging node can keep permitting an explicitly revoked operation.

This lesson belongs to the **Availability** chapter of `SECURITY_AUTHORIZATION_FUNDAMENTALS`, connecting availability to RBAC, ABAC, object-level ACLs, tenants, PEP/PDP, policy management, auditing, and authorization testing.

After this lesson, learners can:

- Distinguish when a policy is authored, approved, published, and actually activated at each enforcement point.
- Design version manifests carrying policy ID, scope, sequence, digest, and engine/schema compatibility.
- Select consistency models matched to action risk levels.
- Implement rollouts, acknowledgements, fencing, and stale-node handling.
- Combine policy versions with membership, roles, ACLs, resource revisions, and caching.
- Design auditable rollbacks preserving decision reproducibility and history.
- Test multi-node, multi-region, partial rollouts, stale caches, partitions, and version downgrades.

## 2. What is versioned inside an authorization decision?

An authorization decision rarely depends on a single version number. It can depend on many components:

| Component | Version example | Changes when |
| --- | --- | --- |
| Policy bundle | `document-access v12` | Rules, targets, effects, conditions, or combining algorithms change |
| Policy schema | `schema-v3` | Input/output shape or DSL semantics change |
| Policy engine | `engine-5.2` | Parsing, evaluation, or built-in functions change |
| Role definition | `role-revision-18` | Role-to-permission mappings change |
| Membership | `membership-rev-8` | User is granted/revoked a role or leaves a tenant |
| Object ACL | `resource-authz-rev-21` | Owner, grants, visibility, or ACLs change |
| Resource state | `resource-version-44` | Business state referenced by conditions changes |
| Context/facts | `facts-snapshot-90` | Dynamic ABAC attributes change |

Bundle v12 might run on engine v5.2, yet fail or misbehave if it requires engine v6 or input schema v4. Likewise, policy v12 may be live while membership revision remains stale.

Therefore, systems must distinguish:

- **Policy version consistency:** nodes enforce identical policy bundles and semantics.
- **Authorization data consistency:** nodes evaluate against sufficiently fresh memberships, roles, ACLs, and resource attributes.
- **Decision consistency:** identical input snapshots and semantics yield identical results.
- **Enforcement consistency:** PEPs enforce decisions and obligations identically per contract.
- **Audit consistency:** logs reconstruct exactly which versions produced a decision and which were active.

Syncing policy files alone never guarantees end-to-end decision consistency.

## 3. Publish does not mean activate

Policy changes typically traverse multiple states:

~~~text
DRAFT
  -> VALIDATED
  -> APPROVED
  -> PUBLISHED
  -> DISTRIBUTING
  -> ACTIVATED (per target)
  -> VERIFIED
~~~

| State | Meaning | Required evidence |
| --- | --- | --- |
| DRAFT | Draft under edit | Author, base version, change ID |
| VALIDATED | Syntax, schema, baseline tests pass | Validator/engine version, test outcomes |
| APPROVED | Approved for exact scope and content | Approver, approved digest |
| PUBLISHED | Immutable bundle released | Bundle ID, digest, registry reference |
| DISTRIBUTING | Targets receiving bundle | Target list, delivery status |
| ACTIVATED | Target loaded and serves new version | Target ID, active version, digest, timestamp |
| VERIFIED | Rollout meets defined criteria | Acknowledgements, health/consistency checks |
| FAILED/PARTIAL | One or more targets failed to update | Error details, impacted scope, remediation |

**Approved does not mean deployed; published does not mean active on every node.** When investigating a 08:12 request, you must know which bundle the PDP actually ran at that instant—not merely the latest version in the registry.

Define ACTIVE semantics explicitly: active on one node, in one region, or across all mandatory targets. Avoid a vague `status=ACTIVE` column hiding partial rollouts.

## 4. Manifest of a policy bundle

Each bundle should ship an immutable manifest verified before activation.

~~~yaml
bundle_id: document-access-v12
policy_id: document-access
policy_scope:
  type: tenant
  tenant_id: tenant-acme
sequence: 12
parent_sequence: 11
content_digest: sha256:example-digest
policy_schema_version: schema-v3
required_engine:
  min: 5.2.0
  max_exclusive: 6.0.0
created_at: "2026-11-28T08:00:00Z"
approved_change_id: chg-731
approved_digest: sha256:example-digest
~~~

This is illustrative; the digest is not a real hash. Manifests can also carry issuer/signature, environment, dependencies, tenant/global inheritance, and effective timestamps.

A target should activate a bundle only after:

1. Verifying publisher provenance and signature (for signed bundles).
2. Confirming received content digest matches the manifest.
3. Checking policy schema and engine compatibility.
4. Confirming scope matches the target environment/tenant.
5. Running validation/evaluation smoke tests.
6. Verifying approval binds to the **exact digest**.
7. Atomically swapping the active pointer so requests never observe half-written bundles.

Versions need an unambiguous ordering, such as monotonically increasing integers per scope. Never sort arbitrary strings: `v10` sorts before `v9` lexicographically. With branches or multiple independent bundles, define explicit version namespaces and dependency references.

## 5. Policy scopes: global, tenant, and project

Multi-tenant platforms often layer policies:

~~~text
Platform policy
  └── Tenant policy (Acme)
        └── Project policy (Project-7)
              └── Resource ACL / grants
~~~

Define inheritance and combination explicitly:

- Global guardrails enforce mandatory rules like blocking disabled accounts or forbidding cross-tenant access.
- Tenant policies add role permissions and tenant workflows.
- Project/resource ACLs grant or narrow object-level access under chosen combining semantics.
- Exceptions carry dedicated scopes, expiries, approvals, and audits.

Never assume `tenant-A/v12` replaces global or project policies. A decision can depend on an **effective policy composition** spanning multiple versions:

~~~text
effectivePolicy = compose(
  platformPolicy@v8,
  tenantPolicy[Acme]@v12,
  projectPolicy[Project-7]@v4,
  resourceACL[doc-41]@rev21
)
~~~

One option is generating a composite manifest recording every dependency's digest and version so any change yields a new effective policy fingerprint. Another is tracking independent revisions in decision inputs/keys and audits. Choose a traceable approach rather than inventing a single opaque version number hiding what changed.

**Tenant admins must never alter global policies simply because they administer a tenant.** Publishing and activating policies must be authorized separately on the specific policy resource.

## 6. Consistency models and trade-offs

Not every action requires identical consistency. Common models:

| Model | Meaning | Characteristics |
| --- | --- | --- |
| Strong/linearizable read | Requests observe the latest state past a defined sync point | Higher latency/cost and stronger dependency on sync authority |
| Read-your-writes | Actors see their own committed edits on subsequent requests | Does not automatically update other users or nodes immediately |
| Monotonic reads | A client never regresses to an older version after observing a newer one | Requires minimum-version tracking, session affinity, or authoritative reads |
| Bounded staleness | Permits stale data within a fixed limit | Must measure and enforce staleness ceilings |
| Eventual consistency | Nodes converge once events/replication complete | Creates divergent decision windows during rollouts |

These are general consistency concepts; specific implementations offer varying guarantees. Define the **starting clock**, **scope**, and **bounds** for each guarantee.

Examples:

- Reading low-sensitivity dashboards may tolerate a few seconds of bounded staleness if policy and risk owners approve.
- Revoking sensitive export access may mandate zero stale-policy usage on new requests after commit.
- Granting admin roles or editing system-wide policies requires strong checks at publish/commit time.
- For payment approvals, consistent policy versions alone are insufficient; transaction states and limits must also be fresh.

Never pick eventual consistency everywhere merely for ease of implementation. Conversely, do not demand strong consistency everywhere if it sacrifices availability without meaningfully lowering risk. Put explicit requirements into action-level policies/SLOs.

## 7. Defining per-action consistency contracts

A sample contract:

~~~text
Action                         Max accepted policy staleness
document.read (internal)       5 seconds
document.export (sensitive)    0 stale version after revocation barrier
role.grant                     authoritative version at commit
policy.publish                 current approved digest and scope
payment.approve                current policy + current transaction state
~~~

Numbers are illustrative only. Organizations must set them based on sensitivity, operational needs, and technical architecture.

Contracts should answer:

1. When does the clock start: admin submit, approval, database commit, or publish?
2. Does it apply to new requests only, or also in-flight requests and open streams?
3. Which nodes, regions, tenants, and action classes are covered?
4. If a target fails to confirm the new version, does it keep serving or stop?
5. Who may authorize degraded mode and for how long?
6. Are audits, alerts, and post-incident reviews required?

With a **revocation barrier**, the system sets a minimum revision every post-barrier request must meet before permitting. Nodes below that revision must block affected actions or route to updated targets.

## 8. Control plane and data plane

Separating the policy-managing **control plane** from the request-enforcing **data plane** enables controlled rollouts.

- Control plane: policy governance, validation, approval, publishing, manifest/version tracking, and rollout monitoring.
- Data plane: APIs/PEPs/PDPs fetching bundles, activating snapshots, evaluating requests, and reporting active versions.

~~~mermaid
flowchart TD
  A[Policy author] --> B[Control plane]
  B --> C[Validate, test, approve]
  C --> D[Immutable bundle registry]
  D --> E[Rollout controller]
  E --> F[PDP region A]
  E --> G[PDP region B]
  E --> H[Embedded PDP/API nodes]
  F --> I[Activation acknowledgement]
  G --> I
  H --> I
  I --> J[Rollout status and audit]
~~~

The control plane can go temporarily offline while the data plane continues serving with active bundles if the consistency contract allows. Conversely, when an urgent policy revocation lands, the data plane must detect stale targets and refuse risky grants.

**Availability does not mean letting stale nodes serve every action.** Specify which actions degrade safely and which must fail closed below minimum versions.

## 9. Safe policy rollouts

A rollout pipeline:

1. Build bundle from reviewed source.
2. Validate schema, engine compatibility, dependencies, and digest.
3. Run test corpus and impact analysis.
4. Approve the exact digest, not just the policy ID.
5. Publish immutable bundle.
6. Deploy canary to a subset of targets.
7. Verify targets report exact digest, version, and health.
8. Expand rollout in batches.
9. Verify all mandatory targets reached the version.
10. Declare VERIFIED only once rollout criteria are satisfied.

Rollout strategies:

| Strategy | Description | Risks / conditions |
| --- | --- | --- |
| Rolling | Update nodes sequentially | Two versions run concurrently during transition |
| Blue/green | Stage new fleet, then shift traffic | Requires state/traffic sync and readiness checks |
| Canary | Test new version on a slice of targets/requests | Pick representative traffic and explicit abort criteria |
| Coordinated barrier | Wait until targets hit minimum version before allowing actions | Can hurt availability if nodes lag |
| Shadow evaluation | Evaluate new version in parallel without affecting decisions | Never replaces activation; avoid side effects |

For permission-expanding policies, canarying must inspect per-action, per-tenant, and test-scenario outcomes—not just aggregate ALLOW/DENY ratios. For permission-revoking policies, canary windows can leave older nodes still permitting; restrict traffic and never treat shadow evaluation as enforcement.

## 10. Activation must be atomic on every PDP

A PDP must never let requests read a partially written bundle. Pattern:

~~~text
1. Download bundle v12 into staging area.
2. Verify signature, digest, schema, and engine compatibility.
3. Compile/prepare evaluator v12 independently.
4. Run local smoke tests.
5. Atomically swap active evaluator pointer: v11 -> v12.
6. Record active version/digest and activation timestamp.
7. Emit acknowledgement.
~~~

If steps 2–4 fail, v12 never becomes active. If the swap fails, retain the prior state per operational policy and report rollout failure. For an **emergency revocation**, however, continuing v11 may be forbidden; the controller must erect a barrier or halt sensitive actions on un-updated targets.

Acknowledgements should include at least:

~~~json
{
  "target_id": "pdp-acme-region-a-03",
  "policy_id": "document-access",
  "scope": "tenant-acme",
  "active_sequence": 12,
  "active_digest": "sha256:example-digest",
  "engine_version": "5.2.1",
  "activated_at": "2026-11-28T08:11:03Z",
  "status": "ACTIVE"
}
~~~

A generic `ACTIVE` status lacking `target_id` or `digest` does not prove the node runs the exact approved content.

## 11. Stale nodes and version fencing

Nodes can fall behind due to registry disconnects, event-bus loss, replication lag, or failed deploys. Never assume stale nodes realize they are stale.

A **fencing** mechanism can mandate a minimum sequence for sensitive requests/actions:

~~~text
requiredPolicySequence(tenant, policy) = 12

PDP-A active sequence = 12 -> action may proceed
PDP-B active sequence = 11 -> action is fenced
~~~

The PEP can:

- Route requests to up-to-date targets.
- Reject sensitive actions with a retryable availability error.
- Pause an action class until the node catches up.
- Continue low-sensitivity actions under bounded-staleness rules if permitted.

Fencing tokens/minimum sequences must come from an authenticated, authoritative source that clients cannot downgrade. If a PEP reads minimum sequences from a stale cache, fencing breaks down.

On reconnect, nodes pull the current manifest/revision, verify, and activate. Never replay an older version just because its message arrived last.

## 12. Version monotonicity and anti-downgrade protection

A node must never revert from v12 to v11 simply because an old v11 event arrived late. Compare sequences within scope and enforce forward progression during normal workflows.

~~~text
if incoming.sequence < active.sequence:
    reject as stale
else if incoming.sequence == active.sequence:
    require same digest; otherwise conflict
else:
    validate and prepare incoming version
~~~

Identical sequence numbers with different digests signal a critical conflict: one version ID maps to two contents. Never silently pick whichever arrived last.

Rollbacks should also never be silent downgrades. If v12 has a bug and v11 semantics must return, publish **v13** carrying the restored/re-referenced bundle per contract. History then accurately shows v12 was once active and v13 restored prior behavior.

With branched or per-tenant policies, keep sequences scoped to their exact namespace. Never compare Acme's sequence numbers against Beta's or global policy counters as if they shared one counter.

## 13. Policy versions and authorization data versions must align

Suppose policy v12 requires `REPORT_EXPORTER`, yet a stale membership replica returns old role mappings. Even with the new policy, stale facts yield wrong grants. Conversely, old policy v11 combined with new ACL v21 creates unintended mixed snapshots.

Decision inputs can carry a version vector:

~~~json
{
  "policy": {
    "bundle_sequence": 12,
    "digest": "sha256:policy-digest"
  },
  "engine": {
    "version": "5.2.1",
    "schema": "schema-v3"
  },
  "subject_facts": {
    "membership_revision": 8,
    "role_definition_revision": 18
  },
  "resource_facts": {
    "resource_authz_revision": 21
  },
  "context": {
    "session_revision": 4
  }
}
~~~

This illustrates a **version vector**, not one scalar version. Not every policy needs every field, yet every dependency referenced by conditions belongs in the consistency contract.

Strategies:

- Read revisions from sufficiently fresh authoritative sources.
- When multiple stores lack shared transactions, define snapshot/version contracts or explicit bounded staleness.
- Never mix facts across incompatible versions without defined semantics.
- Whenever required facts cannot be verified, return ERROR/INDETERMINATE and fail closed at the PEP.
- Record used revisions in decision audits for investigation.

## 14. Caches must bind policy and fact versions

Cache keys keyed only by subject/action/resource serve stale outcomes after policies or ACLs change.

~~~text
authz:{tenant}:{subject}:{action}:{resource}:
  policySeq={policySeq}:
  membershipRev={membershipRev}:
  roleRev={roleRev}:
  resourceAuthzRev={resourceRev}:
  context={fingerprint}
~~~

When new requests read updated revisions, keys rotate automatically while old entries age out via TTL/LRU. This prevents stale hits **provided revision numbers themselves are read fresh enough**.

Eviction broadcasts help clear L1/L2 caches but cannot replace authoritative versioning; offline nodes miss broadcasts, and TTLs bound time rather than guaranteeing instant effect.

Never cache ERROR as ALLOW or DENY. Never let cached decisions outlive tokens, sessions, temporary grants, or context lifetimes. For sensitive actions, bypass decision caches and re-check permissions at commit time.

## 15. In-flight requests during policy changes

A subtle question: if a request starts while v11 is active, yet v12 activates before commit, which version governs?

Define rules by action type:

- **Short read requests:** may pin one policy snapshot at authorization time for intra-request consistency, if permitted by contract.
- **Long-running streams/downloads:** define rules at stream open, periodic re-checks, and whether revocations terminate active streams.
- **Async exports/jobs:** define checks at enqueue time, worker execution time, and download time.
- **Sensitive mutations:** re-check permissions and state at transaction/commit time or enforce version fences rejecting obsolete-policy commits.
- **Admin actions / policy publishing:** verify current versions/digests and approvals at commit time.

Requests should **pin** decision metadata:

~~~text
requestId
subjectId
action
resourceId
policySequence
policyDigest
membershipRevision
resourceAuthorizationRevision
decisionTime
~~~

Pinning keeps a single request internally consistent and auditable, yet never permits sensitive mutations to commit under revoked versions—that depends on revocation contracts and commit-time checks.

## 16. Rollbacks are new audited versions

Example:

~~~text
v11: pre-change policy
v12: policy overly broadening export permissions
v13: restores logic near v11 after incident discovery
~~~

Never delete v12 or overwrite v12 with v11's bytes. Preserve v12's snapshot and digest to investigate requests evaluated while v12 was live.

Rollbacks require:

- Requester, approver, and incident rationale.
- A new bundle carrying a new sequence and digest.
- Engine/schema compatibility checks.
- Target scope and activation verification.
- Minimum version/fencing if v12 must be actively fenced out.
- Re-checking decision caches and fact revisions.
- Auditing when each node left the faulty version.
- Post-incident review of data accessed or modified while v12 was active.

Rollbacks cannot un-read or un-download leaked data. If v12 permitted unauthorized exports, investigate export jobs and generated files; v13 only stops ongoing exposure.

## 17. Multi-region and replication lag

In multi-region deployments, the control plane may publish in region A first, then replicate bundles to regions B/C. Latency-based routing can send the same user to regions running different versions.

Options:

1. **Regional activation tracking:** each region reports its active version/digest.
2. **Global barriers:** permit sensitive actions only after all mandatory regions reach the minimum version.
3. **Version-aware routing:** route requests to up-to-date regions during rollouts.
4. **Bounded staleness:** allow low-sensitivity actions on older versions within approved bounds.
5. **Emergency deny/fence:** push a minimal authoritative revocation epoch/guard.

Distinguish successful bundle replication from actual PDP activation. Region B might have downloaded v12 without loading it; registry replicas showing v12 do not prove the data plane enforces it.

During network partitions, systems cannot simultaneously serve sensitive actions everywhere and guarantee every node holds the latest version. Policy must choose between availability and blocking until consistency recovers.

## 18. Availability when new versions cannot be fetched

A PDP may lose access to the registry or version service. Handling depends on action sensitivity and consistency contracts:

| Situation | Handling |
|---|---|
| Node holds verified bundle within bounded staleness for low-risk reads | May continue per contract; emit metrics |
| Node lacks minimum version for sensitive action | Fence/route/reject; never authorize via stale policy |
| Unable to verify digest/signature | Do not activate bundle |
| Policy schema incompatible with engine | Keep unactivated; report error |
| PIP fails to fetch mandatory membership/ACL | ERROR; never authorize from guessed attributes |
| Control plane temporarily offline, no emergency revocation | Data plane may continue active bundle if contract permits |
| Emergency revocation during partition | Enforce reliable barriers/fences or block affected actions |
| Partial rollout succeeds on subset of nodes | Report PARTIAL status, never global VERIFIED |

**Fail closed does not mean shutting down the whole system.** Restrict fail-closed behavior to impacted actions while letting public or low-risk paths follow separate policies. Conversely, never use availability as an excuse to accept stale ALLOWs universally.

## 19. PEPs and PDPs must know each other's versions

When PEPs call remote PDPs, responses should return version metadata:

~~~json
{
  "decision": "ALLOW",
  "policy_id": "document-access",
  "policy_sequence": 12,
  "policy_digest": "sha256:example-digest",
  "engine_version": "5.2.1",
  "input_revision": {
    "membership": 8,
    "resource_acl": 21
  },
  "decision_id": "dec-771"
}
~~~

The PEP can check whether the response meets the action's minimum version/freshness requirement. If the PDP returns v11 while the request demands at least v12, the PEP must refuse to honor v11's ALLOW.

For embedded PDPs, tie version metadata to atomically swapped evaluator instances. For distributed PDPs, authenticate response origins and block stale/replayed responses outside contract bounds.

With multiple independent PEPs, standardize protocol versions, action names, tenant scoping, ERROR handling, and obligations. One service emitting ALLOW while downstream services misinterpret obligations causes enforcement inconsistency too.

## 20. Policy compatibility and schema evolution

A new bundle may reference a new attribute `subject.clearance_rank` or function `isManagedDevice`. Older PDPs unfamiliar with that attribute/function must never silently ignore the condition.

Example:

~~~text
v11:
  allow document.export if hasPermission("document.export")

v12:
  allow document.export if
    hasPermission("document.export")
    AND subject.deviceTrust == "MANAGED"
~~~

If an old engine ignores unknown `deviceTrust` or treats it as true, v12 accidentally widens access. Conversely, treating any unknown attribute as false can cause outages. Contracts should reject unknown fields/functions as validation errors or ERROR/INDETERMINATE; incompatible bundles must never activate.

Migration sequence:

1. Deploy PIPs/PEPs supporting the new fields/functions first.
2. Verify capability versions across all targets.
3. Publish policy bundles using the new capabilities.
4. Fence out targets lacking support.
5. Verify activation and tests.
6. Retire legacy code/fields afterward on schedule.

Specify schema versions and engine compatibility ranges in manifests rather than assuming "it's the same YAML file so every node can run it."

## 21. Monitoring and auditing version consistency

Operational metrics should include:

~~~text
authorization_policy_active_sequence{region="a",scope="tenant"} 12
authorization_policy_stale_targets_total 2
authorization_policy_activation_lag_seconds 3.4
authorization_policy_digest_mismatch_total 0
authorization_policy_eval_error_total 7
authorization_policy_min_version_rejected_total 4
~~~

Metric names are illustrative. Avoid high-cardinality labels like raw user IDs, resource IDs, or sensitive tenant IDs; use region, action class, policy family, or tenant tier where helpful.

Decision audits should capture:

- Request/trace ID and actor reference.
- Action, safe resource type/reference, tenant scope.
- Decision ALLOW/DENY/ERROR.
- Policy ID, sequence, digest, and engine/schema versions.
- Membership/role/ACL/resource revisions used.
- PDP target/region and decision source (local/remote/cache).
- Evaluation timestamp and actual outcome.

Rollout events should record publisher, approved digest, targets activated, stale targets, and completion time. Trace/correlation IDs link multi-service decisions and versions across hops.

Never log tokens, credentials, sensitive policy contents, or full raw inputs without clear authorization and access controls. Audit stores also require retention, integrity, and read access controls.

## 22. Testing version consistency

Build a test environment with at least two API/PDP instances and two tenants, plus policies v11/v12/v13, membership revisions 7/8, ACL revisions 3/4, a bundle registry, a delay/duplicate/reorder-capable event bus, and controllable clocks.

| Scenario | Expected outcome |
| --- | --- |
| Both PDPs active on v12, identical input snapshot | Equivalent decisions |
| PDP-A v12, PDP-B v11 mid-rollout | Target versions visible; actions fenced or bounded-stale per contract |
| Publish v12 before PDPs activate | System does not report global activation |
| Bundle digest mismatches manifest | Rejected, never activated |
| Approver approves digest A, deploy attempts digest B | Publish/activation blocked |
| Engine lacks required schema/function | Never activates |
| v12 event arrives before v11 | Active sequence never regresses |
| Same sequence with different digests | Conflict / security alert |
| Offline node misses invalidation | Never uses stale versions past freshness/min-version bounds |
| One region active v12, another v11 | Global status is PARTIAL; actions obey policy |
| Role revoked without policy version change | Updated membership revision flips decision |
| Policy updates while ACL revision is stale | Incompatible snapshot rejected if sync required |
| Cache key omits policy sequence | Test catches v11 decision leaking under v12 |
| Request authorized under v11 commits post-revocation barrier | Sensitive mutation blocked/rechecked |
| Rollback v12 via v13 | v12 history preserved; v13 carries new digest |
| PDP times out needing fresh version | Rejects stale ALLOW beyond contract |
| Control plane offline, node holds valid bundle | Obeys bounded-staleness / degraded-mode policy |
| Newly booted node | Fetches authoritative manifest/version before sensitive actions |
| Tenant Acme publishes policy | Beta/global policies remain untouched |
| Decision audit | Captures policy digest, engine, and fact revisions |
| PEP requires min version 12, PDP returns v11 ALLOW | PEP refuses to execute |
| Search/export/worker uses different policy than read API | Integration test catches enforcement mismatch |

### Automated invariants

~~~text
assert activated_bundle_digest == approved_bundle_digest
assert active_sequence_never_decreases_within_same_scope
assert same_input_snapshot_and_same_engine_policy -> same_decision
assert request_policy_sequence >= action_minimum_sequence
assert decision_audit_contains_policy_and_fact_versions
assert incompatible_bundle_never_becomes_active
assert rollback_creates_new_version_and_preserves_old_history
assert sensitive_action_never_uses_stale_allow_beyond_contract
assert tenant_policy_update_does_not_change_unrelated_scope
~~~

Do not stop at parser or controller unit tests. Run integration tests across real PEPs, multi-instance/multi-region simulations, caches, workers, search, and exports, verifying both **decisions** and **side effects**.

## 23. Hands-on exercise: deploying policy v12 across multiple PDPs

A SaaS hosts tenants Acme and Beta. Policy `document-access` v11 permits `REPORT_VIEWER` to read same-tenant documents. v12 adds a clearance condition and revokes reading `RESTRICTED` documents for that role. Three PDPs run: two in region A, one in region B; the API has an L1 decision cache and PIP membership/ACL lookups.

Requirements:

1. Define v11/v12 manifests, policy scopes, sequences, digests, and engine/schema compatibility.
2. Design draft/approved/published/distributing/active/verified lifecycle states.
3. Define distinct consistency contracts for `document.read`, `document.export`, and `policy.publish`.
4. Design canary/rolling rollout and verification that each target activated the exact digest.
5. Define minimum-version fencing for sensitive actions during rollout.
6. Bind membership revisions, ACL revisions, and policy sequences across decisions, caches, and audits.
7. Simulate out-of-order events, offline nodes, cache-fill races, region partitions, and legacy engines.
8. Design rollback via v13 while preserving evidence of requests served under v12.
9. Write an integration test proving users cannot read RESTRICTED documents once the revocation barrier takes effect.
10. Specify behavior when the control plane is down while the data plane holds active bundles.

### Pre-release checklist

- Are approved, published, and target-activated versions clearly distinguished?
- Do bundles have immutable digests with approvals bound to exact digests and scopes?
- Are policy schemas, engine versions, and function/attribute dependencies compatible?
- Are version sequences monotonic within exact policy scopes?
- Are per-action consistency contracts and clock start points clear?
- Do sensitive requests enforce minimum versions or revocation barriers?
- Are membership, role, ACL, and resource revisions tracked alongside policy versions?
- Do L1/L2 caches include versions and handle nodes that missed events?
- Are multi-region partial rollouts surfaced accurately?
- Do rollbacks create new versions without erasing history?
- Do PEPs check PDP versions/freshness and reject stale ALLOWs?
- Can audits reconstruct exact policy, engine, and fact versions used?
- Do integration tests simulate partitions, races, downgrades, and side effects?

**Key takeaway:** **Version consistency ensures enforcement points decide using the exact policy versions and permission facts the system committed to.** Publishing is not activating, and one node activating does not update the whole cluster. Success requires immutable bundles, digest-bound approvals, acknowledged rollouts, monotonic versions, membership/ACL revisions, action-specific consistency contracts, fencing where needed, history-preserving rollbacks, and distributed testing. For sensitive actions, never honor stale ALLOWs past defined bounds merely to preserve availability.
