# Preventing Static State Leakage Between Tests in Spring Modulith

## 1. Context: Why Does a Test PASS Alone Yet FAIL in the Full Suite?

Suppose the `payments` module publishes the `PaymentCaptured` event, while the `orders` module handles it and transitions the order to `PAID`. A test needs to verify that each order is updated with the exact transaction after the listener runs.

A developer creates a `static` set to avoid handling an event twice:

```java
// Anti-pattern: the ID set lives across the entire JVM/class loader.
private static final Set<String> PROCESSED_TRANSACTIONS =
        ConcurrentHashMap.newKeySet();
```

Test A publishes an event with code `CAPTURE-001`. The listener adds that code to the set and saves the order. Test B reuses code `CAPTURE-001`, but creates a different order. The listener sees the code already exists and skips the event; order B never becomes `PAID`. When test B runs alone, the set starts empty so B PASSES.

Reordering the two tests can flip the result. `@DirtiesContext` can restart the Spring context, yet **does not automatically clear static sets**. `@Transactional` can roll back the test's database changes, yet **does not roll back static memory**. That is *static state leakage*.

**Preventing static state leakage between tests** means ensuring state modified in one scenario does not outlive that scenario's intentional lifecycle and affect another scenario; pay special attention to state shared at the JVM/class-loader level rather than the object or transaction level.

This lesson belongs to the *Test isolation* chapter of the `SPRING_MODULITH_VERIFICATION_TESTING` unit. The unit's context is verifying Spring Modulith boundaries with `ApplicationModules` and cross-module dependency rules; practicing `@ApplicationModuleTest`, events, databases, and integration testing, while building CI quality gates to prevent invalid dependencies and regressions.

After this lesson, you can:

1. Distinguish the lifetime of `static` fields from test instances, Spring beans, `ApplicationContext`, and databases.
2. Recognize forms of mutable static state causing bugs in event listeners, fixtures, caches, test doubles, and helpers.
3. Understand why `static final` does not mean an object is immutable.
4. Design independent scenarios with distinct IDs, clear baselines, committed fixtures, and proper state assertions.
5. Choose among removing global state, moving to instance/test scope, conditional resets, or JVM isolation.
6. Examine interactions with async executors, `ThreadLocal`, static mocks, context caching, and parallel test runs.
7. Include isolation checks alongside `ApplicationModules.verify()` in CI.

## 2. What Is the Lifecycle of Static State?

In Java, a `static` field belongs to the **class** loaded by a class loader. It does not belong to a specific object and is not automatically recreated every time JUnit runs a test method.

Visualize it:

```mermaid
flowchart TD
    JVM["JVM test worker"] --> CL["Class loader"]
    CL --> ST["Class PaymentTestSupport / static fields"]
    JVM --> C1["Spring ApplicationContext A"]
    JVM --> C2["Spring ApplicationContext B"]
    C1 --> T1["Test scenario A"]
    C2 --> T2["Test scenario B"]
    T1 --> ST
    T2 --> ST
    T1 --> DB[("Test database")]
    T2 --> DB
```

Two contexts may contain different beans yet still run inside **the same JVM and class loader**, so they access the same static field. Nor is a static variable managed by Spring TestContext like a bean to be reset per test lifecycle.

| State Scope | Example | Recreated Fresh per Test Method? |
| --- | --- | --- |
| **Local method variable** | `UUID orderId = UUID.randomUUID()` | Yes, when the method runs again. |
| **JUnit test instance** | `private List<Event> seen = ...` | By default JUnit Jupiter creates a new instance per test method; configurable exceptions exist. |
| **Spring singleton bean** | `@Service OrderService` with mutable field | No; can persist across methods/classes when the context is reused. |
| **Static field** | `static Set<UUID> processed` | No; lives for the corresponding class loader/JVM lifetime. |
| **Committed database** | `orders`, `event_publication` tables | No; independent of class/JVM lifetime. |
| **Broker / external system** | Kafka topics, RabbitMQ queues, fake API server | No; requires its own isolation strategy. |

Also distinguish a **static field per class loader** from a "system-wide global variable": multiple JVMs or separate class loaders can hold separate static copies. That is another reason a static cache is not a reliable idempotency or coordination mechanism when an application is deployed across multiple instances.

### 2.1. JUnit Creating a Fresh Test Instance Does Not Solve Static State

JUnit Jupiter defaults to the `PER_METHOD` lifecycle: creating a new test class instance for each test method. Yet a field:

```java
private static int completedEvents = 0;
```

still survives across multiple instances of the same class. Switching from `@TestInstance(PER_CLASS)` back to the default curbs **instance-field leakage** on the test class; it **does not reset static fields**.

With `@TestInstance(TestInstance.Lifecycle.PER_CLASS)`, even **instance fields** of the test class can survive across methods. This is a deliberate choice when needing non-static `@BeforeAll` or special fixture setup costs, not a trick for isolating static state.

### 2.2. `@BeforeAll` Is Not Once per Scenario

`@BeforeAll` runs once before the class's tests per the JUnit lifecycle, which does not mean data initialized there automatically resets after each test.

```java
// Anti-pattern for stateful workflows:
private static UUID sharedOrderId;

@BeforeAll
static void createSharedOrder() {
    sharedOrderId = UUID.randomUUID();
}
```

If test A moves `sharedOrderId` to `PAID`, test B reading the same order no longer sees the `AWAITING_PAYMENT` baseline. `@BeforeAll` can be used for **immutable or intentionally shared** resources, but should not share one mutable aggregate as a fixture across independent scenarios.

## 3. Not Every `static` Is a Problem

Saying "never use static" is too extreme. What needs inspection is **mutability, ownership, and usage scope**.

