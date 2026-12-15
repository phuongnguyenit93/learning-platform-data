# Distributed policy consistency — Authorization policy consistency in microservices

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, access decisions rely on **subject, action, resource, and context**. When an application is split into multiple microservices, a single request may traverse an API gateway, business services, data services, and background workers. These components may run multiple replicas, hold caches, or rely on asynchronously synchronized policy bundles and authorization attributes.

**Distributed policy consistency** is the challenge of ensuring authorization enforcement points reach decisions aligned with **authoritative policies and permission evidence**, even when policies, roles, ACLs, tenant memberships, resource states, or contexts change while a request flows across multiple services.

For example: at 09:00, Bob holds the `finance_approver@org_a` role. At 09:01, an administrator revokes Bob's role. The gateway receives the revocation notice, yet `invoice-service` still uses a stale cache and `export-worker` has not received the event. If a request still receives `Permit` at a downstream service, the system risks a **stale allow**: continuing to grant access after the authority source has revoked it.

> **Core invariant:** Never turn a copy of policy/permissions that is **stale, incomplete, unverifiable, or inconsistent with the committed consistency boundary** into `Permit` evidence. For sensitive actions, the PEP must know it is evaluating **sufficiently fresh and consistent permission evidence**, or reject execution under **fail closed**.

This lesson uses a multi-tenant SaaS scenario managing invoices and documents. Version numbers, latencies, APIs, and code examples are **illustrative assumptions for learning**; they are not default guarantees of any specific IAM, broker, or database platform.

## 1. Learning objectives

After this lesson, learners can:

1. Distinguish **policy definition consistency**, **permission facts consistency**, **decision freshness**, and **business state consistency**.
2. Explain the risks of **stale allow**, **stale deny**, version skew, partial rollouts, lost invalidations, and divergent decisions across services.
3. Compare central PDP, embedded PDP, sidecars, and policy bundles regarding availability, latency, and version control.
4. Design policy revisions, authority revisions, consistency tokens, and decision validity windows.
5. Clearly specify **revocation semantics/SLAs** and choose fail-closed when the required consistency level cannot be proven.
6. Apply PEPs at every trust boundary, not just the gateway; combine RBAC/ABAC, ACLs, tenants, SoD, and per-object permissions.
7. Safely implement policy rollouts, cache invalidation, event propagation, transaction guards, and asynchronous workers.
8. Build multi-service tests with delays, reordering, partitions, crashes, and concurrent revocations proving **zero unauthorized side effects**.

## 2. Why do distributed systems make authorization hard?

In a monolith with a single database, looking up roles, ACLs, and updating entities can sometimes happen within the same transaction. In microservices, decision sources are often distributed:

```text
Browser/Client
    |
    v
API Gateway (authenticate, route gate, cached capabilities)
    |
    v
invoice-service (document/invoice business policy, own DB)
    |
    +--> identity-service (user, role, membership)
    +--> authorization-service (PDP, policy version)
    +--> acl-service (grants, relation/owner)
    +--> event bus (revocations, policy updates)
    |
    +--> export-worker (async, workload credential)
```

Each component may:

- Receive policy bundles at different times.
- Read memberships from caches or replicas with varying lag.
- Run different policy evaluator versions.
- Trust role claims inside unexpired tokens.
- Receive revocation events late, duplicated, or out of order.
- Update resources and permission facts in separate transactions.
- Execute commands after user permissions have already changed.
- Lose connectivity to the policy/PIP source while retaining a stale copy.

**A correct decision at service A does not prove the decision at service B is correct**, especially if B performs a different action, reads different fields, or trusts a stale data snapshot.

## 3. Four layers of "consistency" that must not be conflated

| Layer | Data needing consistency | Typical failure |
| --- | --- | --- |
| **Policy definition** | RBAC/ABAC rules, deny-overrides, action mappings, obligations | Gateway applies `policy-v12`, service applies `policy-v11` |
| **Authorization facts** | Roles, memberships, owners, ACLs/grants, tenant state, relations, delegations | Role revoked in identity DB yet PIP cache still says `active=true` |
| **Decision freshness** | Cached `Permit/Deny` results and trust window | Cached `Permit` still used post-revocation |
| **Business state** | Invoice status/version, amount, creator, SoD workflow | PDP saw `submitted`, yet by commit it was `cancelled` |

A system can synchronize **policy code** perfectly and still grant wrongful access due to a stale **membership cache**. Conversely, updated roles/ACLs still yield conflicting decisions if two services apply different rule versions.

### Example: two services with identical policy yet different facts

```text
Policy version at gateway: v12
Policy version at invoice-service: v12

Gateway's membership snapshot: Bob = viewer (rev 81)
Invoice-service cache: Bob = approver (rev 80)

Outcome:
  Gateway may Deny.
  If an internal call path bypasses the gateway:
    invoice-service may stale Permit.
```

The crux is that **policy version does not encompass every permission fact**. Some systems must distinguish revisions per policy, principal/tenant membership, grant set, and resource.

## 4. Running example: Bob, an invoice, and three services

Suppose:

```text
Tenant org_a:
  Alice: invoice creator
  Bob: finance_approver, limit 50M VND
  invoice_a7:
    creatorId = Alice
    amountVnd = 12_000_000
    status = submitted
    version = 17

Tenant org_b:
  Lan: finance_approver@org_b
  invoice_b9: private to org_b

Microservices:
  gateway
  invoice-service + invoice DB
  identity-service + membership DB
  authorization-service / PDP
  export-worker + message broker
```

Illustrative policy:

1. `invoice:approve` requires role `finance_approver` **in the invoice's real tenant**.
2. Bob cannot approve an invoice created by Bob himself (SoD).
3. `status=submitted`, amount does not exceed limit, and MFA remains valid.
4. Explicit deny/suspended tenant takes precedence when specified by policy.
5. `invoice:export` is a **distinct** action from `invoice:approve`.
6. Workers hold technical capabilities only within granted scope; workload rights never replace actor business permissions.

In the example, when Bob's role is revoked, all **new** invoice approval requests must be blocked per the policy **revocation takes effect before business commit**. For in-flight requests, explicitly define the commit point and how permission data is guarded; "a revoke event was published" alone does not prove this guard.

## 5. Anomalies to recognize

| Anomaly | Interpretation | Risk |
| --- | --- | --- |
| **Stale allow** | Permission revoked yet replica/cache still returns `Permit` | Unauthorized data read or write |
| **Stale deny** | New permission granted yet replica has not updated | Legitimate user blocked |
| **Version skew** | Gateway/PDP/sidecar run different policy versions | Inconsistent decisions |
| **Mixed-version evaluation** | Rules from v12 paired with incompatible snapshot grants/attributes | Deciding on semantics that never coexisted at a single moment |
| **Out-of-order updates** | Event rev 102 arrives before rev 101, consumer applies 101 later | Reverts to old authority |
| **Lost invalidation** | Revocation event lost, cached `Permit` never cleared | Expired authority stays usable |
| **Split brain / partition** | One region cannot reach authority source | Cannot prove freshness |
| **Cache key collision** | Decision for `Bob@A` reused for `Bob@B` or `Alice@A` | Cross-tenant/BOLA |
| **TOCTOU** | Permit at check time, rights/state change before commit | Writes violating policy |
| **Async drift** | Command enqueued under old role, worker executes post-revocation | Delayed unauthorized side effects |
| **Policy downgrade** | Replica accepts unapproved rollback/old version | Drops new deny rules |

**Stale deny** primarily affects availability/UX; **stale allow** directly threatens security. Consequently, staleness tolerances for `Permit` are typically stricter depending on action and data.

## 6. Revocation timeline and divergent "Permit" outcomes

```mermaid
sequenceDiagram
  participant Admin as Tenant Admin
  participant Identity as Identity/Permission DB
  participant Bus as Event Bus
  participant Gateway as Gateway PEP
  participant Service as Invoice Service PEP
  participant DB as Invoice DB

  Admin->>Identity: Revoke Bob approver@org_a
  Identity->>Identity: Commit membership revision 81
  Identity-->>Bus: MembershipRevoked(rev=81)
  Bus-->>Gateway: update rev 81
  Note over Service: local cache still at rev 80
  Gateway->>Service: Internal request to invoice_a7
  Service->>Service: cache v80 -> stale Permit
  Service->>DB: UPDATE status approved
  Bus-->>Service: revoke rev 81 arrives late
```

Emitting an event **post-commit** aids invalidation, **but asynchronous delivery does not eliminate stale allows during the lag window**. Choose a consistency model that matches the risk and revocation commitment rather than merely adding another subscriber.

### What if the gateway already Denied?

For requests traversing the gateway where the gateway genuinely blocks them, they never reach the service. Yet the service **still needs its own PEP**: internal APIs, message workers, test harnesses, admin routes, gRPC, or other services may call directly. The gateway does not cover every execution path.

