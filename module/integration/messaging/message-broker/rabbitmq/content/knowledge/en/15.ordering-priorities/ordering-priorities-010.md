# Preventing Low-Priority Starvation and Measuring Prefetch Impact in RabbitMQ

## 1. Context, Problem, and Objectives

A **Billing Service** handles two classes of work via RabbitMQ:

- **HIGH:** locking transactions, confirming payments, responding to users. Target wait time is low, and traffic can burst.
- **LOW:** generating reports, syncing analytics, periodic reconciliation. Not immediate, yet **must complete within a deadline** rather than being postponed forever.

The team enabled **message priority** so HIGH is prioritized. When HIGH messages arrive continuously, LOW messages accumulate higher waiting ages. In another test, HIGH messages even had to wait behind LOW messages already fetched by consumers because **prefetch was too large**. Two seemingly opposite issues—*LOW starved by HIGH* and *HIGH delayed behind Unacked LOW*—both occur because priority acts only at specific points along a message's path.

This lesson covers **"Preventing Low-Priority Starvation and Measuring Prefetch Impact,"** in the **Ordering and Priorities** chapter of module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. The scope connects building asynchronous messaging systems using exchanges, queues, bindings, routing, Java/Spring AMQP, publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, backpressure, security, and cluster operations.

### After This Lesson, You Can

1. Distinguish **message priority** from **consumer priority**, and distinguish priority from work-completion guarantees.
2. Explain precisely why **quorum queues since RabbitMQ 4.3** can starve LOW under **strict priority**, whereas classic queues cycle across tiers at the queue layer.
3. Understand why `basic.qos`/prefetch can mask priority effects once messages are delivered and held **Unacked**.
4. Design **minimum guaranteed service** for LOW using separate queues/pools, admission control, weighted schedulers, or controlled aging.
5. Choose prefetch limits based on processing time, RTT, consumer count, message size, and target latency.
6. Write a Java lab comparing delivery order with `prefetch=1` vs. `prefetch=8` on the same classic priority queue.
7. Configure Spring AMQP with separate HIGH/LOW queues, dedicated concurrency, and safe error handling.
8. Measure latency **per priority tier**: wait times, p95/p99, oldest LOW age, completion rates, and zero-service gaps.
9. Distinguish load control from consumer ACKs, retry/DLX, publisher confirms, and quorum queue durability.
10. Propose an anti-starvation policy with clear **SLOs and verification methods**.

> Protocol scope: **RabbitMQ AMQP 0-9-1**. Priority behavior depends on **queue type and broker version**. Never blindly apply these conclusions to RabbitMQ Streams or other message brokers.

## 2. What Does "Starvation" Mean?

**Starvation** is a condition where a class of work is *continuously eligible to run* yet **receives no resources or is never selected within a bounded timeframe**, because other work is always chosen first.

Example:

```text
At t = 0:
  HIGH Ready = 0
  LOW Ready  = 200

Every second:
  New HIGH arrivals = 100/s
  Max system capacity = 80/s

If strict priority selector always picks HIGH first:
  HIGH backlog grows
  LOW Ready remains stuck in queue
  LOW may see zero deliveries during the observation window.
```

Here, `λ_high=100/s` exceeds total capacity `μ=80/s`. Capacity is **insufficient for HIGH alone**, so under strict priority **no capacity remains to serve LOW**. This is a design risk, not a RabbitMQ bug.

### 2.1. Starvation Differs from Ordinary High Latency

| Concept | Description | Example |
| --- | --- | --- |
| **Queueing delay** | Messages wait their turn due to normal backlog | LOW waits 2 seconds and is then served |
| **Head-of-line blocking** | Prior work occupies workers or prefetch credit | HIGH arrives while consumer holds 8 Unacked LOWs |
| **Starvation** | Eligible work is indefinitely delayed by scheduling policy | HIGH arrives continuously, LOW never gets picked |
| **Overload** | Total arrival rate exceeds capacity | Both HIGH and LOW backlogs grow |
| **Application-level priority inversion** | HIGH waits on a resource held by LOW | LOW holds a DB lock blocking HIGH |
| **Retry loop** | A message redelivers and fails repeatedly | Poison LOW/HIGH consumes credit |
| **Data loss** | Message is no longer available per contract | TTL/max-length drops LOW without a valid DLQ |

**Starvation does not necessarily mean messages are lost.** A LOW message can remain `Ready` in the queue as its age climbs. Yet once TTL expires, queues overflow, or operators purge, **delayed service** turns into **failure to process required events**.

### 2.2. Two Places Where Starvation Happens

1. **Message selection starvation:** The queue's selector prefers HIGH; LOW sits `Ready` indefinitely.
2. **Consumer/resource starvation:** High-priority consumers take all deliveries, or HIGH tasks consume 100% of CPU/DB/API slots, leaving LOW unable to run even after delivery.

These two cases require different fixes; lowering prefetch helps the first case's **priority inversion** yet **does not solve** LOW starvation under strict priority.

## 3. Message Priority and Consumer Priority Are Not the Same

### 3.1. Message Priority: Selecting **Which Message** to Deliver

AMQP `BasicProperties` includes a `priority` field:

```java
AMQP.BasicProperties low =
    new AMQP.BasicProperties.Builder()
        .priority(0)
        .deliveryMode(2)
        .messageId("evt-low-1001")
        .build();

AMQP.BasicProperties high =
    new AMQP.BasicProperties.Builder()
        .priority(2)
        .deliveryMode(2)
        .messageId("evt-high-1002")
        .build();

channel.basicPublish(
    "work.events", "jobs.shared",
    true, high, highBody);
```

**Higher integer means higher priority.** However, priority acts only when the **queue supports priority** and when **Ready messages are competing for selection**. A LOW message already delivered to a consumer is not instantly revoked just because HIGH arrives.

### 3.2. Consumer Priority: Selecting **Which Consumer** Receives

AMQP `basic.consume` supports RabbitMQ's `x-priority` argument:

```java
Map<String, Object> args = Map.of("x-priority", 10);

channel.basicConsume(
    "work.jobs.q",
    false,  // autoAck=false
    "",
    false, // noLocal
    false, // exclusive
    args,
    deliverCallback,
    cancelCallback);
```

RabbitMQ prefers sending deliveries to eligible higher-priority consumers; lower-priority consumers receive work only when high-priority consumers are blocked/out of credit or unavailable. If the high-priority group ACKs fast and stays ready, **low-priority consumers can be starved**.

That is **inter-consumer starvation**, completely distinct from a Ready LOW message waiting behind HIGH. Setting `x-priority` on a consumer **never boosts a message's `priority`**.

### 3.3. Comparison Table

| Mechanism | What Is Prioritized | Scope | Risk |
| --- | --- | --- | --- |
| Message `priority` | Higher-level messages | Priority queue, **Ready** portion | LOW waits indefinitely under continuous HIGH |
| Consumer `x-priority` | Higher-value consumers | Subscriptions on the **same queue** | Low-priority consumers receive nothing |
| `basic.qos(prefetch)` | Does not rank priority; caps in-flight | Per consumer per RabbitMQ | Large prefetch hides priority behind Unacked |
| Consumer count | Number of competing receivers | Queue/subscription | Adding consumers does not create fairness |
| Single Active Consumer | One active subscription | Queue | No parallelism; no built-in LOW budget |
| Dedicated LOW pool | Reserved capacity for LOW | Application/workload class | Reserves idle resources, requires capacity planning |

## 4. Key Differences by RabbitMQ Version and Queue Type

This is the most critical section when designing **anti-starvation**.

### 4.1. Classic Priority Queues: Built-In Cycling

On **classic queues**, priority is enabled via `x-max-priority`. RabbitMQ maintains internal sub-queues per priority tier. Official documentation explains that each **delivery cycle** scans from highest to lowest priority; newly arriving HIGH messages mid-cycle wait for the next cycle. Consequently, **LOW does not suffer total message-selection starvation** merely because HIGH keeps arriving.

This **does not** guarantee:

- LOW has a fixed maximum wait SLA.
- LOW receives a chosen throughput percentage, e.g., exactly 20%.
- LOW will not bottleneck on app code, DB pools, or external APIs.
- Protection against data loss from TTL/overflow or consumer bugs.

**Classic queues provide message-selection anti-starvation, not an end-to-end QoS/SLO contract.** Measure actual LOW wait age and commit rate.

### 4.2. Quorum Queues from RabbitMQ 4.3: Strict Priority

**RabbitMQ 4.3+** supports **32 strict message priority levels from 0 to 31** on quorum queues. Higher-priority HIGH messages are chosen ahead of Ready LOW messages, subject to prefetch and redelivery boundaries.

