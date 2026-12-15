# Designing Unit Tests for Contracts and Observable Behavior

A good unit test does not try to prove that the source code has an exact number of loops, calls a specific private helper, or uses a particular data structure. Instead, it checks: **given defined input conditions, does the unit under test fulfill the contract observable by its callers?**

In Java 27, this approach gives you the confidence to modify algorithms, swap internal data structures, optimize performance, or split classes without having to rewrite the entire test suite when the **public behavior remains unchanged**. This lesson belongs to the **Testing and Quality** chapter of the **JAVA_VERSION_JAVA27 — Java 27 and Related Knowledge** module. The content focuses on current Java language features and APIs, using **JUnit Jupiter** as the illustrative framework. At the time of writing, **JUnit 6.1.3** is the released stable version; JUnit is an external testing library, **not part of JDK 27**. The examples do not rely on Java preview APIs, JUnit Vintage, or obsolete testing techniques.

After this lesson, you will be able to:

- Express a contract in terms of **inputs, outputs, errors, state, and observable side effects**.
- Partition input domains into equivalence classes, boundary values, and invalid cases.
- Write clear unit tests with `@Test`, `@ParameterizedTest`, `assertEquals`, `assertThrows`, and appropriate assertions.
- Distinguish testing **public contracts** from testing fragile **implementation details**.
- Design dependency injection, fakes/stubs, and fixed time so tests are fast, independent, and repeatable.
- Evaluate tests by their ability to catch real defects, not merely by coverage percentage or assertion count.

## 1. What Is a Unit's Contract?

A **behavioral contract** describes what code calling the unit is allowed to rely on. It encompasses more than just the return type in a Java signature.

| Contract Component | Question to Answer | Example |
|---|---|---|
| **Input conditions** | Which inputs are valid, and which are rejected? | Weight must be from 1 to 20,000 grams |
| **Output** | How is the output computed? | Fee in Vietnamese dong (VND) |
| **Boundary values** | Where do fee tiers or state transitions change? | 1,000 g and 1,001 g have different fee tiers |
| **Exceptions** | On invalid input, what type of error is thrown? | `IllegalArgumentException` |
| **Side effects** | Does it send messages, write files, or mutate state? | Do not send email if not yet due |
| **Invariants** | Which properties must hold for every valid input? | Fee never decreases as weight increases |
| **Timing and ordering** | Which conditions must happen before/after? | Only send after confirming expiration |

**Observable behavior** can be a return value, an exception, the object's state after a call, a message sent through a communication port, or the contents of a generated file. It is **not necessarily just a return value**.

Conversely, things that usually **should not** become part of the contract if API callers do not need to depend on them include:

- The name or invocation count of a `private` method.
- Choosing `for` vs `Stream` to compute a sum.
- The order of internal steps that have no external impact.
- Using `HashMap` vs `ArrayList` when the contract does not specify a concrete type or ordering.
- Internal class structure after refactoring.

A test overly coupled to these details will break when the implementation changes, even if the product still works correctly.

## 2. Unit Tests, Component Tests, and Integration Tests

Boundaries between test types depend on how the system is organized, but their purposes must remain clear.

| Test Type | Typical Boundary | Dependency Source |
|---|---|---|
| **Unit test** | A single function/class or a very small group of tightly collaborating classes | Controlled dependencies; avoids real network, DB, and clock |
| **Component test** | A component with several real collaborating classes | May use in-memory storage or dedicated component configuration |
| **Integration test** | Boundary with a real DB, filesystem, network, messaging, framework, or external service | Involves external resources or test infrastructure |
| **Consumer/provider contract test** | Communication contract between independent systems | Request/response samples, schemas, protocols |
| **End-to-end test** | A full business flow from start to finish | Multiple real components, higher cost and nondeterminism |

A unit test can verify **a Java class's contract**, but it should not be confused with a *contract test* between two microservices. Both techniques focus on promises made to consumers, but operate at **two different boundaries**.

Do not force every problem into a unit test. For example, verifying real SQL transactions or a provider's ORM mapping requires an appropriate integration test. Unit tests only verify logic you have decoupled from infrastructure.

## 3. Test Design Starts from the Specification, Not the Source Code

Before writing production code, write an **expected behavior table**. Example: a shipping fee calculation service.

**Business contract for the example in this lesson:**

1. Weight `weightGrams` must be within **1–20,000 grams**, inclusive.
2. Base fee for 1–1,000 g is **25,000 VND**.
3. Each **additional 1,000 g or fraction thereof** adds **8,000 VND**. Thus 1,001 g and 2,000 g fall into the same fee tier.
4. If delivering to a remote area (`remote == true`), add **10,000 VND**.
5. The return value is `long`, denominated in **VND**, with no fractional part.
6. Out-of-range weights must throw `IllegalArgumentException`, **not** return a default fee.
7. The function sends no network requests, writes no shared state, and does not depend on when it is called.

Test table derived directly from the contract:

