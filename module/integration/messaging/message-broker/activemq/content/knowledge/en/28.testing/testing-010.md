# Waiting for Async Conditions, Isolating Destinations, and Cleaning Up Test Data

> **Chapter:** Testing  
> **Scope:** Java/JMS integration testing with ActiveMQ Classic and Apache Artemis using JDK 17, JUnit 5, and Jakarta Messaging. Focuses on three areas that commonly make broker tests flaky: deadline-bounded waiting for async conditions, isolating queues/topics per test, and cleaning up resources properly after tests finish.

## 1. Three Reasons JMS Tests Become Flaky

A test that sends a message and immediately queries the database can fail even when the system works correctly: the producer only just sent the message, the listener hasn't been scheduled yet, the consumer is still writing to the DB, or the transaction hasn't committed. Adding a fixed sleep only hides the race on some runs; slower CI or higher broker load will still break the test.

Stable tests explicitly define the **condition to wait for**, the **maximum deadline**, the **event ID**, and the **destination owned by the test**.

```text
Test thread                  JMS broker / listener              Business store
    |                                  |                              |
    | provision unique queue           |                              |
    |--------------------------------->|                              |
    | register consumer/listener       |                              |
    |--------------------------------->|                              |
    | publish eventId=it-123           |                              |
    |--------------------------------->| dispatch                     |
    |                                  |----------------------------->|
    |                                  |                        persist result
    |                                  |<-----------------------------|
    | await(condition, deadline)       |                              |
    |<----------- result/timeout ------|                              |
    | assert eventId + state           |                              |
    | close consumer, delete own queue |                              |
```

| What to wait for | Appropriate approach | What to avoid |
|---|---|---|
| Consumer receives message | CompletableFuture or CountDownLatch completed by listener, with timeout | Fixed sleep assuming listener ran |
| Message appears on queue | JMS `receive(timeout)` | Infinite polling or reading a shared queue |
| Final side effect committed | Awaitility waiting on business state keyed by event ID | Asserting only that `send` returned |

A `send` return reflects the producer contract and provider confirmation; it does not prove the listener ran or the DB committed. Likewise, `receive` returning does not prove downstream business side effects finished.

## 2. Waiting for Async Conditions with Deadlines

### 2.1. Using CompletableFuture for JMS Callbacks

When a test needs to verify the broker dispatches a message to a consumer, register the listener **before publishing** and surface the callback result as a `CompletableFuture`. The test thread awaits the future with a deadline; the callback only extracts immutable data and completes the future.

Awaitility test dependency:

```xml
<dependency>
    <groupId>org.awaitility</groupId>
    <artifactId>awaitility</artifactId>
    <version>4.2.2</version>
    <scope>test</scope>
</dependency>
```

In Spring Boot projects, JUnit Jupiter is usually already managed by `spring-boot-starter-test` via the BOM; add Awaitility only if not yet present.

Listener using a dedicated `JMSContext`:

```java
import jakarta.jms.ConnectionFactory;
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.JMSException;
import jakarta.jms.Message;
import jakarta.jms.TextMessage;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

record ReceivedEvent(String eventId, String body) {}

final class AsyncQueueListener implements AutoCloseable {
    private final JMSContext context;
    private final JMSConsumer consumer;
    private final CompletableFuture<ReceivedEvent> received =
        new CompletableFuture<>();

    AsyncQueueListener(ConnectionFactory factory, String user,
                       String password, String queueName) {
        context = factory.createContext(user, password);
        consumer = context.createConsumer(context.createQueue(queueName));
        consumer.setMessageListener(this::onMessage);
        context.start();
    }

    private void onMessage(Message message) {
        try {
            if (!(message instanceof TextMessage text)) {
                throw new IllegalStateException("Expected TextMessage");
            }
            received.complete(new ReceivedEvent(
                text.getStringProperty("eventId"), text.getText()));
        } catch (JMSException | RuntimeException failure) {
            received.completeExceptionally(failure);
        }
    }

    ReceivedEvent await(Duration timeout) throws Exception {
        return received.get(timeout.toMillis(), TimeUnit.MILLISECONDS);
    }

    @Override
    public void close() {
        try {
            consumer.close();
        } finally {
            context.close();
        }
    }
}
```

