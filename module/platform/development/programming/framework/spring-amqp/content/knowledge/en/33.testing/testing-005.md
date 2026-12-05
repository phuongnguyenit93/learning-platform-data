# Using RabbitListenerTestHarness to Observe Listener Invocations

## 1. The Problem: Successful Publishing Does Not Prove the Listener Ran

In a **Spring AMQP + RabbitMQ** system, a producer uses `RabbitTemplate` to publish to an **exchange**, the broker applies **bindings** to route the message to a **queue**, and a `@RabbitListener` processes it asynchronously. A test often starts like this:

~~~java
rabbitTemplate.convertAndSend("orders.events.x", "order.created", "ORD-101");
// How do we know @RabbitListener was invoked?
~~~

Immediately after `convertAndSend()`, the message may still be in flight, sitting in the queue, or not yet picked up by a consumer. Therefore, calling `Mockito.verify(listener).handle("ORD-101")` right away can fail **due to a race condition**, even when the application works properly. Conversely, if the test only verifies that `convertAndSend()` throws no exception, there is **no proof the listener was ever called**.

Spring AMQP provides the **`spring-rabbit-test`** module. Inside it, **`@RabbitListenerTest`** and **`RabbitListenerTestHarness`** let you verify what the listener actually received, how many times it ran, what value it returned, or what exception it threw.

**Learning objectives:**

1. Enable `@RabbitListenerTest` properly and obtain the `RabbitListenerTestHarness` bean.
2. Distinguish **spy** (Mockito) from **capture advice** (recording invocation data).
3. Wait for invocations arriving on the **listener container thread** without arbitrary `Thread.sleep()` calls.
4. Write one-way and request–reply tests using `RabbitTemplate`, `@RabbitListener`, and a real RabbitMQ broker.
5. Understand the harness's limitations when testing retries, ACKs, dead-lettering, idempotency, transactions, and topology.

> **Key point:** `RabbitListenerTestHarness` observes **listener methods inside the Spring context**. It is not a tool that reads messages directly from RabbitMQ, does not replace publisher confirms/consumer ACKs, and does not by itself prove that all business side effects have committed.

## 2. How Does the Harness Work?

`@RabbitListenerTest` is placed on a test `@Configuration` class. It configures a special bean post-processor, **`RabbitListenerTestHarness`**, replacing the standard `RabbitListenerAnnotationBeanPostProcessor` to add observability around `@RabbitListener` methods.

Two mechanisms:

| Mechanism | Enabled By | What It Observes | Key APIs |
| --- | --- | --- | --- |
| **Mockito spy** | `@RabbitListenerTest(spy = true)` | Which arguments the listener was called with and how many times; supports Mockito stubbing. | `getSpy(id)`, `verify(...)`, `getLatchAnswerFor(...)` |
| **Capture advice** | `@RabbitListenerTest(capture = true)` | Arguments, return values, and exceptions of real invocations; includes a queue for async waiting. | `getNextInvocationDataFor(id, wait, unit)` |

You can enable **both**:

~~~java
@RabbitListenerTest(spy = true, capture = true)
~~~

Annotation defaults:

- `spy = true`.
- `capture = false`.

Therefore, **simply writing `@RabbitListenerTest` does not let you call `getNextInvocationDataFor()` to retrieve captured data**. To capture `InvocationData`, set `capture = true`.

### 2.1. Observation Flow

~~~text
JUnit test thread
   |
   | RabbitTemplate.convertAndSend(...)
   v
exchange -- binding --> queue (RabbitMQ)
                             |
                             v
                   Listener container thread
                             |
                             v
                  @RabbitListener(id="ordersListener")
                             |
                    +--------+--------+
                    |                 |
                 Mockito spy       Capture advice
                    |                 |
          verify(...) after wait   arguments/result/throwable
                    |                 |
                    +--------+--------+
                             |
                             v
                   RabbitListenerTestHarness
                             |
               JUnit waits via latch / timed poll
~~~

**Mandatory requirement:** the listener must declare a **stable `id`** on `@RabbitListener` so the harness can locate the spy or captured invocations. `getSpy("ordersListener")` looks up by **listener ID**, not by Java method name, queue name, or Spring bean name if they differ.

According to official documentation, **`final` methods cannot be spied or advised** by this mechanism. Methods/classes using incompatible proxies can also cause issues; check your proxy structure and library version. If writing Kotlin code, remember that methods and classes are `final` by default unless configured with the appropriate `all-open` plugin.

## 3. Dependencies and Version Scope

The main examples use **Spring Boot 3.x + Spring AMQP 3.x**, Java 17+, JUnit Jupiter, and Mockito. The packages and observation methods shown below also appear in Spring AMQP 4.x docs, though Spring Boot starter names and Testcontainers module coordinates may differ across major release lines.

Maven:

~~~xml
<dependencies>
    <!-- Application running RabbitTemplate and @RabbitListener -->
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-amqp</artifactId>
    </dependency>

    <!-- JUnit Jupiter, AssertJ, Mockito, Spring Test -->
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>

    <!-- @RabbitListenerTest, RabbitListenerTestHarness, TestRabbitTemplate -->
    <dependency>
        <groupId>org.springframework.amqp</groupId>
        <artifactId>spring-rabbit-test</artifactId>
        <scope>test</scope>
    </dependency>

    <!-- Only needed if running a real broker via Testcontainers -->
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-testcontainers</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>rabbitmq</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>junit-jupiter</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

