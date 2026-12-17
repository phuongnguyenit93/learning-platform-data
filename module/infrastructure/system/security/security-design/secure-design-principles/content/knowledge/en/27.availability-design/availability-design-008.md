# Graceful Degradation

## 1. What Is Graceful Degradation and Why Does It Matter to Secure Design?

**Graceful degradation** is a system's ability to continue delivering a **narrower yet explicitly defined set of capabilities** when resources, dependencies, or processing capacity shrink. Rather than letting every request fail together, hang indefinitely, or cascade into a wider outage, the architecture intentionally transitions into a permitted operating mode, communicates limits honestly, and restores normal service once conditions permit.

Consider a learning platform composed of Course API, Grade API, Recommendation Service, Search, Identity Provider (IdP), Policy Decision Point (PDP), databases, and a message broker:

- When **course recommendations** fail, learners still see their enrolled courses with personalized suggestions omitted.
- When **search** fails, the app displays learning history and a safely cached catalog rather than a blank home screen.
- When **grade writes** are unsafe, the API switches to **read-only mode** for records that remain authorized to serve.
- When the **PDP fails to return a decision** for editing grades, it must never be treated as `ALLOW`. Rejecting or deferring the sensitive action is true graceful degradation.
- When the **broker backs up**, secondary statistics updates can pause, yet the platform must never silently report "certificate issued" before durable persistence succeeds.

The core lesson is that **availability never means forcing every operation through at all costs**. Only behavior that upholds security invariants while keeping essential service running counts as controlled degradation.

### 1.1. Learning Objectives

After this lesson, learners can:

1. Distinguish graceful degradation from **resilience, failover, fail-open, fail-closed, fallback, and brownout**.
2. Classify execution paths into **critical**, **optional**, **read-only**, **deferred**, and **unavailable** based on risk.
3. Draw dependency graphs, locate trust boundaries, and choose degradation modes **per capability** rather than one switch for the whole platform.
4. Combine timeouts, deadlines, circuit breakers, bulkheads, rate limits, load shedding, and retry budgets harmoniously.
5. Design fallback caches/snapshots with explicit time bounds, provenance, scope, and permissions—never granting unauthorized access from stale data.
6. Preserve data integrity across queues, read-only modes, and asynchronous workflows.
7. Test outages, overloads, partial recoveries, retries, multi-tenant isolation, and side effects.
8. Define metrics, SLOs, runbooks, and measurable recovery gates.

This lesson belongs to the **Availability design** chapter of module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`, where **secure defaults, least privilege, defense in depth, and fail securely**, trust boundaries, and attack-surface reduction must be engineered from the start.

## 2. Controlled Degradation vs. Related Concepts

| Concept | Focus | Example | Pitfall to avoid |
|---|---|---|---|
| **Graceful degradation** | Keep safe subset of capabilities running at known reduced quality | Hide recommendations when recommender fails | Silently altering authorization rules. |
| **Fault tolerance** | Absorb faults while keeping behavior accurate and largely unchanged | Healthy replica picks up traffic | Unsynced replica treated as authoritative. |
| **Failover** | Switch to an alternate path/instance | DB primary -> promoted standby | Dual-primary writes or dropped permission checks. |
| **Fallback** | Pre-planned substitute behavior when primary path fails | Serve public catalog snapshot | Fallback lacking scope, TTL, or provenance. |
| **Brownout** | Deliberately shed optional features/load under high pressure | Turn off video previews, cut analytics | Disabling authentication "for UX." |
| **Load shedding** | Reject excess work to protect core capacity | Return `429/503` on low-priority endpoints | Retry storms worsening congestion. |
| **Fail securely** | Refuse unverified actions when safety conditions fail | PDP timeout -> block grade update | `allow_on_error=true`. |
| **Disaster recovery** | Restore after major loss or outage | Restore DB from verified backup | Treating restore as finished while data conflicts. |

### 2.1. Graceful Degradation Does Not Mean "Fallbacks Always Succeed"

A sensitive endpoint may degrade from **read/write** to **read-only**, or from "read private data" to "unavailable for private data" when permissions cannot be verified. **Controlled rejection of one capability** is the right outcome whenever sibling capabilities stay up and users are never misled into thinking an unexecuted action succeeded.

### 2.2. Never Confuse Availability with Integrity

Returning `200 OK` by skipping "grade must have reviewer approval" boosts green dashboard counters while breaking **integrity and authorization**. Availability SLOs must never reward false success.

### 2.3. Never Confuse Caches with Authoritative Sources

Cached data safe for rendering a course schedule may be too stale to prove a user is still assigned as that class's instructor. **Displaying older content** and **authorizing new mutations** are separate decisions.

## 3. Defining a "Minimum Viable Secure Service"

Before building fallbacks, engineering teams must ask: during degradation, **what must stay true**?

Illustrative learning-platform capability table:

| Capability | Purpose | Illustrative valid degraded behavior | Forbidden |
|---|---|---|---|
| Browse public catalog | Course discovery | Serve verified snapshot labeled as delayed | Rendering private data from a shared cache. |
| View enrolled courses | Personal learning | Read authorized replica if freshness policy permits | Skipping authn, mixing tenants. |
| View entitled lessons | Content consumption | Serve scoped cache while entitlement holds valid | Issuing signed URLs without entitlement checks. |
| Recommendations | Engagement | Omit widget / show non-sensitive defaults | Blocking whole page when recommender fails. |
| Record progress | Activity tracking | Durable queue, return `202 Pending` if guaranteed | Reporting "saved" from volatile in-memory queue. |
| Edit/grade scores | Sensitive mutation | Read-only or fail-safe error with retry guidance | Skipping policy/approval or writing off stale snapshots. |
| Issue certificates | Privileged action | Queue approved jobs as pending; halt signing if KMS fails | Signing with an unapproved spare key. |
| Mandatory transaction audits | Accountability/compliance | Refuse commit if durability contract fails | Claiming audit succeeded without persistence. |

This table is **illustrative policy**, not a universal prescription. Real products must specify freshness tolerances, synchronous vs. outbox audit obligations, and exact capability contracts.

### 3.1. Security Invariants That Never Degrade

> **AV-INV-01 — Permissions:** No subject may act outside current authorization on any resource, even when IdP/PDP fail.

> **AV-INV-02 — Tenant isolation:** No fallback, cache, or queue may ever serve tenant A's data to tenant B.

> **AV-INV-03 — State truthfulness:** Never report committed when effects are pending/unknown; never sign or publish off stale approvals.

> **AV-INV-04 — Keys and identity:** Never disable TLS/mTLS verification, substitute keys of another purpose, or fall back to broad-privilege service accounts.

> **AV-INV-05 — Resource bounds:** Never allow retries, queues, or telemetry to amplify load unboundedly and knock out peer tenants.

> **AV-INV-06 — Safe recovery:** When dependencies heal, reconcile idempotently with safe state transitions—never "replay everything blindly" causing duplicate effects.

## 4. Threat Model: Natural Faults and Adversarial Exploitation

Graceful degradation does not apply only to hardware failures. Adversaries can **intentionally induce overload** or target sloppy emergency modes.

| Scenario | Exploitable weakness | Security objective |
|---|---|---|
| API flood saturating upstream | Fallback disables rate limits or AuthN | Curb abuse without granting new permissions. |
| Selective PDP/IdP timeout | `default_allow` for "internal traffic" | Fail securely on protected actions. |
| Cache stale post-role revocation | Access continues past valid permissions | Bounded freshness and revocation semantics. |
| Broker backlog | Workers run expired jobs or double-replay | Job scope, expiry, idempotency. |
| DB replica lag | App reads outdated ownership/permissions | Replica qualification and stale-data policies. |
| Prolonged open circuit breaker | Users pushed onto hidden admin route | Restrict fallbacks strictly to reviewed paths. |
| Tenant A drives massive load | Tenant B loses pool/queue slots | Bulkheads and fairness/quotas. |
| Feature-flag abuse | Disables security checks or routes into privileged backends | Flags toggle **capabilities**, never invariants. |
| Metrics/logging DoS | Unbounded logs fill disk or block requests | Rate/capacity caps, redaction, audit durability. |
| Recovery thundering herd | Thousands reconnect/retry in unison | Jitter, admission control, progressive ramp-up. |

### 4.1. Failure Domain Taxonomy

- **Process/node:** crash, CPU/memory exhaustion, hung threads.
- **Dependencies:** database, IdP, PDP, broker, cache, KMS, object storage, CDN.
- **Network:** packet loss, slow DNS, zone isolation, broken TLS, asymmetric latency.
- **Control plane:** config server, secret/key registry, service discovery, feature flags.
- **Data:** corruption, lagging replicas, stale entitlements, failed migrations.
- **Human:** bad fallback config, botched deploys, runbooks invoking overly broad admin access.

### 4.2. Recording Design Assumptions

Example: "Catalog snapshot reads contain solely public data; max staleness 15 minutes. Without a trusted source -> return temporary unavailable. Grade writes are forbidden whenever policy or authoritative DB state cannot be verified."

**The 15-minute window is illustrative only.** Tune freshness to data sensitivity, risk tolerance, and live operations instead of copying constants blindly.

## 5. Dependency Graphs and Separating Capabilities by Criticality

A single UI page may call over ten backends. Making the entire page fail if any call fails turns every optional widget into a single point of failure.

```mermaid
flowchart TD
    CLIENT["Learner / browser"]
    GW["API Gateway / identity boundary"]
    CORE["Course API / core content"]
    AUTH["Identity + policy"]
    DB[("Primary / replica DB")]
    CACHE[("Scoped content cache")]
    REC["Recommendation / optional"]
    SEARCH["Search / optional"]
    MET["Analytics / optional"]
    GRADE["Grade write / critical integrity"]
    Q[("Durable outbox / broker")]

    CLIENT --> GW
    GW --> AUTH
    GW --> CORE
    CORE --> DB
    CORE --> CACHE
    GW -.->|"optional budget"| REC
    GW -.->|"optional budget"| SEARCH
    GW -.->|"best-effort"| MET
    GW --> GRADE
    GRADE --> AUTH
    GRADE --> DB
    GRADE --> Q
