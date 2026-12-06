# Differences in Dead-Lettering Guarantees Across Queue Types

## Learning Objectives

By the end of this lesson, you will be able to:

- Distinguish the **source queue**, **Dead Letter Exchange (DLX)**, and **dead-letter target queue (DLQ/parking queue)**, precisely identifying the boundary at which RabbitMQ provides guarantees.
- Explain why **both classic queues and quorum queues default to at-most-once dead-letter transfers**, even when messages are published persistent, the source queue is durable, and the publisher received a confirm ACK.
- Configure a **quorum source queue** using `dead-letter-strategy=at-least-once`, `overflow=reject-publish`, and a valid DLX; describe the internal dead-letter consumer, publisher confirms, and **duplicate** risk at the target.
- Separate **source queue type** (which governs the dead-letter transfer strategy) from **target type** (classic queue, quorum queue, stream — which governs acceptance, storage, and consumption semantics).
- Evaluate tricky cases: **missing bindings**, unavailable DLQ, **loss of quorum**, target queue rejecting publishes, DLX routing to multiple queues, changing policies while dead letters are outstanding, and resource alarms.
- Understand how **RabbitMQ Streams** differ from work queues in retention/offsets, and why a stream **cannot act as a DLX source** like ordinary queues.
- Practice with Java Client, RabbitMQ policies, and Spring AMQP to inspect `x-death`, ACK/NACK, retention, monitoring, retries, and idempotency.

## 1. Real-World Scenario: Billing Rejected, Yet the DLQ Remains Empty

An e-commerce system uses RabbitMQ to deliver `order.created.v1` events from Order Service to Billing Service. A message with malformed JSON is explicitly rejected by the consumer:

```java
long deliveryTag = delivery.getEnvelope().getDeliveryTag();
channel.basicReject(deliveryTag, false); // reject, do not requeue
```

At that exact moment, the node hosting the DLQ is restarting, or the target DLQ is a quorum queue that just lost its replica majority. Billing logs "REJECTED", yet minutes later the operator finds zero messages in the DLQ. Why?

Because a **consumer reject** only settles the delivery on the **source queue without requeuing**. To actually store the message at the destination, RabbitMQ still has to **republish internally from the source queue through the DLX**, route via bindings, and have the target queue accept it. Under **at-most-once dead-lettering**, the source can discard responsibility before having proof that the target received it.

```mermaid
flowchart LR
    P["Order Service<br/>publish + confirm"] --> M{"Main exchange"}
    M --> S[("Billing source queue")]
    S --> C["Billing consumer"]
    C -->|"reject requeue=false"| S
    S -->|"broker dead-letter publish"| X{"DLX"}
    X --> D[("Billing DLQ")]
    D --> O["Investigate / replay"]
    X -.->|"Target did not accept"| F["Can be lost under at-most-once"]
```

**The core question of this lesson is not "which queue is universally safer?"**, rather: *when a message needs to leave a source queue for a dead-letter target, does the source retain responsibility until the target confirms receipt?*

### 1.1. Defining the Checkpoints

| Checkpoint | What Actually Happened | What Is **Not** Proven Yet |
|---|---|---|
| `basic.publish` from Order Service | Publisher sent to exchange | Broker/target queue received and stored it |
| Publisher confirm ACK | Broker confirmed publish per target queue semantics on the **initial publish** | Billing processed it or DLQ will eventually receive it |
| `basic.deliver` to Billing | Message delivered to consumer | DB transaction committed |
| `basic.reject(...,false)` | Consumer asked broker to remove delivery from work queue instead of requeuing | DLQ safely persisted a copy |
| Internal dead-letter publish | Broker routed through DLX | All target queues confirmed, unless explicit protection exists |
| Target confirm in quorum at-least-once DLX | Internal worker observed target queue(s) confirmed | DLQ consumer completed business handling |
| DLQ consumer ACK | DLQ message finished for that consumer | External systems/DB finished if code lacks transactions/idempotency |

### 1.2. A Message Only Dead-Letters With a Valid Trigger

RabbitMQ has four common trigger groups:

1. `basic.reject`/`basic.nack` with `requeue=false` — `x-death.reason=rejected`.
2. Message TTL expired — `expired`.
3. Queue exceeded length limits under a drop policy — `maxlen`.
4. Quorum queue exceeded delivery limit — `delivery_limit`.

Having no DLX does **not** give the source queue an automatic built-in error store. Conversely, having a DLX does **not** turn `basicAck`, `basicNack(...,true)`, or publisher `basic.return` into dead-letter events.

### 1.3. Asking the Right Question About Guarantee Scope

When speaking of "at-least-once dead lettering", we refer strictly to the **internal hop `source queue → DLX → target queue(s)`** under specific prerequisites. It is not a guarantee that:

- Producers publish only once.
- Billing consumers never crash.
- Exactly one copy appears in the DLQ.
- A DLQ worker finishes before any arbitrary deadline.
- Data survives forever even if operators delete queues, swap incompatible policies, or lose the entire cluster.

End-to-end reliability still demands **publisher confirms, manual ACKs, bounded retries, transactional outboxes, idempotent consumers, and DLQ recovery procedures**.

## 2. Quick Comparison Table by **Source Queue Type**

| **Source Queue** Type | Can Act as DLX Source? | Typical Dead-Letter Strategy | When Target Cannot Accept | Notes |
|---|---|---|---|---|
| **Classic queue** | Yes | **At-most-once** | Message may leave source and be lost | Durable + persistent does not turn the DLX hop into at-least-once |
| **Quorum queue, default** | Yes | **At-most-once** | Also risks loss along dead-letter hop | Quorum replication protects source data, **separate** from internal forwarding guarantees |
| **Quorum queue, safe opt-in** | Yes | **At-least-once** when prerequisites hold | Source keeps dead-letter pending, internal worker retries | Possible duplicates at target; requires `reject-publish`, DLX, feature support |
| **RabbitMQ Stream / Super Stream** | **No** in traditional DLX source-queue fashion | Retention + offset/replay; no DLX strategy above | Handle errors via application/stream processing | Do not set `x-dead-letter-exchange` expecting Streams to dead-letter like classic/quorum |

**Easy pitfall:** a **stream can act as a target** of dead-lettering from a quorum source via an exchange when routed appropriately; however, **a stream itself does not support dead-letter exchanges the way a classic/quorum source queue does**.

### 2.1. **Target** Queue Type Is a Separate Axis

| Source → Target | Transfer Strategy at Source | What Target Must Satisfy |
|---|---|---|
| Classic → Classic | At-most-once | Target queue exists; durable/persistent if restart survival is needed |
| Classic → Quorum | At-most-once | Target quorum has enough available replicas to accept publishes |
| Default Quorum → Quorum | At-most-once | Even with quorum at both ends, the hop between them can lose messages |
| At-Least-Once Quorum → Classic | At-least-once with prerequisites | Classic target confirms receipt; consider single-node availability risk |
| At-Least-Once Quorum → Quorum | At-least-once with prerequisites | Target must maintain quorum to confirm; lacking quorum makes source wait |
| At-Least-Once Quorum → Stream | At-least-once with prerequisites and valid route | Stream accepts publish; separate retention/offset and consumer flow apply |

**Transfer safety begins at the source**, never inferred simply because **the target happens to be "quorum"**. Conversely, an at-least-once quorum source **does not give a classic target multi-replica replication** or a stream target infinite retention.

### 2.2. Two Axes to Prevent Architectural Mistakes

```mermaid
flowchart TD
    A{"What is the source type?"}
    A -->|"Classic"| C["Internal at-most-once DLX"]
    A -->|"Quorum"| Q{"Effective strategy?"}
    A -->|"Stream"| S["Not a queue-style DLX source"]
    Q -->|"Default / drop-head"| C
    Q -->|"at-least-once + prerequisites"| L["Retain pending until confirms"]
    C --> T{"Does DLX route to target(s)?"}
    L --> T
    T -->|"Classic"| TC["Classic target: durability/persistence/availability"]
    T -->|"Quorum"| TQ["Quorum target: quorum health"]
    T -->|"Stream"| TS["Stream target: retention/offsets"]
```

## 3. Why Do **Classic Queues** Only Provide At-Most-Once Dead-Letter Transfers?

When a classic source queue hits a dead-letter condition, RabbitMQ **republishes the message through the DLX exchange**. Under the default strategy, that internal publish **does not wait for internal publisher confirms** from all target queues before relinquishing source ownership.

```mermaid
sequenceDiagram
    participant C as Consumer
    participant S as Classic source
    participant X as DLX
    participant D as Target DLQ
    C->>S: basic.reject(requeue=false)
    Note over S: Message removed from work path
    S->>X: Internal republish (does not await target confirm)
    X-->>D: Routed if target is available
    Note over D: May miss receipt if offline / rejecting / unroutable
```

### 3.1. Loss Scenarios

- DLX does not exist when the source dead-letters.
- No binding matches the dead-letter routing key.
- Target classic queue lives on an unavailable node.
- Target quorum queue lacks replica majority to accept safely.
- Target hit its limit and uses `overflow=reject-publish`.
- Network partition or mid-transfer failure occurs.

In all these scenarios, the classic source may already have dropped the message while the target holds no copy. You must **monitor and investigate**, rather than assuming "empty DLQ means zero errors".

### 3.2. How Much Do Durable Queues and Persistent Messages Solve?

```text
Durable classic source + persistent message:
  helps preserve the message at the source per durability mechanics.

At-most-once source dead-lettering:
  does not wait for target confirmation on internal republish.

Durable target + persistent:
  helps IF the message actually arrived at the target,
  but cannot rescue a failed transfer hop.
```

**Publisher confirm ACKs** from the initial publish also do not confirm the **subsequent dead-lettering hop**. Every boundary requires its own protection.

### 3.3. Is There No Equivalent Opt-In Flag on Classic Queues?

Per current RabbitMQ documentation, **internal at-least-once dead-lettering is a feature for quorum source queues**, not an arbitrary toggle on classic sources. If operations must stay on classic sources yet need stronger transfer reliability, consider an **application-level pattern**:

- Consumer republishes to a retry/parking exchange using publisher confirms/returns and **ACKs the original message only after confirmation**.
- Persist transfer/retry intent into a durable outbox and have a worker publish from the outbox.
- Accept potential **duplicates** (target accepted, source ACK lost) and enforce idempotency.

**Never call client-side republishing broker "at-least-once DLX".** It carries distinct failure windows and operational responsibilities.

## 4. **Quorum Sources**: Replication Does Not Automatically Upgrade the Dead-Letter Strategy

Quorum queues use Raft-based replication to protect messages within quorum limits and conditions. With publisher confirms, publishes confirm according to queue replication semantics. With manual consumer ACKs, unfinished deliveries redeliver if connections/channels drop.

However, **quorum queues still default to `dead-letter-strategy=at-most-once`**. This is a deliberate design choice to prevent the source from holding dead letters unboundedly when targets fail, limiting resource exhaustion risk.

### 4.1. Crucial Counterexample

```text
Source = quorum, full replicas, healthy
Target = quorum, currently lacking quorum
Dead-letter-strategy = at-most-once (default)

Source consumer calls reject requeue=false
  → Source forwards to DLX without waiting for internal confirms
  → Target cannot confirm because it lacks quorum
  → Message can be lost in transit
```

**Having quorum queues on both ends does not turn transfers between them into a distributed transaction.**

### 4.2. When Is Default At-Most-Once Still Appropriate?

