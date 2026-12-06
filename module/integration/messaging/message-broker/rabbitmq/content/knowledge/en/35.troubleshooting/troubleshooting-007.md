# High Unacknowledged Counts Due to Hung Tasks or Misconfigured Acknowledgements

> **Chapter:** Troubleshooting  
> **Scope:** RabbitMQ AMQP 0-9-1; Java Client and Spring AMQP/Spring Boot; classic queues and quorum queues; consumer acknowledgements, prefetch, retry/DLQ, monitoring, and incident runbooks. Numbers below are **illustrative assumptions**, not default configurations or SLOs for all systems.  
> **Safety principle:** Prioritize **read-only** observation. Closing connections, stopping consumers, changing policies, switching ACK modes, or deleting messages may only be done in lab environments or via approved change/incident processes.

## 1. Scenario: Low Ready Yet Slow System Processing

An `orders-worker` service consumes `orders.created` from RabbitMQ. Ten consumers are registered on queue `orders.work`, each with `prefetch = 100`. The dashboard shows:

| Metric on `orders.work` | Normal State | During Incident |
| --- | ---: | ---: |
| `messages_ready` | 20–100 | 0–30 |
| `messages_unacknowledged` | 30–80 | ~1,000 |
| `consumers` | 10 | 10 |
| Consumer ACK/s | 600 | 5 |
| Publisher publish/s | 600 | 300 |
| Business completed/s | 600 | 5 |
| Consumer processing p99 | 150 ms | > 30 s |
| Redelivery/s | 0–2 | Spikes after reconnect |

Operations sees `Ready ≈ 0` and assumes the queue backlog is cleared. A developer suggests raising `prefetch` from 100 to 1,000 so consumers pull more messages. In reality, **1,000 messages have already been delivered by the broker but remain unacknowledged**. If workers are stuck on the database, raising prefetch only pushes more messages in-flight, increasing application memory pressure and making post-failure redeliveries heavier.

**The right questions:** Who is holding those deliveries, for how long, why haven't they been ACKed, and is releasing them safe for business correctness?

Learning objectives:

1. Distinguish `Ready`, `Unacknowledged`, and total `messages`.
2. Trace queue → consumer → channel → connection → Pod/JVM → DB/API.
3. Distinguish genuinely **hung** tasks from legitimately slow processing, forgotten ACKs, wrong-channel ACKs, or intentional batched ACKs.
4. Understand `prefetch`, `basicAck`/`basicNack`/`basicReject`, `multiple`, and delivery tags.
5. Interpret `PRECONDITION_FAILED - unknown delivery tag`, consumer acknowledgement timeouts, and reconnect errors according to exact **RabbitMQ version and queue type**.
6. Troubleshoot Spring AMQP `AUTO`, `MANUAL`, `NONE`, and listeners returning `CompletableFuture`.
7. Author a remediation runbook that **never deletes business data**, enforcing idempotency and proper DLQ/retry behavior.
8. Design dashboards, alerts, reproducible labs, and incident closure criteria.

## 2. What States Does a Delivery Go Through?

When an AMQP consumer subscribes with **manual acknowledgements**, RabbitMQ tracks unacknowledged deliveries. A message transitions as follows:

```mermaid
flowchart TD
    P["Publisher"] --> X{{"Exchange: routing"}}
    X --> R[("Queue: Ready")]
    R -->|"basic.deliver (manual ack)"| U["Delivered: Unacknowledged"]
    U -->|"valid basic.ack"| A["ACKed: broker removes delivery"]
    U -->|"basic.nack/reject requeue=true"| R
    U -->|"channel/connection closed"| R
    U -->|"dead-letter eligible + requeue=false"| DLX{{"Dead-letter exchange"}}
    DLX --> DLQ[("Dead-letter queue")]
    U -. "processing hangs indefinitely" .-> U
```

**Three core counts:**

| RabbitMQ Metric | Exact Meaning | Does Not Mean |
| --- | --- | --- |
| `messages_ready` | Messages ready to be delivered to a consumer | Total unfinished messages |
| `messages_unacknowledged` | Deliveries dispatched under manual ACK where the broker **has not yet received a terminal ACK/NACK/reject** | Message is definitely burning CPU or querying DB |
| `messages` | Sum of `Ready + Unacknowledged` per queue | Count of unique business events or successes |
| `consumers` | Number of consumer subscriptions registered with the broker | Number of workers making healthy progress |
| `message_stats.ack` | Total ACKs recorded within the window/counter | Database transaction definitely committed |
| `message_stats.redeliver` | Redelivery operations | A business event executed twice |
| `consumer capacity` | Fraction of time the queue can immediately dispatch more messages | App/DB efficiency or CPU utilization |

**Two distinct AMQP modes:**

- **Manual acknowledgement:** `basic.consume(autoAck=false)`. RabbitMQ tracks each delivery until a `basicAck` or negative settlement arrives. `Unacked` reflects in-flight messages.
- **Automatic acknowledgement / no-ack:** `basic.consume(autoAck=true)`. The broker considers the message settled the instant it hits the socket; these deliveries **are not tracked in Unacked**. This is **not** a safe backlog fix when event preservation matters.

`basic.get` also accepts an `autoAck` parameter. Never equate AMQP `autoAck=true` with **Spring `acknowledge-mode=AUTO`**; Spring AUTO uses protocol acknowledgements sent by the container after the listener completes cleanly.

### 2.1. Distinguishing Backlog vs. In-Flight

```text
Queue orders.work:
  Ready                 = 20
  Unacknowledged        = 1,000
  Total messages        = 1,020

Showing only Ready=20 hides 1,000 messages
already sent to consumers but unconfirmed by the broker.
```

A delivered message **does not leave total queue depth** until settled via ACK or an equivalent outcome. Holding deliveries unacknowledged for long durations retains storage and impacts quorum queue operations.

### 2.2. Why `Unacked` Can Stay Flat While `Ready` Climbs

Once a consumer hits its prefetch cap, the broker stops pushing deliveries to it until ACKs free credits. Meanwhile, producers continue publishing, causing `Ready` to accumulate. You observe **climbing Ready paired with capped Unacked**. That typically points to a slow consumer or downstream dependency, though forgotten ACKs, batch timeouts, or broken channels produce similar shapes.

## 3. Cause Map: Received Message but Never ACKed

Separate common root causes by layer:

| Layer | Possible Root Cause | Distinguishing Signal |
| --- | --- | --- |
| Business logic | Infinite loop, deadlock, lock wait | Thread dump shows long-lived `RUNNABLE` or `BLOCKED`; zero DB commits |
| Database | Hung query, exhausted connection pool, long lock hold | High Hikari pending count, JDBC slow queries, DB lock waits |
| External service | HTTP/gRPC lacking timeouts, long synchronous retries | Threads in `WAITING`/socket read, high outbound p99 |
| Spring Listener | `AUTO` ACKs only on method return; method never returns | Long invocation timers, busy listener threads |
| Spring `MANUAL` | Missing `basicAck`/`basicNack` on some branch | Business succeeds yet ACK/s stays near 0 |
| Java client | `basicConsume(autoAck=false)` callback forgets ACK | Unacked climbs straight to prefetch |
| Async processing | Returns `Future`/`Mono` that never completes; keeps delivery held | High app in-flight count, missing timeouts |
| Wrong delivery tag/channel | ACKing old channel's tag, double ACK, wrong `multiple` | Channel closes with `PRECONDITION_FAILED`, redeliveries spike |
| Batch ACK | Large `batchSize`/`messagesPerAck`; awaiting batch/timeout | Unacked rises steadily then drops in waves |
| Prefetch | Many consumers × huge prefetch | Unacked near ceiling without proving CPU saturation |
| Client recovery | Connection dropped, heartbeat timeout, consumer cancelled | Reconnect logs, new consumers, rising redeliveries |
| Retry | Poison message endlessly requeued | High delivery/redelivery counts, low business success |
| Queue type/version | Quorum ACK timeout or delivery limit | Timeout logs, version/queue type, and policies |
| Monitoring | Summing across duplicate queues/nodes; mismatched gauge/counter scopes | CLI diverges from app metrics |

**Never judge from a single number.** For instance, `Unacked ≈ prefetch × consumers` could reflect legitimately slow processing, 10 blocked threads, or broken manual ACK logic. Always examine **processing duration and ACK rate**, not queue counts alone.

## 4. First 5–10 Minutes Triage: Gauge Severity and Isolate Scope

Follow a "least harm first" sequence:

1. Identify **cluster, node, vhost, queue name, queue type, and owner**. Never confuse same-named queues across vhosts.
2. Chart `Ready`, `Unacked`, publish/s, deliver/s, ACK/s, and redeliver/s over the **same time window**.
3. Inspect `consumer_count`, `prefetch`, `channel`, `connection`, and client IP/hostname holding unacknowledged deliveries.
4. Check business completed/s, processing p95/p99, app errors, retries, DB pool waits, JVM threads, and GC.
5. Check RabbitMQ logs for timeouts, channel exceptions, connection shutdowns, or resource alarms.
6. Assess high-value events (payments/orders), retry/DLQ state, and idempotency before interrupting any consumer.
7. If critical data is stalling, engage the incident owner and evaluate **intake throttling/backpressure** instead of deleting queues to turn dashboards green.
8. Only after isolating the root cause should you adjust capacity, fix code, drain consumers, or tweak timeouts.

### 4.1. Capture a Read-Only Snapshot

