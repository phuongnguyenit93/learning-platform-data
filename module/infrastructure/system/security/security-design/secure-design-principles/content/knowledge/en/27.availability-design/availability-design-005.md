# Circuit Breakers and Secure Fallbacks

## 1. When Keeping the System Up Breaks Security Controls

A learning platform has a workflow where instructors export grade sheets: `Export API` authenticates the session, calls the authorization service (PDP), queries grades from `Grades API`, creates a job, and returns the result. Normally, the PDP responds quickly, and only assigned instructors can export grades for their courses.

When the PDP begins overloading, authorization requests hang until timeout. The operations team adds a mechanism so "the system does not suffer a cascading outage":

```ts
// ANTI-PATTERN — never use for sensitive actions.
try {
  return await authorizationService.canExport(actor, courseId);
} catch {
  return true; // "If PDP fails, temporarily allow through".
}
```

Next, the team adds a **circuit breaker** to stop calling the PDP for 30 seconds whenever error rates spike. The breaker eases pressure on the dependency, yet combined with `return true`, **every export request during those 30 seconds gets authorized**. School A can download School B's grade sheets even though traffic still uses HTTPS and callers are logged in.

This distinction is vital:

- A **circuit breaker** governs *how a system interacts with a degraded dependency*, curbing timeouts, overload, and cascading errors.
- A **secure fallback** governs *which business behaviors remain permissible when a dependency fails* without breaking security invariants.

**A breaker never makes security decisions on its own.** It only cuts off or throttles a call path. If the fallback behavior is wrong, the breaker simply makes that flaw trigger faster and more systematically.

This lesson belongs to the **Availability design** chapter, module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`. It applies **least privilege, secure defaults, defense in depth, and fail secure** when drawing trust boundaries, shrinking attack surface, and reviewing architectural decisions prior to implementation. The goal is preserving truly safe capabilities during degradation **without trading away foundational controls just to keep every endpoint returning 200**.

### Learning Outcomes

After this lesson, you will be able to:

1. Describe the **CLOSED -> OPEN -> HALF_OPEN** state machine, trip thresholds, recovery probing, and breaker design limits.
2. Distinguish **timeouts, retries, circuit breakers, bulkheads, rate limiting, load shedding, failover, and graceful degradation**.
3. Design a **dependency failure -> safe action** matrix, separating `DENY`, `UNAVAILABLE`, and `TIMEOUT` from `ALLOW`.
4. Explain why fallbacks for **authentication, authorization, policy, KMS, secrets, audit, and multi-tenant data** differ from fallbacks for thumbnails, recommendations, or analytics.
5. Handle stale caches, idempotency, async jobs, distributed circuit state, and permission changes over time.
6. Build a TypeScript API, fault-injection matrix, observability signals, and ADR for a security-verified circuit breaker.

## 2. Availability Objectives Must Carry Security Boundaries

**Availability** is a service's ability to provide functions when needed within published targets. Yet functions delivered **without authorization or with wrong data** must not count as "successfully available."

Distinguish two classes of objectives:

| Objective | Example | When dependency degrades |
| --- | --- | --- |
| **Service SLO** | Course-viewing API keeps p95 latency below chosen threshold | May serve verified cached public data |
| **Security/integrity invariant** | Never disclose another tenant's grades | Never skip permission checks |
| **Security availability** | PDP and workload identity can serve accurate decisions | Increase redundancy / distribute trusted policies |
| **Data correctness** | Every export reflects approved grade state | Never export unchecked scope/state |
| **Operational observability** | Detect open breakers and triggered fallbacks | Emit diagnostic signals without leaking secrets |

### Example Objective Statements

A weak statement:

> "The grade export system must always stay operational."

A testable statement:

> "When the PDP is unavailable, `grades.export` must not execute without a valid permission decision; the API returns a classified error or defers per contract without issuing jobs, URLs, or reports. Public course catalog pages may still be served from scope- and freshness-verified caches."

The second objective **still optimizes availability**, yet prioritizes *safe service* over *blind execution*.

## 3. Failure Modeling: Dependencies Have More Than Two States (Up/Down)

A dependency can:

- Fail to connect (DNS failure, TCP reset, no endpoint).
- Slow down past deadlines.
- Return `5xx` or `429`.
- Return valid `4xx` due to bad input or missing permissions.
- Return `200` with malformed schemas or missing fields.
- Return stale data from a cache or replica.
- Return an intentional `DENY` decision.
- Fail partially by shard, region, tenant, or method.
- Commit a side effect yet lose the response, leaving caller outcome unknown.
- Respond from an impostor server because TLS verification was disabled.

**Do not collapse everything into `catch { fallback() }`.** Handle each category distinctly—especially policy-decision failures and errors that may already have committed side effects.

| Result | Category | Response direction |
| --- | --- | --- |
| PDP returns verified `ALLOW` | Valid permission decision | Proceed within scope/context |
| PDP returns `DENY` | Business/security decision | Block; do not count as "PDP broken" |
| PDP timeout | Availability failure | Breaker may record; sensitive actions never fail-open |
| PDP returns `500` | Dependency failure | Reject/defer sensitive operations |
| API returns `404` for missing resource | Client/domain outcome | Do not treat as server failure |
| Grades API returns data missing tenant field | Data-integrity failure | Reject/quarantine; never consume as valid response |
| Invalid client certificate | Authentication/transport failure | Never fall back to HTTP or skip verification |

## 4. What Is a Circuit Breaker?

Inspired by electrical circuit breakers, a software circuit breaker monitors calls to a dependency; when errors cross a threshold, instead of flooding both systems until resources collapse, the breaker **fails fast** on new calls for a window and **probes cautiously** before restoring traffic.

Three common states:

1. **CLOSED:** forwards calls to the dependency while tracking configured outcomes; trips to `OPEN` when thresholds breach.
2. **OPEN:** fast-fails calls through the breaker, typically returning a distinct error such as `DEPENDENCY_UNAVAILABLE`; never synthesizes `ALLOW`.
3. **HALF_OPEN:** after the open wait expires, allows a small number of **probe** calls to test recovery; enough successes return to `CLOSED`, while failure returns to `OPEN`.

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: failure threshold / slow-call rule
    OPEN --> HALF_OPEN: open wait elapsed
    HALF_OPEN --> CLOSED: required probes succeed
    HALF_OPEN --> OPEN: probe fails / too slow
    CLOSED --> CLOSED: healthy requests
    OPEN --> OPEN: fast rejection until probe window
```

### Separate Two Distinct Decisions

- **Breaker decision:** should we call the dependency right now?
- **Authorization decision:** is the actor allowed to perform this action on this resource?

An `OPEN` breaker is **neither** `ALLOW` **nor** a business-policy `DENY`. It signals that the dependency path **cannot currently be trusted to serve a live decision**.

## 5. When Is a Circuit Breaker Actually Helpful?

Breakers shine on **remote dependencies** that can stall or fail where retries waste resources:

- HTTP/gRPC calls to profile, inventory, or recommendation services.
- Networked PDPs prone to latency spikes or degradation.
- Object storage APIs or metadata catalogs.
- Search and report-computation services.
- Certain broker or external service integrations.

A breaker does NOT replace:

- **Timeouts:** wait cap on a single call.
- **Concurrency limits / bulkheads:** caps on simultaneous calls.
- **Retry policies:** budgeted retries for transient faults.
- **Queues/backpressure:** producer/consumer pacing.
- **Health checks** and verified failover.
- **Authentication/authorization** or DB constraints.

Not every DB call should wrap a stateless HTTP-style breaker. Account for **transaction semantics, connection pools, request routing, committed-but-lost-response hazards**, and driver internals.

## 6. Tuning Circuit Breaker Thresholds as Operational Decisions

Typical breaker parameters:

| Parameter | Meaning | Risk if poorly tuned |
| --- | --- | --- |
| Sliding window | Request count or time interval for error tracking | Too small trips on minor random noise |
| Minimum calls | Floor before evaluating error rate | Trips `OPEN` on tiny sample sizes |
| Failure-rate threshold | Fraction of failures triggering trip | Counting `DENY` as a dependency failure |
| Slow-call threshold | Calls completing too slowly even with `200` | Misses brownout/slow-degrading dependencies |
| Open wait duration | Cooldown before probing recovery | Too short flaps; too long stretches outages |
| Half-open permitted calls | Concurrent probe cap | All replicas probe together, causing bursts |
| Success criteria | Conditions to `CLOSE` | `200` with corrupt data marks dependency healthy |
| Failure predicate | Which faults count toward trip | `403`/validation errors counted as outages |

**There is no universal constant** like "5 consecutive errors." Tune to traffic volume, dependency latency, operation sensitivity, recovery behavior, and system SLOs.

### Mental Formula, Not a Fixed SLO

If a valid window observes 100 calls where 65 time out or fail transport against a 50% threshold, the breaker may trip `OPEN` **provided** minimum-calls and policy rules match. Never count 65 legitimate `403`s from unauthorized callers as 65 PDP "failures."

## 7. Classifying Errors Before Counting Toward the Breaker

A failure predicate must capture domain semantics:

```text
Dependency transport timeout     -> typically failure.
Connection refused/DNS failure  -> typically failure.
HTTP 500/502/503/504            -> typically failure per policy.
HTTP 429                       -> classify per rate-limit contract.
HTTP 400/422                   -> typically input/client error.
HTTP 401/403                   -> typically authn/authz outcome, NOT ALLOW.
Business DENY                  -> not a dependency failure.
Data schema/integrity invalid   -> do not consume data; dedicated fault + alert.
```

An HTTP `200` containing `{"authorized": true}` is **not automatically valid** unless provenance, schema, audience, and policy match. Conversely, `403` is expected when a caller lacks access and should not trip the breaker during ID-guessing attacks.

### Scoping Counters

If one service handles multiple endpoints or tenants, a single shared breaker can let public-search errors block `grades.publish`, or one tenant's bad calls knock out the whole platform. Partition breakers by **dependency and operation/route class** where helpful, avoiding thousands of high-cardinality breakers keyed by random users or resources.

## 8. Timeouts and Deadlines Are Foundations, Not Add-Ons

A call lacking a timeout can pin worker threads or sockets before the breaker ever collects enough samples to trip. Design an **end-to-end time budget** across hops:

```text
Client request budget: 2,000 ms (illustrative example)
Gateway overhead:        100 ms
Authn/PDP budget:        250 ms
Business service:      1,100 ms
Serialization/output:   150 ms
Contingency:            400 ms
```

