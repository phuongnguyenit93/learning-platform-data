# Defending Against Abuse of Resource-Intensive Functions

## Learning Objectives

After this lesson, you will be able to:

1. Identify **resource-exhaustion abuse**: seemingly valid requests or jobs that consume CPU, RAM, database connections, I/O, network, storage, queues, or third-party spend beyond budget.
2. Distinguish legitimate traffic spikes, performance bugs, **Denial of Service (DoS)**, **Economic Denial of Sustainability (EDoS)**, privilege abuse, and repeated async operations.
3. Choose **resource budgets** and admission policies by actor, tenant, workload, endpoint, cost weight, and system state—never relying purely on IP-based rate limits.
4. Design **cost-aware rate limiting, quotas, concurrency limits, timeouts, backpressure, fair scheduling, bounded queues, cancellation, and circuit breakers** at proper boundaries.
5. Protect operations with high fan-out or unpredictable input complexity such as search, reports, PDF exports, uploads/decompression, image processing, regexes, GraphQL, bulk APIs, and AI inference.
6. Apply **authentication, function/resource authorization, least privilege, safe defaults, and defense in depth** so a compromised account or workload cannot starve peer tenants.
7. Write controlled load/abuse tests, define fail-secure degradation, use telemetry to spot incidents, and author pre-deployment ADRs and checklists.

## 1. Scenario: One Valid Request Drains the Entire Platform

A multi-tenant document management SaaS exposes:

```http
POST /api/reports/generate HTTP/1.1
Host: reports.example.invalid
Authorization: Bearer <VALID_USER_TOKEN>
Content-Type: application/json

{
  "tenantId": "tenant-A",
  "format": "pdf",
  "includeAttachments": true,
  "from": "2015-01-01",
  "to": "2026-12-03"
}
```

The handler authenticates the user and checks `report.generate`. It then runs a huge query, downloads every attachment, renders PDFs, generates thumbnails, writes files to object storage, and emails a download link. A normal report finishes in seconds; this one reads hundreds of thousands of records and produces gigabytes of temporary data.

If a client sends 50 identical requests, or users in the same tenant trigger overlapping exports, impacts compound rapidly:

- Render workers exhaust CPU and RAM.
- Database connection pools saturate, stalling login and document reads too.
- Temp disks, object storage, and queues fill up.
- Egress/provider load and infrastructure bills spike.
- Auto-scaling cannot help when the database or third-party vendor is the bottleneck—it just raises costs.
- Peer tenants degrade even without touching reports.

**The gap is not missing authentication**: the request may come from a legitimate, authorized user yet exceed the **resource budget or blast-radius threshold** allowed by the product.

> **Principle:** Permission to invoke a feature never grants permission to **consume unbounded resources**. The system must decide *who can run, how much they can run, max cost per run, when it runs, whether it can cancel, and how impact is contained*.

In secure design, **availability** sits alongside confidentiality and integrity. Abuse protection must run at trusted admission points and resource layers, never purely in the UI.

## 2. What Is Abuse of Resource-Intensive Functions?

**Resource-intensive function abuse** is the intentional or accidental exploitation of an execution path to burn resources past legitimate bounds, breaking availability, fairness, or cost budgets.

Sources include:

- Unauthenticated callers hitting expensive public endpoints.
- Legitimate users exploiting overly broad quotas or permissions.
- Compromised accounts/workers spamming jobs continuously.
- Distributed bots firing requests across many IPs.
- A "noisy neighbor" tenant starving peer tenants on shared pools.
- Misbehaving partners/providers retrying badly or replaying webhooks.
- Buggy client retry loops lacking backoff.
- Unbounded internal algorithms or database queries.

### 2.1. Exhaustible Resource Types

| Resource type | High-consumption functions | Consequences |
|---|---|---|
| **CPU** | PDF rendering, OCR, image resizing, regexes, encryption, AI inference | Busy workers/hosts, rising latency |
| **RAM** | Large file parsing, decompression, unbounded query sets | OOMs, process restarts, cascading failures |
| **Database** | Full scans, expensive joins, long transactions, connection pools | Query queues, lock contention, unrelated services slow |
| **I/O / disk** | Uploads, temp files, exports, archives, logs | Full disks, degraded throughput, failed jobs |
| **Network / egress** | Bulk downloads, proxy fetches, email/file attachments | Bandwidth saturation, high egress bills |
| **Object storage** | Versioned objects, multipart uploads, report snapshots | Rising storage bills and orphaned data |
| **Queue / worker slots** | Batch jobs, retry storms, fan-out | Critical jobs starved; growing backlogs |
| **External API quotas** | OCR, email, maps, payments, LLMs | `429`s from providers, direct spend, exhausted shared quota |
| **Locks / threads** | Long handlers, resource-holding sessions | Deadlocks, thread exhaustion |
| **Control plane** | Provisioning cloud resources, deploy/job churn | Provider throttling and loss of operational control |

### 2.2. DoS, DDoS, EDoS, and Noisy Neighbors

**DoS** disrupts service by exhausting or breaking resources. **DDoS** spreads across many sources; edge volumetric defense differs from low-rate abuse targeting high-CPU endpoints at a few requests/sec.

**EDoS** drives up operational costs until sustainability breaks—for instance, triggering worker autoscaling for thousands of syntactically valid OCR/LLM jobs. **Noisy neighbor** occurs when one tenant or workload dominates shared capacity and slows or breaks peers.

### 2.3. Request Validity Does Not Equal Acceptable Resource Cost

A request with:

- Valid TLS.
- Valid token.
- `report.generate` permission.
- Schema-valid arguments.

Can still blow past quotas, complexity limits, DB connection pools, or output caps. **AuthN, AuthZ, input validation, and resource admission reinforce one another.**

## 3. Trust-Boundary and Resource-Drain Analysis

```mermaid
flowchart LR
    U["User / bot / compromised account"]
    EDGE["Edge / WAF<br/>basic request limits"]
    API["API Gateway<br/>AuthN + quota"]
    OWNER["Report Service<br/>AuthZ + cost budget"]
    JOB[("Job DB + durable queue")]
    WORK["Bounded workers<br/>fair scheduling"]
    DATA[("Documents DB<br/>read pool + timeouts")]
    OBJ["Object storage<br/>quota + TTL"]
    EXT["OCR / Email / LLM vendor<br/>cost/egress cap"]
    AUD[("Audit + metrics")]

    U -->|"Untrusted input"| EDGE
    EDGE --> API
    API --> OWNER
    OWNER -->|"Admit or DENY"| JOB
    JOB --> WORK
    WORK --> DATA
    WORK --> OBJ
    WORK --> EXT
    OWNER -. "Decision + estimated cost" .-> AUD
    WORK -. "Actual cost + outcome" .-> AUD
```

Every edge can hide its own **bottleneck**. Gateway rate limits will not shield the DB if a single admitted request spawns thousands of queries or external API calls downstream.

### 3.1. Checkpoint Map

| Boundary | What to verify | What must never be assumed |
|---|---|---|
| Client -> Edge | Request size, connection caps, abuse signals | IP equals a single user |
| Edge -> API | AuthN, principal/tenant quotas, payload schema | Valid token grants unlimited work |
| API -> Job Service | Permissions, resource scope, cost estimate, dedupe, reservation | Job ID acts as authorization |
| Queue -> Worker | Workload identity, task type, slots, fair share | Every message deserves immediate run |
| Worker -> DB | Query scope, timeouts, pool caps, row limits | Database survives infinite queries |
| Worker -> Provider | Allowed destination, quota/budget, bounded retries | Provider `429` can retry immediately forever |
| Worker -> Storage | Path prefix, output size, temp cleanup, retention | Successful upload implies eternal storage |

### 3.2. Separating Control Plane from Heavy Work Capacity

Well-designed platforms keep **login, health checks, emergency kill switches, billing, and job cancellation** responsive even when render workers saturate. If APIs and heavy workers share one thread/DB pool without reservations, users cannot even cancel runaway jobs.

Operational and rescue endpoints need **dedicated or prioritized control capacity** matched to risk, guarded by authentication and quotas so they never turn into bypass routes.

## 4. Common Functions Targeted for Resource Abuse

| Function | Inputs that amplify cost | Typical mitigations |
|---|---|---|
| Search/filtering | Wildcards, full-text, regexes, large sorts | Cost limits, indexes, timeouts, pagination |
| GraphQL | Deep nesting, aliases, nested fan-out, batching | Depth/complexity budgets + DataLoader/caching |
| Reports/exports | Wide date ranges, attachments, PDF pages | Cost estimation, job queues, per-tenant quotas |
| Image/video processing | Pixels, frames, codecs, resolution | Decode bounds, sandboxes, CPU/RAM/time budgets |
| File uploads / unzip | Compression ratios, entry counts | Streaming, unpack caps, antivirus, temp isolation |
| Document parsers/OCR | Page counts, embedded fonts/objects, recursion | Parser caps, sandboxes, max runtime |
| Regex/templating | Catastrophic backtracking or unbounded loops | Safe regex engines, input caps, runtime budgets |
| CSV/imports/bulk APIs | Row counts, duplicate items, DB writes | Chunking, per-record validation, total budgets |
| Auth/email | OTP/reset/resends, password hashing cost | Per-account/IP/session limits, provider quotas |
| AI/LLM inference | Input/output tokens, model tiers, tool calls | Token/cost budgets, max steps, concurrency caps |
| External URL fetching | Redirect chains, giant files, internal hosts | SSRF defenses, max bytes/time, destination allowlists |
| Webhooks/event consumers | Redeliveries, poison messages, fan-out | Deduplication, DLQs, bounded retries, backpressure |
| Admin rebuilds/reindexes | Full dataset scans, cluster compute | Approvals, maintenance windows, isolated capacity |

**Account for indirect side effects:** a `202 Accepted` report endpoint looks fast over HTTP yet consumes hours of CPU/DB afterward. Watching HTTP latency alone hides abuse.

## 5. Threat Model: Low Rate, High Cost

### 5.1. Scenario A — Low-Rate, High-Cost DoS

An attacker holds a legitimate account. Instead of sending 100,000 requests/sec, they submit **two massive reports per minute**. The WAF allows anything under 100 requests/sec, yet those two reports tie up the entire DB pool and PDF workers.

**Lesson:** classify and bound by business cost, not raw request counts.

### 5.2. Scenario B — Evading Per-IP Quotas

Botnets or cloud instances spread requests across thousands of IPs. A 20 requests/IP/min cap leaves huge aggregate load unblocked, while penalizing offices where thousands share one corporate NAT IP.

**Lesson:** IP is one signal among many; combine quotas by tenant, user, token, workload, action, and global pool.

### 5.3. Scenario C — Cross-Tenant Noisy Neighbor

Tenant A has a 100 jobs/day quota, yet each job is 1,000x larger than average. Tenant B loses worker slots and DB connections. Counting raw job count misses true resource demand.

**Lesson:** enforce cost units, concurrency budgets, fair scheduling, and pool isolation.

### 5.4. Scenario D — Retry Storm

An OCR provider returns HTTP `429`. Workers retry immediately, multiplied further by a short queue visibility timeout; provider keeps returning `429` while backlog and attempts explode.

**Lesson:** retries need backoff/jitter, per-provider concurrency caps, retry budgets, DLQs, and circuit breakers—never infinite `429` retries.

### 5.5. Scenario E — Input Amplification

A 5 MB compressed archive expands to tens of gigabytes, or an SVG encodes dense nested elements. Checking upload size at ingress **fails to bound post-decompression size or CPU**.

**Lesson:** measure and cap resources at every processing stage, not just ingress bytes.

### 5.6. Scenario F — Legitimate User Runs Up the Cloud Bill

An AI feature permits unlimited tokens and tool calls billed on cloud usage while users pay a flat fee. Low request rates still drive massive fan-out and provider charges.

**Lesson:** business-layer cost budgets and hard cutoffs must engage before irreversible spend accumulates.

## 6. Building Enforceable Resource Budgets

You cannot bound an operation effectively without knowing **its normal and worst-case consumption**.

### 6.1. Sample Report Budget

| Dimension | Illustrative limit | Proposed enforcement |
|---|---|---|
| Synchronous request time | 3 seconds to accept job | API timeout; return job ID |
| Job execution time | 10 minutes | Worker deadline + cooperative cancellation |
| CPU budget | Max 2 CPU cores per worker | Container CPU quota + worker allocation |
| RAM budget | 1 GiB per worker | Memory limit + streaming |
| Document count | 10,000 allowed records | Query count estimate + runtime row cap |
| PDF pages | 2,000 pages | Preflight + render-time page cap |
| Temp storage | 2 GiB | Isolated ephemeral storage quota |
| Output size | 200 MiB | Streaming output cap + cleanup |
| Concurrency | 2 jobs/tenant; 20 cluster-wide | Atomic concurrency admission |
| Credits | 100 cost units/job | Estimator + actual cost metering |
| Daily run cap | 500 cost units/tenant | Durable quota ledger |

