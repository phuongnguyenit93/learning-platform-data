# Changing queue types and planning data migration in RabbitMQ

In Spring AMQP, developers can create queues with `QueueBuilder`, send messages with `RabbitTemplate`, and receive them with `@RabbitListener`. As a system evolves, a queue originally created as **classic** may no longer fit: the business may want to move to **quorum** for higher fault tolerance, or to a **stream** for event retention and replay. This change is a **data migration and routing cutover** problem, not merely editing a Java property.

This lesson belongs to the **Queue Types** chapter and focuses on evaluating differences across queue types, preparing the new queue, shifting publish/consume flows, draining or migrating remaining messages, and verifying outcomes. Knowledge of exchanges, bindings, acknowledgements, retries, dead-lettering, transactions, and RabbitMQ observability all come together to keep the transition controlled.

After this lesson, you will be able to:

- Explain why you cannot change an existing queue's type merely by editing `x-queue-type`.
- Choose among **pause-and-drain**, **parallel cutover**, or **confirmed bridge forwarding** based on business constraints.
- Outline a classic-to-quorum queue migration plan in Spring AMQP with cutover checkpoints and rollback capability.
- Mitigate risks of message loss, duplicate delivery, reordering, dead-lettering mismatches, and argument conflicts.
- Verify completion criteria rather than merely seeing that the new queue was created.

## 1. What is a queue type and why migrate?

RabbitMQ supports queue types with distinct semantics and operational characteristics. Key highlights:

| Queue type | Primary model | Suitable when | Considerations |
| --- | --- | --- | --- |
| **Classic queue** | Traditional queue; single queue managed under current classic mechanics | Simple work queues; compatible with existing app topology and features | Fault tolerance, data placement, and HA expectations must be evaluated per RabbitMQ version |
| **Quorum queue** | Queue backed by a replica group and consensus algorithm | Need high queue data availability and node-failure tolerance while cluster keeps quorum | Consumes extra resources; requires configuring/monitoring replication, leaders, and publish confirms |
| **Stream** | Retained message log; consumers can read by offset | Storing and replaying many events, multiple consumers reading at independent paces | Differs from destructive work-queue ACK semantics; API, retention, and consumption design change |

**There is no single optimal queue type for every workload.** Quorum queues do not automatically solve idempotency, database transactions, or broker resource limits; a stream is not simply a classic queue with a "replay" button bolted on. When choosing a new type, weigh retention, ordering, replication, throughput, latency, and consumer model requirements.

In particular, for **classic → quorum**, many applications retain the same AMQP 0-9-1 model: exchanges, bindings, publishes, consumes, and ACKs. For **classic/quorum → stream**, changes can be broader: retention, offset positions, replay handling, and client libraries must be re-evaluated. Do not assume keeping an existing listener unchanged automatically delivers full stream semantics.

## 2. Why can't you change the queue type directly on the old queue?

A queue's type is fixed **when RabbitMQ creates the queue**. RabbitMQ inspects the `x-queue-type` declaration argument or uses the **default queue type** when the client omits it. For example:

```java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;

// New queue of type quorum (on supporting RabbitMQ and Spring AMQP versions)
Queue newQueue = QueueBuilder
        .durable("orders.created.q.v2")
        .quorum()
        .build();
```

In this snippet, `.quorum()` expresses the desire to declare a quorum queue. Quorum queues require compatible attributes, typically **durable and non-exclusive**.

Suppose the broker already has a classic queue named `orders.created`. If you edit the code to:

```java
Queue changed = QueueBuilder
        .durable("orders.created")
        .quorum()
        .build();
```

the queue name remains `orders.created`, yet the new declaration requests a different type than the existing queue. RabbitMQ typically returns **`PRECONDITION_FAILED`** due to inequivalent attributes, closing the declaring channel. Certain RabbitMQ versions/configurations have specific rules around equivalence checks for `x-queue-type` and default queue types, yet they **never convert existing queue data in place to the new type**.

**Practical takeaway:** never treat changing `QueueBuilder` or modifying a queue policy as an in-place type conversion. The safest, most controllable approach is usually to **create a new queue with a new name**, update bindings/consumers, and plan how to handle the old queue's backlog.

If you absolutely must keep the **exact old queue name**, you must first stop incoming writes, drain or move all data you need to keep, delete the old queue, and redeclare it under the new type. **Deleting a queue discards any messages still inside it**; therefore it requires a strict cutover procedure, not a hasty fix for `PRECONDITION_FAILED`.

