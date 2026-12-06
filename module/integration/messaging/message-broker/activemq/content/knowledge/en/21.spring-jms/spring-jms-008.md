# ErrorHandler, Exceptions in Listeners, and Their Impact on Redelivery

> **Chapter:** Spring JMS  
> **Scope:** Spring Framework JMS / Spring Boot with Apache ActiveMQ Classic or Artemis. Main examples follow Spring Boot 3.x, Spring Framework 6.x, and `jakarta.jms`; if your application uses Spring 5 / Boot 2, switch to `javax.jms` and compatible clients.  
> **Goal:** Understand how exceptions from `@JmsListener` travel through the adapter, container, transaction, and broker; distinguish container `ErrorHandler` from method-level `JmsListenerErrorHandler`; configure rollback/redelivery/DLQ, observe errors, and build safe consumers for DB processing.

## 1. Scenario: The Listener Throws an Exception Yet the Message Still Disappears

A listener handles invoice-creation commands:

```java
@JmsListener(destination = "billing.commands")
public void onInvoice(String orderId) {
    invoiceService.createInvoice(orderId);
    // May throw DataAccessException or RuntimeException.
}
```

The author expects: "If the method throws an exception, ActiveMQ will redeliver." That is **not always true**. In Spring JMS, you must examine:

1. Which **acknowledgment/transaction mode** the container uses to receive messages.
2. Whether the exception **escapes the listener adapter** so the container sees it.
3. Whether the container performs `acknowledge`, `recover`, `commit`, or `rollback` when the listener exits.
4. Whether the broker/client defines a **redelivery policy**, delay, attempt limit, and DLQ.
5. Where `ErrorHandler`s are attached and whether any of them turn the exception into a "successful" outcome.

An `ErrorHandler` that merely logs **does not mean** "tell the broker to retry." A `try/catch` inside the listener that returns normally **can cause the container to commit/ack a failed business delivery**.

### 1.1. Error Flow Diagram

```mermaid
flowchart TD
    B["Broker dispatches message"] --> C["Spring listener container<br/>Session + Consumer"]
    C --> A["Messaging adapter<br/>convert + resolve arguments"]
    A --> M["@JmsListener method"]
    M --> D{"How does method/adapter<br/>exit?"}
    D -->|"Normally"| OK["Container commits/acks<br/>per mode"]
    D -->|"Exception escapes"| FAIL["Container handles failure<br/>rollback/recover if configured"]
    FAIL --> EH["Container ErrorHandler<br/>observe/log/metrics"]
    FAIL --> R["Provider/broker redelivery policy"]
    R --> RET["Redelivered on another attempt"]
    R --> DLQ["DLQ when threshold exceeded<br/>and dead-letter policy exists"]
    OK --> FIN["Broker considers delivery complete"]
```

This diagram shows the **semantic** success/failure paths, not an absolute guarantee of internal ordering across all Spring/provider versions. Specifically, whether the container rolls back depends on mode and transaction ownership.

**Core principle throughout this lesson:** for consumers with important side effects, prefer **container-managed transacted Sessions**, let unhandled errors **escape the listener**, let broker/client policies drive redelivery, and make business handlers **idempotent**.

## 2. Three Boundaries to Separate: Exceptions, Acknowledgment, and Redelivery

| Boundary | Deciding Component | Practical Meaning |
|---|---|---|
| Business code exception | Listener, adapter, and method error hook | Did execution return normally or report failure? |
| Ack/rollback of current delivery | Spring listener container + JMS Session/transaction manager | Does the broker consider the message done or eligible for redelivery? |
| Delay / attempts / DLQ | JMS provider and Classic/Artemis broker policy | When to retry, how many times, and where it lands afterward? |

Spring's `ErrorHandler` is **not** an API commanding ActiveMQ to "retry N times." It is an observation/handling hook **after a failure enters the container's error path**. For reliable redelivery, preserve proper **transaction/acknowledgment semantics**.

### 2.1. A Java Exception Does Not Automatically Become a JMS Rollback

```java
try {
    businessService.process(orderId);
} catch (RuntimeException ex) {
    log.error("process failed", ex);
    // Not rethrown: method exits normally.
}
```

When the container manages a transacted Session, from the listener adapter's perspective this looks like a **successful** invocation. The container may `commit()` the JMS transaction and the message will never be redelivered, even though business side effects failed.

Conversely:

```java
try {
    businessService.process(orderId);
} catch (RuntimeException ex) {
    log.warn("process failed; request rollback", ex);
    throw ex; // Let container see the failure.
}
```

When the container uses a local JMS transaction, the escaping exception signals the container to roll back; the message can then redeliver per policy.

### 2.2. When Should You Catch an Exception Without Rethrowing?

Only when the application has **definitively resolved** the message according to contract, for example:

- A duplicate `eventId` is already recorded in the DB and no further side effect is needed.
- The command targets an already-cancelled entity and business policy dictates audited skip.
- An invalid message has been **durably** persisted to a separate quarantine via an atomic/reconcilable mechanism and business rules confirm skipping.

**Never** catch and ignore errors just to keep logs clean or avoid the DLQ. If work must be retried, let the exception escape after logging at the right layer; if work cannot be retried, establish an explicit reject/poison/quarantine decision.