| Input: grams | Remote? | Expected Result | Reason |
|---:|:---:|---:|---|
| 1 | No | 25,000 | Minimum valid |
| 999 | No | 25,000 | Inside first tier |
| 1,000 | No | 25,000 | Right at boundary |
| 1,001 | No | 33,000 | 1 gram past boundary |
| 2,000 | No | 33,000 | End of second tier |
| 2,001 | No | 41,000 | Start of third tier |
| 20,000 | No | 177,000 | Maximum valid |
| 1,000 | Yes | 35,000 | Remote area surcharge |
| 1,001 | Yes | 43,000 | Second tier + remote area |
| 0; -1; 20,001 | Any | `IllegalArgumentException` | Invalid input |

A **test oracle** is the source that determines what is correct. In this example, that source is the **fee rules and independently calculated numbers**, not copying the implementation formula and comparing it against itself. A test that repeats the production algorithm could share the exact same tier-calculation bug and still pass.

## 4. Equivalence Partitioning and Boundary Value Testing

You do not need to enumerate infinite inputs to build a useful test suite. Divide inputs into **equivalence classes** and choose representatives, especially near points where behavior changes.

```mermaid
flowchart LR
    A["weight <= 0: error"] --> B["1..1000: 25,000"]
    B --> C["1001..2000: 33,000"]
    C --> D["2001..3000: 41,000"]
    D --> E["... next tiers ..."]
    E --> F["19001..20000: 177,000"]
    F --> G["weight > 20000: error"]
```

For each boundary `b`, test at least **`b - 1`, `b`, and `b + 1`** when those values are within the valid domain. Sets such as `999, 1000, 1001` are far better at catching **off-by-one** bugs than testing only round numbers like `1000` and `2000`.

Do not examine only typical value ranges. For `int` inputs, test `Integer.MIN_VALUE` and `Integer.MAX_VALUE` when you need to ensure the code rejects them cleanly without overflowing before validation.

For reference types, specify `null` handling: should it be rejected with `NullPointerException`/`IllegalArgumentException`, or represent an absent value? The decision must come from the **contract**, not from an arbitrary test preference.

## 5. Illustrative Tooling: JUnit Jupiter 6.1.3 with Java 27

**JUnit Jupiter** is the modern JUnit API and test engine. With Java 27, you can use the stable JUnit 6.1.3 release (which requires Java 17 or later). JUnit Vintage exists for compatibility/migration of legacy JUnit 4 code; you **do not need** to include it in new projects.

An illustrative **Gradle Kotlin DSL** configuration for a typical Java project:

```kotlin
// build.gradle.kts
plugins {
    java
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(27))
    }
}

dependencies {
    testImplementation(platform("org.junit:junit-bom:6.1.3"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.test {
    useJUnitPlatform()
}
```

Apply this configuration only when the project's existing Gradle version supports the **Java 27 toolchain**; for projects managed by their own framework/BOM, follow their dependency policy. JUnit documentation recommends using the **JUnit BOM** to align Platform/Jupiter/Launcher versions.

Directory layout for the example:

```text
src/
  main/
    java/example/shipping/ShippingFeeCalculator.java
  test/
    java/example/shipping/ShippingFeeCalculatorTest.java
build.gradle.kts
```

Once the configuration and matching JDK are in place, the command for learners to run tests locally is:

```bash
./gradlew test
```

On Windows, you can run `gradlew.bat test`. **This lesson provides reference code and commands only; do not execute builds, tests, or Gradle on the project currently being authored.**

## 6. Production Code: A Fee Calculation Unit with a Clear Contract

File `src/main/java/example/shipping/ShippingFeeCalculator.java`:

```java
package example.shipping;

/**
 * Shipping fee in VND.
 * Valid weight: 1..20_000 g (inclusive).
 */
public final class ShippingFeeCalculator {
    public static final int MAX_GRAMS = 20_000;

    public long quote(int weightGrams, boolean remote) {
        if (weightGrams < 1 || weightGrams > MAX_GRAMS) {
            throw new IllegalArgumentException(
                    "weightGrams must be in 1..20000");
        }

        // 1..1000 g: no weight surcharge.
        // 1001..2000 g: 1 extra tier, etc.
        int extraKilograms = (weightGrams - 1) / 1_000;
        long total = 25_000L + extraKilograms * 8_000L;

        return remote ? total + 10_000L : total;
    }
}
```

Because the method uses an `int` validated within 1–20,000, the calculation above cannot overflow `long`. It is pure with respect to its inputs, holds no state, and does not depend on the system clock or external systems.

**Important:** tests must not assert that the method has to use `extraKilograms`, integer division, or the conditional operator. Another implementation that computes the same fees—for example, using a lookup table of tiers—**must still pass the exact same test suite**.

## 7. Complete Unit Test Suite with `@Test` and `@ParameterizedTest`

File `src/test/java/example/shipping/ShippingFeeCalculatorTest.java`:

```java
package example.shipping;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.junit.jupiter.params.provider.ValueSource;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

class ShippingFeeCalculatorTest {
    private final ShippingFeeCalculator calculator =
            new ShippingFeeCalculator();

    @ParameterizedTest(name = "{0} g, remote={1} -> {2} VND")
    @CsvSource({
            "1, false, 25000",
            "999, false, 25000",
            "1000, false, 25000",
            "1001, false, 33000",
            "2000, false, 33000",
            "2001, false, 41000",
            "20000, false, 177000",
            "1000, true, 35000",
            "1001, true, 43000",
            "20000, true, 187000"
    })
    void quotesExpectedFee(int grams, boolean remote, long expectedVnd) {
        long actualVnd = calculator.quote(grams, remote);
        assertEquals(expectedVnd, actualVnd);
    }

    @ParameterizedTest
    @ValueSource(ints = {
            Integer.MIN_VALUE, -1, 0, 20_001, Integer.MAX_VALUE
    })
    void rejectsWeightOutsideContract(int invalidGrams) {
        assertThrows(IllegalArgumentException.class,
                () -> calculator.quote(invalidGrams, false));
    }

    @Test
    void remoteFeeAddsExactlyTenThousandVnd() {
        long local = calculator.quote(1_001, false);
        long remote = calculator.quote(1_001, true);

        assertEquals(10_000L, remote - local);
    }

    @Test
    void feeNeverDecreasesAsWeightIncreases() {
        long previous = calculator.quote(1, false);

        for (int grams = 2; grams <= ShippingFeeCalculator.MAX_GRAMS;
                grams++) {
            long current = calculator.quote(grams, false);
            assertTrue(current >= previous,
                    "Fee decreased at weight " + grams);
            previous = current;
        }
    }
}
```

These are **public-behavior** tests:

- `@CsvSource` verifies boundary points and surcharges using values **calculated from the specification**.
- `@ValueSource` verifies inputs outside the valid domain.
- The remote-area test verifies the **relationship between two outputs**, not just a fixed number.
- The monotonicity test verifies an **invariant** across the entire 1–20,000 g domain for the example design; it does not touch private variables or the tier-division algorithm.

Do not conclude that a test suite with many assertions is necessarily bug-free. For example, if the specification changes to "maximum weight 30,000 g", the **contract** itself and the test oracle must be updated before changing production code.

## 8. Arrange – Act – Assert: A Readable Structure

A test should tell a short story:

```java
@Test
void quoteForWeightJustOverOneKilogramAddsOneStep() {
    // Arrange: inputs and expected outcome from business rules.
    ShippingFeeCalculator calculator = new ShippingFeeCalculator();

    // Act: perform only the behavior under test.
    long fee = calculator.quote(1_001, false);

    // Assert: verify observable output.
    assertEquals(33_000L, fee);
}
```

Test names should answer **when** and **what happens**, such as `rejectsWeightOutsideContract` or `doesNotSendReminderBeforeExpiry`, rather than `test1`, `testCalculator`, or `testPrivateHelper`.

A test may contain multiple assertions if they belong to the **same cohesive behavior**. Conversely, if a single test verifies ten unrelated features, the first failure can mask subsequent failures. Prefer one **clear behavioral intent** per test rather than a rigid "only one assert per test" rule.

### 8.1. Using `assertAll` When You Want to See Multiple Violations of the Same Result

```java
import static org.junit.jupiter.api.Assertions.assertAll;
import static org.junit.jupiter.api.Assertions.assertEquals;

@Test
void localAndRemoteQuotesFollowSameContract() {
    ShippingFeeCalculator calculator = new ShippingFeeCalculator();
    long local = calculator.quote(1_001, false);
    long remote = calculator.quote(1_001, true);

    assertAll("Fee schedule for 1001 g",
            () -> assertEquals(33_000L, local),
            () -> assertEquals(43_000L, remote),
            () -> assertEquals(10_000L, remote - local));
}
```

`assertAll` executes the executable assertions and can report multiple failures within the same group. Do not use it as an excuse to skip proper test organization.

## 9. Testing Exceptions According to Contract

An exception is also an **observable output**. If an API promises to reject invalid values, there must be a test for it:

```java
@Test
void negativeWeightIsRejected() {
    ShippingFeeCalculator calculator = new ShippingFeeCalculator();

    assertThrows(IllegalArgumentException.class,
            () -> calculator.quote(-1, false));
}
```

`assertThrows(Expected.class, executable)` accepts exceptions of the **exact class or a subclass** of the expected type. If the contract requires the **exact** exception type, you can use `assertThrowsExactly`:

```java
assertThrowsExactly(IllegalArgumentException.class,
        () -> new ShippingFeeCalculator().quote(0, true));
```

Only assert on the **message** if the message is a stable part of the contract that callers rely on. Messages such as `"weightGrams must be in 1..20000"` are generally meant for diagnostics; a test pinning the entire string can break when wording is improved or localized even though error behavior remains correct.

**Avoid this bug:** `assertThrows(IllegalArgumentException.class, () -> {...})` should not wrap too many unrelated calls inside the lambda; if an earlier call throws the same exception type, the test could pass even though the call under test was never executed.

## 10. Asserting According to Data Type Semantics

