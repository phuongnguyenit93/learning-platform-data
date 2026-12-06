# Testing Direct, Topic, Fanout Exchanges, and Unroutable Cases

> **Chapter:** Testing  
> **Context:** RabbitMQ, Spring AMQP, Java/Spring Boot. This lesson focuses on **integration testing routing on a real broker**, combined with verifying publisher confirms and returns when messages cannot reach a queue.

## 1. Why Test Routing in RabbitMQ?

An e-commerce application publishes events to an exchange, while RabbitMQ decides which queues receive them based on **exchange type**, **binding**, and **routing key**. A small typo in a key can prevent downstream services from receiving data even though the publisher throws no exception. Conversely, a message entering a queue still might not be processed by a consumer.

For example, a system has three flows:

- `orders.created` must go to a queue dedicated to processing new orders.
- `orders.eu.created` must be distributed regionally using a topic exchange.
- Configuration change events must reach **every subscriber queue** bound to a fanout exchange.

This lesson guides testing those invariants with RabbitMQ running in Testcontainers, using `RabbitTemplate` to publish and receive directly from queues without needing business consumers for routing tests.

**After this lesson, you will be able to:**

1. Design a positive/negative test matrix for `direct`, `topic`, and `fanout`.
2. Distinguish **a message accepted by the broker** from **a message actually routed to at least one queue**.
3. Enable `mandatory`, publisher returns, and correlated publisher confirms to test `NO_ROUTE`.
4. Build isolated topologies and write Java integration tests using JUnit 5, Spring Boot, Testcontainers, and AssertJ.
5. Avoid flaky tests caused by `Thread.sleep`, leftover messages in queues, competing consumers, and shared callbacks.
6. Expand the test suite to bad routing, missing topology, dead-lettering, and consumer acknowledgements.

## 2. Routing Rules to Verify

RabbitMQ receives `basic.publish(exchange, routingKey, body)`, then the exchange routes to queues whose bindings on that exchange match.

| Exchange type | Routing criterion | Example binding | Routing key | Expectation |
| --- | --- | --- | --- | --- |
| `direct` | Routing key **equals** binding key | `orders.created` | `orders.created` | Match |
| `direct` | Exact comparison | `orders.created` | `orders.cancelled` | No match |
| `topic` | `*` matches **exactly one** dot-separated word | `orders.*` | `orders.created` | Match |
| `topic` | `*` does not match two words | `orders.*` | `orders.eu.created` | No match |
| `topic` | `#` matches **zero or more** words | `orders.#` | `orders.eu.created` | Match |
| `topic` | `#` matches even without trailing segments | `orders.#` | `orders` | Match |
| `fanout` | Ignores routing key | Bind queue to exchange | `any.key` | Every bound queue receives a copy |

**Note on topic:** `.` splits a routing key into words. `orders.*` differs from `orders.#`; topic wildcards live in the **binding key**, not regexes. `orders.*` does not match `orders.eu.created`.

**Note on fanout:** each queue bound to the exchange receives **one copy** of the message per matching publish. If three consumers read from **one queue**, they are competing consumers, not fanout to three queues. If two bindings lead to the same queue, RabbitMQ avoids duplicating delivery to that same queue for a single publish.

```mermaid
flowchart LR
    P["Publisher"] --> D{{"Direct exchange"}}
    P --> T{{"Topic exchange"}}
    P --> F{{"Fanout exchange"}}
    D -->|"binding: orders.created"| DQ[("queue created")]
    T -->|"binding: orders.*"| T1[("queue single word")]
    T -->|"binding: orders.#"| T2[("queue any depth")]
    F --> F1[("subscriber A")]
    F --> F2[("subscriber B")]
```

## 3. Recommended Test Matrix

Every test needs a clear **exchange name, binding, key, queue, and observed outcome**. Avoid merely asserting `convertAndSend` throws no error.

