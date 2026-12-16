# Spies in Mockito and Their Relationship with Real Objects

> **Chapter:** Spies and Partial Mocks. **Module:** `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. This lesson explains how a `spy` behaves when placed alongside a real Java object, when real methods are executed, how to stub without accidentally triggering side effects, and why spying on the system under test itself can make tests fragile. The material is framed in the context of using test doubles, Mockito, stubbing, argument matchers, `verify`, and `ArgumentCaptor` to isolate dependencies.

## 1. What Is a Spy? The Most Important Answer

**A Mockito spy is a Mockito-controlled object whose unstubbed methods usually invoke the real implementation.** Unlike a regular mock, a spy can retain most of the real behavior and replace only selected methods when necessary.

Imagine a shipping fee calculator object:

```java
ShippingQuote quote = new ShippingQuote();
ShippingQuote spyQuote = Mockito.spy(quote);
```

If `spyQuote.quote(10_000)` is called without any stubbing, the real `ShippingQuote.quote` method will run. If `spyQuote.serviceFeeCents()` is stubbed, the `quote` method can still run for real while picking up a fake value for the service fee.

There are two points that **must not be misunderstood**:

1. **A spy is not a live proxy that always delegates every call to the exact original `quote` instance.** When passing an object into `Mockito.spy(realObject)`, Mockito creates a spied object based on the state of that object. Modifying the state of `realObject` later **does not automatically synchronize** with the spy, and vice versa.
2. **A spy is still a Mockito mock in the sense of the testing API.** Both `Mockito.mockingDetails(spy).isMock()` and `Mockito.mockingDetails(spy).isSpy()` can return `true`. What makes a spy special is its default behavior of **calling real methods**, not an essential nature of "not being a mock."

This does not mean Mockito always creates a deep copy of the entire object graph. If an instance has a field pointing to a mutable list or collaborator, some internal references may still point to that same object. Therefore, **do not rely on a spy to isolate state as a data-copying mechanism**.

## 2. Placing Spies in the Test Double Taxonomy

| Test double type | Unconfigured behavior | Common purpose | Risk to remember |
| --- | --- | --- | --- |
| **Mock (`mock(...)` or `@Mock`)** | Usually returns default values: `null`, `0`, `false`, or empty values depending on type/Mockito version | Simulate dependencies and verify interactions | Tests may only verify their own stubs without running collaborator logic |
| **Spy (`spy(...)` or `@Spy`)** | Usually calls real methods | Keep most of an object's real behavior, replace selected calls, observe interactions | Can run I/O, mutate state, or throw exceptions during stubbing |
| **Stub** | A way to provide predictable responses, either hand-written or with Mockito | Control data returned by dependencies | Overly broad or mismatched stubs can hide business logic bugs |
| **Fake** | A working but simplified implementation, such as an in-memory repository | Replace a real system while still storing/querying state | May differ from real database semantics; integration tests are still needed |
| **Real SUT** | Runs the code being tested | Protect algorithms and public contracts | If the SUT itself is replaced by a mock, the test no longer verifies the algorithm |

Example of the same method:

```java
ShippingQuote mockQuote = Mockito.mock(ShippingQuote.class);
ShippingQuote spyQuote = Mockito.spy(new ShippingQuote());

long fromMock = mockQuote.quote(10_000); // Usually 0L when not stubbed.
long fromSpy  = spyQuote.quote(10_000);  // Runs the real calculation.
```

**A spy can be used as a collaborator in a test for another service**, or used to demonstrate partial mocking of a class. However, for unit testing `ShippingQuote` itself, the strongest approach is usually to create **`new ShippingQuote()`** and assert the result, rather than creating a spy and verifying every internal call.

## 3. Java Example: Real Methods Run by Default on a Spy

Place the code below in `src/main/java/training/mockspy/ShippingQuote.java`. The example uses Java 17 or later, relies only on internal logic, and has no network or database access.

```java
package training.mockspy;

public class ShippingQuote {
    private int quoteCalls;

    public long quote(long subtotalCents) {
        if (subtotalCents < 0) {
            throw new IllegalArgumentException("subtotal must be nonnegative");
        }

        quoteCalls++;
        return Math.addExact(subtotalCents, serviceFeeCents());
    }

    public long serviceFeeCents() {
        return 2_500L;
    }

