# Interaction Between Transactions, Retries, and Business Errors

## 1. Why Must These Three Mechanisms Be Designed Together?

In the **Transactions** chapter of **Spring AMQP**, moving messages through RabbitMQ is typically tied to modifying business data: reserving inventory, issuing invoices, updating order states, or recording payment results. A message travels through **exchange → binding → queue**, is handled by `@RabbitListener`, and may raise exceptions before or after data is committed.

Three questions must be answered together:

1. **Transactions:** which changes are protected and what can be rolled back?
2. **Retries:** at which layer and when do they happen, and do they re-run already-committed side effects?
3. **Business errors:** is an error an acceptable final outcome, or a failure requiring rollback, retry, or dead-lettering?

Simply adding `@Transactional` and enabling default retries can still cause serious failures. For instance, if a consumer deducts inventory and the broker connection drops before ack, RabbitMQ can redeliver the message and deduct stock a second time. Conversely, a message with a negative quantity will be retried uselessly if the application treats every exception as transient.

### Learning Objectives

- Distinguish **database** transactions, AMQP **transactional channels** (`channelTransacted`), acknowledgements, and publisher confirms.
- Predict what happens when a listener succeeds, throws an exception, the database rolls back, AMQP rolls back, or the broker redelivers.
- Classify business errors, invalid payloads, and infrastructure failures to choose between **commit, retry, reject, or DLQ**.
- Choose **stateless retry** or **stateful retry** based on transaction boundaries.
- Build an idempotent flow keyed by `operationId` with visibility into attempt counts, final outcomes, and duplicate messages.

## 2. Transaction Types Are Not Synonymous

| Mechanism | What Scope Does It Protect? | What Does It Not Guarantee? |
|---|---|---|
| Database transaction, e.g. `@Transactional` with `DataSourceTransactionManager` | Reads/writes within the same database transaction | Does not automatically place RabbitMQ acks, publishes, and external systems into one atomic commit |
| AMQP channel transaction (`channelTransacted=true`) | Publishes and acks on an AMQP channel via `tx.commit`/`tx.rollback` | Cannot roll back SQL already committed on a separate database |
| External transaction manager attached to listener container | Can coordinate ending the database and AMQP transactions via Spring synchronization | Only **best-effort one-phase commit**, not atomic XA/2PC |
| Consumer acknowledgement | Tells the broker a message has been handled at the delivery level | Does not prove business success or that external systems committed |
| Publisher confirm / return | Confirms the broker received a publish, or detects unroutable messages when configured | Does not prove a consumer processed the business logic |
| Retry | Re-invokes a failed operation per policy | Does not prevent duplicate side effects on its own; can amplify overload |

### 2.1. `channelTransacted` on `RabbitTemplate` and Listener Containers

Spring AMQP lets you enable `channelTransacted` on `RabbitTemplate` and containers. When enabled, RabbitMQ operations belong to an AMQP transaction; exceptions can cause that transaction to roll back. If a Spring transaction already exists on the matching thread, completing the AMQP transaction can synchronize with the end of that transaction.

**Do not interpret `@Transactional` as implicitly enabling AMQP transactions.** A service may roll back the database while messages have already been acked or published at the broker under independent settings.

```mermaid
flowchart LR
    A["RabbitMQ request queue"] --> B["@RabbitListener"]
    B --> C["Spring service / @Transactional"]
    C --> D[("Database")]
    B --> E["Consumer ack / Rabbit channel"]
    E --> F["RabbitMQ"]
    C -. "Error -> DB rollback" .-> D
    E -. "Ack/rollback depends on container" .-> F
```

### 2.2. Two Meanings of "Success" to Keep Separate

- **Database commit succeeded, but broker has not received ack:** if the channel/consumer dies, the message can return to the queue. The next run must recognize the earlier operation.
- **Broker confirmed publish, but receiver has not processed it:** publisher confirm only confirms delivery to the broker, not that downstream has committed.

Hence the practical target is usually **at-least-once delivery + idempotent processing**. An operation with a stable `operationId` must be safe to re-execute, even if sender or receiver fails right at commit boundaries.