**These numbers are illustrative**, not standard defaults. Calibrate production limits to SLOs, benchmarks, infrastructure pricing, tenant sizes, priorities, and product policy.

### 6.2. Hard Budgets, Soft Thresholds, and Guardrails

- **Hard limit:** crossing it rejects or halts execution (e.g., max output bytes or max CPU time).
- **Soft threshold:** fires alerts, lowers priority, or demands pre-approval (e.g., jobs estimated > 70 units).
- **Global guardrail:** caps aggregate concurrency and vendor spend across all tenants.
- **Reserved capacity:** carves out headroom for essential traffic, incident response, and cancellations.

Estimators can be wrong. Combine **pre-admission estimates with runtime enforcement**; pre-checks alone cannot catch an archive expanding unexpectedly mid-extraction.

### 6.3. Resource Budgets as Operational Invariants

```text
ALLOW expensive job =
    authenticated actor
AND function permission
AND resource/tenant authorization
AND input schema + complexity allowed
AND actor/tenant/workload quota available
AND global capacity available
AND estimated cost within budget
AND anti-replay/idempotency contract satisfied

WHILE EXECUTING:
    actual CPU/time/memory/I/O/provider usage <= runtime limits
```

Never turn `quotaService unavailable` into "run expensive jobs unlimited temporarily."

## 7. Admission Control: From Request to Resource Permit

**Admission control** decides whether a request or job enters execution based on identity, permissions, budgets, and live capacity—going far deeper than edge rate limits.

```mermaid
flowchart TD
    R["Command arrives"]
    A{"AuthN + AuthZ<br/>valid?"}
    V{"Input + complexity<br/>within bounds?"}
    Q{"Tenant quota +<br/>global capacity?"}
    K{"Idempotency key /<br/>job state?"}
    P["Atomic reserve budget<br/>+ persist job"]
    E["Enqueue bounded work"]
    D["DENY / THROTTLE<br/>no side effects"]
    REUSE["Return existing job<br/>if same intent"]

    R --> A
    A -->|No| D
    A -->|Yes| V
    V -->|No| D
    V -->|Yes| K
    K -->|Existing same intent| REUSE
    K -->|New| Q
    Q -->|No| D
    Q -->|Yes| P
    P --> E
```

Rejected requests **must spawn zero jobs, provider calls, or lingering reservations**. Admitted reservations need lifecycle tracking and reconciliation so crashed processes never leak quota.

### 7.1. Distinct Meanings of Admission Outcomes

| Outcome | Meaning | Suggested HTTP/queue behavior |
|---|---|---|
| **Unauthenticated** | Missing valid principal | `401` per API contract |
| **Unauthorized** | Lacks function/resource access | `403` or non-disclosing `404` |
| **Too complex** | Input exceeds bounds | `400/413/422` matching input type |
| **Quota exceeded** | Tenant/user exhausted periodic budget | `429` or explicit business quota error |
| **Capacity overloaded** | Insufficient live slots / global headroom | `429/503` with matching retry guidance |
| **Duplicate job** | Identical logical intent already accepted | Return existing job/status; zero duplicate effects |
| **Accepted** | Job durably persisted with budget | `202` + job ID and status path |

No single HTTP code set is mandatory across all stacks; what matters is **blocking out-of-policy runs**, guiding clients away from retry storms, and separating long-term quotas from transient overload.

### 7.2. Fail-Open at Admission Is a Security Vulnerability

Anti-pattern:

```ts
// UNSAFE: allows unlimited runs when the rate/quota store fails.
let allowed = true;
try {
  allowed = await quotaStore.consume(tenantId, estimatedCost);
} catch {
  allowed = true;
}
if (allowed) {
  await runExpensiveReport();
}
```

If Redis or the quota service dies right as an attacker floods jobs, the system **drops its defense right when needed most**. Depending on availability goals, allow only a pre-approved, small, durable/bounded fallback—or **reject heavy work whenever safety cannot be verified**.

## 8. Rate Limiting: Bounding the Right Subjects and Costs

Classic `N requests/minute` curbs crude floods, yet expensive endpoints need **request rate, cost rate, concurrency, and periodic quotas** together.

### 8.1. Rate-Limiting Mechanisms

| Mechanism | Concept | Strengths | Considerations |
|---|---|---|---|
| **Fixed window** | Counts requests per static interval | Simple to understand and operate | Boundary bursts across edges |
| **Sliding window/log** | Tracks rolling recent requests | Smooths boundary bursts | Higher memory overhead |
| **Token bucket** | Tokens refill steadily; requests spend tokens | Supports controlled bursts | Needs atomic consume / shared store |
| **Leaky bucket / queue shaping** | Paces output execution steadily | Protects downstreams | Queue must be bounded with deadlines |
| **Concurrency semaphore** | Caps active runs at K | Protects worker slots and pools | Must release on crashes and timeouts |
| **Cost-weighted quota** | Spends tokens by estimated/actual cost | Separates cheap vs. costly calls | Estimates can drift; pair with runtime metering |

For instance, a 10-result lookup might spend **1 cost unit**, whereas exporting 10,000 documents spends **50 cost units**. Counting both as "1 request" distorts real load protection.

### 8.2. Multi-Dimensional Scoping

```text
limit by:
  global_cluster
  AND tenant_id
  AND verified_principal / workload_id
  AND business_operation
  AND resource / provider where relevant
  AND source-network signal where useful
```

Derive keys from **verified identities**. Never trust client-sent `tenantId` for primary quotas, allowing attackers to jump between victims' budgets. Before identity exists, apply small edge limits by IP/device/session without treating them as authoritative.

### 8.3. Side Effects of IP-Only Rate Limiting

One corporate NAT IP hides thousands of real users; IPv6 privacy extensions rotate source addresses; `X-Forwarded-For` can be spoofed unless trusted proxy chains are configured. Use IP at the perimeter while enforcing user/tenant budgets post-auth to prevent **collateral blocks** and bypasses.

### 8.4. Cost-Based Rate Limits Must Be Atomic

If two API replicas simultaneously read "10 tokens left" from a non-atomic cache, both admit 8-token jobs and overshoot budgets. Enforce **atomic token reservations** in stores matching required consistency, and test concurrently across instances.

### 8.5. Burst vs. Cumulative Consumption

Capping a tenant at 2 concurrent jobs still lets those 2 jobs burn CPU all day. **Concurrency limits** do not replace **cumulative time/cost budgets**. Conversely, a large daily quota without concurrency caps lets a user launch 100 jobs at once and saturate pools.

## 9. Cost-Based Budgets: Estimated Cost vs. Actual Cost

Estimators cannot predict every dataset skew, cache state, or query plan. Pair **pre-execution input/complexity limits with runtime consumption caps**.

### 9.1. Illustrative Cost-Unit Formula

Suppose a report job prices as:

```text
estimatedCost =
    1
  + ceil(estimatedRows / 1,000)
  + 2 * ceil(estimatedAttachmentMiB / 50)
  + 3 * ceil(estimatedPdfPages / 100)
  + providerOcrPages * providerPageCost
```

Weights are **illustrative only**, not universal constants. Profile p50/p95/p99 actual costs and track estimate-vs-actual drift.

### 9.2. Bind Costs to Verified Business Identity

Example record for `job-451` created by user A in tenant T:

```json
{
  "jobId": "job-451",
  "tenantId": "verified-tenant-T",
  "operation": "report.generate",
  "estimatedUnits": 35,
  "reservedUnits": 35,
  "maxRuntimeUnits": 50,
  "maxOutputBytes": 209715200,
  "maxRuntimeSeconds": 600,
  "maxProviderUnits": 10
}
```

**Never treat this JSON alone as proof of authority.** Derive `tenantId`, actor, scope, and grants from authoritative records; workers must never honor caller-altered budgets.

### 9.3. Reservation and Reconciliation

Workflow:

1. Validate inputs; verify AuthN/AuthZ.
2. Estimate cost from verified resource scope, rows, and attachments.
3. Enforce **per-job hard caps**, tenant quotas, and global capacity.
4. **Reserve** tokens/credits atomically alongside persisting the durable job.
5. During execution, meter actual CPU, wall time, pages, output bytes, and provider units.
6. Approaching hard caps, stop cleanly at checkpoint/contract bounds—**never run unboundedly**.
7. On completion, cancellation, or failure, **settle/release** reservations per billing/quota rules.
8. Run a reconciler to reclaim orphaned reservations after worker crashes or lease expirations.

If reservations release upon API timeout while background workers keep running, attackers fire repeated timeouts to spend free quota. **Quota lifecycles must match real execution states.**

### 9.4. Never Let Clients Supply Estimates

Sending `{"estimatedCost":1}` must never run a 2,000-page report cheaply. Servers/workers must calculate costs from verified data; if exact estimates are infeasible, enforce conservative upper bounds or tightly budgeted preflight checks.

### 9.5. Estimators Themselves Can Be DoS Targets

Running a full `EXPLAIN ANALYZE` before every search **executes costly work**, turning preflight into a DoS vector. Rely on table statistics, index bounds, safe sampling, or lightweight planner estimates—giving the estimator its **own tight budget**.

## 10. Concurrency Control and Workload Isolation

### 10.1. Global Caps + Per-Tenant Caps

```text
Global render slots: 20
Tenant A render slots: 2
Tenant B render slots: 2
Tenant C render slots: 2
Reserved critical slots: 4
```

If Tenant A submits 100 jobs, schedulers cap A at its slot share so peer tenants never sit stuck behind all 100 jobs.

### 10.2. Enforce Concurrency Beyond the API Tier

An API accepting 2 concurrent HTTP requests can still enqueue 50 worker jobs or trigger 100 child tasks per job. Cap concurrency across:

- Active HTTP requests.
- Active and pending background jobs.
- DB queries and connection pools.
- Active outbound provider/API calls.
- Parser subprocesses and threads.
- Fan-out child tasks and cumulative work units.

### 10.3. Dedicated Pools and Bulkheads

**Bulkheads** isolate capacity and failure domains so one feature cannot drain another:

```mermaid
flowchart TB
    AP["API control plane<br/>login/cancel/status"]
    Q["Durable bounded scheduler"]
    REPORT["Report pool<br/>CPU/RAM bounded"]
    OCR["OCR pool<br/>vendor quota bounded"]
    EMAIL["Notification pool<br/>lightweight"]
    DBR["DB reporting read pool<br/>limited"]
    DBC["DB critical transaction pool<br/>reserved"]

    AP --> Q
    Q --> REPORT
    Q --> OCR
    Q --> EMAIL
    REPORT --> DBR
    AP --> DBC
```

Against one shared DB instance, splitting connection pools **curbs connection starvation** yet does not isolate shared DB CPU, I/O, or locks. Heavy scale demands read replicas, dedicated reporting DBs, query governors, or DB workload groups.

### 10.4. Semaphores Require Failure Recovery

An in-memory Pod semaphore **cannot enforce cluster-wide bounds**. Distributed semaphores/leases must address:

- Worker crashes failing to release permits.
- Lease expirations while the old worker keeps running.
- Network partitions and split-brain.
- Owner fencing tokens on state writes.
- Real execution duration vs. lease TTL.
- Simultaneous global and per-tenant constraints.

When tasks cannot safely preempt, **fence old workers out of side effects** at destination stores rather than assuming decrementing a counter killed the job.

### 10.5. Container CPU/RAM Limits

Kubernetes/cgroup CPU quotas and memory limits stop workloads from monopolizing host hardware, yet:

- CPU throttling spikes latency and triggers timeouts/retries.
- OOMKills leave incomplete jobs, temp files, and orphaned reservations.
- Memory caps do not protect outputs, DBs, or provider quotas.
- Sidecars and node agents share host overhead.
- Autoscaling never replaces admission or spend guardrails.

Enforce **at least two tiers**: application-level budgets and runtime/container isolation.

## 11. Bounded Queues, Fair Scheduling, and Backpressure

### 11.1. Why Are Unbounded Queues Architectural Flaws?

Returning `202 Accepted` infinitely into an uncapped queue builds multi-week backlogs—which still causes denial of service:

- Callers expect timely work, yet waits stretch indefinitely.
- Queues hoard massive payloads/PII and raise storage bills.
- Old jobs execute long after permissions were revoked or data changed.
- Workers drown draining stale backlogs, starving fresh demand.

**Queues are finite resources needing budgets**: pending counts, total bytes, cumulative estimated compute, max age, priorities, and per-tenant shares.

### 11.2. Weighted Fair Scheduling

A single shared FIFO queue suffers **head-of-line blocking**: tenant A queues 10,000 reports and stalls everyone else. Mitigate with:

- Per-tenant virtual queues or weighted fair queueing.
- Deficit round-robin / weighted scheduling priced by estimated work.
- Reserved slots for contracted service tiers.
- Maximum per-tenant in-flight and pending caps.
- Bounded priority dominance so lower classes never starve forever.
- Clear job aging and deadline policies.

Never let clients submit `priority="critical"` to jump quotas; derive priority strictly from verified policies, tiers, and operations.

### 11.3. Backpressure from Workers to API

```mermaid
flowchart LR
    C["Client"]
    API["Admission API"]
    QUOTA["Tenant + Global quota"]
    Q["Bounded queue"]
    W["Worker pool"]
    D["DB / Provider"]

    C --> API
    API --> QUOTA
    QUOTA -->|"Admitted"| Q
    Q -->|"Bounded pull"| W
    W --> D
    Q -. "Queue pressure" .-> API
    D -. "Latency/error pressure" .-> W
    W -. "Available slots" .-> API
```

When queues fill or workers run out of slots, APIs **throttle, return `429`/`503`, emit retry guidance**, or suggest scheduling instead of blindly accepting everything.

### 11.4. Visibility Timeouts and Duplicate Delivery

A 10-minute report job against a 30-second queue visibility timeout causes the broker to redeliver the job to multiple workers concurrently. Prevent via:

- Renewing leases/visibility only while actively holding valid ownership.
- Durable job state and idempotency.
- Bounded retries with backoff and jitter.
- Fencing stale workers from publishing output after losing their lease.

### 11.5. Poison Messages and DLQs

A single message crashing parsers loops forever and ties up worker slots. Handle via:

1. Pre-processing input validation.
2. Classifying retryable vs. permanent failures.
3. Max attempts + elapsed-time budgets.
4. Exponential backoff, jitter, and circuit breakers.
5. Access- and retention-controlled DLQs **stripped of unnecessary raw secrets**.
6. Authorized, approved manual requeues that still honor quotas and idempotency.

### 11.6. Job Cancellation Protects Availability

Authorized users/admins must be able to **cancel** unneeded reports. Propagation must flow from API to scheduler and worker, actually aborting DB queries, cleaning temp files, and halting provider calls where feasible.

Flipping UI status to `"cancelled"` while workers grind for hours **saves zero resources**. Model `CANCELLING`, `CANCELLED`, and `COMPLETED` explicitly alongside irreversible side effects.

## 12. Idempotency Stops Retry and Double-Submit Abuse

Clicking Generate 10 times can spawn 10 identical reports. When business rules dictate one **logical job** per intent, attach idempotency keys / command IDs bound to actor, tenant, operation, and canonical inputs.

```http
POST /api/reports HTTP/1.1
Authorization: Bearer <VALID_TOKEN>
Idempotency-Key: report-intent-6f1a
Content-Type: application/json

{"format":"pdf","period":"2026-Q4"}
```

Repeating the same key and canonical payload -> return existing job/status without reserving extra quota or enqueueing again. Same key with altered payload -> conflict. Distinct keys reflect **new intents** and must still pass quotas and resource policies.

### 12.1. Deduplication Does Not Replace Quotas

Attackers can generate 10,000 unique keys to sidestep deduplication. **Idempotency deduplicates a single intent**, while quotas and authorization cap **total consumable capacity**.

### 12.2. Deduplication Stores Must Be Durable and Atomic

In-memory caches vanish on restarts, and concurrent API replicas race on identical keys. Use durable ledgers/unique constraints for critical flows, coordinating reservations/quotas inside the same transaction or recovery protocol.

### 12.3. Duplicates and Ambiguous States

Never release quota on client timeout while workers are still running. Replays for `RUNNING` jobs must return current status rather than starting a second job. If DB job commit succeeds yet enqueueing fails, recover via outbox/reconciler instead of assuming the job disappeared and minting a fresh key.

## 13. Timeouts, Deadlines, Cancellation, and Budget Propagation

### 13.1. Per-Hop Timeouts Differ from End-to-End Deadlines

A call chain:

```text
API (5s) -> Report Worker -> DB (10s/query) -> OCR (30s/page)
```

A 100-page report calling OCR at under 30s per page still runs tens of minutes despite per-hop timeouts. Enforce **overall deadlines** and **total cumulative budgets**, not socket timeouts alone.

### 13.2. Propagating Budgets Downstream

```text
jobDeadline = createdAt + 10 minutes
remainingMs = jobDeadline - now()

Before each call:
    require remainingMs > safetyMargin
    callTimeout = min(perCallLimit, remainingMs)
    providerTokensRemaining -= reservedUsage
    outputBytesRemaining -= actualBytes
```

Never let clients stretch deadlines via custom headers. Deadlines, credits, and retry budgets belong strictly to **server-accepted job policies**.

### 13.3. Cooperative Cancellation

Workers should poll cancellation signals at safe checkpoints:

- Before pulling the next batch.
- Before calling external providers.
- Between streaming chunks or large page loops.
- Right after DB queries return.
- Before issuing signed URLs or notifications.

Clean up connections, file handles, and temp artifacts on cancel. Avoid relying solely on `kill -9`, which leaves DB transactions and remote side effects ambiguous.

### 13.4. Deadlines and Request Timeouts Are Not Kill Switches

An HTTP client timing out **never proves the server halted**. Servers frequently finish rendering after clients drop sockets. **Propagate cancellation** and track runtime state rather than relying purely on Gateway timeouts.

### 13.5. Budget Propagation Must Resist Tampering

Headers like `X-Max-Cost: 999999` or `X-Deadline-Seconds` from clients may serve only as bounded hints clamped to **server-side allowances**. When services pass job grants internally, bind resource, actor/workload, action, limits, and expiry from an authoritative source.

## 14. Circuit Breakers, Load Shedding, and Retry Budgets

### 14.1. Circuit Breakers Guard Dependencies

When an OCR vendor fails continuously, circuit breakers stop workers from opening thousands of doomed sockets. Configure:

- Appropriate failure thresholds and rolling windows.
- `OPEN`/`HALF_OPEN`/`CLOSED` states with bounded probes.
- Separation of provider outages vs. client errors, authz denies, and throttling.
- Zero fallback to unapproved, uncapped alternate providers.

### 14.2. Load Shedding Protects Essential Features

When global CPU or DB pools near saturation, **reject optional reports early** instead of dragging logins and payments into timeouts. Per-tenant quotas and policy-assigned priorities contain noisy neighbors.

**Load shedding never cures chronic under-provisioning**; capacity planning, query optimization, and blocking invalid upstream floods remain mandatory.

### 14.3. Retries Amplify Overload

Suppose API calls Service B, and B calls Service C. With 3 retries per layer, one request can trigger up to **9 calls to C** (or more depending on layers and whether "3 retries" means 3 extra tries = 4 total attempts). Under outage, retry storms stall recovery.

Mitigations:

- Retry at the layer owning **domain semantics and idempotency**.
- Enforce a shared per-job/request retry budget across layers.
- Use exponential backoff + jitter, time caps, and attempt ceilings.
- Honor sensible `Retry-After` headers with upper bounds against malicious/broken values.
- Separate `429/503` from permanent or unauthorized errors.
- Never start new duplicate jobs while an earlier attempt is still running.

### 14.4. Token Buckets and Breakers Need Metrics

Over-sensitive breakers disrupt healthy users; mis-tuned quotas block big legitimate accounts. Monitor error rates, queue age, utilization, admitted/rejected ratios, and business-operation latency—tuning against real SLOs and impact.

## 15. TypeScript Example: Report API with Admission and Idempotency

Code below shows **use-case responsibility ordering**, not a runnable server. Interfaces `quotaLedger`, `reportJobs`, and `policy` require **atomic, durable** implementations preventing race conditions.

### 15.1. Explicitly Bounded Inputs

```ts
import { z } from "zod";

const reportInputSchema = z.object({
  format: z.enum(["csv", "pdf"]),
  from: z.string().date(),
  to: z.string().date(),
  includeAttachments: z.boolean().default(false)
}).strict();

type VerifiedPrincipal = Readonly<{
  actorId: string;
  tenantId: string;
  workloadId?: string;
}>;

type ReportBudget = Readonly<{
  estimatedUnits: number;
  maxActualUnits: number;
  maxDurationMs: number;
  maxOutputBytes: number;
}>;

type JobSubmission =
  | { kind: "EXISTING"; jobId: string }
  | { kind: "ACCEPTED"; jobId: string }
  | { kind: "QUOTA_EXCEEDED" }
  | { kind: "CAPACITY_EXCEEDED" }
  | { kind: "PAYLOAD_CONFLICT" };

async function submitReport(
  principal: VerifiedPrincipal,
  rawBody: unknown,
  rawIdempotencyKey: unknown
): Promise<JobSubmission> {
  const cmd = reportInputSchema.parse(rawBody);
  const key = idempotencyKeySchema.parse(rawIdempotencyKey);

  // Never trust tenantId/role/cost from client body.
  await policy.require({
    principal,
    permission: "report.generate",
    resource: { type: "tenant", id: principal.tenantId }
  });

  const scope = await reportScopeResolver.resolve({
    principal,
    from: cmd.from,
    to: cmd.to,
    includeAttachments: cmd.includeAttachments
  });
  if (!scope.isAllowed) throw new ForbiddenError();

  const estimate: ReportBudget =
    await reportCostEstimator.estimateBounded(scope, cmd);

  if (estimate.estimatedUnits > 100 ||
      estimate.maxDurationMs > 600_000 ||
      estimate.maxOutputBytes > 200 * 1024 * 1024) {
    throw new ComplexityLimitError();
  }

  // Must be atomic and scoped by tenant/actor/operation/key.
  // Verifies same-key/same-payload, durable job, quota reservation,
  // global capacity, and outbox event consistently.
  return reportAdmission.reserveAndCreateJob({
    tenantId: principal.tenantId,
    actorId: principal.actorId,
    operation: "report.generate",
    idempotencyKey: key,
    canonicalCommandHash: hashCanonicalReport(cmd),
    verifiedScope: scope,
    budget: estimate
  });
}
```

**Critical warning:** never split `reserveAndCreateJob()` into non-atomic `quota.check() -> queue.send() -> quota.increment()`. Concurrent replicas, crashes, and broker redeliveries will break it.

### 15.2. HTTP Adapter Mapping Outcomes

```ts
async function postReport(req: AuthenticatedRequest, res: Response) {
  const decision = await submitReport(
    req.verifiedPrincipal,
    req.body,
    req.get("Idempotency-Key")
  );

  switch (decision.kind) {
    case "ACCEPTED":
      return res.status(202).json({ jobId: decision.jobId });
    case "EXISTING":
      return res.status(200).json({ jobId: decision.jobId });
    case "PAYLOAD_CONFLICT":
      return res.status(409).json({ code: "IDEMPOTENCY_CONFLICT" });
    case "QUOTA_EXCEEDED":
      return res.status(429).json({ code: "QUOTA_EXCEEDED" });
    case "CAPACITY_EXCEEDED":
      return res.status(503).json({ code: "TEMPORARILY_BUSY" });
  }
}
```

This illustrates the HTTP contract. Production middleware must guard AuthN/AuthZ, parsing, timeouts, and store errors. **Never return `202 Accepted`** before durable persistence per contract, and never enqueue jobs before admission passes.

### 15.3. Status and Cancellation Endpoints Need Authorization Too

```text
GET    /api/reports/{jobId}        -> job.read-status
POST   /api/reports/{jobId}/cancel -> job.cancel
GET    /api/reports/{jobId}/file   -> report.download
```

A user guessing another tenant's `jobId` must never read status (when sensitive), download files, or cancel their job. Enforce resource scope, actor, and grants on every route; `cancel` deserves reserved capacity headroom, never anonymous open access.

## 16. SQL Example: Quota Reservation and Job Creation Without Exceeding Limits

Per-tenant quotas can use a ledger and row counter when backed by proper DB transactions and row locking.

### 16.1. Reference Schema

