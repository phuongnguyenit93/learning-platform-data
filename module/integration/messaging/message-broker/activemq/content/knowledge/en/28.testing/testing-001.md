# Distinguishing Processing Logic Testing from Broker Semantics Testing

> **Chapter:** Testing  
> **Scope:** Tests for Java producers/consumers using ActiveMQ Classic or Artemis. This article distinguishes **business logic** (validation, mapping, idempotency, side effects) from **broker semantics** (delivery, ACK/transaction, redelivery, persistence, selector, ordering, TTL, DLQ, durable subscription, failover). Examples use JUnit 5; Artemis illustrates Jakarta JMS, while Classic has its own client/API depending on the version.

## 1. Two Different Questions, Two Types of Evidence

Suppose an application receives invoice creation commands from the `billing.commands` queue. The consumer must inspect the payload, validate `orderId`, calculate the total amount, write the invoice to the database, and acknowledge the message only after safe processing.

There are two groups of testing questions.

**A. Is the application logic correct?**

- Is a valid payload converted into the right command?
- Is an invalid payload rejected according to business rules?
- Does an already-processed `jobId` avoid creating a second invoice?
- Does a validation error avoid calling the repository?
- If the repository fails, does the handler avoid pretending it succeeded?

**B. Does the broker enforce the messaging contract correctly?**

- Does a persistent message survive a broker restart under the configured failure model?
- Does a JMS transaction rollback cause the message to be redelivered?
- Does ACK/commit remove the message from the queue only after the right boundary?
- Does the selector filter messages correctly?
- Does TTL/expiration work?
- Does a poison message go to the DLQ according to Classic/Artemis policy?
- Does a durable topic subscription retain messages while the subscriber is offline?
- Does cluster/failover reconnect and handle delivery as expected?

A unit test using Mockito can prove that the handler calls the repository correctly. It **cannot prove** that Artemis redelivers after rollback, because mocks do not execute the broker's journal, dispatch, transaction, or DLQ.

**Principle:** place assertions at the layer capable of actually executing the behavior the assertion claims.

## 2. Test Map: Logic, Adapter, Broker, and System

~~~mermaid
flowchart TD
    U["Unit tests\nPure logic, no broker"] --> A["Adapter tests\nJMS mapping, headers, converter"]
    A --> B["Broker integration tests\nReal broker + real config"]
    B --> S["System tests\nMultiple services, DB, HA, network"]
    U -. "does not prove" .-> B
~~~

| Layer | Real components | Mockable/stubbable components | Main question |
|---|---|---|---|
| Unit test | Domain logic, handler, validator | Repository, clock, external API | Is the logic right for inputs/outputs and errors? |
| Adapter test | JMS adapter/serializer or small Spring integration | Broker may not be needed yet | Are body/header/property and exception mappings right? |
| Broker integration test | **Real broker**, real JMS client, real destination/policy | Downstream business service can be stubbed | Does the broker execute ACK, rollback, selector, TTL, DLQ…? |
| System test | Broker, DB, multiple services/workers, and network | Dependencies outside test scope | Does the whole flow work under retry, restart, and failover? |

An embedded broker is still a real broker at one level, but it only verifies the embedded configuration that was stood up. It **does not automatically prove** that production has the same persistence, TLS, authorization, cluster topology, or store.

Test names should indicate the layer clearly:

- `shouldRejectInvalidInvoiceCommand_unit`
- `shouldMapJmsPropertiesToCommand_adapter`
- `shouldRedeliverAfterSessionRollback_artemisIT`
- `shouldRecoverAfterBrokerRestart_systemIT`

A test name does not make it correct, but it helps reviewers avoid confusing unit behavior with provider semantics.

## 3. Unit Testing Processing Logic: No Need to Start a Broker

Put business logic into classes independent of JMS. The listener only converts the message into a command and calls the handler; the handler does not know whether the broker is Classic or Artemis.

### 3.1. Application Structure Example

~~~java
package example.billing;

public record InvoiceCommand(
        String jobId,
        String orderId,
        long amountCents) {
}

public interface InvoiceRepository {
    void createIfAbsent(String jobId, String orderId, long amountCents);
}

public final class InvoiceHandler {
    private final InvoiceRepository repository;

    public InvoiceHandler(InvoiceRepository repository) {
        this.repository = repository;
    }

