# sessionTransacted, JmsTransactionManager, and Listener Processing Transactions

> **Chapter:** Spring JMS  
> **Scope:** Spring Boot 3.x / Spring Framework 6.x, `jakarta.jms`, and Apache ActiveMQ Classic or Artemis. The focus is on **transaction boundaries at `@JmsListener`**, the difference between `sessionTransacted=true` and `JmsTransactionManager`, and avoiding confusion between JMS transactions and business database transactions.

## 1. Scenario: The Listener Fails Mid-Processing—What Should the Broker Do?

A worker receives `GenerateInvoice` from the `billing.requests` queue:

```text
1. Broker delivers E42 to @JmsListener.
2. Listener validates E42 and executes business logic.
3. Processing succeeds -> acknowledge the message.
   Processing fails    -> do not acknowledge; broker may redeliver.
```

In Spring JMS, **ACK does not necessarily appear in listener code**. The container can use a **JMS transacted Session** and call commit/rollback itself around the callback. That is why you need to know who owns the transaction and which operations it covers.

```mermaid
sequenceDiagram
    participant B as ActiveMQ broker
    participant L as Spring listener container
    participant H as @JmsListener
    B->>L: Deliver E42
    Note over L: Start/join JMS transaction
    L->>H: Invoke listener(E42)
    alt Processing succeeds
        H-->>L: Return normally
        L->>B: JMS commit (ACK inside transaction)
    else Throws exception
        H--xL: RuntimeException
        L->>B: JMS rollback
        Note over B: Redelivery per broker/client policy
    end
```

A core rule:

> `sessionTransacted=true` or `JmsTransactionManager` controls **the JMS transaction**. They **do not automatically create an atomic transaction** with PostgreSQL, MySQL, REST APIs, or a second broker.

This lesson presents **two alternative JMS transaction setups**—do not enable both simultaneously for the same listener:

- **Approach A — listener container local transaction:** set `sessionTransacted=true` on `DefaultJmsListenerContainerFactory`.
- **Approach B — Spring-managed JMS transaction:** provide `JmsTransactionManager`, attach it to the listener container, and optionally use `@Transactional` for JMS operations outside listeners.

## 2. Three Boundaries to Separate Cleanly

| Boundary | Who Starts / Manages It? | Commit / Rollback Affects | Does Not Include |
|---|---|---|---|
| **Local transacted Session** | JMS provider + Spring listener container with `sessionTransacted=true` | Receive/ACK on that session; sends on the same session only if actually using it | Separate JDBC transactions and HTTP calls |
| **Spring `JmsTransactionManager`** | `PlatformTransactionManager` wrapping a JMS `ConnectionFactory` | One thread-bound JMS `Session` for the transaction scope; participating JMS calls using the matching factory | Separate databases, a second broker; not XA |
| **Spring DB transaction manager** | `DataSourceTransactionManager`, `JdbcTransactionManager`, or JPA manager | Data changes on the DB resource participating in the transaction | JMS ACK/send unless coordinated by an appropriate transaction coordinator |

Specifically, these two lines are **not equivalent**:

```java
factory.setSessionTransacted(true);          // Container's local JMS transaction.
factory.setTransactionManager(jmsTxManager); // JMS transaction via Spring manager.
```

Do not set both at once hoping to be "twice as safe." Once you choose the manager approach, let the container obtain its boundary from the transaction manager and verify semantics under the active configuration.

### 2.1. Does `@Transactional` Automatically Turn a Listener Into a JMS Transaction?

**You cannot tell from the annotation alone.** Spring `@Transactional` depends on **which transaction manager is selected**:

- If the app has a DB transaction manager as default, `@Transactional` may open only a **DB transaction**.
- If only `JmsTransactionManager` exists, `@Transactional` can manage a **JMS transaction** when the call passes through a Spring proxy.
- When multiple managers exist, specify `transactionManager` explicitly to avoid selecting the wrong or ambiguous one.

Never put an unqualified `@Transactional` on a listener and assume that guarantees JMS rollback. On a listener, **the container factory configuration** is what primarily determines who commits/rolls back the delivery.

### 2.2. Local Transactions Can Still Redeliver

