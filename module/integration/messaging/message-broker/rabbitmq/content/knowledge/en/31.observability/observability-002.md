# Ready, Unacknowledged, Total, and What Backlog Numbers Mean

## Learning Objectives

A RabbitMQ queue with 10,000 messages does not necessarily mean "10,000 jobs waiting to be processed." Some may be **waiting to be delivered to a consumer**, while others have been delivered but **have not been ACKed yet**. These two states require completely different incident responses. For example, adding more workers can help when the **ready** backlog grows, but it can make things worse if consumers are already holding thousands of **unacknowledged** deliveries due to a hung database.

This lesson belongs to the **Observability** chapter of the RabbitMQ module, connecting the exchange → binding → queue → consumer flow, publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limits, and cluster operations. You will learn to:

1. Understand precisely the three queue metrics: **Ready**, **Unacknowledged (Unacked)**, and **Total**.
2. Interpret changes in these metrics during publish, deliver, ACK, NACK, requeue, and consumer disconnection.
3. Distinguish **queue depth**, **actual pending work**, **in-flight work**, **throughput**, and **latency**.
4. Read these metrics via the RabbitMQ Management UI, `rabbitmqctl`, HTTP API, and Prometheus/Grafana.
5. Diagnose root causes when Ready is high, Unacked is high, both are high, or both drop to 0.
6. Use prefetch, concurrency, and ACKs properly to drain backlogs without causing overload.
7. Write a Java Client/Spring AMQP lab demonstrating message state transitions.
8. Configure alerts based on backlog growth rate, message age, consumer capacity, and business SLOs.

> **Scope:** AMQP 0-9-1 queues in RabbitMQ, specifically classic queues and quorum queues. RabbitMQ Streams use offsets/retention and different metrics; do not use these three counts as a replacement model for stream consumer lag. These metrics are **point-in-time snapshots**, not proof of exactly-once delivery, absolute durability, or completed business transactions.

## 1. Starting from Message Flow in RabbitMQ

```mermaid
flowchart LR
    P["Publisher"] -->|"basic.publish"| E{{"Exchange"}}
    E -->|"binding / routing key"| Q[("Queue")]
    Q -->|"Ready → Deliver"| C["Consumer"]
    C -->|"ACK"| DONE["Message removed from queue"]
    C -->|"NACK, requeue=true"| Q
    C -->|"Reject / NACK false"| DLX{{"DLX if configured"}}
    DLX --> DLQ[("DLQ")]
    C -. "Not yet ACKed" .-> U["Unacknowledged<br/>in-flight delivery"]
```

When a message first enters a queue and has not been delivered to a consumer, it is typically in the **Ready** state. When the broker dispatches a delivery to a consumer in **manual acknowledgement mode**, the message transitions to **Unacknowledged**. After a successful `basicAck`, it is no longer counted in the queue. If the consumer disconnects before ACKing, the broker can return unACKed deliveries to Ready for redelivery.

**Each queue has its own metrics.** One publish to a topic/fanout exchange can be routed into two different queues, so a single business event can be counted in **two queues**. Never sum queue depths across multiple queues and treat the total as the number of unique business events in the system.

## 2. The Three Core Metrics: Ready, Unacknowledged, Total

| Metric in Management UI | API / `rabbitmqctl` Field | Definition | Question Answered |
| --- | --- | --- | --- |
| **Ready** | `messages_ready` | Number of messages **ready to be delivered** to consumers | "How many messages have not been delivered yet?" |
| **Unacknowledged** (Unacked) | `messages_unacknowledged` | Number of messages **delivered but awaiting ACK** in acknowledgement mode | "How many deliveries are in-flight or held without ACK?" |
| **Total** | `messages` | **Ready + Unacknowledged** for the queue | "How many messages does the broker currently record as still in the queue?" |

For the same queue in a single logical snapshot:

\[
\boxed{\text{Total} = \text{Ready} + \text{Unacknowledged}}
\]

Example:

```text
Queue: orders.billing.q

Ready           = 800
Unacknowledged  = 200
---------------------
Total           = 1000
```

**How to read this:** 800 messages are ready to be delivered, and 200 deliveries have been dispatched without an ACK. It is wrong to say "1,000 messages have not been picked up by any consumer." It is equally wrong to say "200 messages are definitely executing on CPU": they could be sitting in a client-side prefetch buffer, waiting on I/O, hung, or already business-committed while the ACK has not yet reached the broker.

### 2.1. Ready Does Not Mean "In RAM"

Ready describes **delivery state**, not storage location. Ready messages may reside in memory or on disk; quorum queues also maintain their own Raft log and metadata. Metrics such as `messages_ready_ram`, `message_bytes_ready`, or memory/disk metrics answer resource questions, not delivery readiness.

### 2.2. Unacked Does Not Prove the Consumer Finished Processing

Unacked appears as soon as the broker dispatches a delivery requiring an ACK. The consumer might:

- Not have started the handler yet because prefetch exceeds its processing concurrency.
- Be executing business logic or waiting on a database/API/transaction.
- Have written to the database without sending the ACK yet.
- Have sent the ACK while the broker has not processed or exported updated metrics yet.
- Have experienced a network partition before the broker detects the closed channel/connection.

Thus Unacked represents **in-flight deliveries from the broker's perspective**, not the number of actively running threads or committed database transactions.

### 2.3. Total Is Not "Total Ever Published"

`messages` is a **gauge** that goes up and down over time. It is **not** a cumulative counter and does not indicate how many messages have been published since the start of the day. To track rate or historical volume, use `message_stats.publish`, `deliver_get`, `ack`, and appropriate Prometheus counters.

A queue with Total = 0 might have finished processing everything, **or** messages may have expired/been dropped/dead-lettered, been auto-acked before finishing, never been routed to the queue, or the queue may have been deleted and recreated. Always cross-check against producer confirms, returns, DLQs, and business records.

## 3. How Do Messages Transition Between States?

Assuming for simplicity **a single queue**, with no TTL, DLX, drop-head, or other consumers, and after the broker has accepted the publish:

