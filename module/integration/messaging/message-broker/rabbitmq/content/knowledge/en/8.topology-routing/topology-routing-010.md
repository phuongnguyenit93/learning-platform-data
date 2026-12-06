# Changing Bindings and Migrating Topology Without Disrupting Processing in RabbitMQ

## 1. Context and Expected Outcomes

A RabbitMQ system typically evolves over time. Initially Billing Service listens only to `order.created` via a **direct exchange** and queue `billing.orders`. After a few months, the system needs to add the `order.payment.*` event family, standardize a new routing key, migrate the queue to quorum, or split subscribers by business domain.

If done hastily—deleting the old binding before creating the new binding, switching publishers before consumers are ready, or deleting the old queue while unacked messages remain—applications can **drop messages**, cause duplicate processing, or stall during deployment.

This lesson belongs to the **Topology and Routing** chapter in the module on building asynchronous messaging systems with RabbitMQ. The goal is to build a step-by-step process for **changing bindings and migrating topology** that avoids message-receipt gaps, drains existing backlogs, and provides a rollback path on error. Examples use both RabbitMQ Java Client and Spring AMQP, and connect to publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limits, security, and cluster operations.

After this lesson, you will be able to:

1. Distinguish changing a **binding** from migrating a **queue**, **exchange**, **routing key**, and **queue type**.
2. Use the **bind-before-unbind** strategy to prevent routing gaps when changing bindings.
3. Prepare new topology and new consumers before cutting over publishers.
4. Explain risks of **duplicates**, **split traffic**, and **in-flight messages** during parallel operation.
5. Determine when it is safe to stop old consumers, remove old bindings, and delete old queues.
6. Organize rollouts/rollbacks with publisher confirms, mandatory returns, ACK/NACK, and idempotency.
7. Monitor migration progress using RabbitMQ metrics and application logs.

> **Scope of "non-disruptive":** The goal is maintaining valid routing paths and processing continuity during transitions. No single binding-change command automatically guarantees *zero loss, zero duplication, and exactly-once business processing* across arbitrary network or process failures. Real guarantees must be designed and verified across multiple layers.

## 2. Which Resources Make Up a RabbitMQ Topology?

A topology is the set of **exchanges, queues, bindings, and policies/arguments** that enable the broker to route messages.

~~~mermaid
flowchart LR
    P["Order Service<br/>publisher"] -->|"exchange=orders.events<br/>routingKey=order.created"| EX["Exchange<br/>orders.events"]
    EX -->|"binding: order.created"| Q["Queue<br/>billing.orders"]
    Q --> C["Billing consumer"]
    Q -.->|"DLX on error per config"| DX["Dead-letter exchange"]
    DX --> DQ["Dead-letter queue"]
~~~

| Resource | When changed | Typical risks |
| --- | --- | --- |
| **Binding** | Add/remove rule connecting exchange to queue | New messages stop routing, or unintended message types arrive |
| **Publisher routing key** | `order.created` becomes `order.v2.created` | Consumers/topology do not support the new key yet |
| **Queue name** | `billing.orders` becomes `billing.orders.v2` | Old backlog does not move automatically; two queues may process the same event |
| **Exchange name/type** | Switching `orders.events` to `commerce.events` or direct to topic | Producers and consumers switch at different times; exchange type cannot change in-place |
| **Queue type** | Classic to quorum | Cannot arbitrarily alter the type of an existing queue |
| **DLX/retry policy** | Changing error-message paths | Waiting retries may return to old topology or route incorrectly |
| **Consumer group** | Multiple consumers on one queue into separate queues | Difference between competing consumers and each subscriber receiving a copy |

### 2.1. Routing Key Is Not Binding Key

Publishers pass the **routing key on each publish**:

~~~java
channel.basicPublish(
    "orders.events",
    "order.created",  // routing key for this publish
    properties,
    body
);
~~~

Binding keys are declared in the topology:

~~~java
channel.queueBind(
    "billing.orders",
    "orders.events",
    "order.created"  // binding key
);
~~~

With a direct exchange, both keys must be identical; with a topic exchange, bindings can use patterns like `order.*` or `order.#`. Changing one side while forgetting the other is a classic cause of messages failing to enter queues.

## 3. Classify the Change Before Choosing a Strategy

Do not label every task "changing a binding", since scenarios carry different risk profiles.

| Scenario | Does destination resource change? | Is there old backlog to handle? | Baseline strategy |
| --- | --- | --- | --- |
| **A. Change binding key, keep same queue** | No | Backlog stays in the same queue | **Add new binding → verify → remove old binding** |
| **B. Change producer routing key** | Usually no | Old producers may still send old key | Consumer compatible with both → bind both → switch producers |
| **C. Rename queue** | Yes | **Yes**, old queue holds old messages | Create new queue → new consumer → switch routing → drain old queue |
| **D. Change exchange** | Yes | Depends on destination queues | Build new exchange → controlled bridge/dual publish → switch producers |
| **E. Classic to quorum** | Yes | **Yes** | Create new quorum queue → switch incoming route → drain/cut over |
| **F. Change retry/DLX** | Possibly multi-hop | **Yes**, including messages waiting on TTL | Migrate normal/retry/DLQ paths in order |

Before executing, answer:

- Which messages **must strictly be processed**?
- Is duplicate processing tolerable, or can side effects be made idempotent?
- Can producers pause? If not, a **continuous** receiving path is needed during rollout.
- Is there enough capacity for two queues/consumers to run in parallel?
- Do DLXs, delayed retries, alternate exchanges, policies, and schedulers depend on old names?
- Can you roll back if only part of the topology has changed?

## 4. Five Safety Invariants in Migration

### Invariant 1 — Leave No Routing Gap

For critical messages, at every instant of rollout there must be **at least one valid path** from the exchange receiving publishes to a queue capable of processing them. For example, add the new binding **before** removing the old binding.

### Invariant 2 — Have Compatible Consumers Before New Messages Arrive

Never emit `order.v2.created` while running consumers can only parse v1 payloads. New consumer versions must support both old and new formats during transition; drop legacy support only after old producers are retired and old backlogs are drained.

### Invariant 3 — Do Not Treat Binding Commands as Data-Move Commands

`queueBind` and `queueUnbind` affect only **messages routed after the change takes effect**. They **do not move** messages already sitting in an old queue into a new queue and **do not ACK** backlogs.

