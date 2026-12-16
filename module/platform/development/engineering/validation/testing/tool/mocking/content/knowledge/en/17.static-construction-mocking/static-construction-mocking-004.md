# Managing MockedStatic Scope with try-with-resources

In the **Static and Construction** chapter of the `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING` module, we practice using **test doubles** and **Mockito** to isolate dependencies in Java unit tests. Most dependencies should be passed via constructors and replaced by ordinary mocks or fakes. However, legacy code sometimes calls a `static` method directly, such as a transaction ID generator, system clock lookup, or external utility. When you cannot immediately redesign the code, **`Mockito.mockStatic(...)`** lets you override a static method's response within **a bounded scope**.

The most important issue is not the `mockStatic` syntax, but **lifecycle management**: a static mock should exist only for the exact test section that needs it, must be closed reliably, and must never leak into other test cases. The most fitting Java construct is **`try-with-resources`**, because `MockedStatic<T>` can be closed as a resource.

> **Principle:** create `MockedStatic` right before it is needed, configure it, run the SUT and `verify` inside the `try` block; after the closing `}`, the static mock is closed and normal class behavior is restored for that thread.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish an ordinary instance mock from mocking a `static` method using `MockedStatic<T>`.
2. Use `try (MockedStatic<T> mocked = Mockito.mockStatic(T.class)) { ... }` to guarantee closing the mock, even when the test throws an exception.
3. Use `mocked.when(...)`, `mocked.verify(...)`, `mocked.verifyNoInteractions()`, and `times(...)` within the proper scope.
4. Explain why a static mock affects only **the thread that created it**, the risks when code runs asynchronously, and what happens when attempting to open two static mocks for the same class on the same thread.
5. Recognize when to replace static mocking with **dependency injection**, `Clock`, an ID provider, or a simple fake so tests remain resilient to refactoring.

## 2. What Is a Static Mock and How Does It Differ from a Regular Mock?

With an interface collaborator:

```java
PaymentGateway payment = org.mockito.Mockito.mock(PaymentGateway.class);
when(payment.charge("REF-01", 250_000L)).thenReturn("TX-900");
```

Only calls to the **`payment` instance** are controlled by Mockito. But if the SUT calls `LegacyOrderIds.nextCode()` directly, there is no collaborator instance to swap via the constructor. Mockito provides:

```java
try (MockedStatic<LegacyOrderIds> ids =
             Mockito.mockStatic(LegacyOrderIds.class)) {

    ids.when(LegacyOrderIds::nextCode)
       .thenReturn("TEST-REF-001");

    // Static calls to LegacyOrderIds on the current thread
    // within this scope are governed by the configuration above.
}
```

`MockedStatic<LegacyOrderIds>` is **an object managing a mock scope**, not an instance of `LegacyOrderIds`. For synchronous tests running on the same thread, Mockito intercepts static calls on that class while the scope remains active.

| Property | Instance mock | `MockedStatic<T>` |
| --- | --- | --- |
| Controlled target | Calls on a mock instance | `static` calls on a class within the active scope |
| Configuring response | `when(mock.method()).thenReturn(...)` | `mocked.when(() -> Type.method()).thenReturn(...)` |
| Verifying calls | `verify(mock).method(...)` | `mocked.verify(() -> Type.method())` |
| Typical lifecycle | Per test method / fixture | **`try-with-resources`**, short-lived and explicitly closed |
| Impact on other threads | Can be accessed by shared mock references | Mockito static mocking is **managed per thread**; does not propagate automatically to worker threads |
| When preferred | Dependencies via interface / constructor | Hard-to-replace static call sites in legacy code |

**Important distinction:** a static mock is not like `Mockito.spy(...)`. A spy can run real methods by default; a static mock created with `mockStatic(Type.class)` normally uses the **mock's default answer** for unstubbed calls rather than forwarding every call to the real method by default.

## 3. Resource-Closing Mechanism of `try-with-resources`

Java provides the construct:

```java
try (SomeAutoCloseable resource = openResource()) {
    // Operations while the resource is open.
}
// Java calls resource.close() automatically upon leaving the block.
```

`MockedStatic<T>` exposes a `close()` API, so we can write:

```java
try (MockedStatic<LegacyOrderIds> ids =
             Mockito.mockStatic(LegacyOrderIds.class)) {
    ids.when(LegacyOrderIds::nextCode)
       .thenReturn("TEST-REF-001");

    assertEquals("TEST-REF-001", LegacyOrderIds.nextCode());
}
// Subsequent static calls are no longer affected by the stubbing above.
```

**What happens when exiting the `try` block?**

- Reaching the end of the block normally: Java closes the resource.
- Executing `return`, `break`, or throwing an exception inside the block: Java still executes `close()` before transferring control outside.
- A test assertion fails: `try-with-resources` still closes the resource as the block exits.
- If code creates `MockedStatic` without closing it, the static mock can remain active on the thread that created it, affecting subsequent tests executed on that same thread.

Visualized:

```mermaid
flowchart TD
    A["Start test"] --> B["Open try (MockedStatic ...)"]
    B --> C["Configure mocked.when(...)"]
    C --> D["Run SUT on the same thread"]
    D --> E["Assert result + mocked.verify(...)"]
    E --> F{"Exit try block"}
    F -->|Normal| G["Close MockedStatic"]
    F -->|Exception / assertion fail| G
    G --> H["Real static behavior restored for current thread"]
```

**Do not** call `mocked.verify(...)` after the resource is closed. All stubbing and verification related to the static mock scope should stay **inside the `try` block**. Checking real behavior after closing is a **separate** step and must not use the closed `mocked` object.

### Lifecycle control example

Suppose a static class provides real identifiers starting with `PROD-`:

```java
import java.util.UUID;

final class LegacyOrderIds {
    private LegacyOrderIds() {}

    static String nextCode() {
        return "PROD-" + UUID.randomUUID();
    }
}
```

With a static mock:

```java
try (MockedStatic<LegacyOrderIds> ids =
             Mockito.mockStatic(LegacyOrderIds.class)) {
    ids.when(LegacyOrderIds::nextCode)
       .thenReturn("TEST-REF-001");

    assertEquals("TEST-REF-001", LegacyOrderIds.nextCode());
    ids.verify(LegacyOrderIds::nextCode);
}

String realCode = LegacyOrderIds.nextCode();
assertTrue(realCode.startsWith("PROD-"));
```

The final assertion does not require knowing the random `UUID` value; it simply proves that calls after the `try` block return to the real implementation and no longer receive `TEST-REF-001`. This is an **API illustration pattern**; a full unit test example with an SUT follows below.

## 4. Java Example: An SUT with a Legacy Static Call

Suppose `OrderSubmissionService` is the SUT: it validates requests, generates a reference code via a legacy static class, requests a charge, and publishes an event. We cannot replace `LegacyOrderIds.nextCode()` with dependency injection during the current maintenance pass, yet we still want to test the **real SUT** without depending on random codes.

The following Java 17 types can be placed in separate files in the same package:

```java
import java.util.UUID;

final class LegacyOrderIds {
    private LegacyOrderIds() {}

    static String nextCode() {
        return "PROD-" + UUID.randomUUID();
    }
}

interface PaymentGateway {
    String charge(String reference, long amountVnd);
}

interface SubmissionPublisher {
    void publish(OrderSubmitted event);
}

record OrderSubmitted(
        String reference,
        String customerId,
        long amountVnd,
        String transactionId) {}

final class OrderSubmissionService {
    private final PaymentGateway payment;
    private final SubmissionPublisher publisher;

    OrderSubmissionService(
            PaymentGateway payment,
            SubmissionPublisher publisher) {
        this.payment = payment;
        this.publisher = publisher;
    }

    OrderSubmitted submit(String customerId, long amountVnd) {
        if (customerId == null || customerId.isBlank()
                || amountVnd <= 0) {
            throw new IllegalArgumentException("Invalid submission");
        }

        String reference = LegacyOrderIds.nextCode();
        String transactionId = payment.charge(reference, amountVnd);

        OrderSubmitted event = new OrderSubmitted(
                reference, customerId, amountVnd, transactionId);
        publisher.publish(event);
        return event;
    }
}
```

**What we want to prove:**

