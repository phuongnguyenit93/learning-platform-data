# Testing Confirms, Mandatory Returns, and Nonexistent Exchanges

When an application using **Spring AMQP** calls `RabbitTemplate.convertAndSend(...)`, the method returning normally **does not mean** the message reached the intended queue. Publishing through RabbitMQ (AMQP 0-9-1) has at least three distinct outcomes that must be tested separately:

1. The broker **accepts and routes** the message to a queue: the publisher typically receives a **confirm ACK**.
2. The broker **accepts the publish into an existing exchange, yet finds no matching queue**: if `mandatory` is enabled, the broker sends **`basic.return` / `NO_ROUTE`**, and may still send a **confirm ACK** afterward.
3. Publishing to a **nonexistent exchange**: the broker sends a **channel exception `404 NOT_FOUND`** and **closes the channel**; this is **not** a `basic.return`.

This lesson belongs to the **Testing** chapter of the `SPRING_AMQP` module. We test all three cases using **real RabbitMQ**, `RabbitTemplate`, `CorrelationData`, publisher confirms/returns, exchange–queue–binding topology, channel error observation, and asynchronous assertions that avoid *flaky tests*. These concepts connect directly to retries, dead-lettering, end-to-end reliability, and observability.

> Example scope: Java 17+, Spring Boot 3.x, Spring AMQP 3.x, JUnit Jupiter, AssertJ, and Testcontainers 1.x. When using Spring Boot 4/Spring AMQP 4 or Testcontainers 2, check package and dependency changes for your version. These examples are educational materials; no build/test run was executed while authoring this guide.

## 1. Three Signals Commonly Confused

### 1.1. Publisher Confirm Is the Broker's Acknowledgement to the Publisher

**Publisher confirms** are the mechanism by which the broker reports the outcome of a publish on a confirm-enabled channel. In Spring AMQP, a `CorrelationData` with a unique ID pairs a publish with a `CompletableFuture<CorrelationData.Confirm>`:

```java
CorrelationData correlation = new CorrelationData("evt-100");

rabbitTemplate.convertAndSend(
        "orders.events", "orders.created", "payload", correlation);

CorrelationData.Confirm confirm =
        correlation.getFuture().get(10, TimeUnit.SECONDS);

boolean brokerAck = confirm.isAck();
String failureReason = confirm.getReason();
```

- `ack=true`: the broker acknowledged the publish within publisher-confirm boundaries.
- `ack=false`: NACK or a failure represented by the framework as a negative confirm; `reason` **may be empty** for broker-generated NACKs.
- `get(10, SECONDS)` may **time out**: the outcome is **unknown**, not proof that the publish failed.
- Confirm ACK **does not verify** that a consumer received, ACKed, or committed to the database.

For durable queues and persistent messages, confirms relate to the target queues accepting the message under RabbitMQ's persistence semantics. Even then, that remains **broker-side**, not the final business outcome.

### 1.2. Mandatory Return Indicates the Message Was Unroutable

When publishing to an **existing** exchange, the broker may find no queue matching the routing key. If the publisher sets `mandatory=true`, the message is returned via `basic.return`.

```text
RabbitTemplate ---- basic.publish(mandatory=true) ----> RabbitMQ
                        exchange exists
                                 |
                                 v
                          no matching binding
                                 |
                       basic.return NO_ROUTE
                                 |
                        publisher confirm ACK
                                 |
                                 v
                      Must inspect BOTH outcomes!
```

RabbitMQ's standard AMQP 0-9-1 return code for an unroutable publish is **312 `NO_ROUTE`**. Spring AMQP exposes `ReturnedMessage`/`CorrelationData.getReturn()` with `replyCode`, `replyText`, `exchange`, `routingKey`, and the original message.

**Critical case:** `confirm.isAck() == true` **and** `correlation.getReturn() != null` can both be true at the same time. If the application checks only ACK, messages that reached no queue are falsely marked "published successfully".

### 1.3. Nonexistent Exchange Is a Protocol/Channel Error

If a publisher sends to `exchange="orders.unknown"` when that exchange **has not been declared**, RabbitMQ returns channel exception `404 NOT_FOUND` and closes that channel. The message is not routed; RabbitMQ **does not emit `basic.return` in this case**.

```text
RabbitTemplate ------------ basic.publish ------------> RabbitMQ
                                  |
                           exchange DOES NOT exist
                                  |
                           channel.close 404
                                  |
                    channel can no longer publish
                                  |
                    framework/client handles shutdown
                                  |
                  send exception or negative confirm
```

Because publishing is asynchronous, how the failure surfaces in the application varies with library version, channel cache state, and when the server closes the channel:

- `convertAndSend` may throw `AmqpException`.
- The call may **return before** the server closes the channel; the error is later logged, reported to a connection/channel shutdown listener, or surfaced as a negative confirm with a reason.
- If the connection/channel closes while publishes are outstanding, the outcome becomes **indeterminate**, requiring timeout policies and retries.
- Never write a test asserting that a missing exchange **must** trigger `ReturnsCallback` or **must** throw a synchronous exception on the sending thread.

