# Resource Limits and Quotas

**Resource limits** and **quotas** are mechanisms that enable a service to keep serving legitimate requests during traffic spikes, programming bugs, API abuse, or excessive resource consumption by a single user. Good design does more than cap request counts: it bounds **CPU, memory, connections, processing time, payload size, queued work, storage capacity, and downstream dependency costs**.

In the **Availability design** chapter of the **Secure Design Principles** module, the goal is to maintain availability using **least privilege, secure defaults, defense in depth, attack-surface reduction, and fail-secure error handling**. Even an endpoint with accurate authentication and authorization can suffer disruption if it allows spawning unlimited jobs, running expensive queries, or holding connections indefinitely.

> Design rule: every admitted piece of work must have a **bounded scope, resource budget, and finite deadline**; when a budget is exceeded, the system must reject, queue within bounds, or degrade functionality under a verified policy.

## Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **rate limits**, **quotas**, **concurrency limits**, **size/time limits**, **capacity**, and **backpressure**.
2. Identify resource-exhaustion points across APIs, workers, queues, databases, caches, object storage, and third-party services.
3. Design limits by user, workload, tenant, operation type, and resource; balance fairness with capacity for critical tasks.
4. Choose suitable limiting algorithms, estimate initial budgets, and prevent concurrency race conditions across multi-instance deployments.
5. Handle rejected requests, timeouts, dependency overload, retries, and limiter failures properly; test behavior under heavy load.

## 1. Commonly Confused Concepts

| Concept | What does it limit? | Example | Problem solved |
|---|---|---|---|
| **Rate limit** | Arrival velocity over a short window | Max 60 requests/min/user | Stops bursts, bots, or runaway retry loops |
| **Quota** | Cumulative usage over a period | 20,000 exports/month/tenant; 100 GB storage | Allocates resources by tier or budget |
| **Concurrency limit** | Tasks running simultaneously | 8 heavy report queries on a worker pool | Prevents exhausting connections, threads, CPU, or memory |
| **Request size/depth limit** | Size or complexity of a single request | JSON max 1 MiB; query depth max 5 levels | Stops a single request from exhausting resources |
| **Time limit/deadline** | Allowed execution/consumption duration | Query max 3 seconds; job max 10 minutes | Prevents holding resources indefinitely |
| **Backpressure** | Intake rate relative to consumption capacity | Stop accepting new jobs when queue is nearly full | Prevents unbounded backlog growth |
| **Resource isolation** | Scope of resources available to a component | Container memory limit; dedicated DB pool | Limits blast radius across workloads/tenants |

These mechanisms **complement one another**. A rate limit of 100 requests/min does not prevent a single request from decompressing a multi-gigabyte archive or running a multi-hour query. Conversely, container CPU limits do not guarantee tenant fairness if tenants share one queue and one database.

### 1.1. Example of a System That Appears to Have Rate Limiting

An application provides report downloads at `POST /reports/export`. The gateway throttles each account to 20 requests/min, yet each request can ask for a 10-million-row report. A user launches 15 concurrent jobs; workers generate large files, the database overloads, disk fills up, and normal requests time out.

The root cause lies in **per-request cost and concurrent execution count**, not arrival rate alone. A sound design might enforce simultaneously:

- At most **2 concurrent export jobs** per user and **6 jobs** per tenant.
- Each job reads only within the authenticated tenant scope and enforces policy caps on columns, rows, and export size.
- Total exported rows/bytes per tenant per day count toward a daily quota.
- Worker pools, DB connection pools, and queues have explicit bounds; jobs waiting too long are cancelled.
- Temporary and output files have retention limits, size caps, and cleanup policies.

These numbers are **illustrative only**. Production thresholds must be established through profiling, load testing, business requirements, and dependency capacity.

## 2. Identifying Resources and Trust Boundaries

To locate where limits belong, trace a request's path from the Internet to backend dependencies:

```mermaid
flowchart LR
    U[Client / Internet] --> G[Gateway / Edge]
    G --> A[Application API]
    A --> P[Worker pool]
    A --> C[(Cache)]
    A --> D[(Database)]
    P --> Q[(Bounded queue)]
    Q --> W[Background workers]
    W --> D
    W --> S[(Object storage)]
    W --> E[External provider]

    classDef boundary fill:#e9f2ff,stroke:#426aa0,color:#162c4b;
    class G,A,P,Q,W boundary;
```

