# Feature Limitations, Resource Costs, and Workloads Unsuitable for RabbitMQ Quorum Queues

## 1. One Question Before Choosing a Quorum Queue

You are designing RabbitMQ for an e-commerce platform. Three kinds of messages exist:

- `OrderPaid`: if lost, orders and payments can diverge; must be durably persisted, replicated, and safely reprocessed.
- `typing-indicator`: thousands of "user is typing" signals every second whose value expires within a few seconds.
- `RPC reply`: each HTTP request wants a temporary reply queue deleted once the request or connection ends.

All three use exchanges, routing keys, queues, publishers, and consumers. Yet **you should not default to quorum queues for all three**. A quorum queue is a replicated, durable Raft queue: a message is safely accepted after log writing and consensus across members, trading off I/O, networking, metadata memory, operations, and queue-feature constraints.

~~~mermaid
flowchart TD
    M["A new message type"] --> CRIT{"Does losing a message<br/>break business correctness?"}
    CRIT -->|"Yes"| REP{"Need replication and<br/>a work-processing queue?"}
    REP -->|"Yes"| QQ["Quorum queue<br/>+ confirms + manual ACK"]
    REP -->|"Need replay/fan-out"| ST["Stream / super stream"]
    CRIT -->|"No"| TEMP{"Very short-lived queue<br/>or exclusive?"}
    TEMP -->|"Yes"| CQ["Temporary classic queue"]
    TEMP -->|"No"| PERF["Benchmark classic/quorum/stream<br/>against real SLA"]
~~~

**There is no single best queue type for every problem.** Quorum queues fit **long-lived, critical work queues**; classic queues and RabbitMQ Streams exist for different semantics and cost profiles. Decisions must stem from reliability targets, latency/throughput, backlog, replay, and topology—never from an urge to "turn on HA for everything."

This lesson belongs to the **Quorum queue** chapter of the asynchronous messaging module with RabbitMQ via Java/Spring AMQP. It connects to exchanges, bindings, routing, publisher confirms, consumer acknowledgements, retries, dead-lettering, flow control, security, and cluster operations.

## 2. Learning Objectives

Upon finishing this lesson, you will be able to:

1. Identify **what quorum queues were built for** and which workloads fit poorly.
2. Distinguish **unsupported features**, **partially supported features**, and **version-gated additions**.
3. Explain durability, exclusivity, server-named queues, consumer exclusivity, and global QoS.
4. Read the message-priority capability table accurately across RabbitMQ 3.13, 4.0–4.2, and 4.3+.
5. Distinguish queue TTL, message TTL, length limits, overflow modes, and dead-letter strategies.
6. Understand Raft leader/follower roles and majority requirements inside publisher confirms.
7. Estimate **replicated payload storage, metadata memory, WAL, network, and disk I/O**.
8. Know why many queues, many members, deep backlogs, and large messages inflate resource cost.
9. Choose between **classic queues, quorum queues, and streams/super streams** by use case.
10. Build Java Client and Spring AMQP examples using confirms, manual ACK, and per-consumer prefetch.
11. Design benchmarks measuring tail latency, throughput, failover, backlog, and cost.
12. Spot bottleneck signals and prepare safe runbooks/migrations.
13. Explain why quorum replication alone does not deliver end-to-end business exactly-once semantics.

> **Principle:** Use quorum when **data safety and HA for a long-lived queue** outweigh replication cost; choose another tool when semantics demand ephemeral queues, ultra-low latency, wide fan-out/replay, or massive backlogs.

## 3. Core Nature: A Quorum Queue Is a Replicated Raft Queue, Not a Classic Queue Plus Three Disks

A quorum queue consists of a **leader** and **followers**. Every member maintains Raft state; continuing consensus-backed writes requires a **majority**.

~~~mermaid
flowchart LR
    P["Publisher"] --> E["Exchange"]
    E --> L["Queue leader<br/>Node A"]
    L <-->|"Raft log"| F1["Follower<br/>Node B"]
    L <-->|"Raft log"| F2["Follower<br/>Node C"]
    L -->|"Publisher confirm<br/>once majority safe"| P
    L --> C["Consumer"]
    C -->|"Manual ACK"| L
~~~

| Operation | Single classic queue | Quorum queue |
| --- | --- | --- |
| Enqueue | Handled on queue node with classic storage | Leader writes and replicates Raft log to commit |
| Durable storage | Can be durable + persistent | Always durable; messages written to disk via quorum storage |
| Node failure | No built-in queue replication in modern classic | Can elect leader/recover while majority remains |
| Majority loss | Not applicable in the same way | Consensus-requiring operations cannot proceed normally |
| Disk/network I/O | One queue node | N members, replicated log over network |
| Temporary/exclusive | Supported | Unsuitable / unsupported |
| Strict message priority | Supported by classic via `x-max-priority` | Version-aware, 32 levels in 4.3+ |

**One leader + two followers equals three members**, not "three followers plus an extra leader." A 5-node RabbitMQ cluster does not mean every quorum queue has five members; default quorum group size is three if the cluster allows.

### 3.1. Majority Depends Only on Queue Members

\[
Q = \left\lfloor \frac{N}{2} \right\rfloor + 1
\]

| N members | Majority Q | Max tolerable loss |
| ---: | ---: | ---: |
| 1 | 1 | 0 |
| 3 | 2 | 1 |
| 5 | 3 | 2 |
| 7 | 4 | 3 |

If two out of N=3 members go down, the broker must not "bypass Raft" to accept writes on the lone surviving member. The data-safety trade-off means **without quorum, queue availability is restricted**. Never promise "absolute HA"; design placement across failure domains and disaster recovery plans.

### 3.2. Replicated Queues Do Not Replace Business Protections

Producers still need publisher confirms; consumers still need manual ACKs after durable business commits; retries require stable event IDs and inbox/idempotency. Brokers can redeliver on lost ACKs or publisher retries after `UNKNOWN` confirms. Quorum queues **never form a single transaction** spanning PostgreSQL, HTTP services, or payment APIs.

## 4. The Trio of Choices: Classic, Quorum, and Stream

| Criterion | Classic queue | Quorum queue | Stream / super stream |
| --- | --- | --- | --- |
| Purpose | General queue, can be ephemeral | Durable replicated **work queue** | Append-only log for replay/fan-out |
| Built-in data replication (RabbitMQ 4.x) | **No**; classic mirroring removed | **Yes** via Raft | **Yes** via stream replication |
| Delete message upon consume? | Yes per ACK/dequeue semantics | Yes per ACK/compaction | **No**, retained per retention policy |
| Re-read from past offset | No | No | **Yes** |
| Temporary exclusive reply queue | Suitable | **No** | No |
| Wide fan-out to many readers | Separate queue per group; duplicates storage | Same, replicated queue per group | **Well-suited** for many independent consumers |
| Millions of retained events long-term | Depends on workload | **Suboptimal** for ultra-deep backlogs | **Usually better suited** |
| Built-in poison handling | Not like quorum | Delivery limit, DLX | Custom retention/consumer offset design |
| Publisher confirms | Yes | Yes, quorum-safe | Per stream protocol/producer confirms |
| Per-queue cost | Lighter when unreplicated | Member/Raft/process/metadata overhead | Log/replica/consumer offset management |

**Note:** "Classic is cheaper" is relative to certain workloads, not a universal benchmark rule. Quorum 4.1+ saw major optimizations and can **outperform classic in throughput on some configs and payload sizes**. Benchmark against your target version and SLA.

### 4.1. No Classic Mirroring Since RabbitMQ 4.0

RabbitMQ 4.0 removed **classic mirrored queues**. Classic 4.x queues are not a shortcut to replicated HA queues. If you need replication plus destructive work-queue consumption, consider quorum. If you need replay and wide fan-out, consider streams.

### 4.2. One RabbitMQ Cluster Can Mix All Three

Within the same system:

~~~text
orders.paid          -> quorum queue (critical long-lived work)
rpc.reply.<client>   -> classic exclusive/auto-delete queue
notifications.audit  -> stream (retention + replay)
typing.temporary     -> classic/ephemeral design
~~~

You need not force the entire module onto one queue type. Each queue holds its own **contract** and operational SLO.

## 5. Feature Matrix as of RabbitMQ 4.4

| Feature | Classic | Quorum | Key note |
| --- | --- | --- | --- |
| Non-durable queue | Yes | **No** | Quorum is always durable |
| Exclusive queue | Yes | **No** | Quorum is never tied to a single connection's lifecycle |
| Server-generated queue name | Yes | **No** | Do not call `queueDeclare("",...)` for quorum |
| Exclusive consumer | Yes | **No** | Quorum uses Single Active Consumer |
| Single Active Consumer | Yes | Yes | `x-single-active-consumer=true` at declaration |
| Consumer priorities | Yes | Yes | Distinct from message priorities |
| Message priorities | Yes | Yes | Strict 0–31 for quorum since RabbitMQ 4.3 |
| Global QoS prefetch | Yes | **No** | Use per-consumer prefetch |
| Message TTL | Yes | Yes | Quorum TTL increases metadata memory |
| Queue TTL (`expires`) | Yes | **Partial** | Redeclare does not extend lease like classic |
| Queue length / bytes | Yes | Yes | `reject-publish-dlx` is unsupported |
| DLX | Yes | Yes | Quorum supports at-least-once strategy with prerequisites |
| Poison-message handling | Not built-in like quorum | Yes | `delivery-limit`, version-aware |
| Native delayed retry | No quorum-style mechanism | Yes since 4.3 | Linear backoff by delivery count |
| Quorum-specific consumer timeout | No quorum-style mechanism | Yes since 4.3 | Do not confuse with client timeouts |
| Replicated membership | No | Yes | Requires quorum and member administration |

This matrix reflects **RabbitMQ 4.4**; do not apply it blindly to 3.13 or 4.0–4.2. In particular, **quorum message priority** changed dramatically across releases (see Section 12).

## 6. Hard Limitations: Durable, Exclusive, Auto-Delete, and Server-Named Queues

Quorum queues are designed for **long-lived queues**, making short client-scoped lifecycle patterns unsuitable.

### 6.1. Quorum Must Be Durable

~~~java
Map<String, Object> args = Map.of("x-queue-type", "quorum");

channel.queueDeclare(
    "orders.critical",
    true,  // durable=true
    false, // exclusive=false
    false, // autoDelete=false
    args
);
~~~

Setting `durable=false` on a quorum queue is invalid: Raft persistence is not built to vanish across broker restarts. If you want an ephemeral queue, choose classic and manage its lifecycle.

### 6.2. Exclusive Queues Are Unsupported

A classic exclusive queue binds its lifespan to one connection. Replicating a Raft group only to delete it when one client disconnects makes no sense. Never use this pattern:

~~~java
Map<String, Object> args = Map.of("x-queue-type", "quorum");
// INTENTIONALLY WRONG in lab: exclusive=true
channel.queueDeclare("lab.bad.exclusive",
    true, true, false, args);
~~~

This is an **anti-example** and must never run against a production broker.

### 6.3. Server-Generated Queue Names Are Unsuitable

~~~java
// Classic queue for RPC reply, server generates name:
String replyTo = channel.queueDeclare().getQueue();

// Never blindly convert this pattern into:
// x-queue-type=quorum + empty queue name.
~~~

Quorum queues do not support server-generated naming the way classic queues do. Never spin up thousands of quorum reply queues per minute.

### 6.4. Auto-Delete and Transient Lifecycles

Quorum queues do not suit auto-delete/transient topologies; declaring a queue with `autoDelete=true` tied to consumer count is poor design. For reply or connection-scoped queues, use classic `exclusive`/`autoDelete`. For durable long-lived results, use **one durable service queue** or stream per contract rather than turning millions of short sessions into quorum queues.

## 7. Consumer Exclusivity Differs from Single Active Consumer

An **exclusive consumer** on a classic queue allows only a single AMQP subscription. Quorum queues **do not support exclusive consumers in the same way**; per RabbitMQ docs, the `exclusive` flag on `basic.consume` is ignored for quorum queues.

**Single Active Consumer (SAC)** allows multiple consumers to register while the broker delivers solely to **one active consumer** at a time, failing over to a standby if the active consumer disconnects.

~~~mermaid
flowchart LR
    QQ["Quorum queue<br/>x-single-active-consumer=true"] --> A["Consumer A<br/>ACTIVE"]
    QQ -.-> B["Consumer B<br/>STANDBY"]
    QQ -.-> C["Consumer C<br/>STANDBY"]
    A -.->|"Disconnected"| B
~~~

Declaration:

~~~java
Map<String, Object> arguments = new HashMap<>();
arguments.put("x-queue-type", "quorum");
arguments.put("x-single-active-consumer", true);
channel.queueDeclare(
    "orders.serial", true, false, false, arguments);
