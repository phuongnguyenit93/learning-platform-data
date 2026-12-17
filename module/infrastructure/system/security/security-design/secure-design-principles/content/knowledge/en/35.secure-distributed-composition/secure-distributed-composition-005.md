# Security Policy Consistency

## 1. Why Is Policy Consistency a Security Requirement?

A distributed system typically enforces the same security objective across multiple places: API gateways, application services, policy decision points (PDPs), queues, workers, geographic regions, and independent instances. If those components run **different policy versions or permission states**, the same request might be denied in one place yet allowed in another.

Suppose an operations staff member has the **invoice:export** permission revoked at 10:00. Region A applies the change immediately; Region B keeps the old policy in cache until 10:08. During those eight minutes, the user can route through Region B and export invoices despite revocation. Each component may process requests "correctly per its own configuration," yet **the system as a whole violated the revocation requirement**.

This problem is called **security policy consistency**: defining and maintaining the required consistency across approved policies, attribute/authorization data, and decisions at every enforcement point. It encompasses *freshness*, *change ordering*, *atomicity*, *effective scope*, *decision timing*, and *behavior when the trusted source is unreachable*.

In the **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES** module, policy consistency directly relates to these principles:

- **Least privilege:** revoked permissions must not continue to be accepted on nodes with stale caches.
- **Secure defaults:** when a valid, trusted policy cannot be determined, sensitive operations must follow a safe deny path.
- **Defense in depth:** enforce policies across multiple layers while avoiding conflicting semantics between layers.
- **Fail-safe error handling:** losing the registry, evaluator timeouts, identity store disconnects, or network partitions must never turn into allow.
- **Trust boundaries:** requests must not bypass controls by going through another service or region.
- **Attack surface reduction:** limit policy-modification paths, unmanaged replicas, and abusable fallbacks.

### Learning Outcomes

After this lesson, learners can:

1. Distinguish **policy distribution consistency** from **consistency of decision data and user entitlements**.
2. Choose consistency levels based on impact: sensitive permission revocation, controlled privilege expansion, low-risk policies.
3. Design policy versions, epochs, leases, caches, propagation, and safe denial mechanisms.
4. Verify cross-tenant, cross-service, and cross-region invariants, even under network loss.
5. Organize rollouts, rollbacks, audits, and alerts for policy drift.
6. Test recovery capabilities and business impact while preserving trust boundaries.

## 2. Identifying the Right Objects Requiring Consistency

An actual authorization decision can be modeled as:

~~~text
Decision = Evaluate(
    PolicyArtifact,
    SubjectAttributes,
    ResourceAttributes,
    Action,
    RequestContext,
    EngineSemantics
)
~~~

Synchronizing only policy files without synchronizing subject entitlement state, resource state, or evaluator semantics can still yield divergent **allow/deny** outcomes.

| Component | Mutable content | Sign of divergence |
| --- | --- | --- |
| **Policy** | Allow/deny rules, mandatory conditions, exceptions | Region A runs v18, Region B runs v17 |
| **Entitlements** | Roles, groups, scopes, temporary rights | Permission revoked yet token/cache still holds scope |
| **Resource attributes** | Owning tenant, classification, lock state | Node uses stale resource data to grant access |
| **Identity assurance** | Session, step-up verification, account lock status | Revoked session is still accepted |
| **Policy engine** | Handling of operators, missing inputs, and errors | Same policy, yet evaluators return different results |
| **Clock / expiry** | Expiration times, TTLs, effective epochs | A node honors an expired exception |
| **Enforcement** | Where requests are blocked before action execution | Gateway denies, yet worker still runs internal path |

### 2.1. Three Consistency Planes in Architecture

~~~text
Control plane:        policy authoring -> approval -> registry -> release
                              |                   |
                              v                   v
Distribution plane:      stream/poll -> verified bundle -> cache
                              |                   |
                              v                   v
Data plane:          PEP -> PDP/decision -> resource operation
                              |
                              v
Audit plane:        decision, policy digest, epoch, freshness evidence
~~~

The **control plane** decides which version is authorized to run. The **distribution plane** delivers that version to nodes. The **data plane** evaluates and enforces actual operations. The **audit plane** stores sufficient evidence to know which data and policy each decision used. All four must be governed; merely having "the registry is always up to date" does not prove enforcement points have updated.

### 2.2. PDP and PEP Are Not Always Co-Located

- **Policy Administration Point (PAP):** where rules are managed and approved.
- **Policy Decision Point (PDP):** where requests are evaluated and allow/deny is decided.
- **Policy Enforcement Point (PEP):** where decisions are enforced, blocking or permitting actions.
- **Policy Information Point (PIP):** source supplying trusted attributes to the PDP.

For instance, the API gateway serves as the first PEP, the PDP lives in a central service, and the invoice service checks invoice ownership before accessing the database. You must know **which point can actually prevent the effect**: if the gateway can be bypassed via an internal path, gateway consistency alone does not keep the resource safe.

## 3. Consistency Levels and Risk-Based Selection

Distributed systems cannot assume every replica updates instantaneously under all failures. Architectural requirements must state **acceptable staleness** and **denial conditions when unmet**.

| Model | Core commitment | Suitable use cases | Risks to consider |
| --- | --- | --- | --- |
| **Strong/linearizable** at decision source | Operations are ordered consistently with real time within defined scope | Sensitive permission revocations, global invariant changes | Partitions may force request denials or lower availability |
| **Bounded staleness** | Replicas have a specified and monitored maximum age | Moderate-impact permissions, lease/TTL-backed caches | Staleness window can still allow expired decisions |
| **Eventual consistency** | If updates cease and connectivity returns, replicas eventually converge | Display metadata, non-critical security rules | No concrete time bound for revocations to reach all nodes |
| **Causal/ordered updates** | Dependent changes are observed in order within designed scope | "Revoke role" must arrive before "remove exception" | Does not guarantee a node always sees the latest version |
| **Snapshot consistency** | A single request evaluates against a mutually consistent policy/attribute set | Prevents mixing halves of two configs in one decision | Snapshot can still lag behind newly published releases |

