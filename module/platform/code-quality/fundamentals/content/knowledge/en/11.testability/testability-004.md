# Reducing Global State and Order Dependencies

> **Chapter:** Testability  
> **Module:** CODE_QUALITY_FUNDAMENTALS — Understanding the properties that determine whether source code is reliable, understandable, and easy to change.

A Java test can pass when run in isolation, yet fail when run alongside other tests. Changing execution order, enabling parallel runs, or moving to a CI machine can yield different outcomes. This phenomenon is often called a *flaky test* when results vary even though the code and expected inputs remain unchanged. One major cause is that the test depends on **mutable state outside its own scope**, or implicitly assumes another test will run before it.

For example, test A changes the free-shipping threshold in a `static` variable; test B assumes the initial threshold has not been altered. Run alone, B passes. When A runs before B, B can fail. The issue is not that JUnit "ran in the wrong order," but that **the two tests are not truly independent**.

High **testability** means we can set up required inputs and state, execute behavior, and observe results reliably, with few hidden dependencies on the environment or execution history. Reducing mutable global state and reducing order dependencies are two key ways to achieve this.

After this lesson, you will be able to:

- Identify shared state that causes tests to interfere with one another.
- Distinguish shared immutable data from mutable global state.
- Refactor a Java policy from a `static` variable to configuration passed via constructor.
- Control clocks, data, resources, and side effects so tests are independent and reproducible.
- Assess accurately when resetting state, pinning test order, or running sequentially is a temporary workaround rather than a root fix.

## 1. What Does Order-Independent Testing Mean?

A test should be able to run **alone**, **with the full suite**, and **after any other test** while still checking the same requirement. That does not mean two runs must always pass: if the system has a real bug, the test must fail consistently. The goal is that **results depend on the behavior under test, not on the history of other tests**.

Model of a reliable test:

```text
Set up isolated data and dependencies
              |
              v
     Invoke behavior under test
              |
              v
    Verify outcome / side effects
              |
              v
  Release resources or isolate data
```

You can think in terms of **Arrange – Act – Assert**:

1. **Arrange:** build all preconditions and dependencies completely.
2. **Act:** execute the behavior.
3. **Assert:** verify outcomes, exceptions, and observable state.

If the Arrange phase sets up only half the conditions and relies on another test to prepare the rest, the test has an **order dependency**.

| Characteristic | Independent Test | Order-Dependent Test |
| --- | --- | --- |
| Initial data | Explicitly created or configured for this test | Assumes another test already created it |
| Configuration | Passed in or scoped to the test | Reads a global variable altered by another test |
| Time | Uses a controllable clock or explicit time conditions | Depends on when the machine runs |
| Outcome | Has the same meaning under defined conditions | Changes with run order, machine, or history |
| Cleanup | Resources are managed with discipline | Data and state leak into subsequent tests |

**Order independence** differs from **having no side effects**. Testing a method that writes to a database can still be independent if each test owns its own data and cleans up within the proper scope.

## 2. Where Does Global State Commonly Hide?

In Java, shared state is not just `public static` fields. Any mutable data unintentionally shared across calls or tests needs scrutiny.

| State Source | Example | Why Does It Cause Hidden Coupling? |
| --- | --- | --- |
| Mutable `static` fields | `static int retryLimit` | One test alters it and other tests in the same JVM see it |
| Stateful singletons | Singleton caches or counters | Callers share the same instance and history |
| Shared collections | Mutable `static final Map` via `put()` | `final` only fixes the reference, not the contents |
| JVM and environment properties | `System.setProperty(...)`, `Locale.setDefault(...)`, `TimeZone.setDefault(...)` | Changes can affect code elsewhere in the same process |
| Uncontrolled clocks or randomness | `Instant.now()`, unsourced random values | Results depend on wall-clock time and external sequences |
| External resources | Shared database tables, queues, fixed file paths | One test writes or deletes data used by another |
| Application-level state | Singleton beans, session caches, in-memory feature flags | All tests sharing the context observe side effects |
| Background tasks | Running threads, timers, callbacks | Test results vary with task completion timing |

A **global yet immutable** value does not automatically cause trouble. For example:

```java
private static final long STANDARD_SHIPPING_FEE_VND = 30_000L;
```

This primitive constant does not change during test execution and is generally safe to share. Conversely:

```java
private static final Map<String, Integer> COUNTERS = new HashMap<>();
```

