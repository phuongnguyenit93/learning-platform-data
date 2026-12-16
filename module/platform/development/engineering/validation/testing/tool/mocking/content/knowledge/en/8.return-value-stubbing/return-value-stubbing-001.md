# The `when–thenReturn` Syntax and Its Scope

When a Java unit test needs to decide what a collaborator should return, Mockito provides the familiar syntax:

~~~java
when(mock.method(arguments)).thenReturn(value);
~~~

This line **configures the return behavior for a specific call on a mock**, so that the unit under test (*system under test* — SUT) runs through the desired scenario. It does not execute the SUT's business logic itself, does not verify that the mock was called, and does not replace tests for real HTTP or database adapters.

In the **Return Value Stubbing** chapter, we will learn how `when(...).thenReturn(...)` works, how data types and arguments are matched, when to stub and when not to, as well as cases where a different API must be chosen. The examples use Java 17+, JUnit Jupiter, and Mockito, focusing on readable unit tests that are resilient to refactoring.

## 1. Stubbing in the Arrange – Act – Assert Structure

Place `when(...).thenReturn(...)` in the **Arrange** section: prepare the conditions the SUT will encounter. Next, **Act** invokes the real SUT method; **Assert** checks the result or business effect.

~~~mermaid
flowchart LR
    A["Arrange<br/>mock, when(...).thenReturn(...)"] --> B["Act<br/>call method on the real SUT"]
    B --> C["SUT calls mock<br/>matching method + arguments"]
    C --> D["Mockito returns the stubbed value"]
    D --> E["Assert<br/>result or required interaction"]
~~~

Short example:

~~~java
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

StockGateway stock = mock(StockGateway.class);
when(stock.available("SKU-42")).thenReturn(8);

int quantity = stock.available("SKU-42"); // 8
~~~

Here:

- `mock(StockGateway.class)` creates a test double for the inventory gateway.
- `when(stock.available("SKU-42"))` describes the **intercepted call**. On an ordinary mock, it does not access real inventory.
- `thenReturn(8)` specifies the value Mockito returns when the matching call occurs.
- `quantity == 8` only shows that the mock has been configured; **business proof** must come from calling the real service and checking the service's result.

According to test double taxonomy, when using only `thenReturn` to supply a canned answer, a Mockito `@Mock` object is playing the role of a **stub**.

## 2. Complete Example: Stubbing Two Direct Dependencies of a Service

Suppose the system calculates a price quote by retrieving the available stock quantity and unit price. We want to test the "in stock" and "out of stock" branches without calling the inventory API or pricing database.

~~~java
// Illustrative types in the same package; each public top-level
// type in a real project should reside in its own Java file.
import java.math.BigDecimal;
import java.util.Objects;

interface StockGateway {
    int available(String sku);
}

interface PriceGateway {
    BigDecimal unitPrice(String sku);
}

enum QuoteStatus {
    AVAILABLE,
    OUT_OF_STOCK
}

record Quote(QuoteStatus status, BigDecimal total) {}

final class QuoteService {
    private final StockGateway stock;
    private final PriceGateway prices;

    QuoteService(StockGateway stock, PriceGateway prices) {
        this.stock = Objects.requireNonNull(stock);
        this.prices = Objects.requireNonNull(prices);
    }

    Quote quote(String sku, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
        if (stock.available(sku) < quantity) {
            return new Quote(QuoteStatus.OUT_OF_STOCK, BigDecimal.ZERO);
        }
        BigDecimal total = prices.unitPrice(sku)
            .multiply(BigDecimal.valueOf(quantity));
        return new Quote(QuoteStatus.AVAILABLE, total);
    }
}
~~~

The real service only uses the two interfaces `StockGateway` and `PriceGateway`. Mocking at this **direct boundary** keeps the unit test from having to initialize an HTTP client or real repository.

