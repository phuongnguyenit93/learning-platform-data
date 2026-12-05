# Durable, Exclusive, and Auto-Delete: Three Different Properties

## 1. The Problem: How Long Does a Queue Live?

When integrating **RabbitMQ with Spring AMQP**, an application typically declares exchanges, queues, and bindings as Spring beans; it then sends messages via `RabbitTemplate` and processes them with `@RabbitListener`. A critical decision at **resource declaration** time is: should that resource survive a broker restart, belong strictly to a single connection, or disappear automatically when no longer in use?

RabbitMQ has three properties that frequently appear together:

- **`durable`**: is the resource persisted to survive a **RabbitMQ restart**?
- **`exclusive`**: is the queue restricted to **the connection that declared it**, and deleted when that connection closes?
- **`auto-delete`**: does the resource delete itself when the corresponding **no longer in use** condition occurs?

These three properties answer **three different questions**. They do not substitute for one another: a queue can have `durable=true` and still be deleted because `autoDelete=true`; a queue with `exclusive=true` can be deleted immediately after the connection closes, even if `autoDelete` is disabled.

Practical examples:

| Need | Suitable Configuration | Reason |
| --- | --- | --- |
| Order-processing queue that must persist after the consumer app restarts | `durable=true, exclusive=false, autoDelete=false` | The queue is independent of consumer lifecycle and does not self-delete when consumers stop. |
| Temporary queue to receive replies for a single connected application | `durable=false, exclusive=true, autoDelete=true` | The queue is tied to the connection and cleaned up when the connection ends; each instance needs its own name. |
| Short-lived shared queue, only needed while consumers are present | `durable=false, exclusive=false, autoDelete=true` | Once it has had a consumer, the queue deletes itself when the last consumer leaves. |

**Principle:** configure a queue's lifecycle based on business requirements, not on the assumption that a queue "storing messages" should automatically have all three flags.

## 2. Quick Overview on RabbitMQ and Spring AMQP

### 2.1. On queues

| Property | Applies To | Event to Consider | Direct Consequence |
| --- | --- | --- | --- |
| `durable` | Queue | Broker restart | A durable queue has its definition persisted by the broker and can be recovered; a non-durable queue typically disappears. |
| `exclusive` | **Queue** | The connection that **declared** the queue closes or is detected by the broker as lost | RabbitMQ deletes the queue; other connections cannot use that queue as a shared queue. |
| `autoDelete` | Queue | The **last consumer** cancels/disconnects **after the queue has had at least one consumer** | RabbitMQ deletes the queue even if the declaring connection is still alive. |

### 2.2. On exchanges

An exchange has `durable` and `autoDelete`, but **does not have an `exclusive` property like a queue**:

| Property | Meaning for Exchanges |
| --- | --- |
| `durable=true` | The exchange definition survives broker restarts unless deleted by another action/policy. |
| `autoDelete=true` | The exchange can delete itself when no bindings use it anymore; typically when the **last binding is removed**. |
| `exclusive` | **Does not apply** as an exchange declaration flag. |

For a **queue**, auto-delete depends on **consumers**; for an **exchange**, auto-delete depends on **bindings**. Do not use a single vague description like "deleted when nobody uses it" while ignoring these two distinct conditions.

~~~mermaid
flowchart TD
    Q["Queue is declared"]
    D{"Broker restart?"}
    E{"durable = true?"}
    X{"exclusive = true and declaring connection lost?"}
    A{"autoDelete = true and last consumer leaves after having had a consumer?"}
    KEEP["Queue remains"]
    DROP["Queue is deleted"]
    Q --> X
    X -- Yes --> DROP
    X -- No --> A
    A -- Yes --> DROP
    A -- No --> D
    D -- No --> KEEP
    D -- Yes --> E
    E -- Yes --> KEEP
    E -- No --> DROP
~~~

This simplified diagram of the three flags shows where deletion **can happen**. Ensuring message processing across failures also requires accounting for message persistence, queue type, publish confirmation mechanisms, replication, and broker policies.

## 3. Durable: Surviving Broker Restarts

### 3.1. What does `durable=true` actually protect?

A durable queue has its definition stored by RabbitMQ to be restored after a broker restart. Example:

~~~java
import org.springframework.amqp.core.Queue;
import org.springframework.context.annotation.Bean;

@Bean
Queue orderQueue() {
    return new Queue("orders.created.q", true);
}
~~~

