# LatchCountDownAndCallRealMethodAnswer and Waiting for Asynchronous Outcomes

> **Chapter:** Testing. **Scope:** in **SPRING_AMQP**, applications send messages via `RabbitTemplate`, route through exchanges/queues/bindings, and process them with `@RabbitListener`. This lesson focuses on **waiting for an asynchronous listener to actually execute** using `LatchCountDownAndCallRealMethodAnswer` from `spring-rabbit-test` instead of `Thread.sleep(...)`, while distinguishing between *the listener was invoked*, *the business logic succeeded*, and *the broker acknowledged delivery*.

## 1. The Problem: The Test Finishes Before the Listener Runs

Suppose `OrderPublisher` sends event `order.created` to direct exchange `orders.events` with routing key `created`. The exchange routes the event to queue `orders.jobs`, and a Spring `@RabbitListener` runs on the listener container thread to update the order status.

A naive test often looks like this:

```java
// INCORRECT example of synchronizing across two threads:
rabbitTemplate.convertAndSend("orders.events", "created", "order-42");
verify(orderListener).handle("order-42", "created");
```

Immediately after `convertAndSend(...)`, the JUnit thread can advance to `verify(...)` while the consumer **has not yet received** the message. As a result, the test sometimes passes and sometimes fails depending on thread scheduling, message transit time, and CI load. A successful send also does not mean the listener finished processing.

```mermaid
sequenceDiagram
    participant T as JUnit test thread
    participant P as RabbitTemplate
    participant Q as RabbitMQ queue
    participant L as Listener container thread
    T->>P: convertAndSend(order-42)
    P->>Q: basic.publish
    P-->>T: Returns
    T->>T: verify(listener) may run TOO EARLY
    Q-->>L: Delivers message
    L->>L: @RabbitListener.handle(...)
```

**The right approach:** create a synchronization signal counting how many times the listener was invoked. `LatchCountDownAndCallRealMethodAnswer` combines a Mockito `Answer` and a `CountDownLatch` to **invoke the real method**, count down the latch per invocation, and let the test thread **wait with a timeout**. After waiting, the test proceeds to verify arguments, exceptions, and real side effects.

## 2. Role of `spring-rabbit-test` and Its Four Components

`spring-rabbit-test` is Spring AMQP's test support module, providing `@RabbitListenerTest`, `RabbitListenerTestHarness`, Mockito `Answer` utilities, and `TestRabbitTemplate`.

| Component | Package / Key API | Responsibility |
| --- | --- | --- |
| `@RabbitListenerTest` | `org.springframework.amqp.rabbit.test.RabbitListenerTest` | Replaces the listener post-processor with the test harness; enables spy or capture advice |
| `RabbitListenerTestHarness` | `org.springframework.amqp.rabbit.test.RabbitListenerTestHarness` | Retrieves spies by listener `id`, creates properly delegated Answers, collects invocation data |
| `LatchCountDownAndCallRealMethodAnswer` | `org.springframework.amqp.rabbit.test.mockito` | Mockito Answer for **`void`-returning methods**, invokes the real method and counts down a latch |
| Mockito `doAnswer(...).when(spy)...` | `org.mockito.Mockito` | Attaches the Answer to a method on the spy |
| `answer.await(seconds)` | `boolean await(int timeout)` | Waits for the latch to reach 0 within the given number of **seconds** |
| `answer.getExceptions()` | `Collection<Exception>`, possibly nullable | Reads exceptions thrown by the real method and recorded by the Answer |

**API note:** current Javadoc states `await(int timeout)` takes **seconds** and throws `InterruptedException`. `getLatch()` returns the underlying `CountDownLatch` if you need direct JDK APIs; `getExceptions()` has been available since Spring AMQP **2.2.3**. The manual constructor `new LatchCountDownAndCallRealMethodAnswer(count, delegate)` exists, but **when testing `@RabbitListener` via the harness, always prefer `harness.getLatchAnswerFor(id, count)`** so the right delegate is wired. <https://docs.spring.io/spring-amqp/reference/testing.html>

### 2.1. Why Not Just Use Mockito `verify(timeout(...))`?

Mockito supports:

```java
verify(spy, timeout(10_000).times(2))
    .handle(anyString(), anyString());
```

This technique helps when you only want to wait for an invocation count. However, `LatchCountDownAndCallRealMethodAnswer` is the direct Spring AMQP tool when you simultaneously need to:

- **Invoke the real implementation** instead of turning the listener into a no-op stub.
- Wait for **at least N invocations** within a bounded deadline.
- Retrieve `getExceptions()` from the real method rather than spotting failures only in logs/containers.
- After waiting, use Mockito `verify(...)` to assert the **exact payload and routing key**.

Never treat a latch as an end-to-end latency benchmark; it is a **test synchronization signal**, not a publisher confirm, consumer ACK, or transaction manager.

### 2.2. Why Is `Thread.sleep(2000)` Usually an Anti-Pattern?

| Waiting with `Thread.sleep` | Waiting with Latch + Timeout |
| --- | --- |
| Always waits the full 2 seconds even if the listener finished in 20 ms | Returns immediately once the expected count is reached |
| Can be too short on slow CI and still flake | Has a clear deadline and pass/fail feedback |
| Does not indicate how many times the listener ran | `count` specifies the exact expected invocation count |
| Does not verify side effects or exceptions | Combines cleanly with `verify` and `getExceptions` |
| Wastes substantial time across hundreds of tests | Typically speeds up suites when processing is fast |

Waiting on a latch can also time out when the broker or consumer hits a fault; that is a **failure to investigate**, not a reason to raise timeouts indefinitely.

## 3. Conditions for the Harness to Work

`@RabbitListenerTest` replaces the standard `RabbitListenerAnnotationBeanPostProcessor` with `RabbitListenerTestHarness`. This annotation includes `@EnableRabbit`, enabling `@RabbitListener` processing in the test context.