- Given valid input, the SUT uses the **generated reference code**, requests charging the **exact amount**, and publishes an event with the **right data**.
- Given invalid input, the SUT rejects it **before** generating a code and calls neither payment nor publisher.
- When the payment gateway reports an error, the SUT does not publish a success event.
- We do not test Java's `UUID` generation algorithm; we only control the value supplied to the SUT.

`LegacyOrderIds` is the temporary replacement target at a **hard-to-change seam**. Interface-backed collaborators (`PaymentGateway`, `SubmissionPublisher`) should remain ordinary mocks rather than turning the whole system into static mocks.

## 5. JUnit 5 + Mockito: Complete Example with `try-with-resources`

Assume the project includes JUnit Jupiter, `mockito-core`, and `mockito-junit-jupiter` with a Mockito version supporting static mocking. Create `OrderSubmissionServiceTest.java` in the same package as the types above:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.MockedStatic;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.mockStatic;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class OrderSubmissionServiceTest {
    @Mock PaymentGateway payment;
    @Mock SubmissionPublisher publisher;

    private OrderSubmissionService sut;

    @BeforeEach
    void setUp() {
        sut = new OrderSubmissionService(payment, publisher);
    }

    @Test
    void publishesEventWithControlledReferenceAndClosesScope() {
        // Arrange: MockedStatic exists only within this try block.
        try (MockedStatic<LegacyOrderIds> ids =
                     mockStatic(LegacyOrderIds.class)) {
            ids.when(LegacyOrderIds::nextCode)
               .thenReturn("TEST-REF-001");
            when(payment.charge("TEST-REF-001", 250_000L))
                    .thenReturn("TX-900");

            // Act: run the real SUT on the same thread.
            OrderSubmitted actual = sut.submit("C-7", 250_000L);

            // Assert: outputs and meaningful side effects.
            OrderSubmitted expected = new OrderSubmitted(
                    "TEST-REF-001", "C-7", 250_000L, "TX-900");
            assertEquals(expected, actual);
            verify(payment).charge("TEST-REF-001", 250_000L);
            verify(publisher).publish(expected);

            // Static verify must occur before closing.
            ids.verify(LegacyOrderIds::nextCode);
        }

        // Static mock is closed; real calls work again.
        assertTrue(LegacyOrderIds.nextCode().startsWith("PROD-"));
    }

    @Test
    void rejectsInvalidInputBeforeCallingStaticOrGateways() {
        try (MockedStatic<LegacyOrderIds> ids =
                     mockStatic(LegacyOrderIds.class)) {
            // Arrange: no stub needed because SUT must stop before generating ID.

            // Act + Assert
            assertThrows(IllegalArgumentException.class,
                    () -> sut.submit("   ", 250_000L));

            // No ID generated, no payment charged, no event published.
            ids.verifyNoInteractions();
            verifyNoInteractions(payment, publisher);
        }
    }

    @Test
    void paymentFailureBlocksPublishingAndReleasesStaticScope() {
        try (MockedStatic<LegacyOrderIds> ids =
                     mockStatic(LegacyOrderIds.class)) {
            ids.when(LegacyOrderIds::nextCode)
               .thenReturn("TEST-REF-002");
            when(payment.charge("TEST-REF-002", 250_000L))
                    .thenThrow(
                            new IllegalStateException("Payment unavailable"));

            // SUT must propagate the error to the caller.
            assertThrows(IllegalStateException.class,
                    () -> sut.submit("C-7", 250_000L));

            // ID generation and charge were attempted;
            // success event must not be published.
            ids.verify(LegacyOrderIds::nextCode);
            verify(payment).charge("TEST-REF-002", 250_000L);
            verifyNoInteractions(publisher);
        }

        // Even when the tested scenario is a failure, try still closes.
        assertTrue(LegacyOrderIds.nextCode().startsWith("PROD-"));
    }
}
```

### Reading the First Test via Arrange–Act–Assert

1. **Arrange:** `mockStatic(LegacyOrderIds.class)` opens the scope; `ids.when(LegacyOrderIds::nextCode).thenReturn(...)` sets the fixed code. `when(payment.charge(...)).thenReturn(...)` controls the payment gateway's response.
2. **Act:** `sut.submit(...)` runs real logic and calls `LegacyOrderIds.nextCode()` on the **same thread** where the test opened the static mock.
3. **Assert:** `assertEquals` checks the `OrderSubmitted` record; `verify(payment)` and `verify(publisher)` protect important side effects; `ids.verify(...)` checks the static call inside the scope.
4. **Close:** when the `try` block finishes, Java invokes `close()` on `MockedStatic`, and `LegacyOrderIds.nextCode()` reverts to the real implementation.

**Subtle point:** `ids.verify(LegacyOrderIds::nextCode)` checks for one call by default without needing `times(1)`. However, the number of ID generations should only be treated as a contract if it truly matters. In a checkout flow, charging the right amount and publishing the right event are usually more worth protecting than counting every internal helper call.

### Why does the error test still use `try-with-resources`?

The third test uses `assertThrows(...)` to catch the error **thrown by the SUT**. If any assertion fails or an unexpected exception escapes the `try` block, `try-with-resources` still guarantees the resource closes upon leaving the block. This prevents one failing test from causing many subsequent tests to fail due to lingering mocking state.

## 6. Stubbing and Verification Syntax of `MockedStatic`

A static mock has its own API:

```java
try (MockedStatic<LegacyOrderIds> ids =
             mockStatic(LegacyOrderIds.class)) {

    // Stubbing: verification-lambda represents the static invocation.
    ids.when(() -> LegacyOrderIds.nextCode())
       .thenReturn("TEST-REF-003");

    // Equivalent with method reference when there are no parameters:
    // ids.when(LegacyOrderIds::nextCode).thenReturn("TEST-REF-003");

    String result = LegacyOrderIds.nextCode();

    assertEquals("TEST-REF-003", result);
    ids.verify(() -> LegacyOrderIds.nextCode());
}
```

Here, `ids.when(...)` **differs** from `Mockito.when(...)` on an instance mock: the lambda or method reference provides a **description of the static invocation** for Mockito to record. Do not write `when(LegacyOrderIds.nextCode()).thenReturn(...)` thinking that manages a static mock; that syntax neither uses the `MockedStatic` object nor expresses the managed scope properly.

### When the static method takes arguments

Use a lambda to express calls with parameters. Example API of a legacy class:

```java
final class LegacyZoneFees {
    private LegacyZoneFees() {}

