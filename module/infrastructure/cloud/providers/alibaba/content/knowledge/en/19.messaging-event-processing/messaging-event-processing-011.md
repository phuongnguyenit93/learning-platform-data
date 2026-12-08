# Backpressure, Backlog, and Consumer Scaling on Alibaba Cloud

## Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **message backlog**, **consumer lag**, **backpressure**, **throughput**, **processing latency**, **end-to-end latency**, and **queueing time**; understand why these metrics are not interchangeable.
2. Model producer–consumer rates using **arrival rate, service rate, concurrency, backlog growth, and drain time**, and estimate baseline capacity for normal traffic and traffic spikes.
3. Read the appropriate metrics for **ApsaraMQ for Kafka**, **ApsaraMQ for RocketMQ 5.x**, **Simple Message Queue (formerly MNS)**, and **EventBridge**; distinguish consumer groups, queues, partitions, and event streams.
4. Scale consumer replicas, concurrency, partitions/shards, or resource capacity **in the right places** without overloading RDS, Tair, OSS, Elasticsearch, or HTTP downstream services.
5. Design **bounded concurrency, rate limiting, adaptive polling, pause/resume, prefetch/batch limits, circuit breakers, and retry backoff** to establish controlled backpressure.
6. Handle **retries, poison messages, dead-letter queues, ordered messages, visibility/invisible duration, and idempotency**; avoid data loss and duplicate side effects.
7. Implement a **Spring Boot consumer example on ECS/ACK**, and understand the pitfalls of Kafka offset commits, `max.poll.interval.ms`, Kafka partition rebalances, and RocketMQ consumer callbacks.
8. Set up **monitoring, alerting, runbooks, autoscaling, budgets, and load testing** for a safe, verifiable event-processing pipeline.

## 1. Context of This Lesson in Alibaba Cloud Architecture

In the **CLOUD_PROVIDERS_ALIBABA** module, a Spring Boot application runs on **ECS/ACK**, stores orders in **ApsaraDB RDS MySQL**, stores images in **OSS**, uses **Tair** for caching, and uses **ALB** to receive HTTP requests. A successfully paid order can trigger multiple background tasks:

- Sending emails or delivery notifications.
- Creating invoices and deducting inventory.
- Updating analytics metrics with Flink/Hologres.
- Synchronizing data to a search index.
- Calling webhooks on third-party systems.

Instead of making the HTTP request wait for every operation, the application emits an **event/message** to a broker such as **ApsaraMQ for RocketMQ or ApsaraMQ for Kafka**. Independent workers read and process the message, then **ACK/commit** according to the semantics of the system in use.

~~~mermaid
flowchart LR
    USERS["Applications / API clients"] --> ALB["ALB"]
    ALB --> API["Spring Boot Orders API - ACK"]
    API --> DB["RDS MySQL: orders"]
    API --> OUTBOX["Transactional outbox"]
    OUTBOX --> MQ["RocketMQ / Kafka broker"]
    MQ --> C1["Consumer Pod A"]
    MQ --> C2["Consumer Pod B"]
    MQ --> C3["Consumer Pod C"]
    C1 --> DOWN["RDS / OSS / Email / HTTP services"]
    C2 --> DOWN
    C3 --> DOWN
    MQ --> OBS["Consumer lag + broker metrics"]
    C2 --> APPMON["ARMS/SLS + app metrics"]
~~~

The message-publishing path from the API to the broker requires reliability. **Writing to RDS and publishing to MQ in two separate calls is not inherently atomic**: if the DB commits but the publish fails, the event can be lost, whereas publishing successfully before a DB rollback emits an invalid event. A **transactional outbox** or a product-supported transactional/event mechanism is a common choice to address this.

**The problem addressed in this lesson:** When a store grows from **1,000 to 20,000 orders/minute**, consumers cannot keep up. Messages are still retained by the broker within **retention, quota, and delivery policy** limits, but delays in sending emails, updating invoices, and syncing reports increase. If you simply keep adding Pods while RDS still accepts only 1,000 writes/s, hundreds of new Pods can crash the entire system even faster.

### 1.1. A Queue Is a Buffer, Not Infinite

A message broker provides **decoupling** between producer and consumer, absorbing bursts up to a point. However:

- Retention is limited; messages can **expire** before they are processed.
- Storage, broker read/write TPS, partitions, and consumer groups have quotas.
- A broker accepting 50,000 messages/s does not prove workers can process 50,000 side effects/s.
- Retries and DLQs also generate I/O, traffic, and operational work.
- A backlog count of 0 **does not by itself prove** there is no data loss if the application ACKs/commits incorrectly.

## 2. Concepts: Backlog, Lag, Backpressure, and Latency

### 2.1. Why Separate These Phenomena?

| Concept | Description | Example |
| --- | --- | --- |
| **Backlog / message accumulation** | Messages accepted by the broker that the consumer group has not finished processing/acknowledging | 300,000 orders waiting for invoice creation |
| **Consumer lag (offset)** | Kafka: difference between latest broker offset and committed consumer offset per partition | Topic has 12 partitions, total lag 60,000 |
| **Consumer lag time / message age** | Wait time or elapsed time since a message became ready while still unacknowledged | Oldest unacknowledged message is 8 minutes old |
| **Backpressure** | Slow downstream forces upstream to slow down, wait, or be rejected in a controlled manner | RDS pool full, workers reduce concurrent writes |
| **Throughput** | Rate of messages processed successfully per second, typically based on committed state | 4,000 successful messages/s |
| **Processing latency** | Business processing time of one message after processing starts | Invoice processing P95 is 180 ms |
| **End-to-end latency** | From when an event is created/accepted until the side effect is durably persisted and observable | Order paid -> invoice persisted: 2 minutes |
| **In-flight** | Messages currently held by consumers and not yet acknowledged | 200 messages currently processing concurrently |
| **Poison message** | A permanently failing message that fails on every retry unless fixed | JSON does not match schema |
| **DLQ** | Dead-letter queue/topic holding messages that failed past the retry policy | 23 messages requiring manual handling |

**Backpressure** is a rate-control mechanism; **backlog** is the inventory of unfinished work. They can coexist: a slow downstream triggers concurrency limits, causing the backlog to grow. The goal is not to eliminate every backlog instantaneously, but to **keep latency and data safety within SLO**.

### 2.2. Backlog Is an Observed Point-in-Time State, Not Necessarily a Broker Failure

~~~mermaid
flowchart LR
    P["Producer: 10,000 msg/s"] --> B["Broker backlog: growing"]
    B --> C["Consumer max: 6,000 msg/s"]
    C --> DB["RDS write/s limit"]
    DB -. "Slow SQL / locks" .-> C
    C -. "Bounded concurrency / throttle" .-> B
~~~

If producers send faster than consumers process **for a period of time**, backlog grows. Investigation needs to find the **root bottleneck**: it could be a producer burst, partition skew, slow business SQL, a retry storm, or a failing downstream endpoint. The broker itself is not necessarily broken.

### 2.3. Four Timestamps of a Message

~~~text
10:00:00.000  Producer creates OrderPaid
10:00:00.050  Broker confirms message receipt (enqueue time)
10:00:12.000  Consumer starts processing (dequeue/receive time)
10:00:12.450  RDS transaction + side effect completed
10:00:12.500  Consumer ACK/commit succeeded

Queueing time  ~= 11.95 s
Business time  ~= 0.45 s
ACK overhead   ~= 0.05 s
End-to-end     ~= 12.50 s
~~~

These numbers are **synthetic**, not an Alibaba Cloud benchmark. **Event timestamps based on the producer clock** can drift; when measuring, distinguish broker enqueue time, event time, and consumer start time. With RocketMQ scheduled/delayed messages, **ready time** can be later than store time.

## 3. Load and Backlog Modeling

### 3.1. Producer Arrival Rate and Consumer Completion Rate

Notation:

- \(\lambda\): rate of events validly accepted into the broker, in messages/second.
- \(\mu\): rate of **completed processing and successful acknowledgements** of one consumer instance under steady load.
- \(N\): number of consumer instances **actually receiving distributed work**.
- \(C_{\mathrm{effective}}\): total effective consumption rate, which can be lower than \(N\mu\) due to partitions, downstream limits, CPU, and quotas.
- \(B(t)\): number of backlogged messages for the consumer group at time \(t\).

Ignoring message expiry, retry amplification, and instantaneous variance:

\[
\frac{dB(t)}{dt} \approx \lambda(t)-C_{\mathrm{effective}}(t)
\quad \text{when }B(t)>0.
\]

When \(B(t)=0\), backlog cannot become negative. If \(\lambda>C_{\mathrm{effective}}\) continuously, backlog grows; if \(C_{\mathrm{effective}}>\lambda\), consumers can drain the backlog toward 0.

### 3.2. Example of Rapid Backlog Growth

Suppose a flash-sale hour occurs:

~~~text
Producer                 12,000 msg/s
Consumer completions       8,000 msg/s
Net backlog growth         4,000 msg/s
Duration                     15 minutes = 900 seconds

New backlog ≈ 4,000 × 900 = 3,600,000 messages
~~~

If message retention is 1 hour, a backlog of 3.6 million may still be processed later if capacity is sufficient; **do not claim safety** without evaluating the oldest message age, broker storage, max retries, DLQ, and subsequent growth.

### 3.3. Calculating Backlog Drain Time

After the sale spike, \(\lambda=2{,}000\) msg/s; the consumer fleet processes 8,000 msg/s:

\[
T_{\mathrm{drain}}
\approx \frac{B_0}{C_{\mathrm{effective}}-\lambda}
=\frac{3{,}600{,}000}{8{,}000-2{,}000}
=600\ \mathrm{s}=10\ \mathrm{minutes}.
\]

**Mandatory condition:** \(C_{\mathrm{effective}}>\lambda\). If consumer capacity only equals the producer rate, the backlog **does not shrink**, even though thousands of messages/s are still being processed. The formula assumes steady throughput, no retries or partition loss, and an accurately determined initial backlog.

### 3.4. Capacity Required to Drain Within a Deadline

With backlog \(B_0=900{,}000\), producer continuing at \(\lambda=3{,}000\) msg/s, and an SLO to clear the backlog within **300 seconds**:

\[
C_{\mathrm{required}}
\ge \lambda+\frac{B_0}{T_{\mathrm{target}}}
=3{,}000+\frac{900{,}000}{300}
=6{,}000\ \mathrm{msg/s}.
\]

If one instance benchmarks at **500 successful msg/s**, the theoretical count is **12 instances**. However, if the Kafka topic only has 8 partitions -> **12 consumers in the same group do not yield 12 active working consumer instances on an 8-partition topic**. And if the RDS sink only sustains 4,000 writes/s, adding Pods still will not achieve 6,000 completions/s.

### 3.5. Little's Law: Concurrency Based on Processing Latency

For a stable system, \(\text{InFlight}\approx \text{completion rate}\times\text{average processing time}\).

For example, needing **2,000 completions/s** with an average processing time of **0.1 seconds**:

\[
L\approx 2{,}000\times0.1=200\ \mathrm{in\!-\!flight\ messages}.
\]

This is the **average amount of work currently in flight**, not the number of Kafka partitions or TCP connections that must equal 200. Thread pools, batching, and DB pools must be sized for the driver/concurrency model, memory, and p95/p99. If 10% of events take 10 seconds due to downstream timeouts, averages can dangerously mask tail latency.

### 3.6. Retry Amplification Distorts Capacity Math

Suppose 20% of messages fail transiently and each message is retried twice on average:

~~~text
Logical new events:      5,000/s
Delivery/processing attempts can be >5,000/s
Additional HTTP/SQL traffic due to retries
   → RDS/third-party service becomes slower
   → Backlog continues to grow
~~~

Do not treat retries as "free." Track **attempt rate, success rate, retry rate, and DLQ rate**, and base capacity on **successful business completions**, not just polled message counts.

## 4. Service Selection: Kafka, RocketMQ, Simple Message Queue, EventBridge

### 4.1. Do Not Apply One ACK/Lag Model to All Services

| Service | Primary Distribution Unit | Progress Confirmation | How Backlog Is Viewed | Prominent Scaling Constraints |
| --- | --- | --- | --- | --- |
| **ApsaraMQ for Kafka** | Topic **partitions** within a consumer group | **Committed offsets** per partition | Latest offset − consumer offset and per-partition lag | Useful active consumer instances capped by partitions |
| **ApsaraMQ for RocketMQ 5.x** | Topic, queues, consumer group, and delivery mode | PushConsumer return result or SimpleConsumer ACK | Consumer lag count/time, ready queue, local buffer metrics | Delivery order, queue distribution, group/SDK mode, downstream |
| **Simple Message Queue (formerly MNS)** | Queue messages; polling clients | **DeleteMessage using ReceiptHandle** after processing | Visible/invisible messages, oldest age, processing rate | Polling/visibility timeout/queue quotas/downstream |
| **EventBridge** | Event bus/rules/streams -> targets | Delivery result/retry per target integration | Delivery failures, retries, event stream/task state, target lag | Target API quotas/fault tolerance, unlike a Kafka offset group |

**Do not treat EventBridge as a Kafka consumer group.** EventBridge provides routing/integration, retries, and event-delivery fault tolerance. If the target is RocketMQ/Kafka, the backlog may sit **in the downstream broker**, requiring monitoring across both hops.

### 4.2. Choosing a Platform by Requirements

- **Kafka:** need replay by retention/offsets, high-throughput event log, multiple consumer groups, and Flink/analytics integration.
- **RocketMQ:** need message types, ordered/FIFO by design, scheduled/delayed messages, retries/DLQ, and application consumer groups.
- **Simple Message Queue:** need a simple receive/process/delete queue with visibility timeout, long polling, and client-side retry logic.
- **EventBridge:** need multi-source/multi-target event routing, filtering/transformation/integration; inspect retry policies and DLQs on event streams/rules.

Do not pick Kafka just because you see 12 default partitions, or RocketMQ because of the name "Push": you must evaluate **delivery semantics, ordering requirements, retention, cost, team skill, and downstream capacity**.

## 5. Kafka Consumer Lag, Partitions, and Rebalances

### 5.1. Lag Is Committed Offset Difference, Not Truly Processed Records

With **ApsaraMQ for Kafka**, each partition has monotonically increasing offsets. A consumer group stores a **committed offset**, reflecting the position the group confirms it has processed or decided it can skip.

~~~mermaid
flowchart LR
    P0["Partition 0: latest 100,000"] --> C1["Consumer 1: committed 96,000"]
    P1["Partition 1: latest 120,000"] --> C2["Consumer 2: committed 119,000"]
    P2["Partition 2: latest 50,000"] --> C3["Consumer 3: committed 50,000"]
    C1 --> L["Lag p0=4,000"]
    C2 --> L2["Lag p1=1,000"]
    C3 --> L3["Lag p2=0"]
~~~

The total consumer group lag in the example is **5,000 records**. The label **latest offset** usually means **log end offset (the offset of the next record)** rather than necessarily the offset of the last record; when subtracting the committed offset, use **the same next-offset convention**, without mixing definitions.

According to 2026 Kafka documentation, backlog is:

\[
B_{\mathrm{Kafka}}
=\sum_{p\in\mathrm{assigned\ partitions}}
\max(0,\mathrm{LEO}_p-\mathrm{CommittedOffset}_p).
\]

Crucial point: **Kafka lag is computed from committed offsets**. If code finishes processing 10,000 records without committing, the console may still report large lag. Conversely, if code commits before the RDS transaction succeeds, the dashboard may report tiny lag while **messages have been lost from a business standpoint**.

### 5.2. Consumer Group, Partitions, and Scaling Upper Bound

In **one Kafka consumer group**, each topic partition is assigned to at most **one active consumer member** at a time under the standard subscription model. For example, a topic with **6 partitions**:

| Consumer Instances | Partition Distribution | Meaning |
| --- | --- | --- |
| 1 | 6+0+0... | One client processes six partitions |
| 2 | 3 + 3 | Can increase throughput if client is the bottleneck |
| 3 | 2 + 2 + 2 | Balanced distribution |
| 4 | 2 + 2 + 1 + 1 | Can have load imbalance |
| 6 | One partition per consumer | Maximizes partition-level parallelism |
| 8 | Six consumers have partitions, two consumers idle | **Adding Pods does not increase active partitions** |