| Test case | Send to | Queue expectation | Publisher expectation |
| --- | --- | --- | --- |
| D1: direct matching key | `direct` + `orders.created` | Created queue has 1 message, cancelled queue empty | May confirm ACK |
| D2: direct different key | `direct` + `orders.unknown` | No queue receives it | Returns `NO_ROUTE` if `mandatory=true` |
| T1: topic single word | `topic` + `orders.created` | Both `orders.*` and `orders.#` queues receive | Publish succeeds |
| T2: topic multi-word | `topic` + `orders.eu.created` | `orders.#` queue receives; `orders.*` does not | Publish succeeds |
| F1: fanout | `fanout` + `irrelevant.key` | Both subscriber queues have the same payload | Publish succeeds |
| R1: unroutable | Exchange exists, no matching binding | No messages in queues | Publisher return, **confirm can still ACK** |
| R2: non-existent exchange | Publish to undeclared exchange name | Cannot route | Channel error; **not** normal `NO_ROUTE` |

R1 and R2 must be distinguished: **an existing exchange with no matching destination** differs from **publishing to a non-existent exchange**. Test R2 usually needs to observe channel shutdown/exceptions via an appropriate mechanism; do not write a rigid assertion that "every `convertAndSend` call throws synchronously".

## 4. Choosing the Appropriate Testing Level

| Test type | Used to verify | Limitations |
| --- | --- | --- |
| Unit test mocking `RabbitTemplate` | Service calls the right exchange/key, sets headers properly | Does not prove RabbitMQ routed it |
| Spring AMQP's `TestRabbitTemplate` | Invokes listeners in-process, simulates some brokerless interactions | Supports routing only by **queue name**, does not fully simulate direct/topic/fanout |
| Integration test with real RabbitMQ | Exchanges, bindings, wildcards, fanout, `mandatory` returns, and broker confirms | Requires Docker/Testcontainers or a dedicated test broker |
| End-to-end test | Producer, broker, consumer, database, ACK/DLQ across services | Slower; requires isolated data and environments |

This lesson chooses **integration tests with a real RabbitMQ broker**. A unit test mocking the template can pass even with the wrong key; only a real broker proves routing. Spring AMQP's `TestRabbitTemplate` is useful for testing listener behavior, but should not be used as proof that a `topic` exchange routes properly.

## 5. Preparing Spring Boot 3.5, JUnit 5, and Testcontainers

The full example below uses **Spring Boot 3.5**, Java 17+, Testcontainers 1.x (matching dependency group and packages), JUnit Jupiter, and AssertJ.

In `build.gradle`, assuming the Spring Boot and dependency-management plugins are already applied:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-amqp'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.boot:spring-boot-testcontainers'
    testImplementation 'org.testcontainers:junit-jupiter'
    testImplementation 'org.testcontainers:rabbitmq'
}

tasks.named('test') {
    useJUnitPlatform()
}
```

- `spring-boot-starter-amqp` provides Spring AMQP/Spring Rabbit for Boot 3.5.
- `spring-boot-testcontainers` supports `@ServiceConnection` to obtain host/port/credentials from `RabbitMQContainer`.
- `junit-jupiter` manages container lifecycle via `@Testcontainers` / `@Container`.
- `rabbitmq` provides `org.testcontainers.containers.RabbitMQContainer` in **Testcontainers 1.x**.

**Do not mix Testcontainers 1.x and 2.x APIs.** Testcontainers 2.x changed module names/packages; if your project uses Boot 4.x and Testcontainers 2.x, adjust dependencies and imports to match the active BOM. In Boot 4.2+, the RabbitMQ AMQP 0-9-1 starter also became `spring-boot-starter-rabbitmq`; pick the exact starter for your project version.

A running Docker Engine/compatible container runtime is required. Do not hardcode `localhost:5672` in tests: Testcontainers assigns a random port and `@ServiceConnection` supplies the real endpoint.

## 6. Self-Contained Integration Test Class

The code below is a complete `RoutingIntegrationTest.java` class for the rules being studied. It creates:

- **Three exchanges:** `DirectExchange`, `TopicExchange`, `FanoutExchange`.
- **Six isolated queues:** two queues per exchange type.
- **Six bindings:** enough to verify both matching and non-matching cases.
- **Four test methods:** direct, topic, fanout, and unroutable with confirm/return.

There is no `@RabbitListener` in this class because the test must read queues to inspect what the broker actually routed. If a business listener consumes one of the test queues simultaneously, messages may be taken before assertions run.

```java
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.AmqpAdmin;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.FanoutExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.ReturnedMessage;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Import;
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@SpringBootTest(
        classes = RoutingIntegrationTest.App.class,
        properties = {
                "spring.rabbitmq.publisher-confirm-type=correlated",
                "spring.rabbitmq.publisher-returns=true",
                "spring.rabbitmq.template.mandatory=true"
        }
)
class RoutingIntegrationTest {