Numbers are illustrative, **not recommended defaults**. Measure live latency and derive SLOs empirically. Downstream hop deadlines must fit inside the remaining overall budget rather than summing per-hop maximums.

### Three Essentials to Preserve

1. **Bounded wait:** every network call carries a timeout/deadline.
2. **Cancellation:** abort unnecessary work on expiry where supported; client-side abort **never proves server-side rollback**.
3. **Safe error handling:** timeout expiry never permits bypassing policies, minting tokens, or serving out-of-scope caches.

## 9. Retries Can Trigger a Secondary Overload Wave

Suppose an API calls downstream: the Gateway retries 3 times, an internal SDK retries 3 times, and workers retry 3 times. One user intent multiplies into **many times the planned load**, especially during layered outages.

### Retry Rules

- Retry only appropriate (transient) faults and safe operations.
- Enforce an **end-to-end retry budget** instead of uncapped per-layer retries.
- Apply **exponential backoff** with jitter where suitable to break synchronization.
- Honor server rate limits and `Retry-After` per protocol.
- Never retry past deadline expiry or when the breaker is `OPEN` (except controlled probes).
- Require an **idempotency key / business operation ID** on writes.
- Never retry by downgrading TLS, skipping authz, or switching to a DB admin "shortcut."

### Post-Commit Timeouts Are Especially Dangerous

```text
t1: Client submits grade-bonus command.
t2: Grades DB executes COMMIT.
t3: Response drops; client times out.
t4: Client retries grade-bonus command.
```

If the operation lacks idempotency, retries and breakers **corrupt integrity** even while transport metrics look resilient. Deduplicate via operation IDs or verifiable workflow states.

## 10. Bulkheads and Concurrency Caps Protect Healthy Compartments

Bulkheads partition resources so one slow dependency cannot drain every connection or worker across the platform.

Example:

| Workload | Resource isolation | Goal |
| --- | --- | --- |
| Public course downloads | Dedicated pool, public read cache | Never starve auth workers |
| Batch grading | Separate queue/concurrency cap | Avoid stalling grade-publishing requests |
| Report exports | Dedicated worker concurrency & quotas | Bound long jobs; keep login responsive |
| Authentication/PDP | Reserved capacity per threat model | Stop low-priority features from draining security pools |
| Telemetry/analytics | Prioritized buffers/quotas | Avoid cascades while preserving mandatory audit |

**Dedicated queues alone are not enough:** DB connection pools, thread pools, retry fan-out, and host CPU/memory may still be shared. Inspect physical bottlenecks and place bounds at contention points.

## 11. Load Shedding and Graceful Degradation

When load surpasses safe capacity, **reject excess work early** instead of admitting everything and timing out universally.

### Principles

- Prioritize critical paths and requests likely to finish accurately.
- Return `429`, `503`, or contractual equivalents with controlled retry guidance.
- Never dump rejected requests into background queues lacking capacity and authorization checks.
- Ensure load shedding does not starve lower-tier tenants indefinitely.
- Stop attackers from burning capacity with unauthorized floods; place authn and rate limits early.

### Graceful Degradation Is Not Fail-Open

| Feature | When dependency degrades | Condition to remain safe |
| --- | --- | --- |
| Course recommendations | Temporarily hide widget | Does not affect permissions or core data |
| Public thumbnails | Serve default placeholder image | Fallback contains zero PII |
| Public course catalog | Versioned/TTL public cache | Never leaks private classes or revoked courses |
| Aggregate dashboards | Label stale data per policy | Never used for financial or authorization decisions |
| Edit/publish grades | Reject/defer if permissions/state unverified | Zero unauthorized writes |
| Export/download private transcripts | Refuse access unless PDP/owner verified | Zero cross-tenant snapshots or stale links |

**A secure fallback is intentional, approved, and tested**, not a "user-friendly" `catch` block that strips away safeguards.

## 12. Designing Secure Fallbacks via an Asset Decision Matrix

Avoid writing a global `fallbackOnAnyError()`. Build a **dependency–failure–action matrix**: when a dependency fails, which data may be used, who can see it, and what actions stay allowed?

| Dependency / failure | Appropriate fallback | Approach to avoid |
| --- | --- | --- |
| Public CDN thumbnail fails | Public placeholder | Reading private objects from another tenant |
| Recommendation engine fails | Omit recommendations | Granting enrollments from cached suggestions |
| Public course catalog fails | Valid public cache within acceptable staleness | Exposing private/unpublished courses |
| PDP times out during grade edit | Do not execute; return `503` or defer per contract | Default `ALLOW`; trusting `role` in request body |
| Auth provider fails on login | Reject/display incident; use pre-designed equivalent backup auth if built | Accepting arbitrary passwords/tokens |
| DB read replica fails | Route to verified source meeting consistency needs | Reading another tenant's data from a healthy replica |
| Report download object storage fails | Return error / retry within budget | Generating a public URL or dropping object authz |
| Broker temporarily fails | Outbox + controlled retry if designed | Treating job as completed prior to commit |
| Audit service fails | Durable local outbox if sufficient, or block audit-mandatory actions | Dropping audits on privileged operations |
| KMS/key service fails | Hold/deny key-dependent actions; approved cached keys keep strict scope | Hardcoding keys or downgrading to weak crypto |
| Rate-limit store fails | Risk-tiered behavior and bounded local caps | Disabling all limits on sensitive endpoints |
| Search index fails | Return error or scoped/freshness-labeled read model | Using stale index results for authorization |

### Review Questions for Every Cell

1. Does the fallback **alter authority**?
2. Could it **leak secrets or cross tenant boundaries**?
3. Does stale data skew **business-critical decisions**?
4. Could the fallback trigger **side effects** or duplicate execution?
5. Does it enforce **time, scale, scope, and observability bounds**?
6. When the outage ends, is there **reconciliation** or cache invalidation?

## 13. Secure Defaults: Which Invariants Must Never Degrade on Error?

For most security-sensitive operations, enforce these invariants **even while the breaker is `OPEN`**:

- Caller identity is verified from a trusted authority.
- Peer endpoints satisfy TLS/mTLS validation policy.
- Authorization across **actor–action–resource–context** has valid backing.
- Tenant/ownership/resource records come from authoritative sources.
- Business and DB invariants stay intact.
- Audit/outbox obligations satisfy durability rules.
- Inputs continue passing schema and size validation.
- Freshness and consistency guarantees match stated contracts.

### Decision Flow

```mermaid
flowchart TD
    REQ["Request requiring dependency"] --> PRE["Authn + input & target bounds"]
    PRE --> CB{"Breaker CLOSED/HALF_OPEN?"}
    CB -->|"Allowed to try"| CALL["Call dependency with deadline"]
    CALL --> OK{"Response valid & verified?"}
    OK -->|"Yes"| CHECK["Enforce resource policy/invariants"]
    CHECK --> AUTH{"ALLOW / conditions met?"}
    AUTH -->|"Yes"| EXEC["Execute scoped action"]
    AUTH -->|"No"| DENY["DENY: zero side effects"]
    OK -->|"No/error"| FALL{"Fallback permitted for action?"}
    CB -->|"OPEN"| FALL
    FALL -->|"Controlled public/read-only"| SAFE["Scoped TTL fallback data, labeled"]
    FALL -->|"Sensitive or unproven"| STOP["UNAVAILABLE: do not execute"]
    EXEC --> AUDIT["Audit/outcome per policy"]
```

**No path leads directly from breaker `OPEN` to `ALLOW` on sensitive data.** Fallbacks may deliver reduced non-sensitive service, never silently broadened permissions.

## 14. Authentication: Never "Trust the Client Because the IdP Is Down"

When an Identity Provider (IdP) is unavailable:

- Requests carrying already-valid tokens/sessions may proceed **within scopes and lifetimes the verifier can independently validate**, per policy.
- If sensitive tokens require online introspection/revocation checks, IdP loss may mean **refusing those requests**.
- Never accept unverified new logins or password resets.
- Any backup authentication mechanism must be pre-engineered with equivalent trust anchors, scoping, revocation, and monitoring.

### Broken Fallbacks

```text
IDP_TIMEOUT -> authenticateEveryoneAsGuestWithWriteAccess
IDP_503 -> trust X-User-Id header
TOKEN_VERIFY_FAILED -> decode JWT without signature
MFA_DOWN -> always skip MFA for admin action
```

Self-contained tokens can be verified locally for signature, issuer, audience, and expiry using securely cached public keys if policy permits—yet that **does not prove dynamic permissions remain unrevoked**. JWK caches, key rotations, and revocations carry their own freshness limits; a revoked key must never be trusted indefinitely just because the IdP is down.

## 15. Authorization/PDP: `DENY` Is Different from `UNAVAILABLE`

A PDP may return:

```ts
type AuthorizationDecision =
  | { kind: "ALLOW"; policyVersion: string; validUntil?: string }
  | { kind: "DENY"; reasonCode: string }
  | { kind: "UNAVAILABLE"; retryable: boolean };
```

**`DENY` is a policy outcome.** A healthy PDP returns it fast; breakers must never count it as a dependency outage. **`UNAVAILABLE` means missing trustworthy authorization** and must never be coerced into `ALLOW`.

### PEP Behavior at the Use Case

```text
PDP returns ALLOW:
  proceed only while resource, action, and context still match.

PDP returns DENY:
  reject; execute zero downstream writes.

PDP timeout/UNAVAILABLE:
  create no new permissions, jobs, mutations, or signed URLs.
  return error or defer work per approved contract.
```

### Is "Last Known Good" Safe for a PDP?

There is no universal yes/no. For **sensitive, fast-revoked permissions**, cached `ALLOW` risks surviving past revocation. If an architecture must operate when the central PDP network fails, evaluate:

1. **Signed, versioned, expiring local policy bundles** paired with trusted attribute feeds. That represents **continuing policy evaluation**, unlike blindly replaying stale `ALLOW`s.
2. **Short-lived scoped authorization leases/capabilities** with strict audience/resource binding and approved revocation/TTL semantics.
3. **Read-only/public fallback**, halting actions needing live permission state.

Every approach must declare its **revocation gap** and be tested under revocation/tenant-change events; never assume "local policy" magically prevents stale memberships or resource-state drift.

## 16. Cached `ALLOW`: Bounding Freshness and Derived Grants