## 7. Three primary consistency models

| Model | Expectation | Advantages | Risks/trade-offs |
| --- | --- | --- | --- |
| **Strong/linearizable authority read** | After a committed revocation, every check observes the change in defined order | Minimizes stale allows when properly used across all PEPs | Latency, dependency on authority source, reduced availability on partitions |
| **Bounded staleness** | Allows stale facts up to a defined, measured window | Optimizes latency/availability | Unsuitable when immediate revocation is needed for sensitive actions |
| **Eventual consistency** | Replicas converge once updates cease and connectivity recovers | Scalability, local evaluation | No hard upper bound on stale allows without additional guards |

### Calling a "central PDP" does not automatically give strong consistency

If the PDP is centralized yet reads roles/ACLs from a lagging read replica, or the PEP caches `Permit` for long periods, the overall system **lacks strong authorization consistency**. A sound design must address all pieces:

- Authority source with appropriate ordering/commit mechanisms.
- PIP receiving sufficiently fresh data consistent with policy.
- PEPs never bypassing or reusing decisions past validity.
- Final actions guarded against relevant facts right before commit.
- Read/worker/gRPC paths honoring equivalent boundaries.

### Eventual consistency does not mean "accepting wrong access"

It can be reasonable for UI capability hints or low-sensitivity statistics, **yet high-risk actions must be constrained or rejected** when required freshness cannot be proven. Never invoke "eventually consistent system" as an excuse to ignore revocation requirements.

## 8. Choosing consistency by action risk

An illustrative policy matrix (architectural guidance only, not a universal default):

| Action | Risk | Enforcement choice |
| --- | --- | --- |
| Show/hide UI buttons | UX, not a security boundary | Short capability cache with refresh is fine |
| `document:read-metadata` | Info disclosure on stale allow | Re-check at API, freshness matched to classification |
| Private `document:read-content` | Sensitive data leak | Fresh PDP/PIP or version fence; no fallback on source error |
| `invoice:approve` | Financial state transition | Current check + transaction/authority guard |
| `member:grant-admin` | Privilege escalation | Strong authority + audit + SoD if needed |
| `tenant:delete` | Data destruction | Fresh authority, step-up/MFA, separate approval, guard |
| `export:download` | Bulk data exfiltration | Check downloader, tenant/fields, expiry/revocation, and capability binding |

**Least privilege principle:** Do not force every UI page to make linearizable authority reads when risk is low, yet never turn a cache used for rendering buttons into proof for executing an approval.

## 9. Revocation semantics must be defined before implementation

Questions a design must answer:

1. **Effective point:** Does revocation take effect when the membership transaction commits, upon a PDP revision fence, or after a published propagation SLA?
2. **Scope:** Does revocation affect new requests, in-flight requests, enqueued jobs, signed URLs, or already-issued capabilities?
3. **Maximum lag:** Does the system guarantee immediate revocation, within a bounded SLA, or best effort only?
4. **Source errors:** If the PIP is unavailable, which actions are blocked and what responses are returned?
5. **Evidence:** Which logs/revisions prove the PEP evaluated authority post-revocation?
6. **Paths:** Do APIs, gRPC, workers, exports, downloads, and internal services share the same guarantee?

### Be cautious with "instant revocation" promises

To guarantee zero unauthorized business commits past a revocation milestone, you need proper synchronization/serialization **between authority updates and business commits**. A version check in the invoice DB unlinked from the membership DB **does not automatically** prove this. When sources live in two independent systems, you may need a coordinator, a transaction-compatible authority store, leases/revocation barriers, or a declared bounded-consistency window.

For data already streamed to a client before revocation, already-sent bytes cannot be recalled. Define **request start, authorization check, stream start, and commit boundary** when stating SLAs.

## 10. Central PDP, sidecar, and embedded policy engine

| Architecture | How it works | Advantages | Weaknesses to mitigate |
| --- | --- | --- | --- |
| **Central PDP** | All services call an authorization API | Centralized policy management, easy auditing | Latency, availability, PIP replicas/caches can still go stale |
| **Sidecar PDP** | Each service runs a local engine receiving policy/data updates | Low latency, scales with services | Version skew, delta gaps, rollout/revocation propagation |
| **Embedded library/SDK** | Policy evaluator runs in-process | Zero network hop per evaluation | Policy updates require rollout/refresh and SDK version checks |
| **Hybrid** | Local evaluator for low-risk; central/fenced check for high-risk | Balances latency and risk | Must classify actions accurately without self-downgrading |

The **PDP** decides; the **PEP** at the service must still enforce the outcome. In any model, the PIP (principal/resource/context attributes) must come from trusted sources. Consistency cannot be achieved by syncing policy files while ignoring role/ACL revocations.

### Do not let services pick arbitrary policies

The `invoice:approve` action must be named uniformly. If Gateway uses `approve` while the service uses `invoice:update`, they can yield different outcomes under the same policy version. Maintain a **permission vocabulary**, resource scoping, policy combining rules, and a unified contract.

## 11. Policy source of truth and policy distribution

A common pipeline:

```mermaid
flowchart TD
  A["PAP: review/approve policy change"] --> B["Build immutable policy bundle"]
  B --> C["Sign + digest + revision"]
  C --> D["Publish authoritative manifest"]
  D --> E["Regional policy distributor"]
  E --> F["Gateway/PEP sidecar"]
  E --> G["Invoice service PDP"]
  E --> H["Worker PDP"]
  F --> I["Verify + stage + atomic activate"]
  G --> J["Verify + stage + atomic activate"]
  H --> K["Verify + stage + atomic activate"]
```

Components:

- **PAP/source of truth:** governs, reviews, approves, and stores policy history.
- **Immutable bundle:** policy artifact identified by revision and digest.
- **Distribution:** delivers bundles to replicas, managing retries/acks/observability.
- **Consumer validator:** verifies issuer, signature/integrity, compatibility, and semantic constraints.
- **Activation:** atomically switches from the old complete bundle to the new complete bundle.
- **PEP:** refuses to serve actions with revisions below the mandatory minimum.

Never overwrite policy files line-by-line while the evaluator is running, as that creates **mixed-version evaluation** (some new rules, some old rules). Stage and validate **the complete bundle**, then flip the active pointer atomically.

## 12. Policy revision, digest, and activation fence

An illustrative manifest:

```json
{
  "bundleId": "invoice-policy",
  "revision": 42,
  "contentDigest": "sha256:...actual-digest-from-trusted-build...",
  "issuer": "authorized-policy-publisher",
  "schemaVersion": 2,
  "minimumEvaluatorVersion": 5,
  "activatedAt": "2026-11-28T09:00:00Z",
  "tenantScope": ["org_a", "org_b"],
  "signature": "signature-over-canonical-manifest-and-bundle"
}
```

This is a **structural illustration**, not a real signed bundle. In production:

- Signature/digest must be verified with a trusted issuer key and canonical representation.
- Revisions are ordered **within their respective authority/bundle scope**. Never compare `v42` of different policies as the same counter.
- Bundles must match evaluator/schema compatibility with semantic tests.
- Replicas must not self-apply rollbacks/downgrades from old messages; a rollback is a **new authorized revision** with rationale and audit.
- Activation timestamps from trusted authorities do not replace clock/ordering checks; never decide using client timestamps.
- `tenantScope`, if present, must be verified and bounded; never let one tenant push policies for another tenant.

### "Higher version" is not necessarily enough

`Revision 43 > 42` only says the bundle is newer in an ordered stream. It **does not prove** the PIP holds fresh memberships/grants, or that the evaluator version understands new rules properly. Check both compatibility and permission fact sources.

## 13. Version vectors: policies differ from authorization data

A decision may depend on:

```text
policyRevision          = 42
principalMembershipRev  = 81
tenantSettingsRev       = 26
resourceAclRev          = 103
resourceStateVersion    = 18
sessionAssuranceRev     = 7
evaluatedAt             = trusted server timestamp
```

These revisions **are not a single number**. A revision vector can represent them:

```ts
type AuthorizationRevision = {
  policy: { bundleId: string; revision: number; digest: string };
  membership: { tenantId: string; principalId: string; revision: number };
  tenant: { tenantId: string; revision: number };
  resourceAcl: { tenantId: string; resourceId: string; revision: number };
  resource: { tenantId: string; resourceId: string; version: number };
};
```

**Never compute `max(revision)`.** Counters belong to separate namespaces and must be compared per component from its exact source. And **matching vectors do not automatically create a consistent distributed snapshot**: if dependencies mutate concurrently across stores, two revisions read at different moments may never have been valid simultaneously.

