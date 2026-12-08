# Consumer Offsets, Retries, and Dead-Letter Queues on Alibaba Cloud

## 1. Context and Learning Objectives

An online store runs a **Spring Boot** application on **ECS or ACK**. When a customer completes payment, the system emits an `OrderPaid` event. The inventory service must deduct stock, the notification service must send an email, and the data platform writes sales logs to OSS or MaxCompute. These steps can be decoupled using **ApsaraMQ for RocketMQ**, **ApsaraMQ for Kafka**, **ApsaraMQ for RabbitMQ**, or an appropriate EventBridge pipeline.

The risk does not end once a producer sends a message. Suppose inventory deducts stock, then the consumer crashes before acknowledging completion. The broker may deliver the **same message again**. If the application deducts stock a second time, business state is corrupted. Conversely, if the consumer acknowledges the message **before** writing to the database and the DB write fails, the business can **lose the event**. When a message fails schema validation or exhausts retries, endless retries cause clogging—requiring a **dead-letter queue/topic (DLQ/DLT)** path.

This **"Consumer Offsets, Retries, and Dead-Letter Queues"** lesson belongs to the **Messaging and Event Processing** chapter of the **CLOUD_PROVIDERS_ALIBABA** module. It connects building and operating secure, scalable, observable, and cost-controlled cloud applications. The primary focus is **ApsaraMQ for RocketMQ 5.x**, while comparing **Kafka, RabbitMQ, and Message Integration/EventBridge** so mechanisms are never conflated across products.

### 1.1. Specific Objectives

After completing this lesson, you will be able to:

1. Distinguish **topic, queue/partition, consumer group, message offset, committed offset, ACK, retention, lag, and inflight**.
2. Explain the proper order **receive → business processing → acknowledge**, as well as the two failure windows causing **duplicates** or **message loss**.
3. Describe RocketMQ 5.x **PushConsumer/SimpleConsumer** retry mechanics, retry limits, and **dead-letter message** retention.
4. Design **idempotent consumers** and separate transient from permanent errors; avoid using retries as a rate limiter.
5. Execute runbooks for investigating **consumer lag, poison messages, DLQ growth**, controlled backfills/replays, and offset resets.
6. Differentiate **RocketMQ offset/ACK**, **Kafka `commitSync`/`commitAsync` and per-partition offsets**, and **RabbitMQ `basic.ack`/`basic.nack` and DLX**.
7. Write Java samples matching ApsaraMQ 5.x gRPC and Kafka with guardrails for networking, timeouts, retries, and sensitive data.
8. Track metrics/traces, assess RPO/RTO and throughput/cost impacts, and protect RDS/OSS backends.
9. Practice in a sandbox with valid messages, transient errors, permanent errors, and DLQs, complete with verification evidence and cleanup.

### 1.2. Scope and Warnings

- **Offsets differ from ACKs** in API and persistence model; do not map Kafka commits directly onto RocketMQ 5.x `PushConsumer`.
- A **dead-letter queue** is not immutable infinite storage; retention, quotas, and access controls still apply.
- **Exactly-once business side effects** are never guaranteed merely because a broker provides retries or transactional messages.
- API names, defaults, editions, and billing vary by **instance series, protocol SDK, region, and version**. Specific figures in this lesson follow ApsaraMQ 5.x/2026 docs; always verify your actual instance before production.
- Never run offset resets, queue purges, bulk replays, real emails, or real charges in lab exercises.

## 2. Three Core Concepts: Position, Confirmation, and Error Path

| Concept | Practical meaning | Example |
|---|---|---|
| **Topic** | Logical category stream for events | `shop.orders.paid` |
| **Queue/partition** | Unit of storage, distribution, and ordering | Partition 2 holds `OrderPaid` events |
| **Consumer group** | Set of consumers collaborating on one subscription | `inventory-worker-group` |
| **Message offset** | Coordinate of a message inside a queue/partition | Queue 2, offset 104 |
| **Consumer/committed offset** | Saved progress checkpoint to resume after restart | Confirmed through message 103; Kafka commits next=104 |
| **ACK/success result** | Confirmation that processing succeeded per protocol | RocketMQ `SimpleConsumer.ack` |
| **NACK/failure result** | Signals error or withholds ACK so broker retries | RabbitMQ `basic.nack`, RocketMQ listener `FAILURE` |
| **Inflight** | Delivered to consumer, not yet acknowledged | Worker updating RDS |
| **Retry** | Re-delivery/re-fetch upon failure or timeout | Attempt 2 after wait interval |
| **DLQ/DLT** | Destination for failed messages exhausting policy | `shop.orders.paid.dlq` |
| **Consumer lag/backlog** | Difference between available messages and confirmed progress | 100,000 messages unfinished |
| **Retention** | Duration the broker keeps messages in storage | Per topic/instance policy |

**Key point:** acknowledged messages are usually **not immediately deleted from storage** in log-based brokers like RocketMQ or Kafka. The broker retains them according to **retention**, allowing other consumer groups to track independent progress. RabbitMQ queues and DLXs behave differently: after a successful `basic.ack`, the message is removed from that queue.

### 2.1. Business Lifecycle Diagram

~~~mermaid
flowchart LR
    PRODUCE["Order service\nOrderPaid event"] --> BROKER["ApsaraMQ topic\nstored messages"]
    BROKER --> RECEIVE["Inventory consumer\nreceive"]
    RECEIVE --> PROCESS{"Validate + idempotent\nDB transaction"}
    PROCESS -->|Success| ACK["ACK / Commit\nadvance progress"]
    PROCESS -->|Transient failure| RETRY["Retry after backoff\nor visibility timeout"]
    RETRY --> RECEIVE
    PROCESS -->|Permanent or exhausted| DLQ["DLQ / dead-letter topic\nretain for investigation"]
    DLQ --> REVIEW["Quarantine / repair /\ncontrolled replay"]
~~~

**Not every error moves straight to a DLQ automatically.** Verify the **retry policy**, attempt limits, and **DLQ retention toggle**. Notably, RocketMQ 5.x can **discard messages after retries exhaust if dead-letter message retention is turned off**.

### 2.2. The Broker Cannot See Your Application DB Transaction

Consider a consumer handling `OrderPaid`:

1. Read `OrderPaid` with `event_id = E-1001`.
2. Check whether `event_id` was already processed.
3. Deduct inventory stock in RDS.
4. Insert processed history into an idempotency table.
5. `COMMIT` the RDS transaction.
6. ACK the broker.

The broker only observes **step 6**; it has no visibility into whether steps 3–5 committed properly. If the ACK drops over the network, the broker redelivers the event, and the idempotency table suppresses duplicate effects.

## 3. How Consumer Groups and Offsets Work

### 3.1. Offsets Belong to a Queue or Partition, Not the Whole Topic

A topic with 3 queues/partitions maintains an independent offset sequence per queue. A message's coordinate is **topic + queue/partition + offset**, never a single topic-wide global number.

~~~text
Topic: shop.orders.paid
Queue 0:  offset 0 --- 1 --- 2 --- 3 --- 4
Queue 1:  offset 0 --- 1 --- 2 --- 3
Queue 2:  offset 0 --- 1 --- 2 --- 3 --- 4 --- 5

Group inventory-worker:  independent progress per queue
Group email-worker:      independent progress per queue
Group analytics-worker:  independent progress per queue
~~~

Each group consumes **the same messages independently**. Adding workers within a group distributes queues/partitions across members. If partitions are fewer than consumer instances, excess workers sit idle without increasing throughput.

### 3.2. Three Distinct Offset Landmarks

| Landmark | Meaning | Misunderstanding risk |
|---|---|---|
| **MinOffset** | Earliest retained history still in storage | Replaying older than MinOffset is impossible from that topic |
| **MaxOffset / Log end** | Tail of stored data per broker semantics | Not all records up to MaxOffset are processed yet |
| **Consumer offset / committed position** | Group's recorded progress position | Can trail or lead real side effects depending on code |

**Lag** commonly reflects progress vs. log end, while **RocketMQ 5.x further splits `ready` and `inflight` messages**. Never apply one naive subtraction formula across every dashboard and SDK. Nor does **lag 0** prove business side effects succeeded if consumers ACKed improperly.

### 3.3. Kafka Committed Offsets Point to the Next Position

In Kafka, when a consumer finishes offset **41** in partition `P`, the proper committed offset is **42** (the next message to read), not 41. After restarting, the consumer resumes at the committed offset. Committing 43 before finishing 42 lets a crash **skip message 42**.

In RocketMQ 5.x **`PushConsumer`**, the SDK manages progress once the listener returns `ConsumeResult.SUCCESS`; in **`SimpleConsumer`**, the app explicitly calls `ack` after completing work. Never build your own offset table in RDS to replace broker tracking unless special requirements demand it and protocol mechanics are fully understood.

### 3.4. Retention and Offsets Are Independent Axes

A group may finish consuming messages while the broker retains them until retention expires. Conversely, if a consumer stops long enough for older data to age out of retention, **resetting offsets cannot recover expired events**. You need another source of truth: an outbox, database log, object archive, or separate event store.

## 4. When Does a Consumer Receive the Same Message Again?

### 4.1. Four Classic Failure Windows

| Failure timing | DB state | ACK/offset state | Consequence |
|---|---|---|---|
| Before processing starts | No side effect | Not ACKed | Retry; normally safe |
| Inside transaction before `COMMIT` | DB rolls back / no side effect | Not ACKed | Retry; confirm real TX rolled back |
| **After DB `COMMIT`, before ACK** | Side effect applied | Not ACKed | **Duplicate processing attempt**; needs idempotency |
| **After ACK, before DB `COMMIT`** | Side effect uncertain/missing | Broker thinks done | **Business-level message loss** |
| Uncertain ACK timeout | DB may have `COMMIT`ted | ACK status unknown | Check idempotency key on redelivery |

### 4.2. At-Most-Once, At-Least-Once, and Exactly-Once

| Model | Behavior | Example |
|---|---|---|
| **At-most-once** | May drop messages; generally avoids duplicates | ACK/commit before processing |
| **At-least-once** | Avoids drops within fault scope; may redeliver duplicates | Commit DB then ACK, with retries |
| **Effectively-once business result** | At-least-once + idempotency/transactions protecting side effects | Unique `event_id` and conditional updates |
| **Broker-scoped exactly-once processing** | Specialized transactional features depending on product | Kafka transactions or RocketMQ transactional messages with bounds |
| **End-to-end exactly-once across DB + email + OSS** | Never provided automatically by a broker alone | Transactional outbox, dedupe, reconciliation, sagas |

For orders and payments, aim for **at-least-once delivery with effectively-once business effects**, enforced via business keys, transactional constraints, idempotency ledgers, and reconciliation.

## 5. RocketMQ 5.x: Consumer Progress and ACK Semantics

### 5.1. What the Broker Stores

Per **ApsaraMQ for RocketMQ 5.x — Consumer progress management**, consumer groups store consumption offsets **on the broker**, decoupled from specific client processes. Upon restart, workers resume from the group's stored progress. For a brand-new 5.x group, initial consumption typically starts from the **maximum offset at startup**. Thus, **creating a group and publishing before activating consumers** risks missing earlier events.

To process historical events, **register the group and confirm active subscription before publishing**, or use time-based offset reset within the retention range where conditions allow.

### 5.2. `CLUSTERING` vs. `ORDERED` Delivery

- **Concurrent delivery:** the broker distributes messages across the group for high throughput; retries can break strict business order.
- **Ordered delivery:** orders messages within **MessageGroup/queue semantics**; failures/retries block subsequent messages in the same ordering scope.
- **Broadcasting mode:** varies by SDK/protocol (gRPC 5.x does not support broadcasting per the SDK matrix). Never extrapolate legacy Remoting broadcast behavior to 5.x gRPC retries.

**Group-level delivery order** in 5.x is fixed at group creation time and **cannot be changed later** per the Consumer Groups documentation. Before choosing an ordered group, verify that producers consistently set `MessageGroup` for each business aggregate.

### 5.3. Comparing `PushConsumer` and `SimpleConsumer`

| Feature | `PushConsumer` (gRPC 5.x) | `SimpleConsumer` (gRPC 5.x) |
|---|---|---|
| Message retrieval | SDK fetches and dispatches to listener | Application calls `receive` explicitly |
| Confirmation | Listener returns `ConsumeResult.SUCCESS`/`FAILURE` | App calls `ack(messageView)` |
| Processing duration | Best for short, predictable tasks | Best for long or variable-duration tasks |
| Retry interval | Group retry policy (step/fixed by ordered mode) | **`InvisibleDuration`** passed to `receive` |
| Timeout handling | SDK treats unfinished work as failure | Message becomes visible again on expiry |
| Extending time | Must finish within listener bounds | Call **`ChangeInvisibleDuration`** before expiry |
| Parallelism | Managed by SDK threads | Managed explicitly by app threads/batches |
| Use cases | Small DB updates, fast state transitions | File imports, slow downstream calls, batch logic |

**`PushConsumer` warning:** never offload work to a background thread and return `SUCCESS` **before RDS writes or downstream calls finish**. The SDK treats the message as done, so subsequent failures **will not trigger retries**.