Some dead letters are informational or reconstructible upstream (telemetry, best-effort metrics) and are not worth risking source queue blockage when a target goes down. In those cases, at-most-once can be an **intentional choice** paired with:

- Explicit documentation of what data may drop across the dead-letter hop.
- Basic alerting on DLX/targets.
- Upstream reconciliation workflows when needed.
- Matching SLOs and recovery ownership.

For invoicing, money movement, or non-reconstructible business events, **never assume at-most-once suffices merely because the source is a quorum queue**.

## 5. How Does **Quorum At-Least-Once Dead Lettering** Work?

When the source queue is a quorum queue **and the at-least-once strategy is effective**, RabbitMQ runs an **internal dead-letter consumer** on behalf of the source to republish dead-lettered messages.

Unlike at-most-once:

1. Dead-lettered messages **remain responsibly retained in the source quorum queue**.
2. The internal dead-letter consumer reads those messages.
3. It republishes via the DLX to target queue(s) using internal **publisher confirms**.
4. Only after **all routed target queues confirm** does the internal worker finish settling the message at the source.
5. If unroutable or a target fails to confirm, the worker **retries periodically**; messages stay retained at the source.

```mermaid
sequenceDiagram
    participant C as Billing Consumer
    participant S as Quorum Source
    participant W as Internal DL Worker
    participant X as DLX
    participant D1 as Classic DLQ
    participant D2 as Quorum Audit DLQ
    C->>S: basic.reject(requeue=false)
    Note over S: Retains responsibility for dead letter
    S-->>W: Pull pending dead letter
    W->>X: Internal broker publish
    X-->>D1: Route
    X-->>D2: Route
    D1-->>W: Publisher confirm ACK
    Note over D2: Temporarily unavailable / unconfirmed
    W->>X: Retry publish as needed
    X-->>D2: Route again
    D2-->>W: Publisher confirm ACK
    W->>S: Acknowledge internal transfer
    Note over S: Settles at source only after confirms
```

**This diagram is a conceptual model**, not a literal packet trace of internal AMQP frames. No client API lets Billing manually "ACK the DLX" on behalf of the internal worker; confirms on this hop are handled internally by the broker.

### 5.1. Why Must It Wait for **All** Targets?

A DLX (`topic`/`direct`/`fanout`) can route one dead letter to multiple targets. For example:

```text
Source Quorum Q
      |
      v
   Fanout DLX
    /      \
DLQ Audit  DLQ Recovery
  ACK        Not ACKed
```

If Recovery fails to confirm, the source **is not considered done forwarding**, even though Audit already received the message. When the internal worker retries, **Audit may receive a duplicate** upon redelivery.

Never add extra "just in case" bindings without evaluating all targets: every extra target introduces **availability, quota, storage, and idempotency dependencies** onto the source's transfer path.

### 5.2. At-Least-Once **Transfer**, Not Exactly-Once **Delivery**

Suppose a classic target DLQ accepts `evt-9001`, yet the confirm is lost due to leader failover or network interruption. The source still sees an **ambiguous transfer outcome**, so the internal worker may republish.

```text
Source holds evt-9001
  → Target receives evt-9001
  → Confirm never reaches internal worker
  → Retry
  → Target receives evt-9001 a second time
  → Both may be observed by DLQ consumer
```

**Success of at-least-once DLX does not eliminate duplicates.** Deduplication must rely on `eventId`/business keys and unique constraints/outboxes in DLQ-processing applications.

### 5.3. What If the DLX Does Not Exist or Is Unroutable?

When properly configured for at-least-once, the source retains dead letters and the internal worker retries when:

- The DLX does not exist.
- The routing key matches no target queue (analogous to an unroutable `mandatory` publish).
- Any one of multiple targets cannot confirm.
- A target rejects the publish because it is full or lost quorum.

Meanwhile, those exact failures under **at-most-once** can evict the message from the source without reaching any destination.

### 5.4. Internal Does Not Mean Free of Resource Cost

Each source quorum queue with at-least-once enabled runs an **internal dead-letter consumer** hosted on the queue's leader node. Per RabbitMQ documentation, this worker **keeps the bodies of in-flight dead letters in memory**, defaulting to **prefetch 32 messages** to bound in-flight items awaiting confirms; when ultra-high dead-letter throughput is needed, the broker offers a specialized setting `dead_letter_worker_consumer_prefetch`.

**Do not confuse this 32 with Billing consumer prefetch.** It belongs to the **internal dead-letter worker**, not your application's `channel.basicQos(32)`. Never raise this arbitrarily while the DLQ is down: enlarging the buffer does not fix routing/replication outages and increases memory pressure.

### 5.5. When Can Transfer Be Considered Confirmed?

With a healthy, properly configured at-least-once source quorum queue:

```text
Consumer reject/NACK (no requeue)
    → message waits for forwarding at source
    → worker publishes through DLX
    → all targets confirm
    → source completes dead-letter transfer
```

At that final boundary, the broker holds confirm evidence that targets **accepted the message**. It **does not prove** any DLQ worker fixed the schema or business failure; the message might still sit ready in parking for days.

## 6. Mandatory Prerequisites for Quorum At-Least-Once DLX

Per [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues), enabling at-least-once on a **source quorum queue** requires satisfying all of these simultaneously:

| Prerequisite | Required Value | Why It Matters |
|---|---|---|
| Source queue type | **`quorum`** | Internal confirmed transfer only exists on quorum sources |
| Dead-letter strategy | **`at-least-once`** | Default remains `at-most-once` |
| Overflow strategy | **`reject-publish`** | `drop-head` is incompatible with at-least-once DLX |
| Dead-letter exchange | Valid `dead-letter-exchange` | Broker must know where to republish |
| Stream feature support | `stream_queue` feature flag enabled if version requires | Implementation dependency; modern clusters usually enable it |
| Target topology | DLX exists, matching bindings, target queue ready | Otherwise source retains messages without completing transfer |
| Source capacity | Recommended `max-length`/`max-length-bytes` + monitoring | Pending dead letters count against resource limits |

`dead-letter-routing-key` is not mandatory in every topology: if omitted, the broker falls back to existing message routing keys. Still, with direct DLXs and shared sources, **explicitly specifying routing keys helps avoid binding mistakes**.

### 6.1. Why Is `overflow=reject-publish` Mandatory?

Default `drop-head` can evict older messages to make room for incoming publishes. That contradicts requiring the source to **preserve unconfirmed dead letters**. Therefore:

```text
Quorum source
dead-letter-strategy = at-least-once
overflow             = drop-head

=> at-least-once has NO effect; falls back to at-most-once.
```

Even **if you have not configured `max-length`**, RabbitMQ documentation explicitly states **`drop-head` is incompatible**, so you cannot say "my queue has no length cap, so skipping `overflow` is fine".

Correct setup:

```text
Quorum source
dead-letter-strategy = at-least-once
overflow             = reject-publish
dead-letter-exchange = lab.dlg.dead

=> Can use at-least-once transfer if all other prerequisites pass.
```

### 6.2. Why Does `reject-publish` Affect Producers?

When a source queue hits its cap with `overflow=reject-publish`, the broker **rejects new publishes** rather than dropping existing items. When a quorum source holds many pending dead letters because targets are unavailable, this limit can trigger earlier than expected.

Producers must:

- Enable **publisher confirms** and treat NACK/timeout as failed or uncertain outcomes.
- Maintain a transactional outbox/backoff retry preserving `eventId`.
- Cap in-flight items/publish rates to prevent retry storms.
- Monitor queue depth, pending dead-letter backlogs, disk usage, and target downtime.

**At-least-once DLX prioritizes preserving messages**, not unconditional write availability. That is an **intentional trade-off**.

### 6.3. `stream_queue` Feature Flag and Compatibility

Quorum source at-least-once DLX relies internally on capabilities linked to the `stream_queue` feature flag. On certain older clusters, operators must check/enable this flag if disabled.