The two-argument constructor sets the queue name and `durable=true`. With Spring AMQP's `Queue`, the remaining properties default to **`exclusive=false`** and **`autoDelete=false`** in this declaration form.

A durable queue **does not disappear** merely because consumers pause temporarily. This fits asynchronous processing: the receiving application can redeploy while the queue remains intact waiting for consumers.

However, **a durable queue is different from a durable message**. You must distinguish:

1. **Durability of the queue definition:** `durable=true`.
2. **Durability of the message:** messages are published with an appropriate delivery mode, such as `PERSISTENT` for classic queues, and the broker has recorded them according to the queue type's mechanism.
3. **Reliability when publishing:** publisher confirms let the producer know whether the broker has confirmed the publish.
4. **Reliability when consuming:** consumer ack is sent only after completing necessary business steps; handle duplicates with idempotency.

If a queue is durable while producers send transient messages, you cannot conclude those messages are guaranteed to survive a broker restart. Conversely, messages carrying persistent delivery mode **cannot save** a non-durable queue when the queue itself disappears.

### 3.2. Durable is not immune to every kind of deletion

`durable=true` **does not prevent** a queue from being deleted by:

- A queue deletion command from the API/UI or an operator.
- A queue expiration policy like `x-expires` when the queue meets the "unused" condition.
- `autoDelete=true` when the last consumer leaves.
- `exclusive=true` when the owning connection is lost.
- Data corruption or infrastructure loss beyond the broker configuration's guarantees.

For critical systems, choose the corresponding queue type and deployment model. For example, a **quorum queue** provides appropriate replication and confirmation mechanisms, though it has specific limitations: do not use the exclusive/auto-delete pattern to create temporary quorum queues. Do not equate `durable=true` with "already replicated".

## 4. Exclusive: Usage Rights and Connection-Scoped Lifecycle

### 4.1. An exclusive queue belongs to the declaring connection

When a connection declares a queue with `exclusive=true`, RabbitMQ binds that queue to that specific **connection**. Other connections cannot use the queue as a shared queue; attempting to access or redeclare it in violation of exclusivity may result in `RESOURCE_LOCKED`.

The crucial point is **connection, not consumer**:

- One connection can have multiple channels and multiple consumers; the queue still belongs to the same declaring connection.
- If a listener is cancelled while the declaring connection stays alive, the `exclusive` flag **by itself does not trigger deletion**.
- When the declaring connection is closed, loses network connectivity and is detected dead by the broker, or a broker restart drops the connection, **the exclusive queue is deleted**.

Example of a queue scoped to one connection:

~~~java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;

@Bean
Queue connectionScopedQueue() {
    return QueueBuilder.nonDurable("reply.instance.a.q")
            .exclusive()
            .autoDelete()
            .build();
}
~~~

The name `reply.instance.a.q` is purely illustrative. In a multi-instance deployment, **do not use the same static name** for exclusive queues across different connections: the second instance may collide with the first instance's resource.

To create a dedicated queue per instance, Spring AMQP provides `AnonymousQueue` with a generated name and temporary configuration:

~~~java
import org.springframework.amqp.core.AnonymousQueue;
import org.springframework.amqp.core.Queue;
import org.springframework.context.annotation.Bean;

@Bean
Queue temporaryReplyQueue() {
    return new AnonymousQueue();
}
~~~

Spring AMQP's `AnonymousQueue` is typically **non-durable, exclusive, and auto-delete**, generating a **unique name on the Spring side**, convenient for reply queues or per-instance event queues. This name does not mean the queue is completely nameless on the broker; it has a concrete name and is declared through Spring AMQP's mechanism.

### 4.2. An exclusive queue is not an exclusive consumer

RabbitMQ also has the concept of an **exclusive consumer**: a single consumer granted exclusive consumption rights on a given queue. This is a different mechanism:

| Concept | Exclusivity Scope | When Connection Is Lost |
| --- | --- | --- |
| **Exclusive queue** | Queue restricted to the declaring connection | The queue is deleted. |
| **Exclusive consumer** | Restricts consumers on a queue | The consumer is lost; the queue can remain if its declaration does not tie it to the connection. |
| **Single active consumer** | Broker allows only one consumer active at a time and can switch active consumer on failover | The queue generally remains, and another consumer can be activated per policy. |

