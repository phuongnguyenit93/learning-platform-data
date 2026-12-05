# `adviceChain` and Retry Ordering Relative to Transactions

In the **Message Retries** chapter of **SPRING_AMQP**, when **`@RabbitListener`** receives a message from RabbitMQ and fails to process it, using a retry interceptor inside **`adviceChain`** helps retry before sending the message to a DLQ. However, when the listener interacts with a database, a more critical question than retry count is: **does each retry attempt get its own transaction, or do all attempts run inside a single transaction?**

The answer depends on **advice ordering**, placement of **`@Transactional`**, whether the listener container configures **`setTransactionManager(...)`**, and choosing **stateless vs. stateful retry**. Choosing wrongly can let the final attempt succeed while the transaction still rolls back, cause infinite redeliveries, or duplicate non-DB side effects.

This lesson places retries within the **`RabbitTemplate` → exchange → queue → `@RabbitListener`** flow, describes the two distinct transaction models, covers `RetryInterceptorBuilder`, recoverers, ACK/requeue, dead-lettering, and testing transaction boundaries. The goal is not merely suppressing errors, but reliable asynchronous processing where you can explain exactly what committed and what might still be redelivered.

> **Rule:** Never add a retry interceptor to `adviceChain` and assume each attempt automatically starts a fresh transaction. First identify **the outermost interceptor**, **the transaction owner**, and **whether exceptions escape to the rollback boundary**.

## 1. Mechanisms Commonly Called “Retry”

| Mechanism | Unit being repeated | Does the broker redeliver? | When to use |
|---|---|---|---|
| **Stateless retry** | Re-invokes the listener inside one invocation | Usually **no** between attempts | Short retries; transaction lives inside the retry |
| **Stateful retry** | Tracks retry state across deliveries of the same message | **Possible** after rollback/requeue | Outer transaction must roll back before retrying |
| **Broker redelivery** | Broker re-delivers an unACKed or requeued message | **Yes** | Consumer disconnect, reject/requeue, rollback |
| **Retry queue / delay queue** | Routes message to a waiting queue then back | **Yes**, via topology | Long delays without holding consumer threads |
| **Publisher retry** | `RabbitTemplate` retries sending to the broker | Not a consumer retry | Connection/publish glitches; requires duplicate prevention |
| **Connection recovery** | Re-establishes connections/channels/consumers | Not equivalent to a business attempt | Broker or network disconnect |

**Listener `adviceChain` does not enable retries on `RabbitTemplate`.** If the publisher resends upon a lost confirm, the broker can receive the same event twice even if listener retry only runs once. Therefore, consumers must still be **idempotent**.

~~~mermaid
flowchart LR
    P["Producer<br/>RabbitTemplate"] --> E["Exchange"]
    E --> Q[("Queue")]
    Q --> C["Listener container<br/>adviceChain"]
    C --> L["@RabbitListener"]
    L --> D["Business service<br/>DB transaction"]
    D -->|"Success"| A["ACK"]
    D -->|"Transient failure"| R{"Retry policy"}
    R -->|"Retry allowed"| L
    R -->|"Exhausted"| N["Reject requeue=false"]
    N --> X["Dead-letter exchange"]
    X --> DLQ[("DLQ")]
~~~

This diagram is conceptual; the loop back to the listener can happen **within a single invocation** or **after broker redelivery**, depending on stateless vs. stateful mode.

## 2. `adviceChain` Is a Nested AOP Advice Chain

The **`adviceChain`** on a Spring AMQP listener container is an array of AOP **`Advice`** wrapping listener execution. Each advice can add retry, transactions, tracing, logging, or other checks.

In a standard AOP chain, **the first advice sits outermost**, while the last advice sits closest to the listener.

~~~text
adviceChain = [A, B, C]

A.before
  B.before
    C.before
      @RabbitListener(...)
    C.after
  B.after
A.after
~~~

### 2.1. Retry Outside Transaction: Fresh Transaction per Attempt

~~~text
adviceChain = [RETRY, TRANSACTION]

RETRY starts
  attempt 1
    BEGIN TX-1
    handler -> error
    ROLLBACK TX-1
  backoff
  attempt 2
    BEGIN TX-2
    handler -> error
    ROLLBACK TX-2
  backoff
  attempt 3
    BEGIN TX-3
    handler -> success
    COMMIT TX-3
RETRY ends
~~~

**RETRY (outer) → TRANSACTION (inner)** allows each attempt to enter a new transaction when transaction advice is re-invoked through the proper proxy/interceptor.