    static final String DIRECT_EXCHANGE = "it.routing.direct";
    static final String TOPIC_EXCHANGE = "it.routing.topic";
    static final String FANOUT_EXCHANGE = "it.routing.fanout";

    static final String DIRECT_CREATED = "it.direct.created";
    static final String DIRECT_CANCELLED = "it.direct.cancelled";

    static final String TOPIC_ONE_WORD = "it.topic.one-word";
    static final String TOPIC_ANY_DEPTH = "it.topic.any-depth";

    static final String FANOUT_A = "it.fanout.a";
    static final String FANOUT_B = "it.fanout.b";

    @Container
    @ServiceConnection
    static final RabbitMQContainer rabbit =
            new RabbitMQContainer("rabbitmq:4-management");

    @SpringBootConfiguration
    @EnableAutoConfiguration
    @Import(RoutingTopology.class)
    static class App {
    }

    @Configuration(proxyBeanMethods = false)
    static class RoutingTopology {

        @Bean
        Declarables routingDeclarables() {
            DirectExchange direct =
                    new DirectExchange(DIRECT_EXCHANGE, false, false);
            TopicExchange topic =
                    new TopicExchange(TOPIC_EXCHANGE, false, false);
            FanoutExchange fanout =
                    new FanoutExchange(FANOUT_EXCHANGE, false, false);

            Queue dc = QueueBuilder.nonDurable(DIRECT_CREATED).build();
            Queue dx = QueueBuilder.nonDurable(DIRECT_CANCELLED).build();
            Queue to = QueueBuilder.nonDurable(TOPIC_ONE_WORD).build();
            Queue ta = QueueBuilder.nonDurable(TOPIC_ANY_DEPTH).build();
            Queue fa = QueueBuilder.nonDurable(FANOUT_A).build();
            Queue fb = QueueBuilder.nonDurable(FANOUT_B).build();

            return new Declarables(
                    direct, topic, fanout,
                    dc, dx, to, ta, fa, fb,

                    BindingBuilder.bind(dc)
                            .to(direct).with("orders.created"),
                    BindingBuilder.bind(dx)
                            .to(direct).with("orders.cancelled"),

                    BindingBuilder.bind(to)
                            .to(topic).with("orders.*"),
                    BindingBuilder.bind(ta)
                            .to(topic).with("orders.#"),

                    BindingBuilder.bind(fa).to(fanout),
                    BindingBuilder.bind(fb).to(fanout)
            );
        }
    }

    @Autowired
    RabbitTemplate rabbitTemplate;

    @Autowired
    AmqpAdmin amqpAdmin;

    @BeforeEach
    void purgeTestQueues() {
        // Every test starts with empty queues.
        for (String queue : List.of(
                DIRECT_CREATED, DIRECT_CANCELLED,
                TOPIC_ONE_WORD, TOPIC_ANY_DEPTH,
                FANOUT_A, FANOUT_B)) {
            amqpAdmin.purgeQueue(queue, false);
        }
    }

    private Object receive(String queue) {
        // Bounded wait: test does not rely on Thread.sleep.
        return rabbitTemplate.receiveAndConvert(queue, 3_000L);
    }

    private Object receiveShort(String queue) {
        // Negative check: short wait to verify no delivery arrived.
        return rabbitTemplate.receiveAndConvert(queue, 250L);
    }

    @Test
    void directRoutesOnlyToExactBinding() {
        rabbitTemplate.convertAndSend(
                DIRECT_EXCHANGE, "orders.created", "d-created");

        assertThat(receive(DIRECT_CREATED)).isEqualTo("d-created");
        assertThat(receiveShort(DIRECT_CANCELLED)).isNull();
    }

