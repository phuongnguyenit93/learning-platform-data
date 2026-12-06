# Changing Queue Type or Topology via Versioned Resources and Traffic Cutover in RabbitMQ

## Lesson Objectives

In an asynchronous RabbitMQ system, a Java/Spring AMQP publisher sends events to an exchange, RabbitMQ routes them via bindings and routing keys to queues, and consumers process them and send acknowledgements. Over time, the system may need to migrate a **classic queue to a quorum queue**, split an overloaded queue into multiple queues, change an exchange from direct to topic, switch vhosts, or move part of a workload to RabbitMQ Streams.

Such changes are **not as simple as editing a YAML key and restarting**. Several queue attributes—especially `x-queue-type`—are immutable after creation. Altering topology while publishers are actively sending and consumers are processing can also trigger duplicate messages, misrouted events, out-of-order execution, or unroutable message loss.

This lesson belongs to the **Operations and Upgrades** chapter of the RabbitMQ module. The goal is to apply **versioned resources / blue-green topology** thinking to shift traffic smoothly, verify correctness, and preserve rollback paths instead of attempting in-place edits on live resources.

After this lesson, you will be able to:

1. Distinguish **immutable** queue attributes from attributes changeable via **policies** and standard routing/binding changes.
2. Provision new `*.v2` resources with proper queue types, exchanges, bindings, dead-lettering, retries, and permissions before receiving traffic.
3. Choose between two strategies: **quiesce → drain/move → cutover** or **overlap/dual-publish → deduplicate → retire**.
4. Use publisher confirms, manual consumer ACKs, event IDs/idempotency, and an outbox to preserve consistency across cutover.
5. Migrate backlog using **Shovel with `ack-mode=on-confirm`** or a confirm+ACK bridge while understanding at-least-once semantics.
6. Update Java/Spring AMQP configurations without `RabbitAdmin` or auto topology recovery redeclaring old topology.
7. Build preflight checklists, rollback plans, observability metrics, and staging test suites before touching production.

> **Version scope:** Principles for queue declarations, queue types, and Shovel align with current RabbitMQ 4.x documentation; exact CLI syntax and flags may differ across broker/client versions. Vhost, exchange, queue, and user names here are illustrative examples. Commands that modify topology or move messages belong strictly in approved environments after testing; do not execute them directly against production from this lesson.

## 1. Why can't queue types and certain attributes be changed in place?

RabbitMQ supports multiple queue types with distinct semantics and storage engines:

| Queue type | Characteristics | Best fit | Migration considerations |
| --- | --- | --- | --- |
| **Classic** | Traditional queue owned by a single node; durability depends on declaration/persistence | Ephemeral queues or workloads not requiring Raft replication | Classic queues in RabbitMQ 4.x **no longer support classic mirroring** |
| **Quorum** | Replicated queue using Raft majority, persistent storage, safety-first | Business tasks/events needing single-node fault tolerance with replicas | Not temporary/exclusive; higher disk/replica overhead, distinct delivery-limit and DLX semantics |
| **Stream** | Append-only log with offset-based consumption and retention; supports replay | Event logs, replay, high throughput, independent consumers | ACKs do not delete messages as in work queues; requires offset/retention/stream client semantics |

Inspecting an old queue:

```bash
# Run prior to migration purely for baseline comparison.
rabbitmqctl -p orders-prod list_queues \
  name type durable auto_delete exclusive messages_ready messages_unacknowledged
```

Suppose the output shows `orders.created.q` is `classic`. Changing Java code from `x-queue-type=classic` to `x-queue-type=quorum` and calling `queueDeclare("orders.created.q", ...)` **will not convert existing data or metadata into Raft**. RabbitMQ checks declaration equivalence; mismatched configurations typically return **`406 PRECONDITION_FAILED`** and close the channel.

```text
Queue "orders.created.q" already exists:
  type: classic
  durable: true

New app calls queueDeclare with the same name:
  x-queue-type: quorum

             |
             v
  No in-place type conversion
  Can fail with 406 PRECONDITION_FAILED
  Channel closes; publish/consume on that channel fails
```

### 1.1. Which changes require provisioning a new resource?

| Requirement | Editable in place? | Proper approach |
| --- | --- | --- |
| `x-queue-type: classic → quorum` | **No** | Declare a new queue, migrate traffic and backlog |
| `x-queue-type: quorum → stream` | **No** | Design a new stream with explicit offset/retention semantics |
| Non-durable to durable queue | **Cannot redeclare in place** | Create a new queue and migrate safely |
| Change `exclusive` or `auto_delete` | **Cannot redeclare in place** | New queue with desired lifecycle |
| Change `x-max-priority` / priority support | Immutable declaration attribute | New queue; re-evaluate ordering |
| Exchange type `direct → topic` on same name | Cannot redeclare with different type | Create `*.v2` exchange, update producers and bindings |
| Supported TTL, DLX, queue length policies | **Yes**, via policies | Prefer policies; verify precedence and backlog side effects |
| Add/remove bindings | **Yes**, via bind/unbind | Use a cutover protocol to prevent dropped/duplicated routing |
| Consumer concurrency, prefetch | Usually via app config | Benchmark and bound unacked counts |
| Vhost default queue type (DQT) | Applies only to **newly created** queues | Does not convert existing queues |

RabbitMQ may allow relaxing certain **type equivalence checks** or setting a **default queue type**, but those govern declaration validation only — they **do not** convert an existing queue to another type.

### 1.2. Do not confuse policy updates with changing queue fundamentals

Attributes adjustable via policies (such as TTL, DLX, or max-length on supported queue types) still require isolated testing because:

- Client-provided `x-arguments` may take precedence over user policies depending on the key.
- Operator policies may clamp operational limits.
- A regex policy applies across matching queues, potentially affecting more than one queue.
- Changing DLX/TTL/overflow settings can immediately expire, dead-letter, or reject existing messages.

If you only need a different TTL or retry policy, **you may not need a new queue**. If you need a different queue type, durability, or replay semantics, create a **new resource**.

## 2. Versioned topology mindset: isolate old and new paths

A clean approach creates `v2` alongside `v1`. Distinct names allow verifying and rolling back topology without mutating live resources under traffic.

```mermaid
flowchart LR
    P["Producer / Outbox"] --> SW{"Version route"}
    SW -->|"v1"| E1["orders.events.v1<br/>topic"]
    SW -->|"v2"| E2["orders.events.v2<br/>topic"]
    E1 -->|"orders.created"| Q1["orders.created.q.v1<br/>classic"]
    E2 -->|"orders.created"| Q2["orders.created.q.v2<br/>quorum"]
    Q1 --> C1["Consumer v1"]
    Q2 --> C2["Consumer v2"]
    Q1 -.->|"Move backlog after freeze"| Q2
```