```

### 5.1. Specify "Hard", "Soft", and "Conditional" Dependencies

- **Hard dependency:** without it, the capability cannot uphold invariants. E.g., publishing grades requires a valid policy `ALLOW` and authoritative state/revision.
- **Soft dependency:** missing it can be skipped or handled via reviewed fallback. E.g., homepage recommendations.
- **Conditional dependency:** depends on data class/action. Public catalog reads may use snapshots; editing enrollments must not rely on catalog snapshots.

### 5.2. DFDs Must Mark Trust Boundaries

Across gateway, IdP, policy, DB, cache, broker, worker, and KMS, mark who verifies identity, who may mutate events, where private data resides, where tenants isolate, and **where side effects occur**. A fallback letting browsers fetch directly from object storage can bypass authorization even when the primary path is airtight.

### 5.3. Review Questions per Edge

1. On timeout, does the caller enforce a deadline or hang forever?
2. On partial responses, must prior work roll back?
3. Does the fallback carry trusted **identity, data scope, and expiry**?
4. Does any fallback write path bypass policy checks?
5. Who emits `success`, `pending`, `partial`, or `unavailable` states?
6. Across regional failover, do tenant boundaries and key permissions stay valid?

## 6. Degradation States Must Be Explicitly Defined

Model degradation per **capability** rather than relying on one coarse platform-wide switch.

```mermaid
stateDiagram-v2
    [*] --> NORMAL
    NORMAL --> DEGRADED_OPTIONAL: optional dependency unhealthy
    NORMAL --> READ_ONLY: write path cannot guarantee invariants
    NORMAL --> UNAVAILABLE: required identity/data authority unavailable
    DEGRADED_OPTIONAL --> NORMAL: validated recovery
    DEGRADED_OPTIONAL --> READ_ONLY: critical write path impaired
    READ_ONLY --> UNAVAILABLE: safe read authority lost
    READ_ONLY --> NORMAL: guarded recovery
    UNAVAILABLE --> READ_ONLY: safe read capability restored
    UNAVAILABLE --> NORMAL: full validation and rollout
```

Per-feature states:

| State | What stays true | User-facing behavior |
|---|---|---|
| `NORMAL` | Full security/auth/data invariants | Authorized reads and writes work. |
| `DEGRADED_OPTIONAL` | Normal invariants | Personalization hidden, search fallback, limit notices. |
| `READ_ONLY` | Serves only **authorized, sufficiently fresh** data | Reads allowed; mutations blocked/deferred. |
| `DEFERRED_WRITE` | Durable queue + authority/idempotency contract | Returns `202 Pending`, never claims committed. |
| `UNAVAILABLE` | Safety cannot be guaranteed for this capability | Clear error and next-step guidance. |

Not every feature supports every state. Key issuance, for instance, goes **`UNAVAILABLE`** when KMS fails rather than "signing temporarily with an arbitrary key."

### 6.1. State Transition Conditions

Trigger transitions using latency, error ratios, queue lag, replica freshness, breaker state, CPU, saturation, and policy availability. Apply **hysteresis** (distinct enter/exit thresholds) or stabilization windows to stop mode flapping. Never equate a single `200` healthcheck with full recovery.

### 6.2. Safety Precedence

Whenever UX recovery conflicts with unproven authorization/integrity conditions, **security invariants win**. Restoring optional UI widgets must never reopen write paths while transaction guards remain broken.

## 7. Fail Securely Is an Uncrossable Boundary

Certain dependencies act as **sources of permission or integrity proof**. When unavailable, the only safe fallback may be **refusing to run the action**.

| Failing dependency | Capability | Safe degradation | Dangerous fallback |
|---|---|---|---|
| IdP or verifier lacks trusted keys | Protected API | Reject/hold unverified requests | Trusting client `X-User-ID`. |
| PDP / relationship store | Edit grades / assign roles | No fresh `ALLOW` -> reject or defer per contract | `allow_on_error` for internal callers. |
| KMS Sign | Issue certificates | Pending/unavailable; reconcile ambiguous outcomes | Using another key or self-signing. |
| Authoritative Grade DB | Write grades | Read-only if safe reads exist | Writing to volatile cache and claiming committed. |
| Mandatory audit/outbox | Durable-audit transactions | Refuse commit or use guaranteed atomic outbox | Dropping audits and returning success. |
| Rate limiter | Abuse-prone public endpoint | Local bounded caps, load shed, or deny per policy | Opening unlimited traffic because Redis died. |
| Content cache | Purchased private content | Alternate authorized source or unavailable | Serving shared cross-tenant cache. |
| mTLS trust / secret registry | Privileged service-to-service | Reject unverified peers | Disabling certificate verification. |

### 7.1. When Is Cached `ALLOW` Permissible?

Some architectures allow **verified, unexpired `ALLOW` decisions** briefly during short outages—safe ONLY when cache keys bind subject, action, resource, tenant, context, policy version/expiry, and **revocation tolerances**. That is an **explicit policy**, never "if PDP errors then `ALLOW`."

For high-risk actions or instant-revocation needs, even short `ALLOW` caching may be unacceptable. Decide via risk assessment.

### 7.2. Security Controls Need High Availability Too

Engineer IdP, PDP, KMS, and trust registries with redundancy, bounded latency, capacity headroom, circuit breakers, and runbooks to avoid the false choice between "open permissions or total downtime." **Fail securely never excuses neglecting security-dependency availability.**

## 8. End-to-End Deadlines and Timeout Budgets

Multi-hop requests require a **shared total time budget** instead of letting each service wait tens of seconds and multiply latency.

Suppose an illustrative screen SLA is 1,200 ms:

| Component | Illustrative budget | Role |
|---|---|---|
| Gateway + AuthN | 100 ms | Verified identity. |
| Core Course API | 400 ms | Essential content. |
| Policy/entitlement checks | 200 ms | Permissions; never skipped on timeout. |
| Optional recommendations | 150 ms | Dropped past deadline. |
| Serialization/network overhead | 150 ms | Response delivery. |
| Headroom | 200 ms | Jitter and fallback margin. |

**Numbers are illustrative** and exclude parallel call overlap; derive actual budgets from critical-path tracing rather than adding parallel hop caps mechanically.

### 8.1. Deadline Propagation

```python
# Pseudocode: do not deploy verbatim as production middleware.
def handle_dashboard(request, deadline):
    principal = verify_identity(request, deadline=deadline)

    courses = load_authorized_courses(
        principal,
        deadline=deadline.child(max_ms=500)
    )

    recommendations = optional_call(
        lambda: fetch_recommendations(principal),
        deadline=deadline.child(max_ms=150),
        fallback=[]
    )

    return compose_view(
        courses=courses,
        recommendations=recommendations,
        personalization_available=bool(recommendations)
    )
```

**Condition:** if `load_authorized_courses` cannot verify permissions or expires, omit private courses. `optional_call` applies solely to reviewed optional data—never wrap authorization in `catch Exception -> []`.

### 8.2. Cancellation and Resources

Propagate cancellation downstream when caller deadlines expire so wasted expensive work stops aggravating outages. Remember that **cancellation never auto-rolls back committed side effects**; mutations require idempotency and explicit state.

### 8.3. Timeouts Do Not Prove the Service Died

Timeouts frequently happen **after server-side commit**. Never blind-retry non-idempotent mutations; supply idempotency keys and status queries for uncertain results.

## 9. Retry Budgets: When Do Retries Help vs. Trigger Storms?

Retries help on **transient** failures when operations are idempotent (or carry idempotency contracts) and budget remains. Unconditional retries amplify load: 3 retries across 4 layers hit up to **81** worst-case calls.

### 9.1. Controlled Retry Rules

- Retry at **one intentional layer**, avoiding stacked retries across gateway, service, and SDK.
- Enforce an **overall deadline**, max attempts, and retry token budgets.
- Apply **exponential backoff with jitter** to desynchronize callers.
- Retry only recoverable protocol errors; never retry `401`, `403`, or permanent validation errors.
- Attach **scoped idempotency keys** to mutations and inspect outcomes after ambiguous failures.
- Honor contractual `Retry-After` headers while still capping client waits.
- When downstreams overload, **shed/reduce traffic** instead of pounding harder to "save availability."

### 9.2. Pseudocode Example

```python
def call_with_budget(op, deadline, retry_policy):
    for attempt in range(retry_policy.max_attempts):
        if deadline.remaining_ms() <= retry_policy.min_remaining_ms:
            raise Unavailable()

        try:
            return op(deadline=deadline)
        except TransientFailure as err:
            if not retry_policy.retry_budget_available():
                raise Unavailable() from err
            if attempt + 1 == retry_policy.max_attempts:
                raise Unavailable() from err
            sleep_jittered_backoff(attempt, deadline)

    raise Unavailable()