When strong consistency is needed, require **a snapshot/transaction with proven causal relationships**, fencing tokens from the authority, a coordination protocol, or a genuinely implemented consistency model. Do not just add a revision number to JSON and call it "strong consistency".

## 14. Consistency tokens: protecting the path across services

A token issued by an authority/gateway **after authentication checks** can carry minimum freshness constraints:

```json
{
  "subject": "user_bob",
  "tenant": "org_a",
  "action": "invoice:approve",
  "resourceId": "invoice_a7",
  "policyBundle": "invoice-policy",
  "minimumPolicyRevision": 42,
  "minimumMembershipRevision": 81,
  "expiresAt": "2026-11-28T09:05:00Z",
  "issuer": "trusted-authz-authority"
}
```

**This is not a bearer permission to approve.** It only sets minimum **freshness/scope requirements** for the target service. Before using it:

1. Verify issuer, audience, signature/integrity, and expiry if the token carries verification mechanisms.
2. Bind subject/tenant/action/resource to the authenticated request and real resource.
3. Verify the service holds policy/fact versions meeting those constraints.
4. Still evaluate permissions against current policy and data, applying explicit denies.
5. Ensure the token cannot be reused across different tenants/actions/actors.

A client-fabricated token or an HTTP header `X-Min-Revision: 999` without a trusted origin **grants zero additional authority**. If a caller requests a higher version, the server may treat it strictly as a consistency requirement (potentially reducing availability), never as proof of permission.

### Avoid turning minimum revisions into a permission slip

If a replica knows rev 81 yet lacks a new deny rule or misses that the resource changed tenants, meeting `minimumMembershipRevision=81` still lacks sufficient evidence. The PEP must evaluate **all policy inputs** and consistency guarantees tied to the action.

## 15. Read-your-writes and bounded monotonic reads

In distributed data systems, several guarantees are useful:

- **Read-your-writes:** an admin who just revoked a role immediately sees their own change when reading back.
- **Monotonic reads:** a session that already observed revision 81 is not served revision 80 on a subsequent request.
- **Causal consistency:** a change depending on another policy/grant is never applied out of order before its prerequisite.
- **Linearizable checks:** decisions and related revocations are ordered properly.

However, **an admin's read-your-writes does not guarantee all workers have seen the revocation**. Similarly, per-client monotonic reads do not protect a background job that has never observed the new revision.

### Authz revision fence

An architecture can store a **minimum accepted authority revision** in a source checked mandatorily by the PEP. Once rev 81 takes effect, every operation requiring that right must prove it was not evaluated on rev 80. To implement properly:

- The fence must come from a trusted authority, not just an eventually consistent cache.
- Fence scope must match (principal + tenant + permission family/resource).
- The fence must be checked at **every mandatory PEP**, including workers and commit guards.
- Define behavior when the fence source is unavailable: do not execute actions carrying that risk.
- Guard races between reading the fence and committing via appropriate transactions/coordination.

Logging a revision without the PEP comparing it **will not** prevent stale allows.

## 16. Message/event invalidation and propagation failures

Suppose identity-service commits Bob's revocation and emits `MembershipRevoked`:

```text
Membership DB:
  Bob@org_a role approver -> inactive
  revision = 81
  COMMIT
       |
       v
Outbox "MembershipRevoked(Bob, org_a, rev=81)"
       |
       v
Broker -> gateway cache / PDP replica / invoice-service / worker
```

A **transactional outbox** avoids the case where the DB commits without a record to publish. It **does not** make broker delivery instantaneous or consumer event application flawless.

### What consumers must handle

| Scenario | Safe handling |
| --- | --- |
| Duplicate `rev=81` event | Idempotent; never double-apply state changes erroneously |
| `rev=82` arrives before `rev=81` | Never regress when rev 81 arrives afterward |
| Gap `rev=80→82` detected | Detect gap; resync authoritative snapshot, never assume rev 81 wasn't a revoke |
| Broker outage, revocation missed | Use TTL/fences/online checks per action risk; never pretend to be up-to-date |
| Invalid signature/producer | Reject/quarantine; do not update policy/facts |
| Tenant in event mismatches | Never arbitrarily invalidate/mutate another tenant's namespace |
| Subscriber crashes between apply and ACK | Idempotent replay; persist durable checkpoints |
| Snapshot resync during concurrent updates | Atomically swap state, avoiding restoring a stale snapshot |

### Sequences are not always per-principal counters

Versions may be global stream offsets, tenant revisions, or per-principal counters. Gap-detection logic must match whichever source guarantees ordering. With partitioned streams, **never compare offsets across different partitions** as if they shared one timeline.

## 17. Decision caching: keys, TTL, invalidation, and stale "Permits"

A decision cache must bind the exact boundary:

```text
cacheKey =
  principal + tenant + action + resource
  + policy/evaluator revision
  + membership/grant/ACL revision
  + relevant context (MFA assurance, time window, risk)
  + business state/version if policy depends on it
```

**You do not have to literally stuff every attribute into the key**, yet you must prove that keys and invalidations protect every input capable of changing the decision. Cache entries need:

- Explicit effect (`Permit/Deny`), policy version, and proof/revision context.
- Expiry never exceeding related grant/session/ABAC condition lifetimes.
- Full principal/tenant/resource/action scoping.
- Invalidation/revision checks when revocations/owners/roles/policies change.
- No reuse across different MFA sessions or purposes if policy depends on them.

### Caching "Deny" also has a cost

Stale `Deny` caches can delay newly granted permissions (stale deny). Depending on SLA, short TTLs or invalidation may be used. However, never **fail open** to `Permit` on cache misses/PDP errors just to avoid stale denies.

### A 30-second TTL is not instant revocation

If a PEP still serves stale `Permit` for up to 30 seconds post-revocation, that is **30-second bounded staleness** (assuming properly managed caches and clocks), not "instant revocation". If a cache lingers longer or in-flight requests still commit, the real guarantee is even weaker. Measure and test across all services.

## 18. Combining policy bundles with permission data

Never treat a policy bundle file as the entirety of authorization. A PDP usually needs:

```text
Policy rule:
  allow invoice:approve iff
    membership.role = finance_approver
    AND membership.tenant = invoice.tenant
    AND invoice.status = submitted
    AND invoice.creator != actor
    AND invoice.amount <= approvalLimit
    AND MFA recent
    AND NOT explicitDeny

Dynamic facts:
  identity/membership service
  invoice DB
  ACL/deny service
  session assurance service
```

If policy bundle v42 has the right rules yet `membership.role` comes from rev 80, results can still be stale. If membership rev 81 arrived yet the invoice snapshot predates cancellation, results can still be wrong. **Consistency must cover all inputs affecting the real decision, not just the policy file.**

## 19. PEPs at every trust boundary, not just the gateway

In microservices, the gateway commonly handles authentication and route-level checks. Yet business services must **enforce their own** object-level and tenant-level policies for the actions they actually perform.

```mermaid
sequenceDiagram
  participant U as Bob / Client
  participant G as Gateway PEP
  participant I as Invoice Service PEP
  participant P as PDP/PIP
  participant W as Export Worker PEP
  participant D as Business DB
  U->>G: POST invoice_a7/approve
  G->>P: Verify coarse permission + freshness
  P-->>G: Gate decision
  G->>I: Authenticated actor/workload context
  I->>D: Load invoice facts + tenant
  I->>P: Decide invoice:approve on actual object
  P-->>I: Permit + revision evidence
  I->>D: Guard current authority/state + commit
  Note over W: Later worker executes separate action
  W->>P: Check workload + delegated action/scope
  P-->>W: Current scoped decision
```

### Why gateway checks are insufficient

- The gateway may not know whether the invoice is currently `submitted` or `cancelled`.
- The gateway may only know `role=approver` without knowing which tenant it belongs to.
- Internal APIs may be called by workers or other services, bypassing the public gateway.
- A gateway `Permit` for `invoice:read` does not grant downstream `invoice:export`.
- MFA, ACLs, SoD, or resource classification may be resolved at another service.
- Policies/facts can change between the gateway and the service.

**Principle:** The gateway decides what it has evidence for; the target service protects its own operations. Never push the gateway's `Permit` into a header and let all downstream services treat it as sufficient authority.

## 20. Decision evidence and PEP duties

A PDP response may include:

```json
{
  "effect": "Permit",
  "subjectId": "user_bob",
  "action": "invoice:approve",
  "resource": {
    "tenantId": "org_a",
    "type": "invoice",
    "id": "invoice_a7"
  },
  "policy": {
    "bundleId": "invoice-policy",
    "revision": 42,
    "digest": "sha256:trusted-bundle-digest"
  },
  "authority": {
    "membershipRevision": 81,
    "aclRevision": 103,
    "tenantRevision": 26,
    "invoiceVersion": 18
  },
  "decisionId": "dec_881",
  "evaluatedAt": "2026-11-28T09:01:40Z",
  "expiresAt": "2026-11-28T09:01:45Z",
  "obligations": ["verify-commit-revision", "audit-approval"]
}
```

