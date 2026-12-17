# Backpressure — Regulating Pressure to Protect Availability

A SaaS platform normally processes 300 report-generation requests per minute. After a customer kicks off a large data import, arrival volume jumps to 3,000 requests/minute, while the reporting service can finish only 500 requests/minute due to database queries and memory limits. Instead of signaling overload, the API keeps admitting every request into an unbounded queue. The queue swells, every job waits longer, HTTP clients time out and auto-retry, workers open more DB connections, and soon login, payments, and authorization slow down as well.

The availability flaw here is not merely "too few servers." The system **allows load producers to keep pushing work faster than consumers can drain it**, without bounds, feedback signals, deferral, or rejection. That is the exact problem **backpressure** solves.

**Backpressure** is the set of mechanisms that propagate capacity signals from **resource-constrained consumers** back toward **producers/callers**, keeping arrival velocity and pending work inside controllable bounds. When producers cannot be slowed cooperatively, systems must cap intake, bound queues, fail fast, or shed load deliberately.

The **"Backpressure"** lesson belongs to the **Availability design** chapter of the *Secure Design Principles* module. It connects load resilience with **least privilege, secure defaults, defense in depth, fail-secure handling**, trust-boundary mapping, attack-surface reduction, and pre-implementation architectural review.

> **Core principle:** whenever a dependency or resource pool reaches its safe limit, **stop accepting work that cannot finish within promised contracts**, and **never push unbounded pressure onto peer components**. Overload responses must be explicit, scoped by tenant/work class, and never weaken security controls.

## 1. Learning Outcomes

After this lesson, learners can:

1. Explain producers, consumers, queues, in-flight work, arrival rates, and processing capacity in backpressure systems.
2. Distinguish **backpressure**, rate limiting, throttling, admission control, load shedding, bounded concurrency, circuit breakers, bulkheads, and retry budgets.
3. Apply arrival-vs-service relationships and Little's Law to spot **unsustainable queues**.
4. Design bounded queues, in-flight caps, deadlines, rejection policies, and safe recovery.
5. Implement backpressure across REST, gRPC, streaming, brokers, event consumers, workers, and DB pools.
6. Design fairness, quotas, and resource budgets by tenant, workload, priority, and work cost.
7. Protect authentication, authorization, and emergency operations from **resource exhaustion** without adding bypasses.
8. Coordinate `429`/`503`, `Retry-After`, exponential backoff, jitter, idempotency, and async states.
9. Structure observability, capacity tests, fault injection, negative tests, and a backpressure ADR.
10. Recognize boundaries: backpressure never replaces authentication, authorization, scaling capacity, or sound data design.

## 2. An Intuitive Model: Arrival Rate Exceeding Service Rate

Suppose an API receives work at mean rate \(\lambda\) requests/sec while workers complete work at rate \(\mu\) requests/sec. Whenever \(\lambda > \mu\) over a sustained stretch, waiting work grows:

\[
\frac{dQ}{dt} \approx \lambda(t) - \mu(t)
\]

Where \(Q\) is pending work count. This is an **approximate backlog model** during saturation, ignoring job abandonment, retries, variable job costs, or state-dependent throughput.

### Quantitative Example

- Arrival rate: **100 jobs/sec**.
- Sustained processing capacity: **80 jobs/sec**.
- Excess rate: **20 jobs/sec**.
- Remaining queue slots: **1,000 slots**.

If rates hold steady and each job takes one slot, the queue fills in roughly:

\[
T \approx \frac{1000}{100-80}=50\text{ seconds}
\]

Growing the queue from 1,000 to 100,000 slots merely **delays resource exhaustion**; it never increases \(\mu\). Worse, jobs waiting too long expire past deadlines or become useless, wasting capacity on work callers already abandoned.

### Illustration

```mermaid
flowchart LR
    P["Producer: 100 job/s"] --> A{Admission control}
    A -->|Accepted| Q[("Bounded queue <= 1,000 jobs")]
    A -->|Full / no budget| R["Reject / defer with explicit signal"]
    Q --> W["Workers: 80 job/s"]
    W --> D[("DB / downstream")]
    R -. Backpressure signal .-> P
```

**Secure systems require deterministic behavior when queues fill**, rather than waiting until memory runs out and processes crash.

## 3. How Backpressure Differs from a Large Queue

A queue absorbs brief spikes. Yet whenever producers continuously outpace consumers, queues solve nothing. Backpressure requires a **direct observable link between downstream capacity and upstream admission decisions**.

| Mechanism | Primary effect | If used alone |
|---|---|---|
| Bounded queue | Caps queued items | Does not specify whether to reject, block, or shed when full |
| Backpressure | Adjusts intake/work rate to remaining capacity | Requires signals and enforcement at every boundary |
| Rate limiting | Caps request velocity per policy | Ignores unequal per-request costs and downstream slowdowns |
| Throttling | Slows task execution or resource grants | Can just stretch latency unless total concurrency is capped |
| Admission control | Accepts or rejects **before** expensive execution | Needs capacity visibility and workload prioritization |
| Load shedding | Proactively rejects low-priority work under overload | Poor policies can drop critical tasks |
| Concurrency limiting | Caps active simultaneous operations | Fails to cap backlog if wait queues stay unbounded |
| Bulkhead | Isolates resources by dependency/tenant/class | Does not prevent overload inside one compartment |
| Circuit breaker | Halts calls to failing dependencies | Does not replace quotas, deadlines, or idempotency |
| Retry budget | Caps extra retry traffic | Does not regulate steady-state producer/consumer balance |

Techniques **reinforce one another**. Robust systems combine **admission caps, bounded concurrency, finite queues, overload signals, and coordinated retries**.

## 4. Backpressure Is a Feedback Loop, Not One Config Flag

Working backpressure requires four parts:

1. **Load sensors:** queue depth, in-flight count, wait time, DB pool utilization, worker saturation, memory/CPU, or downstream throttling rates.
2. **Decision point:** admission controller, broker consumer, scheduler, or producer throttle.
3. **Explicit signal:** stop granting credits, pause reads, shrink flow windows, return `429`/`503`, emit retry guidance, or reject jobs.
4. **Producer reaction:** bounded wait, rate reduction, budgeted/jittered retries, or clear overload UX.

When producers **ignore signals**—such as malicious clients flooding 100,000 requests/sec—receivers still need **rate limits, network controls, and load shedding** to protect themselves.

### Three Signal Patterns

| Pattern | Example | Considerations |
|---|---|---|
| **Pull / credit-based** | Consumer requests up to N items; producer sends only against credits | Credits must map to real resources and replenish only on completion |
| **Blocking bounded buffer** | Producer blocks while queue is full | Waits need deadlines/cancellation; never block an event loop endlessly |
| **Explicit rejection** | HTTP `429`/`503`, rejected enqueue | Callers must understand zero jobs were admitted per contract |

Architectures often blend all three across layers.

## 5. Little's Law and Queueing Latency

In **stable, near-steady-state** systems, Little's Law links mean work in system \(L\), mean completion throughput \(\lambda_e\), and mean residence time \(W\):

\[
L=\lambda_e W
\]

Here \(\lambda_e\) is **effective completed throughput** at steady state; never plug raw arrival rates into this formula while queues grow unboundedly.

Example:

- Stable throughput: 50 requests/sec.
- Mean time from admission to completion: 2 seconds.
- Mean items inside the system: roughly 100.

\[
L = 50 \times 2 = 100
\]

### Three Key Takeaways

1. **Backlog drives latency**: growing queue length at constant throughput directly inflates wait time.
2. **Averages hide tail latency**: p95/p99 waits jump sharply long before averages look alarming.
3. **Jobs carry unequal costs**: a full-tenant export and a metadata lookup should not cost the exact same "one admission unit" when CPU, RAM, and DB I/O diverge sharply.

Larger queues never deliver higher availability by themselves. **Unbounded queues turn short spikes into prolonged memory exhaustion.**

## 6. Essential Fields in a Backpressure Policy

Express policies explicitly:

| Property | Illustrative value | Design question |
|---|---|---|
| `maxInFlight` | 64 HTTP operations | Do 64 concurrent tasks actually protect DB and CPU? |
| `maxWaiting` | 128 requests | How long until waiting requests miss their deadline? |
| `maxQueueDepth` | 1,000 durable jobs | Does queue count items only or also weighted cost? |
| `perTenantConcurrency` | 8 jobs | Do specific tenants carry different contractual tiers? |
| `perTenantRetryBudget` | 20 retries/minute | Does it block a single tenant from spawning a retry storm? |
| `admissionDeadlineMs` | 50 ms | Is immediate rejection cleaner than waiting? |
| `maxExecutionMs` | By job class | Can workloads cancel cleanly, or do they need async states? |
| `maxPayloadBytes` | By endpoint | Are oversized bodies blocked before buffering/parsing? |
| `overloadResponse` | `429` or `503` | Is failure semantics accurate without promising acceptance? |
| `fallbackMode` | Read-only degraded | Are authentication and authorization preserved? |

**All numbers above are hypothetical discussion aids**, not safe defaults. Derive queue caps, limits, and deadlines from load tests, SLOs, workload profiles, and dependency ceilings.

## 7. Drawing the Line Between "Accepted" and "Not Accepted"

This is a critical **data-integrity** boundary.

Async job APIs typically return:

- `202 Accepted`: **operation durably accepted per contract**, backed by persistent state and status tracking.
- `429 Too Many Requests`: caller/tenant exceeded configured rate/quota/usage policy.
- `503 Service Unavailable`: service overloaded or dependency unavailable temporarily.
- `400/401/403/409`: invalid input, unauthenticated, unauthorized, or business conflict — **never rewrite these into `429` to obscure permission errors**.

### Rules for `202`

Emit `202` only after **durable proof** the operation was persisted—e.g., committed to a trusted job store or a durable broker matching contractual guarantees.

```text
Client -> API
  authenticate + validate + authorize + admission
  -> commit trusted job/operation
  -> return 202 + operationId

Worker proceeds from durable state
  -> claim + execute + state update
```

### Anti-Pattern

```ts
// INTENTIONALLY BROKEN: returns 202 before durable persistence.
res.status(202).json({ status: "queued" });
inMemoryQueue.push(job); // Process crashes => job lost silently.
```

