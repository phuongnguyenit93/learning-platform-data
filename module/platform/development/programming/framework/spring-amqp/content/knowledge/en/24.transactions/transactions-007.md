# alwaysRequeueWithTxManagerRollback by Configuration and Version

## 1. Problem Statement: When a Transaction Rolls Back, Where Does the Message Go?

In a **Spring AMQP** application connected to **RabbitMQ**, a listener typically receives a message from a queue, updates data in a database, and delegates acknowledgment to the container. When processing fails, the application may want to **return the message to the queue** for retry or **not requeue** so it goes to a dead-letter queue (DLQ), if a DLX is configured.

The problem becomes subtler when the listener container participates in a transaction through an external **PlatformTransactionManager** outside AMQP (such as a JDBC/JPA transaction manager). After the transaction rolls back, Spring AMQP must decide what happens to the delivery just received.

The **alwaysRequeueWithTxManagerRollback** property on the message listener container controls one specific case: **when a rollback occurs with a transaction manager configured on the container, should the message always be forced to requeue?**

This topic is easy to misunderstand because **the default value changed starting in Spring AMQP 2.0**. Moreover, setting `alwaysRequeueWithTxManagerRollback=false` **does not automatically mean the message goes to the DLQ**: the outcome still depends on `defaultRequeueRejected`, the exception type, and the dead-letter routing path.

After this lesson, you will be able to:

- Explain why rolling back an application transaction and RabbitMQ's reject/requeue operation are two related yet distinct concepts.
- Distinguish the default behavior of `alwaysRequeueWithTxManagerRollback` across Spring AMQP versions.
- Configure the transaction manager, `channelTransacted`, `defaultRequeueRejected`, and `alwaysRequeueWithTxManagerRollback` in the right places.
- Determine whether a message is requeued or rejected in failure scenarios while avoiding infinite retry loops.
- Verify behavior with exchanges, queues, bindings, DLX, `RabbitTemplate`, and `@RabbitListener`.

## 2. Background: Transactions Do Not Cover RabbitMQ Having Delivered a Message

Consider a consumer receiving `order.created` events:

~~~text
RabbitMQ exchange -> binding -> orders.inbox.q
                                      |
                                      v
                              Listener container
                              (transaction manager)
                                      |
                                      v
                              @RabbitListener
                              updates database
                                      |
                  +-------------------+-------------------+
                  |                                       |
                SUCCESS                                  ERROR
                  |                                       |
          Commit per config                       Rollback transaction
          + acknowledge delivery                  + handle delivery reject
                                                          |
                                         +----------------+----------------+
                                         |                                 |
                                       requeue                     reject, no requeue
                                         |                                 |
                                    back to queue                     DLX -> DLQ
                                                            (if DLX route is configured)
~~~

AMQP transactions primarily concern publish and ACK operations with the broker. **The fact that the broker already sent a delivery to a consumer is not something that can simply be "undone" by rolling back a transaction.** When a listener fails, Spring AMQP must pair rollback with rejecting the message at the broker. That rejection can carry **requeue=true** or **requeue=false**.

**Distinguish three layers:**

| Layer | What Does It Control? | What Is Not Guaranteed |
| --- | --- | --- |
| Database transaction manager | Commits/rolls back changes in the corresponding database. | Does not automatically create an XA transaction with RabbitMQ. |
| AMQP channel transaction (`channelTransacted=true`) | Synchronizes AMQP operations with the channel transaction and external transaction manager when present. | Does not make the initial message receipt atomically rollbackable alongside the database. |
| Listener container | ACKs, rejects, or requeues deliveries upon processing success/failure. | Does not guarantee exactly-once retries, and does not replace a business error policy. |

In real applications, a failure can occur after the database commits but before the broker records the ACK. Therefore, even with transactions configured, the system still needs an **idempotent consumer** to handle duplicates safely.

## 3. Version History: Why Did the Behavior Change?

According to Spring AMQP reference documentation and Javadoc:

| Spring AMQP Version | Behavior with External Transaction Manager on Rollback | Notes |
| --- | --- | --- |
| **Before 1.7.1** | Rollback with a transaction manager resulted in requeue under legacy behavior. | No `alwaysRequeueWithTxManagerRollback` setter existed yet. |
| **1.7.1 to 1.7.x** | Property introduced, **defaulting to true** for backward compatibility. | Could be set to **false** to use standard requeue logic. |
| **2.0 onward** (including 2.x, 3.x, and 4.x APIs documented in the reference) | **Defaults to false**. | Rollback behavior is more consistent between local transactions and external transaction managers; set true to restore legacy behavior. |