    static long feeFor(String zone, int weightKg) {
        return "CITY".equals(zone)
                ? weightKg * 7_000L
                : weightKg * 15_000L;
    }
}
```

A syntax illustration snippet:

```java
try (MockedStatic<LegacyZoneFees> fees =
             mockStatic(LegacyZoneFees.class)) {
    fees.when(() -> LegacyZoneFees.feeFor("CITY", 2))
        .thenReturn(99_000L);

    assertEquals(99_000L, LegacyZoneFees.feeFor("CITY", 2));
    fees.verify(() -> LegacyZoneFees.feeFor("CITY", 2));
}
```

**Note:** this is only an API example of static mocking. The test above confirms the stubbed response rather than **running an SUT with business logic**, so it should not be treated as a full test of fee-calculation rules. In real tests, the `feeFor(...)` call must originate from the real SUT.

Argument matchers can be used inside the lambda when appropriate:

```java
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.eq;

try (MockedStatic<LegacyZoneFees> fees =
             mockStatic(LegacyZoneFees.class)) {
    fees.when(() -> LegacyZoneFees.feeFor(eq("CITY"), anyInt()))
        .thenReturn(20_000L);

    // Suppose the SUT has called LegacyZoneFees.feeFor("CITY", 3).
    fees.verify(() -> LegacyZoneFees.feeFor(eq("CITY"), anyInt()));
}
```

This is an **excerpt for a test with a corresponding SUT call**, not a standalone test. Matcher rules are the same as standard Mockito: if one argument uses a matcher, the remaining arguments in the **same invocation** must also use matchers like `eq(...)`. Avoid overly broad matchers: if the contract requires an exact weight, use a concrete value.

### Verifying call counts

`MockedStatic.verify(...)` has a variant taking a `VerificationMode`:

```java
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.never;

