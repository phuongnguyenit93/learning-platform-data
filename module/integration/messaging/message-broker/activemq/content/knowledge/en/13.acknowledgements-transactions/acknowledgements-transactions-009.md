# Provider-Extended Acknowledgment Modes and Code Portability

> **Chapter:** Acknowledgments and Transactions  
> **Scope:** Java/JMS with Apache ActiveMQ Classic and Apache ActiveMQ Artemis; emphasizes acknowledgment modes **outside the JMS standard** and the consequences when swapping clients, brokers, or runtimes.  
> **Objective:** Know when to use `INDIVIDUAL_ACKNOWLEDGE`, understand the risks of Artemis `PRE_ACKNOWLEDGE`, distinguish ACK optimizations from ACK modes, and design applications capable of switching providers without silently altering message delivery guarantees.

## 1. Why Are Extended ACK Modes Needed?

Suppose a consumer pulls two events `M1` and `M2` from the same queue. The application validates `M2` quickly, whereas `M1` must call a slow external API. Wanting to acknowledge `M2` individually while leaving `M1` eligible for redelivery on failure, it is tempting to write:

```java
Message m1 = consumer.receive(5_000);
Message m2 = consumer.receive(5_000);

// M2 processing succeeds; M1 is still awaiting result.
m2.acknowledge();
```

**Key point:** if the session uses standard `Session.CLIENT_ACKNOWLEDGE`, calling `m2.acknowledge()` acknowledges **every message consumed by the session**, including `M1`. Calling ACK “on object M2” **does not mean ACKing only M2**.

ActiveMQ Classic and Artemis provide an extension sharing the same name, `INDIVIDUAL_ACKNOWLEDGE`, to address per-message acknowledgment. Artemis also has `PRE_ACKNOWLEDGE`: the broker acknowledges **before** delivering the message, trading ACK overhead for potential message loss if the consumer or network fails.

This is a decision about **delivery semantics**, not merely an `int` constant to pass into `createSession(...)`.

```mermaid
flowchart TD
    Q[(Queue with M1, M2)] --> C[Session receives M1 and M2]
    C --> A{Ack mode}
    A -->|CLIENT_ACKNOWLEDGE| S[ACK M2 => both consumed M1 and M2 are ACKed]
    A -->|INDIVIDUAL_ACKNOWLEDGE| I[ACK M2 => only M2 is ACKed; M1 remains unacked]
    A -->|PRE_ACKNOWLEDGE on Artemis| P[Broker ACKs before delivery; crash may lose M1/M2]
```

## 2. Boundary Between the JMS Standard and Extensions

The JMS/Jakarta Messaging standard defines basic modes for non-transacted sessions and commit behavior for transacted sessions:

| Mode / Mechanism | Standard API | When Is the Message Acknowledged? | Scope and Notes |
| --- | --- | --- | --- |
| `Session.AUTO_ACKNOWLEDGE` | Yes | After successful `receive()` or normal listener return per JMS | With business processing **after** synchronous `receive()`, ACK may happen **before** DB commit |
| `Session.CLIENT_ACKNOWLEDGE` | Yes | When `Message.acknowledge()` is called | **All messages consumed by the session**, including across multiple consumers in the same session |
| `Session.DUPS_OK_ACKNOWLEDGE` | Yes | Provider ACKs **lazily** | May see more duplicate deliveries on failure; not for logic intolerant of duplicates |
| `Session.SESSION_TRANSACTED` or `createSession(true, ...)` | Yes | `session.commit()` acknowledges receives in transaction; `rollback()` reverts | Transaction is a separate mechanism; no individual per-message ACK |
| `INDIVIDUAL_ACKNOWLEDGE` | **No** | Calling `message.acknowledge()` for **that message** | Extension of Classic and Artemis, but **constants and implementations differ** |
| `PRE_ACKNOWLEDGE` | **No** | Artemis broker ACKs **before delivery** to client | Can lose message after ACK and before handler runs; loses transaction semantics for reception |

**Distinction:** `SESSION_TRANSACTED` is a standard session mode/value, not an “extended ACK mode”. When calling `createSession(true, acknowledgeMode)`, the `acknowledgeMode` argument is ignored per the JMS contract in Java SE; the local transaction controls acknowledgment. Do not pass an extension mode into a transacted session expecting per-message ACKs.

### 2.1. What Does ACK Mean and What Does It Not Mean?

ACK is an outcome between the **consumer/client provider and the broker** confirming delivery acceptance per the active mode. An ACK **does not** prove by itself:

- That the business database has committed.
- That downstream APIs succeeded.
- That the producer cannot send duplicate copies of the same business event.
- That the consumer can never receive a message again if the broker/client fails right during acknowledgment.

For example, the consumer committed the DB, then the connection dropped before the broker recorded the ACK. The message may be redelivered; therefore, critical business flows need **idempotency keyed by business event ID** in addition to choosing an ACK mode.

### 2.2. API Portability Differs from Semantic Portability

