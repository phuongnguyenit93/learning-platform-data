# Timeouts and Deadlines

A SaaS platform receives a report-export request. The API calls the authorization service, reads the database, runs an aggregation query, and enqueues a job. When a dependency slows abnormally, requests hold connections, workers, and database pool slots longer than planned. Clients see the app hang and auto-retry; each retry creates another job. After one minute, unrelated tenants slow down because the shared pool is exhausted. To stop the bleeding, an engineer disables the policy-service timeout and skips permission checks whenever that service stops responding. **An availability issue has just turned into an authorization and integrity failure.**

Another scenario: a payment provider receives a refund command and commits it, yet the HTTP response arrives too late and the client times out. If the worker assumes "timeout means refund failed" and retries with a new operation ID, the customer gets refunded twice.

**Timeouts and deadlines** are foundational controls for bounding how long an operation may wait or occupy resources. Secure design distinguishes **overall time allowed for the entire unit of work** from **wait bounds on individual stages**; propagates budgets across services, avoids retry amplification, knows how to abort work, and preserves permissions and data integrity even when external outcomes remain uncertain.

The **"Timeouts and Deadlines"** lesson belongs to the **Availability design** chapter of the **Secure Design Principles** module. Its aim is applying **least privilege, secure defaults, defense in depth, fail secure, trust boundaries, and attack-surface reduction** to availability protection—not merely "picking a number" in an HTTP client config.

**Learning outcomes:** distinguish connect/read/idle/transaction/lease timeouts from deadlines; compute, propagate, and allocate end-to-end budgets; design cancellation and idempotent retries; handle unknown external outcomes; protect tenants from long-held resources; and build SLOs, test matrices, and ADRs for real systems.

## 1. Definitions: Where Do Timeouts and Deadlines Differ?

- **Timeout:** a time limit on a single action or stage, typically expressed as a duration: "do not wait longer than 300 ms to connect" or "a single attempt must not exceed 2 seconds."
- **Deadline:** the point in time by which an operation must finish or stop waiting under its contract: "this request has 800 ms left to return a meaningful response." Depending on protocol, it may be expressed as an **absolute timestamp** or **remaining duration**.
- **Time budget:** remaining time before the deadline after subtracting elapsed time and reserved margins.
- **Cancellation:** a signal asking work to stop when no longer needed or permitted. Cancellation **does not guarantee** side effects were reversed.
- **Lease:** time-bounded ownership/work rights over a resource, typically needing renewal or fencing; lease expiry differs from a request timeout.
- **TTL (Time to Live):** validity lifespan of data, tokens, jobs, or cache entries; TTL does not by itself terminate an actively running CPU task.

### 1.1. An Example Involving Multiple Clocks and Bounds

~~~text
Request to Report API:
  Overall deadline:     2,000 ms
  Authentication:       150 ms max budget
  Authorization PDP:    200 ms local cap
  Database acquisition: 100 ms pool-acquire timeout
  Database statement:   600 ms statement timeout
  Formatter:            300 ms local CPU limit
  Response reserve:     100 ms for serialization/network

If early steps already consumed 1,600 ms, the final step
must not take the full 300 ms local cap—it must use
the actual remaining budget.

Numbers are illustrative only, not universal defaults.
~~~

### 1.2. Timeout Does Not Mean "The Task Failed Completely"

When the caller stops waiting, the server or provider may still be running: a transaction might have committed, an object might have been written, or a message might have been published. Separate:

1. **Caller stopped waiting:** the caller gave up waiting for a response.
2. **Operation cancelled:** the callee confirmed a cancellation mechanism.
3. **Operation failed without side effect:** proof exists that the operation never executed.
4. **Operation outcome unknown:** result is unconfirmed and requires lookup/reconciliation.
5. **Operation completed:** evidence confirms the side effect/commit happened.

Conflating these states causes double charges, duplicate jobs, and data corruption.

## 2. Why Is This a Security Architecture Decision?

Availability is a security objective alongside confidentiality and integrity. A slow dependency turns **waiting time** into a resource attackers can lock up.

### 2.1. How Unbounded Waits Cause Harm

- **Connection exhaustion:** clients hold connections open, draining pools so legitimate requests wait.
- **Thread/worker starvation:** I/O-waiting tasks tie up workers needed by other requests.
- **Memory pressure:** buffers, bodies, promises, contexts, and objects stay pinned until tasks finish.
- **Cascading failure:** service A waits on B, B waits on C; latency spreads system-wide.
- **Retry amplification:** timeouts trigger retries, piling load onto an already struggling dependency.
- **Cross-tenant interference:** one tenant's slow queries or exports degrade peer tenants' SLOs.
- **Inconsistent state:** flawed cancellations/retries leave duplicate or partial side effects.
- **Policy bypass temptation:** teams skip authentication/authorization when policy services slow down.
- **Unbounded queues:** producers enqueue faster than consumers drain, aging jobs past usefulness.
- **Resource lock contention:** transactions hold locks too long or wait endlessly for locks.

### 2.2. A Security-Meaningful Timing Invariant

Example:

> No analytics request may hold a shared-pool DB connection past its granted budget; requests past their deadline must not open new downstream calls; all sensitive side effects still require valid authorization and idempotency even after timeouts.

This must be **specified, enforced, and measured**, not left as an assumption about an SDK.

## 3. Threat Model for Timeouts and Deadlines

Designers must address both operational faults and deliberate abuse.

| Actor or incident | Capability | Affected assets |
|---|---|---|
| **Slow or connection-holding client** | Trickles headers/bodies, keeps sockets open. | Connections, memory, HTTP/parser workers. |
| **Abusive authenticated user** | Runs overly heavy queries/reports, triggers many jobs. | Shared DB, worker CPU, tenant SLO. |
| **Slow dependency** | IdP, PDP, KMS, database, DNS, or provider sees latency spikes. | End-to-end latency, queues, backlogs. |
| **Auto-retrying client** | Retries after timeout without idempotency key. | Duplicate state mutations, provider calls. |
| **Queue redelivery** | Message redelivered after lease/ack deadline. | Duplicate processing and resource consumption. |
| **Compromised worker** | Deliberately holds locks, drags out queries, or withholds acks. | Capacity, cross-tenant data if over-privileged. |
| **Network partition** | Request reaches destination yet response is lost. | Unknown outcomes and reconciliation debt. |
| **Clock issues** | Clock jumps, skew, server restarts. | Deadline propagation, expiry/lease validity. |
| **Operator/config error** | Infinite timeouts, fail-open fallbacks, unbounded retries. | Availability, integrity, auditability. |
| **Control-plane compromise** | Alters policies/quotas or disables timeouts. | Cluster-wide multi-tenant blast radius. |

### 3.1. State Assumptions Explicitly

Not every service faces malicious external clients directly. Still, a legitimate gateway, broker producer, or plugin can be compromised. **Internal networks and valid workload identities do not automatically make requests cheap, fast, or safe.**

### 3.2. Distinguishing Safety Goals from Performance Goals

- **Latency SLO:** most valid requests complete within the committed timeframe.
- **Safety invariant:** never grant unauthorized permissions or side effects to preserve latency.
- **Capacity limit:** prevent one actor from exceeding quota or monopolizing shared resources.
- **Recovery guarantee:** when dependencies recover, backlogs and retries remain controlled without storms.

A system returning `403` for everything satisfies several safety invariants yet **fails availability**. Always test legitimate paths too.

## 4. Common Timeout Types

| Type | What it bounds | When used | What it does NOT guarantee |
|---|---|---|---|
| **DNS resolution** | Time spent resolving target hostname. | Stops DNS stalls from hanging the whole call. | Does not cover TCP/TLS if configured separately. |
| **Connect timeout** | Establishing transport connection. | Unreachable dependency. | Does not bound post-connect request handling. |
| **TLS handshake timeout** | TLS authentication and negotiation. | Connections stalled mid-handshake. | Does not replace certificate/peer validation. |
| **Pool acquisition timeout** | Waiting for an available pooled connection. | Saturated shared DB/HTTP pool. | Does not abort a query once acquired. |
| **Response header / first byte** | Waiting for initial response headers. | Unresponsive or stalled backend. | Does not bound total body streaming duration. |
| **Read inactivity timeout** | Gap with no new incoming bytes. | Hung transport stream. | A peer sending 1 byte periodically keeps it alive. |
| **Write inactivity timeout** | Inability to push outbound bytes. | Slow receiver, network backpressure. | Does not bound end-to-end operation time. |
| **Total/request timeout** | Full lifecycle of one request/attempt. | API latency budget. | Downstream side effects can persist after abort. |
| **Deadline** | End-to-end completion cutoff. | Coordinating across multiple hops and retries. | Not enforced if downstream ignores it. |
| **DB statement timeout** | SQL statement execution time inside DB. | Prevents runaway queries. | Can differ from transaction/lock/pool timeouts. |
| **Lock wait timeout** | Waiting on a data lock. | Contended rows/tables. | Does not enforce invariants under flawed retries. |
| **Transaction timeout** | DB/runtime transaction lifespan. | Curbs long locks and resource retention. | Does not roll back external side effects. |
| **Queue visibility/ack deadline** | Consumer exclusive ownership window before redelivery. | Worker crash recovery. | Does not prove at-most-once execution. |
| **Job execution timeout** | Runtime per job/attempt. | Worker pools, export/ML tasks. | Does not guarantee cleanup succeeded. |
| **Idle/keep-alive timeout** | How long idle connections stay open. | Resource/capacity hygiene. | Does not replace request deadlines. |
| **Health-check timeout** | Max wait for a probe response. | Load balancers, orchestration. | Does not validate full business flows. |

### 4.1. Common Flaw: Timeouts Without a "Total Deadline"

A library may offer connect and read-inactivity timeouts while lacking a **total body-transfer cap**. A peer trickling 1 byte just under the read timeout can hold a socket open indefinitely, causing slow-read/slow-response resource exhaustion.

