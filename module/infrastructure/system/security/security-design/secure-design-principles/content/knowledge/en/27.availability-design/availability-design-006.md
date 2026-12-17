# Bulkhead Isolation

## Learning Objectives

After this lesson, you will be able to:

1. Explain **bulkhead isolation**, how it stops failures and overload in one workload from spilling into others, and how it differs from rate limiting, circuit breakers, timeouts, retries, and autoscaling.
2. Identify **resource boundaries** by tenant, trust level, priority, and dependency: CPU, memory, threads, connections, workers, queues, sockets, DB pools, and third-party quotas.
3. Build **admission control** models capping active and waiting work; recognize risks of unbounded queues, noisy neighbors, connection starvation, head-of-line blocking, and retry storms.
4. Select isolation policies aligned with **risk and action criticality**, avoiding fail-open paths when authentication, authorization, auditing, or key management overload.
5. Design bulkheads with appropriate **capacity, concurrency, wait deadlines, execution deadlines, backpressure, load shedding, fairness**, and SLO monitoring—rather than treating a single semaphore count as an eternal tuning number.
6. Apply a Python `asyncio` example combining **bounded admission + semaphore**, and distinguish real concurrency limits from simple HTTP request caps that fail to bound fan-out or background work.
7. Apply bulkheads across APIs, queues, workers, databases, control planes, admin paths, and multi-tenant systems; describe recovery behavior under slow dependencies or regional outages.
8. Create test matrices, practical exercises, ADRs, and checklists to measure **blast radius, critical-path latency, rejected tasks, and side effects** when one compartment saturates.

## 1. Why Can One Slow Request Bring Down an Entire System?

Suppose a SaaS platform provides three functions:

- **Payments:** order confirmation and revenue capture.
- **Report exports:** heavy data aggregation that can run for minutes.
- **Login/administration:** authentication, policy inspection, and incident mitigation.

All three share one 100-worker pool and one 80-connection database pool. One tenant launches 5,000 report export jobs. Those jobs hold CPU, memory, DB connections, and threads for extended stretches. As a result, payment requests that normally finish in tens of milliseconds wait tens of seconds or time out; operators cannot even log into the admin console to shed load.

The payment handler itself may contain zero logic bugs. The outage happens because **one workload was allowed to consume nearly all shared resources**.

**Bulkhead isolation** partitions a resource pool into **independent bounded compartments**. When one compartment floods or fails, remaining compartments keep their dedicated allocation and continue operating.

The maritime analogy: if one hull compartment floods, watertight bulkheads keep water from sinking the entire ship. In software, "bulkheads" can take the form of:

- Separate thread or task pools.
- Semaphores capping concurrency for a specific class of work.
- Dedicated queues with bounded depth and separate workers.
- Distinct database connection pools or scoped DB roles/credentials.
- Per-tenant or per-feature quotas.
- Dedicated container/node-pool resource limits.
- Isolated network admission/bandwidth and timeouts.
- Services, clusters, or regions separated by trust or fault domain.

> **Design invariant:** Faults, load, or untrusted input from one domain must never be able to **consume unbounded** resources needed by another domain. Under overload, the system must **degrade or reject work under control** without skipping authentication/authorization, elevating to privileged credentials, or producing out-of-policy side effects.

Within the **Availability design** chapter of *Secure Design Principles*, bulkheads unite **availability design**, **least privilege**, **secure defaults**, **defense in depth**, **trust boundaries**, and **fail secure**.

## 2. What Does a Bulkhead Protect?

### 2.1. Availability, Integrity, and Confidentiality Are Intertwined

Bulkheads primarily protect **availability**: congestion in one slice does not take down every feature. Yet flawed designs can break the other two properties:

- Switching from enforced quotas to an "unlimited admin fallback" breaks **authorization integrity**.
- Logging raw secrets to debug pool starvation leaks **confidentiality**.
- Reissuing fund transfers when queues fill and outcomes go unrecorded breaks **business integrity**.
- Defaulting to `PERMIT` when Identity/PDP times out is **fail open**, not graceful degradation.

Safe bulkheads uphold **security and business contracts** even across rejections and timeouts.

### 2.2. What Bulkheads Do NOT Solve Automatically

| Issue | How bulkheads help | What must be added |
|---|---|---|
| Tenant A floods requests | Caps impact on peer tenants | Authentication, per-tenant quotas, rate limits |
| Report workers drain DB connections | Separate pool/concurrency for reports | Query timeouts, DB budgets, query tuning |
| Payment partner slows down | Isolates outbound concurrency to partner | Deadlines, circuit breakers, retry budgets, idempotency |
| A Pod crashes | Contains impact via replicas/pools | Health checks, rollouts, rescheduling, resilience |
| Auth cache/PDP fails | Reserves capacity for critical authz flows | **Never fail open**; explicit policy-failure semantics |
| Tenant reads another tenant's data | Bulkheads do not isolate data directly | Object/tenant authorization, DB scoping, RLS where appropriate |
| Unauthorized data tampering | Writer isolation narrows blast radius | Transactions, constraints, audits, scoped DB roles |
| Host-wide CPU exhaustion | Workload isolation/limits help | Node/pod placement, autoscaling, admission, capacity |
| Pre-auth ingress DDoS | Pre-auth resource budgets | WAF/edge defenses, connection limits, upstream controls |
| Cluster-wide DB exhaustion | Caps caller concurrency | DB-side workload management, quotas, capacity planning |

**Bulkheads are not absolute guarantees**: if every compartment hits one DB lacking sufficient CPU/IOPS isolation, one compartment can still degrade others even with separate thread pools.

## 3. Core Concepts to Distinguish

| Mechanism | Question answered | Limitation |
|---|---|---|
| **Bulkhead** | How much work from one domain may occupy how many resources? | Does not decide whether a request is authorized |
| **Rate limiting** | How many requests per unit time are admitted? | Slow requests can still hold resources indefinitely |
| **Concurrency limiting** | How many tasks run simultaneously? | Unbounded wait queues still OOM the process |
| **Queue limit** | How many tasks may wait? | Active tasks can still hang forever without timeouts |
| **Circuit breaker** | Should we stop calling a failing dependency? | Does not isolate CPU/memory/workers from already in-flight calls |
| **Timeout/deadline** | How long may work take? | Uncooperative tasks may continue occupying resources |
| **Retry budget** | May we retry, how many times, and when? | Flawed retries cause load storms or duplicate side effects |
| **Load shedding** | Which work gets rejected under overload? | Shedding the wrong class breaks business/SLOs |
| **Backpressure** | How do we signal producers to slow down? | Untrusted producers may ignore signals; hard limits needed |
| **Autoscaling** | Should we add capacity under load? | Reacts slowly and never replaces resource isolation |
| **Priority / fairness** | Who gets served first and in what proportion? | Strict priority can starve lower-tier groups forever |
| **Security-domain isolation** | Who can affect whose permissions or assets? | Does not automatically stop BOLA/IDOR or stolen credentials |

### 3.1. Why Adding Timeouts Alone Is Not Enough

An endpoint calling a slow analytics service sets a 3-second timeout yet receives 10,000 RPS. Even if every call aborts at 3 seconds, roughly **30,000 concurrent tasks** remain in flight in steady state without circuit breakers or admission bounds.

Timeouts cap **duration**; bulkheads cap **occupied resource count**. Both work together.

### 3.2. Why a 100 RPS Rate Limit May Still Fail