### Invariant 4 — Expect Potential Duplicates and Handle Them Safely

Dual-routing phases or producer retries can create extra processing attempts. Consumers should use an **idempotency key** such as an event ID or business operation ID. Never rely solely on delivery tags, since tags are valid only within the delivering channel.

### Invariant 5 — Remain Observable and Rollback-Capable

Define clear signals to **proceed / pause / roll back**: publish rates, queue ready/unacked, consumer ACKs, publisher returns, parse errors, DLQs, and lag. Save topology definitions/versions so old routes can be restored.

## 5. Strategy A: Bind-Before-Unbind on the Same Queue

Suppose Billing Service uses **topic exchange** `orders.events` and queue `billing.orders`:

~~~text
Initial:
orders.events --[order.created]--> billing.orders

Target:
orders.events --[order.v2.created]--> billing.orders
~~~

If you run `queueUnbind` first and then `queueBind`, there is a window where **no binding matches** the key publishers are actively sending. Messages in that window can be returned or dropped depending on `mandatory` and alternate exchanges.

### 5.1. Safe Phases

~~~mermaid
flowchart TB
    A["T0 — Old binding only<br/>order.created"] --> B["T1 — Add new binding<br/>order.created + order.v2.created"]
    B --> C["T2 — Deploy compatible consumer<br/>and verify new key"]
    C --> D["T3 — Gradually switch publishers<br/>to order.v2.created"]
    D --> E["T4 — Monitor, wait for old-key producers<br/>and relevant retry windows to finish"]
    E --> F["T5 — Unbind old key<br/>keep only order.v2.created"]
~~~

**Rule:** Keep the old binding until no producer or retry path is expected to emit the old key. If compatible consumers can be deployed before adding the new binding, do so beforehand so v2 messages are never hit by old code.

State table:

| Phase | Binding `order.created` | Binding `order.v2.created` | Producer | Consumer |
| --- | :---: | :---: | --- | --- |
| T0 | Yes | No | Old key | V1 |
| T1 | Yes | Yes | Old key | Ready for V1/V2 |
| T2 | Yes | Yes | Old/new for testing | V1/V2 |
| T3 | Yes | Yes | Increasing new key | V1/V2 |
| T4 | Yes | Yes | Officially new key | V1/V2 |
| T5 | No | Yes | New key | Can retire V1 per plan |

### 5.2. Do Multiple Bindings Matching the **Same Queue** Cause Duplicates?

Suppose queue `billing.orders` has both `order.#` and `order.created` bindings. One publish of `order.created` matches both, yet RabbitMQ routes **one logical copy into that queue** for that publish, not two copies just because two bindings matched.

This **differs** from a publisher calling `basicPublish` twice or a message routing to **two separate queues**. Those cases can produce two business executions.

### 5.3. Benefits and Limitations

Benefits:

- No need to create a new queue or migrate backlog.
- Consumers continue reading from the same queue.
- Easy rollback: the old binding stays active throughout the parallel phase.

Limitations:

- If the new binding is too broad, the queue may receive more message types than expected and consumers must understand the new schema.
- Adding a binding does not atomically update every publisher/consumer simultaneously.
- If new producers are enabled before the new binding is live, a gap still occurs.
- If the old topology is a **direct exchange** and the new binding needs wildcards, `*`/`#` cannot behave like topic wildcards; an exchange strategy change is needed.

## 6. Strategy B: Changing Routing Keys and Event Contracts

For example, replacing `order.created` with `order.v2.created` to represent a new schema.

**Do not equate changing a routing key with changing a payload schema.** You can change the key while keeping the old body, or keep the key while changing the body. For breaking schema changes, use explicit versioning and consumer-first rollout.

### 6.1. Consumer-First Plan

1. Deploy consumers capable of understanding **both v1 and v2**, or dispatching on `type`/`schemaVersion`.
2. Add bindings for both `order.created` and `order.v2.created` on the same queue if appropriate.
3. Test publishing a sample v2 message, reading the body properly, and ACKing.
4. Migrate publisher groups gradually to the new key; monitor returns, confirms, and consumer errors.
5. Wait until old publishers, old outbox rows, and old retries stop emitting the old key.
6. Remove the old binding, then retire old schema-parsing code.

### 6.2. Do Not Confuse "Supporting Two Keys" with "Sending Two Copies"

For **the same queue**, keeping two bindings does not cause duplicates when publishers send **one message with one routing key**.

However, if a publisher intentionally **dual-publishes** the same logical event under both `order.created` and `order.v2.created`, consumers reading the same queue will receive **two messages**. Verify whether dual-publishing is truly needed and protect with an invariant event ID.

### 6.3. When to Version Events?

You can use:

~~~text
routing key = order.created
type        = order.created.v2
headers     = schemaVersion: 2
~~~

or:

~~~text
routing key = order.v2.created
type        = order.created.v2
~~~

Both are valid if **inter-service contracts agree**. Prefer keeping routing key semantics stable and evolving schemas in a backwards-compatible way whenever possible, rather than forcing every subscriber to edit bindings for every added field.

## 7. Strategy C: Migrating from an Old Queue to a New Queue

Suppose Billing Service consumes `billing.orders.v1` and must move to `billing.orders.v2`.

~~~mermaid
flowchart LR
    P["Publisher"] --> EX["Topic exchange<br/>orders.events"]
    EX -->|"old binding"| O["billing.orders.v1"]
    EX -->|"new binding"| N["billing.orders.v2"]
    O --> C1["Consumer V1<br/>drain backlog"]
    N --> C2["Consumer V2<br/>ready"]
~~~

This is harder than changing a binding on the same queue, because **an empty new queue does not mean the old backlog has been processed**.

### 7.1. Migration Steps

1. **Prepare:** Declare the new queue with proper name, type, durability, arguments, and policies; create new bindings.
2. **Consumer readiness:** Start V2 consumers and verify connections, permissions, ACKs, and schemas.
3. **Cutover:** Ensure all new publishes have a path to the new queue (via binding or routing/exchange switch).
4. **Observe:** Monitor both old and new queues, and track whether parallel deliveries represent the same event.
5. **Drain:** Keep V1 consumers running until V1 backlog and in-flight work finish.
6. **Finalize:** Remove old bindings once producers/retries stop using the old path; delete queue V1 only after confirming no needed messages remain.
7. **Cleanup:** Remove old consumers/configs/policies and update dashboards, runbooks, and DLX/retry rules.

