# Test Outcomes Differ Between IDE, Gradle, and CI Environments

> **Troubleshooting — `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`**  
> A Java unit test may turn green when clicking **Run** in the IDE, turn red when running `gradlew test`, or fail only in CI. With Mockito, the cause is not necessarily the mocking library itself: differences may stem from the **JUnit engine, JDK, classpath, strict stubbing, shared state, file paths, time zone, randomness, executors, or external resources**. This lesson guides evidence-based analysis, reproducing the exact test, and controlling dependencies with mocks/stubs/fakes so the **real SUT** behaves stably across supported environments. The goal is not merely turning CI green once, but finding the root cause so tests stay resilient to refactoring.

## 1. What Does "Different Results" Mean?

Before editing Mockito code, distinguish four cases:

1. **The same test ran yet produced a different result.** For instance, an `assertEquals` fails in CI due to a different date or monetary amount.
2. **The test did not actually run.** The IDE ran the JUnit Jupiter method, while Gradle lacked a test engine, applied a filter, or ran a different test task.
3. **Build results were reused.** Gradle reported `UP-TO-DATE` or `FROM-CACHE`, so green does not prove the test just ran again.
4. **Execution scopes differed.** The IDE ran one method; Gradle ran the whole class; CI ran multiple modules, test forks, or parallel jobs.

Each case requires a completely different diagnostic path. "BUILD SUCCESSFUL" is insufficient if the test task never executed the case under investigation.

### Identification Matrix

| Symptom | Check first | Do not rush to conclude |
| --- | --- | --- |
| IDE green, Gradle red | JDK, test runner, test classpath, `MockitoExtension`, which tests ran. | Mockito behaves differently per tool. |
| IDE red, Gradle green | Did task `test` actually run, cache, filters, JUnit engine, executed test count. | Gradle fixed the bug. |
| Local green, CI red | OS, time zone, file paths, dependency versions, timing. | CI is just too slow. |
| CI alternates red and green on the same commit | Races, randomness, clocks, network, shared state. | Just retry the job. |
| Isolated green, full suite red | `static` state, shared fixtures, test order, parallelism, background tasks. | Test is totally sound since it passes alone. |
| Cannot create mocks in CI | JDK/mock maker, Mockito/Byte Buddy, agent policies, classpath. | Business logic is broken. |

**Minimum evidence** to preserve: Git commit, test class/method, Gradle task, JVM executing tests, first stack trace, executed/skipped test counts, and isolated vs. full-suite outcomes.

## 2. Layers That Can Differ Between IDE, Gradle, and CI

```mermaid
flowchart TD
    A[Same source code and fixture?] --> B[Gradle task / JUnit engine]
    B --> C[Test runtime classpath]
    C --> D[JDK, JVM args, mock maker]
    D --> E[Test lifecycle and parallelism]
    E --> F[OS, locale, timezone, filesystem]
    F --> G[Clock, random, async, external service]
    G --> H[Test actually executes]
```

| Layer | IDE | Gradle | CI |
| --- | --- | --- | --- |
| JDK | Project SDK / test launcher. | Gradle daemon JVM vs. Java toolchain/test worker may differ. | Provisioned runner/container or toolchain. |
| JUnit | IDE may run Jupiter directly. | `Test` task needs engine/source set configured properly. | May invoke `check`, `integrationTest`, or custom tasks. |
| Classpath | IDE model might not be reloaded. | `testRuntimeClasspath` resolved for the project. | Dependency cache/repositories/mirrors may differ. |
| Scope | Single method/class. | Module, task, or `--tests` filter. | Multi-module suite, build matrix, or parallel jobs. |
| Parallelism | IDE-dependent. | Gradle forks + JUnit parallel + SUT threads. | Added resource contention and concurrent CI jobs. |
| Files/environment | Developer workstation. | Configured test worker process/workdir. | Different OS, clean workspace, restricted permissions. |

Do not collapse these layers into one vague excuse like "CI differs from IDE". Change **one variable at a time** and verify whether the symptom persists.

## 3. Reproducing with the Gradle Wrapper

In Windows PowerShell, inside the directory containing the relevant Gradle build:

```powershell
.\gradlew.bat --version

.\gradlew.bat test --tests "com.example.checkout.CheckoutServiceTest" --no-build-cache --rerun-tasks --stacktrace --info
```

On macOS/Linux:

```bash
./gradlew --version

./gradlew test \
  --tests "com.example.checkout.CheckoutServiceTest" \
  --no-build-cache \
  --rerun-tasks \
  --stacktrace \
  --info
```

In a multi-project build, you may need a specific target:

```bash
./gradlew :order-service:test \
  --tests "com.example.checkout.CheckoutServiceTest" \
  --rerun-tasks --stacktrace
```

These commands are **illustrative**; substitute package/module names per your project. They were not executed for this lesson.

| Command/flag | Purpose | Limit |
| --- | --- | --- |
| `--tests` | Selects test class/method within the invoked task. | Does not add a missing JUnit engine. |
| `--rerun-tasks` | Forces task re-execution ignoring up-to-date status. | Does not fix SUT bugs. |
| `--no-build-cache` | Avoids reading/writing Gradle build cache during investigation. | Does not wipe dependency caches or non-Gradle caches. |
| `--stacktrace` | Adds build/task stack traces. | Does not replace JUnit XML/HTML reports. |
| `--info` | Adds build, worker, and test execution details. | Does not synchronize async tasks. |
| `--no-daemon` | Avoids reusing an existing Gradle daemon for that invocation. | Does not disable test forks or JUnit parallel execution. |
| `--max-workers=1` | Limits Gradle worker/task parallelism. | Does not stop threads spawned by the SUT. |

**Note:** `test` is not the only task name. CI may run `integrationTest`, `functionalTest`, `check`, or custom test suites. Always compare the **exact task CI runs**, not just whichever task is convenient locally.

## 4. Proving Tests Were Discovered and Executed

A green label is only meaningful once you confirm the tests actually ran. Check:

- Console output and test counts.
- HTML report typically at `build/reports/tests/test/index.html`.
- JUnit XML typically at `build/test-results/test/`.
- `--tests` filters and Gradle `include`/`exclude` rules.
- JUnit `@Disabled`, `@Tag`, and Gradle/CI tag filters.
- Task `onlyIf`/`enabled`, source sets, and test suites.
- `UP-TO-DATE`, `FROM-CACHE`, or zero tests matching the filter.

Report paths vary with multi-module setups or custom test tasks. Never assume one fixed report path.

### JUnit Jupiter and JUnit Platform

```groovy
tasks.withType(Test).configureEach {
    useJUnitPlatform()
}
```

JUnit 5 test:

```java
import org.junit.jupiter.api.Test;

class PricingTest {
    @Test
    void calculatesPrice() {
        // SUT + assertions
    }
}
```