This layout suits **database deadlocks**, lock timeouts, or optimistic locking conflicts: a failed attempt **rolls back first**, then the next attempt starts cleanly.

### 2.2. Transaction Outside Retry: Multiple Attempts Can Share One Transaction

~~~text
adviceChain = [TRANSACTION, RETRY]

BEGIN TX
  RETRY starts
    attempt 1 -> error
    retry catches exception
    attempt 2 -> error
    retry catches exception
    attempt 3 -> success
  RETRY returns
COMMIT or ROLLBACK entire TX
~~~

**TRANSACTION (outer) → RETRY (inner)** does not create a new transaction for each attempt. If an earlier error marks the transaction **rollback-only**, a later succeeding retry **does not guarantee a successful commit**.

Moreover, an outer transaction can hold database connections/locks throughout backoff sleeps. Never conclude “the final run succeeded” solely because the method stopped throwing exceptions.

### 2.3. Spring AMQP's Special Exception: `setTransactionManager`

According to the **`AbstractMessageListenerContainer.setAdviceChain(...)`** Javadoc in **Spring AMQP 3.2**, when a container configures **`setTransactionManager(PlatformTransactionManager)`**, the framework creates **its own transaction advice and applies it first in the chain**.

Example:

~~~java
factory.setTransactionManager(jdbcTransactionManager);
factory.setAdviceChain(retryAdvice);
~~~

Conceptually, the ordering becomes:

~~~text
TRANSACTION added by listener container (OUTER)
    -> RETRY provided by application
        -> @RabbitListener
~~~

**Do not add another transaction interceptor to `adviceChain` if `setTransactionManager` is already set**: you can accidentally stack two transaction layers.

This is why the rule of thumb “just put retry first in the list so retry sits outside the transaction” is **false** for some Spring AMQP configurations. To give each attempt its own transaction, design the exact transaction boundary rather than merely reordering arguments to `setAdviceChain`.

## 3. Stateless and Stateful Retry in Relation to Transactions

### 3.1. Stateless Retry

Stateless retry keeps attempts inside **one invocation**; the interceptor catches exceptions, waits for backoff, and re-invokes the handler while retry budget remains.

Suitable when:

- The listener is not wrapped by an outer database transaction.
- A **`@Transactional`** service is invoked **inside each attempt**, through a Spring proxy.
- A failed attempt can roll back its transaction before the next attempt begins.
- Backoff is short and does not tie up consumer threads too long.

**Do not** default to stateless retry when a transaction already started **higher** than the retry interceptor and must roll back on error.

### 3.2. Stateful Retry

Stateful retry stores state by **message identity**, typically from **AMQP `messageId`** or a custom **`MessageKeyGenerator`**. When an outer transaction fails, the exception escapes so the transaction **rolls back**, and the broker/container redelivers the message. The interceptor recognizes it as the same message on the next attempt.

Therefore, stateful retry is usually better suited when **`setTransactionManager(...)`** places a transaction outside listener invocation.

**Notes:**

- `messageId` must be **stable and sufficiently unique** per message.
- The interceptor's retry state is not a permanent broker-side counter; in-memory state can be lost if the app restarts.
- When `messageId` is missing, Spring AMQP has a special fatal policy; configure and test it explicitly.
- Upon exhaustion, the **recoverer** decides whether to reject, republish, or treat as recovered.

### 3.3. Selection Table

| Architecture | Usually reasonable choice | Why |
|---|---|---|
| No transaction | Stateless | Simple, retries directly within the call |
| Listener calls a `@Transactional` service bean | Stateless | Service transaction re-opens per attempt |
| Container opens external DB transaction via `setTransactionManager` | Stateful | Rolls back before redelivery / next attempt |
| Only `channelTransacted=true` enabled | Needs separate analysis | AMQP transaction is not automatically a JDBC transaction |
| Retries after minutes/hours | Retry queue / scheduler | Avoids holding listener threads in long backoffs |
| Permanent JSON/schema error | Do not retry raw message | Reject/DLQ/quarantine |
| Batch listener grouping multiple deliveries | Use caution | May not identify which specific element failed |

## 4. DB Transactions, AMQP Transactions, and ACKs Are Different

| Mechanism | Scope | Does NOT automatically guarantee |
|---|---|---|
| **`@Transactional` on JDBC service** | Database transaction of the method | That broker ACK commits atomically with it |
| **`setTransactionManager(...)` on container** | External transaction wrapping the listener | That each inner attempt gets a fresh TX |
| **`channelTransacted=true`** | AMQP channel commit/rollback | XA atomicity between RabbitMQ and database |
| **`AcknowledgeMode.AUTO`** | Container ACKs on successful handling | That a DB transaction is created automatically |
| **`AcknowledgeMode.MANUAL`** | App ACKs/NACKs using `deliveryTag` | That retry can revoke an already-sent ACK |
| **`RabbitTransactionManager`** | Rabbit channel transactions | Managing JDBC/XA |