// Placed inside the try scope and after running the SUT.
ids.verify(LegacyOrderIds::nextCode, times(1));

// If the SUT must reject input before generating an ID:
ids.verify(LegacyOrderIds::nextCode, never());

// When forbidding any static call on the class within the scope:
ids.verifyNoInteractions();
```

`ids.verifyNoInteractions()` only makes sense if you want to assert **no static method at all** on the mocked class was called in that scope. If you only need to forbid one method, `never()` expresses the right constraint level. `verifyNoMoreInteractions()` is also available to catch unverified calls, though it should not be used indiscriminately because it easily couples tests to implementation details.

## 7. Pitfall: A Static Mock Does Not Replace Only the Stubbed Method

When you open `mockStatic(LegacyOrderIds.class)`, in principle Mockito controls **all static methods of that class** inside the scope, not just `nextCode()`. With default mock creation, unstubbed static methods typically return **Mockito default values** instead of running the real implementation:

| Return type of unstubbed static method | Common default response example |
| --- | --- |
| `boolean` | `false` |
| `int`, `long`, primitive numbers | `0`, `0L` respectively |
| Reference types like `String` | Usually `null` (depending on default answer/config) |
| `void` | Does nothing |

Therefore, another helper in the same class can return unexpected data while the static mock is open, even if the test only intended to stub `nextCode`. This is why you should **keep the `try` block as small as possible** and consider alternative designs.

Mockito can support default answers such as `CALLS_REAL_METHODS`, but that makes unstubbed static methods **run real code**, which can trigger I/O or side effects; you must understand the risks clearly. Do not use real-method calling as a default workaround for missing stubs.

## 8. Thread Boundaries and Parallel Test Cases

A crucial point when using `MockedStatic` is that **Mockito static mocks are managed per the thread that creates the scope**. This differs from "globally replacing the class forever":

- A test opens `MockedStatic` on thread A; static calls occurring on **thread A** while the scope is active are mocked.
- If the SUT offloads work to a worker thread B, static calls on **B** generally do not inherit scope A's configuration.
- Closing the scope on A restores normal static behavior for A. Do not pass the `MockedStatic` object to another thread to use or close.
- Two tests running in parallel on different threads can have independent static mock scopes, though this does not imply tests sharing other global static state are safe.

```mermaid
flowchart TB
    A["JUnit test — Thread A"] --> B["try (MockedStatic<LegacyOrderIds>)"]
    B --> C["SUT calls nextCode() on A"]
    C --> D["Receives TEST-REF-001"]
    B -. "SUT delegates work" .-> E["Worker — Thread B"]
    E --> F["Calls nextCode() on B"]
    F --> G["Usually receives PROD-... from real method"]
```

### Mistake with asynchronous tasks

Suppose the SUT calls `CompletableFuture.supplyAsync(LegacyOrderIds::nextCode)` on another executor. Static mocking enabled inside the test thread's `try` block **does not guarantee** the worker thread uses the mocked code. Adding `Thread.sleep(...)` so the mock "has time to take effect" does not solve thread boundaries.

A better approach is to **inject the dependency** (e.g., `Supplier<String>` or a `ReferenceIdGenerator` interface) into the SUT, or use a controllable executor in unit tests. For concurrency problems, task handoff and completion must be tested deterministically.

### Two scopes for the same class on one thread

Avoid opening a second static mock for the **same class** while the first scope is still active on the same thread:

```java
try (MockedStatic<LegacyOrderIds> first =
             mockStatic(LegacyOrderIds.class)) {
    // Do not open another MockedStatic<LegacyOrderIds> here:
    // try (MockedStatic<LegacyOrderIds> second =
    //              mockStatic(LegacyOrderIds.class)) { ... }
}
```

In Mockito, that operation is typically rejected with a message that static mocking for the class is already registered on the current thread. If you need to change responses within the same test, reconfigure **the same `first` object**, or end the first scope and open a new one in a subsequent `try` block.

## 9. When Tests Fail: Avoiding Scope Leaks

Common anti-patterns:

### 9.1. Creating without closing

```java
// DO NOT DO THIS:
MockedStatic<LegacyOrderIds> ids =
        mockStatic(LegacyOrderIds.class);