## 3. How AUTO_ACKNOWLEDGE, CLIENT_ACKNOWLEDGE, and Transacted Sessions Differ

This determines whether a Java exception actually triggers redelivery.

| Receive Mode | On Listener Success | On Listener Exception | Recommendation |
|---|---|---|---|
| `AUTO_ACKNOWLEDGE` in `DefaultMessageListenerContainer` | Provider/container auto-acks per container mechanics | In DMLC, the message may already be acked **before listener execution**; no reliable redelivery just from throwing | Do not use as a retry mechanism for critical DB work |
| `DUPS_OK_ACKNOWLEDGE` | Lazy/deferred ack per JMS/provider | Do not build rollback guarantees on exceptions; duplicates/ack timing depend on provider | Use only when looser semantics are acceptable |
| `CLIENT_ACKNOWLEDGE` | DMLC can ack after listener succeeds | Supports Spring `recover`/best-effort redelivery, but depends on lifecycle/provider | Use only if Session scope is understood; transactions are usually preferred |
| `sessionTransacted=true` | Container `commit()`s after listener succeeds | Container `rollback()`s when failure escapes; message may redeliver | **Practical default** when retry is needed |
| JTA/XA managed by transaction manager | Follows global transaction and enlistment | Rollback governed by transaction manager rules | Use only when XA and recovery are truly configured |

**Note on DMLC:** In Spring's `DefaultMessageListenerContainer`, `AUTO_ACKNOWLEDGE` can acknowledge before invoking the listener. Do not extrapolate from plain JMS `MessageListener` behavior across providers to assume Spring DMLC will redeliver when a method throws. Always verify your container and version behavior.

### 3.1. What Does `sessionTransacted=true` Change?

```java
DefaultJmsListenerContainerFactory factory =
        new DefaultJmsListenerContainerFactory();

factory.setSessionTransacted(true);
```

With a **container-owned local JMS transaction**:

1. Container receives the message in a transacted Session.
2. Listener executes business logic.
3. On normal completion, container calls `Session.commit()`.
4. On listener/adapter failure, container calls `Session.rollback()`.
5. Broker/client applies the redelivery policy to the uncommitted message.

This is a **JMS transaction** boundary, not a JDBC transaction. Even if the listener calls a `@Transactional` DB service, Spring may still be running **two independent local transactions**.

### 3.2. Why Doesn't `CLIENT_ACKNOWLEDGE` Equal Per-Message Commit?

In JMS, `Message.acknowledge()` is **Session-scoped** by specification, not restricted to the single Java object being called. Calling `acknowledge()` manually from another thread while Spring manages the Session causes races and cross-acknowledgments. With `@JmsListener`, let the container manage acks/transactions instead of calling `acknowledge()` ad hoc.

## 4. Two ErrorHandler Types in Spring JMS: Very Easy to Confuse

Spring offers at least two error-handling hooks for annotated listeners:

| Name | Package / Type | Scope | What It Can Do | What Not to Expect |
|---|---|---|---|---|
| **Container `ErrorHandler`** | `org.springframework.util.ErrorHandler` | Errors escaping the listener/container invocation and reported by the container | Log, metrics, alerting; observe root cause | Does not replace broker policy; signature lacks message payload and Session |
| **Method `JmsListenerErrorHandler`** | `org.springframework.jms.listener.adapter.JmsListenerErrorHandler` | Errors within the `@JmsListener` adapter invocation path | Inspect Spring `Message<?>`, return a fallback/reply value, or rethrow the exception | Returning normally does not automatically roll back |

The crucial difference lies in **the method parameters and how exceptions propagate**.

### 4.1. Container ErrorHandler Only Receives `Throwable`

```java
import org.springframework.util.ErrorHandler;

ErrorHandler logging = error -> {
    // No JMS Message or Session parameter here.
    logger.error("Unhandled JMS listener exception", error);
};
```

This hook records failures **that already escaped the callback**. In a transacted listener container, rollback/ack is handled by the container and transaction mode; never throw a new exception from `ErrorHandler` trying to "force the broker to retry."

### 4.2. Method JmsListenerErrorHandler Receives Spring Message and Exception

```java
import org.springframework.jms.listener.adapter.JmsListenerErrorHandler;
import org.springframework.jms.listener.adapter.ListenerExecutionFailedException;

JmsListenerErrorHandler methodHandler = (message, exception) -> {
    logger.error("Listener invocation failed", exception);
    throw exception;
};
```

Here `message` is a **Spring Messaging `Message<?>`** built by the adapter, not directly a raw `jakarta.jms.Message`. The method handler may handle the error and **return normally**, in which case the adapter treats the invocation as resolved and the container never sees a failure to roll back. If redelivery is required, **rethrow**.

**Do not use a method handler to mask conversion/validation errors unless a reliable quarantine or audit exists.**

### 4.3. Avoid Double-Logging in Both Handlers Without Reason

If the method handler logs and rethrows, the container ErrorHandler may log the exact same stack trace again. Options:

- Log lightweight context/`eventId` at the method level and increment a failure counter in the container handler;
- Log the full stack trace once at the container level;
- Use tracing/span attributes and metrics to tie context together.

Avoid logging sensitive bodies, access tokens, card data, or PII fields. If you need an event ID inside the container `ErrorHandler`, use properly scoped and cleaned MDC/tracing context, since `handleError(Throwable)` does not pass the message directly.