The same `javax.jms.Session`/`jakarta.jms.Session` interface exposes a method accepting `int acknowledgeMode`, yet the standard only defines standard values. An extended value may:

1. Be accepted by provider A.
2. Be rejected by provider B with a `JMSException` or session-creation failure.
3. Share a conceptual name while having a **different numeric value** or existing only in a vendor client artifact.
4. Be unsupported in Jakarta EE managed connections/MDBs even when supported in a Java SE client.

Hence **“the code compiles because the parameter is int” does not prove portability**.

## 3. `INDIVIDUAL_ACKNOWLEDGE`: Solving Per-Message Acknowledgment

### 3.1. Classic and Artemis Expose Different Constants

| Provider/Client | Constant to Use | Meaning |
| --- | --- | --- |
| ActiveMQ **Classic** 5.x (`javax.jms`) | `org.apache.activemq.ActiveMQSession.INDIVIDUAL_ACKNOWLEDGE` | ACKs the single `Message` invoked |
| ActiveMQ **Artemis** JMS client (`javax.jms` or matching Jakarta client) | `org.apache.activemq.artemis.api.jms.ActiveMQJMSConstants.INDIVIDUAL_ACKNOWLEDGE` | ACKs the single `Message` invoked |
| Standard, provider-independent JMS | **No** `Session.INDIVIDUAL_ACKNOWLEDGE` | Use another portable design |

In their respective public APIs, Classic uses **value 4**, while Artemis uses **value 101**. Both values are **provider details**, not standard JMS codes. **Never hard-code `4` or `101` in business modules**; import the constant provided by the right client JAR.

Java SE example (Classic 5.x):

```java
import javax.jms.Connection;
import javax.jms.Session;
import org.apache.activemq.ActiveMQConnectionFactory;
import org.apache.activemq.ActiveMQSession;

ActiveMQConnectionFactory factory =
        new ActiveMQConnectionFactory("tcp://localhost:61616");

try (Connection connection = factory.createConnection()) {
    Session session = connection.createSession(
            false, ActiveMQSession.INDIVIDUAL_ACKNOWLEDGE);
    // ... create consumer, call connection.start(), receive(),
    // then acknowledge() each successfully processed message.
}
```

Java SE example (Artemis Core client via JMS):

```java
import javax.jms.Connection;
import javax.jms.Session;
import org.apache.activemq.artemis.api.jms.ActiveMQJMSConstants;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

ActiveMQConnectionFactory factory =
        new ActiveMQConnectionFactory("tcp://localhost:61616");

try (Connection connection = factory.createConnection()) {
    Session session = connection.createSession(
            false, ActiveMQJMSConstants.INDIVIDUAL_ACKNOWLEDGE);
    // ... receive messages and call message.acknowledge() individually.
}
```

Note that the class name `ActiveMQConnectionFactory` appears in both products, but their **full package names differ**. Classic client speaks **OpenWire**; Artemis JMS client speaks **Artemis Core**. Connecting with the Classic client to Artemis over OpenWire does not make it the Artemis JMS provider, and extension behavior must be tested in the actual combination.

### 3.2. How It Differs from `CLIENT_ACKNOWLEDGE`

Suppose a session receives in sequence:

```text
t0: receive() -> M1 (not finished processing yet)
t1: receive() -> M2 (finished processing)
t2: M2.acknowledge()
t3: session.recover() or consumer loses connection
```

| Mode | After `M2.acknowledge()` | Messages Eligible for Redelivery at `t3` |
| --- | --- | --- |
| `CLIENT_ACKNOWLEDGE` | Both `M1` and `M2` are ACKed per session | Neither M1 nor M2 due to this ACK, assuming ACK reached broker |
| `INDIVIDUAL_ACKNOWLEDGE` | Only `M2` is ACKed | `M1` may redeliver |
| `AUTO_ACKNOWLEDGE` | Both successful `receive()` calls are normally already ACKed | Cannot use `M2.acknowledge()` to defer ACK as above |
| Transacted session | `acknowledge()` is not used instead of commit | `rollback` may redeliver messages received in transaction |

**Do not mistakenly believe** that with only one consumer in `CLIENT_ACKNOWLEDGE`, ACKs become per-message: scope is still **the whole session**. When a session has multiple consumers, ACKing a message from consumer B can also ACK messages consumed by consumer A in that session.

### 3.3. Limitations Under Asynchronous Processing

INDIVIDUAL ACK helps when processing finishes out of receive order, yet JMS threading rules still apply:

- `Session`/`JMSContext` is not a state context to be used concurrently by arbitrary worker threads.
- Do not fan out `Message` instances and let multiple workers call `message.acknowledge()` on the same session without checking the provider's threading contract; recovery becomes hard to reason about when workers run at skewed speeds.
- Prefer **one session/consumer per worker**, processing and ACKing on the same thread. Only consider the extension when multiple in-flight messages with independent ACKs are genuinely needed and that model has been tested.
- Many unacked messages tie up resources and broker delivery state; bound in-flight counts, set timeouts, and monitor redelivery and backpressure.