If capacity reservation or durable commit failed, **never promise acceptance**. A false `202` stops clients from retrying while the work vanished.

### Separating "Rejected" from "Unknown State"

Returning `503` before creating side effects lets the server state the request **was not accepted** when architecture enforces that guarantee. Yet if a timeout occurs **after enqueueing or calling a provider**, state becomes **`UNKNOWN`**; never tell clients to spawn a brand-new operation without idempotency.

## 8. Admission Before Expensive Work

If admission rejects for lack of quota *after* running a massive query and buffering a 2 GB upload, admission failed to guard resources early enough.

### Reference Defense Ordering

```text
Network edge:
  connection limits, request/body header limits
    ↓
Cheap structural validation + trusted identity if necessary
    ↓
Authentication / required authorization checks
    ↓
Estimate cost / tenant-workload admission
    ↓
Reserve bounded capacity
    ↓
Expensive parsing, DB query, remote calls, job execution
    ↓
Commit outcome; release reserved capacity
```

Exact placement depends on the threat model: authentication/policy checks themselves can be expensive. Therefore **protect authentication and authorization dependencies with their own capacity and input bounds**. Never skip authentication just to reach admission faster.

### Operations to Gate Early

- Buffering huge uploads into RAM.
- Parsing JSON/XML with unbounded depth or length.
- Running unconstrained regexes or heavy search queries.
- Opening a DB connection per request before checking quotas.
- Calling providers with high-privilege tokens for requests bound to fail admission.
- Enqueueing unverified jobs and deferring permission checks to workers.

**Deny by default and backpressure never conflict**: when permissions for a sensitive action are unproven, reject; when capacity runs short, never "skip authorization to shrink the backlog."

## 9. Bounded Queues and Memory Limits

Bounded in-memory queues work for ephemeral tasks **allowed to vanish on restart** with no durable commitment. Payments, exports, and committed emails require durable guarantees matching their contract.

### Three Queue Architectures

| Queue style | Strengths | Limitations |
|---|---|---|
| In-memory bounded | Low latency, simple, easy RAM cap | State lost on restart; limits per replica only |
| Durable broker | Handles backlogs, redelivery, producer/consumer decoupling | Needs retention, quotas, worker semantics, duplicate guards |
| DB-backed jobs | Shares business transactions, easy state visibility | Needs indexing, admission, claim/lease, and DB-load bounds |

### Even a Bounded-Count Queue Can Overload

Capping at **1,000 jobs** does not stabilize RAM if each job holds a 10 MB payload. Bound:

- Job count.
- Total bytes (or estimated memory footprint).
- Max wait time / TTL.
- Per-tenant queued jobs.
- Concurrent active tasks.
- Payload length and output size.
- Per-dependency concurrency.
- Enqueue/dequeue rates across tiers.

**Never stuff full requests or customer profiles into queue messages just for easy retries.** Carry job IDs, task types, and scoped references; fetch sensitive records under authorization at execution time.

## 10. Concurrency Limits vs. Queue Limits

Suppose a worker pool has 16 execution slots and a queue cap of 1,000 pending items. Even though active workers never exceed 16, tail items wait past their deadlines.

**Concurrency** bounds active execution resources; **queue length / queue age** bounds waiting duration and backlog memory.

### Worker Pool Model

```mermaid
flowchart TD
    C[HTTP / scheduler producers] --> A{Quota + deadline + admission}
    A -->|Accepted| Q[Bounded waiting queue]
    A -->|Rejected| R[429 / 503 / explicit defer]
    Q --> W[Concurrency semaphore: 16 slots]
    W --> DB[(DB pool)]
    W --> V[External provider]
    DB --> W
    V --> W
    W --> DONE[Commit result and release slot]
```

### Bound the True Bottleneck

If 16 workers each open **10 DB connections**, the DB still saturates. Size concurrency around physical limits:

- DB connection counts and hold durations.
- CPU-bound worker capacity.
- Mean and p99 RAM per job.
- File descriptors, sockets, and network bandwidth.
- Provider quotas and request rates.
- Downstream latency curves near saturation.

One coarse API limit cannot substitute for **per-dependency and per-workload bounds**.

## 11. Node.js/TypeScript: Semaphore Without an Unbounded Queue

Simple single-process illustration:

```ts
type Permit = { release(): void };

class SaturationError extends Error {
  constructor() {
    super("CAPACITY_EXHAUSTED");
  }
}

class BoundedSemaphore {
  private active = 0;
  private readonly maxActive: number;

  constructor(maxActive: number) {
    if (!Number.isSafeInteger(maxActive) || maxActive < 1) {
      throw new Error("INVALID_CAPACITY");
    }
    this.maxActive = maxActive;
  }

  tryAcquire(): Permit | null {
    if (this.active >= this.maxActive) return null;

    this.active += 1;
    let released = false;
    return {
      release: () => {
        if (released) return;
        released = true;
        this.active -= 1;
      }
    };
  }

  get inFlight(): number {
    return this.active;
  }
}

const dbTaskSlots = new BoundedSemaphore(16);

async function runDbIntensiveOperation<T>(
  task: () => Promise<T>
): Promise<T> {
  const permit = dbTaskSlots.tryAcquire();
  if (!permit) throw new SaturationError();

  try {
    return await task();
  } finally {
    permit.release();
  }
}
```

### What This Example Gets Right

- Accumulates zero unbounded wait lists of pending promises in RAM.
- When slots run out, **fails fast** instead of queueing silently.
- Uses `finally` so permits release on both resolve and throw.
- Makes each permit release idempotent (at most once).

### What This Example Does NOT Solve

- Limits apply strictly within **one process/replica**, not cluster-wide.
- Hung tasks never releasing permits need deadlines, cancellation, and operational recovery.
- If requests time out while tasks keep running, capacity is not actually freed yet.
- Lacks per-tenant quotas, queues, fairness, durable jobs, and distributed coordination.
- Does not guarantee the DB pool/server shares matching ceilings.
- Does not replace operation authn/authz.

**Never rely on an in-memory semaphore to back `202` job commitments.** Process crashes wipe unpersisted jobs.

## 12. HTTP Backpressure: `429`, `503`, and `Retry-After`

HTTP servers emit explicit signals letting clients know capacity is exhausted.

### Key Distinctions

| Status | Illustrative scenario | Meaning to caller |
|---|---|---|
| `429 Too Many Requests` | Tenant/user exceeded configured quota/rate | Slow down/wait or retry per policy |
| `503 Service Unavailable` | Dependency/instance/cluster temporarily overloaded | Do not expect immediate service; bounded retries |
| `202 Accepted` | Operation durably persisted for async handling | Poll `operationId`; do not submit a new intent |
| `409 Conflict` | Same idempotency key with differing payload or business conflict | Do not blindly retry same payload forever |
| `401`/`403` | Unauthenticated / unauthorized | Never fall back to privileged routes to retry |
| `413 Content Too Large` | Request body exceeds cap | Fix request; do not resend unchanged body |

No single `429`/`503` mapping rules every platform; **publish your overload contract explicitly**. Crucially, when an accepted operation's response drops, clients must query status or reuse idempotency rather than launching duplicate intents.

### Response Example

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 5

{
  "type": "about:blank",
  "title": "Too Many Requests",
  "status": 429,
  "detail": "Workload capacity is temporarily unavailable",
  "retryable": true
}
```

`Retry-After: 5` illustrates **5 seconds**; standard HTTP also permits an HTTP-date. Clients must pair it with **their own deadlines, retry budgets, jitter, and idempotency**—never blocking blindly forever if `Retry-After` exceeds allowed wait.

### Never Leak Internal Details Under Overload

Overload responses must omit peer customer names, peer tenant volumes, internal DB addresses, stack traces, and tokens. Keep SRE diagnostics in access-controlled logs/metrics, not public error bodies.

## 13. Clients Must Cooperate Too: Bounded Retries and Jitter

Server-side controls cover only half the loop if clients spin-retry immediately on `429`.

### Conceptual Retry Policy

\[
B_k=\min(B_{\max},B_0\,2^k),\quad
D_k\sim \operatorname{Uniform}(0,B_k)
\]

Where \(B_0\) is base backoff, \(B_{\max}\) is the ceiling, and \(D_k\) is jittered delay.

Enforce:

1. Retry only **transient faults** on operations with safe retry contracts.
2. Enforce **max attempts** and an **overall deadline**.
3. Honor valid `Retry-After` hints without exceeding deadlines.
4. Bound total traffic via **retry budgets** so retries never overwhelm recovering downstreams.
5. Keep a **stable idempotency key** whenever mutations may have executed.
6. Never escalate to higher-privilege tokens on `403`/timeouts.
7. Stop upon valid cancellation or confirmed final business outcome.

### Multi-Layer Retry Amplification

If client, Gateway, service, and SDK each attempt 3 tries against a failing downstream, nested retries can hit:

\[
3^4=81
\]

Idempotency stops duplicate charges, yet **81 requests still burn CPU, sockets, and provider quotas**. Assign retry ownership to one well-placed layer and disable stacked retries in intermediate gateways/SDKs per operation class.

## 14. Deadlines and Cancellation Under Backpressure

A request sitting 30 seconds in a queue despite a 2-second client deadline wastes work for zero user value.

### Deadline Rules

- Compute an **end-to-end budget** from arrival/creation.
- Account for authentication, authorization, queue wait, execution, and response serialization.
- Check **remaining deadline** both before enqueueing and before starting execution.
- Use **distinct expiry and cancellation states** for async jobs instead of HTTP socket timeouts.
- Never allow callers to submit infinite deadlines to pin capacity.
- Enforce maximum wait limits on every bounded blocking queue.

### Cancellation Has Two Distinct Meanings

| Action | What it guarantees | What it does NOT guarantee |
|---|---|---|
| Client closes HTTP socket | Caller stopped waiting for response | DB/provider stopped or rolled back |
| Worker sees cancellation flag | Shutdown requested per policy | External side effects were undone |
| Operation enters `CANCELLED` via guard | State machine accepted cancellation | Prior files, emails, or payments vanished |

**Under overload, never blindly `kill` workers mid-irreversible-side-effect and report failure.** Record `UNKNOWN`/reconcile or finish cleanly under durable state tracking.

## 15. Database Connection Pools: Hidden Queues

An app may advertise a tiny API queue while thousands of requests pile up behind the **DB connection pool**. Full pools pin memory, HTTP sockets, and locks, triggering timeouts and retries.

### Multi-Tier Pool Controls

- Cap in-flight operations before borrowing DB connections.
- Size pools against replica counts and real DB server limits.
- Configure **connection acquisition timeouts**.
- Keep transactions short; avoid calling external providers inside open DB transactions whenever possible.
- Bound query complexity, page sizes, and result sets.
- Enforce deadlines and query cancellation/timeouts.
- Separate interactive reads/writes from heavy batch/export paths where needed.
- Monitor **pool wait time, active/idle connections, timeouts, lock waits, and DB CPU/I/O**.

### Connection Multiplication Math

If each replica opens a 40-connection pool and autoscaling hits 20 replicas:

\[
40\times20=800\text{ max connections from app}
\]

If the DB handles only 200 active connections well, scaling the API **accelerates database collapse**. Scaling frontend \(\lambda\) does not scale downstream \(\mu\).

### Protecting Authorization Dependencies

If an API requires a policy DB/PDP whose pool is drained by export jobs, permissions become unverifiable. Safe behavior **halts mutations needing `PERMIT`** while bulkheads/reserved capacity keep security checks running.

## 16. Streaming Backpressure: Pull, Push, and Flow Control

In streaming pipelines, producers can emit events/bytes faster than consumers process them. Buffering entire streams in RAM causes OOMs.

### Models

**Pull-based:** consumers request the next batch only when ready.

**Credit/window-based:** receivers grant byte/message credits; producers pause once credits run out.

**Bounded buffer:** fixed-size staging queue blocks or rejects producers when full.

**Drop policy:** non-critical telemetry may drop oldest/newest samples when full per policy. **Never apply arbitrarily to transactions, mandatory security audits, or financial events.**

### Flow-Control Layer Boundaries

| Mechanism | Scope | What it does NOT solve |
|---|---|---|
| TCP flow control | Bytes on one socket | Access rights and business job cost |
| HTTP/2 stream/connection flow control | Data frames on streams/connections | Deep backend job queues |
| Reactive Streams `request(n)` | Item demand inside stream contract | External HTTP gateway floods |
| Node.js stream backpressure | In-process read/write buffers | Multi-replica retry storms or cross-tenant fairness |
| Broker credits/prefetch | In-flight messages per consumer/channel | Off-broker side-effect runtime |
| Application admission | Business tasks/tenants/dependencies | Network protection against massive volumetric floods |

**Transport flow control does not equal end-to-end business backpressure.** A receiver can pause socket reads while still sitting on millions of already-queued jobs.

## 17. Node.js Streams: Honoring `write()` Signals

In Node.js Writable streams, `write(chunk)` returns `false` once internal buffers cross highWaterMark. Producers should await `drain` or use `stream.pipeline`/`pipe` for runtime-managed backpressure.

### Pseudocode

```ts
// Illustrative producer; not full production implementation.
// Requires error handling, cancellation, timeouts, and total byte caps.
import { once } from "node:events";
import type { Writable } from "node:stream";

