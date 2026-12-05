# Cleaning Up Listeners, Subscriptions, and Resources in Spring Modulith Testing

## 1. Problem: The Test Finished, Yet Listeners Are Still Active

In a Spring Modulith application, a business action may emit a Spring application event, get handled by multiple listeners, and then trigger async tasks, reactive streams, or a message consumer. The first test succeeds; by the second test, a listener from the first test still receives events or an old subscription keeps observing the stream. As a result, the second test sees extra events, writes to the database twice, or times out because resources were closed out of order.

For example: test A manually registers a listener to count `PaymentCaptured`, then forgets to remove it. Test B reuses the Spring `ApplicationContext` via the TestContext cache. When B publishes a new event, both A's listener and B's listener execute. If assertions only check "at least one event arrived," the test may **falsely pass**; if listener A still holds references to a cleaned-up fixture, test B may fail on another thread.

The topic **"Cleaning Up Listeners, Subscriptions, and Resources"** belongs to the *Test isolation* chapter of the `SPRING_MODULITH_VERIFICATION_TESTING` unit. The unit's goal is verifying architectural boundaries with `ApplicationModules` and cross-module dependency rules; practicing `@ApplicationModuleTest`, events, databases, integration testing, and placing quality gates in CI to block invalid dependencies and regressions.

In this lesson, **cleanup** does not mean "delete everything when the test finishes," but rather:

- Knowing **who created** the listener, subscription, or resource.
- Knowing **who owns** it and has the authority to stop/destroy it.
- Knowing the **completion point** safe enough before cleaning up.
- Preventing callbacks, messages, or commits from an earlier scenario from affecting a later one.
- Never accidentally destroying resources still used by another test or the Spring context.

After studying, you can design cleanup with clear lifecycles, avoid duplicate listener registrations, cancel subscriptions at the right scope, manage executors and broker consumers, handle timeout/failure branches, and verify isolation in CI.

## 2. Four Lifecycles That Must Be Distinguished

Not everything called a "listener" shares the same registration or cleanup mechanism.

| Component | Who Usually Registers It? | Appropriate Way to End | What Not to Do |
| --- | --- | --- | --- |
| Spring `@EventListener` / `@TransactionalEventListener` declared on a bean | Spring at context initialization | Spring manages lifecycle via the context; tests isolate context/beans only when genuinely needed | Arbitrarily removing production listeners from a cached context |
| `ApplicationListener` manually added to an event multicaster | Test code or custom infrastructure | Remove **that exact listener instance**, usually in `finally` or `AutoCloseable` | Clearing counters while forgetting to unregister |
| Reactive `Flux.subscribe(...)`, Spring Integration `SubscribableChannel.subscribe(...)` | Caller creating subscription/handler | `Disposable.dispose()` or `unsubscribe(handler)` per API | Assuming GC or returning from the test method unsubscribes automatically |
| Executors, schedulers, Kafka/RabbitMQ consumers, sockets, containers | Spring, test infrastructure, or external processes | Stop, cancel, close, shut down per **matching ownership and lifecycle** | Closing shared resources while other tests are still running |

An `@ApplicationModuleTest` only bootstraps a selected module/bean scope; it **does not automatically wipe database rows, broker offsets, static fields, or subscriptions created by tests outside Spring's management**.

### 2.1. Context-Managed Does Not Mean Test-Method-Scoped

A bean with `@EventListener` can live inside a Spring context reused across many test methods/classes. This is usually the **desired** behavior because the Spring TestContext cache speeds up tests.

If the listener is stateless and consumes events via the right contract, there is no need to unregister it after each method. If the listener holds mutable state, the defect is usually in state/test fixture design, not in Spring keeping beans across tests.

Conversely, a listener **added manually by a test** in `@BeforeEach` needs matching removal, even when the context is reused.

### 2.2. Resources Outside the Context Can Outlive the Context

Databases, Kafka topics, RabbitMQ queues, out-of-process HTTP mock servers, and persisted publications have their own lifecycles. `@DirtiesContext` only tells Spring TestContext to evict/recreate the context; it **does not** roll back a committed listener transaction, delete topics, erase pending publications, or wait for all asynchronous tasks to finish.

## 3. Ownership Model for Test Resources

A simple principle:

> **Whichever component creates or registers a resource must define the cleanup owner of that resource.**

Use an ownership table when designing tests:

| Resource | Typical Ownership Scope | When to Clean Up? | Evidence It Is Safe |
| --- | --- | --- | --- |
| Test listener added via `addApplicationListener` | Test method | After assertions and related event processing finish | Listener unregistered; no test-owned callbacks remain |
| Reactor `Disposable` | Test method / fixture instance | After the scenario completes or fails | Subscription disposed; pipeline holds no tear-down resources |
| `SubscribableChannel` handler | Method or test class | Unsubscribe the exact handler instance | Handler is no longer invoked by the channel for new events |
| Test-only executor | Test class / fixture owning the executor | After no scenario tasks remain to run | Tasks have terminal outcomes or follow cancellation policy |
| Spring-managed executor/consumer | Application context | Usually let Spring stop it on context close | Container/bean lifecycle reports stopped per contract |
| Kafka test consumer observer | Test method / class | After sufficient messages are observed | Consumer closed, no unintended polling or offset commits |
| RabbitMQ test queue | Dedicated test class / environment | After consumer has settled and closed | Test queue/consumer has no in-flight messages left |
| Registry publications | Database / test environment | After listeners/retries no longer touch that data | Clear DB/target ownership and cleanup policy |
| Testcontainers container | Class / suite / environment | When apps/contexts/clients no longer depend on it | Connections/workers closed and context lifecycle aligned |

**Do not equate "cleanup was called" with "cleanup finished."** A stop/cancel call can return before an active callback completes. Understand API semantics and establish a synchronization point strong enough for the test contract.

```mermaid
flowchart TD
    A["Setup fixtures and register resources"] --> B["Record owner + cleanup action"]
    B --> C["Trigger scenario"]
    C --> D["Wait for business outcome / message by ID"]
    D --> E{"Required completion reached?"}
    E -->|"Yes"| F["Stop accepting new stimuli"]
    E -->|"Timeout/error"| G["Collect logs, handle pending tasks"]
    G --> F
    F --> H["Stop consumers/subscriptions/test listeners"]
    H --> I["Wait for in-flight work as feasible"]
    I --> J["Clean dedicated DB/registry/broker resources"]
    J --> K["Verify post-conditions and release"]
```