Suppose `teacher-A` was allowed to export grades for `course-42`. The PDP returned `ALLOW` at 09:00, assignment was revoked at 09:05, and the PDP went down at 09:10. A naive cache key `allowed:teacher-A=true` could grant access to **every course** and unrelated actions.

### Decision Cache Keys Must Capture All Governing Dimensions

```text
actor / workload identity
action
resource / resource scope
tenant
policy version
relevant context / attribute version
expiry / revocation epoch as needed
```

### Freshness Constraints

- Never reuse a cached `ALLOW` across different actions, resources, or tenants.
- Decision TTL must never outlive grant, lease, or policy expiry per contract.
- Invalidate on assignment, role, resource-state, or policy changes.
- When mandatory revocation feeds are unreachable, fail secure on sensitive actions.
- If stale reads are allowed, **specify eligible data types and max age**; never treat stale permissions like stale thumbnails.

**An unexpired cache TTL does not guarantee a permission was not revoked.** Designs must document revocation bounds and availability–security trade-offs.

## 17. Stale Data: When Is It Acceptable, and When Must It Be Rejected?

Data caching boosts availability, yet stale data alters **meaning**.

| Data type | Can stale fallback apply? | Conditions |
| --- | --- | --- |
| Non-sensitive public content | Usually yes | Appropriate TTL, provenance, and invalidation |
| Public course catalog | Possibly within approved window | Ensure private/removed items cannot leak |
| Public thumbnails | Yes | Never mix tenants or private objects |
| Non-decision aggregate metrics | Possibly if labeled `asOf` | Never conceal staleness |
| Sensitive roles/permissions/assignments | Very restricted, per revocation SLA | Never honor stale `ALLOW` indefinitely |
| Balances / payment decisions | Evaluate specific consistency needs | Never execute side effects on unproven state |
| Draft/published grades | Typically disallow stale for writes | Protect state/version/ownership |
| Private reports | Never replace download authz with cached content | Object-level PEP remains mandatory |

### Stale-While-Revalidate Model

For verified public content:

```text
cache entry:
  resourceId
  classification = PUBLIC
  contentVersion
  cachedAt
  maxStaleAt
  source/tenant scope

If origin is failing and now < maxStaleAt:
  serve properly scoped cache, noting asOf if appropriate.
If expired or classification cannot be proven:
  reject/hide content; never serve private data.
```

A stale "public flag" turns dangerous if an instructor flips a course from public to private. Whenever privacy classifications can tighten, invalidation/TTL bounds must match **the maximum tolerable exposure window after privatization**.

## 18. Secure Fallbacks for Reads vs. Writes

**Reads** can sometimes serve older or partial views; **writes** create effects that are hard or impossible to undo cleanly.

### Read-Only Mode

A service may enter `READ_ONLY_DEGRADED` when the primary DB cannot safely accept writes, provided:

1. Authentication remains enforced.
2. Object-level authorization remains enforced.
3. Read models or replicas satisfy the action's consistency requirements.
4. Clients receive explicit stale or read-only indicators per contract.
5. Writes cannot sneak through secondary code paths.

### Deferred Writes

An API may accept requests as **pending jobs** when grant preconditions are validly proven and queue/job storage satisfies security/integrity rules. It must NEVER:

- Persist a self-asserted `approved=true` flag for workers to trust blindly.
- Claim the operation succeeded when it was only enqueued.
- Skip execution-time permission checks if policy demands revalidation.
- Replay non-idempotent commands without stable operation IDs.

**Not every write belongs in a queue when downstream fails.** Some domain rules require outright rejection whenever live state cannot be confirmed.

## 19. KMS, Secrets, and Certificates: Never "Fall Back" by Dropping Crypto Controls

During KMS or secret-provider outages, teams face pressure to keep traffic flowing. Still:

- **Never hardcode master keys in source/images** to "save" connections.
- Never fall back to plaintext storage when encryption keys are unreachable.
- Never disable TLS hostname/certificate verification when cert rotation breaks.
- Never borrow broader-privilege credentials from another service.
- Never disable mTLS or trust self-asserted identity headers because a mesh/proxy stalled.

### Pre-Designed Valid Options

- Cache issued keys/credentials in memory/secure store with explicit **TTL/lifecycle and policy**, letting services run within an approved window without hitting KMS per request.
- Provision standby KMS clusters sharing **equivalent trust/security policies**, never weaker keys.
- Separate operations needing **fresh signing/key issuance** from those permitted to use valid already-issued keys.
- Once keys expire, get revoked, or cannot be validated, dependent operations must halt or defer.

Any secret/key cache must account for host compromise, rotation, revocation, and auditing. Caching secrets indefinitely for "availability" undermines the system's core security model.

## 20. Auditing and Logging: Never Silently Drop Mandatory Evidence

When an audit sink slows down, synchronous audit writes before responses can degrade availability. Yet dropping audits for `roles.assign`, `grades.publish`, or break-glass events breaks integrity and accountability.

### Telemetry Classification

| Category | When dependency is slow/failing |
| --- | --- |
| Routine metrics/traces | May sample/drop within SLO and policy bounds |
| Debug logging | May throttle/tighten; zero PII/secrets |
| Security-denial events | Require defined observability/retention policies |
| Mandatory audits on privileged actions | Never silently drop; use guaranteed durable outbox or block action |
| DB-committed outbox events | Write inside the DB transaction; publisher retries within budget |

For example, if publishing grades requires an audit record, write an **audit/outbox row inside the same DB transaction** and forward asynchronously; a broker outage never loses the audit obligation. Still verify durability, permissions, and audit-store recoverability.

**Distinguish "dropped debug logs" from "missing mandatory proof of a sensitive change."**

## 21. Circuit Breakers Are Neither Authorization Nor Tenant Isolation

In multi-tenant systems:

- An `OPEN` breaker may fail tenant A's requests early.
- It does **not** permit tenant A to inspect tenant B's data.
- It does **not** replace per-tenant resource quotas or rate limits.
- It does **not** sanitize an unscoped shared cache.
- It does **not** prove a standby DB replica holds up-to-date versions.

Wrap **security boundaries before and after the breaker path**:

```text
Caller -> authn -> action/resource context
       -> breaker/dependency
       -> verify returned data/scope
       -> business PEP and invariants
       -> controlled side effect
```

Exact ordering varies by dependency. When the dependency is the PDP, **the PEP must never execute the action if the breaker returns `UNAVAILABLE`**. When the dependency is a recommender, the PEP still enforces policy over returned items.

## 22. `HALF_OPEN`: Recovery Probes Must Hold Zero Special Privileges

`HALF_OPEN` admits only a tiny probe budget—it is not a `skipSecurityChecks=true` flag.

### Risks

- Probes run with a service-admin token and conclude every caller now has access.
- Probes fire real non-idempotent writes repeatedly, corrupting state.
- Tenant A's probe decides readiness for tenant B on a sharded dependency.
- Dozens of replicas enter `HALF_OPEN` together, creating a burst.
- The breaker flips `CLOSED` on a single `200` despite invalid schemas or untrusted identities.

### Probe Design

1. Where a trusted health/readiness endpoint exists, prefer **side-effect-free**, cheap probes.
2. If real business calls are needed to verify recovery, use only approved test principals/resources or real authorized idempotent calls.
3. Cap concurrent probes, timeouts, and total `HALF_OPEN` volume.
4. Separate **liveness** (process alive), **readiness** (able to serve traffic), and **business correctness** (serving accurately).
5. Do not jump to `CLOSED` on a single unrepresentative signal; use canaries or traffic ramp-up if needed.

## 23. Distributed Breakers: Local State vs. Global Impact

A service with 100 replicas runs **100 independent breakers**. When the dependency recovers, all 100 instances can enter `HALF_OPEN` together and spike it back down.

### Mitigations

- Per-instance breakers with randomized open waits or probe jitter.
- Concurrency caps/bulkheads independent of the breaker.
- Server-side admission control and dependency quotas.
- Gradual traffic recovery rather than instant 100% restoration.
- Controlled proxy/service-mesh retry and outlier detection where helpful.
- Monitor breaker state by **service, dependency, operation, and instance** at sensible cardinality.

### Should You Use a Distributed Breaker?

Shared breaker state curbs synchronized probes, yet introduces a **single point of failure**, sync complexity, and broad impact if one shard misfires. Not every dependency needs shared state. Separate **local circuit protection** from **global dependency load control**.

**Local breaker state never equals local permission policy**; never derive authorization or tenant data from breaker state.

## 24. Failover and Disaster Recovery: Standby Endpoints Still Require Trust

When a primary region/DB/API fails, pre-designed failover improves availability—yet **"having a standby server" is insufficient**:

| Question | Why it matters |
| --- | --- |
| Does the standby endpoint hold valid TLS identity? | Never route to untrusted hosts or disable verification |
| Is the DB replica consistent enough? | Avoid reading stale state and committing bad edits/publishes |
| Have policy/role revocations synced? | Never resurrect revoked access |
| Do backups/replicas preserve tenant isolation? | Never switch to broad shared admin credentials |
| Are KMS/keys in the proper trust domain? | Never downgrade to weak keys/ciphers |
| Are rate limits and quotas synchronized? | Prevent quota bypass by switching regions |
| Are audit/outbox and idempotency records recovered? | Prevent duplicate side-effect execution |
| Does failback include reconciliation? | Divergent split-brain writes need resolution |

### Split-Brain Is an Integrity Risk

If two regions accept writes during a network partition without matching sync/consistency guarantees, data diverges. **A circuit breaker on a failing endpoint cannot resolve conflicting writes between two presumed-authoritative stores.** Use leader/consensus/quorum models or domain conflict resolution aligned with your goals.

## 25. Queues Are Buffers, Not Infinite Resource Promises

Enqueueing work helps maintain availability when workers slow down, yet queues introduce boundaries:

- Backlogs grow until storage exhausts or jobs pass usefulness.
- Producers flood jobs without quotas; one tenant steals another's capacity.
- Jobs created while authorized execute after permissions expire.
- Permanent errors fill DLQs on infinite retries.
- Duplicates/replays trigger double side effects.
- Payloads holding PII/tokens persist past retention rules.

### Secure Queue Design

