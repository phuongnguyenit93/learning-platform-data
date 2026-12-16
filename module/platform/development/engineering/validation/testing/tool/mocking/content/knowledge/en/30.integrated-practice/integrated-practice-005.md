# Testing a Retry Policy with Controlled Sequences of Outcomes

In the **Integrated Practice** chapter of the `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING` module, we combine test doubles and Mockito to verify a common rule in Java applications: **retrying** when an external dependency experiences transient errors. This lesson uses stubbing with **controlled sequences of outcomes**, argument matchers, `verify(times(n))`, `InOrder`, targeted `ArgumentCaptor` usage, and fakes that record backoff delays. We also continue distinguishing **mock, stub, fake, and spy**, focusing on business interactions rather than verifying every internal detail.

Example: a catalog price lookup service. The gateway may report a transient error on the first call and succeed on the next. A sound policy must **retry only the right error types**, **not exceed the configured limit**, **wait the proper backoff between calls**, **never wait after the final attempt**, and **never retry permanent errors**. To verify all of this, tests need no real network and **should never call `Thread.sleep`**. Mockito lets us write:

```java
when(gateway.fetchPrice("SKU-BAG"))
        .thenThrow(new TemporaryCatalogException("503"))
        .thenReturn(125_000L);
```

The first gateway call throws an exception; the second returns 125,000 VND. This is **a test-controlled scenario**, not "random failure." After running the **real SUT**, the test verifies the result, the number of gateway calls, and the delays requested by the SUT.

> **Principle:** retry an operation **only when that operation is safe to retry**, within explicit bounds and using classifiable error signals. Tests must prove **stopping conditions and side effects**, not merely that a value was eventually returned.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish the **first attempt**, **retry count**, **`maxAttempts`**, and stopping conditions; avoid *off-by-one* bugs.
2. Stub a Mockito method to return a **sequence of successes/failures**, such as `thenThrow(...).thenReturn(...)` and `thenThrow(first, second, third)`.
3. Use Java 17/JUnit 5/Mockito to test **immediate success**, **transient failure then success**, **exhausted attempts**, **permanent errors**, **invalid results**, **bad input**, and **interruption**.
4. Verify `times(n)` on the gateway, backoff durations on an injected waiter port, and ordering with `InOrder` when ordering belongs to the retry policy.
5. Use `ArgumentCaptor` or a recording fake to observe **delay durations** without measuring wall-clock time.
6. Understand the limitation of `thenReturn(a, b, ...)`: the stub may repeat the final answer if the SUT makes extra calls, so you **still must verify invocation counts**.
7. Use `thenAnswer` or a scripted fake when you want a fixed-step script that fails immediately if the SUT exceeds the scripted calls.
8. Keep strict stubbing meaningful, avoid redundant stubs in `@BeforeEach`, and never use `lenient` to hide unvisited branches.
9. Evaluate the impact of timeouts, cancellation, jitter, idempotency, and retrying operations with side effects such as payments or sending emails.

## 2. Starting From the Contract: Which Errors Are Retried?

A retry policy cannot be defined simply as "if error, run again." We must specify:

| Rule | In this lesson's example | Rationale |
| --- | --- | --- |
| **Operation** | Reading price via `PriceGateway.fetchPrice(sku)` | A read operation, safer for demonstrating retries than charging money. |
| **Retryable error** | `TemporaryCatalogException` | Represents transient 503/timeout failures classified by the adapter. |
| **Non-retryable error** | `UnknownSkuException` and other runtime errors | Missing data or logic bugs will not heal after waiting. |
| **Limit** | `maxAttempts = 3` | Includes the **initial call** plus at most **two retries**. |
| **Backoff** | 100 ms after failure 1, 200 ms after failure 2 | Injected/recorded linear backoff; no real sleeping in unit tests. |
| **Success** | Price greater than 0, returns `PriceQuote` with attempt count | Stops immediately once a valid result arrives. |
| **Exhausted** | Throws `PriceLookupExhaustedException`, preserving last cause | Lets callers know the status and diagnose the failure. |
| **Interrupted while waiting** | Preserves interrupt flag and throws `RetryInterruptedException` | Must not silently continue retrying after an interrupt request. |
| **Invalid input** | Null/blank SKU → fail fast | Never use retries to paper over validation errors. |

This is an **illustrative policy for learning**, not a blanket recommendation of 3 attempts / 100 ms for every system. Production may use exponential backoff, jitter, deadlines, rate limits, and circuit breakers depending on requirements.

### What Does "Three Attempts" Mean?

With `maxAttempts = 3`:

```text
Attempt 1: gateway.fetchPrice("SKU-BAG")
  if transient error → request 100 ms wait
Attempt 2: gateway.fetchPrice("SKU-BAG")
  if transient error → request 200 ms wait
Attempt 3: gateway.fetchPrice("SKU-BAG")
  if still failing → terminate; DO NOT wait again
```

**Three attempts = initial call + at most two retries**, not "three retries after the initial call" (four total). Expressing the contract directly through the name `maxAttempts` helps prevent off-by-one bugs when code and tests evolve independently.

## 3. Retry Orchestration Diagram

```mermaid
flowchart TD
    A["Receive SKU + RetryPolicy"] --> V{"Valid SKU?"}
    V -->|"No"| INVALID["IllegalArgumentException<br/>0 gateway calls"]
    V -->|"Yes"| CALL["Call gateway for attempt"]
    CALL --> RES{"Outcome?"}
    RES -->|"Valid price"| OK["Return PriceQuote<br/>stop retrying"]
    RES -->|"Invalid price"| BAD["IllegalStateException<br/>do not retry"]
    RES -->|"Non-transient error"| PERM["Propagate error<br/>do not retry"]
    RES -->|"TemporaryCatalogException"| LIMIT{"Reached maxAttempts?"}
    LIMIT -->|"Yes"| EX["PriceLookupExhaustedException<br/>cause = last error"]
    LIMIT -->|"No"| W["waiter.pause(backoff)"]
    W --> INT{"InterruptedException?"}
    INT -->|"Yes"| STOP["Restore interrupt flag<br/>stop retrying"]
    INT -->|"No"| CALL
```

The most important point with Mockito is that **the gateway mock only supplies scripted data/errors**, while **the retry decision logic** must execute inside the **real SUT**. Mocking `service.quote(...)` itself to return success prevents the test from exercising the retry policy at all.

## 4. Test Doubles: What to Mock, What to Use for Real

| Component | Choice in tests | Purpose |
| --- | --- | --- |
| `RetryingPriceService` | **Real SUT** | Tests loop, error classification, backoff, and stopping conditions. |
| `PriceGateway` | **Mockito mock**, acting as a sequenced stub | Produces transient errors followed by success in exact order. |
| `RetryWaiter` | **Mockito mock** or **recording fake** | Observes wait durations without `Thread.sleep`. |
| `RetryPolicy` | **Real record** | Passes deterministic `maxAttempts` and base delay. |
| `PriceQuote` | **Real record** | Value-based assertions; never mock DTOs. |
| `TemporaryCatalogException` | **Real exception** | Classifies failures and preserves root cause. |
| `ScriptedPriceGateway` in advanced section | **Fake** | Manages outcome queue itself; fails if called beyond script. |

**Mocks** are helpful for verifying counts and ordering. **Stubs** supply controlled responses; a Mockito mock can serve both roles. A **fake** is a lightweight working implementation with real state, ideal for recording wait intervals or dispensing outcomes from a queue. A **spy** invokes real methods unless stubbed; on HTTP or timer ports that can trigger unintended I/O or `Thread.sleep`, so **avoid spies by default**.

## 5. Java 17 Code: Data Types and Interfaces

