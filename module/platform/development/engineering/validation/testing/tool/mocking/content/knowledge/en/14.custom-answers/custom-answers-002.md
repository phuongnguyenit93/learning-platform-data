# Reading Arguments, Methods, and Mocks Inside an Answer

In Mockito, `thenReturn(...)` is sufficient for tests where a dependency returns a fixed value. When a response must **depend on actual arguments**, when a callback needs to **record invocations**, or when a reply policy must **distinguish between multiple methods**, we can use `Answer<T>`.

The core of `Answer` is the `InvocationOnMock` parameter: it reveals **which call is being handled, with which arguments, on which mock**. Through `getArgument(...)`, `getArguments()`, `getMethod()`, and `getMock()`, tests can simulate a controlled dynamic response without creating a real dependency.

> This lesson focuses on **reading invocation information inside an Answer**. Do not write a complex Answer just because Mockito allows it: if `thenReturn(...)` can express the scenario, the simpler choice is usually easier to read and more sustainable.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Write an `Answer<T>` using a lambda and attach it to a stubbing via `thenAnswer(...)`.
2. Read positional arguments using `getArgument(index)` or `getArgument(index, Class<T>)`.
3. Read all arguments using `getArguments()` and understand data types, `null`, indices, and varargs.
4. Use `getMethod()` to inspect the name, return type, and parameter signature of the invoked method.
5. Use `getMock()` to identify **the exact mock instance** receiving the call.
6. Distinguish between `thenAnswer`, `doAnswer`, and `withSettings().defaultAnswer(...)`.
7. Determine when to use `ArgumentCaptor` or `verify(...)` instead of an observation-only Answer.
8. Avoid duplicating the algorithm of the system under test inside an Answer, which causes false-positive tests or brittle refactoring.

## 2. What Are Answer<T> and InvocationOnMock?

`org.mockito.stubbing.Answer<T>` is a functional interface. Its key method has the form:

```java
T answer(org.mockito.invocation.InvocationOnMock invocation)
        throws Throwable;
```

Mockito invokes `answer(...)` when **a call on a mock matches a stubbing that uses an Answer**, or when an unstubbed call falls through to the mock's **custom default answer**. The value `T` must be compatible with the return type required by the mocked method.

Short example:

```java
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

interface GreetingPort {
    String greet(String name);
}

GreetingPort greetings = mock(GreetingPort.class);

when(greetings.greet("Lan"))
        .thenAnswer(invocation -> {
            String name = invocation.getArgument(0);
            return "Hello, " + name;
        });

// When called, greetings.greet("Lan") returns "Hello, Lan".
```

Here `getArgument(0)` reads **the actual value passed in the matching call**. `thenAnswer` is not meant for testing whether Mockito works; in a business unit test, run the real service that uses `GreetingPort` and assert **the observable outcome of the service**.

### Call Handling Flow

```mermaid
flowchart TD
    A["SUT calls method on dependency mock"] --> B{"Is there a matching stubbing?"}
    B -- "Yes, with thenAnswer" --> C["Mockito calls Answer.answer(invocation)"]
    B -- "No" --> D["Use mock's default answer"]
    C --> E["getArguments / getArgument: arguments"]
    C --> F["getMethod: reflective Method"]
    C --> G["getMock: mock receiving the call"]
    E --> H["Return compatible value or throw exception"]
    F --> H
    G --> H
    D --> H
    H --> I["SUT continues processing"]
```

## 3. Four APIs for Reading Call Information

| API | Returns | When to use |
| --- | --- | --- |
| `invocation.getArgument(0)` | Argument at index 0; type inferred by context | Signature is known and one argument is needed |
| `invocation.getArgument(1, Integer.class)` | Argument at index 1 with expected type | Want to make the type explicit, especially boxed primitives |
| `invocation.getArguments()` | `Object[]` array containing the arguments Mockito supplies for the invocation | Need to iterate over or capture multiple arguments |
| `invocation.getMethod()` | `java.lang.reflect.Method` | Need name, parameter count, parameter types, return type, overloads |
| `invocation.getMock()` | The mock itself receiving the call | Sharing one Answer across multiple mocks or recording identity |