    public void handle(InvoiceCommand command) {
        if (command == null) {
            throw new IllegalArgumentException("command is required");
        }
        if (command.jobId() == null || command.jobId().isBlank()) {
            throw new IllegalArgumentException("jobId is required");
        }
        if (command.orderId() == null || command.orderId().isBlank()) {
            throw new IllegalArgumentException("orderId is required");
        }
        if (command.amountCents() <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }

        repository.createIfAbsent(
                command.jobId(),
                command.orderId(),
                command.amountCents());
    }
}
~~~

`createIfAbsent` is a repository contract: the same `jobId` does not create duplicate side effects. Unit tests verify that the handler passes the right data; **database uniqueness** needs to be tested against a real DB or compatible test DB if that is an SQL guarantee.

### 3.2. JUnit 5 + Mockito to Test Logic

~~~java
package example.billing;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class InvoiceHandlerTest {
    @Mock
    InvoiceRepository repository;

    InvoiceHandler handler;

    @BeforeEach
    void setUp() {
        handler = new InvoiceHandler(repository);
    }

    @Test
    void createsInvoiceForValidCommand() {
        InvoiceCommand command =
                new InvoiceCommand("job-100", "order-9", 12500);

        handler.handle(command);

        verify(repository).createIfAbsent(
                "job-100", "order-9", 12500);
        verifyNoMoreInteractions(repository);
    }

    @Test
    void rejectsInvalidAmountBeforeCallingRepository() {
        InvoiceCommand command =
                new InvoiceCommand("job-101", "order-9", 0);

        assertThrows(
                IllegalArgumentException.class,
                () -> handler.handle(command));

        verifyNoInteractions(repository);
    }

    @Test
    void propagatesRepositoryFailure() {
        InvoiceCommand command =
                new InvoiceCommand("job-102", "order-9", 12500);

        doThrow(new IllegalStateException("database unavailable"))
                .when(repository)
                .createIfAbsent("job-102", "order-9", 12500);

        assertThrows(
                IllegalStateException.class,
                () -> handler.handle(command));
    }
}
~~~

These tests do not open sockets, do not create a ConnectionFactory, and do not need a broker. They are fast, repeatable, and well suited for testing many business branches.

### 3.3. What Unit Tests Cannot Conclude

From `InvoiceHandlerTest` passing, you must not conclude:

- The JMS message rolls back when the handler throws an exception.
- The message is redelivered after a consumer crash.
- Persistent messages survive a broker restart.
- Queue selectors, priority, or DLQ work.
- Consumers on other nodes receive messages.
- `@JmsListener` automatically ACKs after a DB commit.

Those conclusions require **integration tests running a JMS client against a broker** with the corresponding configuration.

## 4. Adapter Tests: Checking the JMS-to-Logic Boundary

The adapter is where `TextMessage`/`BytesMessage`, JMS properties, and schemas are mapped into commands. You can unit test the adapter with a mock `Message` to check mapping, but that is still **not a broker integration test**.

~~~java
package example.billing;

import jakarta.jms.JMSException;
import jakarta.jms.Message;
import jakarta.jms.TextMessage;

public final class InvoiceMessageAdapter {
    public InvoiceCommand toCommand(Message message)
            throws JMSException {
        if (!(message instanceof TextMessage textMessage)) {
            throw new IllegalArgumentException("TextMessage required");
        }

        String jobId = message.getStringProperty("jobId");
        String orderId = message.getStringProperty("orderId");
        long amountCents = Long.parseLong(textMessage.getText());

        return new InvoiceCommand(jobId, orderId, amountCents);
    }
}
~~~

Adapter tests can mock `TextMessage` to return specific properties/bodies and then verify the command. However, mocks do not prove:

- Artemis/Classic transmits properties with the actual expected types.
- A Spring converter creates the right `TextMessage`/`BytesMessage`.
- A selector expression filters accurately on the broker.
- The provider populates `JMSRedelivered`, `JMSMessageID`, and `JMSExpiration` as expected.

Therefore, adapter tests should include a few **contract tests against a real provider** for critical mappings: property types, body encoding, correlation ID, and timestamps.

## 5. Broker Integration Tests Need a Real Broker

A broker-semantics integration test must start or connect to the right broker type:

- ActiveMQ Classic if production uses Classic.
- Artemis if production uses Artemis.
- As close as possible to the same version/client/protocol and critical broker policies as production.
- Queue/address, persistence, redelivery, expiry, and security must be configured properly for the scope under test.

You can use Docker Compose or Testcontainers to run an ephemeral broker. **The image tag, environment variables, ports, entrypoint, and health check must be pinned to the actual image**; do not treat a generic image name as a stable API.

### 5.1. Artemis Fixture

Example address/queue and policy fragment in `broker.xml`:

~~~xml
<addresses>
  <address name="test.jobs">
    <anycast>
      <queue name="test.jobs" durable="true"/>
    </anycast>
  </address>

  <address name="DLQ">
    <anycast>
      <queue name="DLQ" durable="true"/>
    </anycast>
  </address>
</addresses>

<address-settings>
  <address-setting match="test.jobs">
    <dead-letter-address>DLQ</dead-letter-address>
    <max-delivery-attempts>3</max-delivery-attempts>
    <redelivery-delay>100</redelivery-delay>
  </address-setting>
</address-settings>
~~~

This is an illustrative fragment; insert it into `<core>` according to the XSD version. The test user needs permissions to send/consume `test.jobs` and the required permissions on the DLQ. If the broker uses auto-create/auto-delete, lock down the fixture so tests do not depend on accidentally surviving resources.

### 5.2. Classic Fixture Is a Different Configuration

Classic has its own destination policy/dead-letter strategy. Fragment of `activemq.xml`:

~~~xml
<destinationPolicy>
  <policyMap>
    <policyEntries>
      <policyEntry queue="test.jobs">
        <deadLetterStrategy>
          <individualDeadLetterStrategy
              queuePrefix="DLQ."
              useQueueForQueueMessages="true"/>
        </deadLetterStrategy>
      </policyEntry>
    </policyEntries>
  </policyMap>
</destinationPolicy>
~~~

Classic clients can also configure a redelivery policy; Artemis brokers use address settings. **Do not use the same XML to test both providers.**

### 5.3. Broker Fixtures Must Be Isolated

- The broker starts before tests and reports ready only after the acceptor is actually listening.
- The broker URL is injected via property/env, not hard-coded into business logic.
- Test queues are explicitly provisioned with appropriate permissions.
- Tests use a unique `testRunId` so they do not accidentally read messages from a previous run.
- Each test closes its consumer/session/context/factory and cleans up destinations according to the lifecycle.
- Broker restart tests must preserve the **persistent volume/data directory**; a fresh container with empty data does not verify persistence.
- Do not share a single broker across parallel tests if they purge/consume the same queue.

## 6. Artemis Jakarta JMS Integration Test: Rollback Must Cause Redelivery

The following test verifies broker semantics: a message is committed to the queue, a consumer receives it in a transacted session and rolls back, and then a new consumer receives the message again.

Example test dependency with the Artemis Jakarta client:

~~~xml
<dependency>
  <groupId>org.apache.activemq</groupId>
  <artifactId>artemis-jakarta-client</artifactId>
  <version>2.37.0</version>
  <scope>test</scope>
</dependency>
<dependency>
  <groupId>org.junit.jupiter</groupId>
  <artifactId>junit-jupiter</artifactId>
  <scope>test</scope>
</dependency>
~~~

The version is only an example; real projects should manage versions via a BOM/lockfile and select a release compatible with the broker/JDK.

### 6.1. Rollback/Redelivery Test

~~~java
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;

import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;
import org.junit.jupiter.api.Test;

import java.util.UUID;

import static org.junit.jupiter.api.Assertions.*;

class ArtemisRedeliveryIT {
    private final String brokerUrl =
            System.getProperty("broker.url", "tcp://localhost:61616");
    private final String user =
            System.getProperty("broker.user", "test");
    private final String password =
            System.getProperty("broker.password", "test-only");