Alibaba Cloud recommends increasing **partition count incrementally**, checking throughput and rebalances, because Kafka **cannot reduce a partition count once increased** per current administrative documentation. Partition count can affect broker metadata, network, client resources, and message ordering.

**Kafka can also process records in parallel inside a single consumer** if the application safely offloads work and manages per-partition ordering/commits itself; "consumers ≤ partitions" is the limit on **partition assignments** within a group, not a rule forbidding worker threads. Improper parallel processing can commit past an unfinished message.

### 5.3. Why Lag Keeps Growing Even as Pod Count Increases

1. **Partition cap:** 4 partitions, 20 Pods; 16 Pods stay idle.
2. **Key skew:** 80% of messages share the same order/account key, concentrating on one partition.
3. **Slow downstream:** RDS connections/SQL locks cap writes at 2,000 writes/s.
4. **Rebalance storm:** scaling up/down too rapidly causes the group to repeatedly pause processing to reassign partitions.
5. **Slow poll loop:** synchronously processing 1,000 records takes longer than `max.poll.interval.ms`.
6. **Misleading commits:** the app processes fast, but infrequent commits make lag look high.
7. **Broker quota/network:** consumer fetch/read capacity, disk, or broker throttling has hit its threshold.

According to **View rebalance details** (2026), rebalances can be triggered by adding/removing consumers, changing subscriptions/partitions, heartbeat/session timeouts, or a consumer failing to call `poll` within **max.poll.interval.ms** (often 5 minutes by default in the Kafka client). Do not arbitrarily raise `max.poll.interval.ms` to 1 hour to mask a blocking handler; reduce batch sizes, decouple workers, optimize the DB, and keep heartbeats/polls progressing.

### 5.4. Rebalance Is Not Message Loss, but Can Cause Duplicates

~~~mermaid
sequenceDiagram
    participant B as Kafka broker
    participant A as Consumer A
    participant D as RDS
    participant C as Consumer B
    B->>A: Assign partition 3
    A->>D: Process order event 100
    D-->>A: COMMIT succeeded
    Note over A,B: A crashes before Kafka offset commit
    B->>C: Rebalance: assign partition 3
    B->>C: Re-deliver event 100
    C->>D: Check event_id / idempotency ledger
    D-->>C: Already applied, no duplicate side effect
    C->>B: Commit next offset
~~~

**At-least-once**: the same record may be reprocessed if the DB side effect succeeded but the Kafka offset was not committed yet. **Commit-before-work** risks losing side effects. The right solution is an **idempotent database transaction** or inbox ledger before committing the offset, alongside proper error classification.

### 5.5. Kafka Parameters You Must Understand

| Parameter / Behavior | Impact | Common Pitfalls |
| --- | --- | --- |
| **max.poll.records** | Maximum records returned per poll | Batch too large, handler cannot finish in time |
| **max.poll.interval.ms** | Maximum time allowed between polls | Exceeding it causes consumer eviction/rebalance |
| **session.timeout.ms** | Time for broker to detect missed heartbeats | Misconfiguration causes false evictions |
| **heartbeat.interval.ms** | Heartbeat cadence depending on protocol/client | Does not replace the business-processing limit |
| **enable.auto.commit** | Client commits offsets periodically automatically | May commit before a durable business outcome |
| **auto.offset.reset** | Chooses earliest/latest/none when no valid offset exists | Wrong reset causes unintended replay or data gap |
| **fetch.min.bytes / max.poll.records** | Throughput/latency/memory trade-off | Overly large fetch causes OOM |
| **group.instance.id** | Static membership on compatible clients | Requires unique member IDs and proper lifecycle |
| **partition.assignment.strategy** | How partitions are redistributed | Switching strategies requires compatibility |
| **pause/resume** | Pauses fetching partitions on the client | Does not transfer assigned partitions to other members |

These names belong to Kafka client APIs; supported options and defaults vary by SDK/protocol/version. Do not tune 10 parameters simultaneously without a baseline.

### 5.6. Inspecting Lag in the Alibaba Cloud Console

Workflow in **ApsaraMQ for Kafka → Instances → Groups → Group Details → Consumer Status / Consumer Details**:

1. Select the correct Region/instance/group/topic.
2. Compare **latest offset, consumer/committed offset, and accumulated messages** **per partition**.
3. Check **Client ID / Assigned member** for idle consumers or partition skew.
4. Compare message input rate, group consumption rate, and broker CPU/disk/network.
5. Inspect **Rebalance Details**: rebalance count, intervals, and causes.
6. Verify the commit policy in Spring Boot code; compare application processed count against committed offsets.
7. Configure alerts for **lag count + lag age** and growth rate, not just a single offset total.

**Monitoring note:** 2026 CloudMonitor Kafka documentation notes that metrics may be aggregated in 1-minute intervals with roughly a 1-minute refresh delay; some alerts involving expired offsets may differ from console numbers. During an incident, verify the time window and per-partition details before deciding to reset offsets.

### 5.7. Caution When Increasing Kafka Partitions

When increasing a topic's partition count:

- Kafka distributes additional partitions, triggering a **consumer rebalance**.
- Key hashing can route **new events with the same key** to a different partition than older events; if a stream requires per-key ordering across the change window, you must check the impact.
- Older data remains in the existing partitions; existing hotspots **do not automatically redistribute immediately**.
- Broker/storage/metadata and consumer resource overhead increase.
- Partition counts cannot be directly reduced via a simple reverse operation per the documentation; reducing typically requires creating a new topic and migrating.

Never increase partitions during peak sales without testing producer key routing, consumer ordering, and a rollback plan.

## 6. RocketMQ 5.x: Group Backlog, PushConsumer, and SimpleConsumer

### 6.1. A Consumer Group Does Not Automatically Scale Infinitely

In **ApsaraMQ for RocketMQ 5.x**, a **consumer group** is tied to a delivery order/retry policy. Consumer type and client concurrency directly impact processing throughput:

- **PushConsumer**: SDK manages fetching, local buffering, concurrency, and retries; the application registers a listener and returns a success/failure result.
- **SimpleConsumer**: the application explicitly calls receive, controls concurrency, and performs **acknowledgement**; it offers greater control but requires managing invisible duration, fetch batches, and retries.
- Depending on the topic/ordered delivery model, consumer clients share queues/message groups; useful concurrency also depends on **message group hotspots**, broker load balancing, and downstream capacity.

**Do not directly apply the "one Kafka partition ↔ one consumer" rule to RocketMQ.** Check **RocketMQ queue distribution, delivery order, consumer type, broker limits, and SDK version**.

### 6.2. RocketMQ Lag and Queueing Latency

According to **RocketMQ Dashboards (2026)**, two metric groups are especially useful:

| Metric | Interpretation | How to Read |
| --- | --- | --- |
| **Ready message queue time** | Now − ready time of the oldest ready message | Are consumers fetching ready messages in time? |
| **Consumer lag time** | Now − ready time of the oldest unacknowledged message | End-to-end delay on the consumer side |
| **Consumer lag count** | Remaining messages per group statistics | Rate of backlog accumulation |
| **Local buffer message count/size** | Messages fetched by PushConsumer SDK but not yet processed | Is prefetching too aggressive? |
| **Message wait time in local buffer** | Time a message waits in the SDK queue | Slowdown caused by thread pool/handler |
| **DLQ messages per minute** | Messages routed to DLQ after exhausting retries | Poison messages or downstream failures |

**Low ready message queue time paired with high consumer lag time** can indicate that messages have been fetched but processing/ACK is slow, especially when the **PushConsumer local buffer** is large. Do not glance at a single "broker queue empty" metric and conclude business processing is finished.

### 6.3. PushConsumer: SDK Manages Concurrency, App Manages Side Effects

~~~mermaid
flowchart LR
    B["RocketMQ broker queues"] --> FETCH["PushConsumer SDK fetch"]
    FETCH --> BUF["Local bounded buffer"]
    BUF --> T1["Listener worker 1"]
    BUF --> T2["Listener worker 2"]
    BUF --> T3["Listener worker 3"]
    T1 --> DB["RDS transaction"]
    T2 --> DB
    T3 --> DB
    T3 -. "Listener SUCCESS/FAILURE" .-> ACK["Broker consume result"]
~~~

**PushConsumer does not mean the broker pushes unboundedly without buffering.** The SDK typically fetches/caches messages locally and invokes the listener. Per **RocketMQ 5.x Usage Limits (2026)**, certain PushConsumer defaults include **20 threads** and a local cache of **1,024 messages / 64 MB**; these limits can be customized depending on the client/edition. They are **product-documented values**, not parameters to blindly copy into every deployment.

When downstream RDS slows down:

- Reduce/cap listener concurrency to match the RDS pool—do not let 500 threads contend for 20 DB connections.
- Limit local cache/prefetch so too many unacknowledged messages are not held in RAM.
- Return failure on retryable processing errors; **never return success before a durable business commit**.
- Avoid unbounded HTTP waits inside listeners; apply timeouts, circuit breakers, and bulkheads.

### 6.4. SimpleConsumer: Invisible Duration and ACK

~~~mermaid
sequenceDiagram
    participant S as SimpleConsumer
    participant B as RocketMQ Broker
    participant D as Downstream DB
    S->>B: receive(maxMessages, invisibleDuration)
    B-->>S: Message + receipt handle
    S->>D: Process with idempotency key
    alt Durable business commit succeeded
      D-->>S: Success
      S->>B: acknowledge(message)
    else Processing failed or timed out
      D-->>S: Error / timeout
      Note over S,B: No success ACK; message eligible for retry
    end
~~~

SimpleConsumer lets the application control the number of messages received per batch and the invisible duration; this is where **bounded concurrency** is enforced. Per RocketMQ 5.x Usage Limits, SimpleConsumer invisible duration has a defined range, typically **10 seconds to 12 hours**, and is a required parameter on receive.

**If processing takes longer than the invisible duration**, a message can be redelivered while the first worker is still running. Use API-supported heartbeat/invisible-duration extension when needed, while still enforcing **idempotency** because timeouts or ACK failures can cause duplicates.

### 6.5. Ordered Messages and Throughput

A shop needs to process order state transitions:

~~~text
Order 123:
  CREATED -> PAID -> SHIPPED -> CANCELLED/RETURNED
~~~

If messages belong to the same **message group/ordering key**, RocketMQ ordered delivery can preserve corresponding order per the broker/SDK mechanism, however:

- A **hot message group** must be processed sequentially -> scaling to 100 workers does not execute 100 updates for **the same order** concurrently in order.
- One poison message in an ordered group can **block subsequent messages** or prolong retries.
- Only distributed message groups/queues create useful parallelism.
- Idempotency and state-transition validation in RDS must still be maintained because duplicate deliveries can still occur.

Only use ordered delivery when business logic truly requires it; for independent emails, **concurrent delivery** usually scales much more easily.

### 6.6. Retry Differences Between Push and Simple

According to **Consumption retries** documentation (RocketMQ 5.x, 2026):

- **PushConsumer unordered:** retries follow stepped backoff intervals; governed by consumer group policy or version-specific configuration.
- **PushConsumer ordered:** typically retries at fixed intervals, and ordering can be blocked during retries.
- **SimpleConsumer:** when a message becomes receivable again depends on **invisible duration** and processing time; do not copy Push's backoff table to Simple.
- **Max retries** is configured per consumer group depending on policy; documentation cites a default example of **16 retries** in certain editions/modes. Verify actual console/config settings.
- Once retries are exhausted and DLQ retention is enabled, the message enters the **dead-letter topic**. If DLQ storage is not enabled, it may be discarded per policy.

**Do not state "RocketMQ always retries exactly 16 times" as an absolute rule.** Broker 3.x/4.x, RocketMQ 5.x, Push/Simple, and older SDKs have different configs/semantics; always consult the exact docs and consumer group settings.

### 6.7. Designing RocketMQ Consumer Groups for Scale

| Decision | Consequence |
| --- | --- |
| One consumer group per business function | Easy independent deploy/scale/retry |
| Same group uses one delivery order policy | Avoids conflicting semantics |
| Different business apps share one group | May split messages unexpectedly |
| Two different consumer groups subscribe to the same topic | Each group receives its own message stream per subscription semantics |
| Increase listener threads | Increases concurrency up to RDS/downstream limits |
| Increase Pod replicas | Adds clients, but requires enough queues/message groups and capacity |
| Use one message group for all orders | Hot serial bottleneck |
| Enable monitored retry/DLQ | Protects against transient errors and poison messages |

**A consumer group is an ownership unit of processing**. If you have **inventory-service**, **email-service**, and **analytics-service**, they generally need **separate groups** rather than sharing one group simply because they subscribe to **order-events**.

## 7. Simple Message Queue (formerly MNS): Visible, Invisible, and Polling

### 7.1. MNS Does Not Have Kafka Offset Commits

**Simple Message Queue (SMQ, formerly MNS)** uses **ReceiveMessage -> business processing -> DeleteMessage(receipt handle)**. Upon receive, a message transitions from **Visible/Active** to **Invisible/Inactive** for a period called the **visibility timeout**.

~~~mermaid
stateDiagram-v2
    [*] --> Visible: Producer sends
    [*] --> Delayed: Producer sends with delay
    Visible --> Invisible: Consumer receives
    Invisible --> Deleted: Process succeeded / DeleteMessage
    Invisible --> Visible: Visibility timeout expires
    Delayed --> Visible: Delay expires
    Visible --> Expired: Retention exceeded
    Deleted --> [*]
    Expired --> [*]
~~~

**Do not use the message ID for DeleteMessage**; MNS requires the **receipt handle** associated with that specific receive attempt. If a message's visibility expires and it is received again, the receipt handle may change. This differs fundamentally from a Kafka offset commit.

### 7.2. Metrics Cannot Rely Solely on Visible Count

| MNS Metric | Meaning | Pitfall |
| --- | --- | --- |
| **Visible messages** | Messages currently available to receive | Drops as messages move to Inactive, not necessarily finished processing |
| **Invisible/Inactive messages** | Messages received but not yet deleted | Could be actively processing or stuck on a hung worker |
| **Oldest message age** | Age of messages waiting to be processed | Approaching retention creates data-loss risk |
| **Receive/Delete rates** | Fetch/acknowledgement rates | Only Delete closely reflects successful completion |
| **Visibility timeout events** | Messages redelivered without being deleted | Requires idempotency and processing duration checks |
| **Delay/retention** | Messages not yet due or already expired | Do not mistake delayed messages for an error backlog |

MNS configures **VisibilityTimeout** (documentation cites a default of 30 seconds for certain versions). If a PDF-generation task takes 90 seconds while visibility timeout is 30 seconds, another consumer can pick it up again before the first worker finishes. Without idempotency, this can produce **two identical files or duplicate emails**.

### 7.3. Conditional Visibility Extension

Documentation for **ChangeMessageVisibility** states that when a message takes longer to process, the client can call the API to update the timeout using the current receipt handle and a new duration:

~~~text
00s: Receive message, invisible 60s
15s: Processing not finished
15s: ChangeMessageVisibility(new timeout 30s)
45s: Message can become visible again if still not Deleted
~~~

**The new timeout starts from the moment ChangeMessageVisibility is called**, rather than adding onto the previous deadline. Do not set a 12-hour visibility timeout merely to avoid duplicates: if a worker crashes immediately, hours pass before retry.

**Safe approach:** Choose visibility close to p99 processing + margin, periodically extend when needed, enforce a maximum processing deadline, and keep **idempotent side effects**. Always delete the message after durable success; never delete before sending the email or committing to RDS.

### 7.4. Long Polling and Bounded Receive

MNS can use **long polling**, holding the receive request open briefly to reduce empty polls. A sound consumer loop:

1. Check that the bounded worker pool has spare capacity.
2. Receive at most as many messages as the pool can handle.
3. Never spawn thousands of asynchronous tasks with nowhere to execute.
4. Process with deadlines, idempotency, metrics, and tracing.
5. Success -> `DeleteMessage` using the **current receipt handle**.
6. Failure -> classify retryable vs. permanent, let visibility expire or apply conditional policy.
7. Handle delete/network timeouts; a failed `DeleteMessage` can cause the message to reappear, so the handler must remain idempotent.

**Pitfall:** Increasing polling clients without increasing downstream RDS capacity only shifts more messages into Invisible without increasing durable throughput. Monitor **DeleteMessage rate and oldest age**, not just Receive rate.

### 7.5. MNS Delayed Messages and Retries