```mermaid
stateDiagram-v2
    [*] --> Ready: Publish routed into queue
    Ready --> Unacknowledged: basic.consume / basic.get (autoAck=false)
    Unacknowledged --> [*]: basic.ack
    Unacknowledged --> Ready: basic.nack requeue=true / channel closes
    Unacknowledged --> [*]: basic.reject / basic.nack requeue=false
    Ready --> [*]: TTL expired / queue overflow / purge
```

With `NACK requeue=false`, a message may be **dead-lettered** if the queue has an appropriate DLX configured; `[*]` here means **leaving the source queue**, not necessarily disappearing from all of RabbitMQ.

### Quantitative Example with Four Messages

| Step | Action | Ready | Unacked | Total |
| --- | --- | ---: | ---: | ---: |
| 0 | Queue empty | 0 | 0 | 0 |
| 1 | Successfully publish E1, E2, E3, E4 | 4 | 0 | 4 |
| 2 | Consumer receives E1, E2, `autoAck=false` | 2 | 2 | 4 |
| 3 | Consumer ACKs E1 | 2 | 1 | 3 |
| 4 | Consumer NACKs E2, `requeue=true` | 3 | 0 | 3 |
| 5 | Consumer re-receives E2 without ACK | 2 | 1 | 3 |
| 6 | Consumer ACKs E2 | 2 | 0 | 2 |
| 7 | Consumer receives and ACKs E3/E4 | 0 | 0 | 0 |

**Key takeaway:** transitioning Ready → Unacked **does not decrease Total**. Only a message **leaving the queue** (ACK, auto-ack delivery, reject without requeue, TTL/drop/purge, etc.) reduces Total.

### Consumer Disconnection Before ACK

Suppose right before a failure:

```text
Ready = 20, Unacked = 10, Total = 30
```

When the broker detects that the consumer's channel/connection has closed, up to 10 unACKed deliveries can be requeued. Assuming no other changes, the state after requeue is:

```text
Ready = 30, Unacked = 0, Total = 30
```

These are **not 10 newly published messages**. They are the 10 prior deliveries returning to Ready. When redelivered, RabbitMQ may set `redelivered=true`; applications must still enforce **`eventId`/idempotency** rather than relying solely on that flag, because it does not prove whether prior side effects already committed.

**Note:** the broker needs time to detect disconnects via TCP/heartbeats; during that interval, Unacked can remain elevated. Metrics collected at slightly different timestamps may also diverge from an instantaneous calculation table.

## 4. Acknowledgement Mode Determines What Unacked Means

### 4.1. Manual Acknowledgement

With the Java Client:

```java
channel.basicQos(10);
channel.basicConsume("orders.billing.q", false, deliverCallback, cancelCallback);
// false = autoAck disabled. Consumer must ACK/NACK manually.
```

Once the broker has dispatched 10 unACKed deliveries with prefetch=10, the consumer generally receives no more until it ACKs some. Therefore:

```text
Prefetch = 10, one consumer
Ready = 500
Unacked = 10
Total = 510

Consumer has hit its in-flight limit.
```

If the consumer is I/O-bound, raising prefetch to 100 may raise Unacked to 100 without **improving business completions per second**.

### 4.2. Automatic Acknowledgement (AMQP autoAck=true)

```java
channel.basicConsume("orders.billing.q", true, deliverCallback, cancelCallback);
// true = broker considers delivery acknowledged upon sending.
```

With auto-ack, a message can **leave the queue as soon as it is delivered**, bypassing the unacked state awaiting ACK. Consequently `Unacked ≈ 0` even while the application handler is **still running or has failed**.

**Risk:** if the consumer process crashes after broker delivery but before finishing processing, the message may never be redelivered. Auto-ack is unsuitable for work requiring reliable execution.

### 4.3. Spring AMQP: AUTO Is Not AMQP autoAck=true

In Spring AMQP, listener container `acknowledge-mode: auto` normally means **the container sends an ACK after the listener finishes successfully**, not AMQP `autoAck=true`. Do not confuse the two similar-looking names.

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 10
        concurrency: 2
        max-concurrency: 4