| Declaration | Risk | Why |
| --- | --- | --- |
| `static final int MAX_RETRIES = 3;` | Usually low | Immutable primitive value. |
| `static final String TOPIC = "orders-test";` | Low for the constant; topic resource may still be shared | String reference and content are immutable, though the broker resource with that name has its own state. |
| `static final Duration TIMEOUT = Duration.ofSeconds(5);` | Low | `Duration` is immutable. |
| `static final List<String> STATES = List.of(...)` | Low if elements are also immutable | Unmodifiable list through standard APIs. |
| `static final ArrayList<Event> EVENTS = new ArrayList<>();` | High | Reference is fixed, but collection contents can mutate. |
| `static final AtomicInteger COUNT = new AtomicInteger();` | High | Object can be incremented/decremented despite the `final` reference. |
| `static final ConcurrentMap<UUID, Event> CACHE = ...` | High | Thread-safe does not mean test-scoped. |
| `static ThreadLocal<Context> CURRENT = ...` | High | Per-thread state survives across tasks using a thread pool. |
| `static final Clock FIXED_CLOCK = Clock.fixed(...)` | Usually low | Fixed/immutable clock, provided it uses a single non-mutated config. |
| `static final Testcontainer CONTAINER = ...` | Design-dependent | Container intentionally shared; **data inside the container** still needs reset/isolation. |

**`final` only prevents reassigning the reference; it does not freeze the referenced object.**

```java
static final List<String> IDS = new ArrayList<>();

IDS.add("CAPTURE-001"); // Still mutates the List contents.
```

Similarly, using `ConcurrentHashMap` to avoid data races on the Map structure does not fix **test A's old data being visible to test B**.

## 4. Hidden Sources of Static State in a Modulith Application

Not every state leak is named `cache`. Sources to audit include:

| Source | Example | Possible Distortion |
| --- | --- | --- |
| Static collection | `PROCESSED_EVENT_IDS`, `RECORDED_EVENTS` | Tests skip events or count old events too. |
| Static counter | `AtomicLong SEQUENCE`, `AtomicInteger CALLS` | Call-count assertions depend on test order. |
| Static random generator | Shared `Random(42)` | Generated input sequence shifts across methods/parallel runs. |
| Static mutable clock | `AdjustableClock.INSTANCE` | Another test observes mutated fake time. |
| Static test fixture ID | `sharedOrderId`, `sharedTransactionId` | Key collisions, false positives when waiting for state. |
| Static mock/stub | `static Mockito.mock(...)`, unclosed scoped static mock | Stubbing/call history or method interception leaks into another scenario. |
| Static `ThreadLocal` | `CURRENT_TENANT`, `MDC`, `SecurityContextHolder` strategy | Async worker processes with wrong tenant/correlation. |
| Static application registry | Listener sets, callbacks, hooks, custom global singletons | Callbacks fire repeatedly or retain references to stale contexts. |
| Static memoization | Cached results keyed only on nothing or old profile/time | New context receives cached values from old config. |
| External libraries | Global registries, metrics holders, or SDK singletons | Context changes while client/global state stays stale. |

Some Spring infrastructure has library-managed static factories/caches; do not clear those arbitrarily. This lesson focuses on **mutable global state owned or redesignable by application or test code**. For third-party registries, use the library's documented lifecycle API rather than mutating private fields via reflection.

## 5. Especially Dangerous Anti-Pattern: Static Idempotency Cache in a Listener

Suppose the `orders` module receives `PaymentCaptured` from `payments`:

```java
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;

import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

@Component
class UnsafePaymentCapturedListener {

    private static final Set<String> PROCESSED =
            ConcurrentHashMap.newKeySet();

    private final OrderRepository orders;

    UnsafePaymentCapturedListener(OrderRepository orders) {
        this.orders = orders;
    }

    @EventListener
    @Transactional
    public void on(PaymentCaptured event) {
        if (!PROCESSED.add(event.transactionId())) {
            return;
        }

        Order order = orders.findById(event.orderId())
                .orElseThrow();
        order.markPaid(event.transactionId(), event.amount());
        // Commit can occur after the static set has already been updated.
    }
}
```

`PaymentCaptured`, `OrderRepository`, and `Order.markPaid(...)` are **illustrative** domain implementations. This snippet is presented as an **anti-pattern**, not a solution.

There are at least four flaws:

1. **Test leakage:** a later test reusing the transaction ID is skipped even if the context or database was reset.
2. **Not transaction-safe:** adding the ID to the static set happens **before commit**. If the DB transaction rolls back, the set keeps the ID and retries are falsely treated as duplicates.
3. **Not durable:** process restarts wipe the set, so events can be reprocessed without idempotency proof.
4. **Inconsistent across instances:** each JVM/pod holds its own set; two different instances can process the same event.

Simply switching `Set` to `ConcurrentHashMap` or adding `synchronized` leaves the other 3 flaws unresolved.

### 5.1. Better Design: Idempotency Tied to Durable Storage

If the business requirement is "a capture transaction must be applied only once," store an **idempotency key** in the owning module's database, backed by unique constraints and a valid transaction:

```text
UNIQUE(transaction_id)
or UNIQUE(consumer_name, event_id)

Event-handling transaction:
  - record/check idempotency key in the database;
  - update state and required business side effects;
  - commit or roll back together.
```

A proper implementation protocol depends on the DB, concurrent delivery, and failures:

- Unique constraints let the DB arbitrate two concurrent workers with the same key.
- Transactions ensure "processed" is never recorded if business writes roll back.
- Domain transitions must reject invalid updates and handle duplicates per contract.
- Retries also need completion checkpoints in the listener/broker/publication registry.
- If business side effects reach external systems, a single DB transaction does not create atomicity across brokers/APIs; an outbox, inbox/idempotent consumer, or other coordination may be needed.

**Never turn a static cache into the business source of truth.** Caching may exist as a performance optimization, but requires independent durable correctness and lifecycle-aware invalidation.

### 5.2. The Event Publication Registry Must Not Be Replaced by a Static List Either

