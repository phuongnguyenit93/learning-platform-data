# Distinguishing Transient Errors, Permanent Errors, and Poison Messages

> **Chapter:** Redelivery and DLQ  
> **Scope:** Java/JMS consumers processing messages via Apache ActiveMQ Artemis and ActiveMQ Classic.  
> **Goal:** Classify failures by **recoverability via retry**, identify *poison messages*, choose between **retry / idempotent success / quarantine / DLQ**, configure the broker appropriately, and verify using message IDs and redelivery states.

## 1. All Exceptions Look Alike, Yet Not Every Error Should Be Retried

A consumer receives three messages from queue `orders.tasks`:

| Message | What happened | Should it be retried as-is? |
| --- | --- | --- |
| **M1:** valid order, payment API returns HTTP 503 due to maintenance | Dependent service temporarily unavailable | **Yes**, bounded attempts, backoff, combined with circuit breaker |
| **M2:** payload missing required `orderId`, schema version valid | Message content violates contract | **No**, producer or data must be fixed; move to quarantine for investigation |
| **M3:** valid content yet every attempt throws an exception | Could be a handler bug, edge-case data, permissions, or a prolonged dependency outage | **Do not conclude from a single exception**; verify repeatability and cause, cap retries then isolate if no progress |

If the consumer calls `session.rollback()` infinitely for all three, M2 will be redelivered endlessly without ever changing. It burns CPU, logs, I/O, can block subsequent messages, and bloats queues/DLQs.

Conversely, if the consumer **ACKs everything on error**, M1 may be lost completely, even though simply waiting for the API to recover would let it succeed.

**Principle:** The retry decision depends on **failure type, root cause, whether external conditions can change over time, and consequences of re-execution**—not simply whether an exception is checked or unchecked.

```mermaid
flowchart TD
    A[Consumer receives message] --> V{Parse + validate}
    V -->|Permanent payload/schema error| Q[Quarantine safely then ACK/commit original]
    V -->|Valid| P[Execute business logic]
    P -->|Success| C[Commit/ACK]
    P -->|Already processed via idempotency| C
    P -->|Potentially self-recovering error| R{Retry budget left?}
    R -->|Yes| B[Rollback/recover; backoff and redelivery]
    B --> A
    R -->|No| D[DLQ, investigate and recover safely]
    P -->|Config/permission/unclear bug| U[Pause/circuit breaker, investigate]
    U --> R
```

This diagram is a decision model; **manual quarantine** and **broker automatic DLQ** are two processing paths that can be used separately or together—do not confuse their names and meanings.

## 2. Three Concepts: Transient, Permanent, Poison

### 2.1. Transient Error

A transient error is one that **is likely to disappear if retried after external conditions change**, provided retrying is safe for business state.

Examples:

- TCP connection to DB reset, brief DB failover; stale service discovery.
- HTTP `429 Too Many Requests`: respect rate limits and `Retry-After` if present.
- HTTP `502`/`503`/`504` due to overloaded or deploying dependency.
- Deadlock/serialization conflict where the transaction can safely re-run.
- Internal rate limits, brief distributed lock loss, laggy replica sync.

**Not every timeout error is safe to retry immediately.** If a payment request succeeded at the target yet the client lost the response, business state is **unknown**, not "not executed." Before resending, use an **idempotency key** or query transaction status.

### 2.2. Permanent / Non-Retryable Error

A permanent error is one that **will not go away merely by redelivering the exact same message under the same conditions**. Examples:

- Malformed JSON, wrong body type, missing required fields.
- `schemaVersion` not yet supported by the consumer, though that could be a **temporary version mismatch** during rollout.
- Invalid ID/enum/unit per contract; negative total amount when prohibited by business rules.
- Target resource permanently deleted or request past its business deadline.
- **Persistent** authentication/authorization misconfiguration; rapid retries will not fix permissions.

**"Permanent" must be understood in context.** HTTP 403 may stem from a bad token fixed via config rather than bad payload; once a new token is deployed tomorrow, the message can be processed. The right action is **not hot-retrying per message**, but fixing the condition/version and then recovering in a controlled way.

### 2.3. What Is a *Poison Message*?

A *poison message* is a message that **repeatedly causes the processing pipeline to fail** and risks continuous redelivery, clogging the system, draining the retry budget, or impacting other messages.

Poison is an **operational state/symptom**, not necessarily a distinct exception class:

- Fixed schema error in payload → poison because parsing fails every time.
- Valid payload triggering a handler bug (e.g., leap-day edge case) → poison for the current code version.
- Dependency blocked for all messages → an entire batch may fail; **not every message** necessarily has corrupt data.
- A message always hitting lock contention and rolling back to the limit → poison by observed behavior, even though data is valid.

In **ActiveMQ Classic**, *poison ACK* also refers to **a client/broker-level signal** when redelivery policy is exhausted, causing the broker to apply dead-letter handling. **Classic's Poison ACK does not mean the application determined the message's JSON is malformed.**

In particular, "retried 5 times" is a **sign of threshold exhaustion**, not proof of error type. The DLQ must retain the reason, sanitized stack trace, and metadata to investigate the true cause.

## 3. Error Classification Matrix at the Consumer