Both Classic and Artemis permit individual ACK in Java SE, yet neither turns `Message.acknowledge()` into a DB transaction. Failure after DB commit and before ACK can still trigger redelivery.

## 4. Verification Lab: ACK the Second Message, Recover the First

The lab below uses **one temporary queue, one connection, one session, and one thread**. The message set is `M1` and `M2`. After ACKing `M2`, we call `session.recover()` and compare outcomes between the standard mode and the extension.

### 4.1. Maven Dependencies

Choose **one** client matching the broker under test. Example Classic 5.18.x:

```xml
<dependency>
    <groupId>org.apache.activemq</groupId>
    <artifactId>activemq-client</artifactId>
    <version>5.18.3</version>
</dependency>
```

Or example Artemis 2.50.0, `javax.jms` namespace:

```xml
<dependency>
    <groupId>org.apache.artemis</groupId>
    <artifactId>artemis-jms-client</artifactId>
    <version>2.50.0</version>
</dependency>
```

Starting with Artemis 2.50.0, the official Maven `groupId` for Artemis artifacts is `org.apache.artemis`; earlier versions require checking the release's groupId. The two dependency groups above are for **two separate build setups**; avoid mixing factory classes/namespaces. For Classic 6.x or the Artemis Jakarta client, use the corresponding `jakarta.jms` set and never mix `javax` with `jakarta`.

### 4.2. Verification Core Using Only `javax.jms` Interfaces

Create class `AckScopeProbe`:

```java
import javax.jms.Connection;
import javax.jms.ConnectionFactory;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.MessageProducer;
import javax.jms.Session;
import javax.jms.TemporaryQueue;
import javax.jms.TextMessage;

public final class AckScopeProbe {
    private static void require(boolean ok, String reason) {
        if (!ok) throw new IllegalStateException(reason);
    }

    private static String body(Message m) throws Exception {
        require(m instanceof TextMessage,
                "Expected TextMessage; got " + m);
        return ((TextMessage) m).getText();
    }

    public static void verify(ConnectionFactory factory,
                              int ackMode,
                              boolean expectIndividual) throws Exception {

        try (Connection connection = factory.createConnection()) {
            Session session = connection.createSession(false, ackMode);
            require(session.getAcknowledgeMode() == ackMode,
                    "Provider did not retain requested mode");

            TemporaryQueue queue = session.createTemporaryQueue();
            MessageProducer producer = session.createProducer(queue);
            MessageConsumer consumer = session.createConsumer(queue);

            producer.send(session.createTextMessage("M1"));
            producer.send(session.createTextMessage("M2"));
            connection.start();

            Message m1 = consumer.receive(5_000);
            Message m2 = consumer.receive(5_000);
            require(m1 != null && "M1".equals(body(m1)), "Missing M1");
            require(m2 != null && "M2".equals(body(m2)), "Missing M2");

            // Same call, but ACK scope depends on session mode.
            m2.acknowledge();

            // recover() only applies to NON-transacted sessions.
            // Unacked deliveries can be redelivered.
            session.recover();
            Message redelivered = consumer.receive(5_000);

            if (expectIndividual) {
                require(redelivered != null
                        && "M1".equals(body(redelivered)),
                        "Individual ACK must leave M1 unacknowledged");
                redelivered.acknowledge(); // Clean up M1 after verifying.
                require(consumer.receive(500) == null,
                        "Unexpected message after acknowledging M1");
                System.out.println("PASS: INDIVIDUAL_ACKNOWLEDGE");
            } else {
                require(redelivered == null,
                        "CLIENT_ACKNOWLEDGE should ack M1 and M2");
                System.out.println("PASS: CLIENT_ACKNOWLEDGE");
            }
        }
    }
}
```

**Run with ActiveMQ Classic** (separate main class, Classic client dependency):

```java
import javax.jms.Session;
import org.apache.activemq.ActiveMQConnectionFactory;
import org.apache.activemq.ActiveMQSession;

public final class ClassicAckDemo {
    public static void main(String[] args) throws Exception {
        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory("tcp://localhost:61616");

        AckScopeProbe.verify(
                factory, Session.CLIENT_ACKNOWLEDGE, false);
        AckScopeProbe.verify(
                factory, ActiveMQSession.INDIVIDUAL_ACKNOWLEDGE, true);
    }
}
```

**Run with ActiveMQ Artemis** (separate main class, Artemis client dependency):

```java
import javax.jms.Session;
import org.apache.activemq.artemis.api.jms.ActiveMQJMSConstants;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class ArtemisAckDemo {
    public static void main(String[] args) throws Exception {
        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory("tcp://localhost:61616");

        AckScopeProbe.verify(
                factory, Session.CLIENT_ACKNOWLEDGE, false);
        AckScopeProbe.verify(
                factory,
                ActiveMQJMSConstants.INDIVIDUAL_ACKNOWLEDGE,
                true);
    }
}
```