The callback does not share a `JMSContext` with the test thread and performs no extra JMS calls; it simply reads the message and completes the future. Default context mode is `AUTO_ACKNOWLEDGE`, so the message may be acknowledged when the callback finishes. This example verifies **dispatch on an isolated lab queue**, not business transactions.

Test producer:

```java
import jakarta.jms.ConnectionFactory;
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSContext;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;

final class TestPublisher {
    static void publish(ConnectionFactory factory, String user, String password,
                        String queueName, String eventId, String body) {
        try (JMSContext context = factory.createContext(user, password)) {
            Queue queue = context.createQueue(queueName);
            TextMessage message = context.createTextMessage(body);
            message.setStringProperty("eventId", eventId);
            context.createProducer()
                .setDeliveryMode(DeliveryMode.PERSISTENT)
                .send(queue, message);
        }
    }
}
```

A test using both helpers:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import jakarta.jms.ConnectionFactory;
import java.time.Duration;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class AsyncJmsIntegrationTest {
    private final ConnectionFactory factory = TestBroker.connectionFactory();
    private final QueueAdmin admin = TestBroker.queueAdmin();
    private final String user = TestBroker.user();
    private final String password = TestBroker.password();

    @Test
    void receivesTheEventPublishedToItsOwnQueue() throws Exception {
        String suffix = UUID.randomUUID().toString().replace("-", "");
        String queue = "it.orders." + suffix;
        String eventId = "event-" + suffix;
        admin.createQueue(queue);
        try (AsyncQueueListener listener =
                 new AsyncQueueListener(factory, user, password, queue)) {
            TestPublisher.publish(factory, user, password,
                queue, eventId, "ORDER_CONFIRMED");
            ReceivedEvent actual = listener.await(Duration.ofSeconds(5));
            assertEquals(eventId, actual.eventId());
            assertEquals("ORDER_CONFIRMED", actual.body());
        } finally {
            admin.deleteQueue(queue);
        }
    }
}
```

`TestBroker` is a project-provided test fixture, not a standard JMS class. `QueueAdmin` is the broker administration adapter in Section 5. Both queue and event ID carry UUIDs so tests never read old messages or parallel tests' messages. The listener closes before the queue is deleted.

### 2.2. Using receive(timeout) for Synchronous Polling

```java
try (JMSContext context = factory.createContext(user, password);
     JMSConsumer consumer =
         context.createConsumer(context.createQueue(queueName))) {
    context.start();
    Message message = consumer.receive(Duration.ofSeconds(5).toMillis());
    assertNotNull(message, "No message before deadline");
}
```

Timeouts are in **milliseconds**. If the timeout expires with no message, `receive` returns `null`; tests should fail with the queue/event ID. Never loop `receive(100)` indefinitely, as tests can hang and hide a stalled consumer.

### 2.3. Using Awaitility to Wait for DB Side Effects

When a listener receives a message and updates a database asynchronously, assert the **durably persisted** state keyed by event ID:

```java
import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.time.Duration;

await()
    .alias("projection for event " + eventId)
    .pollInterval(Duration.ofMillis(100))
    .atMost(Duration.ofSeconds(10))
    .untilAsserted(() ->
        assertEquals("CONFIRMED",
            orderRepository.findStatusByEventId(eventId)));
```

The condition must bind to this test's specific data, not any pre-existing order. Awaitility retries the assertion until it passes or times out. `100 ms` is only an example polling interval, not a promise that the broker delivers within 100 ms. Choose deadlines matching test SLAs and CI startup speed; never stretch timeouts infinitely to mask hung consumers.

### 2.4. Testing "No Message Arrives"

```java
Message unexpected = consumer.receive(500L);
assertNull(unexpected,
    "No message should arrive during the 500 ms observation window");