### Unit Test with JUnit Jupiter and MockitoExtension

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class QuoteServiceTest {
    @Mock StockGateway stock;
    @Mock PriceGateway prices;

    private QuoteService service;

    @BeforeEach
    void setUp() {
        service = new QuoteService(stock, prices);
    }

    @Test
    void duHangThiNhanDuocTongGia() {
        // Arrange: mock returns the expected values for the SKU under test.
        when(stock.available("SKU-42")).thenReturn(8);
        when(prices.unitPrice("SKU-42"))
            .thenReturn(new BigDecimal("125000"));

        // Act: call the real service logic.
        Quote actual = service.quote("SKU-42", 2);

        // Assert: compare the public output.
        assertEquals(
            new Quote(QuoteStatus.AVAILABLE, new BigDecimal("250000")),
            actual
        );
    }

    @Test
    void hetHangThiKhongCanLayDonGia() {
        when(stock.available("SKU-42")).thenReturn(1);

        Quote actual = service.quote("SKU-42", 2);

        assertEquals(
            new Quote(QuoteStatus.OUT_OF_STOCK, BigDecimal.ZERO),
            actual
        );
        verifyNoInteractions(prices);
    }

    @Test
    void soLuongKhongHopLeBiChanTruocKhiGoiCongTacVien() {
        assertThrows(
            IllegalArgumentException.class,
            () -> service.quote("SKU-42", 0)
        );
        verifyNoInteractions(stock, prices);
    }
}
~~~

In the first test, the two stubs describe a concrete system state: 8 items available, unit price 125,000; therefore, a quote for 2 items must be 250,000. The core verification is the call `service.quote(...)` and `assertEquals(...)`.

In the second test, `prices.unitPrice(...)` is not configured because **the out-of-stock branch must not call the price gateway**; `verifyNoInteractions(prices)` protects that rule. In the third test, nothing is stubbed because an invalid quantity must be rejected before any external calls. `MockitoExtension` normally checks for unnecessary stubbing; configuring only the responses that the scenario actually uses helps avoid `UnnecessaryStubbingException`.

## 3. Anatomy of `when(mock.method(args)).thenReturn(value)`

~~~java
when(stock.available("SKU-42")).thenReturn(8);
~~~

| Component | Meaning | Consequence |
| --- | --- | --- |
| `stock` | The Mockito mock object used by the SUT. | The stub belongs to this exact **mock instance**, and does not apply to another mock even of the same type. |
| `available(...)` | Method with a return value. | `thenReturn` only fits methods that **do not return `void`**. |
| `"SKU-42"` | Argument specifying the call to match. | `available("SKU-99")` does not automatically receive the same stubbed value. |
| `when(...)` | Marks the mock call for configuration. | Not used to prove that the SUT ran. |
| `thenReturn(8)` | Value returned when the call matches. | The value's type must be compatible with the return type, here `int`. |

The syntax only takes effect when the configured call occurs on the **right mock** and matches **method + arguments**. Using a different variable name or creating a new mock does not automatically copy stubbing.

### Return Types Must Match

For a method returning a primitive type, pass a corresponding value:

~~~java
when(stock.available("SKU-42")).thenReturn(8); // int
~~~

For a reference type, pass an object of the right type:

~~~java
when(prices.unitPrice("SKU-42"))
    .thenReturn(new BigDecimal("125000")); // BigDecimal
~~~

Mockito uses the generic type of `OngoingStubbing<T>` and runtime checks to guard compatibility. For instance, `thenReturn("eight")` does not match a method returning `int` and is normally rejected by the compiler.

For `BigDecimal`, prefer the string constructor (for example `new BigDecimal("0.10")`) to avoid binary floating-point representation errors of `double` when constructing decimal numbers.

### `thenReturn(null)` and Absent Results

For a method returning a reference type whose contract allows `null`, you can stub `null`:

~~~java
interface CustomerLookup {
    Customer findById(String id);
}

record Customer(String id) {}