**Lab conditions:** run the matching broker on the example port; permit temporary queue creation, send, and consume; ensure no other consumers are on the temporary queue. `Session.recover()` restarts delivery of unacked messages; redelivered messages may carry `JMSRedelivered=true`, though redelivery ordering **is not universally guaranteed by the JMS standard**. In this lab only M1 remains unacked, so the expectation is unambiguous.

**Verification point:** with `CLIENT_ACKNOWLEDGE`, after ACKing M2 no message remains to recover; with `INDIVIDUAL_ACKNOWLEDGE`, M1 reappears. Do not use `TemporaryQueue` to test broker outages or disconnects across restarts: it is deleted when its owning connection closes.

### 4.3. Why Not Use a Transaction for This Test?

If you pass `createSession(true, Session.SESSION_TRANSACTED)`, `Message.acknowledge()` does not govern the outcome; `commit()`/`rollback()` is the boundary. Therefore, the lab intentionally chooses **non-transacted** sessions to isolate ACK mode differences.

If the requirement is “acknowledge only after processing and sending an output JMS message in the same transaction”, the portable solution is usually a **transacted session**:

```java
Session session = connection.createSession(
        true, Session.SESSION_TRANSACTED);

try {
    Message received = consumer.receive(5_000);
    if (received != null) {
        // Process and send output message through the same session if needed.
        session.commit();
    }
} catch (Exception failure) {
    session.rollback();
    throw failure;
}
```

The `consumer` and `connection` variables in the fragment were created earlier on the same session/connection. Local JMS transactions **do not automatically include a database**. For business side effects outside JMS, design idempotency/outbox/inbox or an appropriate distributed transaction mechanism.

## 5. Artemis `PRE_ACKNOWLEDGE`: When Acknowledging Can Lose Messages

Artemis supports a proprietary mode named `PRE_ACKNOWLEDGE`. **The broker acknowledges the message before delivering it to the consumer**. In exchange:

- Reduces reverse ACK traffic from the consumer and related overhead.
- If the node, network, or consumer fails after the broker ACKs but **before the application finishes processing**, the message can be **permanently lost from that queue**.
- Transaction guarantees for consumed messages are lost: **rollback cannot undo an ACK that already happened on the broker**.

Timeline:

```text
                 PRE_ACKNOWLEDGE
Broker:  picks M --> ACKs M immediately --> sends M -------> Consumer
                        |
                        +--- M is no longer pending backlog

Failure:     ACK M done --X network/consumer crash
Consequence: consumer did not process M, yet broker will not automatically redeliver M
```

### 5.1. API Declaration Example

With the Artemis JMS client:

```java
import javax.jms.Connection;
import javax.jms.Session;
import org.apache.activemq.artemis.api.jms.ActiveMQJMSConstants;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

ActiveMQConnectionFactory factory =
        new ActiveMQConnectionFactory("tcp://localhost:61616");

try (Connection connection = factory.createConnection()) {
    Session session = connection.createSession(
            false, ActiveMQJMSConstants.PRE_ACKNOWLEDGE);
    // ... create consumer and call connection.start().
    // Broker acknowledges before delivery to consumer.
}
```

Artemis also allows configuring it on the client URL:

```text
tcp://localhost:61616?preAcknowledge=true
```

**Never enable `preAcknowledge=true` globally on a factory serving business flows that require transactions or at-least-once delivery.** A transport/provider setting can affect many sessions sharing that factory, silently stripping expected guarantees.

### 5.2. Lab Scenario to Demonstrate Message Loss Risk

Create a **durable, permanent queue** solely for the lab, such as `lab.preack.loss`. Do not use a temporary queue because it vanishes when the connection closes.

1. Producer sends persistent `M1` to the queue; verify the broker stored the message.
2. Artemis consumer using `PRE_ACKNOWLEDGE` receives `M1`.
3. Simulate handler failure **after receive but before DB write** (never on a production queue).
4. Close the consumer and open a new standard consumer to inspect backlog.
5. Message `M1` **is not automatically redelivered by the broker just because the handler failed**, because it was ACKed prior to delivery.

You do not need to kill the broker to prove the logic: handler failure after receive suffices to show **there is no normal rollback/ACK-based retry**.

**When to consider:** continuous price feeds where only the latest price matters and an upstream refresh exists; telemetry streams where dropping occasional samples is acceptable. **When unsuitable:** payments, invoices, orders, inventory fulfillment, or non-reconstructible tasks. Even JMS `PERSISTENT` cannot save a message the broker already ACKed/removed from pending delivery.

### 5.3. Do Not Assume `PRE_ACKNOWLEDGE` Is a Common Classic Feature

Classic has acknowledgment/dispatch optimizations, but **that does not mean the Classic JMS client offers Artemis's exact `PRE_ACKNOWLEDGE` mode**. Never swap constant names or tweak numeric values just to make code compile. If a project genuinely accepts loss for lower latency, document it as a business policy and evaluate solutions supported by **the actual provider in use**.