On endpoints exposed to that threat model, combine **overall deadlines, byte limits, minimum throughput rules, or stream-duration policies**; never mistake read inactivity for a total request timeout.

### 4.2. Default Values Must Be Verified

SDKs, HTTP clients, and DB drivers have wildly varying defaults—including "infinite." Never assume load-balancer configs protect DB clients or workers. Inventory every runtime, version, and actual call path; set **explicit secure defaults** wherever needed.

## 5. End-to-End Deadlines and Time Accumulation

Suppose a client expects a result within 2 seconds. If API A calls B, B calls C, and each configures a 2-second timeout, total latency easily exceeds 2 seconds—especially when A retries B.

~~~mermaid
flowchart LR
    U["Client deadline 2,000 ms"]
    G["Gateway 100 ms"]
    A["API A 150 ms"]
    B["Service B 700 ms"]
    C["Database 450 ms"]
    R["Serialize/response 200 ms"]
    U --> G --> A --> B --> C --> R
~~~

These numbers are **hypothetical examples**, not measurements from a specific system. If only 1,000 ms remain upon entering B, B must not start a call to C with a 1,500 ms worst-case budget simply because local config permits it.

### 5.1. Mental Model Formula

Let:

- \(D\): end-to-end deadline accepted by the server.
- \(t\): current time on a **clock suitable for measuring intervals** inside the process.
- \(R = \max(0, D-t)\): remaining duration.
- \(H\): reserve kept for response serialization, cleanup, or mandatory final steps.
- \(L\): policy-defined local duration cap for that operation.

When the deadline sits on a reliable in-process timescale, the budget for the next step can be chosen as:

\[
B_{\mathrm{step}} = \max(0,\min(L, R-H)).
\]

If \(R \le H\), **refuse to launch the next step** rather than burning resources on work guaranteed not to finish in time. Reserve size and step slicing are product decisions, not fixed magic constants.

### 5.2. Request Deadlines Differ from Business Deadlines

An HTTP `202 Accepted` request may finish in 1 second while an export job carries a 15-minute deadline and a 24-hour output TTL. Do not tie the async job's lifespan to the HTTP response deadline unless the business contract specifies it.

### 5.3. No Hop Is "Free"

Every hop adds network overhead, serialization, scheduling, DNS/TLS, cache lookups, and queueing delay. Keep margin for return paths and cleanup when allocating budgets. Deadline propagation helps only if downstream services **actually honor it**.

## 6. Choosing Timeouts from Data and SLOs

Setting a flat 30-second timeout on every service is an anti-pattern. Right values depend on latency distributions, criticality, retry policies, peak load, and user journeys.

### 6.1. Parameter-Selection Process

1. Define the endpoint or job's **SLO/UX contract**.
2. Measure per-stage latency under **realistic load**, inspecting p95/p99 and tail behavior—not averages alone.
3. Inspect variance across tenants, query shapes, network regions, and peak hours.
4. Set an acceptable **false-timeout rate** for legitimate requests.
5. Choose local caps and overall deadlines with headroom for cold starts, GC pauses, TLS handshakes, and retries.
6. Set max retries, backoff, retry budgets, and overload behavior.
7. Test at p99 load, under fault injection, network partitions, and partial failures.
8. Monitor timeout-terminated requests per stage and tune under change control.

### 6.2. Beware Naive Percentile Addition

You cannot mechanically add per-hop p99s to compute end-to-end p99: distributions are correlated and calls may run concurrently. Conversely, sizing from p50 triggers frequent false timeouts on valid requests. Use full-trace data and load tests for calibration.

### 6.3. Too-Short Timeouts Also Hurt Availability

If a provider normally takes 700 ms and the client sets 100 ms, valid requests abort and retry endlessly, creating self-inflicted overload. Timeouts must be **short enough to stop hung resource hoarding** yet **generous enough not to break normal traffic**. Never pass `0` as a timeout without checking whether the library interprets `0` as "immediate," "infinite," or a special flag.

## 7. Clocks: Monotonic Durations vs. Wall-Clock Timestamps

A deadline can travel as an absolute timestamp or a remaining duration. The two differ sharply in reliability and cross-host portability.

### 7.1. Within One Process: Prefer Monotonic Elapsed Time

To measure elapsed duration, use **monotonic clock/timing APIs** rather than relying purely on wall-clock `Date.now()`. Wall clocks jump backward or forward due to NTP sync or admin edits, distorting interval checks.

~~~typescript
// Node.js: monotonic elapsed time within the same process.
function remainingMs(startedAtNs: bigint, budgetMs: number): number {
  const elapsedMs = Number(process.hrtime.bigint() - startedAtNs) / 1e6;
  return Math.max(0, budgetMs - elapsedMs);
}

const startNs = process.hrtime.bigint();
const budgetMs = 1800;
// Before each step, compute remainingMs(startNs, budgetMs)
// instead of re-granting the full 1800 ms per step.
~~~

In-process monotonic readings **must never be sent to another machine as a global timestamp**. Across hops, pass remaining duration or a standardized deadline timestamp with clock-skew guards.

### 7.2. Propagating Deadlines Over the Network

Protocols like gRPC include first-class deadlines and automatically translate remaining timeout across downstream calls. In custom internal HTTP designs, you can propagate **remaining budget** or a normalized deadline timestamp, provided you:

- Verify the trusted issuer/source of the metadata.
- Never allow clients to request unbounded budgets.
- Clamp to server maximums and operation policies.
- Subtract elapsed time and transport overhead appropriately at each hop.
- Account for clock skew when using absolute timestamps.
- Never treat a deadline as authorization or business truth.
- Never let an untrusted timeout header keep DB/pool slots open forever.

### 7.3. Deadline Timestamps and Clock Skew

If host A sends an absolute UTC deadline to host B, clock skew can trick B into thinking the deadline already passed or still has ample slack. Use clock synchronization, skew tolerances, and local caps—or transmit **remaining duration** and measure locally on B's monotonic clock to reduce wall-clock coupling. If a source claims an overly long duration, **the server must enforce its policy ceiling**.

### 7.4. TTLs and Business Schedules Still Need Wall-Clock Time

Token expiration, scheduled reports, and invoice due dates rely on wall-clock date/time. Never replace business timestamps with monotonic process clocks; the two clock types solve different problems.

## 8. Multi-Layer Timeout Architecture: Which Limits Actually Hold?

A request can pass through browsers, CDNs, WAFs, gateways, APIs, service meshes, databases, caches, queues, and providers. Placing timeouts only at the frontend leaves the backend burning resources long after the browser gave up.

~~~mermaid
flowchart LR
    U["Browser / mobile"]
    E["Edge / load balancer"]
    G["Gateway / PEP"]
    A["API"]
    P["Policy service"]
    B[("Database pool")]
    X["External provider"]
    U -->|"Caller deadline"| E
    E -->|"Ingress limits"| G
    G -->|"Remaining budget"| A
    A -->|"Policy call cap"| P
    A -->|"Statement/pool cap"| B
    A -->|"Provider attempt cap"| X
~~~

### 8.1. Where to Enforce Limits

| Layer | Limits to evaluate | Rationale |
|---|---|---|
| Browser/app client | Request deadline, UI cancellation. | Avoids hanging forever; reports accurate state. |
| CDN/WAF/ingress | Header/body read, connection/idle, size caps. | Dampens slow clients and connection exhaustion. |
| Gateway | Overall request cap, authn/authz timeouts, queueing budget. | Stops unauthorized traffic from occupying downstream. |
| App service | Per-operation deadline, downstream attempts, CPU/memory quotas. | Avoids starting work lacking budget. |
| HTTP/gRPC client | Connect/TLS/response/total caps and abort signals. | Prevents unbounded I/O waits. |
| Database | Pool acquire, statement, lock, transaction limits. | Prevents long-held locks/connections. |
| Broker | Visibility/ack/lease, retention, redelivery, max age. | Enables crash recovery without retry storms. |
| Worker | Job deadline, heartbeat/lease, resource caps. | Keeps workers from wedging indefinitely. |
| Provider integration | Attempt caps, unknown-outcome policy, idempotency. | Prevents wrongly retrying external side effects. |
| Observability/audit | Bounded buffer/flush timeouts. | Stops telemetry from deadlocking business work. |

### 8.2. Gateway Timeouts Do Not Replace Backend Timeouts

A gateway can sever the client socket at its deadline while the backend keeps running an expensive query unless cancellation is propagated and enforced. Pair ingress `504` handling with **deadline propagation and backend resource caps**.

### 8.3. Stopping Clients from Holding Request Bodies Open

Uploads/APIs need body size limits, header/receive timeouts, and idle/total upload policies; allow long streaming uploads only for valid use cases backed by quotas. **Minimum throughput checks** must reflect the threat model without unfairly dropping supported slow-network users.

## 9. API Contracts When Deadlines Near Expiry

Before building, specify clearly:

1. Does the request have an **overall deadline**, or does the job only carry an ETA?
2. May callers request a tighter deadline? Are they blocked from exceeding the server max?
3. When remaining budget is insufficient, does the API reject immediately or return `202` for async handling?
4. What side effects exist, and can the operation report an uncertain outcome?
5. Which timeout failures are retryable vs. non-retryable?
6. Can an expired deadline spawn fresh retry attempts?
7. Does the caller supply an idempotency key / operation ID?
8. What actor, resource, and outcome details must be audited on failure?
9. What data-minimization rules govern error payloads?

### 9.1. HTTP Status Codes Do Not Replace Domain Meaning

HTTP `408`, `429`, `503`, `504`, or transport errors carry distinct semantics; frameworks and gateways emit them differently across failure points. **Never infer from a single status code that no side effect occurred**. For critical commands, return or accept an operation reference so clients can query authoritative state.

### 9.2. Switching Truly Long Tasks to Async