~~~

SAC does **not** equate to "exactly-once" or strict business order when producers publish over multiple channels and consumers retry. Idempotency, version checks, and properly sized `prefetch` remain necessary.

## 8. Global QoS Is Unsupported; Per-Consumer QoS Works

Quorum queues do not support AMQP 0-9-1 **global prefetch**, where a channel imposes a shared cap across all consumers on that channel.

~~~java
// RIGHT: per-consumer prefetch
channel.basicQos(32, false);

// WRONG when consuming a quorum queue on a global-QoS channel:
channel.basicQos(32, true);
~~~

Using `global=true` triggers channel exceptions/closures from RabbitMQ. Never port legacy client helpers setting `global=true` from classic systems onto quorum queues unchecked.

### 8.1. Prefetch Is Not Replica Count

- `prefetch=32`: how many unACKed deliveries a consumer can hold in flight.
- `group-size=3`: how many Raft members the queue maintains.
- `concurrency=8`: how many consumer threads the application spawns.

Three independent settings. Oversized prefetch increases in-flight bytes and crash-redelivery blast radius; tiny prefetch hurts throughput when RTT/handler latency dominates.

### 8.2. Do Not Equate "prefetch=1 Always Safest" with Optimal

`prefetch=1` helps serial workloads or labs, yet on high-throughput quorum queues with network round trips and batching, moderate prefetch is usually more efficient. Benchmark alongside downstream capacity; never turn on `autoAck=true` just to inflate throughput metrics.

## 9. Queue Type Fixed at Declaration: Policies Cannot Upgrade Classic to Quorum

`x-queue-type=quorum` locks **queue type at declaration time**. RabbitMQ policies cannot turn an existing classic queue into quorum.

~~~java
Map<String, Object> args = new HashMap<>();
args.put("x-queue-type", "quorum");
args.put("x-quorum-initial-group-size", 3);
channel.queueDeclare("orders.critical",
    true, false, false, args);
~~~

If `orders.critical` already exists as classic, redeclaring with `x-queue-type=quorum` raises **`PRECONDITION_FAILED`** (property inequivalence), or under relaxed checks leaves the type unchanged. Never interpret a silent redeclare as completed data migration.

Execute a **blue-green queue migration**: provision a newly named quorum queue, add bindings, perform verified dual-publish/handoff, drain the old queue with consumer idempotency, cut over traffic, and keep a rollback plan. Never delete a classic queue holding backlog in production just to clear a type-mismatch error.

## 10. Quorum Queue TTL: Supported, Yet Not Identical to Classic

Quorum queues support **message TTL**, **per-message TTL**, and **queue TTL**, yet you must distinguish them:

| Feature | Meaning | Quorum nuance |
| --- | --- | --- |
| `x-message-ttl` | Lifespan of each queued message | Supported; expired messages can route to DLX |
| `expiration` at publish | Per-message property TTL | Supported |
| `x-expires` / policy `expires` | Deletes queue when unused long enough | **Partially** supported; redeclare does not renew lease |
| `max-length` | Max queued messages allowed | Not a TTL |
| `dead-letter-exchange` | Target on reject/expire/overflow | Must have valid exchange/bindings |

### 10.1. Avoid Equating Message TTL with Queue TTL

~~~text
Message TTL = 10 seconds:
  Event E expires -> E dropped / sent to DLX;
  queue stays intact.

Queue TTL = 10 minutes unused:
  The queue itself gets deleted per policy.
  Does NOT mean queued events "sleep 10 minutes then retry."
~~~

`x-expires` is not a delayed retry mechanism. Quorum queues are **unsuitable** for spawning countless temporary queues just to let TTL clean them up.

### 10.2. Queue TTL Caveat on Redeclare

In RabbitMQ 4.4's feature matrix, queue TTL is **partially** supported because **queue re-declaration does not extend the queue lease** as it does for classic queues. Applications relying on periodic `queueDeclare` calls to keep temporary queues alive will break when switched to quorum.

### 10.3. TTL Also Adds Memory Overhead

Per RabbitMQ quorum queue docs, using **any form of message TTL** adds roughly **16 bytes/message** of metadata overhead atop base index metadata. Multiply by pending message counts and replicated members when sizing memory; never size purely by payload bytes.

## 11. Length Limits and Overflow: Guardrails, Not Hard Transactional Quotas

Quorum queues support `max-length`, `max-length-bytes`, and two overflow modes:

- `drop-head`: drops oldest messages per policy to make room.
- `reject-publish`: tries rejecting new publications once thresholds are reached.

**Does NOT support** `reject-publish-dlx` like classic queues.

### 11.1. `reject-publish` Can Overshoot the Threshold

RabbitMQ rejects new publishes once full, yet messages already in-flight can still commit. So setting:

~~~json
{
  "max-length": 10000,
  "overflow": "reject-publish"
}
~~~

**does not promise** "never holds 10,001 messages." Limits act as guardrails, not strict transaction-wide caps. Hard business quotas require admission controls in application/database layers.

### 11.2. Example Policy for a Critical Quorum Source

~~~bash
rabbitmqctl set_policy qq-orders-capacity \
  '^orders[.]critical[.]' \
  '{"max-length-bytes":1073741824,"overflow":"reject-publish"}' \
  --priority 10 \
  --apply-to quorum_queues
~~~

This example requires target vhost selection and narrow regex scoping. Never copy 1 GiB blindly into production without accounting for payload profiles, replication overhead, retention, and burst expectations.

### 11.3. `drop-head` Can Discard Unprocessed Messages

With `drop-head`, the oldest pending messages get evicted under backlog pressure even before business completion. That directly violates **no lost order/payment events**. Use `reject-publish`, publisher confirms, outbox backpressure, or terminal handling per SLA. Changing overflow policies mutates failure semantics and risks data loss.

### 11.4. Do Not Treat Queue Length as Exact Disk Bytes

Message counts differ from disk bytes due to varying body sizes, headers, WAL, and compaction lag. Likewise, `max-length-bytes` excludes Raft copies, WAL, snapshots, and compaction overhead; monitor real node disk usage, not just policy byte caps.

## 12. Message Priorities: Do Not Claim "Quorum Never Supports Priority" Across All Versions

This behavior changed markedly across RabbitMQ releases.

| RabbitMQ version | Quorum message priorities | Key facts |
| --- | --- | --- |
| **3.13.x and earlier** | **Not supported** | Use classic queues or separate work streams |
| **4.0–4.2** | **Two internal buckets** | Normal `priority 0–4`, high `priority >4`; ~**2 high : 1 normal** dispatch |
| **4.3+** | **32 strict levels (0–31)** | Out-of-range values clamped; quorum default priority is **4** |
| **4.4** | Keeps 4.3 strict model | Does not need `x-max-priority` |

### 12.1. The Two Buckets in 4.0–4.2 Are Not Strict Priorities

~~~text
Messages:
  critical: priority=8
  normal:   priority=2

Quorum 4.2:
  high bucket / normal bucket
  roughly 2 high deliveries : 1 normal delivery
  fairness weighting, not strict 0..31 ordering.
~~~

A classic queue with `x-max-priority=10` cannot be blindly moved to quorum 4.2 expecting 10 strict scheduling tiers.

### 12.2. RabbitMQ 4.3+: Strict 0–31

~~~java
AMQP.BasicProperties props =
    new AMQP.BasicProperties.Builder()
        .priority(20)
        .deliveryMode(2)
        .build();

channel.basicPublish(
    "orders.events",
    "order.critical",
    true,
    props,
    body);
~~~

- Quorum queues on 4.3+ **support the full 0–31 range by default**.
- `x-max-priority` is a classic-queue argument ignored by quorum queues.
- Omitting priority assigns **priority 4** on quorum 4.3+ (unlike default 0 on classic).
- Higher-priority messages dispatch first per queue rules, **however**, messages already prefetched/unacked on consumers are not preempted.
- Returned messages (`reject`/`nack`/`modify`) enter the returns queue in return order, losing original priority positioning on redelivery.
- Using many priority tiers can starve low tiers; never rely on priorities as business version ordering.

### 12.3. Priority Does Not Replace Queue Isolation and Capacity

If "urgent work" cannot tolerate waiting behind millions of normal items, use **a dedicated queue with dedicated consumers** instead of packing mixed priorities into one queue. Even 4.3 strict priority cannot meet latency SLAs if downstream stalls or consumer prefetch is oversized.

## 13. Consumer Priorities, SAC, and Message Priority Are Three Different Mechanisms

| Mechanism | What gets prioritized | Example |
| --- | --- | --- |
| Message priority | Dispatch order among queued messages | `PaymentFailed(priority=20)` ahead of bulk batch |
| Consumer priority | Which consumer receives first when multiple are available | Primary workers ahead of standby workers |
| Single Active Consumer | Only one consumer active at a time | Serial inventory handler with standby failover |

Quorum queues support consumer priorities and SAC. **SAC is not an exclusive consumer**. Declare SAC via `x-single-active-consumer=true` at creation rather than purely via dynamic user policies.

When strict per-aggregate ordering is mandatory, add **version gates or key partitioning** able to survive retries/redeliveries. Never conflate message priority, consumer priority, and Raft leader election into one concept.

## 14. Poison Message Handling: Protects Brokers, Not All Business Bugs

Quorum queues track failed deliveries via `delivery-limit`. Since RabbitMQ **4.0**, the default is **20** unless overridden.

Once exceeded, the broker either:

- Dead-letters to the DLX if configured; or
- **Drops the message** if no valid DLX exists.

~~~mermaid
flowchart LR
    Q["Quorum source"] --> C["Consumer"]
    C -->|"Failed return/requeue"| Q
    Q --> LIMIT{"Exceeds delivery-limit?"}
    LIMIT -->|"No"| C
    LIMIT -->|"Yes"| DLX{"DLX configured?"}
    DLX -->|"Yes"| PK["Parking / DLQ"]
    DLX -->|"No"| DROP["Drop"]
~~~

### 14.1. From 4.3: `basic.nack` Does Not Increment Failed Delivery Count

A consumer calling `basicNack(tag,false,true)` endlessly may **never trip the limit**, because on 4.3+ explicit NACK returns **do not increment `x-delivery-count`**. By contrast, `basicReject(tag,true)` increments the failed counter.

| Action on 4.3+ | Failed count | Consequence |
| --- | --- | --- |
| `basicReject(tag,true)` | Increments | Can hit limit |
| `basicNack(tag,false,true)` | Unchanged by NACK | Can hot-loop forever |
| Connection crash with unacked | Increments | Batch may advance toward limit |
| `basicReject(tag,false)` | Dead-letters immediately | Typically `x-death.reason=rejected` |
| Broker exceeds delivery limit | Terminal DLX/drop | `x-death.reason=delivery_limit` if DLX exists |

**Never treat `delivery-limit` as a cross-publication business retry budget**: if a producer resends the same `eventId` as a fresh broker message, counters reset. Consumers still require inbox/idempotency.

### 14.2. High Prefetch and Batch Crashes

If a consumer prefetches 100 messages and crashes before ACK, all those unacked deliveries get marked failed. Repeated crashes can push **completely valid payloads** over the limit together. Size prefetch to match handler duration and blast radius, not synthetic benchmarks.

## 15. Dead-Lettering: Quorum Sources Do Not Automatically Guarantee At-Least-Once

Quorum queues support DLXs, defaulting to `at-most-once` dead-lettering; internal broker republishes have loss windows when targets go down or bindings fail.

To get **at-least-once DLX**:

- Source is a quorum queue.
- `dead-letter-strategy=at-least-once`.
- `overflow=reject-publish`.
- Valid `dead-letter-exchange` and routing/bindings to target exist.
- Required broker feature flags are enabled (`stream_queue` if required by older clusters).
- Sufficient disk/memory headroom and monitoring exist for pending dead letters.

~~~bash
rabbitmqctl set_policy qq-safe-dlx \
  '^orders[.]critical[.]' \
  '{"dead-letter-strategy":"at-least-once","overflow":"reject-publish","dead-letter-exchange":"orders.dead"}' \
  --priority 10 \
  --apply-to quorum_queues
~~~

This is an **illustrative policy**. If the source keeps default `drop-head`, at-least-once fails to activate. When targets stop confirming, the source retains dead letters—potentially filling up and rejecting new publishes. During internal retries, targets **can receive duplicates**.

### 15.1. The Price of At-Least-Once DLX

The quorum queue leader runs an internal dead-letter consumer defaulting to prefetch **32 messages** per docs, holding message bodies in RAM while awaiting target confirms. Every source queue enabling this adds CPU/memory overhead. Across many queues during a DLQ outage, pending dead letters can become a serious bottleneck.

### 15.2. Strategy Edits Risk Dropping Queued Dead Letters