To use `@ServiceConnection` in the example, you need **Spring Boot 3.1+**, `spring-boot-testcontainers`, and a working Docker runtime. Dependency versions should be managed by a compatible Spring Boot BOM. For Spring Boot 4.x, check the matching starter and Testcontainers module names instead of mixing 3.x test artifacts with a 4.x runtime.

**Never place `spring-rabbit-test` in runtime/production scope** just to inspect listeners. The harness introduces Mockito/proxy test instrumentation into the context and is strictly for tests.

### 3.1. Key Imports

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.test.RabbitListenerTest;
import org.springframework.amqp.rabbit.test.RabbitListenerTestHarness;
import org.springframework.amqp.rabbit.test.RabbitListenerTestHarness.InvocationData;
import org.springframework.amqp.rabbit.test.mockito.LatchCountDownAndCallRealMethodAnswer;
~~~

`@RabbitListenerTest` is neither `@RabbitListener` nor `@SpringRabbitTest`:

- `@RabbitListener`: declares a consuming endpoint.
- `@RabbitListenerTest`: swaps in the harness bean post-processor to spy/capture endpoints that have an ID.
- `@SpringRabbitTest`: adds infrastructure beans to a Spring test context **that does not use Spring Boot auto-configuration**; it does not replace the harness on its own.

## 4. Preparing an Example with Two Listeners

We use two **test-only** queues and two distinct listeners:

- `auditListener` is **one-way**, accepting a String and returning `void`.
- `rpcListener` is **request–reply**, accepting a String and returning an uppercased String.

### 4.1. Test Topology

Use `AnonymousQueue` to create isolated queues with randomized names, avoiding collisions with production queues or other tests:

~~~java
// ListenerHarnessTopology.java
import org.springframework.amqp.core.AnonymousQueue;
import org.springframework.amqp.core.Queue;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class ListenerHarnessTopology {
    @Bean("harnessAuditQueue")
    Queue harnessAuditQueue() {
        return new AnonymousQueue();
    }

    @Bean("harnessRpcQueue")
    Queue harnessRpcQueue() {
        return new AnonymousQueue();
    }
}
~~~

This example uses RabbitMQ's **default exchange** (empty exchange name `""`): the routing key is the queue name. The default exchange automatically binds queues by name, so no extra direct exchange is needed for a basic lesson. When testing real business flows, provision dedicated exchanges, bindings, and routing keys to verify the full path.

Spring Boot typically configures `RabbitAdmin` to declare `Queue` beans when `spring.rabbitmq.dynamic` is enabled (the common default). This requires a real broker and queue-declaration permissions. `AnonymousQueue` is declared with a randomly generated name per context; never hardcode its name or read the queue name from a different context.

### 4.2. One-Way Listener

~~~java
// AuditEventListener.java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class AuditEventListener {
    @RabbitListener(
        id = "auditListener",
        queues = "#{harnessAuditQueue.name}"
    )
    public void handle(String eventId) {
        // Can invoke a real business service/repository here.
        // This lesson example focuses on observing invocations.
        System.out.println("Audit event: " + eventId);
    }
}
~~~

### 4.3. Request–Reply Listener

~~~java
// RpcExampleListener.java
import java.util.Locale;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class RpcExampleListener {
    @RabbitListener(
        id = "rpcListener",
        queues = "#{harnessRpcQueue.name}"
    )
    public String uppercase(String text) {
        return text.toUpperCase(Locale.ROOT);
    }
}
~~~

Each `@RabbitListener` has a **distinct ID**. Bean names `harnessAuditQueue` and `harnessRpcQueue` are referenced via SpEL `#{...}` when Spring configures the listeners. To run the example, these classes must reside in a package scanned by Spring Boot (or be `@Import`ed), and the application needs a `@SpringBootApplication`:

~~~java
// ListenerHarnessDemoApplication.java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ListenerHarnessDemoApplication {
    public static void main(String[] args) {
        SpringApplication.run(ListenerHarnessDemoApplication.class, args);
    }
}
~~~

In a real application, keep **test queues/fixtures** strictly in the test source set; never include test `AnonymousQueue` beans in production topology. The snippets above split classes by commented filenames so readers can place them in `src/test/java` or an appropriate demo module.

## 5. Enabling Spy and Capture Only in Tests

~~~java
// HarnessTestConfig.java (src/test/java)
import org.springframework.amqp.rabbit.test.RabbitListenerTest;
import org.springframework.boot.test.context.TestConfiguration;

@TestConfiguration(proxyBeanMethods = false)
@RabbitListenerTest(spy = true, capture = true)
public class HarnessTestConfig {
}
~~~

`@RabbitListenerTest` is an annotation from `spring-rabbit-test` that swaps the regular processor for **`RabbitListenerTestHarness`** and enables `@RabbitListener` detection via `@EnableRabbit`. Import this configuration into the Spring **test context**; never add it to your production `@SpringBootApplication`.

When running with `@SpringBootTest`, `RabbitTemplate`, `ConnectionFactory`, `RabbitAdmin`, and listener container factory beans are usually provided by auto-configuration. When using a minimal non-Boot Spring context, you must declare compatible beans yourself or use `@SpringRabbitTest` for basic infrastructure.

**If the harness bean is missing or `getSpy(id) == null`**, check these first: whether `@RabbitListenerTest` config was actually imported, whether the listener has an ID, whether the listener bean was processed by Spring, and whether the method is proxyable.

## 6. Integration Test with Real RabbitMQ via Testcontainers

Testcontainers starts an isolated RabbitMQ broker to verify the path **RabbitTemplate → broker → queue → listener container**. `@ServiceConnection` supplies connection details to Spring Boot, avoiding hardcoded ports mapped by Docker.

