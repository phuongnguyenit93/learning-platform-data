# `doReturn`, `doThrow`, and `doAnswer` When Configuring a Spy

## 1. How Does a Spy Differ from a Mock?

In Java unit testing, Mockito supports multiple types of test doubles to isolate dependencies. A regular **mock** does not run real methods when unstubbed; a **spy** is a form of *partial mock*: methods whose behavior has not been replaced can **run real logic**, while stubbed methods respond according to the test's configuration.

Consider a legacy inventory management class inherited from an older system. The `reserve(...)` method contains business rules to test, while `available(...)` might access data or cause side effects. Using a spy, a test can run real `reserve(...)` while selectively replacing the answer of `available(...)`.

~~~java
LegacyInventory inventory = spy(new LegacyInventory());
doReturn(5).when(inventory).available("BOOK-1");

boolean success = inventory.reserve("BOOK-1", 2);
~~~

Here:

- `reserve(...)` is the **real method**, unless it has itself been stubbed.
- `available("BOOK-1")` returns `5` per the stubbing, **without executing its real body** on matching calls.
- Other methods on the spy still have the ability to access state and create side effects.

**Most important point:** `when(spy.method()).thenReturn(...)` and `doReturn(...).when(spy).method()` are **not equivalent in their side effects during stub setup**. With a spy, the `when(...)` form must evaluate `spy.method()` immediately, so it may invoke the real method during the Arrange phase. The `doReturn` form avoids that.

This lesson belongs to the **Spies and Partial Mocks** chapter, focusing on three tools:

| API | Primary use with spies | Caveat to watch out for |
| --- | --- | --- |
| `doReturn(value).when(spy).method(args)` | Replaces return value **without calling the real method when stubbing**. | Can make spy state and stubbed results inconsistent. |
| `doThrow(exception).when(spy).method(args)` | Replaces a call with a deliberate exception, including `void` methods. | Do not confuse with exceptions thrown by the real method itself. |
| `doAnswer(answer).when(spy).method(args)` | Computes dynamic results, controls side effects, or chooses to invoke the real method. | `callRealMethod()` still runs real code, which can cause side effects. |

## 2. Why Is `when(spy.method())` Error-Prone?

Suppose we have an empty list and a spy:

~~~java
List<String> listSpy = spy(new ArrayList<String>());

// WRONG example if you want to avoid real calls during stubbing:
// when(listSpy.get(0)).thenReturn("Java");
~~~

The commented line can throw `IndexOutOfBoundsException` **right when building the stub**: to produce the argument for `when(...)`, Java must call `listSpy.get(0)` first while the list still has no elements.

Replace it with:

~~~java
doReturn("Java").when(listSpy).get(0);
assertEquals("Java", listSpy.get(0));
~~~

When configuring `doReturn(...)`, Mockito registers the method to replace **without executing real `List.get(0)`**. Once stubbed, matching calls return `"Java"`.

Note: a spy does not magically give an empty list a real element at index 0. `listSpy.size()` can still return `0`; if other code calls both `size()` and `get(0)`, the stubbing does not reflect real collection state. This example teaches the mechanism; it is **not** a recommendation to spy on collections in business tests.

### Is the `when` Form Always Wrong on a Spy?

No. When you **deliberately want** the real method to run during setup and know for certain it is safe, `when(spy.safeMethod()).thenReturn(...)` can still work. However, in unit tests on spies with state, I/O, exceptions, or side effects, `doReturn` is the easier option to control.

Do not use `when` on a spy merely because it is the familiar syntax from pure mocks. Check what the real method body might do **right at setup time**.

## 3. Self-Contained JUnit 5 and Mockito Example

We build a minimal `LegacyInventory` class to clearly observe the difference between real execution and replaced behavior:

- `available(sku)` logs a read event and defaults to returning `0`. With code `"REMOTE"`, it simulates an external data-source failure.
- `reserve(sku, quantity)` is real logic: rejects invalid quantities, checks available stock, and logs an event if stock is sufficient.
- `publish(sku)` is a `void` method with an event-logging side effect.
- `events()` lets us inspect what effects occurred without needing a database or network.

### Test Dependencies

With Java 17, JUnit Jupiter and Mockito Jupiter can be used:

~~~xml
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
~~~

These versions are pinned illustrative examples; real projects should use versions and test runners compatible with their build configuration.

### Practice Code

Create `src/test/java/demo/SpyStubbingTest.java`:

~~~java
package demo;

