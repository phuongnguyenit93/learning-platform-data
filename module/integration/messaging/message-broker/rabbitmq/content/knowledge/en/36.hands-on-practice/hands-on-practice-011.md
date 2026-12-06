# Load Testing, Observing Metrics, and Metric-Driven Configuration Tuning

## Practice Objectives

After completing this lab, you will be able to:

1. Design a RabbitMQ load test with a **hypothesis, baseline, independent variable, repetitions, stop criteria, and PASS/FAIL gates**.
2. Generate **bounded** load using RabbitMQ PerfTest; distinguish **publish attempts**, publisher confirms, deliveries, consumer ACKs, and **completed business events**.
3. Collect **queue ready/unacked counts, publish/deliver/ACK/redelivery rates, consumer counts, memory, disk, and connection/channel states**, combined with Java/Spring AMQP application metrics.
4. Use Prometheus/PromQL to distinguish **publisher bottlenecks, consumer bottlenecks, network backpressure, quorum replication/disk I/O limits, retry loops, and DB bottlenecks**.
5. Tune one parameter at a time: `prefetch`, `concurrency`, publisher confirm window, batch ACK, message size, queue count, queue type/membership, and rate limits.
6. Follow **baseline → hypothesis → change → re-measure → compare → keep or roll back**, never tuning by intuition.
7. Calculate sustainable throughput, in-flight budgets, backlog growth, drain time, P95/P99 latency, error budgets, and disk headroom.
8. Write a reproducible optimization report stating **what was measured, what was not measured, and data-safety trade-offs**.

This is an **Integrated Hands-On Practice** in module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`: building asynchronous systems using exchanges, queues, bindings, Java/Spring AMQP, publisher confirms, consumer ACKs, retry/DLX, quorum queues, load limits, security, and cluster operations.

> **Invariant throughout this lab:** Never chase high numbers by **disabling publisher confirms**, enabling AMQP `autoAck=true`, switching persistent messages to transient, or replacing quorum queues with classic queues while claiming equal reliability. Measure performance **under the exact data-protection guarantees** production needs.

## 1. Context: `OrderCreated` → Inventory Service

Assumed pipeline:

~~~mermaid
flowchart LR
    U["Order API"] --> O["Orders DB<br/>+ transactional outbox"]
    O --> P["Outbox publisher<br/>publisher confirms"]
    P --> X{"orders.events.x<br/>direct/topic"}
    X --> Q[("inventory.orders.q<br/>quorum queue")]
    Q --> C["Spring AMQP consumers<br/>prefetch + concurrency"]
    C --> D["Inventory DB<br/>idempotent COMMIT"]
    Q -->|"reject/limit"| L[("inventory.parking.q")]
    P -.-> M["Metrics / traces"]
    Q -.-> M
    C -.-> M
    D -.-> M
~~~

To test safely, split testing into layers:

| Test layer | Tooling | What it measures | What it does **NOT** prove |
| --- | --- | --- | --- |
| **Transport baseline** | RabbitMQ PerfTest with a **dedicated lab queue**, persistent messages, publisher confirms, manual consumer ACK | Broker + client AMQP throughput, queue behavior, broker disk/memory, delivery/ACK rates, synthetic latency | DB transactions, real JSON/schemas, business side effects |
| **Application E2E** | Java/Spring AMQP listener + synthetic producer, DB idempotency, Micrometer | Queue → parse → business transaction → ACK, duplicate control, business latency | Performance of every business path if synthetic load differs from production |
| **Reliability / failure** | Fault injection in staging, quorum failover, bad payloads, DB stalls | Recovery, backpressure, redelivery, and loss/duplicate risk | Does not replace full disaster recovery drills |

**Never run PerfTest consumers against production queues**: PerfTest consumers dequeue messages and ACK them without executing Inventory business logic, causing **business work loss**. Always use dedicated vhosts/queues or isolated staging environments.

### 1.1. Lab SLO Targets (Illustrative)

| Target | Suggested lab threshold | Why |
| --- | --- | --- |
| Offered load | 200 messages/s steady, 600/s brief burst | Establishes a bounded baseline |
| Payload | 1 KiB and 32 KiB | Demonstrates payload size impact |
| Queue | One durable 3-member quorum queue in a **real staging cluster** | Measures replicated work queue |
| Publisher confirms | Mandatory enabled; max outstanding declared | Avoids apples-to-oranges comparison with fire-and-forget |
| Consumer | Manual ACK after successful processing | Preserves unacked and redelivery semantics |
| Sustained throughput | `ack/s ≥ offered/s` at steady state when zero backlog growth is required | Stable steady load |
| E2E business latency | P95 ≤ 300 ms, P99 ≤ 800 ms (synthetic test DB) | Inspects tail latency, not just averages |
| Redeliveries | Near 0 in healthy steady state; clear cause during failover | Spots loops |
| Disk/memory alarms | None triggered | Prevents "winning throughput" by exhausting disk |
| Backlog recovery | Backed by drain formula and finishes before deadline | Proves post-outage catch-up capacity |

**These are experimental targets only.** In production, derive them from business SLOs, peak ingestion, real message sizes, DB P95/P99, and traffic models. Never assume 200 messages/s is safe for any arbitrary laptop or cluster; on constrained hardware, start at 10–50/s and scale upward based on observations.

## 2. Setting Up a Reproducible Environment

### 2.1. Deployment Topology

**Two environments** are recommended:

1. **Single-node lab** for learning PerfTest flags, configuring Prometheus, and reading queue metrics. A quorum queue on one node **does not have 3-replica HA**; **never** extrapolate throughput or durability from it to a 3-node production quorum.
2. **Real 3-node clustered RabbitMQ staging**, each node with dedicated disk and a 3-member quorum queue topology; used to measure replicated throughput, member placement, disk/IO, failover, and capacity.

~~~text
Load generator (separate machine if possible)
   ├── AMQP/AMQPS: 5672/5671  --> RabbitMQ A/B/C
   └── Stats JSON/logs        --> Measurement worksheet

Prometheus / Grafana
   ├── scrapes rabbitmq_prometheus:15692 per broker node
   ├── scrapes Spring Actuator app metrics
   └── dashboards: rates / backlog / disk / CPU / DB / business SLO
~~~

Separate the load generator from RabbitMQ nodes when measuring **broker capacity**, because a co-located generator competes for CPU/network and creates artificial bottlenecks. When running on a shared laptop, label results clearly as **developer lab**, never production throughput.

### 2.2. Starting Single-Node RabbitMQ via Docker (Optional Lab)

Example Docker Compose **for development machines only—do not copy verbatim to production**:

~~~yaml
# compose.yml — reference content for learners to create in a local lab.
services:
  rabbitmq-lab:
    image: rabbitmq:4.3-management
    hostname: rabbitmq-lab
    ports:
      - "127.0.0.1:5672:5672"
      - "127.0.0.1:15672:15672"
      - "127.0.0.1:15692:15692"
    environment:
      RABBITMQ_DEFAULT_USER: bench
      RABBITMQ_DEFAULT_PASS: bench-lab-only
      RABBITMQ_DEFAULT_VHOST: /benchmark
    volumes:
      - rabbitmq-bench-data:/var/lib/rabbitmq
    healthcheck:
      test: ["CMD", "rabbitmq-diagnostics", "-q", "ping"]
      interval: 15s
      timeout: 10s
      retries: 10

volumes:
  rabbitmq-bench-data:
~~~

~~~bash
# Run on a LAB host with Docker Compose; never reuse sample credentials outside localhost.
docker compose up -d
docker compose exec rabbitmq-lab rabbitmq-plugins enable rabbitmq_prometheus
docker compose exec rabbitmq-lab rabbitmq-diagnostics -q ping
docker compose exec rabbitmq-lab rabbitmqctl list_queues -p /benchmark \
  name type messages_ready messages_unacknowledged consumers

# Verify Prometheus exporter:
curl -fsS http://127.0.0.1:15692/metrics
~~~

**Safety limits:** image tag `4.3` is an explicit pin example, not necessarily the latest release. Check your organization's registry and security policy before pulling. Bind ports to `127.0.0.1`, use **lab-only** passwords, and never place production credentials in Compose. Volumes retain message data; never delete volumes while needed evidence remains.

### 2.3. Preflight on a Three-Node Staging Cluster

~~~bash
# Run on an authorized broker; read-only commands.
rabbitmq-diagnostics cluster_status
rabbitmq-diagnostics check_local_alarms
rabbitmqctl list_vhosts
rabbitmqctl list_queues -p /benchmark \
  name type durable messages_ready messages_unacknowledged consumers
rabbitmqctl list_connections name user vhost state channels
~~~

If the target quorum queue already exists:

~~~bash
rabbitmq-queues quorum_status -p /benchmark bench.orders.qq
~~~

**Run replicated queue tests only when:**

- The cluster has enough nodes, majority is healthy, and member placement is verified via `quorum_status`.
- Vhost `/benchmark` shares no business traffic and has no unexpected consumers.
- Disk headroom exists with zero memory or disk alarms.
- The benchmark account has properly scoped `configure/write/read` permissions inside the **lab vhost**, or topology is pre-provisioned and runtime credentials hold `write/read` only.
- The load generator is not CPU/network starved; clocks are synced when checking cross-host timestamps.
- Queue count, producer/consumer counts, and message sizes are bounded.

**Never alter queue types in-place**: if `bench.orders.qq` was created as classic, passing `--quorum-queue` will not convert it; it will trigger `PRECONDITION_FAILED`. Pick a new queue name or delete only **lab-owned queues verified empty** under change control.

## 3. Experimental Discipline: Measure to Decide, Never Guess

### 3.1. Separating Throughput Categories

| Metric | Symbol | Meaning |
| --- | --- | --- |
| Producer attempted rate | `λ_attempt` | How many messages/s the client **attempts** to publish |
| Broker-confirmed rate | `λ_confirm` | How many messages/s receive broker confirm ACK |
| Queue ingress rate | `λ_queue` | How many messages actually enter the target queue |
| Delivery rate | `μ_deliver` | Deliveries/s from queue to consumers, **including redeliveries** |
| ACK rate | `μ_ack` | How many deliveries/s are ACKed at the broker |
| Business goodput | `μ_business` | How many **unique eventIds** achieve durable business commit/s |
| Redelivery rate | `ρ_redeliver` | How many deliveries/s are redeliveries |

Example: 1,000 messages/s published; 100 failing messages requeued five times:

~~~text
Unique events accepted         = 1,000
Possible total deliveries      = 1,500
Redelivery events              =   500
Business completed unique IDs  =   900  (100 still retrying/parked)
~~~

Never report throughput as 1,500/s when that number is **delivery rate inflated by retries**.

### 3.2. Backlog and Recovery Formulas

Over a short window on a single queue with no DLX/TTL/drop:

\[
\Delta B \approx (\lambda_{\mathrm{queue}}-\mu_{\mathrm{ack}})\Delta t
\]

When measuring **business backlog**, track `eventId`/terminal outcomes, because messages moved to a DLQ disappear from the main queue without completing business processing.

Backlog drain duration upon recovery:

\[
T_{\mathrm{drain}}\approx
\frac{B_0}{\mu_{\mathrm{business}}-\lambda_{\mathrm{new}}}
\quad\text{when}\quad
\mu_{\mathrm{business}}>\lambda_{\mathrm{new}}
\]

Example with 60,000 queued unique events, sustainable completion rate 800/s, and new ingress 500/s:

~~~text
Net drain = 800 - 500 = 300 unique events/s
Estimated drain time = 60,000 / 300 = 200 s (3 minutes 20 seconds)
~~~

If `μ_business ≤ λ_new`, **the backlog can never drain sustainably** under the current setup; either add consumer/DB capacity or throttle ingress in a controlled manner.

### 3.3. In-Flight Count and Prefetch Budget

With `N` consumers and per-consumer prefetch `P`, maximum unacked messages are roughly:

\[
U_{\max}\approx N\times P
\]

For example, 4 consumers × prefetch 250 → up to **1,000 unacked**. At 32 KiB average payload, raw in-flight bodies alone weigh roughly 31.25 MiB, **before** counting Java heap overhead, headers, converter allocations, DB tasks, and broker memory.

**RabbitMQ `basic.qos` defaults to per-consumer prefetch** (not a shared-channel limit). `prefetch=0` means **unlimited**, risking heap exhaustion when downstream slows down. Channel-wide global QoS is deprecated/disabled by default in RabbitMQ 4.3; never use `basicQos(P, true)` as an "optimization".

### 3.4. Formulating Testable Hypotheses

Never write "higher prefetch will definitely be faster". A useful hypothesis is:

> Under a 1 KiB workload with publisher confirms on and DB CPU headroom available, raising consumer prefetch from 20 → 100 will raise `μ_business` by at least 10% while increasing P99 business latency by no more than 15% and keeping memory within thresholds.

Rules for valid comparisons:

- Change **only one independent variable** between A/B runs.
- Hold constant: queue type, node count, publisher confirms, ACK mode, payload, ingress rate, DB dataset, and topology.
- Run a warm-up period, measure steady state over a fixed window, and repeat ≥3 times if possible.
- Avoid mixing runs affected by JVM JIT/GC spikes, compaction, cold disk caches, node recovery, or competing background network traffic.
- Compare medians and variance across runs rather than cherry-picking the "best run".
- Any change that **compromises data safety/reliability** is graded FAIL even if throughput rises.

## 4. PerfTest: Generating Bounded RabbitMQ Load

RabbitMQ provides the standalone **PerfTest** tool: [RabbitMQ PerfTest documentation](https://perftest.rabbitmq.com/). Download the JAR per project docs and inspect its version and `--help`:

~~~bash
java -version
java -jar perf-test.jar --help
~~~

Never run unbounded load generators against a shared cluster. For the examples below:

~~~bash
# This URI is STRICTLY for the lab vhost. In CI/prod, load from a secret manager.
export BENCH_URI='amqp://bench:bench-lab-only@127.0.0.1:5672/%2Fbenchmark'
~~~

In secured staging/production environments, prefer `amqps://`, CA trust/hostname verification, and **never print URIs containing secrets into CI logs**. `/benchmark` in an AMQP URI requires percent-encoding (`%2Fbenchmark`). Adjust both client and broker if using another user or vhost.