If the listener throws an exception and the container rolls back the JMS session, the broker may redeliver the same message. On redelivery, `JMSRedelivered` and `JMSXDeliveryCount` help observe what happened, though exact values depend on provider/version/policy.

Never infer that "transacted" equals **exactly-once business processing**: if the DB commits before JMS commits, duplicate processing can still happen.

## 3. Preparation: Spring Boot 3.x, Native Artemis Broker

The primary examples use Artemis. For ActiveMQ Classic, swap the starter and Classic endpoint configuration as noted at the end of this section; Spring's JMS transaction management ideas remain the same.

### 3.1. Maven Dependency

The application uses the Spring Boot parent/BOM:

```xml
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-artemis</artifactId>
  </dependency>
</dependencies>
```

Spring Boot 3.x uses `jakarta.jms.*`; never mix in legacy `javax.jms.*` JMS client artifacts. Do not specify a separate version for the starter when using Spring Boot dependency management.

### 3.2. Connection Configuration

```yaml
spring:
  artemis:
    mode: native
    broker-url: tcp://localhost:61616
    user: billing_app
    password: $${ARTEMIS_PASSWORD}

app:
  messaging:
    billing-queue: billing.requests
```

Prerequisites: a real broker listening on the right protocol endpoint, `billing.requests` provisioned or allowed by auto-create policy, and user permissions to send/consume. Inside a Docker container, `localhost` does not automatically point to a broker in another container.

For ActiveMQ Classic over OpenWire, use `spring-boot-starter-activemq` and `spring.activemq.broker-url` instead of the Artemis starter/properties. **Do not** take an Artemis native URI and assume it works for Classic.

## 4. Approach A: `sessionTransacted=true` on the Listener Factory

Need a listener to receive a message, process it sequentially inside a JMS transaction, and finish? A **local transacted Session** is usually the cleanest option with the fewest beans.

### 4.1. Configuring the Listener Container

```java
import jakarta.jms.ConnectionFactory;
import org.springframework.boot.autoconfigure.jms
        .DefaultJmsListenerContainerFactoryConfigurer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jms.annotation.EnableJms;
import org.springframework.jms.config.DefaultJmsListenerContainerFactory;

@Configuration(proxyBeanMethods = false)
@EnableJms
public class BillingLocalJmsConfig {

    @Bean("billingLocalListenerFactory")
    DefaultJmsListenerContainerFactory billingLocalListenerFactory(
            ConnectionFactory connectionFactory,
            DefaultJmsListenerContainerFactoryConfigurer configurer) {

        DefaultJmsListenerContainerFactory factory =
                new DefaultJmsListenerContainerFactory();

        // Apply Spring Boot's default settings to this factory first.
        configurer.configure(factory, connectionFactory);

        // Receive/ACK boundary governed by JMS Session transaction.
        factory.setSessionTransacted(true);
        factory.setPubSubDomain(false);  // Queue
        factory.setConcurrency("1-3");
        return factory;
    }
}
```

**Meaning of each setting:**

- `@EnableJms` enables `@JmsListener` infrastructure (in Boot apps it may already be enabled via auto-config; explicit declaration keeps the example clear).
- `configurer.configure(...)` preserves Spring Boot defaults; it does not turn them into DB transactions.
- `setSessionTransacted(true)` instructs the container's JMS Session to use local transactions.
- `setPubSubDomain(false)` selects a queue rather than a topic.
- `setConcurrency("1-3")` allows multiple listener sessions/consumers under load; **each session has its own transaction boundary**, not one shared transaction across 3 consumers.

For simple listeners, you can rely on Boot's auto-configured listener factory for your release; declaring a dedicated bean here serves primarily to **clarify and enforce transacted semantics**.

### 4.2. Listener Throws an Exception to Trigger Rollback

```java
import org.springframework.jms.annotation.JmsListener;
import org.springframework.stereotype.Component;

@Component
public class BillingCommandListener {

    private final BillingService billingService;

    public BillingCommandListener(BillingService billingService) {
        this.billingService = billingService;
    }

    @JmsListener(
        destination = "billing.requests",
        containerFactory = "billingLocalListenerFactory"
    )
    public void onInvoiceRequest(String payload) {
        // Method must throw an exception if processing cannot succeed.
        billingService.process(payload);
    }
}
```