| Symptom | Initial classification | Recommended action | Needs verification |
| --- | --- | --- | --- |
| HTTP 503, DB connection reset | Transient | Retry with backoff, bounded attempts | Downstream health, idempotency |
| HTTP 429 | Transient, throttled | Retry per `Retry-After` or controlled schedule | Per-tenant/API limits; avoid retry storm |
| DB deadlock/serialization failure | Potentially transient | Roll back transaction, retry with jitter | May repeat under identical lock ordering |
| Malformed JSON payload | Permanent for this raw payload | Quarantine, do not hot-retry | Raw bytes, content type, version, producer |
| Unsupported `schemaVersion` | Currently incompatible | Quarantine/route to compatible consumer | Rollout plan, consumers still on old version? |
| Non-existent `orderId` | Business dependency | May retry awaiting eventual consistency or reject | Will ID appear later or is it genuinely invalid? |
| HTTP 400 due to invalid parameters | Usually permanent | Isolate + fix producer | Payload → request mapping |
| HTTP 401/403 | Usually config/permission error | Stop hot retries, alert operations | Expired token or permanent permission issue? |
| DB duplicate key when `eventId` already processed | **Possibly idempotent success** | Verify completed record, then ACK | Do not swallow duplicates from a *different* event |
| Timeout after payment charge call | Result **unknown** | Query by idempotency key, reconcile | Do not charge twice |
| `NullPointerException` repeating on one event | Poison/fixable bug | Very limited retry, quarantine, fix code | Stack trace, schema, deployed version |
| Broker/consumer restarted | Infrastructure event | Allow redelivery per transaction | No duplicate side effects |
| Body exceeds safe size limit | Permanent for current consumer | Quarantine/separate workflow | Need a large-message design? |
| Broker or DB disk full | Widespread outage | Alert, backpressure, reduce ingress | Do not dump all messages to DLQ just due to outage |

### 3.1. Classifying Failures by *Scope*

A single error type can occur at different scopes:

- **Per-message:** only `eventId=42` fails; other events process normally.
- **Per-tenant / per-destination:** all messages for tenant A return 403; other tenants succeed.
- **Per-dependency:** no consumer can reach the DB.
- **Per-deployment:** new code fails to parse schema v2; multiple queues affected.

If all messages fail because the DB is down, automatically dumping **everything** into the DLQ after 3 retries can turn a temporary outage into a massive redrive job. Combine **circuit breaker / consumer pause** and alert thresholds rather than relying solely on per-message delivery counts.

## 4. Controlled Decision Workflow

### 4.1. Classify by Stage, Not Generic Exception Names

A workable pipeline:

```text
Receive message
   |
   +--> Check type/size/schema
   |      +--> Unrecoverable bad data --> quarantine + ACK atomically (when possible)
   |
   +--> Check if eventId already processed?
   |      +--> Already completed -> ACK as idempotent success
   |
   +--> Execute business logic / downstream
          +--> Success -> commit JMS (after side effects)
          +--> Uncertain state -> reconcile via eventId/idempotency key
          +--> Transient -> rollback/recover, backoff, deadline
          +--> Bug/config -> alert, circuit-break, quarantine if no progress
```

**Never blindly retry a non-idempotent operation.** For example, when charging money: `SocketTimeoutException` can occur **after** the server already recorded the payment. Even with a JMS transaction, the broker's local transaction does not include external service transactions.

### 4.2. Retry Budget Is Not Just a Single Integer

Each failure class needs distinct bounds:

- **Attempt count:** max N attempts/deliveries per broker, noting that products define counting differently.
- **Time:** absolute deadline from event emission, e.g., stop retrying after 15 minutes because the order is canceled.
- **Spacing:** exponential backoff up to a cap; add jitter to avoid all consumers retrying simultaneously.
- **System pressure:** cap retrying messages and downstream concurrency; prevent retry storms.
- **Business semantics:** when the deadline expires, the event may require alerting/reconciliation rather than merely dropping into a DLQ.

Illustrative delay sequence:

\[
d_k = \min(d_{\max}, d_0 \times r^{k-1})
\]

With `d0=2s`, factor `r=2`, `dmax=30s`: delays are roughly 2, 4, 8, 16, 30 seconds. This sequence excludes jitter and is an **illustrative** model, not a guarantee that every provider's parameters yield the exact sequence (the initial delivery is not a redelivery).

**Avoid `Thread.sleep(...)` inside a JMS listener to simulate retries.** Threads remain blocked, transactions/acks stay open, in-flight messages and concurrency slots are held; prefer broker/provider redelivery delay or a purpose-built retry queue/scheduled message.

### 4.3. Three Distinct Outcomes

| Outcome | Original ACKed/committed? | Message retained for recovery? | Scenario |
| --- | --- | --- | --- |
| **Retry** | **No**; rollback/recover per mode | Message remains in system | Transient error |
| **Active quarantine** | **Yes**, but only after error copy is safely sent and committed | Quarantine queue with reason, event ID | Unfixable invalid JSON/schema |
| **Broker auto-DLQ** | Broker applies policy after redelivery limit | DLQ if configured properly | Exhausted redelivery after consecutive rollbacks |

Application-sent quarantine **is not automatically the broker's native Dead Letter Queue**. Distinct naming helps separate causes and recovery procedures.

## 5. ACK/Rollback Mechanics Determine Redelivery

### 5.1. With `SESSION_TRANSACTED`

JMS consumer using a transacted session:

```java
Session session = connection.createSession(
        true, Session.SESSION_TRANSACTED);
Message message = consumer.receive(5_000);

try {
    process(message);    // business processing
    session.commit();    // ACK receive within JMS transaction
} catch (TransientProcessingException ex) {
    session.rollback();  // uncommitted message becomes eligible for redelivery
}
```

The `consumer`, `process`, and exception variables here are illustrative; a complete example is in Section 8. **Rollback does not guarantee immediate redelivery**: the provider/broker applies delays, delivery counts, and DLQ limits.

Inside a **JMS local transaction**, sending an error copy to the quarantine queue **and** acknowledging the original message can happen in one `session.commit()` if using **the same session and same broker**. This avoids the window of "deleted original but failed to send error copy." That transaction **does not** span external DBs or HTTP APIs.