**Atomicity of a snapshot differs from freshness of that snapshot.** A node can evaluate consistently and uniformly on v15, yet v15 remains unsafe if permissions were revoked in v16.

### 3.1. Consistency Tied to Action Requirements

| Scenario | Recommended consistency goal | When unmet |
| --- | --- | --- |
| Revoking read access to sensitive data | Disallow operations after the contractually confirmed effective point | Deny or require querying the current permission source |
| Locking a suspected compromised account | Tightly latency-bounded revocation for high-risk actions | Block protected actions lacking current-state evidence |
| Enabling a low-sensitivity feature | Phased rollout as defined | May use old version if invariants hold |
| Renaming or editing policy descriptions | Can converge gradually | Keep serving if security decisions remain unchanged |
| Upgrading permission attribute schema | Must be compatible and per-decision atomic | Never guess defaults to allow |
| Removing an emergency security exception | Ensure every execution path falls under new controls | Block un-updated paths or retain central guardrails |

Do not reflexively pick strong consistency for all data: latency and network faults can hurt availability. Conversely, never use eventual consistency for an action needing immediate revocation without compensating controls.

### 3.2. Defining the Effective Point

Saying "revoke permissions immediately" is not specific enough. A testable contract must state:

- **Revocation commit:** when does the authoritative entitlement source persist the change?
- **Effective point:** from which point must new decisions observe the revoked permission?
- **In-flight requests:** will requests authorized prior to the effective point yet still running finish or be halted?
- **Scope:** which regions, workers, APIs, queue consumers, and batch jobs?
- **Unreachable scenarios:** what must a node do if it cannot fetch current evidence?
- **Maximum bound:** if staleness is tolerated briefly, what is the exact bound and how is it measured?

For example, "after revocation succeeds, every new export operation must check the updated entitlement" is a strong contract; it requires a consistent decision source or equivalent blocking mechanism. "Propagate to all nodes within 30 seconds" is merely an update-delivery bound, **not a guarantee** that all requests during those 30 seconds are blocked.

## 4. Security Invariants in Distributed Systems

An **invariant** is a condition that must hold regardless of which node, region, or execution path routes the traffic.

For a multi-tenant invoicing service, you might define:

1. A request can never read another tenant's resources without cross-tenant access granted via a dedicated process.
2. An allow decision is valid only with matching subject, resource, action, and policy evidence.
3. Missing tenant or mandatory permission attributes must result in **deny**, never defaulting to tenant `"public"`.
4. When a permission is revoked under an immediate-effect mechanism, no new execution path may continue using the old permission.
5. One evaluation must use compatible policy and schema versions, never mixing branches of different revisions.
6. Nodes must not accept revoked or unauthorized-downgraded policy artifacts.
7. Emergency permissions must have scope, accountable owners, expiration, and audits.

### 4.1. Monotonic Safety on Revocation

For some revocation mechanisms, enforce: **once the system confirms permission X is revoked, older updates cannot re-grant X**. This can be implemented via monotonically increasing epochs or versions at an authoritative issuer, combined with anti-rollback checks and revocation status.

However, a blanket "deny always wins" rule across all policies may not be right. Valid exceptions, business precedence, or newly approved grants can exist. Safety must rest on **formally defined policy-combination semantics**; never replace rule composition with ad-hoc rules.

### 4.2. Decisions Must Not Outlive Verification Points

A request may be allowed at T1, while at T2 permissions are revoked before writing data at T3. This is the **time-of-check to time-of-use (TOCTOU)** window. For long-running sensitive actions, specify how permissions are verified close to the operation, decision validity lifetimes, or transaction/lease mechanisms with matching guarantees.

**Example:** do not rely solely on a single allow decision at upload start to authorize an hours-long export job. You may need to re-verify at worker execution, before reading each sensitive segment, or at defined checkpoints. Re-verification must rely on a source with appropriate freshness.

## 5. Threat Model: Stale Policies Are an Attack Path

In multi-region systems, attackers can seek out paths with weaker controls even when the entire system shares the same security goals.

| Scenario | Impact | Control point |
| --- | --- | --- |
| Route to node with stale policy | Revoked permission still accepted | Block old versions at PEP or enforce online checks |
| Entitlement cache exceeds TTL | Old roles remain effective | Leases/expiry, epoch checks, or introspection |
| Replay old signed policy bundle | Downgrade to exploitable rules | Anti-rollback and revoked-revision lists |
| Only gateway updated, worker un-updated | Internal path still enforces old rights | Enforcement at action point and workload identity |
| Two regions edit policies concurrently | Conflicts or split brain | Clear issuing authority, controlled commit ordering |
| Engines interpret schemas differently | Inconsistent allow/deny | Compatibility checks and atomic activation |
| Stale resource attributes | Allowed based on prior tenant/status | Resource version/snapshot or read near authority |
| Failed update fetch treated as "no change" | Node stays on stale version indefinitely | Bundle age bounds and freshness alerts |
| Audit lacks policy digest | Cannot reproduce decision | Log trusted version context |

### 5.1. Do Not Treat a Valid Signature as Current Authorization to Use

A signature proves an artifact was once issued by a trusted source. It does not prove the artifact **is still allowed to be used**: a signed bundle may have been revoked due to a bug. The runtime must check digest, deployment scope, epoch, and anti-downgrade policies.

### 5.2. Do Not Trust Client-Supplied Version Labels

