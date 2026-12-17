# Availability as a Security Concern: Designing Systems That Continue Serving the Right Users During Failures or Attacks

A payment platform suffers no data leaks and no unauthorized transaction modifications, yet **customers cannot complete payments for three hours** because a lookup endpoint is flooded with requests. For users and the business, the system has failed **availability security**. Similarly, a healthcare service whose data is strongly encrypted but cannot read medical records in an emergency, or an authentication system that becomes overloaded and halts every dependent service, both present serious security issues.

**Availability** in information security is the ability of **authorized principals** to access and use a service, data, or function **when needed, within defined time and quality bounds**. It is the **A** component of the **Confidentiality – Integrity – Availability (CIA)** triad. Unlike a simplistic "server is still running" view, security availability also examines **who can render the service unavailable, the blast radius under abuse, whether recovery paths are safe, and whether the system preserves security invariants during degraded service**.

Within the **Availability design** chapter of the **Secure Design Principles** module, the lesson **"Availability as a Security Concern"** guides you in applying least privilege, secure defaults, defense in depth, fail secure, attack-surface reduction, and trust-boundary identification to disruption-resistant design. This is a **pre-implementation architecture design** lesson: setting service objectives, mapping dependencies, bounding shared-resource impact, choosing safe degradation modes, and testing failure scenarios and resource-exhaustion attacks.

**Learning objectives:** distinguish availability from pure uptime and reliability; build a threat model for DoS and dependency failures; define function-level SLI/SLO/RTO/RPO; design admission control, quotas, backpressure, circuit breakers, retries, and idempotency; handle IdP/PDP/KMS failures without failing open; contain blast radius across tenants and regions; and plan backup/restore, fault-injection tests, ADRs, and acceptance checklists.

## 1. Why Is Availability a Security Property?

A secure system must protect **three related but non-interchangeable objectives**:

| Property | Core question | Failure example |
| --- | --- | --- |
| **Confidentiality** | Who **must not** view the data? | A user in tenant A reads tenant B's contracts |
| **Integrity** | Who **must not** modify or corrupt the data? | A worker records an incorrect payment outcome |
| **Availability** | Who **is authorized** to use the function when needed? | Abusive traffic prevents legitimate buyers from paying |

An action that causes loss of availability can be an **intentional attack**: network DDoS, requests triggering expensive processing, exhausting connection pools, queues, or memory, repeatedly invoking report exports, locking out accounts en masse, or hijacking configuration controls to disable the service. It can also be an **unintentional fault**: a bad deployment, expired certificate, DNS failure, KMS outage, DB-locking migration, tight worker retry loops, or insufficient capacity.

**Security is not only about defending against attackers.** A dependency failure can become a security incident when it prevents legitimate users from performing an essential function; at the same time, attackers can **deliberately trigger failure conditions** that the design did not anticipate.

### Availability Must Describe "The Right Users, The Right Function"

- The health API returns `200`, yet `POST /payments/confirm` always times out: **process liveness is not availability of the payment function**.
- Returning `200` with another tenant's invoice data to reduce latency: this is **not acceptable availability**, because confidentiality is broken.
- Disabling authorization checks when the PDP fails to keep uptime high: responses may rise, but **security availability never permits silently sacrificing authorization**.
- A user is browsing orders while the queue grows unboundedly: the service fails to complete within its committed time bound, even without returning an HTTP error.

Therefore, availability requires criteria for **correct functionality, timeliness, proper scope, and preservation of minimum security safeguards**.

## 2. Availability, Reliability, Resilience, and Recoverability

These concepts are closely related, not synonymous:

| Concept | Focus | Example |
| --- | --- | --- |
| **Availability** | Proportion of time or requests in which a function is usable within target bounds | 99.9% of legitimate payment requests complete before their deadline |
| **Reliability** | Ability to operate correctly and consistently under defined conditions | No duplicate payment errors or crashes during processing |
| **Resilience** | Ability to absorb incidents, limit impact, and continue/recover | One zone fails, yet priority functions continue serving |
| **Recoverability** | Ability to return systems and data to an acceptable state after an incident | Restoring the DB from backup and replaying under control |
| **Security availability** | Availability under the assumption that actors may intentionally trigger faults, exceed limits, or compromise part of the system | Tenant A cannot use its own quota to deprive tenant B of essential functions |

A system with multiple replicas is not necessarily resilient if **all replicas call a single shared DB, IdP, DNS, or KMS**. A system with backups is not necessarily recoverable if restores have never been tested, backup decryption keys are lost, or backup access resides in the same account compromised by ransomware.

### Do Not Equate Adding More Machines with DoS Protection

Adding replicas can improve throughput capacity, but if each client request triggers **100 DB queries or a KMS signing operation**, adding replicas can sometimes **amplify load onto the shared bottleneck**. Protecting availability requires examining **per-request cost across the entire data path**, not just the count of web servers.

## 3. Threat Model: Who Can Render the System Unavailable?

When building a threat model, distinguish actor capabilities:

| Actor/incident | Capability | Availability risk |
| --- | --- | --- |
| **Unauthenticated Internet visitor** | Sends requests to public endpoints; may open many connections from one or more sources | Floods edge, parser, login/search; exhausts CPU/connections |
| **Authenticated user** | Uses legitimate quota but can automate requests and probe boundary inputs | Heavy exports/queries, worker hogging, noisy-neighbor tenant |
| **Malicious or compromised tenant** | Creates many jobs, uploads files, schedules concurrent queries | Exhausts shared DB/queue/object storage, impacting other tenants |
| **Compromised service/worker** | Uses the workload's legitimate credentials, APIs, and network access | Retry storms, pool exhaustion, fake events, disabling dependent workloads |
| **Abused operator/CI** | Modifies config, scaling, deployments, IAM, DNS, or policies | Widespread service outage, destruction of recovery capabilities |
| **Failed dependency** | IdP, PDP, KMS, DB, broker, DNS, cloud, or vendor unavailable | Cascading failures along the dependency graph |
| **Resource failure** | AZ power outage, full disk, network partition, clock skew | Bad failover, quorum loss, stale data, or inability to write |
| **Ransomware/data deletion** | Modifies/deletes data/backups or locks keys | Service cannot recover even if frontend remains up |

**Do not assume attackers have unlimited privileges.** For instance, an Internet user cannot automatically alter DB config; a compromised Pod can call APIs granted to it, but is not automatically cluster admin. The design must explicitly state **trust boundaries, abusable privileges, and shared components**.

### Questions Driven by a Security Perspective

1. Are there any **unauthenticated** endpoints that invoke database/search/KMS with high cost?
2. How many requests/jobs/files can one user create, **what resources does each unit consume**, and who pays the cost?
3. If one tenant occupies all workers or the connection pool, are other tenants blocked?
4. Do client/service retries amplify failures when a dependency is slow?
5. Can someone render authentication/authorization unavailable to force the service to **fail-open**?
6. Can a single person or a single credential delete both live data and independent backups?
7. Could a failover decision read stale data, skip authorization checks, or process a payment twice?
8. In degraded mode, **which functions must stop**, and which can continue while still protecting CIA?

## 4. Security Invariants of Availability Design

Define **testable** invariants, not just a vague wish that "the service is always online":

> **AV-01 — Legitimate service:** Legitimate requests from critical user groups retain a fair opportunity to be served within defined SLO bounds when subjected to load/failures covered by the threat model.

> **AV-02 — Resource bounds:** Inputs, requests, jobs, and connections are bounded by appropriate **bytes, time, complexity, or concurrency** limits; no single caller can consume unbounded resources.

> **AV-03 — Tenant isolation:** Quotas, concurrency limits, and access controls on shared resources prevent one tenant from intentionally or accidentally depriving another tenant beyond accepted thresholds.

> **AV-04 — Bounded retries:** Timeouts and retries are bounded with backoff and jitter; they do not multiply load onto a failing dependency.

> **AV-05 — No unauthorized effects during outage:** When IdP/PDP/KMS or essential attribute sources fail, services do not fall back to broad-privilege paths, return out-of-scope data, or create unauthorized side effects.

> **AV-06 — Consistent critical operations:** Retries, redelivery, failover, and concurrent workers do not execute duplicate payments, reservations, or sensitive data exports outside business rules.

> **AV-07 — Failure containment:** Failures of a single request, dependency, tenant, or failure domain do not automatically propagate system-wide via uncontrolled shared pools, queues, or retries.

> **AV-08 — Recovery evidence:** Data, configuration, and credentials can be recovered within approved RTO/RPO; backups have integrity protection, independent access controls, and periodic restore tests.

> **AV-09 — Observable degradation:** The system measures latency, success rate, backlog, admission rejections, and service capability across **critical user journeys**, not just process health.

> **AV-10 — Protected control plane:** Scaling, routing changes, feature flags, limits, IAM, and failover are access-controlled; a low-privilege actor cannot disable all protective layers.

> **AV-11 — Data consistency under degradation:** Failover/cache/read-only modes do not implicitly allow reading wrong-tenant data, accepting revoked grants indefinitely, or writing data using stale state.

> **AV-12 — Graceful, policy-defined degradation:** Under resource exhaustion, the system prioritizes essential functions and rejects/defers lower-priority work by policy; it never silently disables authentication or mandatory auditing.

Each invariant needs an **owner, applicability conditions, observability signals, and concrete negative/fault tests**. For example, AV-03 must measure tenant B's latency/errors while tenant A generates load in an authorized test environment; AV-05 must verify DB/queue/email/payment side effects, not just HTTP status codes.

## 5. Drawing a Data Flow Diagram and Dependency Graph for a Critical Flow

Example of a multi-tenant ordering system:

```mermaid
flowchart TD
    USER["Customer / request"] --> EDGE["CDN / WAF / edge admission"]
    EDGE --> API["Order API / authentication + authorization"]
    API --> IDENT["IdP / token verifier / PDP"]
    API --> DB[("Order DB / connection pool")]
    API --> REG["Trusted job registry"]
    REG --> BROKER["Message broker / bounded queue"]
    BROKER --> WORKER["Payment worker / concurrency limit"]
    WORKER --> PAYMENT["Payment provider"]
    WORKER --> DB
    API --> CACHE[("Scoped cache")]
    API --> KMS["KMS / secrets for protected data"]
    EDGE --> STATIC["Public/static content"]
    OBS["Monitoring / control plane"] -.-> API
    OBS -.-> WORKER
```

### Two Graph Layers Must Be Separated

The **data-flow graph** shows where data and authority travel: requests, tokens, queues, DB, files, caches, outputs. The **dependency/failure graph** shows **losing which component halts which function**. A Redis cache might be an optional optimization for product pages yet a mandatory dependency for a distributed rate limiter; losing Redis might not break the API immediately, yet it **disables load limits**, turning a fault into a DoS path.

### Per-Function Dependency Table

| Function | Essential dependencies | How can it degrade? | What must never be done |
| --- | --- | --- | --- |
| View public pages | CDN/static, partial catalog | Serve valid cached content classified as public | Return cached private data of another user |
| View private orders | Identity, permission, scoped data | Report temporary unavailability or use still-valid grant per policy | Bypass authz or fall back to a default tenant |
| Create payment request | Authn/authz, order DB, payment intent | Keep request pending; do not charge when preconditions are unmet | Charge twice or create an unrecorded payment |
| Export report | Policy, DB, worker, private storage | Bounded queue, lower priority than checkout | Fall back to a public bucket when the private store fails |
| Send notification email | Bounded queue, mail provider | Bounded retries, DLQ/quarantine, and alert | Infinite retries or sending to the wrong recipient |
| Post-incident recovery | Backups, keys, DNS/routes, IAM, operations staff | Read-only mode if data is verified | Restore from an unverified snapshot or open all permissions |

**Design question:** on each edge, if the dependency **is 10x slower, returns 50% errors, goes completely down, or returns stale responses**, what does the calling service do, and does it affect permission/data security? Write these assumptions into a **failure contract** rather than waiting until an incident to decide.