The example below assumes `ListenerHarnessDemoApplication`, `ListenerHarnessTopology`, `AuditEventListener`, `RpcExampleListener`, and `HarnessTestConfig` are in the same valid package as in earlier sections:

~~~java
// ListenerHarnessIntegrationTest.java
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.rabbit.test.RabbitListenerTestHarness;
import org.springframework.amqp.rabbit.test.RabbitListenerTestHarness.InvocationData;
import org.springframework.amqp.rabbit.test.mockito.LatchCountDownAndCallRealMethodAnswer;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Import;
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.doAnswer;
import static org.mockito.Mockito.verify;

@Testcontainers
@SpringBootTest(classes = ListenerHarnessDemoApplication.class)
@Import(HarnessTestConfig.class)
class ListenerHarnessIntegrationTest {

    @Container
    @ServiceConnection
    static RabbitMQContainer broker =
            new RabbitMQContainer("rabbitmq:4.1-management");

    @Autowired
    RabbitTemplate rabbitTemplate;

    @Autowired
    RabbitListenerTestHarness harness;

    @Autowired
    @Qualifier("harnessAuditQueue")
    Queue auditQueue;

    @Autowired
    @Qualifier("harnessRpcQueue")
    Queue rpcQueue;

    @Test
    void oneWayListenerWasCalled() throws Exception {
        // getSpy takes the exact @RabbitListener.id.
        AuditEventListener spy = harness.getSpy("auditListener");
        assertNotNull(spy);

        // Attach the Answer BEFORE sending so the invocation is not missed.
        LatchCountDownAndCallRealMethodAnswer answer =
                harness.getLatchAnswerFor("auditListener", 1);
        doAnswer(answer).when(spy).handle(anyString());

        // Default exchange: routing key = queue name.
        rabbitTemplate.convertAndSend(auditQueue.getName(), "evt-101");

        // Wait up to 10 seconds; do not call verify immediately after send.
        assertTrue(answer.await(10), "listener was not called");
        verify(spy).handle("evt-101");

        // Because capture=true, also inspect arguments/throwable.
        InvocationData data = harness.getNextInvocationDataFor(
                "auditListener", 5, TimeUnit.SECONDS);

        assertNotNull(data, "capture record not found");
        assertEquals("evt-101", data.getArguments()[0]);
        assertNull(data.getResult());       // void listener
        assertNull(data.getThrowable());    // listener did not throw
    }

    @Test
    void requestReplyListenerReturnedExpectedResult() throws Exception {
        // convertSendAndReceive waits for @RabbitListener's reply.
        Object reply = rabbitTemplate.convertSendAndReceive(
                rpcQueue.getName(), "spring amqp");
        assertEquals("SPRING AMQP", reply);

        InvocationData data = harness.getNextInvocationDataFor(
                "rpcListener", 5, TimeUnit.SECONDS);
        assertNotNull(data);
        assertEquals("spring amqp", data.getArguments()[0]);
        assertEquals("SPRING AMQP", data.getResult());
        assertNull(data.getThrowable());

        RpcExampleListener spy = harness.getSpy("rpcListener");
        assertNotNull(spy);
        verify(spy).uppercase("spring amqp");
    }
}
~~~

**When running this example:** place the test file in `src/test/java` and the Spring Boot app in a scanned package; Docker must be running. `spring-rabbit-test` and Mockito are test-scoped. If the project defines multiple `RabbitTemplate` or listener container factory beans, use `@Qualifier` to inject the right one rather than relying on an incidental `@Primary` bean.

### 6.1. Reading One-Way Results

In `oneWayListenerWasCalled()`:

1. `harness.getSpy("auditListener")` retrieves the Mockito spy created by the harness for that listener ID.
2. `getLatchAnswerFor("auditListener", 1)` builds a specialized `Answer` with a count-1 latch; it **calls the real method** instead of stubbing out all business logic.
3. `doAnswer(answer).when(spy).handle(anyString())` attaches the Answer **before sending the message**.
4. `rabbitTemplate.convertAndSend(...)` publishes through the real broker.
5. `answer.await(10)` blocks the test thread up to **10 seconds** for the listener method to execute.
6. `verify(spy).handle("evt-101")` checks the invocation argument, and `InvocationData` lets you inspect the return value/exception as well.

**Why not use `Thread.sleep(1000)`?** Consumer startup, Docker scheduling, and broker routing durations vary between CI and local machines. Short sleeps cause flaky tests; long sleeps slow down the suite needlessly. Timed waits via latch/capture wait for **the exact event** and finish early as soon as it arrives.

**Why use `harness.getLatchAnswerFor(...)` instead of a custom `CountDownLatch` inside `doAnswer`?** Spring AMQP wraps listeners in proxies/spies; the harness-provided Answer is configured to **forward to the real delegate** properly. Writing a custom Answer that fails to forward properly can count an invocation while **the real listener logic never executes**, producing misleading results.

### 6.2. Reading Request–Reply Results

In `requestReplyListenerReturnedExpectedResult()`, `RabbitTemplate.convertSendAndReceive(...)` already waits for the reply, so we do not need a long wait before checking the response. Still, calling `getNextInvocationDataFor("rpcListener", 5, SECONDS)` is useful to inspect **the actual listener invocation data**, rather than relying solely on the converted response returned to the caller.

`InvocationData.getArguments()` reflects the method arguments after Spring's parameter conversion/resolution, not necessarily raw AMQP bytes. `getResult()` is the method's return value; `getThrowable()` is the captured exception if the method threw.

