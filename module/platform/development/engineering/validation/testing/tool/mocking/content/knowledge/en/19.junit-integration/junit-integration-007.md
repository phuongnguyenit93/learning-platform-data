# Parallel Execution and Isolating Mocks per Test

## 1. Why Does a Test Pass Alone Yet Fail When Running the Full Suite?

In module **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING**, we practice using test doubles, Mockito, and JUnit Jupiter to isolate dependencies when testing Java. A notable failure mode is a test that always passes in isolation yet intermittently fails when run as part of the full suite or with parallel execution enabled:

- Test A stubs a gateway to return a result for order A, yet observes an invocation from order B.
- Test B reports `TooManyActualInvocations` or `Wanted but not invoked`, then passes on rerun.
- A list used as a fake repository still holds records from an earlier test.
- An async task keeps running after a test finishes and writes to a mock or file being used by another test.

These are typically **flaky tests** caused by shared state or missing synchronization. Mockito does not automatically make `static` variables, singletons, or shared resources thread-safe under parallel execution. Nor does JUnit automatically wait for async work unless test code provides a completion signal.

This lesson in the **JUnit Integration** chapter focuses on three principles:

1. **Every test owns its fixtures and mocks.** Never let two tests accidentally stub, reset, or verify the same mock.
2. **Parallelism is enabled intentionally.** Understand `@TestInstance`, `@Execution`, `junit-platform.properties`, and how to coordinate shared resources.
3. **Async code needs proper synchronization points.** Wait for tasks to finish before asserting or verifying; do not rely on `Thread.sleep` as a correctness guarantee.

After this lesson, you will know how to use `MockitoExtension`, create independent test data, avoid shared state, distinguish `verify` observability from real side effects, and design tests resilient to refactoring. Examples use **Java 17, JUnit Jupiter, and Mockito**; no real database, Spring context, or broker is required.

## 2. Two Symptoms with Similar Names but Different Causes

### Multiple `@Test` methods running concurrently

JUnit can schedule test methods across multiple worker threads. If two methods access `static PaymentGateway gateway` or a shared `HashMap`, execution can interleave. One test's stubs or invocation history affect the other.

### A single test running asynchronous code

Even when JUnit runs sequentially, the code under test may call `CompletableFuture.runAsync(...)` or submit tasks to an `Executor`. The service method can return **before** the task calls the mock. If the test verifies immediately, the outcome depends on scheduler timing.

~~~java
service.sendAsync(email);

// Risk: the task has not called receipts.send(...) yet.
verify(receipts).send(email);
~~~

These two failure classes require different remedies: **isolating fixtures across parallel tests** and **awaiting completion of async code**.

~~~mermaid
flowchart TD
    A["Flaky test"] --> B{"Source of concurrency?"}
    B -->|JUnit runs multiple tests| C["Separate mocks, fakes, and static/global state"]
    B -->|One test uses async| D["Await Future/CompletionStage or completion signal"]
    C --> E["ResourceLock when shared resource is unavoidable"]
    D --> F["Verify after task completes"]
    E --> G["Independent tests with contract-accurate assertions"]
    F --> G
~~~

A test with isolated fixtures can still verify async work too early. A purely synchronous test can still be polluted by a shared file, timezone, or global cache.

## 3. JUnit Jupiter Default: One Instance per Test

JUnit Jupiter uses `TestInstance.Lifecycle.PER_METHOD` by default, unless overridden by annotation or configuration. Under this lifecycle, `@Test` methods execute on **separate test class instances**.

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestInstance;

@TestInstance(TestInstance.Lifecycle.PER_METHOD)
class CounterLifecycleTest {
    private int counter = 0;

    @Test
    void first() {
        counter++;
        assertEquals(1, counter);
    }

    @Test
    void second() {
        counter++;
        assertEquals(1, counter);
    }
}
~~~

`@TestInstance(PER_METHOD)` is written explicitly here for teaching purposes, though it is optional if the project already uses the default. When each test starts, the new instance begins with `counter = 0`. The order in which the two tests run no longer affects the outcome.

**Limitation:** `PER_METHOD` isolates **instance fields**, not `static` fields, singletons, system properties, files at fixed paths, or shared databases. If a fake cache lives inside a singleton, all tests still see its state.

### `@BeforeEach` does not automatically make static resources isolated

`@BeforeEach` runs before each test method and is well suited for building the real service and fixtures. However, if `@BeforeEach` reassigns a class-level static mock, two methods running in parallel can still overwrite each other. Object ownership matters more than where an annotation sits.

## 4. `MockitoExtension` and Per-Test-Lifecycle `@Mock`s

In JUnit Jupiter, use `MockitoExtension` to integrate Mockito:

~~~java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock PaymentGateway gateway;
    @Mock ReceiptSender receipts;

    private CheckoutService service;

    @BeforeEach
    void setUp() {
        service = new CheckoutService(gateway, receipts);
    }
}
~~~

Under `PER_METHOD`, each test receives its own test instance and mock fields; the extension initializes mocks before `@BeforeEach` uses them. Thus, test A can stub `gateway` to return an approved payment while test B stubs `gateway` to return a declined payment without sharing invocation history.

### Do you need to reset inside `@BeforeEach`?

**No**, if tests already receive fresh mocks per lifecycle:

~~~java
@BeforeEach
void setUp() {
    // No need for reset(gateway, receipts).
    service = new CheckoutService(gateway, receipts);
}
~~~

`reset` wipes stubbings and invocation history. It typically masks a shared-mock design instead of fixing the sharing, and under parallel runs a reset can happen while another test is actively using the mock.

### What else does `MockitoExtension` help with?

The extension manages the Mockito session and supports `@Mock`, `@Captor`, `@InjectMocks`, and appropriate strict stubbing checks. It can catch unused stubs or mismatched arguments, yet **strictness is not a concurrency lock**. A test can have completely valid stubs and still be polluted by state outside the mock.

## 5. Example Application: Charge Then Send Receipt

Let's build a real service with two mocked collaborators: `PaymentGateway` and `ReceiptSender`. All types live in package `example.checkout`:

~~~java
package example.checkout;

record CheckoutRequest(
    String orderId,
    String email,
    long amountCents
) {}

record PaymentResult(
    boolean approved,
    String transactionId
) {}

record CheckoutReceipt(
    String orderId,
    long amountCents,
    String transactionId
) {}

record ReceiptEmail(
    String recipient,
    String orderId,
    long amountCents,
    String transactionId
) {}

interface PaymentGateway {
    PaymentResult charge(String orderId, long amountCents);
}

interface ReceiptSender {
    void send(ReceiptEmail email);
}

final class PaymentDeclinedException extends RuntimeException {
    PaymentDeclinedException(String orderId) {
        super("Payment declined: " + orderId);
    }
}
~~~

Production service in this lesson:

~~~java
package example.checkout;

final class CheckoutService {
    private final PaymentGateway gateway;
    private final ReceiptSender receipts;

    CheckoutService(
        PaymentGateway gateway,
        ReceiptSender receipts
    ) {
        this.gateway = gateway;
        this.receipts = receipts;
    }

    CheckoutReceipt checkout(CheckoutRequest request) {
        if (request == null
                || request.orderId() == null
                || request.orderId().isBlank()
                || request.email() == null
                || request.email().isBlank()
                || request.amountCents() <= 0) {
            throw new IllegalArgumentException(
                "Invalid checkout request"
            );
        }

        PaymentResult payment = gateway.charge(
            request.orderId(), request.amountCents()
        );

        if (!payment.approved()) {
            throw new PaymentDeclinedException(
                request.orderId()
            );
        }

        CheckoutReceipt result = new CheckoutReceipt(
            request.orderId(),
            request.amountCents(),
            payment.transactionId()
        );
        receipts.send(new ReceiptEmail(
            request.email(),
            result.orderId(),
            result.amountCents(),
            result.transactionId()
        ));
        return result;
    }
}
~~~

This is the **real** logic under test. The two interfaces are merely simulated boundaries; tests do not connect to a real payment processor or send real emails. In this example, `gateway.charge` is assumed to return a non-null `PaymentResult`; network errors and retry protocols need separate test cases.

## 6. Properly Isolated JUnit + Mockito Test Suite

A complete test file:

~~~java
package example.checkout;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock PaymentGateway gateway;
    @Mock ReceiptSender receipts;

    private CheckoutService service;

    @BeforeEach
    void setUp() {
        service = new CheckoutService(gateway, receipts);
    }

    @Test
    void approvedOrderSendsCorrectReceipt() {
        when(gateway.charge("ORD-101", 12_500L))
            .thenReturn(new PaymentResult(
                true, "TXN-101"
            ));

        CheckoutReceipt actual = service.checkout(
            new CheckoutRequest(
                "ORD-101", "a@example.test", 12_500L
            )
        );

        assertEquals(
            new CheckoutReceipt(
                "ORD-101", 12_500L, "TXN-101"
            ),
            actual
        );
        verify(gateway).charge("ORD-101", 12_500L);
        verify(receipts).send(new ReceiptEmail(
            "a@example.test",
            "ORD-101", 12_500L, "TXN-101"
        ));
    }

    @Test
    void declinedOrderDoesNotSendAnyReceipt() {
        when(gateway.charge("ORD-202", 3_000L))
            .thenReturn(new PaymentResult(
                false, "REJECTED"
            ));

        PaymentDeclinedException thrown = assertThrows(
            PaymentDeclinedException.class,
            () -> service.checkout(new CheckoutRequest(
                "ORD-202", "b@example.test", 3_000L
            ))
        );

        assertEquals(
            "Payment declined: ORD-202",
            thrown.getMessage()
        );
        verify(gateway).charge("ORD-202", 3_000L);
        verifyNoInteractions(receipts);
    }

    @Test
    void invalidOrderSkipsDependencies() {
        assertThrows(
            IllegalArgumentException.class,
            () -> service.checkout(new CheckoutRequest(
                "ORD-303", "c@example.test", 0L
            ))
        );

        verifyNoInteractions(gateway, receipts);
    }
}
~~~