Exact ordering between steps depends on the system: for example, you cannot close a broker before a producer finishes sending required messages, and cannot delete an order while a consumer still needs to read it. The diagram is a **mental workflow**, not a fixed shutdown order for every stack.

## 4. Spring Event Listeners: Which Ones Should Be Removed?

Spring supports mechanisms such as:

```java
@Component
class PaymentCapturedListener {

    private final OrderPaymentService payments;

    PaymentCapturedListener(OrderPaymentService payments) {
        this.payments = payments;
    }

    @EventListener
    void on(PaymentCaptured event) {
        payments.recordCapture(event);
    }
}
```

The listener above is an application bean **registered by Spring**. In tests with a reused context, do not invoke multicaster APIs to remove this listener and leave the cached context missing a handler: subsequent tests may fail unrelatedly.

When testing only the `orders` module's reaction:

- Place the test under the module's package and use `@ApplicationModuleTest` with the appropriate bootstrap scope.
- Do not manually register a second copy of a production listener.
- Use `Scenario` to publish events and wait for state via the module's API.
- If external dependencies must be replaced, use well-designed test doubles/ports or test configurations.
- For listeners registered solely by tests, manage registration and removal symmetrically.

**Illustrative code** in this lesson uses application-defined domain types such as `PaymentCaptured` and `OrderPaymentService`; these are not built-in Spring Modulith APIs.

### 4.1. Manual Listeners via Event Multicaster

Spring provides `ApplicationEventMulticaster` and implementations such as `SimpleApplicationEventMulticaster` to register `ApplicationListener` instances programmatically. Below is a **unit test independent of any Spring Boot context**:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;
import org.springframework.context.ApplicationEvent;
import org.springframework.context.ApplicationListener;
import org.springframework.context.event.SimpleApplicationEventMulticaster;

class ProgrammaticListenerLifecycleTests {

    static final class ProbeEvent extends ApplicationEvent {
        ProbeEvent(Object source) {
            super(source);
        }
    }

    @Test
    void unregistersTheExactListenerInstance() {
        var multicaster = new SimpleApplicationEventMulticaster();
        var calls = new AtomicInteger();

        ApplicationListener<ProbeEvent> listener =
                event -> calls.incrementAndGet();

        multicaster.addApplicationListener(listener);

        try {
            multicaster.multicastEvent(new ProbeEvent(this));
            assertThat(calls.get()).isEqualTo(1);
        } finally {
            multicaster.removeApplicationListener(listener);
        }

        multicaster.multicastEvent(new ProbeEvent(this));
        assertThat(calls.get()).isEqualTo(1);
    }
}
```

In this example, the exact same `listener` object is passed to `addApplicationListener(...)` and `removeApplicationListener(...)`. Creating a new identical-looking lambda when removing usually **fails** to remove the registered instance.

This is a unit test for a listener manually registered on *the test's own* multicaster. Do not grab the application context's shared multicaster and remove framework-managed listeners.

### 4.2. Registration Handles So Cleanup Is Not Forgotten

An `AutoCloseable` wrapper binds registration directly to removal:

```java
import java.util.concurrent.atomic.AtomicBoolean;

import org.springframework.context.ApplicationListener;
import org.springframework.context.event.ApplicationEventMulticaster;

final class ListenerRegistration implements AutoCloseable {

    private final ApplicationEventMulticaster multicaster;
    private final ApplicationListener<?> listener;
    private final AtomicBoolean closed = new AtomicBoolean();

    ListenerRegistration(
            ApplicationEventMulticaster multicaster,
            ApplicationListener<?> listener) {

        this.multicaster = multicaster;
        this.listener = listener;
        multicaster.addApplicationListener(listener);
    }

    @Override
    public void close() {
        if (closed.compareAndSet(false, true)) {
            multicaster.removeApplicationListener(listener);
        }
    }
}
```

In the test:

```java
try (var registration =
        new ListenerRegistration(multicaster, testListener)) {
    // Trigger stimulus; await/verify events.
} // close() attempts to remove the exact registered listener.
```

The wrapper is **test-support code defined by the project**. Such a handle should own only test-registered resources. Never use it to remove Spring-managed production listener beans.

**Concurrency note:** `removeApplicationListener(...)` does not necessarily stop an already-dispatched invocation or a callback running on an executor. Unregistering only stops future dispatches per multicaster semantics; if a test must prove a callback finished, an appropriate completion signal is still required.

## 5. Spring-Managed `@EventListener`: Do Not Use Cleanup to Alter Business Wiring

Some tests try removing listeners themselves to block unwanted side effects. For example, an `orders` test receives an event, wants to avoid sending real emails, and removes the `notifications` listener at the end of the method.

That has at least three problems:

1. The test mutates the **live bean graph** of a shared context, making later tests unpredictable.
2. Removing the listener might not undo events it already received or tasks it already scheduled.
3. The test no longer reflects the dependencies/configuration the application module genuinely needs.

A better solution is picking the **right bootstrap scope**:

| Test Responsibility | Appropriate Approach |
| --- | --- |
| Testing `orders` logic without an email adapter | Module-scoped `@ApplicationModuleTest`, ports/fakes for external dependencies |
| Testing producer event contracts | `PublishedEvents`, filtering by event type/ID |
| Testing consumer event handling | `@ApplicationModuleTest` and `Scenario` awaiting state |
| Testing real collaboration across modules | Integration test with dependency scope or appropriate `@SpringBootTest` |
| Testing email/Kafka adapters | Adapter integration tests with fake server / test broker |
| Testing dynamic listeners registered by a plugin | Dedicated registration/unregistration lifecycle tests, by owner |

Do not widen `@ApplicationModuleTest` to the whole app just to make setup easier, nor strip production listeners via hidden side effects. Both can cause tests to miss wiring defects or module boundary violations.

## 6. Reactive Streams Subscriptions: Dispose the Exact Handle

A Reactor `Flux.subscribe(...)` call creates a subscription that begins receiving signals; the API can return `reactor.core.Disposable`. When a test creates a subscription, it must decide when to cancel via `dispose()`.

Example test-support using a stream **owned by the test**:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;

import org.junit.jupiter.api.Test;
import reactor.core.Disposable;
import reactor.core.publisher.Sinks;

class ReactiveSubscriptionLifecycleTests {

    @Test
    void disposesItsOwnSubscription() {
        Sinks.Many<String> sink =
                Sinks.many().multicast().onBackpressureBuffer();

        List<String> received = new CopyOnWriteArrayList<>();
        Disposable subscription =
                sink.asFlux().subscribe(received::add);

        try {
            assertThat(sink.tryEmitNext("EVENT-A"))
                    .isEqualTo(Sinks.EmitResult.OK);
            assertThat(received).containsExactly("EVENT-A");
        } finally {
            subscription.dispose();
        }

        assertThat(subscription.isDisposed()).isTrue();
    }
}
```