Note: a request–reply test with real RabbitMQ confirms the path to the listener and the reply returning through the broker, but **does not by itself prove publisher confirms for other publishes or completion of business transactions outside the method**.

### 6.3. What Can Cause the Test to Fail at Startup?

| Symptom | Common Causes |
| --- | --- |
| Cannot connect to RabbitMQ | Docker/Testcontainers not running, container runtime disallowed by policy, container not ready. |
| Cannot create `AnonymousQueue` | `RabbitAdmin` did not declare the queue, user lacks configure permissions, listener started before topology. |
| `RabbitListenerTestHarness` bean not found | Missing `@Import(HarnessTestConfig.class)` or missing `spring-rabbit-test` dependency. |
| `getSpy("auditListener") == null` | Wrong annotation ID, `spy=false`, listener not processed by harness, or non-proxyable method. |
| No `InvocationData` | `capture=false`, wrong listener ID, test reads too early, or listener never ran. |
| Message never reaches listener | Wrong queue/routing, container not started, competing consumer, message converter error. |

Do not jump to increasing the timeout from 10 seconds to several minutes. First inspect beans, consumers/containers, queues/exchanges/bindings, and broker logs; long timeouts often just mask races or topology bugs.

## 7. Capture-Only Tests: No Mockito Spy Needed

When you only want to **observe arguments, results, and exceptions** without Mockito stubbing/verifying, switch the configuration:

~~~java
@TestConfiguration(proxyBeanMethods = false)
@RabbitListenerTest(spy = false, capture = true)
public class CaptureOnlyHarnessConfig {
}
~~~

The test then simply sends and awaits capture:

~~~java
rabbitTemplate.convertAndSend(auditQueue.getName(), "evt-202");

InvocationData data =
        harness.getNextInvocationDataFor("auditListener", 10, TimeUnit.SECONDS);

assertNotNull(data, "listener did not invoke within deadline");
assertEquals("evt-202", data.getArguments()[0]);
assertNull(data.getResult());
assertNull(data.getThrowable());
~~~

**Use only one matching `@RabbitListenerTest` configuration per test context.** `CaptureOnlyHarnessConfig` is an **alternative to `HarnessTestConfig`** from section 5, not an extra bean to import into the same test. Because `spy=false`, `getSpy("auditListener")` will not return a Mockito spy for `verify`.

The strength of `getNextInvocationDataFor(id, wait, unit)` is that it reads from a **per-listener-ID capture queue** and blocks the test thread up to the deadline. You never need to pollute production code with latches or debug flags.

## 8. Waiting for Multiple Invocations and Checking Order

Example listener receiving 3 messages:

~~~java
String[] events = {"evt-1", "evt-2", "evt-3"};
for (String event : events) {
    rabbitTemplate.convertAndSend(auditQueue.getName(), event);
}

for (String expected : events) {
    InvocationData data = harness.getNextInvocationDataFor(
            "auditListener", 10, TimeUnit.SECONDS);
    assertNotNull(data);
    assertEquals(expected, data.getArguments()[0]);
    assertNull(data.getThrowable());
}
~~~

The snippet above **is only valid when the test intentionally configures a single consumer, a single queue, and sequential processing**. With multiple consumers or concurrency > 1, listener completion order **does not always match publish order**. In that case, collect all 3 IDs and assert the **set of values**, rather than asserting an unguaranteed order.

Spy variant with a multi-count latch:

~~~java
AuditEventListener spy = harness.getSpy("auditListener");
LatchCountDownAndCallRealMethodAnswer answer =
        harness.getLatchAnswerFor("auditListener", 3);
doAnswer(answer).when(spy).handle(anyString());

for (int i = 1; i <= 3; i++) {
    rabbitTemplate.convertAndSend(auditQueue.getName(), "batch-" + i);
}

assertTrue(answer.await(10));
verify(spy).handle("batch-1");
verify(spy).handle("batch-2");
verify(spy).handle("batch-3");
~~~

Here `await(10)` means **10 seconds** and only signals that the latch reached the expected count. When retries or redeliveries occur, three listener invocations **might not correspond to three distinct logical messages**. To prove "each event succeeded exactly once", rely on **`eventId` + DB/inbox records + business assertions**, not invocation counts alone.

### 8.1. Do Not Use verifyNoMoreInteractions While Running Asynchronously

An assertion like `verify(spy, times(1)).handle("evt-1")` only reflects the moment it executes. If the container can retry later, the test does not prove the listener will **never** be called again. Correctness under at-least-once delivery should be verified via idempotency keys and business state.

In strict ordering tests, control consumer count, prefetch, retries, isolated queues, clean data, and synchronization before asserting. Never assume global ordering across multiple queues or consumers in RabbitMQ.

## 9. Verifying Method Errors via InvocationData

A major advantage of `capture=true` is capturing exceptions thrown by the method. Extended listener example:

~~~java
// Example failing listener; needs a dedicated queue in the test.
@RabbitListener(id = "invalidEventListener", queues = "harness.invalid.q")
public void validate(String payload) {
    if (payload.startsWith("INVALID:")) {
        throw new IllegalArgumentException("invalid test event");
    }
}
~~~

Test reading the exception:

~~~java
rabbitTemplate.convertAndSend("harness.invalid.q", "INVALID:abc");

InvocationData data = harness.getNextInvocationDataFor(
        "invalidEventListener", 10, TimeUnit.SECONDS);

