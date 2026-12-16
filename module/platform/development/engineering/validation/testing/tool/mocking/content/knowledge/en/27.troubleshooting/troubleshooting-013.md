# Test Passes in Isolation Yet Fails When Running the Full Suite

## 1. Symptom: A Green Isolated Test Is Not Guaranteed Independent

A frequent situation in Java projects is **a `@Test` method passing when run alone, yet failing when running the entire class or full test suite**. Sometimes results even vary with execution order, thread count, developer machine, or CI environment.

~~~text
Running alone:
    Test B ------------------------> PASS

Running the whole class:
    Test A ---> Test B ------------> FAIL

Running suite on CI:
    Test X -----+
                +--> Shared state / resource / thread
    Test B -----+------------------> FAIL or flaky
~~~

This **does not automatically prove Mockito has a bug**. Usually there is a flawed assumption about **test isolation**, **mock lifecycles**, **global state**, **asynchronous tasks**, or **execution environments**. Sometimes the root cause is a concurrency bug in production code that isolated execution simply did not trigger.

For instance, one test sets a static feature flag to `true` without restoring it. Another test assumes the flag defaults to `false`. Running the second test alone starts with the right condition; running after the first test inside the same JVM fails. Another cause: Test A starts an `ExecutorService` without waiting for workers to stop; A's worker keeps calling mocks or mutating state while Test B runs.

In the **Troubleshooting** chapter of module **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING**, this lesson's goal is building an **evidence-based** root-cause process focused on Mockito, test doubles, and JUnit 5. Never fix these by bumping `Thread.sleep`, adding `lenient()`, forcing sequential execution permanently, or replacing every matcher with `any()` without explaining where the failure came from.

After this lesson, you will be able to:

- Classify **order-dependent**, **lifecycle leak**, **concurrency/timing**, and **environment mismatch** errors.
- Spot risks from `static`, singletons, stateful fakes, Spring contexts, and shared resources.
- Manage `@Mock`, `@InjectMocks`, `MockitoExtension`, scoped static mocks, and `openMocks` in the right lifecycles.
- Synchronize before `verify`, shut down executors, and stop workers from outliving tests.
- Write JUnit Jupiter tests **independent of other tests**, using real services and boundary-accurate mocks.
- Reproduce, narrow down, fix, and regression-test to prove the issue is resolved.

## 2. Before Editing Code: Distinguish Four Failure Types

| Failure type | Typical symptom | Primary suspects | How to verify |
| --- | --- | --- | --- |
| **Order-dependent** | B fails when A runs first; B passes alone. | `static` fields, singletons, caches, fakes, system properties, test files. | Re-run pair A→B, flip order, or isolate processes. |
| **Lifecycle leak** | One test creates resources/mock scopes and later tests hit init errors or unexpected interactions. | Unclosed `MockedStatic`/`openMocks`, unstopped executors, shared test fixtures. | Inspect setup/teardown and resources still alive post-test. |
| **Race/timing** | Test passes sometimes, fails sometimes, worse under parallel/CI runs. | Premature `verify`, shared mutable state, unfinished threads/tasks. | Use futures, latches, and deterministic interleaving; never rely on sleep. |
| **Infra/config mismatch** | Passes locally, fails on CI or full suite. | Time zones, locales, DBs, ports, files, thread pools, JVM forks, Spring context, dependency versions. | Compare actual runtime config and resource states. |

A single test can suffer from multiple issues simultaneously. For example, a static cache is **shared state**, while two parallel tests writing to that cache create a **race**. Never jump to conclusions from a single run.

### Facts to Record When Reproducing

1. **Execution scope:** one method, whole class, whole module, or entire repository?
2. **Failure kind:** assertion, verification error, exception, timeout, deadlock, or context initialization failure?
3. **Repeatability:** consistently fails across the whole suite or only intermittently?
4. **Context:** JDK, Mockito/JUnit, parallel settings, JVM fork count, profiles, time zone, environment variables, external resources?
5. **Traces:** which test ran immediately prior, which threads remained alive, and which mock instance did the service actually use?

These are **diagnostic inputs**, not a procedure requiring permanent fixed suite ordering.

## 3. Deliberately Broken Example: A Test That Only Fails After Another Test

The following is an **intentional anti-pattern**. Do not put it into the clean test file in section 7; it exists to show why the symptom happens.

~~~java
import org.junit.jupiter.api.MethodOrderer;
import org.junit.jupiter.api.Order;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestMethodOrder;

import static org.junit.jupiter.api.Assertions.*;

@TestMethodOrder(MethodOrderer.OrderAnnotation.class)
class OrderDependentBadTest {

    static boolean discountEnabled = false;

    @Test
    @Order(1)
    void enablesDiscount() {
        discountEnabled = true;
        assertTrue(discountEnabled);
    }

    @Test
    @Order(2)
    void expectsDefaultConfiguration() {
        assertFalse(discountEnabled);
    }
}
~~~

If `expectsDefaultConfiguration` runs alone in a fresh JVM, `discountEnabled` initializes to `false`, so the test passes. When running the whole class in order A→B, the first test mutates state to `true`, breaking the second test.