When **`channelTransacted=true`** is combined with an external transaction manager, Spring AMQP supports **Best Efforts One Phase Commit** coordination. This is **not an XA/distributed transaction**. If the database commits yet the broker ACK is lost, the message can still be redelivered. Consumers must use **`eventId`, idempotency keys, unique constraints, and transactions** to protect side effects.

## 5. Hands-On Example: Stateless `adviceChain` with `@Transactional` in the Service

This example targets **Spring Boot 3.x, Spring AMQP 3.x, Spring Retry 2.x**, combining RabbitMQ AMQP 0-9-1, JDBC, and H2 in a test environment.

### 5.1. Dependencies

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.retry</groupId>
    <artifactId>spring-retry</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-jdbc</artifactId>
</dependency>
<dependency>
    <groupId>com.h2database</groupId>
    <artifactId>h2</artifactId>
    <scope>runtime</scope>
</dependency>
~~~

Starter names and APIs in Spring Boot/Spring AMQP 4.x may differ; verify against your running version. Here, Spring Boot manages compatible versions.

### 5.2. `application.yml` and Demo Table

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: app_dev
    username: learn_amqp
    password: local-demo-only
  datasource:
    url: jdbc:h2:mem:retrydemo;DB_CLOSE_DELAY=-1
    username: sa
    password: ""
~~~

These are demo credentials; production must use environment variables or a secret manager. Ensure the test vhost has matching user/permissions.

Table definition used in test schema initialization (can go in **`schema.sql`** of the demo app, initialized before the listener starts):

~~~sql
CREATE TABLE handled_events (
    event_id VARCHAR(120) PRIMARY KEY
);
~~~

### 5.3. Declaring Exchange, Queue, Binding, and DLQ

~~~java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RetryTopology {
    public static final String EXCHANGE = "orders.retry.exchange";
    public static final String KEY = "orders.process";
    public static final String QUEUE = "orders.retry.q";
    public static final String DLX = "orders.retry.dlx";
    public static final String DLQ = "orders.retry.dlq";
    public static final String DEAD_KEY = "orders.failed";

    @Bean
    public Declarables resources() {
        DirectExchange exchange =
                new DirectExchange(EXCHANGE, true, false);
        DirectExchange dlx =
                new DirectExchange(DLX, true, false);

        Queue work = QueueBuilder.durable(QUEUE)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey(DEAD_KEY)
                .build();
        Queue failed = QueueBuilder.durable(DLQ).build();

        return new Declarables(
                exchange, dlx, work, failed,
                BindingBuilder.bind(work).to(exchange).with(KEY),
                BindingBuilder.bind(failed).to(dlx).with(DEAD_KEY)
        );
    }
}
~~~

Upon exhaustion and container **reject with `requeue=false`**, RabbitMQ can route the message to the DLQ if topology is valid. **A DLX does not trigger retries automatically** without a retry interceptor or dedicated retry topology.

### 5.4. Stateless Retry Interceptor in the Listener Factory

~~~java
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class StatelessRetryConfig {

    @Bean("statelessRetryFactory")
    public SimpleRabbitListenerContainerFactory statelessRetryFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();

        factory.setConnectionFactory(connectionFactory);
        factory.setConcurrentConsumers(1);
        factory.setPrefetchCount(1);

        factory.setAdviceChain(
                RetryInterceptorBuilder.stateless()
                        .maxAttempts(3)
                        .backOffOptions(200, 2.0, 1000)
                        .recoverer(new RejectAndDontRequeueRecoverer())
                        .build()
        );
        return factory;
    }
}
~~~

**`maxAttempts(3)`** = **3 total invocations** (1 initial + up to 2 retries), not 3 retries after the first. Backoff values in the builder are in **milliseconds**.

**`RejectAndDontRequeueRecoverer`** throws `AmqpRejectAndDontRequeueException` when exhausted, causing the container to reject without requeue so the broker can dead-letter it. Do not use a log-and-return recoverer when business rules require preserving unhandled messages.

This setup **does not call `setTransactionManager(...)` on the listener factory**. Transactions open inside each listener call to the service.