### 4.1. Baseline with One Producer, Two Consumers

~~~bash
java -jar perf-test.jar \
  --uri "$BENCH_URI" \
  --quorum-queue --queue bench.orders.qq \
  --producers 1 --consumers 2 \
  --flag persistent \
  --size 1024 \
  --qos 50 \
  --confirm 100 \
  --rate 200 \
  -z 120 \
  --id "baseline-qq-p50-c2"
~~~

**Flag reference** (verify against `--help` of your exact PerfTest JAR):

| Flag | Meaning |
| --- | --- |
| `--quorum-queue` | Creates a new durable, non-auto-delete quorum queue; requires an explicit queue name |
| `--queue bench.orders.qq` | Lab queue name, avoiding server-generated names on quorum queues |
| `--producers 1` | Single producer, limiting contention sources |
| `--consumers 2` | Two benchmark consumers |
| `--flag persistent` | Persistent message publishing; never substitute transient publishes |
| `--size 1024` | Synthetic 1,024-byte payload |
| `--qos 50` | Prefetch 50 per consumer |
| `--confirm 100` | Publisher confirms enabled, up to ~100 outstanding publishes |
| `--rate 200` | Caps publisher rate around 200 messages/s per producer |
| `-z 120` | Stops the run after 120 seconds |
| `--id` | Labels output/logs for this specific run |

**PerfTest version note:** some releases use short flags `-x`, `-y`, `-q`, `-c`, `-z`, or `-f`. Always verify `--help` before running. `--rate` limits each producer per PerfTest semantics; to keep total offered load straightforward across A/B comparisons, the lab fixes **one producer**. `--consumer-rate`, if used, applies **per consumer**, not across the whole group.

Never add `--auto-ack`/`-a` to the baseline. That switches to protocol auto-acknowledgement and invalidates reliability comparisons. The PerfTest baseline only simulates tool-level consumer ACKs and **executes no database business transactions**.

### 4.2. Do Not Confuse Single-Node Quorum with Three-Node Quorum

With single-node Compose, you can create a quorum queue to learn the commands; on three-node staging, check:

~~~bash
rabbitmq-queues quorum_status -p /benchmark bench.orders.qq
~~~

You need three **actual members** to claim results apply to a three-replica quorum queue. Quorum throughput depends on node placement, replica count, disk IOPS, leader locality, network RTT, and RabbitMQ release. Never mix single-node and three-node results in the same A/B table as though only prefetch changed.

### 4.3. Strict Isolation: Keep Lab Traffic Away from Business Queues

PerfTest can create queues, route test traffic, and consume messages. **Never point `--queue` at a production queue**, not even "just to measure ACK rate". If the target queue already exists with mismatched type/arguments, the broker may throw `PRECONDITION_FAILED` and close the channel; inspect queue metadata instead of deleting queues containing live messages.

## 5. Enabling and Collecting Metrics from the Right Sources

### 5.1. RabbitMQ Prometheus Endpoints

The `rabbitmq_prometheus` plugin normally listens on port `15692`, offering distinct endpoints:

| Endpoint | Characteristics | When to use |
| --- | --- | --- |
| `/metrics` | Aggregated/basic endpoint, fewer per-queue labels | Cluster overview and lightweight alerting |
| `/metrics/detailed` | Filters by `family`, `vhost`, and `queue` regex; `rabbitmq_detailed_*` prefix | Measuring specific queues/experiments |
| `/metrics/per-object` | High-cardinality per-object metrics, costly at scale | Only when genuinely required and overhead-tested |

Examples:

~~~bash
# Narrow metrics for the lab vhost, requesting only needed families:
curl -G --fail --silent --show-error \
  "http://127.0.0.1:15692/metrics/detailed" \
  --data-urlencode "family=queue_coarse_metrics" \
  --data-urlencode "family=queue_delivery_metrics" \
  --data-urlencode "family=queue_consumer_count" \
  --data-urlencode "vhost=/benchmark" \
  --data-urlencode "queue=^bench\.orders\.qq$"

# Node resource metrics (no queue regex needed):
curl -G --fail --silent --show-error \
  "http://127.0.0.1:15692/metrics/detailed" \
  --data-urlencode "family=node_coarse_metrics" \
  --data-urlencode "family=node_metrics" \
  --data-urlencode "family=node_persister_metrics"
~~~

**Note:** repeating the `family` parameter is intentional to select multiple metric families; the `queue` query param is a **regular expression**, not a substring match. `/metrics/detailed` returns only the families requested: if you omit `queue_delivery_metrics`, Prometheus ACK/redelivery queries will return empty even while the broker runs normally.

The metric names below follow RabbitMQ's current Prometheus detailed endpoint documentation. **Before applying dashboards to another broker version**, confirm exact names and labels directly from the endpoint; never hardcode a nonexistent metric and interpret missing series as `0`.

### 5.2. Prometheus Scrape Config (Illustrative)

~~~yaml
# prometheus.yml — local example; integrate into your existing Prometheus setup.
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: rabbitmq-benchmark-queue
    metrics_path: /metrics/detailed
    params:
      family:
        - queue_coarse_metrics
        - queue_delivery_metrics
        - queue_consumer_count
      vhost:
        - /benchmark
      queue:
        - "^bench\\.orders\\.qq$"
    static_configs:
      - targets: ["127.0.0.1:15692"]
        labels:
          environment: lab
          cluster: rabbitmq-local

  - job_name: rabbitmq-benchmark-node
    metrics_path: /metrics/detailed
    params:
      family:
        - node_coarse_metrics
        - node_metrics
        - node_persister_metrics
    static_configs:
      - targets: ["127.0.0.1:15692"]
        labels:
          environment: lab
          cluster: rabbitmq-local
~~~

When Prometheus runs inside a container, `127.0.0.1` points to the **Prometheus container itself**, not the RabbitMQ container; use the Docker network's service DNS name instead. In three-node staging, scrape each node's exporter individually with distinct `cluster`/`instance` labels. Never blindly `sum()` three scrapes of a **cluster-wide metric**—verify whether each metric is node-local or cluster-wide before aggregating.

Never expose port `15692` to the public Internet; restrict network access and apply TLS/auth per environment rules. Scraping every 1 second on very large clusters adds noticeable overhead; 15–30 seconds is a sensible starting baseline before increasing resolution.

### 5.3. Required Metrics

| RabbitMQ metric | Type | How to interpret |
| --- | --- | --- |
| `rabbitmq_detailed_queue_messages_ready` | Gauge | Messages waiting to be delivered to consumers |
| `rabbitmq_detailed_queue_messages_unacked` | Gauge | Delivered messages awaiting consumer ACK |
| `rabbitmq_detailed_queue_messages` | Gauge | Ready + unacked |
| `rabbitmq_detailed_queue_consumers` | Gauge | Active consumer registrations |
| `rabbitmq_detailed_queue_messages_delivered_ack_total` | Counter | Manual-ACK deliveries dispatched |
| `rabbitmq_detailed_queue_messages_acked_total` | Counter | ACKed messages; graph with `rate()` |
| `rabbitmq_detailed_queue_messages_redelivered_total` | Counter | Redeliveries issued by broker |
| `rabbitmq_detailed_process_resident_memory_bytes` | Gauge | Erlang VM resident memory |
| `rabbitmq_detailed_disk_space_available_bytes` | Gauge | Free disk per broker node |
| `rabbitmq_detailed_disk_space_available_limit_bytes` | Gauge | Disk free alarm threshold |
| `rabbitmq_detailed_io_write_ops_total` | Counter | Node disk write operations |

Node metrics on `/metrics/detailed` require different families from queue metrics. Many exporter setups also expose aggregated counterparts on `/metrics`; **never mix both naming formats interchangeably without checking**. If scrapes fail or metrics are absent, record **UNKNOWN**, never `0`.

### 5.4. Sample PromQL for a Queue Dashboard

Ready backlog:

~~~promql
rabbitmq_detailed_queue_messages_ready{
  job="rabbitmq-benchmark-queue",
  vhost="/benchmark",
  queue="bench.orders.qq"
}
~~~

Unacked:

~~~promql
rabbitmq_detailed_queue_messages_unacked{
  job="rabbitmq-benchmark-queue",
  vhost="/benchmark",
  queue="bench.orders.qq"
}
~~~

1-minute ACK rate:

~~~promql
sum(
  rate(rabbitmq_detailed_queue_messages_acked_total{
    job="rabbitmq-benchmark-queue",
    vhost="/benchmark",
    queue="bench.orders.qq"
  }[1m])
)
~~~

1-minute redelivery rate:

~~~promql
sum(
  rate(rabbitmq_detailed_queue_messages_redelivered_total{
    job="rabbitmq-benchmark-queue",
    vhost="/benchmark",
    queue="bench.orders.qq"
  }[1m])
)
~~~

Consumer count:

~~~promql
rabbitmq_detailed_queue_consumers{
  job="rabbitmq-benchmark-queue",
  vhost="/benchmark",
  queue="bench.orders.qq"
}
~~~

In-flight ratio for `2 consumers × prefetch 50`:

~~~promql
rabbitmq_detailed_queue_messages_unacked{
  job="rabbitmq-benchmark-queue",
  vhost="/benchmark",
  queue="bench.orders.qq"
} / 100
~~~

**Interpretation:** this ratio formula is valid only while there are genuinely two consumers each with prefetch 50 and no other consumers attached. When tuning consumer count or prefetch, update the denominator to match the run or compute it dynamically from per-consumer metrics. Sustained `unacked ≈ N × P` indicates consumers have saturated their prefetch credit; do not jump to blaming the broker.

### 5.5. Node Headroom and Disk Alarms

~~~promql
rabbitmq_detailed_disk_space_available_bytes{
  job="rabbitmq-benchmark-node"
}
~~~

~~~promql
rabbitmq_detailed_disk_space_available_limit_bytes{
  job="rabbitmq-benchmark-node"
}
~~~

Alert condition: free disk **approaching the alarm threshold**; evaluate `available_bytes - limit_bytes` **per node**, never summed across three nodes, because one node can run out of disk before the others.