If continuous HIGH arrivals prevent the HIGH tier from ever draining, LOW can **wait indefinitely**. RabbitMQ explicitly recommends **splitting queues by priority class** whenever LOW needs guaranteed capacity.

**Quorum queues always enable priority** in 4.3+ without `x-max-priority`; that argument applies solely to classic queues. Quorum clamping: values above 31 are treated as 31.

**Easy-to-miss detail:** In quorum queues from 4.3, messages **without a priority property** default to priority **4**, whereas classic queues default them to **0**. If LOW is defined as priority 0, set it **explicitly**; never assume an unset message is lowest priority.

### 4.3. Quorum Queues Before 4.3 Did Not Use 32 Strict Levels

Per RabbitMQ docs:

- Before RabbitMQ 4.0, quorum queues lacked message priority.
- RabbitMQ 4.0–4.2 used two buckets (**normal/high**) with a **2 HIGH : 1 normal** dispatch ratio when both had backlog, avoiding strict starvation.
- Since **4.3**, quorum queues switched to **strict priority 0–31**, introducing LOW starvation risk under continuous HIGH arrivals.

**Do not apply 4.2's 2:1 ratio guidance to 4.3.** And never assume all queues in a cluster share identical priority semantics if queue types/versions or client properties differ.

### 4.4. How Does Classic Queue Declare Priority?

```java
Map<String, Object> queueArgs =
    Map.of("x-max-priority", 3);

channel.queueDeclare(
    "jobs.shared.priority.q",
    true,   // durable
    false,  // exclusive
    false,  // autoDelete
    queueArgs);
```

Classic queues accept max priority in `[1, 255]` on declaration, though docs advise small level counts (typically 2–4) to limit Erlang process/CPU/memory overhead.

You cannot **upgrade an existing queue to priority** by redeclaring the same name with new arguments; `PRECONDITION_FAILED` can result. Perform controlled topology migrations. Also, **user policies cannot enable `x-max-priority` on classic queues**; use queue declaration arguments.

### 4.5. Pre-Decision Comparison Matrix

| Property | Classic Priority Queue | Quorum Queue 4.0–4.2 | Quorum Queue 4.3+ |
| --- | --- | --- | --- |
| Requires `x-max-priority` | **Yes** | No | No |
| Priority levels | Per declaration, max 255 | Two tiers: normal/high | 32 levels 0–31 |
| Unset priority default | 0 | Normal bucket | 4 |
| Selection policy | Cycling across sub-queues | High/normal ~2:1 ratio | **Strict priority** |
| Can continuous HIGH starve LOW at selection? | Cycling prevents total starvation | Built-in ratio prevents starvation | **Yes** |
| Guarantees LOW business p99? | **No** | **No** | **No** |
| Replicated data safety? | Classic is **not** replicated | Quorum replicated | Quorum replicated |

**Version conditions every conclusion.** Always verify the actual RabbitMQ broker version, queue type, and effective priority behavior in your target environment.

## 5. How Does Prefetch Affect Priority?

Prefetch in AMQP 0-9-1 is configured via `basic.qos`. RabbitMQ normally applies `prefetchCount` **per consumer** rather than sharing across the whole channel.

```java
channel.basicQos(1);   // at most one Unacked delivery
channel.basicConsume("jobs.shared.priority.q",
                     false, deliverCallback, cancelCallback);
```

- `prefetch=1`: one consumer holds at most one unacked delivery normally.
- `prefetch=8`: consumer can hold eight unacked messages, even if all are LOW.
- `prefetch=0`: unlimited by count QoS, **not** "receive nothing."
- `autoAck=true`: broker treats deliveries as settled on send, so prefetch **cannot establish the manual-ACK window needed** for prioritization.
- Prefetch never lets the broker interrupt a task already executing in the app.

### 5.1. HIGH Arrives After Consumer Already Prefetched LOW

```mermaid
sequenceDiagram
    participant P as Publisher
    participant Q as Priority queue
    participant C as Consumer (prefetch=8)
    P->>Q: 8 LOW
    Q-->>C: Deliver LOW-1...LOW-8
    Note over C: Holds 8 LOW Unacked
    P->>Q: HIGH-1
    Note over Q: HIGH-1 is Ready<br/>but consumer has no credit
    C->>Q: ACK LOW-1
    Q-->>C: Credit frees to deliver HIGH-1
    Note over C: Callback/app may still be<br/>processing earlier LOWs first
```

At the queue layer, HIGH is eligible ahead of **remaining Ready** LOWs. However, the eight already-delivered LOWs sit on the client; the broker cannot revoke them to shove HIGH to the front of the JVM's internal queue.

**Result:** HIGH can still wait behind one or more prefetched LOWs, even while the priority queue behaves accurately.

### 5.2. Small Prefetch Gives Priority More Opportunity to Act

Suppose:

```text
Initial LOW = 8
Late HIGH   = 3
One consumer processes inline at 40 ms/message.

Prefetch=1:
  before HIGH arrives, consumer holds at most 1 LOW
  upon ACK, Ready HIGH is evaluated for priority dispatch

Prefetch=8:
  before HIGH arrives, consumer may already hold all 8 LOWs
  callback processes delivered LOWs in order
  HIGH waits behind the client buffer
```

These numbers are **illustrative**, not benchmark claims. **Classic queues preventing total LOW starvation does not mean HIGH always jumps ahead of already-delivered LOWs.**

### 5.3. `prefetch=1` Does Not Guarantee Sub-Millisecond HIGH Latency

If a LOW message was already delivered, takes **30 seconds**, and the consumer has one execution lane, a HIGH arriving right behind it still waits for that LOW to finish. `prefetch=1` only caps **held deliveries**, never preempting running tasks.

When HIGH has strict deadlines, allocate **dedicated HIGH workers** or an application deadline-aware scheduler controlling real execution resources.

### 5.4. Throughput Trade-Offs

| Prefetch | Advantage | Risk |
| ---: | --- | --- |
| 1 | Minimal Unacked LOWs; priority queue easily picks new HIGHs | Can lower throughput waiting on ACK RTTs |
| 2–4 | Moderate pipelining, low in-flight count | HIGH occasionally waits behind a few delivered LOWs |
| 8–32 | Masks network RTT, suits short uniform tasks | Queue Ready looks low while client holds many LOWs |
| Very large | Useful only in specialized benchmarks | Memory/GC pressure, head-of-line delay, recovery bursts |
| 0 (unlimited) | No QoS in-flight cap | Priority effectiveness lost; backlog shifts into client |

No single prefetch fits every message size, queue type, I/O latency, consumer count, and SLA. Ranges above are **starting test points**, not universal RabbitMQ defaults.

## 6. Two Starvation Mechanisms That Must Be Measured Separately

### 6.1. LOW Ready Starvation

```text
LOW in queue:
    ReadyLow = 1000
    OldestLowAge = 10 min → 20 min → 30 min

Steady HIGH arrival:
    λ_high >= capacity of strict priority queue

LOW delivered in 10 minutes:
    0
```

Symptom: LOW is never picked for delivery by the broker. Lowering prefetch **sharpens priority selection** yet **creates zero reserved capacity** for LOW. Fixes are **separate queues, capacity partitioning, or fair schedulers**.

### 6.2. HIGH Blocked Behind Unacked LOW

```text
Queue:
    ReadyHigh = 50
    ReadyLow  = 0
Consumer:
    UnackedLow = 20 (prefetched before HIGH arrived)
    RunningLow = 1, PendingClientLow = 19
```

HIGH sits unserved despite being Ready because consumers ran out of credit or internal callbacks are busy with LOW. Lowering prefetch, bounding workers, and/or splitting HIGH/LOW queues resolves this.

### 6.3. Consumer Priority Starvation

```text
Consumer A:
    x-priority=10
    Fast ACKs, stays available

Consumer B:
    x-priority=0
    Rarely receives broker deliveries
```

Here B starves **even if messages carry zero priority**. To allocate fixed shares across worker groups, never assume consumer priority turns into weighted round-robin; design **queue splitting and explicit schedulers**.

## 7. Capacity Formulas to Spot Starvation Risk

Let:

- `λH`: HIGH arrival rate (messages/s).
- `λL`: LOW arrival rate.
- `μ`: business completion capacity (messages/s), factoring in DB/API limits and worker counts.
- `μH`, `μL`: capacity explicitly **reserved** per tier when using isolated partitions/pools.
- `WH`, `WL`: wait time from publish/enqueue until processing starts.
- `SH`, `SL`: actual processing service time.