| Condition | Why |
| --- | --- |
| `spring-rabbit-test` dependency in **test scope** | Harness and Answer classes are not in normal `spring-rabbit` runtime |
| Mockito/JUnit on the test classpath | Harness creates Mockito spies; tests use `doAnswer`/`verify` |
| Listener has an **explicit `id`** | Harness looks up spies/delegates by listener ID, not queue name |
| `@RabbitListener` method is **non-final** | Final methods cannot be spied/advised due to harness limitations |
| Listener bean is created in the context with `@RabbitListenerTest` | If processed by the standard post-processor, `harness.getSpy(id)` may be missing |
| `spy=true` | Default setting, required for `getSpy(...)` and `doAnswer(...)` to work |
| Beans/template/container connect to the same broker/vhost | Producer sends to the exact queue the listener consumes |
| Create Answer and attach stub **before publishing** | If messages arrive early, the spy may run before the latch is attached |
| Test has a reasonable deadline | Hung tests do not block CI forever |

Two main annotation attributes:

```java
@RabbitListenerTest(spy = true, capture = false) // Default

// Or to capture invocation data:
@RabbitListenerTest(spy = false, capture = true)

// Can enable both:
@RabbitListenerTest(spy = true, capture = true)
```

**Only attach the annotation actually needed on a single configuration class in the test context.** Avoid having two independent test configurations register competing post-processors in an unclear order. `spy=false` will not supply a Mockito spy for `getLatchAnswerFor(...)` as shown in this lesson; use `capture=true` to observe invocations via the capture mechanism instead.

## 4. Declaring Test Dependencies

With Maven managing Spring AMQP versions via the Spring Boot BOM or Spring AMQP BOM:

```xml
<dependency>
    <groupId>org.springframework.amqp</groupId>
    <artifactId>spring-rabbit-test</artifactId>
    <scope>test</scope>
</dependency>

<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

With Gradle and matching version management:

```groovy
testImplementation 'org.springframework.amqp:spring-rabbit-test'
testImplementation 'org.springframework.boot:spring-boot-starter-test'
```

The application runtime still needs the appropriate RabbitMQ/Spring AMQP dependency (`spring-boot-starter-amqp` for Boot 3.x or the matching RabbitMQ starter for Boot 4.x). **Never hardcode a `spring-rabbit-test` version from a different line than `spring-rabbit`.** Examples here target `spring-rabbit-test` **3.2/4.x** APIs; packages under `org.springframework.amqp.rabbit.test.*` match the official docs.

### Do Tests Need Real RabbitMQ?

**For the main hands-on example, yes.** `RabbitTemplate.convertAndSend(...)` goes through the broker and the container receives messages on its own thread. You can use an isolated RabbitMQ instance provided by Testcontainers or a dedicated test broker. **`@RabbitListenerTest` by itself does not simulate RabbitMQ** and does not start a broker.

`TestRabbitTemplate` is a separate tool for **brokerless** testing: it finds the listener container and invokes the listener directly on the **test thread**, supporting only basic routing by queue name. Using `TestRabbitTemplate` means the test no longer verifies networking, real exchanges/bindings, or broker-like async timing; therefore, do not use it to prove producer → broker → consumer timing behavior.

## 5. Complete Integration Example: Send Two Events, Await Two Real Executions

This example uses **JUnit 5 + Spring Boot + Mockito/AssertJ + real RabbitMQ**. The goal is to prove the listener executes business logic and receives the exact arguments after messages traverse the broker.

**Test topology:**

- Exchange: `test.orders.events`, `direct` type.
- Queue: `AnonymousQueue` with a random name, avoiding collisions in parallel tests.
- Binding: `created` from the exchange to the queue.
- Listener ID: `ordersLatchListener`, the key `RabbitListenerTestHarness` uses to look up the spy.
- Listener method: `void handle(String, String)`, saving payloads into a thread-safe recorder.

```mermaid
sequenceDiagram
    participant T as JUnit thread
    participant H as RabbitListenerTestHarness
    participant E as RabbitMQ exchange / queue
    participant S as Spy / real listener
    participant R as Recorder
    T->>H: getSpy("ordersLatchListener")
    T->>H: getLatchAnswerFor(id, 2)
    T->>S: doAnswer(answer).when(spy).handle(...)
    T->>E: send("A-01")
    T->>E: send("A-02")
    par Listener container thread
        E->>S: handle("A-01", "created")
        S->>R: record("A-01")
        S-->>H: countDown()
        E->>S: handle("A-02", "created")
        S->>R: record("A-02")
        S-->>H: countDown()
    and Test thread
        T->>H: answer.await(10)
    end
    H-->>T: true once 2 calls finish
    T->>T: verify spy, check exceptions and recorder
```

### 5.1. Test Configuration and Listener

In this example, all components sit inside **one test class** for clarity; in a real project you can split the listener, recorder, and configuration into separate classes. `@SpringBootConfiguration` + `@EnableAutoConfiguration` provide the RabbitMQ connection factory/template/admin, while `@RabbitListenerTest` activates the test harness.

```java
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;

import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.AnonymousQueue;
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.rabbit.listener.RabbitListenerEndpointRegistry;
import org.springframework.amqp.rabbit.test.RabbitListenerTest;
import org.springframework.amqp.rabbit.test.RabbitListenerTestHarness;
import org.springframework.amqp.rabbit.test.mockito.LatchCountDownAndCallRealMethodAnswer;
import org.springframework.amqp.support.AmqpHeaders;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Bean;
import org.springframework.messaging.handler.annotation.Header;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.doAnswer;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;

@SpringBootTest(classes = OrderListenerLatchIT.TestApp.class)
class OrderListenerLatchIT {

    @Autowired RabbitTemplate rabbitTemplate;
    @Autowired RabbitListenerTestHarness harness;
    @Autowired RabbitListenerEndpointRegistry registry;
    @Autowired SeenOrders seenOrders;