## 2. Behavior Matrix to Test

| Scenario | Exchange Exists? | Binding to Queue? | `mandatory` | Expected Confirm | Expected Return | Key Outcome |
|---|---|---|---|---|---|---|
| A. Valid send | Yes | Yes | `true` | ACK | None | Message appears in queue |
| B. Unmatched routing key | Yes | No match | `true` | **ACK** | **312 NO_ROUTE** | Does not enter target queue |
| C. Nonexistent exchange | **No** | N/A | `true` | Send error or negative confirm/channel failure | **None** | Broker closes channel with `404 NOT_FOUND` |
| D. Unroutable without mandatory | Yes | No match | `false` | ACK | None | Dropped unless an alternate exchange exists |
| E. Uncertain publish on disconnect | Maybe | Maybe | Varies | May timeout/exception | Uncertain | Requires retry + idempotency |

This table assumes a **standard direct exchange without an alternate exchange**. If an exchange has an **alternate exchange** that routes to a fallback queue, `mandatory return` behavior changes: the message is not necessarily returned even though the routing key misses primary bindings. Therefore, tests must create minimal, isolated topologies.

**The default exchange `""` is a built-in exchange** in RabbitMQ, not a "missing exchange". With the default exchange, the routing key is the queue name; tests for a nonexistent exchange must use a **distinct, undeclared exchange name**.

## 3. Setting Up a Reliable Test Environment

### 3.1. Why Do You Need a Real Broker?

Testing services with Mockito is great for verifying that the application called `RabbitTemplate` with the expected exchange/routing key. However, mocks **cannot reproduce**:

- `basic.return` sent by the broker **before** the confirm.
- Confirm ACK for an unroutable publish.
- `channel.close 404 NOT_FOUND` when an exchange does not exist.
- Asynchronous channel shutdown and connection recovery.
- The distinction between publisher confirms and consumer acknowledgements.

`TestRabbitTemplate` in `spring-rabbit-test` helps test listener logic directly **without a broker**, but cannot replace protocol tests for this topic. Use **Testcontainers with real RabbitMQ** or a RabbitMQ integration-test broker with a controlled lifecycle.

### 3.2. Required Libraries

With Maven/Gradle, the test dependency set typically includes:

| Dependency | Role |
|---|---|
| `spring-boot-starter-amqp` | Spring Rabbit, `RabbitTemplate`, `RabbitAdmin` |
| `spring-boot-starter-test` | JUnit Jupiter, AssertJ, Spring Boot Test |
| `org.testcontainers:junit-jupiter` | JUnit 5 lifecycle integration for Testcontainers |
| `org.testcontainers:rabbitmq` | RabbitMQ container; class package differs in Testcontainers 2.x |
| `org.awaitility:awaitility` (optional) | Wait on async conditions when truly needed; never use `Thread.sleep` to "sync" tests |

Never ship a RabbitMQ test broker to production. Examples use illustrative image `rabbitmq:4.1-management`; pin an image/version suitable for your organization's CI. Testcontainers requires Docker or a compatible container runtime and a pullable image in the test environment.

### 3.3. Enabling Correlated Publisher Confirms and Returns

With Spring Boot, test configuration:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Each of the three properties has a distinct job:

1. `publisher-confirm-type: correlated`: enables confirm mode and infrastructure binding outcomes to `CorrelationData`.
2. `publisher-returns: true`: enables receiving returned messages on `CachingConnectionFactory`.
3. `template.mandatory: true`: tells the broker to return unroutable messages. Enabling returns on the factory without `mandatory` will **not** cause the broker to send `basic.return`.

Equivalent Java configuration:

```java
CachingConnectionFactory factory =
        new CachingConnectionFactory("localhost", 5672);
factory.setPublisherConfirmType(
        CachingConnectionFactory.ConfirmType.CORRELATED);
factory.setPublisherReturns(true);

RabbitTemplate template = new RabbitTemplate(factory);
template.setMandatory(true);
```

This illustrates **manual configuration**; if using Spring Boot auto-configuration, use the YAML properties above or a consistent customizer—**do not** instantiate a second template unused by the test beans.

**Never enable `channelTransacted=true` on the same publisher channel used for confirms** to "be extra safe": AMQP transaction mode and publisher confirm mode are separate mechanisms and cannot share a channel. These tests focus on confirms/returns.

### 3.4. Declaring the Exact Test Topology

The test creates:

```text
RabbitMQ test broker
        |
        +-- direct exchange it.confirm.<random>
               |
               | binding key: "ok"
               v
            durable queue it.confirm.q.<random>

Publish:
  exchange=it.confirm.<random>, routingKey="ok"      -> ROUTED
  exchange=it.confirm.<random>, routingKey="absent"  -> NO_ROUTE
  exchange=it.missing.<random>, routingKey="ok"      -> 404 NOT_FOUND
```