If someone accidentally imports `org.junit.Test` from JUnit 4 or lacks the matching engine, the IDE and Gradle may **fail to run the same set of tests**. For legacy JUnit 4 tests, configure the Vintage Engine or separate tasks deliberately rather than blindly adding engines to every module.

Errors like "no matching tests" or "0 tests" must be treated as discovery/configuration bugs, not successful business tests.

## 5. The JVM Running Gradle Can Differ from the JVM Running Tests

`gradlew --version` prints Gradle's own Java runtime, yet a project can specify another toolchain:

```groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(Test).configureEach {
    useJUnitPlatform()
}
```

Therefore, when comparing IDE/Gradle/CI, capture the **JDK actually running the test worker**, not merely the terminal's `JAVA_HOME`.

### Safe Diagnostic Inside the Test Worker

```java
import java.nio.charset.Charset;
import java.time.ZoneId;
import java.util.Locale;

System.err.printf(
        "java=%s; vm=%s; tz=%s; locale=%s; charset=%s%n",
        System.getProperty("java.version"),
        System.getProperty("java.vm.name"),
        ZoneId.systemDefault(),
        Locale.getDefault(),
        Charset.defaultCharset());
```

This is a temporary diagnostic log. Add `user.dir`/OS/processor count when relevant. **Never dump all system properties or environment variables**, as they can expose tokens, secrets, and internal credentials.

### Gradle Daemon Properties vs. Test Worker Properties

`org.gradle.jvmargs` configures Gradle's own JVM and does not automatically forward every `-D...` flag to test workers. When tests genuinely need a system property:

```groovy
tasks.withType(Test).configureEach {
    systemProperty "user.timezone", "UTC"
}
```

However, changing the default time zone for the whole test process is suboptimal when business cases involve different zones. A cleaner approach is **injecting `Clock` and `ZoneId`** into the SUT.

## 6. Inspecting Test Runtime Dependencies, Not Just Declarations

Key dependencies to inspect:

| Component | Why it matters |
| --- | --- |
| `junit-jupiter-api` and `junit-jupiter-engine` | Declaring and executing Jupiter tests. |
| `mockito-core` | Creating mocks, stubbing, verification. |
| `mockito-junit-jupiter` | `MockitoExtension` and mock lifecycles. |
| Byte Buddy and related artifacts | Bytecode generation/instrumentation depending on mock maker. |
| Spring Test / Boot test if present | Context proxies, bean overrides, cached contexts, version alignment. |

Use Gradle to inspect the **resolved versions**:

```bash
./gradlew dependencies \
  --configuration testRuntimeClasspath

./gradlew dependencyInsight \
  --dependency mockito-core \
  --configuration testRuntimeClasspath

./gradlew dependencyInsight \
  --dependency byte-buddy \
  --configuration testRuntimeClasspath
```

In multi-module builds, use `:module:dependencies`/`:module:dependencyInsight` and the exact task configuration. Version catalogs, BOMs, constraints, and transitive dependencies can resolve a different runtime version than declared directly. The IDE may also retain a stale model until you **reload/reimport the Gradle project**.

**Never add two Mockito versions to test runtime** to "fix" conflicts. Find why Gradle resolved that version, adjust constraints/dependencies properly, and verify resolution again.

## 7. `MockMaker`/Java Agent: When Changing JDKs Breaks Mock Creation

Possible symptoms (exact wording depends on version):

```text
Could not initialize plugin: MockMaker
Could not initialize inline Byte Buddy mock maker
Cannot mock/spy class ...
Could not instrument class ...
```

Investigation steps:

1. Which JDK actually runs the **test worker**?
2. Do the resolved Mockito/Byte Buddy versions support that JDK?
3. Does the test mock `final` classes/methods, static methods, constructors, or special classes?
4. Are the inline mock maker and instrumentation/agent blocked by the JVM or CI container?
5. Is `mockito-extensions/org.mockito.plugins.MockMaker` configured or does the classpath differ between runners?
6. Which agent mechanism is recommended by the documentation **for your active Mockito/JDK versions**?

In Mockito 5, the inline mock maker is the default on supported environments; newer JDKs print warnings or restrict dynamic agent attachment. Never assume you must add `mockito-inline` or flip a JVM flag across all projects just to silence warnings. **`MockMaker` failures cannot be cured by `lenient()`**, because they happen in the instrumentation layer rather than strict stubbing.

If the SUT can accept a `PaymentPort` interface, mocking that interface has far fewer bytecode requirements than mocking a concrete HTTP client. For unmodifiable legacy code, pick a mock-maker approach matching your exact scope and versions.

## 8. Mockito Lifecycle and Strict Stubbing

A consistent JUnit Jupiter setup:

```java
@ExtendWith(MockitoExtension.class)
class CheckoutTest {
    @Mock PricingPort pricing;
    @Mock PaymentPort payment;

    private CheckoutService sut;

    @BeforeEach
    void setUp() {
        sut = new CheckoutService(pricing, payment);
    }
}
```

`MockitoExtension` creates/manages mocks per test and enforces strictness. Without the extension, `@Mock` fields may remain uninitialized; if another mock is created and wired by mistake, `verify(...)` on the unused mock fails with `WantedButNotInvoked`.

### Do Not Stub Everything in `@BeforeEach`

```java
@BeforeEach
void setUp() {
    // Unsuitable if validation tests never use pricing.
    when(pricing.unitPrice("BOOK"))
            .thenReturn(new BigDecimal("125.00"));
}
```

Validation tests exit before querying the catalog and hit `UnnecessaryStubbingException` when `MockitoExtension` validates at teardown. Fix by placing stubs inside **only the tests that need them**, not enabling `lenient` class-wide.

### Mockito Errors Commonly Mistaken for Environment Differences

| Error | What to investigate |
| --- | --- |
| `UnnecessaryStubbingException` | Fixture has unused stubbing under strictness. |
| `PotentialStubbingProblem` | Invocation arguments mismatch stub under strict stubbing. |
| `WantedButNotInvoked` | SUT skipped the branch, wrong mock instance, or task has not run yet. |
| `NeverWantedButInvoked` | `never()` forbade an interaction that occurred. |
| `NoInteractionsWanted` | `verifyNoInteractions`/`verifyNoMoreInteractions` encountered disallowed invocations. |
| `NotAMockException` | `verify` called on a fake, real object, Spring proxy, or mock from another framework. |
| `InvalidUseOfMatchersException` | Matchers used improperly. |
| `WrongTypeOfReturnValue` | Stub returns wrong type, or certain spy/concurrency scenarios. |

Do not replace every verification with `any()` or `lenient()` just to suppress failures. That can hide the SUT sending wrong IDs, amounts, or requests.

### Matchers and `BigDecimal`

```java
record ChargeRequest(String orderId, BigDecimal amount) { }

assertNotEquals(
        new BigDecimal("250.0"),
        new BigDecimal("250.00"));
```