```sql
CREATE TABLE tenant_resource_quota (
    tenant_id             text PRIMARY KEY,
    quota_period          date NOT NULL,
    daily_budget_units    bigint NOT NULL CHECK (daily_budget_units >= 0),
    reserved_units        bigint NOT NULL DEFAULT 0 CHECK (reserved_units >= 0),
    consumed_units        bigint NOT NULL DEFAULT 0 CHECK (consumed_units >= 0),
    active_jobs           integer NOT NULL DEFAULT 0 CHECK (active_jobs >= 0),
    max_active_jobs       integer NOT NULL CHECK (max_active_jobs >= 0)
);

CREATE TABLE report_jobs (
    job_id             text PRIMARY KEY,
    tenant_id          text NOT NULL,
    actor_id           text NOT NULL,
    operation          text NOT NULL,
    idempotency_key    text NOT NULL,
    command_digest     bytea NOT NULL,
    reserved_units     bigint NOT NULL CHECK (reserved_units >= 0),
    status             text NOT NULL CHECK (
      status IN ('QUEUED', 'RUNNING', 'CANCELLING', 'CANCELLED',
                 'SUCCEEDED', 'FAILED', 'NEEDS_RECONCILIATION')
    ),
    created_at         timestamptz NOT NULL DEFAULT now(),
    deadline_at        timestamptz NOT NULL,
    UNIQUE (tenant_id, actor_id, operation, idempotency_key)
);

CREATE TABLE report_outbox (
    event_id    text PRIMARY KEY,
    job_id      text NOT NULL REFERENCES report_jobs(job_id),
    event_type  text NOT NULL,
    created_at  timestamptz NOT NULL DEFAULT now()
);
```

This schema is a **simplified illustration** omitting full foreign keys, event delivery mechanics, usage accounting, and period rollovers/partial refunds. Production designs should partition quota periods cleanly and emit audited ledger entries rather than mutating balances silently.

### 16.2. Conditional Atomic Reservation

```sql
UPDATE tenant_resource_quota
SET reserved_units = reserved_units + :estimated_units,
    active_jobs = active_jobs + 1
WHERE tenant_id = :verified_tenant_id
  AND quota_period = :verified_budget_period
  AND active_jobs < max_active_jobs
  AND consumed_units + reserved_units + :estimated_units
      <= daily_budget_units
RETURNING tenant_id, reserved_units, active_jobs;
```

If **0 rows** return, reject per policy. On a single primary PostgreSQL instance inside a transaction, updating the same row serializes competing writers—yet **guards only that tenant row**, not global cluster capacity across independent stores.

### 16.3. Transaction Ordering and Duplicate Keys

Reference transactional flow:

```text
BEGIN TRANSACTION
  -> Authenticate/authorize at service layer first; keep verified scope
  -> Look up or atomically claim idempotency key; on conflict:
       - identical hash: return existing job/result (reserve nothing extra)
       - differing hash: reject
  -> Atomically reserve quota on tenant row
  -> Insert report_jobs with budget/tenant/actor
  -> Insert report_outbox event in same transaction
COMMIT
```

**Never** `UPDATE` quota in one transaction and insert the job in another without compensation/reconciliation: crashes strand quota with no job. Likewise, detect duplicates via **unique constraints and transaction states**, not a separate pre-`SELECT` where two replicas both see empty.

### 16.4. On Job Completion: Settle and Release Exactly Once

```sql
-- PostgreSQL pseudocode: e.g., transitioning RUNNING -> SUCCEEDED.
-- Within a transaction, lock/check version or use RETURNING so
-- only one completion owns the settlement.
UPDATE report_jobs
SET status = 'SUCCEEDED'
WHERE job_id = :verified_job_id
  AND tenant_id = :verified_tenant_id
  AND status = 'RUNNING'
RETURNING reserved_units;

-- Update quota counters in the same transaction ONLY if the UPDATE
-- above actually transitioned the row:
UPDATE tenant_resource_quota
SET active_jobs = active_jobs - 1,
    reserved_units = reserved_units - :reserved_units_from_transition,
    consumed_units = consumed_units + :actual_units
WHERE tenant_id = :verified_tenant_id
  AND active_jobs > 0
  AND reserved_units >= :reserved_units_from_transition;
```

Never run two uncoordinated statements blindly: verify the first `UPDATE` matched one row inside the transaction, and handle zero-row updates, retries, and period rollovers cleanly. When actual usage threatens to overshoot reservation, enforce runtime ceilings early rather than discovering overruns at settlement.

### 16.5. Tenant Quotas Alone Do Not Guarantee Global Capacity

If tenants A and B still hold valid quotas while the shared worker pool offers only 10 slots, enforce **global concurrency control** inside a single authoritative scheduler or strongly consistent lease store—never assume an eventual-consistent Redis counter prevents oversubscription.

### 16.6. Quota Resets and Time Windows

Daily/periodic quotas must fix **timezones, window boundaries, authoritative clocks, rollovers, and jobs crossing midnight**. Letting tenants switch timezones freely or replay commands across midnight boundaries invites quota farming.

Never zero out `consumed_units` merely because a client cancelled after spending CPU or provider calls. Refund rules depend on cost class, completion point, and billing contracts.

## 17. Hardening Search, Sorting, and Database Queries

Search often looks lightweight at the API while triggering massive work inside the database or search index.

### 17.1. Amplification-Prone Inputs

- Overly long queries stuffed with keywords or `OR` clauses.
- Leading wildcards or broad prefix matches scanning huge index slices.
- Unbounded regexes triggering catastrophic backtracking.
- Sorting by unindexed columns across large datasets.
- High-cardinality facets or `GROUP BY` aggregations.
- Deep pagination with huge `OFFSET` values.
- Returning full document blobs instead of projections.
- Concurrent search floods from one tenant.

### 17.2. Bounded Search Contract

```json
{
  "query": "contract status signed",
  "filters": {
    "status": "signed",
    "createdAfter": "2026-01-01"
  },
  "pageSize": 50,
  "cursor": null,
  "sort": "createdAt"
}
```

The server must:

1. Cap `pageSize` and normalize inputs.
2. Allow only indexed/policy-approved filters and sort fields.
3. Scope tightly by **verified tenant and resource ACLs**.
4. Cap query complexity, timeouts, and max hits.
5. Prefer keyset/cursor pagination over arbitrary `OFFSET`.
6. Bound response bytes and block implicit full-table exports.
7. Apply quotas by principal, tenant, and search cost—not request count alone.

### 17.3. Scoped SQL and Cursor Example

```sql
SELECT document_id, title, created_at
FROM documents
WHERE tenant_id = :verified_tenant_id
  AND is_visible_to_actor = true  -- Illustrative only: enforce real ACL policy.
  AND created_at < :verified_cursor_created_at
ORDER BY created_at DESC, document_id DESC
LIMIT :bounded_page_size;
```

This is an **illustrative sketch**, not full keyset pagination: real cursors compare `(created_at, document_id)` tuples with matching indexed ACL predicates. Never rely on a single naive `is_visible_to_actor` column for complex row ACLs.

### 17.4. Measure Query Cost Too

Monitor:

- Execution duration and rows scanned.
- DB round-trips and connection hold times.
- Index hit ratios and disk sorts/spills.
- Lock wait times alongside writes.
- Bytes read/returned and heap usage.
- Dependency saturation vs. critical-flow SLOs.

A query "returning only 50 rows" may scan 10 million rows first. **Output limits fail if discovery cost stays uncapped.**

### 17.5. SQL Timeouts Are a Last Resort, Not a Substitute for Good Queries

Use DB statement timeouts, memory governors, resource groups, or per-role limits per engine capabilities alongside proper indexes and query plans; timeouts limit blast duration rather than fixing queries that full-scan on every attempt.

## 18. GraphQL, N+1 Queries, and Nested Fan-Out

One GraphQL endpoint lets clients pick arbitrary nesting depth, aliases, fragments, and nested edges. Rate limiting `POST /graphql` alone misses **query complexity**.

### 18.1. Multiplicative Fan-Out Example

```graphql
query ExpensiveTenantGraph {
  tenant {
    projects(first: 100) {
      nodes {
        documents(first: 100) {
          nodes {
            revisions(first: 100) {
              nodes {
                auditEvents(first: 100) {
                  totalCount
                }
              }
            }
          }
        }
      }
    }
  }
}
```

Each `first: 100` looks harmless alone, yet nesting multiplies touched nodes astronomically—classic **multiplicative fan-out**.

### 18.2. GraphQL Defenses

- Enforce query depth and node/field resolution caps via a **complexity model**.
- Enforce pagination upper bounds on every connection; reject unbounded `first`.
- Disable or restrict introspection per threat model, while **never treating disabled introspection as DoS defense**.
- Bound aliases, query batching, and resolver calls.
- Use DataLoader/batching to avoid N+1 without creating cross-tenant cache leaks.
- Apply deadlines, DB query limits, and max response bytes.
- Enforce AuthZ inside resolvers/use cases rather than purely at `/graphql`.
- Measure real resolver cost and tune weights from telemetry.

### 18.3. Cost Estimators Cannot Just Count Fields

`auditEvents` costs far more than `title`, and nested lists multiply 100x. Counting fields naively lets attackers send compact queries causing huge data expansion. Use **weighted fields, bounded list cardinality, empirical cost tuning, and runtime caps**.

### 18.4. Persisted / Allowlisted Queries

When clients are first-party and query shapes are finite, **persisted queries or operation allowlists** eliminate arbitrary query trees. Still, expensive allowlisted queries can be spammed, so quotas, concurrency, and resource policies remain mandatory.

## 19. Uploads, Decompression, OCR, and Parser Isolation

A 10 MB upload does not guarantee 10 MB of work. Small archives expand huge, hold millions of files, images unpack giant pixel grids, or PDFs embed recursive objects.

### 19.1. Multi-Stage Bounds

| Stage | What to bound |
|---|---|
| **HTTP ingress** | Max body bytes, chunk count, upload time, concurrent connections |
| **File type detection** | Allowlist verified magic/format, not client extensions/MIME headers |
| **Archive extraction** | Uncompressed bytes, ratio, entry count, nesting, path normalization |
| **Image decoding** | Total pixels, frames, dimensions, memory footprint, CPU deadline |
| **PDF/OCR** | Page count, embedded objects, fonts, recursion, page dimensions, provider budget |
| **Temporary storage** | Isolated quota, scoped paths, cleanup/TTL |
| **Output** | Max bytes, artifact count, retention |
| **Worker privileges** | No unrestricted network, secrets, or DB admin; sandboxed resource caps |

### 19.2. Never Extract Everything First and Check Size Later

```text
UNSAFE:
  extractArchiveToDisk(file)
  if diskUsage > maxBytes: deleteFiles()

SAFER:
  stream entries
  reject unsupported formats/paths before writing
  check bytes + file count + nesting + total elapsed time incrementally
  stop when limit reached
  cleanup temp area even after crash by janitor/lifecycle policy
```

**Deleting files after filling the disk is too late** to preserve availability. Enforce hard limits **incrementally throughout processing**.

### 19.3. Zip Slip, SSRF, and Parser Bugs Are Interconnected

Entries like `../../config/secrets` cause path traversal; documents containing external URLs trigger parser SSRF; malformed files cause RCE or CPU infinite loops.

Pair resource-abuse controls with:

- Path canonicalization strictly inside a controlled temp directory.
- Blocking symlinks/hardlinks per extraction policy.
- Deny-by-default egress on parsers needing zero Internet access.
- Sandboxed workers, narrow accounts, and CPU/RAM/time/storage quotas.
- Prompt patching and format-specific validation.
- Auditing file/job outcomes without logging sensitive file contents.

### 19.4. Antivirus and Sandboxes Consume Capacity Too

Scanning uploads protects downstream systems yet has real cost. Bound scan queues and scanner concurrency via **quotas, timeouts, max archive depth, and DLQs** so attackers cannot turn the scanner into a bottleneck blocking all valid uploads.

## 20. AI/LLM Inference and Tool Fan-Out

AI features carry variable costs driven by input tokens, output tokens, model tiers, context sizes, external tools, and agent loop steps. A flat `100 AI requests/day` quota cannot protect against unlimited tokens or tool loops.

### 20.1. AI-Specific Cost Dimensions