Use a random suffix per test to avoid collisions with other runs. Do not create a queue named `absent` or any implicit binding for routing key `absent`. Do not configure an alternate exchange on this exchange.

## 4. Reference Integration Test Skeleton

Below is a Java test file using Spring Boot 3.x and Testcontainers 1.x. Imports cover key types; your IDE can auto-import `org.junit.jupiter.api.*`, `org.springframework.*`, `org.testcontainers.*`, and `org.assertj.core.api.Assertions.assertThat`.

### 4.1. Bootstrapping the Test App and RabbitMQContainer

```java
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.amqp.AmqpException;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitAdmin;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import java.util.UUID;
import java.util.concurrent.TimeUnit;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@SpringBootTest(
    classes = PublisherSignalsIT.Bootstrap.class,
    properties = {
        "spring.rabbitmq.publisher-confirm-type=correlated",
        "spring.rabbitmq.publisher-returns=true",
        "spring.rabbitmq.template.mandatory=true"
    })
class PublisherSignalsIT {

    @Container
    static final RabbitMQContainer BROKER = new RabbitMQContainer(
            DockerImageName.parse("rabbitmq:4.1-management"));

    @DynamicPropertySource
    static void rabbitProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.rabbitmq.host", BROKER::getHost);
        registry.add("spring.rabbitmq.port", BROKER::getAmqpPort);
        registry.add("spring.rabbitmq.username", BROKER::getAdminUsername);
        registry.add("spring.rabbitmq.password", BROKER::getAdminPassword);
    }

    @SpringBootConfiguration
    @EnableAutoConfiguration
    static class Bootstrap {
        // Spring Boot creates ConnectionFactory, RabbitTemplate,
        // and RabbitAdmin via auto-configuration.
    }

    @Autowired RabbitTemplate template;
    @Autowired RabbitAdmin admin;
    @Autowired ConnectionFactory connectionFactory;

    String exchange;
    String queue;

    @BeforeEach
    void prepare() {
        String suffix = UUID.randomUUID().toString();
        exchange = "it.confirm." + suffix;
        queue = "it.confirm.q." + suffix;

        DirectExchange x = new DirectExchange(exchange, true, false);
        Queue q = QueueBuilder.durable(queue).build();

        admin.declareExchange(x);
        admin.declareQueue(q);
        admin.declareBinding(
                BindingBuilder.bind(q).to(x).with("ok"));
    }

    @AfterEach
    void cleanup() {
        admin.deleteQueue(queue);
        admin.deleteExchange(exchange);
    }

    private CorrelationData publish(
            RabbitTemplate sendingTemplate,
            String targetExchange,
            String key,
            String body) {

        CorrelationData cd =
                new CorrelationData(UUID.randomUUID().toString());
        sendingTemplate.convertAndSend(targetExchange, key, body, cd);
        return cd;
    }

    private CorrelationData.Confirm awaitConfirm(CorrelationData cd)
            throws Exception {
        return cd.getFuture().get(10, TimeUnit.SECONDS);
    }

    // Test methods in the following sections belong inside this class.
}
```

Key details:

- `@DynamicPropertySource` retrieves the actual **host and mapped AMQP port** provided by Testcontainers; never hardcode localhost container ports.
- `RabbitAdmin.declareExchange/declareQueue/declareBinding` runs before publishing. Never register an auto-declared `@Bean DirectExchange` for the exchange you intend to verify as "missing".
- `@AfterEach` deletes only the **queue/exchange owned by the test**. In parallel CI runs, unique suffixes minimize collisions.
- Create only **one** `RabbitTemplate` configured by Boot with correlated confirms/returns. Never mutate global callbacks or `mandatory` on the shared template inside individual tests, as tests may run concurrently.
- `RabbitAdmin` exists when Rabbit auto-configuration and auto-declaration are enabled. If the project disables `spring.rabbitmq.dynamic` or replaces auto-configuration, declare/inject `RabbitAdmin` explicitly in the test.

**Testcontainers version note:** `org.testcontainers.containers.RabbitMQContainer` belongs to Testcontainers 1.x; in Testcontainers 2.x, the module/class package changed. Align your Testcontainers major version with your project dependencies before compiling.

### 4.2. Test A — Valid Exchange and Routing Key

Add to `PublisherSignalsIT`:

```java
@Test
void routablePublishGetsAckAndNoReturn() throws Exception {
    CorrelationData cd = publish(template, exchange, "ok", "event-A");

    CorrelationData.Confirm confirm = awaitConfirm(cd);

    assertThat(confirm.isAck()).isTrue();
    assertThat(cd.getReturn()).isNull();

    Object body = template.receiveAndConvert(queue, 3_000);
    assertThat(body).isEqualTo("event-A");
}
```

Three independent assertions:

1. **Confirm ACK**: the broker confirmed the publish.
2. **No return**: not returned by the broker as unroutable.
3. **Message retrieved from target queue**: topology actually delivered the message to the expected queue.

If another application consumer also reads from the test queue, assertion 3 can fail because **that consumer stole the message**. Use isolated queues, attach no competing `@RabbitListener`, and never test against a production queue with active consumers.

`receiveAndConvert(queue, 3_000)` is a test-only pull for inspecting the message. It does not represent a business consumer committing a DB transaction, and pulling the message ACKs/removes it from the queue depending on API/config.

### 4.3. Test B — Mandatory Return When No Binding Matches

```java
@Test
void unroutableMandatoryGetsAckAndReturn() throws Exception {
    CorrelationData cd = publish(
            template, exchange, "absent", "event-B");

    CorrelationData.Confirm confirm = awaitConfirm(cd);

    // Broker processed the publish, so it may ACK.
    assertThat(confirm.isAck()).isTrue();

    // Yet no queue received the message.
    var returned = cd.getReturn();
    assertThat(returned).isNotNull();
    assertThat(returned.getReplyCode()).isEqualTo(312);
    assertThat(returned.getReplyText()).contains("NO_ROUTE");
    assertThat(returned.getExchange()).isEqualTo(exchange);
    assertThat(returned.getRoutingKey()).isEqualTo("absent");

    // Queue only has binding key "ok".
    assertThat(template.receive(queue, 200)).isNull();
}
```

**Why does the test await the confirm first before reading the return?** With **correlated confirms + returns** properly configured, Spring AMQP ensures `CorrelationData.getReturn()` is populated **before** the confirm future completes with ACK for the returned message (provided callback rules are honored). Thus `awaitConfirm(cd)` is a valid barrier; the test does not need `Thread.sleep(1000)` to "let the return arrive".

RabbitMQ specifies that `basic.return` for an unroutable message with `mandatory=true` is sent **before** the publisher confirm. A **confirm ACK remains valid** after `NO_ROUTE` because the broker processed the publish and determined it was unroutable.

### 4.4. Test C — Sending to a Nonexistent Exchange

```java
@Test
void missingExchangeCausesFailureNotMandatoryReturn() throws Exception {
    String missingExchange = "it.missing."
            + UUID.randomUUID();

    CorrelationData cd =
            new CorrelationData(UUID.randomUUID().toString());

    boolean synchronousFailure = false;

    try {
        template.convertAndSend(
                missingExchange, "ok", "event-C", cd);
    } catch (AmqpException ex) {
        synchronousFailure = true;
    }

    if (!synchronousFailure) {
        // Failure may arrive asynchronously when the broker closes the channel.
        CorrelationData.Confirm confirm =
                cd.getFuture().get(10, TimeUnit.SECONDS);
        assertThat(confirm.isAck()).isFalse();
        // getReason() may contain channel closure details
        // but is not guaranteed to be the exact same string across versions.
    }

    // A missing exchange is not a basic.return(NO_ROUTE) case.
    assertThat(cd.getReturn()).isNull();
}
```

In RabbitMQ, a missing exchange triggers `404 NOT_FOUND` and closes the publishing **channel**. In Spring AMQP, the framework-generated negative confirm may include a `reason` describing the channel closure. Some conditions may throw synchronously; the test above accepts either form in a well-defined test environment.

**Important:** Never catch generic `Exception` and treat it as "test passed", as that masks connection errors, misconfigured test timeouts, and unrelated code bugs. Tests must distinguish:

- Synchronous failure of an AMQP client error type.
- Or asynchronous failure delivering a negative confirm within a bounded deadline.
- **No** mandatory return.
- If the test must assert exact `404 NOT_FOUND`, observe the shutdown signal or server logs and inspect `replyCode` on the channel exception in a dedicated integration test.

Some client versions may complete the `CompletableFuture` differently or throw exceptions when the connection drops simultaneously; distinguish that from a genuinely undeclared exchange rather than loosening assertions to accept any failure.

### 4.5. Test D — Without Mandatory: ACK Can Accompany a Dropped Message

Because the test `template` uses `mandatory=true`, create a **second test-only template** so global state is unchanged:

```java
@Test
void unroutableWithoutMandatoryCanAckWithoutReturn() throws Exception {
    RabbitTemplate nonMandatory =
            new RabbitTemplate(connectionFactory);
    nonMandatory.setMandatory(false);

    CorrelationData cd = publish(
            nonMandatory, exchange, "absent", "event-D");

    CorrelationData.Confirm confirm = awaitConfirm(cd);

    assertThat(confirm.isAck()).isTrue();
    assertThat(cd.getReturn()).isNull();
    assertThat(template.receive(queue, 200)).isNull();
}
```

When an exchange exists with no matching binding, RabbitMQ can **discard the message** if `mandatory=false` and no alternate exchange exists. Publisher confirm ACK still does not mean it entered a queue. This serves as a negative control to catch missing `mandatory`/returns configuration in an application.