Classes/records may live in separate Java files within the same package. First, declare the two external ports: one for reading prices and one for performing wait intervals.

```java
import java.time.Duration;

interface PriceGateway {
    // Real adapter may call HTTP/DB/cache.
    long fetchPrice(String sku);
}

interface RetryWaiter {
    // Note checked exception to preserve interrupt signal.
    void pause(Duration delay) throws InterruptedException;
}

record PriceQuote(String sku, long priceVnd, int attempts) {}
```

**Why inject `RetryWaiter`?** If the SUT calls `Thread.sleep(...)` directly, unit tests become slow, scheduler-dependent, and hard to verify for policy precision. Placing waiting behind a port lets tests inject a mock or fake that **records durations** without real sleeping. This is not cheating: the unit under test is **when and how long the SUT requests backoff**. `Thread.sleep` or real schedulers are tested separately if needed.

### `RetryPolicy` With Clear Validation

```java
import java.time.Duration;
import java.util.Objects;

record RetryPolicy(int maxAttempts, Duration baseDelay) {
    RetryPolicy {
        if (maxAttempts < 1) {
            throw new IllegalArgumentException(
                    "maxAttempts must be >= 1");
        }
        Objects.requireNonNull(baseDelay, "baseDelay");
        if (baseDelay.isNegative()) {
            throw new IllegalArgumentException(
                    "baseDelay must not be negative");
        }
    }

    Duration delayAfter(int failedAttempt) {
        if (failedAttempt < 1 || failedAttempt >= maxAttempts) {
            throw new IllegalArgumentException(
                    "No backoff after this attempt");
        }

        // Example linear backoff:
        // failedAttempt=1 => 100ms, 2 => 200ms.
        return baseDelay.multipliedBy(failedAttempt);
    }
}
```

The policy permits `Duration.ZERO` when a configuration wants zero waiting; the lesson uses `Duration.ofMillis(100)` so distinct delay values can be verified. In production code with huge attempt counts or massive durations, add capping/bounds to avoid overflow in `multipliedBy`; this lesson intentionally uses small finite policies.

### Distinct Domain Exceptions

```java
final class TemporaryCatalogException extends RuntimeException {
    TemporaryCatalogException(String message) {
        super(message);
    }
}

final class UnknownSkuException extends RuntimeException {
    UnknownSkuException(String sku) {
        super("Unknown SKU: " + sku);
    }
}

final class PriceLookupExhaustedException
        extends RuntimeException {
    private final int attempts;

    PriceLookupExhaustedException(
            int attempts, TemporaryCatalogException cause) {
        super("Catalog unavailable after "
                + attempts + " attempts", cause);
        this.attempts = attempts;
    }

    int attempts() {
        return attempts;
    }
}

final class RetryInterruptedException extends RuntimeException {
    RetryInterruptedException(InterruptedException cause) {
        super("Interrupted while waiting to retry", cause);
    }
}
```

`TemporaryCatalogException` means only that **the adapter considers the outage potentially recoverable**. It does not imply HTTP 503 should always be retried unconditionally; deadlines, rate limits, idempotency, and retry budgets govern the final policy.

`UnknownSkuException` models a permanent error; retrying the same SKU will not make it exist. `PriceLookupExhaustedException` retains the attempt count and final cause so callers and monitoring see **retries were attempted and failed**.

## 6. Real SUT: `RetryingPriceService`

```java
final class RetryingPriceService {
    private final PriceGateway gateway;
    private final RetryWaiter waiter;
    private final RetryPolicy policy;

    RetryingPriceService(
            PriceGateway gateway,
            RetryWaiter waiter,
            RetryPolicy policy) {
        this.gateway = gateway;
        this.waiter = waiter;
        this.policy = policy;
    }

    PriceQuote quote(String sku) {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("Invalid SKU");
        }

        for (int attempt = 1;
                attempt <= policy.maxAttempts();
                attempt++) {
            try {
                long price = gateway.fetchPrice(sku);

                // Invalid data is not a transient connection error.
                if (price <= 0L) {
                    throw new IllegalStateException(
                            "Catalog returned non-positive price");
                }

                return new PriceQuote(sku, price, attempt);
            } catch (TemporaryCatalogException transientFailure) {
                if (attempt == policy.maxAttempts()) {
                    throw new PriceLookupExhaustedException(
                            attempt, transientFailure);
                }

                try {
                    waiter.pause(policy.delayAfter(attempt));
                } catch (InterruptedException interrupted) {
                    // Preserve interrupt signal for caller/worker.
                    Thread.currentThread().interrupt();
                    throw new RetryInterruptedException(interrupted);
                }
            }
        }

        // maxAttempts was validated >= 1 so this is unreachable.
        throw new AssertionError("Unreachable retry state");
    }
}
```

### Reading the Loop Against the Contract

- **Before the loop:** SKU validation. If invalid, neither gateway nor waiter **is called**.
- **Each attempt:** calls `gateway.fetchPrice(sku)` **once**.
- **Valid price:** returns `PriceQuote` and stops. No extra waiting.
- **Invalid price:** throws `IllegalStateException`; not caught by `catch (TemporaryCatalogException ...)`, so **not retried**.
- **Permanent or other `RuntimeException`:** propagates immediately without retry because catch handles only transient errors.
- **Transient error with attempts remaining:** calls `waiter.pause(...)` once, then retries.
- **Transient error on final attempt:** throws `PriceLookupExhaustedException`; never calls waiter after the last attempt.
- **`InterruptedException` from waiter:** calls `Thread.currentThread().interrupt()`, throws wrapped exception, and stops further attempts.

In real APIs, you can add an **overall deadline** and per-attempt timeouts; this lesson deliberately isolates backoff and error classification so each rule can be tested independently.

## 7. JUnit 5 and Mockito Test Structure

Use `@ExtendWith(MockitoExtension.class)` to initialize mocks and manage strict stubbing across the JUnit 5 lifecycle. Each test instantiates a fresh SUT, but **never place shared `when(...)` chains in `@BeforeEach`**: different scenarios take different numbers of attempts, so shared stubs easily become unused.

Standard test dependencies include JUnit Jupiter, `mockito-core`, and `mockito-junit-jupiter` compatible with your JDK.

```java
import java.time.Duration;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class RetryingPriceServiceTest {
    @Mock PriceGateway gateway;
    @Mock RetryWaiter waiter;

    private RetryingPriceService sut;

    @BeforeEach
    void setUp() {
        sut = new RetryingPriceService(
                gateway,
                waiter,
                new RetryPolicy(3, Duration.ofMillis(100)));
    }

    // Each test sets up the exact stubbing needed for its scenario.
}
```

The snippet above is only the **fixture skeleton**, without `@Test` methods. In the next section, we put all key cases into one complete class for easy reference.

## 8. Complete Test Class: Controlled Sequences of Outcomes

In the following example, every check runs the **real SUT**. Mockito replaces only `PriceGateway` and `RetryWaiter`.