The three scenarios are completely independent: mocks, service, stubs, and invocation history belong to each individual test. There is no need to make the approved test run before the declined test. And because the validation branch never calls the gateway, that test **does not stub the gateway**, avoiding unnecessary setup.

A test may use `ArgumentCaptor<ReceiptEmail>` instead of an expected record when needing to inspect individual properties. In that case, create the captor **inside the test method** or use a per-test `@Captor`; never store a static captor.

## 7. Enabling Parallel Execution via JUnit Platform Configuration

JUnit Jupiter does not automatically run every test method concurrently merely because a machine has multiple cores. Enable parallel execution in the JUnit Platform properties file:

~~~properties
# src/test/resources/junit-platform.properties
junit.jupiter.execution.parallel.enabled = true

# By default, methods without explicit annotations stay sequential.
junit.jupiter.execution.parallel.mode.default = same_thread

# Eligible test classes may run in parallel.
junit.jupiter.execution.parallel.mode.classes.default = concurrent
~~~

Then opt in an isolated-fixture class to allow its methods to run in parallel:

~~~java
import org.junit.jupiter.api.parallel.Execution;
import org.junit.jupiter.api.parallel.ExecutionMode;

@Execution(ExecutionMode.CONCURRENT)
@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    // Keep the @Mock, @BeforeEach, and @Test members from Section 6.
}
~~~

In practice, add `@Execution(ExecutionMode.CONCURRENT)` to the **complete class from Section 6**, rather than creating an empty class containing only the annotation.

What each setting means:

- `parallel.enabled = true`: turns on the parallel execution engine.
- `mode.default = same_thread`: methods without an override remain sequential by default.
- `mode.classes.default = concurrent`: eligible classes may run concurrently.
- `@Execution(CONCURRENT)`: marks a specific class/method as eligible for concurrent execution once parallel execution is enabled.

If you want to expand concurrency across all eligible methods in the suite:

~~~properties
junit.jupiter.execution.parallel.enabled = true
junit.jupiter.execution.parallel.mode.default = concurrent
junit.jupiter.execution.parallel.mode.classes.default = concurrent
~~~

This changes the **execution scope** of the entire suite. Tests with shared state will begin exposing failures; audit fixtures and shared resources before enabling suite-wide concurrency.

Actual behavior also depends on JUnit version, execution strategy, runner, and CI settings. The annotation is not a guarantee that two methods will literally overlap at a specific instant; it permits JUnit to schedule them concurrently.

## 8. Why Are Static Mocks So Dangerous Under Parallel Execution?

Design to avoid:

~~~java
class UnsafeCheckoutTest {
    static final PaymentGateway GATEWAY =
        mock(PaymentGateway.class);

    static final ReceiptSender RECEIPTS =
        mock(ReceiptSender.class);

    // All tests share these two instances.
}
~~~

Test A stubs:

~~~java
when(GATEWAY.charge("ORD-A", 1_000L))
    .thenReturn(new PaymentResult(true, "TXN-A"));
~~~

Meanwhile test B can stub, verify, or reset that exact mock. If the two tests interleave:

- Stubs get overwritten or cleared.
- Test B sees invocations from test A.
- `verifyNoInteractions(RECEIPTS)` fails even though test B's service never sent an email.
- `TooManyActualInvocations` or mismatches appear intermittently.

**Do not call `reset(GATEWAY)` in `@BeforeEach` as a fix.** A reset from test B can wipe invocations right while test A is verifying; that just adds another race. Replace static mocks with `@Mock` instance fields and construct the service per test.

### Is `static` always bad?

No. You can safely share **immutable values with no interaction history**, such as:

~~~java
private static final Currency USD =
    Currency.getInstance("USD");

private static final Instant FIXED_TIME =
    Instant.parse("2026-06-01T00:00:00Z");
~~~

The main hazard is **mutable shared state**: mocks, captors, lists, maps, fake repositories, counters, and mutable singletons.

