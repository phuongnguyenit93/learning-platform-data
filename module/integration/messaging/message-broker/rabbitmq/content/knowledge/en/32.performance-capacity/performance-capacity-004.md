# RabbitMQ PerfTest and Designing Realistic Load-Test Scenarios

A development team ran RabbitMQ PerfTest with **one queue, 12-byte messages, an unlimited send rate, publisher confirms disabled, and consumer auto-ack**. The tool reported very high throughput. Yet when deploying the real ordering system, the application had to send 4–32 KiB JSON payloads into **three-member quorum queues**, await publisher confirms, run 15 ms database operations, and ack messages after commit. Throughput dropped, p99 latency climbed, and backlog accumulated. The initial test result was **not wrong**, it simply measured a **completely different workload**.

This lesson belongs to the **Performance and Capacity** chapter of the RabbitMQ module. The focus is using **RabbitMQ PerfTest** to construct scenarios close to Java or Spring AMQP publishers/consumers in an asynchronous messaging system: exchanges, queues, bindings, routing, publisher confirms, consumer acknowledgements, retry/DLQ, quorum queues, load limits, and cluster operations. There is no single "RabbitMQ achieves X msg/s" number valid for every machine, queue type, or SLA.

**Version scope:** Examples use PerfTest **2.26.0** (official documentation updated November 2026), RabbitMQ 4.x, and **AMQP 0-9-1**. Standard PerfTest is **not** a tool for benchmarking RabbitMQ Streams over the stream protocol; to benchmark the stream protocol, use the separate **Stream PerfTest**. Always verify flags via `java -jar perf-test.jar --help` on your pinned release before running.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **baseline/saturation benchmarks**, **realistic load tests**, **soak/endurance tests**, **burst tests**, and **failure-recovery tests**.
2. Install/run PerfTest via JAR or container, verify versions, and avoid accidentally overloading production RabbitMQ.
3. Choose the right flags for publisher/consumer counts, queue types, persistent messages, confirms, acknowledgements, prefetch, payload, rate, and duration.
4. Design profiles with **multiple queues**, fan-out, mixed message sizes, slow consumers, backlogs, and peak traffic.
5. Understand the difference between **offered load**, **achieved publish rate**, **confirmed throughput**, **consumer ack/processed rate**, and queued backlog counts.
6. Interpret **p50/p95/p99** latencies, publisher confirm latency, in-flight messages, and locate the onset of instability.
7. Separate limits originating from the **load generator, network, broker nodes, quorum replication, disk**, and **consumer application**.
8. Record full experimental conditions, run warm-ups, execute repeated runs, hold control variables steady, and evaluate SLOs.
9. Build a test matrix covering real faults: node loss, leader failover, network partition, retries, and redeliveries.
10. Write a capacity report usable for selecting node/replica counts, headroom margins, and scaling plans.

## 2. What PerfTest Measures—and What It **Does Not**

RabbitMQ PerfTest is maintained by the RabbitMQ team and uses the **RabbitMQ Java Client** to spawn producers/consumers and aggregate interval results. It can configure payloads, topology, publisher confirms, consumer acknowledgements, prefetch, rates, client counts, and even export Prometheus metrics.

| Measured Relatively Directly | Requires Other Tools / Data to Conclude |
| --- | --- |
| Messages sent/received per second under PerfTest config | Real **business transaction** throughput in Spring Boot |
| Publisher confirm rate and confirm latency with confirms on | DB commit durability after consumer acknowledgement |
| PerfTest message latency between publisher/consumer | E2E latency across HTTP → outbox → RabbitMQ → downstream DB |
| Impact of queue type, queue count, payload, and prefetch | CPU/GC/connection pooling of the real app if app isn't running |
| Backlog when consumers slow down or pause | Effects of databases, caches, REST calls, business validation |
| Effect of scaling publishers/consumers | Cost of schema conversion, Jackson, tracing, complex authz |
| Broker fault tolerance in lab | Actual system RPO/RTO if the app itself is not tested |

**Separate two benchmark tiers:**

- **Broker capacity benchmark:** Uses PerfTest deliberately stripped of most application overhead to map relative limits of RabbitMQ and infrastructure. This is a baseline, **not an application SLA guarantee**.
- **Workload-representative benchmark:** Preserves key properties of the real system (persistence, confirms, manual acks, quorum, queue count, size distribution, consumer delay, WAN/TLS). Pair PerfTest with **the real app/consumer** when end-to-end limits must be measured.

For workloads using the RabbitMQ Stream native protocol, Kafka API, or HTTP APIs, **AMQP 0-9-1 PerfTest is not a complete model** of the target protocol. Never transfer results across protocols while ignoring differences in batching, offsets, retention, and replication.

## 3. Test Types and the Questions Each Answers

| Test Type | Primary Question | Suggested Execution |
| --- | --- | --- |
| **Smoke** | Can we connect; do routing/ack/confirm work? | Few messages, short duration, 1 queue |
| **Baseline** | How much can the broker handle with minimal topology? | 1–2 producers, 1 queue, fixed configuration |
| **Steady-state load** | At target load, is the queue stable and p99 within SLO? | Fixed rate, long enough run, non-growing backlog |
| **Step-load** | At what level do latency and backlog spike? | Step rate up in increments, measure each step |
| **Burst** | How much backlog does a 30–120 s peak create, and how fast does it drain? | `--variable-rate` paired with consumer rate |
| **Soak/endurance** | Over several hours, do memory/disk/throughput drift or leak? | Steady rate, long duration, monitor nodes/clients |
| **Backlog/drain** | If consumers stop for 10 min, how long to drain? | Producer-only → consumer-only or slow consumers |
| **Failure/recovery** | On leader/node/network loss, how do confirms and redeliveries behave? | Fault injection on lab cluster, audit IDs |
| **Capacity planning** | How many nodes/headroom are needed for real peaks? | Multiple runs on production-equivalent topology |

Set a quantitative goal before picking flags. **Hypothetical** example:

> The orders service targets 4,000 events/s normal load, bursting to 8,000 events/s for 60 seconds; p99 publish confirm under 250 ms; p99 event delivery latency under 1 second in steady state; zero loss of confirmed messages when one node in a three-member quorum queue fails; post-burst, backlog must return to baseline within 5 minutes.

These numbers are **not RabbitMQ benchmarks or default recommendations**. They illustrate how to write test requirements; in real systems derive them from measured traffic, SLOs, and resource limits.

## 4. Extracting a Workload Profile from Production Data

Before running PerfTest, collect **authorized** data from RabbitMQ Management/Prometheus, application metrics, and architecture diagrams. If production restricts exporting sensitive data, collect only **statistical distributions and synthetic payloads with matching traits** rather than copying live messages.

| Workload Dimension | What to Collect | Why It Affects Performance |
| --- | --- | --- |
| Offered publish rate | avg, minute p95, peaks at 1 s / 30 s / 5 min, daily cycles | Steady load behaves differently from bursts |
| Publishers and connections | Replicas, actual connections/channels/workers | Connection, channel, heartbeat, and CPU costs |
| Exchange/bindings | direct/topic/fanout, binding count and queues matched per publish | Fan-out multiplies queue writes |
| Active queue count | Hot/cold queues, queues per tenant, DLQs/retries | One hot queue does not represent 100 queues |
| Queue type | Classic, quorum (member count), streams if applicable | Disk, replication, and latency differ |
| Message durability | Persistent vs. transient, durable queues | I/O and storage guarantees |
| Payload | p50/p95/p99 bytes, JSON/binary, entropy/compression | Network, memory, disk, serialization |
| Publisher confirms | On/off, async outstanding, timeouts, mandatory returns | Durability, latency, and backpressure |
| Consumers | Concurrency, ack mode, prefetch, batch ack | Throughput, redeliveries, and in-flight counts |
| Business processing | Handler CPU/DB/HTTP time distributions | Consumer bottlenecks and backlogs |
| Retry/DLX/DLQ | Failure ratio, TTL/delayed retries, dead-letter rate | Generates extra load, not "new" traffic |
| Retention/backlog | Ready/unacked, age, outage backlogs | Disk/capacity and drain rates |
| Cluster topology | Node count, leader/member placement, AZs, disk class | Quorum consensus, cross-AZ RTT |
| Security/network | TLS, LBs, VPC/regions, bandwidth/RTT | Handshakes/CPU/network jitter |
| Operational risk | Memory/disk alarms, rolling upgrades, leader changes | Reduces available capacity during incidents |

### 4.1. Simulated Profile Example: Orders + Billing

| Attribute | Assumption Used in Test |
| --- | --- |
| Average target | 2,000 logical events/s |
| 1-minute peak | 6,000 events/s |
| Message size | 70%: 1 KiB, 25%: 8 KiB, 5%: 64 KiB |
| Queue layout | 24 quorum queues, three members each |
| Fan-out | Average 1.3 queue copies per publish |
| Producer | 4 replicas, each using a connection/channel pool |
| Consumer | 48 consumers, manual ack, prefetch 100 |
| Handler | Median 8 ms, tail 50–200 ms, database-dependent |
| Steady goal | No long-term backlog growth; confirm p99 under 250 ms |

This is purely a **synthetic fixture**, not data from any user system. Basic PerfTest has no single flag for "70% 1 KiB, 25% 8 KiB, 5% 64 KiB" weighted mix. To simulate that, run **multiple concurrent PerfTest processes** at proportional rates and sizes, or use a custom load generator. `--variable-size` changes sizes **over time**, not as a simultaneous mixed distribution.

### 4.2. Alignment Diagram Between Test and Reality

```mermaid
flowchart LR
    M["Real workload metrics<br/>rate, size, routing, ack"] --> PROFILE["Workload profile<br/>SLOs + distributions"]
    PROFILE --> CFG["PerfTest scenario<br/>topology + flags"]
    CFG --> GEN["Isolated load generator"]
    GEN --> MQ["Test RabbitMQ cluster<br/>nodes/AZs/disks near production"]
    MQ --> OBS["Prometheus/Grafana<br/>node, queue, client"]
    OBS --> RESULT["Throughput/latency/backlog<br/>capacity & headroom"]
    RESULT -. "refine profile<br/>on mismatch" .-> PROFILE
```

