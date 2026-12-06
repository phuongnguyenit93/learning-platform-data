# Channel Transactions and Limitations When Combining with Database Transactions

## Learning Objectives

In asynchronous messaging systems using RabbitMQ, a business operation may both **write to a database** and **publish an event**, or **consume a message** and **update a database**. If one step succeeds while the other fails, the system can lose events, duplicate processing, or end up in an inconsistent state.

This lesson belongs to the **Reliability in Spring** chapter and covers the **AMQP 0-9-1 channel transaction** mechanism and how Spring AMQP synchronizes it with Spring transaction managers. After this lesson, you will be able to:

1. Explain `tx.select`, `tx.commit`, `tx.rollback`, and transaction scope on a RabbitMQ channel.
2. Use `RabbitTemplate.setChannelTransacted(true)` to publish inside an AMQP transaction.
3. Distinguish **`RabbitTransactionManager`** from database transaction managers.
4. Understand **Best Efforts One Phase Commit (BE1PC)** when combining Spring `@Transactional` with RabbitMQ.
5. Identify the gap where **the DB commits yet the RabbitMQ commit fails**, as well as redelivery possibilities on the consumer side.
6. Choose **transactional outbox + publisher confirms + idempotent consumer** when reliability between two independent systems is required.

> **Scope:** Spring AMQP over RabbitMQ **AMQP 0-9-1**. With Spring Boot 3.x and 4.0–4.1, use `spring-boot-starter-amqp`; from Spring Boot 4.2 onward, use `spring-boot-starter-rabbitmq` for the same protocol. Channel transactions in this lesson are not the transaction mechanisms of RabbitMQ Streams or AMQP 1.0.

## 1. Problem: A Business Operation Spanning Two Systems

Suppose Order Service performs:

1. Insert order `DH-1001` into the database.
2. Publish `OrderCreated:DH-1001` to exchange `orders.events`.
3. Billing Service receives the message and creates an invoice.

The business goal is that **whenever an order is persisted, its corresponding event can be published**, while never creating two invoices if the message is redelivered.

```mermaid
flowchart LR
    A["HTTP createOrder"] --> B["Order Service"]
    B --> C[("Order DB")]
    B --> D["RabbitTemplate"]
    D --> E[("RabbitMQ queue")]
    E --> F["Billing listener"]
    F --> G[("Billing DB")]
```

A **database transaction** controls only database transactions. A **RabbitMQ channel transaction** controls only AMQP operations on that channel. Both systems maintain independent logs, connections, commit instants, and recovery mechanisms. Sharing the word "transaction" does not automatically merge them into one atomic transaction.

| Scenario | Possible Outcome | Risk |
| --- | --- | --- |
| DB write succeeds, RabbitMQ never receives publish | Order exists with no event | Billing never learns about the new order |
| Publish succeeds, DB rolls back | Event may be consumed while Order does not exist | Processing invalid/non-existent data |
| DB commits first, AMQP commits afterward and fails | Order exists, event may be missing | Lost event or uncertain send state |
| Billing commits DB yet ACK is lost | Event is redelivered | Duplicate invoice created without idempotency |

Two approaches are commonly considered: **AMQP transactions synchronized with DB transactions** and **transactional outbox**. You must understand the exact limitations of each before choosing.

## 2. AMQP Transactions Operate at Channel Level

AMQP 0-9-1 defines three methods:

- `tx.select`: switches the **current channel** into transactional mode.
- `tx.commit`: asks the broker to commit the publishes/acknowledgements in that channel's transaction.
- `tx.rollback`: discards uncommitted operations on that channel per AMQP semantics.

After commit or rollback, the channel remains transactional and enters the next transaction; you do not call `tx.select` again for every message. Transactions **do not cover** creating/deleting exchanges, queues, bindings, or external database operations.

```mermaid
sequenceDiagram
    autonumber
    participant P as Java publisher
    participant C as AMQP channel
    participant R as RabbitMQ
    P->>C: tx.select
    C->>R: tx.select
    R-->>C: tx.select-ok
    P->>C: basic.publish(event A)
    P->>C: basic.publish(event B)
    P->>C: tx.commit
    C->>R: tx.commit
    R-->>C: tx.commit-ok
    Note over P,R: Broker accepted responsibility under AMQP tx semantics
```

Calling `tx.rollback` before commit cancels uncommitted publishes. For consumers, transactions apply to **ACK/reject**, not turning the act of **receiving a message** into something undoable like a SQL statement.