    @Test
    void topicDistinguishesOneWordFromAnyDepth() {
        rabbitTemplate.convertAndSend(
                TOPIC_EXCHANGE, "orders.created", "t-flat");
        rabbitTemplate.convertAndSend(
                TOPIC_EXCHANGE, "orders.eu.created", "t-deep");

        // orders.* only receives keys with exactly one word after "orders".
        assertThat(receive(TOPIC_ONE_WORD)).isEqualTo("t-flat");
        assertThat(receiveShort(TOPIC_ONE_WORD)).isNull();

        // orders.# receives both one-word and multi-word keys.
        assertThat(receive(TOPIC_ANY_DEPTH)).isEqualTo("t-flat");
        assertThat(receive(TOPIC_ANY_DEPTH)).isEqualTo("t-deep");
    }

    @Test
    void fanoutCopiesMessageToEveryBoundQueue() {
        rabbitTemplate.convertAndSend(
                FANOUT_EXCHANGE, "ignored.key", "broadcast");

        assertThat(receive(FANOUT_A)).isEqualTo("broadcast");
        assertThat(receive(FANOUT_B)).isEqualTo("broadcast");
    }

    @Test
    void existingExchangeWithNoRouteIsReturnedEvenWhenConfirmed()
            throws Exception {

        String payload = "unroutable-" + UUID.randomUUID();
        CorrelationData correlation = new CorrelationData(
                UUID.randomUUID().toString());

        rabbitTemplate.convertAndSend(
                DIRECT_EXCHANGE, "orders.unknown",
                payload, correlation);

        // Broker processed publish; does not prove it routed to a queue.
        assertThat(correlation.getFuture()
                .get(5, TimeUnit.SECONDS).isAck()).isTrue();

        // Return is attached to CorrelationData before confirm future completes.
        ReturnedMessage returned = correlation.getReturned();

        assertThat(returned).isNotNull();
        assertThat(returned.getExchange())
                .isEqualTo(DIRECT_EXCHANGE);
        assertThat(returned.getRoutingKey())
                .isEqualTo("orders.unknown");
        assertThat(returned.getReplyCode()).isEqualTo(312);
        assertThat(returned.getReplyText()).contains("NO_ROUTE");
        assertThat(new String(
                returned.getMessage().getBody(),
                StandardCharsets.UTF_8)).isEqualTo(payload);

        assertThat(receiveShort(DIRECT_CREATED)).isNull();
        assertThat(receiveShort(DIRECT_CANCELLED)).isNull();
    }
}
```

### Explaining Key Details Determining Test Correctness

**`@ServiceConnection`:** Spring Boot reads `RabbitConnectionDetails` from `RabbitMQContainer`. Tests do not manually wire host/port and avoid confusing Docker's random port with `5672` on CI machines.

**`Declarables`:** Spring AMQP's `RabbitAdmin` automatically declares exchange/queue/binding beans once a connection is established, if auto-declaration is enabled and the account has sufficient permissions. The test queues are non-durable because the test broker is ephemeral; that is not a recommendation to use non-durable queues for production workloads.

**`purgeQueue`:** Ensures tests do not see leftover messages from previous runs. Purge only **test queues on an isolated broker**; never purge queues serving real applications.

**`receiveAndConvert(queue, timeout)`:** A pull operation that fetches one message and runs the converter. It fetches/ACKs that delivery, so the same read cannot be used to inspect the same message twice. Wait up to a few seconds when expecting data, and use a short wait when expecting an empty queue to bound test runtime.

**Correlated confirm + return:** `CorrelationData.getFuture()` awaits the broker confirm, while `CorrelationData.getReturned()` holds the `ReturnedMessage` when unroutable. In Spring AMQP 3.x, the actual getter is `getReturned()`; some older guides show `getReturn()`, so check the Java API of the version you use.

## 7. Interpreting Results of the Four Tests

### 7.1. Direct: Exact Match

Bindings in the configuration:

```text
it.routing.direct
   ├── "orders.created"   -> it.direct.created
   └── "orders.cancelled" -> it.direct.cancelled