### 5.5. `@Transactional` Service Writing to DB and Simulating Failure

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class RecordingService {
    private final JdbcTemplate jdbc;
    private final AtomicInteger attemptCounter = new AtomicInteger();

    public RecordingService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void record(String eventId) {
        jdbc.update(
                "INSERT INTO handled_events(event_id) VALUES (?)",
                eventId
        );

        int attempt = attemptCounter.incrementAndGet();
        System.out.println("DB attempt = " + attempt);

        if (attempt <= 2) {
            throw new IllegalStateException(
                    "Simulated temporary failure"
            );
        }
    }
}
~~~

**`AtomicInteger` is only for testing a single message**, not a production retry counter. With multiple events and consumers, use meaningful business exceptions and per-message retry policies.

### 5.6. Listener Calling the Bean Through a Spring Proxy

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class RecordingListener {
    private final RecordingService service;

    public RecordingListener(RecordingService service) {
        this.service = service;
    }

    @RabbitListener(
            queues = RetryTopology.QUEUE,
            containerFactory = "statelessRetryFactory"
    )
    public void receive(String eventId) {
        service.record(eventId);
    }
}
~~~

**`@Transactional` sits on a separate `RecordingService` bean** so calls pass through the Spring proxy. If the listener called **`this.record(...)`** on the same bean expecting the proxy to open a transaction, **`@Transactional` would be bypassed due to self-invocation**.

Retry flow:

~~~text
Stateless retry advice
  attempt 1 -> RecordingService proxy -> TX-1 INSERT -> THROW -> ROLLBACK
  backoff
  attempt 2 -> RecordingService proxy -> TX-2 INSERT -> THROW -> ROLLBACK
  backoff
  attempt 3 -> RecordingService proxy -> TX-3 INSERT -> RETURN -> COMMIT
Listener returns -> container ACKs.
~~~

### 5.7. Producer Sending `eventId`

~~~java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class RetryDemoPublisher {
    private final RabbitTemplate template;

    public RetryDemoPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void publish(String eventId) {
        template.convertAndSend(
                RetryTopology.EXCHANGE,
                RetryTopology.KEY,
                eventId
        );
    }
}
~~~

In the test, call **`publish("evt-1")`** once. Once broker, queue, and H2 are ready, logs are expected to show three service calls; the **`handled_events`** table ends up with **one row `evt-1`**, because the first two `INSERT`s rolled back.

**This is an expected outcome, not an executed test run.** To prove the transaction boundary, enable transaction logs or register a `TransactionSynchronization` recording commits/rollbacks rather than only counting method calls. In production, handle duplicate `eventId` intentionally: a bare primary key can throw on redelivery after commit.

## 6. Hands-On with Stateful Retry When the Container Opens the Transaction

Now switch the architecture. The listener container attaches a **`PlatformTransactionManager`** so the transaction starts **outside** the application-supplied `adviceChain`. Per the Spring AMQP rules above, a stateless interceptor inside the transaction would catch the error and retry before the outer transaction truly rolled back.

For flows requiring rollback after every failure, consider **stateful retry**.

### 6.1. Stateful Factory + External Transaction Manager

This is an **alternative configuration** to `statelessRetryFactory`; do not run both listeners on the same queue while comparing them.

~~~java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
public class StatefulTxConfiguration {

    @Bean("statefulTxFactory")
    public SimpleRabbitListenerContainerFactory statefulTxFactory(
            ConnectionFactory connectionFactory,
            PlatformTransactionManager jdbcTransactionManager) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();

        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setConcurrentConsumers(1);
        factory.setPrefetchCount(1);

        // Container creates transaction advice outside adviceChain.
        factory.setTransactionManager(jdbcTransactionManager);
        factory.setChannelTransacted(true);

        factory.setAdviceChain(
                RetryInterceptorBuilder.stateful()
                        .maxAttempts(3)
                        .backOffOptions(500, 2.0, 5000)
                        .recoverer(new RejectAndDontRequeueRecoverer())
                        .build()
        );

        return factory;
    }
}
~~~

Here, **`jdbcTransactionManager`** is the `PlatformTransactionManager` for the active datasource. If multiple transaction managers exist, use **`@Qualifier`** to select the bean explicitly. **`setChannelTransacted(true)`** tells the Rabbit channel to use AMQP transactions; this is best-efforts coordination with the external transaction, not XA across JDBC and RabbitMQ.

**Do not manually add a transaction interceptor to `setAdviceChain`** on this factory. The container already has a transaction manager and adds its transaction advice on the outside.

### 6.2. Stateful Retry Needs a Stable `messageId`

Here we use **`messageId`** to recognize broker redeliveries of the same message. The producer sets it when sending:

~~~java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageBuilder;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