**Never accept a parameter just because it is PerfTest's default.** Defaults are convenient for quick baselines, yet must be deliberately overridden when aiming for **realistic load**.

## 5. Safe Preparation and Installing RabbitMQ PerfTest

### 5.1. Isolate the Benchmark Environment

**Never run rate-unlimited PerfTest against a production broker** without approved plans, quotas, schedules, and operational authorization. By default PerfTest publishes as fast as the generator can push, risking resource alarms, disk exhaustion, or production impact.

Pre-test checklist:

1. Use a dedicated **lab/staging RabbitMQ cluster**, or an approved, resource-bounded benchmark vhost/queue.
2. Create a `perf_lab` account scoped solely to vhost `perf_lab`; never use `guest` or production admin accounts.
3. Record RabbitMQ/Erlang/PerfTest/JDK versions; pin container images and PerfTest JAR versions.
4. Use **dedicated prefixed queue names**; never reuse production queues/consumers. Never enable `--predeclared` on queues holding live messages.
5. Set runtime (`-z`) and publishing rate (`--rate`) limits on initial runs.
6. Verify monitoring, free disk, file descriptors, connection limits, network, and safe stop controls.
7. Prepare cleanup that deletes **only** benchmark queues afterward; never delete DLQs or queues with important data.

### 5.2. Installing via JAR

PerfTest is distributed as an **uber JAR** on the project's GitHub Releases page; official docs recommend the JAR over deprecated `zip/tar.gz` archives. Download from the official source, verify SHA256/checksums or provenance per org policy, then:

```bash
# Paths assume the file was previously downloaded and verified.
java -version
java -jar perf-test.jar --help
java -jar perf-test.jar --metrics-help
```

Never auto-fetch `latest` inside comparative pipelines: if the tool version changes between Run A and Run B, conditions are no longer comparable.

### 5.3. Running PerfTest via Container

The official Docker image is published as `pivotalrabbitmq/perf-test`. Help-only example:

```bash
docker run --rm pivotalrabbitmq/perf-test:latest --help
```

**For controlled benchmarks**, replace `latest` with a pinned tag/digest and record the actual image digest. The container must sit on a network **able to reach the RabbitMQ broker**; `localhost` inside the container is not the host's `localhost`. If the broker and PerfTest share a machine, document CPU/memory contention; placing the load generator on a separate VM/node is better.

### 5.4. URI, Vhost, and Security

Lab example:

```bash
# Never put real passwords directly in commands saved to shell history.
# Example assumes export from secret store/CI in a lab network.
export PERFTEST_AMQP_URI="amqp://perf_lab@rabbitmq.lab.internal:5672/perf_lab"

java -jar perf-test.jar \
  --uri "$PERFTEST_AMQP_URI" \
  --producers 1 --consumers 1 \
  --queue perf.lab.smoke \
  --rate 100 --size 1024 \
  -z 30 --id smoke-01
```

The URI above **contains no password** and is illustrative only. Depending on broker policy, clients still need credentials via a credential provider or TLS/mTLS. For production-like setups, use `amqps://` with proper truststore and hostname verification—never disable TLS verification to boost benchmark scores. When credentials must pass in a URI, avoid plain text in shell history, process lists, or shared dashboards; use secret injection per organizational standards.

**Crucial defaults:** Standard PerfTest sends tiny messages (12 bytes), publishes as fast as possible by default, and does not necessarily enable confirms; ack behavior depends on `-a`. Always state these choices explicitly in test reports.

## 6. Essential Flags Table and Common Confusions

Primary reference: <https://perftest.rabbitmq.com/> (PerfTest 2.26.0). Flags in this table follow that documentation; run `--help` to confirm against your exact version.

| Flag | Meaning | Realistic-Load Notes |
| --- | --- | --- |
| `--uri` | AMQP 0-9-1 URI to broker/vhost | Target the real node/LB/zone network path |
| `--producers` / `-x` | Number of publisher clients | Does not equal HTTP thread count or total service instances |
| `--consumers` / `-y` | Number of consumer clients | Match concurrency to real downstream capacity |
| `--queue` / `-u` | Queue name | Fix the name; avoid random queues when controlled reuse is needed |
| `--queue-pattern`, `--queue-pattern-from/to` | Create a range of queues | Avoid measuring only a single hot queue |
| `--exchange` | Target exchange for publishing | Requires matching bindings, not just declaring the exchange |
| `--routing-key` | Routing key for publishers | Mirror real routing topology |
| `--predeclared` | Use pre-existing topology | Do not overwrite queues or declare the wrong queue type |
| `--quorum-queue` | Declare quorum queues | Use explicit queue names; never compare with classic while forgetting replication |
| `-f persistent` | Send persistent messages | Does not imply exactly-once or completed consumer work |
| `--size` / `-s` | Body size in bytes | Default 12 B is **far smaller** than real JSON |
| `--json-body` | Generate random JSON payloads | Values have no business semantics; measures synthetic bodies |
| `--body`, `--body-content-type` | Payload from file(s) / content type | Safe synthetic fixtures prepared before test |
| `--rate` / `-r` | Publish rate limit **per producer** | Total offered rate ≈ `producers × rate` |
| `--variable-rate` | Rate phases in seconds | Simulates bursts/steps rather than flat load |
| `--variable-size` | Vary size over time | **Not** a simultaneous weighted-size mix |
| `--consumer-rate` | Rate limit **per consumer** | Total capacity ≈ `consumers × consumer-rate` |
| `--consumer-latency` | Simulated processing delay in **microseconds** | 1000 µs = 1 ms; not a real DB call |
| `--variable-latency` | Vary processing time by phase | Can simulate sudden downstream slowdowns |
| `-q` / `--qos` | Consumer prefetch | Under manual ack, affects unacked counts and fairness |
| `--multi-ack-every` | Ack multiple messages at once | Differs from per-message ack; reflects batching |
| `-a` / `--auto-ack` | Auto-acknowledge deliveries | Do not use if the real app acks after DB commit |
| `-c` / `--confirm` | Enable confirms; **max outstanding** publishes | `-c 200` is **not** a "200 ms timeout" |
| `--message-properties` | AMQP headers/properties | Set contentType/priority/expiration if workload uses them |
| `-z` | Run duration limit in seconds | Essential safety bound for CI and labs |
| `--id` | Run identifier | Makes comparing multiple runs clear |
| `--metrics-prometheus` | Export metrics for the **PerfTest process** | Different from the broker's `rabbitmq_prometheus` exporter |
| `--use-millis` | Use millisecond clock for cross-process/host latency | Requires clock sync; loses microsecond resolution |

### 6.1. Watch Out for "Per Producer" and "Per Consumer"

For example, `--producers 4 --rate 500` caps **each producer at ~500 msg/s**, so the combined offered rate is **~2,000 msg/s** if generator and broker keep up. `--consumers 4 --consumer-rate 300` caps **~1,200 deliveries/s**. On a single queue with one copy/message, sending ~2,000 while consuming ~1,200 grows backlog by nearly **800 msg/s** before accounting for retries, startup, and throttling.

If an exchange fans out to **3 queues**, the broker records **three queue deliveries** per publish; total queue enqueues/consumer deliveries can exceed published events. Always state clearly whether throughput is reported in `publisher messages`, `routed queue copies`, or `consumer deliveries`.

### 6.3. A Default Trap: **Named Queue** vs. **No Queue Name**

Per official PerfTest documentation:

- When specifying `--queue perf.lab.orders`, all producers publish to that queue via matching routing, and multiple consumers share that queue as **competing consumers**. Each message normally goes to one consumer at a time.
- When **omitting a queue name**, PerfTest can generate a random routing key and **a separate auto-generated queue per consumer**, all bound to the exchange under that key. Each consumer receives **its own copy** of every message.

For example, `--producers 1 --consumers 4` **without `--queue`** can create four queues and observe roughly four deliveries per publish, whereas adding `--queue perf.lab.orders` makes four consumers split the work of **one** queue. Received throughput across those two runs **cannot be compared directly**.

Therefore, every realistic benchmark command must explicitly specify `--queue`, `--queue-pattern`, or `--predeclared --exchange/--routing-key` with verified topology. That is also why capturing queue/binding definitions before locking numbers is good practice.

### 6.2. Prefetch, Manual Ack, and Batch Acknowledgements

An auto-ack PerfTest result can look huge yet fail to reflect a Spring AMQP consumer that acks only after a DB commit. Example:

```bash
java -jar perf-test.jar --uri "$PERFTEST_AMQP_URI" \
  --queue perf.lab.manual-ack \
  --producers 1 --consumers 4 \
  --size 4096 -f persistent \
  --rate 500 \
  --qos 100 \
  --multi-ack-every 50 \
  --confirm 200 \
  -z 120 --id manual-ack-01
```

The command **omits `--auto-ack`**: manual ack is used, and consumers ack in batches of 50. Use `--multi-ack-every 1` to compare against per-message ack. Batch ack reduces frame/overhead yet **increases the window of messages redelivered if a consumer crashes** before sending the ack, requiring matching retry/idempotency handling.

**Comparison note:** If the real app runs `@RabbitListener` with prefetch 250 and 12 consumers, a benchmark with prefetch 1 and 2 consumers measures a completely different regime. When sweeping prefetch to tune performance, hold message size, queue type, confirm policy, rate, and all other variables fixed.

## 7. Baseline Tests First, Then Realistic Workloads

### 7.1. Minimal Baseline — Only to Verify the Environment Works

```bash
java -jar perf-test.jar --uri "$PERFTEST_AMQP_URI" \
  --producers 1 --consumers 2 \
  --queue perf.lab.baseline \
  --size 1024 \
  --rate 300 \
  -z 60 --id baseline-classic-01
```

Purpose: verify connectivity, rates, and metrics collection. **Never cite this result as production capacity**, as persistence, publisher confirms, quorum queues, consumer processing delays, and multi-queue topology are all off.

### 7.2. Enabling Application-Like Reliability