**The root cause is not JUnit's default ordering**: the example uses `@TestMethodOrder` merely for reliable reproduction. In real code, assuming tests always execute in a fixed order **is the design flaw**.

### Fix at the Right Boundary

Instead of a global mutable variable:

~~~java
final class DiscountPolicy {
    private final boolean enabled;

    DiscountPolicy(boolean enabled) {
        this.enabled = enabled;
    }

    long priceAfterDiscount(long cents) {
        return enabled ? cents * 9 / 10 : cents;
    }
}
~~~

Each test builds its own policy in Arrange:

~~~java
@Test
void discountEnabled() {
    DiscountPolicy policy = new DiscountPolicy(true);
    assertEquals(900L, policy.priceAfterDiscount(1_000L));
}

@Test
void discountDisabled() {
    DiscountPolicy policy = new DiscountPolicy(false);
    assertEquals(1_000L, policy.priceAfterDiscount(1_000L));
}
~~~

These assertions have no idea which test ran previously. If production genuinely forces global state, **restore the original state** after each test and consider preventing tests that mutate global state from running concurrently. Long-term, **injecting independent config or state objects** is usually far cleaner.

## 4. Common State-Leak Sources Outside Mockito

| State source | Example | Why does running alone pass? | Fix direction |
| --- | --- | --- | --- |
| Writable `static` field | `static Map<String, Result> CACHE` | Fresh JVM has an empty cache; suite reuses state. | Inject per-test caches, avoid global mutable state. |
| Singleton | `ConfigRegistry.getInstance().setMode(...)` | Isolated test sees default mode. | Inject config, controlled reset, or separate processes if mandatory. |
| System properties | `System.setProperty("feature", "on")` | Subsequent test reads value set by prior test. | Save/restore in `finally`; avoid concurrent mutation. |
| Default time zone/locale | `TimeZone.setDefault(...)`, `Locale.setDefault(...)` | Isolated run starts with default setting. | Inject `Clock`/`ZoneId`/`Locale` where needed. |
| Fixed files or directories | Two tests share `output.json`. | Isolated test does not find pre-existing file. | `@TempDir`, unique filenames, explicit cleanup. |
| Database/test schema | Test A inserts without rollback; B assumes empty DB. | Database is clean when running B alone. | Transactions/cleanup, unique IDs, proper integration tests. |
| Fake repository/cache | One fake `Map` shared across `@Test` methods. | Data exists only after another test wrote it. | Fresh fake per test; never put fakes in singletons. |
| Message queue or background consumer | Event from A gets processed while B runs. | No queued events when running B alone. | Queue/key isolation, await processing, cleanup. |
| Thread pool/scheduler | A's worker keeps running and touches shared state. | No worker from A when running B alone. | Per-test executor lifecycle, await completion, shutdown. |

### Saving and Restoring System Properties Properly

When you **cannot yet** replace a global config source:

~~~java
String key = "demo.discount.mode";
String old = System.getProperty(key);

try {
    System.setProperty(key, "test");
    // Run real code and assert under test configuration.
} finally {
    if (old == null) {
        System.clearProperty(key);
    } else {
        System.setProperty(key, old);
    }
}
~~~

This snippet restores state after each test, yet **does not make global mutation safe under parallel execution**. If two tests mutate the property concurrently, they can still overwrite each other. Prefer injecting config rather than forcing sequential suites long-term.

### Clocks and Date-Dependent Data

Instead of:

~~~java
String today = LocalDate.now().toString();
~~~

the service can accept `Clock`:

~~~java
Clock fixed = Clock.fixed(
    Instant.parse("2031-03-04T10:00:00Z"),
    ZoneOffset.UTC);

LocalDate testDate = LocalDate.now(fixed);
assertEquals(LocalDate.of(2031, 3, 4), testDate);
~~~

This requires imports from `java.time`. It avoids tests depending on time zones, wall-clock time, and midnight boundaries. Never try fixing suites with `Thread.sleep` or dynamic CI machine dates.

## 5. Mockito Lifecycle: When Are Mocks Created and Who Owns Them?

Well-isolated tests create **fresh mocks for each `@Test` method**:

~~~java
@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {

    @Mock
    CatalogPort catalog;

    @Mock
    EventSink events;

    CheckoutService service;

    @BeforeEach
    void setUp() {
        service = new CheckoutService(catalog, events);
    }
}
~~~

`MockitoExtension` initializes and manages Mockito mocks for the JUnit Jupiter lifecycle. With default `PER_METHOD` lifecycle, each test gets a new test class instance; `@BeforeEach` constructs a real service using **that test's exact mocks**.

### Do Not Put Shared Stubbings Just for "Convenience"

If every test inherits:

~~~java
@BeforeEach
void setUp() {
    service = new CheckoutService(catalog, events);
    when(catalog.find("A"))
        .thenReturn(new Quote("A", 100L));
}
~~~

then a test checking blank input **never calls `catalog`**, causing the shared stub to be flagged unused and throw `UnnecessaryStubbingException` under strict stubbing. That is a **redundant fixture** mistake, not a reason to enable `lenient()` class-wide.