public void publishWithMessageId(
        RabbitTemplate template,
        String eventId) {
    Message message = MessageBuilder
            .withBody(eventId.getBytes(StandardCharsets.UTF_8))
            .setContentType(MessageProperties.CONTENT_TYPE_TEXT_PLAIN)
            .setContentEncoding("UTF-8")
            .setMessageId(eventId)
            .build();

    template.send(RetryTopology.EXCHANGE, RetryTopology.KEY, message);
}
~~~

This is an **example method meant to live inside a class/bean**. Every event must have a stable `messageId`; never generate a new ID per broker redelivery, never use **`deliveryTag`** as a retry key, and never share the same ID across distinct events.

If a producer omits `messageId`, configure a **`MessageKeyGenerator`** based on a unique business key such as `eventId` in payload or header. Ensure key generation is consistent and does not leak sensitive information.

### 6.3. Listener Using the Stateful Factory

~~~java
@RabbitListener(
        queues = RetryTopology.QUEUE,
        containerFactory = "statefulTxFactory"
)
public void receiveWithOuterTransaction(String eventId) {
    billingService.process(eventId);
}
~~~

This is an **illustrative method inside a Spring bean** with a `billingService` dependency. Enable this listener only after stopping/removing the stateless listener on the same queue so they do not act as competing consumers during testing.

Processing model:

~~~text
Broker delivery 1 (messageId=evt-101)
  BEGIN external TX-1 (container)
    stateful retry sees initial attempt
      calls listener -> fails
  ROLLBACK TX-1
  message is requeued/redelivered per policy

Next broker delivery (same messageId)
  BEGIN external TX-2
    stateful retry recognizes same message
      calls listener -> succeeds
  COMMIT TX-2
  container ACKs per config
~~~

With stateful retry, **each exception escapes the listener invocation**, allowing the outer transaction to roll back before the next delivery arrives. The attempt counter is retained by the interceptor per message identity so it does not loop blindly forever.

**Do not treat broker redelivery count as always equal to `maxAttempts` across all failures.** App restarts, connection timeouts, requeues, and queue types can change observed counts. Test on the exact Spring AMQP/RabbitMQ version and transaction configuration you run.

### 6.4. Missing `messageId` and Retry State

In Spring AMQP, when **stateful retry** encounters a missing `messageId`, default behavior can treat the error as **fatal to the consumer** after one attempt because the interceptor cannot track message state. Setting **`statefulRetryFatalWithNullMessageId=false`** lets the consumer stay running and reject the message per policy instead of stopping.

However, disabling fatal handling **does not substitute for identity**. The best fix is having the producer set a stable ID, or using a `MessageKeyGenerator` with a clear contract.

Stateful retry context normally lives in consumer memory. If the process restarts, that retry memory is lost. When an attempt cap must **survive restarts**, add persistent attempt storage or a well-designed retry queue strategy.

## 7. Recoverer Decides the Message's Fate After Exhaustion

Once **`maxAttempts`** runs out, **`MessageRecoverer`** decides the next step. Never assume every recoverer sends the message to the DLQ.

| Recoverer | Typical behavior | Outcome for original message |
|---|---|---|
| **`RejectAndDontRequeueRecoverer`** | Throws `AmqpRejectAndDontRequeueException` | Broker rejects without requeue; can dead-letter |
| **`RepublishMessageRecoverer`** | Publishes failed message to an error exchange | If recovery succeeds, original can be ACKed |
| **`RepublishMessageRecovererWithConfirms`** | Republishes and verifies publisher confirm | Reduces message-loss risk on republish; still needs error policy |
| **Recoverer that only logs and returns** | Error treated as recovered | Original can be ACKed, **does not auto-DLQ** |
| **Custom recoverer throwing exception** | Exception bubbles to container | Requeue/reject depends on exception type and container |

### 7.1. Difference Between Reject and Republish

~~~mermaid
flowchart TD
    E["Retry exhausted"] --> R{"Recoverer"}
    R -->|"RejectAndDontRequeue"| N["Container rejects<br/>requeue=false"]
    N --> DX["Broker DLX"]
    DX --> DQ[("DLQ")]
    R -->|"Republish"| P["RabbitTemplate publishes<br/>to error exchange"]
    P --> A["Recoverer succeeds<br/>ACK original"]
    R -->|"Log and return"| B["ACK original<br/>may lose chance to investigate"]
~~~

If you want RabbitMQ to add dead-letter headers such as **`x-death`**, use the broker reject → DLX path and verify configuration. **Republish** creates a new application-level publish, not broker dead-lettering of the original delivery.