In this model, the Spring listener container decides:

| Callback Outcome | Typical JMS Behavior |
|---|---|
| Returns normally | Container commits the JMS transaction; message is acknowledged |
| Throws exception | Container rolls back the JMS transaction; message may redeliver per policy |
| Listener catches error and returns as success | Container may **commit**, even though business work never finished |
| Process crashes before JMS commit | Delivery may be redelivered by the broker during recovery |

**Never** call `message.acknowledge()` inside a transacted listener. In a transacted session, receive outcome is controlled by **commit/rollback**, not `CLIENT_ACKNOWLEDGE`.

### 4.3. Critical Bug: Swallowing Errors

**Wrong:**

```java
@JmsListener(
    destination = "billing.requests",
    containerFactory = "billingLocalListenerFactory"
)
public void handle(String payload) {
    try {
        billingService.process(payload);
    } catch (Exception e) {
        log.error("Invoice failed: {}", payload, e);
        // Wrong: callback still returns normally.
        // Container may COMMIT the JMS message.
    }
}
```

**Correct for rollback on transient errors:**

```java
@JmsListener(
    destination = "billing.requests",
    containerFactory = "billingLocalListenerFactory"
)
public void handle(String payload) {
    try {
        billingService.process(payload);
    } catch (TransientDependencyException e) {
        log.warn("Temporary error; request redelivery", e);
        throw e; // Application RuntimeException.
    }
}
```

`TransientDependencyException` and `billingService` are illustrative business types. In production, **permanent errors** require a quarantine/DLQ policy rather than throwing forever on the same message. Only log and return when the business operation truly succeeded or the message has been resolved under a verified contract.

### 4.4. When Is Approach A Enough?

If the listener only needs a **JMS receive path** and business logic has its own idempotency mechanism, `sessionTransacted=true` is a clean choice. It **does not automatically enlist** `JmsTemplate.convertAndSend(...)` calls from another helper into the container's local session: that helper may acquire a separate session. To ensure receive and send happen **in the same local JMS transaction**, use Approach B.

## 5. Approach B: `JmsTransactionManager` — Spring-Managed JMS Transactions

`org.springframework.jms.connection.JmsTransactionManager` is Spring's `PlatformTransactionManager` implementation for **a single JMS ConnectionFactory**. It binds a JMS `Connection`/`Session` to the thread so Spring JMS operations on **the same factory** participate in one JMS transaction.

### 5.1. Configuring the Manager and Listener Container

This is an **alternative** to the local factory in Section 4; do not declare both listener factories for the same queue in production.

```java
import jakarta.jms.ConnectionFactory;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.autoconfigure.jms
        .DefaultJmsListenerContainerFactoryConfigurer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jms.annotation.EnableJms;
import org.springframework.jms.config.DefaultJmsListenerContainerFactory;
import org.springframework.jms.connection.JmsTransactionManager;

@Configuration(proxyBeanMethods = false)
@EnableJms
public class BillingSpringJmsTxConfig {

    @Bean("billingJmsTransactionManager")
    JmsTransactionManager billingJmsTransactionManager(
            ConnectionFactory connectionFactory) {
        return new JmsTransactionManager(connectionFactory);
    }

    @Bean("billingManagedListenerFactory")
    DefaultJmsListenerContainerFactory billingManagedListenerFactory(
            ConnectionFactory connectionFactory,
            @Qualifier("billingJmsTransactionManager")
            JmsTransactionManager transactionManager,
            DefaultJmsListenerContainerFactoryConfigurer configurer) {

        DefaultJmsListenerContainerFactory factory =
                new DefaultJmsListenerContainerFactory();
        configurer.configure(factory, connectionFactory);

        // Spring manager handles opening/committing/rolling back the JMS transaction.
        factory.setTransactionManager(transactionManager);
        factory.setPubSubDomain(false);
        factory.setConcurrency("1-3");
        return factory;
    }
}
```

Here, the container starts the transaction before invoking the listener and commits/rolls back based on the callback result. **There is no need to add `@Transactional` on the `@JmsListener` method just to get rollback**; the transaction boundary is already created by the container.

### 5.2. When Should You Use the Manager?

