# Synchronizing Database and AMQP Transactions with Best-Efforts One-Phase Commit

> **Chapter:** Transactions  
> **Module:** SPRING_AMQP — integrating RabbitMQ with Spring AMQP via `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings; understanding delivery acknowledgments, retries, dead-lettering, transactions, and observability to build reliable asynchronous processing.
>
> **Core topic:** Coordinating database transactions with AMQP channel transactions using Spring AMQP's **best-efforts one-phase commit (BE1PC)** mechanism, understanding data consistency limits, and choosing appropriate recovery solutions.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish between a database transaction, an AMQP channel transaction, Spring transaction synchronization, and XA/two-phase commit.
2. Configure `RabbitTemplate.channelTransacted=true` and `@Transactional` with a database transaction manager to use BE1PC when publishing.
3. Configure `@RabbitListener`, the listener container, and the transaction manager to update a database and then acknowledge messages in a controlled manner.
4. Analyze failure windows, especially when the database has committed but the RabbitMQ commit fails or yields an indeterminate outcome.
5. Use idempotency, retries, DLQs, auditing, and fault-injection testing to mitigate the impact of lost messages or duplicate deliveries.
6. Compare BE1PC with transactional outbox/inbox patterns to choose the right solution for critical business flows.

### Running Context

An order service writes an `Order` to PostgreSQL and emits an `OrderCreated` event to RabbitMQ for reporting and inventory services to process. These two actions must stay aligned: an event should not be emitted for an order that rolled back, nor should an order be saved while dropping the event.

If code executes `INSERT orders` followed by `rabbitTemplate.convertAndSend(...)` without coordination, the database may roll back while the message has already gone to the broker. BE1PC helps coordinate many common rollback cases. However, **it does not create an atomic distributed transaction**: once one system has committed, the other can still fail.

## 2. Understanding the Transactions Before Configuring

| Mechanism | What Does It Control? | Example | Limitations |
|---|---|---|---|
| Database transaction | Operations on a database managed by a transaction manager | `@Transactional` with `DataSourceTransactionManager` | Does not automatically roll back or commit RabbitMQ. |
| AMQP channel transaction | Publish/ack commands on a transacted AMQP channel | `tx.select`, `tx.commit`, `tx.rollback` | Does not cover JDBC operations. |
| Spring transaction synchronization | Allows a resource to participate in an active Spring transaction lifecycle | `RabbitTemplate` with `channelTransacted=true` inside a DB transaction | Coordinates commits on a best-effort basis, not an atomic commit. |
| Distributed/XA two-phase commit | Coordinates prepare then commit across multiple XA-capable resources | XA coordinator and XA-capable resource managers | RabbitMQ AMQP 0.9.1 does not provide XA like an XA-capable database. |

### 2.1. What Does "Best-Efforts One-Phase Commit" Mean?

**One-phase** here means there is no distributed prepare phase where all resources simultaneously promise they are ready to commit. Instead, each resource is asked to commit locally. **Best-efforts** means the framework tries to coordinate commit/rollback and report failures; however, it cannot undo a transaction that has already committed on another resource.

In Spring AMQP, when `RabbitTemplate` uses a transactional channel and an outer Spring transaction (e.g., JDBC) is active, the AMQP transaction participates via synchronization with the primary transaction. The standard coordination flow **commits the database first, then commits AMQP during transaction completion**.

This creates a brief but critical window:

```text
DB COMMIT succeeds    --->  [failure window]  --->  AMQP COMMIT
                                                        ^
                    if connection drops here, DB cannot automatically roll back
```

Therefore, BE1PC suits systems that understand and accept this residual risk and have reconciliation or compensation mechanisms. It does not mean **exactly-once**, **atomic DB + RabbitMQ**, or **message loss is impossible**.

### 2.2. Two Flow Types to Evaluate Separately

**Outbound:** The service writes to the DB and then publishes a message. The risk point is **the DB has the data, while the event is missing or the publish outcome is uncertain**.

**Inbound:** A Rabbit listener receives a message and writes to the DB. The risk point is **the DB has committed, while the AMQP ack fails**, causing RabbitMQ to potentially redeliver and apply the business logic twice if the consumer is not idempotent.

Both cases share the same transaction synchronization mindset, yet their recovery patterns differ: outbound typically needs an outbox, while inbound typically needs an inbox/deduplication.

## 3. Execution Path When Publishing Inside a DB Transaction

```mermaid
sequenceDiagram
    participant U as Client
    participant S as Service @Transactional
    participant DB as Database
    participant T as RabbitTemplate
    participant MQ as RabbitMQ
    U->>S: createOrder(command)
    S->>DB: BEGIN transaction
    S->>DB: INSERT orders
    S->>T: convertAndSend(OrderCreated)
    T->>MQ: tx.select + basic.publish
    Note over MQ: Publish is inside AMQP transaction
    S->>DB: COMMIT DB
    DB-->>S: DB committed
    S->>MQ: tx.commit (transaction synchronization)
    MQ-->>S: Commit success or failure/unknown
