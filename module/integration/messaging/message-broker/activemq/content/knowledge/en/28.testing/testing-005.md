# Testing Commit, Rollback, Recover, and Acknowledgment Scope

> **Chapter:** Testing  
> **Scope:** Verifying JMS transaction and acknowledgment boundaries on ActiveMQ Classic/Artemis: which messages get committed, which get rolled back, what `Session.recover()` redelivers, and what scope a single `acknowledge()` call confirms. Java examples use **Jakarta Messaging** with the Artemis client; the same JMS behaviors apply to Classic when choosing the client namespace/API matching the running version.

## 1. What Must Be Proved in a Transaction Test

A test showing "the producer sent a message" does not prove the message was committed. A test showing "the consumer received a message" also does not prove ACK happened at the right time. When testing transactions, explicitly identify:

- **Transaction owner:** which `Session` holds the transaction?
- **Operations in scope:** which send/receive calls belong to that transaction?
- **Commit point:** when does the broker confirm the outcome?
- **Rollback effect:** are received messages redelivered? Are sent messages excluded from the transaction?
- **Acknowledgment scope:** one message, all received messages in the session, or all operations in the transaction?
- **Failure window:** did the error occur before commit, during commit, or after the broker committed while the client missed the response?

In a JMS local transaction, the scope is **a single Session**. A connection can have multiple sessions, but session A's transaction does not automatically encompass session B's operations.

```mermaid
sequenceDiagram
    participant App as Application
    participant S as JMS Session (transacted)
    participant B as Broker
    App->>S: receive request R
    S->>B: delivery R (uncommitted)
    App->>S: send reply P
    S->>B: stage P (uncommitted)
    alt commit
        App->>S: commit()
        S->>B: commit consumed R + produced P
        B-->>App: commit success
    else rollback
        App->>S: rollback()
        S->>B: discard P + release R for redelivery
    end
```

**Two core assertions:**

1. If `commit()` returns successfully, sends/receives belonging to the session's transaction have been committed per provider semantics.
2. If `rollback()` succeeds, messages received in the transaction are unacknowledged and eligible for redelivery; messages sent in the rolled-back transaction do not become committed messages on the broker.

These are guarantees at the **JMS resource boundary**. They do not automatically roll back databases, HTTP calls, file writes, or external side effects.

## 2. Acknowledgment Modes and Confirmation Scope

JMS defines these common acknowledgment modes:

| Mode | Confirmation timing / scope | What to test |
|---|---|---|
| `AUTO_ACKNOWLEDGE` | With synchronous receive, the message is ACKed when receive returns the message; with a listener, ACK happens after the callback finishes normally | Callers cannot treat receiving the object as a transaction covering a business DB |
| `CLIENT_ACKNOWLEDGE` | Calling `Message.acknowledge()` ACKs **all messages already received by that session**, not only the message object invoked | ACKing the second message also confirms the first message |
| `DUPS_OK_ACKNOWLEDGE` | Provider is allowed lazy acknowledgment; application must tolerate duplicate delivery | Do not use when exact per-message confirmation is required |
| `SESSION_TRANSACTED` | Not a standard ack mode; session commit/rollback confirms or undoes all JMS operations in the transaction | Test both send and receive on the same session |

### 2.1. AUTO_ACKNOWLEDGE

With `MessageConsumer.receive()`, when the method returns a message, synchronous auto-ack confirms the message under JMS rules. Therefore, the following code has a failure window:

```java
Message message = consumer.receive(2_000L);
if (message != null) {
    database.updateOrder(parse(message)); // May throw an exception.
}
```

If the DB fails after receive has completed, the application **must not assume** the broker will redeliver the message. To tie ACK to processing outcome, use a transacted session or a listener container with matching transaction settings.

With `MessageListener`, returning normally from the callback is the boundary for auto-ack. If the callback throws an exception, retry/redelivery behavior depends on the provider and configuration; test directly against your deployed broker/version.

### 2.2. CLIENT_ACKNOWLEDGE Is Cumulative per Session

A common mistake is assuming `message.acknowledge()` confirms only that single message:

```java
Message first = consumer.receive(1_000L);
Message second = consumer.receive(1_000L);

// Called on second, yet confirms all messages received
// in the same session since the last acknowledge.
second.acknowledge();
```

After that call, both `first` and `second` are within the ACKed scope. If you want per-message ACK, standard JMS `CLIENT_ACKNOWLEDGE` does not provide that semantic; design transactions/batches accordingly or use provider-specific extensions when vendor coupling is acceptable.