```

With two running consumers and prefetch=10 per consumer, Unacked can reach roughly **20** when both have deliveries in flight without ACKing yet; when autoscaling to four consumers, the in-flight ceiling can reach roughly **40**. That is the number of deliveries they **can hold**, not a guarantee of exactly 20/40 at all times.

RabbitMQ applies `basic.qos(prefetch)` **per consumer** in standard setups. As of RabbitMQ 4.3, `global` prefetch (per-channel shared limit) is deprecated and disabled by default; do not use global prefetch as a modern tuning strategy.

## 5. The Difference Between Backlog and Throughput

Ready/Unacked/Total answer "**how many remain**," not "**how long until caught up**" or "**how fast are we processing**."

### 5.1. Gauges vs. Counters/Rates

| Metric | Type | How to Read |
| --- | --- | --- |
| `messages_ready` | Gauge | Waiting for delivery **at sample time** |
| `messages_unacknowledged` | Gauge | Delivered but not ACKed at sample time |
| `messages` | Gauge | Sum of the two gauges above |
| `publish` / `publish_details.rate` | Counter / rate | Observed publishes; must clarify exchange vs. queue scope |
| `deliver_get` / `deliver_get_details.rate` | Counter / rate | Total recorded deliveries/gets, which may **include redeliveries** |
| `ack` / acknowledged delivery counters | Counter / rate | Delivery ACK progress; **not necessarily unique successful business events** |
| `redeliver` / redeliver rate | Counter / rate | Redelivered deliveries; helps spot reconnects/NACKs/duplicates |
| Consumer processing latency | Application histogram/timer | Actual processing time from receipt to business completion |

A producer can publish one message to **multiple queues**. Therefore, you must not subtract one queue's `ack` from an exchange's `publish_in` and claim "queue depth must rise by that exact difference."

### 5.2. Calculating Backlog Growth Rate

Suppose queue `orders.billing.q` has:

| Time | Ready | Unacked | Total |
| --- | ---: | ---: | ---: |
| 09:00 | 1,200 | 100 | 1,300 |
| 09:05 | 2,700 | 100 | 2,800 |

Over 5 minutes:

\[
\Delta \text{Ready} = 2700 - 1200 = 1500
\]

\[
\text{Average Ready growth rate} =
\frac{1500}{300\ \text{seconds}} = 5\ \text{messages/second}
\]

**Interpretation:** the queue accumulated an average of 5 additional ready messages per second during the observation window. This signals that processing capacity **is not keeping up with demand** or consumers were interrupted. It **does not prove** the producer sent 5 messages/second; the actual publish rate could be much higher.

If consumers steadily ACK 50 messages/s and ingress **into that same queue** is 55 messages/s, the backlog grows on average by roughly 5 messages/s **assuming no other factors like TTL, rejects, requeues, drops, in-flight shifts, or multiple routing paths**.

### 5.3. Estimating Backlog Drain Time

An approximate operational calculation:

\[
\text{Drain time} \approx
\frac{\text{Current Ready}}
{\text{Effective completion capacity} - \text{Incoming queue arrival rate}}
\]

For example, Ready = 12,000; **actual** consumer processing/ACK rate is 80 messages/s; incoming is 50 messages/s. If both rates remain relatively steady:

\[
\frac{12000}{80-50}=400\ \text{seconds}\approx 6\ \text{minutes}\ 40\ \text{seconds}
\]

**Condition:** processing rate must exceed incoming rate. If processing throughput is **≤ incoming**, the backlog will **never drain on its own** simply by waiting. This formula ignores retries, DLQs, multiple queues, batching, varying message sizes, and scaling consumer counts; use it only to form hypotheses and re-measure.

### 5.4. Small Counts Do Not Imply Low Latency

A queue with just 10 Ready messages where each message has been sitting for **45 minutes** can be far more severe than a high-throughput queue with 10,000 Ready messages cleared within seconds. Always measure:

- **Oldest pending message age**.
- **Processing latency** median and p95/p99 from consumer receipt to business commit.
- **End-to-end lag** from when the event occurred to when downstream business processing completed.
- Rate of events breaching SLA, outbox/inbox pending age, and failed events in the DLQ.

RabbitMQ does not provide a uniform "oldest business event age" metric equivalent across all queue types, versions, and deployments. Ideally, propagate `occurredAt`/`eventId` in the contract and measure in the application/observability pipeline; if reading broker-side values, check what metrics your running version actually supports.

## 6. Combining Ready and Unacked to Find Root Causes

| Scenario | Ready | Unacked | Primary Hypothesis |
| --- | --- | --- | --- |
| A | High and rising | 0 | No consumers, listener not started, wrong queue, wrong binding, or consumers not receiving deliveries |
| B | High and rising | Near `prefetch × active consumers` | Consumers slow/I/O-blocked; in-flight window full |
| C | Low or 0 | High | Delivered but unACKed: slow processing, forgotten ACK, overly large prefetch, hung connection |
| D | High | High | Waiting backlog plus heavy in-flight deliveries; check both producer rate and consumer health |
| E | 0 | 0 | Queue empty at that instant **or** no longer retaining messages; does not prove successful processing |
| F | Dropping fast | Rising correspondingly | Broker dispatching more messages; **Total may remain unchanged** |
| G | Spiking up | Dropping sharply | Deliveries requeued after consumer disconnect/NACK |
| H | High but flat | Stable | Ingress ≈ departure rate; backlog not improving |
| I | Very low | Very low | May be healthy, or producer not publishing/routing, or auto-ack/drops |

### 6.1. High Ready, Unacked = 0

Check in order:

1. Is queue `consumers` equal to 0 or greater than 0?
2. Has the listener started and subscribed to the **right queue/vhost**?
3. Are there `ACCESS_REFUSED` or channel exceptions on `basic.consume`?
4. Does the broker/queue have a disk/memory alarm, missing quorum leader, or blocked connection?
5. Is there a queue priority policy, single-active-consumer, or paused dispatch?
6. If topology was just declared, is the binding correct and are real messages in the queue?

**Do not blindly scale up consumer counts** before confirming consumers are active. High Ready with `consumers=0` and Unacked=0 usually requires fixing **deployment/routing/ACL/startup**, not raising prefetch.

### 6.2. High Ready, Unacked at Limit

Suppose prefetch=20, 4 active consumers, Unacked≈80, and Ready is rising. Consumers have filled their in-flight window without ACKing. Measure:

- Per-handler message processing time.
- Database pool, downstream HTTP latency, lock contention, GC/CPU.
- Actually active consumer count, thread pools, concurrent calls.
- Are you using **manual ACK** and forgetting to ACK on an exception branch?
- Is a hot retry or poison message preventing the handler from exiting?

Fixes may include resolving the bottleneck, reducing overly high prefetch, scaling consumers **only if downstream can absorb the load**, sensible batching, or splitting workloads. Do not raise prefetch just to push Ready down: you may simply be shifting the backlog into **Unacked**.

### 6.3. Ready = 0, High Unacked

This is the most misleading situation. A dashboard showing Ready=0 leads operators to think the queue is "caught up," while Total remains high.

Example:

```text
Ready    = 0
Unacked  = 5,000
Total    = 5,000
```

If delivered to consumers with a huge prefetch, 5,000 deliveries may be sitting in client buffers, awaiting execution, or stuck. If the consumer process crashes later, unACKed messages return to Ready, creating a "sudden new backlog" even with zero new publishes.

**Monitor** ACK rate, processing latency, consumer health, and redeliveries—not Ready alone.

### 6.4. Ready = 0, Unacked = 0, Yet Business Events Are Missing

Check:

- Does the producer use **publisher confirms** and `mandatory returns`?
- Are exchange/routing key/bindings right? Events might be **unroutable**.
- Did messages expire via TTL, drop via max-length drop-head, NACK requeue=false, DLX, or `purge`?
- Is a consumer using **AMQP auto-ack** and crashing before business commit?
- Is there a DLQ and alert? Are events in another queue or vhost?
- Was `eventId` recorded in the inbox/business DB?

**An empty queue does not mean every business operation succeeded.** It only describes the state of the measured queue.

## 7. Observing via RabbitMQ Management UI

With the `rabbitmq_management` plugin enabled and an authorized account, open **Queues and Streams → select queue**. Tab names may vary slightly by version, but core numbers usually appear under **Messages**:

```text
Queue: orders.billing.q

Messages:
  Ready           2,700
  Unacknowledged    100
  Total           2,800

