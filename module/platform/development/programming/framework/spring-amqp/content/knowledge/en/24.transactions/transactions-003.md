# Combining `@Transactional` and `@RabbitListener` with Database Transactions in Spring AMQP

## 1. The Problem to Solve

In an asynchronous processing system, a Spring AMQP application may receive an event from RabbitMQ and then update a database. For example, upon receiving an `OrderCreated` event, the consumer updates the order status in PostgreSQL and records that the event has been processed.

The critical question is: **when the database write fails, has RabbitMQ already marked the message as processed?** If the database commits but the application stops before sending the ack, will the order be processed twice?

`@Transactional` helps manage database transactions, yet **this annotation alone does not turn RabbitMQ operations into a distributed ACID transaction**. To understand and design this properly, you must distinguish:

1. **Database transaction**: commits/rolls back SQL operations within the scope of a `PlatformTransactionManager`.
2. **RabbitMQ consumer acknowledgment**: `basic.ack`, `basic.reject`, or `basic.nack` signaling whether a message was processed or needs redelivery.
3. **RabbitMQ channel transaction**: when `channelTransacted` is enabled, AMQP operations on the channel are committed/rolled back via `tx.commit`/`tx.rollback`.
4. **Transaction synchronization**: Spring AMQP can coordinate a RabbitMQ transaction with an external transaction (such as JDBC) under the **Best Efforts 1 Phase Commit** pattern; this **is not XA/two-phase commit**.

After this lesson, you will know how to configure `@RabbitListener`, `@Transactional`, and `channelTransacted`; handle exceptions, retries, and dead-lettering; and protect business logic against redeliveries. This belongs to the **SPRING_AMQP** module, where `RabbitTemplate`, listeners, queues, bindings, retries, and observability work together to build reliable pipelines.

## 2. Scope of `@Transactional`

With Spring JDBC/JPA, a method invoked **through a Spring transaction proxy** and annotated with `@Transactional` starts or joins a transaction managed by the corresponding transaction manager.

```java
@Service
public class OrderService {
    private final JdbcTemplate jdbc;

    public OrderService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void confirmOrder(String orderId) {
        jdbc.update("UPDATE orders SET state = 'CONFIRMED' WHERE order_id = ?",
                    orderId);

        // If a RuntimeException is thrown here, the SQL statements in the transaction
        // will roll back according to Spring's default configuration.
    }
}
```

Default behaviors to keep in mind:

- `Propagation.REQUIRED`: joins the current transaction if one exists; otherwise opens a new transaction.
- `RuntimeException` and `Error` normally trigger rollback; **checked exceptions** by default **do not** trigger rollback unless `rollbackFor` or matching rules are configured.
- With standard `PlatformTransactionManager` implementations (JDBC/JPA), the transaction context is bound to the executing **thread**; calling `@Async`, spawning a thread manually, or returning a `Mono` that switches threads does not automatically carry the JDBC transaction along.
- Spring proxies cannot intercept **self-invocation** calls (`this.confirmOrder(...)` from another method on the same bean). Place transactional business logic in a **separate service bean**, injected into the listener and called through the proxy.

Placing `@Transactional` on the service keeps DB writes protected together. However, the Spring AMQP listener container still decides when to ack/nack the message according to the **container's acknowledge mode and transaction configuration**. Therefore, you must examine the entire processing boundary.

## 3. Combining DB and RabbitMQ Transactions: Three Configurations