assertNotNull(data);
assertEquals("INVALID:abc", data.getArguments()[0]);
assertNotNull(data.getThrowable());
assertEquals("invalid test event",
        data.getThrowable().getMessage());
~~~

**Important warning:** this is an extension snippet and cannot run standalone without declaring queue `harness.invalid.q` and registering the listener in the test context. When a listener throws, the container may retry or **requeue infinitely** by default; an unbounded error test can generate thousands of invocations and hang CI.

To verify **reject once and route to DLQ**, the test needs:

- Properly declared input queue and dead-letter exchange/queue.
- Container factory with `defaultRequeueRejected=false` or bounded retries + appropriate recoverer.
- Listener throwing a non-retryable exception or exhausting configured attempts.
- Assertions **on the DLQ** or business data, not merely `InvocationData.getThrowable()`.

`getThrowable()` only proves the method threw an error; it **does not tell you whether the broker NACKed, requeued, or dead-lettered the message**. Those decisions happen in the container and broker after the listener call completes.

## 10. Mockito Spy, Delegate, and LambdaAnswer: Using Them Correctly Without Breaking Tests

`harness.getSpy(id)` is a **Mockito spy**, meaning it can invoke real logic or be stubbed. How you write the test determines whether business code actually executes.

### 10.1. Stubbing Can Hide Business Bugs

Consider this hypothetical snippet:

~~~java
AuditEventListener spy = harness.getSpy("auditListener");

// Arbitrary stubbing with an Answer that does not forward to the real method:
doAnswer(invocation -> null)
        .when(spy).handle(anyString());
~~~

If the test then only checks `verify(spy).handle("evt-101")`, it can **PASS even though the body of `handle` never ran**. That tests only that the method was invoked, not the execution outcome.

To keep real logic running while counting `void` calls, prefer:

~~~java
LatchCountDownAndCallRealMethodAnswer answer =
        harness.getLatchAnswerFor("auditListener", 1);
doAnswer(answer).when(spy).handle(anyString());
~~~

This Answer is designed by Spring AMQP to **forward invocations to the matching delegate**. For custom Answers, Spring docs emphasize using proper delegate forwarding; otherwise you risk infinite recursion back into the spy or bypassing real logic.

### 10.2. getDelegate(id)

`getDelegate("auditListener")` returns the **real** underlying listener object beneath the spy. It is useful when writing a custom Answer that still invokes the real method, or when debugging proxy behavior that makes a test misread a call.

~~~java
AuditEventListener actual = harness.getDelegate("auditListener");
assertNotNull(actual);

AuditEventListener spy = harness.getSpy("auditListener");
assertNotNull(spy);
// spy and delegate do not serve the same observation purpose.
~~~

**Never call `getDelegate(...).handle(...)` to simulate broker delivery.** Direct calls to the delegate bypass RabbitMQ, the listener adapter, conversion, error handling, and ACKs. Broker-backed tests should publish via `RabbitTemplate`.

### 10.3. LambdaAnswer

`harness.getLambdaAnswerFor(id, callRealMethod, callback)` supplies a `LambdaAnswer` tailored for the spy. You can use it to inspect the return value or perform extra processing when the method returns:

~~~java
RpcExampleListener spy = harness.getSpy("rpcListener");

var answer = harness.<String>getLambdaAnswerFor(
        "rpcListener",
        true,  // still invokes the real method
        (invocation, realResult) -> realResult);

doAnswer(answer).when(spy).uppercase(anyString());
~~~

This example returns the real result; the callback can add checks or transform the result in special tests. If the callback intentionally alters the return value, the response sent back to the caller can change too—**do not mistake that for the original production logic**. When you only need to inspect the return value, `capture=true` and `InvocationData.getResult()` are usually clearer.

In Spring AMQP 2.2.3+, these Answer helpers also collect exceptions; for instance, `answer.getExceptions()` helps diagnose whether the delegate threw. You still need separate verification for ACKs/retries/DLQs.

## 11. TestRabbitTemplate: When Is a Real RabbitMQ Broker Unnecessary?

The `spring-rabbit-test` module also includes **`TestRabbitTemplate`**. It locates listener containers in the Spring context and **invokes message listeners directly** inside the test, **without a running RabbitMQ broker**. It supports basic routing **by queue name** and request–reply for listeners that return values.

Comparison:

| Capability | `TestRabbitTemplate` (Brokerless) | `RabbitTemplate` + RabbitMQ/Testcontainers |
| --- | --- | --- |
| Invokes listener logic through Spring adapter | Yes, with simulation limits. | Yes, through a real broker. |
| Routes via real exchanges and bindings | **No**; simulates by queue name only. | Yes. |
| Tests consumer concurrency and broker redelivery | Does not fully reflect real behavior. | Can be tested with proper configuration. |
| Tests ACK/NACK, DLX, publisher confirms | Cannot replace a real broker. | Yes, if the test actively observes them. |
| Test speed | Fast, no Docker required. | Slower, must start/declare broker. |
| Works with harness to observe methods | Possible, in a properly configured Spring context. | Yes, full message path. |

Example invoking `TestRabbitTemplate` by queue name:

~~~java
// Example when the test context has registered TestRabbitTemplate
// and the corresponding listener containers.
testRabbitTemplate.convertAndSend("test.orders.q", "evt-501");

InvocationData data = harness.getNextInvocationDataFor(
        "ordersListener", 1, TimeUnit.SECONDS);
assertNotNull(data);
assertEquals("evt-501", data.getArguments()[0]);
~~~