Consumers: 4
Consumer capacity: ...
Message rates: publish / deliver-get / ack ...
```

**Effective dashboard viewing:** place Ready and Unacked charts side by side on the same sample timeline, optionally adding Total and rates. When Total rises, knowing whether it rose due to **Ready** or **Unacked** is the first step in triage.

### Metrics to Check Immediately on the Queue Page

| Metric | Operational Value |
| --- | --- |
| `messages_ready` / Ready | Backlog waiting for delivery |
| `messages_unacknowledged` / Unacked | Deliveries currently held |
| `messages` / Total | Total queue-side backlog |
| `consumers` | How many consumers are registered |
| `consumer_capacity` | Hint as to whether the queue is constrained by consumers' ability to take deliveries |
| Publish, deliver/get, ack rates | How ingress/egress/ACKs are progressing |
| Redeliver rate | Sign of retries/requeues/reconnects |
| Queue type, leader/node, arguments, policy | Behavior depends on classic/quorum/TTL/DLX/overflow |
| Memory, message bytes, node disk alarms | Resource risk under backlog |

**Consumer capacity** (previously often called consumer utilisation) is a **hint** of how often the queue can immediately deliver messages to consumers. It can be 100% even when the queue has **no traffic**; do not use it alone to conclude consumers have enough capacity or are processing quickly.

### Do Not Arbitrarily Click "Get messages" in Production

The Management UI lets you fetch messages from a queue, which is a **consuming operation**, not a read-only metric view. Depending on acknowledgement/requeue options, doing so can alter state/deliveries and expose sensitive payloads. Prefer metrics/read-only HTTP APIs when investigating; if you must inspect payloads, follow an approved procedure.

## 8. Observing via `rabbitmqctl`

Run in an environment with the RabbitMQ CLI and appropriate node access:

```bash
# In vhost /, list the three numbers for each queue.
rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged messages consumers

# Also view queue type and message bytes if needed.
rabbitmqctl list_queues -p / \
  name type messages_ready messages_unacknowledged \
  message_bytes_ready message_bytes_unacknowledged
```

Illustrative sample output:

```text
name                  messages_ready  messages_unacknowledged  messages  consumers
orders.billing.q       2700           100                      2800      4
orders.notifications.q 0              50                       50        1
orders.audit.q         0              0                        0         2
```

`rabbitmqctl list_queues` reads data at query time and does not guarantee a strictly synchronized transactional snapshot across every queue in a cluster. In large clusters, avoid polling it too frequently and prefer a proper metrics pipeline.

### Byte Fields

- `message_bytes_ready`: total **body bytes** of ready messages.
- `message_bytes_unacknowledged`: total body bytes of unACKed deliveries.
- `message_bytes`: total body bytes of messages in the queue.

These values **exclude** all metadata, index overhead, Raft replication, and actual disk usage. 10,000 tiny messages and 10,000 large messages exert very different resource pressure; monitor both **counts and bytes**, RAM/disk, and queue type.

### RabbitMQ Java Client: `queue.declare` `message_count` Is Not Total

Calling `queueDeclarePassive(queue).getMessageCount()` or `queue.declare-ok.message_count` in AMQP 0-9-1 reflects **ready messages** in the queue, not Ready + Unacked. Similarly, `basic.get-ok.message-count` is the count of **remaining ready** messages after the get operation—not the number of ACKed jobs.

This is a common reason custom AMQP check scripts report "queue=0" while the Management UI still shows **Unacked > 0**.

## 9. Reading Metrics via Management HTTP API

Example local lab broker with Management UI on port 15672, vhost `/`, queue `orders.billing.q`:

```bash
curl --fail --silent --show-error \
  -u "$RABBITMQ_MGMT_USER:$RABBITMQ_MGMT_PASSWORD" \
  'http://localhost:15672/api/queues/%2F/orders.billing.q'
```

Vhost `/` must be URL-encoded as `%2F`; queue names containing special characters must also be encoded. HTTP is for lab examples only; production should use HTTPS, secure tokens/credentials, and read-only permissions for monitoring systems.

Abbreviated response:

```json
{
  "name": "orders.billing.q",
  "vhost": "/",
  "messages": 2800,
  "messages_ready": 2700,
  "messages_unacknowledged": 100,
  "consumers": 4
}
```

In reality, the API returns many additional fields and may omit rate values if statistics collection is not yet ready. Both `/api/overview` and `/api/queues` include queue totals; distinguish **cluster-wide** totals from **per-queue** counts. An overview total will not tell you which specific queue is stuck.

### Avoid Taking Samples and Reading Them as One Transaction

Suppose an exporter collects `messages_ready` at 09:00:00.000 and `messages_unacknowledged` at 09:00:00.500. Hundreds of deliveries/ACKs may happen in those 500 ms. When comparing in Grafana, small discrepancies between Total and the sum of the two gauges can result from **sampling lag/staleness**, not necessarily a broker counting bug.

To compute rates, collect multiple samples over a reasonable interval and use counter rates rather than grabbing snapshots from two manual commands and immediately assuming a business failure.

## 10. Prometheus/Grafana: Three Charts That Belong Together

RabbitMQ recommends the `rabbitmq_prometheus` plugin for continuous observability rather than polling the Management HTTP API aggressively. The plugin typically listens on port **15692** on each RabbitMQ node (unless configured otherwise).

```bash
# Run on the lab node; in a cluster enable the plugin on all relevant nodes.
rabbitmq-plugins enable rabbitmq_prometheus

# Aggregated metrics endpoint (default is usually aggregated).
curl http://localhost:15692/metrics