100 RPS × 5 seconds average resource hold time ≈ **500 concurrent operations** (by Little's Law in steady state). Against a 40-connection DB pool, huge queues still build up. Rate limits meter **arrival velocity**; bulkheads meter **concurrent occupancy**.

### 3.3. Why Circuit Breakers Do Not Replace Bulkheads

A circuit breaker trips after observing partner errors. Before it trips, hundreds of calls may already have tied up sockets/threads. Bulkheads cap concurrent calls upfront; circuit breakers stop wasting capacity on an already-failing dependency.

### 3.4. Flawed Retries Can Punch Through Every Bulkhead

A client retries 3 times immediately on `503`; the gateway retries 3 more; the service calling the partner retries 3 more. One original request balloons across layers into **retry amplification**.

Pair bulkheads with **shared deadlines, bounded attempts, exponential backoff with jitter, idempotency**, and aggregate retry budgets. Never waive quotas on errors just to let callers retry more.

## 4. Threat Model and Resource Boundaries

Consider a multi-tenant platform with public APIs, workers, and DBs.

```mermaid
flowchart LR
    C["Untrusted client/tenant"] --> E["Ingress: pre-auth quota"]
    E --> ID["Authn / identity verification"]
    ID --> T{"Verified tenant + action + cost class"}
    T -->|"Payment"| BP["Payment bulkhead"]
    T -->|"Reports"| BR["Report bulkhead"]
    T -->|"Support/admin"| BA["Support bulkhead with distinct identity"]
    BP --> DP[("Payment DB pool / budget")]
    BR --> DR[("Reporting DB/read replica / budget")]
    BA --> DA[("Control/IAM budget")]
    DP --> EV["Outbox / settlement worker"]
    DR --> RW["Report workers / bounded queue"]
    BA --> AUD[("Audit / authorization")]
    E -. "Rejected overload" .-> REJ["429 / 503 + retry policy"]
```

The diagram shows **logical resource domains**. Never assume read replicas, IAM, audit, or DBs occupy separate physical hardware; verify against deployment topology.

### 4.1. Exhaustible Assets

- Thread/task slots, event-loop turns, CPU time, and memory.
- Outbound HTTP sockets, file descriptors, and ephemeral ports.
- DB connection pools, transaction slots, locks, IOPS, and WAL bandwidth.
- Message queue depth, consumer leases, retries, and dead-letter storage.
- Cache connections, KMS calls, authorization QPS, and audit sinks.
- Heavy-compute GPU/CPU, object-storage bandwidth, and egress bandwidth.
- Admin/control-plane capacity needed to operate during incidents.

### 4.2. Who Can Generate Overload?

- Attackers sending cheap requests that trigger **disproportionate backend work**.
- Legitimate tenants launching massive concurrent batch exports.
- Slow or abnormally verbose third-party partners.
- Buggy workers looping or fanning out unboundedly.
- Operators executing heavy migrations, reports, reindexes, or ad-hoc SQL.
- Health/probe/metrics endpoints executing costly queries under stress.
- Authenticated payloads triggering expensive parsing/regex/serialization CPU.
- Retry policies amplifying traffic far past user demand.

**Never treat traffic from internal networks, mTLS workloads, or admin roles as incapable of causing overload.**

### 4.3. Security Boundaries and Performance Boundaries Do Not Always Coincide

Splitting two thread pools prevents head-of-line blocking, yet sharing one DB owner role and shared transaction limits still fails tenant isolation.

Conversely, splitting VPCs/namespaces blocks certain network paths yet fails to stop one tenant from exhausting a company-wide **partner API quota**.

Map all four:

1. **Trust boundary:** which principal may call what?
2. **Resource boundary:** which pool/queue/dependency absorbs each call?
3. **Failure boundary:** where can faults propagate?
4. **Authority boundary:** who can edit quotas, raise concurrency, disable admission, or open emergency bypasses?

## 5. Types of Bulkhead Isolation

### 5.1. Isolation by Workload Class

- **Latency-sensitive:** login, checkout, payment status, permission checks.
- **Throughput/batch:** report exports, data sync, analytics, cleanup.
- **Admin/control:** rollbacks, scaling, token revocation, incident configuration.
- **Security-critical:** policy evaluation, key/certificate services, mandatory auditing.
- **Background maintenance:** indexing, compaction, backup verification.

Reserve minimum capacity for critical paths, cap batch load, and allow borrowing idle headroom **only when reclamation and recovery behavior are well-defined**.

### 5.2. Isolation by Tenant

Tenant A must never occupy every worker and starve tenant B.

Typical policies required:

- Global cluster-wide ceiling.
- Per-tenant concurrency caps or weighted fair scheduling.
- Per-tenant queue budgets, request sizes, and total work costs.
- Daily/monthly quotas for expensive operations where needed.
- Dedicated SLO protections for contracted tenants when required.
- Guards preventing users from minting arbitrary tenant IDs for fresh quota.

**Tenant identity must come from authentication/authorization authorities**, never client-sent `X-Tenant-Id`. For unauthenticated traffic, use **pre-auth/global/edge budgets**; never let strangers spin up millions of tenant keys to evade limits.

### 5.3. Isolation by Dependency

A service calling three dependencies:

```text
Payment API
  ├── Fraud score service: pool F (slow/unreliable)
  ├── Ledger database: pool L (critical)
  └── Notification provider: pool N (best-effort)
```

If the notification provider stalls, it must never drain the pool reserved for the ledger. Use separate HTTP connection pools, semaphores, queues, and retry budgets per dependency.

### 5.4. Isolation by Execution Context

- Dedicated thread pools for blocking SDKs.
- Event loops kept free of CPU-heavy synchronous code.
- Separate processes/containers with CPU/memory caps for heavy parsers/ETL.
- Dedicated node pools when workloads create noisy host-level interference.
- Separate job types/queues for long-running work.
- Distinct DB roles/pools capping concurrent transactions per workload.

**In-app semaphores do not isolate real CPU** if another task blocks the event loop or un-semaphored processes share the host. Enforce bulkheads at the **point of actual resource consumption**.

### 5.5. Logical vs. Physical Isolation

| Isolation tier | Example | Pros | Caveats |
|---|---|---|---|
| Logical semaphore | 16 `partner-X` calls | Simple, low overhead | Process/CPU/network still shared |
| Dedicated connection pool | Reporting DB pool | Stops reports from draining payment connections | DB CPU/IOPS may still be shared |
| Dedicated worker queue | Separate export queue | Clean scheduling, bounded backlog | Broker storage/control plane may be shared |
| Dedicated process/pod | Separate report pods | Clean CPU/memory cgroups | Node/persistent storage shared |
| Dedicated node pool | Isolated report compute | Cuts node-level contention | Cluster DNS/API/network still shared |
| Dedicated service/cluster | Split payment vs. analytics | Clean fault domain | Higher cost/complexity and shared dependencies |
| Separate region/failover | Isolates regional outages | Wider recovery envelope | Data consistency, routing, DR complexity |

"Isolate everything maximally" does not fit every budget. Match isolation depth to **cost, operational complexity, SLOs, and threat model**.

## 6. Admission Control: Rejecting Early and Deterministically

Effective bulkheads do more than **block once every slot is taken**; they decide early whether a request may even enter the waiting queue.

### 6.1. Three-Limit Model

For a `reports` compartment:

```text
MAX_ACTIVE = 12
MAX_WAITING = 24
WAIT_DEADLINE = 100 ms
EXECUTION_DEADLINE = 15 s
```

- At most 12 tasks execute concurrently.
- At most 24 tasks wait in line (bounded admission).
- If no slot opens within 100 ms, reject per contract instead of waiting forever.
- Past 15 seconds of runtime, request cancellation and execute protocol cleanup.

Numbers are **illustrative only**. Derive production figures by profiling throughput and dependency ceilings.

### 6.2. Why a Semaphore Alone Is Insufficient

```python
# ANTI-PATTERN: waiting coroutines can grow unboundedly.
semaphore = asyncio.Semaphore(10)

async def export_report(job):
    async with semaphore:
        return await generate(job)
```

If 100,000 requests arrive and spawn 100,000 coroutines before the semaphore, only 10 run `generate`, yet **99,990 coroutines wait in RAM**, holding memory, sockets/contexts, and timers.

Bound **total admitted work** (active + pending) upstream; bounded queues or admission counters reject before expensive allocations occur. A semaphore is one piece, never the full defense.

### 6.3. Blocking at the Right Time and Against the Right Principal

Under-load API pipeline:

1. At the edge: cap connections, sizes, request rates, and pre-auth CPU to block floods before identity checks.
2. Authenticate callers via trusted sources; guard the authorization service with its own quotas/capacity.
3. Determine tenant/action/cost class from verified facts.
4. Check per-tenant/global admission budgets and workload bulkheads.
5. Spawn expensive work/queued jobs only after securing proper admission slots.
6. Enforce execution deadlines and business scoping.
7. Under overload: emit documented errors with **zero unauthorized side effects**.
8. Release slots **even on exceptions, cancellations, or timeouts**; verify zero permit leaks.

### 6.4. Reject vs. Accept-Deferred

An API may:

- **Reject pre-admission:** enqueue nothing; return HTTP `429`/`503` with appropriate retry guidance.
- **Accept into durable queue:** return `202 Accepted` only after durably committing the job per contract with status tracking.
- **In-flight / timed out:** never declare failure if side effects may already have committed; return an operation ID for status/reconciliation.

This is a **business integrity** issue. Returning `503` after dispatching a fund transfer breaks correctness if client retries trigger another transfer.

## 7. Backpressure, Load Shedding, and Error Responses

### 7.1. Backpressure

Backpressure slows upstream producers or bounds waits:

- Consumers throttle broker pulls when the DB pool nears full.
- Gateways return `429` to callers over tenant quota.
- Services return `503` for depleted shared capacity with appropriate `Retry-After`.
- gRPC services return documented overload/retryable status codes; never assume every code is safe to retry.
- Batch schedulers pause reports when payment latency SLOs face pressure.

### 7.2. HTTP 429 and 503

| Scenario | Typical response to consider | Caveats |
|---|---|---|
| Verified caller/tenant exceeded quota | `429 Too Many Requests` | Never allow tenant spoofing to shift quota |
| Server capacity exhausted / dependency overload | `503 Service Unavailable` | Include `Retry-After`, backoff, global retry budgets |
| System durably accepted job | `202 Accepted` if API defines async | Supply job ID/status; never claim completion |
| Idempotent duplicate of finished job | Return prior outcome/ACK per contract | Never re-execute side effect |
| Timeout after external operation | `unknown/pending` per contract | Reconcile rather than blind-retrying |
| Authentication/authorization error | Authn/authz error or service unavailable per case | **Never** convert into `PERMIT` under overload |

Never leak **resource/tenant existence** or internal infrastructure topology to unauthorized callers. Retry hints must be bounded; telling every client to "retry immediately" sparks floods.

### 7.3. Priority-Based Load Shedding

Approaching saturation:

1. Halt or throttle non-urgent batch intake first.
2. Preserve **minimum capacity** for critical customer flows and safe operations.
3. Reject new work before exhausting heap, file descriptors, or DB connections.
4. Prevent low-priority features from starving **indefinitely**; enforce quotas or fair scheduling where SLAs exist.
5. Never drop already-accepted jobs, especially financial or sensitive-data jobs.

**High priority never equals blank-check resources:** even a runaway payment path needs a hard cap so it cannot wipe out authn or control-plane capacity.

## 8. Security-Domain Isolation and Least Privilege

Bulkheads are often framed purely as reliability engineering, yet **authority boundaries** matter just as much.

### 8.1. Never Trust Client-Supplied Labels

Anti-pattern:

```http
POST /export
X-Tenant-Id: premium-tenant
X-Priority: critical
X-Admin-Task: true
```

If schedulers route directly off these headers into high-priority pools, attackers steal capacity reserved for payments or administration.

**Right approach:** derive tenant, plan, role, action, and priority from verified session/workload identities and policy. Cost class may reflect endpoint/projected size, never client self-promotion.

### 8.2. Isolating Control-Plane Capacity

During incidents, operators must be able to:

- Read protected metrics and logs.
- Adjust quotas or trip circuit breakers under control.
- Roll back releases and fix dependencies.
- Revoke compromised credentials.
- Manage backlog draining and recovery.

If the control plane shares every worker and DB pool with report batches, operators **lose the ability to intervene during overload**. Reserve a small, sufficient partition protected by strong identity, JIT/approvals, and audits—never an **un-quotaed, un-authorized admin backdoor**.

### 8.3. Authentication and Authorization Are Dependencies to Protect

When IdP/PDP/permission caches face overload:

- Throttle pre-auth traffic before exhausting token verifiers.
- Allocate appropriate pools/capacity for authentication and policy evaluation.
- Stop slow report flows from draining connections to the policy service.
- **Lacking a valid `PERMIT` or sufficiently fresh evidence -> never run sensitive actions.**
- Permission caches may run only under **explicit validity/revocation contracts**, never extending TTLs blindly during IdP/PDP outages.
- Mandatory audits require durable paths; if unrecordable, never falsely report success.

### 8.4. Bulkheads Also Bound Blast Radius Under Compromise

If a report worker suffers RCE, resource limits and network policies curb its CPU, memory, connections, and reachable destinations. Still, bulkheads **never replace** sandboxes, seccomp, IAM, DB grants, filesystem isolation, egress policies, or secret isolation.

A compromised worker holding DB root credentials can corrupt every tenant's data even inside a single-process container.

## 9. Sizing Bulkheads: From Real Load to Budgets

### 9.1. Little's Law in Steady State

For reasonably stable systems:

\[
L = \lambda W
\]

Where:

- \(L\): average active requests/jobs inside the measured scope.
- \(\lambda\): average completion throughput (operations/second).
- \(W\): average residence time inside that scope (seconds).

For example, `payments` serves 120 RPS at 80 ms mean latency:

\[
L \approx 120 \times 0.08 = 9.6
\]

Around 10 is only **mean concurrency**, not a hard limit of 10. Add headroom for bursts, p95/p99 tails, dependency glitches, queueing, and downstream caps. If \(W\) jumps from 0.08 s to 2 s at steady arrivals, theoretical \(L\) shoots to ~240—that is where **bulkheads halt runaway growth** instead of accumulating unbounded debt.

### 9.2. Never Use Averages to Ignore Tail Latency

Capacity sizing requires measuring:

- Arrival rates by task class and tenant.
- Latency distributions (p50, p95, p99, max) under rising load.
- Held DB connections, sockets, and workers.
- CPU/memory/GC pressure, queue wait, and backlog depth.
- Dependency QPS/concurrency quotas, error rates, and retry patterns.
- Degraded throughput, autoscale responsiveness, and scale-out lag.
- Critical-path latency/availability SLOs and burn rates.

Too-tight bulkheads cause false rejections; too-loose bulkheads let hosts/downstreams saturate. **Safe operating points come from load tests**, not generic cheat sheets.

### 9.3. Illustrative Budget Breakdown

Suppose each pod has 24 DB connections and every request holds one connection across its critical section:

```text
DB pool available = 24
Payment reservations = 12
Customer reads       = 6
Reports              = 3
Maintenance/recovery = 2
Safety headroom      = 1
TOTAL                = 24
```

Numbers are for discussion only. If a request holds **more than one connection concurrently**, the math breaks. If 10 pods each open a 24-connection pool against an 80-connection DB server, pod × pool exceeds DB capacity. Always size **bottom-up from downstream ceilings**.

### 9.4. Global + Tenant Budgets

A 5-concurrent-job cap per tenant looks fine until 1,000 tenants yield 5,000 theoretical jobs. Against a 100-job backend limit, you need a **global budget** plus fair sharing:

```text
global_active <= 60
tenant_active[verified_tenant] <= 4
batch_active <= 12
payment_active <= 24
global_waiting <= 100
each_tenant_waiting <= 10
```

These are **simultaneous invariants**, not either/or choices. Hierarchical admission must watch **acquisition order** so callers do not hold a global slot while waiting on a tenant slot and trigger head-of-line blocking. Use centralized schedulers or atomic tenant/category admission instead of stacking arbitrary semaphores and hoping for fairness.

### 9.5. Capacity Reservation and Work Stealing

Some systems allow batch jobs to borrow idle payment headroom. Policies must answer:

- Can borrowed slots be **reclaimed** immediately when payment spikes?
- If a batch holds DB locks or non-preemptible CPU, will capacity actually return in time?
- Could reclamation trigger starvation or retry storms?
- Are capacity/priority policies consistent across pods/regions during failover?

A **guaranteed minimum dedicated capacity** for critical paths is usually easier to prove safe than "share everything and trust emergency preemption."

## 10. Queues and Workers: Bounding Both Active and Waiting Work

Deep queues make an API look healthy by returning `202`, while actual job completion slips by hours, retention balloons, and broker storage swells.

```mermaid
flowchart LR
    P["Authenticated & scoped producer"] --> A{"Admission: quota + size + TTL?"}
    A -- "Overloaded" --> R["Reject / defer, persist nothing"]
    A -- "Admitted" --> Q[("Durable queue: bounded budget")]
    Q --> S["Per-tenant/job scheduler"]
    S --> WA["Worker pool A: payments"]
    S --> WB["Worker pool B: reports"]
    WA --> DA[("Payment authority / DB")]
    WB --> DB[("Read/report store")]
    WA --> I[("Inbox/idempotency")]
    WB --> O[("Job outcome/status")]
```

### 10.1. Queue Bounds

- **Count limit:** max waiting messages/jobs.
- **Byte limit:** prevents one giant message from eating the space of thousands.
- **Age limit:** expired jobs do not execute silently after grants expire.
- **Per-tenant limit:** noisy tenants cannot monopolize the broker.
- **Inflight/lease limit:** caps consumers simultaneously holding jobs.
- **Retry/DLQ budget:** repeated failures cannot bloat DLQs and disk forever.

Full-queue handling may reject, reschedule, or move jobs into a designed **durable deferred** state—never silently drop jobs already ACKed as accepted.

### 10.2. Sharing One Queue Across Job Classes Causes Head-of-Line Blocking

If a single FIFO queue holds 10,000 report jobs ahead of 3 payment settlement jobs, payment workers sit idle waiting on reports. Split queues, partitions, or consumer groups by **class or fairness**, while accounting for shared-broker fault domains.

### 10.3. Poison Messages

A persistently failing message can tie up every worker in retry loops:

- Validate schema, sender, action, and size upfront.
- Separate transient vs. permanent errors.
- Enforce bounded retries with exponential backoff and jitter.
- Protect DLQs/quarantine with dedicated ACLs; never expose a blind "replay without policy" endpoint.
- Never relax signature or authorization checks for DLQ items.
- Size visibility/lease timeouts to actual runtime to avoid duplicate execution.

### 10.4. Idempotency Protects Integrity Under Overload

An API timeout after enqueueing prompts clients to retry. Use **idempotency keys scoped to actor/tenant/operation**, durable inbox/unique constraints, and stored prior outcomes. Never use a per-attempt trace ID to deduplicate logical business effects.

## 11. Connection Pools and Dependency Isolation

### 11.1. Stopping "Slow Reports" from Draining Every DB Connection

Design approach:

- Payment API uses a dedicated pool/role with hard caps and short query/transaction timeouts.
- Report API uses a read-only pool/role with low concurrency; consider read replicas if consistent with threat model.
- Admin/maintenance uses dedicated budgets and JIT access.
- Account for the DB server's global ceiling across sum(pods × pool size).
- Avoid holding DB connections across slow external HTTP calls whenever unnecessary.

**Splitting client pools does not automatically isolate DB CPU, locks, or I/O.** Heavy report queries can still cause lock contention or saturate IOPS. Add query governance, statement timeouts, indexes, and data/replica partitioning as needed.

### 11.2. Outbound HTTP Clients

One sluggish partner can drain outbound sockets:

- Dedicated client pools or concurrency caps per partner.
- Connect, response/read, and overall deadline timeouts.
- Per-partner circuit breakers and bounded retries.
- Bounded response streaming/size caps to stop memory exhaustion.
- Enforce TLS certificate/hostname checks; **never switch to `verify=False` on timeouts**.
- Partner-scoped credentials rather than admin fallbacks.

### 11.3. KMS, Identity, and Auditing Also Have Quotas

A single endpoint may verify JWTs, check policies, sign tokens, and emit audits. If batch exports hammer KMS millions of times under the same quota as checkout authn, security flows stall. Allocate **explicit capacity controls for security-critical dependencies**, watch rate limits, and use approved fallbacks—never dropping verification.

### 11.4. Blocking Unbounded Fan-Out

One `export_all` request fanning out to 1,000 downstream RPCs consumes thousands of sockets even at inbound concurrency = 1. Bulkheads must bound **cost at every tier**:

```text
inbound requests -> N workflows -> N*M RPC -> N*M*K DB tasks
```

Enforce fan-out budgets, capped async scheduling, shared deadlines, or work-cost schedulers rather than counting inbound HTTP calls alone.

## 12. Fail-Secure and Graceful Degradation

Availability does not mean always returning success. When resources run short, **trim non-essential features** while preserving correctness.

| Scenario | Recommended action | Forbidden action |
|---|---|---|
| Report pool full | `429/503`, defer job per contract | Spilling uncapped into payment/admin pools |
| Notifications slow | Defer sends via outbox; watch backlog | Stalling payment commits unnecessarily |
| PDP/IdP overloaded | Reserve capacity; deny unverified actions | `try/except: allow()` |
| Mandatory audit fails | Durable audit outbox or reject commit | Writing sensitive data unaudited while claiming success |
| Payment partner times out | `UNKNOWN` state, reconcile/idempotency | Resending transfer without business key |
| DB pool exhausted | Bounded wait and fail/defer | Opening unbounded DB-owner connections |
| Redis/cache fails | Scoped fallback if authority holds | Honoring stale `PERMIT` indefinitely |
| Service-mesh mTLS fails | Reject unverified channels | Downgrading to plaintext |
| Control-plane outage | Valid policy-bounded last-known-good | Opening broad roles/ports to "save" traffic |
| Region outage | Failover verified for consistency/data scope | Routing sensitive data to unapproved regions |

### 12.1. Watch Side Effects After Rejection

Suppose an API times out at 1 second while backend processing runs 2 seconds and writes the DB. The client retries, creating two records.

Bulkheads govern **resource admission**, not whether work aborted **before commit**. Pair with idempotency, conditional writes, cooperative cancellation/cleanup, and status-query endpoints for uncertain outcomes.

### 12.2. No Permanent "Emergency Unlimited" Switches

Operators may need temporary capacity boosts during incidents, yet quota edits require **authorized workflows, TTLs, audits, rate/capacity bounds, and rollback**. A global `DISABLE_LIMITS=true` flag handed to attackers lets them consume the entire platform.

### 12.3. Priority Is Not Authorization

Authenticated `premium` users may route into a priority queue if contracted, yet never **skip object-level authorization** for speed. Client-sent `critical` flags never grant entry to control-plane bulkheads.

## 13. Designing Around SLOs and Blast Radius

A bulkhead meets its goal when:

- Spikes in **reports** do not push **payment** p99 latency past tested SLOs.
- Abusive load from tenant A does not consume capacity protected for tenant B.
- Overloaded requests fail fast with clean error semantics instead of causing OOMs or infinite queues.
- Admin/control-plane retains capacity to observe, revoke, and recover.
- Caches/PDPs/audits hold headroom matching admitted requests.
- Rejected/timed-out requests leave zero unauthorized side effects.
- Metrics clearly identify which compartment saturated and which stayed healthy.

### 13.1. Defining Quantitative Test Targets

Illustrative load-test target:

```text
Given:
  payment baseline = 150 RPS
  report load rises from 5 to 500 RPS
  one report dependency slows from 100 ms to 10 seconds
Expect:
  report rejected/deferred rate increases according to its quota
  payment p99 latency remains within tested payment SLO
  payment error rate does not spike because of report saturation
  report queue count/bytes stay bounded
  payment DB connection headroom remains above a tested safety floor
  audit/authorization calls are never silently skipped
  rejected and expired requests create no unauthorized business side effects
```

**These are test targets, not measured telemetry.** Real SLOs, traffic mixes, and headroom must come from your target workload.

### 13.2. Never Rely on Averages Alone

Track p95/p99 latencies, p99 queue waits, active/waiting/available slots, utilization, reject rates, deadline expirations, cancellation cleanup times, worker leaks, DB pool waits, CPU/GC, per-tenant fairness, and recovery durations.

A system boasting a clean average latency while payment p99 degrades 100x during report runs fails its bulkhead objective.

### 13.3. Protect Monitoring Infrastructure

Metrics, tracing, audits, and health checks consume resources too. Never run full-table DB aggregations on a `/metrics` endpoint every 2 seconds while the DB is overloaded. Separate **liveness** (process alive) from **readiness** (able to take traffic) so failing probes do not trigger cascading Pod restart loops.

## 14. Layered Implementation Model: No Single Bulkhead Suffices

```mermaid
flowchart TD
    EDGE["Edge rate / connection / request-size limit"] --> AUTH["Authenticated identity + authorization"]
    AUTH --> GLOB["Global ingress admission"]
    GLOB --> CLASS{"Verified work class"}
    CLASS --> PAY["Payment: active/wait caps"]
    CLASS --> REP["Reports: active/wait caps"]
    CLASS --> CTRL["Admin/control: bounded reserve"]
    PAY --> PDB[("Payment DB budget + scoped role")]
    REP --> RDB[("Read/report budget + scoped role")]
    CTRL --> CP[("Policy/ops budget + JIT IAM")]
    PAY --> PEXT["Partner calls: own cap + timeout"]
    REP --> Q[("Bounded report queue")]
    Q --> RW["Report worker pool"]
    PEXT --> AUD["Audit/outbox/reconciliation"]
    RW --> AUD
```

### 14.1. Edge Layer

Cap connections, request sizes, parser CPU, per-IP/account budgets, and known origins. **Never base every rate limit solely on IP**: NATs aggregate legitimate users, and attackers rotate IPs. Combine pre-auth edge defenses with post-auth identity quotas.

### 14.2. Service Layer

Apply workload-class bulkheads with active+pending caps, wait/execution timeouts, and bounded retries. Avoid holding slots across non-critical waits, yet never release early while real work continues.

### 14.3. Database/Dependency Layer

Separate client pools and quotas for DBs, KMS, and payment partners. DB-side monitoring and resource governors must confirm report queries cannot starve payment CPU/IO/locks.

### 14.4. Worker/Queue Layer

Enforce bounded durable queues, consumer groups, leases, idempotency, and quota-bounded DLQs. Jobs run for minutes, requiring distinct deadlines and cancellation semantics from short HTTP requests.

### 14.5. Infrastructure Layer

Tune CPU/memory requests/limits, namespace quotas, Pod/node placement, PodDisruptionBudgets where suitable, autoscaling, topology, and failure domains. **These layers complement each other**; Pod limits alone never replace admission/DB budgets or API policies.

**Remember:** one admitted ingress request can fan out across multiple tiers. Every tier needs matching admission and budgets so total work **cannot expand unboundedly** via retries or fan-out.

## 15. Python `asyncio`: Bounded Bulkhead with Active and Waiting Caps

This example shows a **single-process bulkhead**. Academically, it demonstrates:

- At most `active_limit` coroutines using the compartment's resource simultaneously.
- At most `active_limit + waiting_limit` callers **admitted into the bulkhead**.
- Excess callers reject immediately; waiting callers enforce a wait deadline.
- Overdue execution triggers `asyncio` cancellation signals.
- Exceptions or cancellations never **leak permits**.
- Bulkhead errors never count as authentication/authorization `PERMIT`.

This is not a full reverse proxy. In production, bound connections/request parsing at **ingress before the bulkhead**, since Python coroutines are controlled **only after requests enter the process**.

### 15.1. Standard-Library Implementation

```python
import asyncio
from dataclasses import dataclass
from typing import Awaitable, Callable, TypeVar


T = TypeVar("T")


class BulkheadRejected(Exception):
    """Admission rejected: must create zero business side effects."""


class BulkheadWaitTimeout(BulkheadRejected):
    """Admitted to wait queue yet failed to acquire slot before deadline."""


class BulkheadExecutionTimeout(Exception):
    """Task exceeded execution deadline; outcome requires explicit classification."""


@dataclass(frozen=True)
class BulkheadSettings:
    name: str
    active_limit: int
    waiting_limit: int
    wait_timeout_seconds: float
    execution_timeout_seconds: float


class AsyncBulkhead:
    def __init__(self, settings: BulkheadSettings):
        if (
            not settings.name
            or settings.active_limit < 1
            or settings.waiting_limit < 0
            or settings.wait_timeout_seconds <= 0
            or settings.execution_timeout_seconds <= 0
        ):
            raise ValueError("Invalid bulkhead settings")
        self.settings = settings
        self._semaphore = asyncio.BoundedSemaphore(
            settings.active_limit
        )
        self._state_lock = asyncio.Lock()
        self._admitted = 0  # active + waiting, protected by lock
        self._active = 0

    async def snapshot(self) -> tuple[int, int, int]:
        async with self._state_lock:
            pending = self._admitted - self._active
            return self._active, pending, self._admitted

    async def run(
        self, operation: Callable[[], Awaitable[T]]
    ) -> T:
        # Never call operation() before acquiring a slot.
        # This step bounds only work admitted to this bulkhead.
        async with self._state_lock:
            maximum = (
                self.settings.active_limit
                + self.settings.waiting_limit
            )
            if self._admitted >= maximum:
                raise BulkheadRejected(
                    f"{self.settings.name}: admission full"
                )
            self._admitted += 1

        acquired = False
        try:
            try:
                await asyncio.wait_for(
                    self._semaphore.acquire(),
                    timeout=self.settings.wait_timeout_seconds,
                )
                acquired = True
            except TimeoutError as exc:
                raise BulkheadWaitTimeout(
                    f"{self.settings.name}: wait deadline"
                ) from exc

            async with self._state_lock:
                self._active += 1

            try:
                # wait_for requests coroutine cancellation on timeout;
                # uncooperative operations may return late.
                return await asyncio.wait_for(
                    operation(),
                    timeout=self.settings.execution_timeout_seconds,
                )
            except TimeoutError as exc:
                raise BulkheadExecutionTimeout(
                    f"{self.settings.name}: execution deadline"
                ) from exc
            finally:
                async with self._state_lock:
                    self._active -= 1
        finally:
            if acquired:
                self._semaphore.release()
            async with self._state_lock:
                self._admitted -= 1
```

**Platform requirements:** uses modern Python `asyncio` APIs and typing suited for Python 3.11+ as assumed by the example. It lacks priority policies, rate limiting, job durability, distributed capacity, and multi-tenant access controls. In production, adopt battle-tested libraries matched to your framework and concurrency model.

### 15.2. Service Usage Pattern

```python
report_bulkhead = AsyncBulkhead(
    BulkheadSettings(
        name="report-generation",
        active_limit=4,
        waiting_limit=8,
        wait_timeout_seconds=0.1,
        execution_timeout_seconds=8.0,
    )
)

payment_bulkhead = AsyncBulkhead(
    BulkheadSettings(
        name="payment-read",
        active_limit=12,
        waiting_limit=8,
        wait_timeout_seconds=0.05,
        execution_timeout_seconds=1.0,
    )
)


async def get_report(
    verified_actor,
    report_id: str,
    *,
    authorize_report_read,
    generate_report,
):
    # Authentication handled at adapter; object-level authorization here.
    await authorize_report_read(verified_actor, report_id)

    async def work():
        # Keep only the genuinely expensive work inside the bulkhead.
        # When TOCTOU protection is needed, permissions/resources must be
        # re-checked at the data boundary at execution time.
        return await generate_report(
            tenant_id=verified_actor.tenant_id,
            report_id=report_id,
        )

    return await report_bulkhead.run(work)


# Web adapters map BulkheadRejected/BulkheadWaitTimeout to proper overload
# responses, never falsely reporting job completion.
```

This example does not prove authorization remains valid between the check and when `work()` starts. Strict revocation requirements demand **rechecking permissions inside `work()`** or issuing short-lived scoped capabilities enforced by the data service.

### 15.3. Watch Resource Ordering

If `authorize_report_read()` is expensive or hits a networked PDP, attackers can overload it **before reaching the report bulkhead**. Add **pre-auth/authn/authz budgets** at those layers instead of guarding only downstream steps.

Conversely, holding a report slot while waiting seconds on the PDP wastes report capacity. Depending on topology, use **dedicated bulkheads for policy dependencies** and **report generation**, governed by a shared deadline and verified permissions at every hop.

### 15.4. Invariants of the Example

| Invariant | Mechanism |
|---|---|
| Active never exceeds `active_limit` | `BoundedSemaphore` |
| Active + pending never exceeds total cap | `_admitted` under `asyncio.Lock` |
| Zero work queued/started pre-admission | `operation()` invoked only post-`acquire()` |
| Bounded slot wait | `wait_for` around semaphore |
| Bounded execution | `wait_for` around operation coroutine |
| Exceptions/cancellations leak zero slots | `finally` releases and decrements counters |
| Compartments never contend on one semaphore | Distinct `AsyncBulkhead` per workload class |
| No overload -> admin escalation branch | Overload throws explicit exceptions |
| No implicit authorization | Authz stays outside and at data boundaries |

### 15.5. Limitations That Must Not Be Ignored

1. **Single-process scope.** 20 replicas each capped at 4 allow 80 active jobs. If the DB handles only 30, add global quotas or downstream controls.
2. **Does not cap inbound TCP connections.** Enforce ingress/server accept/backlog/body limits.
3. **Does not cap CPU-blocking code** starving the event loop. Use process/thread isolation or truly non-blocking SDKs.
4. **Cancellation is cooperative.** Coroutines can catch/ignore `CancelledError`, and blocking threads/subprocesses keep running. Do not assume resources freed while work remains active.
5. **Not a FIFO/fair scheduler.** Semaphores do not provide per-tenant fairness or guaranteed priority.
6. **Does not guard escaped work.** If `generate_report` spawns background tasks and returns early, the bulkhead releases its slot while work still consumes capacity.
7. **One slot != one DB connection.** If work fans out to 10 RPCs holding 5 DB connections, enforce downstream budgets.
8. **Timeouts != rollbacks.** External side effects may already have committed before cancellation.
9. **No metrics/audit emission built in.** Instrument appropriately per runtime and scope.
10. **No graceful shutdown/draining.** Production requires draining in-flight tasks, controlled cancellation, and protecting durable work.

## 16. Unit Testing the Bulkhead: Overload, Timeouts, Cancellations

Tests below use standard-library `asyncio.run` and `asyncio.Event`. Move `test_...` functions into your project's test runner; do not assume they have already been executed here.

### 16.1. Reject When Full Without Running New Operations

```python
async def scenario_rejects_when_active_full():
    bulkhead = AsyncBulkhead(
        BulkheadSettings("test", 1, 0, 0.1, 5.0)
    )
    entered = asyncio.Event()
    release = asyncio.Event()
    started_unauthorized = False

    async def long_work():
        entered.set()
        await release.wait()
        return "done"

    async def should_not_start():
        nonlocal started_unauthorized
        started_unauthorized = True
        return "not allowed to run"

    first = asyncio.create_task(bulkhead.run(long_work))
    await entered.wait()
    try:
        await bulkhead.run(should_not_start)
        assert False, "Over capacity but accepted"
    except BulkheadRejected:
        pass
    assert started_unauthorized is False
    release.set()
    assert await first == "done"
    assert await bulkhead.snapshot() == (0, 0, 0)


def test_rejects_without_side_effect():
    asyncio.run(scenario_rejects_when_active_full())
```

### 16.2. Bounded Waiting and Wait Deadline

```python
async def scenario_waiter_times_out_without_leaking_slot():
    bulkhead = AsyncBulkhead(
        BulkheadSettings("test", 1, 1, 0.01, 5.0)
    )
    entered = asyncio.Event()
    release = asyncio.Event()
    started_waiter = False

    async def long_work():
        entered.set()
        await release.wait()

    async def waiting_work():
        nonlocal started_waiter
        started_waiter = True

    first = asyncio.create_task(bulkhead.run(long_work))
    await entered.wait()
    try:
        await bulkhead.run(waiting_work)
        assert False, "Waiter unexpectedly got a slot"
    except BulkheadWaitTimeout:
        pass
    assert started_waiter is False
    active, pending, admitted = await bulkhead.snapshot()
    assert (active, pending, admitted) == (1, 0, 1)
    release.set()
    await first
    assert await bulkhead.snapshot() == (0, 0, 0)


def test_wait_deadline_and_cleanup():
    asyncio.run(scenario_waiter_times_out_without_leaking_slot())
```

### 16.3. Execution Timeout and Coroutine Cancellation

```python
async def scenario_execution_timeout_cleans_up():
    bulkhead = AsyncBulkhead(
        BulkheadSettings("test", 1, 0, 0.1, 0.01)
    )

    async def never_complete():
        await asyncio.Event().wait()

    try:
        await bulkhead.run(never_complete)
        assert False, "Execution timeout did not trigger"
    except BulkheadExecutionTimeout:
        pass
    assert await bulkhead.snapshot() == (0, 0, 0)


def test_execution_deadline_cleanup():
    asyncio.run(scenario_execution_timeout_cleans_up())
```

**Warning:** this proves a **cooperatively cancelling** coroutine releases its slot. It does not prove an outbound partner HTTP request rolled back or a blocking DB thread stopped. Verify those via integration tests with idempotency/reconciliation and OS/DB resource profiling.

### 16.4. Congestion in One Compartment Does Not Block Another

```python
async def scenario_reports_cannot_block_payments():
    reports = AsyncBulkhead(
        BulkheadSettings("reports", 1, 0, 0.1, 5.0)
    )
    payments = AsyncBulkhead(
        BulkheadSettings("payments", 1, 0, 0.1, 1.0)
    )
    started = asyncio.Event()
    release = asyncio.Event()

    async def busy_report():
        started.set()
        await release.wait()
        return "report done"

    async def payment_read():
        return "payment ok"

    report_task = asyncio.create_task(reports.run(busy_report))
    await started.wait()
    assert await payments.run(payment_read) == "payment ok"
    try:
        await reports.run(busy_report)
        assert False, "Reports should be full"
    except BulkheadRejected:
        pass

    release.set()
    assert await report_task == "report done"
    assert await reports.snapshot() == (0, 0, 0)
    assert await payments.snapshot() == (0, 0, 0)


def test_workload_bulkheads_are_separate():
    asyncio.run(scenario_reports_cannot_block_payments())
```

### 16.5. Cancellation Leaks Zero Permits

```python
async def scenario_cancelled_holder_releases_slot():
    bulkhead = AsyncBulkhead(
        BulkheadSettings("test", 1, 0, 0.1, 5.0)
    )
    started = asyncio.Event()

    async def waiting_operation():
        started.set()
        await asyncio.Event().wait()

    task = asyncio.create_task(bulkhead.run(waiting_operation))
    await started.wait()
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass
    assert await bulkhead.snapshot() == (0, 0, 0)

    async def next_operation():
        return "ok"

    assert await bulkhead.run(next_operation) == "ok"


def test_cancellation_does_not_leak_slot():
    asyncio.run(scenario_cancelled_holder_releases_slot())
```

### 16.6. Concurrent Peak Test Respects Cap

```python
async def scenario_parallel_tasks_respect_limit():
    bulkhead = AsyncBulkhead(
        BulkheadSettings("test", 2, 20, 1.0, 1.0)
    )
    active = 0
    peak = 0

    async def work():
        nonlocal active, peak
        active += 1
        peak = max(peak, active)
        try:
            await asyncio.sleep(0.001)
            return "ok"
        finally:
            active -= 1

    results = await asyncio.gather(
        *(bulkhead.run(work) for _ in range(12))
    )
    assert results == ["ok"] * 12
    assert 1 <= peak <= 2
    assert await bulkhead.snapshot() == (0, 0, 0)


def test_concurrency_limit_and_cleanup():
    asyncio.run(scenario_parallel_tasks_respect_limit())
```

### 16.7. Integration Testing After Wiring Real APIs

Unit tests fall short when:

- Frameworks spawn thousands of request tasks before the entrypoint.
- Blocking SDKs/CPU loops ignore cancellation.
- Sum of per-Pod limits exceeds downstream quotas.
- Tenants rotate identities to evade quotas.
- Work spawns silently as detached tasks/threads outside `run()`.
- Overloaded requests fail **after** enqueueing financial commands.
- Audit/PDP/KMS share an underlying pool saturated elsewhere.
- Client/gateway retries multiply arrival rates.

Run **integration, load, and fault-injection tests** at real resource consumption points.

## 17. Kubernetes: Infrastructure Isolation Complementing Application Bulkheads

**Note:** Kubernetes bounds compute resources and scheduling; it **does not replace** per-tenant concurrency, object authorization, or HTTP admission.

### 17.1. ResourceQuota for a Reporting Namespace

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: report-resource-budget
  namespace: reports
spec:
  hard:
    requests.cpu: "8"
    requests.memory: 16Gi
    limits.cpu: "16"
    limits.memory: 32Gi
    pods: "20"
```

This manifest illustrates cluster-level namespace limits for `reports`; it does not cap a tenant at 20 requests or prevent one report query from saturating DB CPU. Effective quotas require matching Pod requests/limits, namespace boundary controls, and working admission controllers.

### 17.2. Deployment with Requests/Limits

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: report-api
  namespace: reports
spec:
  replicas: 2
  selector:
    matchLabels:
      app: report-api
  template:
    metadata:
      labels:
        app: report-api
    spec:
      containers:
        - name: report-api
          image: registry.example.test/report-api@sha256:REPLACE_WITH_DIGEST
          ports:
            - containerPort: 8080
          resources:
            requests:
              cpu: 500m
              memory: 512Mi
            limits:
              cpu: "2"
              memory: 2Gi
```

This is an **illustrative manifest** using a placeholder digest. Production deployments require signed/verified images, dedicated service accounts/IAM, probes, Pod security standards, NetworkPolicies, HPA/VPA, PodDisruptionBudgets, and cluster quotas. CPU limits can trigger **throttling** and latency spikes; memory limits trigger **OOMKills**. Always load-test before setting numbers.

### 17.3. Is Splitting Node Pools Enough?

Dedicated node pools reduce CPU/memory contention between reports and payments. Still ask:

- Are brokers, databases, DNS, caches, control planes, and networks still shared?
- Do taints/tolerations/affinities actually keep reports off payment nodes?
- Can autoscaling push total DB connections past quota?
- Do report Pods hold distinct IAM/DB roles and secrets instead of sharing payment credentials?
- During node failures, can pods reschedule onto payment nodes and break isolation?
- Does ingress keep admitting unbounded report requests even when report nodes die?

### 17.4. Autoscaling Can Amplify Downstream Load

If every replica holds 20 DB connections, scaling from 4 to 20 replicas surges demand to 400 connections against unchanged DB capacity. Pair autoscaling with **global downstream budgets**, load shedding, and stable control loops so you do not **push the bottleneck downstream**.

### 17.5. CPU-Heavy Tasks

Offloading heavy work to separate queues and worker processes with CPU/memory limits often outperforms an `asyncio` semaphore inside the web server. Place the **bulkhead around the real bottleneck**, not merely whatever library you happen to use.

## 18. Multi-Tenant Bulkheads: Fairness, Quotas, and Anti-Spoofing

### 18.1. Two-Tier Quota Design

Logical example:

```text
Global paid-work capacity:
  active <= 100
  pending <= 200

Per-verified-tenant:
  active <= 5
  pending <= 10

Within a tenant:
  payments active <= 3
  exports active <= 2
  support operations have separate protected allocation
```

Enforce all bounds via **one fully informed scheduler/admission authority**, or ordered layers proven deadlock- and HOL-free. Never stack four ad-hoc semaphores and assume global fairness.

### 18.2. Weighted Fair Scheduling

If premium tenants receive higher weights, divide capacity by **verified weights** while guaranteeing minimum service for smaller tenants. A tenant firing 1,000 requests must not claim 1,000 shares simply by creating 1,000 user accounts.

### 18.3. Unauthenticated Traffic Must Not Drain Tenant Quotas

- Pre-auth: enforce global/edge IP/connection/size caps without keying on client-supplied tenant IDs.
- Post-auth: apply quotas to verified tenant/workload identities.
- On work creation: check action/resource tenant ownership, not just a tenant label.
- For delegation/support: derive tenant and priority from verified grants/policies, never `X-Act-As`.

### 18.4. Hard-to-Quantify Workloads

A report scanning 1,000 complex tables differs vastly from a tiny summary. Counting both as "1 slot" fakes fairness. Use **cost-based admission** (bytes, query plan, estimated compute), bounded fan-out, and telemetry-driven calibration. Client-submitted cost estimates must be normalized and ignored as authority so attackers cannot pass `cost=1`.

### 18.5. Avoid Unbounded Per-Tenant State

Creating an in-memory `Semaphore` per **client-supplied tenant ID** lets attackers exhaust memory with millions of fake IDs without running real jobs. Require verified identities, hard caps on active tenant state entries, TTL cleanup, global quotas, and pre-allocation admission checks.

## 19. Failure Cascades and How Bulkheads Stop Propagation

A common cascade:

```mermaid
flowchart LR
    S["Slow partner"] --> H["RPCs hold connections"]
    H --> C["Payment workers occupied"]
    C --> Q["Queues + upstream retries swell"]
    Q --> CPU["CPU/memory/sockets/DB exhausted"]
    CPU --> AUTH["Login/admin/health slow down"]
    AUTH --> O["Hard to recover, blast radius grows"]
    B["Dedicated dependency cap + timeout + circuit breaker"] -. "Stops" .-> H
    L["Admission + bounded queue + retry budget"] -. "Stops" .-> Q
    R["Reserved control plane / security capacity"] -. "Protects" .-> AUTH
```

Bulkheads cut off specific edges, yet every boundary still needs queue-depth bounds and timeout side-effect handling.

### 19.1. Shared Dependency Failure

Suppose `reports` allows only 8 concurrent RPCs, yet each holds 100 MB of heap for 30 seconds on a 512 MB pod—8 slots still OOM the pod. Size concurrency from the **actual resource footprint** of each task. Variable-memory jobs require byte/cost budgets or process-level bounds.

### 19.2. Priority Inversion

A high-priority request can stall waiting on a DB lock held by a low-priority task. Splitting thread pools is not enough; inspect transaction length, lock ordering, query budgets, and shared locks. Never "solve" priority inversion by handing the high-priority service DB superuser rights.

### 19.3. Starvation and Fairness

Always favoring payments unconditionally can **starve reports/exports forever** under steady busy traffic. Where reports carry an SLA, reserve minimum capacity, age waiting jobs, bound priority dominance, and test compromise policies.

### 19.4. Regional Failover

When region A goes down, shifting traffic to region B can **double B's load**. B needs admission limits, global/regional quotas, and failover playbooks. When capacity falls short, preserve critical tasks and reject/defer excess under control. Never disable RLS/authorization or route sensitive data through unapproved regions to "save" throughput.

## 20. Operational Controls: Configuring and Governing Bulkhead Changes

### 20.1. Who Can Modify Quotas?

Quotas are control-plane policy. Letting arbitrary workloads raise `max_active` or honoring `X-Set-Limit: 100000` breaks the bulkhead.

- Store quota config in an authoritative source with proper approvals.
- Runtimes load versioned/expiring policies rather than client headers.
- IAM separates viewing metrics, proposing quota changes, and approving/deploying quotas.
- Quota edits require audits, justification, TTLs, rollback, and change bounds.
- Never fall back to `unlimited` if config loading fails.
- Block rolling back to weak revoked policies.

### 20.2. Pool Sizes Can Be Security-Sensitive

Changing `report_worker_count: 2 -> 200` is not harmless performance tuning: it can starve the payment DB, amplify data extraction, or let one tenant push massive load. Require security architecture review for changes **past risk thresholds**.

### 20.3. Config Versioning and Fail-Secure Defaults

If loading quota configs fails:

- Use last-known-good strictly within approved age, issuer, and scope bounds.
- Otherwise apply a **verified conservative ceiling**, never `None = unbounded`.
- If workload or config-authority identity cannot be verified, never claim admin privileges.
- Emit metrics/alerts for config drift and policy mismatches.
- Reject rolled-back stale quota bundles if anti-rollback policy applies.

### 20.4. Size Audit Capacity Appropriately

A service emitting 10,000 overload rejections/sec can flood the audit sink. Never log full raw payloads per rejection or block successful transactions behind audit queues. Aggregate rejection metrics while preserving mandatory audits for sensitive actions per policy; separate **operational telemetry** from **security audit obligations**.

## 21. Bulkhead Test Matrix BI01–BI40

| ID | Scenario | Expected outcome |
|---|---|---|
| BI01 | Normal request within payment limits | Executes and preserves policy/authz |
| BI02 | Report active reaches max | Next report request cannot steal a payment slot |
| BI03 | Report waiting reaches max | Admission rejects immediately; zero expensive work starts |
| BI04 | Wait exceeds deadline | Rejected/timed out per contract; zero leaked slots |
| BI05 | Execution exceeds deadline | Cancelled/cleaned up per policy; accurate resource tracking |
| BI06 | Coroutine cancelled mid-work | Permit/counter released |
| BI07 | Handler throws exception | Permit/counter released |
| BI08 | Task ignores cancellation | Real resource caps not falsely marked free early |
| BI09 | 100 concurrent calls with `active_limit=2` | Peak active never exceeds 2 in one process |
| BI10 | Two Pods each with `active=10` | Combined downstream connections stay controlled |
| BI11 | Replicas scale 2 -> 20 | Global DB/partner quotas hold |
| BI12 | Tenant A bursts reports | Tenant B / payment p99 stays within test target |
| BI13 | Client spoofs `X-Tenant-Id` premium | Unverified header never raises quota |
| BI14 | Client spoofs `X-Priority: admin` | Cannot enter protected admin bulkhead |
| BI15 | Anonymous flood hits authn pre-classification | Pre-auth limits shield IdP/PDP |
| BI16 | Verified tenant rotates user IDs | Tenant-level budget still holds |
| BI17 | Millions of fake tenant IDs | Zero unbounded per-tenant semaphore state |
| BI18 | Report fans out 1,000 RPCs | Per-hop fan-out budget stops overload |
| BI19 | Outbound partner stalls 10 s | Partner bulkhead bounds impact; unrelated dependencies stay healthy |
| BI20 | Circuit breaker opens on partner faults | No retry storm; accurate domain error state |
| BI21 | Client + gateway + service all retry | Combined attempts stay bounded |
| BI22 | Report DB pool exhausted | Payment DB reserved capacity remains intact |
| BI23 | Reports saturate shared DB locks/IOPS | Shared failure point detected; query budget enforced |
| BI24 | Report queue under count cap yet full bytes | Byte/retention bounds hold |
| BI25 | Worker hits poison message | Bounded retries + DLQ; does not wedge all workers |
| BI26 | Broker redelivers after lost ACK | Idempotency/inbox stops duplicate side effects |
| BI27 | API times out after job commit | Never claims guaranteed failure; safe retry |
| BI28 | Payment partner times out post-transfer | `unknown`/reconcile; never retries blindly |
| BI29 | PDP/IdP overloaded | No `allow-on-error`; authz stays enforced |
| BI30 | Mandatory audit sink unavailable | Never reports false success or drops audit obligations |
| BI31 | KMS/certificate dependency slow | TLS verification stays on; no shared admin keys |
| BI32 | App cache/bulkhead config missing | Conservative fallback; never unlimited |
| BI33 | Quota policy revision rolled back | Never revives forbidden unlimited settings |
| BI34 | Admin must revoke account during report flood | Protected control capacity works with authn/SoD |
| BI35 | High-priority request waits on long DB lock | Priority inversion detected; critical section bounded |
| BI36 | Low-priority workload starved continuously | Fair/minimum budget per SLO prevents permanent starvation |
| BI37 | Region A down; failover to B | Global/regional admission, residency, and integrity hold |
| BI38 | K8s report Pod OOMKilled | Payments/sibling services in separate fault domains keep running |
| BI39 | Rejected requests get HTTP `503/429` | Zero unauthorized DB/queue/external side effects |
| BI40 | Rolling deploy/rollback alters pools/quotas | Zero bypasses, permit leaks, or stale policies |

### 21.1. Verifying Real Fault Containment

Bulkhead load tests must measure **both sides simultaneously**:

- **Fault source:** report overload level, dependency slowdown, rejection rate, queue depth, retry counts, resource usage.
- **Protected functions:** payment p95/p99, error rates, free DB connections, authn/PDP latency, admin revocation responsiveness, transaction integrity.

If reports return `503` yet payments also time out, your bulkhead **has not contained faults at the shared dependency**.

### 21.2. Side-Effect Verification

For rejected, timed-out, or cancelled requests, inspect:

1. Were new DB rows written or versions/counters incremented?
2. Did the outbox emit sensitive events before admission succeeded?
3. Did the queue ACK a durable job? If so, the response must match.
4. Did the partner sandbox receive a payment instruction?
5. Were policies or grants skipped under overload?
6. Did audits record actor, tenant, action, and outcome?
7. Were slots, connections, and threads reclaimed after cleanup?
8. Across other Pods or regions, did retries/failover push backlogs or quotas past ceilings?

### 21.3. Sample Test Result Template

```text
TEST_ID: BI12
ENVIRONMENT: staging isolation test, synthetic data
FAULT: tenant-A sends 500 RPS reports, downstream latency 10 s
BASELINE: payment 120 RPS, payment p99 < 400 ms (test target)
BULKHEAD: reports active=8, pending=16, wait=100 ms
EXPECTED:
  - report active <= 8 on measured instance
  - report pending <= 16 on measured instance
  - payment p99 and error rate meet assumed SLO
  - payment DB/IdP/Audit preserve reserved capacity
  - rejected reports enqueue zero unauthorized side effects
OBSERVED: <fill in after execution>
EVIDENCE: <metrics, traces, DB/outbox diff, policy/audit logs>
RESULT: <PASS/FAIL>
OWNER: <executor>
```

Thresholds in this template are **hypothetical**, not observed run outputs. Never mark `PASS` before executing tests, and never inject disruptive faults into production without authorization.

## 22. Case Study: Reports Blocking a Payment System

### 22.1. Context

A multi-tenant SaaS runs:

- Payment APIs `POST /payments` and `GET /payments/{id}`.
- Report API `POST /reports/export`, supporting large CSVs.
- Support/admin console to revoke accounts, tune quotas, and mitigate incidents.
- PostgreSQL primary, one read replica, Redis, message broker, and payment provider.
- 10 monolith API replicas, each with 100 threads and a 50-connection DB pool.
- Report and settlement workers sharing one FIFO queue and consumer group.
- Retries across gateway, app, and partner adapter.
- Tenant ID read from `X-Tenant` and priority from `X-Priority`.
- Authorization helper temporarily returning `allow` on PDP slowdown to "keep checkout moving."
- No queue byte caps, retry budgets, or dedicated admin headroom.

### 22.2. Simulated Incident

1. Tenant A triggers 2,000 report exports, each querying ~60 seconds.
2. Reports seize every monolith DB connection and thread slot.
3. Payment requests time out; clients retry simultaneously.
4. Gateway retries multiply actual backend requests.
5. Broker queue fills with report jobs; settlement events sit stuck behind them.
6. Admin console cannot even log in to tighten quotas.
7. PDP timeouts trigger fail-open authorization branches.
8. Payment partner timeouts trigger retries risking duplicate transfers.

This is a **simulated exercise**, not a real production postmortem. Numbers illustrate cascade mechanics when resource bounds are absent.

### 22.3. Root-Cause Analysis

| Component | Legacy design | Impact | Remediation |
|---|---|---|---|
| Ingress | No global/pre-auth budget | Floods drain resources before authn | Pre-auth caps, identity-based quotas |
| Tenant quota | Trust `X-Tenant` header | Callers switch quota namespaces | Verified tenant identity, global + tenant budgets |
| Workload workers | Reports/payments share one pool | Head-of-line blocking, starvation | Separate pools and queues |
| DB connections | Uncoordinated 50/replica pools | Aggregate connections exceed DB capacity | Per-class/cluster DB budgets |
| Report queries | No query/row/byte limits | CPU/IOPS and lock contention | Resource caps, indexes, replica or isolation |
| Partner retries | Multi-layer immediate retries | Retry storms and duplicate risk | Retry budgets, backoff/jitter, idempotency |
| PDP outage | Allow-on-timeout | Security fail-open | Reserved policy capacity, fail-secure |
| Admin | Shares all capacity with batches | Cannot revoke/mitigate | Protected control-plane capacity |
| Broker FIFO | Reports queue ahead of settlements | Payment events stall | Separate queues / fair scheduling |
| Unbounded backlog | Queue grows infinitely | Memory/storage and latency spike | Bounded count/bytes/age |
| Side effects | Timeouts treated as failed | Retries risk duplicate transfers | Durable operation state, outbox/reconcile |
| Monitoring | Tracks average latency only | Hides payment tail collapse | p99, queue waits, DB reserves, rejections |

### 22.4. Target Architecture

```mermaid
flowchart LR
    EXT["Clients / tenants"] --> EDGE["Edge: connection/rate/size caps"]
    EDGE --> ID["Authn + PDP with protected budget"]
    ID --> ADM{"Verified tenant/action/cost class"}
    ADM --> PAY["Payment bulkhead: dedicated capacity"]
    ADM --> REP["Report bulkhead: bounded admission"]
    ADM --> OPS["Support/admin: JIT protected reserve"]
    PAY --> PDB[("Payment DB/transaction budget")]
    REP --> RDB[("Report read pool / query budget")]
    REP --> RQ[("Bounded export queue")]
    RQ --> RW["Report worker node pool"]
    PAY --> OUT[("Transactional outbox / settlement queue")]
    OUT --> SW["Settlement worker + partner quota"]
    SW --> PARTNER["Payment provider, idempotency key"]
    OPS --> CTRL[("Secure control plane / audit")]
    PDB --> AUD[("Mandatory audit")]
    RDB --> MET["Metrics / queue / latency"]
    CTRL --> MET
```

### 22.5. Actionable Remediation Plan

1. **Inventory** all shared resources: threads, CPU, DB connections, locks, KMS/PDP, brokers, partner quotas, memory, and network.
2. **Define security invariants:** overload never yields unauthorized `PERMIT`; never record payments without durable authority; retries never double-pay.
3. **Classify workloads:** payments, reports, support/control, authn/security, maintenance; inspect queues and fan-out.
4. **Harden edge/pre-auth:** connections, sizes, request rates, expensive-parser budgets.
5. **Remove header-based tenant/priority:** rely on verified identities, grants, and policies.
6. **Add bounded admission** by global + tenant + class; specify overload errors.
7. **Isolate report work** into dedicated queues/consumers/nodes/DB budgets and limit SQL query cost.
8. **Isolate settlement flows** using durable outboxes, inboxes/idempotency, and partner retry budgets.
9. **Bound per-replica and cluster-wide** pools, accounting for downstream ceilings during autoscale/failover.
10. **Add per-dependency timeouts/breakers/retries** without retry amplification.
11. **Reserve control-plane/security headroom**, preserving authz/approvals/audits/JIT with zero bypasses.
12. **Run fault injection** per BI01–BI40, measuring payment p99, rejected reports, DB pool usage, and side effects.
13. **Roll out progressively via canaries** with SLO alerts and versioned config rollbacks.
14. **Maintain runbooks** for bulkhead saturation, DB overload, queue backlogs, regional failover, and incident audits.

### 22.6. Key Trade-Offs

- **Hard isolation** shrinks blast radius yet leaves one pool idle while another is full (underutilization).
- **Dynamic capacity borrowing** boosts utilization yet requires safe reclamation and headroom guarantees.
- **Overly low quotas** raise rejections and trim valid throughput; overly high quotas allow saturation.
- **Separate clusters/nodes** raise infrastructure and operational cost while shared dependencies may persist.
- **Strongly consistent global quotas** cost network latency/availability; eventual counters risk transient regional overshoot.
- **Strict fail-secure** may temporarily pause features during policy outages, yet prevents turning downtime into unauthorized access.

## 23. Sample Architecture Decision Record (ADR)

> **ADR-SEC-AVAIL-006 — Bulkhead Isolation for APIs, Jobs, and Dependencies**
>
> **Context:** Multi-tenant SaaS shares API workers, DB pools, message brokers, outbound partner sockets, and control-plane capacity. Long report jobs can starve payments, trigger retry storms, and lock out admins.
>
> **Objective:** Slow tenants, workloads, or dependencies must not violate critical-path SLOs past fault budgets; overload must be shed **before expensive work**, causing zero unauthorized side effects or skipped authn/authz.
>
> **Options:** (A) Shared pools + autoscaling without hard caps; (B) Isolated single per-workload semaphores; (C) Layered global/tenant/class admission, bounded active+pending, dedicated downstream budgets, and failure-aware retries; (D) Fully separate physical infrastructure for every workload.
>
> **Decision:** Adopt C as the baseline; apply D selectively to high-risk fault domains where cost/SLO justify it. Reports/exports and settlements get separate queues and worker/DB budgets. Security/ops control planes receive protected minimum capacity governed by IAM/JIT.
>
> **Trust boundaries:** Pre-auth edge caps, then verified tenant/action/priority; separate workload identities and DB/partner credentials. Zero trust in client quota headers, zero permanent unlimited overrides or unconditional admin fallbacks.
>
> **Admission:** Bound concurrency, waiting counts/bytes, wait deadlines, execution deadlines, total retry budgets, downstream fan-out, and overload error responses. HTTP and async jobs enforce idempotency and outcome contracts.
>
> **Failure handling:** Report saturation -> reject/defer reports without touching payment budgets; slow dependencies -> bounded concurrency + timeouts/circuit breakers; PDP/KMS/audit outages -> fail secure per policy; external side-effect timeouts -> `unknown`/reconcile rather than blind retries.
>
> **Capacity:** Size to throughput, latency percentiles, resource footprints, downstream global ceilings, and regional failover load. Never rely solely on per-replica caps or assume autoscaling fixes everything.
>
> **Trade-offs:** Adds quota governance, load classification, fair scheduling, partitioning, metrics, and operational complexity; dedicated pools may sit underutilized in exchange for clean fault containment.
>
> **Evidence:** Tests BI01–BI40 covering report saturation, payment p99, rejection/side-effect behavior, cancellation cleanup, queue backlogs, DB locks, partner faults, authz dependencies, multi-region, and rollbacks.
>
> **Residual risks:** Shared DB CPU/locks, broker/control-plane outages, unbounded client/network fan-out, quota misconfigurations, priority inversion, high-cardinality tenant state, slow cancellations, and global budget drift—all assigned owners and review schedules.

## 24. Pre-Deployment Checklist

- [ ] Mapped **trust, resource, failure, and authority boundaries** across all critical flows.
- [ ] Inventoried CPU, memory, threads, tasks, sockets, DB connections/locks, queues, KMS/PDP, audits, and partner quotas.
- [ ] Classified latency-sensitive, batch, background, support/admin, security-critical, and maintenance workloads.
- [ ] Enforced **global budgets** plus per-tenant/per-class quotas rather than per-pod semaphores alone.
- [ ] Verified tenant/priority/workload identities instead of trusting `X-Tenant` or `X-Priority` headers.
- [ ] Bounded edge/pre-auth request rates, sizes, connections, and parsing costs before expensive dependencies.
- [ ] Enforced active **and** pending caps on every bulkhead; bounded queue counts, bytes, and ages.
- [ ] Specified wait and execution timeout contracts; zero infinite waits or runs.
- [ ] Verified exceptions, cancellations, and shutdowns release permits and connections reliably.
- [ ] Verified slots never release early while background/native threads or external calls keep running.
- [ ] Checked fan-out and retry amplification across every hop, not just inbound calls.
- [ ] Enforced bounded retry attempts, exponential backoff with jitter, and shared business-operation deadlines.
- [ ] Scoped circuit breakers and timeouts per dependency rather than sharing one coarse breaker across unrelated features.
- [ ] Scoped DB client pools per workload and ensured total connections across all replicas fit within global DB capacity.
- [ ] Protected DB CPU/IOPS/locks server-side rather than relying solely on client connection counts.
- [ ] Separated/fair-scheduled report and settlement queues and consumer groups; ensured DLQs offer no bypass.
- [ ] Ensured durably ACKed work is never silently dropped under saturation.
- [ ] Protected side effects via idempotency/inbox/outbox/reconciliation on timeouts, retries, and broker redeliveries.
- [ ] Protected control-plane/security headroom with identity/IAM/JIT, never admin backdoors.
- [ ] Confirmed PDP/IdP/KMS/audit faults never drop signatures, TLS, or authorization or default to `PERMIT`.
- [ ] Enforced authority, versioning, approvals, auditing, and conservative fallbacks for bulkhead config.
- [ ] Aligned Kubernetes requests/limits, namespace quotas, scheduling, readiness, and scaling with fault domains.
- [ ] Verified autoscaling and failover cannot overrun DB, partner, KMS, or broker quotas.
- [ ] Enforced per-tenant fairness, critical headroom, and non-starvation bounds.
- [ ] Monitored p95/p99 latencies, active/pending slots, reject rates, wait times, cleanup, dependency quotas, and error budgets.
- [ ] Verified overload tests observe **both failing compartments and protected compartments**.
- [ ] Covered fake headers, policy outages, cancellations, retries, queue overflow, multi-region, and shared-resource contention in negative tests BI01–BI40.
- [ ] Audited **real side effects** in DBs, outboxes, partner sandboxes, and audits after `429/503`/timeouts.
- [ ] Maintained runbooks for tuning/revoking quotas, traffic shifting, canaries/rollbacks, and backlog recovery.
- [ ] Documented ADRs, bulkhead owners, SLOs/SLIs, and post-change review triggers.

## 25. Practical Exercises

### 25.1. Exercise 1 — Choosing Bulkheads

An API handles order intake, PDF export, and file virus scanning. All three share 100 threads and one 40-connection DB pool. Virus scans occasionally take 60 seconds.

Propose:

- Which pools must be separated?
- Why raising threads from 100 to 300 likely will not help?
- Should virus scanning run in an isolated process?
- What minimum reserves do payments and authentication require?
- Which metrics prove isolation achieved its goal?

### 25.2. Exercise 2 — Load-Based Sizing

A service handles 90 RPS of light requests at 120 ms mean latency plus 4 RPS of report jobs averaging 8 seconds. Compute **theoretical steady-state mean concurrency** via Little's Law:

```text
light average concurrency ≈ 90 * 0.12 = 10.8
report average concurrency ≈ 4 * 8 = 32
```

Explain why 32 is not a safe hard limit, and how to pick headroom from p99s, DB connections, CPU, bursts, backlogs, and SLOs. Analyze how behavior shifts if report jobs slow down 10x.

### 25.3. Exercise 3 — Bounding Waiting

A service configures `active_limit=8`, `waiting_limit=20`, and `wait_timeout=80 ms`, yet ingress accepts 100,000 unbounded HTTP connections. Explain why OOM risk remains and add pre-admission edge/runtime controls.

### 25.4. Exercise 4 — Side Effects After Timeout

A payment provider receives and commits a transfer, yet the response drops and the app returns `503` on timeout. Design an API with **operation IDs, `UNKNOWN/PENDING` states, idempotency keys, and reconciliation** so retries never issue a duplicate transfer.

### 25.5. Exercise 5 — Spoofed Quotas

An attacker sends `X-Tenant-Id=enterprise` and `X-Priority=emergency`. Identify where identity, plan, and priority must be verified and how to reject the request **before** allocating high-tier resources.

### 25.6. Exercise 6 — Multi-Region

Region A carries 80% of traffic and region B carries 20%. When A fails, B absorbs 100% of traffic while DB and partner quotas remain unchanged. Propose an admission/failover/load-shedding policy protecting checkout, admin, and data-residency rules.

### 25.7. Exercise 7 — Control-Plane Outage Test

While report queues surge, the admin console must still revoke compromised credentials. Design a test specifying actors, endpoints, latency SLOs, protected budgets, PDP/audits, side effects, and how to prove JIT admin cannot turn into a backdoor.

## 26. Self-Check Questions

**1. How do bulkheads differ from circuit breakers?** Bulkheads bound resources occupied by a task group; circuit breakers halt repeated calls to failing dependencies. They complement rather than replace each other.

**2. Does a semaphore of 10 guarantee at most 10 waiting requests?** No. Without admission/waiting bounds, coroutines waiting on the semaphore can grow indefinitely.

**3. Can per-tenant concurrency caps work without a global cap?** Rarely safely at scale; the sum of per-tenant allocations can exceed global downstream capacity.

**4. Should client-sent tenant IDs or priorities select bulkheads?** No. Derive them strictly from verified identity and policy.

**5. If the PDP times out under load, may we skip authorization to let requests pass?** No. Dependency faults never mint permissions; reserve authz capacity or fail secure by policy.

**6. Does `503` guarantee the job never executed?** Not if returned after enqueueing or triggering an external side effect. Maintain explicit state/idempotency contracts.

**7. Does Kubernetes `ResourceQuota` prevent one tenant from draining the DB?** No. It bounds namespace Kubernetes objects/compute, not request rates, query complexity, DB CPU, or IAM.

**8. Is autoscaling sufficient to handle overload?** No. Scale-out lags, downstream quotas stay fixed, and shared dependencies remain exposed; scaling can amplify load onto DBs/partners.

**9. Does splitting report and payment workers fully protect payments?** Not if they still share DB locks/IOPS, brokers, IdPs, or host resources; verify true fault boundaries.

**10. Why avoid immediate retries after `429/503`?** Synchronized client retries trigger retry storms; use backoff/jitter, retry budgets, and idempotency.

**11. Do bulkheads limit the blast radius of a compromised workload?** They curb resource consumption, yet never replace IAM, process sandboxes, DB grants, secret isolation, or authorization.

**12. What must we measure to prove a bulkhead works?** Not just rejections in the overloaded compartment—verify latency, error rates, and resource headroom in **protected** compartments alongside failure-mode side-effect integrity.

## 27. Summary

Bulkhead isolation transforms systems from "first-come drains everything" into **explicit resource budgets with testable blast boundaries**. Every solid bulkhead covers six essentials:

1. **Right scope:** tenant, workload, dependency, control plane, trust/failure domains.
2. **Right resource bounds:** active, pending, queue bytes/age, DB/CPU/IO, fan-out, and retries.
3. **Right admission point:** prior to expensive work and backed by verified identities.
4. **Fail-secure behavior:** missing permissions, signatures, audits, or policies never turn into `PERMIT` under overload.
5. **Side-effect contracts:** clear separation across rejections, timeouts, cancellations, durable ACKs, and idempotency.
6. **Concrete evidence:** load and fault tests proving blast radius, critical-path p99, and recovery capacity.

**Key takeaway:** A bulkhead is neither a lone semaphore nor a scale-out command. It is an architectural commitment ensuring **one tenant, one heavy task, one slow dependency, or one local fault can never hijack the resources and control authority of the entire platform**. Combined with bounded admission, queue/DB budgets, workload isolation, backpressure, controlled retries, least-privilege runtimes, and fail-secure policies, systems keep critical operations running without sacrificing security to hide overload.
