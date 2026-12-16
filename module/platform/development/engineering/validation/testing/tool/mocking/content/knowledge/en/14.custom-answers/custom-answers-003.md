# Computing Return Values Based on Inputs with Mockito `Answer`

## 1. The Problem: Same Method, Varying Inputs

In Java unit tests, Mockito's most familiar stubbing style returns a known constant value:

```java
when(shippingRatePort.feeVnd("HCM", 2)).thenReturn(18_000L);
```

This is a good choice if the test only needs **one specific case**. However, if a test intentionally calls the same method with multiple values and wants the response to vary accordingly, you might end up writing a series of stubs:

```java
when(shippingRatePort.feeVnd("HCM", 2)).thenReturn(18_000L);
when(shippingRatePort.feeVnd("HN", 3)).thenReturn(34_000L);
when(shippingRatePort.feeVnd("HCM", 4)).thenReturn(24_000L);
```

When the dependency's rule is simple and clear, and **the variation of inputs itself is what the test needs to simulate**, Mockito supports another option:

```java
when(shippingRatePort.feeVnd(anyString(), anyInt()))
        .thenAnswer(invocation -> {
            String region = invocation.getArgument(0);
            int kilograms = invocation.getArgument(1);
            return calculateFeeForTest(region, kilograms);
        });
```

`thenAnswer(...)` takes a function that is called **each time an invocation matches the stub**. That function reads the actual arguments and decides the return value. That is the direct topic of **“Computing Return Values Based on Inputs”** in the **Custom Answers** chapter.

We will practice:

- Reading arguments with `InvocationOnMock.getArgument(...)`.
- Returning different values for different parameter pairs.
- Writing JUnit Jupiter unit tests to verify SUT logic when a dependency has dynamic responses.
- Comparing `thenAnswer` with `thenReturn`, `doAnswer`, and a test fake.
- Identifying risks: the test recomputing SUT logic, overly broad matchers, wrong assumptions about null, hidden state, and random timing.

**The goal is not to build the "smartest" mock.** The goal is to set up just enough indirect data to test business behavior cleanly and with minimal breakage during refactoring.

## 2. How Do `Answer<T>` and `InvocationOnMock` Work?

In Mockito, `Answer<T>` is a functional interface. When using `thenAnswer(answer)`, Mockito invokes the Answer's handler function at the time a mock method is called matching the stubbing configuration.

```java
import org.mockito.stubbing.Answer;

Answer<Long> dynamicFee = invocation -> {
    String region = invocation.getArgument(0);
    int kilograms = invocation.getArgument(1);
    return "HCM".equals(region) ? 12_000L + 3_000L * kilograms
                                : 25_000L + 3_000L * kilograms;
};

when(shippingRatePort.feeVnd(anyString(), anyInt()))
        .thenAnswer(dynamicFee);
```

In this snippet:

1. `anyString()` and `anyInt()` define **the set of calls matching the stub**, not actual values passed into the function.
2. `invocation.getArgument(0)` reads **the actual first argument** of the call: `region`.
3. `invocation.getArgument(1)` reads **the actual second argument**: `kilograms`.
4. The `return ...` expression produces a `Long` value compatible with the method's `long` return type.
5. Each matching invocation is evaluated anew, so `feeVnd("HCM", 2)` and `feeVnd("HN", 3)` can receive different results from **the same stub**.

This first example illustrates the API; in a real system, code should explicitly handle unsupported regions rather than defaulting every region other than `HCM` to `HN`. We will fix this in the complete test.

### 2.1. Evaluation Timing Diagram

```mermaid
flowchart TD
    A["Arrange: thenAnswer(...) registers handler function"] --> B["Act: SUT calls ratePort.feeVnd(region, kg)"]
    B --> C{"Do arguments match matchers?"}
    C -->|Yes| D["Mockito runs Answer with InvocationOnMock"]
    D --> E["getArgument(0), getArgument(1)"]
    E --> F["Answer computes and returns fee to SUT"]
    C -->|No| G["Use another stub or mock's default answer"]
    F --> H["SUT applies business logic"]
    G --> H
    H --> I["JUnit asserts result/side effect"]
```