### 5.2. With `CLIENT_ACKNOWLEDGE`

In standard `CLIENT_ACKNOWLEDGE`, `Message.acknowledge()` can ACK **all consumed messages in the session**, not only the current one. When needing to roll back an unacknowledged delivery, `session.recover()` asks the provider to redeliver unacknowledged messages per the JMS contract.

Therefore, never write a handler that holds multiple unprocessed messages and tries to ACK only "good messages" if all share **a single CLIENT_ACKNOWLEDGE session**. Dedicate one session per worker or use appropriate transactions.

### 5.3. With `AUTO_ACKNOWLEDGE`

In synchronous `receive()`, the message can be JMS auto-acked **as soon as receive returns successfully**, before code parses JSON, calls the DB, or classifies errors. Catching an exception and logging only means the message will no longer be broker-redelivered for that error.

In asynchronous `MessageListener`, returning cleanly from the callback governs auto-ack under the JMS contract; still, auto-ack should not be relied upon to safeguard external side effects. For consumers requiring controlled retry/quarantine classification, prefer **explicitly understood transaction/ack modes**.

### 5.4. Delivery Count and Redelivery Flag

```java
boolean redelivered = message.getJMSRedelivered();
int deliveryCount = message.propertyExists("JMSXDeliveryCount")
        ? message.getIntProperty("JMSXDeliveryCount") : -1;
```

- `JMSRedelivered` is a hint that the message was delivered before, **not** confirmation that business work succeeded.
- `JMSXDeliveryCount` (when supplied by the provider) usually includes **the initial delivery**. Verify behavior across failover, persistence, consumer close, and broker restart.
- A message **republished by the producer as a new message** can have a new `JMSMessageID`/delivery count despite sharing the same `eventId`; never use delivery count for business deduplication.
- Do not assume `deliveryCount >= 5` means the message **definitely** has a poison payload.

In multi-source systems, attach `failureCategory` and `lastFailureCode` on the quarantined copy rather than trying to mutate properties directly on the received message: received JMS messages are normally read-only.

## 6. Apache ActiveMQ Artemis Configuration: Broker Redelivery and DLQ

Artemis allows setting policies via **address settings** in `broker.xml`. To test independently, create three ANYCAST addresses: source queue, broker auto-DLQ, and application-sent quarantine queue.

### 6.1. Address/Queue Declarations

Fragment inside `<addresses>` of Artemis `broker.xml`:

```xml
<address name="lab.errors.in">
    <anycast>
        <queue name="lab.errors.in" durable="true"/>
    </anycast>
</address>

<address name="lab.errors.dlq">
    <anycast>
        <queue name="lab.errors.dlq" durable="true"/>
    </anycast>
</address>

<address name="lab.errors.quarantine">
    <anycast>
        <queue name="lab.errors.quarantine" durable="true"/>
    </anycast>
</address>
```

Here:

- `lab.errors.in`: receives business events.
- `lab.errors.dlq`: destination where the broker moves messages exceeding delivery limits.
- `lab.errors.quarantine`: application proactively routes permanently broken payloads along with diagnostics without waiting for broker retries to exhaust.

Do not use production queue names for the lab. If broker security is enabled, create matching `send/consume` permissions; permission to send to quarantine does not imply permission to browse/delete the DLQ.

### 6.2. Retry/DLQ Settings

Fragment placed inside `<address-settings>`, not the entire `broker.xml`:

```xml
<address-setting match="lab.errors.in">
    <dead-letter-address>lab.errors.dlq</dead-letter-address>
    <max-delivery-attempts>5</max-delivery-attempts>

    <redelivery-delay>2000</redelivery-delay>
    <redelivery-delay-multiplier>2.0</redelivery-delay-multiplier>
    <max-redelivery-delay>30000</max-redelivery-delay>
</address-setting>
```

Meaning:

| Property | Role | Caution |
| --- | --- | --- |
| `dead-letter-address` | Address receiving dead-lettered messages from source | Target address/queue must be provisioned and routed properly |
| `max-delivery-attempts` | Limit on broker delivery attempts before moving to dead-letter | Verify initial delivery counting and move timing on your exact Artemis version |
| `redelivery-delay` | Redelivery delay after rollback/cancel | Does not delay initial send |
| `redelivery-delay-multiplier` | Backoff multiplier across retries | Does not automatically add random jitter unless configured |
| `max-redelivery-delay` | Upper cap on delay growth | Not the total business deadline |

**Do not leave `max-delivery-attempts=-1` (unlimited retries) on queues prone to poison messages** without circuit-breaking, retry stopping, or compensating alerts. Verify defaults and negative/positive semantics against your running Artemis version.

Artemis routes exhausted messages to a **dead-letter address**; the message is then routed into queues bound to that address. Do not confuse `dead-letter-address` with an arbitrary queue name "moved to" without routing.

### 6.3. Progression of a Transient Error

```text
Producer -> lab.errors.in: M1
                         |
                   Delivery #1 -> DB timeout -> rollback
                         |
                   Wait redelivery-delay
                         |
                   Delivery #2 -> DB timeout -> rollback
                         |
                   Delivery #3 -> DB OK -> session.commit()
                         |
                   Done: does not enter DLQ
```

This is the desired outcome **if** the dependency recovers, the worker still has retry budget, and business logic is safe to re-run.

### 6.4. When the Broker Moves to DLQ

```text
Producer -> lab.errors.in: M2
  -> delivery #1: rollback
  -> delivery #2: rollback
  -> ...
  -> exceeds max-delivery-attempts policy
  -> broker moves M2 to lab.errors.dlq
  -> alert / investigate / fix / controlled re-drive
```