`BigDecimal.equals` checks scale as well. If fixtures parse amounts under different locales/files, matchers may fail to match. Keep strict equality when scale is part of the contract; when only numeric value matters, use `compareTo(...) == 0` or a targeted `argThat(...)`.

In modern Mockito, `any(ChargeRequest.class)` does not match `null`; `any()` or `nullable(ChargeRequest.class)` works when `null` must be covered. Do not widen matchers when parameters represent critical business constraints.

## 9. When Isolated Tests Pass Yet the Full Suite Fails

Common sources of shared state:

- `static List/Map`, singletons, global registries, or counters.
- Fake repositories/event sinks shared across test methods.
- `@TestInstance(PER_CLASS)` preserving mutable fields across methods.
- `System.setProperty`, `Locale.setDefault`, `TimeZone.setDefault` left unrestored.
- Spring cached `ApplicationContext` holding stateful beans or mocks.
- Unclosed static/construction mock scopes.
- Fixed-name output files never cleaned up.
- Shared external DB/Redis/queues/topics.
- Async workers still running after a test exits.

**Anti-pattern** example:

```java
class StateLeakTest {
    static final List<String> EVENTS = new ArrayList<>();

    @Test
    void first() {
        EVENTS.add("A");
        assertEquals(1, EVENTS.size());
    }

    @Test
    void second() {
        EVENTS.add("B");
        assertEquals(1, EVENTS.size());
    }
}
```

`second()` passes alone, yet fails after `first()`. This is cross-test coupling. Never fix it with `@TestMethodOrder` or arbitrary mock resets. **Create fresh fixtures per test**; if global state must be altered, save and restore it cleanly.

Some real workflows genuinely span multiple steps: combine state-dependent steps into **one workflow test** instead of forcing independent tests to run in order.

## 10. Gradle Parallelism, JUnit Parallelism, and SUT Threads Are Three Distinct Things

Tests can run concurrently at multiple layers:

- Gradle `Test.maxParallelForks`: multiple test worker JVMs.
- JUnit Jupiter parallel execution: multiple tests inside one worker.
- Gradle tasks/module builds running in parallel.
- The SUT spawning its own threads/executors/schedulers.
- CI jobs sharing an external DB or resource.

To **isolate variables while diagnosing**, you can temporarily try:

```groovy
tasks.withType(Test).configureEach {
    useJUnitPlatform()
    maxParallelForks = 1

    systemProperty(
        "junit.jupiter.execution.parallel.enabled",
        "false")
}
```

Combine with `--max-workers=1` if multiple Gradle tasks might share resources. However:

- `maxParallelForks = 1` does not automatically disable JUnit parallelism.
- Disabling JUnit parallelism does not stop threads created by the SUT.
- `--max-workers=1` does not mean only one thread exists across all of CI.
- Turning off concurrency **permanently** masks real race/shared-state bugs.

Once the root cause is reproduced, fix **state isolation or synchronization**, keeping parallel settings aligned with project policy.

## 11. Async: `verify` Executes Before the Worker Completes

A common flakiness source:

```java
CompletableFuture<Receipt> future =
        sut.checkoutAsync(request);

// Worker may not have reached publish yet:
verify(events).publish(any(OrderCreated.class));

Receipt receipt = future.join();
```

In the IDE, an idle CPU lets the callback run before `verify`; on busy CI runners, the test throws `WantedButNotInvoked`. Do not conclude Mockito "occasionally drops invocations".

**Fix at the completion boundary:**

```java
Receipt receipt = future.get(
        2, TimeUnit.SECONDS);

assertEquals("ORD-41", receipt.orderRef());
verify(events).publish(expectedEvent);
```

This holds only when the returned `future` **completes after the event has been published**. If the SUT launches a fire-and-forget task outside that future, define an explicit completion boundary rather than assuming `join/get` awaits everything.

### Inject `Executor` for Exact Control

```java
final class ManualExecutor implements Executor {
    private final Deque<Runnable> jobs =
            new ArrayDeque<>();

    @Override
    public void execute(Runnable task) {
        jobs.addLast(task);
    }

    int pendingCount() {
        return jobs.size();
    }

    void runNext() {
        jobs.removeFirst().run();
    }
}
```

When the test calls `sut.checkoutAsync(...)` without calling `runNext()`, the task sits pending. The test can assert **no side effect has occurred yet**, then run the task and assert the final outcome.

`ManualExecutor` executes sequentially on the test thread, so it **does not test real data races or thread-local propagation**. It is an orchestration-control double, not a full thread pool simulation.

### Why Not Increase `Thread.sleep`?

`Thread.sleep(100)` merely pauses the test thread for 100 ms without guaranteeing the worker finished. Increasing it to 2000 ms slows suites down while remaining flaky under heavy CI load.

`Mockito.verify(mock, timeout(500))` helps in some real async tests, yet still waits in **wall-clock time** and cannot replace synchronization or a manual executor. Nor does it prove no late calls arrive after the timeout window.

### Be Careful During Cleanup

Never call `reset(events)` or `clearInvocations(events)` while another thread may still invoke the mock; that wipes history or makes error output confusing. Wait for tasks to finish or shut down executors cleanly before ending tests.

## 12. Static Mocks, Constructors, and Leaked Scopes

In legacy code, Mockito can intercept static methods or constructors with an appropriate mock maker. Both APIs require **explicit lifecycles**.

### Static Mocks

```java
try (MockedStatic<LegacyIds> ids =
             Mockito.mockStatic(LegacyIds.class)) {

    ids.when(LegacyIds::newId)
            .thenReturn("ID-TEST");

    // Act + Assert executed inside this scope.
}
// Scope closed when leaving try-with-resources.
```

`LegacyIds` is a hypothetical class with static `newId()`. Needs `org.mockito.MockedStatic` and `org.mockito.Mockito` imports.

Mockito static mocks have thread-confined scope semantics. Forgetting to close `MockedStatic` impacts subsequent tests on the same thread. When callbacks run on other threads, **never assume a static mock on the test thread automatically applies to worker threads**.

### Constructor Mocking

```java
try (MockedConstruction<LegacyClient> construction =
             Mockito.mockConstruction(LegacyClient.class)) {

    // Inside scope, SUT may execute new LegacyClient.
    // construction.constructed() inspects created mocks.
}
```

`LegacyClient` is a hypothetical class. This is a tool for testing hard-to-refactor code, not a default substitute for constructor injection.

### When Only CI Reports "static mocking already registered"

Check:

- Was an earlier static mock properly `close()`d?
- Did a test share threads or open a static mock outside `try-with-resources`?
- Did `@BeforeEach` open a static mock while `@AfterEach` failed to run as expected?
- Do local and CI use different mock makers/agents?
- Is legacy static stubbing leaking from an earlier test into a new one?

Never fix by catching and ignoring the exception or calling `reset` on unrelated Mockito mocks.