## 6. ACK Optimizations and Batching Differ from New ACK Modes

Many options contain the word “acknowledge” without providing the same semantic guarantees as `INDIVIDUAL_ACKNOWLEDGE` or `PRE_ACKNOWLEDGE`.

### 6.1. Classic `optimizeAcknowledge`

ActiveMQ Classic offers an ACK optimization that **batches multiple acknowledgments** to cut traffic/overhead. Example per Classic docs:

```java
import org.apache.activemq.ActiveMQConnectionFactory;

ActiveMQConnectionFactory factory =
        new ActiveMQConnectionFactory(
                "tcp://localhost:61616?jms.optimizeAcknowledge=true");
```

Or:

```java
factory.setOptimizeAcknowledge(true);
```

Related Classic parameters include `optimizeAcknowledgeTimeOut` and `optimizedAckScheduledAckInterval`, depending on version. They tune when ACKs flush, **without suddenly making `CLIENT_ACKNOWLEDGE` ACK individual messages**.

Classic warns that ACK optimization can cause issues with automatic ACKs during reconnects. Therefore:

- Enable only after appropriate benchmarking and chaos testing.
- Measure duplicates/redeliveries, unacked/in-flight counts, latency, throughput, and reconnects.
- Do not view this option as increasing safety; it is typically a **trade-off between throughput/latency and pending ACK state**.

### 6.2. `DUPS_OK_ACKNOWLEDGE` Is a Standard Mode, Not an Extension

`DUPS_OK_ACKNOWLEDGE` permits the provider to ACK lazily to reduce overhead. It is part of the **JMS standard**, making it more portable than a Classic-specific setting.

However, “DUPS_OK” means the application **accepts potential duplicate redeliveries**; it does not mean “skip ACK before delivery” like PRE_ACK, nor does it let developers selectively ACK M1/M2 at will. Do not rely on `DUPS_OK_ACKNOWLEDGE` to handle out-of-order completion.

### 6.3. Prefetch, Consumer Window, and ACK Batching

| Concept | Direct Effect | Changes `Message.acknowledge()` Scope? |
| --- | --- | --- |
| Classic `consumer.prefetchSize` | Number of messages pre-dispatched to consumer | **No** |
| Artemis `consumerWindowSize` | Flow control/credits for messages sent to client | **No** |
| Classic `optimizeAcknowledge` | Batching/timing of provider ACK sending | **No** |
| JMS `DUPS_OK_ACKNOWLEDGE` | Standard lazy acknowledgment | Does not allow individual message ACK |
| Provider `INDIVIDUAL_ACKNOWLEDGE` | **Single-message ACK scope** | **Yes** |
| Artemis `PRE_ACKNOWLEDGE` | **Broker confirms before delivery** | Alters the delivery guarantee model |

When seeking higher throughput, measure each factor in isolation. Reducing prefetch can help when workers are slow or in-flight limits matter, without creating exactly-once by itself. Enabling batching does not replace business-level duplicate handling.

## 7. Designing Code That Can Migrate Between Classic <-> Artemis or Other Providers

### 7.1. Put Portability in the Architecture, Not in a Constant

Keep vendor constants inside a controlled infrastructure layer and have business modules depend only on **standard JMS interfaces**, with explicit business choices:

```text
BusinessHandler
    |
    v
MessageConsumptionService
    |
    +-- PortableJmsAdapter
    |      Session.CLIENT_ACKNOWLEDGE
    |      Session.SESSION_TRANSACTED
    |
    +-- ClassicJmsAdapter
    |      ActiveMQSession.INDIVIDUAL_ACKNOWLEDGE
    |
    +-- ArtemisJmsAdapter
           ActiveMQJMSConstants.INDIVIDUAL_ACKNOWLEDGE
           ActiveMQJMSConstants.PRE_ACKNOWLEDGE (only when loss is allowed)
```

Never silently fall back from `INDIVIDUAL_ACKNOWLEDGE` to `CLIENT_ACKNOWLEDGE` if business logic relies on per-message ACK: a silent fallback would ACK unprocessed messages.

Application config should express **semantic requirements**, for example:

```yaml
consumer:
  acknowledgment:
    behavior: INDIVIDUAL_AFTER_SUCCESS
  requireProviderSupport: true
```

This is an **illustrative application config design**, not a built-in ActiveMQ configuration key. At startup, the adapter verifies provider support. If unsupported, **fail fast** with a clear message or switch to a team-approved portable model.

### 7.2. Adapter Keeps Constants Confined to the Provider Layer

Example interface shared by both implementations:

```java
import javax.jms.Connection;
import javax.jms.Session;

public interface SessionModeStrategy {
    Session createConsumerSession(Connection connection) throws Exception;
}
```

Classic provider:

```java
import javax.jms.Connection;
import javax.jms.Session;
import org.apache.activemq.ActiveMQSession;

public final class ClassicIndividualMode
        implements SessionModeStrategy {
    @Override
    public Session createConsumerSession(Connection connection)
            throws Exception {
        return connection.createSession(
                false, ActiveMQSession.INDIVIDUAL_ACKNOWLEDGE);
    }
}
```

Artemis provider:

```java
import javax.jms.Connection;
import javax.jms.Session;
import org.apache.activemq.artemis.api.jms.ActiveMQJMSConstants;

public final class ArtemisIndividualMode
        implements SessionModeStrategy {
    @Override
    public Session createConsumerSession(Connection connection)
            throws Exception {
        return connection.createSession(
                false, ActiveMQJMSConstants.INDIVIDUAL_ACKNOWLEDGE);
    }
}
```

For different provider environments, build/deploy only the compatible provider module. Do **not** force compiling both adapters together if the product only ships one client; package them as separate Maven/Gradle modules per provider.

Precondition for the adapter to remain valid: `Connection` must be created by **the matching provider**. Do not use Artemis extension modes on a Classic connection factory or vice versa.

### 7.3. Portable Approach Is Usually Better When Extensions Aren't Necessary

Rather than one session holding M1 and M2 in-flight and ACKing out of order, split into **one session/consumer per worker**:

```mermaid
flowchart TB
    Q[(Shared queue)] --> C1[Worker 1 - Session 1]
    Q --> C2[Worker 2 - Session 2]
    C1 --> A1[Run M1 business logic]
    C2 --> A2[Run M2 business logic]
    A1 -->|Success| ACK1[Session 1 ACK/commit]
    A2 -->|Success| ACK2[Session 2 ACK/commit]
```

Each worker uses standard `Session.CLIENT_ACKNOWLEDGE` or `SESSION_TRANSACTED`, never letting one session hold messages handled by multiple independent workers. The same standard mechanism handles “M2 finishes before M1” because they live in **two different sessions**.

The trade-off is more sessions/consumers/connections; cap concurrency and tune prefetch/consumer window and DB pools. This structure usually offers clearer ownership and shutdown semantics, fitting Spring JMS listener containers or managed runtimes well.

### 7.4. Migrating `javax.jms` to `jakarta.jms` Is a Separate Migration

Classic 5.18.x typically uses `javax.jms`; Classic 6.x uses `jakarta.jms`. Artemis provides separate artifacts for JMS and Jakarta clients. Even with the same broker, `javax.jms.Session` and `jakarta.jms.Session` are **two distinct Java types**.

Therefore verify simultaneously:

1. Java namespace/API version.
2. Client artifact and `ConnectionFactory` implementation.
3. Broker protocol (Classic OpenWire vs. Artemis Core/AMQP).
4. Vendor ACK constants and runtime support.
5. Transaction/managed container model.

Do not assume from “compiled cleanly with Jakarta” that all acknowledgment extensions continue behaving identically.

## 8. Environments Where Extensions May Be Unavailable

### 8.1. Jakarta EE MDB / Resource Adapter

Official Artemis documentation notes that `INDIVIDUAL_ACKNOWLEDGE` **is not supported via MDBs/inbound resource adapters**. MDBs are governed by container transaction/lifecycle rules, so you cannot swap in a Java SE constant and expect an MDB callback to ACK individual messages.

In a Jakarta EE container, `createSession(boolean, int)` arguments may also be overridden by the container/JTA; the proper standard approach is container-managed transactions, not using an extended ACK mode to bypass the contract.

### 8.2. Spring Listener Containers

In Spring JMS, acknowledgment and transaction behavior also depend on the container factory, connection/session caching, listener concurrency, and transaction manager. Some Spring APIs take `sessionAcknowledgeMode` as an integer; passing a vendor constant alone does not prove:

- That the container accepts that mode.
- Whether each listener gets its own session or shares one.
- That exceptions in the listener trigger ACK/rollback/redelivery as expected.
- Whether Spring-managed transactions override the custom ACK mode.

Test with **your exact Spring version and provider**, using integration tests with real failures. For reliable processing, prefer session transaction/ack semantics explicitly supported by the framework.

### 8.3. Switching Protocols Does Not Preserve Semantics Automatically

The Artemis broker can accept both OpenWire and Artemis Core clients, yet client-side ACK semantics remain tied to the client provider/protocol implementation. The Classic client's `INDIVIDUAL_ACKNOWLEDGE` **does not** become `ActiveMQJMSConstants.INDIVIDUAL_ACKNOWLEDGE` merely because the server is Artemis.

When bridging JMS to AMQP 1.0, STOMP, or MQTT, those protocols' settlement/QoS/ack mechanisms **do not map one-to-one** onto extended JMS ACK modes. Never design cross-language contracts around a JMS client's numeric constant.

## 9. Decision Table by Business Need