**This does not mean** the source became a RabbitMQ Stream or that the DLQ must be a Stream. The source remains `x-queue-type=quorum`, while targets may be classic, quorum, or stream. Refer directly to [Quorum Queues — Activating at-least-once Dead Lettering](https://www.rabbitmq.com/docs/quorum-queues).

### 6.4. Verify **Effective** Configuration, Not Only Policy Files

RabbitMQ supports policies and optional queue arguments. If an application already declared `x-dead-letter-exchange`, `x-overflow`, or `x-dead-letter-strategy` directly on the queue, those queue arguments can **take precedence over user policies**.

Always inspect:

1. Does the source queue actually have `type=quorum`?
2. Which policy matches (and is a higher-priority policy overriding it)?
3. Which `x-arguments` were hardcoded at creation?
4. Is effective overflow truly `reject-publish`?
5. Do the DLX, bindings, and target queues actually exist?
6. Does your RabbitMQ version/feature-flag state support it?

Never assume "at-least-once is active" solely because `set_policy` returned exit code 0.

## 7. Failure Scenarios: How Do the Two Strategies Differ?

| Failure at Dead-Letter Time | **At-Most-Once** (classic / default quorum) | Eligible **Quorum At-Least-Once** |
|---|---|---|
| DLX does not exist | Message may be lost | Source retains pending and retries |
| DLX exists without matching binding | Message may be lost | Source holds until routing is fixed |
| Target classic queue node down | Message may be lost | Internal worker awaits target confirm |
| Target quorum queue lost quorum | Message may be lost | Source holds pending, transfer incomplete |
| Target overflow `reject-publish` | Message may be lost | Source holds pending; target needs recovery/space |
| One of multiple targets failed to ACK | No source retention guarantee | Source waits for **all** routed targets |
| Internal confirm outcome ambiguous | No confirmed retry guarantee | Can retry and emit **duplicates** |
| DLQ down for an extended period | Source usually dropped messages already | Source may fill up and block new publishers |
| Operator reverts strategy to at-most-once | No pending safety retention | **May immediately delete unconfirmed pending dead letters** |
| Source/cluster deleted or destroyed | No recovery from deletion | At-least-once cannot rescue intentional deletions |

### 7.1. Guarantees Always Carry Assumptions

No strategy guarantees "messages can never be lost under any circumstance". For example:

- Operator deletes the source queue or purges data.
- Broker loses all replicas/disks beyond recovery.
- Policies are altered while dead letters are pending.
- DLQ has a very short TTL and deletes messages right after confirming receipt.
- Operator runs an auto-ACKing DLQ consumer without persisting evidence first.

At-least-once protects the **delivery to targets** hop while cluster/topology/strategy assumptions hold; it does not replace backups, least-privilege access, or incident response.

## 8. Hazards of Changing Policies While Dead Letters Await Confirmation

On quorum sources, RabbitMQ permits modifying dead-letter strategies via supported policies/arguments. Yet **configuration edits are not always harmless**.

### 8.1. Switching Directly From At-Least-Once to At-Most-Once

```text
T0: Quorum source running at-least-once
T1: Target DLQ down; 120 dead letters awaiting confirmation
T2: Operator changes dead-letter-strategy to at-most-once
T3: Dead letters not yet confirmed by all targets
    can be DELETED from the source per RabbitMQ semantics.
```

"Turning off safe mode to clear the queue" can convert a recoverable jam into **permanent data loss unrecoverable from the source**.

### 8.2. Indirect Impact via `overflow`

```text
dead-letter-strategy = at-least-once
overflow             = reject-publish

Operator changes overflow -> drop-head

=> at-least-once loses effect;
   unconfirmed outstanding dead letters may be evicted.
```

This is why you cannot approve these two policy keys in isolation during change reviews. Whenever changing `overflow`, inspect **dead-letter policies** and pending transfers.

### 8.3. Safe Modification Procedure

1. Inspect queue type, effective policy/arguments, DLX, bindings, and target health.
2. Measure pending dead-letter messages and backlog using broker metrics/logs.
3. Determine whether targets fail confirms due to quorum loss, limits, or missing bindings.
4. Prefer **fixing the target to drain pending items** while keeping at-least-once active, rather than downgrading strategy.
5. If forced to downgrade strategy, record explicit **data-loss sign-off**, audit logs, and upstream reconciliation/replay plans.
6. Verify post-change outcomes by `eventId` and business state — never queue depth alone.

**Never list switching strategy to at-most-once in runbooks as a "safe default emergency fix".**

## 9. What Do **Classic**, **Quorum**, or **Stream** Targets Mean?

At-least-once DLX governs waiting for **target acceptance**; afterward, each target manages storage and consumption via its own mechanics. Evaluate **two consecutive layers**:

```text
Layer A: Source -> DLX -> Target accepted
         (dead-letter transfer guarantee)

Layer B: Target persists message & worker processes it
         (durability + retention + consumption guarantee)
```

### 9.1. Classic DLQ as Target

A classic DLQ is an ordinary RabbitMQ queue:

- Can be declared durable or non-durable.
- Supports `max-length`, TTL, overflow, etc.
- Does not replicate across nodes under modern quorum consensus semantics.
- When a quorum source uses at-least-once, the internal worker can await the classic target's confirm.

**Important:** a classic target can ACK the publish, only for the message to be removed later by TTL/purge or lost if that node crashes unrecoverably. Once confirmed, the source discards its copy, so **forever persistence is not guaranteed**.

### 9.2. Quorum DLQ as Target

A quorum DLQ replicates via quorum consensus; publisher confirms verify that the target persisted the message per replication semantics.

If the quorum DLQ lacks healthy quorum:

```text
At-least-once source quorum
         ↓
DLX route
         ↓
Target quorum loses majority
         ↓
No successful target publisher confirm
         ↓
Source keeps holding pending dead letters
```

This design improves **data safety** once the target recovers, in exchange for disk pressure and rejected new publishes at the source.

**Do not misunderstand:** if both source and target are quorum queues yet the source uses **at-most-once**, losing quorum on the target can still drop messages in transit.

### 9.3. RabbitMQ Stream as Target

A RabbitMQ Stream is an **append-only log with retention/offsets**, lacking work-queue "ACK deletes message" semantics. A stream can serve as a **dead-letter target** from a quorum source when routed through an appropriate exchange.

When a target stream receives an event:

- It appends to the log under retention rules (age, size).
- Stream consumers track offsets/checkpoints and can replay within retention.
- Stream receipt **does not mean** downstream workers processed the event.
- Once retention expires or an operator deletes the stream, the source no longer keeps already-transferred messages.

**The reverse is not symmetric:** a stream itself **does not support classic/quorum DLX source semantics**. To handle poison records read from a stream, design **application-managed retry/error streams, offset tracking, and checkpoints**, rather than calling `basicReject(...,false)` expecting work-queue DLX routing.

### 9.4. Two-Dimensional Matrix

| Source Strategy | Target Classic | Target Quorum | Target Stream |
|---|---|---|---|
| Classic at-most-once | Hop may lose message; target stores per classic durability | Hop may lose message if target lacks quorum | Hop may lose message; log retention once accepted |
| Quorum at-most-once | Still risks hop loss | Still risks hop loss despite quorum on both ends | Still risks hop loss |
| Quorum at-least-once | Awaits classic confirm; possible duplicates | Awaits quorum confirm; source may block if quorum lost | Awaits stream confirm; consumers manage offsets/retention |

**Target selection never replaces source strategy selection.** Picking a quorum target does not "upgrade" a classic source's transfer path.

## 10. Message Persistence Across Dead-Letter Boundaries

One subtle detail causes data loss across broker restarts:

> A quorum source queue persists messages to disk per quorum semantics **even if the producer marked them transient**. Yet during dead-lettering, the **original delivery mode is preserved**; if the destination needs restart survival, both target durability and message delivery mode matter.

### 10.1. Easy-to-Misread State

```java
// Producer sends transient:
AMQP.BasicProperties properties =
        new AMQP.BasicProperties.Builder()
                .deliveryMode(1) // non-persistent
                .messageId("evt-101")
                .build();
```

The message stays safely stored inside the quorum source per quorum mechanics, yet upon reaching a **classic DLQ**, its original delivery mode remains non-persistent. **Never infer from "quorum source" that a transient message inside a classic DLQ survives every restart.**

### 10.2. Configuring Properties for Critical Work

```java
AMQP.BasicProperties properties =
        new AMQP.BasicProperties.Builder()
                .deliveryMode(2) // PERSISTENT
                .contentType("application/json")
                .messageId(eventId)
                .build();
```

To minimize loss risk at classic targets:

1. Declare the target queue durable.
2. Publish initially with **`deliveryMode=2` (persistent)**.
3. Configure the right dead-letter transfer strategy at the source.
4. Use publisher confirms and track routing/returns on initial publishing.
5. Maintain dedicated monitoring/backup/retention on the DLQ rather than relying on the source.

**Persistent + durable still does not eliminate at-most-once hop failure windows.**

### 10.3. Illustrative Matrix

| Source | Initial Delivery Mode | Classic Target | Risk |
|---|---|---|---|
| Quorum at-least-once | 1 (transient) | Durable | Transfer confirmed, yet stored target message lacks persistent durability guarantee |
| Quorum at-least-once | 2 (persistent) | Durable | Better post-transfer durability, though duplicate/replay concerns remain |
| Quorum at-most-once | 2 (persistent) | Durable | Can be lost **before reaching target** |
| Classic at-most-once | 2 (persistent) | Durable | Also risks loss along the DLX hop |

Never label row 2 as **exactly-once**: targets can still receive duplicates on source transfer retries, and business workers may retry.

## 11. `x-death` and Distinct Duplicate Sources

RabbitMQ attaches dead-letter history metadata, typically:

- `x-death`: entries compacted by `(queue + reason)` pair.
- `x-first-death-*`: queue/exchange/reason of the first dead-lettering.
- `x-last-death-*`: queue/exchange/reason of the latest dead-lettering where supported.

Common reasons include `rejected`, `expired`, `maxlen`, `delivery_limit`.

### 11.1. Illustrative `x-death` Example

```json
{
  "headers": {
    "x-first-death-queue": "lab.dlg.quorum.safe",
    "x-first-death-reason": "rejected",
    "x-death": [
      {
        "queue": "lab.dlg.quorum.safe",
        "reason": "rejected",
        "count": 1,
        "exchange": "lab.dlg.main"
      }
    ]
  }
}
```

**This is purely JSON visualization.** Java Client delivers `x-death` as AMQP header `Map`/`List` structures with AMQP-specific field types, not a JSON document.

### 11.2. Duplicates **Do Not Necessarily Increment `x-death.count`**

Distinguish:

1. **Consumer redelivery:** source redelivers unACKed delivery, not necessarily dead-lettered yet.
2. **Publisher retry:** producer resends the same `eventId` after confirm timeout; broker may hold two published copies.
3. **Quorum DLX internal retry:** internal worker republishes the same dead letter after missing target confirm; target may hold two copies.
4. **Operator replay:** operator republishes messages from the DLQ to the main exchange.

`x-death.count` records broker dead-letter events per queue/reason; it is **not** a unified counter across those four duplicate types. Track `eventId`, unique constraints, and application retry state.

### 11.3. Reading History in Java

```java
Map<String, Object> headers = delivery.getProperties().getHeaders();
if (headers != null) {
    Object rawHistory = headers.get("x-death");
    Object firstReason = headers.get("x-first-death-reason");
    System.out.printf(
            "event=%s first=%s history=%s%n",
            delivery.getProperties().getMessageId(),
            firstReason, rawHistory);
}
```

This is a **callback fragment** given a delivered `delivery`; do not blindly cast headers to JSON strings. Log minimal IDs/reasons instead of payloads containing customer data.

### 11.4. Target Deduplication

When DLQ triage workers trigger side effects (creating tickets, writing audit records, mutating workflow states), enforce:

```sql
CREATE TABLE handled_dead_letters (
    consumer_group VARCHAR(80) NOT NULL,
    event_id VARCHAR(160) NOT NULL,
    action VARCHAR(50) NOT NULL,
    handled_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_group, event_id, action)
);
```

Proper keys depend on domain contracts: if one event performs **multiple distinct actions**, keying by `eventId` alone breaks. Conversely, if two distinct `eventId`s could create the same business ticket, enforce a **unique business key** to block duplicate side effects.

**Deduplication is an application consumer responsibility, not an automatic DLX property.**

## 12. RabbitMQ Policy Example: Three Source Queues, One DLX

We exercise three source queues:

- `lab.dlg.classic.work`: classic source, at-most-once DLX.
- `lab.dlg.quorum.default`: quorum source, **default at-most-once**.
- `lab.dlg.quorum.safe`: quorum source, **explicitly enabled at-least-once**.

Three messages travel under three distinct routing keys through **one direct DLX**:

```mermaid
flowchart LR
    P["Java publisher"] --> M{"lab.dlg.main"}
    M -->|"job.classic"| C[("classic.work")]
    M -->|"job.default"| QD[("quorum.default")]
    M -->|"job.safe"| QS[("quorum.safe")]
    C -->|"At-most-once"| D{"lab.dlg.dead"}
    QD -->|"At-most-once"| D
    QS -->|"At-least-once"| W["Internal DL worker + confirms"]
    W --> D
    D -->|"dead.classic"| PC[("parking.classic<br/>classic")]
    D -->|"dead.default"| PD[("parking.default<br/>classic")]
    D -->|"dead.safe"| PS[("parking.safe<br/>quorum")]
```

**Distinctions:**

- Source `quorum.default` is still a quorum queue, yet **confirmed DLX transfer is not enabled**.
- Target `parking.safe` is a quorum queue to demonstrate quorum receiving from DLX; it is **not a requirement** for `quorum.safe` to perform at-least-once transfer.
- The lab intentionally **omits binding `dead.safe` initially** to observe the safe source retaining pending items, then binds it to finish. Only try this in an **isolated lab vhost with zero live data**.

### 12.1. Create Topology Before Applying Policies

The Java program below provides a `setup` mode creating exchanges, source queues, parking queues, and classic/default bindings. **No DLX policy/arguments exist on sources right after `setup`**; apply the policies below **before running `publish`/`reject`**.

### 12.2. Three Policies Matching Exact Source Names

Commands below assume a shell running `rabbitmqctl`. In PowerShell, JSON escaping differs; use Management UI/API or quote for your exact shell.

```bash
# 1. Classic source: default at-most-once internal transfer.
rabbitmqctl set_policy -p rabbitmq_lab dlg-classic \
  '^lab[.]dlg[.]classic[.]work$' \
  '{"dead-letter-exchange":"lab.dlg.dead","dead-letter-routing-key":"dead.classic"}' \
  --apply-to queues

# 2. Quorum source with default at-most-once.
rabbitmqctl set_policy -p rabbitmq_lab dlg-quorum-default \
  '^lab[.]dlg[.]quorum[.]default$' \
  '{"dead-letter-exchange":"lab.dlg.dead","dead-letter-routing-key":"dead.default"}' \
  --apply-to queues

# 3. Quorum source with at-least-once + reject-publish.
rabbitmqctl set_policy -p rabbitmq_lab dlg-quorum-safe \
  '^lab[.]dlg[.]quorum[.]safe$' \
  '{"dead-letter-exchange":"lab.dlg.dead","dead-letter-routing-key":"dead.safe","dead-letter-strategy":"at-least-once","overflow":"reject-publish","max-length":10000}' \
  --apply-to queues
```

Notes:

- Policy 3 **only protects safely if the source is truly quorum** and the cluster supports at-least-once DLX; verify `stream_queue` feature support if version requires.
- `max-length=10000` illustrates source bounding, **not a universal recommendation**. When targets go down, pending dead letters consume this cap and producers may start seeing rejections.
- In production, configure regexes, policy priorities, and permissions via controlled infrastructure configs. Never apply broad `.*` patterns on shared vhosts.
- If a queue with the same name was already declared with hardcoded `x-overflow=drop-head` or `x-dead-letter-exchange`, a new policy might not behave as expected; **inspect effective config** before testing.

### 12.3. Do Not Use Policies to Change Queue Type

`x-queue-type` is fixed at queue declaration; you cannot convert classic → quorum merely by changing a DLX policy. Redeclaring an existing queue name with incompatible types/arguments throws `PRECONDITION_FAILED`.

Migration requires data drain/transfer plans, orderly stopping of consumers/publishers, and backlog checks; **never delete queues holding critical data** just to run a demo.

### 12.4. Commands to Inspect Policies and Topology

Assuming broker container `rabbitmq-lab`:

```powershell
docker exec rabbitmq-lab rabbitmqctl list_policies -p rabbitmq_lab
docker exec rabbitmq-lab rabbitmqctl list_exchanges -p rabbitmq_lab name type durable
docker exec rabbitmq-lab rabbitmqctl list_bindings -p rabbitmq_lab source_name destination_name routing_key
docker exec rabbitmq-lab rabbitmqctl list_queues -p rabbitmq_lab name type consumers messages_ready messages_unacknowledged
```

**Listing policies does not automatically prove a policy is effective on a queue.** Inspect queue details/effective arguments via Management UI/API and match names/vhosts/types.

## 13. Java Client — Build Topology, Publish, Reject, Fix Binding, and Inspect

This lab uses **Java 17+**, `com.rabbitmq:amqp-client`, AMQP 0-9-1 at `localhost:5672`, vhost `rabbitmq_lab`, user `lab_student` with matching permissions. Password comes from `RABBITMQ_PASSWORD`.

### 13.1. Multi-Mode Program

To avoid proliferating helper classes, one entrypoint supports all modes:

```text
DlxGuaranteeLab setup
DlxGuaranteeLab publish
DlxGuaranteeLab reject
DlxGuaranteeLab inspect
DlxGuaranteeLab bind-safe
DlxGuaranteeLab inspect
```

Do not run `publish`/`reject` **before applying the policies in Section 12**, otherwise unconfigured sources may **evict messages without a target**.

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.concurrent.atomic.AtomicInteger;

public class DlxGuaranteeLab {
    static final String MAIN = "lab.dlg.main";
    static final String DLX = "lab.dlg.dead";

    static final String SRC_CLASSIC = "lab.dlg.classic.work";
    static final String SRC_DEFAULT = "lab.dlg.quorum.default";
    static final String SRC_SAFE = "lab.dlg.quorum.safe";

    static final String PARK_CLASSIC = "lab.dlg.parking.classic";
    static final String PARK_DEFAULT = "lab.dlg.parking.default";
    static final String PARK_SAFE = "lab.dlg.parking.safe";

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: setup|publish|reject|inspect|bind-safe");
        }
        String password = System.getenv("RABBITMQ_PASSWORD");
        if (password == null || password.isBlank()) {
            throw new IllegalStateException("Missing RABBITMQ_PASSWORD");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("rabbitmq_lab");
        factory.setUsername("lab_student");
        factory.setPassword(password);
        factory.setRequestedHeartbeat(20);

        try (Connection conn = factory.newConnection();
             Channel ch = conn.createChannel()) {
            switch (args[0]) {
                case "setup" -> setup(ch);
                case "publish" -> publish(ch);
                case "reject" -> reject(ch);
                case "inspect" -> inspect(ch);
                case "bind-safe" -> bindSafe(ch);
                default -> throw new IllegalArgumentException(args[0]);
            }
        }
    }

    static void setup(Channel ch) throws Exception {
        ch.exchangeDeclare(MAIN, BuiltinExchangeType.DIRECT, true);
        ch.exchangeDeclare(DLX, BuiltinExchangeType.DIRECT, true);

        // Source types declared explicitly, independent of vhost defaults.
        ch.queueDeclare(SRC_CLASSIC, true, false, false,
                Map.of("x-queue-type", "classic"));
        ch.queueDeclare(SRC_DEFAULT, true, false, false,
                Map.of("x-queue-type", "quorum"));
        ch.queueDeclare(SRC_SAFE, true, false, false,
                Map.of("x-queue-type", "quorum"));

        ch.queueBind(SRC_CLASSIC, MAIN, "job.classic");
        ch.queueBind(SRC_DEFAULT, MAIN, "job.default");
        ch.queueBind(SRC_SAFE, MAIN, "job.safe");

        // Targets separated to observe each source cleanly.
        ch.queueDeclare(PARK_CLASSIC, true, false, false,
                Map.of("x-queue-type", "classic"));
        ch.queueDeclare(PARK_DEFAULT, true, false, false,
                Map.of("x-queue-type", "classic"));
        ch.queueDeclare(PARK_SAFE, true, false, false,
                Map.of("x-queue-type", "quorum"));

        ch.queueBind(PARK_CLASSIC, DLX, "dead.classic");
        ch.queueBind(PARK_DEFAULT, DLX, "dead.default");

        // Intentionally DO NOT bind PARK_SAFE for dead.safe yet:
        // test safe retention when unroutable, then run bind-safe.
        System.out.println(
                "Setup complete; apply policies before publish/reject.");
    }

    static void bindSafe(Channel ch) throws Exception {
        ch.queueBind(PARK_SAFE, DLX, "dead.safe");
        System.out.println("Bound dead.safe -> parking.safe");
    }

    static void publish(Channel ch) throws Exception {
        AtomicInteger returned = new AtomicInteger();
        ch.addReturnListener((code, reason, exchange, routingKey,
                              properties, body) -> {
            returned.incrementAndGet();
            System.err.printf(
                    "RETURN %s: %s%n", routingKey, reason);
        });
        ch.confirmSelect();

        send(ch, "job.classic", "dlg-classic-001");
        send(ch, "job.default", "dlg-default-001");
        send(ch, "job.safe", "dlg-safe-001");

        ch.waitForConfirmsOrDie(10_000);
        if (returned.get() != 0) {
            throw new IllegalStateException(
                    "Unroutable original publish: " + returned.get());
        }
        System.out.println("Three source publishes broker-confirmed");
    }

    static void send(Channel ch, String key, String id)
            throws Exception {
        String json = """
                {"eventId":"%s","schemaVersion":1}
                """.formatted(id);
        AMQP.BasicProperties props =
                new AMQP.BasicProperties.Builder()
                        .messageId(id)
                        .contentType("application/json")
                        .contentEncoding("utf-8")
                        .deliveryMode(2) // PERSISTENT: crucial for classic DLQ
                        .build();
        ch.basicPublish(
                MAIN, key, true, props,
                json.getBytes(StandardCharsets.UTF_8));
    }

    static void reject(Channel ch) throws Exception {
        rejectExpected(ch, SRC_CLASSIC, "dlg-classic-001");
        rejectExpected(ch, SRC_DEFAULT, "dlg-default-001");
        rejectExpected(ch, SRC_SAFE, "dlg-safe-001");
    }

    static void rejectExpected(
            Channel ch, String queue, String expectedId)
            throws Exception {
        GetResponse delivery = ch.basicGet(queue, false);
        if (delivery == null) {
            System.out.println("No ready message: " + queue);
            return;
        }
        long tag = delivery.getEnvelope().getDeliveryTag();
        String observedId = delivery.getProps().getMessageId();
        if (!expectedId.equals(observedId)) {
            // Avoid discarding messages from prior runs/teammates.
            ch.basicNack(tag, false, true);
            throw new IllegalStateException(
                    "Unexpected message on " + queue + ": " + observedId);
        }
        ch.basicReject(tag, false);
        System.out.printf(
                "REJECT source=%s event=%s%n", queue, expectedId);
    }

    static void inspect(Channel ch) throws Exception {
        inspectOne(ch, PARK_CLASSIC);
        inspectOne(ch, PARK_DEFAULT);
        inspectOne(ch, PARK_SAFE);
    }

    static void inspectOne(Channel ch, String queue) throws Exception {
        GetResponse msg = ch.basicGet(queue, false);
        if (msg == null) {
            System.out.println(queue + " empty");
            return;
        }
        long tag = msg.getEnvelope().getDeliveryTag();
        try {
            String id = msg.getProps().getMessageId();
            Map<String, Object> headers = msg.getProps().getHeaders();
            System.out.println("QUEUE=" + queue + " ID=" + id);
            System.out.println("x-death=" +
                    (headers == null ? null : headers.get("x-death")));
            System.out.println("BODY=" + new String(
                    msg.getBody(), StandardCharsets.UTF_8));
        } finally {
            // Lab inspector: preserve message for investigation.
            // Never loop poll/requeue like this in production.
            ch.basicNack(tag, false, true);
        }
    }
}
```

### 13.2. Intentional Limitations of the Java Lab

- `basicGet(...,false)` is used **solely to trigger rejection deterministically**, not recommended for high-rate polling in production. `basic.qos` does not throttle `basic.get` like push consumers.
- `setup` deliberately omits hardcoded `x-dead-letter-exchange` on queues because policies manage DLX settings. Modifying policies won't be blocked by hardcoded demo arguments.
- `reject` checks `messageId` before rejecting to avoid rejecting stale messages. Ensure a clean queue/vhost and **single experimenter** for clean output.
- `inspect` calls `NACK/requeue` once to keep the message in the target; this may reorder observations. Never build a worker polling and requeuing continuously.
- Re-running `setup` **does not unbind `dead.safe`** if `bind-safe` already ran; to repeat missing-binding tests, use a **fresh authorized lab vhost/queue names** without deleting DLQs holding real data.
- This lab exercises **transfer guarantees** without a database. Real jobs need transactions, schema validation, retries, DLQ workflows, and auditing.

## 14. Running the Lab and Analyzing Outcomes per Source Type

### 14.1. Required Execution Order

**Run only on a lab broker/vhost with synthetic data.** On a clean environment, follow this sequence:

1. Provision the lab vhost, user, and permissions per infrastructure setup.
2. Run `DlxGuaranteeLab setup` to create exchanges, queues, and bindings (leaving `dead.safe` unbound).
3. Apply the **three policies** from Section 12.
4. Verify source queue types, effective policies, DLX names, overflow modes, and target topology.
5. Run `DlxGuaranteeLab publish`; verify publisher confirms/returns.
6. Run `DlxGuaranteeLab reject` to dead-letter the three sample messages.
7. Check queue depths and logs; then run `DlxGuaranteeLab inspect`.
8. Add the missing binding via `DlxGuaranteeLab bind-safe`.
9. Observe `quorum.safe` releasing pending items and `parking.safe` receiving its message.
10. Run `DlxGuaranteeLab inspect` again, read `x-death`, and verify event IDs.

**Do not run the Spring listener from the next section simultaneously during this lab**, as it could consume/ACK messages before you manually call `reject`.

### 14.2. Expected Results With Valid Classic/Default Routes

| Event ID | Source | Source Strategy | Target | With Full Bindings |
|---|---|---|---|---|
| `dlg-classic-001` | classic | At-most-once | `parking.classic` | Usually transfers with `reason=rejected` |
| `dlg-default-001` | quorum | Default at-most-once | `parking.default` | Usually transfers, yet lacks confirmed transfer guarantee |
| `dlg-safe-001` | quorum | At-least-once | `parking.safe` | Transfers after binding added; source holds pending while unroutable |

These represent **documented behavior expectations**, not measured logs from your runtime environment.

### 14.3. Outcome When `dead.safe` Binding Is Missing

```text
Source quorum.safe     : at-least-once, reject-publish
DLX lab.dlg.dead       : exists
Target parking.safe    : exists, but lacks dead.safe binding