Setting `true` is a compatibility option for migrations. It **is not** an option that should be enabled by default for every application.

Official sources:

- [Spring AMQP Reference – Transactions, section "A note on Rollback of Received Messages"](https://docs.spring.io/spring-amqp/reference/amqp/transactions.html).
- [Javadoc AbstractMessageListenerContainer – setAlwaysRequeueWithTxManagerRollback (Spring AMQP 3.2.5)](https://docs.spring.io/spring-amqp/docs/3.2.5/api/org/springframework/amqp/rabbit/listener/AbstractMessageListenerContainer.html).
- [Spring AMQP Reference 1.7.8 – behavior prior to Spring AMQP 2.0](https://docs.spring.io/spring-amqp/docs/1.7.8.RELEASE/reference/html/_reference.html).

**Verify the actual library version managed by Spring Boot**, because upgrading Spring Boot can simultaneously upgrade Spring AMQP and change the default. Never infer the default solely from the RabbitMQ version: this property lives on the **Spring listener container**, not a RabbitMQ server setting.

## 4. The Two Key Properties and the Decision Table

### 4.1. alwaysRequeueWithTxManagerRollback

- **true:** when the container uses an external transaction manager and the transaction rolls back, Spring AMQP **always requests requeue**, even if standard rejection settings ask not to requeue.
- **false:** on rollback, Spring AMQP applies the **standard** requeue decision mechanism based on `defaultRequeueRejected` and special exceptions.
- **No transaction manager attached to the container:** the "with TxManager rollback" branch does not apply; enabling this flag does not create a transaction.

### 4.2. defaultRequeueRejected

`defaultRequeueRejected` defaults to **true** in standard listener container configurations. When a listener throws an exception and the container rejects the message:

- **true:** ordinary errors result in **requeue**.
- **false:** ordinary errors result in **no requeue**; if the queue has a matching dead-letter exchange, RabbitMQ can route the message to the DLQ.
- **AmqpRejectAndDontRequeueException:** in standard requeue logic, this signals **no requeue**, even when the default is true.
- **ImmediateRequeueAmqpException** (available since Spring AMQP 2.1): in standard logic, this signals **requeue**, even when the default is false.

### 4.3. Decision Table for Rollback with a Transaction Manager

Assume the listener throws an exception causing **the transaction to actually roll back**, and the exception is not swallowed by a custom error handler:

| alwaysRequeueWithTxManagerRollback | defaultRequeueRejected | Sample Exception | Result in the Rollback Scenario |
| --- | --- | --- | --- |
| **true** | false | `IllegalStateException` | **Requeue**, because always-requeue behavior is enabled. |
| **true** | true | `IllegalStateException` | **Requeue**. |
| **true** | false | `AmqpRejectAndDontRequeueException` | **Requeue** due to legacy compatibility override; do not rely on this mode to reach the DLQ. |
| **false** | true | `IllegalStateException` | **Requeue** because `defaultRequeueRejected=true`. |
| **false** | false | `IllegalStateException` | **Reject, no requeue**; goes to DLQ if a valid DLX binding exists. |
| **false** | true | `AmqpRejectAndDontRequeueException` | **Reject, no requeue** per special exception. |
| **false** | false | `ImmediateRequeueAmqpException` (2.1+) | **Requeue** per special exception. |

The table above describes the listener container's standard error/rollback path. If a **retry interceptor**, error handler, custom rollback rule, manual ACK call, or connection failure is involved, the actual decision point may differ; verify with your specific configuration.

A common mistake is seeing `alwaysRequeueWithTxManagerRollback=false` and concluding "rollback always sends to the DLQ." **Incorrect:** with `defaultRequeueRejected=true`, ordinary exceptions still requeue.

## 5. Hands-On Example: With a Database Transaction and DLQ

Let us build a simulated order processing flow:

~~~text
RabbitTemplate
    |
    v
exchange orders.events.x
    | routing key: order.created
    v
queue orders.process.q
    |    DLX: orders.dead.x
    |    DL routing key: order.failed
    v
@RabbitListener in transaction
    |
    +--> commit succeeds -> ACK
    |
    +--> rollback + requeue=true -> back to orders.process.q
    |
    +--> rollback + requeue=false -> exchange orders.dead.x
                                              |
                                              v
                                         orders.dead.q
~~~

### 5.1. Dependencies

This example uses Spring Boot with **Spring AMQP** and a JDBC transaction manager:

~~~xml
<!-- Maven: place inside dependencies in pom.xml -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-jdbc</artifactId>
</dependency>
~~~

To run the JDBC part, the application must have a **DataSource and database driver** (H2, PostgreSQL, MySQL, etc.) plus the corresponding schema. The code below illustrates wiring the listener to a transaction manager; business queries/DAOs must be implemented for the chosen database.

### 5.2. Declaring the Exchange, Queue, Bindings, and DLX

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderMessagingTopology {
    public static final String EVENTS_EXCHANGE = "orders.events.x";
    public static final String WORK_QUEUE = "orders.process.q";
    public static final String ROUTING_KEY = "order.created";
    public static final String DEAD_EXCHANGE = "orders.dead.x";
    public static final String DEAD_QUEUE = "orders.dead.q";
    public static final String DEAD_ROUTING_KEY = "order.failed";

    @Bean
    DirectExchange ordersExchange() {
        return new DirectExchange(EVENTS_EXCHANGE, true, false);
    }

    @Bean
    DirectExchange ordersDeadExchange() {
        return new DirectExchange(DEAD_EXCHANGE, true, false);
    }

    @Bean
    Queue ordersWorkQueue() {
        return QueueBuilder.durable(WORK_QUEUE)
                .deadLetterExchange(DEAD_EXCHANGE)
                .deadLetterRoutingKey(DEAD_ROUTING_KEY)
                .build();
    }

    @Bean
    Queue ordersDeadQueue() {
        return QueueBuilder.durable(DEAD_QUEUE).build();
    }

    @Bean
    Binding ordersWorkBinding(Queue ordersWorkQueue,
                              DirectExchange ordersExchange) {
        return BindingBuilder.bind(ordersWorkQueue)
                .to(ordersExchange)
                .with(ROUTING_KEY);
    }

    @Bean
    Binding ordersDeadBinding(Queue ordersDeadQueue,
                              DirectExchange ordersDeadExchange) {
        return BindingBuilder.bind(ordersDeadQueue)
                .to(ordersDeadExchange)
                .with(DEAD_ROUTING_KEY);
    }
}
~~~

Set a DLX on the queue so RabbitMQ has a route when a delivery is rejected **without requeue**. In real systems you can use a **RabbitMQ policy** to manage DLXs instead of hardcoding queue arguments; altering arguments on an existing queue can require migration rather than mutating production topology directly.

### 5.3. Attaching the Transaction Manager and Rollback Property to the Listener

The `setAlwaysRequeueWithTxManagerRollback(boolean)` method belongs to **AbstractMessageListenerContainer**. When creating containers via **SimpleRabbitListenerContainerFactory**, configure this property on the container using **setContainerCustomizer(...)** (available since Spring AMQP 2.2.2). On older releases without customizer support, configure it directly on a manually instantiated container.

~~~java
import javax.sql.DataSource;

import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
public class TransactionalListenerConfig {

    @Bean("ordersDbTransactionManager")
    PlatformTransactionManager ordersDbTransactionManager(
            DataSource dataSource) {
        return new DataSourceTransactionManager(dataSource);
    }

    @Bean("ordersTransactionalListenerFactory")
    SimpleRabbitListenerContainerFactory ordersTransactionalListenerFactory(
            ConnectionFactory connectionFactory,
            @Qualifier("ordersDbTransactionManager")
            PlatformTransactionManager dbTransactionManager) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();

        factory.setConnectionFactory(connectionFactory);

        // Use AMQP channel transaction for AMQP operations.
        factory.setChannelTransacted(true);

        // External transaction manager for JDBC data.
        factory.setTransactionManager(dbTransactionManager);

        // Normal error after rollback: do not requeue -> DLX.
        factory.setDefaultRequeueRejected(false);

        // Since Spring AMQP 2.0, the default value is already false.
        // Set explicitly to keep configuration intent clear.
        factory.setContainerCustomizer(container ->
                container.setAlwaysRequeueWithTxManagerRollback(false));

        return factory;
    }
}
~~~

**Why set it on the container?** `SimpleRabbitListenerContainerFactory` directly exposes setters such as `setTransactionManager`, `setChannelTransacted`, and `setDefaultRequeueRejected`. Since `setAlwaysRequeueWithTxManagerRollback` is a container setter, a customizer modifies it after the factory creates the container. Do not call a nonexistent setter on the factory.

**Limitation:** pairing a JDBC transaction manager with a channel transaction **is not distributed XA/2PC**. If the application requires zero lost or un-emitted events across DB and broker when a component crashes, consider a transactional outbox, idempotency, and an explicit recovery mechanism.

### 5.4. Illustrative Listener and Producer

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderCreatedListener {

    @RabbitListener(
        queues = OrderMessagingTopology.WORK_QUEUE,
        containerFactory = "ordersTransactionalListenerFactory"
    )
    public void onOrderCreated(String orderId) {
        // Replace with real JDBC/Repository operations in practice.
        // This case simulates an error causing the transaction to roll back.
        if (orderId.startsWith("BROKEN-")) {
            throw new IllegalStateException("Simulated processing failure");
        }

        // Real-world example: write DB inside the container-opened transaction,
        // using orderId/eventId as the idempotency key.
        System.out.println("Processed order: " + orderId);
    }
}
~~~

~~~java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderCreatedPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderCreatedPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(String orderId) {
        rabbitTemplate.convertAndSend(
                OrderMessagingTopology.EVENTS_EXCHANGE,
                OrderMessagingTopology.ROUTING_KEY,
                orderId);
    }
}
~~~

Run the example with `publish("ORDER-100")`: the listener finishes normally, and the container commits and acknowledges the delivery per configuration. Send `publish("BROKEN-100")`: the listener throws an exception and the transaction rolls back. Because the example sets **alwaysRequeueWithTxManagerRollback=false** and **defaultRequeueRejected=false**, the delivery is rejected without requeue and can be routed via the DLX to `orders.dead.q`.

The listener above intentionally only simulates an error and **does not yet run SQL**; to test database rollback, add a DAO executing DB operations inside the transaction and inspect the data after the exception. Never infer that the DB rolled back merely because a message appeared in the DLQ.

## 6. Experiment: Changing the Flag with the Same Failing Message

To see the effect of `alwaysRequeueWithTxManagerRollback`, keep the following unchanged:

- External transaction manager attached to the container.
- `channelTransacted=true`.
- Queue with valid DLX and binding.
- `defaultRequeueRejected=false`.
- Listener always throws `IllegalStateException` for message `BROKEN-100`.

Then **change only one line** in the customizer:

~~~java
// Config A: modern behavior, respects defaultRequeueRejected.
container.setAlwaysRequeueWithTxManagerRollback(false);

// Config B: legacy-compatible behavior, always requeues on rollback
// with an external transaction manager.
container.setAlwaysRequeueWithTxManagerRollback(true);
~~~

| Configuration | Expected Outcome |
| --- | --- |
| A: `false`, `defaultRequeueRejected=false` | Failing message is not requeued; if DLX works, it goes to the DLQ. |
| B: `true`, `defaultRequeueRejected=false` | Failing message is requeued and may redeliver repeatedly; it does not reach the DLQ from that error alone. |
| C: `false`, change `defaultRequeueRejected=true` | Failing message is requeued because of `defaultRequeueRejected`. |

**How to verify:** send a single failing message, observe how many times the listener receives it, how many rollbacks occur, and the message count in the DLQ. You can read the `redelivered` flag on the AMQP message when it is redelivered; this flag aids diagnostics but does not replace an event ID or a business retry counter.

If testing B in a development environment, ensure a way to **stop the listener** or bound the test to avoid a hot loop. Never let a permanently failing message consume unbounded CPU in a shared environment.

## 7. Special Exceptions and Common Pitfalls

Suppose business logic determines a payload is invalid and wants to **remove it from immediate retry flows**:

~~~java
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ValidatingOrderListener {

    @RabbitListener(
        queues = OrderMessagingTopology.WORK_QUEUE,
        containerFactory = "ordersTransactionalListenerFactory"
    )
    public void validate(String orderId) {
        if (orderId.isBlank()) {
            throw new AmqpRejectAndDontRequeueException(
                    "Order ID cannot be blank");
        }
        // Business processing with idempotency.
    }
}
~~~

**Do not keep both sample listeners active on the same queue at the same time during testing**, as they will compete for messages. Stop `OrderCreatedListener` if running `ValidatingOrderListener`.

With **Spring AMQP 2.0+** behavior and `alwaysRequeueWithTxManagerRollback=false`, this exception lets the container reject the message without requeue, even when default settings prefer requeuing. Conversely, if `alwaysRequeueWithTxManagerRollback=true` is enabled in a rollback scenario with a transaction manager, the "always requeue" behavior takes precedence. Therefore, **do not enable `true` if poison messages must reach the DLQ per the listener's decision**.

By contrast, `ImmediateRequeueAmqpException` (Spring AMQP 2.1+) indicates a desire to requeue even when `defaultRequeueRejected=false` in the standard rejection path. However, if a retry interceptor, error handler, custom recoverer, or rollback rules are in use, check what is actually thrown/observed by the container at the end of the processing chain.

**Do not confuse business exceptions with infrastructure errors:** dropped networks, lost database connections, unavailable brokers, unparseable JSON, or missing queues are distinct error categories needing different handling. A malformed message may fail at the converter/error handler layer before `@RabbitListener` code even runs.

## 8. Distinguishing Local Transactions from External Transaction Managers

Both set `channelTransacted=true`, yet the two modes are not identical:

| Mode | Typical Configuration | Role of alwaysRequeueWithTxManagerRollback |
| --- | --- | --- |
| **Local AMQP transaction** | Channel is transacted, **no external PlatformTransactionManager attached** to the listener container. | This flag is not the primary control; standard reject/requeue logic applies. |
| **External transaction manager** | Listener container attaches a `PlatformTransactionManager` (e.g., `DataSourceTransactionManager`) with `channelTransacted=true`. | **true** can force requeue on rollback; **false** lets standard logic decide. |
| **channelTransacted disabled** | AMQP channel is not in transactional mode. | Cannot assume ACK/publish operations participate in rollback like a transacted channel; check ACK configuration and manager separately. |

**RabbitTransactionManager** is a `PlatformTransactionManager` for RabbitMQ resources, not a tool that automatically creates an atomic distributed transaction with a database. With multiple resources, understand synchronization mechanics and commit order, and test scenarios where one side commits and the other fails.

Reference: [Spring AMQP – Transactions](https://docs.spring.io/spring-amqp/reference/amqp/transactions.html).

## 9. Retries, Dead-Lettering, and Idempotency

For reliable asynchronous processing, never rely solely on broker requeuing on rollback.

### 9.1. The Infinite Requeue Problem

For a message that always fails:

~~~text
consumer receives -> exception -> rollback -> requeue=true
       ^                                  |
       |__________________________________|
~~~

This loop can spin rapidly, generating excessive logs, spiking CPU, and delaying valid messages. `alwaysRequeueWithTxManagerRollback=true` is especially dangerous when errors cannot self-heal (invalid payload schema, missing required fields, missing referenced entity).

### 9.2. Policies to Consider

1. **Transient errors:** bounded retries with appropriate backoff and jitter, using a retry interceptor or delay queue + DLX to avoid immediate reprocessing.
2. **Permanent errors:** do not requeue; dead-letter to a dedicated queue for inspection/remediation.
3. **Exhausted retries:** route to a DLQ or persist a failure state durably. Pick a suitable recoverer; do not treat every error as retryable.
4. **Prevent duplicate effects:** consumers use stable business IDs/event IDs and idempotency mechanisms, especially for emails, orders, and payments.
5. **Observability:** count deliveries, rollbacks, redeliveries, DLQ entries, retry latency, and looping error messages.

**Note on retry interceptors:** an error swallowed by a recoverer where the listener method returns normally may result in an ACK; only when the error continues to propagate does the container enter the rollback/reject path per configuration. When routing to a DLQ is required, verify the recoverer, ACK mode, and DLX configuration together.

## 10. Edge Cases to Verify

| Symptom | Possible Cause | Investigation Path |
| --- | --- | --- |
| Set `alwaysRequeueWithTxManagerRollback=false` yet message keeps returning | `defaultRequeueRejected=true`, exception requests requeue, retry advice, or custom ACK/recoverer. | Inspect the entire effective factory/container and the final exception. |
| Set `defaultRequeueRejected=false` yet message still returns | `alwaysRequeueWithTxManagerRollback=true` on rollback with an external transaction manager. | Read container config and check library version; set false to respect rejection. |
| Message disappears from work queue, not found in DLQ | Missing DLX/binding, nonexistent DLX, or consumer ACKed/dropped it via error handler. | Check topology, broker logs, AMQP properties, and queue policies. |
| DB update succeeded yet message was reprocessed | Failure at commit/ACK boundary, redelivery after disconnect, or retry. | Use an idempotency key and a DB transaction with a unique constraint when recording markers. |
| Only some messages requeue unexpectedly after a version upgrade | Default changed or listener factories have differing configurations. | Record Spring AMQP version and audit every container bean. |
| Listener has `@Transactional` yet outcome differs from expectations | Annotation manages method-level transactions while the container may use a different manager/ACK mode. | Verify the transaction manager attached to the container and `channelTransacted`. |

**Detailed observation:** if a queue has dead-lettering configured, RabbitMQ may attach an `x-death` header on dead-lettered messages (depending on version/protocol). This header helps inspect dead-letter counts, but does not replace an application-controlled retry counter when messages only requeue via NACK.

## 11. Hands-On Exercise

**Context:** The Order Processing service writes order state to a database after receiving an event. Some messages are malformed or always fail. Requirement: invalid messages go to the DLQ, and valid messages are processed once per event ID at the business level.

**Steps:**

1. Configure Spring Boot with RabbitMQ, a DataSource, and a schema tracking processed events; declare topology as in section 5.
2. Attach `DataSourceTransactionManager` to the listener container, enable `channelTransacted=true`, and set `defaultRequeueRejected=false` and `alwaysRequeueWithTxManagerRollback=false`.
3. Send `ORDER-100`; verify the database records success and the work queue message is ACKed.
4. Send `BROKEN-100`; observe rollback and the message arriving in the DLQ. Verify no rolled-back changes exist in the database.
5. Change only `alwaysRequeueWithTxManagerRollback=true`, restart the listener, and send a failing message. Observe redelivery; **stop the listener early** to avoid an infinite loop.
6. Keep `alwaysRequeueWithTxManagerRollback=false`, change `defaultRequeueRejected=true`, and repeat the ordinary error. Explain why it still requeues.
7. Restore the safe configuration, throw `AmqpRejectAndDontRequeueException` for business-invalid messages, and check the DLQ.
8. Simulate the consumer stopping between the DB write and ACK; test idempotency using event IDs and a unique constraint.

### Self-Check Questions

**Question 1.** In Spring AMQP 3.x, what is the default value of `alwaysRequeueWithTxManagerRollback`?

**Answer:** `false`. Starting in version 2.0, the default changed to align with standard reject/requeue logic.

**Question 2.** There is an external transaction manager and a rollback. `alwaysRequeueWithTxManagerRollback=false` while `defaultRequeueRejected=true`. The listener throws `IllegalStateException`. Where does the message go?

**Answer:** Normally **requeued**, because `defaultRequeueRejected=true`; setting `always...=false` only removes the forced-requeue override.

**Question 3.** If `alwaysRequeueWithTxManagerRollback=true`, `defaultRequeueRejected=false`, and the listener fails, can you rely on the DLX to receive the failing message?

**Answer:** You should not. In the rollback scenario with an external transaction manager, `true` forces requeue so the message can return to the work queue instead of being rejected without requeue to the DLQ.

**Question 4.** When a message appears in the DLQ, can you conclude that the database transaction accurately rolled back all external changes?

**Answer:** No. The DLQ only reflects message handling inside RabbitMQ. External storage or side effects must be verified against transaction boundaries and protected by separate deduplication/recovery mechanisms.

## 12. Key Takeaways

**alwaysRequeueWithTxManagerRollback** is a **Spring AMQP listener container** property relevant when handling rollbacks alongside an **external transaction manager**. In **Spring AMQP 1.7.1–1.7.x**, the default is `true`; **from 2.0 onward**, the default is `false`. For failing messages to route to a DLQ, combine `defaultRequeueRejected=false` (or an appropriate non-requeuing exception), **DLX/queue/binding**, bounded retries, and idempotency. Set `true` only when you genuinely need to preserve legacy compatibility behavior and have already bounded requeue loops.

### Official References to Check When Upgrading

- [Spring AMQP Reference: Transactions](https://docs.spring.io/spring-amqp/reference/amqp/transactions.html).
- [Spring AMQP: Resilience, Recovering from Errors and Broker Failures](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html).
- [Javadoc: AbstractMessageListenerContainer 3.2.5](https://docs.spring.io/spring-amqp/docs/3.2.5/api/org/springframework/amqp/rabbit/listener/AbstractMessageListenerContainer.html).
- [Javadoc: AbstractRabbitListenerContainerFactory 3.2.5](https://docs.spring.io/spring-amqp/docs/3.2.5/api/org/springframework/amqp/rabbit/config/AbstractRabbitListenerContainerFactory.html).
