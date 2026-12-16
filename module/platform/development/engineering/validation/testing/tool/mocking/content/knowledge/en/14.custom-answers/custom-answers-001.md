# thenAnswer and the Data of an InvocationOnMock

In the **Custom Answers** chapter of the `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING` module, we continue practicing using **test doubles** and **Mockito** to isolate dependencies in Java unit tests. `thenReturn(...)` is suitable when a collaborator needs to respond with a fixed value. However, there are cases where the response must depend on the **actual arguments that the SUT passes in**, or a call needs to trigger a simulated behavior such as recording an event or throwing an error conditionally. In such cases, Mockito provides **`thenAnswer(...)`** and the **`Answer<T>`** interface.

The lambda argument of `Answer<T>` is an **`InvocationOnMock`**: an object describing the current call to the mock. Through it, we can read the arguments, know which method was called, identify the mock receiving the call, and return data or throw an exception according to the scenario. However, **an Answer is still a way to configure a collaborator**, not a place to rewrite the business logic of the system under test (SUT).

## Learning Objectives

After this lesson, you will be able to:

1. Explain when `thenAnswer` is executed and how it differs from `thenReturn`.
2. Retrieve data from `InvocationOnMock` using `getArgument(...)`, `getArguments()`, `getMethod()`, and `getMock()`.
3. Create **dynamic responses**, simulate errors, and apply `doAnswer(...)` for `void` methods.
4. Use `when(...).thenAnswer(...)` with argument matchers properly, avoiding data type errors and `null` values.
5. Choose between a minimal Answer, a fixed stub, a fake, or an `ArgumentCaptor` so that tests are meaningful and not brittle during refactoring.

## 1. From Fixed Stubbing to Custom Answers

Suppose `RateGateway` is a gateway for retrieving external shipping fees:

```java
interface RateGateway {
    long baseFeeVnd(String zone, int weightKg);
}
```

For a fixed scenario, direct stubbing is sufficient:

```java
when(rates.baseFeeVnd("CITY", 2)).thenReturn(14_000L);
```

If a test wants the same mock to return a fee depending on the weight, `thenAnswer` can be used:

```java
when(rates.baseFeeVnd(eq("CITY"), anyInt()))
        .thenAnswer(invocation -> {
            int weightKg = invocation.getArgument(1);
            return weightKg * 7_000L;
        });
```

In this example:

- `eq("CITY")` and `anyInt()` are Mockito **argument matchers**. Only matching calls select this stubbing.
- When the code actually calls `rates.baseFeeVnd("CITY", 2)`, Mockito passes the call information into the lambda.
- `invocation.getArgument(1)` reads the second parameter (**0-based** index).
- The Answer returns `14_000L` for 2 kg and `21_000L` for 3 kg. The method has a `long` return type, so the result returned from the lambda must match that type.

| Characteristic | `thenReturn(value)` | `thenAnswer(invocation -> ...)` |
| --- | --- | --- |
| Returned data | Value known when configuring the stub | Computed or selected at the moment the mock is called |
| Reading call arguments | No | Yes, via `InvocationOnMock` |
| Complexity | Low; easy to read | Higher; requires managing conditions and data types |
| When to use | A scenario with a fixed response | A test needing responses that vary by input/callback |
| Risk | Configuring too many overlapping stubs | Writing overly complex mock logic or accidentally duplicating SUT logic |

**Practical rule:** if `thenReturn(...)` expresses the behavior to be simulated well enough, use it. `thenAnswer(...)` is useful when dynamic responses create a clear test scenario where fixed stubs would be hard to read or repeated many times.

## 2. When Does `Answer<T>` Run?

`Answer<T>` has one primary method:

```java
T answer(InvocationOnMock invocation) throws Throwable;
```

Mockito accepts a lambda because `Answer<T>` is a functional interface. With the stub:

```java
when(rates.baseFeeVnd(anyString(), anyInt()))
        .thenAnswer(invocation -> {
            String zone = invocation.getArgument(0);
            int weight = invocation.getArgument(1);
            return "CITY".equals(zone)
                    ? weight * 7_000L
                    : weight * 16_000L;
        });
```

The lambda **is not executed to generate fees for every request** at the time `thenAnswer` is declared. It is invoked each time the SUT or test makes **a matching invocation** on the mock after the stub has been configured.

```mermaid
flowchart LR
    A["Arrange: create mock and attach thenAnswer"] --> B["Act: SUT calls rateGateway"]
    B --> C{"Does invocation match matcher?"}
    C -->|Yes| D["Mockito calls Answer.answer(invocation)"]
    D --> E["Read arguments, compute response / throw error"]
    E --> F["SUT receives response"]
    C -->|No| G["Check other stubs or default answer"]
```

Note that if there is no matching stub, a standard mock returns Mockito's default value, such as `0L` for `long`; under strict stubbing configuration, some cases of using wrong arguments may also be detected. Do not rely on default values to simulate important business scenarios.

### Writing an Explicitly Typed `Answer<Long>`

```java
import org.mockito.stubbing.Answer;

Answer<Long> cityRate = invocation -> {
    int weightKg = invocation.getArgument(1, Integer.class);
    return Math.multiplyExact((long) weightKg, 7_000L);
};

when(rates.baseFeeVnd(eq("CITY"), anyInt())).thenAnswer(cityRate);
```

The snippet above is an **excerpt placed inside a test method** that already has the mock `rates` and static imports `eq`, `anyInt`, and `when`. An explicit `Answer<Long>` is useful when you need to name a response that can be reused within the same test. In many simple cases, writing a lambda directly after `thenAnswer` is shorter.

## 3. Data Available in `InvocationOnMock`

`InvocationOnMock` describes **a single call currently being handled**. Key methods to know:

| Method | Returns | Use case |
| --- | --- | --- |
| `getArgument(int index)` | Argument at 0-based index, with generic type inferred or cast at runtime | Reading `zone`, `weightKg` from `baseFeeVnd(zone, weightKg)`. |
| `getArgument(int index, Class<T> clazz)` | Argument cast to the specified type | Clarifying types like `Integer` or `String` in complex lambdas. |
| `getArguments()` | `Object[]` array of arguments; Mockito handles varargs according to how it represents the invocation | Needing to read multiple arguments dynamically or for diagnostics. |
| `getRawArguments()` | Argument array in raw form (useful when distinguishing how varargs parameters are represented) | Tooling or tests specifically concerned with varargs signatures. |
| `getMethod()` | The `java.lang.reflect.Method` that was called | Diagnosing method name and reflection metadata. |
| `getMock()` | The mock object receiving the call | Diagnosing which exact mock received the invocation. |
| `callRealMethod()` | Result of calling the real implementation, if possible | Special partial mocking cases; side effects must be considered. |

Example of accessing data:

```java
when(rates.baseFeeVnd(anyString(), anyInt()))
        .thenAnswer(invocation -> {
            String zone = invocation.getArgument(0, String.class);
            int weightKg = invocation.getArgument(1, Integer.class);

            // The same data can also be read via getArguments().
            Object[] allArgs = invocation.getArguments();
            String zoneFromArray = (String) allArgs[0];

            if (!zone.equals(zoneFromArray)) {
                throw new IllegalStateException("Inconsistent invocation");
            }
            long pricePerKg = "CITY".equals(zone) ? 7_000L : 16_000L;
            return Math.multiplyExact((long) weightKg, pricePerKg);
        });
```

The snippet above intentionally uses both APIs for demonstration, **not as the most concise way to write it**. In real tests, just `getArgument(0)` and `getArgument(1)` are enough.

### Argument Indices and Types

With the signature `baseFeeVnd(String zone, int weightKg)`:

- `getArgument(0)` is the shipping zone; `getArgument(1)` is the weight.
- Reading `getArgument(2)` exceeds the method's parameter count and causes an error.
- Although `weightKg` is declared as primitive `int`, the element in `Object[]` is `Integer` due to autoboxing.
- For `long` monetary amounts, use the literal `7_000L` and `long` arithmetic to avoid intermediate integer overflow.
- `getArgument(0, Integer.class)` fails if the actual argument at position 0 is a `String`; the typed overload does not automatically convert business types.

### What Are `getMethod()` and `getMock()` Used For?

These two methods are most useful when **diagnosing an invocation**, such as checking which method a mock received or recording a trace when writing test infrastructure:

```java
// Demonstrates the API inside an Answer; not needed for simple business tests.
String methodName = invocation.getMethod().getName();
Object receivingMock = invocation.getMock();
Object[] actualArguments = invocation.getArguments();
```

`getMethod()` returns metadata about the method called on the mock, **not** the SUT method that led to that call. `getMock()` returns the mock object receiving the call. Normally, if you only want to know whether `feeFor(...)` was called with the right arguments, `verify(rates).baseFeeVnd(...)` is much clearer than building a logger out of `getMethod()` and `getArguments()`.

For methods taking `String... values` or a varargs array, the difference between `getArguments()` and `getRawArguments()` can matter. For normal APIs with fixed parameters, prefer `getArgument(index)`; do not write tests that depend on how a varargs array is stored unless the contract requires it.

## 4. Practical Example: Computing Quotes via a Dynamic Rate Gateway

Suppose `ShippingQuoteService` must validate inputs, retrieve the **base fee** from an external shipping gateway, then add a **fixed handling fee of 5,000 VND** and publish the quote. We want to test across multiple zones/weights without creating a real HTTP gateway or database.

### Production Code (Java 17)

The interfaces, record, and class can be placed in separate files in the same package:

```java
interface RateGateway {
    long baseFeeVnd(String zone, int weightKg);
}

interface QuotePublisher {
    void publish(ShippingQuote quote);
}

record ShippingQuote(
        String orderId,
        String zone,
        int weightKg,
        long totalFeeVnd) {}

final class ShippingQuoteService {
    private static final long HANDLING_FEE_VND = 5_000L;

    private final RateGateway rates;
    private final QuotePublisher publisher;

    ShippingQuoteService(RateGateway rates, QuotePublisher publisher) {
        this.rates = rates;
        this.publisher = publisher;
    }

    ShippingQuote quote(String orderId, String zone, int weightKg) {
        if (orderId == null || orderId.isBlank()
                || zone == null || zone.isBlank()
                || weightKg <= 0) {
            throw new IllegalArgumentException("Invalid shipment");
        }

        long baseFee = rates.baseFeeVnd(zone, weightKg);
        if (baseFee < 0) {
            throw new IllegalStateException("Invalid external rate");
        }

        long total = Math.addExact(baseFee, HANDLING_FEE_VND);
        ShippingQuote quote =
                new ShippingQuote(orderId, zone, weightKg, total);
        publisher.publish(quote);
        return quote;
    }
}
```

Here, the **SUT** is the real `ShippingQuoteService`. `RateGateway` is a **stub with dynamic responses**; `QuotePublisher` is a mock used to verify quote-publishing interactions. The zone/weight rates in the Answer only **simulate the external provider's data**, while the rule for adding the handling fee is the real SUT logic under test.

### JUnit 5 and Mockito: Three Test Cases

Assume the project declares JUnit Jupiter, `mockito-core`, and `mockito-junit-jupiter`. Place the test class in the same package as the production code:

```java
import java.util.ArrayList;
import java.util.List;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.doAnswer;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class ShippingQuoteServiceTest {
    @Mock RateGateway rates;
    @Mock QuotePublisher publisher;

    private ShippingQuoteService sut;

    @BeforeEach
    void setUp() {
        // Each test uses a real SUT and fresh mocks.
        sut = new ShippingQuoteService(rates, publisher);
    }

    @Test
    void createsQuotesUsingDynamicRateAnswer() {
        // Arrange: response depends on actual arguments of each invocation.
        when(rates.baseFeeVnd(anyString(), anyInt()))
                .thenAnswer(invocation -> {
                    String zone = invocation.getArgument(0);
                    int weightKg = invocation.getArgument(1);
                    long ratePerKg = switch (zone) {
                        case "CITY" -> 7_000L;
                        case "REMOTE" -> 16_000L;
                        default -> throw new IllegalArgumentException(
                                "Unknown zone");
                    };
                    return Math.multiplyExact((long) weightKg, ratePerKg);
                });

        // Act: one dynamic stub serves two SUT calls.
        ShippingQuote city = sut.quote("ORD-1", "CITY", 2);
        ShippingQuote remote = sut.quote("ORD-2", "REMOTE", 3);

        // Assert: SUT adds 5,000 VND handling fee to the base fee.
        assertEquals(
                new ShippingQuote("ORD-1", "CITY", 2, 19_000L),
                city);
        assertEquals(
                new ShippingQuote("ORD-2", "REMOTE", 3, 53_000L),
                remote);

        // Publisher receives the exact business-meaningful quotes.
        verify(publisher).publish(city);
        verify(publisher).publish(remote);
    }

    @Test
    void doAnswerCanObserveCallsToVoidPublisher() {
        // Arrange: a fixed rate is sufficient for this test case.
        when(rates.baseFeeVnd("CITY", 2)).thenReturn(14_000L);
        List<ShippingQuote> observed = new ArrayList<>();

        // publish is void, so use doAnswer.
        doAnswer(invocation -> {
            ShippingQuote value =
                    invocation.getArgument(0, ShippingQuote.class);
            observed.add(value);
            return null; // Answer for a void method.
        }).when(publisher).publish(any(ShippingQuote.class));

        // Act
        ShippingQuote result = sut.quote("ORD-3", "CITY", 2);

        // Assert: result and the data the publisher received.
        assertEquals(
                new ShippingQuote("ORD-3", "CITY", 2, 19_000L),
                result);
        assertEquals(List.of(result), observed);
    }

    @Test
    void dynamicAnswerCanReportGatewayError() {
        // Arrange: simulate shipping gateway rejecting overweight parcels.
        when(rates.baseFeeVnd(eq("REMOTE"), anyInt()))
                .thenAnswer(invocation -> {
                    int weightKg = invocation.getArgument(1);
                    if (weightKg > 5) {
                        throw new IllegalStateException("Rate unavailable");
                    }
                    return weightKg * 16_000L;
                });

        // Act + Assert: collaborator error is propagated from the SUT.
        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> sut.quote("ORD-4", "REMOTE", 7));
        assertEquals("Rate unavailable", error.getMessage());

        // No quote is published when a valid rate is not received.
        verifyNoInteractions(publisher);
    }
}
```

**What this demonstrates:**

- Case 1 clearly illustrates when `thenAnswer` runs: the same lambda handles `("CITY", 2)` and `("REMOTE", 3)`, while the final total is still computed by the SUT and verified with assertions.
- Case 2 uses `doAnswer` because `publish(...)` returns `void`. The lambda records the value received by the collaborator, and then the test checks the observed list.
- Case 3 throws an exception from the Answer when the actual argument exceeds the threshold. The test confirms that the SUT does not publish a quote after the error.
- Each test case creates only the responses it needs. Mockito helps control the environment; **the fee-addition rule and suppression of publishing on error** are tested on the real SUT.

In Case 2, if you only need to verify that a single quote was sent, `verify(publisher).publish(result)` or `ArgumentCaptor` is usually **cleaner** than building an `observed` list yourself. `doAnswer` is worth using when simulated callbacks or custom effects are genuinely needed for the scenario.

## 5. How Do `thenAnswer` and `doAnswer` Differ?

Both can run an `Answer` when a mock receives a call, but the way the Answer is **attached** differs.

