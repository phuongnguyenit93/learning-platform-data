# `@TestInstance` and Its Impact on Reused State

In JUnit Jupiter (JUnit 5), `@TestInstance` determines the **lifecycle of the test class instance**. By default, JUnit creates a new test instance for each test method or invocation (`PER_METHOD`); if you choose `@TestInstance(TestInstance.Lifecycle.PER_CLASS)`, JUnit uses the **same instance** across multiple methods in the test class.

This seemingly small difference directly affects stateful fields: an SUT held in a field, lists of test data, in-memory fakes, counters, caches, spies, captors, or manually created mocks. An independent test can start depending on an earlier test if you switch to `PER_CLASS` without reviewing how fixtures are built and cleaned up.

This lesson belongs to the **JUnit Integration** chapter of the module on practicing test doubles and Mockito to isolate dependencies in Java unit tests. We will compare both lifecycles, integrate `MockitoExtension`, use constructor injection for clear SUT construction, verify business behavior just enough, and avoid brittle tests when refactoring.

## 1. JUnit Jupiter's Two Lifecycle Modes

| Aspect | `PER_METHOD` (default) | `PER_CLASS` |
| --- | --- | --- |
| Number of test instances | New instance for each test execution. | One instance reused across the test class. |
| Fields initialized by the test class | Recreated when the new instance is constructed. | Retain values unless code explicitly reassigns/clears them. |
| `@BeforeEach` / `@AfterEach` | Runs for each test/invocation. | **Still runs** for each test/invocation. |
| `@BeforeAll` / `@AfterAll` | Typically must be `static`. | May be instance methods (non-`static`). |
| Risk of state leaking between tests | Lower for instance fields. | Higher if shared mutable fields exist. |
| Method execution order | Do not rely on order to protect independence. | **Also do not** rely on order. |
| Suitable use case | Regular unit tests, isolated fixtures. | Expensive shared fixtures or when instance-level `@BeforeAll` is needed. |

Explicit declaration:

~~~java
import org.junit.jupiter.api.TestInstance;

@TestInstance(TestInstance.Lifecycle.PER_METHOD)
class IsolatedLifecycleTest {
    // Each test invocation has its own test instance.
}

@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class SharedLifecycleTest {
    // Test invocations share one test instance.
}
~~~

Without the annotation, JUnit Jupiter defaults to `PER_METHOD`, unless the test platform default has been overridden by configuration. Even with `PER_CLASS`, JUnit **does not automatically reset individual fields** before a new test: designing independent fixtures remains the test author's responsibility.

### Visualizing instance creation timing

~~~mermaid
flowchart TB
    subgraph A["PER_METHOD"]
      A1["new TestClass #1"] --> A2["@BeforeEach #1"]
      A2 --> A3["@Test A"]
      A3 --> A4["@AfterEach #1"]
      A5["new TestClass #2"] --> A6["@BeforeEach #2"]
      A6 --> A7["@Test B"]
      A7 --> A8["@AfterEach #2"]
    end
    subgraph B["PER_CLASS"]
      B1["new TestClass #1"] --> B2["@BeforeAll"]
      B2 --> B3["@BeforeEach A"]
      B3 --> B4["@Test A"]
      B4 --> B5["@AfterEach A"]
      B5 --> B6["@BeforeEach B"]
      B6 --> B7["@Test B"]
      B7 --> B8["@AfterEach B"]
      B8 --> B9["@AfterAll"]
    end
~~~

The diagram shows the conceptual sequence when running sequentially. JUnit makes no guarantee that test A runs before B unless ordering is configured; and if parallel execution is enabled, test runs can interleave according to the configuration.

## 2. Which Field State Is Retained?

Consider a test class with fields:

~~~java
private final java.util.List<String> processedIds =
    new java.util.ArrayList<>();

private int successCount = 0;
~~~

Under `PER_METHOD`, each instance starts with an empty `processedIds` and `successCount == 0`. Under `PER_CLASS`, **those exact same fields** can retain data from the first test and be observed by the next test.

An **intentionally problematic** example:

~~~java
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestInstance;

@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class BadSharedFixtureTest {
    private final List<String> published = new ArrayList<>();

    @Test
    void firstScenario() {
        published.add("EVENT-1");
    }

    @Test
    void anotherScenario() {
        // Not guaranteed because the list may have been modified by another test.
        assertTrue(published.isEmpty());
    }
}
~~~

This is not an example to keep as a real test. It demonstrates **dependency on shared state and execution order**: `anotherScenario` can behave differently depending on whether it runs alone or in the suite, in what order, or in parallel.