    public int quoteCalls() {
        return quoteCalls;
    }
}
```

This class has three observable behaviors:

- `quote(...)` validates the input, increments a counter, and computes the total.
- `serviceFeeCents()` returns a default service fee of 2,500 cents.
- `quoteCalls()` returns the number of times the real `quote` has run on the **instance being called**.

With `spy(new ShippingQuote())`, `quote` and `serviceFeeCents` still run as normal Java code when unstubbed. That very characteristic is what gives a spy the potential to cause side effects.

### 3.1. Unit Test Comparing a Mock and a Spy

Place the test in `src/test/java/training/mockspy/ShippingQuoteTest.java`:

```java
package training.mockspy;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.mockingDetails;
import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.verify;

class ShippingQuoteTest {

    @Test
    void mockThongThuongKhongChayPhepTinhKhiChuaStub() {
        ShippingQuote quote = mock(ShippingQuote.class);

        assertEquals(0L, quote.quote(10_000));
        verify(quote).quote(10_000);
    }

    @Test
    void spyChayPhepTinhThatKhiChuaStub() {
        ShippingQuote quote = spy(new ShippingQuote());

        assertEquals(12_500L, quote.quote(10_000));
        assertEquals(1, quote.quoteCalls());
        verify(quote).quote(10_000);

        assertTrue(mockingDetails(quote).isMock());
        assertTrue(mockingDetails(quote).isSpy());
    }
}
```

In the first test, `verify(quote).quote(10_000)` only verifies the invocation on the mock; it **does not prove that the `quote` algorithm was executed**. The second test shows that the spy actually runs the algorithm when unstubbed. Incrementing `quoteCalls` on the spy is an indication that state was changed by real code, rather than the default behavior of a regular mock.

The tests above are meant to **illustrate the difference between the mock and spy mechanisms**. In business tests, it is not necessary to verify `quoteCalls()` or `verify(quote).quote(...)`: if the requirement is simply to compute the right total, an assertion on the result with a real object is usually simpler.

## 4. A Spy Receives Initial State, Not Shared Life with the Original Instance

This is a very easy point to misread when encountering the phrase "spy a real object."

Place the class below in `src/main/java/training/mockspy/BalanceLedger.java`:

```java
package training.mockspy;

public class BalanceLedger {
    private int balance;

    public BalanceLedger(int initialBalance) {
        this.balance = initialBalance;
    }

    public void credit(int amount) {
        if (amount <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }
        balance += amount;
    }

    public int balance() {
        return balance;
    }
}
```

A test demonstrating the relationship between the original instance and the spy:

```java
package training.mockspy;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotSame;
import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.verify;

class BalanceLedgerTest {

    @Test
    void spyKhongDongBoBienPrimitiveVoiObjectGoc() {
        BalanceLedger original = new BalanceLedger(100);
        BalanceLedger spied = spy(original);

        assertNotSame(original, spied);
        assertEquals(100, spied.balance());

        original.credit(50);
        assertEquals(150, original.balance());
        assertEquals(100, spied.balance());

        spied.credit(25);
        assertEquals(125, spied.balance());
        assertEquals(150, original.balance());

        verify(spied).credit(25);
    }
}
```

Here, the two `balance` values belong to **two different instances**. A Mockito spy is not a "window" reading from or writing directly to the same `balance` field of `original`.

**Limitation of the example:** the `balance` field is a primitive `int`, making the independence easy to see. If `BalanceLedger` held a reference to a mutable `List`, creating a spy would not guarantee deep cloning of that list. A test that needs to isolate mutable references must supply its own state or structure the object appropriately, rather than inferring from this experiment that all state is copied independently.

**Advice:** Once a test creates a spy to operate on, use that **spy object itself** in assertions and verifications. Do not perform operations on `original` and expect `verify(spied)` to observe those calls.

## 5. The Most Important Syntax: `doReturn(...).when(spy)` Instead of `when(spy.method())`

Because a spy calls real methods by default, the familiar stubbing syntax can carry risk:

```java
// When Java evaluates the argument to when(...),
// the call spy.serviceFeeCents() may actually execute.
when(spyQuote.serviceFeeCents()).thenReturn(0L);
```

In the case where `serviceFeeCents()` only returns a constant, the real call might not cause an obvious problem. But if the real method reads a file, makes an HTTP call, increments a counter, or throws an exception, **the side effect has already happened right in the Arrange step**.

The safer form of stubbing to avoid calling the real method while declaring the stub:

```java
import static org.mockito.Mockito.doReturn;