## 13. Time Zone, Locale, Randomness, and Generated Data

The SUT may contain "hidden" dependencies:

```java
Instant timestamp = Instant.now();
LocalDate today = LocalDate.now();
UUID id = UUID.randomUUID();
double percent = Math.random();
String amountText = String.format("%.2f", amount);
```

These generate different values depending on execution time, time zone, locale, or RNG seeds. Especially when comparing **today's date**, runs around midnight diverge easily.

### Inject `Clock`

```java
Clock fixed = Clock.fixed(
        Instant.parse("2026-03-18T10:15:30Z"),
        ZoneOffset.UTC);

Instant actual = fixed.instant();
```

Production can pass `Clock.systemUTC()`; tests pass `Clock.fixed`. If business rules need local dates, specify an explicit zone and call `LocalDate.now(clock)`. Never depend on the CI machine's `ZoneId.systemDefault()`.

### Inject `UuidSource` or `Supplier<UUID>`

```java
interface UuidSource {
    UUID nextUuid();
}

UUID knownId = UUID.fromString(
        "123e4567-e89b-42d3-a456-426614174000");

when(ids.nextUuid()).thenReturn(knownId);
```

Tests verify IDs stay consistent across entities and events rather than comparing a random UUID against a literal.

### Inject Random Number Sources

```java
when(random.nextInt(21)).thenReturn(10);
```

With `RandomGenerator.nextInt(21)`, the upper bound is exclusive so real generators return `0..20`. Returning `10` exercises percentage calculations deterministically without relying on seeds, and avoids false positives from primitive mocks defaulting to `0`.

### Locale for Formatted Data

```java
String amountText =
        String.format(Locale.US, "%.2f", 12.5);
```

When Vietnamese formatting is required, specify `Locale.forLanguageTag("vi-VN")` or the contract's locale. Never call `Locale.setDefault` in parallel tests without JVM-wide isolation.

### Do Not Treat `Clock.fixed` as a Virtual Scheduler

`Clock.fixed` makes **read timestamps** deterministic; it does not trigger `ScheduledExecutorService` or timers. To test "retry after 5 minutes" without waiting in real time, inject the scheduler and use a virtual-time fake.

## 14. Files, Paths, Encoding, and Operating Systems

A path on Windows may "work" due to a case-insensitive filesystem yet fail on Linux CI:

```java
// Actual file is fixtures/Order.json:
Path path = Path.of("fixtures/order.json");
```

Other variables:

- Working directory differs between IDE and Gradle workers.
- Filename casing mismatches.
- Hardcoded path separators from manual string concatenation.
- Fixture files missing from test resources or omitted from checkout.
- Read/write permissions missing in CI containers.
- Line endings `\r\n` vs. `\n`.
- Default charset varying across JVM/OS/configs.
- Iterating over `HashMap` or directory listings without deterministic order.

### Use JUnit `@TempDir` for Test-Generated Files

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