**Fix:** only instantiate the service in `@BeforeEach`; place stubbings inside the **exact tests exercising that branch**.

### `@InjectMocks` Does Not Turn the SUT into a Mockito Mock

~~~java
@Mock CatalogPort catalog;
@Mock EventSink events;
@InjectMocks CheckoutService service;
~~~

`@InjectMocks` helps instantiate/inject collaborators into `service`, yet `service` remains the **real business object** unless explicitly declared as a spy/mock. `verify(service)` normally causes `NotAMockException`; assert `service`'s outcomes and verify collaborators.

When errors appear only in the full suite, check if any test reassigns a mock field after the service already received injection:

~~~java
// Risk: service still holds oldCatalog, yet the test
// verifies the newly assigned catalog variable.
CatalogPort oldCatalog = catalog;
catalog = mock(CatalogPort.class);
~~~

This easily causes `WantedButNotInvoked` due to **verifying the wrong instance**, even though both are valid Mockito mocks.

### Avoid Sharing Mocks via `static` or `PER_CLASS` Lifecycle

~~~java
// DO NOT share across independent tests:
static final CatalogPort SHARED =
    mock(CatalogPort.class);
~~~

If Test A stubs and verifies `SHARED`, and Test B resets/stubs the same object, results depend on history and execution order. With `@TestInstance(TestInstance.Lifecycle.PER_CLASS)`, instance fields are also shared across methods; combined with parallel execution, risk rises further.

`PER_CLASS` is not broken by itself, yet forces explicit management of shared state. Default **fresh per-test fixtures** are simpler for most Mockito unit tests.

## 6. Mockito Scope Leaks: Static Mocks, Construction Mocks, and Sessions

Mockito has APIs requiring **timely scope closing**.

### 6.1. Static Mocking Must Use `try-with-resources`

Never leave a `MockedStatic<T>` open beyond the test's lifetime:

~~~java
// ANTI-PATTERN: opens scope and forgets close().
MockedStatic<LegacyDay> leaked =
    mockStatic(LegacyDay.class);

leaked.when(LegacyDay::todayUtc)
    .thenReturn("2031-03-04");
~~~

Another test on the **same thread** can fail when reopening a static mock for that class, or observe behavior lingering from the unclosed scope. Mockito static mocking is thread-scoped; re-running a test on a different worker/fork can mask the leak.

Better:

~~~java
try (MockedStatic<LegacyDay> clock =
         mockStatic(LegacyDay.class)) {
    clock.when(LegacyDay::todayUtc)
        .thenReturn("2031-03-04");

    assertEquals("2031-03-04", LegacyDay.todayUtc());
}
// Scope is closed, even if assertions throw.
~~~

The complete example in section 7 includes `LegacyDay` to run this snippet. **Do not use static mocking as a permanent substitute for injecting `Clock`** if the service design can be improved.

### 6.2. Construction Mocking Also Requires Closing

~~~java
try (MockedConstruction<LegacyClient> created =
         mockConstruction(LegacyClient.class)) {
    // Call real service executing new LegacyClient() inside.
    // Instances captured by the scope can be accessed via:
    // created.constructed()
}
~~~

This is an **illustrative** snippet requiring `LegacyClient`, `MockedConstruction` import, and corresponding logic. Just like static mocking, construction mocking is a scoped resource to close, not "globally replacing constructors across the JVM forever".

### 6.3. `openMocks(...)` and `MockitoSession`

When not using the extension, you can write:

~~~java
private AutoCloseable mocks;

@BeforeEach
void init() {
    mocks = MockitoAnnotations.openMocks(this);
}

@AfterEach
void cleanup() throws Exception {
    mocks.close();
}
~~~

This snippet suits tests with `@Mock` fields and appropriate Mockito/JUnit imports. When manually using `MockitoSession`, finish with `finishMocking()` in the matching lifecycle.

**Choose one single management mechanism:** `MockitoExtension` or manual management with cleanup. Using both the extension and `openMocks(this)` unintentionally can reinitialize mock fields, creating two generations of objects where the service holds the old instance while tests verify the new one.

## 7. Self-Contained Example: Designing Order-Independent Tests

The example below uses **Java 17, JUnit Jupiter 5, and Mockito 5**, without Spring, HTTP servers, or databases. The goal is putting **isolated fixtures, branch-specific stubbing, locally stateful fakes, properly closed scopes, and async awaiting before verification** into a class testable independently.

### 7.1. Reference Maven Dependencies

~~~xml
<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>5.11.4</version>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.mockito</groupId>
        <artifactId>mockito-junit-jupiter</artifactId>
        <version>5.15.2</version>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

These version numbers are **pinned examples**, not implying the latest releases. Requires compatible Maven Surefire/JUnit Platform. No build commands were executed while authoring this lesson.

### 7.2. Complete JUnit 5 File

Create `src/test/java/demo/SuiteIsolationTest.java`:

~~~java
package demo;