An Answer function **does not run merely when declaring** `when(...).thenAnswer(...)` on a standard mock. It runs when a call **uses the stub**. This differs from the misconception that `thenAnswer(...)` precomputes a value during Arrange.

### 2.2. Information Readable from an Invocation

| API | Role | Suitable usage |
| --- | --- | --- |
| `getArgument(0)` | Get argument by position, cast to target type via generic inference | Reading `region` as a `String` |
| `getArgument(1, Integer.class)` | Get argument by position with explicit class | Clarifying the wrapper type of an `int` parameter |
| `getArguments()` | Get `Object[]` array of actual arguments | Useful for diagnostics or handling dynamic argument counts |
| `getMethod()` | Read metadata of the invoked method | When a default answer is shared across multiple methods |
| `getMock()` | Get the mock object receiving the call | Rarely needed in ordinary business stubs |

For an interface declaring `long feeVnd(String region, int kilograms)`, index **0** is `String`, and index **1** is `Integer` when passing through an `Object` API due to boxing. Reading the wrong index or casting to an incompatible type can cause the test to fail due to a **test double** error rather than an SUT bug.

## 3. A Self-Contained Java Business Scenario

Suppose a checkout service has the following hypothetical requirements:

- Subtotal must be greater than 0, region code must not be blank, and weight must be a positive integer.
- Orders with a subtotal **of 500,000 VND or more** get free shipping and **do not need to query the rate table**.
- Orders below the threshold must call `ShippingRatePort.feeVnd(region, kilograms)` and add the fee to the subtotal.
- If the rate gateway returns a negative number, the SUT must throw `IllegalStateException`.

The fees in this lesson are only **simulated rules of the dependency**:

| Region | Base fee | Surcharge per kg | Example |
| --- | ---: | ---: | --- |
| `HCM` | 12,000 VND | 3,000 VND | 2 kg → 18,000 VND |
| `HN` | 25,000 VND | 3,000 VND | 3 kg → 34,000 VND |

Note the boundary: **the fee formula belongs to the simulated quote gateway**, while the rules for **when shipping is free and adding the fee to the subtotal** belong to the SUT under test. Tests must not copy how the SUT selects the free-shipping threshold to compute the expected value, as doing so can reproduce the same bug in both places.

### 3.1. Dependency Interface

Place the file `src/main/java/com/example/checkout/ShippingRatePort.java`:

```java
package com.example.checkout;

public interface ShippingRatePort {
    long feeVnd(String region, int kilograms);
}
```

This port only describes an external dependency. In real production code, an adapter might call a shipping API or a rate-table database. Unit tests do not need to start those components.

### 3.2. System Under Test (SUT)

Place the file `src/main/java/com/example/checkout/CheckoutTotalService.java`:

```java
package com.example.checkout;

import java.util.Objects;

public final class CheckoutTotalService {
    private static final long FREE_SHIPPING_FROM_VND = 500_000L;

    private final ShippingRatePort ratePort;

    public CheckoutTotalService(ShippingRatePort ratePort) {
        this.ratePort = Objects.requireNonNull(ratePort, "ratePort");
    }

    public long totalToPay(long subtotalVnd, String region, int kilograms) {
        if (subtotalVnd <= 0 || region == null || region.isBlank()
                || kilograms <= 0) {
            throw new IllegalArgumentException("Invalid checkout request");
        }

        if (subtotalVnd >= FREE_SHIPPING_FROM_VND) {
            return subtotalVnd;
        }

        long feeVnd = ratePort.feeVnd(region, kilograms);
        if (feeVnd < 0) {
            throw new IllegalStateException("Shipping fee cannot be negative");
        }

        return Math.addExact(subtotalVnd, feeVnd);
    }
}
```

Design points helpful for testing:

- The SUT accepts `ShippingRatePort` via constructor, making it easy to swap the dependency for a mock without PowerMock or intervening in static/global state.
- Inputs are validated **before** calling the collaborator.
- The free-shipping branch does not call `ratePort`, avoiding unnecessary infrastructure operations.
- Uses `long` for VND amounts to avoid floating-point rounding errors in the example; `Math.addExact` prevents silent integer overflow.

## 4. JUnit Jupiter Tests with a Dynamic `thenAnswer`