Clients must not choose `"policy v1"` to obtain laxer outcomes. Request fields like `requested_policy_version`, if present, may only serve verified legitimate purposes and never dictate which policy executes. Both policy and sensitive attribute sources must be selected from a control plane with controlled identity and permissions.

## 6. Scoped Policy Distribution Architecture

A reference model may comprise an immutable policy registry, release controller, authenticated update channel, and PEP/PDP at each service:

~~~text
 [Policy authors] -> [Review / tests / approval]
                            |
                            v
                  [Immutable registry]
                    digest + signature
                            |
                            v
            [Authorized release controller]
                    epoch / revocation
                     /          \
                    v            v
             [Region A]      [Region B]
              PDP/PEP          PDP/PEP
                 |                |
             [Service A]      [Service B]
                    \           /
                     v         v
               [Protected resources]

    Decision audit: digest + epoch + freshness + boundary
~~~

**A central registry does not mean all regions enforce the same version at all times.** Actual consistency depends on commit mechanisms, distribution, activation conditions, caches, networks, and enforcement points.

### 6.1. Separating Artifact, Activation, and Enforcement

Three distinct stages:

1. **Publish:** artifact is built, signed, stored immutably; not yet necessarily used in production.
2. **Activate:** release controller authorizes a digest for a specific environment/node group.
3. **Enforce:** PEP/PDP actually renders decisions using that artifact with valid context and freshness.

On rollback, never mutate published artifact bytes; issue an **assignment-change command** with auditing and a new epoch. An older artifact may only be selected if it remains safe and permitted. This prevents attackers from simply replaying an old configuration to reopen permissions.

### 6.2. Atomic Bundles

A complex policy may include:

- Allow/deny rules and mandatory guardrails.
- Schemas for subject, resource, action, and context.
- Role/scope mapping tables.
- Approved exceptions list, expirations, and owners.
- Engine compatibility and revision metadata.

If the runtime loads pieces at different times, it could pair new rules with old permission mappings. Package them as a **consistent snapshot** or design explicit version groups; activate only after loading, verifying, and compiling all components cleanly.

### 6.3. Source of Truth and Publishing Authority

Policy edits must flow through an administrative point with identity, authorization, and release history. If multiple admin portals can directly modify regions, there is risk of **version conflicts or review bypasses**. Define which system is authoritative for each policy category; avoid `"last writer wins"` for privilege expansions when independent updates collide.

## 7. Version, Epoch, Digest, and Freshness

To control synchronization, identifiers serve distinct roles:

| Field | Role | Illustrative example |
| --- | --- | --- |
| **policy_id** | Logical rule identifier | `billing.invoice.read` |
| **artifact_digest** | Identifies exact bytes of the bundle | `sha256:...` |
| **release_id** | Approved release group | `rel-2026-12-03-r3` |
| **policy_epoch** | Generation number incremented at authoritative source | `42` |
| **min_allowed_epoch** | Lowest level an enforcement point may still accept | `42` |
| **schema_version** | Input/output contract | `2` |
| **engine_version** | Evaluator semantics | `1.8.2` |
| **lease_expiry** | Deadline for state evidence remaining fresh enough | `10:03 UTC` |

**Digest** identifies content; **epoch** establishes change ordering within the issuer's scope; **lease** bounds how long a node may rely on a state snapshot. Epochs are meaningful only when issued by an authoritative source and persisted against unauthorized rollback. With uncoordinated epoch issuers, individual counters do not form a global order.

### 7.1. Release Descriptor Example

Assume the control plane issues an authenticated descriptor for production:

~~~json
{
  "release_id": "billing-authz-r43",
  "policy_id": "billing.invoice.read",
  "artifact_digest": "sha256:EXAMPLE_DIGEST",
  "policy_epoch": 43,
  "min_allowed_epoch": 43,
  "schema_version": 2,
  "engine_version_range": ">=1.8 <2.0",
  "environment": "production",
  "scope": ["invoice-api", "invoice-export-worker"],
  "issued_at": "2026-12-03T10:00:00Z",
  "lease_expires_at": "2026-12-03T10:02:00Z",
  "reason": "revoke-export-privilege"
}
~~~

IDs, digests, and timestamps in this example are synthetic. The descriptor must be **signed/authenticated by a trusted mechanism**, verified for audience/scope, and never user-supplied. The `lease_expires_at` field alone cannot guarantee immediate revocation: while the lease remains valid, a node may be unaware of a new revocation. Use leases only for accepted staleness levels or combine them with online checks/guardrails.

### 7.2. Version Vectors Across Multiple Attribute Sources

A decision may rely on policy epoch 43, entitlement revision 128, and resource revision 918. Recording each revision separately aids investigation; a single policy version does not represent everything.

~~~text
Decision context:
  policy_epoch:         43
  entitlement_revision: 128
  resource_revision:    918
  engine_version:       1.8.2
~~~

Do not combine three independent revisions and assume they form an atomic snapshot. If a **consistent snapshot across multiple stores** is required, you need synchronization/transaction mechanisms or concrete application guarantees; otherwise, specify divergence windows clearly and recheck at the enforcement point.

## 8. Push, Pull, Synchronization, and Rollout Confirmation

Policies can reach nodes via:

- **Push/watch:** control plane notifies of new releases; nodes receive and verify. Fast updates; must handle disconnects, delayed notices, and reconnects.
- **Pull/poll:** nodes periodically query the release controller. Easy to implement, yet introduces staleness windows determined by poll interval and backoff.
- **Hybrid:** listen to push notifications for fast updates, paired with periodic pulls to reconcile state and recover missed events.
- **Authoritative decision service:** sensitive decisions query a consistent PDP directly; trades off latency and availability during network faults.
- **Synchronous guardrail:** a critical permission barrier enforced on all access paths, while lower-risk business rules roll out gradually.