Holding an HTTP connection open for multi-minute exports rarely fits well. After **validating, authorizing, and durably persisting the job/outbox**, return `202` and let clients poll an authorized `jobId`. Workers need their own deadlines, TTLs, leases, and quotas rather than inheriting a 2-second HTTP request deadline.

## 10. Service-to-Service Deadline Propagation

A request entering service A has 750 ms left. A must call service B over gRPC or HTTP, where B's local cap is 1,500 ms. A should pass **at most remaining budget minus margin**. B applies its own local maximum; every hop draws down the already-elapsed budget.

### 10.1. Safety Conditions

- Trust deadline metadata only over authenticated internal paths or normalized at ingress.
- Clamp to route, tenant, and operation policy maximums.
- Never extend/reset deadlines at downstream hops.
- Never start work unable to finish meaningfully within remaining budget unless handing off asynchronously per contract.
- Propagate cancellation signals downstream wherever supported.
- Keep access tokens/identities separate; a deadline is not a credential.
- Preserve trace correlation while never logging raw bearer tokens.

### 10.2. gRPC and Deadlines

gRPC treats deadlines natively and returns `DEADLINE_EXCEEDED` on expiry. Client/server libraries automatically translate remaining duration across hops, avoiding absolute clock drift. Still, **not every language/framework automatically propagates gRPC context deadlines to every downstream call**, so verify configuration and test explicitly.

Neither gRPC cancellation nor `DEADLINE_EXCEEDED` proves server-side state rolled back. Callees must poll cancellation where appropriate and guard transactions/state.

### 10.3. Custom Headers

If using custom headers such as `X-Request-Budget-Ms`, treat them as an **application contract**, not self-authenticating security metadata. Gateways must strip/normalize untrusted headers and enforce caps; services must handle invalid, oversized, negative, `NaN`, or overflowing values. Never let budget headers bypass authorization, quotas, or body validation.

## 11. Illustrative Code: End-to-End Budget in TypeScript

This example tracks a single request budget via a monotonic clock and computes per-step timeouts without resetting limits per hop:

~~~typescript
type RequestBudget = Readonly<{
  startedNs: bigint;
  budgetMs: number;
}>;

function newBudget(requestedMs: unknown, serverMaxMs: number): RequestBudget {
  const parsed = Number(requestedMs);
  const accepted = Number.isFinite(parsed) && parsed > 0
    ? Math.min(parsed, serverMaxMs)
    : serverMaxMs;
  return {
    startedNs: process.hrtime.bigint(),
    budgetMs: accepted
  };
}

function timeRemainingMs(budget: RequestBudget): number {
  const elapsed = Number(process.hrtime.bigint() - budget.startedNs) / 1e6;
  return Math.max(0, budget.budgetMs - elapsed);
}

function stepBudgetMs(
  budget: RequestBudget,
  localMaxMs: number,
  responseReserveMs: number
): number {
  const remaining = timeRemainingMs(budget) - responseReserveMs;
  return Math.max(0, Math.min(localMaxMs, remaining));
}

async function fetchPolicyDecision(
  budget: RequestBudget,
  verifiedPrincipal: VerifiedPrincipal,
  resource: TrustedResource
): Promise<Decision> {
  const ms = stepBudgetMs(budget, 200, 100);
  if (ms < 1) return { effect: "INDETERMINATE" };

  // Policy client must support AbortSignal and enforce real timeouts.
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), ms);
  try {
    return await policyClient.evaluate({
      principal: verifiedPrincipal,
      resource,
      signal: controller.signal
    });
  } finally {
    clearTimeout(timer);
  }
}
~~~

**This is architectural pseudocode**, not a copy-paste library. Use runtime-appropriate timing/cancellation APIs, bound timer integers safely, reject `NaN`/`Infinity`/negative numbers, chain parent abort signals, handle policy-client failures, and clean up. If policy returns `INDETERMINATE` or times out, **never convert it into `ALLOW`**.

### 11.1. Key Principles Illustrated

- **One budget per request**, never resetting per hop.
- **Local caps** never exceed remaining budget.
- **Response reserve** is subtracted before launching steps.
- **Cancellation signals** propagate downstream where supported.
- **`INDETERMINATE` results** trigger fail-secure enforcement.
- **Never assume abort rolls back** databases or payment providers.

### 11.2. Never Let Clients Grant Themselves Infinite Deadlines

Callers may send a 10-hour budget or out-of-range numbers. The server must enforce **serverMaxMs** plus step policies. Authorization to export does not grant authority to pin HTTP connections, DB locks, and CPU for hours.

## 12. Cancellation: Stopping Work Does Not Equal Undoing Side Effects

When a caller disconnects, a deadline expires, or policy cancels a job, layers receive **cancellation requests**. Actual effect depends on the component:

- Unsent HTTP calls can abort prior to transmission.
- DB queries may support cancellation, yet require handling races between cancel and commit.
- Workers can stop CPU loops by checking cooperative cancellation signals.
- Object uploads may have written partial parts needing cleanup or commit guards.
- Payment providers may have executed charges even though the HTTP client aborted.
- Queue jobs may already be published; caller abort does not un-publish events.

### 12.1. Cooperative Cancellation

~~~typescript
async function buildReport(
  job: ApprovedReportJob,
  signal: AbortSignal
): Promise<ReportResult> {
  for (const page of await reportPlan.pages(job)) {
    if (signal.aborted) throw new Error("JOB_CANCELLED");
    // scopedRead must honor signal or enforce its own bounds.
    const rows = await scopedRead.fetchPage(page, { signal });
    await reportStore.appendPending(job, rows);
  }
  if (signal.aborted) throw new Error("JOB_CANCELLED");
  return reportStore.finalizeWithVersionGuard(job);
}
~~~

Pseudocode: pair with **staged output, atomic finalize/commit, and cleanup**. Checking `signal.aborted` before finalizing does not close the race if cancellation arrives right after the check; commit rights must be enforced via a **state/version guard** at write time.

### 12.2. Cancellation Signals Can Arrive Late or Get Lost

Never rely on signals as the sole guard. Job registries/state machines must persist `CANCELLED/EXPIRED`, with workers rechecking at decision gates. For irreversible actions, cancellation means **halting subsequent steps + reconciliation**, not erasing evidence.

### 12.3. Auditing and Remediation

On cancellation, record actor, reason, timestamp, job/operation ID, final state, and committed side effects. Never report "Cancelled successfully" if the system merely stopped waiting while the provider might still execute.

## 13. Timeouts and Retries: Avoiding Incident Amplification

A timeout can prompt the caller to retry; an intermediate service also retries; the dependency's SDK retries too. If each layer retries 3 times, total attempts at the leaf multiply across layers, triggering **retry amplification**.

### 13.1. Retry Only When Appropriate

Distinguish:

- **Idempotent reads** may retry on transient errors within policy and budget.
- **Contractually idempotent writes** require stable operation IDs so retries create no duplicate logical effects.
- **Non-idempotent writes** must never retry blindly when outcome is uncertain.
- **Authentication/authorization errors** are not transport faults to retry automatically.
- **Rate-limited/overloaded responses** require honoring hints and retry budgets rather than pounding the target.
- **Expired overall deadlines** must not be refreshed endlessly via new retry cycles.

### 13.2. Backoff and Jitter

When many clients retry together after the same timeout, they create synchronized load spikes. Exponential backoff with **jitter**, attempt caps, and retry budgets dampens these waves. Remember that backoff burns end-to-end time too: **never retry if remaining budget is insufficient**.

### 13.3. Retry Budgets and Max Attempts

A retry budget bounds total attempts, cumulative retry duration, or retry ratio relative to primary requests. Control retries at a designated layer to avoid multi-tier piling. Never run infinite exponential backoff on business jobs lacking TTLs; they can loop forever and act on revoked permissions.

### 13.4. Hedged Requests Carry Separate Risks

Sending parallel requests to multiple replicas to trim tail latency works only when **operations are safe to execute redundantly** and results merge cleanly; for payments or side-effecting writes, hedging causes duplicate execution. Even for reads, hedging multiplies load and must fit within quotas.

## 14. Database Timeouts: Pools, Locks, and Transactions

A request with an 800 ms total deadline can burn the entire budget just waiting in **pool acquisition**. Once connected, slow statements or long lock-holding transactions stall peer traffic.

### 14.1. Never Rely on Statement Timeout Alone

- **Acquire timeout:** max wait for a pooled connection.
- **Statement timeout:** execution cap per SQL statement.
- **Lock wait timeout:** max wait on contended locks.
- **Transaction timeout / idle-in-transaction:** total transaction resource hold time.
- **Client overall deadline:** end-to-end limit covering acquire and serialization.
- **Server-side cancellation:** verify how the DB driver behaves when the client aborts.

### 14.2. Transaction Timeouts and Integrity

If a transaction times out, determine **whether it committed**. A client losing connection right after `COMMIT` faces the exact same ambiguity as a provider timeout. Never retry an insert/transfer under a new ID on unknown state; check operation IDs, unique constraints, or authoritative state first.

### 14.3. Never Hold Locks Across Long Network Calls

~~~text
AVOID:
  BEGIN TRANSACTION
  Lock payment row
  Call external provider (may block for seconds)
  Write outcome
  COMMIT

CONSIDER INSTEAD:
  Transaction 1: verify + reserve budget + outbox; COMMIT
  Worker: call provider with stable idempotency key
  Transaction 2: settle/fail/unknown with state guard
  Reconciler: verify unknown outcome before release/compensation
~~~

Splitting transactions along boundaries does not mean abandoning integrity; protect **reservations, expirations, and unknown outcomes** with an explicit state machine.

### 14.4. Tenant Isolation

One tenant's heavy queries can tie up shared pools. Pair statement timeouts with quotas, concurrency limits, query-cost caps, separate pools, or workload isolation per SLO. **Valid authentication never entitles a tenant to monopolize shared capacity.**

## 15. Queue Deadlines, Visibility Timeouts, and Job TTLs

