# Observing Internal Calls and Mocking Mechanism Limitations

## 1. Problem: Does a Spy See Calls Inside the Object Itself?

In the **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING** module, we practice using test doubles and Mockito to isolate dependencies in Java unit tests. Tests using `verify`, stubbing, argument matchers, and `ArgumentCaptor` usually observe **interactions between the class under test and a dependency**. When learning **Spies and Partial Mocks**, a natural question arises:

> If `checkout(...)` is called on a spy, and inside `checkout(...)` there is a call to `calculateDiscount(...)` on that same object, does Mockito record the internal call?

The conditional answer is: **for an instance method call that Mockito can intercept on the spy itself, internal calls routed through Java's virtual dispatch can usually be recorded and verified**. However, Mockito is not a tracer for every Java statement. `private` methods, constructors, `static` calls, operations on other objects, and certain proxy or mock maker mechanisms carry their own limitations.

More importantly, **should you check that internal call at all?** Most unit tests should prioritize **public outcomes and interactions at business boundaries**. Checking getters, helpers, or internal method-call order can break tests after a completely valid refactoring.

This lesson answers three questions:

1. By what mechanism does a Mockito spy execute real methods and record internal calls?
2. Which calls **can/cannot** be intercepted by a spy, and why does `when(spy.method())` easily cause side effects?
3. How do we choose **contract-aligned** verifications instead of turning tests into mirrors of implementation structure?

### Learning Objectives

After studying this lesson, you will be able to:

- Distinguish a **real object**, **mock**, **stub**, **fake**, **spy**, and **partial mock** in a Java scenario.
- Create `spy(realObject)`, invoke a real method, check output, and verify a supported internal call.
- Explain the difference between `this.helper()`, a `private` helper, a `static` utility, and a call to another collaborator.
- Choose `doReturn(...).when(spy)...` over `when(spy.method()).thenReturn(...)` when the real method must not run during stub setup.
- Recognize that `spy(real)` usually creates a **copy of state at spy creation time**, rather than simply forwarding every call to the original `real` variable.
- Distinguish a standard spy from a mock with `CALLS_REAL_METHODS` and a delegating mock with `delegatesTo(...)`.
- Explain limitations imposed by mock makers, Java virtual dispatch, `private`/`final`/`static`, and Spring/AOP proxies.
- Decide when **not** to verify internal methods and how to extract dependencies for more stable tests.

> Examples use **Java 17+, JUnit Jupiter, Mockito**. Spring proxy examples are purely conceptual comparisons and do not require running a Spring context. Interception support for `final`/`static` depends on Mockito version, mock maker, JVM, and test configuration; do not assume one uniform behavior across all environments.

## 2. How Do Spies, Mocks, and Partial Mocks Differ?

A **regular mock** is a test double whose default behavior is supplied by Mockito. When an unstubbed method is called, it typically returns default values: `false`, `0`, `null`, or special empty values depending on return type and version. It records interactions for `verify`.

A **spy** is built from a real object or configured to call real methods by default. When a call is not overridden, a spy usually **runs the real implementation** while Mockito can record the invocation. This is why spies carry higher risk than mocks when the real object performs I/O, mutates state, sends emails, or throws exceptions.

**Partial mock** names a style: **some methods run for real while others are stubbed/overridden**. A spy is a common way to achieve partial mocking, though not the only one. Mockito also provides `mock(SomeClass.class, CALLS_REAL_METHODS)`; that configuration differs from passing an initialized instance into `spy(...)`.

| Object | Unstubbed methods | Initial state | Use when |
| --- | --- | --- | --- |
| Real object | Run for real | Via constructor and real data | Best when code is self-contained and easy to construct |
| Regular mock | Usually return default answer, without running real logic | Mock state; real constructor usually does not run | Isolating a dependency |
| Stub | Predefined answers per scenario | Minimal | Supplying input data to a test |
| Fake | Has a simple implementation, e.g., an in-memory store | Managed by the fake | Needing consistent stateful behavior |
| Spy | Run for real by default, except stubbed calls | Usually starts from a copied state of the real object | Selectively observing or replacing real behavior |
| `mock(..., CALLS_REAL_METHODS)` | Attempts to call real method when unstubbed | Does not necessarily have constructor state of a real instance | Deliberate partial mocking while understanding initialization risks |

**Do not mistake a spy for "a mock of every internal helper."** A spy does not let you freely verify `private` methods via standard Mockito APIs, and recording an internal call does not mean that call is worth asserting.

## 3. Java Mechanics: Calling on a Spy and Self-Invocation

Java distinguishes instance calls using **virtual dispatch** from calls that do not go through the same mechanism. When a real method running on a spy calls an interceptable instance method **on that same spy**, the second call can pass through the interception mechanism and be recorded.

Visualize this:

~~~java
class PriceCalculator {
    long total(long subtotalCents, int discountPercent) {
        long discount =
            calculateDiscount(subtotalCents, discountPercent);
        return subtotalCents - discount;
    }

    long calculateDiscount(long subtotalCents, int percent) {
        return Math.multiplyExact(subtotalCents, percent) / 100;
    }
}
~~~

Inside `total(...)`, the call without an explicit receiver:

~~~java
calculateDiscount(subtotalCents, discountPercent);
~~~

semantically means a call on `this`:

~~~java
this.calculateDiscount(subtotalCents, discountPercent);
~~~

When `total(...)` is invoked **on the spy** and `calculateDiscount(...)` is a method Mockito can intercept, the internal call is normally recorded in the spy's interaction history.