import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.MockedStatic;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class SuiteIsolationTest {

    record Quote(String sku, long priceCents) {}

    interface CatalogPort {
        Quote find(String sku);
    }

    interface EventSink {
        void sent(String sku, long priceCents);
    }

    static final class CheckoutService {
        private final CatalogPort catalog;
        private final EventSink events;

        CheckoutService(CatalogPort catalog, EventSink events) {
            this.catalog = catalog;
            this.events = events;
        }

        Quote checkout(String sku) {
            if (sku == null || sku.isBlank()) {
                throw new IllegalArgumentException(
                    "SKU không hợp lệ");
            }

            Quote quote = catalog.find(sku);
            if (quote == null) {
                throw new IllegalStateException(
                    "Không tìm thấy báo giá");
            }
            if (!sku.equals(quote.sku())
                    || quote.priceCents() <= 0L) {
                throw new IllegalStateException(
                    "Báo giá không hợp lệ");
            }

            events.sent(sku, quote.priceCents());
            return quote;
        }

        CompletableFuture<Quote> checkoutAsync(
                String sku, Executor executor) {
            return CompletableFuture.supplyAsync(
                () -> checkout(sku), executor);
        }
    }

    // Fake holding real state, scoped solely to one test instance.
    static final class InMemoryCatalog implements CatalogPort {
        private final Map<String, Quote> values = new HashMap<>();

        void put(Quote quote) {
            values.put(quote.sku(), quote);
        }

        @Override
        public Quote find(String sku) {
            return values.get(sku);
        }
    }

    static class PriceFormatter {
        String format(long priceCents) {
            return "VND " + priceCents;
        }
    }

    static final class LegacyDay {
        static String todayUtc() {
            return LocalDate.now(ZoneOffset.UTC).toString();
        }
    }

    static final class ReferenceService {
        String reference(String sku) {
            return sku + "@" + LegacyDay.todayUtc();
        }
    }

    @Mock
    CatalogPort catalog;

    @Mock
    EventSink events;

    CheckoutService service;

    @BeforeEach
    void setUp() {
        // Do not declare stubs in shared setup.
        // MockitoExtension creates fresh mocks per test.
        service = new CheckoutService(catalog, events);
    }

    @Test
    void validCheckoutUsesOnlyItsOwnStubbing() {
        Quote quote = new Quote("SKU-A", 125_000L);
        when(catalog.find("SKU-A")).thenReturn(quote);

        Quote actual = service.checkout("SKU-A");

        assertEquals(quote, actual);
        verify(catalog).find("SKU-A");
        verify(events).sent("SKU-A", 125_000L);
    }

    @Test
    void blankSkuDoesNotUseAnyStubOrExternalPort() {
        assertThrows(IllegalArgumentException.class,
            () -> service.checkout(" "));

        verifyNoInteractions(catalog, events);
    }

    @Test
    void missingQuoteDoesNotEmitEvent() {
        when(catalog.find("MISSING")).thenReturn(null);

        IllegalStateException failure = assertThrows(
            IllegalStateException.class,
            () -> service.checkout("MISSING"));

        assertEquals(
            "Không tìm thấy báo giá", failure.getMessage());
        verify(catalog).find("MISSING");
        verifyNoInteractions(events);
    }

    @Test
    void mismatchedQuoteIsRejectedWithoutEvent() {
        when(catalog.find("SKU-B"))
            .thenReturn(new Quote("WRONG", 10_000L));

        assertThrows(IllegalStateException.class,
            () -> service.checkout("SKU-B"));

        verifyNoInteractions(events);
    }

    @Test
    void nonPositiveQuoteIsRejectedWithoutEvent() {
        when(catalog.find("SKU-C"))
            .thenReturn(new Quote("SKU-C", 0L));

        assertThrows(IllegalStateException.class,
            () -> service.checkout("SKU-C"));

        verifyNoInteractions(events);
    }

    @Test
    void catalogFailureDoesNotEmitSuccessEvent() {
        IllegalStateException offline =
            new IllegalStateException("catalog offline");
        when(catalog.find("SKU-D")).thenThrow(offline);

        IllegalStateException actual = assertThrows(
            IllegalStateException.class,
            () -> service.checkout("SKU-D"));

        assertSame(offline, actual);
        verifyNoInteractions(events);
    }

    @Test
    void explicitlyCreatedMockHasIndependentHistory() {
        CatalogPort another = mock(CatalogPort.class);
        Quote quote = new Quote("SKU-E", 230_000L);
        when(another.find("SKU-E")).thenReturn(quote);

        CheckoutService localService =
            new CheckoutService(another, events);

        assertEquals(
            quote, localService.checkout("SKU-E"));

        verify(another).find("SKU-E");
        verify(events).sent("SKU-E", 230_000L);
        verifyNoInteractions(catalog);
    }

    @Test
    void fakeCatalogKeepsStateOnlyInsideItsOwnInstance() {
        InMemoryCatalog first = new InMemoryCatalog();
        InMemoryCatalog second = new InMemoryCatalog();
        Quote quote = new Quote("SKU-F", 99_000L);
        first.put(quote);

        CheckoutService localService =
            new CheckoutService(first, events);

        assertEquals(
            quote, localService.checkout("SKU-F"));
        assertNull(second.find("SKU-F"));
        verify(events).sent("SKU-F", 99_000L);
        verifyNoInteractions(catalog);
    }

    @Test
    void localSpyDoesNotLeakConfigurationToOtherTests() {
        PriceFormatter formatter =
            spy(new PriceFormatter());
        doReturn("DEMO")
            .when(formatter).format(100L);

        assertEquals("DEMO", formatter.format(100L));
        assertEquals(
            "VND 200", formatter.format(200L));

        verify(formatter).format(100L);
        verify(formatter).format(200L);
    }

    @Test
    void staticMockIsClosedAtEndOfItsScope() {
        ReferenceService references =
            new ReferenceService();

        try (MockedStatic<LegacyDay> day =
                 mockStatic(LegacyDay.class)) {
            day.when(LegacyDay::todayUtc)
                .thenReturn("2031-03-04");

            assertEquals(
                "SKU-G@2031-03-04",
                references.reference("SKU-G"));
            day.verify(LegacyDay::todayUtc);
        }

        // After scope, real method runs again.
        // Do not assert current date equals a fixed date.
        assertTrue(
            references.reference("SKU-G")
                .startsWith("SKU-G@"));
    }

    @Test
    void asyncCheckoutCompletesBeforeVerification()
            throws Exception {
        ExecutorService executor =
            Executors.newSingleThreadExecutor();

        try {
            Quote quote = new Quote("SKU-H", 310_000L);
            when(catalog.find("SKU-H")).thenReturn(quote);

            CompletableFuture<Quote> result =
                service.checkoutAsync("SKU-H", executor);

            // get(timeout) awaits the pipeline including events.sent(...).
            assertEquals(
                quote, result.get(5, TimeUnit.SECONDS));

            verify(catalog).find("SKU-H");
            verify(events).sent("SKU-H", 310_000L);
        } finally {
            executor.shutdownNow();
        }
    }
}
~~~