## 3. Timeline: How Transactions, Exceptions, Acks, and Retries Interact

Suppose the Orders service sends `RESERVE|op-42|SKU-7|2`. A worker opens a database transaction, deducts stock, saves a reservation, and then the listener finishes.

```mermaid
sequenceDiagram
    autonumber
    participant P as Publisher / RabbitTemplate
    participant R as RabbitMQ
    participant L as @RabbitListener
    participant D as Database
    P->>R: Publish command (operationId=op-42)
    R->>L: Deliver message
    L->>D: BEGIN transaction
    L->>D: Check operationId, reserve inventory
    D-->>L: COMMIT
    alt Listener finishes, ack/tx commit reaches broker
        L-->>R: Ack/commit
    else Consumer dies or loses connection before ack
        Note over R,L: Broker may redeliver command
        R->>L: Redeliver op-42
        L->>D: Read prior result by operationId
        D-->>L: Do not reserve stock again
        L-->>R: Ack/commit
    end
```

| Failure Point | Database | What Might the Broker Do? | What Must the Application Do? |
|---|---|---|---|
| Error **before** saving changes | Uncommitted; rolled back if inside a transaction | Nack/requeue or DLQ per policy | Classify exception, bounded retry |
| Error **between** SQL statements in one transaction | Rolls back all SQL statements in the transaction | May redeliver message | Ensure operations leave no half-done state |
| Error **after DB commit, before ack** | Data already changed | May redeliver message | Use unique `operationId` to avoid repeating side effects |
| Listener throws exception yet **catches and swallows it** | May still commit if transaction was not marked rollback-only | Container sees method return normally and may ack | Only catch errors with an explicit decision: record business outcome or roll back |
| Broker connection fails during AMQP commit | DB may already be committed | Ack/publish state may be unknown | Reconcile, enforce idempotency, track metrics; do not assume exactly-once |
| Message rejected with `requeue=false` | Depends on prior handling | Dead-letter if queue has DLX, otherwise may be discarded | Know where terminal errors are tracked and handled |

> **Principle:** Transactions decide what commits or rolls back. Retries decide which operations are attempted again. Business errors decide whether to retry or terminate with a valid failure state.

## 4. Classifying Errors Before Choosing Retries

**Business errors** are domain-defined outcomes: out of stock, order already canceled, insufficient credit limit, expired promo code. They generally **do not resolve themselves** when retried immediately. Record a `REJECTED` outcome or emit a structured error event, then finish consuming the message normally.

**Permanent data/message errors** such as schema mismatches, missing required fields, or deserialization failures typically need rejection without requeue and routing to a DLQ for inspection. Invalid data must never create an infinite loop in the queue.

**Transient infrastructure errors** such as dropped database connections, downstream HTTP 503 responses, or throttling can be retried with limits, backoff, and jitter. Only retry when the operation is safe to repeat or already protected by idempotency.

| Error Category | Example | Transaction | Typically Appropriate Response |
|---|---|---|---|
| Success | Stock reserved, event recorded | Commit | Ack message |
| Terminal business outcome | Out of stock, order ineligible | Commit `REJECTED` status if audit is needed | Ack; emit `ReservationRejected` event if contract requires |
| Invalid payload | Missing `operationId`, bad format | Do not execute business logic | Reject without requeue, DLQ or quarantine channel |
| Transient failure | Database unavailable, downstream API 503 | Roll back uncommitted changes | Bounded retry with backoff; DLQ when exhausted |
| Programming bug | `NullPointerException`, broken invariant | Roll back | Isolate, alert, investigate; do not retry blindly |
| Duplicate already-completed request | Broker redelivery or producer retry | Perform no new side effect; read stored result | Ack as a successful run |
| Same ID with different payload | One `operationId` reused for two different actions | Do not apply second operation | Log conflict, route to dedicated handling |

### Why Shouldn't Every Business Rejection Throw an Exception?