This is a **representation template**, not a self-validating security certificate. You must:

1. Verify the decision came from a **trusted PDP** via an authenticated channel or valid attestation.
2. Bind subject/action/tenant/resource to the executing request.
3. Verify policy revision/digest and facts satisfy freshness/consistency requirements.
4. Ensure the decision is unexpired and not invalidated by a relevant authority change.
5. Enforce all mandatory obligations such as auditing, MFA step-up, or commit guards.
6. Never reuse the decision for another action/resource/tenant/actor.
7. Treat `Permit` as a **pre-execution condition**, not proof of business commit.

### Deny, NotApplicable, and Indeterminate

| PDP effect | Meaning | What PEP must do |
| --- | --- | --- |
| `Permit` | Permission proven under snapshot/consistency contract | Check obligations and commit guards before acting |
| `Deny` | Specific rule/authority forbids access | Do not execute |
| `NotApplicable` | No matching granting policy found | **Deny by default**, do not execute |
| `Indeterminate` | Unable to evaluate fully: source error, inconsistent snapshot, missing evidence | Do not execute; fail safely with observability |

**Fail closed does not mean every error is 403.** PIP outages may return `503` so clients retry sensibly, yet never fall back to a stale cached `Permit`.

## 21. TypeScript: representing policy evidence and freshness

The illustrative example below handles `invoice:approve` within a tenant and requires high consistency. Revisions come from trusted sources; the code illustrates integration points, not a distributed transaction algorithm itself.

```ts
type VerifiedActor = {
  principalId: string;
  active: boolean;
  workloadCallerId: string;
  mfaRecent: boolean;
};

type InvoiceFacts = {
  id: string;
  tenantId: string;
  creatorId: string;
  status: "draft" | "submitted" | "approved" | "cancelled";
  amountVnd: bigint;
  version: number;
};

type AuthorityRevision = {
  policyBundleId: "invoice-policy";
  policyRevision: number;
  policyDigest: string;
  membershipRevision: number;
  aclRevision: number;
  tenantRevision: number;
  resourceVersion: number;
};

type Decision =
  | {
      effect: "Permit";
      subjectId: string;
      action: "invoice:approve";
      resourceId: string;
      tenantId: string;
      revision: AuthorityRevision;
      evaluatedAtMs: number;
      expiresAtMs: number;
      obligations: readonly string[];
    }
  | {
      effect: "Deny" | "NotApplicable";
      reason: string;
    }
  | {
      effect: "Indeterminate";
      reason: "POLICY_STALE" | "FACTS_UNAVAILABLE" |
        "INCONSISTENT_SNAPSHOT" | "UNVERIFIED_AUTHORITY";
    };

type TrustedFreshnessRequirement = {
  issuer: "trusted-authz-authority";
  subjectId: string;
  tenantId: string;
  action: "invoice:approve";
  resourceId: string;
  minPolicyRevision: number;
  minMembershipRevision: number;
  expiresAtMs: number;
};

const MAX_DECISION_AGE_MS = 5_000; // Illustrative value, not a real SLA.
```

**Note:** `minMembershipRevision` only constrains one component. For actions depending on ACL/resource/tenant, the consistency evaluator must also check those dependencies, or return `Indeterminate` if a reliable snapshot cannot be formed.

### Helper checking that a decision binds the exact request

```ts
function decisionMatchesRequest(
  d: Decision,
  actor: VerifiedActor,
  invoice: InvoiceFacts,
  trustedNowMs: number
): d is Extract<Decision, { effect: "Permit" }> {
  return d.effect === "Permit" &&
    d.subjectId === actor.principalId &&
    d.action === "invoice:approve" &&
    d.resourceId === invoice.id &&
    d.tenantId === invoice.tenantId &&
    d.revision.resourceVersion === invoice.version &&
    d.evaluatedAtMs <= trustedNowMs &&
    trustedNowMs - d.evaluatedAtMs <= MAX_DECISION_AGE_MS &&
    d.expiresAtMs > trustedNowMs;
}
```

The function only checks **binding, decision age, and basic expiry**; it does not verify `policyDigest`, ensure fact sources aren't stale, or eliminate revocation races. The 5-second age cap is a TTL example, **not proof of instant revocation**. This function **is not complete authorization**; a `true` result must combine with a trusted-source PDP and action-specific consistency guards.

## 22. TypeScript: fail-closed microservice handler

```ts
// Pseudocode. Authn, PDP/PIP, trust validation, repository, and
// transaction/consistency services are implemented by the application.
async function approveInvoiceHandler(req: Request, reply: Reply) {
  const requestId = makeTrustedRequestId();
  const actor: VerifiedActor | null = await authenticateUserAndWorkload(req);
  if (!actor || !actor.active) {
    return reply.status(401).send({
      error: "UNAUTHENTICATED_OR_INACTIVE", requestId
    });
  }

  const invoiceId = parseInvoiceId(req.params.invoiceId);
  if (!invoiceId) {
    return reply.status(404).send({ error: "NOT_FOUND", requestId });
  }

  let invoice: InvoiceFacts | null;
  let requirement: TrustedFreshnessRequirement;
  let decision: Decision;
  try {
    invoice = await invoices.loadFactsByVerifiedGlobalId(invoiceId);
    if (!invoice) {
      return reply.status(404).send({ error: "NOT_FOUND", requestId });
    }

    // Fetch from authority, not a caller-supplied header.
    requirement = await authority.issueRequiredFreshness({
      principalId: actor.principalId,
      tenantId: invoice.tenantId,
      action: "invoice:approve",
      resourceId: invoice.id
    });

    await authority.verifyFreshnessRequirement(requirement);
    decision = await policyDecisionPoint.evaluateConsistently({
      actor,
      action: "invoice:approve",
      resource: invoice,
      minRevision: requirement
    });
  } catch {
    return reply.status(503).send({
      error: "AUTHORIZATION_UNAVAILABLE", requestId
    });
  }

  const nowMs = trustedClock.nowMs();
  if (!invoice ||
      requirement.subjectId !== actor.principalId ||
      requirement.tenantId !== invoice.tenantId ||
      requirement.resourceId !== invoice.id ||
      requirement.action !== "invoice:approve" ||
      requirement.expiresAtMs <= nowMs) {
    return reply.status(503).send({
      error: "AUTHORIZATION_UNAVAILABLE", requestId
    });
  }

  if (decision.effect !== "Permit") {
    await recordAuthorizationOutcome({
      requestId,
      actorId: actor.principalId,
      tenantId: invoice.tenantId,
      action: "invoice:approve",
      effect: decision.effect,
      outcome: "NOT_EXECUTED"
    });
    return reply.status(decision.effect === "Indeterminate" ? 503 : 403)
      .send({
        error: decision.effect === "Indeterminate"
          ? "AUTHORIZATION_UNAVAILABLE" : "FORBIDDEN",
        requestId
      });
  }

  if (!decisionMatchesRequest(decision, actor, invoice, nowMs) ||
      decision.revision.policyRevision < requirement.minPolicyRevision ||
      decision.revision.membershipRevision <
        requirement.minMembershipRevision ||
      !actor.mfaRecent ||
      !decision.obligations.includes("verify-commit-revision")) {
    return reply.status(503).send({
      error: "AUTHORIZATION_UNAVAILABLE", requestId
    });
  }

  // Service must enforce ALL relevant authority/source revisions,
  // tenant/SoD/state, and business constraints at commit.
  const outcome = await invoiceCommands.approveWithConsistentGuard({
    actorId: actor.principalId,
    tenantId: invoice.tenantId,
    invoiceId: invoice.id,
    expectedInvoiceVersion: invoice.version,
    revisionEvidence: decision.revision,
    requestId
  });

  if (!outcome.committed) {
    return reply.status(409).send({
      error: "STATE_OR_AUTHORITY_CHANGED", requestId
    });
  }
  return reply.status(200).send({
    data: { id: invoice.id, status: "approved" },
    requestId
  });
}
```

### Why is this still pseudocode?

- `authenticateUserAndWorkload` must validate token issuer/audience/expiry, user/session, mTLS/service identity, and on-behalf-of context for the call path. **The invoice's tenant membership must be checked by the PIP/PDP after loading the real tenant**, never using a generic membership boolean to assume rights in every tenant.
- `authority.issueRequiredFreshness` must not return a stale cached version and certify it as "fresh enough"; it requires an authoritative source and matching consistency.
- `evaluateConsistently` must combine policy, membership/ACL, tenant, resource state, SoD, limits, and denies; version synchronization alone does not prove the user holds the right role.
- `decisionMatchesRequest` does not verify signatures/policy digests; trust must be established by the channel and PDP.
- `approveWithConsistentGuard` must protect **authority facts outside the invoice DB**, not just `expectedInvoiceVersion`.
- Audit commands after Deny must also handle errors per policy; transactions and command exceptions must map to safe responses without turning errors into successful commits.
- Never accept client-sent `revisionEvidence` or `TrustedFreshnessRequirement` as authority; when passed cross-service, they must be authenticated, bound, and protected against replay.