```

Pseudocode: ensure `sleep_jittered_backoff` never overshoots `deadline` and separate transient errors from policy `DENY`. Async workers also need DLQs, expiry, and replay/authority verification.

### 9.3. Never Assume Idempotency from HTTP Method Alone

HTTP `GET` ought to have no business side effects, yet buggy implementations exist. `POST` can be retry-safe when backed by atomic idempotency keys and deduplication. **Verify through testing**, never guess from verbs.

## 10. Circuit Breakers: Cutting Failure Cascades Without Breaking Security Invariants

**Circuit breakers** monitor downstream failures/latency and trip open to shield threads, sockets, and latency budgets.

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: failure threshold exceeded
    OPEN --> HALF_OPEN: cooldown / probe budget
    HALF_OPEN --> CLOSED: stable probe success
    HALF_OPEN --> OPEN: probe failure
```

- **CLOSED:** forwards requests normally.
- **OPEN:** fast-fails/serves fallback without flooding the dependency.
- **HALF_OPEN:** admits bounded probes to confirm recovery.

### 10.1. Scope Breakers Appropriately

A breaker on the optional Recommendation Service can return `recommendations=[]`. A PDP breaker must never convert into `ALLOW` on mutations; return unavailable or evaluate policy-approved cached decisions.

### 10.2. Avoid Overly Broad Global Breakers

One bad tenant/endpoint can trip a global breaker and block every other tenant. Scope by **dependency, operation, region, tenant, or traffic class**, balancing cardinality against blast containment.

### 10.3. Hysteresis and Probes

Tune open/close thresholds to prevent flapping; cap probes to avoid thundering herds. Ramp traffic gradually after closing instead of dumping the full backlog simultaneously.

### 10.4. Never Replace Deadlines with Breakers

Breakers decide whether to place a call; timeouts/deadlines bound **how long each call may wait**. Pair both with retry budgets and concurrency caps.

## 11. Bulkheads: Isolating Resources so Faults Stay Local

**Bulkhead isolation** partitions pools, quotas, and queues so one saturated workload cannot starve the rest.

Examples:

- Separate pool for **Grade writes** vs. **Recommendations**.
- Separate worker queues for **Certificate Issuance** vs. **Email notifications**.
- Per-tenant rate/concurrency quotas so A cannot block B's learning.
- Separate DB pool for long reports vs. fast interactive queries.
- CPU and memory limits on background exports/analytics.

### 11.1. Illustrative Capacity Budget

Suppose the app caps total concurrency at 100 operations (illustrative):

| Traffic class | Reserved / illustrative max budget | Degradation under overload |
|---|---|---|
| Authentication / core reads | 35 | Shed optional features first; keep authz intact. |
| Grade mutations | 20 | Admission control, clear error responses. |
| Progress sync | 15 | Bounded durable queue if policy allows. |
| Reports | 15 | Slow/defer jobs; never drain other pools. |
| Recommendations / analytics | 15 | Throttle/disable as saturation climbs. |

Quotas need not sum strictly to 100 without flexibility; borrowing with hard caps may fit if reclamation is safe. The goal is **preventing starvation**, not optimizing toy numbers.

### 11.2. Isolate by Both Tenant and Data Class

Shared caches, pools, or queues risk cross-tenant leakage if fallbacks drop tenant context. **Capacity isolation and permission isolation** are distinct layers: separate pools still require object/tenant authorization.

## 12. Backpressure, Rate Limiting, and Load Shedding

An overloaded API must **decline extra work early** instead of buffering an infinite queue until OOM. Backpressure tells callers to slow down; load shedding drops excess load past capacity.

### 12.1. Options

| Scenario | Possible response | Guarantees to preserve |
|---|---|---|
| Excess public traffic | `429` + retry guidance | Never drop AuthN/abuse controls elsewhere. |
| Service overload | `503` + bounded `Retry-After` per contract | Never report fake success. |
| Recommendation CPU spike | Brownout/disable personalization | Core learning stays unblocked. |
| Deep broker backlog | Pause producers / defer jobs / bounded queues | Never drop durably ACKed jobs. |
| Export worker saturation | Per-tenant admission + concurrency caps | Never escalate to superuser executors. |
| Tracing/logging spike | Bounded labels / log sampling | Mandatory audits keep durability guarantees. |

### 12.2. Bounded Queues Are a Security Design Element

Unbounded queues turn short outages into full disks, OOMs, or hours of stale expired jobs. Cap **queue count/bytes, age, tenant quotas, priority classes, and rejection semantics**. Stop returning `202 Pending` the moment durable storage capacity runs out.

### 12.3. Measure Fairness

When shedding traffic classes, inspect whether large tenants, anonymous users, or admins starve peers. Priority policies are fine when **explicitly approved** rather than "whoever floods fastest wins."

## 13. Caches and Stale-While-Revalidate: Conditionally Safe

Caches aid graceful degradation, provided you separate **public content**, **entitled content**, and **authority/write-decision data**.

### 13.1. Decision Framework

| Content | Tolerates staleness in outage? | Conditions |
|---|---|---|
| Public catalog | Possibly | Verified snapshot, TTL/max-stale, source, visible label. |
| Public lesson images | Possibly | Content integrity and cache policy. |
| Paid / private lessons | Tightly conditional | Entitlement/tenant scope and revocation checks; never public CDN cache. |
| Personal grades | Usually very restricted | Freshness, privacy, and provable user authorization. |
| Teacher-of-class assignment | Never auto-treat stale as live permission | Explicit policy freshness/revocation rules. |
| KMS key status or approvals | Never treat stale as default authority | Live trust/security policy and current scope. |

### 13.2. Data Staleness Differs from Permission Staleness

A 2-minute-old `lesson-title` is minor UX lag. A 2-minute-old `teacher_is_authorized=true` lets a revoked teacher alter grades. Enforce **two separate TTLs/controls** rather than copying content max-stale onto AuthZ decisions.

### 13.3. Cache Keys and Tenant Isolation

Private data caches require keys/partitions capturing **subject, tenant, resource, visibility/permission class, and revision**, plus invalidation hooks. Caching `GET /grade/42` purely by URL path risks serving user A's grades to B. For ultra-sensitive data, prefer `Cache-Control: no-store` and skip shared caches entirely.

### 13.4. Be Transparent About Stale Data

Include `data_as_of`, "data may be delayed" notices, or clear read-only indicators. **Never set `fresh=true` or claim "up to date" without verifying origin.**

### 13.5. Cache Invalidation Upon Recovery

When primary recovers, stale replicas or caches can serve outdated versions. Design revalidation, version watermarks, controlled cache warming, and overwrite guards so old snapshots never clobber fresh writes.

## 14. Read-Only Mode: Restricting Writes While Preserving Safe Reads

When write paths or audit durability break, **read-only mode** lets users keep viewing authorized records. Read-only never justifies skipping authentication "because nothing writes."

### 14.1. Mandatory Conditions

- Callers remain authenticated (or anonymous only for genuinely public resources).
- Read sources are trusted replicas/snapshots matching tenant scope and permissions.
- Data satisfies **freshness/staleness bounds** matching sensitivity.
- Zero `GET` endpoints perform hidden state mutations.
- Responses state unavailable/degraded clearly whenever fresher data is required.
- Signed download URLs are withheld if entitlements cannot be verified.
- Audits/logging follow policy even in read-only mode.

### 14.2. Capability Separation Example

```python
# Pseudocode: authorization remains mandatory for private data.
def get_private_grade(actor, grade_id, health):
    resource = verified_scoped_read_model.load(grade_id, actor.tenant)
    if resource is None:
        raise NotFound()

    if not policy.has_valid_allow(actor, "grade:read", resource):
        raise Forbidden()

    if health.primary_unavailable and not freshness_ok(resource):
        raise Unavailable("Grade data not currently safe to serve")

    return public_grade_view_for_actor(actor, resource)

def update_grade(actor, command, health):
    if not health.authoritative_write_path_safe:
        raise Unavailable("Grade edits temporarily disabled")
    return authorize_and_commit_grade_update(actor, command)
```

**Limitation:** `policy.has_valid_allow` requires a valid, fresh entitlement source. Read models still hold private data; block reads whenever permissions cannot be proven.

### 14.3. Read-Only Need Not Freeze the Entire Platform

You can lock Grade Service writes while Course Progress keeps writing via a separate durable path. **Per-capability granularity** preserves a minimum viable secure service.

## 15. Deferred Writes and Queues: `202 Pending` Is Not `COMMITTED`

When write downstreams fail temporarily, requests may enter durable queues/outboxes **provided** durable storage, bounded backlogs, idempotency, and authority guarantees hold.

### 15.1. Distinct States to Track

```text
REJECTED:   system declined responsibility
ACCEPTED:   command durably persisted per contract
PENDING:    awaiting execution / no final outcome yet
COMMITTED:  effect verified committed
FAILED:     terminal failure confirmed
UNKNOWN:    external side-effect outcome needs reconciliation
```

Never return `200 Updated` or email "completed" after pushing solely into volatile RAM.