Switching `at-least-once` back to `at-most-once`, or switching `overflow` back to `drop-head`, can discard unconfirmed dead letters sitting on the source. Never flip policies hastily to "free disk" without data recovery review, approvals, and checking pending counts.

### 15.3. Still Set the Persistent Delivery Mode on Publish

Quorum queues persist messages to disk **regardless of message `delivery_mode`**. Yet when dead-lettered, original delivery modes remain preserved. If a durable classic target queue must survive restarts, publish inbound messages with `deliveryMode=PERSISTENT` from the start. Never expect source quorum persistence to make transient messages durable on classic DLQs.

## 16. Quorum Native Delayed Retry Starting in RabbitMQ 4.3

From 4.3 onward, quorum queues support delayed retries on returned deliveries, preventing immediate hot loops and providing linear backoff. Example policy:

~~~bash
rabbitmqctl set_policy qq-delay \
  '^orders[.]critical[.]' \
  '{"delayed-retry-type":"failed","delayed-retry-min":1000,"delayed-retry-max":30000}' \
  --priority 20 \
  --apply-to quorum_queues
~~~

Options include `disabled`, `all`, `failed`, and `returned`. Delay scales linearly with `delivery-count` between min and max; since **`basic.nack` in 4.3+ does not increment failed count**, do not expect NACKs to stretch `failed`-mode delays.

### 16.1. Not a General Business Scheduler

Native delayed retry handles **returned deliveries**—it cannot replace calendar/workflow schedulers needing exact multi-day execution times, user timezones, cancellation/rescheduling, and business deadlines. Complex scheduling belongs in durable DB schedules / dedicated scheduler jobs.

### 16.2. Custom 5s / 30s / 120s Tiered Retries

If you require **explicit error-dependent tiers** (e.g., 5s→30s→120s), implement that at the application/outbox dispatcher or via vetted TTL+DLX tiers rather than expecting native linear quorum backoff to hit exact non-linear steps.

## 17. Consumer Timeout: Starting in 4.3 Does Not Mean Processing Completed

RabbitMQ 4.3+ enforces consumer delivery timeouts on quorum queues. If a consumer holds an unacknowledged delivery past the timeout, the broker can return the message for redelivery and cancel/close the consumer/channel per AMQP rules.

Key takeaways:

- A slow running callback whose DB transaction is still executing can still time out.
- A redelivery can run concurrently against the previous in-flight work unless properly fenced.
- **Idempotency and compensation** remain vital for external side effects.
- Never size timeouts tighter than handler p99, GC pauses, and downstream SLAs.
- Never view timeouts as "automatic safe ACK."
- Verify exact `consumer-timeout` and `consumer-disconnected-timeout` keys against your broker release and effective policies.

## 18. Supported Features That Should Not Be Abused to "Treat Quorum Like Classic"

Quorum queues still support exchange bindings, manual acknowledgements, message TTL, queue length caps, purge/delete, consumer priorities, Single Active Consumer, and policies.

However:

- **Durable** does not mean suited for churning endless temporary client queues.
- **Priority** does not guarantee SLOs for high-priority items under saturation.
- **Queue TTL** does not create precise delayed-retry timers.
- **DLX** does not guarantee at-least-once delivery automatically.
- **SAC** does not replace transactional ordering or consumer idempotency.
- **Queue length** is not an exact transactional business quota.
- **Raft membership** does not auto-spread across AZs on older versions lacking AZ-aware placement.
- **Publisher confirms** do not guarantee downstream completion.

A quorum queue carries **explicit semantics and costs**, never an inert `ha=true` boolean toggle you can attach anywhere without operational consequences.

## 19. Cost One: Raft Replication Across the Publish and ACK Path

A quorum queue writes messages into replicated logs across members. For N=3, the leader coordinates with one or two followers to reach majority while slower followers catch up asynchronously.

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant L as Queue leader (node A)
    participant F1 as Follower (node B)
    participant F2 as Follower (node C)
    participant C as Consumer
    P->>L: basic.publish(event)
    L->>F1: Replicate Raft entry
    L->>F2: Replicate Raft entry
    F1-->>L: Ack persisted/replicated
    L-->>P: Publisher confirm after majority safe
    L-->>C: Deliver event
    C->>L: basicAck after business commit
    Note over L,F2: ACK/state changes also affect log/storage
~~~

### 19.1. Replication Sends More Than Payload Bytes Once

Compared with a single-node classic queue, quorum queues incur additional:

- Leader-side Raft state-machine execution.
- Follower replication network traffic and disk writes.
- Raft log/WAL/segment persistence across N members.
- Consensus coordination, commit tracking, snapshots, and compaction.
- Failover/catch-up traffic and membership operations.
- Queue metadata/index RAM on all nodes hosting members.

**Do not** fold all of this into a flat myth like "quorum is always 3× slower than classic." Modern RabbitMQ releases optimize batching heavily; real performance hinges on publish batching, payload sizes, ACKs, prefetch, disk fsync/RTT, queue counts, and version.

### 19.2. Publisher Confirms Must Pair with Business Event IDs

Quorum confirm ACKs arrive only once consensus safety holds; lost connections beforehand produce **`UNKNOWN`** outcomes. Retries can create duplicates, requiring stable event IDs and transactional inboxes rather than expecting Raft to deduplicate application retries.

## 20. Cost Two: In-Memory Metadata per Queued Message

Per RabbitMQ 4.4 documentation, **each quorum queue member process** maintains an in-memory index for messages currently in the queue, needing at least roughly **32 bytes of metadata per message**—more when messages are returned or carry TTL.

### 20.1. Coarse Sizing Formula

Let:

- `K` = number of similar quorum queues.
- `N` = members per queue.
- `M` = outstanding/tracked messages per queue.
- `b` = minimum metadata bytes per message/member (**32 B** per docs).
- `t` = per-message TTL overhead (~**16 B** when applied per docs).

Estimate **metadata index RAM alone** across the cluster:

\[
RAM_{\text{index, lower-bound}} \approx K \times N \times M \times b
\]

With TTL:

\[
RAM_{\text{index+TTL}} \gtrsim K \times N \times M \times (b+t)
\]

This excludes Erlang process heaps, WAL memory, buffers, connections, queue-member overhead, returned-message tracking, consumers, OS page cache, and replication state. `\gtrsim` marks this as a **lower-bound estimate**, not a fixed per-version ceiling.

### 20.2. Concrete Numeric Example

Suppose:

~~~text
K = 1,000 quorum queues
N = 3 members/queue
M = 30,000 queued messages/queue

Index minimum:
  1,000 x 3 x 30,000 x 32 B
  = 2,880,000,000 B ~= 2.68 GiB cluster-wide.

If every message has TTL:
  + 1,000 x 3 x 30,000 x 16 B
  = 1,440,000,000 B ~= 1.34 GiB additional.

Estimated index+TTL total >= 4.02 GiB
excluding WAL, per-queue processes, runtime, buffers.
~~~

In practice memory concentrates on nodes holding queue members rather than dividing evenly if placement is skewed.

### 20.3. Why Tiny Payloads Do Not Prevent Metadata Memory Pressure

Quorum indexes track message positions and state even if each body is just 100 bytes. **30,000 tiny pending items** still occupy ~1 MiB of index per member per docs. Workloads holding millions of tiny messages or huge queue counts still exhaust RAM regardless of small payloads.

## 21. Cost Three: Per-Node Shared WAL and Raft Segment Files

Per RabbitMQ quorum docs, **quorum queues on the same node share one WAL** for Raft operations. The WAL writes to disk while keeping a RAM representation; when the WAL crosses its threshold, the broker flushes entries into per-member segment files and frees WAL RAM over time.

~~~mermaid
flowchart LR
    IN["Enqueue / ACK / returns"] --> LEAD["Raft log operation"]
    LEAD --> WAL["Shared WAL per node"]
    WAL --> SEG["Segment files<br/>per queue member"]
    SEG --> COMP["Snapshots + compaction"]
    COMP --> REC["Reclaim obsolete data"]
~~~

### 21.1. Never Multiply 512 MiB WAL by Every Queue

Docs cite `raft.wal_max_size_bytes` **defaulting to 512 MiB** for the **node-level** WAL file—not 512 MiB per quorum queue. Multiplying 512 MiB × 5,000 queues is completely wrong.

Node-level config example:

~~~ini
# rabbitmq.conf, illustrative; benchmark before rollout
raft.wal_max_size_bytes = 64000000
~~~

Tuning WAL size alters flush cadence, disk I/O, and memory profile. Never shrink it arbitrarily just to make RAM dashboards look smaller without load testing.

### 21.2. Memory Headroom Relative to WAL Size

Docs advise provisioning each RabbitMQ node with RAM equal to **at least roughly 3× the effective WAL limit**, and **4× as a good starting point** for high-throughput workloads, plus ample headroom for message metadata, processes, and OS needs.

For a 512 MiB effective WAL limit:

~~~text
3 x 512 MiB = 1536 MiB (WAL-related baseline portion only)
4 x 512 MiB = 2048 MiB (high-throughput starting point)

NEVER conclude a broker only needs 1.5–2 GiB total RAM.
You still need queue indexes, Erlang VM, sockets, management, runtime...
~~~

Never treat these baseline multiples as sufficient total machine RAM limits in production.

## 22. Log Compaction: ACK Does Not Delete Disk Files Instantly

Quorum queues append enqueues, acknowledgements, and state changes to logs. Once a consumer ACKs, data may no longer belong to **live queue state**, yet underlying segment files reclaim space only on the compaction/snapshot schedule.

### 22.1. RabbitMQ 4.3 Compaction Improvements

RabbitMQ 4.3 (Ra v3) added disk reclamation capabilities even when:

- ACKs arrive **out of order**.
- A few messages stay unacked for a long time.
- Delayed-retry messages remain queued.
- Consumers ACK at differing speeds.

Docs describe minor compaction deleting dead segments and periodic major compaction copying surviving live entries out of sparse segments before freeing old ones.

### 22.2. Pre-4.3: One Long-Held Unacked Delivery Could Bloat Disk

In earlier releases, one lingering unacked message pinned old log tails, blocking truncation and spiking disk consumption. Saying "quorum always requires strictly ordered ACKs or disk balloons forever" **no longer holds on 4.3+**, yet slow ACKs, huge bodies, and major compactions still produce write amplification and demand disk headroom.

### 22.3. Why Maintain Disk Headroom During Cleanup?

During major compaction, the broker must copy surviving entries before deleting old segments. Disk usage does not shrink instantaneously upon ACK, and hitting full disk triggers alarms blocking all publishers. Never alter retention or kill consumers destructively mid-compaction.

## 23. Disk Sizing: Never Just Multiply Body Size × Replicas

A **logical payload copies** calculation:

\[
D_{\text{payload copies}} = K \times M \times S \times N
\]

With:

- `K=200 queues`,
- `M=50,000 messages/queue`,
- `S=2 KiB/message`,
- `N=3 replicas`,

yields:

~~~text
200 x 50,000 x 2 KiB x 3
= 60,000,000 KiB
~= 57.2 GiB logical payload copies
~~~

Plus additionally:

- WAL and replicated segment metadata/logs.
- Raft snapshots and temporary compaction headroom.
- Queue metadata/indexes, headers, TTL/death history.
- In-flight publisher buffers and pending confirms.
- DLQ / pending dead-letter storage.
- Disk margin for follower catch-up and rolling upgrades.
- Filesystem/OS overhead and backup/retention snapshots.

**Never** treat 57.2 GiB as total required disk. That represents bare **body copies** under simplified assumptions; actual usage hinges on storage format, churn, and compaction cadence.

### 23.1. Do Not Overlook Non-Leader Disk Pressure

All N=3 members write disk on their respective host nodes. Placement skew can exhaust disk on one node long before peers fill. Track free disk, member counts, queue hotness, and Raft logs per node.

### 23.2. Queue Length Limits Do Not Bound Replicated Storage Overhead

`max-length-bytes` caps logical queue backlog per policy, excluding multiplied Raft copies, WAL, snapshots, and compaction workspace. Setting a 10 GiB queue limit never guarantees the cluster only burns 10 GiB of disk for that queue's replicated state.

## 24. Network Replication and Cross-AZ Cost

Messages flow to the leader and replicate to followers. For N=3 spanning three AZs, replication crosses AZ boundaries continuously.

### 24.1. Estimating Logical Data Traffic

At `500 messages/s`, `128 KiB` body, N=3 queue:

~~~text
Payload ingress into queue leader:
  500 x 128 KiB/s ~= 62.5 MiB/s.

Replicate to 2 followers:
  ~= 125 MiB/s outbound payload traffic from leader,
  excluding Raft metadata, ACKs, retransmits, framing.