This tests the **Reactor API**, not a default `@ApplicationModuleTest`, and only compiles if the project includes Reactor. `Sinks.Many` here is a local object created by the test, unshared with other scenarios. A pipeline using `publishOn(...)` or a broker adapter may execute asynchronously; tests must await completion signals before asserting.

### 6.1. What `dispose()` Means and Does Not Mean

Disposing a Reactor subscription typically prevents receiving **future signals** per publisher/operator semantics. It does not automatically:

- Roll back committed database transactions.
- Recall HTTP requests already sent to a server.
- Delete messages already received by a broker.
- Guarantee every in-flight callback has halted at the exact instant of the call.
- Clean up other subscriptions created by code whose handles the test did not keep.

If a test has a listener call `subscribe(...)`, loses the `Disposable`, and later disposes a newly created `Disposable`, the old subscription may still remain active. **Keep the exact handle from the registration.**

### 6.2. For Finite Pipelines, Prefer Tests with Clear Completion

When processing a `Mono` or a finite `Flux`, `StepVerifier` can be used if `reactor-test` is available. Tests can verify items, terminal signals, errors, cancellation, and virtual time per Reactor semantics.

When testing a continuously live hot stream, create the subscription in a clear scope and explicitly call `thenCancel()`/dispose once enough signals have been observed. Never fire-and-forget `subscribe()` in `@BeforeAll` without a matching-scope cancellation strategy.

### 6.3. Global Hooks Must Also Be Cleaned If Created by Tests

Some Reactor hooks/scheduler factories are process-wide. Tests enabling global diagnostic hooks without resetting can affect other tests' pipelines. Prefer local test utilities, and if global hooks must be configured, use the library's published reset API alongside serialized/fork isolation.

Never use reflection to manually clear internal static maps of Reactor or frameworks.

## 7. Spring Integration `SubscribableChannel`: Symmetric Subscribe and Unsubscribe

If the project uses Spring Integration, `SubscribableChannel` lets you register a `MessageHandler` and remove that exact handler.

Unit test example for `DirectChannel`:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;

import org.junit.jupiter.api.Test;
import org.springframework.integration.channel.DirectChannel;
import org.springframework.messaging.MessageHandler;
import org.springframework.messaging.support.MessageBuilder;

class ChannelSubscriptionTests {

    @Test
    void removesTheSameHandler() {
        DirectChannel channel = new DirectChannel();
        List<String> observed = new CopyOnWriteArrayList<>();

        MessageHandler handler = message ->
                observed.add((String) message.getPayload());

        channel.subscribe(handler);

        try {
            boolean accepted = channel.send(
                    MessageBuilder.withPayload("ORDER-PLACED").build());

            assertThat(accepted).isTrue();
            assertThat(observed).containsExactly("ORDER-PLACED");
        } finally {
            channel.unsubscribe(handler);
        }
    }
}
```

`DirectChannel` is a Spring Integration component, **not** a durable broker. The `spring-integration-core` dependency is needed to run this illustration.

In a real system, having a test add a handler onto a **Spring-context-managed** channel leaks if never unsubscribed. On the other hand, handlers wired automatically by a Spring Integration flow belong to that flow/context lifecycle; do not manually remove part of a production flow unless you control the whole flow lifecycle.

## 8. How Do Event Listeners, Subscriptions, and Message Consumers Differ?

The following table helps choose the right synchronization and cleanup:

| Mechanism | Completed in What Sense? | Owner's Cleanup Action |
| --- | --- | --- |
| Spring synchronous listener | Listener callback along dispatch path returned | Do not unregister managed listeners; remove test-owned ones when dispatches finish |
| `@Async` listener | Worker genuinely finishes its task per contract | Quiescence/completion signal before resetting or closing test-owned executors |
| `@TransactionalEventListener(AFTER_COMMIT)` | Publisher transaction commits and callback is dispatched | Do not close resources before commit/callback; verify state is visible |
| Reactor `Disposable` | Subscription cancelled/disposed per contract | Call `dispose()` on the test's own handle |
| Spring Integration handler | Handler is no longer subscribed | Call `unsubscribe(handler)` on the exact instance |
| Kafka listener container | Consumer stops per API/lifecycle; in-flight records handled per config | Stop only containers owned by or scoped for the test; account for offsets/rebalances |
| RabbitMQ listener container | Consumer stops and ack/nack/requeue settle per contract | Stop the right container/consumer; clean test queues if in scope |
| Testcontainers service | Clients, listeners, and contexts no longer need the endpoint | Close container per aligned lifecycle |

**Reaching a target business state does not necessarily mean all side effects are finished.** For example, a listener may commit `PAID` and then publish `OrderPaid` to a broker. If the test awaits `PAID` and immediately deletes the order, downstream work may still be running.

## 9. Quiescence: How Do You Know It Is Safe to Clean Up?

*Quiescence* in testing means the state where **tasks associated with the resource being cleaned can no longer mutate or access that resource**. This is a stronger condition than "waited some arbitrary duration."

Helpful indicators:

- Future or task-specific completion finished, not merely `activeCount == 0` at a single instant on an executor.
- The listener emitted a completion marker for **the exact event ID**.
- The broker consumer processed/acked the message at the tested checkpoint.
- A write transaction committed and the query API observes the state.
- Retry/resubmission workers are stopped or isolated within the test environment.
- No subscribers or test observers hold references to data scheduled for deletion.

### 9.1. Using a Test `CountDownLatch` Gate to Verify Races

A test-owned gate can deliberately hold a worker at a checkpoint to verify ordering. Example helper:

```java
import java.time.Duration;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

final class ListenerGate {

    private final CountDownLatch entered = new CountDownLatch(1);
    private final CountDownLatch release = new CountDownLatch(1);

    void blockAtCheckpoint() throws InterruptedException {
        entered.countDown();
        release.await();
    }

    boolean awaitEntered(Duration timeout) throws InterruptedException {
        return entered.await(timeout.toMillis(), TimeUnit.MILLISECONDS);
    }