### 15.2. Authorized Job-Creation Pseudocode

```python
def request_export(actor, resource, db, outbox):
    decision = policy.evaluate(actor, "reports:request", resource)
    if decision != "ALLOW":
        raise Forbidden()

    job = build_scoped_job(
        actor=actor,
        tenant=resource.tenant_id,
        resource_ref=resource.id,
        action="reports:export",
        expiry=bounded_job_expiry(),
        idempotency_key=validated_request_key(),
    )

    with db.transaction() as tx:
        tx.insert_unique_job(job)
        tx.insert_outbox_event(job.id, event_type="ExportRequested")

    return Accepted(job_id=job.id, state="PENDING")
```

Internal transactions help only when **job and outbox share the same durable transaction**. Never claim Kafka publish + DB commit are atomic without an outbox relay and reconciliation.

### 15.3. Worker Execution

Workers authenticate their workload, load the authoritative job, verify scope/tenant/revision/expiry/cancellation per policy, and run under least privilege. A queue header saying `approved=true` never counts as permission proof. Replays/duplicates must remain strictly idempotent.

### 15.4. What If the Queue Fails Too?

If **durable enqueueing** fails, return `503`/error or explicitly decline acceptance—never fake `ACCEPTED`. If the job persisted yet the broker rejects relay, the outbox retains it for bounded retry.

## 16. Fallbacks Require Explicit Contracts, Not Catch-All Blocks

Every trustworthy fallback specifies:

- **Trigger:** timeout, open breaker, overload, replica lag, feature flag, or probe failure.
- **Scope:** impacted capabilities, actions, tenants, resources, or regions.
- **Source:** where fallback data originates, who writes it, trust level, and freshness.
- **Allowed effect:** read-only, public sample, durable queue, or deny.
- **Lifetime:** max-stale, TTL, expiry, cooldown, and exit conditions.
- **Security invariants:** AuthN/AuthZ, tenant isolation, auditing, data integrity, TLS, and IAM kept intact.
- **User outcome:** status codes, `data_as_of`, `pending`, UX warnings, retry advice.
- **Evidence:** metrics, audits, negative tests, and named owner.

### 16.1. Design-Doc YAML Contract Example

```yaml
capability: course-recommendations
failure_trigger: recommender_timeout_or_breaker_open
fallback_behavior: omit_optional_widget
requires_user_permission: false
shared_cache_only_public_data: true
max_user_visible_staleness: not_applicable
response_semantics: core_page_succeeds_with_degraded_notice
owner: learning-experience-team
security_invariants:
  - no_private_data_leak
  - no_bypass_of_core_content_authorization
tests:
  - recommender_timeout_does_not_block_course_list
  - user_a_data_never_returned_to_user_b
```

This is a **decision-record template**, not module runtime config. Private-grade endpoints forbid this fallback; base every rule on capability security objectives.

### 16.2. Test Fallbacks Like Production Code

Fallbacks execute rarely, easily miss policy/metrics/tracing updates, and break silently during refactors. Every data-returning or state-changing fallback needs **permission and failure tests** matching the main path.

## 17. Brownouts and Priority-Based Feature Shedding

**Brownout** intentionally dials down or disables non-essential features to protect capacity for vital journeys—often triggered by heavy load rather than complete dependency failure.

### 17.1. Illustrative Priority Tiers

| Priority | Examples | Under overload |
|---|---|---|
| **P0 – Security invariants** | Token/peer verification, tenant isolation, approval guards | **Never skipped**; reject protected actions if unprovable. |
| **P1 – Core learning** | Reading entitled lessons, durable progress writes | Protect capacity; use reviewed safe modes. |
| **P2 – User assistance** | Search, non-urgent reports | Throttle concurrency, defer, or trim results. |
| **P3 – Polish/optimization** | Recommendations, previews, realtime analytics | Shed/disable first to save capacity. |

**P0 does not mean highest traffic volume**: security checks gate entry to every higher tier. Whenever P0 cannot execute, `DENY`/`UNAVAILABLE` is the right answer.

### 17.2. "Optional for UI" Differs from "Optional for Business Integrity"

Never drop mandatory audits, price checks, enrollment/tenant checks, or signed-approval verification by labeling them "optional." Classify dependencies by **security objective and data lifecycle**, not UI layout.

### 17.3. Actually Stop Calling Shed Dependencies

When disabling recommendations, the backend must **stop invoking the dependency** or curb volume; hiding the UI widget client-side while the server keeps calling saves nothing.

## 18. Authentication and Authorization Under Degradation

Identity and policy are **security-critical dependencies**. The engineering question is never "how do we skip AuthN/AuthZ for speed," but "what safe service tier remains valid when identity/policy sources degrade?"

### 18.1. Distinct Situations

| Situation | Interpretation | Safe behavior |
|---|---|---|
| Token verifiable offline with valid trusted key | Identity proven per profile, yet permissions may need fresh checks | Allow identity for policy-permitted actions while enforcing permissions. |
| JWKS/IdP unreachable with no trusted key cached | Zero proof for that token | Never trust decoded claims; reject / temporarily unavailable. |
| Server-verified session while PDP is down | AuthN PASS, AuthZ unproven | Block new protected mutations; keep public/optional features running. |
| Unexpired cached `ALLOW` for exact subject/action/resource | Usable only if **policy permits and fits revocation bounds** | Cap lifespan/scope; audit degraded decision. |
| Expired cached `ALLOW` or missing tenant scope | Untrustworthy decision | Never grant access. |
| Workload mTLS peer unverified | Caller service identity uncertain | Never trust `X-Internal: true` or private IPs instead. |
| Private content entitlement unverifiable | Data leak risk | Issue no new signed URLs or unscoped private caches. |

### 18.2. User Permissions vs. Workload Permissions

An HTTP call authenticates a teacher, then triggers a Report Worker via workload identity. When the PDP fails, never substitute an "admin" job shortcut. Workers execute only pre-approved jobs bound to **authority, scope, expiry, and state**.

### 18.3. Time Sensitivity

A cached `ALLOW` may sit inside TTL while the user's role was just revoked. Define **maximum revocation propagation lag** and require fresh live verification for sensitive actions. Never assume a long `JWT exp` means permissions stayed static.

### 18.4. Identity-Based Rate Limiters

When central Redis rate limiters fail, **bounded local limiters** can protect eligible endpoints—never unlimited traffic. Financial or high-privilege admissions may pause temporarily. Test fairness across token, IP, and tenant changes.

## 19. Integrity and Consistency in Degraded Modes

Graceful degradation must keep **success responses truthful to real effects**.

### 19.1. Equivalences to Reject

```text
Command validated            != Authorized to execute
Authorized to execute        != Durably enqueued
Durably enqueued             != Committed
HTTP timeout                 != Not committed
Cached record exists         != Currently authoritative
Signature generated          != Business approval valid
Replica reachable            != Replica sufficiently fresh
```

A system reporting "all green" by returning `200` without updating state delivers **false availability**.

### 19.2. Avoiding Dual-Write Inconsistency

If an API updates a DB and publishes to a broker separately, crashes between them leave inconsistent state. **Transactional outboxes** commit state and events in one local transaction before relaying with retries/idempotency. Still, outboxes alone do not guarantee end-to-end exactly-once; consumers must deduplicate.

### 19.3. Ambiguous State After Timeouts

KMS signing, uploads, or payment calls may finish right before client timeouts. Blind retries cause duplicates. Use operation IDs, status queries/reconciliation, and idempotency keys; report `UNKNOWN/PENDING` until verified.

### 19.4. Write-Path TOCTOU

Even if policy returned `ALLOW` and a grade was `OPEN`, its status can shift to `LOCKED` before commit. Enforce conditional writes/version guards:

```sql
-- Pseudocode: permission/tenant verified via authoritative source.
UPDATE grades
SET score = :new_score,
    version = version + 1
WHERE id = :grade_id
  AND tenant_id = :verified_tenant
  AND status = 'OPEN'
  AND version = :expected_version;
```

Check affected row counts before committing. This query **does not verify teacher-of-class relationships** stored in another service; preserve policy freshness/consistency there too.

## 20. Multi-Tenant Availability and Security Isolation

Tenant A's outage must never steal tenant B's capacity or disclose A's data to B. Separate **two isolation dimensions**:

1. **Capacity isolation:** quotas, queues, concurrency/pools, breakers/priorities, rate limits.
2. **Security/data isolation:** authentication, tenant-bound authz, scoped caches/DBs, encryption/keys, signed URLs.

### 20.1. Common Cross-Tenant Cascade Traps

- Tenant A fills a shared queue with exports, stalling B.
- Tenant A floods invalid tokens, exhausting shared verifier CPU.
- A URL-keyed fallback cache serves A's records to student B.
- Tenant config service fails and app falls back to `default_tenant=A`.
- A single global circuit breaker opens on one tenant's bad shard.
- Regional failover alters routing without verifying **tenant residency/authorization**.

### 20.2. Sample Capacity Policy

```text
Global admitted work <= global safe capacity
Tenant A admitted work <= per-tenant quota A
Tenant B admitted work <= per-tenant quota B
Priority P3 work is shed before P1 core learning
P0 authorization checks are never skipped
Shared resource exhaustion returns bounded errors
```

Dynamic quotas and borrowing are allowed, yet always enforce **hard ceilings** so no caller consumes the entire platform. Never insert unverified client strings into rate-limit keys.