Spring Modulith provides the Event Publication Registry to track publications to eligible listeners per provider/configuration. A static `List<Event>` in a test **does not** prove durable publications were recorded/completed or can be resubmitted after a restart.

Distinguish clearly:

- `PublishedEvents`: observes events published within a test context.
- Registry: tracks publication/target lifecycles via Spring Modulith and its configured provider.
- Public query API: observes committed business state.
- Custom static list: test-owned in-memory state, easily leaked if unisolated.

Never substitute one of these four sources as proof for the other three.

## 6. Static Event Recorders Cause False Positives

A recorder commonly added to tests to count events:

```java
// Anti-pattern: shared across all test methods in the same class loader.
public final class EventTestRecorder {

    public static final List<Object> EVENTS =
            new CopyOnWriteArrayList<>();

    private EventTestRecorder() {}

    public static void record(Object event) {
        EVENTS.add(event);
    }
}
```

Even `CopyOnWriteArrayList` solves only certain concurrent-access issues. If test A records an `OrderPaid` and test B asserts `EVENTS.stream().anyMatch(e -> e instanceof OrderPaid)`, B can pass even if B's logic never emitted an event.

Error-prone checks:

```java
assertThat(EventTestRecorder.EVENTS).isNotEmpty();
assertThat(EventTestRecorder.EVENTS).anyMatch(
        event -> event instanceof OrderPaid);
```

A better approach is using Spring Modulith's event capture feature when testing publication contracts, or an **instance-scoped recorder reset after work completes**, always filtering by the scenario's `eventId`/`orderId`.

### 6.1. `PublishedEvents` for Producer Contracts

Producer test example (snippet; variables/services provided by application fixtures):

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class PaymentPublicationTests {

    @Test
    void publishesEventForCurrentOrder(PublishedEvents events) {
        UUID orderId = fixture.newOrderAndCommit();

        paymentService.capture(orderId, "CAPTURE-" + orderId);

        assertThat(events.ofType(PaymentCaptured.class)
                .matching(PaymentCaptured::orderId, orderId))
                .isNotEmpty();
    }
}
```

`fixture`, `paymentService`, and `PaymentCaptured` are **hypothetical** components that must be declared/injected in a real test. The test verifies publication for **the specific order** within test scope; it does not prove consumer listeners committed or the registry marked completion.

For a publisher that completes asynchronously after the method returns, use waiting mechanisms suited to your Spring Modulith version rather than asserting immediately with unguaranteed timing.

## 7. Reproducing Each Scenario with Local Data, Not Static Fixtures

Suppose the `orders` module needs to react to `PaymentCaptured`; we have the public contract:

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
// File: com/example/shop/orders/OrderPaymentView.java
package com.example.shop.orders;

import java.math.BigDecimal;
import java.util.UUID;

public record OrderPaymentView(
        UUID orderId,
        OrderStatus status,
        UUID lastProcessedEventId,
        String transactionId,
        BigDecimal capturedAmount) {

    public boolean matchesCapture(
            UUID expectedEventId,
            String expectedTransactionId,
            BigDecimal expectedAmount) {

        return status == OrderStatus.PAID
                && expectedEventId.equals(lastProcessedEventId)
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
    Optional<OrderPaymentView> paymentOf(UUID orderId);
}
```

Each `public` type above lives in its own Java file. These APIs belong to the **example application**, not classes automatically generated by Spring Modulith.

The test-support fixture creates a dedicated aggregate:

```java
// File: test-support OrderFixture.java (illustrative)
import java.math.BigDecimal;
import java.util.UUID;

public interface OrderFixture {
    UUID awaitingPaymentAndCommit(BigDecimal amount);
}
```

The `AndCommit` name is accurate only if the implementation **genuinely finishes the write transaction** before returning. For async/after-commit listeners, `saveAndFlush(...)` inside an uncommitted transaction is insufficient. The fixture can use `TransactionTemplate` or a proxied transactional bean that ends its transaction before the stimulus.

### 7.1. Module Test Without Holding IDs in Static Fields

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
class PaymentScenarioIsolationTests {

    @Autowired OrderFixture fixture;
    @Autowired OrderQueries orders;

    @Test
    void processesPaymentForFreshOrder(Scenario scenario) {
        BigDecimal amount = new BigDecimal("125000.00");

        // Each invocation gets its own aggregate and logical event.
        UUID orderId = fixture.awaitingPaymentAndCommit(amount);
        UUID eventId = UUID.randomUUID();
        String transactionId = "TX-" + eventId;

        // Baseline must be valid before triggering the event.
        OrderPaymentView before = orders.paymentOf(orderId)
                .orElseThrow();
        assertThat(before.status())
                .isEqualTo(OrderStatus.AWAITING_PAYMENT);
        assertThat(before.transactionId()).isNull();

        scenario.publish(new PaymentCaptured(
                        eventId, orderId, transactionId, amount))
                .andWaitAtMost(Duration.ofSeconds(8))
                .forStateChange(
                        () -> orders.paymentOf(orderId),
                        state -> state.filter(v ->
                                v.matchesCapture(
                                        eventId, transactionId, amount))
                                .isPresent())
                .andVerify(state -> {
                    OrderPaymentView paid = state.orElseThrow();
                    assertThat(paid.orderId()).isEqualTo(orderId);
                    assertThat(paid.status()).isEqualTo(OrderStatus.PAID);
                    assertThat(paid.transactionId())
                            .isEqualTo(transactionId);
                    assertThat(paid.capturedAmount())
                            .isEqualByComparingTo(amount);
                });
    }
}
```

The example is a **test skeleton**: to run it, the project must include the `PaymentCaptured` listener, fixture bean, repository/query adapter, and transaction infrastructure within `@ApplicationModuleTest` scope. You do not necessarily bootstrap the real producer module when the test only verifies the consumer's reaction to an event contract.

This test puts up several guardrails against false positives:

1. `orderId` and `eventId` are **fresh local variables**, not a shared static ID.
2. The fixture committed starting data; the test confirms the `AWAITING_PAYMENT` baseline.
3. The event references the scenario's exact order and transaction.
4. The supplier reads state through the public query API on every poll.
5. The predicate requires `PAID` **plus matching event/transaction/amount**, not just `Optional.isPresent()`.
6. `andVerify(...)` makes explicit business assertions.
7. A finite timeout prevents CI hangs if the handler fails to run or rolls back.

**Important:** this prevents static leakage in **test code**, yet if the production listener still uses the static dedup cache from Section 5, the bug remains. When production static state can alter behavior, fix the production design rather than merely generating more UUIDs.

### 7.2. Do Not Confuse Distinct IDs with Isolation of All Resources

Two scenarios using different `orderId` values can still contend for the same SKU, account, quota, or Kafka consumer group. Static leakage is one isolation dimension; DBs, caches, executors, brokers, and the Event Publication Registry each require their own management.

When a test intentionally publishes **the same logical event twice** to verify idempotency, both emissions **within that same scenario** must keep the exact same event ID / transaction key. Across independent scenarios, IDs should differ.

## 8. Using Object or Bean State Instead of Static When Appropriate

A pure Java class can hold state inside its **instance**:

```java
import java.util.ArrayList;
import java.util.List;