```java
import java.time.Duration;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InOrder;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.inOrder;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class RetryingPriceServiceTest {
    private static final String SKU = "SKU-BAG";
    private static final Duration FIRST_WAIT =
            Duration.ofMillis(100);
    private static final Duration SECOND_WAIT =
            Duration.ofMillis(200);

    @Mock PriceGateway gateway;
    @Mock RetryWaiter waiter;

    private RetryingPriceService sut;

    @BeforeEach
    void setUp() {
        sut = new RetryingPriceService(
                gateway, waiter, new RetryPolicy(3, FIRST_WAIT));
    }

    @Test
    void successAtFirstAttemptNeverWaits() {
        when(gateway.fetchPrice(SKU)).thenReturn(120_000L);

        PriceQuote actual = sut.quote(SKU);

        assertEquals(new PriceQuote(SKU, 120_000L, 1), actual);
        verify(gateway, times(1)).fetchPrice(SKU);
        verifyNoInteractions(waiter);
    }

    @Test
    void oneTransientFailureThenSuccessRetriesOnce() throws Exception {
        TemporaryCatalogException first =
                new TemporaryCatalogException("503 at attempt 1");

        when(gateway.fetchPrice(SKU))
                .thenThrow(first)
                .thenReturn(125_000L);

        PriceQuote actual = sut.quote(SKU);

        assertEquals(new PriceQuote(SKU, 125_000L, 2), actual);
        verify(gateway, times(2)).fetchPrice(SKU);
        verify(waiter).pause(FIRST_WAIT);
    }

    @Test
    void twoTransientFailuresThenSuccessRespectBackoffOrder()
            throws Exception {
        when(gateway.fetchPrice(SKU))
                .thenThrow(new TemporaryCatalogException("503 #1"))
                .thenThrow(new TemporaryCatalogException("503 #2"))
                .thenReturn(130_000L);

        PriceQuote actual = sut.quote(SKU);

        assertEquals(new PriceQuote(SKU, 130_000L, 3), actual);

        // One InOrder across both mocks checks interleaved sequence.
        InOrder sequence = inOrder(gateway, waiter);
        sequence.verify(gateway).fetchPrice(SKU);
        sequence.verify(waiter).pause(FIRST_WAIT);
        sequence.verify(gateway).fetchPrice(SKU);
        sequence.verify(waiter).pause(SECOND_WAIT);
        sequence.verify(gateway).fetchPrice(SKU);
        sequence.verifyNoMoreInteractions();
    }

    @Test
    void allAttemptsFailAndLastFailureBecomesCause()
            throws Exception {
        TemporaryCatalogException first =
                new TemporaryCatalogException("503 #1");
        TemporaryCatalogException second =
                new TemporaryCatalogException("503 #2");
        TemporaryCatalogException last =
                new TemporaryCatalogException("503 #3");

        when(gateway.fetchPrice(SKU))
                .thenThrow(first, second, last);

        PriceLookupExhaustedException actual = assertThrows(
                PriceLookupExhaustedException.class,
                () -> sut.quote(SKU));

        assertEquals(3, actual.attempts());
        assertSame(last, actual.getCause());
        verify(gateway, times(3)).fetchPrice(SKU);
        verify(waiter).pause(FIRST_WAIT);
        verify(waiter).pause(SECOND_WAIT);
    }

    @Test
    void permanentErrorIsNotRetried() {
        UnknownSkuException error = new UnknownSkuException(SKU);

        when(gateway.fetchPrice(SKU)).thenThrow(error);

        UnknownSkuException actual = assertThrows(
                UnknownSkuException.class,
                () -> sut.quote(SKU));

        assertSame(error, actual);
        verify(gateway, times(1)).fetchPrice(SKU);
        verifyNoInteractions(waiter);
    }

    @Test
    void invalidPriceDoesNotBecomeTransientError() {
        when(gateway.fetchPrice(SKU)).thenReturn(0L);

        IllegalStateException actual = assertThrows(
                IllegalStateException.class,
                () -> sut.quote(SKU));

        assertEquals(
                "Catalog returned non-positive price",
                actual.getMessage());
        verify(gateway, times(1)).fetchPrice(SKU);
        verifyNoInteractions(waiter);
    }

    @Test
    void blankSkuIsRejectedBeforeDependencies() {
        IllegalArgumentException actual = assertThrows(
                IllegalArgumentException.class,
                () -> sut.quote("  "));

        assertEquals("Invalid SKU", actual.getMessage());
        verifyNoInteractions(gateway, waiter);
    }

    @Test
    void interruptionPreservesFlagAndStopsFurtherAttempts()
            throws Exception {
        TemporaryCatalogException temporary =
                new TemporaryCatalogException("503");
        InterruptedException interrupted =
                new InterruptedException("Stop requested");

        when(gateway.fetchPrice(SKU)).thenThrow(temporary);
        doThrow(interrupted).when(waiter).pause(FIRST_WAIT);

        try {
            RetryInterruptedException actual = assertThrows(
                    RetryInterruptedException.class,
                    () -> sut.quote(SKU));

            assertSame(interrupted, actual.getCause());
            assertTrue(Thread.currentThread().isInterrupted());
            verify(gateway, times(1)).fetchPrice(SKU);
            verify(waiter).pause(FIRST_WAIT);
        } finally {
            // Test runs on the JUnit thread: clear flag so subsequent
            // tests or runner steps are unaffected.
            Thread.interrupted();
        }
    }

    @Test
    void oneAllowedAttemptNeverSleepsAfterFailure() {
        RetryingPriceService once = new RetryingPriceService(
                gateway, waiter,
                new RetryPolicy(1, FIRST_WAIT));

        TemporaryCatalogException temporary =
                new TemporaryCatalogException("503");

        when(gateway.fetchPrice(SKU)).thenThrow(temporary);

        PriceLookupExhaustedException error = assertThrows(
                PriceLookupExhaustedException.class,
                () -> once.quote(SKU));

        assertEquals(1, error.attempts());
        assertSame(temporary, error.getCause());
        verify(gateway, times(1)).fetchPrice(SKU);
        verifyNoInteractions(waiter);
    }
}
```

### Reading the Nine-Test Result Matrix

| Scenario | Gateway outcomes | Gateway calls | Requested backoff | SUT outcome |
| --- | --- | ---: | --- | --- |
| Immediate success | `price=120000` | 1 | None | `PriceQuote(..., attempts=1)` |
| One transient error then success | `T → 125000` | 2 | 100 ms | Quote returned, attempts 2 |
| Two transient errors then success | `T → T → 130000` | 3 | 100, 200 ms | Quote returned, attempts 3 |
| Exhausted attempts | `T → T → T` | 3 | 100, 200 ms | `PriceLookupExhaustedException` |
| Unknown SKU | `UnknownSkuException` | 1 | None | Permanent error propagated |
| Price equals 0 | `0` | 1 | None | `IllegalStateException` |
| Blank SKU | Gateway never called | 0 | None | `IllegalArgumentException` |
| Interrupted while waiting | `T`; waiter throws interrupt | 1 | Started 100 ms wait | `RetryInterruptedException` + interrupt flag |
| Only one attempt allowed | `T` | 1 | None | Exhausted with attempts 1 |

`T` denotes `TemporaryCatalogException`. In `interruptionPreservesFlagAndStopsFurtherAttempts`, **no thread actually sleeps**: the mock waiter throws `InterruptedException` to confirm the SUT preserves the interrupt signal. The test **must clear the interrupt flag** in `finally` because it runs on JUnit's test thread.

## 9. `thenThrow` and `thenReturn`: Interpreting Sequenced Answers Correctly

Mockito lets you configure multiple answers for invocations **matching the same method and arguments**:

```java
when(gateway.fetchPrice("SKU-BAG"))
        .thenThrow(new TemporaryCatalogException("first"))
        .thenReturn(125_000L);
```

Expected behavior:

1. First matching call: throws `TemporaryCatalogException`.
2. Second matching call: returns `125_000L`.
3. On any further matching calls, standard chained stubbing **continues returning the final answer**.

Therefore, **never treat "finally received the right price" as proof of the exact attempt count**. If the SUT wrongly calls the gateway three times when only two were needed, it still gets the price on the later calls. Always verify `times(2)` or check step consumption on a scripted fake.

### Return-Value-Only Sequences