A **delayed message** is intentionally not visible until its configured delivery time. It is not necessarily an error backlog. For instance, an unpaid order cancellation event delayed by 15 minutes wakes up, checks RDS, and skips cancellation if the order is already PAID.

Do not confuse scheduling delays with error-retry backoffs; both mechanisms can coexist. Only messages that are already visible and remain unprocessed/unacknowledged past SLO constitute an actionable backlog. Message retention follows the queue policy, and a message can **expire before succeeding** if processing is delayed for too long.

## 8. EventBridge: Target Delivery, Retry Policies, and Dead-Letter Queues

### 8.1. EventBridge Is Not Identical to a Broker Consumer

EventBridge provides **event buses, event rules, and event streams**, ingesting events and routing them to Alibaba Cloud services or HTTP endpoints. An event stream transferring data from Kafka/SLS/OSS/RocketMQ to a target can back up due to **target quotas, IAM, endpoint timeouts, transform errors, or retry policies**.

~~~mermaid
flowchart LR
    SRC["RDS CDC / SLS / SaaS event"] --> EB["EventBridge event rule / stream"]
    EB --> TARGET["Function Compute / RocketMQ / HTTP target"]
    TARGET -. "429/5xx/timeouts" .-> RETRY["EventBridge retry policy"]
    RETRY --> TARGET
    RETRY --> DLQ["DLQ when retries exhausted"]
~~~

When the target is RocketMQ, consumer lag arises **after** EventBridge. While EventBridge is retrying an HTTP target, the message has not reached the destination broker yet and Kafka lag is meaningless for that hop. Measure **per-hop delivery latency and errors**.

### 8.2. EventBridge Policies (2026)

The **Retry policies and dead-letter queues** (2026) documentation describes policies for EventBridge **event streams/message integration**:

| Policy | Description | Potential Issues |
| --- | --- | --- |
| **Backoff retry** | Default short-interval retries; docs cite up to 3 retries, 10–20 seconds | Exhausts retries if target outage lasts longer than window |
| **Exponential decay retry** | Interval grows exponentially; docs cite up to 176 retries over one day | Prolonged recovery and higher event-to-visible latency |
| **Fault tolerance allowed** | After exhausting retries, continues with subsequent events | **Can discard events if DLQ is not enabled** |
| **Fault tolerance prohibited** | Halts/blocks the stream when an event cannot be delivered | Backlog grows, requiring operator intervention |
| **DLQ** | Retains undelivered events for inspection/replay | Must be configured, monitored, and replay-controlled |

**Important:** These policies apply to the documented **event stream/message integration** types and must not be assumed across all EventBridge rules/triggers or equated to RocketMQ PushConsumer retries. Check the **exact task type, policy, and edition** in the console.

### 8.3. Delivery Failures and Sensitive Data

- **Non-retryable 4xx from permission/schema errors:** fix IAM/target config rather than retrying indefinitely.
- **429/503 from rate limiting:** reduce send rate, apply backoff/circuit breaker; request target quota if needed.
- **Target accepts but response is lost:** EventBridge may retry; the target must be idempotent.
- **DLQ contains raw payloads:** may include PII/tokens, requiring RAM/retention/masking controls.
- **Fault tolerance allowed + no DLQ:** can drop events once retries exhaust; accept only if aligned with business policy.

## 9. Diagnosing Backlog: Find the Bottleneck Before Scaling

### 9.1. Pipelines Have Chained Capacity Limits

~~~mermaid
flowchart LR
    PRODUCER["Producer 12k/s"] --> NETWORK["Network ingress"]
    NETWORK --> BROKER["Broker write/read quotas"]
    BROKER --> FETCH["Consumer fetch / prefetch"]
    FETCH --> CPU["CPU parse / decrypt"]
    CPU --> POOL["Worker concurrency"]
    POOL --> DBPOOL["Hikari / RDS connection pool"]
    DBPOOL --> DB["RDS writes/locks/IOPS"]
    DB --> HTTP["External Email/Payment API"]
~~~

Actual throughput is bounded by the **active bottleneck**, not the sum of layer capacities. If the bottleneck is an email API capped at **200 requests/s**, adding 100 Kafka consumers will not increase successful emails/s; it will only spike HTTP 429s and retries/DLQs.

### 9.2. Classifying Five Sources of Backlog

| Category | Symptoms | Investigation Focus |
| --- | --- | --- |
| **Traffic spike** | Producer msg/s rises, consumer throughput stays flat | Queue age, retention headroom, burst budget |
| **Consumer capacity** | High consumer CPU, busy threads, healthy broker | Profile JSON/crypto/UDFs, scale if partitions allow |
| **Downstream bottleneck** | Rising RDS/HTTP p95, timeouts, connection pool waiting | SQL/locks/quotas, bulkheads, safe batching |
| **Skew/ordering** | One Kafka partition or RocketMQ message group is very hot | Key distribution, hot groups, partition assignments |
| **Failure/retry storm** | High attempts, low success, rising DLQ/429/5xx | Poison records, auth, schema, exponential backoff |

In production, causes often overlap: producer traffic jumps 4×, RDS is under maintenance, retries double attempts, and ACK timeouts trigger redeliveries. Never decide to add Pods based on a single CPU graph.

### 9.3. Diagnostic Decision Tree

~~~mermaid
flowchart TD
    A["Consumer backlog / lag rising"] --> B{"Producer rate increased?"}
    B -- "Yes" --> C["Determine burst duration, retention, drain target"]
    B -- "No" --> D["Compare consume success rate with baseline"]
    C --> D
    D --> E{"Broker throttling/IO quota?"}
    E -- "Yes" --> F["Broker class/capacity, quotas, partitions/network"]
    E -- "No" --> G{"Consumer CPU/memory high?"}
    G -- "Yes" --> H["Profile consumer, bounded scale"]
    G -- "No" --> I{"Downstream latency/errors rising?"}
    I -- "Yes" --> J["Rate-limit, bulkhead, fix RDS/HTTP target"]
    I -- "No" --> K{"One partition/group hot? Rebalance? Retry?"}
    K -- "Yes" --> L["Per-partition/group investigation"]
    K -- "No" --> M["Trace commits/ACK, clocks, and hidden workers"]
~~~

### 9.4. Observing Hop by Hop

At the same UTC timestamp, capture:

1. Producer accepted/failed sends, message size, p95 publish latency.
2. Broker ingress/egress messages/s, bytes/s, throttles/errors/storage.
3. Consumer group lag count/age and rate of change over 5–15 minutes.
4. Active consumer members, Kafka assignments/rebalances, or RocketMQ queue distribution.
5. Worker process CPU, memory, GC, thread pool queue depth, in-flight messages.
6. Application **successful commits/ACKs per second** and retries.
7. Downstream RDS QPS/CPU/locks/Hikari pending; external HTTP 429/5xx.
8. DLQ growth, oldest message age, remaining retention.
9. Business SLO: event created -> invoice/email persisted, duplicate/missing events.

### 9.5. Separating Consumer Bottlenecks from Downstream Bottlenecks

~~~text
Case A:
  Broker produce 4,000/s
  Consumer process 2,000/s
  Consumer CPU 90%, RDS CPU 20%
  → Consumer-bound; optimize parsing/concurrency, scale conditionally.

Case B:
  Broker produce 4,000/s
  Consumer process 2,000/s
  Consumer CPU 15%, RDS CPU 100%, Hikari pending high
  → RDS-bound; adding consumers can make things worse.

Case C:
  Broker produce 4,000/s
  Consumer processed 4,000/s
  Kafka lag remains high, committed offsets do not move
  → Possible offset commit bug or long-running uncommitted batch.

Case D:
  RocketMQ ready queue time is low
  Consumer lag time high, local buffer wait high
  → Messages are fetched, but the local listener is processing slowly.
~~~

**These are synthetic reasoning examples**, not Alibaba Cloud thresholds. If the broker dashboard shows 0 lag while the finance ledger is missing invoices, investigate **ACK/commit-before-business-outcome**, not scaling as a cure for missing data.

## 10. Scaling Consumers Safely: Scale-Out, Scale-Up, and Ordering Preservation

### 10.1. When Should You Scale-Out?

**Scale-out** adds active instances/Pods to a consumer group. It makes sense when:

- Backlog is growing sustainably or the oldest message age SLO is breached.
- **Consumer-bound**: CPU/GC/JSON parsing or local worker pools are saturated.
- The broker has remaining read capacity and partition/queue assignments can spread out.
- Downstream RDS/APIs have headroom after checking quotas, locks, and p95.
- Graceful scale-in/rolling restart mechanisms prevent work loss and rebalance storms.

**Do not scale-out** simply for a one-minute burst backlog that will drain within SLO using existing capacity; scaling Pods also incurs warm-up, triggers rebalances, and increases cost.

### 10.2. Scale-Up and Concurrency Scaling vs. Scale-Out

| Approach | What Scales? | Benefits | Risks |
| --- | --- | --- | --- |
| **Scale-out Pods/ECS** | More consumer instances | Increases parallel work when assignments exist | Rebalances, connection pools, costs |
| **Scale-up instance** | CPU/RAM/network per worker | Faster parsing/encryption/heavy transforms | Single hot key/partition stays serial |
| **Increase listener threads** | In-process parallelism | Good for I/O-bound tasks | Thread contention, OOM, downstream 429 |
| **Increase Kafka partitions** | Number of parallel work units | Adds assignment capacity | Key ordering/rebalances/metadata, hard to shrink |
| **Increase RocketMQ queues/keys** | Message group distribution as supported | Reduces hot queues when many groups exist | Ordering/SDK/instance limits |
| **Upgrade RDS spec/SQL efficiency** | Increases sink throughput | Solves root bottleneck | Cost, replication, locks |
| **Batch writes** | Fewer round trips | Useful with clear idempotency/transaction boundaries | Large batches complicate timeouts/retries |
| **Throttle producer rate** | Reduces input | Protects the whole system | Request rejection if not queued/rejected cleanly |

### 10.3. Sizing Total DB Connections When Scaling

Example:

~~~text
Consumer Pods = 20
Hikari maximumPoolSize = 16 / Pod
Potential app DB connections = 20 × 16 = 320

If scaled to 80 Pods:
  Potential app DB connections = 80 × 16 = 1,280
  + API Pods + monitoring + DTS + DBA connections
~~~

Not all 1,280 sockets are necessarily active simultaneously, but concurrent rollouts can cause a **connection storm**. Size per-Pod concurrency around DB pools and total DB `max_connections` with headroom; if RDS only handles 2,000 writes/s, cap workers to that throughput.

### 10.4. Bounded Concurrency Is Key

A worker with a **fixed-size pool + bounded queue**:

~~~mermaid
flowchart LR
    BROKER["Message broker"] --> RECEIVE{"Worker slot free?"}
    RECEIVE -- "Yes" --> POOL["Bounded worker pool"]
    POOL --> DB["RDS / HTTP"]
    RECEIVE -- "No" --> STOP["Pause fetch / wait / backoff"]
    POOL --> ACK["ACK only after durable success"]
~~~

**Anti-pattern:** Poll 10,000 messages and dump all of them into an unbounded executor queue. Even with 20 threads, 9,980 messages sit in memory while visibility/retry timers tick, ACKs stall, and deployment/draining becomes hard.

**Practices:**

1. Choose maximum in-flight count K based on RDS/HTTP capacity and memory.
2. Fetch a new batch only when worker slots are available.
3. Give long-running tasks a deadline and cancellation policy.
4. Durable success -> ACK/commit; transient failure -> retry with backoff.
5. Never hold 1,000 uncommitted records in a Kafka partition just because the first record has not finished.
6. Emit metrics: **pool_active, pool_queued, in_flight, processing_duration**.

### 10.5. Semaphores and Bulkheads

~~~java
// Minimal Java pattern: throttling concurrent tasks.
// Not a complete RocketMQ/Kafka listener.
final Semaphore dbWritePermits = new Semaphore(8);

boolean acquired = dbWritePermits.tryAcquire(
    100, TimeUnit.MILLISECONDS);
if (!acquired) {
    // Do not ACK success. Return retryable outcome / bounded backoff
    // according to the broker client API.
    throw new TransientOverloadException("RDS capacity exhausted");
}
try {
    persistIdempotently(event);
} finally {
    dbWritePermits.release();
}
~~~

A `Semaphore` is a **per-process limit**. Across 10 Pods, 8 permits per Pod still allows 80 concurrent RDS writes; if you need a cluster-wide limit, use a **centralized rate limiter, admission controller, token bucket, or quota** with appropriate failure semantics. Do not rely on a simple Redis counter lacking TTL/atomicity for financial correctness.

### 10.6. Producer Throttling and Upstream Backpressure

In some architectures, the producer can be throttled directly:

- Limit events/second per tenant or endpoint.
- Return **HTTP 429 Retry-After** for non-critical requests exceeding quota.
- Write to a **durable outbox/queue** and return accepted if durably saved with a processing plan.
- Prioritize critical business queues such as payment/inventory over analytics/email.
- Apply **token bucket / leaky bucket** with explicit burst size and sustained rate.
- Curb abnormal spikes from cron, backfill, or replay jobs.

Never return HTTP 200 for a payment event if the request only sits in **process memory** without durable persistence. If the broker is down and the API lacks a durable outbox, enforce **fail-closed or fail-open** behavior per business policy—never pretend receipt succeeded.

### 10.7. Per-Hop Time Budgets

| Hop | Required Timeout / Limit | On Exceed |
| --- | --- | --- |
| Broker fetch/poll | Poll wait, batch size | Backoff/throttle, avoid busy-spin |
| JSON decode/validation | Payload size, schema validation | DLQ/quarantine if permanent |
| RDS acquire connection | Hikari `connectionTimeout` | Retryable overload or circuit breaker |
| SQL transaction | Statement/deadline, deadlock retry policy | Rollback transaction, report outcome |
| External HTTP | Connect/read/overall deadline | Bounded retry based on status |
| Message ACK/commit | Acknowledge timeout and retry/resume semantics | May redeliver, requires idempotency |
| Pod termination | Drain grace period | Do not kill before in-flight work completes |

Timeouts at any hop must align with **Kafka `max.poll.interval.ms`**, RocketMQ consumption/invisible duration, or MNS visibility timeout; never allow a 30-minute client timeout when the broker redelivers after 30 seconds.

### 10.8. Ordering and Partition/Key Design

Suppose order 123 has **PAID** and **SHIPPED**:

- With Kafka, using **order_id as the producer key** keeps messages with the same key in the same partition under the active partitioner, preserving offset order within the partition under a single processing stream.
- With RocketMQ ordered messages, set **message group** by order ID and use the same delivery policy across the group.
- With an MNS standard queue, **do not assume global FIFO ordering** just because there is one queue. If business rules require order, design sequence checks / an idempotent state machine or pick product-supported FIFO/ordered capabilities.

**Important:** Retries can alter execution order if consumers offload to multiple threads. Use optimistic locking/version checks in RDS:

~~~sql
-- Illustration of a business state transition with version check.
UPDATE shop_lab.orders_lab
SET status = 'SHIPPED',
    version = version + 1
WHERE order_id = 123
  AND status = 'PAID'
  AND version = 7;
~~~

**If affected rows = 0**, the event may have arrived out of order, duplicated, or the order is not in an allowed state. Do not ACK as success if the business outcome is undetermined; classify as pending, duplicate, or invalid transition per policy. The **version** column must actually exist in the designed schema.

### 10.9. Expand the Consumer Group or Add a New Group?

An **OrderPaid** topic serves two goals: sending emails and updating inventory. Under Kafka:

~~~text
order-paid topic: 12 partitions

Group email-service:
  6 members → each member processes roughly 2 partitions

Group inventory-service:
  3 members → each member processes roughly 4 partitions
~~~

**Adding members to `email-service`** distributes email work within **the same group**. **Creating a new group** does not share `email-service`'s existing backlog; the new group reads an independent stream per its offsets/subscription config and can **trigger duplicate side effects** if performing the same function.

Similarly in RocketMQ, multiple consumer groups subscribing to the same topic normally have **independent subscription relationships**; never create a new group to "help drain" an existing backlog without understanding the consequences.

## 11. Retries, Poison Messages, DLQ, and Idempotency

### 11.1. Three Error Types Requiring Different Handling