Each component has distinct exhaustible resources:

| Processing point | Exhaustion risk | Recommended controls |
|---|---|---|
| Edge/Gateway | Connection floods, huge payloads, slowloris requests | Connection limits, timeouts, body/header caps, rate limits |
| API | Complex queries, deep recursion, heavy object allocation | Schemas, depth limits, field allowlists, cost budgets |
| Worker pool | CPU/thread/memory saturation | Concurrency caps, timeouts, per-job memory/CPU, bounded queues |
| Database | Pool exhaustion, slow queries, excessive row scans | Statement timeouts, pool caps, query limits, indexes, and filters |
| Queue | Unbounded backlog, growing storage cost, slow drain | Max depth/age, job-creation quotas, admission control, proper DLQ |
| Cache | High key cardinality, eviction of critical entries | Max memory, TTLs, key/value bounds, cache-stampede protection |
| Object storage | Unbounded uploads, orphaned temp files | Size/quota caps, storage classes, TTLs, lifecycle cleanup |
| Third-party services | Exhausted API quotas/budgets, cascading timeouts | Per-tenant budgets, semaphores, timeouts, retry budgets, circuit breakers |

**Trust boundaries** matter because *quota keys* themselves can be forged. If a client sends `X-Tenant-Id: enterprise` or `X-Rate-Limit-Key: other-user` and the server trusts it directly, callers can bypass limits or drain someone else's quota.

User or tenant quota keys must derive from the **authenticated principal**, trusted subscription/policy records, and actual target endpoint. IP addresses can serve as an auxiliary edge signal, yet IPs change, many users share NAT IPs, and `X-Forwarded-For` from untrusted networks is not an independent authentication source.

## 3. From Threat Model to Resource Budget

Before choosing a requests-per-minute number, ask **how much resource each request consumes in normal and worst-case scenarios**.

Example for a search API:

| Cost dimension | Measurement | Technical limits to consider |
|---|---|---|
| Request | RPS, body/header size, field count | Requests/sec per principal; max size |
| CPU | CPU milliseconds, regex/filter complexity | Query cost, operation count, or deadline |
| RAM | Peak heap/request, intermediate result size | Max result rows, streaming, memory cap |
| DB | Query duration, rows scanned, connections used | Pool bounds, statement timeout, indexes, pagination |
| External services | Call count and cost per call | Call budget, retry budget, circuit breaker |
| Response | Item count, byte size, stream duration | Limit/pagination, output size, and timeout |

### 3.1. Three-Tier Limiting Rule

1. **Per-request limits:** body bytes, batch item count, query tree depth, rows retrieved, runtime, CPU, and memory consumption.
2. **Per-principal/subject limits:** user, service account, API client, tenant, service plan, or action type; bounding both total volume and concurrent tasks.
3. **System-wide protection limits:** total cluster capacity, connection pools, worker pools, queues, disk, running jobs, and aggregate dependency cost.

An operation is admitted only when **all relevant constraints pass**. A tenant having remaining quota does not mean the cluster has capacity; the cluster having spare capacity does not allow a caller to consume another tenant's share.

### 3.2. Depth and Complexity Constraints

Byte-size limits alone cannot stop CPU-intensive requests. Examples:

- **GraphQL:** a request with deep nesting, many aliases, nested loops, or fan-out across resolvers. Enforce depth, breadth, field count, pagination, and real *query cost*; string length limits are insufficient.
- **Regex / parsers:** input triggering catastrophic backtracking or deep parser recursion. Use safe regex engines/libraries alongside timeouts or work bounds.
- **Uploads/compression/decompression:** a tiny archive can expand enormously; cap **both compressed and uncompressed sizes**, entry counts, and nesting depth.
- **Batch APIs:** cap element counts, per-element sizes, and aggregate cost. Never let a million-item batch slip past because it counts as "1 request."
- **Exports / streaming:** cap row counts, total bytes, transfer rate/timeouts, concurrent streams, and temporary copies.
- **AI inference or expensive queries:** budget by tokens, runtime, GPU/CPU-seconds, tool steps, or cost units; RPS does not accurately reflect consumption.

## 4. Distinguishing Rate Limits from Periodic Quotas

**Rate limits** protect short-term velocity. **Quotas** bound total consumption over a billing/usage cycle or resource budget.

Example tenant limits:

- Rate limit: 30 analysis requests/minute.
- Quota: max 100,000 compute units/month.
- Concurrency: max 4 simultaneous analysis tasks.
- Request limit: max 5,000 records/call.

A request may be rejected for exceeding concurrency even while monthly quota remains; another may fail due to exhausted quota even when the cluster is idle.

### 4.1. Choosing the Right Limit Key

| Key | Purpose | Design risks |
|---|---|---|
| IP or subnet | Throttle anonymous edge floods | Shared NAT/proxy IPs; spoofed headers if misconfigured; IP rotation |
| User ID | Protect accounts, ensure per-user fairness | Multiple accounts created to evade quotas if tenant cap is missing |
| Tenant/organization | Prevent one customer from disrupting others | Users within one tenant contend for quota; requires internal prioritization |
| Service/workload identity | Govern service-to-service traffic | One workload can drain shared pools if only end users are limited |
| Action/resource class | Account for differing task costs | Treating light and heavy operations alike distorts budgets |
| Cluster/dependency global | Protect actual platform capacity | Can reject whole groups without fair scheduling |

**Hierarchical quotas** apply simultaneously—for instance, `tenant:alpha` capped at 100 RPS, individual users within the tenant at 20 RPS, and export endpoints at 3 concurrent tasks. This limits the impact of a single high-volume account or tenant.

New, unauthenticated, or unidentified accounts should receive **conservative** allowances rather than "unlimited quota" due to missing a subject.

### 4.2. Avoiding Unfair Starvation and Quota Hijacking

A single cluster-wide limit can let a noisy tenant occupy all workers, causing normal users to time out before reaching execution. In multi-tenant systems, consider:

- Partitioning pools or **guaranteed minimum quotas** for critical business flows where needed.
- Enforcing per-tenant admission control before enqueueing work.
- Using fair queues/weighted fair queues so the heaviest sender is not served exclusively.
- Reserving system headroom for health checks, administration, recovery, and mission-critical operations under dedicated policies and permissions.
- Separating heavy, deferrable workloads from interactive request paths.

Task prioritization does not mean high-role users bypass every limit: maintain explicit policies, hard ceilings, and audits for all exceptions.

## 5. Rate-Limiting Algorithms

Common options include:

| Algorithm | Principle | Strengths | Limitations |
|---|---|---|---|
| **Fixed window counter** | Counts requests in fixed time intervals | Simple, easy to operate | Boundary bursts across adjacent windows |
| **Sliding window log/counter** | Tracks history over a rolling interval | Fairer at window transitions | Higher memory/precision cost or approximation error |
| **Token bucket** | Tokens refill at steady rate; requests spend tokens | Allows controlled bursts; suits cost weighting | Requires tuning bucket capacity and refill rate |
| **Leaky bucket / paced queue** | Dispatches requests at a uniform rate | Smooths downstream output | Increases latency; requires bounded queue |
| **Concurrency semaphore** | Permits at most N active tasks | Protects occupied execution resources | Does not cap cumulative daily/monthly volume |

### 5.1. Token Bucket with Weighted Costs

Let:

- `B` be bucket capacity (max tokens);
- `r` be token refill rate/second;
- `t` be elapsed time in seconds;
- `c` be tokens consumed by a request.

Before evaluating a request, update:

```text
available = min(B, previousTokens + r * elapsedSeconds)
allow     = (available >= c)
newTokens = allow ? available - c : available
```

For example, `B = 20` tokens and `r = 2` tokens/sec. A light request costs 1 token; a heavy query costs 5 tokens. A full bucket admits 4 consecutive heavy queries before waiting for refill. For workloads with widely varying costs, weighted costs match real consumption far better than counting every HTTP request equally.

**Note:** the formula describes the math at one instant. In multi-instance deployments, **check + deduct must be atomic** in a shared limit store or pre-allocated quota scheme; never read the balance and write it back in two separate operations.

### 5.2. When Token Bucket Alone Is Not Enough

A token bucket cannot stop tasks that hold connections open for hours after spending a single token on admission. Long-lived workloads also need **concurrency limits** and **deadlines**. Monthly budgets require **durable quota counters** or reservation/settlement tracking for cost units; never model precise monthly billing solely via in-memory buckets.

## 6. Admission Control and Backpressure

**Admission control** decides whether to accept new work **before** expending costly resources. **Backpressure** lets the system signal upstream callers that it cannot accept work at the current arrival rate.