### 8.1. Node Lifecycle States

Every node should expose observable states:

~~~text
Discovered -> Downloading -> Verified -> Compiled -> Staged
                                                   |
                                                   v
                                                Active
                                                   |
                                    +--------------+-------------+
                                    |                            |
                                 Expired                     Revoked
                                    |                            |
                                    +------------+---------------+
                                                 |
                                        Deny / Restricted
~~~

Never jump straight from **Downloading** to **Active**. Nodes only use bundles verified for digest, signature, schema, engine, scope, and safety preconditions. Failed bundles must be recorded, with predefined rules to either continue serving or deny based on risk classification.

### 8.2. Deployment Confirmation Differs From Guaranteeing Every Request Is Safe

A release controller might track:

~~~text
target_nodes = 200
downloaded   = 200
verified     = 200
activated    = 198
unknown      =   2
~~~

Seeing "198/200 active" helps spot version drift, yet **does not guarantee** the remaining two nodes cannot process requests. When a new policy revokes sensitive rights, the system must **drain old nodes from serving paths or enforce live-state guardrails** before declaring revocation fully effective.

Do not rely solely on heartbeats if a node can lose coordinator connectivity while still receiving traffic. Coordinate enforcement state with load balancers, worker queues, and resource access paths.

### 8.3. Where Does Quorum Help?

A control plane can use distributed consensus/quorum to order release operations. This prevents two sources from publishing conflicting "current versions" within the consensus scope. However:

> **Quorum commit in the control plane does not automatically mean every PEP has applied the new policy.**

If security requirements demand that all new requests observe the revocation, the data plane must check sufficiently fresh versions at execution time or block nodes lacking proof. During network partitions, the system must deliberately choose between availability and preserving security invariants; you cannot simultaneously promise uninterrupted availability and current data across unreachable partitions.

## 9. Caches, JWTs, Session Permissions, and Revocation

Policy lag does not stem only from bundle distribution. **Entitlement caches** and self-contained tokens can also preserve old permissions.

### 9.1. A Signature-Valid Token Does Not Mean Permissions Are Still Valid

A JWT with a valid signature, expiring at 11:00, containing scope `invoice:export` was issued at 09:00. At 10:00, an admin revokes export rights. If an API only checks JWT signature and expiration without checking permission changes, it may continue allowing exports until 11:00.

Strategies:

| Mechanism | Benefit | Limitation |
| --- | --- | --- |
| Short-lived access tokens | Shrinks window for using stale rights | Still leaves a window until token expiry |
| Token introspection at authority | Learns revocation status close to decision time | Increases network dependency; authority must be genuinely consistent |
| Session/entitlement epoch | Rejects tokens or caches with overly old revisions | Must know minimum fresh revision from a trusted source |
| Revocation list/push invalidation | Reduces convergence time | If messages drop, nodes still need staleness bounds and rechecks |
| Central PDP for sensitive actions | Simplifies live-decision control | PDP becomes critical for latency/availability |
| Time-bounded policy lease | Stops indefinite cache use when disconnected | Cannot immediately halt revocations arising within a live lease |

**Never rely on JWT expiration or signature alone to promise "immediate revocation."** Stronger guarantees require checking an appropriately consistent entitlement source or enforcing blocks at every point tokens are consumed.

### 9.2. Accurate Cache Keys and Scope

If caching allow/deny decisions, keys must capture all influencing variables, such as:

~~~text
cache_key = (
  trusted_subject_ref,
  resource_ref,
  action,
  tenant_ref,
  policy_digest,
  entitlement_revision,
  relevant_resource_revision
)
~~~

This is a conceptual sketch, **not a complete caching algorithm**. Contexts like time, geography, device assurance, or resource state can also affect decisions. If a cache key omits an important variable, an allow decision for context A can be reused in context B.

Never expose tokens, emails, or sensitive content in visible keys within logs/metrics. Use properly permissioned internal identifiers and cache TTLs. For strict revocation requirements, you may **avoid caching allows** on critical paths, or cache only alongside current-state proofs and reliable invalidation.

### 9.3. Fail Closed Requires Scope Definition

"Fail closed" means **denying authorized-only operations when conditions cannot be verified**, not defaulting to shutting down every service on every failure.

Examples:

- Block **sensitive data exports** if the PDP or required revocation source is unreachable.
- Continue serving **public information** requiring no sensitive permissions if the system has independent paths.
- Use status notice pages or safely classified read-only modes.
- Never allow internal errors to fall into an **allow all** branch to "keep uptime."

Designs should document which actions require online checks, which allow leases, allowed timeouts, and incident notification channels.

## 10. Example: Decision Point Design With Freshness Verification

The pseudocode below illustrates the principle without binding to any library or protocol. **TrustedFreshnessProof** is verification output from an authorized management source—never accepted from clients and never substituting for that source's consistency guarantees.

~~~typescript
type Effect = "allow" | "deny";

type Request = {
  subjectRef: string;
  resourceRef: string;
  tenantRef: string;
  action: string;
  highRisk: boolean;
};

type ActivePolicy = {
  digest: string;
  epoch: number;
  schemaVersion: number;
  verified: boolean;
  revoked: boolean;
  scopeMatches: boolean;
};

type TrustedFreshnessProof = {
  authenticated: boolean;
  minRequiredEpoch: number;
  validUntilMs: number;
  scopeMatches: boolean;
  // The proof issuer must satisfy the chosen consistency contract.
};

function deny(reason: string): { effect: Effect; reason: string } {
  return { effect: "deny", reason };
}