    @Test
    void waitsForTwoListenerInvocations() throws Exception {
        OrderListener listenerSpy =
            harness.getSpy("ordersLatchListener");
        assertThat(listenerSpy).isNotNull();
        assertThat(registry.getListenerContainer("ordersLatchListener"))
            .isNotNull();

        LatchCountDownAndCallRealMethodAnswer answer =
            harness.getLatchAnswerFor("ordersLatchListener", 2);

        // IMPORTANT: attach the Answer before sending messages.
        doAnswer(answer).when(listenerSpy)
            .handle(anyString(), anyString());

        rabbitTemplate.convertAndSend(
            "test.orders.events", "created", "A-01");
        rabbitTemplate.convertAndSend(
            "test.orders.events", "created", "A-02");

        // 10 is in SECONDS; false means the count was not reached.
        assertThat(answer.await(10))
            .as("Listener must process 2 invocations within 10 seconds")
            .isTrue();

        // Latch reaching count does NOT by itself prove the method succeeded.
        assertThat(answer.getExceptions()).isNullOrEmpty();

        verify(listenerSpy, times(1)).handle("A-01", "created");
        verify(listenerSpy, times(1)).handle("A-02", "created");

        // Prove the real method actually called the recorder.
        assertThat(seenOrders.snapshot())
            .containsExactlyInAnyOrder("A-01", "A-02");
    }

    @SpringBootConfiguration
    @EnableAutoConfiguration
    @RabbitListenerTest(spy = true)
    static class TestApp {
        @Bean
        Queue testOrdersQueue() {
            return new AnonymousQueue();
        }

        @Bean
        DirectExchange testOrdersExchange() {
            return new DirectExchange("test.orders.events");
        }

        @Bean
        Binding testOrdersBinding(
                Queue testOrdersQueue,
                DirectExchange testOrdersExchange) {
            return BindingBuilder.bind(testOrdersQueue)
                .to(testOrdersExchange)
                .with("created");
        }

        @Bean
        SeenOrders seenOrders() {
            return new SeenOrders();
        }

        @Bean
        OrderListener orderListener(SeenOrders recorder) {
            return new OrderListener(recorder);
        }
    }

    static class OrderListener {
        private final SeenOrders recorder;

        OrderListener(SeenOrders recorder) {
            this.recorder = recorder;
        }

        // Requires an explicit id and a NON-final method.
        @RabbitListener(
            id = "ordersLatchListener",
            queues = "#{testOrdersQueue.name}")
        public void handle(
                String orderId,
                @Header(AmqpHeaders.RECEIVED_ROUTING_KEY)
                String routingKey) {
            recorder.record(orderId);
        }
    }

    static class SeenOrders {
        private final List<String> orders = new CopyOnWriteArrayList<>();

        void record(String orderId) {
            orders.add(orderId);
        }

        List<String> snapshot() {
            return List.copyOf(orders);
        }
    }
}
```

**Requirements to run this example:**

- The test RabbitMQ broker must listen on Spring Boot's connection properties (`spring.rabbitmq.host`/`port`, username and password for Boot 3.x).
- `spring-boot-starter-test`, `spring-rabbit-test`, and compatible RabbitMQ/Spring AMQP runtime libraries must be on the classpath.
- Spring Boot auto-config must be enabled to create `RabbitTemplate`, `RabbitAdmin`, and listener containers. `RabbitAdmin` declares the `AnonymousQueue`, exchange, and binding once the connection opens. If auto-declaration is disabled (`spring.rabbitmq.dynamic=false`), provision the topology beforehand.
- `AnonymousQueue` creates a non-durable, exclusive/auto-delete queue with a random name; it fits **integration tests**, not production durable queues.
- If multiple test classes run concurrently, isolate exchanges/queues/vhosts properly or use unique exchange names. Random queue names avoid consumer stealing between tests, though shared broker resources can still contend.
- `CopyOnWriteArrayList` is a simple test helper; in production, side effects are typically database transactions or external calls that must be verified with real evidence.

To run RabbitMQ in CI, tests can launch RabbitMQ via **Testcontainers** and pass host/port into Spring using `@DynamicPropertySource`. That environment setup is orthogonal to using `LatchCountDownAndCallRealMethodAnswer` and does not need to be repeated per test method.

### 5.2. Key Lines in the Test Explained

| Statement | What Exactly Happens? |
| --- | --- |
| `harness.getSpy("ordersLatchListener")` | Gets the Mockito spy by **listener ID**, not queue name |
| `harness.getLatchAnswerFor(id, 2)` | Creates an Answer wired with the proper delegate to invoke the real method; latch starts at 2 |
| `doAnswer(answer).when(spy).handle(...)` | Attaches the Answer for the exact overload and argument count/types |
| `rabbitTemplate.convertAndSend(...)` | Publishes to the exchange; **does not wait for the listener** |
| `answer.await(10)` | Waits up to 10 seconds to observe two invocations |
| `answer.getExceptions()` | Reads exceptions captured by the Answer during real execution |
| `verify(spy).handle("A-01", "created")` | Confirms the exact payload and routing key reached the listener |
| `seenOrders.snapshot()` | Confirms real logic executed instead of merely counting invocations |

If you used `verify(spy, times(2)).handle(anyString(), anyString())` instead of verifying each payload, the test only knows **two calls** occurred, not that two **distinct** events arrived. On a queue with redelivery, one event could be processed twice and satisfy the latch even though the second event never arrived.

## 6. Why Use `getLatchAnswerFor(...)` Instead of `new Answer`?

According to Javadoc, `LatchCountDownAndCallRealMethodAnswer` is a `Mockito Answer` whose constructor accepts `count` and a **delegate**. The harness wraps the listener in a **spy proxy**, so the "real method" must be invoked on the actual underlying listener (the delegate) rather than arbitrarily calling back into the spy/proxy and causing infinite recursion.

Relationship diagram:

```text
@RabbitListener annotated bean
  └── RabbitListenerTestHarness
        ├── getSpy(listenerId)  ---> Mockito spy on proxy
        ├── getDelegate(id)     ---> real listener object
        └── getLatchAnswerFor(id, count)
              └── Answer configured with proper delegate
                    ├── calls real listener method
                    ├── records exceptions (if any)
                    └── counts down latch
```

**Recommended pattern:**

```java
OrderListener spy = harness.getSpy("ordersLatchListener");
LatchCountDownAndCallRealMethodAnswer answer =
    harness.getLatchAnswerFor("ordersLatchListener", 2);