```bash
java -jar perf-test.jar --uri "$PERFTEST_AMQP_URI" \
  --producers 2 --consumers 4 \
  --queue perf.lab.qq-reliable \
  --quorum-queue \
  --size 4096 --json-body \
  -f persistent \
  --confirm 200 --qos 100 \
  --multi-ack-every 1 \
  --rate 500 \
  -z 300 --id qq-reliable-01
```

Explanation:

- `--quorum-queue` creates a quorum queue using broker group-size defaults and available nodes; verify **actual member count and placement**. On a single-node cluster, this test does not represent 3-member replication.
- `-f persistent` sets persistent delivery mode; on quorum queues, data follows quorum queue durability semantics.
- `--confirm 200` caps **at most 200 outstanding unconfirmed publishes**, not a 200 ms timeout.
- `--qos 100` / `--multi-ack-every 1` simulates per-message manual consumer acks.
- `--rate 500` with 2 producers targets ~**1,000 msg/s** offered total, not 500 total.
- `-z 300` runs for ~300 seconds; warm-up samples at the start should be excluded or analyzed separately.

This command moves closer to application reliability, **yet still lacks Spring containers, application JSON deserialization, database commits, business logic, tracing, or real downstream systems**. Add an end-to-end step before finalizing capacity decisions.

### 7.3. Reading Raw Output Critically

**Hypothetical** example of interval output:

```text
time: 45.000s, sent: 990 msg/s, received: 985 msg/s,
min/median/75th/95th/99th latency: 4/12/18/65/140 ms
```

You cannot conclude "the service handles 985 business transactions/s" from this line:

1. `sent` is publisher client rate; with confirms on, inspect **confirmed/nacked/returned** separately.
2. `received` is PerfTest consumer deliveries, **not database commits**.
3. Latency computed by PerfTest reflects publisher-to-consumer timestamps in the active clock mode; it **omits** all business stages.
4. A single 1s/5s line does not represent the entire run; inspect percentiles across the steady-state window and across repeated runs.
5. With multi-queue fan-out, `received > sent` can be normal rather than duplicate bugs.

**Rule:** Read **latency, throughput, backlog, confirms, and resource utilization** together. High throughput accompanied by a growing backlog is not steady state.

## 8. Designing **Multi-Queue** Scenarios and Load Distribution

RabbitMQ PerfTest documentation warns that benchmarking a **single queue** can underutilize cluster CPUs and fails to reflect multi-queue/multi-tenant workloads. One quorum queue has one leader, whereas a cluster with many quorum queues can spread leaders and replica I/O across nodes. Measuring one queue and multiplying linearly by 100 queues is **unreliable**.

### 8.1. Distributing Across 24 Queues on a Lab Cluster

```bash
java -jar perf-test.jar --uri "$PERFTEST_AMQP_URI" \
  --queue-pattern 'perf.lab.orders-%02d' \
  --queue-pattern-from 1 --queue-pattern-to 24 \
  --quorum-queue \
  --producers 24 --consumers 48 \
  --size 4096 -f persistent \
  --confirm 200 --qos 100 \
  --multi-ack-every 1 \
  --rate 100 -z 300 --id qq-24-queues
```

**Reading the numbers accurately:**

- 24 queue names are generated from `perf.lab.orders-01` to `perf.lab.orders-24`.
- 24 producers and 48 consumers are distributed round-robin across the 24 queues (~**1 producer + 2 consumers per queue**).
- `--rate 100` is ~100 msg/s **per producer**, giving ~**2,400 msg/s** total offered load if config and system allow.
- With two consumers per queue and **no fan-out across queues**, the two consumers compete for deliveries from **the same queue** rather than each getting copies.
- Check **group size and leader placement** on every quorum queue. If all 24 leaders sit on one node, that node can overheat while cluster totals show spare headroom.

To measure 24 pre-existing queues with exact application topology, pre-provision via application/IaC and pass `--predeclared`; verify `--queue-pattern`, queue names, and policies match. Avoid accidentally declaring mismatched types/arguments that trigger `PRECONDITION_FAILED`.

### 8.2. Multiple Queues Still Do Not Simulate Fan-Out

If production publishes `orders.created` through a topic exchange to **3 queues**, each publish can cause three logical queue deliveries. A test with 24 queues where each producer feeds **one** queue misses fan-out amplification.

```mermaid
flowchart LR
    P["Producer<br/>1 event"] --> X{{"topic exchange<br/>orders.events"}}
    X --> Q1["orders.billing<br/>quorum"]
    X --> Q2["orders.analytics<br/>quorum"]
    X --> Q3["orders.audit<br/>quorum"]
    Q1 --> C1["Billing consumer"]
    Q2 --> C2["Analytics consumer"]
    Q3 --> C3["Audit consumer"]
```

To benchmark fan-out, **declare exchanges, bindings, and queues ahead of time**, then run publisher PerfTest with `--predeclared --exchange ... --routing-key ...`. Run consumers in separate PerfTest processes or use real applications. Monitor queuing/copies and mandatory returns; publisher confirms only confirm broker handling, not that every downstream consumer completed business work.

### 8.3. Verify Leader Balance and Queue Placement

A three-node cluster with most quorum leaders concentrated on one node behaves differently from one with balanced leaders. In either case, **do not run leader rebalancing mid-test** unless failover/rebalance is explicitly what you are testing. Capture pre-run state:

```bash
# Run by an administrator on the LAB cluster.
rabbitmqctl cluster_status
rabbitmqctl list_queues -p perf_lab name type state

# Inspect key quorum queues (example name):
rabbitmq-queues quorum_status --vhost perf_lab perf.lab.orders-01
```

Never present a multi-queue test on a 1-node broker as capacity proof for a 3-node/3-AZ quorum cluster. Cross-AZ replication and networking materially affect disk, network, and publisher confirms.

## 9. Simulating **Variable Load** Instead of Constant Max Speed

### 9.1. Step/Burst Rates via `--variable-rate`

`--variable-rate` uses `RATE:DURATION` syntax (rate in msg/s **per publisher**, duration in seconds). Phases **loop cyclically** after the last phase if the run continues.

```bash
# One producer: baseline 500/s for 180s, burst 1500/s for 60s,
# then recovery 500/s for 120s; cycles repeat if run longer.
java -jar perf-test.jar --uri "$PERFTEST_AMQP_URI" \
  --queue perf.lab.burst --quorum-queue \
  --producers 1 --consumers 2 \
  -f persistent --size 4096 --confirm 200 --qos 100 \
  --variable-rate 500:180 \
  --variable-rate 1500:60 \
  --variable-rate 500:120 \
  -z 360 --id burst-500-1500
```

**Questions the experiment should answer:**

- Can the broker sustain 1,500/s for 60 seconds?
- If consumer throughput is below the burst rate, what peak backlog builds up?
- Post-burst, is remaining net processing speed enough to **drain backlog within SLA**?
- Does confirm p99 spike during the burst, or only once disk/broker saturates?
- Back at baseline, does backlog drop smoothly or stall due to DLQ/retries?

Never look only at the 360-second average: a system can pass the overall average while breaching latency SLOs badly during the 60-second burst.

### 9.2. Modeling Message Size Distributions Properly

To vary **size over time**, use:

```bash
java -jar perf-test.jar --uri "$PERFTEST_AMQP_URI" \
  --queue perf.lab.sizes --quorum-queue \
  --producers 1 --consumers 2 \
  --confirm 200 -f persistent \
  --variable-size 1024:120 \
  --variable-size 8192:120 \
  --variable-size 65536:60 \
  -z 300 --id size-phases
```

**However**, our realistic profile has 70% 1 KiB + 25% 8 KiB + 5% 64 KiB **simultaneously**, not sequentially. To approximate that mix, run **three concurrent PerfTest processes**, one per size at weighted rates:

| Process | Size | Offered Rate for 2,000/s Total |
| --- | ---: | ---: |
| A | 1 KiB | 1,400 msg/s |
| B | 8 KiB | 500 msg/s |
| C | 64 KiB | 100 msg/s |

Example commands run **concurrently**, using matching queue/exchange routing without accidentally creating three unwanted consumer groups:

```bash
# Terminal A:
java -jar perf-test.jar --uri "$PERFTEST_AMQP_URI" \
  --queue perf.lab.mix-small --producers 1 --consumers 1 \
  --size 1024 --rate 1400 -f persistent --confirm 200 \
  -z 300 --id mix-small

# Terminal B:
java -jar perf-test.jar --uri "$PERFTEST_AMQP_URI" \
  --queue perf.lab.mix-medium --producers 1 --consumers 1 \
  --size 8192 --rate 500 -f persistent --confirm 200 \
  -z 300 --id mix-medium

# Terminal C:
java -jar perf-test.jar --uri "$PERFTEST_AMQP_URI" \
  --queue perf.lab.mix-large --producers 1 --consumers 1 \
  --size 65536 --rate 100 -f persistent --confirm 200 \
  -z 300 --id mix-large
```

**Model fidelity:** Three separate queues alter leader/consumer scheduling compared with **one queue carrying mixed sizes**. If production uses a single mixed-size queue, route **three publisher-only processes into one predeclared topology** (`--predeclared` with shared exchange/routing key/queue) paired with a dedicated consumer group. Disable unwanted default producers/consumers so consumer counts do not inflate above reality, and document this setup clearly in your report.

### 9.3. Random JSON and Fixture Bodies

```bash
# PerfTest pre-builds random JSON payloads; ~16 KiB body.
java -jar perf-test.jar --uri "$PERFTEST_AMQP_URI" \
  --queue perf.lab.json \
  --json-body --size 16000 \
  --producers 1 --consumers 1 \
  --rate 300 -f persistent --confirm 200 \
  -z 180 --id json-16k
```

PerfTest pre-generates a **pool** of JSON payloads and picks randomly from it so payload generation does not skew the benchmark. You can adjust `--body-count` and `--body-field-count` for variety, though an **oversized pool + large payloads** can exhaust memory/GC inside the **load generator** itself.

When production payloads have complex schemas, use **synthetic PII-free JSON fixtures** prepared from authorized templates:

```bash
# orders-a.json/orders-b.json are pre-created synthetic fixtures,
# not files generated in this repository while authoring this guide.
java -jar perf-test.jar --uri "$PERFTEST_AMQP_URI" \
  --queue perf.lab.json-fixture \
  --body orders-a.json,orders-b.json \
  --body-content-type application/json \
  --producers 1 --consumers 1 \
  -f persistent --confirm 200 --rate 300 \
  -z 180 --id json-fixture-01
```

