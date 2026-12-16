# Distinguishing Spies from the Delegation Model Using `delegatesTo`

In Mockito, both a **spy** and a **mock with the `delegatesTo(...)` default answer** can allow some calls to execute a real object's logic while stubbing other calls. Externally, the two approaches can sometimes look similar: when unstubbed, you see the real method's result; when stubbed, Mockito returns the value defined by the test.

Internally, however, the mechanisms **differ significantly**:

- With `Mockito.spy(realObject)`, Mockito creates a **separate spy object**, copying initial state from the supplied object (not a deep copy of the entire object graph). Unstubbed methods run on the **spy**; `this.otherMethod(...)` calls can continue passing through the spy, so they can be stubbed and recorded for `verify(...)`.
- With `Mockito.mock(Type.class, AdditionalAnswers.delegatesTo(delegate))`, Mockito creates a **mock** that forwards unstubbed calls by default to the **delegate object**. Logic executes on the delegate with the delegate's state; internal calls `this.otherMethod(...)` happen on the delegate, **bypassing the mock**, so they are neither stubbed nor verified on the mock as external calls would be.

This lesson belongs to the **Spies and Partial Mocks** chapter in the Java test doubles and Mockito practice module. We will verify differences in **state, self-invocation, stubbing, verification, and external side effects**, and then determine when to use each mechanism while avoiding tests that break easily under refactoring.

## 1. Two Different Paths for the Same Call

### Spy: Real Methods Run on the Spy

~~~mermaid
flowchart TD
    T["Unit test / Real SUT"] --> S["Mockito spy<br/>separate instance"]
    S --> M{"Method stubbed?"}
    M -->|Yes| V["Stubbed value / error"]
    M -->|No| R["Run real method on spy"]
    R --> I["this.otherMethod(...)<br/>can go through spy"]
    I --> L["Mockito can record / stub"]
~~~

If real `calculate()` calls `normalize()` on `this`, that call is normally observed by the Mockito spy (assuming the methods are interceptable by Mockito and free of mock-maker/JVM limitations).

### Delegation: Real Methods Run on the Delegate

~~~mermaid
flowchart TD
    T["Unit test / Real SUT"] --> M["Mockito mock<br/>defaultAnswer=delegatesTo(real)"]
    M --> Q{"Method stubbed?"}
    Q -->|Yes| V["Stubbed value / error"]
    Q -->|No| D["Forward call to real delegate"]
    D --> R["Real method runs on delegate"]
    R --> I["this.otherMethod(...)<br/>called directly on delegate"]
    I --> X["Not recorded as a call<br/>on the Mockito mock"]
~~~

Calls **entering the mock from the SUT** can still be verified with `verify(mock)`. Only calls *inside the delegate* are not automatically treated as separate calls on the mock.

Both diagrams describe typical behavior for mockable instance methods. Specific limitations for `static`, `private`, `final`, native methods, or mock maker configurations must be evaluated against the Mockito/JDK version in use; do not generalize edge cases solely from the diagrams.

## 2. Syntax for Creating a Spy and a Delegating Mock

Suppose we have an interface and a real implementation:

~~~java
interface FeePolicy {
    int surcharge(String plan);
}

final class LegacyFeePolicy implements FeePolicy {
    private int calls;

    @Override
    public int surcharge(String plan) {
        calls++;
        return "VIP".equals(plan) ? 10 : 20;
    }

    int calls() {
        return calls;
    }
}
~~~

Three ways to create a test double:

~~~java
import static org.mockito.AdditionalAnswers.delegatesTo;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.withSettings;

LegacyFeePolicy real = new LegacyFeePolicy();

// 1. Spy on real object; Mockito creates a separate spy instance.
LegacyFeePolicy spyPolicy = spy(real);

// 2. Interface mock, forwarding unstubbed calls to real.
FeePolicy delegatingPolicy = mock(
    FeePolicy.class,
    delegatesTo(real)
);

// 3. Same delegation model via MockSettings.
FeePolicy anotherDelegatingMock = mock(
    FeePolicy.class,
    withSettings().defaultAnswer(delegatesTo(real))
);
~~~

`delegatesTo` belongs to `org.mockito.AdditionalAnswers`. The form `mock(Type.class, delegatesTo(real))` uses the `mock` overload accepting an `Answer` as the default answer; `withSettings().defaultAnswer(...)` is useful when combining other mock settings.

