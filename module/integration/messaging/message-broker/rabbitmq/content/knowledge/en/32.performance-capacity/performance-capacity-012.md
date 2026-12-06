# Soak Testing, Burst Testing, and Backlog Drain Recovery Time

## Learning Objectives

After this lesson, you will be able to:

1. Design three RabbitMQ load-test suites: **soak/endurance tests**, **spike/burst tests**, and **backlog recovery/drain tests**.
2. Distinguish **queue publish ingress**, **delivery rate**, **successful consumer ACK rate**, publisher confirms, redeliveries, queue depth, and business completions—avoiding capacity claims from a single metric.
3. Calculate **backlog accumulation** when arrivals exceed completions, and **drain time** while clearing backlog concurrently with ongoing new arrivals.
4. Use the official **RabbitMQ PerfTest** tool to model message sizes, publish/consume rates, connection counts, publisher confirms, manual ACKs, and multi-phase rate profiles.
5. Write a Java/AMQP 0-9-1 harness for phased load injection, confirm verification, and completion counting; use Spring AMQP/Micrometer to measure real processing latency.
6. Identify bottlenecks across CPU, RAM, disk I/O, disk/memory alarms, leaders/replicas, prefetch, connections, consumer databases, retry/DLX, and stream consumer lag.
7. Define repeatable pass/fail criteria: warm-up, windowed sampling, P95/P99 SLOs, recovery deadlines, integrity/duplicate counts, resource headroom, and post-fault verification.

This lesson belongs to the **Performance and Capacity** chapter of module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`, covering asynchronous messaging with exchanges, queues, bindings, routing, Java or Spring AMQP, publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limits, security, and cluster operations.

> **Core principle:** Never judge RabbitMQ performance by peak messages/second over a few seconds. A resilient system must **sustain load over long durations**, **absorb short spikes**, **never silently drop messages**, and **drain accumulated backlogs within business deadlines** once consumers recover.

## 1. Three Load-Test Types Answer Three Distinct Questions

| Test Type | Load Shape | Primary Question | Risks Only Exposed by This Test Type |
| --- | --- | --- | --- |
| **Soak / endurance** | Steady across tens of minutes to hours | Do throughput, latency, and disk/RAM stay stable? | Memory leaks, WAL/compaction backlogs, connection churn, GC, disk creep |
| **Burst / spike** | Sharp jump for seconds/minutes then back to baseline | Does the system absorb spikes without breaching SLOs/alarms? | Blocked publishers, queue swells, consumer lag, confirm timeouts, retry storms |
| **Backlog recovery / drain** | Build backlog, then scale processing | How long to return to normal **while new traffic keeps arriving**? | Slow drain, DB overload on consumer scale-up, duplicates post-reconnect |

Soak and burst runs can share the same average throughput yet behave totally differently. An empty queue after 30 seconds does not ensure it stays healthy after two hours. A 20-second burst can blow P99 even while a 10-minute average looks clean.

### Lifecycle of a Meaningful Test

~~~mermaid
flowchart LR
    A["Provision topology<br/>and baseline"] --> B["Warm-up"]
    B --> C["Soak steady load"]
    C --> D["Burst / degraded consumer"]
    D --> E["Recovery / catch-up"]
    E --> F["Cool-down + integrity check"]
    F --> G["Report SLOs and bottlenecks"]
~~~

**Exclude warm-up from main steady-state results** if connection setup, JVM JIT, caches, and OS page cache exhibit transient startup latency. Conversely, if SLOs cover cold starts or failovers, run a **dedicated cold-start test** rather than hiding it from every report.

## 2. Mathematical Model: What Enters vs. What Truly Leaves the Queue?

Let:

- `λ(t)`: **queue arrival rate** at time `t`, measured on **one specific queue** post-exchange routing (messages/s).
- `μ_ack(t)`: rate of **successfully ACKed deliveries** leaving the work queue (messages/s), distinct from raw delivery rate.
- `Q_ready(t)`: ready messages.
- `Q_unacked(t)`: delivered messages awaiting consumer ACK.
- `B(t)`: incomplete queued work, roughly `ready + unacked` for work queues.

In a simplified model ignoring TTL, overflow, dead-lettering, cancellations, cross-flow requeues, and duplicate message counts:

\[
B(t+\Delta t)\approx
\max\left(0,\;B(t)+\lambda(t)\Delta t-\mu_{\mathrm{ack}}(t)\Delta t\right)
\]

More generally across multiple intervals with changing rates:

\[
B_{\mathrm{end}}\approx
\max\left(0,\;B_0+\sum_k \lambda_k \Delta t_k-
\sum_k \mu_{\mathrm{ack},k}\Delta t_k\right)
\]

**Crucial multiplier:** one producer emitting 1,000 messages/s into a fanout exchange bound to three queues feeds ~**1,000 messages/s into each queue**, not 1,000 total across all three. Sum across multiple publishers; for consumers sharing one queue, total ACK rate is the **sum** across consumers, bounded by DB/downstream limits.

### 2.1. Publish Rate Is Not ACK Rate

~~~mermaid
sequenceDiagram
    participant P as Producer
    participant X as Exchange
    participant Q as Queue
    participant C as Consumer
    participant DB as Business DB
    P->>X: basic.publish
    X->>Q: Route message
    Q-->>P: Publisher confirm ACK
    Q->>C: basic.deliver (unacked)
    C->>DB: Transaction / commit
    DB-->>C: Success
    C-->>Q: basic.ack
    Note over Q: Publisher confirm != consumer ACK
~~~

| Metric / Variable | Measurement Layer | Valid as `μ_ack`? |
| --- | --- | --- |
| Producer `sent` | Producer client | **No**; broker confirmation unknown |
| Publisher confirms `ACK` | Broker → producer | **No**; proves nothing about consumers |
| Queue `publish rate` | RabbitMQ broker | **No**; represents ingress `λ` once routing is accounted for |
| Queue `deliver rate` | RabbitMQ broker | **No**; includes unacked or repeated deliveries |
| Consumer ACK rate | Broker/consumer client | **Approximate**, when ACKs occur strictly post-business-commit |
| Business completion counter | Application | **More accurate** for business throughput when deduped and committed |
| Redelivery/requeue rate | Broker | **No**; signals duplicate work and overhead |

With `autoAck`, RabbitMQ never waits for consumer confirmation, so delivery rate does not measure successful business transactions. Reliable load tests use **persistent messages, publisher confirms, manual consumer acknowledgements**, plus event counts and idempotency checks.

### 2.2. Ready Differs from Unacked

~~~text
messages_ready                 : undelivered to consumers
messages_unacknowledged        : delivered, awaiting consumer ACK
messages = ready + unacknowledged (work queue)
~~~

Raising prefetch can drop `ready` fast while `unacked` climbs proportionally. That is **not** a drained backlog: unfinished work remains, and dropping consumer connections redelivers those messages. Recovery dashboards must watch both—**never declare backlog=0 just because `ready=0`**.

## 3. Backlog Drain Time Formula

At recovery start, the queue holds `B_0` incomplete messages. New traffic keeps arriving at `λ_{\mathrm{rec}}`, while consumers successfully ACK at `μ_{\mathrm{rec}}`:

\[
T_{\mathrm{drain}}\approx
\frac{B_0}{\mu_{\mathrm{rec}}-\lambda_{\mathrm{rec}}}
\quad\text{when}\quad
\mu_{\mathrm{rec}}>\lambda_{\mathrm{rec}}
\]

If `μ_rec ≤ λ_rec`, backlog **cannot drain** to 0 in that regime: the denominator is non-positive, yielding no finite recovery time.

**Assumptions:** nearly steady rates, no competing backlogs, representative message sizes and processing times, no disk/network throttling, and excluding retries/redeliveries/poison messages. In practice, sample per window and **integrate net drain rate**:

\[
\mathrm{net\_drain}(t)=
\mu_{\mathrm{ack}}(t)-\lambda(t)
\]

Find the earliest time when cumulative net drain since recovery reaches at least `B_0`.

### 3.1. Worked Example: Baseline → Burst → Drain

Suppose a quorum queue receives `OrderCreated` events after producer and consumer warm-up:

| Phase | Duration | Queue `λ` | `μ_ack` | Backlog Delta |
| --- | ---: | ---: | ---: | ---: |
| Degraded baseline | 10 min = 600 s | 500/s | 450/s | +30,000 |
| Burst | 90 s | 2,500/s | 600/s | +171,000 |
| Recovery | Until drained | 500/s | 1,100/s | −600/s |

After degraded baseline:

~~~text
ΔB_baseline = (500 − 450) × 600
            = 30,000 messages
~~~

After burst:

~~~text
ΔB_burst = (2,500 − 600) × 90
         = 171,000 messages

B_peak = 30,000 + 171,000 = 201,000 messages
~~~

Once traffic drops back to baseline with scaled-up consumers:

~~~text
Net drain rate = 1,100 − 500 = 600 messages/s
T_drain         = 201,000 / 600
                = 335 seconds = 5 minutes 35 seconds
~~~

Dividing `201,000 / 1,100 ≈ 183 seconds` would be **wrong**, because it ignores 500 **newly arriving** messages/s during recovery. At 183 seconds, ~91,500 new messages have arrived—the queue is nowhere near drained.

### 3.2. Varying Consumer Rate and Ingress

| `B_0` | Recovery Ingress | ACK Throughput | Net Drain | Theoretical Drain |
| ---: | ---: | ---: | ---: | ---: |
| 201,000 | 500/s | 1,100/s | +600/s | 335 s |
| 201,000 | 500/s | 800/s | +300/s | 670 s |
| 201,000 | 500/s | 600/s | +100/s | 2,010 s (33 min 30 s) |
| 201,000 | 500/s | 500/s | 0/s | Never drains |
| 201,000 | 500/s | 400/s | −100/s | Backlog keeps growing |
| 201,000 | 0/s (producers stopped) | 1,100/s | +1,100/s | ≈183 s |

**Interpretation:** the closer `μ ≈ λ`, the longer drain takes. Capacity planning must include **post-incident catch-up headroom**, not merely enough consumer capacity for average load.

### 3.3. Time to Restore SLO Differs from Time to Empty Queue

An app may track:

- `T_first_recovered`: time from service/consumer restart to first ACK.
- `T_backlog_half`: time for backlog to shrink by 50%.
- `T_drain_full`: time when `ready + unacked` settles at baseline, not the first single sample showing `ready=0`.
- `T_SLO_recovered`: time when E2E P95/P99 latency returns within threshold, often **after** queue depth starts dropping.

Even a 1,000-message remaining backlog can hold very stale or poison events. Conversely, an unemptied queue with priority/partitioning might process fresh messages within SLA; pair drain math with **business acceptance criteria**.

## 4. Preparing a Trustworthy Test Environment

### 4.1. What Must Match Production

| Component | Must Record |
| --- | --- |
| RabbitMQ | Version, plugins, queue type, quorum members, stream retention, policies, vhost |
| Broker cluster | Node count, CPU cores, RAM, SSD/NVMe/IOPS, inter-node network and RTT |
| Queue topology | Queue count, exchange types, binding fanout, DLX/retries, leader/replica placement |
| Messages | Body size distribution, headers, deliveryMode, compression, routing key distribution |
| Publishers | Connections/channels, rates, confirms, outstanding windows, mandatory returns |
| Consumers | Instances, concurrency, prefetch, manual ACK, batch/individual ACKs, work time, DB pool |
| Failure scenarios | Slow consumer, broker node fault, DB timeout, network latency, blocked destination |
| Monitoring | Sampling intervals, Prometheus scrapes, host/node disk metrics, clock sync, trace IDs |
| Exit criteria | Stop based on both duration and **end-to-end completion**, not merely when PerfTest stops sending |

**Never run heavy PerfTest directly against production:** it can inject millions of real messages, fire disk alarms, choke consumers, or trigger live side effects. Use an **isolated** cluster/vhost, unique queue names, synthetic data, and bounded quotas.

### 4.2. Real Cluster vs. Three Standalone Containers

Three RabbitMQ containers become a cluster only after joining successfully; **container count alone does not set quorum queue or stream membership**.

~~~bash
# Verify on the RabbitMQ LAB:
rabbitmq-diagnostics cluster_status
rabbitmqctl list_queues -p perf-lab \
  name type messages_ready messages_unacknowledged consumers
rabbitmq-queues quorum_status -p perf-lab perf.orders.quorum.q
~~~

When testing **3-member quorum throughput/failover**, confirm three healthy members reside on real cluster nodes. A single-member quorum queue misrepresents three-member replication overhead and fault tolerance.

### 4.3. One Hot Queue vs. Many Queues

PerfTest often hammers one hot queue to find **one queue leader's** limit. Production may spread dozens or hundreds of queues across nodes; single-queue numbers **do not** show whole-cluster CPU capability.

Conversely, spreading load evenly across 20 queues does not prove a single `orders.critical.q` can absorb peak traffic alone. Design tests to:

1. Baseline one queue to find per-leader resource limits.
2. Run multi-queue/multi-instance workloads reflecting real routing skew.
3. Track which nodes host leaders vs. follower replication.
4. Compare quorum/classic/stream **under matching safety semantics**, never mistaking disabled durability/confirms for valid tuning.

## 5. Set Acceptance Targets Before Injecting Load

A well-run test has **pre-approved acceptance criteria**:

| Criterion | Lab Example | Why It Matters |
| --- | --- | --- |
| Sustained ingress | 500 messages/s for 60 minutes | Proves long-term stability |
| Burst | 2,500 messages/s for 90 s | Proves spike absorption |
| Recovery ACK | 1,100 messages/s during drain | Proves catch-up headroom |
| Drain deadline | Under 8 minutes post-burst | Leaves margin over 5:35 theoretical time |
| Publisher confirm P99 | Under 250 ms during soak; separate cap for bursts | Ensures timely broker acceptance |
| Business E2E P95 | Under 2 s in steady state | Measures user/business experience |
| Integrity | 100% of broker-confirmed event IDs reach reconciled terminal state | Zero silent message loss |
| Disk/memory alarms | Un-triggered under target workloads | Prevents publisher blocking |
| Retries/duplicates | Within budget, consumer idempotent | Never trades safety for throughput |
| Resource headroom | CPU/IOPS/memory/disk retain failover margin | Avoids running at unrecoverable limits |

**These thresholds are illustrative**; replace them with real SLOs and capacity budgets. Publisher confirm ACK verifies broker acceptance, not consumer DB commit; integrity checks must account for accepted, completed, expired, rejected, and dead-lettered outcomes.

## 6. RabbitMQ PerfTest: Standard Tool for Load Generation

**RabbitMQ PerfTest** benchmarks via **RabbitMQ Java Client / AMQP 0-9-1**, simulating producers, consumers, publisher confirms, ACKs, message sizes, rates, and latency. For **RabbitMQ Streams over the native Stream Protocol**, use **Stream PerfTest** instead of extrapolating AMQP 0-9-1 PerfTest numbers.

Commands below follow official PerfTest 2.x docs; beforehand run:

~~~bash
java -jar perf-test.jar --help
java -jar perf-test.jar --metrics-help
~~~

**Every command is a controlled experiment**, never a test to run blindly in production. Use a dedicated lab RabbitMQ, bounded volumes, a `perf-lab` vhost, a dedicated benchmark user, and non-colliding queue names.

### 6.1. Environment Variables and Connection Security

PerfTest reads options from environment variables matching long flag names (`--confirm-timeout` → `CONFIRM_TIMEOUT`). Prefix them to avoid clashes:

~~~text
RABBITMQ_PERF_TEST_ENV_PREFIX=PERF_TEST_
PERF_TEST_URI=(AMQP URI injected from secret manager)
~~~

This illustrates variable names, **not** a file for committing secrets to Git. Inject `PERF_TEST_URI` via CI/Kubernetes secrets—never print it in logs or embed passwords on shell command lines. Over TLS, use `amqps://` with trusted broker certificates and hostname verification.