Async workflows require distinct timers:

| Parameter | Meaning | Failure if misconfigured |
|---|---|---|
| **Enqueue time** | Timestamp recorded by a trusted source. | Queue age cannot be tracked. |
| **Job expiry/deadline** | Cutoff past which a job may not start or must transition state per policy. | Stale jobs execute after permissions or data changed. |
| **Visibility timeout / ack deadline** | Exclusive delivery window granted to a consumer per broker semantics. | Redelivery occurs while the first worker is still running. |
| **Execution attempt cap** | Time limit per worker execution attempt. | Hung worker holds slot forever. |
| **Lease/heartbeat** | Time-bounded ownership requiring renewal. | Two workers simultaneously assume ownership. |
| **Retention** | How long broker/DLQ retains events. | Cannot retry/reconcile or retains PII past policy. |
| **Retry backoff / max attempts** | Pacing for failing messages. | Retry storms / infinite poison jobs. |
| **Result TTL** | How long output files/links remain downloadable. | Links outlive need and expand exposure. |

### 15.1. Visibility Timeouts Do Not Prevent Double Execution

If worker A runs 5 minutes against a 1-minute visibility timeout, the broker hands the message to worker B before A finishes. Both workers can write files or call providers simultaneously. Enforce:

- Reservations/leases with **fencing tokens or version guards** where needed.
- Consumer idempotency tied to the logical operation.
- Execution bounds paired with appropriate heartbeats.
- Never rely purely on "at most one active delivery" if the platform does not guarantee it.
- Reconcile external side effects before retrying when outcome is unknown.

### 15.2. Fencing Tokens Stop Stale Workers

Lease renewals and in-memory mutexes fail when a worker pauses/partitions yet keeps executing. A **monotonically increasing fencing token** lets storage/ledgers reject stale writers—provided **the destination actually validates the token**. Generating tokens in a coordinator without destination enforcement is useless.

### 15.3. Expired Jobs Must Not Inherit Old Permissions

Workers must verify TTL, approvals, resource versions, and revocation policies prior to side effects. Scheduled jobs and DLQ replays are never exempt. If a job already called a provider, local expiry does not prove the external call never ran.

## 16. External Providers: Timeouts Produce `UNKNOWN_OUTCOME`

This is one of the most critical distinctions in timeout design. For **commands with external side effects**—refunds, transfers, SMS, shipments—missing a response never proves the provider did not finish.

### 16.1. Three Execution Timelines

~~~mermaid
sequenceDiagram
    participant W as Worker
    participant P as External provider
    participant R as Operation registry

    Note over W,R: Case A: failure before send
    W-xP: Connection could not be established
    W->>R: Record retryable failure if no send is established

    Note over W,R: Case B: sent but response lost
    W->>P: POST refund with operationId=op-42
    P->>P: Provider commits refund
    P--xW: Response lost or arrives after deadline
    W->>R: Mark UNKNOWN_OUTCOME
    W->>P: Query status/reconcile using op-42

    Note over W,R: Case C: verified final outcome
    P-->>W: Confirmed status/evidence
    W->>R: Settle operation idempotently
~~~

Note: callers often cannot prove a request **never left the local network stack**, even on connection errors. Treating an error as "definitely unsent" requires **evidence and exact library/protocol semantics**, never a blanket guess that all connection errors are safe to reissue under fresh IDs.

### 16.2. Unknown-Outcome Handling Contract

- **Each logical operation carries one stable ID** across every retry and worker.
- Provider APIs may scope/expire idempotency keys; read the real contract.
- Without proof the provider never executed, keep **`UNKNOWN_OUTCOME`** and poll status/reconciliation APIs.
- On incoming webhooks, verify signature/provenance, account mapping, event ID, state, and payment resource.
- Never release a refund reservation or issue a replacement refund solely because of a timeout.
- Set **reconciliation deadlines** and escalation/alerts if unresolved; never hold workers or DB locks indefinitely while waiting.
- Audit requester, executor, operation ID, attempt, known state, and evidence source—never secrets.

### 16.3. Even Idempotent Retries Have Time Bounds

Providers often expire idempotency keys sooner than your job/DLQ retention. Retrying past that retention window **no longer guarantees duplicate protection**. Designs must align key retention, queue/DLQ lifespan, and authoritative status lookups.

## 17. Backpressure and Load Shedding When Deadlines Become Unrealistic

Long internal queues ensure new requests wait until their deadlines have already passed. Continuing to admit and buffer every request spikes **tail latency and memory pressure**, triggering cascading failures.

### 17.1. Backpressure

Backpressure **throttles intake/production** to match downstream throughput via bounded queues, concurrency semaphores, admission control, producer quotas, or explicit overload signals.

### 17.2. Load Shedding

Load shedding deliberately **rejects excess load** when capacity or deadlines cannot be met, prioritizing stability and higher-value work per policy.

~~~text
Ingress:
  - perform minimal verification and apply rate/size limits
  - check admission quota, capacity, and remaining deadline
  - insufficient capacity: return controlled overload error
  - sufficient capacity: process by approved priority/order

Important:
  - never skip authorization to save latency
  - never rank priority from client-asserted isPriority flags
  - never promise 202 before job is durably persisted with ownership
~~~

### 17.3. Priority Can Create Fairness Vulnerabilities

If tenant A can set `priority=critical` on requests, A can steal all of B's capacity. Derive **priority from authoritative policy**, alongside per-tenant quotas, principal rate limits, and global ceilings.

### 17.4. Admission vs. Cancellation

Rejecting requests at admission is far cheaper than accepting them only to cancel midway. Still, do not block essential recovery/status-check paths just because old traffic flooded the app; reserve **dedicated control-plane and recovery resource budgets** where appropriate.

## 18. Bulkheads, Circuit Breakers, and Concurrency Limits

Timeouts govern **how long to wait**, not **how many requests wait simultaneously**. A 1-second timeout under hundreds of thousands of concurrent requests still drains pools and RAM.

### 18.1. Bulkheads / Concurrency Limiters

**Bulkheads** isolate processing capacity by workload, tenant, dependency, or service class so one failing slice cannot sink the rest.

- Separate connection pools for read-heavy analytics vs. transactional flows.
- Distinct concurrency caps for exports vs. payments.
- Per-tenant or per-security-domain worker queues/concurrency.
- Dedicated limits for key-signing/KMS calls.
- Reserved headroom for login, cancellation, status checks, and reconciliation.

### 18.2. Circuit Breakers

Circuit breakers temporarily halt calls to failing dependencies and **probe recovery** in `HALF_OPEN` per policy. They curb cascades provided:

- Thresholds track real faults and latency rather than tripping on normal client `4xx`.
- Open/half-open windows and probe concurrency are bounded.
- Already-accepted commands are not silently dropped without state tracking.
- Fallbacks never waive identity, authorization, encryption, or mandatory auditing.
- Callers cannot manually reset breakers or weaken security thresholds.

### 18.3. Good vs. Dangerous Fallbacks

| Dependency | Dangerous fallback | Conditionally safe fallback |
|---|---|---|
| **Authorization service** | Timeout => `ALLOW`. | Block protected side effects; return error/hold. |
| **KMS key signing** | Timeout => sign with hardcoded key. | Pause signing-dependent tasks; process queue later. |
| **Recommendation service** | Timeout => fan out infinitely to extra recommenders. | Display approved default public content. |
| **Fraud risk service** | Timeout => unconditionally approve transfers. | Hold risky transfers for policy-defined review. |
| **Audit sink** | Failure => drop admin-role audits. | Durable buffering / transactional outbox, or deny if mandatory. |
| **Private document storage** | Timeout => serve cached file without tenant check. | Return unavailable; cache only when authorization is enforced. |
| **Notification vendor** | Timeout => blindly resend duplicate email/SMS. | Stable message ID + status reconciliation/approved retry. |

### 18.4. Circuit Breaker Scope Follows Trust/Blast Boundaries

If all tenants share one payment-provider breaker, tenant A's failures can trip the breaker and block tenant B. Scope breakers appropriately by provider/account/region/operation while avoiding memory explosion from excessive breaker instances. **Choosing scope is a fairness and blast-radius decision.**

## 19. Deadlines, Trust Boundaries, and Authorization

A propagated deadline is **resource-control metadata**, never proof of caller authority.

### 19.1. Common Bypass Paths

- Gateway sets a 2-second timeout while the backend exposes an uncapped direct port.
- Critical API enforces deadlines while async workers omit job TTLs.
- Public endpoints cap queries at 30 seconds while admin bulk endpoints omit statement timeouts.
- GraphQL queries carry a timeout while nested resolvers spawn uncapped downstream calls.
- Retry logic runs under a privileged service account calling the PEP as "system identity" after the user token expired.
- Event messages carry `priority=admin` and workers trust it unverified.
- Plugins fetch arbitrary URLs with long connect timeouts and unrestricted egress.

### 19.2. Defense in Depth

Layer **relatively independent** bounds:

1. **Ingress:** connection/request/size limits.
2. **Application:** deadline propagation and admission control.
3. **Dependencies:** client timeouts and concurrency caps.
4. **Database:** statement/lock/transaction limits.
5. **Workload runtime:** CPU/memory/queue limits.
6. **Authorization:** actor, resource, tenant, permission; never fail-open.
7. **Observation/recovery:** metrics, retry budgets, reconciliation.

Do not blindly copy the same timeout into ten places: each layer guards its **own resource and time boundary**, aligned to the overall deadline.

### 19.3. Client-Supplied Deadlines Never Confer Authority

Callees must clamp budgets to local policy and decouple authorization from urgency. Sending `Deadline=2035-01-01` cannot keep connections open for years; sending `Priority=emergency` cannot skip MFA/approvals or jump into admin queues.

## 20. Multi-Tenant Availability: Time Is Also a Shared Resource

A tenant can issue legitimate yet slow queries, becoming a **noisy neighbor**. Sharing pools, locks, or queues spreads disruption even without malicious payloads.