Do not look at a single queue-depth chart and conclude messages were "lost": after dead-lettering, **the source queue drops while the DLQ rises**. Monitor both.

## 7. ActiveMQ Classic: Redelivery and Dead-Letter Policy Differ from Artemis

ActiveMQ Classic traditionally lets client `RedeliveryPolicy` specify retry count and spacing. When redelivery limits are exhausted, **the Classic client can send a poison ACK**, and the broker applies `deadLetterStrategy` to handle the message.

### 7.1. Configuring Redelivery on a Classic Java Client

Java `javax.jms` example, Classic 5.x client:

```java
import org.apache.activemq.ActiveMQConnectionFactory;
import org.apache.activemq.RedeliveryPolicy;

ActiveMQConnectionFactory factory =
        new ActiveMQConnectionFactory("tcp://localhost:61616");

RedeliveryPolicy policy = factory.getRedeliveryPolicy();
policy.setInitialRedeliveryDelay(1000);
policy.setRedeliveryDelay(2000);
policy.setUseExponentialBackOff(true);
policy.setBackOffMultiplier(2.0);
policy.setMaximumRedeliveries(4);
```

**Important:**

- `maximumRedeliveries=4` configures **redelivery count** after the first delivery in Classic client policy; do not copy that value into Artemis `max-delivery-attempts` and assume equivalence.
- This is a **client policy** example; not every message consumption path on the broker obeys it automatically. Non-OpenWire clients or applications on Artemis Core require their corresponding policy configuration.
- Actual retry behavior also depends on transactions, rollbacks, consumer prefetch, and Classic mechanisms. Measure redelivery timing, check poison ACK, and inspect the DLQ on your specific version.

### 7.2. Configuring DLQ on a Classic Broker

`activemq.xml` fragment inside `destinationPolicy`, following Classic policy structure:

```xml
<destinationPolicy>
    <policyMap>
        <policyEntries>
            <policyEntry queue="lab.errors.in">
                <deadLetterStrategy>
                    <individualDeadLetterStrategy
                        queuePrefix="DLQ."
                        useQueueForQueueMessages="true"/>
                </deadLetterStrategy>
            </policyEntry>
        </policyEntries>
    </policyMap>
</destinationPolicy>
```

With `individualDeadLetterStrategy`, a queue like `lab.errors.in` is typically dead-lettered to `DLQ.lab.errors.in` using the prefix above. Verify naming and security against active policies; Classic also has a shared DLQ, differing from Artemis's `dead-letter-address` model.

**Never place both Artemis and Classic XML fragments into the same broker.** Configuration and retry ownership differ:

| Aspect | Artemis | Classic |
| --- | --- | --- |
| Typical backoff/DLQ config | Broker `address-setting` | Client `RedeliveryPolicy` and broker `deadLetterStrategy` |
| Delivery limit | `max-delivery-attempts` | Classic client `maximumRedeliveries` |
| Dead-letter mechanism | Broker routes to `dead-letter-address` | Client can send `poison ACK`, broker applies DLQ strategy |
| Impact of changing client | Focus on verifying broker policy + client behavior | A new client might not apply `RedeliveryPolicy` like legacy Classic clients |

In both systems, invalid-payload errors **should not wait through every retry** if the consumer can definitively determine they are unrecoverable and has a safe quarantine path.

## 8. Java/JMS Example: Classify, Roll Back Transient, and Quarantine Permanent

The following example runs against **Apache ActiveMQ Artemis**, JMS 2.0 `javax.jms` namespace. It verifies three distinct outcomes in one queue:

- `good`: valid message, processed successfully and committed.
- `flaky`: simulates a transient DB error on the first two attempts; rolls back and succeeds on the next.
- `invalid`: malformed JSON; sends an error copy to `lab.errors.quarantine` and ACKs the original **in the same local JMS transaction**.

The example does not hit a real DB, avoiding the false impression that a JMS transaction covers external side effects.

### 8.1. Dependencies and Prerequisites

Maven Java 17, e.g., Artemis 2.50.0 with Jackson:

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>

<dependencies>
    <dependency>
        <groupId>org.apache.artemis</groupId>
        <artifactId>artemis-jms-client</artifactId>
        <version>2.50.0</version>
    </dependency>
    <dependency>
        <groupId>com.fasterxml.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
        <version>2.17.2</version>
    </dependency>
</dependencies>
```

The broker needs a Core acceptor at `tcp://localhost:61616` and the queues/policy from Section 6. The example uses `javax.jms`; for `jakarta.jms`, update both client artifact and imports. On the lab broker, run only **one consumer** on the source queue, with no other tests or production traffic using `lab.errors.*`.

### 8.2. Purposeful Test Code

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

import javax.jms.Connection;
import javax.jms.DeliveryMode;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TextMessage;

import java.util.HashSet;
import java.util.Set;
import java.util.UUID;

public final class PoisonClassificationProbe {
    private static final ObjectMapper JSON = new ObjectMapper();

    static final class PermanentPayloadException extends Exception {
        PermanentPayloadException(String reason) { super(reason); }
    }

    static final class TransientProcessingException extends Exception {
        TransientProcessingException(String reason) { super(reason); }
    }

    private static void require(boolean condition, String reason) {
        if (!condition) throw new IllegalStateException(reason);
    }

    private static void seed(Session tx, MessageProducer producer,
                             String runId, String kind, String body)
            throws Exception {
        TextMessage message = tx.createTextMessage(body);
        message.setStringProperty("labRunId", runId);
        message.setStringProperty("kind", kind);
        message.setStringProperty("eventId", runId + ":" + kind);
        producer.send(message);
    }