~~~promql
rabbitmq_detailed_disk_space_available_bytes{
  job="rabbitmq-benchmark-node"
}
-
rabbitmq_detailed_disk_space_available_limit_bytes{
  job="rabbitmq-benchmark-node"
}
~~~

Node write IOPS:

~~~promql
rate(rabbitmq_detailed_io_write_ops_total{
  job="rabbitmq-benchmark-node"
}[1m])
~~~

If write IOPS climbs alongside rising publisher confirm P99 latency, that is a **strong clue** of a disk bottleneck, not sole proof. Cross-check OS/iostat/volume metrics, Raft leader/member placement, network, CPU, and GC. A 3-node quorum cluster can be constrained by the slowest node in the write path.

### 5.6. P95/P99: Broker Metrics Alone Are Not Enough

RabbitMQ queue counters **do not measure application business E2E latency**. Use one of two approaches:

1. PerfTest output / Prometheus exporter for **synthetic message latency** and publisher confirm latency. These measure tool overhead only, excluding business DB transactions.
2. Application Micrometer timers/histograms measuring **source event timestamp → DB commit** when clocks are synchronized and paired with a durable completion ledger.

**Never mistake `rate(delivered_total)` for latency**, and never call RabbitMQ publish-confirm P99 your business completion P99. Separate latency stages:

~~~text
Publisher confirm latency = basic.publish → broker confirm
Queue waiting time        = enqueue → consumer delivery
Handler time              = delivery → DB commit
Business E2E              = source event commit → downstream DB commit
~~~

When PerfTest producers and consumers run on different machines, PerfTest's default `System.nanoTime()` is **incomparable across processes/hosts**. Enable `--use-millis` and synchronize clocks with NTP/chrony for cross-host latency (with millisecond resolution).

## 6. Load Scenario A: Baseline, Steady, Burst, Soak

### A0 — Warm-Up Before Taking Numbers

To avoid JVM JIT, cold disk caches, and connection setup noise:

~~~bash
# Short 30-second warm-up; exclude numbers from A/B comparisons.
java -jar perf-test.jar --uri "$BENCH_URI" \
  --quorum-queue --queue bench.orders.qq \
  -x 1 -y 2 -f persistent -q 50 -c 100 \
  -s 1024 --rate 100 -z 30 --id "warmup-p50"
~~~

After warm-up, confirm the queue has **no lingering backlog**, PerfTest consumers disconnected cleanly, and node disk/memory stabilized. Never start the next run with leftover messages from an earlier run (it skews throughput and latency).

### A1 — Steady Baseline 200/s

~~~bash
java -jar perf-test.jar --uri "$BENCH_URI" \
  --quorum-queue --queue bench.orders.qq \
  -x 1 -y 2 -f persistent -q 50 -c 100 \
  -s 1024 --rate 200 -z 120 \
  --id "steady-200-p50-c2"
~~~

Over two minutes, record every 15 seconds:

- Sent, publisher confirmed ACK/NACK, returned messages (if tracked client-side).
- Received/ACK/s, ready/unacked, consumers, redeliveries.
- Disk free, node RSS, IO write ops/s, AMQP connections/channels.
- Client CPU/GC, PerfTest consumer P95/P99 latency, and confirm latency.

If alarms fire, network timeouts occur, or data discrepancies appear, **stop the run**, record FAIL with the reason, and never promote the final numbers as a valid baseline.

### A2 — Short 600/s Burst

~~~bash
# Bounded 30-second burst; increase only if A1 remained healthy.
java -jar perf-test.jar --uri "$BENCH_URI" \
  --quorum-queue --queue bench.orders.qq \
  -x 1 -y 2 -f persistent -q 50 -c 100 \
  -s 1024 --rate 600 -z 30 \
  --id "burst-600-p50-c2"
~~~

**Questions:** Can the broker/consumers sustain `ACK rate ≈ 600/s`? If not, how quickly does `ready` grow, how do disk/CPU react, and how long does draining take after the burst?

To simulate **steady → burst → recovery**, PerfTest supports `--variable-rate`:

~~~bash
# PerfTest docs: --variable-rate RATE:DURATION.
# Run long enough to observe multiple phases cleanly.
java -jar perf-test.jar --uri "$BENCH_URI" \
  --quorum-queue --queue bench.orders.qq \
  -x 1 -y 2 -f persistent -q 50 -c 100 -s 1024 \
  --variable-rate 200:60 \
  --variable-rate 600:30 \
  --variable-rate 200:60 \
  -z 150 --id "step-burst-200-600"
~~~

**Why not look only at the 150-second average?** A 30-second spike can push P99 latency past your SLO while the run-wide average hides the tail. Annotate burst start/end markers in Grafana.

### A3 — 10–30 Minute Soak (Only on Staging with Sufficient Capacity)

~~~bash
# 10 minutes at a verified safe rate; extend only after reviewing disk usage.
java -jar perf-test.jar --uri "$BENCH_URI" \
  --quorum-queue --queue bench.orders.qq \
  -x 1 -y 2 -f persistent -q 50 -c 100 -s 1024 \
  --rate 200 -z 600 --id "soak-200-10min"
~~~

Soak runs expose:

- Tiny +1–2/s backlog drift that compounds over hours.
- Gradual GC/JVM heap growth slowing consumers under memory pressure.
- Disk I/O compaction or falling free disk missed by short bursts.
- Rising publisher confirm tail latency over time.
- Connection/channel leaks or abnormal retry/reconnect growth.

Never lengthen soak duration "just to be thorough" on a shared broker when disk metrics show tight headroom. **Stop criteria** matter more than fixed run duration.

### A4 — Record Measurements in a Worksheet

| Run ID | Offered /s | Broker-confirmed /s | ACK /s | P95 synthetic (ms) | P99 synthetic (ms) | Ready max | Unacked max | Redeliver /s | Disk min | Verdict |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- |
| warmup-p50 | 100 | (measure) | (measure) | (measure) | (measure) | (measure) | (measure) | (measure) | (measure) | **Exclude from baseline** |
| steady-200-p50-c2 | 200 | (measure) | (measure) | (measure) | (measure) | (measure) | (measure) | (measure) | (measure) | PASS/FAIL |
| burst-600-p50-c2 | 600 | (measure) | (measure) | (measure) | (measure) | (measure) | (measure) | (measure) | (measure) | PASS/FAIL |
| soak-200-10min | 200 | (measure) | (measure) | (measure) | (measure) | (measure) | (measure) | (measure) | (measure) | PASS/FAIL |

**Never fill in "nice predicted numbers" in measurement columns.** If PerfTest omits a metric, write `N/A` and pull it from broker/app metrics instead; never assume `0`.

## 7. Load Scenario B: Change One Parameter, Re-Measure

Once A1 is stable and free of anomalies, test **one-factor-at-a-time**:

### B1 — Tuning Consumer Prefetch

Keep `x=1`, `y=2`, 1 KiB payload, confirm window 100, offered rate 200/s, duration 120s. Change **only `-q`**:

~~~bash
java -jar perf-test.jar --uri "$BENCH_URI" \
  --quorum-queue --queue bench.orders.qq \
  -x 1 -y 2 -f persistent -c 100 -s 1024 \
  --rate 200 -z 120 -q 10 --id "prefetch-10"

java -jar perf-test.jar --uri "$BENCH_URI" \
  --quorum-queue --queue bench.orders.qq \
  -x 1 -y 2 -f persistent -c 100 -s 1024 \
  --rate 200 -z 120 -q 50 --id "prefetch-50"

java -jar perf-test.jar --uri "$BENCH_URI" \
  --quorum-queue --queue bench.orders.qq \
  -x 1 -y 2 -f persistent -c 100 -s 1024 \
  --rate 200 -z 120 -q 200 --id "prefetch-200"
~~~

**Hypothesis:** raising `prefetch` from 10 to 50 keeps consumers from starving on RTT/ACK credit; raising to 200 may yield zero extra throughput while enlarging unacked count, heap usage, and crash recovery blast radius.

Do not pick a winner solely by ACK rate if offered load is 200/s and all three hit 200/s; favor the setting with **low P99, sensible unacked counts, clean recovery, and stable memory**.

### B2 — Tuning Concurrency

Keep `prefetch=50`, confirm 100, 1 KiB payload, offered 200/s. Change **only consumer count**:

~~~bash
java -jar perf-test.jar --uri "$BENCH_URI" \
  --quorum-queue --queue bench.orders.qq \
  -x 1 -y 1 -q 50 -c 100 -f persistent -s 1024 \
  --rate 200 -z 120 --id "consumers-1"

java -jar perf-test.jar --uri "$BENCH_URI" \
  --quorum-queue --queue bench.orders.qq \
  -x 1 -y 2 -q 50 -c 100 -f persistent -s 1024 \
  --rate 200 -z 120 --id "consumers-2"

java -jar perf-test.jar --uri "$BENCH_URI" \
  --quorum-queue --queue bench.orders.qq \
  -x 1 -y 4 -q 50 -c 100 -f persistent -s 1024 \
  --rate 200 -z 120 --id "consumers-4"
~~~

With `y=4`, max in-flight reaches `4 × 50 = 200`, double B1. When the queue is no longer the bottleneck, adding consumers can inflate CPU/DB connection contention with zero throughput gain. If **Single Active Consumer** is enabled, extra standby registrations provide **no** parallel processing.

### B3 — Tuning Publisher Confirm Window

Keep 2 consumers, prefetch 50, 1 KiB payload, offered rate 200/s; change **only `-c`**:

~~~bash
java -jar perf-test.jar --uri "$BENCH_URI" \
  --quorum-queue --queue bench.orders.qq \
  -x 1 -y 2 -q 50 -c 10 -f persistent -s 1024 \
  --rate 200 -z 120 --id "confirm-10"

java -jar perf-test.jar --uri "$BENCH_URI" \
  --quorum-queue --queue bench.orders.qq \
  -x 1 -y 2 -q 50 -c 100 -f persistent -s 1024 \
  --rate 200 -z 120 --id "confirm-100"

java -jar perf-test.jar --uri "$BENCH_URI" \
  --quorum-queue --queue bench.orders.qq \
  -x 1 -y 2 -q 50 -c 500 -f persistent -s 1024 \
  --rate 200 -z 120 --id "confirm-500"
~~~

With a small confirm window and high RTT, the producer can become window-bound on outstanding confirms. Enlarging the window allows deeper **pipelining**, yet if a connection drops, more in-flight publishes become `UNKNOWN`, increasing pressure on outbox recovery and idempotency. Never benchmark by **disabling confirms**.

### B4 — Impact of Message Size

Keep concurrency/prefetch/confirm constant at offered 200/s; change **only `--size`**:

~~~bash
java -jar perf-test.jar --uri "$BENCH_URI" \
  --quorum-queue --queue bench.orders.qq \
  -x 1 -y 2 -q 50 -c 100 -f persistent \
  -s 1024 --rate 200 -z 120 --id "payload-1k"

java -jar perf-test.jar --uri "$BENCH_URI" \
  --quorum-queue --queue bench.orders.qq \
  -x 1 -y 2 -q 50 -c 100 -f persistent \
  -s 32768 --rate 200 -z 120 --id "payload-32k"
~~~

1 KiB × 200/s ≈ 0.20 MiB/s **body only**; 32 KiB × 200/s ≈ 6.25 MiB/s body only, before replication, network framing, headers, and WAL overhead. On a 3-member quorum queue, replicated write traffic and disk footprint grow substantially above an unreplicated classic queue; measure every node.

If 32 KiB payloads saturate broker/disk, evaluate **keeping messages small and storing large blobs in object storage** (passing a reference/ID instead), provided business semantics, security, and consistency permit; never do so blindly when events require immutable point-in-time snapshots or object TTLs are shorter than retry windows.

### B5 — Keeping A/B Comparisons Fair

| Factor | Keep identical during B1 | Consequence if changed |
| --- | --- | --- |
| RabbitMQ version | Same release/config/policies | Cross-version optimizations distort comparison |
| Queue type + members | Same 3-member quorum | Single-node classic and 3-replica QQ are incomparable |
| Producer confirms | Always on, same window | Benchmarks wrong reliability guarantee |
| Consumer ACK | Manual ACK | Auto-ACK inflates numbers at the cost of data safety |
| Payload | Same size/distribution | Alters disk/CPU/network bandwidth |
| Offered rate | Same total rate | ACK/s simply equals offered rate until saturation |
| App/DB dataset | Same synthetic baseline state | Unique keys/caches skew latency |
| Measurement window | Same warm-up/steady window | Measuring while backlog or GC settles skews numbers |
| Cluster health | Zero unplanned alarms or leader changes | Impossible to isolate which factor caused delta |

