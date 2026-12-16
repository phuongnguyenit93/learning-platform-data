# Comparing `when(...).thenReturn(...)` vs. `doReturn(...).when(...)`

In Java unit tests using Mockito, **stubbing** lets you specify the value a fake collaborator will return when receiving a specific call. Two common syntaxes for value-returning methods are:

```java
when(dependency.find("A")).thenReturn(result);
doReturn(result).when(dependency).find("A");
```

On an **ordinary mock**, both usually produce the same result: when the object under test calls `find("A")`, the dependency returns `result`. The decisive difference lies in **when and how Mockito handles the call during stub declaration**. This difference becomes very clear when using a `spy` or when a method has already been configured to throw an exception.

This lesson belongs to the **Return Value Stubbing** chapter in module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. Understanding both syntaxes helps you choose the right stub, isolate dependencies with mocks, stubs, fakes, and spies, combine argument matchers, `verify`, and `ArgumentCaptor` at the right moments, and avoid coupling unit tests too tightly to implementation details.

## 1. Syntax and Mechanism

Suppose there is a method:

```java
interface StockGateway {
    int available(String sku);
}
```

Two equivalent declarations for the **desired return value**:

```java
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

StockGateway gateway = mock(StockGateway.class);

// Form 1: BDD-like, reads naturally from call to result.
when(gateway.available("SKU-01")).thenReturn(8);

// Form 2: declare result first, specify call afterward.
doReturn(8).when(gateway).available("SKU-01");
```

You do not need to write **both** lines in the same test to configure the same call. The snippet above only compares the syntaxes; in a real test, choose one line.

### `when(...).thenReturn(...)`

The argument expression inside `when(...)` is **evaluated by Java before calling** `Mockito.when`. Thus, `when(gateway.available("SKU-01"))` actually performs a call to `gateway.available(...)` during stub setup:

- On an ordinary mock, Mockito intercepts the call, normally uses the default answer if no stub exists, and records it to configure the stubbing; **real gateway logic does not run**.
- On a spy, an unstubbed call can execute the **real method** on the spied object. It may read data, mutate state, or throw an exception before `thenReturn(...)` even runs.
- If a prior stub already instructed the method to throw an exception, evaluating the call to declare a new `when(...)` can trigger that very exception.

### `doReturn(...).when(...)`

With `doReturn(value).when(gateway).available("SKU-01")`, Mockito prepares the return value first, then intercepts the subsequent `available(...)` call as a **stubbing declaration**. During declaration, it does not run the spy's real logic for that call and does not pass through a previous stub's answer the way `when(...)` does.

Once declared successfully, both syntaxes serve matching calls while the test runs. `doReturn` **does not turn the object into a fresh mock**, does not alter other methods on its own, and does not make all unstubbed calls safe.

```mermaid
flowchart TD
    A["Need to stub a value-returning method"] --> B{"Is the target a spy or a throwing stub?"}
    B -- "No" --> C["Prefer when(...).thenReturn(...)"]
    B -- "Yes" --> D["Consider doReturn(...).when(...)"]
    C --> E["Setup complete: invoke business code, assert output"]
    D --> E
```

## 2. Quick Comparison

| Criterion | `when(mock.method()).thenReturn(value)` | `doReturn(value).when(mock).method()` |
| --- | --- | --- |
| Reading order | Call first, result second | Result first, call second |
| At declaration time | Java evaluates `method()` inside `when` | Mockito intercepts the call used to identify the method; does not run the spy's real method |
| Ordinary mock | Usually safe, clear; preferred | Also works, usually unnecessary |
| Spy | May execute the real method right during declaration | Usually appropriate to avoid running the real method during declaration |
| Old stub throws exception | May trigger the exception while re-declaring | Can declare an override without triggering the old stub |
| Return-value type checking | `thenReturn(T)` API provides compile-time type checking | `doReturn(Object)` has weaker compile-time type safety; Mockito may fail at runtime |
| `void` methods | Cannot use `when(voidMethod())` with Java `void` | `doReturn` is not for `void` either; use `doNothing`, `doThrow`, `doAnswer` as needed |
| Result when real code calls method | Per declared stub | Per declared stub |