// Does not call the real serviceFeeCents() during setup.
doReturn(0L).when(spyQuote).serviceFeeCents();
```

After stubbing, when code invokes `serviceFeeCents()` on the spy with matching arguments, Mockito returns `0L` instead of executing that method's body. Other unstubbed methods still use real code by default.

### 5.1. Partial Stubbing Test with `ShippingQuote`

Place the additional test in a class in the same package, or add the method to `ShippingQuoteTest` from Section 3:

```java
@Test
void chiThayPhiDichVuConQuoteVanChayThat() {
    ShippingQuote spyQuote = spy(new ShippingQuote());

    doReturn(0L).when(spyQuote).serviceFeeCents();
    long actual = spyQuote.quote(10_000);

    assertEquals(10_000L, actual);
    assertEquals(1, spyQuote.quoteCalls());

    verify(spyQuote).serviceFeeCents();
}
```

To compile the snippet when placed inside `ShippingQuoteTest`, add the static import `org.mockito.Mockito.doReturn` along with the existing imports. `MockitoExtension` is not needed when using `spy(...)` directly.

**Explanation:** `quote` still runs on the spy; when it reaches the `serviceFeeCents` call, Mockito uses the stub to return a fee of 0. That is "partial mocking": replacing the behavior of part of an object while keeping the rest running for real.

**Design limitation:** If this were a production test for `ShippingQuote`'s own algorithm, stubbing an internal method of the SUT could hide bugs and couple the test to how `quote` is written. Use the example to understand the tool, but for new code consider extracting the fee provider into an explicit dependency instead of partial mocking the SUT.

## 6. Practical Pitfall: Real Calls Throwing Exceptions During Stub Setup

Consider a legacy collaborator like this:

```java
package training.mockspy;

public class RemoteRateDirectory {
    public String loadRate(String sku) {
        throw new IllegalStateException("External rate service not available");
    }

    public String describe(String sku) {
        return "rate=" + loadRate(sku);
    }
}
```

When using a spy, the syntax `when(spy.loadRate(...)).thenReturn(...)` does not merely "record a plan"; Java must **execute the expression `spy.loadRate(...)`** before passing the result to `when`.

Illustrative test example:

```java
package training.mockspy;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.when;

class RemoteRateDirectoryTest {

    @Test
    void whenTrenSpyCoTheGoiHamThatNgayLucStub() {
        RemoteRateDirectory rates = spy(new RemoteRateDirectory());

        assertThrows(IllegalStateException.class, () ->
                when(rates.loadRate("SKU-1")).thenReturn("LOW")
        );
    }

    @Test
    void doReturnKhongGoiRateThatKhiThietLap() {
        RemoteRateDirectory rates = spy(new RemoteRateDirectory());

        doReturn("LOW").when(rates).loadRate("SKU-1");

        // describe() runs for real, loadRate() receives stubbed data.
        assertEquals("rate=LOW", rates.describe("SKU-1"));
    }
}
```

These two tests are **diagnostic** scenarios, not an encouragement to write tests where real methods throw gratuitously. In a real project, avoid spying on a network adapter if an interface mock can simulate `loadRate` while letting the SUT run real code.

### 6.1. When Is `doReturn` Appropriate?

- The spy has a real method that accesses expensive resources or easily causes side effects.
- The real method throws an exception with the data used in the Arrange step.
- You intentionally partial mock a legacy collaborator to test another behavior.
- There are multiple dependency layers and the test cannot be refactored immediately; use it as a clearly scoped bridge.

Although useful, `doReturn(...)` does not legitimize every form of partial mocking. Ask why the test needs to replace a method on a real object: should that varying part be turned into an injected dependency?

## 7. Common `do`-Style Variants Used with Spies

In Mockito, the `doReturn`, `doThrow`, `doAnswer`, `doNothing`, and `doCallRealMethod` API family helps prevent cases where a developer accidentally executes a real method while setting up stubbing.

| API | Meaning | Typical scenario |
| --- | --- | --- |
| `doReturn(value).when(spy).method(args)` | Returns the specified value without calling the real method during setup | Intercepting a value-returning method on a spy. |
| `doThrow(exception).when(spy).voidMethod(args)` | Throws an exception when a matching call occurs | Simulating a failure in a void operation. |
| `doNothing().when(spy).voidMethod(args)` | Does not execute the void method body when a matching call occurs | Avoiding file writes or notification sends from a spy. |
| `doAnswer(answer).when(spy).method(args)` | Customizes the result based on the invocation when called | Creating response scenarios that inspect arguments or vary by call count. |
| `doCallRealMethod().when(mockOrSpy).method(args)` | Configures a call to execute the real method | Only when the underlying object is properly initialized and there is a clear reason. |

### 7.1. `doThrow` for `void` Methods

Using `BalanceLedger` from Section 4:

```java
BalanceLedger ledger = spy(new BalanceLedger(100));