    void release() {
        release.countDown();
    }
}
```

This helper is **project-defined test-support**, not a Spring Modulith API. If injected into a listener via test configuration, each scenario should get its own gate or isolated lifecycle. In tests:

1. Wait on `awaitEntered(...)` with a finite timeout.
2. Check state before the tested checkpoint.
3. Always call `release()` in `finally`, even if assertions fail.
4. Wait for the future/handler completion after releasing, rather than returning immediately.
5. Clean up data only once callbacks are no longer using the resource.

**Never share a static latch across methods.** A one-shot latch at 0 never resets; later tests may pass prematurely. Never let a failed assertion leave a task blocked forever and hang all of CI.

### 9.2. Cancellation Does Not Mean Transaction Rollback

If a test calls `future.cancel(true)`, interrupting the task is just a concurrency API request: the task might ignore interrupts, or may have already committed DB rows or published messages. Never assume data reverted to baseline. After cancelling, still verify the outcome, transaction/resource cleanup, and worker state.

### 9.3. Negative Assertions Require Their Own Synchronization Point

For requirements like "no duplicate notifications," reading a counter right after publish and seeing `0` **does not** prove the handler skipped creating notifications; the handler may simply not have run yet. Tests must know the stimulus was processed or rejected via an observable terminal signal before checking negative side effects.

## 10. `@BeforeEach`, `@AfterEach`, and `try/finally`: Where Should Cleanup Live?

Guidelines:

- **Resources scoped to a block of code:** prefer `try-with-resources` if `AutoCloseable`.
- **Resources created at test start and used throughout the method:** `try/finally` or `@AfterEach` if symmetric registration/cleanup is guaranteed.
- **Resources shared across a test class:** manage via `@BeforeAll`/`@AfterAll` or a class-scoped fixture with a clear owner; never clean mid-class while methods still use them.
- **Spring-context-owned resources:** let Spring manage their lifecycle; use `@DirtiesContext` only when the context is genuinely unsafe to reuse.
- **External/shared resources:** never delete merely because a method ended; require explicit ownership and isolation.

### 10.1. Unregistering in `finally` Is Often Safer Than `@AfterEach` Alone

```java
ListenerRegistration registration =
        new ListenerRegistration(multicaster, testListener);

try {
    publishAndVerifyScenario();
} finally {
    registration.close();
}
```

Benefit: cleanup sits right beside registration, even across multi-step setups. `@AfterEach` remains useful for method-level fixtures, though be careful if setup throws before a field receives its handle.

### 10.2. What If `@BeforeEach` Setup Fails?

Anti-pattern example:

```java
@BeforeEach
void prepare() {
    registerListener(); // Already registered.
    startExternalServer(); // Throws an exception.
    // Handle was not yet stored/cleaned up.
}
```

With multi-step setups, push each created resource onto a test-scoped cleanup stack immediately upon creation. When a later step fails, earlier resources must still be cleaned up. An `AutoCloseable` helper can gather multiple cleanup actions, close them in reverse creation order, and preserve cleanup errors without swallowing the original error.

### 10.3. `@AfterAll` and `@TestInstance(PER_CLASS)`

When a test class shares a broker observer or test server, `@AfterAll` can fit, provided no workers/consumers still reference that resource. JUnit `PER_CLASS` makes instance fields persist across methods too; that does not create isolation by itself. If a test class holds a shared mutable recorder, reset/filter by ID, synchronize, or split fixtures.

## 11. A Testable Cleanup Stack

You can build a small test utility to manage multiple `AutoCloseable` resources in LIFO order: closing later-created resources first.

```java
import java.util.ArrayDeque;
import java.util.Deque;

final class TestResources implements AutoCloseable {

    private final Deque<AutoCloseable> resources = new ArrayDeque<>();

    <T extends AutoCloseable> T own(T resource) {
        resources.push(resource);
        return resource;
    }

    @Override
    public void close() throws Exception {
        Exception failure = null;

        while (!resources.isEmpty()) {
            try {
                resources.pop().close();
            } catch (Exception cleanupError) {
                if (failure == null) {
                    failure = cleanupError;
                } else {
                    failure.addSuppressed(cleanupError);
                }
            }
        }

        if (failure != null) {
            throw failure;
        }
    }
}
```

This is **illustrative test-support code**. It owns resources intentionally pushed onto the stack by the test; it does not decide how to stop Kafka/RabbitMQ or Spring beans managed elsewhere. When closing a resource that involves async operations, the wrapper must enforce required completion semantics before returning, or expose a dedicated await step.

Usage inside a method:

```java
try (var resources = new TestResources()) {
    var registration = resources.own(
            new ListenerRegistration(multicaster, listener));
    // Register and own additional resources as needed.
    // Run scenario, verify outcomes, await related work.
} // Resources are closed in LIFO order.
```

**Never swallow cleanup failures:** if a test assertion already failed and cleanup fails too, both are valuable for root-cause analysis. The utility preserves cleanup exceptions via suppressed exceptions; exact merging with assertion failures depends on Java `try-with-resources` and runner semantics.

## 12. Executors and Schedulers: Which Owner Has the Right to Stop Them?

In Spring Boot, `TaskExecutor`/`TaskScheduler` may be shared beans across multiple modules. A module test **must not** call `shutdown()` on a production executor reused via the context cache just to stop one scenario's task, because subsequent tests will no longer be able to submit tasks.

Distinguish clearly:

| Resource | Appropriate Owner | Action |
| --- | --- | --- |
| Executor that is a context singleton bean | Spring application context | Spring manages shutdown when closing the context; tests do not kill it arbitrarily |
| Dedicated executor created by the test | Test method/class | Deliberately await/cancel tasks, `shutdown`, and `awaitTermination` |
| Future of a test-submitted task | Scenario | Await outcome or cancel per contract; do not assume side effects rolled back |
| Scheduled task dynamically registered by fixture | Fixture / test infrastructure | Keep handle to cancel the registered task |
| Production scheduled job | Spring / application | Choose profiles/test config or test the scheduler separately instead of killing global jobs arbitrarily |

### 12.1. Test-Owned Executor with Explicit Lifecycle

Pure Java example for managing a **test-created** executor:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;

class TestExecutorLifecycleTests {

    @Test
    void closesItsOwnExecutor() throws Exception {
        ExecutorService executor = Executors.newSingleThreadExecutor();

        try {
            var result = executor.submit(() -> "completed");
            assertThat(result.get(2, TimeUnit.SECONDS))
                    .isEqualTo("completed");
        } finally {
            executor.shutdown();

            if (!executor.awaitTermination(2, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        }
    }
}
```

This example applies to a **local executor**, not an instruction to call `shutdownNow()` on a Spring-context-managed `TaskExecutor` bean. `shutdownNow()` only attempts to interrupt tasks; it does not guarantee all work stops instantaneously or roll back committed transactions.

### 12.2. Testing Schedulers and Virtual Time

