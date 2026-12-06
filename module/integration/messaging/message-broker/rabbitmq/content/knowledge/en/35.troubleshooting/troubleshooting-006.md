# Queue Backlogs: Distinguishing Absent, Slow, and Stalled Consumers

A dashboard reports that `orders.created.q` currently holds 75,000 messages and is growing by 2,000 messages/minute. Is the incident caused by **consumers being down**, **consumers running but processing too slowly**, or **consumers still connected yet unable to receive or ACK more messages**? Looking only at the `messages` column and blindly "scaling consumers to 50" can easily overload the database, trigger redelivery of unacknowledged messages, or exhaust broker memory. Accurate diagnosis requires reading **Ready + Unacked + consumer count + rates + application/broker state** over the *same time window*.

This lesson belongs to the **Troubleshooting** chapter of the RabbitMQ module. We will analyze backlogs across exchange, queue, consumer, connection/channel, Java Client, and Spring AMQP layers, then use Docker and a Java program with synthetic messages to reproduce all three symptoms. The material applies to asynchronous messaging systems using exchanges/bindings/routing, publisher confirms, consumer acknowledgements, retry/DLX, quorum queues, load limits, and clusters. This lesson never uses `purge` to "fix a backlog"; emptying a queue does not increase processing capacity.

> **Principle:** A queue backlog is a **symptom**, not a root cause. Before changing prefetch, concurrency, or queue counts, distinguish *undelivered messages* (**Ready**) from *delivered but unacknowledged messages* (**Unacked**), and then determine whether consumers are **absent**, **receiving and running slowly**, or **blocked by in-flight saturation, application locks, network issues, or queue/cluster state**.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Explain `messages_ready`, `messages_unacknowledged`, `messages`, and the ACK/NACK/redelivery lifecycle accurately.
2. Distinguish **zero consumers**, **active consumers with low throughput**, and **stalled or prefetch-saturated consumers** from metrics.
3. Use Management UI/API, `rabbitmqctl list_queues/list_consumers/list_channels/list_connections`, and Prometheus to locate the right queue/channel/consumer.
4. Interpret consumer capacity properly: **0% when no consumers exist; 100% can simply mean an idle queue**; never treat capacity as CPU percentage.
5. Separate bottlenecks in **application CPU/DB/API**, prefetch/concurrency, broker queue leaders, resource alarms, and networks.
6. Understand why RabbitMQ `connection.blocked` from memory/disk alarms primarily throttles **publishing**, rather than acting as a "consumer blocked flag."
7. Recognize closed channels caused by ACK timeouts, `unknown delivery tag`, privilege errors, heartbeat timeouts, cancelled consumers, or quorum queues losing majority.
8. Calculate backlog growth, net drain rate, and recovery time, and separate ACK/s from **unique business successes/s**.
9. Build a Java/Spring AMQP lab to verify absent, slow, and Unacked-stalled consumers.
10. Draft a safe incident runbook: isolate scope, shed load, fix the root cause, handle retry/DLQ, and verify zero lost or duplicated side effects.

## 2. Cause Map: Queue → Consumer → Downstream

```mermaid
flowchart LR
    P["Publisher\npublish + confirm"] --> E["Exchange / binding\nrouting"]
    E --> Q["Queue\nReady / Unacked"]
    Q --> C["Consumer subscription\nactive / prefetch"]
    C --> H["Java/Spring handler\nCPU / thread / GC"]
    H --> D["DB / HTTP API\npool / lock / quota"]
    D --> A["Business commit\nconsumer ACK"]
    Q -.-> OBS["Queue metrics"]
    C -.-> OBS2["Consumers/channels\nstate, prefetch"]
    H -.-> OBS3["Application spans/logs"]
    D -.-> OBS3
```

| Observation | Question It Answers | What It Cannot Answer |
|---|---|---|
| Ready | How many messages are waiting for delivery? | Which handler is taking too long? |
| Unacked | How many deliveries were sent but not yet ACKed? | Did the DB transaction commit? |
| Consumers | How many subscriptions does the broker see? | Are those subscriptions actively doing useful work? |
| ACK rate | How many ACKs per second does the broker receive? | How many **unique** business operations succeeded? |
| Consumer capacity | What fraction of time can the queue immediately deliver to consumers? | Consumer CPU usage or DB health. |
| Queue ingress | How fast are messages entering the queue? | Whether publisher attempts/confirm successes equal queue ingress. |
| Redeliveries/DLQ | Are retries, requeues, or failures happening? | Exact business attempt count. |
| RabbitMQ node alarms | Are broker resources over threshold? | Whether the Java client has a thread deadlock. |

**Never infer business success from `ACK/s` if consumers ACK prematurely**, and never assume data loss just because Ready is 0: messages may be Unacked, dead-lettered, expired via TTL, overflowed, or already consumed and ACKed.

## 3. Understanding Ready and Unacked States

A message inside an AMQP queue can transition as follows:

```mermaid
stateDiagram-v2
    [*] --> Ready: Enqueued via binding
    Ready --> Unacked: Deliver + manual ACK mode
    Unacked --> Completed: basic.ack
    Unacked --> Ready: basic.nack(requeue=true)\nor connection/channel close
    Unacked --> Rejected: basic.reject/basic.nack(requeue=false)
    Rejected --> DLQ: DLX if appropriately configured
    Ready --> Expired: TTL / overflow / policy
    Completed --> [*]
    DLQ --> [*]
    Expired --> [*]
```

| Metric | Semantics | Common Misconception |
|---|---|---|
| `messages_ready` | Messages **waiting to be delivered** to a consumer | "Low Ready = no backlog" |
| `messages_unacknowledged` | Messages **delivered, awaiting ACK** | "High Unacked = broker stopped delivering" |
| `messages` | Snapshot total of Ready + Unacked in the queue per RabbitMQ metrics | "`messages=0` = business definitely completed" |
| `message_stats.deliver_get` | Total delivery/get operations in the window | Not equivalent to unique business events |
| `message_stats.ack` | ACK events received in the window | Cannot prove side effects committed |
| `message_stats.redeliver` | Redeliveries | May reflect failover/connection loss or a retry storm |

With AMQP `autoAck=true`, the broker treats the message as accepted immediately upon delivery without waiting for business processing. In that mode, `Unacked` stays 0 even if the app **is slow or loses messages upon crashing**. In Spring AMQP, however, `acknowledge-mode: auto` means **the Spring container ACKs after the listener finishes successfully**; the word "auto" across these two layers **does not mean the same thing**.

### Example Snapshots That All Look Like "Lots of Messages"

| Queue | Ready | Unacked | Consumers | Hint |
|---|---:|---:|---:|---|
| `payments.q` | 10,000 | 0 | 0 | No active subscriptions |
| `email.q` | 9,800 | 200 | 4 | Consumers present; possibly full prefetch or slow processing |
| `image.q` | 0 | 800 | 8 | Dispatched to consumers; does not mean processing finished |
| `billing.q` | 8,000 | 0 | 4 | Consumers present but not receiving; check queue/active/capacity/permissions |
| `dead.q` | 3,000 | 0 | 0 | May **intentionally** have zero consumers as an investigative DLQ |

**For a DLQ/quarantine queue**, `consumers=0` can be **intentional design**, not an availability failure. Check the queue's role before attaching a worker to "drain the DLQ."

## 4. Three Quick Diagnostic Branches

```mermaid
flowchart TD
    S["Queue backlog growing steadily"] --> C{"Consumers = 0?"}
    C -->|Yes| ABS["BRANCH A: absent consumer\nCheck pod/process, subscription, auth/vhost"]
    C -->|No| U{"Unacked rising or near C × prefetch?"}
    U -->|Yes| B["BRANCH C: in-flight full / stalled ACK\nCheck handler, DB, threads, ACK timeout"]
    U -->|No| R{"ACK/s > 0 and below ingress?"}
    R -->|Yes| SL["BRANCH B: slow consumer\nCheck CPU, I/O, concurrency, broker queue leader"]
    R -->|No| N["Consumers present but not receiving\nCheck active/SAC, queue health, network, permissions"]
    ABS --> V["Correlate logs, config, metrics"]
    B --> V
    SL --> V
    N --> V
    V --> D["Change one variable, observe ACK + business success"]
```

This is an **investigative heuristic**, not a rigid law: a single queue can suffer a producer surge, slow consumer, and node alarm at once. Read **time series** over at least several minutes rather than a single 2-second snapshot.

### Symptom Matrix

| Signal | Absent (A) | Slow (B) | Stalled / Blocked (C) |
|---|---|---|---|
| `consumers` | Usually 0 | Usually > 0 | May be > 0 or churning |
| `Ready` | Grows if ingress > 0 | Grows when ingress > ACK/s | Can surge sharply when credits run out |
| `Unacked` | Usually 0 once old connections clear | Rises/fluctuates | Usually near `active consumers × prefetch` |
| `ACK/s` | 0 | >0 but too low | 0, near 0, or intermittent |
| `consumer capacity` | 0% | Often low when queue needs to deliver more | Low when prefetch/connection stalls delivery |
| App logs | No listener start/subscription logs | Slow handlers, downstream timeouts | Hung handlers, deadlocks, ACK exceptions |
| Direction | Start/register proper consumers | Optimize handler/downstream, scale with metrics | Unblock stall, fix ACK/prefetch/protocol |

**Exception:** After a connection holding Unacked messages drops, RabbitMQ may take time to detect the disconnect and requeue them; during the transition, `consumers=0` while Unacked is **not yet 0**. Snapshots never replace logs and timelines.

## 5. Capturing a Baseline over the Same Time Window

Before tuning configuration, record:

```text
UTC time           : 2026-11-28T12:00Z (illustrative timestamp)
Cluster / vhost    : orders / /
Queue name/type    : orders.created.q / quorum
Ready / Unacked    : 150000 / 800
Consumers          : 8
Prefetch           : 100 per consumer
Queue ingress rate : 1300/s
Deliver rate       : 600/s
ACK rate           : 520/s
Redeliver rate     : 70/s
DLQ ingress        : 30/s
Oldest message age : 10 min (if measured by application)
Consumer capacity  : 15% (UI/API snapshot)
Handler p95/p99    : 160/900 ms
DB pool / HTTP 429 : 90% / 5%
Broker alarms      : none
```

These numbers are a **purely hypothetical example**, not live data. In real measurements, record the **metric source and aggregation window**: RabbitMQ queue metrics, Prometheus `rate[5m]`, application spans, and node CPU may use different windows; mixing them leads to misinterpretation.

| Observation | Reasonable First Conclusion |
|---|---|
| Sustained ingress 1,300/s vs ACK 520/s | Queue backlog **will not drain** at current speed |
| Unacked 800 = 8 consumers × prefetch 100 | Delivery credits are likely exhausted; inspect handlers |
| Redelivery 70/s | Subtract duplicates/retries before estimating useful throughput |
| Handler p99 900ms + DB pool 90% | Downstream is likely the bottleneck |
| Broker alarms none | No broker memory/disk alarm seen; **does not prove** queue leader/IO is healthy |

**Never change multiple parameters at once.** If you raise consumers, prefetch, and DB pool size together and ACK/s rises, you will not know which change fixed the root cause.