doThrow(new IllegalStateException("ledger unavailable"))
        .when(ledger).credit(50);

assertThrows(IllegalStateException.class, () -> ledger.credit(50));
assertEquals(100, ledger.balance());
```

This is a syntax example assuming the test imports `doThrow` and JUnit assertions. `credit` is a `void` method; `when(ledger.credit(50))` does not compile because the expression returns `void`.

### 7.2. `doNothing` When Suppressing Side Effects of `void` Methods

```java
BalanceLedger ledger = spy(new BalanceLedger(100));

doNothing().when(ledger).credit(50);
ledger.credit(50);

// The body of credit() does not run; the balance stays unchanged.
assertEquals(100, ledger.balance());
verify(ledger).credit(50);
```

**Do not use `doNothing` to hide the interaction under test.** With a real `BalanceLedger`, testing the balance-addition algorithm requires letting `credit` run. Suppress an operation only when the test targets a different behavior, and if you have to do this frequently, evaluate the design to extract a dependency.

### 7.3. `doAnswer` for Dynamic Response Cases

Suppose `RemoteRateDirectory.loadRate(String)` is a method returning `String`. Responses can be produced based on SKU:

```java
RemoteRateDirectory rates = spy(new RemoteRateDirectory());

doAnswer(invocation -> {
    String sku = invocation.getArgument(0, String.class);
    return sku.startsWith("VIP-") ? "LOW" : "NORMAL";
}).when(rates).loadRate(anyString());

assertEquals("rate=LOW", rates.describe("VIP-7"));
assertEquals("rate=NORMAL", rates.describe("SKU-8"));
```

This snippet requires importing `doAnswer` and `anyString`. Since this is Mockito stubbing, the `anyString()` argument is used only in a Mockito context; it is not real data passed into the SUT.

If fixed responses are needed for one or two cases, `doReturn` with specific arguments is usually easier to read than `doAnswer`.

## 8. Using `@Spy` in JUnit Jupiter and Differences from `@Mock` and `@InjectMocks`

Instead of calling `spy(new ...)` directly, Mockito supports the `@Spy` annotation to prepare spies according to the test lifecycle.

```java
package training.mockspy;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Spy;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.doReturn;

@ExtendWith(MockitoExtension.class)
class ShippingQuoteAnnotationTest {

    @Spy
    ShippingQuote quote = new ShippingQuote();

    @Test
    void spyDuocKhoiTaoVaStubMotPhan() {
        doReturn(500L).when(quote).serviceFeeCents();

        assertEquals(10_500L, quote.quote(10_000));
    }
}
```

In JUnit Jupiter, `MockitoExtension` initializes and manages annotated fields. Using `@Spy ShippingQuote quote = new ShippingQuote()` lets readers clearly see the initial object and the spy configuration. Depending on the class and Mockito version, `@Spy` on an uninitialized field may require a suitable constructor; **explicitly initializing the instance** is usually clearer when the class has constructors requiring parameters.

**Accurately distinguish the three annotations:**

- `@Mock Dependency dep`: creates a mock; does not run the real logic of `Dependency` by default.
- `@Spy Dependency dep = new Dependency()`: creates a spy from an already-initialized object; unstubbed methods run for real by default.
- `@InjectMocks Service sut`: Mockito attempts to create/assemble a **real SUT** and inject the existing mocks/spies into it. `@InjectMocks` does not automatically turn `sut` into a spy or mock.

`@Spy` can be used for a collaborator passed into the SUT via its constructor, but when the goal is simply to control responses from a dependency, `@Mock` is usually safer and clearer.

### 8.1. Is `@InjectMocks` Required to Create a Spy?

**No.** `@Spy` and `Mockito.spy(instance)` each create a valid spy for an eligible object. `@InjectMocks` only serves to assemble collaborators into the annotated target object.

A clear approach without `@InjectMocks`:

```java
@Mock
PaymentGateway gateway;