| API | Usage pattern | When to use |
| --- | --- | --- |
| `when(mock.method(...)).thenAnswer(answer)` | Methods returning a value. | Dynamic response depending on arguments; most standard stubs. |
| `doAnswer(answer).when(mock).method(...)` | Methods returning a value **or `void`**. | Stubbing `void`, or configuring a spy without running the real method at stubbing time. |

For `void` methods:

```java
// CORRECT: publish returns void.
doAnswer(invocation -> {
    ShippingQuote event = invocation.getArgument(0);
    // Can record an event or execute a simulated callback.
    return null;
}).when(publisher).publish(any(ShippingQuote.class));

// INVALID Java syntax: void is not an expression with a value.
// when(publisher.publish(any(ShippingQuote.class)))
//         .thenAnswer(invocation -> null);
```

With a standard mock, `void` methods **do nothing** by default. If you do not need a callback or special effect, there is no need to write `doAnswer` just to return `null`; using `verify` or `ArgumentCaptor` in the Assert phase is enough.

### When Working with a Spy

A spy created by `Mockito.spy(realObject)` can invoke the real method when stubbed with `when(spy.method(...))`, even when the test only intends to configure an Answer. If the real method performs I/O, mutates state, or throws an exception, it can cause unintended side effects right in the Arrange phase.

```java
// Illustrates the API mechanism; assumes spyGateway has a fee(String) method.
doAnswer(invocation -> 20_000L)
        .when(spyGateway).fee(anyString());
```

The `doAnswer(...).when(spy)...` style avoids invoking the real method during **the stub setup step**. Unstubbed calls on a spy can still run real behavior, so you must carefully check side-effect boundaries. When you simply want to isolate an external gateway, mocking through an interface is usually clearer than using a spy.

## 6. Combining Answers with Argument Matchers

An `Answer` only handles **calls that match the stub**. Therefore, matcher breadth is part of test design.

```java
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.eq;

// Matches any type-valid int weight with zone CITY.
when(rates.baseFeeVnd(eq("CITY"), anyInt()))
        .thenAnswer(invocation -> {
            int weight = invocation.getArgument(1);
            return weight * 7_000L;
        });
```

**Mockito rule:** when one parameter position uses a matcher in an invocation, all other positions in that invocation must also use matchers. For example:

```java
// CORRECT: both positions use matchers.
when(rates.baseFeeVnd(eq("CITY"), anyInt()))
        .thenAnswer(invocation -> 7_000L);

// CORRECT: no matchers needed, all concrete values.
when(rates.baseFeeVnd("CITY", 1)).thenReturn(7_000L);

// INVALID: mixing a literal and a matcher.
// when(rates.baseFeeVnd("CITY", anyInt()))
//         .thenAnswer(invocation -> 7_000L);
```

`anyString()` matches non-`null` strings in modern Mockito; `anyInt()` does not represent a `null` value for the boxed `Integer` type. If `null` is part of the collaborator's contract, use matchers like `isNull()` or `nullable(String.class)` accordingly. In `ShippingQuoteService`, `zone == null` input is rejected before calling the gateway.

**Overly broad matchers can weaken tests.** If an Answer returns a plausible rate for **every** zone, a bug in the SUT passing the wrong zone might go undetected. When the contract requires ensuring the exact zone/weight is sent to the gateway, add `verify(rates).baseFeeVnd("CITY", 2)` or narrow the matcher so invalid data does not automatically produce a valid response.

## 7. Using `getMethod()`, `getArguments()`, and `getMock()` Appropriately

These pieces of information are useful for understanding an invocation, but you should not turn tests into matchers for every internal detail:

```java
// Excerpt inside an Answer that receives the invocation variable.
String method = invocation.getMethod().getName();
Object target = invocation.getMock();
Object[] parameters = invocation.getArguments();

String zone = (String) parameters[0];
int weightKg = (Integer) parameters[1];
```