## 9. Risks of `@TestInstance(PER_CLASS)`

JUnit Jupiter offers the option:

~~~java
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class SharedInstanceTest {
    // All methods share a single test instance.
}
~~~

This can be an intentional design when a special lifecycle is needed, but every **instance field** can now become shared state. If the class also carries `@Execution(CONCURRENT)`, two tests reading/writing a field concurrently easily cause races.

Anti-pattern example:

~~~java
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
@Execution(ExecutionMode.CONCURRENT)
class UnsafePerClassTest {
    private CheckoutService service;

    @BeforeEach
    void setUp() {
        service = buildServiceForCurrentTest();
    }
}
~~~

Treat `buildServiceForCurrentTest()` as fixture pseudocode; it is not a built-in method. Test A may assign `serviceA`, and test B may overwrite it with `serviceB` before A calls `service.checkout(...)`. As a result, A ends up using the object built for B.

Remedies:

1. Keep the default `PER_METHOD`, because each test gets its own instance.
2. If `PER_CLASS` is required, avoid mutable instance fields in concurrent methods: create services and mocks as **local variables** inside each test or keep methods sequential.
3. Share only immutable data, and apply locks whenever a resource must truly be shared.

Never assume `MockitoExtension` makes every combination of `PER_CLASS`, shared fields, and `CONCURRENT` safe. Each test must protect its own state.

## 10. `@Mock`, `@Captor`, `@InjectMocks`, and Constructor Injection

Mockito supports multiple fixture styles:

~~~java
@Mock PaymentGateway gateway;
@Mock ReceiptSender receipts;
@Captor ArgumentCaptor<ReceiptEmail> emailCaptor;
@InjectMocks CheckoutService service;
~~~

`@InjectMocks` lets Mockito attempt to instantiate/inject the object under test. It can be convenient, but it does not change isolation rules: the test lifecycle and dependencies must stay consistent.

In teaching examples, direct constructor injection is easier to follow:

~~~java
@BeforeEach
void setUp() {
    service = new CheckoutService(gateway, receipts);
}
~~~

Under `PER_METHOD`, captor fields are created for each separate test instance. Using `ArgumentCaptor.forClass(...)` directly inside the test method makes the scope even clearer.

**Do not use global captors or invocation lists.** A captor holds mutable `capture/getAllValues` state; if shared, one test can read captured values from invocations that did not belong to it.

## 11. Stateful Fakes and `thenAnswer` Still Risk Leaks

Mocks are not the only source of state. An in-memory fake repository or a `thenAnswer` updating a map must also be isolated per test.

~~~java
final class InMemoryOrders {
    private final Map<String, String> values =
        new HashMap<>();

    void save(String orderId, String status) {
        values.put(orderId, status);
    }

    String find(String orderId) {
        return values.get(orderId);
    }
}
~~~

Correct:

~~~java
@Test
void keepsDataLocalToThisTest() {
    InMemoryOrders orders = new InMemoryOrders();
    orders.save("ORD-A", "PAID");

    assertEquals("PAID", orders.find("ORD-A"));
    assertNull(orders.find("ORD-B"));
}
~~~

Dangerous:

~~~java
private static final InMemoryOrders ORDERS =
    new InMemoryOrders();
~~~

If test A writes `ORD-A` and test B expects an empty store, both tests share the same state. Parallel runs make failures intermittent; even sequential runs become order-dependent.

With `thenAnswer`:

~~~java
Map<String, Integer> quantities =
    new HashMap<>(Map.of("SKU-BOOK", 5));

when(inventory.available(anyString()))
    .thenAnswer(inv -> {
        String sku = inv.getArgument(0, String.class);
        return quantities.getOrDefault(sku, 0);
    });
~~~

Create `quantities` and `inventory` for the **running test**, never in a static map. If the real implementation dispatches concurrent requests into the fake, a plain `HashMap` is not safe for concurrent updates; concurrency tests require explicitly synchronized fake state.

## 12. `@ResourceLock` When Sharing a Resource Is Unavoidable

Some tests must touch global resources: singleton caches, global configuration, fixed file paths, or system properties. JUnit Jupiter provides `@ResourceLock` to coordinate tests sharing **the same resource name**.

~~~java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.ResourceAccessMode;
import org.junit.jupiter.api.parallel.ResourceLock;

class SharedCacheTest {
    @Test
    @ResourceLock(
        value = "global-order-cache",
        mode = ResourceAccessMode.READ_WRITE
    )
    void updatesGlobalCache() {
        // Read/write shared cache under the lock.
        // When state must be restored, use try/finally.
    }
}
~~~

If another test also modifies the cache, it must declare **that exact same lock name** with an appropriate mode. Meaningful modes:

- `READ`: multiple readers can be coordinated concurrently.
- `READ_WRITE`: write or read-write operations require exclusive access on the same resource.

**`@ResourceLock` is not a silver bullet.**

- A test that forgets the annotation can still mutate the cache.
- The lock does not cover external processes or separate forked JVMs.
- The lock does not clean up data; if test A leaves dirty state behind, test B can still fail even sequentially.
- Overly broad locks slow down the suite.

JUnit also offers `@Isolated` to require isolated execution of a class within Jupiter's parallel execution engine. This is a heavy-handed measure, reserved for when a cleaner design is impractical.

**Preferred option:** give each test its own repository/fake, its own `@TempDir`, or its own data namespace; lock only when a resource genuinely cannot be separated.

## 13. Sources of Flakiness Beyond Mocks

| Resource | Symptom | Isolation Strategy |
| --- | --- | --- |
| `System.setProperty` | Other tests observe modified values | Inject config; if mutation is mandatory, lock + restore |
| `TimeZone.setDefault` | Timestamps shift based on other tests | Pass `ZoneId` explicitly into code |
| `Locale.setDefault` | String/number formatting changes unexpectedly | Pass an explicit `Locale` |
| `Instant.now()` | Tests fail around clock boundaries | Inject `Clock.fixed` |
| `UUID.randomUUID()` | Expected IDs mismatch | Inject a generator returning deterministic real UUIDs |
| `report.csv` at project root | Two tests overwrite each other | `@TempDir` |
| Global singleton/cache | Data leaks from earlier scenarios | Per-test cache, cleanup, or intentional locking |
| Shared database/schema | Tests interleave reads/writes | Transaction rollback, isolated schema/container, cleanup |
| Static mutable counter | Results depend on execution count | Create fresh counters per test |

Example of per-test isolated filesystem usage:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.nio.file.Files;
import java.nio.file.Path;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class ReportFileTest {
    @TempDir
    Path directory;

    @Test
    void writesOnlyToItsOwnDirectory() throws Exception {
        Path report = directory.resolve("report.txt");

        Files.writeString(report, "ORD-101");

        assertEquals("ORD-101", Files.readString(report));
    }
}
~~~

A real `Path` in a temporary directory ensures tests never share fixed file paths. This illustrates isolated I/O testing, not a Mockito mock of the filesystem.

## 14. Mockito Discourages Stubbing or Verifying the Same Mock from Multiple Threads

Distinguish three usage patterns:

1. **Two separate tests, each with its own mocks**: the recommended model.
2. **Multiple threads within one test calling a single mock**: can occur when the code under test is async, provided you await completion and manage shared data.
3. **Multiple threads concurrently stubbing, resetting, or verifying the same mock**: avoid; this risks races and unstable behavior.

A safe sequence for async tests:

~~~text
Arrange: register stubbings first.
Act: start the task.
Await: wait for the proper completion signal.
Assert: inspect output/state.
Verify: check invocations after observed work completes.
Cleanup: shut down executors/resources.
~~~

Do not call `reset(mock)` while workers are still using the mock. Do not alter stubbings after another task has begun calling that same mock. When using stateful fakes, ensure the fake itself is safe for the concurrency under test.

`ConcurrentHashMap` makes individual collection operations thread-safe, yet a `get -> compute -> put` sequence is still non-atomic. Choosing a thread-safe collection does not replace full business-level synchronization design.

## 15. Awaiting `CompletionStage` Instead of Guessing Timing

An illustrative async service:

~~~java
package example.checkout;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.Executor;

final class AsyncReceiptService {
    private final ReceiptSender receipts;
    private final Executor executor;

    AsyncReceiptService(
        ReceiptSender receipts,
        Executor executor
    ) {
        this.receipts = receipts;
        this.executor = executor;
    }

    CompletionStage<Void> sendAsync(ReceiptEmail email) {
        return CompletableFuture.runAsync(
            () -> receipts.send(email),
            executor
        );
    }
}
~~~

A test that only wants to verify the payload can inject a **direct executor** to run the work deterministically on the current thread:

~~~java
@Test
void directExecutorKeepsTheTestDeterministic() {
    ReceiptSender receipts = mock(ReceiptSender.class);
    Executor direct = Runnable::run;

    AsyncReceiptService service =
        new AsyncReceiptService(receipts, direct);

    ReceiptEmail expected = new ReceiptEmail(
        "a@example.test", "ORD-101",
        12_500L, "TXN-101"
    );

    service.sendAsync(expected)
        .toCompletableFuture()
        .join();

    verify(receipts).send(expected);
}
~~~