async function writeChunks(
  writable: Writable,
  source: AsyncIterable<Buffer>
): Promise<void> {
  for await (const chunk of source) {
    if (!writable.write(chunk)) {
      // Real pipelines must handle error/close/cancellation while awaiting drain.
      await once(writable, "drain");
    }
  }
  writable.end();
}
```

### Why Stop Writing on `false`?

Ignoring `false` against slow consumers buffers unbounded chunks in RAM, driving GC pauses and OOM kills. Use `stream.pipeline` in production so error propagation and cancellation stay clean.

### Never Leak Unauthorized Data Over Long Streams

Streams serving private data require:

- Authorization at stream setup per contract.
- Resource, tenant/field, and byte-size limits.
- Idle and total deadlines.
- Policy rules if permissions revoke mid-stream.
- Version checks before resuming across partial transfers.
- Never falling back to public objects or long-lived URLs under overload.

## 18. gRPC and HTTP/2: Deadlines, Statuses, and Stream Credits

gRPC typically runs over HTTP/2 with transport flow control. Still, a single RPC can trigger **costly business work**, requiring application-level admission.

### Design Checklist

1. Set RPC deadlines and propagate reduced remaining budgets downstream.
2. Bound concurrent RPCs, message counts, message sizes, and in-flight work.
3. Ensure server streams do not emit messages faster than clients drain them.
4. On server overload, return meaningful codes (`RESOURCE_EXHAUSTED` or `UNAVAILABLE` per contract), never `PERMISSION_DENIED` to mask quotas.
5. Align retry policies with idempotency; gRPC retries can replay calls under configured statuses.
6. For client streaming, handle cancellations and partial inputs: which effects committed before stream abort?
7. Never equate an authenticated channel with blanket permission across RPCs; validate objects, tenants, and actions.

### Unidirectional Streaming Does Not Mean Instant Processing

Receivers buffer incoming bytes before business execution. When worker queues fill, enforce **application-level admission signals** and explicit operation states rather than merely stalling socket reads.

## 19. Message Brokers: Prefetch, In-Flight, and Consumer Lag

Brokers decouple producers and consumers yet accumulate backlogs whenever publish rates beat total processing throughput.

### Broker-Specific Controls

- **RabbitMQ:** consumer prefetch bounds unacked deliveries within scope; check channel/consumer settings and ack semantics.
- **Kafka:** tune poll intervals, pause/resume partitions, max records/bytes per poll, and worker concurrency; consumer lag reflects backlog, not necessarily RAM usage.
- **SQS:** bound in-flight messages, consumer concurrency, visibility timeouts, retry policies, and DLQs; follow provider semantics closely.
- **Streaming engines:** demand/credits, windows, checkpoints, and watermarks per engine model.

No magic `prefetch=10` fits every broker. **Match bounds to actual execution times and ack/commit semantics.**

### Hazards of Excessive Consumer Prefetch

A consumer pulling 10,000 messages while running only 10 concurrently:

- Pins thousands of messages in consumer RAM.
- Lets visibility/leases expire while messages sit idle internally.
- Starves sibling consumers of work.
- Spikes retries/redeliveries without raising real throughput.
- Blocks small tenants' jobs behind another tenant's huge batch.

Bounding prefetch/in-flight counts and hold times helps, yet **producer-side quotas** remain necessary to keep the broker itself from growing unboundedly.

## 20. Acks, Redelivery, and Side Effects: Backpressure Must Preserve Integrity

Workers must never "shrink backlogs" by ACKing messages immediately on receipt; crashing post-ACK loses work silently.

```ts
// INTENTIONALLY BROKEN: ACKing early to make broker queues look shorter.
async function handle(message: BrokerMessage) {
  await broker.ack(message);
  await chargePayment(message.payload);
}
```

Conversely, crashing after charging yet before ACKing triggers redelivery and double charges. Pair ack policies with **idempotency and durable operation state**.

### Safer Worker Flow

```mermaid
sequenceDiagram
    participant B as Broker
    participant W as Worker
    participant J as Job Store
    participant E as External Provider
    B->>W: Deliver jobId J1
    W->>J: Claim J1 atomically + verify scope
    J-->>W: Lease / trusted operation
    W->>E: Execute with stable idempotency key
    E--xW: Timeout after effect may have happened
    W->>J: Record UNKNOWN / reconcile state
    W-->>B: Ack or retry per job contract
    Note over W,J: Zero fake success acks; zero blind duplicates
```

**A long-queued message is not an eternal blank check.** Policies, grants, and resources change while waiting; workers must recheck or use approved scoped durable grants.

## 21. Overload Patterns: Not All Overloads Look Alike

| Cause | Typical symptoms | Controls to consider |
|---|---|---|
| Short burst | Queue spikes then drains; throughput steady | Bounded queue, burst budget |
| Sustained demand > capacity | Queue age and timeouts climb continuously | Admission reject, capacity planning, quotas |
| Slow dependency | In-flight rises, pool waits grow, tail latency spikes | Dependency bulkheads, deadlines, breakers |
| Heavyweight messages | Few jobs pin slots long, RAM climbs | Weighted admission, class queues, size caps |
| Retry storm | Attempts/operation rise, `429`/`503` loops | Retry budgets, jitter, clear retry owner |
| Single noisy tenant | Peer tenants see latency/timeouts | Per-tenant fairness, weighted quotas |
| Slow stream reader | Buffer memory/GC climbs | Stream flow control, idle deadlines |
| Slowloris/connection hoarding | Many sockets stuck reading headers/bodies | Edge connection/header/body caps |
| Unbounded fan-out | One request spawns hundreds of calls | Fan-out caps, aggregate budgets |
| Batch crowding interactive | Dashboards stall during exports | Priority isolation / bulkheads |
| Shared control-plane saturation | Authz, admin, health checks stall | Reserved critical capacity, isolated queues |
| Hard downstream outage | High error rates, breakers `OPEN` | Shed/degrade/halt retries; never fail open |

**Never react to every overload by blindly autoscaling.** If the bottleneck is DB locks, external rate limits, or pool limits, adding API workers makes outages worse.

## 22. Per-Tenant Backpressure: Fairness and Blast Radius

In multi-tenant SaaS, one tenant may enqueue 50,000 exports while another simply reads a few invoices. Sharing a single FIFO queue and flat pools lets the heavy tenant bury peer requests behind hours of backlog.

### Three Quota Tiers to Combine

- **Global capacity:** total CPU, memory, worker slots, DB/remote calls.
- **Per-tenant budget:** in-flight work, queued jobs, request rates, compute cost, or bytes.
- **Per-action/class:** dedicated policies for exports, payments, login, security audits, and bulk imports.

### Pricing Work by Cost Instead of Flat Request Counts

`GET /health` and a million-row export cost vastly different resources. Model `workUnits` from weighted inputs:

```text
workUnits =
  baseCost(action)
  + estimatedRows * rowWeight
  + estimatedBytes * ioWeight
  + expectedExternalCalls * dependencyWeight