- Need one shared JMS transaction across **receive** in a listener and **send** via `JmsTemplate` on the same ConnectionFactory.
- Need a service that sends multiple messages and commits/rolls back **the whole group of JMS sends** via Spring `@Transactional`.
- Want uniform transaction instrumentation, propagation, and transaction manager selection across a Spring application.
- Need Spring APIs that recognize `JmsTransactionManager`'s thread-bound resources to join the JMS transaction.

**Limitations:**

- `JmsTransactionManager` manages local transactions for **one JMS provider/ConnectionFactory**, **not JTA/XA**.
- Never expect messages sent via a different factory (another broker, or a different wrapper without the same resource key) to join the transaction.
- Never assume JDBC statements automatically commit/roll back with the JMS transaction just because they execute on the same thread.

### 5.3. Atomically Sending Two Messages with JMS `@Transactional`

```java
import org.springframework.jms.core.JmsTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class AuditBatchPublisher {

    private final JmsTemplate jmsTemplate;

    public AuditBatchPublisher(JmsTemplate jmsTemplate) {
        this.jmsTemplate = jmsTemplate;
    }

    @Transactional(transactionManager = "billingJmsTransactionManager")
    public void publishBoth(String createdJson, String indexedJson) {
        jmsTemplate.convertAndSend("billing.audit", createdJson);
        jmsTemplate.convertAndSend("billing.audit", indexedJson);

        // If a RuntimeException is thrown, both JMS sends in this
        // transaction are rolled back, provided they share the same factory.
    }
}
```

Conditions required for the expected semantics:

1. `@Transactional` must run through a **Spring proxy/interceptor**. Calling `this.publishBoth(...)` within the same object **bypasses the proxy**, failing to start a new transaction.
2. `JmsTemplate` uses **the exact matching ConnectionFactory** of `billingJmsTransactionManager`. With multiple factories, inject/qualify carefully.
3. Only when both `convertAndSend` calls succeed and the method returns normally does Spring commit the JMS transaction. If an error occurs between the two sends, rollback applies to the JMS work in the transaction.
4. Do not confuse JMS commit completion with consumers finishing processing on `billing.audit`.

This illustrates a **JMS producer** transaction to show why the manager is useful. On the listener receive path, the container configured with `factory.setTransactionManager(...)` provides the outer transaction boundary.

### 5.4. Receiving and Forwarding to Another Queue on the Same Broker

With a listener factory using `billingJmsTransactionManager` and a `JmsTemplate` using the same ConnectionFactory:

```java
import org.springframework.jms.annotation.JmsListener;
import org.springframework.jms.core.JmsTemplate;
import org.springframework.stereotype.Component;

@Component
public class BillingRouter {
    private final JmsTemplate jmsTemplate;

    public BillingRouter(JmsTemplate jmsTemplate) {
        this.jmsTemplate = jmsTemplate;
    }

    @JmsListener(
        destination = "billing.requests",
        containerFactory = "billingManagedListenerFactory"
    )
    public void onRequest(String json) {
        // Do not spawn CompletableFuture / new Thread here.
        jmsTemplate.convertAndSend("billing.processed", json);

        // On normal method return, the container commits the JMS
        // transaction: receive and send can share the same transaction.
    }
}
```

**Verify with an integration test:** when `JmsTemplate` uses the transaction-bound resource and the broker supports the JMS transaction, consuming from `billing.requests` and sending to `billing.processed` participate in the same **local JMS transaction**. If the listener throws an exception, both the consume and the outbound send roll back in that transaction.

Never launch an async thread to call `JmsTemplate` assuming the new thread inherits the bound JMS session—Spring thread-bound transactions **do not automatically propagate to other threads**.

If source and target live on **two different brokers**, a single-factory `JmsTransactionManager` cannot commit both brokers atomically.

## 6. Using `@Transactional` for the Database Inside a Listener: Understand the Two Commits

`BillingService` updates the business database. The listener invokes this service, then the container commits JMS.

```mermaid
sequenceDiagram
    participant B as Broker
    participant L as Spring listener
    participant D as PostgreSQL
    B->>L: Deliver E42
    L->>D: BEGIN DB transaction
    L->>D: INSERT inbox + UPDATE invoice
    D-->>L: DB COMMIT succeeds
    L->>B: JMS COMMIT / ACK
    Note over L,B: If crash occurs in between, E42 may redeliver
```