```bash
# REPLACE vhost, node, and queue with your LAB / authorized parameters.
rabbitmqctl -n rabbit@rmq-a cluster_status

rabbitmqctl -n rabbit@rmq-a list_queues -p orders \
  name type messages messages_ready messages_unacknowledged consumers

rabbitmqctl -n rabbit@rmq-a list_channels \
  name user vhost connection consumer_count \
  messages_unacknowledged prefetch_count

rabbitmqctl -n rabbit@rmq-a list_connections \
  name user vhost state peer_host peer_port channels

rabbitmqctl -n rabbit@rmq-a list_consumers -p orders
```

`list_channels`, `list_connections`, and `list_consumers` must target the RabbitMQ nodes where client connections actually terminate; you may need to query **every node**, not solely the queue leader. When many consumers/channels exist, filter by vhost, queue, user, and peer host—and never expose connection addresses or usernames on public dashboards.

**Check exit codes/errors:** A failed command due to missing CLI privileges or an offline node does not prove Unacked is zero; verify the target node and access scope before concluding.

### 4.2. Classify First Instead of Immediately Tweaking Config

```mermaid
flowchart TD
    A["High Unacked"] --> B{"Is Consumer ACK/s rising?"}
    B -->|"No or very low"| C["Find channels/consumers holding deliveries"]
    B -->|"Yes, but slow"| D["Measure processing, backlog, prefetch/batch ACK"]
    C --> E{"App thread/DB/API hung?"}
    E -->|"Yes"| F["Fix dependency, timeouts, thread/DB capacity"]
    E -->|"No"| G{"Missing MANUAL ACK or wrong channel/tag?"}
    G -->|"Yes"| H["Fix ACK path, inspect channel exceptions"]
    G -->|"No"| I["Check async futures, batching, reconnects, timeouts"]
    D --> J["Compare SLO against throughput, ACK latency, disk"]
    F --> K["Controlled remediation + verify idempotency"]
    H --> K
    I --> K
    J --> K
```

**Principle:** Never "fix" `Unacked` via `autoAck=true`, `purge_queue`, or killing every Pod before knowing which transactions are mid-flight.

## 5. Tracing Queue → Channel → Consumer → Application

Management UI typically surfaces `messages_unacknowledged` per queue, while `rabbitmqctl list_channels` exposes which **channel** holds those deliveries—bridging the broker to the JVM.

### 5.1. Illustrative Metrics Example

```text
Queue                  Ready  Unacked  Consumers
orders.work               40      600          6

Channel                 User      Unacked  Prefetch
amqp-conn-A:1          orders       100       100
amqp-conn-B:1          orders       100       100
amqp-conn-C:1          orders       100       100
amqp-conn-D:1          orders       100       100
amqp-conn-E:1          orders       100       100
amqp-conn-F:1          orders       100       100
```

When all consumers hit prefetch 100 with ACK/s near 0, **investigate the consumers first**. Still, `prefetch_count` reported per channel follows scope and broker version rules; when **multiple consumers share one channel** or RabbitMQ applies per-consumer prefetch, multiplying channel count × prefetch is **not an exact law**.

### 5.2. Ownership Trace Chain

1. Which connection user is consuming `orders.work`?
2. Which channels hold the bulk of `messages_unacknowledged`?
3. On which RabbitMQ node and `peer_host` does that connection terminate?
4. In Kubernetes, which Pod or VM maps to that IP/hostname?
5. Which listener container/consumer tag is bound to that channel?
6. What is the worker thread doing: burning CPU, waiting on DB locks, blocked on sockets, or skipping ACKs?
7. Which business event IDs have committed to DB yet remain unACKed?
8. Is a retry/redelivery loop or channel exception forcing repeated broker deliveries?

Behind Kubernetes NAT or a service mesh, `peer_host` may show a proxy or node IP rather than the Pod IP directly. Correlate client-provided connection names, app logs, traces, IP mappings, and mesh telemetry rather than identifying owners by IP alone.

### 5.3. Tagging Applications Without High Metric Cardinality

In Java Client or Spring AMQP, set meaningful **connection names** like `orders-worker-prod-a-1` (without passwords/tokens) and log stable fields: service, instance, queue, consumer tag, channel number, event ID. Correlate app traces via `eventId`, but **never put `eventId` into Prometheus labels** due to unbounded cardinality.

Management UI displays client-provided connection names to speed up consumer lookup. Keep customer payloads, private headers, auth tokens, and key material out of logs.

## 6. Measuring Accurately in Prometheus with Counters and Gauges

The RabbitMQ Prometheus Plugin offers `/metrics` (aggregated) and `/metrics/detailed` (per-object metrics). With large queue counts, filter strictly to the families you need to avoid monitoring overload.

Example local lab query:

```bash
# Keep Prometheus endpoints on a private network; do not expose port 15692 publicly.
curl --fail --silent --show-error \
  "http://127.0.0.1:15692/metrics/detailed?family=queue_coarse_metrics&family=queue_consumer_count&family=queue_delivery_metrics&vhost=orders&queue=^orders\\."
```

The `queue` parameter accepts a regex; escape/URL-encode properly for your shell and URI. `/metrics/detailed` emits only requested families. Verify exact metric names on your running RabbitMQ/Prometheus plugin version.

| Detailed Metric | Type | Interpretation |
| --- | --- | --- |
| `rabbitmq_detailed_queue_messages_ready` | Gauge | Messages awaiting delivery |
| `rabbitmq_detailed_queue_messages_unacked` | Gauge | Deliveries awaiting ACK |
| `rabbitmq_detailed_queue_messages` | Gauge | Ready + Unacked |
| `rabbitmq_detailed_queue_messages_acked_total` | Counter | Consumer ACKs recorded by broker |
| `rabbitmq_detailed_queue_messages_redelivered_total` | Counter | Redelivery operations |
| `rabbitmq_detailed_queue_messages_delivered_ack_total` | Counter | Manual-ACK deliveries dispatched |
| `rabbitmq_detailed_queue_messages_delivered_total` | Counter | No-ack deliveries dispatched |
| `rabbitmq_detailed_queue_consumers` | Gauge | Consumer registrations (exact name may depend on family/plugin) |

**Note:** Consumer count metric naming depends on the `queue_consumer_count` family; verify live series before building dashboards rather than guessing names and mistaking absent metrics for zero consumers.

### 6.1. PromQL Queries to Place Side by Side

**Per-queue Unacked:**

```promql
sum by (vhost, queue) (
  rabbitmq_detailed_queue_messages_unacked
)
```

**Per-queue Ready:**

```promql
sum by (vhost, queue) (
  rabbitmq_detailed_queue_messages_ready
)
```

**ACK/s:**

```promql
sum by (vhost, queue) (
  rate(rabbitmq_detailed_queue_messages_acked_total[5m])
)
```

**Redeliveries/s:**

```promql
sum by (vhost, queue) (
  rate(rabbitmq_detailed_queue_messages_redelivered_total[5m])
)
```

**Deliveries/s requiring ACK:**

```promql
sum by (vhost, queue) (
  rate(rabbitmq_detailed_queue_messages_delivered_ack_total[5m])
)
```

**Redelivery/ACK ratio** serves purely as a relative investigative ratio, **not** a duplicate-business probability:

```promql
sum by (vhost, queue) (
  rate(rabbitmq_detailed_queue_messages_redelivered_total[5m])
)
/
clamp_min(
  sum by (vhost, queue) (
    rate(rabbitmq_detailed_queue_messages_acked_total[5m])
  ),
  0.001
)
```

**Never run `rate(messages_unacked[5m])` and call it "ACK/s."** `Unacked` is a gauge influenced by both deliveries and ACKs; consumer ACK throughput comes strictly from the ACK counter. Also verify node-local vs. cluster-wide queue series so scraping multiple nodes doesn't **double-count**. Scrape a consistent scope and cross-check against `rabbitmqctl list_queues`.

### 6.2. Alert on Trends and Behavior, Not Single Thresholds

Illustrative **hypothetical SLOs**, not RabbitMQ defaults:

- `Unacked > 500` for 5 minutes **and** ACK/s drops below 20% of baseline.
- `Unacked` pinned near estimated `prefetch × consumers` **and** processing p99 exceeds 30s.
- `Ready` climbing steadily, low consumer capacity, end-to-end p99 > 5s.
- Redelivery/s rising alongside channel exceptions or acknowledgement timeouts.
- Outbox pending count or consumer business successes diverging from confirmed publishes and ACKs.

**Never alert solely on `Unacked > 0`**: under manual ACK, holding deliveries while working is completely normal. A healthy system with 100 workers taking 200 ms per event naturally maintains positive Unacked.

## 7. Prefetch: In-Flight Ceiling, Not Worker Concurrency

AMQP `basic.qos(prefetchCount)` limits how many unACKed deliveries the broker sends per consumer/channel under QoS rules. Unlike raw AMQP 0-9-1 specs, RabbitMQ applies **per-consumer prefetch** by default; scope changes when using `global` QoS, different queue types, or specific libraries.

### 7.1. Estimating Maximum In-Flight

Suppose:

- 8 independent consumers registered on `orders.work`.
- Each consumer uses `prefetch=50`.
- No lower global cap or special mode applies.

```text
Rough in-flight budget ≈ 8 consumers × 50 = 400 deliveries

If all 8 consumers hang on DB and never ACK:
  Unacked can climb to ~400
  Broker stops delivering to prefetch-exhausted consumers
  New arrivals accumulate in Ready.
```

**Do not treat 400 as active thread count**, nor assume it is a universal hard cap across all topologies. A single consumer might buffer 50 deliveries while executing one message at a time; channels can hold multiple consumer subscriptions, use batching, or adjust prefetch mid-stream.

