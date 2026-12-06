# Load Testing Under Timeouts, Retries, or Partial Node Unavailability

## 1. Why Normal Load Tests Are Not Enough

A Java application may serve 1,000 requests/second while every NoSQL node is healthy, yet experience a sudden performance collapse when even one node slows down or loses connectivity. Under those conditions, driver timeouts, connection pools, node selection policies, and retries all interact on the system. Long-waiting requests tie up threads, connections, or memory, while retried requests heap extra load onto the remaining healthy nodes.

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, it is essential to understand how Java applications access MongoDB (document), Redis (key-value), Cassandra (wide-column), and Neo4j (graph) while operating in a degraded state. The objective of this lesson is to **measure performance, availability, and data correctness under controlled faults**, enabling sound choices for timeouts, retries, and load distribution.

Three central scenarios:

- **Timeout**: a stage exceeds its wait threshold, so the application receives no timely result. A client-side timeout does not prove the database did not execute the operation.
- **Retry**: the application or driver sends another attempt after an error considered transient. Retries can rescue requests yet also amplify traffic and duplicate side effects.
- **Partial unavailability**: one or more replicas, shards, coordinators, or routing nodes become unresponsive while the remaining nodes can still serve some queries.

A meaningful load test must answer simultaneously: **do users still receive timely results, how much useful work does the system still complete, is the data accurate, and how long does post-fault recovery take?**

## 2. Define the Exact Fault Being Tested

Never lump every form of degradation under the label "node down." Distinct fault types behave differently.

| Fault type | Observable symptoms | What to verify |
|---|---|---|
| Hard node stop (*fail-stop*) | Connection loss or topology change | How fast does the driver detect failure and pick a replacement node? |
| Live but very slow node | Requests hang until timeout, queues grow | Do deadlines and pools prevent holding resources too long? |
| Increased network latency | p95/p99 rises, RTT fluctuates | Are retries triggered prematurely, creating extra load? |
| Packet loss / flaky connections | Timeouts mixed with successful outcomes | Do retries accurately classify transient failures? |
| Partition among subset of nodes | Some replicas/shards cannot communicate | How do read/write consistency and quorum availability change? |
| Primary/leader change | Brief write interruption, rerouting | Does the client refresh topology and bound retries sensibly? |
| Overload rather than network fault | Pool exhaustion, deep queues, timeouts | Do retries turn a brief spike into sustained congestion? |

**Distinguish slow faults from disconnect faults.** Immediate disconnects fail fast; slow nodes are often deadlier because requests tie up resources until timeout. A test suite that only stops nodes misses this failure mode completely.

Specify faults with reproducible parameters: target node or zone, affected service, failure probability, injected latency, packet loss rate, start/end timestamps, and recovery mechanism. Separate faults on **client → database** paths from **database node → node** paths, since consistency and election consequences can differ.

## 3. Distinguish Logical Requests from Physical Attempts

One user-facing API request is **one logical operation**. HTTP clients, Java services, resilience libraries, and database drivers can generate multiple **physical attempts**.

```mermaid
sequenceDiagram
    participant U as Client
    participant A as Java API
    participant D as NoSQL driver
    participant N1 as Node 1
    participant N2 as Node 2
    U->>A: GET /orders (1 logical request)
    A->>D: Read
    D->>N1: Attempt 1
    N1--xD: Timeout
    D->>N2: Attempt 2
    N2-->>D: Success
    D-->>A: Result
    A-->>U: 200 OK
```

For example, suppose a system receives **200 logical requests/second**. If 25% fail on the first try and retry once, with no further retries:

- Initial attempts: 200 attempts/second.
- Additional attempts: 50 attempts/second.
- Total: **250 attempts/second**, a 25% load increase hitting the database path.
- **Retry amplification = 250 / 200 = 1.25**.

If the driver retries on its own, the service retries, and an upstream gateway retries too, maximum attempts can multiply. For example, three layers each allowing up to three attempts (including the first) can produce up to **27 attempts at the innermost layer** for one logical operation in the worst case, depending on nesting. Never take one layer's retry count and assume it represents system-wide retries.

### Metrics That Must Be Separated