@Test
void writesUtf8(@TempDir Path dir) throws Exception {
    Path receipt = dir.resolve("receipt.txt");

    Files.writeString(
            receipt, "Đã thanh toán", StandardCharsets.UTF_8);

    assertEquals("Đã thanh toán",
            Files.readString(
                    receipt, StandardCharsets.UTF_8));
}
```

For static test resources, prefer loading via classpath `getResourceAsStream(...)` and verifying the resource exists; never hardcode `C:\Users\...` or assume the IDE always launches from the project root.

**Specify charsets explicitly at read/write sites** whenever byte representation is part of the contract. Do not treat `-Dfile.encoding=UTF-8` as a complete cure for every file path and encoding issue.

## 15. Complete Example: Deterministic Unit Tests in Java 17 + JUnit 5 + Mockito

We build an `OrderService` with four dependency types:

1. **UUID source:** `UuidSource`, instead of calling `UUID.randomUUID()` directly inside the SUT.
2. **Clock:** injected `Clock`.
3. **Executor:** accepts callbacks without running them until triggered by the test.
4. **Data and side-effect ports:** catalog, repository, and publisher are mocked.

The **real** SUT validates inputs, generates IDs, fetches prices, computes totals, saves orders, and publishes events. To ensure tests never vary across IDE/Gradle/CI, `ManualExecutor` runs tasks on the test thread and `Clock.fixed` supplies timestamps.

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.Objects;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.InOrder;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class DeterministicOrderServiceTest {

    static final UUID ORDER_ID = UUID.fromString(
            "123e4567-e89b-42d3-a456-426614174000");

    static final UUID SECOND_ID = UUID.fromString(
            "123e4567-e89b-42d3-a456-426614174001");

    static final Instant FIXED_TIME =
            Instant.parse("2026-03-18T10:15:30Z");

    record PlaceOrder(
            String orderRef, String sku, int quantity) { }

    record StoredOrder(
            UUID id, String orderRef,
            BigDecimal total, Instant createdAt) { }

    record OrderCreated(
            UUID id, String orderRef,
            BigDecimal total, Instant createdAt) { }

    record Receipt(
            UUID id, String orderRef,
            BigDecimal total, Instant createdAt) { }

    interface UuidSource {
        UUID nextUuid();
    }

    interface CatalogPort {
        BigDecimal unitPrice(String sku);
    }

    interface OrderRepository {
        void save(StoredOrder order);
    }

    interface EventPort {
        void publish(OrderCreated event);
    }

    static final class ManualExecutor implements Executor {
        private final Deque<Runnable> pending =
                new ArrayDeque<>();

        @Override
        public void execute(Runnable task) {
            pending.addLast(Objects.requireNonNull(task));
        }

        int pendingCount() {
            return pending.size();
        }

        void runNext() {
            pending.removeFirst().run();
        }

        void runAll() {
            while (!pending.isEmpty()) {
                runNext();
            }
        }
    }

    static final class OrderService {
        private final Executor executor;
        private final Clock clock;
        private final UuidSource ids;
        private final CatalogPort catalog;
        private final OrderRepository repository;
        private final EventPort events;

        OrderService(
                Executor executor,
                Clock clock,
                UuidSource ids,
                CatalogPort catalog,
                OrderRepository repository,
                EventPort events) {
            this.executor = executor;
            this.clock = clock;
            this.ids = ids;
            this.catalog = catalog;
            this.repository = repository;
            this.events = events;
        }

        CompletableFuture<Receipt> placeAsync(PlaceOrder request) {
            // Synchronous validation before scheduling.
            if (request == null
                    || request.orderRef() == null
                    || request.orderRef().isBlank()
                    || request.sku() == null
                    || request.sku().isBlank()
                    || request.quantity() <= 0) {
                throw new IllegalArgumentException(
                        "invalid order");
            }

            return CompletableFuture.supplyAsync(() -> {
                UUID id = ids.nextUuid();
                if (id == null) {
                    throw new IllegalStateException(
                            "missing generated ID");
                }

                BigDecimal unit = catalog.unitPrice(
                        request.sku());

                if (unit == null || unit.signum() < 0) {
                    throw new IllegalStateException(
                            "invalid catalog price");
                }

                BigDecimal total = unit
                        .multiply(BigDecimal.valueOf(
                                request.quantity()))
                        .setScale(2, RoundingMode.HALF_UP);

                Instant timestamp = clock.instant();

                StoredOrder saved = new StoredOrder(
                        id, request.orderRef(),
                        total, timestamp);

                repository.save(saved);

                events.publish(new OrderCreated(
                        id, request.orderRef(),
                        total, timestamp));

                return new Receipt(
                        id, request.orderRef(),
                        total, timestamp);
            }, executor);
        }
    }

    @Mock UuidSource ids;
    @Mock CatalogPort catalog;
    @Mock OrderRepository repository;
    @Mock EventPort events;

    private ManualExecutor executor;
    private OrderService sut;

    @BeforeEach
    void setUp() {
        executor = new ManualExecutor();

        sut = new OrderService(
                executor,
                Clock.fixed(FIXED_TIME, ZoneOffset.UTC),
                ids, catalog, repository, events);
    }

    static PlaceOrder validOrder() {
        return new PlaceOrder("ORD-41", "BOOK", 2);
    }

    @Test
    void task_chua_chay_thi_khong_co_tuong_tac_ngoai() {
        when(ids.nextUuid()).thenReturn(ORDER_ID);

        when(catalog.unitPrice("BOOK"))
                .thenReturn(new BigDecimal("125.00"));

        CompletableFuture<Receipt> future =
                sut.placeAsync(validOrder());

        // Before runNext(): zero business interactions yet.
        assertEquals(1, executor.pendingCount());
        assertFalse(future.isDone());

        verifyNoInteractions(
                ids, catalog, repository, events);

        executor.runNext();

        Receipt actual = future.join();

        assertAll("deterministic receipt",
                () -> assertEquals(ORDER_ID, actual.id()),
                () -> assertEquals("ORD-41", actual.orderRef()),
                () -> assertEquals(
                        new BigDecimal("250.00"), actual.total()),
                () -> assertEquals(
                        FIXED_TIME, actual.createdAt())
        );

        // Entity and event carry identical ID/amount/time.
        ArgumentCaptor<StoredOrder> storedCaptor =
                ArgumentCaptor.forClass(StoredOrder.class);

        InOrder flow = inOrder(repository, events);

        flow.verify(repository).save(
                storedCaptor.capture());

        assertEquals(
                new StoredOrder(
                        ORDER_ID, "ORD-41",
                        new BigDecimal("250.00"),
                        FIXED_TIME),
                storedCaptor.getValue());

        flow.verify(events).publish(new OrderCreated(
                ORDER_ID, "ORD-41",
                new BigDecimal("250.00"),
                FIXED_TIME));
    }

    @Test
    void input_sai_khong_enqueue_va_khong_goi_mock() {
        PlaceOrder invalid =
                new PlaceOrder("ORD-41", "BOOK", 0);

        IllegalArgumentException failure =
                assertThrowsExactly(
                        IllegalArgumentException.class,
                        () -> sut.placeAsync(invalid));

        assertEquals("invalid order", failure.getMessage());
        assertEquals(0, executor.pendingCount());

        verifyNoInteractions(
                ids, catalog, repository, events);
    }

    @Test
    void id_null_dung_truoc_khi_tra_gia() {
        when(ids.nextUuid()).thenReturn(null);

        CompletableFuture<Receipt> future =
                sut.placeAsync(validOrder());

        executor.runNext();

        CompletionException failure = assertThrows(
                CompletionException.class, future::join);

        assertEquals("missing generated ID",
                failure.getCause().getMessage());

        verifyNoInteractions(catalog, repository, events);
    }

    @Test
    void gia_null_khong_luu_va_khong_publish() {
        when(ids.nextUuid()).thenReturn(ORDER_ID);
        when(catalog.unitPrice("BOOK")).thenReturn(null);

        CompletableFuture<Receipt> future =
                sut.placeAsync(validOrder());

        executor.runNext();

        CompletionException failure = assertThrows(
                CompletionException.class, future::join);

        assertInstanceOf(IllegalStateException.class,
                failure.getCause());

        assertEquals("invalid catalog price",
                failure.getCause().getMessage());

        verifyNoInteractions(repository, events);
    }

    @Test
    void repository_loi_khong_publish_event() {
        when(ids.nextUuid()).thenReturn(ORDER_ID);

        when(catalog.unitPrice("BOOK"))
                .thenReturn(new BigDecimal("125.00"));

        IllegalStateException storageFailure =
                new IllegalStateException("disk unavailable");

        doThrow(storageFailure).when(repository)
                .save(any(StoredOrder.class));

        CompletableFuture<Receipt> future =
                sut.placeAsync(validOrder());

        executor.runNext();

        CompletionException failure = assertThrows(
                CompletionException.class, future::join);

        assertSame(storageFailure, failure.getCause());

        verify(repository).save(new StoredOrder(
                ORDER_ID, "ORD-41",
                new BigDecimal("250.00"), FIXED_TIME));

        verifyNoInteractions(events);
    }

    @Test
    void hai_task_duoc_thuc_thi_theo_lich_test() {
        when(ids.nextUuid())
                .thenReturn(ORDER_ID, SECOND_ID);

        when(catalog.unitPrice("BOOK"))
                .thenReturn(new BigDecimal("125.00"));

        CompletableFuture<Receipt> first =
                sut.placeAsync(validOrder());

        CompletableFuture<Receipt> second =
                sut.placeAsync(new PlaceOrder(
                        "ORD-42", "BOOK", 1));

        assertAll("before execution",
                () -> assertEquals(2, executor.pendingCount()),
                () -> assertFalse(first.isDone()),
                () -> assertFalse(second.isDone())
        );

        executor.runNext();

        assertTrue(first.isDone());
        assertFalse(second.isDone());

        executor.runAll();

        assertAll("after execution",
                () -> assertEquals(0, executor.pendingCount()),
                () -> assertEquals(
                        ORDER_ID, first.join().id()),
                () -> assertEquals(
                        SECOND_ID, second.join().id()),
                () -> assertEquals(
                        new BigDecimal("125.00"),
                        second.join().total())
        );

        verify(repository, times(2))
                .save(any(StoredOrder.class));
        verify(events, times(2))
                .publish(any(OrderCreated.class));
    }

    @Test
    void executor_tu_choi_truoc_khi_task_chay() {
        Executor rejecting = task -> {
            throw new RejectedExecutionException("queue full");
        };

        OrderService rejectedService = new OrderService(
                rejecting,
                Clock.fixed(FIXED_TIME, ZoneOffset.UTC),
                ids, catalog, repository, events);

        RejectedExecutionException failure =
                assertThrows(
                        RejectedExecutionException.class,
                        () -> rejectedService.placeAsync(
                                validOrder()));

        assertEquals("queue full", failure.getMessage());

        verifyNoInteractions(
                ids, catalog, repository, events);
    }
}
```

