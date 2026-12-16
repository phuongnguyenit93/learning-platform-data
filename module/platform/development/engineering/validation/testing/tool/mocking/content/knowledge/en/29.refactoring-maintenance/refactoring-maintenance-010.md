# Tracking Flaky Tests, Resource Leaks, and Global State

> **Chapter:** Refactoring and Maintenance. **Module:** `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. This lesson guides how to detect and resolve **flaky tests**, **resource leaks**, and **shared/global state** in Java 17, JUnit Jupiter, and Mockito unit tests. The focus is creating test doubles with proper lifecycles, closing `MockedStatic`/`MockedConstruction`, cleaning up threads, executors, files, and static state, and distinguishing test bugs from real race conditions or business bugs. The ultimate goal is a reliable, repeatable suite that accurately observes contracts and does not break needlessly after refactoring.

## 1. A Test Passing Once Is Not Automatically Trustworthy

An ideal test given **the same code and the same controlled inputs** must produce the same result whether run:

- In isolation or with the full test suite.
- Before or after another test.
- On a developer's machine and in equivalent CI.
- Multiple times consecutively.
- In different execution orders.
- In parallel mode if the project intentionally supports parallel runs.

A **flaky test** is one that can pass or fail inconsistently without any corresponding change in the functionality under test. Sometimes the bug is in the test; sometimes the test merely exposes a real race condition in production. Never automatically label "flaky = faulty test".

Example symptoms worth investigating:

```text
Run 1: CheckoutServiceTest PASS
Run 2: CheckoutServiceTest PASS
Run 3: CheckoutServiceTest FAIL — Wanted but not invoked
Run 4: CheckoutServiceTest PASS
Run 5: CheckoutServiceTest FAIL — Port already in use
```

These two messages can have **two completely different causes**. `Wanted but not invoked` may happen because the test verified before an async task finished. `Port already in use` usually points to an unclosed socket/server or two tests binding the same hardcoded port.

### Three Groups of Issues That Often Combine

| Group | Characteristic | Example |
| --- | --- | --- |
| **Nondeterminism** | Outcome depends on scheduling, time, random data, network | Test uses `Thread.sleep(100)` then verifies a message. |
| **Resource leak** | A test fails to release lifecycle-bound objects or handles | Unclosed `MockedStatic`; dangling executor threads; unclosed files/servers. |
| **State leak** | Data from an earlier test alters a later test's behavior | Static flag left on; `ThreadLocal` not removed; singleton fake retains data. |

These three can overlap: an unclosed executor may keep mutating a singleton after a test finishes, causing subsequent tests to fail randomly.

## 2. Diagnose Before "Fixing" with Retries or Sleep

When a test fails inconsistently, do not immediately:

- Add a longer `Thread.sleep(...)`.
- Turn on `lenient()` to ignore Mockito warnings.
- Enable `@TestMethodOrder` to force test A to run before test B.
- Add `Mockito.reset(...)` inside every `@AfterEach`.
- Bump timeouts indefinitely.
- Slap `@DirtiesContext` onto every Spring test.
- Mark the test skipped indefinitely without recording why.

Those actions can **hide symptoms**, slow down the suite, and leave the root bug intact.

Instead, record at least:

1. **Which test?** Class/method name, commit, JDK, OS, runner, JUnit/Mockito versions.
2. **Exact failure?** Stack trace, expected/actual, exception, and timing.
3. **Trigger conditions?** Run alone, in class, in parallel, after which test?
4. **Frequency?** E.g. fails 3/50 times under the recorded configuration.
5. **Involved resources?** Mock scopes, executors, sockets, files, transactions, singletons, static state.
6. **Production vs. test?** If async work behaves incorrectly, it may be a real race rather than merely a flaky test.

You can keep a short log:

| Field | Example |
| --- | --- |
| Test | `NotificationServiceTest.sendOnce` |
| Environment | JDK 17, JUnit Jupiter, Mockito, Linux CI |
| Failure | `WantedButNotInvoked` when verifying publisher |
| Reproduction | Parallel: 4/40 runs; sequential: 0/40 |
| Hypothesis | Verification runs before callback or mock is shared |
| Experiment | Await via `Future.get`, separate mock per test |
| Evidence | 40/40 passes after fix; full suite and CI pass |
| Follow-up | Keep regression test, monitor in pipeline |

**A 0/40 failure rate does not prove flakiness probability is 0.** It only raises confidence under tested conditions; record reproduction steps and watch for shifts in machine load or scheduling.

## 3. Production Example: Asynchronous Notification Sender

We use Java 17 and a service dispatching notifications via an `Executor`. The service runs for real; `NotificationPort` is a dependency mocked to avoid network calls.

Place `src/main/java/training/flaky/NotificationService.java`:

```java
package training.flaky;

import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

record Notification(String recipient, String message) {}

interface NotificationPort {
    void send(Notification notification);
}

public final class NotificationService {
    private final NotificationPort port;
    private final Executor executor;

    public NotificationService(NotificationPort port, Executor executor) {
        this.port = Objects.requireNonNull(port, "port");
        this.executor = Objects.requireNonNull(executor, "executor");
    }