| Metric | Meaning |
|---|---|
| `logical_requests_total` | Total user-requested operations |
| `logical_success_total` | Operations completed accurately, on time, per API contract |
| `logical_failure_total` | Operations returning errors, timing out, or exceeding deadlines |
| `db_attempts_total` | Total physical operations actually sent to the database |
| `db_retry_total` | Retry count, broken down by reason |
| `db_attempt_duration` | Latency per attempt, including failed attempts |
| `api_request_duration` | End-to-end latency of one logical request |
| `inflight_requests` / `pool_pending` | Waiting requests and connection pool queues |
| `duplicate_effect_total` | Duplicate side effects detected in write tests |

From these, calculate:

```text
Logical success rate = logical_success_total / logical_requests_total
Goodput              = logical_success_total / measurement_duration (seconds)
Retry amplification  = db_attempts_total / logical_requests_total
Error rate           = logical_failure_total / logical_requests_total
```

**High physical throughput does not mean good performance.** If the database processes 500 attempts/second while finishing only 100 useful logical operations, the system is burning most of its capacity on retries.

## 4. Set Measurement Targets and Pass Criteria Before Running

Choose **business SLOs** as the baseline and translate them into observable thresholds. Illustrative example for an order-read API (actual thresholds must be approved by product owners):

| Attribute | Example test target |
|---|---|
| Offered load | 120 logical requests/second, held steady during fault injection |
| Latency | End-to-end p95 under 800 ms during permitted system degradation |
| Deadline | Every request must finish within 1,500 ms |
| Success rate | At least 99% within the predefined measurement window |
| Retry amplification | At most 1.30 under the permitted fault scenario |
| Recovery | After fault removal, p95 and goodput return to baseline within 2 minutes |
| Correctness | Zero cross-tenant results, missing filters, or duplicate writes |

These values are **illustrative design criteria for experiments**, not universal SLOs for every NoSQL system. For example, losing quorum may make a write target architecturally impossible; record the architectural boundary accurately rather than blaming timeout settings alone.

Define explicit SLO windows: baseline, fault detection window, degraded steady state, and recovery phase. Blending all phases into one average hides how long users suffered degradation.

## 5. Design Phased Fault-Load Tests

Keep **query types, datasets, key/partition distributions, concurrency, and offered request rates identical** to isolate causality.

| Phase | Example duration | Action | Data to collect |
|---|---:|---|---|
| Warm-up | 3 minutes | Warm up pools/JIT/caches | Do not use for SLO conclusions |
| Baseline | 2 minutes | All nodes healthy | p50/p95/p99, goodput, CPU, bytes, pools |
| Fault onset | First 30–60 seconds | Inject fault on one node/network link | Time to detect, error spike, queue growth |
| Degraded steady state | 3 minutes | Sustain fault condition | Useful throughput, retries, timeouts, consistency |
| Recovery | 5 minutes | Remove fault / restart node | Time to recover, backlog, topology, post-fault latency |

Durations are examples. For systems with lengthy elections or rebalances, extend windows to observe full behavior; never stop a test the instant a node reports *healthy*.

A basic test matrix:

1. **T0 – Fault-free:** establish baselines across multiple load levels, both below and near operating limits.
2. **T1 – Slow-responding node:** inject 100–500 ms on one link; measure p95/p99 and pool retention.
3. **T2 – Intermittent timeouts:** delay a fraction of requests past the timeout; inspect whether retries and jitter cause load spikes.
4. **T3 – Stop one node:** measure driver topology detection, routing changes, and capacity loss.
5. **T4 – Partial network partition:** measure impact on quorums, replicas, partitions, and shards; note which subsets remain accessible.
6. **T5 – Recovery:** track load acceptance, backfill/rebalance, latency, and errors after the node returns.
7. **T6 – Elevated load under fault:** find the collapse threshold and required load-shedding levels rather than testing nominal load alone.

Run fault injection only in authorized, isolated, and recoverable test environments. Mark fault-injection and recovery timestamps in logs and charts to align with metrics.

### 5.1. Offered Load Differs from Achieved Goodput

In a **closed-loop** model, virtual users send the next request only after the prior request finishes. When latency climbs, actual request rate drops; charts can look deceptively calm simply because the system receives less work.