If splitting **publisher-only** and **consumer-only** across two PerfTest processes, the docs require supplying matching `--body` or `--json-body` flags on the consumer side so PerfTest knows how to extract latency timestamps. Never assume consumer deserialization, Jackson validation, signature verification, or DB writes were benchmarked merely because the payload was JSON.

### 9.4. Simulating Slow Consumers

`--consumer-latency` simulates fixed processing delay in **microseconds**, while `--variable-latency` varies delay across phases:

```bash
# Simulates ~10 ms processing per delivery in consumer, no real DB calls.
java -jar perf-test.jar --uri "$PERFTEST_AMQP_URI" \
  --queue perf.lab.slow-consumer --quorum-queue \
  --producers 1 --consumers 4 \
  -f persistent --size 4096 --confirm 200 \
  --rate 500 --qos 100 --multi-ack-every 1 \
  --consumer-latency 10000 \
  -z 300 --id slow-consumer-10ms
```

With four consumers each processing **sequentially** at 10 ms/message, rough theoretical capacity is 4 × (1/0.010) = **400 messages/s**, before network, acks, and scheduler overhead. A producer pushing 500/s will build backlog without scaling or throttling.

This calculation predicts behavior, **not measured throughput**. PerfTest consumer delay is synthetic: it does not model DB connection pools, contention, remote API timeouts, GC, transaction rollbacks, or duplicate-idempotency checks. Use the real consumer application for capacity acceptance.

### 9.5. Never Use `--variable-size` to Simulate Concurrent Size Diversity

Multi-tenant applications interleave small and large payloads concurrently with workload skew. Stepping size by phase swings metrics over time, yet **hides head-of-line blocking caused by large messages interleaved with small ones** in the same queue or consumer. To test that interaction, run concurrent mixed-size producers targeting the real routing topology.

## 10. Producer-Only, Consumer-Only, and Measuring Backlog/Drain

A common operational mistake is testing only `sent ≈ received` on empty queues. When real consumers stop for 10 minutes or DB slows down, queues hold millions of messages, changing disk index and delivery latency behavior.

### 10.1. Pre-Populating a Queue with Persistent Messages

```bash
# Publish up to 100,000 4 KiB messages with NO consumers running.
# Use -C to cap message count so the run terminates.
java -jar perf-test.jar --uri "$PERFTEST_AMQP_URI" \
  --queue perf.lab.backlog --quorum-queue \
  --producers 1 --consumers 0 \
  -f persistent --size 4096 --confirm 200 \
  --rate 500 -C 100000 \
  -z 300 --id backlog-fill
```

PerfTest uses `-C` to cap **published messages**, `-z` for **duration**, and `-D` to cap **consumed messages**. Never set published count below desired consumed count without a timeout, or consumers hang waiting for messages that will never arrive.

On production-like staging, verify free disk and queue limits before pre-populating. At 100,000 × 4,096 bytes, raw body payload **before metadata, quorum replication, or indexes** is already ~**409.6 MB** (decimal); three replicas consume substantially more plus overhead. Never treat `body size × message count` as the final disk forecast.

### 10.2. Running Consumer-Only to Measure Drain Rate

```bash
# Queue already exists with backlog; do not redeclare with different args.
java -jar perf-test.jar --uri "$PERFTEST_AMQP_URI" \
  --predeclared \
  --queue perf.lab.backlog --quorum-queue \
  --producers 0 --consumers 4 \
  --qos 100 --multi-ack-every 1 \
  -z 300 --id backlog-drain
```

**Monitor:** `messages_ready`, `messages_unacknowledged`, consumer delivery/ack rates, queue disk usage, and memory before/after. When a queue has lagging quorum members or disk pressure, drain throughput on a large backlog can differ from empty-queue throughput.

### 10.3. Draining While Producers Keep Running

Let:

```text
arrival_rate λ = new queue copies/s
service_rate μ = total messages processed and acked/s
backlog_change ≈ λ - μ

If μ > λ:
  drain_time ≈ existing_backlog / (μ - λ)
```

For example, if producers enqueue 2,000 deliveries/s, consumers steadily ack 2,500/s, and initial backlog is 150,000 messages, theoretical drain time ≈ 150,000 / 500 = **300 seconds**. If consumers only achieve 2,000/s, backlog **never shrinks**. If service rate drops as disks fill, the calculation turns overly optimistic.

This is a **steady-state estimate**, not an empirical log replacement: fan-out, retries/requeues, dead-lettering, consumer crashes, warm-up, and resource alarms shift `λ` and `μ`. Always report the **observed drain slope** and actual latency.

## 11. Collecting Metrics: **PerfTest**, **Broker**, and **Application** Are Three Distinct Sources

A solid report tracks **offered load**, **achieved load**, **latency**, and **resource health**. PerfTest exposes client metrics, RabbitMQ's Prometheus exporter exposes broker metrics, and the real Java/Spring app exposes consumer/business metrics.

### 11.1. PerfTest Prometheus Exporter

```bash
java -jar perf-test.jar --uri "$PERFTEST_AMQP_URI" \
  --queue perf.lab.metrics --quorum-queue \
  --producers 2 --consumers 4 \
  --rate 300 --size 4096 \
  -f persistent --confirm 200 --qos 100 \
  -z 300 --id metrics-run-01 \
  --metrics-prometheus \
  --metrics-prometheus-port 8090
```

Per PerfTest 2.26.0 documentation, `--metrics-prometheus` opens an HTTP exporter on port **8080 by default**, path `/metrics`. Here we change it to 8090 to avoid conflicts:

```bash
curl --fail http://localhost:8090/metrics

# Inspect exact available metric options:
java -jar perf-test.jar --metrics-help
```

PerfTest exports metrics for **published, confirmed, nacked, returned, consumed, message latency, and publisher confirm latency** when configured, alongside optional JVM/client metrics. **Exact series names can vary by version/exporter**, so inspect `/metrics` on your running process instead of guessing suffixes or copying unverified dashboards.

**Do not confuse this exporter with the RabbitMQ broker:** `8090/metrics` belongs to the **load generator**, whereas the broker's `rabbitmq_prometheus` plugin usually uses **15692/metrics** (unless reconfigured). PerfTest reporting "sent" does not mean the broker reported "confirmed", nor that consumers committed to a database.

### 11.2. Broker Prometheus

```bash
# On LAB RabbitMQ cluster, with admin permission:
rabbitmq-plugins enable rabbitmq_prometheus

# Scrape each broker node:
curl --fail http://rabbit-a1.lab:15692/metrics
```

Groups to monitor:

| Layer | Metrics / Observations | What They Tell You |
| --- | --- | --- |
| Node | CPU, Erlang processes/schedulers, RAM, disk free, file descriptors | Are resources nearing saturation? |
| Network | Throughput bytes/s, inter-node RTT, TCP retransmits | Are bandwidth or packet loss limiting? |
| Connections/channels | Counts, churn, blocked/unblocked connections | Are load generators or apps opening too many connections? |
| Exchange | Publish/confirm/unroutable returned/dropped | Are routing and broker acceptance healthy? |
| Queue | `messages_ready`, `messages_unacknowledged`, ingress/egress rates | Is backlog growing or are consumers lagging? |
| Quorum queue | Leader/member counts, replication and Raft state/health | Are node lag or elections slowing confirms? |
| Persistence | Disk I/O, fsync latency, queue storage usage | Is the persistent/quorum bottleneck on disk? |
| Alarms | Memory/disk resource alarms, blocked publishers | Broker is self-protecting; throughput is no longer normal |

Never claim every quantity exists under a **single fixed Prometheus metric name**. Some require combining the RabbitMQ exporter, node exporter, cloud storage metrics, and `rabbitmq-diagnostics`. For per-queue/per-exchange details, prefer `/metrics/detailed` scoped to needed families instead of always enabling `/metrics/per-object` on large clusters.

### 11.3. Minimal Diagnostic Commands

```bash
# All commands below run only on an authorized LAB broker:
rabbitmqctl cluster_status
rabbitmq-diagnostics status
rabbitmq-diagnostics alarms
rabbitmqctl list_connections name user vhost channels state
rabbitmqctl list_queues -p perf_lab \
  name type messages_ready messages_unacknowledged consumers
```

Before and after each run, capture queue/cluster state. If `messages_ready` has not returned to baseline and the goal was a clean steady-state run, two runs cannot be compared as identical conditions.

### 11.4. Sample Prometheus Scrape Config

```yaml
scrape_configs:
  - job_name: perftest-load-generator
    static_configs:
      - targets:
          - loadgen-01.internal:8090

  - job_name: rabbitmq-brokers
    static_configs:
      - targets:
          - rabbit-a1.internal:15692
          - rabbit-b1.internal:15692
          - rabbit-c1.internal:15692
```

This is a structural example. Configure network/firewall/TLS for your environment; never expose metrics publicly. When running multiple PerfTest processes, assign each exporter a distinct port/host and scrape **all of them** without overwriting or colliding series. Attach `scenario`/`run_id`/`environment` labels at scrape or dashboard level so distinct test runs never merge.

### 11.5. The PerfTest Client Itself Can Be the Bottleneck

With very large producer/consumer counts, PerfTest can exhaust **OS file descriptors**, **native threads**, heap/GC, or NIC capacity before the broker. Official docs note each producer/consumer incurs significant connection/thread overhead by default. Spread load across **multiple PerfTest processes/hosts**, or tune `--heartbeat-sender-threads`, `--producer-scheduler-threads`, `--consumers-thread-pools`, or `--netty-threads` according to your workload and version.

Example for **many low-rate clients** (not needed for 1–4 producers):

```bash
java -jar perf-test.jar --uri "$PERFTEST_AMQP_URI" \
  --queue-pattern 'perf.lab.iot-%d' \
  --queue-pattern-from 1 --queue-pattern-to 100 \
  --producers 100 --consumers 100 \
  --publishing-interval 5 \
  --producer-random-start-delay 30 \
  --heartbeat-sender-threads 10 \
  --consumers-thread-pools 10 \
  -z 300 --id iot-low-rate
```