`prefetch=0` requests **unlimited prefetch** at the channel layer, though queue types still impose safeguards. RabbitMQ quorum queues cap prefetch internally (documented in 4.4 at **2,000** max for consumer prefetch). Never default to `0` for large payloads or slow handlers.

### 7.2. Why Raising Prefetch Usually Fails on Hung Consumers

| Symptom | If You Raise Prefetch | Likely Outcome |
| --- | --- | --- |
| Deadlocked DB query | Broker pushes even more messages to consumers | Higher Unacked, zero extra business success |
| Saturated consumer CPU | Bigger in-flight buffer | Higher JVM heap pressure, worse GC/p99 |
| High network RTT with fast handlers | More pre-fetched work waiting locally | Throughput may improve |
| Single worker doing blocking I/O | Buffers 200 messages | One runs, 199 sit idle waiting |
| 10 MiB payload with prefetch 500 | Massive logical buffer | OOM/GC risk; cap memory aggressively |
| Quorum queue with huge Unacked | Retains Raft log/segments longer | Higher disk pressure, slower compaction |

**Proper prefetch requires measurement**, not "bigger is better." When suspecting hung tasks, check DB/API timeouts, processing/ACK rates, and thread states first.

### 7.3. Applying Little's Law Properly

In steady state over a consistent boundary:

\[
L = \lambda W
\]

where `L` is the average number of deliveries inside the chosen boundary, `λ` is average throughput, and `W` is mean time spent inside that boundary.

For example, if consumers complete **100 deliveries/s** with mean delivery-to-ACK time **0.2 s**, roughly `20` deliveries sit in-flight on average. That is not a command to immediately hardcode `prefetch=20`: variance, bursts, consumer count, and network RTT still require measurement.

**Never multiply p99 latency by peak publish rate and call it Little's Law.** Hung tasks break steady-state assumptions; outstanding deliveries grow without bound, making average-based models invalid.

## 8. Hung Tasks: Isolating Threads, DB Pools, APIs, and Deadlocks

Listeners in `AUTO` or `MANUAL` mode never ACK while business tasks remain stuck. The bottleneck often lives outside RabbitMQ.

### 8.1. Inspecting JVM Thread Dumps on Suspect Services

Once you isolate the Pod/service, collect diagnostics using authorized tools:

```bash
# READ-ONLY toward RabbitMQ; verify actual JVM PID first.
jcmd <JAVA_PID> Thread.print
jcmd <JAVA_PID> GC.heap_info

# In Kubernetes, look up exact Pod names, logs, and resource usage.
kubectl -n orders get pods -o wide
kubectl -n orders logs orders-worker-example --tail=200
kubectl -n orders top pods
```

`<JAVA_PID>` is a placeholder for the real PID. `jcmd` can add brief pauses/overhead on large JVMs; follow SRE policy. Container images in Kubernetes may lack JDK tools—capture dumps via JFR or authorized diagnostic endpoints instead of installing tools into live containers mid-incident.

Interpreting thread states:

| Java Thread State | Analysis |
| --- | --- |
| Sustained `RUNNABLE` in same method | Possible busy loop or CPU-bound code; confirm with CPU profiling, not thread state alone |
| `BLOCKED` | Waiting on monitor lock; identify lock owner and contention |
| `WAITING` / `TIMED_WAITING` | Waiting on pool, future, sleep, socket, or lock; inspect full stack trace |
| HTTP client `read` with long/no timeout | Downstream API/network stall; add timeouts and circuit breakers |
| Waiting in JDBC `getConnection` | Exhausted DB pool or connection leak |
| Database lock wait | Long transaction or DB deadlock |
| Normal idle threads yet low ACK/s | Forgotten manual ACK, batch ACK delay, or broken channel |

**A single `WAITING` thread does not prove a "deadlock."** Idle listener threads naturally wait. Cross-check active task IDs, wait durations, DB lock graphs, CPU, and throughput.

### 8.2. DB Connection Pools Are a Classic Bottleneck

Suppose 20 listener threads execute concurrently while Hikari offers only 5 connections and transactions hold locks for 10 seconds:

```text
Theoretical max DB pool service rate ≈
  5 connections / 10 seconds = 0.5 transactions/s

If producer emits 30 events/s:
  RabbitMQ deliveries saturate prefetch
  Unacked climbs and Ready keeps building.
```

This is a simplified model; real transactions vary in lock contention, CPU, and network time. Cranking concurrency to 100 can worsen **pool wait p99**. Measure `hikaricp_connections_active`, `pending`, query latencies, and DB locks from real metrics.

### 8.3. Unbounded HTTP Timeouts Prolong Unacked

```java
// Illustrative Java HttpClient principle: always enforce finite timeouts.
java.net.http.HttpClient http =
    java.net.http.HttpClient.newBuilder()
        .connectTimeout(java.time.Duration.ofSeconds(3))
        .build();

java.net.http.HttpRequest req =
    java.net.http.HttpRequest.newBuilder()
        .uri(java.net.URI.create("https://example.internal/orders"))
        .timeout(java.time.Duration.ofSeconds(8))
        .GET()
        .build();
```

This illustrates connect and per-request timeouts only. Production needs bounded retry/backoff, circuit breakers, idempotency keys, response validation, and SLO-aligned timeout budgets. If a downstream API stalls for 20 minutes, RabbitMQ cannot cure blocked I/O—the app must bound task lifetime.

### 8.4. Distinguishing Legitimately Long Work from "Hung"

A 40-minute report generator may be **running as designed**, yet still clash with a 30-minute broker acknowledgement timeout or fail to scale across thousands of concurrent jobs.

Rather than inflating consumer timeouts indefinitely, break work into shorter steps, checkpoint progress in the DB, and ACK once work is durably handed off to an appropriate job runner. If ACK truly must wait for end-to-end completion, align timeouts and prefetch with measured tail latency.

## 9. Wrong ACKs: Missing ACKs, Double ACKs, Wrong Channel, and `multiple`

The ACK protocol enforces strict invariants. A small bug leaves Unacked frozen or triggers continuous channel flapping.

### 9.1. Delivery Tags Belong to a **Channel**, Not a Queue or Connection

```text
Channel #1:
  basic.deliver(deliveryTag=42) -> orders.work
  basicAck(42, false)           -> valid on Channel #1

Channel #2:
  basicAck(42, false)           -> INVALID for Channel #1's delivery

After reconnect:
  New Channel #3, deliveryTag=1...
  Never ACK stale tag=42 from Channel #1.
```

RabbitMQ assigns monotonically increasing delivery tags per channel. ACKing an unknown tag, an unissued tag on that channel, or an **already-ACKed tag** closes the channel with:

```text
PRECONDITION_FAILED - unknown delivery tag 42
```

All **unACKed deliveries on the closed channel are requeued**, spiking delivery/redelivery counts. When this error appears, fix the ACK bug **before tuning prefetch**.

### 9.2. `multiple=true` Is Dangerous Under Concurrent Out-of-Order Work

`basicAck(tag, true)` acknowledges **every outstanding delivery tag ≤ tag** on the **same channel**, not just that single message.

```text
Outstanding on Channel X: 15, 16, 17, 18
basicAck(18, false) -> ACKs only 18
basicAck(18, true)  -> ACKs all of 15, 16, 17, 18
```

If parallel workers finish delivery 18 **before** delivery 16, `multiple=true` silently ACKs message 16 **before its DB commit**, risking data loss on crash. When the worker handling 16 later tries to ACK 16, the broker throws double ACK / `unknown delivery tag`.

**Rule:** When dispatching deliveries across multiple threads with out-of-order completion, always call `basicAck(tag, false)` individually—or use a strictly serialized/contiguous-commit ACK coordinator. RabbitMQ Java client docs warn that `multiple=true` is unsafe across multi-threaded ACKs.

### 9.3. Missing ACKs on Exceptions or Early Returns

Broken snippet:

```java
void handle(Message message, Channel channel) throws Exception {
    long tag = message.getMessageProperties().getDeliveryTag();

    if (isDuplicate(message)) {
        return; // BUG under MANUAL: leaves delivery stuck Unacked
    }

    processOrder(message);
    channel.basicAck(tag, false);
}
```

Two bugs:

- The duplicate `return` skips ACKing, leaking Unacked credits.
- If `processOrder` throws without proper NACK/error handling, settlement depends on container recovery; under manual ACK, never assume the broker auto-settles.

Fix by ensuring **one explicit terminal settlement** per delivery: ACK upon verified completion or verified idempotent duplicate, and NACK/reject/dead-letter on decided failures. Never place `basicAck` inside a `finally` block or you will ACK failed transactions.

### 9.4. Consumer ACK Protocol vs. Publisher Confirms

Both use the AMQP method name `basic.ack`, yet:

- **Consumer ACK:** client tells the broker a delivery **from broker to consumer** has been handled.
- **Publisher confirm ACK:** broker tells the client a publish **from producer to broker** satisfied queue/durability rules.

A publisher confirm does **not reduce consumer `messages_unacknowledged`**. Mistaking publisher confirm ACK/s for consumer completion confuses opposite traffic directions.

## 10. Spring AMQP: Understanding `AUTO`, `MANUAL`, and `NONE`

Spring AMQP listener containers expose three `AcknowledgeMode` options:

| Spring Mode | Actual Behavior | Common Failure Mode |
| --- | --- | --- |
| `AUTO` (usual default) | Container ACKs after listener returns cleanly; errors follow error handler/requeue config | Listener **never returns**, so container never ACKs |
| `MANUAL` | Application explicitly calls `basicAck`, `basicNack`, or `basicReject` on the receiving channel | Missing ACK, wrong channel/tag, timeouts |
| `NONE` | Enables AMQP **auto-ack/no-ack**; broker settles upon sending | No Unacked tracking for hung tasks; crash loses messages |

**Never switch `AUTO` to `NONE` to zero out Unacked** if orders or payments need at-least-once safety. That weakens durability semantics rather than improving throughput.

### 10.1. Spring AUTO Does Not "ACK After Some Time Limit"

For synchronous listeners, Spring AUTO ACKs only when the listener **finishes and returns normally** (subject to container batch/transaction semantics). If the method hangs on JDBC or timeout-less HTTP, it never returns and Unacked stays stuck.

Spring `batchSize`, `messagesPerAck`, and `ackTimeout` can delay ACKs into **batches** on supporting containers:

| Property | Essential Semantics |
| --- | --- |
| `batchSize` (SMLC) | Under AUTO, container may batch ACKs across multiple messages or until receive timeout; also shapes transaction scope |
| `messagesPerAck` (DMLC) | Coalesces multiple deliveries per ACK to cut frame traffic; holds Unacked longer |
| `ackTimeout` (DMLC) | Approximate coalescing flush timeout governed by monitor intervals—never rescues hung business tasks |
| `prefetch` | Limits unACKed deliveries; Spring may **raise prefetch** automatically to satisfy `batchSize`/`messagesPerAck` |
| `concurrency`/`max-concurrency` | Parallel consumer count per container implementation |

**SMLC** = `SimpleMessageListenerContainer`, **DMLC** = `DirectMessageListenerContainer`. Never copy properties blindly across container types assuming identical semantics. Per docs, `messagesPerAck` **does not apply** to transacted channels; verify effective container config when diagnosing.

### 10.2. Observable Baseline Configuration

```yaml
spring:
  rabbitmq:
    addresses: "rmq-a.internal.example:5671,rmq-b.internal.example:5671"
    virtual-host: orders
    ssl:
      enabled: true
    requested-heartbeat: 30s
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 20
        concurrency: 4
        max-concurrency: 8
        default-requeue-rejected: false
```

This is an observable example, **not a universal optimum**. Setting `default-requeue-rejected=false` makes unhandled listener exceptions reject **without requeue**; if the queue **lacks a DLX**, messages are dropped. Enable it only alongside verified retry/DLX/DLQ policies or explicit business tolerance for dropping errors. Production credentials must come from Secret/Vault with proper TLS certificate verification.

### 10.3. Verify the Exact Container and Bean

When listeners stop ACKing:

- Confirm whether `spring.rabbitmq.listener.simple.*` or `direct.*` is active.
- Check if a custom `SimpleRabbitListenerContainerFactory` or `DirectRabbitListenerContainerFactory` bean overrides YAML properties.
- Check `@RabbitListener(containerFactory = "...")` overrides.
- Check if code manually invokes `channel.basicAck` while in `AUTO` (causing double ACKs).
- Check `channelTransacted`/batch settings delaying ACKs longer than expected.
- Check whether the listener returns a `Future`/`Mono` that never completes.
- Check for swallowed exceptions returning normally and tricking `AUTO` into ACKing failures.

A YAML change has zero effect if overridden by a Java factory bean or if Pods haven't restarted. Inspect **effective runtime config** via authorized logs or container introspection.

## 11. Spring AUTO: Process Business Logic Then ACK, Never Early

For most services, `AUTO` is simpler and safer than `MANUAL` when listeners are synchronous with clear transaction boundaries.

### 11.1. Synchronous Timed Listener Pattern

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderAutoAckListener {
    private final OrderService service;
    private final MeterRegistry registry;

    public OrderAutoAckListener(OrderService service, MeterRegistry registry) {
        this.service = service;
        this.registry = registry;
    }

    @RabbitListener(queues = "orders.work")
    public void onOrder(String eventPayload) {
        Timer.Sample sample = Timer.start(registry);
        try {
            // Service enforces transaction and idempotency.
            service.processAndCommitIdempotently(eventPayload);
            registry.counter("app.orders.consumed",
                    "result", "success").increment();
        } catch (RuntimeException ex) {
            registry.counter("app.orders.consumed",
                    "result", "failure").increment();
            throw ex; // Do not swallow: container handles NACK/reject.
        } finally {
            sample.stop(registry.timer(
                    "app.orders.listener.processing.duration"));
        }
    }
}
```

`OrderService` is an application-implemented service whose `processAndCommitIdempotently` contract guarantees the DB transaction has **committed** before returning. When invoking a `@Transactional` proxy on a separate bean, commit normally finishes before control returns to the listener; verify the real implementation to avoid deferred/async transactions.

At the end of the listener:

- If `service` returns cleanly and no container error occurs, Spring AUTO sends the ACK.
- If `service` throws, the container applies its error handler/retry/requeue policy; never assume every exception lands in a DLQ automatically.
- If `service` hangs on HTTP/DB, the listener never returns and `Unacked` stays occupied.
- If `service` catches exceptions and **returns fake success**, the container ACKs a failed message.

### 11.2. Add Dependency Timeouts Instead of Inflating ACK Timeouts

Design budget illustration:

```text
End-to-end business SLO: 10 seconds
  DB connection wait budget: 1 second
  DB query/transaction budget: 3 seconds
  HTTP dependency timeout: 2 seconds / attempt
  Bounded attempts: max 2 (with backoff)
  Margin for listener framework, serialization, ACK

If budget exceeded:
  Detect failure/timeout explicitly
  Roll back transaction or persist retry state
  Negative acknowledge / route to DLX per policy
  Never pin Unacked indefinitely.
```

This is a **budgeting illustration**, not a rule that all call paths sum trivially; factor in concurrency, rollback time, and API quotas. An HTTP timeout alone cannot undo an already-committed DB transaction; define clean state boundaries.

## 12. Spring MANUAL: ACK Exactly **Once** After Commit

`MANUAL` fits cases requiring explicit outcome control, though it is easier to misuse. Always use the exact `Channel` passed to the listener and the **current delivery's** `deliveryTag`.

### 12.1. MANUAL Configuration with a Provisioned DLX

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 20
        concurrency: 4
```

TLS/auth/vhost settings mirror Section 10. When calling `basicNack(..., requeue=false)`, the queue **must already have a DLX and binding declared** if failed messages must be retained rather than dropped. On quorum queues, also verify delivery limit, at-least-once dead-lettering strategy, and version-specific safety rules.

### 12.2. MANUAL Listener Pattern Without ACKing in `finally`

```java
import java.io.IOException;
import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderManualAckListener {
    private final OrderService service;

    public OrderManualAckListener(OrderService service) {
        this.service = service;
    }

    @RabbitListener(queues = "orders.work")
    public void onOrder(Message message, Channel channel)
            throws IOException {
        long tag = message.getMessageProperties().getDeliveryTag();

        try {
            // processAndCommitIdempotently must commit DB before returning.
            service.processAndCommitIdempotently(message.getBody());
        } catch (RuntimeException businessFailure) {
            // Queue must configure a DLX to retain failed messages.
            // Avoid immediate requeue to prevent retry hot loops.
            channel.basicNack(tag, false, false);
            return;
        }

        // ACK only after business success, on exact channel and tag.
        channel.basicAck(tag, false);
    }
}
```

**Three argument meanings:**

- `basicAck(tag, false)`: ACKs **one** delivery tag, never a range.
- `basicNack(tag, false, false)`: NACKs **one** delivery with **no requeue**; RabbitMQ dead-letters if configured or drops otherwise.
- `multiple=false` avoids accidentally ACKing other deliveries still running.

**Snippet limitations:** All `RuntimeException`s are NACKed without requeue; production code must separate *transient vs. permanent* failures, add bounded retry/backoff/quotas, poison isolation, idempotency, and verified DLX routing. If `basicAck` or `basicNack` throws `IOException` on a broken channel, **it is unknown whether the broker received the settlement**. Let container recovery restore connections, reconcile by event ID, accept redelivery, and never reuse an old delivery tag on a new channel.

### 12.3. Outcome Table per Branch

| Listener Branch | Desired Action | Risk |
| --- | --- | --- |
| Business commit succeeds | `basicAck(tag, false)` | Connection loss right after commit triggers redelivery |
| Inbox verifies duplicate event | ACK new delivery after verifying persisted state | Do not `return` without ACKing |
| Permanent/schema failure | NACK/reject `requeue=false` → configured DLQ | Missing DLX drops the message |
| Transient DB/API failure | Bounded retry with backoff or DLX retry topology | Infinite immediate requeue causes hot loop |
| Channel closed / ACK failed | Log correlation info, let recovery run | Never ACK stale delivery tag on new channel |
| Task cancelled on timeout | Roll back/clean up, settle per policy | Never ACK when side-effect state is unverified |
| ACK sent then another callback ACKs | Maintain single ACK lifecycle owner | Double ACK closes channel |

**Never combine Spring AUTO with manual `channel.basicAck` in code.** Keep factory settings, annotations, and deployments aligned, and test channel errors, redeliveries, and business deduplication.

## 13. Consumer Acknowledgement Timeout: Distinguishing RabbitMQ 4.2 vs. 4.3+

RabbitMQ enforces `consumer_timeout` to stop consumers from holding deliveries unACKed forever. However, **both scope and timeout behavior changed across versions**.

### 13.1. Critical Version Differences