The file comprises **eleven independent tests**. There are no mutable `static` variables shared across tests, no overly broad stubbings in `@BeforeEach`, and every mock/fake/spy has an explicit scope. In the async test, `result.get(...)` confirms the lambda containing `events.sent(...)` completed before `verify`.

Can run in a Maven project with compatible Surefire and JUnit Jupiter config:

~~~powershell
mvn -Dtest=SuiteIsolationTest test
~~~

The **expected** output is `11 tests, 0 failures, 0 errors` in a compatible Java 17/Mockito environment. This is not an actual build output executed while writing this lesson.

**Do not include `OrderDependentBadTest` from section 3 in the green suite**: it is an example **meant to fail when running the whole class**. It can be tried in an isolated experimental project to observe the symptom before fixing.

## 8. Why Do Proper Tests in the Example Not Depend on the Suite?

### 8.1. Branch-Specific Stubbing Instead of `@BeforeEach`

`blankSkuDoesNotUseAnyStubOrExternalPort` needs zero stubbing. If the fixture declared `when(catalog.find(...))` for all tests, strictness would flag unused stubbing on the validation branch.

Similarly, `missingQuoteDoesNotEmitEvent` only needs `catalog.find("MISSING")` and asserting no event was published. There is no reason to stub `events.sent`, as it is a `void` method that only needs to be checked **was not called** here.

### 8.2. Real Service Receives the Exact Mock

`explicitlyCreatedMockHasIndependentHistory` creates mock `another`, passes **that exact instance** to a new service, and verifies `another`. Field `catalog` created by `MockitoExtension` never participates, so `verifyNoInteractions(catalog)` holds.

Changing `verify(another)` to `verify(catalog)` would typically raise `WantedButNotInvoked`: valid mock, **wrong instance** compared to what the service invoked. That error can be misread as "Mockito lost calls when running the whole suite", when the real cause is wiring.

### 8.3. Stateful Fakes Must Belong to Each Specific Test

The two `InMemoryCatalog` objects in `fakeCatalogKeepsStateOnlyInsideItsOwnInstance` hold separate maps. A stateful fake makes tests more realistic than static `thenReturn`, yet **fakes are not automatically parallel-safe**. Sharing a single `HashMap` fake across multiple tests leaks earlier test entries or introduces races.

### 8.4. Spies and Scoped Static Mocks Are Bounded

The spy on `PriceFormatter` is constructed **inside the test**, never shared in a static field. `doReturn(...)` avoids invoking the real method while setting up the stub.

The static mock opens/closes inside `try-with-resources`. If the scope were forgotten, another test on the same thread could observe the prior stub or fail registering a new static mock for the same class. **Never hold `MockedStatic` as a suite-wide shared resource.**

### 8.5. Async Code Must Have a Completion Point

`asyncCheckoutCompletesBeforeVerification` uses a dedicated executor, awaits `CompletableFuture.get(timeout)`, and only then verifies. If the await is omitted:

~~~java
service.checkoutAsync("SKU-H", executor);

// Unsafe: worker may not have executed yet.
verify(events).sent("SKU-H", 310_000L);
~~~

the test can fail intermittently because verification runs ahead of the worker. If the service launches an additional *fire-and-forget* task outside the returned future, waiting on the main future **still does not guarantee the detached task finished**; expand the completion contract or synchronize the side task separately.