async function authorize(
  request: Request,
  policy: ActivePolicy,
  nowMs: number
): Promise<{ effect: Effect; reason: string }> {
  if (!policy.verified || policy.revoked || !policy.scopeMatches) {
    return deny("UNTRUSTED_OR_REVOKED_POLICY");
  }

  // For actions requiring strict revocation, this source must be
  // queried/checked under a correspondingly strong consistency contract.
  const freshness: TrustedFreshnessProof | null =
    await getTrustedFreshnessProof(request);

  if (!freshness || !freshness.authenticated ||
      !freshness.scopeMatches || nowMs >= freshness.validUntilMs) {
    return deny("FRESHNESS_NOT_VERIFIED");
  }

  if (policy.epoch < freshness.minRequiredEpoch) {
    return deny("POLICY_TOO_OLD");
  }

  // Attributes must come from verified sources with freshness
  // suitable for the operation type, never straight from client requests.
  const trustedInput = await loadTrustedAttributes(request);
  if (!trustedInput || !trustedInput.isFreshEnough) {
    return deny("ATTRIBUTES_NOT_VERIFIED");
  }

  try {
    return evaluatePolicy(policy, trustedInput, request);
  } catch {
    return deny("EVALUATOR_ERROR");
  }
}
~~~

`getTrustedFreshnessProof`, `loadTrustedAttributes`, and `evaluatePolicy` are illustrative interfaces. To guarantee immediate revocation, confirming the epoch must correspond to a **strongly consistent source** at decision time, or have binding guardrails at the enforcement point. If `getTrustedFreshnessProof` only returns a lease issued minutes earlier, the code above **only guarantees bounded staleness per lease**, not immediate revocation.

Moreover, this is only a check **before** the operation. For writes or long-running jobs, bind evaluation time to execution time via transactions, rechecks close to the operation, or time-bounded, strongly consistent authorization sessions.

### 10.1. Mistakes to Avoid in the Example

~~~typescript
// Wrong: failure to fetch new version treated as permitted.
if (!policyServiceAvailable) return { effect: "allow" };

// Wrong: client-requested version dictates which policy runs.
const policy = registry.get(req.headers["x-policy-version"]);

// Wrong: confusing "no deny rules found" with "verified allow evidence."
if (denyRules.length === 0) return { effect: "allow" };
~~~

In secure architectures, **allow** must result from verified granting conditions using policies and data of appropriate freshness. Missing data, evaluator errors, or unverifiable scope must follow explicit error-handling paths.

## 11. Rollouts and Rollbacks When Multiple Versions Coexist

Rolling deployments or canaries often leave two policy versions running concurrently. This is acceptable for low-risk changes, yet needs strict controls for **privilege-expanding or privilege-revoking changes**.

### 11.1. Four Change Types and Precaution Levels

| Change | Potential impact | Approach |
| --- | --- | --- |
| Metadata edits without changing decisions | No allow/deny changes | Normal rollout with verification |
| Narrowing permissions for defensive fixes | Old policy may be overly broad | Protect all paths upfront or in parallel; restrict old nodes |
| Approved privilege expansion | New policy introduces additional allows | Semantic diff tests, guarded canary, audits |
| Changing schema/engine or input meaning | Outcomes may diverge due to compatibility | Atomic bundles, compatibility matrix, mixed-version testing |

### 11.2. Shadow Evaluation

In shadow mode, two versions evaluate the same request while only the **stable policy** governs the real action:

~~~text
Trusted request -> Stable PDP ----> Enforced decision
               \ 
                -> Candidate PDP -> Shadow-only decision
                                      |
                                      v
                            Compare allow/deny/errors
~~~

Key observations:

- **Deny → Allow:** permissions expanded; must trace to an approved change list.
- **Allow → Deny:** permissions narrowed; verify impact on legitimate users.
- **Error → Allow:** could indicate prior parse/input errors turning into allow; investigate thoroughly.
- **Unchanged outcome:** still test edge cases, adversarial inputs, and revocation effectiveness.

Shadow evaluation must not trigger real side effects or leak sensitive data through comparison systems. Evaluating a candidate on historical traffic also does not guarantee coverage of all attack paths.

### 11.3. Canaries Must Not Preserve Known Weak Paths

Suppose v17 permits reading another tenant's invoices due to a bug; v18 fixes it. Deploying v18 to 5% of traffic while leaving 95% on v17 **is not** a safe patch if attackers can choose or hit v17. In that case, block the buggy path at the PEP/guardrail globally, isolate or drain weak nodes from traffic, and then complete rollout.

5%/25%/100% stages are only appropriate when safety conditions permit coexistence; there is no universal canary ratio for every policy.

### 11.4. Rollback Does Not Mean Reverting to Vulnerable Policies

If v18 falsely denies legitimate users while v17 had a security flaw, rolling back to v17 reopens the vulnerability. Safer options:

1. Keep tenant-boundary blocking rules at enforcement points.
2. Temporarily restrict sensitive-permission features if safe decisions cannot be made.
3. Release v19 fixing the business bug while preserving invariants.
4. If truly reusing v17's bytes, issue an **approved new release** with a higher epoch and prove the contents remain safe within permitted scope.

Never let nodes self-downgrade because they failed to download a new bundle. That behavior becomes a replay/downgrade attack vector.

## 12. Split Brain, Network Partitions, and Priority Choices

In multi-region systems, a partition can isolate Region A from Region B. Meanwhile, an admin revokes permissions at the management authority. If B keeps receiving requests, the system must decide:

~~~text
                  [Authorized control plane]
                             |
                Network partition at 10:00
                          /       \
                         v         X
                    [Region A]  [Region B]
                      epoch 30    epoch 29
                         |           |
                        PEP         PEP
~~~