## 5. Spring Boot 3 Setup: Transacted Listener + Container ErrorHandler

This example targets **Spring Boot 3.x + Spring Framework 6.x + Jakarta Messaging** with an external Artemis broker at `tcp://127.0.0.1:61616`. For ActiveMQ Classic, change the dependency/client and broker properties; **Spring listener container logic stays the same**.

### 5.1. Dependency and Endpoint

Maven with Spring Boot parent/BOM version management:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-artemis</artifactId>
</dependency>
```

Illustrative Application YAML:

```yaml
spring:
  artemis:
    mode: native
    broker-url: tcp://127.0.0.1:61616
```

Do not install both Classic and Artemis starters simultaneously just to run an example; the two providers expose different `ConnectionFactory` implementations and can make bean selection ambiguous.

### 5.2. Configuring the Listener Container Factory

```java
import jakarta.jms.ConnectionFactory;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.autoconfigure.jms.DefaultJmsListenerContainerFactoryConfigurer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jms.annotation.EnableJms;
import org.springframework.jms.config.DefaultJmsListenerContainerFactory;
import org.springframework.util.ErrorHandler;

@Configuration
@EnableJms
public class ReliableJmsListenerConfig {

    private static final Logger log =
            LoggerFactory.getLogger(ReliableJmsListenerConfig.class);

    @Bean
    public ErrorHandler containerJmsErrorHandler() {
        return error -> {
            // Observe only. Do not ack manually or assume a JMS Session is present.
            log.error("Unhandled JMS listener failure", error);
            // Add counters/traces/alerts as needed.
        };
    }

    @Bean("reliableJmsListenerFactory")
    public DefaultJmsListenerContainerFactory reliableJmsListenerFactory(
            ConnectionFactory connectionFactory,
            DefaultJmsListenerContainerFactoryConfigurer configurer,
            ErrorHandler containerJmsErrorHandler) {

        DefaultJmsListenerContainerFactory factory =
                new DefaultJmsListenerContainerFactory();

        // Keep existing defaults / Boot customizers.
        configurer.configure(factory, connectionFactory);

        // Explicitly override so listener exceptions trigger
        // rollback of the LOCAL JMS transaction.
        factory.setSessionTransacted(true);
        factory.setConcurrency("2-6");
        factory.setErrorHandler(containerJmsErrorHandler);
        return factory;
    }
}
```

**Checks after startup:**

1. `@JmsListener` must specify `containerFactory="reliableJmsListenerFactory"`; otherwise it may fall back to a default factory with a different transaction mode.
2. `configurer.configure(...)` applies existing auto-configuration; subsequent setters deliberately override those properties.
3. `factory.setSessionTransacted(true)` assumes a **local JMS transaction**. If the app uses JTA or another transaction manager on the container, choose one clear transaction owner instead of blindly applying local tx settings.
4. The `ErrorHandler` above is only for logging/metrics; **never** call `session.rollback()` there—it receives no Session, and the container owns the transaction.
5. `concurrency="2-6"` spins up multiple Session/consumer lanes. Never share raw Sessions across lanes; size concurrency to DB pools, broker resources, and measured load.

### 5.3. Listener Allowing Exceptions to Escape

```java
import org.springframework.jms.annotation.JmsListener;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.stereotype.Component;

@Component
public class BillingListener {

    private final BillingService billingService;

    public BillingListener(BillingService billingService) {
        this.billingService = billingService;
    }

    @JmsListener(
        destination = "billing.commands",
        containerFactory = "reliableJmsListenerFactory"
    )
    public void onMessage(
            String orderId,
            @Header("eventId") String eventId) {

        // DB/validation errors must not be swallowed.
        // Spring exposes custom JMS property eventId as a message header
        // when appropriate header mapping is active.
        billingService.createInvoiceOnce(eventId, orderId);
    }
}
```

Accompanying producer to send a test message:

```java
import org.springframework.jms.core.JmsTemplate;

jmsTemplate.convertAndSend(
    "billing.commands", "ORD-42",
    message -> {
        message.setStringProperty("eventId", "evt-42");
        return message;
    }
);
```

`@Header("eventId")` assumes the default adapter/header mapper (or a custom mapper) maps custom JMS properties into Spring headers. If using a custom `MessageConverter`/`HeaderMapper`, **test this mapping**; a missing property can fail argument resolution before the method runs.

## 6. Testing a Transient Exception: Rollback Then Succeed

To observe the retry path, a simple demo intentionally fails the first attempt per `eventId`.

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.stereotype.Service;

@Service
public class DemoBillingService {
    private final ConcurrentMap<String, AtomicInteger> attempts =
            new ConcurrentHashMap<>();

    public void createInvoiceOnce(String eventId, String orderId) {
        int current = attempts
                .computeIfAbsent(eventId, ignored -> new AtomicInteger())
                .incrementAndGet();

        System.out.println("eventId=" + eventId + " attempt=" + current);

        if (current == 1) {
            throw new IllegalStateException(
                    "Simulated transient DB outage");
        }

        System.out.println("Processed order=" + orderId);
    }
}
```

When the listener calls `DemoBillingService` in a transacted Session:

```mermaid
sequenceDiagram
    participant B as ActiveMQ broker
    participant C as Spring DMLC
    participant L as BillingListener
    participant H as Container ErrorHandler
    B->>C: deliver evt-42
    C->>L: onMessage
    L--xC: IllegalStateException
    C->>B: JMS rollback (local transacted Session)
    C->>H: report Throwable
    B->>C: redelivery per policy
    C->>L: onMessage attempt 2
    L-->>C: return normally
    C->>B: JMS commit / ack
```

**This is only a simulation**, not production idempotency: the `attempts` map lives in RAM, disappears on JVM restart, and does not protect side effects after a DB commit if JMS commit fails. For real workloads, persist `eventId` durably in the DB.

### 6.1. What to Observe

- Listener runs on the first attempt and throws an exception.
- Container error handler observes the failure and logs/increments metrics once.
- Broker/client delivers the message again; `JMSRedelivered` or `JMSXDeliveryCount` reflects redelivery per provider behavior.
- On the successful run, the container commits and the message leaves pending state.
- If attempts hit the broker/client limit, the message eventually enters the DLQ.

**Do not count exception log lines alone to infer exact broker attempt counts.** Conversion errors can happen before the method runs, consumers can restart, and attempts may span multiple instances.

## 7. Method-Level `JmsListenerErrorHandler`: Return vs. Rethrow

`@JmsListener` can reference a bean by name:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jms.listener.adapter.JmsListenerErrorHandler;

@Configuration
public class MethodHandlerConfig {

    private static final Logger log =
            LoggerFactory.getLogger(MethodHandlerConfig.class);

    @Bean("rethrowingBillingErrorHandler")
    public JmsListenerErrorHandler rethrowingBillingErrorHandler() {
        return (message, exception) -> {
            log.warn("Billing listener method failed; will propagate",
                    exception);
            throw exception; // Let container see failure and roll back.
        };
    }
}
```

Attach it to the listener:

```java
@JmsListener(
    destination = "billing.commands",
    containerFactory = "reliableJmsListenerFactory",
    errorHandler = "rethrowingBillingErrorHandler"
)
public void onMessage(String orderId) {
    invoiceService.createInvoice(orderId);
}
```

**When the method handler rethrows**, the exception reaches the container. In a transacted Session, the container rolls back and the broker treats the message as eligible for redelivery.

By contrast, the following pattern is dangerous when business errors require retry:

```java
@Bean("swallowingBillingErrorHandler")
JmsListenerErrorHandler swallowingBillingErrorHandler() {
    return (message, exception) -> {
        log.error("Failure logged but swallowed", exception);
        return null; // Adapter may treat the error as handled!
    };
}
```

When the handler returns normally with no further exception, the container may **commit the JMS transaction**. The message is acked even though the invoice was never saved. If reply semantics (`@SendTo`) are active, the return value may also affect any reply message depending on the annotation/adapter.

### 7.1. When Can a Method Handler Return Normally?

Only when the business logic **deliberately decides the message has reached a terminal resolution**. For example, the command is confirmed obsolete and a durable audit record has already been written. Only then is acking the message valid per contract.

Never use `return null` hoping to "forward the error to the container ErrorHandler": on the adapter path, the error has already been **swallowed at the method level**, and the container ErrorHandler will **never receive that exception**.

### 7.2. A Distinction on Error Scope

`JmsListenerErrorHandler` handles exceptions inside the annotated listener adapter's execution path. Do not assume it intercepts transport-level problems, broker reconnects, or receive-loop failures before a message reaches the adapter. Infrastructure failures are handled via container recovery/logging paths; monitor container status and connection failures as well, not just method error handler callbacks.

## 8. Exception Classification: Retryable, Permanent, and Unknown

Not every exception should be retried identically, yet **Spring's ErrorHandler does not classify exceptions in a way that informs the broker of Java exception types**.

| Situation | Retry? | Recommended Application Policy |
|---|---|---|
| DB connection timeout / temporary lock | Usually yes | Rethrow; bounded redelivery delay/backoff |
| HTTP 503 from temporary dependency | Usually yes | Rethrow, with bounded attempts and overall deadline |
| Malformed JSON, permanently invalid schema | Useless to retry identically | Quarantine/DLQ and investigate schema; never loop forever |
| Missing required field | Usually permanent | Audit and explicit rejection; avoid poison loops |
| Duplicate business event already recorded | No need to redo | Idempotent no-op, return normally to commit JMS |
| DB committed, JMS commit outcome uncertain | May redeliver | Deduplicate via DB `eventId`; do not treat as business error |
| Unclear whether transient or permanent | Bounded retry policy | Rethrow, observe, move to DLQ past threshold |

**The broker does not inspect Java `IllegalArgumentException` or `SQLException` to decide retry vs. skip.** The broker/client only sees an uncommitted/unacked delivery and applies its configured policy. Separating paths by exception class requires explicit application design.

### 8.1. Never `Thread.sleep` Inside ErrorHandler to Delay Retries

```java
// WRONG: ties up the listener thread without triggering rollback or new delivery.
error -> Thread.sleep(10_000L);
```

Sleeping in the listener/ErrorHandler pins the thread and Session, severely throttling throughput without configuring broker retries. Use broker/client redelivery-delay/backoff along with attempt limits and DLQ routing.

### 8.2. Trap: "Catch Exception and Manually Send to DLQ"

```java
try {
    process(message);
} catch (Exception ex) {
    jmsTemplate.convertAndSend("billing.DLQ", payload);
    return; // Container may ack the original message.
}
```

Here sending to the DLQ and acking the original message can happen in **two separate transactions**; crashing in between drops or duplicates the message. Moreover, a manually named DLQ may **not be the broker-managed DLQ**.

The safe default is: **let the exception escape → rollback → bounded broker retry → broker-managed DLQ**. If active quarantine is needed, design an atomic JMS transfer (sharing the transacted Session when applicable), an outbox, or reconciliation—verifying idempotency and permissions instead of sending manually inside an ErrorHandler and acking unconditionally.

## 9. Configuring Redelivery and DLQ: Classic vs. Artemis

The Spring container only governs how the current delivery is completed or rolled back. **Attempt limits, delays, and DLQs belong to provider/broker policy.**

### 9.1. ActiveMQ Artemis: Broker `address-settings`

Example `broker.xml` snippet with address `billing.commands` and an explicit dead-letter queue:

```xml
<!-- Fragments belong inside the corresponding sections of Artemis broker.xml. -->
<address-settings>
    <address-setting match="billing.#">
        <redelivery-delay>2000</redelivery-delay>
        <max-delivery-attempts>4</max-delivery-attempts>
        <dead-letter-address>DLQ</dead-letter-address>
    </address-setting>