doAnswer(answer).when(spy).handle(anyString(), anyString());
```

**Avoid with harness spies:**

```java
// Wrong approach for a harness spy:
// LatchCountDownAndCallRealMethodAnswer answer =
//     new LatchCountDownAndCallRealMethodAnswer(2, spy);
// doAnswer(answer).when(spy).handle(anyString(), anyString());
```

When writing a custom Answer for the harness, docs recommend subclassing `ForwardsInvocations`, retrieving the real listener via `harness.getDelegate(id)`, and calling `super.answer(invocation)`. In this lesson, however, you do not need a custom Answer because `getLatchAnswerFor` handles the wiring properly and avoids proxy/delegate mistakes.

**Important Mockito spy pitfall:** syntax like `when(spy.handle(...)).thenAnswer(...)` can **invoke the real method during stubbing**, causing side effects before publishing. For `void` listeners, `doAnswer(answer).when(spy).handle(...)` is the right syntax because it does not run the real method while stubbing.

## 7. `await` and `CountDownLatch`: Understanding What Is Guaranteed

`LatchCountDownAndCallRealMethodAnswer` holds an internal `CountDownLatch`. Each time a matching invocation is handled by the Answer, the latch decrements by one. `await(int timeout)` **blocks the test thread** for up to `timeout` seconds and returns:

- `true` if enough count-downs occurred **before the timeout**;
- `false` if the deadline expired with remaining counts;
- `InterruptedException` if the test thread is interrupted while waiting.

```java
// Wait for N listener calls counted by the Answer.
LatchCountDownAndCallRealMethodAnswer answer =
    harness.getLatchAnswerFor("ordersLatchListener", 2);

doAnswer(answer).when(listenerSpy).handle(anyString(), anyString());

sendTwoMessages();

boolean finished = answer.await(10); // 10 SECONDS
assertThat(finished).isTrue();
```

An equivalent JDK-level wait:

```java
import java.util.concurrent.TimeUnit;

boolean finished = answer.getLatch().await(10, TimeUnit.SECONDS);
assertThat(finished).isTrue();
```

**Do not call both `await` styles in the same test thinking they wait on two separate phases.** Both wait on the **same latch**. Once the count hits 0, calling `await` again immediately returns `true`; it does not reset for a new cycle.

### 7.1. What Is and Is Not Guaranteed After `await` Returns `true`

| Claim to Prove | Is `await(10) == true` Enough? | Additional Verification Needed |
| --- | --- | --- |
| At least N invocations counted by the Answer occurred | **Yes**, per `CountDownLatch` | Ensure Answer was attached to the right listener/method |
| Listener received **N distinct messages** | **Not yet** | Mockito `verify` per message ID/payload; dedup when needed |
| Real method threw no exceptions | **Not yet** | `answer.getExceptions()` (nullable) and business assertions |
| Desired business side effect occurred | **Not yet** | Assert recorder, database, HTTP mock, or output events |
| Consumer ACK reached RabbitMQ | **Not yet** | Observe ack/queue state or appropriate E2E tests |
| Broker persisted/confirmed message durably | **Not yet** | Publisher confirms, routing, durable topology, separate integration tests |
| Retry/DLX behaved properly | **Not yet** | Test retries, requeues, and DLQ with real broker and explicit policy |
| No message processed twice | **Not yet** | Verify by event ID and business idempotency |

This distinction is critical when listeners interact with a database: `handle(...)` may return while an **outer `@Transactional` proxy commits the DB transaction afterward**, or the container still needs to send the ACK. Never treat the latch reaching 0 as proof that the transaction committed or the message left the queue.

### 7.2. Why Not Wait with `while` and Manual Polling?

```java
// AVOID: unbounded wait loop, easily hangs CI.
while (seenOrders.snapshot().size() < 2) {
    // busy-wait
}
```

If you must wait on external state outside the listener, use a mechanism with a **deadline**, such as Awaitility or `CompletableFuture`:

```java
import static org.awaitility.Awaitility.await;
import java.time.Duration;

await().atMost(Duration.ofSeconds(10))
    .untilAsserted(() ->
        assertThat(repository.countProcessedOrders()).isEqualTo(2));
```

This Awaitility example **illustrates a different business condition**, not a direct replacement for `harness.getLatchAnswerFor(...)` when testing a listener spy. Here `repository` is an application-provided bean and requires a compatible Awaitility dependency.

### 7.3. Thread-Safety and Data Visibility

`CountDownLatch` provides **memory-consistency effects**: actions occurring **before `countDown()`** on the listener thread are visible to a thread that successfully returns from `await()` under the JDK happens-before rule.

In section 5, `recorder.record(orderId)` happens inside the real method before the Answer counts down; the test awaits the latch and then inspects `snapshot()`. Using thread-safe collections (`CopyOnWriteArrayList`, `ConcurrentLinkedQueue`, etc.) also avoids data races when listeners process multiple messages concurrently.

However, `CountDownLatch`'s memory guarantee **does not extend to asynchronous tasks that the listener merely schedules**. If a listener calls `executor.submit(...)` and returns before the task finishes, the latch hits 0 while the background task is still running; you must await the **actual completion of the background task**.

## 8. Common Bug: Internally Asynchronous Listeners

Consider this listener:

```java
@RabbitListener(id = "asyncOrderListener", queues = "orders.async")
public void handle(String orderId) {
    executor.execute(() -> orderService.process(orderId));
    // Method returns IMMEDIATELY, background task still runs.
}
```

With a `void` method like this, `LatchCountDownAndCallRealMethodAnswer` counts **calls to `handle(...)`**, without knowing when `orderService.process(...)` finishes. Worse, if the container uses `AcknowledgeMode.AUTO`, it can ACK the delivery once `handle` returns even though the background business task is still pending.

**If the requirement is "wait until async business work truly finishes", synchronize where the business work finishes:**

```java
// Example test service signaling after business work succeeds.
CountDownLatch businessFinished = new CountDownLatch(1);

doAnswer(invocation -> {
    // Call real implementation on spy; do not re-invoke spy manually.
    Object result = invocation.callRealMethod();
    businessFinished.countDown();
    return result;
}).when(orderService).process(anyString());