    @Test
    void rollsBackAndRedeliversUnacknowledgedMessage() throws Exception {
        String testId = UUID.randomUUID().toString();
        String queueName = "test.jobs";
        String selector = "testId = '" + testId + "'";

        try (ActiveMQConnectionFactory factory =
                     new ActiveMQConnectionFactory(brokerUrl)) {

            try (JMSContext producer = factory.createContext(
                    user, password, JMSContext.SESSION_TRANSACTED)) {
                Queue queue = producer.createQueue(queueName);
                TextMessage message =
                        producer.createTextMessage("payload-" + testId);
                message.setStringProperty("testId", testId);

                producer.createProducer().send(queue, message);
                producer.commit();
            }

            try (JMSContext first = factory.createContext(
                    user, password, JMSContext.SESSION_TRANSACTED)) {
                Queue queue = first.createQueue(queueName);
                JMSConsumer consumer = first.createConsumer(queue, selector);
                first.start();

                Message received = consumer.receive(5_000);
                assertNotNull(received, "message should be delivered");
                assertEquals(testId,
                        received.getStringProperty("testId"));
                first.rollback();
            }

            try (JMSContext second = factory.createContext(
                    user, password, JMSContext.SESSION_TRANSACTED)) {
                Queue queue = second.createQueue(queueName);
                JMSConsumer consumer = second.createConsumer(queue, selector);
                second.start();

                Message redelivered = consumer.receive(5_000);
                assertNotNull(redelivered, "message should be redelivered");
                assertEquals(testId,
                        redelivered.getStringProperty("testId"));
                assertTrue(redelivered.getJMSRedelivered(),
                        "provider should mark redelivery");
                second.commit();
            }
        }
    }
}
~~~

What this test proves:

- Producer transaction commit makes the message available for delivery.
- Consumer rollback does not ACK the message.
- The broker/client redelivers the message to the next consumer.
- The `JMSRedelivered` header is verified on a running provider.

What this test **does not** prove: database side effects are rolled back; the consumer processes exactly-once; a broker restart retains the message; or Classic has the same behavior. Those are separate tests.

**Fixture:** the `test.jobs` queue must exist or auto-create must be allowed; the broker test user must have permissions. The `testId` selector isolates messages per run. Use a dedicated test queue fixture and clean up messages/queues according to the suite lifecycle.
## 7. Testing ACK and Transactions at the Right Boundary

| Processing mode | When does ACK/completion occur? | What to test |
|---|---|---|
| `AUTO_ACKNOWLEDGE` | Per provider/API semantics after the corresponding receive/listener handling | Timing of ACK and behavior when a listener throws an exception |
| `CLIENT_ACKNOWLEDGE` | Client calls `message.acknowledge()`; session ACK scope must be understood accurately | Which messages get ACKed upon acknowledge; rollback/reconnect |
| `SESSION_TRANSACTED` | `session.commit()` acknowledges receives; `rollback()` leaves unacknowledged and may redeliver | Commit/rollback actually affects the queue and delivery count |

In JMS, the Session manages transactions/acknowledgment; never share one session across multiple threads. With a Spring listener container, `sessionTransacted`, transaction managers, and acknowledge modes affect behavior; you must test the **real container** rather than just calling the handler method.

### 7.1. Uncommitted Message on the Producer

An integration test can:

1. Have the producer send a message in a transacted session **without committing**.
2. Have a consumer on an independent connection/session attempt to receive with a finite timeout.
3. Have the producer commit.
4. Have the consumer receive the message.

This test proves that an uncommitted message is not yet available for delivery per provider semantics. Avoid waiting indefinitely or sharing a single session between producer and consumer.

### 7.2. Consumer Crash Differs from Intentional Rollback

To test a crash:

- Consumer receives the message but does not commit.
- Kill the process / forcibly close the socket in the broker lab.
- Wait for the broker to detect the lost connection and release unacknowledged deliveries.
- Open a new consumer and verify the same `testId` is redelivered.

Do not assert redelivery in the first millisecond after killing; transport failure detection and session cleanup have latency. Use a bounded total timeout, log connection close, and do not rely on a fixed `Thread.sleep()` as proof.

## 8. Testing Redelivery Limits and DLQ by Provider

DLQ is a broker/policy semantic. Unit tests can only check that the application classifies exceptions; they do not prove the broker routes poison messages.

### 8.1. Artemis: max-delivery-attempts

In the Artemis fixture:

~~~xml
<address-setting match="test.jobs">
  <dead-letter-address>DLQ</dead-letter-address>
  <max-delivery-attempts>3</max-delivery-attempts>
  <redelivery-delay>100</redelivery-delay>
</address-setting>
~~~