### Why Is This Example Less Dependent on the Environment?

| Nondeterministic source | Injected seam | What is verified |
| --- | --- | --- |
| Real random UUID | `UuidSource` mock. | ID stays consistent across entity, event, and receipt. |
| CI machine clock | `Clock.fixed`. | Timestamps match fixture. |
| Multithreaded executor | `ManualExecutor` fake. | Zero effects before drain, exact result after drain. |
| Pricing data from DB/HTTP | `CatalogPort` mock. | SUT multiplies amounts and validates prices for real. |
| Repository/event broker | Two separate mock ports. | Saves right request, publishes right event, and in right order. |
| Test order/static state | Fresh mocks and fake per test. | No history/queue leaked into other tests. |
| Strict stubs | Stubbings placed inside tests using them. | Validation tests have no unused stubs. |

**Important limitation:** `ManualExecutor` only simulates sequential orchestration; it does not prove thread safety, context propagation, or performance of a real thread pool. Mockito verifying `save`/`publish` once does not prove an external database/broker actually committed; those guarantees belong to integration/contract tests.

## 16. When Causes Lie in External Resources: Stratifying Tests

Not every environment difference is solved with Mockito. External causes include:

- Database or HTTP test servers running locally on a developer machine only.
- Container runtime lacking CI permissions, or services not yet ready.
- Different DNS/proxy/TLS certificates or network policies.
- Network ports already bound by another process.
- CI environment variables/credentials missing or scoped differently.
- Fixture files missing from checkout, or Git LFS data unfetched.
- Build artifacts or generated sources missing due to omitted task dependencies.
- Constrained CI CPU/memory causing integration tests to exceed timeouts.
- Tests accidentally hitting real services instead of mocks or test sandboxes.

### Right Layer, Right Evidence

| Test layer | What should it verify? | Appropriate dependencies |
| --- | --- | --- |
| **Orchestration unit test** | Validation, calculations, branching, issuing right commands. | Mockito mocks for external ports; small stateful fakes. |
| **Integration test** | DB/HTTP adapters, serialization, transactions, schemas. | Lifecycle-managed DB/test server/containers. |
| **Contract test** | Request/response alignment with partner APIs/contracts. | Mock servers or planned sandboxes. |
| **End-to-end** | Workflows spanning multiple real components. | Test environment with readiness, isolation, cleanup. |

If only an integration test failed because a database wasn't running, **do not delete the integration test** or mock out the real adapter just to pass CI. Fix setup/health/readiness. Conversely, a pure unit test should never require real API tokens just to check calculations.

### Timeouts Must Be Meaningful

`Future.get(timeout, unit)` prevents tests from hanging forever; it does not fix races by itself. `Thread.sleep` does not prove a service is ready. For external services, require health/readiness checks and bounded timeouts. For business callbacks, use explicit completion boundaries or fake schedulers/executors.

Retrying a CI job three times until green does not prove a test is stable. It only shows **flakiness still exists**; preserve failure data and fix the root cause.

## 17. Spring Tests and Proxies Can Alter Mockito Verification

A pure unit test:

```java
@ExtendWith(MockitoExtension.class)
class OrderServiceUnitTest {
    @Mock GatewayPort gateway;

    @Test
    void testBusinessRule() {
        OrderService sut = new OrderService(gateway);
        // Act + Assert + Verify
    }
}
```

does not start Spring. However, a `@SpringBootTest` or context test can introduce Spring AOP proxies, bean overrides, and context caching.

### `@Autowired` Does Not Mean Mockito Mock

```java
boolean isMock =
        Mockito.mockingDetails(bean).isMock();
```

If `bean` is an ordinary Spring proxy, `verify(bean)` may throw `NotAMockException`. Verify the **injected Mockito mock dependency**, or write context/integration tests asserting advice effects via public APIs.

### Bean Override Annotations Vary Across Versions

In supported Spring Test versions, `@MockitoBean`/`@MockitoSpyBean` are available; older Spring Boot projects may use `@MockBean`/`@SpyBean`. Never copy annotations from another version without inspecting the dependency graph.

### Context Caching Can Retain State

Spring caches `ApplicationContext` instances for speed. If beans/fakes keep mutable state or mock reset policies misalign, running one class alone differs from the full suite. Steps:

1. Identify which bean retains state and across how many tests.
2. Check your framework version's mock/spy reset policy.
3. Isolate data and avoid using mutable singletons as arbitrary fixtures.
4. Use `@DirtiesContext` only when genuinely needing a fresh context, rather than sprinkling it widely to mask coupling.

## 18. Symptom and Investigation Path Table

| Symptom in IDE/Gradle/CI | Possible cause | Evidence to inspect | Fix direction |
| --- | --- | --- | --- |
| IDE finds test, Gradle misses it | Missing Jupiter engine, filters, wrong source set/task. | Test reports, `useJUnitPlatform`, imports, `--tests`. | Fix runner/test discovery. |
| Gradle passes suspiciously fast | Task `UP-TO-DATE` or from cache. | Task status, executed test counts. | Use `--rerun-tasks` when investigating. |
| `@Mock` is null | Missing extension or improper init. | `@ExtendWith(MockitoExtension.class)`/lifecycle. | Standardize mock setup. |
| `UnnecessaryStubbingException` | Shared stub went unused. | `@BeforeEach` and validation branches. | Stub inside each test. |
| `PotentialStubbingProblem` | Argument mismatch, matcher, data. | `mockingDetails`, request DTOs, `BigDecimal` scale. | Fix input/stub/contract. |
| `WantedButNotInvoked` after async submit | Verified before task finished. | Future completion, executor queue. | Await or use manual executor. |
| `NoInteractionsWanted` in full suite | Setup/prior test triggered invocation, shared mock. | Mock history, `static` fields, global state. | Fresh fixture per test. |
| `NeverWantedButInvoked` | SUT called forbidden method or test matcher is wrong. | "Invoked here" stack trace, branch logic. | Fix SUT or verification. |
| `NotAMockException` | Spring proxy bean or fake is not a Mockito mock. | `mockingDetails(...).isMock()`. | Verify actual mock. |
| `MockMaker`/agent init fail | Mockito/Byte Buddy/JDK versions or agent policy. | Test worker JDK, `dependencyInsight`, mock maker config. | Fix runtime/agent per version. |
| `NoSuchMethodError`/`ClassNotFoundException` | Runtime classpath conflict. | `testRuntimeClasspath`, dependency tree. | Align dependency versions. |
| Price/format differs in CI | Locale, parsing, `BigDecimal` scale. | Locale, fixtures, formatters. | Specify explicit locale and numeric contracts. |
| Date/time differs in CI | Time zone, `Instant.now`/`LocalDate.now`. | Zone, `Clock`, run timestamps. | Inject `Clock`/`ZoneId`. |
| File not found on Linux | Casing/path/workdir/test resources. | Resource URL, filename, directory. | Classpath resources, `@TempDir`. |
| Intermittent timeouts | Races, deadlocks, unready services, or starved resources. | Thread dumps, completion boundaries, external logs. | Synchronize and manage lifecycles. |
| Spring context-only failure | Proxies, bean overrides/resets, cached contexts. | Context config, bean lifecycles. | Separate test layers cleanly. |