With `--publishing-interval 5`, each publisher sends one message roughly every 5 seconds (~0.2 msg/s/client) instead of maxing throughput. Using too short a sampling interval with slow publishers causes msg/s to swing to 0 and spike; adjust PerfTest's `--interval` to avoid misinterpretation.

**Diagnosing client bottlenecks:** If `offered_rate` is set to 8,000/s yet PerfTest only sends 3,000/s while broker CPU is low, do not conclude the broker caps out at 3,000/s. Inspect load-generator CPU/GC/threads/network, connection counts, and the send loop before scaling broker hardware.

## 12. Reading Results: **Offered, Achieved, Confirmed, Consumed, and Latency**

Use precise terminology in every report:

| Symbol | Definition | Example |
| --- | --- | --- |
| `λ_target` | **Requested** rate via `--rate` flag | 2,000 msg/s |
| `λ_sent` | Rate publishers actually call `basic.publish` | 1,950 msg/s |
| `λ_confirmed` | Rate broker returns publisher confirm ACKs | 1,900 msg/s |
| `λ_routed` | Rate of publishes routed per contract | May be below ACK if returns occur |
| `λ_delivered` | Rate broker delivers to consumers | May exceed sent on fan-out/redelivery |
| `μ_acked` | Rate consumers ack deliveries | Not business commits if PerfTest just acks |
| `Q_ready` | Messages waiting for consumers | Can grow under overload |
| `Q_unacked` | Messages delivered, awaiting ack | Depends on prefetch/concurrency |
| `L_confirm` | Time from send → publisher confirm | Tied to publisher durability |
| `L_delivery` | PerfTest producer-to-consumer latency | Depends on clock and timestamping |
| `L_business` | Event created → business DB commit | Measurable only via real app or E2E tracing |

**Do not add/subtract casually:** `λ_sent - λ_confirmed` at a single instant may just be **in-flight confirms**, not lost messages. Returns can still be ACKed. Consumer deliveries can include crash redeliveries; DLQ/retries generate extra traffic. Audit **message IDs** whenever verifying data integrity.

### 12.1. Latency Within One Process vs. Across Multiple Processes

PerfTest defaults to `System.nanoTime()` timestamps inside messages for latency. Those values are **only meaningful when producer and consumer run in the same JVM/process**.

When splitting producer and consumer onto two machines or two PerfTest processes, pass `--use-millis` **on both sides**:

```bash
# Machine A / publisher-only process. Topology is pre-declared.
java -jar perf-test.jar --uri "$PERFTEST_AMQP_URI" \
  --predeclared --queue perf.lab.shared \
  --producers 1 --consumers 0 \
  --size 4096 -f persistent --confirm 200 \
  --rate 300 --use-millis \
  -z 180 --id producer-a

# Machine B / consumer-only process:
java -jar perf-test.jar --uri "$PERFTEST_AMQP_URI" \
  --predeclared --queue perf.lab.shared \
  --producers 0 --consumers 1 \
  --qos 100 --use-millis \
  -z 180 --id consumer-b
```

`--use-millis` uses millisecond precision and **requires clock synchronization** (NTP/chrony) across hosts. A 50 ms clock skew turns a true 20 ms latency into nonsense. For sub-millisecond workloads, cross-host `currentTimeMillis` lacks resolution; never promise accurate sub-millisecond measurements solely via NTP.

When using `--body`/`--json-body` in split-process runs, supply matching body flags to the consumer so it extracts timestamps properly. If messages come from **an app outside PerfTest**, PerfTest does not automatically recognize its timestamp format to compute latency.

### 12.2. Little's Law for Outstanding Confirms

In near-steady state, Little's Law for a publisher confirmation pipeline:

```text
L ≈ λ × W

L = average outstanding messages
λ = confirmed throughput (messages/second)
W = mean time from publish to confirmation (seconds)
```

For example, at steady `λ=2,000 msg/s` and **mean** confirm latency `W=0.08 s`, average outstanding publishes are ~**160 messages**. `--confirm 200` leaves very little headroom if p95/p99 spikes. Raising the window can lift throughput when network-bound, yet increases in-flight messages/heap and `UNKNOWN` outcomes if the connection drops.

**Note:** This uses the **mean**, never plug p99 directly into Little's Law. It describes steady workloads and does not replace burst and failure-window testing.

### 12.3. Why p95/p99 Matter More Than a Single Average

**Hypothetical** example:

| Target Load | Achieved Confirmed | p50 Confirm | p95 Confirm | p99 Confirm | Backlog After 10 Min |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1,000/s | 990/s | 8 ms | 20 ms | 55 ms | 0 |
| 2,000/s | 1,980/s | 12 ms | 45 ms | 120 ms | 0 |
| 3,000/s | 2,970/s | 25 ms | 150 ms | 360 ms | 0 |
| 4,000/s | 3,400/s | 70 ms | 680 ms | 1,400 ms | Growing continuously |

If the confirm p99 SLO is ≤ 250 ms, the 3,000/s test **fails** despite throughput nearly matching target. The 4,000/s run shows saturation: offered rate rises while confirmed throughput lags, and both latency and backlog climb. Never pick "maximum observed throughput" as normal operating capacity.

For reporting, prefer histograms for p95/p99; never average per-node or per-interval p99s and call that the overall p99. Periodic PerfTest console lines show trends, whereas Prometheus histograms should aggregate buckets across the **steady-state window**.

### 12.4. Multi-Criteria SLOs

A scenario passes only when **all of the following hold simultaneously**:

1. Confirm/return/NACK/timeout outcomes satisfy the loss/routing policy.
2. Achieved throughput meets load requirements during the measurement window.
3. Confirm latency and delivery latency meet their respective p95/p99 SLOs.
4. Backlog does not grow continuously in steady state; bursts drain within committed limits.
5. Node CPU, disk I/O, memory, file descriptors, network, and quorum health retain headroom.
6. When stopping one node per the failure model, the app recovers within RTO/RPO targets.

The highest load passing every criterion is **sustainable capacity** for that tested topology and config. If you change queue type, disks, node count, or consumer app logic, re-test before extrapolating.

## 13. Reproducible Test Methodology

A capacity result is trustworthy only when **repeatable under identical conditions** with all changed variables documented.

### 13.1. Three Measurement Phases

| Phase | Example Duration | Purpose | Included in Steady-State Report? |
| --- | --- | --- | --- |
| **Warm-up** | 2–5 minutes | Open connections/channels/queues, settle JVM JIT/GC, disk/OS caches | Typically **no** |
| **Steady state** | 10–30 minutes or per SLO | Measure throughput, histograms, backlog slope, resource usage | **Yes** |
| **Cool-down/drain** | Until queue reaches target state | Reduce/stop publishing, verify backlog drain and node recovery | Reported separately |

Durations are **design guidelines**, not PerfTest rules. Soak tests hunting memory leaks may take hours; 30-second bursts require sub-minute metric granularity to capture spikes.

**Execution note:** `-z 300` caps only the **total run**. It does **not automatically mark** the first minute as warm-up and exclude it from statistics. Slice windows in Prometheus/Grafana or your analysis scripts while preserving raw timestamps.

### 13.2. Controlling Variables and Repeating Runs

A/B runs can drift due to warm nodes, JVM JIT, page cache, disk compaction, network contention, or leftover backlog. Always:

1. Record exact **versions and effective configs** of broker, PerfTest, JDK/Erlang/OTP, and OS/kernel/container limits.
2. Pin **queue type, durability, quorum member count, leader placement, and policies**.
3. Keep the same **generator host**, CPU/memory limits, NIC, LB routing, and TLS settings.
4. Hold **payload sizes/distribution, rate profile, confirms, acknowledgements, consumer count, and prefetch** constant when testing a new variable.
5. Run **at least several independent repetitions** as lab capacity permits, reporting median/p95 and run-to-run spread.
6. Alternate A/B execution order if caching/thermal/compaction effects could bias results.
7. Verify **initial backlog**: empty queues for clean-state tests, exact pre-populated depth for backlog tests.
8. Record **failed** runs and causes (resource alarms, reconnect errors, maxed-out generator)—never cherry-pick only the cleanest run.

### 13.3. One Variable at a Time

**Prefetch sweep:**

| Run | Prefetch | Variables Held Constant |
| --- | ---: | --- |
| A | 20 | 3 quorum members, 2 producers, 4 consumers, 4 KiB, confirms 200, persistent |
| B | 100 | Same as A |
| C | 500 | Same as A |

Never change prefetch, consumer count, message size, and disk type together and conclude "prefetch 500 is faster"—the experiment cannot isolate cause. Multi-parameter tuning may use factorial design, provided every factor and interaction is tracked and analyzed.

### 13.4. Test at Realistic Load, Not Just "Max Until Failure"

An **open-loop load generator** enforcing a fixed rate reveals queueing and backlog whenever the system falls behind. If a generator throttles itself down to match a slow broker/connection, achieved send rate drops, making latency appear falsely clean while the required workload isn't actually served. That is a form of **coordinated omission** when interpreting overload latency.

To mitigate it:

- Always report **target offered rate alongside actual send/confirm rates** next to latency.
- Inspect **missed/late scheduled publishes**, queue growth, and client CPU if available.
- Use workload-realistic target rates over fixed intervals instead of running only "as fast as possible".
- If the generator cannot sustain the rate, scale across multiple machines; do not claim the broker handled the target rate.
- For consumer latency, distinguish **synthetic sleep** from real business work; add application end-to-end tests when needed.

PerfTest is capable of providing solid baselines, yet choosing valid statistics and acceptance criteria remains the test designer's responsibility.

## 14. Capacity Planning from PerfTest Data

Sizing a broker requires combining **message counts**, **bytes**, **copies**, **replication**, **backlogs**, and **durability**.

### 14.1. Computing Realistic Byte Traffic

Using the profile from Section 4:

```text
70% messages: 1 KiB
25% messages: 8 KiB
 5% messages: 64 KiB

Weighted mean payload size =
    0.70 * 1 + 0.25 * 8 + 0.05 * 64
  = 5.9 KiB / logical event
```