### 20.1. Per-Tenant Limit Matrix

| Component | What to bound | Authoritative source of tenant |
|---|---|---|
| **API ingress** | Concurrent requests, rate, body size. | Verified session/token + tenant membership. |
| **Search/analytics** | Query duration, scanned rows, CPU cost. | Resource ownership and authorized query context. |
| **DB pool** | Connection quota, statement/lock duration. | Server-side tenant/workload identity. |
| **Export jobs** | Pending count, max age, worker slots. | Approved job registry, never message `tenantId` alone. |
| **Object storage** | Upload duration, file size, TTL. | Job/resource scope and storage IAM. |
| **External providers** | Rate/parallel calls, retry budgets. | Trusted merchant/account mapping. |
| **KMS/policy services** | Request quotas and protected capacity. | Workload principal and operation class. |

### 20.2. Separate Service Accounts by Privilege

Quotas do not replace least privilege. If a worker holds DB-admin credentials, a buggy long query can still read or corrupt data broadly. Partition workers by domain/tenant class, DB roles, connection pools, networks, KMS grants, and execution bounds where feasible.

### 20.3. Fair Queueing and Starvation

Strict priority always favors one class and can starve others forever. Consider fair queueing, weighted scheduling, admission caps, and authoritative priorities—ensuring clients cannot **self-inflate priority**.

## 21. Streaming, WebSockets, Uploads, and Long-Running Tasks

Not every long connection is an attack. Hour-long WebSockets or large uploads can be valid, yet require **leases, inactivity checks, heartbeats, quotas, and policy renewal** instead of short request deadlines.

### 21.1. Distinguish Session Lifespan from Operation Duration

- **WebSocket session lifetime:** may stay open long-term, yet requires connection auth, quotas, idle/heartbeat caps, and subscription reauthorization.
- **Message processing deadline:** individual messages/commands carry dedicated time budgets.
- **Upload duration:** overall time/minimum-rate and byte caps.
- **Download streams:** inactivity timeouts and total transfer bounds.
- **Long-running exports:** job deadlines, progress leases, checkpoints, output TTLs.
- **Batch/ML training:** compute quotas, cancellation checkpoints, purpose/data bounds.

### 21.2. Slow-Client Attacks

Clients trickling headers or bodies hold sockets without tripping size caps. Ingress needs header/body timeouts, byte/rate caps, and connection limits matched to the threat model. **Read-inactivity timeouts alone fail** if clients send 1 byte periodically to reset the timer.

### 21.3. Heartbeats Do Not Prove Meaningful Progress

A worker can emit steady heartbeats while stalled, or a WebSocket can exchange ping/pong after subscription rights were revoked. Separate **process liveness, job progress, and authorization freshness**.

### 21.4. Reconnects Must Not Auto-Renew Permissions

Streams or consumers reconnecting after timeouts must re-authenticate per contract rather than leaning on endless cached allows. Define clear policies for active sessions, subscriptions, and sensitive event delivery upon token expiry or membership revocation.

## 22. Observability: Measuring Timeouts, Deadlines, and Resources

Without telemetry, timeouts degrade into guesswork. Collect actionable logs, metrics, and traces without exposing sensitive data.

### 22.1. Key Signals

| Signal | Meaning | Analysis focus |
|---|---|---|
| **Request latency p50/p95/p99** | How long users wait. | Slice by route/operation/region and load. |
| **Deadline exceeded rate** | Share of operations missing deadlines. | Compare to SLOs and dependencies. |
| **Timeout phase attribution** | Connect, pool, DNS, TLS, first-byte, DB, or provider? | Pinpoint which layer stalls. |
| **Queue wait age** | Time spent queued before starting. | Capacity, scheduling, expiry tuning. |
| **Worker execution age** | How long jobs actually run. | Stalled jobs, progress, and lease tuning. |
| **Retries per logical operation** | Mean/tail attempt counts. | Retry amplification and budget burn. |
| **Cancellation propagation** | Did downstream really stop work? | Wasted resources after client aborts. |
| **Pool saturation / lock waits** | DB/HTTP pool contention. | Bulkheads and query tuning. |
| **Circuit breaker state** | Open/half-open counts per dependency. | Misconfigured thresholds vs. real outages. |
| **Load shed / reject rate** | Requests turned away for capacity. | Tenant fairness and SLO health. |
| **`UNKNOWN_OUTCOME` backlog** | Operations awaiting reconciliation. | Integrity risk during timeouts. |
| **Policy timeout / `DENY` counts** | Authz availability and enforcement. | Never fail-open; watch retry behavior. |

### 22.2. Consistent Error Taxonomy

Adopt explicit codes such as `CLIENT_CANCELLED`, `DEADLINE_EXCEEDED`, `POOL_TIMEOUT`, `DB_STATEMENT_TIMEOUT`, `PROVIDER_UNKNOWN_OUTCOME`, `OVERLOADED`, `POLICY_UNAVAILABLE`, and `BROKER_LEASE_LOST`. Never lump everything under "network error," which blinds tuning.

### 22.3. Cardinality and Sensitive Data

Never put raw `userId`, tokens, emails, report titles, or full URLs into metric labels. Scope and retain trace correlation IDs/jobIds safely, linking to protected audits where authorized. Never dump full request bodies into logs on timeout just for "quick debugging," especially on identity or payment paths.

### 22.4. Alert on Consequences, Not Just HTTP Errors

Low timeout rates alongside a growing `UNKNOWN_OUTCOME` backlog still threaten integrity. Alert on **reconciliation debt**, duplicate-effect conflicts, stale jobs, queue-age SLA breaches, and retry storms—not CPU/latency alone.

## 23. Case Study A: Multi-Tenant SaaS Report Exports

Consider a SaaS with tenants A and B. User A may view report A-17 but not B-93. Browsers hit an API through a gateway; the API checks membership/policy, persists a job, workers query the DB and write private output, and a download broker serves files based on current permissions.

### 23.1. Initial Flawed Design and Consequences

~~~mermaid
flowchart LR
    U["User A"]
    GW["Gateway timeout 30s"]
    API["Report API unlimited downstream calls"]
    POL["Policy service"]
    DB[("Shared DB pool")]
    Q["Queue: no TTL"]
    W["Worker: long DB query"]
    OUT[("Private output")]
    U --> GW --> API
    API --> POL
    API --> DB
    API --> Q --> W
    W --> DB
    W --> OUT
~~~

Problems:

- Gateway merely closes the socket while backend execution continues.
- Slow policy service tempts engineers to bypass authorization.
- API lacks admission/quotas; tenant A can enqueue thousands of jobs.
- Long-held DB connections starve tenant B.
- Jobs queue for hours while memberships/ownership change before execution.
- Workers lack execution caps and ignore job TTLs.
- Short visibility timeouts trigger broker redelivery while the first worker is still running.
- Output files are written without checking `CANCELLED` state.
- Download URLs outlive user permission revocations.

### 23.2. Protected Target Architecture

~~~mermaid
flowchart TD
    U["Authenticated user A/B"]
    subgraph ING["Edge and request budget"]
      G["Gateway: TLS, size/rate, request deadline"]
      API["Report API: verified principal + PEP + admission"]
      POL["Policy service: bounded wait, fail secure"]
    end
    subgraph ASYNC["Durable async contract"]
      REG[("Approved jobs + TTL + version + outbox")]
      Q["Broker ACL + retry and age limits"]
      W["Export worker with bounded attempt and lease"]
    end
    subgraph DATA["Tenant-scoped data and output"]
      DB[("Scoped DB role + query/lock timeout")]
      OBJ[("Private output / staging and finalization")]
      DL["Download broker: current authz + URL TTL"]
    end
    AUD[("Protected audit + metrics")]
    U --> G --> API
    API --> POL
    API --> REG
    REG --> Q --> W
    W --> REG
    W --> POL
    W --> DB
    W --> OBJ
    U --> DL
    DL --> POL
    DL --> OBJ
    API --> AUD
    W --> AUD
    DL --> AUD
~~~

### 23.3. Two Independent Deadlines

| Operation | Illustrative contract | Behavior on expiry |
|---|---|---|
| **`POST /reports/{id}/exports`** | 2-second HTTP budget to authorize and persist. | Never create job without authority/transaction; clear outcome. |
| **Export job** | 15-minute job TTL; per-attempt workload cap. | Never start expired jobs; cancel/reconcile active ones by state. |
| **DB query** | Statement/pool caps inside execution budget. | Cancel query where supported; do not unlock peer tenants' data. |
| **Storage upload** | Staged file, per-call cap, finalize guard. | Clean up/retry by state; never publish incomplete output. |
| **`GET /exports/{jobId}`** | Tight request budget for status. | Return authoritative state without blocking on workers. |
| **Download link** | Narrow TTL/scope, object-level authz. | Reject post-expiry per capability policy. |

Numbers are **illustrative only**; calibrate against live SLOs. Fast HTTP acceptance never proves the export ran; status endpoints must distinguish `QUEUED`, `RUNNING`, `COMPLETED`, `CANCELLED`, `FAILED`, and `NEEDS_ATTENTION`.

### 23.4. Invariants to Uphold

- User A never creates, views, or downloads B's exports even if deadlines expire or the PDP fails.
- Every job stores exact requester, tenant, resource, allowed fields, TTL, and state.
- Expired jobs never produce unauthorized new outputs.
- No single tenant holds DB connections/workers indefinitely.
- Concurrent workers claiming the same job cannot overwrite ownership or duplicate effects.
- Download broker rechecks permissions per policy rather than trusting raw URLs/resourceIds.
- Auditable operations retain actor, executor, and outcome even on timeout.
- Tenant A's overload does not break B's SLOs under the isolation design.

## 24. Case Study B: Payment Refund and Provider Timeout

A tenant requests a refund for a captured payment; amounts above a threshold require a second manager's approval. The workflow reserves budget, workers call the provider, and webhooks deliver updates.