### 7.1. Strict Priority Under Non-Draining HIGH

If `λH ≥ μ` continuously, zero steady-state capacity remains for LOW: `WL` can grow without bound. Even when average `λH < μ`, **HIGH bursts**, long-tail processing, or downstream hiccups can still delay LOW severely.

Distinguish carefully:

\[
\lambda_H + \lambda_L < \mu
\]

is merely the necessary mean stability condition in a simple queue—**not a guarantee on LOW p99 or max wait bounds**. Scheduling policy and service-time distributions dictate real latency.

### 7.2. Reserving Capacity for LOW

Suppose 6 worker slots exist:

```text
HIGH gets 4 dedicated slots.
LOW  gets 2 dedicated slots.

When LOW is empty:
  you may design work-stealing ("borrowing") spare capacity,
  provided slots return immediately when LOW arrives.

When HIGH overloads:
  LOW keeps its 2 slots, never crowded out by HIGH.
```

For LOW stability on average, you need `λL < μL` **at the true bottleneck** (DB/API/CPU), not merely Java thread counts. If both pools contend on a 3 calls/s external API and HIGH takes all 3, "2 dedicated LOW threads" **still fails** to guarantee LOW makes progress.

### 7.3. Measure Wait Times Instead of Counts Alone

For message `m`:

\[
W_\text{queue}(m)=t_\text{start}(m)-t_\text{enqueued}(m)
\]

\[
W_\text{end-to-end}(m)=t_\text{commit}(m)-t_\text{created}(m)
\]

When timestamps span hosts with clock skew, absolute one-way differences carry error; sync NTP and/or use a consistent time authority, paired with monotonic clocks for intra-process spans.

**Example SLOs**, set by the business team:

- HIGH: `p99(W_end-to-end) < 2 seconds`.
- LOW: `p95(W_end-to-end) < 5 minutes`, **no event waits over 30 minutes** absent a recorded error.
- Both HIGH and LOW enforce retry budgets and never drop silently.

Never infer SLO compliance from `messages_ready=0`: messages might sit Unacked, fail processing, or leave via TTL/DLX.

## 8. Choosing Anti-Starvation Tools by Goal

| Solution | Prevents LOW Starvation? | Reduces HIGH Delay Behind Prefetched LOW? | Trade-Off |
| --- | --- | --- | --- |
| Drop prefetch 20 → 1 | **Not guaranteed** under strict HIGH priority | **Usually yes** | Can lower throughput |
| Add more shared consumers | No reserved share | Can help while headroom remains | Raises DB/API load, still contends |
| Classic priority queue | Queue-level cycling | Prefetch remains an issue | Not replicated, no per-class SLO |
| Quorum strict priority 4.3+ | **Does not self-protect** | Prefetch remains an issue | Strong replication, needs reserved LOW capacity |
| Two queues HIGH/LOW + dedicated pools | **Provides minimum floor** when capacity suffices | **Yes**, isolates deliveries | Extra topology/monitoring |
| Weighted scheduler over two queues | Yes if quotas enforced | Can coordinate | Complexity, needs bounded in-flight |
| Aging / deadline promotion | Yes if scheduler actually promotes in time | Helps old/slow tasks | Not an automatic RabbitMQ feature |
| TTL + DLX | **Not fairness** | Does not speed HIGH | Drops or moves messages, adds loss risk |
| Consumer `x-priority` | **No min share** for low-priority consumers | Not directly | Low-priority consumers can starve |
| Quorum queue `delivery-limit` | Caps poison redeliveries | Does not prioritize work | Messages may dead-letter/evict |

**Design recommendation:** if "LOW must process at least X messages/s even during HIGH overload" is a **hard requirement**, choose **dedicated capacity or a quota-enforcing scheduler**, not merely lowering prefetch on a strict priority queue.

## 9. Architecture Pattern A — Splitting HIGH and LOW Queues

### 9.1. Suggested Topology

```mermaid
flowchart LR
    P["Publisher<br/>with outbox + confirms"] --> X["work.events<br/>direct/topic exchange"]
    X -->|"work.high"| HQ["work.high.q<br/>durable/quorum"]
    X -->|"work.low"| LQ["work.low.q<br/>durable/quorum"]
    HQ --> HC["HIGH worker pool<br/>4 slots"]
    LQ --> LC["LOW worker pool<br/>2 slots reserved"]
    HC --> D["DB / HTTP downstream"]
    LC --> D
    HQ -->|"retry/DLX"| HD["HIGH retry / DLQ"]
    LQ -->|"retry/DLX"| LD["LOW retry / DLQ"]
```

Each queue can independently configure:

- Consumer count and prefetch.
- Resource quotas, timeouts, retries, and backoff.
- Appropriate DLX/DLQ and retention.
- Tailored SLAs per business nature.
- Quorum queues when replicated durability is needed, without falling back to classic solely for priority.

### 9.2. Watch Out: Splitting Queues While Still Sharing One Bottleneck

If HIGH and LOW compete for 10 DB connections, HIGH can grab all 10. Two separate queues **do not automatically reserve DB connections** for LOW.

Mitigations:

1. Separate worker deployments/CPU quotas for hard isolation.
2. Separate DB pools or **bulkheads/semaphores** with reserved permits.
3. Per-class rate limiters/quotas for external HTTP APIs.
4. Never share one executor backed by an unbounded queue.
5. Monitor **pool wait** per class alongside end-to-end completion.

### 9.3. Routing Contract Instead of Dynamic Priority Tweaks

Example direct exchange `work.events`:

```text
routingKey="work.high" → work.high.q
routingKey="work.low"  → work.low.q
```

**Class** should derive from the business contract, not consumer hostnames or arrival order. If a publisher mistakenly routes LOW onto the HIGH route, LOW consumes reserved HIGH slots.

Validate `mandatory=true`/returns and broker topology so messages are never dropped due to missing routing keys.

### 9.4. Example Allocation

| Component | HIGH | LOW |
| --- | ---: | ---: |
| Queue | `work.high.q` | `work.low.q` |
| Min business slots | 4 | 2 |
| Prefetch per consumer | 2 | 1 |
| Illustrative SLO | p99 processing ≤ 2s | No task waits > 30 minutes |
| Downstream rate limit | Capped for HIGH | Independently capped for LOW |
| Retry | Fast, with backoff | Slower acceptable, deadline-aware |
| Metrics | HIGH p95/p99, errors | LOW max age, zero-service gaps |

Numbers are **hypothetical for practice**. For real workloads, measure average service times, p99, and CPU/DB/API capacity before sizing.

## 10. Architecture Pattern B — Weighted Scheduling and Aging

If HIGH should be "preferred" while LOW **must never starve past a limit**, the application can implement a quota-based scheduler across two queues.

### 10.1. Weighted Round-Robin by Job Count

Example `3 HIGH : 1 LOW` policy when both queues have backlog:

```text
Tick 1: take HIGH
Tick 2: take HIGH
Tick 3: take HIGH
Tick 4: take LOW
Repeat...

If one queue is empty:
  take from the non-empty queue, avoiding idle waste.
If LOW is waiting:
  never let HIGH consume 100% of quota forever.
```

This prevents **task-selection starvation** when the scheduler enforces quotas and workers have capacity. However, it does not ensure LOW gets 25% of **CPU time**: a LOW job might take 10 seconds while HIGH takes 10 ms. With uneven durations, use **cost/time-weighted fair scheduling** or dedicated lanes rather than raw job counts.

### 10.2. Why Avoid Building a Production Scheduler Directly on `basic.get`?

`basic.get` is a request/response pull API that **bypasses consumer prefetch** and is far less efficient than long-lived `basic.consume`. Using it for weighted scheduling forces you to manage manually:

- Per-channel unacked counts.
- Concurrency and byte caps.
- Timeouts/connection loss recovery.
- Avoiding early ACKs before commits.
- Polling cadence to avoid busy-waiting.
- Avoiding unbounded client-side buffering.

Production systems typically use **two push consumer subscriptions** feeding bounded staging buffers with low prefetch, letting a scheduler enforce quotas **before dispatching to workers**—or even simpler, **dedicated worker pools**.

### 10.3. Controlled Aging

**Aging** boosts effective priority when LOW has waited too long. Example business policy:

```text
Normal LOW:
  wait < 5 min → use reserved LOW capacity only

LOW waited >= 5 min:
  promote to urgent-repair lane or
  temporarily boost LOW quota

LOW waited >= 15 min:
  page on-call, throttle HIGH intake if contract permits
```

RabbitMQ **never automatically increments a queued message's `priority` field** just because it ages. True aging requires an app scheduler/worker checking age and safely rerouting or republishing.