    public CompletableFuture<Void> sendAsync(Notification notification) {
        if (notification == null
                || notification.recipient() == null
                || notification.recipient().isBlank()
                || notification.message() == null
                || notification.message().isBlank()) {
            throw new IllegalArgumentException("Invalid notification");
        }

        return CompletableFuture.runAsync(
                () -> port.send(notification), executor
        );
    }
}
```

**Contract:** for valid input, the future completes once sending finishes or completes exceptionally if the port throws. For invalid input, the service rejects immediately without calling the port.

### 3.1. Flaky Test: Verifying Before Work Finishes

```java
@Test
void wrongBecauseVerifiedTooEarly() {
    NotificationPort port = mock(NotificationPort.class);
    ExecutorService executor = Executors.newSingleThreadExecutor();

    NotificationService sut = new NotificationService(port, executor);
    Notification notification =
            new Notification("alice@example.test", "Hello");

    sut.sendAsync(notification);

    // Wrong: no guarantee the scheduler has executed the task yet.
    verify(port).send(notification);
}
```

**Do not run the snippet above as a standard test.** It intentionally illustrates two bugs: premature verification **and** an executor never closed in `finally`. Even if it passes by luck, the thread can outlive the test boundary and hang the suite or interfere with other tests.

### 3.2. Stable Test: Synchronizing on the Completion Contract

Place `src/test/java/training/flaky/NotificationServiceTest.java`:

```java
package training.flaky;

import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

class NotificationServiceTest {

    @Test
    void sendsExactlyOneNotificationAfterTaskCompletes() throws Exception {
        NotificationPort port = mock(NotificationPort.class);
        ExecutorService executor =
                Executors.newSingleThreadExecutor();

        try {
            NotificationService sut =
                    new NotificationService(port, executor);

            Notification expected =
                    new Notification("alice@example.test", "Hello");

            // Act: the future is part of the contract, so the test awaits it.
            sut.sendAsync(expected).get(2, TimeUnit.SECONDS);

            // Once the future completes, the call either happened or test fails.
            verify(port).send(expected);
        } finally {
            executor.shutdownNow();
            if (!executor.awaitTermination(2, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                        "Executor did not terminate"
                );
            }
        }
    }

    @Test
    void invalidInputIsBlockedBeforeScheduling() {
        NotificationPort port = mock(NotificationPort.class);
        // Direct executor runs the task immediately on the calling thread.
        NotificationService sut =
                new NotificationService(port, Runnable::run);

        assertThrows(IllegalArgumentException.class,
                () -> sut.sendAsync(
                        new Notification(" ", "Hello")
                ));

        verifyNoInteractions(port);
    }
}
```

**Why is this test more stable?**

- It awaits the `CompletableFuture` returned by the SUT — a **meaningful completion signal**.
- `get(timeout)` bounds waiting time; on error/hang, the test gets diagnosable failure info.
- `finally` cleans up the executor regardless of whether assertions, verifications, or the future fail.
- The validation test uses `Runnable::run` (direct executor) to avoid spawning real threads unnecessarily.

`shutdownNow()` asks running tasks to stop; tasks finish only if they cooperate with interruption. Afterward, `awaitTermination` detects an executor that failed to stop. If a test needs valid in-flight tasks to finish cleanly, call `shutdown()` and wait a bounded interval before falling back to `shutdownNow()`. **Never swallow cleanup errors**: an unyielding executor is a sign worth investigating.

## 4. Removing Wall-Clock Time and Random Data from Tests

Common sources of nondeterminism:

| Dependency | Flaky Pattern | Deterministic Pattern |
| --- | --- | --- |
| Clock | `LocalDateTime.now()` or `System.currentTimeMillis()` directly in SUT | Inject `Clock`, use `Clock.fixed(...)`. |
| Random | `new Random()` or `UUID.randomUUID()` used to determine expected values | Inject deterministic generator/supplier. |
| Thread scheduler | `sleep` hoping callbacks ran | Await `Future` / `CountDownLatch` / completion signal. |
| Time zone | Relying on `ZoneId.systemDefault()` | Specify `ZoneId` in tests. |
| Locale | Relying on `Locale.getDefault()` | Inject/define fixed locale. |
| Collection order | Relying on iteration of unordered structures | Sort or assert as a set if contract specifies no order. |
| External test data | Shared DB rows or files on disk | Isolated fixtures, transactions/cleanup, `@TempDir`. |

### 4.1. Inject `Clock` Instead of Static Faking

Example expiry-checking service:

```java
import java.time.Clock;
import java.time.Instant;

final class ExpiryPolicy {
    private final Clock clock;

    ExpiryPolicy(Clock clock) {
        this.clock = clock;
    }

    boolean expired(Instant deadline) {
        return Instant.now(clock).isAfter(deadline);
    }
}
```

Test:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class ExpiryPolicyTest {
    @Test
    void resultDoesNotDependOnMachineClock() {
        Clock clock = Clock.fixed(
                Instant.parse("2026-01-01T10:00:00Z"),
                ZoneOffset.UTC
        );
        ExpiryPolicy sut = new ExpiryPolicy(clock);

        assertTrue(sut.expired(
                Instant.parse("2026-01-01T09:59:59Z")
        ));
        assertFalse(sut.expired(
                Instant.parse("2026-01-01T10:00:00Z")
        ));
    }
}
```

`Clock.fixed` is a real object, needing no Mockito mock. This approach is easier to maintain than static mocking if production design evolves.

