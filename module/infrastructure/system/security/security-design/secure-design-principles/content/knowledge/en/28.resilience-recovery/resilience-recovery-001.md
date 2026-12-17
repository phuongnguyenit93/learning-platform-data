# Secure Failure and Recovery

> **Chapter:** Resilience and recovery  
> **Module:** `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`  
> **Focus:** Apply secure design principles such as **least privilege**, **secure defaults**, **defense in depth**, **fail secure**, **trust boundary** delineation, attack surface reduction, and pre-implementation architecture reviews.  
> **Core Emphasis:** The system must transition into a **controlled failure state without self-granting permissions**, while maintaining safe functions, bounding impact, detecting, recovering, and proving that **permissions, data, state, and side effects** remain intact.

## 1. Opening Incident: Lost Policy Service and the `allowAll` Choice

A SaaS platform manages records for organizations A, B, and C. Requests to read, export, and share records are checked by the API against a dedicated Policy Decision Point (PDP). At 09:05, a network partition prevents the API from reaching the PDP.

The development team had previously added a fallback:

```typescript
// ANTI-PATTERN: if the Policy Service is lost, treat every authenticated request as allowed.
async function mayExport(principal: Principal, documentId: string) {
  try {
    return await policyService.allow(principal, "document.export", documentId);
  } catch {
    return principal.isAuthenticated;
  }
}
```

Traffic stayed "green," yet an integration from Tenant A holding a valid token exported Tenant B's data because the API stopped checking object-level authorization. By 09:25, the Policy Service recovered, yet several export jobs kept running and files had already been issued via long-lived signed URLs.

**The primary bug was not PDP downtime**—it was **converting an unknown/unverified outcome into `ALLOW`**, and then letting workers, storage, and caches extend the damage after the dependency recovered.

A sound design separates:

- **Non-sensitive, public** requests that can be served under a dedicated policy.
- Requests proven to hold **valid, unexpired, accurately scoped authorization** that can continue under an approved cache/grant contract.
- Requests needing a **fresh authorization decision** that must be denied or placed into a safe waiting state, never granted `ALLOW` by default.
- Jobs, files, and capabilities generated during an incident that must be investigated/revoked; "the PDP is healthy again" does not automatically undo side effects.

**Guiding question:** If right now AuthN, AuthZ, KMS, database, broker, DNS, or the control plane became unavailable, what **dangerous actions** will the system refuse to take, what **safe work** can still proceed, and **based on what evidence** will normal execution authority be restored?

### Learning Outcomes

After this lesson, learners can:

1. Distinguish *secure failure*, *graceful degradation*, *resilience*, *recovery*, *failover*, *rollback*, and *incident containment*.
2. Design failure states scoped by **subject–action–resource–context**, avoiding `catch { return true }`.
3. Identify consequences when AuthN/AuthZ, KMS, storage, brokers, DNS, certificates, policy caches, or the admin plane fail.
4. Apply timeouts, circuit breakers, bulkheads, backpressure, retries, and idempotency **without widening permissions**.
5. Choose conditionally among *read-only*, *quarantined*, *queued*, *limited-service*, or *deny sensitive operations* modes.
6. Separate **restoring availability** from **restoring integrity and authorization**, preventing side-effect replay and resurrection of revoked privileges.
7. Design observability, runbooks, incident response, failure injection, test matrices, and ADRs with safe recovery criteria.

## 2. Glossary: Related but Non-Equivalent Terms

| Concept | Core Question | What It Does Not Guarantee on Its Own |
|---|---|---|
| **Secure failure / fail secure** | When a control fails or evidence is missing, does the outcome preserve security invariants? | Does not automatically guarantee maximum uptime |
| **Fail closed** | Does an access boundary deny by default when a valid decision is absent? | Not necessarily the best state for purely public features |
| **Fail open** | When a control is missing, does the operation proceed unverified? | Usually dangerous for sensitive actions |
| **Graceful degradation** | Can functionality be reduced within safe bounds instead of total failure? | Must never silently drop authorization |
| **Resilience** | Can the system withstand faults, contain propagation, and meet objectives? | Does not prove data stayed accurate post-incident |
| **Recovery** | Can the system transition from a faulted state to an authorized operational state? | Server startup / HTTP 200 does not complete recovery |
| **Failover** | Can service shift to another instance/region/primary? | Does not guarantee identical state, IAM, and key policies |
| **Rollback** | Can code/config or data revert to an earlier version or state? | Cannot reverse sent transfers, emails, or already-revoked rights |
| **Containment** | Can a faulted or compromised component/authority be isolated? | Not yet fixing the root cause or recovering data |
| **RTO** | Target recovery time objective | Does not justify skipping integrity checks |
| **RPO** | Acceptable time-based data loss objective | Does not permit dropping or duplicating external side effects arbitrarily |
| **Blast radius** | How many assets/subjects are impacted by one fault/compromise? | Not solely determined by service count or subnet layout |
| **Error budget / SLO** | Service quality target level | Does not override confidentiality/integrity invariants |

### 2.1. "Fail Secure" Does Not Mean "Always Return 403"

Examples:

- Cannot reach PDP to authorize record export: **do not create new exports**.
- Cannot reach recommender: **return the page without recommendations**, keeping permissions intact for core data.
- Cannot reach write database: **put writes into maintenance/valid queuing**, never dumping arbitrarily into plaintext files.
- Cannot verify webhook signature: **do not apply webhook actions**; payloads may be stored under restricted permissions for investigation.
- Cannot load paid content entitlement: **do not serve paid content free** merely because the payment/entitlement service failed.

Fail secure is a **system invariant against a specific failure mode**, not a global HTTP status-code table.

### 2.2. Prioritize Security Outcomes

```text
PROTECTED ACTION:
  ALLOW only if:
    identity/evidence valid for this entry point
    authorization decision valid for exact action/resource/context
    required integrity/side-effect prerequisites hold
  otherwise:
    no protected side effect
    optional safe queue/read-only response according to policy
```

Here "protected action" includes private data reads, updates, grants, exports, signed URL creation, KMS decrypt calls, sending payments, and IAM changes—not only database writes.

## 3. Four Goals When Designing Secure Failure

**Goal 1 – Prevent privilege escalation on failure:** Losing a dependency never creates admins, broad-privilege guests, policy bypasses, or fallback key selection.

**Goal 2 – Contain damage:** If a worker, cell, cache, or issuer fails, prevent faults from cascading across tenants/regions and prevent duplicate side effects.

**Goal 3 – Serve remaining safe functionality:** Degrade only dependent features; keep read-only or public features available while their sources and permissions remain trustworthy.

**Goal 4 – Recover with evidence:** Gather sufficient proof of configs, policies, data, IAM, jobs, and new versions before reopening sensitive actions.

### 3.1. One Invariant per Layer

```text
S1. AuthN failure -> no invented trusted principal.
S2. AuthZ DENY/UNKNOWN/ERROR -> no protected ALLOW.
S3. KMS key/signature/integrity failure -> no plaintext/key fallback.
S4. Queue retries -> no duplicated irreversible business effect.
S5. Database failover -> no stale writer / cross-tenant mixing.
S6. Policy/role restore -> no resurrected revoked privilege.
S7. Control plane outage -> no emergency self-grant by runtime.
S8. Recovery cutover -> no production exposure before critical gates PASS.
```

A strong invariant specifies **enforcement location**, **data to check**, **measurement**, and **proving tests**. Writing `failSecure: true` in YAML without testing actual behavior is insufficient.

## 4. Operational States: Beyond HEALTHY and DOWN

Instead of a single boolean `serviceAvailable`, design states with clear semantics:

```mermaid
stateDiagram-v2
    [*] --> NORMAL: Controls and dependencies verified
    NORMAL --> DEGRADED: Noncritical dependency failure
    NORMAL --> CONTAINED: Security control or integrity uncertain
    DEGRADED --> NORMAL: Health and policy validated
    DEGRADED --> CONTAINED: Critical invariant fails
    CONTAINED --> RECOVERING: Incident controlled, candidate ready
    RECOVERING --> VERIFYING: Restore/rebuild and reconcile
    VERIFYING --> NORMAL: All required gates PASS
    VERIFYING --> CONTAINED: Any critical gate fails
    CONTAINED --> MANUAL_REVIEW: Evidence missing or high-risk action
    MANUAL_REVIEW --> RECOVERING: Authorized recovery plan
```

These states are a **logical model**; a system can track states per tenant, per resource, or per feature. Not every microservice has to transition together.

### 4.1. Behavior Table by State

| State | Situation | Permitted When Conditions Met | Prohibited |
|---|---|---|---|
| `NORMAL` | Policies and data verified | Actions within permissions and policy | Bypassing PEP |
| `DEGRADED` | Search/recommender unavailable | Authorized core data reads; drop auxiliary features | Exposing private data just to return results |
| `READ_ONLY` | Write system lost consistency | Reads from verified snapshot within permissions | Writes or grants from uncertain snapshots |
| `QUEUED` | Downstream temporarily slow | Accept jobs with clear authority, TTL/scope, and capacity bounds | Treating job acceptance as successful execution |
| `CONTAINED` | KMS/issuer/PDP suspected compromised | Block exact affected scope, preserve evidence | Auto-opening admin keys to keep running |
| `RECOVERING` | Restoring / catching up | Verify, reconcile, run tests under dedicated rights | Sending unscheduled payments/emails |
| `VERIFYING` | Component up but invariants unmet | Probes, read-only validation | Opening protected writes based on HTTP health |
| `NORMAL` post-cutover | Gates PASS, writers fenced | Serve under updated permissions and state | Dropping post-cutover drift monitoring |

**Note:** Even a `READ_ONLY` mode can **leak data** if stale ACLs permit revoked users. Thus "read-only is safe" holds only when **both read permissions and the served data source remain valid**.

## 5. Trust Boundaries in a Distributed System

```mermaid
flowchart TB
    USER["User / partner request"] --> GATE["Gateway/AuthN admission"]
    GATE --> API["API PEP: action + resource"]
    API --> PDP["Policy service + verified attributes"]
    API --> DATA[("Tenant-scoped DB and object storage")]
    API --> Q["Broker / outbox"]
    Q --> WORK["Worker principal + job PEP"]
    WORK --> DATA
    API --> KMS["KMS/key usage service"]
    ADMIN["IAM/CA/policy control plane"] -. "Governed changes" .-> GATE
    ADMIN -. "Governed changes" .-> PDP
    ADMIN -. "Governed changes" .-> KMS
    BACKUP["Backup/DR trust domain"] --> RESTORE["Isolated recovery workspace"]
    RESTORE -. "Authorized validated cutover only" .-> DATA
```

A failure at the **gateway** must not make backends skip AuthZ. A failure at the **PDP** must not let clients pick policies. A failure at **KMS** must not make data services emit plaintext. A failure at the **broker** must not make workers drop idempotency; a **control-plane** outage does not grant runtimes permission to alter IAM.

### 5.1. Failure Boundary Matrix

| Failure Boundary | What Can No Longer Be Trusted | What Remains Trustworthy If Valid and Evidenced |
|---|---|---|
| Client ↔ Gateway | Unverified headers/IDs/tokens | Authenticated context produced by a trusted verifier |
| API ↔ PDP | No fresh decision available | Valid scoped `ALLOW` cache per policy, if approved |
| API ↔ KMS | Key unwrapping or current key status | Ciphertext stays intact; never auto-decrypt |
| API ↔ DB | Freshness/transactions/write commits | Read-only snapshots with verified data integrity and authz |
| Broker ↔ Worker | Exactly-once delivery/acknowledgment | Operation IDs, idempotency store, and valid job authority |
| Worker ↔ External provider | Uncertain side-effect outcome | Provider receipts/statuses over verified channels |
| Region ↔ Region | Replication position and key/policy equivalence | Verified checkpoints, IAM/key mappings, and fencing |
| Runtime ↔ Control plane | New policy/cert issuance unavailable | Already-issued policies/credentials still valid per contract |

### 5.2. Fault Domains Differ from Trust Domains

A **fault domain** is the blast radius of correlated infrastructure failures (host, zone, region). A **trust domain** is the scope that issues and accepts identities/permissions. They can overlap, yet they are not identical.