Place the file `src/test/java/com/example/checkout/CheckoutTotalServiceTest.java`. The test class uses `MockitoExtension` to initialize the `@Mock` field before each test:

```java
package com.example.checkout;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class CheckoutTotalServiceTest {
    @Mock ShippingRatePort ratePort;

    @Test
    void computesDifferentTotalsFromDifferentGatewayInputs() {
        // Arrange: one Answer handles every valid region/kg pair.
        when(ratePort.feeVnd(anyString(), anyInt()))
                .thenAnswer(invocation -> {
                    String region = invocation.getArgument(0);
                    int kilograms = invocation.getArgument(1);

                    long base = switch (region) {
                        case "HCM" -> 12_000L;
                        case "HN" -> 25_000L;
                        default -> throw new IllegalArgumentException(
                                "Unknown shipping region: " + region);
                    };
                    return Math.addExact(
                            base,
                            Math.multiplyExact(3_000L, kilograms));
                });

        CheckoutTotalService service = new CheckoutTotalService(ratePort);

        // Act and Assert: expected values are explicitly stated from requirements.
        assertEquals(218_000L, service.totalToPay(200_000L, "HCM", 2));
        assertEquals(334_000L, service.totalToPay(300_000L, "HN", 3));
        assertEquals(224_000L, service.totalToPay(200_000L, "HCM", 4));
    }

    @Test
    void freeShippingSkipsGatewayAndReturnsSubtotal() {
        CheckoutTotalService service = new CheckoutTotalService(ratePort);

        assertEquals(500_000L, service.totalToPay(500_000L, "HCM", 2));
        verifyNoInteractions(ratePort);
    }

    @Test
    void rejectsInvalidWeightBeforeUsingGateway() {
        CheckoutTotalService service = new CheckoutTotalService(ratePort);

        assertThrows(IllegalArgumentException.class,
                () -> service.totalToPay(200_000L, "HCM", 0));
        verifyNoInteractions(ratePort);
    }

    @Test
    void rejectsNegativeFeeFromGateway() {
        // A fixed value suffices; no dynamic Answer needed.
        when(ratePort.feeVnd("HCM", 2)).thenReturn(-5L);
        CheckoutTotalService service = new CheckoutTotalService(ratePort);

        assertThrows(IllegalStateException.class,
                () -> service.totalToPay(200_000L, "HCM", 2));
    }
}
```

In the first test, the Answer receives sequentially:

| Invocation on mock | `getArgument(0)` | `getArgument(1)` | Fee returned by Answer | Total SUT must return |
| --- | --- | ---: | ---: | ---: |
| `feeVnd("HCM", 2)` | `"HCM"` | 2 | 18,000 | 218,000 |
| `feeVnd("HN", 3)` | `"HN"` | 3 | 34,000 | 334,000 |
| `feeVnd("HCM", 4)` | `"HCM"` | 4 | 24,000 | 224,000 |

Thus, **one `thenAnswer` configuration** provides different values without declaring `thenReturn` three times.

In the free-shipping test, we **do not stub** the fee because, per the requirements, the SUT does not call the gateway. `verifyNoInteractions(ratePort)` is appropriate because **not accessing** the gateway in this branch is part of the example's contract. If you only wanted to check the total without a requirement to avoid calling the gateway, that verification could be overly strict.

To run these examples in a project configured with JUnit Jupiter and Mockito, you can use `./gradlew test` (or `.\gradlew.bat test` on Windows) or `mvn test`. The code snippets are instructional content; this Markdown lesson does not assume a build has been run in the current environment.

## 5. Comparing `thenReturn`, `thenAnswer`, and `thenThrow`

| Test need | Appropriate tool | Example |
| --- | --- | --- |
| Return a known value for a call | `thenReturn(value)` | `thenReturn(18_000L)` |
| Same matching call, but response must be **computed from actual arguments** | `thenAnswer(answer)` | `region` and `kilograms` determine the fee |
| Simulate dependency throwing an exception | `thenThrow(exception)` | `thenThrow(new IllegalStateException("API unavailable"))` |
| Multiple results **by invocation order** without depending on arguments | `thenReturn(first, second)` or chained `thenReturn(...)` | One-time error / changing inventory |
| `void` method needing custom behavior | `doAnswer(...).when(mock).voidMethod(...)` | Collecting/inspecting outgoing data |