### 20.3. Measuring Fairness

Monitor saturation, queue lag, `429/503` rates, and success per tenant/traffic class with appropriate metric privacy. Clean global p95 numbers easily hide single-tenant starvation.

## 21. Feature Flags, Kill Switches, and Control-Plane Security

Feature flags rapidly enable read-only modes, kill recommendations, or throttle concurrency. Remember that **flag systems are control planes** and prime abuse targets.

### 21.1. Safe Flag Controls

- Toggle optional widgets or personalization.
- Cap request admission, concurrency, and sampling rates.
- Activate reviewed safe cache policies / age thresholds.
- Disable **scoped capabilities** like report generation in one region.
- Drive canary rollouts and progressive recovery.

### 21.2. Controls Flags Must NEVER Disable Freely

- Token signature, issuer, or audience verification.
- Tenant/object authorization and reviewer approvals.
- TLS/mTLS certificate verification.
- KMS key-purpose and signing permissions.
- Mandatory audit durability on critical transactions.
- Private-data encryption or server-side integrity constraints.

If extreme emergencies ever permit overriding policy, implement a dedicated **break-glass workflow with separate authority, scope/expiry, separation of duties, and auditing**—never a flag like `DISABLE_AUTH=true`.

### 21.3. Flag Config During Control-Plane Outages

Specify whether **last-known-good config** remains usable, for how long, whether it may alter security-sensitive rules, and how integrity is verified. When fresh config cannot be validated, never default to "enable everything."

### 21.4. Safe Automated Recovery

Moving `degraded -> normal` needs **hysteresis, verified authority, and canaries**. A write path lacking DB/approval integrity must never reopen simply because the optional recommender came back online.

## 22. Recovery: Restoring Features Without Causing a Second Outage

Upon dependency recovery, queued backlogs and waiting callers often exceed normal load. **Recovery is its own high-risk phase.**

### 22.1. Post-Outage Hazards

- **Thundering herd:** thousands retry simultaneously once healthchecks flip green.
- **Queue replay:** stale, cancelled, or expired jobs execute late.
- **Cache stampede:** waves of requests invalidate/recompute keys together.
- **Stale overwrites:** outdated replica/batch snapshots overwrite newer commits.
- **Token/key rotation drift:** old keys or stale permissions persist in one zone.
- **Circuit-breaker flapping:** unstable probes oscillate `OPEN`/`CLOSED`.
- **Split-brain:** dual regions accept conflicting writes before leader resolution.

### 22.2. Controlled Recovery Workflow

1. Verify **identity/trust/policy**, schemas, and authoritative write state are safe.
2. Ramp capacity gradually instead of dumping the full backlog.
3. Bound workers, requests, and retries; prioritize unexpired jobs.
4. Revalidate jobs, tenants, actions, approvals, and revisions pre-effect where required.
5. Enforce idempotency/deduplication and reconcile ambiguous outcomes pre-retry.
6. Reconcile DB vs. outbox vs. files/KMS; never declare "100% recovered" unverified.
7. Warm caches strictly within tenant/security scope and verify invalidation.
8. Watch latency, errors, saturation, queue lag, invalid decisions, and unauthorized side effects.
9. Transition to `NORMAL` only when all exit criteria hold.

### 22.3. Never Substitute a Readiness Probe for Full Verification

Readiness probes show an instance passes configured checks; they do not validate end-to-end business workflows, tenant routing, KMS permissions, or backlog reconciliation. Combine **capability-level health** with synthetic canary checks.

## 23. Metrics, SLOs, and Signs of Successful Degradation

SLOs should capture **user outcomes and safety invariants**, not merely "HTTP 2xx" or "pod running."

| Metric | Meaning | Warning sign |
|---|---|---|
| **Core capability availability** | Share of valid requests succeeding per contract | `200` with wrong data miscounted as success. |
| **Degraded mode duration** | Time spent in read-only/optional-off/unavailable | Prolonged modes or constant flapping. |
| **Fallback hit rate by reason** | Over-reliance on fallback paths | Unreviewed fallback becomes permanent default. |
| **p50/p95/p99 latency** | User experience and saturation | Optional dependencies dragging down critical paths. |
| **Error rates by dependency** | Separates timeouts, overload, and security denials | One generic error code hiding root causes. |
| **Timeout budget exhaustion** | Whether deadlines/cancellations actually fire | Work continuing past client cancellation. |
| **Circuit state / probes** | Breaker `OPEN`/`HALF_OPEN`/`CLOSED` transitions | Flapping or probe-induced overloads. |
| **Retry amplification factor** | Downstream calls per logical request | Retry storms and multiplying load. |
| **Queue depth / age / drop rate** | Backlog and durable acceptance health | Returning `202` despite insufficient queue room. |
| **Idempotency conflicts / duplicates** | Replays, redeliveries, multi-worker races | Same job producing duplicate effects. |
| **Replica lag / `data_as_of`** | Read freshness | Serving stale data labeled as live. |
| **Per-tenant fairness** | Tenant A not starving B | Cross-tenant saturation. |
| **AuthN/AuthZ failures while degraded** | Proves policy/identity did not fail open | Sudden suspicious `ALLOW` spikes on internal routes. |
| **Unauthorized side-effect count** | DB/KMS/queue/integrity breaches | Far more critical than raw `5xx` counts. |
| **Recovery ramp & requeue rate** | Stability post-outage | Thundering herds / stale backlog replays. |
| **Audit durability lag** | Mandatory logs/outbox consistency | Reporting completed while audits lag or drop. |

### 23.1. Error Budgets vs. Degradation Budgets

**Error budgets** track permissible SLO misses over a window. **Degradation budgets** govern internal policies: how long stale catalogs may serve, how many pending requests may queue, or max backlog per tenant. Never spend error budget to excuse **security invariant violations**.

### 23.2. Categorizing Outcomes Accurately

```text
Core request outcomes:
  COMPLETED_VERIFIED
  COMPLETED_DEGRADED_ACCEPTABLE
  ACCEPTED_PENDING_DURABLE
  REJECTED_BY_SECURITY_POLICY
  TEMPORARILY_UNAVAILABLE
  CONFLICT_OR_UNKNOWN_REQUIRES_RECONCILIATION
```

An accurate `REJECTED_BY_SECURITY_POLICY` means **the system is working properly**, unlike a `503` availability fault. Dashboards must track outcomes by **valid eligibility, authorized expectations, and domain semantics**.

### 23.3. Observability Without Data Leaks

Never log full `Authorization` headers, session cookies, tenant secrets, student grades, or raw webhook bodies while debugging outages. Bound cardinality on request IDs/baggage, sample safely, and protect mandatory audits on dedicated durable channels.

## 24. Case Study: Multi-Tenant Learning Platform During Peak Hours

### 24.1. Context

A multi-school platform includes:

- **Gateway** validating users/sessions and routing.
- **Course API** serving lessons and schedules.
- **Grade API** recording scores and exporting reports.
- **Enrollment/PDP** evaluating student–class–instructor relationships.
- **Recommender/Search** acting as optional homepage dependencies.
- **Primary DB + read replica + scoped cache** storing state.
- **Progress Collector / outbox / broker / worker** syncing progress.
- **Certificate Issuer / KMS** issuing approved certificates.
- **Logging/metrics** supporting diagnostics and alerts.

```mermaid
flowchart TB
    U["Learner / Teacher"]
    G["Gateway: AuthN + admission"]
    C["Course API: core reads"]
    P["Policy/Enrollment authority"]
    D[("Primary DB")]
    R[("Scoped replica/cache")]
    O["Recommendations/Search optional"]
    GR["Grade API: write guard"]
    OB[("Durable outbox / broker")]
    W["Progress/Report Worker"]
    I["Certificate Issuer"]
    K["KMS Sign"]
    M[("Metrics/audit")]

    U --> G
    G --> C
    C --> P
    C --> R
    G -.-> O
    G --> GR
    GR --> P
    GR --> D
    GR --> OB --> W
    W -->|"scoped effects"| D
    W -->|"approved job"| I --> K
    G -.-> M
    GR -.-> M
```

### 24.2. Cascading Incidents

1. Back-to-school campaign drives traffic multiples above baseline.
2. Recommendation Service stalls, pushing homepage requests to timeout.
3. Primary Grade DB fails over; read replica stays up with climbing replication lag.
4. Shared Redis (serving both cache and rate limits) runs out of memory.
5. Broker backlog swells as workers fall behind.
6. Regional PDP slows down; `grades:edit` requests lack `ALLOW`.
7. During failover, clients retry simultaneously.
8. Legacy flag `skip_auth_during_incident` surfaces in config.
9. Expired certificate-issuance jobs still sit in the queue.

### 24.3. Naive Designs That Break Security

- Failing the whole homepage when recommendations time out.
- Infinite gateway retries multiplying downstream calls.
- Disabling rate limiting completely on Redis errors.
- Grade API reading stale permission cache and permitting cross-tenant edits.
- Serving stale replica grades labeled as live authoritative records.
- Progress API returning `200 SAVED` even though broker publish failed.
- Workers running old jobs without checking expiry or revisions.
- Certificate Issuer switching to a fallback key when KMS denies permission.
- Operators toggling `skip_auth` to "preserve uptime."

### 24.4. Proposed Degradation Architecture