**Note:** `spy(real)` does not return the `real` variable itself. In Mockito, a spy creates a mock object with copied initial state. Meanwhile, `delegatingPolicy` is a separate mock, yet unstubbed calls execute on the exact `real` instance provided. If you call `real.surcharge(...)` directly, Mockito does **not** record it as a call on `delegatingPolicy`.

## 3. Experiment A: Spy Has Its Own State; Delegate Uses Real State

Use a small class to observe directly instead of guessing:

~~~java
final class MutableCounter {
    private int count;

    MutableCounter(int initial) {
        this.count = initial;
    }

    void increment() {
        count++;
    }

    int value() {
        return count;
    }
}
~~~

The following test illustrates each step:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotSame;
import static org.mockito.AdditionalAnswers.delegatesTo;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.spy;

import org.junit.jupiter.api.Test;

class SpyVersusDelegateStateTest {
    @Test
    void spySaoChepTrangThaiConDelegateDungDoiTuongGoc() {
        MutableCounter real = new MutableCounter(10);
        MutableCounter copySpy = spy(real);
        MutableCounter delegating = mock(
            MutableCounter.class,
            delegatesTo(real)
        );

        assertNotSame(real, copySpy);

        // Increment state directly on real.
        real.increment();
        assertEquals(11, real.value());
        assertEquals(10, copySpy.value());
        assertEquals(11, delegating.value());

        // Real method on spy mutates spy state.
        copySpy.increment();
        assertEquals(11, copySpy.value());
        assertEquals(11, real.value());

        // Call on delegating mock mutates real.
        delegating.increment();
        assertEquals(12, real.value());
        assertEquals(12, delegating.value());
        assertEquals(11, copySpy.value());
    }
}
~~~

**Explaining the results:**

- When creating `copySpy`, the `count` field starts at `10`. Afterward `real.increment()` does not increment `copySpy.count`.
- Calling `copySpy.increment()` unstubbed runs the real method on the spy and increments **the spy's** state.
- Calling `delegating.increment()` causes Mockito to forward to `real.increment()`; thus the value on `real` changes.
- `delegating.value()` forwards to `real.value()`, observing the latest value from `real`.

Do not interpret a spy as a **deep copy**. If an object has a field referencing a mutable `List` or another service, internal references may still point to the same objects. Thus, **copied simple state** does not guarantee safe isolation of all referenced resources.

## 4. Experiment B: Self-Invocation Passes Through a Spy, Not Through a Delegating Mock

This is the difference that commonly causes tests to fail when migrating from `spy(...)` to `delegatesTo(...)`.

Consider a component whose `render(...)` method internally calls `normalize(...)`:

~~~java
import java.util.Locale;

class TextFormatter {
    String normalize(String raw) {
        return raw.trim().toUpperCase(Locale.ROOT);
    }

    String render(String raw) {
        return "[" + normalize(raw) + "]";
    }
}
~~~

With a spy, we can stub `normalize(...)` and then call `render(...)`:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.verify;

import org.junit.jupiter.api.Test;

class SpySelfInvocationTest {
    @Test
    void spyCoTheStubPhuongThucDuocGoiNoiBo() {
        TextFormatter formatter = spy(new TextFormatter());

        doReturn("OVERRIDE").when(formatter).normalize(" hi ");

        assertEquals("[OVERRIDE]", formatter.render(" hi "));
        verify(formatter).render(" hi ");
        verify(formatter).normalize(" hi ");
    }
}
~~~

Because `render`'s real code runs on the **spy**, `this.normalize(" hi ")` is intercepted by Mockito according to the stub and returns `"OVERRIDE"`. `verify(formatter).normalize(" hi ")` also observes that call.

Now replace the spy with a delegating mock:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.AdditionalAnswers.delegatesTo;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;

import org.junit.jupiter.api.Test;

class DelegateSelfInvocationTest {
    @Test
    void noiBoChayTrenDelegateVaBoQuaStubCuaMock() {
        TextFormatter real = new TextFormatter();
        TextFormatter forwarding = mock(
            TextFormatter.class,
            delegatesTo(real)
        );

        doReturn("OVERRIDE").when(forwarding).normalize(" hi ");

        assertEquals("[HI]", forwarding.render(" hi "));

        verify(forwarding).render(" hi ");
        verify(forwarding, never()).normalize(" hi ");
    }
}
~~~