**This snippet illustrates usage**, not a standalone test: it requires a `TestRabbitTemplate` bean, matching queue/listener ID, and a Spring context with listener containers. In brokerless tests, the listener method can run **immediately on the test thread**, so there is no broker timing to wait for; still, distinguish this simulated path from real production operation.

Whenever a test must verify **exchange types, routing keys, queue bindings, retries, DLQs, publisher confirms, or AMQP transactions**, choose real RabbitMQ/Testcontainers. If you only need to test data-processing methods, a plain unit test calling the service directly works without the harness.

## 12. Where Does the Harness Fit in a Testing Strategy?

Organize tests into layers, each with a distinct scope and speed:

| Test Type | Real Components | Recommended Assertions |
| --- | --- | --- |
| **Business service unit test** | Java service, mocked repository or test DB. | Input/output, validation, idempotency, and business logic. |
| **Brokerless listener adapter test** | Spring listener adapter, `TestRabbitTemplate`, harness. | Conversion, method arguments, replies, listener-level exceptions. |
| **Broker-backed integration test** | `RabbitTemplate`, RabbitMQ, listener container, harness. | Message reaches right listener, arguments, result/throwable, broker interaction. |
| **Reliability integration test** | Broker, real DB or Testcontainers, retry/DLX/ACK. | DB commit, duplicate-safe behavior, DLQ, redelivery, and recovery. |
| **End-to-end test** | Real or production-like multi-service/DB/broker setup. | Business completion criteria and end-to-end latency. |

### 12.1. What the Harness Does Not Prove by Itself

| Harness Check | Cannot Be Inferred |
| --- | --- |
| `getSpy(id)` is non-null | That the broker is healthy or the queue exists. |
| `verify(spy).handle("evt-1")` | That publisher confirm ACK or DB commit succeeded. |
| `getResult() == "OK"` | That the reply reached the caller or was accepted downstream. |
| `getThrowable() != null` | That RabbitMQ rejected, requeued, or dead-lettered the message. |
| A single invocation | That the message will never be redelivered in the future. |
| Two invocations with identical payload | That the producer definitely published twice. |

When testing business flows, **also assert database outcomes/side effects**. For instance, if a listener creates a shipment task, the harness can tell you the listener was invoked, while a reliability test must verify the task table has exactly one row for `eventId` in the expected state.

### 12.2. Testing Producers and Consumers Independently

A consumer might work while the producer publishes with the wrong routing key. So you can separate:

- **Publisher test:** send through an exchange, verify publisher confirms/returns and arrival in the target queue. Harness is not needed yet.
- **Listener test:** inject a message directly into the queue, use the harness to confirm arguments/result/throwable.
- **Full integration test:** publish through the real business path, then verify both listener and DB state.

Especially in multi-broker/multi-vhost systems, listener tests must use the right `ConnectionFactory` and container factory; a harness bean cannot tell by listener ID alone whether the test connection points to the right broker.

## 13. Flakiness Bugs and Designing Stable Tests

### 13.1. Do Not Assume the Listener Runs Immediately After Publish

Wrong:

~~~java
rabbitTemplate.convertAndSend(queueName, "evt-1");
verify(harness.getSpy("auditListener")).handle("evt-1");
~~~

The `verify` on the JUnit thread can run **before** the consumer thread. Instead, use `getLatchAnswerFor` or `getNextInvocationDataFor` with a bounded timeout. Mockito `timeout(...)` can also help, though it does not replace an Answer mechanism that ensures the real method runs like the harness Answer does.

### 13.2. Do Not Share a Queue Across Tests

If two test classes share a fixed queue on a local RabbitMQ instance, a consumer in test A can steal test B's message. As a result, test B intermittently times out or passes.

Countermeasures:

1. Use an **isolated Testcontainers broker** scoped per suite/class appropriately.
2. Use `AnonymousQueue` or queue names with unique suffixes if tests truly run in parallel.
3. Do not start multiple competing listeners on the same queue unless specifically testing competing consumers.
4. Never point CI at production RabbitMQ or a shared vhost holding live business messages.

### 13.3. Cleaning Up Capture Queues and Mockito Interactions

`getNextInvocationDataFor(...)` **pops one record from the capture queue**. If an earlier test triggered an invocation without reading it, a later test reading the same listener ID may receive the **stale record**. Never reuse a Spring context and queue in a way that leaks state between tests.

Mockito spies retain interaction history, so `verify(spy, times(1))` in a later test can count invocations from a previous test if the context is shared. Isolate test contexts, use dedicated queues/IDs, or reset interactions in a controlled way—**only reset after confirming no async invocations are still in flight**, and never reset a spy mid-execution.

### 13.4. Container Startup and Timeouts

Check before publishing:

- RabbitMQ container is ready and connections can be established.
- Queues were declared by `RabbitAdmin`.
- Listener container is started and actively consuming the target queue.
- No startup exceptions from `MessageConverter`, SpEL, or bean resolvers.

If needed, inspect `RabbitListenerEndpointRegistry` to check container state by ID:

~~~java
import org.springframework.amqp.rabbit.listener.RabbitListenerEndpointRegistry;

// Inject registry into the test.
var container = registry.getListenerContainer("auditListener");
assertNotNull(container);
assertTrue(container.isRunning());
~~~

Container **`isRunning()`** proves lifecycle startup, **not that the broker has assigned a consumer yet or that messages will process instantly**. The primary synchronization condition must still await the actual invocation/side effect.

### 13.5. Concurrency, Retries, and Assertion Precision

When processing asynchronously with multiple consumers:

- Never assert global ordering unless an ordering contract guarantees it.
- Never infer unique business event counts from invocation counts when retries exist.
- Never wait indefinitely; set explicit deadlines and log state on timeout.
- Avoid Answer callbacks that hold locks for long, perform slow HTTP calls, or trigger publish loops.
- For retryable errors, assert by **`eventId` and final outcome**, not just method arguments.

When testing that a message retries exactly 3 times, configure an explicit retry policy/ACK mode and observe attempts at the proper layer. Never treat `getLatchAnswerFor("id", 3)` as a way to configure retries.

## 14. Real-World Scenario: Listener Creates a Business Record

Suppose `OrderCreatedListener` receives `order.created` and creates a fulfillment task:

~~~java
@RabbitListener(
    id = "orderCreatedListener",
    queues = "fulfillment.order.created.q"
)
public void onOrderCreated(String json) {
    OrderCreated event = decoder.decode(json);
    fulfillmentService.acceptOnce(event.eventId(), event.orderId());
}
~~~

In a full integration test, do not write only:

~~~java
verify(harness.getSpy("orderCreatedListener"))
        .onOrderCreated(anyString());
~~~

That proves the method was called with a String, **not** that JSON parsed properly, that `acceptOnce` committed, or that a task was created exactly once.

A thorough verification sequence:

1. Publish an event with `eventId=evt-700`, `orderId=ORD-700` to the exchange using a real `RabbitTemplate`.
2. Use harness capture to wait for `orderCreatedListener` to be invoked with the matching JSON.
3. Verify the database contains **one task** with the expected `eventId/orderId` and state.
4. Republish the same payload to simulate redelivery or duplicate publishing.
5. Verify the harness may observe **two listener invocations**, while the database **still has only one task** thanks to unique constraints and idempotency logic.
6. Simulate a DB failure before commit, ensuring no false inbox completion is recorded; verify retry/DLQ behavior per policy.
7. Verify publisher confirms, ACKs, queue depth, and DLQs separately when the test goal is end-to-end reliability.

Here, asserting **two method calls** alongside **one business side effect** is completely consistent. RabbitMQ and Spring AMQP operate with at-least-once semantics; therefore, idempotency tests must rely on durable state.

## 15. RabbitListenerTestHarness API Reference Table

| API | Requirement | Purpose and Notes |
| --- | --- | --- |
| `@RabbitListenerTest` | `spring-rabbit-test`, placed on test configuration. | Enables the harness; defaults to `spy=true, capture=false`. |
| `harness.getSpy("id")` | `spy=true`, listener has an `id`. | Retrieves the Mockito spy for `verify` or `doAnswer`. |
| `harness.getDelegate("id")` | Listener has an `id` and is processed by the harness. | Retrieves the underlying real listener object for advanced Answers/proxy inspection. |
| `harness.getLatchAnswerFor("id", count)` | `spy=true`; commonly used for `void` methods. | Answer that calls the real method and counts down a latch; `await(seconds)`. |
| `harness.getLambdaAnswerFor("id", true, callback)` | `spy=true`. | Callback tied to the real method's result, able to inspect/adjust values in tests. |
| `harness.getNextInvocationDataFor("id", wait, unit)` | **`capture=true`**. | Pops the next invocation with a bounded wait; returns `null` on timeout. |
| `data.getArguments()` | Non-null `InvocationData`. | Arguments passed to the listener method. |
| `data.getResult()` | Non-null `InvocationData`. | Method return value; `null` for `void` or null-returning methods. |
| `data.getThrowable()` | Non-null `InvocationData`. | Exception thrown by the method if any; does not itself report ACK/NACK. |

**Tips for choosing an approach:**

- **Only need invocations, arguments, results, exceptions** → `@RabbitListenerTest(spy=false, capture=true)` and `getNextInvocationDataFor` is concise.
- **Need `Mockito.verify`, stubbing, or latch counts** → `spy=true` and `getSpy`; for `void` methods use `getLatchAnswerFor`.
- **Want both Mockito and capture** → `spy=true, capture=true`, as in the integration example.
- **Want to verify exchange–binding–queue, ACK, DLQ, publisher confirms** → requires a real broker or test environment backed by a real broker.

## 16. Practice Exercise

**Context:** a service receives `payment.completed` events. After the listener runs, the system saves a business record and may emit a follow-up event. The immediate goal is proving the listener received the right message data, then expanding to reliability testing.

**Implementation steps:**

1. Declare a test queue and listener `@RabbitListener(id = "paymentListener", queues = "...")` with a non-`final` method.
2. Add `spring-rabbit-test`, JUnit Jupiter, Mockito, and Spring Boot test support dependencies.
3. Create `@TestConfiguration @RabbitListenerTest(spy=true, capture=true)` and import it into the test context.
4. Run RabbitMQ via Testcontainers or an isolated test broker; declare the exchange, queue, and binding for `payment.completed`.
5. Use `RabbitTemplate.convertAndSend` to send a message with a test `eventId`.
6. Attach `getLatchAnswerFor("paymentListener", 1)` **before sending**, wait, and `verify` the spy.
7. Read `InvocationData` to inspect arguments, return value, and throwable.
8. Send a malformed message, observe `getThrowable()`, and verify retries/DLQ via broker state; ensure no infinite requeue occurs.
9. Send two messages with the same `eventId` and assert the database records only one business change via idempotency.
10. Run 2 concurrent consumers and adjust assertions to check the **set of received messages** rather than publish order.

### Self-Check Questions

**Q1.** A test calls `convertAndSend()` and immediately runs `verify(spy)`, failing intermittently. Why?