```

This result proves only that no message arrived within **that 500 ms window**. It does not prove a message won't arrive later. The queue must be isolated with no other producers/tests sending to it.

## 3. Waiting for Broker Readiness and Avoiding Consumer Registration Races

### 3.1. Readiness Is Not Simply an Open TCP Port

A broker process can open its port before finishing persistence recovery, security setup, or destination provisioning. Wait for the exact condition the test actually requires:

- A JMS connection can be created with test credentials.
- Destinations are provisioned.
- Consumers can be created and started.
- For HA tests, backups are synchronized per topology rules before injecting faults.

Awaitility example verifying consumer registration works:

```java
import static org.awaitility.Awaitility.await;
import java.time.Duration;
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;

static void awaitBrokerReady(ConnectionFactory factory,
                             String user, String password,
                             String healthQueue) {
    await()
        .alias("JMS broker accepts a consumer")
        .pollInterval(Duration.ofMillis(200))
        .atMost(Duration.ofSeconds(30))
        .until(() -> {
            try (JMSContext context = factory.createContext(user, password);
                 JMSConsumer consumer =
                     context.createConsumer(context.createQueue(healthQueue))) {
                context.start();
                return true;
            } catch (RuntimeException unavailable) {
                return false;
            }
        });
}
```

`healthQueue` must be pre-provisioned and reserved strictly for probing. This helper verifies consumer creation works; it **does not** prove persistence, all other destinations, or business flows are ready. On timeout, log the last exception to diagnose auth, DNS, port, or broker startup issues.

### 3.2. Registering Consumers Before Publishing

For queues, persistent messages can sit waiting for a consumer; however, creating the consumer first avoids relying on auto-create policies and confirms the listener is running. For **non-durable topics**, ordering matters even more: publishing before the subscriber exists causes messages to be skipped per pub/sub semantics.

Reliable sequence:

1. Provision the dedicated destination and wait for broker confirmation.
2. Create the consumer/listener, attach callbacks, and call `JMSContext.start()`.
3. Publish the event with a unique `eventId`.
4. Await the callback or business state with a deadline.
5. Close consumer/context before deleting the destination.

Never sleep after creating a consumer to "make sure it is ready." If explicit readiness is needed, expose a signal from the fixture after consumer creation/start or use a controlled health probe.

## 4. Isolating Destinations per Test

### 4.1. Why Does a Fixed Queue Cause Cross-Test Pollution?

If every test shares `orders.test`, a timed-out test can leave persistent messages behind; the next test consumes stale messages and falsely passes. Under parallel runs, Test A can steal Test B's messages. Purging before tests only masks symptoms and risks wiping data another test is actively using.

Prefer **unique destinations per test**:

```text
it.orders.<build-id>.<test-run-id>.<uuid>
it.inventory.<build-id>.<test-run-id>.<uuid>
```

Destination names should use an `it.`/`test.` prefix, simple characters, no PII, and include a run ID/UUID to avoid collisions across parallel tests and CI retries. Prefixes aid traceability, though they do not enforce ownership by themselves.

```java
String runId = UUID.randomUUID().toString().replace("-", "");
String queueName = "it.billing." + runId;
String eventId = "evt-" + runId;
```

### 4.2. Selectors Do Not Replace Dedicated Queues

```java
String selector = "testRunId = '" + runId + "'";
JMSConsumer consumer = context.createConsumer(queue, selector);
```

Selectors only limit what messages a consumer sees. Unmatched old messages stay in the queue, consuming memory/store or getting consumed by broader consumers. Selectors do not isolate queues and are not a cleanup mechanism. If forced to share a queue, you need clear ownership, unique selectors, no unselective consumers, and synchronized cleanup; dedicated queues are still far better.

### 4.3. Topics Need Isolated Subscription Identities

- Non-durable subscribers receive events only while the subscription exists.
- Durable subscribers must have test-unique identities, typically including `clientID` and subscription name; reusing identities can make tests consume stale backlogs.
- Shared durable subscriptions in parallel tests need separate subscriptions per test run if isolation is the goal. Sharing one subscription makes tests compete for messages.
- Close consumers then unsubscribe test-owned durable subscriptions; never unsubscribe shared subscriptions.

JMS 1.1-style example:

```java
String suffix = UUID.randomUUID().toString().replace("-", "");
String clientId = "it-billing-" + suffix;
String subscription = "orders-" + suffix;