Consumer rejects dlg-safe-001
    ↓
No target routed
    ↓
Internal dead-letter worker DOES NOT obtain confirms/route
    ↓
Source holds dead letter pending and retries periodically
```

**Never interpret source `messages_ready=0` as proof the message vanished.** Pending dead letters may leave normal ready delivery metrics while still consuming source capacity. Correlate effective strategy, source backlog/resource metrics, logs, and event IDs instead of relying on one metric.

If RabbitMQ lacks **effective** at-least-once (for instance if overflow stayed `drop-head`), the event can drop. Always verify **prerequisites** before assuming a broker bug when results differ.

### 14.4. Recovery via `bind-safe`

After verifying setup:

```text
DlxGuaranteeLab bind-safe
    ↓
Bind dead.safe -> lab.dlg.parking.safe (quorum target)
    ↓
Internal worker retries publish
    ↓
Target quorum confirms
    ↓
Source completes dead-letter transfer
```

Completion timing **is not guaranteed to be instantaneous**; internal retry cadence depends on broker mechanics and target quorum availability. Monitor over time rather than checking one snapshot milliseconds after creating the binding.

### 14.5. Why You Should Not "Test Message Loss" by Killing Production Targets

With at-most-once DLX:

- **There is no guarantee every single reject loses the message**; when targets are healthy, dead-lettering usually succeeds.
- Proving a failure window requires exact fault timing and reproducibility; lab timing may not reproduce deterministically.
- Never intentionally knock out live production targets to test loss windows.
- Use staging, controlled fault injection, and synthetic event IDs; assess loss/duplicate risk **via contracts and test plans**, not real production outages.

### 14.6. Reading `x-death` in Inspector

Once the event lands in target parking, `inspect` prints output similar to:

```text
QUEUE=lab.dlg.parking.safe ID=dlg-safe-001
x-death=[{queue=lab.dlg.quorum.safe, reason=rejected, count=1, ...}]
```

Exact output uses **AMQP data types** and varies by Java Client/broker version. Never treat `x-death` entry count as the number of internal DLX worker retries: the broker can republish the same dead letter due to missing confirms **without recording another rejection at the source queue**.

### 14.7. Focus on Measurable Assertions

A solid test record captures:

```text
eventId               : dlg-safe-001
sourceQueueType       : quorum
deadLetterStrategy    : at-least-once (effective)
sourceOverflow        : reject-publish
dlxName               : lab.dlg.dead
deadLetterRoutingKey  : dead.safe
targetQueueType       : quorum
targetBindingPresent  : false -> true
targetQuorumHealthy   : true
observedAtTarget      : eventually true
businessProcessed     : not yet (lab only)
```

**Distinguish "received at target" from "business processed".** This lab deliberately stops at the transfer boundary; subsequent Spring examples cover business handling after receipt.

## 15. Spring AMQP — Source Provisioning, Post-Commit ACK, and Permanent Errors

In Spring Boot, `spring-boot-starter-amqp` manages connections and `@RabbitListener` consumers. Dead-letter strategy policies belong to the **broker's source queue**, not a flag toggled casually on a listener method.

### 15.1. Do Not Let Spring Alter Lab Queue Arguments

Source queues from Section 13 are pre-provisioned. Declaring `@Bean Queue(...)` with mismatched `x-queue-type` or `x-overflow` can trigger `PRECONDITION_FAILED` and prevent listener startup.

Here, **lab infrastructure already provisioned queues/exchanges and policies**; Spring only subscribes consumers. In production, manage topology via IaC/policies with migration plans rather than granting applications unrestricted `configure` rights.

### 15.2. Listener Container With Manual ACK

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class SafeDlxConsumerConfig {
    @Bean
    SimpleRabbitListenerContainerFactory safeDlxFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        factory.setPrefetchCount(5);
        factory.setConcurrentConsumers(1);
        factory.setMaxConcurrentConsumers(2);
        return factory;
    }
}
```