| Result Type | Usually Appropriate Assertion | What to Avoid |
|---|---|---|
| Primitive `int`, `long`, `boolean` | `assertEquals`, `assertTrue`, `assertFalse` | Relying on `toString()` unnecessarily |
| Record/DTO with equality contract | `assertEquals(expectedRecord, actualRecord)` | Comparing object identity with `assertSame` if not required |
| Arrays | `assertArrayEquals` | Using `assertEquals` and accidentally comparing references |
| Ordered collections | `assertIterableEquals` or `assertEquals(List, List)` | Ignoring order when the contract requires it |
| Unordered collections | Compare element sets or use an appropriate matcher | Pinning `HashSet`/`HashMap` iteration order |
| `BigDecimal` | Determine whether the contract is **value** or **value and scale** | Forgetting that `equals` differs from `compareTo` |
| Floating-point `double` | Appropriate delta/ULP or defined arithmetic comparison | `==` when results are subject to rounding error |
| `Optional<T>` | Check empty/present and value | Calling `get()` unchecked and only looking at exceptions |

### 10.1. `BigDecimal.equals` and `compareTo`

```java
import java.math.BigDecimal;

BigDecimal a = new BigDecimal("2.0");
BigDecimal b = new BigDecimal("2.00");

System.out.println(a.equals(b));          // false: different scale.
System.out.println(a.compareTo(b) == 0);  // true: numerically equal.
```

If the contract is **money with an exact two-digit scale**, a test may need to check `equals(new BigDecimal("2.00"))`. If it only promises **numeric value**, assert using `compareTo(...) == 0` or an equivalent matcher. Do not change the assertion merely to make the test pass without deciding what scale means.

### 10.2. Do Not Use Nondeterministic Values as an Oracle

If an API does not guarantee iteration order, thread scheduling order, or default date formatting, tests must not depend on an order produced by the environment. Use `Locale.ROOT`, `ZoneOffset.UTC`, explicit charsets, or compare results by set semantics **when required by the contract**.

## 11. Testing Relations and Invariants Instead of Only an Example Table

Example-based tests are essential, but they cannot enumerate every input. **Properties** can catch bugs more broadly:

- **Monotonicity:** as weight increases, fee never decreases.
- **Bounds:** every valid input returns a positive fee.
- **Call-order independence:** calling `quote(1000, false)` before or after another call still returns 25,000.
- **Metamorphic relation:** for the same weight, remote delivery adds exactly 10,000 VND.
- **Idempotency (if specified):** reprocessing the same ID causes no second side effect. Do not assume this property for a service that has not promised it.

An example property test for the remote surcharge:

```java
@Test
void remoteSurchargeIsIndependentOfWeight() {
    ShippingFeeCalculator calculator = new ShippingFeeCalculator();

    for (int grams = 1; grams <= 20_000; grams++) {
        long local = calculator.quote(grams, false);
        long remote = calculator.quote(grams, true);
        assertEquals(10_000L, remote - local,
                "Wrong surcharge at " + grams + " g");
    }
}
```

This is an **exhaustive finite check across all 20,000 values** in the example, not a mathematical proof for all integers or every version of the fee rules. In larger domains, you can use property-based testing with **recorded-seed** random data and reliable *shrinking*; when a bug is found, add a regression test for the smallest easily understandable input.

**Test oracle note:** the surcharge property must come from the specification "adds exactly 10,000 VND", not be inferred from the code. An overly weak property such as "fee is always non-negative" would pass for an implementation that always returns `0`, even though almost all business logic is wrong.

## 12. Observable Behavior Includes Side Effects

Pure functions are easy to test because they only map input → output. However, services often send emails, emit events, or write to repositories; those side effects **are also part of the external contract**.

Consider a service that sends a reminder when an expiration time is reached:

- If `expiresAt` is still after the current time: return `false` and **do not send**.
- If `expiresAt` is at or before the current time: send **one** message with content `"EXPIRED"`, then return `true`.
- If the email is blank or the expiration date is invalid per input rules: reject **before** sending.
- Both the clock and the message-sending port are dependencies that must be controllable in unit tests.

Boundary:

```mermaid
flowchart LR
    A["Unit test"] --> B["ExpiryNotifier"]
    C["Clock.fixed"] --> B
    B --> D["MessageSender interface"]
    D --> E["RecordingSender fake in test"]
    F["Real delivery system"] -.->|"Used only in integration tests"| D
```

Do not test whether a private method "was called or not." Tests can observe **messages requested to be sent through the port** and the result returned by the public method.

## 13. Testable Production Code via Dependency Injection

File `src/main/java/example/reminders/ExpiryNotifier.java`:

```java
package example.reminders;

import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

public final class ExpiryNotifier {
    public interface MessageSender {
        void send(String recipient, String text);
    }

    private final Clock clock;
    private final MessageSender sender;

    public ExpiryNotifier(Clock clock, MessageSender sender) {
        this.clock = Objects.requireNonNull(clock, "clock");
        this.sender = Objects.requireNonNull(sender, "sender");
    }

    public boolean notifyIfExpired(String recipient, Instant expiresAt) {
        Objects.requireNonNull(recipient, "recipient");
        Objects.requireNonNull(expiresAt, "expiresAt");
        if (recipient.isBlank()) {
            throw new IllegalArgumentException("recipient must not be blank");
        }

        // Do not call Instant.now() directly: obtain time from dependency.
        if (expiresAt.isAfter(clock.instant())) {
            return false;
        }

        sender.send(recipient, "EXPIRED");
        return true;
    }
}
```

`Clock` is a stable API in `java.time`. Injecting `Clock` lets production use `Clock.systemUTC()`, while tests use `Clock.fixed(...)` to pin exact instants.

The method knows nothing about concrete email or message queue implementations: it only knows **`MessageSender`**, the application's communication port. This is the right boundary for testing **sending intent**, while actual delivery (SMTP, HTTP, queues, timeouts, retries) belongs to separate integration tests.

## 14. Unit Tests Using a Fake to Verify Sent Events

File `src/test/java/example/reminders/ExpiryNotifierTest.java`:

```java
package example.reminders;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

class ExpiryNotifierTest {
    private static final Instant NOW =
            Instant.parse("2030-01-01T00:00:00Z");

    record Sent(String recipient, String text) {}

    static final class RecordingSender
            implements ExpiryNotifier.MessageSender {
        final List<Sent> messages = new ArrayList<>();

        @Override
        public void send(String recipient, String text) {
            messages.add(new Sent(recipient, text));
        }
    }

    private final RecordingSender sender = new RecordingSender();
    private final ExpiryNotifier notifier = new ExpiryNotifier(
            Clock.fixed(NOW, ZoneOffset.UTC), sender);

    @Test
    void doesNotSendBeforeExpiry() {
        boolean sent = notifier.notifyIfExpired(
                "user@example.test", NOW.plusSeconds(1));

        assertFalse(sent);
        assertTrue(sender.messages.isEmpty());
    }

    @Test
    void sendsExactlyAtExpiryBoundary() {
        boolean sent = notifier.notifyIfExpired("user@example.test", NOW);

        assertTrue(sent);
        assertEquals(List.of(
                new Sent("user@example.test", "EXPIRED")),
                sender.messages);
    }

    @Test
    void sendsAfterExpiry() {
        boolean sent = notifier.notifyIfExpired(
                "user@example.test", NOW.minusSeconds(1));

        assertTrue(sent);
        assertEquals(1, sender.messages.size());
    }

    @Test
    void rejectsBlankRecipientWithoutSending() {
        assertThrows(IllegalArgumentException.class,
                () -> notifier.notifyIfExpired("  ", NOW));
        assertTrue(sender.messages.isEmpty());
    }

    @Test
    void rejectsNullExpiryWithoutSending() {
        assertThrows(NullPointerException.class,
                () -> notifier.notifyIfExpired("user@example.test", null));
        assertTrue(sender.messages.isEmpty());
    }
}
```

The tests send nothing over a real network, never read the system clock, and never call `Thread.sleep(...)`. They observe the events emitted to `RecordingSender`.

Note: this service **does not yet have an idempotency contract**. If called twice once expired, it will send twice. Do not add a test claiming "sends only once per recipient" without designing an idempotency store, because that is a **new business contract**, not an existing property.

## 15. Fake, Stub, Spy, and Mock: Choosing by the Test Question

A test double is a component that replaces a real dependency during a test.

| Double Type | Role | Example |
|---|---|---|
| **Stub** | Returns preconfigured data | Fake gateway returning "in stock" status |
| **Fake** | Working simplified implementation, usually in-memory | `Map`-backed repository for unit/component tests |
| **Spy / recording fake** | Records interactions or events for test observation | `RecordingSender.messages` |
| **Mock** | Has interaction expectations checked by framework or test code | Asserting an event was published with a specific payload |

Use test doubles at **external boundaries** (sending messages, calling storage ports, reading time, etc.); do not mock every collaborating class in the system just because you can.

**Fragile test caused by overly detailed mocking:**

```text
verify(helper).normalize();
verify(helper).validate();
verify(helper).calculateFee();
verify(helper).buildReceipt();
```

If all four calls are **internal details**, swapping one algorithm for another breaks the test even when the return value and side effects are right. Instead, verify **what receipt was produced, whether anything was sent erroneously, and what error was returned**.

However, there are **interactions that genuinely belong to the contract**: do not send email before expiration, only call the payment gateway after input validation succeeds, or only emit an event after a transaction completes. In those cases, testing the interaction at the right boundary is appropriate.

## 16. Isolating Nondeterministic Environments for Repeatable Unit Tests