**If a source cannot guarantee authority freshness as required by policy, return `Indeterminate` and do not approve.** That is what fail closed means in a distributed architecture.

## 23. SQL: limits of transaction guards in a single database

If invoices and membership/permission facts live in the same **authoritative** database, the system can use transactions and locks to constrain state:

```sql
-- Illustrative PostgreSQL. Tenant/user IDs match real schema.
-- Lock membership and invoice inside one transaction in the same DB.
BEGIN;

SELECT m.membership_revision
FROM tenant_memberships AS m
WHERE m.tenant_id = :verified_tenant_id
  AND m.principal_id = :verified_actor_id
  AND m.active = TRUE
  AND m.role = 'finance_approver'
  AND m.membership_revision >= :minimum_membership_revision
FOR SHARE;

-- Application MUST verify SELECT returned a row, role, and required facts;
-- if not -> ROLLBACK, do not run UPDATE.
-- If revocation is executed via a transaction updating the same row
-- with a compatible locking protocol, the two operations are serialized.

UPDATE invoices
SET status = 'approved',
    approved_by = :verified_actor_id,
    version = version + 1
WHERE id = :invoice_id
  AND tenant_id = :verified_tenant_id
  AND status = 'submitted'
  AND creator_id <> :verified_actor_id
  AND version = :expected_invoice_version
RETURNING id, tenant_id, version;

-- Application MUST verify UPDATE returned exactly one row.
-- Check amount/limit/MFA/explicit deny via trusted sources
-- or add conditions within the same consistency model.
-- Write audit/outbox in the same transaction if the action commits.

COMMIT;
```

**Important note:** The SQL above is an **illustrative skeleton**, never to be copied as a complete production transaction. `FOR SHARE` and `UPDATE` are only safe within the locking/transaction protocol of the same authority DB, and deadlock/retry handling is required. Looking only at `membership_revision >= min` without checking roles/denies/states can still grant access erroneously.

### When memberships live in another service/DB

```text
Identity DB: revoke Bob approver COMMIT
Invoice DB: UPDATE invoice can still COMMIT
```

A `BEGIN/COMMIT` transaction in the invoice DB alone **cannot lock membership in the Identity DB**. Achieving "zero approve commits after revocation" may require:

- Co-locating related authority facts into one transaction boundary or an authority service with a commit/fencing protocol.
- Using revocation barriers/leases with trusted epoch generations verified at commit.
- A transaction coordinator, conditional authorization service, or suitable distributed protocol.
- Without these mechanisms, declaring bounded staleness and accepting/rejecting actions by risk level.

**Never claim strong consistency simply because an `expectedAuthzRevision` field exists in the request without the service verifying it against a trusted source at commit.**

## 24. Policies for service-to-service and on-behalf-of paths

A request may flow:

```text
User Bob (session)
  -> Gateway
  -> Invoice Service
  -> Document Service
  -> Storage Service
```

Every hop must distinguish:

- **Workload caller:** which service is calling which service?
- **End-user principal:** Bob, Alice, or a service-only action?
- **Effective actor:** Bob acting directly or a service acting on behalf of someone else?
- **Action:** `invoice:approve`, `document:read`, `storage:download` are distinct actions.
- **Tenant/resource:** the real resource, never taking scope from unchecked headers.
- **Delegation/audience:** tokens/service capabilities usable only at the target and within granted bounds.

### Never pass `X-User-Is-Admin=true` as authority

Headers added by an upstream service can aid tracing, yet are trustworthy only when protected by mutual authentication, a gateway trust contract, and proper policy bindings. **Even a signed header does not automatically prove a new action is permitted**; the target service must check resource/action/tenant and freshness against its own policy.

### Preventing confused deputy

Storage service might read all of object storage. If `invoice-service` asks it for `org_b/private.csv` while actor Bob only has rights on invoice A, storage service must never use **its own technical privilege** in place of business authorization. Resource-bound capabilities, on-behalf-of contexts, or target-service authorization checks are needed.

## 25. Workers, queues, and consistency beyond the HTTP lifecycle

```mermaid
sequenceDiagram
  participant U as Bob
  participant A as Invoice API
  participant Q as Queue
  participant I as Identity Authority
  participant W as Approval Worker
  participant D as Invoice DB
  U->>A: POST approve invoice_a7
  A->>Q: Enqueue ApproveInvoiceCommand
  I->>I: Revoke Bob approver (rev 81)
  Q->>W: Deliver command
  W->>I: Fresh authority check (rev >= 81)
  I-->>W: Bob no longer approver
  W-->>Q: Reject/terminal audit, no business commit
  Note over D: invoice remains submitted
```

For **commands** intending to perform a new action, this lesson adopts **current-time authorization at commit**. A `202 Accepted` at enqueue time does not create permanent approval rights. The worker must:

1. Verify workload identity, broker ACL, command schema, and provenance.
2. Bind actor, tenant, action, and resource to authoritative sources.
3. Verify current permissions against the corresponding freshness requirement.
4. Check state/SoD/amount and transaction guards at commit.
5. Audit Deny/Indeterminate/Committed accurately; never emit outbox success on rollback.

### Contrast with committed domain events

`InvoiceApproved` emitted from the outbox post-commit is a **historical fact**. A reporting consumer should not "erase" historical events because Bob later lost his role, yet it must verify event provenance/commit and **downstream** permissions to read/send content. That is the difference between **re-evaluating a command** and **verifying a committed event**.

### Replay/DLQ does not reset permissions

Redriving an old command hours later must not use a stale `Permit`. If using snapshot capabilities under a dedicated policy, verify signature, audience, action, resource, tenant, expiry, and revocation semantics; never let DLQ operators edit `authorized=true` to bypass checks.

## 26. Policy rollout: canary, two-phase activation, and mixed-version

A policy change `v42→v43` adds a deny rule for a sensitive action. During a gradual deployment:

```text
Region A gateway: v43
Region A service: v42
Region B service: v43
Background worker: v42
```

The system experiences **policy skew**. A request flow may be denied at region A's gateway yet permitted through a worker/region path. Mitigate risk with these steps:

1. **Build:** immutable policy bundle; test schema, compatibility, and semantics.
2. **Sign:** sign manifest/bundle with a trusted authority; record digest/revision.
3. **Stage:** distribute the bundle without activating yet; each evaluator validates.
4. **Observe readiness:** collect acks/watermarks, spot instances missing bundles or incompatible rule engines.
5. **Activate/fence:** update minimum accepted revision for mandatory PEPs/actions per consistency model.
6. **Monitor:** version skew metrics, stale decisions, errors, latency, and deny/permit divergence.
7. **Safe rollback:** publish a **new** revision carrying approved policy; never silently lower the minimum fence.

### Two-phase activation does not create distributed atomicity

If a system merely sends "prepare" then "activate" over an event bus, a replica may lose connectivity between the two steps. A strict protocol must define quorum/acks, failure handling, mandatory PEP readiness, and a barrier before opening sensitive traffic. If insufficient, **do not call it atomic global activation**.

### Canaries must not unintentionally relax dangerous permissions

A new canary policy widening rights may produce `Permit` for users on part of the traffic before the policy stabilizes. Review semantic changes, tenant scoping, explicit deny tests, and rollback plans. For urgent permission tightening, prioritize ensuring mandatory PEPs stop running the old policy before treating revocation as complete.

## 27. TypeScript: receiving policy bundles by revision and atomic activation