### Pure RabbitMQ Java Client Example

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;

public final class ChannelTransactionDemo {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            // Assumes the exchange was already declared on the broker.
            channel.txSelect();

            try {
                byte[] body = "OrderCreated:DH-1001"
                        .getBytes(StandardCharsets.UTF_8);

                channel.basicPublish(
                        "orders.events",
                        "orders.created",
                        null,
                        body);

                // Commit uncommitted operations in this channel's transaction.
                channel.txCommit();
                System.out.println("AMQP tx committed");
            }
            catch (Exception publishFailure) {
                // Rollback can fail if the channel already disconnected.
                try {
                    channel.txRollback();
                }
                catch (Exception rollbackFailure) {
                    publishFailure.addSuppressed(rollbackFailure);
                }
                throw publishFailure;
            }
        }
    }
}
```

This code illustrates transaction boundaries; production must add persistent message properties, exchange/queue/binding setup, unroutable detection, retries, latency bounds, and a durable event source. If `txCommit()` throws due to connection loss, **never assume** the broker did not commit: the outcome may be unknown. Calling rollback after an uncertain commit **does not guarantee retracting** effects that already occurred.

### Limitations of RabbitMQ Transactions

1. **Channel-scoped:** a transaction cannot group operations across multiple AMQP channels or connections.
2. **Not ACID like a database:** RabbitMQ docs describe transactions as closer to batching operations rather than general ACID.
3. **No cross-queue atomicity guarantee:** a publish routed to multiple queues may appear in only a subset if the broker crashes right at commit time. RabbitMQ also notes there is no absolute atomicity guarantee even for a single queue under certain failure modes.
4. **Does not cover topology:** creating/deleting queues, exchanges, or bindings lies outside AMQP transactions.
5. **Does not prevent redelivery:** ACKs may not be durably persisted under certain failure modes and consumers can still receive messages again.
6. **No XA with databases:** broker `tx.commit` does not participate in two-phase commit with PostgreSQL/MySQL merely via a Spring annotation.

See [RabbitMQ Broker Semantics](https://www.rabbitmq.com/docs/semantics) to distinguish broker guarantees from business atomicity requirements.

## 3. AMQP Transactions and Publisher Confirms Cannot Share One Channel

RabbitMQ's **transactional mode** (`tx.select`) and **publisher confirm mode** (`confirm.select`) are **mutually exclusive on the same channel**. Never call both `txSelect()` and `confirmSelect()` on one channel: the broker rejects the mode switch and can close the channel.

| Capability | AMQP Transaction | Publisher Confirms |
| --- | --- | --- |
| Enabled on channel | `tx.select` | `confirm.select` |
| Result mechanism | `tx.commit-ok` or commit error | `basic.ack` / `basic.nack` per publish |
| Rollback uncommitted publishes | Yes | No |
| Performance | High overhead, especially committing per message | Better suited for high publisher throughput via async confirms |
| Can both run on the **same channel** | **No** | **No** |
| Creates DB atomicity over JDBC/JPA | **No** | **No** |

An application **can use separate channels** for separate flows: one transactional flow and one publisher-confirm flow. Keep their configurations separate and never activate both modes on the same channel. Spring AMQP generally recommends publisher confirms for independent high-throughput publishing; enable channel transactions only when transaction semantics are truly needed.

**Publisher confirms also do not automatically verify routing to the expected queue.** When unroutable detection is required, combine `mandatory` + publisher returns. When coordinating with a database, both options still face the gap between two systems.

## 4. Spring AMQP: Enabling `channelTransacted` on `RabbitTemplate`

`RabbitTemplate` exposes `setChannelTransacted(true)`. When enabled:

- If **no** Spring transaction is active on the thread: the template uses a transactional channel and commits/rolls back operations per call scope.
- If an outer Spring transaction **is active** and the channel synchronizes with it: Spring AMQP defers committing/rolling back the Rabbit transaction until the outer transaction finishes.
- If `channelTransacted=false`: operations through the template **do not automatically join AMQP transactions**, even inside a method annotated with database `@Transactional`.

### Declaring a Transactional `RabbitTemplate`

```java
package com.example.orders;