## 9. Diagnostic Table by Mockito/JUnit Message

| Symptom | Cause group worth checking | What **not** to do immediately |
| --- | --- | --- |
| `WantedButNotInvoked` appears only in suite | Wrong instance verified; worker unfinished; branch skipped. | Raise `timeout` endlessly or switch all matchers to `any()`. |
| `TooManyActualInvocations` | Another test shares the mock; leaked worker; service genuinely calls repeatedly. | Add `atLeastOnce()` just to silence the error. |
| `UnnecessaryStubbingException` | Stub in shared setup unused by current branch; wrong flow. | Enable `Strictness.LENIENT` class-wide without finding the extra stub. |
| `PotentialStubbingProblem` | Call arguments mismatch stub under strict stubs; data/branch mismatch. | Disable strictness before inspecting IDs and matchers. |
| `NotAMockException` | Passed real/fake object or SUT to `verify(...)`. | Change matchers; check object type. |
| `NullInsteadOfMockException` | `@Mock` field uninitialized; null holder; wrong lifecycle. | Add `lenient()`; initialize mocks properly. |
| `MockitoException` opening already-registered static mock | Prior scope unclosed on the same thread or mismanaged scope. | Use random resets; close the resource properly. |
| `AssertionFailedError` only in suite | Shared state, input/order/environment differences, or production bug. | Blame Mockito merely because the test contains mocks. |
| `TimeoutException` / deadlock | Tasks waiting on each other, starved executor, uncalled callback, tight timeout. | Add `Thread.sleep`, remove timeouts, or disable the test. |
| Spring context failure or wrong bean verified | Context caching, bean overrides, test profiles, or different bean injected. | Add `@Mock` field assuming Spring auto-replaces beans. |

**Key distinction:** `NotAMockException` and `NullInsteadOfMockException` are problems with **the object passed to Mockito**; `WantedButNotInvoked` is a problem with **interactions on a valid mock**. When running the suite makes the error appear, the cause is usually state/instances changing across lifecycles, not Mockito API behavior changing.

## 10. Controlled Reproduction Instead of Guessing Causes

### Step 1: Preserve the First Failure

Save the test name, stack trace, original exception, and execution configuration. If logs contain multiple failures, locate the **first failure carrying causal weight** instead of chasing cascading failures.

For example, Test A fails teardown forgetting to close a resource; Test B later fails to open a static mock. Fixing only B hides the actual leak source.

### Step 2: Narrow the Scope

With compatible Maven Surefire/JUnit Jupiter, illustrative commands:

~~~powershell
# Run just the suspect class.
mvn -Dtest=SuiteIsolationTest test

# Run just a single method.
mvn '-Dtest=SuiteIsolationTest#validCheckoutUsesOnlyItsOwnStubbing' test

# Run the entire module's tests.
mvn test
~~~

Note that method-filter syntax varies by Surefire/IDE version; do not treat method filtering as proof of isolation if the run still reuses contexts/JVMs or external resources. The purpose is **comparing scopes**.

If you have A and B, try A→B in the same process vs. B alone. For order-dependent failures, look for **resources mutated by A that B depends on**.

### Step 3: Check Parallelism and Forks

Record explicitly:

- Is JUnit Jupiter parallel execution on or off?
- Do tests use `@TestInstance(PER_CLASS)`?
- Does Maven Surefire spawn multiple JVM forks or reuse forks?
- Is a Spring `ApplicationContext` reused across multiple tests?
- Is an external resource (DB/Redis/broker/file/port) shared **across forks**?

Disabling parallel execution **temporarily for diagnosis** can help. If a test fails only with parallelism on, search for mutable state, resource contention, and missing synchronization. **Never treat permanently disabling parallelism as a fix when the system genuinely demands concurrency.**

### Step 4: Eliminate One Hypothesis at a Time

Meaningful experiments:

1. Move mutable fields from `static` to local/per-test and re-run the failing pair.
2. Move stubbings out of `@BeforeEach` and check strictness.
3. Replace shared fake `Map`s with fresh instances per test.
4. Close `MockedStatic`/`openMocks` via scopes and verify resource cleanup.
5. Await `CompletableFuture` before verifying and shut down executors.
6. Give tests unique filenames/keys/rows; inspect database/queue cleanup.
7. Confirm the mock injected into the service is the **exact instance** being verified.

Change **one verifiable cause group at a time** to preserve reasoning clarity. If you change five things and the suite turns green, you will not know which variable actually caused the bug.

### Step 5: Regression Verification After Fixing

Re-run the single test, the suspect pair, the whole class, and the whole suite under a configuration close to CI. If the bug was a race, repeat multiple times under that config and add a test enforcing deterministic interleaving.

Passing multiple times raises confidence yet **does not eternally prove zero races remain**. You must understand the root cause, synchronization constraints, and invariants being protected.

## 11. JUnit Jupiter Parallel Execution and Shared State

JUnit 5 can run tests concurrently when configured. The problem is rarely parallelism itself, but tests accidentally sharing a mutable object:

~~~java
// ANTI-PATTERN:
static final Map<String, Quote> SHARED_QUOTES =
    new HashMap<>();