**Priority rule:** Use `when(...).thenReturn(...)` for most ordinary mocks because it is clearer and more type-safe. Use `doReturn(...).when(...)` when you genuinely need to avoid running a method during stubbing, especially with spies or when overriding a throwing stub.

## 3. Complete Example with an Ordinary Mock

Suppose purchasing logic queries a stock gateway:

```java
interface StockGateway {
    int available(String sku);
}

final class PurchaseService {
    private final StockGateway stock;

    PurchaseService(StockGateway stock) {
        this.stock = stock;
    }

    boolean canPurchase(String sku, int quantity) {
        if (sku == null || sku.isBlank() || quantity <= 0) {
            return false;
        }
        return stock.available(sku) >= quantity;
    }
}
```

Unit test with JUnit 5 and Mockito:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class PurchaseServiceTest {
    @Test
    void allowsPurchaseUsingWhenThenReturn() {
        StockGateway stock = mock(StockGateway.class);
        when(stock.available("SKU-01")).thenReturn(8);

        PurchaseService service = new PurchaseService(stock);

        assertTrue(service.canPurchase("SKU-01", 5));
        assertFalse(service.canPurchase("SKU-01", 10));
    }

    @Test
    void allowsPurchaseUsingDoReturnWhen() {
        StockGateway stock = mock(StockGateway.class);
        doReturn(8).when(stock).available("SKU-01");

        PurchaseService service = new PurchaseService(stock);

        assertTrue(service.canPurchase("SKU-01", 5));
        assertFalse(service.canPurchase("SKU-01", 10));
    }
}
```

Both tests prove the same business behavior. `StockGateway` is a dependency of `PurchaseService`; Mockito creates a mock so the service does not need access to a real inventory system. Both tests return `true` when ordering 5 items out of 8 available and `false` when ordering 10.

Here `when(...).thenReturn(...)` is clearer and there is no reason to avoid the call during stubbing because `stock` is an ordinary mock. There is no need to add `verify(stock).available("SKU-01")` just to confirm the method was called: the purchase eligibility decision is already verified through the return value. Consider verifying only when the number of inventory calls is an explicit performance or contract requirement.

### Default Values Still Apply to Unmatched Calls

Stubbing `"SKU-01"` does not mean other SKUs also have 8 units. A mock with the usual `RETURNS_DEFAULTS` default answer returns `0` for `int available(...)` calls without a matching stub:

```java
StockGateway stock = mock(StockGateway.class);
when(stock.available("SKU-01")).thenReturn(8);

assertEquals(8, stock.available("SKU-01"));
assertEquals(0, stock.available("SKU-OTHER")); // Does not match declared stub.
```

This snippet illustrates how Mockito works; in business tests, explicitly stub the values actually needed for the branch under test to avoid letting a default `0` make a test pass accidentally.

## 4. Most Important Case: Spies and Real Methods

A **spy** normally invokes the real method if the call has not been stubbed yet. Therefore, `when(spy.method()).thenReturn(value)` can execute real logic **right when declaring the stubbing**.

An easy-to-reproduce example using a real empty `List`:

```java
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.when;

class ListSpyTest {
    @Test
    void whenThenReturnEvaluatesRealMethodOnSpy() {
        List<String> listSpy = spy(new ArrayList<String>());

        assertThrows(IndexOutOfBoundsException.class, () ->
            when(listSpy.get(0)).thenReturn("MOCKED")
        );
    }

