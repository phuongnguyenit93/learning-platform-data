# Do Not Use Matchers as Data Values Outside Mockito Contexts

In Mockito, methods such as `any()`, `anyString()`, `anyInt()`, `eq(...)`, `argThat(...)`, and `isNull()` **do not generate test data**. They register argument-matching rules for Mockito to use during **stubbing** or **verification**. The Java value returned by a matcher is only a temporary dummy value so the method call expression can compile.

That is why code like `String sku = anyString();` or `assertEquals(eq("SKU-7"), actualSku)` easily breaks: you are taking a tool that describes how to *match a mock invocation* and putting it where *real data values* belong. Sometimes this fails immediately with `InvalidUseOfMatchersException`, and other times application code unexpectedly receives `null`/`0` or stubbing becomes hard to diagnose.

This lesson belongs to the **Argument Matchers** chapter of the Java test doubles and Mockito module. Its goal is to pinpoint where matchers belong, distinguish matchers from data, recognize how to fix misuses, and keep unit tests focused on business behavior instead of over-coupling to internal interactions.

## 1. Matchers Are Matching Rules, Not Input Values

Consider a collaborator:

~~~java
interface InventoryPort {
    boolean reserve(String sku, int quantity);
}
~~~

When writing:

~~~java
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.when;

// inventory is a Mockito mock of InventoryPort.
when(inventory.reserve(eq("SKU-7"), anyInt())).thenReturn(true);
~~~

you are telling Mockito: *if the `inventory` mock receives a `reserve` call whose SKU equals `"SKU-7"` and whose quantity is any integer, return `true`*.

**What actually happens**:

1. `eq("SKU-7")` registers a value-equality matching condition for `"SKU-7"`.
2. `anyInt()` registers a type-matching condition for an `int` parameter.
3. The matchers return temporary dummy values (typically `null` or the type's default value) so Java can evaluate `inventory.reserve(...)` inside the expression.
4. Mockito collects the registered matchers and binds them to the mock call being configured. Later, when the SUT calls the mock, Mockito evaluates the matching conditions to pick a stub.

Never rely on the **dummy value** returned in step 3. For instance, `eq("SKU-7")` does not mean the Java expression returns `"SKU-7"`. Its job is to *register a comparison*, not return a copy of the input string.

~~~mermaid
flowchart LR
    A["eq / any / argThat"] --> B["Registers matching rule"]
    A --> C["Returns temporary dummy value<br/>for Java expression"]
    B --> D["Mockito stubbing / verification"]
    D --> E["Matches calls on mock"]
    C -. "Do not use as data" .-> F["SUT / real objects / assertions"]
~~~

Mockito matchers are recorded via Mockito's invocation-handling state rather than passed as matcher objects in business parameters. Calling a matcher outside the moment Mockito expects it can leave an unconsumed matcher behind and cause a failure on a **subsequent Mockito call**.

## 2. Valid Contexts for Using Matchers

Use matchers **directly inside the argument list of a mock invocation** that Mockito is stubbing or verifying.

| Context | Valid Example | What does the matcher do? |
| --- | --- | --- |
| Value-returning stubbing | `when(inventory.reserve(eq("SKU-7"), anyInt())).thenReturn(true)` | Specifies which calls receive `true`. |
| Verification | `verify(inventory).reserve(eq("SKU-7"), anyInt())` | Verifies a matching call occurred. |
| `doReturn` / `doThrow` stubbing | `doReturn(true).when(inventory).reserve(eq("SKU-7"), anyInt())` | Matches the call right after `when(mock)`. |
| BDDMockito | `given(inventory.reserve(eq("SKU-7"), anyInt())).willReturn(true)` | Sets Given condition for the mock. |
| BDD verification | `then(inventory).should().reserve(eq("SKU-7"), anyInt())` | Verifies the call in Then style. |
| Captor in verification | `verify(writer).save(captor.capture())` | `capture()` registers capturing the real argument. |

Complete example of standard imports needed:

~~~java
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
~~~

The calls in the table are **independent illustrative options**, not a requirement to stub and verify everything for a single interaction. Use matchers when a flexible condition is needed; if concrete arguments already express the requirement clearly, pass literals directly:

~~~java
when(inventory.reserve("SKU-7", 2)).thenReturn(true);
verify(inventory).reserve("SKU-7", 2);
~~~

In this example **no matchers are needed**. Mockito still compares plain arguments by value (via `equals` or appropriate parameter-type semantics).

## 3. Proper Unit Test Example: Real Data Enters the SUT, Matchers Sit at the Mock Boundary

We build a simple order placement service. The service validates inputs, reserves inventory, and saves the purchase on success.

~~~java
import java.util.Objects;

record Purchase(String orderId, String sku, int quantity) {}

interface InventoryPort {
    boolean reserve(String sku, int quantity);
}

interface PurchaseWriter {
    void save(Purchase purchase);
}

final class PurchaseService {
    private final InventoryPort inventory;
    private final PurchaseWriter writer;

    PurchaseService(InventoryPort inventory, PurchaseWriter writer) {
        this.inventory = Objects.requireNonNull(inventory);
        this.writer = Objects.requireNonNull(writer);
    }

    boolean place(Purchase purchase) {
        Objects.requireNonNull(purchase);
        if (purchase.quantity() <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
        if (!inventory.reserve(purchase.sku(), purchase.quantity())) {
            return false;
        }
        writer.save(purchase);
        return true;
    }
}
~~~

The unit test isolates its two direct dependencies `InventoryPort` and `PurchaseWriter` with Mockito; `Purchase` itself is real data, and `PurchaseService` is the real SUT.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class PurchaseServiceTest {
    @Mock InventoryPort inventory;
    @Mock PurchaseWriter writer;

    @Test
    void whenReservationSucceedsSavesExactPurchase() {
        // Given: a real data object.
        Purchase purchase = new Purchase("O-17", "SKU-7", 2);
        when(inventory.reserve(eq("SKU-7"), anyInt()))
            .thenReturn(true);

        // When: SUT receives real data, not matchers.
        boolean accepted = new PurchaseService(inventory, writer)
            .place(purchase);

        // Then: outcome and business side effect.
        assertTrue(accepted);
        ArgumentCaptor<Purchase> saved =
            ArgumentCaptor.forClass(Purchase.class);
        verify(writer).save(saved.capture());
        assertEquals(purchase, saved.getValue());
    }

    @Test
    void whenOutOfStockDoesNotSavePurchase() {
        Purchase purchase = new Purchase("O-18", "SKU-8", 3);
        when(inventory.reserve("SKU-8", 3)).thenReturn(false);

        boolean accepted = new PurchaseService(inventory, writer)
            .place(purchase);

        assertFalse(accepted);
        verify(writer, never()).save(any(Purchase.class));
    }
}
~~~

In the first test, `eq("SKU-7")` and `anyInt()` exist only inside the mock call in `when(...)`. `purchase` is constructed with **real values**, not fetched from a matcher. `ArgumentCaptor.capture()` is used inside `verify(writer).save(...)`; once verification succeeds, `saved.getValue()` returns the real object that crossed the boundary for assertion.

In the second test, `any(Purchase.class)` belongs to `verify(...)` and expresses the rule "no save command must occur." This interaction is worth verifying because business rules forbid saving when out of stock. Using matchers does not force us to verify every internal data read.

## 4. Misuse Patterns: Treating Matchers as "Data"

The snippets in this section are **intentionally wrong examples** for identifying mistakes. Do not put them into runnable test suites.

### Misuse 1: Assigning a Matcher to a Data Variable

~~~java
import static org.mockito.ArgumentMatchers.anyString;

// WRONG: anyString() does not generate a valid SKU.
String sku = anyString();

Purchase purchase = new Purchase("O-19", sku, 2);
// sku may just be a dummy value; a matcher was just registered outside Mockito.
~~~

A variable named `sku` needs a real SKU value, such as `"SKU-7"`. Matchers are not test data generators, so even if the snippet happens to run without throwing immediately, the test's meaning is already broken.

**Right:**

~~~java
String sku = "SKU-7";
Purchase purchase = new Purchase("O-19", sku, 2);

when(inventory.reserve(eq(sku), anyInt())).thenReturn(true);
~~~

Notice `eq(sku)` sits inside the mock call during stubbing; `sku` remains a real string used to construct data.

### Misuse 2: Passing a Matcher to a Real SUT Method

~~~java
// WRONG: place(...) is a real method on PurchaseService.
// any(Purchase.class) returns only a temporary dummy value.
boolean accepted = service.place(
    org.mockito.ArgumentMatchers.any(Purchase.class)
);
~~~

The service can receive `null` and throw `NullPointerException`; the matcher is also registered in the wrong place, breaking the next Mockito call. **To call the SUT, pass `new Purchase(...)` or a real fixture**:

~~~java
Purchase input = new Purchase("O-20", "SKU-7", 2);
boolean accepted = service.place(input);
~~~

### Misuse 3: Using `eq(...)` to Build the Expected Argument in Assertions

~~~java
// WRONG: eq(...) does not return expected data for comparison.
assertEquals(
    org.mockito.ArgumentMatchers.eq("SKU-7"),
    actualSku
);
~~~

JUnit's `assertEquals` expects a real expected value. **Right:**

~~~java
assertEquals("SKU-7", actualSku);
~~~

Similarly, `assertTrue(anyInt() > 0)` does not verify a business result; it merely evaluates a dummy value and registers a matcher in the wrong context.

### Misuse 4: Putting a Matcher Inside `thenReturn(...)`

~~~java
// WRONG: thenReturn(...) needs a real return value.
when(customerPort.findName("C-7"))
    .thenReturn(org.mockito.ArgumentMatchers.anyString());
~~~

`thenReturn(...)` does not accept a "return-value matching rule." `anyString()` makes sense only in **arguments of the mock invocation** during stubbing/verification. To simulate a customer name, use a real data string:

~~~java
when(customerPort.findName("C-7")).thenReturn("An");
~~~

`customerPort` in these two snippets is a mock of an illustrative interface `CustomerPort` having `String findName(String customerId)`. These snippets demonstrate API misuse vs. proper usage rather than a full standalone Java test.

### Misuse 5: Computing or Constructing Fixtures with Matchers

~~~java
// WRONG: a matcher is not a quantity value.
int quantity = org.mockito.ArgumentMatchers.anyInt();

// WRONG: constructing business data from matchers.
Purchase input = new Purchase(
    "O-21",
    org.mockito.ArgumentMatchers.anyString(),
    quantity
);
~~~

`anyInt()` typically returns `0` as a placeholder and `anyString()` provides no real SKU either. The test can fall into an invalid-input branch and raise confusing failures. **Right:** use `int quantity = 2; String sku = "SKU-7";`, and place matchers inside `when` or `verify` when flexible matching is genuinely needed.

## 5. Why Do Errors Sometimes Appear on a Different Line?

Mockito stores registered matchers to apply to the **next mock call in a stubbing/verification context**. A matcher called early out of context may remain unconsumed, causing Mockito to report the error later when the test runs `mock(...)`, `when(...)`, or `verify(...)`.

Common error messages:

~~~text
org.mockito.exceptions.misusing.InvalidUseOfMatchersException:
Misplaced or misused argument matcher detected here
~~~

Or when the matcher count does not match the parameter count:

~~~text
Invalid use of argument matchers!
2 matchers expected, 1 recorded
~~~

These messages illustrate **typical error formats**; exact wording and stack-trace lines vary across Mockito versions.

Another foundational error is using a matcher for one argument while leaving a literal on another argument of the same mock call:

~~~java
// WRONG: anyInt() is a matcher, "SKU-7" is a literal.
when(inventory.reserve("SKU-7", anyInt())).thenReturn(true);
~~~

When a mock invocation uses any matcher, **all arguments in that same invocation** must use matchers. Write:

~~~java
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.eq;

// RIGHT: both arguments are matchers.
when(inventory.reserve(eq("SKU-7"), anyInt()))
    .thenReturn(true);
~~~

Or **use no matchers at all** when matching both exact values:

~~~java
when(inventory.reserve("SKU-7", 2)).thenReturn(true);
~~~

You do not need to wrap every literal in `eq(...)` if no other argument in that call uses a matcher.

### Diagnostic Distinctions

| Symptom | Common Origin | How to Check |
| --- | --- | --- |
| `InvalidUseOfMatchersException` with *misplaced matcher* | Matcher called outside stubbing/verification or left over on Mockito's stack | Look for `any/eq/argThat` inside fixture setup, assertions, SUT calls, or `thenReturn`. |
| "N matchers expected, M recorded" | Mixing matchers and literals in one call or misplaced matcher registration | Wrap literal arguments with `eq(...)` when another parameter uses a matcher. |
| SUT unexpectedly receives `null` or `0` | Passed dummy return value from a matcher into a real method | Trace where input data was constructed and replace with real values. |
| `UnnecessaryStubbingException` | Test did not invoke a configured stub | Trace execution branches and remove unused stubs; do not automatically blame matchers. |
| `PotentialStubbingProblem` under strict stubbing | Actual mock call differs from stub conditions in a suspected misconfiguration | Compare real values flowing through SUT against `eq/argThat`; avoid loosening matchers blindly. |
| Test only asserts that mock returned stubbed value | Test did not run real SUT | Add an Act step calling the service and assert public behavior. |

A test failure can stem from **wrong matchers**, **wrong real arguments**, **wrong mock instance**, or **SUT logic bugs**. Reading the error alongside input data separates these causes instead of prematurely disabling strict stubbing or adding `lenient()`.

## 6. `any()`, `anyString()`, `eq(...)`, and `null` Are Not Interchangeable

Choosing a matcher also chooses part of the argument contract. Once placed in the right Mockito context, know what it matches.

| Matcher | Typical Meaning | Notes |
| --- | --- | --- |
| `any()` | Matches any reference argument, including `null`. | Returned Java value is not a real test object; sometimes needs explicit typing for Java overloads. |
| `anyString()` | Matches a non-null `String`. | Does not match `null`. |
| `anyInt()` | Matches an appropriate integer parameter. | Do not use to generate random numbers for test data. |
| `any(Purchase.class)` | Matches a non-null `Purchase`. | Does not match `null`; constrained by type. |
| `eq("SKU-7")` | Matches values equal to `"SKU-7"` via `equals`. | Returned Java value is only a dummy; do not replace literals in assertions. |
| `isNull()` / `isNull(String.class)` | Matches `null`. | Typed form helps resolve overloads. |
| `argThat(predicate)` | Matches reference arguments satisfying predicate. | Use only in Mockito calls; predicate should be clear and side-effect-free. |
| `intThat(predicate)` | Matches primitive `int` parameters by predicate. | Returns an `int` dummy, avoiding `null` unboxing of `argThat(...)`. |

Example checking SKU and quantity in a mock call:

~~~java
import static org.mockito.ArgumentMatchers.intThat;
import static org.mockito.ArgumentMatchers.eq;

when(inventory.reserve(
    eq("SKU-7"),
    intThat(quantity -> quantity > 0 && quantity <= 5)
)).thenReturn(true);
~~~

`intThat(...)` expresses a **rule** (quantity from 1 to 5). It is not a tool to generate a valid quantity for `new Purchase(...)`. For primitive `int` parameters, prefer `intThat(...)` over `argThat(...)`: the generic matcher can return `null` and throw `NullPointerException` when Java unboxes it to `int` during setup. If the test needs to check the exact passed quantity, verify with `verify(...)` or use `ArgumentCaptor` instead of writing increasingly complex matcher predicates.

## 7. `ArgumentCaptor.capture()` Also Needs the Right Context

`ArgumentCaptor` collects data passed into a mock call. `capture()` actually participates in Mockito's matcher mechanism, so it should likewise not be used as a general data-returning function.

**Right:**

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;
import org.mockito.ArgumentCaptor;

ArgumentCaptor<Purchase> captor =
    ArgumentCaptor.forClass(Purchase.class);

verify(writer).save(captor.capture()); // capture inside verification
Purchase actualSaved = captor.getValue();
assertEquals(new Purchase("O-17", "SKU-7", 2), actualSaved);
~~~

**Wrong:**

~~~java
// WRONG: capture() does not supply a real Purchase for calling the SUT.
Purchase input = captor.capture();
// service.place(input);  // passes dummy value and registers matcher in wrong place
~~~

Read `captor.getValue()` **after** verification has matched the captured call. If the call never occurred, `getValue()` cannot provide the expected data. Captors work best when the SUT **creates a new object internally** and the test needs to inspect what was sent to a collaborator; when checking a single already-known object, `verify(writer).save(expectedPurchase)` can be simpler.

## 8. The Spy Case: Matchers Still Belong Only in Mockito Invocations

A spy keeps the real object's behavior except where stubbed. The following syntax can execute the real method **right during stub configuration**:

~~~java
// On a spy, the call inside when(...) can run real code.
// when(spyPort.lookup(anyString())).thenReturn("stub");
~~~

If the real method rejects the dummy value supplied by the matcher (for instance, `null`), setup can throw before Act runs. To prevent executing real behavior during configuration, use:

~~~java
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.doReturn;

doReturn("stub")
    .when(spyPort)
    .lookup(anyString());
~~~

Here `spyPort` is a spy created from an illustrative interface/implementation with `String lookup(String key)`. The matcher still appears **inside the Mockito call** (`.when(spyPort).lookup(anyString())`); `"stub"` is the **real return data** passed to `doReturn`. Note that spies can perform I/O on unstubbed calls, so mocking an interface is usually easier to isolate in service unit tests.

## 9. Exercise: Spot and Fix Misplaced Matchers

Read the following snippet. Suppose `inventory` and `writer` are Mockito mocks and `service` is a real `PurchaseService`:

~~~java
// INTENTIONALLY WRONG example — do not run as a complete test.
String sku = anyString();                          // A
int quantity = anyInt();                           // B
Purchase purchase = new Purchase("O-90", sku, quantity);
when(inventory.reserve(sku, quantity)).thenReturn(true); // C
boolean accepted = service.place(purchase);        // D
assertEquals(eq(true), accepted);                   // E
verify(writer).save(any(Purchase.class));          // F
~~~

**Questions:**

1. What is wrong with lines A and B? What failures can passing `sku` and `quantity` into `Purchase` cause?
2. At C, should you use real values or matchers? How would you write it to match the exact SKU and any positive quantity from 1 to 5?
3. At D, why must you pass a real `Purchase` instead of `any(Purchase.class)`?
4. At E, which assertion fits?
5. At F, is `any(Purchase.class)` in the right context? Do you need to verify saving in every test?

**Suggested fix:**

~~~java
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.intThat;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

String sku = "SKU-7";
int quantity = 2;
Purchase purchase = new Purchase("O-90", sku, quantity);

when(inventory.reserve(
    eq(sku),
    intThat(q -> q > 0 && q <= 5)
)).thenReturn(true);

boolean accepted = service.place(purchase);

assertTrue(accepted);
verify(writer).save(purchase);
~~~

Matchers now live solely where Mockito is stubbing. Order creation and calling the SUT use real values. `verify(writer).save(purchase)` needs no matcher since a concrete expected object exists; keep this verification only when the test's business requirement needs to confirm saving the exact purchase.

## 10. Diagnostic Workflow When Matchers Cause Errors

1. **Locate where matchers appear.** Are `any/eq/argThat/isNull/capture` inside mock calls of `when`, `verify`, `doReturn`, or BDDMockito?
2. **Trace data entering the SUT.** Is any constructor, fixture, assertion, or real method receiving a matcher's return value instead of real data?
3. **Check matched argument counts.** If one argument in a mock call uses a matcher, all remaining arguments in that call must use matchers (such as `eq(...)`).
4. **Check types and null.** `anyString()` does not match `null`; `any()` can match `null` and sometimes needs a type witness for overloads.
5. **Confirm the right mock instance.** Stubs on mock A do not apply to mock B even if both implement the same interface.
6. **Diagnose strictness errors separately.** `UnnecessaryStubbingException` or `PotentialStubbingProblem` may point to an unexpected SUT branch; do not equate them with `InvalidUseOfMatchersException`.
7. **Prioritize public outcomes.** Assertions on SUT outputs are primary evidence; verify only side effects belonging to the business contract.

### Pre-Completion Test Checklist

- Are all `Purchase`/`String`/`int` values used as test data real values?
- No direct assignment of `any(...)`, `eq(...)`, or `argThat(...)` to data variables?
- No matchers used to build fixtures, pass into the real SUT, compute values, or write assertions?
- Does `thenReturn(...)` contain real return values, with no matchers?
- Is every matcher placed directly inside the mock call being stubbed or verified?
- When mixing arguments, are literal values wrapped in `eq(...)` if another argument in the same call uses a matcher?
- Is `ArgumentCaptor.capture()` used only in a valid Mockito context, with `getValue()` read after capture?
- Does the test invoke the real SUT and verify required outcomes/side effects without verifying every internal detail?

**Key takeaway:** Mockito matchers describe **which parameters count as matching** a mock invocation. They **are not test data**, must not be used to construct real objects, pass into services, serve as `thenReturn` values, or act as expected values in assertions. Keep real data in Arrange and Act, place matchers right at stubbing/verification boundaries, and use `ArgumentCaptor` when you need to inspect actual arguments. This separation keeps Java unit tests accurate and resilient to refactoring.