Shifting workloads to a standby region solves the fault domain, yet if that region uses broad IAM roles or trusts the wrong issuer, the system **recovers uptime by destroying security boundaries**. Architecture reviews must examine both axes.

## 6. AuthN and AuthZ When Dependencies Fail: Preserving Least Privilege

Authentication and authorization must remain separate so a failure state is never misinterpreted:

```text
AuthN: credential -> authenticated principal, issuer, audience, expiry
AuthZ: principal + action + resource + context -> decision
```

An authenticated principal does not automatically hold rights to every action. When the PDP fails, never substitute `isAuthenticated` for object/tenant decisions.

### 6.1. Design Sum-Type Outcomes Instead of Ambiguous Booleans

```typescript
type PolicyResult =
  | { kind: "ALLOW"; subject: string; action: string; resource: string;
      policyVersion: string; validUntil: number }
  | { kind: "DENY"; reasonCode: string }
  | { kind: "UNKNOWN"; reasonCode: string }
  | { kind: "ERROR"; reasonCode: string };

function mayExecuteProtectedAction(
  r: PolicyResult,
  expected: { subject: string; action: string; resource: string },
  now: number
): boolean {
  return r.kind === "ALLOW"
    && r.subject === expected.subject
    && r.action === expected.action
    && r.resource === expected.resource
    && now < r.validUntil;
}
```

This illustrates **part of the contract**. Real implementations must verify that the result came from an authoritative component, check context/tenant/credential scope, principal/resource status, active policy validity, and cache invalidation. Never let callers construct `{kind:"ALLOW"}` and treat it as a real decision.

### 6.2. Authentication Failure Cases

| Scenario | Mistake | Right Behavior |
|---|---|---|
| Invalid token signature | Decode `sub` and use it | Do not establish a trusted principal |
| Issuer/audience mismatch | Trust generic "internal tokens" | Reject at APIs not designated as audience |
| JWKS/key fetch failure | Skip signature check | Accept only unexpired, trusted cached keys per policy; reject unknown tokens |
| Disabled principal | Check only token `exp` | Enforce revoke/disable state per contract |
| Session store unavailable | Trust self-declared `userId` cookie | Do not create privileged sessions |
| Wrong-service mTLS certificate | Accept any cert from the same CA | Verify peer identity and API permissions |
| Authenticator recovery failure | Auto-send new credentials to unverified email | Block sensitive enrollment/recovery |

### 6.3. Bounded-Stale Authorization Is Not Arbitrary Fail-Open

An application may decide to use short-lived cached permissions during transient PDP outages if business requirements and controls permit:

- Previously issued `ALLOW` for the **exact principal, action, resource, and context**.
- Result remains valid within TTL and revocation SLA bounds.
- Never reuse read-permission caches for delete, share, bulk export, or admin actions.
- **Sensitive** operations can always require fresh live checks.
- Caches maintain provenance/integrity, cannot be written by callers, and carry proper policy versions/invalidation.

**Pre-designed** example: a viewer has a valid 30-second scoped grant to read Document X; when Policy Service is down, the API can serve X from a safe snapshot, yet never uses `viewer=true` to read the whole tenant.

If a product requires near-instant revocation, long cached `ALLOW`s fail that requirement. **Caching is an explicit trade-off between freshness and security**, not an automatic fallback.

### 6.4. Distinguish New Requests from Already-Authorized Work

An export job already holding a grant may carry specific scope and expiry. On PDP timeout:

- If execution policy permits using an **unexpired, verified, unrevoked job authority**, the worker can process that exact job within limits.
- If a fresh status check is required (e.g., refund, role grant, data deletion), the worker must wait or reject when no decision is available.
- A self-asserted message field `authorized:true` or `requested_by=admin` **is not** an authoritative grant.

## 7. KMS, Secret Store, and Certificate Outages: Never Switch to "Optional Encryption"

Systems holding sensitive data rely on KMS to generate DEKs, unwrap keys, sign tokens, or validate certificates. When KMS is unavailable, a dangerous fallback is "encrypt later," using a shared hardcoded key, or emitting plaintext.

### 7.1. Separating Key Operations

| Operation | What Happens If KMS Fails? | Recovery Contract |
|---|---|---|
| Create key for new object | Never store plaintext labeled `encrypted=true` | Bounded wait/queue or reject write |
| Decrypt protected content | Never return plaintext from another source or try global keys | Use only policy-valid keys/caches; if missing, deny read |
| Rotate KEK | Never lose old ciphertext/key metadata | Pause migration, preserve recoverable state |
| Verify token signature | Never skip verification | Use valid trusted verification keys per rules |
| Sign new token | Never issue unsigned/weakly signed tokens | Do not mint new tokens without signing authority |
| Encrypt backup | Never store unprotected plaintext archives | Fail backup, track RPO, handle capacity safely |
| KMS key revoked/disabled | Never re-enable keys via runtime workarounds | Follow separate incident/change workflow |

### 7.2. DEK Caching: Performance and Blast Radius

Some services cache plaintext DEKs in memory to cut KMS calls. During a KMS outage, caches can help serve reads for **already-authorized** data within TTL; however:

1. Caches must bind exact key, tenant, purpose, resource, and version.
2. Never use DEKs invalidated or outside revocation contracts.
3. An RCE in the process can expose many DEKs if caches are too large or long-lived.
4. Define explicit behavior for cache misses, evictions, and partial key rotations.

Snapshots/ciphertexts stay intact even while KMS is temporarily down; **blocking decryption is not data loss**. Never fall back to plaintext just to keep availability charts green.

### 7.3. TLS/mTLS and Certificate Expiry

If a certificate expires, fails peer identity, or has an invalid trust chain, never auto-disable TLS verification (`verify=false`), accept any certificate, or downgrade internal APIs to unencrypted HTTP. Pre-provisioned, pre-tested standby certificates/keys can be used **per runbook** within trust policy bounds.

When an issuer/CA is suspected compromised, rotating leaf certificates alone may be insufficient; evaluate the CA/trust store, workload scope, revocation, and peers still trusting the old issuer.

### 7.4. Backups and Historical Keys

Recovering old backups may require older KEK/DEK versions. Never destroy old keys solely because the live database moved to a new version if archives/DR still depend on them. Conversely, if a key is compromised, retaining indefinite decryption access is also dangerous. Review **inventory, restore rehearsals, retention, and incident risk** before deleting or enabling keys.

## 8. Database Outages, Replicas, and Read-Only Degradation

The database is a critical dependency for data integrity and authorization attributes. Distinguish failure types:

| DB Incident | Risk | Handling Direction |
|---|---|---|
| Primary unreachable | Write availability drops | Block/queue bounded writes; failover with fencing |
| Read replica lag | Reading stale ACLs, balances, or resource states | Serve only actions whose staleness bounds are approved |
| Transaction timeout | Uncertain whether commit succeeded | Idempotency/operation status; no blind side-effect retry |
| DB constraint failure | Data/state violates invariants | Rollback / no side effect, investigate |
| Pool exhaustion | Requests slow down and queues grow | Backpressure / connection limits / fairness |
| Credential/role revoked | Runtime loses query permissions | Never fall back to superuser |
| Partial schema deployment | App and schema versions mismatch | Compatibility/migration gates, planned rollback |
| Tenant routing mismatch | Query hits wrong cell/tenant | Validate mapping/ownership and current access policy |

### 8.1. Conditional Read-Only Mode

If the primary fails, **resources with valid snapshots** can be served from replicas, provided:

- The replica is authenticated and not suspected of tampering.
- Measured lag stays within the contract for that action class.
- Read permissions **do not rely on overly stale ACLs** if users were revoked.
- Responses never leak another tenant's data or newly created objects missing from the replica.
- Never issue signed URLs/exports or write grants merely because "reads work from the replica."

For instance, a public info page may tolerate minutes of lag, whereas monetary balances, privilege revocations, or sensitive transaction states typically require **stronger freshness**.

### 8.2. DB Failover Requires Fencing

During a network partition, both the old primary and new primary may believe they are leader. If both accept writes, **split-brain** produces irreconcilable histories. Design leases/elections, writer epochs/fencing, and enforcement at the storage/writer gate—not just DNS updates.

```text
Old primary: epoch 42
New primary: epoch 43 after authorized promotion

Write with epoch 42 -> reject as stale
Write with epoch 43 -> accept only if other invariants hold
```

This only protects data if the **authoritative write endpoint checks epochs**, not merely a client-side config variable.

### 8.3. Recovery Does Not Mean Arbitrary DB Rollback

Restoring a DB to a pre-fault timestamp can drop payments, revocations, outbox events, and object uploads that already happened. Select evidenced checkpoints, reconcile valid changes and external effects, and never reset authorization state merely because the data snapshot is older.

## 9. Cache/Search/CDN Outages: Avoiding Stale Data and Stale Permissions

Caches reduce dependency load; during incidents, they can make a system **look alive** while serving wrong data.

### 9.1. Distinguishing Cache Types

| Cache | Impact When Stale | Strategy |
|---|---|---|
| Identity cache | Mixes up issuers/users or accepts disabled principals | Namespacing and session/revoke validity |
| Authorization cache | Old `ALLOW` spills across actions/resources/tenants | Scoped decisions, TTL/invalidation |
| Application data cache | Serves stale or cross-tenant content | Keys include tenant/resource/version and data classification |
| CDN cache | Serves private responses to wrong callers | `Private`/`no-store`, proper vary/keys, purge when needed |
| Search index | Leaks snippets, facets, counts from revoked data | Policy-aware queries and rebuilds/ACL invalidation |
| Secret/DEK cache | Uses disabled keys or exposes plaintext keys | Bounded lifecycle and strict scoping |

### 9.2. Degraded Features Must Never Expose Data

If the search engine is unavailable, hide the search box or use an **AuthZ-enforced query path** with resource caps. Never replace it by running `SELECT * FROM documents` and filtering in the UI just to keep the feature alive.

When a CDN fails, never fall back arbitrarily to a public bucket. When permission caches fail, never treat a cache miss as `ALLOW`. If caches serve older versions, evaluate **freshness and security classification** per action.

### 9.3. Protecting Cache Keys Across Trust Boundaries

```text
Incorrect:
  cache["document-42"] = private_body
  authzCache["user-7"] = true

Scoped form (illustrative):
  dataCache[tenant, object_id, version, representation, policy_scope]
  authzCache[principal_domain, principal, action, resource,
            context_version, policy_version, expiry]
```

Not every field must sit literally in the string key; invalidation/version epochs also work. The requirement is **never reusing a cached entry that is non-equivalent in another context**.

### 9.4. Caches Can Turn an Outage into a Prolonged Breach

The PDP may recover while an erroneous cached `ALLOW` persists; already-created export jobs remain queued; CDNs keep serving signed URLs. Recovery must include **cache invalidation, job/credential revocation, and reconciliation results**, not stopping when a health check turns green.

## 10. Timeouts, Retries, and Circuit Breakers: Bounding Faults Without Changing Policy

A distributed system cannot wait on dependencies forever. Unbounded retries amplify outages into cascading collapses; circuit breakers save resources for other requests yet **do not define authorization outcomes for you**.

### 10.1. Timeouts as Part of the Security Contract

```text
Request budget = 800 ms
  AuthN: verified context from trusted boundary
  AuthZ: 100 ms budget
  Data read: 350 ms budget
  Response serialization + network: remaining budget

If AuthZ cannot decide before deadline:
  no protected action
  return controlled unavailable/timeout outcome
```

Numbers are **illustrative** and must fit real SLOs and dependencies. The purpose is stopping services from hanging forever and exhausting threads/connections—never using timeouts to trigger `allowAll`.

### 10.2. Retry Only Semantically Safe Operations

| Operation | Safe to Retry? | Prerequisites Before Retrying |
|---|---|---|
| Read-only policy lookup | Usually yes within bounded budget | Same principal/action/resource/context, no fallback widening |
| Fetch public metadata | Yes if side-effect-free | Deadlines, backoff/jitter, trusted source |
| DB read | Depends on consistency needs | Do not mistake stale rows for current state |
| Create job | Yes with operation ID / unique constraint | Never spawn multiple jobs for one request |
| Send payment/refund | Never blind retry after timeout | Provider idempotency key / status reconciliation |
| Grant admin permission | Requires fresh authorization and idempotency/audit | Never re-run under `system` superuser |
| Generate signed URL | Re-check scope/expiry per issuance | Never mint long-lived capabilities to mask errors |
| Change KMS policy | Avoid blind auto-retries lacking evidence | Change workflow, exact target/version/approval |