Corresponding logical payload writes across 3 members:
  >= 187.5 MiB/s group-wide logical payload writes
  (not raw hardware IOPS/disk throughput).
~~~

Cloud providers often bill **cross-AZ egress**; add client ingress, follower catch-up, snapshots, and retries. For large payloads, storing objects in **blob/object storage + small pointer messages** is far cheaper than replicating multi-MiB bodies inside Raft.

### 24.2. Trade-Off: Cutting RTT by Packing Replicas in One AZ Violates HA SLAs

Co-locating followers with the leader in one AZ lowers RTT at the cost of destroying AZ fault tolerance. Where SLAs mandate surviving an AZ loss, place members across independent failure domains and benchmark p95/p99 confirms including failover.

### 24.3. Inter-Region WAN Differs from Intra-Region Cross-AZ

Quorum Raft relies on steady communication and majority reachability. Stretching one cluster across WAN regions with high RTT/jitter/packet loss amplifies latency, elections, and partitions. For multi-region DR, consider **independent clusters + Federation/Shovel/outbox/reconciliation** rather than stretching Raft groups across continents.

## 25. CPU, Erlang Processes, File Descriptors, and "Per-Queue" Costs

Each quorum queue maintains processes, metadata, and replication state on every member node. Raising queue counts drives up:

- Raft member processes and BEAM scheduler overhead.
- Metadata indexes and queue state memory.
- Background timers, housekeeping, snapshots, and compaction.
- Management/metrics cardinality and operational toil.
- Blast radius if one node hosts excessive leaders/members.
- Open file handles and network flows depending on setup/OS.
- Duration of rolling upgrades, leader rebalancing, and membership checks.

### 25.1. What Do RabbitMQ Docs Say About Quorum Queue Counts?

There is no **hard limit of 5,000 queues**. Yet if a workload exceeds **roughly 5,000 quorum queues**, RabbitMQ advises **reviewing topology** and evaluating classic queues or streams for suitable subsets. Treat 5,000 as an **architecture review trigger**, not a hard error on queue #5001.

### 25.2. Queue-per-User or Queue-per-Tenant Is an Architectural Decision

Suppose a chat app has 100,000 users, each creating a quorum queue for typing indicators. At group size=3, that demands **300,000 logical Raft members**—an operational nightmare rather than "cheap HA."

Better alternatives:

- Ephemeral classic queues for session-scoped replies.
- Shared queues partitioned by tenant/shard using routing keys.
- Streams / super streams where many subscribers need replay.
- Clean connection/channel reuse instead of queue-per-request.
- App-level throttling, deduplication, and coalescing for transient signals.

Never dump every tenant blindly into one giant queue either—weigh isolation, noisy neighbors, ordering, and retry budgets.

## 26. Massive Backlogs: 5 Million Messages Is a Design Review Threshold, Not a Hard Cap

RabbitMQ docs single out **very long queue backlogs (~5M+ messages)** as workloads where quorum queues fit poorly and streams often excel.

### 26.1. Why Do Deep Backlogs Inflate Cost?

- Linearly growing minimum metadata index per message per member.
- Growing replicated payload/log disk footprint.
- Rising compaction/snapshot and retention I/O overhead.
- Prolonged consumer drain times and tail latency.
- Added metadata overhead for dead-lettering, TTL, and retries.
- Massive network/disk bursts during post-outage follower catch-up.

Five million tiny messages carry smaller payload bytes than hundreds of thousands of 1 MiB messages, yet **both break clusters differently** via index RAM or disk exhaustion. Never plan capacity by message count alone.

### 26.2. When Are Streams a Better Fit?

When workloads must retain tens of millions of events for days, re-read from offsets, serve independent consumer groups, and age out by size/time, **RabbitMQ Streams** are built specifically for append-only replay—though still carrying their own disk/replica/offset costs and different consumer semantics.

### 26.3. What If Business Requires a Quorum Work Queue During Long Outages?

Enforce ingress limits, outbox/producer backpressure, sensible `max-length` caps, consumer scaling within downstream limits, and DLQ/parking queues. **Never blindly switch work queues to streams** if workflows depend on selective ACK, destructive consumption, and DLX routing.

## 27. Large Messages: Costs Multiply Across Replicated Writes

A 4 MiB message replicated across three members consumes **at least three logical payload copies** plus Raft log/compaction overhead, cross-AZ bandwidth, and consumer buffer allocations.

### 27.1. Never Assume "Quorum Writes to Disk So Large Bodies Skip RAM"

Even when messages reside primarily on disk, publisher sockets, WAL, replication chunks, consumer prefetch buffers, and internal DLX workers all buffer and copy bytes in RAM. Huge bodies spike p99 confirm latency and trigger memory alarms.

### 27.2. Pointer-Message Pattern

~~~json
{
  "eventId": "evt-839",
  "eventType": "DocumentUploaded",
  "schemaVersion": 2,
  "blobKey": "documents/2026/11/file-839",
  "checksumSha256": "sha256-hex",
  "sizeBytes": 4194304
}
~~~

Instead of pushing 4 MiB through RabbitMQ, upload the blob to durable object storage first and publish a **pointer + checksum + event ID**. Consumers fetch via access-controlled reads; **never delete blobs until every required subscriber completes**.

### 27.3. Pointers Shift Storage Cost Without Eliminating Consistency

Publishing a pointer before object upload commits creates dangling references; uploading blobs without publishing leaves orphan objects. Pair transactional outboxes with lifecycle reconciliation rather than assuming replacing bytes with URLs solves dual-write problems.

## 28. Composite Cost Model for a Workload

Rough order-of-magnitude model:

\[
Cost \approx C_{\text{disk}}(K,M,S,N,\text{retention})
+ C_{\text{RAM}}(K,M,N,\text{TTL, WAL})
+ C_{\text{network}}(\lambda,S,N,\text{zones})
+ C_{\text{CPU}}(\lambda,\text{ACKs, retries, queues})
+ C_{\text{operations}}
\]

Where:

- `K`: queue count.
- `M`: average/peak pending messages.
- `S`: average/p99 body bytes.
- `N`: members per queue.
- `\lambda`: arrival rate (messages/s).
- Zones: placement/RTT/egress billing.
- Retention: DLQ/snapshot/compaction/catch-up margin.

### 28.1. Minimum Capacity Discovery Table

| Question | Figures to collect | Consequence if ignored |
| --- | --- | --- |
| Peak publish TPS? | p95/p99 per queue and aggregate | Leader CPU / I/O saturation |
| Body size? | Median/p95/p99/max bytes | Unexpected disk/network spikes |
| Queue count? | Per vhost/team/tenant | Process/member scaling bottlenecks |
| Replication factor? | 1, 3, or 5 members | Mismatched fault safety vs. cost |
| Peak backlog age/count? | Outage/backpressure windows | Memory/disk alarms |
| Consumer ACK pattern? | Prefetch, handler p99, batching | Redelivery/compaction bloat |
| DLX strategy? | At-most vs. at-least-once | Unbounded pending DLX pressure |
| Retry patterns? | Reject/nack/retry rates | Hot loops and poison bloat |
| Failure model? | 1 node, 1 AZ, or 2 nodes | Broken replica placement |
| Network? | Cross-AZ p99 RTT, loss, billing | High confirm latency and bills |
| WAL/compaction? | Effective WAL size, reclaim lag | RAM/disk exhaustion |
| Tenant isolation? | Group/queue counts | Queue explosion |
| Replay needs? | Offset/retention policies | Wrong queue type chosen |

### 28.2. No Fixed "quorum/classic = 3" Cost Ratio

N=3 means **three members**, not a flat 3× multiplier on every resource. Actual CPU, disk, and network vary by version, batching, segment compaction, body sizes, and follower catch-up. Quorum 4.1+ improved performance dramatically—only realistic workload benchmarks reveal true price/performance.

## 29. Unsuitable: Request-Scoped RPC Reply Queues

RPC clients frequently declare temporary reply destinations keyed by `correlationId`:

~~~java
// Classic queue, server-named and tied to connection:
String replyQueue = channel.queueDeclare().getQueue();

AMQP.BasicProperties requestProps =
    new AMQP.BasicProperties.Builder()
        .replyTo(replyQueue)
        .correlationId("req-123")
        .build();
~~~

Quorum queues fail here: they forbid server-named/exclusive queues, and spinning up a Raft consensus group for a 2-second reply wastes massive overhead.

### 29.1. Alternative: Reused Classic Reply Queue

Keep one classic reply queue per client instance across requests, routing replies by correlation ID instead of declaring a queue **per** request.

### 29.2. Alternative: Direct Reply-To

RabbitMQ's pseudo-queue `amq.rabbitmq.reply-to` returns responses **without creating real queues**:

~~~text
Request:
  reply-to = amq.rabbitmq.reply-to
  correlation-id = req-123

Responder:
  publishes to the broker-rewritten opaque reply-to address.

Requester:
  receives reply over the same connection/channel.
~~~

**Trade-off:** Direct Reply-To is **at-most-once** without durable buffering. Replies drop if the requester disconnects; callers need timeouts, command retries, and idempotency. If unlosable replies are required, build durable reply queues or async workflows.

### 29.3. The Request Side Can Still Use Quorum

~~~text
RPC request -> quorum orders.command (critical work)
RPC reply   -> classic / Direct Reply-To (transient)
~~~

Both halves of an RPC pattern need not share the same queue type.

## 30. Unsuitable: Typing Indicators, Online Presence, and Ephemeral State Updates

`user-typing`, `presence-online`, or transient telemetry:

- Expire in value within seconds.
- Arrive frequently with tiny payloads.
- Safely coalesce or drop stale states.
- Care only about the latest snapshot, not historical audit logs.
- Value freshness/latency far over replicated disk durability.

Running Raft consensus for every keystroke indicator brings poor ROI. Evaluate classic ephemeral queues, pub/sub, streams, or caches matching consumer SLAs.

**Distinguish domains carefully:** live UI stock tickers differ totally from auditable trade execution/settlement events despite both living in "finance."

## 31. Unsuitable: Large Fan-Out Across Thousands of Consumer Groups

When one exchange routes every event to thousands of distinct queues, each queue buffers its own copy:

~~~text
Exchange "events"
  -> billing.queue
  -> inventory.queue
  -> analytics.queue
  -> audit.queue
  -> ... 1,000 subscriber queues
~~~

With N=3 per quorum queue, fanning one event to 1,000 queues requires **3,000 logical replicated copies**. That fan-out amplification explodes cost.

### 31.1. Streams for Many Independent Readers

~~~mermaid
flowchart LR
    P["Publisher"] --> S["Stream: append-only<br/>replicated log"]
    S --> A["Audit<br/>offset 100"]
    S --> B["Analytics<br/>offset 20"]
    S --> C["Search indexer<br/>offset 300"]
    S --> D["Replay tool<br/>offset 0"]
~~~

A single RabbitMQ Stream lets independent consumers read one shared replicated log at separate offsets instead of maintaining separate Raft groups per group—requiring explicit offset, retention, consumer API, and business deduplication handling.

### 31.2. Small Fan-Outs Still Fit Quorum Well

If an event fans out solely to Billing, Inventory, and Email, where each runs critical ACKed work, a topic exchange feeding three quorum queues makes complete sense. Streams do not automatically outperform work queues for small fan-outs.

## 32. Unsuitable: Offset-Based or Timestamp-Based Replay

Quorum queues use **destructive consumption**: ACKed messages are retired from live queue state. You cannot ask a quorum queue to "replay from offset=1000 three days ago."

When needs include:

- Rebuilding search indexes from full event history.
- Audited replay across past time windows.
- Multiple independent consumer groups.
- Multi-day / size-based retention.
- Re-reading already consumed records.

**RabbitMQ Streams / super streams** fit far better.

**DLQs are not event archives:** DLQs retain rejected/expired failures, not a replayable log of all succeeded events.

### 32.1. Hybrid Architecture

~~~text
Retained event stream
  +-> work adapter -> quorum work queue
  +-> analytics consumer
  +-> audit consumer
~~~

Adapters must manage offsets, publisher confirms, retries, and idempotency; bridging streams to queues is **not automatically atomic**.

## 33. Unsuitable: Ultra-Low Latency at All Costs

Raft consensus writes to disk and replicates to majority, adding RTT/fsync work per **single-message** commit relative to non-replicated in-memory paths. While 4.1+ achieves strong throughput, workloads willing to drop transient packets for **minimal latency** should benchmark classic/ephemeral setups.

| Metric | Real question |
| --- | --- |
| Publisher confirm p50/p95/p99 | With N=3 across AZs, how fast do ACKs return? |
| Queueing delay | Enqueue to delivery time? |
| Business latency | Request to DB COMMIT time? |
| Failover time | After leader death, how long until clients recover? |
| Sustained throughput | How long can target msg/s and MiB/s hold? |
| Tail under stress | What happens to p99 during compaction/catch-up/partitions? |