// After publishing, wait for both listener invocation and business completion:
assertThat(listenerAnswer.await(10)).isTrue();
assertThat(businessFinished.await(10, TimeUnit.SECONDS)).isTrue();
```

In this snippet, `orderService` must be a **Mockito spy backed by a real implementation** so `invocation.callRealMethod()` runs real business code. On a mock with no real code, the signal only proves the stub callback ran, not real business DB work. Placing `countDown()` **after** `callRealMethod()` makes the signal represent normal completion; if the method throws, the test times out and you investigate the failure. Every test must clarify whether it is a unit test or an integration test.

In Spring AMQP versions supporting `@RabbitListener` returning `CompletableFuture` or compatible reactive types, **return completion to the container** so settlement ties to the async outcome instead of firing and forgetting. Tests can then await the real future/completion or assert side effects after the future resolves.

### 8.1. Non-`void` Listener Methods

`LatchCountDownAndCallRealMethodAnswer` is designed for **void-returning methods**. If a listener returns a `String` for request–reply:

```java
@RabbitListener(id = "replyOrderListener", queues = "orders.request")
public String handle(String orderId) {
    return "accepted:" + orderId;
}
```

prefer more suitable testing approaches:

- `RabbitTemplate.convertSendAndReceive(...)` awaits the reply, then assert the reply content and verify the spy.
- `@RabbitListenerTest(spy=false, capture=true)` and `harness.getNextInvocationDataFor(...)` to await the invocation and inspect arguments/result/throwable.
- `harness.getLambdaAnswerFor(id, true, callback)` if you need a custom Mockito Answer that still invokes the real method and handles the return value.

**Do not attach `LatchCountDownAndCallRealMethodAnswer` to a value-returning method and treat returning `null` as a normal business reply.** You can break request–reply tests or cause the listener to emit invalid replies.

## 9. Reading Listener Exceptions via `getExceptions()`

Even when the latch reaches its count, the real method might throw an exception. The Answer Javadoc since Spring AMQP **2.2.3** provides `getExceptions()` to inspect captured exceptions.

```java
// In a separate test, the listener has a branch throwing IllegalArgumentException
// when receiving an invalid payload.
OrderListener spy = harness.getSpy("ordersLatchListener");
LatchCountDownAndCallRealMethodAnswer answer =
    harness.getLatchAnswerFor("ordersLatchListener", 1);
doAnswer(answer).when(spy).handle(anyString(), anyString());

rabbitTemplate.convertAndSend(
    "test.orders.events", "created", "INVALID");

assertThat(answer.await(10)).isTrue();
assertThat(answer.getExceptions()).isNotNull().isNotEmpty();
```

**Precondition for this example:** the real listener must contain logic throwing an exception on `"INVALID"`; the section 5 listener only writes to the recorder and **does not throw**. To test error paths, swap in a dedicated test fixture listener or add a validation branch in an isolated test context. Keep wait durations and requeue counts bounded so you do not trigger a retry storm.

### Do Not Use `getExceptions()` as a Substitute for Testing Broker Error Handling

`getExceptions()` returns exceptions captured by the **Mockito Answer** on the test spy path. That is insufficient to prove the listener container routed the error through retry advice, reject/requeue, DLX, or an error handler as in production. Depending on how the Answer forwards/records exceptions, the spy path may differ slightly from an uninstrumented production listener.

Testing **retry/DLQ/ack** requires an independent test verifying:

1. The real listener throws the exception (no mock/stub hiding the error).
2. `defaultRequeueRejected`, retry interceptors, and DLX/delivery-limits are explicitly configured.
3. The message is redelivered to the consumer or routed to the DLQ as expected.
4. Retry counts/timings are observable via logs, queue state, or test metrics.

If you only need to verify *that the listener business method throws the expected exception*, a method unit test or capture advice is sufficient and clearer than checking broker side effects through a Mockito Answer.

## 10. Alternative: `capture=true` and `getNextInvocationDataFor(...)`

Besides spies, `RabbitListenerTestHarness` has a **capture advice** mode. It records arguments, results, and throwables of listener invocations into a blocking queue. The test thread can await data by listener ID **without configuring a Mockito Answer**.

Place the annotation on the **capture test case's configuration** (do not register a second `@RabbitListenerTest` configuration on the same context):

```java
import org.springframework.amqp.rabbit.test.RabbitListenerTest;
import org.springframework.context.annotation.Configuration;

@Configuration
@RabbitListenerTest(spy = false, capture = true)
class CaptureOnlyListenerTestConfig {
    // @RabbitListener beans are registered normally by the test context.
}
```

Once a listener declares `@RabbitListener(id = "ordersLatchListener", ...)` and runs inside a capture-enabled context, the test can wait for an invocation:

```java
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.rabbit.test.RabbitListenerTestHarness;

RabbitListenerTestHarness.InvocationData data =
    harness.getNextInvocationDataFor(
        "ordersLatchListener", 10, TimeUnit.SECONDS);

assertThat(data).as("Listener must be invoked").isNotNull();
assertThat(data.getArguments()[0]).isEqualTo("A-01");
assertThat(data.getResult()).isNull();      // void listener.
assertThat(data.getThrowable()).isNull();   // Did not throw.
```

If the listener returns a reply, `data.getResult()` holds the reply value. If the method throws, `data.getThrowable()` holds the throwable for inspection. This is convenient when you want to **record inputs/outputs and errors**, not merely count method executions.

| Criterion | Spy + `LatchCountDownAndCallRealMethodAnswer` | Capture Advice |
| --- | --- | --- |
| Annotation config | `@RabbitListenerTest(spy=true)` | `@RabbitListenerTest(spy=false,capture=true)` |
| Retrieving outcome | `getSpy(id)`, `getLatchAnswerFor(id,N)` | `getNextInvocationDataFor(id, timeout, unit)` |
| Goal | Wait for **N invocations** and Mockito verify | Wait for **each invocation**, read args/result/throwable |
| Can inspect exceptions | `answer.getExceptions()` | `data.getThrowable()` |
| Requires Mockito stubbing? | **Yes** — `doAnswer(answer).when(spy)...` | **No** |
| Suits value-returning methods | Not the main use case | **Yes**, inspect `getResult()` |
| Blocks test thread | `answer.await(seconds)` | `getNextInvocationDataFor(id, wait, unit)` |

You can enable **`spy=true, capture=true`** when you need both capabilities, but manage which stage each mechanism observes and avoid reading leftover invocation records from earlier tests. For listeners returning `CompletableFuture`, capture sees the **future object** returned by the method; to prove the future completed, still await the future's resolution or side effects.

### 10.1. `LambdaAnswer` When Handling Return Values

`spring-rabbit-test` also provides `LambdaAnswer<T>`. With the harness, use:

```java
import org.springframework.amqp.rabbit.test.mockito.LambdaAnswer;