## 3. What to inventory before migrating

Before writing new configuration, compile a baseline table for **each virtual host and each queue**. Never deduce everything from queue names or source code alone: the live queue on the broker may have been created by an older deployment, an operations script, or a policy.

| Category | What to record | Why it matters |
| --- | --- | --- |
| **Identity** | Vhost, queue name, current queue type, owner | Prevents confusing identically named queues in different vhosts |
| **Topology** | Exchanges, binding keys, default exchange usage, publishers | Ensures routing updates do not miss any publish paths |
| **Configuration** | Durable, auto-delete, exclusive, queue arguments, policies | Spots arguments incompatible with the target queue type |
| **Data** | `messages_ready`, `messages_unacknowledged`, publish/deliver/ack rates, disk size | Estimates backlog and determines when draining is complete |
| **Consumers** | Which `@RabbitListener`s consume, concurrency, prefetch, processing time | Reveals in-flight risks and ordering shifts |
| **Reliability** | Publisher confirms/returns, ACK mode, retries, DLX/DLQ, TTL | Prevents message loss and unexpected error-policy changes |
| **Data contract** | Payload, headers, correlation ID, event ID, schema version | Preserves processing compatibility and deduplication |
| **Infrastructure** | Disk/RAM capacity, node count, replica placement, monitoring | Ensures the cluster can run the new queue type |

Example inspection on a broker with admin access:

```bash
# Replace /orders with your actual virtual host
rabbitmqctl list_queues -p /orders name type messages_ready messages_unacknowledged consumers arguments
rabbitmqctl list_bindings -p /orders source_name destination_name routing_key
rabbitmqctl list_exchanges -p /orders name type durable
```

Cross-check against the RabbitMQ Management UI and active policies. For quorum queues, also inspect member/leader status and cluster resilience. **An empty `messages_ready=0` count does not guarantee the queue is drained**: messages may still be in flight awaiting consumer ACKs (`messages_unacknowledged > 0`).

### 3.1. Understand functional differences upfront

Beyond the queue type itself, parameters such as message TTL, max-length, message priority, dead-lettering, single-active-consumer, delivery limits, overflow behavior, and replica constraints can behave or be supported differently across queue types and RabbitMQ versions. Never copy all classic queue arguments blindly onto quorum or stream queues without checking compatibility.

For example:

- A classic queue may have specific retry and DLX policies; when moving to quorum, confirm dead-letter strategy, delivery limit, redelivery behavior, and overflow policy.
- Workloads relying on **message priorities** must verify broker version and priority semantics for the target queue type.
- Workloads retaining messages long-term for multiple consumer groups to replay should evaluate **stream retention/offsets**, rather than forcing that model onto a work queue.

Features and limits evolve across RabbitMQ releases. Always verify against the **documentation for your deployed version**.

## 4. Three common migration strategies

Not every system allows pausing publishers or consumers. Three primary approaches exist:

| Strategy | Advantages | Risks / limitations | Best fit |
| --- | --- | --- | --- |
| **A. Pause publishes, drain old queue, then switch routing** | Easy to control message counts, phase ordering, and exact cutover time | Requires a maintenance window or upstream write buffering | Systems that can briefly pause writes |
| **B. Shift new publishes to new queue while draining old queue** | Minimizes publish downtime; new queue goes live immediately | Both queues process concurrently, risking out-of-order completion between old and new messages; needs close monitoring | Workloads not requiring strict global order |
| **C. Use a worker/bridge to forward remaining messages from old to new queue** | Moves backlog without waiting for old business consumers to finish first | Risk of duplicate sends, metadata alterations; requires ordered confirms and ACKs | Need to relocate backlog onto the new queue type quickly |

For critical business flows, **Strategy A is the easiest baseline to verify**. If writes cannot pause, explicitly design routing cutover and risk controls; RabbitMQ provides no single atomic transaction that swaps bindings, queue type, and existing data in one step.

### 4.1. Strategy A: pause publishes and drain

```mermaid
flowchart TD
    A["Inventory topology and backlog"] --> B["Provision new queue without activating routing"]
    B --> C["Pause publishers and wait for pending confirms"]
    C --> D["Old consumers drain ready and unacked messages"]
    D --> E{"Old queue drained<br/>and DLQs handled?"}
    E -- "No" --> D
    E -- "Yes" --> F["Activate binding to new queue<br/>and remove old routing"]
    F --> G["Start new consumers"]
    G --> H["Resume publishers and monitor"]
    H --> I["Confirm stability then retire old queue"]
```