ids.when(LegacyOrderIds::nextCode)
   .thenReturn("TEST-REF-001");

// If the test ends here, the scope was never closed.
// Subsequent tests on the same thread may be affected.
```

Replace with:

```java
try (MockedStatic<LegacyOrderIds> ids =
             mockStatic(LegacyOrderIds.class)) {
    ids.when(LegacyOrderIds::nextCode)
       .thenReturn("TEST-REF-001");
    // Run SUT and check inside here.
}
```

### 9.2. Manual closing without `finally`

```java
// Less safe:
MockedStatic<LegacyOrderIds> ids =
        mockStatic(LegacyOrderIds.class);

// If the assertion throws an error before close, close is skipped.
assertEquals("TEST-REF-001", LegacyOrderIds.nextCode());
ids.close();
```

The `assertEquals` line in this counterexample did not stub the reference code, yet the focus is **control flow**: any error before `close()` skips the close statement. Use `try-with-resources` or, in special infrastructure, proper `try/finally`.

### 9.3. Opening a static mock in `@BeforeAll` and keeping it across tests

An overly broad scope increases risk: some tests may run on another thread; changing execution order can cause unpredictable effects; stubbing/interactions across tests get mixed; missed cleanup leaks state. **Default to local scope inside each `@Test` method.**

If you genuinely need a complex fixture, ensure it closes on the proper thread and isolates each test; when those guarantees become hard to uphold, that is usually a sign to improve the design by replacing the static dependency with an instance collaborator.

### 9.4. Using static mocks to test implementation instead of contracts

A test like:

```java
ids.verify(LegacyOrderIds::nextCode);
ids.verifyNoMoreInteractions();
```

can be overly tight if calling a specific static helper is not contractual but an internal detail. For checkout, the more important questions are: **what reference code was passed to payment, is the amount right, is the event right, and does the failure branch block event publishing**.

Use `ids.verify(...)` when the goal is to prove the ID source was used or to protect forbidden-call behavior. Do not add `verifyNoMoreInteractions()` to every test simply because it exists.

### 9.5. Static-mocking core APIs or hard-to-instrument classes

Avoid static-mocking foundational classes such as `System`, `Thread`, class-loading classes, or APIs that the JVM/Mockito itself relies on. Static mocking depends on instrumentation, which may be unsupported or cause unsafe cycles/initialization on certain classes.

For time, **injecting `java.time.Clock`** is better than mocking `LocalDateTime.now()`. For IDs, injecting `Supplier<String>` or `ReferenceIdGenerator` is better than directly mocking `UUID.randomUUID()`. For external I/O, create a **gateway interface** and mock the instance.

## 10. Notes on Mockito Versions and Environments

Static mocking is not supported in every version and every runtime environment:

- Modern Mockito versions use the **inline mock maker** to support static mocking; in Mockito 5, the inline mock maker is the default configuration on supported JVM environments.
- With some older Mockito versions, projects needed an appropriate mock maker configuration (at one time via the `mockito-inline` artifact) rather than only the subclass mock maker. **Do not copy an old version dependency without checking your current setup.**
- On certain JVMs, containers, Android, or when agent/instrumentation restrictions apply, static mocking may not be supported or may require extra configuration.
- When `mockStatic` reports an unsupported error, read the message regarding the mock maker/JVM and project configuration. Do not try to work around the issue by leaving static mocks unclosed or mocking even more foundational classes.

The examples in this lesson assume Java 17, JUnit 5, and a Mockito/JVM setup **that supports `MockedStatic`**. This is technical guidance and does not replace verifying the actual library versions and runtime environment in your project.

## 11. Comparison with Mocking Object Construction

The chapter title mentions both **static** and **construction**. Mockito also has a constructor-related API, namely `Mockito.mockConstruction(Type.class)` with scope object `MockedConstruction<T>`. Both share the requirement to **close the scope** with `try-with-resources`, yet they are **not the same**:

| Tool | What does it intercept? | Example to consider |
| --- | --- | --- |
| `MockedStatic<T>` | Calls to `static` methods on class `T`. | `LegacyOrderIds.nextCode()`. |
| `MockedConstruction<T>` | Creating new objects via `new T(...)` within scope. | Legacy code creating a client directly without dependency injection. |
| Interface mock via constructor | Instance dependency passed into the SUT. | `new OrderSubmissionService(payment, publisher)`. |

Constructor mocking scope format example:

```java
// Syntax illustration; LegacyClient and the SUT using it
// must be defined according to the actual project.
try (MockedConstruction<LegacyClient> clients =
             Mockito.mockConstruction(LegacyClient.class)) {
    // When the SUT creates new LegacyClient(...) on this thread,
    // Mockito can supply a mock instance within the scope.
    // clients.constructed() lets you inspect created instances.
}
```

This is an **API pattern, not a standalone compiling test**, because `LegacyClient` is not defined in this lesson. This lesson's `menuLevel2` focus is **managing `MockedStatic`**; constructor mocking is mentioned solely to prevent confusing the two mechanisms.

Both are tools for handling hard-to-test seams in legacy code. Over the long term, **constructor injection / factory injection** usually produces easier-to-understand code and tests.

## 12. A Better Alternative: Inject the Reference ID Source

When allowed to refactor, you can remove the hard-coded static call from `OrderSubmissionService` using an interface:

```java
interface ReferenceIdGenerator {
    String nextCode();
}