**A recoverer that only logs and returns can cause the message to be ACKed and vanish from both the main queue and DLQ.** Choose behavior deliberately and verify empirically.

### 7.2. When Can the Broker Dead-Letter?

The source queue needs **`x-dead-letter-exchange`** (or an equivalent policy), the DLX must exist, a valid binding to the DLQ must exist, and the message must be rejected/nacked with **`requeue=false`** (or hit another dead-letter trigger). Missing topology can cause messages to be dropped.

Never delete a live queue holding data in production to fix a mismatched DLX/argument. Use proper migrations or policies.

## 8. Rollback, ACK/NACK, and `defaultRequeueRejected`

| Scenario | Database | Broker / Container |
|---|---|---|
| Listener succeeds | Commits if transaction is valid | ACKs under `AUTO` |
| Stateless attempt fails, TX in service | Attempt's TX rolls back | Retry advice can re-invoke listener internally |
| Stateful attempt fails, TX in container | Outer TX rolls back | Message can be redelivered by broker |
| Retries exhausted, recoverer rejects | Failed attempts rolled back per boundary | Rejects without requeue; DLQ if configured |
| Retries exhausted, recoverer returns normally | Depends on transaction and recovery logic | Original can be ACKed |
| DB commits yet ACK is lost | DB already changed | Broker may redeliver; needs idempotency |

**`defaultRequeueRejected`** normally defaults to **`true`**. If an unhandled exception reaches the container without other classification, the broker can requeue the message, potentially causing an infinite loop. **`AmqpRejectAndDontRequeueException`** forces rejection without requeue regardless of this default.

**`ImmediateRequeueAmqpException`** can force requeue even when default is false, yet immediate requeue introduces no delay/backoff.

**`AcknowledgeMode.AUTO`** means the container ACKs once processing is deemed successful; it differs from RabbitMQ auto-ack on receipt. With **`MANUAL`**, the listener must ACK/NACK explicitly on the right channel and delivery tag. Never ACK early expecting a retry interceptor to undo an already-sent ACK.

### 8.1. Database Transaction Is Not a Rabbit Transaction

- **`@Transactional` on a JDBC service**: rolls back database work when the method throws a qualifying exception.
- **`channelTransacted=true`**: RabbitMQ AMQP channel uses transactions on the messaging side.
- **`setTransactionManager(...)`**: container wraps the listener in an external transaction.
- **Publisher confirms**: producer learns the broker processed a publish; unrelated directly to consumer DB commits.

Even when a container uses an external transaction and `channelTransacted`, Spring AMQP mainly provides **best-efforts** coordination, not XA. When DB commits yet the broker misses the ACK, the same event can still be processed again.

### 8.2. Rollback-Only and `UnexpectedRollbackException`

With **outer transaction + inner stateless retry**, an exception on the first attempt can mark the transaction **rollback-only**. The retry interceptor catches the error and re-invokes the listener, yet subsequent attempts remain inside that same transaction.

Result: the final method call returns normally, yet **commit throws `UnexpectedRollbackException`** or the transaction rolls back. Some databases even leave a transaction unusable after a SQL error.

**Increasing `maxAttempts` will not fix a broken transaction boundary.** Ensure rollback happens before retrying, or use the stateful model with an outer transaction.

## 9. Classifying Exceptions Before Retrying

| Error | Examples | Appropriate policy |
|---|---|---|
| **Transient database** | Lock timeout, deadlock, brief connection glitch | Bounded retry, fresh TX per attempt |
| **Transient dependency** | HTTP 503, recoverable timeout | Backoff, total time limit |
| **Malformed payload** | Invalid JSON, wrong `contentType` | Do not retry raw payload; DLQ |
| **Permanent business** | Invalid order | Business error or DLQ per contract |
| **Code bug** | Unexpected NPE | Alert, do not retry endlessly |
| **Broker/channel failure** | RabbitMQ disconnect | Separate connection/container recovery |
| **Duplicate event** | Same `eventId` already committed | Skip duplicate side effects, ACK safely |

Spring Retry policies can filter exceptions, yet **`ListenerExecutionFailedException`** frequently wraps the actual error. In custom classifiers, inspect the **cause chain** rather than only comparing the wrapper class.

Never equate “the handler stopped throwing” with “the business transaction actually committed”. When a recoverer returns normally, the container may ACK even though business work never finished unless recovery semantics guarantee it.

## 10. Long Backoffs Can Stall the Entire Consumer