**Least privilege:** PerfTest can declare topology itself, requiring `configure` on the lab vhost/prefix alongside read/write. When targeting pre-provisioned topology, pass `--predeclared` with a lower-privilege account.

### 6.2. One-Hour Quorum Queue Soak

~~~bash
# With PerfTest URI supplied via PERF_TEST_URI/secret env:
# 1 producer, 1 consumer, sharing one quorum queue in lab vhost.
java -jar perf-test.jar \
  --quorum-queue --queue perf.orders.quorum.q \
  --producers 1 --consumers 1 \
  --rate 500 --consumer-rate 500 \
  --size 2048 --flag persistent \
  --confirm 200 --qos 200 \
  -z 3600 --id "soak-quorum-500"
~~~

**Key flags explained:**

| Flag | Meaning | Rationale |
| --- | --- | --- |
| `--quorum-queue` | Declares quorum queue and persistent messages per PerfTest shortcut | Benchmarks real replication semantics |
| `--queue` | Explicit queue name, not server-named | Quorum queues require stable names |
| `--producers 1`, `--consumers 1` | Producer/consumer counts | Avoids confusion over per-client caps |
| `--rate 500` | Target publish rate per producer (1 producer here) | Models steady ingress |
| `--consumer-rate 500` | Max 500 deliveries/s **per consumer** | Bounds consumption pace |
| `--size 2048` | Body size in bytes | Headers/properties add extra bytes |
| `--flag persistent` | Persistent delivery mode | Avoids non-persistent benchmarks when durability is required |
| `--confirm 200` | Publisher confirms, max 200 outstanding | Keeps safety intact rather than inflating fake throughput |
| `--qos 200` | Prefetch 200 | Caps in-flight unacked deliveries |
| `-z 3600` | 3,600-second runtime cap | Prevents unbounded overload |
| `--id` | Run identifier in output | Separates experiments clearly |

**Important:** `--consumer-rate` caps **each consumer**. Two consumers at 500/s each can reach ~**1,000 deliveries/s** combined, not 500/s; actual ACK rate still depends on work time, prefetch, and broker behavior.

### 6.3. Bursts via `--variable-rate`

PerfTest cycles rate schedules with `--variable-rate RATE:DURATION` (messages/s and seconds):

~~~bash
# One producer cycling 500/s for 10 min,
# 2500/s for 90 s, then 500/s for 10 min.
java -jar perf-test.jar \
  --quorum-queue --queue perf.orders.burst.q \
  --producers 1 --consumers 1 \
  --variable-rate 500:600 \
  --variable-rate 2500:90 \
  --variable-rate 500:600 \
  --consumer-rate 600 \
  --size 2048 --flag persistent \
  --confirm 200 --qos 200 \
  -z 1290 --id "burst-quorum-profile"
~~~

**Note:** `--variable-rate` steps **repeat cyclically**. `-z 1290` bounds roughly one cycle (600 + 90 + 600 s) so load does not loop forever. Slow shutdowns can shift exact stop time slightly; slice windows by metric timestamps.

Here consumer rate stays fixed at **600/s** across all three phases, so it **does not** exactly reproduce Section 3's worked example (450/s → 600/s → 1,100/s). Testing that exact profile requires **changing consumer capacity per phase** via separate PerfTest invocations or a custom Java/Spring test harness. Never fudge theoretical numbers to "match" a run with different parameters.

### 6.4. Simulating Slow Consumers

PerfTest provides:

~~~bash
# Simulates 2 ms processing per delivery in the tool,
# not a real database transaction.
java -jar perf-test.jar \
  --quorum-queue --queue perf.orders.slow.q \
  --producers 1 --consumers 1 \
  --rate 500 --consumer-latency 2000 \
  --size 2048 --flag persistent \
  --confirm 200 --qos 200 \
  -z 600 --id "slow-consumer"
~~~

`--consumer-latency` takes **microseconds**, so `2000` is 2 ms. One consumer processing sequentially at 2 ms/message cannot exceed ~500/s before overhead; multiple consumers or async handlers behave differently.