Detailed sequence:

1. **Prepare:** create the new queue and matching consumers; avoid adding a new binding on the active routing key yet unless you intentionally want parallel deliveries.
2. **Quiesce writes cleanly:** pause publishers at the entry point, wait for in-flight publish confirms to settle, and record any indeterminate outcomes.
3. **Drain the old queue:** let existing consumers finish the backlog; verify **`messages_ready=0` and `messages_unacknowledged=0`**, and review any remaining DLQ/retry items.
4. **Cut over routing:** add the binding to the new queue and remove the old queue's binding while publishers remain paused. Inspect the live topology.
5. **Reopen the new flow:** start new consumers, resume publishers, send smoke-test messages, and verify ACKs, DLX/returns/confirms.
6. **Keep the old queue during an observation window:** delete it only after verification succeeds and operations approves.

This approach cleanly separates **pre-cutover messages** from **post-cutover messages**. If strict business ordering is required, still check concurrency, requeues, and consumer database writes; draining alone does not guarantee ordered side effects if consumers execute concurrently.

### 4.2. Strategy B: live routing cutover

```mermaid
flowchart LR
    P["Publisher"] --> E["orders.events"]
    E -->|"before cutover"| OLD["orders.created.v1<br/>Classic"]
    E -->|"after cutover"| NEW["orders.created.q.v2<br/>Quorum"]
    OLD --> C1["Old consumer<br/>drain backlog"]
    NEW --> C2["New consumer<br/>process new traffic"]
```

In this strategy, **new publishes are routed to the new queue** while old consumers keep draining existing messages. Both consumer groups run simultaneously, so a newer event can finish before an older one. Use this only when business logic tolerates out-of-order completion or uses keys/sequence numbers to reconcile.

**Non-atomic binding swap window:** adding the new binding before removing the old one lets a publish enter **both queues**; removing the old binding before adding the new one leaves a gap where publishes route to neither queue. Never execute two sequential commands under heavy traffic assuming they behave atomically.

Risk-reduction options include:

- Introducing a **very brief publisher pause** solely for swapping routing.
- Using a **versioned routing key/exchange** and switching the publisher's target via a controlled config/feature flag, keeping the old route for legacy messages.
- If a **dual-routing** window is unavoidable, accept and deduplicate messages by event ID, ending the overlap only once consumers are ready.

Another option is **dual publishing** from the application to both paths. While helpful in some upgrades, it performs two separate sends with two separate confirm outcomes. Use it only when your domain handles partial success (one side succeeds, the other fails); never treat dual publishing as an atomic transaction.

### 4.3. Strategy C: bridging remaining messages

Sometimes you cannot wait for old business consumers to finish draining, yet you need existing backlog moved onto the new queue type. Write a controlled forwarding worker:

```text
Source: orders.created.v1            Target: orders.created.q.v2

1. Consume one message from the source queue with manual ACK.
2. Preserve payload and essential metadata (event ID, content type,
   headers, correlation ID, timestamps where appropriate).
3. Publish the message to the target queue or a dedicated forwarding
   exchange with exact routing.
4. Wait for publisher confirm; also handle publisher returns if mandatory.
5. ACK the source message only after confirming a valid publish outcome
   per system criteria.
6. On failure or indeterminate outcome, do not ACK source; apply bounded
   retries and rely on target idempotency for potential duplicates across
   both queues.
```

If the bridge uses the **default exchange** `""` with the target queue name as routing key, verify the target queue exists, the user has permissions, and returns are handled; this targets the **exact destination queue**, avoiding accidentally fanning out via existing bindings back into the old queue. A dedicated migration exchange is also clean for complex topologies.

No standard AMQP transaction guarantees **atomic consume–publish–ACK across two queues and external systems**. For instance, if the bridge confirms publishing to the new queue and crashes before ACKing the source queue, the broker redelivers the source message, causing **duplicates at the target**. Stable event IDs and idempotent target consumers are essential.

For massive data or streams, evaluate compatible migration tools, throughput limits, retention, and resume support; never run an ad-hoc "get and publish" script in production without validating these semantics.

## 5. Spring AMQP example: preparing a classic-to-quorum migration

Suppose the application has a topic exchange `orders.events` and an old classic queue `orders.created.v1`. The target is a new quorum queue `orders.created.q.v2`. Publishers continue publishing `order.created` to `orders.events`.