| RabbitMQ Branch | Delivery Acknowledgement Timeout Scope | On Expiration |
| --- | --- | --- |
| `4.2.x` and older | Enforced across consumers/queues including classic and quorum per version behavior | AMQP 0-9-1 channel may close with `PRECONDITION_FAILED`, requeuing unacked |
| **`4.3+` (including `4.4`)** | **Enforced only on quorum queues** | Timed-out delivery returns to queue; AMQP 0-9-1 consumer is **cancelled if client supports cancel notifications**, else channel closes with `PRECONDITION_FAILED` |
| AMQP 1.0 / MQTT in `4.3+` | Protocol-specific outcomes | AMQP 1.0 `released`, MQTT subscription terminated; AMQP 0-9-1 channel model does not apply verbatim |

Source: versioned *RabbitMQ Consumers* documentation. **Never apply the outdated rule "every classic queue automatically drops unacked after 30 minutes" to RabbitMQ 4.4.**

RabbitMQ 4.4 currently documents a **30-minute (1,800,000 ms)** default for supported queues. It is not a safe Java task cancellation mechanism; application threads may keep executing even after the broker cancels the subscription and redelivers to another consumer.

### 13.2. What Problems Does the Timeout Prevent?

On quorum queues, holding deliveries unACKed indefinitely keeps Raft log/durable state pinned, delaying compaction and inflating disk usage. The broker timeout acts as a **safety guardrail**, never a replacement for:

- Application deadlines and DB transaction/query timeouts.
- HTTP/gRPC timeouts and bounded retries.
- Graceful cancellation, idempotency, and transactions.
- Message age and consumer ACK latency monitoring.
- DLX/DLQ or dedicated long-running job workflows.

### 13.3. Intentional Configuration Examples (Lab)

```ini
# rabbitmq.conf — change ONLY after evaluating SLOs, version, and queue type.
# Documented 30-minute default:
consumer_timeout = 1800000
```

If a legitimate workflow needs 1 hour on **one quorum queue**, apply a scoped policy where supported by your version:

```bash
# MUTATES BROKER: lab / approved change ONLY.
rabbitmqctl set_policy -p orders orders_consumer_timeout \
  '^orders\.work$' '{"consumer-timeout":3600000}' \
  --apply-to quorum_queues
```

This scopes strictly to `orders.work` rather than lengthening timeouts globally. Always verify regexes, priorities, effective policies, and RabbitMQ versions. Queue argument `x-consumer-timeout` can also be supplied at declare time, though hardcoded `x-arguments` are harder to adjust than policies.

**Never disable timeouts globally to hide hung tasks.** For jobs legitimately exceeding 30 minutes, redesign with checkpoints/job handoffs, or configure queue-scoped timeouts with business owner sign-off and extra disk/retention budget.

### 13.4. Logs and Application Reaction

Older RabbitMQ versions typically log:

```text
PRECONDITION_FAILED - delivery acknowledgement on channel ... timed out
Consumer ... has timed out waiting for a consumer acknowledgement
```

On RabbitMQ 4.3+ with AMQP 0-9-1 clients supporting consumer cancellation notifications, a **consumer cancel** may fire instead of a channel exception. Therefore:

1. Record the **exact RabbitMQ version** and `queue type`.
2. Inspect broker logs, cancel events, channel exceptions, and client library logs.
3. Check whether the delivery returned to the queue and another consumer picked it up.
4. Use `eventId`/inbox tables to verify zero **double business effects**.
5. Raise timeouts only when valid job durations exceed defaults and monitoring is in place.

If a Java task keeps running post-cancel, it can commit to the DB **concurrently** with the worker handling the redelivery—making business idempotency and lease/cancellation semantics essential.

## 14. Asynchronous Listeners: Incomplete Futures/Monos Inflate Unacked

Listeners returning `CompletableFuture<?>` or Reactor `Mono<?>` execute asynchronously. Spring AMQP supports deferring ACK/NACK **until the async result completes** rather than ACKing upon method return.

### 14.1. Anti-Pattern: Returning a Future That Never Completes

```java
@RabbitListener(queues = "orders.work")
public java.util.concurrent.CompletableFuture<Void> onMessage(String payload) {
    return new java.util.concurrent.CompletableFuture<>();
    // Nobody calls complete() or completeExceptionally() -> stays Unacked forever.
}
```

In real systems, Futures also stall on full executor queues, deadlocks, or unresponsive HTTP dependencies—producing the deceptive "listener returned quickly yet Unacked keeps growing" signature that bypasses method-body timers.

### 14.2. Pattern Where the Container Settles Upon Completion

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class AsyncOrderListener {
    private final AsyncOrderService service;

    public AsyncOrderListener(AsyncOrderService service) {
        this.service = service;
    }

    @RabbitListener(queues = "orders.work")
    public CompletableFuture<Void> onMessage(String payload) {
        try {
            // Future completes ONLY after business effects commit.
            // Spring AMQP container ACKs/NACKs based on Future outcome.
            return service.processAndCommitIdempotentlyAsync(payload)
                    .orTimeout(30, TimeUnit.SECONDS);
        } catch (RuntimeException startupFailure) {
            // Never let exceptions before Future creation leave ACK state ambiguous.
            return CompletableFuture.failedFuture(startupFailure);
        }
    }
}
```

`AsyncOrderService` is application-defined. `orTimeout` fails the Future after the deadline, **but does not automatically abort background execution**. If stale background work commits later, another delivery may execute concurrently—requiring cancellation logic, leases, and idempotency.

**Per Spring AMQP docs:** Async-returning listeners must run under `AcknowledgeMode.MANUAL` so the container never ACKs before async completion; newer Spring AMQP versions switch to MANUAL automatically when detecting async return types, though you should confirm your effective factory and version. Notice this snippet **never calls** `channel.basicAck` manually—the container handles settlement from the Future. Never share ACK ownership between application code and container.

### 14.3. Guardrails for Async In-Flight Budgets

| Guardrail | Why |
| --- | --- |
| Bounded executor queue | Avoid accepting 10,000 unrunnable Futures |
| Concurrency semaphore | Cap concurrent DB/API calls |
| Timeout on both Future and dependencies | Prevent infinite waits or dangling tasks |
| Executor metrics | Track active, queued, and rejected tasks |
| Idempotency key | Block duplicate commits after timeout/redelivery |
| Cancellation/leases | Prevent two workers mutating the same business key forever |
| Clear retry/DLQ path | Avoid requeue loops on repeated Future failures |

Kotlin `suspend` coroutines or Reactor listeners follow the same **settle on terminal async outcome** principle, though exact wiring and error propagation depend on Spring versions—verify container logs rather than guessing from method signatures.

## 15. Raw Java Client: Proper Manual ACK Placement

The raw Java Client never sends manual ACKs automatically when callbacks finish. Under `autoAck=false`, the callback owns settlement.

### 15.1. Structurally Safe Java Client Pattern (Code Blueprint)

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;
import java.nio.charset.StandardCharsets;

public final class OrdersConsumerBootstrap {
    public static void start(OrderService service) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        // Load from Secret/Vault; never hardcode credentials in Git.
        factory.setUri(System.getenv("RABBITMQ_AMQP_URI"));

        Connection connection = factory.newConnection();
        Channel channel = connection.createChannel();
        channel.basicQos(20); // Bound consumer in-flight deliveries.

        DeliverCallback callback = (consumerTag, delivery) -> {
            long tag = delivery.getEnvelope().getDeliveryTag();
            String payload = new String(delivery.getBody(),
                    StandardCharsets.UTF_8);

            try {
                service.processAndCommitIdempotently(payload);
            } catch (RuntimeException businessFailure) {
                // Queue requires a DLX if failures must be retained.
                channel.basicReject(tag, false);
                return;
            }

            // ACK only after commit, on the exact receiving channel.
            channel.basicAck(tag, false);
        };

        channel.basicConsume(
                "orders.work",
                false, // AMQP manual ACK, not no-ack.
                callback,
                consumerTag -> {
                    // Log cancellation and trigger restart/recovery logic.
                });

        // Application must manage connection/channel shutdown cleanly.
    }
}
```

This is a starter blueprint, **not production-ready**: `OrderService` must be implemented, and it omits full TLS trust/hostname verification, shutdown draining, bounded retries, DLQ topology, connection recovery, and metrics. Because `factory.setUri` may carry credentials in env vars, safeguard process environments/logs and use `amqps://...` with verified trust in production.

### 15.2. Thread Safety and `multiple`

Java Client dispatches callbacks via an executor. When multiple deliveries execute concurrently on one channel, completion order diverges from delivery order; RabbitMQ Java Client docs advise **against calling `multiple=true` from worker threads**, as it invites premature ACKs and double ACKs.

Never share a single `Channel` indiscriminately across producer and consumer threads. Enforce clear ownership or rely on Spring's listener container and caching infrastructure.

### 15.3. Does Automatic Recovery Preserve Delivery Tags?

With Java Client **automatic recovery** enabled, the library tracks delivery tags across reconnects and can **suppress ACKs for stale tags** to prevent channel exceptions. However:

- That does not mean the broker received the old ACK.
- It does not prevent redelivery.
- It never replaces idempotency or transactions.
- You should not mix Java Client automatic recovery with Spring AMQP's recovery lifecycle.

**Protocol invariant:** delivery tags belong strictly to one broker channel instance and can never be reused. Never rely on automatic recovery as a business-state recovery mechanism.

## 16. Intervening on High Unacked: Save Data Before Saving Charts

Once hung tasks or ACK bugs are isolated, choose actions based on **business transaction certainty**.

### 16.1. Safe Intervention Order