~~~mermaid
flowchart TD
    T["JUnit test"] --> S["spy(PriceCalculator)"]
    S --> A["total(...) runs real code"]
    A --> B["this.calculateDiscount(...)"]
    B --> I{"Can call be intercepted by mock maker?"}
    I -->|Yes| M["Mockito intercepts and records interaction"]
    I -->|No| R["Java runs via its own mechanism; not verifiable with standard spy"]
    M --> V["verify(spy).calculateDiscount(...)"]
~~~

**Limitations to understand:**

- `this.helper()` running **on the spy itself** differs from `otherObject.helper()` running on another real object.
- For a `private helper`, the compiler does not provide the same override dispatch as a normal virtual method; a standard Mockito spy does not let you directly verify private methods.
- A `static method` call belongs to the class, not the spy instance. Mockito offers scoped static mocking in supported environments, yet that is **not** the standard `spy(instance)` mechanism.
- A `final method` can be intercepted by modern Mockito when using the inline mock maker; do not claim that every final method is always skipped or always supported across every runtime.
- Restrictions involving native methods, packages, modules, or security/JVM instrumentation can vary by version and environment.

### Observation Is Not the Same as a Contract

Just because Mockito *can* record `calculateDiscount(...)` does not mean **callers care how many methods the calculation is split into**. In this example, callers usually only need the final total to be accurate. If code is refactored to compute the discount inline with a direct formula, the total stays right while `verify(spy).calculateDiscount(...)` fails. That is a fragile test.

## 4. End-to-End Example: Real `CheckoutService` and Payment Recording Port

To make clear when a spy is needed and when it is not, let us use a real service object. It computes a discount itself and then calls a `ChargeRecorder` dependency that causes side effects.

These example types can live in package `example.checkout`:

~~~java
package example.checkout;

record CheckoutRequest(
    String orderId,
    long subtotalCents,
    int discountPercent
) {}

record CheckoutResult(
    String orderId,
    long chargedCents
) {}

interface ChargeRecorder {
    void recordCharge(String orderId, long amountCents);
}
~~~

Class under test:

~~~java
package example.checkout;

class CheckoutService {
    private final ChargeRecorder recorder;

    CheckoutService(ChargeRecorder recorder) {
        this.recorder = recorder;
    }

    CheckoutResult checkout(CheckoutRequest request) {
        if (request == null
                || request.orderId() == null
                || request.orderId().isBlank()
                || request.subtotalCents() <= 0
                || request.discountPercent() < 0
                || request.discountPercent() > 100) {
            throw new IllegalArgumentException(
                "Invalid checkout request"
            );
        }

        long discount = calculateDiscount(
            request.subtotalCents(),
            request.discountPercent()
        );
        long charged = Math.subtractExact(
            request.subtotalCents(), discount
        );

        recorder.recordCharge(request.orderId(), charged);

        return new CheckoutResult(
            request.orderId(), charged
        );
    }

    // Package-private, non-final: easy to illustrate virtual self-invocation.
    long calculateDiscount(long subtotalCents, int percent) {
        return Math.multiplyExact(subtotalCents, percent) / 100;
    }
}
~~~

An order of **10,000 cents** with a **10%** discount must record a charge of **9,000 cents**.

**Scope:** `ChargeRecorder` is a simulated port and does not process real money transactions. Using `Math.multiplyExact` checks for arithmetic overflow; currency rounding rules, taxes, refunds, and idempotency require separate modeling in production applications.

Diagram of the two testing approaches:

~~~mermaid
flowchart LR
    T["JUnit test"] --> C["Real CheckoutService / spy"]
    C --> H["calculateDiscount (internal)"]
    C --> P["Mocked ChargeRecorder (boundary)"]
    T -.-> O["assert CheckoutResult"]
    T -.-> V["verify ChargeRecorder"]
    T -.-> Q["verify helper on spy (depends on goal)"]
~~~

## 5. Preferred Test: No Spy Needed, Verify Only the Contract

First write the simplest unit test, where `CheckoutService` is a **real object** and the payment-recording dependency is a mock:

~~~java
package example.checkout;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock ChargeRecorder recorder;

    private CheckoutService service;

    @BeforeEach
    void setUp() {
        service = new CheckoutService(recorder);
    }

    @Test
    void calculatesDiscountAndRecordsCorrectCharge() {
        CheckoutRequest request =
            new CheckoutRequest("ORD-1", 10_000L, 10);

        CheckoutResult result = service.checkout(request);

        assertEquals(
            new CheckoutResult("ORD-1", 9_000L),
            result
        );
        verify(recorder).recordCharge("ORD-1", 9_000L);
    }
}
~~~

The test protects two things:

1. **The public result** of `checkout(...)` contains the right order ID and amount.
2. **The boundary side effect** `ChargeRecorder` is invoked with the right data.

The test **does not care** whether the discount is computed in a helper, via a factory, a record, or inline inside `checkout`. If the team refactors the implementation while keeping the contract, the test stays green.

**This is the default option to prefer.** Bring in a spy only when there is a specific reason worth protecting or a legacy real behavior that is hard to replace.

## 6. Observing Internal Calls with a Spy

Using `CheckoutService` from Section 4, we can create a spy from the real service:

~~~java
@Test
void spyCanObserveSupportedSelfInvocation() {
    CheckoutService spied =
        spy(new CheckoutService(recorder));

    CheckoutRequest request =
        new CheckoutRequest("ORD-2", 10_000L, 10);

    CheckoutResult result = spied.checkout(request);

    assertEquals(9_000L, result.chargedCents());

    // The discount call happens inside checkout(...)
    // and is invoked on the spy itself via virtual dispatch.
    verify(spied).calculateDiscount(10_000L, 10);

    // External interaction is still checked separately.
    verify(recorder).recordCharge("ORD-2", 9_000L);
}
~~~