```mermaid
flowchart TD
    A[Request arrives] --> B{Valid authn and authz?}
    B -->|No| X[Reject]
    B -->|Yes| C{Size / depth / cost within limits?}
    C -->|No| X
    C -->|Yes| D{User / tenant quota remaining?}
    D -->|No| R[429 or quota notice]
    D -->|Yes| E{Global capacity and concurrency available?}
    E -->|No| S[503 / backpressure / bounded queue]
    E -->|Yes| F[Reserve budget and permit]
    F --> G[Execute with deadline]
    G --> H[Commit usage, release permit, audit]
```

At parallel evaluation nodes, clarify **reservation order and rollback**. If quota is deducted yet no concurrency permit is acquired, the reservation must be refunded/adjusted per contract—otherwise quota leaks unfairly during overload.

### 6.1. Queue Bounds

An unbounded queue only **defers overload into the future**: arrivals outpacing processing grow the backlog, inflating memory, costs, and latency. Bound:

- **Depth:** maximum waiting messages/jobs per tenant and globally.
- **Age:** work waiting past expiry or losing relevance is cancelled by policy.
- **In-flight execution:** max worker concurrency to protect DBs and partners.
- **Retries:** retry count, backoff, jitter, and total retry budget to prevent infinite loops.
- **Dead-letter queue:** failure-analysis holding area with controlled retention, access, and sensitive-data scrubbing; a DLQ is not an infinite archive.

For interactive requests, failing fast when the queue is full is generally better than holding requests until timeout. For async jobs, return `202 Accepted` **only after durably persisting the job** and verifying queue/quota headroom; never return `202` for work not truly accepted.

### 6.2. Deadlines Must Propagate Through Dependencies

Suppose an API has a 2-second budget, yet the DB timeout is 30 seconds and each retry waits another 30 seconds. Incoming requests hold resources far longer than intended, saturating pools under spikes.

Enforce:

1. Overall request deadline (from receipt to expiry).
2. Downstream per-call timeouts smaller than the remaining budget.
3. Retry attempts and total retry duration, with *jitter* to avoid synchronized bursts.
4. Task/query cancellation when the request expires where supported by the stack.

When a caller cancels or times out, the server must know how far execution got; specifically, **never blindly retry data-mutating commands** without idempotency.

## 7. Estimating Concurrency and Capacity

A baseline approximation from Little's Law for a stable system is:

\[
L = \lambda W
\]

Where `L` is average concurrent items in the system, `λ` is average arrival/completion rate, and `W` is average time an item spends in the system.

**Example:** a service averages 150 requests/sec and 0.2 seconds end-to-end processing time. Average concurrency is approximately:

\[
150 \times 0.2 = 30
\]

If processing time degrades to 2 seconds at the same 150 requests/sec arrival rate, steady-state concurrency climbs to:

\[
150 \times 2 = 300
\]

If the system can handle only 60 active tasks, excess traffic piles up in queues and triggers cascading timeouts. That is why concurrency limits and backpressure must align with latency targets.

**Application caveat:** the formula uses steady-state averages and does not directly reveal safe ceilings for CPU, database locks, or peak tail latency. Real thresholds must come from **load testing, resource profiling, p95/p99 latency, spare headroom, and degradation behavior when dependencies slow down**.

### 7.1. Sizing Limits to the Weakest Dependency

Example:

- The API has 200 worker threads, yet the database has only 40 usable connections.
- Each heavy query holds a connection for 4 seconds.
- One tenant issues 100 concurrent queries.

Without a dedicated semaphore for heavy queries, the DB pool saturates and blocks lightweight endpoints too. Bound concurrency **before** acquiring a DB connection, consider isolating heavy-task pools, and reserve capacity for essential operations.

Limits must guard **truly scarce resources**, not merely API-tier instance counts. Auto-scaling more API replicas can drive total DB connections or downstream calls past database capacity.

## 8. Pseudocode: Combining Authorization, Quota, Cost, and Concurrency

The snippet below illustrates enforcing controls **before** executing a query. Hypothetical APIs like `quotaService.reserve` and `limiter.acquire` must be implemented atomically with timeouts and explicit state contracts.