## 6. Backlog Growth and Drain Time Formulas

During intervals free of TTL, drops, DLX, or purges, considering successfully processed events:

\[
\frac{\Delta B}{\Delta t} \approx \lambda_{\text{enqueued}} - \mu_{\text{ACK}}
\]

Here \(B\) is the queue backlog, \(\lambda_{\text{enqueued}}\) is queue ingress/s **after exchange routing**, and \(\mu_{\text{ACK}}\) is ACK/s. With NACK/requeue, DLX/TTL, and consumer redeliveries, additional flows must be modeled; this is an **approximation for steady workloads**, not an exact accounting identity.

Example workload:

```text
Current backlog B0         = 180,000
New incoming to this queue = 500 messages/s
Successful processing rate = 600 messages/s
Net drain                  = 100 messages/s
Time to clear backlog      = 1800 s ≈ 30 min
```

If ingress rises to 700/s while consumers stay at 600/s, the backlog **grows by 100/s** and has **no finite drain time**. Merely having "active consumers on the queue" is insufficient.

### Distinguishing Queue Backlog from Business Backlog

If a message is redelivered 3 times or a single publish fans out to 3 queues, delivery count differs from unique business event count. To measure recovery SLO, compare:

- Queue Ready/Unacked declining over time.
- **Unique `eventId`s** committed in business state over time.
- Retry/DLQ/dead-letter, timeout, and discard counts.
- Publisher confirms/returns/outbox age.

**Purge resets queue depth to 0 but turns a business backlog into data loss.** Only use purge in labs with synthetic data or under explicit data-deletion approval.

## 7. Branch A — Absent Consumers: `consumers=0`

**Typical signature:**

```text
Ready = 85000
Unacked = 0
Consumers = 0
Ingress rate = 300/s
Deliver rate = 0/s
ACK rate = 0/s
Consumer capacity = 0%
```

When zero consumer subscriptions exist on the right queue/vhost, RabbitMQ has nowhere to push deliveries. Yet this is **not necessarily** a RabbitMQ failure: the app may be stopped, subscribed to the wrong queue, blocked by auth/vhost/permission errors, crash-looping, or looking at a DLQ intentionally lacking consumers.

### Low-Risk Verification Checklist

1. **Right queue/vhost?** `/` and `orders` are distinct virtual hosts; two identically named queues across vhosts **are not the same queue**.
2. **Intended purpose?** Regular work queues need consumers; a retry delay queue or DLQ may intentionally have zero consumers.
3. **Any running instances?** Check service processes, Kubernetes Pods, Deployment desired/ready counts, and Spring health/readiness.
4. **Actual subscriptions?** Check Management UI Consumers or `rabbitmqctl list_consumers -p <vhost>`.
5. **Active AMQP connections/channels?** An app can connect cleanly while its listener is disabled or misconfigured.
6. **App startup errors?** Auth failures, `ACCESS_REFUSED`, `NOT_FOUND` queue, `PRECONDITION_FAILED` declare conflicts, TLS handshake errors, wrong credentials.
7. **Closed or cancelled channels?** Declare errors, ACKing wrong tags, exclusive consumer conflicts, or broker cancellations can deactivate listeners.
8. **Recent deploy or scale-to-zero?** KEDA/HPA rules, Spring profiles, application feature flags, or rollout changes.

### Root Cause and Evidence Table

| Root Cause | Typical Evidence | Remediation |
|---|---|---|
| No consumer deployment | 0 Pods ready, queue `consumers=0` | Restore workload; roll back broken image/config |
| Wrong vhost | App connected on `dev`, queue exists in `/` | Fix vhost mapping and user permissions |
| Wrong queue name | Listener subscribes to `orders.create.q`, queue is `orders.created.q` | Fix contract/config; do not create duplicate queues casually |
| Queue not provisioned | `NOT_FOUND - no queue ...`, container retrying | Provision topology with an account holding `configure` permission |
| Auth/TLS error | `ACCESS_REFUSED`/handshake exception, no connection | Fix Secret/cert/CA; never disable TLS verification |
| Declare conflict | `PRECONDITION_FAILED inequivalent arg ...` | Compare queue type/durable/DLX/arguments; plan a proper migration |
| Exclusive consumer | `ACCESS_REFUSED`/exclusive conflict on registration | Clarify ownership; avoid opening conflicting extra consumers |
| Listener disabled | `autoStartup=false`, stopped registry | Start the intended listener via controlled lifecycle |
| KEDA/HPA scale-to-zero | Pods=0 despite queued messages | Fix scaler thresholds, `minReplica`, connections, or auth |
| Plugin/queue unavailable | Missing queue leader, lost quorum | Restore queue membership before scaling consumers |

**Never conclude RabbitMQ is "swallowing messages without delivering" before checking consumer count.** If consumers=0 while publishers keep sending, backlog growth is expected durable queue behavior.

### Spring AMQP: Running Pod with No Subscriber

Example:

```java
@RabbitListener(
    id = "orders-work-listener",
    queues = "orders.created.q",
    autoStartup = "false")
public void onOrder(String payload) {
    processBusinessEvent(payload);
}
```

A Pod may report `Running/Ready` because its HTTP health endpoint responds, while `@RabbitListener(autoStartup="false")` **never starts the consumer**. If an application deliberately toggles listeners for maintenance, instrument **listener registry state** and dedicated readiness checks instead of trusting Pod status alone.

Properties to verify in Spring Boot:

```yaml
spring:
  application:
    name: orders-consumer
  rabbitmq:
    addresses: ${RABBITMQ_ADDRESSES:localhost:5672}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: ${RABBITMQ_VHOST:/}
    listener:
      type: simple
      simple:
        auto-startup: true
        missing-queues-fatal: true
        prefetch: 20
        concurrency: 2
```

This is an illustrative Spring Boot 3.5 configuration, **not a complete production template**. If using DMLC, inspect `spring.rabbitmq.listener.direct.*` rather than changing `simple.*` and expecting it to apply. `missing-queues-fatal: true` enables fail-fast behavior when topology is absent; environments using dynamically declared queues may require a different intentional strategy.

## 8. Consumer Count Differs from Application Instance Count

One container can spawn multiple RabbitMQ consumers; one connection can hold many channels; one `@RabbitListener` can run multiple consumer threads. Conversely, a **Running Pod** guarantees zero registered consumers.

```text
3 application pods
  each pod SimpleRabbitListenerContainer concurrency=4
  -> up to roughly 12 consumer subscriptions for that listener/queue.

1 application pod, DMLC consumersPerQueue=2, listening to 3 queues
  -> roughly 6 consumer subscriptions.

3 Pods Running but listener autoStartup=false
  -> 0 consumer subscriptions.
```

To confirm **actual** consumers, read directly from the broker and compare against expected topology. For Single Active Consumer (**SAC**) queues, `consumers=8` still yields **only one active consumer**; the remaining seven act as standby failover rather than providing 8-way parallel processing.

### Consumer Cancellation and Network Events

AMQP `basic.cancel` halts **new** deliveries to a subscription, though previously dispatched deliveries may remain in-flight. When a connection or channel closes, RabbitMQ can requeue Unacked messages upon detecting the disconnect. A listener repeatedly cancelling and re-registering causes consumer counts to bounce `0 ↔ N`, increases redeliveries, and delays draining. Inspect **consumer register/cancel/churn time series**, not just instantaneous counts.

## 9. Branch B — Consumers Present but Processing Slowly

**Example:**

```text
Ready = 40000 (growing ~300/s)
Unacked = 30–80
Consumers = 4
Prefetch = 30
Incoming queue rate = 500/s
ACK rate = 200/s
Handler mean = 20 ms, p99 = 900 ms
CPU app = 30%; DB pool pending = 65%
```

These consumers **are working**: ACK/s > 0 and messages leave the queue steadily. Because \(\mu < \lambda\), Ready rises. The bottleneck may be app compute, DB transactions, HTTP dependencies, queue leader/disk, or worker count. **Simply raising prefetch is not always the right fix.**

### Locating Where Latency Sits

| Stage | Symptom | How to Measure |
|---|---|---|
| RabbitMQ dispatch | High Ready, low Unacked, low consumer capacity | Queue metrics, consumer activity, network |
| Thread scheduling | Handler starts late after delivery, full thread pool | JVM thread dumps, executor queue gauges |
| Deserialization/validation | Rising CPU/GC, parser exceptions | Application spans, CPU profiler |
| Database | High query p95, pool pending/lock waits | JDBC/Hikari metrics, slow query logs |
| Downstream API | High HTTP p99, 429/503, open circuit breakers | HTTP client timers, status codes |
| Business transaction | Slow DB commit, lock contention | Transaction logs/spans |
| ACK path | Handler finishes yet Unacked does not drop | Channel errors/ACK callbacks/connections |
| Broker resources | High disk IO/CPU/leader load, slow dispatch | Node metrics, alarms, quorum status |

### Validating Hypotheses Using Throughput

Suppose a handler executes **sequentially** with mean service time \(S=40\,\text{ms}\). One ideal consumer achieves \(1/S \approx 25\) messages/s. Four consumers yield roughly 100/s; if ingress is 250/s, backlog grows. Reaching 250/s ideally requires around **10 active consumers**, but you should only scale if the database/API has headroom and message ordering allows it.

Real systems face retries, I/O queuing, p95/p99 tails, GC, and CPU limits, so benchmark and measure **business success/s**. Never use a back-of-the-envelope formula as a blind production concurrency setting.

### When Does Raising Prefetch Help?

If Ready is large while Unacked stays **very low**, consumers sit waiting for deliveries or suffer network RTT/ACK pipelining overhead; raise `prefetch` in small increments (1→5→20) while holding concurrency fixed, and watch **ACK/s, p95/p99, Unacked, heap/GC, and consumer capacity**. If ACK/s does not improve while Unacked climbs, revert prefetch.

### When Does Adding Concurrency Help?

When handlers are independent, downstream resources have headroom, active consumers are saturated, and ACK/s scales across `C=2→4→8` tests, bounded scaling works well. However, if the DB pool is saturated or downstream returns 429s, adding consumers only increases waiting and retries. On SAC queues, adding consumers merely adds idle standbys.

### When Does Adding More Queues Help?

If a single queue leader/hot path is saturated while app workers sit idle and raising concurrency fails to increase ACK/s, consider sharding workloads across multiple queues (hashing a stable business key). Each quorum queue replica has hot-path throughput limits; adding queues adds independence, provided ordering, routing, replica placement, and per-queue fairness are preserved. **Do not fan out every message to all shards** just to "spread load."

## 10. Branch C — Stalled Consumers: Unacked Near Prefetch

A manual-ACK consumer may stay registered with an open TCP socket yet **receive no more deliveries** because its prefetch credits are exhausted:

```text
Consumer A:
  prefetch = 10
  Unacked on its channel ≈ 10
  Handler A waiting on a 120-second DB lock

Broker:
  Ready = 100000
  Consumers = 1
  Unacked = 10
  ACK rate = 0
  -> No further deliveries until ACKs/credits free up.
```

**This is usually backpressure working as intended:** RabbitMQ refuses to flood a consumer that has not finished existing work. Bumping prefetch from 10 to 500 will not cure a DB deadlock: it only moves 490 more messages from Ready to Unacked, consumes client/broker memory, and leaves **business throughput near 0**.