**Never ACK the original before confirming the rerouted copy**: confirms/returns, idempotency, and outbox/durable inbox are needed. If the broker receives the promoted copy while the original ACK drops, duplicates occur. Treat aging as a **controlled workflow migration/republish**, not a magic queue flag.

### 10.4. Deadlines Differ from Priorities

Priority expresses relative importance. A deadline states **when work must finish**. A LOW job with a 5-minute deadline sometimes needs to run before a newly arrived HIGH job with 10 minutes of slack—something a static priority integer cannot capture accurately.

For hard deadlines, consider:

- Application-level Earliest Deadline First (EDF) scheduling.
- Reserved capacity + aged-message alerts.
- A deadline-aware calendar/workflow engine.
- HIGH admission control / degradation when LOW breaches thresholds.

Never expect a RabbitMQ priority queue to act as a general-purpose deadline scheduler out of the box.

## 11. Data Safety and Business Correctness Must Still Hold

### 11.1. Publisher Confirms and Mandatory Returns

```mermaid
sequenceDiagram
    participant P as Publisher
    participant X as work.events
    participant Q as work.low.q
    participant C as LOW consumer
    P->>X: Publish LOW (mandatory=true)
    X->>Q: Route via binding
    X-->>P: Publisher confirm ACK
    Q-->>C: Deliver LOW
    C->>C: Commit transaction + eventId
    C->>Q: Consumer ACK
```

- Publisher confirm ACK does not mean LOW was processed by business logic.
- Unroutable publishes can still receive confirm ACKs; handle `basic.return`/NO_ROUTE with `mandatory=true`.
- Consumer ACK must follow business commit, or durable inbox persistence in async workflows.
- Publish confirm timeouts are **UNKNOWN**, never blindly treated as NACKs with a brand-new `eventId`.
- Starvation SLOs measure up to **business commit**, not mere queue dispatch.

### 11.2. Retries and Dead-Lettering Can Mask Starvation Goals

A poisoned LOW message requeued continuously hogs LOW worker slots, starving healthy LOWs. If a LOW is NACKed `requeue=false` without a DLX, it gets discarded—LOW backlog drops on dashboards yet business work **never finished**.

Ensure:

- Retry budgets per failure class.
- Backoff/delay and circuit breakers on downstream outages.
- Valid DLX/DLQ exchanges, bindings, and destination queues.
- Per-class DLQ monitoring with repair and replay workflows.
- Quorum delivery limits (when using quorum) understood as a potential dead-letter/eviction path.

**An empty queue caused by TTL/overflow eviction is not evidence that starvation was solved.**

### 11.3. Message Priority Affects Business Ordering

Priority queues can deliver newer HIGH messages ahead of older LOW ones. If two events share an `aggregateId` and must execute in `version` order, never assign different priorities expecting RabbitMQ to maintain business FIFO.

Safe practices:

- Send events for the same aggregate through **one ordered lane**.
- Enforce `eventId` idempotency and `aggregateVersion` guards.
- Split priority by **workload class** only where reordering is valid or guarded.
- Never use consumer priorities to "fix" event ordering.

## 12. Java Lab: Same Priority Queue, `prefetch=1` vs. `prefetch=8`

This lab demonstrates **priority inversion caused by already-issued deliveries**. We do not need to overload the broker or send millions of messages. Instead, we use a temporary classic priority queue and precisely control **when HIGH arrives**.

### 12.1. Hypothesis and Test Boundaries

In each run:

1. Declare a temporary queue with `x-max-priority=2`.
2. Enable manual ACK and register **one consumer**.
3. Publish **8 LOW** messages with `priority=0`.
4. Wait for the consumer to receive deliveries filling its prefetch window, **without ACKing yet**.
5. Publish **3 HIGH** messages with `priority=2`.
6. Begin processing/ACKing deliveries sequentially from the client buffer.
7. Observe processing start order and how long HIGH waits from publish time.

Run two independent scenarios: `prefetch=1` and `prefetch=8`.

```mermaid
flowchart TD
    A["Create temporary priority queue"] --> B["Consumer manual ACK; QoS=P"]
    B --> C["Publish 8 LOW"]
    C --> D["Wait for min(P,8) LOWs delivered<br/>still Unacked"]
    D --> E["Publish 3 HIGH"]
    E --> F["Client begins processing<br/>and ACKing each delivery"]
    F --> G["Record HIGH/LOW order<br/>and HIGH wait time"]
    G --> H["Repeat with P=1 and P=8"]
```

**Accurate expectations:**

- With `prefetch=8`: **all eight LOWs were delivered before HIGH was published**, so the client processes them first in this lab's FIFO callback buffer. HIGH cannot bypass LOW deliveries already sitting at the client.
- With `prefetch=1`: only one LOW is held beforehand, giving the broker a chance to pick Ready HIGH on subsequent dispatches. **Never assert HIGH always drains before every remaining LOW** since classic priority queues use anti-starvation cycling; simply measure that HIGH gets prioritized much sooner.
- This is **not a benchmark of quorum strict priority**; it uses a classic queue for a simple, isolated lab isolating prefetch behavior.

### 12.2. Prerequisites

- Local RabbitMQ on `localhost:5672`; broker permits lab user to declare temporary queues.
- Java 17+, Maven dependency:

```xml
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.25.0</version>
</dependency>
```

The Java client version above is an **API example**, not a rigid mandate. Pick the approved version compatible with your project.

**Lab leaves production queues untouched:** uses broker-generated queue names with `exclusive=true` and `durable=false`; queues auto-delete when the owning connection closes. Never run fault injection on live clusters.

### 12.3. Complete Java Program

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public final class PriorityPrefetchLab {
    private static final int LOW_COUNT = 8;
    private static final int HIGH_COUNT = 3;
    private static final int TOTAL = LOW_COUNT + HIGH_COUNT;

    record Delivery(long tag, String eventId, long dispatchedAtNs) {}

    static void publish(
            Channel publisher,
            String queue,
            String eventId,
            int priority) throws Exception {

        AMQP.BasicProperties props =
                new AMQP.BasicProperties.Builder()
                        .messageId(eventId)
                        .priority(priority)
                        .contentType("text/plain")
                        .build();

        // Default exchange: routing key is the queue name.
        publisher.basicPublish(
                "", queue, true, props,
                eventId.getBytes(StandardCharsets.UTF_8));
    }

    static void scenario(Connection connection, int prefetch)
            throws Exception {

        try (Channel publisher = connection.createChannel();
             Channel consumer = connection.createChannel()) {

            // Classic priority queue, for lab use only.
            Map<String, Object> arguments =
                    Map.of("x-max-priority", 2);

            String queue = publisher.queueDeclare(
                    "", false, true, false, arguments).getQueue();

            publisher.confirmSelect();
            consumer.basicQos(prefetch);

            // Fixed-size buffer sufficient for 11 deliveries.
            // Production must not use unbounded client queues.
            BlockingQueue<Delivery> buffered =
                    new ArrayBlockingQueue<>(TOTAL);

            CountDownLatch initialLowDeliveries =
                    new CountDownLatch(Math.min(prefetch, LOW_COUNT));

            String consumerTag = consumer.basicConsume(
                    queue,
                    false, // manual acknowledgement
                    (tag, delivery) -> {
                        String eventId = new String(
                                delivery.getBody(),
                                StandardCharsets.UTF_8);

                        Delivery item = new Delivery(
                                delivery.getEnvelope().getDeliveryTag(),
                                eventId,
                                System.nanoTime());

                        if (!buffered.offer(item)) {
                            throw new IllegalStateException(
                                    "Bounded lab buffer unexpectedly full");
                        }

                        if (eventId.startsWith("LOW-")) {
                            initialLowDeliveries.countDown();
                        }
                    },
                    tag -> System.out.println(
                            "Consumer cancelled: " + tag));

            // Publish LOW first while consumer is active.
            for (int i = 0; i < LOW_COUNT; i++) {
                publish(publisher, queue, "LOW-" + i, 0);
            }
            publisher.waitForConfirmsOrDie(10_000);

            if (!initialLowDeliveries.await(
                    5, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                        "Timed out waiting for initial LOW deliveries");
            }

            // HIGH arrives AFTER LOW filled prefetch credit.
            for (int i = 0; i < HIGH_COUNT; i++) {
                publish(publisher, queue, "HIGH-" + i, 2);
            }
            publisher.waitForConfirmsOrDie(10_000);

            // Start measuring once HIGH batch is confirmed.
            // Not exact message age from very first publish.
            long highBarrierNs = System.nanoTime();

            List<String> observedOrder = new ArrayList<>();
            List<Long> highWaitMillis = new ArrayList<>();

            for (int i = 0; i < TOTAL; i++) {
                Delivery delivery =
                        buffered.poll(10, TimeUnit.SECONDS);

                if (delivery == null) {
                    throw new IllegalStateException(
                            "Missing delivery " + i);
                }

                long processingStartNs = System.nanoTime();
                observedOrder.add(delivery.eventId());

                if (delivery.eventId().startsWith("HIGH-")) {
                    long waitMs = TimeUnit.NANOSECONDS.toMillis(
                            processingStartNs - highBarrierNs);
                    highWaitMillis.add(waitMs);
                }

                // Simulate 15 ms synchronous processing.
                Thread.sleep(15);
                consumer.basicAck(delivery.tag(), false);
            }

            consumer.basicCancel(consumerTag);

            System.out.println(
                    "prefetch=" + prefetch
                            + " processOrder=" + observedOrder);
            System.out.println(
                    "prefetch=" + prefetch
                            + " highWaitAfterBarrierMs="
                            + highWaitMillis);

            publisher.queueDelete(queue);
        }
    }

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        try (Connection connection =
                     factory.newConnection("priority-prefetch-lab")) {
            scenario(connection, 1);
            scenario(connection, 8);
        }
    }
}
```

### 12.4. Why Does This Code Reflect Prefetch?

The callback merely **places deliveries into a bounded local buffer** without ACKing yet. The broker cannot issue beyond `prefetch` on the subscription once Unacked fills. We intentionally wait for `min(prefetch, 8)` LOWs to deliver before publishing HIGH.

Then **one main thread** pulls each buffered item and ACKs via the consumer channel using the right delivery tag:

- No parallel thread pool adds processing jitter.
- `ACK(tag,false)` confirms a single delivery without accidentally ACKing others.
- With `prefetch=8`, the callback already buffered eight LOWs before HIGH arrived.
- With `prefetch=1`, the callback holds only one LOW; the broker re-evaluates the priority queue each time credit opens.

One caveat: the RabbitMQ Java client dispatches callbacks on library-managed threads while the lab's main thread sends ACKs. Single-item ACKs from another thread are supported under proper usage; this code **does not share a consumer channel across multiple publishing threads**. In production, manage channel lifetimes and concurrent operations carefully.

### 12.5. Interpreting Results Without Fabricating Benchmarks

**Illustrative** outcomes you might observe:

```text
prefetch=1:
  processOrder=[LOW-0, HIGH-0, HIGH-1, ..., LOW-1, ...]
  highWaitAfterBarrierMs=[15, 30, ...]