```typescript
async function searchOrders(request) {
  const principal = await requireVerifiedPrincipal(request);
  const input = validateSearchRequest(request.body, {
    maxPayloadBytes: 128 * 1024,
    maxFilters: 12,
    maxPageSize: 100
  });

  // Estimate cost from query shape and server policy;
  // never trust client-asserted cost as sole basis.
  const cost = estimateServerSideQueryCost(input);
  if (cost > 100) return http422({ code: "QUERY_TOO_COMPLEX" });

  await authorize(principal, "orders.search", {
    tenantId: principal.tenantId
  });

  // Reserve must be atomic per user/tenant/action with expiration.
  const reservation = await quotaService.reserve({
    tenantId: principal.tenantId,
    userId: principal.id,
    action: "orders.search",
    units: cost,
    idempotencyKey: request.idempotencyKey
  });
  if (!reservation.allowed) {
    return http429({ code: "QUOTA_EXCEEDED" }, reservation.retryAfter);
  }

  let permit = null;
  let completed = false;
  try {
    // Shared semaphore protects DB pool; return overload if slot unavailable.
    permit = await dbSearchLimiter.acquire({
      tenantId: principal.tenantId,
      deadlineMs: 100
    });
    if (!permit) return http503({ code: "CAPACITY_BUSY" });

    const rows = await orderRepository.query({
      tenantId: principal.tenantId,
      approvedFilters: input.filters,
      limit: input.pageSize,
      statementTimeoutMs: 1500
    });

    completed = true;
    return http200(rows);
  } finally {
    if (permit) await permit.release();
    await quotaService.settle(reservation, {
      outcome: completed ? "COMPLETED" : "NOT_COMPLETED"
    });
  }
}
```

**Production requirements beyond this illustration:**

- Code is illustrative and not runnable standalone. Define whether quota charges on **admitted requests**, **processed data**, or **actual usage**, and how settlement behaves on errors/timeouts/cancellations.
- `settle` must be **idempotent**, avoid double-refunding quota, and use TTLs/reconciliation so reservations never hang when workers crash.
- If permit acquisition fails, policy must handle the reservation cleanly—never silently lose quota on infrastructure errors if contracts bill only for executed work.
- Avoid blocking too long inside `finally` or letting audit/quota errors mask resource cleanup; design explicit confirmation, safe retries, and pending-obligation tracking.
- Limiters must trust only verified principals/tenants; never use `request.body.tenantId` as authority.
- Authorization must still evaluate actual resources or record-level predicates; quotas **never replace authorization**.

### 8.1. Atomic Quota Updates

For active-job quotas, **read count -> compare -> insert** introduces race conditions: two requests both read count 3 against a limit of 4, and both create jobs 4 and 5.

Designs need:

- Transactions or atomic primitives for **check-and-reserve** on the same key.
- Idempotency keys so retries do not deduct quota multiple times.
- Leases/TTLs or reconciliation for orphaned reservations after worker crashes.
- Clear rules on when `FAILED`, `CANCELLED`, `READY`, or `EXPIRED` jobs stop occupying concurrency quota.
- Both **tenant-level and system-level** quota checks before launching expensive work.

Do not treat per-instance in-memory counters as cluster-wide limits unless budgets are explicitly partitioned and token/slot allocation is coordinated.

## 9. Multi-Instance Systems and Quota Accuracy

In distributed environments, multiple gateways or workers may update the same quota key concurrently.

| Approach | Advantages | Risks |
|---|---|---|
| Per-instance local counters | Low latency, no external store dependency | Total limit scales with replica count; easy to exceed quota |
| Shared store with atomic operations | More accurate cluster-wide limits | Adds latency/availability dependency, hotspot keys |
| Pre-allocated local budgets per node | Serves fast even when central store slows | Can strand unused quota; requires allocation and reclamation |
| Layered limits: edge + service + dependency | Defense in depth, guards each resource type | Must define ownership, ordering, and error responses clearly |

### 9.1. Fixed Windows and Boundary Bursts

Suppose a limit is 100 requests/minute per calendar minute. A caller sends 100 requests at second 59 and 100 requests at second 00. Within two seconds, 200 requests are admitted while respecting both window counts. If the backend cannot survive that burst, add short-interval limits, sliding windows, or appropriately sized token buckets.

### 9.2. What If the Quota Store Is Unavailable?

This is a deliberate **security-and-availability** design trade-off:

- For high-cost operations, sensitive data exports, or financial impact: typically **admit no new work** when mandatory quota/authorization cannot be verified.
- For low-risk reads: an **approved conservative local limit** with TTL, capacity cap, and monitoring signals may be used if policy permits.
- Regardless of mode, **last-resort resource guards**—connection pools, CPU/memory caps, timeouts, and queue depths—must stay enforced.
- Log degraded mode, recovery, and reconcile quota once the dependency returns.