import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class RabbitTxConfiguration {

    @Bean("transactionalRabbitTemplate")
    RabbitTemplate transactionalRabbitTemplate(
            ConnectionFactory connectionFactory) {

        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setChannelTransacted(true);
        return template;
    }
}
```

Do not enable transactions on **every** `RabbitTemplate` system-wide. Name beans explicitly for workflows needing transactions while keeping a confirm-enabled template for outbox publisher workers.

### Publishing One Message with a RabbitMQ Transaction (No DB)

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class RabbitOnlyPublisher {
    private final RabbitTemplate txRabbitTemplate;

    public RabbitOnlyPublisher(
            @Qualifier("transactionalRabbitTemplate")
            RabbitTemplate txRabbitTemplate) {
        this.txRabbitTemplate = txRabbitTemplate;
    }

    public void publish(String event) {
        txRabbitTemplate.convertAndSend(
                "orders.events", "orders.created", event);
    }
}
```

With `channelTransacted=true` and no external transaction, Spring manages a **local RabbitMQ transaction** for that call. Yet `publish(...)` has no database transaction attached. Do not mistake this for cross-system guarantees.

## 5. Combining Database `@Transactional` with `RabbitTemplate`

Suppose Order Service writes to `orders` and publishes within the **same Spring method**. Example using JDBC and a `DataSourceTransactionManager`:

```sql
CREATE TABLE orders (
    id VARCHAR(100) PRIMARY KEY,
    status VARCHAR(32) NOT NULL
);
```

### `DataSourceTransactionManager` — DB Scope

```java
package com.example.orders;

import javax.sql.DataSource;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;

@Configuration(proxyBeanMethods = false)
public class DatabaseTxConfiguration {
    @Bean("dbTransactionManager")
    DataSourceTransactionManager dbTransactionManager(
            DataSource dataSource) {
        return new DataSourceTransactionManager(dataSource);
    }
}
```

Applications using JDBC need `spring-boot-starter-jdbc` and the appropriate JDBC driver. With JPA, use JPA's transaction manager; this example uses JDBC to highlight transaction synchronization.

### Service Executing DB Writes and Publishing

```java
package com.example.orders;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {
    private final JdbcTemplate jdbcTemplate;
    private final RabbitTemplate txRabbitTemplate;

    public OrderService(
            JdbcTemplate jdbcTemplate,
            @Qualifier("transactionalRabbitTemplate")
            RabbitTemplate txRabbitTemplate) {
        this.jdbcTemplate = jdbcTemplate;
        this.txRabbitTemplate = txRabbitTemplate;
    }

    @Transactional(transactionManager = "dbTransactionManager")
    public void createOrder(String orderId) {
        jdbcTemplate.update(
                "INSERT INTO orders(id, status) VALUES (?, ?)",
                orderId,
                "CREATED");

        txRabbitTemplate.convertAndSend(
                "orders.events",
                "orders.created",
                "OrderCreated:" + orderId);

        // If RuntimeException is thrown before DB commit:
        //   DB rolls back; AMQP transaction also rolls back.
        // No XA guarantee if Rabbit commit fails after DB commit.
    }
}
```

Conditions for this example to behave as described:

- `createOrder` is invoked **through a Spring proxy**, e.g. from a controller or another bean, not via self-invocation inside the same class (self-invocation bypasses `@Transactional` in default proxy mode).
- Both JDBC and `RabbitTemplate` execute on the **same thread and transaction context**; do not spawn `@Async` work or new threads mid-method.
- `RabbitTemplate` actually has `channelTransacted=true`.
- Specify `transactionManager = "dbTransactionManager"` explicitly; Spring contexts with multiple `PlatformTransactionManager` beans can misroute or fail if ambiguous.
- Exchanges, queues, bindings, and permissions are already provisioned; topology setup is independent of transactions.

### Commit Order Under Best Efforts One Phase Commit

In the example, Spring uses the DB transaction as the outer transaction and synchronizes the AMQP transaction to its lifecycle:

```mermaid
sequenceDiagram
    autonumber
    participant S as OrderService
    participant DB as Database
    participant R as RabbitMQ
    S->>DB: BEGIN
    S->>DB: INSERT orders(DH-1001)
    S->>R: basic.publish (in AMQP transaction)
    alt Business error / DB rollback
        DB-->>S: ROLLBACK
        S->>R: tx.rollback
    else DB commit succeeds
        DB-->>S: COMMIT OK
        S->>R: tx.commit (post-DB synchronization phase)
        R-->>S: tx.commit-ok or error / uncertain
    end
```

**BE1PC (Best Efforts One Phase Commit)** attempts to coordinate two resource managers **without an XA coordinator or 2PC protocol**. It handles the case "business code fails before DB commit so publish is aborted" well, yet leaves an important gap after DB commit.