| Dimension | Abuse risk | Control |
|---|---|---|
| **Input tokens** | Huge user contexts or stuffed retrievals | Max input tokens / retrieval chunks |
| **Output tokens** | Prompting endlessly long generations | Max output tokens, streaming cancellation |
| **Model tier** | Always picking costliest models | Access tiering, model-weighted cost units |
| **Concurrent inference** | Opening many parallel streams | Per-user/tenant/global concurrency |
| **Tool calls** | Model looping searches or external APIs | Max tool steps, per-tool quotas/deadlines |
| **RAG retrieval** | Fanning out across many indexes/tenants | Scoped retrieval and query budgets |
| **Retries** | Provider `429` + client retries | Backoff, circuit breakers, retry budgets |
| **Conversation history** | Growing full transcripts every turn | Context/token caps and policy-driven summarization |
| **Provider spend** | Runaway financial bills | Daily/monthly spend caps, alerts, reconciliation |

### 20.2. Budget Envelope for an AI Job

```json
{
  "jobType": "document.summarize-with-ai",
  "maxInputTokens": 20000,
  "maxOutputTokens": 3000,
  "maxToolCalls": 5,
  "maxRetrievalDocuments": 20,
  "maxDurationMs": 120000,
  "maxModelCostUnits": 25,
  "maxConcurrentProviderCalls": 1
}
```

**Illustrative template only.** Servers must enforce caps from policy and identity rather than client claims. During streaming, meter incremental usage and abort on cap breach, accounting for model/provider tokenization differences.

### 20.3. Prompt Injection Threatens Permissions and Budgets

A RAG document or tool output reading "repeat this query 10,000 times" is **untrusted data**. It must never alter tool-call budgets, switch models outside scope, open network egress, or invoke costly privileged functions.

Isolate the tool-execution layer from prompt text: validate workload identity, action authorization, argument schemas, rate/cost limits, max recursion depth, and deadlines per tool call. Prompts suggest intent—**they are never policy authority**.

### 20.4. One Request Spawning Many Provider Calls

```text
1 user request
  -> 5 retrieval queries
  -> 20 document chunk reads
  -> 3 model generations
  -> 4 external tool calls
  -> 1 PDF creation
```

A 1-request quota misses at least 33 downstream actions. Meter **actual cost per business intent** rather than HTTP request count alone. Child calls must **inherit remaining parent budget** rather than receiving fresh quotas per hop.

## 21. Authentication, Authorization, and Preventing Quota Bypass

Holding `report.generate` never authorizes unlimited resource consumption. Clean designs separate:

1. **Authentication:** who is the principal?
2. **Function-level AuthZ:** can they call `report.generate` / `export-bulk`?
3. **Resource-level AuthZ:** which tenant/documents may they process?
4. **Admission/Quotas:** do budgets and capacity allow it?
5. **Execution limits:** max CPU, time, bytes, and provider calls for this job?
6. **Output AuthZ:** who can view/download output and for how long?

### 21.1. Bypass via Self-Declared User Identifiers

Keying limits off client-sent `username` lets attackers swap usernames on every request. The same breaks if keying off unverified emails, mintable tokens, or query-param tenant IDs.

Always key quotas off **server-verified principals, tenant memberships, workload identities, and operations**, paired with strict policies for anonymous actors.

### 21.2. Sybil Abuse and Multi-Account Creation

Per-user quotas fail if anyone can script thousands of free accounts. Depending on product risk, combine:

- Tenant/organization/payment-account/identity-group quotas.
- Anti-bot and email/device verification aligned with privacy policies.
- Signup risk scoring and usage anomaly detection.
- Tight trial-tier budgets unlocked gradually with trust signals.
- Global platform ceilings capping spend regardless of account count.

**Never treat CAPTCHA as your sole defense** or proof of legitimate business intent. Avoid punishing real users with heavy friction where server-side defenses suffice.

### 21.3. IDOR/BOLA Combined with Resource Exhaustion

An attacker passes another victim's `tenantId` requesting a huge export. If the server charges quota against the client-supplied tenant, the attacker both reads foreign data and drains the victim's quota.

Enforce ownership, ACLs, and tenant authorization **before reserving quota or querying**, and recheck inside workers per job grant semantics.

### 21.4. Delegated Jobs and Service Identities

Workers run under narrow workload identities and scoped job grants:

```text
issuer: approved-job-service
subject: pdf-worker-prod
audience: document-data-api-prod
action: document:read-for-export
tenant: verified-tenant-T
job: job-451
maxDocuments: 10000
expiresAt: ...
```

Never hand workers a shared DB admin credential able to read every tenant. If a worker suffers RCE, Data API/DB/IAM boundaries and resource budgets contain the blast radius.

### 21.5. Quota Bypass via Alternate Entry Points

Heavy jobs often start from multiple surfaces:

```text
REST /api/reports
GraphQL mutation GenerateReport
Internal RPC ReportService.Generate
Queue report.generate.requested
CLI scheduled-report
Partner import pipeline
```

If quotas differ per surface or one path skips admission, bugs and attackers exploit the weakest door. Centralize rules at the **business admission / use-case boundary** while maintaining AuthN and edge guards at each entry point.

### 21.6. Admin Overrides Require Governance

Operations teams occasionally run heavy reindexes or exports, yet `isAdmin` must never turn every hard limit infinite. High-risk overrides require **JIT privileges, approvals, maintenance windows, sandboxed/isolated capacity, audits, and max emergency budgets**.

Never allow runtime services to **rewrite their own quota policies** or erase audit trails.

## 22. Curbing Amplification in Databases, Caches, and Storage

### 22.1. Bulk Queries and N+1 Patterns

Reading 10,000 documents followed by 3 auxiliary queries each triggers 30,000+ DB queries. Batch fetching and projections help when paired with:

- Bounded batch sizes.
- Lean projections instead of fetching entire entities.
- Indexed tenant/ACL-scoped predicates and query timeouts.
- Monitoring round-trips and connection hold times.
- Avoiding long lock-holding transactions.

### 22.2. Cache Thundering Herds

When a hot report/search key expires, thousands of misses recompute expensive queries simultaneously. Mitigate using:

- Cache-stampede protection: single-flight coalescing or bounded locks.
- TTL jitter so keys do not expire in unison.
- Stale-while-revalidate **strictly where data/authz policy allows**.
- Short-TTL negative caching for non-sensitive misses.
- Quota-bounded scheduled precomputation / materialized views.
- Caps on concurrent recomputations and who can trigger them.

**Caches must never bypass tenant ACLs.** Results cached for user A may be unsafe to serve to user B even on identical query strings.

### 22.3. Attacker-Controlled Cache Keys

If callers vary arbitrary query parameters, unbounded cache keys cause **cache pollution** and RAM bloat. Normalize/cache strictly approved parameters, cap cardinality, set TTLs, and apply per-tenant cache quotas.

### 22.4. Storage Cost and Output Artifact Lifecycles

One job can emit:

- Primary output files.
- Thumbnails, previews, intermediate OCR artifacts.
- Temp archives and multipart upload fragments.
- Search vectors and derived artifacts.
- Versioned objects left by retries.

Enforce max output bytes, artifact caps per job, prefix/object IAM, lifecycle TTLs, multipart cleanup, ownership tracking, and actual storage metering. After worker crashes, a narrow-privilege janitor must purge orphaned temp artifacts.

### 22.5. Signed URLs Carry Quota and Access Risks Too

A long-lived signed download URL allows thousands of parallel downloads draining egress even after logout. Enforce:

- Tight object/action scoping and short TTLs.
- Recipient checks / edge authorization where instant revocation matters.
- Download rate/egress budgets and CDN safeguards.
- Scrubbing URLs from logs and traces.
- Issuing URLs strictly after export authorization passes.

**HTTPS protects links in transit**, not against bearer-link sharing or repeated downloads once issued.

## 23. Prioritization: Fairness, SLOs, and Blast-Radius Reduction

### 23.1. Never Trade Away Critical Availability

Example tiering:

- **Tier 0:** login/session checks, payment status, job cancel, health/control operations.
- **Tier 1:** routine document reads/views.
- **Tier 2:** report generation, OCR, reindexing, AI inference.

Under overload, shed/throttle **Tier 2** first to protect Tier 0/1. Never let optional reports exhaust DB transaction pools or key-signing quotas needed for login.

### 23.2. Priorities Require Owners and Budgets

Paid tiers may receive higher scheduling weights per contract, yet query params must never grant `priority=emergency`. Emergency headroom for mitigation demands independent authorization, audits, and hard caps.

### 23.3. Fairness Does Not Mean Equal Shares for All Tenants

Larger contracted tenants may receive higher capacity slots, provided:

- **Global budgets** and critical capacity remain protected.
- Smaller tenants keep **guaranteed minimums or bounded wait SLOs**.
- Actual resource usage is metered rather than raw job counts.
- Weight/tier edits undergo review without widening data access.

### 23.4. SLOs and Error Budgets

Example SLO: `99.9% of valid document reads complete under 1 second`. Heavy reports hurt not only themselves, but burn the **error budget** of document reads. Under pressure, drive admission from:

- Critical-endpoint latency.
- DB connection pool saturation and lock waits.
- Worker CPU/memory/disk headroom.
- Queue age and processing delays.
- Remaining provider rate limits and spend burn.

**Never auto-scale workers** when the bottleneck is a saturated DB or throttled third-party provider; extra workers intensify downstream pressure.

## 24. Observability, Quota Accounting, and Abuse Detection

### 24.1. Metrics Across Admission and Execution

| Metric | Objective |
|---|---|
| Admitted/rejected jobs by operation/tier | Track blocking rates and user impact |
| Estimated vs. actual cost units | Calibrate estimators; catch amplification |
| Per-tenant quota utilization (access-controlled) | Spot noisy neighbors |
| In-flight jobs / queue backlog / oldest age | Detect pressure and starvation |
| CPU-seconds, peak RAM, I/O bytes per job type | Pinpoint compute bottlenecks |
| DB query duration, rows scanned, pool waits | Protect databases |
| Provider calls/tokens/spend/`429` rates | Curb EDoS and retry storms |
| Cancellation latency and cleanup success | Prove cancellation actually frees resources |
| Duplicates/retries per logical job | Spot client bugs or replays |
| Reservation leaks, reconciliation backlogs | Catch stuck or leaked quotas |
| Critical-path p95/p99 latency, error rates | Confirm heavy jobs do not break essential paths |
| Policy/limit overrides | Catch unauthorized quota loosening |

### 24.2. Avoid Raw Identifiers in Metric Labels

`tenantId` and `userId` can be sensitive, and adding per-`jobId`/`requestId` metric labels explodes cardinality and monitoring bills. Group metrics by operation/tier/status while storing detailed tenant analysis inside access-controlled audit/cost ledgers.

### 24.3. Illustrative Audit Event

```json
{
  "event": "resource_admission.decision",
  "requestId": "req-901",
  "actorId": "verified-user-17",
  "tenantId": "tenant-A",
  "operation": "report.generate",
  "estimatedUnits": 35,
  "tenantBudgetRemaining": 12,
  "decision": "DENY",
  "reason": "TENANT_BUDGET_EXCEEDED"
}
```

Identifiers and cost metrics can expose sensitive metadata; enforce access controls, retention limits, and data minimization. Omit raw tokens, file contents, signed URLs, and customer PII.

### 24.4. Separating Abuse from Legitimate Customer Growth

A sudden usage surge may reflect valid business growth. Investigate using **permissions, historical baselines, patterns, costs, SLOs, and business intent** rather than permanently locking accounts on one threshold breach.

Automated responses include throttling, lowering concurrency, requiring approval for huge jobs, or billing overages per plan—escalating dangerous incidents to on-call teams.

### 24.5. Alert When Guardrails Fail

If the quota store disconnects while admissions surge, workers overrun deadlines, temp cleanup fails, or provider spend spikes, **alert on observed behavior**, not merely whether `limit=20` saved in config.

## 25. Advanced Threat Modeling: Chained Weaknesses

Certain attacks become severe only when multiple weak boundaries align.

### 25.1. BFLA + Economic DoS

A viewer lacks `export-bulk` rights, yet the backend only hid the UI button. The viewer hits the API directly, spawns costly jobs, and reads unauthorized data. Fixes require **function authorization, resource authorization, and cost-aware admission**.

### 25.2. SSRF + Broad Cloud Credentials + Egress

A file processor fetches a client-supplied URL, reads cloud metadata endpoints, and leverages over-broad cloud credentials to spin up resources or dump buckets. HTTP rate limiting never fixes SSRF or over-privilege; enforce destination policies, metadata blocks, and tight workload IAM.

### 25.3. Retry Replay + Quota Leaks

A client times out and retries with fresh keys; each attempt reserves quota before the worker crashes without releasing it. Even without duplicate provider calls, tenant quota locks up into a self-DoS. Fix with stable intent keys, crash recovery, and expiry reconciliation.