With `2,000 logical events/s` and an average of `1.3 queue copies/event`:

```text
Ingest payload throughput:
  2,000 * 5.9 KiB = 11,800 KiB/s ≈ 11.52 MiB/s

Queue copy payload throughput (estimate):
  2,000 * 1.3 * 5.9 KiB = 15,340 KiB/s ≈ 14.98 MiB/s
```

These numbers cover **payload only**, excluding AMQP frames/properties, queue metadata, message store/indexes, Raft logs, fsync, disk compaction, retransmits, headers, TLS, and replication overhead. **Never multiply 14.98 MiB/s by an arbitrary constant and call it real disk IOPS.**

For three-member quorum queues, data replicates across nodes, with network/disk costs varying by leader placement, compression, batching, queue implementation, and storage policy. Measure **disk bytes written, IOPS, fsync latency, and inter-node bytes** directly.

### 14.2. Estimating Backlog Capacity

Suppose `λ=2,000 events/s`, fan-out `1.3`, and **no consumers process for 15 minutes**:

```text
queue deliveries accumulating ≈ 2,000 * 1.3 * 900
                              = 2,340,000 queue copies

payload-only backlog ≈ 2,340,000 * 5.9 KiB
                    ≈ 13.2 GiB
```

This is **not** the disk size to provision. With 3-member quorum replication, disk overhead, persisted indexes/metadata, retention/DLX, headroom, and disk alarms, requirements can be substantially higher. Measure real queues under backlog scenarios with **continuous disk monitoring** and stop before hitting alarms.

### 14.3. Sizing Headroom for Node Failures

Suppose a three-node cluster runs around 50–60% utilization on its limiting resource per node. When one node fails, remaining two-member quorum queues shift leadership and I/O, and clients reconnect to surviving nodes. **You cannot assume** that 60% healthy utilization leaves enough margin on node loss, as bottlenecks can shift to disk, network, CPU, memory, or LBs.

Proper capacity verification requires:

- Running **normal steady state** at target peak.
- Holding load steady, **stopping one follower**, and measuring throughput/latency.
- Recovering, then stopping a **leader** to measure election/recovery.
- Verifying **the two remaining members still hold quorum**, disk capacity, and client reconnects.
- Confirming **degraded-mode throughput** meets RTO/RPO; bringing the node back and inspecting replica catch-up.

If the system handles 4,000/s on three nodes yet drops to 1,800/s on two nodes while the SLO demands 3,000/s, the cluster **lacks headroom** even if healthy peak numbers looked high.

### 14.4. "How Many Nodes for How Many Queues?"

There is no universal "N queues per node" rule for RabbitMQ. A nearly idle queue differs completely from a 20 MiB/s hot queue, a 5-member quorum differs from a 3-member quorum, and 100 active queues with 100 consumers differ from 1,000,000 empty queues without consumers.

Measure:

1. Required message copies/s and bytes/s.
2. Hot/cold queue counts and leader/follower distributions.
3. Concurrency/prefetch/ack batching.
4. Disk IOPS, bandwidth, CPU, memory, and file descriptors.
5. AZ distribution and **narrowest bottleneck** when one node goes down.
6. Maximum incident backlog and drain rate.

For queues with retries/DLQs, include traffic from **redeliveries and dead-lettering**. Never assume all queues carry equal load; include "hot queues" in tests if production exhibits tenant or routing-key skew.

## 15. Testing Failover and Reliability Under Load

Capacity under 100% healthy nodes is insufficient for HA systems. Run the following scenarios **strictly on a lab cluster** with restart/rollback procedures and never delete persistent volumes:

| Scenario | Preparation | What to Measure |
| --- | --- | --- |
| Loss of quorum follower | 3-member quorum across 3 AZs, steady load | Confirm tail latency, throughput, leader/member health |
| Loss of leader | Identify leader first, then stop node | Leader election, reconnect, pending confirms, recovery time |
| Elevated network RTT | Fault injection on app↔broker or inter-node lab links | p99, timeouts, retransmits, queue growth |
| Consumer down 5–15 min | Keep publishing, let backlog build | Disk growth, flow control, drain time |
| Slow consumer DB/REST | Real app or synthetic `--consumer-latency` | Ready/unacked, ack throughput, retries/DLQ |
| Cluster rolling upgrade | Cycle one node at a time in lab | Degraded headroom, zero lost confirms |
| Broker memory/disk alarm | Safe simulation; never force production disk full | Blocked publishers, reconnect/backpressure, alerting |
| Publisher drops before confirm | Keep event IDs for replay | UNKNOWNs, duplicates, and consumer idempotency |

### 15.1. Lost Publisher Confirm Does Not Mean Lost Message

```mermaid
sequenceDiagram
    participant P as PerfTest / Publisher
    participant Q as RabbitMQ Quorum
    participant C as Consumer
    P->>Q: Publish E1
    Q->>Q: Replicate to majority
    Q--xP: Confirm ACK lost due to link drop
    Note over P: Outcome UNKNOWN
    P->>Q: Retry E1 after reconnect
    Q->>C: Delivery E1 (attempt 1)
    Q->>C: Delivery E1 (attempt 2)
    C->>C: Inbox deduplication by eventId
```

PerfTest can measure throughput/latency and confirm failures, yet **never replaces** an application test with **stable event IDs, outbox, consumer inbox, transaction commits, and business assertions**. If a confirm is lost and the publisher retries, a logical event can be published twice. Consumers must deduplicate.

### 15.2. Recovery Time and RPO/RTO

On leader failover, do not ask only "did the broker accept messages again after 15 seconds?" Measure:

- Time from incident start until **app publishers receive normal confirms** (client-visible recovery).
- Whether messages confirmed pre-incident remain in the queue per designed fault tolerance.
- How UNKNOWN attempts are reconciled/retried.
- Whether consumer reconnects/re-acks, redeliveries, and DLQs cause duplicate business effects.
- Once the node returns, whether replication catch-up depresses p99 latency/throughput for an extended period.

Simultaneous two-node failures on a three-member queue can lose quorum; **never use destructive recovery just to make a test pass**. Restore nodes/data per runbooks.

### 15.3. Production-Like Network Topology

A generator on the **same host** as the broker sees tiny RTT compared with an app in another AZ. If production uses TLS through an LB and RabbitMQ quorum replication across three AZs, benchmarks must reflect:

- Placement of producers and consumers (same AZ, cross-AZ, cross-region).
- DNS/LB endpoints, idle timeouts, TLS ciphers/key material.
- Inter-node network latency and availability domains.
- Cloud volume storage latency/throttling.
- Client connection counts, reconnect behavior, and cluster leader distribution.

If budget limits you to a single-node lab cluster, explicitly mark results as **sanity/baseline only**, invalid for signing off quorum/AZ fault tolerance.

## 16. Combining PerfTest with Java/Spring AMQP for Realistic Measurement

PerfTest isolates **broker sizing** from **application sizing**. When SLOs span "HTTP order accepted to invoice written in DB", run at least one validation pass with real application components.

### 16.1. Mapping Between PerfTest and Spring AMQP

| PerfTest | Spring AMQP / Java App | What to Align |
| --- | --- | --- |
| `--producers N` | Replicas × publisher threads/channels | Real concurrency is not necessarily HTTP thread count |
| `--confirm N` | Correlated publisher confirms and bounded outstanding requests | Confirm latency/timeout/backpressure |
| `--size`, `--body` | Jackson MessageConverter and DTO schema | Body/header sizes, serialization CPU |
| `--quorum-queue` | `x-queue-type=quorum` + policies | Group size, leaders, member placement |
| `--consumers N` | `@RabbitListener` concurrency | N consumer instances receiving deliveries |
| `--qos N` | `prefetch` / container QoS | In-flight deliveries |
| `--multi-ack-every` | Listener ack mode, batch ack if configured | Ack timing, redelivery window |
| `--consumer-latency` | DB transactions, REST latency, CPU handling | Synthetic delay ≠ transaction contention |
| `--rate` | Scheduled command/event generation | Offered load and app throughput |
| PerfTest latency | App metrics/tracing & outbox timestamps | Producer→consumer ≠ business E2E |

A Spring Boot consumer might use:

```yaml
spring:
  rabbitmq:
    host: rabbitmq.lab.internal
    port: 5672
    virtual-host: perf_lab
    publisher-confirm-type: correlated
    publisher-returns: true
    listener:
      simple:
        concurrency: 4
        max-concurrency: 4
        prefetch: 100
        acknowledge-mode: auto
```

Here Spring AMQP's `acknowledge-mode: auto` **differs** from RabbitMQ Java Client `autoAck=true` or PerfTest `--auto-ack`: Spring's listener container ACKs after the listener succeeds per configuration, rather than having the broker treat messages as settled upon delivery. When listeners call transactional DB services, inspect commits/rollbacks and error handlers before calling results "business processed".

**Do not treat this snippet as a complete production manifest:** credentials/TLS, retry/DLQ, concurrency thread pools, `RabbitTemplate` confirm callbacks, and transaction boundaries must be engineered separately.

### 16.2. Using PerfTest as **Publisher-Only** with a Real Spring Consumer

Appropriate when suspecting the **database/handler** is the bottleneck:

1. Start staging RabbitMQ with production-like queue/exchange topology.
2. Start the real Spring Boot consumer connected **only** to the benchmark vhost/queue with an isolated test database.
3. Run PerfTest `--producers N --consumers 0 --predeclared` emitting fixture payloads valid for the listener's schema.
4. Step offered rate upward while watching consumer DB commit latency, transaction errors, Hikari pool saturation, and retries/DLQ.
5. Compare `publisher confirm rate` with `consumer business commit rate`; if the broker has headroom while DB throughput ceilings out, adding RabbitMQ nodes will not fix the bottleneck.
6. Clean staging data per test-data policy and ensure zero side effects leak to production email/payment/webhook endpoints.

**Note:** Random JSON from `--json-body` usually **fails** business DTO parsing. Use `--body` with valid fixtures and `--body-content-type application/json`, or a custom publisher generating distinct event IDs. If an identical fixture is reused while the consumer deduplicates by `eventId`, every message after the first gets skipped, producing a **falsely fast benchmark**. Generate **unique event IDs** per contract (without exposing PII), or use a load generator capable of varying IDs.