**There is no rule to "always use Answer".** If a test only needs `feeVnd("HCM", 2) = 18_000L`, the statement `thenReturn(18_000L)` is shorter, easier to read, and avoids the risk of turning the test double into a second business module.

### 5.1. An Exact Stub Is Usually Clearer Than an Overly Broad Matcher

```java
when(ratePort.feeVnd("HCM", 2)).thenReturn(18_000L);
```

For a test checking only one cart, an exact matcher helps catch the SUT passing the wrong region code or weight. By contrast:

```java
when(ratePort.feeVnd(anyString(), anyInt()))
        .thenAnswer(invocation -> 18_000L);
```

returns the same value for every region and every weight, which can **hide argument-passing bugs**. If the response does not depend on inputs, use `thenReturn` and specific matchers instead of an Answer that just returns a constant.

## 6. Important Rules on Arguments and Matchers

### 6.1. Indices Start at 0

Given the interface:

```java
long feeVnd(String region, int kilograms);
```

the correct way to read them is:

```java
String region = invocation.getArgument(0);
int kilograms = invocation.getArgument(1);
```

It can be written explicitly with classes:

```java
String region = invocation.getArgument(0, String.class);
Integer kilograms = invocation.getArgument(1, Integer.class);
```

In the `int` case, Mockito boxes the value as `Integer` when passing through `Object`. Swapping positions or trying to retrieve `Long` for the second parameter can cause the Answer code to fail before verifying the SUT.

### 6.2. Typed Matchers Do Not Mean Every Value Including `null`

`anyString()` matches **non-null** strings, and `anyInt()` matches `int`/corresponding wrapper values per Mockito's API—not a guarantee that every object matches. If a signature genuinely allows `null`, consider `isNull()` or `nullable(String.class)` and handle null intentionally inside the Answer.

In the checkout example, the SUT rejects `null` or blank regions before calling the gateway, so there is no need to create a general stub to accept null.

### 6.3. If One Argument Uses a Matcher, All Remaining Arguments Must Use Matchers

```java
// WRONG: mixing a literal with a matcher in the same call.
when(ratePort.feeVnd("HCM", anyInt()))
        .thenReturn(18_000L);

// RIGHT: all arguments in the stubbing call are matchers.
when(ratePort.feeVnd(eq("HCM"), anyInt()))
        .thenAnswer(invocation -> {
            int kilograms = invocation.getArgument(1);
            return 12_000L + 3_000L * kilograms;
        });
```

Remember to add `import static org.mockito.ArgumentMatchers.eq;` for the second example. Mockito will throw `InvalidUseOfMatchersException` on the mixed matcher/literal form. Do not call a matcher outside a `when` or `verify` context and store its result in a variable hoping it holds an actual input value.

### 6.4. Stubs Only Execute When the Call Matches

If you declare:

```java
when(ratePort.feeVnd(eq("HCM"), anyInt()))
        .thenAnswer(invocation -> {
            int kilograms = invocation.getArgument(1);
            return 12_000L + 3_000L * kilograms;
        });
```

then `feeVnd("HN", 3)` does **not** run that Answer; on a default mock, an unstubbed call usually returns `0L`. When using `MockitoExtension` with strict stubs, a mismatch between the actual call and stubbed arguments can also lead to `PotentialStubbingProblem`. Do not rely on a `0L` fallback to create business-meaningful situations; stub the right call or choose matchers that fit the test's purpose.

## 7. `doAnswer`: The Counterpart for `void` Methods

`thenAnswer` is convenient for methods with return values. For `void` methods, Java does not allow `when(mock.voidMethod())`; therefore Mockito provides:

```java
import static org.mockito.Mockito.doAnswer;

doAnswer(invocation -> {
    String eventType = invocation.getArgument(0);
    String payload = invocation.getArgument(1);

    if ("ORDER_PAID".equals(eventType) && payload.isBlank()) {
        throw new IllegalArgumentException("Missing event payload");
    }
    return null; // Answer for a void method.
}).when(eventSink).publish(anyString(), anyString());
```