If `OutOfStockException` rolls back the transaction and the broker requeues by default, **an out-of-stock message can loop indefinitely** and block other messages. If the domain needs to record "order 42 was rejected due to out of stock," that is a **valid outcome** to commit and ack, not an infrastructure fault to retry.

Conversely, if you catch `SQLException`, merely log it, and return normally, the database may roll back while the container still assumes the listener succeeded. Let **the exception propagate** or mark the transaction rollback-only and ensure the message is handled per policy.

## 5. Spring AMQP Example: Database Transaction Inside Retry

The example below uses a common strategy for event-processing services: **the listener receives and performs bounded retries; each attempt invokes a service with its own database transaction**. This makes **stateless retry** clean because the database transaction starts inside the retried callback. The container's AMQP transaction is left at default in this option; end-to-end integrity comes from database transactions and idempotency.

### 5.1. Dependencies and Connectivity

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
    <groupId>org.springframework.retry</groupId>
    <artifactId>spring-retry</artifactId>
</dependency>
```

Use Spring Boot's BOM to manage versions, add the appropriate database driver, and configure a `DataSource` in real environments. Development example:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
```

Do not use the `guest` account or sample passwords in production; RabbitMQ typically restricts `guest` to local connections.

### 5.2. Exchange, Queue, Bindings, and Dead-Lettering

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
public class ReserveMessagingTopology {
    public static final String EXCHANGE = "stock.reserve.exchange";
    public static final String QUEUE = "stock.reserve.commands";
    public static final String KEY = "stock.reserve";
    public static final String DLX = "stock.reserve.dlx";
    public static final String DLQ = "stock.reserve.failed";
    public static final String DEAD_KEY = "stock.failed";

    @Bean
    DirectExchange reserveExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    DirectExchange reserveDlx() {
        return new DirectExchange(DLX, true, false);
    }

    @Bean
    Queue reserveQueue() {
        return QueueBuilder.durable(QUEUE)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey(DEAD_KEY)
                .build();
    }

    @Bean
    Queue reserveDlq() {
        return QueueBuilder.durable(DLQ).build();
    }

    @Bean
    Binding reserveBinding(
            @Qualifier("reserveQueue") Queue queue,
            @Qualifier("reserveExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with(KEY);
    }

    @Bean
    Binding reserveDeadBinding(
            @Qualifier("reserveDlq") Queue queue,
            @Qualifier("reserveDlx") DirectExchange dlx) {
        return BindingBuilder.bind(queue).to(dlx).with(DEAD_KEY);
    }
}
```

In systems where queues already exist, `x-dead-letter-exchange` and `x-dead-letter-routing-key` must match the existing queue on the broker; otherwise redeclaring the queue will fail with inequivalent arguments. Production systems often manage DLX policies via RabbitMQ policies instead of hardcoding every parameter in code.

### 5.3. Listener: Returning Normally When Business Logic Has an Outcome

```java
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

record ReserveCommand(String operationId, String sku, int quantity) {
    static ReserveCommand parse(String payload) {
        String[] fields = payload.split("\\|", -1);
        if (fields.length != 3 ||
                fields[0].isBlank() || fields[1].isBlank()) {
            throw new IllegalArgumentException("INVALID_FORMAT");
        }
        try {
            return new ReserveCommand(
                    fields[0], fields[1], Integer.parseInt(fields[2]));
        } catch (NumberFormatException ex) {
            throw new IllegalArgumentException("INVALID_QUANTITY", ex);
        }
    }
}

@Component
public class ReserveCommandListener {
    private final ReserveUseCase useCase;

    public ReserveCommandListener(ReserveUseCase useCase) {
        this.useCase = useCase;
    }