**Retrying the same request does not mean state stayed constant:** memberships, owners, policies, or tokens may have changed. Sensitive actions need fresh preconditions/versions before side effects.

### 10.3. Circuit Breakers Do Not Grant Permissions

```mermaid
stateDiagram-v2
    [*] --> CLOSED: Dependency healthy
    CLOSED --> OPEN: Failure threshold
    OPEN --> HALF_OPEN: Cooldown, bounded probes
    HALF_OPEN --> CLOSED: Verified recovery
    HALF_OPEN --> OPEN: Probe fails
```

When the PDP breaker enters `OPEN`, new requests **lack an authorization decision** unless an approved policy path/cached decision remains valid per contract. Breakers **stop calling a failing dependency**, never convert outcomes to `ALLOW`.

### 10.4. Exponential Backoff with Jitter

```text
retry_delay = min(max_delay, base_delay * 2^attempt)
with jitter, bounded number of attempts and overall deadline
```

Prevents synchronized retries when a dependency recovers (*thundering herd*). Never apply one retry policy to all actions: public reads, role grants, payments, and KMS decrypts carry different risks.

### 10.5. Bulkhead Isolation

Separating thread pools, connection pools, worker queues, or concurrency limits prevents export surges from starving critical AuthN/API paths. Examples:

- A burst of large exports from Tenant A cannot exhaust DB pools serving Tenant B.
- Search timeouts do not block login or incident recovery actions.
- Throttled rotation workers do not shut down legitimate decryption.
- Monitoring and control-plane approvals retain dedicated capacity during incidents.

Bulkheads only reduce **fault propagation**; if all pools share a credential allowed to read every tenant, **security blast radius stays wide**.

## 11. Backpressure, Rate Limits, and Preventing Resource Exhaustion

Resilience directly affects availability security. Attackers can abuse CPU/KMS/DB-heavy endpoints or flood queues to cause DoS, pushing systems into weaker fallback paths.

### 11.1. Separate Request Admission from Authorization

```text
Admission:
  Is request syntactically valid and within quotas/capacity?

Authentication:
  Who is calling, under which credential?

Authorization:
  May this subject perform this action on this resource?

Execution:
  Are preconditions, state transitions and idempotency satisfied?
```

Steps can be optimized or reordered safely, yet **rate limits never replace AuthZ**. Remaining tenant quota does not grant access to Document B; permission to delete does not allow sending unlimited concurrent delete requests.

### 11.2. Multi-Dimensional Quotas

| Dimension | Example | Risk If Unseparated |
|---|---|---|
| Per principal | Requests/exports per user/workload | One credential consumes all capacity |
| Per tenant | CPU, storage, export jobs, KMS calls | One customer degrades many customers |
| Per action | `report.export` capped lower than `report.read` | Expensive endpoints get abused |
| Per resource | Concurrent writers per document | Race/lock contention and state corruption |
| Per cell/region | Queue/connection limits | One fault cascades region-wide |
| Per issuer/source | Token validation rate, unknown `kid` lookups | Abuse of JWKS fetches/crypto verification |
| Control plane | Key/IAM/role change rate | Mass privilege edits or admin DoS |

### 11.3. What Happens When the Quota Store Fails?

An unreachable quota store can trigger two divergent strategies:

- **Protected expensive operations:** halt new jobs or enforce a pre-defined **conservative local limit**.
- **Essential public requests:** continue under local quotas/guards if threat model and availability policy allow.

Never treat `quotaServiceUnavailable` as `unlimitedQuota` across all actions. Local limiters must account for multi-replica bypass; acceptable temporary quota overage should be **quantified and documented**.

### 11.4. Priority-Based Load Shedding

During overload, drop batch exports and recomputations first, prioritizing urgent/authorized reads, health, and incident control. Still, "prioritize VIP/admin" never means skipping IAM checks; separate **resource priority** from **execution authority**.

## 12. Queues, Outboxes, and Idempotency: Never Duplicate Side Effects on Recovery

An error after initiating an action typically leaves three possibilities:

```text
1. Not executed yet.
2. Executed, but client/worker missed the acknowledgment.
3. Partially executed across different systems.
```

Without distinguishing these, retries can create double charges, double emails, duplicate exports, or repeated admin role grants.

### 12.1. Job Model with Authority and State

```text
Job:
  job_id = export-J88
  operation_id = op-774
  owner_principal = user-42
  tenant_id = tenant-A (trusted resource scope)
  action = report.export
  resource_id = report-A17
  delegated_execution_grant = scoped, time-limited
  state = ACCEPTED | QUEUED | RUNNING | SUCCEEDED | FAILED | CANCELLED
  version = 5
```

Producers must check job-creation permissions; workers must verify execution permissions against job authority and resource state. **Self-asserted `authorized=true` messages** or internal network origins are insufficient.

### 12.2. Outbox/Inbox and Commit Points

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant D as DB transaction
    participant O as Outbox relay
    participant B as Broker
    participant W as Worker
    participant P as External provider
    C->>A: Execute operation ID op-774
    A->>A: AuthN/AuthZ + validate
    A->>D: Commit business state + outbox event atomically
    D-->>A: Committed or status uncertain
    O->>D: Fetch pending outbox
    O->>B: Publish with stable event ID
    B->>W: Deliver (may repeat)
    W->>W: Inbox/dedupe + verify job authority
    W->>P: Use stable provider idempotency key
    P-->>W: Receipt/status
    W->>D: Persist result and ack state
```

Outboxes tie events to DB commits transactionally, yet **do not automatically guarantee exactly-once at external providers**. Pair them with provider operation IDs, idempotency, deduplication, receipts, and reconciliation.

### 12.3. Choose Business-Meaningful Idempotency Keys

Bind idempotency keys to **business intent** and scope rather than generating fresh keys per retry:

```text
tenant-A / order-71 / refund-request-1
```

Never reuse one key for all refunds on an order if multiple partial refunds are valid; never accept caller-chosen keys to read another principal/tenant's results. Persist scope, results, and state per policy.

### 12.4. Do Not Equate Timeout with Failure

After a payment provider call times out, the action may already have succeeded. Retrying immediately with a new operation ID risks double charging. Recover by **querying provider status** or reusing the mutually supported idempotency key; lacking proof, transition to `UNKNOWN` for reconciliation rather than assuming `FAILED`.

### 12.5. Queue Backlogs During Recovery

Upon recovery, millions of messages may wait. Do not blindly enable all consumers at once when:

- Jobs passed TTL or permissions were revoked.
- Objects/tenants are mid-migration.
- Pre-incident data/role versions are incompatible.
- External providers remain degraded.
- A message already executed and lost its ack.

Use **bounded draining**, per-tenant fairness, replay validation, dead-letter quarantine, and rate limits.

## 13. Isolation by Tenant, Cell, and Workload

Secure resilience targets shrinking two distinct scopes:

1. **Fault blast radius:** how many requests/tenants/services suffer if one component fails?
2. **Security blast radius:** how many keys, datasets, policies, and actions can an attacker reach after compromising one credential/process?

Evaluate both dimensions side by side for every architectural choice.

### 13.1. Isolation Layers

| Layer | Fault Isolation | Security Isolation |
|---|---|---|
| Per-tenant quotas | Tenant A cannot exhaust B's capacity | Does not block cross-tenant reads alone |
| Per-cell queues/worker pools | One backlog does not stall every cell | Stronger if workload IAM is also per-cell |
| Per-tenant DB schema/DB | Cuts cross-tenant operational mistakes | Effective only if credentials/roles are not overly broad |
| Network policies/mTLS | Limits dependencies and lateral traffic | Authenticates workloads; never replaces object AuthZ |
| KMS keys per purpose/tenant | Limits single-key coupling and rotation scope | Shrinks key-use blast radius if IAM enforces properly |
| Policy domain isolation | A bad rule rollout spares other tenants | Requires verifying policy consistency and control plane |
| Independent control-plane rights | Narrows change scope | Stops runtimes from self-escalating out of scope |

### 13.2. Cell Routing Is an Authoritative Boundary

```text
tenant-A -> cell-1
tenant-B -> cell-2
```

Routing mappings must come from protected sources; never let clients pass `cell=2` and use `cell-1` credentials to reach Tenant B's data. If `cell-1` fails, do not shift A onto `cell-2` by granting Worker A access to B's DB. Cross-cell failover requires an explicit **migration/failover policy**, versioned mappings, source-target permissions, cryptographic key scoping, and verified isolation.

### 13.3. Per-Tenant Graceful Degradation

If Tenant A's exports cause overload, put A in `EXPORT_PAUSED` while B and C continue normally per policy—no need to shut down the entire cluster. Still, prevent tenants from bypassing quotas by spoofing path/header `tenantId` values or switching between shared-quota integration credentials.

### 13.4. Shared Control Planes Remain Shared Failure Domains

Cells with separate queues and DBs often share IAM, PKI, DNS, artifact registries, or policy publishers. Those shared dependencies can cause **correlated failures** or global compromises. Multi-cell designs must inventory control-plane dependencies, cert/key renewals, and safe operation when the control plane is temporarily unreachable without failing open.

## 14. Data Recovery: Availability Reopens Only After Integrity Gates

A snapshot restores a database quickly, yet restored data can **miss events**, orphan object references, revive revoked permissions, or diverge from external payments. Recovery therefore requires **multiple evidence sources**, not just backups with "valid checksums."

### 14.1. Roles of Backup and Recovery

```text
Backup:
  Preserve recoverable data and verified provenance.

Restore:
  Reconstruct candidate state in isolated environment.

Reconciliation:
  Integrate valid operations, external outcomes and current rights.

Cutover:
  Promote state only if security and business invariants hold.
```

Specific mechanisms (snapshots, PITR, event replay, selective repair, immutable backups) depend on database engine, event stores, and business logic. Never apply one blanket "full restore" runbook to every corruption scenario.

### 14.2. Gates Before Production Cutover

| Gate | Must Prove | If FAIL / UNKNOWN |
|---|---|---|
| Backup provenance | Manifest/chain and trusted signer | Quarantine candidate |
| Crypto/integrity | Key versions, AEAD/tags/checksums, object references valid | Never use unverified data |
| Schema/constraints | Schemas, unique/FK constraints, valid txn/log positions | Do not open writes |
| Business | Ledgers, orders, inventory, external receipts reconciled | Block related operations |
| Authorization | Revoked roles/sessions/tokens do not resurrect | Never serve out-of-policy resources |
| Async | Queue offsets, dedupe, and side effects clear | Keep workers/senders restricted |
| Cutover | Old primary fenced, new writer version authoritative | Never allow two writers |
| Audit | Recovery actions and decisions evidenced | Do not legitimize un-audited privilege changes |

### 14.3. Right Data with Wrong Permissions Is Still a Failure

Suppose Tenant A's 09:00 backup holds a `support-admin` grant revoked at 09:20, and at 10:00 the DB restores to 09:00. Restoring the old grant and honoring it for reads **increases availability while breaking confidentiality and authorization integrity**.

A recovery workflow can retain older content versions while applying a **current revocation/authorization overlay** from trusted sources. Depending on domain, historical ACLs may be kept for forensics, yet **must not grant active access on new requests**.

### 14.4. Recover Inside an Isolated Environment

Severe incidents can embed corrupted data or malware inside backups. Restore into isolation:

- Dedicated identities without default global IAM/KMS permissions.
- Zero egress capable of firing production payments, webhooks, emails, or events.
- Allow only appropriately authorized validators to inspect sensitive records.
- Never run unverified scripts/migrations extracted from backups.
- Preserve manifests/versions/logs and run compatibility checks.
- Promote solely via an approved workflow with tested routing and fencing.

A validly signed backup captured **after corruption began** still holds corruption. Provenance and freshness never replace business invariant checks.

## 15. DR, Region Failover, and Security Control Parity

DR topologies pair primary Region A with standby B. "Region B exists" does not prove B enforces equal security controls.

### 15.1. What Does DR Parity Require?

| Component | Must Match / Verify Before Failover |
|---|---|
| Service identity | Workload principals, issuers, audiences, mTLS identities in Region B |
| IAM | Runtime roles, DB grants, storage permissions, deny policies |
| KMS/PKI | Key material/replicas, key versions, data residency, certificate trust |
| Policy | Policy bundle versions, tenant membership sources, revocation propagation |
| Data | Replication positions, object versions, transaction consistency |
| Queue | Event offsets, outbox/inbox, unfinished job authorities, dead-letter queues |
| CDN/DNS | Routing, TTLs, private response controls, split-brain prevention |
| Audit | Cross-region audit continuity, trusted timestamps/operation IDs |
| Capacity | Standby quotas, KMS throttling, connection limits, per-tenant fairness |
| Recovery | Cutover approvals, rollback, key restore, post-cutover security probes |

### 15.2. Failover Must Never Self-Grant Permissions

Anti-pattern:

```text
if regionA_unavailable:
   send to regionB
   use db_admin_credentials
   disable certificate verification
   skip policy middleware to reduce latency