LambdaAnswer<String> answer =
    harness.getLambdaAnswerFor(
        "replyOrderListener",
        true, // callRealMethod
        (invocation, realResult) -> realResult);

doAnswer(answer).when(replySpy).handle(anyString());
```

Here `replySpy` must be a spy of a **`String`-returning listener**, not the `void` listener from section 5. This example simply illustrates the API; straightforward request–reply tests should normally use `RabbitTemplate.convertSendAndReceive(...)` and assert the reply directly.

**Isolation note:** the capture-only and `LambdaAnswer` examples are **alternatives** to the latch example in section 5. Copying all of them into the same test context without isolating them can cause duplicate listener IDs, colliding test infrastructure beans, or cross-test stubbing leaks.

## 11. Combining with Exchange, Queue, Binding, and Reliability Tests

Waiting for the listener is **one milestone** in Spring AMQP testing. Other reliability guarantees require layer-appropriate signals rather than relying solely on a latch.

| Testing Goal | Key Tool / Observation Point | Why a Latch Alone Is Insufficient |
| --- | --- | --- |
| Routing properly via direct exchange | Publish routing key, verify `@Header(AmqpHeaders.RECEIVED_ROUTING_KEY)`, broker topology | Latch does not tell which binding delivered the message |
| Publisher confirm ACK | Correlated confirms and `CorrelationData.getFuture()` | Listener invocation does not prove producer observed confirm |
| Unroutable messages | `mandatory=true` + returns / `ReturnedMessage` | Latch timeout can stem from many causes besides routing |
| Consumer executes business method | `LatchCountDownAndCallRealMethodAnswer` + recorder/DB assertions | Latch can count invocations that threw exceptions |
| Manual ACK | Channel/`AcknowledgeMode.MANUAL` and queue state/deliveries | Latch does not verify broker received consumer ACK |
| Bounded retries | Retry interceptor, per-event-ID counter, timing/backoff | Latch counts **attempts**, not unique logical events |
| Dead-lettering | DLX/DLQ queues, reject policy, messages inside dead-letter queue | Latch does not verify DLQ routing |
| Transactional outbox | DB rows, publisher confirms, outbox state | Latch does not guarantee DB and broker consistency |
| Idempotent redelivery | Unique event ID / inbox DB table | Two listener invocations may be the exact same message |

Example reliability verification flow:

```mermaid
flowchart TD
    A[Publish event E42] --> B[Broker accepts and routes?]
    B -->|No| X[Check confirm / return / binding]
    B -->|Yes| C[Listener invoked?]
    C -->|No| Y[Check consumers / queue / connection]
    C -->|Yes| D[Real method succeeded?]
    D -->|No| Z[Check getExceptions, retry, DLQ]
    D -->|Yes| E[Business DB commit succeeded?]
    E -->|No| W[Check transaction / downstream]
    E -->|Yes| F[Settled and duplicate-safe?]
```

**Never infer exactly-once:** if a consumer commits to the DB and loses connection before ACK, the broker can redeliver. A test with latch count 2 might pass due to **two executions of E42** instead of E42 and E43. Always keep stable event IDs, verify each payload, and enforce idempotency on side effects.

### 11.1. Error Testing with DLQ: Setup Guidelines

When verifying that a failing listener does not requeue infinitely:

1. Declare input queue `orders.jobs` with `x-dead-letter-exchange` pointing to `orders.dlx`, binding error queue `orders.failed` with the right routing key.
2. Configure the container with `defaultRequeueRejected=false` or throw a fatal rejection exception after exhausting retries. Never mix infinite requeue into the same test.
3. Publish a single invalid payload with a unique ID, e.g. `INVALID-E42`.
4. Observe the failing invocation **with a mechanism that does not alter exception propagation**, then await the message in the DLQ with a timeout.
5. Assert metadata (such as `x-death`), payload, and attempt count; clean up test data safely.

`LatchCountDownAndCallRealMethodAnswer` helps observe invocations in some tests, but **should not be the sole evidence for error handlers or DLQs**. When the test target is the DLQ, prioritize inspecting broker queue state and keep test fixtures preserving real exception propagation.

## 12. Diagnosing Flaky Tests

If `answer.await(10)` returns `false`, categorize by observation instead of bumping the timeout to 120 seconds:

| Symptom | Possible Causes | How to Check |
| --- | --- | --- |
| `harness.getSpy(id) == null` | Wrong ID, listener lacks `id`, `@RabbitListenerTest` inactive, final method | Check config annotation, ID, and non-final class/method |
| `doAnswer(...)` does not match | Wrong overload, argument count, `anyString()` does not match null | Inspect method signature and resolved headers |
| Answer never decrements count | Stub attached after message was already processed, or listener never called | Register Answer before publishing; check listener startup |
| Listener container not running | Broker down, wrong credentials/vhost, missing queue, missing permissions | Container registry, logs, Management UI consumer count |
| Producer publishes but queue stays empty | Wrong routing key/exchange/binding, different queue name | Inspect broker topology and mandatory returns |
| Latch hits 0 but recorder misses events | Spy did not invoke real method, async business work unfinished, or test race | Use `getLatchAnswerFor`, inspect exceptions and business completion |
| 2 invocations observed, only 1 event ID | Redelivery, listener retry, duplicate producer publish | Verify each event payload, message ID, and dedup |
| Later test affected by earlier test | Residual Mockito stubbing/counters in cached Spring context | Isolate test fixtures or selectively refresh context |
| Message unexpectedly lands in DLQ | Test vs. production error handler/requeue policy mismatch | Inspect retries, `defaultRequeueRejected`, `x-death` |

### 12.1. Checking Whether the Listener Is Registered and Running

`RabbitListenerEndpointRegistry` lets you verify that a listener container exists by ID:

```java
import org.springframework.amqp.rabbit.listener.RabbitListenerEndpointRegistry;
import org.springframework.amqp.rabbit.listener.MessageListenerContainer;