**Changing multiple knobs simultaneously makes it impossible to tell which change helped.** After one-factor tests, you may run a **small matrix** (prefetch × concurrency) to inspect interactions, recording every combination and repetition.

## 8. Spring AMQP App: Measuring Business E2E Instead of Broker Only

PerfTest isolates the **pure AMQP path** (broker + network). Next, add a **synthetic Inventory** app to test whether raising prefetch/concurrency truly boosts **DB commit throughput** or merely piles up unacked messages.

### 8.1. Lab Contract and Dependencies

Create a Spring Boot application using Java 17+, RabbitMQ AMQP **0-9-1** (`RabbitTemplate`/`@RabbitListener`), Spring JDBC, PostgreSQL, Spring Actuator, and the Micrometer Prometheus registry.

**Important starter choice:** In Spring Boot **4.1+**, AMQP 0-9-1 uses `spring-boot-starter-rabbitmq`; `spring-boot-starter-amqp` in Spring Boot 4.1+ targets generic AMQP **1.0** and does not match the AMQP 0-9-1 `RabbitTemplate`/`@RabbitListener` APIs shown here. Spring Boot 3.x/4.0 use different starter naming—verify against the [Spring Boot AMQP reference](https://docs.spring.io/spring-boot/reference/messaging/amqp.html) for your pinned version.

Example Maven dependencies for a Boot 4.1+ project managed by its BOM/parent:

~~~xml
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-rabbitmq</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-jdbc</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
  </dependency>
  <dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
  </dependency>
  <dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <scope>runtime</scope>
  </dependency>
</dependencies>
~~~

Do not override Spring AMQP versions manually against the Spring Boot BOM. On Boot 3.x, use that branch's starter; **never** paste an incompatible starter/namespace and blame broker errors.

### 8.2. Dedicated Lab Topology

~~~mermaid
flowchart LR
    P["Synthetic publisher"] --> X{"bench.orders.x"}
    X --> Q[("bench.orders.app.qq<br/>quorum")]
    Q --> C["@RabbitListener"]
    C --> DB["PostgreSQL<br/>idempotent commit"]
    Q -->|invalid/exhausted| PX{"bench.parking.x"}
    PX --> PQ[("bench.orders.parking.q")]
~~~

In the Spring project, provision topology **upfront** via IaC or a lab-only `Declarables` bean:

~~~java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class BenchmarkTopology {
    @Bean
    Declarables benchmarkResources() {
        DirectExchange source = new DirectExchange(
            "bench.orders.x", true, false);
        DirectExchange parking = new DirectExchange(
            "bench.parking.x", true, false);

        Queue work = QueueBuilder
            .durable("bench.orders.app.qq")
            .withArgument("x-queue-type", "quorum")
            .withArgument(
                "x-dead-letter-exchange", "bench.parking.x")
            .withArgument(
                "x-dead-letter-routing-key", "parked")
            .build();

        Queue parkingQueue = QueueBuilder
            .durable("bench.orders.parking.q")
            .withArgument("x-queue-type", "quorum")
            .build();

        return new Declarables(
            source, parking, work, parkingQueue,
            BindingBuilder.bind(work).to(source)
                .with("order.created"),
            BindingBuilder.bind(parkingQueue).to(parking)
                .with("parked"));
    }
}
~~~

**Constraints:** on a single Docker node, a quorum queue has only one member. In 3-node staging, verify real `quorum_status` and replication/membership. If the runtime identity lacks `configure` permissions, **never enable auto-declaration with admin credentials** just to make code run; provision resources via IaC and grant runtime apps only scoped read/write permissions. Never run this bean against a production vhost holding identically named queues of a different type.

### 8.3. PostgreSQL Synthetic Business Ledger

~~~sql
CREATE TABLE IF NOT EXISTS lab_received_events (
    event_id VARCHAR(64) PRIMARY KEY,
    payload_hash VARCHAR(64) NOT NULL,
    received_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS lab_applied_orders (
    event_id VARCHAR(64) PRIMARY KEY
        REFERENCES lab_received_events(event_id),
    sku VARCHAR(64) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    committed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
~~~

Synthetic events use a simple text format `eventId|occurredAtEpochMillis|sku|quantity`, for example:

~~~text
e5dcbe0e-aad4-4e6e-b65e-b69ceff220ff|1795851000000|SKU-LAB|1
~~~

This format is easy to inspect/measure and is **not** a production JSON/Protobuf schema. To draw conclusions about real serializer/converter overhead, substitute real message schemas along with compression, headers, validation, and realistic payload-size distributions.

### 8.4. Parsing and Input Validation

~~~java
import java.nio.charset.StandardCharsets;

public record LabOrder(
        String eventId,
        long occurredAtEpochMillis,
        String sku,
        int quantity) {

    public static LabOrder parse(byte[] body) {
        String raw = new String(
            body, StandardCharsets.UTF_8);
        String[] tokens = raw.split("\\|", -1);
        if (tokens.length != 4) {
            throw new IllegalArgumentException(
                "Invalid lab event shape");
        }

        String id = tokens[0].trim();
        String sku = tokens[2].trim();
        long at = Long.parseLong(tokens[1]);
        int qty = Integer.parseInt(tokens[3]);
        if (id.isEmpty() || sku.isEmpty()
                || at <= 0 || qty <= 0) {
            throw new IllegalArgumentException(
                "Invalid lab event values");
        }
        return new LabOrder(id, at, sku, qty);
    }
}
~~~

### 8.5. Service Transaction and Idempotency

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.HexFormat;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class LabOrderService {
    private final JdbcTemplate jdbc;

    public LabOrderService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public boolean applyOnce(LabOrder order, byte[] payload)
            throws Exception {
        String hash = HexFormat.of().formatHex(
            MessageDigest.getInstance("SHA-256")
                .digest(payload));

        int inserted = jdbc.update("""
            INSERT INTO lab_received_events(event_id, payload_hash)
            VALUES (?, ?)
            ON CONFLICT (event_id) DO NOTHING
            """, order.eventId(), hash);

        if (inserted == 0) {
            String prior = jdbc.queryForObject("""
                SELECT payload_hash FROM lab_received_events
                WHERE event_id = ?
                """, String.class, order.eventId());
            if (!hash.equals(prior)) {
                throw new IllegalStateException(
                    "Same eventId with different payload");
            }
            return false; // Duplicate ID; do not re-apply effect.
        }

        jdbc.update("""
            INSERT INTO lab_applied_orders(
                event_id, sku, quantity)
            VALUES (?, ?, ?)
            """,
            order.eventId(), order.sku(), order.quantity());
        return true; // DB COMMIT at transaction proxy boundary.
    }
}
~~~

**Why must this live in a separate bean from the listener?** Spring `@Transactional` relies on proxies; calling another service bean ensures the transaction commits before `applyOnce` returns. Calling a self-invoked method inside the same bean bypasses the proxy. If the ACK is lost, the broker redelivers and the unique `eventId` guards against double business writes.

### 8.6. Listener Measuring Durable Business Completion

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import java.time.Duration;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class LabOrderListener {
    private final LabOrderService service;
    private final MeterRegistry registry;
    private final Timer e2e;

    public LabOrderListener(
            LabOrderService service,
            MeterRegistry registry) {
        this.service = service;
        this.registry = registry;
        this.e2e = Timer.builder("lab.business.e2e")
            .description("Synthetic publish to DB commit")
            .publishPercentileHistogram()
            .register(registry);
    }

    @RabbitListener(
        queues = "bench.orders.app.qq",
        id = "labOrderConsumer")
    public void receive(Message message) throws Exception {
        LabOrder order;
        try {
            order = LabOrder.parse(message.getBody());
            String declaredId = message
                .getMessageProperties().getMessageId();
            if (!order.eventId().equals(declaredId)) {
                throw new IllegalArgumentException(
                    "messageId != payload eventId");
            }
        } catch (IllegalArgumentException ex) {
            // Work queue must have verified DLX/parking setup.
            registry.counter(
                "lab.business.failures", "cause", "schema")
                .increment();
            throw new AmqpRejectAndDontRequeueException(
                "Invalid synthetic event", ex);
        }

        // Service runs DB transaction; returns only after commit.
        boolean newlyApplied = service.applyOnce(
            order, message.getBody());

        if (!newlyApplied) {
            registry.counter(
                "lab.business.outcome", "result", "duplicate")
                .increment();
            return; // Container AUTO ACKs duplicates safely.
        }

        registry.counter(
            "lab.business.outcome", "result", "applied")
            .increment();

        long latencyMs =
            System.currentTimeMillis()
                - order.occurredAtEpochMillis();
        if (latencyMs >= 0 && latencyMs <= 3_600_000) {
            e2e.record(Duration.ofMillis(latencyMs));
        } else {
            // Never clamp negative values to 0 on clock skew.
            registry.counter(
                "lab.business.clock_invalid").increment();
        }
    }
}
~~~

**Metric semantics:**

- `lab_business_outcome_total{result="applied"}` counts **unique DB commits**, not total deliveries.
- `...{result="duplicate"}` counts redeliveries of already-committed eventIds, not new business effects.
- `lab_business_e2e_seconds_bucket` (when Micrometer Prometheus histograms are enabled) captures **synthetic publisher timestamp → listener after DB commit**.
- Across two machines, sync NTP. On invalid timestamps, increment `clock_invalid` rather than clamping negative durations to `0` or silently dropping samples.
- Latency here covers publish → queue wait → consumer → DB commit, **excluding** source Orders DB outbox commit. It does not replace full business E2E measurement.
- Spring container `AUTO` ACKs **after the listener returns**; ACKs have no broker-to-consumer confirmation. If the ACK is lost post-commit, redelivery occurs and the duplicate counter increments.

**SQL limit:** PostgreSQL uses `ON CONFLICT DO NOTHING`; on another database engine, substitute an equivalent atomic claim/dedup statement. Never drop this synthetic schema straight into production payment/order tables.

### 8.7. Application Config for A/B Testing

~~~yaml
spring:
  rabbitmq:
    # Load URI/username/password/SSL from env or secret store.
    virtual-host: /benchmark
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 50
        concurrency: 2
        max-concurrency: 2
        default-requeue-rejected: false

management:
  endpoints:
    web:
      exposure:
        include: "health,info,prometheus"
~~~

**Before starting:** confirm `bench.parking.x` and `bench.orders.parking.q` exist; otherwise `default-requeue-rejected=false` on errors can drop messages. For transient dependency failures, add bounded delayed retries; never enable hot requeues to make benchmarks look fast.

To test `prefetch=10,50,200` or `concurrency=1,2,4`, alter **one property**, redeploy the synthetic app, wait for consumer registrations to settle, and measure over identical load windows. **Do not** simultaneously alter Spring recovery, DB connection pools, queue type, or replica counts.

### 8.8. Synthetic Producer: Confirms + Returned Messages

~~~java
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
public class LabOrderPublisher {
    private final RabbitTemplate rabbit;

    public LabOrderPublisher(RabbitTemplate rabbit) {
        this.rabbit = rabbit;
    }

    public String sendOne() throws Exception {
        String eventId = UUID.randomUUID().toString();
        long occurredAtMs = System.currentTimeMillis();
        byte[] body = (
            eventId + "|" + occurredAtMs + "|SKU-LAB|1"
        ).getBytes(StandardCharsets.UTF_8);

        MessageProperties props = new MessageProperties();
        props.setContentType("text/plain");
        props.setMessageId(eventId);
        props.setCorrelationId(eventId);
        props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);

        CorrelationData correlation =
            new CorrelationData(eventId);
        rabbit.send(
            "bench.orders.x",
            "order.created",
            new Message(body, props),
            correlation);

        var confirm = correlation.getFuture()
            .get(10, TimeUnit.SECONDS);
        if (!confirm.isAck()) {
            throw new IllegalStateException(
                "Broker NACK or not confirmed: "
                    + confirm.getReason());
        }
        if (correlation.getReturned() != null) {
            throw new IllegalStateException(
                "Mandatory return: unroutable");
        }
        return eventId;
    }
}
~~~

**Testing a single message:** call `sendOne()` from a manually triggered CommandLineRunner/test, note `eventId`, then query the DB:

~~~sql
SELECT event_id, committed_at, sku, quantity
FROM lab_applied_orders
WHERE event_id = :event_id;
~~~

It passes **E2E** only when exactly one row exists after durable commit, confirm is ACKed, no mandatory return occurs, SLOs are met, and queues/DLQ show zero errors. Blocking on confirm per message in `sendOne()` is a **correctness probe**, **not** a high-throughput publisher. Use PerfTest for broker capacity, and for high business load write a multi-threaded/async generator with **bounded in-flight confirms** and stable `eventId`/outbox records.

**Caution:** `CorrelationData`'s returned message is populated before future completion when both confirms and returns are active, though exact ordering should be tested on your Spring AMQP version. If confirm times out, state is **UNKNOWN**, not confirmed missing; retry with the same `eventId` and an idempotent consumer.

## 9. Querying Business Metrics and PromQL for E2E

### 9.1. Exposing Spring Actuator Prometheus

For the synthetic app with Micrometer Prometheus enabled:

~~~bash
# From internal/lab hosts only; never expose actuator publicly.
curl -fsS http://127.0.0.1:8080/actuator/prometheus
~~~

Sample Prometheus scrape job:

~~~yaml
- job_name: inventory-synthetic-app
  metrics_path: /actuator/prometheus
  scrape_interval: 15s
  static_configs:
    - targets: ["127.0.0.1:8080"]
      labels:
        environment: lab
        service: inventory-synthetic
~~~

If Prometheus runs inside Docker, adjust the target to the service DNS/port. Secure internal endpoints; never expose sensitive management actuators to the Internet.

### 9.2. Business Goodput

~~~promql
sum(
  rate(lab_business_outcome_total{
    result="applied",
    service="inventory-synthetic"
  }[5m])
)
~~~

Duplicate delivery processing rate:

~~~promql
sum(
  rate(lab_business_outcome_total{
    result="duplicate",
    service="inventory-synthetic"
  }[5m])
)
~~~

**Do not confuse names:** `lab.business.outcome` is the Micrometer counter in code; Prometheus exports it as `lab_business_outcome_total`. Inspect `/actuator/prometheus` directly, especially if custom meter filters are active.

### 9.3. P95 and P99 Business Latency

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(lab_business_e2e_seconds_bucket{
      service="inventory-synthetic"
    }[5m])
  )
)
~~~