Do not choose an exclusive queue merely because you want **one consumer processing at a time**. If you want to share a durable queue across multiple application instances while keeping only one active consumer, evaluate **single active consumer** or an appropriate consumer count configuration.

Exclusive does not replace **user permissions, virtual hosts, and TLS**. It is a connection-level queue ownership rule.

## 5. Auto-Delete: Deleting When Usage Conditions End

### 5.1. Auto-delete on queues

For a queue with `autoDelete=true`, RabbitMQ automatically deletes the queue **when the last consumer leaves**, provided the queue **has previously had at least one consumer**. This detail is especially important:

~~~text
Create an auto-delete queue, no consumers yet
    -> queue is not deleted just because it currently has 0 consumers.

Consumer A starts receiving
    -> queue has 1 consumer.

Consumer B also starts receiving
    -> queue has 2 consumers.

Consumer A leaves
    -> queue still exists because B remains.

Consumer B leaves
    -> queue is auto-deleted.
~~~

Registering a consumer and later stopping the listener container can trigger auto-delete even while **the publisher is active** and the queue **still holds ready messages**. Therefore, do not use auto-delete for critical work queues simply because the application can redeclare them on startup.

If a queue has never had a consumer, the auto-delete flag alone is not enough to delete it; if you want a queue to expire automatically when unused, look into **`x-expires`** (queue TTL) as a separate policy.

### 5.2. Auto-delete on exchanges

An `autoDelete=true` exchange is cleaned up by the broker when **the last binding is removed** after the exchange has been used. It does not care whether queues still have consumers. For example:

~~~text
Exchange E (auto-delete=true)
       |
       +-- binding --> Queue Q1
       |
       +-- binding --> Queue Q2

Remove binding Q1: E still has binding Q2 -> E remains.
Remove binding Q2: E has no bindings left -> E may be auto-deleted.
~~~

Hence, you can create a durable yet auto-delete exchange; the two flags are not syntactically contradictory, though this is usually **unsuitable** if the exchange is long-lived infrastructure for multiple applications.

### 5.3. Auto-delete vs. queue TTL and message TTL

| Mechanism | Condition | Affected Target |
| --- | --- | --- |
| Queue `autoDelete=true` | Last consumer leaves after having had a consumer | **Entire queue**, along with unprocessed messages inside it. |
| Exchange `autoDelete=true` | Last binding is gone | **Exchange**, does not imply deleting previously bound queues. |
| Queue `x-expires` | Queue reaches **unused** duration per broker rules | **Entire queue**. |
| Message `x-message-ttl` or per-message TTL | Message lifetime expires | **Message**, does not inherently delete the queue. |
| `x-max-length` / length limit | Queue exceeds configured limit | Messages may be dropped or publishes rejected per policy. |

When combined with a dead-letter exchange (DLX), messages that are rejected, expire due to TTL, or are dropped under supported conditions can be dead-lettered per configuration. **Deleting an entire queue** via auto-delete does not mean each message in the queue will automatically move to a DLQ.

## 6. Choosing Flag Combinations by Purpose

Conceptually the flags are independent, but not every combination makes operational sense or is supported by every queue type.

| Durable | Exclusive | Auto-delete | Interpretation and Scenario |
| :---: | :---: | :---: | --- |
| `true` | `false` | `false` | **Stable business queue**, independent of connection/consumer lifecycle. |
| `false` | `true` | `true` | **Temporary per-instance queue**; deleted when connection drops or last consumer leaves. |
| `false` | `false` | `true` | **Shared but short-lived queue**; deleted when consumers are gone. |
| `false` | `false` | `false` | Queue does not self-delete when consumers stop, but **does not survive a broker restart**. |
| `true` | `false` | `true` | Queue has a durable definition but **will be auto-deleted after the consumer lifecycle**; surprising if `durable` is mistaken as keeping the queue forever. |
| `false` | `true` | `false` | An exclusive queue is still **deleted when the connection drops**, even with auto-delete disabled. |
| `true` | `true` | `false/true` | Unsuitable for long-lived durable queues; an exclusive queue remains tied to the connection and is deleted when the connection drops. Avoid this design. |

### Three questions before declaring

1. **If RabbitMQ restarts, do I need this queue to still exist?** If yes, consider a durable queue and matching storage/replication policies.
2. **If the application that declared the queue loses its connection, do other applications need to keep using the queue?** If yes, do not use exclusive.
3. **If all consumers pause for a few minutes during a redeployment, must messages be retained while waiting?** If yes, **do not use auto-delete**.