### 4.2. Never Use `Thread.sleep` as a Pass/Fail Condition

```java
service.sendAsync(message);
Thread.sleep(100); // May pass on fast laptops, fail on busy CI.
verify(port).send(message);
```

`100 ms` carries no guarantee about send completion. Bumping it to `1_000 ms` only slows tests and lowers the odds of seeing the bug; it does not establish proper synchronization.

Prefer futures, latches, callbacks, or synchronization primitives. When production exposes no completion signal, consider refactoring a seam such as `CompletionStage` or an event hook rather than forcing tests to guess scheduling.

## 5. Default Mockito Mocks and the JUnit Jupiter Lifecycle

For standard unit tests:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class InvoiceServiceTest {
    @Mock
    BillingGateway gateway;

    @Test
    void requestsCharge() {
        when(gateway.charge("C-1", 10_000L))
                .thenReturn("TX-1");

        InvoiceService sut = new InvoiceService(gateway);
        sut.createInvoice("C-1", 10_000L);

        verify(gateway).charge("C-1", 10_000L);
    }
}
```

This is a skeleton snippet: `BillingGateway` and `InvoiceService` are application interfaces/classes expected to exist with matching signatures.

`MockitoExtension` prepares Mockito annotations and manages session/strictness per Jupiter lifecycle. Tests do not need `Mockito.reset(gateway)` or `MockitoAnnotations.openMocks(this)` when the extension already manages mocks.

**Do not confuse strict stubbing with resource cleanup.** `STRICT_STUBS` catches unused stubs or certain mismatches, yet does not close executors, sockets, files, unclosed `MockedStatic` scopes, or restore application `static` fields.

### Is `@BeforeEach` the Place to Reset Everything?

`@BeforeEach` should build the SUT and needed fixtures, not scrub traces of an earlier test:

```java
@BeforeEach
void setUp() {
    sut = new InvoiceService(gateway);
}
```

Do not pile `when(...)` calls into `@BeforeEach` if validation tests do not need the gateway: unused stubs trigger strictness errors or hide that individual tests failed to state their preconditions.

If a test passes only when `reset(mock)` runs beforehand, find **which mock is being shared**, whether a `static` field holds a mock, or whether the test class lifecycle is `PER_CLASS`. Prefer fresh mocks/fixtures per test and close every scope on time.

## 6. Leaking `MockedStatic`: A Signature Bug When Mocking Statics

Mockito's `mockStatic` lets you override static method behavior within **a scope**. `MockedStatic<T>` implements `AutoCloseable` and **must be closed**.

Suppose legacy application code calls a static helper:

```java
package training.flaky;

final class LegacyFeatureFlags {
    static boolean enabled(String flag) {
        return false; // Illustrative real value.
    }
}

final class FeatureService {
    boolean canCheckout() {
        return LegacyFeatureFlags.enabled("CHECKOUT");
    }
}
```

### 6.1. Wrong: Static Mock Scope Left Unclosed

```java
@Test
void wrongBecauseStaticMockNotClosed() {
    MockedStatic<LegacyFeatureFlags> mocked =
            Mockito.mockStatic(LegacyFeatureFlags.class);

    mocked.when(
            () -> LegacyFeatureFlags.enabled("CHECKOUT")
    ).thenReturn(true);

    assertTrue(new FeatureService().canCheckout());

    // MISSING mocked.close().
    // Wrong example; do not use as a test template.
}
```

Mockito static mocking is scoped to its creating thread per documented mechanics. Leaving the scope unclosed leaves interception active on that thread, causing subsequent tests to hit errors like:

```text
For LegacyFeatureFlags, static mocking is already registered
in the current thread
```

Or a later test might observe faked behavior if scheduled onto the same thread. **Outcomes depend on how the runner reuses threads**, so failures may appear only in full-suite runs and disappear when run alone.

### 6.2. Right: `try-with-resources` Protects Exception Paths Too

```java
package training.flaky;

import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.mockStatic;

class FeatureServiceStaticTest {
    @Test
    void mockStaticExistsOnlyInsideTestBlock() {
        FeatureService sut = new FeatureService();

        try (MockedStatic<LegacyFeatureFlags> mocked =
                     mockStatic(LegacyFeatureFlags.class)) {

            mocked.when(
                    () -> LegacyFeatureFlags.enabled("CHECKOUT")
            ).thenReturn(true);

            assertTrue(sut.canCheckout());
            mocked.verify(
                    () -> LegacyFeatureFlags.enabled("CHECKOUT")
            );
        }

        // Scope closed: reverts to real implementation.
        assertFalse(sut.canCheckout());
    }
}
```

In this example, `FeatureService` and `LegacyFeatureFlags` live in the same package as the test and the real method always returns `false`, allowing the post-scope assertion. In real production code, never assume a flag is always false if it reads external configuration.

**Rule:** open `MockedStatic` close to Act, use `try-with-resources`, and never store it in a `static` field or let it live across multiple tests.

### 6.3. Static Mock Scopes Do Not Automatically Travel Across Threads

Another trap: opening a static mock on the test thread and invoking the SUT asynchronously on an executor. Because static mocking is thread-scoped, code executing on a worker thread **is not guaranteed to see the static stub**.

Thus this test makes a false assumption:

```java
try (MockedStatic<LegacyFeatureFlags> mocked =
             mockStatic(LegacyFeatureFlags.class)) {
    mocked.when(
            () -> LegacyFeatureFlags.enabled("CHECKOUT")
    ).thenReturn(true);

    // Code running on another thread does not necessarily see the static mock:
    CompletableFuture.supplyAsync(
            () -> new FeatureService().canCheckout()
    );
}
```

Never use `MockedStatic` to pass configuration across threads. If a feature flag is a dependency of an async flow, inject a `FeatureFlagReader` or config snapshot instead of relying on static mutable APIs.

## 7. Leaking `MockedConstruction`: Constructor Interception Must Close Too

Mockito `mockConstruction` mocks instances created via `new` inside an active scope. `MockedConstruction<T>` must also be closed.

Legacy service example:

```java
package training.flaky;