- `getMethod().getName()` can serve diagnostic output or an Answer used in test tooling across multiple call types.
- `getMock()` identifies which instance received the call, especially when one Answer is attached to multiple mocks.
- `getArguments()` returns all arguments in order; `getArgument(index)` is usually safer and clearer when the method signature is known.
- `getRawArguments()` is useful when you need to inspect the raw form of varargs parameters; for the `baseFeeVnd(String, int)` example, this API is unnecessary.

If the goal is simply to prove that the SUT called a collaborator method with the right arguments, **`verify(mock).method(expected)`** expresses that far more directly than pushing method names/arguments into a list to assert manually.

### Is `callRealMethod()` the Default Way to Create Responses?

No. `invocation.callRealMethod()` attempts to run the real method if a callable implementation exists. For mocks of abstract interfaces or methods without a real implementation, this may not be usable; for spies or methods with real implementations, it can trigger I/O or mutate state.

Only consider `callRealMethod()` when the test intentionally needs **partial real behavior** and you understand its side effects. It is unnecessary for a mocked API gateway returning shipping fees.

## 8. Stateful Answers: Useful, Yet Easy to Turn into Hard-to-Maintain Fakes

An Answer can close over a variable from the outer scope to count calls:

```java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger calls = new AtomicInteger();

when(rates.baseFeeVnd(eq("CITY"), anyInt()))
        .thenAnswer(invocation -> {
            int callIndex = calls.incrementAndGet();
            return callIndex == 1 ? 7_000L : 8_000L;
        });
```

This simulates an API whose response changes by call count. However, if the test only needs a sequence of values in order, the following syntax is usually clearer:

```java
when(rates.baseFeeVnd("CITY", 1))
        .thenReturn(7_000L, 8_000L);
```

If a collaborator needs to maintain **a real state model** across multiple operations (such as an in-memory inventory supporting add, subtract, and read operations), a small **fake** with transparent logic is usually easier to maintain than a complex Answer with multiple variables and branches.

Be especially careful with **state shared across tests** or asynchronous code: an Answer may be called from multiple threads if the SUT runs concurrently. An `ArrayList` or `int` counter may not be thread-safe. Tests should use per-case objects, proper synchronization mechanisms, and a deterministic completion point; avoid `Thread.sleep` to guess when a callback has run.

## 9. Do Not Use Answers to Mask SUT Bugs

A dangerous warning sign is when an Answer calculates **the exact result that the SUT itself is supposed to calculate**:

```java
// Counterexample: if the SUT is responsible for adding the handling fee,
// do not put the entire formula into the stub so that the SUT merely forwards the result.
// when(rates.baseFeeVnd(anyString(), anyInt()))
//     .thenAnswer(inv -> calculateEverythingIncludingHandlingFee(inv));
```

In our running example, the Answer simulates the **external base fee**; the SUT still has to add `5_000L`, and the test asserts the result. If the stub computes the handling fee as well, the test may no longer protect the SUT's fee-addition rule.

Some pitfalls to avoid:

| Warning sign | Why is it a problem? | How to fix |
| --- | --- | --- |
| Returning the same value via Answer without using `invocation` | More code without adding meaning | Use `thenReturn` |
| Asserting call contents directly inside the Answer | Mixes Arrange with Assert; failures can be confusing | Use `verify`/`ArgumentCaptor` after running the SUT |
| Answer duplicates nearly the entire SUT algorithm | Test may reproduce the same bug or only verify the stub | Have the stub simulate the collaborator; test real SUT logic |
| Using `getArguments()[n]` with the wrong index | Cast failure or out-of-bounds access | Use `getArgument(n, Type.class)` with indices matching the signature |
| Using overly broad matchers | Valid response even when SUT sends wrong arguments | Narrow matchers or verify important arguments |
| Creating an Answer with dozens of branches and mutable variables | Hard to tell the collaborator's state | Consider a small fake with a clear API |
| Using `doAnswer` solely to record arguments of one call | Rebuilding Mockito tools that already exist | Use `verify` and `ArgumentCaptor` |
| Spy executing real method during setup | May cause unintended I/O or state changes | Consider a mock or `doAnswer(...).when(spy)` |