### 24.1. Time-Budgeted Flow and States

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> APPROVED: Verified approval
    APPROVED --> RESERVED: Atomic budget reservation
    RESERVED --> SENDING: Worker lease and operation ID
    SENDING --> CONFIRMED: Provider result verified
    SENDING --> UNKNOWN: Deadline/connection loss after possible send
    UNKNOWN --> CONFIRMED: Reconciliation confirms success
    UNKNOWN --> FAILED: Reconciliation confirms no effect
    RESERVED --> CANCELLED: No external send; safe release
    CONFIRMED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
~~~

A 3-second provider deadline **does not turn the refund into `FAILED` after 3 seconds**. Whenever transmission might have occurred, preserve `UNKNOWN` until evidence arrives or an approved investigation resolves it.

### 24.2. Illustrative Code for Idempotent Operations

~~~typescript
type RefundJob = Readonly<{
  jobId: string;
  operationId: string;
  paymentId: string;
  tenantId: string;
  amountMinor: bigint;
  currency: string;
  approvalRef: string;
}>;

async function processRefund(job: RefundJob, parentSignal: AbortSignal) {
  const authority = await refundLedger.loadAndVerifyApprovedOperation(job);
  if (!authority.allowed) return { state: "DENIED" };

  const reserved = await refundLedger.reserveOnceWithVersionGuard(authority);
  if (reserved.kind === "ALREADY_COMPLETE") return reserved.outcome;
  if (reserved.kind !== "RESERVED") return { state: "RETRY_LATER" };

  try {
    const response = await provider.refund({
      paymentRef: reserved.paymentRef,
      amountMinor: reserved.amountMinor,
      currency: reserved.currency,
      idempotencyKey: reserved.operationId,
      signal: parentSignal
    });
    return await refundLedger.applyVerifiedProviderOutcome(reserved, response);
  } catch (error) {
    if (mightHaveReachedProvider(error)) {
      await refundLedger.markUnknownOutcome(reserved.operationId);
      return { state: "UNKNOWN_OUTCOME" };
    }
    // For errors proven unsent, handle retry/release per policy
    // with evidence; never assume every network error has zero effect.
    return refundLedger.recordPreSendFailure(reserved, error);
  }
}
~~~

**Bounded pseudocode:** `mightHaveReachedProvider` must rely on exact SDK behavior and evidence, never guessing "timeout equals no-effect." Handle races between cancellation and provider completion, unique constraints in ledgers, auditing, webhook reconciliation, safe retries, and what happens once provider idempotency keys expire.

### 24.3. Separating API Deadlines from Business Deadlines

The refund API can return `202` with `operationId` after persisting the approved operation; provider attempts carry dedicated timeouts; reconciliation runs on its own schedule with escalation. **Never hold a DB transaction or user HTTP request open waiting on an external provider.**

## 25. Distributed Failure Scenarios to Analyze Up Front

| Scenario | What caller observes | What may have happened | Safe response |
|---|---|---|---|
| DNS lookup times out. | No connection established. | Likely no app request reached target on that attempt; check library/caching. | Bounded retry if operation permits. |
| Connect timeout. | Unable to connect. | Depends on connection/SDK state; retry-safety not universally guaranteed. | Do not issue a new logical operation when unsure. |
| TLS handshake failure. | Authentication/transport error. | No authenticated app channel exists. | Never disable cert verification or fall back to plaintext. |
| API server slower than client deadline. | Caller times out. | Server may keep running and commit. | Cancellation + operation ID/status lookup. |
| DB call times out after `COMMIT`. | Client lacks transaction result. | Commit may have succeeded. | Query authoritative state by operation ID. |
| Broker publish times out after lost ack. | Producer thinks publish failed. | Event may already be stored. | Outbox/event ID + consumer dedupe. |
| Visibility timeout expires. | Another worker gets delivery. | First worker may still be running. | Leases/fencing + idempotent state guards. |
| Provider refund times out. | No response. | Funds may have been refunded. | `UNKNOWN_OUTCOME` and reconciliation. |
| PDP authorization times out. | No `ALLOW`. | Caller permission unproven. | Block protected action; never fail-open. |
| KMS timeout. | Key unavailable. | No valid signature/decryption produced. | Never fall back to untrusted keys/plaintext. |
| Recovery retry storm. | Flood of returning requests. | Newly recovered provider collapses again. | Backoff + jitter + retry budget + admission. |
| Client aborts upload. | Socket closes. | Temporary parts/objects may remain. | Cleanup/quota/finalize state guards. |
| Stale cache post-revocation. | Fast stale response served. | Authorization changed. | Recheck/TTL/invalidate per policy. |
| Multi-tenant pool saturation. | Tenant B also times out. | Tenant A hogged workers/DB. | Bulkheads, per-tenant quotas, isolation. |

### 25.1. Sample Timeout Decision Record

~~~text
Operation:
  report.export / tenant A / job 184
Caller:
  verified user A, report export scope
Deadline:
  HTTP 2s to accept job; async job 15min TTL
Downstream:
  policy 200ms local cap; DB acquire 100ms;
  worker attempts capped within remaining job budget
Failure:
  PDP UNKNOWN -> no approved job
  DB timeout with uncertain commit -> lookup by operation ID
  worker lease expiry -> guarded takeover, no duplicate output
Audit:
  requester, executor, job, phase, time budget remaining, outcome
No silent fallback:
  no admin principal, no raw data, no unlimited retry
~~~

## 26. Timeout and Deadline Test Matrix

Run these only against authorized systems or fixtures using synthetic tenants, credentials, and provider sandboxes. Thorough tests inspect **side effects, resource utilization, and audits**, not just HTTP status codes.

| ID | Boundary / scenario | Pass criteria |
|---|---|---|
| **TD-01** | Valid HTTP request finishes before deadline. | Good path returns accurate result; no false cancellations. |
| **TD-02** | Client sends negative, `NaN`, or garbage budget. | Normalized/rejected per contract; never grants infinite budget. |
| **TD-03** | Client asks for an enormous timeout. | Server clamps to configured maximum. |
| **TD-04** | Deadline already expired before downstream call. | No wasted work or unauthorized side effects started. |
| **TD-05** | API A calls B and B calls C. | Remaining budget shrinks; never resets per hop. |
| **TD-06** | Wall clock jumps during elapsed measurement. | Monotonic duration logic remains unaffected. |
| **TD-07** | Two hosts have skewed wall clocks. | Deadline propagation handles skew/clamping safely. |
| **TD-08** | DNS resolution hangs. | Enforced timeout/overall cap; request does not hang forever. |
| **TD-09** | TCP connect is slow. | Connect timeout triggers; zero leaked sockets. |
| **TD-10** | TLS handshake slow or bad cert. | Timeout/verification blocks; never drops TLS auth. |
| **TD-11** | HTTP response trickles bytes under inactivity cap. | Overall deadline/stream policy caps resources. |
| **TD-12** | Body upload too slow or too big. | Ingress bounds per policy; socket not held indefinitely. |
| **TD-13** | Gateway times out while backend runs I/O. | Propagation/cancellation trims wasted work per contract. |
| **TD-14** | Client aborts after DB write. | Never assumes rollback; authoritative state preserved. |
| **TD-15** | Policy service times out on job creation. | No approved job created; never fails open. |
| **TD-16** | KMS times out during required signing. | No hardcoded fallback key or unauthorized signature. |
| **TD-17** | DB pool saturated. | Pool acquire timeout/queue cap protects capacity. |
| **TD-18** | DB statement runs over limit. | Server/client mechanism halts/bounds the query. |
| **TD-19** | Transaction holds lock too long. | Lock/transaction timeouts and clean rollback semantics. |
| **TD-20** | DB `COMMIT` succeeds yet response drops. | Retry/lookup creates no duplicate state. |
| **TD-21** | Two tenants compete for one DB pool. | Peer tenant protected by configured isolation/quotas. |
| **TD-22** | Heavy analytics request with valid token. | Query complexity/concurrency remains bounded. |
| **TD-23** | Client retries a write after timeout. | Same operation ID; zero duplicate logical effects. |
| **TD-24** | SDK and API both retry repeatedly. | Retry budgets/attempt caps bound amplification. |
| **TD-25** | Backoff + attempt time exceeds deadline. | Stops retrying once remaining budget is insufficient. |
| **TD-26** | Many clients retry simultaneously. | Jitter/admission suppresses synchronized storms. |
| **TD-27** | Hedged request on side-effecting API. | Never executes redundantly when unsafe. |
| **TD-28** | Circuit breaker open for authz. | Sensitive requests cannot bypass PDP. |
| **TD-29** | Provider breaker enters half-open. | Probe concurrency/scope matches policy. |
| **TD-30** | Queued message ages out / job TTL expires. | Worker executes no expired protected side effects. |
| **TD-31** | Visibility timeout expires while worker A still runs. | Worker B causes no duplicate outputs/effects. |
| **TD-32** | Old worker with expired lease tries writing. | Storage fencing/version guard rejects stale writer. |
| **TD-33** | Worker sends heartbeats with zero job progress. | Progress/stall detection fires per policy. |
| **TD-34** | DLQ replays a revoked job. | Never auto-renews or restores revoked permissions. |
| **TD-35** | Cancellation arrives right before file finalization. | State/version guard prevents publishing partial/unauthorized output. |
| **TD-36** | Client aborts after provider executed command. | Outcome reconciled; never falsely reports "did not happen." |
| **TD-37** | Provider refund times out post-commit. | `UNKNOWN_OUTCOME`, zero double refunds. |
| **TD-38** | Retry arrives past provider idempotency TTL. | Does not blindly trust expired key; reconciles instead. |
| **TD-39** | Webhook arrives late or out of order. | Provenance/state/version checks protect ledger. |
| **TD-40** | Insufficient time left for synchronous full export. | Clean async `202` contract post-authz and durable persist. |
| **TD-41** | Low-privilege caller sends `priority=critical`. | Cannot exceed policy/tenant quotas. |
| **TD-42** | Load shedding drops some requests. | Zero security bypass; recovery path works properly. |
| **TD-43** | Long-lived WebSocket with revoked permissions. | Reauthorization/subscription enforcement runs. |
| **TD-44** | Streaming download held open by slow client. | Inactivity/overall/size/rate policies stop exhaustion. |
| **TD-45** | Tenant A exports congest B. | Fair scheduling/bulkheads meet measurable targets. |
| **TD-46** | Server configured with `timeout=0`. | Semantics verified so it is never accidentally infinite. |
| **TD-47** | Admin or direct backend route lacks timeouts. | Bypass inventory/tests catch and bound it. |
| **TD-48** | Client cancels yet raw payload hits logs. | Sanitization/retention guards block data leak. |
| **TD-49** | Route error metrics contain user tokens/emails. | Telemetry labels/traces free of secrets/PII. |
| **TD-50** | Audit sink slow/down during sensitive operation. | Required evidence preserved or operation blocked per policy. |
| **TD-51** | User A requests tenant B report while PDP is slow. | Never grants report/job even under overload. |
| **TD-52** | Payment good path within deadline against mock. | Commits one logical operation with accurate audit. |
| **TD-53** | Reconciliation backlog grows from extended timeouts. | Alerts/escalation fire without leaking resources. |
| **TD-54** | API returns `504` after downstream triggered provider effect. | Test checks real side effects rather than trusting status alone. |
| **TD-55** | Test build ships with fail-open on policy timeout. | Negative test catches missing authorization. |
| **TD-56** | Recovery after network partition. | Backlogs/attempts/leases converge with no double effects or retry storms. |