**`SimpleConsumer` warning:** if processing takes 90 seconds while `InvisibleDuration` is 30 seconds, the broker may redeliver to another worker while the first is still running. Pick sensible timeouts or extend via `ChangeInvisibleDuration` **before expiry**, while always maintaining idempotency.

## 6. RocketMQ 5.x Consumption Retries: States and Configuration

### 6.1. Retries Are Recovery Paths for Rare Failures, Not Primary Control Flow

Alibaba Cloud RocketMQ documentation recommends retries for:

- Transient timeouts on RDS, Redis, or downstream connections expected to recover.
- Brief slowdowns in an external dependency.
- Rare isolated failures rather than systemic errors affecting every message.

Avoid misusing retries for:

- Expected business states such as "out of stock; waiting on customer confirmation."
- Scheduling multi-day workflows; use **scheduled/delayed messages** or explicit workflow states.
- Active rate limiting; use **concurrency limits and backpressure**, never intentional exceptions to force retries.
- Malformed JSON schemas, missing required fields, or bad signatures; route to **controlled quarantine/DLQ**.

### 6.2. `PushConsumer` State Machine

~~~mermaid
stateDiagram-v2
    [*] --> Ready
    Ready --> Inflight: receive/deliver
    Inflight --> Commit: success
    Inflight --> WaitingRetry: failure or timeout
    WaitingRetry --> Ready: backoff elapsed
    Inflight --> DeadLetter: attempts exhausted and retention ON
    Inflight --> Discard: attempts exhausted and retention OFF
    Commit --> [*]
    DeadLetter --> [*]
    Discard --> [*]
~~~

- **Ready:** undelivered message awaiting a consumer.
- **Inflight:** delivered; consumer is processing and broker awaits result.
- **WaitingRetry:** failed or timed out; awaiting the retry backoff interval.
- **Commit:** listener returned success, ending normal consumption.
- **DeadLetter:** retries exhausted and stored in the dead-letter topic **if retention is ON**.
- **Discard:** dropped instead of stored in DLQ when retention is OFF.

**"Retry up to limit then move to DLQ" counts across the group**, not on a single fixed Java thread. With **ordered delivery**, waiting/retrying delays later messages in the same ordering scope.

### 6.3. Retry Counts and Intervals

For **RocketMQ 5.x gRPC `PushConsumer`** in documentation updated June 2026:

| Attribute | Description |
|---|---|
| Default Maximum Retry Count | **16**, configured per group |
| Documented max for `PushConsumer` | **1,000**, depending on policy/instance |
| Concurrent / unordered | Retries follow a **step interval** |
| Ordered | Retries follow a **fixed interval** |
| gRPC SDK | Inherits retry policy from **consumer group metadata** |
| Remoting SDK | Some retry limits/settings remain **client-side**, unaffected by console gRPC group policies |

Example step-backoff schedule for unordered gRPC `PushConsumer`:

| Retry | Wait interval | Retry | Wait interval |
|---|---|---|---|
| 1 | 10 seconds | 9 | 7 minutes |
| 2 | 30 seconds | 10 | 8 minutes |
| 3 | 1 minute | 11 | 9 minutes |
| 4 | 2 minutes | 12 | 10 minutes |
| 5 | 3 minutes | 13 | 20 minutes |
| 6 | 4 minutes | 14 | 30 minutes |
| 7 | 5 minutes | 15 | 1 hour |
| 8 | 6 minutes | 16 | 2 hours |

Beyond attempt 16, documentation notes a 2-hour delay per subsequent retry in the example schedule. **These figures are not universal settings for `SimpleConsumer`, RocketMQ 4.x/ONS, or Kafka.** Check the group's retry policy and SDK type before estimating time-to-DLQ.

### 6.4. `SimpleConsumer` Uses Invisibility Duration

When calling **`receive(maxMessages, invisibleDuration)`**, the broker hides those messages from other `receive` calls during `InvisibleDuration`. The consumer:

- **ACKs before expiry:** processing completes.
- **Fails to ACK / crashes:** once invisibility expires, the message becomes eligible for redelivery.
- **Needs longer processing:** calls **`ChangeInvisibleDuration`** before expiry (and before ACKing).
- **Receives empty batches:** possible even on non-empty topics; poll with backoff rather than assuming data loss.

Invisibility is a **processing protection timeout**, not message age or broker retention. Avoid huge durations (dead workers stall recovery) or tiny durations (causes concurrent duplicate processing).

### 6.5. Retry Delay Differs from End-to-End Latency

A message accumulates **queue wait + processing time + retry delays** on every attempt. During a 20-minute DB outage, slow progress toward DLQ is expected; **business latency** exceeds raw retry intervals due to queuing and execution overhead.

Measure SLOs **from event publication to confirmed business side effect**, not merely listener invocation time.

## 7. Dead-Letter Queues/Topics in RocketMQ 5.x

### 7.1. The Most Dangerous Default: Retention Off by Default

Per **ApsaraMQ for RocketMQ 5.x — Dead-letter messages (2026-06)**:

- Messages exceeding retry limits become **dead-letter messages**.
- By default, **dead-letter messages are NOT retained**; if retention is disabled, messages are **discarded**.
- When **Retain Dead-letter Messages** is enabled, messages move to a **configured dead-letter topic**.
- A message in the dead-letter topic is a **new message with a new message ID**.
- **Body and user-defined properties** carry over, so never deduplicate using the new broker message ID instead of the original `eventId`.
- **DLQ retention starts when arriving at the dead-letter topic**, not from the original publish time.
- **The dead-letter topic must not equal the original topic**, nor can transactional/scheduled topics serve as dead-letter targets under product limits.
- Multiple source topics can share one dead-letter topic, provided `originalTopic` is preserved in properties for recovery.

**Implication:** never say "retries are enabled so nothing can be lost." If error forensics are required, **turn on DLQ retention before incidents happen**, verify the target topic, and add alerts.

### 7.2. Safe Operational DLQ Architecture

~~~mermaid
flowchart LR
    MAIN["Topic shop.orders.paid"] --> GROUP["Consumer group inventory"]
    GROUP -->|Success| DONE["RDS side effect + ACK"]
    GROUP -->|Retry exhausted and retain ON| DEAD["Dead-letter topic\nshop.orders.paid.dlq"]
    DEAD --> INSPECT["DLQ inspector\nmetadata/trace/security"]
    INSPECT --> CLASS{"Repair decision"}
    CLASS -->|Permanent invalid| ARCH["Quarantine & ticket\nno blind replay"]
    CLASS -->|Transient now fixed| REPLAY["Controlled replay\nnew attempt/event id"]
    REPLAY --> MAIN
~~~

The **DLQ processor** requires a separate group, separate permissions, rate limits, and **must never share production consumer logic that endlessly bounces bad messages back to the main topic**. Until schemas or bugs are fixed, blind replay creates infinite DLQ loops and inflates bills.

### 7.3. Essential Metadata to Preserve

Example producer event envelope:

~~~json
{
  "eventId": "evt-4f3a1b",
  "eventType": "OrderPaid",
  "schemaVersion": 2,
  "aggregateId": "order-10027",
  "occurredAt": "2026-11-29T03:15:00Z",
  "tenantId": "tenant-lab",
  "traceId": "trace-123-demo",
  "payload": {
    "orderId": "order-10027",
    "currency": "VND",
    "amount": 150000
  }
}
~~~

Fields like **`eventId`, `originalTopic`, `schemaVersion`, business key, and `traceId`** are invaluable during triage. Keep passwords, AccessKeys, payment PANs, full PII, and signed OSS URLs out of message bodies and properties, since DLQs and logs retain them longer.

### 7.4. Does a DLQ Guarantee Messages Are Never Lost?

No. Plan for these failure cases:

- Retain DLQ OFF → message discarded.
- Topic retention expires → messages purged per policy.
- Broker/client misconfiguration → message never routed to the expected DLQ.
- Consumer/app crashes before producer publishes → no event exists to recover.
- DLQ consumed and ACKed before archiving audit evidence → recovery opportunity lost.
- Region failure without DR replication → tied to service/region recovery.
- Replay without idempotency → creates duplicate side effects.

For financial events, rely on **transactional outbox/inbox, idempotency, and reconciliation**; DLQ is an operational safety net, not a system of record for accounting ledgers.

## 8. RocketMQ 5.x: Configuring Consumer Groups and Retry/DLQ in the Console

**Preflight:** RocketMQ **5.x** instance, valid topic, matching region/account/VPC, compatible gRPC SDK, least-privilege RAM role, and project owner sign-off. For a **new consumer group**, choose **Concurrent** vs. **Ordered** upfront because delivery order cannot be modified afterward.

1. Open **ApsaraMQ for RocketMQ Console → Instances → 5.x instance**.
2. Go to **Groups → Create Group** and enter a service-descriptive Group ID such as **`inventory-consumer-lab`**.
3. Pick the **Consumption Pattern / Delivery Order**: **Concurrent** usually suffices for idempotent handlers; use **Ordered** when per-aggregate serialization is mandatory.
4. Open **Advanced Settings / Retry and Dead-Letter Rules**.
5. Configure **Retry Policy** (step/exponential for concurrent) and **Maximum Retries** aligned with SLOs, calculating total time to DLQ.
6. Enable **Retain Dead-letter Messages** when failure retention is required, specifying a **dead-letter target topic** distinct from the source topic.
7. Confirm the dead-letter topic uses a supported type (normal or ordered), IAM/ACL permissions, retention, and a dedicated inspector group.
8. Document `groupId`, `topic`, `ordered` flag, retry count, retry interval, DLQ topic, and retention in runbooks/IaC.
9. Inject a controlled failing lab event to verify delivery into the DLQ (using a low retry cap within your authorized lab group, never on shared production groups).
10. Set alerts for **DLQ inflow** and **backlog**, and link ticket/trace/replay approval paths.

**Important:** depending on instance or SDK type, retry/advanced settings may appear in different panels. For **Remoting clients connecting to 5.x brokers**, client-side retry settings may govern behavior rather than gRPC console group configs. Always log client protocol and SDK version in change records.

## 9. Kafka: Offset Commits Differ from RocketMQ ACKs

### 9.1. Kafka Commits per Partition and Group

ApsaraMQ for Kafka uses the Kafka protocol. Java clients offer two modes:

- **Auto-commit** is often enabled by default (`enable.auto.commit=true`), with `auto.commit.interval.ms` commonly **1,000 ms** in ApsaraMQ docs.
- **Manual commit**: set `enable.auto.commit=false`, and invoke **`commitSync()`** or **`commitAsync()`** only after side effects commit.
- **`auto.offset.reset=earliest|latest|none`** only triggers when no valid committed offset exists; it is **not a tool to rewind an active group arbitrarily**.

A new `group.id` defaulting to `latest` skips prior history, whereas a group with existing committed offsets keeps resuming from its checkpoint even if `auto.offset.reset` changes. Never rename `group.id` casually to "clear lag"—you risk spinning up a fresh group that reprocesses all retained events concurrently.

### 9.2. Commit Timing Determines Data Loss vs. Duplicates

~~~mermaid
sequenceDiagram
    participant K as Kafka broker
    participant C as Consumer
    participant DB as RDS
    K->>C: poll offset=41
    C->>DB: Begin transaction
    DB-->>C: COMMIT successful
    C->>K: commit offset=42
    Note over C,K: Crash after DB COMMIT before offset commit?
    K->>C: Rebalance/restart -> offset=41 again
    C->>DB: Idempotency prevents double write
~~~

Never commit offset **42** while message 41 is still running asynchronously. Across concurrent partitions and workers, commit only **the contiguous completed offset per partition**; never commit a higher offset while an earlier offset in the same partition remains unfinished.

### 9.3. Kafka Lacks a Built-In Automatic Broker DLQ by Default

According to **ApsaraMQ for Kafka — Best practices for consumers (2026-10)**, Kafka **does not provide native dead-letter queue semantics** like RocketMQ retries/DLQs. Teams explicitly create a **dead-letter topic** and produce failed records into it (or rely on frameworks/Kafka Connect with custom error routing).

Minimal flow:

1. Process the record; on transient errors, retry with bounded backoff.
2. On permanent failure or exhausted retries, publish to the **dead-letter topic** with headers for original topic, partition, offset, `event_id`, and error class.
3. Wait for **broker ACK** on the DLQ publish.
4. **Only then commit the source offset** if policy permits skipping the original record.
5. If DLQ publishing fails, **do not commit the source offset**; pause/stop and alert.

**A failure window still exists:** crashing after DLQ publish ACK but before source offset commit causes the record to be sent to the DLQ **again**. Deduplicate by **original topic + partition + offset** or `event_id`, and limit PII stored in DLQ records. Stronger atomicity requires compatible Kafka transactions scoped strictly to Kafka topics/offsets; **RDS databases never join a Kafka transaction automatically**.

### 9.4. Retry Topics vs. Blocking Retries

| Approach | Advantage | Drawback |
|---|---|---|
| In-consumer same-partition retry | Preserves order; simple | Poison record blocks partition and spikes lag |
| Dedicated retry topic | Avoids blocking main partition long-term | Breaks relative order; needs delay scheduling/policy |
| DLQ after exhaustion | Isolates bad messages for triage | Requires retention, ownership, and replay pipeline |
| Fail-fast permanent validation | Avoids wasted retries | Must confirm quarantine/ACK contract |
| Scale consumer instances | Helps throughput-driven lag | Does not fix schema errors or RDS outages |