**Do not patch this with `@TestMethodOrder` just to turn the test green.** Forcing one test to "pave the way" for another usually hides a design flaw. Choosing `PER_METHOD` or explicitly reinitializing fixtures in `@BeforeEach` is the proper fix for independent scenarios.

## 3. Mockito Problem: A Stateful Service

Suppose `ReservationService` uses two external ports: `SeatPort` checks/holds seats and `ReservationPublisher` emits events. The service also tracks a counter of successful holds across the **lifetime of that service instance**.

~~~java
import java.util.Objects;

interface SeatPort {
    boolean hold(String reservationId);
}

interface ReservationPublisher {
    void publish(String reservationId);
}

record ReservationOutcome(boolean accepted, int acceptedSoFar) {}

final class ReservationService {
    private final SeatPort seats;
    private final ReservationPublisher publisher;
    private int acceptedCount;

    ReservationService(SeatPort seats, ReservationPublisher publisher) {
        this.seats = Objects.requireNonNull(seats);
        this.publisher = Objects.requireNonNull(publisher);
    }

    ReservationOutcome reserve(String reservationId) {
        if (reservationId == null || reservationId.isBlank()) {
            throw new IllegalArgumentException("blank reservationId");
        }

        if (!seats.hold(reservationId)) {
            return new ReservationOutcome(false, acceptedCount);
        }

        acceptedCount++;
        publisher.publish(reservationId);
        return new ReservationOutcome(true, acceptedCount);
    }
}
~~~

`ReservationService` is the real SUT. `SeatPort` and `ReservationPublisher` are collaborator interfaces; in production they might talk to a seating system or message broker. In unit tests we replace them with Mockito mocks, calling no real infrastructure.

The `acceptedSoFar` value immediately exposes the risk of reusing a **stateful SUT**. If an SUT is kept across two tests, the second test's `acceptedSoFar` result can be affected by the first test.

## 4. Default Choice: `PER_METHOD` with `MockitoExtension`

In JUnit Jupiter, `@ExtendWith(MockitoExtension.class)` integrates Mockito to initialize `@Mock` fields and manage stubbing/verification across each test invocation's lifecycle. The `@Mock` annotation by itself does nothing without an initialization mechanism.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class ReservationServicePerMethodTest {
    @Mock SeatPort seats;
    @Mock ReservationPublisher publisher;

    private ReservationService service;

    @BeforeEach
    void setUp() {
        service = new ReservationService(seats, publisher);
    }

    @Test
    void holdAcceptedReturnsCountOneAndPublishesEvent() {
        when(seats.hold("R-1")).thenReturn(true);

        ReservationOutcome actual = service.reserve("R-1");

        assertEquals(new ReservationOutcome(true, 1), actual);
        verify(publisher).publish("R-1");
    }

    @Test
    void holdRejectedDoesNotPublishEvent() {
        when(seats.hold("R-2")).thenReturn(false);

        ReservationOutcome actual = service.reserve("R-2");

        assertEquals(new ReservationOutcome(false, 0), actual);
        verifyNoInteractions(publisher);
    }
}
~~~

The test class omits `@TestInstance`, so it uses the **default `PER_METHOD`**. JUnit creates a fresh instance for each test, and `MockitoExtension` initializes the needed mocks. `@BeforeEach` builds a **new SUT** using the current test's two mocks.

Notable points:

- Both tests expect the counter to start at `0` because each has its own SUT.
- `when(...)` lives inside the test that uses it, rather than being scattered across `@BeforeEach`. This prevents extra stubs and avoids `UnnecessaryStubbingException` when strict stubbing is active.
- `assertEquals(...)` checks the business outcome, while `verify(publisher)` or `verifyNoInteractions(publisher)` guards only the significant side effect.
- There is no need for `reset(seats, publisher)` at the end of a test. Separate lifecycles already keep scenarios independent.

### Why shouldn't you instantiate the SUT in `@BeforeAll`?

In `PER_METHOD` mode, `@BeforeAll` is not suitable for building an SUT with per-test state, because it runs **once for the test class**. With `MockitoExtension`, `@Mock` fields are prepared around each test run; **do not assume** mock fields are ready during `@BeforeAll`. The most consistent pattern is building the SUT in `@BeforeEach` or inside each test body.

## 5. Using `PER_CLASS` While Keeping Tests Independent