~~~promql
histogram_quantile(
  0.99,
  sum by (le) (
    rate(lab_business_e2e_seconds_bucket{
      service="inventory-synthetic"
    }[5m])
  )
)
~~~

**Units are seconds** (e.g., `0.25` = 250 ms). Queries return values only when histogram buckets are exported and samples arrived within 5 minutes. If `μ_business` drops to 0 because consumers died, histograms go **quiet or show stale good numbers**—always pair them with **outstanding event age / pending IDs** and no-progress alerts.

### 9.4. Distinguishing Automatic Spring Micrometer vs. Custom Timers

Spring AMQP supports `observationEnabled` on `RabbitTemplate` and listener containers; when Observation is enabled, older legacy listener container timers may be **disabled to avoid double-counting**. Track separately:

- **Spring listener timer / observation:** listener invocation time, useful for handler profiling.
- **Custom `lab.business.e2e`:** producer timestamp → post-DB commit, useful for synthetic E2E.
- **DB driver/pool metrics:** JDBC/Hikari active/idle/pending connections, transaction latency, lock waits.
- **PerfTest synthetic:** isolated broker measurement.

Never put `messageId`, `correlationId`, SKU, or `orderId` into Prometheus labels; stick to low-cardinality tags such as `service`, `queue`, `result`, and a bounded `error_class`, storing IDs in traces and DB ledgers.

### 9.5. When Can You Conclude the DB Is the Bottleneck?

Classic symptoms:

~~~text
Producer confirmations OK (200/s)
Queue ingress ≈ 200/s
Deliveries/s high
Unacked approaches N × prefetch
Business commits stall at 120/s
DB pool active near max, wait time climbing
Queue ready climbs at ≈ 80/s
~~~

In this situation, **bumping prefetch from 50 to 500** merely increases unacked counts and crash-recovery blast radius without lifting `μ_business`. Inspect queries, connection pools, locks, indexes, and downstream APIs to relieve the DB bottleneck before raising consumer concurrency.

## 10. Analyzing a Complete Set of A/B Results

Every number in this section is **HYPOTHETICAL for decision practice**, **not a live benchmark run**. Assumed setup: 3-member quorum queue, 1 KiB persistent payload, publisher confirms on, single publisher offering 200/s, manual consumer ACK, two-minute steady measurement post-warm-up, zero node alarms.

### 10.1. Hypothetical Prefetch Experiment Results

| Run | Prefetch | Consumers | Confirmed/s | ACK/s | Ready growth/s | Max unacked | P99 synthetic | Peak node RSS | Notes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- | --- |
| P10 | 10 | 2 | 200 | 180 | +20 | 20 | 8.5 s | 1.6 GiB | Insufficient consumer credit; backlog grows |
| P50 | 50 | 2 | 200 | 199–200 | ≈0 | 73 | 310 ms | 1.7 GiB | Meets target |
| P200 | 200 | 2 | 200 | 200 | ≈0 | 230 | 520 ms | 2.0 GiB | No extra goodput; larger unacked/RSS |

Step-by-step analysis:

1. `P10` reaches 180/s ACK vs. 200/s ingress; after 120 s, backlog grows by ~**2,400 messages**. High P99 reflects queue wait time—do not blame broker network latency from P99 alone.
2. `P50` matches offered throughput without backlog growth; P99 stays under the 800 ms synthetic target.
3. `P200` cannot exceed offered rate, while inflating in-flight count and memory; a crash leaves far more unacked messages to redeliver.
4. **Select P50 here** unless peak tests demonstrate P200 benefits outweigh its recovery risk.

**Comparing only `ACK/s = 200` between P50 and P200** hides P99, in-flight footprint, and disk pressure. While offered load is below saturation, throughput reveals nothing about max capacity. To find the saturation knee, run a **controlled step-load** until P99 or backlog diverges.

### 10.2. Hypothetical Consumer Scaling Results

Keeping `prefetch=50`, illustrative results for a DB-backed app:

| Consumers | Unique business commits/s | DB pool wait P99 | Peak app CPU | P99 E2E | Decision |
| ---: | ---: | ---: | ---: | --- | --- |
| 1 | 145 | 20 ms | 25% | 4.2 s | Below offered load |
| 2 | 195 | 40 ms | 48% | 550 ms | Near target; investigate gap |
| 4 | 196 | 280 ms | 85% | 1.3 s | No goodput gain; tail degrades |

**Plausible hypothesis:** at 4 consumers, the bottleneck shifted to DB pools/locks. Jumping to 8 consumers will likely worsen latency and DB errors. Optimize SQL/indexes/pools/DB capacity or throttle upstream before re-measuring—never scale concurrency blindly.

### 10.3. Confirm Window vs. Broker Latency

Hypothetical single producer with meaningful RTT/confirm time:

| Max outstanding confirms | Actual confirmed/s | P99 confirm latency | Producer memory | Conclusion |
| ---: | ---: | ---: | --- | --- |
| 10 | 160 | 45 ms | Low | Window throttles pipe |
| 100 | 200 | 55 ms | Moderate | Meets offered target |
| 500 | 200 | 85 ms | Higher | No benefit at 200/s |

`λ ≈ window / confirm_latency` is an **intuitive bound** for a single producer/channel, not an exact law for whole-cluster throughput; broker batching and client scheduling shift real numbers.

If window 500 yields >10% extra peak throughput within P99/heap SLOs, it may be worth choosing. Otherwise, 100 limits **how many publishes become `UNKNOWN` during connection drops**. Always base decisions on repeated runs, never textbook examples.

### 10.4. Distinguishing Root Cause Metrics from Symptom Metrics

~~~mermaid
flowchart TD
    A{"Observed ACK/business rate<br/>below ingress?"} -->|No| Z["Check P95/P99, disk headroom,<br/>recovery risk; do not overtune"]
    A -->|Yes| B{"Publisher confirmed rate<br/>also below offered?"}
    B -->|Yes| P["Producer/confirm window, returns,<br/>network, broker disk alarms"]
    B -->|No| C{"Queue ready increasing?"}
    C -->|No| U["Check unacked, retry/DLQ,<br/>duplicate deliveries, DB ledger"]
    C -->|Yes| D{"Unacked near prefetch budget?"}
    D -->|Yes| E{"DB/app CPU or pool saturated?"}
    E -->|Yes| F["Optimize handler/DB, cap concurrency"]
    E -->|No| G["Test modest prefetch/concurrency increase"]
    D -->|No| H["Check consumer count, network,<br/>queue availability/leader, blocked connections"]
~~~

**Beware false causation:** high redelivery can stem from consumer crashes, retry loops, or failover; high disk writes can stem from payload size or replication; confirm timeouts can stem from resource alarms. Confirm root causes by changing one variable at a time or running negative controls in staging.

## 11. Consumer Tuning: Prefetch, Concurrency, ACK, and Batching

### 11.1. Why Prefetch Is a Critical In-Flight Bound

Manual-ACK consumers need enough buffered deliveries to avoid stalling one RTT per ACK. Very low prefetch limits pipelining:

~~~text
Prefetch=1:
  broker -> deliver one
  listener -> process, ACK
  broker -> deliver next

Prefetch=100:
  broker -> deliver up to 100
  listeners/processors -> ACK as work finishes
  broker -> refill credit
~~~

Conversely, excessive prefetch triggers **mass redeliveries** of `unacked` messages when a consumer crashes, bloats heap, and degrades fair dispatch across consumers. Quorum queues with multiple consumers and disk replication benefit from balanced prefetch, yet no single magic number fits all queues.

### 11.2. Never Mix ACK Timing and DB Guarantees When Benchmarking

Comparison:

| Mode | Meaning | Fair for equal-reliability comparison? |
| --- | --- | --- |
| AMQP protocol `autoAck=true` | Broker considers message settled on dispatch | **No**, risks data loss on crash |
| Manual `basicAck` after DB commit | Consumer confirms after durable write | **Yes**, data-safe baseline |
| Spring `AcknowledgeMode.AUTO` | Container ACKs after listener returns cleanly | **Yes**, provided listener commits DB synchronously |
| `basicAck(tag,true)` batch ACK | ACKs multiple deliveries on the same channel | Possible, though widens redelivery batch window |
| `basicNack(tag,false,true)` loop | Immediately requeues failures | **No**, not business completion |

Batch ACKs trim protocol framing overhead while leaving **more messages unacked longer** awaiting batch completion; if the channel dies, already-processed unacked messages redeliver. Pairing per-message DB commits with batch ACKs of 100 makes durable idempotency mandatory.

### 11.3. Bounded Batch ACK Experiment

PerfTest supports `--multi-ack-every`, for example:

~~~bash
java -jar perf-test.jar --uri "$BENCH_URI" \
  --quorum-queue --queue bench.orders.qq \
  -x 1 -y 2 -f persistent -s 1024 \
  -q 200 -c 100 --multi-ack-every 1 \
  --rate 200 -z 120 --id "ack-every-1"

java -jar perf-test.jar --uri "$BENCH_URI" \
  --quorum-queue --queue bench.orders.qq \
  -x 1 -y 2 -f persistent -s 1024 \
  -q 200 -c 100 --multi-ack-every 50 \
  --rate 200 -z 120 --id "ack-every-50"
~~~

**Skip if your tool version lacks this flag**; verify `--help`. Track ACK rate, unacked/P99, broker IO/CPU, and invariant status. Note that PerfTest batch ACKs **do not prove app DB transactions committed**, so design production listeners carefully before enabling `multiple=true`.

### 11.4. Accurate Spring Listener Tuning