| Dependency | Why It Causes Flakiness | How to Control |
|---|---|---|
| Real clock `Instant.now()` | Tests near midnight/boundaries can fail over time | Inject `Clock.fixed` |
| Randomness | Exact output cannot be known | Inject seeded random source when **appropriate**, or assert properties rather than specific bytes |
| Network/HTTP | Timeouts, DNS, firewalls, rate limits | Fake HTTP client or test adapter via separate integration tests |
| Shared real DB | Mutating data, execution order interference | Fake repository for unit; isolated DB for integration |
| Fixed file path | Collides with state from prior tests or other machines | Temp directory, controlled cleanup |
| Default locale/timezone | Parsing/formatting varies by environment | Pass explicit `Locale`, `ZoneId` |
| Thread scheduling | A sleep does not guarantee task completion | `Future.get`, latches, bounded timeouts |
| Shared mutable static state | Passes in isolation, fails in full suite | Avoid sharing, or reset explicitly and safely |

For security, **do not** replace production `SecureRandom` with a predictable generator merely for test convenience. Extract token generation into a dependency tested by format/length/access contracts; test business logic with an appropriate fake, while cryptographic safety is handled by trusted APIs and specialized testing.

Do not alter `user.timezone` or `Locale.setDefault(...)` process-wide in a unit test running in parallel if other code reads global settings. Prefer explicit inputs.

## 17. When Unit Tests Need Mutable Objects or State Machines

Not every object has only a single method call. For a **stateful object**, the contract may describe a **sequence of operations**:

```text
Created → Items can be added → Checked out → No further edits allowed
```

Cases to verify:

- After creation, is the initial public state correct?
- How does adding items increase the total?
- Does checking out successfully transition the state?
- Are modifications rejected once checked out?
- Do consecutive operations preserve invariants (non-negative quantities, consistent total)?

A unit test may execute multiple steps **needed to reach a state**, while assertions focus on the promised behavior:

```java
// Pseudocode illustrating a different cart API, not part of the ShippingFee demo:
Cart cart = new Cart();
cart.add("SKU-1", 2);
cart.checkout();

assertEquals(CartStatus.CHECKED_OUT, cart.status());
assertThrows(IllegalStateException.class,
        () -> cart.add("SKU-2", 1));
```

This is **pseudocode**, as `Cart`/`CartStatus` are assumed to be domain APIs of another system. Do not copy this snippet as a standalone runnable program without defining those classes.

**You do not need to verify** how many times an internal setter was invoked. Verify state exposed through the public API or events the unit is required to emit.

## 18. Files, Network, and Databases: Knowing When to Escalate to Integration Tests

Tests that write real files, hit a database, or make real HTTP calls can be very valuable, but they are no longer **fully isolated unit tests**.

For files, JUnit Jupiter supports `@TempDir` to create a temporary directory per test or appropriate lifecycle:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import java.nio.file.Path;
import java.nio.file.Files;
import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.assertEquals;

@Test
void writesReportInTemporaryDirectory(@TempDir Path tempDir)
        throws Exception {
    // ReceiptFileWriter is a real adapter that must be defined in the project.
    Path result = new ReceiptFileWriter()
            .write(tempDir, "OK");

    assertEquals(tempDir.resolve("receipt.txt"), result);
    assertEquals("OK",
            Files.readString(result, StandardCharsets.UTF_8));
}
```

This is an **illustrative component/integration test example** for a hypothetical `ReceiptFileWriter` adapter, not standalone code running alongside the fee calculator demo. When testing real file adapters, do not hardcode absolute paths in source and never modify or delete user files.

For databases, service unit tests can use a fake repository; **separate integration tests** are needed to verify transactions, unique constraints, SQL mapping, and driver behavior. For HTTP, unit tests can fake a client interface, while integration/contract tests verify schemas and status codes against an appropriate endpoint.

The goal is not "every test must run in 1 ms," but rather **each test knows its own boundary**, with matching isolation and cost.

## 19. Parallel Test Execution and Shared State Issues

By default, JUnit Jupiter uses **one test class instance per test method** under the standard lifecycle, but this does not protect **static mutable** data or out-of-process resources. When parallel execution is enabled, tests sharing global variables, fixed ports, or the same file paths can cause intermittent failures.

Principles:

1. Prefer creating fresh fixtures inside each test or in `@BeforeEach`.
2. Avoid tests depending on another test running beforehand.
3. Do not pin PIDs, ports, current time, or `HashMap` iteration order unless required by the contract.
4. Do not use `Thread.sleep(100)` hoping a worker has finished.
5. For concurrent tasks, use `CountDownLatch` or `Future.get(timeout)` for bounded coordination; distinguish timeouts from task completion.
6. If a test truly touches a hard-to-isolate global resource, tag and configure its execution appropriately, while considering fixing the design instead of serializing the entire test suite.

Example with a bounded wait:

```java
import java.util.concurrent.*;