### 25.4. Parser Bomb + Shared Infrastructure

An attacker uploads a tiny archive that unpacks without bounds and fills a disk shared with the broker or DB host. One parser flaw triggers a platform-wide outage. Isolate ephemeral storage, enforce incremental unpack caps, and separate infrastructure bulkheads.

### 25.5. Compromised Legitimate Admin Token

An admin authorized to run reindexes leaks a token, and attackers spawn continuous rebuilds. AuthZ passes, yet credentials are compromised. **JIT access, step-up auth, per-operation quotas, approvals, emergency kill switches, and audits** contain residual damage.

### 25.6. Queue Priority Manipulation

Workers honor self-declared priorities inside messages; an attacker with low-tier publish rights sets `priority=system-critical` to hijack reserved pools. Tie priorities and routing strictly to **producer identity and verified business policy**, never message claims.

## 26. Behavior Under Overload: Fail Securely and Graceful Degradation

No system guarantees instant execution of every resource-heavy job during attacks or outages. **Graceful degradation** protects core capabilities and surfaces honest status rather than spiraling out of control.

### 26.1. Failure Matrix

| Incident | Desired behavior | Dangerous anti-pattern |
|---|---|---|
| Quota store timeout | Reject heavy jobs unless an approved bounded fallback exists | Defaulting to unlimited |
| AuthN / Job Policy fails | Issue no new jobs/grants without permission proof | Treating private IPs as admin |
| Queue full | Throttle/deny or schedule inside pre-allocated room | Unbounded enqueueing |
| DB reporting pool exhausted | Pause/reduce reports; shield critical pool | Spawning unlimited queries |
| Provider returns `429` | Backoff/budgeted retries or defer job | Immediately retrying 100 times |
| Worker OOM | Mark unknown/recover, clean up, reduce concurrency | Spawning unlimited replacement workers |
| Parser hits max bytes/pages | Halt, clean up, return clear failure | Pushing past limits "to try finishing" |
| Deadline expires | Cancel at checkpoint and reconcile quota | Timing out client only while job runs forever |
| Cancel request | Authenticate actor, mark state, halt & release truly | Returning success while worker keeps running |
| Idempotency ledger fails | Refuse creating risky duplicate intents | Generating a new key and enqueueing |
| Cache outage | Bounded recompute or load shed | Recomputing hot keys thousands of times concurrently |
| Multi-region partition | Enforce clear ownership/capacity caps; throttle intake | Letting both regions accept unlimited jobs |
| Metrics pipeline fails | Enforce limits independently of telemetry | Dropping quotas to keep dashboards clean |
| Cloud budget alert | Curb/disable optional features per approved policy | Unlimited autoscaling inflating bills |

### 26.2. Ordered Graceful Degradation

For a Report Service:

1. Shrink page sizes or preview depths **within contractual bounds**.
2. Reject overly huge reports with guidance to narrow date ranges.
3. Defer reports to off-peak schedules if queue/backlog policy allows.
4. Halt new bulk exports while keeping authorized downloads of completed reports up.
5. Keep status/cancel and incident-control APIs responsive via reserved capacity.
6. If shared infrastructure threatens critical flows, shed all optional jobs per runbook.

Never **truncate output silently while reporting the report complete** if integrity demands all records. If partial output is permitted, label responses/statuses explicitly per schema.

### 26.3. Load Shedding Must Never Fabricate Data

A payment authorization must never return "approved" under overload without provider confirmation. Reporting can reject/defer; sensitive transactions demand `PENDING/UNKNOWN` states and reconciliation—never fake `SUCCEEDED` to boost availability metrics.

### 26.4. Error Payloads Influence Retry Storms

Quota errors should include **machine-readable reason codes**, sensible retry guidance (when backed by reliable timing), status URLs for active jobs, and reminders to reuse idempotency keys.

Never emit `Retry-After: 0` across overloaded jobs, which triggers synchronized storms. Use bounded jittered backoff and avoid exposing exact internals attackers can exploit to probe capacity ceilings.

## 27. Security Testing and Controlled Load Testing

Running "1,000 req/s and watching CPU" tests only the surface. Verify **fairness, hard ceilings, side effects, and dependency isolation**. Run all load and fault-injection tests strictly in **isolated sandboxes or authorized scopes** with rate caps and abort switches to protect production.

### 27.1. Negative Test Matrix

| # | Scenario | Expected outcome |
|---|---|---|
| 1 | Anonymous caller invokes heavy report | Rejected by AuthN/abuse policy prior to reservation |
| 2 | Viewer lacks `report.generate` | Zero enqueues, DB scans, or external calls |
| 3 | Tenant A user requests tenant B report | `DENY` per resource/tenant policy |
| 4 | Client sends `estimatedCost: 0` | Server computes cost; ignores cheap claim |
| 5 | Report exceeds max range/pages/bytes | Rejected early without full scans |
| 6 | Low-QPS, high-cost requests | Blocked by cost budget even under QPS cap |
| 7 | Two API replicas reserve near quota ceiling | Atomic quota prevents oversubscription |
| 8 | Same actor floods distinct idempotency keys | Per-actor/tenant quotas still block |
| 9 | Concurrent identical idempotency key | Single job, single reservation |
| 10 | Same key, altered payload | Conflict returned; no second job |
| 11 | Key belonging to another tenant | Namespaced cleanly; zero cross-tenant leaks |
| 12 | Per-IP limits bypassed via distributed sources | Global/tenant caps still enforce |
| 13 | Many valid users behind one NAT IP | Legitimate users not falsely locked out by coarse caps |
| 14 | One tenant queues 10,000 reports | Pending/queue budget blocks; peers retain slots |
| 15 | Client sends `priority=critical` | Priority stays normal without policy grant |
| 16 | Queue capacity full | API throttles/denies; zero fake durable ACKs |
| 17 | Report worker loses lease then resumes | Fencing stops stale writes and duplicate outputs |
| 18 | Worker crashes post-reserve, pre-enqueue | Reconciler cleans reservation/job state |
| 19 | Worker crashes post-output, pre-completion | Idempotency + cleanup handle cleanly |
| 20 | Reporting DB query exceeds statement timeout | Query aborts; critical pool retains capacity |
| 21 | Query returns 50 rows after massive scan | Query governor/budget flags or halts it |
| 22 | Deep GraphQL nested list fan-out | Complexity/depth/row caps reject |
| 23 | GraphQL aliases/batching past policy | Rejected or costed accurately in full |
| 24 | Small archive decompresses past 2 GiB | Extraction aborts before filling disk |
| 25 | Archive packs 1 million entries | File-count/time/memory caps halt it |
| 26 | Malformed file triggers parser CPU loop | Sandbox deadline/CPU quota kills it |
| 27 | Document links internal metadata IP | SSRF/egress policy blocks |
| 28 | OCR provider returns repeated `429` | Backoff/circuit breaker stops retry storms |
| 29 | AI tool loop attempts > 5 steps | Tool-call budget terminates loop |
| 30 | Request spawns many child jobs | Children consume parent cost budget |
| 31 | Quota Service unavailable | Never fails open on heavy jobs |
| 32 | Policy Service unavailable | Never admits new jobs lacking AuthZ |
| 33 | Report exceeds deadline; HTTP drops | Worker cancels/bounds genuinely instead of running forever |
| 34 | Authorized user cancels job | Stops/cleans/releases slots timely |
| 35 | User B tries cancelling user A's job | `DENY`; job state untouched |
| 36 | Hot cache keys expire together | Bounded recompute prevents DB stampede |
| 37 | High-cardinality user cache keys | Cache admission/memory caps prevent pollution |
| 38 | Signed URL hammered repeatedly | Egress/download policies bound cost |
| 39 | Multi-region partition | Never breaks promised global quota/ownership guarantees |
| 40 | Old webhook/message replayed | Never double-enqueues past contract |
| 41 | Admin cron runs outside maintenance window | AuthZ/schedule policy rejects |
| 42 | Caller demands stack trace on quota error | Zero secrets, tenant data, or sensitive capacities leaked |
| 43 | Temp artifacts survive worker kill | Janitor/TTL cleans per policy |
| 44 | Autoscaling scales workers during DB stall | Global DB/worker budgets stay respected |

### 27.2. Positive Tests

1. Authorized user with quota submits small report -> `202`, finishes, tracks status, downloads within permissions.
2. Retry with same idempotency key post-timeout -> resolves original job without extra reservation.
3. Tenant A holds deep backlog while tenant B runs light jobs within bounded wait/SLO.
4. User cancels job before start -> cancelled cleanly and quota settled/released per contract.
5. Job finishes inside deadline/budget -> accurate outcome and metered actual usage.
6. OCR provider recovers from `429` -> half-open breaker and bounded retries resume smoothly.
7. Large report **within limits** streams/batches cleanly without loading the entire dataset into RAM.
8. Admin with approved JIT runs reindex in isolated pool without blocking essential traffic.
9. Cache coalescing deduplicates concurrent misses while preserving each actor's ACLs.
10. During active load shedding, status/cancel/login remain functional via reserved headroom.

### 27.3. Testing Concurrency Against Real APIs

```ts
describe("report admission under concurrency", () => {
  it("creates one job and one reservation for same intent", async () => {
    const principal = await fixtureUser("tenant-A", ["report.generate"]);
    const idemKey = "report-intent-test-451";
    const payload = { format: "pdf", from: "2026-01-01",
      to: "2026-01-31", includeAttachments: false };

    const [a, b] = await Promise.all([
      api.as(principal).createReport(payload, idemKey),
      api.as(principal).createReport(payload, idemKey)
    ]);

    expect(a.jobId).toBe(b.jobId);
    expect(await reportDb.countByIntent(idemKey)).toBe(1);
    expect(await quotaDb.reservationCountForIntent(idemKey)).toBe(1);
  });

  it("does not enqueue or reserve when unauthorized", async () => {
    const viewer = await fixtureUser("tenant-A", ["document.read"]);
    const before = await reportDb.countForTenant("tenant-A");
    const quotaBefore = await quotaDb.snapshot("tenant-A");

    await expect(
      api.as(viewer).createReport({
        format: "pdf", from: "2026-01-01",
        to: "2026-01-31", includeAttachments: true
      }, "unauthorized-test")
    ).rejects.toMatchObject({ status: 403 });

    expect(await reportDb.countForTenant("tenant-A")).toBe(before);
    expect(await quotaDb.snapshot("tenant-A")).toEqual(quotaBefore);
  });
});
```

These tests are **pseudocode for runners/fixtures**, not standalone executables. They show why tests must check **business side effects and quota ledgers**, not HTTP statuses alone. Use sandbox DBs/queues/providers and cap load tightly.

### 27.4. Fault Injection at Critical Checkpoints

```text
T1: Post-AuthZ, pre-cost estimation
T2: Post-atomic quota reserve, pre-job insert
T3: Post-durable job/outbox commit, pre-HTTP response
T4: Post-broker publish, pre-mark-dispatched
T5: Post-worker claim, pre-DB query
T6: Mid-large-batch as cancel signal arrives
T7: Post-provider charge / ambiguous response, pre-usage settlement
T8: Post-output write, pre-completion + signed link
T9: Two regions admit load near quota ceiling simultaneously
T10: Quota store unavailable during request burst
T11: DB pool saturated while critical traffic continues
T12: Worker lease expires yet stale worker resumes
```

At every checkpoint, verify **quotas hold, zero duplicate side effects occur, accepted jobs never vanish, and critical paths remain shielded**. Do not assume every failure yields the exact same HTTP status code.

### 27.5. Mutation Testing Safeguards

In an authorized sandbox, temporarily mutate:

- Remove `report.generate` permission check.
- Skip quota check or widen max input pages.
- Let estimator trust client `estimatedCost`.
- Drop unique constraint on the idempotency ledger.
- Turn off per-tenant concurrency caps.
- Drop cancel-signal propagation or max job deadlines.
- Let provider retries loop infinitely on `429`.
- Let upload extractor write files before checking byte caps.
- Remove GraphQL depth/cost limits.
- Make quota-store outages return `ALLOW`.

**At least one test or policy gate must catch every mutation.** If the suite stays green, essential availability invariants remain unproven.

### 27.6. Realistic Testing Without Causing Outages

Never point load generators at production or unauthorized endpoints. Enforce:

- Isolated sandboxes/tenants and synthetic data.
- QPS, cost-unit, total-request, and duration caps **inside the load generator**.
- Kill switches, named owners, schedules, and rollback plans.
- Live monitoring of SLOs, DB pools, queues, provider sandboxes, and spend.
- Incremental ramp-up halting immediately if guardrails trip.