prefetch=8:
  processOrder=[LOW-0, LOW-1, ..., LOW-7, HIGH-0, ...]
  highWaitAfterBarrierMs=[120, 135, ...]
```

**Numbers above are illustrative examples, not actual benchmark outputs.** Classic queues have cyclic priority scheduling and broker timing, so actual `prefetch=1` interleaving can vary from the example. Meanwhile, with `prefetch=8`, waiting for eight LOWs **to be delivered** before publishing HIGH puts LOWs at the head of the local buffer.

For reporting:

1. Run at least 10–30 trials per scenario.
2. Record first-HIGH processing-start delay and p50/p95 HIGH delay.
3. Record how many LOWs were delivered/Unacked ahead of HIGH.
4. Keep producer sequence, client code, and consumer count identical across runs.
5. Note broker version and queue type.
6. Never extrapolate from an 11-message lab that production sustains 10,000 messages/s SLOs.

### 12.6. The Lab Does Not Prove "No LOW Starvation" in Quorum 4.3

The setup above uses a **classic queue** and a tiny burst of HIGH. Testing starvation under quorum strict priority requires a **sustained stream of HIGH over a measured window** alongside pre-existing LOWs. Use duration/message-capped labs, track LOW completion, and clean up afterward.

**Never write a test looping "send HIGH until LOW is received" without a timeout**, because under strict priority with non-draining HIGH, the loop can run forever.

## 13. Java Service Pattern: Two Queues, Reserved LOW Worker

Splitting queues stops starvation only when **consumers and processing resources** are also partitioned. The pattern below registers one consumer subscription per channel, using manual ACK and an application-injected business service.

### 13.1. Provisioning Separate Topology

Operators/provisioners pre-create:

```text
Exchange: work.events        (direct, durable)
  binding work.high → work.high.q
  binding work.low  → work.low.q

work.high.q: durable, consider quorum queue for data safety
work.low.q : durable, consider quorum queue for data safety

Both queues have properly provisioned DLX/retry/DLQ.
Runtime consumers hold read permissions only, no topology configure rights.
```

Illustrative Java provisioner (executed by an identity holding `configure`):

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import java.util.Map;

public final class PriorityTopology {
    public static void create(Channel admin) throws IOException {
        admin.exchangeDeclare("work.events", "direct", true);

        Map<String, Object> quorum =
                Map.of("x-queue-type", "quorum");

        admin.queueDeclare(
                "work.high.q", true, false, false, quorum);
        admin.queueDeclare(
                "work.low.q", true, false, false, quorum);

        admin.queueBind(
                "work.high.q", "work.events", "work.high");
        admin.queueBind(
                "work.low.q", "work.events", "work.low");

        // Production: provision DLX, bindings, retry queues,
        // verify policies and permissions.
    }
}
```

**A quorum queue on a single-node lab broker** still behaves differently from a 3-node cluster; member counts and availability depend on real cluster topology. Never redeclare an existing queue with incompatible type/arguments.

### 13.2. Consumer with Transactional Manual ACK

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import java.nio.charset.StandardCharsets;

public final class PriorityLaneConsumer {

    @FunctionalInterface
    public interface BusinessHandler {
        // Return only after DB transaction/idempotency commits.
        void processAndCommit(String eventJson) throws Exception;
    }

    public static String register(
            Channel channel,
            String queue,
            int prefetch,
            BusinessHandler handler) throws IOException {

        channel.basicQos(prefetch);

        return channel.basicConsume(
                queue,
                false,
                (consumerTag, delivery) -> {
                    long tag =
                            delivery.getEnvelope().getDeliveryTag();
                    String event = new String(
                            delivery.getBody(),
                            StandardCharsets.UTF_8);

                    try {
                        handler.processAndCommit(event);
                    } catch (Exception failure) {
                        // Demo: reject without requeue.
                        // MUST provision DLX/retry queue or DLQ,
                        // otherwise messages may be discarded.
                        channel.basicNack(tag, false, false);
                        return;
                    }

                    // ACK ONLY AFTER business handler commits.
                    channel.basicAck(tag, false);
                },
                consumerTag ->
                        System.out.println(
                                "Cancelled: " + consumerTag));
    }
}
```

**Do not treat this snippet as complete production recovery.** Transient errors need bounded retry/backoff, explicit DLX topology, circuit breakers, and processing state. If ACK/NACK I/O fails, delivery state is uncertain and requires reconnect/idempotency; never send a second ACK on a new channel.

### 13.3. Allocating Real Capacity

The application can deploy:

```text
HIGH deployment:
  4 pods, 1 consumer per pod, prefetch 2

LOW deployment:
  2 pods, 1 consumer per pod, prefetch 1

If both call the same external system:
  HIGH quota/rate limit: 8 concurrent calls
  LOW  quota/rate limit: 2 concurrent calls
  Downstream aggregate limit: >= 10 calls if enforceable
```

**A 4:2 consumer count alone does not guarantee capacity share**: job service times differ, pod CPUs vary, and downstream systems enforce global limits. To give LOW a minimum floor, reserve both **worker slots and bottleneck resources**.

## 14. Spring AMQP: Two Listener Containers with Separate Concurrency and Prefetch

With `spring-boot-starter-amqp`, a clean setup defines **two `SimpleRabbitListenerContainerFactory` (SMLC) beans** sharing a connection factory while isolating subscriber counts and prefetch.

### 14.1. Declaring Two Listener Factories

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class PriorityListenerConfiguration {

    @Bean("highListenerFactory")
    SimpleRabbitListenerContainerFactory highListenerFactory(
            ConnectionFactory cf) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();

        factory.setConnectionFactory(cf);
        factory.setConcurrentConsumers(4);
        factory.setMaxConcurrentConsumers(4);
        factory.setPrefetchCount(2);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setDefaultRequeueRejected(false);
        return factory;
    }

    @Bean("lowListenerFactory")
    SimpleRabbitListenerContainerFactory lowListenerFactory(
            ConnectionFactory cf) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();

        factory.setConnectionFactory(cf);
        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(2);
        factory.setPrefetchCount(1);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setDefaultRequeueRejected(false);
        return factory;
    }
}
```