### 4.6. Test E — Template Continues Publishing After a Channel Error

After a `404` error, **the old channel can no longer be used**. `CachingConnectionFactory` typically provisions a fresh channel on subsequent publishes; we can verify the application does not become "permanently wedged" just because one publish targeted a wrong exchange name.

```java
@Test
void validPublishWorksAfterMissingExchangeFailure() throws Exception {
    String missing = "it.missing." + UUID.randomUUID();
    CorrelationData bad =
            new CorrelationData(UUID.randomUUID().toString());

    try {
        template.convertAndSend(missing, "ok", "bad", bad);
        assertThat(awaitConfirm(bad).isAck()).isFalse();
    } catch (AmqpException expected) {
        // Channel hit a protocol error.
    }

    CorrelationData good =
            publish(template, exchange, "ok", "event-after-failure");

    assertThat(awaitConfirm(good).isAck()).isTrue();
    assertThat(good.getReturn()).isNull();
    assertThat(template.receiveAndConvert(queue, 3_000))
            .isEqualTo("event-after-failure");
}
```

Do not assert that "the exact same physical channel still works", because the protocol closes that channel. The goal is verifying **the connection factory/template recovers using a valid channel** and subsequent valid sends do not suffer cascading failures.

## 5. Observing 404 Errors via Channel/Connection Shutdown

`CorrelationData.Confirm.getReason()` may describe a NACK synthesized by the Spring framework after channel shutdown, yet tests should not hardcode a fixed substring like `"404 NOT_FOUND"` across all Spring/RabbitMQ versions.

When you need to verify the **exact protocol error code**, attach a test/diagnostics-only observer or inspect broker logs:

```java
CachingConnectionFactory cf = /* Application bean */;
cf.addConnectionListener(new ConnectionListener() {
    @Override
    public void onCreate(Connection connection) {
        // Do not mutate connection here.
    }

    @Override
    public void onShutDown(ShutdownSignalException signal) {
        // Record structured signal: reply code, classId, methodId...
        // Do not block the callback thread.
    }
});
```

Illustrative imports: `org.springframework.amqp.rabbit.connection.CachingConnectionFactory`, `org.springframework.amqp.rabbit.connection.ConnectionListener`, `org.springframework.amqp.rabbit.connection.Connection`, and `com.rabbitmq.client.ShutdownSignalException`.

**Distinction:** `ShutdownSignalException` is a channel/connection closure signal, not a `ReturnedMessage`. Broker logs typically show **`NOT_FOUND - no exchange '...' in vhost '...'`** for the channel error. If your application needs strict assertions on `404`, inspect the RabbitMQ client's signal directly and match `AMQP.Channel.Close.replyCode` instead of comparing full text messages that vary across versions.

Do not turn an exchange error test into a service-restart test: a channel closed by a protocol error **does not necessarily close the entire connection**. Other valid channels can keep operating.

## 6. Designing Non-Flaky Tests: Synchronizing on Real Signals

### 6.1. Do Not Use Thread.sleep to Wait for Returns

Wrong example:

```java
rabbitTemplate.convertAndSend(exchange, "absent", payload, cd);
Thread.sleep(500); // Hoping the broker already returned a result
assertThat(cd.getReturn()).isNotNull();
```

Slow CI machines, network lag, or broker load can make 500 ms insufficient, causing intermittent failures. Conversely, sleeping 5 seconds in every test bloats the suite while still guaranteeing nothing.

Use `cd.getFuture().get(timeout, unit)` to wait for the publisher confirm, then check the return because of the **return-before-confirm ordering** in this configuration. For uncorrelated conditions, use `CompletableFuture`/`CountDownLatch` in callbacks or `Awaitility` on observable state.

### 6.2. CorrelationData ID Must Be Unique per Publish

`CorrelationData` needs a distinct ID to differentiate concurrent publishes:

```java
String publishId = UUID.randomUUID().toString();
CorrelationData cd = new CorrelationData(publishId);

template.convertAndSend(exchange, key, body, cd);
CorrelationData.Confirm result = cd.getFuture()
        .get(10, TimeUnit.SECONDS);
```

Never reuse the same `CorrelationData` object across multiple outstanding messages. When retrying **the same business event**, keep the **business event ID** fixed while generating a new **publish attempt correlation ID** per attempt:

```text
eventId:         order-123-event-7       (kept stable across retries)
attemptId:       order-123-event-7/a1    (unique per publish attempt)
attemptId:       order-123-event-7/a2
RabbitMQ messageId/header eventId:       keep eventId stable
CorrelationData.id:                      attemptId
```

Logs and metrics can then correlate retry attempts without confusing ACK/NACK results from an older attempt with a newer attempt.

### 6.3. Do Not Mutate a Shared RabbitTemplate Between Tests