final class PaymentEventRecorder {

    private final List<PaymentCaptured> events = new ArrayList<>();

    void record(PaymentCaptured event) {
        events.add(event);
    }

    List<PaymentCaptured> events() {
        return List.copyOf(events);
    }
}
```

A unit test instantiates a fresh recorder per method:

```java
@Test
void recordsOnlyTheCurrentScenario() {
    PaymentEventRecorder recorder = new PaymentEventRecorder();
    UUID orderId = UUID.randomUUID();

    recorder.record(new PaymentCaptured(
            UUID.randomUUID(), orderId,
            "TX-" + orderId, new BigDecimal("100.00")));

    assertThat(recorder.events()).hasSize(1);
}
```

This isolates well **when the recorder is genuinely created fresh** per test. However, if `PaymentEventRecorder` becomes a singleton bean in a reused Spring context, it turns back into shared mutable state even without `static`.

This distinction is essential:

- **Removing `static`** eliminates one source of class-loader-wide global state.
- **Test-instance scope / fixture scope** is what ensures test data is not reused.
- **Spring singletons** can still leak state across tests that reuse a context.
- **Immutable objects** and side-effect-free reads are generally safer to share.

### 8.1. Test-Only Fakes in the Spring Context

A test double can use a `ConcurrentMap<UUID, Event>` as an **instance field** to collect events by scenario ID:

```java
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

final class RecordingPaymentPort implements PaymentNotificationPort {

    private final ConcurrentMap<UUID, PaymentCaptured> received =
            new ConcurrentHashMap<>();

    @Override
    public void notifyCapture(PaymentCaptured event) {
        received.put(event.eventId(), event);
    }

    PaymentCaptured recorded(UUID eventId) {
        return received.get(eventId);
    }

    void forget(UUID eventId) {
        received.remove(eventId);
    }
}
```

`PaymentNotificationPort` is a **hypothetical application port**. This fake avoids `static`, and lookups filter by event ID. Even so, if the fake is a singleton test bean, entries from earlier tests **can still remain** until cleaned up or the context is destroyed; never read total entry count to infer a new event was processed.

If an async listener writes into the fake, wait for the **right completion signal** before asserting and cleaning up. `ConcurrentMap` does not guarantee the producer finished or other side effects have ceased.

## 9. Resetting Static State: Only a Controlled Temporary Workaround

In legacy tests, global static state sometimes cannot be refactored immediately. Resetting may be needed short-term to reduce pollution:

```java
// Internal test-support for legacy code, only when concurrency is controlled.
final class LegacyRecorder {

    static final List<String> EVENTS = new ArrayList<>();

    static void reset() {
        EVENTS.clear();
    }
}
```

And in the test:

```java
@BeforeEach
void prepare() {
    LegacyRecorder.reset();
}