Assume `eventSink` is a mock of an `EventSink` interface with the signature `void publish(String eventType, String payload)`. This snippet illustrates: when the SUT calls `publish(...)`, the Answer inspects the parameters and can throw an exception. The callback returns `null` because a `void` method has no value to return to the caller.

**But consider the goal:** If the requirement is simply to verify that the SUT sent the right event, a more readable approach is usually **`verify(eventSink).publish(...)` or `ArgumentCaptor` after Act**, rather than performing complex assertions directly inside `doAnswer`. `doAnswer` is a tool for arranging **collaborator behavior**, whereas `verify`/captor are tools for verifying **actual calls**.

`doAnswer(...)` is also used when stubbing spies or mocks where the `when(...)` form is unsuitable: when writing `when(spy.realMethod())`, the spy's real method can execute **right during stub setup**. With `doAnswer(...).when(spy).realMethod()`, we avoid calling the real method during Arrange. Even so, do not use a spy if an interface mock suffices; spies make tests prone to depending on real state and side effects.

## 8. Dynamic Answers Do Not Verify Algorithm Correctness

This is an easy risk to overlook in this lesson: **if an Answer recomputes the exact formula that the SUT is supposed to compute, the test may verify two copies of the same bug**.

Example of flawed thinking:

```java
// Suppose the SUT is also being tested on this exact discount formula.
when(discountPort.discount(anyLong()))
        .thenAnswer(invocation -> {
            long subtotal = invocation.getArgument(0);
            return subtotal / 10; // Repeats the formula we intend to test.
        });

// If both the SUT and the Answer get the rate wrong, the test may still pass.
```

When the SUT must compute a discount itself, supply it with a simple dependency or fixed data and **assert an independent expected number derived from the requirements**. In the checkout example in Section 4, the Answer simulates the collaborator's **shipping rate table**, while the SUT logic under test is **free shipping at the threshold, adding the fee below the threshold, and handling invalid fees**.

Similarly, do not use `thenAnswer(inv -> inv.getArgument(0))` to test a function whose only requirement is also to return its parameter unchanged, and then conclude that passing the argument through is enough. Keep **dependency behavior** and **SUT behavior** clearly separated.

### Signs You Should Return to `thenReturn`

- There is only **one** set of arguments in the test.
- The value the mock needs to return can be expressed as **a clear constant**.
- The Answer starts needing complex conditional branches, stored state, or calls to other services.
- A reader has to evaluate lengthy math just to understand why an assertion expects a specific number.

In those cases, a simple stub is usually more transparent.

## 9. When to Consider a Fake Instead of `thenAnswer`?

A **fake** is a simple working implementation, usually storing state in memory. Meanwhile, `thenAnswer` is **a custom response attached to a mock's method**.

| Situation | Usually appropriate approach |
| --- | --- |
| A rate-lookup method returns a value from 1–2 arguments | `thenAnswer(...)` if multiple input pairs share the same rule |
| A specific call receives a fixed response | `thenReturn(...)` |
| Need to remember many records, update/delete, then query back across multiple methods | In-memory fake repository |
| Need to simulate complex networking/retry/timeout logic | Test at the appropriate adapter/integration layer; do not turn a unit-test Answer into a large simulation system |
| Only need to verify data sent to a `void` port | `verify(...)`/`ArgumentCaptor` |

If you have to create multiple `AtomicInteger`s, state `Map`s, and synchronization logic inside an Answer lambda, reconsider: a fake may be easier to read, or the test may be trying to verify too many responsibilities at once.