// Test A writes to SHARED_QUOTES.
// Test B reads assuming the map is empty.
~~~

`HashMap` is unsafe for concurrent updates. Switching to `ConcurrentHashMap` mitigates map corruption races, yet **does not eliminate cross-test data coupling**. Test A still leaves entries affecting Test B.

Preferred solutions:

- Use local fixtures or `@BeforeEach` creating fresh objects.
- Never share mutable mocks/spies/scopes via `static` fields.
- If a shared resource is truly unavoidable, enforce locking rules, key isolation, and explicit cleanup.
- Never rely on JUnit execution order to keep data clean.

### `@ResourceLock` Is Not a Substitute for Design

JUnit Jupiter provides `@ResourceLock` to coordinate tests accessing a declared shared resource. It helps when maintaining legacy global resources that cannot yet be separated, yet **does not reset state automatically**, does not fix business logic, and does not lock resources across separate processes/JVMs.

For external resources like Redis or a database shared across multiple processes, locking inside a single JVM's JUnit run is **insufficient** for cross-process isolation.

## 12. Spring Contexts, Databases, and Files: Test Doubles Do Not Replace Integration Isolation

### Spring Test Context Caching

In Spring Test, tests can reuse an `ApplicationContext` based on configuration. If one test mutates a **stateful singleton bean**, internal cache, or global registry without cleanup, subsequent tests receiving the same context are affected.

Important distinctions:

- Mockito's `@Mock` only creates a mock inside the fixture; it **does not automatically replace** Spring beans.
- When tests run with an `ApplicationContext` and need to swap a bean, use the bean-override mechanism for your framework version, such as `@MockitoBean` in supported Spring Framework releases.
- `@DirtiesContext` can force Spring to discard and rebuild the context after a test, yet is usually **expensive** and should not be used to hide arbitrary state leaks without finding the root cause.

When testing pure service logic, instantiating `new Service(mockDependency)` manually is usually faster and involves far less infrastructure state than booting a full Spring context.

### Database Transactions and Test Data

Suppose Test A inserts `customer_id = "C-1"` without cleaning up, and Test B also uses `"C-1"`. Running B alone against an empty database passes; running after A fails with a unique constraint violation.

A Mockito repository mock **persists no real database state**, so unit tests with mocks do not prove transaction cleanup in integration tests. With real databases, ensure:

- Data created and keyed uniquely per test.
- Explicit rollback/cleanup policies.
- Testing actual commit boundaries (do not abuse test auto-rollback to conclude a service rolls back properly).
- Avoiding shared schemas/rows across parallel forks or workers without coordination.

### File and Network Resources

`@TempDir` gives each test an isolated directory managed by JUnit. For embedded network servers, pick ephemeral dynamic ports, close sockets, and cancel tasks when tests finish. Never hardcode fixed files or ports like `8080` when suites/CI may run concurrently.

## 13. Async Tests and Workers Leaking Between Tests

A classic suite-only failure:

~~~java
// DO NOT DO THIS:
ExecutorService executor =
    Executors.newSingleThreadExecutor();

service.checkoutAsync("SKU-H", executor);

// Test ends without awaiting result or shutting down executor.
~~~

When the next test begins, the worker may still be running. If that worker mutates shared state, writes files, sends events, or invokes mocks reused by another test, outcomes turn flaky.

Controlled approach:

~~~java
ExecutorService executor =
    Executors.newSingleThreadExecutor();

try {
    CompletableFuture<Quote> result =
        service.checkoutAsync("SKU-H", executor);

    Quote quote = result.get(5, TimeUnit.SECONDS);
    assertEquals("SKU-H", quote.sku());

    // Verify after the pipeline under test completes.
    verify(events).sent("SKU-H", quote.priceCents());
} finally {
    executor.shutdownNow();
}
~~~

This snippet assumes catalog stubbing was configured prior to calling async (as in section 7); it is not a standalone test. When workers might ignore interrupts, calling `shutdownNow()` alone **does not guarantee** tasks exited. Depending on the system, add `awaitTermination(timeout, unit)`, proper cancellation, and a clear shutdown protocol.

### Do Not Use `verify(timeout(...))` as Primary Synchronization

`verify(mock, timeout(1000))` helps observe an "eventually" interaction, yet **does not prove the entire pipeline finished**. When a service returns a future encapsulating the logic under test, `get(timeout)` or `join` after a controlled completion mechanism is far clearer.

A `CountDownLatch` signals that execution reached `countDown`, not necessarily that every step **after that point** finished. Place synchronization points exactly where your assertions need guarantees.

## 14. Symptom-Masking Hacks That Keep Bugs Alive