Additional APIs:

- `getRawArguments()`: useful when you want to see how arguments were represented **before varargs expansion**.
- `callRealMethod()`: requests invoking the real implementation if possible; this is **not** a read-only method and can cause side effects. Do not use it casually in an Answer simulating an external dependency.

**Argument indices start at 0**, like Java arrays. Calling `getArgument(2)` on a method with only two parameters throws an index error. Casting an argument to an incompatible type can throw `ClassCastException`.

## 4. Running Example: An Answer Reading Two Arguments to Return a Fee Schedule

We will build a shipping fee quoting service. The real service fetches a base fee from an external gateway and adds a fixed handling fee. In tests, `RateGateway` is a mock; `thenAnswer` serves as **the dependency's fee schedule data**, instead of calling a real shipping API.

### 4.1. Java 17 Code of the System Under Test

```java
record ShippingRequest(
        String orderId,
        String zone,
        int weightGrams) {
}

record ShippingQuote(String orderId, long feeVnd) {
}

interface RateGateway {
    long baseRateVnd(String zone, int weightGrams);
}

final class ShippingQuoteService {
    private static final long HANDLING_VND = 5_000L;

    private final RateGateway rates;

    ShippingQuoteService(RateGateway rates) {
        this.rates = java.util.Objects.requireNonNull(rates);
    }

    ShippingQuote quote(ShippingRequest request) {
        if (request == null
                || request.orderId() == null || request.orderId().isBlank()
                || request.zone() == null || request.zone().isBlank()
                || request.weightGrams() <= 0) {
            throw new IllegalArgumentException("Invalid shipping request");
        }

        long baseRate =
                rates.baseRateVnd(request.zone(), request.weightGrams());
        if (baseRate < 0) {
            throw new IllegalStateException("Invalid unit rate");
        }

        return new ShippingQuote(
                request.orderId(),
                Math.addExact(baseRate, HANDLING_VND));
    }
}
```

The unit test scope for `ShippingQuoteService` is **validating inputs, receiving the fee from the dependency, adding the handling fee, and returning the quote**. The base fee here is simulated; the carrier's real rate-calculation algorithm requires its own tests.

### 4.2. Complete Unit Test: Reading Arguments, Method, and Mock

```java
import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.mockito.stubbing.Answer;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class ShippingQuoteServiceTest {
    record SeenCall(
            Method method,
            Object mock,
            String zone,
            int grams,
            int argumentCount) {
    }

    @Test
    void readsArgumentsMethodAndMockInsideAnswer() throws Exception {
        RateGateway rates = mock(RateGateway.class);
        ShippingQuoteService service = new ShippingQuoteService(rates);
        List<SeenCall> seen = new ArrayList<>();

        Answer<Long> rateTable = invocation -> {
            String zone = invocation.getArgument(0, String.class);
            int grams = invocation.getArgument(1, Integer.class);
            Object[] arguments = invocation.getArguments();

            seen.add(new SeenCall(
                    invocation.getMethod(),
                    invocation.getMock(),
                    zone,
                    grams,
                    arguments.length));

            long base = "CITY".equals(zone) ? 12_000L : 20_000L;
            long weightFee = (grams / 1_000L) * 2_000L;
            return base + weightFee;
        };

        when(rates.baseRateVnd(anyString(), anyInt()))
                .thenAnswer(rateTable);

        ShippingQuote city = service.quote(
                new ShippingRequest("O-1", "CITY", 2_500));
        ShippingQuote remote = service.quote(
                new ShippingRequest("O-2", "REMOTE", 1_300));

        // CITY: 12,000 + 4,000 + 5,000 handling fee.
        assertEquals(new ShippingQuote("O-1", 21_000L), city);
        // REMOTE: 20,000 + 2,000 + 5,000 handling fee.
        assertEquals(new ShippingQuote("O-2", 27_000L), remote);

        assertEquals(2, seen.size());
        assertEquals("CITY", seen.get(0).zone());
        assertEquals(2_500, seen.get(0).grams());
        assertEquals(2, seen.get(0).argumentCount());
        assertSame(rates, seen.get(0).mock());
        assertEquals(
                RateGateway.class.getMethod(
                        "baseRateVnd", String.class, int.class),
                seen.get(0).method());
        assertSame(rates, seen.get(1).mock());

        verify(rates).baseRateVnd("CITY", 2_500);
        verify(rates).baseRateVnd("REMOTE", 1_300);
    }
}
```