**Spring `AcknowledgeMode.MANUAL`** lets the app invoke `basicAck`/`basicReject` explicitly. Spring's `AcknowledgeMode.AUTO` **does not mean** AMQP `autoAck=true`; in Spring AUTO, the container typically ACKs/NACKs based on listener execution.

**Note**: `prefetch=5` caps unacked consumer deliveries and **does not control at-least-once DLX**. Safe forwarding from a quorum source runs inside the broker's own internal worker.

### 15.3. PostgreSQL: Idempotent Event Processing

```sql
CREATE TABLE processed_message_events (
    consumer_group VARCHAR(80) NOT NULL,
    event_id VARCHAR(160) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_group, event_id)
);

CREATE TABLE order_receipts (
    order_id VARCHAR(160) PRIMARY KEY,
    event_id VARCHAR(160) NOT NULL UNIQUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

Two vital constraints:

- `(consumer_group, event_id)` stops a consumer group from processing the same event multiple times.
- Unique `order_id` prevents two events with different IDs from creating duplicate receipts for the same order.

### 15.4. Transactional Service

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

record OrderCreated(String eventId, String orderId) {}

@Service
class OrderReceiptService {
    private final JdbcTemplate jdbc;

    OrderReceiptService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void apply(OrderCreated event) {
        int firstTime = jdbc.update(
                """
                INSERT INTO processed_message_events
                    (consumer_group, event_id)
                VALUES ('billing', ?)
                ON CONFLICT (consumer_group, event_id) DO NOTHING
                """,
                event.eventId());

        if (firstTime == 0) {
            // Event already processed in this consumer group; skip.
            return;
        }

        jdbc.update(
                """
                INSERT INTO order_receipts (order_id, event_id)
                VALUES (?, ?)
                """,
                event.orderId(), event.eventId());
        // If receipt INSERT fails, transaction rolls back
        // processed_message_events as well; never falsely ACK.
    }
}
```

`@Transactional` sits on a **separate service bean** called through a Spring proxy, backed by an appropriate DataSource/TransactionManager. This covers side effects **inside the same PostgreSQL transaction**, excluding external email/HTTP/object storage calls.

### 15.5. Listener Validating Schema and Calling ACK/NACK

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.dao.DataAccessException;
import org.springframework.stereotype.Component;

class InvalidEventContract extends RuntimeException {
    InvalidEventContract(String reason) { super(reason); }
    InvalidEventContract(String reason, Throwable cause) {
        super(reason, cause);
    }
}

@Component
class SafeQuorumListener {
    private final ObjectMapper mapper;
    private final OrderReceiptService service;

    SafeQuorumListener(ObjectMapper mapper, OrderReceiptService service) {
        this.mapper = mapper;
        this.service = service;
    }

    @RabbitListener(
            queues = "lab.dlg.quorum.safe",
            containerFactory = "safeDlxFactory")
    public void consume(Message message, Channel channel) throws Exception {
        long tag = message.getMessageProperties().getDeliveryTag();
        OrderCreated event;
        try {
            event = parse(message);
        } catch (InvalidEventContract invalid) {
            // Requeue=false: broker dead-letters from quorum source.
            channel.basicReject(tag, false);
            return;
        }

        try {
            service.apply(event);
        } catch (DataAccessException dbProblem) {
            // Lab: park DB failures for triage, avoiding requeue storms.
            // Production: classify transient/permanent, delayed retries,
            // bounded attempts, backoff, and stable event IDs.
            channel.basicReject(tag, false);
            return;
        }

        // Transaction committed or duplicate recognized:
        channel.basicAck(tag, false);
    }

    private OrderCreated parse(Message message) {
        var props = message.getMessageProperties();
        if (!"application/json".equals(props.getContentType())) {
            throw new InvalidEventContract("Unexpected content type");
        }
        byte[] body = message.getBody();
        if (body.length == 0 || body.length > 64 * 1024) {
            throw new InvalidEventContract("Invalid body size");
        }

        JsonNode json;
        try {
            json = mapper.readTree(body);
        } catch (JsonProcessingException ex) {
            throw new InvalidEventContract("Malformed JSON", ex);
        }
        if (json == null || !json.isObject()
                || !json.path("eventId").isTextual()
                || json.path("eventId").asText().isBlank()
                || !json.path("orderId").isTextual()
                || json.path("orderId").asText().isBlank()
                || !json.path("schemaVersion").isIntegralNumber()
                || !json.path("schemaVersion").canConvertToInt()
                || json.path("schemaVersion").intValue() != 1) {
            throw new InvalidEventContract("Invalid event contract");
        }
        return new OrderCreated(
                json.path("eventId").asText(),
                json.path("orderId").asText());
    }
}
```

**Boundary explanation:**

1. Permanently malformed payload → listener rejects without requeue; with **at-least-once quorum source**, broker keeps dead letter pending until target(s) confirm.
2. DB error in **lab version** → parks instead of hot requeuing; production requires delayed retry for recoverable faults.
3. Success/duplicate → ACK post-commit.
4. If DB commits yet ACK is lost, RabbitMQ redelivers; unique constraints block duplicate receipts.
5. If DLQ receives duplicates via internal retries, **DLQ workers must also be idempotent**.

**Never catch an exception thrown by `basicAck` itself and then call `basicReject`:** the broker may have received the ACK right before connection loss, so rejecting the same tag afterward is wrong or causes protocol errors.

### 15.6. Connection and Publisher Config

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: rabbitmq_lab
    username: lab_student
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Spring publishers using `RabbitTemplate` and `CorrelationData(eventId)` still need confirm/return reconciliation and outboxes for the **initial publish**. Enabling `publisher-confirm-type: correlated` does **not** activate at-least-once DLX on source queues.

### 15.7. Specific Trap of DLQ Observers

If you deploy:

```java
@RabbitListener(queues = "lab.dlg.parking.safe")
public void observe(Message message) {
    System.out.println(message.getMessageProperties().getMessageId());
}
```

A Spring AUTO-ACK listener **consumes and deletes messages from parking** simply because the method logged and returned. **Never** attach automatic listeners to a DLQ without durable audit/triage persistence. To inspect evidence safely, use restricted Management UI/inspection tools or persist full state before ACKing.

**Note differing contracts across the two examples:** the Java transfer lab published payloads with only `eventId` and `schemaVersion` to demonstrate `basicReject`. The Spring business listener additionally requires `orderId`; when testing Spring independently, publish **valid schema** events and avoid running both consumers concurrently during DLX measurements.

## 16. Monitoring, Resource Budgets, and Backpressure

At-least-once dead-lettering trades "loss risk when target breaks" for "**source retention and potential congestion when target breaks**". Capacity plans must reflect that trade-off.

### 16.1. Backlog Sizing Scenario

Suppose Billing processes 1,000 messages/second, with 5% rejected:

```text
Incoming work rate           ≈ 1,000 msg/s
Dead-letter generation rate  ≈ 50 msg/s
DLQ downtime                 = 20 minutes (1,200 seconds)