The call path is `forwarding.render(" hi ")` → `real.render(" hi ")` → `real.normalize(" hi ")`. Stubbing `forwarding.normalize(" hi ")` has **no effect** on the internal `normalize` call occurring on `real`. Mockito records only the external `render` call entering `forwarding`, not the direct call inside `real` as a mock interaction.

However, if the test calls it **directly**:

~~~java
assertEquals("OVERRIDE", forwarding.normalize(" hi "));
~~~

then the stub on the mock takes effect. Therefore, you cannot conclude `delegatesTo` "does not support stubbing": it supports stubbing **calls into the mock**, without "reaching inside" self-calls within the delegate.

### One-Row-at-a-Time Comparison

| Behavior | `spy(real)` | `mock(Type.class, delegatesTo(real))` |
| --- | --- | --- |
| Unstubbed `wrapper.render(" hi ")` | Runs real `render` on the spy. | Runs real `render` on the delegate. |
| Inside `render`, calling `this.normalize(...)` | Can pass through the Mockito spy. | Executes directly on the delegate. |
| Stubbing `normalize(...)` affects self-calls | Can affect them, if the method is interceptable. | **Does not** affect self-calls on the delegate. |
| `verify(wrapper).normalize(...)` after only `render(...)` | Can succeed. | Does not see self-call; fails if expected to be called. |
| `verify(wrapper).render(...)` | Records the external call. | Records the external call. |

**This is an observational architecture difference**, not a Mockito bug. If you need to stub an internal call, consider extracting it into an **injected dependency** rather than partial mocking; that approach is usually clearer and more stable under refactoring.

## 5. Why Should You Use `doReturn` Instead of `when(...).thenReturn(...)`?

With a regular mock, `when(mock.method()).thenReturn(value)` is usually straightforward. With a spy or delegating mock, however, `mock.method()` **is evaluated by Java when declaring stubbing** and can run the real implementation.

Example with a class whose method mutates state:

~~~java
class SequenceCounter {
    private int next = 1;

    int takeNext() {
        return next++;
    }

    int peek() {
        return next;
    }
}
~~~

**Do not** write:

~~~java
// Intentionally dangerous example; on a spy or delegating mock,
// takeNext() may execute right during the stubbing step.
// when(wrapper.takeNext()).thenReturn(99);
~~~

In this case, `takeNext()` can increment the counter **before the Act step**. If the real method calls a database, HTTP, or throws an error, test setup can cause side effects or fail immediately.

The safer way:

~~~java
import static org.mockito.Mockito.doReturn;

doReturn(99).when(wrapper).takeNext();
~~~

Here `wrapper` refers to a spy or delegating mock created from `SequenceCounter`. `doReturn(...)` sets up the response **without running the real method body during stubbing**.

Standalone test:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.AdditionalAnswers.delegatesTo;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.spy;

import org.junit.jupiter.api.Test;

class SafeStubbingTest {
    @Test
    void doReturnKhongKichHoatMethodThatKhiCauHinh() {
        SequenceCounter original = new SequenceCounter();
        SequenceCounter spyCounter = spy(original);
        SequenceCounter delegatedCounter = mock(
            SequenceCounter.class,
            delegatesTo(original)
        );

        doReturn(99).when(spyCounter).takeNext();
        doReturn(77).when(delegatedCounter).takeNext();

        assertEquals(1, original.peek());
        assertEquals(1, spyCounter.peek());

        assertEquals(99, spyCounter.takeNext());
        assertEquals(77, delegatedCounter.takeNext());

        assertEquals(1, original.peek());
        assertEquals(1, spyCounter.peek());
    }
}
~~~

Do not overgeneralize that `doReturn(...)` is always better for every test. It receives less compile-time type checking than `when(...).thenReturn(...)`; on **pure mocks**, `when–thenReturn` syntax is usually easier to read. With spies/delegating mocks, `doReturn` is useful when avoiding real method execution during setup.

Similarly, use `doThrow(...).when(wrapper).method(...)` when simulating an exception without calling the real method during setup. For `void` methods, use `doNothing()`, `doThrow(...)`, or `doAnswer(...)` as appropriate; do not use `when(wrapper.voidMethod())`.