**Exact step ordering changes with cutover approach.** If the same exchange and same routing key are bound to **both queues**, **each new publish enters both queues** until the old binding is removed. That produces two deliveries and can trigger **two business executions**.

### 7.2. Two Relatively Safe Cutover Models

| Model | Path of new messages during cutover | Advantage | Trade-off |
| --- | --- | --- | --- |
| **Temporary dual-route** | Each publish enters old queue **and** new queue | Both paths receive; full end-to-end verification | Duplicate processing if both consumers execute side effects |
| **Coordinated cutover** | Create new queue, ready consumers, then switch target; old queue only drains | Minimizes duplicate new messages | Must tightly control binding/producer switch timing and boundary failures |
| **Shadow consumer** | New queue receives messages yet only validates/logs without side effects | Easy schema and throughput verification | Still consumes queue/storage/network; does not replace final consumer cutover |

With dual-routing, V2 can run in **shadow mode** and enable side effects only after cutover. Alternatively, both V1 and V2 process while **idempotency** ensures one event ID produces at most one business mutation. Never let two billing/email systems run independently and hope the broker picks only one.

### 7.3. Where Do Messages Already in the Old Queue Go?

No `queueBind` command "copies backlog from V1 to V2". Those messages stay in `billing.orders.v1` until V1 consumers process and ACK them, or until moved by a **controlled consume–republish process**.

If using a migration consumer to republish old messages:

1. Read old messages with **manual acknowledgement**.
2. Publish to the new destination with appropriate routing key and properties.
3. **Await publisher confirm** for the new publish and check unroutable conditions.
4. ACK the old message only after the new publish is confirmed per reliability policy.
5. If connection drops after confirm yet before old ACK, the message may redeliver: idempotency/deduplication is required.

This pattern provides **at-least-once semantics under controlled operational conditions**, not an atomic cross-queue transaction. Account for retries, DLX, TTL, ordering, and target durability.

## 8. Strategy D: Migrating Exchanges or Exchange Types

### 8.1. Do Not Change Exchange Type In-Place

RabbitMQ forbids re-declaring an exchange **with the same name** but incompatible type/attributes. For instance, trying to turn `orders.events` from direct into topic via `exchangeDeclare` on the same name triggers `PRECONDITION_FAILED` and closes the channel.

Standard approach:

1. Create a **new exchange** `commerce.events.v2` of type topic.
2. Declare/bind queues that need to receive from the new exchange.
3. Verify consumers are ready and publishers hold write permission on the new exchange.
4. Migrate producers in waves or configure an evaluated bridge/dual-publish.
5. Confirm no publishes remain on the old exchange before removing old exchanges/bindings.

### 8.2. Two Mechanisms Supporting a Parallel Phase

**Producer dual-publish:** producers emit the same logical event to both old and new exchanges.

~~~text
Producer
  ├── basic.publish(orders.events, "order.created")
  └── basic.publish(commerce.events.v2, "order.created")
~~~

This can send the same event into **the same queue or two queues**, depending on topology. Each publish is a separate operation with its own confirm; one succeeding while one fails is possible. When coordinating with a database, consider an outbox and a multi-target dispatcher keeping a stable event ID.

**Exchange-to-exchange binding (E2E):** RabbitMQ supports binding a destination exchange to a source exchange in managed topologies. Java Client example:

~~~java
// destination, source, routingKey
channel.exchangeBind(
    "commerce.events.v2",
    "orders.events",
    "order.#"
);
~~~

With compatible bindings and exchange types, messages published to the source exchange route onward through the destination exchange. Inspect the topology graph, duplicate possibilities when multiple paths reach one queue, and E2E behavior on your RabbitMQ version. **Do not arbitrarily enable dual-publish and an E2E bridge simultaneously**, as that inflates delivery counts and complicates reconciliation.

### 8.3. Notes on the Default Exchange

The default exchange is named `""`, and queues automatically bind to it by queue name. It is handy for sending commands straight to a queue, but does not replace a managed custom exchange topology.

When moving from publishing via the default exchange to a dedicated topic/direct exchange:

- Declare the new exchange and bindings **first**.
- Gradually switch publishers to the new exchange.
- Keep the old queue or migrate queues under a separate plan.
- Check mandatory returns for unmatched routing keys.
- Never assume changing `exchange=""` to `exchange="orders.commands"` automatically creates destination bindings.

## 9. Changing Queue Type: Classic to Quorum

Quorum queues have replicated logs and operational rules different from classic queues. **You cannot convert an existing classic queue into a quorum queue by changing `x-queue-type` while re-declaring the same name.** Queue type is part of the declaration contract, not a toggleable flag.

A sound plan:

| Step | Action |
| --- | --- |
| Prepare | Verify RabbitMQ version, cluster node count, disk, quotas, message types, and replication policy |
| Create new | Declare `billing.orders.quorum` with `x-queue-type=quorum`, durable, non-exclusive |
| Route | Add bindings to the new queue; choose coordinated cutover or dual-route with idempotency |
| Consumer | Start new listeners; verify prefetch, ACKs, poison messages, and DLQ |
| Drain | Keep consuming remaining data from the old classic queue |
| Verify | Monitor confirm latency, follower/leader health, disk, ready/unacked, and backlog bytes |
| Finalize | Remove old bindings and delete classic queue **only after data is processed/reconciled** |

Java Client example creating a new quorum queue:

~~~java
Map<String, Object> args = new HashMap<>();
args.put("x-queue-type", "quorum");

channel.queueDeclare(
    "billing.orders.quorum",
    true,   // durable
    false,  // exclusive
    false,  // autoDelete
    args
);
~~~

Full code must import `java.util.Map` and `java.util.HashMap`. Quorum queues must be deployed on a cluster with sufficient replicas and resources if node fault tolerance is required. Creating a quorum queue on a single-node broker does not provide node fault tolerance.

Do not swap only the queue name while forgetting dead-lettering, retries, delivery limits, security permissions, or resource limits; policies for the new queue type may differ from the old queue.

## 10. General Rollout Workflow: Expand → Migrate → Contract

A process applicable across many scenarios:

### Phase 0 — Survey Current State

Gather:

- Lists of exchanges, queues, bindings, virtual hosts, queue types, and arguments.
- Publishers using the old exchange/routing key, including batch jobs/outbox/retry dispatchers.
- Consumers reading the old queue; ready/unacked counts and redelivery frequency.
- DLX, retry queues, queue TTL, max-length, alternate exchanges, policies, and permissions.
- Whether current consumers support the new schema; idempotency readiness and side effects.
- Baseline throughput, publish confirm latency, queue depth, disk, and memory.

### Phase 1 — Expand

Declare the new topology **without deleting the old topology**. Deploy updated consumers supporting both v1/v2 if needed. Verify the new queue exists, bindings are valid, and consumers receive/ACK test messages.

### Phase 2 — Migrate

Shift publishers or bindings **incrementally**, monitoring continuously. If both paths run concurrently, use shadow processing or idempotency and cap load. Record exact start/full-cutover timestamps for the old flow.

### Phase 3 — Drain

Keep old consumers running to clear waiting and unacked messages. Check whether retries can loop back into the old path; monitor queue stability over time rather than a single snapshot.

### Phase 4 — Contract

Once criteria are met:

- Remove old bindings.
- Retire old publisher/consumer code.
- Update policies and dashboards.
- Delete old queues/exchanges under a dedicated change ticket, checking retention/backups.
- Monitor closely post-cutover.

**There is no requirement to finish every phase in a single deployment.** In multi-instance systems, separating steps makes observation and rollback far safer.

## 11. Java Client: Phased Binding Migration Tool

This example targets **Scenarios A/B: same queue, changing binding key**, not an automated queue or backlog migrator. Run on a lab broker and execute `finalize` only after verifying conditions.

Assume:

- Topic exchange: `lab.orders.events`.
- Queue: `lab.billing.orders`.
- Old binding: `order.created`.
- New binding: `order.v2.created`.

~~~java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

public final class BindingMigrationTool {
    private static final String EXCHANGE = "lab.orders.events";
    private static final String QUEUE = "lab.billing.orders";
    private static final String OLD_KEY = "order.created";
    private static final String NEW_KEY = "order.v2.created";

    public static void main(String[] args) throws Exception {
        if (args.length != 1 ||
                !("prepare".equals(args[0]) ||
                  "verify".equals(args[0]) ||
                  "finalize".equals(args[0]))) {
            throw new IllegalArgumentException(
                "Usage: BindingMigrationTool prepare|verify|finalize");
        }

        String user = System.getenv("RABBITMQ_USER");
        String pass = System.getenv("RABBITMQ_PASSWORD");
        if (user == null || pass == null) {
            throw new IllegalStateException(
                "Set RABBITMQ_USER and RABBITMQ_PASSWORD");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername(user);
        factory.setPassword(pass);

        try (Connection connection = factory.newConnection("binding-migrator");
             Channel channel = connection.createChannel()) {

            String phase = args[0];

            if ("prepare".equals(phase)) {
                channel.exchangeDeclare(
                    EXCHANGE, BuiltinExchangeType.TOPIC, true);
                channel.queueDeclare(
                    QUEUE, true, false, false, null);

                // Add old + new bindings; DO NOT delete old.
                channel.queueBind(QUEUE, EXCHANGE, OLD_KEY);
                channel.queueBind(QUEUE, EXCHANGE, NEW_KEY);
                System.out.println("PREPARED: both bindings present");

            } else if ("verify".equals(phase)) {
                // Passive declare: checks whether queue exists,
                // does not create a new queue if missing.
                channel.queueDeclarePassive(QUEUE);
                System.out.println(
                    "Queue exists. Inspect bindings and consumers separately.");

            } else {
                // DANGEROUS IF NOT DRAINED/VERIFIED:
                // run only after all producers/retries dropped old key.
                channel.queueUnbind(QUEUE, EXCHANGE, OLD_KEY);
                System.out.println("FINALIZED: old binding removed");
            }
        }
    }
}
~~~

### 11.1. Executing the Workflow

1. **Deploy consumers supporting both event types first.**
2. Run `BindingMigrationTool prepare` and verify bindings in the Management UI.
3. Publish test messages with **both routing keys**; confirm messages enter the queue and consumers ACK.
4. Shift publishers gradually to the new key, monitoring confirms/returns.
5. Wait for outbox/retries/old publishers to drain; observe metrics across an interval appropriate to the system.
6. Run `verify` to confirm the queue still exists; **still inspect bindings via UI/CLI**.
7. Only when criteria pass, run `finalize` to remove the old binding.
8. To roll back before `finalize`, simply revert publishers to the old key while consumers still support it. After `finalize`, **re-create the old binding before rolling back publishers**.

### 11.2. Tool Limitations

- `queueDeclarePassive` only checks basic queue existence/attributes; it **does not verify** bindings are right or consumers succeed.
- `queueBind`/`queueUnbind` are topology management commands, not tools to move/ACK older messages.
- There is no **global transaction** spanning binding changes, producer deploys, consumer deploys, and business databases.
- Removing a binding can be automatically **re-created** if another app using RabbitAdmin/topology recovery still declares the old binding. Keep the topology owner's configuration in sync.
- The example does not enforce authorization boundaries itself; migration accounts must have scoped permissions and auditing.

## 12. Java Client: Verifying Publishing to the New Key

After `prepare`, send a test message with `mandatory=true` and publisher confirms:

~~~java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.MessageProperties;
import java.nio.charset.StandardCharsets;

// Run inside a context with a valid Channel and prepared topology.
channel.addReturnListener(returned -> {
    System.err.println("UNROUTABLE key=" +
        returned.getRoutingKey() +
        ", reason=" + returned.getReplyText());
});

channel.confirmSelect();

byte[] payload = """
    {"eventId":"evt-migration-42","schemaVersion":2}
    """.getBytes(StandardCharsets.UTF_8);

channel.basicPublish(
    "lab.orders.events",
    "order.v2.created",
    true,  // mandatory: watch for return if unroutable
    MessageProperties.PERSISTENT_TEXT_PLAIN,
    payload
);

channel.waitForConfirmsOrDie(5_000);
~~~

This is an **illustrative snippet** requiring Java 15+ for text blocks; use a normal JSON string on older Java versions. In real applications:

- Use `content_type=application/json` rather than `PERSISTENT_TEXT_PLAIN` when bodies are JSON.
- Correlate returns/confirms **per message ID or correlation ID**, instead of just logging.
- A confirm ACK does not prove a consumer processed the message.
- Timeouts or disconnects after publishing can leave state **uncertain**; retries must preserve a stable event ID.
- Checking only "no return seen" is insufficient if async callbacks have not settled; inspect outcomes via the proper publisher returns/confirms APIs.

If a message goes to a valid exchange without matching any queue, `mandatory` triggers an unroutable return per protocol; account for alternate exchanges if configured.

## 13. Spring AMQP: Migrating Topology Across Deployments

In Spring Boot with `spring-boot-starter-amqp`, `RabbitAdmin` can declare topology from beans when connecting.

### 13.1. Preparation Version — Keep Both Bindings

~~~java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class BillingRoutingConfiguration {

    @Bean
    Declarables billingTopology() {
        TopicExchange events =
            new TopicExchange("lab.orders.events", true, false);
        Queue billing = new Queue("lab.billing.orders", true);

        return new Declarables(
            events,
            billing,
            BindingBuilder.bind(billing).to(events)
                .with("order.created"),
            BindingBuilder.bind(billing).to(events)
                .with("order.v2.created")
        );
    }
}
~~~

This configures the **expand** phase. Both routing keys feed the same queue as long as producers target the right exchange.

### 13.2. Consumer Supporting Both Schemas During Transition

~~~java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;
import java.nio.charset.StandardCharsets;

@Component
class BillingEventsListener {