### 16.3. Using a Real Producer with a PerfTest Consumer

When suspecting **producer Jackson/outbox/confirm callbacks** as the bottleneck, run the real publisher into the benchmark queue with a PerfTest consumer draining it. Warning: PerfTest's consumer requires its own timestamp format in messages to compute **message latency**; messages from external apps do not automatically carry PerfTest's format. When incompatible, use broker metrics for throughput, a dedicated publisher confirm timer, and app traces for E2E—**never report bogus PerfTest latency numbers**.

### 16.4. Limits That Must Not Be Extrapolated

- PerfTest does not simulate **retry storms** triggered by consumer exceptions unless specifically engineered.
- `--consumer-latency 10000` does not model tail-latency spikes when 50 threads contend for 10 DB connections.
- PerfTest ACKs do not equate to **exactly-once business side effects**.
- Synthetic 16 KiB JSON does not automatically match header/correlation/schema/decompression costs of real services.
- The load generator can saturate its own CPU/GC, leaving the broker "healthy" yet missing offered rate.
- Broker publisher confirms do not prove consumer processing; always report strictly by boundary.

## 17. Recommended Scenario Matrix for a Capacity Review Cycle

Instead of ad-hoc commands and screenshots, execute a matrix with **objectives, control variables, signals, and acceptance criteria**.

| ID | Workload | Primary Variable | Evidence to Archive |
| --- | --- | --- | --- |
| `PT-01` | Smoke, 1 classic queue | Connectivity, queue declare, basic ack | Tool version, zero errors, valid routing |
| `PT-02` | 1 quorum queue, persistent, confirms, manual ack | Reliability options | Confirm p95/p99, ack rate |
| `PT-03` | 24 quorum queues, same total offered rate | Queue count / leader spread | Throughput / per-node utilization |
| `PT-04` | Weighted 1/8/64 KiB size mix | Payload bytes | Network/disk and p99 |
| `PT-05` | 4 rate steps 1k→2k→3k→4k | Offered rate | Saturation knee, backlog slope |
| `PT-06` | 500/s → burst 1500/s → 500/s | Peak phase | Peak backlog, drain seconds |
| `PT-07` | Consumers 1, 2, 4, 8 | Consumer count | Fairness, unacked, business CPU |
| `PT-08` | Prefetch 20/100/500 | QoS | p99, throughput, unacked |
| `PT-09` | Auto-ack vs. manual vs. batch ack | Ack semantics | Performance **and** redelivery risk |
| `PT-10` | 100k-event backlog, producer off | Disk/backlog | Drain throughput, queue resource usage |
| `PT-11` | Real DB consumer | Business handler | DB commit p95/p99, pool wait |
| `PT-12` | Leader failover under load | Failure/reconnect | RTO, confirm UNKNOWNs, data integrity |
| `PT-13` | Multi-hour soak | Time | Memory/GC/disk trends, stable rate |

**Mark "PASS" only** when the scenario meets published SLOs with zero ignored broker/client failures. Never compare `PT-01` (classic, non-persistent, no confirms) to `PT-02` (quorum, persistent, confirms) and declare "quorum is X% slower" while ignoring **multiple simultaneous variable changes**.

### 17.1. Step-Load Scenario Record Sheet

```text
RUN_ID: PT-05
RabbitMQ: 4.x; PerfTest: 2.26.0; JDK: (record version)
Topology: 24 quorum queues, RF=3, 3 AZ, balanced leaders
Publishers: 4 processes, 1 producer/process
Consumers: 48 total; manual ack; prefetch 100
Message: persistent; size mix 70/25/5 percent
Confirm window: 200 outstanding per publisher
Phases: 1000/s, 2000/s, 3000/s, 4000/s
Steady period per phase: 15 minutes after warm-up
Acceptance: p99 confirm <250 ms, no backlog slope,
            no resource alarm, no routing failures
Observed confirmed rate by phase: (fill during run)
Observed p95/p99 by phase: (fill during run)
Broker max CPU/disk utilization: (fill during run)
Queue backlog slope: (fill during run)
Pass/fail and bottleneck: (fill during run)
```

This is a **report template**; all numbers are hypothetical targets rather than measured results. Never fill "observed" fields with target values. When running multiple PerfTest processes, synchronize phase start/end schedules and archive logs from every process.

## 18. Troubleshooting: When Benchmarks Produce Unexpected Results

| Symptom | Likely Cause | How to Verify |
| --- | --- | --- |
| Low broker CPU, low sent rate | PerfTest generator CPU/GC/NIC, low `--rate` flag | Generator metrics, offered vs. achieved, threads/FDs |
| `messages_ready` climbs continuously | Consumers slower than producers | Arrival vs. ack rate, consumer count, DB latency |
| `messages_unacknowledged` hovers near prefetch | Slow/non-acking consumers | Consumer processing time, prefetch, error handlers |
| Confirm p99 spikes on quorum | Disk/fsync, Raft replication, inter-node RTT | Node disk latency, leader/followers, alarms |
| 1-queue throughput low, multi-queue higher | Single hot queue leader/CPU bottleneck | Leader placement, node CPU, many-queue run |
| Broker connections enter `blocked` | Memory/disk alarm or resource pressure | `rabbitmq-diagnostics alarms`, connection state |
| PerfTest OOM / native thread error | Too many clients in one load generator | FD limits, memory/threads, split processes |
| Confirm rate is 0 | `--confirm` omitted or connection/queue failed | CLI flags, client logs, broker confirms |
| Huge or negative latency between two hosts | Cross-process nanoTime or clock skew | `--use-millis` on both sides, NTP/chrony |
| Disk grows across A/B runs | Uncleaned backlog or retention/DLQ | Queue inventory, ready/unacked, disk |
| `PRECONDITION_FAILED` starting PerfTest | Queue already exists with different type/args | Existing queue, `--quorum-queue` and `--predeclared` |
| Consumer receives messages, business throughput 0 | Synthetic payload rejected/deduped by validator | App logs, DTO/schema, and event IDs |
| Rising `returned`/`dropped` | Wrong exchange/binding/routing | Mandatory returns, exchange metrics, topology |
| One node hot while cluster has spare CPU | Leader/member skew or connection concentration | Queue leaders, per-node CPU, LB routing |
| First run faster than subsequent runs | Cache state, compaction, warmed disk, or backlog | Repeat A/B, steady-state window, disk trends |

### 18.1. Runbook When Throughput Trails Target

1. Verify `--rate` is **per producer** and confirm actual running producer count.
2. Compare target offered vs. actual sent vs. confirmed; if **sent lags**, inspect the PerfTest process first.
3. If sent hits target while confirmed lags, inspect publisher outstanding window, returns/NACKs, blocked connections, and broker alarms.
4. If confirmed hits target while received/acked lags, inspect prefetch, consumer delay, DB pools, or routing/fan-out.
5. If backlog grows, distinguish transient peaks from **unstable** regimes; compute slope over time.
6. Inspect nodes/queue leaders/disk/network to locate the bottleneck before adding nodes.
7. Change **one variable** and re-run; never tweak multiple knobs at once.
8. Record results and check against SLOs, especially if throughput rose while p99 degraded.

### 18.2. Runbook When Reported Throughput Is High but Business Work Lags

1. Check whether PerfTest consumers used **auto-ack** or synthetic delays instead of calling a DB.
2. Verify whether real message schemas, JSON validation, tracing, and downstream calls were exercised.
3. Compare RabbitMQ broker acceptance against app business commit rate, DB query latency, and DLQ rates.
4. Confirm test fixtures use **unique logical event IDs** if consumers deduplicate.
5. If the bottleneck is the DB or idempotency locking, optimize app/DB before scaling broker capacity.

### 18.3. Never "Fix" Benchmarks by Stripping Data Safety

Disabling publisher confirms, switching quorum to classic, enabling auto-ack, or dropping persistent delivery usually raises raw numbers. Yet it **breaks the original durability/at-least-once contract**. Whenever reliability semantics change, **label it as a distinct scenario** with different risks—never advertise it as a behavior-preserving optimization.

## 19. Guided Lab Exercises

**Preparation:** Lab RabbitMQ 4.x, version-pinned PerfTest JAR, Java 17+ (or PerfTest-supported runtime), a `perf_lab` vhost, access to broker metrics and queue/cluster status. For quorum clusters, provision enough nodes, disks, and network **isolated from production**. Exercises can run sequentially without Grafana if CLI/logs suffice, though Prometheus preserves clean time series.

### Lab A — Comparing Baseline vs. Data-Safe Configurations

1. Record RabbitMQ version, JDK, PerfTest version, node count, and disk class.
2. Run a baseline on one classic queue, 1 KiB payload, 1 producer/2 consumers, rate-limited to 300/s for 60s.
3. Run a scenario with one 3-member quorum queue (if lab nodes permit), 4 KiB persistent payload, publisher confirms, and manual ack.
4. Collect throughput, p95/p99, confirms, queue backlog, and per-node CPU/disk.
5. Document **all changed factors**: queue type, message size, persistence, confirms. The comparison illustrates **two distinct workloads**, not the isolated cost of one flag.
6. Run additional A/B passes changing **one variable** at a time to isolate confirms and payload impacts.

**Pass criteria:** Explain the gap between "quick max-load check" and "production-like reliable measurement", without citing baseline numbers as real application capacity.

### Lab B — Multiple Queues and Leader Placement

1. Use `--queue-pattern` to create 24 quorum queues, 24 producers, and 48 consumers.
2. Verify every queue's actual type is quorum along with real membership/leaders; do not infer from cluster node count.
3. Hold total offered rate similar to the single-queue run; compare throughput and per-node CPU/disk.
4. If multiple queues perform better, inspect leader distribution, per-node bottlenecks, and queue contention shifts.
5. Re-run after balancing leader placement **before** measurement, documenting the topology change; never rebalance mid-steady-state window.

**Pass criteria:** Provide evidence of queue/leader lists and explain why single-queue benchmarks do not capture cluster-wide capacity.

### Lab C — Finding the Saturation Knee with Step-Load