In an **open-loop** or *constant arrival rate* model, the generator sends at a fixed rate even when requests slow down. This exposes queuing and bottlenecks clearly, though you must verify the **load generator actually sustains the rate**. If the generator runs out of CPU or VUs, dropped iterations mean the test no longer maintains the intended load.

Measure both **offered load** (intended/sent requests) and **achieved goodput** (requests succeeding within SLO), never server RPS alone.

### 5.2. Avoid Distortion from Coordinated Omission

If a load generator waits for slow requests to finish before sending subsequent ones, periods when the system stalled are undersampled. Use appropriate arrival-rate generators and track unsent requests, timed-out requests, and queue wait durations. Reporting p95/p99 over successful requests alone can look rosy while most users fail; always report **latency alongside success and error rates**.

## 6. Timeouts Must Fit Within the End-to-End Budget

A Java API typically stacks several wait thresholds:

```text
Client/Gateway deadline
  └── Java API request budget
        ├── thread / connection pool wait
        ├── driver server selection / connection acquisition
        ├── database attempt 1
        ├── backoff before retry
        └── database attempt 2...
```

Never stack independent timeouts whose sum exceeds the user's deadline. For instance, an API with a 1.5-second budget, three database attempts at 1 second each, plus pool waits and backoff will routinely miss its deadline even though each setting looks "reasonable."

Start budgeting from:

```text
D_remaining = D_end_to_end - elapsed
T_attempt <= D_remaining - reserved_response_time
Σ(attempt_wait + backoff + queue_wait) <= total_request_budget
```

In Java, use a monotonic clock such as `System.nanoTime()` to track elapsed duration; use wall-clock timestamps for logs and incident correlation. Pass remaining budget down as the driver's actual timeout; a service-level deadline check does not automatically abort a hung I/O call.

Distinguish timeout types:

- **Connect timeout**: waiting to establish a network connection.
- **Server selection/routing timeout**: waiting to select an eligible node for the operation.
- **Pool acquisition timeout**: waiting for a connection when the pool is full.
- **Socket/read/request timeout**: waiting for response bytes or operation completion from the server, depending on the driver.
- **Database-side execution limit**: server-side execution cap where supported by the engine.
- **End-to-end deadline**: total time the caller is willing to wait.

These timeouts do not substitute for one another. Lowering connect timeout will not stop a slow query running over an already-open connection.

## 7. Retries: Pick Safe Operations and Bound Scope

### 7.1. Classify Outcomes Before Retrying

| Scenario | Retry? | Reason |
|---|---|---|
| Idempotent read hits transient network error | Possibly | Typically safe for side effects if budget remains |
| Node selection fails during failover | Possibly | Replacement node may be ready after topology refresh |
| Server reports overload/throttling | Conditionally | Must honor backoff, `Retry-After` if provided, and load limits |
| Syntax/validation error | No | Resending the same request will not fix the error |
| Authentication/authorization error | No | Not a transient fault suited to retries |
| Non-idempotent balance/counter increment | Never automatically | Risks applying side effects twice |
| Client timeout after sending write without ACK | Only with safety guard | Execution outcome is **unknown**; the write may have committed |

**Idempotent** means executing the same operation multiple times yields the same intended observable state. `SET key value` is usually safer to retry than `INCR key` or "create new payment"; still check side effects, data versions, and emitted events.

For critical writes, use **idempotency keys**, unique constraints, conditional writes/CAS, or suitable transactions. When a write outcome is unknown, reconcile via business identity rather than resending blindly.

### 7.2. Cap Retry Budgets and Use Exponential Backoff with Jitter

A sound policy normally includes:

- **Max attempts**: total tries including the initial one; e.g., 3 attempts means at most 2 retries.
- **Deadline**: skip retrying if remaining time cannot support a meaningful attempt.
- **Exponential backoff with jitter**: prevents all clients from retrying in lockstep after 100 ms.
- **System-wide retry budget** (ratio or cap): stops retries from consuming all capacity.
- **Circuit breaker / load shedding** for sustained downstream outages; protects pools and bounds wasted work.
- **One primary retry coordinator**, or explicitly partitioned budgets across gateway, service, and driver.