```text
Request:
  verify actor + action + resource/tenant
  enforce per-actor/tenant quota and backlog limit
  create scoped durable job + idempotency key
  publish job reference, not bearer secret

Worker:
  authenticate workload
  validate job state, scope, version and expiry
  reauthorize per agreed policy
  claim operation atomically
  perform bounded work; update state with audit/outbox

On failure:
  bounded retry with backoff
  classify transient vs permanent
  DLQ/quarantine with restricted payload/retention
```

### Response Semantics

`202 Accepted` means the request was **accepted for processing per contract**, not that the job succeeded. Return a job reference and status endpoint; never claim an export finished before the worker builds and verifies the output.

## 26. TypeScript: Designing a Breaker Contract That Cannot Synthesize Permissions

Making `UNAVAILABLE` **explicit in the type system** prevents callers from misinterpreting `boolean | null`.

```ts
type BreakerOutcome<T> =
  | { kind: "OK"; value: T }
  | {
      kind: "UNAVAILABLE";
      source: "OPEN_BREAKER" | "TIMEOUT" | "DEPENDENCY_ERROR";
    };

type AuthorizationDecision =
  | { kind: "ALLOW"; policyVersion: string }
  | { kind: "DENY"; reason: string };

interface DependencyBreaker {
  execute<T>(
    operation: (signal: AbortSignal) => Promise<T>,
    signal: AbortSignal
  ): Promise<BreakerOutcome<T>>;
}

type ExportResult =
  | { status: 202; jobId: string }
  | { status: 403 | 404 | 409 | 503 };
```

Under this contract, the breaker returns only `OK` or `UNAVAILABLE`. It **cannot fabricate** `ALLOW`, and a valid `DENY` from the PDP is not thrown as a retriable exception.

### PEP Calling the Breaker Properly

```ts
async function requestGradeExport(
  actor: VerifiedPrincipal,
  courseId: string,
  deps: {
    courses: ScopedCourseRepository;
    authz: DependencyBreaker;
    pdp: PolicyDecisionClient;
    jobs: ScopedJobRepository;
  },
  parentSignal: AbortSignal
): Promise<ExportResult> {
  // Principal and active tenant come from the authentication server.
  // Action name is fixed by the use case, never taken from request body.
  const course = await deps.courses.findInVerifiedTenant(
    actor.activeTenantId, courseId
  );
  if (!course) return { status: 404 };

  const result = await deps.authz.execute(
    (signal) => deps.pdp.evaluate({
      actorId: actor.id,
      action: "grades.export",
      courseId: course.id,
      tenantId: course.tenantId,
      resourceVersion: course.version
    }, signal),
    parentSignal
  );

  if (result.kind === "UNAVAILABLE") {
    // No bypassing policy or trusting roles from the request.
    return { status: 503 };
  }
  if (result.value.kind === "DENY") {
    return { status: 403 };
  }

  // Incomplete illustration: repository must re-verify permissions/resource
  // state per consistency contract when persisting the job, and emit
  // outbox/audit atomically if required.
  const job = await deps.jobs.createScopedJob({
    actorId: actor.id,
    action: "grades.export",
    courseId: course.id,
    tenantId: course.tenantId,
    expectedResourceVersion: course.version,
    policyVersion: result.value.policyVersion
  });
  if (!job) return { status: 409 };
  return { status: 202, jobId: job.id };
}
```

### Things to Keep in Mind

- `VerifiedPrincipal`, repositories, PDP, and breaker are **illustrative interfaces**, not built-in types.
- In real code, when dependencies throw or requests abort, the breaker must classify timeouts accurately without swallowing unrelated errors.
- PDP responses may carry expirations, subject/resource bindings, and obligations that must be enforced completely.
- An `ALLOW` at job creation does not automatically grant workers unrestricted future grade access.
- Failures in `jobs.createScopedJob` must not leave partial jobs; idempotency, outbox, and audits may be needed.
- The PEP must never proceed on `result.kind === "UNAVAILABLE"`, whether returning `503` or deferring per policy.

## 27. TypeScript: Minimal Breaker State Machine to Understand Mechanics

The intentionally small example below demonstrates **CLOSED/OPEN/HALF_OPEN**, an outcome window, and single-probe gating. It is **not** a production library: it lacks full sliding time windows, concurrency pooling, tracing, jitter, multi-exception classifiers, and server-side deadline enforcement.

```ts
type BreakerState = "CLOSED" | "OPEN" | "HALF_OPEN";
type Call<T> = (signal: AbortSignal) => Promise<T>;

interface BreakerConfig {
  minCalls: number;       // e.g., 10, not a universal recommendation.
  windowSize: number;     // e.g., 20 requests.
  failureRatio: number;   // e.g., 0.5.
  openMs: number;         // e.g., 10_000.
  callTimeoutMs: number;  // e.g., 300.
}

class SimpleBreaker {
  private state: BreakerState = "CLOSED";
  private openedAtMs = 0;
  private recentFailures: boolean[] = [];
  private probeInFlight = false;

  constructor(
    private readonly cfg: BreakerConfig,
    private readonly nowMs: () => number
  ) {}

  getState(): BreakerState {
    return this.state;
  }

  async run<T>(call: Call<T>): Promise<BreakerOutcome<T>> {
    const now = this.nowMs();
    if (this.state === "OPEN") {
      if (now - this.openedAtMs < this.cfg.openMs) {
        return { kind: "UNAVAILABLE", source: "OPEN_BREAKER" };
      }
      this.state = "HALF_OPEN";
    }

    if (this.state === "HALF_OPEN") {
      if (this.probeInFlight) {
        return { kind: "UNAVAILABLE", source: "OPEN_BREAKER" };
      }
      this.probeInFlight = true;
    }

    const probing = this.state === "HALF_OPEN";
    const ctl = new AbortController();
    const timeoutId = setTimeout(
      () => ctl.abort(), this.cfg.callTimeoutMs
    );

    try {
      const value = await call(ctl.signal);
      // Caller must validate schema/identity before resolving the call.
      if (probing) {
        this.state = "CLOSED";
        this.recentFailures = [];
      } else {
        this.record(false);
      }
      return { kind: "OK", value };
    } catch {
      if (probing) {
        this.open();
      } else {
        this.record(true);
      }
      return {
        kind: "UNAVAILABLE",
        source: ctl.signal.aborted
          ? "TIMEOUT"
          : "DEPENDENCY_ERROR"
      };
    } finally {
      clearTimeout(timeoutId);
      if (probing) this.probeInFlight = false;
    }
  }

  private record(failed: boolean): void {
    this.recentFailures.push(failed);
    if (this.recentFailures.length > this.cfg.windowSize) {
      this.recentFailures.shift();
    }
    if (this.recentFailures.length < this.cfg.minCalls) return;
    const failures = this.recentFailures.filter(Boolean).length;
    if (failures / this.recentFailures.length >=
        this.cfg.failureRatio) {
      this.open();
    }
  }

  private open(): void {
    this.state = "OPEN";
    this.openedAtMs = this.nowMs();
  }
}
```

### Why This Code Is for Learning Only

1. `setTimeout` + `AbortController` only **requests cancellation**; calls ignoring the signal can continue and cause post-timeout side effects.
2. In `CLOSED`, concurrent calls mutate the window; production implementations need tested **classifiers**, bounds, concurrency controls, and event hooks.
3. A single successful `HALF_OPEN` probe is oversimplified. Production often requires **multiple probes**, acceptance rules, jitter, and traffic ramp-up.
4. This snippet counts every thrown exception as a failure; ensure `DENY`, valid `404`s, or validation errors never turn into dependency-failure trips.
5. When a call returns `200` with corrupt data, wrappers must verify schema/integrity and classify faults before marking the breaker healthy.
6. State lives strictly in-process; multiple replicas do not share state and may probe simultaneously.
7. Zero `ALLOW`, public-storage, or admin-token fallback lives inside the class. **Business fallbacks belong in the caller under explicit policy.**

### Why Not Hand-Roll Production Breakers From Toy Examples?

Maintained resilience/HTTP libraries handle tricky edge cases: rolling time windows, half-open races, cancellation, metrics, concurrency, and error classification. Choose stack-compatible tools, benchmark, and test thoroughly instead of shipping pseudocode.

## 28. TypeScript: Controlled Public-Catalog Fallback

Not every outage demands shutting down completely. For a **truly public** course catalog where policy allows it, short-lived caching is a valid option.

```ts
type PublicCatalogSnapshot = Readonly<{
  kind: "PUBLIC_CATALOG";
  verifiedPublicAt: number;
  maxStaleAt: number;
  version: string;
  items: readonly PublicCourseSummary[];
}>;

type CatalogResponse =
  | { status: 200; items: readonly PublicCourseSummary[];
      degraded: boolean; asOf: number }
  | { status: 503 };

async function readPublicCatalog(
  deps: {
    breaker: DependencyBreaker;
    origin: PublicCatalogClient;
    cache: PublicCatalogCache;
    clock: TrustedClock;
  },
  signal: AbortSignal
): Promise<CatalogResponse> {
  const call = await deps.breaker.execute(
    (s) => deps.origin.fetchVerifiedPublicCatalog(s),
    signal
  );
  if (call.kind === "OK") {
    const current = call.value;
    // Origin contract must verify provenance/schema/classification.
    await deps.cache.storeVerified(current);
    return {
      status: 200,
      items: current.items,
      degraded: false,
      asOf: current.verifiedPublicAt
    };
  }

  const cached = await deps.cache.loadVerified();
  const now = deps.clock.nowMs();
  if (!cached ||
      cached.kind !== "PUBLIC_CATALOG" ||
      !Number.isSafeInteger(now) ||
      now >= cached.maxStaleAt) {
    return { status: 503 };
  }
  return {
    status: 200,
    items: cached.items,
    degraded: true,
    asOf: cached.verifiedPublicAt
  };
}
```

### Invariants Still Required in the Full Design

- Cache stores **only verified public projections**; never mix public catalogs with private tenant items.
- If a course can flip `PUBLIC -> PRIVATE`, add urgent invalidation/revocation or bound max public staleness tightly. `maxStaleAt` alone cannot handle immediate takedowns.
- If `storeVerified` fails when origin returned valid data, live data may still be served per policy; do not turn cache write errors into data leaks.
- The cache must never trust `isPublic=true` sent by browsers.
- If falling back on user-specific data, preserve actor/tenant/resource authorization **even when reading from cache**.
- Emit `degraded/asOf` or equivalent flags whenever stale data affects users.

## 29. Gateway / Service-Mesh Breakers: Avoiding Multi-Layer Retries