```

Send a message with `orders.created`. The test must prove simultaneously:

- `it.direct.created` receives the exact payload `d-created`.
- `it.direct.cancelled` does **not** receive the payload.

If you only check that the created queue received the message, an unintended binding to the cancelled queue would go undetected.

### 7.2. Topic: Wildcards Actually Work

```text
it.routing.topic
   ├── binding "orders.*" -> it.topic.one-word
   └── binding "orders.#" -> it.topic.any-depth

key="orders.created":
   one-word = receives
   any-depth = receives

key="orders.eu.created":
   one-word = does not receive
   any-depth = receives
```

This test checks both **positive routing** and **negative routing**. Receiving two distinct messages in `any-depth` proves `#` matches multiple word levels. Ordering in the example relies on two sequential publishes from the same publisher/channel to the same queue; if a test spawns multiple concurrent producers, compare the set of payload IDs instead of asserting global ordering.

In extended exercises, also test `orders` (without dots): it must match `orders.#` but not `orders.*`. Avoid keys with empty segments, consecutive dots, or unusual lengths unless intentionally testing edge cases.

### 7.3. Fanout: Ignores Routing Key

```text
it.routing.fanout
   ├── it.fanout.a
   └── it.fanout.b

publish routingKey="ignored.key", payload="broadcast"
   -> queue A: "broadcast"
   -> queue B: "broadcast"
```

Fanout bindings have no patterns. The test must check **both queues**, because a missing binding could still let the other queue succeed and turn a one-sided "message arrived" test green.

This suite verifies RabbitMQ fanout **per queue**, not that each consumer processed it. To test listener behavior, separate tests for consumer acknowledgement, retry, idempotency, and DB effects are required.

### 7.4. Unroutable: Publisher Confirm Can Still ACK

In the fourth test, `it.routing.direct` **exists**, but there is no binding for key `orders.unknown`. Therefore:

```mermaid
sequenceDiagram
    participant P as RabbitTemplate
    participant E as Direct exchange
    participant Q as Queues
    P->>E: basic.publish(orders.unknown, mandatory=true)
    Note over E,Q: No matching binding
    E-->>P: basic.return (312 NO_ROUTE)
    E-->>P: basic.ack (publisher confirm)
    Note over P: confirm ACK = broker processed publish
    Note over P: return = no queue received the message
```

These two signals do not contradict each other:

- **Publisher confirm ACK:** the broker processed the publish according to its guarantees.
- **Publisher return `NO_ROUTE`:** the exchange found no matching target queue and `mandatory=true` requested returning the message to the client.
- **Consumer ACK:** only exists when a consumer actually receives and acknowledges a message; here no delivery went to any consumer.

If the application does not enable `mandatory`, unroutable messages are typically **dropped** by the broker (unless handled by an alternate exchange/policy), while the producer may still receive confirm ACK. Hence a test that "publish throws no error" is insufficient to affirm delivery to a queue.

## 8. Mandatory Conditions to Receive Publisher Returns

These three settings work together:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

| Property | Purpose |
| --- | --- |
| `publisher-confirm-type: correlated` | Enables publisher confirms, allowing correlation with specific `CorrelationData` |
| `publisher-returns: true` | Allows the connection factory to handle `basic.return` |
| `template.mandatory: true` | Instructs the broker to return unroutable messages instead of silently dropping them |

If a centralized callback is preferred over `CorrelationData.getReturned()`, you can register **one** callback:

```java
rabbitTemplate.setReturnsCallback(returned -> {
    System.err.printf(
            "Returned: exchange=%s key=%s code=%d text=%s%n",
            returned.getExchange(),
            returned.getRoutingKey(),
            returned.getReplyCode(),
            returned.getReplyText()
    );
});
```

Only **one `ReturnsCallback` is supported per `RabbitTemplate`**. In multi-class test suites running in parallel, replacing the callback on a shared template can cause races and overwrite another component's callback. Using dedicated `CorrelationData` per publish ties assertions directly to that send and avoids waiting on a global callback with `Thread.sleep`.