With **one instance** running:

- HIGH runs 4 consumer subscriptions with `prefetch=2`.
- LOW runs 2 subscriptions with `prefetch=1`.
- Both still share JVM CPU and DB pools, so stricter isolation requires separate deployments/resource pools.

With **3 pods** running that class, the deployment spawns **12 HIGH and 6 LOW subscriptions**, not 4 and 2. Capacity planning must include replica counts.

### 14.2. Synchronous Business Listeners

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class PriorityBillingListeners {

    private final PriorityBillingService service;

    public PriorityBillingListeners(PriorityBillingService service) {
        this.service = service;
    }

    @RabbitListener(
        queues = "work.high.q",
        containerFactory = "highListenerFactory")
    public void high(String body) {
        // Service validates, commits DB, idempotent by eventId.
        service.processHighAndCommit(body);
    }

    @RabbitListener(
        queues = "work.low.q",
        containerFactory = "lowListenerFactory")
    public void low(String body) {
        service.processLowAndCommit(body);
    }
}
```

`PriorityBillingService` is an **application-supplied** business service. This example omits fake DB transactions. In Spring `AcknowledgeMode.AUTO`, the container normally ACKs when the listener returns cleanly, differing from AMQP broker `autoAck=true`.

**Crucial error detail:** `defaultRequeueRejected=false` routes exceptions via reject without requeue; **without a DLX configured, messages are discarded**. Production needs Spring Retry/backoff/recoverers or retry/DLX topology, classifying transient vs. permanent errors and alerting on DLQs.

### 14.3. Spring SMLC vs. DMLC Notes

- `SimpleMessageListenerContainer` (SMLC) uses dedicated consumer threads and adjusts concurrency dynamically.
- `DirectMessageListenerContainer` (DMLC) uses the client dispatch threading model and `consumersPerQueue` rather than SMLC min/max concurrency.
- Never treat callback thread counts as proof a tier has reserved CPU.
- Framework `prefetch` defaults often favor bulk throughput over slow/uneven tasks; set prefetch explicitly.
- If a listener invokes `runAsync`/`CompletableFuture` and returns before commit, messages can ACK prematurely unless using a Spring-version-supported async return contract.

### 14.4. When Fairness Requirements Are Truly Strict

To ensure LOW maintains minimum throughput even during HIGH overload:

1. Split HIGH and LOW into **separate deployments** with dedicated CPU/memory requests/limits and scaling rules.
2. Enforce **separate bulkheads/rate limiters** at shared dependencies.
3. Keep minimum LOW replicas above 0 whenever LOW has backlog.
4. Prevent HIGH from exhausting 100% of external API quotas/DB connections.
5. Alert when LOW oldest age or zero-service gap breaches SLOs.

Two `@RabbitListener` methods inside one process **do not constitute hard resource allocation**.

## 15. Measuring Prefetch Impact and Starvation Accurately

### 15.1. Measure per Priority Class

Never look at a single combined "queue processing latency" and declare LOW healthy. When HIGH makes up 99% of traffic, a combined p99 completely hides LOW starvation (or vice versa, depending on sample mix).

At minimum, record:

| Metric | Broken Down By | Explanation |
| --- | --- | --- |
| `ready_high`, `ready_low` | priority class | Backlog awaiting broker dispatch |
| `unacked_high`, `unacked_low` | priority class, consumer | Delivered messages awaiting ACK |
| `queue_wait_p50/p95/p99` | HIGH/LOW | Wait from enqueue to business start |
| `end_to_end_p95/p99` | HIGH/LOW | From event created to DB commit |
| `oldest_low_age_seconds` | LOW | Highly sensitive starvation indicator |
| `low_completed_rate` | LOW | Is LOW actually making progress? |
| `high_completed_rate` | HIGH | Did LOW reservation hurt HIGH SLA? |
| `low_zero_service_gap_seconds` | LOW | Continuous interval with zero LOW commits |
| `consumer_prefetch` | consumer/channel | Actual in-flight window |
| `messages_ready`, `messages_unacknowledged` | queue | Distinguishes total Ready from Unacked |
| `client_executor_pending` | service | Backlog buffered inside JVM |
| `db_pool_wait_p95`, `http_429_rate` | class/resource | Is downstream blocking LOW? |
| `redelivery_rate`, `dlq_count` | class | Are retries/errors masking true completion? |
| `broker_memory/disk_alarm` | broker | Broker-induced flow control |

These metric names are **application instrumentation suggestions**, not claims that RabbitMQ exporters expose them verbatim.

### 15.2. Quorum 4.3 Exposes Per-Priority Info in Management UI

RabbitMQ 4.3+ documentation notes that quorum queues expose **message counts per priority** in Management UI. This helps spot LOW staying Ready while HIGH keeps dispatching.

On classic priority queues and older releases, **do not assume** exporters emit per-level histograms/oldest ages automatically. Publishers may attach `workClass`/`createdAt`, consumers log start/commit, and outbox/DB tables track pending events.

**Avoid routinely running "Get messages" in production Management UI to check LOW age**; pulling messages alters deliveries and skews observations. Rely on metrics and structured event stores.

### 15.3. Three Definitions of "Wait Time" Not to Confuse

```text
t_created:   event committed at source (outbox)
t_published: publisher actually called publish
t_delivered: client received delivery
t_started:   worker began business logic
t_committed: business transaction completed

publish_lag       = t_published - t_created
broker_queue_wait = t_delivered - t_published
client_wait       = t_started - t_delivered
business_time     = t_committed - t_started
end_to_end        = t_committed - t_created
```

To catch HIGH blocked behind prefetched LOW, inspect **client_wait** or intervals where Ready HIGH is not delivered. To catch strict-priority LOW starvation, monitor **broker_queue_wait / oldest LOW Ready age** and LOW completion rates.

Cross-host timestamps can suffer clock skew; sync NTP and use `System.nanoTime()` for intra-process spans.

### 15.4. The "LOW Zero-Service Gap" Metric Is Highly Informative

Definition:

```text
low_zero_service_gap =
  now - timestamp of the most recent LOW business commit
  (evaluated only while LOW backlog > 0)
```

Example:

```text
LOW Ready = 400
HIGH Ready = 1200
low_zero_service_gap = 180 seconds

=> 400 LOW items waiting and 3 minutes with zero LOW commits.
   Investigate starvation/capacity rather than letting averages hide it.
```

Never fire this gap metric when LOW backlog is 0: idle LOW when no LOW work exists **is not starvation**.

### 15.5. Measuring Minimum Service Share

Over a 60-second window:

\[
\text{LOW service share} =
\frac{\text{LOW commits}}{\text{LOW commits} + \text{HIGH commits}}
\]

If an SLA mandates at least 10% of *job count* for LOW while both backlogs are positive, track that share across consecutive windows. However, job counts do not reflect compute resources when classes have different durations.

Also measure:

- % CPU time, DB connections/queries, and HTTP tokens used per class.
- LOW `p95/p99` and max age.
- Overall capacity and error/retry rates.
- % of low tasks **completing on deadline**, not merely delivered.

## 16. Benchmark Matrix to Test Fairness and Prefetch

Never compare two prefetch values on a 10-message sample and push straight to production. Define a **load model, measurements, failure thresholds, and test duration**.

### 16.1. Variables to Hold Constant

- Same RabbitMQ version, queue type, exchange, bindings, and message priorities.
- Same consumer count, replicas, resource quotas, and CPU/DB/API limits.
- Same payload sizes and processing-time distributions (not just means).
- Same HIGH/LOW arrival rates, burst durations, and error/retry rates.
- Manual ACK after commit, publisher confirms, and mandatory return handling if routing must succeed.
- Warm-up phase, repeated runs, p95/p99 sample counts; never aggregate classes together.

### 16.2. Four Core Experiments

| Test | Scenario | Question |
| --- | --- | --- |
| **A — Prefetch hoarding** | Classic queue, 8 LOW arrive first then 3 HIGH; prefetch 1 vs. 8 | How long is HIGH blocked behind Unacked LOWs? |
| **B — Strict HIGH flood** | Quorum ≥4.3, sustained HIGH arrival ≥ capacity; existing LOW backlog | Does LOW starve indefinitely during the test window? |
| **C — Classic cycling** | Classic priority queue, sustained HIGH/LOW backlog, small prefetch | Do LOW deliveries interleave and meet business SLOs? |
| **D — Reserved LOW pool** | Two queues, 4 HIGH + 2 LOW slots, HIGH flood as in B | Does LOW keep acceptable min completion rate and max age? |

**Test B must have a finite timeout**, total message/byte cap, memory/disk guardrails, and cleanup. Never run an unbounded loop waiting for LOW under strict priority, as non-draining HIGH backlog can prevent termination.

### 16.3. Result Recording Template

| Test | Prefetch | HIGH p99 Wait (ms) | LOW p99 Wait (ms) | Oldest LOW (s) | Max LOW Gap (s) | LOW Commit/s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A1 classic | 1 | Measure | Measure | Measure | Measure | Measure |
| A2 classic | 8 | Measure | Measure | Measure | Measure | Measure |
| B quorum strict | 1 | Measure | Measure | Measure | Measure | Measure |
| C classic cycling | 1 | Measure | Measure | Measure | Measure | Measure |
| D separate queues | 1–2 | Measure | Measure | Measure | Measure | Measure |

Never fabricate numbers and present them as benchmark data. Always record broker/client versions, queue type, network latency, message size, percentile method, and observation duration.

### 16.4. When Does a Configuration Pass?

**Illustrative** SLOs chosen by the business team:

```text
HIGH:
  p99 end-to-end <= 2 seconds

