# Durable, Auto-Delete, and Internal at the Exchange Level in RabbitMQ

## 1. Why Do We Need to Understand These Three Properties?

In the asynchronous messaging model, a **publisher** emits messages to an **exchange**; RabbitMQ uses **bindings** to route messages to queues; a **consumer** receives and processes them from a queue. When declaring an exchange, in addition to its name and type (direct, topic, fanout, headers), an application decides three properties:

- **`durable`:** Does the exchange definition survive a broker restart?
- **`auto-delete`:** Does the broker automatically delete the exchange after no source-side bindings remain?
- **`internal`:** Can clients publish directly to this exchange, or must messages enter it through another exchange?

These three properties are **three independent dimensions**: an exchange can simultaneously have `durable=true` and `autoDelete=true`; an `internal=true` exchange can still have `durable=true`.

This lesson belongs to the **Exchange** chapter of the `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` module. After this lesson, you will be able to:

1. Read the parameters accurately when declaring an exchange with the RabbitMQ Java client or Spring AMQP.
2. Distinguish the durability of **exchanges**, **bindings**, **queues**, and **messages**.
3. Predict accurately when an `auto-delete` exchange disappears.
4. Design a `public exchange → internal exchange → queue` path and handle errors from publishing to the wrong destination.
5. Observe and inspect exchange lifecycles before/after restarts, unbinds, and queue deletions.
6. Connect exchange organization with publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limiting, access permissions, and cluster operations.

> **Protocol scope:** Examples use AMQP 0-9-1, RabbitMQ Java client, and Spring AMQP. Exchange-to-exchange binding is an extension supported by RabbitMQ. Do not apply this declaration model verbatim to AMQP 1.0, MQTT, STOMP, or RabbitMQ Streams.

## 2. What Does an Exchange Do and Where Is Data Stored?

An exchange is a **routing** component, whereas a queue is a component that **holds and distributes messages**. An exchange can forward a publish to zero, one, or many queues depending on the exchange type, routing key, headers, and existing bindings.

```mermaid
flowchart LR
    P["Order Service<br/>Publisher"] -->|"exchange=orders.events<br/>routingKey=orders.created"| E["Exchange<br/>orders.events"]
    E -->|"binding orders.created"| B["billing.orders.q"]
    E -->|"binding orders.created"| A["audit.orders.q"]
    B --> C["Billing Consumer"]
    A --> D["Audit Consumer"]
```

Once a message has been routed into a queue, the exchange **does not retain a separate copy of the message for consumers to re-read**. Therefore:

- `durable=true` on an exchange only concerns preserving the **exchange definition** across restarts; it does not automatically make messages durable.
- A binding is a rule connecting an exchange and a queue or another exchange. Binding durability depends on the durability of both **source and destination**.
- Keeping messages across restarts usually also requires a **durable queue**, **persistent messages**, **publisher confirms**, and appropriate storage configuration.
- `internal=true` only blocks **direct client publishing** to the exchange; it does not turn the exchange into a message store or a standalone security boundary.
- `autoDelete=true` controls the **exchange lifecycle** based on bindings, not on Ready/Unacked message counts.

### Quick Comparison Table

| Property | `true` Means | `false` Means | Not Equivalent To |
| --- | --- | --- | --- |
| `durable` | Exchange is preserved across broker restarts under normal metadata storage operation | Exchange is transient, with no guarantee of surviving restarts | Persistent messages, durable queues, or quorum queues |
| `autoDelete` | Exchange is deleted when the **last binding where it acts as source** is removed, after it has had at least one binding | Not auto-deleted by this condition | Closing connections, zero consumers, empty queues |
| `internal` | Clients cannot `basic.publish` directly to this exchange | Clients can publish directly if authorized | Authentication, ACLs, TLS, or vhost-wide publish restrictions |

All three properties apply **at the exchange level**. Similarly named properties on queues follow different mechanics; you cannot deduce exchange lifecycle by directly applying queue auto-delete rules.

## 3. `durable`: Preserving the Exchange Definition Across Restarts

An exchange declared with `durable=true` is stored by RabbitMQ as **durable topology**, so its definition can be restored after a broker restart. A transient exchange (`durable=false`) carries no such guarantee.

RabbitMQ Java client example:

```java
channel.exchangeDeclare(
    "orders.events",
    BuiltinExchangeType.TOPIC,
    true,  // durable
    false, // autoDelete
    false, // internal
    null   // arguments
);
```

After declaration, the broker knows about exchange `orders.events` in the current vhost, of type `topic`, with the three flags above.

### Separating Four Layers of Durability

| Layer | Example | Responsibility |
| --- | --- | --- |
| Exchange | `orders.events`, `durable=true` | Recovers the routing component definition |
| Binding | `orders.events --orders.created--> billing.orders.q` | Recovers the routing path when source and destination qualify as durable |
| Queue | `billing.orders.q`, `durable=true` | Preserves queue definition; how data is persisted depends on queue type and settings |
| Message | `deliveryMode=2` (persistent) | Requests the broker persist the message per queue storage semantics |

Suppose the exchange is durable, yet the queue is transient and disappears after a restart. The exchange may still exist while **the receiving destination is gone**. Publishers sending to that exchange risk creating **unroutable** messages. Hence configuring durability on an exchange alone is insufficient to conclude the system will not lose messages.

RabbitMQ classifies bindings by the durability of source and destination:

- **Fully durable:** both source exchange and destination are durable entities.
- **Semi-durable:** durable source exchange, transient destination.
- **Fully transient:** both sides are transient.

Bindings involving transient queues can disappear when a node stops. In modern designs, RabbitMQ recommends preferring durable queues and bindings for long-lived business topologies. Also note that in the RabbitMQ 4.x series, support for transient objects continues to narrow as the metadata store evolves; avoid new designs that broadly rely on transient exchanges.

### Does Durable Protect Against Every Failure?

No. If disks fail, metadata is corrupted, or an entire node is unrecoverable, `durable=true` does not replace backups and operational procedures. An exchange is just a routing rule; message data also requires persistence mechanisms, quorum queues/proper replication, and tested backup/restore workflows.

**Example of accurate assessment:**

> "After restart, exchange `orders.events` still exists" verifies **topology** durability.  
> "Message `order-123` is still present and consumers can process it" requires also checking **queues, message persistence, confirms, and acks**.

## 4. `auto-delete`: Deleting the Exchange When No Source Bindings Remain

This is the most frequently misunderstood property.

In RabbitMQ, an `autoDelete=true` exchange is **automatically deleted after its last binding is removed**, provided **it has had at least one binding**. An exchange just declared that **has never been bound** will not automatically vanish merely because it is empty.

A binding can point to:

- **A queue/stream**: `source exchange → destination queue/stream`.
- **Another exchange**: `source exchange → destination exchange` using RabbitMQ exchange-to-exchange bindings.

### 4.1. Lifecycle of an Auto-Delete Exchange

```mermaid
stateDiagram-v2
    [*] --> Created: exchange.declare(autoDelete=true)
    Created --> Bound: create first binding on source side
    Bound --> Bound: at least 1 source binding remains
    Bound --> Deleted: last source binding is removed
    Created --> Created: never had any binding
    Deleted --> [*]
```

**Critical condition:** An `autoDelete=true` exchange **is not auto-deleted just because**:

- No consumers are connected.
- Message counts in queues are 0.
- The publisher closes its channel or connection.
- Applications stop publishing for a period of time.
- The exchange was declared without ever having any binding.

If an exchange has a binding to a **long-lived queue**, the exchange can continue existing even when all publishers and consumers shut down. When the destination queue is deleted, the binding to that queue is removed; if that was the last source binding, the auto-delete exchange will be deleted as well.

### 4.2. Distinguishing Exchange Auto-Delete from Queue Auto-Delete

| Subject | Auto-Delete Condition | Does Not Directly Depend On |
| --- | --- | --- |
| **Exchange** `autoDelete=true` | Last **source** binding is removed, after at least one binding existed | Consumer count, message count |
| **Queue** `autoDelete=true` | Queue once had a consumer and the last consumer cancels/disconnects per queue semantics | Whether the exchange still has publishers |
| **Queue** `exclusive=true` | Queue belongs to the declaring connection; when the owning connection closes/drops, the queue is usually deleted | Exchange's `autoDelete` flag |