    @RabbitListener(
            queues = ReserveMessagingTopology.QUEUE,
            containerFactory = "reserveListenerFactory")
    public void handle(String payload) {
        ReserveCommand command;
        try {
            command = ReserveCommand.parse(payload);
        } catch (IllegalArgumentException malformed) {
            // Do not infinitely requeue an unparseable message.
            throw new AmqpRejectAndDontRequeueException(
                    "Malformed reserve command", malformed);
        }

        ReserveOutcome result = useCase.reserveOnce(command);
        // ACCEPTED, REJECTED, and DUPLICATE are all determined outcomes.
        // Return normally so the container can ack.
        System.out.printf("operation=%s status=%s%n",
                command.operationId(), result.status());
    }
}

record ReserveOutcome(String status, String reason) {}
```

Do not use `System.out` as production logging: the example only prints status for illustration. In practice, use structured logging/tracing with `operationId`, final status, and error details scrubbed of sensitive data. `ReserveUseCase` is a separate Spring bean so the `@Transactional` proxy activates properly when the listener calls it.

### 5.4. Service: One Database Transaction Per Attempt

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ReserveUseCase {
    private final ReservationRepository repository;

    public ReserveUseCase(ReservationRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public ReserveOutcome reserveOnce(ReserveCommand command) {
        // Repository implementation uses a DB transaction, unique operation_id,
        // and conditional lock/UPDATE so two workers do not reserve stock twice.
        return repository.applyOnceAtomically(command);
    }
}

// Port describing the repository contract; implement with real JDBC/JPA.
interface ReservationRepository {
    ReserveOutcome applyOnceAtomically(ReserveCommand command);
}
```

Contract of `applyOnceAtomically`:

1. Create or lock a record by `operation_id` inside the database transaction.
2. If a prior result exists with **the same payload**, return that result; do not deduct inventory again.
3. If `operation_id` already exists with a different payload, return a controlled conflict error.
4. If quantity is domain-invalid or stock is insufficient, record `REJECTED` and commit.
5. If valid, deduct stock, create the reservation, and record `ACCEPTED` **within the same transaction** and commit.
6. If the database is unreachable, let an exception recognized as transient propagate so the transaction rolls back and retries.

Sample schema and conditional inventory update:

```sql
CREATE TABLE processed_commands (
    operation_id    VARCHAR(100) PRIMARY KEY,
    sku             VARCHAR(100) NOT NULL,
    quantity        INTEGER NOT NULL,
    status          VARCHAR(20) NOT NULL,
    reason          VARCHAR(200),
    reservation_id  VARCHAR(100),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- After acquiring ownership of operation_id in the same DB transaction:
UPDATE inventory
SET available = available - :quantity
WHERE sku = :sku
  AND available >= :quantity;

-- If updated row count = 0: store REJECTED/OUT_OF_STOCK.
-- If updated row count = 1: create reservation and store ACCEPTED.
-- Transaction must enclose both updating inventory and writing processed_commands.
```

**Note:** The schema and SQL above describe the processing protocol; you must implement row locking, conflict handling on inserting `operation_id`, and row-count checks to avoid races between two consumers. Calling `exists(operationId)` and then proceeding is insufficient. The exact same `operationId` must be preserved across publisher retries, broker redeliveries, and DLQ replays.

### 5.5. Retries with Error Classification; Dead-Letter When Exhausted

In this approach, the DB transaction starts **inside** the retried listener invocation. We can use **stateless retry** configured to retry only an application-defined transient exception type. Format errors and domain errors are not retried.

```java
// Retryable exception raised by the repository adapter layer when
// the DB connection or dependency is temporarily unavailable.
public class TransientReserveException extends RuntimeException {
    public TransientReserveException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

```java
import java.util.Map;
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.retry.backoff.ExponentialBackOffPolicy;
import org.springframework.retry.interceptor.RetryOperationsInterceptor;
import org.springframework.retry.policy.SimpleRetryPolicy;

@Configuration
public class ReserveConsumerConfiguration {

    @Bean
    RetryOperationsInterceptor reserveRetryAdvice() {
        SimpleRetryPolicy policy = new SimpleRetryPolicy(
                3,
                Map.of(TransientReserveException.class, true),
                true); // traverse cause chain when exception is wrapped by listener

        ExponentialBackOffPolicy backoff = new ExponentialBackOffPolicy();
        backoff.setInitialInterval(250);
        backoff.setMultiplier(2.0);
        backoff.setMaxInterval(2_000);

        return RetryInterceptorBuilder.stateless()
                .retryPolicy(policy)
                .backOffPolicy(backoff)
                .recoverer(new RejectAndDontRequeueRecoverer())
                .build();
    }