### 5.1. Preparing the target queue with QueueBuilder

```java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderQueueMigrationConfig {

    public static final String EXCHANGE = "orders.events";
    public static final String OLD_QUEUE = "orders.created.v1";
    public static final String NEW_QUEUE = "orders.created.q.v2";
    public static final String ROUTING_KEY = "order.created";

    // Create only the new queue; do not bind it to live exchange traffic yet
    @Bean
    public Queue ordersCreatedQuorumQueue() {
        return QueueBuilder.durable(NEW_QUEUE)
                .quorum()
                .build();
    }
}
```

When `RabbitAdmin` auto-declares topology beans in standard Spring config, the target queue is created. Notice this example **does not yet define a `Binding` for the new queue**, so messages published with `order.created` still follow existing exchange bindings; traffic does not shift just because the new queue exists.

If the new queue was previously created with a different type, redeclaring it causes `PRECONDITION_FAILED`. Never delete a queue to "fix" the error before inspecting its type and contents.

### 5.2. Declaring the new binding only at cutover time

Once publishers are paused and cutover prerequisites are verified, an operator or migration workflow can declare the new binding via `AmqpAdmin`:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.amqp.core.AmqpAdmin;

public class OrderRoutingCutover {

    public void activateNewQueue(AmqpAdmin admin,
                                 Queue newQueue,
                                 TopicExchange ordersExchange) {
        Binding newBinding = BindingBuilder
                .bind(newQueue)
                .to(ordersExchange)
                .with("order.created");

        admin.declareBinding(newBinding);
    }
}
```

This is an **operational illustration**, not code that runs automatically on Spring startup: `admin`, `newQueue`, and `ordersExchange` must be injected from application configuration. During cutover, you must also **remove the old binding** via a controlled administrative step and verify both routes. Performing this while publishers are paused avoids message gaps or duplicates from overlapping bindings.

Avoid registering the new binding as an auto-declared `@Bean` during preparation if your intent is **not to receive traffic yet**. Also ensure redeploying or auto-declaring an older application build cannot accidentally **recreate the old binding** after cutover.

### 5.3. New consumer and publisher

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderCreatedQuorumListener {

    @RabbitListener(queues = OrderQueueMigrationConfig.NEW_QUEUE)
    public void onCreated(String orderId) {
        // Implement idempotent business processing by event ID in production.
        System.out.println("New quorum queue received order " + orderId);
    }
}
```

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void created(String orderId) {
        rabbitTemplate.convertAndSend(
                OrderQueueMigrationConfig.EXCHANGE,
                OrderQueueMigrationConfig.ROUTING_KEY,
                orderId);
    }
}
```

Publishers **need no code changes** when keeping the same exchange and routing key; which queue receives messages depends on bindings at the moment the broker routes the publish. Still, running the new listener before cutover only makes sense once the target queue exists; and if both bindings stay active on the same key during transition, **both queues receive copies of each event**.

The snippet uses a `String` payload to illustrate routing. In production, attach an event ID/correlation ID, schema, and idempotent processing; changing queue types can also affect retry, DLX, and delivery-limit mechanics.

### 5.4. Connection configuration

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    virtual-host: ${RABBITMQ_VHOST:/orders}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
```

This is standard Spring Rabbit AMQP 0-9-1 configuration for Spring Boot versions supporting these properties. The vhost must exist and the user must hold role-appropriate permissions. Enabling confirms/returns allows receiving feedback, yet **the application must process confirm callbacks/futures and returns** to decide on retries, errors, or marking an event accepted by the broker.

Spring listener `AUTO` mode means the container ACKs after successful processing; it is **not** protocol `autoAck=true`. When switching queue types, verify error handling and requeue behavior under the new consumer.

## 6. Phased migration plan in detail

A safe plan specifies **owners, pass gates, rollback actions, and acceptable downtime**. The table below fits a classic → quorum migration with a brief publish pause.