To vary consumer processing time over phases:

~~~bash
java -jar perf-test.jar \
  --quorum-queue --queue perf.orders.variable-work.q \
  --producers 1 --consumers 1 \
  --rate 500 \
  --variable-latency 1000:600 \
  --variable-latency 10000:90 \
  --variable-latency 1000:600 \
  --size 2048 --flag persistent \
  --confirm 200 --qos 200 \
  -z 1290 --id "variable-consumer-work"
~~~

Here 1,000 µs = 1 ms and 10,000 µs = 10 ms. The tool simulates **sleep duration**, not DB lock contention, rollbacks, or downstream APIs; validate with a **real Spring app** next.

### 6.5. Pre-Populating Backlog First, Draining Afterward

To observe queue drain cleanly: first publish with **zero consumers**, then start a consumer-only process.

~~~bash
# Phase A: inject up to 100,000 1-KiB persistent messages.
# Do NOT start consumers on this queue.
java -jar perf-test.jar \
  --quorum-queue --queue perf.orders.drain.q \
  --producers 1 --consumers 0 \
  --size 1024 --flag persistent \
  --confirm 200 -C 100000 \
  --id "drain-prefill"
~~~

Once all confirms arrive, record initial queue depth and recovery start time:

~~~bash
rabbitmqctl list_queues -p perf-lab \
  name type messages_ready messages_unacknowledged consumers
~~~

~~~bash
# Phase B: consume only from existing queue, zero new publishes.
java -jar perf-test.jar \
  --predeclared --queue perf.orders.drain.q \
  --producers 0 --consumers 1 \
  --consumer-rate 1000 \
  --qos 200 --flag persistent \
  -z 300 --id "drain-consumer-only"
~~~

This deliberately sets **λ_rec = 0**, giving ~100,000 / 1,000 ≈ 100 seconds ideally (before startup/overhead). **It does not test draining under ongoing traffic**; to test realistic drain, keep **another producer** publishing 500/s into the same queue while draining—cutting net drain to ≤ 500/s and doubling theoretical drain time to **200 seconds**.

Across separate producer and consumer processes, PerfTest's default `System.nanoTime()` timestamps cannot compare across JVMs/hosts. Pass `--use-millis` **on both producer and consumer** with NTP-synchronized clocks when measuring cross-process publish-to-consume latency. If tracking only throughput and queue counters, discard invalid cross-process latency numbers.

### 6.6. Limitations of PerfTest

- PerfTest is an **AMQP 0-9-1 broker benchmark**; it skips real DB work, business validation, JSON serialization costs, and idempotency.
- A single queue may underutilize cluster CPU; run multi-queue tests when production uses multiple queues.
- PerfTest's default payload is tiny (12 bytes) without `--size`; 12-byte throughput says nothing about 10 KiB events.
- Dropping `--confirm` or enabling auto-ACK `-a` boosts rates by **changing the data-safety contract**.
- Prefill/drain with one consumer does not represent workloads using higher concurrency, batch ACKs, or different prefetch.
- When using `--body` from JSON files, ensure consumer/latency settings handle the payload format; default PerfTest embeds timestamps for latency calculation.
- Reported latency is **client publish-to-receive latency**, not business E2E from order placement to DB commit.

### 6.7. Exporting PerfTest Metrics to Prometheus

~~~bash
java -jar perf-test.jar \
  --quorum-queue --queue perf.orders.prom.q \
  --producers 1 --consumers 1 \
  --rate 500 --size 2048 \
  --flag persistent --confirm 200 --qos 200 \
  --metrics-prometheus \
  --metrics-prometheus-port 8090 \
  -z 600 --id "prometheus-perftest"
~~~

This opens PerfTest's own metrics HTTP server on port 8090, separate from RabbitMQ's exporter. Scrape **both PerfTest clients and RabbitMQ broker nodes** to compare target rate, actual sent/confirmed, deliveries, and disk/memory alarms. Default port is 8080; 8090 avoids port collisions.

## 7. Designing a Controlled Phased Test Matrix

Never jump straight from 0 to maximum load. Suggested sequence:

| Phase | Scenario | Example Duration | What to Measure |
| --- | --- | ---: | --- |
| P0 | Provision, verify leaders/replicas and metrics | Pre-run | Topology, clock sync, free disk |
| P1 | Warm-up at 50% baseline | 5 min | Connections/JIT/caches, baseline |
| P2 | Soak at 100% baseline | 60 min to hours | ACK throughput, P95/P99, RAM/disk trends |
| P3 | Burst at 5× baseline | 90 s | Queue swell, confirm P99, publisher flow/block |
| P4 | Recover to 100% ingress, scale consumers | Until drain deadline | Net drain, oldest age, DB latency |
| P5 | Stop consumers completely | 5 min lab | Buffering, free disk, ready/unacked |
| P6 | Restore consumers while producers keep running | Until drained | Requeues, ACKs, recovery duration |
| P7 | One RabbitMQ member fault (real 3-member cluster) | Isolated fault injection | Failover, confirms, duration, duplicates |
| P8 | Cool-down, stop publishers, reconcile IDs | Until terminal outcome | Missing/unroutable/DLQ/duplicates |

**Execute P5/P7 strictly in isolated environments with disk caps and authorization to stop nodes.** Never stop production RabbitMQ or detach volumes to "draw a spike graph". If source queues have TTL, max-length, or overflow, backlog may look **flat** because messages dropped or expired—inspect causes rather than assuming consumers kept up.

## 8. Java 17: Multi-Phase Backlog Drain Simulation

Before running live load tests, run a simple model to **estimate backlog ceilings and drain deadlines**. The code below runs standalone without RabbitMQ; it checks arithmetic rather than benchmarking a broker.

~~~java
import java.util.List;

public final class BacklogDrainModel {
    record Phase(
        String name,
        long seconds,
        long incomingPerSecond,
        long acknowledgedPerSecond
    ) {
        Phase {
            if (seconds <= 0 || incomingPerSecond < 0
                    || acknowledgedPerSecond < 0) {
                throw new IllegalArgumentException("Invalid phase");
            }
        }
    }

    private static long updateBacklog(long starting, Phase phase) {
        // Example uses modest numbers that avoid long overflow.
        long arrivals = Math.multiplyExact(
            phase.incomingPerSecond(), phase.seconds());
        long acknowledgedCapacity = Math.multiplyExact(
            phase.acknowledgedPerSecond(), phase.seconds());

        // Only available work can be ACKed.
        long available = Math.addExact(starting, arrivals);
        long completed = Math.min(available, acknowledgedCapacity);
        return available - completed;
    }

    public static void main(String[] args) {
        List<Phase> preparation = List.of(
            new Phase("Degraded baseline", 600, 500, 450),
            new Phase("Burst", 90, 2500, 600)
        );

        long backlog = 0;
        for (Phase phase : preparation) {
            backlog = updateBacklog(backlog, phase);
            System.out.printf(
                "%s -> backlog %,d messages%n",
                phase.name(), backlog);
        }

        long recoveryIngress = 500;
        long recoveryAckRate = 1100;
        long netDrain = recoveryAckRate - recoveryIngress;
        if (netDrain <= 0) {
            System.out.println(
                "Cannot drain with the current throughput");
            return;
        }

        long secondsNeeded = backlog / netDrain;
        if (backlog % netDrain != 0) {
            secondsNeeded++;
        }
        System.out.printf(
            "Backlog %,d; net drain %,d msg/s; "
                + "theoretical recovery %,d seconds%n",
            backlog, netDrain, secondsNeeded);
    }
}
~~~

**Expected output:**

~~~text
Degraded baseline -> backlog 30,000 messages
Burst -> backlog 201,000 messages
Backlog 201,000; net drain 600 msg/s; theoretical recovery 335 seconds
~~~

Integer division rounds up when there is a remainder; runs on **Java 17**. This operates at 1-second resolution and does not prove runtime throughput stays uniform every second.

### Limitations When Forecasting with This Model

- `μ_ack` must come from measured **successful completions**, never consumer count times an arbitrary rate.
- Subtract ongoing ingress during recovery; split into multiple phases when producer rates vary over time.
- If RabbitMQ enforces `max-length`/TTL/overflow or DLX, messages can **leave the queue without business commits**; track `ack_success`, `expired`, `dead_lettered`, and `dropped` separately.
- Batch ACKs make per-second rates sawtooth; average across sufficiently long windows.
- End-to-end latency of older queued events does not drop immediately when throughput rises. SLOs may demand **clearing the oldest messages before deadline**, not just shrinking queue depth.

## 9. Java Client: Phased Load Injection and Confirm Verification

PerfTest gives fast baselines, while a custom Java producer attaches contract-compliant **`eventId`, business timestamps, routing keys, and headers** to measure real downstream impact.

### 9.1. Provisioning Topology in a Separate Deploy Step

In the lab, an account with `configure` provisions topology once; producers then need only write and consumers need only read:

~~~java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.util.Map;

public final class LoadLabTopology {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(
            System.getenv().getOrDefault("RMQ_HOST", "localhost"));
        factory.setVirtualHost("perf-lab");
        factory.setUsername(System.getenv("RMQ_PROVISION_USER"));
        factory.setPassword(System.getenv("RMQ_PROVISION_PASSWORD"));

        try (Connection connection =
                 factory.newConnection("load-lab-provisioner");
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare(
                "perf.orders.x", BuiltinExchangeType.DIRECT, true);
            channel.queueDeclare(
                "perf.orders.quorum.q",
                true, false, false,
                Map.of(
                    "x-queue-type", "quorum",
                    "x-quorum-initial-group-size", 3));
            channel.queueBind(
                "perf.orders.quorum.q",
                "perf.orders.x",
                "order.created");
        }
    }
}
~~~

**This does not create a cluster:** it assumes a **three-node RabbitMQ cluster** already exists with vhost `perf-lab` and valid test permissions. If the queue exists with differing arguments, RabbitMQ returns `PRECONDITION_FAILED`; never delete queues holding live business data. `x-quorum-initial-group-size=3` requires enough nodes and should be verified afterward via `quorum_status`.