`PER_CLASS` does not force tests to share business state. You can let JUnit reuse the **test class instance** while recreating the **SUT and mutable fixtures in `@BeforeEach`**.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestInstance;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@TestInstance(TestInstance.Lifecycle.PER_CLASS)
@ExtendWith(MockitoExtension.class)
class ReservationServicePerClassSafeTest {
    @Mock SeatPort seats;
    @Mock ReservationPublisher publisher;

    private ReservationService service;

    @BeforeEach
    void setUp() {
        // Crucial: construct a fresh SUT for every test.
        service = new ReservationService(seats, publisher);
    }

    @Test
    void requestA() {
        when(seats.hold("R-A")).thenReturn(true);

        assertEquals(
            new ReservationOutcome(true, 1),
            service.reserve("R-A")
        );
        verify(publisher).publish("R-A");
    }

    @Test
    void requestB() {
        when(seats.hold("R-B")).thenReturn(true);

        assertEquals(
            new ReservationOutcome(true, 1),
            service.reserve("R-B")
        );
        verify(publisher).publish("R-B");
    }
}
~~~

Both methods expect `acceptedSoFar == 1`. Because `setUp()` runs before **each test**, `service` is replaced with a fresh SUT even though JUnit reuses a single test class instance.

What to understand accurately: `MockitoExtension` manages Mockito's per-test lifecycle, yet **cannot guarantee that arbitrary fields on your test class return to their initial state**. For example, `private final List<String> history`, an in-memory fake, or an SUT you created yourself can persist under `PER_CLASS` if not replaced.

### How to re-establish fixtures cleanly

| Field | Risk Under `PER_CLASS` | Mitigation |
| --- | --- | --- |
| `ReservationService service` with counter | Counter from earlier test remains | `service = new ReservationService(...)` in `@BeforeEach`. |
| `List<Event> emitted` | Old data stays in list | Create a new list or `clear()` if no other thread accesses it. |
| Fake repository with mutable `Map` | Records from previous test affect results | Fresh fake per test or deliberate state reset. |
| Immutable `Clock.fixed(...)` | Usually safe to share | Can be created once if the data is genuinely immutable. |
| Field mock created manually with `Mockito.mock(...)` | Stubbings/interaction history persist if same instance is reused | Create a fresh mock in `@BeforeEach`; do not rely on `reset(...)`. |
| `@Spy` / `@InjectMocks` | Real object may hold state; depends on initialization and reuse | Inspect lifecycle and prefer explicit SUT construction instead of assuming annotations reset business state. |

## 6. Common Pitfall: Constructing the SUT in `@BeforeAll` with `@Mock` Fields

Because `PER_CLASS` permits non-`static` `@BeforeAll`, it is tempting to write:

~~~java
// INTENTIONALLY WRONG example of fixture initialization timing:
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
@ExtendWith(MockitoExtension.class)
class PrematureInitializationTest {
    @Mock SeatPort seats;
    @Mock ReservationPublisher publisher;

    private ReservationService service;

    @BeforeAll
    void initializeOnce() {
        // Do not assume @Mock fields have been initialized
        // by the extension before @BeforeAll runs.
        service = new ReservationService(seats, publisher);
    }
}
~~~

Under `MockitoExtension`'s normal flow, `@Mock` fields are processed within each test's lifecycle; at `@BeforeAll` time they may still be `null`. This example can throw a `NullPointerException` from the constructor before tests even run, or leave stale references behind later.

**Fix:** `@BeforeEach` builds the service using the current test's ready mocks. If you want shared setup in `@BeforeAll`, restrict it to resources **independent of per-test mocks**, such as an immutable configuration or read-only data:

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class SharedImmutableFixtureTest {
    private Clock fixedClock;

    @BeforeAll
    void initializeOnce() {
        fixedClock = Clock.fixed(
            Instant.parse("2026-01-01T00:00:00Z"),
            ZoneOffset.UTC
        );
    }

    @Test
    void usesFixedClock() {
        assertEquals(
            Instant.parse("2026-01-01T00:00:00Z"),
            fixedClock.instant()
        );
    }
}
~~~

This snippet assumes imports for `@Test`, `@BeforeAll`, `@TestInstance`, and `assertEquals` are present in the test file. Its purpose is demonstrating **an immutable configuration created once**, not shared stateful collaborators.

## 7. `@InjectMocks`, `@Spy`, and `@Captor` Under `PER_CLASS`

Mockito provides several annotations:

- `@Mock` marks a collaborator to replace with a mock.
- `@Spy` marks an object whose real code executes for unstubbed methods.
- `@InjectMocks` asks Mockito to attempt constructing or wiring mock/spy dependencies into the SUT.
- `@Captor` marks a captor for collecting arguments during verification.