```java
when(gateway.fetchPrice("SKU-BAG"))
        .thenReturn(118_000L, 119_000L, 120_000L);
```

This configuration simulates three price reads if the SUT actually calls three times. **However, this lesson's SUT stops immediately on the first valid price**, so only one call occurs and the test must expect `118_000L`, not `120_000L`.

To test "eventual consistency" across multiple differing values, **define a business policy requiring multiple observations**, such as waiting until a version threshold is met. Never force the SUT to retry just because the test configured multiple `thenReturn` values; this policy **does not retry on success**.

### Checked Exceptions in Mockito

Because `PriceGateway.fetchPrice` declares no checked exceptions, do not write:

```java
// COUNTEREXAMPLE for fetchPrice without throws IOException:
// when(gateway.fetchPrice(SKU))
//         .thenThrow(new java.io.IOException("network"));
```

Mockito validates checked exceptions against the method signature during stubbing. Here, adapters should **translate network failures into a classified runtime exception** such as `TemporaryCatalogException`, letting the SUT decide on retries. If a real interface declares `throws IOException`, design the policy for checked exceptions explicitly.

## 10. `InOrder`: Checking Whether Retries and Backoff Interleave Properly

Checking only total gateway calls is **not enough** to guarantee the waiter ran **between** attempts. A buggy SUT could:

- Call the gateway three times back-to-back **without waiting**, and only then wait twice.
- Wait before the very first attempt.
- Wait after the gateway has already succeeded.
- Wait after the final attempt even when no retry remains.

When "fail → wait → retry" ordering is part of the contract, use `InOrder` **across both gateway and waiter**:

```java
import org.mockito.InOrder;

import static org.mockito.Mockito.inOrder;

InOrder sequence = inOrder(gateway, waiter);

sequence.verify(gateway).fetchPrice("SKU-BAG");
sequence.verify(waiter).pause(Duration.ofMillis(100));
sequence.verify(gateway).fetchPrice("SKU-BAG");
sequence.verify(waiter).pause(Duration.ofMillis(200));
sequence.verify(gateway).fetchPrice("SKU-BAG");
sequence.verifyNoMoreInteractions();
```

This excerpt comes from the **two transient errors then success** scenario, after `sut.quote(...)` has run. It verifies the **joint ordering across both mocks**. Unlike verifying each mock separately, a combined `InOrder` catches a waiter invoked out of position.

**Oververification consideration:** In tests focused solely on final price, `assertEquals` and `times(n)` may suffice. Avoid putting loggers, mappers, or unrelated helpers into `InOrder`. Here, wait placement between attempts **is the logic under test**, so checking ordering is well justified.

## 11. No Real Sleeping: Injecting `RetryWaiter`

Counterexample:

```java
// DO NOT use in unit tests to prove backoff:
long started = System.nanoTime();
sut.quote("SKU-BAG");
long elapsed = System.nanoTime() - started;
assertTrue(elapsed >= 300_000_000L);
```

This not only slows down tests, it also depends on OS scheduling, CI load, and clock resolution; elapsed time does not confirm the SUT **requested the exact wait intervals**. Conversely, a mock waiter records interactions without sleeping.

Two-call example:

```java
verify(waiter).pause(Duration.ofMillis(100));
verify(waiter).pause(Duration.ofMillis(200));
```

For many intervals or parameterized policies, a **recording fake** is often easier to read than `times(n)` paired with separate verifications.

### Recording Fake Waiter

```java
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;

final class RecordingRetryWaiter implements RetryWaiter {
    private final List<Duration> requested = new ArrayList<>();

    @Override
    public void pause(Duration delay) {
        requested.add(delay);
        // No Thread.sleep.
    }

    List<Duration> delays() {
        return List.copyOf(requested);
    }
}
```

Used in a test:

```java
RecordingRetryWaiter waits = new RecordingRetryWaiter();
RetryingPriceService sut = new RetryingPriceService(
        gateway, waits,
        new RetryPolicy(3, Duration.ofMillis(100)));

when(gateway.fetchPrice("SKU-BAG"))
        .thenThrow(new TemporaryCatalogException("503 #1"))
        .thenThrow(new TemporaryCatalogException("503 #2"))
        .thenReturn(140_000L);

PriceQuote result = sut.quote("SKU-BAG");

assertEquals(140_000L, result.priceVnd());
assertEquals(
        List.of(Duration.ofMillis(100), Duration.ofMillis(200)),
        waits.delays());
verify(gateway, times(3)).fetchPrice("SKU-BAG");
```

This is a **test-method excerpt** assuming the appropriate mocks and imports. The fake needs no stubbing: it stores a small in-memory list, and the test asserts the **entire delay sequence**. In production, a `RetryWaiter` implementation may call `Thread.sleep(delay.toMillis())`, while testing real wall-clock timing or timer schedulers belongs to another layer.

## 12. `ArgumentCaptor`: Option Before Creating a Fake

Mockito's `ArgumentCaptor` lets you inspect **the `Duration` arguments passed to the waiter**. For a `void` method, capture during verification:

```java
import java.time.Duration;
import java.util.List;
import org.mockito.ArgumentCaptor;

ArgumentCaptor<Duration> delayCaptor =
        ArgumentCaptor.forClass(Duration.class);

// After the SUT performed two waits:
verify(waiter, times(2)).pause(delayCaptor.capture());

assertEquals(
        List.of(Duration.ofMillis(100), Duration.ofMillis(200)),
        delayCaptor.getAllValues());
```

**Two points to remember:**

1. `getAllValues()` returns **all captured arguments**, whereas `getValue()` returns only the most recent one.
2. Verification must match the **exact invocation count** before reading captured data. If the SUT waited only once, `times(2)` fails; read the wanted/actual mismatch instead of masking it with `any()`.

### Captor or `InOrder`?

- Use a **captor** when your primary goal is inspecting the **list of requested wait intervals**.
- Use **`InOrder`** when you must guarantee **gateway → waiter → gateway → waiter → gateway**.
- Use a **recording fake** when many tests inspect delay lists without repeating Mockito verification boilerplate.
- They can be combined, yet avoid repeating all three checks for the same fact in every test; pick what **protects the contract with the fewest unnecessary constraints**.

## 13. Multi-Outcome Sequences and the "Last Answer Repeats" Trap

`thenThrow(...).thenReturn(...)` is handy for short cases. By nature, however, it is **sequential stubbing on matching calls** rather than an automatically bounded protocol.

For example:

```java
when(gateway.fetchPrice("SKU-BAG"))
        .thenThrow(new TemporaryCatalogException("503"))
        .thenReturn(125_000L);
```

If a bug causes the service to **call the gateway one more time after succeeding**, the extra call still receives 125,000 VND. An assertion checking only the return value misses the extra interaction.

Proper detection in a unit test:

```java
verify(gateway, times(2)).fetchPrice("SKU-BAG");
```

Call count is a core aspect of retry policy because it governs **load on external systems**, cost, rate limiting, and potential side effects.

### Unused Trailing Answers in a Sequence May Not Trigger Strict Stubbing

When you declare **a single stubbing chain with consecutive answers**, strict stubbing checks primarily **whether that stubbing was used at all**. Do not assume Mockito will fail if the SUT succeeds on the first step and leaves trailing answers unconsumed. To enforce exact call counts, **verify gateway calls** and assert `attempts` on the result.

On the other hand, declaring **two separate stubbings** for two different arguments when the SUT calls only one can trigger `UnnecessaryStubbingException` under `STRICT_STUBS`. Keep sequences inside the specific test and never pre-declare extra branches "just in case."

## 14. `thenAnswer`: Bounded Scripts and Observability