A scheduler can retain jobs/timers after a test if the test manually registers a task and fails to cancel it. Keep the `ScheduledFuture` or equivalent handle and cancel it when done. Using `Clock.fixed(...)` for business time **does not cancel or fast-forward scheduled tasks**; a mock scheduler or appropriate virtual-time tooling may be needed.

Never alter global schedulers or Reactor hooks in one test and leave them dirty for other tests, especially when CI runs in parallel.

## 13. Kafka Consumers: Stopping Containers Differs from Deleting Topics

In Spring Kafka, a listener declared with `@KafkaListener` is typically managed by the framework via a listener container. `KafkaListenerEndpointRegistry` lets you look up containers by listener ID when configured appropriately.

Illustrative API example:

```java
import org.springframework.kafka.config.KafkaListenerEndpointRegistry;
import org.springframework.kafka.listener.MessageListenerContainer;

class KafkaTestConsumerControl {

    private final KafkaListenerEndpointRegistry registry;

    KafkaTestConsumerControl(KafkaListenerEndpointRegistry registry) {
        this.registry = registry;
    }

    void stopListenerOwnedByThisTest(String id) {
        MessageListenerContainer container =
                registry.getListenerContainer(id);

        if (container == null) {
            throw new IllegalStateException(
                    "Listener container not found: " + id);
        }

        container.stop();
    }
}
```

**Use only when that container truly belongs to the test's scope or stopping is intentionally part of the test design.** Never stop the entire registry or a production consumer inside a cached context without restarting or isolating it.

Depending on implementation, stopping may involve async callbacks/lifecycles; tests must not assume "calling `stop()` finished = every message is processed and acked." Await the stopped state / completion point per API and goal.

### 13.1. Kafka Has Multiple Layers of State

- **Consumer container:** Spring's worker/poll loop in the JVM.
- **Consumer group:** membership, rebalances, and committed offsets.
- **Topic/partition:** records stored on the broker.
- **Retry/DLT:** failed messages remaining on auxiliary topics.
- **Business DB:** handler commits.
- **Event Publication Registry:** if the application flow uses tracking, publication state is managed separately.

Stopping a container **does not erase** committed offsets, topic records, or DLTs. Creating a fresh consumer observer group enables independent event observation, provided the observer is closed afterward and has proper offsets/assignments before the stimulus.

### 13.2. Never Share a Consumer Group Between an Observer and a Business Consumer

Two consumers in the same group split partitions; a test observer can "steal" records meant for the business consumer. For outbound message tests, use a separate observer group and filter by `eventId`; for inbound consumer tests, let the business consumer process the message, then read state via the public API.

After the test, close test-owned observers. Never delete shared topics or reset offsets of production/other-test groups.

## 14. RabbitMQ: Queues and Consumers Have Independent Lifecycles

RabbitMQ has exchanges, bindings, queues, consumers, and ack/nack/requeue mechanics. Cleaning a Java object does not mean a queue is empty or messages are settled.

Cases to distinguish:

- **Dedicated test observer queue:** test owns the queue/consumer and can delete it after stopping the consumer and verifying expected messages.
- **Application listener container:** framework-owned; tests must not stop it if the context will be reused by other methods.
- **Shared durable queue:** never purge arbitrarily, as it may hold another test's messages or valid work.
- **DLQ/retry queue:** may hold poison messages from prior scenarios; isolate by scope.

An integration test can use a unique queue per class or environment, distinct correlation IDs per method, and cleanup once no consumers are in flight. When testing retries/DLQs, **never assert "queue is empty" immediately after publishing**: the consumer may not have started processing yet.

## 15. Event Publication Registry: Cleaning Subscriptions Does Not Clean Durable Publications

Spring Modulith supports the Event Publication Registry according to configuration and storage provider. The registry tracks publications for eligible listener targets, including **incomplete** publications pending resubmission/retry.

A scenario can be polluted if:

1. Test A emits `PaymentCaptured` and the listener fails.
2. The registry retains A's incomplete publication.
3. Test A removes its test-created listener or subscription.
4. Test B uses the same registry database and starts a retry/resubmission worker.
5. The worker reprocesses A's event while B is running.

**Removing a listener does not erase registry data.** Just like `@DirtiesContext`, unsubscribing does not undo persisted publications.

| Milestone | Evidence to Check |
| --- | --- |
| Event published | `PublishedEvents` or producer contract test |
| Publication tracked by registry | Matching provider/API test probe, exact event and listener target |
| Listener finished | Terminal/completion signal, transaction outcome |
| Business state visible | Public query API by aggregate/correlation ID |
| No outstanding registry entries | Query per provider/retention policy and target |
| Recovery handled | Resubmission path finished, idempotency holds, business side effects not duplicated |

If a recovery test **intentionally keeps** an incomplete publication across a restart, it needs a database/schema/container **dedicated to that test**, without wiping it between phases. For independent tests, separate or clean publications by scope with a quiescence checkpoint before cleanup.

Do not assume table names or deletion APIs are identical across all registry providers; test infrastructure must match the active provider/version.

## 16. Databases, Transactions, and Cleanup: When Should Cleanup Run?

A `@TransactionalEventListener(phase = AFTER_COMMIT)` listener may run only after the event-publishing transaction commits. An `@Async` listener typically runs on another thread and may commit data in its own transaction.

Therefore:

- Fixtures preparing state must **commit** before listeners in other transactions read it.
- `saveAndFlush(...)` does not mean the transaction committed.
- `@Transactional` on a test method defaults to rolling back the test-managed transaction; it **does not** automatically roll back a listener's separate transaction.
- Deleting data immediately in `@AfterEach` upon test timeout can race with handlers still running.
- Waiting for a terminal state only proves **the predicate was satisfied**, not that subsequent audits, broker sends, or registry completions have finished.

### 16.1. A Responsible Cleanup Sequence

1. Generate distinct aggregate/event/correlation IDs for the scenario.
2. Confirm the fixture baseline has committed before the stimulus.
3. Trigger the event exactly once per test contract.
4. Wait for the business outcome via public APIs with a finite timeout.
5. If cleanup affects other side effects, wait for **the corresponding completion signal**.
6. Stop receiving test-owned messages/subscriptions; remove test listeners.
7. Close test-owned observers/consumers; close local executors if owned.
8. Clean registry/DB/broker state **by ID/namespace** respecting foreign keys, or discard the isolated environment.
9. Verify no tasks remain that could touch the cleaned data.
10. If quiescence is uncertain after a timeout, preserve the isolated environment for investigation rather than deleting shared resources blindly.