Never benchmark unconfirmed `basicPublish` loops and claim durable parity. Compare classic and quorum under identical publisher-confirm and manual-ACK contracts.

## 34. Unsuitable: High Queue Churn, Queue-per-Request, or Queue-per-WebSocket

If 10,000 clients constantly create and delete per-client quorum queues, the cluster suffers Raft group creation/teardown churn, WAL/metadata bloat, and metrics explosion. RabbitMQ docs explicitly warn against quorum queues for **temporary/high-churn topologies**.

Alternatives:

- `Direct Reply-To` or reused classic queues for replies.
- Classic server-named exclusive queues for transient session buffers when truly needed.
- Shared queues partitioned by tenant/service with routing keys.
- Streams for broadcasts/replay.
- In-memory state caches/pubsub for ephemeral presence.

**Queue-per-tenant is not always wrong:** 20 enterprise tenants needing strict SLA isolation on long-lived quorum work queues is completely different from 100,000 ephemeral users.

## 35. Unsuitable: Unbounded Backlogs Used as Storage Archives

Ten million unACKed messages sitting for days usually indicate:

- Slow downstream lacking backpressure.
- Using a work queue as an event archive.
- Messages past business validity deadlines.
- Poison/retry storms bloating queue depth.
- Missing disk/metadata capacity controls.

Quorum queues optimize durable work queues, not multi-week historical logs. Streams handle deep retention/offsets cleanly while still requiring lag and retention governance.

## 36. Unsuitable: Multi-Day Custom Reminder Schedules

For example, "notify each user at 09:00 local time 14 days from now, supporting edits or cancellations." Native 4.3 delayed retries delay **returned deliveries** linearly by count—they are **not** a calendar/scheduling DB supporting arbitrary future timestamps or cancellations.

Proper design:

~~~text
Durable schedule table (eventId, dueAt, timezone, status)
  -> scheduler claims due rows
  -> transactional outbox
  -> quorum work queue for safe dispatch
~~~

Never spawn one quorum queue per reminder using arbitrary TTLs or `x-expires`.

## 37. Strict Per-Aggregate Ordering Still Needs Business Version Guards

A Raft log never enforces database commit ordering across concurrent consumers, redeliveries, retry tiers, or message priorities.

~~~text
OrderCreated(orderId=O1, version=1)
OrderCancelled(orderId=O1, version=2)

Version 1 retries slowly; version 2 lands on another consumer.
Without a version gate: state ends up corrupted.
~~~

Pair aggregate version checks, key-based partitioning, per-key serialization, or durable deferred state. SAC / `prefetch=1` helps select cases yet never replaces DB version guards and idempotency.

## 38. Cross-Region Disaster Recovery Should Not Rely on One Stretched Raft Group

Quorum queues demand steady inter-node reachability to maintain majority. Stretching members across high-RTT/lossy WAN links cuts off minority regions during partitions. Never infer region-wide RPO=0/RTO=0 solely from replica counts.

- Multi-AZ within one region: quorum/stream replication + failure-domain placement.
- Multi-region: independent clusters, Federation/Shovel, durable outbox, and reconciliation.
- Business DR: explicit source of truth, replay, deduplication, and RPO/RTO contracts.

Asynchronous Federation/Shovel forwarding carries different guarantees than synchronous Raft consensus.

## 39. Queue-Type Selection Matrix by Scenario

| Requirement | First option to evaluate | Why |
| --- | --- | --- |
| Unlosable `OrderPaid` events | **Quorum** | Critical long-lived work |
| Payment commands | **Quorum + outbox/inbox** | Safety + external idempotency |
| Reliable inventory work | **Quorum** | ACK/retry/DLQ |
| Short retryable RPC reply | **Direct Reply-To** | Zero queue churn, at-most-once suffices |
| RPC reply surviving disconnects | **Durable reply queue** | Direct Reply-To drops across disconnects |
| Exclusive temporary queue | **Classic** | Unsupported by quorum |
| User typing state | **Classic/ephemeral pubsub** | Freshness beats durability |
| Replayable telemetry | **Stream** | Retention/offsets |
| 7-day audit trail | **Stream / event store** | Historical re-reads |
| Fan-out to dozens of groups | **Stream** | Shared replicated log |
| Fan-out to three critical services | **Topic + quorum queues** | Few queues, ACKed work |
| 10M-message historical backlog | **Stream** | Quorum suboptimal at ultra depth |
| High-frequency UI tickers | **Stream/cache/pubsub** | Freshness SLA |
| Trade execution | **Quorum/stream per contract** | Explicit safety/history needs |
| 100K ephemeral per-user queues | **Shared queues / Direct Reply-To** | Prevents queue explosion |
| 10 MiB binary payloads | **Blob store + pointer** | Avoids 3× binary replication overhead |
| Multi-day reminders | **DB scheduler + outbox** | Supports dueAt, edits, cancels |
| Priority 0–31 | **Quorum 4.3+ or classic** | Version and prefetch caveats apply |
| Cross-region DR | **Multi-cluster strategy** | WAN Raft stretching fits poorly |
| Exactly-once business effect | **Idempotency/inbox/outbox** | No queue type guarantees it alone |

### 39.1. Mixing Queue Types Within One System

~~~text
orders.critical -> quorum
rpc.reply       -> classic or Direct Reply-To
notifications   -> stream
typing          -> ephemeral pubsub
~~~

Separating queues **by data contract and SLA** within one RabbitMQ cluster is sound architecture, not inconsistency.

## 40. Decision Tree

~~~mermaid
flowchart TD
    A["Does the message need a broker queue?"] --> B{"Need historical replay<br/>after consumption?"}
    B -->|"Yes"| S["Stream / Super Stream"]
    B -->|"No"| C{"Temporary/exclusive<br/>or high queue churn?"}
    C -->|"Yes"| CL["Classic / Direct Reply-To"]
    C -->|"No"| D{"Does loss break data,<br/>needing replicated HA?"}
    D -->|"Yes"| Q["Quorum Queue"]
    D -->|"No"| E["Classic / ephemeral design"]
    Q --> F{"Many queues / huge backlog<br/>wide fan-out?"}
    F -->|"Yes"| R["Review topology/stream/<br/>partitioning/backpressure"]
    F -->|"No"| P["Benchmark end-to-end<br/>workload and failover"]
~~~

### 40.1. Six Questions Before Picking Quorum

1. Does this event truly require durable replicated acceptance?
2. Is the queue long-lived, or constantly created and deleted?
3. Is consumption ACKed task work or offset-based replay?
4. What is peak **queues × members × backlog**?
5. What are p99 body sizes, cross-AZ RTT, confirm p99, and disk budgets?
6. Are publisher confirms, manual ACKs, DLQs, and outbox/inbox operated properly?

Until answered, merely setting `x-queue-type=quorum` leaves your reliability design incomplete.

## 41. Designing Honest Benchmarks: Compare Business Guarantees, Not Unconfirmed Loops

Flawed benchmarks loop `basicPublish` without waiting for confirms or consume with `autoAck=true`, declaring classic faster/slower than quorum while **failing to measure equal reliability guarantees**.

### 41.1. Minimum Test Specification

| Category | Settings / metrics to capture |
| --- | --- |
| Broker version | RabbitMQ 4.2 / 4.3 / 4.4; Erlang/OS/storage |
| Cluster | Node count, AZ layout, N=3/5 members |
| Queue types | Classic durable, quorum N=3, and stream where relevant |
| Payload | p50/p95/p99/max sizes, JSON/binary, headers |
| Producer | Connections/channels, confirms enabled, batching/in-flight |
| Consumer | Manual ACK, prefetch, concurrency, handler latency |
| Workload | Publish TPS, peak bursts, steady rate, backlog depth |
| Disk | SSD/HDD specs, IOPS, bandwidth, p99 fsync, free headroom |
| Network | Client-to-node RTT, cross-AZ p99 RTT, packet loss |
| Retry/DLX | Delivery limit, DLX strategy, presence of returned messages |
| Test duration | Warm-up, steady state, stress, cool-down/compaction |
| Failure injection | Leader crash, follower stop, blocked connection, consumer restart |

**Without equal reliability semantics, never claim "quorum is overpriced for doing the same job."** If classic lacks replication while quorum survives a node death, they implement different failure models.

### 41.2. Test Across Operating Regimes

1. **Idle/light load:** baseline publisher-confirm latency without backlog.
2. **Steady throughput:** 50%, 70%, 90% of target capacity.
3. **Bursts:** short spikes under bounded prefetch/in-flight limits.
4. **Consumer pause:** controlled backlog buildup watching RAM, disk, and WAL.
5. **Drain recovery:** resume consumers and track drain time plus compaction lag.
6. **Single-member failure:** N=3 → 2/3, leader election, and client reconnects.
7. **DLX target outage:** measure pending dead letters under at-least-once.
8. **Mixed priorities:** on 4.3+, verify per-priority latency and starvation margins.

### 41.3. Metrics Mattering More Than Averages