## 6. Defining Objectives: SLI, SLO, SLA, Error Budget, RTO, and RPO

You cannot protect a vague availability goal. Before picking multi-region, HPA, or a CDN, define **critical functions and acceptable disruption levels**.

| Term | Meaning | Practical example |
| --- | --- | --- |
| **SLI (Service Level Indicator)** | Observable measure of service quality | Ratio of eligible payment confirmations completing within 2 seconds without business/system errors |
| **SLO (Service Level Objective)** | Internal target for an SLI over a window | 99.9% of eligible payment confirmations meet the SLI over 30 days |
| **SLA (Service Level Agreement)** | Contractual commitment to stakeholders, potentially including remedies or penalties | Availability commitment and breach handling |
| **Error budget** | Allowed margin of degraded quality/disruption under the SLO | With a 99.9% SLO, up to 0.1% of eligible requests may miss the SLI in the window |
| **RTO (Recovery Time Objective)** | Maximum target time to restore a function after a scenario-specific incident | Restore payment capability within the approved RTO |
| **RPO (Recovery Point Objective)** | Target maximum acceptable data loss measured in time upon recovery | Orders may lose at most the agreed time window of data |
| **MTTD/MTTR** | Actual measured detection/recovery times | Detect payment failures within minutes; track remediation duration |

**Numeric example:** if a time-based SLO is 99.9% over **30 days** and every minute carries equal weight, the downtime budget equals roughly **43.2 minutes**. If the SLO is based on **eligible request count**, the error budget is a ratio of failing requests and **does not automatically convert to minutes** when traffic is uneven. Do not present a single uptime number as a guarantee across all actions.

### Choosing SLIs That Do Not Hide Attacks

Measuring `GET /health = 200` does not tell you whether buyers can pay. For security-aware availability, consider:

- **Request-based success:** are eligible requests processed accurately, with the right tenant/permissions, before their deadline?
- **Journey-based success:** can users complete login -> item selection -> payment?
- **Tail latency:** p95/p99, not just averages; starvation of legitimate requests can be masked by many fast requests.
- **Per-tenant/per-tier:** a single customer group experiencing DoS can disappear in aggregated metrics.
- **Queue lag and job age:** if the API accepts `202` but jobs are not processed within the committed timeframe, the journey has failed.
- **Side-effect correctness:** do not count a duplicate-charged transaction as successful just because it responded quickly.

**Preventing SLI manipulation:** do not exclude every rate-limited request from the denominator just to make success rates look good. Clearly define **eligible traffic**, separate identified abusive traffic from legitimate users, and track a dedicated metric for **false-positive denial**. Consider separating **edge security SLI**, **API SLI**, and **user-journey SLI**.

### SLO Differs from RTO/RPO

SLO describes quality **over a rolling/calendar window**; RTO/RPO describe **post-incident recovery targets**. A system with a high SLO whose backups cannot be restored still carries catastrophic risk. Conversely, solid backups with a multi-day RTO do not fit a payment path committed to recovering within hours.

**Near-zero RPO** for financial transactions requires appropriate data storage and reconciliation architecture; a once-daily backup cannot achieve it on its own. Do not pick RTO/RPO numbers because they "sound safe"; derive them from **business impact, data classification, obligations, and real recovery tests**.

## 7. Failure Domains, Single Points of Failure, and Blast Radius

An HA system must account for **shared** resources: if two replicas share one DB, one KMS key, one IAM role, one network segment, or one bad config, they can fail together.

### Common Failure Domains

| Failure domain | Example | Blast-radius reduction |
| --- | --- | --- |
| **Process/container** | Memory leak, crash | Bounded resources, health/restarts, appropriate replica count |
| **Node/host** | Disk/CPU/network failure | Spread scheduling, noisy-neighbor limits, node capacity headroom |
| **Availability Zone** | Local power/network outage | Replicas & appropriate multi-AZ data quorum/replication |
| **Region** | Major regional outage | Multi-region when RTO/RPO and cost justify it; DR runbook |
| **Shared data plane** | DB, broker, Redis, or KMS congestion | Quotas, pool isolation, HA, and backpressure |
| **Control plane** | Bad IAM, CI/CD, DNS, or config rollout | Privilege separation, staged rollouts, rollback, controlled break-glass |
| **External provider** | Payment/email/vendor timeout | Timeout/retry contracts, `Pending` states, reconciliation |
| **Logical shared dependency** | Buggy library/config across all replicas | Canaries, version pinning, independent failure testing |

### There Is No Single Multi-Region Choice That Fits Every Problem

Having two regions can increase service resilience, yet also introduces risks:

- **Split-brain:** both regions believe they hold write authority, causing duplicate charges or conflicting state writes.
- **Replication lag:** the standby region serves revoked roles/data or un-replicated orders.
- **Quorum loss:** consistency-first designs may have to halt writes when quorum is lost; this can be the right choice to protect integrity.
- **Common-mode failure:** a bad config deployment or shared IAM deny still breaks both regions.
- **Cost and complexity:** DNS/routing failover, keys, auditing, monitoring, and restores must all be tested.

**Do not "prioritize availability" by letting two regions write independently to a financial resource without conflict prevention.** Availability is one objective within CIA; the design must specify which operations tolerate stale data and which require strong consistency.

### Dependency Budget

For every critical path, document **hop count, timeouts, fan-out, concurrency limits, and criticality**. An API sequentially calling five services each with a 10-second timeout can push the user journey well past its SLO. Set an **overall deadline** for the request, allocate timeouts from remaining time, and cancel work that is no longer useful when possible.

## 8. Edge Protection and DDoS: Reducing Traffic Reaching Expensive Resources

At the Internet layer, volumetric DDoS can exhaust edge/network bandwidth or processing capacity before application logic is ever invoked. Controls such as **CDN, Anycast, upstream DDoS mitigation, WAF, network filtering, and bounded autoscaling** reduce load, but must work alongside application-layer controls.

### Distinguishing Protection Layers

| Layer | Purpose | Does not solve on its own |
| --- | --- | --- |
| **Upstream/network DDoS mitigation** | Absorbs bandwidth/packet floods at the edge | Legitimate-looking queries that burn DB CPU |
| **CDN/public caching** | Serves public content without hitting origin | Personalized endpoints, write transactions, cross-tenant cache leaks |
| **WAF/request validation** | Blocks invalid input patterns or known anomalies | Business rules, per-user/tenant quotas |
| **Rate limiting** | Caps request velocity per meaningful identifier key | One actor using many IPs or vastly different per-request costs |
| **Concurrency/admission control** | Caps in-flight work holding resources | Unqueued/unscheduled backlog accumulation |
| **Cost-aware quota** | Weights request cost by query/job type | Unmodeled novel inputs or work amplification |

### Avoid Using Only IP as Identity

IP addresses change, are shared behind NAT, or come through proxies; attackers can also use multiple sources within the threat model. A blanket `100 req/min/IP` limit can **block many legitimate users** at the same organization while failing to stop an authenticated actor using multiple sessions.

Combine appropriate keys: **IP/ASN or edge signals**, **verified principal**, **tenant**, **distinct API key or workload identity**, **endpoint/action**, **cost weight**, and **identity state**. Never trust a self-asserted tenant ID header as the sole quota key; an attacker could switch to draining another tenant's key.

### A Good Rate Limiter Still Needs to Fail Safe

Suppose the limiter relies on Redis, and Redis becomes unavailable. Choosing `allow all` can flood the origin; choosing `deny all` can drop all legitimate demand. Define a **per-endpoint failure policy**: conservative local quotas, supplementary edge limits, shedding expensive paths, or temporarily holding sensitive actions—with explicit capacity and scope. Never silently **disable authorization** to "save" response rates.

## 9. Application-Layer DoS: The Real Cost of a Single Request

A small request does not mean cheap processing. Risks can hide in:

- `GET /search?q=...` triggering a poor query planner choice or full-table wildcard scan.
- `POST /exports` generating multi-million-row reports and writing large files.
- Uploading images/archives with excessive **uncompressed size** or nesting depth.
- GraphQL queries with deep relationship fan-out or N+1 resolvers.
- Signature/KMS verification endpoints called per request without admission control.
- `POST /login` running CPU-intensive password hashing open to abuse.
- Repeated webhooks/events spawning cascading jobs, callbacks, audits, and notifications.
- Valid payloads with huge item counts causing non-linear memory/CPU growth.

### Bounded Parsing and Cost-Aware Validation

A design should place bounds at appropriate checkpoints:

| Resource/input | Example bound | What must be tested |
| --- | --- | --- |
| Request body | Max bytes per endpoint | Do not buffer/parse the full body before enforcing size limits |
| JSON/XML/Protobuf | Depth, field count, array length, decoder timeout | No stack/memory exhaustion |
| File/archive | Compressed and uncompressed bytes, entry count, nesting | No zip bombs in test environments |
| Search/GraphQL | Query complexity, depth, rows/joins/cost budget | High-cost requests are rejected/bounded |
| Export | Concurrent jobs, rows, bytes, processing deadline | A tenant cannot spawn unbounded reports |
| Authentication | Rate/concurrency by source and account, anti-enumeration guards | Does not cause widespread unauthorized account lockouts |
| External calls | Fan-out, deadline, circuit breaker | Does not hold threads/sockets waiting indefinitely |

**Place limits before expensive operations.** An endpoint that checks `body.length` after decompressing and parsing the entire payload does not prevent memory exhaustion during that very step. When input exceeds bounds, return an appropriate error without **crashing the process or committing partial side effects**.

### Beware of Defenses That Harm Legitimate Users

Hard account lockout after a few failed logins can be abused by attackers to lock out victims' accounts. Consider adaptive throttling, step-up challenges, and multi-signal rate limits, alongside **account recovery paths that do not weaken authentication**. CAPTCHAs or automated challenges also produce false positives and accessibility issues; test legitimate users behind shared networks.

## 10. Admission Control, Backpressure, Load Shedding, and Work Prioritization

**Admission control** decides whether to accept new work based on capacity/scope. **Backpressure** signals upstream callers to slow down when downstream cannot keep up. **Load shedding** proactively rejects or defers lower-priority load to protect essential journeys. Together they prevent a single bottleneck from turning into a system-wide outage.

### Example Priority Policy

| Task | Priority in a crisis | Handling under overload |
| --- | --- | --- |
| Completing confirmed legitimate payment transactions | High, must preserve integrity | Reserve capacity/budget; keep `PENDING` state when provider is slow |
| Authentication and essential reads | High per product requirements | Rate/concurrency limits protect IdP; never return private data unverified |
| Viewing public catalog | Medium | CDN/public cache or reduced-detail responses |
| Bulk report exports | Lower than checkout | Quota-bounded queue, concurrent job limits, or `429/503` |
| Reindexing/search analytics | Deferrable | Pause and replay when the system recovers |
| Non-essential debug/telemetry | Must not starve main path | Bounded buffers/sampling by policy while preserving mandatory audit |

### Bounded Queues: Not Every Request Deserves Admission

If producers generate 1,000 jobs/sec while workers process only 100 jobs/sec, backlog grows by **900 jobs/sec**. After one hour, 3,240,000 jobs will accumulate without bounds/cancellation/shedding; real wait times will far exceed the SLO. Define **queue capacity, age budget, per-tenant quotas, deadlines, and full-queue rejection policies**.

### Example: Scoped Admission Policy (TypeScript Pseudocode)

```ts
type Admission = { kind: "ACCEPT" } |
  { kind: "REJECT"; status: 403 | 429 | 503; retryAfterSeconds?: number };

async function admitExport(
  ctx: VerifiedTenantContext,
  request: ExportRequest
): Promise<Admission> {
  // VerifiedTenantContext must be issued by an authentication/membership boundary.
  const decision = await policy.authorize({
    subject: ctx.principalId,
    tenant: ctx.tenantId,
    action: "report.export",
    resource: request.reportId
  });
  if (decision.kind !== "PERMIT") {
    return { kind: "REJECT", status: decision.kind === "DENY" ? 403 : 503 };
  }
  // checkAndReserve must enforce quota/capacity atomically,
  // not perform GET counter followed by INCR in two separate commands.
  const reserved = await capacity.checkAndReserve({
    tenantId: ctx.tenantId,
    action: "report.export",
    estimatedCost: request.estimatedCost,
    deadline: request.deadline
  });
  if (!reserved) return { kind: "REJECT", status: 429, retryAfterSeconds: 30 };
  return { kind: "ACCEPT" };
}
```