### 2.3. SESSION_TRANSACTED Does Not Use Manual Acknowledge

```java
Session session = connection.createSession(
        true, Session.SESSION_TRANSACTED);

// send/receive belong to this session's transaction.
producer.send(message);
Message received = consumer.receive(1_000L);

session.commit();   // Commit session operations.
```

When `transacted=true`, the acknowledgment mode parameter is not used as an independent ACK mode. Do not call `message.acknowledge()` in place of `commit()`. `commit()` and `rollback()` are valid only on transacted sessions; `recover()` is not how you roll back a transaction.

## 3. Distinguishing commit(), rollback(), and recover()

Three APIs with similar names have distinct meanings:

| API | Used on session | Effect |
|---|---|---|
| `Session.commit()` | Transacted session | Commits all sent messages and acknowledges all received messages in the current transaction |
| `Session.rollback()` | Transacted session | Rolls back sends/receives in the transaction; consumed messages become eligible for redelivery |
| `Session.recover()` | Non-transacted session | Stops delivery and restarts from the first unacknowledged message; unacked messages are redelivered |
| `XAResource.recover()` | XA resource, coordinated by transaction manager | Lists in-doubt XIDs for the transaction manager to recover |

### 3.1. Rollback in a Transacted Session

- Messages **sent** but uncommitted are not treated as committed messages.
- Messages **received** while the transaction is uncommitted remain unacknowledged; rollback makes them eligible for redelivery.
- If the same session both receives a request and sends a response, rollback can undo both JMS sides within the same local transaction.
- Operations on another session, even on the same connection, do not automatically roll back with it.

### 3.2. Recover in a Non-Transacted Session

`Session.recover()` does not undo producer sends and is not a broker restart. It instructs the provider to redeliver messages that were delivered but not yet acknowledged in that session.

- Used in non-transacted sessions, typically with `CLIENT_ACKNOWLEDGE`.
- Previously ACKed messages are not redelivered by a later recover call.
- Do not call `recover()` on a transacted session; use `rollback()`.
- Recover cannot "take back" a message that was already auto-acked or client-acked successfully.

### 3.3. Broker Recovery and XA Recovery Are Different Matters

The word "recover" has at least three contexts:

1. **JMS session recover:** requests redelivery of unacknowledged messages in a non-transacted session.
2. **Broker restart recovery:** the broker recovers its journal/persistent state and transaction records after process/storage restart.
3. **XA transaction recovery:** the transaction manager queries XA resources for prepared-but-unfinished XIDs and decides commit/rollback from its transaction log.

A test calling `session.recover()` does not prove broker restart recovery. Likewise, a successful broker restart does not prove XA in-doubt transactions finish properly.

## 4. Setting Up an Artemis Jakarta JMS Test Environment

The code examples below use Java 17+, Jakarta Messaging, and the Artemis Jakarta client. Test queues must be pre-provisioned, or the lab broker must have appropriate auto-create enabled. Never run tests against business queues that have other consumers.

Maven dependencies:

```xml
<dependency>
    <groupId>org.apache.artemis</groupId>
    <artifactId>artemis-jakarta-client</artifactId>
    <version>2.57.0</version>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <scope>test</scope>
</dependency>
```

Test configuration reads URL/credentials from environment variables:

```text
ARTEMIS_URL=tcp://127.0.0.1:61616
ARTEMIS_USER=test-user
ARTEMIS_PASSWORD=<secret-from-test-environment>
```

Factory helper example:

```java
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

final class TestConnections {
    private TestConnections() {}

    static ActiveMQConnectionFactory createFactory() {
        String url = required("ARTEMIS_URL");
        return new ActiveMQConnectionFactory(url);
    }

    static String user() {
        return required("ARTEMIS_USER");
    }

    static String password() {
        return required("ARTEMIS_PASSWORD");
    }

    private static String required(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing env: " + name);
        }
        return value;
    }
}
```

The Artemis Jakarta client uses the `jakarta.jms` package. ActiveMQ Classic has different client lines/major versions with different namespaces; if using Classic 5.x `javax.jms`, change imports and dependencies accordingly. **Do not mix `javax.jms` and `jakarta.jms` in the same Spring Boot 3.x code path.** The transaction-scope assertions below remain the JMS semantics to verify against the actual client/broker.

## 5. Testing Send Rollback and Redelivery on Receive Rollback

This test proves two separate directions:

- Producer sends in a transacted session and rolls back -> the message is not published as a committed send.
- Consumer receives the message and rolls back -> the message is redelivered with `JMSRedelivered=true`.