final class UuidReferenceIdGenerator
        implements ReferenceIdGenerator {
    @Override
    public String nextCode() {
        return "PROD-" + java.util.UUID.randomUUID();
    }
}
```

Then the SUT receives the dependency:

```java
final class OrderSubmissionService {
    private final ReferenceIdGenerator ids;
    private final PaymentGateway payment;
    private final SubmissionPublisher publisher;

    OrderSubmissionService(
            ReferenceIdGenerator ids,
            PaymentGateway payment,
            SubmissionPublisher publisher) {
        this.ids = ids;
        this.payment = payment;
        this.publisher = publisher;
    }

    OrderSubmitted submit(String customerId, long amountVnd) {
        if (customerId == null || customerId.isBlank()
                || amountVnd <= 0) {
            throw new IllegalArgumentException("Invalid submission");
        }

        String reference = ids.nextCode();
        String transactionId = payment.charge(reference, amountVnd);
        OrderSubmitted result = new OrderSubmitted(
                reference, customerId, amountVnd, transactionId);
        publisher.publish(result);
        return result;
    }
}
```

**Note:** this is an **alternative version** of `OrderSubmissionService` from section 4; do not declare two classes with the same name in the same source file/package when compiling. `OrderSubmitted`, `PaymentGateway`, and `SubmissionPublisher` are reused from the earlier section.

The unit test then no longer needs `MockedStatic`:

```java
ReferenceIdGenerator ids = mock(ReferenceIdGenerator.class);
PaymentGateway payment = mock(PaymentGateway.class);
SubmissionPublisher publisher = mock(SubmissionPublisher.class);

when(ids.nextCode()).thenReturn("TEST-REF-001");
when(payment.charge("TEST-REF-001", 250_000L))
        .thenReturn("TX-900");

OrderSubmissionService sut =
        new OrderSubmissionService(ids, payment, publisher);

OrderSubmitted result = sut.submit("C-7", 250_000L);

assertEquals("TEST-REF-001", result.reference());
verify(payment).charge("TEST-REF-001", 250_000L);
verify(publisher).publish(result);
```

This snippet is a test method body, assuming appropriate JUnit/Mockito imports. The **main benefit** is not necessarily fewer lines in every case, but eliminating instrumentation of a static class, removing scope leak risks, and enabling more stable tests under multithreaded execution. `UUID` generation lives inside a small adapter that can be tested independently.

In simpler systems, `java.util.function.Supplier<String>` can also serve as a reference-code provider without creating a dedicated interface, as long as the name and contract are clear.

## 13. Workflow for Writing Tests with `MockedStatic`

Before using a static mock, follow this sequence:

1. **Identify the reason:** Is this truly a static dependency that cannot be replaced immediately? If an interface/`Clock` can be injected, prefer that approach.
2. **Choose one class and a narrow scope:** only mock `LegacyOrderIds` in scenarios that genuinely need to control the reference code.
3. **Open `try-with-resources`:** `try (MockedStatic<Type> mocked = mockStatic(Type.class)) { ... }`.
4. **Configure stubs deliberately:** use `mocked.when(Type::staticMethod).thenReturn(value)`. With arguments, use a lambda `() -> Type.method(args)`.
5. **Run the real SUT inside the `try` block on the same thread:** do not merely call the static method directly to prove Mockito returns the stubbed value.
6. **Assert outcomes then verify important interactions:** you can combine `verify(payment)`, `verify(publisher)`, and `mocked.verify(...)`.
7. **Exit the `try` block to close:** do not hold `MockedStatic` in a shared field or call `verify` after closing.
8. **Evaluate refactoring potential:** when time permits, replace the static call with an injectable collaborator to reduce reliance on instrumentation.

## 14. Self-Check Exercises

**Exercise 1.** Why does the following construct risk causing subsequent tests to fail?

```java
MockedStatic<LegacyOrderIds> ids =
        mockStatic(LegacyOrderIds.class);