    @Bean
    SimpleRabbitListenerContainerFactory reserveListenerFactory(
            ConnectionFactory connectionFactory,
            RetryOperationsInterceptor reserveRetryAdvice) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(
                org.springframework.amqp.core.AcknowledgeMode.AUTO);
        factory.setDefaultRequeueRejected(false);
        factory.setAdviceChain(reserveRetryAdvice);
        return factory;
    }
}
```

In this example:

- `maxAttempts=3` means at most **3 executions**: the initial attempt plus two retries.
- `TransientReserveException` is recognized as retryable even when wrapped in `ListenerExecutionFailedException`.
- Other exceptions go straight to the recoverer without unnecessary retries. `RejectAndDontRequeueRecoverer` instructs the container to reject with `requeue=false`.
- If the request queue has a properly configured DLX, the broker moves rejected messages to the DLQ. Without a dead-letter route, messages can be discarded.
- Neither `channelTransacted` nor an external transaction manager is enabled on this factory; the DB transaction in `ReserveUseCase` completes per attempt.

Translating database exceptions into `TransientReserveException` must happen in the repository/service adapter based on actual error types—**do not** wrap every exception as transient. When a business error returns `REJECTED` normally, the worker does not need to throw an exception.

If the system requires the transaction to start **before the retry advice** or must roll back the AMQP channel with an outer transaction, the stateless setup above is no longer the right default; see stateful retry in the next section.

## 6. When the Transaction Sits Outside the Callback: Stateful Retry

Spring AMQP supports configuring a `PlatformTransactionManager` on the listener container and synchronizing it with an AMQP transaction (`channelTransacted=true`). This helps when database commit errors must also affect message handling. However, because the outer transaction must roll back as soon as an attempt throws an exception, retrying repeatedly **within the same failed transaction** is unsafe.

**Stateful retry** is more appropriate when exceptions must escape to the container, trigger rollback, and track retry counts across broker redeliveries of the same message. It requires a stable **message identity**, usually taken from the AMQP `messageId` property.

Illustrative configuration **completely replacing** the factory in section 5:

```java
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.retry.interceptor.StatefulRetryOperationsInterceptor;
import org.springframework.transaction.PlatformTransactionManager;

@Bean
StatefulRetryOperationsInterceptor statefulReserveRetry() {
    return RetryInterceptorBuilder.stateful()
            .maxAttempts(3)
            .backOffOptions(250, 2.0, 2_000)
            .recoverer(new RejectAndDontRequeueRecoverer())
            .build();
}

@Bean
SimpleRabbitListenerContainerFactory transactionalReserveFactory(
        ConnectionFactory connectionFactory,
        @Qualifier("transactionManager")
        PlatformTransactionManager databaseTransactionManager,
        StatefulRetryOperationsInterceptor statefulReserveRetry) {

    SimpleRabbitListenerContainerFactory factory =
            new SimpleRabbitListenerContainerFactory();
    factory.setConnectionFactory(connectionFactory);
    factory.setTransactionManager(databaseTransactionManager);
    factory.setChannelTransacted(true);
    // Stateful retry relies on the broker redelivering remaining attempts;
    // the recoverer explicitly rejects without requeue once attempts are exhausted.
    factory.setDefaultRequeueRejected(true);
    factory.setAdviceChain(statefulReserveRetry);
    return factory;
}
```

**Do not attach both factories to the same listener.** When using this approach, the annotation must point to `containerFactory = "transactionalReserveFactory"`. The `transactionManager` bean in the example is the existing **database** transaction manager; do not replace it with `RabbitTransactionManager` assuming it manages the database as well.

When sending messages for **stateful retry**, explicitly set `messageId`:

```java
import java.util.UUID;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

