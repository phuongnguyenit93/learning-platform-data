# Changing Topology Without Losing Pending Messages

In a Spring AMQP system, RabbitMQ topology is more than a few lines declaring `exchange`, `queue`, and `binding`. Topology determines **where messages go, where they wait, which consumers can read them, and whether delivered-but-unacked messages keep getting processed**. Consequently, changing topology on a live system is a **data migration and traffic cutover problem**, not merely editing config.

For instance, an app consumes commands from `orders.jobs.v1` (classic queue) and wants to move to `orders.jobs.v2` (quorum queue). If an operator deletes v1 and creates a v2 queue with the same name, **ready** and **unacked** messages on v1 are not migrated to the new queue. If Spring's `RabbitAdmin` redeclares the old queue with a different `x-queue-type`, the broker rejects it with **`406 PRECONDITION_FAILED`** instead of running a safe migration. If the old binding is dropped before producers switch routes, new messages may land in no queue at all.

This lesson belongs to the **Deployment and Operations** chapter of the **SPRING_AMQP** module. We will design a topology-change workflow for systems built on `RabbitTemplate`, `@RabbitListener`, exchanges, queues, bindings, publisher confirms/returns, consumer acknowledgments, retries, and dead-lettering. The goal is not merely a "clean deployment," but ensuring **pending messages stay processable, new messages never lose their route, and business data is neither dropped nor executed twice**.

**After this lesson, you will be able to:**

- Distinguish binding/policy edits from changes to **queue type or immutable declaration arguments**.
- Build an inventory of ready/unacked messages, retry queues, DLQs, producer routes, consumers, and outboxes before deploying.
- Execute an **expand → route switch → drain → contract** migration using versioned queues/routes.
- Scope `RabbitAdmin` safely, avoiding `406 PRECONDITION_FAILED` and never deleting populated queues.
- Handle two opposite binding-change hazards: **unrouted gaps** and **fan-out duplication windows**.
- Protect producers with publisher confirms/returns, `mandatory`, and outboxes; protect consumers with commit-before-ack and idempotency.
- Design rollbacks, fault drills, and old-topology retirement criteria backed by **measurable evidence**.

## 1. First Principle: Topology and Data Are Distinct

RabbitMQ can persist queues durably, yet durability never saves messages from an **intentional queue deletion**.

| Object | When Changed / Deleted | Primary Risk |
|---|---|---|
| **Exchange** | Altering bindings or deleting an exchange affects subsequent publishes | Publishing to a missing exchange causes channel errors; messages miss intended destinations |
| **Binding** | Adding/removing exchange → queue links | New messages may route to 0, 1, or multiple queues depending on topology and timing |
| **Queue** | Deleting a queue destroys message storage | **Ready/unacked messages on a deleted queue do not move to another queue** |
| **Queue type** | Classic, quorum, or stream have distinct storage semantics | No in-place redeclaration converts data or queue types |
| **Queue arguments** | Declaration attributes like durable, exclusive, certain `x-arguments` | Inequivalent redeclarations fail with `PRECONDITION_FAILED` |
| **Policy** | Tunes RabbitMQ-supported attributes dynamically via policies | More flexible than hardcoded args, yet still impacts queued messages/retries/retention |
| **Consumer subscription** | Stopping, switching queues, or changing concurrency | Unacked deliveries redeliver when channels close if **the queue still exists** |
| **Outbox / retry / DLQ** | Sit outside the main queue while remaining part of the business flow | Easily forgotten when declaring "old queue is empty" |

**A durable queue is not a snapshot or backup.** `durable=true` preserves queue definitions across normal broker restarts—it does not make `queue.delete` undoable. `deliveryMode=PERSISTENT` also cannot restore messages from a deleted queue.

### 1.1. Recognizing Five States of an Event

For an event `OrderCreated(E-42)`, distinguish:

1. Event sits in the producer's **transactional outbox**, not yet published.
2. Publisher sent it, yet **publisher confirm outcome is uncertain**.
3. Broker received and **routed it to a queue**; message is `ready`.
4. Message was delivered to a consumer, currently `unacked`; database may or may not have committed.
5. Consumer ACKed; business system holds the final state.

Safe topology changes must protect **events in all five states**. Looking solely at `messages_ready` on the main queue misses in-flight producer publishes, unacked deliveries, retry queues, and ACKed events not yet reconciled end-to-end.

```mermaid
flowchart LR
    P["Outbox<br/>unsent events"] --> T["RabbitTemplate<br/>publish + confirm"]
    T --> X["Exchange<br/>routing key"]
    X --> Q1["Queue V1<br/>ready + unacked"]
    X --> Q2["Queue V2<br/>ready + unacked"]
    Q1 --> L1["@RabbitListener V1"]
    Q2 --> L2["@RabbitListener V2"]
    L1 --> DB["Database<br/>business commit"]
    L2 --> DB
    Q1 -.-> R["Retry / DLQ<br/>must reconcile"]
    Q2 -.-> R
```

In this diagram, we **do not intentionally** route one event to both queues simultaneously via duplicate bindings: each publish must deliberately target **either route v1 or route v2**. If a design deliberately fans out, consumers must handle duplicates and reordering.

## 2. Classify the Change Before Picking a Migration Plan

Not every topology change requires a brand-new queue.

