# RabbitTransactionManager and Scope of Managed Resources

> **Chapter:** Transactions. **Context:** in **SPRING_AMQP**, applications use `RabbitTemplate` to send messages, `@RabbitListener` to receive messages, and RabbitMQ routes through exchanges, queues, and bindings. This lesson explains precisely what `RabbitTransactionManager` manages, how commit/rollback behaves, and why a RabbitMQ transaction is not synonymous with an atomic transaction across messages, databases, and external services.

## 1. The Problem: Sending Multiple Messages as a Unit of Work

An order processing application needs to publish two events after validating a request:

1. `order.accepted` for the inventory system to reserve stock.
2. `order.audit` to record an audit trail.

If you use a plain `RabbitTemplate`, the first publish statement may already be accepted by the broker before the second statement fails. The message-sending step needs a **transaction boundary** so that an error during processing can roll back uncommitted AMQP operations.

`RabbitTransactionManager` is one way to control that boundary following Spring's transaction model: `@Transactional`, `TransactionTemplate`, and the `PlatformTransactionManager` interface. It manages a **RabbitMQ Channel in transaction mode** bound to the current thread via a `ConnectionFactory`, allowing `RabbitTemplate` to participate in the open Rabbit transaction.

However, suppose at the same time the application updates the `orders` table in PostgreSQL: committing RabbitMQ **does not** commit PostgreSQL; committing PostgreSQL **does not** guarantee RabbitMQ commits. That is the most important boundary in this lesson.

```mermaid
flowchart TB
    S[Spring service / transaction boundary]
    S --> RTM[RabbitTransactionManager]
    RTM --> CF[Spring Rabbit ConnectionFactory]
    CF --> CH[AMQP transactional Channel]
    CH --> BROKER[RabbitMQ: publish / ack / reject]
    S -.does not manage.-> DB[(PostgreSQL / MySQL)]
    S -.does not manage.-> HTTP[HTTP API / file / cache]
```

## 2. Which Resources Does RabbitTransactionManager Actually Manage?

`RabbitTransactionManager` resides in the `org.springframework.amqp.rabbit.transaction` package, implements `PlatformTransactionManager`, and is designed for **a single Spring AMQP `ConnectionFactory`**. When a transaction begins, Spring AMQP obtains the appropriate Rabbit resource and binds the transactional `Channel` to the thread context; operations using the same factory within the same transaction can reuse that channel.

| Resource / Action | Managed by RabbitTransactionManager? | Explanation |
| --- | --- | --- |
| Rabbit `Channel` of the **configured ConnectionFactory** | **Yes** | Initializes/enlists and commits/rolls back the thread-bound AMQP resource |
| `RabbitTemplate` sending messages via the same `ConnectionFactory` | **Yes, when properly configured for transactions** | Detects the thread-bound channel and participates in the transaction |
| `RabbitTemplate` receiving messages (`receive`) and corresponding settlement | **Yes, at the transactional ack/reject level** | Taking/receiving a message itself cannot be undone; ack/reject follows transaction rules |
| `@RabbitListener` on a container with `channelTransacted=true` and matching manager | **Yes** | The container controls the processing/ack boundary and rollback |
| PostgreSQL/MySQL JDBC/JPA transaction | **No** | Managed by `DataSourceTransactionManager`, `JpaTransactionManager`, or the corresponding data manager |
| HTTP calls, third-party payments, sending emails, writing files | **No** | Side effects outside AMQP cannot be rolled back by `RabbitTransactionManager` |
| A **different** Rabbit `ConnectionFactory`, or a directly created channel | **Not automatically** | Transactions bind to the specific factory/channel in the proper context |
| Exchange/queue/binding declaration, deletion, topology changes | **No** | AMQP transactions do not encompass topology management operations |
| Work dispatched to a new thread via `@Async`/executor | **Not automatically** | Transaction context is thread-bound; it does not implicitly propagate across new threads |

**Distinguish three concepts:**

- **Connection:** the physical/logical connection to the broker; `CachingConnectionFactory` can reuse connections and cache channels.
- **Channel:** the AMQP channel performing publish, ack, and reject; RabbitMQ transactions are bound to a **channel**, not the entire broker or connection.
- **Transaction manager:** the Spring component that creates and completes transactions for that channel resource; it **does not** turn every operation in a method into a distributed transaction.

