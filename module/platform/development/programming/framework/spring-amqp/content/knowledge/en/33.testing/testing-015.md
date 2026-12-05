# Isolating Queues, Data, and Resources Between Test Runs

## 1. The Problem: Correct Tests Whose Results Change Based on Execution Order

In the **Testing** chapter of **Spring AMQP**, we test asynchronous flows using `RabbitTemplate`, `@RabbitListener`, exchanges, queues, bindings, acknowledgements, retries, and dead-lettering. These components hold **state outside the JVM**. When multiple tests share resources without isolation rules, a test can pass in isolation yet fail intermittently when run as part of the full suite or in parallel in CI.

For example, tests `A` and `B` both send to queue `orders.paid.test`:

1. Test A publishes `OrderPaid(A-101)`, yet the listener processes slowly.
2. Test A times out and exits; **A's message remains in the queue**.
3. Test B starts, publishes `OrderPaid(B-202)`, and calls `RabbitTemplate.receive()`.
4. Test B may pull **A's message**, or A's still-active listener may steal B's message.
5. If B only checks "a message arrived", the test passes while inspecting the wrong data. If B checks the exact ID, the test fails depending on execution order.

Another leak occurs when an earlier test routes a failed message into a dead-letter queue, tricking a later test into thinking its error handling produced that DLQ entry. Databases can also retain an old `eventId`, causing idempotency logic in the next test to ignore a valid message.

**Lesson goal:** Every test run must know precisely **which queues/exchanges/bindings it owns, which messages it produced, which business rows it may mutate, and who is responsible for cleanup**. Once finished, it must never affect another run.

### After This Lesson, You Will Be Able To

- Choose isolation at the **test method**, **test class**, **test suite/CI worker**, or **container/broker** level.
- Generate unique resource names and routing so producers/consumers never read the wrong messages.
- Configure Spring Boot Testcontainers, `@ServiceConnection`, `RabbitAdmin`, and required components for testing real RabbitMQ.
- Manage the lifecycle of listeners, connections, queues, bindings, retry queues, DLQs, and database fixtures.
- Avoid misconceptions around `exclusive`, `autoDelete`, `purgeQueue`, `@Transactional`, and Spring test context caching.
- Write tests with clear deadlines that tolerate asynchronous processing times and run safely in parallel.

## 2. Three Isolation Axes: Infrastructure, Messages, and Business State

Using distinct `eventId`s alone is **not enough** when two tests share a queue with competing consumers. Conversely, using separate queues can still fail if a shared database holds colliding data.

| Axis | Resources to Consider | Risk Without Isolation |
|---|---|---|
| **RabbitMQ topology** | Exchanges, queues, bindings, virtual hosts, DLX/DLQs, retry queues | Messages misroute; stale bindings persist; noisy DLQs |
| **Messages / correlation** | `eventId`, `messageId`, `correlationId`, routing keys, order IDs, headers | Test B consumes A's event; retries look like fresh business work |
| **Business state** | Database rows, idempotency/inbox, outbox, caches, object storage | Leftover rows from prior tests cause duplicates/no-ops or wrong assertions |
| **Runtime** | `@RabbitListener` containers, connections/channels, schedulers, thread pools | Old consumers steal messages, or reconnect/redeclare after cleanup |
| **Environment** | RabbitMQ containers, PostgreSQL containers, Spring contexts, CI workers | Queues/DBs from multiple test classes or CI jobs collide |
| **Observability** | Logs, metrics, trace IDs, retry counters | Tests count outcomes from another run, masking root causes |

```mermaid
flowchart TB
    RUN["Test run: runId / caseId"] --> NS["Dedicated namespace"]
    NS --> EX["Dedicated exchange + routing key"]
    NS --> Q["Dedicated main queue"]
    NS --> DLQ["Dedicated DLX / DLQ"]
    RUN --> DATA["Dedicated eventId / orderId / DB rows"]
    RUN --> LIFE["Consumer + connection + cleanup"]
    EX --> Q
    Q -. "reject / dead-letter" .-> DLQ
    Q --> LIFE
    LIFE --> DATA
```

**Core invariant:** A test may only **consume, delete, purge, and assert on resources it owns**, unless explicitly designed to test a shared environment.

## 3. Choosing the Right Isolation Boundary