| Desired Change | Possible In Place? | Typical Safe Strategy |
|---|---|---|
| Add consumers reading the same queue | Usually yes | Scale listeners; watch concurrency/DB load and idempotency |
| Add a binding for a **new route** | Yes, alters routing of new messages | Create binding before producers emit new routing key; test real publishes |
| Remove an unused binding | Yes | Remove only after confirming old producers and retry/delayed routes stopped |
| Adjust DLX/TTL/max-length via **policy** | Conditionally by queue type/property | Update policy deliberately; verify impact on queued messages |
| Convert classic → quorum queue | **Not in place** | New queue, route switch, drain/replay, delete old after reconciliation |
| Convert classic/quorum → stream | **Not in place** and different semantics | Design separate log/offset pipeline, migrate, and verify anew |
| Alter durable/exclusive/queue type on existing queue | Never redeclare as migration | Create newly named queue and cut over traffic or use controlled window |
| Change `x-max-priority` levels on classic queue | Usually not editable in place via redeclare | Create new queue with target config, then drain |
| Change exchange type direct → topic | Cannot convert existing exchange via redeclare | New versioned exchange and controlled producer/route cutover |
| Rename queue or change sharding | No metadata-only queue rename preserving all messages | New queue, route switch, ordering and pending-state handling |

**Policies are not magic:** only RabbitMQ-supported attributes can be altered via policy; policies cannot change queue types. Directly declared `x-arguments` have precedence interactions with policies, and operator policies enforce independent bounds. Verify **effective arguments** on the live broker and version docs.

### 2.1. Why Bad Redeclarations Break Deployments

Suppose a queue already exists:

```text
orders.jobs.v1:
  durable=true
  x-queue-type=classic
```

A new deployment edits the bean:

```java
@Bean
Queue ordersJobs() {
    return QueueBuilder.durable("orders.jobs.v1")
            .quorum()
            .build();
}
```

When `RabbitAdmin` or a producer runs `queue.declare` with incompatible attributes, RabbitMQ closes the **channel** with `406 PRECONDITION_FAILED`. **The broker does not convert classic to quorum, copy backlogs, or preserve business ordering for you.**

**Never delete `orders.jobs.v1` to "fix 406" while it still holds messages.** Roll back the bad declaration, keep the existing queue intact, and migrate using a new resource.

## 3. Define Invariants to Preserve Before Deploying

A sound migration begins with **verification criteria**, not a queue-creation script.

| Invariant | How to Verify |
|---|---|
| App-accepted events never vanish due to route changes | Event IDs/outbox, publisher confirms/returns, business state, reconciliation |
| Side effects never run twice on retries or duplicate deliveries | Unique key/idempotency on `consumerPurpose + eventId` or business key |
| Pending v1 messages keep getting processed | v1 queue, v1 consumers, retries/DLQ, and permissions remain active through drain |
| New producers publish only to valid target topology | Provision v2 first; test bindings, confirms, and returns |
| Per-`aggregateId` ordering constraints are respected | Versions/sequences, per-key serialization, barriers/drains where needed |
| Rollback possible without losing unprocessed events | Keep v1 resources and v1 consumers; maintain outbox and reverse route switch |
| Avoid introducing severe operational faults | Monitor backlog, errors, DLQ, resource pressure, SLAs, and alerts |

**Define "non-destructive" precisely:** never lose accepted events, never delete waiting messages, and never corrupt business state. You cannot promise "exactly-once delivery" when network, publisher confirms, and consumer ACKs do not share a single transaction. The practical target is **at-least-once delivery + idempotent processing + reconciliation**.

## 4. Inventory Topology and Messages Before Cutover Day

Before deploying, answer:

1. Which exchange/vhost? Is it `direct`, `topic`, `fanout`, or `headers`, and which **routing keys** do producers use?
2. What type is the old queue, is it durable/exclusive/auto-delete, and what are its arguments/policies/DLX/TTL/priority?
3. Who owns topology: `RabbitAdmin` auto-declaration, IaC/operator, or another service?
4. Which **producer versions are currently running**? Are publisher retries, delayed publishes, scheduled jobs, or outboxes still sending to the old route?
5. How many consumer instances exist? What are their `prefetch`, `ackMode`, concurrency, transactions, error handlers, and retry strategies?
6. What are live `messages_ready` and `messages_unacknowledged`? Are messages sitting in retry queues, DLQs, delay plugins, outboxes, or intermediate stores?
7. Are there ordering requirements by `orderId`, `accountId`, stream partition, or business version?
8. Who decides **when it is safe to decommission v1** and who authorizes rollback?

Example **read-only** commands in an authorized RabbitMQ environment:

```bash
# These commands only list state; they never delete or purge queues.
rabbitmqctl list_queues -p orders-prod \
  name type durable consumers messages_ready messages_unacknowledged

rabbitmqctl list_bindings -p orders-prod \
  source_name destination_name routing_key

rabbitmqctl list_consumers -p orders-prod
```

Field names may vary slightly by CLI version; check `rabbitmqctl help`. Never use `rabbitmqctl delete_queue`, `purge_queue`, or the Management UI Delete button as a default recovery step.

### 4.1. Capture a Baseline Instead of a Single Snapshot

Over 15–30 minutes pre-deploy (or a workload-appropriate window), record:

| Metric | Why Needed |
|---|---|
| v1, retry, DLQ `ready/unacked` | Measures existing in-flight data scope |
| Publish rate on old routing key | Shows whether old producers actually stopped |
| Publisher confirms/returns/unknown | Catches lost routes or uncertain publish outcomes |
| Consumer count, ack rate, redeliveries, restarts | Shows whether v1 is draining cleanly |
| Outbox pending count and oldest event age | Catches events not yet sent to the broker |
| Business success count, pending age, unique event IDs | Proves zero lost or duplicated business work |
| Message schema versions, event types, key distributions | Confirms v2 consumers handle legacy payloads and domain ordering |

A queue showing `ready=0` at **one instant** can receive new messages a second later. Never use a single snapshot as proof to delete the old queue.

## 5. Recommended Strategy: Expand → Switch → Drain → Contract

This workflow fits **rolling deployments** requiring continuous processing when **strict cross-v1/v2 commit ordering is not mandatory**:

```mermaid
sequenceDiagram
    participant O as Operator/IaC
    participant P as Producers
    participant B as RabbitMQ
    participant V1 as Consumer V1
    participant V2 as Consumer V2
    O->>B: Create exchange/queue V2 + binding v2
    O->>V2: Deploy consumer V2
    V2->>B: Subscribe orders.jobs.v2
    P->>B: Publish route order.created.v1 (pre-switch)
    B->>V1: Deliver V1 messages
    O->>P: Gradually switch routingKey to v2
    P->>B: Publish route order.created.v2
    B->>V2: Deliver V2 messages
    Note over V1,V2: During transition, both queues coexist
    V1->>B: ACK old backlog after business commit
    O->>B: Verify v1: zero producers, retries, ready, unacked
    O->>B: Remove v1 binding/queue once gates pass
```

Each phase has a distinct objective:

**Expand:** add v2 queue/binding **before** producers send v2. Leave v1 untouched. Verify v2 permissions, consumers, DLX, and monitoring.

**Switch:** producers begin using a **separate v2 routing key**. During rolling deploys, older producers may still emit v1; keep both routes active. Track producer versions and pending events.

**Drain:** stop emitting *new* events to v1 per plan, yet **keep v1 consumers running**. Continue draining queued messages, retries, and unconfirmed events.

**Contract:** only once zero v1 emitters, v1 backlog, and auxiliary flows remain, remove old bindings, listeners, and queues under a change request.

### 5.1. Why Two Routing Keys Instead of Two Bindings on One Key?

Assume direct exchange `orders.commands`:

```text
BEFORE:
  order.created.v1 -> orders.jobs.v1

DURING MIGRATION:
  order.created.v1 -> orders.jobs.v1
  order.created.v2 -> orders.jobs.v2

AFTER DRAIN:
  order.created.v2 -> orders.jobs.v2
```

Each publish to **one routing key** at a time lands in **its matching queue** when topology is valid.

If instead you bind **both queues** to the same routing key `order.created` on a direct exchange, every matching publish routes to **both v1 and v2**. That is **fan-out duplication**, not load balancing or moving. If both listeners update orders, duplicate side effects are an obvious hazard.

Conversely, deleting the old binding **before** adding the new binding while producers keep publishing creates an **unrouted gap**. With `mandatory=false` and no alternate exchange, unroutable messages vanish silently—while **publisher confirm ACK may still arrive** because the exchange accepted the publish.

Hence **versioned routing keys** reduce transition risk. If you must keep the exact same routing key, use a **controlled cutover barrier**, outbox, or intermediate dispatcher—never treat unbind + bind as an atomic operation.

## 6. Spring AMQP Example: Keep v1, Add Queue v2

Assume you already have:

- Durable exchange: `orders.commands` (direct).
- Durable classic queue: `orders.jobs.v1`.
- Existing binding: `order.created.v1 → orders.jobs.v1`.
- Consumer v1 using `@RabbitListener(queues="orders.jobs.v1")`.
- Old producer calling `RabbitTemplate.convertAndSend("orders.commands", "order.created.v1", ...)`.

New requirement: adopt **quorum queue** `orders.jobs.v2`, keep handling `OrderCreated`, and lose zero v1 backlog.