The `COUNTERS` reference is `final`, yet the `HashMap` contents remain mutable. It can leak state across tests and is not safe under concurrent updates from multiple threads without proper synchronization.

**Not every `static` must be deleted.** Ask: *can this value change, who owns changing it, how long does it live, and do callers recognize it as a dependency?*

## 3. Classic Failure Example: Test A Alters Test B's Outcome

Suppose an illustrative policy: standard shipping fee is **30,000 VND**, waived if order subtotal after discount reaches a configurable threshold.

### 3.1. Implementation with Mutable `static` State

```java
public final class LegacyShippingFee {
    private static long freeShippingThresholdVnd = 500_000L;

    private LegacyShippingFee() {
    }

    public static void setFreeShippingThresholdVnd(long thresholdVnd) {
        if (thresholdVnd < 0L) {
            throw new IllegalArgumentException("Negative threshold");
        }
        freeShippingThresholdVnd = thresholdVnd;
    }

    public static long calculateVnd(long subtotalAfterDiscountVnd) {
        if (subtotalAfterDiscountVnd < 0L) {
            throw new IllegalArgumentException("Negative subtotal");
        }
        return subtotalAfterDiscountVnd >= freeShippingThresholdVnd
                ? 0L
                : 30_000L;
    }
}
```

`calculateVnd(...)` takes a single parameter, yet its actual outcome also depends on **the threshold stored in a global variable**. That value could have been changed by any earlier caller.

Two tests illustrate the issue:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class LegacyShippingFeeTest {
    @Test
    void promotionCanRaiseFreeShippingThreshold() {
        LegacyShippingFee.setFreeShippingThresholdVnd(600_000L);

        assertEquals(30_000L, LegacyShippingFee.calculateVnd(550_000L));
    }

    @Test
    void defaultThresholdMakesFiveHundredThousandFree() {
        assertEquals(0L, LegacyShippingFee.calculateVnd(500_000L));
    }
}
```

If the second test runs in a fresh JVM with the initial 500,000 VND value, it passes. If the first test raises the threshold to 600,000 VND beforehand, the second test fails. JUnit 5 does not guarantee that two tests in this class will always run in source-file order, so even "usually passes locally" does not prove independence.

Notable issues:

- Calling `setFreeShippingThresholdVnd(...)` alters the semantics of **subsequent** `calculateVnd(...)` calls in the same JVM.
- The test does not declare all its inputs: the threshold is hidden in global state.
- Running a single test alone does not catch order dependencies.
- If two tests run in parallel, unsynchronized reads/writes to a shared `long` field also introduce visibility and state-consistency risks across threads.

Do not "fix" the second test by assuming a fixed order. What needs improvement is **state ownership and how configuration is passed**.

## 4. Replacing Implicit Dependencies with Explicitly Passed Data

If the threshold configures a policy calculation, make it data owned by a concrete policy object rather than a freely mutable shared variable.

### 4.1. Defining an Immutable Policy

```java
// ShippingPolicy.java
public final class ShippingPolicy {
    private final long freeShippingThresholdVnd;
    private final long standardShippingFeeVnd;

    public ShippingPolicy(
            long freeShippingThresholdVnd,
            long standardShippingFeeVnd) {
        if (freeShippingThresholdVnd < 0L || standardShippingFeeVnd < 0L) {
            throw new IllegalArgumentException("Negative shipping values");
        }
        this.freeShippingThresholdVnd = freeShippingThresholdVnd;
        this.standardShippingFeeVnd = standardShippingFeeVnd;
    }

    public long freeShippingThresholdVnd() {
        return freeShippingThresholdVnd;
    }

    public long standardShippingFeeVnd() {
        return standardShippingFeeVnd;
    }
}
```

Two `final` fields hold primitive values with no setters, so each `ShippingPolicy` instance holds a stable configuration after construction.

### 4.2. Passing the Policy via Constructor

```java
// ShippingFeeCalculator.java
import java.util.Objects;

public final class ShippingFeeCalculator {
    private final ShippingPolicy policy;

    public ShippingFeeCalculator(ShippingPolicy policy) {
        this.policy = Objects.requireNonNull(policy, "policy");
    }