### 6.1. Explicit DB Transaction Configuration

If the project uses JDBC, a separate manager can be declared:

```java
import javax.sql.DataSource;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.support.JdbcTransactionManager;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration(proxyBeanMethods = false)
public class BusinessDbTxConfig {

    @Bean("businessDbTransactionManager")
    PlatformTransactionManager businessDbTransactionManager(
            DataSource dataSource) {
        return new JdbcTransactionManager(dataSource);
    }
}
```

This is a **separate DB manager**, not `JmsTransactionManager`. In apps with Spring Boot's auto-configured database transaction manager, you can use the existing bean; declaring it explicitly here highlights the names and boundaries when **two types of managers** coexist.

### 6.2. Business Service Commits Before the Listener Returns

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class BillingService {

    private final InvoiceRepository invoiceRepository;

    public BillingService(InvoiceRepository invoiceRepository) {
        this.invoiceRepository = invoiceRepository;
    }

    @Transactional(transactionManager = "businessDbTransactionManager")
    public void process(String json) {
        InvoiceCommand command = InvoiceCommand.parseAndValidate(json);

        // Must enforce idempotency/inbox inside the same DB transaction.
        invoiceRepository.applyOnce(
            command.eventId(), command.invoiceId(), command.amountMinor());
    }
}
```

`InvoiceRepository`, `InvoiceCommand`, and `applyOnce` are **illustrative business APIs**, not built-in Spring JMS classes. `applyOnce` must run inside the DB transaction with an appropriate unique key/inbox, not a naive `SELECT then UPDATE`.

The listener uses **one** of the two chosen factories:

```java
@JmsListener(
    destination = "billing.requests",
    containerFactory = "billingLocalListenerFactory"
)
public void onRequest(String json) {
    billingService.process(json);
}
```

**Logical sequence:**

1. Listener container begins the JMS transaction.
2. Spring calls the service via proxy, starting the DB transaction.
3. Service updates data and **commits DB** when the service method returns successfully.
4. Listener returns normally.
5. Container performs **JMS commit/ACK**.

If the DB transaction fails and the exception escapes the listener, the container rolls back JMS. However, if **DB commits** and the process crashes before JMS commits, the broker can redeliver the event. Hence an **idempotent DB effect** is required.

### 6.3. Why Doesn't `@Transactional` Automatically Create a Distributed Transaction?

The two operations:

```text
businessDbTransactionManager.commit() -> PostgreSQL
billingJmsTransactionManager.commit()  -> Artemis/Classic
```

are two independent local transactions. Even though both managers implement Spring's `PlatformTransactionManager` and `@Transactional` appears in the flow, they do not form an **XA two-phase commit**.

Cross-resource atomicity requires a compatible JTA/XA architecture along with its operational cost and recovery complexity; in many asynchronous services, **inbox/outbox + idempotency** is a better fit. Never write "`@Transactional` guarantees exactly-once" on a listener combining DB and JMS.

### 6.4. What If You Must Write to DB and Send a New Message?

A listener that both updates a database and publishes `billing.updated` must account for:

- **DB commits then JMS send fails:** DB state changed, yet the event message was never emitted.
- **JMS send succeeds then DB rolls back:** receivers observe an event contradicting committed state.
- **JMS send commits but input ACK fails to commit:** input redelivers and the output event may be sent again.

When consistency between **DB state and outbound events** is required, write to a **transactional outbox** in the same DB transaction, then let a separate publisher send idempotently. `JmsTransactionManager` alone does not solve DB + JMS atomicity.

## 7. Configuration Mistakes That Break Transactions

| Symptom | Root Cause | Check / Fix |
|---|---|---|
| Listener has `@Transactional` yet message still ACKs on DB failure | Annotation picks the **DB transaction manager**; container lacks JMS transaction, or exception is caught | Enable JMS transaction on listener factory; let exceptions propagate |
| `sessionTransacted=true` set, yet callback catches error and returns | Container sees callback succeed | Never swallow errors; route permanent failures through explicit quarantine |
| `JmsTransactionManager` configured, yet listener ignores it | Listener factory omits `setTransactionManager` or wrong `containerFactory` | Check `@JmsListener(containerFactory=...)` and bean wiring |
| `@Transactional` ignored on self-call | Spring proxy does not intercept self-invocation | Call through another Spring bean or restructure service |
| JMS transaction covers receive but not send | `JmsTemplate` uses another factory/session or async thread | Share factory and thread-bound transaction; test output rollback |
| Multiple transaction managers, annotation picks wrong one | Missing qualifier or misleading `@Primary` bean | Name the manager explicitly in `@Transactional` |
| Mixing `javax.jms` with `jakarta.jms` | Client incompatible with Boot 3.x API | Pick starter/driver matching Jakarta API |
| Multiple listener consumers, messages appear "out of order" | Each container session/worker has its own transaction | Never equate transactions with global FIFO |
| Message already processed by consumer yet redelivered | DB committed before JMS commit finished | Build idempotent handlers keyed by event ID |
| Message rolls back continuously | Permanent error lacks quarantine or retry cap | Configure bounded retries/DLQ; classify exceptions |

### 7.1. `setSessionTransacted` and Acknowledge Modes

When a JMS Session is transacted, `Session.commit()` or `rollback()` determines the outcome. `AUTO_ACKNOWLEDGE`, `CLIENT_ACKNOWLEDGE`, and `DUPS_OK_ACKNOWLEDGE` belong to **non-transacted sessions**; never set `factory.setSessionAcknowledgeMode(Session.CLIENT_ACKNOWLEDGE)` as an extra ack mechanism on a transacted listener.

### 7.2. `JmsTransactionManager` and `@Transactional` on the Listener Method

When the container is configured with `factory.setTransactionManager(billingJmsTransactionManager)`, the container already opens a transaction around the listener invocation. Adding:

```java
@Transactional(transactionManager = "billingJmsTransactionManager")
@JmsListener(
    destination = "billing.requests",
    containerFactory = "billingManagedListenerFactory"
)
public void onRequest(String json) {
    // ...
}
```

is usually redundant for the same boundary and misleads readers into thinking the annotation creates the container transaction. Reserve explicit annotations for **proxied service methods** called outside listeners (such as `AuditBatchPublisher`).

### 7.3. `ErrorHandler` Is Not a Commit/Rollback Tool

A Spring listener container can accept an `ErrorHandler` to log or monitor failures. Never "swallow" exceptions inside the listener assuming a separate error handler will decide to roll back. **Commit/rollback decisions belong to the container's transaction boundary** and whether the callback succeeds or fails.

## 8. Experimental Verification: Rollback, Redelivery, and Shared Send/Receive Transactions

Verify against a real broker or equivalent integration environment. Use dedicated test queues `billing.requests.test` and `billing.processed.test` so real messages are untouched.

### 8.1. Test A — Listener Local JMS Transaction Rollback

Listener:

```java
import java.util.concurrent.atomic.AtomicBoolean;
import org.springframework.jms.annotation.JmsListener;
import org.springframework.stereotype.Component;