CustomerLookup customers = org.mockito.Mockito.mock(
    CustomerLookup.class
);
when(customers.findById("missing")).thenReturn(null);
~~~

However, if the API uses `Optional<Customer>`, return `Optional.empty()`; do not turn `Optional` into `null`:

~~~java
interface OptionalCustomerLookup {
    java.util.Optional<Customer> findById(String id);
}

OptionalCustomerLookup customers = org.mockito.Mockito.mock(
    OptionalCustomerLookup.class
);
when(customers.findById("missing"))
    .thenReturn(java.util.Optional.empty());
~~~

For a method returning `int` or `boolean`, `null` is not a valid primitive value. For asynchronous results like `CompletableFuture<Quote>`, the mock's return value must be an appropriate **future object**, such as `CompletableFuture.completedFuture(quote)`, rather than a bare `Quote`.

## 4. Scope of a Stub: Mock, Method, and Arguments

Consider the following three calls:

~~~java
StockGateway stockA = org.mockito.Mockito.mock(StockGateway.class);
StockGateway stockB = org.mockito.Mockito.mock(StockGateway.class);

when(stockA.available("SKU-A")).thenReturn(5);

int first  = stockA.available("SKU-A"); // 5: matches stub
int second = stockA.available("SKU-B"); // 0: default value for int
int third  = stockB.available("SKU-A"); // 0: different mock
~~~

Both `second` and `third` return `0` according to Mockito's usual default answer for unstubbed `int`. That result must not be treated as real inventory and **does not prove** the service took the right business branch. When the default result happens to coincide with the test scenario, consider stubbing explicitly so the intent is clear.

### Matching Arguments by Value

Mockito normally uses `equals(...)` equivalence matching for arguments passed directly. Thus:

~~~java
when(stockA.available("SKU-A")).thenReturn(5);
~~~

only stubs calls corresponding to the SKU with value `"SKU-A"`.

For a domain object, default matching depends on that object's `equals`; a `record` is often helpful because it implements `equals` by data components. For types that do not define value-based `equals`, do not assume two different instances with identical data will be considered a match.

### Widening Scope with Argument Matchers

If a test needs one response for all **non-null** SKUs:

~~~java
import static org.mockito.ArgumentMatchers.anyString;

when(stockA.available(anyString())).thenReturn(5);
~~~

`anyString()` is Mockito's matcher for a non-null `String` parameter. If a scenario needs to handle `null`, express it with an appropriate matcher such as `isNull()` or `nullable(String.class)`, while also considering whether the API permits a null SKU.

When a method has multiple parameters and **one parameter uses a matcher**, every parameter in that same Mockito call must use a matcher:

~~~java
interface ReservationPort {
    boolean reserve(String sku, int quantity);
}

ReservationPort reservation = org.mockito.Mockito.mock(
    ReservationPort.class
);

// CORRECT: both parameters use matchers.
when(reservation.reserve(
    org.mockito.ArgumentMatchers.eq("SKU-A"),
    org.mockito.ArgumentMatchers.anyInt()
)).thenReturn(true);
~~~

The following example is **intentionally wrong**:

~~~java
// Wrong: mixing a matcher with a literal value in the same call.
// when(reservation.reserve(anyString(), 2)).thenReturn(true);
~~~

To express an exact SKU and a quantity, use `eq("SKU-A")` and `eq(2)`, or use two literal arguments if no matchers are needed.

**Rule:** A matcher is a tool for specifying which calls receive a stubbed value; it does not automatically verify that the SUT called the collaborator. Verification comes from assertions or `verify(...)` when the interaction belongs to the contract.

## 5. Multiple Results Across Consecutive Calls to One Method

Mockito lets you return values in sequence:

~~~java
interface JobGateway {
    String status(String jobId);
}

JobGateway jobs = org.mockito.Mockito.mock(JobGateway.class);

when(jobs.status("job-7"))
    .thenReturn("QUEUED", "RUNNING", "DONE");