When you want tests to **fail immediately if the SUT calls more times than prepared**, use `thenAnswer` backed by a queue. This snippet shows a standalone unit test for a short script without changing the SUT.

```java
import java.util.ArrayDeque;
import java.util.List;
import java.util.Queue;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class ScriptedAnswerTest {
    @Test
    void consumesExactlyThePreparedOutcomes() {
        PriceGateway gateway = mock(PriceGateway.class);
        RetryWaiter waiter = mock(RetryWaiter.class);

        Queue<Object> outcomes = new ArrayDeque<>(List.of(
                new TemporaryCatalogException("503"),
                Long.valueOf(145_000L)));

        when(gateway.fetchPrice("SKU-BAG")).thenAnswer(invocation -> {
            Object next = outcomes.poll();
            if (next == null) {
                throw new AssertionError(
                        "Gateway called after script was exhausted");
            }
            if (next instanceof RuntimeException error) {
                throw error;
            }
            return (Long) next;
        });

        RetryingPriceService sut = new RetryingPriceService(
                gateway,
                waiter,
                new RetryPolicy(3, java.time.Duration.ofMillis(100)));

        PriceQuote actual = sut.quote("SKU-BAG");

        assertEquals(new PriceQuote("SKU-BAG", 145_000L, 2), actual);
        assertTrue(outcomes.isEmpty());
        verify(gateway, times(2)).fetchPrice("SKU-BAG");
    }
}
```

**Strengths:**

- Each call **consumes one scripted outcome**.
- Exceeding scripted steps → fails early with a clear `AssertionError`, instead of silently repeating the final answer.
- `outcomes.isEmpty()` catches **unconsumed steps remaining in the script** (when full consumption is the test goal).

**Limitations:** `ArrayDeque` is not thread-safe. This example targets a **synchronous, single-threaded SUT**; never share a queue/`Answer` across concurrent tasks. In multi-threaded tests, use thread-safe structures, completion synchronization, and guarded outcome ordering. Moreover, an overly complex script can end up reimplementing retry logic inside the test, obscuring what is being tested.

### `thenAnswer` Must Not Replace Business Assertions

A test asserting only `outcomes.isEmpty()` does not prove the SUT returned the **right price/attempts** or waited the exact backoff. Keep business assertions independent of scripts and invocation counts. `Answer` is merely a **controlled data source**, not the retry policy.

## 15. Scripted Fake: Option for Larger Data-Driven Scenarios

When many tests need longer scripts, a local fake can be clearer than Mockito chains. In Java 17, use a `sealed interface` and records to model outcomes:

```java
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.List;

sealed interface CatalogOutcome
        permits QuotedPrice, TransientError, PermanentError {}

record QuotedPrice(long priceVnd) implements CatalogOutcome {}

record TransientError(String message) implements CatalogOutcome {}

record PermanentError(String sku) implements CatalogOutcome {}

final class ScriptedPriceGateway implements PriceGateway {
    private final Deque<CatalogOutcome> remaining;
    private int calls;

    ScriptedPriceGateway(List<CatalogOutcome> outcomes) {
        remaining = new ArrayDeque<>(outcomes);
    }

    @Override
    public long fetchPrice(String sku) {
        calls++;

        CatalogOutcome next = remaining.pollFirst();
        if (next == null) {
            throw new AssertionError(
                    "Unexpected gateway call #" + calls);
        }

        if (next instanceof QuotedPrice value) {
            return value.priceVnd();
        }
        if (next instanceof TransientError error) {
            throw new TemporaryCatalogException(error.message());
        }
        if (next instanceof PermanentError error) {
            throw new UnknownSkuException(error.sku());
        }

        throw new AssertionError("Unknown catalog outcome");
    }

    int calls() {
        return calls;
    }

    int remainingSteps() {
        return remaining.size();
    }
}
```

This fake enforces a **few intentionally simple rules**:

- Every call increments `calls` and consumes **one** outcome.
- If the SUT keeps calling after the script runs out, it throws `AssertionError`.
- If the SUT succeeds too early, `remainingSteps()` stays positive and the test detects it.
- No real HTTP, no real timeout handling, and no price caching.
- Queue and counter are not thread-safe; use only in sequential tests or guard with proper synchronization.

**Do not use a fake to "fix" the SUT:** the fake only supplies scripted outcomes; retry, stopping, and backoff decisions must stay inside `RetryingPriceService`.

## 16. Parameterized Tests: Controlled Scenario Tables

A test class can express success sequences via `@MethodSource`, making it easy to add cases without duplicating Arrange/Act/Assert boilerplate.

```java
import java.time.Duration;
import java.util.List;
import java.util.stream.Stream;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class RetryingPricePolicyTableTest {
    static Stream<Arguments> successfulScripts() {
        return Stream.of(
                Arguments.of(
                        "success first",
                        List.of(new QuotedPrice(140_000L)),
                        1,
                        List.of()),
                Arguments.of(
                        "one retry",
                        List.of(
                                new TransientError("503 #1"),
                                new QuotedPrice(140_000L)),
                        2,
                        List.of(Duration.ofMillis(100))),
                Arguments.of(
                        "two retries",
                        List.of(
                                new TransientError("503 #1"),
                                new TransientError("503 #2"),
                                new QuotedPrice(140_000L)),
                        3,
                        List.of(
                                Duration.ofMillis(100),
                                Duration.ofMillis(200)))
        );
    }

    @ParameterizedTest(name = "{0}")
    @MethodSource("successfulScripts")
    void followsScriptWithCorrectAttemptAndDelays(
            String scenario,
            List<CatalogOutcome> outcomes,
            int expectedAttempts,
            List<Duration> expectedDelays) {

        ScriptedPriceGateway gateway =
                new ScriptedPriceGateway(outcomes);
        RecordingRetryWaiter waiter = new RecordingRetryWaiter();

        RetryingPriceService sut = new RetryingPriceService(
                gateway,
                waiter,
                new RetryPolicy(3, Duration.ofMillis(100)));

        PriceQuote actual = sut.quote("SKU-BAG");

        assertEquals(140_000L, actual.priceVnd());
        assertEquals(expectedAttempts, actual.attempts());
        assertEquals(expectedAttempts, gateway.calls());
        assertEquals(0, gateway.remainingSteps());
        assertEquals(expectedDelays, waiter.delays());
    }
}
```

**Inside `@MethodSource`, supply data only:** the outcome list, expected attempts, and expected delays. Each invocation creates a **fresh fake and SUT**, never sharing queues or mocks.

This example requires `junit-jupiter-params` on the test classpath. `scenario` acts as the display name via `@ParameterizedTest(name = "{0}")`, so failure logs pinpoint the exact case.

### Why Not Cram Every Failure Into One Giant Table?

Cases like `UnknownSkuException`, `PriceLookupExhaustedException`, and `InterruptedException` require **different assertion shapes**, such as checking cause, interrupt flags, or attempt bounds. Those are clearer as dedicated `@Test` methods. Parameterization works best when **one contract** takes multiple datasets, not when forcing unrelated tests into one method.

## 17. Strict Stubbing: Do Not Pre-Stub "Every Possible Outcome"

A fixture counterexample:

```java
@BeforeEach
void setUp() {
    sut = new RetryingPriceService(
            gateway, waiter,
            new RetryPolicy(3, Duration.ofMillis(100)));

    // Avoid pre-stubbing for all tests:
    when(gateway.fetchPrice("SKU-BAG"))
            .thenThrow(new TemporaryCatalogException("503"))
            .thenReturn(125_000L);
}
```

If a test checks a **blank SKU input**, the SUT rejects before calling the gateway. The shared stub becomes **unused stubbing**, and `MockitoExtension` with strict stubbing raises `UnnecessaryStubbingException` after the test runs.