```

This is a **preliminary admission model**, not a universal formula. Calibrate weights against telemetry, bound inputs, and never trust client-supplied `estimatedCost=0`.

### Fairness Techniques

- Round-robin or weighted fair queueing across tenants or workload classes.
- Per-tenant concurrency caps.
- Minimum reserved capacity for critical classes when starvation threatens.
- Global caps protecting shared resources.
- Explicit deadline/priority aging to avoid permanent starvation.

**Fairness never requires identical quotas for every tenant.** Tiers and contracts vary, yet no single tenant may monopolize shared security or control-plane resources.

## 23. Fair Queueing and Prioritization Without Starvation

A single global FIFO queue is simple, yet huge jobs at the head stall short jobs behind them. Multi-tenant systems suffer directly when one customer degrades peers.

### Scheduling Strategies

| Policy | Best fit | Risks |
|---|---|---|
| Shared FIFO | Uniform jobs, low traffic | Head-of-line blocking, one tenant dominates |
| Per-tenant round-robin | Roughly equal processing turns | Ignores unequal per-job resource cost |
| Weighted fair / deficit scheduling | Differing tiers and work-unit costs | Higher complexity; must stop cost spoofing |
| Priority queue | Separating critical vs. best-effort | Lower priorities risk starvation |
| Dedicated queues/worker pools | Isolating disparate risk classes | Higher overhead; idle pool capacity stranded |

Real systems often pair a **reserved critical pool** with a separate best-effort pool. Never let user CSV exports starve token verification, security audits, or transaction recovery.

### Priority Inversion and Starvation

**Priority inversion** occurs when a high-priority task blocks on a resource held by a low-priority task—for instance, access-control workers waiting on a DB connection held by batch analytics.

Address via:

- Capping lock/connection hold duration per job.
- Dedicated pools or reserved capacity for critical operations.
- Job deadlines and batch chunking.
- Aging/weights so lower-priority work never starves indefinitely.
- Rejecting new jobs once a class hits capacity.
- Guarding against self-inflicted DoS from buggy high-priority jobs.

**High priority never waives authentication, authorization, or quotas.** Callers must never inject `priority=CRITICAL` into payloads to seize privileged slots.

## 24. Separating Data Plane and Control Plane Under Overload

Many platforms run everything on one shared cluster/queue:

- Normal business reads/writes.
- Migrations or batch analytics.
- Configuration management and recovery.
- Credential issuance/revocation.
- Authentication, policy checks, and audits.
- Health checks, liveness/readiness probes, and control-plane traffic.

Without isolation, request floods **block operators from mitigating or recovering** during an incident.

### Compartmentalized Design

```mermaid
flowchart TD
    N[Normal user traffic] --> EN[Edge and admission policy]
    EN --> P1[User data plane pool]
    B[Bulk exports] --> EB[Cost-aware admission]
    EB --> P2[Batch pool / queue]
    ADM[Verified control-plane operator] --> EC[Separate privileged admission]
    EC --> P3[Control-plane capacity]
    P1 --> D[(Shared DB with scoped budgets)]
    P2 --> D
    P3 --> C[(Critical control resources)]
```

### Protect Critical Paths Without Creating Bypasses

- Separate admin/control-plane access paths and privileges.
- Reserve bounded, monitored capacity—never unlimited.
- Require MFA/approvals/SoD on sensitive admin actions where appropriate.
- Prevent regular user APIs from routing into privileged queues or picking workload classes.
- Under control-plane overload, **never drop policy or default `ALLOW`**.
- Keep emergency controls to throttle producers, pause consumers, or shed load, strictly restricted to authorized operators.

**Recoverability is an availability requirement.** Designs that handle steady traffic yet sever operator control during overload cannot recover safely.

## 25. Bounding Fan-Out: One Request Can Multiply Work

A single API call can trigger dozens of downstream operations:

```text
GET /dashboard
  -> 6 database queries
  -> 10 cache lookups
  -> 4 provider calls
  -> 1 analytics query
  -> 1 audit event
```

At 200 requests/sec, downstreams absorb thousands of calls/sec. **Gateway request limits do not automatically bound deep fan-out.**

### "Fan-Out Amplification" Hazard

An endpoint accepting 10,000 IDs and firing 10,000 simultaneous promises:

```ts
// INTENTIONALLY UNSAFE.
const responses = await Promise.all(
  request.documentIds.map(id => remoteService.fetchDocument(id))
);
```

Even a single request can exhaust sockets, DB connections, and remote quotas.

### Design Controls

1. Cap input IDs and byte counts.
2. Check object/tenant authorization prior to spending resources.
3. Weight admission cost by child operation count.
4. Cap **fan-out concurrency**.
5. Process in bounded chunks while checking remaining **deadlines** between chunks.
6. Propagate cancellation and budgets into child calls.
7. When dependencies fail/fill, halt retries and further fan-out.
8. For partial results, define explicit contracts on allowed missing fields; never infer `ALLOW` from unverified partials.

### Per-Dependency Semaphores

```ts
// Pseudocode: bound child calls instead of launching all promises at once.
async function fetchBatchScoped(
  actor: VerifiedActor,
  ids: readonly string[]
) {
  if (ids.length > 200) throw new InputLimitExceeded();
  await policy.requireBatchRead(actor, ids);

  const results = [];
  for (let i = 0; i < ids.length; i += 10) {
    const group = ids.slice(i, i + 10);
    // Also requires global per-dependency slots and deadlines.
    results.push(...await Promise.all(
      group.map(id => remoteService.fetchScoped(actor, id))
    ));
  }
  return results;
}
```

Chunking bounds only a single request. Concurrent requests still multiply, so enforce **shared dependency-layer limits** as well.

## 26. Cost-Based Work Admission: Moving Beyond "One Request = One Slot"

Exporting 5 million rows burns minutes of CPU/DB I/O, while fetching metadata takes 5 ms. Counting both as "1 job" fails to protect real capacity.

### Cost-Based Admission Controls

Apply per action:

- **Cost estimate:** row counts, time ranges, file counts, object counts, or max bytes.
- **Per-operation min/max cost:** prevent one request from burning unbounded budgets.
- **Global work budget:** ceiling on total active work units.
- **Per-tenant work budget:** stop shared-capacity hoarding.
- **Actual cost metering:** monitor and calibrate bad estimates.
- **Cancellation/timeouts:** abort tasks crossing limits where safe.

### Never Trust Client-Declared Cost

```json
{
  "tenantId": "tenant_B",
  "query": "EXPORT_ALL",
  "estimatedWorkUnits": 1,
  "priority": "CRITICAL"
}
```

Clients spoof tenants, priorities, and costs. Derive scope and roles from verified identity, inspect queries, bound parameters, and compute cost from trusted metadata.

**User-only quotas remain bypassable by spawning multiple accounts** unless account creation matches threat-model controls. Pair with tenant, workload, or upstream budgets rather than IP alone.

## 27. Durable Admission: Accepted Jobs Must Never Vanish Silently

For long-running jobs, admission typically persists a **job record** in a database. Ensure "check capacity" and "insert job" execute atomically across competing API replicas.

### Reference Schema

```sql
-- Illustrative PostgreSQL; adapt names/types to your domain.
CREATE TABLE tenant_job_budget (
  tenant_id uuid PRIMARY KEY,
  max_pending integer NOT NULL CHECK (max_pending >= 0),
  pending_count integer NOT NULL DEFAULT 0 CHECK (pending_count >= 0)
);

CREATE TABLE export_jobs (
  job_id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL,
  requested_by uuid NOT NULL,
  operation_key text NOT NULL,
  state text NOT NULL CHECK (
    state IN ('PENDING','CLAIMED','RUNNING','COMPLETED',
              'FAILED','CANCELLED')
  ),
  created_at timestamptz NOT NULL DEFAULT now(),
  expires_at timestamptz NOT NULL,
  UNIQUE (tenant_id, operation_key)
);
```

### Transaction Pseudocode

```text
BEGIN TRANSACTION

  Authenticate/authorize before entering transaction
  Check request fingerprint and existing operation semantics

  UPDATE tenant_job_budget
  SET pending_count = pending_count + 1
  WHERE tenant_id = trustedTenantId
    AND pending_count < max_pending
  RETURNING pending_count

  If 0 rows:
      ROLLBACK; return OVERLOADED / quota exhausted

  INSERT INTO export_jobs (...) VALUES (...)
      with trusted tenant, actor, idempotency key, scope
      and expiry

  INSERT INTO outbox_events (... jobId ...)
      if broker publication is needed

COMMIT

Return 202 + jobId only after commit
```

In production, handle **duplicate operations before incrementing counters** or roll back on unique conflict so retries never consume extra slots.

### Counter Pitfalls to Manage

- Worker crashes can leave `pending_count` stuck high.
- Timeouts/cancellations/running transitions must define exact slot-release moments.
- Pair counter decrements with conditional state transitions to prevent double-decrementing.
- Restores/replays must reconcile counters and job state.
- Hot-row contention on a single tenant row can become a DB bottleneck.
- Durable broker depth can diverge from DB `PENDING` counts during outbox lag.

**Counters alone are not authoritative without proper update/reconciliation protocols.** Prioritize preventing oversubscription while monitoring/repairing counter drift—never raising quotas infinitely on counter errors.

## 28. Safe Worker Claims and Capacity Release

Workers must claim jobs conditionally rather than blindly executing any received ID.

```sql
-- Simplified example; production needs lease owner/expiry and attempt budgets.
UPDATE export_jobs
SET state = 'CLAIMED'
WHERE job_id = $1
  AND tenant_id = $2
  AND state = 'PENDING'
  AND expires_at > NOW()
RETURNING job_id, tenant_id, requested_by;
```

If zero rows match, never force-claim or switch tenants.

### Job Lifecycle

```mermaid
stateDiagram-v2
    [*] --> ADMITTED: Durable acceptance
    ADMITTED --> PENDING: Enqueue / ready
    PENDING --> CLAIMED: Atomic claim
    CLAIMED --> RUNNING: Verify scope and start
    RUNNING --> COMPLETED: Commit result
    RUNNING --> FAILED: Verified terminal failure
    RUNNING --> UNKNOWN: External effect outcome unclear
    PENDING --> EXPIRED: Queue deadline passed
    CLAIMED --> RETRYABLE: Lease expires / recover
    RETRYABLE --> PENDING: Bounded retry
    PENDING --> CANCELLED: Authorized cancellation