For **actions requiring current policy**, Region B lacks sufficient evidence to continue allowing and should deny or route requests to a verifiable path. For **actions tolerating bounded staleness**, B may use a verified version **only within lease/contract bounds**, then transition to a restricted state.

### 12.1. Do Not Use Local Clocks as the Sole Source of Truth

Nodes can experience clock drift; leases can be misread if clocks jump backward. Use appropriate clocks and timekeeping, account for clock skew, verify proof issuance timestamps, and bound durations. For sensitive revocations, never rely solely on client timestamps or TTLs compared against untrusted clocks.

### 12.2. Queue Processing and Batch Jobs

A job created at T1 under old permissions may run at T2 after revocation. If the worker trusts `"checked at enqueue"`, it may execute expired privileges.

Required controls:

- Authenticate enqueue source identity and payload integrity.
- Check **current permissions at job execution time**, by action and resource.
- Never accept a client-specified message version to select an older policy.
- Bind tenant, purpose, and permission scope to trusted requests.
- Re-check when jobs are retried, moved across queues, or run past deadlines.
- Use idempotency and controlled write preconditions to prevent duplicate effects on retries.

If execution requires strong multi-step guarantees, design appropriate transactions/checkpoints instead of checking only at job start.

### 12.3. "Availability First" Applies Only Within Classified Scopes

For public endpoints reading public content, policy distribution failures might not require blocking the entire API. For exporting customer records or transferring funds, the system may have to accept temporary disruption to preserve invariants. Decisions belong to the predefined **threat model and assurance level**, never left to ad-hoc convenience fallbacks per service.

## 13. Observing Policy Drift and Auditing Decisions

Consistency cannot be operated solely on faith that "the event was sent successfully." You need telemetry and alert conditions with clear owners.

| Monitoring group | Signals to measure | Meaning |
| --- | --- | --- |
| **Propagation** | Time from publish/activate to each node's confirmation | Convergence latency |
| **Active version** | Node counts by policy digest/epoch | Spot stale or anomalous nodes |
| **Freshness** | Lease age, failed proof fetches | Detect staleness-bound breaches |
| **Decision mismatch** | Allow/deny divergence rates between stable/candidate | Assess semantic changes |
| **Authorization failures** | Evaluator errors, missing inputs, invalid policies | Ensure errors never turn into allow |
| **Revocation** | Time from commit until all required paths block the permission | Verify SLA/contract |
| **Routing** | Requests still reaching under-versioned nodes | Detect rollout gaps |
| **Audit coverage** | Ratio of decisions with digest, epoch, reason, boundary | Investigation readiness |

### 13.1. Minimal Decision Record

Illustrative JSON with synthetic values:

~~~json
{
  "decision_id": "dec-5102",
  "timestamp": "2026-12-03T10:01:18Z",
  "service": "invoice-export-worker",
  "environment": "production",
  "region": "region-b",
  "boundary_id": "worker-to-sensitive-storage",
  "policy_id": "billing.invoice.export",
  "policy_digest": "sha256:EXAMPLE_DIGEST",
  "policy_epoch": 43,
  "entitlement_revision": 128,
  "schema_version": 2,
  "effect": "deny",
  "reason_code": "ENTITLEMENT_REVOKED",
  "freshness_proof": "verified-online"
}
~~~

Store sufficient evidence to trace **who/which permission** was checked in a controlled way; avoid putting tokens, PII, or full sensitive payloads into logs. Subject/resource IDs can be linked through separate RBAC-protected, retention-governed, audited investigation systems.

### 13.2. Alerting When Staleness Exceeds Bounds

Example alert message:

> "P1 | production | invoice-export-worker | 3 workers in Region B have not confirmed policy epoch 43 past approved threshold; queue holds 140 pending jobs; export actions are being safely denied. Owner: Identity + Invoice On-call. Runbook: inspect release controller, node health, and routing; reopen only after epoch/freshness confirmation."

This message cleanly distinguishes **controlled availability reduction** from an **unauthorized-allow breach**. If older nodes are found still executing exports, severity may be higher because invariants were violated.

### 13.3. Alerts Do Not Replace Enforcement

Detecting staleness after 5 minutes and paging on-call is insufficient if security requirements forbid 5 minutes of stale permission usage. Alerts enable detection and response; **enforcement points** must still check versions/freshness or block rights while data is missing.

## 14. Case Study: Cross-Region Export Permission Revocation

### 14.1. Context and Requirements

A SaaS platform operates two regions, A and B. Support staff receive tenant-scoped permissions to export customer statements, yet those rights can be revoked if an account compromise is detected. Requests enter via API Gateway, flow through Invoice API, and may enqueue jobs for `export-worker`.

The current system uses 60-minute JWTs, 10-minute entitlement caches, and an event bus for policy updates. Region B occasionally loses connectivity for 2–3 minutes. When an admin clicks "Revoke export," the UI immediately reports success once the entitlement DB updates.

**Required invariant:** after revocation is confirmed successful per contract, no new sensitive data export by that subject may be permitted along any execution path. This is a strong requirement that cannot be satisfied solely by a 10-minute cache or an eventual-consistency event bus.

### 14.2. Sequence of Events Under an Incomplete Design

| Time | Event | Risk |
| --- | --- | --- |
| 09:58 | User issued JWT with export scope, expiring at 10:58 | Scope may be checked without live state |
| 10:00 | Admin revokes export permission at identity source | Source knows the new state |
| 10:00:01 | Region A receives event, refreshes cache | A begins denying |
| 10:00:05 | Region B is partitioned, misses event | B still holds stale entitlement |
| 10:01 | API B receives export request with valid JWT | If reading only JWT/cache, B may allow |
| 10:03 | B reconnects and receives update | Exposure window existed until convergence |

Even though the event bus worked properly under eventual semantics, the system **violated the invariant**. Changing poll intervals from 10 minutes to 30 seconds does not fix it: a network partition can still exceed the threshold.