Better approach:

- `@BeforeEach` constructs only the SUT/fixture without unused stubs.
- Immediate-success tests set `thenReturn(price)`.
- Transient-then-success tests set `thenThrow(error).thenReturn(price)`.
- Invalid-input/validation tests **set zero stubs**.
- Permanent-error tests set only `thenThrow(UnknownSkuException)`.
- Exhaustion tests set the exact required failure outcomes.

**Never enable `lenient()` class-wide** just to keep bloated setup; in integrated practice, stubbing discipline itself is part of the verified result.

### A Chained Answer Can Still Need Invocation Count Verification

`thenThrow(...).thenReturn(...)` is **one stubbing for one invocation pattern** returning sequential answers. The fact that it was invoked at least once does not prove the entire plan was consumed. Thus strict stubbing and `verify(gateway, times(n))` answer **two different questions**.

## 18. Stubbing `void` Methods: `doThrow`, Not `when(void)`

The main tests rarely need to stub `waiter`, because a `void` method on a Mockito mock does not call `Thread.sleep` by default. Only the interruption case needs a custom reaction:

```java
InterruptedException failure =
        new InterruptedException("Interrupted while waiting");

doThrow(failure)
        .when(waiter).pause(Duration.ofMillis(100));
```

You cannot write:

```java
// Invalid Java syntax because pause(...) returns void:
// when(waiter.pause(Duration.ofMillis(100)))
//         .thenThrow(failure);
```

When the SUT calls `waiter.pause(...)`, the mock throws that exact `InterruptedException`. The test checks that the SUT **restores the interrupt flag** and stops calling the gateway.

### When Should You Verify the Exact Exception Type?

When code is expected to **wrap errors** in `RetryInterruptedException`, tests should verify:

- The exception class emitted by the SUT.
- Whether `cause` is the simulated `InterruptedException`.
- `Thread.currentThread().isInterrupted()` at the point of observation.
- That the gateway was called only the attempts before interruption.
- Cleanup of the interrupt flag in `finally` to avoid affecting other tests.

This is an example of a **critical side effect** of a retry policy, not arbitrary verification.

## 19. Do Not Retry Every Error: Classify and Fail Fast

A common buggy loop:

```java
// COUNTEREXAMPLE: catching every RuntimeException.
try {
    return gateway.fetchPrice(sku);
} catch (RuntimeException anyFailure) {
    // sleep and retry all errors...
}
```

This would even retry:

- `IllegalArgumentException` from bad input.
- `UnknownSkuException` when the SKU does not exist.
- `IllegalStateException` from an invalid price.
- A programming bug like `NullPointerException` inside an adapter.
- Security/authorization errors or 4xx responses not classified as transient.

Consequences: amplified load, hidden data/logic bugs, longer failure latency, and potential retry storms. Instead, **the adapter classifies causes**, and the SUT retries only error types allowed by policy, such as `TemporaryCatalogException`.

### Should-Retry / Should-Not-Retry Table

| Situation | Retry under lesson policy? | Why |
| --- | --- | --- |
| Gateway temporarily unavailable | **Yes**, within limit | Likely recoverable after short wait. |
| Gateway returns valid price | **No** | Already has result; stop immediately. |
| SKU does not exist | **No** | Same input will not become valid on retry. |
| Blank/null SKU | **No** | Validation error before I/O. |
| Price `<= 0` | **No** | Invalid data; error not classified as transient. |
| Wait throws `InterruptedException` | **No** | Must respect interrupt signal. |
| Reached `maxAttempts` after transient errors | **No** | Limit reached; must return final error. |
| API timeout on operation with external side effects | **Not by default** | First call may have succeeded; needs idempotency/contract. |

**Do not classify retries mechanically from HTTP status codes alone.** For instance, status 429 may require honoring `Retry-After`; 503 must still respect deadlines and limits. Adapter logic and operational policy must be designed together.

## 20. Do Not Confuse Safe Retries With Safe Side Effects

A price-read service is a good teaching example because reads typically do not charge money, though even reads in production face **rate limits and cost**. For side-effecting operations such as `charge(payment)`, `sendEmail`, or `createOrder`, retrying can cause **duplicate transactions**.

Dangerous scenario:

1. Client calls `charge(orderId, amount)`.
2. Gateway processes the payment successfully, but **the response is lost**.
3. Client times out and retries automatically.
4. If the gateway lacks idempotency, the same order can be charged twice.

A Mockito test like:

```java
when(payments.charge("ORD-1", 300_000L))
        .thenThrow(new TemporaryCatalogException("timeout"))
        .thenReturn("AUTH-1");
```

uses an **illustrative** method/interface; it proves how the service reacts to **hypothetical inputs**, **not that a real payment gateway avoids double-charging**. Retrying side effects safely requires idempotency keys, transactions, or explicit provider contracts and matching integration tests.

**Never copy `RetryingPriceService` verbatim onto payment charges.** Retry policies must account for **idempotency**, side-effect bounds, and external operation state.

## 21. Linear, Exponential, and Jittered Backoff

This lesson uses **linear backoff** for easy observation: 100 ms → 200 ms. In high-traffic systems, other strategies may fit better:

| Strategy | Delay example | Strengths | What to test |
| --- | --- | --- | --- |
| **No wait** | 0, 0 | Simple, fast | Risk of retry storms under overloaded dependencies. |
| **Fixed** | 100, 100 | Easy to configure | Multiple retrying clients can synchronize bursts. |
| **Linear** | 100, 200 | Predictable steady growth | Upper cap to avoid excessive waits. |
| **Exponential** | 100, 200, 400 | Backs off sharply after repeated errors | Max-delay cap and overflow handling. |
| **Exponential + jitter** | Spread around tiers | Breaks synchronized client retry waves | Controllable random source for deterministic tests. |

Unit testing backoff should never compare **wall-clock runtime** to an exact span. Instead, inject:

- A **waiter/scheduler** to control or record wait intervals.
- An **injectable random source** when using jitter.
- A **clock/fake clock** when the policy has deadlines.
- A **retry policy** holding max attempts, max delay, and total deadline.

With jitter, never hardcode an arbitrary random range and write a flaky test. Test the jitter **formula/bounds** using a deterministic fake random source, and verify distribution properties in dedicated stress/performance suites.

## 22. Timeouts, Deadlines, and Total Retry Duration

Capping attempts does not guarantee a request finishes within an acceptable time. If a gateway hangs 30 seconds per attempt, three attempts take 90 seconds before even counting backoff.

A production policy usually also answers:

1. What is the **per-attempt timeout**?
2. What is the **overall deadline** for the whole request?
3. When the deadline is almost up, should we **skip backoff** or stop retrying?
4. Is there a **circuit breaker/bulkhead** protecting an overloaded dependency?
5. Are thread/task **cancellation and interruption** honored?
6. Where does the retry budget live so multiple layers do not multiply attempts?

This lesson **tests only attempt counts, error classification, and backoff requested by the SUT**. It does not verify real timeouts, circuit breakers, or network behavior.

### Avoiding Multi-Layer Nested Retries

If the service retries 3 times and the underlying HTTP client also retries 3 times, a single request can trigger up to **9 outbound calls** in the worst case. A `RetryingPriceService` unit test with a mocked `PriceGateway` sees only **3 port calls** and knows nothing about hidden HTTP-adapter retries. In production, define clear retry ownership and add integration tests to prevent unintended traffic amplification.

## 23. Testing Async Retries Differs From Synchronous Retries

The main example is **synchronous**: `gateway.fetchPrice` returns `long` or throws `RuntimeException`; `RetryWaiter.pause` may be interrupted.