| Requirement | Option to Consider | Rationale |
| --- | --- | --- |
| Each worker processes sequentially; ACK only after success | `CLIENT_ACKNOWLEDGE` with one worker/session, or local transaction | Standard JMS, easy to port |
| Receive multiple messages in **one session** and ACK each out of order | `INDIVIDUAL_ACKNOWLEDGE` if provider-supported and tested | Preserves other unacked messages in the same session |
| Must atomically commit JMS receive and send on the same session | `SESSION_TRANSACTED` | ACK is governed by commit/rollback |
| Optimize throughput, tolerate duplicates | `DUPS_OK_ACKNOWLEDGE` or provider batching benchmark | Explicit duplicate trade-off |
| Continuous updates where **sample loss is allowed** and ACK overhead must drop | Artemis `PRE_ACKNOWLEDGE`, with risk sign-off | Broker ACKs before delivery; unfit for critical transactions |
| Payments/orders/inventory that must not lose work | Transactions + idempotency + retry/DLQ; never PRE_ACK | Protects processing prior to ACK |
| Multi-vendor integration or planned broker migration | Standard modes only in business layer, adapters for extensions | Reduces coupling to vendor-specific behavior |

**Ask before enabling an extension:** “If business processing finishes but the ACK never reaches the broker, what happens?” and “If the broker ACKs before business processing finishes, what happens?”. Those two failure windows define message loss and duplication risk.

## 10. Portability Tests Must Verify Behavior, Not Just Compilation

A useful suite runs **the same scenarios** on Classic client/Classic broker, Artemis client/Artemis broker, and supported cross-product combinations:

| Test | Setup | Expected Result |
| --- | --- | --- |
| A1 | `CLIENT_ACKNOWLEDGE`, receive M1/M2, ACK M2, recover | Neither M1 nor M2 redelivered due to this ACK |
| A2 | `INDIVIDUAL_ACKNOWLEDGE`, receive M1/M2, ACK M2, recover | M1 redelivers; M2 does not |
| A3 | `SESSION_TRANSACTED`, receive M1/M2, rollback | Both messages eligible for redelivery, no per-message ACK |
| A4 | Another provider receives extension value | Initialization fails clearly if unsupported; **no silent fallback** |
| A5 | Artemis `PRE_ACKNOWLEDGE`, handler fails after receive | No normal ACK/rollback-based retry |
| A6 | Classic optimized ACK enabled, simulate reconnect | Measure duplicates/in-flight/timeouts; do not assume identical to disabled |
| A7 | Consumer crashes after DB commit, before ACK | Business ID prevents duplicate side effects on redelivery |
| A8 | 2 workers, 2 sessions, standard `CLIENT_ACKNOWLEDGE` | Worker 2's ACK does not ACK session 1's messages |
| A9 | MDB/container with extension | Verify provider/container rejects/unsupports, use standard approach |
| A10 | Failover connection, persistent queue | Check message loss/duplication per chosen mechanism and actual broker state |

### 10.1. Evidence to Collect

- Stable `eventId`/business ID on each message.
- `JMSMessageID` and `JMSRedelivered`; `JMSXDeliveryCount` when provided, though never used alone to identify a business event.
- Timestamps: `receive`, business processing, DB commit, `acknowledge`/`session.commit`, and disconnect.
- Queue metrics: pending, delivering/unacknowledged, redelivery, and DLQ.
- Session state: `getTransacted()` and `getAcknowledgeMode()`.
- Client JAR, broker version, protocol, and framework runtime.

Tests without competing consumers should use dedicated lab queues; if testing across broker restarts, use **durable queues + persistent messages**, not `TemporaryQueue`.

### 10.2. Common Misconceptions

**“ACKing M2 ACKs only M2.”** False in standard `CLIENT_ACKNOWLEDGE`: scope is the entire session.

**“Both providers name it INDIVIDUAL_ACKNOWLEDGE, so they share the same numeric value.”** False: Classic and Artemis use distinct constants; import from the matching implementation.

**“PRE_ACKNOWLEDGE guarantees faster yet safe delivery because messages are sent PERSISTENT.”** False: pre-delivery ACK allows messages to disappear before the handler finishes.

**“Increasing prefetch means batch ACKing.”** False: prefetch/consumer window governs dispatch and flow control, not ACK scope contracts.

**“With JMSContext, calling `acknowledge()` ACKs only the most recent message.”** False: `JMSContext.acknowledge()` in `CLIENT_ACKNOWLEDGE` acknowledges **per session**, matching `Message.acknowledge()`'s standard mechanism.

**“Local JMS transaction commit also commits the DB.”** False without a shared transaction mechanism; idempotency or proper transaction coordination is still required.

## 11. Checklist When Reviewing a PR Changing ACK Mode