| Error Type | Example | Strategy |
| --- | --- | --- |
| **Transient** | RDS timeout, HTTP 503, rate limit 429 | Bounded retry with exponential backoff + jitter |
| **Permanent/poison** | Unparseable JSON, incompatible schema, missing required business key | Quarantine/DLQ, fix data or code before replay |
| **Ambiguous outcome** | DB COMMIT finished but socket reset; HTTP side effect happened but response lost | Query idempotency record/business state before retrying |

**Never ACK success just to stop retries.** Once a poison message is durably routed to a tracked DLQ, the main consumer can advance per policy; however, verify the DLQ write/transaction boundary so messages are not lost in transit.

### 11.2. Exponential Backoff and Jitter

A reference policy:

~~~text
attempt 1: immediately on receive
attempt 2: ~ 1 s + jitter
attempt 3: ~ 2 s + jitter
attempt 4: ~ 4 s + jitter
attempt 5: ~ 8 s + jitter
then: DLQ / operator review
~~~

This is a **hypothetical application-proposed policy**, not the default retry schedule of Kafka/RocketMQ/MNS/EventBridge. **RocketMQ PushConsumer** and **EventBridge** have their own retry mechanisms; do not stack an internal listener retry loop on top of unbounded broker retries, which causes **retry amplification**.

### 11.3. Never Reset Retry Counts to Hide Poison Messages

A message fails because a SQL column was dropped:

~~~text
Retry #1 -> SQL error: Unknown column
Retry #2 -> SQL error: Unknown column
Retry #3 -> SQL error: Unknown column
...
~~~

Adding 100 consumer replicas will not help. Instead:

1. Pause the affected group/partition when policy mandates strict ordering.
2. Classify the **schema drift** error.
3. Retain the raw message in an access-controlled DLQ/quarantine.
4. Fix the consumer/schema/transform.
5. Replay in order with idempotency.
6. Verify backlog drain and business reconciliation results.

### 11.4. A DLQ Must Be a Complete Operational Process

A DLQ is more than just a topic name:

| Item | Questions |
| --- | --- |
| **Routing** | When does a message enter the DLQ? Is it discarded if DLQ is disabled? |
| **Retention** | Is it long enough for on-call to pick up the ticket? |
| **Schema** | Does it preserve original payload, `event_id`, attempt count, error type? |
| **Security** | Does the payload contain tokens/PII? RAM/ACLs? |
| **Monitoring** | Who is alerted when DLQ depth > 0? |
| **Ownership** | Which team owns each event type? |
| **Replay** | Are dry runs, throttling, and idempotency in place? |
| **Success criteria** | Can DB/invoice correctness be proven after replay? |
| **Cleanup** | When are resolved messages deleted/released? |

**Never republish the entire DLQ during peak hours** just to "clear the alert." Replaying can trigger duplicate emails/payments/webhooks and multiply the backlog if the root cause remains unfixed.

### 11.5. Idempotency Using an Inbox Table in RDS

To handle duplicate deliveries, the consumer stores a unique **business event ID**:

~~~sql
-- Example schema for RDS MySQL LAB.
CREATE TABLE consumer_inbox (
  consumer_name VARCHAR(100) NOT NULL,
  event_id VARCHAR(120) NOT NULL,
  processed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (consumer_name, event_id)
) ENGINE=InnoDB;

CREATE TABLE invoice_lab (
  invoice_id BIGINT NOT NULL AUTO_INCREMENT,
  order_id BIGINT NOT NULL,
  event_id VARCHAR(120) NOT NULL,
  amount DECIMAL(14,2) NOT NULL,
  PRIMARY KEY (invoice_id),
  UNIQUE KEY uk_invoice_event_id (event_id)
) ENGINE=InnoDB;
~~~

The consumer executes within **one RDS transaction**:

1. **INSERT INTO consumer_inbox** with key **(consumer_name, event_id)**.
2. On unique key conflict, this event may already have been committed; verify status/outcome and do not create a duplicate side effect.
3. If new, update business rows and insert the invoice in **the same transaction**.
4. **COMMIT**.
5. Only after the durable commit, perform **Kafka offset commit / RocketMQ ACK / MNS DeleteMessage**.

If the transaction rolls back, neither the inbox record nor the invoice is persisted (per InnoDB transaction semantics). If the broker ACK fails after COMMIT, the event may be redelivered, but the **unique key** prevents creating a second invoice.

### 11.6. Race Conditions and Ambiguous Commit Example

~~~mermaid
sequenceDiagram
    participant B as Broker
    participant C as Consumer
    participant R as RDS
    B->>C: OrderPaid(event_id=e-42)
    C->>R: BEGIN + inbox INSERT + invoice INSERT + COMMIT
    R-->>R: Commit successful
    Note over R,C: TCP reset before COMMIT response
    C-->>B: No ACK / timeout
    B->>C: Redeliver e-42
    C->>R: Check inbox primary key e-42
    R-->>C: Already processed and invoice exists
    C->>B: ACK success
~~~

**Exactly-once business effect** is achieved through **idempotent transactions/constraints**, not by the consumer SDK alone. If the side effect involves sending an email or HTTP payment outside RDS, add a **receiver-side outbox/inbox**, provider-side idempotency keys, or reconciliation to prevent unintended duplicate deliveries.

### 11.7. Transaction Scope and Offset ACK Ordering

In Kafka, if a partition holds events in order at offsets **100, 101, 102** and record 101 is not finished yet:

~~~text
offset 100: done
offset 101: processing failed
offset 102: done

Committing offset 103 = declaring all offsets < 103 processed
→ offset 101 can be skipped on restart.
~~~

Therefore, if processing concurrently within a partition, you must **commit the contiguous completed offset** (101 in the example), not the highest offset that happened to finish. You can either process sequentially per partition for simplicity, or use a per-partition **ack tracker** alongside proper pause/resume.

**Do not arbitrarily commit Kafka offsets from another thread** if the consumer client is not thread-safe. Per the Kafka Java Consumer API, poll/commit/seek/assignment should be coordinated on one poll thread; workers exchange state through bounded queues with rebalance-aware lifecycles.

### 11.8. Poison Messages and Ordered Streams

If an order has three transitions **CREATED -> PAID -> FULFILLED** and the PAID message fails:

- **Ordered queue/message group:** usually pause/retry PAID before processing FULFILLED, because skipping PAID breaks business order.
- **Concurrent delivery:** PAID may move to a DLQ while other messages proceed, but the RDS state machine must detect that FULFILLED is invalid without PAID.
- **DLQ replay:** do not replay FULFILLED ahead of PAID out of order unless business logic uses version checks/compensation.

**Never pin all orders to a single ordering key** for convenience: it turns all orders into a single serial stream and causes head-of-line blocking. Partition by **order_id/business aggregate** with sufficient key diversity.

### 11.9. Retention Is a Processing Deadline, Not Just a Storage Setting

If a backlog grows to **2 million messages** while the oldest unprocessed message age approaches **24-hour Kafka retention**, operations can lose data early even if the drain rate is faster than yesterday.

Monitor:

- Age of the oldest unprocessed record relative to retention/expiry.
- Backlog drain rate, projected time-to-zero, and projected expiry.
- DLQ retention, retry schedules, and visibility timeouts.
- Contingency plans for prolonged broker/consumer outages.
- Whether **replay from a durable source** (outbox/RDS CDC/OSS) is available.

When retention is nearly exhausted, treat it as a **data-loss incident with a hard deadline**, not a routine capacity warning.

## 12. Spring Boot Consumer: Configuration and Acknowledgement Lifecycle

### 12.1. Spring Boot with ApsaraMQ for Kafka

A Spring Boot application uses **spring-kafka** (aligned with Spring Boot / Apache Kafka client versions). Kafka brokers reside in an **ApsaraMQ for Kafka instance/VPC**; never hardcode SASL passwords in source code.

~~~xml
<!-- pom.xml fragment; version managed by the Spring Boot BOM. -->
<dependency>
  <groupId>org.springframework.kafka</groupId>
  <artifactId>spring-kafka</artifactId>
</dependency>
~~~

~~~yaml
# application.yml – lab example; replace endpoints and secrets for the target instance.
spring:
  kafka:
    bootstrap-servers: kafka-broker-1.lab.internal:9092,kafka-broker-2.lab.internal:9092
    consumer:
      group-id: invoice-worker-lab
      enable-auto-commit: false
      auto-offset-reset: earliest
      max-poll-records: 100
      properties:
        max.poll.interval.ms: 300000
        session.timeout.ms: 45000
    listener:
      ack-mode: manual_immediate
      concurrency: 3
~~~

**Values are illustrative only:** Never set `earliest` on an existing production group without planning replay impact. **session.timeout.ms** may be constrained by broker/client protocol bounds and must be verified against limits—do not set 45 seconds arbitrarily. **listener concurrency 3** creates multiple Kafka consumer threads/containers inside one application instance; **4 Pods × 3 = 12 group members**, which must match the Kafka partition count—do not mistakenly assume there are only four consumers.

### 12.2. Listener with Manual Acknowledgement

~~~java
// Spring Kafka Java example using common APIs; assumes:
// OrderPaidEvent, InvoiceService, dependencies, and corresponding imports exist.
@Component
public class InvoiceKafkaListener {
    private final InvoiceService invoiceService;

    public InvoiceKafkaListener(InvoiceService invoiceService) {
        this.invoiceService = invoiceService;
    }

    @KafkaListener(
        topics = "shop-order-paid-lab",
        groupId = "invoice-worker-lab")
    public void receive(
            ConsumerRecord<String, OrderPaidEvent> record,
            Acknowledgment acknowledgment) {
        OrderPaidEvent event = record.value();

        // processIdempotently executes the RDS transaction in the service bean.
        // When the method returns, the transaction must have COMMITted successfully.
        invoiceService.processIdempotently(event);

        // Commit/ack offset only after durable business success.
        acknowledgment.acknowledge();
    }
}
~~~

**Do not use this snippet as a complete production listener**: it requires JSON deserializer/trusted types or schema registry config, error handlers, rebalance behavior, telemetry, TLS/SASL, key validation, and DLQ handling. When `processIdempotently` throws an exception, the listener must not ACK success; **Spring Kafka `DefaultErrorHandler`** must be explicitly configured for retry/backoff, seek/commit behavior, and DLT routing.

**Limitation:** **Acknowledgment.acknowledge()** in Spring Kafka acknowledges at the **offset/partition** level; it is not synchronized in a transaction with RDS. If ACK fails after DB commit, the record can redeliver, making **idempotency** the final safeguard.

### 12.3. Transactional Service with Unique Event ID

~~~java
// Pseudocode close to real Java; Repository/exception classifier omitted.
@Service
public class InvoiceService {
    private final InboxRepository inbox;
    private final InvoiceRepository invoices;

    @Transactional
    public void processIdempotently(OrderPaidEvent event) {
        // INSERT inbox (consumer_name, event_id) with PRIMARY KEY.
        // If already exists, verify invoice/outcome and return.
        if (!inbox.tryInsertUnique("invoice-worker", event.eventId())) {
            ensurePreviouslyCompleted(event);
            return;
        }

        invoices.insertOnceByEventId(
            event.orderId(), event.eventId(), event.amount());
        // Transaction commits after the method exits cleanly.
    }
}
~~~

**JPA/SQL note:** An `INSERT` violating a unique constraint can mark the current transaction as rollback-only. Production code cannot merely catch `DataIntegrityViolationException` and continue using the same transaction; you may need controlled `INSERT IGNORE` / database upsert, a separate transaction branch, or reading the processed state per an appropriate repository pattern. **Do not assume `tryInsertUnique` is a built-in primitive** in Spring Data: it is an application method that must implement the correct semantics.

### 12.4. Kafka Backpressure with Pause/Resume

When RDS experiences transient failures:

- Reduce **max.poll.records** or listener concurrency within a tested range.
- With Spring Kafka **ConcurrentMessageListenerContainer**, the container provides **pause()/resume()** APIs (depending on version) to temporarily stop dispatching records to the listener while polling/heartbeats remain coordinated by the container.
- Never call **Thread.sleep(600000)** inside a Kafka listener to "wait for DB recovery"; this can exceed `max.poll.interval.ms` and trigger a rebalance.
- If using async offloading, maintain in-order offset commits and thread safety via container APIs.

**Pause is not a commit.** A paused partition still holds backlog on the broker and offset retention still applies; pausing longer than retention can cause a data gap upon resume.

### 12.5. Spring Boot with RocketMQ 5.x

The ApsaraMQ for RocketMQ 5.x SDK provides **PushConsumer** with `MessageListener` and **SimpleConsumer** with receive/acknowledge APIs. Below is **conceptual pseudocode**, independent of a specific SDK release:

~~~java
// PSEUDOCODE: verify SDK 5.x, builder, credentials, and endpoint.
RocketMQPushConsumer consumer = buildPushConsumer(
    endpointFromConfig,
    consumerGroupFromConfig,
    topicFromConfig,
    message -> {
        try {
            OrderPaidEvent event = decodeAndValidate(message.body());
            invoiceService.processIdempotently(event);
            return ConsumeResult.SUCCESS;   // Only after RDS commit
        } catch (TransientDownstreamException e) {
            return ConsumeResult.FAILURE;   // SDK/broker retry
        } catch (PermanentSchemaException e) {
            // Route/quarantine via supported DLQ strategy;
            // never accidentally ACK and drop the message.
            return ConsumeResult.FAILURE;
        }
    });
~~~

**Actual RocketMQ 5.x APIs/classes** must be taken from documentation and the pinned Java SDK version; classes named `RocketMQPushConsumer` or helpers named `buildPushConsumer` do not exist across every SDK. In real code, documented classes such as **PushConsumer**, **MessageListener**, **ConsumeResult**, and **ClientServiceProvider** play corresponding roles; configure **consumer group, filters, credential provider, and TLS/VPC endpoint** according to the product.

### 12.6. SimpleConsumer Polling Pattern

~~~text
while running:
  available = permits.availablePermits()
  if available == 0:
      wait briefly, do not receive more
      continue

  batch = simpleConsumer.receive(
      maxMessages=min(available, configuredBatchLimit),
      invisibleDuration=p99ProcessingTimePlusMargin)

  for each message:
      acquire bounded permit
      try:
          processIdempotently(message)
          acknowledge only after business durable commit
      catch retryable:
          do not report success; let retry policy apply
      finally:
          release permit
~~~

When processing a batch concurrently, ensure each message retains its own **receipt handle/ack context**, the invisible duration remains valid, and in-flight tasks are not lost on Pod shutdown. Avoid unbounded `CompletableFuture` lists accumulating tens of thousands of messages in the heap.

### 12.7. MNS Polling Pattern and Receipt Handle

~~~text
message = mnsQueue.receiveMessage(longPolling)
try:
    processIdempotently(message.body, event_id)
    mnsQueue.deleteMessage(message.receiptHandle)
except TemporaryFailure:
    # Do not delete. Message returns to Visible when visibility expires.
    # Optionally call ChangeMessageVisibility to extend if the job is still progressing.
except PermanentFailure:
    # Route/quarantine per designed workflow and confirm durably.
    # Never silently delete to hide errors.
~~~

This is **pseudocode**, not exact methods from a specific Java MNS SDK version. MNS **DeleteMessage with ReceiptHandle**, Kafka **offset commit**, and RocketMQ 5.x **ACK/return consume result** cannot be swapped interchangeably while preserving the same semantics.

### 12.8. Graceful Shutdown on ACK/ECS

During Kubernetes rolling updates or scale-in:

1. Receive **SIGTERM** and switch readiness so no new service traffic is accepted.
2. **Stop/pause fetching** broker messages and do not accept new batches.
3. Wait for active in-flight tasks to finish or reach the grace deadline.
4. Commit/ACK only messages that were genuinely durably processed.
5. Unfinished messages must be **redelivered** by the broker per retry/visibility policy.
6. Cleanly close Kafka consumer / RocketMQ client and HikariCP.

~~~yaml
# LAB Kubernetes Deployment snippet, not a complete manifest.
spec:
  template:
    spec:
      terminationGracePeriodSeconds: 90
      containers:
        - name: invoice-worker
          image: registry.example.invalid/shop/invoice-worker:lab-v1
          resources:
            requests:
              cpu: "500m"
              memory: "512Mi"
            limits:
              cpu: "2"
              memory: "1Gi"
~~~

**A 90-second grace period does not guarantee completion** if an event takes 5 minutes. Align visibility/invisible duration, maximum processing time, bounded batches, shutdown hooks, and SDK close behavior. If a worker crashes abruptly, idempotency handles redelivery.