Use external config per run:

~~~yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 50
        concurrency: 2
        max-concurrency: 2
        default-requeue-rejected: false
~~~

With `SimpleMessageListenerContainer`, setting `max-concurrency` above `concurrency` lets the container scale dynamically. For stable **N-consumer** comparisons, set both **equal** during the run and verify actual count via `rabbitmq_detailed_queue_consumers`.

If using `DirectMessageListenerContainer`, concurrency uses different keys (e.g., consumers-per-queue), so never assume `simple.*` keys control it. When custom `@RabbitListener(containerFactory=...)` beans exist, verify the **effective factory** because YAML properties may be ignored.

### 11.5. Do Not Switch to Global Prefetch

RabbitMQ `basic.qos(P,false)` is per-consumer. In RabbitMQ 4.3, global QoS is deprecated and disabled by default; never rely on global QoS as a quorum-queue tuning trick. If a queue enables Single Active Consumer, adding standby consumers yields zero parallel speedup.

**Practical summary:** raise prefetch when consumers starve on RTT/credit; raise concurrency when work genuinely parallelizes and DB/CPU retain headroom. Once DB/disk/network saturate, both knobs simply amplify pressure.

## 12. Publisher Tuning: Confirms, Mandatory Returns, and Backpressure

### 12.1. Three Outcomes You Must Distinguish

| Outcome | Meaning | Action on outbox |
| --- | --- | --- |
| Confirm ACK and **no mandatory return** | Broker accepted publish and routed per contract | Safe to mark broker-accepted; **not yet** destination DB commit |
| Confirm NACK or mandatory return | Publish failed routing or durability guarantee | Keep pending, fix topology/capacity, retry with backoff |
| Timeout / disconnect before confirm | **UNKNOWN** outcome | Preserve `eventId`, reconcile and retry idempotently—never mint a new ID |

Even after confirm ACK, consumer processing can fail; business completion exists only once **destination durable state** commits.

### 12.2. Confirm Window Is Not a Transactional Batch

PerfTest `--confirm 100` limits how many unconfirmed publishes stay in flight. It does not group 100 events into an atomic AMQP transaction, nor guarantee consumers have ACKed them.

In Java:

~~~java
// Pseudocode: cap unconfirmed in-flight publishes to N.
Semaphore permits = new Semaphore(100);

for (BusinessEvent event : durableOutbox) {
    permits.acquire();
    publishWithCorrelation(event, outcome -> {
        recordOutcome(event.eventId(), outcome);
        permits.release();
    });
}
~~~

This is **pseudocode**, not complete code with imports/classes. `recordOutcome` must persist state cleanly, and all error paths must release permits and record failures to avoid deadlocks or lost outbox records. If the confirm window stays saturated, inspect confirm latency and broker alarms before bumping it to 10,000.

### 12.3. Producer Count Does Not Scale Linearly

A single publisher connection/channel can push substantial throughput; scaling producers from 1 → 20 often mostly adds:

- TCP connections/channels and OS context switching.
- Quorum leader disk contention and network saturation.
- Larger unconfirmed in-flight windows, memory use, and `UNKNOWN` counts on failover.
- Scheduler contention on the load generator.

Only add producers **after** proving client-side publishing is the bottleneck rather than assuming "more threads = faster". Never publish concurrently across shared raw Java Client `Channel` instances without proper thread safety.

### 12.4. When the Broker Flow-Controls Publishers

RabbitMQ triggers memory/disk alarms to apply flow control, blocking publishers (`connection.blocked`). Sharing one connection for both publishing and consuming can stall ACKs/draining when publishers block. On critical workloads, separate producer and consumer connections; in Spring AMQP, configure publisher connection separation per your release's capabilities.

~~~text
Symptom:
  publisher confirm latency spikes
  connection blocked event
  disk available near watermark
  ACK rate drops when producer and consumer share a connection

Do NOT:
  lower disk watermark near zero
  disable confirms
  declare queues with durable=false

Instead:
  stop increasing load, restore headroom,
  cap ingress, provision disk/IO capacity,
  split producer/consumer connections where justified
~~~

## 13. Tuning Quorum Queues: Replication, Message Size, and Disk I/O

### 13.1. Three-Replica Quorum Is Not a Single Classic Queue

Quorum queues rely on Raft logs and durable persistence, making performance sensitive to:

- Member count (3, 5...), healthy **majority**, and leader/follower placement.
- Per-replica disk write throughput/latency and follower catch-up.
- Message size/headers (32 KiB behaves very differently from 1 KiB).
- ACK rate, Raft log segment compaction/reclaim, and sustained backlog time.
- Inter-node network latency, CPU/Erlang scheduler load, and RabbitMQ version.

An unreplicated classic queue benchmark may run faster or slower depending on workload; **never cite that to justify removing data safety**. Comparisons are valid only when persistence, confirms, ACK semantics, and failure tolerance match.

### 13.2. Disk Budget Under Growing Backlog

Example: 300/s ingress, 200/s consumer ACK, 4 KiB average payload + metadata, lasting 1 hour:

\[
B_{\mathrm{new}}=(300-200)\times 3600=360{,}000
\quad\text{messages}
\]

\[
\text{Logical payload+metadata}
=360{,}000\times 4096
=1{,}474{,}560{,}000\ \text{bytes}\approx 1.37\ \text{GiB}
\]

With three quorum members, **logical replication volume** exceeds ~3× raw data cluster-wide before counting WAL, indexes, compaction slack, retention, retries, DLQs, and OS disk reserve. With one member per node, that backlog alone uses ~1.37 GiB raw data per node before overhead. Disk estimates must distinguish **bytes published**, **bytes replicated**, and **bytes persisted/reclaimed**.

**Never size production disks solely from this formula**: measure real size distributions (P95/P99 size), burst durations, retry amplification, DLX copies, and baseline footprint; then add headroom and account for RabbitMQ disk alarm watermarks.

### 13.3. Leader and Member Placement

~~~bash
rabbitmq-diagnostics cluster_status
rabbitmq-queues quorum_status -p /benchmark bench.orders.qq
~~~

On clusters hosting many quorum queues, inspect **which node hosts each leader and which hold replicas**. `queue-leader-locator=balanced` spreads leaders, **without** guaranteeing even member or disk placement. Hotspots on Node A with too many leaders or replicas can throttle results even while cluster averages look comfortable.

Never rebalance membership or kill leaders in production just to benchmark. Use staging, change control, and proper snapshots/monitoring for rebalancing.

### 13.4. Tuning Quorum Does Not Mean Unlimited Prefetch

Quorum queues benefit from moderate prefetch so consumers don't stall waiting for Raft-replicated ACKs, yet raising prefetch from 200 to 5,000 can:

- Spike client heap/GC and scheduler latency.
- Keep huge `unacked` volumes ready to redeliver on consumer crashes.
- Overload the DB if the app spawns excessive worker tasks.
- Mask the fact that broker or DB cannot sustain ingress.

Look for the **knee of the curve** where throughput flattens while P99/unacked/memory begin rising. That knee is far healthier than maximizing prefetch.

## 14. Bottleneck Signatures and Appropriate Actions

| Combined signals | Likely bottleneck | Inspect next | Controlled test change |
| --- | --- | --- | --- |
| Offered 500, confirmed 300, consumers idle | Producer/confirm/network/disk bottleneck | Confirm P99, returns/NACKs, resource alarms | Slightly raise confirm window; inspect disk/network |
| Confirmed ≈ offered, ready rises, unacked ≈ `N×P`, DB healthy | Low prefetch or consumer CPU limit | App CPU, listener execution P99 | Step up prefetch or consumer count by one notch |
| Confirmed ≈ offered, ready rises, DB pool pending high | DB bottleneck | SQL P99, locks/indexes, pool metrics | Optimize DB; reduce concurrency or cap ingress |
| Ready low, unacked persistently high, app timeouts | Stalled handlers or missing ACKs | Exceptions, thread dumps, ACK timeouts | Fix handler/tx/ACK lifecycle |
| Redelivery/s high, business goodput ≈ 0 | Requeue loop, poison payload, outage | Exception class, DLQ, `x-death` | Add bounded delayed retry, parking, circuit breaker |
| Slow publisher confirms + near disk watermark | Disk/headroom/flow control | Per-node IOPS/free space, `connection.blocked` | Stop raising load; expand disk/IO headroom |
| Rising broker CPU, surging connection/channel counts | Connection churn/leaks | Client recovery logs, LB/heartbeats | Reuse long-lived connections; fix recovery |
| Throughput drops from 1 → 32 KiB payloads | Disk/network/serialization | Bytes/s, disk IOPS, JVM GC | Tune size, compression, or conditional object-store refs |
| Quorum loses majority or leader flaps | Cluster/network/replication issue | `quorum_status`, alarms, inter-node RTT | Restore quorum/links; do not raise concurrency |
| High ACK/s yet low DB commits | Premature ACK or PerfTest-only stats | App transaction evidence | Measure true E2E and enforce ACK-after-commit |

**Always validate via controlled experiments**: this matrix guides investigation, not blind automation. One workload can simultaneously suffer DB and disk bottlenecks.

## 15. Load Scenario C: Creating Backlog and Measuring Recovery

A pipeline can sustain 1,000 ACK/s on a near-empty queue yet **fail to drain a backlog** after a 10-minute consumer outage. This test validates both steady state and recovery.

### C1 — Create Bounded Backlog (Lab Only)

Pick a **dedicated lab queue with zero business consumers**. Stop the synthetic Inventory listener if sharing the queue, or dedicate `bench.orders.qq` strictly to PerfTest:

~~~bash
# Producer only; no PerfTest consumer.
# Cap 100 msg/s × 30 s ≈ 3,000 messages max.
java -jar perf-test.jar --uri "$BENCH_URI" \
  --quorum-queue --queue bench.orders.qq \
  -x 1 -y 0 -f persistent -c 100 -s 1024 \
  --rate 100 -z 30 --id "backlog-create"
~~~

Check:

~~~bash
rabbitmqctl list_queues -p /benchmark \
  name type messages_ready messages_unacknowledged consumers
~~~

Confirm `bench.orders.qq` shows bounded `messages_ready` growth, `messages_unacknowledged=0` with no consumers, and zero resource alarms. **If another consumer remains attached**, the backlog won't accumulate as intended—stop and verify queue ownership rather than cranking up publish rates.

### C2 — Run Consumers Only to Drain the Backlog

~~~bash
# --predeclared: use existing queue without redeclaring topology.
# Bounded 60-second timed run.
java -jar perf-test.jar --uri "$BENCH_URI" \
  --predeclared --queue bench.orders.qq \
  -x 0 -y 2 -q 50 -z 60 --id "backlog-drain-c2-p50"
~~~

Measure:

1. `ready + unacked` at start and completion.
2. 1-minute ACK rate and actual drain duration.
3. Synthetic P95/P99 delivery latency across the backlog (expected higher because queued messages waited before consumers started).
4. Free disk on quorum members and IO/recovery impact.
5. Redeliveries; investigate consumer crashes or ACK timeouts if unexpected spikes appear.

PerfTest only ACKs benchmark messages and **produces no business completions**. To measure real app recovery, build backlog from **confirmed synthetic events carrying `eventId`**, start the Spring listener, and reconcile against `lab_applied_orders`.

### C3 — Compare Theoretical vs. Actual Drain Time

Hypothetical example:

~~~text
Initial backlog B0        = 3,000 messages
Consumer ACK throughput   = 220 messages/s
New producer ingress      = 0 messages/s
Theoretical drain time    = 3,000 / 220 ≈ 13.6 s
Measured drain time       = 17 s
Difference                ≈ 3.4 s
~~~

Why does real draining take longer? Consumer startup, network/ACK credit ramp-up, disk reads, scheduler overhead, metric sampling, prefetch tail, and final batch draining. If measured drain takes several times longer than theory, inspect live ACK rates, retries/DLQs, and whether in-flight items skewed totals.

**To test recovery while producers keep publishing**, omit `-x 0`; run a rate-capped producer alongside consumers per plan and compute `μ_success - λ_new`. At that point, `eventId`/DB ledgers are essential to confirm shrinking `ready` reflects business completions rather than messages shunted to DLX.