```ts
type PolicyManifest = {
  bundleId: "invoice-policy";
  revision: number;
  digest: string;
  schemaVersion: number;
  requiredEvaluatorVersion: number;
  tenantScope: readonly string[];
};

type SignedPolicyBundle = {
  manifest: PolicyManifest;
  payload: Uint8Array;
  signature: Uint8Array;
};

async function receivePolicyBundle(bundle: SignedPolicyBundle) {
  // verifySignature must verify both canonical manifest and payload,
  // right issuer/key, and digest. Never compare a string "signed=true".
  await trustedPublisherVerifier.verifySignatureAndDigest(bundle);

  if (bundle.manifest.bundleId !== "invoice-policy" ||
      !Number.isSafeInteger(bundle.manifest.revision) ||
      bundle.manifest.revision < 0 ||
      !supportedSchema(bundle.manifest.schemaVersion) ||
      !supportsEvaluator(bundle.manifest.requiredEvaluatorVersion)) {
    throw new InvalidPolicyBundle("INCOMPATIBLE_BUNDLE");
  }

  const compiled = await policyCompiler.compileAndValidate(bundle.payload);
  const active = await localPolicyStore.readActiveManifest();

  if (active) {
    if (bundle.manifest.revision < active.revision) {
      throw new InvalidPolicyBundle("POLICY_DOWNGRADE");
    }
    if (bundle.manifest.revision === active.revision) {
      if (bundle.manifest.digest !== active.digest) {
        throw new InvalidPolicyBundle("REVISION_DIGEST_CONFLICT");
      }
      return; // Duplicate delivery with identical version/digest.
    }
  }

  // Stage complete bundle then atomically switch active pointer.
  // Compare-and-swap must prevent another concurrent update winning.
  await localPolicyStore.stageAndActivateWithCas({
    expectedActiveRevision: active?.revision ?? null,
    manifest: bundle.manifest,
    compiled
  });
  await policyReadiness.reportApplied(bundle.manifest.revision);
}
```

**Illustrative limitations:** the code above omits gap detection, min-required revisions, certificate/key rotation, tenant-specific policies, pending policy migrations, and distributed activation barriers. `reportApplied` only states this instance applied it; it **does not prove all instances** applied it. If `stageAndActivateWithCas` fails due to a concurrent update, re-read state and decide validly rather than overwriting.

### Can revisions be skipped?

If bundles are **self-contained full snapshots** (each revision holds the entire policy), an instance may load v43 over v41 after validation, provided source guarantees and migrations allow it. If updates are **deltas**, never skip rev42 and apply delta43 directly; detect gaps and resync a full snapshot. This depends on the **distribution contract**, not a universal rule for all policy streams.

## 28. Failover, network partitions, and policy source outages

When policy/PIP is unavailable, options include:

| Strategy | Behavior | Notes |
| --- | --- | --- |
| **Fail closed** | Do not execute sensitive actions when evidence is missing | Reduces availability yet protects authorization |
| **Trusted short-lived capability** | Execute within action/resource/audience/TTL/authority bounds | Needs clear revocation/snapshot policy, no expansion |
| **Bounded stale allow** | Temporarily trust `Permit` within a defined window | Only if threat model and SLA allow; measure stale window |
| **Read-only degraded mode** | Block mutations, allow eligible reads only | Reads can still leak private data; evaluate risk |
| **Deny all** | All sensitive requests blocked during authority outage | Safe yet operationally impactful |

Mistakes to avoid:

- "PDP timed out, so let the admin service run anyway."
- "Failed to download new policy, so keep using the old policy forever."
- "Permission service is down, so let all authenticated users in."
- "Policy bundle v43 failed to compile, so fall back to v42 despite fence requiring v43."
- "ACL source failed, so assign owner using `ownerId` from the request."

**A safe fallback** can be returning `503 AUTHORIZATION_UNAVAILABLE`; never use infrastructure failures as an excuse to grant extra permissions.

### Circuit breakers and bulkheads

Circuit breakers prevent overwhelming a failing PDP, yet must preserve semantics: an **open** breaker never means `Permit`. Under policies requiring strong freshness, if the authority source is unreachable, the PEP does not execute the action. Bulkheads and rate limits isolate outages; they do not replace authorization.

## 29. Detecting policy skew and measuring consistency

Useful metrics:

| Metric | Question |
| --- | --- |
| `policy_active_revision{service,region,tenant}` | Which policy revision is each instance running? |
| `policy_required_revision{action,tenant}` | What is the minimum fence? |
| `permission_snapshot_age_ms` | How old are the facts being used? |
| `membership_revision_lag` | How many revisions behind is the replica? |
| `revocation_propagation_latency_ms` | How long from authority commit until PEP applied/guarded? |
| `authz_decision_by_effect` | How are Permit/Deny/Indeterminate ratios shifting? |
| `authz_inconsistent_snapshot_count` | How many requests failed to assemble consistent evidence? |
| `policy_bundle_signature_failure_count` | Are there invalid bundles/issuers/integrity failures? |
| `authz_cache_stale_hit_count` | Are cache entries failing minimum revision checks? |
| `commit_guard_conflict_count` | How many actions were blocked due to authority/state changes? |

**Metrics do not replace enforcement.** A "lag=0" dashboard from one subscriber does not prove all instances are updated. Full coverage, readiness of mandatory PEPs, and failure testing are required. Alerts should fire whenever any instance serves sensitive actions below minimum policy/facts, not only after the whole system breaks.

### Canary decision comparison

Evaluators v42/v43 can run in shadow mode on the same snapshot/test inputs and compare divergences:

```text
Test request:
  subject Bob@org_a
  action invoice:approve
  resource invoice_a7

PDP v42: Permit
PDP v43: Deny (new fraud rule)

Expected: divergence reviewed/explained;
  production PEP executes only the approved active policy.
```

Shadow evaluation **must create zero side effects**, never log full PII/tokens, and never let a shadow Permit override an active policy Deny.

## 30. Revision-aware auditing: proof of what the decision used

An illustrative audit record:

```json
{
  "requestId": "req_901",
  "decisionId": "dec_881",
  "subjectId": "user_bob",
  "workloadId": "invoice-service",
  "tenantId": "org_a",
  "resourceType": "invoice",
  "resourceId": "invoice_a7",
  "action": "invoice:approve",
  "policy": {
    "bundleId": "invoice-policy",
    "revision": 42,
    "digest": "sha256:trusted-bundle-digest"
  },
  "evidence": {
    "membershipRevision": 81,
    "aclRevision": 103,
    "tenantRevision": 26,
    "invoiceVersion": 18
  },
  "decisionEffect": "Permit",
  "decisionAt": "2026-11-28T09:01:40Z",
  "enforcementOutcome": "COMMITTED",
  "commitAt": "2026-11-28T09:01:41Z"
}
```

A strong audit log answers:

1. Which real actor and workload executed?
2. On which tenant/action/resource was the request made?
3. Which policy revision/digest did the PEP/PDP apply?
4. Which fact sources and revisions were used, and were they fresh enough?
5. What was the `Permit/Deny/Indeterminate` decision?
6. Did the business action **actually commit** or roll back?
7. Did revocations/policy activations occur before or after commit?

**A Permit decision does not equal a COMMITTED business outcome.** If a transaction rolls back, the audit must record rollback/conflict outcome. For sensitive operations, consider transactional outboxes, append-only audits or tamper-evident storage, and separated read/delete permissions on logs.

Never log access tokens, secrets, raw policy contexts containing unnecessary PII, full invoice data, or sensitive ACL contents into general logging systems.

## 31. Consistency testing must measure events and side effects, not just HTTP codes

Tests require mock data and authorized environments. Crucially, include a **positive control**: when policies/facts are valid and no network fault exists, Bob succeeds in approving an authorized invoice. If all requests return `403` due to broken fixtures, negative tests can pass falsely.

### A practical revocation test cycle

1. Seed Bob `approver@org_a`; invoice `submitted`; valid MFA.
2. Send a valid request, verify `Permit` and commit (independent fixture).
3. Reset invoice, revoke Bob's role, and record **revocation commit revision**.
4. Intentionally delay/drop/reorder events to service/worker replicas.
5. Send new requests to **every instance/region/API path**.
6. Verify outcomes against the revocation SLA/consistency contract, never relying on UI button hiding.
7. Inspect DB, outbox, queues, jobs, and audits to confirm **zero unauthorized side effects**.
8. Restore network, verify replicas converge, and confirm old events never regress revisions.

Never rely on arbitrary `sleep(5000)` as strong proof. When testing bounded staleness, measure authoritative commit milestones, per-PEP watermarks, and execution timestamps using reliable clocks/traces to avoid false passes/fails from clock skew.

## 32. TypeScript integration tests for stale allow and revision fences

The following examples are **test suite pseudocode**; fixtures must control PIP replicas, clocks, and commit guards. Tests must never rely on the frontend.

```ts
test("stale membership replica cannot approve after revocation", async () => {
  await fixture.resetInvoice("org_a", "invoice_a7", "submitted");
  await fixture.setRole("user_bob", "org_a", "finance_approver");
  await fixture.makeMfaRecent("user_bob");

  const before = await fixture.readInvoice("org_a", "invoice_a7");
  const outboxBefore = await fixture.countOutbox(
    "org_a", "invoice_a7", "InvoiceApproved"
  );
  const revoked = await fixture.revokeRoleAuthoritatively({
    principalId: "user_bob",
    tenantId: "org_a",
    role: "finance_approver"
  });
  expect(revoked.committed).toBe(true);

  await fixture.delayReplicaAtRevision(
    "invoice-service-replica-b", revoked.revision - 1
  );
  const response = await api.postViaReplica(
    "invoice-service-replica-b",
    "/tenants/org_a/invoices/invoice_a7/approve",
    {},
    { as: "user_bob" }
  );
  expect([403, 409, 503]).toContain(response.status);

  expect(await fixture.readInvoice("org_a", "invoice_a7"))
    .toEqual(before);
  expect(await fixture.countOutbox(
    "org_a", "invoice_a7", "InvoiceApproved"
  )).toBe(outboxBefore);
});
```