### 12.9. Reconciling HTTP Side Effects

For sending emails, if the provider **already sent** the email before the response timed out, the consumer cannot tell whether to retry. Use:

- Unique **notification_id/event_id** in the DB.
- Provider idempotency APIs when available.
- An outbox worker tracking status and request IDs.
- If the provider lacks idempotency, deliberately design **at-least-once vs. at-most-once business semantics**; never promise exactly-once delivery from the broker alone.

For payments, use the **payment provider's idempotency/reconciliation protocol**, not just a Redis lock or Kafka key. If the API returns 503 after the provider has already captured funds, blind retries can issue multiple charges.

## 13. Autoscaling Consumers on ACK: HPA and Custom Queue Metrics

### 13.1. CPU HPA Does Not Inherently Understand Queue Lag

ACK is Alibaba Cloud's managed Kubernetes service. **Horizontal Pod Autoscaler (HPA)** on CPU/memory helps when consumers are CPU-bound, but it cannot natively read:

- Kafka consumer group lag per partition.
- RocketMQ consumer lag time/local buffer.
- MNS visible/invisible message counts.
- Oldest message age SLOs and RDS downstream headroom.

If workers block waiting on RDS/HTTP (low CPU) while the backlog grows, **CPU HPA will not scale properly**. Scaling on queue metrics requires a **metrics adapter / external metrics provider** or a compatible event-driven autoscaling solution (such as **KEDA** deployed and verified in ACK). These are **optional add-on components**, and you should not claim that all ACK clusters include every broker scaler out of the box.

### 13.2. Conditions for Autoscaling to Be Effective

**An autoscaler should only scale up to the actually useful capacity**:

~~~text
maxUsefulKafkaConsumers = total assigned topic partitions
maxRDSConsumers         = floor(RDS write throughput budget / per-consumer rate)
maxBudgetConsumers      = cap from cost/resource quota
maxSafeConsumers        = min(maxUsefulKafkaConsumers,
                              maxRDSConsumers,
                              maxBudgetConsumers)
~~~

This is a **conceptual model**. For a group subscribing to multiple topics/assignments, useful consumer count depends on total partition assignments and distribution rather than a single topic. RocketMQ and MNS are not strictly bound by a Kafka partition count, yet remain constrained by queues, key ordering, and downstream capacity.

### 13.3. Risks of Backlog-per-Pod Scaling

A commonly proposed rule:

\[
N_{\mathrm{desired}}
\approx \left\lceil\frac{B}{B_{\mathrm{target/pod}}}\right\rceil.
\]

For example, with a backlog of 60,000 and a target of at most 5,000 messages/Pod -> **12 Pods**. However, this rule **ignores processing speed**: 12 Pods processing only 100 msg/s each will drain slowly; if RDS only sustains 300 msg/s, 12 Pods can overload the database.

A sounder rule accounts for:

- **Backlog growth rate** and drain deadline.
- Successful completion rate per healthy Pod.
- Kafka partition/ordering upper bound.
- Downstream quotas and observed p95.
- Startup warm-up time and rebalance overhead.
- Retry rate, DLQ growth, and retention headroom.

### 13.4. Scale-Up / Scale-Down Stabilization

Evaluate over a sufficiently long window instead of changing replicas every few seconds:

| Condition | Reference Autoscaler Behavior |
| --- | --- |
| Backlog growing for 10 minutes, high worker CPU, healthy downstream | Scale up 1–2 Pods per step |
| Continuous Kafka rebalances occurring | Hold replicas steady, investigate |
| Rising RDS errors/latency | Scale down / pause consumer fetch, fix bottleneck |
| Backlog near 0 while scheduled messages remain | Keep `minReplicas` if required by SLO |
| Backlog shrinking and very low for 30 minutes | Scale in gradually, drain safely |
| Rising DLQ from invalid schemas | Stop scaling, fix poison/producer schema |

**Minute counts and Pod steps are policy examples**, not default HPA settings. HPA behavior supports configurable stabilization windows and rate limits; tune them against broker client rebalances and workload characteristics.

### 13.5. KEDA or External Metrics: Conditional Deployment

Design example, not a complete KEDA installation manifest:

~~~yaml
# PSEUDOCONFIG for autoscale policy; do not apply directly.
workload: invoice-worker
metric_source: kafka_consumer_group_lag
consumer_group: invoice-worker-lab
min_replicas: 2
max_replicas: 8
target_lag_per_replica: 3000
scale_out_cooldown: 120s
scale_in_stabilization: 600s
require_downstream_healthy: true
requires_kafka_partition_count_check: true
~~~

When deploying KEDA in practice:

1. Verify **ACK Kubernetes version, KEDA version, scaler/provider support**, IAM/RAM, and network reachability.
2. Configure the Kafka/RocketMQ metric adapter with the proper type, credentials, and group.
3. Avoid committing passwords inside `ScaledObject` or plain YAML in Git; use a secret provider.
4. Test **zero lag, broker outage, high lag, rebalance, and scale-to-zero** before production.
5. Cap `maxReplicas` according to **partitions, RDS connections, security groups, and budget**.
6. Set an appropriate `minReplicas` if cold starts / scale-to-zero would breach processing SLOs.
7. Alert when the metric provider is unavailable: HPA may hold or alter replicas per policy without guaranteeing desired capacity.

### 13.6. Scaling Flink Consumers Differs from Spring Workers

If events are processed by **Realtime Compute for Apache Flink**, backpressure and scaling operate at the level of **Flink operators/task parallelism, checkpoint/state rescaling, and sink throughput**. Do not apply Pod HPA to a managed Flink deployment as you would for a Spring Kafka listener. For Flink, inspect:

- Source partitions and operator busy/backpressured/idle ratios.
- Kafka offset lag, watermarks, and checkpoint alignment/duration.
- Keyed state skew, state TTL, and savepoint compatibility.
- Resource CUs, resource queues, and sink capacity.

**A Kafka consumer group backing a Flink job** may require scaling the Flink deployment rather than adding Spring Boot Pods.

## 14. Monitoring, Alerting, and SLOs for Event Processing

### 14.1. Monitor Five Layers Simultaneously

~~~mermaid
flowchart LR
    P["Producer accept/reject rates"] --> DASH["Messaging health dashboard"]
    B["Broker throughput/storage/lag"] --> DASH
    C["Consumer active/inflight/retry"] --> DASH
    D["RDS/HTTP downstream latency"] --> DASH
    E["Business completion SLO"] --> DASH
    DASH --> ONCALL["SRE / Messaging / App / DBA on-call"]
~~~

| Layer | Essential Metrics | Key Question |
| --- | --- | --- |
| **Producer** | Send success/error, latency, producer retries, msg size | Is the broker receiving events? |
| **Broker** | Ingress/egress, topic/group backlog, throttling, disk, quota | Is the broker storing events safely? |
| **Consumer** | Active members, in-flight, success/attempt rates, processing p95/p99, rebalance count | Is the handler processing/ACKing in time? |
| **Downstream** | RDS CPU/IOPS/locks, Hikari pending, HTTP 429/5xx, OSS TPS | Is there a bottleneck outside the broker? |
| **Business** | Order->invoice age, email delivery, duplicate/missing side effects, DLQ count | Are users getting results on time and exactly once? |

### 14.2. Kafka Metrics in Console and CloudMonitor

Per **ApsaraMQ for Kafka CloudMonitor**:

- **Consumer group accumulation** and per-topic/partition lag.
- Producer/consumer message rates and network throughput.
- Instance CPU/disk/storage depending on instance type.
- Consumer group online count and rebalance details.
- Alerts when quota/disk pressure or backlog grows.

CloudMonitor data has an **aggregation/refresh delay**; during an incident, check exact timestamps/Regions/groups and inspect detailed consumer group offsets. Several lag metrics rely on **committed consumer offsets** and can misrepresent business status if code commits improperly.

### 14.3. RocketMQ Metrics in Dashboards/ARMS

Per **RocketMQ 5.x Dashboards (2026)**:

- **Ready message queue time**: waiting to be fetched.
- **Consumer lag time**: waiting to finish processing/acknowledgement.
- **PushConsumer local buffer queue size/bytes/wait time**.
- **DLQ messages per minute**, consume retry count, and consumer rates.
- Topic/group metrics and per-client distribution where supported.

Metrics may be exported via **Prometheus-compatible dashboards** or related management products depending on edition/Region. Do not assume all RocketMQ 4.x metric names match RocketMQ 5.x.

### 14.4. MNS and EventBridge Metrics

| Source | What to Observe |
| --- | --- |
| **MNS** | Active/Inactive message counts, oldest age, Receive/Delete call success, and queue retention |
| **EventBridge** | Event delivery success/failure, retries/exhausted, DLQ count, stream/task state |
| **Function Compute target** | Invocations, concurrency/throttling, duration, 4xx/5xx |
| **RDS target** | Connections, QPS, CPU, slow queries, locks |

Never treat MNS **ReceiveMessage calls/s** as successful business completions; only **DeleteMessage after durable processing** approximates completed throughput. Likewise, successful EventBridge delivery into Kafka does not prove downstream consumers completed the side effect.

### 14.5. SLOs Based on Message Age, Not Count Alone

Example SLO for **invoicing**:

~~~text
99% OrderPaid → InvoicePersisted within 60 seconds
99.9% OrderPaid → InvoicePersisted within 5 minutes
No confirmed duplicate successful invoice per event_id
No lost accepted OrderPaid events
DLQ messages reviewed within 30 minutes
~~~

This is a **learning SLO**, not an Alibaba Cloud service SLA. Track end-to-end histograms from producer `event_id` -> RDS invoice write timestamp; if clocks are unsynchronized, rely on trusted timestamps/broker times to infer latency.

**Lag=0** does not ensure the SLO if the consumer committed before RDS insert; **latency=100ms** does not prevent duplicate invoices if idempotency is broken.

### 14.6. Alert Matrix and Action Owners

| Illustrative Trigger | Severity | Owner | Action |
| --- | --- | --- | --- |
| Oldest unprocessed message age > 60s for 10 min | P1 | App consumer owner | Inspect lag growth/latency |
| Kafka lag grows > 100k in 5 min | P1/P2 | Messaging + app | Check producer spike/assignments |
| RocketMQ local buffer wait > 30s | P1/P2 | App owner | Check listener/threadpool/RDS |
| RDS p95/CPU high as consume rate rises | P1 | DBA + app | Throttle, optimize DB |
| DLQ depth > 0 for payment/invoice | P0/P1 | Business/on-call | Reconcile, halt unsafe retries |
| Kafka rebalance count climbing steadily | P1/P2 | App/platform | Check poll interval/churn |
| Message age approaching retention | P0 | Data/on-call | Mitigate data-loss deadline |
| EventBridge target delivery 429/5xx | P1/P2 | Integration team | Backoff, target capacity |
| Large MNS Invisible count not dropping | P1/P2 | Worker team | Visibility timeout/failed deletes |

Thresholds are examples and do not replace production alert definitions. Always attach **time windows, escalation paths, runbook links, and on-call ownership**, and avoid noisy alerts on queues with scheduled messages or seasonal traffic.

### 14.7. Tracing and Correlation IDs

Message payloads/envelopes should contain:

~~~json
{
  "event_id": "evt-order-000123",
  "event_type": "OrderPaid",
  "schema_version": 2,
  "order_id": 123,
  "correlation_id": "req-8e2b",
  "event_time_utc": "2026-11-29T04:10:00Z"
}
~~~

From a single `event_id`, you can trace:

~~~text
Orders API (COMMIT)
  → Outbox publisher (Broker ACK)
  → Kafka/RocketMQ delivery
  → Consumer attempt (count, error code, Pod)
  → RDS invoice COMMIT
  → Consumer ACK/commit
~~~

Never log raw tokens, street addresses, emails, or unnecessary PII payloads. A correlation ID is not a secret, but inputs must be sanitized and log retention set per data policy.

### 14.8. Burn Rate and Backlog Trends

Define an **SLO time budget** and track the share of messages exceeding 60 seconds over a rolling window. A queue with a 100,000 backlog draining quickly with a 3-second oldest age may be less alarming than a queue with only 1,000 messages whose oldest message is **3 hours old**.

When alerting:

- Use **backlog count** to measure work volume.
- Use **oldest age / consumer lag time** to measure user impact and retention risk.
- Use **backlog derivative** to see the trend direction.
- Use **successful completion throughput** to gauge recovery rate.
- Use **business correctness** to confirm work actually completed accurately.

## 15. Security, Availability, and Cost Control

### 15.1. Securing the Producer–Broker–Consumer Path

~~~mermaid
flowchart LR
    API["ECS / ACK Producer"] --> VPC["VPC private endpoint"]
    VPC --> MQ["RocketMQ / Kafka / MNS"]
    MQ --> ACL["RAM / ACL / authentication"]
    ACL --> POD["ACK Consumer Pod"]
    POD --> RDS["RDS private endpoint"]
    MQ -. "CloudMonitor / audit" .-> SEC["Security + observability"]
~~~

Checklist:

1. Use **VPC/private endpoints**, verifying the correct Region, VPC/vSwitch, routes, and security groups per product type.
2. Configure **SASL/SSL/TLS** on Kafka where supported; RocketMQ client credentials and TLS/endpoints per edition; MNS request signatures/RAM policies.
3. Never open a broker's public Internet endpoint or whitelist `0.0.0.0/0` just to fix network timeouts.
4. Apply **RAM least privilege**: producers can publish only to designated topics; consumers can subscribe/receive; creating/deleting topics belongs to a separate admin role.
5. Never hardcode AccessKeys, SASL passwords, or database passwords in Java/YAML/Git/SLS logs. Use Secrets Manager / ACK secrets / approved credential providers.
6. Define dedicated **DLQ security**, since DLQs often hold raw payloads containing PII.
7. Govern **message schema validation**, maximum payload size, encoding, compression, retention, and topic access.
8. Monitor **ActionTrail/control-plane audit** logs for topic/group/permission/retention changes; use message traces and application logs for business auditing.

### 15.2. Consumer Group Is a Business Boundary, Not Sufficient IAM

A consumer group manages subscriptions, offsets, and retries, **not access control**. Another team holding credentials to read that group/topic can still access data unless blocked by ACL/RAM. Design permissions:

| Identity | Minimum Permissions | Should Not Have |
| --- | --- | --- |
| Orders API producer | Publish to `order-events` topic | Delete topics, reset consumer offsets |
| Invoice consumer | Subscribe/read `order-events`, write RDS invoices | Read entire database / customer PII |
| Analytics Flink service | Consume topic, write Hologres/OSS | Payment capture credentials |
| DLQ replayer | Read DLQ and rate-limited publish to target | Account-wide broker admin |
| SRE operator | Read metrics/traces, scale deployments | Arbitrary DML on the payment ledger |
| Security auditor | Read scoped audit events | Unnecessary decryption of raw payment payloads |

### 15.3. Data Residency, Masking, and Retention

- Never include full **payment card numbers, passwords, tokens, or full customer profiles** inside messages if downstream services do not need them.
- Use **schema contracts** and payload encryption/tokenization where appropriate.
- Message retention is a **data policy**: it retains raw payloads for days, not merely a storage-tuning knob.
- For cross-Region routing, check data residency/egress rules and compliance requirements.
- If messages enter a DLQ, enforce retention/deletion after resolution and audit who reads or replays them.
- Do not treat Kafka topic compaction or MNS expiry as full "right to erasure" enforcement across downstream copies.

### 15.4. Cost Drivers by Service

| Item | Kafka | RocketMQ | MNS | EventBridge |
| --- | --- | --- | --- | --- |
| Broker/instance specification | Based on instance capacity/edition | Based on instance/edition/quota | Request/storage-based per product | Per event/delivery/task and integration type |
| Message count/throughput | Ingress/egress and quotas | Message processing/storage and instance limits | Send/receive/delete API calls | Events ingested/delivered |
| Partition/queue count | Resource/metadata/throughput | Queue/group/consumer overhead | Queue count/API activity | Rules/streams/targets |
| Retention | Broker disk/storage | Broker retained message storage | Message retention | Replay/DLQ storage per target |
| Retries | Extra consumption/network/CPU | Retry deliveries + DLQ | Extra receive requests | Retry attempts and target calls |
| Cross-zone/cross-region | Network/DR | Network/DR | Network/data transfer | Cross-region routing |
| Consumers on ECS/ACK | Compute Pods, network, logs | Similar | Similar | Target/Function Compute cost |