```

If the service throws an unchecked exception before DB commit, Spring rolls back the DB transaction and requests rollback of the participating AMQP transaction. Conversely, if the DB commit succeeds and an error occurs during AMQP commit, the database can no longer be rolled back via `@Transactional` alone.

| Case | DB | AMQP | Remarks |
|---|---|---|---|
| Validation error before writing/publishing | Unchanged | Not published | No state divergence. |
| Runtime exception before DB commit | Rolled back | Requested to roll back with the transaction | Coordinated rollback in normal cases. |
| DB commit fails | Not committed or must reconcile DB state | Requested to roll back | Investigate error source and actual state if connection dropped. |
| DB commit succeeds, AMQP commit succeeds | Committed | Committed | Still verify routing and consumer-side success. |
| DB commit succeeds, AMQP commit fails | **Committed** | May not be committed | The BE1PC inconsistency window. |
| DB commit succeeds, AMQP commit reply is lost | **Committed** | **Unknown** | Republishing may create duplicates if the broker already committed. |

**Important:** `RabbitTemplate.convertAndSend()` returning normally **does not mean the AMQP transaction has committed**. AMQP commit happens during transaction completion; failures at that point may be recorded via transaction synchronization/after-completion depending on version and configuration. Do not treat an HTTP 200 or `convertAndSend` returning without an exception as proof that the event reached the target queue.

### AMQP Transactions vs. Publisher Confirms

RabbitMQ supports both channel transactions (`tx.select/commit/rollback`) and publisher confirms (`confirm.select`), yet **you cannot use both modes simultaneously on the same channel**. A transaction commit confirms the transactional command at the broker; neither does it guarantee the message is routed to the desired queue if the exchange/binding/routing key is wrong.

Publisher confirms, mandatory returns, consumer acknowledgments, and DLQs answer different questions:

- **Publisher confirm:** whether the broker processed the publish at the broker level; does not mean a consumer finished processing.
- **Mandatory return:** whether a publish failed to route to any queue; must be correlated with confirms in confirm-based publishing.
- **Consumer ack:** the consumer acknowledged the delivery after fulfilling its responsibility.
- **DLQ:** where rejected/expired or otherwise dead-lettered messages are kept; does not prevent duplicate deliveries by itself.

With BE1PC, treat AMQP transactions as the mechanism of that flow; with an outbox, a dedicated publisher typically chooses publisher confirms for per-event tracking and throughput.

## 4. Spring AMQP Settings That Govern BE1PC

### 4.1. `channelTransacted` on RabbitTemplate

By default, `RabbitTemplate` does not use an AMQP transactional channel. If you only have `@Transactional` for JDBC, RabbitMQ may still accept publishes independently of the database.

When calling `template.setChannelTransacted(true)`:

1. Operations on the template use an AMQP channel transaction.
2. If an outer Spring transaction is active in the same thread/context, the AMQP transaction is registered to synchronize with that transaction's lifecycle.
3. If there is no outer transaction, the AMQP transaction remains merely a **local AMQP transaction** for that operation; it does not create a database transaction.

### 4.2. The Primary Transaction Manager Must Be the Database's

`@Transactional` must actually pass through a Spring proxy and use the database's `PlatformTransactionManager`. Common misconfigurations include:

- Placing `@Transactional` on a method called internally on the same object (**self-invocation**), bypassing the transaction advice.
- Injecting the wrong `RabbitTemplate` without channel transactions enabled.
- Running the publish inside `@Async`/an executor/another thread expecting it to see the caller thread's JDBC transaction.
- Catching an exception, logging it, and returning normally, causing the database transaction to commit.
- Assuming all checked exceptions trigger rollback automatically; by default Spring rolls back primarily for unchecked exceptions, whereas checked exceptions require `rollbackFor` rules if desired.

`RabbitTransactionManager` is a local transaction manager for RabbitMQ and **cannot replace** a JDBC transaction manager to provide atomic DB + RabbitMQ. Using it alone does not synchronize SQL into a DB transaction.

## 5. Spring Boot 3.x Example: Saving an Order and Emitting an Event

This example uses Java 17+, Spring Boot 3.x, compatible Spring AMQP 3.x, and PostgreSQL. Each class snippet belongs in its respective Java file within an application. Adjust packages/imports, connection settings, and migrations for your project.

### 5.1. Dependencies and Configuration

```xml
<!-- pom.xml — versions managed by Spring Boot dependency management -->
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-amqp</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-jdbc</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-json</artifactId>
    </dependency>
    <dependency>
        <groupId>org.postgresql</groupId>
        <artifactId>postgresql</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