@Spy
ShippingQuote quote = new ShippingQuote();

@Test
void testService() {
    PaymentService sut = new PaymentService(gateway, quote);
    // Stub gateway, invoke real SUT, assert results...
}
```

This is **wiring illustration code**, assuming `PaymentService(PaymentGateway, ShippingQuote)` exists in the project. There is no need to treat this example itself as a standalone compilable file when those other two types are not defined.

## 9. Critical Boundary: Spying on the SUT Itself vs. Spying on a Collaborator

Spying on **the SUT itself** is sometimes called *partial mocking*. This approach is reasonable when dealing with legacy code that is hard to modify and one method needs temporary isolation. However, tests easily fall into two wrong patterns:

1. **Tests that only confirm the spy was stubbed correctly:** using `doReturn(expected).when(sutSpy).calculate(...)` followed by `assertEquals(expected, sutSpy.calculate(...))`. The `calculate` algorithm never ran, so the test verifies no real behavior.
2. **Tests that nail down internal call chains:** stubbing private/helper methods on purpose, verifying each internal step, and then failing on a valid refactor even though the output is right.

### Example to Avoid in Business Unit Tests

```java
ShippingQuote sut = spy(new ShippingQuote());

// Replaced the very method being tested!
doReturn(10_000L).when(sut).quote(10_000L);

assertEquals(10_000L, sut.quote(10_000L)); // Low-value test.
```

This test primarily asserts that the mock returns the exact value the test itself configured. For `ShippingQuote`'s fee-addition algorithm, a better test is:

```java
ShippingQuote sut = new ShippingQuote();

assertEquals(12_500L, sut.quote(10_000L));
```

If `ShippingQuote` needs pricing data retrieved from an external system, a better design is usually to accept an interface such as `FeeProvider` via constructor. Then stub/mock `FeeProvider`, while the real `ShippingQuote` performs the calculation under test.

### When Spying on a Collaborator May Make Sense

- A real collaborator is a simple in-memory object with substantial behavior you want to keep intact, needing only one clear branch replaced.
- You are writing characterization tests for legacy code and cannot extract all I/O yet.
- You need to observe an interaction on an object that still runs most of its real logic, and the verification carries specific business value.

Even in these situations, ask yourself: **Would a hand-written fake be easier to understand and more stable than a spy?** For an in-memory repository, a fake is often more convenient if the test needs repeated save/find operations.

## 10. Verification, Matchers, and `ArgumentCaptor` with Spies

A spy is still a Mockito object that can receive verification:

```java
ShippingQuote quote = spy(new ShippingQuote());
quote.quote(20_000);

verify(quote).quote(20_000);
verify(quote).serviceFeeCents();
```

The snippet above illustrates Mockito recording invocations; both `verify` calls can be valid because the real `quote` calls `serviceFeeCents` through the spy. However, **verifying internal methods** couples the test to the implementation. If the requirement is only that the total equals 22,500 cents, `assertEquals(22_500L, quote.quote(20_000))` or a real object is sufficient.

### 10.1. Matchers Still Follow the General Rules

Example where `RemoteRateDirectory` accepts an SKU:

```java
doReturn("NORMAL").when(rates).loadRate(anyString());
verify(rates).loadRate("SKU-8");
```

In the snippet, `rates` is an already-initialized spy and `describe("SKU-8")` has been called. With multiple parameters, if one argument uses a matcher (`anyString()`, `eq(...)`, etc.), **every parameter in that same Mockito call must use a matcher**. Do not use `anyString()` to mask a bug if the specific SKU itself needs to be verified.

### 10.2. Using `ArgumentCaptor` When a Collaborator's Argument Is the Outcome to Protect

Suppose the SUT creates an `AuditEvent` and passes it to `AuditSink`. We want to protect the event contents, not the internal call steps.

```java
ArgumentCaptor<AuditEvent> captor =
        ArgumentCaptor.forClass(AuditEvent.class);

verify(auditSink).write(captor.capture());