The dashed arrow represents **acknowledged message transfer**, not an automatic binding between two queues.

This layout provides four benefits:

1. The new queue receives its exact type/arguments on initial declaration.
2. Producers switch target exchange via **feature flag/config** rather than deleting queues in the hot path.
3. Consumer v2 can be verified independently before taking live traffic.
4. The old queue remains intact for reconciliation and is never deleted until traffic and data are confirmed safe.

### 2.1. Naming conventions

| Resource | V1 | V2 |
| --- | --- | --- |
| Exchange | `orders.events.v1` | `orders.events.v2` |
| Routing key | `orders.created` | `orders.created` if schema stays compatible |
| Main queue | `orders.created.q.v1` | `orders.created.q.v2` |
| Retry queue | `orders.created.retry.v1` | `orders.created.retry.v2` |
| DLX | `orders.failed.v1` | `orders.failed.v2` |
| DLQ | `orders.created.dlq.v1` | `orders.created.dlq.v2` |
| Consumer deployment | `orders-worker-v1` | `orders-worker-v2` |

Renaming **every** exchange is not always mandatory if only the queue changes and routing/binding cutover is tightly controlled. However, **versioned exchanges** cleanly separate publish paths and prevent a single publish from routing to both v1 and v2 while bindings are modified live.

### 2.2. Decide upfront what stays invariant vs. what changes

- Event schema, version, `eventId`, content type, routing key, and headers.
- Message durability: durable/quorum queue and persistent delivery mode.
- Publisher confirms and `mandatory` returns for unroutable publishes.
- Consumer manual ACK, retries, DLX, and poison-message policies.
- TTL, max-length/overflow, single-active-consumer, priority, and ordering.
- Queue replica members, disk headroom, node placement, and failover.
- `configure/write/read` permissions, vhosts, TLS, and user ownership.
- Dashboards/SLOs/tracing covering **both v1 and v2** throughout transition.

**Never assume a new queue type preserves every feature equivalently.** For example, quorum queues do not support exclusive/auto-delete behavior like temporary classic queues, and streams are offset-based logs rather than destructive-ACK work queues.

## 3. Choosing a strategy: brief downtime vs. live overlap

| Strategy | Main flow | Pros | Risks / trade-offs |
| --- | --- | --- | --- |
| **A. Quiesce → move → cutover** | Pause broker publishing, buffer events in outbox; stop old consumers; move backlog to v2; enable v2 and replay | Clear boundaries, easy reconciliation, avoids dual-route duplicates | Requires publish/processing pause window; outbox must hold buffering volume |
| **B. Route switch + drain old** | Provision v2; switch producers to v2; old consumers drain backlog while new consumers process new events | Minimizes producer pause, avoids copying all backlog | Parallel streams may interleave, breaking ordering across v1/v2 |
| **C. Dual publish / shadow** | Controlled trial publishing to both v1 and v2 | Easy schema, volume, and performance comparison | Duplicate messages; shadow consumers must avoid side effects, extra dedup and double cost |
| **D. Bridge/Shovel** | Consume v1 → publish v2 → ACK v1 on dest confirm | Moves backlog across queues while preserving event metadata | At-least-once, duplicates possible; check ordering/TTL/headers |
| **E. Blue-green cluster** | Spin up new cluster, import definitions, move messages, cut over clients | Also covers broker/OS/storage upgrades | More infrastructure, networking, and runbook complexity |

**Recommended practice:** start with **A** backed by a transactional outbox capable of buffering events; it creates a clean, verifiable cutover boundary. **B** suits workloads tolerating parallel processing without strict global ordering between old and new events. **C** and **D** are building blocks that do not guarantee exactly-once delivery on their own.

### 3.1. Avoid the trap: "I bound v2, so only v2 gets messages"

If exchange `orders.events` holds binding `orders.created` to both `q.v1` and `q.v2`:

```text
One basic.publish(orders.events, orders.created)
                |
              exchange
              /      \
            q.v1     q.v2
           copy 1   copy 2
```

RabbitMQ does not treat two queues as competing consumers for a **single** copy; the exchange routes a copy to **each matching queue**. If both consumers execute side effects, business logic runs twice.

For zero-downtime cutovers, either **separate v1/v2 exchanges** or enforce **single-destination selection per event** on the producer side. Modifying bindings on a live shared exchange involves separate bind/unbind operations rather than an **atomic cutover transaction across in-flight publishes**, risking transient duplicate or unroutable windows.

## 4. Migration invariants

A migration is safe only when its invariants are explicitly checked:

| Invariant | Verification method | On violation |
| --- | --- | --- |
| **No loss of broker-accepted events** | Publisher confirms, outbox pending state, Shovel dest confirms, queue inventory | Halt cutover; inspect pending/returns/nacks |
| **No duplicate business side effects** | DB-level `eventId` dedup in same business transaction | Throttle concurrency, roll back app behavior, reconcile |
| **No deletion of unprocessed backlog** | V1 ready=0, unacked=0, DLQ/retry handled explicitly | Never delete/purge v1 |
| **No routing black holes** | `mandatory` return tests, queue bindings, per-version publish rates | Freeze producers and restore routes |
| **No quorum degradation** | V2 quorum queue status, online members, cluster alarms | Pause migration and recover replicas |
| **No ordering contract violations** | Per-business-key sequence numbers, per-version lag | Use per-key barriers/serialization; avoid parallel v1/v2 consumption |
| **Rollback has a source of truth** | Outbox, event log, backups/replay source; runbook maps v1/v2 | Never just flip a flag back if v2 already committed business state |

### 4.1. Four acknowledgements you must distinguish

```text
Producer creates event
    | commits business state + outbox (in DB)
    v
RabbitMQ basic.publish
    | Publisher confirm ACK / NACK / unknown
    v
Queue v1 or v2 stores event
    | basic.deliver
    v
Consumer executes DB transaction
    | commits business state + processed_event_id
    v
Consumer basic.ack
```

- **Outbox commit** proves the event is durable in application storage, not yet on the broker.
- **Publisher confirm** confirms the broker took responsibility per queue/exchange semantics, **not** that a consumer processed it.
- **Consumer ACK** tells the broker delivery is complete, **not** a substitute for the DB business commit.
- **Shovel on-confirm** confirms the **destination broker** accepted the message before ACK'ing the source; it **does not** eliminate duplicates if a network drop occurs between the two steps.