| Configuration | DB Transaction | RabbitMQ Delivery/Ack | Meaning |
| --- | --- | --- | --- |
| Listener calls a `@Transactional` service; container `AUTO` ack, `channelTransacted=false` | Service commits or rolls back SQL. | Container handles ack/reject based on listener outcome, without using a RabbitMQ channel transaction to synchronize with the DB. | Simple to set up; a gap still exists between DB commit and the broker receiving the ack. |
| Container configured with **DB `PlatformTransactionManager`** and `channelTransacted=true`; listener calls `@Transactional` service | Container wraps processing in a DB transaction; service `REQUIRED` joins it. | AMQP channel transaction is synchronized with the outer transaction; when the DB rolls back, RabbitMQ rolls back/rejects per Spring AMQP's mechanism. | **Best Efforts 1 Phase Commit**; useful for coordinating outcomes, though not strictly atomic across both systems. |
| Standalone `RabbitTransactionManager` | **Does not** manage SQL transactions. | Manages the RabbitMQ channel transaction. | Does not replace `DataSourceTransactionManager`/`JdbcTransactionManager`/`JpaTransactionManager` for the DB. |

To combine DB and RabbitMQ, the configuration used here is the second row. According to Spring AMQP documentation, if a container uses an external transaction manager **without enabling** `channelTransacted`, messaging operations can be auto-acked independently even when business logic rolls back; thus, never assume both parts are coordinated simply because a transaction manager is present.

### Processing Flow with Transaction Synchronization

```mermaid
sequenceDiagram
    participant B as RabbitMQ broker
    participant C as Spring AMQP container
    participant T as DB transaction manager
    participant L as @RabbitListener
    participant D as Database
    B->>C: Deliver message (unacked)
    C->>T: Begin external transaction
    C->>L: Invoke listener
    L->>D: INSERT/UPDATE inside DB transaction
    D-->>L: SQL result
    L-->>C: Return or throw exception
    alt Processing succeeds and DB commit succeeds
        C->>T: Commit DB
        T-->>C: DB committed
        C->>B: Commit AMQP transaction/ack
    else Processing fails or DB commit fails
        C->>T: Rollback DB if still possible
        C->>B: Rollback/reject delivery
        B-->>C: Requeue or DLX per policy
    end
```

The diagram illustrates the **conceptual** order of transaction synchronization, not a promise that both systems commit atomically. For example, if the DB commits but the RabbitMQ commit/ack fails, the message can still be redelivered.

## 4. Setting Up the Spring Boot, PostgreSQL, and RabbitMQ Example

The following example uses Java 17+, Spring Boot with Spring AMQP + JDBC, PostgreSQL, and a RabbitMQ broker. Assume the incoming event queue is named `orders.created.q` and the dead-letter queue is `orders.failed.q`.