final class LegacyHttpClient {
    String send(String payload) {
        throw new UnsupportedOperationException("Remote call");
    }
}

final class LegacyDispatcher {
    String dispatch(String payload) {
        return new LegacyHttpClient().send(payload);
    }
}
```

Proper test:

```java
package training.flaky;

import org.junit.jupiter.api.Test;
import org.mockito.MockedConstruction;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mockConstruction;
import static org.mockito.Mockito.when;

class LegacyDispatcherTest {
    @Test
    void constructorMockExistsOnlyInScope() {
        try (MockedConstruction<LegacyHttpClient> mocked =
                     mockConstruction(
                             LegacyHttpClient.class,
                             (client, context) ->
                                     when(client.send("PING"))
                                             .thenReturn("ACK")
                     )) {
            LegacyDispatcher sut = new LegacyDispatcher();
            assertEquals("ACK", sut.dispatch("PING"));
            assertEquals(1, mocked.constructed().size());
        }
    }
}
```

`mockConstruction` helps with code that cannot yet accept injected dependencies, yet it does not test the real constructor or real HTTP adapter. Whenever refactoring is possible, inject an `HttpClientFactory` or gateway interface so unit tests need no `new` interception.

Never open `MockedConstruction` in `@BeforeAll` and leave it open across the whole class if individual tests need different configurations. The wider the scope, the greater the risk of order dependence and leaks.

## 8. Resource Cleanup Differs from Mock Reset

Regular Mockito mocks hold stubbing and invocation history; real resources have **operational lifecycles**:

| What Needs Cleanup | Standard Approach | Why Mockito Reset Is Not Enough |
| --- | --- | --- |
| `MockedStatic` | `try (MockedStatic<?> scope = mockStatic(...))` | Must release registration/instrumentation scope. |
| `MockedConstruction` | `try (MockedConstruction<?> scope = mockConstruction(...))` | Must close construction interception. |
| `ExecutorService` | `shutdown`/`shutdownNow` + `awaitTermination` | Threads/tasks are outside mock invocation state. |
| Files/streams/sockets | `try-with-resources` | OS handles must actually close. |
| Temporary directory | JUnit Jupiter `@TempDir` | Uses isolated workspace, cleaned up per JUnit lifecycle. |
| Test database | Transaction rollback, truncate, or layered fixture teardown | Resetting mocks does not roll back DB writes. |
| Singleton/static field | Restore prior value or inject per-instance state | Mockito does not manage SUT global variables. |
| `ThreadLocal` | `remove()` on the thread that `set` it, ideally in `finally` | Thread pools reuse threads and retain per-thread values. |
| Spring `ApplicationContext` | Spring TestContext caching and bean resets per policy | `@DirtiesContext` is a separate mechanism, not mock reset. |

You can close mocks yet still leak threads; you can shut down an executor yet leave a static flag set. **Every kind of state needs its own owner and cleanup.**

### 8.1. `@TempDir` Avoids Shared Files

Example:

```java
package training.flaky;

import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import static org.junit.jupiter.api.Assertions.assertEquals;

class FileExportTest {
    @TempDir
    Path tempDir;

    @Test
    void writesFileIntoIsolatedDirectory() throws Exception {
        Path output = tempDir.resolve("report.txt");
        Files.writeString(output, "OK");

        assertEquals("OK", Files.readString(output));
    }
}
```

This illustrates testing real file operations. In projects, pass the output directory into the **real SUT** rather than testing `Files.writeString` directly. The key takeaway is that `tempDir` is isolated per JUnit-managed test lifecycle; avoid writing to `./report.txt` or a shared folder another test might touch.

### 8.2. `AutoCloseable`: Use `try-with-resources` in the SUT

When production creates closeable resources, close them where they are owned:

```java
interface ExternalSession extends AutoCloseable {
    String execute(String command);

    @Override
    void close();
}

interface ExternalSessionFactory {
    ExternalSession open();
}

final class RemoteCommandService {
    private final ExternalSessionFactory factory;

    RemoteCommandService(ExternalSessionFactory factory) {
        this.factory = factory;
    }