In this test:

1. `when(...).thenAnswer(rateTable)` sets up **one stubbing** applied to both calls matching the matchers.
2. `getArgument(0, String.class)` returns the shipping zone, and `getArgument(1, Integer.class)` returns the weight; the `int` value is boxed to `Integer` when read via the generic API.
3. `getArguments()` gives the array containing the **two arguments** of `baseRateVnd(...)`.
4. `getMethod()` lets us match against the exact `Method` declared by `RateGateway`.
5. `getMock()` points to **the mock `rates`**, not the real service.
6. The assertions on `ShippingQuote` prove that **the service executes the handling-fee rule**, rather than merely checking what the Answer itself returned.
7. `verify(...)` protects the zone and weight passed to the dependency; there is no need to verify every internal call of the service.

This is an educational example of **argument-dependent responses**. If each test only needs a single fixed number, two lines like `when(rates.baseRateVnd("CITY", 2_500)).thenReturn(16_000L)` are shorter and contain less mock logic. Do not put the production rate-table algorithm into an Answer and then use that same Answer as proof that the real rate-calculation algorithm is correct.

## 5. getArgument: Reading the Right Position and Right Type

The method:

```java
long baseRateVnd(String zone, int weightGrams);
```

has two parameters in order:

| Index | Runtime value | Corresponding type |
| --- | --- | --- |
| `0` | `"CITY"` | `String` |
| `1` | `2_500` | `int`, boxed to `Integer` in `Object[]` |

Two ways to read them:

```java
String zone = invocation.getArgument(0);
int grams = invocation.getArgument(1);
```

or:

```java
String zone = invocation.getArgument(0, String.class);
int grams = invocation.getArgument(1, Integer.class);
```

The second approach makes the expected type explicit and avoids relying on generic type inference in certain Java expressions. It **does not convert** a `String` into an `Integer`; if the data does not have the right type, fix the signature or test logic rather than casting arbitrarily.

### Checking Null and Index Bounds

`getArgument(...)` can return `null` if the call itself received `null` at that position and the method type allows it; do not call `zone.startsWith(...)` without checking `zone != null` if that condition matters.

Example of an Answer that explicitly handles invalid data:

```java
Answer<String> reply = invocation -> {
    String recipient = invocation.getArgument(0, String.class);
    if (recipient == null || recipient.isBlank()) {
        throw new IllegalArgumentException("Missing recipient");
    }
    return "ACCEPTED:" + recipient;
};
```

This illustrates how to read and check parameters, not a reason to replace production validation with mock logic. If validating the recipient is the responsibility of the real service, test the service directly and only use the Answer for the collaborator's response.

## 6. getArguments: Retrieving the Full Argument List

`getArguments()` returns `Object[]`, which is suitable when:

- You need to record multiple fields of a call in a snapshot to assert after the Act step.
- A shared helper is used across several methods with matching contracts.
- You need to inspect the parameter count or iterate through values in order.

Example:

```java
Answer<Object> inspect = invocation -> {
    Object[] args = invocation.getArguments();
    String method = invocation.getMethod().getName();

    // Do not modify the args array or mutable objects inside it.
    System.out.println(method + " has " + args.length + " arguments");
    return org.mockito.Answers.RETURNS_DEFAULTS.answer(invocation);
};
```