Place this `@Test` method inside `CheckoutServiceTest` from Section 5 to reuse the imports and `recorder` field. `CheckoutService` does not mark `calculateDiscount` as `private`; the test package shares `example.checkout`, so it can reference the method in `verify`.

Here, `spied.checkout(request)` runs the real method. From inside the real method, the call to `calculateDiscount(...)` dispatches on the spy and can be recorded by Mockito. After the Act step, `verify(spied).calculateDiscount(...)` only **reads the interaction history**, without re-executing the discount calculation.

You could verify the outer call:

~~~java
verify(spied).checkout(request);
~~~

but that is usually **unnecessary**: the test already actively called `spied.checkout(request)` in the Act step, so verifying that same call adds little value. Internal verification is only meaningful when you genuinely must enforce control flow under a special contract.

### Conditions for This Example to Work

- `spied` is **the exact instance on which the test invokes `checkout(...)`**.
- `checkout` calls `calculateDiscount` on `this`, not on another newly created instance.
- The intercepted method is of a kind Mockito can intercept in the current runtime.
- The test does not replace the real method with stubbing that blocks the path under observation.

If any of these conditions change, do not assume the spy will record every call.

## 7. Why Verifying Internal Methods Usually Makes Tests Fragile

Suppose the team refactors `CheckoutService`:

~~~java
CheckoutResult checkout(CheckoutRequest request) {
    // Validation stays as before.
    long discount = Math.multiplyExact(
        request.subtotalCents(),
        request.discountPercent()
    ) / 100;

    long charged = request.subtotalCents() - discount;
    recorder.recordCharge(request.orderId(), charged);
    return new CheckoutResult(request.orderId(), charged);
}
~~~

This snippet alters only the post-validation calculation; the input validation checks from the full implementation in Section 4 are still kept.

With an input of 10,000 cents and a 10% discount, the result is still **9,000 cents** and the charge recorder is still called properly. The test in Section 5 still passes. Yet the following check will fail:

~~~java
verify(spied).calculateDiscount(10_000L, 10);
~~~

because the helper method is no longer invoked, even though **observable behavior is not wrong**.

This is an example of **oververification**: the test checks **how it is implemented** rather than **the contract**.

### When Might Checking Internal Calls Make Sense?

There are exceptional scenarios, requiring careful judgment:

- A legacy class has a method-calling sequence described as a **mandatory protocol** and you cannot extract dependencies yet.
- You are writing temporary characterization tests before refactoring to capture existing behavior and assess change risk.
- There is a requirement **not to run an expensive operation** multiple times, and temporarily you can only observe a supported method; long-term, move the check to a port or counter truly representing that cost.
- You are debugging and need to confirm whether a self-invocation actually happens.

Even in those cases, document why the internal constraint is necessary. Once refactoring is complete, replace temporary checks with outcome assertions and boundary interaction checks whenever possible.

## 8. The Biggest Trap: `when(spy.method())` Runs the Real Method During Stubbing

With a pure mock, writing `when(mock.method()).thenReturn(value)` is normally safe because unstubbed methods do not run real logic. With a **spy**, this syntax **calls the real method right while configuring stubbing**:

~~~java
CheckoutService spied =
    spy(new CheckoutService(recorder));

// calculateDiscount(...) is executed IMMEDIATELY inside when(...).
when(spied.calculateDiscount(10_000L, 10))
    .thenReturn(1_000L);
~~~

In the example above, calling the real method during setup has no dangerous side effects because it is pure arithmetic. However, if the real method writes files, sends requests, mutates collections, requires a DB connection, or throws errors, the test can trigger side effects **right in the Arrange section**.

A clearer case is spying on an empty list:

~~~java
java.util.List<String> list =
    spy(new java.util.ArrayList<>());

// WRONG for an empty list: real get(0) runs during setup.
// Can throw IndexOutOfBoundsException right here.
when(list.get(0)).thenReturn("A");
~~~

Do not misinterpret this error as "Mockito cannot stub a spy." The issue stems from how `when(...)` requires Java to evaluate the method call in its argument.

### Solution: `doReturn(...).when(spy).method(...)`

~~~java
java.util.List<String> list =
    spy(new java.util.ArrayList<>());

doReturn("A").when(list).get(0);

// Does not access the real element during the stubbing step.
assertEquals("A", list.get(0));
~~~

With `CheckoutService`:

~~~java
CheckoutService spied =
    spy(new CheckoutService(recorder));

// Does not execute real calculateDiscount when stubbing.
doReturn(1_000L)
    .when(spied)
    .calculateDiscount(10_000L, 10);
~~~

The `doReturn` syntax is especially useful when you **must** use a spy and do not want the real method running in Arrange. Similarly, Mockito provides `doThrow`, `doAnswer`, `doNothing`, and `doCallRealMethod` for intentional scenarios.

**Note:** the `doReturn/doAnswer` family does not check return value types as strictly at compile time as some `thenReturn` overloads; match the return type carefully to avoid runtime errors. Also, an overly broad stub on a spy can mask bugs in the real method you thought you were testing.

## 9. Partial Mocking: Replace Only One Helper, Run the Rest for Real

You can simulate the result of `calculateDiscount(...)` while letting `checkout(...)` execute for real:

~~~java
@Test
void partialStubbingChangesDiscountButRunsCheckout() {
    CheckoutService spied =
        spy(new CheckoutService(recorder));

    doReturn(1_250L)
        .when(spied)
        .calculateDiscount(10_000L, 20);

    CheckoutResult result = spied.checkout(
        new CheckoutRequest("ORD-3", 10_000L, 20)
    );

    assertEquals(
        new CheckoutResult("ORD-3", 8_750L),
        result
    );
    verify(recorder).recordCharge("ORD-3", 8_750L);
}
~~~

Key explanation:

- Under the real `20%` rule, the discount on 10,000 cents is **2,000 cents**, leaving 8,000.
- This test **intentionally replaces** the `calculateDiscount(...)` call with **1,250 cents**, so real `checkout` code charges 8,750 cents.
- Therefore, this test **does not verify the real discount algorithm**. It only verifies how `checkout` handles a simulated helper return value.

If the goal is to protect the correctness of the discount calculation, there must be a test **without stubbing the helper** asserting 8,000 cents. If the goal is to isolate complex discount rules to test orchestration, it is better to **extract `DiscountPolicy` as a dependency** and mock it directly, rather than partial-mocking an internal method of the same service.

### Why Is Partial Mocking Hard to Maintain?

When the implementation switches from calling `calculateDiscount` to using a policy object or inlining the formula, the test's stub stops applying. The test may fail or start running different logic, even though the public contract remains intact.

Partial mocking makes tests **know too much about class internals**. This is occasionally necessary with legacy code, yet should not be treated as a default unit testing practice.

## 10. A Spy Is Not Like a Wrapper Delegating to the Original Object

A common misconception: `spy(real)` is merely a wrapper forwarding every call to the exact `real` instance held in a variable. Mockito documents that a spy **typically creates a copy of the passed object's state** and executes calls on the spy, **rather than simply delegating** to the original object.

Example using a stateful class:

~~~java
class Counter {
    private int value;

    void increment() {
        value++;
    }

    int current() {
        return value;
    }
}
~~~

Test:

~~~java
@Test
void spyAndOriginalAreNotTheSameStatefulInstance() {
    Counter original = new Counter();
    Counter spied = spy(original);

    assertNotSame(original, spied);

    spied.increment();

    assertEquals(1, spied.current());
    assertEquals(0, original.current());
}
~~~

With primitive `int` state directly inside the object, mutating `spied` does not update `original`. Keep this in mind whenever a test holds references to both original and spy.

**Beware of nested objects:** the copy is not necessarily an independent deep copy of the whole object graph. If `original` holds a reference to a `List` or external collaborator, those references can be shared. Thus, do not assume all nested mutable state is isolated like the `int value` field in this example.

### Interact Consistently on the Spy

Do not do this:

~~~java
Counter original = new Counter();
Counter spied = spy(original);

original.increment();

// Verifying interactions on spied will not see calls
// made directly on original.
verify(spied).increment(); // Fails.
~~~

Recorded calls must occur **on the spy**. If the code under test receives `original` instead of `spied`, verifying `spied` in the test is meaningless.

When setting up a test, build the real object with the right state, spy it, and **then pass the spy to the code under observation**. Avoid continuing to mutate/call the original object expecting the spy to update alongside it.

## 11. Limitations by Method Kind Under the Mocking Mechanism

Do not lump every Java call into the same bucket. The table below helps determine observability from a **standard Mockito spy**:

| Call type | Observable/stubbable by a standard spy? | Notes |
| --- | --- | --- |
| Public/protected/package-private interceptable instance method | **Usually yes** | Must use the spy instance, accessible visibility, and supported mock maker |
| Supported instance `this.helper()` | **Usually yes** | Self-invocation can be recorded via virtual dispatch |
| Private method `this.privateHelper()` | **Not directly via standard `Mockito.spy`** | There is no `verify(spy).privateMethod(...)` API; test public effects |
| Object constructor | **Not via an already-created spy** | Mockito has scoped construction mocking, which is not spying every constructor |
| Static method | **Not an interaction on a spy instance** | Mockito has `mockStatic` in supported environments; a different mechanism |
| Final instance method | **Depends on mock maker/runtime** | Modern inline mock maker supports many final cases; do not assume unconditionally |
| Native methods and certain special methods | **May have limitations** | Depends on JVM/Mockito and instrumentation technique |
| Code calling `new OtherClass().method()` | **Not recorded on the current class's spy** | The call executes on a different object |
| Code calling an injected collaborator | **Verify on the collaborator mock** | Dependency boundary is the natural observation point |
| `equals()` and `hashCode()` | **Handled specially in Mockito** | Do not treat them like arbitrary helpers for stubbing/verification |

**Distinction to keep clear:** "Mockito supports static/final mocking in certain configurations" **does not mean** "a spy of any object automatically records every static/final/private call."

### Private Helpers

Suppose:

~~~java
class ReportFormatter {
    String format(String text) {
        return normalize(text);
    }

    private String normalize(String text) {
        return text.trim();
    }
}
~~~

Sensible test:

~~~java
@Test
void formatTrimsWhitespace() {
    ReportFormatter formatter = new ReportFormatter();

    assertEquals("hello", formatter.format("  hello  "));
}
~~~

Standard Mockito cannot and need not write `verify(spy).normalize("  hello  ")` from normal Java code, because `normalize` is private and inaccessible to the test. Changing `private` to `public` **solely to make `verify` compile** is a sign of poor test design.

### Static Calls and Constructors Are Separate Boundaries