This snippet requires importing `java.util.concurrent.Executor` along with Mockito/JUnit static imports. It tests **orchestration and payload data**, without proving the service actually executes multithreaded work.

When a real worker thread is needed:

~~~java
@Test
void awaitsBackgroundCompletionBeforeVerify()
        throws Exception {
    ReceiptSender receipts = mock(ReceiptSender.class);
    ExecutorService workers =
        Executors.newSingleThreadExecutor();

    try {
        AsyncReceiptService service =
            new AsyncReceiptService(receipts, workers);

        ReceiptEmail expected = new ReceiptEmail(
            "b@example.test", "ORD-202",
            3_000L, "TXN-202"
        );

        CompletionStage<Void> completion =
            service.sendAsync(expected);

        completion.toCompletableFuture()
            .get(2, TimeUnit.SECONDS);

        verify(receipts).send(expected);
    } finally {
        workers.shutdownNow();
    }
}
~~~

This snippet requires importing `ExecutorService`, `Executors`, `CompletionStage`, and `TimeUnit` from `java.util.concurrent`.

`get(2, TimeUnit.SECONDS)` **waits until completion**, bounded so the test never hangs indefinitely. It does not mean the task must take two seconds. Once the future completes normally, the code inside the task has finished executing, making the subsequent `verify` meaningful.

**Very important:** if an API completes its future merely upon *enqueuing* rather than actually sending, the test needs a different signal representing the true target milestone. Never `join` a future whose semantics do not match the business guarantee and claim all side effects are complete.

## 16. What Are the Limits of `Thread.sleep` and `verify(timeout)`?

Anti-pattern:

~~~java
service.sendAsync(expected);

Thread.sleep(100); // Guessing the worker has finished.
verify(receipts).send(expected);
~~~

When CI is busy, 100 ms is not enough; raising it to 5,000 ms slows tests down while still proving nothing about completion. Wait on a `CompletionStage`, `Future`, or properly designed signal.

Mockito provides a timeout mode:

~~~java
verify(receipts, timeout(1_000)).send(expected);
~~~

This can help when waiting for an invocation on an API that lacks a completion signal, but it is not a general fix:

- It does not guarantee other pipeline tasks have finished.
- It does not shut down executors or prevent leaked tasks.
- It does not cure shared mocks or static state.
- It does not prove an external broker successfully received the message.

When a contract-level completion signal exists, prefer awaiting it. When verifying async ordering, distinguish the order of **calls recorded by a mock** from the order of **external completion/commits**.

## 17. `MockedStatic` and Constructor Mocks Must Be Scoped

Modern Mockito supports `MockedStatic` and `MockedConstruction` on compatible environments/mock makers. Unlike `@Mock` instance fields, static mocks require explicit scope management and particular attention to threads.

An ID source class:

~~~java
final class IdUtil {
    static String nextId() {
        return java.util.UUID.randomUUID().toString();
    }
}
~~~

Test:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;

class IdUtilTest {
    @Test
    void closesStaticMockBeforeTestEnds() {
        try (MockedStatic<IdUtil> mocked =
                mockStatic(IdUtil.class)) {

            mocked.when(IdUtil::nextId)
                .thenReturn("ID-TEST");

            assertEquals("ID-TEST", IdUtil.nextId());
            mocked.verify(IdUtil::nextId);
        }
    }
}
~~~

`try-with-resources` closes the static mock even if an assertion throws an error. Because Mockito static mocking is managed per scope/thread, **it does not automatically apply to other threads**. Avoid opening long-lived scopes in `@BeforeAll` shared across concurrent tests.

When testing a service, injecting an `IdGenerator` interface and mocking it per test is usually a cleaner design. Static/construction mocking should be a special measure for legacy code or hard-to-wrap APIs, not the default.

## 18. Strict Stubbing Helps, but Does Not Lock State

In a validation test:

~~~java
@Test
void invalidOrderNeedsNoGatewayStub() {
    assertThrows(
        IllegalArgumentException.class,
        () -> service.checkout(new CheckoutRequest(
            "ORD-999", "test@example.test", -1L
        ))
    );

    verifyNoInteractions(gateway, receipts);
}
~~~

Do not add `when(gateway.charge(...)).thenReturn(...)`: the validation branch never touches the mock, so `MockitoExtension` with strictness enabled will report an unnecessary stubbing.

However, strict stubbing has no idea whether two tests are mutating the same cache. A mock with clean invocation history can still receive polluted data from a singleton or shared file. That is why **fixture isolation** remains the primary defense.

Do not enable `lenient()` across the board just to silence errors under parallel runs. When failures happen, investigate unused stubs, wrong branches, mis-injected mocks, or shared state first.

## 19. Verify the Right Contract, Not Every Internal Detail

For the checkout test case, the checks worth making are:

~~~java
assertEquals(expectedReceipt, actualReceipt);
verify(gateway).charge("ORD-101", 12_500L);
verify(receipts).send(expectedEmail);
~~~

Public outputs and data crossing external boundaries are what callers actually care about. There is no need to verify every getter, constructor, mapper, or internal helper sequence.

At the same time, overly broad matchers like `anyLong()` can miss wrong monetary amounts, while matchers based on `same(expectedDto)` can break tests if a refactor constructs a new DTO instance with identical content. Use real value objects/records, `eq`/literals, `argThat`, or `ArgumentCaptor` according to your goal.

On the declined branch:

~~~java
verifyNoInteractions(receipts);
~~~

is clearer than forbidding sending **only one specific email** when the real requirement is sending no receipt whatsoever.

Isolating mocks does not mean tests should inspect more internal details. It simply ensures observations belong strictly to the current test case.

## 20. Diagnosing Flaky Tests Systematically

When a test fails only under parallel execution, investigate in this order:

1. **Reproduce:** run the test alone, by class, and in the full suite; determine whether it fails only in parallel or sequentially too.
2. **Lifecycle:** check whether the class is `PER_METHOD` or `PER_CLASS`, and whether `@Execution(CONCURRENT)` is present.
3. **Mock ownership:** do tests share static mocks, static captors, fakes, or maps?
4. **Injection:** does the real service in each test receive that test's own mock instances?
5. **Global resources:** check system properties, timezones, files, databases/schemas, and singleton caches.
6. **Async work:** did tasks finish? Are background workers still alive after the test ends?
7. **Scoped special mocks:** were `MockedStatic`/`MockedConstruction` closed on time?
8. **Stubbing/verification:** are multiple threads concurrently resetting, stubbing, or verifying the same mock?
9. **Contract constraints:** are matchers tight enough to catch business bugs without locking down arbitrary IDs/instances?
10. **Fix at the root:** isolate fixtures, use fixed clocks/IDs, await futures; lock resources only when unavoidable.

| Symptom | Common Cause | Fix |
| --- | --- | --- |
| `TooManyActualInvocations` only in suite runs | Shared mock/invocation history | Per-test mocks |
| `Wanted but not invoked` passes and fails randomly | Task unfinished, reset on shared mock, wrong instance injected | Await completion, remove statics, check wiring |
| Stub returns wrong data | Two tests stubbing the same mock | `MockitoExtension` + `PER_METHOD` |
| `verifyNoInteractions` fails intermittently | Another test called the mock or an old task is still running | Isolate mocks and shut down/await tasks |
| `UnnecessaryStubbingException` | Stubbed a branch that never runs | Remove unused stubs |
| File overwritten | Shared fixed path | `@TempDir` |
| Date/time assertions fail on CI | Global timezone/clock | `Clock.fixed`, explicit `ZoneId` |
| Test hangs | Future never completes or worker leaked | Add await timeout and cleanup |
| Slow tests from broad locks | Overusing `@Isolated` or `@ResourceLock` | Split resources, narrow locks |

Disabling parallelism can temporarily stabilize a suite, yet it does not fix underlying shared state or dangling async tasks.

## 21. Practice Exercises

**Exercise A — `PER_METHOD`:** Create a test class with an instance `counter` field and two `@Test` methods that each increment it. Why does each test observe `1` under the default lifecycle?

**Exercise B — `MockitoExtension`:** Use two `@Mock` fields for `PaymentGateway` and `ReceiptSender`, and build the service in `@BeforeEach`. Write success and declined tests; explain why `reset` is unnecessary.

**Exercise C — Opt-in parallelism:** Write `junit-platform.properties` enabling parallelism while keeping `mode.default=same_thread`. Add `@Execution(CONCURRENT)` to an independent test class. Why is it not guaranteed that two tests literally run at the exact same instant?

**Exercise D — Static mocks:** A team shares `static PaymentGateway` across ten tests. Identify three bugs that can happen when stubbing and verifying concurrently. Propose a replacement.

**Exercise E — `PER_CLASS`:** Under `@TestInstance(PER_CLASS)`, two concurrent methods reassign the `service` field inside `@BeforeEach`. Trace an execution interleaving that causes a test to use the wrong service and show how to fix it.

**Exercise F — `@ResourceLock`:** Two tests must read/write a shared cache. Use the same name `"global-order-cache"` and `ResourceAccessMode.READ_WRITE`. Why is cleanup still required?

**Exercise G — Async:** A service returns `CompletionStage<Void>`; write a test calling `toCompletableFuture().get(2, TimeUnit.SECONDS)` before verifying. Why can `Thread.sleep(100)` not replace it?