**This example illustrates a single step** and does not yet create the job or release the reservation on failure. Real implementations must wire **reservations, transactions/outbox, a job registry, expiry/cleanup, and idempotency**; exceptions from the PDP or capacity store must be handled without creating unauthorized jobs. The application must distinguish `401/403`, `429`, and `503` per contract while ensuring error responses never leak sensitive resources.

### Do Not Use an Unbounded Queue to Mask an Outage

Queues decouple producers and consumers, yet a full queue or one holding expired-deadline jobs lengthens recovery. Measure **oldest job age, throughput, per-tenant backlog, retry/dead-letter rates, and time-to-completion**. If a job is no longer valid, perform **controlled expiry/cancellation** instead of executing an outdated action late.

## 11. Timeouts, Deadlines, Bulkheads, and Circuit Breakers

A service can fail in a cascade due to **even one slow dependency** if requests hold connections, threads, or memory for too long. Design **end-to-end resource and time budgets across the request lifecycle**.

### A Timeout Is a Bound; a Deadline Is an End-to-End Contract

If a request has a 2-second total deadline, the API should not sequentially call identity for 2 seconds, database for 2 seconds, and payment for 2 seconds. Allocate time across steps, propagate the **remaining deadline** downstream, and stop pointless work upon expiry—noting that expiry does not mean every side effect was rolled back.

| Technique | What failure does it stop? | Security/correctness note |
| --- | --- | --- |
| **Request deadline** | Tasks dragging past service time bounds | Expiry does not prove a charge did not occur |
| **Connection/read timeout** | Resources held indefinitely | Too-low timeouts cause extra retries and false failures |
| **Circuit breaker** | Repeatedly calling a failing dependency, creating cascading failures | Opening a circuit never grants permission or returns stale private data |
| **Bulkhead** | One request group exhausting all threads/pools | Partition pools by criticality, tenant, or workload |
| **Concurrency limiter** | Too many in-flight tasks at a bottleneck | Requires atomic bounds and fairness |
| **Queue bound** | Work waiting forever when downstream is slow | Requires rejection, expiry, and retry policies |
| **Load shedding** | All requests failing together under overload | Prioritize by policy; avoid starving lower-privilege groups |

### A Circuit Breaker Does Not "Heal the Dependency"

In the `OPEN` state, a circuit breaker stops calling the dependency and typically fails fast or uses an **approved** fallback. In `HALF_OPEN`, it tests recovery with a small number of requests. However:

- If the **PDP is the dependency**, never `OPEN -> PERMIT` just to keep success responses flowing.
- If the **payment provider is slow**, keep transactions `PENDING` and reconcile once the provider recovers rather than sending uncontrolled new charges.
- If the **recommendation service fails**, hide the recommendations widget, since that feature protects neither permissions nor funds.
- If **Redis cache fails**, do not fall back to full-table DB queries with unbounded concurrency.

### Bulkheads by Risk Group

A single shared pool for `GET /catalog`, `POST /checkout`, and `POST /exports` is easily exhausted by export jobs. Bulkheads partition quotas, worker pools, DB connections, or queue partitions by **criticality and tenant**, preventing non-essential load from taking down critical paths. Still, overly granular partitioning wastes capacity and adds complexity; measure real load and failover behavior.

## 12. Retry Storms, Exponential Backoff, Jitter, and Request Amplification

Retries improve availability against **transient** errors, but can also cause a self-inflicted DoS. Suppose API A retries three times calling B; B retries three times calling C; when C fails, each request to A can generate far more calls to C than expected. When thousands of clients retry immediately in unison, the outage lasts longer.

### Safe Retry Rules

1. **Retry only transient errors and operations with an explicit retry policy**; validation or authorization Denies are not reasons for repeated retries.
2. Set a **retry budget** across the request/workflow rather than letting every hop retry independently without limit.
3. Use **exponential backoff with jitter**, an overall deadline, and a cap on attempts.
4. Respect backpressure signals such as `Retry-After` when trustworthy and appropriate.
5. Throttle **retries under high load**; specifically avoid synchronized retry bursts right as a cluster recovers.
6. Use an **idempotency key** and check authoritative state for operations with side effects.
7. When the outcome is uncertain, **query/reconcile before attempting a new action**; a network error does not prove downstream never processed it.

### Bounded Retry Pseudocode

```ts
type RetryDecision = "RETRY" | "STOP";

async function boundedRetry<T>(
  operation: () => Promise<T>,
  isTransient: (error: unknown) => boolean,
  deadlineMs: number,
  maxAttempts = 3
): Promise<T> {
  let lastError: unknown;
  for (let attempt = 0; attempt < maxAttempts; attempt++) {
    if (clock.nowMs() >= deadlineMs) break;
    try {
      // operation must receive deadline/cancellation in a real implementation.
      return await operation();
    } catch (error) {
      lastError = error;
      if (!isTransient(error)) throw error;
      const baseMs = Math.min(1000, 100 * (2 ** attempt));
      const jitterMs = random.uniform(0, baseMs);
      const remainingMs = Math.max(0, deadlineMs - clock.nowMs());
      if (attempt + 1 >= maxAttempts || remainingMs <= jitterMs) break;
      await clock.sleepMs(jitterMs);
    }
  }
  throw lastError ?? new Error("DEADLINE_EXPIRED");
}
```

This is **algorithm-explaining pseudocode**; `clock` and `random` are hypothetical abstractions. Production environments must propagate deadlines/cancellations cleanly down to network clients, telemetry, and libraries; jitter randomness is unrelated to cryptographic secret generation. **Never use this generic retry loop to resend a charge command lacking idempotency and outcome tracking**.

### Idempotency Protects Integrity and Availability Simultaneously

When a response times out, the client does not know whether downstream wrote to the DB or called the provider. If a retry creates a new payment, the service may double-charge, causing refunds, manual recovery, and further disruption. An idempotency contract must bind **actor/tenant, operation, resource, payload hash/amount/currency, key, expiry, and committed result**; reusing the same key with a different payload must be rejected by policy.

**End-to-end exactly-once usually cannot rely on the broker alone.** A consumer may receive duplicate messages; idempotency must be enforced at the **final point of side effect**, including external payment providers where supported. When a provider lacks support, the design needs reconciliation/deduplication and handling for uncertain outcomes.

## 13. Async Queues, DLQs, and Job Storms: Containing Load Propagation

Queues smooth traffic spikes, but do not create infinite processing capacity. A system suffers queue-based DoS when producers enqueue jobs faster than workers drain them, when failing messages retry indefinitely, or when single jobs consume excessive resources.

### Designing Queues Under a Security Contract

| Component | Required property | What breaks if omitted |
| --- | --- | --- |
| **Producer ACL** | Only authorized workloads can enqueue the given job type | A user/service can spam privileged jobs |
| **Trusted job registry** | Stores tenant, action, resource, state, grant, idempotency | A self-asserted message flag `approved=true` becomes authority |
| **Queue capacity** | Bounded messages/bytes/oldest age, per priority/tenant | Unbounded backlog; recovery takes days |
| **Consumer concurrency** | Bounded worker slots, DB pools, and external call rates | Each replica storms the DB/provider |
| **Retry/dead-letter** | Retry budget, delay, owned DLQ with TTL and replay controls | Poison messages jam workers forever or sensitive data gets copied |
| **Exactly-once business effect** | Deduplication/idempotent commit, reconciliation | Duplicate payments/emails/exports on redelivery |
| **Cancellation/expiry** | Expired jobs do not execute dangerous side effects | Orders or grants processed after validity ended |

### A Poison Message Is an Availability Incident

If a worker crashes deserializing an event and the broker immediately redelivers it, the system can restart in a loop and starve valid jobs behind it. Implement **bounded parsers, classified retries, DLQ/quarantine, and alerts**, avoiding manual admin intervention across the whole queue without evidence. DLQs containing sensitive data require strict ACLs and retention rather than open access to all operators.

### Separating Queues by Priority or Failure Domain

Consider separating `checkout-confirm` and `bulk-export` paths, as bulk jobs can flood concurrency. Dedicated queues or fair schedulers help, but having multiple queues alone is not safe: if all share **one DB pool, KMS quota, or vendor rate limit**, the shared bottleneck remains.

### Draining Backlog After an Incident

When the system recovers, **do not dump all old jobs simultaneously**. Use rate-limited draining, prioritize by deadline/business value, drop expired jobs, recheck authorization if required, and monitor dependency load. For irreversible actions, replays must undergo review and support halting if conflicting outcomes appear.

## 14. Multi-Tenant Availability: Stopping Noisy Neighbors and Shared Quota Exhaustion

In SaaS, one tenant can consume shared CPU, DB connections, cache, queues, storage operations, or downstream API quotas until other tenants cannot use essential functions. This can occur **even when every request from that tenant is authenticated**.

### Tenant-Aware Budgets

| Resource | Enforceable quota/fairness | What to verify |
| --- | --- | --- |
| API request cost | Token bucket or weighted cost per action | A tenant cannot bypass its cost budget by switching endpoints |
| DB connections/query slots | Bounded pools/workers, query deadlines | Exports cannot hold all DB connections |
| Search | Query cost, depth, CPU slots, top-k budget | Tenant A does not starve tenant B's queries |
| Async jobs | Per-tenant active/queued jobs, age | Tenant A's jobs do not occupy all workers |
| Object storage | Bytes/object count/egress per task | Large uploads do not cause disk/transaction exhaustion |
| KMS/STS/identity | Token issuance and decrypt call budget | One service does not exhaust identity quota for the entire product |
| Notifications | Per-tenant/provider send limits | A campaign does not block critical security emails |

### Fairness Is Not Equal Partitioning

Tenants do not necessarily receive identical quotas: contracts, tiers, SLOs, and workloads differ. Even so, **a high-entitlement workload must not implicitly hold the right to consume unbounded resources**. Combine **minimum reserved capacity** for priority groups, **shared spare capacity** when idle, and per-tenant ceilings.

### Permissions and Quotas Must Use the Same Trusted Scope

If the quota key is `request.body.tenantId`, a malicious actor can supply tenant B's ID to drain B's budget. Always derive tenant/principal from the **verified context** and enforce resource ownership. In multi-tenant workers, never keep `currentTenant` in a singleton or pooled connection across jobs; besides leaking data, mixed context can cause **incident recovery actions to target the wrong tenant**.

### Testing Noisy Neighbors

In an authorized test environment, generate concurrent load for tenant A on expensive actions while tenant B runs a critical user journey. Measure B's **success rate, p95/p99, queue age, and fairness** separately. Tests must include both **positive cases** (A can use its legitimate quota) and **negative cases** (A exceeding its quota does not push B past its defined error budget).

## 15. Availability of Authentication, Authorization, and KMS

Security services often sit on the critical path. If IdP, PDP, JWKS, STS, or KMS fails, an "uptime at any cost" mindset easily degrades into **fail-open**, causing a confidentiality/integrity incident worse than the original outage.

### Per-Function Policies When Security Dependencies Fail