### Common Causes of a "Frozen" Consumer

- Thread deadlock or an unreleased synchronized lock.
- Exhausted JDBC/Hikari connection pool, locked queries, or runaway transactions.
- HTTP calls lacking timeouts, hung dependencies, or in-handler retry loops.
- Java thread pool/executor starvation preventing listeners from scheduling.
- Long JVM GC pauses, OOM/CPU throttling, or thread dumps filled with `WAITING`/`BLOCKED`.
- ACKs sent on the wrong channel or with an invalid delivery tag → broker closes the channel.
- Long-running handlers hitting ACK timeout (depending on RabbitMQ version/queue type) → consumer cancelled/channel closed, messages requeued.
- Half-open TCP connection lingering on the broker before heartbeat timeout triggers.
- Prefetch set too small on high-RTT links, starving consumers of credits even when handlers aren't truly hung.
- SAC/consumer priority preventing this subscription from being selected even with `count > 0`.

### Strongest Evidence Set

1. **Broker:** Ready/Unacked time series, `list_channels messages_unacknowledged prefetch_count consumer_count`.
2. **App:** active handler count, per-handler duration, JVM thread dumps, DB pool pending count, external API timeouts, GC, and CPU.
3. **Logs:** channel shutdowns, `PRECONDITION_FAILED - unknown delivery tag`, or consumer acknowledgement timeouts.
4. **Timeline:** Unacked stays flat across multiple scrape windows while ACK/s sits near 0.

**Unacked near C × P** signals **possible** prefetch saturation rather than absolute proof: consumers may have differing P values, channels can host multiple subscriptions, the queue may have just drained, or prefetch may be mid-change. Verify **effective per-consumer prefetch** before concluding.

## 11. Beware of Two Different Meanings of "Blocked"

In RabbitMQ, **two distinct phenomena** use similar words:

| Term | Mechanism | Impact |
|---|---|---|
| **Consumer receives no more deliveries** | Prefetch exhausted, or queue/connection/network/handler stalled | Ready may climb while Unacked stays high |
| **AMQP connection `blocked`/`blocking`** | Memory/disk resource alarm or flow control targeting **publishing connections** | Publishers are throttled/paused; consumer-only connections continue |

**RabbitMQ memory/disk alarms do not intentionally block consumer-only connections.** Per RabbitMQ docs, cluster-wide alarms tell brokers to **stop reading from publishing connections** so consumers have breathing room to drain queues. Because AMQP permits sharing one connection for publishing and consuming, flows can interfere in practice; best practice is to **separate publisher and consumer connections** where appropriate.

```mermaid
flowchart LR
    AL["Broker disk/memory alarm"] --> BLOCK["Block publishing connections"]
    BLOCK --> PUB["Publisher sends delayed\nconfirm timeout/blocked"]
    Q["Existing queued messages"] --> CON["Consumer-only connection\nstill drains queue"]
    CON --> ACK["ACK releases resources"]
    ACK -.-> AL
```

When an incident report reads "consumer blocked," never look at `list_connections state=blocked` and assume RabbitMQ blocked consumer handlers. Always ask: **"Blocked on which side, and by what condition?"**—application threads, prefetch, listener active flag, broker queue leader, or a blocked publisher connection.

### Connection States and Alarms

```bash
rabbitmq-diagnostics alarms
rabbitmqctl list_connections name state channels send_pend
rabbitmqctl list_channels name consumer_count messages_unacknowledged prefetch_count
```

If one node raises a resource alarm, publishers on other nodes in the cluster can also be blocked. Queue ingress then drops; any **existing backlog** must still be diagnosed on the consumer side, while **publish latency** stems from alarms/backpressure.

## 12. Consumer Capacity: Use as a Hint, Never as Proof

RabbitMQ defines **consumer capacity** (formerly *consumer utilisation*) as the **fraction of time a queue is able to immediately deliver messages to consumers**.

| Consumer Capacity | What It Can Suggest | What Not to Assume |
|---|---|---|
| **0%** | **No consumers** attached to the queue | "Consumer CPU is 0%" |
| **100%** | Consumers present and queue can deliver immediately; **or the queue has no traffic** | "Consumers can handle any traffic peak" |
| **20–80%** | Queue is sometimes unable to deliver immediately due to prefetch/processing/network | "Just raise concurrency" |
| **Sharp drop during bursts** | Consumers cannot absorb deliveries fast enough during spikes | "Broker is definitely broken" |

This metric helps decide whether to **add consumers or raise prefetch**, but never replaces application metrics. An idle queue shows 100% capacity without proving it can handle 10,000 messages/s.

### Reading Capacity in Context

1. Measure queue ingress and ACK rate in the same window.
2. Check actual consumer counts and active flags (especially SAC).
3. Track Ready and Unacked over time.
4. Check prefetch and app handler durations.
5. If capacity is low while app/DB have headroom → step up C/P gradually.
6. If capacity is low because handlers time out or DB pool is 100% → fix downstream first.

**High consumer capacity does not guarantee low end-to-end latency**; a queue with Ready=0, Unacked=1,000, and 2-minute handlers will still breach business SLOs.

## 13. Slow Consumers Due to Downstream Dependencies: Java/Spring Evidence

An AMQP consumer is often just the entry point of a multi-step business transaction:

```mermaid
sequenceDiagram
    participant R as RabbitMQ
    participant C as Spring listener
    participant DB as Database
    participant API as HTTP provider
    R->>C: delivery, Unacked +1
    C->>DB: begin / SELECT FOR UPDATE
    DB-->>C: waiting on lock
    Note over C,DB: Handler incomplete
    C->>API: request (if applicable)
    API-->>C: timeout/429/503
    C->>DB: commit upon processing success
    C->>R: ACK after commit
```

Application metrics to collect:

| Metric/Log | What It Distinguishes |
|---|---|
| `rabbit.handler.active` | How many handlers are currently executing |
| `rabbit.handler.duration` p95/p99 | Consistently slow handlers vs rare spikes |
| Hikari `connections.active/pending` | Pool exhaustion vs slow queries |
| HTTP `client.requests` p95/status | Downstream rate limiting or outages |
| Java thread dumps | `BLOCKED`/`WAITING` threads or deadlocks |
| GC pauses, heap, CPU throttling | JVM resource stalls |
| `business.events.success_total` | Unique successful transactions, not delivery counts |
| `business.events.duplicate_total` | Redelivery idempotency suppression |
| `rabbit.listener.retries_total` / DLQ | Retry storms or poison messages |

**Never dump raw message bodies or headers containing tokens/PII into logs** just to debug a backlog. Stick to redacted `eventId`/`schemaVersion`, routing key, queue, consumer instance, and trace ID (without putting message IDs into Prometheus labels).

## 14. `rabbitmqctl` and `rabbitmq-diagnostics` Commands to Isolate Scope

First confirm the **cluster, node, and vhost**. Run the CLI on a RabbitMQ node or authorized operator environment. All commands below are **read-only** and neither delete queues nor ACK messages.

### 14.1. Queue Snapshot

```bash
# Inspect queue states in vhost /.
rabbitmqctl list_queues -p / \
  name type state messages_ready messages_unacknowledged consumers

# Filter/view listed queues; dots in queue names
# do not affect the AMQP vhost.
rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged consumers
```

**How to read output:**

- `consumers=0` → check Branch A first.
- `Ready>0, Unacked>0, low ACK/s` → check Branch B or C and inspect actual per-consumer prefetch.
- `state=down` or unavailable queue → do not blame slow app code; inspect queue leader/quorum/cluster state.
- Two snapshots 30–60 seconds apart show whether Ready is climbing or draining, though **they do not replace rate counters**.

### 14.2. Consumer Subscriptions

```bash
rabbitmqctl list_consumers -p /
```

Lists each consumer subscription with its queue, channel PID, consumer tag, ACK mode, prefetch, and arguments. For SAC queues, also check the **active flag** in the Management UI/HTTP API because **consumer count can exceed 1 while only one subscription is active**. Never assume `list_consumers` returns identical column sets/ordering across every RabbitMQ version.

### 14.3. Channel In-Flight, Prefetch, and ACK Protocol Errors

```bash
rabbitmqctl list_channels \
  name vhost consumer_count messages_unacknowledged prefetch_count
```

**Scenario:** A channel showing `consumer_count=1`, `messages_unacknowledged=25`, `prefetch_count=25` for several minutes with zero ACKs indicates prefetch exhaustion or a stalled handler. However, if a channel hosts multiple consumers, these values are channel-scoped; cross-check `list_consumers` for per-consumer prefetch.

### 14.4. Connections and Broker Alarms

```bash
rabbitmqctl list_connections name state channels send_pend
rabbitmq-diagnostics alarms
rabbitmq-diagnostics status
rabbitmqctl cluster_status
```

If memory/disk alarms or `state=blocked` appear, inspect **publisher connections and broker resources** alongside consumer health. Check connection/client properties so you don't confuse consumer and publisher connections from the same service. OS file descriptor quotas, process limits, and connection churn can also block consumers from opening new connections.

### 14.5. Quorum Queues and Clusters

```bash
# Use only when orders.created.q is an existing quorum queue.
rabbitmq-queues quorum_status -p / orders.created.q

# Before restarting a RabbitMQ node:
rabbitmq-diagnostics check_if_node_is_quorum_critical
```

A queue lacking majority or a leader cannot serve normal traffic; **adding consumers fixes nothing**. On a 3-node cluster with a 3-member quorum queue, losing two members requires restoring majority or executing a controlled DR runbook. Never run `force_reset` or `forget_cluster_node` recklessly.

### 14.6. Limitations of CLI Snapshots

CLI commands capture instantaneous state. They do **not** reveal p99 handler durations, DB lock waits, or business successes. Distinguishing slow from stuck requires **time series paired with app logs and traces**. Avoid polling CLI commands over hundreds of thousands of queues continuously for monitoring; use Prometheus or filtered Management API calls.

## 15. RabbitMQ Management UI and HTTP API

With `rabbitmq_management` enabled, open **Queues and Streams → select vhost/queue** and inspect:

1. Queue type, state, leader, and members (as displayed by UI/version).
2. **Ready, Unacked, Total**, and message bytes.
3. **Consumers** and consumer capacity.
4. **Publish, deliver/get, ACK, and redelivery rates** (distinguishing queue ingress from publisher attempts).
5. Consumer details: consumer tag, channel, active flag, prefetch, ACK mode, connection identity.
6. Queue arguments/policies: TTL, DLX, max-length, SAC, quorum delivery limit.

### Querying JSON by Vhost and Queue

```bash
# Run only against an authorized broker management endpoint.
# Vhost "/" must be URL-encoded as "%2F".
# Use env vars instead of putting real passwords into shell history.
curl --fail --silent \
  --user "${RABBITMQ_USERNAME}:${RABBITMQ_PASSWORD}" \
  "http://127.0.0.1:15673/api/queues/%2F/diag.orders.q"

# With jq:
curl --fail --silent \
  --user "${RABBITMQ_USERNAME}:${RABBITMQ_PASSWORD}" \
  "http://127.0.0.1:15673/api/queues/%2F/diag.orders.q" |
  jq '{
    name, vhost, type, state,
    messages, messages_ready, messages_unacknowledged,
    consumers, consumer_capacity,
    incoming: .message_stats.publish_details.rate,
    delivered: .message_stats.deliver_get_details.rate,
    ack: .message_stats.ack_details.rate,
    redeliver: .message_stats.redeliver_details.rate
  }'
```