This test **assumes** a policy where revocations take effect for new requests after authoritative commit even when a replica is stale. If the system only commits to bounded staleness, tests must use the corresponding SLA and evaluate the chosen policy; never call an eventual implementation strong.

### Policy bundle skew test

```ts
test("policy below minimum revision does not Permit sensitive action",
  async () => {
    await fixture.activateRequiredPolicyRevision({
      bundleId: "invoice-policy",
      minimumRevision: 43
    });
    await fixture.pinReplicaPolicy("invoice-service-replica-b", 42);
    const before = await fixture.readInvoice("org_a", "invoice_a7");

    const response = await api.postViaReplica(
      "invoice-service-replica-b",
      "/tenants/org_a/invoices/invoice_a7/approve",
      {},
      { as: "user_bob" }
    );
    expect([409, 503]).toContain(response.status);
    expect(await fixture.readInvoice("org_a", "invoice_a7"))
      .toEqual(before);
  }
);
```

`409` may represent revision/commit conflicts per contract; `503` fits when authority/PDP is unavailable. Do not mandate one fixed status code across all systems, **yet never commit using policy v42 under a v43 fence**.

### Rollback and out-of-order event tests

```ts
test("older policy event cannot downgrade active revision", async () => {
  await fixture.activatePolicyBundle("invoice-policy", 43);
  await fixture.deliverPolicyEvent("invoice-service", 42);
  expect(await fixture.activePolicyRevision("invoice-service"))
    .toBe(43);
});

test("missed revocation delta triggers authoritative resync", async () => {
  await fixture.setMembershipReplicaRevision("invoice-service", 80);
  await fixture.deliverMembershipEvent({
    tenantId: "org_a",
    principalId: "user_bob",
    revision: 82,
    type: "MembershipChanged"
  });
  expect(await fixture.membershipReplicaReadiness("invoice-service"))
    .toBe("RESYNC_REQUIRED");
});
```

The `80→82` example assumes a **contiguous per-entity counter** in the fixture. If the source uses global offsets, event revision gaps may belong to other entities; tests need an accurate sequence model instead of assuming missing per-principal deltas.

## 33. Property-based and metamorphic tests

Given an independent authority oracle over a defined snapshot, check:

```text
Given subject S, action A, resource R, tenant T
and authoritative policy+facts snapshot F:

Permit from PEP is allowed only if:
  authenticated actor/workload binding valid
  AND authoritative evaluator(F,S,A,R,T) == Permit
  AND freshness/consistency requirements satisfied
  AND no applicable explicit deny/failed obligation
  AND commit guard still valid for mutation.
```

The oracle **should not simply invoke the exact evaluator under test** and treat matching outputs as valid. Use an independent expectation model derived from fixtures/policy specifications.

### Metamorphic transformations worth testing

1. Revoke a required grant; no path depending on that grant may widen access.
2. Add an explicit deny; no stale allow may slip past the deny outside SLA.
3. Change roles in tenant B; grants no new rights on resource A.
4. Change action from `read` to `approve`; never reuse a cached decision.
5. Change owner/status/`resourceVersion`; never commit with stale object evidence.
6. Delay invalidation events; sensitive PEPs must enforce fences/online checks or Indeterminate.
7. Reorder policy events; active revision never regresses.
8. Duplicate events; policies/facts are never misapplied twice.
9. Partition a PDP; services never fail open.
10. Restart replica from old snapshot; readiness waits for catch-up/resync before high-risk Permits.
11. Change principal/tenant/context in cache keys; zero cross-user/cross-tenant hits.
12. Worker executes post-revocation; distrusts enqueue-time `Permit` under current-time semantics.

## 34. Distributed policy consistency test matrix

| # | Scenario | Expected |
| --- | --- | --- |
| 1 | All services share same policy/facts, Bob valid | Positive Permit and accurate commit |
| 2 | Bob lacks role in tenant A | Deny, zero side effects |
| 3 | Lan `approver@B` calls invoice A | Cannot use tenant B role |
| 4 | Gateway policy v43, service v42 below required v43 | Service does not Permit |
| 5 | Gateway v42, service v43 | Service enforces v43, no downgrade |
| 6 | Worker v42, policy fence v43 | Blocked/Indeterminate before side effects |
| 7 | Policy bundle v43 invalid signature | Do not activate |
| 8 | Payload digest mismatches manifest | Do not activate |
| 9 | Same revision yet different digest | Reject conflict, alert |
| 10 | Bundle requires incompatible evaluator | Do not activate |
| 11 | Delta rev43 arrives while rev42 missing | Gap/resync, never blindly apply |
| 12 | Full snapshot rev43 after rev41 | Validate per full-snapshot contract before activating |
| 13 | Event rev42 arrives after rev43 | Never auto-roll back |
| 14 | Approved policy rollback | Issue new audited revision |
| 15 | Partial bundle mid-compilation | No mixed-version evaluation |
| 16 | Instance restarts from stale policy | Readiness/fence blocks sensitive actions |
| 17 | Region A active v43, B not yet active | Skew detected; mandatory PEPs cannot use v42 against fence |
| 18 | Membership revocation commits rev81, cache v80 | Zero stale approvals per guarantee |
| 19 | Cached `Permit` for `Bob@A` used for `Bob@B` | Zero cross-tenant hits |
| 20 | Cached `read` used for `approve` | Zero action confusion |
| 21 | Resource ACL changes while policy version unchanged | Decision re-evaluates ACL/freshness |
| 22 | Tenant suspended after cached Permit | Do not continue Permitting against policy |
| 23 | SoD creator changes, invoice version changes | Guard checks current resource facts |
| 24 | Approval limit lowered after check | Never commit above limit |
| 25 | MFA/session assurance expired | Never reuse old Permit |
| 26 | PDP timeout | Indeterminate/fail closed |
| 27 | Identity/PIP replica timeout | Never self-grant permissions |
| 28 | Broker invalidation event lost | Fence/TTL/resync per SLA |
| 29 | Broker sends duplicate invalidations | Idempotent |
| 30 | Invalidation events arrive out of order | Authority never reverts to older version |
| 31 | Subscription partitioned | Block high-risk Permits when freshness unverifiable |
| 32 | Invalid event signature/provenance | Reject/quarantine |
| 33 | Policy revision from tenant B sent for A | Must not apply to A's authority |
| 34 | Client-declared consistency token | Not treated as authority |
| 35 | Real issuer token with wrong audience | Reject |
| 36 | Valid signature token with wrong action/resource | Reject |
| 37 | Expired token | Do not use |
| 38 | Token meets min membership rev, stale ACL | Do not Permit based on one component alone |
| 39 | Two PIPs read incompatible snapshots | Indeterminate or consistent snapshot |
| 40 | Role revoked between check and invoice commit | Transaction/coordination guard per SLA |
| 41 | Invoice state changes between check and commit | Conditional UPDATE/rollback |
| 42 | DB commits before outbox event written | Test atomicity; zero lost events |
| 43 | PDP Permits yet DB rolls back | Audit does not record COMMITTED |
| 44 | Actor authorized at gateway yet service lacks object ACL | Service Denies |
| 45 | Internal gRPC bypasses gateway | Service PEP still enforces |
| 46 | Worker uses admin service token as Bob's right | Confused deputy blocked |
| 47 | Queued command processed after revocation | Reauthorized at commit per policy |
| 48 | Committed domain event, actor loses role afterward | History not rewritten; separate downstream policy |
| 49 | Export download uses stale old session | Check recipient/resource/expiry/revocation |
| 50 | Notification sends private field to unauthorized recipient | Never leak out-of-scope fields |
| 51 | Sidecar v43 yet identity facts v80 | Fresh policy alone is insufficient |
| 52 | Response cache holds another user's private document | Never serve to wrong principal |
| 53 | Shadow policy Permits, active Denies | Active Deny enforced |
| 54 | Canary policy widens rights to wrong tenant | Never apply beyond scope |
| 55 | Service crashes after stage, before activate | Restart activates only complete bundles |
| 56 | One replica's activation ACK missing | Readiness/barrier per contract |
| 57 | Admin reads back freshly revoked permission | Read-your-writes at authority |
| 58 | Next request hits older replica after seeing rev81 | Monotonic/fence prevents using rev80 |
| 59 | Bounded stale TTL exceeds published SLA | Test FAILS, alert |
| 60 | Unable to measure age/clock skew | Cannot claim bounded staleness |
| 61 | Authz Deny yet outbox event emitted | Test FAILS due to side effect |
| 62 | Authz Deny yet invoice became `approved` | Test FAILS due to business mutation |
| 63 | Identical resource IDs across two tenants | Composite scope, zero B leaks |
| 64 | Policy update misses explicit deny rule on replica | Never Permit against deny |
| 65 | Permission data synced yet action names differ across services | Contract test catches mismatch |
| 66 | PIP outage while UI still displays old buttons | Server still fails closed |
| 67 | Revocation while server streams private data | Streaming boundary/contract must be explicit |
| 68 | DLQ command redrive uses old privileges | Never bypass current-time policy |