connection.setClientID(clientId); // before creating Session/consumer
MessageConsumer consumer =
    session.createDurableSubscriber(topic, subscription);
```

With JMS 2.x, you can use `JMSContext.createDurableConsumer(topic, subscription)`. Unsubscribe the exact subscription after closing the consumer; never delete subscriptions owned by shared environments.

### 4.4. Queue Provisioning Is the Fixture's Responsibility

`context.createQueue("it.billing.x")` creates a client-side destination handle; it **is not a portable command** guaranteeing a physical queue has been created on every broker.

| Broker | Provision | Cleanup |
|---|---|---|
| ActiveMQ Classic | Management/JMX `BrokerViewMBean.addQueue(name)` or permitted broker provisioning | After closing consumer, `BrokerViewMBean.removeQueue(name)` |
| Artemis | Management API creates address/queue with proper routing type; ANYCAST for competing consumers | Management API `destroyQueue(name)` or admin adapter |
| JMS `TemporaryQueue` | `Session.createTemporaryQueue()` or `JMSContext.createTemporaryQueue()` | `TemporaryQueue.delete()` or close owning connection |

In Artemis, queues belong to addresses and routing types; competing-consumer tests usually use **ANYCAST**. Never create a multicast queue if the test intends each message to go to a single worker. Even if destination auto-create is enabled, verify the resource actually exists and has matching auto-delete policies; never rely on defaults that change between versions.

## 5. Cleaning Up in the Right Order and with Clear Ownership

### 5.1. Teardown Lifecycle

```text
Create unique queue/subscription
              |
              v
       Publish and await
              |
              v
      Stop listener/producer
              |
              v
   Close consumer + JMSContext
              |
              v
 Verify consumerCount/inFlight = 0
              |
              v
 Delete only test-owned destination
              |
              v
       Record cleanup result
```

Close consumers before deleting queues to avoid races between running callbacks and management operations. If a listener runs async side effects, wait until side effects reach a terminal state before closing. Even when a test fails by timeout, still close resources in `finally`/`@AfterEach`; never leave connections open holding messages.

### 5.2. Permanent Queues vs. TemporaryQueue

`TemporaryQueue` works well for request/reply or private reply-to queues. It is created and owned by a connection; calling `delete()` or closing that connection cleans up the temporary destination per provider. However:

- Never use `TemporaryQueue` to test persistent backlogs across broker restarts.
- Never substitute it for durable application queues.
- Permanent queues must be deleted via management/admin APIs or the test broker's lifecycle.

### 5.3. Dedicated Admin Adapter for Fixtures

```java
interface QueueAdmin {
    void createQueue(String queueName) throws Exception;
    void deleteQueue(String queueName) throws Exception;
    QueueState inspect(String queueName) throws Exception;
}

record QueueState(long messageCount,
                  long deliveringCount,
                  long consumerCount) {}