    @Test
    void doReturnAvoidsRealMethodDuringStubbing() {
        List<String> listSpy = spy(new ArrayList<String>());

        doReturn("MOCKED").when(listSpy).get(0);

        assertEquals("MOCKED", listSpy.get(0));
    }
}
```

In the first test, Java evaluates `listSpy.get(0)` before Mockito receives the result to configure `thenReturn`. Because the real list is empty, `get(0)` throws `IndexOutOfBoundsException` and stubbing never completes. The test uses `assertThrows` here to **demonstrate the difference between the two APIs**, not as a business testing pattern to imitate.

In the second test, `doReturn("MOCKED")` puts the `get(0)` call into stub-declaration mode without running `ArrayList.get(0)` at that point. Calling `listSpy.get(0)` afterward returns `"MOCKED"`.

### Spies on Methods with Side Effects

The issue is not limited to exceptions. If the real method sends an HTTP request, writes logs, increments a counter, or reads a file, `when(spy.method())` can trigger side effects during test setup.

```java
class ExternalRateReader {
    int readRate(String currency) {
        throw new IllegalStateException("Must not call external service in unit test");
    }
}
```

```java
ExternalRateReader readerSpy = spy(new ExternalRateReader());

// May call the real method and fail right during declaration:
// when(readerSpy.readRate("USD")).thenReturn(25_000);

// Suppress the real call during the declaration step:
doReturn(25_000).when(readerSpy).readRate("USD");
assertEquals(25_000, readerSpy.readRate("USD"));
```

This is a situation where `doReturn` has clear value. Still, **consider whether a spy is really needed**. If `ExternalRateReader` can be replaced with an interface and an ordinary mock injected into the business class, the test becomes simpler and cleanly isolated from external logic. Spies are helpful when preserving part of the real behavior is genuinely needed.

### Limitation of `doReturn` on a Spy

`doReturn` only prevents running real logic **when declaring that matching stub**; it does not disable all spy behavior. A call with **different arguments** or an **unstubbed method** can still run real code. For instance, if only `readRate("USD")` is stubbed, calling `readRate("EUR")` on the spy can still throw an exception.

## 5. Overriding a Previous Stub That Was Configured to Throw

Suppose a test configures a repository to always throw for a key, then during setup wants to replace it with a valid result:

```java
interface UserDirectory {
    String findDisplayName(String userId);
}
```

On an ordinary mock, `when(...).thenReturn(...)` runs into trouble if **the current stub for that exact call** throws an exception:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class RestubbingTest {
    @Test
    void replacesThrowingStubWithoutInvokingItDuringSetup() {
        UserDirectory directory = mock(UserDirectory.class);
        when(directory.findDisplayName("U-7"))
            .thenThrow(new IllegalStateException("Directory unavailable"));

        assertThrows(IllegalStateException.class, () ->
            when(directory.findDisplayName("U-7")).thenReturn("An")
        );

        doReturn("An").when(directory).findDisplayName("U-7");

        assertEquals("An", directory.findDisplayName("U-7"));
    }
}
```

What happens:

1. The initial stub turns `findDisplayName("U-7")` into a throwing call.
2. When trying `when(directory.findDisplayName("U-7"))`, the expression inside `when` triggers the old stub and throws before `thenReturn("An")` executes.
3. `doReturn("An").when(directory).findDisplayName("U-7")` avoids triggering the old stub during setup.
4. Once overridden successfully, matching calls receive `"An"`.

This is a **valid special case for using `doReturn` on a plain mock**. Still, repeatedly changing the same stub across multiple phases of one test makes behavior hard to read and predict. In business tests, it is usually clearer to give each scenario its own test and consistent input configuration. The example above mainly demonstrates the override mechanism.

## 6. Differences in Compile-Time Type Checking

`thenReturn` is bound to the return type of the expression passed to `when`. Because of that, the compiler usually catches type-mismatch errors earlier.

```java
interface ProfileRepository {
    String displayName(String id);
}
```

```java
ProfileRepository repository = mock(ProfileRepository.class);

when(repository.displayName("U-7")).thenReturn("An"); // Correct String type.

// Does not compile: thenReturn requires String, not Integer.
// when(repository.displayName("U-7")).thenReturn(123);
```

By contrast, `doReturn(Object)` accepts an `Object` before knowing which method will be stubbed. Therefore:

```java
// The following line may compile:
// doReturn(123).when(repository).displayName("U-7");
```