| Scope | Isolation Approach | Advantages | Watch Out For |
|---|---|---|---|
| Per **method** | Unique exchange/queue/binding/routing key + unique IDs per method | Flexible parallel runs without booting a broker per test | Static listeners in Spring context need dynamic management |
| Per **class** | Dedicated RabbitMQ container and topology per class, fresh fixtures per method | Good balance of speed and independence | Do not parallelize methods sharing a queue if they both consume |
| Per **test suite** | One container or vhost per suite, namespaced per class/test | Lower startup overhead | Strict cleanup required; context/process may be reused |
| Per **CI worker / job** | Isolated broker/vhost/DB per job ID | Zero cross-pipeline interference | Higher infra cost; manage quotas and cleanup on killed jobs |
| Per-test **broker/container** | Testcontainers lifecycle per method | Highest isolation; great for fault injection | Slow, CPU/RAM heavy; not the default for every test |

**Practical recommendation:** mocked unit tests need no broker; real-broker integration tests should use a **dedicated container per test class** and **unique queue/exchange names per test method** when using `RabbitTemplate.receive()`. For long-lived started listener containers with fixed subscriptions, prefer **per-class queues**, sequential execution, or dynamically managed listeners with clear lifecycles. Reserve per-test brokers for restarts, partitions, disk alarms, or broker config changes.

## 4. Naming Conventions to Prevent Collisions

Instead of pointing every test at `orders.paid.queue`, build a namespace combining purpose and a unique token:

```text
it.<test-type>.<random-suffix>.<resource>

it.routing.a93b...ex
it.routing.a93b...main
it.routing.a93b...dlq
it.routing.a93b...retry
```

Names should be generated **once per test run** and retained for cleanup and diagnostic logging. For longer-lived test queues, include suite/run IDs for traceability, while avoiding overly long names or sensitive data.

```java
import java.util.UUID;

public final class AmqpTestNames {
    private final String prefix;

    public AmqpTestNames(String scenario) {
        if (!scenario.matches("[a-z][a-z0-9-]{1,24}")) {
            throw new IllegalArgumentException("Unsafe scenario name");
        }
        String random = UUID.randomUUID().toString().replace("-", "");
        this.prefix = "it." + scenario + "." + random;
    }

    public String exchange() { return prefix + ".exchange"; }
    public String queue() { return prefix + ".queue"; }
    public String dlx() { return prefix + ".dlx"; }
    public String dlq() { return prefix + ".dlq"; }
    public String retryQueue() { return prefix + ".retry"; }
    public String routingKey() { return prefix + ".event"; }
    public String eventId() { return prefix + ".evt"; }
}
```

This uses a UUID with negligible collision probability, ideal for test isolation; avoid `System.currentTimeMillis()` or `Thread.currentThread().getId()` alone when multiple processes run concurrently. If strict naming standards cap length, hash/truncate safely while never allowing two tests to share a namespace.

**Stay consistent:** Every component of a test must share that `AmqpTestNames` instance. Renaming only the queue while reusing a shared routing key on a shared exchange can cause **one publish to fan out into another test's queue** if multiple bindings share that key.

## 5. Understanding `durable`, `exclusive`, `autoDelete`, and Cleanup Accurately

RabbitMQ provides options for short-lived queues, though each carries distinct semantics:

| Attribute | Meaning | Solves Full Isolation Alone? |
|---|---|---|
| `durable=true` | Queue definition survives broker restarts | No; leftover queues can pollute subsequent tests |
| `exclusive=true` | Queue binds to the **declaring connection**; other connections cannot use it; deleted when that connection closes | Unsuitable when admin/publisher/listener use different connections |
| `autoDelete=true` | Queue is deleted after **at least one consumer** subscribed and the last consumer leaves | Does **not** auto-delete queues accessed only via `basic.get`/polling |
| `x-expires` / queue TTL | Idle queue deleted after configured inactivity | Fallback cleanup only; does not replace timely test teardown |
| Explicit delete via `AmqpAdmin.deleteQueue(...)` | Tells broker to delete the exact owned queue | Must ensure consumers stopped and the test owns the name |

RabbitMQ recommends **exclusive, server-named** queues for single-connection temporary/reply-to usage. However, in tests where producer and listener use separate connections, `exclusive` easily causes `RESOURCE_LOCKED`. Never blindly add `exclusive=true` "to be safe".