`RabbitTemplate.setMandatory(...)` and `setReturnsCallback(...)` mutate bean configuration. If two tests run in parallel and mutate the same template, a test awaiting a returned message may have `mandatory` disabled underneath it by another test.

Recommendations:

- Keep template configuration **immutable throughout tests**.
- If a negative control is needed, construct a separate template sharing the `ConnectionFactory`, as in Test D.
- Let each test own its own exchange, queue, binding, and IDs.
- Never share a queue consumed by another listener to prove routing.
- Avoid gratuitous `@DirtiesContext` after every test; only reset the context when a test mutates Spring infrastructure in a way that cannot be isolated cleanly.

### 6.4. Bound Timeouts to Prevent Hung Tests

A test can time out if the broker is down or confirm wiring is misconfigured. Use bounded deadlines (e.g., 10 seconds in lab tests) and capture diagnostic context: exchange name, routing key, correlation ID, broker endpoint/vhost, connection/channel errors, and pending confirms.

**Timeout does not equal negative confirm.** Never write:

```java
try {
    cd.getFuture().get(10, TimeUnit.SECONDS);
} catch (TimeoutException ignored) {
    // Wrong: treating timeout as a broker NACK.
}
```

Instead, tests must **fail with diagnostics**; production applications transition the publish to **UNKNOWN/RETRYABLE**, preserve the event ID, and recover via retry/idempotency.

## 7. ReturnsCallback and ConfirmCallback in Real Applications

Alongside `CorrelationData.getFuture()` and `getReturn()`, `RabbitTemplate` supports callbacks for centralized metrics and observability:

```java
@Configuration
public class PublisherSignalLogging {

    @Bean
    RabbitTemplate observedTemplate(ConnectionFactory cf) {
        RabbitTemplate template = new RabbitTemplate(cf);
        template.setMandatory(true);

        template.setReturnsCallback(returned -> {
            // Do not block; record metric + log safe metadata.
            log.warn("unroutable exchange={} routingKey={} code={} reason={}",
                    returned.getExchange(),
                    returned.getRoutingKey(),
                    returned.getReplyCode(),
                    returned.getReplyText());
        });

        template.setConfirmCallback((correlation, ack, cause) -> {
            String id = correlation == null
                    ? "unknown" : correlation.getId();
            log.info("publish attempt={} ack={} cause={}",
                    id, ack, cause);
        });
        return template;
    }
}
```

In this snippet, `log` is an SLF4J logger declared on the class. To use these callbacks, you still must enable `publisher-confirm-type=correlated` and `publisher-returns=true` on the connection factory, and `mandatory=true` on the template. Each template supports only **one** `ReturnsCallback` and **one** `ConfirmCallback`; if multiple components need notifications, fan out inside a coordinating callback rather than letting services overwrite each other.

Callbacks **must not perform slow operations** such as blocking DB writes, network calls, or waiting on another publish confirm. Returned-message sequencing also relies on callbacks not blocking for long; Spring AMQP applies callback timeout rules (including a ~60-second limit noted in docs) to avoid stalling confirms indefinitely.

**Source of truth for a publish attempt** should combine signals:

```text
send exception?
    | yes  -> FAILED / UNKNOWN, classify error type
    | no
    v
publisher confirm arrived?
    | no   -> UNKNOWN, retry with idempotency
    | nack -> FAILED / retry per reason
    | ack
    v
CorrelationData.getReturn() has message?
    | yes  -> UNROUTABLE, do not mark delivered
    | no   -> ACCEPTED_BY_BROKER per routing policy
```

Never assign a final state of `DELIVERED_TO_CONSUMER` from a publisher confirm alone. Broker acceptance does not mean `@RabbitListener` processed the message.

## 8. Additional Edge Cases to Verify

### 8.1. Alternate Exchanges Change Mandatory Outcomes

A direct exchange can be configured with an alternate exchange (AE). When a routing key misses primary bindings yet the AE routes it, the message enters a **fallback queue**; in that case, "missing binding = NO_ROUTE" no longer holds as in a minimal topology.

In integration tests, know whether an AE is configured. Do not assume `NO_ROUTE` mechanically just because no binding appears on the primary exchange. Write a dedicated test for the fallback queue: confirm ACK, no return, and the message lands in the fallback queue.

### 8.2. Publishing Can Succeed Even with Zero Consumers

A durable queue that exists with a valid binding can still accept messages even when **zero consumers are online**. Publisher confirm ACK does not wait for `@RabbitListener` to ACK the message.

```text
exchange -> queue (ready=1, consumer=0)  can still confirm ACK
```

Tests must not use "no listener running" to simulate unroutable messages. **Unroutable** means no matching **destination queue**, not a queue whose consumers are offline.

### 8.3. Missing Queue Differs from Missing Exchange

When publishing to the **default exchange `""`**, the routing key is the queue name. If that queue does not exist, the default exchange still **exists**, so with `mandatory=true` the publish normally becomes **`NO_ROUTE`**.