Circuit breakers do not fix failures; when open, they fail fast to relieve load on the struggling dependency. During recovery, admit controlled probes before ramping traffic back up. Track rejected requests and recovery rate, not merely reduced timeouts.

### 7.3. Java Example: Idempotent Read with a Shared Deadline

The example below illustrates a **service-layer policy**. It retries only errors classified as `TransientReadFailure`, sharing a deadline and jittered backoff. `readOnce` must translate `remaining` into an actual driver timeout for the deadline to take effect.

```java
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

@FunctionalInterface
interface TimedRead<T> {
    T readOnce(Duration remaining) throws Exception;
}

class TransientReadFailure extends Exception {
    TransientReadFailure(String message, Throwable cause) {
        super(message, cause);
    }
}

final class ReadRetry {
    static <T> T execute(
            TimedRead<T> read,
            Duration totalBudget,
            int maxAttempts) throws Exception {

        if (totalBudget.isZero() || totalBudget.isNegative()
                || maxAttempts < 1) {
            throw new IllegalArgumentException("Invalid retry policy");
        }

        long deadline = System.nanoTime() + totalBudget.toNanos();

        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            long remaining = deadline - System.nanoTime();
            if (remaining <= 0) {
                throw new TimeoutException("Request deadline exceeded");
            }

            try {
                // Driver must apply remaining to bound actual I/O.
                return read.readOnce(Duration.ofNanos(remaining));
            } catch (TransientReadFailure transientError) {
                if (attempt == maxAttempts) {
                    throw transientError;
                }

                long timeLeft = deadline - System.nanoTime();
                if (timeLeft <= 0) {
                    throw new TimeoutException("Retry budget exhausted");
                }

                // Exponential backoff capped at 200 ms with full jitter.
                long capMs = Math.min(200L, 40L << Math.min(attempt - 1, 2));
                long capNs = Math.min(
                    TimeUnit.MILLISECONDS.toNanos(capMs), timeLeft);
                if (capNs <= 0) {
                    throw new TimeoutException("No time for retry");
                }
                long delayNs = ThreadLocalRandom.current()
                    .nextLong(capNs + 1);
                try {
                    TimeUnit.NANOSECONDS.sleep(delayNs);
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    throw interrupted;
                }
            }
        }
        throw new IllegalStateException("Unreachable");
    }
}
```

This illustrates the mechanism, not a full resilience library. Production code needs metrics, driver-specific exception classification, correlation-ID logging, concurrency limits, and I/O-level deadline propagation. If the driver already enables retries, include hidden driver attempts in the budget rather than blindly layering retries at both levels.

## 8. Characteristics of Each NoSQL System

### 8.1. MongoDB: Server Selection, Failover, and Retryable Writes

A MongoDB replica set has a **primary** and secondaries. When the primary becomes unreachable, writes pause while the fault is detected and a new primary is elected; reads depend on the configured **read preference**. In sharded setups, a failing shard affects queries touching that shard while other shards keep serving.

What to measure:

- Time for the driver to locate a primary/suitable node; error counts during elections.
- Impact of `serverSelectionTimeoutMS`, connect timeouts, and socket/request timeouts.
- Read/write retry counts, post-deadline completions, and recovery delay after the new primary is ready.
- Read results under different read preferences/read concerns; never assume secondary reads reflect the latest writes.
- `writeConcern` impact when fewer acknowledging members remain; inspect failures to satisfy write concern.

MongoDB supports **retryable reads/writes** under specific conditions and operation types, which the driver can execute. Never assume every write or multi-step workflow is automatically idempotent. For multi-operation transactions, monitor driver error labels and retry rules; any retried callback must be safe with respect to external side effects.

Combine driver pool, server selection, command event, and replica-set metrics. Separate *unable to select primary* errors from slow queries running on a healthy primary.

### 8.2. Redis: Timeouts, Promotion, and Affected Key Ranges

Redis normally serves commands fast, yet **one slow Redis node**, a congested pool, or dropped links can trigger floods of application timeouts. Failover mechanics depend on Sentinel, Cluster, replication, and client configs; never assume any replica automatically steps in for a lost node.