The Spring AMQP API documentation recommends using `CachingConnectionFactory` to reduce the cost of creating connections/channels. If you use the RabbitMQ API directly and create new channels on your own, do not assume those channels belong to `RabbitTransactionManager`'s transaction; low-level integration must acquire resources via `ConnectionFactoryUtils.getTransactionalResourceHolder(...)`.

## 3. What Operations Does an AMQP Transaction Actually Include?

RabbitMQ (AMQP 0-9-1) provides the following commands:

```text
tx.select    → puts the channel into transaction mode
basic.publish / basic.ack / basic.reject → operations on that channel
tx.commit    → requests commit of the current transaction
tx.rollback  → discards uncommitted operations belonging to the current transaction
```

Regarding semantics:

| Operation | On commit | On rollback |
| --- | --- | --- |
| `basic.publish` | Broker processes publishes in the transaction and may route them to queues | Uncommitted publishes are discarded |
| `basic.ack` | Ack takes effect | Uncommitted ack is discarded; the delivery still needs to be handled/settled |
| `basic.reject` (RabbitMQ supports transactional reject) | Reject takes effect per broker rules | Uncommitted reject is discarded |
| `basic.consume` / receiving a delivery | Delivery has already occurred | **Does not** "turn back time" to un-receive the delivery |
| `exchangeDeclare`, `queueDeclare`, `queueBind` | Not transactional here | Topology is not rolled back |

**A very common misconception:** `tx.rollback` alone on the broker **does not automatically requeue a received message**. It discards uncommitted acks/rejects. With Spring AMQP's listener container, when a listener fails, the framework additionally performs a **reject step after rollback**; whether the message is requeued or dead-lettered depends on `defaultRequeueRejected` and the exception type. That is **Spring listener container** behavior, not a primitive guarantee of `tx.rollback`.

RabbitMQ also documents its limitations: transactions do not offer database-like ACID atomicity when the broker encounters an error, especially when multiple queues are involved; even with a single queue, a broker restart after a failure can result in only a subset of publishes appearing. `tx.commit-ok` confirms the broker has taken responsibility per protocol semantics, but **does not** guarantee exactly-once processing in the business system.

## 4. How Do `channelTransacted` and `RabbitTransactionManager` Differ?

There are two complementary configuration levels:

1. **`channelTransacted=true`** on `RabbitTemplate` or a listener container: requests the use of a RabbitMQ transactional channel. Without an external Spring transaction, each operation or container-managed boundary can be committed/rolled back locally.
2. **`RabbitTransactionManager`**: provides a Spring transaction boundary so **multiple Rabbit operations** can participate together and be committed/rolled back when a method or business block finishes.

| Configuration | Behavior to Understand |
| --- | --- |
| Non-transactional `RabbitTemplate`, no Spring transaction | Publish occurs outside any AMQP transaction |
| `RabbitTemplate.setChannelTransacted(true)`, no `@Transactional` | Template may open/commit a local AMQP transaction per call |
| `RabbitTemplate.setChannelTransacted(true)` + `@Transactional("rabbitTransactionManager")` | Multiple template operations within the Spring transaction scope can commit/roll back together |
| `@Transactional("dataSourceTransactionManager")` + transactional template | Rabbit transaction can synchronize with the DB transaction under **Best Efforts 1 Phase Commit**, **not** XA |
| `@Transactional("rabbitTransactionManager")` but code accesses a DB | Only the Rabbit transaction is managed by this manager; the DB is not automatically enlisted |

**Why set `channelTransacted=true` in the examples?** It makes the intent to use AMQP transactions explicit and keeps code consistent both when a template has an active transaction and when it runs standalone. Adding `@Transactional` alone while choosing the wrong transaction manager or neglecting template configuration is a subtle source of bugs.

## 5. Configuring `RabbitTransactionManager` and `RabbitTemplate`

Below is a Spring Boot example with `spring-boot-starter-amqp` (and `spring-tx`, typically brought in by Spring starters). We create a Rabbit transaction manager bean and a transactional template using **the same** `ConnectionFactory`:

```java
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.rabbit.transaction.RabbitTransactionManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class RabbitTransactionsConfig {

    @Bean("rabbitTransactionManager")
    RabbitTransactionManager rabbitTransactionManager(
            ConnectionFactory connectionFactory) {
        return new RabbitTransactionManager(connectionFactory);
    }

    @Bean("transactionalRabbitTemplate")
    RabbitTemplate transactionalRabbitTemplate(
            ConnectionFactory connectionFactory) {
        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setChannelTransacted(true);
        return template;
    }
}
```

Name beans explicitly if the application also has a `DataSourceTransactionManager` or `JpaTransactionManager`: each `@Transactional` should specify **which manager** is used. A Rabbit manager bean does not prevent Spring Boot from configuring a second JDBC transaction manager, or vice versa; if both are needed, declare and select them explicitly.

### Illustrative Topology: Exchange, Queue, and Bindings

`orders.events` is a direct exchange. Two routing keys `accepted` and `audit` both point to **one queue** `orders.tx.events` so publishes can be easily observed in the lab. Error queues are declared separately for listener experiments.

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.beans.factory.annotation.Qualifier;

@Configuration(proxyBeanMethods = false)
class RabbitTxTopology {
    @Bean
    DirectExchange ordersEvents() {
        return new DirectExchange("orders.events", true, false);
    }

    @Bean
    Queue ordersTxEvents() {
        return QueueBuilder.durable("orders.tx.events").build();
    }

    @Bean
    Binding acceptedBinding(
            @Qualifier("ordersTxEvents") Queue queue,
            @Qualifier("ordersEvents") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with("accepted");
    }

    @Bean
    Binding auditBinding(
            @Qualifier("ordersTxEvents") Queue queue,
            @Qualifier("ordersEvents") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with("audit");
    }
}
```

Declaring exchanges, queues, and bindings merely establishes message routes; **these declaration operations are not part of an AMQP transaction**. In an environment where a queue with the same name already exists, its properties must match; the broker can reject redeclarations with differing configuration.

## 6. Example 1: Two Publishes in One Rabbit Transaction

Inject `RabbitTemplate` by qualifier to avoid accidentally using a non-transactional template:

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderEventService {
    private final RabbitTemplate rabbitTemplate;

    public OrderEventService(
            @Qualifier("transactionalRabbitTemplate")
            RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    @Transactional(transactionManager = "rabbitTransactionManager")
    public void publishTwoEvents(String orderId, boolean simulateFailure) {
        rabbitTemplate.convertAndSend("orders.events", "accepted",
                "accepted:" + orderId);
        rabbitTemplate.convertAndSend("orders.events", "audit",
                "audit:" + orderId);

        if (simulateFailure) {
            throw new IllegalStateException("Fail before Rabbit commit");
        }
    }
}
```

When invoked through the **Spring proxy**:

- `publishTwoEvents("A01", false)`: both publishes participate in the transaction scope; when the method completes normally, Spring requests the Rabbit transaction to commit.
- `publishTwoEvents("A02", true)`: the unhandled exception triggers a Spring rollback; uncommitted publishes are not retained under normal semantics.
- If the connection fails during commit, the outcome can be **partially indeterminate** from the client's perspective (especially during a broker failure). Do not claim that transactions provide an exactly-once guarantee.

The example uses `IllegalStateException` because `@Transactional` rolls back by default on `RuntimeException` and `Error`; for checked exceptions, inspect `rollbackFor` or configured rollback rules.

**Proxy note:** if `this.publishTwoEvents(...)` is called inside `OrderEventService` itself, the internal call typically bypasses the Spring proxy so `@Transactional` may not be applied. Invoke from another bean or use `TransactionTemplate`.

### Variant Controlled with `TransactionTemplate`

`TransactionTemplate` is useful when you want a transaction around a specific block of code or to test commit/rollback explicitly:

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.rabbit.transaction.RabbitTransactionManager;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;
import org.springframework.transaction.support.TransactionTemplate;

@Service
class BatchSender {
    private final RabbitTemplate rabbitTemplate;
    private final TransactionTemplate rabbitTransaction;

    BatchSender(
            @Qualifier("transactionalRabbitTemplate") RabbitTemplate template,
            @Qualifier("rabbitTransactionManager") RabbitTransactionManager manager) {
        this.rabbitTemplate = template;
        this.rabbitTransaction = new TransactionTemplate(manager);
    }