# Per-queue detailed metrics, choosing specific families to avoid huge output.
curl 'http://localhost:15692/metrics/detailed?family=queue_coarse_metrics&family=queue_consumer_count'
```

### Official Detailed Metric Names

With the `/metrics/detailed` endpoint and `queue_coarse_metrics`:

| Prometheus Metric | Meaning |
| --- | --- |
| `rabbitmq_detailed_queue_messages_ready` | Ready |
| `rabbitmq_detailed_queue_messages_unacked` | Unacknowledged |
| `rabbitmq_detailed_queue_messages` | Total = Ready + Unacked |

Notice Prometheus uses **`unacked`**, whereas RabbitMQ CLI/API typically uses **`messages_unacknowledged`**. Do not guess metric names when writing PromQL.

Sample queries for a queue:

```promql
rabbitmq_detailed_queue_messages_ready{
  vhost="/", queue="orders.billing.q"
}
```

```promql
rabbitmq_detailed_queue_messages_unacked{
  vhost="/", queue="orders.billing.q"
}
```

```promql
rabbitmq_detailed_queue_messages{
  vhost="/", queue="orders.billing.q"
}
```

In a cluster environment, Prometheus must scrape **the relevant nodes**; verify how the exporter attaches labels/ownership before aggregating. Never blindly sum series for the same logical queue if scraping/replication causes a gauge to be exported multiple times.

### Counter Rates to Understand Throughput

With the detailed endpoint and family `queue_delivery_metrics`, counter metrics:

```promql
# Queue delivery ACK rate over 5 minutes.
rate(rabbitmq_detailed_queue_messages_acked_total{
  vhost="/",queue="orders.billing.q"
}[5m])
```

```promql
# Redelivery rate (deliveries sent again).
rate(rabbitmq_detailed_queue_messages_redelivered_total{
  vhost="/",queue="orders.billing.q"
}[5m])
```

These counters belong to a **different family** from `queue_coarse_metrics`, so you must also scrape `queue_delivery_metrics` to use them. Do not apply `rate()` directly to Ready/Unacked/Total as if they were monotonically increasing counters: they are gauges that **can go up and down**. To inspect backlog trends, compare window endpoints or use `delta()`/`deriv()` purposefully on gauges while keeping sampling limits in mind.

### Recommended Minimum Dashboard

```text
RabbitMQ / Queue: orders.billing.q

Row 1 — Queue depth
  [Ready]    [Unacked]    [Total]       [Consumers]

Row 2 — Rates
  [Queue ingress] [Deliver/get] [Ack] [Redeliver]

Row 3 — Health and latency
  [Consumer capacity] [Processing p95/p99] [Oldest pending age]

Row 4 — Safety
  [DLQ backlog] [Publisher confirms/returns] [Node disk/memory alarms]
```

Track queues by `vhost`, `queue`, `queue type`, and owner/team, but avoid labels containing `messageId`/`eventId` on metrics—cardinality will explode. Those IDs belong in logs/traces (with proper access control and retention), not Prometheus labels.

## 11. Consumer Capacity, Prefetch, and Scaling Headroom

RabbitMQ provides a **consumer capacity** metric (formerly `consumer utilisation`) describing the fraction of time a queue can immediately send deliveries to consumers. When below 100% under active flow, the queue may be constrained by:

- Number of available consumers.
- Time consumers take to process and ACK.
- Prefetch set too low, causing consumers to wait on ACK round trips.
- Broker/queue leader or network path constraints.

**However:** low consumer capacity does not automatically mean increasing concurrency is right; and 100% capacity does not guarantee the application meets its SLO. Always combine ready backlog, ACK rate, latency, CPU, DB, and network metrics.

### Prefetch Is an In-Flight Limit, Not a Business Batch Size

Example with two consumers, each with prefetch=50:

```text
Ready = 3,000
Unacked = 100
Total = 3,100

If the ACK rate is low, the two consumers are holding up to
about 100 deliveries before more can be dispatched.
```

Lowering prefetch from 50 to 10 can:

- Reduce messages held by consumers and memory usage on client/broker.
- Cause Ready to rise correspondingly as messages stay queued awaiting delivery.
- Not directly increase or decrease **Total**: shifting between ready ↔ unacked creates no new messages.
- Reduce throughput if prefetch is too low relative to processing/ACK latency.

Raising prefetch can push Ready down and Unacked up; if the ACK rate does not change, **there is no real progress draining the backlog**. Tune based on throughput/latency measurements, not just to make the Ready chart look pretty.

### When to Increase Worker Count?

Increase consumer replicas/concurrency only when:

1. Queue Ready is rising sustainably.
2. Consumers are healthy and **horizontally scalable** (parallelizable CPU or I/O).
3. Downstream DB/APIs have spare capacity; scaling will not trigger cascading failures.
4. There are no stuck ACKs or thread leaks.
5. Event processing is **idempotent**, with backpressure, retry/DLQ, and resource limits.

With quorum queues, if the queue leader or Raft disk/network is the bottleneck, adding workers may not improve throughput. Inspect queue type, leader/member health, and disk/memory alarms.

## 12. Java Client Lab: Observing Ready → Unacked → ACK → Requeue

Run the lab against a real RabbitMQ instance in an isolated environment; **never** publish to or purge a production queue. Create an isolated queue (UUID in name) and use **manual ACK**. Testcontainers can spin up a temporary broker for JUnit; the example below uses **Testcontainers Java 2.x**:

```xml
<!-- Add to test dependencies of a Maven project already using JUnit Jupiter. -->
<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>testcontainers-junit-jupiter</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>testcontainers-rabbitmq</artifactId>
    <scope>test</scope>
</dependency>
```

Use a Testcontainers 2.x BOM compatible with your project and do not mix with the Testcontainers 1.x `org.testcontainers:rabbitmq` module. In 2.x, the class is `org.testcontainers.rabbitmq.RabbitMQContainer`; if using 1.x, adjust the artifact/package accordingly.

### JUnit 5 Test

```java
package com.example.rabbitmq.observability;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import com.rabbitmq.client.MessageProperties;
import java.nio.charset.StandardCharsets;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.rabbitmq.RabbitMQContainer;

@Testcontainers
class QueueDepthStatesTest {

    @Container
    static final RabbitMQContainer RABBIT =
            new RabbitMQContainer("rabbitmq:4.1-management");

    @Test
    void readyAndUnackedAreDifferent() throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(RABBIT.getHost());
        factory.setPort(RABBIT.getAmqpPort());
        factory.setUsername(RABBIT.getAdminUsername());
        factory.setPassword(RABBIT.getAdminPassword());

        String queue = "lab.obs." + UUID.randomUUID();