Actual test:

1. Send a message with a unique `testId`.
2. Consumer receives the message in a transacted context and intentionally rolls back.
3. Repeat for the number of delivery attempts defined by that broker version.
4. Once the limit is exceeded, verify the message is no longer in the source queue and appears in the DLQ.
5. Read the DLQ message and verify `testId`, body, properties, and delivery metadata per provider.
6. Verify other messages in the source queue can still be processed.

`max-delivery-attempts` is an Artemis broker setting. Do not compare this number directly with Classic client's `maximumRedeliveries` without accounting for the initial delivery and how the provider counts attempts.

### 8.2. Classic: Redelivery Policy and Dead-Letter Strategy

Classic clients can configure redelivery:

~~~java
factory.getRedeliveryPolicy().setInitialRedeliveryDelay(100);
factory.getRedeliveryPolicy().setRedeliveryDelay(250);
factory.getRedeliveryPolicy().setUseExponentialBackOff(true);
factory.getRedeliveryPolicy().setBackOffMultiplier(2.0);
factory.getRedeliveryPolicy().setMaximumRedeliveries(2);
~~~

Classic brokers have their own dead-letter strategy:

~~~xml
<policyEntry queue="test.jobs">
  <deadLetterStrategy>
    <individualDeadLetterStrategy
        queuePrefix="DLQ."
        useQueueForQueueMessages="true"/>
  </deadLetterStrategy>
</policyEntry>
~~~

When the client exhausts redeliveries, a poison acknowledgment/provider behavior can cause the broker to move the message to the DLQ. Tests must run with **Classic client + Classic broker + real policy**, never using Artemis to draw conclusions about Classic.

### 8.3. Avoiding Brittle DLQ Tests

- Do not just check `JMSRedelivered=true` once and conclude DLQ works.
- Do not assume `maximumRedeliveries=2` means the same as `max-delivery-attempts=2`.
- Do not use a shared DLQ without `testId`.
- Do not purge a shared DLQ in suites running in parallel.
- Do not only test moving to the DLQ; test operators reading, analyzing, and safely redriving messages.
- Verify body/properties remain intact; expiry/delivery metadata can differ by broker/version.

## 9. Testing Selector, Ordering, TTL, and Durable Subscriptions

All of these are semantics enforced with broker/provider participation and cannot be proved with a mock `JMSConsumer`.

### 9.1. Message Selectors

Example sending two messages:

~~~java
producer.setProperty("kind", "pdf").send(queue, "report-A");
producer.setProperty("kind", "csv").send(queue, "report-B");
~~~

Consumer:

~~~java
JMSConsumer pdfConsumer =
        context.createConsumer(queue, "kind = 'pdf'");
~~~

The test should verify:

- The consumer with selector `kind='pdf'` receives `report-A`.
- `report-B` remains for a consumer without a selector to receive later.
- Properties have the right types; JMS selectors are not equivalent to arbitrary queries over a JSON body.
- Messages missing the property or having the wrong type do not match unintentionally.

### 9.2. Ordering

To test queue order, control the topology:

- One producer/session.
- One queue.
- One consumer.
- Same priority and delivery mode.
- No selector, message grouping, scheduled delivery, retry/redelivery, or multiple consumers.
- No leftover messages from previous tests.

Under those simple conditions, you can check sequence according to the application/provider contract. However, **multiple consumers have no global completion order**: J1 might go to a slow worker and J2 to a fast worker that commits first.

Do not write an assertion like "two consumers must alternate A-B-A-B," because that is not a portable JMS contract.

### 9.3. TTL/Expiration

TTL tests need to check `JMSExpiration` and verify messages are not delivered after expiration, while avoiding sleeping too close to the threshold:

1. Send a message with a short TTL that still leaves margin, e.g., 1 second.
2. Ensure no consumer receives it immediately.
3. Wait past expiration using a bounded wait mechanism; do not rely on clocks across different machines.
4. Create a new consumer and verify the expired message is not delivered.
5. If an expiry address/queue is configured, verify the message arrives there according to broker policy.

This test depends on the expiry scheduler/scanner and broker configuration; overloaded CI may require reasonable timeouts.

### 9.4. Durable Topic Subscriptions

Durable subscription tests must verify **the same client ID + subscription name** and that the subscriber is offline during publication:

1. Create a durable subscriber on the topic.
2. Close the subscriber while keeping the subscription.
3. Have the producer publish a persistent message.
4. Reopen the durable subscriber with the exact same identity/subscription.
5. Verify receipt of the offline-period message.
6. Unsubscribe via API and verify resources are cleaned up.

Non-durable subscribers have no backlog while offline. Competing queue consumers and durable topic subscriptions are two different contracts; do not use a queue test to claim durable topics work.

## 10. Persistence Testing Across Broker Restarts Differs from Embedded/In-Memory Tests

To prove that persistent messages survive a **broker process restart**:

- The broker enables persistence and uses a durable data directory.
- Messages are sent with persistent delivery mode (or provider equivalent).
- The queue is durable.
- The producer transaction commits.
- Stop the broker according to the defined failure scenario; preserve the volume/data directory.
- Restart the same broker instance/config/store.
- Open a new consumer and verify the messages are received.
- Verify message count/ACK and no loss/duplication by business ID.

An **in-memory embedded broker** can test in-process delivery/transactions, but does not prove a persistent store. **Removing a container along with its volume** and creating an empty container is also not a restart persistence test.

### 10.1. Crash/Recovery Tests Must State the Failure Model

| Simulated failure | What can be concluded | What cannot be concluded |
|---|---|---|
| Java consumer crash | Unacked delivery recovers per broker/client semantics | Broker persistence across restarts |
| Broker process restart, keeping data directory | Store recovers after process restart in that environment | Disk failure/HA takeover |
| Container restart, keeping persistent volume | Broker/container recovers with the same volume | Multi-node HA if topology was not tested |
| Primary failover to backup | Behavior of the tested HA policy and backup node | DR in another region |
| Volume deletion or journal corruption | Recovery from backup/replica if configured and tested | Rediscovery automatically recreating lost messages |

Do not use the word "durable" to lump all failure models together. Test reports must record the broker version, persistence mode, volume, stop action, and topology.

## 11. Failover/Cluster Testing Is System Testing

If production uses Classic Failover Transport, Artemis HA, cluster redistribution, or bridges, run dedicated tests:

- **Classic Failover Transport:** client reconnects to another endpoint; verify unknown send/commit outcomes and consumer redelivery.
- **Artemis HA:** primary/backup using shared-store or replication; verify backup takeover and state.
- **Artemis redistribution:** backlog on B moves to A when consumers change location and policy allows; prove messages were pending on B before A had demand.
- **Cluster load balancing:** distinguish routing of new messages from redistribution of old backlog.
- **Network partition:** verify timeouts, retries, fencing/quorum, and duplicates; do not just shut down one socket and infer HA works.

A test that merely creates an `ActiveMQConnectionFactory` with a URL containing two endpoints **does not prove** broker HA topology works. You must start the corresponding topology and inject failure on the right node/network path.

## 12. Testing Spring JMS Listeners: Calling the Method Directly Is Not Enough

For example:

~~~java
listener.onMessage(payload);
~~~

This tests handler logic; it does not test:

- Whether Spring created the listener container.
- Whether `@JmsListener` registered on the right destination.
- Whether the converter maps `TextMessage`/JSON properly.
- Which transaction/ack mode the listener factory uses.
- Whether exceptions roll back and the broker redelivers.
- Whether concurrency creates the right number of sessions/consumers.

A **Spring JMS integration test** must start the ApplicationContext with the right provider `ConnectionFactory`, enable the listener container, send a message through a real broker, and wait for an observable handler result (DB row, test latch, or event). Then intentionally throw an exception to verify rollback/redelivery with real broker policies.

If the listener writes to a DB, use a real test database or DB container for integration tests; mocking the repository only proves the adapter calls the repository, not that the DB/JMS interaction is safe/atomic.

### 12.1. Do Not Use Thread.sleep() to Synchronize Tests

Instead of:

~~~java
Thread.sleep(2000);
assertEquals(1, repository.count());
~~~

Use a bounded wait/polling or latch:

~~~java
boolean completed = latch.await(
        5, java.util.concurrent.TimeUnit.SECONDS);
assertTrue(completed, "listener did not complete within 5 seconds");
~~~