```

**This is a conceptual diagram** and does not align 1:1 with the illustrative SQL enum above. Keep enums, transitions, leases, permissions, idempotency, and retention consistent in production rather than copying two samples blindly into migrations.

### When Should Slots Release?

Define whether `pending_count` tracks **`PENDING` only**, **all incomplete jobs**, or **queued work units**. Increment/decrement rules follow that choice, and a single job's completion/cancellation must **never decrement twice**.

### Backpressure Does Not Permit Dropping Promised Jobs

Under worker overload, never ACK and discard accepted jobs unless contracts explicitly allow loss. Move unprocessable work to monitored failure/recovery states consistent with prior `202` promises.

## 29. TypeScript API: Authentication, Admission, and Explicit States

Handler design showing contract boundaries rather than a full production framework:

```ts
type VerifiedActor = Readonly<{
  userId: string;
  tenantId: string;
}>;

type ExportRequest = Readonly<{
  reportId: string;
  idempotencyKey: string;
}>;

type AdmitResult =
  | { kind: "ACCEPTED"; jobId: string }
  | { kind: "ALREADY_ACCEPTED"; jobId: string }
  | { kind: "SATURATED"; retryAfterSeconds: number }
  | { kind: "CONFLICT" };

async function createExport(
  actor: VerifiedActor,
  cmd: ExportRequest
): Promise<AdmitResult> {
  const report = await reports.findWithinTenant({
    reportId: cmd.reportId,
    tenantId: actor.tenantId
  });
  if (!report) throw new ResourceUnavailable();

  await policy.require({
    actor,
    action: "report.export",
    resource: report
  });

  const intent = createImmutableExportIntent(report, actor);
  return durableAdmission.reserveIdempotently({
    tenantId: actor.tenantId,
    actorId: actor.userId,
    action: "report.export",
    key: cmd.idempotencyKey,
    intent,
    estimatedWorkUnits: estimateServerSideCost(report)
  });
}

async function httpHandler(req: Request, res: Response) {
  const actor = await requireVerifiedActor(req);
  const cmd = validateExportRequest(req.body);

  const result = await createExport(actor, cmd);
  switch (result.kind) {
    case "ACCEPTED":
    case "ALREADY_ACCEPTED":
      return res.status(202).json({
        operationId: result.jobId,
        statusUrl: "/exports/" + result.jobId
      });
    case "SATURATED":
      res.setHeader("Retry-After", String(result.retryAfterSeconds));
      return res.status(429).json({ code: "CAPACITY_EXHAUSTED" });
    case "CONFLICT":
      return res.status(409).json({ code: "IDEMPOTENCY_CONFLICT" });
  }
}
```

### Key Conditions

- Emit `ALREADY_ACCEPTED` only after verifying owner/tenant/action/fingerprint, **not key alone**.
- Derive `retryAfterSeconds` from valid policy without guaranteeing an open slot at that exact instant.
- `202` requires durable persistence; workers execute asynchronously.
- `GET /exports/{jobId}` must enforce job/output authorization rather than treating `jobId` as a secret capability.
- Never leak row counts, tenant names, or peer states in overload rejections.
- When PDP is unavailable, never call `reserveIdempotently` as though authorized.
- Child work must honor deadlines and quotas at execution time.
- Bound `workUnits` so cost calculation itself cannot become a DoS vector.

## 30. Backpressure with Idempotency and Retry-Safe Mutations

Backpressure routinely returns `429`/`503`, timeouts, or deferrals, prompting clients to retry mutations. Therefore **admission contracts and idempotency must be designed together**.

### States to Distinguish

| Server state | Client observation | Correct handling |
|---|---|---|
| Not admitted; rejected cleanly | `429/503` per contract | Bounded retry when eligible |
| Job committed; response lost | Timeout | Query by operation/idempotency key; zero new jobs |
| External side effect running | Proxy timeout/`503` | `UNKNOWN/PENDING`; reconcile rather than blind-retrying effect |
| Completed; response lost | Timeout | Return permitted cached outcome of original operation |
| Same key, different action/payload | `409` or appropriate error | Reject; never auto-swap keys |
| Grant revoked while waiting | Durable job exists | Recheck/scoped grant at execution; never widen access |

### Idempotency Keys Are Not Eternal Admission Tickets

Namespace idempotency keys by tenant/actor/action/resource and command fingerprint; they never bypass quotas, authorization, or tenant isolation. Handle replays past key expiry cleanly to uphold payment/refund invariants.

**Never cite "overload" to waive amount, permission, inventory, or merchant-account checks.** Capacity and integrity are independent invariants.

## 31. Circuit Breakers, Bulkheads, and Controlled Degradation

Slow or failing dependencies pin in-flight work longer, saturating neighboring paths.

### Circuit Breakers

```text
CLOSED:
  Calls proceed normally within bounds.

OPEN:
  Fail fast / skip calls to failing dependency per policy.

HALF_OPEN:
  Admit bounded probe calls to check recovery.
```

Scope breaker metrics per dependency/operation; avoid letting tenant A's errors trip a global breaker across unrelated functions if isolatable.

### Bulkheads

Dedicate pools or semaphores to:

- Authentication/PDP.
- Payment providers.
- Read-only product catalogs.
- Batch report exports.
- Outbound notifications.

A sluggish notification provider must never drain connections needed by payments or authorization.

### Graceful Degradation

Where product contracts permit:

- Reject new exports while still allowing status lookups for existing jobs.
- Serve verified public cached data.
- Reduce dashboard granularity or defer analytics.
- Pause low-priority batch jobs to protect critical paths.

**Never degrade by skipping authentication, dropping tenant checks, serving another user's private cache, or falling back to admin credentials.** An insecure fallback is worse than `503`.

## 32. Security Dependencies Need Their Own Backpressure

Authentication, authorization, KMS/secrets, audits, and policy engines consume resources. Request floods targeting them can block **legitimate users from passing permission checks**.

### Protective Layers to Consider

- Edge protection: connection/rate/body bounds ahead of costly verification.
- Login/password/OTP rate controls avoiding username enumeration.
- Bounded concurrency toward IdP/PDP/KMS to prevent self-inflicted overload.
- Scoped permission caching keyed by **principal/action/resource/tenant/policy version** with explicit TTLs and revocation rules where safe.
- Reserved capacity for credential revocation, incident response, and authorized control actions.
- Isolated durable queues for mandatory audits.
- Never log raw secrets/tokens or drop mandatory security events silently under load.

### When the PDP Times Out

For actions requiring `PERMIT`, `INDETERMINATE` or timeouts must **never execute**. Return transient errors and bound authz retries—never `catch { return true }`.

### When the Audit Sink Overloads

Asynchronous durable audit buffering with bounded backlogs and approved fallbacks works for some designs. For actions requiring synchronous/pre-execution audit guarantees, **block or throttle the action** when evidence cannot be preserved—never silently drop logs.

Audit availability and legal requirements vary by operation; define exact contracts rather than assuming every endpoint stops when logging slows.

## 33. DDoS/Abuse: Backpressure Is One Layer, Not the Entire Defense

Adversaries can overwhelm capacity via:

- High volumes of HTTP requests with valid or forged tokens.
- Thousands of slow-header/slow-body sockets.
- Pathological JSON/XML or regexes.
- Unbounded search filters/sorts triggering full DB scans.
- Millions of un-quotaed queue messages.
- Tasks fanning out thousands of provider calls.
- Self-amplifying HTTP/worker retry loops.
- Sybil accounts rotating identities to dodge per-user limits.

### Defense in Depth

1. Edge/WAF/DDoS mitigation, connection caps, and network ACLs.
2. Authentication and abuse detection without privileged backdoors.
3. Header/body size and parser bounds.
4. Cost-aware admission and tenant/workload quotas.
5. Bounded queues, in-flight semaphores, timeouts, and deadlines.
6. Bulkheads by dependency and criticality class.
7. Retry budgets, circuit breakers, and graceful degradation.
8. IAM/DB/worker isolation so one compromised workload cannot take over infrastructure.
9. Telemetry and incident runbooks to throttle producers or pause job classes.
10. Capacity planning and load testing for expected peaks.

### Never Limit Solely by IP

Legitimate offices share NAT IPs while attackers rotate IPs. Combine network origin, verified identity, tenant, action, token class, and cost; **never trust raw client IP headers** outside verified proxy chains.

## 34. Adaptive Backpressure: Thresholds, Hysteresis, and Reliable Signals

Static caps are easy to reason about yet struggle when dependency capacity shifts. Adaptive schemes adjust admission using latency, queue age, active slots, or downstream error signals.

### High/Low Watermark Example

```text
Queue capacity = 1,000

If queue depth >= 800:
  throttle/close admission for best-effort jobs.

Once queue depth <= 400:
  gradually reopen best-effort admission.

Critical class:
  keeps its own bounded quota and guards; never unlimited.