### 26.1. Passing Tests Must Include Concrete Evidence

For each scenario, inspect as appropriate:

1. Response/exception and deadline metadata.
2. Actual elapsed time up to the bounded stage.
3. Connection pools, threads, workers, memory, and queue depth.
4. Authoritative DB state and transaction outcomes.
5. Events/outbox, broker redeliveries, and DLQ.
6. External provider mock calls, operation IDs, and final side effects.
7. Output objects, download links, and tenant ownership.
8. Audit actor, executor, decision, timeout phase, and outcome.

A test that sees `504` without inspecting job/DB/provider state can **falsely PASS**.

## 27. Deadline and Cancellation Test Examples

### 27.1. Deadlines Do Not Reset Across Service Hops

~~~typescript
test("downstream receives only reduced remaining budget", async () => {
  const budget = testBudgetFactory.startWithMs(1000);

  await fakeClock.advanceMonotonicBy(420);
  const bBudget = budget.remainingForStep({ maxMs: 800, reserveMs: 80 });

  expect(bBudget).toBeLessThanOrEqual(500);
  expect(bBudget).toBeGreaterThanOrEqual(0);

  // Service B must never receive a fresh full 1000 ms deadline.
  await serviceBHarness.assertReceivedBudgetAtMost(bBudget);
});
~~~

This is pseudocode. Production tests must exercise real gRPC/HTTP adapters and clock semantics; fake clocks are meaningful only when real components rely on the controlled timing abstraction.

### 27.2. Authorization Timeout Creates No Job

~~~typescript
test("PDP timeout creates no approved export", async () => {
  policyHarness.respondAfterMs(10_000);
  const user = fixtures.userTenantA;
  const report = fixtures.reportTenantA;

  const result = await reportApi.requestExport({
    principal: user,
    reportId: report.id,
    deadlineMs: 300
  });

  expect(["POLICY_UNAVAILABLE", "DEADLINE_EXCEEDED"])
    .toContain(result.code);
  expect(await jobRegistry.existsApprovedJobFor(user, report)).toBe(false);
  expect(await outbox.hasExportEventFor(user, report)).toBe(false);
  expect(await outputStore.hasUnauthorizedOutput()).toBe(false);
});
~~~

A system with policy-approved cached decisions behaves differently per ADR; tests must reflect the **approved freshness and invalidation policy** rather than assuming cached `ALLOW` is always wrong or always right.

### 27.3. Provider Timeout Never Doubles a Refund

~~~typescript
test("provider success with lost response still never double-refunds", async () => {
  const op = fixtures.approvedRefundOperation();
  providerHarness.commitThenDropResponse(op.operationId);

  await workerHarness.deliverRefund(op.jobId);
  expect(await refundLedger.state(op.operationId))
    .toBe("UNKNOWN_OUTCOME");

  await workerHarness.redeliverRefund(op.jobId);
  await reconciliationHarness.runFor(op.operationId);

  expect(await providerHarness.logicalRefundCount(op.operationId)).toBe(1);
  expect(await refundLedger.state(op.operationId)).toBe("SETTLED");
  expect(await audit.hasMissingOutcomeEvidence(op.operationId)).toBe(false);
});
~~~

This test needs a provider mock with **real state commits and lookups**, not merely an HTTP call counter. When real providers lack reliable idempotency, the system must use alternate guards or formally govern the residual risk.

### 27.4. Concurrency and Lease Fencing

Create two workers: A acquires lease token 7 and stalls; the lease expires, B acquires token 8 and writes a valid result; A wakes up and attempts to finalize. The storage/ledger must reject stale token 7. Verify both **that B succeeded and that A did not overwrite**, avoiding a false PASS where both failed.

## 28. Deadline Design Workflow from Architecture to Deployment

1. **Choose the user journey or workflow:** login, export, payment, search, upload.
2. **Identify protected assets and side effects:** PII, permissions, money, jobs, files, capacity.
3. **Define SLOs and contractual deadlines:** how long results stay useful to users, and what belongs async.
4. **Draw the DFD:** edge, service hops, databases, brokers, providers, and control plane.
5. **Inventory timeouts:** DNS, connect, TLS, pool, read, total, statement, transaction, job/lease, TTL.
6. **Document actors and trust:** users, gateways, workloads, tenants, partners; provenance of deadline metadata.
7. **Allocate budgets:** remaining time, local caps, response reserve, clock skew, overload handling.
8. **Place admission/quotas:** cap concurrent requests/jobs and per-tenant capacity.
9. **Design cancellation:** where work can halt and where states/side effects must be checked.
10. **Define retry policy:** max attempts, backoff + jitter, retry budget, and remaining-deadline checks.
11. **Enforce idempotency:** operation IDs, provider contracts, ledgers, outbox, reconciliation.
12. **Ensure fail secure:** PDP/KMS/DB/provenance/identity timeouts never open permissions.
13. **Guard secondary paths:** WebSockets, admin, GraphQL, batch, migrations, DLQs, scheduled jobs.
14. **Test faults/concurrency:** slow dependencies, partitions, clock issues, duplicates, stale leases, unknown outcomes.
15. **Measure in production:** SLOs, tail latency, timeout phases, queue age, saturation, unknown outcomes.
16. **Write ADR/runbook:** owners, thresholds, residual risks, rollout, feature flags, re-review triggers.

### 28.1. Pre-Review Summary Sheet

A per-operation card keeps reviews focused rather than drowning in config flags:

~~~text
Operation:       POST /exports
User SLO:        accept/reject within 2s (illustrative)
Overall budget:  bounded at authenticated ingress
Dependencies:    IdP/session, PDP, job registry, DB/outbox
Critical side effects: approved job creation, event publish
Authz policy:    no protected job on DENY/INDETERMINATE
Retry semantics: same operation key, no duplicate job
Async handoff:   durable job with TTL and scoped executor
Metrics:         deadline exceeded, pool wait, job age
Incident mode:   shed unneeded traffic; keep security controls
Owner:           Reports domain + Platform SRE
~~~

## 29. Secure Design Review Checklist for Timeouts and Deadlines

- [ ] Does each request/job define an end-to-end deadline enforced by the server?
- [ ] Are connect, TLS, pool, read inactivity, total, DB, lock, lease, and TTL timers distinguished?
- [ ] Are client-supplied budgets type-checked, capped at max bounds, and verified for source trust?
- [ ] Do services propagate **remaining budget** without accidentally resetting per hop?
- [ ] Are monotonic clocks used for local elapsed time, and is clock skew handled across hops?
- [ ] Do local deadlines stay within remaining budget after reserves?
- [ ] Is cancellation propagated and treated as a signal rather than proof of side-effect rollback?
- [ ] Are DB pools, statements, transactions, and lock waits bounded?
- [ ] Are long network calls kept out of DB transactions/locks wherever safely possible?
- [ ] Are quotas, concurrency caps, bulkheads, rate limits, and load shedding applied per workload/tenant?
- [ ] Do retries enforce max attempts, budgets, backoff + jitter, and avoid multi-tier amplification?
- [ ] Do side-effecting operations enforce idempotency and `UNKNOWN_OUTCOME`/reconciliation?
- [ ] Are queue visibility/leases/job TTLs backed by fencing/state guards?
- [ ] Do scheduled/replayed jobs enforce expiry, authorization freshness, and recipient checks?
- [ ] Do WebSockets/uploads/streams enforce appropriate idle/size/overall policies?
- [ ] Do circuit-breaker fallbacks preserve mandatory authn/authz/crypto/auditing?
- [ ] Are admin/batch/GraphQL/direct backend routes free of timeout/quota/PEP bypasses?
- [ ] Are traces, logs, and errors scrubbed of tokens/PII on timeout?
- [ ] Are SLOs, timeout phases, saturation, retry amplification, and queue age measured?
- [ ] Do alerts monitor reconciliation and audit backlogs during provider timeouts?
- [ ] Have failures, concurrency, slow clients, clock skew, revoked access, and good paths been tested?
- [ ] Are owners, config policies, rollout/rollback, and an ADR covering residual risks documented?

## 30. Sample ADR: Time Budgets for SaaS Exports and Payments