LOW:
  p95 end-to-end <= 5 minutes
  max pending age <= 30 minutes
  whenever LOW has backlog in any 60-second window:
    at least 1 LOW business commit occurs

RELIABILITY:
  zero lost events from misrouting or missing DLX
  retry duplicates handled idempotently
```

SLOs must measure to **business commit** or contracted durable inbox commit; never equate broker delivery with finished business work.

## 17. Errors, Retries, and Quorum Queues Can Skew Measurements

### 17.1. A "Disappearing" LOW Was Not Necessarily Served

If LOW has a 10-minute TTL yet starvation lasts 15 minutes, messages expire and dead-letter or drop. `messages_ready` drops while **LOW commit rate stays 0**.

Ensure:

- TTL, retention, and DLQ match business deadlines.
- Alerts fire on message age well before TTL expiration.
- DLX exchange, bindings, and target queue actually exist.
- Post-investigation repair and replay procedures exist.
- Max-length/overflow never silently drops critical events.

### 17.2. Quorum 4.3 Returned/Requeued Messages

Quorum queues enforce a delivery limit to handle poison messages across repeated redeliveries. Messages past the limit can dead-letter/discard per configuration.

In **quorum 4.3**, RabbitMQ handles returned/requeued messages via a separate path: documentation notes they are appended to a returned-message queue and served in return order, **without maintaining the strict original priority of fresh Ready deliveries**. Therefore benchmarks must separate **first deliveries** from **redeliveries**.

### 17.3. NACK `requeue=true` Has No Built-In Backoff

```java
// ANTI-PATTERN when downstream is continuously failing:
catch (Exception failure) {
    channel.basicNack(tag, false, true);
}
```

A poisoned HIGH event redelivers rapidly, burning HIGH quota. A repeatedly failing LOW event can block a dedicated LOW pool from finishing healthy LOWs. Use delayed retries, circuit breakers, attempt budgets, and DLQs.

### 17.4. Priority vs. Per-Business-Key Ordering

If v1 is marked LOW and v2 for the same `orderId` is marked HIGH, v2 can deliver/commit before v1. Use ordered lanes or `aggregateVersion` guards with a durable inbox for gaps.

**Never sacrifice state-machine correctness just to boost message priority.**

## 18. Monitoring via RabbitMQ Management and Application Instrumentation

### 18.1. Diagnostic CLI

```bash
# Inspect queue backlog and consumer count.
rabbitmqctl list_queues -p / \
  name type messages_ready messages_unacknowledged consumers

# Consumer subscriptions; inspect priority/prefetch
# per fields provided by your broker version.
rabbitmqctl list_consumers -p /

# Unacked deliveries across channels.
rabbitmqctl list_channels \
  connection number consumer_count messages_unacknowledged

# Verify routing so missing LOW is not mistaken for bad bindings.
rabbitmqctl list_bindings -p / \
  source_name destination_name routing_key