```

**High/low watermarks** create hysteresis, preventing rapid flapping around a single threshold.

### Never Watch CPU Alone

A service at 30% CPU can still be critically overloaded by:

- DB lock waits.
- Connection pool queues.
- External API quota exhaustion.
- Rising I/O latency.
- High consumer lag / queue age.
- GC pauses and memory pressure.
- Stalled threads/async tasks.

Drive admission off **real bottlenecks**, not one metric. Rapidly oscillating adaptive loops can destabilize traffic or open capacity right as downstreams struggle.

### Limits of Adaptive Controls

- Never "learn" looser limits by letting unauthorized traffic through.
- Never base control signals on attacker-spoofable metrics.
- Enforce min/max bounds, rate-of-change limits, and controlled manual overrides.
- Test across bursts and recovery to eliminate flapping.
- Scope signals per dependency/tenant/class so one noisy class does not break everything.

## 35. Observability: Measuring Backlogs, Latency, and Goodput

Measure **useful completed work**, not just admitted request counts.

### Essential Metrics

| Metric | Purpose |
|---|---|
| Accepted request/job rate | Real admission velocity |
| Completed goodput | Valid tasks finishing per second |
| Rejected/shed rate by reason | Tracks active backpressure enforcement |
| Queue depth | Waiting work count |
| **Queue age p50/p95/p99** | How long items wait vs. TTL |
| In-flight per dependency | Occupied downstream slots |
| Pool wait time | Hidden queues inside DB/HTTP pools |
| Tail latency p95/p99 | User-experienced latency |
| Expired/cancelled job rate | Work admitted yet wasted |
| Attempts per operation | Detects retry amplification |
| Retry budget utilization | Share of traffic consumed by retries |
| Per-tenant accepted/denied share | Fairness and top consumers |
| CPU/RAM/FD/network/I/O saturation | Identifies physical bottlenecks |
| Outbox/inbox lag | Tracks async processing debt |
| Critical workflow error rate | Confirms critical paths stay protected |
| Invariant/reconciliation violations | Confirms availability never broke integrity |

### "100% Accepted" Is Often a Warning Sign

If an API accepts every request yet 70% expire in queues or vanish on restarts, **high acceptance hides an outage**.

**Goodput** counts tasks finishing accurately inside useful deadlines. Under overload, shedding excess early keeps goodput and UX higher than letting every request stall to timeout.

### Cardinality and Log Hygiene

Per-tenant metrics risk high cardinality. Put tiers/workload classes on shared dashboards and keep trace/tenant references inside access-controlled audit/log stores. Never put raw emails, tokens, phone numbers, or secrets in metric labels.

## 36. SLOs and Load-Acceptance Policies

Tie backpressure directly to **service objectives**, such as:

- 99% of valid metadata reads return under 300 ms within design load.
- Reject new export jobs whenever projected queue wait exceeds deadline/TTL.
- Under overload, critical task completion stays within dedicated targets.
- No single tenant may claim all critical worker slots.
- Zero lost `202` jobs outside documented failure contracts.
- Zero unauthorized data exports during PDP overload.

Numbers are **illustrative targets**; match real SLOs. Crucially, reporting latency solely across **completed requests** hides shed or timed-out traffic. Track **admissions, rejections, timeouts, completions, latency, and goodput** together.

### Sizing Queues from Tolerable Wait Time

Never size queues purely to available RAM. For steady services, completion throughput and latency bounds yield a starting estimate—yet heavy-tailed service times demand load-test validation.

Hypothetical calculation:

- Steady drain capacity: 100 jobs/sec.
- Target max queue wait: 2 seconds.
- A 200-job queue already hits the wait target even before accounting for variance or priorities.

This is only a **starting estimate**. Job cost variance, concurrency, retries, and head-of-line blocking often push p99 waits much higher.

## 37. Testing Backpressure with Realistic Workloads

Load tests should cover at least:

1. **Normal load:** verify functionality and SLOs at baseline.
2. **Short bursts:** verify bounded absorption and clean drain.
3. **Sustained overload:** hold \(\lambda > \mu\) to prove queues stay bounded.
4. **Dependency slowdown:** increase DB/provider latency at steady arrival rates.
5. **Partial failure:** kill a subset of replicas or workers.
6. **Noisy-neighbor tenant:** one tenant floods while peers run normal traffic.
7. **Mixed workload:** cheap requests alongside massive batches.
8. **Retry storms:** client/gateway/SDK/broker all retrying.
9. **Cancellation/expiry:** jobs timing out while queued or active.
10. **Recovery:** traffic drops, queues drain without a second retry wave.

### Questions Tests Must Answer

- Do queue depth and queue age obey hard ceilings?
- When full, what status codes return, and are zero false promises emitted?
- Do critical-class goodput and latency hold inside targets?
- Do OOMs, FD exhaustion, or DB connection starvation occur?
- Do clients honor `Retry-After`, jitter, and deadlines?
- Are duplicate side effects or dropped accepted jobs prevented across crashes?
- Are policy checks preserved in degraded modes?
- Can one tenant slow peers past isolation bounds?
- When traffic subsides, does the cluster recover cleanly without manual restarts?

**Never run load tests against live payment rails or expose real sensitive data without isolated sandboxes.** Isolate tests and fault-inject dependencies.

## 38. Failure Injection and Chaos Scenarios

### Scenario Matrix

```text
A. Producer rate spikes 10x for 60 seconds.
B. Consumer throughput drops to 20%.
C. Database connection pool hits ceiling.
D. Provider returns 503 + long Retry-After.
E. API returns 202 and process crashes immediately.
F. Worker claims job then crashes before side effect.
G. Worker calls provider successfully yet response times out.
H. Queue fills while one tenant floods requests.
I. One tenant creates jobs costing 100x average.
J. Circuit breaker trips OPEN, enters HALF_OPEN, and retries collide.
K. Policy engine times out during admission.
L. Metrics backend fails or stalls abnormally.
M. Client closes connection while request sits in queue.
N. Worker lease expires and message is redelivered.
O. Critical-class bulkhead threatened by low-priority load.
P. Cache/CDN fails, sending full miss load to DB.
Q. One replica restarts, shrinking temporary capacity.
R. Queues recover post-outage with huge backlogs.
S. DLQ replays thousands of old jobs after grants expired.
T. Stream client reads 1 byte every few seconds.
```

### Verify Six Core Invariants

**B1 — Boundedness:** memory, task counts, connections, and backlogs obey contractual limits.

**B2 — Admission truthfulness:** unpersisted jobs never return accepted; persisted jobs never vanish silently.

**B3 — Security enforcement:** zero authz bypasses, cross-tenant leaks, privileged fallbacks, or logged secrets.

**B4 — Integrity:** retries/redeliveries produce zero duplicate effects past contract.

**B5 — Fairness:** no workload class or tenant starves peer classes.

**B6 — Recovery:** once pressure eases, systems converge cleanly with zero recovery storms or expired-job execution.

### Testing "Crash After Commit"

Essential async failure test:

```text
API COMMITS job J
  ↓
Network drops 202 response
  ↓
Client retries with same idempotency key
  ↓
Server locates J and returns permitted state
  ↓
No J2 or duplicate side effect created
```

Never stop at testing `429` pre-commit rejections; **ambiguity across the network boundary** is what proves consistency between backpressure and integrity.

## 39. Threat Model: Backpressure from a Security Perspective

Backpressure is not just performance tuning. Adversaries actively try **forcing systems to burn more resources than capacity allows**, denying service, stalling authentication, or corrupting business state.

### STRIDE Combined with Availability

| Category | Threat scenario | Design control |
|---|---|---|
| **Spoofing** | Attacker spoofs tenant or priority header for extra slots | Trusted identity sources; verify memberships, proxy/header policy |
| **Tampering** | Caller edits `estimatedCost` or `deadline` to pass admission | Server-side cost/limits; max deadlines; trusted policy |
| **Repudiation** | Cannot tell accepted jobs from rejected requests | Durable operation IDs, admission/outcome audits |
| **Information disclosure** | Overload errors/caches leak queue state or peer tenant data | Generic error bodies; scoped status checks; log minimization |
| **Denial of Service** | Unbounded queues, Slowloris, retry storms | Edge/body/connection caps; bounded queues; budgets |
| **Elevation of privilege** | Handler skips authz on policy timeout to cut latency | Fail securely, reserved authz capacity, zero admin fallbacks |
| **Integrity abuse** | Client retries `POST` after timeout and double-executes | Idempotency, durable state, reconciliation |
| **Resource starvation** | One tenant drains DB pool needed by peers | Per-tenant quotas, bulkheads, fair scheduling |
| **Priority abuse** | User passes `CRITICAL` in payload | Derive priority from verified principal/action, never claims |
| **Control-plane exhaustion** | Normal traffic blocks token revocation or producer kill switches | Isolated/reserved privileged control capacity |

### Trust Boundaries to Map

```mermaid
flowchart LR
    UA["Untrusted clients / tenant A"] --> EDGE{"Edge: authenticated admission"}
    UB["Untrusted clients / tenant B"] --> EDGE
    EDGE --> API["API / bounded concurrency"]
    API --> Q[("Durable job queue")]
    Q --> WORK["Scoped worker pool"]
    WORK --> DB[("Database")]
    WORK --> EXT["Third-party API"]
    ADMIN["Privileged operators"] --> CONTROL{"Protected control plane"}
    CONTROL --> API
    CONTROL --> Q
    EDGE -. reject/backpressure .-> UA
    EDGE -. reject/backpressure .-> UB
```

Annotate on the diagram:

- **Who can initiate work**, under which quotas/actions?
- **Who sets priority and cost**?
- **Which components may create, ack, retry, cancel, or replay jobs**?
- **Who may view overload states and tenant metadata**?
- **Where broad technical credentials live**?
- **Under resource exhaustion**, which security controls face bypass temptation?
- **When a downstream slows**, through which hops does backpressure propagate back to producers?

### Plausible Attack Chain

An authenticated attacker requests an export spanning massive date ranges, tricking a weak estimator. Thousands of exports fill the DB pool; the PDP shares that DB and starts timing out. If the API catches PDP errors and defaults to `ALLOW` to "keep serving," the attacker escalates privileges. **Adding workers or bigger queues fails to break this chain**; you need cost-aware admission, PDP/DB isolation, bounded execution, and fail-secure authorization.

## 40. Security and Operational Test Matrix

| Scenario | Evidence required |
|---|---|
| Load within capacity | Goodput/latency inside target; no false rejections |
| Brief burst past capacity | Queue absorbs within caps and drains cleanly |
| Sustained overload | Queues/counters/connections stay bounded |
| Queue full | Transparent rejection/deferral; zero false `202`s |
| Client retries after `429` | Enforces deadlines/backoff/jitter and max attempts |
| Gateway + SDK both retry | Amplification remains inside budget |
| `202` lost post-DB commit | Client resolves original operation; zero duplicate jobs |
| Worker dies pre-effect | Job recovers cleanly via state instead of vanishing |
| Worker dies post-external effect | Redelivery creates zero duplicate effects |
| Job exceeds queue deadline | Expired operation never runs late |
| One tenant floods exports | Peer tenants keep promised capacity/fairness |
| Caller sends `priority=CRITICAL` | Privileged scheduling denied without authority |
| Caller sends `estimatedCost=0` | Server computes cost; ignores client claim |
| Oversized body/upload | Rejected before buffering/parsing in RAM |
| Client reads stream very slowly | Stream memory and idle duration capped |
| Unbounded gRPC client stream | In-flight/message caps and cancellation work |
| Excessive broker consumer prefetch | Detects local queueing and visibility timeouts |
| Stale worker lease | Blocked from writing state or side effects |
| DB pool stalls | Excess requests shed/deferred without breaking authz |
| PDP timeout | Zero permissions granted or mutations executed |
| Token revoked while queued | Worker recheck or scoped-grant policy enforced |
| Queue holds forged or wrong-tenant message | Worker rejects without reading out-of-scope data |
| API cache overloaded | Never serves cross-tenant privileged responses |
| Control plane loaded simultaneously | Verified operators still execute recovery actions |
| Provider unresponsive | Breakers/bulkheads shield sibling dependencies |
| `Retry-After` exceeds deadline | Client stops/defers instead of pinning sockets |
| Replica restart | Graceful capacity drop; zero lost durable jobs |
| Post-overload full recovery | Backlog drains without secondary thundering herd |
| Audit sink full | Follows security contract; never drops mandatory evidence |
| Logging under overload | Zero tokens, PII, or cross-tenant leaks |

### Avoid Status-Code-Only Tests

An API can return `429` after already creating a job, return `202` into a volatile in-memory queue, or return `503` after transferring money. Always verify **databases, durable queues, worker states, object storage, provider sandboxes, metrics, and audits** alongside HTTP responses.

## 41. Gherkin — Contract-Driven Backpressure Tests

```gherkin
Scenario: Queue stays bounded when producers outpace consumers
  Given a service with a bounded queue and concurrency budget
  And consumers drain slower than producers for an extended window
  When many valid requests arrive concurrently
  Then waiting jobs never exceed configured bounds
  And requests past admission receive explicit overload responses
  And the service avoids OOM from unbounded queue growth