For an order-receiving queue, the three questions usually lead to `true / false / false`. For a short-lived reply queue for a single connection, usually `false / true / true`.

## 7. Practical Declarations with Spring AMQP

### 7.1. Stable business queue: `durable=true, exclusive=false, autoDelete=false`

Spring Boot example using `spring-boot-starter-amqp` and RabbitMQ AMQP 0.9.1. Configuring the exchange, queue, and binding:

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderRabbitTopology {
    public static final String EXCHANGE = "orders.events";
    public static final String QUEUE = "orders.created.q";
    public static final String ROUTING_KEY = "order.created";

    @Bean
    DirectExchange ordersExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue ordersQueue() {
        return QueueBuilder.durable(QUEUE).build();
        // Equivalent to new Queue(QUEUE, true, false, false).
    }

    @Bean
    Binding ordersBinding(Queue ordersQueue, DirectExchange ordersExchange) {
        return BindingBuilder.bind(ordersQueue)
                .to(ordersExchange)
                .with(ROUTING_KEY);
    }
}
~~~

`DirectExchange(EXCHANGE, true, false)` means a **durable**, **non-auto-delete** exchange. `QueueBuilder.durable(QUEUE)` creates a **durable**, **non-exclusive**, **non-auto-delete** queue. The binding routes messages with routing key `order.created` to the queue.

When `RabbitAdmin` is active, Spring AMQP can automatically declare exchange, queue, and binding beans upon connection establishment. It **does not guarantee modifying flags of an already existing queue**: the broker checks equivalence of the declared parameters.

Producer and consumer:

~~~java
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;
import org.springframework.stereotype.Service;

@Service
class OrderPublisher {
    private final RabbitTemplate template;

    OrderPublisher(RabbitTemplate template) {
        this.template = template;
    }

    void publish(String orderId) {
        template.convertAndSend(
                OrderRabbitTopology.EXCHANGE,
                OrderRabbitTopology.ROUTING_KEY,
                orderId,
                message -> {
                    message.getMessageProperties()
                            .setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                    return message;
                });
    }
}

@Component
class OrderCreatedConsumer {
    @RabbitListener(queues = OrderRabbitTopology.QUEUE)
    void handle(String orderId) {
        // Example: processing with error control and idempotency.
        System.out.println("Processing order: " + orderId);
    }
}
~~~

In the example, `PERSISTENT` delivery mode illustrates setting message persistence for classic queues. Achieving production-grade reliability also requires **publisher confirms**, proper consumer acknowledgements, bounded retries, and deduplication by event ID. A durable queue **does not guarantee** the receiver processes a message exactly once.

### 7.2. Temporary queue, per application instance

Suppose an application wants to receive `order.created` events while it is alive, without keeping the queue after the instance stops:

~~~java
import org.springframework.amqp.core.AnonymousQueue;
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class TemporaryEventsTopology {

    @Bean("instanceEventsQueue")
    Queue instanceEventsQueue() {
        return new AnonymousQueue();
    }

    @Bean
    Binding instanceEventsBinding(
            @Qualifier("instanceEventsQueue") Queue temporaryQueue,
            DirectExchange ordersExchange) {
        return BindingBuilder.bind(temporaryQueue)
                .to(ordersExchange)
                .with("order.created");
    }
}
~~~

The listener uses the generated queue name:

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class InstanceEventsListener {
    @RabbitListener(queues = "#{instanceEventsQueue.name}")
    void onEvent(String orderId) {
        System.out.println("Event for current instance: " + orderId);
    }
}
~~~

This example assumes the `ordersExchange` bean from section 7.1 still exists. At runtime, the temporary queue gets a unique name generated by Spring AMQP and is bound to the exchange; when the declaring connection drops or after the last listener stops, the queue is deleted according to its flags.

**Do not use this temporary queue as a work queue** if events must wait to be processed while no consumers are running. With multiple instances, each instance having its own queue can receive **a copy** of the event via a shared binding, suitable for conditional broadcast/fan-out; this differs from multiple instances consuming **one business queue** to share load.

### 7.3. Reading all flags directly in one constructor

In `org.springframework.amqp.core.Queue`:

~~~java
new Queue("demo.q", true, false, false);
//                    |     |      |
//                  durable exclusive autoDelete
~~~