### 14.3. Verifiable Redesign

Place the export decision on an unbypassable enforcement point:

1. **Define the contract:** "revoked successfully" is confirmed only once protections for new requests are ready; the system must specify handling for in-flight requests.
2. **Trusted revocation source:** manage ordered revisions/epochs, verify admin identity, and audit every change.
3. **Authoritative check on export path:** at execution time, worker/API queries a live permission source with matching strong guarantees; unexpired tokens alone cannot authorize exports.
4. **Block when unverifiable:** if Region B loses reachability to the decision source and has no equivalent validity proof, workers do not execute exports; jobs can remain queued in an appropriate pending state.
5. **No internal bypasses:** all export entry points, including batch retries and admin tools, go through policy enforcement.
6. **Immutable data and transactions:** resource tenant is verified from trusted sources; permission checks bind to required access/write operations to prevent TOCTOU.
7. **Audit and recovery:** log decision revision/digest/reason, count blocked jobs, and verify current permissions before retrying.

If the architecture mandates offline serving, you must **change the revocation contract** to an acceptable staleness bound and publish the risk window. You cannot simultaneously promise "revoked immediately on commit" and "disconnected regions keep using allow caches regardless of state" without another safety guarantee.

### 14.4. Expected Results During Region Loss

| Component | Region A | Region B |
| --- | --- | --- |
| Source entitlement | Revoked | Unable to verify latest state |
| New export requests | Deny | Deny or defer, per contract |
| Public data reads | Still served | Can continue if independent of sensitive permissions |
| Jobs enqueued pre-revocation | Rechecked at execution time | Held for recheck; never rely on enqueue-time rights |
| Audit | Contains version and deny reason | Contains `FRESHNESS_UNAVAILABLE` or equivalent state |

Once the network recovers, verify Region B obtained fresh state and process jobs under **current permissions** rather than blindly replaying queues using previously cached allow states.

### 14.5. Hard Case: Permission Allowed Before Revocation

A large export job started at 09:59 and is still writing data at 10:00. To ensure no export continues post-revocation, the system must support job cancellation/checkpoints or permission re-verification at defined milestones. If business rules allow already-started jobs to complete, document this explicitly as an **exception to the effective-time contract**, with approved risks and procedures. Never implicitly treat enqueue time as the legal or security boundary for long-running tasks.

## 15. Testing Policy Consistency via Fault Injection

Because inconsistencies typically surface only under latency, network drops, or concurrent versions, testing a single instance under normal conditions is inadequate.

### 15.1. Testing Matrix

| Scenario | Test action | Expected result |
| --- | --- | --- |
| Two regions on same version | Send valid and invalid requests to each region | Same invariants enforced and explainable decision reasons |
| One region lags updates | Hold node on old epoch, revoke permission at source | Sensitive actions never allowed against contract |
| Lost/duplicated/reordered events | Drop a notification, then deliver out of order | Node neither activates revoked bundles nor downgrades |
| Registry unreachable | Sever new-policy download path | Node refuses unverified bundles; applies contract safe mode |
| Bad signature or digest mismatch | Supply tampered artifact | Refuse activation and emit integrity alert |
| PDP timeout | Send sensitive export while evaluator unresponsive | Reasoned deny/defer; no allow fallback |
| Stale attribute store | Change role/tenant, then send cached old claims | Never allow against invariants |
| Clock skew | Skew a node's clock | Leases/expiry never extended past bounds |
| Mixed engine versions | Same policy on v1/v2 evaluators | Block if unproven compatible, or results match contract |
| Queue retry post-revocation | Enqueue before, process after revocation | Worker verifies permissions at processing time |
| Canary with weak version | Intentionally route to old cohort | No bypass around mandatory protections |
| Rollback to vulnerable version | Request downgrade | Release controller/runtime blocks or retains guardrails |
| Audit outage | Shut down a log collector | Detect lost evidence; never treat missing logs as safe |

### 15.2. Testing an Invariant With a State Model

A property to uphold can be modeled as:

~~~text
For every sensitive export operation O:
    if revocation_effective(subject, O.action_time):
        O.must_not_be_authorized_by_stale_entitlement

For every decision D:
    D.allow implies policy_verified
                AND trusted_attributes_valid
                AND freshness_contract_satisfied
                AND tenant_boundary_respected
~~~

This is a **property specification**, not syntax for a specific testing tool. When turning it into tests, simulate commits, delays, partitions, reconnects, retries, and concurrent requests; verify against **resource operation outcomes**, not just PDP logs.

### 15.3. Checking Convergence Thresholds

If a policy category permits bounded staleness up to 60 seconds, measure separately:

- Time the change commits in the control plane.
- Time nodes learn of the new version.
- Time nodes verify and activate the bundle.
- Time nodes stop accepting the old version.
- Time enforcement points actually deny policy-violating requests.

A metric showing **P99 propagation of 12 seconds** does not prove **every node** converged within 60 seconds: rare failing nodes may sit outside the measured percentile. If the contract is a **hard upper bound**, enforce mechanisms to block non-compliant nodes after the deadline, alert, and audit exceptions.

## 16. Common Pitfalls and Fixes