**Never treat a retry topic as an infinite holding queue:** if each error emits a fresh record and commits the original offset immediately, track **attempt counts, event lineage, max age, and alerts** so perpetually failing events never vanish unnoticed.

## 10. RabbitMQ: ACK, NACK, DLX, and No Kafka-Style Consumer Offsets

### 10.1. RabbitMQ Tracks Progress via Delivery Acknowledgments

In **ApsaraMQ for RabbitMQ**, messages flow **exchange → queue → consumer**. Clients receive a channel-scoped **delivery tag** and respond with:

- **`basic.ack`:** confirms completion; broker deletes the message from the queue.
- **`basic.nack` / `basic.reject` with `requeue=true`:** returns the message to the queue, potentially causing **very rapid redelivery**.
- **`basic.nack` / `basic.reject` with `requeue=false`:** rejects the message, routing it to a configured **Dead-Letter Exchange (DLX)** if present.
- **Channel close / consumer crash with unacked messages:** broker redelivers according to queue semantics.

There is no **committed per-partition consumer offset** to reset back to 15:00 like Kafka. Never search RabbitMQ for Kafka's offset-reset button.

### 10.2. Dead-Letter Exchanges and Dead-Letter Queues

~~~mermaid
flowchart LR
    EX["orders.exchange"] --> Q["orders.work.queue"]
    Q --> CON["Consumer"]
    CON -->|basic.ack| DONE["Processed"]
    CON -->|basic.nack requeue=true| Q
    CON -->|basic.nack requeue=false| DLX["orders.dead.exchange"]
    Q -->|TTL expired / retry limit| DLX
    DLX --> DLQ["orders.dead.queue"]
    DLQ --> OPS["Review & replay workflow"]
~~~

A queue **must configure a DLX and binding** to keep dead letters. Without a DLX, rejected or retry-exhausted messages are **dropped** rather than appearing in a magical default queue.

Per ApsaraMQ for RabbitMQ documentation updated 2026:

- `x-dead-letter-exchange` and `x-dead-letter-routing-key` configure dead-letter routing.
- The DLX and target queue must share the **same vhost**; cross-vhost dead-lettering is unsupported.
- Queue DLX arguments often **cannot be mutated in place after creation**; plan controlled queue recreation/migration.
- Dead-lettered messages include headers such as `x-death`, `x-first-death-reason`, and `x-first-death-queue` to aid triage.
- Default retry delivery limits may be **16** under instance policies, varying across Serverless/Subscription/Enterprise/Platinum; never assume 64 attempts across every plan.
- Message TTL and queue retention carry product limits (FAQs cite roughly **3 days max** in applicable scenarios); verify your exact instance.

### 10.3. TTL and Retry Delays

A common RabbitMQ pattern:

1. Consumer processing fails.
2. Publish to a **retry queue** with a TTL or supported delay routing.
3. Upon TTL expiration, the DLX routes the message back to the work queue.
4. After `N` attempts, route to the dead-letter queue.

Protect against **infinite loops**, increment an **attempt header**, verify DLX bindings, and cap burst rates. ApsaraMQ for RabbitMQ also provides **server-side consumption retry policies** by instance type; avoid stacking **two overlapping retry mechanisms** without accounting for combined attempt counts.

### 10.4. Prefetch and Unacked Messages

**`basic.qos(prefetch)`** caps unacknowledged messages sent to a consumer, bounding memory and stalled work. With an RDS-bound slow worker:

- Too high a prefetch pins many messages **unacked**, starving faster workers.
- Too low a prefetch caps throughput.
- Repeated `nack(requeue=true)` triggers a **hot-loop**, not exponential backoff.
- Consumers need **timeouts, retry policies, and error-specific DLQs**.

Alibaba Cloud RabbitMQ documentation suggests starting at `prefetch=1` when diagnosing timeouts/blocking and tuning by measurement — a **diagnostic baseline**, not the universal optimum for every workload.

## 11. Simple Message Queue (MNS) and EventBridge: Keep Retry Layers Distinct

Alibaba Cloud also offers **Simple Message Queue (formerly MNS)** and **EventBridge**. A single pipeline might use EventBridge to forward events into RocketMQ, MNS, or HTTP endpoints. Know **which layer performs retries**:

| Component | Progress / ACK | Retry / DLQ |
|---|---|---|
| ApsaraMQ for RocketMQ 5.x | Group offset + Push result / Simple ACK | Consumer group retries + DLQ retain toggle |
| ApsaraMQ for Kafka | Committed offset per group/partition | App/framework retry topics and dead-letter topics |
| ApsaraMQ for RabbitMQ | AMQP delivery ACK/NACK on queue | Queue retry policy + DLX/DLQ |
| Simple Message Queue | Receipt/visibility timeout semantics per API | Visibility timeout + per-queue DLQ policy |
| EventBridge EventBus/Rules | Event delivery result per target | Per-rule/delivery retry policy and dead-letter target |
| **Message Integration tasks** | Task-level processing/delivery | **Dedicated backoff/exponential policies**; DLQ can be disabled by default |

**ApsaraMQ Message Integration — Retry and dead-letter** (2026) documents **3 default retries with backoff** or **176 attempts/day** modes and DLQ **disabled by default** for **Message Integration tasks**. **These are NOT RocketMQ gRPC `PushConsumer` defaults** (typically 16 retries). When tracking missing cross-service events, isolate whether failure occurred in an **EventBridge route, a Message Integration task, broker publishing, or the business consumer**.

## 12. Classifying Errors to Choose ACK, Retry, or DLQ

### 12.1. Decision Matrix for `OrderPaid`

| Error category | Example | Recommended action |
|---|---|---|
| Success | RDS commit completed | ACK / `SUCCESS` / commit offset |
| Duplicate processed event | `event_id` already exists in inbox | ACK without re-applying side effect |
| Transient network | RDS connection timeout | Bounded retry with backoff; withhold ACK |
| Throttling / overload | Exhausted RDS connection pool, rate limit | Backpressure, circuit breaker, bounded retries |
| Unavailable dependency | Inventory API returns 503 | Retry or delayed queue per SLO |
| Permanent invalid schema | Missing `orderId`, malformed JSON | Quarantine/DLQ; stop infinite retries |
| Unsupported schema version | Consumer handles v1, event is v3 | DLQ + schema upgrade/fix |
| Terminal business outcome | Order already cancelled; do not deduct stock | Record terminal/compensation state; ACK if contract defines |
| Ambiguous DB commit | Commit timed out, status uncertain | Query idempotency key/TX state; retry safely |
| Security failure | Invalid signature, tenant mismatch | Reject/quarantine + security alert; never log raw secrets |
| Non-deterministic bug | Payload-specific NPE | DLQ after bounded attempts, fix code, replay |

**Never use a DLQ to ignore legitimate business outcomes:** "out of stock" may be a valid business state to record rather than a technical error to retry endlessly. Define terminal states and explicit contracts cleanly.

### 12.2. Retry Budgets and Jittered Backoff

Hammering an already overloaded database with instant retries worsens outages. Reference backoff formula:

\[
delay_n=\min(delay_{\max},delay_{\mathrm{base}}\cdot 2^{n-1}) + jitter
\]

Example with `base=1s`, `max=30s`, and 0–20% random jitter (**application-defined policy**):

| Attempt | Base delay |
|---|---:|
| 1 | 1s |
| 2 | 2s |
| 3 | 4s |
| 4 | 8s |
| 5 | 16s |
| 6 | 30s (cap) |

When the broker manages retry backoff, **never sleep inside consumer threads indefinitely**—that holds inflight slots, triggers timeouts, and spawns duplicates. Prefer **broker retries, retry topics, or async orchestration** aligned with SLOs. In **RocketMQ 5.x `PushConsumer`**, let the group policy drive retries; in **`SimpleConsumer`**, tune `InvisibleDuration` and extend before expiry for long jobs.

### 12.3. Retry Storms

Suppose 5,000 consumer tasks hit RDS during a 5-minute outage. When RDS recovers, synchronized retries unleash a **connection storm**:

- Max DB connections saturate, causing cascading failures.
- p95/p99 spikes, consumers time out, and brokers redeliver.
- DLQ fills even after the root outage ended.
- Scaling ACK pods unchecked pushes RDS further underwater.

Fix: **bounded concurrency, exponential backoff + jitter, circuit breakers, per-service rate limits, RDS connection pool caps, stop-the-bleeding controls**, followed by controlled backlog draining. Never reset offsets to `latest` to wipe out backlogs containing payments or orders.

## 13. Idempotent Consumers: Protecting Business Transactions

### 13.1. A Unique `event_id` Is Essential

Every business event needs an ID that stays stable across deliveries and retries. Because **RocketMQ broker message IDs change when moving to dead-letter topics**, deduplicate on the producer-assigned **business `event_id`** instead of broker-generated IDs.

Example **inbox table** in RDS MySQL:

~~~sql
-- Test-database schema illustration only.
CREATE TABLE processed_event (
  consumer_name VARCHAR(100) NOT NULL,
  event_id VARCHAR(128) NOT NULL,
  processed_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  PRIMARY KEY (consumer_name, event_id)
) ENGINE=InnoDB;

CREATE TABLE inventory_balance (
  sku VARCHAR(64) NOT NULL PRIMARY KEY,
  quantity BIGINT NOT NULL
) ENGINE=InnoDB;
~~~

**Inbox entries represent durable transaction state**, distinct from temporary Redis TTL locks. Redis `SETNX` can shed load, yet cannot stay atomic with RDS commits if Redis writes succeed before RDS rolls back.

### 13.2. Transactional Inbox Pattern

Pseudo-flow per **`InventoryReserveRequested`** event:

~~~text
BEGIN RDS TRANSACTION
  INSERT (consumer_name,event_id) INTO processed_event
  IF duplicate key:
      ROLLBACK/END; treat as already processed
  ELSE:
      UPDATE inventory_balance
          SET quantity = quantity - requested_qty
          WHERE sku = ? AND quantity >= requested_qty
      IF affected_rows != 1:
          ROLLBACK; classify business outcome separately
      ELSE:
          COMMIT
ACK broker ONLY AFTER COMMIT SUCCESS
~~~

In practice, when stock is insufficient, you can **record the rejection state + inbox entry inside one transaction**, ACK the broker, and emit an `InventoryRejected` event via an outbox rather than rolling back into infinite retries.

### 13.3. Java JDBC Example: Transaction + Deduplication

Broker-agnostic core logic using **prepared statements** and RDS transactions:

~~~java
import java.sql.*;
import javax.sql.DataSource;

public final class InventoryEventHandler {
    private final DataSource ds;
    public InventoryEventHandler(DataSource ds) { this.ds = ds; }

    public void reserve(String consumerName, String eventId,
                        String sku, long quantity) throws SQLException {
        if (quantity <= 0) throw new IllegalArgumentException("quantity");
        try (Connection c = ds.getConnection()) {
            c.setAutoCommit(false);
            try {
                // Dedupe row and business update share ONE RDS transaction.
                try (PreparedStatement mark = c.prepareStatement(
                     "INSERT INTO processed_event(consumer_name,event_id) VALUES(?,?)")) {
                    mark.setString(1, consumerName);
                    mark.setString(2, eventId);
                    try {
                        mark.executeUpdate();
                    } catch (SQLIntegrityConstraintViolationException duplicate) {
                        if (duplicate.getErrorCode() != 1062) throw duplicate;
                        c.rollback();
                        return; // MySQL duplicate key: already processed.
                    }
                }

                try (PreparedStatement update = c.prepareStatement(
                     "UPDATE inventory_balance SET quantity=quantity-? " +
                     "WHERE sku=? AND quantity>=?")) {
                    update.setLong(1, quantity);
                    update.setString(2, sku);
                    update.setLong(3, quantity);
                    if (update.executeUpdate() != 1) {
                        // Business decision: model rejection, not endless retries.
                        throw new IllegalStateException("Insufficient inventory");
                    }
                }
                c.commit();
            } catch (SQLException | RuntimeException failure) {
                try {
                    c.rollback();
                } catch (SQLException rollbackError) {
                    failure.addSuppressed(rollbackError);
                }
                throw failure;
            } finally {
                c.setAutoCommit(true);
            }
        }
    }
}
~~~

**Snippet caveats:** the code checks MySQL vendor error code `1062` on `SQLIntegrityConstraintViolationException`; other drivers or databases expose different exception hierarchies or SQLStates, so verify before adopting. An **insufficient inventory** outcome must not spin retries indefinitely; production code should persist a business rejection state and outbox/inbox record instead of repeating a raw `RuntimeException`. This snippet illustrates **transaction boundaries**; add typed error classification, metrics, and outbox handling before production.

**If DB `COMMIT` succeeds and the ACK drops**, the broker redelivers; on retry, the inbox `INSERT` catches the duplicate, returns cleanly, and ACKs without deducting stock twice. If the DB rolls back, the inbox row rolls back too, allowing valid retries later.

### 13.4. Idempotency Goes Beyond Preventing Duplicate SQL Inserts