However, Mockito checks compatibility at runtime and can report `WrongTypeOfReturnValue` during stubbing. `doReturn` **cannot bypass Java's type contract**.

This reinforces the priority rule: use `when(...).thenReturn(...)` on ordinary mocks to get early type errors. Accept `doReturn`'s weaker compile-time type checking only when genuinely needed.

> With complex generics, overloads, and inheritance types, exact error message details can vary across Mockito/Java versions. The key point is that `thenReturn(T)` is typed against the method, whereas `doReturn(Object)` checks later.

## 7. Combining with Argument Matchers and Consecutive Return Values

Both syntaxes work with matchers such as `eq(...)`, `anyString()`, and `anyInt()`.

```java
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.when;

interface PriceLookup {
    int lookup(String region, String sku);
}

PriceLookup lookup = mock(PriceLookup.class);

when(lookup.lookup(eq("VN"), anyString())).thenReturn(100);

// Equivalent form, used when you genuinely need to avoid calling the method during stubbing.
doReturn(100).when(lookup).lookup(eq("VN"), anyString());
```

Again, this compares syntax; in a real test only one of the two statements is needed. Any Mockito call that uses a matcher must use matchers for **all arguments** in that call. For example, `lookup("VN", anyString())` is invalid; write `lookup(eq("VN"), anyString())`.

For a mock returning multiple results **in call order**, both forms have variants:

```java
StockGateway gateway = mock(StockGateway.class);
when(gateway.available("SKU-01")).thenReturn(8, 5, 0);

assertEquals(8, gateway.available("SKU-01"));
assertEquals(5, gateway.available("SKU-01"));
assertEquals(0, gateway.available("SKU-01"));
assertEquals(0, gateway.available("SKU-01")); // Repeats the last result.
```

```java
StockGateway gateway = mock(StockGateway.class);
doReturn(8, 5, 0).when(gateway).available("SKU-01");
```

When simulating multiple sequential states, check whether depending on call count truly belongs to the business scenario. Tests become brittle if a refactor adds one extra stock lookup and consumes the chain out of order. An explicitly stateful fake can be more sensible for long workflows.

### When to Use `thenAnswer` or `doAnswer`?

If the result depends on passed arguments or needs to simulate a rule, you can use `thenAnswer`:

```java
when(gateway.available(anyString())).thenAnswer(invocation -> {
    String sku = invocation.getArgument(0);
    return sku.startsWith("VIP-") ? 10 : 1;
});
```

With a spy or situations needing to avoid running the real method during setup, you can use `doAnswer(answer).when(spy).method(...)`. `Answer` provides flexible behavior, though if it grows too complex it turns the test into another implementation of business logic. Prefer `thenReturn` when fixed values are simple and sufficient.

## 8. `void` Methods and Related APIs

The `when(...).thenReturn(...)` and `doReturn(...).when(...)` forms discussed here are both for **value-returning methods**. If a method has a `void` return type, you cannot pass a `void` call as an argument to `when(...)`; `doReturn(...)` is not meant for stubbing `void` either.

```java
interface NotificationSink {
    void send(String message);
}
```

On an ordinary mock, unstubbed `void` calls do nothing by default, so `doNothing()` is not always necessary:

```java
NotificationSink sink = mock(NotificationSink.class);
sink.send("ORDER_PAID");
verify(sink).send("ORDER_PAID");
```

To simulate a send failure, use:

```java
import static org.mockito.Mockito.doThrow;

doThrow(new IllegalStateException("Offline"))
    .when(sink).send("ORDER_PAID");
```

With a spy when you need to suppress side effects of a `void` method during testing, use `doNothing().when(spy).send(...)`; to customize behavior, use `doAnswer(...)`. Do not mechanically convert every `thenReturn` to `doReturn` when encountering `void`.

`thenThrow(...)` and `doThrow(...).when(...)` have the same difference in **when the call is evaluated**: the `doThrow` form helps avoid executing a spy's real method during stubbing.

## 9. Common Mistakes