1. **Freeze unrelated changes:** Stop tweaking prefetch, scaling blindly, or flipping ACK modes without proof.
2. **Protect incoming workload:** If ingress outpaces recovery, apply producer rate limits/backpressure or retain events in an outbox. Never halt publishers carelessly if events lack durable staging.
3. **Restore dependencies first:** Clear DB locks/pools, HTTP timeouts, or API outages. Once workers resume progressing, Unacked drains naturally via ACKs.
4. **Fix ACK paths:** Under manual mode, ensure every path settles, align code with container config, and deploy cleanly.
5. **Assess in-flight work:** Did tasks commit DB? Are transactions still open? Does an idempotent inbox/unique constraint guard duplicates?
6. **Stop/restart stuck consumers intentionally** if progress is impossible. Closing channels/connections requeues unACKed items—plan for redeliveries.
7. **Inspect DLQ and retry policies** before traffic resumes so poison messages don't spark loops or drop silently due to a missing DLX.
8. **Re-measure** Ready, Unacked, ACK/s, business success/s, p99, redeliveries, DB errors, and disk/memory.
9. **Reconcile `eventId`s** to identify redeliveries, duplicates, or incomplete commits.
10. **Close the incident** only once SLOs and data stabilize—never solely because Unacked dropped from 1,000 to 0.

### 16.2. When May You Close a Connection or Consumer?

Closing a channel/connection **forces all unconfirmed manual-ACK deliveries back into Ready**. While useful for handing work to healthy consumers, it is dangerous when:

- The stale consumer is still executing a DB transaction without cancellation/fencing.
- Events committed to the DB while their ACKs didn't reach the broker.
- Other consumers share the same channel and get swept into mass redelivery.
- A quorum queue enforces delivery limits/poison policies where repeated crashes push messages to DLQ or drop them.
- The DLQ is unready or workloads lack idempotency.

**Verify in-flight transaction states and deduplication/cancellation plans first.** Never treat `close_connection` or `DELETE /api/connections` as a routine "Unacked cleanup" button; it is a disruptive action requiring approval.

### 16.3. Actions to Strictly Avoid

| Hasty Action | Why It Is Dangerous | Better Alternative |
| --- | --- | --- |
| `rabbitmqctl purge_queue` | Deletes **Ready** messages without touching Unacked root causes | Trace consumers/channels and fix ACK/dependency issues |
| Enabling AMQP `autoAck=true` | Drops Unacked protection; crashes lose deliveries | ACK post-commit with idempotency |
| Raising prefetch from 100 to 10,000 | Buffers more unprocessed work, spiking memory/GC and redelivery blast radius | Measure and fix bottleneck first |
| Restarting all Pods at once | Sparks mass Unacked redeliveries and retry storms | Rolling restart in batches with backpressure and monitoring |
| ACKing inside `finally` | ACKs failed business work | Explicit settlement tied to transaction outcome |
| Infinite `NACK(requeue=true)` | Hot delivery/redelivery loop burning CPU | Backoff, bounded retries, DLQ |
| Purging DLQs to "stay clean" | Destroys failure evidence and critical events | Investigate and replay by `eventId` |
| Disabling consumer timeout globally | Lets stalled deliveries pin disk/logs forever | App timeouts/checkpoints, or scoped policy if justified |
| ACKing old tags post-reconnect | Wrong channel/tag or silently ignored by recovery | ACK new delivery with idempotent handling |
| Using `multiple=true` in parallel workers | ACKs unfinished tasks prematurely | `multiple=false`, single ACK ownership |
| Watching only `Ready=0` | Misses stuck Unacked and business failures | Chart Ready + Unacked + ACK/s + business success |

### 16.4. What Proves Remediation Succeeded?

- Consumer ACK/s climbs in lockstep with business success/s.
- `Unacked` settles to a healthy **throughput × processing duration** steady state—not necessarily 0.
- `Ready` stops growing uncontrollably and drains under normal incoming traffic.
- Zero `unknown delivery tag` channel errors or abnormal ACK timeouts.
- Any transient reconnect redeliveries subside quickly with zero duplicate business effects verified.
- DB pool waits and HTTP stalls clear; p95/p99 latency meets SLO.
- Zero memory/disk alarms or lost quorum availability.
- Root cause, change diff, run ID, and recurrence prevention are documented.

## 17. Classic, Quorum, and Stream: Never Apply Identical Assumptions

ACK timeouts and poison-message behavior depend on **RabbitMQ version, queue type, and protocol**. Record all three whenever investigating Unacked.

| Topic | Classic Queue | Quorum Queue | Stream |
| --- | --- | --- | --- |
| AMQP 0-9-1 Manual ACK | Yes; per delivery/channel | Yes; unacked retains queue log | Stream protocol uses offsets/replay rather than AMQP queue semantics |
| Prefetch | Caps in-flight deliveries | Enforces protective cap (RabbitMQ 4.4 notes 2,000 max) | Protocol/client-dependent flow control |
| ACK timeout from `4.3+` | Not enforced per 4.3+ docs | Enforced, 30 min default | Quorum AMQP-queue rule does not apply |
| Poison handling | Retry/DLX via policies and app logic | `delivery-limit` and failed-delivery counting | Retention/replay and offset semantics |
| Channel close with pending manual ACK | Redelivery/requeue | Redelivery/requeue (counts against delivery limit where applicable) | Consumer offset tracking |
| Duplicate safety | Idempotent consumer | Idempotent consumer | Idempotent consumer per business rules |

### 17.1. Crucial Behavior Change Starting in RabbitMQ 4.3

Quorum queues default to `delivery-limit=20` since RabbitMQ **4.0**. Before 4.3, requeuing via `basic.nack` could increment the delivery counter, whereas from **4.3 onward**:

- `x-acquired-count` tracks total times a message was acquired/delivered.
- `x-delivery-count` tracks deliveries considered **failed**.
- `basic.nack(..., requeue=true)` **does not increment `x-delivery-count`**, letting poison messages loop endlessly on NACK/requeue without hitting the limit.
- `basic.reject(..., requeue=true)` counts as a failed delivery.
- Client crashes/connection losses increment `delivery-count`; consumer ACK timeouts **do not** count as failed deliveries in RabbitMQ 4.3+ tables.
- Exceeding the delivery limit drops or dead-letters messages if a valid DLX exists; inspect the DLQ.

**Impact on Unacked:** Never rely on "20 NACKs automatically send to DLQ" on RabbitMQ 4.3+. Implement bounded retries, backoff, and error classification in consumers, or version-supported delayed retries. Inspect both `x-acquired-count` and `x-delivery-count` per your version.

### 17.2. Caution During Upgrades

Upgrading RabbitMQ from 4.2 to 4.3/4.4 alters `delivery-limit` and `consumer_timeout` behavior even when Java code stays untouched, shifting Unacked/redelivery graphs. Read release notes, check queue types and effective policies, and add integration tests for `basic.nack`, `basic.reject`, timeouts, and DLXs.

## 18. Six Canonical Cases: Same High Unacked, Different Fixes

### Case A — Spring AUTO Hung on Database

**Symptoms:** 12 consumers × prefetch 50; Unacked ≈ 600, Ready climbing. Hikari pending=80, DB query p99 > 30s, app completes < 10/s, broker memory healthy.

**Hypothesis:** Listeners wait indefinitely on DB without returning, blocking Spring AUTO ACKs; bottleneck is downstream, not RabbitMQ.

**Test:** Match thread dumps to DB lock waits, check active/pending pools, and run a **lab** test stubbing the DB under equal load. Rising ACK/s confirms the hypothesis.

**Fix:** Tune queries/transactions, enforce timeouts, cap concurrency, and add upstream backpressure. **Never raise prefetch** to mask hung work.

### Case B — Spring MANUAL Forgets ACK on Duplicate Path

**Symptoms:** Code runs `if (inbox.exists(eventId)) return;`, Unacked hits prefetch, business DB shows unique event IDs, yet ACK/s stays low.

**Hypothesis:** The duplicate branch returns without ACKing—an application control-flow bug.

**Fix:** After confirming the inbox row committed, ACK the **current delivery tag** before returning. Test new events, duplicates, permanent failures, transient failures, and disconnects.

**Never fix by:** Switching to `no-ack`, which sacrifices crash safety.

### Case C — Double ACK Under Multithreading

**Symptoms:** Java consumer dispatches work to a thread pool and calls `basicAck(tag, true)`. Logs spam `PRECONDITION_FAILED - unknown delivery tag`, channels flap, and redeliveries jump.

**Hypothesis:** `multiple=true` prematurely ACKs incomplete deliveries; sibling threads then double-ACK already settled tags.

**Fix:** Call `basicAck(tag, false)` on the right channel or serialize ACKs via a contiguous-commit owner. Test out-of-order completions before rollout.

### Case D — Quorum Queue 4.4 with a Valid 45-Minute Job

**Symptoms:** Default consumer timeout is 30 minutes while a reporting job runs 45 minutes. The broker cancels the consumer and requeues the message while the old worker keeps running the DB job.

**Hypothesis:** Legitimate duration exceeds ACK timeout, and broker cancellation does not abort running Java threads.

**Fix:** Refactor into durable checkpoints/jobs instead of holding deliveries for dozens of minutes. If truly required, scope a `consumer-timeout` policy strictly to that quorum queue, monitor disk growth, and enforce idempotency/leases to block concurrent duplicate writes.

### Case E — Async Future Never Completes

**Symptoms:** `@RabbitListener` returns Futures quickly yet Unacked climbs, executor queues grow, completion rate ≈ 0, and method-body latency looks tiny.