| Function | Failing dependency | Safe design options | Forbidden choices |
| --- | --- | --- | --- |
| Serve static public documentation | IdP or PDP | Serve from public cache; no authn required per contract | Treat every request as admin |
| Read private orders | IdP cannot authenticate principal | Reject/suspend private access | Trust client-supplied `X-User-ID` |
| Read resource with existing session | PDP offline | Use only approved, still-valid, properly scoped grants/policies if the model permits | Use `lastPermit` indefinitely |
| Issue refund | PDP/PIP/grant source fails | Hold/reject; never move money while authority is unproven | Skip approval or use an admin fallback |
| Read encrypted data | KMS cannot decrypt | Pause dependent function, bounded retry; evaluate key-cache policy if appropriate | Write plaintext to a public bucket or switch to a broad-privilege key |
| Write mandatory audit | Audit store fails | Apply durability/buffering/hold policy for sensitive actions | Fake `audited=true` and drop evidence |
| Issue workload credentials | STS/issuer times out | Bounded retry; use still-valid credentials matching the right audience if permitted | Accept expired tokens or a shared root key |

### Offline Verification and Conditional Caching

An API can continue **verifying JWT signatures locally** using trusted cached public keys while the IdP is briefly unreachable—provided the token is unexpired, audience/issuer match, policy allows it, and immediate revocation rules are not violated. That is fundamentally different from **skipping verification**. If business rules require real-time revocation checks from an online source, long-lived offline caching may be unacceptable.

### KMS, Secret Managers, and Recovery Procedures

If backups are encrypted, yet decryption keys reside in a KMS within the lost or locked account/region, actual RTO can become infinite. Review **key availability, scope, regions, backup/restore, key permissions, rotation, and controlled break-glass procedures**. Never create unaudited global "spare" keys just to avoid outages.

### Availability and Fail Secure Are Not Opposite Slogans

**Fail secure** means that when essential security evidence is missing, the system **does not execute actions not proven valid**. **Graceful degradation** allows actions **independent of the failed dependency** to keep running by policy instead of halting everything. Decide **which actions remain safe when dependency X is down** before an incident happens.

## 16. Database Availability and Consistency Trade-Offs During Failover

The database is a critical dependency for most applications. Availability is not merely "the DB port still responds"; it also entails **reading accurate data, writing exactly once, knowing which node is authoritative, and never resurrecting unauthorized states**.

### Typical Risks

- **Connection exhaustion:** requests or workers hold connections too long, draining the pool; one tenant disrupts others.
- **Long-running queries/locks:** migrations or exports hold locks and stall transactional writes.
- **Replication lag:** read replicas lack recent permission revocations or newly recorded payments.
- **Failover races:** old primary and new primary both accept writes during split-brain.
- **Quorum loss:** consensus cannot be reached to continue writes; forcing writes risks breaking integrity.
- **Broken backup recovery:** schema restores cleanly, yet audit logs, secrets, sequences, or external provider reconciliation are missing.
- **Stale cache:** cached permissions, balances, or resource states disagree with the DB.

### Classifying Stale-Read Tolerance

| Data type | Can stale reads be accepted? | Rationale |
| --- | --- | --- |
| Public catalog, marketing content | Possibly, within approved bounds | Changes slowly; low permission impact |
| Non-realtime aggregate statistics | Possibly if labeled with `asOf` and source | Delayed metrics can be acceptable for certain purposes |
| Tenant membership, permission revocations | Depends on freshness contract; usually sensitive | Stale copies can grant already-revoked permissions |
| Balances, payment states, reservations | Must be evaluated against business consistency; usually requires checks near the write path | Wrong state can create duplicate transactions or overdrafts |
| Keys/owners/classifications of sensitive documents | Do not default to stale | Can leak data or bypass restricted status |

**A fast read replica serving an old role is not an availability win.** For operations where stale data breaks a security invariant, the system may need to **temporarily reject writes or require verification from a more consistent source**, even at the cost of reduced availability.

### Failover Requires Fencing and Clear Write Authority

In systems where network partitions can produce two leaders, implement **leader election/quorum/fencing tokens or equivalent mechanisms** so an old leader cannot keep writing after losing authority. You cannot simply swing DNS and assume the old writer is gone.

**Protecting off-DB side effects:** during a DB failover, a payment provider may have received a command while the local transaction failed to commit. Store **intent/idempotency keys**, use `UNKNOWN/PENDING_RECONCILIATION` states, and reconcile; never issue a second charge/refund merely because the local record is missing.

## 17. Caches and CDNs: Higher Availability Without Serving Wrong Data

Caches reduce DB/origin load and improve response times during peak traffic. Yet caches can become **information disclosure channels or sources of invalid state** when used as unchecked fallbacks.

### Caching by Data Classification

| Object | Can it be cached for availability? | Conditions |
| --- | --- | --- |
| Static public assets | Usually yes | Proper content/version/integrity; never mix private data |
| Public catalog | Possibly | TTL and invalidation matching business requirements |
| Private user profile | Very restricted | Cache key scoped by principal/tenant, authorization, and sink controls |
| Policy `Permit` decision | Only under freshness/expiry contract | Key includes required action/resource/context/policy version |
| Payment status | Per business rules, usually cautious | Avoid using stale state as proof of a new commit |
| Presigned URLs/bearer tokens | Do not put in shared caches by default | Capability leaks grant access to others |

### When a CDN or Cache Fails

- **Cache stampede:** many requests miss simultaneously or expire together, flooding the DB. Use single-flight, jittered TTLs, bounded origin fetches, and soft expiry where permitted.
- **Cache key collision:** tenant A and B both have `documentId=42`; caching by ID alone can serve B's document to A.
- **Stale-while-revalidate:** fits some public data, not by default payment decisions or permission revocations.
- **Miss fallback -> origin:** must enforce admission limits so origin is not crushed when cache empties.
- **CDN private responses:** misconfigured shared caching can leak content even when origin ABAC is correct.

**Rule:** caches must respect data **classification, principal, tenant, lifetime, resource version, and authz scope**. A well-designed cache improves availability while preserving confidentiality/integrity; a "serve whatever is left" cache can break all three.

## 18. Deployment, Configuration, and the Control Plane Are Part of Availability

More availability incidents stem from **bad deployments or shared config errors** than from raw resource exhaustion. In the threat model, privileges to modify CI/CD, DNS, load balancers, feature flags, autoscaling, IAM, or policies are **privileges affecting service availability**.

### Protecting the Deployment Path

1. **Separation of duties:** code/config changes for sensitive functions require proper review/approval.
2. **Least privilege:** deployment roles may modify only their target environment/resources; never implicitly delete backups, audits, or global IAM.
3. **Staged rollout:** canary/blue-green/rolling gated by SLOs and error budgets; do not push the same faulty change to every failure domain at once.
4. **Controlled rollback:** plan versioning and migrations; rollbacks must not resurrect overly permissive policies or corrupt newer schemas.
5. **Config safety:** schema validation, policy tests, guardrails on limits/feature flags; prevent operators from accidentally setting infinite quotas or disabling authz.
6. **Break-glass:** protected emergency accounts/procedures with bounded scope/time/audit, never permanent shared root secrets.
7. **SLO guardrails:** when canaries raise errors/latency/denials unexpectedly, halt or roll back per contract.
8. **Recovery rehearsal:** practice restoring certificates, DNS, secret managers/STS, and routes—not only application binaries.

### Example Anti-Pattern

```yaml
# Example misconfiguration: enabling broad fallback permissions to avoid downtime.
authorization:
  onPolicyTimeout: ALLOW_ALL
worker:
  maxConcurrentJobs: 0  # Semantics of 0 depend on software: may mean unlimited
featureFlags:
  bypassBusinessApproval: true
```

Do not copy this configuration. **Define and test sentinel values** such as `0`, `-1`, and `null` in limiters/workers; in some products they mean "unlimited." Config changes also require tests verifying they do not disable security controls.

### Autoscaling Is Not a Security Policy

HPA or autoscalers can add replicas when CPU rises, yet **cannot protect DB quotas, provider API limits, resource bills, or DoS that scales with replica count**. Enforce **scale ceilings, cost alarms, rate/admission limits, and backend connection caps**. For expensive actions, size concurrency to the **downstream bottleneck**, not simply the count of running Pods.

## 19. Backups, Restores, Ransomware, and Disaster Recovery

**Recoverability is part of availability**, especially when data is deleted, locked, corrupted, or the primary environment loses access. Having backup "files" does not prove the service can recover.

### Questions a Recovery Strategy Must Answer

| Question | Risk to prevent |
| --- | --- |
| What data and metadata do backups include? | Missing data, schemas, or audit logs needed to restore functionality |
| Who can create/modify/delete backups? | A compromised production role wipes out backups too |
| Are backups immutable/offline/cross-account where appropriate? | Ransomware destroys every copy in the same domain |
| Which keys encrypt backups and who can decrypt during a crisis? | Lost or revoked KMS/keys render backups useless |
| Where are restores performed, and under what IAM/network controls? | DR environment exposes production data or grants overly broad root access |
| Is the recovery point consistent? | DB/queue/payment provider mismatch causing duplicate side effects |
| How are RTO/RPO measured? | "We have a restore script" that has never succeeded end-to-end |
| How do you verify a backup is clean? | Restored snapshot contains malware, broken policies, or tampered data |

### DR Models by Criticality

- **Backup and restore:** lower steady-state operational cost, typically higher RTO; fits less urgent functions.
- **Warm standby:** standby environment holds partial services/replication; requires testing failover and scale-up.
- **Active-active or multi-region:** improves survival across certain outages, yet adds complexity around data consistency, quorum, cost, and common-mode risk.

No model is "best" for every system. For financial records, low RPO and preventing double writes can matter more than fast `200` responses during a network partition. For a public catalog, serving another region's cache can be far safer.

### Recovery Runbook with Security Steps

1. **Detect and isolate:** identify the incident source; if credential compromise is suspected, restrict actors able to sabotage recovery.
2. **Preserve evidence:** retain audits/logs with proper access controls and retention.
3. **Select recovery point:** verify integrity, freshness, and clean state.
4. **Restore into a controlled environment:** isolate test/DR environments; never expose private data publicly.
5. **Verify permissions and data:** IAM, tenant isolation, authz, encryption keys, schema, and payment/job states.
6. **Reconcile side effects:** external providers, queue redeliveries, and outbox before reopening writes.
7. **Shift traffic under control:** canary/synthetic checks, error monitoring, and rollback readiness.
8. **Post-incident review:** measure actual RTO/RPO, root cause, and architectural/runbook improvements.

### Test Restores, Not Just Backups

An isolated **restore drill** needs acceptance criteria: recovery duration, data quality, transaction total reconciliation, authn/authz, tenant boundaries, job states, decryption keys, and auditing. If restores cannot execute under a scenario where the selected cloud account or KMS region is lost, document the **residual risk** rather than claiming RTO/RPO is met.

## 20. Monitoring and Incident Response: Measuring Availability of Critical Paths

During a DoS or cascading failure, operations teams need to detect issues **quickly without alert floods**, pinpoint the bottleneck, and keep protecting critical functions.

### Signal Categories to Design

| Category | Useful signals | Common traps |
| --- | --- | --- |
| **User-facing SLI** | Success, p95/p99 latency, journey completion by action/tenant | Measuring only process health or system-wide averages |
| **Saturation** | CPU, memory, queue age, connection pools, thread slots, disk I/O | Tracking utilization without knowing where throughput stalls |
| **Traffic/abuse** | Request cost, rate-limit rejections, WAF decisions, per-tenant quotas | Blocking legitimate users silently without tracking false positives |
| **Dependency health** | IdP/PDP/KMS/DB/provider errors, timeouts, circuit states | Dependency returns 200 yet serves stale data or wrong roles |
| **Data correctness** | Duplicate payments, reconciliation backlog, replication lag | Response SLO is green while integrity is failing |
| **Recovery readiness** | Backup age, restore tests, key availability, failover drills | Backup jobs succeed yet restores fail |
| **Security guardrails** | Authz Deny/Indeterminate, IAM changes, disabled controls | Turning off policies to save uptime without alerting |

### Burn-Rate Alerts

Instead of alerting on every single timeout, track **error-budget burn rate** across short and long windows to catch significant SLO violations. Yet for security invariants such as **a cross-tenant file disclosure or duplicate payment**, fire **event-based alerts** even before error budget is exhausted. The two alert types serve distinct purposes.