    void sendPair(String orderId) {
        rabbitTransaction.executeWithoutResult(status -> {
            rabbitTemplate.convertAndSend("orders.events",
                    "accepted", "accepted:" + orderId);
            rabbitTemplate.convertAndSend("orders.events",
                    "audit", "audit:" + orderId);
        });
    }
}
```

`@Transactional` and `TransactionTemplate` are **two alternative ways to declare a boundary**. Choose one based on application style; there is no need to nest them to achieve a "stronger transaction."

## 7. Example 2: Transaction Scope with `@RabbitListener`

A consumer may need to run the sequence: **receive message → validate data → publish result message → acknowledge input message**. With a listener container using a transactional channel, the publish/ack operations of this flow sit inside an AMQP transaction boundary.

We add three queues to the topology section:

```java
import org.springframework.amqp.core.*;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class ListenerTxTopology {
    @Bean
    Queue incomingQueue() {
        return QueueBuilder.durable("orders.tx.incoming")
            .deadLetterExchange("orders.tx.dlx")
            .deadLetterRoutingKey("failed")
            .build();
    }

    @Bean
    Queue processedQueue() {
        return QueueBuilder.durable("orders.tx.processed").build();
    }

    @Bean
    DirectExchange ordersTxDlx() {
        return new DirectExchange("orders.tx.dlx");
    }

    @Bean
    Queue failedQueue() {
        return QueueBuilder.durable("orders.tx.failed").build();
    }

    @Bean
    Binding failedBinding(
            @Qualifier("failedQueue") Queue failed,
            @Qualifier("ordersTxDlx") DirectExchange dlx) {
        return BindingBuilder.bind(failed).to(dlx).with("failed");
    }
}
```

On a `SimpleRabbitListenerContainerFactory`, explicitly specify the manager and transactional channel:

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.transaction.RabbitTransactionManager;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class TransactionalListenerConfig {

    @Bean("rabbitTxListenerFactory")
    SimpleRabbitListenerContainerFactory rabbitTxListenerFactory(
            ConnectionFactory connectionFactory,
            @Qualifier("rabbitTransactionManager")
            RabbitTransactionManager rabbitTxManager) {
        var factory = new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setTransactionManager(rabbitTxManager);
        factory.setChannelTransacted(true);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setPrefetchCount(1);
        factory.setDefaultRequeueRejected(false);
        return factory;
    }
}
```

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Component;

@Component
class TransactionalOrderListener {
    private final RabbitTemplate rabbitTemplate;