Because exclusive/auto-delete queues are typically deleted when a client exits, an auto-delete exchange **bound only** to that queue will also lose its final binding and be deleted. The impression that "the exchange was deleted when the connection closed" in this case is an **indirect consequence via the queue/binding**, not a direct exchange condition.

### 4.3. Source Bindings Differ from Destination Bindings with E2E

Suppose:

```text
X (source)  --binding-->  Y (destination exchange)
Y (source) --binding-->  queue Z
```

For exchange **Y**:

- Binding `X → Y` treats Y as the **destination**.
- Binding `Y → Z` treats Y as the **source**.

RabbitMQ evaluates auto-delete based on **bindings where Y is the source**. Simply removing binding `X → Y` **does not trigger auto-deletion of Y**, even though Y no longer receives messages from X. However, if `Y → Z` is the last source binding and is removed, an auto-delete Y will be deleted.

This rule is especially important when reconfiguring systems using internal exchanges or multi-layer routing.

### 4.4. Do `durable=true` and `autoDelete=true` Conflict?

**No.** The two properties answer two different questions:

- `durable=true`: Can the exchange be recovered on broker restart and does the topology persist under durability rules?
- `autoDelete=true`: If the last source binding is removed, should the broker delete the exchange during its operational lifecycle?

A durable exchange can still be auto-deleted when its source bindings run out. The durable flag does not protect an exchange from valid deletion (automatic or administrative).

### 4.5. When to Use and When to Avoid

**Suitable for:** temporary topologies for a test run/batch/tenant with a managed lifecycle, where bindings are deliberately removed upon completion.

**Avoid for shared business exchanges:** `orders.events` serves many applications and is expected to remain long-lived. Removing a binding during a deployment or queue swap could make the exchange disappear mid-traffic while publishers are still running, causing publish errors or missing routes.

For core business exchanges, the practical default is usually **`durable=true`, `autoDelete=false`**.

## 5. `internal`: Internal Routing Only, Disallowing Direct Client Publishes

An `internal=true` exchange is used **inside a topology**: clients are not allowed to execute `basic.publish` directly to that exchange. Messages can still reach it via another exchange, such as through an **exchange-to-exchange binding** supported by RabbitMQ.

Diagram:

```mermaid
flowchart LR
    P["Java Publisher<br/>basic.publish"] -->|"orders.created"| EXT["lab.ingress<br/>topic, internal=false"]
    EXT -->|"E2E binding: orders.#"| INT["lab.internal<br/>direct, internal=true"]
    INT -->|"binding key: orders.created"| Q["lab.billing.q"]
    Q --> C["Billing consumer"]
    P -. "direct basic.publish: rejected" .-> INT
```

Here:

1. The publisher sends to **`lab.ingress`** normally.
2. The broker applies the binding from `lab.ingress` to `lab.internal`.
3. `lab.internal` applies its binding to route onward to queue `lab.billing.q`.
4. The consumer reads from the queue normally.

The `internal=true` property **does not prevent the broker from routing messages through this exchange**. It only rejects attempts by clients to publish directly to the internal exchange.

### 5.1. What Needs Does an Internal Exchange Solve?

A large system may use internal exchanges to:

- Split topology into multiple layers: public entry points and internal routing branches.
- Prevent external clients from publishing directly to intermediate paths managed by other components.
- Consolidate secondary routing rules into a dedicated exchange.
- Serve as the target of exchange-to-exchange bindings in systems requiring composition.

**Do not mistake `internal` for complete security.** The broker still needs user authentication, per-vhost/exchange/queue authorization, TLS, secrets management, and operational policies. The internal flag is a protocol-level publish restriction; it does not authenticate message contents or stop users with configure rights from editing topology.

### 5.2. What Happens If a Client Publishes Directly to an Internal Exchange?

Incorrect example:

```java
// lab.internal was declared with internal=true.
channel.basicPublish(
        "lab.internal", "orders.created", null, body);
```

The broker rejects the direct publish with a **channel-level protocol exception** (typically `ACCESS_REFUSED`), causing that channel to close. Do not reuse the closed channel; open a new channel after correcting the target exchange name to a valid ingress exchange.

**Note on asynchronous errors:** `basicPublish` is not guaranteed to throw immediately within the same call; the error may surface in a shutdown listener, while waiting for confirms, or on the next operation. Therefore monitor channel shutdowns and broker logs.