</address-settings>

<addresses>
    <address name="billing.commands">
        <anycast>
            <queue name="billing.commands" durable="true"/>
        </anycast>
    </address>
    <address name="DLQ">
        <anycast>
            <queue name="DLQ" durable="true"/>
        </anycast>
    </address>
</addresses>
```

**Notes:**

- `redelivery-delay` is in milliseconds; the broker schedules redelivery per policy.
- `max-delivery-attempts` caps delivery attempts per Artemis semantics/version; verify actual callback counts in tests rather than guessing off-by-one math.
- `dead-letter-address` specifies the target once attempts exceed the threshold; provision/ensure the DLQ queue exists. Without dead-letter handling, messages may be dropped per broker policy.
- `address-setting match="billing.#"` matches addresses by pattern; this rule is **not** Spring `ErrorHandler`.
- Insert XML into the **existing sections** rather than creating duplicate `<address-settings>` or `<addresses>` elements.

Artemis sets delivery counts and the redelivered flag on incoming messages, but do not treat the Spring ErrorHandler invocation count as guaranteed identical to broker attempt counts.

### 9.2. ActiveMQ Classic: Client Redelivery Policy and Poison ACK

In Classic/OpenWire, client-side `RedeliveryPolicy` configures attempts/delays; once exceeded, the client sends a **Poison ACK** so the broker dead-letters the message per strategy.

Java example configuring the **Classic client**:

```java
import org.apache.activemq.ActiveMQConnectionFactory;
import org.apache.activemq.RedeliveryPolicy;

ActiveMQConnectionFactory raw =
        new ActiveMQConnectionFactory("tcp://127.0.0.1:61616");

RedeliveryPolicy policy = raw.getRedeliveryPolicy();
policy.setInitialRedeliveryDelay(1_000L);
policy.setRedeliveryDelay(2_000L);
policy.setMaximumRedeliveries(3);
policy.setUseExponentialBackOff(true);
policy.setBackOffMultiplier(2.0);
```

Wire this raw factory into the Spring listener container matching your version/namespace. On Spring Boot 3 (Jakarta), use a **Jakarta-compatible Classic client** rather than wiring a legacy `javax.jms` client into `jakarta.jms.ConnectionFactory`.

**Common rule:** in both Classic and Artemis, if the listener **does not roll back** due to ack mode or swallowed exceptions, redelivery policies **may never trigger**, even with valid attempts/delays configured.

## 10. Database Transactions and the Post-Processing Crash Window

In a listener creating invoices in PostgreSQL:

```text
JMS receive (local transacted Session)
    -> BEGIN DB transaction
    -> INSERT invoice + processed_event
    -> DB COMMIT
    -> Listener returns normally
    -> JMS Session COMMIT