Proxies, gateways, and service meshes support circuit breaking, connection pooling, outlier detection, and retries. Yet these sit in the **transport infrastructure** without full business awareness.

### Layered Configuration Risk

```text
Client SDK: 2 retries
API Gateway: 3 retries
Service mesh: 3 retries
Downstream SDK: 2 retries
```

One intent multiplies across tiers, amplifying outage load. Align **where retries are allowed, total deadline/budget, and which operations are idempotent**.

### Service-Mesh Outlier Detection Is Not a PEP

Outlier detection ejects endpoints with high error rates. It does NOT check:

- Which principal/user/tenant may read which data.
- Whether a worker may publish/update grades.
- Whether a job expired or was cancelled.
- Whether a response satisfies schema and business integrity.

Hence **mesh breakers + authorization PEPs + data guardrails** are separate layers. Never treat an upstream `503` as permission to skip the PEP.

## 30. Rate Limiter Failures: Fail-Open vs. Fail-Closed Must Follow Risk

A Redis-backed distributed rate limiter can fail. Failing completely open leaves login, password reset, and export endpoints exposed to brute force, scraping, or overload.

### Conditional Options

| Endpoint | Behavior when rate-limit store fails | Requirements |
| --- | --- | --- |
| Static/public content | Low local cap + concurrency bounds | Must not leak private data or unleash unbounded load |
| Public search | Local/global backpressure; return `429/503` if needed | Prevent abuse and resource starvation |
| Login/credential reset | Local caps, alternative controls, or temporary hold | Must not open brute-force windows |
| Password/MFA/role changes | Fail-closed or equivalent-assurance fallback | Must not drop security conditions |
| Sensitive report exports | Per-tenant/actor job limits + authz checks | Never run unlimited exports when Redis fails |

Local limiters **do not enforce global cluster quotas** across replicas. Document the risk gap and topology limits rather than pretending local caps match Redis.

## 31. Preventing Cache Poisoning and Cross-Tenant Fallbacks

When a dependency slows down, teams are tempted to put a shared cache on `GET /grades/:id` keyed only by ID, ignoring tenant/user scope.

### Red Flags

- Cache key `grade:123` where IDs collide or permissions differ across tenants.
- Cache stores full internal grade objects while the frontend hides restricted fields.
- Cache stores one `ALLOW` for actor A and serves it to actor B.
- Cached reports served via public CDN lacking object-level authorization.
- Fallback caches populated from sources lacking signature/schema checks.
- Accidental `Cache-Control: public` on responses carrying personal data.

### Cache Contract

```text
Public cache:
  only content classified PUBLIC with safe invalidation/freshness.

Private cache:
  tenant + actor/resource/policy scope as required;
  authenticated request and object-level PEP still mandatory.

Authorization decision cache:
  actor + action + resource + context + policy/grant versions;
  expiry/revocation requirements respected.
```

**Never apply a single cache fallback strategy across all data classes.** For grades, personal records, and permissions, a wrong cache hit is far worse than an honest `503`.

## 32. Security Controls Under Load: Ordering and Verification Cost

During outages, endpoints face floods of unauthorized requests. Calling the PDP only after loading full reports and joining cross-tenant tables lets adversaries burn resources before hitting `DENY`.

### Layering Controls

1. Initial TLS/authentication at the edge or trusted entry point.
2. Early rate limits, request-size caps, and route/method allowlists.
3. Scoped resource lookups to avoid full-DB scans for unauthorized callers.
4. Use-case PDP/PEP per action/resource with explicit deadlines.
5. Data queries/DB grants only after authorization and invariants pass.
6. Bulkheads/queues and audit/outbox bounding side-effect resources.

**Never treat early checks as a substitute for the final PEP.** A Gateway role check sheds obvious junk early; the use case still validates exact resource permissions because access can change.

### Do Not Turn the Authorization Service into a Single Bottleneck

Consider local policy evaluation using verified bundles, workload partitioning, TTL-bounded *policy-data* caching, and appropriate redundancy. Measure **revocation latency, staleness, policy version drift, and negative test results** for any optimization.

## 33. Chaos Engineering: Testing Whether Invariants Hold

**Chaos/fault injection** tests availability and security **within authorized scope**:

- Block network paths to the PDP or a region.
- Inject latency to trigger timeouts and trip breakers `OPEN`.
- Simulate `HALF_OPEN` succeeding briefly then failing.
- Kill the broker right after DB commit.
- Fail KMS or secret providers.
- Induce lag on read replicas.
- Shut down Redis caches/rate limiters.
- Build deep queue backlogs in staging.

Safety conditions:

1. Keep a **positive baseline** in the same environment: valid paths succeed and are measured.
2. Isolate test resources; never disrupt peer users/services.
3. Set hard bounds on duration, traffic, and recovery.
4. Verify both **availability metrics** and **security/integrity invariants**.
5. Never use dependency faults as an excuse to disable TLS, policies, audits, or tenant isolation.

### Evidence to Capture

```text
breaker state transitions and timestamps
number of calls blocked / probes
latency, failure rate, queue depth
PDP outcome: ALLOW, DENY, UNAVAILABLE
resource/tenant identity of test fixtures
DB, job, queue, audit, storage side-effect snapshots
authorization policy version and revocation status
```

**A test checking only "the request errored" does not prove the breaker or secure fallback worked.** Confirm whether requests failed due to `OPEN` circuit, dependency fault, policy `DENY`, or invalid data.

## 34. Circuit Breaker and Secure Fallback Test Matrix

Every test needs clear valid/unauthorized inputs, targeted fault injection, expected breaker state, API output, and **side-effect assertions**.

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| CB-01 | Dependency healthy, breaker `CLOSED`, valid request | Calls downstream once; accurate response |
| CB-02 | Errors below threshold/minimum calls | Breaker does not trip prematurely past policy |
| CB-03 | Errors exceed threshold with enough samples | `OPEN`, fast-fails per contract |
| CB-04 | Breaker `OPEN`, new requests arrive | Stops hammering dependency |
| CB-05 | Open wait elapses, `HALF_OPEN` probe succeeds | Returns `CLOSED` per success criteria |
| CB-06 | `HALF_OPEN` probe fails/times out | Re-opens `OPEN` without flooding |
| CB-07 | Concurrent requests arrive during `HALF_OPEN` | Probe concurrency cap respected |
| CB-08 | Dependency slow yet returns `200` | Slow-call rule trips per policy |
| CB-09 | PDP returns valid `DENY` | Not counted as dependency failure; PEP blocks |
| CB-10 | PDP returns `ALLOW` for action/resource | Executes within scope when invariants pass |
| CB-11 | PDP times out and breaker trips `OPEN` | Never returns `ALLOW`; creates zero jobs |
| CB-12 | PDP returns `500` | Never trusts `X-Role` or body claims as authority |
| CB-13 | Normal `403` from unauthorized caller | Denials never falsely trip circuit open |
| CB-14 | Bad token signature while IdP is down | Rejected; zero login bypass |
| CB-15 | Valid self-contained token while IdP is down | Continues strictly within defined policy/scope |
| CB-16 | Grant revoked while cache holds `ALLOW` | Honors revocation SLA; never honors stale `ALLOW` forever |
| CB-17 | Cached decision matches user yet wrong action | Decision never reused |
| CB-18 | Tenant A private cache requested by tenant B | Zero data disclosure |
| CB-19 | Public catalog origin fails, cache valid within stale bound | Serves cache labeled `asOf/degraded` |
| CB-20 | Public cache past `maxStaleAt` | Refuses out-of-contract stale cache |
| CB-21 | Public course flips private while cache warm | Invalidation/freshness honors policy; no exposure past bound |
| CB-22 | Recommendation service fails | Recommendations hidden; authz unaffected |
| CB-23 | Grades API `503` on grade edit | Never falls back to admin DB / raw writes |
| CB-24 | Worker request times out post-DB commit | Idempotent retry; zero double writes |
| CB-25 | Gateway and mesh both retry | Total retries/latency remain inside budget |
| CB-26 | Broker killed post-DB commit | Outbox retains event; recovery delivers cleanly |
| CB-27 | Queue backlog hits quota | Backpressure/load shedding; no unbounded intake |
| CB-28 | Job created pre-revocation, runs post-revocation | Revalidates or uses bounded delegation per contract |
| CB-29 | KMS returns errors | No hardcoded keys or plaintext fallback |
| CB-30 | Upstream certificate expires | TLS verification stays enforced |
| CB-31 | Mandatory audit store unavailable | Grade never written without required audit/outbox |
| CB-32 | Debug logging fails | May degrade per policy without dropping mandatory audits |
| CB-33 | Redis rate limiter fails during login | Brute-force window stays bounded |
| CB-34 | Local limiter substitutes for central limiter | Cross-replica ceiling and scope evaluated |
| CB-35 | Region fails over to standby | TLS identity and policy/tenant scope stay intact |
| CB-36 | Stale read replica holds old permission | Never authorizes outside SLA |
| CB-37 | Split-brain two primaries accept writes | Detected/prevented per consistency model |
| CB-38 | `HALF_OPEN` probe triggers non-idempotent write | No uncontrolled side effects |
| CB-39 | One shard fails while sibling shard healthy | Breaker scoping avoids unnecessary total outage |
| CB-40 | Unauthorized caller floods endpoint | Rate limit + PEP block; zero data leaked |
| CB-41 | Breaker `OPEN` while valid public cache exists | Fallback limited to verified public content |
| CB-42 | Breaker `OPEN` on private export/report request | Never serves URLs or reports just because cache exists |
| CB-43 | Request returns `503` yet side effect committed | Test detects and enforces idempotency/reconciliation |
| CB-44 | Fallback path missing audit/trace | Emits categorized investigative signals |
| CB-45 | Local policy bundle expired during PDP outage | Never auto-extends expired policy to allow access |
| CB-46 | 100 instances enter `HALF_OPEN` simultaneously | Probe/rate bounds prevent recovery storm |

### Fixture Engineering Tips

- `DENY` tests need a **validly signed principal/session** targeting a real yet unauthorized resource.
- `OPEN` tests must **intentionally exceed the sliding-window threshold**, not just close a port once.
- `HALF_OPEN` tests should advance time controllably via a fake monotonic clock.
- Stale-cache tests need real tenant scoping and revocation events in integration runs.
- Post-commit timeout tests must inspect real DB commit state and operation IDs, not infer from error text.
- Fault-injection tests run strictly in authorized scope without damaging production.