**Common oversight:** `RabbitTemplate.receive(queue)` pulls a single message on demand rather than registering a long-lived consumer like `@RabbitListener`. An `autoDelete` queue that **never had a consumer** is not guaranteed to vanish when the test ends. Use unique names and explicit deletion in `finally`. Additionally, modern RabbitMQ versions restrict/deprecate **non-durable, non-exclusive** classic queues; the example below intentionally uses durable queues with **controlled deletion** to avoid version-dependent transient-queue behavior.

Never delete production queues or another test's queues just because they start with `it.`. Delete only **the exact names created and saved by the current test run**.

## 6. Isolated Integration Test: Testcontainers + Per-Method Topology

When verifying that the broker truly routes via exchanges and bindings, use RabbitMQ Testcontainers with Spring Boot. The example uses:

- JUnit Jupiter;
- Spring Boot with `spring-boot-starter-amqp` and `spring-boot-starter-test`;
- `spring-boot-testcontainers`, Testcontainers RabbitMQ/JUnit modules per BOM;
- A RabbitMQ container with **dynamically** mapped ports.

Maven dependency example (exact Testcontainers versions and artifact IDs depend on the BOM major version):

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-testcontainers</artifactId>
    <scope>test</scope>
</dependency>
<!-- Pick the exact Testcontainers RabbitMQ and JUnit Jupiter artifacts
     matching your project's major version/BOM (1.x differs from 2.x). -->
```

### 6.1. A Test Without Competing Listeners

This example sends through a **real exchange and binding** and pulls from the method's own queue. Because no `@RabbitListener` subscribes to that queue, `RabbitTemplate.receive()` never loses messages to a competing consumer.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.AmqpAdmin;
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
@SpringBootTest
class PerTestQueueIsolationIT {

    @Container
    @ServiceConnection
    static final RabbitMQContainer rabbit = new RabbitMQContainer(
            DockerImageName.parse("rabbitmq:4.1-management"));

    @Autowired AmqpAdmin admin;
    @Autowired RabbitTemplate template;

    @Test
    void sendsAndReceivesOnlyThroughOwnedQueue() {
        AmqpTestNames names = new AmqpTestNames("routing");
        DirectExchange exchange =
                new DirectExchange(names.exchange(), true, false);
        Queue queue = QueueBuilder.durable(names.queue()).build();
        Binding binding = BindingBuilder.bind(queue)
                .to(exchange).with(names.routingKey());

        try {
            admin.declareExchange(exchange);
            admin.declareQueue(queue);
            admin.declareBinding(binding);

            String payload = names.eventId() + "|order-1|PAID";
            template.convertAndSend(
                    names.exchange(), names.routingKey(), payload);

            Message received = template.receive(names.queue(), 5_000);
            assertNotNull(received, "Message never reached owned queue");
            assertEquals(payload, new String(
                    received.getBody(), StandardCharsets.UTF_8));
        } finally {
            // Delete this test's own resources, even when assertions fail.
            admin.deleteQueue(names.queue());
            admin.deleteExchange(names.exchange());
        }
    }
}
```

**Execution requirements:** the Spring context must provide `AmqpAdmin`/`RabbitAdmin` and `RabbitTemplate`; Spring Boot creates them when the corresponding dependencies/configs are present. `@ServiceConnection` injects connection details from the container in supported Spring Boot versions (3.1+). If not using `@ServiceConnection`, pass dynamic host/port/credentials via `@DynamicPropertySource`. Testcontainers requires a working Docker/compatible runtime locally and in CI.

**What this test proves:** the exchange exists, the binding matches the routing key, the message reaches the test queue, and payloads are unmixed. It does **not** test `@RabbitListener`, retries, acks under failure, or database transactions; those belong to separate tests.

**Cleanup note:** if the broker crashes mid-test, `deleteQueue/deleteExchange` in `finally` will also fail. In production-grade suites, log cleanup failures and let Testcontainers destroy its **owned test container** at the end of the class. Never swallow deletion errors and silently assume resources are clean.

### 6.2. Isolation Between Two Parallel Tests

Two methods can run in parallel when **both** generate distinct namespaces as shown and share no listeners:

```text
test A:
  exchange = it.routing.A.exchange
  queue    = it.routing.A.queue
  key      = it.routing.A.event

test B:
  exchange = it.routing.B.exchange
  queue    = it.routing.B.queue
  key      = it.routing.B.event

A publish -> only A queue
B publish -> only B queue
```