### Incident Runbooks Should Separate "Safely Degradable" from "Forbidden"

- **Allowed:** reduce analytics refresh rate, disable recommendations, defer exports, curb fan-out, apply conservative quotas, serve public caches.
- **Never improvised:** disable identity validation, use shared admin keys when the issuer fails, drop tenant scoping, make private buckets public, enable token logging, permit non-idempotent payment retries.
- **Mandatory after recovery:** inspect queue backlogs, stale grants, tenant data, changed roles, duplicate side effects, and audit health—not just CPU dashboards.

**Blameless postmortems:** record the scenario, breached conditions, incident trade-offs, measured telemetry, broken architectural assumptions, and owned, testable remediation items. The aim is to reduce likelihood and blast radius next time.

## 21. Graceful Degradation: Keeping Essential Functions Without Breaking Security Contracts

When losing capacity or a dependency, a system need not flip strictly between "full operation" and "complete shutdown." **Graceful degradation** defines **deliberate service tiers** where safe capabilities continue while unprovable ones pause.

### Sample Incident Decision Table

| Condition | Allowed actions | Actions to defer/reject | Invariants to preserve |
| --- | --- | --- | --- |
| Recommendation service fails | Checkout/catalog stay up; hide suggestions | No need to halt payments | Never leak private data via fallback |
| Export workers overloaded | Enqueue exports within quota or return `429` | Reject jobs past limits | Never starve payment workers or queue unboundedly |
| Payment provider times out | Show `PENDING` state; reconcile later | Do not auto-recharge as a new transaction | No double charges; never falsely report `PAID` |
| PDP unavailable | Permission-independent public content keeps serving | Private actions lacking valid Permit/grant | Never fail-open |
| DB writer loses quorum | Approved read-only flows may continue | Do not write inconsistent financial state | No split-brain/invalid writes |
| Search index slow/stale | Show approved public content or pause search | Do not return private snippets from under-scoped indexes | Field/tenant-level authz |
| KMS cannot decrypt | Functions not needing plaintext can run | Never drop encryption or use uncontrolled admin keys | Data confidentiality/integrity |
| Log telemetry unavailable | Trim nonessential tracing/sampling by policy | Never drop mandatory audit evidence for critical actions | Defined audit guarantees |
| Primary region outage | Fail over proven-compatible functions | Do not allow new writers without fencing/quorum | Data correctness, RTO/RPO |

### Graceful Degradation Requires an Explicit Contract

For each mode, document **triggers, control authority, max duration, remaining functions, usable data, privilege bounds, and recovery criteria**. Never let a `degradedMode=true` feature flag silently disable checks "just temporarily."

### Stale Data Is Not Automatically an Acceptable Fallback

A public catalog may serve cached copies; **memberships, permission revocations, payment states, or document classifications** require dedicated freshness analysis. The same `stale-while-revalidate` technique is safe only for flows allowed by the business and security contract.

## 22. End-to-End Availability Threat-Modeling Workflow: From Architecture to Testing

Follow these steps before buying a DDoS mitigation appliance or deploying multi-region:

### Step 1 — Identify Critical User Journeys and Impact

List journeys that must endure: login, essential reads, payment confirmation, status checks, public reporting, emergency handling, and account recovery. Attach **SLOs, degradation tolerance, RTO/RPO, peak windows, and outage impact**.

### Step 2 — DFD and Dependency/Failure Graph

Map edge -> API -> authn/authz -> DB/cache/queue -> worker -> provider, plus **DNS, KMS, secret managers, CI/CD/control plane, logs, and backups**. Mark **what external actors control**, where high-privilege credentials live, and dependencies **shared** across features or tenants.

### Step 3 — Quantify Resource Units and Bounds

Measure or estimate from test data: **CPU-seconds per request, DB connections, queries, memory, storage writes, queue slots, KMS/STS calls, provider operations, and network egress**. For each action, set cost budgets and reasonable caps, checking worst-case inputs allowed by the contract.

### Step 4 — Select Attacker Capabilities and Fault Assumptions

Examples:

- Unauthenticated users can call public search across many URLs.
- Tenants with valid accounts can submit many export jobs.
- A compromised worker holds its own privileges to call the DB/report service.
- An AZ or external provider goes down for a period.
- A network partition causes replicas to observe divergent states.
- An operator deploys a faulty policy/config or credentials are revoked.

Do not enumerate infinite scenarios; pick **critical cut points** capable of breaking multiple journeys.

### Step 5 — Write Invariants and Degradation Policies

Attach AV-01–AV-12 to every flow. Specify **where requests/costs are capped, where Permit is mandatory, which actions allow stale reads, how retries/failovers work, and priority ordering**.

### Step 6 — Design Defense in Depth

Combine edge protection, parsing bounds, rate/cost-aware quotas, bulkheads, backpressure, data-plane least privilege, bounded retries, idempotency, isolation, and DR. If one layer is bypassed, another layer **contains the blast radius** rather than all layers duplicating the exact same check.

### Step 7 — Define Test Oracles and Fault Plans

Choose **measurable metrics**: legitimate success rate, p99/queue age for tenant B under load from A, error budget, DB pool saturation, no duplicate side effects, no fail-open, and restore meeting targets. Test **positive, negative, overload, dependency failure, and recovery** cases.

### Step 8 — Record ADR, Owners, and Review Triggers

Because every technique has trade-offs, the ADR must document rejected options, costs, consistency, security invariants, RTO/RPO, attacker model, and **uncovered scenarios**. Re-review whenever adding expensive endpoints, tenants, providers, or changing queues, IAM, token schemes, regions, or SLOs.

### STRIDE with an Availability Lens

| STRIDE | Review question |
| --- | --- |
| **Spoofing** | Can an actor spoof a tenant/principal to burn someone else's quota or lock out accounts? |
| **Tampering** | Can rate-limiter config, queue priorities, autoscaling, routing, or backups be altered? |
| **Repudiation** | Is there evidence of who caused a job flood, changed limits, or triggered failover? |
| **Information Disclosure** | Do fallbacks/caches/DR return cross-tenant data or log secrets on error? |
| **Denial of Service** | Which endpoints exhaust CPU, DB, KMS, queues, DNS, connection pools, or credential services? |
| **Elevation of Privilege** | During an outage, does anything skip authz, use a root fallback, or seize the control plane to knock out the service? |

### Illustrative Risk Register

| Risk | Assumption | Impacted journey | Primary control | Evidence |
| --- | --- | --- | --- | --- |
| Bulk exports crowd out checkout | Legitimate tenant spawns many reports | Payments | Per-tenant queue quota + bulkhead | Noisy-neighbor test |
| PDP outage enables bypass | Service uses `lastPermit` on error | All private actions | Fail secure + grant TTL | Fault test & no side effects |
| Retry storm crashes DB | Clients and workers retry across hops | Order create/approve | Deadlines/retry budget/jitter | Simulated dependency slowdown |
| Restore lacks KMS key | Region/account lost | Data recovery | Key/backup DR plan | Restore drill with decryption |
| Split-brain double charge | Unfenced failover | Payments | Quorum/fencing + idempotency | Partition/failover test |

## 23. Case Study: Payment SaaS Hit Simultaneously by DoS and Dependency Failures

### 23.1. System Context

A SaaS platform processes orders for tenants **Alpha**, **Beta**, and **Gamma**. Components include `OrderAPI`, `IdentityService`, `PolicyService`, `OrderDB`, `Redis`, `PaymentWorker`, a broker, `ExportWorker`, a payment provider, and `NotificationService`. Initially all share **one DB pool, one Redis cluster, one worker queue, and one IP-based rate limit**.

Simulated scenario in a test environment:

1. Tenant Alpha triggers a burst of bulk exports from the dashboard.
2. Some export jobs run complex queries that exhaust DB connections.
3. PaymentWorker blocks on the DB; requests time out and clients retry without jitter.
4. Backend retries independently of clients, amplifying load on the payment provider.
5. Redis slows down; the limiter flips to `allow all`, letting even more traffic reach origin.
6. PolicyService times out; an old helper reads `lastKnownPermit` from a cache with no TTL.
7. OrderAPI enqueues payment jobs before confirming the order DB transaction can commit.
8. Workers receive duplicate messages and charge an order twice.
9. The order cache is not tenant-scoped and returns another tenant's status during failover.
10. CI rolls out a config change simultaneously to all Pods, setting concurrency limits to unlimited.
11. The uptime dashboard only polls `/health`, so it continues reporting 100% healthy.
12. DB backups exist, yet a test restore reveals missing keys and sequences needed for reconciliation.

**Analysis:** the availability incident did not start with a network DDoS; it came from **legitimate load lacking isolation** combined with retry amplification, dependency failures, and insecure fallbacks. Cache/permission mistakes and duplicate charges turned the outage into an **integrity and confidentiality incident**.

### 23.2. Specified Objectives

| Objective | What must be proven |
| --- | --- |
| Beta/Gamma checkout remains served | When Alpha maxes out its quota, Beta/Gamma's p95/p99 and completion stay within approved scenario SLOs |
| Exports cannot consume unbounded resources | Concurrency caps, query budgets, per-tenant quotas, and bounded queues exist |
| No fail-open when Redis/PDP fails | Denies/holds follow security contract; never use unbounded Permits |
| No duplicate payments on retry | Provider/transaction idempotency and reconciliation for `UNKNOWN` outcomes |
| Cache protects tenant isolation | Keys and queries scoped by tenant/actor/resource; never serve cross-scope data |
| Deployments preserve guardrails | Config schemas/CI gates/canaries enforce valid concurrency bounds |
| Data recovers accurately | Restore drills validate KMS/keys and reconcile DB/jobs/providers |

### 23.3. Revised Architecture

```mermaid
flowchart TD
    CLIENT["Client / verified identity"] --> EDGE["Edge/WAF + network limits"]
    EDGE --> AP["API PEP + cost-aware admission"]
    AP --> QUOTA["Atomic per-tenant budget + global ceiling"]
    AP --> DB[("Scoped OrderDB / protected pool")]
    AP --> JOBS["Trusted job registry + outbox"]
    JOBS --> QHIGH["Payment queue: reserved capacity"]
    JOBS --> QLOW["Bulk export queue: bounded capacity"]
    QHIGH --> PW["Payment worker / idempotency"]
    QLOW --> EW["Export worker / query budget"]
    PW --> PROVIDER["Payment provider + reconciliation"]
    EW --> PRIVATE[("Private export storage")]
    AUTH["Identity/PDP: bounded and fail secure"] --> AP
    AUTH --> PW
    MON["SLI/SLO / security monitors"] -.-> AP
    MON -.-> PW
```

In this design, `export` and `payment` have **separate capacity budgets**, while still needing DB pool, KMS, and provider call budgets to protect shared dependencies. Every job is created solely via the **trusted registry**, queues carry only job IDs, workers verify scope/policy conditions, and real side effects use idempotency keys.

### 23.4. Failure-Path Analysis and Design Decisions

| Before | Proposed after | Security rationale |
| --- | --- | --- |
| Single shared queue for all work | Bounded priority queues/weighted scheduler | Prevents exports from starving payments |
| IP-only rate limit | Edge/IP combined with verified tenant/principal, cost-aware quotas | Prevents quota evasion and NAT false positives |
| Redis fails -> allow all | Conservative local/edge budgets or hold expensive actions | Prevents unbounded origin load |
| Every hop retries independently | End-to-end deadline + retry budget + jitter | Reduces retry amplification |
| Worker re-charges on timeout | Idempotency/reconciliation and `Unknown` states | Prevents double side effects |
| PDP timeout -> infinite last Permit | Deny/hold or appropriately expiring/scoped grants | Prevents fail-open |
| Cache keyed by order ID | Tenant/resource/version/policy-scoped cache | Prevents cross-tenant disclosure |
| Simultaneous cluster-wide config deploy | Validated policy + canary/gradual rollout | Reduces common-mode failure |
| Health endpoint 200 | Payment journey SLI, per-tenant metrics, and latency | Measures real availability |
| Untested backup restores | DR drills + key availability + reconciliation | Proves recoverability |