| Phase | Actions | Exit gate |
| --- | --- | --- |
| **0. Preparation** | Inventory queues/bindings, measure backlog, define SLAs, message types, and retry/DLX behavior | Baseline metrics and dependency list complete |
| **1. Provision new queue** | Create new-named quorum queue, permissions, DLX, policies, alerts | Queue type verified; quorum members healthy; not yet receiving live traffic |
| **2. Isolated test** | Publish test messages over an isolated path; verify consumer, ACK, and failure paths | Messages processed accurately; error paths match expectations |
| **3. Quiesce** | Pause producers and scheduled emitters; wait for in-flight publisher confirms | Zero unresolved publishes; clean data boundary |
| **4. Drain source** | Drain old queue with existing consumers or confirmed bridge | `ready=0` and `unacked=0`; DLQs/retries reviewed |
| **5. Cut over routing** | Enable new binding and remove old binding while publishers stay paused | Topology verified free of extra routes or gaps |
| **6. Resume traffic** | Enable new listeners and publishers; watch confirms, returns, redeliveries, backlog | New flow runs within error thresholds |
| **7. Stabilize** | Observe over an adequate window and reconcile events by ID | No missing messages; no business discrepancies |
| **8. Cleanup** | Retire old consumers/bindings; delete old queue **after operational sign-off** | Sign-off recorded and recovery plan archived |

If publishes cannot stop, replace phases 3–5 with a **versioned routing** or coordinated cutover plan with duplicate and ordering controls as in section 4.2. Never copy this table mechanically if event sources cannot pause.

### 6.1. Defining concrete success criteria

Minimum criteria to verify:

1. **Topology:** target queue is in the right vhost with the right type; target binding exists and unintended legacy bindings are gone.
2. **Legacy data:** old queue has zero ready/unacked; DLQs/retry/delay queues have been inventoried and handled per plan.
3. **New data:** test messages carrying event IDs are published and processed cleanly; publisher confirms and returns reconcile.
4. **Zero business loss:** source events and processing outcomes match by ID, not merely by aggregate message count; duplicates are logged and handled safely.
5. **Availability:** replicas/quorum are healthy, disk and RAM headroom are sufficient, and failover has been rehearsed appropriately.
6. **Observability:** alerts for backlog, unacked, redeliveries, DLQs, and consumers are active.

Remember **an empty old queue alone does not prove zero data loss**: a message could have been ACKed even though business processing failed if the consumer ACKed prematurely. Reconciling by event ID and business state is a far stronger check.

## 7. Data risks and mitigations

### 7.1. Message loss during binding swap

If a producer publishes after the old binding is removed but before the new binding is created, the exchange cannot find a matching queue. Unroutable messages may be dropped or returned depending on settings. To reduce risk:

- Pause publishes and await confirms for in-flight messages before altering routes.
- Enable `mandatory` and handle publisher returns where appropriate.
- Verify bindings immediately before resuming traffic; never assume success from a single admin call.

### 7.2. Same message appearing in both queues

While both old and new queues are bound to `order.created`, **each queue** receives a copy of every publish. That is valid exchange fan-out; if both consumers execute the same business logic, **double side effects** occur unless the application is idempotent.

Use a stable event ID and verify processed state before issuing invoices, transferring funds, or updating balances. A unique constraint, processed-events table, or appropriate database transaction ensures each business effect applies at most once.

### 7.3. Retries and changed processing order

When old and new consumers run simultaneously, newer events can complete before older ones. Higher concurrency or redeliveries can also reorder completion even within a single queue.

If strict ordering is a business invariant, prefer pausing and draining completely, or use key-based partitioning, sequence/version numbers, and progress gating. Never rely on RabbitMQ delivery timing to infer database commit order.

### 7.4. Handling dead-letter and delayed messages

An old queue may have configured DLX, TTL, delivery limits, policies, or a retry loop routing through auxiliary queues. When migrating the primary queue:

- Inventory **DLQs**, retry queues, and auxiliary exchanges/bindings too.
- Decide whether messages sitting in those queues should be **republished to the new queue**.
- Check for queue/exchange names hardcoded in policies and recoverer code.
- Evaluate differences in dead-letter strategy, delivery limits, and quorum queue behavior before going to production.

Messages in a DLQ **do not move automatically** just because the primary queue was renamed or changed type. An old retry path pointing back to the old queue can make cutover look complete only for failing messages to reappear on the legacy path later.

### 7.5. Capacity and performance

During parallel operation, total disk usage may **increase** due to new queue replicas and backlog; dual routing multiplies logical copies. For quorum queues, monitor cluster quorum state, member count, leaders, disk space, publish/confirm latency, and ACK latency.

All vhosts in the same broker/cluster still share CPU, RAM, disk, and network. Assess capacity and workload before introducing new production queues.

## 8. Verifying via admin commands and test suites

### 8.1. Checks before, during, and after cutover