### 5.3. Internal Exchanges and Dead-Letter / Alternate Exchanges

RabbitMQ has broker-driven rerouting mechanisms such as **alternate exchanges** (when no receiving route is found) and **dead-letter exchanges** (when messages leave a queue under dead-letter conditions). Do not assume every broker-used route requires clients to have direct publish permission. Check the specific configuration and ensure destinations exist, bindings match, permissions hold, and message paths are observable.

For a business flow, it is usually easier to operate with an explicit ingress exchange for publishers, dedicated error exchanges/queues, callbacks detecting unroutable publishes, and bounded retry/DLQ handling.

## 6. How Do the Three Properties Combine?

| Exchange Configuration | What Happens? | Application Example |
| --- | --- | --- |
| `durable=true, autoDelete=false, internal=false` | Long-lived exchange; authorized clients can publish directly | Business ingress exchange |
| `durable=true, autoDelete=false, internal=true` | Long-lived internal route; does not accept direct client publishes | Intermediate routing layer |
| `durable=false, autoDelete=true, internal=false` | Transient exchange; auto-deletes after having bindings and losing the last source binding | Demo or temporary topology |
| `durable=true, autoDelete=true, internal=false` | Survives restart when conditions hold, yet can be deleted when source bindings run out | Binding-bound lifecycle topology |
| `durable=true, autoDelete=true, internal=true` | Internal route with durable metadata that self-removes when source bindings are gone | Temporary internal topology with clear constraints |

There is no rule like "durable cannot be auto-delete" or "internal must always be durable." The fields are declared separately; choose the combination matching your intended lifecycle and publish access.

### Distinguishing Exchange Flags from Other Mechanisms

- `alternate-exchange`: fallback routing argument/policy when a publish has no matching queue, **not** the `autoDelete` flag.
- `mandatory=true`: requests returning unroutable messages, **not** the `internal` flag.
- `message persistence` and `publisher confirm`: reduce risk of message loss, **not** the exchange `durable` flag.
- `consumer acknowledgement`: decided by consumers after handling deliveries, **does not directly affect** exchange auto-deletion.
- `queue TTL/max-length/quorum queue`: control lifecycle, load, and reliability of **queues/messages**, not exchange auto-deletion directly.

## 7. Java Example: Declaring an Exchange with All Three Flags

The RabbitMQ Java client provides this declaration overload:

```java
channel.exchangeDeclare(
        String exchange,
        BuiltinExchangeType type,
        boolean durable,
        boolean autoDelete,
        boolean internal,
        Map<String, Object> arguments);
```

This is a signature explaining parameters, not a standalone runnable Java statement. Applications must import `com.rabbitmq.client.BuiltinExchangeType`, `Channel`, and hold an open connection.

### 7.1. Basic Production Path: Durable, Non-Auto-Delete Exchange

```java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.MessageProperties;

import java.nio.charset.StandardCharsets;

public class DurableExchangeDemo {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        try (Connection conn = factory.newConnection();
             Channel channel = conn.createChannel()) {

            channel.exchangeDeclare(
                    "lab.orders.events",
                    BuiltinExchangeType.DIRECT,
                    true,  // durable
                    false, // autoDelete
                    false, // internal
                    null
            );

            channel.queueDeclare(
                    "lab.orders.billing.q",
                    true,  // durable queue
                    false, false, null
            );

            channel.queueBind(
                    "lab.orders.billing.q",
                    "lab.orders.events",
                    "orders.created"
            );

            // Publisher confirm is independent of durable exchange.
            channel.confirmSelect();

            channel.basicPublish(
                    "lab.orders.events",
                    "orders.created",
                    true, // mandatory: request return if no route
                    MessageProperties.PERSISTENT_TEXT_PLAIN,
                    "order-1001".getBytes(StandardCharsets.UTF_8)
            );

            channel.waitForConfirmsOrDie(5_000);
            System.out.println("Published and confirmed");
        }
    }
}
```

Goal: preserve exchange, queue, binding, and persistent message across normal restarts under appropriate storage configuration. **Do not conclude the consumer processed the message** merely because publisher confirm succeeded.