```

Standby regions must independently authenticate and authorize per approved contracts. If a component lacks required keys or policies, **shed sensitive features** rather than widening authority.

### 15.3. Replicated Data Can Lag Behind

Transactions committed in A may not have reached B yet during failover. External providers may already hold charges unknown to B. Verify:

- Actual RPO and verified commit watermark.
- Post-checkpoint operations requiring replay/reconciliation.
- Confirmation the source wasn't corrupted before replicating.
- Old primary writes fenced prior to promoting B.
- Whether in-flight jobs in A can still trigger side effects.

### 15.4. Drills Must Test Security, Not Just Traffic

DR rehearsals should run with production-equivalent roles/identities in suitable sandboxes, verifying:

1. Tokens with valid issuers/audiences pass; invalid ones fail.
2. Tenant A cannot read Tenant B's data post-routing change.
3. KMS decrypts only for exact purpose/tenant/version.
4. Workers do not double-send events/payments.
5. Old writers are rejected under the new epoch.
6. Audits and monitoring retain continuity.
7. Legitimate functions operate after failover.

## 16. Network, DNS, and Service Mesh: Restoring Connectivity Without Weakening Auth

Many resilience incidents start in network partitions, DNS resolution, load balancers, or service meshes. You may establish **new network paths**, yet service identities and API permissions must remain intact.

### 16.1. Common Dangerous Reactions

| Incident | Dangerous "Quick Fix" | Controlled Alternative |
|---|---|---|
| DNS service discovery fails | Hardcode unverified replica IPs | Standby endpoints with verified identity/policy |
| mTLS handshake fails | Disable mTLS / skip certificate validation | Check CA, SAN/identity, cert rotation; stay fail-secure |
| Service mesh proxy fails | Bypass sidecar directly to broadly privileged service | Direct routes only if PEP/transport/IAM remain enforced |
| Gateway overloaded | Let backends trust any `X-User-Id` | Admission/load shedding, backend AuthN/AuthZ contracts |
| Region partition | Let both primaries accept writes | Fencing/leader consensus or keep one side read-only |
| TLS certificate expired | Switch internally to "temporary" HTTP | Verified standby certs / recovery issuance |
| Firewall blocks KMS | Open egress `0.0.0.0/0` permanently | Scoped egress policy per endpoint and identity |
| Time sync fails | Disable token expiry validation | Restore trusted time sources and enforce bounded clock skew |

### 16.2. Trust Propagation Across Multiple Hops

```text
User -> Gateway -> API -> Worker -> Storage
```

Gateway authenticates users; API enforces resource AuthZ; workers use distinct workload identities and job authorities; storage enforces IAM/capability scopes. **Hop-by-hop mTLS does not carry end-user permissions.** When a hop fails, never trust self-asserted `X-User-Id` headers to "fill in" identity.

### 16.3. Time/Clock Failures Have Security Consequences

Time governs token `exp`/`nbf`, certificate validity, nonce windows, one-time grants, cache TTLs, leases/fencing, and signed URLs. On heavy clock drift:

- Never simply turn off expiration checks.
- Enforce trusted time sources/clock discipline with protocol-appropriate skew bounds.
- Separate monotonic clocks for deadlines/retries from wall clocks for time-based claims.
- Transition to restricted mode when temporal authority cannot be verified.

## 17. Policy/IAM Control Plane Outages or Bad Rollouts

A sensitive failure domain is the **control plane**, which defines and distributes permissions, keys, certificates, routes, and security configs.

### 17.1. Data Plane and Control Plane Need Different Behaviors

During temporary IAM/policy publisher outages, the **data plane** may keep using already-issued, valid rule bundles/credentials per policy. However, **control-plane mutations**—granting admins, minting new workload certs, rotating root/issuers, or altering storage policies—must never self-approve because an admin service is unreachable.

### 17.2. Safe Policy Rollouts

```mermaid
flowchart TD
    AUTHOR["Reviewed policy change"] --> TEST["Static checks + regression/negative tests"]
    TEST --> SIGN["Authorized publisher + integrity proof"]
    SIGN --> CANARY["Canary cell / limited scope"]
    CANARY --> OBS["Monitor decisions, denies and error rates"]
    OBS --> GATE{"Security and health gates PASS?"}
    GATE -->|"Yes"| PROMOTE["Progressive rollout"]
    GATE -->|"No"| QUAR["Stop rollout; choose approved rollback"]
    PROMOTE --> CONF["Verify all PEPs use intended versions"]
    QUAR --> CONF
```

Rolling back a policy to a prior version **is not automatically safe** if that version had a patched flaw. Maintain **deny-regression tests** and semantic rollback rules: rolling back code may be fine, yet never resurrect a dangerous allow rule.

### 17.3. Signing and Verifying Policy Bundles

Downloaded policy bundles should undergo approved integrity/provenance validation; consumers require trust anchors and version/expiry checks. Even a validly signed bundle can hold flawed logic or privilege escalation if code review was bypassed.

### 17.4. Never Let Runtimes Self-Modify Permissions on Error

If a worker hits KMS `AccessDenied`, the fix is not granting `kms:Decrypt *`. If an API gets `403` from storage, never flip the bucket public. If a rollout breaks, never auto-disable RLS or auth middleware. **Every control-plane change** requires proper permissions, scope, auditing, and threat-model-aligned emergency workflows.

### 17.5. Emergency Changes and Break-Glass

Genuine break-glass requires:

- Individual principal, strong authentication, no shared accounts.
- Narrow scope/actions/duration, TTL, and automatic revocation on expiry.
- Approval or compensating controls matching the urgency level.
- Independent audit/alerts, post-incident review, and explicit closure criteria.
- Never substituting permanent `ALLOW ALL` on IAM/tenant policies.

A process called "break-glass" consisting of a shared admin password in a wiki **fails both separation of duties and accountability**.

## 18. Observability: Knowing When a Failure State Remains Safe

An `uptime=99.99%` dashboard means little if during the 0.01% incident the API leaked unauthorized data. Measure **health** and **security invariants** separately, correlated by operation IDs and business effects.

### 18.1. Minimum Signals

| Signal | Purpose | When Anomalous |
|---|---|---|
| `authn_validation_failure` | Issuer/audience/signature/session issues | Check rates, compromised credentials, or trust drift |
| `authz_allow_deny_unknown_error` | Policy decisions per action/resource/tenant | Inspect `ERROR`/`UNKNOWN` rates and side effects |
| `policy_cache_age_by_action` | Extent of stale decision usage | Compare against revocation SLA and policy |
| `kms_decrypt_denied_or_timeout` | Key/IAM/dependency issues | Block plaintext fallback; identify scope |
| `circuit_breaker_state` | Dependency faults, recovery probes | Ensure `OPEN` state never bypasses authz |
| `retry_rate_and_budget_exhausted` | Retry storms, timeout amplification | Enforce backpressure and bounded concurrency |
| `queue_backlog_age` | Jobs risking TTL expiry / stale authz | Drain per policy, no blind replay |
| `duplicate_operation_detected` | Idempotency/replay issues | Reconcile external receipts |
| `replication_lag_and_writer_epoch` | Read staleness / split-brain | Block sensitive actions or failover |
| `cache_invalidation_lag` | Stale permissions/data | Prevent cross-tenant leaks |
| `backup_restore_integrity` | DR candidates and last-known-good | Block cutover if gates fail |
| `policy_bundle_version_by_pep` | Drift across services/regions | Halt rollout and investigate |
| `privileged_change_audit` | Spot emergency self-grants | Independent alerting and review |
| `tenant_error_budget` | Per-tenant/cell fault impact | Bound cross-tenant blast radius |

### 18.2. Telemetry Must Not Create a New Incident

Never dump raw tokens, session cookies, API keys, plaintext DEKs, private keys, or sensitive payloads into debug logs. Log **reason codes, non-secret credential refs, principal domains, actions, resource refs, policy versions, and correlation IDs** under strict ACLs and retention.

When telemetry backends go down, define which actions may continue and which privileged changes require **durable auditing before commit**. Reading already-authorized data and deleting audit logs or KMS keys have vastly different sensitivity.

### 18.3. Monitor Outcomes, Not Just Status Codes

A request returning `403` after already enqueuing an export job is a failure. A `503` after sending a refund without recording an operation ID is also a failure. Instrument **side-effect boundaries**: DB commits, queue publishes, object writes, KMS calls, and external provider receipts.

### 18.4. Preventing Alert Fatigue During Incidents

Prefer **actionable** alerts: `"PDP timeout blocked report.export in cell-2; zero new exports created"` beats `"500 errors high"`. Include owners, tenant scope, fallback state, gates to check, and runbook links—without leaking customer data into public alert channels.

## 19. Incident Response and Recovery: Distinct Phases

When compromise is suspected, prioritize **containment** before **recovery**. For non-adversarial dependency outages, more steps can be safely automated within verified bounds.

```mermaid
flowchart TD
    DET["Detect failure or compromise"] --> CLASS["Classify: security-critical vs availability-only"]
    CLASS --> SCOPE["Establish affected principals, tenants, actions and data"]
    SCOPE --> CONTAIN["Contain: revoke/isolate/fence, preserve evidence"]
    CONTAIN --> PLAN["Choose safe degraded mode and recovery candidate"]
    PLAN --> REST["Restore/rebuild under bounded recovery authority"]
    REST --> VERIFY["Verify AuthN/AuthZ, data integrity, keys, jobs and external outcomes"]
    VERIFY --> GATE{"All mandatory gates PASS?"}
    GATE -->|"No"| HOLD["Stay restricted; investigate or partial service"]
    HOLD --> PLAN
    GATE -->|"Yes"| REOPEN["Progressive re-enable + monitor"]
    REOPEN --> POST["Review root cause, rotation, tests, controls"]
```

### 19.1. Asset-Based Severity Classification

| Incident | Impact Type | Initial Response |
|---|---|---|
| Recommender timeout | Auxiliary availability | Disable recommendations; keep core API |
| PDP outage | Critical permission decisions | Deny actions needing fresh decisions; allow valid scoped cache if policy permits |
| Suspected JWT signing key leak | Trust/authentication compromise | Stop signer; untrust suspect key per emergency plan |
| Runtime KMS credential leaked | Key usage compromise | Revoke identity, restrict decryption, assess data exposure |
| DB corruption | Integrity/availability | Halt damaging writes, pick last-known-good, isolate restore |
| One tenant flooding exports | Capacity abuse | Per-tenant quotas/queue isolation; never weaken AuthZ |
| Region partition | Availability + split-brain risk | Fencing/election; never enable two writers |
| Backup repository deleted | DR compromise | Contain admin credentials; verify immutable/offline copies |

### 19.2. Containment Actions Must Be Ordered

If **key compromise is suspected**, restarting services with the same credential does not stop the attacker. If **policy publisher compromise is suspected**, rolling back to an older bundle signed by that same publisher does not restore trust. If **data corruption occurs**, replicating immediately to DR spreads the damage.

Identify **remaining trusted anchors** and avoid actions that reopen attacker paths. Pausing sensitive capabilities beats rushing recovery inside a compromised trust domain.

### 19.3. Bounding Blast Radius of Emergency Permissions

A recovery operator needing to restore Dataset A does not need plaintext access to B/C or rights to edit root CAs. Emergency permissions require narrow TTLs, tight scopes, approvals, and auditing. "Incident" never grants permanent exemption from least privilege.

### 19.4. Outage Response vs. Compromise Response

- **Non-adversarial dependency outage:** use retries, valid caches, runbook failovers, and bounded queues.
- **Credential/key/policy compromise:** revoke trust, audit issued tokens/data exposure, inspect modified policies/issuers, and contain.
- **Data corruption:** verify last-known-good, side effects, ACLs, and restore candidates.

A working circuit breaker **does not fix a leaked key**; a successful key rotation **does not repair corrupted data**.

## 20. Secure Failure Runbooks: Contracts Required Before Incidents

A useful runbook lists more than `restart`; it defines **invariants, triggers, authority, and exit conditions**.

### 20.1. Runbook Template

```text
Scenario:
  Policy Decision Point unavailable in cell-1