MessageListenerContainer container =
    registry.getListenerContainer("ordersLatchListener");

assertThat(container).as("Listener container registered").isNotNull();
assertThat(container.isRunning()).as("Listener container running").isTrue();
```

`container.isRunning()` is a helpful signal, yet **does not guarantee** the container finished subscribing, the consumer has read permissions on the queue, or the broker already delivered messages. When needed, inspect consumer startup logs, Management UI consumer counts, or send a probe test message.

### 12.2. Never Let Tests Share Production Queues

Avoid:

```java
@RabbitListener(id = "testListener", queues = "orders.jobs")
public void testListener(String payload) { /* ... */ }
```

if `orders.jobs` is also consumed by another application replica. Two consumers on the same queue normally **compete** for messages; the test might miss its own message because another consumer processed it. Use `AnonymousQueue`, test-prefixed queues, or a dedicated RabbitMQ virtual host for isolation.

### 12.3. Managing Test Contexts and Spies Across Tests

`@SpringBootTest` normally caches the `ApplicationContext` across tests sharing the same configuration. If one test calls `doAnswer(...)` on a spy and the next test does not clear stubbing, results can depend on execution order.

Mitigations:

- Give each test its own listener ID/queue and reset data cleanly before each test.
- Where possible, structure scenarios as **self-contained integration tests**, instead of multiple tests sharing a single queue/spy.
- Consider `@DirtiesContext` when complete bean and listener container isolation is required, trading off higher Spring context startup cost.
- Avoid `Mockito.reset(spy)` while a container may still be processing messages, as it mutates stubbing underneath active background threads.
- Never reuse the same `LatchCountDownAndCallRealMethodAnswer` instance across independent runs; `CountDownLatch` cannot be reset after reaching 0.

### 12.4. Never Use Fake Synchronous Tests to Conclude Async Works

`TestRabbitTemplate` finds the message listener in the container and **invokes it directly on the JUnit thread** when sending by queue name. Tests pass immediately, yet prove nothing about listener thread scheduling, reconnects, prefetch, exchange routing, or broker ACKs.

For simple logic, such tests remain valuable because they are fast and brokerless. However, when the requirement is **"await asynchronous execution after `RabbitTemplate.publish`"**, test with a **real broker or equivalent environment** and synchronize using the harness + latch.

## 13. Step-by-Step Practice Exercises

### 13.1. Exercise A — Two Valid Messages Reach the Right Listener

**Goal:** exercise the full chain `harness.getSpy` → `getLatchAnswerFor(id, 2)` → `doAnswer` → `convertAndSend` → `await(10)` → `verify`.

Steps:

1. Start an isolated RabbitMQ broker for tests using the integration setup from section 5.
2. Run `waitsForTwoListenerInvocations()` and verify JUnit passes with `A-01` and `A-02`.
3. Change one expected value from `"A-01"` to `"A-99"` in `verify(...)`; the test **must fail** even though the latch reached 0.
4. Add event `A-03` and change count to 3; prove all three events are truly distinct.
5. Check test runtime: with a healthy broker/consumer, `await(10)` **does not wait the full 10 seconds**.

**Pass criteria:** `await` returns `true`, `getExceptions()` is empty, exact three payload invocations verified, recorder reflects all three events.

### 13.2. Exercise B — What Does a Timeout Mean?

Create an isolated test with its own queue; set count to 3 but **send only 2 messages**. Expect:

```java
LatchCountDownAndCallRealMethodAnswer answer =
    harness.getLatchAnswerFor("ordersLatchListener", 3);

doAnswer(answer).when(spy)
    .handle(anyString(), anyString());

// Send only A-01 and A-02.
send("A-01");
send("A-02");