If you must use a **shared exchange to test a specific feature**, use **per-test routing keys** and exact bindings, verifying no wildcard/topic binding accidentally matches both messages. With a `fanout` exchange, changing the routing key is **not enough**, because fanout ignores routing keys; declare separate exchanges or use separate brokers/vhosts.

## 7. With `@RabbitListener`: The Queue Must Exist Before the Container Subscribes

A listener like:

```java
@RabbitListener(queues = "orders.paid.test")
public void handle(String body) {
    // ...
}
```

always subscribes to the same queue name and easily contends across tests. To isolate **per test class**, declare a randomized queue bean inside `@TestConfiguration` and reference it via SpEL:

```java
import java.util.UUID;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;

@TestConfiguration(proxyBeanMethods = false)
class IsolatedListenerQueueConfiguration {
    @Bean
    Queue isolatedListenerQueue() {
        String name = "it.listener." + UUID.randomUUID();
        return QueueBuilder.durable(name).build();
    }
}
```

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class IsolatedListener {
    @RabbitListener(
            id = "isolatedListener",
            queues = "#{@isolatedListenerQueue.name}")
    void onMessage(String payload) {
        // Process using the fake/spy/DB fixture for this exact test context.
    }
}
```

This is an **illustrative configuration snippet** for a test context importing `IsolatedListenerQueueConfiguration` and declaring the queue bean before listener startup. When testing real exchange routing, also declare the exchange/binding using that class's namespace.

**Spring test context cache trap:** Spring Test may **reuse an `ApplicationContext`** across multiple test classes with matching configurations. The `isolatedListenerQueue` bean is created **once per context**, not once per `@Test` or per class. When per-class separation is required, make test context configurations genuinely distinct or use `@DirtiesContext(classMode = AFTER_CLASS)` while weighing startup costs. Never label something "per-class isolation" just because a bean uses `UUID.randomUUID()`.

### 7.1. Never Delete a Queue While a Listener Is Subscribed

If a test deletes a queue while the listener is running, the container may detect the missing queue and **attempt to reconnect/redeclare**, leaving unexpected queues for the next test. Proper shutdown sequence:

1. Stop publishing and wait for the test's messages to finish or capture diagnostic state.
2. Look up the container via `RabbitListenerEndpointRegistry`, call `stop()`, and wait for actual stop completion via its callback/lifecycle.
3. Confirm no in-flight deliveries remain for that listener.
4. Only then delete test-owned queues, DLQs, exchanges, and bindings.
5. Close the Spring context/connection within scope; never stop a listener shared by other tests.

```java
import org.springframework.amqp.rabbit.listener.MessageListenerContainer;
import org.springframework.amqp.rabbit.listener.RabbitListenerEndpointRegistry;

MessageListenerContainer container =
        registry.getListenerContainer("isolatedListener");
if (container != null) {
    container.stop();
}
// After confirming the consumer stopped and no in-flight work remains:
// admin.deleteQueue(ownedQueueName);
```

This belongs in test setup/teardown and does not yet show awaiting async stop completion or checking broker consumer counts. If tests share a container/registry, **never stop a production-style listener shared by other tests**. The cleanest solution remains dedicated test contexts, queues, and containers.

## 8. Isolating DLQs, Retry Queues, and Unacked Messages

A failure test touches more than just the main queue. When a message is rejected, nacked, exhausts retries, or enters TTL-based retries, it can land in a **DLQ or retry queue** after the test has timed out.

Example isolated failure topology:

```text
it.fail.<id>.exchange
     |
     +-- key event --> it.fail.<id>.main
                            |
                            +-- reject(no requeue)
                                  |
                                  v
                         it.fail.<id>.dlx
                                  |
                                  +-- key failed --> it.fail.<id>.dlq
```

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;

AmqpTestNames names = new AmqpTestNames("failure");
DirectExchange input = new DirectExchange(
        names.exchange(), true, false);
DirectExchange dead = new DirectExchange(
        names.dlx(), true, false);

Queue main = QueueBuilder.durable(names.queue())
        .deadLetterExchange(names.dlx())
        .deadLetterRoutingKey("failed")
        .build();
Queue dlq = QueueBuilder.durable(names.dlq()).build();

// Use the same admin from the test context:
admin.declareExchange(input);
admin.declareExchange(dead);
admin.declareQueue(main);
admin.declareQueue(dlq);
admin.declareBinding(BindingBuilder.bind(main)
        .to(input).with(names.routingKey()));
admin.declareBinding(BindingBuilder.bind(dlq)
        .to(dead).with("failed"));
```