Never implement "if Redis fails, let all requests pass without limits"; that turns an infrastructure fault into resource exhaustion. Conversely, failing closed on every request type can cause needless outages: differentiate by risk and business impact, yet **never drop hard resource limits**.

## 10. Resource Isolation and Defense in Depth

API-layer quotas must pair with physical/runtime resource limits:

### 10.1. Containers/Hosts

- Configure appropriate CPU, memory, and ephemeral storage limits for containers/pods alongside alerts and eviction policies near thresholds.
- Distinguish **resource requests** (scheduling placement) from **resource limits** (consumption caps) according to the orchestration stack.
- Cap processes/threads/file descriptors and connections as needed; an OOM-killed container restarts and loses unsaved in-flight work.
- Do not rely solely on auto-scaling: horizontal scaling does not resolve shared database or third-party bottlenecks.

### 10.2. Databases and Storage

- Bounded connection pools with acquire timeouts; query timeouts and row/cost caps.
- Separate paths for light reads, heavy reports, and admin tasks; enforce workload-scoped DB permissions.
- Storage quotas must count temp files, upload retries, snapshots, logs, and backups if they share budgets.
- When disk approaches full, reserve headroom for WAL/logs, compaction, replication, and recovery operations; never let normal jobs consume the very last byte.

### 10.3. Third-Party Resource Quotas

When calling payment, email, mapping, or inference providers, quotas must account for **provider-enforced rate limits**, monetary cost, per-key/project limits, and your own service capacity. Retry caps prevent traffic amplification when providers return errors. Reserve budgets for urgent or high-value tasks by policy.

## 11. HTTP Responses and Client Experience Under Limits

| Scenario | Reference response | Meaning to caller |
|---|---|---|
| Rate limit or API allowance exceeded | `429 Too Many Requests` | Slow down; follow `Retry-After` if provided |
| Daily/monthly quota exhausted without immediate refill | `429` or clearly defined domain error code | Display cycle reset and remediation; do not spin-retry |
| Request body too large | `413 Content Too Large` | Split or shrink payload |
| Query/batch overly complex | `400` or `422` per contract | Simplify request |
| Backend out of capacity / maintenance | `503 Service Unavailable` | Back off, bounded retries; do not add load |
| Processing timeout | `504 Gateway Timeout` or equivalent timeout error | Check operation status if non-idempotent |
| Unauthorized access | `401/403` per cause | Quotas never alter authorization outcomes |

Limit responses should give clients enough context to adapt: limit class, retry wait window, request/job ID, and a concise message. Never expose sensitive internal capacity figures or other tenants' quotas. Emit `Retry-After` only with a sensible estimate; never promise success at a given timestamp if capacity depends on ongoing load.

Legitimate clients should:

- Cap client-side concurrency and use exponential backoff with jitter on `429`/`503`.
- Honor `Retry-After` and stop when retry budgets or deadlines expire.
- Never rotate API keys/identities to evade quotas.
- Use idempotency keys and status-query APIs before retrying state-mutating jobs.

### 11.1. When Limits Can Be Weaponized to Disrupt Others

Attackers may try draining a tenant's or shared IP's quota to deny service to legitimate users. Therefore:

- Do not rely solely on one IP key for users behind NAT.
- Enforce hierarchical quotas, per-user/tenant fairness, and appropriate bot detection.
- Charge quota only against authenticated actions; never let clients attribute requests to another tenant.
- Define how failed or malformed requests consume quota so attackers cannot exhaust budgets via invalid payloads.
- Reserve reasonable capacity for login, account recovery, health checks, and core security operations when required by the threat model.

## 12. Monitoring, Alerting, and Tuning

No static threshold fits every traffic profile. Monitor continuously to tune limits and catch policy gaps.

| Signal group | Metrics to observe |
|---|---|
| Traffic | RPS, bursts, request sizes, endpoint/action distribution |
| Throttling/overload | `429`/`503` rates, rejection reasons, quota utilization |
| Latency | p50/p95/p99 latency, permit/pool/queue wait times |
| Workers/queues | Active concurrency, backlog depth/age, retry counts, DLQ, job timeouts |
| Dependencies | DB connection utilization, query durations, provider throttling, failure/circuit states |
| Resources | CPU, RAM, OOMs, disk fill, file descriptors, cache evictions |
| Fairness | Top tenants/users by cost, impact on peer tenants, queued job counts |