    TransactionalOrderListener(
            @Qualifier("transactionalRabbitTemplate")
            RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    @RabbitListener(
        queues = "orders.tx.incoming",
        containerFactory = "rabbitTxListenerFactory")
    public void onMessage(String orderId) {
        if (orderId.startsWith("invalid-")) {
            throw new IllegalArgumentException("Invalid order " + orderId);
        }
        // Use the default exchange routing key matching the target queue name.
        rabbitTemplate.convertAndSend("", "orders.tx.processed",
                "processed:" + orderId);
        // Return successfully: container performs settlement + commit.
    }
}
```

**Success flow:** broker delivers from `orders.tx.incoming` → listener processes → publishes result → container acks the delivery and commits the AMQP transaction. If the listener throws an exception, the container rolls back the AMQP operations in the transaction and then handles rejection according to configuration. Here `defaultRequeueRejected=false`, so failed messages are expected to route through the DLX into `orders.tx.failed`, provided the DLX/binding exists and the broker accepts it. Never treat committing a Rabbit transaction as proof that business code successfully updated a database.

**Do not confuse ack modes:** `AcknowledgeMode.AUTO` on the Spring container means the container acks after the handler method succeeds; it **differs from** RabbitMQ's `AcknowledgeMode.NONE`, where the broker treats the message as received without waiting for an ack. A transactional channel is incompatible with no-ack mode. If you need manual acking with `MANUAL`, you must carefully design the settlement and commit points; this example uses `AUTO` to avoid double acks.

## 8. What Happens When Business Logic Also Has a Database Transaction?

Two cases are frequently confused:

| Arrangement | Active Transaction Manager | Guarantee |
| --- | --- | --- |
| `@Transactional("rabbitTransactionManager")`, calling `JdbcTemplate` inside the method | Rabbit manager | Rabbit operations follow the Rabbit transaction; the database **does not automatically open a DB transaction** from this annotation |
| `@Transactional("dataSourceTransactionManager")`, calling `RabbitTemplate` with `channelTransacted=true` on the same thread | DB manager + Rabbit transaction synchronized with the outer transaction | **Best Efforts 1 Phase Commit (BE1PC)**; a failure window still exists if DB commits but Rabbit commit fails |
| Running two independent Spring transaction managers in nested methods | Two local transactions | No shared atomic commit/rollback; commit order and scope of each transaction must be analyzed separately |
| Transactional outbox + publisher confirms | DB transaction secures business data + outbox; relay publishes separately | Strong recoverability, though messages can duplicate; idempotency is required |

### Synchronized DB Transaction with Rabbit Pattern (BE1PC)

In this example, the **DB transaction manager** is the owner of the outer transaction; `RabbitTemplate` uses a transactional channel and Spring AMQP synchronizes the Rabbit commit when the DB transaction completes.

```java
import javax.sql.DataSource;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;

@Configuration(proxyBeanMethods = false)
class DatabaseTransactionsConfig {
    @Bean("dataSourceTransactionManager")
    DataSourceTransactionManager dataSourceTransactionManager(
            DataSource dataSource) {
        return new DataSourceTransactionManager(dataSource);
    }
}
```

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderRegistrationService {
    private final JdbcTemplate jdbcTemplate;
    private final RabbitTemplate rabbitTemplate;

    OrderRegistrationService(
            JdbcTemplate jdbcTemplate,
            @Qualifier("transactionalRabbitTemplate")
            RabbitTemplate rabbitTemplate) {
        this.jdbcTemplate = jdbcTemplate;
        this.rabbitTemplate = rabbitTemplate;
    }

    @Transactional(transactionManager = "dataSourceTransactionManager")
    public void register(String orderId) {
        jdbcTemplate.update(
            "insert into orders (id, status) values (?, ?)",
            orderId, "CREATED");
        rabbitTemplate.convertAndSend("orders.events", "accepted",
            "accepted:" + orderId);
    }
}
```

**Conditions:** the method must be called via the Spring proxy; `JdbcTemplate`/data source must belong to the active DB manager; `RabbitTemplate` must use a transactional channel on **the same thread** as the DB transaction; do not introduce `@Async` in between.

Typical sequence on success:

```mermaid
sequenceDiagram
    participant S as Service
    participant DB as DB transaction
    participant R as Rabbit transaction (sync)
    S->>DB: Begin
    S->>DB: INSERT orders
    S->>R: basic.publish (uncommitted)
    S->>DB: Commit DB
    S->>R: Commit Rabbit via synchronization
    R-->>S: Commit completes or fails
```

**Remaining failure window:** the DB commit succeeds, and then the Rabbit transaction **fails to commit** (e.g., broker or connection failure). At that point the database contains the order, while the event may not exist on the broker. Spring AMQP calls this **Best Efforts 1 Phase Commit**, not two-phase commit/XA.

Some Rabbit commit failures happen during `afterCompletion`; Spring's transaction infrastructure may only log the error without throwing an exception back to the caller. With Spring AMQP 2.3.10+, you can enable capture via `ConnectionFactoryUtils.enableAfterCompletionFailureCapture(true)` and then call `ConnectionFactoryUtils.checkAfterCompletion()` **on the same thread** after the DB transaction ends to inspect any recorded error. This is a diagnostic/recovery mechanism **after** commit, not a removal of the possibility that DB and Rabbit diverge. If used, manage its scope and handle errors properly rather than treating capture as XA.

Conversely, when the DB transaction rolls back due to an error before commit, the synchronized Rabbit transaction typically rolls back along with it. Thus BE1PC improves consistency on normal failure paths, but does not guarantee cross-system atomicity against all failures.

## 9. When High Reliability Between DB and RabbitMQ Is Needed: Transactional Outbox

For critical business flows (creating orders, payments, deducting inventory), the **transactional outbox** pattern is usually easier to recover and reason about than relying on two local transactions committing back-to-back:

```mermaid
flowchart LR
    API[Order API] --> TX[DB transaction]
    TX --> ORD[(orders)]
    TX --> OUT[(outbox_events)]
    OUT --> RELAY[Outbox relay / scheduler]
    RELAY --> PUB[RabbitTemplate]
    PUB --> EX[Exchange / Queue]
    EX --> CON[Idempotent consumer]
```

1. In **one DB transaction**, write both the business data and the outbox record (event ID, payload, pending status).
2. A relay reads incomplete outbox rows and publishes via `RabbitTemplate`. Use **publisher confirms** and, if needed, `mandatory` returns to detect broker-rejected or unroutable publishes.
3. Mark an outbox row as sent only after the relay has sufficient proof of success. If the relay crashes between publishing and marking, it may republish the same event.
4. The consumer stores/uses the **event ID to deduplicate** or ensures idempotent processing; the system embraces at-least-once delivery instead of assuming exactly-once.

Example outbox table schema:

```sql
create table outbox_events (
    event_id       varchar(64) primary key,
    aggregate_id   varchar(64) not null,
    event_type     varchar(100) not null,
    payload_json   text not null,
    published_at   timestamp null
);
```

An outbox does not force the publisher to use `RabbitTransactionManager`. For high-throughput streams, publisher confirms are usually a better fit than AMQP transactions for publish acknowledgment. **You cannot enable `tx.select` and `confirm.select` simultaneously on the same channel** in RabbitMQ. If an application has both requirements, separate strategies and channels accordingly.

## 10. Limitations That Are Easy to Misunderstand

### 10.1. "RabbitMQ transactions work just like SQL transactions"

**Incorrect.** A RabbitMQ transaction only wraps a set of AMQP operations such as publish/ack/reject; it does not roll back creating exchanges/queues/bindings, does not roll back HTTP calls, and does not create cross-DB atomicity. The *Broker Semantics* documentation describes RabbitMQ transaction semantics as closer to batching than to database ACID.

### 10.2. "A listener rollback automatically puts the message back into the queue"

**Needs distinction.** `tx.rollback` on the channel only discards uncommitted acks/rejects. After rollback, Spring AMQP's listener container **rejects** the received message; `defaultRequeueRejected=true` (the default) typically requeues it, while `false` can dead-letter it if the queue has a DLX. Continuous immediate requeues can cause a retry storm. Use bounded retries, backoff, and DLQs.

### 10.3. "Having multiple managers means having a distributed transaction"

**Incorrect.** Two `PlatformTransactionManager` beans remain two managers for two separate resource systems. Putting both annotations or nesting calls does not create an XA-compliant transaction coordinator. Commit order, failures between the two commits, and retries must be explicitly designed.

### 10.4. "`@Transactional` automatically propagates across executors and async callbacks"

**Incorrect by default.** Spring transactions are normally thread-bound. Never write the following and assume the background task still belongs to the Rabbit transaction:

```java
@Transactional(transactionManager = "rabbitTransactionManager")
public void unsafePublish(String orderId) {
    executor.execute(() ->
        rabbitTemplate.convertAndSend("orders.events",
                "accepted", "accepted:" + orderId));
    // Method may commit before the worker runs.
}
```

For async steps, use a message/queue or outbox as the handoff boundary and start a new transaction inside each worker when needed.

### 10.5. "Committing a Rabbit transaction guarantees a message cannot be duplicated"

**Incorrect.** Losing the connection after the broker commits but before the client learns the result can cause the client to retry, resulting in duplicates. A consumer that finishes writing to a DB and loses connection before acking can also receive the message again. Message IDs/event IDs, idempotency, and duplicate handling are still required.

### 10.6. "AMQP transactions are always the best-performing choice"

Transactions add `tx.select`, `tx.commit`, network round-trips, and channel synchronization; under high publish volume, publisher confirms usually provide better throughput. Decide to use transactions when you need to group AMQP operations within a specific processing boundary, then benchmark with realistic workloads.

## 11. Practice: Determining Commit/Rollback Boundaries

### Preparation

- A Spring Boot application with `spring-boot-starter-amqp`, a running RabbitMQ instance, and `RabbitTransactionsConfig` and `RabbitTxTopology` from section 5.
- For listener tests, also declare `ListenerTxTopology` and `TransactionalListenerConfig` from section 7.
- For database tests, prepare the `orders` table and JDBC manager as in section 8. Do not use production data.
- Monitor `messages_ready`, `messages_unacknowledged`, and the DLQ in the RabbitMQ Management UI; check listener and transaction error logs in the application.

| Test Case | Steps | What to Observe |
| --- | --- | --- |
| A — Publish succeeds | Call `publishTwoEvents("A01", false)` | Two messages from the two routing keys appear in `orders.tx.events` after commit |
| B — Publish rolls back | Call `publishTwoEvents("A02", true)`, catch the exception externally | No "A02" message is retained due to rollback under normal conditions |
| C — No Spring transaction | Execute two separate template calls, force an error between them | Since each call commits locally, the first publish may already exist |
| D — Listener succeeds | Send `A03` to `orders.tx.incoming` | Input message is acked; `processed:A03` arrives in `orders.tx.processed` |
| E — Listener fails | Send `invalid-A04` to `orders.tx.incoming` | Rollback then reject per policy; inspect `orders.tx.failed` |
| F — DB operation with publish | Register `A05` using DB manager and transactional template | DB write + publish under normal conditions; analyze the case where DB commits and Rabbit commit fails |
| G — Async outside transaction | Have a worker publish after the `@Transactional` method returns | The worker does not automatically join the original thread's transaction |

**To verify test B:** clear old messages from the queue **only in a test environment**, send `A02` for the first time, and match order IDs against the queue. Do not use total queue message count as sole proof if other producers/consumers are active on the queue concurrently.

**Self-check questions:**

1. Does `RabbitTransactionManager` manage `JdbcTemplate.update(...)` or `JpaRepository.save(...)`? Why or why not?
2. What conditions are needed for two `RabbitTemplate.convertAndSend(...)` calls to share one Spring-managed Rabbit transaction?
3. Why is primitive `tx.rollback` not synonymous with requeuing a received message, yet a Spring listener can requeue after an error?
4. When the database commits successfully but Rabbit commit fails in BE1PC, how can the state of the order and the message diverge?
5. Why does a transactional outbox still require an idempotent consumer and publisher confirms?
6. Can a transaction on a channel use publisher confirms at the same time?

## 12. Design Checklist

| Question | What to Verify Before Implementation |
| --- | --- |
| Who is the transaction owner? | `rabbitTransactionManager` or `dataSourceTransactionManager`/`jpaTransactionManager`? |
| Which resources does RabbitTemplate use? | Right `ConnectionFactory` and appropriate `channelTransacted` setting? |
| How does the listener handle failure? | Are `channelTransacted`, ack mode, `defaultRequeueRejected`, retries, and DLQ clear? |
| Are there effects outside RabbitMQ? | Do DB, HTTP, email/file need separate solutions: outbox, idempotency, compensation? |
| Which thread does processing run on? | Does spawning a thread lose the transaction context? |
| How are broker failures tolerated? | Handling indeterminate commit results, duplicates, bounded retries? |
| What throughput is needed? | Local AMQP tx or publisher confirms, verified by measurement? |

## 13. Official References

- [Spring AMQP — Transactions](https://docs.spring.io/spring-amqp/reference/amqp/transactions.html): `channelTransacted`, `RabbitTransactionManager`, listener rollback, BE1PC, and transaction synchronization.
- [Spring AMQP — RabbitTransactionManager API](https://docs.spring.io/spring-amqp/docs/3.1.x/api/org/springframework/amqp/rabbit/transaction/RabbitTransactionManager.html): thread-bound channels and single-`ConnectionFactory` scope.
- [Spring AMQP — ConnectionFactoryUtils API](https://docs.spring.io/spring-amqp/docs/3.1.x/api/org/springframework/amqp/rabbit/connection/ConnectionFactoryUtils.html): Rabbit resources participating in transactions and checking after-completion failures.
- [RabbitMQ — Broker Semantics](https://www.rabbitmq.com/docs/semantics): AMQP transaction scope, transactional ack/reject, and atomicity limitations.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): message confirmations and limitations combining publisher confirms with transactions.
- [Spring Framework — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html): `PlatformTransactionManager`, `@Transactional`, and Spring transaction scope.

**Takeaway:** `RabbitTransactionManager` is a **local transaction manager for RabbitMQ**. It manages the transactional channel of a single `ConnectionFactory`, not databases or other side effects at the same time. When a use case involves both business data and messaging, explicitly design rollback, commit order, outbox, idempotency, and how to handle uncertain commit outcomes.