    public long calculateVnd(long subtotalAfterDiscountVnd) {
        if (subtotalAfterDiscountVnd < 0L) {
            throw new IllegalArgumentException("Negative subtotal");
        }
        if (subtotalAfterDiscountVnd >= policy.freeShippingThresholdVnd()) {
            return 0L;
        }
        return policy.standardShippingFeeVnd();
    }
}
```

**The dependency is now explicit:** to instantiate `ShippingFeeCalculator`, the caller must provide a `ShippingPolicy`. In tests, we can choose dedicated configurations without mutating a global value.

This also aids maintenance: a flow generating quotes under a new policy can use a new object while another test using the old threshold stays unaffected. In a real system, which rule applies to which transaction must still be managed by version or effective time; dependency injection **does not automatically solve policy synchronization across services**.

### 4.3. Tests No Longer Depend on Order

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class ShippingFeeCalculatorTest {
    @Test
    void thresholdAtFiveHundredThousandIsFree() {
        ShippingPolicy policy = new ShippingPolicy(500_000L, 30_000L);
        ShippingFeeCalculator calculator = new ShippingFeeCalculator(policy);

        assertEquals(0L, calculator.calculateVnd(500_000L));
        assertEquals(30_000L, calculator.calculateVnd(499_999L));
    }

    @Test
    void campaignPolicyHasIndependentThreshold() {
        ShippingPolicy campaignPolicy = new ShippingPolicy(600_000L, 30_000L);
        ShippingFeeCalculator calculator =
                new ShippingFeeCalculator(campaignPolicy);

        assertEquals(30_000L, calculator.calculateVnd(550_000L));
        assertEquals(0L, calculator.calculateVnd(600_000L));
    }

    @Test
    void invalidAmountsAreRejected() {
        ShippingFeeCalculator calculator =
                new ShippingFeeCalculator(new ShippingPolicy(500_000L, 30_000L));

        assertThrows(IllegalArgumentException.class,
                () -> calculator.calculateVnd(-1L));
    }
}
```

Each test completely configures the policy it needs. They use no mutable `static` fields, no shared `setThreshold()`, and require no prior test to run first. **Execution order is not part of these tests' contract.**

### Before and After Refactoring

| Aspect | Mutable `static` Variable | Injected Policy Object |
| --- | --- | --- |
| Inputs determining outcome | One public parameter plus hidden state | Parameter plus this object's own policy |
| Test setup | Mutate global value | Construct object with needed test values |
| Impact on other tests | Can leak anywhere in the JVM | Zero impact if each test owns its instance |
| Parallel execution | Contention if configuration is mutated simultaneously | Separate immutable objects avoid config contention |
| Policy changes | All callers see changes from a global setter | Select or publish policy versions per appropriate flow |

An object **passed via constructor can still be mutable and shared**. Dependency injection does not automatically ensure independence; how object lifecycle and mutability are managed is what decides.

## 5. Controlling Time So Tests Do Not Depend on When They Run

Implicit state does not only live in `static` variables we write. The system clock is also a global dependency:

```java
boolean canSendReminder(Instant scheduledAt) {
    return !Instant.now().isBefore(scheduledAt);
}
```

If a test chooses a timestamp only milliseconds away from now, outcomes can vary with machine speed, load, or execution timing. Using `Thread.sleep(...)` to wait for an instant makes tests slow and can still be unstable.

In Java, `Clock` lets you pass an explicit time source:

```java
// ReminderEligibility.java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

public final class ReminderEligibility {
    private final Clock clock;

    public ReminderEligibility(Clock clock) {
        this.clock = Objects.requireNonNull(clock, "clock");
    }

    public boolean canSendAt(Instant scheduledAt) {
        Objects.requireNonNull(scheduledAt, "scheduledAt");
        Instant now = Instant.now(clock);
        return !now.isBefore(scheduledAt);
    }
}
```

In production, construct with `Clock.systemUTC()`. In tests, use `Clock.fixed(...)`:

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class ReminderEligibilityTest {
    private static final Instant FIXED_NOW =
            Instant.parse("2026-01-01T12:00:00Z");

    @Test
    void doesNotSendBeforeScheduledTime() {
        Clock clock = Clock.fixed(FIXED_NOW, ZoneOffset.UTC);
        ReminderEligibility eligibility = new ReminderEligibility(clock);

        assertFalse(eligibility.canSendAt(
                Instant.parse("2026-01-01T12:00:01Z")));
    }

    @Test
    void CanSendExactlyAtScheduledTime() {
        Clock clock = Clock.fixed(FIXED_NOW, ZoneOffset.UTC);
        ReminderEligibility eligibility = new ReminderEligibility(clock);

        assertTrue(eligibility.canSendAt(FIXED_NOW));
    }
}
```

In this example, the outcome depends on the **fixed instant chosen by the test**, not on the real clock. Expressing UTC timestamps with `Instant` and `ZoneOffset.UTC` also prevents default-timezone confusion in this comparison. For business rules based on local calendar dates, explicitly declare and test the **business time zone**, rather than assuming all time concerns display in UTC.

Similarly, for random behavior, inject a value source via an interface or use a controllable generator in tests. **Never use a fixed random generator for security purposes in production** just because it makes testing easier.

## 6. Isolating In-Memory State and Object Lifecycles

### 6.1. Create Fresh Instances When Tests Need Isolated State

Consider a simple counter:

```java
public final class RequestCounter {
    private int count;