~~~mermaid
sequenceDiagram
    participant Q as RabbitMQ
    participant L as Listener container
    participant DB as Database
    Q->>L: Deliver event-1
    L->>DB: Attempt 1
    DB-->>L: Transient error
    Note over L: Backoff 200 ms
    L->>DB: Attempt 2
    DB-->>L: Transient error
    Note over L: Backoff 400 ms
    L->>DB: Attempt 3
    DB-->>L: Success
    L->>Q: ACK
~~~

When using **stateless retry with backoff**, the listener thread can wait inside the same invocation. If many messages fail and backoffs last tens of seconds or minutes, consumers can stop accepting new work.

For operations needing long delays, consider **retry queues, DLX/TTL, or a scheduler** instead of sleeping worker threads. When designing retry queues, cap cycles and include a DLQ/parking queue to prevent message loops.

**Prefetch** also matters: messages moved to **Unacked** at a consumer cannot be immediately reclaimed by the broker to prioritize other jobs. Watch **Ready, Unacked, consumer count, and processing latency** throughout testing.

## 11. Observing Advice Order and Actual Commits/Rollbacks

Counting “the method ran 3 times” is not enough. You must verify which transactions committed or rolled back.

| Signal | Meaning |
|---|---|
| **`eventId` / `messageId`** | Do the attempts belong to the same message? |
| **`retryCount`** | Which Spring Retry attempt is running? |
| **DB begin/commit/rollback** | Does a fresh transaction open between attempts? |
| **`TransactionSynchronizationManager`** | Is an active transaction present at this code point? |
| **`redelivered`** | Did the broker redeliver the message? |
| **Ready / Unacked** | Is the broker holding or delivering messages? |
| **DLQ depth** | Do exhausted messages follow the DLX path properly? |
| **`duplicate_skipped`** | Did the idempotent consumer handle duplicates safely? |

In development environments, you can increase logging:

~~~yaml
logging:
  level:
    org.springframework.transaction.interceptor: TRACE
    org.springframework.retry: DEBUG
    org.springframework.jdbc.support.JdbcTransactionManager: DEBUG
~~~

Depending on your version and actual bean, the transaction manager may be **`DataSourceTransactionManager`** or **`JdbcTransactionManager`**; adjust loggers accordingly. Avoid enabling sensitive `TRACE` logs in production.

### 11.1. Test Matrix

| Configuration | Transactions | Deliveries | Expected outcome |
|---|---|---|---|
| Stateless retry + inner `@Transactional` service | Separate TX per attempt | Usually 1 if no disconnect | Two rollbacks, one commit |
| Stateless retry inside outer container transaction | Can share one TX across attempts | Usually 1 before error escapes | Risk of rollback-only |
| Stateful retry + outer transaction | TX rolls back per delivery | Can span multiple deliveries | Redelivery and retry state keyed by `messageId` |
| Unbounded retry, `requeue=true` | Depends | Can be infinite | Poison loop |
| Retries exhausted + `RejectAndDontRequeueRecoverer` | Per boundary | Depends on retry type | Reject, DLX if present |
| Retries exhausted + log-only recoverer | Per boundary | Depends | Original may ACK, not in DLQ |

These are **expected models**, not executed verification results. For real systems, test on the exact Spring AMQP/RabbitMQ version, queue type, and transaction manager used in production.

## 12. Hands-On Exercises

### Exercise A — One Transaction per Attempt

1. Create a test RabbitMQ/vhost and the exchange/queue/DLQ from section 5.
2. Prepare H2 and the **`handled_events`** table.
3. Run `statelessRetryFactory` with `RecordingListener`.
4. Send **`evt-1`** once.
5. Observe three calls to `RecordingService`: first two transactions roll back, final one commits.
6. Query the table: only one `eventId` exists.
7. Explain why invoking through the Spring proxy matters.

### Exercise B — Outer Transaction and Stateless Retry

1. Create a separate factory with `setTransactionManager`.
2. Test stateless advice in this factory on test data.
3. Enable transaction logging, count begin/rollback calls, and check for rollback-only.
4. Explain why the listener can succeed on the last attempt yet the transaction still rolls back.
5. Contrast with `statefulRetryFactory`.

### Exercise C — Stateful and `messageId`

1. Publish a message carrying a stable `messageId`.
2. Make the handler fail a couple of times, then succeed.
3. Observe broker redelivery, transaction rollbacks, and retry state.
4. Publish a message without `messageId` on an isolated test vhost.
5. Study `statefulRetryFatalWithNullMessageId` and replacing it with `MessageKeyGenerator`.

### Exercise D — Comparing Recoverers