**Never assume fixed pricing across Regions or editions.** Alibaba Cloud pricing varies by instance class, billing mode, throughput quota, traffic, storage, and service. Use the official pricing calculator and billing console, separating broker charges from ECS/ACK/RDS/CloudMonitor/ARMS/SLS.

### 15.5. Hidden Costs of Hasty Scaling

~~~text
Initial:
  4 consumer Pods × 1 CPU request
  Kafka topic 8 partitions
  RDS can handle 2,000 writes/s

Emergency scaling:
  32 consumer Pods × 1 CPU request
  Only 8 assigned partitions, 24 Pods mostly idle
  Hikari pools / logging / networking cost rises
  RDS quota remains 2,000 writes/s

Net gain can be ≈ 0, net cost increases.
~~~

Synthetic figures. The **TCO of a backlog incident** includes:

\[
C_{\mathrm{total}}
=C_{\mathrm{broker}}+C_{\mathrm{consumer\ compute}}
+C_{\mathrm{network}}+C_{\mathrm{logs}}
+C_{\mathrm{downstream}}+C_{\mathrm{retries/DLQ}}.
\]

Cost guardrails:

- Tag broker and consumer deployments with **project, environment, owner, costcenter**.
- Cap **maxReplicas**, burst concurrency, and Hikari maximum connections.
- Set cost and capacity alerts, tracking retained bytes and consumer lag.
- Stop lab workers and release resources strictly by ownership and retention policy.
- Only raise partition counts or broker classes when profiling proves it is needed.
- Control log ingestion: logging every message at 10,000 msg/s creates huge SLS bills and PII exposure.

### 15.6. Availability Does Not Equal Lossless Event Processing

Broker high availability, multi-zone ECS/ACK, and multi-zone RDS improve uptime, yet business events can still be lost due to:

- Producer failing to inspect send results.
- DB commit without an outbox when MQ publish fails.
- Consumer ACKing/committing before the business transaction.
- Retention expiring before backlog drains.
- Retries exhausted with DLQ disabled.
- Botched DLQ replays or lacking operational ownership.
- Schema/parsers silently dropping invalid records.

True business reliability requires **durable producer acceptance, consumer idempotency, retry/DLQ handling, and reconciliation**—not merely buying extra AZs.

## 16. Runbook for Handling Growing Backlog in Production

### 16.1. Goals and Priority Levels

**Priority number one is preventing data loss and duplicate side effects.** Recovering SLO and draining the backlog come next. For an order system:

| Priority | Item | Principle |
| --- | --- | --- |
| P0 | Payment/inventory correctness | Never false-ACK or replay duplicates |
| P1 | Retention/deadline data loss | Preserve durable sources, recover before expiry |
| P1 | Downstream outage | Throttle ingest/consume rates to protect RDS |
| P2 | Email/analytics freshness | Drain backlog within allowed window |
| P2 | Cost/scale | Scale at the actual bottleneck |

### 16.2. Role Assignments

| Role | Responsibilities |
| --- | --- |
| Incident Commander | Selects mitigation, GO/NO-GO, timeline |
| Messaging operator | Broker/quota/lag/retention, group/partition details |
| App consumer owner | Concurrency, ACK/idempotency, deployments/retries |
| DBA/Downstream owner | RDS/API TPS, locks, HTTP limits |
| Data/Business owner | Reconciles accepted vs. processed events, DLQ |
| SRE/Platform | ACK HPA, monitoring, cost/rate limits |
| Security owner | Credentials/ACL/PII, auditing if required |

### 16.3. Twelve Incident Response Steps

1. **Confirm the symptom:** how long have backlog count and oldest age been rising? One group or the whole instance?
2. **Record scope:** Region, instance, topic, consumer group, SDK version, UTC timestamp, earliest affected event.
3. **Assess data-loss deadline:** remaining retention, whether DLQ is enabled, whether accepted events exist in another durable source.
4. **Measure rates:** producer accepted rate, consumer successful completion rate, retries, and DLQ rate.
5. **Inspect broker:** errors, quotas/throttling, CPU/disk/network, partition distribution.
6. **Inspect consumers:** active members, Kafka rebalances, RocketMQ local buffers, MNS invisible counts; CPU/GC/threads.
7. **Inspect downstream:** RDS SQL/locks/Hikari, email API/FC 429s, network latency.
8. **Classify root cause:** spike, consumer-bound, broker-bound, downstream-bound, poison message, skew/rebalance.
9. **Choose minimal mitigation:** throttle/pause, fix poison/schema, repair downstream, then scale appropriately.
10. **Verify impact:** negative lag derivative, falling oldest age, rising completion throughput, healthy p95 and RDS.
11. **Business reconciliation:** accepted events vs. invoice/payment rows vs. DLQ/pending; handle duplicates.
12. **Post-incident:** revert temporary overrides, update capacity models, retry budgets, alerts, and cost reports.

### 16.4. When Downstream RDS Is Overloaded

**Do not add workers immediately.**

1. Cap fetch concurrency and RDS write permits.
2. Leave messages in the broker (within retention) instead of prefetching into unbounded local queues.
3. Measure slow queries/locks and apply permitted SQL/index fixes or RDS scaling.
4. Separate critical from optional work; emails/analytics can lag behind payments.
5. Lower retries and add jitter; prevent 429/503 storms.
6. Once RDS recovers, ramp up consumption gradually while watching p95/CPU/locks.
7. Close the incident only when queue age and business correctness meet SLO.

### 16.5. When Kafka Lag Grows Due to Rebalances

Check:

- Rebalance details in the ApsaraMQ console: frequency and reasons.
- Whether HPA/Pod autoscaling is oscillating repeatedly (`5 -> 20 -> 5` Pods).
- Whether batch processing exceeds `max.poll.interval.ms`.
- Whether heartbeats/network between Pods and brokers are timing out.
- Consumer member IDs, startup/shutdown churn, and assignor/protocol compatibility.

Mitigation:

1. Stabilize replicas and reduce batch sizes / blocking handlers.
2. Tune **max.poll.records, deadlines, and poll-thread offloading** properly for the client.
3. Enable static membership / cooperative rebalancing **only if supported by version/protocol** and pre-tested.
4. Confirm partitions are reassigned properly and offsets were not inadvertently reset.
5. Monitor duplicate deliveries and idempotency after rebalancing.

### 16.6. When a RocketMQ Ordered Message Gets Stuck

If a hot **message group** is blocked by a poison message:

- Locate the message via **trace / message ID / order business key**.
- Determine whether the error is permanent or transient.
- Do not simply add PushConsumer threads; ordered groups are serially constrained.
- Fix the schema/side effect or apply monitored **DLQ/recovery per policy**.
- Skipping an event requires business-owner sign-off on impact and state correction.
- After repair, verify oldest ready/consumer lag time and ordered transition outcomes.

### 16.7. When MNS Invisible Count Is High

1. Check Receive vs. DeleteMessage counts; are deletes failing?
2. Compare processing p95/p99 against visibility timeout.
3. If timeout is too short, messages redeliver and amplify duplicate work.
4. If too long, worker crashes leave messages hidden for too long.
5. Configure `ChangeMessageVisibility` properly for long-running jobs; do not extend forever.
6. Verify use of the current receipt handle; never delete by message ID.
7. Watch oldest age and retention, confirming successful business completions.

### 16.8. When an EventBridge Target Fails

- 429/503: target rate limiting / circuit breaking, backoff, and target capacity adjustments.
- 401/403: IAM/credential fix—do not retry endlessly.
- Message/schema mismatch: transform/validation fix, route to DLQ/quarantine.
- Fault tolerance allowed + no DLQ: events may be discarded after retries; assess data loss.
- Fault tolerance prohibited: stream is blocked; repair the task/config.
- If the target is Kafka/RocketMQ, check **downstream consumer lag** separately; EventBridge send success only completes the first hop.

### 16.9. Rolling Back a Failed Scale-Out

If scaling from 6 to 24 consumer Pods worsens RDS latency:

1. **Halt autoscale oscillation**; pin desired replicas under change-owner control.
2. Reduce per-Pod bounded concurrency and ramp down Pods with graceful draining.
3. Do not kill Pods mid-payment transaction outside deadlines/policies.
4. Re-measure RDS p95, locks, max connections, and message success rate.
5. Once stable, prioritize SQL/batch/RDS resource optimizations before scaling again.
6. Never reset Kafka offsets just to "make the backlog look clean."
7. Record before/after metrics and affected business event counts in the postmortem.

### 16.10. Incident Communication

A status summary should state:

~~~text
UTC start:                 2026-11-29T04:00:00Z (example)
Affected group:            invoice-worker
Broker:                    ApsaraMQ for Kafka lab
Producer rate:             8,000 msg/s
Successful completion:     5,000 msg/s
Backlog now:               1,200,000 records
Oldest unprocessed age:    8 minutes
Downstream issue:          RDS p95 2.5s, Hikari pending high
Mitigation:                pause optional group, SQL fix, bounded ramp
Retained/event loss risk:  within window; monitor oldest age
DLQ risk:                  0 messages currently, not proof no loss
Current writer/ACK policy: ack after durable idempotent transaction
Next gate:                 rate > arrival, age decrease and ledger matches
~~~

Numbers are entirely illustrative. Never declare "resolved" simply because backlog dropped if missing invoices or unresolved DLQ poison messages remain.

## 17. Hands-On Lab: Measuring Backlog and Scaling Order Consumers

### 17.1. Scope and Safety Conditions

The lab can run on an authorized **ApsaraMQ for Kafka or ApsaraMQ for RocketMQ** instance paired with a **Spring Boot consumer** on ECS/ACK and a **lab** RDS MySQL instance. If no cloud environment or budget is available, prepare **diagrams, pseudocode, expected observation tables, and scenario answers** without provisioning billable resources.

**Prohibited:** injecting test traffic into production topics, resetting offsets on active production groups, deleting broker messages, shortening retention to lose real data, increasing partitions without approval, killing production RDS/brokers, or running real payment jobs.

Targets:

| Target | Assumed Value |
| --- | --- |
| Producer baseline | 100 msg/s |
| Producer burst | 600 msg/s for 3 minutes |
| Consumer baseline | 3 instances × 100 successful msg/s |
| Initial backlog | 0 |
| Desired max message age | Under 60 seconds in steady state |
| Idempotency | At most one invoice per `event_id` |
| Allowed DLQ | Only malformed messages requiring operator review |
| Broker retention | Longer than total test + recovery budget |
| RDS | Test on an isolated database; never touch real payments |
| Cleanup | Release only owned lab resources |

### 17.2. Lab Architecture

~~~mermaid
flowchart LR
    GEN["Synthetic OrderPaid producer"] --> TOPIC["Kafka topic / RocketMQ topic LAB"]
    TOPIC --> GROUP["Consumer group invoice-worker-lab"]
    GROUP --> A["Consumer Pod A"]
    GROUP --> B["Consumer Pod B"]
    GROUP --> C["Consumer Pod C"]
    A --> RDS["RDS MySQL shop_lab"]
    B --> RDS
    C --> RDS
    GROUP --> DLQ["DLQ / quarantine LAB"]
    TOPIC --> MON["CloudMonitor + App metrics"]
    RDS --> MON
~~~

**Do not run Kafka and RocketMQ simultaneously in a single test run and compare throughput as if they shared the same API.** Pick one broker first, record version/instance spec/topic partitions, and optionally run a second comparison lab under matching conditions.

### 17.3. Task A — Select Broker and Record Limits

| Attribute | Value to Fill In |
| --- | --- |
| Service | ApsaraMQ for Kafka or RocketMQ 5.x |
| Region/VPC/private endpoint | ... |
| Instance type/quotas | ... |
| Topic | `shop-order-paid-lab` |
| Kafka partitions / RocketMQ message groups | ... |
| Consumer group | `invoice-worker-lab` |
| Retry mode | Push/Simple or Kafka handler/DLT |
| Ordered/concurrent | ... |
| Retention | ... |
| DLQ | ... |
| Consumer SDK version | ... |
| RDS capacity | ... |
| Budget/owner | ... |

For a lab Kafka topic, e.g. **6 partitions** allows comparing **1, 2, 3, 6, and 8** members in the same group; with 8 members, two consumers remain idle. For a RocketMQ ordered topic, vary multiple **order_id/message groups** to measure load distribution effectiveness.

### 17.4. Task B — Create RDS Lab Tables and Seed Events

On **MySQL lab**:

~~~sql
CREATE DATABASE IF NOT EXISTS shop_messaging_lab
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE shop_messaging_lab;

CREATE TABLE consumer_inbox (
  consumer_name VARCHAR(80) NOT NULL,
  event_id VARCHAR(120) NOT NULL,
  processed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (consumer_name, event_id)
) ENGINE=InnoDB;

CREATE TABLE invoice_lab (
  invoice_id BIGINT NOT NULL AUTO_INCREMENT,
  order_id BIGINT NOT NULL,
  event_id VARCHAR(120) NOT NULL,
  amount DECIMAL(14,2) NOT NULL,
  PRIMARY KEY (invoice_id),
  UNIQUE KEY uk_event (event_id)
) ENGINE=InnoDB;
~~~

Example JSON events:

~~~jsonl
{"event_id":"evt-101","order_id":101,"event_type":"OrderPaid","amount":"250000.00","currency":"VND"}
{"event_id":"evt-102","order_id":102,"event_type":"OrderPaid","amount":"180000.00","currency":"VND"}
{"event_id":"evt-102","order_id":102,"event_type":"OrderPaid","amount":"180000.00","currency":"VND"}
{"event_id":"evt-bad-1","order_id":null,"event_type":"OrderPaid","amount":"abc","currency":"VND"}
~~~

**Line three duplicates `event_id`** to test idempotency. **Line four is malformed** to test quarantine/DLQ; it must neither create an invalid invoice nor stall the whole queue as a poison message. All data is synthetic.

### 17.5. Task C — Enable Metrics and Establish Baseline

1. Build the Spring Boot consumer with bounded concurrency and an idempotent RDS transaction.
2. Document the Kafka group/offset commit policy or RocketMQ consumer type/ACK mode.
3. Run at **100 msg/s for 5 minutes** (lab traffic capped).
4. Record send ACK rate, successful processing rate, p50/p95/p99, backlog count/age, and RDS CPU/locks.
5. Verify exactly one `invoice_lab` row per valid `event_id`.
6. Resend `evt-102` and confirm no second invoice is created.
7. Send `evt-bad-1` and confirm it is classified/quarantined per policy rather than silently discarded.

Submission table:

| Metric | Baseline |
| --- | --- |
| Produced/s | Fill in |
| Durable processed/s | Fill in |
| Consumer members | Fill in |
| Backlog (count) | Fill in |
| Oldest age (seconds) | Fill in |
| RDS writes/s | Fill in |
| Hikari pending | Fill in |
| Processing p95 (ms) | Fill in |
| Retry attempts/s | Fill in |
| DLQ messages | Fill in |
| Duplicate invoice count | Expected 0 |

### 17.6. Task D — Generate Controlled Backlog

In the lab, raise producer rate to **600 msg/s for 3 minutes** while consumers process **300 msg/s**.

\[
B_{\mathrm{new}}
\approx(600-300)\times180=54{,}000\ \mathrm{messages}.
\]

Observe:

- Does the broker accept rate actually hit 600/s or get throttled?
- Does the consumer success rate stay at 300/s or drop under RDS pressure?
- Do backlog count and oldest age grow along the expected trend?
- Is Kafka per-partition lag evenly distributed?
- How do RocketMQ local buffer and consumer lag time evolve?
- Do DLQ/retries rise, skewing results away from the calculation?

**Do not expect an exact 54,000** if producer send failures, retries, partition imbalance, broker buffering, or fluctuating consumer capacity occur.

### 17.7. Task E — Scale Consumer Pods While Downstream Is Healthy

With **6 Kafka partitions** and sufficient lab RDS capacity:

1. Run 1 consumer member; record successful msg/s.
2. Scale to 2 members; measure the same workload.
3. Scale to 3 and then 6 members; monitor rebalance count and per-partition lag.
4. Scale to 8 members; confirm idle members exist and throughput does not scale linearly by 8/6.
5. Record RDS CPU, Hikari pending, and p95 at each step.
6. Scale back down to an efficient member count with graceful draining.