In Redis Cluster, keys map to **hash slots**. When a slot's owner is unavailable or migrating, only part of the keyspace may be impacted; clients must handle routing/redirects (`MOVED` or `ASK`) per protocol.

What to measure:

- Success rate per key group / hash slot, not overall averages alone.
- Client topology/failover refresh time and reconnect counts.
- Latency growth when retrying repeatedly against the same node/slot.
- Ambiguous write outcomes after timeouts: `INCR`, `LPUSH`, or side-effecting commands may execute twice.
- Replication lag and potential data loss during failover under your exact config.

Never benchmark only `GET` on one key and claim Redis Cluster survives a node outage. Distribute keys across slots and include hot keys.

### 8.3. Cassandra: Consistency Level, Coordinators, and Replicas

Cassandra replicates each partition; any node can act as coordinator for a request. When a replica slows or fails, outcomes depend on **replication factor**, **consistency level**, replica state, and coordinator selection.

Example with RF=3:

- With `LOCAL_ONE`, reads/writes can still succeed if at least one eligible replica responds, though freshness and consistency guarantees differ from `LOCAL_QUORUM`.
- With `LOCAL_QUORUM` in a single datacenter at RF=3, **2 replicas** must respond for the requested consistency. If only one eligible replica remains, queries fail to reach quorum.
- `LOCAL_QUORUM` in multi-datacenter setups evaluates against the **local datacenter**; never treat the entire cluster as one flat replica group.

Distinguish **read timeout**, **write timeout**, **unavailable**, and **overloaded**, as each carries distinct meaning. Retry policies and *speculative execution* can dispatch extra attempts to alternate coordinators, adding load. Enable speculative execution only for operations marked **idempotent** by the driver and when load/cost trade-offs fit.

Track driver metrics (latency, retries, pools), node status, tombstones, compaction, hinted handoff, and partition skew. Never treat page-size tuning as a fix for quorum failures.

### 8.4. Neo4j: Routing, Leader Switches, and Transaction Retries

In Neo4j clusters, routing to writers or readers governs availability; during a writer/leader switch, in-flight transactions may fail transiently. The driver refreshes routing tables and **managed transactions** may retry transient errors per policy.

What to measure:

- Routing refresh duration and write recovery time after leader switches.
- Read/write transaction failure rates by query type.
- Latency of large graph queries when one node is missing or survivors shoulder extra load.
- Number of transaction callback re-executions and external side effects.
- Impact of bookmarks / causal consistency or read routing on result freshness.

Never place non-idempotent external side effects (sending emails, charging external systems) directly inside a transaction callback that the driver can rerun without deduplication guards.

### 8.5. Comparison Table of What to Verify

| System | Main impact path on single-node fault | Priority metrics / checks |
|---|---|---|
| MongoDB | Replica set election, primary selection, shard availability | Time to primary, selection errors, write concern, retries |
| Redis | Cluster slot ownership, reconnects, replica promotion | Per-slot errors, failover time, duplicate commands, replication lag |
| Cassandra | Coordinator/replica, consistency level, speculative attempts | Timeouts/unavailable per CL, retries, read/write p99 |
| Neo4j | Routing table, writer switch, transaction retries | Routing refresh, transient failures, transaction attempts |

## 9. Load Testing with k6 Alongside Fault Injection

The following script sends **120 scheduled GET requests/second** for 12 minutes. This is a **read-only** scenario for a Java API; a separate fault-injection tool acts on one node during a recorded window.

```javascript
import http from 'k6/http';
import { check } from 'k6';
import { Counter } from 'k6/metrics';

const logicalFailures = new Counter('logical_failures');

export const options = {
  scenarios: {
    orders_read: {
      executor: 'constant-arrival-rate',
      rate: 120,
      timeUnit: '1s',
      duration: '12m',
      preAllocatedVUs: 300,
      maxVUs: 600,
    },
  },
};

export default function () {
  const res = http.get(
    __ENV.API_URL + '/orders?limit=20',
    {
      timeout: '2s',
      tags: { operation: 'orders_read' },
    }
  );

  const ok = check(res, {
    'HTTP 200': (response) => response.status === 200,
  });

  if (!ok) logicalFailures.add(1);
}
```