`System.out.println` is only a learning aid for inspecting values; in automated tests, **store snapshots in a fixture data structure and assert on them** rather than relying on console output.

In varargs cases, note that Mockito may provide varargs parameters in **expanded** form via `getArguments()`. `getRawArguments()` helps read the original argument form when you need to distinguish the varargs array in the Java signature. Do not write fixed-index logic assuming a `String...` argument is always a single `String[]` element in `getArguments()`.

Example contract with varargs:

```java
interface TagPort {
    void publish(String event, String... tags);
}
```

For `publish("CREATED", "order", "priority")`, check the expanded/raw arguments behavior of your project's Mockito version if the Answer truly needs to read `tags`; or avoid complex varargs parsing by checking arguments at a more specialized API layer. `getMethod().isVarArgs()` is useful information before accessing varargs structures.

## 7. getMethod: Distinguishing Methods and Overloaded Signatures

`getMethod()` returns `java.lang.reflect.Method`, which can provide:

| Reflective method | Meaning |
| --- | --- |
| `getName()` | Method name |
| `getParameterCount()` | Number of parameters declared in the signature |
| `getParameterTypes()` | List of declared parameter types |
| `getReturnType()` | Return type (`void.class`, `int.class`, `String.class`, etc.) |
| `getDeclaringClass()` | Class/interface declaring the method |
| `isVarArgs()` | Whether the method is declared with varargs |

**Checking only the method name is insufficient when overloads exist.** For example:

```java
interface RemoteSettings {
    String read(String key);
    String read(String key, String fallback);
    int revision();
}
```

The two `read` methods share a name but differ in parameter count. A default answer can distinguish them using `Method`:

```java
import org.mockito.Answers;
import org.mockito.stubbing.Answer;

import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.withSettings;

Answer<Object> defaults = invocation -> {
    java.lang.reflect.Method method = invocation.getMethod();

    if ("read".equals(method.getName())
            && method.getParameterCount() == 1
            && method.getParameterTypes()[0] == String.class) {
        return "configured";
    }

    if ("read".equals(method.getName())
            && method.getParameterCount() == 2
            && method.getParameterTypes()[0] == String.class
            && method.getParameterTypes()[1] == String.class) {
        return invocation.getArgument(1, String.class);
    }

    return Answers.RETURNS_DEFAULTS.answer(invocation);
};

RemoteSettings settings = mock(
        RemoteSettings.class,
        withSettings().defaultAnswer(defaults));
```

Illustrative result:

```java
assertEquals("configured", settings.read("delivery.mode"));
assertEquals("fallback", settings.read("unknown", "fallback"));
assertEquals(0, settings.revision());
```

This is a **technical example for observing Answer dispatch**, not a business test: the assertions are checking the mock fixture itself. In a real project, test a real service that calls `RemoteSettings` and observe the service's result.

### Why Delegate to RETURNS_DEFAULTS?

`Answers.RETURNS_DEFAULTS.answer(invocation)` preserves Mockito's appropriate default return mechanism for methods without a custom rule. If an `Answer<Object>` simply returns `null` for every method, calls returning primitives like `int revision()` can fail; a method returning `Optional` can also cause a `NullPointerException` when the service uses the result.

Do not implement hundreds of cases by method name if the actual need is only two specific values in a test. Use `when(...).thenReturn(...)` or create a simple fake when the dependency has rich state.

## 8. getMock: Identifying Which Instance Received the Call

`invocation.getMock()` returns **the mock instance** receiving the call, not the mock's class and not a real business object. This information is useful when the same Answer is shared across **multiple mocks of the same interface**.

Example with two configuration sources, where each mock must have its own name:

```java
import java.util.IdentityHashMap;
import java.util.Map;

import org.mockito.Answers;
import org.mockito.stubbing.Answer;

import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.withSettings;

interface OriginPort {
    String source();
    int maxAttempts();
}

Map<Object, String> labels = new IdentityHashMap<>();

Answer<Object> byMock = invocation -> {
    if (invocation.getMethod().getName().equals("source")
            && invocation.getMethod().getParameterCount() == 0) {
        return labels.get(invocation.getMock());
    }
    return Answers.RETURNS_DEFAULTS.answer(invocation);
};

OriginPort primary = mock(
        OriginPort.class, withSettings().defaultAnswer(byMock));
OriginPort backup = mock(
        OriginPort.class, withSettings().defaultAnswer(byMock));

labels.put(primary, "primary");
labels.put(backup, "backup");

assertEquals("primary", primary.source());
assertEquals("backup", backup.source());
assertEquals(0, primary.maxAttempts());
```

`IdentityHashMap` is used here solely to express **reference-based instance comparison** on lookup: two mocks of the same type are still two distinct objects. Do not force this pattern into every fixture; usually creating two mocks with separate stubbing is simpler.

When verifying the recorded mock identity, JUnit provides `assertSame(expectedMock, actualMock)`. In `ShippingQuoteServiceTest` in Section 4, we used `assertSame(rates, seen.get(0).mock())`; this proves `getMock()` returns the exact mock that was injected.

### What to Avoid

- Do not assume `getMock()` returns the underlying real object behind a spy; it returns the mock/spy object receiving the invocation.
- Do not use `getMock().toString()` as a stable business identifier.
- Do not treat the mock's class name as a reliable indicator of a business branch, since multiple mocks can share the same interface.
- Do not use identity comparison instead of value checking for a DTO. `same(...)` and `eq(...)` have two different meanings.

## 9. thenAnswer, doAnswer, and defaultAnswer Have Different Scopes

| API | Applies to | Use case |
| --- | --- | --- |
| `when(mock.method(...)).thenReturn(value)` | One specific stubbing | Fixed value, clear scenario |
| `when(mock.method(...)).thenAnswer(answer)` | One specific stubbing | Response depends on actual arguments |
| `doAnswer(answer).when(mock).voidMethod(...)` | One specific stubbing, works with `void` | Observing or simulating side effects of a `void` method |
| `withSettings().defaultAnswer(answer)` | Calls **without a matching stubbing** on a mock | Fallback policy of the mock |

`thenAnswer` pattern:

```java
when(rates.baseRateVnd(anyString(), anyInt()))
        .thenAnswer(invocation -> {
            String zone = invocation.getArgument(0);
            int grams = invocation.getArgument(1);
            return "CITY".equals(zone) ? 12_000L : 20_000L;
        });
```

This pattern attaches only to `baseRateVnd(...)` when both arguments match the matchers; it **does not change the default answer of the entire mock**.

`defaultAnswer` pattern:

```java
Answer<Object> fallback = invocation -> {
    if (invocation.getMethod().getName().equals("source")) {
        return "test-source";
    }
    return Answers.RETURNS_DEFAULTS.answer(invocation);
};

OriginPort origin = mock(
        OriginPort.class,
        withSettings().defaultAnswer(fallback));
```

Between the two patterns, **a matching stubbing takes precedence** over the default answer. When a test needs a dedicated response for a scenario, `thenAnswer`/`thenReturn` is usually clearer than an overly broad `defaultAnswer`.

## 10. doAnswer with void Methods: Reading Sent Data

`doAnswer` is especially useful when a collaborator method returns `void`, because `when(mock.voidMethod(...))` cannot be used.

Suppose the real service sends an audit record:

```java
interface AuditPort {
    void record(String category, String detail);
}

final class OrderWorkflow {
    private final AuditPort audit;

    OrderWorkflow(AuditPort audit) {
        this.audit = java.util.Objects.requireNonNull(audit);
    }

    void confirm(String orderId) {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("Empty order ID");
        }
        audit.record("ORDER", "CONFIRMED:" + orderId);
    }
}
```

In the test:

```java
import java.util.ArrayList;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.doAnswer;
import static org.mockito.Mockito.mock;

AuditPort audit = mock(AuditPort.class);
List<String> observed = new ArrayList<>();

doAnswer(invocation -> {
    String category = invocation.getArgument(0, String.class);
    String detail = invocation.getArgument(1, String.class);
    observed.add(category + ":" + detail);
    return null; // void method: no return value.
}).when(audit).record(anyString(), anyString());

new OrderWorkflow(audit).confirm("O-9");
assertEquals(List.of("ORDER:CONFIRMED:O-9"), observed);
```

In `doAnswer`, arguments are still read from `InvocationOnMock` just like in `thenAnswer`. If the Answer wants to simulate an error, it can `throw new IllegalStateException(...)`; that is a **simulated collaborator failure**, not logic from the real service.

**Is `doAnswer` needed just to check two arguments?** Usually no. The test above can be written more concisely:

```java
AuditPort audit = mock(AuditPort.class);
new OrderWorkflow(audit).confirm("O-9");
verify(audit).record("ORDER", "CONFIRMED:O-9");
```

`verify(...)` suffices when you only need to verify a call. Use `doAnswer` when the code needs **to observe dynamic responses, simulate callbacks, or produce side effects useful to the scenario**, not because every `void` method needs stubbing.

## 11. Return Values Must Be Compatible with the Method Signature

An `Answer<Long>` for `long baseRateVnd(...)` must return a value that can unbox to `long`. For example:

```java
Answer<Long> validRate = invocation -> 12_000L;
```

Some common mistakes:

- Returning a `String` for a method declared to return `int` or `long`.
- Returning `null` for a method returning a primitive.
- Returning `null` for a method returning `Optional<T>`, after which the service calls `map(...)` or `isEmpty()` and throws a `NullPointerException`.
- Reading an `Integer` but casting it to `String` at the index corresponding to `weightGrams`.
- Throwing an exception incompatible with the method's contract or not representing the failure the scenario is simulating.

With `Answer<Object>` as a default answer, use `getMethod().getReturnType()` to inspect the signature, or **delegate to `Answers.RETURNS_DEFAULTS`** when the method does not match a custom rule.

```java
Answer<Object> safeFallback = invocation -> {
    if (invocation.getMethod().getName().equals("source")
            && invocation.getMethod().getReturnType() == String.class) {
        return "test-source";
    }
    return Answers.RETURNS_DEFAULTS.answer(invocation);
};
```

The generic type in `Answer<T>` provides partial compile-time checking, but it does not guarantee that every runtime value returned from `Answer<Object>` is compatible. When a return-type error occurs, check both the method signature and the value returned from the lambda.

## 12. Pitfall with Fail-Fast Default Answers and `when(...)` Syntax

A default answer can be written to **fail immediately upon encountering an unstubbed call**:

```java
Answer<Object> failUnexpected = invocation -> {
    throw new AssertionError(
            "Undeclared: " + invocation.getMethod().getName());
};

RateGateway rates = mock(
        RateGateway.class,
        withSettings().defaultAnswer(failUnexpected));
```

Remember that the syntax:

```java
when(rates.baseRateVnd("CITY", 1_000)).thenReturn(12_000L);
```

must **evaluate the expression `rates.baseRateVnd(...)` first** for Mockito to record the stubbing. If no stub matches yet, the fail-fast default answer can run right during the Arrange phase and throw an error before reaching `thenReturn(...)`.

With such a fail-fast policy, use the `doReturn` or `doAnswer` form:

```java
doReturn(12_000L)
        .when(rates).baseRateVnd("CITY", 1_000);
```

or:

```java
doAnswer(invocation -> 12_000L)
        .when(rates).baseRateVnd("CITY", 1_000);
```

Remember to statically import `org.mockito.Mockito.doReturn` or `doAnswer`. You do not need to choose fail-fast for every mock: it can make setup verbose and make tests sensitive to unrelated calls. In most unit tests, use Mockito's default and stub the business conditions that truly matter.

## 13. Distinguishing Argument Reading with Answer vs. ArgumentCaptor

When you want to observe data passed to a dependency, there are two techniques:

**Answer:** executes code **right when the mock call occurs** and can decide the return value.

**ArgumentCaptor:** typically retrieves arguments **after the SUT runs**, at the verification step, to assert their contents.

Example:

```java
import org.mockito.ArgumentCaptor;

import static org.mockito.Mockito.verify;

AuditPort audit = mock(AuditPort.class);
new OrderWorkflow(audit).confirm("O-9");

ArgumentCaptor<String> detail =
        ArgumentCaptor.forClass(String.class);

verify(audit).record(
        org.mockito.ArgumentMatchers.eq("ORDER"),
        detail.capture());

assertEquals("CONFIRMED:O-9", detail.getValue());
```

If you only need to check the contents, `verify(audit).record("ORDER", "CONFIRMED:O-9")` is even simpler. Use `ArgumentCaptor` when you need multiple assertions on a DTO or across multiple calls; use `Answer` if the response depends on arguments or you need to simulate a special callback.

| Need | Preferred tool |
| --- | --- |
| Method returns a fixed result | `thenReturn` |
| Result must depend on arguments | `thenAnswer` + `getArgument` |
| `void` method needs a callback/simulated side effect | `doAnswer` |
| Inspect arguments after the service runs | `verify` or `ArgumentCaptor` |
| Distinguish multiple unstubbed methods on the same mock | Custom `defaultAnswer` + `getMethod` |
| Distinguish two mocks sharing one Answer | `getMock` |
| Check a property of an argument | `argThat` or a specialized matcher |

## 14. Principles to Keep Answers from Masking Business Bugs

`Answer` is used to **isolate dependencies**. It should not become a second version of the software under test.

### 14.1. Do Not Reimplement the SUT's Own Algorithm

If `ShippingQuoteService` is responsible for adding the 5,000 VND handling fee, the Answer should only simulate **the base rate returned by `RateGateway`**. If the Answer returns a value that already includes the handling fee, you may accidentally test a duplicated calculation or skip the real logic.

### 14.2. Include Contrasting Data and Boundary Values

A test that only uses `"CITY"` may fail to catch a bug where the service passes a hardcoded zone. Add tests for `"REMOTE"`, different weights, and check the arguments sent to the gateway. Avoid overly broad `anyString()`/`anyInt()` without asserting real inputs when those inputs are part of the contract.

### 14.3. Do Not Store Global State or Depend on Real Time

An Answer that uses `Instant.now()`, uncontrolled `Random`, or static counters can make tests depend on wall-clock timing and execution order. Prefer fixed data, per-test state, or an injected time provider.

### 14.4. Do Not Perform Real I/O from an Answer

If an Answer actually makes HTTP calls or hits a database, the unit test is no longer isolated. Leave real adapter verification to integration tests; unit-test Answers only simulate the needed responses.

### 14.5. Avoid Complex Logic Inside Lambdas

A hundred-line Answer managing multiple states can indicate that the mock is simulating an entire subsystem. Consider a **fake/in-memory implementation** with a clear contract, or split the interface by purpose.

## 15. Diagnosing Common Errors

| Symptom | Common cause | How to resolve |
| --- | --- | --- |
| `ClassCastException` inside Answer | Wrong index read or casting argument to a type differing from signature | Check `getMethod().getParameterTypes()` and `getArgument` positions |
| `IndexOutOfBoundsException` or index error | Method has fewer arguments than assumed | Check `getArguments().length`, handle overloads/varargs |
| Mockito reports wrong return type | Answer returns an incompatible value | Check `getMethod().getReturnType()`, use a specific `Answer<T>` |
| `NullPointerException` after calling mock | Answer returns `null` for a container the SUT expects non-null | Return `Optional.empty()` appropriately or fall back to `RETURNS_DEFAULTS` |
| Scenario always returns the same value despite differing arguments | Answer ignores `getArgument` or matcher is too broad | Read the right arguments; test contrasting scenarios |
| Never enters `thenAnswer` | Stubbing does not match method/arguments, or SUT does not call expected dependency | Check `verify(...)`, matchers, and the injected mock object |
| Confusing same-named overloads | Only checking `getName()` | Also check `getParameterCount()`/`getParameterTypes()` |
| Cannot distinguish two mocks | Using class name instead of instance | Use `getMock()`/`assertSame(...)` |
| Default answer throws immediately during stubbing | `when(mock.call(...))` already executed the default answer | Use `doReturn(...)`/`doAnswer(...)` when configuring |
| Test fails after refactoring even though output is right | Answer/verification depends on internal details | Narrow simulation to the dependency contract and assert behavior |
| Test only confirms that the Answer returns the right value | The SUT was not actually exercised | Instantiate the real SUT, stub dependencies, and check results/interactions |