### The Gap: DB Commit Succeeds While AMQP Commit Fails

1. Database commit succeeds; the `orders` row is now durable.
2. RabbitMQ connection fails right as Spring sends `tx.commit` or before `tx.commit-ok` returns.
3. The RabbitMQ transaction may be uncommitted or committed with a lost reply.
4. The database **cannot automatically roll back** because its commit already completed.
5. The application must reconcile and recover from a durable event source if eventual event publication must be guaranteed.

Per Spring AMQP documentation, an AMQP commit failure during transaction synchronization may only be logged by `spring-tx` and **not thrown back to the caller**. Therefore, a `@Transactional` method returning normally **is not proof that both DB and RabbitMQ committed**.

**Do not treat `@Transactional("dbTransactionManager")` as creating XA atomicity between RabbitMQ and a database.** When "every committed Order must have a replayable event" is mandatory, the standard choice is a **transactional outbox**.

## 6. Detecting AMQP Errors at After-Completion

Spring AMQP provides an optional mechanism to capture transaction-synchronization failures:

```java
import org.springframework.amqp.rabbit.connection.ConnectionFactoryUtils;

// Enable at application startup; applies globally.
ConnectionFactoryUtils.enableAfterCompletionFailureCapture(true);

// orderService must be a Spring-managed proxy; returns after
// Spring finishes the database transaction on the same thread.
orderService.createOrder("DH-1002");

// Call on the EXACT thread that committed the transaction.
// Can throw AfterCompletionFailedException if Rabbit tx commit failed.
ConnectionFactoryUtils.checkAfterCompletion();
```

This is a call-site snippet, not a standalone Java class. Manage the **thread-local** nature of the captured failure and never invoke `checkAfterCompletion()` on a different async thread. Because capture is a **global** toggle across threads, clearly designate who enables it and who checks after transactions.

**Limitation of checking:** detecting an AMQP error after DB commit helps trigger alerts or reconciliation; it **cannot undo the committed DB transaction**. If Rabbit committed yet the reply was lost, publish state remains uncertain. Never use captured exceptions as a reason to delete or overwrite data; use event IDs and outbox/inbox for safe recovery.

## 7. `RabbitTransactionManager` Is RabbitMQ's Transaction Manager

Spring AMQP provides `org.springframework.amqp.rabbit.transaction.RabbitTransactionManager`:

```java
package com.example.orders;

import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.transaction.RabbitTransactionManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class RabbitOnlyTxManagerConfiguration {
    @Bean("rabbitTransactionManager")
    RabbitTransactionManager rabbitTransactionManager(
            ConnectionFactory rabbitConnectionFactory) {
        return new RabbitTransactionManager(rabbitConnectionFactory);
    }
}
```

It implements `PlatformTransactionManager` to manage **AMQP channel transactions** from Spring. When `RabbitTemplate` obtains a channel via Spring infrastructure, it detects the channel bound to the active transaction.

However, this is a **Rabbit transaction manager**, not a `DataSourceTransactionManager` or `JpaTransactionManager`:

| Manager | Resource Managed | What It Commits / Rolls Back |
| --- | --- | --- |
| `DataSourceTransactionManager` | JDBC DB `Connection` | SQL within database transaction |
| `JpaTransactionManager` | JPA `EntityManager` / transaction | JPA operations within transaction |
| `RabbitTransactionManager` | RabbitMQ `ConnectionFactory` and channel | Transactional AMQP publishes/acknowledgements |

**`RabbitTransactionManager` does not provide XA transactions with a database.** Never annotate a JDBC-calling method with `@Transactional("rabbitTransactionManager")` expecting SQL to roll back alongside an AMQP transaction. Use the appropriate DB transaction manager for SQL.

When a project defines multiple transaction managers, name them explicitly in `@Transactional` and listener factories. Do not add a lone `RabbitTransactionManager` bean assuming all `@Transactional` methods now cover both systems.

## 8. Consumer: Synchronizing DB Transactions with Message ACK

The reverse direction matters too: Billing Service **consumes `OrderCreated`**, updates the database, and then must acknowledge the message. If a listener ACKs before DB commit, a crash can remove the message from the queue without creating the invoice.

In Spring AMQP, one option is configuring the listener container with an **external DB transaction manager** and `channelTransacted=true`. The container manages delivery acknowledgement within the RabbitMQ transaction while opening a DB transaction for the listener.