A test checking only the database without a broker can have a shorter cleanup. The goal is **sufficient quiescence for the resources being cleaned**, not waiting forever for unrelated parts of the application.

## 17. `@ApplicationModuleTest` Example: Spring Manages the Listener, the Test Cleans Only Its Own Resources

Suppose `payments` publishes a public event and `orders` handles it. Below are types **defined by the illustrative application**, not classes auto-generated by Spring Modulith. Each `public` declaration belongs in its own Java file.

```java
// File: com/example/shop/payments/events/PaymentCaptured.java
package com.example.shop.payments.events;

import java.math.BigDecimal;
import java.util.UUID;

public record PaymentCaptured(
        UUID eventId,
        UUID orderId,
        String transactionId,
        BigDecimal amount) {}
```

```java
// File: com/example/shop/orders/OrderStatus.java
package com.example.shop.orders;

public enum OrderStatus {
    AWAITING_PAYMENT, PAID, PAYMENT_FAILED
}
```

```java
// File: com/example/shop/orders/OrderPaymentSnapshot.java
package com.example.shop.orders;

import java.math.BigDecimal;
import java.util.UUID;

public record OrderPaymentSnapshot(
        UUID orderId,
        OrderStatus status,
        UUID processedEventId,
        String transactionId,
        BigDecimal capturedAmount) {

    public boolean matches(
            UUID expectedEventId,
            String expectedTransactionId,
            BigDecimal expectedAmount) {

        return status == OrderStatus.PAID
                && expectedEventId.equals(processedEventId)
                && expectedTransactionId.equals(transactionId)
                && capturedAmount != null
                && capturedAmount.compareTo(expectedAmount) == 0;
    }
}
```

```java
// File: com/example/shop/orders/OrderQueries.java
package com.example.shop.orders;

import java.util.Optional;
import java.util.UUID;

public interface OrderQueries {
    Optional<OrderPaymentSnapshot> paymentOf(UUID orderId);
}
```

The test fixture must return a fresh, committed aggregate ID:

```java
// Project-implemented test-support interface.
import java.math.BigDecimal;
import java.util.UUID;

interface OrderFixture {
    UUID createAwaitingPaymentAndCommit(BigDecimal amount);
}
```

Concrete test:

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import java.math.BigDecimal;
import java.time.Duration;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest
class OrderListenerCleanupTests {

    @Autowired OrderFixture fixture;
    @Autowired OrderQueries orders;

    @Test
    void capturesPaymentWithoutRegisteringAnExtraListener(
            Scenario scenario) {

        BigDecimal amount = new BigDecimal("125000.00");
        UUID orderId =
                fixture.createAwaitingPaymentAndCommit(amount);
        UUID eventId = UUID.randomUUID();
        String transactionId = "TX-" + eventId;

        assertThat(orders.paymentOf(orderId).orElseThrow().status())
                .isEqualTo(OrderStatus.AWAITING_PAYMENT);

        scenario.publish(new PaymentCaptured(
                        eventId, orderId, transactionId, amount))
                .andWaitAtMost(Duration.ofSeconds(8))
                .forStateChange(
                        () -> orders.paymentOf(orderId),
                        state -> state.filter(view ->
                                view.matches(eventId, transactionId, amount))
                                .isPresent())
                .andVerify(state -> {
                    OrderPaymentSnapshot result = state.orElseThrow();

                    assertThat(result.orderId()).isEqualTo(orderId);
                    assertThat(result.status()).isEqualTo(OrderStatus.PAID);
                    assertThat(result.transactionId())
                            .isEqualTo(transactionId);
                    assertThat(result.capturedAmount())
                            .isEqualByComparingTo(amount);
                });
    }
}
```

**Limitations of the sample code:** the project needs the `PaymentCaptured` listener in `orders`, repository/query adapters, an `OrderFixture` bean registered in the test context, and an appropriate transaction manager. The test method does not manually add a listener: Spring owns production listener lifecycles.

If the listener uses `@TransactionalEventListener(AFTER_COMMIT)`, the test's event-publishing path must have an appropriate transaction commit. Depending on version/configuration, do not assume every `publish(...)` call shares identical transaction semantics; inspect your application's execution path before blaming timeouts on a removed listener.

### 17.1. Does This Test Clean Up All Resources?

**No.** This test primarily verifies event → business state and avoids duplicate listener registration. It does not automatically delete committed orders, purge durable registry publications, or close brokers. The suite's data cleanup strategy must be designed per fixture scope and after related tasks complete.

This is intentional: a `Scenario` example should not pretend `andWaitForStateChange(...)` solves the entire resource lifecycle.

### 17.2. When Adding a Dynamic Test Observer

If a test collects events with a manually registered observer, wrap the observer in `ListenerRegistration` and `try-with-resources` as in Section 4; wait for the observer callback to process **the matching event ID** before closing. When using `PublishedEvents` for publication contracts, manually registering an observer on the event multicaster is usually unnecessary.

## 18. Scoped Cleanup Flow in Tests Using a Real Broker

An integration test design can use:

```text
SETUP
  - Provision dedicated test namespace / topic / queue / consumer group if needed.
  - Initialize test-owned observer/consumer, store handle.
  - Register dynamic listener (if any), store handle.
  - Generate fresh business ID and event ID; commit fixture.

STIMULUS
  - Invoke use case or publish event exactly once.

WAIT / VERIFY
  - Wait for matching event ID, producer ack, or consumer completion per goal.
  - Wait for public read API to reach scenario's state + invariants.
  - If testing duplicates/retries, wait for the redelivery pass to complete too.

TEARDOWN
  - Stop creating new stimuli.
  - Close the exact subscription/observer instance.
  - Wait for in-flight work to finish per contract.
  - Stop test-owned containers/consumers if needed.
  - Clean data/registry/messages by scope or destroy dedicated test environment.
  - Report cleanup errors instead of silently ignoring them.