Use normalized IDs or buckets in metrics to prevent **high cardinality** (e.g., never attach unique request IDs as metric labels). Logs and traces must support diagnostics without storing tokens, customer data, or secrets.

A tuning workflow:

1. Capture baselines across representative traffic and request shapes.
2. Measure latency percentiles, CPU/memory, DB pools, downstream costs, and saturation points.
3. Set initial limits with headroom; test bursts and slow dependencies.
4. Watch for false positives: which legitimate tasks get blocked; rebalance quotas or split workloads.
5. Test missing quota-store dependencies, cancellations, worker crashes, retry storms, and recovery.
6. Update policies through versioned, reviewed, rollback-capable config—never raise every cap indiscriminately just to mask one bottleneck.

## 13. Practical Scenario: Report Exports in Multi-Tenant SaaS

**Context:** a platform hosts three tenants. Tenant `alpha` has 200 users, `beta` has 20 users, and `gamma` runs a nightly aggregation job. The API exposes two operations:

- `GET /orders`: reads paginated orders, up to 100 records per page.
- `POST /reports/export`: exports data files, consuming heavy CPU and long DB queries.

The platform has 16 workers, a 24-connection DB pool, and a finite temporary storage bucket. When `alpha` triggers 100 concurrent reports, `beta` cannot view its order list. This is a failure of **isolation, admission control, and resource bounds**, even though every request is authenticated.

### 13.1. Design Solution

1. **At the Gateway:** bound connections/bodies/headers, rate limit by principal, and reject oversized payloads; trust identity/tenant solely from valid authentication.
2. **At the Service:** authorize `orders.read` and `reports.export` separately; validate filters, pagination, field allowlists, and per-action cost caps.
3. **On export job creation:** enforce daily/tenant quotas, max pending jobs, and concurrent jobs per user/tenant; admit jobs only after atomic reservation and confirmed queue headroom.
4. **At the Worker:** enforce global export concurrency; apply DB pool/query timeouts, cap row/byte outputs, and cancel overdue jobs.
5. **At Storage:** enforce temp-file quotas, TTLs, and cleanup; never let unowned or failed-job objects occupy disk indefinitely.
6. **Fairness:** separate resources for fast read endpoints and export workers so `alpha` cannot monopolize the DB pool.
7. **Safe degradation:** when the DB slows or the quota service fails, stop admitting new expensive exports; return accurate overload errors without triggering retry storms.

Illustrative **exercise values only**, not validated operational numbers:

| Limit | Illustrative value |
|---|---|
| GET orders | 120 requests/min/user; max 100 rows/page |
| Export job creation | 10 jobs/hr/user, 100 jobs/day/tenant |
| Running exports | 2 jobs/user; 4 jobs/tenant; 8 jobs cluster-wide |
| Pending exports | 20 jobs/tenant; 60 jobs cluster-wide |
| Per export | 100,000 rows, max 100 MiB, 5-minute deadline |
| Temp storage | 24-hour TTL; cleanup on failed/expired jobs |

The cluster-wide cap of 8 jobs must be measured against real DB and worker hardware: if each job uses too much RAM, the safe cap must be lower; if queries are optimized and DB headroom exists, it can be adjusted. Reasonable numbers on paper still fail without load testing.

### 13.2. Evaluating Flawed Designs

| Approach | Why is it insufficient? |
|---|---|
| Only 100 requests/min per IP | Shared NATs and multiple users; export requests vary dramatically in cost |
| Only capping each tenant at 4 running jobs | Pending jobs can still queue unboundedly and fill storage |
| Each instance holds an 8-job semaphore | Scaling to 10 replicas raises total concurrency to 80 |
| Doubling worker count when DB slows | Slows the DB down further and triggers cascading failure |
| Returning `202` then dropping jobs when queue is full | Caller believes work was accepted; breaks consistency |
| Allowing all requests through when quota store fails | Opens a resource-exhaustion backdoor right when the system is weakened |
| Blocking all users because one large tenant overloaded | Fails fairness and isolation guarantees |

## 14. Security and Availability Test Suite