### Configuring the Listener Container Factory

```java
package com.example.billing;

import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration(proxyBeanMethods = false)
public class BillingTxListenerConfiguration {
    @Bean("billingTxListenerFactory")
    SimpleRabbitListenerContainerFactory billingTxListenerFactory(
            ConnectionFactory rabbitConnectionFactory,
            @Qualifier("dbTransactionManager")
            PlatformTransactionManager dbTransactionManager) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(rabbitConnectionFactory);
        factory.setTransactionManager(dbTransactionManager);
        factory.setChannelTransacted(true);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setPrefetchCount(10);
        factory.setDefaultRequeueRejected(false);
        return factory;
    }
}
```

In this example, `AcknowledgeMode.AUTO` is **Spring's container-managed ACK/NACK mode**; it is **not** broker auto-ack (`NONE`). The container uses a transactional channel, and delivery acknowledgement participates in the RabbitMQ transaction lifecycle.

Setting `defaultRequeueRejected(false)` prevents infinite retry loops when the listener throws. With proper DLX/DLQ setup, failing messages route to the DLQ. Production normally adds bounded retries/backoff for transient errors before DLQ rather than discarding every transient failure on the first attempt.

### Listener: Execute DB Work and Let Container Acknowledge

```java
package com.example.billing;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;

@Component
public class BillingOrderListener {
    private final JdbcTemplate jdbcTemplate;

    public BillingOrderListener(JdbcTemplate jdbcTemplate) {
        this.jdbcTemplate = jdbcTemplate;
    }

    @RabbitListener(
            queues = "billing.order-created.q",
            containerFactory = "billingTxListenerFactory")
    public void handle(String payload) {
        if (!payload.startsWith("OrderCreated:")) {
            throw new IllegalArgumentException("Unsupported event");
        }

        String orderId = payload.substring("OrderCreated:".length());
        jdbcTemplate.update(
                "INSERT INTO billing_events(order_id) VALUES (?)",
                orderId);

        // Do not call basicAck/basicNack here: AUTO container handles it.
        // If exception is thrown: DB rolls back, AMQP tx rolls back;
        // container decides reject/requeue per policy.
    }
}
```

This assumes `billing_events(order_id VARCHAR(100))` already exists. In production, enforce **unique keys / idempotency** by event ID or business key; if a redelivered record triggers a duplicate-key exception after a crash, treat the duplicate as already completed instead of pushing it to the DLQ repeatedly.

**Never swallow exceptions:** if the listener catches `Exception`, logs it, and returns, the container treats it as success and commits/acks. To roll back, propagate the error or mark the transaction rollback-only on the right transaction manager.

**Never call `Channel.basicAck` inside a listener using an `AUTO` container.** Manual acks require a separate design tracking exact delivery tags and channels; mixing both leads to double acks.

### DB Rollback Does Not Mean the Message Instantly Re-Enters the Queue

RabbitMQ AMQP transactions govern ACKs, not "rolling back consumption" like a SQL SELECT rollback. After rolling back a transaction with an unsettled delivery, the Spring container still must **reject or requeue** according to `defaultRequeueRejected`, exception type, and retry settings.

| Scenario | DB | RabbitMQ / Consumer |
| --- | --- | --- |
| Listener succeeds and both commit | Commit | Delivery ACKed/committed; queue releases message |
| Listener throws before commit | Rollback | AMQP transaction rolls back; container applies reject/requeue policy |
| DB commit fails | Rollback / uncertain per DB failure | Spring attempts AMQP rollback; message handled per policy |
| DB commits, Rabbit commit/ACK uncertain | Committed | Message may redeliver; requires idempotent consumer |
| Consumer process crashes | May or may not have committed | Broker can redeliver unacked deliveries once channel/connection closes |

To prevent duplicate side effects, maintain an **inbox table** storing `eventId` with a unique constraint and update business state inside the **same DB transaction**. Delivery tags serve only to ack/nack the current delivery and are never idempotency keys. Nor does `redelivered` prove whether the DB already committed.

## 9. Risks of the Best Efforts 1PC Model

### Publish Gap After DB Commit

```mermaid
sequenceDiagram
    autonumber
    participant App as Order Service
    participant DB as Database
    participant MQ as RabbitMQ
    App->>DB: BEGIN + INSERT order
    App->>MQ: basic.publish (tx)
    DB-->>App: COMMIT succeeds
    App->>MQ: tx.commit
    MQ--xApp: network error / uncertain commit
    Note over App,DB: Order committed; cannot roll back DB
    Note over App,MQ: Event may or may not be persisted
```