**The contract is the measure.** When a refactor changes internal calculations in the SUT while still producing accurate quotes and interactions, unit tests should continue to pass. Conversely, if the SUT sends the wrong zone or publishes a quote when the gateway reports an error, tests must fail.

## 10. Tool Selection Pattern When Writing Tests

Before using `thenAnswer`, walk through the following questions:

1. **Need to control data returned by a collaborator?** If it is a fixed value, use `thenReturn`.
2. **Must the response depend on arguments or call timing?** Use `thenAnswer(invocation -> ...)` and read `getArgument(...)`.
3. **Is the method `void` but needs a callback/simulated behavior?** Use `doAnswer(...).when(mock).voidMethod(...)`.
4. **Only need to prove a call occurred with the right data?** Use `verify`, concrete values, or `ArgumentCaptor`; no Answer is needed for logging.
5. **Does the collaborator have significant stateful behavior?** Consider a fake instead of accumulating state across multiple Answers.
6. **Are there failure cases?** Have the Answer throw an appropriate exception, then assert the error and suppression of side effects in the SUT test.
7. **If the SUT implementation changes, will the test still protect the right behavior?** Reduce checks that do not belong to the contract.

## 11. Self-Check

**Exercise 1.** `RateGateway.baseFeeVnd("CITY", 3)` needs to return `21_000L` at a rate of 7,000 VND/kg. Write a `thenAnswer` that reads the weight from the invocation.

**Hint:**

```java
when(rates.baseFeeVnd(eq("CITY"), anyInt()))
        .thenAnswer(invocation -> {
            int weight = invocation.getArgument(1);
            return weight * 7_000L;
        });
```

**Exercise 2.** Given `foo(String id, long amount)`, what are `getArgument(0)` and `getArgument(1)`?

**Answer:** Index 0 is `String id`, index 1 is `long amount`; when viewed through `Object[]`, the `long` value is autoboxed to `Long`.

**Exercise 3.** Why can we not write `when(publisher.publish(...)).thenAnswer(...)` if `publish` returns `void`?

**Answer:** `void` does not produce a value that can be passed to `when(...)`. Use `doAnswer(...).when(publisher).publish(...)`.

**Exercise 4.** A test uses an Answer to return `14_000L` for every invocation and does not read any arguments. Which API should be used?

**Answer:** `thenReturn(14_000L)`; a fixed response is simpler.

**Exercise 5.** A test only wants to verify that the event publisher received the right `ShippingQuote`. Should it use `doAnswer` to add the event to a `List`?

**Answer:** Usually not needed. `verify(publisher).publish(expectedQuote)` is enough if value-based `equals` applies; or use `ArgumentCaptor` if individual fields need to be checked.

**Exercise 6.** An Answer throws an error when the weight exceeds 5 kg. After the SUT calls the gateway, what else should the test check besides `assertThrows`?

**Answer:** If the contract requires not publishing a quote on error, add `verifyNoInteractions(publisher)` or an equivalent negative verification.

**Exercise 7.** If `getMethod()` and `getMock()` are used to log every call, does the test automatically prove that the SUT logic is correct?

**Answer:** No. Those are primarily invocation metadata. Tests must verify outputs, exceptions, and important side effects according to business requirements.

## Key Takeaways

**`thenAnswer` lets Mockito compute dynamic responses from an `InvocationOnMock` at the moment a mock receives a call.** `getArgument(...)` reads a parameter, `getArguments()` reads the parameter list, and `getMethod()` and `getMock()` identify the method and mock object involved. For `void` methods needing custom responses, use `doAnswer`. Create an Answer only when the test scenario genuinely needs that flexibility; otherwise, `thenReturn`, `verify`, `ArgumentCaptor`, or a simple fake will keep tests readable and more resilient to refactoring.