```

`ClassicQueueAdmin` can use `BrokerView` MBean to add/remove queues and `QueueView` MBean to inspect state. `ArtemisQueueAdmin` uses the management API to create/delete queues and read `QueueControl`. Both adapters use **test-broker admin credentials**—never grant admin credentials to business code.

Pseudo-flow:

```java
String queue = uniqueQueueName();
queueAdmin.createQueue(queue);
try {
    runJmsAssertions(queue);
} finally {
    closeAllJmsResources();
    QueueState state = queueAdmin.inspect(queue);
    if (state.consumerCount() != 0 || state.deliveringCount() != 0) {
        throw new IllegalStateException("Queue still active: " + state);
    }
    queueAdmin.deleteQueue(queue);
}
```

This is the teardown structure; `closeAllJmsResources()` must close every resource opened by the test. If the test already threw an exception and cleanup also fails, preserve the original exception and attach the cleanup failure with `addSuppressed()` so the root cause is not hidden.

**Never use `purge()` in place of `deleteQueue()`.** Purging empties messages while leaving the destination behind; deleting removes the test-owned resource itself. Delete a queue only when certain it belongs to the current run.

### 5.4. Queue Management in Classic and Artemis

Classic `BrokerView` MBean typically uses the ObjectName:

```text
org.apache.activemq:type=Broker,brokerName=<broker-name>
```

`BrokerViewMBean.addQueue(String)` and `removeQueue(String)` are administrative operations; `removeQueue` deletes the destination along with its queued data. `QueueViewMBean` exposes `QueueSize`, `InFlightCount`, and `ConsumerCount` to inspect before cleanup. Invoke only on a lab broker after consumers/producers have closed.

Artemis uses its management API/JMX. Admin fixtures can invoke `destroyQueue(queueName)` on `ActiveMQServerControl` after confirming the queue carries the test prefix. When creating queues, use routing type `ANYCAST` for competing consumers; never delete shared addresses if other queues remain attached. MBean names and management API overloads can vary by version/deployment, so test the adapter against your exact Artemis version.

## 6. JUnit 5 Fixture: Create, Test, and Clean Up an Isolated Queue

Example test structure using the helpers above:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import jakarta.jms.ConnectionFactory;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class OrderQueueIT {
    private final ConnectionFactory factory = TestBroker.connectionFactory();
    private final QueueAdmin admin = TestBroker.queueAdmin();
    private final String user = TestBroker.user();
    private final String password = TestBroker.password();

    @Test
    void waitsForExpectedEventAndDeletesOnlyItsQueue() throws Exception {
        String runId = UUID.randomUUID().toString().replace("-", "");
        String queue = "it.orders." + runId;
        String eventId = "evt-" + runId;
        admin.createQueue(queue);

        Exception primaryFailure = null;
        try (AsyncQueueListener listener =
                 new AsyncQueueListener(factory, user, password, queue)) {
            TestPublisher.publish(factory, user, password,
                queue, eventId, "ORDER_CONFIRMED");
            ReceivedEvent received = listener.await(Duration.ofSeconds(5));
            assertEquals(eventId, received.eventId());
            assertEquals("ORDER_CONFIRMED", received.body());
        } catch (Exception failure) {
            primaryFailure = failure;
            throw failure;
        } finally {
            try {
                QueueState state = admin.inspect(queue);
                if (state.consumerCount() != 0 ||
                        state.deliveringCount() != 0) {
                    throw new IllegalStateException(
                        "Destination still active: " + state);
                }
                admin.deleteQueue(queue);
            } catch (Exception cleanupFailure) {
                if (primaryFailure != null) {
                    primaryFailure.addSuppressed(cleanupFailure);
                } else {
                    throw cleanupFailure;
                }
            }
        }
    }
}
```

`TestBroker`, `QueueAdmin`, `QueueState`, `AsyncQueueListener`, and `TestPublisher` are test-project helpers. The example highlights resource ownership order; the admin adapter should explicitly define behavior if a queue does not exist (idempotent delete or classified error).

In Spring Boot, fixtures can be packaged as a JUnit extension or `@BeforeEach`/`@AfterEach` methods while keeping the same rules: every test gets a unique run ID, consumers close before deletion, only fixture-created destinations are deleted, and cleanup errors never mask the original test failure.

## 7. Waiting for Business Side Effects and Testing Idempotency

Receiving a JMS message is not enough when the integration test aims to verify that a service processes the message. Wait for the **durably persisted** state:

```java
@Test
void listenerUpdatesProjectionEventually() {
    String eventId = publishOrderEventToUniqueQueue();

    await()
        .alias("projection for " + eventId)
        .pollInterval(Duration.ofMillis(100))
        .atMost(Duration.ofSeconds(10))
        .untilAsserted(() -> {
            OrderProjection projection =
                repository.findByEventId(eventId).orElseThrow();
            assertEquals("CONFIRMED", projection.status());
            assertEquals(eventId, projection.lastEventId());
        });
}
```

The repository must query from a transaction/connection that can see the listener's commit; never hold an older DB snapshot from an open test transaction.

When a listener updates a DB and then ACKs the message:

- JMS local transactions do not automatically commit the DB.
- Default `@Transactional` may point to the DB transaction manager rather than a JMS transaction manager.
- Without XA/JTA, DB commit succeeding while JMS ACK fails can trigger redelivery.
- Tests should verify idempotency by event ID: delivering the same event again must not create two business records/side effects.

Do not assert callback count equals 1 as a proxy for exactly-once. Assert a single business record and the final state keyed by event ID.

## 8. Running in Parallel and Preventing Leftover Data from Prior Runs

| Resource | Rule for parallel runs |
|---|---|
| Queue | Unique per test method/run; never use a fixed queue |
| Durable topic subscription | Unique `clientID` + subscription name |
| Event | Unique `eventId`; `runId` property for tracing |
| Database | Separate schema/tenant/partition or isolated test data keys |
| Broker admin | No wildcard deletes; explicit ownership |
| ConnectionFactory | Reusable per provider contract; each test creates its own `JMSContext`/Session |

`JMSContext` and `Session` must never be shared concurrently across test threads. You can reuse a fixture-managed factory, yet each test creates its own context/session.

CI may retry on the same broker and persistence volume. Include `buildId` + `retryId` + `UUID`; if sweeping stale resources after a killed CI job:

1. Select only queues matching the test prefix owned by that pipeline.
2. Check age, owner/run metadata, and zero active consumers.
3. Write the list of queues scheduled for deletion to a log artifact.
4. Delete each specific queue via the admin API; report cleanup failures.

Never sweep wildcard `it.>` on a broker shared across pipelines without leases/ownership. A name prefix alone does not prove ownership.

### Drain Messages or Delete the Destination?

| Purpose | Action |
|---|---|
| Test owns dedicated queue, run finishes | Close consumers then delete queue via admin API |
| Test uses `TemporaryQueue` | Call `TemporaryQueue.delete()` or close owning connection |
| Remove only this run's messages from a shared queue | Consume/ACK by selector or approved filtered operation |
| Shared queue with multiple owners | Never purge; split queues/namespaces |
| Test-created durable topic subscription | Close consumer then unsubscribe that exact identity |
| Ephemeral test broker container torn down | Discard data directory with container; never touch shared brokers |

Database rollbacks do not roll back messages on the broker unless a distributed transaction is configured. Conversely, deleting a queue does not roll back database side effects already written by a listener.

## 9. Diagnosing Timeouts and Cleanup Failures

| Symptom | Common cause | Investigation |
|---|---|---|
| Future times out, queue still has message | Consumer not started, wrong selector, listener disconnected | Destination, consumer count, auth, and event ID |
| Future times out, queue empty | Producer sent to wrong broker/destination, stolen by another consumer, TTL/expiry, or non-durable topic | Broker URL, message ID, expiry, subscriber identity |
| Passes alone, fails in parallel | Shared queue/subscription or colliding event IDs | Unique queue/subscription and DB namespace |
| Receives old message | Persistent queue reused across CI retry | Unique destination/run ID |
| Cleanup reports queue still has consumers | Listener not closed or callback still executing | Close resources, wait for callback completion |
| Delete queue fails | Management policy, active consumer, or different broker | Inspect consumer/in-flight; never force delete without clear owner |
| Test loses message after callback | `AUTO_ACKNOWLEDGE` ACKed when callback finished | Isolated queue; use transacted/client-ack when testing ACK semantics |
| Awaitility waits too long | Missing `atMost`, unbounded condition | Always set timeout; ignore only expected transient errors |
| Broker ready yet test receives nothing | Port open before security/destinations ready | Layer-appropriate readiness and ACL/destination checks |
| CI cleanup deletes another test's queue | Wildcard sweep without owner boundary | Run ID, lease, delete specific queues |