JUnit 5 example:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.UUID;

import jakarta.jms.Connection;
import jakarta.jms.Message;
import jakarta.jms.MessageConsumer;
import jakarta.jms.MessageProducer;
import jakarta.jms.Queue;
import jakarta.jms.Session;
import jakarta.jms.TextMessage;

import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;
import org.junit.jupiter.api.Test;

class JmsCommitRollbackIT {

    @Test
    void rollbackSendDiscardsAndRollbackReceiveRedelivers()
            throws Exception {
        String queueName = "lab.tx." + UUID.randomUUID();

        ActiveMQConnectionFactory factory =
                TestConnections.createFactory();

        try (Connection connection = factory.createConnection(
                TestConnections.user(), TestConnections.password())) {

            Session producerTx = connection.createSession(
                    true, Session.SESSION_TRANSACTED);
            Session consumerTx = connection.createSession(
                    true, Session.SESSION_TRANSACTED);

            try {
                Queue producerQueue = producerTx.createQueue(queueName);
                Queue consumerQueue = consumerTx.createQueue(queueName);

                try (MessageProducer producer =
                             producerTx.createProducer(producerQueue);
                     MessageConsumer consumer =
                             consumerTx.createConsumer(consumerQueue)) {

                    connection.start();

                    // 1. Send then roll back: message must not commit.
                    TextMessage discarded =
                            producerTx.createTextMessage("discard-me");
                    producer.send(discarded);
                    producerTx.rollback();

                    Message absent = consumer.receive(300L);
                    assertNull(absent,
                            "Rolled-back send must not become visible");

                    // 2. Send then commit: message becomes receivable.
                    TextMessage committed =
                            producerTx.createTextMessage("redeliver-me");
                    committed.setStringProperty("eventId", "evt-1001");
                    producer.send(committed);
                    producerTx.commit();

                    Message firstDelivery = consumer.receive(2_000L);
                    assertNotNull(firstDelivery);
                    assertEquals("evt-1001",
                            firstDelivery.getStringProperty("eventId"));
                    assertFalse(firstDelivery.getJMSRedelivered());

                    // 3. Consumer rollback: this receive is not ACKed.
                    consumerTx.rollback();

                    Message secondDelivery = consumer.receive(2_000L);
                    assertNotNull(secondDelivery);
                    assertEquals("evt-1001",
                            secondDelivery.getStringProperty("eventId"));
                    assertTrue(secondDelivery.getJMSRedelivered());

                    // Commit second receive so test leaves no inflight.
                    consumerTx.commit();
                }
            } finally {
                consumerTx.close();
                producerTx.close();
            }
        } finally {
            factory.close();
        }
    }
}
```

**Conditions for deterministic test results:**

- Unique queue name per test; queue pre-exists or auto-create is enabled.
- No second consumer reading the same queue.
- Broker uses the same protocol/client API as the test; do not change acknowledgment modes between receives.
- Use persistent/durable messages if the test needs to verify across restarts; the test above only verifies transactions within an active session.
- `receive(300)` is a wait timeout in the test, not proof that the message was permanently deleted. Test queues must be isolated so no stale messages exist.

`JMSRedelivered` is the standard flag identifying a redelivery. You can also read the `JMSXDeliveryCount` property if the provider supports it to observe delivery counts; do not use the delivery count as a business idempotency key.

## 6. Testing CLIENT_ACKNOWLEDGE Scope and recover()

The following test sends three messages, receives two messages, and calls `acknowledge()` on the second message. Assertions must prove **both of the first two messages were ACKed**. The third message is received without ACK; `recover()` is called and it is received again.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.UUID;

import jakarta.jms.Connection;
import jakarta.jms.Message;
import jakarta.jms.MessageConsumer;
import jakarta.jms.MessageProducer;
import jakarta.jms.Queue;
import jakarta.jms.Session;
import jakarta.jms.TextMessage;

import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;
import org.junit.jupiter.api.Test;

class ClientAcknowledgeRecoverIT {

    @Test
    void acknowledgeIsSessionScopedAndRecoverRedeliversUnacked()
            throws Exception {
        String queueName = "lab.ack." + UUID.randomUUID();
        ActiveMQConnectionFactory factory =
                TestConnections.createFactory();

        try (Connection connection = factory.createConnection(
                TestConnections.user(), TestConnections.password())) {

            Session producerSession = connection.createSession(
                    false, Session.AUTO_ACKNOWLEDGE);
            Session clientAckSession = connection.createSession(
                    false, Session.CLIENT_ACKNOWLEDGE);

            try {
                Queue producerQueue =
                        producerSession.createQueue(queueName);
                Queue consumerQueue =
                        clientAckSession.createQueue(queueName);

                try (MessageProducer producer =
                             producerSession.createProducer(producerQueue);
                     MessageConsumer consumer =
                             clientAckSession.createConsumer(consumerQueue)) {

                    producer.send(producerSession.createTextMessage("one"));
                    producer.send(producerSession.createTextMessage("two"));
                    producer.send(producerSession.createTextMessage("three"));

                    connection.start();

                    Message one = consumer.receive(2_000L);
                    Message two = consumer.receive(2_000L);
                    assertNotNull(one);
                    assertNotNull(two);

                    // Cumulative ACK for all messages received in the session.
                    two.acknowledge();

                    Message three = consumer.receive(2_000L);
                    assertNotNull(three);
                    assertEquals("three", ((TextMessage) three).getText());

                    // Only the unacked message (three) is redelivered.
                    clientAckSession.recover();

                    Message redelivered = consumer.receive(2_000L);
                    assertNotNull(redelivered);
                    assertEquals("three",
                            ((TextMessage) redelivered).getText());
                    assertTrue(redelivered.getJMSRedelivered());

                    redelivered.acknowledge();

                    // one and two must not reappear.
                    assertNull(consumer.receive(300L));
                }
            } finally {
                clientAckSession.close();
                producerSession.close();
            }
        } finally {
            factory.close();
        }
    }
}
```