import java.util.ArrayList;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Spy;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class SpyStubbingTest {

    // Concrete class with state to observe real calls.
    static class LegacyInventory {
        private final List<String> eventLog = new ArrayList<>();

        int available(String sku) {
            eventLog.add("read:" + sku);
            if ("REMOTE".equals(sku)) {
                throw new IllegalStateException(
                    "Data source unavailable");
            }
            return 0;
        }

        boolean reserve(String sku, int quantity) {
            if (quantity <= 0) {
                throw new IllegalArgumentException(
                    "Quantity must be positive");
            }
            int remaining = available(sku);
            if (remaining < quantity) {
                return false;
            }
            eventLog.add("reserved:" + sku + ":" + quantity);
            return true;
        }

        void publish(String sku) {
            eventLog.add("published:" + sku);
        }

        List<String> events() {
            return List.copyOf(eventLog);
        }
    }

    @Spy
    LegacyInventory inventory = new LegacyInventory();

    @Test
    void unstubbedSpyMethodRunsRealImplementation() {
        assertEquals(0, inventory.available("BOOK-0"));

        // Unstubbed: real body recorded a read event.
        assertEquals(List.of("read:BOOK-0"), inventory.events());
        verify(inventory).available("BOOK-0");
    }

    @Test
    void doReturnReplacesReadWithoutCallingRealMethod() {
        // Arrange: does not call real available(...) during stubbing.
        doReturn(5).when(inventory).available("BOOK-1");
        assertTrue(inventory.events().isEmpty());

        // reserve(...) runs for real; available(...) returns stubbed value.
        assertTrue(inventory.reserve("BOOK-1", 2));

        // No "read:BOOK-1" because the available call was replaced.
        assertEquals(
            List.of("reserved:BOOK-1:2"),
            inventory.events());
        verify(inventory).available("BOOK-1");
    }

    @Test
    void doThrowReplacesVoidMethodWithFailure() {
        doThrow(new IllegalStateException("Audit offline"))
            .when(inventory).publish("BOOK-2");

        IllegalStateException error = assertThrows(
            IllegalStateException.class,
            () -> inventory.publish("BOOK-2"));

        assertEquals("Audit offline", error.getMessage());
        assertTrue(inventory.events().isEmpty());
        verify(inventory).publish("BOOK-2");
    }

    @Test
    void doAnswerCanChooseStubOrCallRealMethod() {
        doAnswer(invocation -> {
            String sku = invocation.getArgument(0, String.class);

            if ("BOOK-3".equals(sku)) {
                return 4;
            }
            return invocation.callRealMethod();
        }).when(inventory).available(anyString());

        // BOOK-3 branch returns 4 without logging a "read" event.
        assertTrue(inventory.reserve("BOOK-3", 3));

        // OTHER branch runs real available(...), returning 0.
        assertFalse(inventory.reserve("OTHER", 1));
        assertEquals(
            List.of("reserved:BOOK-3:3", "read:OTHER"),
            inventory.events());
    }

    @Test
    void doAnswerCanCallRealVoidMethod() {
        doAnswer(invocation -> {
            invocation.callRealMethod();
            return null;
        }).when(inventory).publish(eq("BOOK-4"));

        // Real publish has not run while configuring Answer.
        assertTrue(inventory.events().isEmpty());

        inventory.publish("BOOK-4");
        assertEquals(
            List.of("published:BOOK-4"),
            inventory.events());
    }
}
~~~

These are **five independent tests**; with the default JUnit Jupiter lifecycle, `@Spy` is reinitialized per test, sharing no `eventLog` across scenarios.

Run in a Maven project with Surefire supporting JUnit Jupiter:

~~~powershell
mvn -Dtest=SpyStubbingTest test
~~~

The expected output is **5 tests, 0 failures, 0 errors**. This is the expected result based on the illustrative code, not confirmation of an actual build run.

## 4. Analyzing `doReturn`: Replace One Method, Keep the Rest Real

In `doReturnReplacesReadWithoutCallingRealMethod`, the execution sequence is:

~~~text
1. doReturn(5).when(inventory).available("BOOK-1")
   -> Mockito sets up stub without running real available.

2. inventory.reserve("BOOK-1", 2)
   -> Runs real reserve.

3. reserve calls available("BOOK-1")
   -> Call matches stub, returns 5; does not log "read:BOOK-1".

4. reserve logs "reserved:BOOK-1:2" and returns true.
~~~