- [ ] Code explicitly documents **intended semantics**: per-message ACK, session-wide, transacted, or pre-delivery.
- [ ] Extension values reference **provider constants**, never hard-coded `4`/`100`/`101`.
- [ ] Does not silently downgrade an extension to `CLIENT_ACKNOWLEDGE` if business logic requires per-message ACK.
- [ ] Each session follows JMS thread-safety rules; multiple workers do not arbitrarily call ACK on one session.
- [ ] In-flight limits and timeouts exist for messages awaiting ACK.
- [ ] If using `PRE_ACKNOWLEDGE`, the business flow **accepts message loss** and this is explicitly documented in the contract.
- [ ] If transactions are used, verify `createSession(true, ...)` and `commit()/rollback()`; do not ambiguously mix ACK extensions with transactions.
- [ ] If using Spring/Jakarta EE containers, verify container support for the mode and actual lifecycle/transaction behavior.
- [ ] Integration tests run against the exact provider client/broker/version, covering `recover`, crashes, reconnects, and redeliveries.
- [ ] Duplicate/side-effect tracking uses `eventId` and idempotency mechanisms.
- [ ] `optimizeAcknowledge`, prefetch, and batching optimizations have dedicated benchmarks and do not silently alter ACK semantics.
- [ ] Any switch in provider or `javax.jms`/`jakarta.jms` namespace reruns all ACK tests.

## 12. Self-Test Questions

1. In `CLIENT_ACKNOWLEDGE`, a session received M1 then M2. Does calling `M2.acknowledge()` acknowledge M1?
2. Why is `INDIVIDUAL_ACKNOWLEDGE` a **provider extension** even though `Message.acknowledge()` is a standard JMS method?
3. If `INDIVIDUAL_ACKNOWLEDGE` in Classic equals 4, should you pass 4 to an Artemis JMS session?
4. Why can `PRE_ACKNOWLEDGE` lose messages even when the producer sends `PERSISTENT` messages?
5. Does `DUPS_OK_ACKNOWLEDGE` allow ACKing M2 individually without ACKing M1 in the same session?
6. When a session is transacted, when are received messages acknowledged to the broker?
7. Why don't `optimizeAcknowledge` or higher prefetch replace individual ACK?
8. How can you design M2 to finish before M1 while using only standard JMS modes?
9. Why is passing on a Java SE client insufficient to prove `INDIVIDUAL_ACKNOWLEDGE` works in an MDB?
10. If a DB commit succeeds but the ACK fails, what business safeguard remains mandatory?

**Answer guide:** (1) yes, ACKs all consumed messages in the session; (2) the ACK scope contract is extended by the provider; (3) no, Artemis has its own constant; (4) the broker already ACKed before delivery and a crash happened afterward; (5) no; (6) `commit`; (7) optimizes timing/dispatch without changing scope; (8) dedicated worker/session per task with `CLIENT_ACKNOWLEDGE` or transactions; (9) MDB/containers follow different rules and Artemis does not support this extension via inbound adapters; (10) idempotency/outbox/inbox or appropriate transaction coordination.

## 13. Version-Specific Reference Documentation

1. [JMS `Session` API (Java EE 7)](https://docs.oracle.com/javaee/7/api/javax/jms/Session.html) — session-scoped `CLIENT_ACKNOWLEDGE`, `DUPS_OK_ACKNOWLEDGE`, and local transactions.
2. [JMS `Connection.createSession` API](https://docs.oracle.com/javaee/7/api/javax/jms/Connection.html) — valid JMS values and Java SE vs. Jakarta EE container differences.
3. [JMS `JMSContext` API](https://docs.oracle.com/javaee/7/api/javax/jms/JMSContext.html) — `JMSContext.acknowledge()` and Simplified API ACK scope.
4. [ActiveMQ Classic `ActiveMQSession` Javadoc](https://activemq.apache.org/components/classic/documentation/maven/apidocs/org/apache/activemq/ActiveMQSession.html) — `INDIVIDUAL_ACKNOWLEDGE` constant.
5. [ActiveMQ Classic — Optimized Acknowledgement](https://activemq.apache.org/components/classic/documentation/optimized-acknowledgement) — `optimizeAcknowledge` and performance caveats.
6. [ActiveMQ Classic — Connection Configuration URI](https://activemq.apache.org/components/classic/documentation/connection-configuration-uri) — `optimizeAcknowledge`/timeout options.
7. [ActiveMQ Artemis — Extra Acknowledge Modes](https://artemis.apache.org/components/artemis/documentation/latest/pre-acknowledge.html) — `PRE_ACKNOWLEDGE`, `INDIVIDUAL_ACKNOWLEDGE`, and MDB limitations.
8. [Artemis API — Constant Field Values](https://artemis.apache.org/components/artemis/documentation/javadocs/javadoc-latest/constant-values.html) — confirms extension values `PRE_ACKNOWLEDGE=100` and `INDIVIDUAL_ACKNOWLEDGE=101`.

> **Remember:** Standard JMS only defines session-scoped/transaction-scoped ACK, whereas `INDIVIDUAL_ACKNOWLEDGE` and `PRE_ACKNOWLEDGE` are provider-specific choices. When portability matters, design one session per processing unit or use standard transactions; when forced to use an extension, isolate constants in an adapter, test failure windows, and document the **message loss** or **duplicate delivery** consequences.