        try (Connection conn = factory.newConnection();
             Channel ch = conn.createChannel()) {

            ch.queueDeclare(queue, true, false, false, null);
            try {
                ch.confirmSelect();

                for (int i = 1; i <= 4; i++) {
                    ch.basicPublish(
                            "", queue, true,
                            MessageProperties.PERSISTENT_TEXT_PLAIN,
                            ("E" + i).getBytes(StandardCharsets.UTF_8));
                }
                ch.waitForConfirmsOrDie(10_000);

                // Count via queue.declare: Ready only.
                assertEquals(4,
                        ch.queueDeclarePassive(queue).getMessageCount());

                // Fetch two deliveries without ACKing.
                GetResponse first = ch.basicGet(queue, false);
                GetResponse second = ch.basicGet(queue, false);
                assertNotNull(first);
                assertNotNull(second);
                assertEquals(2, second.getMessageCount());

                // Observe in Management UI/CLI right now:
                // Ready=2, Unacked=2, Total=4.

                ch.basicAck(
                        first.getEnvelope().getDeliveryTag(), false);
                // Ready=2, Unacked=1, Total=3.

                ch.basicNack(
                        second.getEnvelope().getDeliveryTag(),
                        false, true);
                // Ready=3, Unacked=0, Total=3
                // (after the broker processes the NACK).
                assertEquals(3,
                        ch.queueDeclarePassive(queue).getMessageCount());
            }
            finally {
                // Test-owned queue only, avoid leaving resources behind.
                ch.queueDelete(queue);
            }
        }
    }
}
```

**Why is this test meaningful?**

- `basicPublish` to the default exchange `""` with routing key equal to the queue name places four messages on the test queue.
- `confirmSelect` and `waitForConfirmsOrDie` verify publisher confirmation; do not confuse confirm with consumer ACK.
- `basicGet(queue, false)` performs a delivery requiring ACK, moving messages from Ready to Unacked.
- `GetResponse.getMessageCount()` and `queueDeclarePassive(...).getMessageCount()` reflect **ready**, not Total.
- `basicAck` removes a delivery from the queue; `basicNack(..., requeue=true)` returns a delivery to Ready.
- `queueDelete` in `finally` is strictly for **isolated test queues**—never apply it to production queues.

The comments reflect theoretical states after the broker processes each step; UI/scrape metrics may update with a slight delay. To **observe** intermediate states, set a breakpoint between steps or add a **read-only** probe with a deadline rather than relying on fixed `Thread.sleep` assertions for correctness.

### Practicing Closing a Channel While Unacked Remain

Create a second test:

1. Publish two messages to the test queue.
2. On one channel, fetch one message with `autoAck=false` and **do not ACK**.
3. Close that channel/connection.
4. Observe Unacked drop and Ready rise after the broker requeues it.
5. Open a new consumer, read the event again and inspect `redelivered`, then ACK using the **delivery tag on the new channel**.

Never use delivery tags as business eventIds; each channel has its own delivery tag namespace. Redelivery tests must verify duplicate handling by `eventId`/unique constraint, not solely the `redelivered` flag.

## 13. Spring Boot: Measuring In-Flight Work and Handling ACKs Explicitly

Spring AMQP example with **manual ACK**, suitable for state-observation labs. For Spring Boot 3.x/4.0–4.1:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

For Spring Boot 4.2+ with RabbitMQ AMQP 0-9-1:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-rabbitmq</artifactId>
</dependency>
```

Do not include both starters during an upgrade if they represent different integration branches/frameworks; verify your BOM and dependency tree.

### Listener with Prefetch and Post-Commit ACK

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 10
        concurrency: 2
```

```java
package com.example.billing;

import com.rabbitmq.client.Channel;
import java.io.IOException;