This demonstrates that `spy` lets us test part of the real logic while isolating a single side-effect point. If replaced with a pure `mock(LegacyInventory.class)`, `reserve(...)` would not run the real rule and would return `false` by default; the test would not exercise reservation logic unless you manually configured the mock or deliberately used `CALLS_REAL_METHODS`.

### `doReturn` Syntax with Multiple Values

Like sequential stubbing in general, you can write:

~~~java
doReturn(5, 3, 0)
    .when(inventory).available("BOOK-5");
~~~

Matching calls to `available("BOOK-5")` return `5`, `3`, `0` in sequence, and **continue returning the last value `0`** thereafter. This does not mean the real inventory object is updating corresponding state. Use sequences only when a scenario truly needs to simulate a source returning changing values across calls.

### Beware of Type Safety

`doReturn(...)` accepts data via a more permissive API than `when(...).thenReturn(...)`, so some type mismatches are not caught as early at compile time. For example:

~~~java
// AVOID: available returns int, yet the stub provides a String.
// doReturn("five").when(inventory).available("BOOK-1");
~~~

Mockito may report an invalid return-value type error when configuring or invoking the stub, such as `WrongTypeOfReturnValue`. With spies, **make sure to match the method's return type**; do not abuse `doReturn`'s flexibility to force contract-violating data.

## 5. `doThrow`: Replacing a Call with an Exception

`doThrow(...)` fits when you need to simulate a failure in a dependency or spied method, especially for **`void` methods**:

~~~java
doThrow(new IllegalStateException("Audit offline"))
    .when(inventory).publish("BOOK-2");

assertThrows(IllegalStateException.class,
    () -> inventory.publish("BOOK-2"));
~~~

During setup, real `publish(...)` **is not called**. When the test calls `publish("BOOK-2")`, Mockito throws the exception instead of logging `published:BOOK-2`. This helps verify error handling at a boundary without spinning up a real server or audit system.

`doThrow(...)` can also be used with a **non-`void`** method:

~~~java
doThrow(new IllegalStateException("Data source error"))
    .when(inventory).available("BOOK-6");

assertThrows(IllegalStateException.class,
    () -> inventory.reserve("BOOK-6", 1));
~~~

Here `reserve(...)` runs for real and calls the stubbed `available(...)` to throw the error. Because `reserve` does not catch it, the exception propagates out and `reserved:BOOK-6:1` is never recorded.

**Do not confuse two scenarios:** using `doThrow` means the test **actively injects a failure**. If you want to verify the error-checking logic of real `available("REMOTE")` itself, do not stub that method; invoke it for real in a controlled scenario and manage its effects.

When using checked exceptions, the configured exception must be compatible with the method's `throws` declaration or Mockito's rules for that method. Do not force an arbitrary checked exception onto a method that does not declare it just to make a mock test easy to write.

## 6. `doAnswer`: Per-Call Decisions and Falling Back to Real Code

`doAnswer(...)` takes an `Answer<T>` implementation. When the spy receives a matching call, Mockito passes an `InvocationOnMock` containing the arguments, method, and mock instance to the Answer. For example:

~~~java
doAnswer(invocation -> {
    String sku = invocation.getArgument(0, String.class);

    if ("BOOK-3".equals(sku)) {
        return 4;
    }
    return invocation.callRealMethod();
}).when(inventory).available(anyString());
~~~

That Answer sets up **two behaviors** inside one stub:

| Argument | Behavior | Effect |
| --- | --- | --- |
| `"BOOK-3"` | Returns `4` from the Answer. | Skips the real `available` body. |
| Other strings, e.g., `"OTHER"` | `invocation.callRealMethod()`. | Runs real `available` and logs a read event. |

`invocation.getArgument(0, String.class)` retrieves parameter 0. `callRealMethod()` lets you **run the original implementation of the intercepted method** for that invocation. It is not the same as `thenCallRealMethod()` for every method, but a decision made **inside the Answer itself**.

### Do Not Re-Invoke the Same Method on the Spy from Inside Its Answer

Inside the Answer for `available(...)`, the following can cause repeated self-calls:

~~~java
// AVOID: calling the stubbed method back from its own Answer.
// doAnswer(invocation -> inventory.available(
//     invocation.getArgument(0, String.class)))
//     .when(inventory).available(anyString());
~~~

Calling `inventory.available(...)` matches that exact Answer again, risking **infinite recursion or `StackOverflowError`**. When you want to execute the real method, use `invocation.callRealMethod()`. Even then, be careful: the real method can still hit the network, write files, mutate state, or throw exceptions.