```

If an observer and a business consumer **share a RabbitMQ queue**, they compete for messages; use a dedicated observer queue when observing outbound transport. With Kafka, an observer can use its own consumer group, while still configuring offsets/assignments properly and filtering by event ID.

### 18.1. Why Is Cleaning by Shared Queue/Topic Name Dangerous?

A command purging/truncating an entire topic/queue or registry can break tests running in parallel. Similarly, a test stopping every listener container in the context can prevent other scenarios from receiving events.

Clean up only **test-owned resources** that are namespaced/ID-scoped. When shared infrastructure or concurrency tests prevent separation, run that group sequentially or in a dedicated environment.

## 19. Context Cache, `@DirtiesContext`, and Resource Lifecycles

The Spring TestContext cache boosts performance by reusing contexts with equivalent configuration. Implications:

- Production listener beans continue living across test methods: **by design**.
- Singleton test recorders may hold events from previous scenarios: filter by ID or reset/instance-scope them.
- Dynamically registered listeners on the context's multicaster keep firing if forgotten.
- Test-only executors/schedulers created outside the context are not closed by Spring when the context closes.
- DBs/brokers/containers are not cleaned merely by context cache eviction.

`@DirtiesContext` fits when **the context is genuinely polluted** and cannot be safely reset. Never use it as a replacement for a forgotten `unsubscribe()`/`dispose()` call or to wipe out-of-context storage automatically.

### 19.1. Static Fields Can Retain References to Closed Contexts

Anti-pattern:

```java
final class GlobalEventBridge {
    static ApplicationEventPublisher publisher;
}
```

If a test stores a bean/publisher in a static field, after the context closes the static field can keep referencing the closed context/bean. A later test using this bridge may publish into a closed context or encounter invalid callback state.

Never use a static global holder to bypass DI. Inject dependencies via Spring beans or properly scoped test fixtures. If a library uses an official global registry, follow the library's lifecycle API and isolate tests accordingly.

### 19.2. Testcontainers `static @Container` Can Be Valid, Yet Requires Lifecycle Alignment

A `static` container reused per class/suite is not automatically an error. However, if the Spring context cache retains clients/connections pointing to a container stopped by the JUnit extension after a class, the next test will hit connection errors. Pick compatible context/container lifecycles and still isolate data between test methods.

Never delete a shared container while other contexts or tests still hold open connections to it.

## 20. Signs of Faulty Cleanup and Diagnosis

| Symptom | Possible Cause | How to Verify |
| --- | --- | --- |
| Event callback runs twice | Listener manually registered twice or never removed | List registration owners, check listener instances |
| Test B sees A's events | Static/singleton recorder or A's async callback still running | Correlation IDs, completion/cleanup timing |
| DB still has rows after `@DirtiesContext` | Listener committed separately or fixture committed | Transaction boundaries and DB cleanup |
| `Scenario` times out after prior test | Earlier test stopped shared production executor/listener | Inspect context lifecycle and container running state |
| `Flux` keeps logging after test | Subscription never disposed or pipeline still has tasks | Track `Disposable`, schedulers, and subscriber counts |
| Spring Integration handler called repeatedly | `SubscribableChannel` handler never unsubscribed | Keep exact subscribed handler instance |
| Kafka consumer test receives no records | Stale group offset, partition assignment, stopped container | Registry, group ID, offsets, and start/stop timing |
| RabbitMQ consumer occasionally drops messages | Observer competing on the same queue | Queue/consumer ownership, ack/requeue |
| Cleanup causes listener to report missing row | Data deleted before async listener finished | In-flight work and transaction commits |
| Old message reprocessed after restart | Registry/broker still holds incomplete publications | Registry storage, retry/resubmission policies |
| Test hangs on fault injection | Gate never released, task un-cancellable | `finally`, bounded awaits, thread dumps |
| Test passes immediately on stale state | Reused aggregate ID or overly permissive predicate | Baseline and fresh event/transaction IDs |
| Fails only under parallel execution | Global stop/purge/reset disrupting other tests | Per-test namespaces and lifecycle owners |
| Java process fails to exit after suite | Test-created threads/executors/servers not closed | Thread dumps, non-daemon threads, `close()/shutdown()` |

### 20.1. What to Log When Cleanup Fails?

Log **non-sensitive diagnostic details**:

- Scenario name and module under test.
- Dummy `orderId`, `eventId`, and `transactionId`.
- Listener targets / subscription handles created by the test.
- Registration, dispatch, commit, completion, and cleanup stages reached.
- Queue/topic/group/registry namespaces belonging to the test.
- Finite timeout and last observed state.
- Which resource failed to stop/close and its exception.

Never dump secrets, sensitive payloads, or entire environment properties. Never swallow cleanup errors, as doing so leaves the rest of the suite running in an untrustworthy state.

## 21. Verifying Architectural Boundaries During Resource Cleanup

An `orders` test must not import `notifications.internal.KafkaListenerContainer` or `inventory.internal.InventoryRepository` just to stop a listener or delete rows. Doing so turns cleanup into a path that **breaks module boundaries**.

The right direction:

1. Event-owning modules expose event contracts via public APIs or named interfaces.
2. Data-owning modules provide public query APIs for consumer-visible assertions.
3. Test infrastructure manages brokers/containers inside **integration-test scope**, not via another module's production API.
4. Resource cleanup goes through fixtures/adapters owning those resources; never reach directly into another module's `internal` package.
5. Architecture tests still run separately alongside behavioral tests.

Example exposing an event contract:

```java
// File: com/example/shop/payments/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.payments.events;
```

Consumer module restricting dependencies:

```java
// File: com/example/shop/orders/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "payments::events")
package com.example.shop.orders;
```

Verification:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureVerificationTests {

    @Test
    void respectsModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ShopApplication` is an illustrative Spring Boot application class. `allowedDependencies` must match the project's real module and named interface names. `ApplicationModules.verify()` detects invalid dependencies, but **does not** automatically check whether listeners unsubscribed or executors stopped; the two test groups complement each other.

## 22. CI Quality Gate: Turning Cleanup Into a Verification Criterion

A trustworthy pipeline should layer:

1. **Architecture gate:** `ApplicationModules.of(...).verify()` to block dependencies on other modules' internal packages.
2. **Unit lifecycle tests:** test registering/removing `ApplicationListener`, `Disposable`, and `SubscribableChannel` with local resources.
3. **Module event tests:** `@ApplicationModuleTest` + `Scenario`, committed fixtures, and assertions matching event IDs/state.
4. **Async listener tests:** verify completion/cancellation with no old tasks causing cross-scenario side effects.
5. **Broker integration tests:** verify Kafka groups/offsets or RabbitMQ queues/acks in namespaced environments.
6. **Registry/recovery tests:** isolate durable storage and test resubmission/idempotency per target.
7. **Resource-leak checks:** monitor lingering threads, listener/subscriber counts, open clients, pending tasks/publications.
8. **Isolation checks:** run a test alone, the full class/suite, and in parallel for safe groups.
9. **Failure reporting:** timeouts, leaks, or cleanup failures must fail CI; never mask errors with arbitrary retries.

Illustrative Gradle command if the project configures JUnit tests in the `test` task:

```bash
./gradlew test
```