### 6.1. Declare Only the New Resources

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrdersTopologyV2 {

    @Bean("ordersCommandsExchange")
    DirectExchange ordersCommandsExchange() {
        // Must match existing orders.commands exchange definition.
        return new DirectExchange("orders.commands", true, false);
    }

    @Bean("ordersJobsV2")
    Queue ordersJobsV2() {
        // New queue: never redeclare orders.jobs.v1 with a new type!
        return QueueBuilder.durable("orders.jobs.v2")
                .quorum()
                .build();
    }

    @Bean
    Binding ordersJobsV2Binding(
            @Qualifier("ordersJobsV2") Queue queue,
            @Qualifier("ordersCommandsExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue)
                .to(exchange)
                .with("order.created.v2");
    }
}
```

In apps where `RabbitAdmin` auto-declares beans, this creates only **v2** and declares the existing exchange with matching attributes. **Do not add a v1 queue bean with altered settings**. Where IaC/operators manage topology, use this as a **design spec** and let the topology owner provision it (never run two tools mutating each other's resources).

**Quorum queues require a compatible broker setup** (queue type, replica/quorum policies, disks, node availability); they do not share every classic queue feature. Check TTL/DLX, retries, priority, max-length, and scaling behavior on your RabbitMQ version **before** cutting over. Changing queue type **alters operational semantics**, not just one line of config.

### 6.2. Two Listeners Active During Transition

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrdersMigrationConsumers {
    private final OrderEventService service;

    public OrdersMigrationConsumers(OrderEventService service) {
        this.service = service;
    }

    @RabbitListener(
        id = "orders-v1-drain",
        queues = "orders.jobs.v1")
    public void handleV1(String payload) {
        service.applyOnce(payload);
    }

    @RabbitListener(
        id = "orders-v2-active",
        queues = "orders.jobs.v2")
    public void handleV2(String payload) {
        service.applyOnce(payload);
    }
}
```

`OrderEventService.applyOnce` is **application-implemented** and must parse events, validate `eventId`/`aggregateVersion`, and commit an idempotency marker **in the same transaction** as business updates. The example uses `AcknowledgeMode.AUTO`: the container ACKs once the method returns normally; on failure, reject/retry follows your error handler.

With **manual acknowledgment**, call `basicAck` on the exact channel/delivery tag **after commit**, avoiding premature ACKs. Never call `basicAck(tag, true)` unless certain every earlier tag on **that channel** is durable.

### 6.3. Avoid Accidental Message Competition Across Incompatible Versions

The two listeners above **read two separate queues**. If instead of adding queue v2 you simply run v1 and v2 app versions both listening to `orders.jobs.v1`, they become **competing consumers on the same queue**. Running incompatible v1 and v2 consumers side by side on one queue lets incompatible versions grab messages.

During rolling releases:

- **Backward-compatible contract:** new listeners must still parse remaining v1 messages.
- **Forward-compatible release:** while v1 runs, producers must not emit v2-only schemas into the v1 queue.
- **Compatibility window:** for incompatible shifts, use separate versioned routes/queues and keep v1 consumers running until drained.

## 7. Producer: Versioned Routes and Confirmed Publishing

A producer can **switch routing keys** without changing the exchange:

```java
public final class OrdersRoutes {
    public static final String EXCHANGE = "orders.commands";
    public static final String V1 = "order.created.v1";
    public static final String V2 = "order.created.v2";

    private OrdersRoutes() {}
}
```

**The hard part is not calling `convertAndSend`**, it is **when an event commits to route v1 vs. v2**. With a transactional outbox, persist **`eventId`, `payload/schemaVersion`, `exchange`, chosen `routingKey`, and `publishStatus`** in the outbox. Retrying an uncertain publish should reuse the **same stored route** unless audited rerouting and deduplication apply.

If a v1 publish loses its confirm and a worker retries it onto v2, the broker may receive **both copies**. Use stable event IDs/idempotency to block duplicate effects rather than assuming "the new route replaces the old one."

### 7.1. Configuring Publisher Confirms and Returns

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
```

When creating a `RabbitTemplate` for migration publishing, enable `mandatory`:

```java
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrdersPublishConfig {
    @Bean("ordersMigrationTemplate")
    RabbitTemplate ordersMigrationTemplate(
            ConnectionFactory connectionFactory) {
        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setMandatory(true);
        return template;
    }
}
```

`publisher-confirm-type=correlated` and `publisher-returns=true` require matching connection factory setup and RabbitMQ support. `mandatory=true` returns `basic.return` when a message routes to no queue **per routing rules**, while publisher confirms report broker acceptance. **Confirm ACK alone is insufficient** if the message returned unroutable.

### 7.2. Illustrative Publish Using `CorrelationData`

```java
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

public class OrdersConfirmedPublisher {
    private final RabbitTemplate template;

    public OrdersConfirmedPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void publishOnce(OutboxEvent event) throws Exception {
        // OutboxEvent is app-defined: id(), routingKey(), payload().
        // Route is chosen and persisted with the event; don't switch routes blindly on retry.
        CorrelationData correlation = new CorrelationData(event.id());

        template.convertAndSend(
                OrdersRoutes.EXCHANGE,
                event.routingKey(),
                event.payload(),
                message -> {
                    message.getMessageProperties()
                            .setMessageId(event.id());
                    message.getMessageProperties()
                            .setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                    return message;
                },
                correlation);

        CorrelationData.Confirm confirm =
                correlation.getFuture().get(10, TimeUnit.SECONDS);
        if (!confirm.isAck() || correlation.getReturned() != null) {
            throw new IllegalStateException(
                    "Publish failed or unroutable: " + event.id());
        }

        // Caller marks outbox sent in a separate transaction
        // AFTER confirming no return and confirm ACK.
    }
}
```

This is a **synchronous illustration** clarifying confirm/return boundaries, not a high-throughput pattern: production relays should use async outbox publishing, batching, and futures with timeout handling.

**On timeout, the outcome is UNKNOWN**: the broker may have stored the message while the confirm dropped. Never delete an outbox row merely because `convertAndSend` returned. Retries can create duplicates; consumers must be idempotent. When an **alternate exchange** is configured, unroutable messages may route there without triggering a return—so verify target queues/topology explicitly.

## 8. Phased, Rollback-Capable Deployment Plan

### Phase 0 — Lock Scope and Confirm Business Contracts

Document:

- **v1** resources: exchange, routing key, queue, DLX, retries, consumers, schema.
- **v2** resources: queue type, durability, arguments, policies, binding, permissions.
- **Zero-loss criteria:** which events count as "accepted" and how outbox/DB tracks them.
- **Ordering requirements:** may v1 and v2 execute concurrently for the same `orderId`?
- **Rollback criteria:** health, p95/p99, error rates, DLQ, outbox age, and decision owner.

If strict per-aggregate ordering is mandatory, use the **barrier/drain** approach in Section 10 instead of running v1/v2 concurrently.

### Phase 1 — Expand: Add v2 Without Touching v1

1. Provision `orders.jobs.v2` with exact type, durability, policies, and permissions.
2. Bind `order.created.v2 → orders.jobs.v2`; leave `order.created.v1 → orders.jobs.v1` intact.
3. Start v2 consumers before cutting producers over broadly.
4. Send an authorized **synthetic test event**; verify routing, consumption, DB/idempotency, and confirms/returns.
5. Confirm v1 consumers continue working normally; never delete or purge v1.

**Gate:** proceed to switch only after v2 works end-to-end with zero resource/permission conflicts.

### Phase 2 — Controlled Producer Switch

1. Enable a feature flag/routing config so **new events** pick `order.created.v2`.
2. During rolling deployments, keep v1 routes alive while old instances may still emit v1.
3. Persist the chosen route per event in the outbox; verify confirms/returns on every publish.
4. Monitor `messages_ready/unacked`, consumer count, DLQ, and business outcomes on **both queues**.
5. If v2 fails, stop ramping v2 and route **new** events back to v1 if contract-compatible; never move already-emitted/pending v2 events back to v1 without reconciliation.

**Gate:** new service is healthy, old producers stopped sending new v1 events, and unconfirmed/outbox v1 events are accounted for.

### Phase 3 — Drain v1 Messages

1. Keep v1 listeners running with ample capacity and bounded retries.
2. Wait for all v1 emitters to stop completely—including delayed jobs, scheduled jobs, publisher retries, and outboxes.
3. Wait for `ready=0` and `unacked=0` **across an adequate observation window**, not a single snapshot.
4. Reconcile retry queues, DLQs, delayed messages, unknown publisher outcomes, and unresolved business events.
5. If poison messages remain on v1, move them to an **auditable quarantine** rather than purging to fake an "empty queue."
6. Reconcile accepted event counts against business outcomes (succeeded, legitimately rejected, pending), rather than relying solely on ACK counts.

**Gate:** zero messages remain for v1 to handle or reroute, exceptions have owners/plans, and zero v1 producers remain.

### Phase 4 — Contract After a Safety Window

Only once all gates pass:

1. Gracefully stop v1 listeners after active messages finish or return to a live queue.
2. Final check: zero active/unacked v1 consumers and zero v1 producers/retries.
3. Remove the v1 binding, then **delete the v1 queue under an approved change request**.
4. Keep a rollback recovery plan (**re-provision topology + replay from durable source**) if gaps appear later; remember deleted queues **cannot restore backlogs**.
5. Revoke unused v1 permissions/resources and update alerts, dashboards, and runbooks.

**Never force old-topology retirement onto code-release day.** Drain duration depends on backlog, retries, and data retention—it may outlast a single deployment.

## 9. Two Binding Edits That Drop or Duplicate Messages

### 9.1. Delete Old Then Add New: Unrouted Gap

```text
T0: key order.created -> orders.jobs.v1
T1: operator deletes old binding
T2: producer still publishes order.created
T3: operator adds new binding -> orders.jobs.v2

Messages published at T2 may reach NO queue.
```

When the exchange exists and no binding matches, publisher confirms may still ACK even though no queue received the message. Enable `mandatory`/returns to catch unroutable publishes and use an outbox for controlled retries. For topic/fanout/alternate exchanges, verify actual routing empirically.

### 9.2. Add New Then Delete Old: Duplication Window

```text
T0: order.created -> orders.jobs.v1
T1: add binding on same key -> orders.jobs.v2
T2: producer publishes one event
T3: delete v1 binding

Message at T2 can enter BOTH queues.
```

**Adding a binding never automatically "moves a queue."** Bindings govern **publishes arriving after the binding takes effect**, not messages already sitting in a queue.

In both examples, separate deployment commands **do not form an atomic routing switch**. Options:

- Versioned routing keys + controlled overlapping rollout;
- Pause source dispatching **while still accepting events into a durable outbox**, switch routes, then resume;
- Or accept audited duplicates where domains allow, backed by strong idempotency.

## 10. If Strict Per-Aggregate Ordering Is Mandatory: Use a Barrier/Drain

Running v1 and v2 concurrently minimizes downtime, yet **does not preserve cross-queue commit ordering**:

```mermaid
sequenceDiagram
    participant P as Producer
    participant O as Queue V1
    participant N as Queue V2
    participant D as Order DB
    P->>O: Order-42 version 7
    P->>N: Order-42 version 8
    N->>D: Applies version 8 fast
    O->>D: Applies version 7 slow
    Note over D: Without version checks, state can regress
```

To prevent this:

**Approach A — Barrier transition window (strict serial order):**

1. Let ingress keep persisting events to a **durable outbox**, while **pausing the dispatcher** for v1/v2 per plan.
2. Wait for in-flight v1 publisher confirms, v1 queue ready/unacked, retries, and legacy jobs to **drain or settle**.
3. Verify committed per-aggregate versions and record a watermark/barrier.
4. Switch routing to v2; flush held outbox events in sequence, then resume normally.

This incurs a **brief dispatch pause** while keeping APIs accepting requests if the outbox is durable and sized properly. Carefully verify tasks in retries/DLQs and upstream sequencing.

**Approach B — Version-aware consumers:** V1 and V2 run concurrently, yet transactions apply state changes only when version checks pass. For **full snapshots**, stale versions can be skipped safely if domain rules permit. For **mandatory deltas** (debits, balance credits, inventory adjustments), never drop gapped versions; use a pending-event store/serialization and gap recovery.

**Never assume "one consumer per queue" guarantees global ordering.** That only partially orders within **one queue**; splitting routes creates two independent pipelines.

## 11. Should You Copy Messages with Shovel or a Consumer Bridge?

Sometimes you need to **move the entire backlog** from old queue to new queue before cutting consumers over, instead of letting v1 consumers drain in place.

RabbitMQ **Shovel** or a **bridge consumer** reads from v1 and publishes to v2. However, this is **message-level copy-and-ack**, not an atomic `rename queue` operation, and does not guarantee exactly-once.

```mermaid
flowchart LR
    O["orders.jobs.v1<br/>source queue"] --> C["Shovel / Bridge"]
    C -->|"Publish + destination confirm"| N["orders.jobs.v2<br/>destination"]
    C -.->|"ACK source only after dest confirm"| O
    N --> W["Consumer V2<br/>idempotent"]
```

**Safe bridge order:**

1. Read source messages in manual ACK mode.
2. Publish to destination with valid routing/bindings, tracking publisher confirms **and returns** as needed.
3. ACK the source only after confirmed delivery at destination.
4. If publish outcome is uncertain, **never ACK source as succeeded**; retries may duplicate at destination.
5. Enforce event IDs and idempotent consumers at destination, tracking source/destination counts and reconciliation.

**Never run a bridge competing against v1 consumers** when the goal is moving the entire backlog: both will pull deliveries from source. Define explicitly which messages process on v1, which move to v2, and who holds ownership.

### 11.1. When a Bridge Is a Poor Choice

- Global ordering is required while copying runs with parallel consumers.
- Headers, TTLs, priorities, or delivery modes need schema transformation the bridge lacks.
- Retries/DLQs also must move while delayed messages still point back to the old queue.
- Source queues hold massive payloads/volumes that blow broker/disk/network budgets when copied.
- v2 consumers reject v1 schemas while a raw bridge copies bytes untransformed.

In those cases, **keeping v1 consumers to drain** while routing new messages to v2 is simpler and safer.

## 12. Policies: In-Place Config Edits Still Demand Impact Analysis

Not every change is a queue-type migration. RabbitMQ supports policies for dead-lettering, TTLs, and queue limits—far more flexible than hardcoding mutable `x-arguments`.

| Attribute | Questions Before Changing Policy |
|---|---|
| **DLX / routing key** | Where will retrying/dead-lettered messages go afterward? Do target exchanges/bindings exist? |
| **Message TTL** | Could lowering lifetime prematurely expire or dead-letter older waiting messages? |
| **Queue length limit / overflow** | When full, will messages reject/drop or shift overflow behavior per type/policy? |
| **Quorum queue delivery limit** | After how many deliveries will poison messages dead-letter/drop? Can new consumers handle them? |
| **Stream retention** | Might older segments drop before slow consumers finish reading? |
| **Permissions / vhost** | Do both old and new apps hold declare/publish/consume rights throughout transition? |

**Never set conflicting hardcoded `x-arguments` and policies assuming policies always win.** Verify effective definitions/arguments and precedence across client-supplied args, user policies, and operator policies for your RabbitMQ version.

For instance, to redirect `orders.jobs.v1`'s DLQ:

1. Provision the target **DLX, DLQ, and binding** first.
2. Confirm monitoring, DLQ consumers, and replay tools handle the new destination.
3. Update the policy via IaC/change request.
4. Inject a **test failure event with a unique ID** and confirm it lands in the target DLQ.
5. Verify existing messages and in-flight retries did not vanish unexpectedly.

Changing DLX names without creating bindings leaves dead-lettered messages unrouted. **Dead-lettering is not an end-to-end transaction by itself**; reliability depends on queue type, environment, and configuration. Whenever policy edits touch live data, keep reconciliation sources and a rollback plan ready.

## 13. Spring `RabbitAdmin` and Auto-Declaration: Govern Ownership

`RabbitAdmin` can declare exchanges, queues, and bindings from Spring beans. Great for local development and single-owner services, yet during multi-version migrations **auto-declaration cannot replace a change plan**.

### Common Pitfalls

- v1 and v2 declare **the same queue name with different arguments**, triggering `406 PRECONDITION_FAILED` on reconnect.
- One version still declares an **old binding**, silently recreating it after an operator removed it.
- `autoDeclare`/admin settings recreate a retired queue, masking an intentional decommission.
- Runtime apps hold broad `configure` permissions just to self-declare even though production relies on an IaC owner.
- v2 deploys and starts consuming before new queues/bindings/DLXs are provisioned, causing startup retries or crashes.

### Ownership Conventions to Adopt

| Model | Implementation |
|---|---|
| **App-owned topology** | Version Spring beans explicitly; scope `RabbitAdmin` rights; keep v1 until retirement gate |
| **Platform/IaC-owned topology** | Provision before apps deploy; grant runtime minimal `write/read`, usually no queue configure |
| **Shared exchange across services** | Dedicated owner governs exchange and routing-key contracts; services own scoped queues/bindings |
| **Mixed-version environments** | Prevent legacy auto-declare from fighting newer migration steps |

Follow **provision topology → verify routing/permissions → roll out consumers → switch producers → drain → deprovision**, rather than "deploy new code first and hope admin fixes the broker."

## 14. Rollback: Never Flip Routes Blindly

Suppose after shifting 30% of traffic to v2, latency spikes and DB timeouts appear. Rollback depends on data state:

**Safe flow-control rollback:**

1. Stop ramping v2; where contract-compatible, flip **new events** back to v1 via flag/routing config.
2. **Keep v2 queues, bindings, and consumers alive** for already-sent v2 messages; never delete the v2 queue.
3. Capture event IDs and routes for uncertain publisher confirms and pending outbox rows.
4. If v2 consumers themselves are buggy, halt dangerous side effects, retain messages on surviving queues, or divert to quarantine/retries.
5. Restore healthy v2 listeners/bridges controllably or replay from durable outbox/sources.
6. Reconcile both paths—never both retry on v2 and replay the same event to v1 without idempotency.

```text
Code/config rollback ≠ data rollback.

Any event already published to orders.jobs.v2
  remains in V2 or was already processed by V2;
  it does not magically jump back to V1 when a feature flag flips.
```

If v1 and v2 use **differing database schemas**, rollback also requires expand/contract schema compatibility. Never let old code read new payloads/states it misunderstands; keeping the queue intact still corrupts data if consumers violate contracts.

### 14.1. When Must You Not Delete Queue v1?

If any of the following is true, **the retirement gate has not passed**:

- Old producers, scheduled jobs, or instances still publish to route v1.
- `ready > 0` or `unacked > 0`.
- Retry/delayed messages or DLX routes still target v1.
- Outbox rows carrying routing key v1 still lack confirmed publish outcomes.
- v1 events still lack valid business outcomes and await reconciliation.
- Idempotency/ordering invariants remain unverified across schema or shard changes.
- Observation window has not elapsed or lacks owner sign-off.

Never use a **deployment calendar deadline** instead of data evidence; if draining takes longer than planned, keep v1 alive longer or use a planned bridge/replay.

## 15. Monitoring Migrations with Metrics and SLOs

### 15.1. Dashboard Signal Matrix

| Group | Track per v1 and v2 | Useful Insight |
|---|---|---|
| Broker queues | `messages_ready`, `messages_unacknowledged`, `consumers` | Which queue holds backlog or lacks consumers |
| Routing | Publishes per v1/v2 routing key, returned `NO_ROUTE` | Did producers switch routes and do targets exist |
| Producer | Confirm ACK/NACK/unknown, outbox pending age | Are publishes settling reliably |
| Consumer | Ack/error/redelivery, handler p95/p99, consumer restarts | Is draining progressing without retry storms |
| Retry / DLQ | Depth, oldest message, retry attempts, replay outcomes | Are messages hiding outside the main queue |
| Database | Unique event IDs processed, idempotency hits, aggregate versions | Any duplicate side effects or out-of-order writes |
| End-to-end | Pending business events, age, SLA breaches | Are events stalling before final business state |
| Capacity | Broker CPU/disk, node health/quorum, DB pools, executors | Is migration overloading infrastructure |

For example, with the RabbitMQ Prometheus exporter's detailed queue metrics, common names include `rabbitmq_detailed_queue_messages_ready`, `rabbitmq_detailed_queue_messages_unacked`, and `rabbitmq_detailed_queue_consumers`. Exact names/labels depend on scrape family configs and versions; inspect live endpoints before building alerts.

**Never use `ready + unacked == 0` as the sole completion check.** A snapshot can catch a brief lull before old producers retry; DLQ/retry queues can still hold work; clients may have ACKed before business commits reconciled.

### 15.2. Distinguish Missing Queue from Empty Queue

If v1 is deleted, per-queue metrics **disappear** rather than dropping to 0. In Prometheus, alerting solely on `metric == 0` misses this. Combine `absent()`, exporter `up`, and topology inventories to avoid blind spots when scrape targets fail.

### 15.3. Migration Completion Sign-Off Criteria

A minimal completion report captures:

```text
Migration ID: orders-v1-to-v2
Cutover window: [start timestamp, end timestamp]
Producer route v1 traffic: 0 after [verified timestamp]
Queue v1 ready/unacked: 0 / 0 across observation window
Outbox v1 pending/unknown: 0 / 0 (or assigned owner)
Retry/DLQ v1 pending: 0 (or audited quarantine)
Unique events accepted vs terminal outcomes: reconciled
V2 consumers, confirms/returns, errors, p95/p99: within thresholds
Rollback plan: rehearsed or verified viable
Approval: topology owner + business owner
```

Never fill in "0" by assumption. Any exception must document the `eventId`, storage location (outbox, quarantine, DLQ), owner, and remediation plan.

## 16. Lab Practice: Migrating Classic Queue to Quorum Queue Without Losing Messages

Run on **development RabbitMQ / Testcontainers with synthetic messages**, never destructive commands in production. Prepare a Spring Boot app with `spring-boot-starter-amqp`, `RabbitTemplate`, v1/v2 listeners, and event-ID persistence tests.

### Scenario A — Standard Migration

1. Create v1 classic queue, exchange/binding `order.created.v1`, and v1 consumer.
2. Publish 100 uniquely identified events; deliberately throttle v1 so backlog remains in **`ready/unacked`**.
3. Create v2 quorum queue and binding `order.created.v2`, keeping v1 untouched.
4. Verify v2 with a test event, confirming business transaction and publisher confirms/returns.
5. Switch producer **new events** to route v2 while keeping v1 consumers draining.
6. Wait until v1 has zero emitters and ready/unacked/retry/outbox reconcile cleanly.
7. Verify all initial 100 events and post-cutover events reached valid terminal states with zero duplicate effects.
8. Only in **test**, remove v1 after gates pass and verify v2 continues smoothly.

**Expected:** v1 and v2 coexist without deleting pending messages. Events in both queues apply per contract; if strict per-key ordering is required, apply barriers or version checks.

### Scenario B — Two Bindings Sharing One Routing Key

1. Create two queues both bound to `order.created`.
2. Publish **one** event with `eventId=E1`.
3. Observe the event appearing in **both queues**, received by both consumers.
4. Confirm DB unique `eventId` blocks duplicate side effects.
5. Replace with `order.created.v1`/`order.created.v2` to verify each event follows one route.

**Expected:** adding a binding is a **fan-out routing change**, not moving messages sitting in the old queue.

### Scenario C — Publisher Loses Confirm During Route Switch

1. Emit an event from an outbox storing route v1.
2. Drop the test connection between publish and confirm to produce `UNKNOWN`.
3. Do not mark the outbox done; retry with the stable event ID along route v1.
4. Run v1/v2 consumers and verify idempotency when the event arrives again.
5. Reconcile destination/DB before updating outbox state and declaring migration complete.

**Expected:** never equate `unknown = publish failed` or delete from the outbox; duplicates are caught without creating duplicate business actions.

### Scenario D — Retries Pointing Back to Old Queue Post-Cutover

1. Create a test retry queue whose TTL/DLX routes back to v1.
2. Send an event into retry before switching producers to v2.
3. Verify the event **still returns to v1** after TTL while old topology remains.
4. If v1 is deleted early, observe the message turning unroutable or violating policy.
5. Fix retry/DLX per plan, replay controllably, and record outcomes.

**Expected:** `ready=0` on v1 right after cutover **is not enough to delete v1**; delayed/retry items may still be on their way back.

### Scenario E — Strict Per-Aggregate Ordering

1. Emit `OrderUpdated(orderId=O-1, version=7)` to v1 and `version=8` to v2.
2. Slow v1 down so v2 commits ahead of v1.
3. Observe v2 consumer/DB version checks catching the gap or safely skipping stale snapshot updates.
4. Practice **pause dispatcher → drain v1 → switch v2 → resume**, or a pending gap store with version-aware apply.

**Expected:** migration succeeds only when **business state is valid**, not merely when both queues ACK everything.

## 17. Common Mistakes

| Mistake | Consequence | How to Avoid |
|---|---|---|
| "Just edit `x-queue-type` in the bean and deploy" | `406 PRECONDITION_FAILED`; queue never migrates | Create a new queue with target type; route switch/drain |
| "Queue is durable so delete-and-recreate keeps messages" | Destroys old queue's ready/unacked data | Never delete/purge before drain/reconcile gates pass |
| "Adding a new binding moves old backlog" | Bindings affect only new publishes | Keep old consumer draining or use confirmed bridge |
| "Binding two queues to the same key load-balances" | One publish can duplicate into both | Use versioned routing keys or idempotent fan-out |
| "Delete old binding first, then add new binding" | Unrouted gap drops messages | Expand first; controlled route switch |
| "Publisher confirm ACK means it reached the queue" | Unroutable publishes can still confirm ACK | Enable `mandatory`/returns + test routing + outbox |
| "Stop v1 listener immediately at producer switch" | Leaves ready/unacked/retry stranded in v1 | Keep v1 consumers draining |
| "`Ready = 0` means we can delete the queue" | Unacked, retries, scheduled jobs, outbox remain | Enforce observation window and end-to-end reconciliation |
| "Rolling back the routing key moves v2 messages back to v1" | v2 messages stay in v2 | Keep v2 queue/consumers alive; drain v2 separately |
| "Copying source → destination is exactly-once" | Bridge crash windows can duplicate | Confirm destination publish before source ACK; idempotency |
| "Two queues preserve global event order" | v1/v2 completion order can invert | Use barrier/drain, version-aware DB, or pending gap store |
| "Policies always override every `x-argument`" | Effective values can surprise you | Inspect precedence rules and effective broker config |
| "Just crank up consumers to drain faster" | Overloads DB/APIs and fuels retry storms | Benchmark, capacity-plan, and apply backpressure |

## 18. Pre-, During-, and Post-Rollout Checklist

| Stage | Mandatory Question |
|---|---|
| **Pre** | Which queue types/arguments/policies actually change? Must new resources be created? |
| **Pre** | Who owns topology? Could old app instances redeclare legacy bindings/queues? |
| **Pre** | Do you have an inventory of producers, consumers, retries, DLQs, outboxes, and schema versions? |
| **Pre** | Are event-ID idempotency and version/ordering strategies in place? |
| **Expand** | Does v2 exist, bound properly with permissions, passing an end-to-end test event? |
| **Switch** | Does every event pick v1/v2 consistently, handling confirms/returns/unknowns? |
| **Switch** | Have unrouted gaps and accidental fan-out been ruled out? |
| **Drain** | Are v1 emitters completely stopped with zero unresolved ready/unacked/retries/outbox? |
| **Drain** | Are business outcomes reconciled with zero duplicates or ordering violations? |
| **Rollback** | Can new events revert to v1 while **preserving** pending v2 backlogs? |
| **Contract** | Did the observation window pass with owner approval and evidence to deprovision? |
| **Post** | Are dashboards, alerts, ACLs, topology docs, and replay runbooks updated? |

**Summary:** To change RabbitMQ topology without losing pending messages, **declare the new destination first, switch routes deliberately, keep draining old data, reconcile all side paths, and retire old resources only with proof**. In Spring AMQP, `RabbitAdmin` and `@RabbitListener` help operate the system, yet cannot turn queue-type or binding edits into an atomic migration. Safety comes from **outboxes, publisher confirmations, idempotent consumers, runbooks, observability, and business ordering controls**.

## 19. Self-Check Questions

1. Why does changing `x-queue-type=classic` to `quorum` on an existing queue trigger `406 PRECONDITION_FAILED` instead of converting data?
2. Does `durable=true` preserve messages when an operator deletes the queue? Why or why not?
3. What risk arises if you add a binding to v2 on the same routing key while v1 remains bound?
4. What happens if you delete the v1 binding before creating the new target, even with publisher confirm ACKs?
5. In expand–switch–drain–contract, why must v1 listeners remain active after producers switch to v2?
6. Why must retry queues, DLQs, delayed messages, and outboxes count toward "zero v1 backlog remaining"?
7. Why persist the chosen routing key inside each outbox event when running multiple producer versions?
8. When a publisher loses a confirm right during cutover, how do you avoid both losing the event and applying duplicate business effects?
9. When should you use Shovel/a bridge to move backlogs? Why doesn't confirming destination publish before source ACK create exactly-once?
10. If v1 and v2 both process events for `orderId=O-1`, how can version 8 commit ahead of version 7? How do you protect ordering?
11. How can editing a DLX/TTL policy in place affect queued messages? Why test the target route first?
12. Does rolling back a feature flag to v1 automatically move messages sitting in v2 back to v1? How should you handle the v2 backlog?
13. Besides `messages_ready=0`, what evidence is needed before an operator deletes queue v1?
14. Why is a "high ACK rate" insufficient proof that a migration neither dropped nor duplicated business outcomes?

## References

- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): queue declarations, durability, types, queue arguments, and equivalence rules on redeclaration.
- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges): exchanges, bindings, routing keys, and routing behavior.
- [RabbitMQ — Policies](https://www.rabbitmq.com/docs/parameters): managing policies, operator policies, and safely mutable attributes.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): quorum queues, replicas, durability, and differences from classic queues.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): consumer acks, publisher confirms, returned/unroutable messages, and uncertainty windows.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-letter routing and reliability limits.
- [RabbitMQ — Shovel](https://www.rabbitmq.com/docs/shovel): consuming and forwarding messages between source and destination, plus acknowledgment options.
- [RabbitMQ — Monitoring with Prometheus](https://www.rabbitmq.com/docs/prometheus): queue/consumer monitoring, detailed metrics, and backlog tracking.
- [Spring AMQP — Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): `RabbitAdmin`, `QueueBuilder`, exchanges/queues/bindings, and declarations.
- [Spring AMQP — Annotation-driven Listener Endpoints](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html): configuring `@RabbitListener`, endpoints, and listener containers during transitions.
- [Spring AMQP — Correlated Publisher Confirms](https://docs.spring.io/spring-amqp/reference/amqp/publisher-confirms-returns.html): `CorrelationData`, confirms/returns, and handling uncertain publishes.
- [Spring AMQP — Message Listener Containers](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): acknowledgment modes, concurrency, recovery, and missing-queue behavior.