Mockito provides scoped APIs such as `MockedStatic` and `MockedConstruction` in supported environments. These are distinct tools from `spy(realObject)` and require careful lifecycle management (typically via `try-with-resources`) so they do not pollute other tests.

If an application repeatedly relies on static calls or `new` expressions with I/O, consider dependency injection or a factory interface before reaching for broad interception of object creation.

## 12. `CALLS_REAL_METHODS` Does Not Automatically Have Initialized State

Mockito can create a partial mock directly:

~~~java
import static org.mockito.Mockito.*;

PriceEngine engine =
    mock(PriceEngine.class, CALLS_REAL_METHODS);
~~~

Yet this is not the same as `spy(new PriceEngine(...))`. A mock created with `CALLS_REAL_METHODS` does not by default run constructors and field initializers like a normal instance, unless you explicitly request a supported initialization mechanism.

Illustrative example:

~~~java
class PriceEngine {
    private int baseline = 7;

    int baseline() {
        return baseline;
    }

    int twice() {
        return baseline() * 2;
    }
}
~~~

Comparison:

~~~java
@Test
void partialMockMayLackConstructorInitializedState() {
    PriceEngine real = new PriceEngine();
    PriceEngine spied = spy(real);

    PriceEngine partial =
        mock(PriceEngine.class, CALLS_REAL_METHODS);

    assertEquals(14, spied.twice());

    // By default, mock does not run constructor/field initializers
    // like a genuinely instantiated PriceEngine:
    assertEquals(0, partial.twice());
}
~~~

This example underscores the risk when a real method reads an uninitialized field. In complex classes, the result can be a `NullPointerException` instead of `0`.

**Recommendation:** if real state is needed, construct a real instance properly and spy it, or better yet, test the real object with mocked collaborators. Do not assume `CALLS_REAL_METHODS` is an "identical spy" with complete constructor setup.

## 13. Mockito Spies and Spring/AOP Proxies Can Behave Differently

Here is an easy point of confusion for Spring users:

- **Mockito spy**: records calls via Mockito's interception mechanism on the spy. For supported `this.helper()` calls, internal calls can pass through the spy and be recorded.
- **Spring AOP proxy-based advice**: in standard proxy mode, a method on the target calling another method via `this.someMethod()` can **bypass the proxy**, so advice such as `@Transactional`, `@Cacheable`, or `@Async` on the internally invoked method is not necessarily applied as expected.

These two statements **do not contradict**: one describes Mockito's mocking/interception mechanism, and the other describes how Spring applies advice via AOP proxies. Spring supports multiple proxy/weaving modes; do not generalize with a single statement for every Spring configuration.

Conceptual example:

~~~java
class PaymentFacade {
    void process() {
        saveInTransaction(); // self-invocation
    }

    // In a Spring app, @Transactional on this method
    // must be evaluated against the configured AOP proxy mode.
    void saveInTransaction() { /* ... */ }
}
~~~

If real transactions need verification, **verifying self-invocation with a Mockito spy does not prove a transaction was opened**. You must use integration tests with the proper Spring transaction manager and persistence setup.

In particular, never use a spy to "prove" a Spring proxy will intercept `this.method()`. Tests must distinguish whether the running instance is a proxy, a target, or a Mockito spy wrapping one of them. When learning pure Mockito, plain Java examples like `CheckoutService` let you observe the mechanism more clearly.

## 14. A Delegating Mock `delegatesTo(real)` May Not Record Self-Invocation

Aside from spies, Mockito has a mock mechanism whose default answer **forwards calls to another real object**, commonly via `AdditionalAnswers.delegatesTo(realObject)`.

Concept:

~~~java
import static org.mockito.AdditionalAnswers.delegatesTo;
import static org.mockito.Mockito.*;

PriceCalculator real = new PriceCalculator();

PriceCalculator forwarding =
    mock(PriceCalculator.class, delegatesTo(real));
~~~

Here, `forwarding.total(...)` forwards to `real.total(...)`. Inside `real.total(...)`, the call `this.calculateDiscount(...)` runs **on `real`**, not on the forwarding mock.

Consequence: Mockito can record **calls entering the forwarding mock**, yet **you should not assume** it also records self-calls inside the delegate object:

~~~java
forwarding.total(10_000L, 10);

verify(forwarding).total(10_000L, 10);

// Do not expect the verify below to always be supported
// as if a spy were running code on itself:
// verify(forwarding).calculateDiscount(10_000L, 10);
~~~

Because the receiver mechanism differs, **`spy(real)`** and **a mock with `delegatesTo(real)`** are not interchangeable when the goal is observing self-invocation.

Reminder: most business tests should still choose **asserting the `9_000L` outcome** instead of tying the test to `calculateDiscount`.

## 15. Using Spies with `void` Methods and Real Side Effects: Be Extra Careful

A spy calls real methods by default. If a real `void` method writes a file or emits an event, calling it in a test can **actually produce side effects**. Therefore, do not spy directly on an I/O-performing service and call it in unit tests without replacing dangerous ports first.

Example of a class with a counter:

~~~java
class AuditCounter {
    private int recorded;

    void record() {
        recorded++;
    }

    int recordedCount() {
        return recorded;
    }
}
~~~

Test with a real `void` method:

~~~java
@Test
void realVoidMethodRunsOnSpyUnlessStubbed() {
    AuditCounter spied = spy(new AuditCounter());

    spied.record();

    assertEquals(1, spied.recordedCount());
    verify(spied).record();
}
~~~

If you want to suppress `record()`'s behavior while still verifying the call:

~~~java
@Test
void doNothingSuppressesRealVoidMethodOnSpy() {
    AuditCounter spied = spy(new AuditCounter());

    doNothing().when(spied).record();

    spied.record();

    assertEquals(0, spied.recordedCount());
    verify(spied).record();
}
~~~

This demonstrates: **Mockito can record the call even when the real method implementation is replaced**. Yet if the goal is testing that `AuditCounter.record()` increments state properly, the `doNothing` test does not prove that.

Useful APIs:

- `doNothing().when(spy).voidMethod(...)`: suppresses real `void` behavior when needed.
- `doThrow(exception).when(spy).voidMethod(...)`: throws an intentional error without running the real method.
- `doAnswer(invocation -> { ...; return null; }).when(spy).voidMethod(...)`: creates controlled fake side effects.
- `doCallRealMethod().when(mockOrSpy).method(...)`: explicitly opts into running the real implementation when the test contract requires it.

Do not turn every `void` method into a spy call just because it returns no value. For collaborators with side effects, **mocking an interface and verifying calls** is usually simpler.

## 16. Extract Dependencies Instead of Partial-Mocking a Hard-to-Control Helper

Suppose `calculateDiscount` later requires customer-specific promotional rules. If tests repeatedly write:

~~~java
doReturn(1_000L)
    .when(spiedCheckout)
    .calculateDiscount(10_000L, 10);
~~~

then the tests are steering business logic **through internal details** of `CheckoutService`. A more maintainable design is to introduce a dependency boundary named after that policy.

Example:

~~~java
package example.checkout;

interface DiscountPolicy {
    long discountCents(long subtotalCents, int percent);
}

class CheckoutWithPolicy {
    private final DiscountPolicy discounts;
    private final ChargeRecorder recorder;

    CheckoutWithPolicy(
        DiscountPolicy discounts,
        ChargeRecorder recorder
    ) {
        this.discounts = discounts;
        this.recorder = recorder;
    }

    CheckoutResult checkout(CheckoutRequest request) {
        if (request == null
                || request.orderId() == null
                || request.orderId().isBlank()
                || request.subtotalCents() <= 0
                || request.discountPercent() < 0
                || request.discountPercent() > 100) {
            throw new IllegalArgumentException(
                "Invalid checkout request"
            );
        }

        long discount = discounts.discountCents(
            request.subtotalCents(), request.discountPercent()
        );
        long charged =
            Math.subtractExact(request.subtotalCents(), discount);

        recorder.recordCharge(request.orderId(), charged);
        return new CheckoutResult(request.orderId(), charged);
    }
}
~~~

Tests simply mock the policy and recorder:

~~~java
@Test
void checkoutUsesDiscountPolicyAndRecordsCharge() {
    DiscountPolicy discounts = mock(DiscountPolicy.class);
    ChargeRecorder recorder = mock(ChargeRecorder.class);

    when(discounts.discountCents(10_000L, 10))
        .thenReturn(1_000L);

    CheckoutWithPolicy service =
        new CheckoutWithPolicy(discounts, recorder);

    CheckoutResult result = service.checkout(
        new CheckoutRequest("ORD-4", 10_000L, 10)
    );

    assertEquals(9_000L, result.chargedCents());
    verify(discounts).discountCents(10_000L, 10);
    verify(recorder).recordCharge("ORD-4", 9_000L);
}
~~~

This is an **alternative design example**, not something automatically inserted into `CheckoutServiceTest` in Section 5; if adding it to a project, place the test in the appropriate class and package.

Benefits:

- `DiscountPolicy` is a **real dependency boundary**, so verifying the policy call carries contract meaning.
- Tests can swap `CheckoutWithPolicy`'s implementation without depending on internal helper methods.
- The real discount policy can be unit tested independently with a real object and boundary cases.

**Rule of thumb:** if you keep spying and stubbing a helper to test a service, consider whether that helper hides an independent responsibility deserving its own interface.

## 17. Matchers, `ArgumentCaptor`, and `InOrder` When Working with Spies

Mockito still records arguments for `verify` on a spy:

~~~java
verify(spied).calculateDiscount(10_000L, 10);
~~~

If one parameter must be exact while another uses a matcher, follow the rule that **all parameters in the same invocation must be matchers**:

~~~java
verify(spied).calculateDiscount(
    eq(10_000L),
    anyInt()
);
~~~

To compile the snippet above, add static imports for `org.mockito.ArgumentMatchers.eq` and `anyInt` (or `import static org.mockito.ArgumentMatchers.*;`).

However, `anyInt()` is too broad if the test's goal is to guarantee a **10%** discount. Instead of using wide matchers just to make a test pass, keep literals when exact values matter.

### Where Should `ArgumentCaptor` Sit?

If a service constructs a DTO passed to a collaborator, place the captor on the **collaborator mock**:

~~~java
interface ChargeCommandPort {
    void charge(ChargeCommand command);
}

record ChargeCommand(String orderId, long amountCents) {}
~~~

After the Act step has called `charge(...)`:

~~~java
ArgumentCaptor<ChargeCommand> captor =
    ArgumentCaptor.forClass(ChargeCommand.class);

verify(chargePort).charge(captor.capture());
assertEquals("ORD-5", captor.getValue().orderId());
assertEquals(9_000L, captor.getValue().amountCents());
~~~

The snippet assumes `chargePort` is a mock injected into a suitable service and `ArgumentCaptor` is imported. It illustrates an **alternative boundary**, not the `ChargeRecorder` API in the main example.

### Is `InOrder` Needed?