import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingConsumer {
    private final BillingService service;

    public BillingConsumer(BillingService service) {
        this.service = service;
    }

    @RabbitListener(
            queues = "orders.billing.q",
            ackMode = "MANUAL")
    public void consume(Message message, Channel channel)
            throws IOException {

        long tag = message.getMessageProperties().getDeliveryTag();

        try {
            // processOnce: transaction/inbox keyed by eventId,
            // returning only after business commit succeeds.
            service.processOnce(message.getBody());
        }
        catch (NonRetryableBillingException invalid) {
            // Use only when queue has appropriate DLX/quarantine configured.
            channel.basicReject(tag, false);
            return;
        }
        catch (Exception temporary) {
            // NACK without direct requeue: delegate retries to DLX
            // or a bounded retry topology.
            channel.basicNack(tag, false, false);
            return;
        }

        channel.basicAck(tag, false);
    }
}
```

`BillingService` and `NonRetryableBillingException` are application-defined components. This is an **ACK lifecycle illustration**, not a standalone runnable project. Production requires an error classification strategy, transaction/commit safety, backoff retries, attempt limits, DLX/DLQ, and schema validation.

**Metric warnings:**

- While `processOnce` is executing or waiting on the DB, the message stays **Unacked**.
- Once `basicAck` reaches and is processed by the broker, Unacked and Total decrease.
- If the process dies after database commit before the ACK reaches the broker, the message can return to Ready; the second execution must be idempotent.
- If an exception is caught and swallowed so the listener returns normally under `AUTO` ACK mode, the Spring container may ACK even though business logic failed. Do not swallow errors and mistake a dropping Unacked count for good news.
- In the sample `basicNack(..., requeue=false)`, the message leaves the source queue; without an appropriate DLX, it may be lost. Instead of hot-requeueing in one queue, design an explicit retry topology.

## 14. Special Cases: Quorum Queues, TTL, DLX, and Queue Limits

### 14.1. Quorum Queues Do Not Change the Three-Metric Formula

For AMQP quorum queues, operators still read Ready, Unacked, and Total. However, quorum queues have a **leader and replica members**; if the leader is lost or majority is unavailable, deliveries/confirms can stall. Do not conclude "consumers are slow" from high Ready alone if the queue lacks a reachable leader.

Also inspect `rabbitmq-queues quorum_status`, node health, leader changes, and publisher confirms. During a leader failover, Unacked deliveries can return to Ready and trigger redeliveries; those are not necessarily new publishes.

### 14.2. Queue Max-Length Does Not Necessarily Bound Total

Per RabbitMQ documentation:

- For **classic queues**, `max-length` mainly counts **ready** messages.
- For **quorum queues**, the limit also counts certain delayed messages (including delayed retries) and messages awaiting at-least-once dead-lettering.
- **Unacknowledged** messages are not counted toward queue length limits under this mechanism.

Hence a classic queue with `max-length=1000` can still report **Total greater than 1000** when many messages are Unacked. Do not confuse `max-length` with a hard cap on total RAM/disk or business messages.

### 14.3. TTL or Overflow Can Drop Total Without ACKs

Suppose Ready drops from 3,000 to 500 while the ACK rate ≈ 0. If the queue has `message-ttl`, `overflow=drop-head`, or dead-letter routing, that drop may stem from **expiration/dropping/DLX**, **not successful consumer processing**.

Cross-check:

- `message-ttl`, `expires`, `max-length`, `overflow`.
- DLX/DLQ bindings and `x-death` reasons.
- Publisher NACKs/returns (e.g., `reject-publish`).
- Event IDs still pending in outbox/inbox and business logs.

Queue TTL (`expires`) can delete the **entire queue** when unused; a disappearing queue does not prove the workload finished.

### 14.4. Bytes and System Resources

```text
Queue A: 100,000 messages × 0.5 KiB ≈  50 MiB body
Queue B:  10,000 messages × 100 KiB ≈ 977 MiB body
```

Queue B's count is smaller than A's, yet its body bytes are much larger—even before metadata, queue index, replication, and overhead. Alert on both **counts and bytes**, memory/disk alarms, not Ready alone.

## 15. Designing Noise-Free Alerts

Applying a blanket "Ready > 1000" threshold to every queue produces false alarms: high-throughput queues fluctuate naturally, whereas a payment queue delayed by just a few dozen messages already breaks SLA.

### Recommended Three Alert Layers

**Layer 1 — Availability/routing:** abnormal consumer count, missing queue, publisher returns/NACKs, quorum leader unavailable, connection failures.

**Layer 2 — Backlog:** Ready rising continuously over a window, Total not draining, Unacked pinned at expected limit, poor consumer capacity under active flow.

**Layer 3 — Business impact:** oldest pending event age, rate of events breaching SLO, consumer processing p95/p99, rising DLQ, outbox pending age.

Illustrative table requiring tuning per system:

| Service | Example Alert | First Action |
| --- | --- | --- |
| Billing | Ready rising steadily for 10 min **and** oldest pending > 2 min | Check consumer/DB/prefetch, leader |
| Notifications | Unacked pinned at prefetch ceiling for 5 min | Check downstream API, retries, stuck handlers |
| Auditing | Total not dropping after ingress stops | Measure ACK rate, TTL/drops, consumer errors |
| Any mandatory-data queue | Ready/Total dropping without matching ACKs | Check DLX, expiration, overflow, auto-ack |
| DLQ | New messages arriving or exceeding agreed threshold | Investigate reason, event IDs; avoid blind replay |

Thresholds above are illustrative only; choose based on **business SLA, traffic baseline, message size, priority, and recovery time**. Use sustained multi-sample windows/hysteresis and avoid paging during brief consumer deployments.

### PromQL Alerting — Examples

```promql
# Ready backlog exceeding 1000 across most of a 10-minute window:
avg_over_time(
  rabbitmq_detailed_queue_messages_ready{
    vhost="/",queue="orders.billing.q"
  }[10m]
) > 1000
```

```promql
# Average Unacked greater than 80 over 5 minutes:
avg_over_time(
  rabbitmq_detailed_queue_messages_unacked{
    vhost="/",queue="orders.billing.q"
  }[5m]
) > 80
```

Neither threshold means much on its own without knowing consumer count and prefetch; pair them with latency and application state in alert rules. If a queue is deleted or series vanish, these comparisons will not fire a "queue missing" alert—monitor **absence** and topology separately as required.

## 16. Production Backlog Triage Runbook

When paged for a backed-up queue, follow this order:

1. **Confirm queue/vhost/owner:** ensure you are not looking at another environment or vhost.
2. **Capture the three gauges:** Ready, Unacked, Total, along with timestamp and 5–30 minute trend.
3. **Check consumers:** active consumers count, listener running, container errors, prefetch/concurrency.
4. **Measure rates:** queue ingress, deliver/get, ACK, redeliver; remember redeliveries are not new business events.
5. **Measure latency:** p95 processing, DB/API/GC/thread pools; compare against SLA.
6. **Check broker health:** queue type, leader/replicas, disk/memory alarms, blocked connections, network partitions.
7. **Check loss paths:** publisher confirms/returns, TTL, max-length/overflow, DLX, DLQ, purge.
8. **Choose minimal intervention:** fix buggy consumer, stabilize DB, add bounded workers, tune prefetch based on data; never delete or purge queues just to "zero the dashboard."
9. **Monitor post-fix:** Ready trend falling, ACK rate > effective ingress, oldest age dropping, DLQ not growing unexpectedly.
10. **Reconcile event IDs:** verify full idempotent business processing rather than concluding success from Total=0.

### Avoid Data-Destructive Operations

Running `purge_queue`, `delete_queue`, drastically shortening TTL, or setting `overflow=drop-head` can drop Ready/Total quickly, **but that discards messages** rather than resolving the business backlog. If data loss is ever accepted as a product decision, it requires explicit approval, backup/outbox recovery, and a documented runbook.

## 17. Hands-On Exercises

**Exercise 1 — Identifying the Three States.** Given Ready=750 and Unacked=50, calculate Total. Explain why you should not say "800 messages have not been picked up by any consumer."

**Exercise 2 — Manual ACK.** Publish 10 messages to a test queue, `basicGet(..., false)` two messages, and compare UI and `rabbitmqctl` before/after ACKing one message.

**Exercise 3 — Requeue.** Create 5 Unacked messages, close the receiving channel, and observe Unacked drop and Ready rise after recovery. Verify Total does not increase solely due to redelivery.

**Exercise 4 — AutoAck.** Use an `autoAck=true` consumer on a test queue, intentionally halt processing after delivery, and observe Unacked stays near 0. State the risk of lost processing.

**Exercise 5 — Prefetch.** With one consumer at `prefetch=5` and a handler temporarily holding ACKs, publish 100 messages and predict Ready/Unacked; raise prefetch to 20 and observe whether the **ACK rate** changes.

**Exercise 6 — Consumer Downtime.** Stop the Spring Boot listener, publish 100 more messages, and watch Ready grow; restart it and measure backlog drain over time.

**Exercise 7 — Dead-Letter.** NACK with `requeue=false` on a queue with a valid DLX; observe source Total decrease while DLQ rises. Explain why total messages **across the broker** differ from the source queue.

**Exercise 8 — Queue Max-Length.** Set `max-length=10` on a lab queue and test `drop-head` or `reject-publish` overflow. Distinguish queue depth drops due to drops versus ACKs.

**Exercise 9 — Management API.** Call `GET /api/queues/%2F/{queue}`, extract `messages`, `messages_ready`, `messages_unacknowledged`, and `consumers`; verify the sum relation within a single snapshot.

**Exercise 10 — Prometheus.** Enable the lab plugin, scrape `/metrics/detailed?family=queue_coarse_metrics&family=queue_delivery_metrics`, and plot the three gauges alongside ACK/redelivery rates.

**Exercise 11 — Alert Planning.** For a payment queue and an analytics queue, select two distinct threshold sets tailored to latency SLO and backlog growth instead of sharing a single count threshold.

**Exercise 12 — Business Reconciliation.** Reproduce a case where Ready=0 and Unacked=0 while an event fails to route to the queue; use mandatory returns/publisher confirms and event IDs to find the gap.

### End-of-Lesson Verification Matrix

| Action | Ready | Unacked | Total | Also Observe |
| --- | --- | --- | --- | --- |
| Publish routed to queue with no consumers | Increases | Unchanged | Increases | Publisher confirm, routing |
| Manual-ACK delivery not yet ACKed | Decreases | Increases | Unchanged | Consumer, prefetch |
| Successful ACK | Unchanged or keeps dispatching | Decreases | Decreases | Business commit |
| NACK requeue=true | Increases (after requeue) | Decreases | Unchanged | Redeliver rate |
| Channel closed with unacked | Increases once broker detects close | Decreases | Usually unchanged | Heartbeats/reconnect |
| NACK requeue=false + DLX | Source does not re-enqueue | Decreases | Source decreases | DLQ, x-death |
| TTL expiration on source queue | Decreases | Usually unchanged | Decreases | DLQ/expire |
| AMQP autoAck delivery | Decreases | Not held in-flight | Decreases | Application completion |

## 18. Operational Checklist

- [ ] Clearly understand `Total = Ready + Unacknowledged` for the **same queue**.
- [ ] Distinguish Ready backlog from Unacked in-flight deliveries; never call Total "unreceived."
- [ ] Do not confuse `queue.declare` `message_count` with Management API Total.
- [ ] When Ready=0, do not rush to conclude completion; inspect Unacked, DLQ, and publisher returns.
- [ ] Track consumer count, prefetch, concurrency, processing latency, and ACK/redelivery rates.
- [ ] Monitor message counts, byte sizes, memory/disk alarms, and queue types.
- [ ] Critical queues use publisher confirms/returns, consumer ACKs, and idempotency.
- [ ] Alert on trends and SLA age/latency, not just static count thresholds.
- [ ] Quorum queues monitor leader/member availability and replication state.
- [ ] Know when TTL expiration/drops/dead-lettering can lower Total without ACKs.
- [ ] Dashboards distinguish `rabbitmq_detailed_queue_messages_unacked` from CLI `messages_unacknowledged`.
- [ ] Use appropriate Prometheus scraping rather than hammering the HTTP API.
- [ ] Maintain an incident runbook; never purge/delete queues merely to clean up dashboards.
- [ ] Close incidents by reconciling event IDs and business outcomes, not just Total=0.

## Self-Check Questions

1. If Ready=800 and Unacked=200, what is Total and what do the 200 Unacked messages indicate?
2. A consumer calls `basic.get(autoAck=false)` for 3 messages without ACKing; how do Ready, Unacked, and Total change?
3. Does `queue.declare-ok.message_count` reflect Ready or Total?
4. Why can Ready=0 still leave 5,000 messages unfinished in business terms?
5. When a consumer holding 10 Unacked loses its connection, why can Ready rise even though the producer published nothing new?
6. How does AMQP `autoAck=true` differ from Spring `acknowledge-mode=auto`?
7. Why can raising prefetch make the Ready chart look better without improving ACK throughput?
8. If a publisher uses a fanout exchange, can you sum the depths of two queues to count **unique `eventId`s**?
9. Why can Total decrease while ACK rate=0?
10. In RabbitMQ Prometheus detailed metrics, is the Unacked gauge named `messages_unacknowledged`?
11. Why shouldn't you apply `rate()` to the Ready gauge like a cumulative counter?
12. If Ready increases by 1,500 in 300 seconds, what is the average growth rate in messages/s?
13. With a backlog of 12,000, steady ACK throughput of 80/s, and incoming 50/s, what is the estimated drain time?
14. Can a queue with 10 Ready messages but an oldest pending age of 45 minutes violate SLA despite its small depth?
15. Why should you inspect `x-death` and DLQs when a source queue drops rapidly?
16. How do queue max-length limits differ between Ready and Total?
17. Besides RabbitMQ queue metrics, what data must you reconcile to confirm all business events were processed?

## References

- [RabbitMQ — Monitoring: Queue Metrics, Ready, Unacknowledged, Total](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ — RabbitMQ CLI: list_queues, messages_ready, messages_unacknowledged, messages](https://www.rabbitmq.com/docs/man/rabbitmqctl.8)
- [RabbitMQ — Queues: Message States and Queue Length](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch)
- [RabbitMQ — Consumers and Consumer Capacity](https://www.rabbitmq.com/docs/consumers)
- [RabbitMQ — Monitoring with Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus)
- [RabbitMQ — Management HTTP API Reference](https://www.rabbitmq.com/docs/http-api-reference)
- [RabbitMQ — Queue Length Limits and Overflow](https://www.rabbitmq.com/docs/maxlength)
- [RabbitMQ — Time-To-Live and Expiration](https://www.rabbitmq.com/docs/ttl)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [Spring AMQP — Asynchronous Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)
- [Spring Boot — RabbitMQ AMQP 0-9-1 Integration](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