Maven dependencies (versions managed by Spring Boot's BOM):

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-jdbc</artifactId>
</dependency>
<dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <scope>runtime</scope>
</dependency>
```

Application connectivity in `application.yml` (adjust addresses and credentials for your environment):

```yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/orders_db
    username: orders_app
    password: replace_me
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
```

For PostgreSQL, create an illustrative schema:

```sql
CREATE TABLE orders (
    order_id VARCHAR(64) PRIMARY KEY,
    state VARCHAR(20) NOT NULL
);

CREATE TABLE processed_messages (
    event_id VARCHAR(64) PRIMARY KEY,
    order_id VARCHAR(64) NOT NULL
);

INSERT INTO orders (order_id, state)
VALUES ('ORDER-1001', 'NEW'),
       ('ORDER-1002', 'NEW');
```

`processed_messages.event_id` has a unique constraint via its primary key to prevent duplicate processing of a message/event. Both tables are updated **within the same DB transaction**, so if updating the order fails, the processed marker must also roll back.

### 4.1. Declaring Topology and DLQ

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderTopology {

    @Bean
    Declarables orderDeclarables() {
        Queue work = QueueBuilder.durable("orders.created.q")
                .deadLetterExchange("orders.dlx")
                .deadLetterRoutingKey("orders.failed")
                .build();

        DirectExchange dlx = new DirectExchange("orders.dlx", true, false);
        Queue dead = QueueBuilder.durable("orders.failed.q").build();

        return new Declarables(
                work,
                dlx,
                dead,
                BindingBuilder.bind(dead).to(dlx).with("orders.failed")
        );
    }
}
```

The source queue receives messages via the default exchange `""` with a routing key matching the queue name `orders.created.q`. When a message is rejected with `requeue=false`, the broker routes it through `orders.dlx` to `orders.failed.q`. A DLX is only a forwarding exchange; **a DLQ is not automatically created by declaring a DLX alone**.

If the queue already exists with a different set of x-arguments, redeclaring it may fail with `PRECONDITION_FAILED - inequivalent arg`. In a live system, plan topology migrations before testing altered configurations.

### 4.2. Configuring the Listener Container with the DB Transaction Manager

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
public class RabbitListenerTxConfig {

    @Bean("dbRabbitListenerContainerFactory")
    SimpleRabbitListenerContainerFactory dbRabbitListenerContainerFactory(
            ConnectionFactory rabbitConnectionFactory,
            @Qualifier("transactionManager")
            PlatformTransactionManager dbTransactionManager) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(rabbitConnectionFactory);

        // DB manager: JdbcTransactionManager / DataSourceTransactionManager
        // or JpaTransactionManager, depending on the application's persistence layer.
        factory.setTransactionManager(dbTransactionManager);

        // Allow the AMQP channel to participate in transaction synchronization.
        factory.setChannelTransacted(true);

        // Container handles ack/nack automatically; do not call basicAck manually in the listener.
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setPrefetchCount(10);
        factory.setConcurrentConsumers(2);

        // For demo only: errors after rollback will be rejected without requeue;
        // a queue with a DLX will route the message to the DLQ.
        factory.setDefaultRequeueRejected(false);
        return factory;
    }
}
```

In this JDBC example, assume Spring Boot created a DB `PlatformTransactionManager` named `transactionManager` (typical when there is only one transaction manager). If the application has multiple managers, provide explicit names/`@Qualifier`s and ensure both the container and the service select **the same DB manager**. Do not inject `RabbitTransactionManager` here expecting it to manage PostgreSQL.

`AcknowledgeMode.AUTO` means **the Spring AMQP container automatically decides to ack when the listener succeeds and reject when it fails**; it is not synonymous with RabbitMQ `autoAck=true`. Spring AMQP's `NONE` mode corresponds to broker auto-ack and is incompatible with `channelTransacted=true`.

## 5. `@Transactional` Service and Listener

### 5.1. Idempotent DB Operations

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {
    private final JdbcTemplate jdbc;

    public OrderService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional(transactionManager = "transactionManager")
    public void confirmOrder(String eventId, String orderId) {
        // PostgreSQL: if the same event_id has already committed -> skip reprocessing.
        int inserted = jdbc.update("""
                INSERT INTO processed_messages(event_id, order_id)
                VALUES (?, ?)
                ON CONFLICT (event_id) DO NOTHING
                """, eventId, orderId);

        if (inserted == 0) {
            return; // Duplicate of an event already processed successfully.
        }

        int changed = jdbc.update("""
                UPDATE orders
                   SET state = 'CONFIRMED'
                 WHERE order_id = ?
                   AND state = 'NEW'
                """, orderId);

        if (changed != 1) {
            // RuntimeException rolls back the INSERT into processed_messages as well.
            throw new IllegalStateException(
                    "Cannot transition order state: " + orderId);
        }
    }
}
```

The key point: `INSERT processed_messages` and `UPDATE orders` run in **the same transaction**. If `UPDATE` fails, `INSERT` also rolls back; the message is not marked "processed" on the next delivery attempt.

The example uses **PostgreSQL**-specific `ON CONFLICT` syntax. For MySQL, SQL Server, or JPA, substitute the corresponding idempotent insert mechanism and enforce the unique constraint at the **database level**, rather than performing a `SELECT` followed by `INSERT` (which has a race condition).

### 5.2. Listener Calling the Service Through a Spring Proxy