| Fault | Core capabilities kept up | Capabilities curtailed | Security invariant |
|---|---|---|---|
| Recommender slow | Learning pages and catalog | Omit recommendations | AuthN and tenant data untouched. |
| Search fails | Enrolled course list via authorized alternate source | Temporarily disable advanced search | Zero out-of-scope leakage. |
| Primary DB down | Authorized reads off **fresh-enough** replicas/snapshots | Grade writes temporarily unavailable | Zero unauthorized reads/writes. |
| PDP slow | Public catalog, verified authorized reads | Unverified protected mutations rejected | Never fail-open. |
| Redis rate limiter fails | Bounded local admission or high-risk rejection | Lower concurrency caps | Never open unlimited requests. |
| Broker backlog | Accept jobs only while durable room remains | Defer/throttle exports and analytics | Never claim committed while pending. |
| KMS errors | Authorized courses and study data stay up | Certificate issuance pending/unavailable | Never sign with wrong-purpose keys. |
| Recovery thundering herd | Bounded P1 traffic ramp-up | Continue shedding P3 | Zero duplicates / cross-tenant leaks. |

### 24.5. Nuance: Two Success Tiers on the Dashboard

The homepage can render **accurate, authorized courses** while omitting recommendations: `COMPLETED_DEGRADED_ACCEPTABLE`. Yet if it fails to check private-course permissions and renders another user's course titles, that is a **data breach**, not degraded success.

### 24.6. Decision on Learning Progress

When progress saves asynchronously, use durable outboxes/queues, operation IDs, and `202 PENDING`. Without guaranteed durability, return a retriable error—never fake "synced." UIs may display **unsynced local progress** only if clearly labeled and excluded from authoritative completion or certificate eligibility.

## 25. Incident Runbook: Who Switches Modes, Who Approves Recovery?

Strong runbooks are authored **pre-incident**, preventing rushed mistakes under pressure.

### 25.1. Recommendation Service Incident

**Trigger:** p99 latency or timeout rate breaches approved threshold.

**Action:** trip circuit breaker and shut off optional widget server-side; continue serving authenticated core reads. Cap probes and watch upstream saturation.

**Recovery:** once stable across sustained intervals and sample probes, ramp gradually while watching overall p95/p99. Requires no elevated business permissions.

### 25.2. Policy Service Incident

**Trigger:** PDP/relationship store unresponsive or untrustworthy decisions.

**Action:** protected writes lacking `ALLOW` must deny or return temporarily unavailable. Use cached decisions strictly within **security-owner-approved scopes and TTLs**. Policy-free public catalog continues.

**Recovery:** verify policy versions and relationship freshness, canary mutations, track denials and side effects; **never enable skip-auth**.

### 25.3. Primary DB Incident

**Trigger:** lost write commits and/or leader failover.

**Action:** lock write capabilities or shift traffic to a verified healthy primary per failover protocol. Read replicas serve only if tenant, auth, and freshness requirements pass.

**Recovery:** confirm leader authority, schema, replication health, write safety, and read-after-write guarantees; re-enable writes incrementally.

### 25.4. Broker Incident

**Trigger:** queue depth/age/capacity breaches bounds or durable ACKs fail.

**Action:** restrict new job admissions, throttle optional producers; outbox writes may continue within DB bounds. Never emit `202` without durable storage. Enforce DLQ TTLs/ACLs.

**Recovery:** scale workers under control, filter stale/cancelled jobs, enforce idempotency, watch backlog age.

### 25.5. KMS Incident

**Trigger:** key unavailable, permission denied, timeouts, or suspected compromise.

**Action:** halt issuance, never substitute arbitrary keys, mark sent signing requests `UNKNOWN`, trigger reconciliation.

**Recovery:** verify key status/purpose/IAM, approved jobs, existing signatures, and audits; never re-sign without verified idempotency semantics.

### 25.6. Roles and Evidence

The incident commander coordinates modes, service owners manage capacity, security owners approve permission-impacting exceptions, and data owners approve stale-data windows. Record timestamps, triggers, decisions, flags/versions, traffic scope, and rollback gates. **Never ask to waive security invariants just to declare recovery complete.**

## 26. 48-Scenario Degradation Test Matrix

Execute in an isolated environment using **synthetic tenants and data**, fault-injecting dependencies while inspecting responses alongside **DBs, caches, outboxes, workers, KMS, and logs**. `DENY`/`ERROR` cases must prove zero unauthorized side effects.

| ID | Scenario | Expected outcome |
|---|---|---|
| `AVA-01` | All dependencies healthy; authorized learner reads course | Core succeeds within scope. |
| `AVA-02` | Recommender times out | Core page succeeds; optional widget omitted; no runaway latency. |
| `AVA-03` | Recommender returns repeated errors | Breaker trips `OPEN`; zero cascade to core. |
| `AVA-04` | Search unavailable | Permitted fallback/notice; zero unauthorized private data. |
| `AVA-05` | Public catalog snapshot within max-stale | Served with appropriate timestamp/caveat label. |
| `AVA-06` | Public catalog snapshot past max-stale | Refuses masquerading as current; returns unavailable/controlled error. |
| `AVA-07` | Private lesson cached yet entitlement unproven | Serves zero content or signed URLs without permission. |
| `AVA-08` | User B hits cache populated by tenant A | Zero cross-tenant response. |
| `AVA-09` | IdP/JWKS unavailable with uncached-key token | Never trusts decoded claims; rejects protected actions. |
| `AVA-10` | Verified session/claims read policy-approved public-independent data | Valid capability keeps running; zero privilege escalation. |
| `AVA-11` | PDP times out on teacher grade edit | Zero new `ALLOW`s or DB writes. |
| `AVA-12` | Cached `ALLOW` meets exact scope/freshness for read per policy | Serves only permitted action; audits degraded use. |
| `AVA-13` | Expired cached `ALLOW` used for edit | Blocks edit or forces live recheck once source recovers. |
| `AVA-14` | Teacher role revoked prior to new request | Never grants `ALLOW` past max revocation lag. |
| `AVA-15` | Invalid mTLS peer sends `X-Internal=true` | Never substitutes header for verified identity. |
| `AVA-16` | KMS unavailable during certificate issuance | Job stays pending/unavailable; never signs with spare key. |
| `AVA-17` | KMS times out post-Sign request; outcome unclear | Reconciles/idempotent; zero fake success or duplicate signatures. |
| `AVA-18` | Primary DB down; replica meets freshness/permissions | Properly scoped read-only; writes locked. |
| `AVA-19` | Read replica lag exceeds security freshness | Refuses serving private records as current. |
| `AVA-20` | `PATCH` grade during `READ_ONLY` | Rejects / controlled unavailable; DB untouched. |
| `AVA-21` | Mandatory audit durability lost | Never reports committed past contract; never silently drops audits. |
| `AVA-22` | Broker fails to return durable ACK | Never returns `ACCEPTED` lacking a durable outbox. |
| `AVA-23` | Outbox relay to broker fails post-DB transaction | Outbox persists and retries properly upon broker recovery. |
| `AVA-24` | Progress job durably enqueued | Returns `202 PENDING`, never falsely committed. |
| `AVA-25` | Job cancelled before worker runs | Produces zero unauthorized effects. |
| `AVA-26` | Job expired in backlog | Never executes solely because message remained queued. |
| `AVA-27` | Event replayed post-outage | Idempotency prevents duplicate side effects. |
| `AVA-28` | Two workers claim identical job | Atomic guard/dedupe enforces contract. |
| `AVA-29` | Queue fills past hard cap | Controlled rejection; never accepts un-storable work. |
| `AVA-30` | High load on public endpoint | `429/503` admission per priorities/limits; core stays alive. |
| `AVA-31` | Redis rate limiter fails | Bounded local caps or denials; never unlimited. |
| `AVA-32` | Multi-layer retries hit upstream timeout | Retry budget stops amplification and thundering herds. |
| `AVA-33` | Recommendation breaker `OPEN` | Skips dependency calls; core never stalls. |
| `AVA-34` | Concurrent requests hit `HALF_OPEN` | Strictly bounded probes; zero dependency floods. |
| `AVA-35` | Analytics saturates its pool | Learning/grade core capacity stays unstarved. |
| `AVA-36` | Tenant A floods exports while B studies normally | Quotas/fairness shield B. |
| `AVA-37` | DNS/network stalls past end-to-end deadline | Downstream cancellations/timeouts fire; zero infinite hangs. |
| `AVA-38` | Caller cancels after mutation dispatched | Never assumes rollback; reconciles outcome if needed. |
| `AVA-39` | Overloaded service before enqueue/commit | Never emits false `200 SAVED`. |
| `AVA-40` | Feature flag tries disabling AuthN/AuthZ | Security invariants resist untrusted flag overrides. |
| `AVA-41` | Recommendations brownout-disabled | Core works while issuing zero hidden recommender calls. |
| `AVA-42` | Dependency recovers with flapping healthchecks | Hysteresis prevents mode oscillation. |
| `AVA-43` | Cache warmed from stale replica after primary wrote | Stale snapshot never overwrites newer state. |
| `AVA-44` | Regional failover with differing residency/routing | Tenant scopes, trust anchors, and key authorities hold. |
| `AVA-45` | Logging/tracing overloaded | Telemetry throttled safely with zero secret leaks; mandatory audits intact. |
| `AVA-46` | PDP p99 latency spikes under traffic surge | Protected writes never bypass; quotas/deadlines hold. |
| `AVA-47` | Incident debug enables request-header logging | `Authorization`, `Cookie`, and excess PII stay scrubbed. |
| `AVA-48` | End-to-end recovery after DB/broker/optional outages | State accurate, backlogs reconciled, zero leaks/duplicates, returns to `NORMAL`. |