try (ExecutorService executor =
        Executors.newVirtualThreadPerTaskExecutor()) {
    Future<Integer> answer = executor.submit(() -> 40 + 2);
    int value = answer.get(5, TimeUnit.SECONDS);
    assertEquals(42, value);
}
```

The snippet above illustrates **how to wait for a result**, not a correctness proof for a hard concurrent algorithm. Virtual threads do not eliminate data races on their own. Timeouts must account for CI environments; if `get(...)` throws `TimeoutException`, the test must **fail or abort according to policy**, not treat it as success.

### 19.1. Avoid Tests Based on Absolute Timing

`assertTimeout(...)` and `@Timeout` are useful for preventing hung tests or enforcing reasonable latency bounds. However, **do not tie functional correctness tests** to a 1 ms threshold on a loaded CI runner. Performance benchmarks or latency SLOs require dedicated environments and measurement methods.

With **preemptive** timeouts, tests may execute on another thread and affect thread-bound contexts, transactions, or cleanup; use them only when you understand the implications and genuinely need them.

## 20. Coverage, Mutation Testing, and Test Quality

**Line coverage** tells you which parts of code ran; **branch coverage** tells you which branches executed. They help spot major gaps, but do not directly answer "did the test verify the right behavior?"

A very poor example:

```java
@Test
void methodDoesNotCrash() {
    new ShippingFeeCalculator().quote(1_000, false);
}
```

This test causes the fee-calculation lines to be marked covered, yet if the method returned `999_999` instead of `25_000`, it would still pass. You need assertions checking the **expected output**.

### 20.1. Mutation Testing Asks a Stronger Question

A mutation testing tool can deliberately modify code such as:

- `weightGrams < 1` to `weightGrams <= 1`.
- `(weightGrams - 1) / 1000` to `weightGrams / 1000`.
- `remote ? total + 10_000L : total` to `remote ? total : total`.

A good test suite should **fail** when these changes violate the contract. *Equivalent* mutations (code changes whose behavior is identical across the valid domain) must be evaluated separately; mutation score is not an absolute metric either.

Tools like JaCoCo for coverage and PIT for mutation testing can be added to the build when the project needs them, but the **goal is catching important defects**. Do not set percentage-only KPIs that push teams into writing meaningless tests just to hit numbers.

## 21. When Requirements Change, How Should Tests React?

If code changes while the **contract stays the same**, behavioral unit tests should remain green. For instance, replacing the tier-calculation formula with a lookup table while returning the exact same numbers from section 3.

If the **contract changes**, tests must be updated intentionally. Examples:

- Policy raises maximum weight from 20,000 to 25,000 g.
- Remote surcharge changes from 10,000 to 12,000 VND.
- Expiration condition changes from `expiresAt <= now` to `expiresAt < now`.

Sensible workflow:

1. Confirm the business change is approved; update the specification and behavioral examples.
2. Write or update tests to express the **new contract**; seeing tests fail is expected before production code changes.
3. Update the implementation; run relevant tests and regression tests.
4. Review affected adapters, integration tests, and contract tests.
5. Review whether test changes truly reflect the requirement rather than "loosening assertions" to hide a bug.

This is the foundation of **regression testing** and can be used within the **red → green → refactor** cycle of test-driven development (TDD). TDD is a workflow organization technique, not a prerequisite for good unit tests. What matters is that tests are derived from **what is promised**, not merely from accidental behavior of the current code version.

## 22. Common Mistakes in Unit Test Design

| Mistake | Consequence | Appropriate Practice |
|---|---|---|
| Test calls a method without asserting | Coverage rises while wrong results still pass | Assert real values, exceptions, or side effects |
| Copying the production formula into expected | Code and test can share the exact same bug | Compute expected from independent rules/tables |
| Testing private methods via reflection | Refactoring structure breaks tests | Test public contracts; extract domain logic if needed |
| Mocking every object, including value objects | Test verifies how code runs instead of behavior | Use real objects for pure logic and fakes at boundaries |
| Pinning call counts on internal helpers | Changing algorithms breaks tests despite right results | Only verify interactions that are part of the contract |
| Skipping values near boundaries | Misses off-by-one bugs | Use b−1, b, b+1 and invalid cases |
| Calling `Instant.now()` inside test assertions | Flaky across time boundaries | `Clock.fixed` and explicit expected times |
| Relying on default locale/timezone | Tests vary across machines | Use explicit locale, zone, and charset |
| Sharing one real database/file across all unit tests | Tests depend on order and environment | Fakes for unit tests; isolated resources for integration |
| Catching broad exceptions and ignoring them | Errors on another call still pass | Tight `assertThrows` around the exact operation |
| Comparing floats/`BigDecimal` with wrong semantics | Meaningless failures or missed bugs | Choose assertions matching value and scale contracts |
| Assuming unpromised collection order | Flaky across Java versions/implementations | Assert ordering only when required by the contract |
| Retrying failing tests repeatedly until green | Masks races/flaky defects | Investigate root cause; control dependencies |
| Looking only at line coverage | Cannot tell whether tests actually catch bugs | Review oracles, boundaries, mutations, and risk |
| Using `Thread.sleep` to wait for the system | No synchronization guarantee | Use latches/futures/clocks and appropriate timeouts |
| Failing to separate unit from integration tests | Slow suite and unclear failure causes | Separate tiers, naming, and execution configuration |

## 23. Practice Exercises

**Exercise 1 — Writing tests from a contract.** Consider a discount function: orders under 1,000,000 VND receive no discount; orders of 1,000,000 VND or more receive 5% off, rounded per a defined policy. Before writing code, create an input table containing 999,999, 1,000,000, and 1,000,001 VND; explicitly define the monetary type, rounding mode, and exception for negative values.

**Exercise 2 — Spotting implementation-coupled tests.** A test checks that `OrderService` calls `privateCalculator.compute()` exactly three times. If the calculation is replaced by a single aggregated operation, the test fails even though the total amount is right. Rewrite the test to verify the monetary output and public events instead of helper call counts.

**Exercise 3 — Adding contract cases.** For `ShippingFeeCalculator`, add tests for 19,000, 19,001, and 20,000 g in both regions. Calculate expected values from the fee schedule before running.

**Exercise 4 — Replacing environment dependencies.** A method uses `LocalDate.now()` and sends an email when due. Refactor it to accept a `Clock`, inject `Clock.fixed`, and use a recording fake like `ExpiryNotifierTest` to test before due, at due, and past due.

**Exercise 5 — Choosing test boundaries.** A JDBC repository executes SQL, while a service only decides whether to call `save` when data is valid. Propose unit tests for the service using a fake, and separate integration tests to verify SQL mapping/transactions on a test database.

**Exercise 6 — Writing invariants.** For a shopping cart, identify three true API invariants: non-negative total, no modifications after checkout, and item count equals the sum of line-item quantities. Design tests that do not depend on whether the cart stores items in a `Map` or a `List`.

**Exercise 7 — Mutation review.** If someone accidentally changes `(weightGrams - 1) / 1_000` to `weightGrams / 1_000`, which test in the current suite catches the defect? Create a new boundary case if the existing suite is insufficient.

## 24. Unit Test Review Checklist Before Merge

1. **Which contract behavior** does the test verify? Can it be described in one sentence from the caller's perspective?
2. Do expected values come from an **independent specification/example**, or do they merely repeat the implementation logic?
3. Have happy paths, invalid inputs, boundary values, and disallowed behaviors been tested?
4. Are exceptions tested on the exact operation and with the exact type specified by the contract?
5. Are required side effects verified (sending, writing, mutating state), including **not occurring** on invalid inputs?
6. Does the test hardcode clock/randomness/network/DB/files that make results environment-dependent?
7. Are test doubles placed at the **boundaries** that need replacing rather than mocking internal details?
8. Is any dependency shared across tests in a way that makes execution order affect outcomes?
9. Do assertions match `BigDecimal`, `double`, collection ordering, `Optional`, and equality semantics?
10. Can the tests withstand **contract-preserving refactors**?
11. If the contract changed, is there a regression test proving the new requirement accurately?
12. Are unit, component, integration, and consumer/provider contract tests clearly distinguished?
13. Does the test suite run reliably in CI with controlled JDK/JUnit versions and dependencies?
14. When an assertion fails, do the test name and message give enough context to locate the violated business rule?
15. Are coverage and mutation results used to **identify gaps** rather than as formalistic targets?

**Conclusion:** unit tests are valuable when they turn an **observable contract** into an automatically verifiable set of examples, boundary cases, and invariants. With Java 27, using JUnit Jupiter, immutable values, dependency injection, `Clock.fixed`, and fakes at boundaries keeps tests fast, stable, and readable. A good test suite lets a team **change how things are implemented without fear of breaking promises to API callers**, while failing loudly whenever those promises themselves are violated.

## 25. Official References

- [JUnit 6.1.3 — User Guide](https://docs.junit.org/6.1.3/overview.html): JUnit Platform/Jupiter, Java 17+ requirement, and modern testing guidance.
- [JUnit 6.1.3 — Writing Tests](https://docs.junit.org/6.1.3/writing-tests/intro.html): organizing `@Test`, assertions, and Jupiter features.
- [JUnit 6.1.3 — Assertions](https://docs.junit.org/6.1.3/writing-tests/assertions.html): `assertEquals`, `assertAll`, `assertThrows`, `assertThrowsExactly`, and assertion forms.
- [JUnit 6.1.3 — Parameterized Tests](https://docs.junit.org/6.1.3/writing-tests/parameterized-tests.html): `@ParameterizedTest`, `@CsvSource`, `@ValueSource`, and test data sources.
- [JUnit 6.1.3 — Build Support](https://docs.junit.org/6.1.3/running-tests/build-support.html): Gradle, Maven, JUnit BOM, and launcher/engine.
- [Java SE 27 — Clock](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/Clock.html): `Clock.fixed` and replacing system time in tests.
- [Java SE 27 — BigDecimal](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/math/BigDecimal.html): differences between `equals`, `compareTo`, and scale.
- [Java SE 27 — Objects](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Objects.html): validation, `requireNonNull`, and utility methods.
- [Java SE 27 — Files](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/Files.html): file operations when writing integration tests with temporary directories.
- [Java SE 27 — ExecutorService](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ExecutorService.html): managing task lifecycles and awaiting completion when testing concurrency.