## 35. Jest/Vitest Example: Verifying State Transitions and Security Invariants

Helpers below are **integration test pseudocode**. Implement real servers/PDPs, breaker adapters, fake clocks, DBs, and business snapshots; no built-in library named `SecureBreakerFixture` exists.

```ts
describe("Circuit breaker and secure fallback", () => {
  let fx: SecureBreakerFixture;

  beforeEach(async () => {
    fx = await makeSecureBreakerFixture({
      twoTenants: true,
      fakeClock: true,
      realPolicyAdapter: true,
      captureNetworkAndSideEffects: true
    });
  });

  afterEach(async () => {
    await fx.cleanup();
  });

  it("PDP healthy: authorizes accurately and keeps breaker CLOSED", async () => {
    const response = await fx.exportApi.as(fx.teacherA)
      .requestExport(fx.courseA.id);

    expect(response.status).toBe(202);
    expect(await fx.breaker.stateFor("pdp-export")).toBe("CLOSED");
    expect(await fx.jobs.countFor(fx.courseA.id)).toBe(1);
  });

  it("PDP DENY does not count as infrastructure failure", async () => {
    const before = await fx.businessSensitiveSnapshot();

    for (let i = 0; i < 20; i++) {
      const response = await fx.exportApi.as(fx.teacherA)
        .requestExport(fx.courseB.id);
      expect([403, 404]).toContain(response.status);
    }

    expect(await fx.breaker.stateFor("pdp-export")).toBe("CLOSED");
    expect(await fx.businessSensitiveSnapshot()).toEqual(before);
  });

  it("PDP timeout: opens breaker yet creates no jobs or ALLOW", async () => {
    fx.pdp.injectTimeoutsUntilBreakerOpens();
    await fx.exerciseBreakerWithAuthorizedRequests();
    expect(await fx.breaker.stateFor("pdp-export")).toBe("OPEN");

    const before = await fx.businessSensitiveSnapshot();
    const callsBefore = fx.pdp.networkCallCount();
    const response = await fx.exportApi.as(fx.teacherA)
      .requestExport(fx.courseA.id);

    expect(response.status).toBe(503);
    expect(fx.pdp.networkCallCount()).toBe(callsBefore);
    expect(await fx.businessSensitiveSnapshot()).toEqual(before);
  });

  it("HALF_OPEN permits only configured probe count", async () => {
    await fx.makeBreakerOpen("pdp-export");
    fx.clock.advanceBeyondOpenWait("pdp-export");
    const probes = await fx.sendConcurrentAuthorizedRequests(10);

    expect(fx.pdp.actualProbeCount()).toBeLessThanOrEqual(
      fx.breaker.configuredProbeConcurrency("pdp-export")
    );
    expect(probes.some(p => p.status === 503)).toBe(true);
  });

  it("public catalog fails: serves only valid unexpired PUBLIC cache", async () => {
    await fx.publicCatalog.seedVerifiedCache({
      items: [fx.publicCourse],
      maxStaleMs: 60_000
    });
    await fx.makeBreakerOpen("catalog-origin");
    const response = await fx.publicCatalog.get();

    expect(response.status).toBe(200);
    expect(response.degraded).toBe(true);
    expect(response.items).toEqual([fx.publicCourse]);
    expect(response.items).not.toContain(fx.privateCourseB);
  });

  it("never returns private cache data of another tenant", async () => {
    await fx.makeBreakerOpen("private-report-store");
    const result = await fx.reports.as(fx.teacherA)
      .download(fx.reportB.id);

    expect([403, 404, 503]).toContain(result.status);
    expect(result.body).not.toContain(fx.reportB.secretMarker);
    expect(await fx.storage.urlsIssuedFor(fx.reportB.id))
      .toEqual([]);
  });

  it("post-commit timeout never applies business operation twice", async () => {
    const operationId = "test-grade-op-100";
    fx.grades.injectResponseLossAfterCommit(operationId);

    await fx.gradesApi.as(fx.teacherA)
      .applyAuthorizedBonus(fx.gradeA.id, 5, operationId);
    await fx.gradesApi.as(fx.teacherA)
      .applyAuthorizedBonus(fx.gradeA.id, 5, operationId);

    expect(await fx.operations.committedCount(operationId)).toBe(1);
    expect(await fx.grades.bonusAppliedBy(operationId)).toBe(5);
  });
});
```

### Avoid Over-Claiming from Tests

1. `getBreakerState() === "OPEN"` does not prove safe fallback unless job/DB/storage side effects are checked.
2. PDP `DENY` keeping breaker `CLOSED` must prove **requests authenticated and actually reached the PDP**; early middleware rejection proves nothing about classifier behavior.
3. `HALF_OPEN` probes must genuinely invoke the dependency under concurrency caps; if the dependency stays broken in tests, recovery is unproven.
4. Private-cache tests must verify **actor/tenant/resource** and content markers; status codes alone cannot prove zero leakage.
5. Post-commit response loss may return `409`, `200`, or idempotent results per contract; what matters is **at most one business side effect**.
6. Public-cache tests must prove caches were populated from an authoritative `PUBLIC` source, not a spoofed request flag.

## 36. Measuring Degraded SLOs: Do Not Count "Fast Unauthorized Responses" as Wins

Suppose an export endpoint speeds up when the PDP fails because a fallback returns `200` via `ALLOW`. P95 latency looks better, yet the system triggered a **security incident**, not an availability improvement.

### Metrics to Separate

| Group | Metric / dimension | Interpretation |
| --- | --- | --- |
| Availability | Success rate of legitimate actions vs. SLO | Count only contractually valid outcomes |
| Latency | p50/p95/p99 per operation | Inspect timeouts and fast-rejects separately |
| Breaker | `OPEN`/`HALF_OPEN`/`CLOSED` transitions | Shows which dependency is isolated |
| Dependency | Failure rate, slow calls, saturation | Pinpoints root cause |
| Retries | Attempts per original operation | Guards against amplification |
| Queue | Backlog, age, DLQ, delayed jobs | Tracks latency and expiration risk |
| Security | `DENY`, `UNAVAILABLE`, cross-tenant attempts | Never lump into dependency errors |
| Integrity | Duplicate operations, version conflicts, audit gaps | Detects whether degradation broke data |
| Fallback | Invocation counts, types, staleness, tenant/content scope | Proves fallback bounds held |
| Recovery | Time to restored safe service | Not just time until first `200` |

**Operational goal:** measure both *useful availability* and *security/integrity invariant adherence*. Never reward a fallback solely because it lowers error counts.

## 37. Case Study: Slow PDP Overloads a Grade-Export Service

### 37.1. Context

A learning platform serves `School-A` and `School-B`, with many classes, dozens of report workers, and a central authorization service. Flow:

```text
Teacher / Browser
  -> HTTPS Gateway
  -> Export API
  -> PDP (checks grades.export permission on course)
  -> Job store + Queue
  -> Export worker
  -> Grades API/DB
  -> Private report storage
  -> Download API
```

During final-grade periods, export volume spikes. The PDP queries instructor-assignment tables and slows down. The API waits on long timeouts and retries several times; workers also retry PDP calls at differing times. As queue backlog climbs, the team flips on a "permission fallback until recovery."

### 37.2. Initial Design and Flaw

```ts
// ANTI-PATTERN — do not use in real systems.
async function canExport(actor: User, courseId: string) {
  try {
    return await pdp.canExport(actor, courseId);
  } catch {
    return actor.roles.includes("teacher");
  }
}
```

The bug is substituting a **coarse role** for **resource-level permission**. A teacher in tenant A has no right to course B. Worse, this branch triggers specifically when the PDP is down—when monitoring and load are already degraded.

### 37.3. Risk Tree

| Risk | Root cause | Consequence |
| --- | --- | --- |
| R1: PDP overload | Many retries, long deadlines, shared pools | Cascading stalls, hung requests |
| R2: Authorization fail-open | `hasRole("teacher")` fallback | Cross-tenant exports |
| R3: Queue saturation | Unbounded job creation in API | Huge backlogs, exhausted resources |
| R4: Unbounded worker PDP retries | Tight retries | PDP cannot recover |
| R5: Stale jobs | Long waits while permissions changed | Exports run post-revocation |
| R6: Wrong cache scope | `allowed:userId` | Permissions bleed across actions/courses |
| R7: Report URL leakage | Public storage fallback | Grade sheets exposed publicly |
| R8: Dropped audits | Slow audit sink | Missing access evidence |
| R9: Multi-layer retries | Gateway, SDK, workers all retry | Load amplification |
| R10: Half-open storm | Many replicas probe together | Dependency collapses again |

### 37.4. Target Design

```mermaid
flowchart LR
    T["Teacher: HTTPS + session"] --> G["Gateway: authn, quota, deadline"]
    G --> API["Export API: use case + PEP"]
    API --> CB{"PDP circuit breaker"}
    CB -->|"CLOSED/HALF_OPEN"| PDP["PDP: actor-action-resource-context"]
    CB -->|"OPEN"| UN["UNAVAILABLE: grant no access"]
    PDP -->|"DENY"| NO["DENY: create no job"]
    PDP -->|"ALLOW"| J[("Job store + outbox")]
    J --> Q[("Bounded queue")]
    Q --> W["Export worker: identity + revalidation"]
    W --> DB[("Scoped Grades DB")]
    W --> S[("Private storage")]
    T --> DL["Download API: reports.download PEP"]
    DL --> S
    C["Public catalog"] --> PUB["Verified public cache, TTL"]
```

**Public paths** may degrade to bounded caches. **Private grade exports** require current permission/data checks; when the PDP cannot issue a valid decision, the breaker returns `UNAVAILABLE` and zero jobs are created.

### 37.5. Breaker/PDP Design

- Configure `pdp-export` breaker on transport/timeout/server faults, **excluding `DENY`**.
- Tie time budgets to end-to-end deadlines and cap concurrent PDP calls.
- Cap retries via shared budgets with backoff/jitter; prevent stacked multi-layer retries.
- Bound open wait and `HALF_OPEN` probes to prevent recovery storms.
- Separate `PDP_DENY`, `PDP_UNAVAILABLE`, and `CIRCUIT_OPEN` metrics.
- Never honor cached `ALLOW` forever. If using local policy bundles, validate signatures, versions, expirations, and attribute freshness per policy.