## 6. Real Service Example with a Legacy Collaborator

To see `delegatesTo` acting as a **test double for a dependency**, suppose a service computes total fees where `FeePolicy` contains stateful legacy logic. We want to keep real behavior for normal plans while stubbing only the free plan for testing.

~~~java
interface FeePolicy {
    int surcharge(String plan);
}

final class LegacyFeePolicy implements FeePolicy {
    private int calls;

    @Override
    public int surcharge(String plan) {
        calls++;
        return "VIP".equals(plan) ? 10 : 20;
    }

    int calls() {
        return calls;
    }
}

final class CheckoutService {
    private final FeePolicy feePolicy;

    CheckoutService(FeePolicy feePolicy) {
        this.feePolicy =
            java.util.Objects.requireNonNull(feePolicy);
    }

    int totalFor(String plan, int baseAmount) {
        if (baseAmount < 0) {
            throw new IllegalArgumentException("Negative amount");
        }
        return baseAmount + feePolicy.surcharge(plan);
    }
}
~~~

Unit test:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.AdditionalAnswers.delegatesTo;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

import org.junit.jupiter.api.Test;

class CheckoutDelegatingMockTest {
    @Test
    void chiStubNhanhDacBietConLaiUyQuyenChoLegacy() {
        LegacyFeePolicy realLegacy = new LegacyFeePolicy();
        FeePolicy partial = mock(
            FeePolicy.class,
            delegatesTo(realLegacy)
        );

        // Does not call realLegacy.surcharge("FREE") during Arrange.
        doReturn(0).when(partial).surcharge("FREE");

        CheckoutService service = new CheckoutService(partial);

        assertEquals(120, service.totalFor("STANDARD", 100));
        assertEquals(100, service.totalFor("FREE", 100));

        // STANDARD goes through delegate; FREE uses only the stub.
        assertEquals(1, realLegacy.calls());

        // Verification observes external calls on the mock.
        verify(partial).surcharge("STANDARD");
        verify(partial).surcharge("FREE");
    }
}
~~~

Key points:

1. `CheckoutService` is the real SUT, unmocked.
2. `partial` is a **Mockito mock** passed to the constructor; unstubbed calls go to `realLegacy`.
3. `surcharge("STANDARD")` executes real code on `realLegacy`, incrementing `calls`.
4. `surcharge("FREE")` matches the `doReturn(0)` stub, skipping real code and leaving `calls` unchanged.
5. `verify(partial)` verifies **calls from the SUT to the mock**, not internal calls inside the legacy implementation.

This illustrates a scenario needing part of real behavior. It does **not** mean partial mocking is the default choice. If you only need to verify `CheckoutService`'s `baseAmount + fee` rule, a regular mocked `FeePolicy` with `when(...).thenReturn(...)` is usually simpler and more stable. Do not pull real legacy logic into a unit test if it blurs the test's objective.

## 7. Verification: Observe the Boundary, Do Not Assume Every Call Is Observed

### What `verify(mock)` Sees

With a delegating mock, Mockito still records calls entering the mock from the SUT or test:

~~~java
FeePolicy partial = mock(
    FeePolicy.class,
    delegatesTo(new LegacyFeePolicy())
);

new CheckoutService(partial).totalFor("VIP", 100);

verify(partial).surcharge("VIP"); // Call through the mock.
~~~

If the test calls `realLegacy.surcharge("VIP")` directly instead of going through `partial`, Mockito **does not** record that call on `partial`.

### What `verify(mock)` Does Not See

Suppose the delegate has:

~~~java
class ReportingCalculator {
    int parse(String text) {
        return Integer.parseInt(text.trim());
    }

    int doubleValue(String text) {
        return parse(text) * 2;
    }
}
~~~

After `delegating.doubleValue(" 8 ")`, Mockito records `doubleValue(...)` on the mock; the `parse(...)` call executes on the delegate. The snippet below will **not** verify the delegate's self-call:

~~~java
// Wrong expectation snippet, for illustration only:
// verify(delegating).parse(" 8 ");
~~~

If `doubleValue(" 8 ")` properly returns `16`, asserting the result is usually enough; do not verify `parse(...)` just to measure coverage. Internal calls are **implementation details**, and locking them into tests can break tests on refactoring.