They **do not alter the test instance lifecycle** chosen by JUnit. `MockitoExtension` opens/closes sessions and processes Mockito annotations across the lifecycle, but that does not equate to a promise that **every application object** is completely reset before each test.

Risky example when a `PER_CLASS` test class holds a mutable SUT field and relies solely on `@InjectMocks`:

~~~java
// Discussion example, not a recommended convention:
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
@ExtendWith(MockitoExtension.class)
class RiskyInjectMocksTest {
    @Mock SeatPort seats;
    @Mock ReservationPublisher publisher;

    @InjectMocks ReservationService service;

    // Do not assume service is recreated and
    // acceptedCount resets to 0 before every test.
}
~~~

`@InjectMocks` is neither a full dependency-injection container nor an object-reset API. If the object already exists, or has mutable fields constructed along another path, reuse/injection behavior depends on field state and Mockito's mechanics. For a stateful SUT, the least surprising approach is:

~~~java
@Mock SeatPort seats;
@Mock ReservationPublisher publisher;
private ReservationService service;

@BeforeEach
void setUp() {
    service = new ReservationService(seats, publisher);
}
~~~

**Spy:** real methods on a spy can mutate state. Do not infer it resets automatically simply because JUnit calls another test method.

**Captor:** `capture()` collects data from verified calls; if you instantiate a captor manually and store it in a `PER_CLASS` field, captured data can persist when reusing that instance. Use a local captor or create a new one in `@BeforeEach`. Even with Mockito-managed `@Captor`, avoid writing tests that depend on capture history from earlier tests.

## 8. Why Isn't `Mockito.reset(mock)` the Default Solution?

Sometimes a `PER_CLASS` test holds a manually created mock in a field:

~~~java
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class SharedMockTest {
    private final SeatPort seats = Mockito.mock(SeatPort.class);

    // Tests share the same mock unless replaced with a fresh instance.
}
~~~

When two tests share a mock, stubbings, recorded calls, and `verify(...)` results can interfere with one another. Calling `Mockito.reset(seats)` is possible, yet it usually hides the root problem of **unnecessary fixture sharing**.

Prefer:

~~~java
private SeatPort seats;
private ReservationPublisher publisher;
private ReservationService service;

@BeforeEach
void setUp() {
    seats = Mockito.mock(SeatPort.class);
    publisher = Mockito.mock(ReservationPublisher.class);
    service = new ReservationService(seats, publisher);
}
~~~

The latter example shows **manual** mock creation, without mixing `@Mock` on those same fields. On every test run, both mocks and the SUT are fresh. When already using `MockitoExtension` and `@Mock`, letting the extension manage mocks while constructing the SUT in `@BeforeEach` is enough.

Avoid using `lenient()` or disabling strict stubbing just to suppress unused-stub errors from shared fixtures. Review test call paths and stub only relevant behaviors.

## 9. `@BeforeEach`, `@AfterEach`, and Test Ordering

### `@BeforeEach` still runs under `PER_CLASS`

A common misconception is that `PER_CLASS` causes `@BeforeEach` to run only once. That is false: `@BeforeEach` still runs before **every test execution**, and `@AfterEach` still runs after every execution. Only `@BeforeAll` and `@AfterAll` are class-wide lifecycle callbacks.

### `@TestMethodOrder` does not cure state leakage

JUnit provides `@TestMethodOrder` and `@Order` when a system genuinely requires ordering. However, independent business tests should never require test A to create state so test B can pass. Such a suite easily breaks when running a single method or when developers add new tests.

If you need to test a **sequence of operations** (reserving once, then reserving a second time), place that entire sequence **inside a single test**:

~~~java
@Test
void twoSuccessfulHoldsInOneScenario() {
    when(seats.hold("R-1")).thenReturn(true);
    when(seats.hold("R-2")).thenReturn(true);

    assertEquals(
        new ReservationOutcome(true, 1),
        service.reserve("R-1")
    );
    assertEquals(
        new ReservationOutcome(true, 2),
        service.reserve("R-2")
    );

    verify(publisher).publish("R-1");
    verify(publisher).publish("R-2");
}
~~~

This snippet belongs in a class where `seats`, `publisher`, and `service` are freshly created for the test as in earlier examples. It intentionally verifies state progression within **one scenario**, rather than chaining two separate tests to build state sequentially.