    public void increment() {
        count++;
    }

    public int value() {
        return count;
    }
}
```

Each test can construct a new `RequestCounter` and assert its initial value is `0`. Putting the counter into a shared singleton or `static` field makes tests accidentally share history.

The class above only illustrates **state ownership**: it is not thread-safe for concurrent increments without synchronization. If production needs a counter shared across threads, use synchronization, `AtomicInteger`, or an appropriate structure. Even then, each test still needs its own instance or clear isolation boundaries.

### 6.2. Understanding JUnit 5's Default Lifecycle

In JUnit Jupiter, each `@Test` method gets a new instance of the test class by default (*PER_METHOD*). That isolates instance fields of the test class, yet **does not reset** `static` state, singletons, JVM properties, or database records.

JUnit provides `@BeforeEach` to prepare data before each test and `@AfterEach` to clean up, yet these annotations cannot substitute for designing proper state boundaries. If one test modifies a global setting while another runs in parallel, `@AfterEach` cleanup still runs too late to prevent collisions.

### 6.3. Do Not Assume "Resetting" Is Always Safe

A common band-aid:

```java
@AfterEach
void resetGlobalPolicy() {
    LegacyShippingFee.setFreeShippingThresholdVnd(500_000L);
}
```

This workaround may reduce leaks during sequential runs, yet has major limitations:

- Assumes **500,000 VND** is always the original value, even if configuration changes.
- If a test fails due to background tasks or out-of-JVM state, resetting an in-memory value does not fix it.
- Two concurrent tests can still read each other's threshold between setup and cleanup.
- It leaves an **implicit dependency** in production code.

If legacy code cannot be refactored yet, tests may have to back up and restore state inside a controlled sequential execution scope. Mark that explicitly as a **transitional measure**, not proof that the system has no remaining global dependencies.

## 7. Effects of Parallel Execution and Asynchrony

Order-independent tests can still be unsafe in parallel if they modify the same resource. For example, two tests use the same filename `output.json`, and one deletes it while the other is reading it.

```text
Test A: write output.json ------ delete output.json
                       ^
Test B: ----------- read output.json
```

One way to reduce contention is letting **each test own its own resources**:

```java
import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class ReportFileTest {
    @TempDir
    Path workDir;

    @Test
    void writesReportInsideIsolatedDirectory() throws Exception {
        Path report = workDir.resolve("report.txt");
        Files.writeString(report, "ready");

        org.junit.jupiter.api.Assertions.assertEquals(
                "ready", Files.readString(report));
    }
}
```

`@TempDir` creates a temporary directory managed by JUnit per test, avoiding fixed global filenames. The example uses `Files.writeString(...)` (Java 11 or later); projects on older Java versions should pick compatible I/O APIs.

### Synchronization Does Not Equal Independence

A `synchronized` lock or `AtomicInteger` can prevent lost-update races, yet **does not make tests semantically independent**. Two tests sharing a synchronized counter may not corrupt memory, but the final count still depends on how many tests incremented it.

For asynchronous tasks, avoid assuming "after 100 ms it must be finished." Instead, use completion signals, `Future`, `CompletionStage`, or synchronization utilities with explicit deadlines. Tests should wait for **meaningful conditions** and clean up launched tasks. Never let background threads from a prior test keep mutating state during a later test.

## 8. External Data and Environments Also Need Isolation

### 8.1. Shared Databases

One test inserts an order with `id = 1`, while another test also uses `id = 1` expecting the record not to exist yet. If the database is shared, outcomes can depend on order or prior runs.

Common strategies depending on project needs:

| Strategy | Benefit | Limitation |
| --- | --- | --- |
| Generate unique IDs and data per test | Fewer collisions, clear ownership per test | Requires cleanup and avoiding collisions on other unique keys |
| Wrap test in a transaction and roll back at the end | Limits leftover data within transaction scope | Does not cover async tasks or external calls outside the transaction |
| Use separate schema/database/container | Strong isolation during concurrent tests | Resource and startup overhead |
| Use fake repository or in-memory fake for unit tests | Fast, easy to trigger error cases | Does not prove compatibility with the real database |

Simply "truncating all tables in `@AfterEach`" is not always safe. When tests run concurrently or share an environment, overly broad cleanup can wipe another test's data. Ownership and allowed cleanup scope must be defined.

### 8.2. JVM and Environment Configuration

`Locale.setDefault(...)`, `TimeZone.setDefault(...)`, and `System.setProperty(...)` can affect many components in the same JVM. If you must alter them to test legacy functionality, restore prior values in `finally` or appropriate cleanup, and avoid parallel execution with tests reading/writing the same state.

A more durable solution is usually **passing configuration into the component**:

```java
final class InvoiceFormatter {
    private final Locale locale;