A handler may send emails, upload OSS objects, or call payment gateways after updating RDS. An RDS inbox table protects **only writes inside that RDS transaction**, not external calls. You still need:

- Transactional outboxes to reliably dispatch follow-up commands.
- Provider idempotency keys for payment and email APIs where supported.
- Deterministic object keys with conditional writes or versioning on OSS.
- Reconciliation jobs comparing RDS state against third-party systems.
- Compensation workflows for steps that cannot be rolled back.

## 14. Transactional Outbox: Avoiding Lost Events on Producer Failure

### 14.1. Dual-Write Problem

Order-service steps:

1. `COMMIT RDS orders.payment_status = PAID`.
2. Publish `OrderPaid` to RocketMQ.
3. Network/broker fails prior to publish.

The DB confirms payment while inventory never sees `OrderPaid`. Publishing before DB `COMMIT` causes the opposite bug: inventory processes an event whose DB transaction rolled back.

### 14.2. Outbox Pattern

~~~mermaid
sequenceDiagram
    participant API as Order service
    participant DB as RDS MySQL
    participant REL as Outbox publisher/CDC
    participant MQ as ApsaraMQ RocketMQ
    participant C as Inventory consumer
    API->>DB: BEGIN; update orders + INSERT outbox_event
    DB-->>API: COMMIT
    REL->>DB: Read pending outbox rows / binlog CDC
    REL->>MQ: Publish OrderPaid with stable eventId
    MQ-->>REL: Broker send success
    REL->>DB: Mark published / advance CDC checkpoint
    MQ->>C: Deliver (possibly more than once)
    C->>DB: Inbox dedupe + inventory TX
    C-->>MQ: ACK after commit
~~~

Both **business state and outbox row** share one DB transaction, letting the relay retry across broker outages. Because crashing between broker ACK and marking `published` can trigger duplicate publishes, **consumers must remain idempotent**.

### 14.3. RocketMQ Transactional Messages vs. Outbox

ApsaraMQ for RocketMQ provides **transactional messages** with half-messages and transaction checkbacks tied to local execution. However:

- They are not automatic distributed XA transactions across RDS, Redis, OSS, and third parties.
- They require exact implementation of **local transaction listeners and checkbacks** per SDK version.
- Brokers query transaction state when responses are uncertain, so checkers must inspect durable DB state.
- For complex workflows, transactional outboxes remain well worth evaluating and often simplify reconciliation.

Never promise exactly-once business effects solely because a topic uses message type `Transaction`.

## 15. Java RocketMQ 5.x gRPC `PushConsumer` Example

This **callback core excerpt** targets **`rocketmq-client-java` 5.x** with a **Concurrent** consumer group. Class/API names align with official RocketMQ 5.x docs. Add dependencies matching your instance version and configure authentication (`RAM`/STS/credentials) per product docs before building; no AccessKeys are embedded below.

### 15.1. Listener Must Finish Before Returning `SUCCESS`

~~~java
// Excerpt: ApsaraMQ for RocketMQ 5.x gRPC SDK.
// Required imports: org.apache.rocketmq.client.apis.*,
// org.apache.rocketmq.client.apis.consumer.*,
// org.apache.rocketmq.client.apis.message.*,
// java.util.Collections.
ClientServiceProvider provider = ClientServiceProvider.loadService();

String topic = System.getenv("ROCKETMQ_TOPIC");
String group = System.getenv("ROCKETMQ_CONSUMER_GROUP");
String endpoint = System.getenv("ROCKETMQ_ENDPOINT");

FilterExpression filter = new FilterExpression("*", FilterExpressionType.TAG);

PushConsumer consumer = provider.newPushConsumerBuilder()
    .setConsumerGroup(group)
    .setClientConfiguration(
        ClientConfiguration.newBuilder().setEndpoints(endpoint).build())
    .setSubscriptionExpressions(Collections.singletonMap(topic, filter))
    .setMessageListener(messageView -> {
        try {
            // 1. Decode and validate schemaVersion + eventId.
            // 2. Write RDS inside a transaction with inbox deduplication.
            // 3. Return success ONLY after DB COMMIT.
            applyEventIdempotently(messageView); // Application-defined helper.
            return ConsumeResult.SUCCESS;
        } catch (IllegalArgumentException invalid) {
            // If not durably quarantined yet, return FAILURE so broker
            // retries per policy then routes to DLQ (when Retain DLQ is ON).
            logErrorWithoutSensitivePayload(invalid);
            return ConsumeResult.FAILURE;
        } catch (Exception transientOrUnknown) {
            logErrorWithoutSensitivePayload(transientOrUnknown);
            return ConsumeResult.FAILURE;
        }
    })
    .build();

// Keep process alive, track readiness, and call close() on SIGTERM;
// never return from the callback before the transaction commits.
~~~

**Note:** `applyEventIdempotently` and `logErrorWithoutSensitivePayload` are application-defined placeholders, not SDK methods. Production Spring Boot apps should add DI/credentials, typed exceptions, and invoke `consumer.close()` on shutdown hooks without hard-coding AccessKeys.

### 15.2. Choosing `SUCCESS` vs. `FAILURE` Properly

- **Database `COMMIT` succeeded** → `SUCCESS`.
- **Event already present in inbox with no new side effect needed** → `SUCCESS`.
- **Transient error** → `FAILURE` so the group retries.
- **Permanent invalid error** → `FAILURE` to reach DLQ once retries exhaust (when enabled), OR **durably persist to an isolated quarantine store first and then return `SUCCESS`** if business contracts allow skipping. Never return `SUCCESS` before error persistence is verified.
- **Long-running async work** → never return `SUCCESS` right after submitting an ephemeral `Future`. Use `SimpleConsumer` or durable handoff confirmed before returning.

With **Ordered** workloads, identify the business `MessageGroup` and verify failures halt subsequent events in that group as designed.

## 16. Java RocketMQ 5.x `SimpleConsumer` Example: Receive, ACK, and Invisibility

`SimpleConsumer` fits workloads needing explicit inflight concurrency control, such as processing large OSS files or operations exceeding typical callback durations.

~~~java
// Excerpt: ApsaraMQ for RocketMQ 5.x gRPC SDK.
// Imports per official documentation:
// ClientServiceProvider, ClientConfiguration,
// SimpleConsumer, FilterExpression, FilterExpressionType,
// MessageView, ClientException, Duration, List, Collections.

ClientServiceProvider provider = ClientServiceProvider.loadService();
String topic = System.getenv("ROCKETMQ_TOPIC");
String group = System.getenv("ROCKETMQ_CONSUMER_GROUP");
String endpoint = System.getenv("ROCKETMQ_ENDPOINT");

SimpleConsumer consumer = provider.newSimpleConsumerBuilder()
    .setConsumerGroup(group)
    .setClientConfiguration(
        ClientConfiguration.newBuilder().setEndpoints(endpoint).build())
    .setSubscriptionExpressions(Collections.singletonMap(
        topic, new FilterExpression("*", FilterExpressionType.TAG)))
    .build();

while (!Thread.currentThread().isInterrupted()) {
    try {
        // SDK receives a batch, with initial invisibility of 60 seconds.
        List<MessageView> batch = consumer.receive(10, Duration.ofSeconds(60));

        for (MessageView msg : batch) {
            try {
                applyEventIdempotently(msg); // Durable DB work, synchronous.
                consumer.ack(msg);            // ACK only AFTER COMMIT.
            } catch (BusinessValidationException permanent) {
                // Do not ACK immediately unless durably quarantined.
                // Allow retry -> DLQ when Retain DLQ is ON.
                logErrorWithoutSensitivePayload(permanent);
            } catch (Exception failed) {
                // Do not ACK: message becomes retry-eligible after invisibility expires.
                logErrorWithoutSensitivePayload(failed);
            }
        }
    } catch (ClientException brokerError) {
        // Log/emit metrics; bounded backoff in the receive loop.
        logErrorWithoutSensitivePayload(brokerError);
        Thread.sleep(1000L);
    }
}

consumer.close();
~~~

**Illustrative excerpt only (not directly compilable as-is):** handlers, `BusinessValidationException`, and imports must be supplied. `Thread.sleep` throws checked `InterruptedException`; catch it and restore the interrupt flag in production. Also note a 10-message batch processed sequentially can **exceed 60 seconds**. For long tasks, fetch smaller batches or invoke **`ChangeInvisibleDuration` before expiry**; never ACK after invisibility has expired assuming exclusive ownership. Maintain **bounded concurrency** and graceful shutdown.

### 16.1. Never ACK Unrecorded Failures

Some services catch every `Exception` and ACK anyway just to "keep lag at 0." That causes **business-level data loss**: no retries occur and nothing enters the DLQ. Only ACK a failed message after **durably saving an error/quarantine record** under an approved bypass policy.

### 16.2. Never Extend Visibility Indefinitely

- Renew before timeout expires.
- Avoid infinite renewals if a worker deadlocks.
- Cap renewal counts / total wall-clock runtime and emit job-duration metrics.
- Enforce idempotency so old and new workers cannot corrupt data across partitions.
- For 30-minute workflows, break work into smaller checkpointed stages in RDS/OSS emitting fresh events rather than treating one broker message as an infinite distributed lock.

## 17. Java ApsaraMQ for Kafka Example: Manual Offset Commit

This pattern processes **synchronously one record at a time**, prioritizing clarity over peak throughput. Never share one `KafkaConsumer` instance across multiple threads (`KafkaConsumer` is not thread-safe); dedicate one consumer/membership per thread as standard.

### 17.1. Client Configuration

~~~properties
# Kafka client properties (placeholders); inject endpoints/credentials via env.
bootstrap.servers=<KAFKA_BOOTSTRAP_SERVERS>
group.id=inventory-lab-v1
enable.auto.commit=false
auto.offset.reset=none
max.poll.records=20
# Configure security.protocol, sasl.mechanism, sasl.jaas.config for
# SASL_SSL/SASL_PLAINTEXT per instance, VPC, and auth docs.
~~~

**`auto.offset.reset=none`** fails fast if no committed offset exists. For a **brand-new lab group**, choose `earliest` or `latest` intentionally and document scope; once offsets are committed, changing `auto.offset.reset` does not rewind them. In production, size `max.poll.interval.ms` to accommodate full batch execution (or pause/coordinate commits); exceeding it triggers rebalances and duplicate deliveries.

### 17.2. Process Then Commit Next Offset

~~~java
// Excerpt Java Kafka client; String key/value deserializers configured.
// KafkaConsumer, ConsumerRecord, ConsumerRecords, TopicPartition,
// OffsetAndMetadata, KafkaProducer, ProducerRecord, Collections.

try (KafkaConsumer<String, String> consumer = createConsumer(props);
     KafkaProducer<String, String> dlqProducer = createDlqProducer(props)) {
    consumer.subscribe(Collections.singletonList("shop.orders.paid"));

    while (!Thread.currentThread().isInterrupted()) {
        ConsumerRecords<String, String> polled =
            consumer.poll(Duration.ofMillis(500));

        for (ConsumerRecord<String, String> rec : polled) {
            TopicPartition tp = new TopicPartition(rec.topic(), rec.partition());

            try {
                processAndCommitBusinessDb(rec.value()); // RDS inbox TX.
            } catch (PermanentMessageException bad) {
                // Producer ACKs DLQ publish BEFORE source offset commit.
                // Attach original topic/partition/offset/eventId as headers.
                ProducerRecord<String, String> dead =
                    createDeadLetterRecord(rec, bad);
                dlqProducer.send(dead).get(); // Broker delivery ACK or throws.
            } catch (Exception transientError) {
                // No commit. Stop/pause and retry with bounded strategy;
                // never process later records then commit past this one.
                throw new RuntimeException("Source message not handled", transientError);
            }

            // The NEXT offset is the current offset + 1.
            consumer.commitSync(Collections.singletonMap(
                tp, new OffsetAndMetadata(rec.offset() + 1)));
        }
    }
}
~~~

**Excerpt caveat:** helper methods and exceptions are app-defined; add imports, serializers, auth, `WakeupException`/interrupt handling, broker configuration, and shutdown logic. **Publishing to DLQ + committing source offsets is not atomic** unless explicit compatible Kafka transactions are used; a crash in between creates duplicate DLQ records. Deduplicate DLQ consumers on **original topic + partition + offset + `eventId`**, and minimize PII stored in DLQ payloads.

### 17.3. Parallel Execution Across Partitions

Per-record `commitSync` sends frequent broker requests and limits throughput. When scaling with batching or partition parallelism:

- Poll small batches and respect per-partition order contracts.
- Track the **last contiguous successful offset** per partition, never blindly committing the highest seen offset.
- Commit durably verified offsets only; isolate source consumer groups from DLQ consumer groups.
- During rebalance/revocation, stop accepting new tasks, drain or cancel in-flight tasks cleanly, commit verified offsets, and prevent zombie workers from committing without fencing.
- Cap per-partition inflight work and isolate error paths.
- Before using retry topics for throughput, verify whether shifting records breaks per-key order invariants.

### 17.4. Safe Consumer Offset Resets in Kafka

ApsaraMQ for Kafka exposes **Reset Consumer Offset** in the Console. Documentation requires **stopping all consumers in the group before resetting** so running instances do not overwrite the reset checkpoint. Options:

- **To earliest / point-in-time:** reprocesses retained messages; requires strict idempotency and capacity planning.
- **To latest:** skips backlog; **risks losing unhandled business events**.
- **Specific offset:** available where Console/API/SDK supports per-partition selection; check offset retention.

Never reset offsets for payment, inventory, or audit groups without **approval, progress snapshots, reconciliation, and a rollback plan**.

## 18. RabbitMQ Java ACK/NACK/DLX Example

### 18.1. Configuring a Lab Queue with DLX

~~~java
// Illustrative Java RabbitMQ client: exchange and queue must share a vhost.
// Execute ONLY in an authorized sandbox.
channel.exchangeDeclare("orders.work.exchange", "direct", true);
channel.exchangeDeclare("orders.dead.exchange", "direct", true);

channel.queueDeclare("orders.dead.queue", true, false, false, null);
channel.queueBind("orders.dead.queue", "orders.dead.exchange", "dead");

Map<String, Object> args = new HashMap<>();
args.put("x-dead-letter-exchange", "orders.dead.exchange");
args.put("x-dead-letter-routing-key", "dead");

channel.queueDeclare("orders.work.queue", true, false, false, args);
channel.queueBind("orders.work.queue", "orders.work.exchange", "paid");

channel.basicQos(5); // Bounded unacknowledged messages.
~~~

**In practice:** queues and exchanges are often provisioned by platform teams in the Console or IaC; never redeclare shared queues with altered attributes. ApsaraMQ for RabbitMQ enforces **server-side max delivery attempts** and limits mutating DLX arguments; verify edition and permissions before altering topologies.

### 18.2. Callback Handler

~~~java
// RabbitMQ Java client, autoAck=false.
// deliveryTag is scoped per channel.
DeliverCallback callback = (consumerTag, delivery) -> {
    long tag = delivery.getEnvelope().getDeliveryTag();
    try {
        processAndCommitBusinessDb(delivery.getBody());
        channel.basicAck(tag, false);           // Single message ACK.
    } catch (InvalidMessageException permanent) {
        // DLX configured: route to dead-letter path; no blind requeue.
        channel.basicNack(tag, false, false);
    } catch (Exception transientFailure) {
        // Illustrative only: pair with policy-backed retry delay to avoid hot loops.
        channel.basicNack(tag, false, true);
    }
};

channel.basicConsume("orders.work.queue", false, callback, consumerTag -> {});
~~~

**Note:** `requeue=true` can redeliver immediately and spin a tight hot-loop. Only rely on it when a **tested broker retry delay policy** backs it; otherwise use retry queues/TTL/DLX with bounded attempt counters. RabbitMQ Java `Channel`s are generally **not thread-safe for concurrent publishes/acks**; manage callback threading, delivery tags, and channel ownership carefully. Keep **`autoAck=false`** so ACKs fire strictly after side effects commit.

### 18.3. Why Kafka-Style Offset Resets Do Not Apply

RabbitMQ removes messages from queues once ACKed instead of keeping consumer checkpoints over retained logs. Replaying requires a **DLQ, archive, or authoritative source** capable of republishing; you cannot rewind consumption to 10:00 via an "offset reset" for already-ACKed deliveries.

## 19. Consumer Offset Resets and Replays: Recovery Tools That Can Lose Data

### 19.1. Distinct Operational Scenarios

| Goal | Action | Risk |
|---|---|---|
| **Reprocess** after buggy consumer logic | Rewind group offset within retention | Duplicate side effects, cold reads, RDS load spike |
| **Skip backlog** truly no longer needed | Advance to `latest` | **Skips all pending messages**, risking data loss |
| **Bootstrap new group reading history** | Create group/subscription with chosen initial offset | Defaults to `latest` and can miss older events |
| **DLQ replay** | Republish inspected DLQ entries | Re-triggers failures/duplicates without idempotency |
| **Cross-region DR failover** | Sync/reconcile consumer progress across regions | Async offset lag causes duplicate replay |

**Resetting offsets does not roll back your database.** Once events have sent emails, deducted stock, updated RDS, or uploaded OSS objects, rewinding offsets never reverses those effects—it strictly moves **where the consumer group reads next**.

### 19.2. Safe RocketMQ 5.x Reset Procedure

1. **Identify exact instance, region, topic, group, and client SDK protocol.** Never touch another service's group.
2. **Snapshot current state:** timestamps, group lag, consumer progress, message retention window, inflight/waiting-retry counts, and counts by message type.
3. Confirm objective: are we **reprocessing specific events** or **skipping an owner-approved obsolete backlog**?
4. Audit **idempotency** and downstream headroom; for 1 million backfilled events, model drain duration and RDS connection pool capacity.
5. Open a **change ticket** with business owner and on-call sign-offs plus a rollback plan.
6. Scale down or stop consumers per **5.x Console/group guidance** so active workers do not overwrite reset positions; note that some 4.x guides state different online rules—never apply them blindly.
7. Open **ApsaraMQ → Instances → Groups → Group Details → Reset Consumer Offset** (or call **`ResetConsumeOffset`** OpenAPI).
8. Choose the exact topic and mode: **`LATEST_OFFSET`** or **`SPECIFIED_TIME`** per actual 5.x API; never pass raw queue offsets if unsupported.
9. Confirm the target timestamp falls inside **message retention**; purged events cannot be rewound.
10. Restart consumers with rate limits, compare **business invariants** before/after, and monitor DLQs and lag.
11. Reconcile events missed by reset, notably **scheduled/delayed** or **`WaitingRetry`** records; 5.x APIs reset **visible messages** only per docs.
12. Record outcomes and close impact verification only once business state—not just `lag=0`—is verified clean.

### 19.3. Reset Consequences Diagram

~~~mermaid
flowchart LR
    LOG["Queue offsets\n100 ... 199"] --> POS["Committed group offset 180"]
    POS --> BACK["Reset to time near offset 120"]
    BACK --> REPLAY["Replay ~60 retained events\nmay duplicate old side effects"]
    POS --> SKIP["Reset to latest 200"]
    SKIP --> LOST["Offsets 180..199 skipped\nbusiness loss unless approved"]
~~~

**Timestamp resets are not transaction-exact:** the broker picks the nearest offset per queue for that timestamp. To replay a single business event, prefer **message trace/query + dedicated replay topic/group or DLQ inspector** when supported rather than rewinding the entire production group.

### 19.4. Version and Retention Constraints

- **RocketMQ 5.x** maintains server-side group offsets with resets to latest or specified timestamp via `ResetConsumeOffset`.
- **RocketMQ 4.x** differs in operations, SDKs, protocols, broadcast limits, TCP/HTTP modes, and documented max 3-day retention in those guides; never assume identical limits for 5.x.
- **Kafka** resets via Console, CLI, or client APIs, requiring stopped consumers and careful partition assignment awareness.
- **RabbitMQ** has no post-ACK Kafka-style retained offset reset; rely on DLQs/archives and republishing.
- RocketMQ **Global Message Replication** syncs consumer progress asynchronously across regions, so failover still introduces duplicates requiring idempotency.

## 20. DLQ Runbook: Inspect, Classify, Repair, Replay

### 20.1. Never Blindly Replay Every Dead-Letter Message

A DLQ entry might reflect:

- **Malformed payload:** producer shipped broken JSON or wrong `schemaVersion`.
- **Unsupported event version:** old consumer rejected a newer producer schema.
- **Business invariant violation:** negative stock, wrong currency, tenant mismatch.
- **Extended transient outage:** RDS timed out past the retry budget.
- **Resource starvation:** saturated thread or connection pools.
- **Security incident:** invalid signature, tampered payload, or credential-leaking URL.

Operators must confirm **root cause**, affected event scope, and remediation before republishing. For security/signature failures, preserve forensic evidence and **do not replay**.

### 20.2. Minimum Metadata Per DLQ Case

| Field | Purpose |
|---|---|
| `originalTopic`, `groupId`, `partition/queue` | Route recovery and ownership |
| `eventId` / `businessKey` | Deduplication and reconciliation |
| Original broker message ID | Look up original trace |
| Dead-letter message ID | Look up new copy inside DLQ |
| `schemaVersion` | Select parser/handler version |
| `firstFailedAt` / `lastFailedAt` | Measure latency and incident window |
| `attemptCount` / `errorClass` | Separate transient from permanent errors |
| Checksum / payload pointer | Verify integrity without dumping PII to logs |
| `traceId` / `correlationId` | Correlate producer, consumer, and RDS |
| Owner / ticket / decision | Audit trail and replay approval |
| `replayedAt` / `replayVersion` | Prevent infinite replay loops |

Because RocketMQ **changes broker message IDs upon entering a dead-letter topic**, the **original `eventId`** must serve as the primary dedupe key—otherwise replayed events look brand new.

### 20.3. Four-Eyes DLQ Replay Workflow

~~~mermaid
flowchart TD
    ALERT["DLQ count > 0\nor age exceeds SLO"] --> INSPECT["Inspect metadata and sanitized sample"]
    INSPECT --> CLASS{"Cause?"}
    CLASS -->|Bad schema/business invalid| QUAR["Quarantine + defect ticket"]
    CLASS -->|Dependency fixed| VALID["Validate new consumer version\nidempotency / replay scope"]
    VALID --> APPROVE["Business owner + operator approval"]
    APPROVE --> REPLAY["Rate-limited replay\nstable eventId, new attempt metadata"]
    REPLAY --> CHECK["RDS/business reconciliation\nconsumer success, DLQ not growing"]
    CHECK --> DEC{"Correct?"}
    DEC -->|No| STOP["Stop replay and investigate"]
    DEC -->|Yes| CLOSE["Close ticket and retain audit"]
~~~

1. Use a **dedicated DLQ consumer group** with read-only or restricted consume access—never the production worker group.
2. Identify the failure class, impacted RDS/OSS/consumer owners, and sensitive fields.
3. Fix the producer schema, consumer code, or downstream dependency before replaying.
4. **Dry-run** a small sample in a sandbox or shadow consumer without production side effects.
5. Verify inbox dedupe and retry policies; set **batch sizes and rate limits**.
6. After owner approval, replay only **selected events**, preserving the stable `eventId`/business key while adding `replayAttempt`/`replayedBy`/`ticket` metadata.
7. Publish to the **main topic or dedicated repair topic** per contract and verify broker ACKs.
8. Monitor business consumers, reconcile RDS inventory/payments, and inspect traces.
9. If failures recur, **stop immediately** instead of feeding a retry → DLQ → replay loop.
10. Document closure: succeeded/rejected counts, time window, data fixes, cost, and preventive action items.

### 20.4. Poison Messages and Head-of-Line Blocking

In **ordered messages** or per-partition Kafka consumers, one bad message stalls every message behind it. Business options:

- **Fail closed:** preserve strict order and pause the partition/group until repaired and replayed; fits ledgers and inventory sequences.
- **Quarantine + continue:** durably record the error in DLQ and advance; fits logs/telemetry tolerating temporary gaps.
- **Compensate / rebuild:** flag the specific business aggregate as awaiting repair while letting unrelated aggregates proceed; demands clear schemas and state machines.

No single option fits all workloads. Skipping a monetary or stock event can corrupt downstream state—**capturing a message in DLQ does not mean business state remained consistent**.

## 21. Monitoring: Consumer Lag, Ready/Inflight, DLQ, and SLOs

### 21.1. Official RocketMQ 5.x Metrics

Per 2026 Dashboard docs, **consumer lag** represents **ready + inflight messages** for a consumer group/topic/queue in the relevant context:

\[
\mathrm{ConsumerLag}=\mathrm{ReadyMessages}+\mathrm{InflightMessages}
\]

- **Ready:** queued for delivery, not yet pulled by a client.
- **Inflight:** pulled by a client, awaiting confirmation.
- **Consumer lag time:** age of the **earliest unacknowledged message** relative to Ready time; critical for freshness SLOs.
- **Ready message queue time:** age of the oldest Ready message.
- **`WaitingRetry`:** inspect retry metrics separately during triage rather than blindly assuming identical formulas across every dashboard/SDK.

CloudMonitor reference metrics:

| Metric | Documented name | Meaning |
|---|---|---|
| Group consumer lag | **`ConsumerLag`** | Unfinished messages in group |
| Group/topic lag | **`ConsumerLagPerGidTopic`** | Scoped per topic |
| Group lag latency | **`ConsumerLagLatencyPerGid`** | Max delay across group |
| Group/topic lag latency | **`ConsumerLagLatencyPerGidTopic`** | Max delay per topic |
| Throttled receives | **`ThrottledReceiveRequestsPerGid`** | Quota/throttling indicator |
| Dead-letter inflow | **`rocketmq_send_to_dlq_messages`** (metrics metadata) | Messages routed to DLQ per minute |
| Remaining DLQ backlog | Backlog on the **DLQ topic group** | Untriaged DLQ messages |

**Never alert strictly on raw lag counts.** 1,000 queued messages during a flash-sale minute may be healthy, while **10 payment events delayed 30 minutes** breach payment SLAs. Combine **count + age + business tier + consumer errors**.

### 21.2. Sample Online-Store SLOs