This test distinguishes two assertions:

- `two.acknowledge()` confirms **one and two**, because both were received by `clientAckSession` since the previous ACK.
- `clientAckSession.recover()` redelivers only **three**, because that message has not yet been acknowledged.

Do not call `recover()` on `SESSION_TRANSACTED`. If a test uses `AUTO_ACKNOWLEDGE`, synchronous receives are already ACKed upon return, leaving no three unacked messages to recover.

## 7. Testing Atomicity of Receive Request + Send Reply in One Session

An important integration pattern is a worker that reads a request, sends a response, and then commits. If sending the reply fails before commit, rollback must make the request eligible for redelivery while leaving the response uncommitted.

```java
import jakarta.jms.Connection;
import jakarta.jms.Message;
import jakarta.jms.MessageConsumer;
import jakarta.jms.MessageProducer;
import jakarta.jms.Queue;
import jakarta.jms.Session;
import jakarta.jms.TextMessage;

public final class TransactionalReplyWorker {

    public static boolean processOne(Connection connection)
            throws Exception {
        Session tx = connection.createSession(
                true, Session.SESSION_TRANSACTED);

        try {
            Queue requests = tx.createQueue("lab.rpc.requests");
            Queue replies = tx.createQueue("lab.rpc.replies");

            try (MessageConsumer consumer = tx.createConsumer(requests);
                 MessageProducer producer = tx.createProducer(replies)) {

                Message incoming = consumer.receive(2_000L);
                if (incoming == null) {
                    return false;
                }

                try {
                    String correlationId =
                            incoming.getJMSCorrelationID();
                    if (correlationId == null) {
                        throw new IllegalArgumentException(
                                "Missing correlation ID");
                    }

                    TextMessage response = tx.createTextMessage("accepted");
                    response.setJMSCorrelationID(correlationId);
                    producer.send(response);

                    // Same session: ACK request + commit reply.
                    tx.commit();
                    return true;
                } catch (Exception failure) {
                    tx.rollback();
                    throw failure;
                }
            }
        } finally {
            tx.close();
        }
    }
}
```

**Guarantee boundary:** receiving the request and sending the reply are in the same JMS session transaction, so the broker can commit/roll back both JMS operations together. If the worker also updates a database over a regular JDBC connection, the database does **not** automatically participate in the JMS transaction. Atomicity between a DB and broker requires XA/JTA or an outbox/inbox design.

## 8. Spring JMS: Configuring Transacted Listeners and Testing Exceptions

In Spring, `DefaultMessageListenerContainer` can manage a transacted JMS session per listener invoker. Configuring a dedicated factory makes the intent explicit:

```java
import jakarta.jms.ConnectionFactory;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jms.config.DefaultJmsListenerContainerFactory;

@Configuration
class TransactedListenerConfig {

    @Bean
    DefaultJmsListenerContainerFactory transactedJmsFactory(
            ConnectionFactory connectionFactory) {
        DefaultJmsListenerContainerFactory factory =
                new DefaultJmsListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setSessionTransacted(true);
        factory.setConcurrency("2-6");
        return factory;
    }
}
```