**Hypothesis:** Spring awaits async completion before ACKing/NACKing; the completion callback hangs or never fires.

**Fix:** Bound executor queues, add timeouts on both Futures and downstream calls, propagate completion/failure cleanly, enforce idempotent transactions, and never ACK early when constructing the Future.

### Case F — NACK Hot Loop on Quorum Queue 4.4

**Symptoms:** `redeliver/s` ≫ `publish/s`, low business success, `basicNack(tag, false, true)` repeats on the same event ID. Delivery-limit never pushes the poison payload to DLQ.

**Hypothesis:** Since 4.3, `basic.nack` requeues don't increment `delivery-count`, so the loop never trips the ceiling.

**Fix:** Add circuit breakers, bounded retry/backoff, DLQ routing, or supported delayed retries. Use `basic.reject`/failed-delivery semantics properly alongside producer/consumer idempotency instead of relying solely on default delivery limits.

## 19. Diagnostic Runbook and Incident Closure Criteria

```mermaid
flowchart TD
    START["High Unacked or prefetch saturated"] --> SCOPE["Identify cluster/vhost/queue/type/version"]
    SCOPE --> METRICS["Compare Ready, Unacked, ACK/s, Redeliver/s, business success"]
    METRICS --> OWNER["Map channel/connection to Pod/JVM"]
    OWNER --> PROTO{"Channel exception unknown-tag?"}
    PROTO -->|"Yes"| ACK["Check MANUAL ACK, double ACK, channel, multiple"]
    PROTO -->|"No"| TIME{"Timeout or cancel notification?"}
    TIME -->|"Yes"| VER["Check RabbitMQ version, quorum, consumer_timeout"]
    TIME -->|"No"| TASK{"DB/API/Future/thread hung?"}
    TASK -->|"Yes"| APP["Fix dependency, deadlines, executor, DB pool"]
    TASK -->|"No"| CONFIG["Check batching, prefetch, listener mode, return branches"]
    ACK --> SAFE["Verify idempotency and recovery plan"]
    VER --> SAFE
    APP --> SAFE
    CONFIG --> SAFE
    SAFE --> TEST["Measure ACK/s, business success, redelivery, p99, DLQ"]
    TEST --> GO{"SLOs and event reconciliation PASS?"}
    GO -->|"No"| SCOPE
    GO -->|"Yes"| CLOSE["RCA + recurrence prevention"]
```

### 19.1. Evidence-Driven Workflow

| Stage | Action | Evidence | Gate |
| --- | --- | --- | --- |
| 0–5 min | Identify owner, vhost, queue type, impact | Ready/Unacked/ACK/s/consumers | Confirmed right queue/vhost |
| 5–10 min | Locate channels holding deliveries | `list_channels`, `list_consumers`, connection peer | Verified owner/permissions |
| 10–20 min | Measure JVM/DB/API/Future and channel errors | Thread dumps, Hikari pool, stacks, timeout logs | Falsifiable root cause |
| Intervene | Fix dependency/ACK/async or controlled consumer restart | Change ID, DLQ/retry/idempotency | No unapproved data-loss risk |
| Verify | Monitor Ready, Unacked, ACK, p99, business success | Same-window metrics and event IDs | SLO, RPO, zero duplicates met |
| Close | Record RCA, tests, action owners | Logs, metrics, patch, runbook | No sustained Unacked growth |

### 19.2. Sample Read-Only Investigation Session

```bash
rabbitmqctl -n rabbit@rmq-a list_queues -p orders \
  name type messages_ready messages_unacknowledged consumers

rabbitmqctl -n rabbit@rmq-a list_channels \
  name user vhost connection consumer_count messages_unacknowledged prefetch_count

rabbitmqctl -n rabbit@rmq-a list_consumers -p orders

rabbitmqctl -n rabbit@rmq-a list_connections \
  name user vhost state peer_host peer_port channels

# Only then inspect the exact Pod/host/DB; do not close channels at this stage.
```

**Never declare "RabbitMQ is overloaded" solely from high Unacked.** If the broker has headroom while apps stall on DB locks, fix the DB/application. If Unacked normalizes after fixing one issue yet processing p99 still misses SLO, keep tracing the next bottleneck.

### 19.3. Incident Closure Criteria

1. Successful business transactions/s match demand—not merely ACK/s.
2. `Unacked` drops to a **normal in-flight level** for the workload, not necessarily 0.
3. `Ready` stays stable or drains steadily with positive net throughput.
4. Zero `unknown delivery tag` errors, abnormal consumer timeouts, or retry hot loops.
5. Zero permanent event loss outside RPO; duplicate side effects blocked by inbox/idempotency.
6. DLQ depth, pending outbox, and memory/disk stay within budget.
7. RCA documents root cause, verification tests, applied changes, rollback plan, and owner.

## 20. Eight Hands-On Exercises to Reproduce and Fix High Unacked

> **Lab rules:** Execute strictly against **isolated lab** RabbitMQ instances/vhosts/queues you own. Never hold deliveries for 30 minutes, run NACK loops, drop connections, kill consumers, or mutate policies on production or shared clusters. All labs should ACK post-transaction using sandboxed DBs and event ID reconciliation.

### Lab A — Distinguishing Ready and Unacked

1. Create lab queue `lab.orders.work` and a Java consumer using `basicConsume(autoAck=false)`, `prefetch=5`.
2. Publish 12 messages with unique `eventId`s.
3. Hold five deliveries unACKed for a **short, bounded time**.
4. Read `messages_ready`, `messages_unacknowledged`, and `messages`.
5. ACK those five deliveries sequentially and watch the broker dispatch the rest.
6. Explain why Ready can look low while total business work remains incomplete.

**Pass:** Timestamped table where `Ready + Unacked` equals `messages` in the same snapshot, distinguishing consumer ACKs from publisher confirms.

### Lab B — Missing ACK on a MANUAL Branch

1. Write a lab consumer whose duplicate branch executes `return` without ACKing.
2. Publish event IDs already present in the test inbox.
3. Observe Unacked climbing to prefetch while ACK/s drops.
4. Fix the duplicate branch to ACK the current tag on the right channel **after checking the inbox**.
5. Re-test new events, duplicates, transient failures, and permanent failures.
6. Verify DLX routing when invoking `basicNack(..., false, false)`.

**Pass:** Every delivery receives a terminal settlement with zero Unacked leaks on early returns.

### Lab C — Misusing `multiple=true` in Parallel Work

1. Create a lab queue/channel with `prefetch=5`.
2. Dispatch two events to two worker threads and let the second finish first.
3. Safely reproduce/demonstrate calling `basicAck(tag, true)` to see how it prematurely ACKs the unfinished first delivery.
4. Observe the channel error when the first worker tries to ACK its already-settled tag.
5. Switch to `basicAck(tag, false)` and re-test out-of-order completion.
6. Reconcile DB commits to verify zero premature ACKs.

**Pass:** Demonstrates per-channel delivery tag scoping and `multiple` hazards with zero double ACKs.

### Lab D — Hung JDBC/HTTP Dependency

1. Run a Spring `AUTO` listener in the lab calling a simulated downstream with finite delays.
2. Increase downstream delay so ACK/s drops and Unacked hits prefetch.
3. Inspect thread dumps, executors, and pool/HTTP timers.
4. Reduce concurrency, enforce request/DB timeouts, and add bounded retries.
5. Measure before/after: Ready, Unacked, business success/s, p99, retry/DLQ.
6. Compare against a no-DB baseline consumer to prove the bottleneck.

**Pass:** Evidence pinpoints the dependency rather than needlessly adding broker RAM.

### Lab E — Controlled Prefetch Tuning

1. Hold payload size, publish rate, queue type, business delay, and consumer count constant.
2. Test `prefetch=1`, `10`, and `50`.
3. Record ACK/s, peak Unacked, p95/p99 latency, and client heap.
4. Inject a hung consumer to verify larger prefetch merely inflates in-flight buffers.
5. Choose a value meeting SLOs with headroom rather than chasing raw peak throughput.

**Pass:** Clearly explains trade-offs and RabbitMQ's **per-consumer** prefetch behavior.

### Lab F — ACK Timeout on Quorum Queue 4.3+

1. Verify RabbitMQ `4.3+` and queue type `quorum` in the lab.
2. Inspect active `consumer_timeout` and any `consumer-timeout` policy.
3. If testing expiry, configure at least **several minutes** (never 1 second; RabbitMQ sweeps periodically) with lab owner consent.
4. Deliberately omit ACKs within that bounded window.
5. Observe consumer cancellation or channel closure depending on client support, along with redelivery and `x-acquired-count`/`x-delivery-count`.
6. Compare against a classic queue on the **exact same version** to observe behavioral differences.
7. Restore policies and clean up test queues carefully.

**Pass:** Never repeats the outdated claim "RabbitMQ 4.4 closes every classic channel after 30 minutes."

### Lab G — Uncompleted Async Future

1. Build a `@RabbitListener` returning `CompletableFuture<Void>` in Spring AMQP lab.
2. Trigger one event whose Future never completes and observe Unacked staying pinned.
3. Add timeouts, completion/error propagation, and a bounded executor queue.
4. Verify effective `AcknowledgeMode.MANUAL`; avoid manual `basicAck` when the container owns settlement.
5. Simulate a late-finishing DB write and confirm idempotency protects business state.
6. Compare Futures created/completed against ACK/s, errors, and p99.

**Pass:** Every async delivery resolves cleanly with zero indefinitely hung Futures.