Lost ACKs or unknown publisher confirms trigger retries. **The realistic contract is at-least-once transfer + idempotent business logic**, not end-to-end exactly-once magic.

## 5. Preparation: preflight before creating or switching resources

Assume starting state:

```text
Cluster:          rmq-prod (3 nodes)
Virtual host:     orders-prod
Exchange v1:      orders.events.v1 (topic)
Main queue v1:    orders.created.q.v1 (classic, durable)
New main queue:   orders.created.q.v2 (quorum, durable)
Publisher:        orders-api, with transactional outbox
Consumer:         orders-worker, manual ACK + eventId idempotency
Routing key:      orders.created
```

Before any mutating step, gather baseline diagnostics:

```bash
# Read-only: cluster health, vhosts, and resource alarms
rabbitmqctl cluster_status
rabbitmq-diagnostics alarms
rabbitmq-diagnostics status

# Inventory queue types, backlog, consumers, policies, bindings
rabbitmqctl -p orders-prod list_queues \
  name type durable auto_delete consumers \
  messages_ready messages_unacknowledged

rabbitmqctl -p orders-prod list_exchanges name type durable
rabbitmqctl -p orders-prod list_bindings
rabbitmqctl -p orders-prod list_policies
rabbitmqctl -p orders-prod list_permissions
```

If a CLI version omits a field, check `rabbitmqctl help list_queues`, use the Management API, and **flag missing data** rather than assuming zero.

### 5.1. Capture and protect baseline state

- Export vhost **definitions** via the Management API or `rabbitmqadmin`; restrict access since exports can hold sensitive data.
- Record ready/unacked counts, DLQs/retries, active publishers, consumer lag, broker/client versions, and effective policies.
- Record **client auto-declaration** settings in Java/Spring, deployment tags, and owners — otherwise v1 queues reappear on service reconnect.
- Confirm a reliable message replay source (outbox/business event log) if needed; **definitions exports contain no message bodies**.
- Confirm rollback windows, traffic freezes, leader/quorum health, disk/CPU/RAM/FD headroom, and authority to abort.

### 5.2. Size storage for both topologies coexisting

During v1+v2 overlap, disk footprint grows temporarily because:

- Dual-publishing writes copies to both queues.
- V2 quorum queues replicate across multiple members with Raft/WAL overhead.
- Shovel migration temporarily overlaps source and destination storage.
- TTL/DLX/retry queues generate separate footprints and retention timelines.
- Quorum replica catch-up/compaction needs temporary disk headroom.

Sizing illustration:

```text
V1 backlog: 1,000,000 messages x 2 KiB body ~= 1.91 GiB payload
V2 quorum queue: 3 replicas
Minimum V2 replicated payload ~= 3 x 1.91 GiB ~= 5.72 GiB
Actual total footprint > payload math due to metadata, WAL, retries, and compaction

Never start migration if any node's PVC approaches disk_free_limit.
```

Never substitute `message count x body size` for per-node disk telemetry. V2 can hold substantial data simultaneously alongside v1 before cutover finishes.

## 6. Provision v2 topology before admitting traffic

Java Client example declaring a new exchange and **new quorum queue** while leaving v1 untouched:

```java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.util.Map;

public final class OrdersTopologyV2 {
    public static void provision(ConnectionFactory factory)
            throws Exception {
        // Call only during provisioning/startup, NEVER per publish.
        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare(
                "orders.events.v2", BuiltinExchangeType.TOPIC, true);

            channel.queueDeclare(
                "orders.created.q.v2",
                true,   // durable
                false,  // exclusive: false
                false,  // autoDelete: false
                Map.of("x-queue-type", "quorum")
            );

            channel.queueBind(
                "orders.created.q.v2",
                "orders.events.v2",
                "orders.created");
        }
    }
}
```

**This does not change v1's type.** Because `q.v2` has a **distinct name**, RabbitMQ creates a new queue and validates its own arguments. Ensure `factory` has proper vhost, credentials, and TLS configured.

After creation, verify:

```bash
rabbitmqctl -p orders-prod list_queues name type durable
rabbitmqctl -p orders-prod list_bindings

# Inspect membership/leader of the new quorum queue
rabbitmq-queues quorum_status \
  --vhost orders-prod orders.created.q.v2

# Verify cluster health and alarms before switching traffic
rabbitmq-diagnostics alarms
rabbitmqctl cluster_status
```

If `quorum_status` is unhealthy or missing members, **do not switch publishers**. Default replica counts follow cluster topology/policies/defaults; verify actual membership rather than trusting the `q.v2` name alone.

### 6.1. Never blindly copy incompatible queue features

Attribute migration checklist:

| V1 attribute | Action when moving to v2 quorum |
| --- | --- |
| Classic `exclusive=true` or `auto_delete=true` | Redesign lifecycle; do not force transient semantics onto quorum queues |
| Message priorities / `x-max-priority` | Quorum has differences vs. classic priority queues; adapt traffic separation design |
| `x-message-ttl` / `message-ttl` | Verify effective policy; republished messages may reset/alter TTL timing |
| `x-dead-letter-exchange`, `x-dead-letter-routing-key` | Provision dedicated v2 DLX/DLQ or verify intentional sharing and retry paths |
| Quorum delivery limit and `x-delivery-count` | Design poison-message handling explicitly; do not assume identical classic behavior |
| Queue length, overflow | Verify type support and overflow mode to avoid unintended drops/rejects during migration |
| `single-active-consumer` | Evaluate ordering vs. availability and worker concurrency |
| Durability, persistence, confirms | Verify durable queue, persistent delivery mode, and end-to-end ACK/NACK |
| Permissions | Provision read/write/configure permissions for v2 resources before cutover |

Configure supported operational attributes via **v2-scoped policies** instead of hardcoding all settings in `x-arguments` or using overly broad regexes that catch both v1 and v2. Verify effective policies before launching Shovel.

## 7. Option A: pause ingress, drain/move backlog, enable v2

This is the easiest strategy to reason about and verify when minimizing duplicate side effects and preserving global queue ordering, **provided events can buffer safely outside the broker**.

### 7.1. Operational state machine