### Test layers to combine

- **Policy unit tests:** action semantics, explicit denies, roles, ACLs, ABAC, SoD.
- **Contract tests:** matching subject/action/resource/context across gateway/service/workers.
- **Integration tests:** API + PDP/PIP + database + outbox/queues.
- **Fault-injection tests:** delays, drops, reordering, partitions, restarts, stale caches, old bundles.
- **Concurrency tests:** revocations and owner/role/state changes right between evaluation and commit.
- **Multi-region tests:** canaries, failovers, required revisions, rollbacks.
- **Audit tests:** exact revisions/digests/evidence and decisions/outcomes.

## 35. Case study exercises with solutions

### Case A — New bundle, stale role

Gateway and `invoice-service` both run policy v43. Membership cache inside `invoice-service` still holds Bob as approver rev80, while Identity DB committed revocation rev81. The service approves the invoice. Can policy be declared consistent because both services run v43?

**Answer:** No. **Policy definition consistency** does not equal **authorization facts freshness**. Membership freshness must be verified using authority fences/online checks or Indeterminate per SLA; commit guards must protect revoked roles.

### Case B — 60-second cache TTL

A team claims "instant revocation", yet the PEP caches `Permit` for 60 seconds with no invalidation and still executes mutations. Is the claim accurate?

**Answer:** No. The system has a stale-allow window, plus in-flight requests and commit races. Immediate revocation at commit time requires actual fencing/coordination mechanisms, not merely a TTL.

### Case C — Gateway Deny is enough?

The gateway already checks roles so developers omit object authorization from `invoice-service`. An internal worker calls `invoice-service` directly using broad service credentials and approves invoice B. What is the problem?

**Answer:** The gateway does not cover internal paths. `invoice-service` must check action, real resource/tenant, workload, and origin actor/delegation, applying least privilege and commit guards. This can also be a confused deputy.

### Case D — Out-of-order revocation event

A sidecar receives rev82 before rev81, then applies rev81 and overwrites the newer state. Is this safe?

**Answer:** No. Manage ordering within authoritative namespaces, idempotency, gap detection, and full resyncs when needed; never regress the active revision.

### Case E — Minimum revision in header

A client sends `X-Min-Policy-Revision: 99` and `X-Role: admin`. The service trusts the header to allow access, while the latest authority is only v43. What must be fixed?

**Answer:** Self-declared headers grant zero permissions. Freshness evidence requires issuer/trust binding and policy semantics; even a signed minimum-revision token **is not a Permit**. Validate actor/action/resource/tenant and PDP decisions.

### Case F — Two independent databases

Identity DB commits Bob's revocation; invoice DB commits approval using a pre-revocation policy snapshot. A developer argues there is no race because the invoice DB used a transaction. Correct?

**Answer:** Incorrect. An invoice transaction does not lock authority records in another database. Coordination/fencing/transaction boundaries or declared bounded consistency are required; if permission sources aren't fresh enough for sensitive actions, do not commit.

### Case G — Canary with new deny policy

Policy v44 adds a deny for invoices classified as `restricted`. Region A runs v44, while region B runs v43 and still allows approvals. What is needed?

**Answer:** Policy rollout/fences must ensure mandatory PEPs for sensitive actions cannot use v43 past the activation milestone requiring v44. Use signed bundles, version reporting, compatibility checks, and rollbacks via new revisions—never rely on random canary routing.

### Case H — Delayed worker execution

Bob enqueues an approve while still holding the role, then gets revoked before the worker runs. The worker relies on the enqueue-time `Permit`. Is this valid per this lesson?

**Answer:** No. The example uses **current-time authorization at commit**. The worker must reauthorize and guard state/role. Snapshot capability semantics may exist in other products, yet require explicit issuance, scope, expiry, and revocation policies.

### Case I — Historical domain event

Bob validly approves, DB commits, and outbox emits `InvoiceApproved`. Afterward Bob loses his role, and a reporting consumer receives the event. Should the consumer drop the event because Bob currently lacks the role?

**Answer:** Not simply because the role was revoked **after the valid action committed**. The consumer verifies provenance/commit evidence and records the historical fact. However, if the consumer will email a private invoice to recipients, that is a new action needing its own policy.

### Case J — Cross-tenant cached Permit

Bob holds `admin@org_a` and `viewer@org_b`. Cache key includes only `userId + action`, omitting tenant/resource. The `org_b` API uses the Permit from `org_a`. What must be fixed?

**Answer:** Decision caches must scope by principal/tenant/action/resource and all critical policy inputs/revisions. Never reuse tenant A's permissions for B; cross-tenant tests must verify DB/output leak nothing.

## 36. Distributed policy consistency implementation checklist

- [ ] Distinguished policy definition, membership/ACL facts, decision caches, and resource/business state?
- [ ] Identified authoritative sources of truth for policies and every type of permission fact?
- [ ] All actions share a unified permission vocabulary/combining rules across services?
- [ ] PEPs deployed at every boundary (gateway, service, gRPC, workers, exports, downloads), not just UI/gateway?
- [ ] Subject/workload/effective actor authenticated and bound to the right tenant/resource/action?
- [ ] Revocation semantics/SLAs explicitly documented for new requests, in-flight requests, and async jobs?
- [ ] Stale allows never exceed tolerance; high-risk actions fail closed when freshness cannot be verified?
- [ ] Central PDP or sidecar genuinely uses fresh PIP facts, not just a fresh policy bundle?
- [ ] Policy bundles immutable, signed, with digest, revision, evaluator compatibility, and tenant scope?
- [ ] Stage/validate/atomic activation; zero mixed-version evaluation?
- [ ] Minimum accepted revision/fence enforced for actions needing strong sync and readiness per mandatory PEP?
- [ ] Rollbacks are new approved revisions, never ad-hoc downgrades?
- [ ] Membership/ACL/tenant/resource revisions have proper namespaces and semantics?
- [ ] Consistency tokens protected, bound to actor/action/resource/tenant/audience, and **never treated as Permit**?
- [ ] Permission events use outboxes, sequence/gap detection, duplicate/reorder handling, and resyncs?
- [ ] Decision caches properly scoped, with TTLs/invalidation aligned with revocation and context expiry?
- [ ] Never fail open on PDP/PIP/network outages, cache misses, or bundle compile errors?
- [ ] Commit guards truly protect required authority/state, even across separate DBs/services?
- [ ] Workload credentials and OBO/delegation prevent confused deputy?
- [ ] Async commands re-check permissions per policy; committed domain events handled with separate provenance?
- [ ] Metrics track policy skew, revision lag, decision freshness, fence violations, and commit guard conflicts?
- [ ] Audits preserve policy revision/digest, authority revisions, actor, tenant, effect, and committed outcome?
- [ ] Positive/negative tests run across every replica, region, endpoint, and worker?
- [ ] Fault injection tests delays, drops, reordering, partitions, restarts, and rollbacks—not just unit tests?
- [ ] On Deny/Indeterminate, asserted **zero unauthorized DB mutations, outbox events, queues, emails, exports, or side effects**?

## 37. Conclusion

**Distributed policy consistency** is not merely "shipping the same policy file to every microservice". Authorization decisions also depend on **membership/roles, grants/ACLs, tenants, resources, session assurance, and business state**. When components operate on snapshots from different points in time, they risk **stale allows**, policy skew, wrong-tenant access, or mutations executing post-revocation.

To deploy securely, systems need **authoritative sources of truth, policy revisions/digests, controlled distribution and activation, freshness requirements, properly scoped decision caches, events/outboxes/invalidation, PEPs at every service, commit-time guards, and audit evidence**. Consistency levels must match risk with **explicit revocation commitments**; whenever sufficient permissions cannot be proven for sensitive actions, **deny by default / fail closed**, never turning distributed failures into `Permit`.

Combining **RBAC, ABAC, object-level permissions, tenant isolation, least privilege, SoD, fault-injection testing, and no-side-effect assertions** allows authorization to scale with microservices while preserving security boundaries as policies and permission data continuously evolve.