When reading code, verify the order **`name, durable, exclusive, autoDelete`**. Swapping flags often causes subtle bugs, such as thinking you created a durable queue when in fact you created a non-durable exclusive queue.

Instead of four error-prone boolean arguments, `QueueBuilder` usually conveys intent better:

~~~java
Queue stable = QueueBuilder.durable("stable.q").build();
Queue temporary = QueueBuilder.nonDurable("temporary.q")
        .exclusive()
        .autoDelete()
        .build();
~~~

## 8. What Happens During Restart, Reconnect, and Redeclare

### 8.1. Queue lifecycle across four scenarios

| Scenario | Durable, shared, non-auto-delete | Non-durable exclusive auto-delete | Non-durable shared auto-delete |
| --- | --- | --- | --- |
| Last consumer stops, declaring connection alive | Queue **remains** | Queue is deleted by auto-delete after having had a consumer | Queue is deleted by auto-delete after having had a consumer |
| Declaring connection closes, broker still up | Queue **remains** | Queue is deleted because of exclusive | Queue may remain **if auto-delete has not been triggered**; if the last consumer already left, it is deleted |
| Broker restart | Queue definition is restored | Queue is deleted because it is non-durable/exclusive | Non-durable queue is not restored |
| Spring reconnects, redeclares beans | Can reuse the existing queue if parameters match | A new queue is redeclared; old queue data is gone | Queue can be recreated; old queue data is gone |

**Spring automatically redeclaring a queue is not "message recovery".** A queue that was deleted and recreated may have **the same name** yet none of the previous messages. For temporary queues, this may be desired. For order-processing queues, that means losing business data.

### 8.2. When changing flags of an existing queue

Suppose RabbitMQ currently has the queue:

~~~text
name: orders.created.q
durable: true
exclusive: false
auto-delete: false
~~~

Then the code changes to:

~~~java
new Queue("orders.created.q", false, false, true);
~~~

When Spring AMQP redeclares the queue with **the same name** but different properties, RabbitMQ may return **`PRECONDITION_FAILED`** (declaration parameters are inequivalent), and the declaring channel is closed. Editing Java code **does not automatically transform** an existing queue on the broker.

For production, plan controlled topology changes, for example:

1. Identify the current queue, active producers/consumers, and unprocessed message count.
2. If incompatible properties must change, create a **newly named** queue with the new configuration and corresponding bindings.
3. Shift traffic and monitor the new queue's consumers; reconcile messages/acks and business state.
4. Wait for the old queue to drain or migrate data in a controlled manner before removing the old queue.

Do not delete a production queue just to get past a `PRECONDITION_FAILED` error without checking pending data.

### 8.3. Exclusive queues and reconnects

An exclusive queue in use can hit a **race condition** when the broker has not yet detected the old connection as dead while a new connection tries to redeclare the same name. The broker may temporarily return `RESOURCE_LOCKED`; therefore, use a unique queue name per instance and configure suitable recovery/retry. Do not use a fixed-name exclusive queue to coordinate multiple nodes.

## 9. These Flags Do Not Replace Reliable Delivery Mechanisms

Choosing the right queue lifecycle only resolves **whether the queue exists or not**. A Spring AMQP system needs additional layers of assurance:

| Requirement | Component/Mechanism to Check |
| --- | --- |
| Message is routed properly | Exchange type, routing key, binding, mandatory returns when needed. |
| Message was accepted by the broker | Publisher confirms, correlation ID, timeout and ambiguous-state handling. |
| Message waits when consumers pause temporarily | Durable non-exclusive non-auto-delete queue, message persistence, and appropriate broker policies. |
| Delivery is processed before removal from unacked state | `@RabbitListener` and consumer acknowledgement; proper exception handling. |
| Retrying on transient failures | Retry with backoff and limits; no infinite hot requeue. |
| Unrecoverable failures | Dead-letter exchange/queue (DLX/DLQ), cause observability, and remediation workflow. |
| Same message may be delivered again | Event ID, idempotent consumer, appropriate database transactions. |
| Consistent DB write and event emission | Consider **transactional outbox** if both actions must commit together semantically. |

For instance, a `durable=true` queue can still lose messages if the application publishes with the wrong routing key, if messages lack appropriate persistence, or if a consumer acks before persisting business data and then fails. Conversely, setting `exclusive=true` does not make message delivery "exactly once".