Only when **ordering is part of the contract**. If you must verify authorization runs before recording a charge, a clean way is having separate `AuthorizationPort` and `ChargeRecorder` boundaries and using `InOrder` **on those collaborator mocks**, rather than enforcing order across internal private/public helpers.

Do not write `verifyNoMoreInteractions(spied)` at the end of every test. A spy may record calls the test does not care about, so forbidding all internal interactions makes tests very likely to break during refactoring.

## 18. Comparing Commonly Confused Scenarios

| Scenario | Observable via a spy? | Preferred approach |
| --- | --- | --- |
| `checkout` calls non-private instance `calculateDiscount` on the spy itself | Usually yes | Assert outcome and verify collaborators; verify helper only when truly needed |
| `checkout` calls `private validate()` | Not directly via standard Mockito spy | Test invalid input and assert no side effects |
| `checkout` creates `new Helper()` and calls its method | Not seen on `checkout`'s spy | Inject a `Helper` interface/factory if it is a dependency |
| `checkout` calls injected `ChargeRecorder` port | Verify on the port's mock | Assert charge command has right amount and order ID |
| Spy created, then test keeps calling `original` | Spy does not see calls on `original` | Call and inject the spy itself |
| `when(spy.method())` on a method with side effects | Real method may run during stubbing | `doReturn`/`doThrow`/`doAnswer` when behavior must be replaced |
| `mock(Class, CALLS_REAL_METHODS)` reads constructor-set field | Risk of uninitialized field | Spy on a real instance or use DI |
| Spring target calls `this.transactionalMethod()` | Depends on Spring mode; usually bypasses advice in proxy mode | Transaction/proxy integration test |
| Need to verify helper runs exactly 3 times for performance | Possible, though locks implementation | Observe an expensive port/counter per contract if one exists |
| Refactor inlines helper without changing output | Helper verification fails | Assert only observable behavior |

## 19. Common Errors and How to Diagnose Them

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `verify(spy).helper(...)` reports not invoked | Helper ran on another object, method is uninterceptable, or branch was not taken | Identify real receiver and invocation path |
| Test throws right inside `when(spy.method())` | Real method was called during stubbing | Use `doReturn(...).when(spy).method(...)` |
| Test passes, yet real method never ran | Helper was stubbed with `doReturn` | Write separate test for real logic; do not treat partial mocks as testing the helper |
| Spy misses changes just made on `original` | `spy(real)` does not simply delegate all calls to `original` | Act on the spy and inspect state of the injected object |
| `verify(spy).privateMethod(...)` fails to compile | Private method is inaccessible and not directly verifiable in standard Mockito | Check public outcomes |
| Static helper does not appear in spy history | Static call is not an invocation on a spy instance | Test outcomes or use scoped static mocking if truly needed |
| Final method works on machine A but fails on machine B | Different mock maker/JVM/Mockito versions | Check configuration; do not assume universal support |
| Test breaks after inlining helper into `checkout` | Verified internal method that is not part of the contract | Remove helper verification; assert output/ports |
| `CALLS_REAL_METHODS` throws NPE | Field was not initialized via constructor | Use real instance/spy or DI |
| Spring proxy skips advice on self-call | Self-invocation bypasses AOP proxy in proxy mode | Adjust design or verify Spring proxy configuration |
| Verifying a spy reveals extra unverified interactions | Test applies `verifyNoMoreInteractions` too strictly | Verify only contract-level interactions |
| Test triggers real network/file writes | Spy runs real methods by default | Mock I/O collaborators; do not spy services with uncontrolled side effects |
| Mockito reports argument mismatch | Matcher too broad/narrow or wrong `equals` behavior | Inspect actual invocation, `equals`, and corresponding boundary |

### Procedure for Debugging Self-Invocation Verification Failures

When `verify(spied).helper(...)` fails, ask six questions in order:

1. **Did the Act step invoke the spy**, or `original`/another instance?
2. **Did the real method run**, or was `checkout` itself stubbed so the inner branch never executed?
3. **Through which receiver does the code call the helper** — `this`, a collaborator field, or `new SomeHelper()`?
4. **Is the helper interceptable by Mockito** — visibility, `private`/`static`/`final`/mock maker?
5. **Do the verification arguments match** — same values, proper `equals`, right matchers?
6. **Is the helper worth checking at all**, or should it be replaced by an outcome assertion and dependency verification?

Question 6 fixes **test design**, not just the Mockito error message.

## 20. Practice Exercises

**Exercise A — Distinguish mock and spy:** Create `PriceCalculator` as in Section 3. Call `total(10_000L, 10)` on a real object, a regular mock, and a spy. Predict the unstubbed results and explain why they differ.

**Exercise B — Self-invocation:** Create `CheckoutService` from Section 4, spy it, and call `checkout(...)`. Write `verify(spy).calculateDiscount(10_000L, 10)`. What conditions must the method satisfy for the call to be recorded?

**Exercise C — Refactoring hazard:** Inline the discount formula into `checkout` while keeping the 9,000-cent output unchanged. Which tests should stay green and which will turn red? Point out which checks depend on implementation.

**Exercise D — `when` on a spy:** Spy an empty `ArrayList` and write `when(spyList.get(0)).thenReturn("A")`. What exception can it throw? Rewrite it with `doReturn` and explain when real methods run.

**Exercise E — Partial stubbing:** Use `doReturn(1_250L)` to replace `calculateDiscount(10_000L, 20)`. What is the result of `checkout`? Does this test verify the real discount algorithm?