### 9.2. Rate-Bounded Phased Producer

This Java 17 class runs **three bounded phases**: 500/s for 30 s, 2,500/s for 10 s, and 500/s for 30 s—shorter than Section 3's 10-minute/90-second example to avoid overloading a lab.

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.locks.LockSupport;

public final class PhasedLoadPublisher {
    record Phase(String name, int ratePerSecond, int seconds) {}

    private static final List<Phase> PHASES = List.of(
        new Phase("baseline", 500, 30),
        new Phase("burst", 2500, 10),
        new Phase("recovery-ingress", 500, 30)
    );

    private static String required(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing " + key);
        }
        return value;
    }

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(
            System.getenv().getOrDefault("RMQ_HOST", "localhost"));
        factory.setVirtualHost("perf-lab");
        factory.setUsername(required("RMQ_PUBLISH_USER"));
        factory.setPassword(required("RMQ_PUBLISH_PASSWORD"));

        AtomicLong returns = new AtomicLong();

        try (Connection connection =
                 factory.newConnection("phased-load-publisher");
             Channel channel = connection.createChannel()) {

            channel.confirmSelect();
            channel.addReturnListener(
                message -> returns.incrementAndGet());

            for (Phase phase : PHASES) {
                long startedAt = System.nanoTime();
                long targetCount =
                    (long) phase.ratePerSecond() * phase.seconds();
                long confirmedWindows = 0;

                System.out.printf("Starting phase %s%n", phase.name());
                for (long i = 0; i < targetCount; i++) {
                    long scheduledNanos = startedAt
                        + i * 1_000_000_000L / phase.ratePerSecond();
                    long nanosLeft = scheduledNanos - System.nanoTime();
                    if (nanosLeft > 0) {
                        LockSupport.parkNanos(nanosLeft);
                    }

                    String eventId = UUID.randomUUID().toString();
                    long occurredAtMs = System.currentTimeMillis();

                    // Fixed body format for benchmarking:
                    String body = "order-event:" + eventId;
                    AMQP.BasicProperties properties =
                        new AMQP.BasicProperties.Builder()
                            .messageId(eventId)
                            .deliveryMode(2)
                            .contentType("text/plain")
                            .headers(Map.of(
                                "eventType", "order.created",
                                "occurredAtEpochMs", occurredAtMs,
                                "phase", phase.name()))
                            .build();

                    channel.basicPublish(
                        "perf.orders.x", "order.created",
                        true, // mandatory: detect unroutable
                        properties,
                        body.getBytes(StandardCharsets.UTF_8));

                    if ((i + 1) % 200 == 0) {
                        channel.waitForConfirmsOrDie(10_000);
                        confirmedWindows++;
                    }
                }

                channel.waitForConfirmsOrDie(10_000);
                double elapsed = (System.nanoTime() - startedAt)
                    / 1_000_000_000.0;
                System.out.printf(
                    "%s sent %,d messages in %.2f s; "
                        + "confirmed windows %,d; returns %,d%n",
                    phase.name(), targetCount, elapsed,
                    confirmedWindows, returns.get());
            }

            if (returns.get() != 0) {
                throw new IllegalStateException(
                    "Unroutable publishes: " + returns.get());
            }
        }
    }
}
~~~

**Interpreting results properly:**

- Uses **one publisher channel**. Never publish concurrently from multiple threads onto an unsynchronized `Channel`.
- `LockSupport.parkNanos` is merely a **rate pacer**—it cannot force the target rate if broker, disk, or client slows down. Compare **actual published/confirmed** against target rather than assuming `targetCount / phaseDuration`.
- Confirming every 200 messages bounds the window via **blocking batch confirms**; higher throughput often uses **async confirm listeners with bounded outstanding windows**. Benchmarks should match production confirm policies.
- `basicPublish(..., mandatory=true, ...)` plus the return listener detects unroutable messages. A **RETURN + confirm ACK** never entered any queue; check returns separately.
- If timeout or crash happens after partial publishes before confirms, the producer faces **unknown outcomes**. Production retries must preserve `eventId` with idempotent consumers; this lab snippet omits auto-retries to avoid uncontrolled duplicates.
- This snippet emits tiny ~50-byte bodies. To benchmark 2 KiB or 10 KiB workloads, size bodies and headers realistically.

### 9.3. Controlling Consumer Pace for Drain Tests

A consumer simulating work before ACKing **on success**:

~~~java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;

import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;