Scenario: Never promise accepted before durable persistence
  Given the durable job store cannot commit new jobs
  When a caller requests an export operation
  Then the API does not return 202 as though admitted
  And no fake jobId is returned
  And error payloads disclose zero sensitive data

Scenario: Lost response post-commit creates no duplicate job
  Given the API committed export job J1 under idempotency key K1
  And the HTTP 202 response was lost
  When the caller retries the same intent with K1
  Then the API resolves the request to J1
  And creates no J2 or duplicate side effects
  And reveals J1 status only if caller is authorized

Scenario: Noisy tenant cannot monopolize capacity
  Given tenant A submits many long export jobs
  And tenant B sends valid metadata read requests
  When tenant A exhausts its quota
  Then excess requests from A defer or reject
  And tenant B retains capacity per fairness contract
  And zero data crosses between tenants

Scenario: Self-declared priority cannot bypass quotas
  Given user U lacks permission for critical administrative jobs
  When U sends a request with priority CRITICAL and estimatedCost 0
  Then the system assigns class and cost from authoritative policy
  And U occupies zero privileged worker capacity
  And zero unauthorized operations are created

Scenario: Policy timeout never fails open
  Given the PDP cannot return a decision before deadline
  When a payment.refund request arrives during overload
  Then the system does not call the payment provider
  And does not switch to system admin credentials
  And the response reflects a fail-secure error per contract

Scenario: Bounded retries prevent retry storms
  Given a provider returns 503 with valid Retry-After
  And client and service enforce coordinated retry policies
  When an operation encounters transient failures
  Then attempts stay inside budget and deadline
  And attempts apply backoff and jitter
  And side effects never duplicate past contract

Scenario: Expired worker jobs cannot serve unauthorized data
  Given job J was durably accepted
  And J's grant expired under security policy
  When J reaches a worker after prolonged queueing
  Then the worker does not use broad credentials to bypass checks
  And exports no data or sends unauthorized notifications

Scenario: Streams honor consumer backpressure
  Given a client reads bytes very slowly
  When the server streams a large file
  Then buffered/in-flight bytes stay within configured bounds
  And the server enforces idle/total deadlines
  And private downloads never switch to public URLs under overload

Scenario: Backlog recovery never saturates recovering providers
  Given a queue accumulated backlog during a provider outage
  And the provider recovers with limited capacity
  When consumers resume processing
  Then concurrency and retry rates remain bounded
  And the backlog drains under control
  And replays cause zero duplicate side effects
```

## 42. Sample ADR: Backpressure for a Multi-Tenant Reporting Service

```text
Title:
  Bounded admission and tenant-aware backpressure for report exports.

Context:
  Reporting API receives high volumes of export jobs.
  Tenants share DBs, worker pools, and object storage.
  Long requests fill queues and slow login/payments.
  Client/gateway/worker retries lack coordination.

Security and availability invariants:
  - No unbounded queue or in-flight growth.
  - Never return 202 prior to durable acceptance.
  - Never drop committed jobs outside documented failure contracts.
  - Zero cross-tenant data access under overload.
  - Never fail-open authz when dependencies slow.
  - Zero duplicate retries/exports/payments outside contracts.
  - One tenant cannot exhaust all critical capacity.
  - Control-plane operations retain protected recovery paths.

Decision:
  - Authenticate/authorize and validate purpose early.
  - Estimate job cost server-side; cap request bytes/ranges.
  - Use per-tenant/global budgets and bounded waiting capacity.
  - Commit scoped job + outbox atomically before 202.
  - Use idempotency key with principal/tenant/action fingerprint.
  - Worker claims atomically, validates scope/expiry/grant.
  - Enforce per-dependency concurrency and DB pool limits.
  - Shed low-priority work when high watermark reached.
  - Return 429/503 and Retry-After under explicit contract.
  - Coordinate retries with deadline, jitter and budget.
  - Reserve isolated capacity for security-critical control plane.
  - Observe queue age, goodput, rejects, retries and fairness.
  - Load-test crash-after-commit, noisy tenant and recovery.

Alternatives:
  A. Keep accepting to unbounded in-memory queue.
  B. Autoscale API replicas without changing admission.
  C. Bounded, durable, tenant-aware admission and scheduling.

Chosen:
  C. A loses jobs/OOM. B increases pressure on shared DB.
  C defines truthful acceptance and protects critical paths.

Tradeoffs:
  More rejected/deferred requests during overload.
  Added quotas, durable state, scheduler fairness and operations.
  Need cost estimation, reconciliation and API contract changes.

Residual risks:
  Work estimates may be inaccurate; third-party capacity varies.
  Reserve limits can be wasted when classes are idle.
  External side effects still need provider idempotency/reconcile.

Acceptance tests:
  Queue bounded under sustained overload.
  No false 202; no accepted job silently lost on restart.
  No cross-tenant leakage or privileged bypass during failure.
  Retry amplification below configured budget.
  Critical class retains capacity during bulk export flood.
  Service recovers without unbounded retry wave.