Conversely, publishing to a **nonexistent exchange name** triggers a channel exception. Target the right destination in tests to distinguish the two cases.

### 8.4. Producer Network Outages Can Create Unknown Outcomes

If the connection drops after the broker accepted the message but before the publisher receives the confirm, the message may already be in the queue even though `getFuture()` times out or the framework reports a channel/connection failure. On retry, the message may be sent a **second time**.

Therefore:

- Keep the business `eventId` stable.
- Make consumers idempotent via unique keys/DB transactions.
- Use a durable outbox if publish intent must survive process crashes.
- Never write tests asserting "a timeout guarantees no message entered the queue"; that assumption is unsafe.

### 8.5. Testing Publisher NACK Is Not Testing NO_ROUTE

Broker-generated publisher NACKs are a distinct and rarer condition; you cannot reliably trigger one simply with an unmatched routing key. For unroutable mandatory messages, the broker **still normally confirms ACK** after `basic.return`.

To test business logic for NACKs without breaking a real broker, you can **unit test the outcome classifier** using synthetic `Confirm(false, reason)` inputs, while still keeping integration tests for real protocol paths.

## 9. Progressive Practice Exercises

### Exercise 1 — Verify Broker ACK for a Valid Publish

Use the direct exchange, queue, and binding from section 4. Publish with routing key `ok`. Await the confirm via future, assert `ack=true`, `return=null`, and the queue actually holds the payload. Attach no competing listener on the test queue.

### Exercise 2 — Prove ACK Does Not Mean Queued

Publish to an existing exchange with routing key `absent` and `mandatory=true`. Assert **both ACK and returned message simultaneously**: reply code `312`, text `NO_ROUTE`, and empty target queue.

### Exercise 3 — Disable Mandatory

Use a dedicated `RabbitTemplate` with `setMandatory(false)`, same exchange, and an unbound key. Await confirm, assert ACK, no return, and empty queue. Explain why this test must never be used to mark business delivery as successful.

### Exercise 4 — Nonexistent Exchange

Publish to a unique undeclared exchange name. Verify synchronous failure or negative confirm, no returned message, and server logs or shutdown signal indicating `404 NOT_FOUND`. Do not expect `NO_ROUTE`.

### Exercise 5 — Recovery After Channel Close

Immediately after Exercise 4, use the same `RabbitTemplate` to publish to a valid exchange. Verify ACK and queue delivery. Explain that a **new channel** can be used while the old channel closed.

### Exercise 6 — Default Exchange

Publish to exchange `""` with a routing key matching an existing queue: must route. Publish to exchange `""` with a nonexistent queue name and `mandatory=true`: verify `NO_ROUTE`, not an exchange error.

### Exercise 7 — Alternate Exchange

Declare a primary exchange with an AE and a fallback queue. Publish with a routing key missing primary bindings yet routed by the AE. Observe ACK, no return, and the message in the fallback queue; compare with Exercise 2.

### Exercise 8 — Timeout and Idempotency

In an isolated lab, cut the connection or block confirms after publish to simulate an **unknown outcome**. Verify the application does not treat timeout as NACK; when retrying with the same event ID, the consumer prevents duplicate processing.

### Exercise 9 — Concurrent Publish Attempts

Send 100 messages concurrently, each with its own `CorrelationData`. Verify results correlate by correlation ID rather than a shared `lastConfirm` variable. When a few routing keys are invalid, only those matching correlation IDs receive a returned message.

### Exercise 10 — System Observability Report

Count `publisher_ack_total`, `publisher_nack_total`, `publisher_return_total`, `publisher_confirm_timeout_total`, and `channel_close_404_total`; log exchange/routing key, correlation ID, broker/vhost, and error type. Cross-check metrics against queue ready depth, message counts, and broker logs to prove unroutable messages and missing exchanges are never conflated.

**Passing criteria:** Tests run against a real broker, scenarios are isolated, no fixed `sleep` calls are used, confirms are distinguished from returns and channel failures, ACKs are never treated as consumer success, and retry/idempotency covers indeterminate publish outcomes.

## 10. Pull Request Checklist

Before merging changes involving RabbitMQ publishers, verify:

- [ ] Integration test exists for **routable → ACK + no return + queue receives message**.
- [ ] Integration test exists for **unroutable mandatory → ACK + NO_ROUTE**.
- [ ] Integration test exists for **missing exchange → channel failure/404; no return**.
- [ ] Tests use dedicated queues/exchanges with no competing consumers.
- [ ] `publisher-confirm-type=correlated`, `publisher-returns=true`, and `mandatory=true` are configured on the real beans.
- [ ] Distinct `CorrelationData` per publish attempt.
- [ ] Futures/callbacks awaited via signals and bounded timeouts, never `Thread.sleep`.
- [ ] On confirm timeout, application retains **UNKNOWN** state and retries safely with a stable event ID.
- [ ] Publisher confirms are never conflated with consumer ACKs or database commits.
- [ ] Negative control `mandatory=false` and alternate exchanges are evaluated if topology uses them.
- [ ] Callbacks are non-blocking, do not overwrite one another, and emit logs/metrics sufficient to classify failures.
- [ ] Recovery after `channel.close` is verified without reusing the closed channel itself.