    String run(String command) {
        try (ExternalSession session = factory.open()) {
            return session.execute(command);
        }
    }
}
```

When code owns the session, `try-with-resources` in **production** protects both success and exception paths. The test below verifies boundary behavior without opening real resources.

```java
package training.flaky;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class RemoteCommandServiceTest {

    @Test
    void sessionClosesOnSuccess() {
        ExternalSessionFactory factory = mock(ExternalSessionFactory.class);
        ExternalSession session = mock(ExternalSession.class);
        when(factory.open()).thenReturn(session);
        when(session.execute("PING")).thenReturn("PONG");

        RemoteCommandService sut = new RemoteCommandService(factory);

        assertEquals("PONG", sut.run("PING"));
        verify(session).close(); // Once by default.
    }

    @Test
    void sessionStillClosesWhenExecuteThrows() {
        ExternalSessionFactory factory = mock(ExternalSessionFactory.class);
        ExternalSession session = mock(ExternalSession.class);
        when(factory.open()).thenReturn(session);
        when(session.execute("PING"))
                .thenThrow(new IllegalStateException("remote failed"));

        RemoteCommandService sut = new RemoteCommandService(factory);

        assertThrows(IllegalStateException.class,
                () -> sut.run("PING"));
        verify(session).close();
    }
}
```

`verify(session).close()` proves the SUT **requested closing the resource**. It does not prove a real resource adapter closes sockets properly; that requires integration/contract tests when it is a critical risk.

## 9. Static State, Singletons, and `TestInstance` Lifecycle

A test mutating a static variable can leak information across methods, classes, or suite runs in the same JVM.

Legacy example:

```java
final class GlobalCheckoutMode {
    static boolean maintenance;
}

final class CheckoutGate {
    boolean allowed() {
        return !GlobalCheckoutMode.maintenance;
    }
}
```

**Wrong:**

```java
@Test
void enablesMaintenance() {
    GlobalCheckoutMode.maintenance = true;
    assertFalse(new CheckoutGate().allowed());
    // Does not restore state.
}
```

Another test expecting `allowed()` to return `true` may receive `false` if run after the test above.

### 9.1. Restore Original Value in `finally`

```java
@Test
void enablesMaintenanceWithoutPollutingOtherTests() {
    boolean previous = GlobalCheckoutMode.maintenance;
    try {
        GlobalCheckoutMode.maintenance = true;
        assertFalse(new CheckoutGate().allowed());
    } finally {
        GlobalCheckoutMode.maintenance = previous;
    }
}
```

This is a **temporary isolation measure for legacy code**; it does not make static fields safe when two tests run in parallel on different threads. Two tests editing the same global flag concurrently still race and break each other. If parallel runs are needed, redesign away from global state.

### 9.2. Better Design: Inject Per-Instance State

```java
import java.util.function.BooleanSupplier;

final class CheckoutGate {
    private final BooleanSupplier maintenance;

    CheckoutGate(BooleanSupplier maintenance) {
        this.maintenance = maintenance;
    }

    boolean allowed() {
        return !maintenance.getAsBoolean();
    }
}
```

In tests:

```java
CheckoutGate inMaintenance = new CheckoutGate(() -> true);
CheckoutGate inNormalMode = new CheckoutGate(() -> false);

assertFalse(inMaintenance.allowed());
assertTrue(inNormalMode.allowed());
```

Two independent instances; no `finally` restoring a static field is needed anymore. This is the right direction whenever production code can be refactored.

### 9.3. `@TestInstance(PER_CLASS)` Is Not a State-Cleanup Solution

JUnit Jupiter normally creates a fresh test-class instance per test method (`PER_METHOD`). If you enable:

```java
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class SharedFixtureTest {
    private int counter;
}
```

`counter` persists across methods. That helps in certain fixtures, yet easily introduces order dependence if one test mutates `counter` and another expects a different value.

`@TestMethodOrder` does not fix state leaks; it only makes order-dependent tests **appear** stable in one runner. Adding new tests or enabling parallel execution can bring the failure right back.

## 10. `ThreadLocal` and Thread Pools: "Thread-Global" Is Still Dangerous

`ThreadLocal` is commonly used for request contexts, tenant IDs, and trace IDs. It stores values per thread, not per test. Because thread pools reuse threads, data from one test can linger into another task/test executing on the same worker thread.

Example:

```java
final class TenantContext {
    static final ThreadLocal<String> CURRENT = new ThreadLocal<>();
}
```

**Wrong:**

```java
TenantContext.CURRENT.set("tenant-A");
// Test/SUT code runs...
// Missing remove(): this thread may be reused.
```

**Right:**

```java
String previous = TenantContext.CURRENT.get();
try {
    TenantContext.CURRENT.set("tenant-A");
    // Call SUT on the appropriate thread.
} finally {
    if (previous == null) {
        TenantContext.CURRENT.remove();
    } else {
        TenantContext.CURRENT.set(previous);
    }
}
```

If a test sets values on a separate worker thread, cleanup must run **on that exact worker thread**. Calling `remove()` on the JUnit test thread will not clean an executor worker's `ThreadLocal`.

In production code using interceptors/filters, place cleanup inside `try/finally` at request/task boundaries. Cleaning `ThreadLocal` only inside tests will not prevent leaks in production.

## 11. Parallel Execution Magnifies Shared-State Bugs

JUnit Jupiter can run tests in parallel per project config. Parallelism exposes hidden assumptions:

- Two tests mutating the same static flag.
- Two classes writing to the same fixed filename.
- Two tests mocking statics on different threads while expecting JVM-wide scope.
- One test resetting a singleton mock while another test is still using it.
- Two integration tests using the same row ID, database transaction, or port.
- An async callback still running after its test finishes and hitting a mock being reconfigured by the next test.

### 11.1. Spring Mock Beans in a Shared Context

Spring TestContext caches `ApplicationContext` instances. A `@MockitoBean` is typically a singleton bean inside a context shared across tests with compatible configuration. Spring can reset mocks per policy after each test method, yet that **does not isolate two methods running concurrently on the same mock bean**.

If Test A is stubbing/verifying the same mock while Test B resets it, outcomes become schedule-dependent. Remedies:

- Avoid running tests concurrently when they share mutable singleton mock beans.
- Use plain unit tests with dedicated mocks per method whenever a Spring context is unnecessary.
- Isolate contexts or resources per test when compatibility requires it, weighing startup cost.
- Never add manual `reset(mock)` calls to "cure" races: reset also mutates the shared object.

### 11.2. `@ResourceLock` Is a Temporary Measure When Global State Cannot Be Split Yet

JUnit Jupiter provides coordination around named resources in parallel mode, e.g.:

```java
import org.junit.jupiter.api.parallel.ResourceAccessMode;
import org.junit.jupiter.api.parallel.ResourceLock;
import org.junit.jupiter.api.Test;