ids.when(LegacyOrderIds::nextCode).thenReturn("TEST-REF-001");
// Missing ids.close().
```

**Hint:** The static mock can remain registered on the current thread after the test ends, causing subsequent calls to receive fake data or causing Mockito to reject opening another static mock for the same class. Wrap it in `try-with-resources`.

**Exercise 2.** Inside the `try` block, the SUT generates a code via `LegacyOrderIds.nextCode()`. Which API do you use to check the static call happened?

**Answer:** `ids.verify(LegacyOrderIds::nextCode)`, placed **before leaving** the `try` block. To check for exactly twice: `ids.verify(LegacyOrderIds::nextCode, times(2))`.

**Exercise 3.** On invalid input, the SUT must stop before the code generation step. How should this be tested?

**Hint:** `assertThrows(IllegalArgumentException.class, ...)`, `ids.verifyNoInteractions()` on the mocked static class, and `verifyNoInteractions(payment, publisher)` for gateways that must not be called.

**Exercise 4.** A test opens `MockedStatic` on the main thread, but the SUT invokes the static method inside `CompletableFuture.supplyAsync(...)`. Can you expect the stub on the main thread to apply to the worker thread by default?

**Answer:** No. Mockito static mock scope is managed per thread; design an injectable dependency or control asynchronous execution instead of assuming the mock carries across threads.

**Exercise 5.** Why can `mockStatic(LegacyOrderIds.class)` cause **another** static helper in the class to return `null` or a default value?

**Answer:** A static mock manages the entire class within its scope, not just the stubbed method. Unstubbed methods normally use Mockito's default answer instead of running real logic.

**Exercise 6.** After configuring `ids.when(LegacyOrderIds::nextCode).thenReturn("TEST")`, the test exits the `try` block and then calls `ids.verify(...)`. Is that valid?

**Answer:** No. `ids` is already closed and should no longer be operated on as an active scope. Perform verification before leaving the block.

**Exercise 7.** A new project can pass `ReferenceIdGenerator` into the constructor. Should static mocking be chosen simply because a snippet is shorter?

**Answer:** Normally no. Constructor injection makes dependencies explicit, avoids needing static instrumentation, supports parallel testing, and offers better maintainability. Static mocking is most useful for legacy code that cannot yet be refactored.

**Exercise 8.** Distinguish `MockedStatic` and `MockedConstruction` by the behavior they replace.

**Answer:** `MockedStatic` controls **static method** calls; `MockedConstruction` controls **object instantiation via constructors** within scope. Both have lifecycles that must be closed and do not replace proper dependency injection design.

## Takeaways

**`MockedStatic` must be managed as a resource with a finite lifecycle.** Open with `try (MockedStatic<T> mocked = mockStatic(T.class))`, stub with `mocked.when(...)`, run the SUT and `verify` inside the block, and let Java `close()` it on exit, even when the test fails. Mockito's static mocking is managed **per thread**; it does not automatically apply to worker threads and can change the responses of other static methods on the same class while the scope is open. Use this tool deliberately at hard-to-modify seams in legacy code, while preferring **passing dependencies via constructors or interfaces** whenever possible so Java unit tests remain stable, readable, and resilient to refactoring.