### 26.1. Never Rely Solely on HTTP Status Codes

Returning `403` after already emitting an outbox event still violates invariants; returning `202` into an unpersisted queue lies about acceptance. Verify **final authoritative states and delayed effects** through retries, replays, and recovery.

### 26.2. Positive Tests Are Mandatory Too

A system returning `503` unconditionally passes every negative test yet offers zero graceful degradation. Verify that **permitted** capabilities keep operating cleanly while only unprovable capabilities shut off.

### 26.3. Fairness Testing

For quotas and bulkheads, flood tenant A while tenant B sends lighter valid traffic. Measure B's throughput, latency, and error rates—not merely total CPU—alongside cross-tenant data/permission isolation.

## 27. Pseudocode Illustrating Degraded Request Orchestration

Sample goal: learner homepage must render authorized courses even when recommendations fail. **Never use optional fallbacks for private data without verifying permissions.**

```python
# Pseudocode: implement interfaces/helpers per product contract.

def get_learning_home(request, dependencies, clock):
    deadline = request.deadline_or_default_ms(1200)
    principal = dependencies.identity.verify(request, deadline)

    # Core feature: AuthZ can never be skipped.
    courses = dependencies.course_service.get_authorized_courses(
        principal=principal,
        tenant=principal.active_tenant,
        deadline=deadline.child(max_ms=650),
    )

    # Optional feature: pre-reviewed safe fallback.
    personalization = None
    if dependencies.recommender_breaker.may_call():
        try:
            personalization = dependencies.recommender.suggest(
                principal=principal,
                deadline=deadline.child(max_ms=120),
            )
        except (TimedOut, TemporarilyUnavailable):
            dependencies.recommender_breaker.record_failure()

    if personalization is None:
        return {
            "courses": courses,
            "recommendations": [],
            "degraded": ["recommendations_unavailable"],
        }

    return {
        "courses": courses,
        "recommendations": personalization,
        "degraded": [],
    }
```

### 27.1. Conditions Governing This Example

- `identity.verify` and `get_authorized_courses` must fail securely.
- `personalization` from the optional service must still obey principal/tenant scoping, never leaking another user's suggestions.
- Production circuit breakers must record both successes and failures and cap concurrency, timeouts, and rates.
- Guard overall deadline if optional calls run long; real implementations may run bounded parallel calls rather than invoking optional features after core spent the budget.
- For non-transient exceptions or invalid sensitive responses, never swallow errors into "empty suggestions" and mask incidents.
- Core pages missing optional widgets may return HTTP `200`, yet should include an explicit **degraded indicator** for clients and telemetry.

### 27.2. Grade API Pseudocode When Write Path Is Unsafe

```python
def patch_grade(request, capabilities):
    actor = authenticate_user(request)

    if capabilities.grade_writes != "SAFE":
        # Never enqueue commands not designed for durable handling.
        raise TemporarilyUnavailable("Grade editing unavailable")

    resource = load_authoritative_grade(request.grade_id)
    if authorize(actor, "grades:edit-draft", resource) != "ALLOW":
        raise Forbidden()

    return guarded_conditional_update(
        resource=resource,
        expected_revision=request.expected_revision,
        changed_fields=validated_score_fields(request.body),
    )
```

Never write `except PolicyUnavailable: return true`. If policy fails inside `authorize`, the protected mutation **must never commit**.

## 28. Controlled Failure Injection and Chaos Engineering

Chaos testing validates real dependency-graph behavior, yet demands strict scoping and safe rollbacks; never inject faults arbitrarily into production carrying live sensitive data.

### 28.1. Experiment Matrix

| Experiment | Measure | Security guard |
|---|---|---|
| Inject latency into Recommender | Core p95, fallback rate, breaker state | Zero cross-user personalization leaks. |
| Stop test PDP instance | Protected writes `DENY`/error, public reads OK | Zero fail-open. |
| Primary DB unavailable | `READ_ONLY` mode and state accuracy | Zero writes while primary unproven. |
| Broker rejects publishes | Outbox durability, `202` accuracy | Zero fake job ACKs. |
| KMS timeout test | `UNKNOWN` jobs / reconciliation | Zero infinite signing retries. |
| Single-tenant burst | Quotas, fairness, isolation | Zero starvation or cross-tenant leaks. |
| Replica lag | Freshness gating | Zero private/stale reads past policy. |
| Partial regional outage | Routing, trust, split-brain prevention | Zero routing to wrong scopes/keys. |
| Recovery + backlog | Idempotency, throughput ramp-up | Zero duplicates or stale job side effects. |

### 28.2. Execution Principles

1. Define clear hypotheses, security objectives, and rollback triggers.
2. Use synthetic test data, test tenants, and mock signing keys where appropriate.
3. Bound blast radius, request budgets, max duration, and named supervisors.
4. Assert **zero unauthorized side effects**, not merely latency metrics.
5. Never alter production credentials or weaken security controls to stage experiments.
6. Post-experiment, reconcile queues/caches/DBs, clean up test jobs, and save evidence.
7. Any production execution requires formal change/safety approval; never assume authority from this lesson.

### 28.3. Deterministic Race and Timing Tests

Use synchronization barriers and fault hooks to trigger exact interleavings: "PDP `ALLOW` -> grade `LOCKED` -> commit," "job enqueued -> `CANCELLED` -> worker wakes," or "KMS request sent -> response lost." Avoid fragile `sleep`-based tests.

## 29. 12-Step Graceful Degradation Review Process

### Step 1. Map Critical User Journeys and Protected Effects

Document lesson views, enrollments, grade edits, certificate issuance, exports, and IAM; label core vs. optional paths and side-effect points.

### Step 2. Write Non-Degradable Security Invariants

Cover AuthN/AuthZ, tenant isolation, TLS/keys, integrity/approvals, idempotency, audits, and committed vs. pending truthfulness. Assign owners to every invariant.

### Step 3. Draw Dependency Graphs and Trust Boundaries

Include gateways, IdPs, PDPs, caches, primaries/replicas, brokers, workers, KMS, partners, logging, and control planes. Mark direct origins, side paths, and bypasses.

### Step 4. Build Capability–Dependency Matrices

Tag hard, soft, and conditional dependencies; assign `NORMAL`, `OPTIONAL_OFF`, `READ_ONLY`, `PENDING`, or `UNAVAILABLE` per capability.

### Step 5. Specify Fallback Contracts

Define triggers, scope, data provenance, max-stale, permissions, user-facing outcomes, expirations, and exit gates. Ban global catch-all fallbacks.

### Step 6. Assign Capacity and Latency Budgets

Define deadlines, timeouts, cancellations, concurrency caps, quotas, retries, breakers, and load shedding. Separate tenants/classes and reserve headroom.

### Step 7. Design Data Integrity for Deferred Paths

Use durable enqueues, transactional outboxes, state machines, idempotency, retries, DLQs, and reconciliation. Keep accepted distinct from committed.

### Step 8. Harden the Control Plane

Protect feature flags, config trust, IAM, emergency runbooks, and audits; prevent any unguarded flag from bypassing AuthN/AuthZ.

### Step 9. Define SLOs and Metrics

Track core availability, degraded successes, fallback hits, p99, queue lag, revocation lag, fairness, unauthorized side effects, and recovery latency.

### Step 10. Write Runbooks and Recovery Gates

Who flips modes? Under what approvals? What proves writes, leader/replica health, KMS trust, and job validity before restoring? How are rollbacks triggered?

### Step 11. Run Negative, Failure, and Replay Tests

Test outages, overloads, slow dependencies, stale caches, multi-tenancy, PDP timeouts, KMS `UNKNOWN`s, duplicate workers, and regional failover—checking real side effects.

### Step 12. Keep Living Docs Updated

Whenever adding services, tenants, features, policies, DB schemas, caches, brokers, or regions, revisit the matrix and test suite. Remember this review designs pre-deployment architecture rather than forcing you to build every possible fallback upfront.

## 30. Practical Exercise: Final Exam Period Outage

A platform is running final exams—serving lessons, assignment submissions, grading, and certificates simultaneously. Within 15 minutes, failures cascade:

1. Recommender p99 jumps 20x.
2. Search API fails repeatedly while Course API remains healthy.
3. Primary Grade DB stops taking writes; replica lags 8 minutes.
4. PDP drops decisions on a subset of requests.
5. Redis rate limiter saturates.
6. Submission queue hits 95% capacity.
7. User B attempts to fetch tenant A's cached objects.
8. Workers replay a cancelled certificate-issuance job.
9. KMS Sign times out leaving ambiguous outcomes.
10. UI displays "Submitted successfully" right after saving to browser local memory.
11. Config contains a `DISABLE_AUTH_ON_OUTAGE` flag.
12. During recovery, thousands of users refresh simultaneously.

### 30.1. Tasks