@Component
public class RetryOnceTestListener {
    private final AtomicBoolean failFirst = new AtomicBoolean(true);

    @JmsListener(
        destination = "billing.requests.test",
        containerFactory = "billingLocalListenerFactory"
    )
    public void receive(String payload) {
        if ("retry-once".equals(payload)
                && failFirst.compareAndSet(true, false)) {
            throw new IllegalStateException(
                    "Injected failure before JMS commit");
        }

        System.out.println("processed=" + payload);
    }
}
```

Send a test message:

```java
jmsTemplate.convertAndSend("billing.requests.test", "retry-once");
```

**Expected:** on first delivery, the listener throws → JMS rollback; if broker/client policy permits redelivery, the listener receives it again and succeeds on the next attempt → JMS commit. `AtomicBoolean` is only for **single-instance testing**, not production idempotency; with high concurrency the broker could pick another consumer, so set **1 consumer instance** for this test.

During testing, set the test factory concurrency to `1`, cap retries, and log `eventId` for correlation. If the retry does not appear, inspect delay policy, listener lifecycle, connection errors, and DLQ rather than assuming the transaction vanished.

### 8.2. Test B — Send and Receive Sharing `JmsTransactionManager`

With `billingManagedListenerFactory`:

```java
@JmsListener(
    destination = "billing.requests.test",
    containerFactory = "billingManagedListenerFactory"
)
public void route(String payload) {
    jmsTemplate.convertAndSend(
        "billing.processed.test", "done:" + payload);

    if ("rollback".equals(payload)) {
        throw new IllegalStateException(
            "Rollback receive and output send together");
    }
}
```

Test procedure:

1. Send `ok` to input: output `done:ok` is committed after the listener succeeds.
2. Send `rollback`: listener throws an exception. Before any successful retry, **you must not see a committed output `done:rollback`** if the send truly participates in the same JMS transaction.
3. Verify the input was rolled back / redelivered according to broker policy.
4. To avoid a retry storm during testing, use a short retry policy and dedicated DLQ/quarantine for `rollback` failures.

If the output still appears despite the input transaction rolling back, a likely cause is `JmsTemplate` using a **different ConnectionFactory or session**, running the send outside the input transaction. Check wiring, manager, and provider transaction support before blaming the broker.

### 8.3. Test C — DB Commits, Crash Before JMS Commit

Steps on staging/test:

```text
1. Listener receives E42.
2. BillingService commits PostgreSQL (with unique inbox).
3. Deliberately kill the JVM before container JMS commit.
4. Restart the listener.
5. Broker may redeliver E42.
6. BillingService sees E42 already committed and skips applying the side effect twice.
7. Listener completes normally; JMS transaction commits.
```

Measure **not only** `JMSRedelivered`, but also inbox row counts, business DB state, and how many times side effects committed.

### 8.4. Quick Verification Matrix

| Test Case | Configuration | PASS Criterion |
|---|---|---|
| Listener success | Local `sessionTransacted=true` | One successful business execution, JMS ACK after callback |
| Listener exception | Local transacted | Rollback and redelivery per policy |
| Listener catch + return | Local transacted | Demonstrates wrong-commit hazard so code can be fixed |
| Managed JMS transaction | `JmsTransactionManager` on container | Receive and output send roll back together on same session/factory |
| Transactional publisher | `@Transactional("billingJmsTransactionManager")` | Both JMS sends commit together or roll back together |
| Different ConnectionFactory | Two JMS factories | Never assumed to share one local transaction |
| DB failure | DB `@Transactional` service + transacted listener | DB rolls back, JMS rolls back if exception propagates |
| Crash after DB commit | DB inbox + transacted listener | Business effect is not duplicated even upon redelivery |
| Poison message | Listener always fails | Bounded retries, routed to DLQ/quarantine per broker |
| Multiple workers | Concurrency `1-3` | Each worker/session has its own transaction; no global ordering assumed |

## 9. Operational Limitations to Document Clearly

### 9.1. Redelivery Policy Lives Outside `sessionTransacted`

`sessionTransacted=true` only determines **delivery commit/rollback** on the listener. Redelivery delay, max delivery attempts, DLQ, and poison-message behavior must be configured/tested on the broker and, for some clients like Classic, potentially via client-side policy.

Minimal illustrative XML for Artemis `etc/broker.xml`:

```xml
<address-settings>
  <address-setting match="billing.requests">
    <redelivery-delay>2000</redelivery-delay>
    <max-delivery-attempts>5</max-delivery-attempts>
    <dead-letter-address>DLQ</dead-letter-address>
  </address-setting>