**A:** Listeners execute on container threads and receive messages asynchronously through the broker. `convertAndSend()` returning does not guarantee the listener has executed yet. Use `getLatchAnswerFor` or `getNextInvocationDataFor` with a timeout to synchronize.

**Q2.** `@RabbitListenerTest` is declared, yet `getNextInvocationDataFor` returns nothing. What should you check?

**A:** `capture` defaults to **false**. You need `@RabbitListenerTest(capture=true)`, a listener `id`, a proxyable method, and the test actually publishing to the right queue.

**Q3.** Why does `harness.getSpy("orders")` return `null` even though a method named `orders` exists?

**A:** `getSpy` looks up **`@RabbitListener.id`**, not the method name. It can also be `null` if `spy=false`, test config wasn't imported, or the method cannot be spied.

**Q4.** `InvocationData.getThrowable()` shows `IllegalArgumentException`. Can you conclude the message went to the DLQ?

**A:** No. The exception is recorded at method invocation; ACK/requeue/reject and dead-lettering are decided afterward by the listener container, error handler, retry policy, and broker.

**Q5.** A spy test uses `doAnswer(invocation -> null)` on a `void` listener and `verify` PASSES. Is it certain the business logic ran?

**A:** Not yet. That stubbing can block the real method. Use `harness.getLatchAnswerFor` to forward to the delegate, or verify business outcomes independently.

**Q6.** Why doesn't `TestRabbitTemplate` replace real RabbitMQ when testing exchanges and bindings?

**A:** It invokes listeners via the Spring context and only simulates routing by **queue name**, without running real broker routing, publisher confirms, ACKs, or dead-lettering.

**Q7.** The harness records 2 listener invocations for the same `eventId`, while the database has 1 task. Is the test failing?

**A:** Not necessarily. That can be expected duplicate/redelivery handling under at-least-once delivery combined with an idempotent consumer. Business assertions should ensure **exactly one side effect**.

## 17. Quality Checklist Before Adding Tests to CI

- [ ] `spring-rabbit-test` and Mockito dependencies are in **test scope**.
- [ ] `@RabbitListenerTest` lives only in properly imported test configuration.
- [ ] Every observed listener has an **explicit, unique `id`**.
- [ ] Listener methods are non-`final` and compatible with the harness proxy mechanism.
- [ ] Tests configure `spy`/`capture` intentionally rather than relying on defaults when capture is required.
- [ ] One-way messages use **timed waits**, never guesswork `Thread.sleep`.
- [ ] `void` spies use `getLatchAnswerFor` so the real method executes.
- [ ] Tests drain the expected `InvocationData` and do not leak stale records across tests.
- [ ] Queues/brokers are isolated per test; no external consumers compete for test messages.
- [ ] When running concurrently, assertions do not assume unguaranteed ordering.
- [ ] Error tests enforce **bounded retries** and deadlines, avoiding hot loops.
- [ ] Reliability tests include explicit assertions on **DB commits, ACK/NACK, DLQ, outbox/inbox, and idempotency**.
- [ ] Broker-backed tests never connect to production RabbitMQ.

## 18. Summary

**`RabbitListenerTestHarness`** is the **`spring-rabbit-test`** utility for observing **`@RabbitListener`** methods in Spring AMQP applications. By enabling `@RabbitListenerTest` with `spy` and `capture`, tests can use **`Mockito.verify`**, **`LatchCountDownAndCallRealMethodAnswer`**, or **`InvocationData`** to confirm listeners are called with the expected arguments, return values, and exceptions.

The essence of asynchronous testing is **waiting for the right event** via latches or timed capture instead of sleeping or verifying immediately after publish. When you need to test real **RabbitMQ** capabilities, use Testcontainers/a real broker; and when end-to-end reliability matters, add checks for **exchange–queue–binding, publisher confirms, ACKs, retries, dead-lettering, transactions, idempotency, and business state**. The harness is a listener observation tool, **not standalone proof that messages were reliably delivered and processed**.

### References

- [Spring AMQP Reference – Testing Support](https://docs.spring.io/spring-amqp/reference/testing.html): `@RabbitListenerTest`, spy/capture, `RabbitListenerTestHarness`, `TestRabbitTemplate`.
- [Spring AMQP 3.2 – Testing Support](https://docs.spring.io/spring-amqp/reference/3.2/testing.html): documentation matching the 3.x release line used in the examples.
- [Javadoc – RabbitListenerTestHarness (Spring AMQP 3.2)](https://docs.spring.io/spring-amqp/docs/3.2.5/api/org/springframework/amqp/rabbit/test/RabbitListenerTestHarness.html): `getSpy`, `getDelegate`, `getLatchAnswerFor`, `getNextInvocationDataFor`.
- [Javadoc – RabbitListenerTest](https://docs.spring.io/spring-amqp/docs/3.2.5/api/org/springframework/amqp/rabbit/test/RabbitListenerTest.html): `spy` and `capture` defaults.
- [Javadoc – LatchCountDownAndCallRealMethodAnswer](https://docs.spring.io/spring-amqp/docs/3.2.x/api/org/springframework/amqp/rabbit/test/mockito/LatchCountDownAndCallRealMethodAnswer.html): `await` and invoking the real delegate.
- [Spring Boot 3.5 – Testcontainers and Service Connections](https://docs.spring.io/spring-boot/3.5/reference/testing/testcontainers.html): `@ServiceConnection` and test broker connectivity.
- [RabbitMQ – Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): differences between listener invocation, ACK, and publish confirms.