In integration tests, the latch only indicates the handler ran; **assert durable data** from the repository/DB afterward to prove the side effect. Set finite timeouts and log the test ID to diagnose slow CI runs.
## 13. Test Isolation: Avoiding Old Messages, Parallel Interference, and Leaked State

Broker integration tests are often flaky due to shared destinations or uncleaned state:

- Test A leaves a pending message; Test B accidentally receives it.
- A shared DLQ contains poison messages from a previous run.
- A still-alive listener Spring context consumes messages from another test.
- Purging a queue mid-test deletes messages needed by another suite.
- Client prefetch causes management counts not to reflect pending queue state immediately.
- Parallel tests collide on the same client ID/durable subscription name.

Practical rules:

1. Each test uses a unique UUID/`testRunId` in properties, body, and logs.
2. Use a dedicated queue/namespace per suite if the broker allows; otherwise, isolate messages with selectors and ensure fixture cleanup.
3. Never purge shared destinations while suites run in parallel.
4. Close `JMSContext`, consumers, connection factories, listener containers, and broker containers per lifecycle.
5. Give durable subscriptions unique names; unsubscribe at the right time.
6. Set timeouts long enough for the broker/CI yet finite; avoid infinite retries.
7. When an assertion fails, print the test ID, masked broker URL, queue count, delivering count, and correlation ID.
8. Tests asserting an empty queue should check that the queue is genuinely empty or use a selector for the test ID; do not rely solely on `receiveNoWait()` while the provider is still settling.

### 13.1. Do Not Run Tests Sharing State in Parallel

If two tests both consume `test.jobs`, one test can consume the other's message even with different selectors. Selectors filter delivery, but queue state, DLQ, and management counters are still shared.

There are three options:

- A dedicated broker per test class/suite.
- A dedicated queue provisioned per test ID and deleted upon completion.
- A shared queue fixture with parallel execution **disabled**, each message tagged with a selector and clear cleanup.

Do not create per-test queues in production just to make testing easier; test fixtures can dynamically provision resources if broker permissions and cleanup are managed.

## 14. Matrix: Which Behavior Is Tested at Which Layer?

| Behavior | Unit | Adapter | Broker integration | System |
|---|---:|---:|---:|---:|
| Validate payload / business calculations | **Primary** | | | |
| Map JMS properties/body | | **Primary** | Confirm provider mapping | |
| Call send to right destination | Mock boundary | Possible | **Needed** if real route matters | |
| Transacted send commit/rollback | | | **Primary** | When integrating multiple resources |
| Consumer ACK/rollback/redelivery | | | **Primary** | Real crash/network |
| Persistent message across broker restart | | | **Primary** (keep store) | Extended HA/DR |
| Selector/priority/ordering | | | **Primary** | When multiple brokers/consumers |
| TTL/expiry queue | | | **Primary** | High load/time drift |
| DLQ/max attempts | | | **Primary** | Operator redrive workflow |
| Durable topic subscription | | Adapter config | **Primary** | Subscriber deploy/scale |
| TLS/auth/authorization | No | Config mapping | Broker integration | Rotation/PKI/HA |
| Cluster redistribution/failover | No | URL/client config | Cluster integration | **Primary** when production topology |
| DB inbox/idempotency | Logic can be unit | | DB + broker integration | **Primary** for crash window |
| Throughput/latency capacity | No | No | Component benchmark | **Primary** end-to-end |

You do not need to turn every behavior into an expensive system test. However, **do not replace broker integration tests with mocks** when acceptance criteria specify broker semantics.

## 15. Maintainable Test Suite Structure

~~~text
src/
  main/java/
    example/billing/
      InvoiceHandler.java
      InvoiceMessageAdapter.java
      BillingListener.java
  test/java/
    example/billing/
      InvoiceHandlerTest.java             # JUnit + Mockito, no broker
      InvoiceMessageAdapterTest.java      # Mapping test
  integrationTest/java/
    example/billing/
      ArtemisRedeliveryIT.java             # Real broker
      ArtemisDlqIT.java                    # Address settings + DLQ
      ArtemisPersistenceIT.java            # Preserve data volume on restart
      ClassicRedeliveryIT.java             # Classic client + real broker
  test-resources/
    artemis/
      broker.xml
    classic/
      activemq.xml
~~~