| Flow | Illustrative internal SLO | Metric / verification |
|---|---|---|
| `OrderPaid` → `InventoryReserved` | 99.9% within 30 seconds | Event-to-side-effect latency |
| `OrderPaid` → Email notification | 99% within 5 minutes | Success count, email provider ACK |
| `OrderPaid` → Analytics | 99% within 15 minutes | Kafka/RocketMQ lag + warehouse watermark |
| Critical DLQ | Every message gets an owner/ticket within 15 minutes | DLQ inflow and untriaged age |
| Consumer duplicates | 0 duplicate business effects | Inbox unique constraints, business reconciliation |
| Poison events | Does not stall whole service past error budget | Ordered lag / partition metrics |

These are **illustrative internal SLOs**, **not Alibaba Cloud guarantees**. Actual targets require business-owner sign-off balancing payments, inventory, and email tolerances.

### 21.3. Lag Can Drop While Business Data Is Broken

If consumers return `SUCCESS`/ACK before committing to RDS, dashboards show backlog draining rapidly while inventory never updates. Always track **business acknowledgements**: received events, committed RDS transactions, idempotent skips, DLQ counts, and reconciliation mismatches. Consumer lag alone misses the most dangerous failures.

### 21.4. Alerts and Tracing

- **Sustained `Ready` growth:** consumer throughput trails producers, or shard/partition bottleneck.
- **Rising `Inflight`:** slow handlers, RDS pool waits, thread exhaustion, timeouts.
- **High `WaitingRetry`:** transient dependency outage or recurring poison pattern; inspect `errorClass`.
- **DLQ inflow > 0** on critical topics: page on-call early.
- **Oldest message age** breaching SLO: higher signal than count for low-volume critical topics.
- **Retry spike** right after deployment: probable schema or callback regression.
- **Message traces** link producer send → broker arrival → delivery attempts → retry/DLQ where enabled.
- **RDS/OSS/MSE/DNS telemetry:** separate consumer bugs from downstream infrastructure slowdowns.

RocketMQ 5.x documentation notes OpenTelemetry message-trace support capturing delivery/response timestamps, dead-letter times, and `invisibleDuration` for `SimpleConsumer`; older protocols/SDKs do not enable traces automatically.

### 21.5. Four-Layer Observability

~~~mermaid
flowchart LR
    SLS["SLS / ARMS traces\nbusiness eventId"] --> DASH["Reliability dashboard"]
    RMQ["RocketMQ metrics\nlag, retries, DLQ"] --> DASH
    RDS["RDS / OSS / network\nlatency and errors"] --> DASH
    BIZ["Business reconciliation\norders vs inventory"] --> DASH
    DASH --> ONCALL["Runbook + on-call\nseverity and owner"]
~~~

Logs should include **`eventId`, `topic`, `group`, consumer version, `traceId`, attempt count, duration, and `failureClass`**, while **excluding** raw customer PII, auth tokens, and unnecessary full payloads.

## 22. Security, Access Control, and Data Hygiene in DLQs

### 22.1. Separate RAM Management from Messaging ACLs

ApsaraMQ for RocketMQ 5.x spans multiple security controls:

| Layer | Purpose | Example |
|---|---|---|
| **RAM** | Who can create/delete instances, topics, groups, reset offsets, or view Console/OpenAPI | Platform operator manages lab topics |
| **Instance ACL: IP whitelist** | Which host/client IPs can reach the instance over VPC/Internet | Only the service's ECS/ACK CIDRs |
| **Instance ACL: user authentication** | Which client users can publish/subscribe to specific topics and groups | `inventory-worker` can only subscribe to `shop.orders.paid` |
| **VPC / Security Group** | Network routing and ingress/egress controls | Private VPC endpoint and scoped SG egress |
| **TLS / transport security** | Protects in-flight messages per endpoint/protocol | SDK connects with TLS where supported |
| **Application authorization** | Which tenants/events can mutate DB or OSS | Tenant ID + business entitlement checks |
| **RDS / OSS IAM** | Minimal worker permissions for side effects | `UPDATE inventory`, `PutObject` on scoped prefix |

**RAM manages cloud resources without automatically granting fine-grained client publish/subscribe isolation.** Per 2026 Security documentation, ApsaraMQ for RocketMQ uses **separate ACLs for IP whitelists and user authentication**. Some instances default to Intelligent Authentication granting broad instance-wide credentials; to isolate apps properly, verify **ACL-based authentication** is active and scoped per topic and group.

**Important:** docs note the RocketMQ 5.x IP whitelist may **not restrict IPs by default** until configured. Never assume an instance is locked down merely because it exists in a VPC. Place internal traffic on private VPC endpoints, enforce tight CIDRs, and never add `0.0.0.0/0` to silence timeouts.

### 22.2. Permissions for DLQ Operators and Offset Resets

- **Developers:** view redacted message traces in dev/test; never reset production offsets.
- **Consumer service roles:** subscribe only to assigned topics/groups; cannot delete topics or edit retry/DLQ policies.
- **DLQ operators:** read the dead-letter topic and log tickets; cannot bulk-republish without approval.
- **Replay service roles:** publish to repair topics under rate quotas, auditing, and time-limited credentials.
- **Platform admins:** manage instances, resources, approvals, billing, and rollbacks.
- **Security auditors:** review audit logs, ACLs, and rotations without needing raw payload access.

Treat **`ResetConsumeOffset`** as a **data-mutating operation**—it can silently skip backlogs or replay duplicates. Enforce **least privilege, change approvals, and auditing**.

### 22.3. Keep PII and Secrets Out of Retry/DLQ Logs

Retries and DLQs retain messages far longer than normal pipelines. If `OrderPaid` carries `customer_phone`, addresses, or payment tokens:

- Message traces or logs can accidentally leak raw payloads.
- DLQ inspectors or replay tools can expose sensitive fields to unauthorized operators.
- Long DLQ retention can violate PII deletion or data-residency mandates.
- Dumping DLQs into a public OSS bucket for debugging creates a security breach.

Keep payloads minimal: **`eventId`, `orderId`, tokenized references, `schemaVersion`**. Retrieve confidential fields from encrypted **RDS/OSS private storage** under strict permissions and audited queries. Set explicit retention windows for DLQs and quarantine records.

### 22.4. Schema Evolution and Replay Compatibility

Messages can sit in a DLQ for 7 days while consumers advance from schema v1 to v3. Before replaying:

1. Parse **`schemaVersion`** explicitly.
2. Maintain backward-compatible deserializers or migration adapters.
3. Never treat newly added fields as mandatory for older events.
4. Standardize enums, decimals/currencies, and time zones.
5. Reject invalid signatures and avoid unsafe polymorphic deserialization gadgets.
6. Defend against **replay attacks** via event IDs, authorization checks, and max-age policies.
7. Test in a sandbox first using captured, sanitized payloads.

**A DLQ replay is a fresh message ingestion**—it never gets a free pass around validation or authorization merely because it originated inside a trusted broker.

## 23. Cost and Capacity Planning for Retries and DLQs

### 23.1. Cost Drivers

| Item | What drives cost? | How to control it |
|---|---|---|
| RocketMQ non-Serverless compute | Spec/TPS tiers, subscription/pay-as-you-go | Right-size and scale to sustained load |
| RocketMQ Serverless | Request/TPS model, instance reserved + elastic usage | Verify your instance's exact billing mode |
| Message storage | Message size × retention including unexpired history | Size retention strictly to RPO/replay needs |
| DLQ topic and storage | Dead-letter copies stored as new messages | Enable intentionally with expiry/inspection policies |
| Retry traffic | Broker/API calls and consumer compute per billing model | Eliminate permanent failures; bound retries |
| Public network | Internet ingress/egress per billing plan | Keep traffic on VPC private endpoints |
| ACK/ECS consumers | CPU/RAM/Pod count and autoscaling | Lag-based HPA with strict max caps |
| Downstream RDS/Redis/OSS | Each retry triggers DB queries, IOPS, and network traffic | Inbox dedupe and circuit breakers |
| SLS/ARMS/CloudMonitor | Log/trace volume, retention, and alert channels | Sampling and payload minimization |
| Kafka capacity | Throughput/disk/partitions and broker instances | Right-size partitions and retention |
| RabbitMQ queues | Throughput, connections, and queue storage per SKU | Proper QoS/prefetch and DLX retention |

**Billing rules differ sharply across products.** RocketMQ 5.x offers **Serverless** and **non-Serverless** pricing; pay-as-you-go Kafka typically charges for provisioned capacity, disks, and partitions even at zero traffic—so **stopping consumers does not stop billing**.

### 23.2. Retention and Storage Sizing

Per RocketMQ 5.x **usage limits**, configurable message retention typically spans **24–720 hours** on supported instances. Storage fees may bill by **GB × duration**, and DLQ copies add to stored volume; always check official region-specific Storage Fees / Serverless Billing docs.

Theoretical illustration:

- 1 million messages/day at 2 KiB average → roughly **1.95 GiB/day** before metadata, replicas, and indexes.
- 7-day retention → roughly **13.7 GiB** of logical message payloads (before overhead/compression).
- At a 1% DLQ rate, new DLQ messages = **10,000/day**, adding their own retention storage.
- Retry storms spike **network, consumer CPU, and RDS query load** disproportionately even without inflating raw topic GBs linearly.
- Actual bills reflect **billing line items, instance series, region, traffic, storage cycles, and topic counts**.

**Never set retention to 720 hours "just in case"**: it stretches replay windows at higher continuous storage cost. For 7-year compliance audits, archive to RDS/outbox or OSS rather than turning a message broker into long-term archive storage.

### 23.3. Backlog Drain Time

Rough estimate:

\[
T_{\mathrm{drain}}\approx
\frac{B_{\mathrm{initial}}}{\mu_{\mathrm{consumer}}-\lambda_{\mathrm{producer}}}
\quad \text{when }\mu_{\mathrm{consumer}}>\lambda_{\mathrm{producer}}
\]

Where:

- **`B_initial`:** starting backlog size.
- **`lambda_producer`:** incoming events/s.
- **`mu_consumer`:** consumer rate of **successfully processed and ACKed** events/s.

With a **120,000-message backlog**, **500/s** ingress, and **800/s** confirmed consumer throughput → net drain is **300/s**, taking ~**400 seconds** (~6 min 40 s) assuming steady rates and no retries. If consumers only achieve 400/s, the backlog **grows** by 100/s—buying broker storage will not fix it.

Measure true capacity by **business commit throughput**, never raw broker receive TPS. A bottlenecked RDS instance stalls ACKs, inflates `Inflight`, and unleashes retry storms.

### 23.4. Partition/Queue Scaling and Ordering

- Adding consumer replicas helps only up to the count of **queues/partitions** and never cures a single hot ordering key.
- Ordered messages in one `MessageGroup` suffer **head-of-line blocking** when an event errors.
- Expanding Kafka partitions alters **key-to-partition hashing**, risking out-of-order deliveries for existing keys unless carefully cut over.
- Align backoff and visibility durations with consumer concurrency so retries do not saturate capacity.
- Lag-driven ACK HPA autoscaling needs a **`maxReplicas` cap** to protect RDS connection pools.
- Put rate limiters on replay scripts and DLQ workers.

### 23.5. Evaluating Full Business Cost

When consumer error rates jump from 0.1% to 10%, look beyond the RocketMQ bill. Track:

1. Extra retry attempts and DLQ inflow.
2. End-to-end latency to consistent business state.
3. Consumer CPU/network and wasted DB connections.
4. Duplicate deliveries and idempotent skips.
5. Engineering hours and replay operational overhead.
6. Customer impact from missed orders, wrong inventory, delayed emails, and SLA penalties.

**The highest cost of broken retry logic is corrupted business data**, not broker message fees.

## 24. Common Troubleshooting Matrix

| Symptom | Likely hypothesis | Priority check |
|---|---|---|
| Producer succeeds, consumer gets nothing | New group started at `latest`; wrong topic/tag/group or endpoint | Message trace, subscription filter, initial offset |
| High consumer lag | Slow consumers, RDS pool exhaustion, too few partitions | Ready/inflight, throughput, RDS metrics |
| Lag drops while RDS stays unchanged | Premature ACK/commit before side effect, or no-op handler | Message trace, inbox table, DB TX logs |
| Message applied twice | Crash after DB `COMMIT` before ACK, or short invisibility | Inbox `eventId`, trace, visibility timeout |
| Consumer reprocesses lots of old messages on restart | Stale committed offset or Kafka auto-commit mismatch | Group offsets, rebalance logs |
| One bad message stalls whole group | Ordered head-of-line blocking or Kafka partition poison pill | `MessageGroup`/partition, `errorClass` |
| Retries fire way too fast | RabbitMQ `requeue=true` hot-loop or tight client retry loop | Retry policy, client logs, QoS settings |
| Expected retries never run | Premature ACK, broadcasting/SDK mismatch, expired retention | Listener return value, protocol/version, policy |
| DLQ stays empty after max retries | RocketMQ 5.x retain OFF or missing RabbitMQ DLX | Group advanced settings, DLQ topic, message trace |
| DLQ message lacks original context | Broker assigns new message ID; missing `eventId`/`originalTopic` | User properties, mapping, trace |
| DLQ spikes right after deployment | Incompatible schema version or consumer bug | Compare deployed versions and sanitized payloads |
| `WaitingRetry` messages still arrive after reset | Offset reset only applies to visible messages | Retry state and consumer traces |
| Kafka loses messages after DB failure | Auto-commit enabled or offset committed too early | Consumer config and commit timeline |
| Kafka DLQ receives duplicate dead letters | Crash after DLQ publish before source offset commit | Dedupe key: original topic/partition/offset |
| RabbitMQ unacked count keeps rising | Prefetch too large or hung worker | `basic.qos`, consumer connections, channels |
| HTTP/SASL/gRPC connection refused | Wrong VPC/whitelist/ACL/TLS/certificates | Endpoint, network path, credentials, SDK |
| Billing continues with zero traffic | Provisioned instances/topics/storage still active | Billing mode and resource inventory |
| Duplicate emails sent | External side effect lacks idempotency | Provider idempotency key and `notification_outbox` |
| Replayed events drive stock negative | Missing inbox dedupe or replayed out of order | RDS constraints, event sequence, replay sign-off |
| Cannot reset back to last week | Exceeds topic retention window | `MinOffset`/retention, external event archive |
| Consumer group rebalances constantly | Pod churn, slow poll loop, missed heartbeats | Client logs, `max.poll.interval.ms`, node health |