# Policies for DLX, TTL, quorum, or queue limits.
rabbitmqctl list_policies -p /
```

Supported fields and commands vary by broker version/vhost. Run `rabbitmqctl help` on your actual version. For quorum priority on RabbitMQ 4.3+, Management UI may display **per-priority message counts**; older releases and exporters may not expose identical fields.

### 18.2. Consumer Capacity Is Not a Fairness Metric

Consumer capacity (formerly consumer utilisation) reflects how often the queue can deliver immediately to consumers. It does not tell how long LOW waited, whether business commits succeeded, or whether messages expired.

Combine:

- Ready/Unacked per queue and class where available.
- LOW oldest age and zero-service gap.
- HIGH/LOW business p95/p99 latency.
- Client pending tasks, CPU, GC, and downstream DB/API wait.
- Retry/redelivery and dead-letter counts.
- Publisher confirm latency/returns/UNKNOWN.

### 18.3. Structured Logs Without Sensitive Payload Leaks

```text
eventId=evt-low-1001
workClass=LOW
priority=0
queue=work.low.q
consumerTag=low-worker-2
prefetch=1
redelivered=false
createdAt=2026-11-28T03:00:00Z
startedAt=2026-11-28T03:01:20Z
committedAt=2026-11-28T03:01:20.4Z
queueWaitMs=80000
businessDurationMs=400
result=COMMITTED
```

One-way durations across hosts suffer clock skew; sync NTP and record timestamps consistently at source. Never log full payloads containing PII, tokens, card numbers, or secrets just to debug fairness.

## 19. Symptom-Based Diagnosis

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| LOW Ready grows while HIGH remains queued | Quorum 4.3 strict priority | Split queues + reserved LOW service |
| HIGH arrives yet waits behind many LOWs | LOW already prefetched/Unacked | Lower prefetch, isolate HIGH lane |
| Low `x-priority` consumer receives nothing | High `x-priority` consumer stays available | Remove consumer priority or split queues |
| Classic priority LOW still slow | Cycling does not guarantee SLA; downstream bottlenecked | Measure LOW commits, reserve capacity |
| LOW p95 looks fine yet some wait hours | Extreme tail masked by percentile | Alert on max age, zero-service gap, deadline misses |
| Ready low, Unacked high | Client hoarding backlog | Bounded executor, lower prefetch |
| LOW Ready drops yet commits=0 | TTL/overflow/DLX/early ACK | Check dropped/DLQ counts and business logic |
| HIGH flood stalls LOW HTTP calls | Shared downstream quota | Bulkheads/reserved permits |
| Unset priority places LOW at wrong tier | Quorum defaults unset to 4 | Set priority explicitly |
| Retries spike, throughput drops | Requeue storm/poison event | Backoff, circuit breaker, DLQ |
| 4.2→4.3 upgrade made LOW wait far longer | Quorum switched from ratio to strict | Test version-specific behavior, split queues |
| Reserving LOW degraded HIGH p99 | HIGH lacks capacity | Resize capacity, optimize downstream |

## 20. Anti-Patterns to Avoid

1. Assuming `x-max-priority` governs quorum 4.3 priority; that argument is classic-only.
2. Assuming classic queues guarantee LOW gets 25% of **business throughput**.
3. Setting `prefetch=0` thinking it means "receive no LOWs"; it actually means unlimited QoS.
4. Using broker `autoAck` for tasks requiring durable commits.
5. Raising prefetch to speed up HIGH when many LOWs are already delivered.
6. Lowering prefetch to 1 and claiming LOW is safe from starvation under strict HIGH floods.
7. Separating Java threads while sharing one un-quotaed HTTP limiter/DB pool.
8. Using consumer priority as a weighted scheduler with guaranteed shares.
9. Assuming RabbitMQ auto-ages message priorities inside Ready queues.
10. ACKing originals before promoted retry/aging copies are confirmed.
11. Watching only queue Ready, ignoring Unacked, client backlogs, and DLQs.
12. Merging HIGH/LOW into one percentile and ignoring LOW tail latency.
13. Treating DLX as a default safe backup without checking bindings.
14. Counting consumer registrations as active parallel task workers.
15. Autoscaling LOW workers down to 0 while LOW backlog still exists.
16. Attempting to preempt mid-commit low-priority tasks without cancellation support.
17. Benchmarking strict priority with an unbounded HIGH loop lacking deadlines.
18. Using message priority instead of version guards for same-aggregate events.

## 21. Scenario Exercises with Answers

**Q1.** A RabbitMQ 4.3 quorum queue continuously holds Ready HIGHs while LOWs wait. Can LOW wait indefinitely?

**A:** Yes. Strict priorities 0–31 can prevent LOW from ever being picked while HIGH backlog stays non-empty. Minimum LOW capacity or a fair scheduler is needed.

**Q2.** Do classic priority queues share quorum 4.3's strict priority behavior?

**A:** No. Classic uses sub-queues and delivery cycles preventing total selection starvation, yet makes no business SLA promises.

**Q3.** How does RabbitMQ 4.2 quorum differ from 4.3 on priority?

**A:** 4.2 has two normal/high buckets with a 2 HIGH : 1 normal ratio under suitable conditions; 4.3 has 32 strict levels.

**Q4.** Quorum 4.3 receives LOW with priority 0 and an unset-priority message. What priority does the second message get?

**A:** 4, higher than LOW 0. Classic treats unset as 0.

**Q5.** With `prefetch=20`, a consumer holds 20 LOWs Unacked when HIGH arrives. Does the broker recall those 20 LOWs?

**A:** No. Already-delivered messages are never preempted when HIGH arrives.

**Q6.** Does `prefetch=1` guarantee HIGH executes in under 1 ms?

**A:** No. HIGH still waits behind one running LOW, network RTT, and downstream latency.

**Q7.** What does `basic.qos(0)` mean?

**A:** No prefetch count limit (unlimited); it does not disable consumption.

**Q8.** Consumer priority 10 ACKs very fast; is consumer priority 0 guaranteed 10% of messages?

**A:** No. Low-priority consumers can starve while the high-priority group remains available.

**Q9.** To guarantee LOW completes at least 5/s even when HIGH overloads, what is required?

**A:** Dedicated LOW capacity or an enforced scheduler quota, plus reserved downstream bottleneck capacity and measuring LOW commits/s.

**Q10.** Separate LOW workers exist, yet HIGH takes every DB connection. Does LOW have a minimum service guarantee?

**A:** Not yet. Contention must be bounded at the DB/API bottleneck itself.

**Q11.** Does RabbitMQ automatically raise LOW's priority after waiting 10 minutes?

**A:** No. Aging requires application/workflow logic, safe republishing/migration, and idempotency.

**Q12.** Does `Ready=0` prove both HIGH and LOW were processed?

**A:** No. Messages may be Unacked, buffered in clients, expired/dead-lettered, or prematurely ACKed.

**Q13.** LOW p95 wait is 1 minute, yet oldest LOW age is 2 hours. Can we claim there is no starvation?

**A:** No. Monitor max/oldest age, zero-service gaps, and deadline misses.

**Q14.** Lowering prefetch 8→1 improved HIGH p99 yet reduced overall throughput. Should we automatically roll back?

**A:** Not necessarily. Evaluate both HIGH and LOW SLOs; consider queue splitting or scaling capacity.

**Q15.** Why is `newFixedThreadPool(4)` insufficient to protect memory under large prefetch?

**A:** Java's fixed thread pool uses an unbounded task queue by default. Use semaphores/bounded executors and tuned prefetch.

**Q16.** LOW is NACKed `requeue=false` with no DLX configured. Does it automatically land in a DLQ?

**A:** No. The message may be discarded; valid DLX routing and destination queues are required.

**Q17.** Why is a test loop "send HIGH until LOW finishes" dangerous?

**A:** Under strict priority, the test may never stop and can overload the broker. Always use duration/message caps and cleanup.

**Q18.** Two HIGH consumers and one LOW consumer per pod across four pods. What is the max configured subscription count?

**A:** Eight HIGH and four LOW when all listeners are active. Size downstream quotas for the entire deployment.

**Q19.** v1 LOW and v2 HIGH share an `orderId`. Is version order preserved in a priority queue?

**A:** No. Use ordered lanes, `aggregateVersion` guards, or a durable inbox for gaps.

**Q20.** Why can LOW business commits stall long-term even though classic queues have anti-starvation cycling?

**A:** Failing/slow workers, HIGH saturating dependencies, retries, or missing quotas; queue-level fairness does not guarantee business completion.

**Q21.** A report shows only HIGH p99=150 ms without measuring LOW. Is that enough to pick production prefetch?

**A:** Not yet. You need LOW oldest age, latency, commit rates, HIGH/LOW backlogs, and downstream saturation.

**Q22.** On quorum 4.3, do requeued messages always dispatch at their original priority?

**A:** No. Returned messages follow a separate returned-order queue; separate first deliveries from redeliveries when measuring.

## 22. Pre-Production Checklist

- Verified **RabbitMQ version, queue type, and version-specific priority behavior**?
- Explicitly set priorities, especially given quorum's default of 4 for unset properties?
- Separate SLOs for HIGH and LOW, covering p95/p99, oldest LOW age, and deadlines?
- Distinguished LOW Ready starvation from HIGH waiting behind Unacked LOWs?
- Configured finite prefetch, never confusing `0` with "deliver none"?
- Benchmarked prefetch 1/2/4/8 under realistic workloads across multiple runs?
- Bounded executors, message byte limits, and in-flight caps in place?
- If LOW needs guaranteed share, implemented separate queues/pools or quota-enforcing schedulers?
- Reserved **DB/API/CPU** capacity for LOW at actual bottlenecks?
- Minimum LOW replicas/slots protected against autoscaling to zero during HIGH bursts?
- Tested HIGH floods on quorum 4.3 and measured LOW starvation?
- Evaluated classic cycling knowing it does not guarantee business SLAs?
- If using consumer priority, accounted for low-priority consumer starvation?
- Per-class metrics: Ready, Unacked, p99, oldest age, zero-service gap, commits/s?
- Publisher confirms, mandatory returns, and outbox where required by contract?
- Consumer ACK after commit, `eventId` idempotency, and version guards where needed?
- Delayed retries/budgets, valid DLX/DLQ, no requeue storms?
- TTL/overflow aligned with retention without silent drops?
- Tested connection loss, consumer cancellation, and quorum failover in an isolated environment?
- Least-privilege permissions, TLS, secret management, and DLQ data security?
- Alert thresholds and runbooks ready when LOW oldest age breaches SLOs?
- Rollback plan ready if prefetch/quota adjustments degrade HIGH or LOW?

## 23. Summary

**In RabbitMQ, priority is a message-delivery selection policy, not a guarantee that every message finishes by its deadline.** Keep two distinct problems clear:

- **LOW starvation:** With **quorum queues since RabbitMQ 4.3**, strict priorities 0–31 can stall LOW indefinitely while HIGH stays Ready. Classic priority queues cycle across sub-queues at the queue layer, yet still require measuring business SLAs.
- **HIGH delayed behind prefetched LOW:** Already-delivered Unacked LOWs are not revoked when HIGH arrives. Lowering prefetch lets the broker pick HIGH on subsequent dispatches, without preempting active tasks.

To serve both HIGH and LOW reliably:

1. Set **bounded prefetch** and measure impact under identical workloads per priority class.
2. Choose **reserved LOW capacity** or fair schedulers when LOW has strict age/throughput minimums.
3. Reserve quotas at **downstream bottlenecks**, not merely consumer thread counts.
4. Measure **LOW oldest age, zero-service gaps, HIGH/LOW p95/p99, and business commits**, not queue length alone.
5. Maintain publisher confirms, manual/Spring AUTO ACK after commit, retry/DLX, quorum durability, and idempotency so starvation never turns into event loss.

**Crucial operational question:** *When HIGH arrives continuously, does LOW have a guaranteed minimum share of processing resources and metrics proving commits occurred—or do we only know the broker is handing out more HIGHs?*

### Official References

- [RabbitMQ — Priority Support in Queues: Classic vs Quorum, Starvation, Prefetch](https://www.rabbitmq.com/docs/priority)
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch)
- [RabbitMQ — Consumer Priorities](https://www.rabbitmq.com/docs/consumer-priority)
- [RabbitMQ — Consumers and Consumer Capacity](https://www.rabbitmq.com/docs/consumers)
- [RabbitMQ — Quorum Queues: Strict Priorities 4.3+, Returned Messages](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Classic Queues](https://www.rabbitmq.com/docs/classic-queues)
- [RabbitMQ — RabbitMQ 4.3 Release Highlights (2026)](https://www.rabbitmq.com/blog/2026/04/23/rabbitmq-4.3-release)
- [RabbitMQ — Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Negative Acknowledgements](https://www.rabbitmq.com/docs/nack)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms)
- [Spring AMQP — Listener Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html)
- [Spring AMQP — Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)
- [Spring AMQP — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)
- [Spring AMQP — Choosing a Listener Container](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/choose-container.html)