For RocketMQ: instead scale **PushConsumer client replicas/concurrency**, comparing ready queue time, consumer lag time, and local buffer. Experiment with distinct ordered message groups; never assume increasing threads parallelizes a single hot group.

### 17.8. Task F — Simulate Slow Downstream

**Never intentionally degrade production RDS.** In the lab, add a safe simulated delay inside the handler:

~~~java
// PSEUDOCODE for latency injection in a test-only profile.
if (testProfileEnabled && event.shouldDelay()) {
    Thread.sleep(150);
}
processIdempotently(event);
~~~

Compare metrics before and after adding the delay:

- Consumer p95 increases; successful completions/s drops.
- Backlog count and oldest age rise.
- Does synchronous batching trip Kafka `max.poll.interval.ms`?
- Do RocketMQ local buffers/visibility trigger redeliveries?
- Do MNS Invisible messages exceed their visibility timeout?

Next, apply **bounded concurrency / semaphore** instead of scaling Pods unboundedly. Explain why adding Pods while RDS is saturated reduces reliability.

### 17.9. Task G — Poison Messages, Retries, and DLQ

1. Send **evt-bad-1** with an unparseable amount; log the permanent error type.
2. Configure a small lab retry budget and enable DLQ where supported by the platform.
3. Observe attempt count, backoff/visibility behavior, and the DLQ entry.
4. Verify valid events continue processing, or explain if an ordered group blocks.
5. Fix the payload/schema in the test environment and replay the message from DLQ via a rate-limited **replay tool**.
6. Confirm exactly one business side effect and zero duplicate invoices.
7. Record DLQ retention/permissions and replay audit logs.

Never alter production message brokers directly to "prove" DLQ works; a lab with synthetic malformed schemas suffices.

### 17.10. Task H — Consumer Crash and Duplicate Delivery

Lab only:

1. Consumer receives **evt-103** and the RDS transaction commits successfully.
2. Simulate disconnect / ACK timeout before the broker receives confirmation.
3. When the broker redelivers, the handler checks the inbox `event_id` and sees the invoice already exists.
4. ACK/commit after confirming the duplicate was handled safely.
5. Compare `invoice_lab` row count and total amount before and after.

**Do not promise exact redelivery timing**: Kafka depends on rebalance/offset commit behavior; RocketMQ retries depend on consumer policy; MNS depends on visibility timeout. Each service has distinct deadlines.

### 17.11. Task I — Calculate Drain Time

Suppose 54,000 messages remain at the end of the burst; producer returns to **100/s**, and scaled consumers reach **600 successful msg/s**:

\[
T_{\mathrm{drain}}
\approx\frac{54{,}000}{600-100}
=108\ \mathrm{s}.
\]

Compare the **108-second modeled estimate** against actual elapsed time, explaining deviations from rebalances, warm-up, retries, broker I/O, or RDS locks.

If scaled consumers only achieve **100/s**, backlog never drains even if CPU looks low. If the producer continues sending **700/s** while consumers cap out at 600/s, backlog keeps growing.

### 17.12. Task J — MNS Visibility or RocketMQ SimpleConsumer

Pick one exercise based on available services:

**MNS:**

- Create a lab queue with visibility timeout shorter than the simulated processing time.
- Call `ReceiveMessage`, wait past timeout, and observe redelivery and the new receipt handle.
- Call `ChangeMessageVisibility` properly while the job progresses; call `DeleteMessage` after success.
- Record Visible/Invisible counts, durations, and duplicate handling.

**RocketMQ SimpleConsumer:**

- Call receive with an invisible duration within product limits.
- Observe redelivery when ACK is withheld past the invisible duration.
- Tune batch size to bounded worker slots; ensure ACK happens after commit.
- Compare against PushConsumer local buffer and listener concurrency.

### 17.13. Task K — Design ACK Autoscaling

No KEDA installation is needed if permissions are lacking; write the policy:

~~~yaml
# Design draft, do not apply directly.
queue_metric: kafka_group_lag_and_oldest_age
min_consumer_pods: 2
max_consumer_pods: 6
scale_up_if:
  backlog_growth_positive_for: "5m"
  rds_healthy: true
  consumer_cpu_high_or_queueing_high: true
scale_down_if:
  backlog_near_zero_for: "30m"
  no_inflight_critical_work: true
protect:
  kafka_partitions: 6
  graceful_drain: true
  max_rds_connections: "within-approved-budget"
~~~

Explain:

- Why set **minReplicas=2** when cold-start SLOs apply.
- Why cap **maxReplicas=6** for a 6-partition topic.
- Why a downstream health guard is mandatory.
- When **CPU HPA** suffices versus when an **external/custom metrics adapter / KEDA** is needed.
- Why extra scaling is unnecessary if lag is already shrinking quickly well within retention.

### 17.14. Task L — Cost Observation and Cleanup

| Item | Quantity | Pricing Input | Estimated Cost |
| --- | --- | --- | --- |
| Broker instance/topic | Fill in | Region, edition, throughput/storage | Fill in |
| Consumer ACK Pods | Pod-hours/CPU/RAM | ACK worker/ECS cost | Fill in |
| RDS lab | Instance-hours/IOPS/storage | RDS pricing | Fill in |
| Data transfer | GB/Region | Network pricing | Fill in |
| CloudMonitor/ARMS/SLS | Metrics/log volume | Product bill | Fill in |
| Retry/DLQ/storage | Messages, days | Broker/queue pricing | Fill in |

After testing, stop/release only **topics, groups, Pods, RDS, and metrics resources clearly owned by the lab**. Never delete shared queues or event data. Check the billing console because stopping consumer Pods **does not automatically stop broker instance charges**.

### 17.15. Submission Criteria

| Deliverable | Criteria |
| --- | --- |
| Architecture diagram | Includes producer/broker/group/Pods/RDS/DLQ |
| Capacity formulas | Arrival, service, backlog, drain |
| Baseline/load results | Actual data or explicitly marked simulated |
| Kafka/RocketMQ/MNS semantics | Service-accurate commit/ACK/visibility behavior |
| Scaling benchmark | Before/after Pods and downstream metrics |
| Retry/DLQ | Malformed event, attempts, replay audit |
| Idempotency | Zero duplicate invoices across duplicates/ACK failures |
| Monitoring | Lag count/age, completions, errors, p95, DLQ |
| Autoscaling policy | Includes partition/quota/downstream/cost guards |
| Cleanup | Owned resources released without impacting production |

**If running without a cloud account**, label every modeled figure in the report as **expected/simulated**, never presenting them as live Alibaba Cloud load test results.

## 18. Case Study: Order Backlog Spike During a Sale

### 18.1. Context

An e-commerce site receives a surge of orders during a campaign:

~~~text
Normal period:
  Producer 2,000 OrderPaid messages/s
  Invoice consumer group 8 Kafka partitions
  4 ACK consumer Pods
  Durable invoice processing capacity 3,000/s

Sale spike for 20 minutes:
  Producer 5,000 messages/s
  Consumer processing capacity drops to 3,000/s
  RDS p95 rises due to batch invoices and index contention
~~~

After 20 minutes, modeled backlog:

\[
B=(5{,}000-3{,}000)\times1{,}200
=2{,}400{,}000\ \mathrm{messages}.
\]

**All figures in this case study are synthetic.** Verify that the broker actually accepted all messages without producer send failures, and that retention remains sufficient, before treating backlog math as proof of safety.

### 18.2. A Mistaken Response

Seeing Kafka lag rise, an operator immediately:

1. Scales **4 -> 32 Pods**.
2. Raises Hikari `maximumPoolSize` from 16 to 64 per Pod.
3. Changes `max.poll.records` from 500 to 5,000.
4. Increases retry counts for email/HTTP targets.

**Likely consequences:**

- With only **8 partitions**, at most roughly 8 active consumer members handle the topic in the group; many Pods stay idle.
- Hundreds of Hikari connections hit RDS, creating a connection storm.
- Oversized batches lengthen polls, driving rebalances and heap pressure.
- Retries escalate while RDS/HTTP remain slow.
- Consumer lag fails to drop while the Kafka retention clock keeps ticking.

Thus, **scaling Pod count is not a "drain backlog fast" switch**.

### 18.3. Proper Investigation

Dashboards show (synthetic):

| Metric | Pre-Sale | During Incident | Interpretation |
| --- | --- | --- | --- |
| Producer msg/s | 2,000 | 5,000 | Real traffic burst |
| Consumer durable msg/s | 3,000 | 3,000 | Capacity flat |
| Kafka group lag | 0 | 2.4 million | Growing 2,000/s |
| Active Kafka partitions | 8 | 8 | Partition cap |
| Consumers | 4 | 4 | Can cautiously test up to 8 |
| RDS CPU | 50% | 95% | Sink nearly saturated |
| RDS SQL p95 | 50ms | 900ms | Queries/indexes/locks need tuning |
| ACK worker CPU | 40% | 32% | Not primarily CPU-bound |
| Hikari pending | 0 | High | RDS bottleneck |
| Kafka rebalances/hour | 1 | 1 | Not the primary issue |
| DLQ | 0 | 0 | Does not prove every event succeeded |

**Conclusion:** The main bottleneck is the **RDS invoice write path**, not merely a shortage of consumers.

### 18.4. Controlled Remediation

1. **Keep replicas steady** during investigation; restrict Hikari/worker concurrent transactions.
2. Optimize SQL inserts/upserts and unique indexes on event IDs to cut lock contention.
3. Separate the **payment-critical invoice** group from notification analytics if not already isolated.
4. Once RDS has headroom, step consumer Pods **4 -> 6 -> 8**, watching consumer completion rate and DB p95.
5. Do not exceed the Kafka partition upper bound without an approved partition-expansion plan.
6. Apply rate limiting/backoff so retries do not explode during RDS congestion.
7. Monitor retention headroom; if expiry looms, prioritize preserving durable sources and trigger data-protection procedures.
8. Afterward, run **reconciliation**: accepted OrderPaid events vs. inbox records vs. persisted invoices.

### 18.5. Calculating Recovery Time After Optimization

Suppose after the sale:

~~~text
Producer returns to:     2,000/s
New safe consumer rate:  8,000/s (after DB optimization)
Net drain rate:          6,000/s
Backlog:                 2,400,000
Estimated drain:         400 seconds ≈ 6 min 40 sec
~~~

However, if RDS after optimization only delivers **4,000/s**, drain time becomes:

\[
T_{\mathrm{drain}}
=\frac{2{,}400{,}000}{4{,}000-2{,}000}
=1{,}200\ \mathrm{s}=20\ \mathrm{minutes}.
\]

**Crucial point:** Measure the **new safe consumer rate after optimization**; never assume the theoretical capacity of 8 Pods has been achieved. If message lag / oldest age keeps growing or retry amplification persists, recalculate.

### 18.6. When One Partition Stays Hot

Suppose an 8-partition topic has **partition 3 holding 65% of events** because the producer key always uses a single **`shop_id=42`**:

- Scaling to 8 consumer members still leaves partition 3 overloaded relative to other partitions.
- When per-order ordering is sufficient, producers should key by **`order_id`** instead of `shop_id` if business rules permit.
- Changing producer keys or partition counts on streams with historical data can impact ordering; build a versioned topic or migration plan.
- If strict global order prevents key distribution, accept serial throughput limits or redesign the aggregate.

**Never alter key/hashing mid-sale** just to reduce lag, as it can create out-of-order events within an order's lifecycle.

### 18.7. Postmortem

| Section | Data to Record |
| --- | --- |
| Incident UTC start/end | Exact timestamps |
| Topic/group/Region/instance | Resource IDs without secrets |
| Peak backlog count and age | Per-partition and group totals |
| Producer accepted vs. failed | Statistics and audit |
| Successful completions / retry attempts | Distinguish successes from attempts |
| Root cause | RDS p95/locks/throughput vs. partition skew |
| Changes made | Pods, Hikari, SQL, quotas, retry settings |
| Before/after SLO | `OrderPaid -> InvoicePersisted` p95/p99 |
| DLQ/poison events | Fixed and replayed? |
| Duplicate/missing invoices | Business reconciliation |
| Costs | ACK/EC2 equivalent, broker, RDS, logs |
| Follow-ups | Partition design, load testing, autoscaling limits |

## 19. Common Mistakes

| Mistake | Consequence | Right Approach |
| --- | --- | --- |
| Scaling Pods immediately upon seeing lag grow | Adds DB/quota load and inflates bills | Profile bottlenecks and downstream first |
| Assuming broker queues are infinite | Retention expiry / data loss | Monitor message age and retention headroom |
| Looking only at backlog count | Misses a 3-hour-old stuck message | Combine lag count + oldest age |
| Treating Kafka offset commit as business completion | May ACK before RDS commit | Commit only after durable idempotent transaction |
| Dumping polled records into an unbounded executor | OOM / visibility timeouts | Bounded worker queues and backpressure |
| Blocking Kafka listeners longer than `max.poll.interval` | Rebalance storms | Shrink batches, offload cleanly |
| Adding a new consumer group instead of members | Each group reads an independent copy | Add members up to partition assignments |
| Running 40 consumers on 4 Kafka partitions | 36 consumers stay idle | Size to partitions and CPU |
| Adding partitions without checking ordering | Same keys can shift partitions | Versioned migration / key testing |
| Using one message group for all orders | Global serial bottleneck | Partition by order/aggregate |
| Arbitrarily switching RocketMQ ordered to concurrent | Out-of-order business transitions | Preserve group delivery semantics |
| Assuming PushConsumer has no local cache | Prefetched messages wait in memory too long | Watch local buffer count/wait metrics |
| Applying RocketMQ Push retry schedules to SimpleConsumer | Wrong redelivery expectations | Use type-appropriate invisible duration/ACK |
| Calling MNS `DeleteMessage` with `MessageId` | Deletes fail / duplicates | Use the latest `ReceiptHandle` |
| MNS visibility timeout too short | Two workers process the same message | Size timeout + extensions + idempotency |
| MNS visibility timeout too long | Crashes leave messages hidden for hours | Cap timeouts instead of over-extending |
| Treating MNS Receive rate as success rate | Invisible grows while DB stays unwritten | Measure Delete / Business COMMIT |
| EventBridge Fault Tolerance Allowed without DLQ | Events can be discarded | Enable DLQ and monitor |
| Raising retries indefinitely | Retry storms, 429s, extra cost | Use retry budgets, backoff/jitter, and DLQ |
| Failing to classify poison messages | One key/message stalls the group | Schema validation and quarantine |
| Replaying the entire DLQ immediately | Duplicate payments/emails | Throttle, dry run, idempotency |
| ACKing in `finally` despite handler failure | Message loss | ACK only after success or durable DLQ routing |
| Committing highest async-finished Kafka offset | Skips earlier unfinished offsets | Commit contiguous completed offset |
| Neglecting external non-DB side effects | Emails/payments double-fire on retries | Provider idempotency / outbox |
| Relying on Redis locks as sole financial guarantee | Lock leases/failovers are unsafe alone | DB unique constraints / ledgers |
| CPU HPA scaling I/O-bound workers | CPU stays low despite growing backlog | External queue metrics + downstream health |
| Assuming KEDA custom scalers exist on every ACK cluster | Failed rollout / missing permissions | Verify installation, version, and adapters |
| Scaling in without graceful draining | Uncontrolled in-flight redeliveries | Pause intake, drain, close clients cleanly |
| Raising Hikari pools while scaling Pods up | Exceeds RDS `max_connections` | Global DB connection budgeting |
| Logging raw payloads and tokens to SLS | PII leaks and high log cost | Redact sensitive fields / log correlation IDs |
| Neglecting retention monitoring | Events expire before catch-up | Alert on oldest age and data-loss deadline |
| Alerting on Kafka lag with broken commit policies | False healthy / false backlog signals | Track app business-completion metrics |
| Not separating critical vs. non-critical consumers | Email outage blocks inventory | Separate groups/queues and prioritize |
| Stopping consumers assuming broker fees stop | Brokers continue running and billing | Clean up resources per ownership |

## 20. Self-Check Questions

**1. How do backlog and backpressure differ?**

Backlog is the **volume of unprocessed/unacknowledged work**, whereas backpressure is a **mechanism/condition where a slow downstream forces upstream to slow down or wait**. Backpressure can intentionally cap load to protect RDS; backlog may grow precisely while backpressure is doing its job.

**2. Why does a lag count of 0 not prove invoices were created?**