**Important:** A publisher return is sent when a message has **no target queue at all**. If a fanout exchange expects three bindings and **one** is missing, the publisher still sees the message as routable to the remaining two queues and normally gets **no `NO_ROUTE`**. To prove all subscribers are configured, verify both topology and each individual queue, as in the fanout test above.

## 9. Non-Existent Exchange Is Different from `NO_ROUTE`

The `orders.unknown` case on an **existing** exchange returns `NO_ROUTE` when `mandatory=true`. If the exchange name is misspelled (e.g., publishing to undeclared `it.routing.dirrect`), the broker treats it as an AMQP `NOT_FOUND` error and closes the **channel**; it does not send a `NO_ROUTE` `basic.return`.

This can manifest through:

- Client and Spring AMQP protocol error logs.
- `ChannelListener.onShutDown` callback or a shutdown signal with the matching reply code.
- Publisher confirm `nack`/failed future synthesized by the framework on channel close, depending on timing and version.
- Exceptions sent through `RabbitTemplate` may surface on a later operation or depend on transaction settings; do not assume `convertAndSend` always throws synchronously on the spot.

**Do not write weak tests like:**

```java
// Insufficient certainty for asynchronous publishing:
assertThatCode(() ->
        rabbitTemplate.convertAndSend(
                "non-existent-exchange", "key", "payload")
).doesNotThrowAnyException();
```

That only proves the calling thread did not see a synchronous exception. To test a missing exchange, create a dedicated test observing shutdown/errors appropriately, with its own container/correlation and bounded timeout. Do not mix this test into the four basic tests because channel closure can disrupt concurrent publishes.

## 10. Stabilizing Tests: Isolation, Timeouts, and Cleanup

Common mistakes when writing RabbitMQ integration tests:

| Symptom | Common cause | Fix |
| --- | --- | --- |
| Passes locally, fails in CI | Used `localhost:5672` instead of Testcontainers mapped port | `@ServiceConnection` or `@DynamicPropertySource` |
| Queue occasionally holds unexpected messages | Previous test left data, shared broker/queue | Namespaced queues; purge on test broker |
| Queue empty despite valid publish | Another consumer stole it | Avoid competing listeners in routing tests |
| Assertion runs before broker processes | Unbounded/zero-wait `receiveAndConvert` or callback not yet arrived | Bounded receive and futures with timeouts |
| Test hangs indefinitely | Unbounded callback wait, unbounded `Thread.sleep` | `get(timeout)`, bounded receive, cleanup |
| Topic test reports wrong counts | Mixed `*` and `#` or extra bindings | Enumerate positive and negative routing matrix |
| Fanout hits one queue but misses another | Missing binding | Assert every subscriber queue |
| No return despite missing binding | `mandatory`/returns disabled, or alternate-exchange exists | Check all three flags and topology |
| Return arrives yet confirm still ACKs | Expected broker behavior when unroutable | Interpret both signals separately |
| Individually passing tests fail in parallel | Shared queue names/callbacks or shared broker | Dedicated namespaces, isolation, or disable parallelism for the group |

Recommended techniques:

- **Dedicated namespaces:** Name resources `it.routing.*` or add a run suffix to avoid colliding with production resources.
- **Clean queues:** Create fresh queues or purge between tests. Only purge when certain it is an **isolated test queue**.
- **Avoid arbitrary shared state:** If running tests in parallel with the same `RabbitTemplate` or queue, isolate queues/callbacks/correlations.
- **Start after topology is declared:** `RabbitAdmin` auto-declares `Declarables` beans on connect; if another system manages topology, wait for declaration to complete before publishing.
- **Bounded timeouts:** Choose wait durations long enough for slow CI, without hiding failures forever. Log correlation IDs to distinguish publishes.
- **Do not test routing purely via consumer logs:** A consumer can receive a message and throw, requeue, or ACK, making logs an inaccurate proxy for routing.

Also do not try to measure message delivery timing down to the millisecond inside integration tests. If the goal is latency or throughput, that is a benchmark/load test with dedicated methodology.

## 11. Adding Negative and Topology-Change Tests

The four basic tests are a starting point. The following checks catch more real-world configuration bugs:

### 11.1. Topic `#` Matches Zero-or-More