Every test should log `testRunId`, broker product/version, destination/subscription, `eventId`, `JMSMessageID` if available, publish/receive/commit/cleanup timestamps, exception causes, and queue state before teardown. Never log passwords or full sensitive payloads.

## 10. Acceptance Checklist

- [ ] Every async condition uses a finite deadline; sleep is never used for synchronization.
- [ ] Listeners register and `JMSContext.start()` runs before publishing; topic tests create subscriptions before events.
- [ ] Tests wait on real conditions—received message or committed business state—keyed by event ID.
- [ ] Queues/topic subscriptions have per-run identities; parallel tests never steal messages.
- [ ] `createQueue()` is not mistaken for a portable command provisioning physical queues.
- [ ] Each test cleans up only destinations owned by its fixture.
- [ ] Consumers/contexts close before deleting queues or unsubscribing durable subscriptions.
- [ ] Permanent queues are deleted via management adapters; `TemporaryQueue` follows JMS lifecycle.
- [ ] Never purge wildcards, DLQs, shared queues, or production destinations.
- [ ] CI retries generate new run IDs; stale resource sweeps verify owner, age, and audit logs.
- [ ] Timeout/cleanup failures report run ID, destination, event ID, and broker state.
- [ ] Tests verify idempotent side effects under redelivery rather than assuming exactly-once callbacks.

**Conclusion:** Stable JMS tests require **waiting for real conditions with deadlines**, **isolating queues/subscriptions per test**, and **cleaning up owned resources only after consumers close**. `CompletableFuture`, `receive(timeout)`, and Awaitility handle different wait shapes; unique destinations paired with admin adapters prevent stale messages and parallel cross-contamination.

## Official Documentation

1. [Jakarta Messaging 3.1 — JMSContext](https://jakarta.ee/specifications/messaging/3.1/apidocs/jakarta.messaging/jakarta/jms/jmscontext): creating consumers, starting context, closing, and session modes.
2. [Jakarta Messaging 3.1 — JMSConsumer](https://jakarta.ee/specifications/messaging/3.1/apidocs/jakarta.messaging/jakarta/jms/jmsconsumer): `receive(timeout)`, `setMessageListener`, and close.
3. [Jakarta Messaging 3.1 — TemporaryQueue](https://jakarta.ee/specifications/messaging/3.1/apidocs/jakarta.messaging/jakarta/jms/temporaryqueue): lifecycle and `delete()`.
4. [Apache ActiveMQ Classic — JMX](https://activemq.apache.org/components/classic/documentation/jmx): `BrokerView` MBean, destination management, and admin permissions.
5. [Apache ActiveMQ Classic — How Do I Find the Size of a Queue?](https://activemq.apache.org/components/classic/documentation/how-do-i-find-the-size-of-a-queue): `QueueSize`, `InFlightCount`, `ConsumerCount`, and queue inspection.
6. [Apache Artemis — Management](https://artemis.apache.org/components/artemis/documentation/latest/management.html): `ActiveMQServerControl`, `QueueControl`, creating/destroying queues, and metrics.
7. [Apache Artemis — Address Model](https://artemis.apache.org/components/artemis/documentation/latest/address-model.html): addresses, ANYCAST/MULTICAST, queue lifecycle, and auto-create/delete settings.
8. [Awaitility — Usage](https://github.com/awaitility/awaitility/wiki/Usage): `await()`, `atMost`, polling intervals, and `untilAsserted`.