</address-settings>
```

Place this inside the existing `<address-settings>`. **The DLQ needs an actual queue/binding or compatible auto-create policy**; this XML alone does not prove failed messages land safely in a DLQ queue. Never copy this snippet into Classic's `activemq.xml`.

### 9.2. Local JMS Transactions Do Not Replace Idempotency

During broker crashes, network drops, producer retries, or asynchronous dual commits, messages can still be redelivered. Use a stable `eventId` and a unique inbox/business constraint inside the DB transaction to guard side effects.

### 9.3. Do Not Hold Transactions Open Too Long

A listener taking 5 minutes making repeated REST calls before returning holds the message in flight along with its JMS transaction, raising lock/resource usage and recovery time. For long-running work, split into persistent job/stage states with timeouts, idempotency, and deliberate ACKs; never use a JMS transaction as an unbounded resource lock.

### 9.4. One Local Transaction Manager on One Broker Is Not an XA Bridge

If a listener receives from broker A and sends to broker B, a `JmsTransactionManager` attached to A **cannot** commit both A and B atomically. Use outbox/inbox or a real XA transaction coordinator if requirements strictly demand it.

## 10. Quick Diagnostic Checklist

When operators report "`@JmsListener` fails yet messages never return," check in order:

1. Which **containerFactory** does the listener actually use? Does it set `sessionTransacted=true` or `JmsTransactionManager`?
2. Does the exception **escape** the listener method, or was it caught and swallowed?
3. Did `@Transactional` accidentally pick the DB manager instead of a JMS manager?
4. With `JmsTransactionManager`, do the manager and `JmsTemplate` share the exact same factory?
5. Did async/new-thread logic move the operation off the thread-bound transaction?
6. Is a broker redelivery delay, delivery limit, DLQ, or filter/selector active?
7. Are you inspecting the right queue/subscription and the right broker?
8. Was a duplicate legitimately ignored by an idempotent consumer while logs looked like no redelivery occurred?
9. Is the message actually still unacknowledged/in-flight, or did the container stop due to connection/TLS/credential errors?
10. Was there an indeterminate JMS commit outcome after a network drop; do logs and metrics separate broker ACK from DB side effects?

## 11. Applied Exercises

1. A `@JmsListener` has only `@Transactional`, while the app has `DataSourceTransactionManager` as default. Why can't you assume the JMS receive will roll back when the service fails? How do you fix the listener factory?
2. A listener uses `sessionTransacted=true`. Inside the handler, a developer catches `SQLException`, logs it, and returns. How can the message get wrongly acknowledged?
3. Compare `factory.setSessionTransacted(true)` and `factory.setTransactionManager(new JmsTransactionManager(cf))` in transaction scope and `JmsTemplate` participation.
4. A listener uses `billingManagedListenerFactory`, receives E42, sends to `billing.processed`, and then throws an exception. Which conditions must hold for the output send to roll back with the input receive?
5. A service uses PostgreSQL, commits DB, and crashes before JMS ACK. Does `JmsTransactionManager` prevent double-crediting points? What additional mechanism is needed?
6. Write an Artemis integration test where a listener fails on first delivery and succeeds on the second; measure delivery count, `JMSRedelivered`, and queue state.
7. When both JMS and DB transaction managers exist, how should you name and specify `@Transactional(transactionManager=...)` so selection never relies on defaults?
8. If receiving from Artemis broker A and sending audit messages to Classic broker B, can one `JmsTransactionManager` make both atomic? Outline a safer design.

## 12. References

- [Spring Framework — JMS Integration](https://docs.spring.io/spring-framework/reference/integration/jms.html): `JmsTemplate`, listener containers, JMS transactions.
- [Spring Framework — Annotation-driven JMS Listener Endpoints](https://docs.spring.io/spring-framework/reference/integration/jms/annotated.html): `@JmsListener` and listener container factories.
- [Spring Framework — JMS Transaction Manager API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/jms/connection/JmsTransactionManager.html): local JMS transactions and thread-bound sessions.
- [Spring Framework — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html): `@Transactional` and transaction manager selection.
- [Spring Boot — JMS](https://docs.spring.io/spring-boot/reference/messaging/jms.html): starters, auto-configured factories, listener defaults, and configurers.
- [ActiveMQ Artemis — Message Redelivery and Undelivered Messages](https://artemis.apache.org/components/artemis/documentation/latest/undelivered-messages.html): retries, redelivery delay, and DLQ.

**Takeaway:** `sessionTransacted=true` lets a Spring listener container **commit JMS on callback success and roll back on callback failure**. `JmsTransactionManager` brings JMS transactions into Spring's transaction infrastructure, useful when sharing one JMS session between listener and `JmsTemplate` or using `@Transactional` on publishing services. Both **cover only compatible JMS resources**, never making database or cross-broker operations atomic automatically. When combining JMS and a DB, **commit the DB before JMS ACK**, let exceptions propagate on failure, and enforce **idempotency/inbox** to handle redelivery safely.