```java
rabbitTemplate.convertAndSend(
        TOPIC_EXCHANGE, "orders", "t-zero");

assertThat(receive(TOPIC_ANY_DEPTH)).isEqualTo("t-zero");
assertThat(receiveShort(TOPIC_ONE_WORD)).isNull();
```

This snippet is **a new test**, placed in the same fixture class starting with clean queues via `@BeforeEach`. It proves `#` matches **0 words** after `orders`; avoid mistaking `#` for "at least one word".

### 11.2. Fanout Does Not Depend on Keys

```java
rabbitTemplate.convertAndSend(
        FANOUT_EXCHANGE, "", "f-empty-key");

assertThat(receive(FANOUT_A)).isEqualTo("f-empty-key");
assertThat(receive(FANOUT_B)).isEqualTo("f-empty-key");
```

Even with an empty routing key, fanout delivers to both bound queues. With direct/topic, an empty key may not match existing bindings.

### 11.3. A Queue Receives One Copy Even If Multiple Bindings Match

If a topic queue has two bindings `orders.*` and `orders.#`, a single publish to `orders.created` does not cause RabbitMQ to deliver **two copies** to that same queue. You can add an extra binding to the queue in an isolated test and assert only one message arrives.

### 11.4. Testing Unroutable on an Empty Fanout Exchange

Create a fanout exchange with no bindings (on a test broker) and publish with `mandatory=true` and a new `CorrelationData`. Without an alternate exchange, the expected result is a `NO_ROUTE` return even though fanout ignores routing keys.

### 11.5. Testing Intentional Binding Removal

On a test broker, remove one fanout queue's binding and publish. The still-bound queue receives, while the unbound queue does not. Do not expect a publisher return since at least one destination remains. After the test, **restore topology** or use dedicated exchanges/queues so other tests are unaffected.

### 11.6. Testing Headers, TTL, and Dead-Lettering as Separate Layers

`contentType` headers, JSON converters, TTL, dead-letter exchanges (DLX), dead-letter routing keys, quorum queues, and delivery limits each have their own mechanics. Do not cram every experiment into one routing test; each group should have its own fixture and expectations so failures are easy to diagnose.

## 12. How to Run and Read Results

With Docker running and a Gradle project:

```bash
./gradlew test --tests "*RoutingIntegrationTest"
```

On Windows, use `gradlew.bat`. Testcontainers pulls the RabbitMQ image if uncached, starts the ephemeral broker, automatically injects connection details, and stops the container after tests finish.

Expected output:

```text
RoutingIntegrationTest
  directRoutesOnlyToExactBinding                        PASSED
  topicDistinguishesOneWordFromAnyDepth               PASSED
  fanoutCopiesMessageToEveryBoundQueue                PASSED
  existingExchangeWithNoRouteIsReturnedEvenWhenConfirmed PASSED
```

The lines above represent **expected output when implementing the example**, not an actual captured test log. If Gradle uses a test runner or plugin displaying different formatting, focus on the test count and assertions.

When tests fail, classify the error:

1. **Container not running:** check Docker runtime, Testcontainers logs, and image.
2. **Spring fails to connect:** check `@ServiceConnection`, `RabbitConnectionDetails`, auth/vhost, and port mapping.
3. **Exchange/queue/binding missing:** check `Declarables`, `RabbitAdmin`, `PRECONDITION_FAILED`, or `ACCESS_REFUSED` logs.
4. **Message routed to wrong queue:** compare exact exchange type, routing key, and binding key.
5. **Return did not arrive:** check `mandatory`, `publisher-returns`, `publisher-confirm-type`, alternate-exchange, and destination queue existence.
6. **Confirm timed out:** check connection, callback threads, broker timeout, channel closure, and container health.

Do not increase timeouts indefinitely to "fix" red tests. First verify topology and broker state; increase timeouts only with evidence that CI is genuinely slow.

## 13. Test Guarantees and Practical Limits

A green routing integration test proves messages reach the right queues **under test topology and conditions**, yet does not guarantee:

- Messages are not lost if the broker crashes before durable persistence.
- Consumers processed successfully and sent `basic.ack`.
- Retries and dead-lettering work properly when listeners throw exceptions.
- Quorum queues maintain availability when losing a leader/node.
- Multi-publisher/consumer systems are free of duplicates.
- All production instances use the exact same exchanges/queues/bindings as the fixture.

For higher confidence, follow up with tests for **publisher confirms**, **consumer acknowledgements**, **retry/DLQ**, **quorum queue failover**, **idempotency**, and load limits; in each test, observe the exact guarantee layer under verification.

## 14. Hands-On Exercises

1. **Direct wrong key:** change `orders.created` to `orders.created.v2` and explain why the created queue stays empty; observe `NO_ROUTE` with mandatory enabled.
2. **Topic extra segment:** send `orders.apac.created` to `orders.*` and `orders.#`; verify only the any-depth queue receives it.
3. **Topic zero words:** send `orders` to the topic exchange; verify `#` matches zero or more words.
4. **Fanout missing binding:** delete one binding on the test broker, send a message, and verify the remaining bound queue still receives; explain why no publisher return occurs.
5. **Return + confirm:** use one correlation ID for an unroutable publish. Record both `confirm.isAck()` and `returned.getReplyText()`; explain why they belong to two different guarantees.
6. **Mandatory off:** on a separate test template, turn mandatory off and publish an unmatched key; verify no return arrives and no queue receives the message, even though the broker may confirm ACK.
7. **Unknown exchange:** create a dedicated test to observe channel-level `NOT_FOUND`, distinct from `NO_ROUTE`.
8. **Parallel tests:** run two tests sharing the same queue/callback to observe interference risks, then fix with separate queues and correlation IDs.
9. **Test automation:** run the integration suite in CI with a Docker runtime, comparing its scope of claims against unit tests mocking `RabbitTemplate`.

**Passing criteria:** Learners can predict which queues receive each key in the matrix; write at least one positive and one negative test per exchange type; verify `NO_ROUTE` via returns/correlation; explain why confirm ACK does not prove a message entered a queue.

## 15. Self-Check Questions

1. A direct exchange binds `orders.created`. Why does `orders.created.v2` not match?
2. With topic binding `orders.*`, is `orders.eu.created` routed? What about `orders.#`?
3. Can topic `#` match 0 words, or does it require at least 1 word?
4. Does a fanout exchange use the routing key to pick queues?
5. If two consumers share one queue, does fanout automatically deliver a copy to each consumer?
6. Why can't `TestRabbitTemplate` replace a real broker when testing topic wildcards?
7. Does `RabbitTemplate.convertAndSend` succeeding without error prove a message entered a queue?
8. When is a publisher return `NO_ROUTE` sent? Which settings must be enabled?
9. Why can `CorrelationData.getFuture().get(...).isAck()` be `true` while `getReturned()` still holds a value?
10. How does a non-existent exchange differ at the protocol level from an existing exchange with no bindings?
11. Why can a fanout exchange missing one queue still produce no publisher return?
12. Why should you check **queues that should not receive** in addition to queues that should?
13. Is calling `Thread.sleep(500)` before checking a queue reliable in CI? Suggest an alternative.
14. If you want to test consumer retries, DLQ, and idempotency, are the four routing tests here enough?

## References

- [Spring AMQP — Sending Messages, Publisher Returns](https://docs.spring.io/spring-amqp/reference/amqp/sending-messages.html)
- [Spring AMQP — AmqpTemplate: Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html)
- [Spring AMQP — Testing Support / TestRabbitTemplate](https://docs.spring.io/spring-amqp/reference/testing.html)
- [Spring AMQP 3.2 — CorrelationData API, getReturned()](https://docs.spring.io/spring-amqp/docs/3.2.x/api/org/springframework/amqp/rabbit/connection/CorrelationData.html)
- [Spring Boot 3.5 — Testcontainers and @ServiceConnection](https://docs.spring.io/spring-boot/3.5/reference/testing/testcontainers.html)
- [RabbitMQ — Exchanges: Direct, Topic, Fanout](https://www.rabbitmq.com/docs/exchanges)
- [RabbitMQ — Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms)
- [Testcontainers for Java — RabbitMQ Module](https://java.testcontainers.org/modules/rabbitmq/)