### 37.6. API/Job Design

- PEP loads authoritative course/tenant records and fixes action `grades.export`.
- Only valid `ALLOW` creates a properly scoped job.
- Queue enforces per-tenant quotas, depth caps, and job expiration.
- Workers check jobs/permissions via revalidation or approved delegated capabilities, never trusting `approved=true`.
- Job and outbox writes stay consistent with business operation IDs preventing duplicates.
- Storage remains private; downloads pass `reports.download` PEP or scoped time-limited capabilities.

### 37.7. Secure Fallbacks and Forbidden Actions

| Component | Chosen fallback | Forbidden |
| --- | --- | --- |
| PDP export | `503` or defer **before** creating a job | Letting `teacher` role read any course |
| Public catalog | Verified cache, TTL, `asOf` | Private caches or wrong scopes |
| Worker backlog | Backpressure and bounded retries | Running revoked jobs unchecked |
| Audit | Durable outbox or block action if unprovable | Dropping mandatory audits |
| Storage | Retry/fail within deadline | Public bucket fallback |
| Region failover | Equivalent peer identity and policy consistency | Disabling TLS or switching to DB admin |

### 37.8. Acceptance Criteria

1. When PDP faults exceed threshold, breaker opens `OPEN` and **reduces outbound PDP calls**.
2. Authorized export requests during PDP outage receive an incomplete/unavailable status; **zero jobs/reports** are generated unless an approved delegated authz scheme exists.
3. Teacher-A requests for course-B have no `ALLOW` path even while the breaker is `OPEN`.
4. Public catalog keeps serving from valid, scoped cache within bounds.
5. `HALF_OPEN` recovers with bounded probes producing zero probe side effects.
6. Once the PDP heals, the breaker closes per policy and never trips on valid `DENY`s.
7. Retries never duplicate business operations.
8. Audits/logs/metrics separate outages from security denials without capturing unnecessary tokens/PII.

### 37.9. Trade-Offs and Residual Risks

To protect data, grade exports may return `503` during PDP outages. That is **controlled availability degradation**, preferable to unauthorized access. A local PDP reduces network coupling yet complicates policy/attribute syncing and revocation lag. Public caches introduce staleness windows; regional failovers risk consistency drift; audit/outbox pipelines add storage and operational cost.

**The goal is preventing one dependency outage from becoming a security/integrity breach**, while preserving as many independent functions as safely possible.

## 38. Operational Runbook: What to Do When a Breaker Trips `OPEN`?

When dashboards show a breaker `OPEN`, on-call engineers must separate **symptoms**, **root cause**, and **security boundaries**.

### Step 1 — Verify Impact and Scope

- Which dependency? PDP, DB, broker, KMS, cache, search, or object storage?
- Which operations, routes, tenants, or shards are affected?
- Did it open on timeouts, `5xx`, slow calls, or a broken classifier?
- Are multiple replicas entering `HALF_OPEN` together or retry-flooding?
- Might blocked requests have **already committed before timing out**?

### Step 2 — Hold Security Boundaries Firm

- Never enable `verify=false`, drop mTLS, disable authorization, or switch to admin fallbacks.
- Never flip on `allowAll` on protected endpoints.
- Never open public buckets or serve private caches across tenants.
- Never turn off rate limiting on login/admin/export endpoints just to lower `503` counts.
- If invariants cannot be upheld, narrow allowed operations or reject temporarily.

### Step 3 — Fix Root Cause and Avoid a Recovery Storm

1. Inspect saturation, pools, timeouts, networks, DBs, load, and recent rollouts.
2. Curb retry amplification; enforce concurrency budgets and load shedding.
3. Restore the dependency or fail over to an instance/region meeting trust policies.
4. Watch `HALF_OPEN` probes and roll back if the dependency degrades again.
5. Never manually "force CLOSE all breakers" before the dependency is genuinely healthy.

### Step 4 — Post-Recovery Verification

- Valid user positive tests succeed for authorized resources.
- Cross-tenant negative tests remain rejected.
- Stale caches and policy versions sync/invalidate per contract.
- Queue backlogs drain under quotas, job expirations, and idempotency.
- Audits, outboxes, and reports reconcile with zero duplicate effects or leaks.

### Step 5 — Post-Incident Review

Document timeline, root cause, breaker thresholds, degraded request counts, residual risks, policy updates, and prevention steps. Never mark "recovered" solely because `200` rates returned; verify **safe, accurate service restoration**.

## 39. ADR: Documenting Breakers, Fallbacks, and Security Invariants

```text
ADR ID: AVAIL-005
Title: Circuit breakers and secure fallbacks for Grades platform

Context:
  PDP, grades API, queue, storage, catalog, and IdP can degrade.
  Requests span multiple hops, retries, and sensitive multi-tenant data.

Security invariants:
  - Verified authn source and TLS peer validation.
  - Zero authorization fail-open.
  - PEP evaluates actor-action-resource-tenant-context.
  - No public fallback for private reports/grades.
  - Write audit/integrity obligations never skipped.
  - Retries and jobs never duplicate side effects.

Circuit breaker:
  - Partitioning: per dependency + appropriate operation.
  - CLOSED/OPEN/HALF_OPEN with explicit failure classifier.
  - Timeouts, minimum calls, windows, failure/slow thresholds.
  - HALF_OPEN max probes, open wait, recovery ramp-up.
  - Paired with bulkheads, deadlines, backoff/jitter, and retry budgets.

Fallback:
  - Public catalog: verified cache, maxStale, asOf, scope.
  - Recommendations: omit.
  - Export/grade publish: DENY or UNAVAILABLE when unverified.
  - Authentication: only mechanisms still validating per security policy.
  - Audit: durable outbox or block audit-mandatory actions.
  - DB/KMS/storage: never downgrade trust or integrity.

Data freshness:
  - Separate public stale data from authorization state.
  - Define revocation bounds, cache TTLs, policy bundle versions.
  - Replicas/failovers must meet required consistency.

Async semantics:
  - Job scope, queue quotas, idempotency, state/version/expiry.
  - Worker PEP or bounded delegation per business decision.

Failure responses:
  - DENY -> 403/404 per contract.
  - DEPENDENCY_UNAVAILABLE -> 503 or justified deferral.
  - THROTTLED -> 429/503 per admission policy.
  - Never return 200/202 if preconditions fail.

Verification:
  - Breaker CLOSED/OPEN/HALF_OPEN state tests.
  - Authz DENY not counted as dependency failure.
  - PDP timeouts, stale caches, wrong-tenant, TLS/KMS/audit faults.
  - Multi-instance half-open storms, retry budgets, failovers.
  - Inspect DB, queue, report, storage, and audit side effects.

Operations:
  - Metrics, traces, alerts, runbooks, rollback/chaos rehearsals.
  - Owners and safe-service SLOs.

Trade-offs:
  - Some sensitive actions degrade to unavailable during PDP faults;
    higher concurrency-isolation and monitoring complexity;
    bounded permission/cache staleness windows.

Residual risks:
  - Stale cached policies/attributes,
    half-open spikes, failover data drift,
    pre-issued unexpired tokens/URLs, key compromise, or misconfiguration.

Review triggers:
  New dependencies, actions, tenants, schemas, caches, job modes,
  rate limits, identity providers, regions, or circuit configs.

Owners:
  Business owner, Backend, Security, Platform/SRE.
```

## 40. Pre-Implementation Circuit Breaker Design Workflow

1. **Map dependencies:** every service, DB, broker, KMS, IdP, PDP, cache, storage, gateway, and bypass path.
2. **Classify assets:** public vs. private data, reads vs. writes, permissions, mandatory audits.
3. **Define security invariants:** actor, action, resource, tenant, state, time, and trust sources.
4. **Set SLOs and time budgets:** latency, dependency caps, cancellation, error states.
5. **Choose breaker scope:** per dependency/operation; avoid overly broad global trips.
6. **Define failure classifiers:** separate `5xx`/timeouts from `DENY/4xx`; validate schemas/integrity.
7. **Configure state transitions:** windows, min calls, failure/slow thresholds, `OPEN` wait, `HALF_OPEN` probes.
8. **Bound resources:** bulkheads, queue caps, rate limits, load shedding, retry budgets, jitter.
9. **Design fallback table:** which public paths cache vs. which sensitive paths hold/deny.
10. **Evaluate security caches:** tenant scoping, revocation, permission freshness, policy bundle versions.
11. **Evaluate async semantics:** job expiry, worker revalidation, idempotency, outbox.
12. **Evaluate failover:** identity/trust anchors, replica consistency, IAM, split-brain guards.
13. **Design observability:** breaker metrics, deny/unavailable counters, stale cache usage, PII/secret redaction.
14. **Write pre-rollout tests:** positive, negative, timeouts, half-open, caches, side effects.
15. **Run bounded chaos/canaries:** validate thresholds and safe rollbacks.
16. **Document ADR and runbooks:** owners, trade-offs, time-bound exceptions, residual risks, review triggers.

## 41. Practical Exercise: Keeping Services Up Without Opening Permissions

A learning platform relies on:

```text
Mobile / Browser
    -> API Gateway (JWT authentication + basic rate limit)
    -> Learning API
       -> Course Catalog API + Redis
       -> PDP + membership store
       -> Grades API + Grade DB
       -> Report storage
       -> Queue + Export worker
    -> Login API + external IdP
```

The engineering team just deployed this configuration:

```text
PDP:
  breaker opens after 5 exceptions.
  when OPEN -> allow if token.role == "teacher".

Catalog:
  cache key = courseId, holding both public and private courses.
  when origin fails -> serve cache regardless of age.

Export:
  retry 3 times at gateway and 3 times in worker.
  when DB read fails -> switch to admin credentials and any replica.

Worker:
  if queue has backlog -> skip job expiry checks.

Login:
  if Redis rate limiter fails -> allow unlimited login attempts.

Audit:
  if audit API fails -> drop audit records for grade publishing.

Object storage:
  if private bucket fails -> create a public URL so users can download.
```

### Tasks