### Lab H — Controlled Recovery and Dedup After Disconnect

1. Create a lab quorum queue with publisher confirms, MANUAL/AUTO consumer, and unique inbox keys.
2. Let the consumer commit to DB, then simulate connection loss right before ACK.
3. Observe Unacked requeue/redelivery and the consumer re-receiving the event ID.
4. Verify the inbox catches the duplicate and ACKs the new delivery without repeating side effects.
5. Reconcile event IDs across publisher, RabbitMQ deliveries/redeliveries, DB inbox, and DLQ.
6. Draft a runbook specifying when closing connections is safe vs. forbidden.
7. Confirm SLOs and zero duplicate effects post-recovery.

**Pass:** At-least-once redelivery yields exactly one business transaction per `eventId`.

## 21. Operational Checklist and Self-Check Questions

### 21.1. Quick Checklist for Unacked Spikes

- [ ] Identified exact RabbitMQ cluster/node, vhost, queue, queue type, and version.
- [ ] Measured **both** `messages_ready` and `messages_unacknowledged`, never just one gauge.
- [ ] Captured publish/s, deliver/s, consumer ACK/s, redelivery/s, and business success/s over the **same window**.
- [ ] Distinguished consumer ACKs from publisher confirms.
- [ ] Verified consumer count, `prefetch`, batching config, and real concurrency.
- [ ] Mapped Unacked channels to connections, client hostnames, Pods, and listeners.
- [ ] Checked for `PRECONDITION_FAILED - unknown delivery tag`, double ACKs, wrong channels, or stale tags.
- [ ] Checked RabbitMQ ACK timeouts for your **exact version and queue type** (quorum-only from 4.3 per docs).
- [ ] Verified Spring mode (`AUTO`/`MANUAL`/`NONE`) and any custom container factories.
- [ ] Under `MANUAL`, verified every success, duplicate, and error path sends ACK/NACK/reject.
- [ ] Verified `multiple=false` whenever completions run out of order or concurrently.
- [ ] Under `AUTO`, ensured synchronous listeners return only after business commits.
- [ ] Under async listeners, ensured Futures/Monos always complete or fail with timeouts.
- [ ] Inspected JVM thread dumps, GC, DB locks, Hikari pending counts, HTTP timeouts, and executor queues.
- [ ] Adjusted prefetch only after locating the bottleneck; avoided blind increases to mask bugs.
- [ ] Avoided enabling `no-ack`, purging queues, deleting DLQs, or restarting all Pods as step one.
- [ ] Enforced bounded retries, backoff, DLX/DLQ, and retention policies.
- [ ] Accounted for RabbitMQ `4.3+` `basic.nack`/delivery-count behavior on quorum queues.
- [ ] Reconciled in-flight business transactions and idempotency before closing consumers/connections.
- [ ] Verified recovered ACK/s, p95/p99, Ready/Unacked, redeliveries, and business success.
- [ ] Audited event IDs for duplicates or gaps before closing the incident.
- [ ] Captured RCA, integration tests covering ACK paths, owners, and prevention tasks.

### 21.2. Common Diagnostic Traps

| Mistake | Consequence | Correct Approach |
| --- | --- | --- |
| "Ready=0 means no backlog" | Misses growing Unacked | Monitor `Ready + Unacked` |
| "Unacked > 0 is an incident" | False alerts during normal work | Correlate ACK latency, throughput, and SLOs |
| "Consumer count=10 means 10 healthy workers" | All 10 may be blocked on DB | Trace channel → Pod → JVM and business success |
| "Prefetch=500 speeds up processing" | Inflates in-flight buffers, heap, and GC | Diagnose bottleneck first |
| "Spring AUTO equals AMQP autoAck=true" | Misjudges durability safety | Spring AUTO waits for listener return |
| "Put ACK in `finally`" | ACKs failed work | Tie settlement explicitly to transaction outcome |
| "MANUAL catches exception and returns" | Easily forgets NACK/ACK | Guarantee an explicit outcome on every branch |
| "Reuse prior channel tag after reconnect" | Protocol error or silently dropped ACK | ACK new delivery tag on current channel |
| "`multiple=true` is always faster" | Premature ACKs and double ACKs | Use `multiple=false` when parallel/out-of-order |
| "30-min timeout applies everywhere in RabbitMQ 4.4" | Misdiagnoses classic queues | Check versioned Consumers docs |
| "Quorum delivery-limit catches every NACK" | Infinite NACK hot loop since 4.3 | Add bounded retries and check acquired/delivery counts |
| "Kill Pods to safely reset Unacked" | Redelivery duplicates business effects | Enforce idempotency/leases and controlled stops |
| "High ACK/s proves DB commits" | Listener may ACK prematurely | Track business ledger/inbox/outbox metrics |
| "Consumer timeout aborts Java jobs" | Old thread may commit post-cancel | Add cancellation, fencing, and idempotency |
| "DLQs never drop messages" | Misconfigured DLX/bindings/quotas drop events | Test DLX and verify version guarantees |
| "Check only one RabbitMQ node's charts" | Misses connections on peer nodes | Aggregate cluster-wide channels/consumers |

### 21.3. Self-Check Questions

1. How do `messages_ready`, `messages_unacknowledged`, and `messages` differ?
2. Why does Ready=0 not prove all business events have finished processing?
3. When does manual ACK place a message into Unacked?
4. How does AMQP `autoAck=true` differ from Spring `acknowledge-mode=AUTO`?
5. Why does `consumer_count=10` not guarantee 10 consumers are doing useful work?
6. With 8 consumers × prefetch 50 in a simple topology, roughly how high can Unacked climb?
7. Why does raising prefetch fail to cure a DB deadlock?
8. At what scope does RabbitMQ apply `basic.qos(global=false)`?
9. When can a queue show rising Ready simultaneously with capped Unacked?
10. When does Little's Law apply, and why must you never substitute p99 for mean duration?
11. Which command locates the channels holding the most Unacked messages?
12. Which layers do `list_consumers` and `list_connections` bridge?
13. Why must multiple RabbitMQ nodes be checked when consumer connections span the cluster?
14. Which Hikari/DB/HTTP metrics prove tasks are hung?
15. Why does a Java `WAITING` thread alone not prove a deadlock?
16. When does a Spring `AUTO` listener send its ACK?
17. Why can a Spring `AUTO` listener that catches exceptions and returns silently lose business events?
18. On which branches must a Spring `MANUAL` listener send an ACK/NACK?
19. How does `basicAck(tag, false)` differ from `basicAck(tag, true)`?
20. Why is `multiple=true` hazardous under out-of-order parallel execution?
21. Is a delivery tag scoped to the queue, connection, or channel?
22. When does RabbitMQ close a channel with `PRECONDITION_FAILED - unknown delivery tag`?
23. If a manual ACK is lost during reconnect, what does the broker do with the delivery?
24. Why does Java Client automatic recovery not replace consumer idempotency?
25. If DB commits before ACK and the channel dies, what guarantee must the business DB uphold?
26. If ACK executes before DB commit and the JVM crashes, what failure occurs?
27. How does Spring `NONE` affect Unacked, and what risk does it carry?
28. How can `batchSize` and `messagesPerAck` hold Unacked longer?
29. Why doesn't DMLC `ackTimeout` rescue a hung JDBC call?
30. Which ACK strategy do `CompletableFuture`-returning listeners require?
31. How does an uncompleted Future impact Unacked?
32. Does timing out a Future automatically stop its underlying database work?
33. How do RabbitMQ 4.2 and 4.4 differ in consumer acknowledgement timeout scope?
34. In RabbitMQ 4.4 AMQP 0-9-1, how are quorum consumer timeouts handled—cancel or channel exception?
35. What is the default `consumer_timeout` in minutes?
36. When should you adjust per-queue `consumer-timeout` instead of cluster-wide settings?
37. What is the default `delivery-limit` on quorum queues in 4.0+?
38. Why can `basic.nack(requeue=true)` fail to hit `delivery-limit` in RabbitMQ 4.3+?
39. How do `x-delivery-count` and `x-acquired-count` differ?
40. What happens on `basicNack(..., requeue=false)` when no DLX exists?
41. Why can't `redeliveries/s` alone measure business duplicates?
42. When is closing a connection to release Unacked justified?
43. Why should `purge_queue` never be used to fix Unacked?
44. Which counters and gauges belong side by side on a diagnostic dashboard?
45. What conditions suffice to close a high-Unacked incident?

## 22. References

- [RabbitMQ 4.4 — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ 4.4 — Consumers (delivery acknowledgement timeout, consumer capacity)](https://www.rabbitmq.com/docs/consumers)
- [RabbitMQ 4.2 — Consumers (previous version ack timeout)](https://www.rabbitmq.com/docs/4.2/consumers)
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch)
- [RabbitMQ — Quorum Queues, Delivery Count and Poison Message Handling](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ — Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus)
- [RabbitMQ — RabbitMQ CLI: list_queues, list_channels, list_consumers](https://www.rabbitmq.com/docs/man/rabbitmqctl.8)
- [RabbitMQ — Channels](https://www.rabbitmq.com/docs/channels)
- [RabbitMQ — Limits and Timeouts](https://www.rabbitmq.com/docs/limits)
- [RabbitMQ — RabbitMQ Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams)
- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)
- [Spring AMQP — Asynchronous RabbitListener Return Types](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-returns.html)
- [Spring AMQP — Listener Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html)
- [Spring AMQP — Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html)
- [Spring AMQP — Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/sending-messages.html)
- [Spring Boot — AMQP Messaging](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html)
- [Prometheus — Query Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