public final class BoundedDrainConsumer {
    public static void main(String[] args) throws Exception {
        int simulatedWorkMs = args.length == 1
            ? Integer.parseInt(args[0]) : 2;
        if (simulatedWorkMs < 0 || simulatedWorkMs > 1000) {
            throw new IllegalArgumentException("workMs must be 0..1000");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(
            System.getenv().getOrDefault("RMQ_HOST", "localhost"));
        factory.setVirtualHost("perf-lab");
        factory.setUsername(System.getenv("RMQ_CONSUME_USER"));
        factory.setPassword(System.getenv("RMQ_CONSUME_PASSWORD"));

        AtomicLong acked = new AtomicLong();
        try (Connection connection =
                 factory.newConnection("bounded-drain-consumer");
             Channel channel = connection.createChannel()) {

            channel.basicQos(200);
            DeliverCallback callback = (consumerTag, delivery) -> {
                // Simulates synchronous work ONLY; no DB commit here.
                if (simulatedWorkMs > 0) {
                    try {
                        Thread.sleep(simulatedWorkMs);
                    } catch (InterruptedException ex) {
                        Thread.currentThread().interrupt();
                        throw new java.io.IOException(
                            "Interrupted before ACK", ex);
                    }
                }
                // Production: commit idempotent transaction before ACK.
                channel.basicAck(
                    delivery.getEnvelope().getDeliveryTag(), false);
                acked.incrementAndGet();
            };

            channel.basicConsume(
                "perf.orders.quorum.q", false,
                callback, consumerTag -> {});

            long previousCount = 0;
            for (int second = 1; second <= 120; second++) {
                TimeUnit.SECONDS.sleep(1);
                long nowCount = acked.get();
                System.out.printf(
                    "t=%d s acked_total=%d approx_ack_rate=%d/s%n",
                    second, nowCount, nowCount - previousCount);
                previousCount = nowCount;
            }
        }
    }
}
~~~

**Limitations:** a synchronous callback using `Thread.sleep` to throttle rate does not reflect real DB transactions; production-like tests need real workers. After 120 seconds, closing the connection redelivers any unacked messages. To scale consumers, run **multiple instances** and sum ACK rates without assuming linear scaling once DB pools or queue leaders saturate.

**Never use `autoAck=true`** to "measure fast drain" on reliability-critical workloads; it alters semantics and masks processing failures.

## 10. Spring AMQP: Testing with Real Business Processing

PerfTest and Java samples measure protocol latency and synthetic delays. Real Spring apps depend on:

- Database transactions and connection pools.
- Downstream HTTP/gRPC calls and retry/backoff.
- JSON/Avro/Protobuf serialization and validation.
- Prefetch, concurrency, and container ACK modes.
- Idempotency checks and business errors.

### 10.1. Listener Config with Bounded Headroom

~~~yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: auto
        concurrency: 2
        max-concurrency: 8
        prefetch: 200
        default-requeue-rejected: false
~~~

**Explanation:**

- `acknowledge-mode: auto` means Spring ACKs **when the listener finishes cleanly**, not RabbitMQ `autoAck=true`.
- `concurrency`/`max-concurrency` bound container-managed consumer channels; adding consumers **cannot scale infinitely** past one queue leader or DB pool.
- `prefetch: 200` caps in-flight deliveries per consumer; lower it for huge payloads or high memory handlers.
- `default-requeue-rejected: false` works only when **DLX/parking** and explicit retry policies exist. Never enable carelessly on critical queues without recovery paths.

This is a **lab config** for `SimpleRabbitListenerContainerFactory`. `direct` containers, batch listeners, or custom factories behave differently. Production benchmarks must preserve existing retry/DLX and ACK configs rather than swapping them for flattering numbers.

### 10.2. Handler Recording Metrics Post-Transaction

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public final class MeasuredOrderConsumer {
    private final OrderWorkService workService;
    private final Counter completedCounter;
    private final Counter duplicateCounter;
    private final Timer processingTimer;

    public MeasuredOrderConsumer(
            OrderWorkService workService,
            MeterRegistry metrics) {
        this.workService = workService;
        this.completedCounter =
            metrics.counter("orders.work.completed",
                "event_type", "order.created");
        this.duplicateCounter =
            metrics.counter("orders.work.duplicate",
                "event_type", "order.created");
        this.processingTimer =
            metrics.timer("orders.work.processing",
                "event_type", "order.created");
    }

    @RabbitListener(queues = "perf.orders.quorum.q")
    public void handle(Message message) {
        long started = System.nanoTime();
        try {
            String eventId =
                message.getMessageProperties().getMessageId();
            if (eventId == null || eventId.isBlank()) {
                // Trigger configured failure / DLX path.
                throw new IllegalArgumentException("Missing eventId");
            }

            // Contract: this method commits a durable DB transaction
            // and returns true only for a newly applied event.
            boolean newlyCommitted =
                workService.applyOnce(eventId, message.getBody());

            if (newlyCommitted) {
                completedCounter.increment();
            } else {
                duplicateCounter.increment();
            }
        } finally {
            processingTimer.record(
                System.nanoTime() - started,
                TimeUnit.NANOSECONDS);
        }
    }
}
~~~

~~~java
/**
 * Real implementation must use a DB unique constraint or durable
 * idempotency mechanism, not merely an in-memory Set.
 * Transaction is already committed before this method returns.
 */
public interface OrderWorkService {
    boolean applyOnce(String eventId, byte[] eventBody);
}
~~~

**Check exact ordering:** `applyOnce` commits first, then `completedCounter` increments, and only on clean return does Spring AUTO ACK. If the DB commits and the connection drops before ACK, RabbitMQ redelivers, and `applyOnce` suppresses the duplicate side effect.

Counters are **best-effort telemetry**: a pod might crash post-commit before Prometheus scrapes. For **100% integrity** audits, reconcile durable completion/idempotency tables keyed by `eventId` against publisher confirm/outbox logs rather than Prometheus counters alone.

### 10.3. Business E2E Differs from PerfTest Latency

For a single event:

~~~text
Orders DB + outbox commit       t0
Publisher basic.publish         t1
RabbitMQ publisher confirm      t2
Consumer basic.deliver          t3
Inventory DB commit             t4
Consumer ACK                    t5

Business E2E = t4 - t0
PerfTest client latency ≈ receive time - send time
Publisher confirm latency = t2 - t1
Processing latency = t4 - t3
~~~

Small `t2−t1` with huge `t4−t0` points to **consumer DB** bottlenecks, not broker publishing. When E2E business SLOs apply, stamp `occurredAtEpochMs` on the original event and record consumer timers post-DB commit—keeping that timestamp immutable across retries, DLQ, and replays.

## 11. Mandatory Metrics: Measure Client, Queue, Node, and Business

~~~mermaid
flowchart LR
    PT["PerfTest / Producer<br/>sent, returned, confirmed, latencies"] --> PROM["Prometheus"]
    Q["RabbitMQ broker<br/>ready, unacked, ACKs, disk, alarms"] --> PROM
    APP["Spring Consumer<br/>completion, processing P95,<br/>duplicate/error"] --> PROM
    PROM --> G["Grafana<br/>phase overlays, P50/P95/P99, rates"]
    G --> A["Acceptance + alerts"]
~~~

### 11.1. Minimal Metrics Table

| Group | Metric / Source | What We Want to See |
| --- | --- | --- |
| Desired traffic | PerfTest rate profile / schedule | Did we inject the planned load? |
| Actual producer | Sent, publisher-confirmed, returned, nacked/timeouts | How much did the broker accept? |
| Queue state | `messages_ready`, `messages_unacknowledged` | Waiting vs. in-flight backlog |
| Queue throughput | `publish`, `deliver`, `ack`, `redeliver` counters/rates | Net drain, retries/duplicates |
| Consumer | Consumer count, consumer capacity, prefetch | Can consumers receive and process? |
| Client latency | PerfTest percentiles, confirm percentiles | Network/protocol latency |
| Business latency | Post-DB-commit handler timer | P50/P95/P99 E2E/processing |
| Node capacity | CPU, memory high watermark, disk free/limit, I/O/IOPS, FDs | Where saturation hits |
| Replication | Leader health, quorum members, follower catch-up, elections | Did Raft/quorum reduce throughput? |
| Failure handling | Retry queues, dead-letters, poison limits, missing IDs | Did backlog drop from success or dropped messages? |

### 11.2. RabbitMQ Prometheus Plugin

~~~bash
# In lab RabbitMQ cluster, configure authorized scraping per infra.
rabbitmq-plugins enable rabbitmq_prometheus
~~~

`/metrics` exports lightweight node aggregates. For per-queue/vhost visibility, `/metrics/detailed` allows picking specific families:

~~~text
GET /metrics/detailed?family=queue_coarse_metrics&family=queue_delivery_metrics&vhost=perf-lab&queue=^perf\.orders\.
~~~

This query uses **regex queue filters**; URL-encode backslashes and spaces properly in live HTTP requests. `/metrics/per-object` is expensive on clusters with many queues—**never enable it just for a handful of counters**.

Common detailed metrics:

| Metric | Meaning |
| --- | --- |
| `rabbitmq_detailed_queue_messages_ready` | Messages awaiting delivery |
| `rabbitmq_detailed_queue_messages_unacked` | Unacked deliveries |
| `rabbitmq_detailed_queue_messages` | Ready + unacked |
| `rabbitmq_detailed_queue_messages_acked_total` | Total ACKed deliveries |
| `rabbitmq_detailed_queue_messages_redelivered_total` | Total redeliveries |
| `rabbitmq_detailed_queue_consumers` | Consumer count (family-dependent) |
| `rabbitmq_detailed_queue_consumer_capacity` | Immediate delivery readiness (detailed family) |

Verify metric presence on your RabbitMQ version and scraped endpoint rather than assuming all appear on `/metrics`. Avoid double-counting a queue across multiple scraped nodes/targets by checking `node`, `vhost`, and `queue` label semantics.

### 11.3. PromQL for Drain, ACK, and Redelivery

Work-queue backlog example:

~~~promql
rabbitmq_detailed_queue_messages_ready{
  vhost="perf-lab",
  queue="perf.orders.quorum.q"
}
+
rabbitmq_detailed_queue_messages_unacked{
  vhost="perf-lab",
  queue="perf.orders.quorum.q"
}
~~~

5-minute consumer ACK throughput:

~~~promql
sum(
  rate(rabbitmq_detailed_queue_messages_acked_total{
    vhost="perf-lab",
    queue="perf.orders.quorum.q"
  }[5m])
)
~~~

Redelivery rate:

~~~promql
sum(
  rate(rabbitmq_detailed_queue_messages_redelivered_total{
    vhost="perf-lab",
    queue="perf.orders.quorum.q"
  }[5m])
)
~~~

With per-queue ingress publish and ACK rates, chart:

~~~text
net_drain_observed = ACK rate - queue ingress rate
estimated_T_drain = current_ready_plus_unacked / net_drain_observed
~~~

Display `estimated_T_drain` only when `net_drain_observed > 0` and throughput is steady. During low rates, bursts, blocked publishers, or DLX/TTL expiry, division misleads. With exchange fanout, measure the specific queue rather than total publisher sends.

### 11.4. Soak Tests Must Inspect Slopes, Not Just End Snapshots

If queue depth climbs steadily by 100 messages/second for an hour, alarms may not fire yet, yet the system is **unstable** and will eventually exhaust disk. Track:

\[
\frac{\Delta B}{\Delta t},\quad
\frac{\Delta \text{disk used}}{\Delta t},\quad
\frac{\Delta \text{unacked}}{\Delta t}
\]

Distinguish:

- **Rises then plateaus:** warm-up, page cache, stream hitting retention window, WAL/compaction.
- **Rises linearly forever:** ingress exceeds ACKs, missing retention cap, consumer lag, compaction falling behind.
- **Sawtooth/stepwise growth:** periodic stream segments, WAL snapshots, or GC—not immediately a memory leak.
- **Sharp jump post-failover:** replica catch-up, redeliveries/retries, hot queue leader.

A soak test passes only with a **steady operating envelope** inside SLOs—never mark pass if backlog or disk climbs unboundedly merely because the run stopped early.

### 11.5. Measure Percentiles Within Each Phase

Compute P95/P99 separately for warm-up, steady state, burst, and recovery. One 90-minute aggregate percentile **dilutes** a 90-second burst. Never average P95s across pods; compute `histogram_quantile` over **summed bucket rates**.

During recovery, also inspect:

- Oldest outstanding event age (from `eventId`/`occurredAt`).
- E2E latency of events ACKed after sitting in a long backlog.
- Fraction of **unique `eventId`s** meeting deadline, including events without success samples yet.
- `messages_ready` and `unacked` plotted together with aligned timestamps.
- Outcomes split by success, duplicate, and rejected/DLQ/expired; never assume a shrinking queue means all messages succeeded.

## 12. Comparing Classic, Quorum, and Stream Under Load Tests

RabbitMQ resource types have different ACK, retention, and replica semantics. **Never use PerfTest numbers from a non-replicated classic queue to claim a three-member quorum queue achieves the same throughput.**

| Trait | Classic Queue (RabbitMQ 4.x) | Quorum Queue | Stream |
| --- | --- | --- | --- |
| Storage | Not replicated across nodes | Replicated Raft log, majority | Replicated append-only log/segments |
| On ACK | Message leaves queue logically | Message logically finished; WAL/compaction may lag | ACK **does not delete record**; offsets/retention govern replay |
| Measure drain via queue depth? | **Yes**, ready + unacked | **Yes**, plus Raft WAL/compaction | **No** like work queues; track consumer/offset lag |
| On owner/leader node loss | May go offline; zero followers | Leader failover if majority remains | Leader/replica failover if majority remains |
| Typical bottlenecks | Queue leader, disk store, consumers | Raft replication, disk WAL, majority, consumers | Log writes/chunks, disk/network, consumer lag, retention |
| Which PerfTest? | RabbitMQ PerfTest AMQP 0-9-1 | RabbitMQ PerfTest AMQP 0-9-1 | Prefer **Stream PerfTest** over native Stream Protocol |
| Capacity report | Peak backlog + disk footprint | Peak backlog × replica count + WAL/compaction | Log retention window, replicas, offset lag, segment cleanup |

### 12.1. Quorum Queues: Replication and Majority Shift Throughput

In a three-member quorum queue:

- Publisher confirms involve consensus/replication, unlike single-owner classic queues.
- A leader can saturate CPU/disk/network while followers also burn resources catching up.
- Scaling from one queue to multiple queues spreads leaders and raises aggregate throughput when app sharding/key ordering permits.
- With two healthy members out of three, quorum holds, yet headroom and performance differ from healthy state.
- Losing **two of three** loses **majority**—`μ_rec` drops to zero.
- Quorum consumer prefetch has bounds to stop unbounded Raft logs; pushing prefetch to thousands will not scale throughput linearly.

**Test plan:** benchmark the same workload on (A) full cluster, (B) one member stopped in lab, and (C) during catch-up after the member returns. Report confirm P95/P99, ACK throughput, disk I/O, queue depth, and RTO separately—never quote only State A's peak.

### 12.2. Classic Queues: Never Confuse Non-Replication with HA

Classic queues in RabbitMQ 4.x have no mirrored replication. Even if classic beats quorum in a benchmark, **never choose classic blindly** for critical financial events without weighing owner-node/disk loss.

For classic queues:

- Fits ephemeral RPC replies, temporary queues, or reconstructible workloads.
- Soak tests must track disk/memory metrics, not throughput alone.
- Test owner-node failure in **lab** to verify availability impact; never claim a three-node cluster automatically protects classic queue messages.
- With persistent messages, still require publisher confirms and consumer ACKs to gauge achievable safety.

### 12.3. Streams: "Draining Backlog" Means Consumer Offset Catch-Up

Because streams retain records after reads, work-queue `ready + unacked` **does not measure stream lag**:

~~~text
stream current end offset       = 1,200,000
consumer last processed offset  = 1,000,000
offset lag                      =   200,000 records
~~~

If a stream consumer handles 1,100 records/s while producers append 500 records/s, lag shrinks at **600 records/s**, catching up in ≈ **333.3 seconds** assuming steady rates and no gaps/retention expiry. Physical disk usage **does not drop** simply when consumers catch up; retention/segment deletion frees disk.

For **super streams/partitioned streams**, inspect lag **per partition/consumer group**, key skew, and ordering guarantees. Aggregate throughput can look fine while one hot partition lags minutes behind. Native Stream PerfTest fits Stream Protocol throughput/lag measurements best.

### 12.4. Retry/DLX and Delayed Messages Skew Naive Calculations

~~~mermaid
flowchart LR
    P["Producer"] --> MAIN[("Main work queue")]
    MAIN -->|Transient failure| RETRY[("Retry queue / delayed")]
    RETRY -->|After backoff| MAIN
    MAIN -->|Permanent failure| PARK[("DLQ / parking")]
    MAIN -->|Success ACK| DB["Business DB"]
~~~

With retries:

- One business event can be delivered/ACKed **multiple times**; total deliveries can exceed unique `eventId`s.
- Moving messages to retry or parking shrinks the **main queue** even though business processing has not finished.
- Measure quorum delivery limits and poison handling per broker version; never ignore redelivered/failed counts.
- At-least-once DLX can temporarily retain messages on the source queue if the target fails to confirm, still consuming disk/backlog.
- Retry storms can extend overload well past the original publish burst.

To measure recovery properly, track **two metrics**: (a) main-queue drain time and (b) **system-wide business outstanding completion time** across `eventId`s. Only (b) captures business SLOs when retries/DLX are active.

## 13. Fault Testing, Backpressure, and Safety States

### 13.1. Disk/Memory Alarms and Blocked Publishers

RabbitMQ enforces memory and disk alarms. When any node triggers a resource alarm, the broker can **block publisher connections cluster-wide** to protect resources while letting consumers keep draining.

Typical burst timeline:

~~~mermaid
sequenceDiagram
    participant P as Load Publisher
    participant Q as RabbitMQ node/cluster
    participant C as Slow consumer
    P->>Q: Publish 5x burst
    Q->>C: Deliver bounded by prefetch
    Note over Q: Backlog grows + disk/memory threshold
    Q-->>P: Connection.Blocked / confirm delays
    C-->>Q: ACK after DB commit
    Note over Q: Backlog drains; alarm cleared
    Q-->>P: Connection.Unblocked
~~~

**What to do in tests:**

- Record blocked publisher count/duration, confirm latency, and unconfirmed sends.
- Mark timed-out confirms **`UNKNOWN`**; never assume non-delivery. Business retries must reuse the exact `eventId`.
- Verify consumers drain cleanly once producers throttle/stop, without queue overflow policies silently dropping critical events.
- Budget disk headroom per the **first node to fill**, never cluster-wide total free space.
- Configure automated **stop conditions**: halt load generation immediately if free disk nears watermarks, alarms fire dangerously, latency spikes unsafely, or the broker turns unhealthy.

Never "fix" runs by dropping `disk_free_limit` near 0, deleting queues holding business messages, or disabling publisher confirms for cleaner graphs.

### 13.2. Safe Fault Injection

| Controlled Lab Fault | What to Observe | What to Avoid |
| --- | --- | --- |
| Stop one consumer instance | ACK rate drops, ready climbs | Don't mistake for queue outage |
| Increase DB latency 5× | Consumer processing P99 and unacked rise | Don't blame the broker automatically |
| Disable DLX destination | Pending DLX/retry, source backlog | Don't purge queues just to clear depth |
| Inject 100 ms network RTT | Confirm and consumer latency | Don't generalize one short run's numbers |
| Stop 3-member quorum leader | Election, reconnect, brief confirm gap | Never run on production |
| Lose 2 of 3 quorum members | Majority lost, queue unavailable | Never force single-member writes |
| Cap free disk in lab | Resource alarm, blocked publishers | Never exhaust disk on shared hosts |
| Kill consumer post-commit pre-ACK | Redelivery/duplicates | Never skip idempotency |
| Kill producer abruptly | Ambiguous in-flight confirms | Never classify unconfirmed sends as lost |
| Stream reader offline | Offset lag climbs, log retained by policy | Don't apply work-queue `ready/unacked` to streams |

**A test fails** if target throughput required altering business semantics: enabling auto-ACK, dropping persistence/replication, `drop-head` overflow, inflating DB pools beyond production caps, or skipping idempotency.

### 13.3. Post-Failover Dynamics: Backlog Can Surge Again

A quorum queue keeping majority elects a new leader, while publishers/consumers must reconnect—making `λ` and `μ` **unstable** during failover. On recovery:

1. **Unconfirmed publish retries** can generate duplicates.
2. **Unacked deliveries** from old consumer connections redeliver.
3. Leader/follower catch-up consumes extra disk and network.
4. Consumer business pools can face a **retry burst** on reconnect.
5. Actual `μ_rec` drops below normal, stretching drain deadlines.

For production HA SLOs, run two separate tests:

- **Steady drain** after consumer-only outages to measure app headroom.
- **Failover + drain** after quorum-member loss to measure consensus, reconnect, and duplicate impacts.

Never collapse both into one unlabeled "RabbitMQ recovery throughput" number.

## 14. Building Automatable Pass/Fail Criteria

### 14.1. One Counter Cannot Prove Zero Message Loss

At run end, reconcile event IDs into disjoint outcomes:

~~~text
published_attempted:
  Producer called basic.publish

broker_confirmed:
  Broker sent publisher-confirm ACK (and no mandatory return)

business_completed:
  Consumer committed business work and wrote durable completion

rejected_or_parked:
  Event reached valid terminal policy outcome

pending:
  No terminal outcome yet at cutoff

duplicate_delivery:
  One eventId delivered multiple times yet producing one business side effect
~~~

**Never use `published_attempted` as the denominator for `broker_confirmed`** if producers timed out or crashed; never classify `pending` right as a burst ends as lost. Set explicit **cutoffs and completion deadlines** upfront.

Post-recovery invariant check:

\[
\text{confirmed\_IDs}\;\subseteq\;
\text{completed\_IDs}\;\cup\;\text{terminal\_failure\_IDs}
\]

For flows requiring 100% completion, assert `confirmed_IDs = completed_IDs` after drain; where terminal failures are allowed, confirm every failed ID resides in durable parking/DLQ with audit reasons.

### 14.2. Phase-by-Phase Results Table

| Phase | Target Ingress | Actual Confirm Rate | ACK Success Rate | Backlog Peak / End | P95 / P99 Latency | Alarms | Verdict |
| --- | ---: | ---: | ---: | ---: | --- | --- | --- |
| Warm-up | 250/s | Measured | Measured | Measured | Reference only | Check | Excluded from soak SLO |
| Soak | 500/s | Measured | Measured | Measured | Measured | None expected | Pass if stable |
| Burst | 2,500/s | Measured | Measured | Measured | Measured | Per budget | Pass if safely absorbed |
| Recovery | 500/s | Measured | Target 1,100/s | Shrinks to baseline | Measured | Not prolonged | Pass if within deadline |
| Fault injection | Per scenario | Measured | Measured | Measured | Measured | Per scenario | Pass on recovery/integrity |

Never paste targets like `"500/s"` or `"1,100/s"` into **actual** columns without running the test. A producer configured at 2,500/s achieving only 1,800/s **failed the workload profile**—never claim the system sustained 2,500/s just because the flag was passed.

### 14.3. Sample Acceptance Criteria

A soak/burst/recovery suite passes only when **all conditions hold**:

1. Workload met: actual confirmed publish rate meets the contract rate for each phase.
2. Soak duration met with zero uncontrolled backlog/disk/RAM growth beyond planned retention.
3. Burst never leaves the broker unhealthy, breaches disk watermarks, or forces message drops.
4. Peak backlog matches `λ−μ` and message-size math.
5. Recovery reaches `B ≤ B_target` within deadline—verified via both ready + unacked (or stream offset lag).
6. Consumer processing/E2E P95/P99 stays within per-phase SLOs; transient errors recover within RTO.
7. Every broker-confirmed `eventId` reaches a complete terminal outcome post-cutoff, with zero missing IDs and one business effect per duplicate delivery.
8. Node disks/CPU/IOPS/network retain enough headroom for single-member failure if HA is required.
9. All benchmark scripts exited cleanly, leaving zero stray test connections or messages in shared environments.

If any condition fails, mark **FAILED on that criterion** with charts and repro steps. Never average scores into a vague "performance grade" while hiding lost data.

## 15. Diagnostic Runbook When Soak or Burst Fails

~~~mermaid
flowchart TD
    S["Soak / burst / drain FAILED"] --> PROF{"Did producer actually<br/>hit target rate?"}
    PROF -->|No| PC["Check PerfTest JVM/CPU/network,<br/>confirms, credentials, blocked publishers"]
    PROF -->|Yes| Q{"Is queue ready/unacked<br/>growing?"}
    Q -->|Ready growing| C["ACK below ingress:<br/>consumers/DB/prefetch/leader"]
    Q -->|Unacked growing| W["Slow handler/DB processing,<br/>excessive prefetch, delayed ACKs"]
    Q -->|Not growing| I{"Are business completed IDs<br/>complete?"}
    I -->|No| LOSS["Check mandatory returns, TTL,<br/>overflow, DLX, missing eventIds"]
    I -->|Yes| LAT["Check P99 latency and resource headroom"]
    C --> NODE["Node CPU/disk/alarms,<br/>quorum health, retry storms"]
    W --> NODE
    PC --> NODE
    LOSS --> NODE
    LAT --> REPORT["Identify root cause + re-test"]
    NODE --> REPORT
~~~

### 15.1. When Producers Miss Target Rate

1. Inspect **actual sent, confirmed, nacked, and returned** in PerfTest; `--rate` is an input goal, not a result.
2. Inspect load-generator CPU/JVM, GC, NICs, TLS handshakes, and producer thread count.
3. Check publisher confirm windows: sync wait-per-message kills throughput; compare against bounded async confirms with matching safety.
4. Check RabbitMQ connection blocked/flow control, disk/memory alarms, queue length overflow, permissions, and routing.
5. Inspect server disk write latency and quorum replication; if the cluster hit its limit, adding load generators will not help.

**Never turn off publisher confirms** to hit target rate and report it as a confirmed persistent result.

### 15.2. When Producers Hit Target Yet ACK Rate Lags

Diagnose from `ready` and `unacked` shapes:

| Ready | Unacked | Common Explanation | Next Step |
| --- | --- | --- | --- |
| Rising | Steady low | Consumer capacity trails ingress | Scale consumers appropriately or cut work time |
| Steady low | Rising high | Consumers hold many in-flight, slow commits/ACKs | Check DB pool, prefetch, latency |
| Both rising | Rising | Combined overload plus stalled/timed-out consumers | Check connections, thread pools, server flow |
| Both dropping, completions missing | Messages hitting TTL/drop/DLX or broken metrics | Reconcile IDs, DLQ, mandatory returns |
| Ready = 0, high unacked | Not truly empty; dispatched yet unacked | Sum `ready+unacked` and check business outcomes |

**On prefetch:** RabbitMQ suggests testing moderate values (often 100–300) rather than assuming higher is always better. Prefetch `0` is unlimited in AMQP 0-9-1 (subject to queue-type bounds), risking consumer OOM and huge redelivery bursts on reconnect. `basic.qos` does not apply identically to `basic.get` polling.

### 15.3. When Backlog Drains Very Slowly Post-Recovery

Do not blindly crank consumers from 2 to 200:

1. Verify `μ_ack > λ` across 1–5 minute windows rather than judging from a brief dip.
2. Watch **DB throughput/transactions/sec**, lock waits, and connection pools; if DB is saturated, adding consumers can **drop** ACK rate via contention.
3. Check whether retries/backoff and dead-lettering cycle events repeatedly; measure unique business completion IDs instead of deliveries.
4. Inspect quorum leader CPU/disk I/O, follower sync, and node placement rather than total cluster CPU.
5. Recompute `T_drain_estimated` at observed net rate; if deadline is unreachable, trigger approved load shedding, throttle publishers, batch business work, or scale downstream.
6. For streams, inspect lag per **partition/consumer group**—never use work-queue `ready/unacked` for stream catch-up.

**Decision example:** 300,000 backlog, live ingress 700/s, ACKs 800/s → net drain 100/s (~**50 minutes**). To clear in 10 minutes requires net drain ≥ `300,000/600 = 500/s` → target ACKs **1,200/s** against 700/s ingress; verify DB and queue leader have headroom before scaling.

### 15.4. When Disk/RAM Climbs During Soak Tests

**Two fundamentally different growth patterns:**

- **Expected retention/backlog growth:** stream building 24-hour log, lagging consumer ACKs, growing retries/DLQ, lagging quorum compaction.
- **Leak/instability growth:** consumer counts, connections, unacked, heap, or file handles climbing relentlessly under constant traffic and retention.

Inspect per-node free disk, log sizes/compaction cycles, stream segment deletions, and quorum WAL/catch-up. Never delete WAL or stream segment files inside RabbitMQ's data directory—doing so corrupts storage and consensus.

### 15.5. When P99 Is High While Average Looks Clean

Common culprits:

- Occasional oversized messages straining disk/network/serialization.
- Transient DB transaction stalls, GC pauses, or resource contention.
- Raft leader elections or post-failover follower catch-up.
- Batched publisher confirms queueing behind slow disk flushes.
- Retry/backoff delays stretching completion age of older events.
- Clock skew between producer and consumer hosts.

Use histograms, per-`eventId` traces, phase overlays, message-size buckets, and node I/O latency. Never call **DB handler P99** "RabbitMQ P99", and never merge steady + burst P99 into one blurred number.

## 16. Structuring a Reproducible Experiment

### 16.1. Test Manifest / Worksheet

Record before each run:

~~~yaml
experiment:
  id: perf-orders-soak-burst-drain-001
  environment: isolated-lab
  rabbitmq_version: "<actual version>"
  perf_test_version: "<actual version>"
  vhost: perf-lab
  queue: perf.orders.quorum.q
  queue_type: quorum
  queue_members_expected: 3
  publisher_confirms: true
  consumer_ack_mode: manual
  prefetch: 200
  payload_size_bytes: 2048
  phases:
    - name: warmup
      ingress_messages_per_second: 250
      duration_seconds: 300
    - name: steady
      ingress_messages_per_second: 500
      duration_seconds: 3600
    - name: burst
      ingress_messages_per_second: 2500
      duration_seconds: 90
    - name: recovery
      ingress_messages_per_second: 500
      until: "ready_plus_unacked_below_target"
  success_criteria:
    recovery_deadline_seconds: 480
    confirmed_event_id_integrity: true
    no_disk_or_memory_alarm: true
~~~

This manifest is **illustrative documentation**, not a separate workspace file to create. Fill `rabbitmq_version`/`perf_test_version` with **actual observed versions** from the target environment rather than guesses.

### 16.2. Evaluating Results Against a "Failure Budget"

Suppose the SLO allows at most **8 minutes** to recover after a burst:

~~~text
Backlog peak measured      201,000 messages
Ingress during recovery      500 messages/s
ACK rate observed          1,100 messages/s
Net drain observed           600 messages/s
Theoretical drain time       335 seconds
Actual drain time            390 seconds
Recovery deadline            480 seconds
~~~

If metrics confirm `ready+unacked` settled by **390 seconds** with full ID integrity, the drain deadline passed; the 55-second gap over theory comes from reconnects, scheduling, uneven ACK throughput, DB latency, or polling intervals. Keep illustrative "actual" numbers strictly distinct from real test outputs.

If actual drain took 550 seconds, the test **FAILED recovery deadline**, even if 24-hour average throughput exceeded 500/s. Report per-window net drain, failover gaps, and event age to explain why.

### 16.3. Repeatability Procedure

1. Snapshot cluster config, queue types, members, vhost ACLs, policies, and baseline disk **pre-test**.
2. Confirm test queues start free of old backlogs. Reset/clean only **authorized test resources**—never purge shared or live queues.
3. Sync clocks via NTP; log ISO timestamps for every phase boundary and rate change.
4. Warm up thoroughly; verify metric scrapes and load generators run cleanly.
5. Execute soak and burst under **duration, message-count, and disk-budget caps**; never run unthrottled.
6. Enable/scale drain consumers while keeping live producer ingress running per workload.
7. Wait for both queue-depth **and** business-completion convergence under a bounded timeout.
8. Reconcile confirmed `eventId`s against completed/terminal failures; record duplicates, retries, and returns.
9. Archive phase-by-phase reports and config artifacts before cleaning up **isolated lab queues/vhosts**.

### 16.4. Preventing Load-Generator Bottlenecks

One publisher process has finite CPU, network, and confirm-window capacity. Never declare RabbitMQ tops out at 30,000/s if PerfTest's JVM is GC-thrashing, its container is CPU-throttled, or its client NIC is saturated.

Monitor the load generator alongside the broker:

- CPU usage, JVM GC pauses, heap, native memory.
- Network sent/received bytes, socket retries.
- Target vs. actual publishes, confirms/NACKs/returns.
- TLS overhead, producer/connection/channel counts.
- Burst pacing accuracy, clock sync, and sampling interval.

**Practice:** spin up a second PerfTest client on another lab host when the broker still has headroom; use multiple PerfTest instances across workloads/queues rather than pushing one queue infinitely.

## 17. Practical Test Matrix

| ID | Scenario | Specific Workload | Verification Condition |
| --- | --- | --- | --- |
| T01 | Short warm-up | 250/s for 5 min | Excluded from steady-state stats |
| T02 | Single-queue soak | 500/s for 1 hour | Flat queue depth, zero alarms, P95/P99 pass |
| T03 | 5× burst | 2,500/s for 90 s | Actual publish rate verified, peak backlog tracked |
| T04 | Consumer 450/s vs. 500/s ingress | 600 s | Backlog grows ~30,000 if no drops/expiry |
| T05 | Consumer 600/s vs. 2,500/s burst | 90 s | Backlog adds ~171,000 |
| T06 | Recovery ACK 1,100/s vs. 500/s ingress | Until drained | Net drain ~600/s, theoretical 335 s |
| T07 | Recovery ACK equals ingress | Start with large backlog | Backlog never shrinks; test fails drain |
| T08 | Producers stopped completely | Drain with zero ingress | Contrast `B/μ` vs. `B/(μ−λ)` |
| T09 | Sweep prefetch 1/50/200/500 | Identical workload | Find throughput plateau and unacked/heap cost |
| T10 | Message size 1 KiB/10 KiB/100 KiB | Fixed msg/s | Compare disk/network/confirm P99 |
| T11 | Multi-queue soak | Balanced leaders/consumers | Verify cluster utilization without single-queue extrapolation |
| T12 | 5× DB latency | Real app consumer | Processing P99, ACK rate, backlog, recovery |
| T13 | Quorum loses one member | Real 3-member cluster | Failover/RTO, confirms, redelivery, catch-up |
| T14 | Broken DLX destination | Lab retry/parking queue | Ensure main-queue drops don't hide lost data |
| T15 | Lab disk alarm | Isolated threshold, bounded load | Publishers blocked; zero confirmed events lost |
| T16 | Crash consumer post-DB-commit | Fault injection | Redelivery duplicate, single business effect |
| T17 | Slow/replaying stream reader | Native Stream Protocol | Offset lag shrinks while log stays per retention |
| T18 | Abrupt PerfTest kill | Some confirms unknown | Reconcile via `eventId`/idempotency; don't assume total loss |
| T19 | Saturated single load generator | Monitor JVM/CPU/network | Separate client bottleneck from broker |
| T20 | Combined soak + burst + failover | Approved fault scenario | Validate real post-incident recovery deadline |

**Run each case under its own ID**; never change multiple variables (message size, prefetch, queue type, concurrency) in one run and guess causality. When running 5× spikes, cap duration and disk budgets so labs never run out of space.

### Lab A — Building a Soak Baseline

1. Provision `perf.orders.quorum.q` on a three-node lab cluster; verify membership and free disk.
2. Run PerfTest with 1 producer/1 consumer, 2,048-byte messages, confirms, manual ACK, prefetch 200, 500/s for 60 minutes.
3. Capture per-minute actual confirmed publish rate, ACK rate, `ready+unacked`, and confirm/consumer P95/P99.
4. Plot slopes of `messages_ready`, `messages_unacknowledged`, disk used, and RSS/JVM memory.
5. Pass soak only when metrics hold steady—not simply because the broker stayed alive for an hour.

**Deliverables:** manifest, four-metric charts, queue member status, accepted/ACK totals, SLO pass/fail.

### Lab B — Burst and Backlog Modeling

1. Run Java 17 `BacklogDrainModel`, verifying `30,000 + 171,000 = 201,000`.
2. Use PerfTest `--variable-rate` for 500/s → 2,500/s → 500/s over matching durations.
3. Run a consumer process/app capable of shifting work time or concurrency per phase to match `450/s → 600/s → 1,100/s`. **Never run a fixed consumer-rate** and pretend it matches the model.
4. Inspect measured peak backlog; explain gaps via actual sent/confirmed, ACKs, redeliveries, TTL, and sampling.
5. Recompute drain using **actual** net drain and record variance against theory.

**Deliverables:** phase-annotated chart, `B_peak`, `T_drain_actual`, `T_drain_theoretical`, variance explanation.

### Lab C — Drain with Ongoing New Traffic

1. Pre-populate 100,000 persistent messages into a **dedicated test queue** with consumers stopped.
2. Run consumer-only at 1,000/s with zero producers; ideal time ≈ 100 s.
3. Repeat with a producer still adding 500/s while consumers ACK 1,000/s; ideal time ≈ 200 s.
4. Track both `ready` and `unacked`, never ready alone.
5. Track `eventId`/terminal outcomes; explain why DLX/TTL expiry is not business completion.

**Deliverables:** comparison of both drain curves and `B/(μ−λ)` calculations from measured rates.

### Lab D — Consumer Prefetch and Database Bottleneck

1. Run a Spring listener with `prefetch=1`, `50`, `200`, and `500`, holding consumer count, message size, and producer rate constant.
2. Measure actual ACK throughput, `unacked`, consumer CPU/heap, DB transaction latency, and duplicate counts.
3. Step concurrency 2 → 4 → 8 (as infra allows) **without** scaling unboundedly.
4. Locate where throughput stops climbing due to DB pool or quorum leader saturation.
5. Select the prefetch/concurrency with the best latency and headroom rather than blindly picking the highest number.

### Lab E — Failover, Retries, and Integrity

1. On a healthy three-member quorum queue, publish events with unique `eventId`s and confirms enabled.
2. Stop one member/leader **on the lab cluster only**; measure confirm interruption, redeliveries, and ACK recovery time.
3. Restart the member; watch follower catch-up, disk I/O, and recovery drain time.
4. Kill a consumer post-DB-commit pre-ACK; verify redelivery produces zero duplicate business side effects.
5. Reconcile confirmed IDs against completed/terminal failures before cleaning test data.

**Deliverables:** failure interval table, RTO, confirm P99, duplicate delivery counts, and idempotency verification.

### Lab F — Stream Offset Lag

1. Create a lab stream with configured retention and verified replica membership.
2. Using **Stream PerfTest / native Stream Client**, push producer rate above consumer rate temporarily.
3. Measure offset lag **per partition/consumer**, then raise consumer capacity or throttle ingress to shrink lag.
4. Compute catch-up time from net rate—never use `messages_ready` as for work queues.
5. Verify records remain retained per retention policy after catch-up, and evaluate the risk of retention expiring records before lagging consumers read them.

## 18. Self-Assessment Questions

1. How do soak tests, burst tests, and backlog recovery tests differ in what they measure?
2. Why can't `publisher confirm ACK` replace `consumer ACK` when calculating backlog drain speed?
3. A queue receives 900/s while consumers complete 650/s for 8 minutes; how much backlog builds?
4. With 150,000 backlog, 700/s incoming, and 1,000/s consumer ACKs, what is the ideal drain time?
5. If `μ_rec = λ_rec`, will extending test duration ever bring backlog to 0?
6. Why does `messages_ready=0` not prove draining is complete?
7. Does PerfTest's `--consumer-rate` limit **each consumer** or all consumers combined?
8. Why shouldn't persistent+confirms benchmarks be compared as equivalent to non-persistent+autoAck?
9. When producer and consumer run in separate processes, why does PerfTest need `--use-millis` for latency?
10. Why does a three-member quorum queue have different throughput and availability from a classic queue on a three-node cluster?
11. Why do stream logs still hold data after a consumer catches up to the latest offset?
12. A DLX empties the main queue quickly while business completions stay flat; should you report "drain succeeded"?
13. Why can't 1,100 ACKs/s drain 201,000 messages in 183 seconds when producers keep sending 500/s?
14. During a soak test, queue depth is steady yet one pod's RAM climbs steadily without recovering; how should the test be judged?
15. Why can raising concurrency to 100 reduce DB throughput compared with 8 consumers?
16. Which metrics distinguish a saturated load generator from a saturated RabbitMQ broker?
17. Broker-confirmed events are missing completions after cutoff; where do you check before calling them lost?
18. Why must recovery deadlines be defined pre-test and measured per phase?

## 19. Checklist Before Signing Off on Performance Test Results

1. **Right scope:** RabbitMQ version, queue type, replica membership, topology, vhost, policies, and downstream match the target scenario.
2. **Right load:** desired vs. actual rates verified, realistic message sizes/headers, accurate per-queue fanout.
3. **Right safety:** persistent messages, publisher confirms, manual ACKs, retries/DLX, and idempotency match production.
4. **Clear phases:** warm-up, steady soak, burst, recovery, cool-down, and fault injection have explicit start/end timestamps.
5. **Adequate duration:** soak runs long enough to expose backlog, memory, disk, and compaction/retention behavior.
6. **Complete metrics:** client sent/confirmed/returned, queue ready/unacked/acked/redelivered, node disk/memory/CPU/network, and app business completions.
7. **Valid latency:** P95/P99 per phase, synchronized cross-process clocks, separating protocol latency from business E2E.
8. **Accurate drain math:** use `B/(μ_ack−λ)` with measured rates including ongoing ingress; report theory vs. actual.
9. **Safe fault testing:** test redeliveries, restarts, network/blocking, and node faults **strictly in lab** with timeouts/stop conditions.
10. **Verified integrity:** confirmed `eventId`s reach terminal outcomes, zero missing IDs, duplicates trigger single business effects.
11. **Headroom verified:** no unintended disk/memory alarms, headroom preserved for peaks and replica catch-up.
12. **Actionable decision:** explicit pass/fail per SLO, pinpointing bottlenecks and reproducible optimal configs.

## 20. Official References

- [RabbitMQ — PerfTest](https://perftest.rabbitmq.com/): `--rate`, `--variable-rate`, `--consumer-rate`, `-z`, confirms, prefetch, pre-population, latency, and Prometheus export.
- [RabbitMQ — Performance Testing](https://www.rabbitmq.com/docs/perf-tuning): overview of throughput/latency drivers and realistic topology benchmarking.
- [RabbitMQ — Monitoring with Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus): `/metrics` and `/metrics/detailed`, queue coarse/delivery metrics, scrape overhead.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): messages ready/unacked, rates, health, memory and disk alarms.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): manual ACK, prefetch, publisher confirms, and redeliveries.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): `basic.qos` scope, consumer prefetch, and trade-offs.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): publisher confirms, asynchronous confirmations, returns, and flow control.
- [RabbitMQ — Free Disk Space Alarms](https://www.rabbitmq.com/docs/disk-alarms): free disk watermarks and publisher blocking.
- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms): resource alarms and cluster-wide effects.
- [RabbitMQ — Classic Queues](https://www.rabbitmq.com/docs/classic-queues): RabbitMQ 4.x classic queues, storage semantics, and performance.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): Raft, members, replication, delivery limits, prefetch, and recovery.
- [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams): append-only logs, offsets, retention, Stream Protocol, and throughput-oriented workloads.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): outages, unknown publish outcomes, client recovery, and duplicate handling.
- [RabbitMQ Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): channels, `basicPublish`, confirms, consume, `basicAck`, recovery.
- [Spring AMQP — Listener Container](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): prefetch, concurrency, ACK modes, and consumer error handling.
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): measuring business processing and publish timing in Spring.

> **Takeaway:** **Soak** proves long-term stability, **burst** proves spike absorption, and **drain** proves timely recovery from backlog. On work queues, backlog grows when `λ > μ_ack` and shrinks only when `μ_ack > λ`; approximate drain time is `B/(μ_ack−λ)`, **never `B/μ_ack` while producers remain active**. Accept a benchmark only when data safety, duplicate/idempotency handling, P95/P99, queue depth, disk alarms, and business outcomes are all measured together on **one consistent, realistic workload**.