### Is `ArgumentCaptor` Needed?

If an SUT creates an object passed to a collaborator, a captor can still be used on calls going through the mock:

~~~java
ArgumentCaptor<FeeRequest> captor =
    ArgumentCaptor.forClass(FeeRequest.class);

verify(mockPort).calculate(captor.capture());
FeeRequest actual = captor.getValue();
~~~

`FeeRequest` and `mockPort` are illustrative types/variables for an API with a `calculate(FeeRequest)` method; this is not a standalone runnable test. The captor records **arguments on verified mock calls**; it does not capture hidden calls inside the delegate. When checking a known specific value, `verify(partial).surcharge("VIP")` is shorter and clearer.

## 8. Choosing Among Spy, `delegatesTo`, Regular Mock, and Fake

| Option | Default behavior | State | Can stub/verify self-calls? | When to consider |
| --- | --- | --- | --- | --- |
| `mock(FeePolicy.class)` | Does not run real logic; uses default answers. | State defined by test via stubbing. | No real self-calls if real code does not run. | **Prefer** for isolating simple dependencies. |
| `spy(real)` | Runs real methods on the spy when unstubbed. | Copies initial state from `real`; may share nested references. | **Usually yes**, if methods are interceptable by Mockito. | Needing to exercise part of a real object's behavior and observe self-calls. |
| `mock(Type.class, delegatesTo(real))` | Forwards unstubbed calls to `real`. | Real delegate owns and mutates state. | **No**, for self-calls running inside the delegate. | Special legacy scenarios needing partial delegation while keeping a mock at the boundary. |
| In-memory fake | Runs a simple test-written implementation. | Holds state per fake design. | Does not use Mockito `verify` unless wrapped in a mock; assert fake state. | Multi-operation flows or complex state needing a stable model. |
| Real object + integration test | Runs production implementation with suitable infrastructure. | Real state and external effects. | Verify outcomes or inspect external systems. | Needing to prove real HTTP/SQL/file adapters work. |

A useful guiding question is: **Which rule of the SUT is this test checking?** If calling the collaborator's real method is unnecessary to prove that rule, do not use partial mocking just because the API supports it.

### `delegatesTo` Is Not Automatically the Production Delegation Pattern

`AdditionalAnswers.delegatesTo(real)` is a **Mockito default answer strategy**, not a replacement for designing an explicit decorator/wrapper in production code. If forwarding, caching, or call monitoring is a production feature, write a class implementing the interface and delegating intentionally; then test that wrapper with regular unit tests.

## 9. Pitfalls Around State, References, and Resources

### (1) "A spy is always 100% independent of `real`"

False. A spy is not a deep copy. Primitive fields or immutable values are copied at creation time, yet if a reference field points to a mutable `List`, child object, connection, or singleton, the spy can **share that reference** with `real`. When a real method mutates the referenced object, both sides may still observe the same mutation.

Never treat a spy as a safe isolation sandbox for the filesystem, network, transactions, or global state.

### (2) "`delegatesTo` only copies data on creation"

False. The real delegate itself executes unstubbed methods. If a call mutates the delegate's state, later calls see that change. Note: the mock may apply stubbing to some methods and **skip** calling the delegate on stubbed matches; thus the delegate's state does not necessarily evolve identically to uninterrupted real calls.

### (3) "Every method on the delegate can be verified"

False. `verify(delegatingMock)` does not see direct calls to the delegate or self-calls inside the delegate. It observes calls passing through the mock. If a requirement calls for proving internal outcomes, prefer asserting meaningful results or state rather than trying to verify methods that bypass the mock.

### (4) "Stubbing a partial mock has no side effects"

False when using `when(wrapper.method())`: Java evaluates the method expression for Mockito to register stubbing. With a spy or delegated default answer, the real method can run right at setup time. Prefer `doReturn`/`doThrow`/`doAnswer` when avoiding that.

### (5) "You can use a delegating mock to test real infrastructure for free"

False. The real delegate can still open sockets, query databases, or produce external side effects. A forwarding mock **does not isolate** operations reaching the delegate; it only controls the methods you stub and records interactions entering the mock.

### (6) "Partial mocking makes tests more resilient"

Not necessarily. If a test stubs internal methods to force the SUT down a branch, it can break when code is refactored while business behavior stays unchanged. Inject dependencies via constructors, use meaningful interfaces, assert public outcomes, and verify necessary effects.