### C4 — Simulating Slow Consumers

PerfTest can simulate per-message processing latency:

~~~bash
# --consumer-latency is specified in microseconds.
# 5,000 microseconds = 5 ms simulated processing.
java -jar perf-test.jar --uri "$BENCH_URI" \
  --quorum-queue --queue bench.orders.qq \
  -x 1 -y 2 -f persistent -q 50 -c 100 -s 1024 \
  --rate 200 --consumer-latency 5000 \
  -z 120 --id "slow-consumer-5ms"
~~~

This demonstrates how throughput and unacked behave when ACKs are delayed. **Never treat synthetic 5 ms sleep as equivalent to real DB P99**: sleeps omit lock contention, WAL writes, DB networking, connection pool saturation, and cache effects.

## 16. Reliability Experiments and Negative Controls in Staging

### D1 — Intentionally Schema-Invalid Message

In the **synthetic app lab**, publish a payload missing `eventId` or having an invalid quantity:

- Listener parsing/validation must reject it.
- Verify the message reaches the **provisioned parking queue** instead of faking an ACK or hot-requeue looping.
- Failure/parking counters increment accurately with audited `eventId`/reason.
- Healthy consumers keep processing valid messages cleanly.
- Do not purge failing messages from the DLQ before recording evidence/replay plans.

### D2 — Brief Database Outage

Strictly against **staging** PostgreSQL, never production:

1. Generate 100 synthetic IDs with publisher confirms.
2. While consumers process them, inject a controlled DB timeout.
3. Verify listeners never ACK before DB commit.
4. Failed events follow delayed backoff retry or parking policy—never millisecond-tight `basicNack(requeue=true)`.
5. Restore DB, drain delayed retries/replays, and reconcile **all 100 `eventIds`** (committed or parked with an owner).
6. Confirm **applied business effects** never exceed 100.

### D3 — Consumer Crash After DB Commit Before ACK

In staging with fault-injection hooks:

~~~mermaid
sequenceDiagram
    participant P as Producer
    participant Q as Quorum queue
    participant C as Consumer
    participant DB as PostgreSQL
    P->>Q: Publish evt-1 (confirm)
    Q->>C: Deliver evt-1
    C->>DB: Transaction COMMIT
    DB-->>C: COMMITTED
    Note over C,Q: Connection dies before ACK
    Q->>C: Redelivery evt-1 after recovery
    C->>DB: Unique eventId already applied
    DB-->>C: Duplicate, no effect
    C-->>Q: ACK
~~~

Deliveries may reach 2, while `lab_applied_orders` holds **1** unique row. If the app triggers external email/payment calls outside the DB, a DB unique constraint is insufficient; pair outbox with external idempotency keys.

### D4 — Losing One Quorum Replica (Real Three-Node Staging)

1. Capture baseline 3-member `quorum_status` and alerts.
2. Emit known `eventIds` with publisher confirms prior to fault.
3. Cleanly stop **one** node/replica per staging plan; observe leader election with 2/3 majority remaining.
4. Publisher confirm latency may spike during failover and consumer redeliveries may occur.
5. Restore the node and inspect Raft catch-up and per-node disk usage.
6. Reconcile **every confirmed `eventId`**, not merely queue counts.

**Never** deliberately take down two nodes in production; dropping a 3-member quorum to 1/3 loses majority. At that point you are testing failure unavailability, not steady performance.

### D5 — Stop Criteria and Prohibited Shortcuts

Abort tests immediately if:

- Any node's free disk nears or breaches the disk alarm threshold.
- Memory alarms fire, publishers suffer sustained blocking, or TCP/AMQP reconnect storms start.
- Queues grow faster than budgeted disk/retention headroom.
- ACK/business goodput collapses and P99 breaches SLO across an observation window.
- DLQ/parking fills unexpectedly, risking message drops from topology mistakes.
- Quorum loses majority or unconfirmed/unknown publishes pile up.

**Never lower disk alarms, wipe node data dirs, disable TLS, turn off publisher confirms, switch on autoAck, or purge business queues just to force tests to PASS.** Those shortcuts destroy the exact guarantees you set out to measure.

## 17. Automating a Bounded Test Matrix

A sequential Bash script (for lab hosts) avoiding sudden parallel storms. Run only after verifying broker/vhost/queue ownership:

~~~bash
#!/usr/bin/env bash
set -eo pipefail

if [ -z "$BENCH_URI" ]; then
  echo "BENCH_URI missing (lab only)" >&2
  exit 1
fi
set -u

if [ ! -f "./perf-test.jar" ]; then
  echo "Missing ./perf-test.jar" >&2
  exit 1
fi

RUN_ID="lab-$(date -u +%Y%m%dT%H%M%SZ)"
echo "run_id=$RUN_ID"
echo "RabbitMQ target must be LAB /benchmark only."

for QOS in 10 50 200; do
  echo "BEGIN run=$RUN_ID qos=$QOS"
  java -jar ./perf-test.jar \
    --uri "$BENCH_URI" \
    --quorum-queue --queue bench.orders.qq \
    -x 1 -y 2 -f persistent \
    -q "$QOS" -c 100 -s 1024 \
    --rate 200 -z 120 \
    --id "$RUN_ID-p$QOS"
  echo "END run=$RUN_ID qos=$QOS"

  # Never delete the queue between runs.
  # Inspect metrics and proceed only if backlog/alarms are clear.
done
~~~

**Do not mistake this script for production-grade orchestration:** it lacks automated broker alarm and empty-queue checks between runs. Never run it on a shared cluster without **external preflight gates**. Each run caps `-z 120` and 200/s (single producer); lower further on smaller labs. This snippet is for learners to run manually; this guide makes **no changes** to any cluster.

### 17.1. Why Sequential Runs Can Still Bias A/B Results

Three back-to-back runs can drift because of:

- Warmer broker disk caches on later runs.
- JVM JIT / connection warm-up, compaction, and WAL state.
- Leftover messages from an earlier run if consumers fell behind.
- Varying background load over time.

To minimize bias: include a dedicated warm-up, verify queues drain to baseline between runs, repeat in reversed or randomized order (e.g., P50 → P10 → P200 and P200 → P50 → P10), and evaluate medians and spread. **Never reset production clusters or volumes between runs.**

### 17.2. Saving a Manifest per Run

~~~yaml
run_id: "lab-2026-11-28-001"
environment: staging
broker_release: "4.3.x (record exact cluster version)"
queue_type: quorum
members_expected: 3
members_actual: 3
queue: bench.orders.qq
vhost: /benchmark
payload_bytes: 1024
producers: 1
consumers: 2
prefetch: 50
confirm_window: 100
message_delivery_mode: persistent
consumer_ack_mode: manual
offered_target_per_sec: 200
duration_sec: 120
warmup_sec: 30
measurement_window_sec: 120
network: "client-to-broker network context"
generator_cpu_limit: "record"
broker_disk_type: "record"
result: "fill after metrics and reconciliation"
~~~

Archive each **run manifest** alongside dashboard snapshots, PerfTest outputs, PII-redacted app logs, Prometheus/Grafana query results, and config revisions. Without exact versions, member counts, payload sizes, and ACK mode, results are not reproducible.

## 18. Performance Report Template and Tuning Verdict

### 18.1. One-Page Report

~~~text
BENCHMARK / TUNING REPORT

Environment:
  RabbitMQ version / topology / quorum members: ...
  Client JVM / PerfTest version: ...
  CPU, RAM, disk type, network RTT: ...
  DB version / schema / pool size (if E2E): ...
  Safety: publisher confirms=ON; manual ACK after commit=ON

Workload:
  Payload size/distribution: ...
  Producers / consumers: ...
  Prefetch / confirm window: ...
  Offered rate and duration: ...
  Synthetic vs real business processing: ...

Baseline:
  Confirmed/s: ...
  ACK/s: ...
  Unique business commits/s: ...
  P50/P95/P99 latency: ...
  Ready/unacked/retry/DLQ: ...
  Node CPU / memory / disk alarm headroom: ...

Change:
  Only changed variable: ...
  Hypothesis: ...
  A/B repeats: ...

Result:
  Relative change in goodput: ...
  Relative change in P99: ...
  In-flight, disk and DB resource differences: ...
  Data integrity / duplicate check: ...
  Unexpected alarms or reconnects: ...

Decision:
  KEEP / ROLLBACK / INCONCLUSIVE
  Evidence dashboard + query IDs: ...
  Owner and follow-up action: ...
~~~

### 18.2. Calculating Relative Improvement

When baseline throughput is 180/s and new throughput is 200/s:

\[
\text{Improvement}=
\frac{200-180}{180}\times100\%\approx 11.1\%
\]

If baseline P99 is 310 ms and new P99 is 520 ms:

\[
\text{P99 penalty}=
\frac{520-310}{310}\times100\%\approx 67.7\%
\]

**Every optimization balances goodput, tail latency, memory, disk, reliability, and recovery**, never approving changes based on raw throughput alone.

### 18.3. Decision Rules

| Observation | Suggested verdict |
| --- | --- |
| Clear goodput gain, P99 & headroom within SLO, integrity PASS across repeated runs | **KEEP**, record config/revision |
| No goodput gain, while P99/unacked/RSS rose | **ROLLBACK** change |
| Goodput rose by sacrificing confirm/ACK safety or causing DB duplicates | **ROLLBACK / FAIL** regardless of speed |
| Missing metrics, failed scrapes, or unverified queue members | **INCONCLUSIVE**, do not promote |
| Broker/DB version changed mid-A/B | **INCONCLUSIVE**, redesign test |
| Prometheus shows no data while load tool "succeeded" | Fix exporter/scrape; never fill in `0` |

**Never alter live production config off a single passing run.** A two-minute load run is just **one data point**—follow up with soak, burst, fault/recovery, and business acceptance tests before rollout.

## 19. Comprehensive Test Matrix and Acceptance Criteria

| ID | Scenario | Required observation | PASS/FAIL |
| --- | --- | --- | --- |
| T01 | Broker/vhost/queue preflight | RabbitMQ version, type, member count, alarms | Matches lab topology |
| T02 | Prometheus queue scrape | `queue_coarse_metrics` + `queue_delivery_metrics` | Metrics appear per queue/vhost |
| T03 | Prometheus node scrape | `node_coarse_metrics`, disk threshold, IO metrics | Complete per-node data |
| T04 | Persistent+confirms baseline | Actual confirmed/s, returns/NACKs, ACK/s | Contract outcomes verified |
| T05 | Negative routing | Remove binding or use wrong key in lab | Mandatory return detected |
| T06 | Manual vs. auto ACK | Compare in isolation | Never substitute autoAck for reliability baseline |
| T07 | Prefetch=10 | ACK/s, ready/unacked, P99 | Recorded with zero missing samples |
| T08 | Prefetch=50 | Identical offered, duration, payload | Valid A/B vs. T07 |
| T09 | Prefetch=200 | In-flight, memory, P99, ACK/s | Keep only if trade-off wins |
| T10 | Consumers=1/2/4 | Actual registrations, ACK/DB goodput | Locate saturation knee |
| T11 | Confirm window=10/100/500 | Confirmed/s and confirm P99 | Keep confirms enabled |
| T12 | Payload=1/32 KiB | Network bytes/s, disk/IO, tail latency | Evaluate bytes/s alongside msg/s |
| T13 | Bounded 600/s burst | Queue growth, P99, disk headroom | Within stop criteria |
| T14 | 10-minute soak | Backlog drift, GC, disk, resource alarms | Zero hidden degradation |
| T15 | Producer-only backlog | Bounded ready growth, zero stray consumers | Never consume business queue |
| T16 | Backlog drain | ACK throughput, measured drain duration | Meets calculated deadline |
| T17 | Synthetic 5 ms slow consumer | Unacked/capacity, handler rate | Do not mistake synthetic sleep for DB |
| T18 | Spring synthetic happy path | Confirm + matching `eventId` + DB row | Single durable business commit |
| T19 | Duplicate `eventId` | Replay identical payload | Zero extra business effects |
| T20 | Same `eventId`, different body | Deliberate lab injection | Integrity violation caught |
| T21 | Malformed payload | Parser rejects to parking DLX | No silent message loss |
| T22 | Transient DB outage | Bounded retry, recovery | No infinite hot requeue |
| T23 | DB commit then ACK lost | Controlled staging network drop | Redelivery, single effect |
| T24 | Consumer crash | Drop connection with unacked messages | Broker redelivers; reconciled |
| T25 | Quorum loses one member | 3-member staging | Majority survives; RTO met |
| T26 | Quorum loses majority | Isolated staging only | Gate FAIL; never fake availability |
| T27 | Staging disk alarm | Dedicated test threshold | Load generator halts; alarms respected |
| T28 | Connection/channel churn | Broker/node + client logs | Bounded without leaking |
| T29 | Missing Prometheus data | Disable scrape **in lab only** | `INCONCLUSIVE`, never enter `0` |
| T30 | A/B reproducibility | Repeat ≥3 times, swap order | Conclusion not skewed by outliers |
| T31 | Synthetic clock skew | Deliberate skewed timestamp | `clock_invalid` increments; no bogus P99 |
| T32 | Business SLO breach | P99 over limit or rising outstanding age | `NO-GO` against target |
| T33 | Clean run shutdown | PerfTest exits, consumers closed | No leaked connections |
| T34 | Lab cleanup | Reconcile queues/data/logs before deleting | Never purge unowned data |