## 11. Common Misconceptions

| Misconception | Reality |
|---|---|
| "`convertAndSend` returning cleanly means it reached the queue." | Publishing is async; verify confirms, returns, and routing. |
| "Confirm ACK means a queue definitely received it." | Unroutable messages can produce **ACK + return**. |
| "Mandatory return means the broker NACKed." | Returns and confirms are separate signals; unroutable normally ACKs. |
| "A missing exchange returns `NO_ROUTE`." | Missing exchanges cause channel exception `404 NOT_FOUND`, not `basic.return`. |
| "Without a consumer, messages get returned." | Existing queues/bindings still buffer messages with zero consumers. |
| "Enabling `publisher-returns` alone delivers `basic.return`." | You must also enable `mandatory` on the publish and have return handling wired. |
| "Timeout means the broker does not have the message." | Outcome is indeterminate; the broker may already have it. |
| "Using `Thread.sleep(1s)` safely checks returns." | Dependent on environment speed; await the confirm future or callback signal. |
| "With publisher confirms, `eventId` is unnecessary." | Retries after timeouts can create duplicates; idempotency is still required. |
| "Channel close breaks the entire RabbitMQ connection." | Protocol channel errors close only that channel; the connection can open other channels. |
| "Increasing timeouts fixes a missing exchange." | That is a topology/config bug to fix, not broker latency. |

## 12. Self-Check Questions

1. Why is `RabbitTemplate.convertAndSend` throwing no exception insufficient to prove a message reached the queue?
2. When an exchange exists but no binding matches, what signal does `mandatory=true` trigger?
3. Why can confirm ACK appear alongside `NO_ROUTE`?
4. Does a nonexistent exchange cause the broker to send `basic.return` or close the channel?
5. Is the default exchange `""` considered a nonexistent exchange?
6. When should `CorrelationData.getReturn()` be read to avoid a race in correlated confirms/returns mode?
7. Why can you not reliably trigger a publisher NACK test just by using an unmatched routing key?
8. If a confirm times out yet the broker stored the message, what can a retry cause? How do you mitigate the impact?
9. What does Testcontainers verify that `TestRabbitTemplate` or Mockito cannot reproduce?
10. Should you call `setMandatory(false)` on a shared `RabbitTemplate` while tests run in parallel?
11. When an exchange has an alternate exchange, how does an unroutable outcome differ from testing a direct exchange without an AE?
12. Are publisher confirms atomically linked with `@RabbitListener` ACK/DB commit?

**Suggested answers:** (1) publishing is async; (2) `basic.return`, typically `312 NO_ROUTE`, followed by confirm; (3) ACK confirms the broker processed the publish, not routing; (4) closes the channel with `404 NOT_FOUND`; (5) no; (6) after the confirm ACK future with correlated confirms + returns configured; (7) `NO_ROUTE` can still ACK; (8) duplicates, requiring stable event IDs/idempotent consumers/outbox; (9) real protocol behavior; (10) no, use a separate template; (11) fallback may route successfully so no return occurs; (12) no.

## 13. Summary

Publisher testing in **Spring AMQP** must separate **publisher confirms**, **mandatory returns**, and **protocol errors for nonexistent exchanges**:

- **Routable:** the broker can ACK, emits no return, and the message reaches the queue.
- **Unroutable into an existing exchange:** with `mandatory=true`, normally **ACK + `NO_ROUTE` return**; ACK does not prove successful routing.
- **Nonexistent exchange:** the broker **closes the channel with `404 NOT_FOUND`**, without `basic.return`; the client observes either a synchronous exception or an asynchronous negative confirm.

Use `CorrelationData.getFuture()` as the synchronization signal, inspect `getReturn()` after confirm when properly configured, run integration tests against real RabbitMQ, and isolate topology and IDs per test. In production applications, combine confirm/return outcomes, safe retries on timeout, durable event IDs, idempotent consumers, and observability to achieve end-to-end reliability; never treat publish ACK as business completion.

### References

- [Spring AMQP — RabbitTemplate, Correlated Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html): `CorrelationData`, futures, returned messages, missing exchange errors, and callbacks.
- [Spring AMQP — Testing Support](https://docs.spring.io/spring-amqp/reference/testing.html): `spring-rabbit-test`, `TestRabbitTemplate`, and integration testing choices.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): `basic.return`-before-confirm ordering and publisher ACK semantics.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): unroutable messages, `mandatory`, and channel exceptions when publishing to missing exchanges.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): return listeners, exceptions, and client publishing.
- [Testcontainers — RabbitMQ Module](https://java.testcontainers.org/modules/rabbitmq/): running real RabbitMQ in integration tests.