~~~text
Title:
  End-to-end timeouts and deadlines for SaaS reporting and payment workflows

Context:
  CDN/gateway -> API -> policy/DB/broker/worker -> storage/provider.
  Hops currently have inconsistent timeout settings;
  queue backlogs and retries can propagate failures across tenants.

Threat model:
  Slow clients, expensive queries, dependency latency, network partitions,
  retries/redelivery, clock skew, shared pool exhaustion,
  noisy-neighbor tenants, provider commits without response.

Assets:
  User SLOs, worker/DB/pool capacity, tenant isolation,
  report PII/permissions, refund funds, audits, and approved job state.

Decision:
  - Ingress validates request deadlines and clamps to route/server max.
  - Use local monotonic elapsed budgets and proper propagation.
  - Each hop enforces min(remaining - reserve, local limit).
  - DB enforces separate acquire/statement/lock/transaction caps.
  - Queue jobs enforce TTL/lease/retry policies and state guards.
  - Long requests shift async after authz + durable persistence.
  - Retries apply only to eligible operations within retry/time budgets.
  - Bulkheads/quotas preserve isolation by tenant/workload.
  - Circuit breakers/load shedding never bypass the PEP.

Trust boundaries:
  B1 client -> ingress: untrusted timeout, user/session.
  B2 API -> PDP: bounded authz, fail secure.
  B3 API -> DB: transaction/lock/connection resource caps.
  B4 API -> outbox/broker: identity, job TTL, producer ACL.
  B5 broker -> worker: lease, type/state, idempotency.
  B6 worker -> provider: stable operation ID, unknown outcome.
  B7 worker -> output: staging/finalize, tenant ownership.
  B8 operator -> config/ACL: privileged timeout/quota changes.

Security invariants:
  - Exceeding deadlines never leaks cross-tenant data.
  - Never create protected jobs without authorization ALLOW.
  - Never treat timeouts as proof of external no-effect.
  - Never issue duplicate logical refunds/jobs via retries.
  - Never hold shared resources indefinitely on user request.
  - Never honor client-asserted priority/timeouts past policy.
  - Audit actor/executor/operation/outcome even on timeout.

Failure semantics:
  PDP unavailable -> deny/error, no protected side effect.
  DB uncertain commit -> authoritative lookup by operation ID.
  Provider timeout -> UNKNOWN_OUTCOME + reconciliation.
  Queue lease lost -> fencing/version guard, no stale write.
  Circuit breaker open -> policy-safe fallback or reject.
  Overload -> rate limit/admission/controlled load shed.

Budget values:
  Derived from SLOs + p95/p99/tracing prior to rollout;
  route/dependency-specific caps with response reserves.
  Do not copy illustrative numbers into production.

Evidence:
  TD-01..TD-56 selected per actual paths.
  Slow-client, network-partition, retry/clock/fault-injection,
  worker-lease, DB-saturation, cross-tenant, and good-path tests.
  Inspect side effects/provider outcomes, not only HTTP status.

Tradeoffs:
  Overly short timeouts increase false failures/retries.
  Overly long timeouts increase resource exhaustion and blast radius.
  Extra budgets, outbox, idempotency, and observability add complexity
  in exchange for containment and safe recovery.

Residual risks:
  Providers lacking needed idempotency,
  clock/config drift, legitimate long-running streams,
  endpoint compromise, shared infrastructure saturation.
  Mitigated via reconciliation/runbooks and periodic reviews.

Owner:
  API/Reports/Payments domains, Security, SRE/Platform, and DB owners.
  Re-review upon adding providers, routes, SDKs, tenant classes,
  queue consumers, regions, workload limits, or changing SLOs.
~~~

## 31. Common Misconceptions

**"Timeouts and deadlines are the same thing."** A timeout usually caps one step, while a deadline is the completion cutoff for an operation. Many local timeouts do not automatically form an overall deadline.

**"A 1-second timeout means the server stops all work after 1 second."** The caller may stop waiting while the server or provider keeps running or has already committed.

**"With a gateway timeout configured, the backend cannot hang."** A gateway closing its socket does not prove the backend received or enforced cancellation.

**"A 2-second read timeout bounds total response time to 2 seconds."** Read inactivity timers often reset whenever another byte arrives, depending on the library API.

**"2 seconds per service equals 2 seconds end-to-end."** Hops, retries, and queueing add up; remaining-budget propagation is essential.

**"With deadlines, we don't need concurrency limits."** Thousands of requests waiting 1 second simultaneously can still exhaust pools and RAM.

**"Always retrying after a timeout improves availability."** Unbounded retries overload dependencies and double side effects; enforce budgets, backoff, and idempotency.

**"Idempotency keys protect forever."** Providers cap key retention and scope; late retries past expiry require reconciliation.

**"A provider timeout proves payment/refund never happened."** Outcome may be unknown; never spin up a new operation blindly.

**"Cancellation means rollback."** Abort signals ask work to stop; external effects or commits may already have occurred.

**"Visibility timeout guarantees only one worker runs."** Stalled workers can resume after redelivery; enforce fencing/state guards.

**"Heartbeats mean the job is progressing and still authorized."** Heartbeats only signal liveness; track progress and authorization freshness independently.

**"Absolute deadline timestamps are never wrong."** Clock skew or jumps alter absolute timestamps across hosts; local monotonic durations and server caps matter.

**"Raising timeouts fixes slow dependencies."** Longer timeouts hold connections/locks longer and worsen cascades; fix root causes, capacity, and overload policies.

**"Circuit breakers can bypass the policy service to preserve uptime."** Fail-open authorization turns an availability glitch into a severe security breach.

**"Once logged in, a tenant can run unlimited queries."** Authentication does not grant unlimited shared capacity; enforce quotas and admission control.

**"Load shedding is a failure to avoid at all costs."** Under insufficient capacity, early controlled rejection protects the rest of the system.

**"HTTP 504 means no side effects occurred."** Side effects may already have committed; verify DB, queues, providers, and audits.

**"Monitoring p50 latency is enough."** Tail latency, saturation, deadline expirations, and queue age reveal availability risks far earlier.

**"All jobs should inherit the HTTP deadline."** A `202` API call and a multi-minute async job have distinct time contracts.

## 32. Self-Assessment Questions and Exercises

1. How does a timeout differ from a deadline? Give an example where both must be used together.
2. Why is availability part of secure design rather than purely a performance topic?
3. What risk does an HTTP client with connect/read timeouts but no total deadline face?
4. Name five timeout types across application/database/broker layers and the resource each protects.
5. When 400 ms remain in the overall deadline yet the DB call's local cap is 1,000 ms, how should the step budget be chosen?
6. Why must hops never reset the initial time budget?
7. Which measurements suit monotonic clocks, and why should raw monotonic timestamps never cross the network?
8. How does sending an absolute deadline between two hosts with clock skew cause bugs?
9. Why must clients never choose arbitrary huge deadlines or `priority=critical`?
10. When using gRPC deadlines, what still needs verification in service implementations?
11. Does `AbortSignal` automatically roll back a provider refund or database `COMMIT`?
12. When should an API return `202` and convert an operation into an async job?
13. Why can overly short per-step timeouts trigger self-inflicted retry storms?
14. How do backoff + jitter dampen synchronized retry spikes?
15. How does a retry budget differ from max attempts?
16. What risks arise when hedging a payment write command?
17. If the PDP fails to respond within 100 ms, which behaviors violate fail secure?
18. Why does a DB pool acquire timeout differ from a statement timeout?
19. Why avoid holding a database transaction open across a slow external provider call?
20. DB `COMMIT` succeeded yet the response dropped: how should retries be handled?
21. What happens when a queue's visibility timeout is shorter than job execution?
22. Which component must enforce a fencing token for it to provide protection?
23. How do job TTL, attempt timeout, and result TTL differ?
24. When a running job is revoked mid-execution, what guards are needed beyond cancellation signals?
25. Why do payment provider timeouts map to `UNKNOWN_OUTCOME` rather than `FAILED`?
26. How does provider idempotency retention affect DLQ replays days later?
27. Under what strict conditions, if any, could a policy-service circuit breaker fall back to cached `ALLOW`?
28. What noisy-neighbor risk does a platform-wide circuit breaker introduce?
29. How do per-tenant bulkheads contain blast radius?
30. Under overload, why is rejecting requests before enqueueing preferable to cancelling later?
31. Why are streaming/worker heartbeats insufficient to prove real progress?
32. Draw a DFD for gateway -> API -> PDP -> DB -> broker -> worker -> provider, annotating time budgets and identities at every hop.
33. Draft a report-export policy specifying HTTP deadline, async TTL, worker attempt, DB timeout, download TTL, and revocation rules.
34. Write an invariant protecting refunds from duplicate execution when provider responses drop.
35. Propose three negative tests covering deadline propagation, timeout fail-open, and stale worker leases.
36. Propose three good-path tests proving valid operations still succeed after timeouts are introduced.
37. During p99 load testing, which metrics should you watch besides latency?
38. Describe how to test tenant A saturating load while tenant B still satisfies promised isolation SLOs.
39. A gateway returned `504`, yet audit logs show a successful provider charge: how should the API respond and expose status?
40. Write a concise timeout/deadline ADR for your own application covering SLOs, threat model, failure semantics, and residual risks.

**Conclusion:** **Timeouts and deadlines** protect availability only when designed as **explicit end-to-end timing contracts**, not scattered config numbers. Secure systems **propagate remaining budgets, set local resource caps, cancel cooperatively, bound concurrency and quotas, retry with budgets and idempotency, stop stale leases, isolate tenants, and reconcile uncertain external outcomes**. Crucially, when deadlines expire or dependencies like PDP/KMS/providers fail, systems **must never skip authorization, weaken data protection, or assume side effects did not happen**. Combining **secure defaults, fail secure, least privilege, defense in depth, trust-boundary analysis, and side-effect testing** maintains availability without trading away integrity or confidentiality.