Running the example:

```bash
k6 run -e API_URL=http://localhost:8080 load-orders.js
```

k6 measures client-side HTTP request outcomes. If the Java service retries database calls internally, **k6 cannot observe database attempt counts**. Pull `db_attempts_total` and `db_retry_total` from the service/driver to correlate with k6's logical request count. Watch `dropped_iterations`; if it rises, the generator failed to sustain the target arrival rate.

Inside a 12-minute run, for instance:

1. Minutes 0–2: baseline.
2. Minutes 2–6: inject controlled latency or isolate one node.
3. Minutes 6–12: remove fault and observe recovery and backlog draining.

This is only a structural timeline; rigorous tests add separate warm-up and multiple repetitions. Annotate exact fault-start and recovery times to slice metrics by phase. If the end-to-end latency SLO is 1.5 seconds, a 2-second k6 timeout helps distinguish **SLO breaches** from **client timeouts**; add checks on response duration to track SLO compliance directly. This script uses HTTP 200 as technical success and should add payload correctness checks.

For write tests, build a dedicated script with controlled test data, idempotency keys, and post-test record reconciliation; never replay write retries against live business data.

## 10. Collect Observability Across All Three Layers

API logs alone miss root causes. Synchronize clocks across machines, propagate a correlation ID per logical request, and link attempts via traces/spans.

| Layer | Must capture |
|---|---|
| Load generator | Offered rate, executed iterations, dropped iterations, latency for all requests, timeouts/errors |
| Java service | HTTP p50/p95/p99, goodput, retries, deadline exhausted, threads/heap/GC, connection pool wait/usage |
| NoSQL driver | Attempt latency, selected node, reconnects, error reasons, topology changes, retry counts |
| Database nodes | CPU, memory, I/O, connection counts, queues, replication/rebalance/compaction, per-node errors |
| Data | Verified read values, duplicate write counts, consistency invariants, actual records created |

Safe metric tags include `db.system`, `operation`, `outcome`, `failure.type`, `attempt.kind`, and `phase`. **Never attach raw queries, user IDs, or arbitrary keys as metric tags** due to high cardinality. Keep per-request details inside access-controlled, sanitized traces/logs.

On dashboards, place side by side:

- Offered RPS, successful logical RPS, and physical database attempts/s.
- End-to-end p50/p95/p99 **alongside error/timeout rates**.
- In-flight requests, queue depth, pool waits, and circuit-breaker states.
- Java CPU/GC/heap and resource usage on surviving database nodes.
- Election events, routing refreshes, healthy node counts, and recovery times.

Archive results alongside Java/driver versions, timeout/retry/consistency configs, topology diagrams, data seeds, pool settings, read/write ratios, and fault-injection timestamps. Without this metadata, results are not reproducible.

## 11. Common Pitfall Conclusions

| False conclusion | Why it is wrong | How to verify |
|---|---|---|
| "p95 is fine because we only timed 200 responses" | Timed-out requests were dropped from the sample | Report latency and failure rate over the same window |
| "Driver retry succeeded so there was no incident" | Retries raise latency, attempts, and duplicate-write risk | Measure attempts/logical op, p99, and correctness |
| "One node died yet RPS stayed steady" | Traffic may only have touched healthy partitions/slots | Break down by shard/slot/partition and key distribution |
| "Timeout means the write didn't happen" | ACK may be lost after commit | Verify state via idempotency key |
| "Adding retries improves availability" | Under overload, retries create congestion spirals | Compare off/low/high retries at the same offered load |
| "Enabling LOCAL_ONE replaces quorum" | Alters consistency guarantees, not just speed | Check business requirements and read/write consistency |
| "Node healthy again means recovered" | Rebalance, caches, replication, and backlogs still burn resources | Wait for goodput, p95, lag, and backlogs to stabilize |
| "One passing run meets the SLO" | Network, cache, and failover variance is high | Repeat runs and report distributions and test conditions |
| "Raising timeouts eliminates errors" | Holds more requests longer, exhausting pools | Watch queuing, concurrency, and total deadlines |
| "All timeouts are the same" | Connect, server-selection, pool, and query timeouts have distinct causes | Classify errors by phase and exception source |