- Publisher confirm p50/p95/**p99**, NACK/`UNKNOWN`.
- Queueing age p95/p99 and oldest item age.
- Business handler commit latency.
- Sustained messages/s **and** payload MiB/s.
- Per-node/per-member RAM, effective WAL size, GC pressure.
- Disk write throughput/IOPS, free headroom, segment count.
- Cross-AZ egress and RTT.
- Raft leader elections and follower lag.
- DLQ pending count and dead-letter handoff latency.
- Recovery duration and duplicate delivery rates.

### 41.4. Benchmarks Without Failure Tests Are Incomplete

A quorum queue showing 10 ms p99 in steady state yet stalling 30 seconds after losing one follower cannot be signed off from happy-path p50 numbers. Record p95/p99 **before, during, and after failover** alongside `UNKNOWN` outcomes.

## 42. Java Client Lab: Comparing Classic Durable vs. Quorum Under Identical Confirm/ACK Contracts

The program below is a **bounded smoke lab**, not a production throughput benchmark. It declares two UUID-suffixed queues—one classic durable, one quorum durable (`group size=3`)—publishes **20 persistent messages** per queue waiting for individual confirms, and consumes via manual ACK.

Prerequisites: Java 11+, `com.rabbitmq:amqp-client`, and a lab RabbitMQ cluster with **at least 3 healthy nodes** for 3-member quorum. Never run on shared production brokers; pass credentials via environment variables.

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public final class QueueTypeSafetySmokeLab {

    private static final int COUNT = 20;

    public static void main(String[] args) throws Exception {
        String user = System.getenv("RABBITMQ_USER");
        String pass = System.getenv("RABBITMQ_PASSWORD");

        if (user == null || pass == null) {
            throw new IllegalStateException(
                "Set RABBITMQ_USER and RABBITMQ_PASSWORD");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(System.getenv()
            .getOrDefault("RABBITMQ_HOST", "localhost"));
        factory.setPort(5672);
        factory.setUsername(user);
        factory.setPassword(pass);
        factory.setVirtualHost(System.getenv()
            .getOrDefault("RABBITMQ_VHOST", "/"));

        try (Connection connection =
                 factory.newConnection("type-safety-smoke-lab")) {
            runCase(connection, "classic");
            runCase(connection, "quorum");
        }
    }

    private static void runCase(
            Connection connection, String type) throws Exception {

        String name = "lab.queue-cost." + type + "."
            + UUID.randomUUID().toString().replace("-", "");

        try (Channel channel = connection.createChannel()) {
            Map<String, Object> args = null;

            if ("quorum".equals(type)) {
                args = new HashMap<>();
                args.put("x-queue-type", "quorum");
                args.put("x-quorum-initial-group-size", 3);
            }

            channel.queueDeclare(
                name, true, false, false, args);
            channel.confirmSelect();

            // basicGet is pull; prefetch has no role here.
            // With push basicConsume, set per-consumer QoS.

            AtomicBoolean returned = new AtomicBoolean(false);
            channel.addReturnListener(message -> {
                returned.set(true);
                System.err.println("Unexpected return for " + name);
            });

            List<Long> latenciesNs = new ArrayList<>();

            for (int i = 0; i < COUNT; i++) {
                String eventId = UUID.randomUUID().toString();
                byte[] body = ("event:" + eventId)
                    .getBytes(StandardCharsets.UTF_8);

                AMQP.BasicProperties props =
                    new AMQP.BasicProperties.Builder()
                        .messageId(eventId)
                        .deliveryMode(2)
                        .contentType("text/plain")
                        .build();

                long started = System.nanoTime();
                channel.basicPublish(
                    "", name, true, props, body);

                // Confirm means broker accepted; not business ACK.
                channel.waitForConfirmsOrDie(10_000L);

                latenciesNs.add(
                    System.nanoTime() - started);
            }

            if (returned.get()) {
                throw new IllegalStateException(
                    "Publication unexpectedly returned");
            }

            int consumed = 0;
            long deadline = System.nanoTime()
                + TimeUnit.SECONDS.toNanos(15);

            while (consumed < COUNT
                    && System.nanoTime() < deadline) {
                GetResponse msg = channel.basicGet(name, false);

                if (msg == null) {
                    Thread.sleep(20);
                    continue;
                }

                if (msg.getBody().length == 0
                        || msg.getProps().getMessageId() == null) {
                    throw new IllegalStateException(
                        "Invalid delivered message");
                }

                // Demo: business handler checks message.
                // Production ACKs strictly after DB commit/idempotency.
                channel.basicAck(
                    msg.getEnvelope().getDeliveryTag(), false);
                consumed++;
            }

            if (consumed != COUNT) {
                throw new IllegalStateException(
                    type + ": only consumed " + consumed);
            }

            Collections.sort(latenciesNs);
            long p50 = latenciesNs.get(COUNT / 2);
            long p95 = latenciesNs.get(
                (int) Math.ceil(COUNT * 0.95) - 1);

            System.out.println(
                type + " count=" + COUNT
                + " confirm p50 ms=" + p50 / 1_000_000.0
                + " p95 ms=" + p95 / 1_000_000.0);

            // Delete only the UUID lab queue created here,
            // strictly after all COUNT messages are ACKed.
            channel.queueDelete(name);
        }
    }
}
~~~

### 42.1. What Does This Lab Prove?

- Both queue types declare cleanly per their semantics.
- Persistent publishing + confirms + manual consumer ACKs execute end to end.
- All 20 deliveries settle cleanly.
- Captures a small **sample** of confirm latency inside the lab environment.

### 42.2. What Does This Lab NOT Prove?

- Zero statistical p95/p99 rigor across just 20 samples.
- No sustained throughput data because **awaiting confirm per message** serializes the pipeline.
- Does not verify quorum members span three AZs—run `quorum_status` for that.
- Does not prove failover survival without stopping followers/leaders on a disposable cluster.
- Does not verify multi-subscriber routing beyond the default exchange to one queue.
- Omits business DB commits and inboxes; validation only demonstrates ACK boundaries.

### 42.3. Scaling Into a Real Benchmark

Use a workload generator with bounded async confirms, multi-minute warmups, extended steady-state runs, p99 latency histograms, disk/network telemetry, and controlled fault injection. Never set `COUNT` to millions on a laptop or shared cluster claiming it is a controlled benchmark.

## 43. Negative Lab Cases: Safely Verifying Feature Limits

Most constraints can be checked using **a single UUID queue inside a disposable vhost** rather than spawning thousands of queues:

| Test | Action | Expected behavior |
| --- | --- | --- |
| `durable=false` | Declare `x-queue-type=quorum` with `durable=false` | Broker rejects declaration |
| `exclusive=true` | Declare quorum with `exclusive=true` | Broker rejects |
| Global QoS | Set `basicQos(5,true)` then consume quorum | Channel exception/error |
| Per-consumer QoS | `basicQos(5,false)` | Consumes cleanly within limit |
| Server-named | Declare quorum with `""` | Rejected unlike classic |
| `reject-publish-dlx` | Test on disposable queue | Unsupported |
| `x-max-priority` | Set on quorum 4.3+ | Does not cap 0–31 range |
| Priority 4.2 | Publish normal and high | Two buckets ~2:1, not 32 tiers |
| Priority 4.3+ | Publish priorities 1, 10, 20 | Strict dispatch subject to prefetch |
| Queue TTL | Declare `x-expires` and redeclare | Lease caveat differs from classic |
| Consumer exclusive | `basicConsume(...exclusive=true...)` | Does not enforce classic exclusivity |
| SAC | Declare `x-single-active-consumer=true` | One active consumer; standby takes over |

**Never reuse a channel after `PRECONDITION_FAILED`.** Open a **fresh channel** for each negative test. Never touch someone else's queues; clean up only exact lab UUIDs.

## 44. Spring AMQP: Properly Configured Long-Lived Quorum Queue

Spring Boot with `spring-boot-starter-amqp`, Java 17+:

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class DurableOrdersTopology {

    @Bean
    DirectExchange ordersExchange() {
        return new DirectExchange(
            "lab.orders.events", true, false);
    }

    @Bean
    Queue ordersWorkQuorum() {
        return QueueBuilder
            .durable("lab.orders.critical.qq")
            .quorum()
            .withArgument("x-quorum-initial-group-size", 3)
            .deliveryLimit(20)
            .deadLetterExchange("lab.orders.dlx")
            .deadLetterRoutingKey("failed")
            .build();
    }

    @Bean
    DirectExchange ordersDlx() {
        return new DirectExchange(
            "lab.orders.dlx", true, false);
    }

    @Bean
    Queue ordersParking() {
        return QueueBuilder
            .durable("lab.orders.parking")
            .build();
    }

    @Bean
    Binding ordersBinding(
            Queue ordersWorkQuorum,
            DirectExchange ordersExchange) {
        return BindingBuilder
            .bind(ordersWorkQuorum)
            .to(ordersExchange)
            .with("order.created");
    }

    @Bean
    Binding parkingBinding(
            Queue ordersParking,
            DirectExchange ordersDlx) {
        return BindingBuilder
            .bind(ordersParking)
            .to(ordersDlx)
            .with("failed");
    }
}
~~~

### 44.1. Why Avoid Ephemeral Quorum Queues in Spring?

`QueueBuilder.durable().quorum()` creates a stably named durable queue suited for long-lived tasks. Never declare a fresh `QueueBuilder.quorum()` bean per WebSocket session or HTTP request. For dynamic replies, use Spring `RabbitTemplate` Direct Reply-To or classic queues per SLA.

### 44.2. Note on Policy Precedence

`deliveryLimit(20)` sets `x-delivery-limit` on the declaration in this demo. When production needs tunable runtime policies, let operations control `delivery-limit` via broker policies rather than hardcoding conflicting x-arguments in code. Incompatible queue types/attributes require migration rather than redeclaration.

### 44.3. DLX Is Not Automatically "At-Least-Once"

The Spring snippet above only declares DLX/parking. **At-least-once DLX is not active yet**—that demands broker policy `dead-letter-strategy=at-least-once` plus `overflow=reject-publish` meeting prerequisites. Never attribute at-least-once safety merely to `deadLetterExchange()`.

## 45. Spring AMQP Consumer: Manual ACK After Business Commit

~~~java
import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

import java.io.IOException;

@Component
public class OrdersQuorumListener {

    private final OrdersHandler handler;

    public OrdersQuorumListener(OrdersHandler handler) {
        this.handler = handler;
    }

    @RabbitListener(
        queues = "lab.orders.critical.qq",
        ackMode = "MANUAL",
        concurrency = "2"
    )
    public void onMessage(Message msg, Channel channel)
            throws IOException {

        long tag = msg.getMessageProperties()
            .getDeliveryTag();
        String eventId = msg.getMessageProperties()
            .getMessageId();

        if (eventId == null || eventId.isBlank()) {
            // Reject non-requeue: requires valid DLX unless
            // dropping malformed payloads is intended.
            channel.basicReject(tag, false);
            return;
        }

        try {
            // Must run transaction + inbox, returning after COMMIT.
            handler.processOnce(eventId, msg.getBody());
        } catch (TransientDownstreamException transientError) {
            // RabbitMQ 4.3+: reject(true) increments failed count;
            // pairs with native delayed retry/backoff policy.
            channel.basicReject(tag, true);
            return;
        } catch (PermanentBusinessException permanentError) {
            channel.basicReject(tag, false);
            return;
        }

        channel.basicAck(tag, false);
    }

    public interface OrdersHandler {
        void processOnce(String eventId, byte[] payload);
    }

    public static final class TransientDownstreamException
            extends RuntimeException {}

    public static final class PermanentBusinessException
            extends RuntimeException {}
}
~~~

### 45.1. Tightening Design for Production

- `handler.processOnce` must combine a DB transaction with a unique inbox event ID.
- Configure per-consumer prefetch on the Spring listener factory (e.g., `prefetch=32`), never global.
- Uncaught exceptions must settle consistently under container policy—never leave deliveries hanging unacknowledged as "handled."
- Never ACK prior to async task/DB completion.
- Use idempotency keys and reconciliation for external non-DB API calls.
- Pair `delivery-limit`/DLX with durable parking and monitoring.
- On 4.3+, if failures emit `basic.nack`, failed counts stay flat; inspect exact client/framework settlement frames.
- This snippet is an **integration sketch** requiring real beans, DBs, brokers, and config.

### 45.2. Quorum Does Not Make All Retries Side-Effect Free

~~~text
Consumer DB COMMIT
    -> process dies before basicAck
    -> RabbitMQ redelivers
    -> inbox spots eventId already processed
    -> ACK duplicate, skip repeating side effect
~~~

This yields **at-least-once delivery + idempotent business effects**, never exactly-once broker delivery.

## 46. Optimize Application Design Before Tuning Raft Flags

Several architectural choices outweigh tweaking `raft.wal_max_size_bytes`:

1. **Minimize queue count:** avoid queue-per-request/user proliferation.
2. **Shrink payloads:** pointer messages, compact JSON/binary encoding.
3. **Control backlogs:** scale consumers alongside downstream throughput, backoff/backpressure.
4. **Cap oversized prefetch:** reduces in-flight RAM and crash redelivery bursts.
5. **Efficient confirms:** use bounded async confirms instead of blocking per single message at scale.
6. **Fast disks:** low-latency SSD/IOPS, ample disk margin, monitor compaction.
7. **Sensible AZ placement:** align fault tolerance with lowest tolerable cross-AZ RTT.
8. **Selective at-least-once DLX:** enable only where SLAs mandate and targets hold headroom.
9. **Avoid overusing N=5:** stick to N=3 whenever tolerating one fault suffices.
10. **Balance leaders and members:** per-node hotspots vanish inside cluster averages.

Tweaking Raft knobs never cures 10 MiB payloads, 1,000 queues/s churn, or a 30-second downstream DB bottleneck. Profile the real bottleneck before tuning.

## 47. Choosing Replication Factor: 3 or 5 Members?

| Factor | N=3 | N=5 |
| --- | --- | --- |
| Majority | 2 | 3 |
| Tolerated member faults | 1 | 2 |
| Replicated logical payload copies | 3 | 5 |
| Follower traffic (leader outbound) | 2 followers | 4 followers |
| Disk/CPU/metadata | Comparatively lower | Comparatively higher |
| Leader failover | Yes while quorum holds | Yes while quorum holds |
| AZ-aware placement | Needs 1/1/1 across 3 AZs | Can use 2/2/1 across 3 AZs |
| Best fit | Most HA critical queues | True requirement to survive 2 member losses |

**Never choose N=4** hoping to survive two node deaths: a 3/4 majority still tolerates just one member loss. Inspect live membership and AZ layout per queue using `rabbitmq-queues quorum_status`. Adding members post-declaration triggers replication catch-up load; never try resizing via Java redeclarations.

## 48. Monitoring: Isolate Disk, Raft, Backlog, and Consumer Bottlenecks

A deep queue alone never proves quorum queues are "slow." Inspect publishers, broker replicas, consumers, and downstream together.

| Suggested metric / signal | Meaning | When to investigate |
| --- | --- | --- |
| `queue_messages_ready` | Queued awaiting delivery | Consumers falling behind |
| `queue_messages_unacked` | In-flight unsettled deliveries | High prefetch / slow handlers |
| `queue_consumers` | Active subscriptions | Workers down/cancelled |
| `publish_confirm_latency_seconds` | Producer acceptance p99 | Disk/RTT/leader overload |
| `publish_confirm_unknown_total` | Timeouts / disconnects | Duplicate resend risk |
| `quorum_members_online` | Majority health | Imminent quorum loss |
| `quorum_members_by_node` | Replica distribution | Storage skew |
| `quorum_leaders_by_node` | Leader concentration | CPU/network hotspot |
| `raft_replication_lag` | Follower catch-up backlog | Fragile failover state |
| `broker_disk_free_bytes` | Storage headroom | Approaching disk alarm |
| `broker_memory_used_bytes` | Memory pressure | WAL/index/queue growth |
| `raft_wal_bytes` | WAL footprint | Flush/RAM impacts |
| `raft_segment_bytes` | Disk and compaction | Unreclaimed post-ACK space |
| `queue_oldest_message_age` | Backlog age | SLA breach |
| `dlx_pending_unconfirmed` | At-least-once DLX backlog | Missing/down target |
| `consumer_redelivery_total` | Requeue/crash churn | Poison hot loop |
| `consumer_business_success_total` | Committed DB completions | Never equate ACK to business done |
| `cross_az_rtt_p99_ms` | Inter-zone consensus RTT | Elevated tail latency |
| `outbox_pending_events` | Unconfirmed producer backlog | Backpressure active |

These are **suggested metric names**—RabbitMQ exporters do not ship all of them verbatim. Combine Management/Prometheus, `quorum_status`, infra telemetry, and app metrics. Never put `eventId` inside Prometheus labels.

### 48.1. Monitor Payload Sizes and Individual Nodes

Track body p50/p95/p99, Ready, Unacked, group size, leader/member spread, free disk, and follower lag **per node**, not merely cluster-wide sums. A cluster showing 50% total free disk can still suffer disk-full alarms on one member-heavy node.

### 48.2. `Ready=0` Does Not Prove Total Success

Dropping Ready counts can stem from moving to Unacked, TTL expiration/DLX, overflow drops, consumer ACKs, or lost online quorum. Always cross-check publisher confirms, business outcomes, DLQs, and outbox/inbox tables.

## 49. CLI/UI Audit: Checking Queue Types, Members, and Effective Policies

~~~bash
rabbitmq-diagnostics version
rabbitmq-diagnostics cluster_status
rabbitmq-diagnostics -q alarms

rabbitmqctl list_queues -p "/" \
  name type arguments messages_ready messages_unacknowledged consumers

rabbitmqctl list_policies -p "/"
rabbitmq-queues quorum_status --vhost "/" "lab.orders.critical.qq"
~~~

Check:

1. Actual `type=quorum`, never infer from `.qq` naming.
2. `x-quorum-initial-group-size` and live membership.
3. Effective `delivery-limit`, `overflow`, DLX, delayed retry, and queue/message TTL.
4. Ready/Unacked counts, consumer count, and leader placement.
5. Pending DLX items, disk/memory alarms, and follower catch-up.
6. Exact broker version before relying on message priorities, consumer timeouts, or compaction behavior.

CLI fields/flags differ by release; check `--help` before writing parsers. Management UI does not replace OS disk telemetry since WAL/segments linger post-ACK until compaction runs.

## 50. Runbook: Rapid RAM/Disk Growth on Quorum Queues

### Step 1 — Scope the Spike

Is one queue growing or thousands? Tiny payloads or large bodies? Are disk alarms, `connection.blocked`, slow confirms, unavailable DLX targets, or stalled consumers showing up? Record broker version and effective policies.

### Step 2 — Protect Data

Never delete/purge queues, switch at-least-once DLX to at-most-once, or flip `overflow=drop-head` just to "free disk." Each risks permanent data loss.

### Step 3 — Throttle Ingress

Rate-limit publishers/outbox dispatchers with bounded in-flight confirms. If downstream fails, trip circuit breakers and use delayed backoff/parking instead of immediate requeues.

### Step 4 — Distinguish Pressure Sources

| Observation | Where to look |
| --- | --- |
| Rising Ready, falling ACK rate | Consumer/downstream bottleneck |
| High Unacked | Oversized prefetch, stalled handlers, slow DB locks |
| Rising p99 body size | Producer payload/schema regression |
| Disk still growing post-ACK | WAL/compaction/retained segments |
| Rising DLX pending | Unavailable at-least-once DLX target |
| RAM climbing on tiny bodies | Metadata indexes, TTL overhead, huge queue count |
| Spiking p99 confirms | Disk I/O saturation, cross-AZ RTT, leader hotspot |
| Healthy cluster yet queue down | Queue-level majority lost |

### Step 5 — Remediate at the Right Layer

Fix downstream bottlenecks, throttle outboxes, replace giant bodies with blob pointers, repair DLX bindings/targets, or resolve follower lag. If pre-4.3 compaction lags behind out-of-order ACKs, schedule a validated upgrade. Never randomly tweak WAL/Raft settings lacking telemetry.

### Step 6 — Controlled Recovery

Resume traffic gradually while watching queue age, confirm latency, disk margin, DLQ depth, and business reconciliation. After leader/connection drops, `UNKNOWN` retries can introduce duplicates requiring idempotent consumers.

## 51. Lab A — Classic Durable vs. Quorum Under Identical Guarantees

Requires a disposable cluster with three online RabbitMQ nodes. Run `QueueTypeSafetySmokeLab` from Section 42.

1. Record broker version, hardware, disks, and network specs.
2. Create one classic durable and one UUID-named quorum queue.
3. Publish the same 20 persistent messages awaiting confirms.
4. Consume all via manual ACK.
5. Note lab p50/p95 confirms without claiming sustained throughput.
6. Verify quorum group size and 3 members (whereas classic stays unreplicated).
7. Inspect per-node disk/CPU/network impact before and after.
8. Clean up solely those two ACKed lab queues.

| Observation | Classic | Quorum |
| --- | --- | --- |
| Persistent publish | Yes | Yes |
| Confirms | Enabled | Enabled |
| Manual ACK | Yes | Yes |
| Raft members | None | 3 |
| Confirm p50 | … | … |
| Confirm p95 | … | … |
| Disk/network impact | … | … |
| Node loss tolerance | No queue replication | Survives while 2/3 majority stays |

## 52. Lab B — Negative Feature Tests on a Dedicated Vhost

Test **one case at a time**, opening a fresh channel after every error:

| Experiment | Expected outcome |
| --- | --- |
| Declare quorum `durable=false` | Rejected by broker |
| Declare quorum `exclusive=true` | Rejected by broker |
| Server-named quorum (`""`) | Unsupported |
| `basicQos(5,true)` then consume quorum | Channel error |
| `basicQos(5,false)` then consume quorum | Succeeds |
| `x-single-active-consumer=true` with two consumers | One active consumer |
| `x-max-priority` on quorum 4.3+ | Does not constrain 32 levels |
| `reject-publish-dlx` on quorum | Unsupported |

Never reuse channels after `PRECONDITION_FAILED`. You do not need thousands of messages to test declaration rules.

## 53. Lab C — Message Priority 4.2 vs. 4.3+

Test against both 4.2 and 4.3+ if available, or compare via documentation if running a single version:

1. Declare a disposable queue and preload small batches at priorities 1, 3, 8, and 20 before starting consumers.
2. Run a low-prefetch consumer logging delivery order.
3. On 4.2: observe only **normal (0–4)** vs. **high (>4)** buckets (~2:1 ratio under steady load).
4. On 4.3+: observe strict 0–31 dispatch (noting returned-message exceptions).
5. Try setting `x-max-priority=4` and verify it does not clamp quorum priority tiers.
6. Verify omitted priority maps to priority 4 on 4.3+.
7. Never confuse small batch ordering tests with throughput/SLO benchmarks.

## 54. Lab D — Mathematical Backlog Sizing Without Filling Disks

Given:

~~~text
K = 100 queues
N = 3 members/queue
M = 50,000 pending messages/queue
Metadata >= 32 B/message/member
TTL overhead 16 B/message/member

Index >= 100*3*50,000*32 = 480,000,000 B
TTL add = 100*3*50,000*16 = 240,000,000 B

Index+TTL >= 720,000,000 B ~= 687 MiB cluster-wide,
EXCLUDING WAL, payloads, per-member overhead, Erlang runtime.
~~~

Exercises:

1. Recalculate metadata for N=5 and M=100,000.
2. Compute logical payload copies for a 4 KiB body size.
3. Compute peak outbound leader replication bandwidth at 200 msg/s ingress with N=3.
4. Propose disk headroom covering follower catch-up and compaction.
5. Identify when streams outperform queues here.
6. When testing live, limit to **a few hundred messages** with hard caps on a private cluster rather than filling production disks.
7. Simulate at-least-once target outages strictly in an isolated lab topology without editing shared cluster policies.

Always separate **theoretical estimates**, **broker measurements**, and **true capacity budgets**.

## 55. When and How to Migrate Classic Queues to Quorum

When long-lived classic queues require **replicated data safety**, build a formal migration plan. Never swap types in place via policies, redeclarations, or editing `x-queue-type` on queues holding live data.

### 55.1. Pre-Migration Assessment

1. Does the existing queue rely on exclusive, auto-delete, or server-named settings?
2. Does it use `global QoS`, exclusive consumers, `x-max-priority`, or `reject-publish-dlx`?
3. Does your target broker run 4.2 or 4.3+ priority semantics?
4. Do queue TTL lease renewal assumptions break?
5. Are replication factor, AZ placement, and disk headroom sized?
6. Do publishers use confirms/returns, and consumers use manual ACKs/inboxes?
7. Do backlog depth, message sizes, and p99 fit quorum, or should streams be chosen?
8. Does DLX handling require at-least-once plus sufficient target capacity?
9. If millions of queued messages exist, how will you drain, copy, or bridge them?
10. Can a blue-green canary roll out per tenant or traffic slice?

### 55.2. Sample Blue-Green Migration

~~~mermaid
flowchart LR
    P["Publisher"] --> OLD["Old classic queue"]
    P -.->|"Verified dual publish"| NEW["New quorum queue"]
    OLD --> C1["Legacy consumer"]
    NEW --> C2["New canary consumer"]
    C1 --> DB["Business inbox / DB"]
    C2 --> DB
    DB --> VERIFY["Reconciliation + validation"]
    VERIFY --> CUT["Cut over -> drain old"]
~~~

Reference steps:

1. Provision a **newly named** durable quorum queue (`N=3`), with DLX/parking sized to SLA.
2. Inspect `rabbitmq-queues quorum_status` for members, majority, and AZ layout.
3. Canary-publish one small event with confirm and idempotent consumer commit+ACK.
4. Pick a transition mechanism: dual-publish, Shovel/migration tool, or partitioned version cutover.
5. Under dual-publish, **consumer inboxes must block duplicates**.
6. If copying backlog, monitor ordering, headers, attempt counts, TTL, and DLX.
7. Reconcile committed source events, confirmed publishes, inbox markers, DLQs, and queues.
8. Shift producers/consumers incrementally while watching p99 and disks.
9. Drain the old queue cleanly; delete only once owners confirm zero remaining responsibility.
10. Keep rollback windows and divergence runbooks ready.

### 55.3. Never Use Queue Message Count as Full Migration Proof

Two queues holding identical message counts do not prove identical business event sets—duplicates, expired events, dropped routes, or consumed ACKs change counts independently. Reconcile by stable `eventId`, outbox/inbox, and business tables rather than `messages_ready`.

### 55.4. RabbitMQ 3.13 Mirrored Classic Requires Special Planning

Classic mirroring vanished in 4.0. Migrating mirrored queues from 3.13 requires consulting RabbitMQ's **blue-green migration/upgrade** guides rather than assuming rolling upgrades convert mirrors into quorum queues automatically.

## 56. Consolidated Troubleshooting and Anti-Patterns

| Symptom / misconception | Root cause | Action |
| --- | --- | --- |
| Quorum `durable=false` rejected | Quorum queues are always durable | Use classic for transient queues |
| Quorum `exclusive=true` fails | Exclusive unsupported | Classic or reusable reply queue |
| Server-named `""` rejected | Unsupported on quorum | Classic server-named / Direct Reply-To |
| Global QoS crashes channel | Quorum rejects global prefetch | Switch to `basicQos(n,false)` |
| Exclusive consumer flag ignored | Unsupported flag on quorum | Single Active Consumer |
| Queue TTL used as message TTL | Queue lease ≠ item expiry | Use `x-message-ttl` per message |
| Redeclare doesn't extend queue TTL | Partial queue TTL support | Review `expires` lease behavior |
| `reject-publish-dlx` rejected | Unsupported overflow mode | `reject-publish` + retry/outbox |
| Queue overshoots `max-length` slightly | In-flight window | Do not treat limits as hard quotas |
| `x-max-priority` ignored | Quorum 4.3+ always runs 0–31 | Version-aware priority design |
| High priority on 4.2 not strict | Two buckets weighted 2:1 | Upgrade to 4.3+ or split queues |
| Priority "lost" post-return | Returns enter separate order | Do not rely purely on priority for strict ordering |
| `basic.nack` on 4.3 ignores `delivery-limit` | Doesn't advance failed count | Use `basic.reject` / error budgets |
| Missing DLX when exceeding limit | Drops message | Add durable parking DLX |
| DLX configured yet still loses items | Default at-most-once handoff | Evaluate at-least-once DLX |
| At-least-once enabled yet target DLQ down | Source holds pending, disk grows | Recover target, headroom, throttle |
| Switching `overflow` to `drop-head` loses pending | Falls back to at-most-once | Never edit while pending > 0 |
| Disk stays elevated after ACK | Compaction runs asynchronously | Track disk and compaction lag |
| RAM surges despite tiny payloads | ≥32 B/msg/member metadata + TTL | Cap backlogs and queue counts |
| Disk usage ≠ payload × 3 | WAL/metadata/logs/snapshots | Size from observed telemetry |
| 5-node cluster yet queue loses quorum | Queue holds only N=3 subset | Audit `quorum_status` and AZ placement |
| Thousands of per-user queues | High churn and member cost | Shared queues / streams / classic |
| Need replay post-ACK | Quorum deletes consumed items | Streams |
| Wide fan-out turns too costly | Replicated copy per queue group | Streams |
| Confirm ACK received yet Billing never ran | Confirm is ingress-only | Reconcile consumers / outbox / inbox |
| Confirm timeout causes duplicate publish | Outcome was `UNKNOWN` | Stable `eventId` + inbox dedupe |
| Raising N=5 cuts throughput | More Raft members and I/O | Verify fault model; keep N=3 if sufficient |
| Assuming quorum is always slower than classic | Depends on version and workload | Benchmark confirms + manual ACK |
| Deleting/redeclaring queue after quorum loss | Permanent data loss risk | Restore members / follow DR approvals |

### 56.1. Systematic Diagnostic Path

1. Verify actual **RabbitMQ version** and live queue type.
2. Check feature configs and effective policies.
3. Inspect message counts, body sizes, oldest message age, and Unacked counts.
4. Check per-node disk, RAM, WAL, and segment compaction.
5. Audit member health, AZ placement, and leader concentration.
6. Inspect publisher confirms, returns, and `UNKNOWN` timeouts.
7. Review consumer ACKs, idempotency, and error classification.
8. Check DLX target health and pending dead letters.
9. If workloads fundamentally mismatch quorum design, switch to streams/classic/architectural fixes rather than endless tuning.
10. Reconcile business records before taking any destructive step.

## 57. Self-Check Questions

1. What workload types suit quorum queues best?
2. Why are replicated Raft queues poorly suited for short-lived RPC replies?
3. Do RabbitMQ 4.x classic queues have built-in mirrored replication?
4. Can a quorum queue ever be non-durable?
5. Do quorum queues support exclusive or server-named declarations?
6. How does an exclusive consumer differ from Single Active Consumer?
7. How does global QoS differ from per-consumer QoS?
8. Compare queue TTL semantics against message TTL semantics.
9. Why shouldn't periodic queue redeclaration be expected to renew a quorum queue TTL lease?
10. Is `reject-publish-dlx` supported on quorum queues?
11. Why can `reject-publish` momentarily overshoot `max-length`?
12. When does `drop-head` violate data-safety SLAs?
13. Were message priorities supported on 3.13 quorum queues?
14. How many priority buckets exist on quorum 4.0–4.2?
15. How many strict priority levels exist on quorum 4.3+?
16. Does `x-max-priority` cap priorities on 4.3+ quorum queues?
17. What default priority gets assigned when omitted on 4.3+ quorum queues?
18. Why do consumer prefetch and returned deliveries complicate strict priority observation?
19. What is the default quorum `delivery-limit` since RabbitMQ 4.0?
20. Does `basic.nack` increment the failed delivery count on RabbitMQ 4.3+?
21. What happens to messages exceeding `delivery-limit` without a DLX?
22. Which overflow strategy is required for quorum at-least-once DLX?
23. Can pending dead letters at the source create resource pressure when targets stop confirming?
24. Quorum sources persist messages regardless of delivery mode; why still set persistent when dead-lettering to classic queues?
25. How does 4.3 native delayed retry differ from a durable calendar scheduler?
26. How many online members does an N=3 quorum queue need?
27. Why does N=4 add no extra node fault tolerance over N=3?
28. Roughly how many minimum metadata bytes per queued message does each quorum member keep in RAM?
29. How does enabling message TTL alter metadata memory overhead?
30. Is the documented 512 MiB default WAL limit scoped per queue or per node?
31. Why doesn't disk usage drop the instant consumers send ACKs?
32. How did RabbitMQ 4.3 improve log compaction?
33. Why do huge payloads amplify disk and network costs?
34. Is ~5,000 quorum queues a hard cap or an architectural review trigger?
35. Is a 5-million-message backlog a hard cap or a suitability warning?
36. Why do streams excel at replay and massive fan-outs?
37. Does Direct Reply-To persist replies durably across disconnects?
38. Why can one queue per WebSocket client overload the broker?
39. Why can't RabbitMQ quorum queues replace database transactional outboxes?
40. Which metrics prove a quorum queue meets real SLAs?
41. When should you pick 5 members over 3?
42. How do you prove a quorum queue survives a single AZ failure?
43. Why is consumer idempotency essential during classic-to-quorum migrations?
44. Why is `Ready=0` invalid proof of end-to-end completion?
45. Is mixing classic, quorum, and stream queues inside the same cluster good practice?

## 58. Pre-Production Checklist

### 58.1. Selecting Proper Semantics

- [ ] Workload truly requires a long-lived durable replicated work queue.
- [ ] Avoided quorum for ephemeral, exclusive, or server-named queues.
- [ ] Separate plan exists for RPC replies / Direct Reply-To if needed.
- [ ] Clear separation between work queues and replayable event logs.
- [ ] Evaluated streams for wide fan-outs and massive backlogs.
- [ ] Audited queue counts and churn across tenants and clients.
- [ ] If exceeding ~5,000 quorum queues, conducted topology review and benchmarks.
- [ ] If backlogs approach ~5M+ messages, completed suitability review for capacity/streams.
- [ ] Not substituting quorum native delayed retry for durable calendar schedulers.

### 58.2. Feature and Version Compatibility

- [ ] Documented exact RabbitMQ release in architecture decisions.
- [ ] Verified quorum queues stay durable and non-exclusive.
- [ ] Eliminated global QoS, exclusive consumers, and server-named calls on quorum queues.
- [ ] Configured per-consumer prefetch and SAC where required.
- [ ] Distinguished message TTL from queue TTL, noting redeclare lease caveats.
- [ ] Eliminated `reject-publish-dlx` on quorum queues.
- [ ] Accounted for `reject-publish` not enforcing hard transactional caps.
- [ ] Aligned priority logic with exact 3.13 vs. 4.0–4.2 vs. 4.3+ rules.
- [ ] Stopped relying on `x-max-priority` to cap 4.3+ quorum queues.
- [ ] Verified `basic.nack` handling on 4.3+ doesn't bypass `delivery-limit`.
- [ ] Never attempting type changes via policies or redeclaration.

### 58.3. Resource Capacity and HA

- [ ] Chose N=3 or N=5 based on failure models.
- [ ] Distributed members and leaders cleanly across nodes/AZs.
- [ ] Sized disk headroom covering WAL, segments, snapshots, and compaction.
- [ ] Sized RAM covering ≥32 B/message/member index metadata plus TTL overhead.
- [ ] Sized WAL **per node**, never per queue.
- [ ] Benchmarked peak p99 payload sizes and publish/ACK rates.
- [ ] Sized cross-AZ network RTT and egress budgets.
- [ ] Provisioned follower catch-up headroom after node outages.
- [ ] Active alerts covering disk/memory alarms, elections, and member health.
- [ ] Enforced backlog/ingress caps and backpressure rules.
- [ ] Avoided tuning Raft parameters outside reversible benchmarks/migrations.

### 58.4. Message Reliability

- [ ] Full publisher confirms, returns, and `UNKNOWN` handling implemented.
- [ ] Messages carry persistent flags whenever DLX destinations require durability.
- [ ] Consumers manually ACK strictly post-DB commit.
- [ ] Transactional inbox/idempotency paired with stable event IDs.
- [ ] Producers combine DB commits and publishes via transactional outboxes.
- [ ] Poison messages route to DLX/parking rather than dropping silently.
- [ ] At-least-once DLX properly enabled where required with all prerequisites.
- [ ] Target DLX destinations provisioned with matching disk, replication, and availability.
- [ ] Defined retry budgets, backoff policies, and terminal owners.
- [ ] Enforced business deadlines and reconciliation for stale events.
- [ ] Never equating Raft replicas to exactly-once business effects.

### 58.5. Testing and Operations

- [ ] Benchmarks test confirms + manual ACKs on identical workloads/payloads.
- [ ] Measured p50/p95/p99, sustained throughput, and failover recovery.
- [ ] Ran bounded Java smoke lab tests.
- [ ] Validated feature rejections safely inside disposable vhosts.
- [ ] Verified message priorities against exact deployed broker release.
- [ ] Calculated metadata/disk/network sizing from peak inputs.
- [ ] Configured alerts on oldest message age, backlog, pending DLX, and resource alarms.
- [ ] Prepared runbooks for lost quorum, blocked publishers, and dead DLX targets.
- [ ] Prepared blue-green migration + rollback for classic-to-quorum transitions.
- [ ] Strictly forbade destructive disk-full/high-churn tests in production.
- [ ] Kept PII and secrets out of DLQ logs, metrics, and diagnostics.
- [ ] Assigned owners for capacity, queue topology, retention, and recovery.

## 59. Conclusion and References

Quorum queues excel at **durable critical work persistence, replicated HA, and consumer ACK/retry handling**; yet their **feature constraints** and **Raft overhead** mean they should never be forced onto every queue blindly "for safety."

Key takeaways:

1. **Quorum is not a classic queue with an HA flag.** It is a replicated Raft structure requiring majority and disk/network capacity.
2. **Never use for ephemeral, exclusive, server-named queues, or global QoS.** Classic queues or Direct Reply-To fit RPC replies far better.
3. **Feature matrices change across versions.** Quorum priorities do not exist in 3.13, split into two buckets in 4.0–4.2, and become strict 32-tier in 4.3+; delayed retry and consumer timeouts also vary by release.
4. **TTL, length limits, and DLX each carry caveats.** Queue TTL leases behave differently, `reject-publish-dlx` is unsupported, and at-least-once DLX requires `reject-publish` with pending resource cost.
5. **Real cost covers metadata RAM, per-node WAL, segment compaction, replicated disk/network, queue counts, and member maintenance.** Never multiply body × N alone.
6. **Roughly 5,000 queues or 5 million queued messages** serve as **architecture review triggers**, not hard limits.
7. **Quorum rarely optimizes ultra-low latency, massive fan-out, replay, or historical backlogs.** Streams and classic queues retain vital roles.
8. **Raft HA never replaces publisher confirms, manual consumer ACKs, outbox/inbox idempotency, or reconciliation.**
9. **Decide using measurements and failure models**: disk/RTT/p99/compaction, AZ layout, oldest age, DLX behavior, and business completion.

**The decisive design question is not "does quorum have more features than classic?", but "what durability and access pattern does each message type actually need, and is its operational cost justified?"**

### Official References

- [RabbitMQ — Quorum Queues: Use Cases, Feature Matrix, Resource Use](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Quorum Queues 3.13 (pre-4.0 feature comparison)](https://www.rabbitmq.com/docs/3.13/quorum-queues)
- [RabbitMQ — Quorum Queues 4.2 (two priority buckets)](https://www.rabbitmq.com/docs/4.2/quorum-queues)
- [RabbitMQ — Quorum Queues 4.3 (strict priority, delayed retry, compaction)](https://www.rabbitmq.com/docs/4.3/quorum-queues)
- [RabbitMQ — RabbitMQ 4.3 Release Highlights (2026-04-23)](https://www.rabbitmq.com/blog/2026/04/23/rabbitmq-4.3-release)
- [RabbitMQ — Classic Queues](https://www.rabbitmq.com/docs/classic-queues)
- [RabbitMQ — Streams and Super Streams](https://www.rabbitmq.com/docs/streams)
- [RabbitMQ — Direct Reply-To](https://www.rabbitmq.com/docs/direct-reply-to)
- [RabbitMQ — Queue Priority](https://www.rabbitmq.com/docs/priority)
- [RabbitMQ — Consumers: Exclusive and Single Active Consumer](https://www.rabbitmq.com/docs/consumers)
- [RabbitMQ — Time-to-Live and Expiration](https://www.rabbitmq.com/docs/ttl)
- [RabbitMQ — Queue Length and Overflow](https://www.rabbitmq.com/docs/maxlength)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Resource Alarms](https://www.rabbitmq.com/docs/alarms)
- [RabbitMQ — Flow Control](https://www.rabbitmq.com/docs/flow-control)
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — Clustering and Quorum-Critical Checks](https://www.rabbitmq.com/docs/clustering)
- [RabbitMQ — Blue-Green Migration of Mirrored Classic Queues](https://www.rabbitmq.com/docs/blue-green-upgrade)
- [Spring AMQP — Broker Configuration and QueueBuilder](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html)
- [Spring AMQP — Listener Containers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)
- [Spring AMQP — RabbitTemplate and Publisher Confirms/Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html)