AuditEvent event = captor.getValue();
assertEquals("PAID", event.type());
```

This snippet is an **API example**, assuming `AuditEvent` and `AuditSink` are defined in the project and `auditSink` is a mock/spy collaborator that received an invocation. `verify(auditSink).write(expected)` can be used instead of a captor if the object has an appropriate `equals` implementation. A spy is not needed to use `ArgumentCaptor`; a regular mock collaborator also captures arguments.

### 10.3. Verify Enough to Protect the Contract, No More

Verify interactions that truly matter, for example:

- Do not send an email if payment fails.
- Save only one receipt with the correct transaction ID.
- Do not call a fee-incurring API when the input is invalid.

Do not put `verifyNoMoreInteractions(spy)` at the end of every test. When a spy runs real code, it may invoke multiple internal methods, and policing every invocation makes tests especially brittle under refactoring.

## 11. State, Constructors, Side Effects, and Practical Limitations

### 11.1. State Can Mutate Because of Real Methods

A spy does not protect you from `save()` writing a file, `send()` sending an email, or `charge()` executing a real payment. If the spy is an external adapter, **even calling a method during the Arrange step** can trigger side effects.

Ways to prevent this:

- Prefer mocking interfaces at HTTP/database/payment boundaries.
- If a spy is still needed, use it only on objects with test-safe state, or stub dangerous calls using `do`-style **before** using it.
- Do not call `when(spy.unsafeMethod()).thenReturn(...)` out of habit.
- Separate pure processing from I/O whenever possible.

### 11.2. A Spy Is Neither a Deep Clone Nor a Delegation to the Original Instance

As in the `BalanceLedger` example, primitive field state on the spy and the original object do not stay synchronized automatically. However, internal references may share mutable objects. Do not assume every change on one side is either isolated or synchronized; design tests to use a single explicit object and avoid sharing mutable state across tests.

### 11.3. `final`, `private`, `static` Methods and the Mockito Runtime

The ability to spy/stub/verify `final` classes or methods depends on the Mockito version, mock maker, JDK, and instrumentation configuration. In modern Mockito using the inline mock maker, many `final` cases are supported, though **not automatically across every runtime**. Private methods are not direct Mockito stubbing/verification APIs for checking internal logic; static mocking belongs to a different mechanism and must have its scope managed separately.

If you encounter Byte Buddy or mock maker errors when creating a spy, it may be an environment configuration issue rather than a behavioral difference between spy and mock. Do not redesign everything just to dodge a configuration error, yet do not rely too heavily on mocking `final`/`static` just because it is possible.

### 11.4. Partial Mocking Does Not Replace Adapter Contract Testing

A test that uses a spy and stubs a network call does not prove the real adapter accesses the service properly. To know whether a REST client, SQL query, authentication, or serialization works correctly, appropriate integration/contract tests are needed. Unit tests with spies only protect behavior along the executed paths and with the stubbed data.

## 12. Common Errors and How to Diagnose Them

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Test calls HTTP/database right inside `when(spy.method())` | The real method is evaluated by Java during setup | Use `doReturn(...).when(spy).method()` or replace the collaborator with a mock. |
| `NullPointerException` when spy calls a real method | The real instance has uninitialized dependencies/state | Construct a valid object; do not expect Mockito to supply all dependencies. |
| Changing original object state does not change spy | `spy(original)` is not live delegation | Invoke operations and assert on the spy itself, or use a real object when a spy is unnecessary. |
| Changes on an inner referenced object appear in both | Reference fields may still share a mutable object | Provide separate dependencies/state; do not assume spy deep clones. |
| `verify(spy).method()` reports no call | The test called the method on the original object or another instance | Check which instance the SUT actually uses and where the call happens. |
| `UnnecessaryStubbingException` | A method was stubbed that the test did not use | Remove the unused stub or move the setup to the test that needs it. |
| Test passes after stubbing the very method under test | The real algorithm was replaced | Remove the stub on the SUT and assert the output of real code. |
| `NotAMockException` when verifying a regular object | The object was created with `new`, not a spy/mock | Verify the proper mock collaborator or use assertions on the real object. |
| Test fails after refactoring even though output is right | Spy internal verifications are too tight | Keep contract outputs and side effects; drop checks on unimportant calls. |
| Error with `final` class/method | Mock maker/JDK does not support that scenario | Check Mockito version, Byte Buddy, agent, and runtime. |
| `void` method still runs for real when unstubbed | Spies call real methods by default | Intentionally use `doNothing`/`doThrow` or a mock instead of a spy. |

**Diagnostic order:** examine which instance the test created the spy from, which real methods might run during Arrange, which object the SUT is using, and which calls need stubbing. Only then look into matchers, strict stubbing, or the mock maker.

## 13. When to Choose a Spy? A Short Decision Tree

```text
Need to test the behavior of a class?
  |
  +-- Is this class the SUT and can the algorithm run safely?
  |       -> Use a real object; assert the output.
  |
  +-- Is it an external dependency (HTTP, DB, email, payment)?
  |       -> Prefer mocking an interface or using a suitable fake/stub.
  |
  +-- Is there a real collaborator whose behavior should mostly stay intact,
  |   with only one specific behavior needing replacement for a scenario?
  |       -> Consider a spy and do-style stubbing.
  |
  +-- Do you have to stub many internal methods of the SUT itself?
          -> Revisit the design; extract a dependency, factory, or adapter.