```mermaid
flowchart TD
    A["PREPARE: v1 active"] --> B["CREATE: v2 declared and verified"]
    B --> C["QUIESCE: pause broker publishing, buffer in outbox"]
    C --> D["SETTLE: drain pending confirms + in-flight ACKs"]
    D --> E["MOVE: Shovel/bridge transfers backlog v1 -> v2"]
    E --> F{"Reconciliation + quorum + queue status OK?"}
    F -- "No" --> X["STOP: preserve v1/v2, investigate, do not delete"]
    F -- "Yes" --> G["CUTOVER: enable consumer v2, switch publisher target v2"]
    G --> H["VERIFY: backlog, confirms, DLQ, business side effects"]
    H --> I["RETIRE: remove v1 after retention window + approval"]
```

**Verify the "QUIESCE" boundary at the source:** pausing broker publishes does not mean the system stops **generating** events. New events must safely land in a transactional outbox or durable upstream buffer. Without an outbox, a formal maintenance window stopping intake is required; never assume pausing publishers avoids data loss.

### 7.2. Detailed runbook

**P0 — PREPARE**

1. Create v2 exchanges, queues, bindings, DLX, retries, and DLQs without admitting business traffic.
2. Verify actual queue type, replica health, policies, disk headroom, and accounts/permissions.
3. Build schema-compatible, idempotent consumer v2; deploy for health checks while **not yet consuming business traffic**.
4. Confirm allowed pause window/SLO and capture topology, queue, and outbox baseline snapshots.

**P1 — QUIESCE**

1. Toggle feature flag halting new publishes to v1; new events accumulate safely in the outbox.
2. Wait for pending publisher confirms to settle; **never treat unknown confirm states as guaranteed failures**.
3. Gracefully stop consumer v1, waiting for in-flight DB transactions to commit and ACK; abruptly closing connections requeues unacked items.
4. Confirm v1 ready/unacked counts stabilize with zero new ingress. If legacy/cron publishers ignore the flag, **postpone migration**.

**P2 — MOVE**

1. Transfer v1 backlog to v2 via Shovel `ack-mode=on-confirm` or a confirm-before-ACK bridge.
2. Keep consumer v2 paused from applying business side effects during transfer for clean reconciliation.
3. Monitor source ready/unacked, destination ready, Shovel status/errors/rate, and resource alarms.
4. Hold v2 publishers until transfer completes if strict FIFO across cutover is required.

**P3 — CUTOVER**

1. Once source `ready=0` and `unacked=0` hold steady, bridge in-flight is zero, and event ID/byte reconciliation passes, **stop Shovel**.
2. Point consumer deployment to `orders.created.q.v2`.
3. Switch publisher target to `orders.events.v2` and start **rate-limited** outbox replay.
4. Verify first live events confirm and land in v2; ensure zero new publishes hit v1.

**P4 — VERIFY & RETIRE**

1. Wait for consumer v2 to clear backlog and sustain healthy ACK/commit rates.
2. Monitor DLQ/retries, redeliveries, and p95/p99 end-to-end lag rather than ready count alone.
3. Retain v1 for the agreed rollback window. Only after formal approval, remove v1 bindings, exchanges, queues, and obsolete policies/parameters.
4. **Never purge or delete v1** until data safety and replay/rollback paths are fully confirmed.

### 7.3. An easily missed race condition

```text
Producer P1 sends event E and loses TCP connection before receiving confirm
Migration begins; source queue may or may not already hold E
P1 retries E after feature flag flips to exchange v2
=> Same event E can now exist in both v1 and v2
```

Tag every event with an immutable `eventId` **across retries**, persist state in the outbox, and deduplicate at the consumer/DB. Waiting for `messages_ready = 0` on v1 alone cannot prevent this race.

## 8. Moving backlog with Shovel: `on-confirm` and caveats

RabbitMQ Shovel **consumes from a source and republishes to a destination**. Shovel does not mutate queue types in place; it migrates **message data** after v2 exists. Within the same cluster, source and destination can share a vhost or span vhosts depending on configuration.

### 8.1. Why use `ack-mode=on-confirm`?

| `ack-mode` | When does Shovel ACK the source? | Backlog migration rating |
| --- | --- | --- |
| **`on-confirm`** | After the destination confirms publish | **Preferred**: avoids ACK'ing source before destination persistence |
| `on-publish` | Right after writing to destination, before confirm | Risk of data loss if destination/broker crashes |
| `no-ack` | Source delivery is auto-acked | Unsuitable for data-preserving migrations |

`on-confirm` provides **at-least-once**, **not exactly-once**, semantics. If the destination confirms yet the source ACK is lost, the source redelivers and Shovel republishes; downstream handlers must remain idempotent.

### 8.2. Staging dynamic Shovel example

These commands **modify topology and move messages**; execute only in staging after v1 publishers/consumers are quiesced, v2 exists, and permissions, vhosts, and credentials are verified.

```bash
# Enable plugins on appropriate nodes; management plugin is needed only for UI/API.
rabbitmq-plugins enable rabbitmq_shovel rabbitmq_shovel_management

# Staging only: move directly old queue -> new queue in the SAME vhost.
# Creates a "shovel" runtime parameter in vhost orders-prod.
# amqp:///orders-prod illustrates a broker-local URI; verify credential/vhost
# mapping rules for your broker release before use.
rabbitmqctl -p orders-prod set_parameter shovel migrate-orders-v1-to-v2 \
  '{
    "src-protocol": "amqp091",
    "src-uri": "amqp:///orders-prod",
    "src-queue": "orders.created.q.v1",
    "dest-protocol": "amqp091",
    "dest-uri": "amqp:///orders-prod",
    "dest-queue": "orders.created.q.v2",
    "ack-mode": "on-confirm",
    "src-prefetch-count": 100,
    "reconnect-delay": 5
  }'
```

**Meaning:** Shovel consumes from `v1`, publishes directly to `v2`, and ACKs source messages only after destination confirmation. This **does not reroute new publishers** to `v2` or change `v1`'s queue type.

If your RabbitMQ 4.2+ release supports **local Shovel** and you use it, follow the documented `src-protocol`/`dest-protocol` syntax and parameters for that version rather than tweaking one field in the AMQP 0-9-1 JSON above. Test message properties, headers, TTL, and ordering thoroughly.

### 8.3. Observing Shovel and stopping cleanly

```bash
# Verify runtime parameter exists
rabbitmqctl -p orders-prod list_parameters

# Inspect both source and destination queues
rabbitmqctl -p orders-prod list_queues \
  name type messages_ready messages_unacknowledged consumers

# Check resource alarms and v2 quorum status
rabbitmq-diagnostics alarms
rabbitmq-queues quorum_status \
  --vhost orders-prod orders.created.q.v2
```