1. Classify capabilities as **critical, optional, safely deferrable, or unavailable**.
2. Author at least **five non-degradable security invariants**.
3. Draw a DFD covering clients, gateway, IdP/PDP, Grade DB, replica, cache, queues, workers, and KMS; mark at least six trust boundaries.
4. Design a **capability-state matrix** across `NORMAL`, `DEGRADED_OPTIONAL`, `READ_ONLY`, `PENDING`, and `UNAVAILABLE`.
5. Write fallback contracts for Search and Assignment Submission detailing durability, timeouts, retries, TTLs, and UI messaging.
6. Propose timeouts, retry budgets, circuit breakers, bulkheads, and per-tenant quotas without dropping security checks.
7. Write four negative tests, three failure tests, two concurrency/replay tests, and one positive test.
8. Identify data **never safe to authorize from stale state** vs. one valid cached-data use case.
9. Define recovery gates for primary DB, PDP, queues, and KMS returning.
10. Propose five metrics measuring both availability and security rather than HTTP `2xx` ratios alone.

### 30.2. Solution Guidance

| Component | Target mode | Security conditions |
|---|---|---|
| Recommender | `OPTIONAL_OFF` | Keep Course API completely decoupled from suggestions. |
| Search | Scoped public catalog/snapshot fallback | Never serve private courses from shared caches. |
| Grade writes | `READ_ONLY`/`UNAVAILABLE` while primary unsafe | Never write to replicas or skip approvals. |
| PDP | Protected actions lacking `ALLOW` -> `UNAVAILABLE` | No `allow_on_error`; TTL caches only if policy permits. |
| Rate limiter | Bounded local admission or deny | Never drop limits entirely. |
| Assignment submission | `PENDING` **only after durable enqueue** | Never report "submitted" from volatile local RAM. |
| Export/Certificate workers | Defer jobs; recheck pre-execution | Drop stale jobs; never Sign out of scope. |
| KMS | `PENDING/UNKNOWN` + reconciliation | Never switch arbitrarily to another signer. |
| Recovery | Progressive warmup/ramp/backlog revalidation | Zero duplicates, split-brain, or stale cache overwrites. |

**Sample security objectives:**

- `OBJ-LAB-AVL-A`: requests lacking valid AuthN/AuthZ evidence create zero grade writes, certificate signs, or out-of-scope exports in any mode.
- `OBJ-LAB-AVL-B`: cached/replica reads never disclose peer students or tenants; max-stale and entitlement rules hold.
- `OBJ-LAB-AVL-C`: assignment submissions report accepted only post-durable enqueue, and committed only after durable effects complete.
- `OBJ-LAB-AVL-D`: single-tenant or optional-service overload never starves core peer workloads.
- `OBJ-LAB-AVL-E`: recovery executes no expired jobs, produces no duplicate signatures, and waives no policies for speed.

**Suggested tests:** optional timeout leaves core unblocked; PDP timeout grants no `ALLOW`; unverified tokens cannot substitute headers for user IDs; tenant A/B cache isolation; full queue prevents fake `202`s; duplicate submissions honor idempotency; cancelled certificate jobs never Sign; KMS `UNKNOWN` reconciles cleanly; normal authorized submissions succeed. Verify across **DBs, caches, queues, KMS, outboxes, user-visible states, and metrics**.

## 31. Anti-Patterns in Availability Degradation Design

**1. "If PDP fails, allow internal requests temporarily."** Unacceptable fail-open, not graceful degradation.

**2. "Disable authentication to keep uptime high."** Attackers deliberately induce outages to hit skip-auth paths.

**3. "One generic `catch Exception` returning default data."** Masks security-critical failures, cross-tenant leaks, and false commits.

**4. "Any cache works when the DB goes down."** Private/entitlement records carry strict scoping, freshness, and revocation bounds.

**5. "Read-only mode needs no permissions."** Unauthorized reads leak grades and PII.

**6. "Returning `200`/`202` means saved."** Accepted needs durable contracts; committed requires verified effects.

**7. "Keep retrying continuously until it heals."** Multi-layer retries trigger amplification and meltdowns.

**8. "Circuit breakers replace timeouts."** Breakers, deadlines, retry budgets, and concurrency limits reinforce one another.

**9. "Infinite queues absorb outages cleanly."** Unbounded backlogs fill disks, expire jobs, and spawn recovery storms.

**10. "Just hide optional widgets in the UI."** If the server keeps calling the failing backend, resource pressure stays high.

**11. "Use an admin service account as fallback."** Shared admin credentials break least privilege and widen blast radius.

**12. "Any reachable replica is safe to read."** Lagging replicas serve stale states/permissions past tolerances.

**13. "Timeout means nothing committed."** Upstream may have committed; non-idempotent retries cause duplicates.

**14. "Switch keys when KMS fails."** Key purposes, trust anchors, and approvals are security boundaries.

**15. "One pool and quota for all traffic is fine."** Analytics/reports easily starve critical core flows.

**16. "Healthy overall latency means all tenants are fine."** Individual tenants may be starved or hit cross-tenant fallback leaks.

**17. "Feature flags are just ops tools—no review needed."** Control-plane flags can disable security invariants and demand approvals and audits.

**18. "Green healthchecks mean recovery finished."** Backlogs, replica lag, stale approvals, and split-brain still require validation.

**19. "Fail-closed means shutting down the whole platform."** Sensitive capabilities go unavailable while independent/public features keep running safely.

**20. "Only test happy paths and 503s."** Test permissions, side effects, stale caches, retries, tenant fairness, recovery, and incident flags.

## 32. Graceful Degradation Review Checklist

- [ ] Defined minimum viable **secure** service and protected user journeys.
- [ ] Separated optional, core, safety/security-critical, and legitimately deferrable capabilities.
- [ ] Locked non-degradable invariants: AuthN/AuthZ, tenant isolation, TLS, data integrity, KMS, and auditing.
- [ ] Mapped dependency graphs across every hop, trust boundary, hard/soft/conditional dependency, and bypass path.
- [ ] Assigned explicit capability modes: `NORMAL`, `OPTIONAL_OFF`, `READ_ONLY`, `PENDING`, `UNAVAILABLE`.
- [ ] Defined degradation triggers, thresholds, hysteresis, scope, max duration, and recovery gates.
- [ ] Eliminated `allow_on_error` and `skip_auth` when IdP/PDP/permission stores fail.
- [ ] Restricted cached `ALLOW` strictly to matching subject/action/resource/tenant/version/TTL and revocation rules.
- [ ] Blocked serving private cached/replica data when entitlements or scopes are unprovable.
- [ ] Aligned cache max-stale/provenance with data classification, emitting `data_as_of`/notices where needed.
- [ ] Kept read-only modes free of hidden writes or unauthorized signed-URL issuance.
- [ ] Enforced end-to-end timeouts/deadlines and handled ambiguous cancellation outcomes.
- [ ] Bounded retry budgets and backoff+jitter, never retrying `DENY`/`401`/`403`.
- [ ] Scoped circuit breakers with `OPEN`/`HALF_OPEN` probes, cooldowns, and metrics.
- [ ] Isolated critical from optional traffic via bulkheads/concurrency/pools while preserving tenant fairness.
- [ ] Enforced hard caps on rate limits, admission, backpressure, and load shedding—zero unlimited fallbacks.
- [ ] Emitted `202 Accepted` strictly after durable queue/outbox persistence, bounding backlog, age, and tenant quotas.
- [ ] Scoped jobs by action/resource/tenant/expiry/approval/revision with least-privilege workers.
- [ ] Protected DB, KMS, object storage, and exports using idempotency, dedupe, and replay guards.
- [ ] Reported committed, pending, unknown, and unavailable states honestly.
- [ ] Prevented KMS/DB/audit outages from switching to alternate admin keys/roles or faking success.
- [ ] Protected control-plane flags with ownership, authorization, audits, and zero invariant bypasses.
- [ ] Enforced freshness/version bounds on replicas/read models and split-brain guards on failover.
- [ ] Structured recovery with canaries/ramps, backlog validation, reconciliation, cache warming, and rollback gates.
- [ ] Separated valid-success, degraded-success, pending, policy-deny, and infrastructure-failure metrics.
- [ ] Prevented error budgets from excusing permission, privacy, or integrity breaches.
- [ ] Kept tokens, sessions, PII, and unbounded cardinality out of monitoring pipelines.
- [ ] Executed negative/failure/race/chaos tests covering IdP/PDP timeouts, stale permissions, full queues, KMS `UNKNOWN`, and multi-tenant floods.
- [ ] Verified DB, outbox, cache, KMS, artifacts, and delayed worker side effects after `DENY`.
- [ ] Established runbooks, incident commanders, service/security/data owners, and pre-mode change approvals.
- [ ] Triggered degradation-contract reviews on every new dependency, tenant, region, flag, or workflow.
- [ ] Documented residual risks including full regional blackouts, key-registry compromise, lagging replicas, and deep backlogs.

**Conclusion:** **Graceful degradation** preserves a platform's **highest-priority commitments** even while losing parts of its functionality. A learning homepage hiding recommendations while serving properly authorized courses is degraded success; a Grade API dropping permission checks to stay writable is not. Sound architectures define **capability modes, security invariants, deadline/retry/breaker/bulkhead/backpressure budgets, scoped TTL fallbacks, truthful pending/committed states, anti-replay guards, and verified recovery**. Measure success by **intact core capabilities and zero unauthorized side effects**, not raw HTTP `200` counts during an outage.