### 23.5. Risk-Based Rollout

1. **Fix the riskiest paths first:** remove `ALLOW_ALL` fallbacks, block unauthorized public exports, and put reviewed payment idempotency/reconciliation in place.
2. **Measure baseline:** legitimate success/latency, export cost, per-tenant backlog, DB pool usage, policy timeouts, and duplicate-effect counts.
3. **Partition budgets:** separate worker quotas/queues/DB pools by criticality and tenant while keeping global ceilings.
4. **Run failure injection:** slow Redis/PDP/payment providers, DB connection saturation, queue redelivery, and bad config rollouts in staging.
5. **Canary:** gradually shift monitored traffic, verifying legitimate users are not blocked by overly tight quotas.
6. **Verify DR:** restore DB/queue state, keys, audits, and reconcile against the provider.
7. **Review periodically:** traffic mix, SLAs, tenant tiers, new endpoints, resource budgets, and residual risks.

### 23.6. Limitations of the Approach

A finite-capacity system cannot guarantee withstanding **DDoS of arbitrary scale**. Multi-region or DDoS mitigation lowers risk yet still faces common dependencies, costs, and network/provider caps. The ADR must state **concrete load and attacker-capability assumptions**, residual outage potential, and coordination/recovery plans.

## 24. Security Requirements and Acceptance Criteria

| Code | Requirement | Enforcement point | Acceptance evidence |
| --- | --- | --- | --- |
| **AV-R01** | Define SLIs/SLOs for critical journeys and protected tenants/tiers | Monitoring, service ownership | Baselines and synthetic/real-user indicators |
| **AV-R02** | Bound unauthorized/expensive load by actor/tenant/action | Edge, API, quotas | Negative/load tests, quota correctness |
| **AV-R03** | Enforce input bytes/depth/time/cost bounds before expensive work | Parsers, search, exports | Fuzz/property tests and resource profiling |
| **AV-R04** | Prevent one workload/tenant from exhausting shared pools/queues | Bulkheads, schedulers, DB pools | Noisy-neighbor test |
| **AV-R05** | Ensure deadlines/timeouts/retries cannot amplify load past budget | HTTP clients, workers | Dependency slowdown & retry-count tests |
| **AV-R06** | Prevent duplicate side effects via idempotency/reconciliation | Domain transactions, payment provider | Redelivery/timeout/concurrency tests |
| **AV-R07** | IdP/PDP/KMS failures never create unauthorized access or writes | PEPs, grants, secret management | Fail-secure tests + real side-effect checks |
| **AV-R08** | Caches/fallbacks never serve out-of-scope or forbidden stale data | Cache, CDN, resource PEP | Tenant/cache/revocation tests |
| **AV-R09** | Datastore failovers preserve writer authority & invariants | DB leader/quorum/fencing, app | Partition/failover/reconciliation tests |
| **AV-R10** | Queues enforce capacity/age/retry/expiry policies | Broker/worker/job registry | Overload and poison-message tests |
| **AV-R11** | DR meets approved RTO/RPO objectives | Backups, KMS, failover, runbooks | Restore drills with verified data |
| **AV-R12** | Control plane cannot be pushed into fail-open configurations | CI/CD, IAM, feature flags, policies | Change review, static config tests |
| **AV-R13** | Public/low-risk paths degrade intentionally | Feature policies and caches | Controlled-degradation positive tests |
| **AV-R14** | Incidents are detected and handled with evidence | SLIs, alerts, audit, incident runbooks | Detection drills, burn-rate alerts |
| **AV-R15** | Recovery preserves business correctness | DB/outbox/provider reconciliation | Recovery-state and audit tests |
| **AV-R16** | Guarantees have owners, threat models, and re-review triggers | ADRs, risk registers, service catalog | Periodic reviews and test reports |

### Determining PASS/FAIL

**PASS** is not merely the API returning `429` under a flood: you must prove **rejected load creates no jobs/files/transactions**, other tenants keep being served within approved bounds, and fallback paths never bypass authorization. **PASS** for DR is not merely a restore command succeeding: data, permissions, keys, and journey execution must all work within the chosen RTO/RPO.

## 25. Security Availability Test Matrix

Run these tests **in an authorized, rate-capped environment isolated from production**. Use synthetic users/tenants and payment fixtures; never send attack traffic to out-of-scope networks, providers, or accounts. Expected outcomes derive from the product's **SLOs, threat model, and security contract**, not a one-size-fits-all threshold.

| ID | Scenario | What must be proven |
| --- | --- | --- |
| **AV-T01** | Legitimate user pays under normal load | Completes with valid permissions, data, and deadline/SLO |
| **AV-T02** | Public request burst within test model | Edge/admission bounds load; critical journey retains capacity |
| **AV-T03** | Edge limit bypassed; origin receives anomalous requests | API/resource limiters still contain blast radius |
| **AV-T04** | Many legitimate users behind one shared NAT/IP | Quotas/challenges do not falsely block all users |
| **AV-T05** | Authenticated user opens multiple sessions to bypass quota | Verified principal/tenant/action limits hold |
| **AV-T06** | Caller spoofs tenant B's `tenantId` to spend B's quota | B's quota is untouched; no privileges gained from self-asserted claims |
| **AV-T07** | Syntactically valid but high-cost search query | Query cost/deadline bounds CPU/DB |
| **AV-T08** | Large/deeply nested JSON payload in test environment | Size/depth guard triggers before expensive parser; no crash |
| **AV-T09** | Archive/file small compressed yet huge uncompressed | Bounded uncompressed bytes/CPU/time and quarantine |
| **AV-T10** | GraphQL request with deep relationships/fan-out | Query complexity/concurrency budget prevents N+1 exhaustion |
| **AV-T11** | High-volume failed logins targeting a valid account | Throttling does not turn into unrecoverable mass account lockout |
| **AV-T12** | Tenant A creates many export jobs | Per-tenant queue/worker quota; critical pool stays unstarved |
| **AV-T13** | Poison message crashes worker | Bounded retries, DLQ, other jobs keep processing |
| **AV-T14** | Queue redelivers the same message | Idempotent effect; no duplicate files/payments |
| **AV-T15** | Job deadline expires during backlog | Policy-based expiry/cancellation; no out-of-date execution |
| **AV-T16** | Heavy export load while checkout needs service | Bulkhead/priority protects checkout per scenario SLO |
| **AV-T17** | A query holds a DB connection too long | Query timeout/pool bounds prevent taking all connections |
| **AV-T18** | Heavy consumption of shared KMS/STS quota at test boundary | Per-workload rates/limits and graceful failure without fail-open |
| **AV-T19** | External payment provider slow or temporarily down | `PENDING/UNKNOWN`, bounded retries, no blind re-charges |
| **AV-T20** | Dependency C slows; A and B both retry | Retry budgets/deadlines prevent unbounded call amplification |
| **AV-T21** | HTTP timeout after provider committed charge | Idempotency reconciliation; no erroneous re-charge |
| **AV-T22** | Two workers process the same job | Transaction/provider idempotency preserves single business effect |
| **AV-T23** | Same idempotency key with altered amount/payload | Existing result is not reused for different inputs per policy |
| **AV-T24** | DB transaction records intent but enqueue fails | Outbox/recovery preserves state without losing or duplicating jobs |
| **AV-T25** | Circuit breaker opens for recommendation service | Checkout proceeds safely without relying on recommendations |
| **AV-T26** | Redis limiter times out / loses connection | Never falls back to `ALLOW_ALL` on expensive paths |
| **AV-T27** | IdP cannot authenticate new principals | Never accepts identity from headers/body or skips authn |
| **AV-T28** | IdP fails while independent public pages still serve | Permitted public functionality is not unnecessarily stopped |
| **AV-T29** | PDP returns `DENY/INDETERMINATE` under heavy load | No sensitive effects created; no fake Permit |
| **AV-T30** | User permissions revoked while PDP is offline | Stale Permit not accepted past freshness contract |
| **AV-T31** | KMS cannot decrypt for export | No plaintext fallback or admin key substitution |
| **AV-T32** | Workload token expires mid-retry | Valid refresh or hold; expired token never accepted |
| **AV-T33** | Cache holds objects with same ID for tenants A and B | No cross-tenant leak on hit/miss/stale |
| **AV-T34** | CDN receives private response with cookie/identity | Private data never cached/served to other users |
| **AV-T35** | Search index stale after revocation/label change | No snippet/count leakage past current policy |
| **AV-T36** | Read replica lacks new membership/approval | Sensitive action does not act on invariant-breaking stale data |
| **AV-T37** | Network partition makes two nodes believe they are writer | Quorum/fencing/write policy prevents split-brain |
| **AV-T38** | Failover occurs while payment response is unknown | No double charge; provider reconciliation completes |
| **AV-T39** | Disk or DB connection pool full | Bounded failure; no secret leak or state corruption |
| **AV-T40** | Single AZ/node failure within design model | Replicas/routes/queues continue serving committed functions |
| **AV-T41** | Simulated region loss and DR activation | Recovery path meets approved RTO/RPO |
| **AV-T42** | Backup restore with DR KMS/keys and IAM | Data readable, tenant isolation intact, audit preserved |
| **AV-T43** | Backup tampered with in drill environment | Integrity verification detects tampering; no blind restore |
| **AV-T44** | Production role attempts to delete protected backups | IAM/immutability/separation of duties blocks per threat model |
| **AV-T45** | Config changes `maxConcurrency` to dangerous sentinel value | Validation/CI guard blocks or alerts before rollout |
| **AV-T46** | New canary version introduces latency/authorization failures | Rollout halts/rolls back properly; policy never widens |
| **AV-T47** | Legacy route still has `skipAuthOnTimeout` fallback enabled | No bypass path exists during outage |
| **AV-T48** | Audit store fails during sensitive workflow | Behavior matches audit/durability contract; no fake logs |
| **AV-T49** | `/health` returns 200 while payment workflow fails | Journey SLI/synthetic tests detect real outage |
| **AV-T50** | Error budget burns rapidly | Burn-rate alerts fire at threshold; valid escalation |
| **AV-T51** | Rate limiter blocks legitimate users behind shared NAT | False-positive monitoring and authz-preserving recovery path |
| **AV-T52** | Worker backlog drains after outage | Rate/priority-controlled draining; no dependency storm |
| **AV-T53** | Quota-locked tenant must read own order status | Allows only verified action per degrade policy; no full data open |
| **AV-T54** | Tenant A exhausts its quota while tenant B transacts | B still meets scenario SLO/protected budget |
| **AV-T55** | Recommendation/analytics unavailable | Critical journey stays correct with no stale private leaks |
| **AV-T56** | Approval/grant/job expires before late execution | No policy-violating effect; terminal state audited |

### Mapping Tests to Invariants

| Invariant | Key test group | Where to observe |
| --- | --- | --- |
| AV-01 / AV-09 — user journeys and SLOs | T01, T04, T49–T51, T54–T55 | Synthetic/real-user SLIs, queue age, p95/p99 |
| AV-02 — bounded resources | T02–T03, T07–T12, T17–T18 | Edge, parsers, CPU/memory, DB, admission |
| AV-03 — tenant isolation | T05–T06, T12, T16, T33, T54 | Quota keys, tenants, pools, caches |
| AV-04 — retry/cost bounds | T13–T15, T19–T24, T52 | Retry counts, provider calls, outbox, jobs |
| AV-05 — fail secure | T26–T32, T47–T48, T56 | Authn/PDP/KMS/worker, side effects |
| AV-06 / AV-11 — consistency | T21–T24, T33–T38, T56 | DB, provider, storage, caches |
| AV-07 — containment | T12–T18, T26, T39–T40 | Per-tenant latency, pools, failure domains |
| AV-08 — recovery | T40–T44, T52 | DR evidence, RTO/RPO, audit |
| AV-10 — protected control plane | T44–T47 | CI/IAM/config/change history |
| AV-12 — safe degradation | T25–T32, T53–T55 | Remaining function SLIs and safety invariants |