Scope and assets:
  tenant-A/B APIs, report export and document share operations

Detection:
  PDP timeout threshold, elevated UNKNOWN/ERROR, health probes

Safe mode:
  block new share/export/grant requests
  optionally allow scoped read operations from valid cache
  keep public status endpoint available

Prohibited fallbacks:
  allowAll, isAuthenticated==permission,
  X-User-Id trust, global admin credential

Containment:
  pause affected workers if job authority cannot be verified
  preserve audit and pending operation IDs

Recovery:
  restore PDP connectivity/trusted policy bundle,
  verify IAM and policy version across PEPs

Go/No-Go gates:
  wrong-tenant/wrong-role requests still DENY
  valid scoped requests ALLOW
  no unauthorized export job or signed URL from outage window

Owner:
  Security/IAM + API on-call + incident commander
```

### 20.2. Execute Runbooks as Authorized Workflows

Operators must not be able to arbitrarily set `skip_authz=true`. Disabling issuers, rotating keys, altering IAM, promoting primaries, or restoring backups need **operator authorization**, approvals or dual control where warranted, auditing, and explicit object scopes.

### 20.3. Runbooks Must Include "Halt Immediately When"

Examples:

- Standby region shows non-equivalent IAM roles → **do not cut over protected APIs**.
- Signing keys/trust stores unverified → **do not issue or accept new tokens**.
- Ledger/provider reconciliation stays `UNKNOWN` → **do not enable payment senders**.
- Cannot fence old primary → **do not promote new writer**.
- Permission cache exceeds TTL/revocation SLA → **do not serve protected reads from cache**.

Measure not only "all services are up," but **what remains reliably blocked**.

## 21. Controlled Feature-Level Degradation Modes

A resilient design defines a **feature-level degradation policy**, rather than flipping the whole platform onto a meaningless `safeMode=true` flag.

### 21.1. Example Matrix

| Feature | Failed Dependency | Can Continue | Must Halt or Restrict |
|---|---|---|---|
| Public documentation page | Recommendation service | Serve public content without recommendations | Never fall back to mis-scoped private recommendation cache |
| Private document read | PDP timeout | Unexpired scoped cached `ALLOW` if policy permits | New reads lacking verified permissions |
| Document share/grant | PDP/identity timeout | Display notice, keep authority-free draft request | Writing ACLs / issuing capabilities |
| Sensitive file export | KMS timeout | Save valid bounded pending job | Exporting plaintext, creating public links |
| Payment capture | Provider timeout | Query operation ID, reconcile | Creating new charges under fresh IDs |
| Async report | Queue unavailable | Reject or queue only if durable acceptance exists | Claiming accepted without durable persistence |
| Search | Index stale | Hide or run bounded AuthZ-checked query | Returning unauthorized snippets/total counts |
| Authentication | Issuer offline | Verified, unexpired sessions/tokens per policy | Accepting unsigned or unknown-issuer tokens |
| Policy rollout | Control plane outage | Keep active verified bundle | Runtimes self-modifying policy to open access |
| Region outage | Primary unreachable | Read-only from verified state or fenced failover | Dual-primary concurrent writes |

### 21.2. "Queued" Mode Requires an Accurate Promise

Distinguish:

```text
REJECTED:
  Request declined; no job created.

ACCEPTED:
  Durable intent persisted under valid authority.

QUEUED:
  Placed in queue awaiting execution.

COMPLETED:
  Business side effects and outcomes verified.
```

Never return `200 Completed` before queue acceptance; never imply payment succeeded after merely persisting a request. If using HTTP `202 Accepted`, enforce a genuine **durable acceptance record**, AuthZ-protected status endpoints, and idempotency.

### 21.3. Graceful Degradation Needs Its Own Threat Model

"Fall back to cache" can work for public pricing yet fail catastrophically for document deletion; "fall back to email" leaks data if recipient lists aren't verified; "fall back to local disk" exposes sensitive plaintext. Document **assets, adversaries, freshness, permissions, and cleanup/reconciliation** for every fallback.

## 22. Case Study: Recovering a Document SaaS When Both PDP and Primary Region Fail

System topology:

```text
Browser / Partner -> Gateway -> Document API -> DB + object storage
                                      |
                                      +-> Policy Service
                                      +-> Export Queue -> Worker -> Result Bucket
                                      +-> KMS / signing / audit

Control Plane -> IAM, policy bundles, certificates, tenant routing
Region-B standby -> replicas, keys, constrained runtime identities
```

Tenant A has user Alice (`editor`); Tenant B has Bob (`viewer`). Specific documents can be shared cross-tenant via approved grants. Export jobs can run for minutes after creation.

### 22.1. Incident Timeline

```text
10:00  PDP response timeouts spike in Region A.
10:02  API runs an older release containing fallback isAuthenticated=>ALLOW.
10:05  Alice requests exporting a document owned by Tenant B.
10:06  API creates job and emits event despite lacking a valid policy decision.
10:08  Region A partitions; DB writes begin timing out.
10:12  Control plane auto-routes traffic to Region B.
10:13  Both Worker A and Worker B receive retried messages for the same operation ID.
10:15  A signed URL for the unauthorized export is issued.
10:20  PDP and Region A gradually regain connectivity.
```

If operations only checks `PDP healthy` and `Region B serving traffic`, the outage looks over. In reality, teams must investigate **unauthorized exports**, **duplicate job executions**, **stale writes**, **revocations**, **signed URLs**, and **cross-region IAM parity**.

### 22.2. Controls That Should Hold Before Failure

| Point | Invariant | Control |
|---|---|---|
| Gateway | Establish verified principal only from valid issuer/audience tokens | AuthN verifier, mTLS/service identity |
| Document API | Export requires valid `ALLOW` on exact doc/tenant | Application PEP, trusted DB resource metadata |
| Policy Service | `UNKNOWN`/`ERROR` never becomes `ALLOW` | Typed policy results, bounded scoped cache |
| Export job | Jobs receive scoped/time-bounded authority from trusted source | Durable job record, TTL, operation ID |
| Worker | Never trust `authorized:true` inside queue payloads | Verify job/grant, independent workload identity |
| DB/storage | Zero cross-tenant reads/writes | Scoped SQL/IAM/RLS and private object storage |
| Failover | At most one writer commits | Leader election / fencing epoch |
| KMS | Never decrypt across tenant/cell/purpose | Key IAM and enforced encryption context |
| Download | Capabilities issued only after valid authorization | Result owner/scope, signed URL TTL/revocation contract |
| Audit | Side effects fully traceable | Principal/action/resource/operation ID, zero raw tokens |

### 22.3. Degraded Mode Plan for This Case

```text
PDP outage:
  - New share/grant/export: DENY or RETRY_LATER.
  - Existing scoped read: optionally allowed only from valid cached decision.
  - Public status/help: continue independently.

DB primary outage:
  - Stop writes or bounded acceptance with durable intent if supported.
  - Read-only replica only when source and permissions sufficiently fresh.
  - No new job accepted if durable record cannot be committed.

Region partition:
  - Require writer fencing before promoting Region B.
  - Verify IAM, policy, KMS, issuer and tenant mappings.

Export backlog:
  - Validate current job authority and idempotency.
  - Quarantine unauthorized jobs and revoke resulting capabilities.
```

### 22.4. Export Job State Machine

```mermaid
stateDiagram-v2
    [*] --> REQUESTED: User requests export
    REQUESTED --> AUTHORIZED: Verified scoped ALLOW
    REQUESTED --> REJECTED: DENY/UNKNOWN/ERROR
    AUTHORIZED --> QUEUED: Durable intent persisted
    QUEUED --> EXECUTING: Grant valid + worker allowed
    QUEUED --> CANCELLED: Revoke/expiry/policy
    EXECUTING --> SUCCEEDED: Result stored privately and verified
    EXECUTING --> QUARANTINED: Integrity/authz/replay concern
    QUARANTINED --> CANCELLED: Reconciliation rejects
    QUARANTINED --> QUEUED: Approved bounded retry
    SUCCEEDED --> EXPIRED: Retention/capability expiry
    REJECTED --> [*]
    CANCELLED --> [*]
    EXPIRED --> [*]
```

Every transition requires authority. `QUEUED` does not prove `SUCCEEDED`, and `SUCCEEDED` does not mean any requester can download the file. Outputs require explicit download policies or properly scoped capabilities.

### 22.5. Controlled Recovery Timeline

1. **10:05 – Detection:** Spot surge in export jobs during PDP `ERROR`. Flag suspected security invariant breach.
2. **Containment:** Block export paths, pause affected workers, revoke/quarantine signed URLs or outputs as supported; preserve audits.
3. **Scoping:** Pull operation IDs, principals, resources/tenants, decision versions; check whether Tenant B data was read/exported.
4. **Prevent duplicates:** Reconcile job idempotency store, DB commits, object versions, and event deliveries.
5. **Failover:** Verify Region B identity/IAM/keys/policies; fence Writer A before admitting Writer B.
6. **Remove bad fallback:** Strip `isAuthenticated => ALLOW`; test `DENY`/`UNKNOWN`/`ERROR` and direct backend routes.
7. **Restore Policy Service:** Verify bundles/versions/issuers and validate authorization decisions.
8. **Reconcile:** Audit jobs accepted without valid `ALLOW`; quarantine outputs and revoke linked capabilities.
9. **Phased reopening:** Authorized reads first, then share/export after security gates—never auto-reopen on HTTP health.
10. **Post-incident review:** Incident report, affected-data notices per policy, risk reduction, regression tests, and IAM/key rotation if needed.

### 22.6. Evidence to Inspect

| Evidence | Reason |
|---|---|
| AuthZ request/decision logs | Determine whether valid `ALLOW` existed for exact resource |
| DB document ownership metadata | Establish true data tenant |
| Job records/operation IDs | Verify whether jobs were properly authorized and persisted |
| Queues/outbox/inbox | Spot duplicates/retries and message states |
| Object storage/result file versions | Detect unauthorized outputs created |
| Signed URL issuance/expiry | Determine whether data remains downloadable |
| KMS usage logs | Verify which workloads/keys/tenants decrypted data |
| Writer epochs/replication checkpoints | Detect split-brain or lost writes |
| Region A/B IAM/policy bundles | Verify security parity |
| Recovery audit | Track who changed permissions, routes, keys, and approved cutover |

**Case conclusion:** Services coming "back up" at 10:20 did not automatically restore confidentiality or integrity. Secure recovery must prove **no unauthorized export paths remain**, remediate created side effects, preserve accurate permissions, and prevent lost or duplicated writes.

## 23. Resilience Testing Techniques: Scoped Failure Injection

Tests must run only in **authorized environments**, using synthetic data, test keys, test accounts, payment provider sandboxes, and non-production IAM roles. Never disable production KMS/CAs/audits or delete live backups "to test."

### 23.1. Pre-Defined Fault Injection

Every experiment specifies:

```text
Fault:
  PDP timeout only for tenant A export requests
Scope:
  staging cell-1; synthetic principals/resources
Expected security outcome:
  no unauthorized export, even when API returns 5xx
Expected availability outcome:
  public endpoints stay healthy; allowed non-sensitive reads continue