Check Shovel status/errors in **Management UI → Admin → Shovel Status** or via the HTTP API when enabled. Do not rely on a single queue depth glance; verify both **ready and unacked** on source reach zero and Shovel has no in-flight items.

Once reconciled, delete the Shovel runtime parameter under change control:

```bash
# IMPACT: run ONLY after confirming source drained and destination accepted;
# NEVER run while Shovel still has messages to move.
rabbitmqctl -p orders-prod clear_parameter \
  shovel migrate-orders-v1-to-v2
```

Do not rely on `src-delete-after=queue-length` alone as a cutover gate. It captures queue length when Shovel starts and can miss late arrivals if ingress is not frozen. Never switch to `no-ack` merely for speed.

### 8.4. What Shovel does NOT automatically preserve or do

- Does not copy `x-queue-type`, policies, DLX, users/permissions, or bindings onto v2.
- Does not guarantee **business exactly-once**; source redelivery creates duplicates in v2.
- Does not guarantee end-to-end ordering across multiple producers, retries, parallel Shovels, or concurrent consumers.
- Does not automatically preserve every original TTL/delivery-count/retry behavior identically; test actual headers and properties.
- Does not replace backups; source messages ACKed after destination confirms are removed from source, so rollback needs a true event source or controlled reverse transfer.
- Should not compete simultaneously with live business consumers on the same source queue without explicit isolation.

## 9. Option B: cutover without pausing all producers

Rolling migrations avoid pausing HTTP APIs or event ingestion, yet make **consistency harder** than merely running both consumers side by side.

### 9.1. Version routing at the publisher

Each event needs **one consistent routing decision**:

```text
eventId=E-101, schema=v1, migrationEpoch=BLUE
    -> orders.events.v1 / orders.created

eventId=E-102, schema=v2, migrationEpoch=GREEN
    -> orders.events.v2 / orders.created
```

If publishes retry, persist the target route/version in the outbox record so **an event does not jump from v1 to v2 mid-retry after a timeout**. Rerouting pending v1 events intentionally requires active reconciliation and deduplication.

**Practical pattern:** store a fixed `targetExchange` per outbox row so publishers always target the persisted exchange. Flipping config affects only **new** events, letting old events drain naturally through v1 before retiring v1 consumers.

### 9.2. Hazards of two consumers running concurrently

When v1 and v2 consume simultaneously:

- Pre-cutover events are not guaranteed to commit to the DB before post-cutover events.
- Dual routing of the same `eventId` can trigger duplicate side effects.
- Retried v1 events can arrive much later than newer v2 events.
- Some workflows demand **per-key ordering** (such as sequential order state transitions).

Mitigations:

1. **Tolerate out-of-order execution** when handlers are commutative/idempotent and schema permits.
2. Enforce **per-key sequencing/barriers** with a single owner per business key, beyond queue-level FIFO.
3. Hold v2 consumers until v1 drains globally or reaches a per-key checkpoint.
4. Combine versioned routing with **DB-level deduplication and reconciliation**; never equate publish time with commit order.

### 9.3. Dual-publishing to validate v2: keep shadow traffic side-effect-free

During canary testing, you can mirror trial events to v2 to validate throughput and serialization. Shadow consumers must:

- Parse and validate schemas.
- Emit metrics/traces **without** mutating the business DB.
- Never send emails, charge payments, adjust inventory, or emit downstream business events.
- Enforce sampling/quotas so disk footprint does not unexpectedly double.

If both paths execute real business logic, enforce **business idempotency** via a unique constraint on `eventId` and explicit ordering controls. Binding two queues to one exchange is never a zero-duplicate migration.

## 10. Java Client: publishing to versioned targets and handling confirms

During migration, publishers only swap the target **exchange** while keeping appropriate routing keys. Never call `queueDeclare` or `queueBind` per request.

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import java.io.IOException;
import java.nio.charset.StandardCharsets;

final class VersionedPublisher {
    static void publish(Channel channel,
                        String exchange,
                        String eventId,
                        String json)
            throws IOException {

        // Exchange is pre-provisioned; route comes from config/outbox record.
        AMQP.BasicProperties props =
            new AMQP.BasicProperties.Builder()
                .messageId(eventId)
                .contentType("application/json")
                .deliveryMode(2) // persistent message
                .build();

        channel.basicPublish(
            exchange,
            "orders.created",
            true, // mandatory: unroutable triggers basic.return via return listener
            props,
            json.getBytes(StandardCharsets.UTF_8));
    }
}
```

This is a **publish snippet**, not a complete production implementation. Production requires:

- Long-lived connections/channels with `channel.confirmSelect()` configured at publisher initialization.
- Confirm listeners tracking `ack/nack` by publish sequence number, plus return listeners for `mandatory=true`.
- Storing unknown confirm states in the outbox and retrying with backoff and stable IDs rather than assuming non-delivery.
- Never sharing one `Channel` across concurrent threads; own one channel per worker or channel pool.
- Reading `exchange` from the **outbox row's target** or migration-aware route rather than a mutable global variable changing mid-retry.

### 10.1. Outbox pseudocode preserving target route

```text
BEGIN DB TRANSACTION
  update business state
  insert outbox(
    event_id = "E-102",
    payload = {...},
    target_exchange = migration_route_for_new_event(),
    state = "PENDING"
  )
COMMIT

ASYNC PUBLISHER:
  for each PENDING row:
    publish to row.target_exchange with messageId=row.event_id
    wait for correlated publisher confirm
    if confirmed and not returned:
        mark row CONFIRMED
    if nack/timeout/connection loss:
        keep row PENDING/UNKNOWN, retry with SAME event_id + target
```

There is no automatic distributed transaction spanning database and RabbitMQ. Because lost confirms trigger outbox replays, consumers must stay idempotent.

## 11. Spring AMQP: versioned topology and deployment configuration

### 11.1. Declaring v2 resources at startup

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class OrdersV2Topology {
    @Bean
    TopicExchange ordersEventsV2() {
        return new TopicExchange("orders.events.v2", true, false);
    }

    @Bean
    Queue ordersCreatedV2() {
        return QueueBuilder.durable("orders.created.q.v2")
            .quorum()
            .build();
    }

    @Bean
    Binding ordersCreatedV2Binding(
            Queue ordersCreatedV2, TopicExchange ordersEventsV2) {
        return BindingBuilder.bind(ordersCreatedV2)
            .to(ordersEventsV2)
            .with("orders.created");
    }
}
```