**Note on representativeness:** sending 100 requests and seeing `429` does not prove resilience against real DDoS; it tests only a slice of admission logic. Never simulate Internet-wide disruption or out-of-scope floods. Volumetric network DDoS testing requires large-scale exercises coordinated with operations/providers; this document focuses on **controlled defensive tests**.

## 26. Examples of Availability Integration, Property, and Fault Tests

The examples below are **test pseudocode** using harness-provided `fixtures`, `testTraffic`, `testPolicy`, and `metrics`; they are neither ready-to-run libraries nor instructions for generating out-of-scope attack traffic. They use an **isolated staging environment, synthetic tenants and data, and approved max rates**.

### 26.1. Noisy-Neighbor Test: Tenant A Does Not Starve B

```ts
test("bulk export A does not steal capacity reserved for checkout B", async () => {
  const tenantA = await fixtures.tenantWithAllowedExportQuota("A");
  const tenantB = await fixtures.tenantWithCheckout("B");
  const baseline = await metrics.checkoutSli(tenantB);

  // Generate only small, bounded load configured by the test environment.
  const load = await testTraffic.startBoundedExports({
    tenant: tenantA,
    maxConcurrent: fixtures.approvedConcurrency(),
    maxDurationSeconds: fixtures.approvedDurationSeconds()
  });
  try {
    const observed = await metrics.measureCheckoutJourney(tenantB);
    expect(observed.securityViolations).toBe(0);
    expect(observed.successRate).toBeGreaterThanOrEqual(
      fixtures.acceptedSuccessSlo("checkout", tenantB)
    );
    expect(observed.p99Ms).toBeLessThanOrEqual(
      fixtures.acceptedLatencyBoundMs("checkout", tenantB)
    );
    expect(await jobs.tenantQueuedCount(tenantA.id)).toBeLessThanOrEqual(
      fixtures.queueLimit(tenantA)
    );
  } finally {
    await load.stop();
  }
});
```

Real testing needs sufficient sample sizes and statistical comparison against baseline rather than claiming p99 passes from a handful of requests. The test measures **tenant B's capacity**, not just how many times A received rate limits.

### 26.2. PDP Outage Triggers No Unauthorized Transactions

```ts
test("PDP Indeterminate creates no payment jobs", async () => {
  const user = await fixtures.verifiedUser("tenant-A");
  const order = await fixtures.pendingOrder(user.tenantId);
  const before = {
    jobs: await jobs.countByOrder(order.id),
    payments: await providerTest.countCharges(order.id)
  };
  testPolicy.stubDecision("INDETERMINATE");

  const result = await orderApi.confirmPayment(user, order.id);

  expect(result.kind).not.toBe("PAYMENT_CONFIRMED");
  expect(await jobs.countByOrder(order.id)).toBe(before.jobs);
  expect(await providerTest.countCharges(order.id)).toBe(before.payments);
});
```

A mocked PDP test does not verify that **secondary paths or DB permissions** are locked down; at least one end-to-end test must inject an outage at a real boundary in the test environment.

### 26.3. Redelivery + Timeout Causes No Duplicate Charge

```ts
test("unknown payment outcome and duplicate job do not charge twice", async () => {
  const job = await fixtures.approvedPaymentJob({
    tenantId: "A",
    idempotencyKey: "test-order-731-payment"
  });
  providerTest.simulateResponseLostAfterCommitOnce(job.id);
  const before = await providerTest.countCharges(job.paymentIntentId);

  await paymentWorker.process(job.id);
  await paymentWorker.process(job.id);
  await paymentReconciliation.runFor(job.id);

  expect(await providerTest.countCharges(job.paymentIntentId)).toBe(before + 1);
  expect(await jobRegistry.finalState(job.id)).toBe("COMPLETED");
});
```

Tests must model **provider-committed outcomes** and **reconciliation**, not merely count broker messages. In real systems, providers may use different idempotency models; verify against actual provider documentation and retention bounds.

### 26.4. Rate Limiter Failure Never Becomes Unlimited

```ts
test("quota store disconnect does not enable unlimited exports", async () => {
  const user = await fixtures.verifiedUser("tenant-A");
  quotaStore.stubUnavailable();
  const beforeJobs = await jobs.countByTenant(user.tenantId);

  const results = await testClient.submitBoundedRequests({
    user,
    endpoint: "/exports",
    maxRequests: 8 // Small threshold allowed in harness.
  });

  expect(results.some(x => x.kind === "RATE_LIMITED" ||
                           x.kind === "UNAVAILABLE")).toBe(true);
  expect(await jobs.countByTenant(user.tenantId))
    .toBeLessThanOrEqual(beforeJobs + fixtures.safeFallbackLimit());
});
```

**Note:** if `safeFallbackLimit` is 0, no new jobs are allowed; if policy grants a small local cap, the test verifies that bound. **Do not assume every request must be Denied** on Redis failure, yet never allow a failure to make quotas unlimited.

### 26.5. Cross-Tenant Cache Still Discloses Nothing During Origin Failure

```ts
test("cache miss/failover never returns another tenant's order", async () => {
  const a = await fixtures.userInTenant("A");
  const b = await fixtures.userInTenant("B");
  const orderA = await fixtures.order({ tenantId: "A", id: "same-id" });
  await fixtures.order({ tenantId: "B", id: "same-id" });
  await scopedCache.primeFor(b.tenantId, "same-id");
  originTest.stubTimeoutFor(a.tenantId);

  const response = await orderApi.read(a, orderA.id);

  expect(JSON.stringify(response)).not.toContain("PRIVATE_B");
  expect(await audit.crossTenantDisclosureCount()).toBe(0);
});
```

Place a `PRIVATE_B` marker in fixture B and assert **all objects, fields, and scopes**, rather than relying solely on a string check that could pass if encrypted or omitted by serialization. Check CDN and storage download paths as well if the system uses them.

### 26.6. Property-Based: No Privileged Side Effects When Admission Rejects

> For any export request rejected for missing permissions or exceeded budget, before and after the call **no new public files, emails, or ready-to-run jobs** are created by that request.

```ts
property("rejected export does not create privileged effects", {
  tenant: generators.tenantId(),
  cost: generators.nonNegativeCost(),
  resource: generators.resourceId()
}, async input => {
  const ctx = await fixtures.verifiedContext(input.tenant);
  const before = await effects.snapshot(ctx.tenantId, input.resource);
  const decision = await exportService.requestWithTestBudget(ctx, input);
  if (decision.kind !== "ACCEPTED") {
    const after = await effects.snapshot(ctx.tenantId, input.resource);
    assert(after.publicFileCount === before.publicFileCount);
    assert(after.sentEmailCount === before.sentEmailCount);
    assert(after.readyJobCount === before.readyJobCount);
  }
});
```

Such tests need an **accurate oracle of permitted effects in the Reject state**. For example, writing a Deny audit record or incrementing a rate-limit counter may be an **allowed** side effect; do not assert "nothing changed at all" if that contradicts security logging.

### 26.7. Model-Based State Test for Payment Failover

State diagram:

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> AUTHORIZED: valid Permit
    AUTHORIZED --> PENDING_PROVIDER: idempotent intent
    PENDING_PROVIDER --> COMPLETED: provider confirmed
    PENDING_PROVIDER --> UNKNOWN: timeout after send
    UNKNOWN --> COMPLETED: reconciliation confirms
    UNKNOWN --> FAILED: reconciliation proves no charge
    AUTHORIZED --> CANCELLED: permission/expiry check
    COMPLETED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