Listener:

```java
import org.springframework.jms.annotation.JmsListener;
import org.springframework.stereotype.Component;

@Component
class PaymentCommandListener {

    @JmsListener(
            destination = "lab.payment.commands",
            containerFactory = "transactedJmsFactory")
    public void onCommand(String body) {
        if (body.contains("force-failure")) {
            throw new IllegalStateException("Simulated handler failure");
        }

        // When handler completes normally, listener transaction commits.
        // When exception escapes, listener container rolls back session.
        applyBusinessOperation(body);
    }

    private void applyBusinessOperation(String body) {
        // Example: validate and run business logic.
    }
}
```

**Assertions for integration tests:**

1. Send message `ok-1`; listener succeeds and message is committed/ACKed.
2. Send message `force-failure-1`; handler throws an exception, session rolls back, and message can redeliver.
3. Observe `JMSRedelivered`/delivery count, redelivery delay, and broker retry limit.
4. After the configured attempt limit, verify the message is handled per the broker's dead-letter/poison-message policy.

Throwing an exception does not automatically guarantee infinite retries or immediate DLQ routing. Redelivery counts, delays, and dead-letter addresses/queues are governed by broker/provider configuration; tests must match the active policy.

## 9. Spring JmsTransactionManager Is Not XA

If you only need transactions within **one JMS ConnectionFactory**, Spring provides `JmsTransactionManager`:

```java
import jakarta.jms.ConnectionFactory;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jms.connection.JmsTransactionManager;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
class LocalJmsTransactionConfig {

    @Bean("jmsTransactionManager")
    PlatformTransactionManager jmsTransactionManager(
            ConnectionFactory connectionFactory) {
        return new JmsTransactionManager(connectionFactory);
    }
}
```

Usage:

```java
import org.springframework.jms.core.JmsTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class EventPublisher {
    private final JmsTemplate jmsTemplate;

    EventPublisher(JmsTemplate jmsTemplate) {
        this.jmsTemplate = jmsTemplate;
    }

    @Transactional(transactionManager = "jmsTransactionManager")
    public void publish(String eventId) {
        jmsTemplate.convertAndSend("lab.events",
                "event:" + eventId);
        // RuntimeException escaping the method rolls back the local JMS tx.
    }
}
```

`JmsTransactionManager` binds a JMS connection/session to the current thread so `JmsTemplate` participates in the local JMS transaction. It **does not** coordinate atomically with a separate `DataSourceTransactionManager`. If a method writes to a database and then sends JMS, the two resource managers can commit at different times.

### 9.1. When Is XA/JTA Needed?

If a single atomic transaction across **JMS + an XA-capable database** is required, you need:

- Provider's XA-capable JMS connection factory.
- XA datasource for the database.
- A properly configured JTA transaction manager (e.g., an XA-capable transaction manager).
- Persistent transaction log/object store to recover in-doubt transactions.
- Crash tests during prepare/commit phases and recovery verification after restart.

In XA two-phase commit, the transaction manager coordinates XA resources through `prepare` and then `commit`/`rollback`. If the process dies after prepare, resources can hold in-doubt transactions until the transaction manager restarts and runs XA recovery.

**Never** call `XAResource.recover()` arbitrarily from business code to "retry redelivery." That is a transaction-recovery API for transaction managers; it handles XIDs, not JMS message delivery.

If XA is not mandatory, a transactional outbox is usually simpler: write the business row and outbox row in the same DB transaction; a separate relay publishes outbox events to the broker, and consumers are idempotent by event ID.

## 10. Testing Failure Windows and Unknown Commit Outcomes

Three points must be distinguished:

| Failure point | What can be concluded | What to test |
|---|---|---|
| Before calling commit | Transaction has not yet been asked to commit; rollback/connection close can release state | Sent message does not appear as committed; consumed message is eligible for redelivery |
| Broker received commit and returned success | Transaction committed per session/provider contract | Sent message can be received; consumed message is acknowledged |
| Client loses connection during commit | **Outcome may be unknown to the caller** | Reconcile `eventId`/transaction log; never blind-retry with a new ID |

Failure window example:

```mermaid
sequenceDiagram
    participant App
    participant Broker
    App->>Broker: send message (transacted)
    App->>Broker: commit request
    Broker->>Broker: persist commit
    Broker--xApp: commit response lost
    Note over App: Client sees timeout/connection loss
    Note over Broker: Transaction may already be committed
    App->>Broker: reconnect and query/reconcile
```