## 10. Annotation Syntax and Easily Confused APIs

Mockito supports `@Spy` when paired with an appropriate annotation initialization mechanism, such as `MockitoExtension` for JUnit Jupiter:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Spy;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class AnnotatedSpyTest {
    @Spy
    TextFormatter formatter = new TextFormatter();

    @Test
    void methodThatCoTheChayTrenSpy() {
        assertEquals("[HI]", formatter.render(" hi "));
    }
}
~~~

`@Spy` is **not synonymous** with `delegatesTo`. It creates a spy of an object, and `MockitoExtension` initializes the annotation. Conversely, the usual way to create a delegating mock is explicitly calling `mock(Type.class, delegatesTo(real))`.

Several APIs are often conflated:

- `Mockito.spy(real)`: creates a spy from an instance, copying initial state.
- `Mockito.mock(Type.class, AdditionalAnswers.delegatesTo(real))`: creates a mock whose default answer forwards calls to a delegate.
- `Mockito.CALLS_REAL_METHODS` (or `Answers.CALLS_REAL_METHODS`): default answer attempting to run real methods **on the mock**. It does not carry initialized state from a real object like `spy(real)` and does not forward to an external object like `delegatesTo(real)`.
- `thenCallRealMethod()`: configures a specific call to run the real implementation if possible; not equivalent to passing a full delegate instance to Mockito.
- `@InjectMocks`: attempts to wire mocks/spies into the SUT via injection; does not turn the SUT into a spy or create a default delegation model.

If the SUT has a clear constructor, invoke the constructor explicitly when the test needs clarity on exactly which collaborators are supplied. Do not add `@InjectMocks` just to save a few lines if it obscures dependency wiring.

## 11. Common Errors and How to Diagnose Them

| Symptom | Possible cause | Check / fix |
| --- | --- | --- |
| Spy misses changes just made on `real` | Spy holds copied initial state; `real` is not the spy instance itself. | Mutate the spy if testing spy behavior; do not rely on state synchronization between two objects. |
| Delegating mock unexpectedly mutates `real` | Unstubbed methods run directly on the delegate. | Audit forwarded methods and their side effects. |
| `verify(delegating).inner(...)` misses self-calls | Inner call runs on the delegate instead of through the mock. | Assert the outcome or extract controllable logic into an injected dependency. |
| Stubbing an internal method works on spy, not on delegate | Self-invocation on the delegate bypasses mock stubbing. | Test along the right call path or redesign isolation boundaries. |
| Counter/state increments during Arrange | `when(partial.method())` executed the real method during setup. | Use `doReturn(...).when(partial).method(...)`. |
| `WrongTypeOfReturnValue` | `doReturn(...)` returns a value incompatible with the return type. | Check the method signature and data type. |
| `UnnecessaryStubbingException` | Stub is unused on the executed test branch. | Remove unused stubs or place them closer to the tests needing them; do not apply `lenient()` habitually. |
| Verification sees wrong invocation count | Besides SUT calls, setup/test called the mock, or internal details are verified. | Inspect calls passing through the mock; avoid unnecessary direct calls to mocks in tests. |
| Test hits real HTTP/database | Partial mock/spy still runs unstubbed implementations. | Mock I/O ports or use fakes; test real adapters with separate integration tests. |
| Test fails after behavior-preserving refactor | Verified self-calls, call order, or internal methods. | Prefer outcome assertions and contract-effect verifications; do not lock method structure. |

An effective diagnostic rule is to ask: **On which instance did the call under test occur?** If it ran on `real`, `verify(mock)` cannot magically "see through" into `real`. If it ran on the spy, check whether Mockito can intercept the method and whether the stub applies to the right instance.

## 12. Exercise: Predicting Spy and Delegating Mock Behavior

Given the following class:

~~~java
class DiscountEngine {
    private int checks;

    int baseDiscount(String tier) {
        checks++;
        return "VIP".equals(tier) ? 20 : 5;
    }

    int finalDiscount(String tier) {
        return baseDiscount(tier) + 2;
    }

    int checks() {
        return checks;
    }
}
~~~

In a test:

~~~java
import static org.mockito.AdditionalAnswers.delegatesTo;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.spy;