## 10. Common Errors with Custom Answers

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `ClassCastException` inside Answer | Read wrong index/type in `getArgument` | Check method signature, use overload with `Class` for explicit typing |
| Answer is not called | SUT call does not match matcher or SUT does not take that branch | Inspect live data, SUT flow, and stubbing |
| Result is always `0L` despite writing Answer | May be using default answer due to stub mismatch | Check `eq(...)`, `anyString()`, and strict stubs |
| `InvalidUseOfMatchersException` | Mixed literal and matcher in the same call | Use `eq(...)` for fixed arguments |
| `UnnecessaryStubbingException` | Test declares an Answer, but branch does not call dependency | Remove unused stubbing; do not overuse `lenient()` |
| Test uses current date, random values, or depends on call order | Non-deterministic Answer creating flaky tests | Use fixed inputs; extract time into an injectable `Clock` if needed |
| Answer calls the same mock method again with the same arguments | Risk of uncontrolled recursion | Avoid calling the mock inside its Answer; compute purely from arguments |
| Using Answer to check every side effect | Mixing setup with assertions | Use `verify`/captor after Act when checking interactions |
| Returning a value incompatible with return type | Answer response violates Java contract | Return `Long`/`long` for a `long` method; avoid `null` for primitives |
| Test fails after refactoring without changing business output | Answer/verification is coupled too tightly to SUT internals | Stick to contract-defined inputs and outputs |

### A Note on State and Concurrency

An `Answer` can capture a variable outside the lambda, such as counting calls to return a different value each time. That simulates a **sequence of calls**, no longer purely "computing from arguments":

```java
java.util.concurrent.atomic.AtomicInteger counter =
        new java.util.concurrent.atomic.AtomicInteger();

when(ratePort.feeVnd(anyString(), anyInt()))
        .thenAnswer(invocation ->
                counter.incrementAndGet() == 1 ? 10_000L : 20_000L);
```

Use this only when the order of calls is itself a scenario to test (for instance, an API whose response changes). If the result should be computed from region and weight, avoid depending on call count: the test can break unexpectedly when the SUT is optimized or retries a dependency call. `AtomicInteger` makes the counter safer in multi-threaded environments, **but does not automatically turn** a test with shared state into a stable test.

## 11. Practice Exercises

1. **Computing from one argument:** Write an interface `TaxPort` with `long taxVnd(long subtotal)`. Use `thenAnswer` to return `subtotal / 20`, then invoke two different input values. State the expected results **with concrete numbers**.
2. **Computing from two arguments:** With `ShippingRatePort`, add region `DN` with a base fee of 10,000 VND and a surcharge of 2,000 VND/kg. Update the Answer and verify `feeVnd("DN", 4) = 18_000L`. Do not modify the SUT's free-shipping logic.
3. **Comparing with fixed stubbing:** Write the same `HCM`/2 kg scenario using `thenReturn(18_000L)` and using `thenAnswer(...)`. Which is quicker to read if the test only needs one call?
4. **Diagnosing matchers:** Change the stub to match only `eq("HCM")` while calling the SUT with `"HN"`. State why the Answer is not executed and explain why a fee of `0L` should not be silently accepted.
5. **No stub on the free-shipping branch:** Write a test with `subtotal = 500_000L`, `region = "HCM"`, `kg = 2`. Do not create an Answer; assert the correct total and only call `verifyNoInteractions(ratePort)` if the contract requires not accessing the gateway.
6. **Choosing fake vs. Answer:** A simulated repository needs `save`, `findById`, and `delete` with consistent memory state. Explain why an in-memory fake can be clearer than a stateful collection of Answers.

### Self-Assessment Checklist

- [ ] I understand that `thenAnswer` runs when **a mock call matches the stub**, not when it is declared.
- [ ] I know how to read arguments in order using `getArgument(...)`.
- [ ] I can distinguish **dynamic responses of a dependency** from **the SUT logic under test**.
- [ ] I have assertions on **independent expected values**, not just confirming the mock ran.
- [ ] I use `thenReturn` when a fixed value is enough.
- [ ] I know how to use `doAnswer` for `void` methods when a custom response is genuinely needed.
- [ ] I understand matchers and rules around excluding null / checking matching arguments.
- [ ] I do not overuse state, randomness, time, or side effects inside an Answer.
- [ ] I only `verify` interactions that genuinely belong to the business contract.

**Key takeaway:** `thenAnswer(...)` lets a mock **compute responses from the actual arguments of each call**, which fits when a test needs multiple rule-based indirect inputs. It **does not by itself prove SUT behavior is correct**; results must be checked with independent assertions. Prefer `thenReturn` for simple scenarios, `verify` or `ArgumentCaptor` for checking interactions, and fakes when state simulation becomes complex—keeping Java unit tests both clear and resilient to refactoring.