    @RabbitListener(queues = "lab.billing.orders")
    public void handle(Message message) {
        String routingKey = message.getMessageProperties()
            .getReceivedRoutingKey();
        String json = new String(
            message.getBody(), StandardCharsets.UTF_8);

        if ("order.created".equals(routingKey)) {
            // TODO: parse v1, validate, process idempotently
            processV1(json);
        } else if ("order.v2.created".equals(routingKey)) {
            // TODO: parse v2, validate, process idempotently
            processV2(json);
        } else {
            throw new IllegalArgumentException(
                "Unsupported routing key: " + routingKey);
        }
    }

    private void processV1(String json) { /* business implementation */ }
    private void processV2(String json) { /* business implementation */ }
}
~~~

The snippet above is a skeleton whose handlers **contain no real business logic yet**. When the listener returns normally, a Spring listener container at `acknowledge-mode=AUTO` normally sends a consumer ACK per configuration; if it throws an exception, requeue/DLX behavior depends on exception type and container policy. Never let permanently invalid payloads loop indefinitely.

In production, distinguish versions via `type`/`schemaVersion` contracts, validate payloads, enforce idempotency, and separate parse errors from transient DB/API errors.

### 13.3. Finalize: Removing a Bean Does Not Unbind on the Broker

After cutover, you can update `Declarables` to **declare only the new binding**. However:

**Removing a `Binding` bean from Spring code does not automatically send `queue.unbind` to remove the existing binding on the broker.**

Therefore:

1. Deploy all application instances with configuration **no longer declaring the old binding**, if the app owns topology.
2. Remove the old binding on the broker via RabbitAdmin/management CLI/API or controlled automation.
3. Verify the old binding is not **re-declared** by any lingering old-version instance during reconnect/restart.
4. Inspect dashboards, DLX/retry policies, and rollback paths.

**Avoid deleting a binding manually on the broker while older Spring instances are still running**, because they can re-declare it and make the topology "flip-flop".

### 13.4. Publisher Switching Routing Key

~~~java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
class OrderPublisher {
    private final RabbitTemplate rabbit;

    OrderPublisher(RabbitTemplate rabbit) {
        this.rabbit = rabbit;
    }