If the application retries using a new event ID, it can create a business duplicate even though the first commit succeeded. Use a **stable eventId**, consumer inbox/deduplication, or state reconciliation before retrying. Do not conclude "commit failed" solely from a client exception when the network drops right during commit.

## 11. Minimum Test Matrix for Classic and Artemis

| Test case | JMS setup | Assertion |
|---|---|---|
| Commit producer send | Transacted producer session -> send -> commit | Another consumer receives the message |
| Rollback producer send | Transacted producer session -> send -> rollback | Message does not appear as a committed send |
| Commit consumer receive | Transacted consumer session -> receive -> commit | Message is not redelivered |
| Rollback consumer receive | Transacted consumer session -> receive -> rollback | Message is redelivered, `JMSRedelivered=true` |
| Client ACK scope | Non-transacted `CLIENT_ACKNOWLEDGE`; receive 2, ACK message 2 | Both received messages are ACKed |
| Recover non-transacted | Receive unacked message -> `recover()` | Unacked message is redelivered |
| Recover transacted | Call `recover()` on transacted session | Rejected; must use `rollback()` |
| Atomic request/reply | Same transacted session receives request + sends reply | Commit finalizes both; rollback undoes both |
| Listener exception | Transacted listener throws exception | Rollback/redelivery per broker policy |
| Broker restart | Persistent messages and transaction test | Verify journal recovery, inflight/redelivery |
| XA in-doubt | XA/JTA, fault injection around prepare/commit | Transaction manager recovers XID properly |

Run the same assertions on both Classic and Artemis, using **client artifacts/protocols compatible** with each broker. Do not use a single `javax.jms` binary and claim Jakarta compatibility merely because class names look similar. Record broker version, client version, protocol, persistence mode, and acknowledgment mode in the test report.

## 12. Checklist When Writing Commit/Rollback/Recover Tests

- [ ] Each test uses its own queue or unique queue name; no unintended competing consumers.
- [ ] Explicitly identify which session owns producers/consumers and transactions.
- [ ] Never share a `Session` across multiple threads.
- [ ] Test `commit()` for both sends and receives, rather than just checking that the method throws no exception.
- [ ] Test `rollback()` of sends and receives by observing from another session/consumer.
- [ ] Use `JMSRedelivered` to verify redelivery; delivery count is only a supplementary signal.
- [ ] Test `CLIENT_ACKNOWLEDGE` with two messages to prove cumulative session-scoped ACK.
- [ ] Use `Session.recover()` only on non-transacted sessions; transacted sessions use `rollback()`.
- [ ] Distinguish local JMS transactions from JDBC transactions and XA/JTA.
- [ ] Test exceptions in listeners against active redelivery/DLQ policies.
- [ ] Include crash/disconnect tests around commit to handle unknown outcomes and duplicates.
- [ ] Never substitute session recover for broker restart recovery or XA recovery.
- [ ] Record the client namespace (`javax.jms` or `jakarta.jms`) and protocol when running on Classic/Artemis.

## References

1. [Jakarta Messaging 3.1 Specification](https://jakarta.ee/specifications/messaging/3.1/jakarta-messaging-spec-3.1.html): transactions, acknowledgment modes, `Session.recover()`, and message redelivery.
2. [Jakarta Messaging API — Session](https://jakarta.ee/specifications/messaging/3.1/apidocs/jakarta.messaging/jakarta/jms/session): `commit`, `rollback`, `recover`, transaction scope.
3. [Jakarta Messaging API — Message](https://jakarta.ee/specifications/messaging/3.1/apidocs/jakarta.messaging/jakarta/jms/message): `acknowledge`, `JMSRedelivered`, and headers.
4. [Spring Framework — JMS Transactions](https://docs.spring.io/spring-framework/reference/integration/jms/receiving.html): listener container transaction behavior.
5. [Spring Framework — JmsTransactionManager API](https://docs.spring.io/spring-framework/docs/6.2.0/javadoc-api/org/springframework/jms/connection/JmsTransactionManager.html): local JMS transaction management.
6. [Apache ActiveMQ Artemis — Transactions](https://artemis.apache.org/components/artemis/documentation/latest/transactions.html): transaction semantics and recovery.
7. [Apache ActiveMQ Classic — Message Redelivery and DLQ](https://activemq.apache.org/components/classic/documentation/message-redelivery-and-dlq-handling): redelivery policies and poison ACK.