This setup snippet belongs inside a test or fixture class, saving the generated names for teardown. After publishing a malformed message, **wait for that exact event ID to appear in the test's own DLQ**, instead of asserting `DLQ message count > 0` on a shared queue. If a consumer is actively subscribed to the DLQ, never call `RabbitTemplate.receive()` at the same time expecting to read the record reliably.

### 8.1. Why Purging Is Not Isolation

`AmqpAdmin.purgeQueue(queue, false)` deletes **ready** messages at the instant of the purge; it does not replace stopping publishers/consumers or prevent unacked deliveries from redelivering later. Neither can it stop a delayed/retry message arriving after the purge. If another test shares the queue, your purge deletes its data.

**Never call `purgeQueue("orders.paid")` in `@BeforeEach` on a shared environment.** The right way is giving the test a fresh queue; afterward, stop consumers and **delete that exact queue**. When deliberately testing purge behavior itself, use an isolated queue, state preconditions clearly, and verify evidence.

### 8.2. State That Persists Even When `ready=0`

| State | Why It Can Break the Next Run |
|---|---|
| `messages_unacknowledged > 0` | Old consumer is still processing; when connection closes, message may requeue |
| Messages in DLQ | Next test may mistake stale failures for its own |
| Delayed/retry messages | Can re-enter the queue after the next test starts |
| Pending publisher confirms | Old producer may retry the same event after timeout |
| Spring container still running | Consumer may reconnect and re-subscribe |
| Queue declarations managed by `RabbitAdmin` | Spring context reconnect may redeclare deleted resources |

To prevent these issues, rely on **dedicated namespaces and lifecycles** rather than a point-in-time queue-count check.

## 9. Isolating Database Data, Idempotency, and Outbox

Suppose a consumer processes `PaymentRecorded(eventId, orderId)` and writes `processed_events` so balances aren't updated twice. If Test A writes `eventId=evt-1` and Test B also uses `evt-1`, the consumer may treat Test B's event as a **valid duplicate**.

Generate unique IDs per method:

```java
String suffix = UUID.randomUUID().toString();
String eventId = "it-event-" + suffix;
String orderId = "it-order-" + suffix;
```

When a test **intentionally tests replay/duplicates**, reuse the **same `eventId` across retries within that test**, rather than minting a new ID per attempt.

### 9.1. Do Not Rely Solely on `@Transactional` on the Test Method

`@Transactional` on a JUnit test normally rolls back changes executed on the **test thread**. However, `@RabbitListener` runs on a **different thread** with its own database transaction. Once the listener commits, a test-thread rollback **does not roll back** the consumer's writes. Therefore:

- Use a dedicated database Testcontainer per class/suite or **separate schemas/databases** when strict isolation is required.
- Generate unique `orderId`, `eventId`, and fixture rows per test.
- Wait for the consumer to commit and finish; delete rows **matching the test's IDs** during teardown.
- Use real unique constraints and transactions to test idempotency/race conditions, not just mocked repositories.
- Clean up outbox/inbox rows, side-effect tables, and associated caches/test sinks.

Example data plan:

```sql
-- Illustrative schema; in a real system, also check FKs and dependent tables.
SELECT COUNT(*)
FROM processed_events
WHERE event_id = :owned_event_id;

SELECT status
FROM orders
WHERE order_id = :owned_order_id;

-- Teardown deletes only rows belonging to this test after the consumer stops.
DELETE FROM processed_events WHERE event_id = :owned_event_id;
DELETE FROM orders WHERE order_id = :owned_order_id;
```

**Never** run `TRUNCATE processed_events` or unconditional `DELETE FROM orders` when multiple tests share a database. With foreign keys, triggers, or audit tables, follow a consistent cleanup order—or simply spin up a **fresh database/schema** per major test environment.

### 9.2. Caches, Schedulers, and Other Data Sources

Thorough testing may require isolating Redis keys, test files, S3 prefixes, mock HTTP server state, scheduled outbox relays, dead-letter replay jobs, and in-memory metrics. A listener still running after an assertion can write to the database or cache **after teardown**; cleanup order must follow lifecycle dependencies:

```mermaid
flowchart TD
    A["Stop test-owned publishing and schedulers"] --> B["Await or record in-flight work"]
    B --> C["Stop dedicated listener/consumer"]
    C --> D["Confirm no delayed processing remains"]
    D --> E["Clean up queue, DLQ, binding/exchange"]
    E --> F["Clean up DB/cache/outbox by namespace"]
    F --> G["Close test-owned context/container"]
```

When you cannot guarantee other tests aren't running concurrently, separate resources rather than trying to wipe shared state quickly.

## 10. Isolating Spring Test Contexts, Testcontainers, and CI

### 10.1. Container Lifecycle vs. Spring Context Lifecycle Mismatch

With `@Container static RabbitMQContainer`, Testcontainers typically scopes the broker to the **test class**. Meanwhile, Spring TestContext can **cache the `ApplicationContext`** after the class finishes. If the next class reuses a cached context whose connection details or beans point to the previous **stopped** container, unexpected connection failures happen.

Therefore:

1. For test classes owning a dedicated container, ensure **context lifecycle matches**, e.g. `@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)` when full isolation is required.
2. When deliberately sharing one broker across classes for speed, manage the container at suite scope and keep it alive until **every context using it** has stopped.
3. Do not enable `withReuse(true)` as a default in CI: reused containers can carry leftover state between runs.
4. Never assume each `@SpringBootTest` gets a brand-new context; classes with identical config share beans/listeners.

```java
import org.springframework.test.annotation.DirtiesContext;

@DirtiesContext(
        classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class ContextIsolatedIntegrationTest {
    // Combine with @SpringBootTest, @Testcontainers, and dedicated topology.
}
```

`@DirtiesContext` incurs startup overhead; apply it only when lifecycle semantics require it, never on every unit test. It also **does not delete** durable exchanges/queues on a shared broker; RabbitMQ resources must still be cleaned up by ownership.

### 10.2. When Multiple CI Workers Run in Parallel

| Scenario | How to Prevent Collisions |
|---|---|
| Two workers both hit `localhost:5672` | Give each worker its own Testcontainers broker with dynamic port mapping |
| Two jobs share a test RabbitMQ server | Separate vhosts or broker namespaces, scoped credentials, unique queue/exchange names |
| Broker-restart tests | Use a **dedicated** broker for fault injection; never restart a shared broker |
| Two suites share a database | Separate databases/schemas or key prefixes scoped by `runId` |
| Two classes share `ApplicationContext` | Align lifecycles or intentionally differentiate context configs |
| Parallel tests in one JVM via JUnit parallel | Never share mutable queues/listeners/in-memory fakes without synchronization |

Within a shared **virtual host**, any user with broad permissions can still see all queues; separate vhosts both isolate resource names and restrict permissions. Creating/deleting vhosts requires admin rights and adds overhead, so in practice teams often use **a dedicated broker or vhost per CI job**, plus per-test queues for intra-job parallelism.

### 10.3. Connection Names and Diagnostic Logs

Attach test run ID, test case ID, and event ID safely to logs/metrics, while never logging passwords or tokens inside RabbitMQ URLs. With Testcontainers, log the image version, mapped port (if non-sensitive), test class, and queue namespace for debugging. Never dump full message bodies containing PII into failure reports.

## 11. Asynchronous Testing: Wait on Conditions, Never Fixed Sleeps

A test may route properly while the consumer simply needs time to process. `Thread.sleep(1000)` neither guarantees enough time in CI nor finishes promptly when processing completes early.

```java
// PRONE TO FLAKINESS:
publisher.publish(event);
Thread.sleep(1000);
assertEquals("PAID", repository.findStatus(orderId));
```

Replace it with a condition bounded by a clear deadline, such as **Awaitility** (add the matching test dependency):

```java
import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.time.Duration;

publisher.publish(event);

await().atMost(Duration.ofSeconds(15))
        .pollInterval(Duration.ofMillis(100))
        .untilAsserted(() ->
                assertEquals("PAID", repository.findStatus(orderId)));
```

**Wait for durable outcomes**, not just listener entry. If a listener counts down a latch before the DB commits, the test can pass right before the transaction rolls back.

### 11.1. Never Use `receive` to "Peek at a Queue" with an Active Listener

If a `@RabbitListener` is consuming that queue, `RabbitTemplate.receive(queue)` competes for messages. You can accidentally steal the test message and cause false failures. Instead:

- Inspect the database/event sink/spy by correlation ID.
- Bind a separate observation queue if the contract requires **a copy** of the event (which is a separate routing test, not stealing from the main queue).
- When inspecting exact queue contents directly, **do not start competing listeners**.