Additional dead letters held ≈ 50 × 1,200
                             = 60,000 messages
```

This is an **idealized calculation**, ignoring payload sizes, replication overhead, metadata, retries, existing backlogs, and traffic spikes. At 4 KiB average body size, raw bodies alone hit ~240,000 KiB (~234 MiB), **before Raft/logs/replicas/metadata/overhead**.

If the source quorum caps `max-length=10,000` and pending dead letters consume the budget, the broker rejects new publishes as backlog rises. `reject-publish` protects retained messages, demanding **publisher backpressure and outboxes** so upstream work is not dropped.

### 16.2. Five Bottlenecks to Monitor

| Location | Symptom | Remediation |
|---|---|---|
| Source normal backlog | Rising `messages_ready`, low ack rate | Scale/throttle consumers, inspect DB/prefetch |
| Source pending dead letters | Target fails confirms, source retains items | Fix target route/quorum/limits, watch resources |
| Internal dead-letter worker | Slow transfer rate, retries or lagging confirms | Inspect target health and broker logs; do not just raise prefetch |
| DLX binding/topology | Source stays pending forever, target empty | Repair exchange/binding/route per verified config |
| Target DLQ | DLQ full, lacking quorum, short TTL | Manage retention/capacity/availability and incident owners |

**Never read `messages_ready=0` and assume the source is empty.** Pending dead letters awaiting forwarding may not appear as normal ready deliveries. Combine queue resource metrics, dead-letter transfer visibility, logs, target states, and event IDs; **exact metric names depend on broker version and exporter plugins**.

### 16.3. Internal Worker Memory Budget

Per RabbitMQ documentation, each quorum source's internal worker defaults to `prefetch=32` and buffers pending in-flight bodies in RAM. Across many at-least-once sources:

```text
20 source quorum queues
× 32 internal in-flight dead letters per source
≈ up to 640 message bodies held by internal workers
  in transit under default limits,
  excluding other memory components.
```

This is a **conceptual estimate**, not an exact RabbitMQ RAM guarantee. Actual bytes depend on body sizes, implementation details, leader placement, and runtime behavior.

If average events are 1 MiB rather than 1 KiB, that same message count multiplies RAM pressure dramatically. When targets go down, **never reflexively bump `dead_letter_worker_consumer_prefetch`**; fix why targets are failing confirms first.

### 16.4. Application and Broker Measurements

| Metric | Why It Matters |
|---|---|
| Publish rate and confirm timeouts/NACKs | Detects publisher backpressure when source is full |
| Work queue ready/unacked and consumer count | Separates consumer lag from DLX lag |
| Dead-letter rate by reason | Exposes payload errors, TTL expiries, maxlen, quorum `delivery_limit` |
| DLQ ready/oldest message age | Measures SLA on parked failure handling |
| Internal transfer retries / forwarding errors | Pinpoints stalled transfer hops |
| DLX/target binding edits | Catches misconfigurations |
| Quorum health/leader elections | Identifies target quorum loss blocking confirms |
| Broker memory/disk alarms | Alerts when resource pressure affects publishers |
| Source queue resource limits/usage | Pending dead letters eat into source quota |
| Duplicate rate by `eventId` | Tracks quorum internal retries, publisher retries, lost ACKs |
| Business outcomes / pending workflow age | Avoids confusing "landed in DLQ" with "business resolved" |

### 16.5. Lab Vhost CLI

For container `rabbitmq-lab`:

```powershell
docker exec rabbitmq-lab rabbitmqctl list_policies -p rabbitmq_lab
docker exec rabbitmq-lab rabbitmqctl list_exchanges -p rabbitmq_lab name type durable
docker exec rabbitmq-lab rabbitmqctl list_bindings -p rabbitmq_lab source_name destination_name routing_key
docker exec rabbitmq-lab rabbitmqctl list_queues -p rabbitmq_lab name type consumers messages_ready messages_unacknowledged
docker exec rabbitmq-lab rabbitmqctl list_consumers -p rabbitmq_lab
```

These commands give **only partial diagnostics**. Check Management API/Prometheus/broker logs as well for pending transfers, retries, and effective policies. CLI access requires admin privileges; **never grant admin rights to consumer service accounts** solely to scrape metrics.

### 16.6. Define SLOs Beyond "DLQ Not Empty"

Two distinct example SLOs:

1. **Dead-letter transfer SLO:** 99.9% of parkable messages are confirmed by target(s) within bound when broker/targets satisfy system assumptions.
2. **Business recovery SLO:** 95% of transient-error parked messages are resolved or triaged by an owner within committed SLAs.

These are **design targets**, not built-in RabbitMQ defaults. A single parked payment event might warrant an immediate page at **depth 1**, rather than waiting for 1,000 items.

## 17. Choosing Queue Types and Dead-Letter Strategies

| Workload | Source / Strategy to Evaluate | Rationale and Caveats |
|---|---|---|
| Reconstructible best-effort telemetry | Classic/quorum with at-most-once DLX if dead-letter drops are tolerable | Prevents source blocking when targets fail |
| Critical billing events that must not silently vanish | Quorum source + at-least-once DLX | Requires target availability, storage, idempotency, outbox |
| Retryable email notifications with reconciliation | Quorum/at-least-once or outbox-retry per SLO | Deduplicate sends via notification ID |
| Order state streams needing long retention/replay | Stream/event store + app retries/offsets | Streams lack work-queue DLX source behavior |
| Multiple consumer groups replaying full history | Stream or event log | Work-queue DLQ is not a global replay log |
| Ephemeral queues with low-value errors | Classic matching lifecycle | Do not pick quorum purely for the buzzword "safety" |
| Legacy classic system needing safe transfers | Plan migration to quorum or app-managed outbox transfer | No magic flag turns classic internal DLX into confirmed transfer |

**Prerequisites for choosing at-least-once:** beyond "business critical", verify:

- Both source and target stay provisioned with quorum where required.
- Disk/memory headroom exists for extended target outages.
- Producers handle `reject-publish` cleanly.
- Teams handle pending/parking queues and duplicates properly.
- Latency/throughput constraints and failovers are load-tested.

Otherwise, despite a safer hop mechanism, the **overall system can stall and breach SLOs**.

## 18. Migrating From Classic to Quorum: Policies Cannot Convert In-Place

RabbitMQ **never converts an existing queue in-place from classic to quorum** via `set_policy` or `queueDeclare` with changed arguments. Queue type is a structural property.

### 18.1. Safe Migration Plan

1. Assess current backlogs, consumer groups, bindings, and business ordering needs.
2. Create a **differently named** quorum queue with at-least-once DLX + `overflow=reject-publish`.
3. Provision/verify target DLQ and bindings; run synthetic failure tests.
4. Shift publisher routing gradually (canary/dual-read/single-writer per key as required).
5. Drain/backfill messages from the legacy classic source cleanly without loss.
6. Enforce `eventId` idempotency because cutover can create **duplicates**.
7. Verify business states, confirms, consumer ACKs, DLQ recovery, and source safety.
8. Decommission the old queue only after reconciliation, retention sign-off, and runbook completion.

**Never delete a live classic queue holding messages** just to redeclare that same name as quorum: that causes data loss, not migration.

### 18.2. Never Upgrade Only One Side and Claim End-to-End Safety

For example, upgrading only the target DLQ to quorum:

```text
Classic source -> DLX (at-most-once) -> Quorum DLQ
```

Although the target replicates safely, the **source→target hop stays at-most-once**. If business requires confirmed transfer, upgrade the **source strategy** or use app-managed confirmed republish/outbox.

### 18.3. Evaluating Changes in a Live Cluster

With active quorum at-least-once:

- Avoid switching to `drop-head` or at-most-once while transfers remain pending.
- Never deploy a policy solely because it "frees up source space" without assessing data loss.
- When editing bindings, remember a DLX can fan out to multiple targets; adding a target adds a confirm gate.
- Changing quorum replica membership requires checking target availability and publish confirms.
- Test leader failovers and outages in staging, never by crippling production quorum.

### 18.4. Alternative When Migration Cannot Happen Immediately

If stuck on a classic source, consumers can **explicitly republish** failed messages to parking/retry with publisher confirms and ACK the source **only after confirming destination receipt**.

```text
Consumer reads classic source (manual ACK)
    ↓
On error -> publish persistent copy to parking
    ↓
Await publisher confirm + mandatory return check
    ↓