Read Mockito errors and stack traces alongside the **actual call** before editing stubbing. Changing `eq("CITY")` to `anyString()` just to make a test green can hide a bug passing the wrong zone—the very bug the test is supposed to catch.

## 16. Practice Exercise

Suppose you have an invoice generation workflow with the interface:

```java
interface InvoiceNumberPort {
    String nextNumber(String branchCode, int year);
    String providerName();
}

record InvoiceDraft(String branchCode, int year, long totalVnd) {}
record IssuedInvoice(String number, long totalVnd) {}
```

`InvoiceService.issue(InvoiceDraft)` must reject non-positive totals, call `InvoiceNumberPort.nextNumber(...)` with the **exact `branchCode` and `year`**, and then return an `IssuedInvoice` with the invoice number and original total.

### Requirements

1. Create a mock `InvoiceNumberPort` and use `thenAnswer` on `nextNumber(anyString(), anyInt())`.
2. Use `getArgument(0, String.class)` and `getArgument(1, Integer.class)` to generate an invoice number formatted as `branchCode + "-" + year + "-001"`.
3. Inside the Answer, save `getMethod()` and `getMock()` into a fixture snapshot; after Act, check the method name `"nextNumber"`, return type `String.class`, and exact mock instance.
4. Write tests for two branches `"HN"` and `"HCM"`, asserting the invoice number, total amount, and `verify(...)` on actual arguments.
5. Write a test with total equal to 0: the service must throw `IllegalArgumentException` and `verifyNoInteractions(numbers)`; **no stubbing is needed**.
6. Try creating a default Answer so `providerName()` returns `"sandbox"`, while other methods fall back to `Answers.RETURNS_DEFAULTS`.

### Self-Check Questions

- Why does `getMock()` differ from `getMethod().getDeclaringClass()`?
- If a method has two overloads `nextNumber(String)` and `nextNumber(String, int)`, why is `getName()` not enough?
- When `nextNumber(...)` returns a fixed string in every test, is `thenAnswer` needed?
- If you only want to verify that the invoice number was sent to another port, should you choose `Answer`, `ArgumentCaptor`, or `verify(...)`?
- If a default answer intentionally throws an exception, why is `doReturn(...)` usually safer than `when(...).thenReturn(...)` during Arrange?

## 17. Summary

`InvocationOnMock` is the source of information that helps an `Answer` respond based on **the actual invocation**:

- `getArgument(...)` reads a single argument by position and type.
- `getArguments()` reads the argument list, requiring attention to types and varargs.
- `getMethod()` reads the `Method` reflection object, useful for distinguishing overloads and return types.
- `getMock()` identifies the **mock instance** being called.

Choose `thenAnswer` when the response must depend on arguments, `doAnswer` for callbacks or `void` methods when genuinely needed, and `defaultAnswer` when a fallback policy is required for **a single mock**. For simple scenarios, `thenReturn`, `verify`, or `ArgumentCaptor` keep tests shorter and easier to understand.

Finally, a good Answer **only simulates the dependency that needs isolation**; business logic must run on **the real object under test**. Combine purposeful test data, result assertions, and just enough verification to avoid false-positive tests and keep tests resilient to refactoring.