**1. Using `when(spy.method())` when the real method has side effects.** The spy may run real logic during declaration and fail before the test begins. When a spy is necessary, consider `doReturn`; better yet, check if the dependency can be mocked behind an interface.

**2. Using `doReturn` everywhere thinking it is always better.** On ordinary mocks, `when(...).thenReturn(...)` is easier to read and gives stronger compile-time type checks.

**3. Thinking `doReturn` stops all real methods on a spy from running.** It only controls the stubbed call; other unmatched calls can still run real code.

**4. Expecting `doReturn` to fix plugin/Byte Buddy or mock maker errors.** Neither stubbing API changes mock creation mechanics. If Mockito cannot create a spy/mock, check the runtime classpath and mocking configuration first.

**5. Mixing real values with matchers in a single call.** `doReturn(8).when(gateway).available(anyString())` is valid for a single-argument method, but with multiple arguments every argument must use a matcher if one does.

**6. Stubbing the wrong type and expecting Mockito to cast it.** `doReturn(Object)` may compile, yet Mockito will not convert an `Integer` to a `String` for a method returning `String`.

**7. Stubbing too many unused methods.** Tests become hard to read and may trigger Mockito strict-stubbing warnings. `doReturn` is not a way to bypass unnecessary-stubbing checks; remove extra stubs and write clear scenarios.

**8. Verifying every internal step after stubbing.** Stubbing defines *what a dependency returns*, while `verify` checks *how a dependency was called*. You do not need to verify every call when output assertions already prove the requirement. Use `ArgumentCaptor` when inspecting outbound data, avoiding dependence on implementation details.

## 10. Checklist for Choosing Stubbing Syntax in Unit Tests

Before writing a stub, ask yourself:

1. **Is this an ordinary mock?** Prefer `when(...).thenReturn(...)` for fixed results.
2. **Is this a spy?** Check whether the real method can throw, mutate state, hit the network, or read files. If so, consider `doReturn(...).when(...)` or replacing the spy with an appropriate mock/fake.
3. **Is there already an exception-throwing stub for the same call?** When overriding is unavoidable, `doReturn` avoids triggering the old stub during setup.
4. **Is the return type exact?** `when/thenReturn` lets the compiler catch many type mismatches; check carefully with `doReturn`.
5. **Is the method `void`?** Choose `doNothing`, `doThrow`, or `doAnswer` as needed instead of `doReturn`.
6. **What is the test proving?** Stub the required data, assert observable behavior, and verify only contractual interactions.
7. **Does it depend on call sequences or internal state?** If a valid refactor easily breaks the test, revisit the test double design and input data.

### Self-Check Questions

**Question 1.** Why can `when(spyList.get(0)).thenReturn("X")` throw `IndexOutOfBoundsException` when the real list is empty?

**Answer:** Java evaluates `spyList.get(0)` before `thenReturn` is configured; the spy can run the real method right during stubbing.

**Question 2.** Which syntax is more suitable for replacing an exception-throwing stub on the same method?

**Answer:** `doReturn(value).when(mock).method(...)`, because it does not trigger the old stub during declaration.

**Question 3.** Should you use `doReturn(123).when(repo).name(id)` if `name(id)` returns `String`?

**Answer:** No. `doReturn` does not provide compile-time type checking like `thenReturn(T)`; Mockito may raise `WrongTypeOfReturnValue` at runtime.

**Question 4.** When an ordinary mock has a `void` method, what do you need to do so the method does not call an external system?

**Answer:** `void` calls on ordinary mocks do nothing by default. Add stubbing only when simulating special behavior, such as `doThrow` for errors; use `verify` if sending is a contract to check.

**Remember:** `when(...).thenReturn(...)` is the clearer, more type-safe default for ordinary mocks. `doReturn(...).when(...)` is especially useful when you **do not want a spy's method or an existing stub to execute during declaration**. Both only specify what a dependency returns; unit test quality still comes from stubbing the right business conditions, asserting observable outcomes, and verifying just enough interactions so tests do not break on refactors.