@AfterEach
void cleanup() {
    LegacyRecorder.reset();
}
```

**Do not treat this as a default solution.** Problems include:

1. If test A and test B run in parallel, A may clear data B is inspecting.
2. If an async task from A keeps running after `@AfterEach`, it can write back into static state after the reset.
3. Resetting does not roll back side effects already committed to a DB/broker.
4. A static map holding callback/listener references can cause memory leaks even when tests "pass."
5. If production uses a static cache as business logic, resetting in tests can **mask real bugs** across lifecycles, crash/restarts, and multiple JVMs.

Resetting is acceptable only when all of these hold: the state is test-only, no workers are still using it, affected tests run sequentially or in isolated processes, and there is a plan to replace it with scoped fixtures/recorders.

### 9.1. Reset Before or After the Test?

- Resetting **before the test** establishes a baseline for the current test, yet can break still-running work from another test.
- Resetting **after the test** limits leftover data, yet may happen before an asynchronous callback finishes.
- Resetting both before and after **does not** fix a race between test methods running in parallel.

To reset safely, you must first know no tasks can still read/write that state, own the resource, and have no other tests sharing it. In many cases, **instantiating a fresh instance** is simpler than trying to synchronize a global reset.

## 10. `@DirtiesContext` Does Not Reset Static Fields

The Spring TestContext cache can reuse application contexts across test classes with equivalent configuration. `@DirtiesContext` marks a context as no longer safe to reuse, yet its scope is the **Spring application context**.

Example:

```java
@ApplicationModuleTest
@DirtiesContext(
        classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class ContextResetTests {
    // Spring context is evicted from the cache after the class.
}
```

Even after this annotation:

```java
final class GlobalCache {
    static final Map<String, String> VALUES =
            new ConcurrentHashMap<>();
}
```

`GlobalCache.VALUES` **is not automatically cleared**, because the class can remain loaded in the same JVM/class loader.

| Measure | Resets Bean Instances? | Resets Static Fields? | Resets DB/Broker? |
| --- | --- | --- | --- |
| New test object (JUnit `PER_METHOD`) | Does not reset Spring singletons | No | No |
| `@DirtiesContext` | Recreates context/beans when needed | No | No |
| Explicit static reset | No | Only the fields/structures explicitly reset | No |
| Separate JVM/fork per test | Beans/classes created in new JVM | Yes, per new process/class loader | No if sharing an external resource |
| Fresh DB schema/container | Does not reset beans/statics | No | Isolates DB for the new scope; broker depends on design |
| Distinct fixture IDs + cleanup | Does not reset whole beans | No | Separates/cleans related data by scope |

**Forking a separate JVM** can isolate hard-to-fix legacy tests, though it is costlier and risks masking production bugs. It does not replace proper application design, especially when production runs multiple instances or replays events.

### 10.1. Testcontainers Static Fields: An Exception to Understand Clearly

Many Testcontainers guides use:

```java
@Container
static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");
```

Here `static` can be **intentional container lifecycle management scoped to the test class**, not a default anti-pattern. Still, a shared PostgreSQL container holds **mutable internal data**; two methods can still see each other's rows.

If the Spring TestContext cache reuses a DataSource pointing to a container stopped after class A, test B can hit connection errors. Coordinate container, context, and fixture data lifecycles. Do not "fix" it by arbitrarily clearing a static container field while a context still uses it.

## 11. Static `ThreadLocal`: A Subtle Leak in Async Tests

`ThreadLocal` lets each thread hold its own value, yet threads in an executor pool **are reused**. Therefore, a `static final ThreadLocal<String> CURRENT_TENANT` is not "one scope per task."

Anti-pattern:

```java
final class TenantContext {

    static final ThreadLocal<String> CURRENT = new ThreadLocal<>();
}
```

In a worker:

```java
TenantContext.CURRENT.set("tenant-A");
processEvent(event);
// Forgot remove(): the next task on the same worker sees tenant-A.
```

The consequences can be severe: tenant B's event is processed with tenant A's metadata. Tests running alone may pass, whereas a test after the executor reuses the same thread fails—or worse, passes falsely.

If `ThreadLocal` must be used, always clean up in `finally` on **the exact thread that set it**:

```java
String previous = TenantContext.CURRENT.get();

try {
    TenantContext.CURRENT.set(tenantId);
    processEvent(event);
} finally {
    if (previous == null) {
        TenantContext.CURRENT.remove();
    } else {
        TenantContext.CURRENT.set(previous);
    }
}
```

This is an illustrative pattern. Depending on context semantics, you may need proper restoration across nested scopes. For `MDC`, `SecurityContextHolder`, or tracing contexts, use the scope/clear/restore APIs recommended by those libraries. Never set context on the test thread assuming async threads automatically inherit the same `ThreadLocal`.

### 11.1. Better: Pass Correlation via the Event

An event record with explicit `eventId`, `orderId`, and `transactionId` lets consumers handle the right data without relying on static context:

```java
PaymentCaptured event = new PaymentCaptured(
        eventId, orderId, transactionId, amount);
```

If a tenant ID is required for business logic, include it in a **privacy/security-appropriate event contract** and validate ownership in the consumer; do not blindly trust headers sent by untrusted clients. Log/trace-only metadata can travel via standard context propagation, provided lifecycles are configured and cleaned up properly.

## 12. Static Mocks and Test Doubles: Must Close in the Right Scope

A static mock intercepts calls to static methods. If its configuration outlives a test, another test can receive unintended stubbed behavior.

Example with Mockito static mocking (if your project's version/dependencies support it):

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;
import org.mockito.Mockito;

@Test
void mockStaticOnlyInsideExplicitScope() {
    try (MockedStatic<LegacyClock> mocked =
            Mockito.mockStatic(LegacyClock.class)) {

        mocked.when(LegacyClock::nowEpochMillis)
                .thenReturn(123456789L);

        assertThat(LegacyClock.nowEpochMillis())
                .isEqualTo(123456789L);
    } // MockedStatic is closed right here.
}
```

`LegacyClock` is an illustrative class; the example requires a class with an appropriate static method and Mockito dependencies. Mockito static mocking is thread-scoped in many cases; it **does not** guarantee a stub on the test thread automatically applies to listeners on worker threads. Do not use static mocking to control time across async boundaries.

For refactorable code, it is far better to inject `Clock`, `IdGenerator`, or a port instead of depending directly on static utilities.

### 12.1. Do Not Use Static Mocks to Verify Listener Side Effects

To verify a listener sends a notification, inject a test interface/adapter in the Spring context or use a broker integration test. Static mocking a global publisher tightly couples tests to implementation details and is hard to control across threads/transactions.

## 13. Random Generators, Clocks, and IDs Can Also Leak via Static

Several static variables disguised as "test conveniences":

```java
static final Random RANDOM = new Random(42);
static final AtomicLong IDS = new AtomicLong();
static final AdjustableClock CLOCK = new AdjustableClock(...);
```

all contain **mutable state**. They cause different failures:

| Static Helper | Symptom | Better Design |
| --- | --- | --- |
| Shared `Random(42)` | Reordering tests changes inputs. | Create a fresh PRNG per scenario, log seed to reproduce. |
| `AtomicLong` ID generator | Test expects ID = 1, gets 14. | Dedicated generator instance; integration tests use fresh UUIDs/DB IDs per contract. |
| Mutable clock singleton | Test B sees A's time. | Immutable clock per test, or separate test context with safe reset points. |
| Static cached profile | Context B reads flags cached by A. | Bind config per Spring context/bean instance. |
| Static aggregator | Events from previous scenarios persist. | Scoped recorder, query by event ID, clean up after completion. |

Distinguish **determinism** from **isolation**: a fixed seed dedicated to each test reproduces inputs; a single shared static `Random` with a fixed seed does not. Similarly, two integration tests sharing one fixed ID on the same database still collide, even though the ID value is completely deterministic.

### 13.1. Do Not Use a Fixed Timestamp as a Unique ID

If code derives IDs from a clock:

```java
String orderId = "ORDER-" + clock.instant().toEpochMilli();
```

two scenarios using `Clock.fixed(...)` produce the same ID. Even with a live clock, two calls can fall in the same millisecond.

Use an ID generator with an appropriate uniqueness contract. In integration tests sharing a DB, a fresh `UUID.randomUUID()` per scenario is usually simple and effective. Log the ID on failure and use it consistently across fixtures, events, and assertions.

### 13.2. Do Not Put Fake Static ID Generators in Production Just to Make Tests Easy

If production requires durable unique IDs, let the database, UUIDs, or an appropriate distributed ID mechanism handle it. A static `AtomicLong` running inside a single JVM cannot guarantee uniqueness across restarts or multiple instances.

## 14. Committed Data and In-Flight Events: Static Reset Is Not Enough

An event-driven module test often spans multiple lifecycles:

```mermaid
sequenceDiagram
    participant Test as Test A
    participant Static as Static recorder/cache
    participant Publisher as Spring event publisher
    participant Listener as Async listener
    participant DB as Database
    participant Next as Test B

    Test->>Publisher: Publish event E-A
    Publisher-->>Listener: Schedule/dispatch async
    Test->>Static: clear()
    Test-->>Next: A finishes
    Next->>Static: Initialize state for B
    Listener->>DB: COMMIT for event E-A
    Listener->>Static: Record result of E-A
    Next->>Static: Reads A's data!
```

Even when test A calls reset in `@AfterEach`, listener A can still write into static state afterward. This creates races that are particularly hard to reproduce because they depend on scheduling.

A test performing cleanup must:

1. Identify **which tasks** can write to the recorder/cache.
2. Ensure they have passed an **appropriate completion point**, not just a single mutated state field.
3. Stop new stimuli during the cleanup phase.
4. Reset or discard state at the right scope (prefer discarding separate fixture instances).
5. Never delete database/broker state while workers are still accessing it.
6. On timeout, preserve the isolated environment or stop/synchronize workers per lifecycle; never arbitrarily clear global state of other tests.

**Never use a fixed `Thread.sleep(...)`** as proof that tasks finished. With Spring Modulith, `Scenario.andWaitForStateChange(...)` awaits business state; if there are side effects beyond that state, require an independent completion/ack signal.

## 15. JUnit Parallel Tests Expose Static Leaks Faster

JUnit Jupiter can run tests in parallel per configuration. Mutable static state carries two risk categories:

- **Ordering:** whichever test runs first alters the inputs of another test.
- **Concurrency:** test A clears a static collection while B is writing or asserting; races make outcomes unstable.

Not even a `ConcurrentHashMap` stops **test A from accidentally deleting test B's data**.

### 15.1. `@ResourceLock` for Legacy State That Must Be Shared

JUnit Jupiter provides `@ResourceLock` to declare logical resources that tests must not access concurrently under the engine's parallel scheduler:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.ResourceAccessMode;
import org.junit.jupiter.api.parallel.ResourceLock;

@ResourceLock(
        value = "legacy-global-payment-recorder",
        mode = ResourceAccessMode.READ_WRITE)
class LegacyRecorderCompatibilityTests {

    @Test
    void isolatedAccessWithinJupiterScheduling() {
        // Uses legacy recorder under a shared resource lock.
    }
}
```

This is a **risk-mitigation measure**, not a design fix. Every other test touching the recorder must honor **the exact same resource lock name**; JUnit's lock does not govern background tasks spawned on executors after a test finishes, nor does it coordinate across separate JVMs or CI jobs.

### 15.2. `@Isolated` or Sequential Execution When Truly Necessary

JUnit Jupiter provides isolation/parallel controls such as `@Isolated` at the test class level or `@Execution(SAME_THREAD)` per engine/version semantics. These prevent concurrent execution for a group of tests within an engine; they **do not reset static data** and do not stop async workers automatically.

For unrefactorable legacy code, you can split tests into a dedicated JVM fork and run sequentially. Treat this as a **documented exception**, not a way to polish the suite while ignoring static-state bugs in production.

### 15.3. Running One Test in Isolation Is a Key Diagnostic Probe

A classic failure signature:

```text
Run one test method: PASS
Run class: FAIL
Run full suite: random FAIL
Reverse order: may change which method fails
Parallel CI: failure frequency rises
```

This is a strong indicator of state leakage or shared resources, though not conclusive proof that static state is the culprit: databases, Spring singletons, brokers, registries, and system properties can produce the exact same symptoms. Classify the state source before fixing.

## 16. Other Global State: System Properties, Locale, and Security

Some values do not live in application `static` fields yet still constitute **global JVM state**:

- `System.setProperty(...)` alters Java system properties.
- `TimeZone.setDefault(...)` or `Locale.setDefault(...)` alters shared defaults.
- `SecurityContextHolder` has strategies and thread-bound state needing Spring Security cleanup.
- SDK clients may hold global singleton registries or static caches.
- Global MDC/tracing contexts can linger on worker threads.

A test changing a system property and restoring it in `finally` still leaves a **time window** where other tests observe the temporary value. Replace it with `@TestPropertySource`, `@ActiveProfiles`, or `@DynamicPropertySource` when configuring a Spring context; when genuinely forced to test legacy Java global APIs, use process isolation or intentional serialization.

Nor should you use reflection to mutate `System.getenv(...)` in the JVM to fake environment variables. For code reading real env vars, pass them when launching the test process; for business logic, inject a config adapter and supply a fake.

**Isolating static state and isolating process-global configuration follow the same ownership/lifecycle principle, though they require different tools depending on the source.**

## 17. Testing Module Boundaries Remains Essential

Suppose `orders` receives an event contract from `payments.events`. To keep APIs explicit:

```java
// File: com/example/shop/payments/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.payments.events;
```

```java
// File: com/example/shop/orders/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "payments::events")
package com.example.shop.orders;
```

Module and named interface names must match your real structure. `orders` tests should use `OrderQueries` to read consumer-visible state, rather than importing `payments.internal.*` or another module's repository.

Architecture verification:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void dependenciesRespectBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ShopApplication` is an illustrative Spring Boot application class. `ApplicationModules.verify()` catches invalid dependencies; **it does not catch every mutable static field or race**, so pair it with behavioral tests and isolation checks.

Never create a static bridge to "cross boundaries" (e.g., `GlobalContext.getBean(OrderRepository.class)`) just because a test cannot inject another module's repository. That both couples logic to global state and masks invalid module architecture. Define public ports/APIs or use the right integration test scope instead.

## 18. Workflow for Hunting Down Static Leaks

When a test fails only in the full suite:

**Step 1 — Reproduce by order.** Run the suspected test alone, run pairs A→B and B→A, then run the full suite. Never reorder tests just to hide a bug.

**Step 2 — Check the baseline.** Does the test generate fresh IDs/transaction keys, commit fixtures, and verify state is unprocessed prior to the stimulus?

**Step 3 — Audit test/support state.** Look for `static List/Map/Set`, counters, randoms, mutable clocks, shared IDs, fake recorders, static mocks, `ThreadLocal`, and global system property mutations.

**Step 4 — Audit production code.** Do any custom listeners, caches, dedup structures, or registries use mutable static state? Are side effects written before commit or non-transactionally?

**Step 5 — Inspect the Spring context cache.** Are test-double/singleton beans reused? Does static data live outside the context so `@DirtiesContext` has no effect?

**Step 6 — Inspect async work.** Which tasks keep running after the test? Does the `PAID` predicate succeed before other side effects finish? Does cleanup race with workers?

**Step 7 — Inspect DB/brokers/registries.** Are committed rows, pending publications, consumer offsets, or topics/queues left over from an earlier test?

**Step 8 — Fix by ownership.** Prefer instance-scoped state, distinct event IDs, transactional/DB idempotency, and lifecycle-aware cleanup. Use locks/forks only temporarily when refactoring is not yet feasible.

**Step 9 — Re-verify.** Run standalone, in reversed order, in the full suite, and in parallel per policy. Log seeds, event IDs, order IDs, and last observed state on failure.

### 18.1. Diagnostic Table

| Symptom | Suspect Source | Action |
| --- | --- | --- |
| Test B sees A's events | Static recorder or singleton recorder | Filter by ID, instance-scope, synchronize async completion |
| Listener skips new events | Static `PROCESSED_IDS` or reused idempotency key | Remove static dedup, use DB idempotency; scope IDs properly |
| `@DirtiesContext` fails to fix it | Static fields survive; DB/broker still holds state | Audit classloader/global resources |
| Fails only under parallel runs | Static clear/append race, shared pool/DB | Remove global state or add appropriate locks/isolation |
| Test expects counter = 1, gets 7 | Unreset static `AtomicInteger` | Instance-scoped counter per scenario |
| Random unit test not reproducible | Static RNG called by multiple tests | Per-test generator with logged seed |
| Clock in test B drifts | Mutable static clock or global timezone | Immutable/test-specific clock; avoid global mutation |
| `ThreadLocal` returns old tenant | Reused worker thread missing `remove()` | Clean up in `finally`, explicit context propagation |
| Static mock breaks other tests | Unclosed mock scope or thread sensitivity | `try-with-resources`, inject dependencies |
| Test times out only in CI | Uncommitted listener, static dedup, or stale JPA reader | Trace event → commit → query, inspect predicate |
| Duplicate event creates two receipts | Non-durable static dedup or multiple JVMs | DB unique constraints/transactions/idempotency |
| Different contexts still share pollution | DB, broker, registry, or classloader-wide statics | Isolate the right resource tier |

## 19. CI Quality Gate: Blocking State Leaks Before Merge

A quality gate for `SPRING_MODULITH_VERIFICATION_TESTING` should include these layers:

1. **Architecture verification:** `ApplicationModules.of(...).verify()` to block module-boundary violations.
2. **Unit/domain tests:** logic instantiated freshly with fake dependencies and local IDs; no reliance on global recorders.
3. **Producer event tests:** use `PublishedEvents` or test ports to verify events belonging to the right scenario.
4. **Consumer module tests:** `@ApplicationModuleTest` + `Scenario` waiting on state and invariants via public APIs, with explicitly committed fixtures.
5. **Static leak checks:** review mutable static fields in test/production event handlers, caches, and helpers; require strict ownership/reset if exceptions exist.
6. **Async/transaction tests:** verify cleanup after handler completion, replay/idempotency, and rollback behavior.
7. **Isolation checks:** run tests standalone, in varied orders, and across the full suite; verify parallelism on supported groups.
8. **Infrastructure tests:** databases, Event Publication Registry, Testcontainers, or brokers when durability/real transport is under test.
9. **Failure reporting:** timeouts, duplicate events, stale state, invalid dependencies, or leaked state fail CI; log correlation IDs for investigation.

Illustrative Gradle command for a project with configured test tasks:

```bash
./gradlew test
```

If integration tests live in a separate task, CI must run that task too. This lesson does not execute Gradle and does not assume `test` automatically runs every suite. Never turn on unconditional retries just to mask tests suffering from static leakage.

### 19.1. Review Checklist

- [ ] Are there no mutable static fields holding business data across independent scenarios?
- [ ] Is `static final` restricted to constants/immutable objects or intentional lifecycles?
- [ ] Do event listeners avoid using static caches as an idempotency source of truth?
- [ ] Do unit tests instantiate fresh recorders/generators/clocks whenever mutable state exists?
- [ ] Do singleton test-double beans have isolation/reset plans keyed by event ID and completion?
- [ ] Is `@BeforeAll` never used to seed a single mutable aggregate shared across the whole class?
- [ ] Do tests verify baselines before the stimulus and use distinct IDs?
- [ ] Do fixtures commit before async listeners run when needed?
- [ ] Are `Scenario` suppliers read-only without side effects?
- [ ] Are `ThreadLocal`, MDC, and static mocks cleaned up in the right scope?
- [ ] Is `@DirtiesContext` never mistaken for a static reset?
- [ ] Can tests run standalone, in the full suite, and in parallel according to real resources?
- [ ] Do architecture tests still block dependencies on other modules' `internal` packages?

## 20. Hands-on Exercises

**Exercise A — `static final` is not immutable:** Create a `static final ArrayList<String>`, have test A add an element, and have test B assert the list is empty. Run A→B and B→A. Refactor to a fresh local list inside each test.

**Exercise B — Static counters:** Use a `static AtomicInteger` to count events across two scenarios. Explain why thread-safety does not solve isolation; replace it with an instance counter or a correlation-ID-keyed test recorder.

**Exercise C — Idempotency bug:** Implement an experimental listener using a static `PROCESSED_IDS` set. Make the handler fail/roll back after adding the ID; replay the event. Observe the event being wrongly skipped. Move idempotency to an appropriate durable/transactional mechanism.

**Exercise D — Module test with `Scenario`:** Create a fresh committed order fixture, emit `PaymentCaptured` with a distinct event ID, and await `PAID` via `OrderQueries`. Add assertions for transaction/amount. Never declare a static `orderId`.

**Exercise E — Recorders vs. `PublishedEvents`:** Compare a custom `static List<Object>` against checking events by ID via `PublishedEvents`. Run two tests in reversed order; analyze scope differences and the boundaries of event-publication tests.

**Exercise F — Spring context reset:** Write a test using a static cache and `@DirtiesContext(AFTER_CLASS)`. Observe that the cache retains state even though beans/context are rebuilt; fix it by removing `static` or scoping state per instance.

**Exercise G — `ThreadLocal` on executors:** Run two tasks on the same small thread pool. Have the first set a tenant without removing it; have the second observe the stale value. Add `try/finally` cleanup and design proper context propagation.

**Exercise H — Static mocking:** With Mockito supporting `mockStatic(...)`, create a scoped static mock inside `try-with-resources`. Compare with leaving the scope unclosed; discuss why async workers do not automatically inherit the test thread's mock.

**Exercise I — Random/clock:** Create a `static Random(42)` or a static adjustable clock and run tests in different orders. Refactor to per-test instances/seeds and immutable clocks so results become reproducible.

**Exercise J — Parallelism and legacy locks:** Run a group of tests with a static recorder under JUnit parallel execution. Apply `@ResourceLock` as a temporary measure; then refactor away the shared recorder and verify the lock is no longer needed.

**Exercise K — Testcontainers and static lifecycles:** Use a class-level static PostgreSQL container while generating fresh IDs in each test method. Prove that a static container does not equate to static business data, and that the context cache must match the container lifecycle.

**Exercise L — Architecture gate:** Keep `payments.events` as a named interface; intentionally import `payments.internal` from `orders` on a learning branch, run `ApplicationModules.verify()` to confirm boundary enforcement, then revert.

**Completion criteria:** Learners accurately identify static lifetimes, eliminate mutable global test state, handle legacy/async cases properly, design dedicated fixtures and event IDs, distinguish context resets from static/DB resets, and verify Modulith structure alongside behavior in CI.

## 21. Summary and References

**Static state leaking between tests is usually a lifecycle bug, not a single bad assertion.** A Spring `ApplicationContext` can be rebuilt, JUnit can instantiate fresh test objects, and a database can roll back, yet a mutable static field on a class stays alive in the JVM/class loader and can keep affecting other scenarios.

The durable fix is **never using mutable static state as a business data source or test oracle**. Scope recorders, fixtures, clocks, and random generators properly, generate distinct event/aggregate IDs, wait for async work to complete before cleanup, and build idempotency on durable storage and proper transactions. Use `@DirtiesContext` or JUnit resource locks as scoped tools, not substitutes for that design.

Combining `@ApplicationModuleTest`, `Scenario`, and `ApplicationModules.verify()` verifies **cross-event behavior, scenario independence, and architectural boundaries**. CI quality gates must catch ordering or parallel failures rather than testing only one method in isolation.

References:

- [JUnit 5 User Guide — Test Instance Lifecycle](https://junit.org/junit5/docs/current/user-guide/#writing-tests-test-instance-lifecycle): `PER_METHOD`, `PER_CLASS`, and test instance lifetimes.
- [JUnit 5 User Guide — Parallel Execution](https://junit.org/junit5/docs/current/user-guide/#writing-tests-parallel-execution): parallel mode, resource locks, and isolation.
- [Spring Framework — Context Caching](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/caching.html): lifecycle and reusability of Spring contexts.
- [Spring Framework — DirtiesContext](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-dirtiescontext.html): marking contexts dirty.
- [Spring Modulith — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest`, `PublishedEvents`, and `Scenario`.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): listeners and the Event Publication Registry.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): `ApplicationModules.verify()` and module boundaries.
- [Java SE — ThreadLocal](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/ThreadLocal.html): thread-bound state, `get/set/remove`.
- [Mockito — MockedStatic](https://javadoc.io/doc/org.mockito/mockito-core/latest/org/mockito/MockedStatic.html): managing scope/closing of static mocks.
- [Testcontainers for Java](https://java.testcontainers.org/): container lifecycles and shared data in integration tests.