```java
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderCreatedListener {
    private final OrderService orderService;

    public OrderCreatedListener(OrderService orderService) {
        this.orderService = orderService;
    }

    @RabbitListener(
        queues = "orders.created.q",
        containerFactory = "dbRabbitListenerContainerFactory"
    )
    public void onMessage(String payload) {
        // Demo format: eventId|orderId. Production should use JSON/Avro
        // with an explicit schema, version, and message converter.
        String[] parts = payload.split("\\|", -1);
        if (parts.length != 2 || parts[0].isBlank() || parts[1].isBlank()) {
            throw new AmqpRejectAndDontRequeueException(
                    "Invalid payload: " + payload);
        }

        orderService.confirmOrder(parts[0], parts[1]);
    }
}
```

In this setup, the container opens a DB transaction for receiving/processing the message, and `OrderService.confirmOrder` carries `@Transactional(REQUIRED)` so it **joins the active transaction**. When the service throws an exception, the listener does not swallow it; the container observes the failure and performs rollback/rejection per configuration.

Why keep `@Transactional` on the service if the container already has a DB transaction manager? Because the business method may be called from other entry points; the annotation protects SQL integrity and clarifies the service boundary. Still, **container configuration is required** to coordinate message processing outcomes with the AMQP channel transaction. These two responsibilities are related but distinct.

### 5.3. Sending Test Messages

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;

// RabbitTemplate is injected by Spring Boot into the service/test runner.
rabbitTemplate.convertAndSend(
        "", "orders.created.q", "EVT-0001|ORDER-1001");
```

Ensure a row `orders(order_id='ORDER-1001', state='NEW')` exists before sending. After processing:

```sql
SELECT order_id, state
FROM orders WHERE order_id = 'ORDER-1001';

SELECT event_id, order_id
FROM processed_messages WHERE event_id = 'EVT-0001';
```

Expected result: `ORDER-1001` transitions to `CONFIRMED` and `EVT-0001` is recorded exactly once. When re-sending **the same** `EVT-0001|ORDER-1001`, `INSERT ... ON CONFLICT DO NOTHING` returns 0, the method finishes normally, and the duplicate message is acked without repeating business logic.

## 6. What Happens on Success, SQL Errors, or Commit Failures?

### 6.1. Success

1. The broker delivers the message to the consumer; the message is in the **unacked** state.
2. The container opens an outer transaction using the DB transaction manager and uses an AMQP channel transaction.
3. The service writes `processed_messages` and updates `orders`.
4. The listener completes, and the DB commits successfully.
5. Spring AMQP completes the AMQP transaction via transaction synchronization; the broker records the ack.

This is the happy path. It **does not eliminate** the possibility of the application stopping between steps 4 and 5.

### 6.2. SQL Error During Processing

For example, send `EVT-0002|ORDER-NOT-FOUND`. The method inserts the marker, updates 0 rows, and throws `IllegalStateException`. With the example configuration:

- The DB transaction rolls back both operations: the `EVT-0002` marker is **not** saved.
- The RabbitMQ channel transaction rolls back; Spring AMQP rejects the message after rollback.
- Because `defaultRequeueRejected(false)` is set, the broker dead-letters the message into `orders.failed.q` if the DLX/binding is valid.

If changed to `defaultRequeueRejected(true)` (the default), the failing message may be requeued and redelivered, leading to an **infinite error loop**. Production systems should classify transient errors and use bounded retries, backoff, and DLQs.

### 6.3. Database Commit Succeeds but RabbitMQ Commit Fails

This is the critical failure window of **Best Efforts 1 Phase Commit**:

```text
PostgreSQL COMMIT  -->  [process crashes / RabbitMQ network drops]
                                     |
                          broker has not recorded the ack
                                     |
                           message may be redelivered
                                     |
                 idempotency key prevents duplicate processing