> To fully handle unroutable situations when using `mandatory=true`, production applications must register a return listener and coordinate `basic.return` outcomes with publisher confirms. This snippet emphasizes exchange declaration.

### 7.2. Auto-Delete: Experimenting with Removing the Last Binding

Create a temporary exchange, temporary queue, and one binding:

```java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

public class AutoDeleteExchangeDemo {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        try (Connection conn = factory.newConnection();
             Channel channel = conn.createChannel()) {

            channel.exchangeDeclare(
                    "lab.temp.notifications",
                    BuiltinExchangeType.FANOUT,
                    false, // transient: suited for demos, not recommended for business flows
                    true,  // autoDelete
                    false, // clients can publish directly
                    null
            );

            channel.queueDeclare(
                    "lab.temp.notifications.q",
                    false, false, false, null
            );
            channel.queueBind(
                    "lab.temp.notifications.q",
                    "lab.temp.notifications",
                    ""
            );

            System.out.println("Exchange and binding exist");

            // Remove the last binding: the auto-delete exchange will be deleted.
            channel.queueUnbind(
                    "lab.temp.notifications.q",
                    "lab.temp.notifications",
                    ""
            );

            System.out.println("Last binding removed");
        }
    }
}
```

Before `queueUnbind`, the exchange exists and has one binding as source. After removing that binding, the auto-delete exchange is deleted by RabbitMQ. The separate queue `lab.temp.notifications.q` can still exist because **removing a binding does not automatically delete the queue**.

When running the lab multiple times, keep in mind a fixed-name temporary queue may still linger. If a learner wants to remove a demo queue, use admin tools after confirming the exact name, vhost, and that no needed data remains.

**Control experiment:** Declare another new exchange with `autoDelete=true` without **creating any binding**. That exchange can remain present: auto-delete does not fire for an exchange that has never been bound. This is expected RabbitMQ behavior, not a cleanup bug.

### 7.3. Internal: Exchange-to-Exchange Binding

This example includes a public ingress exchange and an internal intermediate exchange. The publisher only sends to the ingress exchange; RabbitMQ routes onward to the internal exchange via an E2E binding.

```java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.MessageProperties;

import java.nio.charset.StandardCharsets;

public class InternalExchangeDemo {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        try (Connection conn = factory.newConnection();
             Channel ch = conn.createChannel()) {

            ch.exchangeDeclare(
                    "lab.public.topic",
                    BuiltinExchangeType.TOPIC,
                    true, false, false, null
            );
            ch.exchangeDeclare(
                    "lab.internal.direct",
                    BuiltinExchangeType.DIRECT,
                    true, false, true, null // internal=true
            );
            ch.queueDeclare(
                    "lab.billing.internal.q",
                    true, false, false, null
            );

            // RabbitMQ E2E extension:
            // exchangeBind(destination, source, routingKey)
            ch.exchangeBind(
                    "lab.internal.direct",
                    "lab.public.topic",
                    "orders.#"
            );

            // From internal direct exchange to queue by exact key.
            ch.queueBind(
                    "lab.billing.internal.q",
                    "lab.internal.direct",
                    "orders.created"
            );

            ch.confirmSelect();
            ch.basicPublish(
                    "lab.public.topic", // Do not publish to internal exchange
                    "orders.created",
                    true,
                    MessageProperties.PERSISTENT_TEXT_PLAIN,
                    "order-1002".getBytes(StandardCharsets.UTF_8)
            );
            ch.waitForConfirmsOrDie(5_000);

            System.out.println("Published via ingress; routed by internal");
        }
    }
}
```

Points to observe:

1. `lab.public.topic` uses topic binding `orders.#` to select the intermediate exchange.
2. `lab.internal.direct` is the **destination** of the E2E binding, yet the **source** of the binding to `lab.billing.internal.q`.
3. `internal=true` does not forbid the intermediate exchange from receiving messages via E2E.
4. Java API `exchangeBind(destination, source, key)` places **destination before source**; swapping those two parameters creates a different route or error.
5. If a publisher attempts to publish directly to `lab.internal.direct`, the broker rejects it and the channel may close.
6. Bindings and queues should have appropriate durability if topology must be restored after restarts.

## 8. Spring AMQP: Declaring Flags and Bindings with Beans