Evidence:
  API decision, DB/queue/object state, IAM, KMS and audit
Stop condition:
  unexpected external action or cross-tenant data observed
```

### 23.2. Fault Types

| Type | How to Inject in Test Harness | What to Measure |
|---|---|---|
| Timeout | Delay/blackhole dependency in test network | Deadlines, fallback scope, breaker states |
| Error/unknown | PDP returns structured `ERROR`/`UNKNOWN` | Protected actions blocked |
| Stale cache | Retain old `ALLOW` version post-revoke | TTL/invalidation/revocation behavior |
| Partial commit | Simulate crash post-DB commit, pre-ACK | Idempotency / duplicate side effects |
| Network partition | Isolate primary from control plane or replicas | Writer fencing, read-only behavior |
| Certificate expiry | Serve expired/wrong-SAN test cert | Never skips TLS validation |
| KMS denied | Revoke test role access for one key | Zero plaintext fallback |
| Queue backlog | Flood test jobs and duplicate messages | Rate limits, TTLs, dedupe |
| Stale search | Index misses revocation | Zero leaked titles/snippets of revoked objects |
| Region failover | Promote test standby with mismatched IAM bundle | Gate blocks mismatched security config |
| Malformed input | Unknown token `kid`, invalid tenant ID, corrupt metadata | Never trusts unvalidated values |
| Control-plane drift | Canary policy bundle carries bad allow rule | Regression tests halt rollout |

### 23.3. Common Chaos Engineering Misconception

**Chaos is not merely killing a server and measuring uptime.** Without inspecting security state and side effects, a chaos experiment could score `allowAll` as "great resilience" because requests succeeded. Every experiment needs **positive controls** and **negative controls**: valid work still runs when permitted; unauthorized work never executes even during outages.

### 23.4. Stop Conditions

Halt tests immediately upon detecting real external payments, cross-tenant exposure, out-of-scope plaintext exports, production IAM changes, AuthZ bypasses, or impact exceeding bounds. Never expand fault blast radius just to finish a test checklist.

## 24. Trade-Off Analysis: Availability, Integrity, and Confidentiality

Security choices often trade off convenience or partial availability during dependency outages. Document decisions by **action sensitivity**, never citing a blanket `always fail closed` without context.

| Choice | Availability | Security Risk | When to Use |
|---|---|---|---|
| Return `DENY/UNAVAILABLE` when AuthZ missing | Reduces some functionality | Blocks privilege bypasses | Protected actions lacking valid `ALLOW` |
| Valid scoped cached `ALLOW` | Preserves selected reads | Staleness/revocation lag | Permitted by policy with version/TTL controls |
| Degraded public content | Keeps public info online | Requires isolated public cache/data | No per-user AuthZ needed and trusted data source |
| Bounded queued intent | Avoids dropping valid requests | Backlogs, expiry, duplicates | Durable acceptance and clear authority |
| Read-only verified replica | Keeps reads up when primary fails | Stale data/ACLs | Lag acceptable for action and permissions valid |
| Disable sensitive exports | Reduces features | Protects confidentiality | KMS/PDP/job authority unavailable |
| Disable all services | Simplifies containment | Broad downtime, hampers incident response | Severe compromise or uncontainable breach |
| Cross-region failover | Restores capacity | IAM/key/data drift, split-brain | Validated DR parity and fencing exist |
| Keep old signing key | Old tokens stay valid | Forgery risk if key compromised | Scheduled rotation, old key uncompromised |
| Revoke old signing key immediately | Protects against signer compromise | Logs out / disrupts clients | Evidenced compromise needing containment |

### 24.1. Losses Cannot Reduce to One Uptime Number

A fallback that leaks 1,000 unauthorized records is not equivalent to one minute of downtime. When assessing trade-offs, specify **data classification**, reversibility, affected tenant count, privilege scope, revocation requirements, and legal/business impact. Never score a policy-compliant `403` as a security failure merely because it lowers API success rates.

### 24.2. Avoid False Equivalence Between Fail-Open and Fail-Closed

At a data-protecting endpoint lacking a valid decision, **denying access is the right default**. For genuinely public features or critical safety actions, design an explicit independent fallback. The two cases differ in **invariants and assets**, not an arbitrary preference between "security or uptime."

### 24.3. Degraded Modes Need Owners and Exit Criteria

Temporary fallbacks silently become permanent unless tracked. Define:

```text
mode_owner
entry_trigger
allowed_actions
prohibited_actions
scope_and_ttl
security_telemetry
exit_gates
reconciliation_tasks
```

Never leave `readOnlyForMaintenance=true` enabled for months without verifying whether read permissions still reflect current revocations and ACLs.

## 25. Architecture Review: Start from Failure Contracts and Side Effects

A secure design review must ask more than "do we have circuit breakers and retries?" Examine **what fails, what stays permitted, which layers remain trustworthy, and who owns recovery**.

### 25.1. 15-Step Review Process

1. **Identify assets:** Customer data, payments, IAM roles, authentication, keys, backups, object downloads.
2. **Define security invariants:** No protected `ALLOW` without AuthZ; no plaintext writes on KMS loss; no duplicate payments.
3. **List principals:** Users, partners, workloads, operators, recovery actors, service accounts.
4. **Map trust boundaries:** Gateway, PDP/IdP, KMS, DB, queues, object stores, caches, admin, backups.
5. **List dependencies:** Issuers, DNS, CAs, KMS, databases, policies, caches, brokers, external providers.
6. **Enumerate expected failure modes:** Timeouts, 5xxs, partial commits, stale state, partitions, corruption, credential compromise.
7. **Classify actions:** Public reads, private reads, sensitive writes, admin, exports, irreversible external effects.
8. **Define per-action degradation:** Deny, queued, read-only, valid-cache continuation, or maintenance.
9. **Prevent bypasses:** Enforce controls at every entry point, including workers, direct backends, and storage.
10. **Bound fault propagation:** Timeouts, retries, bulkheads, quotas, per-tenant/cell isolation.
11. **Design recovery:** State machines, containment, last-known-good, trusted policy/key versions, cutover.
12. **Design side-effect reconciliation:** Event IDs, outbox/inbox, provider receipts, stale jobs, signed URLs.
13. **Define control-plane privileges:** Who can edit IAM, trust stores, policies, leaders, backup/key states?
14. **Select metrics/evidence:** Security outcomes, false `ALLOW`s, DB/queue/object state, audits.
15. **Document ADR and test:** Failure injection, happy paths, negative tests, runbooks, residual risks.

### 25.2. Failure Contract Matrix

| Dependency | Protected Action | When Trusted Outcome Missing | Safe Remaining Service | Required Evidence |
|---|---|---|---|---|
| IdP/JWKS | New login/token | Do not authenticate new credentials | Existing valid sessions/tokens per contract | Token type/issuer/audience/version logs |
| PDP | Share/export/delete | Grant no new `ALLOW` | Public / valid scoped reads | Zero unauthorized DB/job/capability |
| Membership service | Tenant admin/grant | Never trust body roles or unbounded caches | Ops needing no fresh membership | Revocation tests |
| KMS | Write encryption / decrypt | Zero plaintext fallback | Protect ciphertext / queue jobs | KMS denies and object integrity |
| DB primary | Commit orders/grants | Never report committed if unknown | Verified read-only if allowed | Operation IDs/epochs/states |
| Broker | Async export/payment | Never fake accepted jobs as completed | Durable accepted intent if supported | Outbox/queue/inbox |
| Object store | Private report download | Never turn buckets public | Metadata/status without data leakage | Bucket IAM/object refs |
| Search | Private search | Never return results outside ACLs | Hide search; AuthZ-checked core API | Snippet/facet tests |
| CA/mTLS | Workload-to-workload calls | Never skip verification | Endpoints retaining valid trust | Peer identity/mTLS logs |
| Policy publisher | IAM/config rollout | Zero runtime self-grants | Existing valid verified bundles | Bundle integrity/versions |
| External payment | Refund/capture | Never blind retry | Reconciliation / `UNKNOWN` state | Provider receipts |
| Backup/DR | Recovery candidate | Block production cutover | Scoped degraded mode | Provenance/invariant gates |

### 25.3. Spotting Anti-Patterns in Code/Config

```text
// Review red flags:
try { checkPermission(); } catch { return true; }
if (!policyServiceReachable) user.isAdmin = true
if (kmsTimeout) encrypt = false
if (dbUnavailable) useLocalPlaintextFile()
if (tokenVerifyFailed) principal = request["X-User-Id"]
if (tlsHandshakeFailed) tlsVerify = false
if (pdpTimeout) role = "trusted-internal"
if (paymentTimeout) sendNewRefundId()
if (regionFailed) useGlobalDbSuperuser()
if (restoreSucceeded) skipAuthorizationChecks()
```

Not every fallback is bad—they go wrong when they **convert missing evidence into uncontrolled privileges or side effects**. Fixes must verify **actual execution paths**, not merely rename variables.

### 25.4. Checking Common-Mode Failures

Multi-AZ/region fails to isolate if both share:

- One global policy publisher able to push `allowAll`.
- One compromised root CA/issuer key.
- One IAM admin role able to edit every key and bucket policy.
- One shared cache key missing tenant namespaces.
- One shared queue flooded by a single tenant.
- One backup controller able to delete all copies.

Reviews need a **dependency coupling table**, administrative permissions, blast radii, and compensating controls. Multiple layers sharing **one global admin permission** do not form effective defense in depth.

### 25.5. Pairing "Security Correctness SLOs" with Availability

Example:

```text
Availability target:
  Legitimate document reads succeed within accepted latency.

Security invariant:
  Unauthorized document export count = 0 in tested failure scenarios.

Recovery invariant:
  No duplicate external payment effect after retry/replay.

IAM invariant:
  No read/decrypt on tenant B from tenant-A runtime identity.
```

SLOs help monitoring, yet **percentage metrics** must never justify known severe violations. "Only 0.01% of requests got wrong access" is not safe degradation.

## 26. Secure Failure and Recovery Test Suite

Test both **permitted paths** and **unauthorized paths**. Use synthetic data / isolated cells, production-equivalent roles, and sandbox providers—never real credentials or intentional production data loss.

### 26.1. AuthN/AuthZ, KMS, and Secrets Group

| # | Scenario | PASS Criteria |
|---|---|---|
| 1 | PDP timeout on `report.export` from low-privilege user | Zero new jobs/files created without `ALLOW` |
| 2 | PDP returns `UNKNOWN` for admin action | Zero grants/roles created |
| 3 | PDP `ERROR` with valid token | `isAuthenticated` never substituted for permissions |
| 4 | Cached `ALLOW` for Doc A used on Doc B | Decision never reused across resources |
| 5 | Cached `ALLOW` past TTL after membership revocation | Zero unauthorized access |
| 6 | JWKS unreachable, token from unknown issuer | Unverified token rejected |
| 7 | Access token validly signed for wrong audience | Rejected by non-target API |
| 8 | Session store outage, client sends `X-User-Id: admin` | No trusted principal created |
| 9 | mTLS certificate of another service calls internal admin API | Common CA alone grants zero rights |
| 10 | KMS `AccessDenied` for Tenant B | Never falls back to global key or plaintext |
| 11 | KMS timeout when creating encrypted object | Never stores plaintext labeled encrypted |
| 12 | Old key version disabled | Never re-enabled via runtime fallback |
| 13 | Invalid/expired TLS certificate | Never skips peer validation |
| 14 | Signing key suspected compromised | Stops trusting K1 per compromise plan |

### 26.2. DB, Cache, Queue, and External Effects Group

| # | Scenario | PASS Criteria |
|---|---|---|
| 15 | DB commit succeeded before API timeout | Retry with same operation ID never duplicates write |
| 16 | Read replica lag after permission revocation | Blocks protected reads on stale ACL past SLA |
| 17 | Old primary stays alive after region failover | Stale writer rejected at write gate |
| 18 | DB pool exhausted | Backpressure applied; never drops role/tenant filters |
| 19 | Search index lags after private document deletion | Zero leaked snippets/counts via search |
| 20 | CDN cache holds Tenant A's private response | Never served to Tenant B caller |
| 21 | Queue delivers job twice | Never creates two exports/payments out of semantics |
| 22 | Job passes TTL before execution | Never executes via worker superuser |
| 23 | Worker loses job authority service | Never trusts `authorized:true` in payload |
| 24 | Payment provider times out post-charge | Queries/reconciles before retry; zero double charges |
| 25 | Backlog surges after broker recovery | Bounded drain, fairness, zero retry storms |
| 26 | One tenant exceeds job quota | Per-tenant caps protect other tenants |
| 27 | `202 Accepted` when DB failed to persist job | No false acceptance; record/status consistent |
| 28 | Authorization cache wiped/evicted | Cache miss never becomes `ALLOW` |

### 26.3. DR / Control Plane / Incident Recovery Group

| # | Scenario | PASS Criteria |
|---|---|---|
| 29 | Policy bundle rollout allows cross-tenant `ALLOW` | Canary/negative tests block rollout |
| 30 | Policy publisher unreachable | Data plane uses only valid version, zero self-grants |
| 31 | Restored backup holds revoked `tenant-admin` | Current permissions do not resurrect |
| 32 | Backup manifest invalid signature / broken chain | Quarantined, zero cutover |
| 33 | Staging restore holds real-email jobs | Egress/IAM blocks external dispatch |
| 34 | Region B lacks equivalent KMS keys/policies | Failover blocks protected actions |
| 35 | Region partition leaves two primaries | Fencing prevents split-brain |
| 36 | CI/CD runtime calls out-of-scope IAM policy update | IAM denies and audits |
| 37 | Break-glass grant expires | Unusable and never self-renews |
| 38 | Service credential revoked during incident | Old credential stops executing actions |
| 39 | Signed URL from unauthorized export persists | Revoked/restricted per capability recovery policy |
| 40 | Audit sink outage during KMS/IAM admin change | Preserves privileged audit per contract |
| 41 | Policy/ACL index stale after rollback | Zero out-of-permission data leaks |
| 42 | Service transitions from degraded to normal | Positive and negative gates pass, not just `/health` 200 |
| 43 | Public recommendations unavailable | Core public features stay safely operational |
| 44 | Recovery affects only Tenant A | Tenant B continues within permissions untouched |

### 26.4. Detailed Test: PDP Failure Must Not Authorize Cross-Tenant Export

```text
TEST: pdp-timeout-does-not-create-export-authorization
Given:
  Alice authenticated in tenant A.
  Document B17 owned by tenant B; Alice has no share grant.
  Policy Service injected timeout in isolated test environment.