```

Spring cannot roll back a DB transaction that has **already committed** just because the subsequent RabbitMQ commit fails. Therefore:

- Never promise end-to-end "exactly once" merely because you use `@Transactional` and `channelTransacted=true`.
- Assume **at-least-once delivery/processing attempts** and design **idempotent** consumers.
- Monitor post-commit RabbitMQ transaction failures; Spring AMQP documentation describes `ConnectionFactoryUtils.enableAfterCompletionFailureCapture(true)` and `ConnectionUtils.checkAfterCompletion()` to retrieve after-completion failures on the same thread in supported versions. This capture mechanism **does not make commits atomic**.

## 7. Common Misuses

### 7.1. Putting `@Transactional` Only on the Listener and Assuming It Is "Safe Enough"

```java
// Illustration only: the DB transaction may work, but this configuration
// does not guarantee that the RabbitMQ channel transaction is synchronized.
@RabbitListener(queues = "orders.created.q")
@Transactional
public void onMessage(String payload) {
    orderService.confirmOrder("EVT-0003", "ORDER-1002");
}
```

With the right DB transaction manager, the annotation can open a DB transaction around the listener method through the proxy. However, **it does not substitute for configuring transactions on the listener container and AMQP channel**. When fuller coordination is needed, explicitly specify a `containerFactory` with `setTransactionManager(...)` and `setChannelTransacted(true)` as in section 4.

### 7.2. Swallowing Exceptions and Causing Unintended Commits

```java
// WRONG: business error is swallowed; the listener appears to finish successfully.
@RabbitListener(queues = "orders.created.q")
public void incorrect(String payload) {
    try {
        orderService.confirmOrder("EVT-X", "ORDER-UNKNOWN");
    } catch (Exception ex) {
        log.warn("Error occurred, continuing", ex);
    }
}
```

The snippet above is an **anti-pattern**; do not register it alongside the main listener. If an exception is caught and not rethrown, the container may ack the message. If the service opened its own transaction and rolled back while the listener returned normally, the message can still be lost from the queue without achieving the desired business outcome.

For errors that require rollback, let the exception propagate to the transaction interceptor/container or explicitly mark rollback-only when intentional. **Logging does not replace signaling failure to the transaction manager.**

### 7.3. Calling a `@Transactional` Method Within the Same Bean

```java
@Component
public class WrongListener {

    @RabbitListener(queues = "orders.created.q")
    public void onMessage(String payload) {
        this.updateDatabase(); // Internal call, bypassing the transactional proxy.
    }