### 24.1. Lag Spike Incident Response

1. Confirm **instance, region, topic, group**, recent deployments, and severity.
2. Inspect **`ready` vs. `inflight` vs. retry counts** and **oldest message age** instead of count alone.
3. Query message traces for a handful of redacted **business `eventId`s**.
4. Inspect Spring Boot logs/metrics, ACK Pods, JVM GC, thread pools, and RDS/OSS latency/throttling.
5. Separate **insufficient consumer capacity** from **code bugs or poison messages**.
6. If downstream is healthy and capacity is short, scale workers within caps; if RDS is overloaded, **reduce concurrency** first.
7. For schema bugs, roll back the consumer or patch the handler—never wipe the backlog.
8. Watch retries, DLQs, and business commit rates during recovery.
9. Compute estimated drain time and update stakeholders per SLOs.
10. Document timeline, TTD/TTR, and new guardrails.

### 24.2. Rising DLQ Incident Response

1. Confirm **Retain Dead-letter Messages** is ON and the DLQ target has adequate retention and quota.
2. Group entries by `errorClass`, `schemaVersion`, and producer version from metadata without logging PII.
3. Look for shared triggers: recent releases, downstream outages, schema drift, or expired credentials.
4. Restrict DLQ read/write access from unauthorized principals.
5. Fix the root cause, verify in a sandbox on a small sample, and replay only with approval and rate limits.
6. Reconcile business state directly rather than just watching DLQ counts drop.
7. Verify DLQ workers ACK only after recording evidence/repair outcomes so forensic items are never lost.

**Never purge a growing DLQ during triage just to tidy charts.** If downstream transactions failed silently, deleting DLQ evidence destroys reconciliation ability and worsens the incident.

## 25. Sandbox Lab: RocketMQ 5.x Retries, Idempotency, and DLQ

**Objective:** in a safe, isolated environment with an assigned owner, produce and consume synthetic inventory events, observe retries, prove duplicates do not double-deduct stock, and confirm dead-letter retention captures poison messages for triage.

### 25.1. Pre-Run Safety Rules

- Use ONLY an approved **RocketMQ 5.x sandbox instance** and **lab RDS MySQL** (or a transactional in-memory test DB); never touch production or shared consumer groups.
- Verify budget, quotas, and permissions for the account, region, VPC, and lab topics/groups. If cloud resources are unavailable, walk through as a **paper exercise**.
- Use a compatible **gRPC Java SDK**, pre-configured TLS/ACL users, and Console IP whitelists.
- Never touch live payment, email, or production OSS systems; emit only **synthetic SKUs and quantities**.
- Create the **new consumer group** with **Concurrent delivery** and **Retain Dead-letter Messages ON** *before* injecting errors.
- Lower **Maximum Retry Count to 1–2** strictly on your dedicated lab group (if permitted) so you do not wait through default multi-hour step backoffs.
- Track cost owners across RocketMQ, topic count, storage, ACK/ECS workers, RDS sandbox, and monitoring.
- Never reset offsets or purge queues used by other consumers.

### 25.2. Resources and Naming

| Resource | Suggested name | Permissions / limits |
|---|---|---|
| RocketMQ 5.x instance | Assigned sandbox instance | Pay-as-you-go within budget |
| Normal topic | **`shop.lab.inventory.request`** | Lab producer publish only |
| Consumer group | **`inventory-lab-006`** | gRPC `PushConsumer` or `SimpleConsumer` |
| Dead-letter topic | **`shop.lab.inventory.dead`** | Retain ON; distinct from source topic |
| DLQ inspector group | **`inventory-lab-dlq-review`** | Reads lab DLQ only |
| RDS schema | **`mq_lab`** | Zero customer data |
| Consumer service | **`inventory-worker-lab`** | Scoped RDS `UPDATE` + MQ subscribe |
| Dashboards / alerts | Lag, DLQ inflow, retry count | Never log sensitive raw bodies |

**Provisioning order:** create topics, consumer group, and retry/DLQ rules; start the consumer and confirm active subscription/progress; **only then** publish test events, because new RocketMQ 5.x groups typically start at the **latest offset** and miss messages published beforehand.

### Part A — Prepare Sandbox RDS Tables

~~~sql
-- Run ONLY on an authorized SANDBOX database.
CREATE DATABASE IF NOT EXISTS mq_lab;
USE mq_lab;