@ResourceLock(
        value = "GLOBAL_CHECKOUT_MODE",
        mode = ResourceAccessMode.READ_WRITE
)
class LegacyGlobalModeTest {
    @Test
    void testMaintenance() {
        // Set flag, assert, then restore in finally.
    }
}
```

`@ResourceLock` coordinates **among Jupiter tests declaring the corresponding resource lock**. It does not lock threads outside JUnit, does not automatically restore static flags, and does nothing if another test mutates the same global state without declaring the lock.

If temporary locking is needed, share the exact same resource name across **every** test touching that state. Long term, inject dependencies and eliminate global mutable state.

## 12. Mockito `verify(timeout)` and Limits You Must Understand

Mockito provides `timeout(ms)` for asynchronous verification:

```java
verify(port, timeout(1_000).times(1)).send(expected);
```

This API **waits for matching interactions to appear on the mock**; it does not wait for the SUT's full operation to finish, does not clean up executors, and does not prove a second call will not happen **after** verification already passed.

Example of a delayed duplicate-send bug:

```text
t=0ms:   submit task
t=20ms:  port.send(message) 1st time
t=25ms:  verify(timeout(1000).times(1)) may pass
t=80ms:  port.send(message) 2nd time (bug)
```

When the contract is **send exactly once**, it is better to await operation/task completion via a `Future`, then verify `times(1)` once no more calls can run. In event-driven systems lacking a completion future, introduce a test seam with clear signaling/synchronization rather than hoping an early `verify` proves cardinality forever.

`timeout(ms)` also does not replace JUnit's `assertTimeout`: one observes mock interactions, while the other bounds execution duration of a block. `assertTimeoutPreemptively` runs the executable on a different thread in JUnit Jupiter, which can break `ThreadLocal`, transaction, or static-mock-scope assumptions of the test thread. Use with extreme care.

## 13. Preventing Tests from Depending on Ordering and Previous Test Data

A test should never require:

- Test A to run first to insert a record.
- Test B to run afterward to clean state.
- Test C to run last to verify no remaining invocations.
- `@BeforeAll` to build a shared mock that every test calls `reset` on.
- A `static` fake repository carrying data from an earlier case.

Wrong example:

```java
static final Map<String, Order> ORDERS = new HashMap<>();

@Test
void testA() {
    ORDERS.put("ORD-1", order);
}