assertThat(answer.await(2)).isFalse();
```

**Conditions:** `send(...)` is a test-defined helper, and the fresh queue has no stale/duplicate messages and no retries inflating invocation counts beyond two. This exercise deliberately shows the latch requires **the exact count**; with only 2 invocations, waiting 2 seconds must return false rather than hanging indefinitely.

**Do not design production tests around "hoping for a timeout" if external message sources exist:** stray messages, redeliveries, or parallel tests could unexpectedly drive the latch to 0. Use isolated queues, dedicated test instances, and clean fixtures.

### 13.3. Exercise C — Exception in the Real Method

Swap the listener in a new test fixture:

```java
@RabbitListener(id = "failingListener", queues = "#{failingTestQueue.name}")
public void handle(String payload) {
    if ("INVALID".equals(payload)) {
        throw new IllegalArgumentException("Invalid order event");
    }
    recorder.record(payload);
}
```

Attach a `LatchCountDownAndCallRealMethodAnswer` with count 1 and send `INVALID` to the queue. Wait with a deadline, then use `answer.getExceptions()` to verify the error was recorded. **Do not** infer the message went to the DLQ: Exercise D tests the broker path separately.

### 13.4. Exercise D — Verifying Real Retry Policy and DLQ

Declare an input queue with a DLX, an error queue, and bindings. Configure bounded retries or `defaultRequeueRejected=false`, then:

1. Send a single invalid message with a unique ID.
2. Wait for **the message to appear in the error queue** using a timeout-bounded `RabbitTemplate`/management test utility.
3. Assert the payload and death/routing headers match.
4. Confirm there is no continuous requeue loop and total attempts match the policy.

**Pass criteria:** broker state reflects the retry/DLX policy, not merely a Mockito exception. Using brokerless `TestRabbitTemplate` cannot evaluate real DLX routing.

### 13.5. Exercise E — Business Task Continues After Listener Returns

Have `handle(...)` merely submit a long-running task and return immediately. Use an Answer latch with count 1. The test should recognize:

- `answer.await(10) == true` can happen **before** the background task's side effects complete.
- Checking business state right then may not find the data yet; this is **not** a bug in the latch.
- To test properly, await the `CompletableFuture`, a `CountDownLatch` placed at the end of the background task, or bounded polling against business state.
- If this were a production listener, consider avoiding fire-and-forget and tying settlement to actual completion.

### 13.6. Exercise F — Verifying Redelivery Does Not Duplicate Side Effects

Use a listener that inserts the event ID into a `processed_events` table with a unique key and applies the business side effect in the **same DB transaction**. Simulate the broker redelivering the same event ID or the producer republishing after a lost confirm.

| What to Check | Expectation |
| --- | --- |
| Invocation count | Can be >1 due to repeated deliveries |
| Unique event ID | Only 1 logical event |
| Business side effect | Committed **once** |
| Latch count 2 | Can be valid for 2 attempts; **does not prove exactly-once** |
| DB/consumer ACK | Must be verified separately per transaction and listener container |

Note that `verify(spy, times(2))` proves the method ran twice, **not** that the side effect succeeded once. That responsibility belongs to idempotency logic and business-data assertions.

## 14. Checklist Before Marking Tests Complete

| Item | Verification Question |
| --- | --- |
| Right dependencies | Are `spring-rabbit-test` matching Spring AMQP, Mockito, and JUnit on the test classpath? |
| Harness | Is `@RabbitListenerTest(spy=true)` on the proper test configuration? |
| Listener | Does it have `@RabbitListener(id="...")`, a non-final method, and the right parameter signature? |
| Spy | Does `harness.getSpy(id)` return non-null? |
| Answer | Was it created with `harness.getLatchAnswerFor(id, count)` rather than forwarding to a wrong delegate? |
| Stub timing | Does `doAnswer(...)` run **before** sending messages? |
| Topology | Are exchange/queue/binding right, broker running, routing keys matching, and vhost correct? |
| Timeout | Does `await(int)` use seconds with a deadline that isn't too tight? |
| Business verification | Are exceptions and real side effects asserted beyond the latch? |
| Duplicates | Are **payloads/event IDs** verified instead of just invocation counts? |
| Ack/retry/DLQ | Are there dedicated tests for settlement/transactions/requeue/DLX if business rules require them? |
| Isolation | Are test queues/vhosts isolated from production or parallel-test consumers? |
| CI stability | Are broker readiness, explicit connection config, and condition-based timeouts in place? |
| Context cleanup | Are spies/counters prevented from accidental cross-test reuse? |

## 15. Self-Check Questions

1. Why doesn't calling `rabbitTemplate.convertAndSend(...)` guarantee that `verify(listener)` immediately afterward always passes?
2. Does `LatchCountDownAndCallRealMethodAnswer` invoke the listener's real implementation? When using `@RabbitListenerTest`, how should you obtain the Answer?
3. How long does `answer.await(10)` wait, what does it return, and when can it throw an exception?
4. Why are `@RabbitListener(id = "...")` and a non-final method required for harness spy/advice to work?
5. If a count-2 latch reaches 0, how do you verify **two distinct events** arrived rather than a redelivery of the same event?
6. What does `answer.getExceptions()` help verify? Is it enough to prove the message entered the DLQ?
7. When should you prefer `@RabbitListenerTest(spy=false,capture=true)` and `getNextInvocationDataFor` over a latch Answer?
8. Why is `TestRabbitTemplate` fast yet unable to prove asynchronous listener behavior across a broker?
9. Why does a listener returning `CompletableFuture` or calling an executor need a separate wait point to confirm **completion**?
10. What symptoms cause tests to pass locally yet fail in CI, and what configuration/synchronization fixes are better than adding `Thread.sleep`?

## 16. Official References

- [Spring AMQP — Testing Support](https://docs.spring.io/spring-amqp/reference/testing.html): `spring-rabbit-test`, `@RabbitListenerTest`, `RabbitListenerTestHarness`, `LatchCountDownAndCallRealMethodAnswer`, `LambdaAnswer`, `TestRabbitTemplate`, and capture advice.
- [Spring AMQP — LatchCountDownAndCallRealMethodAnswer Javadoc](https://docs.spring.io/spring-amqp/api/org/springframework/amqp/rabbit/test/mockito/LatchCountDownAndCallRealMethodAnswer.html): constructors, `answer`, `await(int)`, `getLatch()`, `getExceptions()`.
- [Spring AMQP — RabbitListenerTestHarness Javadoc](https://docs.spring.io/spring-amqp/docs/3.2.x/api/org/springframework/amqp/rabbit/test/RabbitListenerTestHarness.html): `getSpy`, `getDelegate`, `getLatchAnswerFor`, `getNextInvocationDataFor`.
- [Spring AMQP — RabbitListenerTest Javadoc](https://docs.spring.io/spring-amqp/docs/3.2.x/api/org/springframework/amqp/rabbit/test/RabbitListenerTest.html): `spy`, `capture`, and listener restrictions.
- [Spring AMQP — Annotation-driven Listener Endpoints](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/enable.html): `@RabbitListener`, listener containers, ack modes, and error handling.
- [Java SE — CountDownLatch](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/CountDownLatch.html): `await`, `countDown`, timeouts, interruption, and memory-consistency effects.
- [Mockito — Documentation](https://site.mockito.org/): spies, `doAnswer`, `verify`, matchers, and asynchronous verification.
- [Spring Boot — Testing with Testcontainers](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html): starting isolated brokers and passing dynamic addresses into the Spring context.

**Takeaway:** `LatchCountDownAndCallRealMethodAnswer` lets the JUnit thread **wait for the expected number of `@RabbitListener` invocations** while still executing the listener's **real logic** through the harness. The reliable pattern is `getSpy(id)` → `getLatchAnswerFor(id, N)` → `doAnswer(...)` **before publish** → `await(timeout)` → `getExceptions()` → `verify(...)` → assert **business side effects**. The latch solves test synchronization; it **does not replace** publisher confirms, consumer ACKs, retries/DLQs, transactions, or idempotency testing in a Spring AMQP system.