**Exercise F — State copying:** Create `Counter original`, spy it, and increment the value on the spy. What are `original.current()` and `spy.current()`? If `Counter` contains a mutable `List`, why must reference-sharing risks be considered?

**Exercise G — Mocking limits:** List suitable approaches for `private normalize()`, `static IdFactory.next()`, a `final method`, and a collaborator interface. Do not change access modifiers just to make `verify` run.

**Exercise H — `CALLS_REAL_METHODS`:** Use `mock(PriceEngine.class, CALLS_REAL_METHODS)` for the class in Section 12. Why can `twice()` return 0 instead of 14? How can valid constructor state be preserved?

**Exercise I — Proxies and self-invocation:** A Spring service calls `this.saveWithTransaction()` inside `process()`. A Mockito spy observes a supported internal call. Can you conclude Spring `@Transactional` applied? What test level is needed to prove that?

**Exercise J — Redesigning tests:** A class has six internal helpers and three real dependencies: a pricing API, a repository, and a notifier. The team currently verifies every helper with a spy and `verifyNoMoreInteractions(spy)`. Propose tests focused on outcomes, data written to the repository, and outgoing notifications.

**Exercise K — Reading `delegatesTo` behavior:** With `mock(PriceCalculator.class, delegatesTo(real))`, where does `forwarding.total(...)` execute? Why should `verify(forwarding).calculateDiscount(...)` not be expected by default?

**Exercise L — `void` methods:** Spy `AuditCounter`. Compare calling real `record()` with using `doNothing().when(spy).record()` before the call. In what situations would you want to suppress real side effects?

### Answer Key Hints

| Exercise | Main point |
| --- | --- |
| A | Real/spy run the calculation yielding 9,000; unstubbed regular mock returns default `long` 0 |
| B | Call `checkout` on the spy itself; interceptable instance helper via virtual dispatch |
| C | Result/`ChargeRecorder` tests stay green; helper `verify` turns red once helper is no longer called |
| D | `IndexOutOfBoundsException` when stubbing with `when`; `doReturn("A").when(spyList).get(0)` avoids real `get(0)` during setup |
| E | 10,000 − 1,250 = 8,750; does not verify the real discount algorithm |
| F | `original` stays 0, `spy` becomes 1 in the `int` field example; nested mutable references may be shared |
| G | Private: test publicly; static: scoped `mockStatic` if needed; final: mock maker dependent; collaborator: verify interface mock |
| H | Mock does not necessarily run constructors/initializers, leaving default fields; use spy on initialized instance or DI |
| I | No; Mockito interception differs from Spring AOP proxies; requires transaction/proxy integration test |
| J | Move verification to dependency ports and assert outcomes; avoid locking non-contract getters/helpers/order |
| K | Delegate runs on `real`; self-calls can bypass forwarding mock and are not recorded like a spy |
| L | Real method increments counter; `doNothing` does not increment yet still records invocation for `verify` |

## 21. Checklist Before Deciding to Use a Spy

- [ ] I tried writing the test with a **real object and mocked collaborators** before choosing a spy.
- [ ] I know the exact **contract** of the test: outcome, state, or boundary side effect.
- [ ] I do not verify internal helpers merely because they can be recorded.
- [ ] I distinguish `spy(real)` from `mock(..., CALLS_REAL_METHODS)` and `delegatesTo(real)`.
- [ ] I understand spies run real methods by default and can cause side effects.
- [ ] When stubbing a spy, I use `doReturn`/`doThrow`/`doAnswer` if the real method must not run in Arrange.
- [ ] I do not assume `spy(real)` is a wrapper always sharing state with `original`.
- [ ] The test calls the exact **spy instance**, not confusing it with `original`.
- [ ] I know self-invocation is observed only when the call goes through a Mockito-interceptable mechanism.
- [ ] I do not try to verify `private` methods via standard Mockito APIs.
- [ ] I do not conflate `static`/`final`/constructors with ordinary virtual instance methods.
- [ ] When using Spring/AOP, I distinguish Mockito self-interception from proxy advice.
- [ ] I do not use partial stubs to claim real helper logic was tested.
- [ ] I avoid `verifyNoMoreInteractions(spy)` unless all interactions are genuinely constrained.
- [ ] I prefer extracting interfaces for real dependencies when helpers need repeated stubbing.
- [ ] Tests stay green after a valid refactor preserving outcomes and outbound data.
- [ ] I understand spies/mocks do not prove real databases, networks, transactions, or brokers.

### References

- [Mockito — `spy`, `doReturn`, `CALLS_REAL_METHODS`, and partial mocks API](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/Mockito.html)
- [Mockito — `AdditionalAnswers.delegatesTo`](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/AdditionalAnswers.html)
- [Mockito — `MockSettings` and mock makers](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/MockSettings.html)
- [Mockito — `ArgumentCaptor`](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/ArgumentCaptor.html)
- [JUnit Jupiter User Guide](https://docs.junit.org/current/user-guide/)
- [Spring Framework — AOP proxying mechanisms](https://docs.spring.io/spring-framework/reference/core/aop/proxying.html)

---

**Key takeaway:** A Mockito spy can record **internal calls through supported instance methods on the spy itself**, yet it is not a tracer for every line of Java code. `private`, `static`, constructors, delegate objects, and Spring proxies follow different mechanisms; `final` depends on the mock maker. Most importantly, **being able to verify does not mean you should verify**. Prioritize checking public outcomes and business-boundary interactions; use spies/partial mocks only for clear reasons, avoid unintended real method execution, and avoid locking tests to changeable helper structures.