Even when `@Transactional` throws no exception, you cannot assert atomic cross-DB + RabbitMQ success. That is an inherent limitation of transaction synchronization without XA.

### Consume Gap After DB Commit

```mermaid
sequenceDiagram
    autonumber
    participant R as RabbitMQ
    participant L as Billing listener
    participant DB as Billing DB
    R->>L: Deliver OrderCreated(eventId=42)
    L->>DB: INSERT invoice + inbox eventId=42
    DB-->>L: COMMIT succeeds
    L--xR: ACK / tx.commit lost
    R->>L: Redelivery eventId=42
    L->>DB: Inbox recognizes: already processed
    L->>R: ACK new delivery
```

The business DB transaction may commit **before** RabbitMQ sees the delivery acked. Consumers must tolerate redeliveries of the same event and protect side effects.

### What Transactions Do NOT Provide

| Desired Guarantee | Guaranteed by AMQP Tx + DB Synchronization? | What to Add When Needed |
| --- | --- | --- |
| Rollback publish when business logic fails **before DB commit** | Usually yes, if `channelTransacted=true` is properly wired | Test failure paths, manage exceptions |
| DB commit and Rabbit commit always atomic | **No** | Transactional outbox / reconciliation |
| One publish to multiple queues or resources is atomic | **Not generally guaranteed** | Idempotent design and per-target tracking |
| Consumer never receives duplicates | **No** | Inbox, unique constraints, idempotent logic |
| Transaction auto-retries after network loss | **No** | Source replay/outbox, backoff, observability |
| Message definitely routed to business queue | **Not via transaction alone** | Routing contracts, mandatory returns, topology tests |
| Every AMQP commit error throws to caller | **No** under standard after-completion | Failure capture + monitoring and outbox |

## 10. Transactional Outbox: Practical Choice for DB → RabbitMQ

**Transactional outbox** closes the publish gap by placing **business mutations and event-publishing intent** inside the **same database transaction**. A separate publisher reads incomplete rows and sends them to RabbitMQ.

```mermaid
flowchart LR
    A["Order API"] -->|"Single DB transaction"| DB[("orders + outbox_events")]
    DB --> W["Outbox publisher worker"]
    W -->|"RabbitTemplate<br/>publisher confirms + returns"| MQ[("RabbitMQ queue")]
    MQ --> C["Billing consumer"]
    C --> I[("billing inbox + invoices")]
```

### Illustrative Schema