Because a Kafka consumer may commit offsets before the RDS transaction succeeds; you also need successful business completion / inbox ledger metrics and error/duplicate tracking.

**3. If producers send 5,000 msg/s and consumers process only 3,000 msg/s for 10 minutes, how much does the backlog grow?**

\((5{,}000-3{,}000)\times600=1{,}200{,}000\) messages, ignoring retries, expiry, and variance.

**4. With 900,000 backlog, producers continuing at 1,000/s, and consumers at 4,000/s, how long to drain?**

\(900{,}000/(4{,}000-1{,}000)=300\) seconds, assuming steady rates.

**5. If completion rate equals arrival rate, does the backlog shrink?**

No. In steady state, equal rates hold the backlog flat; consumer capacity must **exceed producer arrival rate** to drain a backlog.

**6. Which offsets determine Kafka consumer lag?**

**Latest / log end offset** minus **committed consumer offset** per partition. It does not validate business outcomes in the database.

**7. If a Kafka topic has 4 partitions, will adding 20 consumers in the same group multiply throughput by 5×?**

No. Under standard subscriptions, only four consumers receive active assignments while the rest stay idle; downstream may constrain throughput even further.

**8. Does adding another Kafka consumer group reduce the backlog of an existing group?**

No. A new group gets its own offsets/subscription and can duplicate side effects if performing the same business logic.

**9. Why does `max.poll.interval.ms` matter?**

If the consumer poll loop blocks too long, the group considers the member unhealthy and triggers a rebalance, causing pauses and duplicate deliveries. Reduce batch size/latency rather than blindly stretching the timeout.

**10. Does a Kafka rebalance itself drop messages?**

Not by default. However, records processed before an offset commit can be reassigned and re-executed, making idempotency and correct offset commits essential.

**11. If offsets 100 and 102 finished processing but 101 has not, may we commit offset 103?**

No, because committing 103 declares all offsets below 103 complete. Only commit the contiguous processed next offset to avoid skipping 101 on restart.

**12. Why does increasing Kafka partitions require reviewing ordering?**

Producer key hashing / partition mapping can change, so new events with the same key may land in different partitions than earlier ones; historical data and consumer replay can break ordering assumptions.

**13. How does RocketMQ PushConsumer differ from SimpleConsumer?**

With PushConsumer, the SDK manages fetching, listener concurrency, and retries; with SimpleConsumer, the application explicitly receives and ACKs messages while controlling batch sizes, invisible duration, and scheduling.

**14. What do low RocketMQ ready queue time and high consumer lag time indicate?**

Messages have already been fetched from the ready queue but are stuck in the local buffer/handler/ACK stage; inspect local cache wait time, processing p95, and RDS.

**15. Does a RocketMQ ordered message group parallelize all events in the same group when threads increase?**

No. Ordered delivery enforces sequence within a group; a hot group becomes a serial bottleneck or can be stalled by a poison message.

**16. Is PushConsumer's retry schedule identical to SimpleConsumer's invisible duration?**

No. Push retries follow group policies/SDK versions; SimpleConsumer redelivery depends on invisible duration and ACK behavior.

**17. Does RocketMQ 5.x DLQ always retain failed messages automatically?**

No. Per 5.x documentation, dead-letter messages **can be discarded unless retention policies/DLQ targets are enabled**. Check group configs and test.

**18. Which ID does MNS `DeleteMessage` require?**

It requires the **ReceiptHandle** from the current receive call, not the `MessageId`.

**19. What happens if MNS visibility timeout is 30 seconds while processing takes 90 seconds?**

The message becomes Visible again and can be received by another worker while the first is still running, causing duplicate work. Extend visibility/adjust timeout and keep handlers idempotent.

**20. Does `ChangeMessageVisibility` add onto the original deadline or measure from the call time?**

The new duration starts counting from the **moment `ChangeMessageVisibility` is called**, not simply added onto the initial deadline.

**21. Why does a high MNS Receive rate not necessarily mean high throughput?**

Receiving moves messages to Invisible without guaranteeing completion and deletion; measure durable business completions and delete success rate.

**22. What is the risk of EventBridge Fault Tolerance Allowed without a DLQ?**

Events failing after retries are exhausted may be discarded; enable a DLQ and monitoring, or choose a blocking policy if required by data guarantees.

**23. Should you raise retry counts for HTTP 401/403 caused by bad credentials?**

No. These indicate configuration/permission errors requiring fixes; endless retries delay the backlog and waste resources.

**24. How does a poison message differ from a transient error?**

A poison message fails deterministically due to fixed payload/schema/business rule issues; transient errors like 503 or timeouts can recover after backoff.

**25. Why is ACKing before RDS COMMIT dangerous?**

The broker may never redeliver even if the DB transaction fails, losing the business event. Always ACK/commit after durable processing.

**26. Why is an inbox table with a unique `event_id` useful?**

When a broker redelivers after an ACK timeout, the unique key blocks re-applying the invoice/event side effect, provided inbox and invoice operations share the same DB transaction.

**27. Does a unique inbox table guarantee an HTTP payment provider is called strictly once?**

Not automatically. External side effects need provider-side idempotency, an outbox, and separate reconciliation because a DB commit is not atomic with an HTTP call.

**28. What does bounded concurrency prevent?**

It stops consumers from accepting/buffering more messages than downstream capacity allows, protecting RAM, timeouts, and RDS connections while providing controlled backpressure.

**29. Why can 20 Pods × Hikari pool 16 become a problem?**

That represents up to 320 connections from worker Pods alone, plus other services; scaling Pods can exhaust RDS `max_connections` or IOPS even while broker lag remains large.

**30. Does CPU HPA resolve backlog when workers are waiting on RDS?**

Unlikely: CPU remains low even as backlog climbs due to I/O blocking. External queue lag/age metrics (or another metrics provider) and downstream health guards are needed.

**31. Is KEDA preinstalled in every ACK cluster by default?**

Never assume so. Verify installation, scalers, versions, credentials, and metric adapters; it is an optional component.

**32. Why shouldn't Kafka Pods scale in too aggressively?**

Rapid scale-in triggers rebalances and can increase duplicate work or in-flight retries if graceful draining is incomplete.

**33. A broker accepts 10,000 messages/s while RDS only handles 2,000 invoice writes/s. Where is the bottleneck?**

Assuming one invoice write per event, **RDS/downstream** caps durable completions; adding broker or consumer capacity will not fix it while RDS remains unchanged.

**34. Should you prioritize backlog count or oldest message age?**

Monitor **both**: backlog measures volume, while oldest age measures delay and retention risk. A small backlog holding very old messages can be riskier than a large backlog draining rapidly.

**35. When should you roll forward instead of adding consumer replicas?**

When the failure stems from a bug, schema mismatch, bad credential, or downstream issue—fixing the application, config, or SQL outperforms scaling broken replicas that merely generate more errors.

**36. Why does DLQ replay require throttling and auditing?**

Replaying can produce duplicate side effects and flood downstream systems; fix the root cause, preserve event IDs, dry-run in lab, rate-limit replays, and verify outcomes.

**37. If 60% of messages share one Kafka key, does adding partitions fix it immediately?**

No. Hot keys typically still hash to a single partition; you may need to revise the key strategy/business aggregate and execute an order-preserving migration plan.

**38. Can CloudMonitor Kafka lag trail or differ from the console?**

Yes. Metrics involve aggregation/refresh delays and edge cases like expired offsets; inspect per-partition current offsets across matching time windows during investigations.

**39. Why do you still need a producer outbox if you already have a consumer inbox?**

The inbox deduplicates deliveries on the consumer side, whereas an outbox prevents **losing events when DB COMMIT succeeds but MQ publish fails**; each solves a different side of reliability.

**40. What criteria close a backlog incident?**

Not merely shrinking lag: backlog and oldest age must be within SLO, retries/DLQ resolved, downstream stable, accepted events reconciled against business completions, and autoscaling/cost brought back under control.

## 21. Glossary

| Term | Meaning |
| --- | --- |
| **Producer** | Component emitting messages/events |
| **Broker** | System storing and delivering messages |
| **Consumer** | Component receiving and processing messages |
| **Consumer Group** | Group of consumers sharing progress/subscriptions per broker semantics |
| **Topic** | Message channel/stream in Kafka/RocketMQ |
| **Partition** | Segmented unit of a Kafka log, capping assignment parallelism |
| **Queue** | Unit of queued messages awaiting delivery in a broker or MNS |
| **Message Group** | Grouping key used for ordering in RocketMQ |
| **Offset** | Position of a record within a Kafka partition |
| **Committed Offset** | Position where a Kafka consumer group confirms progress |
| **Log End Offset (LEO)** | Next offset at the tail of a Kafka partition log |
| **Consumer Lag** | Gap between broker progress and consumer group progress |
| **Backlog / Accumulation** | Work remaining unprocessed or unacknowledged |
| **Backpressure** | Throttling upstream rates due to a slow downstream |
| **Throughput** | Records completed per second |
| **Arrival Rate (lambda)** | Rate of accepted incoming events |
| **Service Rate (mu)** | Successful completion rate per consumer |
| **Drain Time** | Estimated time to clear a backlog |
| **Message Age** | Elapsed time a message has waited unacknowledged |
| **In-flight** | Messages actively processing and not yet ACKed |
| **Prefetch/Local Buffer** | Messages fetched early by a client and held in memory |
| **ACK** | Confirmation of successful processing via broker API |
| **ReceiptHandle** | MNS handle required to call `DeleteMessage` after `Receive` |
| **Visibility Timeout** | Duration MNS keeps a received message Invisible |
| **Invisible Duration** | Duration a RocketMQ SimpleConsumer message is withheld from redelivery |
| **PushConsumer** | RocketMQ consumer where SDK manages fetch/listener/retries |
| **SimpleConsumer** | RocketMQ consumer where application manages receive/ACK |
| **DLQ** | Dead-letter queue/topic for failed processing |
| **Poison Message** | Message that fails every retry until its root cause is fixed |
| **Retry Backoff/Jitter** | Delayed retry scheduling with randomized spread |
| **Rebalance** | Kafka redistribution of partitions across group members |
| **Max Poll Interval** | Maximum allowed duration between Kafka consumer polls |
| **Idempotency** | Repeating an operation without producing duplicate side effects |
| **Transactional Outbox** | Writing business data and event records in the same DB transaction |
| **Consumer Inbox** | DB ledger tracking processed event IDs |
| **Ambiguous Commit** | DB COMMIT that may have succeeded despite a lost response |
| **Bounded Queue/Pool** | Queue or worker pool with fixed capacity limits |
| **Semaphore/Bulkhead** | Concurrency cap and resource isolation |
| **Rate Limiting** | Policy-enforced rate throttling |
| **Circuit Breaker** | Temporarily halting calls to a consistently failing downstream |
| **HPA** | Kubernetes Horizontal Pod Autoscaler |
| **KEDA** | Optional event-driven autoscaler for Kubernetes |
| **ACK** | Alibaba Cloud Container Service for Kubernetes |
| **ECS** | Elastic Compute Service |
| **RDS** | ApsaraDB RDS transactional database |
| **Tair** | Managed Redis OSS-compatible data/cache service |
| **SLS/ARMS** | Logging and Application Real-Time Monitoring |
| **CloudMonitor** | Alibaba Cloud metrics and alerting service |
| **EventBridge** | Event routing and integration service |
| **Simple Message Queue (MNS)** | Managed receive/process/delete queue service |
| **RocketMQ** | Managed message broker supporting multiple message types |
| **Kafka** | Partitioned append-log streaming broker |
| **SLO / p95 / p99** | Service-level objectives and latency percentiles |
| **Retention** | Duration a broker retains data before expiry/purge |
| **Message Trace** | Send/receive/ACK history tracked by message ID |
| **Graceful Drain** | Stopping new intake and finishing in-flight work during shutdown |
| **Head-of-Line Blocking** | One slow message/task blocking subsequent messages |
| **Data Reconciliation** | Reconciling accepted events against actual business effects |

## Official References

The following sources belong to the **Alibaba Cloud Documentation Center** and are referenced for **2026** practices. Always verify **RocketMQ 5.x vs. 4.x**, Kafka **serverless/V2/reserved**, and MNS/EventBridge **event bus vs. event stream**, as metrics, defaults, quotas, SDKs, and pricing vary by edition, Region, and version.

### A. ApsaraMQ for Kafka

1. [ApsaraMQ for Kafka – Message accumulation and consumer lag](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/support/message-stacking).
2. [ApsaraMQ for Kafka – Best practices for consumers](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/use-cases/best-practices-for-consumers).
3. [ApsaraMQ for Kafka – View consumer status and per-partition details](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/user-guide/view-consumption-details).
4. [ApsaraMQ for Kafka – View rebalance details](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/user-guide/view-rebalance-details).
5. [ApsaraMQ for Kafka – Why partitions show uneven consumption progress](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/support/why-are-messages-in-different-partitions-consumed-at-different-points-in-time-with-an-obvious-lag).
6. [ApsaraMQ for Kafka – CloudMonitor metrics and alerting](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/user-guide/monitoring-and-alerting).
7. [ApsaraMQ for Kafka – Monitoring and alerting FAQ](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/user-guide/monitoring-and-alerting-faq).
8. [ApsaraMQ for Kafka – Configure topic partition counts](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/use-cases/how-to-set-the-number-of-topic-partitions-for-a).
9. [ApsaraMQ for Kafka – Resolve partition skew](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/support/what-do-i-do-if-partition-skew-exists-in-a-cluster).

### B. ApsaraMQ for RocketMQ 5.x

10. [RocketMQ – Consumer types: PushConsumer and SimpleConsumer](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumer-types).
11. [RocketMQ – Consumer behavior and group semantics](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumers).
12. [RocketMQ – Consumer groups and delivery order](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumer-groups).
13. [RocketMQ – Consumer retry and redelivery rules](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumption-retries).
14. [RocketMQ – Dead-letter messages and retention](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/dead-letter-messages).
15. [RocketMQ – Dashboards, consumer lag time and local buffer metrics](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/dashboards).
16. [RocketMQ – Quotas, Push concurrency and SimpleConsumer invisible duration](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/product-overview/usage-limits).
17. [RocketMQ – Message lifecycle and retention attributes](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/messages).
18. [RocketMQ – Message tracing for diagnostics](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/message-traces).
19. [RocketMQ – Producer sending retries and throttling](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/sending-retry-and-throttling).
20. [RocketMQ 4.x – Handling accumulated messages (version-specific)](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-4-x-series/use-cases/how-do-i-handle-accumulated-messages).

### C. Simple Message Queue (MNS) and EventBridge

21. [Simple Message Queue – Visibility and message lifecycle](https://www.alibabacloud.com/help/en/mns/developer-reference/visible-messages).
22. [Simple Message Queue – Prevent loss and duplicate consumption](https://www.alibabacloud.com/help/en/mns/support/how-does-mns-prevent-message-loss-or-repeated-consumption-when-multiple-consumer-clients-attempt-to-retrieve-a-message-from-a-queue-at-the-same-time).
23. [Simple Message Queue – ChangeMessageVisibility API](https://www.alibabacloud.com/help/en/mns/developer-reference/changemessagevisibility).
24. [Simple Message Queue – Queue concepts and ReceiptHandle](https://www.alibabacloud.com/help/en/mns/product-overview/queue-related-terms).
25. [Simple Message Queue – Delayed messages](https://www.alibabacloud.com/help/en/mns/developer-reference/delayed-messages).
26. [Simple Message Queue – Message tracing](https://www.alibabacloud.com/help/en/mns/user-guide/message-track).
27. [EventBridge – Retry policies and dead-letter queues](https://www.alibabacloud.com/help/en/eventbridge/user-guide/retry-and-dead-letter).
28. [EventBridge – Default retry and DLQ policies for message integration](https://www.alibabacloud.com/help/en/eventbridge/retry-policies-and-dead-letter-queues).

**Remember:** **Backlog is a symptom of the gap between message arrival and successful completion, while backpressure is how you limit rates to protect downstream layers.** Never scale consumer replicas without checking **Kafka partition assignments or RocketMQ groups/ordering, RDS/HTTP throughput, and retry rates**. Monitor **backlog count, oldest message age, local buffers, successful business commits, DLQs, and retention deadlines**, process messages **idempotently**, and only then scale to real capacity. A fast system that **ACKs early, drops messages, or generates duplicate invoices** is still a broken system.