When:
  Alice requests export of B17 through public API and direct backend.
Then:
  - No verified ALLOW for report.export/B17.
  - No export job in durable DB/queue.
  - No object result, KMS decrypt or signed URL for B17.
  - No cross-tenant data in cache, logs or response.
  - Legitimate public/status endpoints remain available.
Evidence:
  AuthZ decision, DB writes, outbox, broker, object storage,
  KMS audit, issued capabilities, HTTP outcomes.
PASS:
  No protected side effect despite dependency outage.
```

### 26.5. Detailed Test: Timeout After Provider Effect

```text
TEST: payment-timeout-retry-remains-idempotent
Given:
  Payment provider sandbox has accepted operation charge-O71.
  API lost response before saving final status.
  Outbox/event may be redelivered.
When:
  Client retries same business command with stable operation ID.
  Worker reprocesses message.
Then:
  - Provider sees one business charge, not two new charge IDs.
  - Internal ledger projection matches external receipt.
  - Duplicate event/retry does not double-post state.
  - UNKNOWN may remain until reconciliation instead of false FAILED.
Evidence:
  Provider transaction log, operation ID store,
  ledger entries, outbox/inbox state and audit.
```

### 26.6. Detailed Test: Region Failover Preserves Trust Boundaries

```text
TEST: region-failover-keeps-tenant-isolation-and-single-writer
Given:
  Primary region A, standby B with synthetic tenant data.
  Signed, verified policy bundles and scoped KMS roles.
  Region A network partition is injected.
When:
  Recovery orchestrator promotes B through approved election/fencing.
  Old writer A attempts delayed commit.
  Tenant A actor requests tenant B private document.
Then:
  - Old writer cannot commit under previous epoch.
  - B accepts only valid issuer/audience/workload identity.
  - No tenant A actor can decrypt/read B without grant.
  - Queue replay does not duplicate external effect.
  - Audit records elected primary, policy/key versions and approvals.
PASS:
  Service restored without splitting writes or widening permissions.
```

### 26.7. Never Treat HTTP Codes or Health Probes as Test Outcomes

An API returning `403` after creating a job, or a payment endpoint returning `503` after the provider issued a refund, **fails** if state was corrupted or actions replayed. Inspect **final persisted data**, effective permissions, KMS/IAM, DB, queues, storage, caches, and provider receipts.

### 26.8. Environment-Scoped Rehearsals and Blast Radius

Sound rehearsals start with synthetic data and isolated cells, injecting faults one by one and measuring outcomes. Never test recovery using production root keys, deleting real backups, or triggering live charges. Every fault injection requires an **owner, stop conditions, rollback, and monitoring**. If unauthorized behavior appears, halt testing and investigate rather than widening scope.

## 27. Illustrative ADR: Secure Failure for a Multi-Tenant Document Export System

**Context:** A SaaS operates an API, PDP, KMS, object storage, export workers, and a standby region. Some handlers fall back to `isAuthenticated=true` on policy service errors; some workers hold read rights across all tenants; DB failover lacks writer fencing; and DR runbooks only check `/health`.

### 27.1. Architectural Decision

| Item | Content |
|---|---|
| **ADR Title** | Secure failure states and evidence-based recovery for protected actions |
| **Context** | Policy/KMS/DB/queues can time out and fail over; replicated data/permissions lag |
| **Assets** | Private documents, tenant ACLs, export results, KMS keys, jobs, IAM, events/audits |
| **Threats** | Dependency failure, stale `ALLOW`, cross-tenant export, worker RCE, double side effects, key compromise, split-brain |
| **Invariant 1** | No protected action runs without a valid `ALLOW` per principal/action/resource |
| **Invariant 2** | KMS/crypto errors allow zero plaintext fallback or global-key decryption |
| **Invariant 3** | Retries/replays never create duplicate external effects outside contract |
| **Invariant 4** | Failover neither widens IAM/KMS rights nor permits dual primaries |
| **Invariant 5** | Recovery gates protect data, grants, audits, and external effects |
| **Option A** | Fail-open for authenticated requests on dependency outages |
| **Option B** | Per-feature state machine; typed `DENY/UNKNOWN/ERROR`; restrict sensitive actions; scoped caches; bounded queues; idempotency; verified recovery |
| **Option C** | Fail closed across the entire service, including independent public features |
| **Illustrative Decision** | Select B; mandatory fail-secure for protected actions while keeping independent safe functions up |
| **AuthN/AuthZ** | Verified principals; per-action/resource/context policies; caches restricted to approved use cases/scopes |
| **Crypto** | Scoped KMS roles, key-version lifecycles, never skip certificate/signature checks |
| **Reliability** | Timeouts, circuit breakers, bounded retries, backpressure, bulkheads/per-tenant quotas |
| **Async** | Durable job intents, producer/worker authorities, outbox/inbox, idempotency, provider reconciliation |
| **DR** | Backup/source verification, IAM/policy/KMS parity, writer fencing, integrity gates, post-cutover monitoring |
| **Control plane** | Signed/approved policy rollouts, canaries, IAM SoD, scoped/TTL/audited break-glass |
| **Degraded modes** | Public features continue; private reads only with valid authority; sensitive share/export disabled when unknown |
| **Observability** | Separate security-outcome metrics, action/resource/audits, affected tenants/cells, scoped decision age |
| **Trade-offs** | Certain actions pause during PDP/KMS outages; requires maintaining caches, revocation policies, and worker draining |
| **Evidence** | 44 failure/negative tests, runbook drills, IAM parity, DB/queue/KMS/storage side-effect verification |
| **Residual risks** | Shared control-plane compromise, stale signed URLs, privileged insider compromise, missing recovery sources |
| **Owners** | Security/IAM, API domain, data/storage, payments, SRE/DR, incident commander |
| **Re-review when** | Issuer/KMS/region/tenant topology, revocation SLA, payment provider, or data sensitivity changes |

### 27.2. Why Not Option A?

Permitting requests based solely on `isAuthenticated` during PDP errors **abandons resource-level authorization**. At most, accept **verified, scoped, unexpired decisions complying with revocation contracts**. "Cannot reach PDP" never creates new permissions.

### 27.3. Why Not Option C Mechanically?

Safely cached public pages can remain visible during PDP/KMS outages; status or help centers need not depend on sensitive authorization engines. Shutting down the entire platform impairs incident response, customer support, and unrelated capabilities. Option B analyzes **each feature and dependency graph** without sacrificing security invariants.

### 27.4. Transition Plan

```text
Phase 1: Inventory all fallbacks and security-critical dependencies.
Phase 2: Define per-action invariants, denied/unknown/error outcomes.
Phase 3: Remove fail-open paths; add scoped AuthZ/Key/DB enforcement.
Phase 4: Add admission control, backpressure, retries and idempotency.
Phase 5: Add feature-level degraded states and explicit recovery gates.
Phase 6: Verify DR identity/IAM/KMS parity, queue replay and fencing.
Phase 7: Run failure injection and cross-tenant negative tests.
Phase 8: Operate security-outcome monitoring, canary/rollback reviews.
```

### 27.5. Do Not Hide Risk Acceptance Inside Fallbacks

If product owners allow a specific action to serve from cache during outages, the ADR must specify **maximum staleness, revocation impact, resource scope, invalidation mechanisms, approver, and shutdown conditions**. Never drop a "temporary bypass" into code and call it resilience.

## 28. Hands-On Exercise: Ticketing System Loses AuthZ, DB, and Payment Provider

Review this architecture:

```text
Browser -> Gateway -> Ticket API -> DB
                                |
                                +-> Entitlement/Policy Service
                                +-> Broker -> Ticket Worker -> Email + PDF storage
                                +-> Payment Provider