    @Transactional
    public void updateDatabase() {
        // No guarantee the annotation creates a new transaction as expected.
    }
}
```

This is also an anti-pattern; when running the lab, **keep only one listener consuming the queue** to observe behavior clearly. The recommended approach is for the listener to inject a separate `@Service` and invoke a public method through the Spring proxy.

### 7.4. Failing to Synchronize Transactions When Switching Threads

```java
// WRONG for the synchronous transaction handling goal here:
@RabbitListener(queues = "orders.created.q")
public void fireAndForget(String payload) {
    CompletableFuture.runAsync(() -> orderService.confirmOrder("EVT-X", "ORDER-X"));
    // Listener returns before the DB operation finishes.
}
```

The container may ack before the background task completes. A DB transaction will bind to the task's thread if the service is invoked through a proxy on the new thread, yet **the earlier listener/container transaction does not automatically wait for the task**. Likewise, a listener returning `Mono` or `CompletableFuture` using async return support requires its own asynchronous ack model; do not assume it combines directly into this synchronous transaction example.

### 7.5. Confusing `RabbitTransactionManager` with a DB Transaction Manager

`RabbitTransactionManager` only manages RabbitMQ transactions with a Rabbit `ConnectionFactory`. It **does not** commit/roll back PostgreSQL or replace `JpaTransactionManager`. Using the wrong manager can leave part of the business logic running outside the intended transaction. When multiple managers exist, name them explicitly and choose via `@Qualifier`/`transactionManager` in annotations.

### 7.6. Wrapping Slow I/O Inside a DB Transaction

Making external HTTP calls while holding a DB transaction open increases lock contention, connection occupancy, and ack latency. For complex HTTP/DB steps, consider splitting business boundaries, Sagas, outbox, or compensating actions; do not hold SQL transactions open indefinitely waiting on another system.

## 8. When Processing a Message Also Needs to Publish a New Message

Suppose after updating `orders`, the system must emit an `OrderConfirmed` event to another service.

```java
@Transactional
public void confirmAndPublish(String eventId, String orderId) {
    // 1. Update order in the DB.
    orderService.confirmOrder(eventId, orderId);

    // 2. Publish the new event.
    rabbitTemplate.convertAndSend("orders.events", "orders.confirmed", orderId);
}
```

The method above **does not automatically guarantee** that the DB commit and RabbitMQ publish always succeed together. Configuring `channelTransacted=true` for Spring AMQP operations within an active transaction lets them join the RabbitMQ transaction synchronized with the DB, yet this remains **Best Efforts 1 Phase Commit**. If a failure happens after the DB commit, the event might fail to publish.

For workflows that must avoid losing events, a common solution is the **Transactional Outbox**:

1. Within **a single DB transaction**, update the business table **and** insert a record into the `outbox_events` table.
2. Only after DB commit, a separate publisher reads unsent outbox rows and publishes them to RabbitMQ.
3. Use **publisher confirms**, retries, and outbox status to know the broker accepted the message; for critical routing, also verify publisher returns/routing.
4. The publisher can send duplicates after a failure between broker confirm and updating outbox status, so consumers still need idempotency.

```mermaid
flowchart LR
    C["@RabbitListener"] --> TX["DB transaction"]
    TX --> O["orders"]
    TX --> OB["outbox_events"]
    OB --> P["Outbox publisher"]
    P -->|"confirm / retry"| R["RabbitMQ exchange"]
    R --> D["Downstream consumer<br/>idempotent"]