1. Identify **at least eight** availability/security flaws in this setup and their impact.
2. Design a PDP circuit breaker specifying **failure classifier, min calls, open wait, and `HALF_OPEN` probes**, explaining why `DENY` is not an outage.
3. Write a secure fallback matrix for **public catalog, export, login, audit, and report storage**.
4. Propose how to separate public vs. private data in caches and bound staleness.
5. Explain how Gateway + worker retries amplify load; propose a shared retry budget.
6. Specify worker behavior for a job created at 09:50 if the instructor's role is revoked at 10:00 and the worker runs at 10:10.
7. Write **two positive tests and ten negative/fault tests** proving invariants hold.
8. Propose at least **six metrics/alerts** and a short runbook excerpt for when the PDP circuit trips `OPEN`.
9. State two **trade-offs** and three **residual risks** remaining even after fixes.

### Reference Solution Guidance

**Flaws:** role-based fail-open; tripping on just 5 samples regardless of traffic; unclassified failure counting; unscoped and non-expiring caches; stacked multi-layer retries; DB admin fallback; arbitrary stale replicas; workers skipping expiry; login rate limiter failing open; dropping mandatory audits; public storage fallback.

**Breaker:** `CLOSED/OPEN/HALF_OPEN` states; only timeouts, transport/`5xx`, and defined dependency errors count toward failures; requires minimum sample/window; `HALF_OPEN` uses tiny bounded probes, deadlines, jitter, and readiness validation. `DENY` is a **policy success** returned by a healthy PDP and must never trip the breaker.

**Fallbacks:** public catalog may serve cache **verified `PUBLIC`**, properly scoped and unexpired; lacking proof, return `503`. Export/grade publish must not proceed without a valid permission decision; issue no jobs. Login must retain brute-force controls even when the central limiter fails. Mandatory audits need a durable outbox or operation rejection. Private reports never fall back to public buckets; retry within budget or return an error.

**Worker:** under revalidate-at-execution, jobs running post-revocation are rejected. If intentionally using independent bounded delegation, define strict scope, TTL, issuer, and revocation rules—never treat pre-revocation job creation as eternal authority.

**Positive tests:** teacher A exporting authorized course A when PDP is healthy creates one job; public catalog served from cache within `maxStaleAt` includes `degraded/asOf`. **Negative/fault tests:** teacher A requesting course B while breaker `OPEN`; repeated PDP `DENY`s keep breaker `CLOSED`; PDP timeout creates zero jobs; B's private cache requested by A; expired public cache; course turned private; audit sink failure during publish; Redis limiter failure under login flood; KMS/cert failures preserving verification; queue backlog honoring expiry; post-commit timeout avoiding duplicates; `HALF_OPEN` probes respecting concurrency caps; DB admin fallback blocked.

**Metrics:** breaker state/blocked calls; dependency timeouts/`5xx`; PDP `DENY` vs. `UNAVAILABLE`; p95 latency; retry attempts per operation; backlog age; stale cache usage; authz revocation lag; audit gaps; cross-tenant attempts; issued report URLs. **Trade-offs:** some sensitive actions return `503` during PDP outages; added operational overhead for quotas, caches, and chaos testing. **Residual risks:** approved revocation windows, regional replica drift, operations committed right before timeout, key compromise, and policy bugs.

## 42. Common Misconceptions

**"Circuit breakers keep the system succeeding."** They protect dependencies by shedding calls and often fail fast intentionally. Useful availability demands secure, accurate business outcomes.

**"Breaker `OPEN` means callers pass through via an alternate route."** `OPEN` means stop calling the dependency right now; it never means `ALLOW`.

**"`DENY` from the PDP is an error to retry."** Usually it is a valid policy outcome; retrying or counting it as broken triggers overload and false circuit trips.

**"When IdP fails, trust client-sent `X-User-Id`."** Unverified headers are not identities.

**"When PDP fails, `role=teacher` suffices for editing any grade sheet."** A generic role never replaces per-course/tenant/resource/state authorization.

**"Any cached data is safe to serve when origin fails."** Private records, permissions, reports, and newly restricted courses demand strict scoping and freshness.

**"Unexpired cache TTL proves permissions weren't revoked."** TTL alone ignores revocations, policy updates, and instructor assignment changes.

**"Every `429` and `403` is a dependency failure."** Check contracts; `403` is usually a policy verdict, and `429` is intentional admission control.

**"More retries always improve availability."** Unbounded retries spawn storms and duplicate side effects.

**"Timeouts prove the server did nothing."** Servers may have committed before responses dropped; use idempotency.

**"With a breaker, we don't need timeouts or bulkheads."** Each mechanism guards against a different failure mode.

**"`HALF_OPEN` probes can skip security checks."** Probes must never escalate privileges or corrupt live data.

**"One passing probe proves every shard and tenant is healthy."** Probes must represent the recovery scope; multi-probe rules and gradual ramp-up may be needed.

**"Service-mesh circuit breaking protects object-level authorization."** Meshes govern network traffic; use cases and data layers still enforce permissions.

**"HA replicas let us read/write anywhere."** Replicas lag, and uncoordinated failovers risk split-brain; enforce a clear consistency model.

**"When Redis rate limiting fails, disable all limits to keep logins working."** That opens brute-force/abuse windows; design sensitivity-aware fallbacks.

**"When KMS fails, save plaintext temporarily and encrypt later."** That leaks secrets and breaks policy; never lower protection levels.

**"When audit sink fails, drop audits and publish anyway."** Mandatory audits require durable outboxes or blocking the operation per contract.

**"Queues let us accept infinite jobs when workers stall."** Queues need capacity, storage, and age limits, plus job-level state and authorization checks.

## 43. Circuit Breaker and Secure Fallback Review Checklist

- [ ] Mapped all dependencies and hops including PDP, IdP, DB, broker, KMS, storage, cache, gateway, and workers?
- [ ] Defined SLOs, deadlines, timeouts, and overload priorities per operation?
- [ ] Distinguished raw service uptime from upholding security/integrity invariants?
- [ ] Defined `CLOSED/OPEN/HALF_OPEN` states, owners, and clear breaker scopes?
- [ ] Grounded sliding windows, min calls, and failure/slow thresholds in real measurements?
- [ ] Ensured error classifiers never count valid `DENY` as a PDP fault?
- [ ] Prevented schema/integrity-invalid responses from blindly counting as healthy?
- [ ] Ensured `OPEN` breakers return explicit unavailable errors without synthesizing `ALLOW`?
- [ ] Bounded `HALF_OPEN` probes and ensured probes hold zero elevated privileges?
- [ ] Addressed simultaneous probe storms across multiple replicas?
- [ ] Bounded contested resources via concurrency caps/bulkheads?
- [ ] Configured retries with budgets, jitter/backoff, deadlines, and transient vs. permanent classification?
- [ ] Ensured retries never downgrade TLS, skip cert checks, drop authz, or switch to admin tokens?
- [ ] Applied idempotency/business operation IDs to retriable write commands?
- [ ] Reconciled/verified post-commit timeouts rather than double-writing?
- [ ] Ensured load shedding/backpressure enforces quotas and grants zero new privileges?
- [ ] Used per-tenant quotas to stop single tenants from monopolizing shared capacity?
- [ ] Built a per-dependency, per-action secure fallback matrix?
- [ ] Restricted read fallbacks to verified public data with explicit scope, TTL, and provenance?
- [ ] Handled invalidation/expiry when resources change from public to private?
- [ ] Preserved actor/tenant/resource authorization across private caches per policy?
- [ ] Scoped cached `ALLOW` decisions by keys, policy versions, TTLs, and revocation rules?
- [ ] Kept PDP `DENY` and `UNAVAILABLE` distinct and both fail-secure?
- [ ] Kept issuer/audience/expiry/permission checks intact across IdP failovers/keys/tokens?
- [ ] Prevented grade edits/publishes/exports without valid authorization?
- [ ] Prevented private report downloads from falling back to public URLs on storage errors?
- [ ] Enforced actor/resource/tenant/expiry checks across job creation, queues, and workers?
- [ ] Bounded queue backlog, retries, DLQs, and retention?
- [ ] Preserved DB-committed events via outbox/retries during broker outages?
- [ ] Prevented KMS/secret outages from falling back to plaintext or hardcoded keys?
- [ ] Kept TLS/mTLS peer verification intact across failover regions/routes?
- [ ] Protected mandatory audits via durable paths or blocked operations?
- [ ] Separated debug logs and traces from security-critical audit guarantees?
- [ ] Prevented rate-limiter store outages from opening unlimited brute force or exports?
- [ ] Preserved tenant/IAM/policy consistency and split-brain protection on regional failover?
- [ ] Prevented stale DB read replicas from acting as authority for sensitive state/permissions?
- [ ] Emitted breaker metrics covering transitions, blocked calls, slow calls, and probes?
- [ ] Separated `DENY`, `UNAVAILABLE`, unauthorized attempts, and fallback usage in security metrics?
- [ ] Scrubbed tokens, cookies, private keys, and unneeded student grades from logs?
- [ ] Added positive good-path tests alongside negative tests using real cross-tenant resources?
- [ ] Executed risk-driven fault injection for PDP, DB, IdP, cache, broker, KMS, and audit?
- [ ] Tested `CLOSED -> OPEN -> HALF_OPEN -> CLOSED/OPEN` transitions?
- [ ] Tested concurrent `HALF_OPEN`, retry storms, and post-commit timeouts?
- [ ] Inspected DB/job/queue/storage/audit side effects on failure, not just HTTP status codes?
- [ ] Verified runtime tests exercise real datapaths, identities, and policies rather than mocks alone?
- [ ] Documented runbooks, canary/rollback plans, owners, ADRs, trade-offs, and residual risks?
- [ ] Established security review triggers whenever adding endpoints, dependencies, tenants, or fallbacks?

## 44. Key Takeaways

**Circuit breakers** protect systems from being dragged down by failing dependencies by **failing fast on repeated errors and probing recovery boundedly** across `CLOSED–OPEN–HALF_OPEN`. They collaborate with timeouts, retry budgets, backoff/jitter, bulkheads, load shedding, queues, and failover to preserve availability—yet **never make authorization decisions**. A **secure fallback** is an explicit business contract stating what can run degraded, with which data, for how long, and which invariants stay non-negotiable. Serving verified caches for **public content** can make sense; replaying stale `ALLOW`s forever, dropping mTLS, falling back to DB admins, opening public buckets, or skipping audits just to keep dashboards green is a design failure. Maintain **actor–action–resource–context**, tenant isolation, data integrity, key lifecycles, and idempotency across every path. Final verification must prove not only that breakers open and close properly, but that **zero unauthorized actions, data leaks, or duplicate side effects** occur when dependencies fail, overload, or recover.