With `spring-boot-starter-amqp`, you can use `ExchangeBuilder`. The example below creates the same topology as Section 7.3:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.ExchangeBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ExchangeTopology {

    @Bean
    TopicExchange publicIngress() {
        return ExchangeBuilder.topicExchange("lab.public.topic")
                .durable(true)
                .build();
    }

    @Bean
    DirectExchange internalRouter() {
        return ExchangeBuilder.directExchange("lab.internal.direct")
                .durable(true)
                .internal()
                .build();
    }

    @Bean
    Queue billingQueue() {
        return new Queue("lab.billing.internal.q", true);
    }

    @Bean
    Binding ingressToInternal() {
        // Binding destination is an exchange, source is lab.public.topic.
        return new Binding(
                "lab.internal.direct",
                Binding.DestinationType.EXCHANGE,
                "lab.public.topic",
                "orders.#",
                null
        );
    }

    @Bean
    Binding internalToQueue(Queue billingQueue,
                            DirectExchange internalRouter) {
        return BindingBuilder.bind(billingQueue)
                .to(internalRouter)
                .with("orders.created");
    }
}
```

With appropriate `RabbitAdmin`/auto-declaration configuration, Spring declares exchanges, queues, and bindings when a connection is established. The prerequisite is that the user has configure permissions on the vhost.

To declare a temporary exchange:

```java
@Bean
org.springframework.amqp.core.FanoutExchange temporaryExchange() {
    return ExchangeBuilder.fanoutExchange("lab.temp.notifications")
            .durable(false)
            .autoDelete()
            .build();
}
```

**Spring AMQP version note:** `ExchangeBuilder` defaults to creating **durable** exchanges in modern versions. When you want a transient exchange, explicitly write `.durable(false)`; do not assume `autoDelete()` automatically makes an exchange transient.

With `RabbitTemplate`, always publish to the ingress exchange:

```java
rabbitTemplate.convertAndSend(
        "lab.public.topic",
        "orders.created",
        "order-1002"
);
```

Do not publish directly to `lab.internal.direct`; Spring cannot "bypass" RabbitMQ's `internal` rule.

### Auto-Declaration Can Mask That an Exchange Was Deleted

Upon reconnecting, Spring `RabbitAdmin` can **redeclare** bean exchanges/queues/bindings per configuration. So if you observe an exchange auto-deleting and then reappearing, distinguish **RabbitMQ auto-deleting it** from **the framework actively redeclaring it**.

When measuring exact lifecycle in a lab, use a simple Java client, stop any applications that auto-declare topology, and inspect logs/Management UI to see when the exchange exists.

## 9. Verifying Exchanges on the Broker

With RabbitMQ admin tools (local, in a container, or on a node), you can inspect the declared flags:

```bash
# List exchanges in vhost "/" and lifecycle properties.
rabbitmqctl list_exchanges -p / name type durable auto_delete internal

# View bindings by source and destination.
rabbitmqctl list_bindings -p / source_name destination_name destination_kind routing_key