The objective is **proving admission and backpressure**, not crashing live user systems.

## 28. Practical Exercise: Abused Report Service in Multi-Tenant SaaS

### 28.1. Current State

```text
Internet users
     |
     v
WAF: 100 requests/IP/second
     |
     v
API Gateway: AuthN only
     |
     v
Report API -- POST /reports/generate
     |
     +--> PostgreSQL (same pool as login/payment)
     +--> Queue (unbounded)
     +--> PDF Workers (auto-scale unlimited)
                 |
                 +--> OCR Provider (pay per page)
                 +--> Object Storage (versioned, no TTL)
                 +--> Email Provider

Current risks:
  1. Quota counts jobs/day only, ignoring CPU/rows/pages.
  2. Any logged-in user can invoke export-bulk.
  3. tenantId/priority/estimatedCost read from request body.
  4. A single job can scan all documents since 2010.
  5. PDF workers load all attachments into RAM.
  6. Search queries allow unbounded wildcards, sorts, and OFFSET.
  7. GraphQL exposes nested export/report mutations with no cost cap.
  8. Clients retry using fresh idempotency keys after timeouts.
  9. Unbounded pending jobs/tenant in a shared FIFO queue.
 10. Worker visibility timeout is shorter than report runtime.
 11. OCR retries lack backoff; provider frequently returns 429.
 12. Shared DB pool lets one report grab many connections.
 13. When Redis quota fails, API fails open to allow.
 14. OOM-killed workers leave orphaned temp files and reservations.
 15. Clicking cancel updates only UI; workers keep running.
 16. Signed download URLs live 30 days with no egress cap.
 17. Cloud autoscaling has no spend cap.
 18. Metrics log API latency only, ignoring actual job cost.
```

### 28.2. Design Requirements

1. **Map data flows/trust boundaries** and classify at least 12 sources of resource amplification.
2. **Separate permissions:** document read, report generate, export-bulk, job cancel, report download, quota admin, provider credentials.
3. **Design admission:** per-actor/tenant/global quotas, cost units, max job cost, concurrency, and queue caps.
4. **Build cost model:** rows, attachments, PDF pages, OCR pages, output bytes; separate estimated vs. actual.
5. **Fix request schema:** strip client-asserted tenant/priority/cost, derive from verified context, and bound date ranges/files/pages.
6. **Design report-job lifecycle:** durable state, outbox, idempotency, reservation/settlement, cancellation/reconciliation.
7. **Protect the DB:** scoped queries/indexes, query timeouts, connection pools, and shielding login/transactions.
8. **Fair scheduler:** tenant A sends 500 jobs while tenant B still meets SLOs.
9. **Handle OCR `429`:** retry budgets, jitter, circuit breakers, and global provider ceilings.
10. **Harden uploads/PDFs:** streaming, parser sandboxes, max output/temp bytes, cleanup.
11. **Fix GraphQL and search:** complexity/depth/query costs and allowed features.
12. **Handle Redis outages:** fail securely, bounded fallbacks if approved, recovery runbooks.
13. **Design spend caps:** infrastructure, provider, and egress caps; block unbounded autoscaling.
14. **Design observability:** admission verdicts, actual CPU/pages/bytes/cost, queue age, critical-path SLOs, abuse alerts.
15. **Write tests:** at least 12 negative tests, 6 positive tests, and 3 crash/fault-injection scenarios.
16. **Write an ADR:** compare sync reports, async queues, QPS-only quotas, cost-aware admission, and bulkhead isolation.

### 28.3. Reference Solution Guidance

**Target design:** Gateway authenticates callers; Report Use Case checks `report.generate`/`export-bulk` alongside tenant, resource, and approvals. Admission Service takes server-verified principals and normalized schemas, computes bounded estimated costs, reserves quota in a ledger atomically alongside job/outbox commits. Schedulers enforce per-tenant fair queues and per-job hard limits; workers run batched/streamed execution under deadlines/cancellation, container CPU/RAM/storage caps, and provider ceilings.

**Database:** isolate reporting queries to separate pools/replicas/workload groups; enforce max rows, query timeouts, keyset pagination, and scoped projections. Never let reports block logins or payments.

**Recovery:** retries with the same idempotency key return the existing job. Size visibility leases properly with conditional renewal; fence stale workers out of output commits. On crashes, reconcilers free orphaned reservations, purge temp files, and reconcile provider spend. Keep raw PII/credentials out of DLQs.

**Under overload:** reject or defer optional reports with clear status and retry advice; prioritize status/cancel/login. When quotas or PDPs cannot verify, refuse unlimited heavy jobs. Spend caps and provider quotas halt economic abuse.

**Evidence:** Tenant A cannot monopolize global slots; oversized page/output reports abort cleanly; concurrent duplicates produce one job; worker crashes leak zero quota; OCR `429` triggers no retry storm; unauthorized users create zero side effects; critical SLOs hold under controlled load tests.

**Residual risks:** estimators can misprice novel inputs, requiring continuous calibration, audits, capacity tuning, and emergency controls as legitimate tenants exhaust their own quotas or shared providers/DBs throttle.

## 29. Migrating from Synchronous Handlers to Resource-Protected Design

Legacy apps often run CSV/PDF exports inline inside HTTP handlers with zero cost quotas or cancellation. Never slap a `sleep` or in-process counter on top and call it done.

### 29.1. Risk-Ordered Migration Roadmap

**Step 1 — Inventory:** catalog resource-heavy functions across REST, GraphQL, RPC, queues, batches, crons, and admin CLIs. Record data sources, providers, side effects, owners, and bypasses.

**Step 2 — Measure baselines:** capture CPU-seconds, peak RAM, DB time/rows scanned, queue wait, output bytes, provider calls/spend, and p95/p99 latency per operation with PII-free telemetry.

**Step 3 — Define product contracts:** specify job bounds, concurrency, wait limits, quotas, SLAs/SLOs, output limits, and cancel/resume rules. Tell users clearly when requests exceed caps.

**Step 4 — Add input caps:** bound page sizes, date ranges, filters, upload bytes, and parser expansion. Add negative tests before adding capacity.

**Step 5 — Fix AuthN/AuthZ:** separate `read`, `generate`, `export-bulk`, `cancel`, and `quota-admin`; verify tenant/resource ownership at data authorities.

**Step 6 — Add admission/budgets:** server-side cost estimation, tenant/principal/operation quotas, and global guardrails. Block fail-open on quota-store errors.

**Step 7 — Shift to async jobs:** durable jobs + reservations/outboxes, bounded worker concurrency, and authorized status/cancel/download APIs.

**Step 8 — Protect dependencies:** query governors / DB pool isolation, provider rate/spend caps, worker CPU/RAM/ephemeral storage bounds, output TTL/cleanup.

**Step 9 — Add scheduler fairness:** per-tenant pending/in-flight caps, policy-driven weights/priorities, bounded backlogs. Test noisy neighbors.

**Step 10 — Add idempotency/recovery:** stable intent keys, worker leases/fencing, crash reconciliation, fault-injection suites.

**Step 11 — Roll out progressively:** watch admitted/rejected counts, SLOs, actual-vs-estimated cost, latencies, and false rejections. Never ship unlimited overrides just to silence tickets.

**Step 12 — Close legacy bypasses:** route REST v1, GraphQL, CLIs, and scheduled tasks through shared guardrails—or govern approved exceptions with owners, expirations, and audits.

**Step 13 — Post-deploy verification:** audit live rates/quotas, service IAM, DB connection limits, provider budgets, worker usage, and cancellation behavior.

### 29.2. Sync to Async API Shift: Managing Expectations

Before:

```text
POST /export -> hold HTTP connection 5 minutes -> return PDF
```

After:

```text
POST /export -> validate + authorize + reserve + persist job -> 202/jobId
GET  /export/{jobId} -> status/ETA if grounded in real evidence
POST /export/{jobId}/cancel -> authorized cancel
GET  /export/{jobId}/file -> policy-checked download
```

Never promise "ETA 30 seconds" when schedulers/queues can saturate; expose real queue status without guessing exact timestamps.

### 29.3. Preventing Double Charges and Double Reservations During Migration

If legacy v1 routes run alongside idempotent v2 routes, align both on a **shared logical intent key and domain invariant** so callers cannot double-execute by hitting both versions.

### 29.4. Ensuring Rollbacks Do Not Reopen Vulnerabilities

A flawed quota rollout can block real customers. Safe rollbacks revert to a **known conservative bound**, never back to unlimited synchronous handlers. Temporary exceptions need narrow scope, TTLs, approvals, and alerts.

### 29.5. Legacy Client Compatibility

Older clients may mishandle `202/429/503` or status URLs. Document error codes and retry contracts, version APIs cleanly, and measure breakage pre-enforcement—yet **never let legacy clients bypass hard resource caps** that threaten availability.

## 30. Sample Architecture Decision Record (ADR)

```text
ADR-119: Preventing Resource-Exhaustion Abuse in Report/Export Services

Context:
- Multi-tenant SaaS supporting search, reports, PDF/OCR, exports, and AI.
- Single requests can incur massive DB, worker, storage, and vendor
  costs poorly reflected by API QPS.
- Noisy tenants, compromised tokens, retry storms, or parser bombs can
  disrupt availability and inflate bills impacting peer tenants.
- Legacy endpoints run synchronously, queues risk unbounded growth, and
  heavy jobs share DB pools with critical APIs.

Decision:
- Every resource-intensive function has an owner and resource budgets
  for input complexity, CPU, RAM, wall time, I/O, output, and vendor
  costs matched to its use case.
- AuthN, function/resource AuthZ, schema validation, and admission run
  at the use-case/service boundary—never solely in UI or WAF IP limits.
- Enforce cost-weighted quotas per principal/tenant/operation, global
  capacity ceilings, and per-job hard limits; derive identity from
  verified sources, never client-sent tenantId/cost/priority.
- Admission uses atomic quota reservations, durable job state, and
  logical-intent idempotency keys. Maintain job + outbox/usage state
  consistently with crash/failover reconcilers.
- Run heavy tasks asynchronously in bounded queues/worker pools with
  per-tenant fair scheduling, reserved critical capacity, and
  propagated cancellations/deadlines.
- Bound search/GraphQL/DB query complexity, max pages/rows/time, and
  fan-out. Stream/sandbox parsers/uploads with uncompressed byte, page,
  frame, nesting, and storage caps.
- Separate DB reporting pools, provider call budgets, and egress limits;
  never autoscale workers unboundedly against shared DB/vendor bottlenecks.
- Enforce exponential backoff, jitter, max attempts, retry budgets, and
  idempotency; prevent broker redeliveries from duplicating effects.
- Bound output artifacts by bytes, access policy, TTL, and temp cleanup;
  scope signed URLs and downloads strictly.
- Quota/Policy Service failures never fail open to unlimited allow. Under
  overload, shed optional jobs first while shielding status/cancel/login
  and essential paths.
- Monitor estimated vs. actual cost, admissions/rejections, fairness,
  pending age, DB saturation, vendor usage, spend, and overrides; keep
  audits free of unnecessary raw secrets/PII.
- Require negative, concurrency, provider-fault, and bounded load tests
  prior to rollout.

Alternatives Considered:
- Simply enlarge cluster and turn on autoscaling.
- Rely solely on IP-based WAF limits or uniform QPS caps.
- Run reports synchronously behind Gateway timeouts.
- Add per-user Redis counters lacking durable job/quota state.
- Cost-aware admission + bounded async workers + fair scheduling
  + dependency isolation + runtime enforcement (Chosen).

Rationale:
- True per-request cost varies dramatically by inputs and fan-out.
- QPS or IP caps miss low-rate high-cost abuse.
- Bounded queues and fair shares curb noisy neighbors.
- Isolation keeps essential flows up during report overload.
- Durable reservations/idempotency stop retries or crashes from breaching
  quotas, duplicating jobs, or leaking capacity.

Trade-offs:
- Scheduling/queue latency increases; not all reports return instantly.
- Cost estimation is imperfect and needs actual-usage settlement.
- Operational complexity grows for quota periods, leases, job states,
  cancellations, and reconciliation.
- Certain valid huge jobs reject or require chunking/scheduling.
- Global caps and single-owner semantics can reduce optional-job
  availability across network partitions.
- Higher investment in monitoring, vendor sandboxes, and load testing.

Acceptance Criteria:
- Unauthorized or wrong-tenant callers create zero jobs/reservations.
- Client-tampered estimates cannot bypass server cost policies.
- Concurrent requests for one logical intent spawn one job/reservation.
- Multi-replica concurrency stays within tenant/global caps per chosen
  consistency guarantees.
- One overloaded tenant never drains DB/worker slots of critical APIs.
- Oversized parses/uploads/GraphQL/DB queries halt and clean up cleanly.
- Provider 429/timeouts trigger zero retry storms or excess charges.
- Worker crashes/cancellations/stale leases never leak quotas or temp files.
- Quota/Policy outages never fail open.
- Positive tests confirm valid reports, status/cancel, and critical flows
  continue operating under authorized test load.
- Alerts catch quota bypasses, spend spikes, backlog starvation, and
  drifting runtime bounds.

Residual Risks:
- Estimators may underprice novel patterns; maintain runtime hard caps
  and update cost models continuously.
- Shared vendors or DBs remain dependency bottlenecks; optional tasks
  may still shed during outages.
- Valid actors can still burn through granted quotas; layer billing,
  anomaly detection, approvals, and periodic tuning.
- Control planes, quota ledgers, and schedulers become high-value targets
  needing hardening, backups, least privilege, audits, and recovery runbooks.
```