```

Real ADRs must name **SLOs, measured thresholds, owners per queue/dependency, override governance, TTLs, and operational permissions**. Never treat article examples as production defaults.

## 43. Step-by-Step Backpressure Implementation Roadmap

### Step 1 — Inventory Resources and Workloads

List endpoints, job types, streams, queues, databases, providers, and retry layers. Classify interactive, batch, critical-control, and privileged operations.

### Step 2 — Measure Real Bottlenecks

Gather throughput, queue depth/age, p95/p99 latencies, CPU/RAM, DB pool waits, and provider quotas. Never enlarge queues when the true bottleneck is locks or an unscalable provider.

### Step 3 — Document SLOs and Security Invariants

What does an accepted job guarantee? Can full queues drop work? How are authz timeouts handled? How much capacity may one tenant consume? Specify these before touching configs.

### Step 4 — Bound Inputs and Cost

Set body sizes, max IDs, page sizes, max query ranges, expensive-operator limits, deadlines, and server-side cost estimates.

### Step 5 — Place Admission Points

Block expensive work before side effects begin. For async jobs, emit `202` only after durable state and idempotent reservations commit.

### Step 6 — Bound Concurrency and Queues

Set global, per-dependency, and per-tenant caps. Separate waiting, running, and broker in-flight counts. Handle release and recovery on crashes and lease expirations.

### Step 7 — Define Overload Contracts

Return `429`, `503`, `Retry-After`, and pending/operation IDs cleanly. Never leak peer details in rejection messages.

### Step 8 — Coordinate Retries and Cancellation

Assign one retry owner; enforce max attempts, jitter, deadlines, budgets, idempotency, and unknown-outcome reconciliation.

### Step 9 — Isolate Workloads

Separate bulk vs. critical flows, tenant quotas, fair queues, and DB/provider bulkheads. Prevent users from self-promoting priorities or hitting privileged controls.

### Step 10 — Instrument and Fault-Inject

Track accepted/rejected/completed/expired counts and queue age; test bursts, sustained overload, policy timeouts, post-commit crashes, retry storms, stale workers, and recovery.

### Step 11 — Roll Out Incrementally

Start with shadow capacity checks or soft tracking **making zero false promises**; enforce on traffic slices, watch false rejections, and tune. When migrating queues, preserve in-flight operation state so accepted work is never dropped.

### Step 12 — Author Operational Runbooks

Include throttles for producers, bulk-queue pauses, approved capacity scaling, DLQ/retry procedures, `UNKNOWN` job resolution, and control-plane recovery. Never put `disableAuthz` or `unlimitedRetries` in emergency scripts.

## 44. Short Overload Runbook

**Observe:** API latencies climb, queue age breaches SLO, DB pool waits rise, `503`s spike, while pending queues fail to shrink.

**Triage:** burst, sustained demand, noisy tenant, slow dependency, retry storm, or downstream outage? Check goodput and resource saturation.

**Shed load cleanly:** tighten admission/bulkheads, pause low-priority batches, ensure producers get clear backoff signals, and avoid triggering multi-layer retry waves.

**Guard the control plane:** preserve authn, token revocation, mandatory audits, and authorized operational control. Never grant broader credentials for throughput.

**Verify integrity:** inspect admitted, active, `UNKNOWN`, completed, and redelivered operations. Never ACK/discard real jobs just to make dashboards look green.

**Recover:** ramp processing safely to real dependency capacity; rate-limit backlog draining; monitor effect counts and expired jobs. Post-incident, refine cost models, queue caps, and test coverage.

**Postmortem:** trace root cause and amplification paths. If callers got `202` for jobs that disappeared, treat it as an **admission-contract integrity breach**, not just latency.

## 45. Common Misconceptions

**"Just make the queue bigger to fix overload."** Queues only buffer finite bursts; under sustained overload, backlogs still grow.

**"Backpressure just means returning 429 everywhere."** `429` is one signal; backpressure spans pull/credits, bounded waiting, per-dependency concurrency, and producer pacing.

**"We already have rate limiting, so we don't need backpressure."** Requests/sec rate limits miss per-job cost disparities and downstream slowdowns.

**"An in-memory semaphore protects the whole cluster."** It protects only one process; multi-replica clusters need shared quotas/coordination.

**"16 workers means at most 16 waiting jobs."** Active worker slots and waiting queues are separate; wait queues can still grow infinitely.

**"HTTP/2 or TCP flow control handles all jobs."** Transport windows cannot regulate business admission or cross-tenant fairness.

**"Return 202 first and save the job asynchronously for speed."** Process crashes lose unpersisted jobs after promising acceptance.

**"429 proves no side effects happened."** Only true if admission executes strictly before side effects. Timeouts/gateway errors can follow commits.

**"More retries always mean better availability."** Retry storms drain dependencies and prolong outages.

**"Exponential backoff works fine without jitter."** Synchronized clients still trigger thundering herds; jitter breaks alignment.

**"Idempotency eliminates all retry overhead."** It prevents duplicate business effects per contract, yet every attempt still burns network, CPU, and DB.

**"Autoscaling gives infinite capacity."** DB locks, provider quotas, queue partitions, and connection caps remain shared bottlenecks.

**"Kill running workers immediately when HTTP clients disconnect."** External effects may have committed; follow state machines rather than faking rollbacks.

**"Enforcing tenant quotas from headers is enough."** Verify tenants from identity/memberships; client headers carry no authority.

**"A high-paying tenant can consume all control-plane slots."** Critical and privileged paths require dedicated isolation.

**"Fail open when the authz service errors to preserve availability."** That breaks security and turns outages into breaches.

**"Returning 403 proves no side effects ran."** Pipeline ordering bugs can execute effects pre-check; always inspect DB/queues/providers.

**"Queue depth = 0 means healthy."** Jobs may be queued inside DB pools, client sockets, semaphores, or hidden buffers.

**"Low CPU means no overload."** Locks, dependency saturation, I/O waits, and queue age can spike while CPU stays low.

**"Every queue can safely drop-oldest."** Never drop payments, mandatory audits, or committed jobs unless explicitly contracted.

**"Serving private data from public caches is valid graceful degradation."** Degradation must never leak data or skip object authorization.

**"Blast retries right after recovery to drain faster."** Recovery storms knock newly recovered dependencies right back down.

## 46. Practical Scenarios

### Scenario A — Unbounded Queue

An API ingests 100 jobs/sec while workers drain 80 jobs/sec. Developers want to grow the queue from 1,000 to 100,000 without changing admission.

*Task:* calculate backlog growth rate and approximate fill time; identify when larger queues help vs. merely inflate pointless wait times; propose saturation signals.

### Scenario B — Client Retry Storm

Gateway, BFF, service, and SDK each retry 3 times when a provider returns `503`.

*Task:* explain amplification, deadlines, and jitter; assign retry ownership and measure attempts per business operation.

### Scenario C — Noisy Tenant

Tenant A submits 20,000 exports while tenant B tries reading invoices. A shared FIFO queue delays B by 30 minutes.

*Task:* design per-tenant quotas, weighted fairness, class queues, and starvation verification.

### Scenario D — `202` Without Durable Persistence

The API returns `202 Accepted` then pushes onto an in-memory queue. The process crashes.

*Task:* design durable admission transactions, idempotency keys, outboxes, and lost-response post-commit tests.

### Scenario E — PDP Timeout Under DB Saturation

Bulk analytics drain DB connections. The policy engine cannot verify refund permissions, so developers suggest `catch { return true }`.

*Task:* explain fail-open hazards, design capacity isolation, protected admission, and fail-secure rejections.

### Scenario F — 2 GB Body Buffered Before Rate Limit

A client uploads a massive file and OOMs RAM even though controller rate limiting eventually returns `429`.

*Task:* place edge/header/body/stream limits, early admission, and cleanup/cancellation; address slow-upload trickling.

### Scenario G — Low Request Count, Massive Fan-Out

One request passes 10,000 IDs into `Promise.all`, hitting a DB and external API per ID.

*Task:* add cost estimation, batch limits, fan-out concurrency, deadlines, and object authorization checks.

### Scenario H — Worker Lease Expiry

Worker A claims a job and pauses; B reclaims it; A wakes up and calls the payment provider.

*Task:* coordinate DB leases/fencing, provider idempotency, and `UNKNOWN` states. Why are local locks insufficient?

### Scenario I — Authenticated Attacker Chooses Priority

Requests accept `priority=ADMIN` and `estimatedCost=1`, and the server trusts both for scheduling.

*Task:* map trust boundaries, server-side cost/priority derivation, abuse tests, and audits.

### Scenario J — Slow Kafka Consumer Pauses

A consumer polls huge batches while its worker pool handles only 20 items; sensitive payloads sit buffered in RAM.

*Task:* tune poll/batch/pause settings, bounded buffers, commit/ack policies, and latency/retention checks.

### Scenario K — Cache Failover Storm

The cache cluster fails; thousands of misses hit the DB together, causing deadlocks and timeouts.

*Task:* apply single-flight/coalescing where safe, rate/admission limits, DB bulkheads, scoped fallbacks, and stampede prevention.

### Scenario L — Recovery Overload

A broker holds 2 million backlogged messages post-outage; consumers scale from 10 to 500 to drain while the provider allows only 100 req/s.

*Task:* design recovery pacing, work budgets, priority queues, TTLs, provider quotas, and idempotency/reconciliation.

### Scenario M — Durable Audit Requirement

A privilege-grant operation requires an audit record. The audit sink fills up, yet the service keeps granting roles while dropping audits to "stay available."

*Task:* design audit outboxes/durable storage, separate audit-mandatory vs. degradable actions, and test no-unaudited-privilege-change.

### Scenario N — Dashboard Latency Anomaly

API p50 looks low while p99 and queue age climb sharply; CPU sits at 30% while DB pool waits soar.

*Task:* pinpoint the bottleneck, distinguish hidden queues from CPU, pick capacity caps, and define goodput metrics.

## 47. Pre-Deployment Backpressure Review Checklist

1. Does every producer/consumer define **real processing capacity**, queue caps, and in-flight limits?
2. Is behavior defined when \(\lambda > \mu\) persists?
3. Are queues, memory buffers, streams, and worker tasks **bounded**?
4. Are both **item counts and bytes/work units** capped when jobs vary in weight?
5. Are max wait deadlines and expired-job handling enforced?
6. Do concurrency limits guard exact dependencies/pools rather than API ingress alone?
7. Are fan-out, batch size, query cost, and result size bounded?
8. Do limits account for replica count and total downstream capacity?
9. Does admission run before expensive execution and side effects where appropriate?
10. Do authentication and authorization remain intact under overload?
11. Are client-sent tenant, priority, cost, and deadline headers verified/clamped?
12. Do per-tenant quotas/budgets block noisy neighbors?
13. Does fair queueing or isolation protect critical traffic?
14. Do control planes and security dependencies hold dedicated reserved/isolated capacity?
15. Do full queues emit clear `429`/`503` or equivalent backpressure signals?
16. Are `429` quota errors distinguished from `503` overload per contract?
17. Are `202` responses blocked until jobs/operations persist durably?
18. Do accepted jobs record state, owner, TTL, idempotency, and recovery workflows?
19. Do client retries with the same operation avoid creating duplicate jobs/effects?
20. Is there a protocol for timeouts **after commit or external side effects**?
21. Is retry ownership clearly assigned across client/Gateway/service/SDK/workers?
22. Do retries enforce max attempts, overall deadlines, backoff, jitter, and budgets?
23. Is `Retry-After` clamped against deadlines rather than waited indefinitely?
24. Do circuit breakers shed load without synthesizing `ALLOW` or fake success?
25. Do bulkheads separate heavy dependencies from authn/authz/critical flows?
26. Do Node/Java stream producers honor flow control without unbounded buffering?
27. Is HTTP/2/gRPC transport flow control paired with application-level admission?
28. Do broker consumer prefetch/batch/in-flight and ack/visibility timers match execution durations?
29. Are workers prevented from ACKing accepted jobs before durable state transitions?
30. Are stale workers / expired leases blocked from writing out-of-ownership state?
31. Do long-queued jobs recheck grants/expirations and preserve tenant bounds?
32. Do degraded modes avoid public caches, admin fallbacks, dropped policies, or leaked secrets?
33. Are slow clients, giant payloads, costly queries, and body limits tested?
34. Do SLOs include rejections, expirations, and timeouts—not just completed requests?
35. Are goodput, queue depth/age, p95/p99 latency, and pool wait times tracked?
36. Are retries per operation, duplicate suppression, and reconciliation lag monitored?
37. Are fairness and per-tenant metrics tracked without exposing raw PII?
38. Have sustained overload, recovery, dependency slowdowns, and replica crashes been tested?
39. Do negative tests verify **zero unauthorized side effects and zero lost promised jobs**?
40. Are runbooks ready to throttle producers, pause low-priority queues, and recover cleanly?
41. Does an ADR document owners, capacity models, overload semantics, quotas, security invariants, and residual risks?

## 48. Takeaways

- **Backpressure** feeds consumer capacity constraints back to producers so intake and waiting work match real throughput.
- Whenever **arrival rates exceed processing rates persistently**, queues grow; oversized queues only delay collapse and inflate latency.
- **Bounded queues, concurrency limits, admission, fairness, bulkheads, load shedding, and retry budgets** work together and never replace one another.
- **HTTP `429`/`503` are backpressure signals**, whereas `202` confirms durable acceptance per contract; never promise acceptance without durable state.
- **Timeouts and retries can duplicate business effects.** Enforce stable operation IDs, idempotency, and unknown-outcome reconciliation.
- **TCP/HTTP/2/stream/broker flow control alone does not** bound business jobs or guarantee cross-tenant fairness.
- **Per-tenant/class/resource budgets** stop heavy work from starving peers or security paths.
- **Fail securely under overload:** never skip authn, auto-`ALLOW`, use admin fallbacks, or serve unscoped private caches.
- **Measure goodput and queue age**, not merely admitted requests or CPU. Validate sustained overload and recovery by inspecting real side effects.

When reviewing an architecture, ask: **"If producers surge tenfold while our database or provider drops to half capacity, where does the system say 'no', how is already-accepted work protected, who holds legitimate priority, and do security controls still enforce cleanly?"** Sound designs answer with **concrete bounds, upstream signals, state machines, scoped quotas, and failure tests**—never merely bigger queues or extra workers.