System.out.println(jobs.status("job-7")); // QUEUED
System.out.println(jobs.status("job-7")); // RUNNING
System.out.println(jobs.status("job-7")); // DONE
System.out.println(jobs.status("job-7")); // DONE
~~~

If you configure `thenReturn(v1, v2, v3)`, calls **matching the same stub** receive `v1`, `v2`, `v3` in order; once the values are exhausted, Mockito continues returning **the last value**. This behavior is useful when a unit test genuinely verifies an ordered polling/retry mechanism.

However, do not use a long chain of return values merely to simulate many unrequired internal steps. If refactoring changes the call count while business behavior remains correct, a test tied to the stubbing sequence may break. For complex stateful scenarios, a simple **fake** or `thenAnswer(...)` may express the rule more clearly.

### Overlapping Configurations

If two stubs for the same method have overlapping argument ranges, the stub declared later usually takes precedence when matching. For example:

~~~java
when(stockA.available(anyString())).thenReturn(10);
when(stockA.available("SKU-A")).thenReturn(3);
~~~

Calling `stockA.available("SKU-A")` will receive `3` in a typical setup; `stockA.available("SKU-B")` receives `10`. Broad stubs overridden by narrow ones can hurt readability and create unused stubbing under strictness. Prefer scenarios with **fewer stubs and clear conditions** rather than relying on layered precedence.

## 6. How Far Does `when–thenReturn` Reach?

This syntax is best suited for **methods with a return value on a Mockito mock or spy** when the test needs to control the collaborator's output.

| Situation | Use `when(...).thenReturn(...)` directly? | Appropriate approach |
| --- | --- | --- |
| Method returning `boolean`, `int`, `String`, `BigDecimal` | **Yes** | Return the proper value per contract. |
| Method returning `Optional<T>` | **Yes** | Return `Optional.of(...)` or `Optional.empty()`. |
| Method returning `CompletableFuture<T>` | **Yes** | Return an appropriate future, not `T` directly. |
| Method returning `void` | **No** | Use `doNothing()`, `doThrow(...)`, `doAnswer(...)` when needed; `verify(...)` to check interaction. |
| Want the collaborator to throw an exception | `thenReturn` does not express errors | Use `thenThrow(...)` or the appropriate `doThrow(...)` variants. |
| Spy needing to stub a method without running real code during setup | **Should not use this form** | Prefer `doReturn(value).when(spy).method(...)`. |
| Static methods or constructors | Do not use instance mock syntax directly | Consider a seam/injection; Mockito offers scoped APIs for static/construction mocks when truly necessary. |
| Method on a real object that is not a Mockito mock | **No** | Create a test double at the boundary or use the real object and assert its behavior. |

### `void` Methods Have Nothing for `thenReturn`

~~~java
interface AuditSink {
    void record(String event);
}
~~~

You cannot write `when(audit.record("created")).thenReturn(...)` because a `void` method invocation does not produce a value to pass to `when`.

To stub a `void` method on an ordinary mock, in many cases **no configuration is needed** because mocks do nothing by default. To express an exception:

~~~java
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.mock;

AuditSink audit = mock(AuditSink.class);
doThrow(new IllegalStateException("Sink unavailable"))
    .when(audit).record("created");
~~~

If you want to check that the method was called, use `verify(audit).record("created")` after running the real SUT. That is a different goal from configuring a return value.

### Be Careful with Spies and Real Methods

A spy retains the ability to execute real methods. When using:

~~~java
import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.when;

java.util.List<String> listSpy =
    spy(new java.util.ArrayList<String>());

// Do not run this line; get(0) executes immediately during stubbing
// and may throw IndexOutOfBoundsException.
// when(listSpy.get(0)).thenReturn("A");
~~~

Because `when(listSpy.get(0))` evaluates the `get(0)` call immediately during setup, it may run real code before Mockito attaches the answer. A safer form when you need to suppress real behavior during setup:

~~~java
import static org.mockito.Mockito.doReturn;

doReturn("A").when(listSpy).get(0);
System.out.println(listSpy.get(0)); // A
~~~

This does not mean `doReturn` is better for every mock. For ordinary mocks, `when(...).thenReturn(...)` is generally easier to read and has better compiler type support. With spies, keeping real methods can cause side effects; prefer passing dependencies via constructor injection whenever possible.

## 7. When to Stub and Mock Lifecycle

With `MockitoExtension` and JUnit Jupiter, `@Mock` fields are created per test, so placing stubbing in the **specific test** avoids leaking assumptions from one test to another.

~~~java
@ExtendWith(MockitoExtension.class)
class MinimalTest {
    @Mock StockGateway stock;

    @Test
    void scenario() {
        when(stock.available("SKU-A")).thenReturn(2);
        // Call the SUT here and assert the result.
    }
}
~~~

The example above only illustrates **where** to place stubbing; if run as a complete test with strict stubbing without calling the mock, the stub would be flagged as unused. In a real test, there must be a step invoking the SUT that uses the stub, or the extra stub must be removed.

- **Stubs do not apply system-wide:** they attach only to the configured mock instance; a new mock or another test does not inherit previous rules.
- **Mockito does not know the test's goal:** `when(...)` is not an assertion; a test can pass falsely if it merely calls the mock method and compares against the value it configured itself.
- **Avoid overloading shared setup:** stubs in `@BeforeEach` that do not apply to every test can trigger `UnnecessaryStubbingException` in `MockitoExtension`.
- **Do not use `lenient()` out of habit:** lenient mode can hide misconfigurations or uninvoked stubs. Clean up stubs and split tests clearly first.
- **Avoid resetting mocks repeatedly:** recreating mocks per test lifecycle is usually clearer than `Mockito.reset(mock)` when isolating scenarios.

### Checking That the SUT Receives the Right Mock

A subtle mistake is creating two mocks of the same interface, stubbing the first one, and passing the second one into the service:

~~~java
StockGateway configured = org.mockito.Mockito.mock(StockGateway.class);
StockGateway injected = org.mockito.Mockito.mock(StockGateway.class);

when(configured.available("SKU-A")).thenReturn(10);

// The SUT receives "injected", so it does not get the stub from "configured".
QuoteService service = new QuoteService(
    injected,
    org.mockito.Mockito.mock(PriceGateway.class)
);
~~~

If `service.quote("SKU-A", 1)` returns out of stock, the cause is not stubbing failure: **the stub is on a different object**. Use descriptive variable names and explicit constructor injection to avoid this mistake.

## 8. How to Read Common Errors

| Symptom | Likely Cause | How to Fix |
| --- | --- | --- |
| Mock returns `0`/`false`/`null` unexpectedly | Not stubbed, wrong arguments, or wrong mock instance | Re-check method, matchers, and the mock passed to the SUT. |
| `WrongTypeOfReturnValue` | Value in `thenReturn(...)` is incompatible with return type | Check method signature and data type; avoid unsafe casts. |
| `MissingMethodInvocationException` | `when(...)` did not receive a valid call on a Mockito mock | Check whether the object is truly a mock/spy and whether the method is mockable. |
| `InvalidUseOfMatchersException` | Mixing literal values with matchers in the same call | Use matchers for all arguments in that call. |
| `UnnecessaryStubbingException` | A stub was configured, but the test did not execute that call | Remove unused stub or move it to the test that uses it. |
| `PotentialStubbingProblem` (strict stubbing) | Actual call had different arguments from the stub in a suspected misconfiguration | Check actual inputs, matcher values, and whether the stub matches the scenario. |
| Spy throws an error right on the `when(...)` line | Real call executed during configuration | Choose `doReturn(...).when(spy)...` or replace the spy with a mock/interface. |
| Test passes, but HTTP/SQL adapter is broken | Mockito replaced the adapter; no real request or query ran | Write integration/contract tests for the adapter outside the unit test boundary. |