@Test
void testB() {
    assertTrue(ORDERS.containsKey("ORD-1"));
}
```

`testB` passes only if `testA` already ran and reached the write step. Running alone fails.

Fix by creating fixtures inside **the test that uses them**:

```java
@Test
void findsExistingOrder() {
    Map<String, Order> orders = new HashMap<>();
    Order expected = new Order("ORD-1");
    orders.put(expected.id(), expected);

    OrderService sut = new OrderService(orders);

    assertEquals(expected, sut.find("ORD-1").orElseThrow());
}
```

These snippets are illustrative and assume `Order`/`OrderService` in a project have matching constructors and methods. They are not production code from `NotificationService` in section 3.

**Independence does not forbid sharing fixture code.** You can still share helpers or factories to construct identical data, provided each test gets its **own isolated instance/state** rather than depending on leftovers from another test.

## 14. When Tests Fail Only in CI or on Another Machine

A test can be stable when run alone in an IDE yet flake in CI due to differences in:

| Factor | Symptom | Where to Investigate |
| --- | --- | --- |
| CPU/load | Timeouts or `sleep` falls short | Await completion, avoid speed assumptions. |
| Timezone/locale | Wrong date, formatting, or decimal separators | Fixed `Clock`/`ZoneId`/`Locale`. |
| Operating system | File locks, path separators, case sensitivity | Use `Path`/`@TempDir`, never hardcode paths. |
| JDK/test runner | Mockito/JVM instrumentation or test order shifts | Record versions and mock makers, inspect runner. |
| Parallel runs | Contention on shared mock/static/DB state | Isolate state and lock legacy groups when truly needed. |
| Network/DNS | Calls to external systems fail inconsistently | Mock at boundaries in unit tests; isolate integration envs. |
| Ports | `BindException: Address already in use` | Use dynamically allocated ports, always close servers. |
| Shared file/database | Two tests write same data or one's cleanup deletes another's | Distinct fixture IDs, clear transactions/cleanup. |
| Real clock | Tests running near midnight or expiry thresholds | Fixed clock. |
| Unusually high timeouts | Slow CI or deadlock | Inspect thread dumps / hung tasks instead of raising timeouts. |

If failures occur only in the full suite, bisect test groups to find the test **polluting state** before the broken test. A completely valid test can fail because another test left a static mock open or mutated a singleton.

Focus on **failure-triggering order and held resources**, not just the test appearing at the bottom of the stack trace.

## 15. Investigation and Fix-Verification Process

### Step 1 — Capture and Isolate

Save stack traces, seeds or random data if any, JDK, Mockito/JUnit versions, OS, and whether parallel mode was active. Run the failing test alone, with its class, and with suspected groups. When repeating many times is needed, use CI/build-runner repetition features per project workflow; do not write a test calling the SUT repeatedly inside one method and mistake that for reproducing the environment.

### Step 2 — Form a Specific Hypothesis

Examples:

- `Wanted but not invoked` → callback unfinished or wrong mock verified.
- `static mocking is already registered` → unclosed `MockedStatic` scope on that thread.
- `Port already in use` → unclosed server/socket or hardcoded port.
- Passes alone, fails in class → shared static/singleton/mock.
- Fails only in parallel → race on shared state or cleanup.
- Fails across midnight → dependency on wall-clock/timezone.

A hypothesis should lead to an **experiment with observable outcomes**, not random edits.

### Step 3 — Fix the Right Kind of State

| Root Cause | Right Fix |
| --- | --- |
| Premature verify | Await `Future` or completion signal. |
| Unclosed executor | `try/finally` + shutdown + `awaitTermination`. |
| Unclosed `MockedStatic` | `try-with-resources`. |
| Unclosed `MockedConstruction` | `try-with-resources`. |
| Static flag | Restore in `finally`; better yet, inject state. |
| `ThreadLocal` | `remove` on exact worker thread at task boundary. |
| Shared fake/mock | Fresh fixture per test. |
| Shared file | `@TempDir` and isolated paths. |
| Shared DB | Isolated rollback/cleanup, unique IDs, clear transaction semantics. |
| Hidden test order | Remove dependence instead of forcing `@TestMethodOrder`. |

### Step 4 — Verify Across Multiple Conditions

After fixing, verify:

1. Test running alone.
2. Test running with its class.
3. Test running alongside the previously offending group.
4. Full suite.
5. Parallel mode if supported by the project.
6. CI on target JDK/OS.
7. Zero leaked resources or tasks after tests finish.

**Keep a regression test** capturing the original failure mode. For example, if the bug was forgetting to close a session on the exception path, verify `close()` when an exception occurs rather than testing only the happy path.

### Step 5 — Track Instead of "Fix and Forget"

A useful metric is **flaky failure count by root-cause category** (race, timeout, resource, global state, environment) and the count of quarantined/skipped tests. When flakiness recurs, record the same structured evidence to avoid repeatedly patching symptoms.

Never use retries to turn the last attempt green while erasing the first failure signal. If a pipeline requires temporary retries, keep and surface the initial failure alongside the root-cause fix task.

## 16. Common Pitfalls When Maintaining Mockito Tests

| Symptom | Likely Connection | What Not to Do | Fix |
| --- | --- | --- | --- |
| Random `verify` failures | Async work unfinished | Increase `sleep` indefinitely | Await SUT completion. |
| Static mock already registered | Forgot `close()` or overbroad scope | `reset(mock)` | `try-with-resources` for `MockedStatic`. |
| Construction mock hits other tests | Unclosed `MockedConstruction` scope | Re-run until green | Close scope and limit interception. |
| Another test sees flag enabled | Unrestored static/singleton state | Force order with `@TestMethodOrder` | Inject state or restore in `finally`. |
| Fails only in parallel | Shared mutable mock/fixture | Disable all checks | Isolate state, coordinate legacy groups. |
| Test JVM hangs on exit | Live executor/thread | Set huge timeout | Shutdown and await termination, inspect tasks. |
| File cannot be deleted on Windows | Unclosed stream/socket | Skip cleanup | `try-with-resources`, `@TempDir`. |
| `UnnecessaryStubbingException` | Unused stub in shared fixture | Apply class-wide `lenient()` | Place stubs in tests needing them. |
| `PotentialStubbingProblem` | Call data differs from stub | Switch every arg to `any()` | Check contract, mock instance, and data. |
| `WantedButNotInvoked` | Wrong mock/wiring or async race | Verify all other mocks | Check instance and verification timing. |
| "Passes alone, fails in suite" | State pollution from another test | Ignore the group | Find polluting test, close/restore resources. |
| Suite slow after `@DirtiesContext` | Too many Spring context rebuilds | Put `@DirtiesContext` on every class | Dirty only when context state truly mutated. |
| Call counts shift after refactor | Over-verification | Add stricter `times()` | Assert outcome/side-effect contract, drop internal verifies. |
| Retries mask real bugs | Unfixed race or resource leak | Look only at final attempt | Keep failure evidence, add targeted regression test. |

## 17. Practice Exercises

### Exercise A — Find the Race in an Async Test

Given:

```java
sut.sendAsync(new Notification("a@example.test", "Hello"));
verify(port).send(new Notification("a@example.test", "Hello"));
```

Explain why there is no **happens-before** guarantee that the callback ran before verification. Fix by awaiting the returned `CompletableFuture`. Write a `finally` block to shut down the executor if owned by the test.

### Exercise B — Close Static Mock

Given:

```java
MockedStatic<LegacyFeatureFlags> mocked =
        mockStatic(LegacyFeatureFlags.class);