**API JSON responses may omit optional metric fields** depending on queue type, lack of recent traffic, RabbitMQ version, or sample window. Missing or `null` **must never be silently read as 0**. For detailed consumer state, query the Management API consumers/channels endpoints with appropriate vhost permissions and inspect actual payloads.

### Caution with Management UI "Get Messages"

The UI's **Get messages** button invokes `basic.get` with a chosen ACK/requeue mode. It is **not always a read-only inspection**: it can alter delivery counts, disrupt ordering, or settle messages. In production, rely on masked metadata/logs/tracing context; if payload extraction is required, enforce proper authorization and PII controls rather than clicking Get or Purge on live queues just to "take a look."

## 16. Prometheus: Observing Trends Instead of Single Snapshots

The RabbitMQ Prometheus plugin exposes aggregated metrics at `/metrics` and per-object metrics on request at `/metrics/detailed`. To inspect individual queues, request the proper families:

```bash
# Aggregated node-level metrics:
curl --fail 'http://127.0.0.1:15693/metrics'

# Per-queue gauges (Ready, Unacked, Total):
curl --fail \
  'http://127.0.0.1:15693/metrics/detailed?family=queue_coarse_metrics'

# Actual consumer count:
curl --fail \
  'http://127.0.0.1:15693/metrics/detailed?family=queue_consumer_count'

# ACK/delivery/redelivery counters per queue:
curl --fail \
  'http://127.0.0.1:15693/metrics/detailed?family=queue_delivery_metrics'
```

**`/metrics/detailed` returns empty if no valid family/filter is provided**; that does not mean RabbitMQ has no queues or no messages. Filter by `vhost=...` when needed to limit cardinality; on clusters with many queues, configure targeted scraping and watch metric overhead.

### Practical PromQL Queries

The metric names below follow those published by the RabbitMQ Prometheus plugin. Adjust `job`, `vhost`, and `queue` labels for your environment and watch out for duplicate/stale node scrape targets:

```promql
# Per-queue Ready and Unacked gauges.
rabbitmq_detailed_queue_messages_ready{job="rabbitmq-queues"}
rabbitmq_detailed_queue_messages_unacked{job="rabbitmq-queues"}

# Registered consumer count.
rabbitmq_detailed_queue_consumers{job="rabbitmq-queues"}

# 5-minute ACK rate: reflects queue settlement speed.
rate(
  rabbitmq_detailed_queue_messages_acked_total{
    job="rabbitmq-queues"
  }[5m]
)

# Redelivery rate: spots retry/reconnect storms.
rate(
  rabbitmq_detailed_queue_messages_redelivered_total{
    job="rabbitmq-queues"
  }[5m]
)

# Delivery rate (manual-ACK).
rate(
  rabbitmq_detailed_queue_messages_delivered_ack_total{
    job="rabbitmq-queues"
  }[5m]
)
```

**Never compute `rate(messages_ready[5m])` as ACK/s**: Ready is a gauge, whereas `messages_acked_total` is a counter. Never put dynamic `messageId` or `eventId` values into Prometheus labels due to unbounded cardinality. When computing cluster-wide queue metrics, verify which node exports each queue/leader and deduplicate before summing so you don't double-count across scrape targets.

### Recommended Dashboard Matrix

| Panel | Formula/Source | What It Detects |
|---|---|---|
| Per-queue Ready/Unacked | Two-series gauge | Waiting on broker vs waiting on handler/ACK |
| Per-queue consumers | Gauge + registration events | Absent consumers or churn |
| ACK vs delivery vs ingress | Counter rates | Drain capacity vs inflow/retries |
| Redelivery/DLQ | Counter rates | Poison loops or reconnects |
| Consumer capacity | Supported Management UI/API/metrics | Immediate delivery availability |
| Handler p95/p99 | Spring Actuator/Micrometer | CPU/DB/API bottlenecks |
| DB pool + HTTP status | Hikari/HTTP metrics | Downstream load |
| Broker alarms/queue leaders | Node/queue monitoring | Resource limits and cluster health |
| Oldest business event age | Controlled app message timestamp/eventId | True SLO lag (never inferred from Ready alone) |

### Alerts Must Not Rely Solely on Queue Depth

An alert like `Ready > 10,000 for 5m` will completely miss **Unacked=100,000 and ACK=0**. Combine alerts across:

- Non-zero backlog with `consumers=0` beyond a grace period on work queues.
- Ready rising continuously while **successful ACK rate remains below ingress**.
- Unacked stuck near its ceiling with ACK rate near 0.
- Oldest message age/SLO exceeding threshold.
- Spikes in redelivery or DLQ rates.
- Queues lacking majority/leader or active node alarms.

Thresholds should be workload-specific with **deduplication/hysteresis** to avoid alert storms during brief rolling restarts.

## 17. Prefetch and Concurrent Consumers: Tune by Measurement

Prefetch caps how many unacknowledged deliveries RabbitMQ lets each consumer hold. With RabbitMQ AMQP 0-9-1:

```java
// RabbitMQ Java Client, called before basicConsume on the channel.
channel.basicQos(20); // Per consumer (per RabbitMQ semantics).
channel.basicConsume("orders.created.q", false, deliveryCallback, cancelCallback);
```

Unlike some AMQP brokers, RabbitMQ applies `prefetch_count` **per consumer** under per-consumer QoS. Since RabbitMQ **4.3**, legacy global/per-channel prefetch is **deprecated and disabled by default**; do not design new code around `basicQos(n, true)`. Setting `prefetch=0` is unlimited and risks letting clients hoard Unacked messages; quorum queues also enforce internal caps protecting the Raft log.

### Matching Changes to Observed Symptoms

| Measurement | Try Adjusting | What to Avoid |
|---|---|---|
| High Ready, near-zero Unacked, idle handlers, low consumer capacity | Raise P gradually (1→5→20), check network/dispatch | Jumping straight to P=1,000 |
| Unacked ≈ C×P, high handler p99, DB pool 100% | Reduce contention, add timeouts, rate-limit downstream | Raising P/C to pile up more Unacked |
| ACK/s scales linearly with C, DB has headroom | Scale C=2→4→8 with measurement | Ignoring total in-flight memory budget |
| ACK/s flat as C grows, single queue leader core maxed | Consider queue sharding / multiple leaders | Fanning one event out to every shard |
| SAC queue, active=1, consumers=8 | Multiple shards + SAC per shard if ordering allows | Assuming 8 consumers work in parallel |
| Retry/requeue loop | Fix exception handling, cap retries, use DLX/backoff | Scaling C and amplifying the retry storm |

With `C` consumers and prefetch `P`, the theoretical in-flight budget is roughly `C × P` per listener instance; across multiple pods, multiply by pod count. This bounds **in-flight deliveries**, not concurrent business functions. A 1 MiB payload × 100 consumers × P=100 creates roughly 10 GiB of raw in-flight data before overhead—enough to trigger OOMs or broker pressure.

### Choosing Between Simple and Direct Containers in Spring AMQP

| Aspect | SMLC | DMLC |
|---|---|---|
| Concurrency settings | `concurrency` and `max-concurrency` | `consumers-per-queue` |
| Execution model | Listener executor threads, internal hand-off queue | RabbitMQ Java Client dispatch threads |
| Multiple queues | One listener can consume multiple queues | Configured consumers per queue |
| Common pitfalls | Starved listener executor, sluggish dynamic scaling | Insufficient dispatch executor threads |
| Tuning | Pin min=max when benchmarking, step up gradually | Compute total `queues × consumersPerQueue × pods` |

Example Spring config:

```yaml
spring:
  rabbitmq:
    listener:
      type: simple
      simple:
        acknowledge-mode: auto
        prefetch: 20
        concurrency: 3
        max-concurrency: 6
        default-requeue-rejected: false
```

**Spring `acknowledge-mode: auto` ACKs upon listener success**, so Unacked reflects deliveries still owned by the container (barring custom async/batch semantics). `default-requeue-rejected=false` must pair with a DLX/failure policy; never copy it into production without one or you risk dropping poison messages.

## 18. ACK/NACK and Channel Errors That Make Consumers Vanish

AMQP delivery tags are **valid only on the receiving channel**. A Java consumer hitting an ACK bug sees:

```text
PRECONDITION_FAILED - unknown delivery tag 42
```

Typical causes:

- ACKing the same delivery tag twice.
- ACKing on a **different channel** from the one that delivered the message.
- Using `multiple=true` when worker threads finish **out of order**, accidentally ACKing unfinished deliveries.
- Reusing a stale `deliveryTag` saved before a channel reset/recovery onto a newly recovered channel.

When the channel closes, unACKed deliveries can be **requeued**; subscriptions on that channel vanish, driving consumer churn and redeliveries. **Never "fix" this with `autoAck=true`**, as that simply swaps protocol errors for message loss on crashes.

### Consumer Acknowledgement Timeout: Version-Dependent

RabbitMQ uses a timeout to prevent consumers from holding Unacked messages forever. In **RabbitMQ 4.3+**, current documentation states **delivery acknowledgement timeouts apply only to quorum queues**; releases prior to 4.3 behaved differently. The default timeout is typically **30 minutes** and configurable; with AMQP 0-9-1 in 4.3+, expiring consumers may be cancelled (if the client supports notifications) or the channel closed with `PRECONDITION_FAILED`, returning messages to the queue for redelivery.

**Do not bump the timeout to hours** just to mask a DB deadlock. For legitimately long jobs, design chunked work, idempotent checkpoints, leases, or application heartbeats, tune timeouts per queue type, and account for node/channel restarts. Verify docs for your deployed RabbitMQ version.

### Negative ACK / Requeue Loops

```java
try {
    handle(delivery.getBody());
    channel.basicAck(delivery.getEnvelope().getDeliveryTag(), false);
} catch (Exception failure) {
    // Requeue=false: requires DLX/DLQ if errors must be retained.
    channel.basicNack(delivery.getEnvelope().getDeliveryTag(), false, false);
}
```

Calling `basicNack(tag, false, true)` repeatedly on an unrecoverable exception (such as invalid schema) triggers a **redelivery storm**: high delivery/s yet near-zero successful ACK/s. Design retries with **backoff, max attempts, DLX, policies, and idempotency** rather than infinite immediate requeues.

## 19. Quorum Queues, Single Active Consumer, and Leader Availability

### Quorum Queues Replicate Data, Not Arbitrary Parallelism

A quorum queue has a **leader and followers**; a single queue/leader hot path has finite concurrency limits. Adding 100 consumers will not raise throughput if the bottleneck sits on leader disk/CPU or Raft replication/network. In a 3-member quorum, losing two members leaves the queue **without majority**, and no consumer count can rescue it.

```bash
rabbitmq-queues quorum_status -p / orders.created.q
rabbitmq-diagnostics alarms
rabbitmqctl cluster_status
```

### Single Active Consumer

If a queue sets `x-single-active-consumer=true`:

- Only **one active consumer** receives deliveries at any time.
- Other consumers remain subscribed strictly for failover, **not parallel execution**.
- If the active consumer slows down or hangs, Ready climbs even with `consumers=10`.
- Scaling consumers from 10 to 100 only creates more idle standbys, not 10× throughput.

Inspect the consumer **active flag**, locate the node/process holding the active subscription, and check handler duration/prefetch. When both per-key ordering and parallelism are needed, consider **sharding queues by a stable key**, using SAC per shard alongside idempotency.

### Quorum Delivery Limits, DLX, and Retained Messages

Quorum queues enforce a **delivery limit** to stop poison messages from redelivering infinitely. Once exceeded, messages are dead-lettered or dropped per DLX/overflow configuration; with at-least-once dead-lettering, messages may stay retained on the source queue while transfer to the target queue completes. Hence:

- Inspect **queue type, policies, DLX bindings, and DLQ depth**, not merely Ready/Unacked.
- Never treat messages leaving the source queue as proof of business completion.
- A retry queue with zero consumers can be an intentional TTL delay stage.
- If a backlog stems from an unavailable DLX target or lost quorum, scaling work consumers helps nothing.

### Disk, Memory, and Flow Control

Resource alarms can block publishers **cluster-wide**, while high disk I/O latency on a queue leader or network partitions slow or halt queue availability. Inspect broker schedulers, disk metrics, quorum leaders/members, and queue metrics. Never run `purge` to clear a disk alarm without understanding RPO/retention and obtaining approval; instead throttle producers, expand storage, or restore majority.

## 20. Docker Lab: Reproducing Three Queue Backlog Patterns

This lab uses a **local single-node** RabbitMQ instance, **non-durable** queues, and synthetic data. The goal is not to benchmark production quorum throughput, but to **read RabbitMQ telemetry** across three scenarios:

- **Absent:** publish 100 messages with no consumer attached.
- **Slow:** consumer takes 250ms per message and ACKs afterward → Ready drains steadily.
- **Stalled from missing ACKs:** consumer takes 5 deliveries and deliberately omits ACKs → Unacked=5 and remaining Ready messages stall.

**Important:** The example queue is non-durable and Docker runs with `--rm` and no mounted volume. All data is **strictly for lab use** and vanishes when the container stops.

### 20.1. Starting the Local Broker

```bash
docker run --rm -d \
  --name rabbitmq-backlog-lab \
  -p 127.0.0.1:5673:5672 \
  -p 127.0.0.1:15673:15672 \
  -p 127.0.0.1:15693:15692 \
  -e RABBITMQ_DEFAULT_USER=backlog_lab \
  -e RABBITMQ_DEFAULT_PASS=local_lab_only \
  rabbitmq:4-management

docker exec rabbitmq-backlog-lab \
  rabbitmq-plugins enable rabbitmq_prometheus

docker exec rabbitmq-backlog-lab rabbitmq-diagnostics status
```

Endpoints: AMQP `127.0.0.1:5673`, Management UI `http://127.0.0.1:15673`, Prometheus `http://127.0.0.1:15693/metrics`. Host ports bind strictly to **loopback**; credentials are **demo-only and unsafe for production**.

### 20.2. Java Project and Dependency

Use Java 17+ with a Spring Boot parent/BOM and:

```xml
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

This transitively provides `com.rabbitmq:amqp-client`. Alternatively, add `com.rabbitmq:amqp-client` directly in a standalone Maven/Gradle project using a version aligned with tested release notes/BOM. The class below uses only the RabbitMQ Java Client without starting a Spring context:

```java
package example.rabbitbacklog;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;

public final class BacklogLab {
    private static final String EXCHANGE = "diag.events";
    private static final String QUEUE = "diag.orders.q";
    private static final String ROUTING = "orders.created";
    private static final int PREFETCH = 5;

    private static ConnectionFactory factory() {
        ConnectionFactory f = new ConnectionFactory();
        f.setHost("127.0.0.1");
        f.setPort(5673);
        f.setVirtualHost("/");
        f.setUsername(System.getenv("RABBITMQ_USERNAME"));
        f.setPassword(System.getenv("RABBITMQ_PASSWORD"));
        return f;
    }

    private static void topology(Channel ch) throws Exception {
        // Lab-only topology: non-durable exchange and queue.
        ch.exchangeDeclare(
                EXCHANGE, BuiltinExchangeType.DIRECT, false);
        ch.queueDeclare(QUEUE, false, false, false, null);
        ch.queueBind(QUEUE, EXCHANGE, ROUTING);
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Use: publish | fast | slow | stalled");
        }
        String mode = args[0];
        if (!mode.equals("publish") && !mode.equals("fast")
                && !mode.equals("slow") && !mode.equals("stalled")) {
            throw new IllegalArgumentException("Unknown lab mode");
        }

        try (Connection connection = factory().newConnection("backlog-lab");
             Channel ch = connection.createChannel()) {
            topology(ch);
            if (mode.equals("publish")) {
                // Emit synthetic messages only; no PII.
                ch.confirmSelect();
                for (int i = 0; i < 100; i++) {
                    byte[] body = (
                            "eventId=FAKE-" + i + ";orderId=ORDER-DEMO")
                            .getBytes(StandardCharsets.UTF_8);
                    var props = new AMQP.BasicProperties.Builder()
                            .contentType("text/plain")
                            .messageId("FAKE-" + i)
                            .build();
                    ch.basicPublish(
                            EXCHANGE, ROUTING, false, props, body);
                }
                ch.waitForConfirmsOrDie(10_000);
                System.out.println("Published 100 synthetic messages.");
                return;
            }

            ch.basicQos(PREFETCH);
            ch.basicConsume(
                    QUEUE, false, // manual ACK, not AMQP autoAck.
                    (consumerTag, delivery) -> {
                        long tag = delivery.getEnvelope().getDeliveryTag();
                        String id = delivery.getProperties().getMessageId();
                        System.out.printf(
                                "DELIVER mode=%s tag=%d messageId=%s%n",
                                mode, tag, id);

                        if (mode.equals("stalled")) {
                            // DELIBERATELY OMIT ACK in lab:
                            // 5 deliveries in-flight => broker stops delivering.
                            return;
                        }

                        if (mode.equals("slow")) {
                            try {
                                Thread.sleep(250); // Simulate slow I/O.
                            } catch (InterruptedException ex) {
                                Thread.currentThread().interrupt();
                                // Skip ACK so delivery requeues
                                // when channel/connection closes.
                                return;
                            }
                        }

                        // Once handler completes, ACK on the SAME channel.
                        ch.basicAck(tag, false);
                    },
                    consumerTag -> System.out.println(
                            "CANCELLED: " + consumerTag));

            System.out.println(
                    "Consumer running, press ENTER to stop.");
            System.in.read(); // Run with interactive console.
        }
    }
}
```

**Code Explanation:**

- `publish` sends 100 synthetic messages; `basicPublish` sets `mandatory=false` because the topology is explicitly declared. It uses publisher confirms to confirm broker acceptance, though this **does not validate business commits**; production code should enable `mandatory=true` + returns.
- `fast` ACKs immediately without artificial delay.
- `slow` simulates 250ms of I/O before ACKing; with a single sequential callback, max throughput is roughly **4 messages/s** minus overhead.
- `stalled` deliberately **skips ACKing** the first five messages; the broker exhausts credits (`prefetch=5`). This simulates **missing ACKs** rather than a real DB deadlock, producing identical Ready/Unacked/ACK telemetry on RabbitMQ.
- `System.in.read()` keeps the consumer alive until you press Enter and requires an interactive console. For CI/headless execution, replace it with an automated test harness.
- Closing the connection/channel causes RabbitMQ to requeue `stalled` Unacked messages (possibly after a brief delay). Real consumer apps must support redelivery and idempotency.

**Lab Limitations:** No retries, DLX, DB transactions, or HA. Never copy the "skip ACK" pattern onto real data queues. For production error handling, implement bounded retries, DLQs, and application monitoring.

### 20.3. Preparing the Terminal

On Linux/macOS shells:

```bash
export RABBITMQ_USERNAME=backlog_lab
export RABBITMQ_PASSWORD=local_lab_only
```

Run `BacklogLab.main("publish")` or `BacklogLab.main("slow")` from your IDE with the matching argument. When launching via Maven exec plugin, Gradle, or JAR, ensure the RabbitMQ Java Client dependency is on the classpath; exact commands depend on your build setup.

### 20.4. Scenario A: Absent Consumer

1. Start no consumers.
2. Run `BacklogLab publish` once.
3. Inspect the queue:

   ```bash
   docker exec rabbitmq-backlog-lab rabbitmqctl list_queues -p / \
     name messages_ready messages_unacknowledged consumers
   ```

4. Expected output:

   ```text
   diag.orders.q     Ready ~100   Unacked 0   Consumers 0
   ```

5. Management UI reports consumer capacity around **0%** for a queue with zero consumers.

**Conclusion:** The queue stores messages normally, with no listener attached. Fix by starting a consumer on the **right vhost/queue**, or confirm whether the queue is an intentional consumerless DLQ/delay queue.

### 20.5. Scenario B: Slow Consumer

1. With roughly 100 Ready messages in the lab queue, run `BacklogLab slow` in an interactive console.
2. At ~250ms per message, **ACK/s is around 4** excluding overhead.
3. After 5 seconds, Ready drops by roughly 20 while Unacked fluctuates within prefetch 5.
4. Inspect Management rate charts: **ACK/s > 0** and Ready drains slowly; if producers were sending 10/s, Ready would **still grow ~6/s**.
5. Press Enter to stop the consumer.

Exact numbers vary with OS scheduling, host load, and snapshot timing; do not expect exact second-by-second Ready counts.

### 20.6. Scenario C: Consumer Stalled by Missing ACKs

1. Ensure the lab queue holds messages (re-run `publish` with fake data if drained).
2. Start `BacklogLab stalled` and watch the consumer subscribe and take initial deliveries.
3. Take a snapshot:

   ```bash
   docker exec rabbitmq-backlog-lab rabbitmqctl list_queues -p / \
     name messages_ready messages_unacknowledged consumers

   docker exec rabbitmq-backlog-lab rabbitmqctl list_channels \
     name consumer_count messages_unacknowledged prefetch_count
   ```

4. Expected: **Consumers=1, Unacked≈5, ACK rate≈0, Ready > 0**. Because `prefetch=5`, the broker **stops delivering** until ACKs arrive.
5. Press Enter to close the connection; observe Unacked messages returning to Ready upon disconnect/requeue.
6. Run `BacklogLab fast` and watch all 100 synthetic messages drain cleanly.

**Key takeaway:** When Unacked hits the prefetch limit and ACK=0, **raising prefetch will not fix handler correctness**. Fix missing ACKs, swallowed exceptions, or DB deadlocks first. Disconnecting consumers causes redeliveries, proving why production apps need idempotency.

### 20.7. Cleaning Up the Lab

```bash
# ONLY stop the disposable container created for this lab.
docker stop rabbitmq-backlog-lab
```

Because the container runs with `--rm` and no mounted volume, lab data is removed automatically. **Never run `purge_queue` or delete production PVCs/volumes** to imitate lab cleanup.

## 21. Spring AMQP: Safely Instrumenting a Slow Listener

With Spring Boot 3.5 / Spring AMQP 3.x, choose **one consistent acknowledgement strategy**:

- **Spring `AUTO`:** The container ACKs after the listener succeeds; exceptions route to the configured error handler/retry/requeue policy. Never invoke `basicAck` manually in this mode.
- **Spring `MANUAL`:** The listener directly calls ACK/NACK on the **exact channel that delivered the message**. Use when strict transaction-boundary or recovery control is required.
- **Spring `NONE`:** AMQP automatic acknowledgement (does not wait for handler); use only when at-most-once semantics are acceptable.

### 21.1. Bounded Listener Configuration

```yaml
spring:
  application:
    name: orders-consumer
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: ${RABBITMQ_VHOST:/}
    listener:
      type: simple
      simple:
        acknowledge-mode: manual
        prefetch: 10
        concurrency: 2
        max-concurrency: 2
        default-requeue-rejected: false