DiscountEngine real = new DiscountEngine();
DiscountEngine copySpy = spy(real);
DiscountEngine forwarded = mock(
    DiscountEngine.class,
    delegatesTo(real)
);

doReturn(50).when(copySpy).baseDiscount("VIP");
doReturn(50).when(forwarded).baseDiscount("VIP");
~~~

Answer **before running the test**:

1. What does `copySpy.finalDiscount("VIP")` return? Does `copySpy.checks()` increase?
2. What does `forwarded.finalDiscount("VIP")` return? Does `real.checks()` increase?
3. When called directly, what does `forwarded.baseDiscount("VIP")` return? Does `real.checks()` increase?
4. Will `verify(forwarded).baseDiscount("VIP")` succeed if only `forwarded.finalDiscount("VIP")` was called?
5. If `when(forwarded.baseDiscount("VIP")).thenReturn(50)` is used instead of `doReturn`, what effect can happen right in Arrange?
6. When testing the final output of a service using this engine, is it necessary to verify every internal `baseDiscount(...)` call?

**Answer hints:**

- `copySpy.finalDiscount("VIP")` returns `52`: the real method calls `baseDiscount` on the spy, which is stubbed to `50`, plus `2`. Because real `baseDiscount` does not run on the stubbed branch, `copySpy.checks()` remains `0`.
- `forwarded.finalDiscount("VIP")` returns `22`: the delegating mock runs `real.finalDiscount("VIP")`, inside which `real.baseDiscount("VIP")` returns `20`, then adds `2`. `real.checks()` increments by `1`.
- Calling `forwarded.baseDiscount("VIP")` directly returns `50` per the stub and does not increment `real.checks()`.
- `verify(forwarded).baseDiscount("VIP")` does **not** see the self-call on `real`. However, if you already called `forwarded.baseDiscount("VIP")` directly as in question 3, verification can succeed because that direct call went through the mock. Keep scenarios separate during practice to avoid mixing interaction history.
- Using `when(...).thenReturn(...)` on a delegating mock can **call the real method on `real` right during configuration**, incrementing the counter. `doReturn` avoids real execution at setup time.
- If the business requirement only commits to the service's output, asserting that output is usually enough; verifying self-calls is unnecessary and can make the test brittle.

## 13. Checklist Before Choosing Partial Mocking

1. **Goal:** Is the test protecting a business outcome or pinning down an internal algorithm?
2. **Boundary:** Can we directly mock a collaborator interface and keep the SUT real instead of partial mocking?
3. **State:** Do we understand that spies copy initial state while delegating mocks use the delegate's state?
4. **References:** Does the object have nested mutable state or external resources that could cause side effects through a spy/delegate?
5. **Self-calls:** Do we need to stub/verify methods called via `this`? If yes, `delegatesTo` is not suited for that goal.
6. **Safe stubbing:** Are `doReturn`/`doThrow`/`doAnswer` needed to avoid running real methods during Arrange?
7. **Verification target:** Does the call under observation pass **through the mock/spy**, or run directly on the delegate?
8. **Avoid over-verification:** Does the test avoid `verifyNoMoreInteractions`, `InOrder`, call counts, and self-calls that are not part of the contract?
9. **Stability:** Are there hard-to-control dependencies on I/O, time, global state, or thread ordering?
10. **Architecture:** If many internal methods must be partial-mocked, should a dependency be extracted via constructor or modeled with an explicit stateful fake?

**Reference documentation:** Mockito Javadoc for [`AdditionalAnswers.delegatesTo(...)`](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/AdditionalAnswers.html), [`Mockito.spy(...)`](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/Mockito.html), and [`Mockito.doReturn(...)`](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/Mockito.html). Cross-check Javadoc against your project's Mockito/JDK versions, especially when `final` methods or mock maker constraints are involved.

**Key takeaway:** `spy(real)` uses a **separate spy instance with copied initial state**, whereas `mock(Type.class, delegatesTo(real))` uses a **Mockito mock forwarding unstubbed calls to the real delegate**. The difference shows up most clearly in **state and self-invocation**: a spy can intercept and record internal calls on itself, while a delegate executes internal calls on itself, bypassing the mock's stubbing and verification. Choose the tool based on the boundary under test, prioritizing outcomes and just enough business interaction checks so Java unit tests stay readable and resilient to refactoring.