## 10. Inspecting in RabbitMQ Management and Hands-On Practice

The RabbitMQ Management UI lets you inspect details of existing queues/exchanges: names, states, flags like durable/auto-delete, consumer count, and ready/unacknowledged message counts. You can verify the following outcomes in a development environment (do not test deletions on production queues):

| Experiment | Steps | Expected Result |
| --- | --- | --- |
| **A. Durable queue** | Declare `orders.created.q` as in section 7.1; stop the consumer while keeping the broker running. | The queue remains; messages sent along the right route can wait in `ready`. |
| **B. Durable across broker restart** | Use the queue from section 7.1, send a persistent message; ensure the broker processed the publish, then restart the broker. | Queue definition is restored; message recovery depends on queue type, persistence, and confirmed broker state. |
| **C. Exclusive queue** | Create `instanceEventsQueue`, try accessing it from another connection, then close the declaring connection. | The other connection may hit `RESOURCE_LOCKED`; when the owning connection closes, the queue is deleted. |
| **D. Auto-delete queue** | Declare an auto-delete queue, register a consumer, then cancel the last consumer. | The queue is deleted, regardless of the durable flag. |
| **E. Auto-delete queue with no prior consumer** | Create an auto-delete queue without ever registering a consumer. | The queue is not deleted merely because consumer count is currently 0. |
| **F. Wrong properties on redeclare** | Declare `demo.q` durable, then try redeclaring the same name with `durable=false`. | RabbitMQ returns an inequivalent declaration error, typically `PRECONDITION_FAILED`. |

Troubleshooting and inspection tips:

- If a queue is missing after a reconnect, check whether it has `exclusive=true` or was auto-deleted after the last listener stopped.
- If multiple instances sharing a queue hit `RESOURCE_LOCKED`, check whether a static-named exclusive queue was declared.
- If a consumer just restarted and the queue has the same name yet its data vanished, check whether the queue was deleted and then redeclared by Spring.
- If application logs report `PRECONDITION_FAILED`, compare the exact flags/arguments of the queue on the broker against the Spring bean rather than looking only at the queue name.
- If the queue still exists but messages are lost/unprocessed, check publisher confirms, message persistence, routing, consumer ack, retry, and DLQ.

## 11. Self-Check

**Question 1.** A queue is declared with `durable=true, exclusive=false, autoDelete=true`. The last consumer has left. Does the queue still exist?

**Answer:** No, if the queue has previously had a consumer. `autoDelete=true` can delete the queue even when `durable=true`.

**Question 2.** A queue is declared with `durable=false, exclusive=true, autoDelete=false`. The declaring connection closes. Does the queue still exist?

**Answer:** No. An exclusive queue is deleted when the owning connection is lost, regardless of auto-delete.

**Question 3.** An `autoDelete=true` queue has never had a consumer; its current consumer count = 0. Does it delete itself immediately?

**Answer:** Not simply because consumer count is 0; the queue auto-delete condition triggers after it has had at least one consumer and the last consumer cancels.

**Question 4.** Is an exchange with `durable=true, autoDelete=true` deleted when the last binding is gone?

**Answer:** It can be. Durable handles survival across restarts; auto-delete handles the condition where the exchange no longer has any bindings using it.

**Question 5.** Why must a durable queue configuration still be paired with publisher confirms, consumer acks, and idempotency?

**Answer:** Because the existence of a queue does not prove that a message was published successfully, that the listener completed the business logic, or that side effects occurred only once.

## 12. References

- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): queue definition, durability, exclusive ownership, auto-delete, and queue TTL.
- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges): exchange durability, auto-delete, bindings, and routing.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): confirmation signals at both ends of publish/consume.
- [RabbitMQ — Time-To-Live and Expiration](https://www.rabbitmq.com/docs/ttl): differences between message TTL and queue TTL.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/): `Queue`, `QueueBuilder`, `AnonymousQueue`, `RabbitAdmin`, `RabbitTemplate`, and `@RabbitListener`.

When designing asynchronous systems with **Spring AMQP**, remember three independent ideas: **durable** relates to *broker restarts*; **exclusive** relates to *the connection that declared the queue*; **auto-delete** relates to *the last consumer leaving a queue* or *the last binding leaving an exchange*. When you choose the right flags and combine them with routing, acks, retries, dead-lettering, transactions, and system observability, resource lifecycles will better align with business reliability requirements.