| Test case | Scenario | Expected outcome |
|---|---|---|
| Rate burst | 200 requests in one second against a lower limit | Excess is blocked; backend does not exceed capacity |
| Window boundary | Requests clustered at end of minute and start of next | Bursts remain controlled by appropriate limits |
| Tenant quota | Two users in the same tenant near quota cap | Total quota is not exceeded via race conditions |
| Tenant spoofing | Client sets `X-Tenant-Id` to another tenant | Cannot evade quota or spend the victim tenant's quota |
| Shared IP | Many users behind the same NAT | Identity-based limits work properly; edge caps do not break the service |
| Oversized payload | JSON exceeding max body size | Rejected before parsing or large allocations |
| Anomalous archive | Small compressed file expanding huge | Stopped as soon as uncompressed limit is hit |
| Complex query | GraphQL with many aliases/deep nesting or heavy filters | Blocked via cost/depth/deadline |
| Concurrency | 100 simultaneous exports | Only allowed slots execute; remainder queue boundedly or reject |
| Full queue | Slow workers for an extended window | API stops admitting jobs past bounds |
| Slow DB | Queries degrade from 200 ms to 10 seconds | Deadlines, DB pools, and semaphores hold bounds |
| Retry storm | Provider returns repeated 429/503 | Retries use backoff/jitter/budget without load amplification |
| Quota service outage | Quota store times out | Safe degradation policy applied; never opens infinitely |
| Orphaned reservation | Worker crashes after reserving | Reservation is cleaned up or reconciled; quota not leaked forever |
| Multi-instance race | Two nodes receive requests simultaneously | Cluster-wide counters/slots stay faithful to contract |
| Client abort | Caller disconnects mid-heavy task | Cancellation/deadline reclaims resources appropriately |
| Noisy neighbor | Tenant A continuously submits heavy jobs | Tenant B and essential endpoints keep meeting SLOs |
| Nearly full disk | Temp files, caches, and logs grow rapidly | Non-essential jobs halt; operational headroom preserved |
| Auditing | Rejection/overload states recorded | Proper metrics and traces without exposing tokens or user data |

### 14.1. Architecture Critique Questions

- How much CPU, memory, connections, I/O, and time can the single most expensive request consume?
- When one tenant exhausts its quota, can other tenants still use essential services?
- Are limits per-instance or enforced cluster-wide?
- Can clients forge quota keys or exhaust another party's quota?
- When queues fill, dependencies slow, limiters fail, or jobs cancel, what releases permits and reservations?
- Which load tests justify the chosen numbers, and what headroom remains if a replica dies?
- Do alternate paths like GraphQL, batch, admin, export, or background jobs bypass API limits?
- Does rejected traffic add extra overhead via retries, verbose logging, or miscounted quotas?

## 15. Pre-Deployment Checklist

- [ ] Enumerated all exhaustible resources: CPU, RAM, DB, network, threads, disk, queues, third parties.
- [ ] Separated rate limits, periodic quotas, concurrency, request cost, timeouts, and storage limits.
- [ ] Enforced **per-request** bounds on body/depth/batch/rows/bytes and computational cost.
- [ ] Enforced quotas by verified identity, tenant, workload, and action; never trust self-asserted keys.
- [ ] Enforced system-wide and dependency limits; ensured fairness and reserved headroom for critical flows.
- [ ] Atomic check-and-reserve for quotas/permits with idempotency, TTLs, settlement, and crash cleanup.
- [ ] Bounded queues, deadlines, cancellation, and retry budgets; never accept jobs without durable persistence.
- [ ] Limits hold even when scaling replicas or when the quota store fails.
- [ ] Proper `429/503/413` responses, smart retry guidance, and no leakage of internal data.
- [ ] Separated pools and capped CPU/memory/disk for resource-intensive workloads.
- [ ] Metrics cover rejections, saturation, p95/p99, backlogs, retries, and cross-tenant fairness.
- [ ] Tested bursts, costly requests, multi-instance races, slow dependencies, full queues, and recovery.

## Takeaways

**Resource limits and quotas** are multi-layer safeguards for availability. Rate limits govern velocity, quotas allocate periodic usage, concurrency caps protect active resources, deadlines prevent runaway tasks, and backpressure prevents infinite backlogs. Limiting request counts at the Gateway alone is never enough: evaluate permissions and real cost, enforce per-tenant and global ceilings, prevent allocation races, and design safe degradation when dependencies fail. That turns secure defaults and defense in depth into verifiable load resilience and protection against resource exhaustion.