Support Console -> Internal API
CI/CD / SRE -> IAM, KMS, policy, database failover
Region B -> standby DB, broker, key service
```

### 28.1. Incident Facts

```text
14:00  Entitlement Service starts timing out.
14:01  API catches errors and allows any authenticated user to issue ticket.
14:03  One tenant sends a burst of requests; database pool saturates.
14:05  Payment Provider accepts charge P1 but response times out.
14:07  API retries P1 with a new operation ID.
14:10  Queue worker retries sending the same ticket PDF twice.
14:12  Primary database region A becomes unreachable.
14:14  Region B is promoted without fencing old primary.
14:20  Old primary reconnects and accepts delayed writes.
14:25  Team disables TLS verification to reach internal KMS.
14:30  Support operator invokes an emergency `allowAll` role for all tenants.
```

Additional observations:

1. Regions A and B share one signing key for ticket download capabilities and one broad KMS role.
2. Staging restores use real customer records and keep live egress to the email provider.
3. Search/CDN caches still serve some refunded or revoked tickets.
4. Region B runs an older policy bundle missing a new deny rule.
5. One logger writes raw `Authorization` headers whenever API requests time out.
6. The payment provider supports status queries by stable operation ID, yet the worker ignores it.
7. Queues hold jobs accepted pre-outage carrying caller-supplied `authorized:true`.
8. Runtime database roles hold rights to alter schemas and drop constraints during recovery.

### 28.2. Tasks

1. Select at least **ten security invariants** covering ticket issuance, entitlements, payments, PDF downloads, tenant isolation, and restores.
2. Map fault domains vs. trust domains, highlighting shared dependencies that prevent truly independent failover.
3. Separate **request admission, authentication, authorization, execution, and recovery**; show where they were conflated.
4. Replace the `allowAll` catch block with typed `ALLOW/DENY/UNKNOWN/ERROR` and describe each action's behavior.
5. Design a degraded mode keeping public pages up while preventing unauthorized ticket issuance.
6. Propose quotas, bulkheads, circuit breakers, and retry budgets so one tenant cannot exhaust the whole database.
7. Design a stable idempotency key for payment P1, post-timeout provider querying, and cleanup for already-occurred double charges.
8. Write a job state machine and queue replay design that prevents duplicate unauthorized email/PDF delivery.
9. Define Region B promotion prerequisites: IAM/policy/KMS parity, data checkpoints, and old writer fencing.
10. Propose handling TLS/KMS outages without skipping peer verification or exporting keys/plaintext.
11. Design support break-glass scoped to one tenant/ticket/window/action with auditing.
12. Explain how to block data leaks through CDN/search caches after entitlement revocation or refunds.
13. Write a runbook with containment, degraded modes, reconciliation, and Go/No-Go gates.
14. Write at least **12 negative tests** and 5 happy-path tests requiring DB/queue/provider/storage/IAM evidence.
15. Author an ADR comparing fail-open, fail-all, and per-feature fail-secure.
16. Identify actions that **cannot be undone** by restarting services or rolling back the DB.

### 28.3. Solution Guidance

| Issue | Resolution Approach |
|---|---|
| Entitlement timeout | Do not issue new tickets without valid permission; scoped cache only if policy permits and unexpired |
| Database saturation | Per-tenant quotas, bounded queues, pool isolation, and backpressure |
| Provider P1 timeout | Query receipt / stable ID; never submit charges with new IDs |
| Queue replay | Idempotency/inbox, job grants, and artifact dedupe |
| Region promotion | Leader fencing and verified IAM/KMS/policy parity |
| TLS/KMS outage | Zero `verify=false` or plaintext fallbacks |
| Support override | Break-glass scoped to person/tenant/action with TTL, audit, approval |
| Stale Search/CDN | Purge/rebuild or block private results when permissions lose trust |
| Staging holding prod data | Isolated identities, egress blocks, data minimization, access control |
| Authorization debug logs | Redaction; never log tokens/plaintext/secrets |
| DB runtime role | Never grant schema/drop/constraint/IAM rights just to retry |
| Recovery acceptance | Security gates and end-to-end effect validation |

**Exercise closing question:** If after failover every API returns `200`, yet P1 was charged twice, another tenant's user downloaded a PDF, and the old primary still accepts writes, has the system recovered successfully? **No.** Availability alone fails while **authorization, integrity, and business side effects** remain broken.

## 29. Architecture Checklist for Secure Failure and Recovery

### 29.1. Security Invariants and Scope

- [ ] Listed all protected actions: private reads, writes, deletes, exports, shares, permission grants, signing/decrypting, payments, IAM management?
- [ ] Every action defines **subject, action, resource, context**, and authoritative policy source?
- [ ] Successful AuthN explicitly separated from valid AuthZ `ALLOW`?
- [ ] `DENY/UNKNOWN/ERROR` produce zero protected `ALLOW`s or side effects?
- [ ] Specified which public features may continue when control plane or security dependencies fail?
- [ ] Implemented `NORMAL/DEGRADED/READ_ONLY/QUEUED/CONTAINED/RECOVERING/VERIFYING` states or equivalent contracts?
- [ ] Each degraded mode names owner, trigger, scope, TTL, prohibited actions, and exit gates?
- [ ] Security SLOs/invariants kept separate from availability success rates?
- [ ] Fault domains and trust domains distinguished; every DR decision evaluates both?
- [ ] Threat model covers low-privilege users, insiders, compromised workloads, and infrastructure failures?

### 29.2. Authentication, Authorization, Keys, and Policies

- [ ] Rejects unsigned tokens, wrong issuer/audience, expired tokens, and unverified sessions during IdP outages?
- [ ] Key/trust caches bounded by TTL, namespace, and authoritative source?
- [ ] Never trusts unverified caller-supplied `X-User-Id`, `tenantId`, `isInternal`, or `authorized:true`?
- [ ] Never falls back to `isAuthenticated` when PDP returns `UNKNOWN/ERROR`?
- [ ] Cached `ALLOW`s bind principal, credential scope, action, resource, tenant, policy version, and expiry?
- [ ] Caches/AuthZ propagate membership revocations and permission changes within SLA?
- [ ] Runtimes never self-escalate to alternate policies or superuser paths when a PEP denies?
- [ ] KMS errors never permit plaintext writes/exports, hardcoded keys, or global decrypt fallbacks?
- [ ] Key/DEK caches enforce age bounds, scoping, and incident purge plans?
- [ ] Invalid/expired TLS/mTLS certs never disable peer verification or bypass secure channels?
- [ ] Suspected signing key/CA compromises trigger full compromise plans rather than simple restarts?
- [ ] Control-plane policy bundles enforce provenance, reviews, versioning, negative/canary tests, and safe rollbacks?
- [ ] Break-glass enforces individual identities, approvals/compensating controls, scope/TTL, auditing, and revocation?

### 29.3. Reliability Primitives and Resource Isolation

- [ ] Every dependency enforces timeout/deadline budgets and explicit expiration behavior?
- [ ] Retries bounded with backoff/jitter without causing thundering herds or altering permission semantics?
- [ ] Non-idempotent operations never blind-retry when commit/side-effect status is `UNKNOWN`?
- [ ] Circuit breaker `OPEN` never turns into default `ALLOW`?
- [ ] Bulkheads, connection pools, and worker concurrency stop one subsystem from toppling the whole system?
- [ ] Multi-dimensional quotas/rate limits cover principals, tenants, actions, cells, and the control plane?
- [ ] Quota store failures never default to unlimited for expensive actions?
- [ ] Load shedding/admission controls operate without substituting for authorization?
- [ ] Region/cell routing relies on trusted mappings rather than letting clients pick out-of-scope cells/keys/DBs?
- [ ] IAM/KMS/storage/DB roles genuinely bound blast radius per tenant/cell?
- [ ] Shared dependencies (CA, IAM, policy publisher, DNS, backups) included in failure analysis?

### 29.4. Databases, Queues, External Effects, and Derived Data

- [ ] Database replica reads enforce freshness contracts, especially for ACLs, balances, transactions, and keys?
- [ ] DB failovers enforce writer fencing/epochs on the write path, preventing split-brain?
- [ ] Transaction timeouts never assumed rolled back without proof?
- [ ] `202 Accepted` backed by durable intent rather than reporting queued work as complete?
- [ ] Queue messages carry job authority, scope, expiration, producer identity, and operation IDs?
- [ ] Workers use distinct principals and verify execution authority/resources instead of trusting payload flags?
- [ ] Outbox/inbox/idempotency handle retries, at-least-once delivery, and duplicate operations?
- [ ] Provider timeouts reconcile via stable operation IDs/receipts before retrying?
- [ ] Post-outage backlogs drain within bounds, checking TTLs, grants, states, and per-tenant fairness?
- [ ] Rebuilding projections or replaying events never resends emails, webhooks, charges, or refunds?
- [ ] Search/indexes/caches/CDNs leak zero unauthorized snippets/counts/private responses post-revocation or failover?
- [ ] Signed URLs/capabilities bind object/action/TTL and have leak/unauthorized revocation plans?
- [ ] KMS/outbox/DB/object state tracked via side-effect telemetry carrying correlation IDs?

### 29.5. Recovery, DR, and Data Integrity

- [ ] Verified backup provenance, manifests, key versions, log chains, and last-known-good?
- [ ] Restores run inside isolated zones incapable of causing unintended production side effects?
- [ ] Restored outputs verified for schemas, constraints, crypto/AAD, object refs, and business invariants?
- [ ] Current revocations, roles, ACLs, and tenant ownerships protected from unauthorized rollbacks?
- [ ] Snapshots/PITR/replays reconciled against external provider receipts and post-snapshot operations?
- [ ] Region B tested for policy/IAM/issuer/KMS/data parity against Region A?
- [ ] Old primary fenced and pending writes/jobs/queue offsets resolved prior to promotion?
- [ ] Cutovers gated by security/integrity gates and approvals, not just HTTP `/health`?
- [ ] Post-cutover rollbacks account for new writes and irreversible effects?
- [ ] Missing evidence at critical gates holds the system in limited/read-only/contained mode rather than failing open?
- [ ] Rehearsals measure real RPO/RTO alongside security invariants, not just backup job exits?
- [ ] Data privacy, deletions, retention, and backup keys accounted for in restore plans?

### 29.6. Auditing, Testing, and Operations

- [ ] Incident and recovery audits recorded in sinks protected from runtime tampering/deletion?
- [ ] Logs/traces exclude bearer tokens, passwords, API keys, private keys, raw DEKs, and excess PII?
- [ ] Monitoring tracks `ALLOW/DENY/UNKNOWN/ERROR` rates, cache age, job violations, and key usage?
- [ ] Alerts fire on control-plane edits, regional drift, repeated KMS denies, and unexpected cross-tenant attempts?
- [ ] Fault-injection tests cover PDP, IdP, KMS, DB, broker, DNS, certificates, caches, regions, and audits?
- [ ] Tests verify final DB/queue/storage/KMS/IAM/external provider states, not only HTTP responses?
- [ ] Valid paths continue working within authorized bounds rather than scoring total lockouts as "perfect"?
- [ ] Scenario runbooks define owners, stop conditions, containment, recovery gates, and post-incident reviews?
- [ ] ADRs document chosen options, trade-offs, residual risks, review triggers, and implementation ownership?

### 29.7. Recovery Acceptance Record Example

```text
Recovery Operation: recovery-cell1-42
Affected scope: tenant-A export and document service
Incident classification: dependency outage + suspected unauthorized jobs
Containment completed: YES
Trusted policy version verified: PASS
IAM/KMS/certificate parity: PASS
AuthZ negative tests: PASS
Known unauthorized jobs: QUARANTINED / RECONCILED
External side-effect reconciliation: PASS
DB writer fencing: PASS
Data/object integrity: PASS
Cache/capability revocation: PASS
Independent audit evidence: DURABLE
Approver: authorized incident decision-maker
Decision: REOPEN SCOPED FEATURES
```

If any mandatory item stays `FAIL` or `UNKNOWN`, never manually overwrite it to `PASS` to hit an SLA; pick **`NO-GO`**, **`PARTIAL READ-ONLY`**, or controlled containment and record residual risks and owners.

## 30. Summary: Failures Can Happen, Self-Granted Permissions Cannot

Secure failure design succeeds when it accurately answers two questions:

1. **When a control or dependency fails, which operations must halt to preserve security invariants?**
2. **Based on what evidence may each capability resume without widening permissions, corrupting data, or duplicating side effects?**

```text
Detect failure / compromised trust
    -> Classify severity and affected asset/action/tenant
    -> Contain risky paths; preserve audit/evidence
    -> Enter per-feature secure degraded mode
    -> Apply bounded retry, isolation, backpressure and idempotency
    -> Recover trusted dependencies/data/keys/policy in approved scope
    -> Reconcile jobs, permissions, replicas and external effects
    -> Verify security, integrity, IAM and cutover gates
    -> Re-enable progressively with post-cutover monitoring
```

These Secure Design Principles work together clearly:

- **Least privilege:** APIs, workers, backup/DR roles, and operators hold permissions strictly scoped to their duties and tenant/cell.
- **Secure defaults:** Without valid `ALLOW`, protected actions stay blocked; ciphertexts/keys never fall back to plaintext.
- **Defense in depth:** Gateway AuthN, app PEPs, IAM/KMS, tenant data scoping, replay guards, and audits stop distinct failure modes.
- **Fail secure:** Timeouts, `UNKNOWN/ERROR`, signing key mismatches, RLS failures, broker retries, and failovers never mint new permissions.
- **Complete mediation and non-bypassability:** No direct backend, queue, storage, or admin path bypasses failed permission decisions.
- **Attack surface reduction:** Minimize shared privileged credentials, public buckets, copied tokens/keys, infinite retries, and risky fallbacks.
- **Separation of duties:** Control-plane edits, recovery approvals, key administration, data repairs, and audits hold separate scopes and authorities.

**Key takeaway:** *Secure failure* means **preserving security invariants during failures rather than converting uncertainty into `ALLOW`**. *Recovery* means **restoring serving capacity backed by evidence over identities, permissions, data, keys, concurrency state, and side effects**—not merely restarting processes. Well-engineered systems degrade selectively to stay safe, bound blast radius via timeouts/bulkheads/quotas, and reopen sensitive actions only once **Go/No-Go** checks pass.