| Hasty workaround | Why it is unreliable | Proper alternative |
| --- | --- | --- |
| Insert `Thread.sleep(500)` before `verify` | Machine speeds and schedulers vary; races remain. | Await future/callback/latch per contract. |
| Repeatedly bump timeouts | Can mask deadlocks or unstopped tasks. | Find where tasks hang and coordinate completion. |
| Add `lenient()` to all stubs | Masks unused stubbing and wrong branches. | Stub locally inside each test needing it. |
| Make all mocks nice/relaxed | Can hide out-of-contract interactions. | Pick appropriate mocks and verify just enough. |
| Call `reset(mock)` between tests on a `static` field | Tests still share instances/state; workers may call during reset. | Create fresh mocks per test. |
| Enable `@TestMethodOrder` suite-wide to "fix" | Locks tests into one fragile order; adding/removing tests breaks it again. | Eliminate cross-test state. |
| Disable parallelism permanently | Only dodges races and slows suites down. | Isolate state, manage resources, synchronize properly. |
| Delete flaky tests | Loses signal on real races or side effects. | Reproduce cause cleanly, fix, and keep regression tests. |
| Add `verifyNoMoreInteractions` on every mock | Makes tests brittle on refactors and fixes no timing bugs. | Verify contract-critical interactions only. |
| Re-run multiple times until green | Never identifies the root trigger. | Reproduce A→B, control environment, measure. |
| Slap `@DirtiesContext` everywhere in Spring tests | Slows suites and leaves external global state unaddressed. | Clean up / isolate the real state source. |
| Replace all `eq(...)` with `any()` | Prevents tests from catching wrong IDs/keys/tenants. | Check actual data and injected instances. |

**Rule:** every change must be backed by an explanation of **why the test passed alone yet failed in the suite**. Until you identify which state, worker, or config changed, you have not truly fixed the bug.

## 15. Practice Exercises

1. **Reproduce order dependence:** place `OrderDependentBadTest` in an experimental project. Run `expectsDefaultConfiguration` alone, then run the whole class ordered via `@Order`. Explain which state is shared.
2. **Fix the fixture:** turn the static discount flag into a fresh `DiscountPolicy` per test. Re-run the same test set and verify order independence.
3. **Clean shared stubbing:** try moving `when(catalog.find("SKU-A"))` into `SuiteIsolationTest`'s `@BeforeEach`. Observe whether the validation test uses it; restore stubs to their proper tests.
4. **Instance identification:** create two Mockito mocks of the same interface, injecting only one into the service. Verify the other mock and explain why the error is not `NotAMockException`.
5. **Stateful fakes:** turn a local fake into a shared `static` fake and add two tests assuming different data. Identify cross-test coupling and restore per-test fake lifecycles.
6. **Close scopes:** remove `try-with-resources` around `MockedStatic` in an experiment and reuse the static class in another test. Analyze how leaked scopes affect subsequent tests on the same thread; restore proper closure.
7. **Annotation lifecycles:** write a JUnit Jupiter class with `@Mock` but no extension/`openMocks`; explain why fields are null. Then add exactly one initialization mechanism.
8. **Async:** remove `result.get(...)` before `verify` and explain why failures turn intermittent. Fix using completion rather than `Thread.sleep`.
9. **Executor cleanup:** add `awaitTermination` with a sensible timeout if workers might linger post-cancellation. Explain why `shutdownNow` is only an interrupt request.
10. **Spring context:** sketch two integration tests mutating a stateful singleton. Identify when to reset the singleton, when to split contexts, and when to eliminate global state.
11. **Database:** design tests creating uniquely keyed rows with cleanup, even across two parallel forks. Which assertions cannot be proven by repository mocks?
12. **Log classification:** map `WantedButNotInvoked`, `UnnecessaryStubbingException`, timeouts, and assertions on leftover files to the first cause group to check.
13. **Regression matrix:** build a results table running B alone, pair A→B, full class, full module, and parallel on/off. After fixing, use that table to explain why the root cause is resolved.

### Checklist Before Reporting a "Suite-Only Bug Fixed"

- Does the **exact same test** pass alone yet fail alongside other tests?
- Did you save the stack trace and environment details from the failure?
- Are there mutable `static` fields, singletons, fakes, caches, or shared resources?
- Does `@BeforeEach` only construct fixtures, avoiding extra stubs and preserving exact instances?
- Are you using **either** `MockitoExtension` or `openMocks` consistently?
- Were all `MockedStatic`, `MockedConstruction`, and sessions closed?
- Are any workers/callbacks/executors from prior tests still running?
- Does `verify` run **after actual completion** of the path under test?
- Do parallelism, `PER_CLASS`, JVM forks, or Spring context caching share state?
- Are databases, Redis, brokers, files, ports, and system properties isolated/cleaned up properly?
- Does the fix eliminate the failure source rather than merely slowing tests down or forcing sequential runs?
- Were the isolated test, failing pair, and full suite verified under identical conditions?

**Completion criteria:** learners identify the four main cause groups behind tests passing alone yet failing in a suite; apply `MockitoExtension`, per-test fixtures, and properly scoped mocks; synchronize async work before verification; and execute an evidence-based reproduce–narrow–fix–regress workflow without hiding bugs behind timing hacks or loose strictness.

**Key takeaway:** a trustworthy unit test must be **independent in data, mocks, time, and resources**. When a test fails only in a suite, look for **what crossed into the current scenario from another test or the environment**: global state, wrong mock instances, unclosed scopes, lingering workers, or external resources. Fix that exact boundary, keep the service real, mock dependencies just enough, and verify only after a clear completion point.