    void publishCreatedV2(String json) {
        rabbit.convertAndSend(
            "lab.orders.events",
            "order.v2.created",
            json
        );
    }
}
~~~

Spring publisher confirms/returns must be enabled and their results handled when business logic requires it. Simply changing the routing key string in a method does not prove consumers are ready or v2 schemas are valid.

## 14. Managing In-Flight Messages: ACK, Drain, and Graceful Shutdown

During migration, a queue can contain:

- `messages_ready`: messages waiting to be delivered.
- `messages_unacknowledged`: delivered to consumers, awaiting broker receipt of ACK.
- `consumers`: active subscriptions receiving messages.
- Messages sitting in **retry queues**, delayed message systems, or unpublished outboxes.

**Never delete an old queue just because `messages_ready=0`.** Unacknowledged messages or delayed retries returning later may still exist.

### 14.1. Practical Drain Criteria

For `billing.orders.v1`:

1. Verify new publishers no longer route messages into V1.
2. Verify legacy publishers/outbox/cron jobs/DLX consumers feeding the old path have finished.
3. Wait for `messages_ready=0` and `messages_unacknowledged=0`.
4. Observe stability across a **long enough time window** to cover relevant retry/backoff delays and legacy batch jobs.
5. Reconcile processed business message counts or event IDs against authoritative sources when required.
6. Gracefully shut down V1 consumers; verify zero in-flight work remains.
7. Keep the old queue in observation state if policy permits before deleting it.

Ready/Unacked numbers are broker snapshots and do not prove no producer is about to publish to the old route.

### 14.2. Shutting Down Consumers Cleanly

Manual-ACK consumers should:

- Stop accepting new deliveries (`basicCancel` or listener container stop).
- Wait for running handlers to finish within a timeout.
- Send ACK/NACK on a **valid channel** before closing the channel.
- If work cannot complete, accept that the broker may **redeliver** unacked deliveries after connection loss and rely on idempotency.

Abruptly dropping connections causes unacked messages to be redelivered; that is no reason to set auto-ack on all consumers.

### 14.3. Preserving Message Order During Migration

When both V1 and V2 queues run concurrently, **there is no global processing order across the two queues**. V2 may process a newer event before V1 finishes an older event for the same aggregate.

If business logic needs ordering per `orderId`, consider:

- Keeping a single queue during binding changes when possible.
- Picking a coordinated cutover window and draining related message groups.
- Including version/sequence numbers in payloads and validating in consumers.
- Using optimistic concurrency / aggregate versioning in the database.
- Designing partition/key-based ordering explicitly.

Binding migrations do not preserve ordering across queues or across competing consumers.

## 15. Idempotency: The Key During Dual-Route Windows

RabbitMQ provides delivery and acknowledgement mechanics, not automatic **exactly-once business processing**. When an event enters two queues or a publisher retries after a lost confirm, side effects can run more than once.

### 15.1. Use a Stable Event ID

Example body:

~~~json
{
  "eventId": "evt-2026-0042",
  "eventType": "OrderCreated",
  "schemaVersion": 2,
  "orderId": "O-1042"
}
~~~

For the same **logical event**, publisher retries/dual-publishes should preserve a consistent `eventId`. Never mint a brand-new event ID just because of a resend.

### 15.2. Consumer Idempotency Tracking

A common pattern in database-backed systems:

~~~text
Inside transaction:
  1. INSERT (consumer_name, event_id) into processed_events table
     with a UNIQUE constraint.
  2. If already exists: skip repeating side effects.
  3. If insert succeeds: apply business updates.
  4. COMMIT transaction.
After transaction succeeds:
  5. ACK RabbitMQ delivery.
~~~

**Important:** recording the marker and updating business state must share an appropriate transaction to avoid "marked processed yet business update never ran". If side effects send emails or call external APIs outside DB transactions, add an outbox, target-API idempotency keys, and reconciliation.

### 15.3. Two Queues Receiving the Same Event for Different Services

Idempotency keys must be scoped to **the business consumer**. Billing Service and Audit Service must each process their own copy; never use a global dedup table where one service marking an event causes another service to skip it. Typically use `(consumer_name, event_id)` or a clearly scoped business operation ID.

## 16. Publisher Confirms, Returns, and Routing During Migration

### 16.1. Three Confirmations to Distinguish

| Mechanism | Who confirms? | Indicates | Does not indicate |
| --- | --- | --- | --- |
| **Publisher confirm** | Broker → publisher | Publish accepted by broker per queue/mechanism semantics | Consumer finished business work |
| **Publisher return** when `mandatory=true` | Broker → publisher | Message **was not routed** to any queue per applicable rules | Consumer succeeded |
| **Consumer ACK** | Consumer → broker | Delivery acknowledged by consumer on channel | External business transaction succeeded if code is buggy |

An unrouted publish can still receive a **publisher confirm ACK** in several situations. Therefore, during binding changes monitor **returns** as well as confirm latency.

### 16.2. Subtle Edge Cases

| Situation | Risk |
| --- | --- |
| Publisher switches to new key before new binding is created | Unroutable; message dropped/returned per config |
| Broker confirms ACK yet consumer fails parsing new schema | Message enters queue and may requeue/DLQ |
| Publisher times out after sending | Unclear if broker received; retry may duplicate |
| Dual-route to two queues, one overflows/rejects | Divergent state across targets; monitor each queue and confirms |
| New binding exists yet new queue has no consumers | Backlog grows; not a successful migration |
| Alternate exchange catches unmatched key | No expected publisher return even though business queue missed it |

When using an **alternate exchange**, a message unmatched on the primary exchange can route to the alternate exchange. This can mask a routing gap if you watch only return counts. Inspect alternate queues and actual processing too.

## 17. Retries and Dead-Lettering During Topology Changes

When a message is dead-lettered, RabbitMQ publishes it to the **dead-letter exchange** per relevant rules and policies. The dead-letter routing key can be the original key or an overridden key, e.g., via `x-dead-letter-routing-key`.

~~~text
Normal path:
  order.commands --[order.reserve]--> inventory.work.v1

Failure path:
  inventory.work.v1
      --DLX inventory.errors-->
  inventory.dlq

Retry path:
  inventory.retry
      --TTL / DLX inventory.commands-->
  inventory.work.v1
~~~

If you migrate publishers and normal bindings to `inventory.work.v2` yet forget to update the retry DLX, failed messages can **route back into V1 minutes or hours later**.

### 17.1. Checklist for Retry Topologies

- Which queues dead-letter? Which DLX names and routing keys are used?
- Which queues hold messages waiting on TTL/delay?
- Do retry consumers/dispatchers target old or new exchanges and routing keys?
- Are messages managed by delayed-exchange plugins, schedulers, or outboxes?
- Does the old DLQ still hold messages needing processing/replay?
- Could a dead-letter loop form between the two topologies?
- How do quorum queues handle delivery limits and redelivery metadata?
- Are policies applied to the new queues as well?

Do not delete old DLQs/retry queues as "housekeeping" before confirming retention and replay needs.

## 18. Load Limits During Parallel Operation

Dual-routing can substantially increase delivery counts and queue storage. For example, a 1 MiB body routed to **both V1 and V2**:

~~~text
100 events/s × 1 MiB × 2 queues = 200 MiB/s logical body delivery
~~~

That is logical payload alone, excluding headers, framing, disk writes, replication, or retries. Quorum queues add further replication cost.

Mitigations:

1. Keep dual-route windows **as short as needed** for testing/cutover; never leave them indefinitely.
2. Run V2 in shadow mode to avoid duplicate side effects.
3. Enforce approved queue depth/byte limits and overflow policies.
4. Tune consumer `prefetch` and concurrency to memory/CPU/downstream limits.
5. Watch publisher blocked/flow states, memory/disk alarms, and confirm latency.
6. Provision enough disk for both V1 **and** V2 backlogs during migration.
7. During rollback, avoid letting producers replay historical events simultaneously without deduplication.

Do not crank up `max_message_size`, RAM watermarks, or prefetch merely to hide an overly broad new binding.

## 19. Security and Cluster Operations

### 19.1. Authorizing Topology Changes

RabbitMQ users hold **configure**, **write**, and **read** permissions per vhost/resource. Not every publisher should be permitted to create/delete production queues or bindings.

A migration plan should:

- Use a dedicated identity for topology management with least-privilege permissions.
- Restrict who can delete queues/exchanges or edit DLX policies.
- Never place passwords/secrets in migration scripts or public logs.
- Enable TLS for connections over untrusted networks.
- Audit topology changes and record change/rollback instructions.

### 19.2. Clusters and Quorum

In a RabbitMQ cluster, topology changes may take effect and be observed at slightly different times across clients/nodes during faults or partitions; applications should not assume instantaneous global visibility.

For quorum queues, monitor **leader/replica health**, replication, disk I/O, and publisher confirm latency alongside queue depth. Migrating queue types raises load while V1 and V2 coexist.

### 19.3. Never Use Auto-Delete Queues to Hold Migration Backlogs

**Exclusive/auto-delete** queues are tied to consumer/connection lifecycles and are unfit for holding critical messages during lengthy topology migrations. Use stably named queues with proper attributes for work queues, retry queues, and DLQs.

## 20. Monitoring via Management UI, CLI, and Applications

### 20.1. Management UI

If the broker has the Management Plugin enabled:

1. Open `http://localhost:15672`.
2. Under **Exchanges**, verify exchange type and all bindings before/after changes.
3. Under **Queues and Streams**, monitor both V1/V2 queues: Ready, Unacked, consumer count, publish/deliver/ack rates.
4. Check **Connections/Channels**: application names, blocked/flow state, channel counts, errors.
5. Check DLQ/retry/alternate queues; do not watch only the primary queue.
6. Capture snapshots or metrics before removing the old binding.

### 20.2. RabbitMQ CLI Commands

If the service is named `rabbitmq` in Docker Compose:

~~~bash
docker compose exec rabbitmq rabbitmqctl list_exchanges name type durable
docker compose exec rabbitmq rabbitmqctl list_bindings source_name destination_name routing_key
docker compose exec rabbitmq rabbitmqctl list_queues name messages_ready messages_unacknowledged consumers
docker compose exec rabbitmq rabbitmq-diagnostics status
~~~

Ensure commands run against the **right virtual host**; a service in another vhost sees an entirely different topology. Columns/commands may vary by version; consult your broker's CLI help.

### 20.3. Key Metrics

| Category | Metric / signal | Decision supported |
| --- | --- | --- |
| Publisher | Publish rate by old/new exchange/key, confirms/returns/nacks | Have producers truly cut over? |
| Routing | Binding count, actual target queues, alternate routes | Do messages have valid paths? |
| Queue V1 | `messages_ready`, `messages_unacknowledged`, queue bytes | Is V1 drained? |
| Queue V2 | Ingress/delivery rate, lag, consumer count | Is the new path healthy? |
| Consumer | ACK rate, failures, parse errors, processing latency | Are messages processed cleanly? |
| Reliability | Redeliveries, dedup hits, DLQ size/age, retry attempts | Are duplicates or poison pills occurring? |
| Broker | CPU, RAM/disk alarms, network, confirm latency | Is dual-route overloading the broker? |
| Application | Event ID, schema version, routing key, service version | Can individual events be reconciled? |

**Note on returns:** When an alternate exchange is attached, seeing no `basic.return` may mean messages routed to the alternate exchange. Monitor **business destinations**, not a single metric in isolation.

## 21. Rollback: Preparing Before Removing Bindings

### 21.1. Rollback by Phase

| Current phase | Possible rollback | Precondition |
| --- | --- | --- |
| Only added new binding | Remove new binding if no producer relies on it | Old consumer still running |
| Partially switched publishers | Revert publishers to old key | Old binding and old consumer schema still supported |
| Fully switched publishers, old binding intact | Toggle feature flag/config back to old key | Confirms/returns and idempotency tested |
| Already unbound old key | **Re-bind old key first**, then roll back publishers | Topology owner does not clash/recreate wrongly |
| Dual-routing V1/V2 | Stop ramping V2 traffic, keep V1 processing | Duplicate side effects prevented and reconciled |
| Queue V1 already deleted | Cannot roll back bindings alone to restore V1 messages | Requires recovery/backup/replay/outbox per system |

### 21.2. When to Halt a Rollout?

Example **stop/rollback** triggers:

- Publisher returns or NACKs exceed thresholds.
- Consumer V2 parse/validation errors, redeliveries, or DLQs spike abnormally.
- V2 Ready/Unacked climbs steadily while V1 stayed healthy.
- Downstream backends overload, or duplicate side effects bypass idempotency.
- Publisher confirm latency spikes or RabbitMQ raises memory/disk alarms.
- Part of the cluster/consumers lacks permissions for the new topology.

Exact thresholds must match system SLOs; no single number fits every RabbitMQ deployment.

## 22. Lab: Non-Disruptive Binding Migration

Practice on a **local** RabbitMQ broker without production data. Run RabbitMQ with the Management Plugin via Docker/Compose using a user with topology management permissions.

### 22.1. Set Up Initial Topology

- Exchange: `lab.orders.events`, type **topic**, durable.
- Queue: `lab.billing.orders`, durable, non-exclusive, non-auto-delete.
- Old binding: `order.created`.
- Consumer V1 reads the queue with manual ACK or Spring listener ACK based on processing result.
- Publisher emits 5 messages like `{"eventId":"evt-old-N","schemaVersion":1}` with routing key `order.created`.

Verify all 5 messages are processed cleanly and ACKed by the consumer, or remain in Ready/Unacked if you intentionally slow the consumer down.

### 22.2. Expand Bindings and Test the New Message

1. Deploy a consumer handling both schema 1 and schema 2.
2. Add binding `order.v2.created` **without removing `order.created`**.
3. Publish three sample messages via the new key with `schemaVersion=2`.
4. Verify in the Management UI that the queue still has **one** name with **two bindings**.
5. Confirm all test messages reached the queue and were processed cleanly.

### 22.3. Switch Publishers

1. Enable a feature flag/config for a subset of publishers to send the new key.
2. Track `messageId`/`eventId`, publish confirms, returns, and consumer errors.
3. Once all publisher instances are updated, verify no outbox/retry still emits the old key.
4. Wait a long enough window for legacy scheduled jobs; do not trust a single `Ready=0` snapshot.

### 22.4. Controlled Finalization

1. Remove the old binding declaration from **all** Spring/RabbitAdmin instances (if applicable).
2. Remove the old binding `order.created` on the broker via automation/CLI/API or `BindingMigrationTool finalize`.
3. Publish a test message with the new key; verify routing and consumer ACK.
4. Publish the old key with `mandatory=true` in the **lab** to observe it no longer reaches the business queue (unless another binding or alternate exchange exists).
5. Update docs, dashboards, feature flags, and rollback plans.

### 22.5. Extended Lab: Migrating Queues

1. Create `lab.billing.orders.v2` (classic or quorum as appropriate).
2. Start consumer V2, bind the new queue, and run in **shadow mode** first.
3. Keep consumer V1 draining backlog while producers switch gradually.
4. Observe that dual-binding two queues sends the event to **both queues**.
5. Enable V2 side effects only after idempotency is verified or processing fully shifts.
6. Wait until V1 ready/unacked stabilizes at 0, checking retries/outbox.
7. Delete queue V1 only after full reconciliation.

### 22.6. Results Log Sheet

| Timestamp | Old binding? | New binding? | Publish key | Destination queue | Return? | Consumer ACK? |
| --- | :---: | :---: | --- | --- | --- | --- |
| T0 | Yes | No | `order.created` | `lab.billing.orders` | … | … |
| T1 | Yes | Yes | `order.created` | `lab.billing.orders` | … | … |
| T2 | Yes | Yes | `order.v2.created` | `lab.billing.orders` | … | … |
| T3 | No | Yes | `order.v2.created` | `lab.billing.orders` | … | … |
| T4 test old key | No | Yes | `order.created` | None unless other binding exists | … | — |

Fill columns from **real test results**, never pre-filling everything as passing. If errors occur, record exchange, routing key, binding, queue state, and exception.

## 23. Mistakes to Avoid

| Mistake | Impact | Right approach |
| --- | --- | --- |
| Unbind old first, then bind new | Unroutable window | **Bind first, unbind later** |
| Switch publisher before consumer supports new schema | Deserialization errors, requeue/DLQ | **Consumer-first** and test v2 |
| Rename queue and immediately delete old queue | Loses backlog/unacked | **Drain** and reconcile |
| Believe `queueBind` moves old messages to new queue | Backlog stays stuck in V1 | Keep V1 consumer or controlled republish |
| Dual-route two queues without idempotency | Risk of double-charging/double-emailing | Shadow mode/dedup/business key |
| Dual-publish twice to same queue expecting broker dedup | Two separate messages received | Keep event ID, consumer deduplicates |
| Watch only publisher confirm ACK | No idea if consumer processed it | Monitor returns, queues, ACKs |
| Check only `Ready=0` before deletion | Misses Unacked/retry/outbox | Thorough, sustained check |
| Remove Spring `Binding` bean thinking broker unbinds | Old binding remains active | Perform explicit unbind |
| Manually delete binding while old app still declares it | Topology keeps flip-flopping | Sync topology owner/deploy order |
| Declare existing classic queue name as quorum | `PRECONDITION_FAILED` | Create new queue, migrate |
| Forget DLX/retry routing keys | Messages loop to old path or get lost | Migrate retry/DLQ topology too |
| Use `#` "so we never miss bindings" | Overly broad fan-out, higher load | Scope patterns accurately |
| Use routing key for tenant access control | No security isolation | Separate authn/authz/vhost/identity |
| Delete exchange/queue to "clean up" before auditing | Impossible to roll back backlog | Respect retention, backup/replay plan |

## 24. Review Questions and Checklist

### 24.1. Questions

1. Why must `queueBind` happen before `queueUnbind` during a zero-downtime binding change?
2. Do two bindings on **the same queue** matching one publish create two messages? What about two separate queues both matching?
3. Why can switching publishers to a new key before consumers support v2 disrupt the application?
4. When moving from queue V1 to queue V2, do messages already inside V1 move automatically?
5. Why is seeing `messages_ready=0` insufficient before deleting an old queue?
6. During dual-routing, how do you prevent Billing Service from charging twice?
7. Does a publisher confirm ACK prove a message entered the business queue and a consumer ACKed it?
8. Why can a Spring app re-declare an old binding even after an operator deleted it?
9. Can you switch classic to quorum in-place via `queueDeclare` with `x-queue-type=quorum`?
10. When messages retry via DLX with a different key than the initial publish, what destination bindings must you check?
11. If the source exchange has an alternate exchange, how do you know a message actually reached the real business queue?
12. If you must roll back after deleting queue V1, what data and recovery mechanisms are needed?

### 24.2. Pre-Cutover Checklist

- [ ] Documented topology **before** and **after**: exchanges, queues, bindings, types, vhosts, policies.
- [ ] Consumers handle both old/new schemas; idempotency verified.
- [ ] New bindings/queues/exchanges declared and verified active **before** switching producers.
- [ ] Tested publish–route–consume–ACK end-to-end, not just exchange existence.
- [ ] Publishers handle confirms, returns, timeouts, and retries per contract.
- [ ] Deduplication plan ready for dual-route/dual-publish phases.
- [ ] Sufficient disk/RAM/network capacity for both old and new topologies running in parallel.
- [ ] Monitoring Ready/Unacked, DLQ/retry, outbox, and old queue message age.
- [ ] Accounted for `RabbitAdmin`/client automatic topology re-declaration.
- [ ] Feature flags or rollback procedures prepared for publishers and bindings.
- [ ] Old resources removed/deleted only after backlogs and in-flight work are reconciled.
- [ ] Least-privilege permissions, audit trail, and backup/replay plans in place for critical data.
- [ ] Evaluated quorum queue/cluster constraints separately.

## 25. Conclusion

Changing bindings and migrating RabbitMQ topology **is not just editing a routing key string**. It means transitioning a live system with active publishers, queued messages, running consumers, retry/DLQ flows, and operational dependencies.

A reliable process consists of:

1. **Expand:** create new paths while keeping old paths intact.
2. **Migrate:** deploy compatible consumers and cut over publishers in controlled steps.
3. **Drain:** finish remaining backlogs/unacked messages and related retry/outbox paths.
4. **Contract:** remove old bindings, consumers, and queues after verification; always keep a rollback plan ready.

For the **same queue**, `bind-before-unbind` eliminates routing gaps. For **new queues/exchanges**, expect split traffic, potential duplicates, and non-moving backlogs. Publisher confirms, mandatory returns, consumer acknowledgements, idempotency, monitoring, and security/load policies make migrations safe—guarantees no single `queueBind` call can provide on its own.

### Official References

- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges)
- [RabbitMQ — AMQP 0-9-1 Model](https://www.rabbitmq.com/tutorials/amqp-concepts)
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Publishers and Publishing](https://www.rabbitmq.com/docs/publishers)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [Spring AMQP — Broker Configuration](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html)
- [Spring AMQP — RabbitAdmin](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html)