```

If the JVM crashes **after DB commit and before JMS commit**, the broker may redeliver the same message. That is **legitimate** redelivery, not an ErrorHandler bug. Consumers must be idempotent.

### 10.1. Idempotency Example with a DB Transaction

PostgreSQL:

```sql
CREATE TABLE processed_events (
    consumer_name text NOT NULL,
    event_id text NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE invoice_requests (
    order_id text PRIMARY KEY,
    created_at timestamptz NOT NULL DEFAULT now()
);
```

Spring service called inside the listener:

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class BillingService {

    private final JdbcTemplate jdbc;

    public BillingService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional(transactionManager = "transactionManager")
    public void createInvoiceOnce(String eventId, String orderId) {
        if (eventId == null || eventId.isBlank()) {
            throw new IllegalArgumentException("Missing eventId");
        }

        int inserted = jdbc.update(
            "INSERT INTO processed_events(consumer_name, event_id) " +
            "VALUES ('billing', ?) ON CONFLICT DO NOTHING",
            eventId);

        if (inserted == 0) {
            // A prior delivery already committed the business effect.
            return;
        }

        jdbc.update(
            "INSERT INTO invoice_requests(order_id) VALUES (?) " +
            "ON CONFLICT (order_id) DO NOTHING",
            orderId);
        // DB commits when @Transactional method returns normally.
    }
}
```

With Spring proxy transactions active, **the processed marker and the invoice commit in one DB transaction**. If the second SQL statement fails, the DB transaction rolls back `processed_events` as well; the escaping exception triggers JMS rollback in the transacted container.

If the DB commits yet JMS rolls back, the redelivery sees `eventId` already exists, **skips creating a duplicate invoice**, and returns so the container commits JMS.

**Warning:** `@Transactional` here manages the DB transaction via the configured `transactionManager` bean; it **does not fold** the local JMS transaction into the DB. If multiple transaction managers exist, name the bean explicitly and verify calls pass through the Spring proxy (no self-invocation of `@Transactional` methods within the same class).

### 10.2. Why Not Retry Infinitely Just to "Never Lose Anything"?

A poison message missing `eventId` can never pass validation. Throwing forever clogs the queue, ties up consumers, and turns redelivery into a loop. Protect with:

- Bounded attempts on broker/client.
- Appropriate redelivery delay/backoff.
- Configured and monitored dead-letter queues.
- Runbooks to diagnose schema, DB, or secret/authorization failures.
- Redriving only after fixing the root cause, preserving `eventId` for deduplication.

## 11. Conversion/Validation Exceptions Occur Before the Business Method

A `@JmsListener` can receive an object payload via `MessageConverter` or JSON mapping:

```java
@JmsListener(
    destination = "billing.commands",
    containerFactory = "reliableJmsListenerFactory"
)
public void onInvoice(InvoiceCommand command) {
    billingService.createInvoiceOnce(
        command.eventId(), command.orderId());
}
```

If JSON is malformed, the converter cannot construct `InvoiceCommand`, or a required header is absent, **the method may never run** yet the listener adapter still fails. In a transacted Session, an unhandled error causes rollback and redelivery of **the same bad payload** until it hits the DLQ.

Therefore test **at least two error categories**:

1. **Business exceptions** raised after the method starts, e.g., DB timeout.
2. **Adapter/conversion exceptions** before the method runs, e.g., invalid JSON, wrong property type, or parameter resolution failure.

**Do not assume** both categories go through the exact same method-level handler in every configuration; verify the actual hooks in your Spring version. Container-level `ErrorHandler` and container logs/metrics must still be monitored.

### 11.1. Avoid Logging Raw Payloads of Malformed Messages

Bad messages can contain huge JSON or sensitive data. Log only safe metadata such as message ID, destination, schema version, `eventId` if valid, exception class, and trace ID. When raw data is needed for deep investigation, store it in a quarantine area with ACLs, retention, and masking rather than dumping entire bodies into logs.

## 12. Concurrency, Listener Container Recovery, and Attempt Counts

When configured with:

```java
factory.setConcurrency("2-6");
```

the container maintains multiple consumers with **independent Sessions**. A message rolled back in Session A may redeliver to Session A or to another consumer depending on broker/provider/prefetch, scheduling, and availability.

### 12.1. An Exception in One Listener Does Not Necessarily Take Down the Container

Spring DMLC is designed to manage consumer workers and recovery. A normal business exception is captured and handled according to the container's mode; it **does not necessarily** kill the whole application/service. Avoid calling `System.exit`, stopping connections from inside handlers, or throwing unplanned errors to force restarts.

If the broker disconnects, receive/connection errors follow the **container's recovery loop**, unlike a business exception inside the method. Monitor all of:

- `ErrorHandler` events.
- Container startup/recovery failures.
- Broker consumer counts and pending/in-flight queue depth.
- Connection churn, listener concurrency, and executor starvation.

### 12.2. Prefetch and Retry Delays Can Affect Ordering

ActiveMQ Classic prefetch and Artemis consumer windows allow clients to buffer multiple messages ahead of time. When one message rolls back:

- It may redeliver after a delay per policy.
- Subsequent messages may finish first, especially with multiple consumers.
- One consumer can hold several messages in flight, creating fairness skew.
- `JMSXDeliveryCount` increments per provider rules, not necessarily matching an exact business-attempt counter.

If business logic needs ordering per `orderId`, use sequence/idempotency and proper grouping/routing; **do not infer completion order** just from concurrency=1 or a FIFO queue.

### 12.3. Never Share a JMS Session Across Threads

Each DMLC invoker owns a container-managed Session/Consumer lifecycle. Never pass a raw Session or JMS Message from a listener to another executor to ack later; the callback can return and the container can commit before the executor finishes.

To offload work, persist it durably (DB/outbox/another queue) **before returning**, or scale Sessions/consumers on the listener container and process synchronously inside the callback.

## 13. Hands-On Lab: Verifying Whether ErrorHandler Affects Redelivery

Use an isolated test broker, an empty `billing.commands` queue, and persistent messages with `eventId`. Enable logging to see container factory, transaction mode, broker delivery count, DLQ, and handler invocations. Never run fault injection or poison tests in production.

### Exercise A — `AUTO_ACKNOWLEDGE` Does Not Guarantee Rollback

1. Use `DefaultJmsListenerContainerFactory` with `sessionTransacted=false` and `AUTO_ACKNOWLEDGE`.
2. Have the listener always throw `IllegalStateException`.
3. Send one message.
4. Observe method execution count, queue pending depth, and DLQ.
5. Compare against Exercises B and C.

**PASS:** recognize that even though Spring logs the exception, you cannot assume the message will redeliver if already auto-acked; verify the exact ack point of your DMLC version.

### Exercise B — Transacted Session, Method Throws, Broker Redelivers

1. Use `reliableJmsListenerFactory` with `sessionTransacted=true`.
2. Have the listener throw on the first attempt for a given `eventId`, and return normally on the second.
3. Send a persistent message.
4. Record `JMSRedelivered`, `JMSXDeliveryCount` (if present), ErrorHandler logs, and method invocation count.
5. Verify broker queue count drops after the successful commit.

**PASS:** rollback occurs after the failure and the next delivery succeeds without `ErrorHandler` calling `rollback()` manually.

### Exercise C — Swallowing Exceptions Inside the Listener

1. Keep the container transacted as in B.
2. Wrap the listener in `try/catch` that only logs and returns.
3. Force the handler to fail.
4. Check whether the broker acked/committed and whether the method is retried.
5. Change to catch + rethrow and retry on a clean queue.

**PASS:** proves **exception propagation** is decisive; `ErrorHandler` is not invoked when the error is swallowed before reaching the container.

### Exercise D — Method `JmsListenerErrorHandler` Return vs. Rethrow

1. Enable `@JmsListener(errorHandler="swallowingBillingErrorHandler")`.
2. Trigger a method error; handler does `return null`.
3. Observe container `ErrorHandler` and delivery outcome.
4. Switch the method handler to `rethrowingBillingErrorHandler`.
5. Under the same broker policy, retest with a fresh message.

**PASS:** when the handler rethrows, the container observes the failure and rolls back in the local transacted Session; when it returns normally, the message can be committed.

### Exercise E — Poison Message and DLQ

1. Artemis: configure finite `max-delivery-attempts`, `dead-letter-address`, and a DLQ queue; or Classic: configure finite client redelivery + DLQ policy.
2. Send a malformed message that converter/validation rejects.
3. Track attempts, delays, and the DLQ.
4. Confirm DLQ payload and metadata suffice for investigation.
5. Fix the root cause and redrive one test message keeping the same `eventId`.

**PASS:** the message is isolated per policy instead of looping endlessly; redriving does not duplicate business side effects.

### Exercise F — DB Commits Yet JMS Commit Fails

1. Use `BillingService.createInvoiceOnce` with unique `eventId` in DB.
2. Inject a failure **after DB commit, before JMS commit** via a breakpoint or fault injection in staging.
3. Restart the consumer so the broker redelivers.
4. Confirm `processed_events` has exactly one row for `eventId`.
5. Confirm `invoice_requests` has no duplicate side effect and the message eventually commits in JMS.

**PASS:** distinguishes legitimate redelivery from idempotency bugs and proves JMS transactions are separate from DB transactions.

### Exercise G — Multiple Consumers and Redelivery Distribution

1. Raise `concurrency=3` and enable broker redelivery delay.
2. Send 20 messages with event IDs, one being poison.
3. Log instance/worker/thread, delivery count, and outcome.
4. Observe that the poison message may arrive on the same or a different worker, while other messages finish ahead of it.
5. Reconcile `unique eventId` in DB and DLQ counts.

**PASS:** never rely on thread identity for deduplication or ordering; whichever worker receives a redelivery enforces the same contract.

### Exercise H — Separating Business Exceptions from Transport Recovery

1. With a healthy broker, have the listener throw `IllegalStateException` and observe `ErrorHandler`.
2. In a separate test, stop/restart the broker while consumers are waiting.
3. Observe container recovery logs, consumer counts, and whether `ErrorHandler` fires.
4. Verify reconnection and resource recreation.
5. Send a new event post-recovery and verify normal processing.

**PASS:** never treat `ErrorHandler` callback count as the sole measure of broker outages; monitor receive/recovery errors separately.

### Results Recording Table

| Case | Listener Outcome | Container Mode | Method Handler | Container ErrorHandler | Expected Redelivery/DLQ | Result |
|---|---|---|---|---|---|---|
| A | Throws | AUTO_ACK | None | Logs | Not guaranteed | |
| B | Throws first time | Transacted | None | Logs | Rollback, retry | |
| C | Catch then return | Transacted | None | Sees no exception | Commit, no retry | |
| D1 | Throws, method handler returns | Transacted | Swallow | May not be called | No retry | |
| D2 | Throws, method handler rethrows | Transacted | Rethrow | Logs | Rollback, retry | |
| E | Throws every time | Transacted | Rethrow | Logs | Bounded retry then DLQ | |
| F | DB committed, JMS not | Transacted | None | Depends on error | Redelivery, DB idempotent | |
| H | Broker outage | Per config | No method call | Depends on error path | Container recovery | |

## 14. Common Troubleshooting Pitfalls

| Symptom | Common Cause | How to Verify |
|---|---|---|
| `ErrorHandler` logs exception, yet message never retries | DMLC AUTO_ACK, or method handler/catch turned failure into success | Inspect transaction mode, method error flow, queue ack metrics |
| Listener catches error and returns | Container considers invocation successful | Rethrow if rollback is needed; or perform intentional audited skip |
| `ErrorHandler` not called, yet service didn't process | Error swallowed by method error handler or conversion/transport took another path | Inspect method handler and container recovery logs |
| ErrorHandler logs the same stack trace twice | Method handler rethrows and container handler also logs | Define clear logging ownership/levels |
| Poison message retries infinitely | Unbounded broker/client retry policy or missing DLQ | Set finite attempts and dead-letter destination |
| Message lands in DLQ after a few tries without handler ever running | Conversion/validation failed before method | Check converter, header mapper, schema, DLQ metadata |
| Listener stops erroring, yet DB has duplicates | DB committed before JMS commit; legitimate redelivery | Enforce unique `eventId` in DB transaction |
| `Thread.sleep` in error handler craters throughput | Pins worker/Session; not a broker retry delay | Move delay to provider/broker policy |
| Spring container doesn't roll back despite `sessionTransacted=true` in another file | `@JmsListener` points to a **different container factory** | Print effective bean/container config, check `containerFactory` attribute |
| Broker healthy yet many consumers appear stuck | Blocking handler, exhausted DB pool, large prefetch/in-flight | Thread dumps, DB latency, Session count, queue metrics |
| Classic policy tweaks do nothing on Artemis | Wrong client implementation | Verify provider/protocol and broker-specific policies |
| Transport outage not visible in ErrorHandler | Receive/reconnect runs in container recovery path | Check infrastructure logs and health checks |

## 15. Production Checklist

- [ ] Identify which container factory `@JmsListener` uses and whether mode is `AUTO_ACK`, `CLIENT_ACK`, or transacted.
- [ ] Consumers with important side effects use local JMS transactions / container rollback or an intentionally configured transaction manager.
- [ ] Retryable business exceptions **escape the listener**; never catch and return just to log.
- [ ] Container `ErrorHandler` is primarily for observability; do not expect it to issue retry commands or provide raw JMS Messages.
- [ ] If using `@JmsListener(errorHandler=...)`, define return vs. rethrow and its impact on commit/rollback explicitly.
- [ ] Avoid logging duplicate stack traces or sensitive payloads inside `ErrorHandler`.
- [ ] Broker/client defines finite redelivery attempts, delay/backoff, and a working DLQ that actually receives messages.
- [ ] Test conversion errors, business errors, duplicates, and poison messages.
- [ ] Consumers are idempotent by durable `eventId`; DB transactions do not automatically merge with JMS transactions.
- [ ] Never manually forward to DLQ as a side effect and ack unless transaction/reconciliation guarantees hold.
- [ ] Never sleep in handlers to delay retries, and never offload async work and return before durable work completes.
- [ ] Every listener lane has an independent Session; concurrency and broker prefetch/window are measured.
- [ ] Metrics cover error count, rollback/ack, delivery count, DLQ age, broker recovery, and duplicate side effects.
- [ ] Rehearse DB commit → JVM crash → JMS redelivery and broker restart/reconnect.
- [ ] Verify matching Spring Boot / Spring Framework / JMS namespace and Classic/Artemis provider compatibility.

## 16. References and Review Questions

### Official Documentation

1. [Spring Framework — JMS Integration](https://docs.spring.io/spring-framework/reference/integration/jms.html): listener containers, acknowledgment, transacted sessions, and `@JmsListener`.
2. [Spring Framework — AbstractMessageListenerContainer API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/jms/listener/AbstractMessageListenerContainer.html): `setErrorHandler`, transactions/acks, and exception handling.
3. [Spring Framework — DefaultMessageListenerContainer API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/jms/listener/DefaultMessageListenerContainer.html): lifecycle, concurrency, recovery, and acknowledgment behavior.
4. [Spring Framework — JmsListenerErrorHandler API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/jms/listener/adapter/JmsListenerErrorHandler.html): errors from annotated methods and method-handler processing.
5. [Apache ActiveMQ Classic — Message Redelivery and DLQ Handling](https://activemq.apache.org/components/classic/documentation/message-redelivery-and-dlq-handling): client policy, Poison ACK, and DLQ.
6. [Apache ActiveMQ Artemis — Undelivered Messages](https://artemis.apache.org/components/artemis/documentation/latest/undelivered-messages.html): redelivery delay, max attempts, and dead-letter addresses.
7. [Jakarta Messaging Specification](https://jakarta.ee/specifications/messaging/3.1/): Session, transaction, and acknowledgment semantics.

### Self-Check

1. Why might `ErrorHandler` log an exception while the broker still does not redeliver the message?
2. When a method handler catches an exception and does `return null`, what can a transacted Session do?
3. How does `sessionTransacted=true` help when business code throws `RuntimeException`?
4. If the database commits yet JMS has not committed before a crash, why is a unique `eventId` mandatory?
5. A schema-invalid JSON message retries into the DLQ without `@JmsListener` ever being called: where can the failure be occurring?
6. Why might a transport reconnect error not be delivered to `JmsListenerErrorHandler`?

> **Takeaway:** **Exceptions must escape through the listener adapter so the container knows processing failed; Session/transaction mode decides ack vs. rollback; provider/broker policy decides redelivery, delay, and DLQ.** Container `ErrorHandler` is primarily for observation, whereas `JmsListenerErrorHandler` can **swallow or propagate** annotated-method errors. For reliable business workflows, use transacted listeners, bounded retries, DLQs, and idempotent DB processing—never treat a single exception log line as proof a message will be retried.