```

```yaml
# application.yml — development environment example
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/shopdb
    username: shop_app
    password: "<db-password-from-secret-store>"
  rabbitmq:
    host: localhost
    port: 5672
    username: shop_app
    password: "<rabbit-password-from-secret-store>"
```

The example assumes the database, RabbitMQ, and accounts are already provisioned. Never hardcode real passwords into a repository; use a secret manager or environment variables in deployed projects.

### 5.2. Data Schema

```sql
CREATE TABLE orders (
    order_id VARCHAR(64) PRIMARY KEY,
    state VARCHAR(32) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE processed_events (
    consumer_name VARCHAR(80) NOT NULL,
    event_id VARCHAR(128) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE order_read_model (
    order_id VARCHAR(64) PRIMARY KEY,
    state VARCHAR(32) NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

`orders` models the producer's database; `processed_events` and `order_read_model` model the consumer's database. A single application can share one database for testing; in real microservices they are typically separated.

### 5.3. Topology: Exchange, Queue, Bindings, and DLQ

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

final class OrderAmqp {
    static final String EXCHANGE = "orders.events.x";
    static final String QUEUE = "orders.created.q";
    static final String ROUTING_KEY = "order.created";
    static final String DEAD_EXCHANGE = "orders.dead.x";
    static final String DEAD_QUEUE = "orders.created.dlq";
    static final String DEAD_KEY = "created.failed";
    private OrderAmqp() {}
}

@Configuration
class OrderTopology {
    @Bean
    Declarables orderBindings() {
        DirectExchange work = new DirectExchange(
            OrderAmqp.EXCHANGE, true, false
        );
        DirectExchange dead = new DirectExchange(
            OrderAmqp.DEAD_EXCHANGE, true, false
        );
        Queue workQueue = QueueBuilder.durable(OrderAmqp.QUEUE)
            .deadLetterExchange(OrderAmqp.DEAD_EXCHANGE)
            .deadLetterRoutingKey(OrderAmqp.DEAD_KEY)
            .build();
        Queue deadQueue = QueueBuilder.durable(OrderAmqp.DEAD_QUEUE).build();

        return new Declarables(
            work,
            dead,
            workQueue,
            deadQueue,
            BindingBuilder.bind(workQueue)
                .to(work).with(OrderAmqp.ROUTING_KEY),
            BindingBuilder.bind(deadQueue)
                .to(dead).with(OrderAmqp.DEAD_KEY)
        );
    }
}
```

In production, DLXs can be managed via a **RabbitMQ policy** so they can be changed easily without redeclaring queues that hold data. Declaring a DLX is not enough; verify the exchange, routing key, and binding to the dead queue.

### 5.4. DB Transaction Manager and RabbitTemplate with a Transactional Channel

```java
import javax.sql.DataSource;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.annotation.EnableTransactionManagement;

@Configuration
@EnableTransactionManagement
class TransactionConfig {
    @Bean("dbTransactionManager")
    PlatformTransactionManager dbTransactionManager(DataSource source) {
        return new DataSourceTransactionManager(source);
    }

    @Bean("transactionalRabbitTemplate")
    RabbitTemplate transactionalRabbitTemplate(ConnectionFactory factory) {
        RabbitTemplate template = new RabbitTemplate(factory);
        template.setChannelTransacted(true);
        return template;
    }
}
```

In a Boot application, an auto-configured transaction manager may already exist. The snippet above uses explicit names for the lesson; real projects should check to avoid creating overlapping managers. `RabbitTemplate` is given a distinct bean name to ensure the service uses the transactional template rather than accidentally injecting the default template.

### 5.5. Service That Both INSERTs and Publishes

```java
// OrderCreated.java
public record OrderCreated(String eventId, String orderId) {}
```

```java
// OrderCommandService.java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.UUID;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderCommandService {
    private final JdbcTemplate jdbc;
    private final RabbitTemplate rabbit;
    private final ObjectMapper mapper;

    public OrderCommandService(
        JdbcTemplate jdbc,
        @Qualifier("transactionalRabbitTemplate") RabbitTemplate rabbit,
        ObjectMapper mapper
    ) {
        this.jdbc = jdbc;
        this.rabbit = rabbit;
        this.mapper = mapper;
    }

    @Transactional(transactionManager = "dbTransactionManager")
    public void createOrder(String orderId) {
        String eventId = UUID.randomUUID().toString();
        jdbc.update(
            "INSERT INTO orders(order_id, state) VALUES (?, ?)",
            orderId, "CREATED"
        );

        String body;
        try {
            body = mapper.writeValueAsString(new OrderCreated(eventId, orderId));
        } catch (JsonProcessingException ex) {
            throw new IllegalStateException("Cannot serialize event", ex);
        }

        rabbit.convertAndSend(
            OrderAmqp.EXCHANGE,
            OrderAmqp.ROUTING_KEY,
            body,
            message -> {
                MessageProperties props = message.getMessageProperties();
                props.setContentType(MessageProperties.CONTENT_TYPE_JSON);
                props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                props.setMessageId(eventId);
                props.setHeader("event-id", eventId);
                return message;
            }
        );
    }
}
```

In the example:

1. Spring opens a JDBC transaction when `createOrder()` is called through the service proxy.
2. `jdbc.update(...)` participates in the JDBC transaction.
3. `RabbitTemplate` has `channelTransacted=true`, so the publish joins an AMQP transaction synchronized with the active Spring transaction lifecycle.
4. If the service fails before commit, Spring rolls back JDBC and requests AMQP rollback.
5. Only after the method finishes and the JDBC commit succeeds does Spring proceed to complete the AMQP transaction. **If this final step fails, the record already committed in the DB cannot be automatically deleted**.

The illustrative `eventId` is freshly generated for each `createOrder` call. In practice, if an API client retries the same operation, a stable business idempotency key is required to avoid generating new events or duplicate orders. `MessageDeliveryMode.PERSISTENT` combined with a durable queue helps message durability, but does not replace publisher confirms, route verification, or recovery design.

## 6. Consumer: Updating the Database and Acknowledging Delivery

The receiving `@RabbitListener` must handle cases where RabbitMQ redelivers due to a lost ack. Spring AMQP allows the container to use a database transaction manager, an AMQP transacted channel, and container-managed automatic acknowledgment.

### 6.1. Transactional Container Factory

```java
import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
@EnableRabbit
class ListenerTransactionConfig {
    @Bean("dbRabbitListenerContainerFactory")
    SimpleRabbitListenerContainerFactory listenerFactory(
        ConnectionFactory connectionFactory,
        @Qualifier("dbTransactionManager")
        PlatformTransactionManager dbTransactionManager
    ) {
        SimpleRabbitListenerContainerFactory factory =
            new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setChannelTransacted(true);
        factory.setTransactionManager(dbTransactionManager);
        factory.setDefaultRequeueRejected(false);
        factory.setConcurrentConsumers(1);
        factory.setPrefetchCount(5);
        return factory;
    }
}
```

The container wraps the listener in a DB transaction and manages the delivery's AMQP transaction. The example uses container-controlled automatic acknowledgment; **do not manually call `basicAck` or `basicNack` inside this listener**. Setting `defaultRequeueRejected(false)` avoids tight requeue loops for failing messages; the broker needs a valid DLX/binding to dead-letter instead of dropping data. Production should apply bounded retries/backoff for transient errors before routing to the DLQ.

### 6.2. Idempotent Consumer Using an Event Key

```java
// OrderProjectionService.java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderProjectionService {
    private final JdbcTemplate jdbc;

    public OrderProjectionService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional(transactionManager = "dbTransactionManager")
    public void apply(OrderCreated event) {
        int inserted = jdbc.update(
            """
            INSERT INTO processed_events(consumer_name, event_id)
            VALUES (?, ?)
            ON CONFLICT DO NOTHING
            """,
            "order-read-model", event.eventId()
        );

        if (inserted == 0) {
            return; // eventId already recorded: skip duplicate side effect.
        }

        jdbc.update(
            """
            INSERT INTO order_read_model(order_id, state)
            VALUES (?, ?)
            ON CONFLICT (order_id)
            DO UPDATE SET state = EXCLUDED.state,
                          updated_at = CURRENT_TIMESTAMP
            """,
            event.orderId(), "CREATED"
        );
    }
}
```

```java
// OrderCreatedListener.java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.support.AmqpRejectAndDontRequeueException;
import org.springframework.stereotype.Component;

@Component
public class OrderCreatedListener {
    private final ObjectMapper mapper;
    private final OrderProjectionService projection;

    public OrderCreatedListener(
        ObjectMapper mapper,
        OrderProjectionService projection
    ) {
        this.mapper = mapper;
        this.projection = projection;
    }

    @RabbitListener(
        queues = OrderAmqp.QUEUE,
        containerFactory = "dbRabbitListenerContainerFactory"
    )
    public void onMessage(Message raw) {
        final OrderCreated event;
        try {
            event = mapper.readValue(raw.getBody(), OrderCreated.class);
        } catch (JsonProcessingException ex) {
            throw new AmqpRejectAndDontRequeueException(
                "Invalid OrderCreated payload", ex
            );
        }

        if (event.eventId() == null || event.eventId().isBlank()
            || event.orderId() == null || event.orderId().isBlank()) {
            throw new AmqpRejectAndDontRequeueException(
                "Missing required business key"
            );
        }

        projection.apply(event);
    }
}
```

When the listener runs within the container's transaction, `projection.apply()` (default propagation `REQUIRED`) joins the active database transaction. The row in `processed_events` and the change to `order_read_model` commit/roll back **together** in the same database transaction. If RabbitMQ does not receive the ack after database commit, the message may arrive again; on the second attempt, inserting the marker returns 0 rows and the consumer skips the already-applied side effect.

Do not use RabbitMQ's `deliveryTag` as a deduplication key: a delivery tag is only meaningful within the current channel. Use a business `eventId` that remains stable across redeliveries/replays. When side effects occur outside the database (email, payments, REST APIs), a unique key in your own database is not enough: the target side must support an idempotency key or a reconciliation process is needed.

### 6.3. Consumer Commit/Rollback Flow

```mermaid
sequenceDiagram
    participant MQ as RabbitMQ
    participant LC as Listener container
    participant DB as Database
    MQ->>LC: Deliver OrderCreated
    LC->>DB: BEGIN DB transaction
    LC->>LC: Decode + validation + projection.apply()
    alt Normal completion
        LC->>DB: COMMIT DB
        DB-->>LC: Committed
        LC->>MQ: AMQP commit/ack
        Note over LC,MQ: Ack fails -> redelivery may occur
    else Listener or DB fails
        LC->>DB: ROLLBACK DB
        LC->>MQ: AMQP rollback / reject per container policy
        Note over MQ: Requeue or dead-letter depending on error and configuration
    end
```

A consumer can still receive the same message multiple times. `channelTransacted=true` reduces divergence on normal paths, but **does not replace an idempotent consumer**.

## 7. Risks That BE1PC Cannot Eliminate

### 7.1. Failure Window After DB Commit

```text
T0  BEGIN DB
T1  INSERT orders
T2  basic.publish inside AMQP transaction
T3  COMMIT DB                -> SUCCESS
T4  RabbitMQ restart / TCP connection lost
T5  AMQP tx.commit          -> FAILED or UNKNOWN

Consequence: orders already has the row, yet the event may be missing or
        the broker may have received it without the producer knowing.
```

You cannot issue a new `ROLLBACK` to undo an already-completed DB transaction. A subsequent compensating update is a **separate business action** requiring rationale, auditing, and handling of related side effects.

When the AMQP result is **unknown**, resending "just to be safe" can create two messages if the broker actually committed the first time. Therefore, you need both a way to recreate missing events and duplicate protection at the consumer.

### 7.2. Unroutable Publishes

Even when an AMQP transaction commits successfully, if the exchange has no binding matching the routing key, the message may never reach the target queue. A successful commit is only partial evidence; verify topology, return handling (when using `mandatory` in a compatible architecture), queue metrics, and consumer-side auditing.

### 7.3. Ack Failure After DB Persists Effects

Suppose a consumer updates inventory and commits the DB, but the RabbitMQ connection drops before the ack. RabbitMQ may redeliver. If the consumer calls a payment charge API a second time, an idempotency marker in its own DB does not roll back the payment provider. You need an idempotency key accepted by the payment service, or outbox/inbox paired with business transaction state.

### 7.4. Transactions Do Not Automatically Propagate to Other Threads

Transaction synchronization with imperative transactions is normally bound to the active execution context. If `@Transactional` invokes `@Async`, an executor, a detached coroutine, or a callback arriving after the transaction finishes, the publish on the other thread may run only in a local AMQP transaction, **no longer attached to the original JDBC transaction**. Inspect the application's actual execution boundaries before concluding coordination succeeded.

### 7.5. Swallowing Exceptions Causes the Transaction to Still Commit

```java
// Pseudocode: anti-pattern example, not a standalone runnable class.
@Transactional(transactionManager = "dbTransactionManager")
public void dangerous() {
    try {
        writeDbAndPublish();
    } catch (Exception ex) {
        logger.warn("Order event failed", ex);
        // If returning normally, the transaction may commit!
    }
}
```

If an error requires rollback, rethrow an appropriate exception or mark the transaction rollback-only. Remember that checked exceptions may not trigger rollback by default; explicitly specify `rollbackFor` when appropriate. Even with proper handling, this rollback only applies to transactions that have **not yet committed**.

## 8. BE1PC vs. Transactional Outbox

When the business requirement is "if the DB committed, the intent to emit the event must be durably stored," the **transactional outbox** pattern is usually a better fit.

| Criterion | BE1PC | Transactional outbox |
|---|---|---|
| Initial complexity | Fewer components; leverages Spring transaction synchronization | Requires an outbox table, dispatcher, retries, and auditing |
| DB commit succeeds, RabbitMQ fails | Event may be lost or outcome unknown | Event remains in the outbox for re-sending |
| Duplicate messages after retry | Possible | Still possible if publish succeeds before marking SENT |
| Idempotent consumer | Mandatory to avoid duplicate side effects | Still mandatory |
| Publish mechanism | AMQP transaction | Separate publisher usually uses confirms + returns |
| When to choose | Residual risk is acceptable, with reconciliation/compensation | Need durable event-send intent and recovery after broker outages |

### 8.1. Outbox Workflow

```mermaid
sequenceDiagram
    participant S as Order service
    participant DB as Database
    participant O as Outbox publisher
    participant MQ as RabbitMQ
    participant C as Consumer
    S->>DB: BEGIN
    S->>DB: INSERT orders + INSERT outbox_events
    S->>DB: COMMIT
    Note over DB: Order and event intent are saved in the same transaction
    O->>DB: Fetch PENDING events
    O->>MQ: Publish(stable eventId)
    MQ-->>O: Confirm + check return
    O->>DB: Mark SENT
    MQ->>C: Deliver
    C->>C: Idempotency by eventId
    C-->>MQ: Ack after successful processing
```

```sql
CREATE TABLE outbox_events (
    event_id VARCHAR(128) PRIMARY KEY,
    aggregate_id VARCHAR(64) NOT NULL,
    event_type VARCHAR(80) NOT NULL,
    payload_json JSONB NOT NULL,
    state VARCHAR(16) NOT NULL DEFAULT 'PENDING',
    attempts INT NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    published_at TIMESTAMPTZ
);
```

Place `INSERT orders` and `INSERT outbox_events` **inside one DB transaction**. A dispatcher processes `PENDING` rows: publishing via `RabbitTemplate` using publisher confirms, checking returned messages when `mandatory` applies, and then marking `SENT`. If the broker is unavailable, the event stays in the table for backoff retries.

If the dispatcher crashes **after the broker accepted the publish but before updating SENT**, the dispatcher may resend that event. **Outbox provides at-least-once publishing, not end-to-end exactly-once**. Consumers still need idempotency.

When multiple dispatchers run concurrently, use claiming/leasing or appropriate row locking, such as PostgreSQL's `FOR UPDATE SKIP LOCKED`. Do not keep a JDBC transaction open too long waiting on the broker or consumers; consider timeouts, an internal dead-letter status, attempt limits, and auditing.

### 8.2. Consumer Inbox / Deduplication

1. Use a stable `eventId` across retries and redeliveries.
2. Insert the marker with a unique key in the same transaction as the DB changes.
3. If the marker already exists, skip already-applied side effects and allow the ack.
4. If the DB transaction rolls back, the marker also rolls back so the message can be processed again.
5. If there are HTTP/external side effects, require an idempotency key at the receiving system or independent reconciliation/compensation.

## 9. Retries, Dead-Lettering, and Observability

### 9.1. Handling Errors Differently by Root Cause

| Error | Suggested Action | Why |
|---|---|---|
| Payload missing required fields, malformed schema | Reject without requeue, route to DLQ | Infinite retries will not fix bad data. |
| Database timeout or transient RabbitMQ unavailability | Bounded retry + backoff | Gives the dependency time to recover and prevents retry storms. |
| Bug in application logic | Fix code and replay in a controlled way | Do not replay the entire DLQ before verifying the fix. |
| Side effect committed but ack lost | Rely on idempotency/inbox and reconciliation | Redelivery can occur after a successful commit. |
| DB committed but event not seen | Investigate; replay from outbox if present | No basis to blindly roll back DB or publish blindly. |

For consumer containers, `defaultRequeueRejected=false` reduces the risk of tight requeue loops. Proper DLX/bindings are required so failed messages have somewhere to land. Inspect `x-death` for dead-letter reasons, though `x-death.count` **is not the total number of consumer processing attempts**, especially when `requeue=true` is used or new messages are republished.

### 9.2. Signals to Observe

| Signal | Operational Decision |
|---|---|
| DB transaction failure/rollback | Distinguish validation errors, deadlocks, and connection timeouts. |
| RabbitMQ channel/transaction failure | Investigate cases where AMQP commit did not succeed. |
| New orders count vs. emitted/processed events count | Detect divergence between the DB and downstream systems. |
| Publisher returns/unroutable | Detect misconfigured exchanges/routing keys/bindings. |
| Consumer ack, nack, redelivery, unacked | Detect tight requeue loops, lost acks, and duplicate processing. |
| DLQ depth, message age, and dead-letter reason | Prioritize errors requiring intervention. |
| Overdue `PENDING` outbox rows, retry attempts | Dispatcher stalled or broker experiencing issues. |
| Duplicate events blocked | Proves the idempotency mechanism is working. |

Metric names in the table represent **signals to collect**; exact names depend on RabbitMQ Management/Prometheus, Micrometer, and application code. Do not put `eventId` or `orderId` as metric labels due to high cardinality; use traces and structured logs instead.

### 9.3. When Suspecting DB Committed Without the Message Arriving

1. Verify the DB record, transaction timestamp, and business ID.
2. Search for `eventId` in producer logs, broker route/queue metrics, and consumer audit logs; an empty queue right now does not prove the event was never received.
3. Check AMQP commit/connection errors and exchanges/bindings/routing keys around that timestamp.
4. If the outcome is unknown, reconcile with the receiving side before republishing.
5. Replay only approved events, keeping `eventId` stable and ensuring the consumer is idempotent.
6. If recurrence carries high impact, introduce an outbox to durably persist event emission intent.

## 10. Testing BE1PC with Fault Injection

Do not test only the happy path; what distinguishes BE1PC is behavior **before** and **after** the DB commit point.

| Scenario | How to Reproduce in Test Environment | What to Verify |
|---|---|---|
| Happy path | Call `createOrder` with a new order ID | DB row exists, event routes properly, and consumer updates read model. |
| Rollback before commit | Throw a runtime exception after `convertAndSend` before the method finishes | DB rolls back; AMQP transaction is also requested to roll back. |
| DB constraint violation | Send the same order ID and trigger a unique constraint error | No event is committed from the failed transaction. |
| Early broker unavailability | Stop the broker before calling the method | If publishing throws before DB commit, the DB transaction rolls back. |
| AMQP failure **after** DB commit | Fault injection at the AMQP commit callback/path | DB may have committed even though the event is missing/unknown; accurately reproduces the BE1PC window. |
| Listener processing error | Trigger an exception in the projection service | DB rolls back; delivery is handled per policy and DLQ. |
| Ack failure after DB commit | Close the channel after DB commit in a controlled test | Broker may redeliver; marker prevents duplicate side effects. |
| Unroutable publish | Wrong binding/routing key in test environment | AMQP commit alone does not prove the message reached a queue. |
| Publishing two copies with the same eventId | Send a duplicate business event | Consumer applies the change only once. |

### Testing Rollback Before Commit

In a test environment, temporarily place the following immediately after `rabbit.convertAndSend` in `createOrder`:

```java
if ("FAIL_BEFORE_COMMIT".equals(orderId)) {
    throw new IllegalStateException("Injected failure before DB commit");
}
```

When `@Transactional` is genuinely active and `RabbitTemplate` has `channelTransacted=true`, the database must roll back and the participating AMQP transaction must also roll back. Check both the DB and the target queue; do not rely solely on the stack trace.

**Do not use the test snippet above to claim you simulated the window where DB commits and then AMQP commit fails.** To verify that window, fault injection must occur *after DB commit / during AMQP commit*, when rolling back the DB transaction is no longer possible. If you cannot control that timing, honestly report that it has not been reproduced.

### Pre-Production Checklist

- Confirm the transaction manager in use actually manages the database being updated.
- Confirm the service is called through a Spring proxy and has an active transaction during publish.
- Confirm the injected `RabbitTemplate` bean has `channelTransacted` enabled.
- Confirm the listener container has the expected transaction manager, `channelTransacted`, and requeue policy.
- Test broker outages, database rollbacks, duplicate events, unroutable publishes, and consumer restarts.
- Have alerts, auditing, and a reconciliation plan for DB/event inconsistencies.

## 11. Capstone Exercise

Suppose `OrderCommandService` is running in production. Out of 10,000 orders, monitoring detects 8 orders without a corresponding event in the read model.

Design an action plan:

1. Distinguish events that were **not published**, **published with wrong routing**, **unprocessed by the consumer**, or **processed but missing audit** using `eventId`/business ID along with logs, queues, and DLQ.
2. Determine whether republishing would cause duplicate side effects. Design an idempotency marker on the consumer.
3. Verify `channelTransacted` configuration, transaction manager, exchange, and bindings; re-test errors before DB commit.
4. Propose a long-term fix: add an outbox table in the order creation transaction; have a dispatcher use publisher confirms and retries.
5. Design a dashboard tracking `PENDING` event age, publish failure rate, blocked duplicates, DLQ depth, and order/event count discrepancies.

**Self-check questions:**

- Why do two "synchronized" local transactions still not become an atomic distributed transaction?
- If `convertAndSend()` does not throw an error, can you be certain the event reached the target queue?
- If the DB finishes committing and then AMQP commit fails, can `@Transactional` roll the DB back?
- Does `RabbitTransactionManager` manage rolling back a JDBC database transaction?
- Why do both BE1PC and outbox require an idempotent consumer?
- How does losing an ack after consumer commit differ from losing a publish after producer commit?

## 12. Key Takeaways and References

In Spring AMQP, setting `RabbitTemplate.channelTransacted=true` and publishing within a Spring-managed database transaction allows coordinating JDBC and AMQP via **best-efforts one-phase commit**. For inbound `@RabbitListener` flows, a container configured with a database transaction manager and a transacted channel helps coordinate DB writes and delivery acknowledgments. These mechanisms support aligned rollbacks when errors happen before commit, **yet a failure window remains between two independent commits**.

To build reliable asynchronous systems, verify topology, build idempotency, provide retries/DLQs, and establish reconciliation capabilities. When you must guarantee that publish intent is never lost after a DB commit, a **transactional outbox** paired with an idempotent consumer is stronger than BE1PC alone.

**Official references:**

- Spring AMQP — Transactions: https://docs.spring.io/spring-amqp/reference/amqp/transactions.html
- Spring AMQP — Receiving Messages: https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages.html
- Spring Framework — Declarative Transaction Management: https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html
- RabbitMQ — Consumer Acknowledgements and Publisher Confirms: https://www.rabbitmq.com/docs/confirms
- RabbitMQ — Dead Letter Exchanges: https://www.rabbitmq.com/docs/dlx