| Anti-pattern | Consequence | Improved design |
| --- | --- | --- |
| "Policy saved in DB, so whole system is updated" | Ignores cache lag and enforcement points | Separate publish/activate/enforce; track per-node state |
| Relying solely on valid JWT expiry for permissions | Revocations have no effect before token expiry | Introspection/epoch/online checks for required operations |
| Relying solely on TTL for immediate revocation | Staleness window still exists | Update contract or add strong enforcement |
| Using old signed policy indefinitely while offline | Keeps revoked rules alive | Freshness bounds, deny/restricted states, anti-rollback |
| Gateway denies, worker skips checks | Internal path bypass | Enforcement near resources and on async paths |
| Syncing rules without syncing roles and resources | Authorization outcomes still conflict | Version/freshness controls across all required attribute sources |
| Treating quorum publish as all nodes updated | Nodes outside quorum still serve traffic | Track activation and block unqualified nodes |
| Rolling back on registry loss without checking old bundle | Reopens patched vulnerabilities | Use only approved releases with valid epoch/provenance |
| "Deny wins" for all conflicts without understanding policy | False denials or ignoring valid exceptions | Explicit conflict semantics, atomic versions, change reviews |
| Canary patches vulnerability for 5% of traffic | 95% still exposes attack path | Global guardrails or block weak path before rollout |
| Logs contain only policy name | Cannot reproduce exact version | Log digest, epoch, schema, engine, and safe context |
| Data-fetch failure treated as no special permissions | Can lose diagnostic and handling semantics | Clear reason codes, safe deny, proper alert severity |

## 17. Architecture Checklist and Practice Exercises

### 17.1. Pre-Approval Design Checklist

- [ ] Defined security invariants per action, tenant, resource, and environment.
- [ ] Listed PEP/PDP/PIP, workers, queues, and admin paths able to execute actions.
- [ ] Classified actions requiring strong/online checks versus bounded/eventual consistency.
- [ ] Described revocation effective point, scope, and handling of in-flight requests.
- [ ] Policy artifacts have immutable digests, trusted publishing sources, and deployment scopes.
- [ ] Epochs/anti-rollback have authoritative issuers and explicit revocation rules.
- [ ] Schemas, engines, and policies activate atomically or have tested compatibility contracts.
- [ ] Entitlement, resource, and session states meet required freshness.
- [ ] Caches/tokens are never used past approved validity bounds.
- [ ] Loss of PDP, registry, or network triggers appropriate deny/restricted paths for sensitive actions.
- [ ] Un-updated nodes cannot receive traffic along paths violating invariants.
- [ ] Permissions are checked at job execution time, handling races/TOCTOU for long tasks.
- [ ] Rollbacks never reactivate revoked policies or permissions.
- [ ] Audits log digest/epoch/freshness/reason without unnecessary secrets or personal data.
- [ ] Fault-injected partitions, event loss, stale caches, mixed versions, and queue retries.
- [ ] Alerts have owners, measurable thresholds, runbooks, and safe mitigation actions.

### 17.2. Exercise A — Choosing Consistency Levels

An application has three policies:

1. Users may view public articles only once a visibility flag is enabled.
2. Accounts locked after suspected compromise must not transfer funds.
3. Customer support agents whose customer-data download rights are revoked must lose access.

For each policy, determine **acceptable staleness**, **decision point**, **sync mechanism**, **behavior on permission-source loss**, and **network-partition tests**.

**Hint:** (1) may tolerate convergence depending on product needs; (2) and (3) carry high security risk, requiring live permission checks or blocking operations when unverifiable.

### 17.3. Exercise B — Analyzing Caches and Tokens

A JWT carries role `report_admin` expiring in 45 minutes; gateway entitlement cache TTL is 5 minutes. Admin revokes the role at 14:00. Report worker skips rechecking permissions because "gateway already authenticated."

Answer:

- For how long could old permissions still be accepted in the current design?
- Why is token expiry insufficient to guarantee revocation at 14:00?
- If the gateway updated yet the worker runs a job enqueued at 13:59, what can still happen?
- Which checks must be added at the API, worker, and revocation source?
- Which audit fields are needed to identify exports occurring after revocation?

### 17.4. Exercise C — Designing Split-Brain Behavior

Two regions accept requests independently. Control plane reaches only Region A after publishing epoch 53 blocking access to a sensitive resource. Region B remains at epoch 52 and can still serve Internet traffic.

Design an approach satisfying the invariant forbidding access to that resource. Describe:

1. Do ingress points know the minimum required version?
2. What prevents B from using the stale policy without receiving epoch 53?
3. Can traffic be blocked/rerouted or strongly consistent checks enforced at the resource?
4. When B reconnects, how are new bundles applied, queues processed, and audits verified?
5. If sacrificing availability, how should UX and error messaging be designed?

**Pass criteria:** never assume event push alone informs B of revocation, never turn timeouts into allow, and clearly explain guarantee boundaries during outages.

### 17.5. Exercise D — Reviewing a Rollout

A release proposal states:

~~~text
Policy v12 -> v13
Rollout: 5% -> 25% -> 100%
Observation: HTTP 5xx did not increase
Rollback: always revert to v12 on errors
Cache: 10 minutes
Audit: log policy name only
~~~

Point out at least **six flaws in the evaluation plan**, and propose semantic diffs, adversarial tests, version-drift metrics, guardrails, stop conditions, and safe rollback. Distinguish when v13 **narrows permissions to patch a vulnerability** versus ordinary feature changes.

## 18. Summary

**Security policy consistency** ensures security decisions across multiple services, regions, and asynchronous flows uphold agreed invariants. Achieving it requires jointly managing **policy versions, permission and attribute freshness, cache states, execution timing, network faults, and operational evidence**.

A system may choose eventual consistency for certain configurations and strong consistency for sensitive permissions. What matters is documenting **acceptable divergence windows**, measuring them, and ensuring requests cannot exploit stale paths to cross trust boundaries. When authorization conditions cannot be verified, secure designs enforce deliberate behavior rather than letting each service pick whatever is convenient.

Before releasing a policy change, always ask: **"If a region, worker, or token still holds stale state, can it still execute the action we just revoked?"** The answer must be proven via enforcement architecture, failure testing, and real decision audits.