## 10. Parallel Execution: `PER_CLASS` Makes Shared Mutable State More Dangerous

With JUnit Jupiter parallel execution enabled, tests can access the same mutable fixture under `PER_CLASS`. If two tests concurrently invoke `service.reserve(...)` on a single SUT using `acceptedCount++`, you can hit race conditions or non-deterministic results.

Under JUnit Jupiter's default settings, a test class using `PER_CLASS` does not necessarily execute its test methods concurrently merely because parallel execution is enabled for the project; JUnit has default safety rules, and `@Execution(CONCURRENT)` or related configuration changes concurrency behavior. **Never assume all test executions are sequential** if the codebase enables extensions or custom parallel configuration.

A risky example:

~~~java
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
@Execution(ExecutionMode.CONCURRENT)
class ConcurrentSharedStateTest {
    private final java.util.ArrayList<String> events =
        new java.util.ArrayList<>();

    // Multiple @Test methods may mutate events concurrently:
    // unsafe without synchronization and explicit isolation.
}
~~~

This illustration requires importing `org.junit.jupiter.api.parallel.Execution` and `ExecutionMode` in real code. Do not wrap every test in `synchronized` or `@ResourceLock` just to allow a shared SUT; **per-test isolated fixtures** are almost always simpler and more reliable.

When an external shared resource outside the JVM is truly necessary (such as a test database), manage access, cleanup, and data isolation through appropriate mechanisms. Test instance lifecycle does not equate to the lifecycle or thread safety of external resources.

## 11. `@ParameterizedTest`, `@RepeatedTest`, and `@Nested`

A "test" does not necessarily run only once. JUnit Jupiter provides test templates:

~~~java
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

class ReservationIdValidationTest {
    @ParameterizedTest
    @ValueSource(strings = {"R-A", "R-B", "R-C"})
    void validReservationId(String reservationId) {
        assertTrue(!reservationId.isBlank());
    }
}
~~~

Under `PER_METHOD`, each **invocation** of a parameterized test gets a new instance. Under `PER_CLASS`, invocations can share the test instance and mutable fields. The same applies to `@RepeatedTest`: do not assume each repetition starts with clean fields if the class is `PER_CLASS`.

With `@Nested`, each nested test class has its lifecycle and test instance according to JUnit's rules. Outer-class fields are accessible to nested tests; if the outer class is retained, shared mutable state can affect nested scenarios. Place fixtures at the **lowest** suitable scope, avoiding turning the outer class into a dumping ground for mocks and state across unrelated contexts.

**Tip:** if you need to run the same data set across multiple invocations to verify a business rule, use a parameterized test with independent Arrange steps per invocation. If you need to test a multi-step state machine, combine those steps into one clearly ordered scenario instead of relying on a previous repetition.

## 12. Common Pitfalls When Combining JUnit and Mockito

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Test passes alone but fails when running the whole class | `PER_CLASS` retains mutable fields or a mock/SUT created once. | Construct fresh fixtures in `@BeforeEach`; do not depend on earlier tests. |
| SUT counter does not reset to 0 | SUT is reused across tests. | Use `PER_METHOD` or `new SUT(...)` in `@BeforeEach`. |
| `NullPointerException` inside `@BeforeAll` | Accessing `@Mock` fields before the extension initializes them per test lifecycle. | Move mock-dependent SUT construction down to `@BeforeEach`. |
| `Wanted but not invoked` or unexpected verification count | Wrong mock used, or interaction history remained on a manual mock. | Verify exact mock injected; use fresh mocks per test. |
| `UnnecessaryStubbingException` | Shared stub is unused by some tests. | Stub only inside the test needing that condition. |
| Captor returns data from another scenario | Manually created captor persisted across tests. | Use a local captor or create a fresh one per test. |
| `@InjectMocks` does not yield a clean SUT as expected | Annotation is not a mutable-state reset mechanism. | Construct SUT via constructor in `@BeforeEach`. |
| Test occasionally fails in parallel runs | Shared mutable fields/resources accessed concurrently. | Isolate fixtures, ensure thread safety, or deliberately constrain parallelism. |
| Tests become order-dependent | Test A sets up data for test B. | Combine sequential behavior into one test, or re-establish state per test. |
| Mockito unit test is green, yet real DB/API fails | I/O ports were mocked; real adapters never ran. | Write separate integration/contract tests for adapters. |

Distinguish **test instance lifecycle** from **application and external resource lifecycle**. For example, a DI framework may cache an application context regardless of whether the test instance is new or reused. `@TestInstance` does not automatically reset databases, singleton services, or static fields. In Mockito unit tests, isolating the SUT and test doubles at the constructor boundary keeps control straightforward.