Not every "stub mismatch" message is a library bug. Often it is evidence that **the SUT passed different arguments than expected** or the test misconfigured a collaborator; inspect the scenario before loosening matchers.

## 9. Habits That Keep Tests Resilient to Refactoring

**Stub only as much as needed.** If testing invalid quantity, do not stub inventory or unit price. If testing out of stock, do not stub the price gateway. Each stub should represent a meaningful condition in the scenario.

**Prefer public outputs.** After calling the real SUT, `assertEquals(...)` on the quote is the central proof. Use `verify(...)` only for interactions that are part of the contract (such as "do not send a notification when the transaction fails"), and avoid verifying every internal call.

**Avoid overly broad matchers.** `anyString()` can let a test miss a bug where the wrong SKU is passed. Use a literal or `eq("SKU-A")` when the specific SKU matters to the requirement.

**Do not turn mocks into a huge fake system.** If inventory needs to change across multiple operations, a stateful in-memory fake can be clearer than a long chain of call-ordered `thenReturn(...)`.

**Keep pure logic running for real.** Domain classes, records, and non-I/O monetary calculations normally do not need mocking. Focusing mocks at external effect boundaries helps unit tests reflect behavior rather than code structure.

## 10. Self-Check Exercises

A `ReservationService` receives a `SeatGateway` with the method:

~~~java
interface SeatGateway {
    int freeSeats(String eventId);
}
~~~

The service requests reserving **3 seats**, checking seat availability before creating the reservation.

1. Write a `when–thenReturn` statement for event `"EVT-9"` having `5` seats left.
2. Write another statement for `"EVT-10"` having no seats left. Which statement would you use to test the sold-out branch?
3. If `SeatGateway` also has a method `void reserve(String eventId, int seats)`, can `thenReturn` be used for that method?
4. If the test stubs `freeSeats("EVT-9")` but the SUT calls `freeSeats("EVT-8")`, what happens when there are no other stubs?
5. When a service only needs to check the return result of `reserve(...)`, is it strictly necessary to `verify` every stock read?

**Suggested Answers:**

~~~java
when(seats.freeSeats("EVT-9")).thenReturn(5);
when(seats.freeSeats("EVT-10")).thenReturn(0);
~~~

The second statement creates the sold-out state for event `"EVT-10"`. A `void` method does not use `thenReturn`; if you need to check the reservation action, you can `verify(...)` after running the SUT, or use `doThrow/doAnswer` when controlling special behavior on a void method. A call with `"EVT-8"` does not match either stub above and for `int` usually receives the default value `0`; therefore, verify that the SUT passes the right event ID. You do not need to `verify` every read if the output and key business interactions are already thoroughly checked.

## 11. Checklist Before Adding `when–thenReturn`

- Is the object inside `when(...)` a **Mockito mock** (or an intentionally used spy) received by the SUT?
- Does the stubbed method have a **return value**, and is `thenReturn(...)` of the right type?
- Do the specific arguments or matchers match the **test condition**?
- If using multiple matchers in one call, did you avoid mixing matchers with literals?
- Is the stub actually used on the current test branch?
- For a spy or a `void` method, do you need to switch to `doReturn/doThrow/doAnswer`?
- Is there a step that **calls the real SUT** and **asserts** the result, rather than only checking that the mock returns the value you gave it?
- Are the interactions being `verify`-ed important enough as business contracts to protect across refactors?

**Remember:** `when(mock.method(args)).thenReturn(value)` defines **which call on a mock returns which value**. Its scope is bound to the mock instance, method signature, and matching arguments; it does not turn a mock into a real implementation, does not apply to `void`, and requires caution with spies. Placing clear stubs in Arrange, running the real SUT in Act, and checking results in Assert is the foundation for using Mockito to build reliable, readable Java unit tests that resist internal design changes.