    private static void validatePayload(String body)
            throws PermanentPayloadException {
        final JsonNode root;
        try {
            root = JSON.readTree(body);
        } catch (Exception parseError) {
            throw new PermanentPayloadException("MALFORMED_JSON");
        }

        if (root == null || !root.isObject()
                || !root.hasNonNull("eventType")
                || !"OrderCreated".equals(
                    root.path("eventType").asText(null))) {
            throw new PermanentPayloadException("UNSUPPORTED_SCHEMA");
        }
    }

    public static void main(String[] args) throws Exception {
        String url = args.length == 0
                ? "tcp://localhost:61616" : args[0];
        String runId = UUID.randomUUID()
                .toString().replace("-", "");

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(url);

        String user = System.getenv("ARTEMIS_USER");
        String password = System.getenv("ARTEMIS_PASSWORD");
        try (Connection connection = user == null
                ? factory.createConnection()
                : factory.createConnection(user, password)) {

            // Same transacted JMS Session:
            // receiving/ACKing original and sending quarantine commit atomically.
            Session tx = connection.createSession(
                    true, Session.SESSION_TRANSACTED);

            Queue input = tx.createQueue("lab.errors.in");
            Queue quarantine = tx.createQueue("lab.errors.quarantine");

            MessageProducer seedProducer = tx.createProducer(input);
            seedProducer.setDeliveryMode(DeliveryMode.PERSISTENT);
            MessageProducer quarantineProducer =
                    tx.createProducer(quarantine);
            quarantineProducer.setDeliveryMode(DeliveryMode.PERSISTENT);

            // Dedicated run ID; selector limits consumption to this run's messages.
            // Does not substitute for an isolated lab queue without other workers.
            seed(tx, seedProducer, runId, "good",
                    "{\"eventType\":\"OrderCreated\"}");
            seed(tx, seedProducer, runId, "flaky",
                    "{\"eventType\":\"OrderCreated\"}");
            seed(tx, seedProducer, runId, "invalid", "{bad-json");
            tx.commit();

            MessageConsumer consumer = tx.createConsumer(
                    input, "labRunId = '" + runId + "'");
            connection.start();

            Set<String> completed = new HashSet<>();
            int transientFailures = 0;
            long deadlineNanos = System.nanoTime()
                    + java.util.concurrent.TimeUnit.SECONDS.toNanos(45);

            while (completed.size() < 3
                    && System.nanoTime() < deadlineNanos) {

                Message message = consumer.receive(2500);
                if (message == null) continue;

                String kind = message.getStringProperty("kind");
                String eventId = message.getStringProperty("eventId");
                int deliveryCount = message.propertyExists("JMSXDeliveryCount")
                        ? message.getIntProperty("JMSXDeliveryCount") : -1;

                try {
                    if (!(message instanceof TextMessage)) {
                        throw new PermanentPayloadException(
                                "UNSUPPORTED_MESSAGE_TYPE");
                    }
                    String body = ((TextMessage) message).getText();
                    validatePayload(body);

                    // Simulates dependency failure, NOT a real DB.
                    if ("flaky".equals(kind) && transientFailures < 2) {
                        transientFailures++;
                        throw new TransientProcessingException(
                                "SIMULATED_DB_TIMEOUT");
                    }

                    System.out.printf(
                            "SUCCESS %s, deliveryCount=%d%n",
                            eventId, deliveryCount);

                    // In production: use idempotency key and process DB
                    // before JMS commit, accounting for two-system failure windows.
                    tx.commit();
                    completed.add(kind);

                } catch (PermanentPayloadException permanent) {
                    // Move invalid message to quarantine before ACKing original.
                    // Same local JMS transaction (same broker).
                    try {
                        String originalBody =
                                message instanceof TextMessage
                                    ? ((TextMessage) message).getText()
                                    : "<unsupported message type>";

                        TextMessage parked =
                                tx.createTextMessage(originalBody);
                        parked.setStringProperty("originalEventId", eventId);
                        parked.setStringProperty("labRunId", runId);
                        parked.setStringProperty(
                                "failureCategory", "PERMANENT");
                        parked.setStringProperty(
                                "failureCode", permanent.getMessage());

                        quarantineProducer.send(parked);
                        tx.commit();   // Atomic: send copy + ACK original.
                        completed.add(kind);
                        System.out.println(
                                "QUARANTINE " + eventId + " / " +
                                permanent.getMessage());
                    } catch (Exception quarantineFailure) {
                        tx.rollback();
                        throw quarantineFailure;
                    }

                } catch (TransientProcessingException transientFailure) {
                    System.out.printf(
                            "RETRY %s, deliveryCount=%d, reason=%s%n",
                            eventId, deliveryCount,
                            transientFailure.getMessage());
                    tx.rollback();    // Broker determines delay/redelivery.

                } catch (Exception unexpected) {
                    tx.rollback();
                    throw unexpected;
                }
            }

            require(completed.equals(Set.of("good", "flaky", "invalid")),
                    "Did not complete all cases: " + completed);

            // Browser only inspects quarantine, DOES NOT consume error record.
            javax.jms.QueueBrowser browser =
                    tx.createBrowser(quarantine,
                            "labRunId = '" + runId + "'");
            int parkedCount = 0;
            try {
                java.util.Enumeration<?> e = browser.getEnumeration();
                while (e.hasMoreElements()) {
                    Message m = (Message) e.nextElement();
                    parkedCount++;
                    System.out.println("PARKED "
                            + m.getStringProperty("originalEventId"));
                }
            } finally {
                browser.close();
            }

            // Browser does not alter the receiving JMS transaction.
            tx.commit();
            require(parkedCount == 1,
                    "Expected exactly one quarantine record: " + parkedCount);
            System.out.println("PASS: success + transient + permanent");
        }
    }
}
```

**Expected result in the lab** (ordering varies with dispatch/delay):

```text
SUCCESS ...:good, deliveryCount=1
RETRY ...:flaky, deliveryCount=1, reason=SIMULATED_DB_TIMEOUT
QUARANTINE ...:invalid / MALFORMED_JSON
RETRY ...:flaky, deliveryCount=2, reason=SIMULATED_DB_TIMEOUT
SUCCESS ...:flaky, deliveryCount=3
PARKED ...:invalid
PASS: success + transient + permanent
```

Some `deliveryCount` lines may differ under special states; the application **does not use count for business decisions**, only printing it for observation. If it fails to finish within 45 seconds, inspect broker policy, consume/send permissions, DLQ, selector, and redelivery schedule.

**Important on atomicity:** The application uses **the same transacted JMS Session** to receive the original and send the quarantine copy. If `tx.commit()` succeeds, both JMS operations commit together on the broker. If the handler modifies an **external database**, a local JMS transaction does not guarantee atomicity with the DB; you need idempotency/inbox/outbox or another coordination pattern.

**Important on data:** The lab code copies the raw failing body for investigation. Production must enforce payload size limits, quarantine access controls, retention, and PII handling. Never log full raw messages or stack traces containing credentials. Quarantine records should include a controlled `reasonCode`, `eventId`, timestamp, message source, schema version, and redrive runbook.

### 8.3. How to Test Automatic Broker DLQ Separately

The Section 8 demo handles permanent errors **before** retries run out, so `lab.errors.dlq` has no reason to grow. To test **broker auto-DLQ**, create an isolated case—for example, a valid message where the handler always returns a transient error:

```java
// A transacted session and consumer on lab.errors.in:
Message m = consumer.receive(5_000);
if (m != null && "alwaysFail".equals(
        m.getStringProperty("kind"))) {
    session.rollback();
}
```

Repeat per the configured redelivery policy within a bounded test window and observe the source queue drain while `lab.errors.dlq` increments once `max-delivery-attempts` is exceeded. Never call `session.commit()` on the error branch, and do not manually send a quarantine copy for the same message while testing DLQ so the two mechanisms stay clearly separated.

In a real lab, use messages with distinct `eventId`/`labRunId` and broker metrics to verify which message moved; do not just measure total count of a pre-existing DLQ.

## 9. DLQ Is Not the End of the Business Lifecycle

A message in the DLQ is **isolated from the main processing path**, yet the business workflow has not automatically finished. A clear runbook is needed:

1. **Detect:** alert on DLQ growth, aged messages, poison ACK/rollback rate, errors by tenant/schema version.
2. **Isolate:** correlate `eventId`, `JMSMessageID`, `JMSXDeliveryCount` (if supported), source queue, error code, consumer version, and first/last failure timestamps.
3. **Reclassify:** truly bad payload, consumer bug, prolonged outage, or uncertain external DB state?
4. **Fix root cause:** fix producer/schema, deploy handler, grant proper permissions, or restore dependency.
5. **Controlled re-drive:** select eligible messages, rate-limit, enforce idempotency, log operator/ticket trail; never flood the main queue.
6. **Verify outcome:** ACK/commit complete, DLQ drops, no duplicate side effects; record RCA conclusions.
7. **Retention:** set error retention windows and sensitive-data handling rules so the DLQ does not grow indefinitely into a storage hazard.

**Never automatically re-drive the entire DLQ every minute.** If the error is unfixed, messages cycle back into the DLQ, creating a loop and adding broker load.

### 9.1. Keep Enough Information Without Leaking Data

Quarantine/DLQ records should include, within data-policy limits:

| Metadata | Reason |
| --- | --- |
| `originalDestination` | Know which queue/address the message came from |
| `eventId` / business key | Correlate producer, DB, and consumer |
| `failureCategory` / `failureCode` | Aggregate by root cause, classify retryability |
| `schemaVersion` and consumer version | Identify deployment compatibility errors |
| `firstFailureAt` / `lastFailureAt` | Know outage duration and processing timeline |
| Broker-provided delivery count | Distinguish retries and potential duplicate deliveries |
| Payload or secure reference | Enable repair/re-drive with appropriate permissions |

Do not stuff unbounded stack traces into JMS properties; oversized messages/properties can cause other failures. For sensitive raw payloads, store securely in an access-controlled store and use a reference/correlation ID rather than replicating raw data everywhere.

## 10. Proper Observability: Do Not Confuse Outage with Poison

### 10.1. Four Metric Groups to View Together

| Group | Metric / signal | Interpretation |
| --- | --- | --- |
| **Source queue** | message count, delivering/inflight, age of oldest, enqueue/dequeue | Is queue growing due to slow processing or continuous rollbacks? |
| **Redelivery** | actual count and delay, `JMSXDeliveryCount` distribution, rollback rate | Are many new messages failing or only a few IDs looping? |
| **DLQ/quarantine** | ingress count by `failureCode`, queue depth, and age | Is unrecoverable failure volume increasing? |
| **Dependency/consumer** | HTTP 429/503, DB latency, exceptions by handler version, CPU, thread pool | Per-message error or widespread outage? |

If **most messages** fail with `DB_CONNECTION_REFUSED`, prioritize fixing the DB or pausing ingestion in a controlled way. If only **one `eventId`** repeats `VALIDATION_ERROR`, that is a clear poison candidate.

### 10.2. Distinguishing Loss, Duplicates, and Isolation

- **True loss:** neither broker nor handler holds the message or required side effect, nor is it in DLQ/quarantine/backup.
- **Duplicate delivery:** message received again after uncertain rollback/ACK or producer retry; requires idempotency.
- **Isolation:** message still exists in DLQ/quarantine; business processing has not succeeded.
- **Blocked by retries:** main queue still holds the message, possibly in-flight or scheduled for redelivery; do not jump to concluding the producer stopped publishing.

From an SLA standpoint, both "stuck in DLQ" and "re-driving endlessly" represent **unfinished business debt** requiring accountable resolution.

## 11. When Should Failures Not Be Called Poison?

A system has five consumers and every message hits HTTP 503 during a DB deployment:

- This is a **dependency outage**; defining every message as poison after three rollbacks will send thousands of valid events to the DLQ.
- Better remedies include **tuning concurrency**, reducing ingress pressure, pausing/restarting listeners via health checks, circuit breaking, and retrying once the dependency recovers.
- A broker retry budget is still necessary to prevent infinite loops, but it should reflect **expected outage duration** and backlog capacity.

Conversely, a single message containing `{"amount":"NaN"}` fails parsing every time:

- Changing the delay from 2 seconds to 20 seconds only makes the failure repeat more slowly.
- Active quarantine with a reason code, fixing the producer/data, and then re-driving is the right path.
- Without an atomic quarantine path, relying on bounded broker redelivery and DLQ is still better than ACKing and dropping the failed record.

**Therefore, do not classify errors as "data" vs. "infrastructure" solely from Java exception class names.** For example, `IllegalArgumentException` may be a code bug; `SQLException` may indicate a permanent constraint violation or a transient deadlock. Inspect **error codes** and **context**.

## 12. Technical Pitfalls to Avoid

### Pitfall 1: Catching Exceptions and Returning Normally Under AUTO_ACK

```java
consumer.setMessageListener(message -> {
    try {
        process(message);
    } catch (Exception ex) {
        log(ex);
        // Returning normally may cause the message to be auto-acked.
    }
});
```

This is an **anti-example**, not a recommended pattern. With an `AUTO_ACK` listener, returning cleanly despite a failure can forfeit redelivery. Use explicit transactions and error handling.

### Pitfall 2: Retrying Continuously with No Delay

A single poison message can burn CPU and flood logs very quickly. Retries must have **limits, backoff, observability, and isolation**; especially during mass failures, use a circuit breaker rather than raising per-message retries.

### Pitfall 3: ACKing Before Sending the Copy to Quarantine

```text
Original ACK succeeds
   |
   X  Quarantine broker or network fails
   |