ACK source delivery
```

**Failure window:** if parking saved the copy yet the consumer crashes before ACKing the source, the source redelivers → parking may receive another copy. Thus this pattern provides **application-level at-least-once**, not exactly-once, demanding deduplication, confirm/UNKNOWN timeout handling, and careful channel thread-safety.

### 18.5. Permissions and Migration Auditing

Restrict:

- Who can alter policies, queue types, or topologies (authorized operators only).
- Who can trigger DLQ replays (enforcing idempotency/audit trails).
- Who can inspect failed payloads (DLQs often hold sensitive fields).
- Who can change `dead-letter-strategy` and `overflow` in production.

Retain change logs, event IDs, timestamps, pre/post pending dead-letter counts, and reconciliation records.

## 19. Comparing **Dead-Letter Triggers** Across Queue Types

Choosing a strategy governs the **forwarding hop**, while **triggers** causing dead-lettering still depend on queue type and config.

| Trigger | Classic Source | Quorum Source | Stream Source |
|---|---|---|---|
| `basicReject(tag,false)` / `basicNack(...,false)` | Supports DLX, **at-most-once transfer** | Supports DLX; default at-most-once or opt-in at-least-once | No work-queue DLX source semantics |
| Per-message / per-queue message TTL | Dead-letters as `expired` | Dead-letters as `expired` | Streams use **retention**, unlike message TTL DLX |
| `max-length` / `max-length-bytes` with drop policy | Dead-letters as `maxlen` | Dead-letters per limit/overflow rules | Streams use retention/segment cleanup, not `maxlen` DLX |
| Quorum `delivery-limit` | Not available | Dead-letters as `delivery_limit` | No matching quorum delivery-limit mechanism |
| Consumer connection drop redelivery | Redelivered per ACK rules | Redelivered; accumulates failed deliveries | Managed via client offsets/checkpoints/replays |

### 19.1. Do `max-length` Caps Conflict With Safe Dead-Lettering?

Not if designed consistently: quorum at-least-once requires `overflow=reject-publish`. That means **when full**, the broker **rejects incoming publishes** instead of evicting older messages.

Therefore never write a test expecting "safe at-least-once source will drop-head message A on `max-length` and guarantee A hits the DLQ". **Enabling `drop-head` disables at-least-once dead-lettering.**

### 19.2. Delivery Limit Is Distinct Quorum Behavior

Quorum queues implement poison-message handling to stop failing messages from requeuing forever. Exceeding delivery limit dead-letters with `x-death.reason=delivery_limit` when a DLX exists.

**Do not conflate them:** an initial `basicNack(requeue=true)` does **not immediately** yield `x-death.reason=rejected`; if repeated unsuccessful deliveries cause the quorum source to evict at the limit, the reason is **delivery limit**.

### 19.3. For Longer Retries, Never Rely on DLX Alone

For transient DB faults:

- Retry with **delay/backoff**, bounded attempts, and deadlines.
- When parking is needed, dead-letter via DLX to a suitable destination queue.
- If consumers republish retries directly, pair publisher confirms with safe source ACKs.
- When using DLX forwarding, understand **source type/strategy** and loss/duplicate risks.
- Preserve `eventId` and idempotency to avoid double invoicing or billing.

Landing in a DLQ means the workflow is **unfinished**. Resolution may require operator review, consumer schema fixes, target repairs, upstream event-store backfills, and controlled replay.

### 19.4. Responsibility Matrix

| Component | Responsibility |
|---|---|
| Producer | Emit valid `eventId`, durable/persistent, confirms, returns/outbox |
| Source queue | Handle deliveries, TTL, length caps, dead-letter strategy |
| Internal dead-letter worker (quorum at-least-once) | Forward + await target confirms + retry |
| DLX | Route per type/bindings/routing key |
| Target queue / stream | Accept and store per own type/retention |
| DLQ consumer / replay worker | Deduplicate, audit, remediate, safely replay |
| Operator / SRE | Controlled policy edits, quorum health, capacity, alerts, runbooks |

No single row replaces the rest.

## 20. Dead-Letter Guarantee Test Matrix

Run fault-injection tests **only in an isolated lab environment/vhost** using synthetic IDs. Never wipe live DLQs or break quorum on production clusters.

| ID | Test Scenario | Correct Expected Behavior |
|---|---|---|
| T1 | Classic source, healthy DLX/target, `reject(false)` | Message usually reaches target with `rejected`; transfer remains at-most-once |
| T2 | Classic source, DLX missing at reject time | Risk of message loss; target never receives it |
| T3 | Classic source, DLX exists without binding | Risk of message loss; bindings/queues not auto-created |
| T4 | Classic source, quorum target lost majority | Risk of message loss along dead-letter hop |
| T5 | Durable classic source + persistent message | Does not turn DLX transfer into at-least-once |
| T6 | Quorum source default strategy, healthy target | Usually succeeds, still at-most-once |
| T7 | Quorum source default strategy, target down | Risk of losing messages in transit |
| T8 | Quorum source + `dead-letter-strategy=at-least-once` yet `overflow=drop-head` | At-least-once inactive; falls back to at-most-once |
| T9 | Quorum at-least-once + `reject-publish` + DLX, healthy target | Internal worker awaits confirms before settling source |
| T10 | Quorum at-least-once, DLX missing yet | Source retains pending / retries when prerequisites hold |
| T11 | Quorum at-least-once, DLX lacks binding | Source holds pending; fixing binding lets transfer finish |
| T12 | Quorum at-least-once, classic target down | Source waits; transfer not marked complete |
| T13 | Quorum at-least-once, quorum target lost quorum | No target confirm; source retains pending |
| T14 | Quorum at-least-once, target rejects via overflow | Source holds pending and retries; fix target capacity |
| T15 | Quorum at-least-once, DLX hits two targets, one down | Source waits for **all**; healthy target risks seeing duplicates |
| T16 | Internal DL worker publishes fine yet loses confirm | Target may get duplicate on retry; requires idempotency |
| T17 | Pending dead letters accumulate at source | Consumes resource caps; source may reject new publishes |
| T18 | Operator switches at-least-once → at-most-once mid-pending | Unconfirmed pending dead letters may be discarded |
| T19 | Operator switches `reject-publish` → `drop-head` | Disables at-least-once; pending items risk loss |
| T20 | Classic → Quorum target | Quorum target does not upgrade classic source transfer strategy |
| T21 | Quorum at-least-once → Classic durable target | Awaits classic confirms, yet still needs persistent delivery mode |
| T22 | Quorum source holds transient message → classic target | Original delivery mode kept; target restart durability may fail expectations |
| T23 | Quorum at-least-once → Stream target | Target appends to retention log; source waits for target write, not stream consumer processing |
| T24 | Stream as source trying classic DLX config | Lacks traditional queue DLX source semantics |
| T25 | Stream retention deletes message after target confirmed | At-least-once transfer does not extend stream retention |
| T26 | Message rejected to DLQ shows `x-death` reason `rejected` | Metadata accurately records broker trigger |
| T27 | Same `eventId` lands in DLQ twice via internal retry | `x-death` is not an exact deduplication counter across all retries |
| T28 | Quorum poison message exceeds delivery limit | Reason may record `delivery_limit` per config/version |
| T29 | Message exceeds queue TTL | Reason `expired`; DLQ arrival time is not a precision timer |
| T30 | Safe source overflow `reject-publish` breached by producer | Source NACKs/rejects excess publishes rather than drop-heading older messages |
| T31 | Spring listener ACKs post-DB-commit yet ACK drops | Source redelivers; unique constraints stop duplicate business effects |
| T32 | Spring listener rejects bad schema, quorum at-least-once | Broker holds dead letter until targets confirm when prerequisites hold |
| T33 | Spring AUTO-ACK DLQ observer merely logs | Deletes parking evidence right after logging |
| T34 | Original publisher got confirm ACK, later consumer rejects | Initial publish ACK never reflects later DLX routing |
| T35 | Quorum DLQ stays down long while source normal queue drains | Pending dead letters can still fill source capacity |
| T36 | Binding added introducing another target | Future at-least-once transfers require new target's confirm too |
| T37 | Source/vhost deleted by operator | No DLX strategy recovers intentional deletions |
| T38 | DLQ has short TTL and slow operators | Target messages expire/vanish despite successful transfer |
| T39 | Quorum source lacks `stream_queue` support where required | Fix cluster prerequisites rather than trusting policy creation alone |
| T40 | Redeclaring classic source as quorum under same name | Queue type cannot change in place; requires migration |

### 20.1. Most Important Test: Missing Route Then Restored Route

On `lab.dlg.quorum.safe`:

1. Omit the `dead.safe` binding **strictly during fresh lab topology creation**, never touching production.
2. Send/reject one single event.
3. Observe it has not reached `parking.safe`; the source keeps custody when the strategy is effective.
4. Add the `dead.safe` binding.
5. Wait for internal worker retry and confirm the `eventId` arrives at the target.
6. Correlate source/target metrics and effective policies rather than treating one snapshot as full proof.

This injects failure **without killing brokers or deleting queues**, making it far safer than forcing quorum loss on clusters.

### 20.2. Dual-Target Concurrency Test

In an isolated lab, match one DLX routing key to **two target queues**, with one unable to confirm. With an at-least-once source, it awaits confirms from all routed targets. Once the second target recovers, the already-confirmed target may receive an extra copy.

**Verify:** stable message ID, item count per target, effective source strategy, and pending status. Never hard-assert that a duplicate *always* spawns on every run: duplication is a **timing-dependent risk**.

### 20.3. Actions Forbidden in Production

Never intentionally:

- Delete DLXs/target queues or purge queues holding live data.
- Downgrade source at-least-once to at-most-once while items are pending.
- Flip overflow to `drop-head` to "drain a backlog".
- Stop enough quorum nodes to break target majority.
- Flood millions of failing messages merely to benchmark memory limits.
- Run an auto-ACKing DLQ consumer wiping incident evidence.

Use **staging, synthetic events, small quotas, dashboards, and rollback plans** instead.

## 21. Worked Practice Exercises

### Exercise 1 — Do Two Quorum Queues Imply At-Least-Once Transfer?

Given:

```text
Source = quorum
Target = quorum
Dead-letter strategy = default
```

**Question:** Can you claim "messages cannot be lost during the transfer"?

**Answer:** No. Quorum sources **default to at-most-once dead-lettering**; a quorum target only governs storage/acceptance *if* the message reaches it.

### Exercise 2 — One Missing Prerequisite

A quorum source queue configures `dead-letter-strategy=at-least-once` and a valid DLX, yet leaves default `overflow=drop-head`.

**Answer:** At-least-once **is inactive** and falls back to at-most-once per RabbitMQ documentation. You must configure `overflow=reject-publish` and verify effective settings.

### Exercise 3 — Fixing Bindings While Source Waits

A safe quorum source runs at-least-once, the DLX exists, yet the binding key has a typo. A consumer rejects an event.

**Question:** What should the operator fix first?

**Answer:** Check effective policies, DLX routing key, and target bindings; **restore the route** so the internal worker succeeds on retry. Never downgrade to at-most-once or delete the source just to shrink the queue.

### Exercise 4 — Classic Target vs. Quorum Target

Two at-least-once quorum sources route to a classic DLQ and a quorum DLQ respectively.

**Question:** Does the source transfer guarantee differ?

**Answer:** If prerequisites and target confirms hold, both enjoy **at-least-once transfer** from the source. What differs is **target durability/replication/availability/retention**, not a transfer strategy inferred from target type.

### Exercise 5 — One Target Fails to Confirm

A fanout DLX routes to DLQ Audit and DLQ Recovery. Audit confirms, while Recovery is down.

**Question:** Can the at-least-once source finalize dead-lettering?

**Answer:** Not yet; the internal worker needs confirms from **all routed targets**. Retrying can send duplicates to Audit, so Audit consumers must be idempotent.

### Exercise 6 — Why Is the Source Full Even When Consumers ACK Everything?

Billing consumers finish/park failures quickly, leaving ready depth very low, yet the safe quorum source hovers near `max-length` and publishers see NACKs.

**Hint:** unconfirmed pending dead letters still consume source capacity. Inspect DLX/target availability, internal retry logs, source limits, and `reject-publish` — not just `messages_ready`.

### Exercise 7 — Persistence at Destination

A producer sends `deliveryMode=1` (transient) into a quorum source. The source transfers at-least-once into a classic durable DLQ.

**Question:** Can you guarantee survival across restarts in the classic DLQ just because the source was quorum?

**Answer:** No. Original delivery mode is preserved upon dead-lettering; classic durable targets still need **persistent messages** when restart durability is required.

### Exercise 8 — Risk of Switching Strategy

An operator wants to change:

```text
dead-letter-strategy: at-least-once -> at-most-once
```

while 100 messages await target confirmation.

**Answer:** Unconfirmed dead letters may be dropped from the source. Prioritize recovering the target/draining safely, or obtain formal data-loss sign-off and run upstream reconciliation.

### Exercise 9 — Changing Overflow Mode

A policy edit alters only `reject-publish` to `drop-head` on an at-least-once source.

**Answer:** That is a **data-safety change**, not simple capacity tuning. At-least-once is disabled and pending dead letters risk eviction.

### Exercise 10 — Two Roles of Streams

**Question:** Can a RabbitMQ stream serve as a DLX target for a quorum source? Can it dead-letter poison records automatically like a classic source?

**Answer:** A stream can serve as a **target** when routed properly; however, streams **lack queue-style DLX source semantics**. Error handling for stream consumers requires application retries/offsets/checkpoints/replays and retention policies.

### Exercise 11 — Sizing Pending Capacity

At 20 dead letters/second during 15 minutes of target downtime with 8 KiB average bodies (ignoring metadata/overhead/replication):

**Question:** Roughly how many bodies and bytes must the source retain?

**Answer:** 20 × (15 × 60) = **18,000 messages**. Raw body volume ≈ 18,000 × 8 KiB = **144,000 KiB (~140.6 MiB)** before overhead. Never use this bare figure as final sizing: replication, disk/RAM, and publish bursts multiply real usage.

### Exercise 12 — Distinguishing Three ACKs

A job undergoes three confirmations:

```text
P: Main publish confirm ACK
D: Internal DLX target publisher confirms
C: DLQ worker consumer ACK
```

**Question:** Which confirmation proves Billing/Recovery completed business processing?

**Answer:** None of them proves business completion on its own unless application code ties ACKs cleanly to transactions/side effects. `P` proves initial broker receipt; `D` proves target DLQ receipt; `C` confirms delivery removal by the DLQ worker. You still need DB/business status tracking and idempotency.

### Exercise 13 — Handling DLQ Duplicates

An internal worker sends an event, the target receives it, yet the confirm drops. On retry, the target receives the same `eventId`.

**Answer:** This is an expected duplicate risk under at-least-once transfer. DLQ consumers must deduplicate using `eventId` and unique business keys rather than `x-death.count`.

### Exercise 14 — Hardening an Unmigrated Classic Source

**Question:** What can you do instead of hoping a classic source's internal DLX awaits target confirms?

**Answer:** Use app-managed confirmed republishing + manual source ACK **after target confirm**, or a transactional outbox/retry worker. Account for duplicates, UNKNOWN timeouts, returns, and idempotency; remember that is application architecture, not native classic DLX at-least-once.

### Exercise 15 — Blocked Producers

An at-least-once quorum source fills with pending dead letters; hitting `max-length` triggers `reject-publish` NACKs for new publishes.

**Question:** Should you disable publisher confirms so producers "push faster"?

**Answer:** No. Dropping confirms hides broker rejections. Throttle/bound publishes, keep outbox pending, retry with backoff, and restore the dead-letter target.

### Exercise 16 — Quorum Delivery Limit

A poison message on a quorum queue requeues repeatedly and finally dead-letters with reason `delivery_limit`.

**Question:** Does that reason imply the source runs at-least-once transfer?

**Answer:** No. `delivery_limit` specifies the **dead-letter trigger reason**, whereas `dead-letter-strategy` defines the **transfer guarantee** — two independent concepts. Sources with `delivery_limit` may run either at-most-once or at-least-once.

### Exercise 17 — Queue Type Migration

Operations wants to convert a classic source into quorum by executing:

```java
channel.queueDeclare(
    "billing.jobs", true, false, false,
    Map.of("x-queue-type", "quorum"));