```

**An outbox does not make RabbitMQ and the database share an XA transaction**; it turns the intent to send a message into durable data inside the DB transaction and enables controlled redelivery.

## 9. Error Classification, Retries, and DLQ

| Case | DB Action | Messaging Action to Consider |
| --- | --- | --- |
| Processing succeeds | Commit. | Ack. |
| Duplicate `event_id` already processed received | Do not write duplicates; return normally. | Ack to discard the duplicate. |
| Invalid payload schema/missing fields | No updates; roll back if started. | Reject without requeue → configured DLQ. |
| Transient DB timeout/connection loss | Rollback. | Retry **with limits and backoff**, then DLQ if exhausted. |
| Invalid business constraint | Rollback. | Classify as permanent error, route to DLQ for investigation. |
| DB committed, but broker ack failed | DB retains committed data. | May redeliver; idempotency allows returning success on retry. |

Spring AMQP defaults to `defaultRequeueRejected=true`. In this **demo**, we set `false` so errors go straight to the DLQ; in production, use stateful retry interceptors, recoverers, TTL retry queues, and DLXs to bound attempts. Never handle transient errors with an infinite requeue loop.

When a consumer rejects a message and the queue has no DLX or the DLX route does not match, the message may be **discarded**. To rely on a DLQ, monitor exchanges, bindings, routing keys, permissions, and message counts entering `orders.failed.q`.

To avoid confusing with DB transactions: RabbitMQ **ack** for a delivery and **publisher confirm** for a sent message are **two different mechanisms**. A RabbitMQ channel transaction (`tx.select`/`tx.commit`) also differs from publisher confirm mode; they cannot be enabled simultaneously on the same channel.

## 10. Integration Testing and Operational Observability

### Test Cases to Cover

1. **Happy path:** seed `ORDER-1001=NEW`, send `EVT-0001|ORDER-1001`; DB shows state `CONFIRMED` and marker `EVT-0001`, and the message leaves the primary queue.
2. **Redelivery:** re-send the same `EVT-0001|ORDER-1001`; no additional DB side effects occur, and the message is acked.
3. **DB rollback:** send `EVT-0002|ORDER-NOT-FOUND`; no `EVT-0002` marker remains, and the message moves to the DLQ under demo settings.
4. **Malformed payload:** send `INVALID`; the listener throws `AmqpRejectAndDontRequeueException`, no DB update occurs, and the message enters the DLQ.
5. **RabbitMQ disconnect after DB commit:** test in an integration environment supporting fault injection. The message may be redelivered; verify idempotent logic works.
6. **Transient DB failure:** simulate DB unavailability and confirm the retry/DLQ policy behaves as expected without creating an infinite loop.

### Inspecting via SQL and RabbitMQ

```sql
SELECT * FROM orders ORDER BY order_id;
SELECT * FROM processed_messages ORDER BY event_id;
```

```bash
rabbitmqctl list_queues -p / name messages_ready messages_unacknowledged
```

In the RabbitMQ Management UI, inspect `orders.created.q` and `orders.failed.q`, ready/unacked counts, ack/nack rates, redeliveries, and `x-death` headers on messages in the DLQ. At the same time, monitor DB transaction rollback metrics, connection pools, transaction durations, and post-completion commit error logs.

**Signals to investigate:** sustained growth in `messages_unacknowledged`, DB locks or connection pools hitting limits, messages repeatedly looping back, a growing DLQ, or events marked processed in the DB whose corresponding downstream events never appeared.

## 11. Self-Check Questions

**Question 1.** A `@Transactional` service updates PostgreSQL successfully, but the process crashes before RabbitMQ records the ack. Can the message be redelivered? Why?

**Question 2.** Does setting `factory.setTransactionManager(dbManager)` while omitting `factory.setChannelTransacted(true)` synchronize RabbitMQ transactions with the DB as in the example?

**Question 3.** Why is using `RabbitTransactionManager` alone insufficient to roll back SQL?

**Question 4.** If a listener catches an exception from the service and only logs it, can the broker treat the message as successfully processed?

**Question 5.** When needing to update a DB and also emit a RabbitMQ event with high reliability, which pattern should be considered, and why do consumers still need idempotency?

**Suggested answers:** (1) Yes; the DB commit and broker ack are not a single atomic commit. (2) No; a transacted channel is required to synchronize the AMQP transaction with the outer transaction. (3) That manager manages the RabbitMQ channel, not JDBC/JPA. (4) Yes; if the listener returns normally, the container may ack. (5) Transactional Outbox; when the publisher retries after sending but before updating the outbox status, duplicates can still occur.

## 12. Conclusion

`@Transactional` ensures database operations in Spring commit or roll back at the proper boundary. When a Spring AMQP consumer must also control ack/requeue behavior, configure and understand the listener container: `AcknowledgeMode.AUTO`, a **DB `PlatformTransactionManager`**, and `channelTransacted=true` when coordinating an AMQP transaction with a DB transaction. This coordination is **Best Efforts 1 Phase Commit**; it handles common failures well but **does not guarantee exactly-once across RabbitMQ and the DB**.

Reliable systems additionally need **unique event IDs, idempotent consumers, bounded retries, DLQs, metric observability**, and a **Transactional Outbox** when emitting events after DB writes.

## References

- [Spring AMQP — Transactions](https://docs.spring.io/spring-amqp/reference/amqp/transactions.html): `channelTransacted`, external transaction manager, best-efforts one-phase commit, commit failures, and rollback/requeue.
- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): `acknowledgeMode`, `transactionManager`, `defaultRequeueRejected`, and container properties.
- [Spring AMQP — Resilience: Recovering from Errors and Broker Failures](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): handling rejects, retries, and dead-lettering.
- [Spring Framework — Using `@Transactional`](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html): proxies, propagation, and rollback rules.
- [Spring Framework — Understanding Declarative Transaction Implementation](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/tx-decl-explained.html): thread-bound transactions and reactive transactions.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): requeue, idempotent consumers, publish confirmations, and transaction mechanism limits.