## 13. Practice Exercise

A `PaymentService` accepts `PaymentGateway` and `PaymentStore`. The service maintains an `attemptCount` field that increments on `pay(...)`; the returned result includes status and attempt count. The test class uses:

~~~java
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
@ExtendWith(MockitoExtension.class)
class PaymentServiceTest {
    @Mock PaymentGateway gateway;
    @Mock PaymentStore store;

    private PaymentService service;

    @BeforeAll
    void setUpOnce() {
        service = new PaymentService(gateway, store);
    }

    // Two independent tests verifying two pay methods.
}
~~~

This example is **intentionally flawed by design**; the interfaces and `PaymentService` are types described in the exercise, not a complete standalone Java file.

**Tasks:**

1. Identify two risks of constructing `PaymentService` in `@BeforeAll`: when `@Mock` fields are initialized, and `attemptCount` potentially being shared.
2. Rewrite the class using `@BeforeEach` so each test gets a fresh `PaymentService`.
3. When payment succeeds, use `assertEquals(...)` for the result and `verify(store)` for persistence if required by the contract.
4. When payment is declined, assert the status and verify no persistence happens if the requirement forbids that side effect.
5. Replace one mock with a fake repository backed by a mutable `Map`. Explain how to prevent data from an earlier test leaking into the next test.
6. Explain why `@TestMethodOrder` or `Mockito.reset(...)` is not a default solution.

**Reference skeleton for fixture setup:**

~~~java
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
@ExtendWith(MockitoExtension.class)
class PaymentServiceIndependentTest {
    @Mock PaymentGateway gateway;
    @Mock PaymentStore store;

    private PaymentService service;

    @BeforeEach
    void setUp() {
        service = new PaymentService(gateway, store);
    }

    // Each test stubs only the branch it needs, then calls the real SUT.
}
~~~

This skeleton assumes JUnit/Mockito imports and domain types are defined. For projects without a need for `PER_CLASS`, the simpler choice is to **omit `@TestInstance`** and use the default `PER_METHOD`.

## 14. Checklist Before Choosing `PER_CLASS`

1. **Real reason:** Do you genuinely need instance-level `@BeforeAll` or an expensive shared fixture?
2. **Test class state:** Are there mutable fields that another test could modify?
3. **SUT:** Does each test get a fresh SUT if the SUT holds caches, counters, or sessions?
4. **Mocks:** Is `MockitoExtension` configured properly? Are you avoiding manually creating and reusing the same mock instance across tests?
5. **Spies/fakes/captors:** Are stateful objects recreated or isolated per test?
6. **Stubbing:** Are `when(...)` calls placed inside the tests that actually use them, avoiding unused stubs?
7. **Fixture hooks:** `@BeforeEach` still runs every time; are you misusing `@BeforeAll` to construct objects that depend on mocks?
8. **Order:** Do tests pass when run individually without requiring another test to run first?
9. **Parallelism:** Could shared mutable state cause races under parallel mode or `@Execution(CONCURRENT)`?
10. **Parameterized/repeated/nested:** Do you understand state scope across invocations and nested classes?
11. **Business evidence:** Do assertions check public outcomes, and do verifications guard only truly important interactions?
12. **Integration testing:** Do you distinguish test instance state from databases, static singletons, application contexts, and real adapters?

**References:** [JUnit Jupiter User Guide — Test Instance Lifecycle](https://docs.junit.org/current/user-guide/#writing-tests-test-instance-lifecycle), [JUnit Jupiter — Parallel Execution](https://docs.junit.org/current/user-guide/#writing-tests-parallel-execution), and [MockitoExtension Javadoc](https://javadoc.io/doc/org.mockito/mockito-junit-jupiter/latest/org.mockito.junit.jupiter/org/mockito/junit/jupiter/MockitoExtension.html). Always verify usage against your project's JUnit and Mockito versions.

**Takeaway:** `@TestInstance(PER_METHOD)` creates a fresh test instance for every test execution, isolating instance fields by default. `PER_CLASS` reuses the test instance and therefore **can also reuse mutable state**, even though `@BeforeEach` still runs for every test. `MockitoExtension` does not automatically reset your SUTs, fakes, or arbitrary fields. Prefer isolated fixtures, explicit SUT construction in `@BeforeEach`, and verifying only necessary business effects: that is the foundation for Java unit tests that are readable, independent, and resilient to refactoring.