CREATE TABLE IF NOT EXISTS inventory_balance (
  sku VARCHAR(64) PRIMARY KEY,
  quantity BIGINT NOT NULL
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS processed_event (
  consumer_name VARCHAR(100) NOT NULL,
  event_id VARCHAR(128) NOT NULL,
  processed_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  PRIMARY KEY(consumer_name,event_id)
) ENGINE=InnoDB;

-- Run only after confirming lab tables are empty and authorized.
INSERT INTO inventory_balance(sku, quantity)
VALUES ('SKU-LAB-001',10);
~~~

When re-running the lab, never blindly duplicate rows or `TRUNCATE` shared tables. Use a clean lab schema or reset rows via an owner-approved procedure.

### Part B — Prepare Four Sample Messages

~~~json
[
  {
    "eventId": "evt-lab-001",
    "eventType": "InventoryReserveRequested",
    "schemaVersion": 1,
    "sku": "SKU-LAB-001",
    "quantity": 1
  },
  {
    "eventId": "evt-lab-002",
    "eventType": "InventoryReserveRequested",
    "schemaVersion": 1,
    "sku": "SKU-LAB-001",
    "quantity": 1,
    "testTransientFailureOnce": true
  },
  {
    "eventId": "evt-lab-003",
    "eventType": "InventoryReserveRequested",
    "schemaVersion": 999,
    "sku": "SKU-LAB-001",
    "quantity": 1
  },
  {
    "eventId": "evt-lab-001",
    "eventType": "InventoryReserveRequested",
    "schemaVersion": 1,
    "sku": "SKU-LAB-001",
    "quantity": 1
  }
]
~~~

Expected interpretation:

- **`evt-lab-001`**: succeeds once, reducing stock `10 → 9`.
- **`evt-lab-002`**: first attempt simulates a transient timeout, succeeds on retry, reducing stock `9 → 8`.
- **`evt-lab-003`**: `schemaVersion` 999 is unsupported; exhausts retries and routes to DLQ when **Retain ON**.
- **`evt-lab-001` resent**: broker assigns a new message ID carrying the same **business `eventId`**; inbox catches the duplicate so stock remains `8`.

The `testTransientFailureOnce` field is strictly for lab simulation; never let untrusted production payloads control consumer execution paths.

### Part C — Run Consumer with Inbox Transaction

Implement the Section 13 handler:

1. Parse JSON and validate `eventType`, `schemaVersion`, `sku`, and `quantity`.
2. Validate user/tenant/schema; return failure on invalid payloads so policy routes to retry/DLQ (or durable quarantine).
3. Inside an RDS transaction, `INSERT` the inbox composite key `(consumer_name, event_id)`.
4. If duplicate, **ACK** without modifying stock.
5. If new, `UPDATE` inventory enforcing `quantity >= requested_qty` and `COMMIT`.
6. ACK the broker only after `COMMIT` succeeds.
7. For `evt-lab-002`, inject one bounded transient exception on attempt 1 without causing an actual RDS outage.
8. Log `eventId + result + attempt + commit status` and trace IDs without printing secret-bearing full messages.

**Never simulate faults by shutting down shared RDS** or killing production consumer pods; inject controlled test exceptions in an isolated consumer.

### Part D — Verify Expected Outcomes

| Check | Expected outcome |
|---|---|
| Total messages published | **4** |
| Valid unique events applied | **2**: `evt-lab-001` and `evt-lab-002` |
| Idempotent duplicate skips | **1** (second delivery of `evt-lab-001`) |
| Permanent failures | **1** (`evt-lab-003`) |
| Final RDS stock | **8**, not 7 |
| `processed_event` row count | **2**, matching the two valid event IDs |
| Transient failure retry | `evt-lab-002` redelivered and succeeded |
| DLQ inflow | **1** (`evt-lab-003`) after max retries, if Retain ON |
| DLQ payload / `eventId` | Preserves business `eventId=evt-lab-003` |
| DLQ broker message ID | **New ID**, distinct from original broker message ID |
| Duplicate business side effects | **0** |
| Post-run group lag | Approaches 0 in lab; record stabilization time |

Read-only verification queries:

~~~sql
USE mq_lab;

SELECT sku, quantity
FROM inventory_balance
WHERE sku='SKU-LAB-001';

SELECT consumer_name, event_id, processed_at
FROM processed_event
ORDER BY event_id;
~~~

If **the DLQ stays empty**, inspect **Retain Dead-letter Messages, max retries, group/instance/protocol SDK, dead-letter target topic**, message traces, and retry timers. **Never toggle DLQ retention in production to test**, as doing so can drop live failed events.

### Part E — Paper Offset Reset Exercise

Analyze this lab timeline:

~~~text
10:00 producer sends events at offsets x..x+3
10:01 consumer finished 3 messages and 1 message is waiting for retry
10:02 operator triggers Reset to Latest
10:03 consumer resumes
~~~

Answer:

1. Which messages risk **being skipped** when resetting to `latest`?
2. Is a **`WaitingRetry`** message guaranteed to be cleared/reset?
3. If rewinding back to 10:00, can already-processed events be **redelivered**?
4. How does the `processed_event` inbox protect against duplicate effects during replay?
5. Why must only the business owner authorize skipping backlog?

**You do not need to run a destructive reset** to understand the risk. If a dedicated lab instance allows testing, use an isolated group/topic with zero shared traffic, log before/after progress, and obtain change approval.

### Part F — Controlled Replay

1. Confirm **`evt-lab-003`** landed in the dead-letter topic.
2. Open a lab ticket noting `errorClass="unsupported schemaVersion"`.
3. Deploy a sandbox consumer supporting schema 999 **or** transform the event per an approved contract.
4. Dry-run without side effects to verify `eventId`, `sku`, and `quantity`.
5. Replay a single permitted message under rate limits while keeping its **stable `eventId`**.
6. Verify inbox behavior: if newly valid, stock drops **8 → 7**; if already processed, stock stays unchanged.
7. Confirm DLQ does not climb again and traces/metrics link end to end.
8. Close the ticket, record approver details, and clean up.

**This step is optional and requires business sign-off.** Never blindly rewrite v3 events to v1 with string replacement, which corrupts semantics.

### Part G — Cleanup and Cost Review

- Stop lab producers and consumers; wait for traces, metrics, and reconciliation to settle.
- Before deleting dedicated topics/groups, check **DLQ retention** and audit records.
- Revoke temporary lab ACL users, secrets, and IP whitelist entries.
- Delete **only lab RDS schemas/tables** with owner approval; never touch shared DBs.
- Release any dedicated pay-as-you-go lab instances after confirming zero dependencies remain.
- Review ongoing charges for topics, storage, instances, ECS/ACK pods, SLS logs, and dead-letter artifacts.
- Submit a summary listing expected vs. actual stock, retry counts, DLQ evidence, metrics, errors encountered, and runbook improvements.

**Passing criteria:** consumers never double-deduct stock, transient errors succeed on retry, permanent errors land inspectably in DLQ, and the learner clearly distinguishes ACKs from offset resets and explains why both retention and idempotency matter.

## 26. Operational Scenarios and Engineering Trade-Offs

### 26.1. Flash Sale: Backlog Jumps by 500,000 Messages

A promotion floods `OrderPaid` events faster than inventory can update. **Never reset offsets to `latest`** because the backlog holds paid customer orders. Check **`ConsumerLag`, `ready` vs. `inflight`, and RDS connection pools**; throttle upstream load or scale workers within bounds, optimize batched SQL, and expand partition/group concurrency where appropriate—while preserving idempotency.

### 26.2. Malformed JSON Blocks Ordered Inventory FIFO

An ordered stream keyed by SKU hits a malformed event that retries repeatedly and stalls all subsequent events. **Fix the producer/schema**, route the bad event to DLQ per policy, and determine **whether skipping it is safe**. If skipping corrupts inventory state, quarantine the business aggregate and run reconciliation before unblocking.

### 26.3. Worker Crashes After DB `COMMIT` Before ACK: Stock Deducted Twice

A consumer deducts stock, crashes prior to ACKing, and the broker redelivers. Re-deducting inventory exposes a missing inbox guard. Fix using **unique `eventId` + single DB transaction**, and run data reconciliation across past orders rather than simply deploying code and replaying indiscriminately.

### 26.4. Empty DLQ While Users Report Lost Events

Check **Retain DLQ OFF**, retry exhaustion discarding messages, new groups starting at `latest`, producer send failures, expired retention, and premature ACKs. Never assume "no errors" from an empty DLQ; inspect **message traces, producer outcomes, business commit counters, and outbox rows**.

### 26.5. Cross-Region DR Failover Causes Duplicate Deliveries

Global Message Replication syncs consumer progress asynchronously per 2026 docs. After failover, Region B consumers may re-receive events already applied in Region A due to offset-sync lag. Enforce **business-key deduplication**, cross-check RDS/OSS state in-region, maintain DNS/endpoint switchover runbooks, and drill DR ahead of production cutovers.

### 26.6. Email Provider Times Out After Sending

A consumer calls an email API that sends the message yet times out returning the HTTP response, triggering broker retries and duplicate customer emails. An **RDS inbox** only covers DB writes; prevent duplicate emails with **provider idempotency keys**, outbound notification outboxes/state tables, and reconciliation rather than blindly throwing failures back to the broker.

### 26.7. Kafka Consumer Changes `group.id` After Deployment

The renamed group initializes per `auto.offset.reset`—either skipping history (`latest`) or reprocessing entire retention (`earliest`). Keep **stable `group.id` names** per service, build explicit migration plans for group renames, verify committed offsets, and validate downstream state before cutting traffic over.

### 26.8. Setting Max Retries to 1,000 to "Never Drop Messages"

If messages fail due to an incompatible `schemaVersion`, adding 984 extra retries fixes nothing—it wastes broker and RDS IOPS while delaying DLQ alerting. **Fix the contract**, bound retry attempts, enable DLQ retention, and build a repair workflow. Only raise retry caps when legitimate transient outages exceed normal recovery windows and budgets approve it.

### 26.9. Retry Topic Unblocks the Partition but Breaks Ordering

A Kafka consumer moves failing event `E2` to a retry topic, commits `E2`'s source offset, and immediately processes `E3`. If `E3` depends on `E2`'s state transition, business invariants break. Choose **per-key fail-closed blocking** or quarantine the aggregate until `E2` resolves—never treat retry topics as universally order-safe.

### 26.10. Scaling Consumer Replicas Leaves Lag Unchanged

If a RocketMQ group has too few queues, a Kafka topic too few partitions, or one `MessageGroup` receives all traffic, extra replicas sit idle. Inspect **partition/queue parallelism, key skew, DB capacity, retry backlogs, and handler latency** before buying additional compute.

## 27. Self-Assessment Questions

1. How does consumer offset differ from message offset?
2. Why does a multi-queue/multi-partition topic lack one global offset?
3. Why do two consumer groups on the same topic maintain independent progress?
4. What does Kafka committing offset 42 mean after processing offset 41?
5. Which scenario causes duplicates even after an RDS transaction `COMMIT`ted?
6. Which scenario loses business state even though the broker recorded a consumer ACK?
7. How do at-least-once delivery and effectively-once business effects differ?
8. Where does a brand-new RocketMQ 5.x consumer group typically begin reading?
9. How does RocketMQ `PushConsumer` report successful processing?
10. Why shouldn't a callback return `SUCCESS` right after launching a background `Future`?
11. Which APIs does RocketMQ `SimpleConsumer` use to process messages?
12. What risk arises if `InvisibleDuration` expires while the worker is still processing?
13. When should `ChangeInvisibleDuration` be called?
14. Do concurrent and ordered retries share the same backoff schedule?
15. What is the usual default Maximum Retry Count for RocketMQ 5.x gRPC `PushConsumer`?
16. Why might gRPC console retry settings leave a Remoting client unaffected?
17. Does RocketMQ 5.x retain dead-letter messages by default?
18. When a message moves to a dead-letter topic, does its broker message ID stay identical?
19. Why shouldn't the DLQ target equal the original topic?
20. When does DLQ retention time begin counting?
21. What metadata should be retained to inspect and replay a DLQ message?
22. Does Kafka ship with a built-in automatic DLQ like RocketMQ?
23. If Kafka publishes to a DLQ topic and crashes before committing the source offset, what happens?
24. Why must Kafka per-partition manual commits record the last contiguous completed offset?
25. How do RabbitMQ `ACK`/`NACK` differ from Kafka offsets?
26. What risk does unbounded `nack(requeue=true)` introduce?
27. What must be configured for a DLX and dead-letter queue to capture rejected messages?
28. What happens in RabbitMQ if a queue has no DLX and a message exceeds its retry limit?
29. Do Message Integration tasks share the same default retry count as RocketMQ consumer groups?
30. Why shouldn't retries act as a rate limiter?
31. Distinguish transient errors from permanent errors.
32. Why shouldn't a business result like "insufficient stock" loop through infinite retries?
33. Why is Redis `SETNX` outside an RDS transaction insufficient for exactly-once guarantees?
34. Why must the inbox record and inventory `UPDATE` share one database transaction?
35. What dual-write problem does the transactional outbox solve?
36. Do RocketMQ transactional messages automatically create a distributed XA transaction across RDS and OSS?
37. What data loss risk comes with resetting offsets to `latest`?
38. Does rewinding offsets to an earlier timestamp undo committed RDS side effects?
39. Why can't offset resets rescue messages whose retention already expired?
40. In RocketMQ 5.x, does an offset reset reposition `WaitingRetry` messages?
41. What prerequisite must be done before resetting a Kafka group's offsets?
42. Does consumer lag = 0 prove `OrderPaid` events processed accurately?
43. Why monitor `ready`, `inflight`, and oldest message age together?
44. What causes a sudden DLQ inflow spike right after deployment?
45. If DLQ retention is OFF, how do you still detect silent message discards via metrics/traces?
46. When must strict ordered handling be kept instead of routing to a retry topic?
47. Why must replay workflows keep a stable business `eventId`?
48. When does scaling consumer instances fail to reduce lag?
49. Why can a retry storm break RDS recovery after an outage?
50. What are the acceptance criteria for the inventory lab?

**Answer hints:** (1–4) Offsets belong per queue/partition, groups track separate checkpoints; Kafka commits the next offset. (5–7) `COMMIT`→crash→redelivery causes duplicates; early ACK→DB fail causes loss; idempotency closes the gap. (8–13) New 5.x groups typically start at `latest`; `PushConsumer` returns `SUCCESS`/`FAILURE`; `SimpleConsumer` uses `receive`/`ack`/invisibility. (14–20) Retries differ by delivery mode and SDK; RocketMQ gRPC defaults to 16; DLQ retention is OFF by default, assigns new IDs, and retention starts on DLQ arrival. (21–29) Keep stable `eventId`/original topic/error class; Kafka requires explicit DLTs; RabbitMQ uses AMQP ACK/NACK/DLX; Message Integration has distinct retry policies. (30–36) Separate transient vs. permanent errors, avoid endless retries, use atomic RDS inbox/outbox TXs; no built-in cross-system XA. (37–41) `latest` skips backlog, rewind creates duplicates, retention bounds recovery, 5.x resets visible messages only, Kafka requires stopped groups. (42–50) Pair metrics with business reconciliation, watch DLQs/ordering/headroom; lab ends at `stock=8`, 1 poison event in DLQ, and 0 duplicate business effects.

## 28. Official Alibaba Cloud Documentation and Self-Check Criteria

Links below were verified at the time of writing (**2026-11-29**). They focus on **ApsaraMQ for RocketMQ 5.x** and related messaging services. Retry policies, DLQs, retention, SDK compatibility, security, and pricing vary by **service tier, region, and protocol version**; confirm on your target instance before production rollouts.

### 28.1. ApsaraMQ for RocketMQ 5.x: Consumers, Offsets, Retries, DLQ

- [Consumer groups](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumer-groups) — group identity, concurrent/ordered modes, retry policy inheritance, and initial settings.
- [Consumer progress management](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumer-progress-management) — MinOffset, MaxOffset, broker-side offsets, initial `latest`, and resets.
- [Consumer types](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumer-types) — gRPC `PushConsumer`, `SimpleConsumer`, `ReceiveMessage`/`AckMessage`, and invisibility.
- [Consumption retries](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumption-retries) — state machine, retry triggers, default 16, step vs. fixed intervals, and SDK differences.
- [Dead-letter messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/dead-letter-messages) — DLQ retain OFF by default, new message IDs, retention, and target limits.
- [Manage consumer groups](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/manage-groups) — Console retry policies, max retries, DLQ retain switch, group lifecycle.
- [ResetConsumeOffset OpenAPI](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/api-rocketmq-2022-08-01-resetconsumeoffset) — Reset to latest/specified time and RAM authorization.
- [Message storage and cleanup](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/message-storage-and-cleanup) — message retention and replay constraints.
- [RocketMQ SDK overview](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/overview-8) — gRPC/Remoting/ONS SDK differences and compatibility.
- [RocketMQ Java SDK samples](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/sample-code) — producer/consumer sample projects and gRPC SDK.

### 28.2. Observability, Security, Quotas, and Billing

- [RocketMQ dashboards](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/dashboards) — `ready`/`inflight`/lag and lag latency by group/topic.
- [RocketMQ monitoring and alerting](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/monitoring-and-alerting) — CloudMonitor metric names, lag, and throttling.
- [RocketMQ message traces](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/message-traces) — delivery/ACK/retry/dead-letter trace metadata.
- [RocketMQ observability](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/observability/) — metrics, traces, and logs.
- [RocketMQ access control](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/security-and-compliance/access-control-overview) — RAM management, ACL client users, and IP whitelists.
- [RocketMQ custom RAM policies](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/security-and-compliance/policies-and-examples) — resource/action least privilege.
- [RocketMQ usage limits](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/product-overview/usage-limits) — TPS, quotas, and 24–720h retention.
- [RocketMQ billing overview](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/product-overview/overview-2) — non-serverless vs. serverless pricing.
- [RocketMQ storage fees](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/product-overview/storage-fees) — GB/duration billing and storage rules.
- [RocketMQ Serverless billing](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/product-overview/serverless-instance-billing-description/) — serverless fee structure by mode.
- [Global Message Replication](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/global-message-backup-1) — cross-region message replication.
- [Consumer progress synchronization](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/consumer-progress-synchronization) — asynchronous offset sync and post-failover duplicates.

### 28.3. Kafka and RabbitMQ

- [ApsaraMQ for Kafka consumer best practices](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/use-cases/best-practices-for-consumers) — manual/auto commits, rebalances, custom retry topics and DLQs.
- [Kafka consumer parameters](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/support/rules-for-configuring-client-parameters) — `enable.auto.commit`, `auto.offset.reset`, and polling behavior.
- [Kafka reset consumer offsets](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/support/how-can-i-manage-consumer-offsets-in-the-console) — stop group before reset and restart position.
- [Kafka pay-as-you-go billing](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/product-overview/pay-as-you-go-billing-rules) — throughput/disk/partitions and idle billing.
- [RabbitMQ dead-letter exchanges](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/developer-reference/dead-letter-exchange) — DLX, DLQ, same-vhost, `x-death`, and dead-letter triggers.
- [RabbitMQ consumption retries](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/developer-reference/message-timeout-and-retry) — timeouts, max delivery attempts, and `x-delivery-limit`.
- [RabbitMQ message TTL](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/developer-reference/message-ttl) — TTL with and without DLX.
- [RabbitMQ FAQ](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/support/rabbitmq-faq) — TTL, retries, prefetch, and service limits.
- [Message Integration retry and DLQ](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/retry-and-dead-letter) — **this is a task-level policy**, not the default consumer group retry policy.

### 28.4. Seven Operational Principles to Remember

1. **ACK/commit only after side effects are durably verified**, never beforehand.
2. **Consumer offsets never prove business data accuracy**; maintain business reconciliation.
3. **At-least-once + idempotent inbox/outbox** is the practical foundation for avoiding duplicate side effects.
4. **Retries must be bounded, error-classified, backed off, and protective of downstream health**; never retry endlessly.
5. **DLQs must be explicitly enabled and tested per product**, keeping stable `eventId`s and clean inspect/replay workflows.
6. **Offset resets are high-risk data operations**; never run them on production groups without business owner approval.
7. **Track lag age, DLQ volume, commit rate, and business outcomes together**—never evaluate pipeline health solely from broker message counts.

**Conclusion:** Building reliable event-driven systems on Alibaba Cloud does not end once producers publish and consumers subscribe. Operators must master **offsets/progress tracking, ACK semantics, retry policies, and dead-letter retention**, then safeguard business correctness through **idempotency, transactional outbox/inbox patterns, observability, replay runbooks, least privilege, and cost planning**. Specifically on ApsaraMQ for RocketMQ 5.x, remember that **dead-letter retention is disabled by default**: if your business needs to inspect failures after retry exhaustion, enable, test, and monitor the DLQ path from day one.