### 11.2. Failures Need Sufficient Yet Safe Diagnostics

On timeout, log test class, `runId`, `eventId`, queue name, retry attempts, consumer count, queue depth, DLQ depth, and relevant DB state. Never dump raw payloads/tokens or sensitive DLQ contents into CI logs.

A failing test must reveal **what evidence is missing**: missing binding, zero consumers, routed to DLQ, DB rollback, or timeout. "Expected true but was false" is useless for diagnosing async bugs.

## 12. Truly Isolated Scenario: Retries, DLQ, and Database

Suppose two integration tests run concurrently:

**Test A — happy path**

- Create `AmqpTestNames("paid-ok")` with dedicated exchange/queue/binding.
- Generate fresh `eventId` and `orderId` in the DB.
- Publish `OrderPaid`, wait for `PAID` status.
- Assert exact IDs, never using total queue message count across queues as proof.
- Stop A's listener, clean up A's topology and rows.

**Test B — poison message**

- Create `AmqpTestNames("paid-invalid")` with dedicated main queue, DLX, and DLQ.
- Publish a schema-invalid event with B's `eventId`.
- Once the listener rejects without requeue, wait for **B's exact ID** in B's DLQ.
- Assert zero DB side effects and no infinite retries.
- Stop B's listener and clean up both retry queue and DLQ.

Because both tests use **distinct queues, bindings, IDs, and rows**, they have zero reason to compete for messages. If both share one Spring context, ensure **each distinct listener binds strictly to its own queue**—never leave an active production-style `@RabbitListener(queues = "orders.paid.queue")` reading test messages by mistake.

### Isolation Test Matrix

| Scenario | Failure Symptom If Poorly Isolated | Expected Evidence |
|---|---|---|
| Run each test alone vs. together | Fails only when run together | Identical outcomes in both modes |
| Reorder tests A and B | B receives stale message from A | Zero cross-talk, exact event IDs |
| Run parallel within same JVM | Two listeners steal each other's messages | Independent queue/DB namespaces |
| Run two CI jobs simultaneously | `PRECONDITION_FAILED` or queue hijacking | Separated brokers/vhosts/ports and names |
| Test A times out with late retry | DLQ B receives A's error | Retries/DLQs scoped to A's namespace |
| Restart broker in fault test | Test B loses connection | Fault test uses a dedicated broker |
| Test A commits DB then tears down | Test B sees duplicate | Separate rows/events, ID-scoped cleanup |
| Test aborts abnormally | Leftover resources linger | Container teardown or fallback TTL/quotas |

## 13. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Pointing every test at `myapp.test.queue` | Messages mix; order-dependent tests | Dedicated queue/routing namespace |
| Renaming queues while sharing a routing key on a fanout exchange | One event hits multiple tests | Dedicated exchange or dedicated vhost/broker |
| Relying on `autoDelete` to clean up polling queues | Queues that never had consumers linger | Explicit `deleteQueue`, fallback queue TTL |
| Using `exclusive=true` across separate admin and listener connections | `RESOURCE_LOCKED` | Use `exclusive` only with single-connection ownership |
| Calling `purgeQueue` before every test on a shared broker | Deletes other tests' messages; misses unacked | Never purge shared queues; create dedicated queues |
| Generating a UUID in a Spring bean thinking every test gets a fresh queue | Context caching reuses the same bean | Align real lifecycles: per-method queues or per-class contexts |
| Deleting a queue while a listener is running | Container reconnects/redeclares; messages lost | Stop listener, await in-flight, then clean up |
| Rolling back `@Transactional` on test expecting consumer rollback | Listener thread already committed separately | DB namespaces, row cleanup, real transactions |
| Checking only `queue_count=0` | Messages still sit in DLQ, unacked, retry, or outbox | Verify the full lifecycle and business state |
| Using fixed `Thread.sleep` | Flaky/slow tests | Deadline-bounded Awaitility/latch asserting durable state |
| Running fault tests on a shared broker | Breaks unrelated tests | Isolated broker container |
| Sweeping cleanup by overly broad prefixes | Deletes someone else's resources | Delete only names owned by the current test |

## 14. Project Adoption Checklist

Before merging a Spring AMQP integration/E2E test, verify:

1. **Ownership:** Are exchanges, queues, bindings, DLX/DLQs, and retry queues uniquely named per test or scoped to an isolated broker/vhost?
2. **Message identity:** Do `eventId`, order ID, and correlation ID avoid colliding with other tests, while business retries keep the same ID?
3. **Topology:** Were exchanges/queues/bindings declared before sending/subscribing? Could any binding route to multiple tests?
4. **Broker lifecycle:** Do container and Spring context lifecycles align? Are `@ServiceConnection`/`@DynamicPropertySource` used properly without hardcoded ports?
5. **Listener lifecycle:** Is the test's dedicated listener stopped before queue deletion? Are any shared listeners competing on the queue?
6. **Database:** Does the test avoid relying on test-thread rollback for consumer-committed data? Are inbox/outbox/caches cleaned up?
7. **Failure paths:** Are DLQ/retry states namespaced so they don't leak after timeouts?
8. **Assertions:** Do assertions check exact event IDs and committed business state rather than `messageCount > 0` or method invocation alone?
9. **Parallelism:** Do shuffled and parallel runs yield identical results? Do tests avoid sharing mutable fakes?
10. **Cleanup:** Are `try/finally`/`@AfterEach` properly scoped, cleanup failures logged, and container teardown acting as a safety net?
11. **Diagnostics:** Do timeouts log safe metadata without dumping raw payloads/tokens/PII?
12. **CI:** Do concurrent workers avoid colliding on hosts/ports/vhosts/DB fixtures, with bounded resources and deadlines?

## 15. Review Questions and Exercises

1. Why doesn't `RabbitTemplate.receive(queue)` make `autoDelete` a reliable cleanup mechanism for queues with no consumers?
2. When should you use an `exclusive` queue, and why can `RabbitAdmin` plus `@RabbitListener` on separate connections trigger `RESOURCE_LOCKED`?
3. Two tests use different queues yet share a topic exchange and `orders.#` binding. Can they receive the wrong messages? Propose safe bindings/keys.
4. Write a JUnit test declaring a dedicated `DirectExchange`, `Queue`, and `Binding` via `AmqpAdmin`, using `finally` to clean up without touching shared queues.
5. Why does `@Transactional` on a test method fail to roll back changes committed by a listener thread?
6. A shared DLQ holds messages from an older test. How should you improve assertions so the test cannot falsely pass?
7. How can Spring TestContext caching cause `UUID.randomUUID()` inside `@Bean Queue` to reuse the same queue name in the next test class?
8. If a test stops the publisher yet unacked messages and retry-queue entries remain, what shutdown/cleanup order should you follow?
9. Design isolation for four parallel CI workers, each executing 100 test methods with RabbitMQ and PostgreSQL.
10. Why does `Thread.sleep(2000)` after publishing cause flakiness? Write an Awaitility assertion against database state instead.
11. How do you test a consumer deliberately handling duplicate messages without affecting subsequent test runs?
12. If a test must restart RabbitMQ to verify reconnects, how strictly should it be isolated and why?

## 16. References

- [Spring AMQP — Testing Support](https://docs.spring.io/spring-amqp/reference/testing.html): `TestRabbitTemplate`, `@RabbitListenerTest`, `@RabbitAvailable`, and test utilities.
- [Spring AMQP — Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): `AmqpAdmin`/`RabbitAdmin`, declaring/deleting queues, exchanges, bindings, and `purgeQueue`.
- [Spring AMQP — Listener Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html): how consumer/container concurrency affects message delivery in tests.
- [Spring Boot — Testcontainers](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html): `@ServiceConnection` and test connection lifecycles.
- [Spring Framework — TestContext Framework](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/caching.html): `ApplicationContext` caching and its impact on shared beans.
- [Testcontainers — RabbitMQ Module](https://java.testcontainers.org/modules/rabbitmq/): running isolated RabbitMQ for integration tests.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): `durable`, `exclusive`, `autoDelete`, server-named queues, TTL, and queue lifecycles.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): `ready`/`unacked` and what acks/confirms mean during test cleanup.

**Takeaway:** Reliable asynchronous testing requires isolating **topology, message identity, database state, and consumer lifecycles**—not merely renaming a queue. Every test must own its resources explicitly, use unique IDs, await business outcomes with a deadline, stop consumers before cleanup, and never purge/delete shared state. When resource boundaries are managed properly, real-broker RabbitMQ integration tests run fast, stably, and in parallel without execution-order dependencies.