mocked.when(
        () -> LegacyFeatureFlags.enabled("CHECKOUT")
).thenReturn(true);
assertTrue(new FeatureService().canCheckout());
```

Add `try-with-resources`. Explain why `Mockito.reset(mock)` does not replace `close()` on a static mock scope.

### Exercise C — Diagnose a Suite-Only Failure

Test B fails stating a static mock is already registered, yet passes when run alone. Test A runs earlier and leaves an unclosed `mockStatic`. Write the hypothesis, experiment, and fix. Why can this failure depend on which thread the runner assigns?

### Exercise D — Restore Global State

A test enables `GlobalCheckoutMode.maintenance`. Write `try/finally` to preserve the previous value. Then sketch injecting a `BooleanSupplier` to eliminate dependence on static state.

### Exercise E — `ThreadLocal` in a Thread Pool

A worker task sets `TenantContext.CURRENT.set("A")` without removing it. A later task on the same thread observes stale tenant A. Propose cleanup **inside the task on the same thread**, and explain why calling `remove()` on the test thread fails to clear the worker thread.

### Exercise F — Ports/Files and Real Resources

Two integration tests share port 8080 and the same `./output.json` file. Identify two forms of contention. Propose dynamic/ephemeral ports, `@TempDir`, closing servers/streams, and intentional cleanup.

### Exercise G — `MockedConstruction` Does Not Prove the Real Adapter

A test uses `mockConstruction(LegacyHttpClient.class)` to return `ACK` from `send`. State precisely what the test protects and what it fails to prove. Propose refactoring to factory injection or an HTTP adapter integration test when real communication must be verified.

### Exercise H — Build a Flakiness Tracking Checklist

A test fails 2/30 times on CI in parallel mode, never failing in the IDE. Write a minimal report containing JDK, runner, counts, stack trace, related tests, hypothesis, experiment, fix, and verification plan. Never conclude "flakiness is gone" after one passing run.

### Directional Answers

- **A:** Await the future or completion signal; clean up executor in `finally`.
- **B:** `MockedStatic` requires `close`; `try-with-resources` ensures closing even when assertions fail.
- **C:** Test A left a mock scope on a reused thread; fix A, not merely B.
- **D:** Restore static flag in `finally`; better yet, inject per-instance state.
- **E:** `ThreadLocal` is bound per thread; cleanup must run on the worker itself.
- **F:** Ports and files are process/OS-global resources; isolate and close them.
- **G:** Construction mocks test SUT orchestration, not real constructors or HTTP.
- **H:** Preserve evidence and repeat under the failing configuration; separate environment, race, and resource issues.

## 18. Quality and Maintenance Checklist

- [ ] I know whether each test checks outputs, state, exceptions, or side effects.
- [ ] I do not use retries/sleep to mask a failure whose cause is unknown.
- [ ] I record environment, stack trace, reproduction steps, and failure frequency.
- [ ] I verify whether a test depends on other tests, run order, or shared fixtures.
- [ ] I use `Clock.fixed` or deterministic generators when time/randomness is not under test.
- [ ] I await completion via futures/latches instead of guessing timings.
- [ ] I close every `MockedStatic` with `try-with-resources`.
- [ ] I close every `MockedConstruction` with `try-with-resources`.
- [ ] I do not expect static mock scopes to apply automatically across worker threads.
- [ ] I clean up test-owned executors, sockets, streams, and files.
- [ ] I use `@TempDir` instead of hardcoded filenames in shared directories.
- [ ] I restore static/singleton state whenever it cannot yet be removed.
- [ ] I clean up `ThreadLocal` on the exact thread that set it.
- [ ] I do not enable `@TestInstance(PER_CLASS)` or `@TestMethodOrder` to mask dependencies.
- [ ] I avoid sharing mutable mocks or Spring mock beans across parallel tests.
- [ ] I understand `Mockito.reset` and strict stubbing are not real resource-cleanup mechanisms.
- [ ] I use `@ResourceLock` only as temporary coordination when genuine global state exists.
- [ ] I do not treat `verify(timeout(...))` as proof the task finished and will make no further calls.
- [ ] I keep output/side-effect assertions aligned to contracts, avoiding post-refactor over-verification.
- [ ] I verify fixes in isolation, alongside offending groups, across the full suite, and in matching CI.
- [ ] I keep regression tests and preserve initial failure evidence when pipelines retry.

**Conclusion:** Flaky tests typically stem from **wrong observation timing, unclosed resources, or unisolated shared state**. With JUnit Jupiter and Mockito, keep the SUT real, mock only appropriate dependencies, close `MockedStatic`/`MockedConstruction` by scope, clean up executors/ThreadLocals/files, and use completion signals instead of `sleep`. Verify outcomes and side effects against the **business contract**, record reproduction evidence, and re-test under the exact conditions that caused the failure. Doing so makes the suite more trustworthy, cuts down false alarms, and enables refactoring without accidentally hiding real bugs.