management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
```

**Prerequisites:** Declaring `acknowledge-mode: manual` **requires every listener path to issue an explicit ACK or NACK** rather than merely returning. Rejecting failures with `requeue=false` requires a DLX/DLQ or equivalent error sink; otherwise messages are dropped. This sample assumes topology (queue, exchange, permissions) is provisioned ahead of time and Micrometer/Actuator registries are enabled.

### 21.2. Separating Business Transactions from AMQP Settlement

A listener instrumented with a Micrometer `Timer` and safe logging:

```java
package example.rabbitbacklog;

import com.rabbitmq.client.Channel;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.io.IOException;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrdersManualAckListener {
    private static final Logger log =
            LoggerFactory.getLogger(OrdersManualAckListener.class);

    private final MeterRegistry meters;
    private final OrdersBusinessService businessService;

    public OrdersManualAckListener(
            MeterRegistry meters, OrdersBusinessService businessService) {
        this.meters = meters;
        this.businessService = businessService;
    }

    @RabbitListener(
            id = "orders-created-worker",
            queues = "orders.created.q")
    public void consume(Message message, Channel channel)
            throws IOException {
        var props = message.getMessageProperties();
        long tag = props.getDeliveryTag();
        String eventId = props.getMessageId();
        Timer.Sample sample = Timer.start(meters);
        String result = "success";
        try {
            // businessService.processOnce runs transactionally,
            // committing DB + eventId dedup before returning.
            businessService.processOnce(eventId, message.getBody());
        } catch (Exception error) {
            result = "failed";
            log.error(
                    "Failed processing eventId={} queue=orders.created.q",
                    eventId, error);
            // Only NACK when business processing fails;
            // DLX must be configured to retain failed messages.
            channel.basicNack(tag, false, false);
            return;
        } finally {
            sample.stop(Timer.builder(
                    "orders.listener.business.duration")
                    .tag("result", result)
                    .register(meters));
        }

        // Only ACK after the business transaction commits.
        // If ACK fails due to connection loss, the message may
        // redeliver, so processOnce must be idempotent.
        channel.basicAck(tag, false);
    }
}
```

In this snippet, `OrdersBusinessService` is a business service **you must implement** (for example, `@Transactional` JDBC/JPA inserting an inbox row with `UNIQUE(eventId)`, applying side effects, and committing). Never accept `eventId=null` as a deduplication key: enforce message contracts and **reject/quarantine** messages missing IDs.

**Crucial detail:** The catch block wraps only business handling, never grouping `basicAck` inside the same catch to fall back to `basicNack` with the same tag if the ACK partially transmitted. An ACK failure represents an **unknown settlement outcome** handled via reconnect/reconciliation, never an unconditional ACK/NACK retry.

### 21.3. Metrics That Distinguish Slow vs Blocked

```text
orders.listener.business.duration_seconds{result="success"}
orders.listener.business.duration_seconds{result="failed"}
HikariCP pending/active connections
JVM blocked/waiting threads
HTTP client p95/p99 + 429/503
RabbitMQ queue Ready/Unacked, ACK/s, redelivery/s
Spring listener container active/consumer count
Business event unique-success rate/inbox dedup count
```

Micrometer metric `orders.listener.business.duration` is exported with backend-specific naming and suffixes; verify the exact `/actuator/prometheus` output before writing alert rules. Never attach `eventId` as a metric tag; use controlled logs and traces to correlate IDs.

### 21.4. When a Handler "Hangs" on an HTTP Call

Verify timeouts across **three layers**:

1. **Connection timeout:** opening TCP/TLS to the dependency cannot wait forever.
2. **Read/response timeout:** stop waiting gracefully if the dependency stalls mid-response.
3. **Overall request/transaction deadline:** multi-retry calls need a bounded total deadline.

On failure, separate **transient** errors (timeouts/503) from **permanent** ones (invalid schema/auth failure), applying backoff + jitter, attempt caps, or DLQ routing. Never put `while(true)` immediate retries inside a listener: it pins Unacked credits and hammers the DB/API nonstop.

## 22. Post-Deploy, Scaling, and Autoscaling Incidents

### Pod Ready Does Not Prove Consumers Subscribed

An HTTP readiness endpoint only shows the web server returned 200; the RabbitMQ listener may still be:

- Unstarted (wrong Spring profile, feature toggle, or `autoStartup=false`).
- Cancelled or missing its queue/vhost.
- Retrying connections due to TLS, auth, or network errors.
- Subscribed with a deadlocked executor.
- Holding a full prefetch window without ACKing.

For accurate health checks, expose **listener registration/active state and last-success timestamps**, while avoiding overly aggressive liveness probes that spark **restart storms** during brief broker failovers. Separate **app-process liveness** from **readiness to process business messages**.

### KEDA/HPA: Scaling on Ready Alone Misleads

An autoscaler seeing `messages_ready=0` may scale down pods even while workers still hold `messages_unacknowledged=1000`. Killing pods mid-flight forces redelivery and recreates the backlog. Scale using **Ready, Unacked, oldest age, ACK success rate, and downstream headroom** paired with cooldowns and max replicas.

| Condition | Appropriate Action |
|---|---|
| Work queue has high Ready, `consumers=0` from 0 replicas | Restore scaler/replicas/credentials |
| App crash-looping continuously | Fix config/memory/probes; do not scale blindly |
| High Unacked, handlers blocked on DB | Investigate DB; do not add more consumers |
| Active handlers have headroom and ACK/s scales with C | Canary-scale C/pods within budget |
| SAC queue has only `active=1` | Do not expect standby replicas to add throughput |

### Poison Messages Introduced by a New Deployment

If a newly deployed parser breaks on older message schemas, listeners rapidly NACK/requeue; dashboards show high delivery rates alongside **business success=0**. Roll back the parser or deploy backward-compatible parsing, isolate poison events into DLQ/quarantine, and replay after fixing. Scaling consumers mid-storm only accelerates failures.

## 23. Timeline When a Consumer Loses Its Connection

AMQP clients rely on heartbeats, and brokers take time to detect dead TCP sockets. A killed process or network drop **does not always** clear consumer counts and Unacked immediately within the same snapshot.

```mermaid
sequenceDiagram
    participant C as Java Consumer
    participant R as RabbitMQ
    participant M as Metrics/Monitor
    R->>C: Deliver tags 1..20
    M->>R: Snapshot: consumers=1, Unacked=20
    Note over C: Network partition / process crash
    M->>R: May still show in-flight briefly
    R--xC: Detect disconnect / heartbeat timeout
    R->>R: Requeue unacknowledged deliveries
    M->>R: Consumers drop, Ready climbs back
    Note over R,M: Recovery timing varies by queue type/version