1. Make the listener always throw a transient exception.
2. Set `maxAttempts(3)`.
3. With `RejectAndDontRequeueRecoverer`, verify the message enters the DLQ.
4. In a separate test, use `RepublishMessageRecoverer` and observe that the original can get ACKed.
5. Explain why a recoverer that only logs and returns can leave the message in no queue for investigation.

### Exercise E — Duplicates and Lost ACK

1. Let the database commit succeed, then simulate losing the ACK before the broker records it.
2. Allow the message with the same `eventId` to redeliver.
3. Design an idempotency key and unique constraint so side effects occur only once.
4. Distinguish handler invocation count from actual data mutation count.

### Exercise F — Backoff and Throughput

1. Produce many messages triggering transient errors.
2. Compare long stateless retry backoff against a retry queue.
3. Measure occupied consumers, `Unacked`, `Ready`, and processing latency.
4. Propose ways to bound concurrency and prevent all workers from waiting on the same downstream.

## 13. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Adding retry to `adviceChain` assuming TX auto-resets per attempt | Attempts may share one outer TX | Identify transaction owner and advice ordering |
| Putting stateless retry inside an outer container DB TX | Rollback-only, commit failure | Choose stateful or move the boundary |
| Calling `setTransactionManager` and adding another TX advice | Unintended double transaction layers | Declare the external transaction in one place only |
| Self-invocation of a `@Transactional` method | Proxy may be bypassed | Separate beans or make transaction boundaries explicit |
| Not classifying permanent vs. transient errors | Futile retries or missed recovery | Exception classifier and bounded retry |
| Log-and-return recoverer | Message can get ACKed unhandled | Pick recoverer matching DLQ requirements |
| No DLX yet assuming reject saves messages | Messages can be discarded | Verify DLX/queue/bindings |
| Stateful retry missing `messageId` | Broken retry state or stopped container | Stable ID / `MessageKeyGenerator` |
| Holding a transaction open across long backoffs | Holds connections and locks | Separate TX per attempt or retry queue |
| Counting calls without checking commits | False conclusions on consistency | Transaction logs and DB assertions |
| `MANUAL` ACK too early expecting retry to undo it | Delivery already ACKed | ACK only after appropriate completion |
| Non-idempotent after DB commit | Redelivery duplicates side effects | `eventId` + unique constraint/transaction |

## 14. Summary

- **`adviceChain`** is the sequence of AOP advices wrapping a listener; by standard rules, **the first advice is outermost**.
- **Retry outside transaction** can create **a fresh transaction per attempt**; **transaction outside retry** can force multiple attempts to share one transaction.
- **Important Spring AMQP exception:** configuring **`setTransactionManager(...)`** on the container causes the framework to **prepend its transaction advice first**, outside the application-supplied `adviceChain`. Never add a duplicate transaction interceptor.
- **Stateless retry** usually fits when transactions open **inside each attempt**. **Stateful retry** usually fits better when an outer transaction must roll back before broker redelivery.
- **Stateful retry requires message identity**, and in-memory state is not a durable retry limit across restarts.
- **The recoverer decides the message's fate after exhaustion**: rejecting to broker DLX differs from republishing or log/ACK.
- **ACK, DB commit, AMQP transaction, and publisher confirm** are distinct signals and do not guarantee exactly-once delivery by themselves.
- A reliable system combines **`RabbitTemplate`**, **`@RabbitListener`**, exchange/queue/binding topology, bounded retries, proper transaction boundaries, DLQs, idempotency, and system observability.

### Official References

- [Spring AMQP — Resilience: Recovering from Errors and Broker Failures](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): stateless/stateful retry, `RetryInterceptorBuilder`, recoverers, `messageId`, and DLQ.
- [Spring AMQP — Transactions](https://docs.spring.io/spring-amqp/reference/amqp/transactions.html): `channelTransacted`, external transaction manager, rollbacks, and Best Efforts One Phase Commit.
- [Spring AMQP 3.2.5 — AbstractMessageListenerContainer.setAdviceChain](https://docs.spring.io/spring-amqp/docs/3.2.5/api/org/springframework/amqp/rabbit/listener/AbstractMessageListenerContainer.html): container transaction advice and ordering.
- [Spring AMQP 3.2 — RetryInterceptorBuilder API](https://docs.spring.io/spring-amqp/docs/3.2.12-SNAPSHOT/api/org/springframework/amqp/rabbit/config/RetryInterceptorBuilder.html): `maxAttempts`, `backOffOptions`, stateful/stateless.
- [Spring Integration — Ordering Advices within Advice Chain](https://docs.spring.io/spring-integration/reference/handler-advice/order.html): advice nesting rules and transaction scope.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ACK/NACK and publisher confirms.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): reject without requeue and DLQ.