**Always read the first exception class and actual invocation site.** One matching symptom alone is insufficient to confirm the root cause.

### Using `mockingDetails` to Inspect Invocations

```java
System.err.println(
        mockingDetails(payment).printInvocations());
```

You can also inspect:

```java
var details = mockingDetails(payment);

boolean isMock = details.isMock();
boolean isSpy = details.isSpy();
int invocationCount = details.getInvocations().size();
```

Do not replace business assertions with low-level metadata checks when `verify(payment).charge(expectedRequest)` expresses the contract directly. Avoid printing sensitive data since request `toString()` output can leak into CI logs.

## 19. Practical Nine-Step Investigation Workflow

### Step 1 — Pin Down Run Identity

Record:

```text
Commit: <git-sha>
Test: com.example.checkout.CheckoutServiceTest#createsReceipt
Gradle task: :order-service:test
IDE runner: JUnit Jupiter
CI job: <job-name>
Test worker JDK: <version/vendor>
First error: <exception-class> at <stack-location>
```

This is a report template, not verified data from any specific project.

### Step 2 — Confirm Executed/Skipped Counts

If one side never ran the test, fix discovery/tasks/filters/caching first. Never compare a "green test" against an "unexecuted test".

### Step 3 — Narrow the Scope

Run **one method → one class → one module test task → entire suite**. If only the full suite fails, focus on shared state/parallelism; if a single method already fails, inspect runtime/data/fixtures immediately.

### Step 4 — Compare Actual Runtimes

Compare:

- Gradle Wrapper/version and task.
- JDK/version/vendor of the **test worker**.
- Resolved Mockito/JUnit/Byte Buddy versions.
- JVM flags and mock maker/agent setup.
- OS, time zone, locale, charset, working directory.
- Gradle forks, JUnit parallelism, and CI concurrency.
- External services, resources, and readiness.

Never print secrets into logs while gathering facts.

### Step 5 — Classify the Failure

- **Discovery:** test never executed.
- **Instrumentation:** mocks could not be created.
- **Stubbing/verification:** wrong matching or lifecycle.
- **Business assertion:** SUT returned wrong outcome.
- **Timing:** callback arrived late / race.
- **Environment:** files/network/services/permissions.

### Step 6 — Fix Nondeterministic Inputs

Use `Clock`, `UuidSource`, `RandomGenerator`, `Executor`, fake repositories, or isolated fixture files wherever nondeterminism enters. Do not "mock everything" when integration behavior is what is actually under test.

### Step 7 — Fix at the Exact Cause

- SUT wrong → fix real logic.
- Test expectation wrong → fix matchers/assertions.
- Build/runner mismatch → fix toolchain/engine/classpath.
- Shared state → isolate fixtures.
- Async race → control executor or await proper completion.
- Missing external service → fix test setup/readiness.

### Step 8 — Re-Run Under the Previously Failing Conditions

Keep the same task and fork/JDK settings to prove the failure no longer reproduces in the failing environment. For flaky tests, repeat enough runs for a reliable signal rather than trusting one pass.

### Step 9 — Keep Meaningful Regression Tests

Tests should assert **real SUT outcomes**, critical external side effects, and forbidden behaviors. Never lock down every helper or read count unless part of the contract.

## 20. Quick-Fix Hacks to Avoid

| Approach | Why it fails | Alternative |
| --- | --- | --- |
| Bumping `Thread.sleep(100)` to 2 seconds. | Slows tests, still guarantees no completion. | Await futures or use a manual executor. |
| Adding `@TestMethodOrder` suite-wide. | Hides test-order dependencies. | Isolated fixtures and state cleanup. |
| Enabling `lenient()` class-wide. | Masks useful unused-stub and mismatch signals. | Stub locally and fix arguments. |
| Calling `reset(mock)` before `verifyNoInteractions`. | Wipes evidence of bad interactions. | Fix the SUT/fixture. |
| Replacing `eq(expected)` with `any()`. | Requests with wrong IDs/amounts pass falsely. | Keep matchers strict per contract. |
| Disabling parallelism across all CI and calling it fixed. | Can mask active race conditions. | Isolate state, synchronize properly. |
| Retrying CI jobs until green. | Flakiness persists underneath. | Collect evidence and fix timing/state. |
| Hardcoding dev-machine file paths. | CI differs in OS/user/workdir. | Classpath resources and `@TempDir`. |
| Adding multiple Mockito/Byte Buddy versions. | Makes classpath conflicts harder to untangle. | Resolve the dependency graph cleanly. |
| Adding random JVM agent flags. | May violate policies and hide version drift. | Follow docs for your Mockito/JDK versions. |
| Mocking the SUT to avoid failures. | Business logic stops executing. | Mock collaborators, call real SUT. |
| Ignoring tests just because IDE is green. | Loses regression coverage. | Compare runners and reproduce via wrapper. |

## 21. Consistency Checklist for Tests

1. **Same commit** and exact test ID across IDE, Gradle, and CI.
2. **Check executed/skipped test counts**, avoiding comparison against skipped tasks.
3. **Use Gradle Wrapper**, invoking the exact task/module.
4. **Verify JUnit Platform/engine/filters**.
5. **Know the test worker's JDK**, not just the Gradle daemon JDK.
6. **Confirm resolved Mockito, `MockitoExtension`, Byte Buddy**.
7. **Ensure mock maker and agent** match the JVM environment.
8. **Real SUT receives the right mocks**, never mocking the method under test.
9. **Consistent JUnit/mock lifecycle**.
10. **Stub inside tests that need them**, avoiding redundant fixtures.
11. **Matchers, DTO equality, `BigDecimal` scale, `null`** match the contract.
12. **No accidental sharing of mutable static/fake/mock state**.
13. **Restore System properties, locale, time zone** if modified.
14. **Control `Clock`, UUIDs, randomness** whenever they affect outcomes.
15. **Async tasks complete** before verifying final outcomes.
16. **Distinguish Gradle forks, JUnit parallel, and SUT threads**.
17. **Never use sleep instead of completion guarantees**.
18. **Portable resource files/casing/paths/charsets/newlines**.
19. **Unit tests require no real DB/network/secrets** when outside scope.
20. **Integration tests** manage service readiness and cleanup.
21. **Never reset/clear invocations to hide Mockito failures**.
22. **Never lock auxiliary interactions** with blanket `verifyNoMoreInteractions`.
23. **Logs never expose secrets/PII**.
24. **Fixes verified in the previously failing environment**, not only the IDE.
25. **Regression tests protect key outcomes and side effects**, staying resilient on refactors.