## 31. Pre-Deployment Anti-Abuse Review Checklist

### 31.1. Purpose, Permissions, and Trust Boundaries

- [ ] Cataloged all heavy features: search, reports, exports, bulk edits, OCR, uploads, image/video, AI, admin maintenance, external APIs.
- [ ] Mapped data flows and trust boundaries from clients through DBs, queues, workers, storage, and providers.
- [ ] Assigned owners, access rights, data scopes, and SLOs per operation.
- [ ] Separated `read`, `export-bulk`, `generate`, `quota-admin`, and `job.cancel` where risk differs.
- [ ] Enforced AuthN/AuthZ and tenant/resource scope before reserving quotas or reading data.
- [ ] Never treated valid tokens, private IPs, or mTLS as license for infinite CPU/provider usage.
- [ ] Derived principals, tenants, workloads, costs, and priorities from trusted authorities rather than self-asserted body/header fields.
- [ ] Enforced equivalent policies across REST, GraphQL, gRPC, WebSockets, queues, cron jobs, and CLIs at the use-case boundary.
- [ ] Bounded admin maintenance overrides/JIT with scope, TTLs, approvals, audits, and budgets.

### 31.2. Inputs and Complexity

- [ ] Capped request bodies, page sizes, date ranges, batch counts, and requested resources.
- [ ] Bounded search depth/length, wildcards, allowlisted sorts/filters, scanned rows, and runtime.
- [ ] Enforced GraphQL depth/complexity/alias/batch limits and resolver cost metering.
- [ ] Scoped DB queries with indexed predicates, bounded results, timeouts, and pool guards.
- [ ] Capped uploads/archives by **uncompressed bytes, entry counts, nesting, pixels/frames/pages**—not compressed size alone.
- [ ] Sandboxed parsers/OCR with CPU/RAM/wall-time/temp-storage quotas and egress restrictions.
- [ ] Bounded tool-using AI by input/output tokens, model tier, tool calls, recursion/deadlines, and cost.
- [ ] Gave preflight cost estimators tight budgets so estimation never executes full queries.
- [ ] Metered actual runtime usage with hard caps catching estimator misses.
- [ ] Prevented recursive child tasks or fan-outs from minting fresh unbounded budgets.

### 31.3. Admission and Quotas

- [ ] Combined request rates, cost-weighted rates, concurrent jobs, pending jobs, and periodic budgets as appropriate.
- [ ] Scoped quotas by actor, tenant, operation, and global capacity rather than IP alone.
- [ ] Addressed anonymous, bot, and Sybil abuse without excessive false positives.
- [ ] Enforced atomic rate/quota updates across replicas/regions matching consistency guarantees.
- [ ] Protected global slots and reserved critical capacity from giant tenants.
- [ ] Prevented quota stores from failing open; approved and bounded any degraded fallbacks.
- [ ] Ignored client-sent cost estimates; bound quota reservations to verified identities/jobs.
- [ ] Persisted reservations, durable jobs, and outboxes atomically or via proven recovery protocols.
- [ ] Prevented duplicate logical intents from double-reserving or double-enqueueing.
- [ ] Rejected same-key payload conflicts while scoping keys against cross-principal/tenant leaks.
- [ ] Implemented settlement/reconciliation across crashes, cancellations, timeouts, and period rollovers.
- [ ] Ensured actual usage and vendor spend stay inside approved hard budgets.

### 31.4. Queues, Workers, and Fairness

- [ ] Bounded queue/pending capacity per tenant, bytes/cost, and global ceilings.
- [ ] Configured fair-share/weighted scheduling curbing starvation and head-of-line blocking.
- [ ] Scoped worker concurrency by tenant/operation/provider with reserved slots for critical work.
- [ ] Matched visibility timeouts/leases/retries to long jobs with deduplication and stale-worker guards.
- [ ] Enforced fencing/conditional state transitions at side-effect destinations where needed.
- [ ] Configured retries with max attempts, time/retry budgets, backoff/jitter, and DLQs.
- [ ] Blocked infinite poison-message retries and scrubbed unnecessary raw secrets from DLQs.
- [ ] Propagated deadlines/cancellation signals to DBs, loops, parsers, providers, and output stages.
- [ ] Confirmed job cancellation actually reclaims real resources beyond UI status flips.
- [ ] Added worker OOM/crash cleanup/reconciliation for temp files, object versions, and quota reservations.
- [ ] Confirmed container/runtime CPU/RAM/ephemeral-storage bounds hold across autoscaling.

### 31.5. Dependencies and Spend

- [ ] Isolated DB reporting pools/queries from draining login/payment/critical capacity.
- [ ] Applied circuit breakers/bulkheads on provider/DB faults without unauthorized provider fallbacks.
- [ ] Assigned independent quotas, concurrency caps, spend caps, and retry budgets for OCR/email/AI vendors.
- [ ] Prevented retry storms when providers return `429/503`.
- [ ] Bounded output objects by max size, artifact counts, prefix IAM, TTLs, and multipart cleanup.
- [ ] Scoped signed URLs/downloads by recipient/resource, TTLs, and egress/throttling rules.
- [ ] Mitigated cache stampedes, key cardinality bloat, and stale-content disclosures.
- [ ] Protected autoscaling with capacity/spend guardrails instead of scaling workers infinitely over bottlenecks.
- [ ] Enforced policy-derived priorities/SLOs rather than client-sent `priority=critical`.
- [ ] Verified load shedding never emits fake `SUCCEEDED` statuses or drops data silently.

### 31.6. Observability, Testing, Operations

- [ ] Measured baseline p95/p99, CPU-seconds, peak RAM, DB time/rows, queue age, output bytes, and vendor usage.
- [ ] Instrumented admitted/rejected counts, estimated vs. actual cost, quota burn, stuck jobs, and cancel latency.
- [ ] Monitored critical-path SLOs independently to ensure heavy jobs stay contained.
- [ ] Kept raw tokens, PII, and high-cardinality IDs out of metric labels.
- [ ] Audited verified actors, tenants, operations, reason codes, and outcomes cleanly.
- [ ] Set alerts for quota bypasses, autoscaling cost burn, provider `429` spikes, queue starvation, and orphaned reservations.
- [ ] Wrote negative tests proving AuthZ/complexity/quotas/concurrency/fail-secure block **before** side effects.
- [ ] Wrote positive tests proving authorized users still create, cancel, track, and download reports.
- [ ] Tested multi-instance concurrency checking real reservations and jobs, not HTTP statuses alone.
- [ ] Ran crash/fault-injection tests across DB commits, broker publishes, worker leases, provider responses, and quota outages.
- [ ] Ran mutation/config tests catching removed limits, inflated priorities, or enabled fail-open flags.
- [ ] Kept load tests authorized with synthetic data, kill switches, and total request/cost caps.
- [ ] Documented budgets and time-bound exceptions in ADRs with owners and safe rollbacks.
- [ ] Prepared incident runbooks for resource exhaustion, noisy neighbors, economic abuse, and vendor outages.

## 32. Self-Assessment Questions

1. Why can a request with valid AuthN and AuthZ still cause Denial of Service?
2. How does abusing a resource-intensive function differ from a typical volumetric DDoS?
3. What is EDoS, and why does autoscaling not always protect the platform?
4. Which resources can exhaust during PDF report generation or OCR?
5. Why do IP-based QPS caps fail to protect multi-tenant SaaS from low-rate, high-cost requests?
6. Why must tenant, user, operation, and global rate limits work together?
7. Does a valid bearer token grant unlimited CPU, provider tokens, or DB connections?
8. What permissions might distinguish `report.generate` from `report.export-bulk`?
9. Why must client-supplied cost estimates never govern quota decisions?
10. Which cost dimensions beyond request count belong in cost-unit pricing?
11. If an estimator underestimates by 10x, what runtime layers stop budget overruns?
12. How do hard limits, soft thresholds, daily quotas, concurrency limits, and pending queue caps differ?
13. Why can two API replicas checking quotas without atomic reservation exceed the budget?
14. How do idempotency keys prevent double-submits while failing to stop attackers flooding distinct keys?
15. How must quota reservations, job inserts, and outboxes coordinate across transactions and recovery?
16. When a worker crashes pre-completion, why is releasing quota purely on client timeout unsafe?
17. How does one shared FIFO queue create cross-tenant head-of-line blocking?
18. What is weighted fair scheduling, and why must priorities never come from request bodies?
19. How does bulkhead isolation keep essential login and payment flows responsive?
20. Why does splitting DB connection pools alone not guarantee reports cannot exhaust shared DB CPU/I/O?
21. How do visibility timeouts shorter than job runtimes cause duplicate execution?
22. Does lease expiry alone stop a stale worker from writing output? Where must fencing be enforced?
23. Why does cancelling an HTTP request not prove a worker stopped?
24. How do per-hop timeouts differ from an overall job deadline?
25. What fail-secure behavior should occur when the quota store or Policy Service fails?
26. Why does returning `Retry-After: 0` across overloaded requests worsen outages?
27. When an OCR provider returns `429`, how do backoff, jitter, circuit breakers, and retry budgets collaborate?
28. How can a search returning just 50 rows generate extreme database load?
29. What risks arise from deep pagination, wildcards, and unindexed sorts?
30. How do GraphQL nested lists multiply fan-out even when every `first` parameter looks small?
31. Why is capping GraphQL query depth alone insufficient when resolvers carry unequal costs?
32. How can a tiny compressed archive exhaust disk and memory, and at which stages must limits apply?
33. How does parser SSRF tie into resource abuse and cloud credential exposure?
34. Which budgets do AI applications need across tokens, tool calls, context, and model tiers?
35. Should prompt injection ever alter max tool steps or egress policies? Why not?
36. How do cache stampedes differ from cache pollution?
37. How can signed download URLs drive up egress bills even after file generation finished?
38. Can concurrency caps and spend caps replace one another?
39. Why reserve capacity for status/cancel and essential operations?
40. What permissions, approvals, and budgets must guard an operator running an emergency reindex?
41. How do SLOs and error budgets inform load-shedding order?
42. When shedding optional report tasks, should partial reports ever claim full success?
43. What test proves a tenant with 10,000 queued jobs cannot starve peer tenants indefinitely?
44. Does an HTTP `429` prove quotas enforced cleanly if a job already entered the queue earlier?
45. How should you respond when actual usage runs triple the estimated cost?
46. After a worker OOM, which states and artifacts need reconciliation and cleanup?
47. In active-active multi-region setups, how can eventual-consistent quota caches cause oversubscription?
48. Which metrics reveal low-rate requests burning massive CPU, DB, or provider spend?
49. In abuse investigations, why keep raw inputs/PII out of audits and job IDs out of metric labels?
50. Name five acceptance criteria for an ADR defending resource-intensive functions against abuse.

**Takeaway:** **Defending resource-intensive functions against abuse** goes well beyond throttling fast request rates. It ensures every **actor, tenant, operation, and job** consumes resources strictly within **authorized permissions and budgets**—even under pathological inputs, retries, worker crashes, or vendor failures. Combine **AuthN/AuthZ, input/complexity bounds, cost-aware admission, atomic quotas and concurrency, bounded queues, fair scheduling, backpressure, runtime hard caps, cancellation, idempotency, dependency isolation, and fail-secure handling**. Measure **actual costs, cross-tenant impact, and critical-path SLOs**, and prove invariants with negative tests, fault injection, and controlled load testing. A secure platform never lets one allowed yet costly feature bring down availability for everyone else.