void publish(RabbitTemplate template, String payload) {
    template.convertAndSend(
            ReserveMessagingTopology.EXCHANGE,
            ReserveMessagingTopology.KEY,
            payload,
            message -> {
                message.getMessageProperties()
                        .setMessageId(UUID.randomUUID().toString());
                return message;
            });
}
```

`messageId` represents the **AMQP message identity for stateful retry to recognize redeliveries**. `operationId` represents the **business operation identity for idempotency to recognize producer retries or new messages**. The two identifiers are not interchangeable: a republish may have a fresh `messageId` yet must keep the same `operationId`.

Stateful retry comes with essential operational conditions:

- Messages missing `messageId` can be treated as fatal under default interceptor/container settings. If the producer cannot guarantee message IDs, design a suitable `MessageKeyGenerator` and configure null-ID handling carefully.
- Because each failure can trigger rollback and broker redelivery, backoff/retry behavior differs from sequential in-invocation retries. Measure redeliveries and avoid continuous requeue storms.
- In the stateful example, `defaultRequeueRejected=true` lets the broker redeliver while attempts remain; once exhausted, `RejectAndDontRequeueRecoverer` throws `AmqpRejectAndDontRequeueException` to finish by rejecting without requeue. Setting `defaultRequeueRejected=false` upfront can send the message to the DLQ after the very first rollback, before stateful retry gets a chance to run.
- Ensure the application does not place a transaction manager outside the callback and then swallow exceptions, misleading the container into thinking work succeeded.

### 6.1. Best-Effort One-Phase Commit Is Not XA

When a container uses an external database transaction manager and `channelTransacted=true`, Spring AMQP attempts to synchronize the database and RabbitMQ. Yet the two commits do not happen inside a single atomic distributed transaction. For example, **database commit succeeding while the subsequent AMQP commit fails** can still occur.

Some Spring AMQP versions support diagnosing failures during transaction synchronization via `ConnectionFactoryUtils.enableAfterCompletionFailureCapture(true)` and `ConnectionUtils.checkAfterCompletion()` per the documentation, though observing the failure does not automatically roll back an already-committed database. Never use a single transaction manager across multiple resources while neglecting outbox/inbox and idempotency.

### 6.2. `RabbitTransactionManager` Only Manages Rabbit Resources

`RabbitTransactionManager` manages AMQP transactions for a single RabbitMQ connection factory. It **does not automatically manage JDBC/JPA transactions**. If a workflow must modify a database and emit messages reliably, evaluate **transactional outbox**:

```mermaid
sequenceDiagram
    participant C as Command handler
    participant D as Database
    participant O as Outbox relay
    participant R as RabbitMQ
    C->>D: BEGIN
    C->>D: Write order status + outbox event
    D-->>C: Atomic COMMIT within one DB
    O->>D: Read unpublished events
    O->>R: Publish event with publisher confirms
    R-->>O: Confirm
    O->>D: Mark as published
    Note over O,D: Relay may duplicate publish if it crashes before marking
    Note over R,D: Consumer needs inbox/idempotency