```

while `billing.jobs` already exists as classic.

**Answer:** Queue types cannot change in place; property equivalence fails. Provision a new queue, migrate routing/backlog safely, and maintain reconciliation/idempotency. **Never delete the old queue before securing its data.**

### Exercise 18 — Choosing Alert Signals

DLQ depth is 0 yet the safe quorum source holds 5,000 pending dead letters due to a missing binding.

**Question:** Is a dashboard tracking only DLQ depth enough?

**Answer:** No. Monitor **source pending/resource pressure, internal forwarding errors, effective policies, and route health**. An empty DLQ can signify stalled transfers rather than healthy jobs.

## 22. Quick Review Questions

**Q1.** Is a DLX a queue or an exchange?

**Answer:** A DLX is an exchange receiving internal dead-letter publishes; the DLQ is the destination queue routed to by that exchange.

**Q2.** Can a classic queue act as a DLX source?

**Answer:** Yes, though its native dead-letter forwarding is **at-most-once**.

**Q3.** Do quorum sources use at-least-once dead-lettering by default?

**Answer:** No. The default is `at-most-once`.

**Q4.** Minimum prerequisites to enable at-least-once on a quorum source?

**Answer:** Quorum source queue, effective strategy `at-least-once`, overflow `reject-publish`, configured DLX, and broker feature support; completing transfers also needs valid routes/target confirms.

**Q5.** Can you enable `at-least-once` while keeping `drop-head`?

**Answer:** No, it will not take effect; RabbitMQ falls back to at-most-once.

**Q6.** Why is `reject-publish` required?

**Answer:** It stops the source from evicting old entries when full, allowing unconfirmed pending dead letters to remain protected.

**Q7.** Why can a source queue become full when the DLQ goes down?

**Answer:** Pending dead letters stay in the source and count toward queue length/resource bounds.

**Q8.** Whose confirms does the quorum internal dead-letter worker use?

**Answer:** Internal publisher confirms for **republishing via the DLX to target queues**, distinct from the producer's initial confirms.

**Q9.** Does the internal worker wait for one target or all targets?

**Answer:** It awaits confirmation from **all routed targets** per mechanism semantics.

**Q10.** Does quorum at-least-once DLX ensure each target receives only one copy?

**Answer:** No. Retries after lost confirms can produce duplicates.

**Q11.** Is upgrading only the target queue to quorum sufficient for at-least-once transfer?

**Answer:** No. Source strategy governs the forwarding hop.

**Q12.** Why must a quorum source still originate persistent messages for a classic target?

**Answer:** Original delivery mode persists through dead-lettering; classic durable targets require persistent messages for restart durability.

**Q13.** Do streams support queue-style DLX source semantics?

**Answer:** No. Streams rely on log retention/offsets and application retry patterns.

**Q14.** Can a stream serve as a target of a quorum DLX?

**Answer:** Yes when routed appropriately; stream consumers then manage offsets and retention.

**Q15.** If a DLX has no binding, what does quorum at-least-once do?

**Answer:** The internal worker cannot finalize transfer; the source retains pending items and retries.

**Q16.** What risk arises from changing at-least-once back to at-most-once with pending items?

**Answer:** Unconfirmed dead letters may be discarded.

**Q17.** Does `x-death.reason=delivery_limit` tell you the transfer strategy?

**Answer:** No. It indicates quorum poison-handling cause, unrelated to whether the hop uses at-most-once or at-least-once.

**Q18.** Does Billing calling `basicAck` send events to the DLQ?

**Answer:** No. Dead-lettering requires reject without requeue, TTL expiry, `maxlen`, or `delivery_limit`.

**Q19.** Why does a publisher confirm ACK fail to prove dead-letter transfer?

**Answer:** That confirm only covers the **initial publish**; dead-lettering occurs later at the source queue.

**Q20.** Why inspect an empty DLQ?

**Answer:** Messages might sit pending in an at-least-once source, or have vanished along an at-most-once hop.

**Q21.** Does a job sitting in a DLQ mean business work completed?

**Answer:** No. It awaits investigation/triage/replay and likely has unfinished business outcomes.

**Q22.** Can `x-death.count` serve as the sole business retry counter?

**Answer:** No. It tracks compacted dead-letter history per `(queue, reason)`, omitting direct republishes, internal DL retries, and HTTP attempts.

**Q23.** Why do DLQs require idempotency?

**Answer:** Internal transfer retries or operator replays can deliver duplicates causing repeated side effects.

**Q24.** What is the biggest caveat to "enabling at-least-once on every source"?

**Answer:** Reliability is not free: higher resource footprint and potential blocking of sources/publishers when targets fail to confirm; requires capacity planning and monitoring.

## 23. Official Documentation and Version Scope

Differences among classic, quorum, and stream queues depend on **RabbitMQ version, queue type, configuration, plugins, and AMQP clients**. Material on at-least-once DLX, internal workers, overflow, target confirms, and policy edits is grounded in official references:

- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): four triggers, queue policies/arguments, routing, internal republishing, and default dead-letter safety limits.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): default at-most-once, enabling at-least-once, `reject-publish` prerequisite, internal dead-letter consumer, pending messages, and critical strategy-change caveats.
- [RabbitMQ — Streams and Superstreams](https://www.rabbitmq.com/docs/streams): streams as append-only logs with retention/offsets; feature matrix confirming streams omit classic DLX source support.
- [RabbitMQ Engineering Blog — At-Least-Once Dead Lettering](https://www.rabbitmq.com/blog/2022/03/29/at-least-once-dead-lettering): design rationale, transfer guarantees, and classic/quorum/stream target examples.
- [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength): `max-length`/`max-length-bytes`, `drop-head`, `reject-publish`, and dead-letter interactions.
- [RabbitMQ — TTL and Expiration](https://www.rabbitmq.com/docs/ttl): per-message/per-queue TTL, message expiration, and eviction timing caveats.
- [RabbitMQ — Policies and Runtime Parameters](https://www.rabbitmq.com/docs/parameters): policy management, precedence, config edits, and application rules.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ACK/NACK/consumer tags, publisher confirms, and directional limits.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): failures, retries, duplicates, network partitions, and data safety.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): `basicPublish`, `basicGet`, `basicConsume`, `basicReject`, confirms, returns, and recovery.
- [Spring AMQP — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): MANUAL/AUTO/NONE ACK modes, concurrency, and prefetch.
- [Spring AMQP — Error Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html): exception handling, container reject/NACK, and error policies.

### 23.1. Questions to Re-Verify on Version Upgrades

| Question | Where to Verify |
|---|---|
| Does the quorum source support at-least-once DLX? | Broker version and effective `dead-letter-strategy` |
| Is the `stream_queue` feature flag active? | Cluster feature flags on the running version |
| What is the source's overflow mode? | Queue arguments + effective policies |
| Can multiple target queues fail to confirm? | DLX bindings, target health, target overflow |
| What prefetch does the internal worker use? | Quorum queues docs for your version + advanced broker config |
| Does the classic target have sufficient durability? | Durable declaration and original message delivery mode |
| How are stream targets routed and retained? | Stream config/offsets/retention docs |
| Can strategy edits drop pending items? | Quorum queue caveats, pending snapshots, and change review |
| Which ACK mode is the Spring listener actually running? | Active `@RabbitListener` container factory |
| How are DLQ events recovered? | Application retry/outbox/idempotency, not broker config alone |

**Never assume the examples above were compiled or executed against your live cluster.** They are educational code and lab blueprints; run them against your chosen broker/version and verify logs, metrics, and schemas before production use.

## 24. Summary

**Differences in dead-lettering guarantees across queue types stem primarily from the _source queue_ and _dead-letter strategy_, not merely the target queue type.** Classic sources support dead-lettering via internal **at-most-once** transfer. Quorum sources **also default to at-most-once**, despite replication; once prerequisites are satisfied and `dead-letter-strategy=at-least-once` plus `overflow=reject-publish` are explicitly enabled, RabbitMQ can **retain dead letters at the source until all routed target queues confirm**, finalizing transfer afterward.

This exchanges **message loss risk under at-most-once** for **pending backlogs, full sources, rejected publishers, and duplicate risk under at-least-once**. Switching strategy back to at-most-once or flipping overflow to `drop-head` while transfers remain pending can **delete outstanding dead letters**, so evaluate such edits as data-safety changes.

**Classic, quorum, and stream targets** maintain distinct persistence, consumption, and retention semantics. A quorum target never automatically upgrades a classic source's hop; a stream can act as a target yet never as a queue-style DLX source. When dead letters move from a quorum source into a classic target, **original delivery mode still governs** restart durability at the target.

In RabbitMQ Java Client or Spring AMQP, reliable systems combine **publisher confirms, queue routing, post-commit manual consumer ACKs, idempotency, bounded retries, target availability, source resource monitoring, and DLQ incident runbooks**. The true goal is not merely watching messages enter an error queue, but **knowing exactly which boundaries were confirmed, spotting unfinished work, and recovering cleanly without duplicate side effects**.