```sql
CREATE TABLE orders (
    id VARCHAR(100) PRIMARY KEY,
    status VARCHAR(32) NOT NULL
);

CREATE TABLE outbox_events (
    event_id VARCHAR(100) PRIMARY KEY,
    exchange_name VARCHAR(255) NOT NULL,
    routing_key VARCHAR(255) NOT NULL,
    payload TEXT NOT NULL,
    state VARCHAR(32) NOT NULL,
    attempt_count INT NOT NULL DEFAULT 0,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

### Writing Business State and Outbox Together

```java
package com.example.orders;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OutboxOrderService {
    private final JdbcTemplate jdbcTemplate;

    public OutboxOrderService(JdbcTemplate jdbcTemplate) {
        this.jdbcTemplate = jdbcTemplate;
    }

    @Transactional(transactionManager = "dbTransactionManager")
    public void createOrder(String orderId, String eventId) {
        jdbcTemplate.update(
                "INSERT INTO orders(id, status) VALUES (?, ?)",
                orderId, "CREATED");

        jdbcTemplate.update(
                "INSERT INTO outbox_events "
                + "(event_id, exchange_name, routing_key, payload, state) "
                + "VALUES (?, ?, ?, ?, ?)",
                eventId,
                "orders.events",
                "orders.created",
                "OrderCreated:" + orderId,
                "READY");
    }
}
```

In a single DB transaction, either **both the Order and outbox row commit**, or both roll back. RabbitMQ does not even need to be reachable when the API handles the request, provided backlog capacity exists and the worker can replay later.

### Outbox Publisher Rules

1. Claim `READY`/`UNKNOWN` rows safely across multiple workers (e.g., row lock / timed lease), keeping **`eventId`** constant.
2. Publish to RabbitMQ using `exchange_name` and `routing_key`, setting `messageId=eventId` and using **correlated publisher confirms**.
3. Upon receiving **ACK with no publisher return** under a verified routing contract, mark `SENT`.
4. On **NACK**, failure return, or timeout, keep the event in the outbox, record the error, and schedule retry/backoff or flag for intervention.
5. If the process dies after broker ACK yet before marking `SENT` in the DB, a worker may republish: **consumers use inbox/idempotency to skip duplicate execution**.

An outbox **does not guarantee only a single physical message is ever sent**. It provides at-least-once eventual delivery given retries and durable storage; consumers handle deduplication at the business layer.

### When to Use Channel Transactions vs. Outbox?

| Scenario | Consideration |
| --- | --- |
| Need to group several AMQP ops on one channel with broker rollback | `channelTransacted=true`; weigh throughput and atomicity limits |
| Already have a DB transaction and want AMQP rollback on pre-commit business errors | Best Efforts One Phase Commit can suffice for workloads accepting post-commit gaps |
| Mandatory that every committed business record yields a replayable event | **Transactional outbox** is usually better suited |
| Publisher sends high volumes of messages | Outbox + **asynchronous publisher confirms** typically outperforms per-message AMQP commits |
| Consumer updates DB upon receiving messages | Listener transaction or manual ack after commit **paired with inbox/idempotency** |
| Calling external payment/email APIs | Idempotency keys, outbox/inbox, and reconciliation; RabbitMQ provides no cross-system transaction |

## 11. Hands-On Testing Scenarios

Setup: **lab** RabbitMQ broker, Spring Boot project with the AMQP 0-9-1 starter matching your version, JDBC and lab database; provision exchange `orders.events` and binding `orders.created` to queue `billing.order-created.q`. Labs should use isolated resources/accounts so production workflows are never touched.

**Lab 1 — AMQP rollback.** Using Java Client `txSelect()`, publish `OrderCreated:DH-001`, then call `txRollback()` instead of `txCommit()`. Confirm the message was not appended since the transaction did not commit (ensure no other consumer drains it).

**Lab 2 — AMQP commit.** Repeat while calling `txCommit()`, then read the queue. Explain why `tx.commit-ok` belongs solely to the RabbitMQ transaction and does not prove any JDBC transaction committed.

**Lab 3 — Spring DB rollback.** Call `OrderService.createOrder(...)` and intentionally throw `RuntimeException` after `convertAndSend` yet before returning. Confirm the Order row rolled back and the message never committed to the broker under working AMQP transaction synchronization.

**Lab 4 — DB commit succeeds, Rabbit commit uncertain.** In a test setup, sever the connection right at commit phase to simulate failure. Do not rely on one fault injection to claim the broker definitely did or did not store the message; reconcile DB state, queue contents, and logs. Propose recovery via outbox.

**Lab 5 — Listener DB failure.** Use a container with `channelTransacted=true` and `dbTransactionManager`, forcing JDBC to throw. Verify DB rollback, queue/DLQ state, and the effect of `defaultRequeueRejected=false`.

**Lab 6 — Consumer duplicate after commit.** Simulate invoice commit succeeded yet ACK was lost; observe redelivery. Add an inbox with unique key on event ID and prove side effects do not repeat.

**Lab 7 — Outbox during broker downtime.** Stop the lab RabbitMQ instance while calling `OutboxOrderService.createOrder(...)`; confirm Order and outbox rows still commit in the database. Restart the broker and worker, verifying the event publishes once connectivity returns.

**Lab 8 — Confirms vs. tx.** Call `channel.txSelect()` followed by `channel.confirmSelect()` **on a separate lab channel**. Observe the broker rejecting mixing both modes, then create two distinct channels for the two paths. Never intentionally trigger protocol errors on production channels.

### Expected Results Summary

| Experiment | Database | RabbitMQ | Lesson |
| --- | --- | --- | --- |
| Publish tx then rollback | Unrelated | Uncommitted publish discarded | AMQP transactions govern broker operations |
| Business exception before DB commit | Rollback | AMQP tx also rolls back when synchronized | BE1PC protects pre-commit failures well |
| DB commits then AMQP commit fails | **Committed** | May or may not have committed | Not XA/2PC |
| Billing commits yet ACK lost | **Committed** | Redelivery can occur | Idempotent consumer needed |
| Broker down with outbox | Order + outbox commit together | Publish occurs after broker recovers | Independent replay capability |

## 12. Common Pitfalls

| Symptom | Cause | Resolution |
| --- | --- | --- |
| `@Transactional` present, yet event still published when DB rolls back | `RabbitTemplate.channelTransacted=false` or send call not enrolled in active tx | Inspect template flag and thread transaction context |
| Spring reports ambiguous transaction manager | Multiple `PlatformTransactionManager` beans without qualifier | Name beans and declare `@Transactional(transactionManager="...")` |
| Transaction annotation has no effect | Self-invocation, bypassed Spring proxy, or executed on another thread | Invoke via Spring-managed bean and preserve execution context |
| `RabbitTransactionManager` does not roll back SQL | Manages only RabbitMQ channels | Use a DB transaction manager for SQL |
| API returns success yet message missing on broker | AMQP commit failed during after-completion | Monitor failure capture, use outbox and reconciliation |
| Channel closed when enabling confirms alongside tx | `tx.select` and `confirm.select` incompatible on one channel | Separate channels/workflows; choose one mode |
| Listener fails and message loops infinitely | Default `defaultRequeueRejected=true`, no retry policy | Bounded retry/backoff, DLX/DLQ, error classification |
| Billing creates duplicate invoices | DB committed before lost ACK, message redelivered | Inbox/unique constraint, idempotent handler |
| Message never reaches expected queue | Wrong binding/routing key, missing queue | Verify topology and mandatory returns; tx does not fix routing |
| AMQP transactions too slow | Committing per message or opening fresh channels constantly | Measure latency, switch to publisher confirms when suitable, or batch carefully |

## 13. Reliability Design Checklist

- [ ] Select the right AMQP 0-9-1 protocol and starter for your Spring Boot version.
- [ ] Distinguish RabbitMQ channel commits from database commits.
- [ ] If using transactional `RabbitTemplate`, verify `channelTransacted=true` and outer Spring transaction scope.
- [ ] Pick the right DB `PlatformTransactionManager`; never treat `RabbitTransactionManager` as an XA manager.
- [ ] Never mix `tx.select` with publisher confirms on the same channel.
- [ ] Analyze **pre-DB-commit** failures separately from **post-DB-commit / pre-or-post-Rabbit-commit** failures.
- [ ] Handle after-completion errors via observability and reconciliation; recognize failure capture cannot roll back committed DB changes.
- [ ] For transactional listeners, explicitly configure transaction manager, ACK mode, and reject/requeue policy.
- [ ] Provide DLX/DLQ or bounded retries for poison messages to prevent requeue loops.
- [ ] Enforce stable event IDs and inbox/unique constraints to prevent duplicate side effects.
- [ ] Use transactional outbox whenever events must survive temporary broker outages.
- [ ] Test database rollbacks, RabbitMQ downtime, redeliveries, timeouts, and commit/rollback on a lab broker.

## Self-Assessment Questions

1. Within what scope do `tx.select`, `tx.commit`, and `tx.rollback` operate?
2. Which RabbitMQ operations are **not** covered by AMQP transactions?
3. Why cannot a single channel simultaneously enable transactional mode and publisher confirm mode?
4. When `RabbitTemplate.channelTransacted=false`, does a database `@Transactional` automatically roll back an already-sent publish?
5. How does Best Efforts One Phase Commit differ in guarantees from XA/2PC?
6. After the DB commits, if Rabbit `tx.commit` fails, can the application roll back the order?
7. Does `RabbitTransactionManager` manage JDBC/JPA transactions?
8. Why does a listener using an external DB transaction manager and `channelTransacted=true` still require idempotency?
9. Does AMQP transaction rollback undo **receiving a message** the way SQL rolls back a SELECT?
10. What does transactional outbox protect, and why can it still produce physically duplicate messages?
11. When is `ConnectionFactoryUtils.checkAfterCompletion()` used, and what can it do after a DB commit?
12. When high throughput and straightforward recovery are required, why can an outbox with asynchronous confirms outperform per-message AMQP transactions?

## References

- [Spring AMQP — Transactions: channelTransacted, external TransactionManager, BE1PC](https://docs.spring.io/spring-amqp/reference/amqp/transactions.html)
- [RabbitMQ — Broker Semantics: AMQP transactions and atomicity limits](https://www.rabbitmq.com/docs/semantics)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [Spring AMQP — AmqpTemplate and correlated publisher confirms](https://docs.spring.io/spring-amqp/reference/amqp/template.html)
- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)
- [Spring Boot — RabbitMQ AMQP 0-9-1 Integration](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [Spring Boot 4.2 Release Notes — AMQP 0.9 Support Moved](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.2-Release-Notes)