```bash
# Inspect queue types and backlogs in the same vhost
rabbitmqctl list_queues -p /orders name type messages_ready messages_unacknowledged consumers

# Inspect topology to confirm no leftover bindings remain
rabbitmqctl list_bindings -p /orders source_name destination_name routing_key

# Verify exchanges, vhost, and routing types
rabbitmqctl list_exchanges -p /orders name type durable
```

With appropriate privileges, use the RabbitMQ Management UI to inspect queue details, policies, leaders, and members where exposed. Capture metric snapshots at each phase for comparison.

### 8.2. Recommended practical test suite

| Test case | How to test | What to observe |
| --- | --- | --- |
| Correct queue type | Declare `orders.created.q.v2` and inspect queue details | New type is quorum; arguments match expectations |
| Correct post-cutover routing | Publish `order.created` from test producer | Only the new queue receives messages per intended topology |
| Safe bridge | Simulate bridge crash after publish confirm but before source ACK | Zero message loss; consumer deduplicates by event ID |
| Unroutable | Publish an unbound key in test with mandatory/returns enabled | Producer records the return instead of assuming delivery |
| Consumer failure | Make listener throw an exception under explicit retry policy | Bounded redelivery/DLX behavior; no ACK before business commit |
| Node failure | Test failover in a test cluster with quorum | Application reconnects; queue and data recover per real guarantees |
| Old backlog | Pause source consumer and inspect `ready`/`unacked` | Never declare drain complete while unacked > 0 |
| Rollback | Rehearse reverting to old route or handling post-cutover messages | Zero loss or duplicate processing beyond acceptable bounds |

After a producer sends a message, `RabbitTemplate.convertAndSend(...)` returning normally **does not mean** the broker persisted it or a consumer ACKed it. Cross-check publisher confirms, publisher returns, consumer ACKs, business outcomes, and event IDs.

## 9. Rollback and cleanup

Feasible rollback options depend on **how far cutover has progressed**:

| Stage | Feasible action | Condition |
| --- | --- | --- |
| Before new binding created | Keep legacy path; delete test queue if verified empty | No valid production data entered the new queue |
| Binding swapped, publishers still paused | Restore old routing while publishers stay paused | Topology verified; zero unresolved messages |
| Publishers already sent messages to new queue | Pause publishes, inventory target backlog, and decide whether to drain/replay/bridge back | Never assume flipping bindings alone suffices; messages already in the new queue remain there |
| Old queue already deleted | Must rely on recovery plan / event source and retained backups | No old queue remains for immediate rollback |

**Never delete the old queue simply because the new queue appears healthy.** Wait through an observation period, reconcile business records, confirm no legacy consumers, retries, or DLQs still reference the old queue, and only then schedule cleanup.

Conversely, do not leave two topologies bound to the same routing key indefinitely. Once stable, clean up old bindings, remove unused listeners, and update operational docs so redeploying an old app version cannot accidentally recreate legacy routes.

## 10. Pre-deployment checklist

- [ ] Inventory old queue: vhost, type, arguments, DLX/policies, backlog, and consumers.
- [ ] Select new queue type from real requirements; verify supported features and RabbitMQ version.
- [ ] Define a **new queue name** and topology plan; do not expect in-place `x-queue-type` changes.
- [ ] Explicitly pick **pause/drain**, **parallel cutover**, or **bridge**.
- [ ] Define how to prevent gaps/duplicates during routing changes (publisher pause or versioned routes).
- [ ] Ensure event IDs/idempotency and publisher confirms/returns handling.
- [ ] Check both `messages_ready=0` **and** `messages_unacknowledged=0` when confirming drain.
- [ ] Inventory retries, DLX, DLQ, delays, and hardcoded queue names.
- [ ] Size cluster/quorum capacity and configure alerts.
- [ ] Rehearse failure scenarios, reconcile data, prepare rollback, and delete the old queue only after verification.

**Key takeaway:** Queue type in RabbitMQ is fixed at declaration time; replacing classic with quorum or stream requires a **verified routing cutover and data migration plan**. Spring AMQP helps define new queues with `QueueBuilder` and organize producers/consumers with `RabbitTemplate` and `@RabbitListener`; yet preventing message loss and duplicate processing relies on combining publisher confirms, consumer ACKs, retry/DLX handling, idempotency, reconciliation, and operational monitoring.

### References

- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Classic Queues](https://www.rabbitmq.com/docs/classic-queues)
- [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Policies](https://www.rabbitmq.com/docs/policies)
- [Spring AMQP — Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html)
- [Spring AMQP — Receiving Messages](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages.html)