If an API returns `CompletableFuture<Long>`, outcome sequences are modeled differently:

```java
import java.util.concurrent.CompletableFuture;

// Illustrative snippet for a different AsyncPriceGateway interface:
when(asyncGateway.fetchPrice("SKU-BAG"))
        .thenReturn(CompletableFuture.failedFuture(
                new TemporaryCatalogException("503")))
        .thenReturn(CompletableFuture.completedFuture(125_000L));
```

**Key difference:** `failedFuture` **returns a future already completed exceptionally** instead of throwing synchronously at call time. The SUT must attach `handle`/`exceptionallyCompose` stages to decide retries; an outer `try/catch` will not catch async completion failures.

When testing async retries:

- Use **real futures**, never mock `CompletableFuture`.
- Use pending futures when testing **no retry occurs before failure is known**.
- Control executors/schedulers with fakes or manual executors, never `Thread.sleep`.
- Await the **final business completion stage** before `verify(times(n))`.
- Distinguish `CompletionException` wrappers from their root cause.
- With concurrent workers, never share an `ArrayDeque` scripted fake or reconfigure active mocks without synchronization.

Returning two preset futures does **not automatically prove thread safety when two threads access shared state**. Concurrency and race conditions need dedicated tests targeting atomicity and invariants.

## 24. Diagnosing `TooManyActualInvocations` and `TooFewActualInvocations`

Retry tests are sensitive to invocation counts. When Mockito reports:

```text
Wanted 2 times
But was 3 times
```

check for **retrying after success**, off-by-one bugs, out-of-policy retries, or miscounted attempts in the test.

Conversely:

```text
Wanted 3 times
But was 2 times
```

can happen because:

- The SUT **succeeded on attempt 2** and stopped properly, while the test expected three calls.
- A permanent error occurred on attempt 2 so the policy stopped properly.
- An SUT bug stopped early on a transient error.
- A matcher in `verify` failed to match a call with a different SKU.
- The test verified **before an async callback completed**.

Never paper over the mismatch with `atLeastOnce()` just to turn the test green. **Max attempts and stopping conditions are core policy**, not optional details.

### Verify Exact Arguments

```java
verify(gateway, times(2)).fetchPrice("SKU-BAG");
```

is usually better than:

```java
verify(gateway, times(2)).fetchPrice(anyString());
```

when the SKU must stay identical across all retries. Overly broad matchers let a bug like "retried with a different SKU" pass unnoticed. On multi-parameter methods, if one parameter uses a matcher, wrap the rest with matchers like `eq(...)` per Mockito rules.

## 25. Testing "Exact Delays" vs. Testing "Waits Only When Needed"

Two checks can examine the same total delay yet enforce different contracts:

- Asserting `List.of(100ms, 200ms)` from a recording fake checks **which delay durations were requested**.
- Using `InOrder` checks that **waits occurred between attempts**.
- Using `verifyNoInteractions(waiter)` in success-first/permanent/invalid/no-retry cases checks **zero waiting when unnecessary**.
- Using `verify(gateway, times(maxAttempts))` in exhausted cases checks **no extra calls**.

**Buggy example:** an SUT calls the gateway three times consecutively and only afterward waits 100 ms and 200 ms. The delay list matches and the count matches, yet **the backoff policy was violated**. Whenever that bug matters, choose `InOrder` or a shared trace fake recording events from both gateway and waiter.

### Shared Event-Trace Fake

If you prefer not to couple to Mockito's `InOrder`, two fakes can append to a shared event list:

```java
List<String> trace = new ArrayList<>();

// Gateway fake: trace.add("fetch");
// Waiter fake: trace.add("wait:100");
// Gateway fake: trace.add("fetch");
// ...
assertEquals(
        List.of("fetch", "wait:100", "fetch", "wait:200", "fetch"),
        trace);
```

This is **illustrative pseudocode**, not a complete class. Both fakes must share the list and handle thread safety if tests ever run concurrently. `InOrder` in Section 8 is a complete, shorter alternative for synchronous Mockito tests.

## 26. Common Retry Test Design Smells

| Test smell | Problem | Improvement |
| --- | --- | --- |
| `Thread.sleep(300)` in tests | Slow, scheduler-dependent, flaky | Inject waiter/scheduler and assert `Duration`. |
| Mocking `RetryingPriceService.quote` itself | Skips the retry logic under test | Run real SUT, mock `PriceGateway`. |
| Asserting only final price | Misses extra calls or wrong backoff | Assert `attempts`, `times(n)`, and delays. |
| `thenThrow(T).thenReturn(v)` without verifying `times` | Last answer repeats on extra calls | Verify exact attempt count or use fail-on-exhaustion fake. |
| Retrying every `RuntimeException` | Hides validation/logic bugs and amplifies load | Retry only classified transient errors. |
| Ambiguity over `maxRetries = 3` (3 total vs. 4 total) | Off-by-one confusion | Name it `maxAttempts`, document "includes first call." |
| Waiting after the final attempt | Wastes time and breaks contract | Verify waiter received `maxAttempts - 1` calls on exhaustion. |
| Waiting before the first attempt | Adds needless latency | `InOrder` or assert no wait on immediate success. |
| Enabling `lenient` everywhere | Masks unused setup and mismatches | Stub tightly per scenario. |
| Using `anyString()` for gateway SKU | Retrying a mutated SKU passes unnoticed | Verify exact SKU or `eq(...)`. |
| Using `when(voidMethod())` | Invalid for `void` methods | `doThrow(...).when(waiter).pause(...)`. |
| Swallowing `InterruptedException` | Worker keeps running after cancellation | Restore interrupt flag, stop, assert cause. |
| Sharing `ArrayDeque` fake/script across threads | Not thread-safe, nondeterministic order | One script per test; test concurrency separately. |
| Retrying non-idempotent charge calls | Can double-charge | Idempotency keys/contracts and integration tests. |
| Mock gateway test claiming HTTP timeouts work | Mocks perform no real I/O | Adapter/HTTP integration tests. |
| Nesting retries across multiple layers | Multiplies outbound load | Assign single-layer retry ownership. |

## 27. Checklist for Reviewing a Retry Policy Test Suite

1. **Does the real SUT run?** Tests do not call mocks just to echo back stubs.
2. **Is `maxAttempts` clearly defined?** Does it include the initial call or retries only?
3. **Do scripts contain only necessary outcomes?** No unrelated long chains.
4. **Is immediate first-attempt success tested?** One gateway call, zero waiter calls.
5. **Is transient-then-success tested?** Exact attempts and exact price.
6. **Is transient exhaustion tested?** Final cause preserved, exact call count, no wait after last call.
7. **Are permanent errors tested?** Zero retries.
8. **Are bad inputs / invalid prices tested?** Never retried indiscriminately.
9. **Are interruption/cancellation tested where required?** Stops and preserves interrupt state.
10. **Is `Thread.sleep` eliminated from unit tests?** Waiter/scheduler is test-controlled.
11. **Are backoff intervals and positions verified?** Using captor/fake/`InOrder` as appropriate.
12. **Are call counts verified?** Do not trust chained stubs to self-bound invocations.
13. **Are matchers tight enough?** SKU/correlation ID remains consistent across retries.
14. **Is Mockito strict stubbing kept useful?** No unused stubs in `@BeforeEach`, no broad `lenient`.
15. **Is oververification avoided?** Verify ordering only when part of the contract.
16. **Are idempotency assumptions accurate?** Especially for payments, emails, and order creation.
17. **Are unit and integration scopes separated?** Mocks do not test real networks.
18. **Are deadlines/timeouts/retry budgets owned at the right layer?** Untested aspects are documented.
19. **Are scripted fakes used in the right threading model?** Single-threaded or thread-safe if concurrent.
20. **Do tests serve as living policy documentation?** Test names and data express the rules.