### Answer with `void` Methods

For `publish(...)`, an Answer can also invoke real code:

~~~java
doAnswer(invocation -> {
    invocation.callRealMethod();
    return null;
}).when(inventory).publish(eq("BOOK-4"));
~~~

Because the spied method returns `void`, returning `null` from the Answer is appropriate. In the test scenario, real `publish` **runs only when the matching call happens**, not while configuring `doAnswer`.

If you merely want a `void` method on a spy to keep running for real, **no stubbing is needed at all**: that is already a spy's default behavior. `doAnswer` is useful only when the test needs extra logic such as computing results, inspecting meaningful inputs, or conditionally choosing between stubbing and calling real code.

## 7. Spy, Mock, and Fake: Choosing the Right Test Double

| Test double type | Unstubbed methods | When appropriate | Risks |
| --- | --- | --- | --- |
| **Mock** | Usually returns Mockito defaults. | Isolating repositories/APIs, verifying outcomes and port interactions. | Forgetting a stub can make tests pass falsely on default `0`/`false`/`null`. |
| **Spy** | Can call real methods. | Need to test part of a stateful object's logic and replace one hard-to-control point. | Real code can cause side effects; state easily diverges from stubs. |
| **Fake** | Runs a simple test-written implementation, often stateful. | Need multiple consistent state operations, e.g., in-memory repository. | The fake can drift from the real adapter's contract. |
| **Stub** (role) | Supplies predetermined results. | Only need to control dependency responses. | May not reflect real data or real failures. |

If you want to test a `CheckoutService` that depends on a repository and an HTTP client, the standard approach is to **run the real service and mock the dependency interfaces**. Using a spy on the main service often indicates a hard-to-isolate design or a test reaching into internal details.

If a spy starts needing more and more `doReturn` calls to maintain "fake" state, consider extracting the dependency behind an interface, passing it via constructor, and mocking that interface; or using an explicit in-memory fake when data must evolve over time.

## 8. Misconceptions About Spies and Original Objects

### A Spy Does Not Necessarily Delegate Every Call to the Original Instance

Under Mockito's spy mechanism, `spy(realObject)` can create a spy object based on **copied state** from the input object, rather than keeping a proxy that delegates directly back to the original instance. Therefore, do not assume mutating state on `realObject` after creating the spy automatically syncs with the spy's state.

~~~java
LegacyInventory original = new LegacyInventory();
LegacyInventory spyInventory = spy(original);

// From here on, act and assert on spyInventory itself;
// do not assume original and spyInventory are the same instance.
~~~

This also explains why initial state may be copied, yet verification should focus on the **instance the service receives**. When injecting a spy into a service, pass `spyInventory` rather than accidentally passing `original`.

### A Spy Does Not Automatically Turn I/O into a Mock

If the real method reads a database, makes HTTP calls, writes files, or locks threads, unstubbed calls on a spy **can still execute those operations**. `doReturn` only isolates calls **matching the stubbing**; other arguments can still enter the real implementation.

Example:

~~~java
doReturn(5).when(inventory).available("BOOK-1");

// Warning: available("REMOTE") does not match the BOOK-1 stub;
// it may run the real method and throw an error.
// inventory.available("REMOTE");
~~~

Only use spies on objects where every branch is controllable or external effects have already been extracted behind separate ports. Avoid creating tests that can accidentally touch real data.

### `final`, `private` Methods and Mocking Tools

The ability to intercept `final` methods depends on the Mockito version and mock maker in use; modern Mockito supports many cases via the inline mock maker. Still, do not rely on a spy being able to replace every method in every environment. `private` methods cannot be stubbed directly using the public `when(spy.method())`/`doReturn(...).when(spy)` API because tests cannot invoke them as accessible methods.

If you need to replace a private method or deep internal structure just to test, revisit the design and extract the I/O task into an injectable collaborator.

## 9. Using Matchers and Verification with Spies

Mockito's argument matcher rules **stay the same** when the target is a spy:

~~~java
doReturn(7).when(inventory).available(eq("BOOK-7"));
~~~

If a call has multiple parameters and one parameter uses a matcher, **all remaining parameters must use matchers** such as `eq(...)`; do not mix literals and matchers. `anyString()` generally does not match `null`, so using broad matchers should reflect actual API preconditions.