## 22. Practice Exercises

### Exercise A — Gradle "Green" with Zero Tests Executed

A class uses `org.junit.jupiter.api.Test`; the IDE runs it yet Gradle finds zero tests. Check `useJUnitPlatform()`, engines, tasks, source sets, and `--tests`. Confirm via test reports before calling it successful.

### Exercise B — Unused Stub in Validation Test

Stub pricing in `@BeforeEach`, then write an invalid-input test that never calls the catalog. Explain `UnnecessaryStubbingException` and move the stub into tests that actually fetch prices without enabling `lenient` class-wide.

### Exercise C — Passes Alone, Fails in Suite

Write a fake event store backed by a `static List` and two tests that both append items. Analyze why the second test fails in the suite; fix by creating a fresh fake per test.

### Exercise D — Race Inside `verify`

Use `CompletableFuture.supplyAsync(...)` with a real executor and verify events right after submitting. Explain the flakiness. Fix using a manual executor or awaiting the future at the proper completion boundary.

### Exercise E — Time Zone and Locale

Write a test calling `LocalDate.now()` and `String.format("%.2f", ...)` without injecting clock/locale. Switch hypothetical environments and record differences. Fix with injected `Clock.fixed` and `Locale`.

### Exercise F — Mock Maker Fails to Initialize on Newer JDK

Only CI reports an inline mock maker failure. Build a checklist covering the **test worker** JDK, resolved Mockito/Byte Buddy, agent policies, and target classes. Do not try `lenient()` to fix instrumentation.

### Exercise G — Reproducible Bug Report

Draft a record containing:

```text
Commit:
Test FQN + method:
IDE runner/JDK:
Gradle task/wrapper/test worker JDK:
CI job/image:
Mockito/JUnit/Byte Buddy resolved:
Test executed/skipped:
First exception + invocation site:
Run individually vs full suite:
Parallel configuration:
Clock/locale/path/external prereqs:
Minimal reproduction:
Fix + rerun evidence:
```

Do not put tokens, credentials, or real customer data in the report.

## 23. Self-Check Questions

**1. Do IDE and Gradle both reporting green suffice to prove they ran the same tests?**  
No. Check test IDs, tasks, engines, and executed counts; a task may have been skipped or marked up-to-date.

**2. Does `gradlew --version` reliably tell you which JVM runs tests?**  
No. Java toolchains/test workers can differ from the Gradle daemon JVM.

**3. What does a test passing alone yet failing in the full suite suggest?**  
Shared mutable state, test-order dependence, parallelism, or lingering background tasks.

**4. Why doesn't `Thread.sleep` properly cure races?**  
Fixed delays do not guarantee callbacks finished; await actual completion or control the executor.

**5. What does `UnnecessaryStubbingException` typically relate to?**  
Unused stubs under strict stubbing. Fix fixtures/stubbings instead of disabling strictness suite-wide.

**6. What should you inspect on `PotentialStubbingProblem`?**  
Invocation arguments, overloads, matchers, and actual data compared with stubbings.

**7. What should you check if `@Mock` is null?**  
`MockitoExtension`, annotation initialization, and lifecycle—not only Mockito version.

**8. Is a mock maker failing on another JDK a checkout business logic bug?**  
Not necessarily. Check Mockito/Byte Buddy/JDK/agent/mock maker first.

**9. Does `BigDecimal("250.0")` equal `BigDecimal("250.00")`?**  
No, due to differing scales; pick comparisons per contract.

**10. Does `any(ChargeRequest.class)` match `null`?**  
In modern Mockito, no. `any()`/`nullable(...)` cover `null` when needed.

**11. Why can `verifyNoInteractions` fail even when Act never called the mock?**  
A fixture/`@BeforeEach` or another test may have invoked the shared mock.

**12. Does `maxParallelForks = 1` turn off JUnit Jupiter parallelism?**  
Not automatically; those are two separate layers.

**13. Does `--max-workers=1` stop SUT threads?**  
No. It limits Gradle workers/tasks, not application executors.

**14. Is `@TestMethodOrder` a general fix for state leaks?**  
No. Unit tests should isolate state; only use ordering when ordering itself is under test.

**15. Does `Clock.fixed` automatically fire scheduled tasks?**  
No. It only provides timestamps; schedulers must be controlled separately.

**16. Why should `MockedStatic` use `try-with-resources`?**  
To close the scope cleanly and prevent static mocking from leaking to other tests on the same thread.

**17. Is `--no-build-cache` enough to force every test task to re-run?**  
No. When investigating, add `--rerun-tasks` and inspect reports.

**18. Why might a path test pass on Windows yet fail on Linux?**  
Case sensitivity, working directory, path separators, or missing resources.

**19. Does `verify(payment).charge(any())` prove the payment request carried the right amount?**  
No. Use an expected DTO or captor to verify amount/order ID.

**20. Is a Spring `@Autowired` bean always a Mockito mock you can verify?**  
No. It may be a Spring proxy or real bean; inspect the object and use the right tool.

**21. Does CI passing after three retries mean a flaky test is fixed?**  
No. The test likely still depends on timing/state and will fail again.

**22. Why read the dependency graph instead of only `build.gradle`?**  
Because transitive dependencies, BOMs, and constraints can resolve runtime versions different from direct declarations.

**23. When is increasing a timeout appropriate?**  
When completion boundaries, resources, and timeout policies are clear—never to mask races, deadlocks, or missing services.

**24. Why shouldn't you enable `lenient()` just to turn Gradle green?**  
It can hide unused stubs and argument mismatches, letting real defects slip past tests.

**25. What is the most important diagnostic rule?**  
**Same test, verified runtime, controlled data; read the first failure and isolate one variable at a time.** Never substitute retries, sleeps, resets, or deleted assertions.

**Conclusion:** Java/Mockito tests producing different outcomes across IDE, Gradle, and CI typically stem from **runners, JDKs, dependency graphs, strictness, lifecycles, shared state, OS differences, or execution timing**. Start by confirming tests actually ran, reproducing with the Gradle Wrapper, verifying the test worker's JDK, inspecting resolved Mockito/JUnit/Byte Buddy versions, and checking inputs/fixtures/timing. Use `Clock`, `UuidSource`, `Executor`, mocks, or fakes at the right boundaries so the **real SUT** executes deterministically, asserting outcomes and verifying key side effects. The goal is regression tests **reproducible across all supported environments and resilient to refactoring**, not a one-time green CI build.