The `integrationTest` folder name depends on the build tool; there is no specific Gradle source set requirement. What matters is separating **run commands**, dependencies, and environment resources. Unit tests should run fast on every commit; broker tests can run in a dedicated CI stage but must run frequently enough.

### 15.1. Completion Criteria for a Broker Integration Test

A reliable test must document:

- Broker name/version and client artifact/version.
- Protocol/URL, queue/address, routing type, and policy under test.
- Persistence mode and data directory if relevant.
- Producer delivery mode and transaction mode.
- Consumer acknowledge/transaction mode.
- Expected number of receives/rollbacks/redeliveries.
- Assertions based on business test IDs, not solely timestamps/log text.
- Timeout and cleanup behavior.
- Which failure models were **not** tested.

## 16. Common Testing Mistakes and Fixes

| Wrong test | Why it fails to prove behavior | Fix |
|---|---|---|
| Mock `JmsTemplate.convertAndSend()` and claim the broker received the message | No network/broker involved | Broker integration test sending a real message |
| Call the listener method directly and claim ACK works | Does not run the listener container/session | Start container + real broker |
| Use an in-memory broker to conclude persistence | Lacks production-like durable store | Real broker with persistent volume and restart |
| Assert only `JMSRedelivered` after a mocked rollback | No provider delivery | Real JMS transaction, real rollback |
| Test DLQ by only checking an exception is thrown | Broker never moved the message | Broker policy + read the DLQ queue |
| Use two consumers and assert FIFO completion | Consumers run concurrently | Single consumer if testing receive order; test per-key ordering separately |
| Test TTL with sleep right at expiry | Clock/scheduler/CI variance | TTL with margin, bounded receive, expiry policy |
| Share a queue across parallel tests | Wrong message consumed or cross-purged | Isolated queue/test ID |
| Check only queue depth after redistribution | Consumer might receive and ACK immediately | Log jobId + delivery/ACK metrics |
| Run broker tests on a version different from production | Semantics/config may differ | Pin image/client/version and config |
| Run only embedded broker tests | Missing TLS/HA/cluster/production persistence | Add broker integration/system suite |
| Retry test without idempotency assertions | Duplicate side effects go unnoticed | Unique jobId/inbox and crash-window tests |

## 17. Test Design Checklist

- [ ] Does business logic have unit tests independent of JMS/provider?
- [ ] Do adapter tests check body, headers, properties, and exception mapping?
- [ ] Do tests claiming ACK/rollback/redelivery run against a real broker?
- [ ] Does broker integration use the right provider (Classic or Artemis), client namespace, and matching version?
- [ ] Are queue/address/routing type/permissions explicitly provisioned?
- [ ] Are producer transaction commit and rollback tested at the needed boundaries?
- [ ] Are consumer transacted ACK/rollback and redelivery after crash tested?
- [ ] Do DLQ tests verify the message was actually moved and body/properties remain readable?
- [ ] Do TTL, selector, ordering, priority, and durable subscriptions have separate tests matching their semantics?
- [ ] Do persistence tests preserve the broker data directory across restarts?
- [ ] Do HA/cluster/redistribution tests build real topologies and document the failure model?
- [ ] Do tests isolate destinations/`testRunId` without purging shared queues?
- [ ] Do async assertions use timeouts/latches/polling rather than fixed sleeps?
- [ ] Are consumer side effects idempotent when the broker redelivers?
- [ ] Does the test report clearly state what **was** and **was not** proved?

## 18. Conclusion

**Processing logic testing** answers whether the application performs calculations, validation, business mapping, and side effects correctly. **Broker semantics testing** answers whether a real broker executes delivery, transactions, ACK, redelivery, persistence, selectors, TTL, DLQ, durable subscriptions, and failover properly as configured.

Mockito and unit tests are valuable, but they only prove interactions the mocks were programmed to return. When claiming "rollback will redeliver," "messages survive restart," or "poison messages go to DLQ," you need a **broker integration test** running the right provider/version/configuration. When claiming HA/cluster works, you need **system tests on the corresponding topology and failure model**.

Good test design does not cram everything into one kind of test. It puts **each assertion at the layer that can execute and prove that behavior**, uses test IDs for isolation, keeps timeouts bounded, and verifies idempotency at the database/JMS boundary. That keeps the test suite fast when changing logic and trustworthy when changing brokers, policies, or ActiveMQ versions.