## 28. Self-Check Exercises

### Exercise 1. Counting Attempts Accurately

Policy `maxAttempts = 3`; the gateway fails transiently on call 1 and succeeds on call 2. How many **retries** and how many **attempts** occurred?

**Answer:** **1 retry**, **2 total attempts**. The SUT returns `PriceQuote(..., attempts=2)` and requests a single 100 ms wait.

### Exercise 2. Why Verify `times(n)`?

Mockito stubs `thenThrow(T).thenReturn(125000L)`; the SUT returns 125000L. Does that prove only two gateway calls happened?

**Answer:** No. The final answer in the chain can be reused for subsequent calls. You need `verify(gateway, times(2)).fetchPrice(sku)` or a fake that fails when the script runs out.

### Exercise 3. Permanent Error on Attempt 2

The script is `T → UnknownSkuException`. With `maxAttempts = 3`, does the SUT make a third call?

**Answer:** No. After the first transient error, the SUT waits and retries. Upon hitting a permanent error on attempt 2, it propagates the exception and stops; two calls total, one backoff.

### Exercise 4. Exhausted Attempts

Script `T → T → T`, `maxAttempts = 3`, base delay 100 ms. How many times is the gateway called, and how many times is the waiter called?

**Answer:** Gateway **3** times; waiter **2** times with 100 ms and 200 ms. No wait after attempt 3; the SUT throws `PriceLookupExhaustedException` whose cause is the transient error from attempt 3.

### Exercise 5. Price Equals 0

The gateway returns `0L` on attempt 1. Should it retry immediately?

**Answer:** Not under this lesson's contract. That is an invalid-data response, so the SUT throws `IllegalStateException`. Only `TemporaryCatalogException` is retried.

### Exercise 6. Stubbing Checked Exceptions

`PriceGateway.fetchPrice` does not declare `throws IOException`. Can you call `thenThrow(new IOException())` directly?

**Answer:** No; it violates the method signature and Mockito rejects it during configuration. The adapter should wrap network errors into a policy-classifiable exception, or declare the checked exception on the interface if that is the contract.

### Exercise 7. What Value Does `InOrder` Add?

A test already verifies `gateway times(3)` and `waiter.pause(100/200)`. Why still consider `InOrder`?

**Answer:** Counts and delays alone do not prove the waiter was called **between** attempts. `InOrder` catches a broken schedule like "call three times consecutively, then wait," which violates backoff semantics.

### Exercise 8. Why Not Sleep to Test Backoff?

**Answer:** `Thread.sleep` slows tests down and couples them to scheduler/CI timing. Use a fake/mock waiter to check `Duration` and call sequence deterministically; test real schedulers at an appropriate layer.

### Exercise 9. Interruption

The waiter throws `InterruptedException`. What must the SUT do?

**Answer:** Stop retrying, restore `Thread.currentThread().interrupt()`, and throw an appropriate exception. Tests verify the flag, cause, and prior gateway call count, then clear the flag in `finally` if running on the JUnit thread.

### Exercise 10. `@BeforeEach` Triggering Unused Stubbing

A validation test passes a blank SKU, while `@BeforeEach` stubs the gateway for `"SKU-BAG"`. What error occurs and how do you fix it?

**Answer:** Under `STRICT_STUBS`, Mockito throws `UnnecessaryStubbingException` because the gateway was never called. Move stubs into tests that actually call the gateway; leave validation tests unstubbed.

### Exercise 11. Why Not Retry Charges Like Price Reads?

**Answer:** Timeouts can happen **after the charge already succeeded**, so retrying can duplicate side effects. Idempotency keys/contracts and integration tests are required; never blindly reuse read-retry policies for charges.

### Exercise 12. Queue-Backed Fake

A scripted fake has two outcomes, yet the SUT calls the gateway a third time. What should the fake do?

**Answer:** Throw a clear test failure such as `AssertionError("Unexpected gateway call")` instead of repeating the last value; tests should also assert call counts.

### Exercise 13. Async Callbacks

A mock returns `CompletableFuture.failedFuture(T)` rather than throwing `T` synchronously. Why might a `try/catch` around the method call fail to catch the error?

**Answer:** The method returns a **future**, and the error lives in the completion stage; errors must be handled inside the async chain and verified on the final stage, not merely via a `catch` around future creation.

### Exercise 14. Mock vs. Fake

In the example, is `RecordingRetryWaiter` a mock or a fake?

**Answer:** It is a **recording fake** with a real implementation storing `Duration` values in a list, without Mockito stubbing. `RetryWaiter` can also be mocked with Mockito and verified/captured; pick whichever states the test's intent most clearly.

### Exercise 15. Bug Changing SKU on Retry

Attempt 1 queries `SKU-BAG`, attempt 2 queries `SKU-OTHER`. Does `verify(gateway, times(2)).fetchPrice(anyString())` catch the bug?

**Answer:** No. The broad matcher only counts two non-null strings; verify the exact SKU or assert invocation arguments to ensure retries target **the same request**.

### Exercise 16. Does Strict Stubbing Check Exact Sequence Consumption?

`when(gateway.fetchPrice(SKU)).thenThrow(T).thenReturn(price)` is called once by the SUT. Can you assume strict stubbing guarantees catching the unconsumed `thenReturn`?

**Answer:** No. A chained stubbing may count as used once an invocation hits it; always verify `times`/attempts or use a fake checking full script consumption.

### Exercise 17. Nested Retries

The service retries 3 times and the HTTP adapter retries 3 times internally. What are the min/max outbound calls in the all-failure branch?

**Answer:** If each service attempt triggers three HTTP retries, up to **9 outbound calls** occur. A unit test mocking at the service boundary sees only three port calls, so define retry ownership clearly and add integration tests to catch traffic amplification.

### Exercise 18. Jitter and Deterministic Tests

A policy adds random jitter to delays. Should tests assert duration equals one fixed random number?

**Answer:** No. Inject a controllable random/seed source and test the delay formula/bounds, or test statistical distribution in a dedicated suite. Unit tests must not depend on an uncontrolled random roll.

### Exercise 19. Calls Continuing After Success

The SUT receives a valid price on attempt 2 yet makes attempt 3 anyway. Is this a policy bug?

**Answer:** Yes. The policy must stop immediately upon getting a valid result. A test asserting only the returned price might miss this; `verify(gateway, times(2))` and `InOrder`/scripted fakes catch it.

### Exercise 20. Unit Tests vs. Integration Tests

Does a Mockito test on `PriceGateway` prove real HTTP 503 responses are classified by the adapter as `TemporaryCatalogException`?

**Answer:** No. Mockito only simulates the exception configured by the test. Adapter/HTTP integration or contract tests are required to verify real status/timeout mapping and retry semantics.

## Takeaways

**Testing retry policies with controlled outcome sequences** begins by defining **which errors are retried, `maxAttempts`, stopping rules, and backoff**. In Java 17/JUnit 5/Mockito, use `thenThrow(...).thenReturn(...)` for transient → success, `thenThrow(first, second, last)` for exhaustion, `times(n)` for exact attempt counts, and `InOrder` to guard `gateway → wait → gateway`. Inject `RetryWaiter` or use a recording fake/`ArgumentCaptor` to verify delays **without real sleeping**; preserve interrupts, never retry validation/permanent errors, and avoid redundant stubbing. When strict script bounds are needed, use `thenAnswer` or a queue fake while keeping business assertions independent. **Never treat mocked success as proof of real I/O or idempotency:** safe retries, deadlines, timeouts, and external system behavior must be designed and tested at the right layers.