When interpreting results, never conclude "the system survives losing a node" if the test actually exercised only one read type, a narrow key set, and a single failover instant.

## 12. Hands-On Exercise: Order Read/Write API Under NoSQL Degradation

**Context:** A Java service exposes `GET /orders/{id}` and `POST /orders`. Baseline target is 200 logical requests/second, 80% reads and 20% writes. Data sits on a replicated topology; exact settings depend on the chosen NoSQL store.

### Part A — Setup and Execution

1. Define SLOs: p95 latency, success rate, deadline limit, recovery target, and data correctness invariants.
2. Instrument metrics for logical requests, database attempts, retries, error types, pools, and CPU/heap.
3. Measure baseline at 200 requests/second, then inject **one delayed node**, measuring tail latency and retry amplification.
4. Inject **one unavailable node**, recording detection time and outcomes by query type and key.
5. Clear the fault and wait for topology and metrics to stabilize.
6. Compare three policies under identical load: no service retries, max one retry, max two retries—accounting for driver-level retries too.
7. For writes, use idempotency keys; reconcile created business entities against logical successes, timeouts, and unknown outcomes.

### Part B — Analyze Hypothetical Metrics

Suppose during one test minute:

- 12,000 logical requests were sent.
- 11,400 requests succeeded on time.
- 15,000 physical database attempts occurred.
- Of the failures, 400 were timeouts and 200 were other errors.
- 9,000 of the 11,400 successful requests finished under 400 ms.

Calculate:

```text
Logical success rate = 11,400 / 12,000 = 95%
Goodput              = 11,400 / 60 = 190 requests/second
Retry amplification  = 15,000 / 12,000 = 1.25
Error rate           = 600 / 12,000 = 5%
```

**You cannot conclude p95 is under 400 ms** from "9,000 successful requests under 400 ms"; that is only ~78.9% of successful requests. You need the full latency distribution and must specify how timed-out requests are accounted for in latency evaluations.

Also answer: if those 400 timeouts happened after the database executed `POST`, how many orders were actually created? Are all write retries safe? If `maxAttempts` increases from 2 to 3, does the database still have enough capacity? Answering requires measurements and deduplication guards—never HTTP status codes alone.

### Part C — Deliverables

The report must include at minimum:

- Fault type, target node/zone, onset and recovery timestamps, topology, driver/version, and timeout/retry/consistency settings.
- Charts comparing baseline, degraded, and recovery phases for latency, goodput, error rate, and retry amplification.
- Read/write data correctness counts, including unknown write outcomes.
- Bottleneck analysis across pools, queues, JVM, and each database node.
- Decision to keep or adjust retry/timeout policies backed by measurements and explicit test limitations.

## 13. Pre-Approval Configuration Checklist

- [ ] Read/write workload, key distribution, and topology match expected traffic.
- [ ] Baseline, fault onset, degraded steady state, and recovery phases are all captured.
- [ ] Load generator sustains offered rate; `dropped_iterations` is verified.
- [ ] Logical success, goodput, tail latency, attempt counts, and retry amplification are measured.
- [ ] End-to-end deadlines encompass pool waits, attempts, backoffs, and response writing.
- [ ] Retries apply only to transient errors, with explicit max attempts, backoff, jitter, and budgets.
- [ ] Write retries are safe or backed by idempotency and outcome reconciliation.
- [ ] Availability is verified against actual consistency levels, routing, shards, or slots.
- [ ] Recovery duration is judged by p95, goodput, and backlogs—not node health alone.
- [ ] Configurations, measured data, and conclusion limits are documented.

## 14. Practical Conclusion

To benchmark NoSQL performance under faults, trace **from every logical request down to every physical attempt**, including timeouts and failed retries. A system is genuinely fault-tolerant when it sustains **accurate, timely** outcomes, bounds retry-induced load, and recovers measurably once the failing component returns.

Timeout, retry, consistency, and routing choices all hinge on business requirements and the mechanics of MongoDB, Redis, Cassandra, and Neo4j. Use controlled experiments, end-to-end metrics, and data correctness checks to decide—rather than optimizing solely for nominal throughput or average latency.