```

An outbox resolves the case where the database committed but the message was not yet published, in exchange for handling duplicate relay sends and safe idempotent consumption. Publisher confirms show the broker accepted a publish, not that downstream business processing completed.

## 7. Sources of Requeue and How to Prevent Infinite Retries

In a listener container, when an exception escapes, the requeue decision depends on `defaultRequeueRejected` (typically `true` by default), special exceptions, retry advice, and error handler rules.

| Scenario | Typical Behavior |
|---|---|
| Listener succeeds and returns normally | Container acks per `AcknowledgeMode.AUTO` or commits if using a transactional channel |
| Listener fails; `defaultRequeueRejected=true` | Message can be requeued, causing a loop if the error persists |
| Listener fails; `defaultRequeueRejected=false` | Message is rejected without requeue and can reach DLX/DLQ |
| Throws `AmqpRejectAndDontRequeueException` | Requests reject without requeue, even when default config requeues |
| Throws `ImmediateRequeueAmqpException` | Requests requeue per Spring AMQP policy |
| Retry advice exhausted and `RejectAndDontRequeueRecoverer` runs | Rejects without requeue so the broker dead-letters if a DLX exists |
| Recoverer **swallows error and treats as handled** | Message may be acked; broker will not route it to DLX via rejection |

For conversion errors occurring **before calling the listener**, Spring AMQP provides `ConditionalRejectingErrorHandler` to classify unrecoverable errors; exact policies depend on version and configuration. Do not write code assuming every parse error reaches your business handler.

**Three distinct layers of retry:**

1. **Application-level retry inside a method:** easy to control, provided the transaction has not already been marked rollback-only and repeated steps are safe.
2. **Spring Retry advice wrapping the listener:** stateless retries within a single invocation; stateful tracks attempts by message identity to support rollback/redelivery.
3. **Broker redelivery or delayed retry queues:** the message returns to consumers after nack/requeue or DLX/TTL routing; attempt counts and delays must be bounded to prevent hot loops.

To delay retries via the broker, you can use a retry queue with TTL and a DLX routing back to the main queue or a dedicated delay setup. Design carefully to avoid infinite cycles on malformed data; track attempt counts and move permanently to a **parking lot DLQ** after the limit.

## 8. Common Mistakes Combining `@Transactional` and Retries

### 8.1. Swallowing Exceptions and Causing the Message to Be Acked

```java
@RabbitListener(queues = "stock.reserve.commands")
public void riskyHandler(String body) {
    try {
        businessService.reserve(body);
    } catch (Exception ex) {
        // Wrong: log and return normally.
        // Consumer may ack even without a valid business outcome.
    }
}
```

If a business operation fails unresolved, let an appropriate exception escape for retry/DLQ handling. Return normally only once a contract-compliant **final state** has been recorded.

### 8.2. Assuming `@Transactional` Rolls Back Every Exception

By default Spring AOP transactions roll back on `RuntimeException` or `Error`; checked exceptions may require `rollbackFor` rules or tailored transaction attributes. For container transaction advice, Spring AMQP provides `ListenerFailedRuleBasedTransactionAttribute` to inspect the **root cause** inside `ListenerExecutionFailedException` when configuring conditional rollback. Never specify `noRollbackFor` merely to "stop message retries," as that can commit partial intermediate data.

### 8.3. Retrying When the Transaction Is Already Broken

Suppose a transaction outside the retry interceptor was already marked rollback-only by the database. Stateless retries inside that same transaction will keep failing—or worse, appear to succeed before commit throws `UnexpectedRollbackException`. Put the transaction inside **each individual attempt** or use **stateful retry** so the container rolls back across deliveries.

### 8.4. Sending Business Errors to the DLQ Without Persisting State

If `OUT_OF_STOCK` is a valid decision, dead-lettering the message without updating the order leaves the order stuck in `PENDING` forever. It is better to commit `REJECTED` with a reason and emit the proper business outcome. DLQs should be reserved for errors **that cannot be handled under the current contract** or transient errors that exhausted retries.

### 8.5. Believing Retries Guarantee Exactly-Once Behavior

A message can complete its database work and still be redelivered due to a lost ack. `@Transactional` only guarantees atomicity inside the database it manages; you need **unique operation ID + transaction + conditional update** so duplicates become no-ops or return the stored outcome.

## 9. Idempotency, Controlling Side Effects, and Outbox

### 9.1. Distinguishing `messageId`, `correlationId`, and `operationId`

- `messageId` is the AMQP message identity, useful for stateful retry across deliveries.
- `correlationId` pairs request–reply messages in RPC flows.
- `operationId` is the business operation identity remaining stable across retries, requeues, and replays.

In the inventory reservation example, `op-42` must always stay tied to the exact SKU, quantity, and source request. When the same ID appears a second time, the worker returns the stored outcome. When the same ID is reused with a different SKU or quantity, the worker must report a conflict rather than applying unintended mutations.

### 9.2. When Side Effects Exist Outside the Database

Sending emails, calling payment gateways, or making downstream HTTP calls **do not roll back automatically** just because a database transaction later throws an exception. Depending on the domain, design partner-side idempotency keys, outbox, inbox, intermediate states, reconciliation, or compensation (sagas). Placing slow network calls inside a database transaction also holds locks longer, increasing latency and deadlock risk.

### 9.3. Retention Window for Deduplication Keys

Retention of `operationId` must exceed the total effective retry window: publisher retries, queue TTLs, delayed retries, DLQ replays, and manual reconciliation windows. Purging too early makes an old message look brand new, causing duplicate side effects.

## 10. Observability and Intentional Fault Testing

### Metrics to Measure

| Source | Metrics / Logs Needed |
|---|---|
| `RabbitTemplate` publisher | Publish succeeded/failed, confirms, returns, routing key, `operationId`, and `messageId` |
| RabbitMQ | `ready`, `unacked`, publish/deliver/ack rates, redelivery count, DLQ depth, consumer count |
| Spring Retry | Attempt number, classified error, backoff, exhausted/recoverer, total retries per queue |
| Database transaction | Commit/rollback rate, deadlocks, constraint conflicts, p95/p99 latency |
| Business | `ACCEPTED`/`REJECTED`/`DUPLICATE`, unique operations, side effect count, pending/unknown state |

### Test Scenarios

1. **Business rejection:** send an order with quantity exceeding stock; confirm `REJECTED` is persisted, listener acks, and **no retry** occurs.
2. **Transient database error:** simulate a repository connection error; verify each attempt rolls back individually, backs off, and stops at three attempts with section 5's config.
3. **Malformed payload:** send missing fields; confirm the message does not loop infinitely and routes to the DLQ if configured.
4. **Crash after DB commit, before ack:** use fault injection in a test environment; let RabbitMQ redeliver and verify stock is not deducted a second time.
5. **Concurrent duplicates:** deliver the same `operationId` in two messages to two consumers; verify unique constraints/transactions create only one reservation.
6. **AMQP commit failure after DB commit:** observe indeterminate states and reconciliation steps; do not assume the database rolled back just because the broker failed.
7. **Stateful retry:** verify `messageId` is assigned and attempt counts persist across redeliveries; test a message missing its ID in a test environment to observe handling policy.
8. **DLQ replay:** fix the infrastructure fault and replay messages preserving `operationId`; confirm no duplicate side effects occur.

### Self-Check Questions

1. Why aren't a database rollback and an AMQP rollback automatically one atomic transaction?
2. Should an "out of stock" error throw an exception to requeue or record a `REJECTED` state? When might you choose differently?
3. Why is stateless retry generally unsuitable when a transaction is opened **outside** the retry callback?
4. Even with `channelTransacted=true` and an external transaction manager, why is idempotency still required?
5. How does `RejectAndDontRequeueRecoverer` differ from a recoverer that only logs and ignores errors regarding DLQ routing?
6. If a worker succeeds and then crashes before acking, what information must be stored so the next attempt is safe?

## 11. Official References for Implementation

- [Spring AMQP Reference — Transactions](https://docs.spring.io/spring-amqp/reference/amqp/transactions.html): `channelTransacted`, database-synchronized transactions, conditional rollback, `RabbitTransactionManager`, and best-effort one-phase commit.
- [Spring AMQP Reference — Resilience, Recovering from Errors and Broker Failures](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): stateless/stateful retry, `RetryInterceptorBuilder`, `MessageRecoverer`, and error handling.
- [Spring AMQP Reference — Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html): `ConditionalRejectingErrorHandler`, pre-listener exceptions, and rejection behavior.
- [Spring AMQP Reference — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): `acknowledgeMode`, `channelTransacted`, requeue and container settings.

**Takeaway:** Transactions decide **which data commits**, retries decide **what gets re-attempted**, and business error policies decide **when a message has reached a final outcome**. In Spring AMQP, combining `RabbitTemplate`, `@RabbitListener`, queues, bindings, acknowledgements, retries, and dead-lettering is only reliable when implementers define accurate **transaction boundaries**, separate non-retryable errors from transient ones, and use **durable idempotency** to handle redeliveries safely.