No original left to replay; error copy never saved either.
```

Within the same JMS broker, use **the same transacted session** to send to quarantine and acknowledge the original in one commit. Across two brokers or an external store, design another reliability mechanism; atomicity is not automatic.

### Pitfall 4: Believing `JMSRedelivered=false` Means Unprocessed

Producer retries can produce a **new** message (delivery count 1) even if the business event was already processed; consumer failover can redeliver a message after side effects committed. Deduplicate using the **business event ID**, never just a JMS header.

### Pitfall 5: Using `PRE_ACKNOWLEDGE` for Work Requiring Retry

**Artemis `PRE_ACKNOWLEDGE`** mode acknowledges on the broker before delivery; rolling back after a handler failure cannot guarantee expected redelivery. Do not pick this mode for workloads requiring at-least-once semantics; keep ACK mode selection aligned with error handling.

### Pitfall 6: Relying on Strict Ordering Across Redeliveries

Rollbacks and redelivery delays can let later messages be processed ahead of a retrying message. If business rules require ordering by `orderId`, design message groups/partitions, limit concurrency, or add dedicated ordering checks. Never promise "messages sent first will always commit first" when retries and DLQs are active.

### Pitfall 7: Using DLQ Presence to Conclude Permanent Failure

The DLQ is a **blast-radius containment** mechanism, not a perfect semantic classifier. A message in the DLQ due to exhausted retries may succeed immediately once a dependency recovers. Investigate before deleting or modifying.

### Pitfall 8: Using Identical Numbers Across Different Clients/Brokers

Classic `maximumRedeliveries` and Artemis `max-delivery-attempts` **differ in control boundary and counting**; Classic brokers may receive poison ACKs from clients, whereas Artemis typically enforces limits in broker address settings. Test on the **exact client, broker, protocol, and version** rather than copying numbers.

## 13. Acceptance Test Matrix

| Case | How failure is induced | Expected behavior |
| --- | --- | --- |
| T1: Success | Valid payload, downstream OK | Processed once, commit/ACK |
| T2: Transient recovery | Two timeouts then success | Roll back twice; redelivery after delay; no DLQ |
| T3: Invalid JSON | Permanently malformed body | Quarantine + ACK original **in same JMS transaction**; no hot retry |
| T4: Always fail | Handler always rolls back | Broker moves to DLQ after threshold; does not clog source queue forever |
| T5: Widespread outage | DB down across all consumers | Circuit-break/pause/backpressure; do not dump everything to DLQ immediately |
| T6: Unknown result | Downstream charge succeeded yet client timed out | Reconcile by idempotency key; no double charge |
| T7: Quarantine failure | Quarantine send/commit fails | Original **is not** ACKed independently; eligible for retry |
| T8: Consumer crash | Crash after DB commit, before JMS commit | Message may redeliver; idempotency prevents duplicate side effects |
| T9: DLQ re-drive | Fix consumer then replay an event with old `eventId` | Controlled processing, no duplicated side effects |
| T10: Mixed tenant | Only tenant A gets 403, tenant B OK | Failure isolated per tenant without blocking entire queue where possible |
| T11: TTL/expiry | Message expires before retry | Handled per expiry/retention policy; do not confuse expired with poison |
| T12: Broker misconfig | Missing DLQ address or send permission | Alert/config test fails visibly; no silent false success |

### 13.1. How to Correlate by ID

Record in test fixtures and sanitized logs:

```text
eventId
JMSMessageID
JMSRedelivered
JMSXDeliveryCount (if present)
eventType / schemaVersion
firstFailureAt / lastFailureAt
failureCategory / failureCode
source queue, quarantine queue, DLQ
DB/business state before and after
```

**Draw conclusions from the business ID**, not merely log counts: the same `eventId` may appear under multiple `JMSMessageID`s after producer retries, and one `JMSMessageID` may be redelivered multiple times.

### 13.2. Testing Broker Failure Timing

In a dedicated lab, inject faults right at these windows:

1. After broker delivery but **before DB commit**.
2. After DB commit but **before JMS commit**.
3. After sending to quarantine inside the transaction but **before JMS commit**.
4. Between the client sending commit and receiving the commit response.

In case 4, the commit result is **unknown** from the client's perspective. On recovery, check the business ID and destination/quarantine rather than assuming "commit threw an exception so it definitely did not commit."

## 14. Production Readiness Checklist

- [ ] Classification table for **transient / permanent / unknown-result / poison** based on error codes and business context, not exception class alone.
- [ ] No hot-retrying schema/JSON errors; quarantine and reason codes in place.
- [ ] Retries have bounded attempts, delay/backoff, jitter/concurrency limits, and SLA-aligned deadlines.
- [ ] Clear transaction/ack semantics; never ACK-drop messages on failure.
- [ ] Same JMS broker: quarantine send and original ACK in **one local JMS transaction** where preventing loss of failed messages is required.
- [ ] Idempotency keys for downstream side effects; reconciliation plan for uncertain timeout outcomes.
- [ ] Artemis: properly provisioned `dead-letter-address`, `max-delivery-attempts`, and DLQ destination.
- [ ] Classic: configured/tested client `RedeliveryPolicy` alongside broker `deadLetterStrategy`.
- [ ] Widespread-outage protection (circuit breaker/pause) so dependency downtime does not flood the DLQ.
- [ ] Monitoring for pending, delivering, redeliveries, message age, and DLQ/quarantine by reason.
- [ ] Access control, retention, and safe DLQ/quarantine re-drive runbook.
- [ ] Crash-window tests before/after DB/JMS commits and failover policy tests.
- [ ] Semantics verified on the **exact** Classic/Artemis client/broker version rather than copying policies between products.

## 15. Self-Check Questions

1. Should an `SQLException` always be retried? Name two SQL error classes handled differently.
2. Why is HTTP 503 usually retried with limits, whereas HTTP 400 from a malformed payload is usually quarantined?
3. Must a poison message have malformed JSON? How can a consumer bug create a poison message?
4. Why is Classic `maximumRedeliveries=4` not directly equivalent to Artemis `max-delivery-attempts=4`?
5. In a transacted JMS session, how do you move an invalid payload to a quarantine queue without losing the failed message if commit fails?
6. If the DB already recorded a payment successfully yet JMS commit fails, how do you prevent double charging?
7. Why use a circuit breaker/pause when all messages fail due to a DB outage instead of rolling back forever?
8. When the source queue drops and the DLQ rises, can you conclude the messages were processed by business logic?
9. Are `JMSXDeliveryCount` and `JMSRedelivered` sufficient to determine that a business event has never been processed?
10. Why should you not automatically re-drive the entire DLQ every minute?

**Hints:** (1) Deadlocks may be retried, data constraint violations usually should not; (2) external conditions can recover, whereas a broken payload will not fix itself; (3) no, a bug can make valid data fail repeatedly; (4) different configuration locations and counting rules; (5) send to quarantine + ACK original in the same JMS local transaction; (6) idempotency/reconciliation by event ID; (7) reduces retry storms; (8) no, they may only have been isolated; (9) no; (10) causes poison/DLQ loops and increases load.

## 16. References

- [Apache ActiveMQ Artemis — Undelivered Messages](https://artemis.apache.org/components/artemis/documentation/latest/undelivered-messages.html): redelivery delay, backoff, dead-letter address, and max delivery attempts.
- [Apache ActiveMQ Artemis — Address Model](https://artemis.apache.org/components/artemis/documentation/latest/address-model.html): address/queue/routing when configuring DLQs.
- [Apache ActiveMQ Artemis — Configuration](https://artemis.apache.org/components/artemis/documentation/latest/configuration-index.html): location of `address-settings` and broker settings.
- [Apache ActiveMQ Classic — Message Redelivery and DLQ Handling](https://activemq.apache.org/components/classic/documentation/message-redelivery-and-dlq-handling): Classic client policy, poison ACK, and DLQ.
- [Apache ActiveMQ Classic — Redelivery Policy](https://activemq.apache.org/components/classic/documentation/redelivery-policy): client redelivery options.
- [Java EE 7 JMS `Session` API](https://docs.oracle.com/javaee/7/api/javax/jms/Session.html): `commit()`, `rollback()`, `recover()`, and ACK modes.
- [Jakarta Messaging Specification](https://jakarta.ee/specifications/messaging/): standard delivery/ack/transaction contract, provider-independent.

> **Conclusion:** *Transient errors* may clear when external conditions change; *permanent errors* cannot be fixed by retrying the same message; a *poison message* is one that repeatedly fails and drains the pipeline, sometimes caused by a bug or outage rather than corrupt data. Good design requires **evidence-based classification**, **bounded retries**, **investigatable quarantine/DLQ**, and **idempotency to protect business state against redeliveries**.