```

**Two questions before deciding:**

1. If I remove the spy and use a real object or a simple fake, is the test clearer?
2. If I refactor the SUT while keeping its contract, will this test still pass?

If the answers indicate that a spy makes the test more complex and coupled to the implementation, choose a less intrusive solution.

## 14. Self-Check Practice Exercises

### Exercise A — Distinguish Mock and Spy

Using `ShippingQuote` from Section 3, create `mock(ShippingQuote.class)` and `spy(new ShippingQuote())`. Without stubbing anything, call `quote(10_000)` on each. Predict the return values and explain why only the spy runs real code. Use `mockingDetails(...).isMock()` and `isSpy()` to verify the object types.

### Exercise B — Observe the Difference Between the Original Object and the Spy

Create `BalanceLedger original = new BalanceLedger(100)`, `BalanceLedger spied = spy(original)`. Call `original.credit(50)` then `spied.credit(25)`. Predict both balances. Explain why a spy cannot be treated as a live proxy of the original object and when a mutable reference might still cause state to be shared.

### Exercise C — Fix Dangerous Stubbing

Using `RemoteRateDirectory`, write a test for `describe("SKU-1")` returning `"rate=LOW"` without letting the real `loadRate` method throw an exception during setup. Compare `when(spy.loadRate(...)).thenReturn(...)` and `doReturn(...).when(spy).loadRate(...)`.

### Exercise D — Use `doThrow`/`doNothing` for `void` Methods

Create a spy of `BalanceLedger`. Stub `credit(50)` with `doNothing` and verify the balance does not change. Then write a **separate** test using `doThrow` to simulate an error. Explain why a test of the balance-addition algorithm should not stub `credit` itself.

### Exercise E — Spot a Fragile Test Caused by Partial Mocking

Given the snippet:

```java
ShippingQuote sut = spy(new ShippingQuote());
doReturn(0L).when(sut).serviceFeeCents();
assertEquals(10_000L, sut.quote(10_000));
verify(sut).serviceFeeCents();
```

Propose a version **without a spy** assuming the service fee can be provided via a `FeeProvider` interface. Describe how the test should stub `FeeProvider`, instantiate a real `ShippingQuote`, and assert the total amount. Only verify the fee provider call if that is a meaningful requirement.

### Checklist Before Using `@Spy` / `spy(...)`

- [ ] I understand a spy is still a Mockito mock, but defaults to **calling real methods** when unstubbed.
- [ ] I do not assume `spy(original)` is live delegation that synchronizes state with `original`.
- [ ] I do not expect a deep copy of the entire mutable graph.
- [ ] I identify which real methods could cause I/O or side effects during Arrange/Act.
- [ ] When safely stubbing a spy, I prefer `doReturn`/`doThrow`/`doNothing` as appropriate.
- [ ] I do not stub the very method whose algorithm the test is trying to verify.
- [ ] I use `@Spy` with `MockitoExtension` when I want annotations initialized by the JUnit lifecycle.
- [ ] I clearly distinguish `@Spy`, `@Mock`, and `@InjectMocks`.
- [ ] I verify important behavior rather than counting every internal call on the spy.
- [ ] I choose mocks, fakes, or constructor injection when they keep tests simpler and less coupled to implementation.

**Conclusion:** A spy in Mockito is a **mock whose default behavior is to call real methods**, not a reference that always delegates directly to the original instance. This makes spies useful for certain partial mocking problems, while also bringing side effects and the risk of stubbing running real code. Use `doReturn(...).when(spy)` when you need to block real calls during setup, keep the SUT running the logic under test, and limit verification to contract-level interactions so tests remain resilient to refactoring.