1. Run at least four offered-rate steps, e.g., `500 → 1000 → 1500 → 2000 msg/s` on a fixed topology.
2. At each step, measure **post-warm-up**: achieved sent/confirmed, confirm p99, consumer ack rate, backlog slope, and resources.
3. Identify the first step where p99 breaches SLO, backlog climbs, or broker alarms fire.
4. Re-run the step immediately below that threshold several times long enough to confirm stability.
5. Calculate headroom for bursts and one-node failure; never pick the top rate solely because one short run did not fail.

**Pass criteria:** Report **sustainable throughput** alongside latency/backlog/resource bounds rather than one peak msg/s number.

### Lab D — Simulating Bursts and Measuring Backlog Drain

1. Run `--variable-rate` with 500/s baseline, 1500/s burst, and 500/s recovery over bounded windows.
2. Constrain consumers so the burst creates a planned backlog using `--consumer-latency 10000` or a simulated app handler.
3. Record peak ready/unacked, peak event latency, and time to return to baseline.
4. Compute estimated drain time via `backlog/(μ−λ)` and compare with observation.
5. Check whether retries, DLQs, redeliveries, or node pressure shifted the actual slope from theory.

**Pass criteria:** Report both **backlog magnitude** and **drain duration**, not average publish rate alone.

### Lab E — Synthetic Consumer vs. Real Spring Boot + Database

1. Run PerfTest consumer with `--consumer-latency` to map synthetic limits.
2. Start a real Spring Boot consumer backed by a staging database with matching queue type/prefetch/concurrency.
3. Run publisher-only PerfTest with **valid fixtures carrying unique event IDs**.
4. Compare broker confirmed rate, listener delivery/ack rate, and **business DB commits/s**; monitor Hikari pool, GC, and transaction latency.
5. Increase concurrency and observe where the DB becomes the bottleneck.
6. Inject transient/data errors to observe DLQ/retry traffic without conflating it with primary accepted events.

**Pass criteria:** Demonstrate a case where the broker retains headroom while app/DB fails to meet SLO.

### Lab F — Fault Injection on a Quorum Queue

1. Ensure a three-member quorum queue spans distinct failure domains if lab topology permits.
2. Publish persistent messages with confirms, recording confirmed counts/IDs.
3. Stop one **follower** in the lab; observe confirm p99/throughput and queue health.
4. Recover; once all members sync, stop the **leader** to measure election/reconnect.
5. Reconcile publisher `UNKNOWN` attempts, pre-incident confirmed messages, and redeliveries/retries.
6. Run an idempotent consumer with inbox/unique event IDs to verify zero double side effects.

**Pass criteria:** Measure client-visible recovery time, handle `UNKNOWN` outcomes accurately, and avoid destructive data tests.

### Lab G — Long-Running Soak Test

1. Run a steady workload around normal peak levels rather than unbounded max load.
2. Monitor PerfTest and app CPU/heap/GC, disk/queue storage, memory, file descriptors, and connections/channels.
3. Check windowed rates/latencies across hours for memory leaks or creeping p99.
4. Verify queue backlog remains stable and the generator does not bottleneck the run.
5. After stopping, record backlog drain time and disk/alarm state.

**Pass criteria:** Zero uncontrolled resource growth; performance and resources remain steady across the planned duration.

## 20. Capacity Report Handover Checklist

An operations-ready report must answer every item below:

| Item | Required Evidence |
| --- | --- |
| Test objective | Baseline, SLA, burst, backlog, failover, or max capacity? |
| Versions | RabbitMQ, Erlang/OTP, JDK, PerfTest, container image |
| Infrastructure | CPU, RAM, storage class/IOPS, NIC, AZs, node count |
| Security | TLS/AMQP endpoints, vhost, redacted test credentials |
| Queue topology | Classic/quorum, RF, queue count, exchanges/bindings, leaders |
| Message profile | Size p50/p95/p99, persistence, headers, schema/fixtures |
| Producer profile | Connections, producers, target/actual rates, confirms, timeouts |
| Consumer profile | Consumers, prefetch, ack mode, handler time, DB vs. synthetic |
| Test phases | Warm-up, steady, burst, failure, recovery, soak |
| PerfTest commands | Exact commands/options used, excluding secrets |
| Broker metrics | CPU/memory/disk/network, ready/unacked, alarms, quorum |
| Client metrics | Offered, sent, confirmed, returns, nacks, in-flight |
| Latency | p50/p95/p99 confirm, delivery, business if measured |
| Data incidents | UNKNOWNs, duplicates, DLQ, retries, queue retention |
| Repeated runs | Median/variance across runs with outlier explanations |
| Acceptance criteria | SLO, sustainable throughput, headroom, and degraded mode |
| Limitations | Unmodeled factors and differences from production |
| Recommendations | Sizing/bottlenecks, scaling plan, re-test triggers |

**Verifiable conclusion template:**

> In test topology `X` with 24 quorum queues, three nodes/three AZs, payload mix and publisher/consumer config `Y`, the team observed a sustainable offered rate `A` with confirmed rate `B`, p99 confirm latency `C`, and near-zero backlog slope over steady-state window `T`. On single-node loss, throughput dropped to `D` with RTO `E`. Because these values come from a lab environment with synthetic handlers, they **do not prove** DB/REST business throughput of the live system. Additional integration benchmarks are required before locking final capacity.

Fill `A`–`E` strictly with real measurements; **never** pass this template off as an executed benchmark result.

## 21. Self-Check Questions

1. Why does PerfTest with one queue, 12-byte messages, and no confirms fail to represent a Spring Boot service using quorum queues?
2. Does RabbitMQ PerfTest use AMQP 0-9-1 or the native RabbitMQ Stream protocol?
3. What total offered rate does `--producers 4 --rate 500` request assuming no other bottleneck?
4. Does `--consumers 4 --consumer-rate 300` limit 300 msg/s total or per consumer?
5. Is `--confirm 200` a max outstanding message limit or a 200 ms timeout?
6. Why is `-a`/`--auto-ack` not equivalent to a Spring AMQP listener acking after database commit?
7. How does `--multi-ack-every 100` affect ACK frames and redelivery risk?
8. Does `--quorum-queue` guarantee three members across three AZs if the cluster lacks enough nodes?
9. Why can adding 24 queues yield very different cluster CPU usage compared with one hot queue?
10. When an exchange fans out to three queues, how do `consumer deliveries/s` and `publisher messages/s` differ?
11. Is `--variable-rate` used to simulate bursts, and how do phases repeat?
12. Does `--variable-size` produce 70% 1 KiB, 25% 8 KiB, and 5% 64 KiB **simultaneously**?
13. When using random JSON, why can setting `--body-count` too high OOM the load generator?
14. Why is `--consumer-latency 10000` not equivalent to a handler executing a 10 ms database transaction?
15. When running consumer-only against an existing queue, why use `--predeclared`?
16. Why can running PerfTest processes on the same host as the broker skew capacity results?
17. Why do two PerfTest processes on separate hosts need `--use-millis`, and how does NTP affect it?
18. Which components own the PerfTest exporter vs. the RabbitMQ Prometheus exporter?
19. Why is hitting target `published/s` alongside growing backlog a sign of failing steady state?
20. If `published−confirmed` grows over a window, can you conclude the difference is lost messages?
21. When consumers slow down, which delivery groups do `messages_ready` and `messages_unacknowledged` reflect?
22. Apply Little's Law to 2,000/s throughput and 80 ms mean confirm latency.
23. Why do **p99 confirm latency** and **oldest backlog age** matter more than average throughput alone?
24. If the generator only sends 3,000/s despite requesting 8,000/s and broker CPU is low, what should you inspect first?
25. With initial backlog 150,000, incoming rate 2,000/s, and ack rate 2,500/s, what is the estimated drain time?
26. Why can't quorum queue disk capacity be sized by multiplying message count × body size?
27. What else must be measured during a single-node failure under heavy load besides healthy throughput?
28. When PerfTest consumers report full message receipt while business commits stay low, which layer should you benchmark next?
29. Comparing p99 between two runs is meaningful only when which environmental variables stay fixed?
30. Why can disabling confirms or switching quorum to classic to raise throughput mislead capacity decision-makers?

## References

- [RabbitMQ PerfTest — Official Documentation](https://perftest.rabbitmq.com/): installation, flags, confirms, acks, queues, variable rate/size, latency, many-clients, monitoring, and interpreting output.
- [RabbitMQ PerfTest — Source Code and Releases](https://github.com/rabbitmq/rabbitmq-perf-test): official repository, JAR releases, CLI, and versioning.
- [RabbitMQ PerfTest — HTML Tools](https://github.com/rabbitmq/rabbitmq-perf-test/tree/main/html): automating benchmark suites and plotting HTML charts.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): durability, majority replication, sizing/placement, disk I/O, and performance trade-offs.
- [RabbitMQ — Production Deployment Guidelines](https://www.rabbitmq.com/docs/production-checklist): recommendations for broker clusters and infrastructure.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): differences across confirms, returns, and consumer acks.
- [RabbitMQ — Networking Guide](https://www.rabbitmq.com/docs/networking): connections, file descriptors, and networking constraints.
- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms): RAM/disk limits and blocked connections.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): production monitoring, metrics, and node/queue observability.
- [RabbitMQ — Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus): exporter endpoints, per-object/detailed metrics, and dashboards.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): message safety, failures, recovery, and client retries.
- [Spring AMQP — Rabbit Listener Container](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): consumer concurrency, prefetch, acknowledgement, and processing.
- [Spring AMQP — Connections and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): connection/channel caching and publisher confirms.
- [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): histogram quantiles and aggregating p95/p99.
- [Kubernetes — Resource Management](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): how limits/requests affect load generators and broker pods.

**Takeaway:** **PerfTest only answers the exact problem you configure.** To measure RabbitMQ near real load, model **accurate queue counts, queue types/replication, publisher/consumer counts, size distributions, persistent messages, publisher confirms, acknowledgements, prefetch, consumer delays, bursts, backlogs, and failures**. Evaluate results via **offered vs. achieved vs. confirmed rates, p95/p99, backlog slope, and resource health**, repeat runs cleanly, and test the real application before finalizing production capacity.