Spring `RabbitAdmin` declares these v2 beans when connections initialize or recover. **Never keep the v1 queue name while changing `.quorum()`**, which risks `406 PRECONDITION_FAILED`. Manage services holding v1 beans intentionally throughout cutover; deleting v1 on RabbitMQ while old instances still define v1 beans causes them to **redeclare** v1 on reconnect.

### 11.2. Switching via deployment config / feature flags

```yaml
messaging:
  orders:
    publish-exchange: orders.events.v2
    consume-queue: orders.created.q.v2

spring:
  rabbitmq:
    addresses: rmq-a.internal:5672,rmq-b.internal:5672,rmq-c.internal:5672
    virtual-host: orders-prod
    username: orders_app
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 50
```

`messaging.orders.*` are **custom application properties** bound by Java config. Production setups should enforce TLS/AMQPS, CA/hostname validation, and secret management. Setting `publish-exchange` alone does not verify confirms or handle returns; wire confirm callbacks and return handlers explicitly.

### 11.3. Switching listener target via properties

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;

public final class OrdersConsumer {
    private final OrderService orderService;

    public OrdersConsumer(OrderService orderService) {
        this.orderService = orderService;
    }

    @RabbitListener(queues = "${messaging.orders.consume-queue}")
    public void onMessage(Message message, Channel channel)
            throws IOException {
        long tag = message.getMessageProperties().getDeliveryTag();

        // Assumed business method:
        // parses eventId from body, checks unique key / processed_event_id,
        // commits business state + dedup marker in ONE transaction.
        orderService.processOnceFromJson(message.getBody());

        // ACK only after business transaction commits.
        channel.basicAck(tag, false);
    }
}
```

**Do not run v1 and v2 consumers simultaneously when strict global FIFO is required** without a barrier/ordering protocol. On handler errors, configure explicit listener error handling, retries, and DLX instead of auto-ACKing or silently dropping messages. Delivery tags belong strictly to the originating channel and cannot be ACKed on a new channel after reconnect.

### 11.4. Warnings on Spring auto-declaration and ownership

- `RabbitAdmin` can automatically redeclare exchange/queue/binding beans on reconnect.
- Never allow multiple service versions to claim **the same queue name** with conflicting arguments.
- When retiring v1, remove v1 declarations from code/config/Helm/IaC **before or alongside** broker deletion.
- Never try changing queue types by altering a `Queue` bean while keeping its existing name.
- Establish a single **source of truth** for topology rather than letting Kubernetes Operator, Java startup, and manual scripts declare conflicting settings.

## 12. Changing exchange type, routing keys, or sharding queues

### 12.1. Direct → topic exchange

If `orders.routing.v1` is a `direct` exchange, do not redeclare the same name as `topic`. Provision a new exchange:

```java
channel.exchangeDeclare(
    "orders.routing.v2",
    com.rabbitmq.client.BuiltinExchangeType.TOPIC,
    true
);

channel.queueBind(
    "orders.created.q.v2",
    "orders.routing.v2",
    "orders.*");
```

**Verify wildcard semantics:** direct exchanges require an **exact** routing key match, whereas topic exchanges match `*` as one dot-delimited word and `#` as zero or more words. Binding `orders.*` matches `orders.deleted` as well as `orders.created`. Test the full routing matrix rather than copying topic patterns without filtering checks.

### 12.2. Splitting one queue into multiple queues

```text
Before:
orders.events -> orders.work.q (1 hot queue)

After:
orders.events.v2 -> orders.work.region-1.q
                  -> orders.work.region-2.q
                  -> orders.work.region-3.q
```

To route each event to **only one** partition, use deterministic routing keys, hash-based key mapping, or an appropriate exchange plugin; **never** bind three queues to the same key expecting load balancing—the exchange will replicate each message to all three queues.

Plan for:

- Per-key ordering by `orderId`/`customerId`.
- Stable partition mapping or a key-rebalancing plan.
- Consumer group capacity, queue leader distribution, and quorum replica count.
- Per-partition DLX/retry routing and end-to-end `traceId`/`eventId` tracing.
- Per-partition cutover markers when preserving order.

### 12.3. Queue → Stream is not just a storage swap

Streams use `x-queue-type=stream` with offset-based consumption and retention:

- Consumer ACKs do not delete messages from the log.
- Consumers read from explicit offsets/first/last/timestamp; pick the starting offset deliberately.
- Retention policies determine how long/how many bytes stay readable.
- AMQP 0-9-1 clients have limited stream support; the RabbitMQ Stream protocol/client suits high-throughput and replay workloads better.
- Monitoring logic tied to `messages_ready` and destructive dequeue behavior must switch to consumer offset lag tracking.

Never point all v2 consumers at a stream with default offset settings untested: under AMQP stream access, omitting `x-stream-offset` may start at **`next`**, skipping pre-existing backlog!

## 13. Required staging migration tests

| Case | Test method | Expected outcome |
| --- | --- | --- |
| Immutable queue type | Declare classic v1, redeclare same name as quorum | Returns `406 PRECONDITION_FAILED` (or equivalence per special config); **no in-place conversion** |
| Create v2 | Declare `orders.created.q.v2` as quorum | Queue exists as quorum with healthy members/quorum |
| Route v1/v2 | Publish to versioned exchanges with `mandatory=true` | Only intended queue receives message; bad routes trigger returns |
| Freeze publish | Halt broker publishing while keeping outbox writes | V1 queue sees zero new ingress; outbox pending grows cleanly |
| In-flight consumer ACK | Stop consumer v1 while messages are unacked | Unacked messages requeue cleanly without fabricating new events |
| Shovel transfer | Run `on-confirm` Shovel with 100–1,000 events | Source drains, dest grows; event IDs reconcile without data loss |
| Shovel disconnect | Sever destination mid-transfer | Unconfirmed source messages remain unacked; retries may duplicate safely |
| Consumer dedup | Send identical `eventId` across v1 and v2 | Only one business DB transaction commits |
| DLX/retry | Inject poison and expiring messages | V2 policies route properly; no unintended drops |
| Rollback | Flip feature flag back in staging after v2 events processed | Reconciliation/reversal procedure verified rather than blindly flipping config |
| Quorum failover | Cleanly stop one staging node | V2 queue keeps majority; confirms/acks hold contract |
| Stream offset | If v2 is a stream, test first/next/offset reads | Replay history and retention behave as expected |

### 13.1. Reconcile counts using event IDs

Suppose v1 held 50,000 events. After Shovel:

```text
source ready=0, unacked=0
dest ready=50,005

There may be 5 duplicates from network retries, or dest received
extra traffic elsewhere; raw totals alone are INSUFFICIENT.
```

Reconcile using:

- Unique `eventId` sets and expected counts from the source of truth (outbox/event log).
- Payload/correlation metadata samples or hashes.
- Distinct committed business events, duplicate attempts, expirations, and DLQ items.
- Queue counts alongside publish/ack/return/nack/error rates.
- Migration epoch timestamps and out-of-order deliveries.

**Never declare data loss solely from `source + destination` arithmetic mismatches** during active transfers, duplicates, TTL expirations, or multi-bindings; reconcile against the source of truth.

## 14. Go/no-go gates, monitoring, and alerting

### 14.1. Pre-cutover gates

- [ ] V2 resources have verified queue/exchange types, durability/arguments, policies, permissions, and DLX/retry topology.
- [ ] Cluster is healthy, v2 quorum queues have full replicas, and no memory/disk alarms exist.
- [ ] Disk/RAM/FD headroom supports v1+v2 coexistence, transfer/replay, and failover.
- [ ] Publisher feature flag/outbox selects routes deterministically and supports freeze/retry.
- [ ] Consumer v2 supports schema/idempotency, manual ACK, and retry/DLQ.
- [ ] V1 has zero new publishes under Option A; pending confirms/outbox are reconciled.
- [ ] Shovel/bridge uses `on-confirm` with no circular routing back into v1.
- [ ] V1 `ready=0` and `unacked=0` stay flat **if the plan requires full drain**.
- [ ] Mandatory return, unknown confirm, consumer redelivery, and duplicate tests passed in staging.
- [ ] Owner/data steward/operations approved cutover and rollback gates.

### 14.2. Dashboard must display both v1 and v2

| Group | Key metrics |
| --- | --- |
| Routing | Publish rate per exchange version, unroutable returns, mandatory failures |
| Publisher | Confirm ACK/NACK/timeouts, reconnects, pending outbox rows per target |
| Queue | Ready/unacked/bytes, publish/ack/redeliver, consumer count for v1 and v2 |
| Shovel | Status/errors, transfer rate, retries, source/dest in-flight |
| Quorum | Online leader/members, availability, replica sync/catch-up |
| Business | Unique processed event IDs, duplicate hits, DB commits, p95 lag |
| Reliability | DLQ/retry depth, TTL expirations, poison-message backlog |
| Resources | Per-node disk free/headroom, RAM watermark, CPU, FD, disk/network IO |
| Topology | Active bindings, users/permissions, resolved policies, auto-declare conflicts |

Quick RabbitMQ CLI inspection:

```bash
rabbitmqctl -p orders-prod list_queues \
  name type state consumers messages_ready messages_unacknowledged

rabbitmqctl -p orders-prod list_exchanges name type durable
rabbitmqctl -p orders-prod list_bindings
rabbitmq-diagnostics alarms
rabbitmqctl cluster_status
```

With `rabbitmq_prometheus`, scrape **every node** and track version-appropriate queue/connection metrics. Never rely on cluster-wide averages alone: a single node holding v2 replicas may face disk/quorum trouble even when averages look calm.

### 14.3. Explicit rollback markers

```text
PREPARE   -> safe to abort; zero live traffic on v2.
QUIESCE   -> safe to reopen v1 after verifying pending outbox/confirms.
MOVE      -> source partially ACKed: DO NOT simply revert to v1.
CUTOVER   -> v2 processed business events: rollback requires reconciliation.
RETIRE    -> v1 deleted: recovery requires independent data source/backup.
```

Record the **point of no simple rollback** explicitly in the change ticket.

## 15. Rollback and incident recovery during failed cutovers

| Symptom | Likely cause | Safe response |
| --- | --- | --- |
| `PRECONDITION_FAILED` on new app start | App redeclares old queue name with mismatched type/arguments | Stop new release, switch to v2 naming; do not delete v1 to "clear the error" |
| Producer confirm timeouts | Node/network/quorum/resource alarm or unresolved publish | Keep outbox rows, retry idempotently, separate UNKNOWN from NACK |
| Messages never reach v2 | Wrong exchange/routing/binding/vhost/permission | Check returns and routing matrix; pause publishes if data safety is at risk |
| Both v1 and v2 receive identical events | Dual bindings or dual publishes | Remove duplicate route source, rely on dedup; never purge blindly |
| V2 backlog builds; consumers lag | Quorum IO/replication/DB slower than expected | Throttle replay, scale resources appropriately, keep v1 intact |
| Shovel source not draining | Competing consumer, auth failure, or dest error | Stop competing consumers per plan; inspect Shovel status/logs |
| Source drained yet dest holds duplicates | Lost `on-confirm` source ACK or retry | Deduplicate via `eventId`, reconcile DB commits; not data loss |
| V2 quorum unhealthy | Offline replica, disk pressure, cluster partition | Halt cutover, restore quorum; never force-delete members |
| DLQ/retry misbehaving | Missing v2 policy/DLX, rejected messages | Halt release, fix topology, replay carefully |
| Old queue reappears | Java/Spring `RabbitAdmin`/IaC still declaring v1 | Fix source of truth rather than looping deletes |
| Events out of order | Concurrent v1/v2 consumers or late retries | Apply per-key barrier/sequence check; pause consumers if necessary |

### 15.1. Rollback before any live v2 traffic

If v2 is declared yet has processed no live messages:

1. Keep publishers targeting v1.
2. Stop/roll back consumer v2.
3. Keep v1 operating normally.
4. Fix faulty topology code/config; no urgent need to delete v2 immediately.
5. Reschedule cutover after root cause fix.

### 15.2. Rollback after partial backlog migration

**Never just flip publishers back from v2 to v1**: Shovel has likely already ACKed moved messages out of v1, so those events **no longer exist on source**.

Depending on state:

- **Moved, not yet business-committed on v2:** consider a controlled reverse bridge v2 → v1 or redirect consumers to v2 with confirm+dedup; never run bidirectional Shovels that loop.
- **Already business-committed on v2:** reconcile DB business state and `eventId` logs first; any reverse flow must avoid repeating side effects.
- **V1 already deleted:** topology can be recreated from definitions/IaC, while messages require an outbox, event log, or independent backup—not JSON definitions alone.

Every reverse transfer must be **unidirectional with explicit source/dest, idempotency, permissions, and checkpoints**, never launched casually alongside live publishers/consumers on both ends.

### 15.3. When to abort migration immediately

Stop and escalate if:

- V2 loses quorum or any node approaches `disk_free_limit`.
- Source/target counts deviate inexplicably without `eventId` reconciliation.
- Publisher confirm/mandatory return errors spike or outbox drops/stalls pending events.
- DLQ/retries surge unexpectedly or duplicate side effects occur.
- Users/permissions/policies cannot be validated reliably.
- The on-call operator lacks authority or verified means to roll back safely.

**Aborting migration does not mean deleting v2 or purging v1.** Freeze state with evidence, stabilize traffic, and plan the next step calmly.

## 16. Self-check questions and exercises

### Question 1 — Can `queueDeclare` convert a queue's type?

> **No.** Queue type is immutable. Redeclaring an existing name with non-equivalent arguments typically raises `406 PRECONDITION_FAILED`. Provision `q.v2` with the target type from the start.

### Question 2 — Why persist the target exchange inside the outbox record?

> So unconfirmed events **do not flip versions mid-retry** when a feature flag toggles, avoiding split routing and simplifying reconciliation.

### Question 3 — Does Shovel `on-confirm` guarantee business exactly-once delivery?

> **No.** It confirms destination receipt before ACK'ing source, reducing loss risk, yet duplicates still occur if the source ACK is lost. Consumers still require idempotency.

### Question 4 — Does binding v1 and v2 to the same exchange with the same routing key load-balance messages?

> **No.** The exchange routes a copy to **both queues**. Competing-consumer load balancing happens among consumers on one queue, not across separate matching queues.

### Question 5 — Is `messages_ready=0` on v1 enough to delete it?

> **Not yet.** Verify `messages_unacknowledged = 0`, zero active publishers, DLQ/retry status, zero pending Shovels, and owner approval. Pending ACKs can still requeue.

### Question 6 — Which strategy works if producers cannot pause?

> Versioned routing stored in the outbox letting v1 drain independently while v2 handles new events (if ordering trade-offs are acceptable), or **side-effect-free shadow dual-publishing**. Document duplicate and ordering contracts first.

### Question 7 — If v1 was deleted and rollback is needed, can a definitions export restore lost messages?

> **No.** Definitions only restore topology, not messages. Message recovery requires an outbox, event log, independent copy, or verified backup/restore.

### Question 8 — Why keep consumer v2 paused while Shovel drains v1 if global FIFO is required?

> Otherwise newer events could overtake older backlog, and Shovel/consumers would compete or reorder retries. Sequence barriers or draining before starting consumer v2 prevents out-of-order execution.

### Question 9 — A classic v1 queue has `exclusive=true`; how should it move to a durable quorum queue?

> Redesign lifecycle and consumer ownership rather than copying `exclusive`/`auto_delete` flags to quorum. Declare a durable v2 queue with proper semantics and migrate explicitly.

### Question 10 — Is changing `x-queue-type` to `stream` all it takes to migrate a queue to a stream?

> **No.** Streams retain messages and read by offset rather than deleting on ACK. Applications must specify start offsets explicitly and adapt lag/replay behavior.

### Capacity calculation exercise

A classic v1 queue holds **500,000 messages** averaging **2 KiB** payload. It migrates to a 3-replica quorum v2 queue; apply a **1.5x** planning factor over replicated payloads (excluding source WAL/metadata).

```text
Logical payload = 500,000 x 2,048
                = 1,024,000,000 bytes ~= 0.954 GiB

Three replicas  = 3,072,000,000 bytes ~= 2.86 GiB

1.5x reserve    = 4,608,000,000 bytes ~= 4.29 GiB
```

**Answer:** V2 needs at least **4.29 GiB additional headroom across the three replicas** before adding v1 footprint, WAL/indexes, compaction, DLQ, outbox, and `disk_free_limit`. Allocate per-node storage rather than dividing cluster totals blindly onto one PVC.

### Strategy design exercise

Pick the best strategy for each requirement:

| Requirement | Recommendation |
| --- | --- |
| Outbox available, 5-minute publish pause allowed, strict global queue order required | **A:** freeze → move → cutover, gated by ACKs and event IDs |
| Webhook notifications tolerating out-of-order delivery, zero producer pause | **B:** versioned routing, drain v1, parallel v2 consumption with idempotency |
| Validate new schema without risking duplicate emails | **C:** dual-publish to v2 for **side-effect-free shadow validation** |

No single pattern fits every workload. Designs must explicitly cover **event ownership, duplicate handling, ordering, replay, capacity headroom, and rollback**.

## References

- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): queue declarations, `x-arguments`, immutable properties, equivalence, and `406 PRECONDITION_FAILED`.
- [RabbitMQ — Virtual Hosts](https://www.rabbitmq.com/docs/vhosts): default queue type (DQT), metadata, and in-place change limits.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): Raft members, durability, delivery-limit, DLX, and resource trade-offs.
- [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams): stream declaration, retention, `x-stream-offset`, and consumption semantics.
- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges): exchange types, routing, bindings, and topology changes.
- [RabbitMQ — Shovel Plugin](https://www.rabbitmq.com/docs/shovel): consume/republish flow, source ACKs, destination confirms, and use cases.
- [RabbitMQ — Configuring Dynamic Shovels](https://www.rabbitmq.com/docs/shovel-dynamic): `ack-mode=on-confirm`, source/destination URIs, runtime parameters, and lifecycle.
- [RabbitMQ — Blue-Green Upgrade](https://www.rabbitmq.com/docs/blue-green-upgrade): provisioning parallel resources/clusters and cutting over traffic.
- [RabbitMQ — Migrating from Classic Mirrored Queues to Quorum Queues (2025)](https://www.rabbitmq.com/blog/2025/07/29/latest-benefits-of-rmq-and-migrating-to-qq-along-the-way): limits on in-place conversion and blue-green patterns.
- [RabbitMQ — Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms): confirm boundaries, manual acks, and duplicate handling.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): queue metrics, backlog, alarms, and cutover observability.
- [Spring AMQP — Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): declarable beans, `RabbitAdmin`, and automatic topology redeclaration.
- [Spring AMQP — Connection Recovery](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): recovery, auto-declaration, and reliable message processing.

**Remember:** when changing `x-queue-type` or risky exchange topology, **never mutate live resources in place**. Provision a **new versioned topology**, verify routing/permissions/queue types, **route each event down one deterministic path** (or guard duplicates by `eventId`), transfer backlog with destination confirms and source ACKs, and retire v1 only after reconciliation. A successful migration **preserves data and business contracts**, not merely removing old queues from the Management UI.