    InvoiceFormatter(Locale locale) {
        this.locale = Objects.requireNonNull(locale, "locale");
    }

    // Formatting methods use this instance's locale,
    // rather than reading Locale.getDefault() on every call.
}
```

The snippet illustrates a configuration boundary; when used, import `java.util.Locale` and `java.util.Objects`. When the real app needs a default locale, resolve it at **startup**, rather than letting every method read a global variable that can shift.

### 8.3. External Services and Events

Tests sending real emails or publishing messages to a shared queue can create side effects outside test scope. Unit tests should usually replace such dependencies with fakes/mocks having clear contracts; integration tests can use dedicated environments and verify real effects.

For APIs with retries, idempotency, or async processing, resetting a Java variable cannot undo effects already sent externally. Design **test identifiers, sandbox data scopes, and suitable cleanup or reconciliation flows**.

## 9. Does "Forcing Test Order" Fix the Bug?

JUnit 5 offers ordering mechanisms when a suite **intentionally exercises a stateful workflow**. However, adding `@TestMethodOrder` or numbering test names solely to turn a failing suite green usually **masks the root cause**.

Distinguish two situations:

| Situation | Testing Approach to Aim For |
| --- | --- |
| Two independent features, yet test B waits for test A to seed data | Let B set up its own data; remove the order dependency |
| A real business workflow must go "create order → pay → pack" | Within **one scenario test**, execute steps in business order and assert each state transition |

Scenario test example:

```java
@Test
void orderLifecycleFollowsExpectedTransitions() {
    Order order = createNewOrder();
    pay(order);
    pack(order);

    assertEquals(OrderStatus.PACKED, order.getStatus());
}
```

In this example, `Order`, `OrderStatus`, and the operations are assumed application components. The dependency **between business steps within one test** is intentional. It differs from `payOrder()` only passing after a separate `createOrder()` test via a shared global order.

A good suite lets you pick and rerun a single failing scenario without needing a chain of other tests to build up state history.

## 10. How to Detect State-Dependent Tests

Signs worth investigating:

1. A test **passes alone, fails when running the class or full suite**.
2. Outcomes change when toggling parallel execution on or off.
3. A test passes only after clearing caches, restarting the JVM, or wiping the database.
4. A test mutates `static`, singletons, system properties, time zones, or config variables without proper restoration.
5. Tests share fixed filenames, data keys, or accounts across tests.
6. Tests use `Thread.sleep()` hoping another task finishes in time.
7. A test carries a comment "must run after test X" even though they are declared as two independent tests.

A disciplined investigation workflow:

- **Reproduce** by running one test alone, running with related tests, and trying varied orders if tools support it. Never dismiss a failure merely because it looks intermittent.
- **Find hidden dependencies**: mutable `static` fields, singletons, caches, time, randomness, filesystem, databases, queues, and background tasks.
- **Identify state ownership**: which test creates, mutates, or may delete data, and whether tests run concurrently.
- **Prefer eliminating shared state**: pass dependencies and create dedicated resources in Arrange.
- **Preserve test evidence**: after refactoring, rerun success/failure cases and check for unintended behavior changes.

Running tests repeatedly can help uncover flakiness, yet a hundred green runs **do not prove** the absence of race bugs. Evaluate state design and synchronization based on actual execution paths.

## 11. Common Trade-Offs and Misconceptions

### "Just remove all `static` and tests will be good"

Incorrect. Immutable constants, pure methods, and read-only config data can be shared safely. The problem lies primarily in **mutable global state** and uncontrolled hidden dependencies.

### "Using dependency injection automatically makes tests independent"

If every test receives the same singleton holding a mutable counter, they still share state. Consider both the **lifecycle and mutability** of injected objects.

### "Just reset state in `@BeforeEach`"

Resetting helps, yet does not protect all parallel runs, lingering callbacks, or side effects already sent to external systems. Where appropriate, create isolated state from the start.

### "Synchronization locks solve all flaky tests"

Locks fix certain race conditions, yet do not stop another test from altering the semantics of shared data. Independence and thread safety are **two distinct properties**.

### "To test execution order, you must use `@TestMethodOrder`"

If business rules require a sequence of actions, put that sequence inside a single scenario test with explicit Arrange steps. Ordering independent tests to patch state leaks hides the real issue.

### "Mocking everything achieves the highest testability"

Mocks isolate units, yet excessive mocking ties tests to implementation details and misses real integration bugs. Combine unit and integration tests proportionally to risk for reliable evidence.

### "If a test is flaky, just rerun until green"

CI test retries can aid diagnosis or mitigate transient blips, yet without investigating root causes, they can hide product bugs, concurrency defects, or leaked data. Unreliable test signals undermine every release decision based on them.

## 12. Testability Review Checklist

| Question | Sign Needing Improvement |
| --- | --- |
| Does the test create all of its own input data? | Relies on leftover records or prior tests having run |
| Does the subject under test read mutable global state? | `static` setters, singleton caches, shared JVM variables |
| Can controllable time and configuration be supplied? | Depends on `Instant.now()`, default time zone, or runtime-mutated config files |
| Does the test mutate shared resources? | Writes to fixed files, shared DB tables, or shared queues |
| Is cleanup scoped to resources created by the test? | Deletes other tests' data or leaves state behind |
| Does parallel execution cause two tests to contend? | Mutates singletons or shared collections |
| Does the test assert contract outcomes and side effects? | Only checks that no exception was thrown |
| Does the suite require an implicit order to pass? | Test B requires test A to run beforehand |
| Does the test remain reliable across machines or CPU speeds? | `Thread.sleep()` or tight timing assumptions |
| Are failure cases at external boundaries tested? | Mocks only return the happy path |

## 13. Practice Exercise

A system allows configuring the login attempt limit. Legacy code:

```java
final class LoginPolicy {
    static int maxFailedAttempts = 5;