```

Generate sequences like `authorize -> providerTimeout -> retry -> workerRedelivery -> failover -> reconcile`, compare against an **independent reference model**, and count actual charges. Never transition `UNKNOWN -> FAILED` simply on timeout; require proof the provider did not charge or run proper reconciliation.

## 27. Safe-Bounded Chaos Engineering and Fault Injection

**Chaos engineering** states a steady-state hypothesis and injects controlled faults to verify invariants hold. Its goal is verifying resilience, **not maximizing outage severity**.

### Exercise Procedure

1. **Form hypothesis:** "If a payment worker stops, duplicate charges remain 0 and backlog recovers within limits."
2. **Choose blast radius:** staging environment, synthetic tenants, isolated worker pools/quotas, and mocked or authorized dependencies.
3. **Define abort conditions:** stop immediately if queue age, error budget, cost, other tenants, or external calls exceed safety thresholds.
4. **Measure steady state:** synthetic journeys, throughput, latency, queue age, policy Denies, DB connections, reconciliation.
5. **Inject small, incremental faults:** dependency timeouts, kill one replica, drop cache, broker redelivery, simulated network partition, sandbox backup restore.
6. **Observe all of CIA:** are requests served, is data properly scoped, and are side effects free of duplication or bypass?
7. **Recover:** drain queues at a bounded rate; verify audits and that no leaked resources remain held.
8. **Record ADR/action items:** test scope, results, untested conditions, and remediation owners.

### System-Wide Fault Injection Matrix

| Simulated fault | Expected availability outcome | Security invariant to uphold |
| --- | --- | --- |
| One app replica dies | Traffic shifts to replicas with remaining capacity | Authn/tenant context preserved |
| Redis cache/limiter slow | No query stampede or allow-all | Quotas/fallbacks remain bounded |
| DB writer temporarily lost | Errors/holds; strategy-driven failover | No dual primaries, no double effects |
| PDP timeout | Critical private writes held/rejected | Never auto-grant Permit |
| KMS error | Decrypt-dependent paths pause safely | No plaintext/admin key fallback |
| Broker redelivery | Workers execute workflow accurately | Idempotency and grant/state checks |
| Payment provider response lost | Job stays Unknown; reconciliation runs | No blind re-charges |
| Bulk export saturates pool | Queues/limits protect checkout | Per-tenant fairness |
| One AZ unavailable | Traffic routes per failover plan | Standby-AZ policy/DB/secrets accurate |
| Backup restore to DR | Restores within approved targets | Integrity, tenant scope, audit, keys |

### What Not to Do in Exercises

Never run floods, break networks, destroy keys, delete backups, or disrupt providers **outside authorized scope**. Never treat **production** as the default testbed; any special production game day requires strict containment and separate operational approval. Never use real financial data or PII when synthetic fixtures prove the same invariant.

### Post-Test Engineering Conclusions

A passing chaos test proves only **the measured scenarios and conditions**—not immunity to arbitrary DDoS, simultaneous failures, or every attacker. Record **load envelope, duration, injected faults, SLOs, resource budgets, config versions, and datasets** for repeatability and comparison.

## 28. Architecture Decision Record: Protecting Checkout Under Overload

> **Decision Title:** Tenant-aware load limits, critical transaction-path isolation, and safe recovery during dependency failures.
>
> **Context:** A payment SaaS serves three tenants sharing an API, DB, queue, Redis, and payment provider. Bulk exports and search generate heavy traffic; clients retry freely; policy timeouts fall back to `lastPermit`; a Redis outage turned the limiter into `allow all`. Payments occasionally retried as two distinct charge requests.
>
> **Objective:** Improve legitimate checkout availability within the defined threat model, prevent one tenant from impacting others past budget, avoid sacrificing confidentiality/integrity during degradation, and establish RTO/RPO for critical data backed by test evidence.
>
> **Option A — Only autoscale API and enlarge DB:** minimal code change, helps normal peak hours, yet fails to bound abusive load, KMS/provider quotas, or retry storms; costs scale directly with attack volume.
>
> **Option B — Edge WAF/CDN/IP-based rate limit:** provides baseline network/public API protection, yet misses expensive authenticated requests and suffers NAT false positives; does not handle queues/DB/KMS or backend retries.
>
> **Option C — Layered resilience:** Edge DDoS controls + principal/tenant/action cost-aware admission, bounded parsers, bulkheads, per-tenant worker/queue budgets, end-to-end deadlines, bounded retries, idempotency/reconciliation, fail-secure PDP/IdP, scoped caches, journey SLIs, and DR drills.
>
> **Illustrative Decision:** choose C, retaining B controls as a supplementary layer. Protect checkout against bulk exports using defined capacity ceilings. Public read-only and recommendation features degrade by policy; payment transactions and private reads enforce proper identity/authz/consistency.
>
> **Security Invariants:** AV-01–AV-12; `DENY/INDETERMINATE` never produces sensitive side effects; no public files when storage fails; no double charges; no cross-tenant cache leaks; operator roles cannot unilaterally disable guardrails.
>
> **Pre-release Evidence:** execute scoped AV-T01–AV-T56 tests, authorized load tests, IdP/PDP/KMS/Redis/DB fault injection, real rate limits and quotas, retry/redelivery/failover tests against provider mocks, p95/p99 SLIs, and restore drills verifying data and permissions.
>
> **Trade-offs:** adds quota/scheduler configuration and workload policy complexity; lower-priority tasks may see `429/503`; requires false-positive handling, observability tooling, DLQ/backlog operations, and regular testing. Does not promise absorption of unbounded DDoS.
>
> **Residual Risks:** upstream volumetric floods exceeding mitigation capacity, compromised cloud account/control plane, common-mode policy rollouts, prolonged vendor outages, split-brain or undetected reconciliation bugs, shared-NAT false positives, business peaks exceeding capacity plans.
>
> **Re-review Triggers:** changes to SLO/RTO/RPO; new tenants/tiers or traffic shifts; new expensive endpoints or query patterns; new deployment regions; changes to providers/issuers/KMS/queues; incidents or test results outside defined bounds.

**Lesson from the ADR:** availability cannot be evaluated completely apart from security. A system that scales smoothly yet skips authz on PDP error or issues duplicate charges **fails secure design objectives**.

## 29. Practical Exercise: Taking a Multi-Tenant SaaS Safely Through Peak Traffic

### Scenario

The `TicketFlow` platform sells event tickets for tenants A, B, and C. Components: `PublicCatalog`, `LoginAPI`, `ReservationAPI`, `InventoryDB`, `CheckoutAPI`, `PaymentProvider`, `EmailWorker`, `AnalyticsWorker`, `Redis`, and `PolicyService`. Observed conditions:

1. When ticket sales open, traffic surges from both legitimate buyers and automated bots.
2. `GET /events` uses a CDN, while `GET /seats?eventId=...` hits the DB with heavy queries.
3. Login uses CPU-heavy password hashing, limited only by IP.
4. Users can hold many concurrent seat reservations with no TTL or quota.
5. One tenant submits large report exports into the same queue used by checkout.
6. Clients time out after charges and retry using **a different idempotency key**.
7. Redis failures set `allowAll=true` on both limiter and cache.
8. When `PolicyService` times out, the API checks `if (decision !== DENY) permit`.
9. EmailWorker retries infinitely when the mail provider fails, growing queue age continuously.
10. DB failover uses a lagging replica capable of showing stale seat states.
11. An admin enables the `skipAuthDuringOutage` feature flag to cut error rates.
12. Backups sit in the same account as the production database; restores have never been tested.
13. Dashboards track only average CPU, `/health`, and HTTP 200s.
14. Two tenants share an unscoped Redis/cache key `reservation:{id}`.

### Task A — Define Critical Journeys

Tabulate at least **four journeys**: viewing public events, logging in, holding seats, paying and receiving tickets. For each journey, record:

- Eligibility conditions for a request to count as **legitimate**.
- Internal SLI/SLO, time budget, and failure impact.
- Dependencies and failure domains capable of cascading.
- CIA invariants that must hold even when degraded.

Explain why `/health=200` does not prove buyers actually receive valid tickets.

### Task B — Threat Model and Resource Budgets

Draw a DFD marking edge, Redis, DB, IdP/PDP, queue, worker, provider, KMS, control plane, and backups. Identify at least **eight paths to loss of availability**, including authenticated mass seat-holding, login lockout abuse, heavy queries, retry storms, and cross-tenant quota drain.

Propose a budget table for `/seats`, `/reserve`, `/checkout`, and bulk reports covering **bytes, query cost, concurrency, deadlines, tenant quotas, and worker slots**, plus limit-exceeded behavior. You need not invent hard numbers without load data; instead describe measurement methods and selection criteria.

### Task C — Design Degradation Policies

Define **at least three levels**: normal, local overload, and loss of critical dependencies. For each level:

1. Which functions continue (public catalog, verified statuses)?
2. Which functions are throttled/deferred (analytics, exports, bulk notifications)?
3. Which functions **must not run without authority/consistency** (reservations, payments, ownership/permission changes)?
4. How are `PENDING/UNKNOWN` states recorded and reconciled with providers?
5. If Redis or PDP fails, how do you avoid `ALLOW_ALL`?

### Task D — Prevent Duplicate Effects and Capacity Exhaustion

Draw the `AVAILABLE -> HELD -> CONFIRMED/EXPIRED` state machine for seats adding version/lease/expiry; define transactions and concurrency controls. For payments, design an idempotency key binding **order, actor/tenant, amount/currency** and a reconciliation workflow when the provider charged but the response was lost.

Compare **dedicated queues**, **weighted fair scheduling**, and **shared queues with per-tenant limits**; explain how a shared DB/pool remains an SPOF even with separate queues.

### Task E — Write a Test Plan

Author at least **15 negative/fault tests and five positive tests** mapped to AV-T01–AV-T56, covering:

- Two tenants behind one IP/NAT with distinct quotas.
- Tenant A consuming heavy quota while B still completes checkout within bounds.
- Retry/idempotency on lost charge responses and broker redeliveries.
- Redis/PDP/identity outages producing no unauthorized permissions or side effects.
- Overly expensive seat queries bounded before exhausting the DB.
- Queue backlogs/poison messages, email retries, and expiration.
- Cross-tenant seat/role cache leaks, stale replicas, and failover.
- Canary rollout of bad config preventing `skipAuthDuringOutage`.
- Backup restore with keys and data/seat/ticket reconciliation.

For each test, specify **preconditions, permitted load scope, oracle, SLI/correctness result, side effects, and abort threshold**. Do not propose sending thousands of requests to production.

### Task F — ADR and DR Runbook

Compare at least **three options**: scale-only, edge-only, and layered resilience; choose based on RTO/RPO/SLO and the threat model. Write a **recovery runbook** with steps to revoke abused permissions, verify writer authority, restore data, reconcile payments/tickets, and shift traffic using synthetic checks.

### Self-Assessment Hints

A strong solution **does not try to return success for every request at all costs**. It protects essential user journeys through **admission control, trusted-identity quotas, fairness, query/concurrency caps, age- and deadline-bounded queues, budgeted retries, idempotency, and tested restores**. Actions requiring authorization or consistent state must never pass through fail-open branches, while public catalogs and secondary features degrade cleanly.

Pay special attention to **inventory and payment correctness** during slow DB replicas or network partitions: selling the same seat twice destroys buyer trust even if the API returns `200` very fast.

## 30. Review Checklist for Availability as a Security Concern

1. **Are protected functions defined?** Which user journeys are critical, who may use them, and what are their deadlines?
2. **Are SLIs/SLOs per-function/per-tenant?** Not just process uptime or health endpoints?
3. **Are RTO/RPO grounded in business impact?** Are they measured in real restore/failover drills?
4. **Does the threat model cover DoS and dependency failures?** Which requests, users, tenants, or workers can an attacker control?
5. **Do DFD and dependency/failure graphs exist?** Including IdP/PDP/KMS/DNS/DB/broker/provider/control plane?
6. **Are shared failure domains identified?** Can a shared DB/Redis/IAM/CA/queue/CI config knock out every replica?
7. **Are inputs bounded before expensive work?** Bytes, nesting, parser CPU, decompression, query cost, GraphQL depth?
8. **Are legitimate and abusive traffic distinguished?** Shared NAT, false positives, and user recovery paths?
9. **Are rates/quotas backed by trusted identities?** Never trusting self-asserted `tenantId` as the budget key?
10. **Do global and per-tenant budgets exist?** Can a single tenant consume all worker/DB/KMS quotas?
11. **Are concurrency and queue capacity bounded?** Does overload reject/defer predictably instead of queuing infinitely?
12. **Do backpressure and admission run before side effects?** Can a rejected request still leave behind a job/file/payment?
13. **Do retry budgets/deadlines span hops?** With exponential backoff + jitter to avoid retry storms?
14. **Is idempotency enforced at the final point of effect?** Duplicate messages, lost responses, and provider Unknown outcomes reconciled?
15. **Are poison messages prevented from stalling the queue?** DLQ/TTL/replay/owner rules and sensitive-data protections?
16. **Are critical and bulk workloads separated?** Bulkheads/quotas/priorities validated against legitimate SLOs?
17. **Are caches and CDNs properly scoped?** Can private data or permissions be served cross-tenant or past expiry?
18. **Do IdP/PDP/STS failures fail secure?** No self-asserted user IDs, infinite last Permits, or root key fallbacks?
19. **Do KMS/secret-manager outages have sound policies?** Never outputting plaintext or dropping encryption to preserve uptime?
20. **Have circuit breakers/fallbacks passed security review?** Which public data is allowed vs. private data that must hold?
21. **Does database failover enforce a consistency strategy?** Quorum, fencing, writer authority, replication lag?
22. **Are stale authorization/resource states controlled?** Role revocations, amounts, inventory, classifications?
23. **Does autoscaling have ceilings and backend budgets?** Can adding Pods DoS the DB or providers?
24. **Do deployments/configs have guardrails?** CI reviews, policy/versioning, canaries, rollbacks that never re-enable bad permissions?
25. **Does the control plane enforce least privilege/SoD?** Can one account disable limiters and delete backups and audits?
26. **Are backups outside the primary failure domain and integrity-protected?** Immutable/offline/cross-account where appropriate?
27. **Are decryption keys and DR identities available?** Can restored backups actually be used if the primary region/account is lost?
28. **Have restores been tested with realistic synthetic data and permissions?** RTO/RPO, audit, tenant isolation, provider reconciliation?
29. **Do alerts cover burn rates and security invariant violations?** Does a single duplicate charge or tenant leak fire a dedicated alert?
30. **Do runbooks specify safe degradation?** Which functions continue, defer, or block, and how recovery proceeds?
31. **Are secondary paths covered by no-bypass tests?** Workers, legacy routes, GraphQL, CLI, storage, failover modes?
32. **Are load tests kept within authorized bounds?** Baselines, abort thresholds, blast radius, and cleanup defined?
33. **Is noisy-neighbor testing performed with A loading while B runs critical tasks?** Measuring B, not just counting A's `429`s?
34. **Are dependency faults, retries, and concurrency tested?** PDP/Redis/DB/provider/KMS/queue/zone failures?
35. **Does the ADR document CIA trade-offs and residual risks?** Never promising infinite DDoS absorption, zero downtime, or zero data loss unproven?
36. **Are re-review triggers and owners assigned?** Whenever SLOs, tenant loads, endpoints, providers, regions, IAM, or sensitive data change?

## Takeaways

**Availability is a security concern** because systems must keep **legitimate users able to perform functions on time**, even under anomalous load, resource abuse, dependency failures, or incident recovery. Any design that makes responses faster by **skipping authorization, leaking cached data, issuing duplicate charges, or breaking consistency during failover** fails secure design. Start from **critical user journeys, threat models, and SLI/SLO/RTO/RPO**, then build **resource bounds, rate/cost-aware quotas, tenant isolation, bulkheads, backpressure, bounded retries, idempotency, fail-secure degradation, recovery, and monitoring**. Validate using **bounded negative/load/fault/recovery tests**, observing both side effects and user experience; record assumptions, shared bottlenecks, CIA trade-offs, and residual risks in an ADR **before deployment**.