`verify(spy).method(...)` works as well: Mockito records interaction history on the spy, whether the real body ran or a stub replaced it.

In `doReturnReplacesReadWithoutCallingRealMethod`:

~~~java
verify(inventory).available("BOOK-1");
~~~

This verification is meaningful because `reserve(...)` **must read available stock** to decide. However, do not verify every getter, helper, or internal sequence merely because Mockito can record them. Interactions worth verifying are those belonging to the **observable contract**.

Do not assume `verifyNoMoreInteractions(inventory)` is appropriate for spies. Real methods may call each other internally, causing interaction history to change on refactoring even when business outcomes stay right.

## 10. Common Pitfalls with `doReturn`, `doThrow`, `doAnswer`

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Exception occurs right at `when(spy.method()).thenReturn(...)` | `spy.method()` ran for real while evaluating the `when` expression. | Use `doReturn(...).when(spy).method(...)`. |
| `doReturn` has the wrong return type | Stub data is incompatible with the method's return type. | Return the proper type; read the `WrongTypeOfReturnValue` error if raised. |
| `doThrow` stub does not throw as expected | Call did not match stubbed arguments or a different method ran. | Check arguments, matchers, spy instance, and actual execution flow. |
| `doAnswer` hits `StackOverflowError` | Answer called the intercepted method back on the spy. | Use `invocation.callRealMethod()` for branches that need real execution. |
| Test logs a read event before the Act step | Real method ran during setup or stub configuration. | Check Arrange/Act ordering; use the `do...when(...)` API family. |
| Mock value mismatches spy's real state | Stub replaced the return value without updating corresponding fields. | Do not attach real-state expectations to stubbed data; consider a stateful fake. |
| Test accidentally hits network or real data | An unstubbed method on the spy ran the real implementation. | Isolate I/O with a dedicated mock or accurately stub every real-call point. |
| Spy created, yet service uses original object | Wrong instance injected; calls bypass the spy. | Pass the spy itself to the constructor and verify the right instance. |
| Test breaks after internal refactoring | Verified all calls on the spy instead of business outcomes. | Prefer asserting outputs and critical side effects; verify only when truly needed. |

**Note on strict stubbing:** `MockitoExtension` can report unused stubs or stubbing mismatches in appropriate cases. This helps trim dead setup, though it neither guarantees the spy causes no side effects nor proves the real dependency's contract.

## 11. Practice Exercises

Starting from `SpyStubbingTest`, carry out these standalone experiments:

1. In `doReturnReplacesReadWithoutCallingRealMethod`, temporarily replace `doReturn(5).when(inventory).available("BOOK-1")` with `when(inventory.available("BOOK-1")).thenReturn(5)`. Observe that `eventLog` changes **right during setup**, causing `events().isEmpty()` to fail. Restore `doReturn`.
2. Use `when(inventory.available("REMOTE")).thenReturn(5)` in a separate experimental test and observe that the real method throws before `thenReturn`. Use `doReturn(5).when(inventory).available("REMOTE")` to avoid setup-time failure.
3. For `publish("BOOK-2")`, remove `doThrow` and call the real method. Check that `events()` contains `"published:BOOK-2"`; then restore the failure scenario and verify no event is recorded.
4. In `doAnswerCanChooseStubOrCallRealMethod`, replace `"OTHER"` with `"REMOTE"`. Explain why `callRealMethod()` can throw an exception; never assume the real branch is always safe.
5. Try replacing `return invocation.callRealMethod()` with `return inventory.available(sku)` in an experimental test and explain the recursion risk. Restore the standard method immediately after observing.
6. Write tests for `reserve("BOOK-8", 1)` using `doReturn(0)` and `doReturn(2)` in two separate scenarios, verifying the insufficient-stock and sufficient-stock branches. Limit verification to necessary effects.

**Completion criteria:** learners can explain why `when(spy.method())` may run for real during stubbing, apply `doReturn` to avoid side effects, use `doThrow` for deliberate failures, and use `doAnswer` to control behavior or call `invocation.callRealMethod()`. At the same time, they recognize a spy's limitations regarding state and I/O.

**Key takeaway:** a spy is a **partial mock**: unstubbed calls can run real code. With spies, `doReturn`, `doThrow`, and `doAnswer` are especially valuable because they configure behavior **without accidentally running the real method during stub setup**. Use spies only when testing part of an implementation is truly necessary; for external dependencies, prefer mocking interfaces or using fakes with explicit contracts so unit tests stay reliable and resilient to refactoring.