# View queues to see whether unbinding deletes a queue.
rabbitmqctl list_queues -p / name durable messages_ready messages_unacknowledged
```

If RabbitMQ runs in Docker Compose with service `rabbitmq`:

```bash
docker compose exec rabbitmq rabbitmqctl list_exchanges -p / name type durable auto_delete internal
```

In the Management UI, open **Exchanges** to view type, durable, auto-delete, internal, and bindings. Exact labels depend on the UI version. When using the RabbitMQ Management HTTP API, exchange declaration data also exposes the three flags `durable`, `auto_delete`, and `internal`.

### Experiment A: Durable Exchange Across Restart

1. Declare `lab.orders.events` `durable=true`, `autoDelete=false`, a durable queue, and a binding.
2. Run `rabbitmqctl list_exchanges` and record the exchange and flags.
3. Perform a **controlled broker restart**, without wiping node/volume data.
4. Once the broker is ready, re-run the inspection command.
5. **PASS** if the durable exchange, binding, and queue are restored accurately.

Never run this experiment on a user-facing environment without an approved maintenance window. Verifying message persistence is a separate test requiring persistent messages and publisher confirms.

### Experiment B: Auto-Delete After Unbind

1. Declare `lab.temp.notifications` `autoDelete=true`.
2. Bind a queue to the exchange and verify the binding exists.
3. Unbind the queue and verify the exchange disappeared.
4. Verify the queue can still exist.
5. Declare a **new auto-delete exchange without binding**, and verify it does not disappear automatically.

**PASS** if the exchange whose last binding was removed auto-deletes, while the never-bound exchange is not deleted by that condition.

### Experiment C: Internal and E2E

1. Declare normal `lab.public.topic` and `lab.internal.direct` with `internal=true`.
2. Create an E2E binding and a binding from the internal exchange to a queue.
3. Publish to `lab.public.topic` with routing key `orders.created`.
4. Confirm the destination queue holds the message and a consumer can read it normally.
5. Only in an isolated lab, try publishing directly to the internal exchange on a **separate channel** and observe the channel error; never run this on a publisher handling critical messages.

**PASS** when the ingress route works and the broker blocks direct client publishes to the internal exchange.

## 10. Common Errors and Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `PRECONDITION_FAILED` on re-running `exchangeDeclare` | Exchange already exists with different type/durable/autoDelete/internal or arguments | Compare both configurations; do not try to overwrite attributes by redeclaring |
| Publishing to temporary exchange suddenly fails | `autoDelete` exchange lost its last binding and was deleted | Check binding lifecycle; stop using auto-delete for long-lived entry points |
| Auto-delete exchange "won't auto-delete" | Exchange never had a binding, or still has bindings where it is source | Check `list_bindings`; remove only lab-owned bindings |
| Removing inbound binding to internal exchange leaves internal intact | Auto-delete checks **outbound/source** bindings of internal | Check source/destination direction of E2E |
| Direct publish to internal exchange fails with `ACCESS_REFUSED` | `internal=true` blocks direct client publishes | Publish to the proper ingress exchange; open a new channel after error |
| Durable exchange exists yet consumer gets no messages | Missing queue/binding, wrong routing key, already acked, or queue error | Check topology, bindings, and queues; track mandatory returns/confirms |
| Exchange vanishes then "reappears" after reconnect | Spring `RabbitAdmin` auto-redeclared the bean | Check which application is declaring topology |
| Flipping `durable` by redeclaring throws error | Declared exchange flags cannot be changed arbitrarily via incompatible declare | Plan a new exchange, migrate bindings/publishers, then clean up |
| Queue still holds messages after exchange was deleted | Messages were already routed into the queue; exchange is not message storage | Do not infer queue loss from exchange deletion; check messages, acks, and queue state |
| Broker stop/restart makes transient exchange vanish | `durable=false` | Use durable exchanges for long-lived topologies |
| Some queues fail retries or DLQ | DLX/alternate exchange deleted, wrong routing/binding, or missing target queue | Keep error-handling topology durable; check monitoring and policies |

### Cannot Arbitrarily Change Flags by Redeclaring

In AMQP 0-9-1, calling `exchangeDeclare` with the same name and **compatible** properties is normally a safe idempotent operation. However, declaring the same name while changing `durable`, `autoDelete`, `internal`, or type can cause `PRECONDITION_FAILED` and make the broker close the channel. Create a new topology, migrate publishers/bindings according to plan, and remove the old topology only once safe.

Example migration strategy:

1. Declare `orders.events.v2` with the desired flags.
2. Bind target queues with explicit routing keys.
3. Verify paths, publisher returns/confirms, and queue counts.
4. Cut publishers over to the new exchange and monitor.
5. Only after no dependencies remain, delete the old exchange/bindings per ownership and ops procedures.

## 11. Design Rules for Asynchronous Messaging Systems

For an **ingress exchange** serving business events like `order.created`, a sensible starting point is usually:

```text
durable    = true
autoDelete = false
internal   = false
```

For an **intermediate exchange** receiving routes only from ingress via the broker:

```text
durable    = true
autoDelete = false
internal   = true
```

For a **temporary exchange** with an explicitly bounded lifecycle:

```text
durable    = false   (only when losing the exchange on restart is acceptable)
autoDelete = true
internal   = false or true depending on topology goal
```

These configurations are starting suggestions, not rigid rules. Decide based on how topology is managed, subscriber count, recovery needs, deployment schedules, and storage types.

Also check:

- **Publisher confirms and mandatory returns:** to detect publish outcomes and unroutable messages when exchanges/bindings/queues change.
- **Consumer acknowledgements:** ack after business logic completes safely; handle redeliveries when the broker redelivers.
- **Retries and dead-lettering:** avoid accidentally deleting a DLX exchange referenced by queues; monitor unrouted messages.
- **Quorum queues, backups, and clustering:** protect data and recovery rather than relying on exchange `durable` as the sole guarantee.
- **Load limiting:** prefetch, concurrency, backlogs, memory/disk resources; exchange flags do not make consumers faster.
- **Security:** vhosts, configure/write/read permissions, TLS, and secrets; `internal` does not replace authorization.
- **Monitoring:** exchange/binding counts, channel errors, unroutable drops/returns, publisher confirm latency, and queue metrics.

## 12. Knowledge Check Exercises

**Question 1.** An exchange has `durable=true, autoDelete=true` and still has one binding to a durable queue. Does restarting the broker necessarily delete the exchange just because `autoDelete=true`?

**Answer:** No. Auto-delete is based on the **last binding being removed**, not automatic deletion right on restart. When definitions/bindings qualify for recovery, the exchange can remain.

**Question 2.** An exchange was just declared with `autoDelete=true` and has never had any binding, publisher, or consumer. Is it deleted immediately?

**Answer:** No, because the auto-delete condition has not been triggered. RabbitMQ requires the exchange to have had at least one binding.

**Question 3.** Internal exchange Y has an inbound binding `X → Y` and an outbound binding `Y → Q`, where `autoDelete(Y)=true`. If `X → Y` is removed, is Y auto-deleted?

**Answer:** No, because Y still has source binding `Y → Q`. If `Y → Q` is the last source binding and gets removed, Y will auto-delete.

**Question 4.** A publisher calls `basicPublish("lab.internal.direct", "orders.created", ...)` even though that exchange has `internal=true`. Does the broker automatically rewrite the exchange name to ingress?

**Answer:** No. The broker rejects direct publishes, typically closing the channel with an access error; the publisher must target a valid ingress exchange.

**Question 5.** Exchange `orders.events` is durable, while the destination queue was transient and vanished after restart. Can we claim a publisher confirm ACK guarantees the consumer received the event?

**Answer:** No. Publisher confirms and unroutable conditions are two separate issues. Inspect actual bindings/queues, mandatory returns, and consumer acknowledgements.

**Question 6.** You change `autoDelete=false` to `true` in code and redeclare the same exchange name. Why does `PRECONDITION_FAILED` occur?

**Answer:** Because the existing exchange's declaration metadata is incompatible; RabbitMQ does not treat redeclare as a valid flag-editing operation. A topology migration plan is required.

**Question 7.** Spring AMQP redeclares an exchange automatically after reconnecting. Does that prove RabbitMQ never auto-deleted the exchange earlier?

**Answer:** No. The framework might have recreated the exchange; separate broker deletion events from application redeclaration.

## 13. Summary

**`durable` determines whether the exchange definition survives restarts; `auto-delete` determines when RabbitMQ deletes the exchange after its last source binding is removed; `internal` determines whether clients can publish directly to that exchange.** They can be combined independently and do not replace queue properties, message persistence, or access permissions.

In practice, a business exchange should usually be **durable, non-auto-delete, and open to authorized publishers**; intermediate routing layers can be marked internal to preserve publish boundaries. Whenever changing configurations, verify the message path from **publisher → exchange → binding → queue → consumer** and clearly distinguish publisher confirms, consumer acks, and durable queue storage.

### References

- [RabbitMQ — Exchanges: Exchange Properties, Durability, Auto-Deletion](https://www.rabbitmq.com/docs/exchanges)
- [RabbitMQ — Exchange-to-Exchange Bindings](https://www.rabbitmq.com/docs/e2e)
- [RabbitMQ — AMQP 0-9-1 Model Explained](https://www.rabbitmq.com/tutorials/amqp-concepts)
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Java Client Channel API](https://rabbitmq.github.io/rabbitmq-java-client/api/current/com/rabbitmq/client/Channel.html)
- [Spring AMQP — Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html)
- [RabbitMQ — HTTP API Reference](https://www.rabbitmq.com/docs/http-api-reference)