    static boolean shouldLock(int failedAttempts) {
        return failedAttempts >= maxFailedAttempts;
    }
}
```

Two tests:

```java
@Test
void strictPolicyLocksAfterThreeFailures() {
    LoginPolicy.maxFailedAttempts = 3;
    assertTrue(LoginPolicy.shouldLock(3));
}

@Test
void defaultPolicyAllowsFourFailures() {
    assertFalse(LoginPolicy.shouldLock(4));
}
```

Suppose the application's default policy locks after **5 failures**, while an experimental group uses a threshold of **3**.

Carry out the following:

1. Identify the **hidden input** of `shouldLock(...)` and explain why the two tests can interfere with each other.
2. Replace the mutable `static` variable with an immutable configuration class passed into the lock-decision object. Clarify valid ranges for `maxFailedAttempts` (e.g. must be greater than 0) and `failedAttempts` (non-negative).
3. Rewrite both tests so each constructs its own **5-attempt** or **3-attempt** policy and does not depend on run order.
4. Add boundary cases: `failedAttempts = 0`, one below threshold, exact threshold, above threshold, and invalid inputs.
5. If the limit is loaded from a configuration service that can change at runtime, explain who owns the configuration version, when a request begins using the new version, and how tests simulate versions without mutating global configuration.
6. If multiple concurrent login requests update the failure count for **the same account**, why is removing `static` from `LoginPolicy` not enough to guarantee the limit is never exceeded? How would you clarify atomic updates and the account-state contract?

**Hint:** an immutable policy object makes the decision logic simple and testable, yet the failed-attempt count is **real business state** that must be stored and synchronized consistently. The goal is not to eliminate all state, but to place the right state in the right owner.

## Takeaways

Reliable testing requires **explicit inputs, owned state, and reproducible results**. Avoid letting mutable globals, mutable singletons, clocks, external resources, or test history become hidden preconditions. Favor explicitly passed dependencies, dedicated data and resources per test, controllable time, and disciplined cleanup. When tests can run independently, green or red results become useful evidence of code correctness.