**Execution tiers:** T01–T20 and T28–T34 generally run safely in a well-resourced lab. T21–T27 are fault/negative tests **for staging or isolated sandboxes only**, requiring budgets and owners. Never trigger resource alarms, kill quorum members, or break routing in production.

### 19.1. Grading Rubric

| Category | Weight | Passing expectations |
| --- | ---: | --- |
| Problem statement & baseline | 20% | SLOs, workload, data safety, complete run manifests |
| Metric collection & reading | 25% | Accurate queries, no cluster-wide double-counting, P95/P99 |
| A/B design | 20% | Single variable changed, repeated, real measurements |
| Tuning & bottleneck diagnosis | 20% | Evidence-based conclusions without sacrificing confirms/ACK |
| Recovery / data integrity | 15% | Backlog drain, duplicates, DB completion / parking audit |

**Passes** when complete run manifests, real measured data, comparison tables, KEEP/ROLLBACK/INCONCLUSIVE verdicts, and justifications are provided. Copying the lesson's hypothetical numbers does **not** count as lab completion.

## 20. Troubleshooting During Benchmarks

### 20.1. PerfTest Fails to Connect

| Symptom | What to inspect | Safe resolution |
| --- | --- | --- |
| `Connection refused` | Container/port 5672, hostname, LB, firewall | Target correct listener; avoid brute-force password retries |
| `ACCESS_REFUSED` | User/vhost permissions, TLS cert | Grant least-privilege permissions on lab vhost |
| `NOT_FOUND` queue | Not provisioned or wrong vhost | Provision via owner/IaC; never redeclare production queues |
| `PRECONDITION_FAILED` queue type | Classic queue shares target QQ name | Use fresh lab queue name; never swap type in-place |
| AMQPS handshake fail | CA/truststore, hostname, SNI | Fix trust chain; never disable hostname verification |
| Connection reset mid-test | LB idle timeout, heartbeat, memory/disk alarms | Inspect broker/client logs before tuning |

Auto-creating queues requires matching `configure` permissions; using `--predeclared` on existing queues avoids needing extra `configure` scope. Never grant cluster-wide admin rights just to run a lab queue test.

### 20.2. PerfTest Reports "sent 200/s" Yet RabbitMQ ACKs Only 40/s

Check in order:

1. Verify whether `sent` counts **attempted** or confirmed publishes; inspect confirms/NACKs/returns.
2. Confirm PromQL `vhost/queue/cluster` labels match **PerfTest's exact queue**.
3. Check `ready` and `unacked`; rising `ready` means consumers or the broker delivery path cannot keep pace.
4. Check consumer logs/GC and `--consumer-latency`/`--consumer-rate`; accidental caps throttle ACKs.
5. Check disk/memory alarms, TCP `blocked` events, and quorum member health.
6. Check for competing consumers on the lab queue or non-manual ACK modes hitting a different metric family.
7. If measurements conflict, mark the run `INCONCLUSIVE` and fix instrumentation before tuning.

### 20.3. PromQL Query Returns "No data"

Never assume the queue is empty. Inspect:

~~~bash
curl -fsS http://127.0.0.1:15692/metrics
curl -G --fail --silent --show-error \
  http://127.0.0.1:15692/metrics/detailed \
  --data-urlencode "family=queue_coarse_metrics" \
  --data-urlencode "vhost=/benchmark"
~~~

Verify:

- Prometheus targets show `UP=1` with correct IP/port/`metrics_path`.
- `family=queue_coarse_metrics` is included in scrape params.
- Vhost/queue regexes and URL encoding match.
- The queue actually exists on the scraped node.
- Series use `rabbitmq_detailed_*` vs. `rabbitmq_*`.
- The query time range covers the run (queues don't emit series before creation).
- Multi-node scrape configs scrape all nodes with clean label filters.

**Never slap `or vector(0)` onto absent metrics in an A/B report** before verifying why data is missing—that turns "blind monitoring" into "the broker looks fine".

### 20.4. P99 Latency Rises While ACK Rate Remains Stable

Possible causes:

- Queuing delay spiked during a burst and drained before run end.
- P99 JVM GC pauses or DB lock/connection-pool waits.
- Confirms are generally fast, yet tail spikes hit network/disk jitter.
- Quantiles computed over too few samples or coarse histogram buckets.
- Clock skew between producer/consumer producing fake E2E numbers.
- Redeliveries/lost ACKs caused repeat processing; histograms omit uncompleted events.

Break down windows (before/during/after bursts) with annotations and sample counts. **Never average P99 values across runs** as if percentiles add linearly; aggregate histogram bucket counts properly and recompute `histogram_quantile`.

### 20.5. Backlog Does Not Shrink Even After Adding Consumers

Ask:

1. Did `μ_business` increase? If not, suspect DB or app bottlenecks.
2. Did `unacked` hit `N × P`?
3. What are DB pool/CPU/lock waits and downstream API latencies doing?
4. Is a requeue loop driving high `deliver/s` with near-zero unique completions?
5. Is Single Active Consumer enabled on the quorum queue?
6. Does the queue still have majority, a healthy leader, and free disk headroom?
7. Is incoming traffic still exceeding effective goodput?

If ingress exceeds business throughput, throttle/cap upstream or relieve the real bottleneck; adding more consumers cannot force a saturated database to commit faster.

## 21. Self-Assessment Questions

1. In RabbitMQ, how do `publish attempt`, publisher confirm, delivery, ACK, and durable business completion differ?
2. Why might PerfTest achieve 10,000 ACK/s while a real app commits only 500 events/s?
3. Why does `messages_ready=0` not prove the queue has finished processing everything?
4. Is `rabbitmq_detailed_queue_messages_acked_total` a counter or a gauge? Which PromQL function should you wrap it in?
5. When calling `/metrics/detailed`, why must you specify the right `family` parameters?
6. When scraping a 3-node RabbitMQ cluster, may every metric simply be `sum()`med across all three nodes?
7. `basic.qos(0)` sets unlimited prefetch; when is that dangerous?
8. With 4 consumers × prefetch 250, roughly how many messages can be unacked at most?
9. Why can raising prefetch to 200 worsen P99 latency even if throughput stays flat?
10. Why can `--auto-ack` never serve as an equal comparison against a manual-ACK baseline?
11. Does `--confirm 100` group 100 messages into a single AMQP transaction?
12. On a publisher confirm timeout, why must you never mint a fresh `eventId` when retrying the same business event?
13. If offered load is 200/s while ACK rate is only 180/s for 120 seconds, how much does the backlog grow (simplified)?
14. Why must you check per-node quorum disk/leader/members rather than cluster-average CPU?
15. Can a quorum queue on a single Docker node prove HA behavior for a 3-member quorum queue?
16. Given a 60,000-message backlog, 800/s business commits, and 500/s new ingress, what is the theoretical drain time?
17. Why does PerfTest's P99 latency differ from a Spring/DB app's E2E P99 latency?
18. When producers and consumers run on separate hosts, how must timestamps be handled?
19. Why can graphing only success histograms without tracking outstanding/failures produce a falsely green dashboard?
20. How does Spring `AcknowledgeMode.AUTO` differ from AMQP protocol auto-ACK?
21. If a listener returns before DB commit completes, how does a data-loss risk arise?
22. Why might a DB unique constraint alone be insufficient to stop duplicate emails or payments?
23. Why does putting `eventId` in a Prometheus label cause cardinality trouble?
24. When P99 climbs alongside disk IOPS, what other checks confirm a disk bottleneck?
25. Why must every throughput tuning report document trade-offs on memory, pending confirms, and crash recovery?
26. Should you lock in a configuration based on a single fastest run? Why or why not?
27. Why is benchmarking before and after a RabbitMQ upgrade not a single-variable A/B test?
28. Which resource-pressure signals require immediately aborting a load test?
29. When publisher confirm is ACKed alongside a mandatory return, did the message enter the intended queue?
30. What evidence is required before promoting a new `prefetch` value to production?

## 22. Official Reference Documentation

- [RabbitMQ PerfTest — Documentation](https://perftest.rabbitmq.com/): flags `--producers`, `--consumers`, `--quorum-queue`, `--queue`, `--flag persistent`, `--qos`, `--confirm`, `--size`, `--rate`, `-z`, `--variable-rate`, `--consumer-latency`, and PerfTest's Prometheus exporter.
- [RabbitMQ — Monitoring with Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus): `rabbitmq_prometheus`, `/metrics`/`/metrics/detailed`, queue/node metric families, Prometheus labels, and official Grafana dashboards.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): queue depth, consumer capacity, node resources, rates, and monitoring principles.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): per-consumer `basic.qos`, zero prefetch, and release-specific global QoS semantics.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): manual ACK, publisher confirms, redelivery, prefetch, and data-safety boundaries.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): mandatory returns, persistent publishing, confirms, blocked connections, and backpressure.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): Raft members, majority, disk/performance, prefetch, delivery limits, and at-least-once dead-lettering.
- [RabbitMQ — Performance Tuning](https://www.rabbitmq.com/docs/performance): CPU, disks, network, queue counts, and workload trade-offs.
- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms): flow control/resource limits and data safety under exhaustion.
- [RabbitMQ — Free Disk Space Alarms](https://www.rabbitmq.com/docs/disk-alarms): disk low watermarks and capacity planning.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): at-least-once, unknown publisher confirm outcomes, idempotency, and recovery.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): channels, confirms, consumer ACKs, connection recovery, and concurrency.
- [Spring Boot — AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): version-specific Spring Boot AMQP 0-9-1 starters and `spring.rabbitmq.*` config.
- [Spring AMQP — AmqpTemplate/RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): correlated confirms, mandatory returns, `CorrelationData`, and unknown outcome handling.
- [Spring AMQP — Asynchronous Consumers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): listener containers, ACK modes, prefetch/concurrency, and transactions.
- [Spring AMQP — Micrometer Observation](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/micrometer-observation.html): RabbitTemplate/listener observations, timers, and low-cardinality tags.
- [Spring AMQP — Micrometer Integration](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/micrometer.html): legacy listener timers and Prometheus export.
- [Micrometer — Concepts](https://docs.micrometer.io/micrometer/reference/concepts.html): counters, timers, histogram percentiles, and tags.
- [Prometheus — Querying](https://prometheus.io/docs/prometheus/latest/querying/basics/): `rate`, counters, sample windows, and no-data semantics.
- [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): `histogram_quantile` and aggregating histogram buckets properly.

> **Key takeaway:** load testing is not a "highest messages/s" contest. The proper loop is **isolate lab queue → keep publisher confirms and manual consumer ACKs → apply bounded offered load → measure Ready/Unacked/ACK/Redelivery alongside disk/IO/P99 → change one knob → repeat and compare → keep changes only when business goodput, latency, headroom, and data integrity all pass**. For RabbitMQ quorum queues, always verify actual membership/majority and never pass single-node benchmarks off as a three-replica cluster. Whenever metrics are missing or durable business commits remain unverified, the verdict is **INCONCLUSIVE**, never PASS.