**Exercise H — `@TempDir`:** Two tests both want to create `report.txt`. Use `@TempDir` so the files share the same filename inside two separate directories. Which failure class does this prevent?

**Exercise I — Stateful fake:** Use `InMemoryOrders` in separate tests; when switched to a static fake, what goes wrong for other tests, even sequentially?

**Exercise J — `MockedStatic`:** Use `try-with-resources` with `mockStatic(IdUtil.class)`. Why shouldn't static mocks keep long-lived scopes open across parallel tests?

**Exercise K — Verification and matchers:** The service sends the wrong amount, yet the test uses `anyLong()`. Describe how to verify the exact monetary amount while remaining resilient to refactors that create a new DTO instance.

**Exercise L — Test levels:** A Mockito test verifies the gateway was called and the email sender received a DTO. Can you conclude the bank actually charged the card and the real email arrived? What adapter/integration tests should be added?

### Answer Hints

| Exercise | Key Point |
| --- | --- |
| A | `PER_METHOD` creates a new instance, so each test's counter starts at 0 |
| B | Per-test mocks and service; no `reset` needed |
| C | Config permits concurrent scheduling, without guaranteeing actual overlap |
| D | Stub/history/reset interleaving; use `@Mock` instance fields |
| E | Field gets reassigned between tests' Act steps; use `PER_METHOD` or local fixtures |
| F | Lock does not reset/clean data; all participating tests must share the same resource key |
| G | Await completion then verify; sleep merely guesses timing |
| H | Prevents overwriting a shared file |
| I | Leftover data and race conditions; create a fresh fake per test |
| J | Scope/thread binding and teardown must be controlled; DI is better for ID sources |
| K | Verify literal/`eq(expected)` or captor/`argThat` on the amount |
| L | Mocks only record calls; integration/contract tests are needed for real ports/adapters |

## 22. Checklist Before Enabling Parallel Execution

- [ ] I understand the difference between **multiple concurrent JUnit tests** and **async work within one test**.
- [ ] Test classes use `PER_METHOD` or have an explicit justification for `PER_CLASS`.
- [ ] Mocks, captors, services, and mutable fakes are owned per test.
- [ ] I do not declare `static mock` fields and `reset` them between tests.
- [ ] `MockitoExtension` initializes `@Mock`/`@Captor`; constructor injection wires the right instances.
- [ ] Stubs are scenario-specific and independent of test order.
- [ ] No mutable singletons/caches/maps/counters are shared without control.
- [ ] Files and test resources have isolated namespaces or use `@TempDir`.
- [ ] Global config is mutated only with proper locking and restoration.
- [ ] Tests sharing a resource lock all declare the exact same key.
- [ ] `MockedStatic`/`MockedConstruction` scopes close on time.
- [ ] I do not reset/stub/verify the same mock from multiple threads while it is still in use.
- [ ] Async code exposes a completion signal and tests await that exact signal.
- [ ] Executors/tasks are shut down or awaited so nothing leaks into other tests.
- [ ] I do not rely on `Thread.sleep` to guess when side effects occurred.
- [ ] Assertions and verifications protect business data rather than locking internal helpers needlessly.
- [ ] Tests pass when run individually, by class, and in a parallel suite without interfering with one another.

### References

- [JUnit Jupiter User Guide — Test Instance Lifecycle, Parallel Execution](https://docs.junit.org/current/user-guide/)
- [JUnit Jupiter `@Execution`](https://javadoc.io/doc/org.junit.jupiter/junit-jupiter-api/latest/org.junit.jupiter.api/org/junit/jupiter/api/parallel/Execution.html)
- [JUnit Jupiter `@ResourceLock`](https://javadoc.io/doc/org.junit.jupiter/junit-jupiter-api/latest/org.junit.jupiter.api/org/junit/jupiter/api/parallel/ResourceLock.html)
- [Mockito JUnit Jupiter `MockitoExtension`](https://javadoc.io/doc/org.mockito/mockito-junit-jupiter/latest/org.mockito.junit.jupiter/org/mockito/junit/jupiter/MockitoExtension.html)
- [Mockito API — verify, timeout, MockedStatic](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/Mockito.html)
- [Mockito FAQ — concurrency](https://github.com/mockito/mockito/wiki/FAQ)

---

**Takeaway:** Reliable parallel tests begin with **per-test mocks, fixtures, and services**, not by calling `reset` on shared mocks. Use JUnit `PER_METHOD`, `MockitoExtension`, and intentional `@Execution(CONCURRENT)`. When global resources are unavoidable, apply `@ResourceLock` with proper scope and clean up state. For async code, await real completion before calling `verify`. Data isolation, synchronization, and contract-accurate checks are three distinct responsibilities that must work together.