```

If an app restarts rapidly, a new consumer can subscribe right as old messages requeue. Deliveries arrive with `redelivered=true`, including events that already modified the DB before the crash. Hence **inbox `UNIQUE(eventId)`** and post-commit ACKs are mandatory for critical workflows.

### Logs to Correlate

- RabbitMQ: connection closed, missed heartbeats, channel exceptions, consumer cancelled, delivery ACK timeout.
- Kubernetes: Pod restarts, `OOMKilled`, evictions, rollouts, node drains, DNS/network policy updates.
- Spring: `SimpleMessageListenerContainer` consumer restarts, auth failures, missing queues, listener exceptions.
- Java: `ShutdownListener`, `Recoverable` connection recovery logs (when enabled), thread dumps, GC logs.
- Business: `eventId`/`traceId`, side-effect status, inbox/outbox tables.

**Observation limit:** seeing `consumers=0` with Ready=100,000 cannot distinguish "never had consumers" from "consumers crashed moments ago"; check historical time series and deployment timelines.

## 24. Troubleshooting Queue Leaders, Networks, and Connections

Not every backlog stems from application handlers:

| Symptom | Hypothesis | How to Verify |
|---|---|---|
| Quorum queue has no leader or minority | Queue unavailable | `quorum_status`, `cluster_status`, Raft members |
| High node disk latency, hot queue leader | Broker dispatch/replication stalled | Disk p99, node scheduler, quorum stats |
| Scaling consumers doesn't raise ACK/s while app is idle | Single-queue hot path or transport bottleneck | Leader CPU/processes, network/channels, shard test |
| Connections exist but zero subscriptions | Wrong queue/vhost/TLS/permissions/listener disabled | `list_connections`/`list_consumers`, logs |
| High TCP `send_pend` | Socket output not draining fast enough | `list_connections send_pend`, network, client reads |
| Active alarms, publish timeouts | Resource alarm blocking publishers | `rabbitmq-diagnostics alarms`, blocked notifications |
| Auth/permission errors | Consumer denied queue read access | RabbitMQ logs and permissions |
| High channel churn | Channel errors, redeclares, or ACK protocol bugs | `list_channels` time series, app shutdown logs |
| Consumer priority / SAC | Certain subscriptions sit idle | Consumer active flags and priorities |
| Broker out of disk | Disk alarm, unavailable queues | Free disk space, PV/CSI events, node logs |

### Quorum Queues Differ from Classic Queues

An unreplicated **classic queue** becomes unavailable if the node hosting it goes down. A **quorum queue** stays available while a majority of members remain online—experiencing only a brief leader-election pause—but halts if majority is lost. In neither case does **adding consumer pods** restore unavailable queue data.

RabbitMQ Streams rely on **consumer offsets and retention** with different lag metrics; never apply standard AMQP Ready/Unacked rules to streams without checking stream protocols and consumer types. For RabbitMQ Super Streams, inspect lag per partition/shard.

### Beware Using Consumer ACK Timeouts as a "Quick Fix"

Timeouts force stuck deliveries back to other workers, but if the previous handler **is still executing side effects**, the same message may run concurrently on two workers after timeout or reconnect. Downstream requires **transactional idempotency/fencing**; a timeout is not an exactly-once lock.

## 25. Incident Runbook: Diagnose First, Modify Second

When a business queue backlog surges, on-call responders need a concrete **decision checklist** instead of blindly tweaking settings:

### Minutes 0–5: Scope and Preserve Evidence

1. Record **UTC time, cluster, node, vhost, queue name/type, version**, business impact, and queue ownership.
2. Check **exchanges and bindings** to confirm you are measuring the right queue and traffic; rising Ready can come from **a new publisher misrouting load** rather than consumer changes.
3. Capture baseline **Ready, Unacked, Total, Consumers, Consumer Capacity, ingress/deliver/ACK/redelivery/DLQ rates**, each tagged with timestamp/window.
4. Check node alarms, cluster majority, K8s Pods/Services, app error rates, and downstream DB/HTTP health.
5. **Never purge, delete PVCs, shrink quorum membership, enable `autoAck=true`, or scale consumers unboundedly.**

### Minutes 5–15: Pick One Branch

| Branch | Required Evidence | Lowest-Risk Action |
|---|---|---|
| **A — Absent consumers** | Consumers=0, pod/restart/connection/listener errors | Fix process/config/vhost/permissions so listeners re-register |
| **B — Slow consumers** | ACK/s > 0 yet < ingress, handlers running, high p95/p99 | Pinpoint app/DB/API bottleneck; canary-tune C/P if headroom exists |
| **C — Stalled consumers** | Unacked ≈ C×P, ACK ≈ 0, hung handlers, timeouts or ACK errors | Fix deadlocks/timeouts/ACK bugs; cap retries |
| **Broker/queue unavailable** | Quorum lacks majority, queue down, disk issue | Safely restore broker/queue members/storage |
| **Retry storm/poison messages** | Redeliveries ≈ deliveries, high DLQ/retries, low success | Quarantine poison events, bounded retry/DLX |

### Minutes 15–30: Controlled Recovery

1. Measure **DB/API/broker capacity** to decide whether to throttle ingress or boost throughput. If producers can safely slow down, apply **producer rate limits/backpressure** while an **outbox keeps messages durable** for later replay.
2. When adjusting consumers or prefetch, change **one parameter at a time**, canary across a few pods/queues, and monitor ACK/s, p99, Unacked, memory, and DB quotas.
3. For stalled listeners, fix the cause and perform a **graceful restart** once quorum and app readiness look good, expecting Unacked redeliveries.
4. Inspect **dead-letter behavior, delivery limits, and retry topology** before reintroducing failed events. Never blindly "replay all DLQ" onto an already struggling queue.
5. Verify **Ready+Unacked falling** alongside **unique business successes rising**, not simply `consumers > 0`.
6. Log every change and timestamp in the incident timeline; roll back if business success stalls, latency worsens, or duplicate side effects appear.

### Recovery Verification Phase

| Criterion | Evidence |
|---|---|
| Proper consumer registration | Expected consumer count/active flags, healthy channels, no cancel churn |
| Stall resolved | Steady ACK/s, improved handler p95/p99 and DB pool |
| Healthy broker | Zero alarms, intact queue/cluster majority |
| Backlog draining | Ready/Unacked trending downward, net drain > 0 |
| Zero business data loss | Outbox/inbox/audit and `eventId` reconciliation |
| No retry storm | Stable redelivery and DLQ rates |
| Normal SLO | Oldest business event age back below threshold |

**Never close an incident just because queue depth dipped for one minute**: it can drop from TTL, overflow, DLX moves, or shifting Ready into Unacked. Always reconcile business records.

## 26. Fix the Root Cause, Not Surface Appearances

| Root Cause | Correct Fix | Risk to Control |
|---|---|---|
| Consumer deployment down | Restore Pods/VMs/processes and listener registration | Reconnect storms, cold caches |
| Wrong vhost/queue/ACL | Fix config/secrets/least-privilege permissions | Accidentally declaring wrong new queues |
| Heartbeat/TLS connection drops | Fix network/certs and recovery | Unknown publisher confirms, redeliveries |
| Prefetch too low with app headroom | Raise P modestly and measure | Client memory, unfair dispatch |
| Concurrency too low | Add C/pods within budget | DB/API quotas, excess connections/channels |
| DB lock contention / full pool | Tune queries/transactions, curb arrivals/retries | Changing prefetch won't fix SQL locks |
| Downstream 429/503 | Backoff+jitter retries, circuit breakers, rate caps | Thundering herd, stale messages |
| Listener omits ACKs | Fix handler/transaction boundaries and idempotency | Redelivery bursts after restart |
| Consumer ACK timeout | Chunk long work, checkpoint, tune appropriate timeout | Concurrent duplicate execution |
| Single Active Consumer | Shard by stable business key if parallelizable | Ordering guarantees, key remapping |
| Hot quorum leader | Spread queues, rebalance leaders, check disk | Raft replication overhead |
| Lost quorum | Restore majority/DR; **never force-reset** | Data safety |
| Broker memory/disk alarm | Add capacity/throttle producers, let queues drain | Never purge live business data |
| Poison message loop | Cap retries, route to DLX/DLQ, fix schema | Controlled replay |
| Unbounded burst queue | Admission control, producer quotas, capacity planning | TTL/overflow silently dropping messages |

### Why You Shouldn't Immediately Spin Up "More Consumers"

Suppose a queue holds 1 million orders, the DB safely handles 1,000 writes/s, and producers enqueue 1,500/s. Launching 100 more consumers drives the DB pool to 100% and sparks retries; business success stays capped at 1,000/s (or drops), making backlog growth even faster. You must **reduce arrival rate or expand real DB capacity**, not just multiply worker counts.

## 27. Capacity Sizing and Drain Planning

Suppose a queue has:

```text
Current backlog (unique business events) = 500,000
New enqueues from producers              = 1,200 events/s
Current unique successful processing      = 900 events/s
Desired recovery time                     = 30 min = 1,800 s
```

The backlog currently grows by roughly 300/s. To drain 500,000 events in 30 minutes **while 1,200/s continue arriving**:

\[
\mu_{\text{needed}} \ge 1200 + \frac{500000}{1800}
\approx 1478\text{ events/s}
\]

If the database sustains at most 1,300 writes/s, no amount of RabbitMQ concurrency tuning can hit 30 minutes unless you cut ingress or scale/redesign downstream.

### Estimating Active Workers

If sequential handlers average \(S=35\,\text{ms}\), an ideal worker handles roughly \(1/0.035 \approx 28.6\) events/s. Minimum ideal active handlers:

\[
C_{\text{ideal}} \approx \lceil 1478 \times 0.035 \rceil = 52
\]

**This is purely a lower-bound heuristic** using mean service time with zero CPU/DB/network contention. Always measure tail latency and headroom; adding 52 workers does nothing if the DB still caps out at 1,300 writes/s.

### Rates You Must Separate

| Rate | When Valid for Drain Math? |
|---|---|
| Queue ACK/s | Close to drain only when ACKing **post-business-success**, with minimal duplicates and no drops/deletes |
| Queue deliver/s | **No**: includes redeliveries and unfinished items |
| Publisher attempts/s | **No**: includes unroutables and retries |
| Queue enqueued/s | True inflow into the queue |
| Business unique-success/s | Best metric for business recovery planning |
| DLQ/rejected/s | Track separately since these are not successes |

### Never Apply Little's Law to Unbounded Growing Queues

Little's Law \(L=\lambda W\) applies to systems in **steady state** over consistent measurement boundaries. When arrivals chronically exceed completions, no steady state exists; plugging in a fixed \(W\) to "calculate optimal prefetch" is invalid. First achieve \(\mu > \lambda\), then size C and P around SLOs and cost.

### Producer-Side Backpressure

For Java/Spring AMQP publishers, throttling sends via **rate limits** or pausing outbox dispatch by policy lets queues drain while **the outbox durably retains events** for later emission. Never disable publisher confirms or downgrade messages to at-most-once to cut ingress. During RabbitMQ memory/disk alarms, inspect `connection.blocked` events and reconcile producer timeouts/`UNKNOWN` outcomes via the outbox.

## 28. Case Studies: Six Scenarios, Six Different Fixes

### A. Docker Image Update Stops Listener Startup

Post-deploy, `Ready=120,000`, `Unacked=0`, `consumers=0`. All 4 Kubernetes Pods are Running, yet Spring logs print `NOT_FOUND - no queue 'orders.created.q' in vhost 'prod'`. The actual queue lives in vhost `/orders`.

**Diagnosis:** Absent consumers caused by **wrong vhost/topology config**, not slow handlers. **Fix:** correct the vhost/secret, verify permissions and listener registration; no prefetch tuning needed. Run a synthetic smoke test and verify `consumers > 0` and rising ACK/s.

### B. Email API 429s Build a Backlog

`Ready=50,000`, `Unacked=200`, `consumers=20`, `ACK/s=150`, ingress 400/s. App logs show email provider 429 responses, in-handler retries without backoff, and full thread pools.

**Diagnosis:** Consumers are active but throttled downstream; elevated Unacked reflects sleeping retries. **Fix:** enforce rate limits matching provider quotas, add backoff+jitter, circuit breakers, and DLQ routing as needed; lower concurrency if exceeding quotas. Track **successful emails/s** and oldest age.

### C. One Deadlocked Handler Exhausts Prefetch

`Ready=10,000`, `Unacked=5`, `consumers=1`, `prefetch=5`, `ACK/s≈0`. Thread dumps reveal a lock cycle.

**Diagnosis:** Consumer stalled in application code. **Fix:** fix the deadlock, roll out cleanly, and expect redeliveries when channels close. **Never** bump prefetch from 5 to 500 and declare victory.

### D. Single Active Consumer Masks Limited Workers

Queue shows `consumers=12` yet only **one active flag**. Ordering by `customerId` is required; sequential handlers take 100ms against 100/s ingress.

**Diagnosis:** SAC caps single-queue throughput around 10/s with sequential handlers; standbys provide zero parallelism. **Fix:** if domain rules allow, shard by `customerId` with one SAC per shard, validating ordering, cutover, and deduplication. Simply raising `consumersPerQueue` fails.

### E. Consumer Count Flapping on ACK Timeouts

Ready/Unacked oscillate wildly while `redelivery/s` climbs; logs show `PRECONDITION_FAILED` from ACK timeouts or unknown delivery tags. Scaling pods only grew the backlog faster.

**Diagnosis:** Protocol bugs or long-running handlers causing repeated channel closes and requeues. **Fix:** fix ACK tags/channel lifecycle, align timeouts with queue type/version, extract long-running work, and add idempotency rather than scaling blindly.

### F. Unhealthy Quorum Leader / Replicas

Three-node cluster, 3-member quorum queue, two nodes down. App shows `consumers=20`, yet Ready grows, ACK/s is low, or queue errors report unavailable. RabbitMQ alarms/cluster logs confirm lost quorum majority.

**Diagnosis:** Queue/cluster availability issue, not consumer sizing. **Fix:** protect the surviving node and restore quorum members via runbook/DR; never force-reset or wipe PVCs just to get "3 Ready Pods." After recovery, verify client reconnects, `UNKNOWN` publisher confirms, and business event reconciliation.

## 29. Anti-Patterns That Turn Backlogs into Data Incidents

| Mistake | Why It Is Dangerous | Better Alternative |
|---|---|---|
| Reading `messages` without separating Ready/Unacked | Blurs undelivered vs unacknowledged | Track both gauges, consumer count, and ACK rate |
| "10 Pods = 10 consumers" | Listeners may fail to register, or SAC activates only 1 | Inspect `list_consumers` and active flags |
| High Ready → set prefetch 1,000 | Shifts backlog into Unacked, spikes memory/blast radius | Investigate handlers/ACKs first |
| High Unacked → enable AMQP `autoAck=true` | Silently loses messages on app crashes | ACK after commit; bound prefetch |
| Treating `Spring acknowledge-mode=auto` as AMQP autoAck | Confuses settlement semantics across layers | Verify mode at the exact layer |
| Treating consumer capacity as CPU% | Measures broker readiness to deliver immediately, not CPU | Cross-check Ready/ACK/app metrics |
| Capacity 100% → "ready for peak load" | Idle queues also report 100% | Load-test representative bursts |
| `connection.blocked` → "broker is blocking consumers" | Alarms target publishing connections | Separate publisher and consumer TCP connections |
| Increasing C when DB pool is 100% | Deepens downstream queues and timeouts | Tune DB, apply rate limits and budgets |
| Treating `delivery/s` as `success/s` | Redeliveries and retries can dominate deliveries | Measure unique business success/s + ACK |
| Infinite immediate NACK requeues | Poison messages trigger retry storms | Backoff, max attempts, DLX/DLQ |
| ACKing on another channel | `PRECONDITION_FAILED`, channel closes | ACK on exact channel/tag |
| `multiple=true` with out-of-order multithreaded completions | ACKs unfinished deliveries | ACK tags individually or track ordered settlement |
| Raising `consumer_timeout` indefinitely | Masks deadlocks and stuck handlers | Chunk work, checkpoint, pick sane timeouts |
| Restarting all Pods to "refresh connections" | Requeue storms, quorum loss, duplicate processing | Rolling restart safely with quorum checks |
| Purging queues for a green dashboard | Deletes real business messages | Recovery plan, outbox/DLQ/replay |
| Ignoring DLQs because main queue emptied | Failed events simply moved; business still failed | Monitor retry/DLQ alongside main queue |
| Starting a DLQ consumer blindly | Reprocesses poison payloads en masse | Bounded manual replay post-fix |
| Scaling consumers on a minority quorum queue | Queue cannot serve traffic | Restore Raft majority |
| Omitting vhost when inspecting consumers | Inspects wrong queue sharing the same name | Explicitly specify cluster/vhost/name |
| Trusting Pod Running = active listener | `autoStartup`, connections, or permissions can fail | Verify actual subscription and readiness |
| Skipping handler p95/p99 | Averages hide tail latency stalls | Instrument Timers, DB/API latencies |
| Dumping raw payloads/tokens to logs | Leaks PII and secrets | Use metadata allowlists and fake fixtures |
| Putting `eventId` in Prometheus labels | High cardinality overwhelms TSDB | Keep `eventId` in controlled traces/logs |
| Comparing before/after snapshots across differing traffic | Misattributes depth changes | Compare same-window ingress/ACK trends |
| Optimizing ACK/s while omitting idempotency | Fast ACKs alongside double charges | DB inbox/`UNIQUE(eventId)` + reconciliation |

## 30. Self-Check Questions

1. How do `messages_ready` and `messages_unacknowledged` differ?
2. Ready=100,000, Unacked=0, consumers=0 points toward which branch?
3. Why is `consumers=0` sometimes intentional for a DLQ or delay queue?
4. When `consumers=10` yet only one consumer is active, what queue feature should you inspect?
5. What does 0% consumer capacity strictly mean?
6. Does 100% consumer capacity guarantee consumers are fast enough for traffic spikes?
7. If sustained ACK/s=100 and queue enqueued/s=400 with no other flows, roughly how fast does the backlog grow per second?
8. If Ready=0 and Unacked=2,000, can you conclude business processing is finished?
9. How does AMQP `autoAck=true` differ from Spring AMQP `acknowledge-mode=auto`?
10. When Unacked hovers near `C×P` and ACK/s is near 0, what should you inspect first?
11. Why does raising prefetch from 10 to 1,000 fail to resolve a DB deadlock?
12. Why does a `blocked` publisher connection not mean RabbitMQ intentionally paused consumer-only connections?
13. Which traffic direction do RabbitMQ memory/disk alarms primarily block?
14. Which CLI command lists consumer subscriptions inside a vhost?
15. Which CLI command inspects channel Unacked and prefetch values?
16. Which CLI command checks a quorum queue's leader and members?
17. Why doesn't adding consumer Pods fix a quorum queue lacking majority?
18. Which Prometheus metric gives the Ready gauge, and which gives the ACK counter?
19. Why shouldn't `rate(messages_ready[5m])` be used as ACK/s?
20. Why can `/metrics/detailed` return empty without a family parameter?
21. How does RabbitMQ react when a consumer callback ACKs a bad delivery tag?
22. After a client loses network connectivity, do Unacked messages return to Ready **instantly**?
23. Why is an idempotent inbox needed after redelivery?
24. As of current docs for RabbitMQ 4.3+, which queue type applies the consumer acknowledgement timeout?
25. If a legitimate business handler runs longer than 30 minutes, should you simply raise timeouts indefinitely?
26. Why are very high delivery rates paired with very high redelivery rates a bad sign?
27. When the DB connection pool is exhausted, should you scale RabbitMQ concurrency or investigate downstream first?
28. When a SAC queue has 8 standby consumers, does throughput multiply by 8?
29. If one producer fans out to three queues, how can queue ingress compare to publisher attempts?
30. If queue depth falls due to TTL/DLX, does that mean business success increased?
31. To drain a 500,000 backlog in 30 minutes under 1,200/s ingress, roughly what minimum useful throughput/s is needed?
32. If the downstream DB caps at 1,300 writes/s, can prefetch tuning alone hit the Question 31 target?
33. Why should you never wipe a PVC/PV on a stalled quorum queue?
34. What signals separate **absent consumers** from **recently crashed consumers awaiting heartbeat detection**?
35. Why must DLQs, outboxes, and unique business `eventId`s be monitored when resolving backlogs?
36. Which failure does an alert checking only `Ready > 10,000` miss?
37. Why shouldn't `messageId` become a Prometheus label?
38. When consumer ACK/s climbs without unique processed events/s rising, what should you suspect?
39. Why shouldn't Management UI `Get messages` be used casually to inspect production payloads?
40. What defines a **properly and safely recovered** backlog incident?

**Short answer hints:** (1) undelivered vs delivered-not-yet-ACKed; (2) Branch A, no subscriber; (3) intentional error-storage or delay queue; (4) SAC and active flag; (5) no consumers attached; (6) no, idle queues also show 100%; (7) grows ~300/s; (8) no; (9) ACK immediately on delivery vs ACK after listener success; (10) handlers/DB, prefetch, ACK code/channels; (11) only expands in-flight count without releasing locks; (12) broker alarms primarily block publishing; (13) publishers; (14) `rabbitmqctl list_consumers -p /`; (15) `rabbitmqctl list_channels ...`; (16) `rabbitmq-queues quorum_status`; (17) requires Raft majority/leader; (18) `rabbitmq_detailed_queue_messages_ready` and `rabbitmq_detailed_queue_messages_acked_total`; (19) gauge ≠ ACK counter; (20) endpoint requires family filters; (21) `PRECONDITION_FAILED` and channel closed; (22) can lag behind heartbeats; (23) same event redelivered after side effect committed; (24) quorum queues; (25) no, requires long-job design/checkpointing; (26) retry/poison loop; (27) downstream first; (28) no; (29) up to three queue enqueues per single publish; (30) no; (31) ~1,478/s; (32) no; (33) data/majority loss risk; (34) crash/heartbeat logs + consumer count history; (35) track failed/pending items and true business outcomes; (36) high Unacked with ACK=0; (37) cardinality explosion; (38) duplicate ACKs/premature settlement, retries/replays, or metric mismatch; (39) alters message state and risks PII exposure; (40) backlog drains alongside verified business successes, controlled retries/DLQ/duplicates, and restored SLOs.

## 31. Key Takeaways

- **Backlogs never have a single universal cause.** Split queue depth into **Ready vs Unacked**, inspect **actual consumers, ACK rate, and consumer capacity**, and only then touch configuration.
- **Absent consumers:** `consumers=0` with climbing Ready → inspect workloads, subscriptions, vhost, queue name, permissions, TLS, startup errors, and queue purpose (DLQs may intentionally have zero consumers).
- **Slow consumers:** ACK/s > 0 yet **below ingress** → locate CPU/DB/API bottlenecks, prefetch, concurrency, or queue leader/IO limits; scale only with downstream headroom.
- **Stalled consumers:** Unacked near `prefetch × active consumers` with ACK/s near 0 → inspect thread dumps, DB locks, ACK errors, timeouts, SAC/priority, and networking. **Never cure deadlocks with huge prefetch.**
- **Consumer capacity is not CPU%**: 0% means no consumers; 100% can simply mean an idle queue.
- **RabbitMQ `connection.blocked` from memory/disk alarms** primarily affects publishers. Never confuse it with consumers losing credits or failing to ACK.
- **ACK on the exact receiving channel/deliveryTag after business commit**; redeliveries are normal after disconnects, making stable `eventId`s and idempotency mandatory.
- **Quorum queues lacking majority or unreachable broker nodes** cannot be fixed by scaling consumers; safely restore queue/cluster availability first.
- In Prometheus, query per-queue gauges and ACK/redelivery counters using the proper metric families; **never extrapolate from one snapshot or missing metrics**.
- **Never purge queues to "resolve an incident."** Close incidents only when backlogs drain, unique business successes climb, DLQs/retries/duplicates are under control, and SLOs recover.

## References

- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): consumer capacity, subscriptions, SAC, priority, and timeouts.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): Ready/Unacked message states, queue monitoring, and throughput constraints.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): node, connection, channel, queue metrics, and HTTP API fields.
- [RabbitMQ — Prometheus/Grafana](https://www.rabbitmq.com/docs/prometheus): `/metrics/detailed`, per-queue metric families, ACK/redelivery counters.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): per-consumer QoS, global prefetch changes from 4.3.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): Unacked, ACK/NACK, channel closures, redelivery, publisher semantics.
- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms): publisher blocked states, cluster-wide resource alarms.
- [RabbitMQ — Queues Length Limit](https://www.rabbitmq.com/docs/maxlength): max length, overflow, and Ready/Unacked relationship.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): DLX, failed messages, and retry paths.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): leader/member majority, delivery limit, consumer timeouts.
- [RabbitMQ — Channels](https://www.rabbitmq.com/docs/channels): channel churn, prefetch, channel errors.
- [RabbitMQ — rabbitmqctl](https://www.rabbitmq.com/docs/man/rabbitmqctl.8): `list_queues`, `list_consumers`, `list_channels`, `list_connections`.
- [RabbitMQ — rabbitmq-diagnostics](https://www.rabbitmq.com/docs/man/rabbitmq-diagnostics.8): status, alarms, and quorum critical checks.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): consumers, ACK callbacks, connection recovery.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): data safety, reconnect/redelivery, idempotent processing.
- [Spring AMQP — Message Listener Containers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): listener container lifecycle, ACK, missing queues, concurrency.
- [Spring AMQP — Listener Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html): SMLC vs DMLC and consumer counts.
- [Spring AMQP — Retry and Recovery](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): error handling, retry/DLQ, reconnects.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer/Actuator instrumentation.