If broker/integration tests live in a separate task, CI must run that task too. This lesson **does not execute Gradle** and does not assume a single `test` run covers all integration tests.

### 22.1. Pre-Merge Review Checklist

- [ ] Do I know which listeners/subscriptions/resources are Spring-owned vs. test-created?
- [ ] Does every register/subscribe operation have a matching unregister/unsubscribe?
- [ ] Does cleanup use the exact registered **handle/instance**?
- [ ] Are production listeners/executors never stopped inside a context that will be reused?
- [ ] Is `dispose()`/`cancel()` never assumed to roll back committed side effects?
- [ ] Is there a synchronization checkpoint before cleanup whenever async callbacks might still run?
- [ ] Is `Thread.sleep(...)` avoided as the sole way to wait for task completion?
- [ ] Do fixtures have distinct IDs and commit explicitly before async/after-commit events?
- [ ] Do predicates wait for the exact scenario's state and invariants?
- [ ] Are Kafka observers/RabbitMQ consumers scoped to the right test queues/groups?
- [ ] Are incomplete registry publications and retries managed separately from in-memory subscriptions?
- [ ] Are shared resources never purged/stopped during parallel tests?
- [ ] Is `@DirtiesContext` used only with clear justification, never as a substitute for scoped cleanup?
- [ ] Do architecture tests still verify module dependencies?
- [ ] Are cleanup failures logged and allowed to fail the test if reliability is compromised?

## 23. Hands-on Exercises

**Exercise A — Manually registered listeners:** Using `SimpleApplicationEventMulticaster`, add an `ApplicationListener`, multicast two events, and verify the invocation count. Remove the exact registered listener, emit a third event, and verify the counter does not increment.

**Exercise B — New lambda bug on removal:** Try `addApplicationListener(event -> ...)` followed by `removeApplicationListener(event -> ...)` with a separate lambda expression. Explain why two identical-looking lambdas cannot reliably remove the registration. Fix it by keeping the listener handle.

**Exercise C — Reactor subscriptions:** Create a local `Sinks.Many`, subscribe two observers, dispose one, and emit another event. Verify the remaining observer still receives events per contract; do not destroy the whole stream just to drop one test-owned subscription.

**Exercise D — Spring Integration:** Subscribe a `MessageHandler` to a `DirectChannel` and unsubscribe the exact instance in `finally`. Compare with forgetting to unsubscribe under context caching.

**Exercise E — Lifecycle via `@AfterEach`:** Create a test listener in `@BeforeEach`. Make the next setup step throw intentionally. Design a cleanup stack/handle so the stale listener does not survive into the next run.

**Exercise F — Async gates:** Create a listener with `ListenerGate` and hold the callback at a checkpoint. Intentionally fail an assertion while ensuring `release()` runs in `finally`; await worker completion before cleaning up the fixture. Do not use fixed sleeps.

**Exercise G — State vs. completion:** Have a listener update `PAID` and then publish `OrderPaid` to a broker. Show why awaiting `PAID` alone is unsafe before tearing down the broker/container; add an appropriate completion signal for the outbound send.

**Exercise H — Kafka:** Create an observer consumer in its own group and filter messages by event ID. Close the observer after assertions without stopping business listener containers of other modules. Diagnose what happens when stale group offsets cause the test to miss records.

**Exercise I — RabbitMQ:** Create a dedicated queue for an integration test and verify messages by correlation ID. Stop the consumer before deleting the queue; test an error path routing a message to the DLQ and clean up at the right scope.

**Exercise J — Event Publication Registry:** Intentionally leave an incomplete publication, then unregister a test observer. Verify the registry row still exists. Design a recovery test with a dedicated provider/DB to resubmit, await completion, and verify idempotency.

**Exercise K — Spring context cache:** Write two test classes with identical configuration. Have test A add a listener manually without removing it; observe test B receiving unexpected callbacks. Fix it with `ListenerRegistration` instead of defaulting everything to `@DirtiesContext`.

**Exercise L — Architecture and CI:** Add `ApplicationModules.verify()`, module event scenarios, and lifecycle tests to CI. Intentionally depend on another module's `internal` package on a learning branch; verify the architecture gate catches it, then revert.

**Completion criteria:** Every test-owned resource has a clear owner and cleanup action; listeners/subscriptions are cancelled via exact handles; async callbacks are synchronized before teardown; DBs/registries/brokers do not leak between scenarios; and architecture gates and behavioral tests work together.

## 24. Key Takeaways and References

**Do not clean up based on a hunch that "the test is over"; clean up by ownership and completion checkpoints.** Spring-registered listeners belong to the context lifecycle. Test-created listeners/subscriptions must keep handles to unregister/dispose. Executors, Kafka/RabbitMQ consumers, and external resources must be stopped/closed by their owners; durable DB rows and Event Publication Registry records must be managed independently.

In `SPRING_MODULITH_VERIFICATION_TESTING`, a solid test knows **which module and listener must run**, **when the listener genuinely completes**, **which resources remain**, and **who has authority to clean them up**. Combine `@ApplicationModuleTest`, `Scenario`, public query APIs, `ApplicationModules.verify()`, and CI quality gates to catch behavioral bugs, cleanup bugs, and architectural violations alike.

References:

- [Spring Modulith — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest`, `PublishedEvents`, and `Scenario`.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): listeners, the Event Publication Registry, and event reprocessing.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): `ApplicationModules.verify()` and module boundaries.
- [Spring Framework — Application Events](https://docs.spring.io/spring-framework/reference/core/beans/context-introduction.html): contexts, listeners, and event publication.
- [Spring Framework — Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): `@Async`, executors, schedulers, and lifecycles.
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html): `@TransactionalEventListener` and `AFTER_COMMIT`.
- [Spring Framework — Context Caching](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/caching.html): test context lifecycles.
- [Project Reactor — Reference Guide](https://projectreactor.io/docs/core/release/reference/): Reactor streams, subscriptions, and cancellation.
- [Spring Integration — Reference](https://docs.spring.io/spring-integration/reference/): message channels and subscribe/unsubscribe.
- [Spring for Apache Kafka — Reference](https://docs.spring.io/spring-kafka/reference/): listener containers, consumer groups, and offsets.
- [Spring AMQP — Reference](https://docs.spring.io/spring-amqp/reference/): queues, consumers, acks, and cleanup.
- [JUnit 5 User Guide](https://junit.org/junit5/docs/current/user-guide/): lifecycle callbacks, test instances, and parallel execution.
- [Testcontainers for Java](https://java.testcontainers.org/): container lifecycles in integration tests.
