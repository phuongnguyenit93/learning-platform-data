# Multiple Declarations for the Same Method and Overlapping Argument Ranges

> **Return Value Stubbing — `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`**  
> In Java unit tests, Mockito lets you create **test doubles** to isolate dependencies, declare responses via stubbing, match arguments using argument matchers, and verify interactions with `verify` or `ArgumentCaptor`. When **the same method is stubbed multiple times**, argument matching conditions can overlap: a single call satisfies both a general stub and a specific stub. This lesson explains how Mockito chooses a response, why declaration order affects the result, how to express time-ordered response chains, and how to write readable tests that resist refactoring.

## 1. One Call Can Match Multiple Stubbings

Suppose an invoicing service fetches unit prices from `PriceCatalog`:

```java
interface PriceCatalog {
    BigDecimal priceFor(String sku);
}
```

In a test, we want the default price for every valid SKU to be `100.00`, except `VIP-BOOK` which is `70.00`:

```java
when(catalog.priceFor(anyString()))
        .thenReturn(new BigDecimal("100.00"));

when(catalog.priceFor(eq("VIP-BOOK")))
        .thenReturn(new BigDecimal("70.00"));
```

A call `catalog.priceFor("VIP-BOOK")` **matches both conditions**: `anyString()` and `eq("VIP-BOOK")`. Mockito does not treat `eq(...)` as a "higher-priority rule" merely because it is more specific. **Among matching stubbings, the most recently declared matching one wins**. Thus, in the example above, calling `"VIP-BOOK"` returns `70.00`, while `"PEN"` returns `100.00`.

The key is the **declaration order** rule, not matcher specificity.

| Call | Matches `anyString()` stub | Matches `eq("VIP-BOOK")` stub | Response in example |
| --- | :---: | :---: | --- |
| `priceFor("VIP-BOOK")` | Yes | Yes | `70.00` from the later declaration. |
| `priceFor("PEN")` | Yes | No | `100.00` from the general declaration. |
| `priceFor("")` | Yes | No | `100.00`; `anyString()` accepts empty strings. |
| `priceFor(null)` | No | No | Mock's default value for `BigDecimal`, normally `null`. |

The two lines using `when(...)` illustrate the stub-selection principle. In practice, when declaring **multiple stubs for one method**, especially under *strict stubbing* or when an earlier stub might throw, consider the `doReturn(...).when(...)` form in Section 4 to avoid invoking the mock while setting up stubs.

## 2. Two-Dimensional View: Declaration Order and Matching Argument Sets

A stub has two independent parts:

1. **Condition**: which calls and arguments are accepted (`eq`, `anyString`, `argThat`, ...).
2. **Response**: the return value, exception, or `Answer` logic when the condition matches.

```mermaid
flowchart TD
    A[Mock receives priceFor with a SKU] --> B{Any matching stub?}
    B -->|No| C[Return mock's default value]
    B -->|Yes| D[Pick the last declared matching stubbing]
    D --> E[Apply thenReturn / thenThrow / thenAnswer]
```

Think of conditions as **input sets**:

```text
Set A: anyString()                         = all non-null Strings
Set B: eq("VIP-BOOK")                      = only "VIP-BOOK"
Set C: argThat(s -> s.startsWith("VIP"))   = SKUs starting with VIP

B is inside A; B can also intersect with C.
An input belonging to multiple sets uses the last matching declaration.
```

For example, `argThat(s -> s != null && s.startsWith("VIP"))` matches `"VIP-BOOK"` and `"VIP-PEN"`, but does not match `null`. Check `s != null` if a custom matcher might receive `null`, avoiding dereference errors inside the predicate.

## 3. Reversing the Order: Why a Broad Stub Can Shadow a Narrow Stub

Consider declaring the specific rule first and the general rule afterward:

```java
doReturn(new BigDecimal("70.00"))
        .when(catalog).priceFor(eq("VIP-BOOK"));

doReturn(new BigDecimal("100.00"))
        .when(catalog).priceFor(anyString());
```

Now both `"VIP-BOOK"` and `"PEN"` receive `100.00`: the broad stub declared last **shadows** the VIP stub for overlapping arguments.

| Declaration Order | `VIP-BOOK` | `PEN` | Meaning |
| --- | --- | --- | --- |
| `anyString()` then `eq("VIP-BOOK")` | `70.00` | `100.00` | Specific stub overrides within the narrow range. |
| `eq("VIP-BOOK")` then `anyString()` | `100.00` | `100.00` | General stub declared later shadows the specific stub. |

Mockito does not sort rules from specific to broad. Therefore, if you intentionally use **default + exception**, declare *default first, exception second* and test both the exception case and the default case. If no default is required, declaring only concrete conditions is enough; avoid adding `anyString()` just to give the mock "some data".

Under strict stubbing configurations, shadowed stubs or stubs that are never actually used by any call can lead to unused-stubbing warnings/errors. That is covered in Section 7.

## 4. `when(...).thenReturn(...)` vs. `doReturn(...).when(...)` for Repeated Declarations

Both APIs create stubbing for value-returning methods, but their **setup mechanics** differ noticeably:

| Form | When to Use | Note |
| --- | --- | --- |
| `when(mock.call()).thenReturn(value)` | Usual form, clear return type; single simple stub. | The expression `mock.call()` is evaluated during setup. On a spy it may run real code; with an old stub it may hit its existing response/exception. |
| `doReturn(value).when(mock).call()` | Re-stubbing a method, spying, or when an old stub makes `when(...)` inconvenient. | Does not execute the stubbed call during setup; in exchange, compile-time return-type checking is less direct. |

Safe example when declaring two overlapping conditions:

```java
doReturn(new BigDecimal("100.00"))
        .when(catalog).priceFor(anyString());

doReturn(new BigDecimal("70.00"))
        .when(catalog).priceFor(eq("VIP-BOOK"));
```

`doReturn` is especially useful if a prior stub was configured to throw:

```java
when(catalog.priceFor("BLOCKED"))
        .thenThrow(new IllegalStateException("blocked"));

// Avoid writing when the old stub throws as soon as the expression evaluates:
// when(catalog.priceFor("BLOCKED"))
//         .thenReturn(new BigDecimal("0.00"));

// Replace the response for the exact call on a mock:
doReturn(new BigDecimal("0.00"))
        .when(catalog).priceFor("BLOCKED");
```

In practice, completely replacing the response for the same input inside one test is often a sign the test is trying to cover multiple scenarios. Whenever possible, **split into two tests** with fresh mocks. Use `doReturn` when you genuinely need to describe a complex scenario or work with legacy code, rather than making stub overwriting a habit to patch unclear setups.

## 5. Complete JUnit 5 + Mockito Example: Verifying Business Output

This example uses **`MockitoExtension`** to create fresh mocks per test, keeps the SUT as a real object, and declares the default before the exception. The core behavior is verified through **assertions on the price calculation**, not by verifying every internal call to `catalog`.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.doReturn;

import java.math.BigDecimal;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class InvoiceServiceTest {

    interface PriceCatalog {
        BigDecimal priceFor(String sku);
    }

    static final class InvoiceService {
        private final PriceCatalog catalog;

        InvoiceService(PriceCatalog catalog) {
            this.catalog = catalog;
        }

        BigDecimal total(String sku, int quantity) {
            if (quantity <= 0) {
                throw new IllegalArgumentException("quantity must be positive");
            }
            return catalog.priceFor(sku)
                    .multiply(BigDecimal.valueOf(quantity));
        }
    }

    @Mock PriceCatalog catalog;
    private InvoiceService sut;

    @BeforeEach
    void setUp() {
        sut = new InvoiceService(catalog);
    }

    @Test
    void gia_vip_ghi_de_gia_mac_dinh_trong_vung_giao_nhau() {
        // Arrange: default first, then the higher-priority exception.
        doReturn(new BigDecimal("100.00"))
                .when(catalog).priceFor(anyString());
        doReturn(new BigDecimal("70.00"))
                .when(catalog).priceFor(eq("VIP-BOOK"));

        // Act + Assert: both stubs have calls that use them.
        assertEquals(new BigDecimal("140.00"),
                sut.total("VIP-BOOK", 2));
        assertEquals(new BigDecimal("300.00"),
                sut.total("PEN", 3));
    }

    @Test
    void gia_rieng_cho_mot_sku_khong_can_default() {
        doReturn(new BigDecimal("25.00"))
                .when(catalog).priceFor("NOTEBOOK");

        assertEquals(new BigDecimal("75.00"),
                sut.total("NOTEBOOK", 3));
    }
}
```

`eq("VIP-BOOK")` matches the concrete parameter, while `anyString()` matches any non-`null` string. With a single parameter, you can pass `"VIP-BOOK"` directly when stubbing; `eq(...)` is included in the example to make the relationship between matching ranges clear. The `@Mock` fields are managed by `MockitoExtension`, so the second test **does not inherit** the default or VIP stub from the first test.

**Why not write `verify(catalog).priceFor("PEN")`?** The requirement is to compute the right total. Later the SUT might introduce a price cache or a different pricing source while still returning the right result. Verifying the lookup detail unnecessarily can break tests on refactor. If the SUT also calls an actual payment gateway, verifying **one** charge call with the right amount is a meaningful business verification.

## 6. Two Different Kinds of "Multiple Times": Stub Overwriting vs. Consecutive Answers

**Range overwriting** is the rule explained above: multiple declarations compete to answer **the same call**, and the last matching declaration wins.

**Consecutive answers** means one stub holds a list of responses for **calls over time**. For example, a client polling status on successive checks:

```java
StatusClient client = mock(StatusClient.class);

when(client.poll("job-1"))
        .thenReturn("PENDING", "RUNNING", "DONE");

assertEquals("PENDING", client.poll("job-1"));
assertEquals("RUNNING", client.poll("job-1"));
assertEquals("DONE", client.poll("job-1"));
assertEquals("DONE", client.poll("job-1")); // After the chain, repeats the last value.
```

This example assumes `StatusClient` is an application interface with `String poll(String jobId)` and uses imports `Mockito.mock`, `Mockito.when`, and `Assertions.assertEquals`. Once the values in the `thenReturn` sequence are exhausted, Mockito continues using **the last value** for subsequent calls.

By contrast, these two lines do **not** mean the first call returns `PENDING` and the second returns `DONE`:

```java
when(client.poll("job-1")).thenReturn("PENDING");
when(client.poll("job-1")).thenReturn("DONE");

// For matching calls after setup completes,
// the second stub takes precedence: the result is "DONE".
```

Besides `thenReturn(a, b)`, Mockito lets you chain responses:

```java
when(client.poll("job-1"))
        .thenReturn("PENDING")
        .thenThrow(new IllegalStateException("temporary failure"));
```

Scenario above: the first call returns `PENDING`, and the next call throws `IllegalStateException`. Subsequent calls continue using the last response, throwing the exception. Use consecutive stubbing when **changing across calls is part of the requirement**, such as retry or polling; if each test only needs one fixed response, `thenReturn(value)` is simpler.

| Intent | Suitable Approach | Thing to Remember |
| --- | --- | --- |
| Default price plus one SKU exception | Broad stub then narrow stub using matchers. | The last matching declaration wins in the intersection. |
| Calls 1, 2, 3 return different results | `thenReturn(a, b, c)` or `thenReturn`/`thenThrow` chain. | Response depends on **call order**. |
| Response is a function of arguments | `thenAnswer(...)` or a simple fake. | Avoid too many overlapping matcher ranges. |
| Each scenario has its own data | Separate test, separate mock. | Keep setup independent and easy to read. |

## 7. Strict Stubbing: Sign of Bad Setup or Shadowed Overlap

When running with `MockitoExtension` at standard strict stubbing level, Mockito can detect:

- **`UnnecessaryStubbingException`**: a stubbing is never used in the test. This often happens when too many ranges are declared, or a narrow stub is shadowed by a broad stub created afterward.
- **`PotentialStubbingProblem`**: an invocation has arguments differing from the stubbings on the same method, depending on context and strictness. It may trigger inadvertently in some cases when intentionally stubbing the same method with multiple arguments using `when(...)`.

Example where only one SKU is needed:

```java
// Unnecessary if the test never calls "VIP-BOOK":
when(catalog.priceFor(anyString()))
        .thenReturn(new BigDecimal("100.00"));
when(catalog.priceFor("VIP-BOOK"))
        .thenReturn(new BigDecimal("70.00"));

// SUT only processes "PEN" => VIP stub adds no test value.
```

If you genuinely need multiple stubs on the same method, `doReturn(...).when(mock)...` or BDD syntax `willReturn(...).given(mock)...` helps **avoid evaluating the call on the mock at stubbing time**, reducing confusion between declaration and invocation. However, they **do not validate** unused stubs: you should still remove redundant setup and assert the intended cases.

Do not rush to use `lenient()` just to silence errors. Check whether the test is: using wrong arguments, declaring a narrow stub while only calling the broad one, putting stubs in `@BeforeEach` that aren't needed by every test, or trying to test too many scenarios in one method. When there is a valid reason for flexibility, limit leniency to the exact scope needed instead of disabling strictness across the whole suite.

## 8. Overlapping Matchers: Different Widths and `null` Pitfalls

Mockito has many matchers, each expressing a different set of arguments:

| Matcher | Main Condition | Easy-to-Miss Detail |
| --- | --- | --- |
| `eq("VIP-BOOK")` | String equals `"VIP-BOOK"` exactly. | Does not match `"vip-book"` if case-sensitive. |
| `anyString()` | Any non-`null` `String`, including empty string. | Does **not** match `null`. |
| `isNull()` | `null` value. | Does not match empty string `""`. |
| `nullable(String.class)` | `String` value or `null`. | Broader than `anyString()`. |
| `any()` | Any object, including `null` when used without class argument. | Can be overly broad and hide error cases. |
| `argThat(predicate)` | Argument satisfying custom predicate. | Must handle `null` in predicate if `null` can be passed. |

Example returning a price for valid strings and throwing an error when `null` is passed:

```java
doReturn(new BigDecimal("100.00"))
        .when(catalog).priceFor(anyString());

doThrow(new IllegalArgumentException("SKU is required"))
        .when(catalog).priceFor(isNull());
```

`doThrow(...)` is Mockito's API for stubbing exceptions; `isNull()` is a matcher from `ArgumentMatchers`. If the test's goal is to check whether the **SUT** rejects a `null` SKU before calling `catalog`, it is usually better to assert the error from the SUT and confirm no external effects occurred; do not use a stub to replace validation logic that business code must perform itself.

Another trap is mixing literals and matchers in the same multi-parameter call:

```java
// Wrong: literals and matchers cannot be mixed in one invocation.
// when(repo.find("BOOK", anyInt())).thenReturn(result);

// Right: all arguments are expressed as matchers once a matcher is used.
when(repo.find(eq("BOOK"), anyInt())).thenReturn(result);
```

This snippet is a syntax example assuming `repo.find(String sku, int quantity)` and a `result` variable of compatible return type. Using `anyString`/`eq`/`anyInt` is only meaningful **within stubbing or verification**, not as standalone conditional checks outside Mockito.

## 9. When Matcher Ranges Get Complex, Consider an `Answer` or Fake

If there are too many overlapping rules like `VIP-*`, `BOOK-*`, `VIP-BOOK-*`, `PROMO-*`, readers struggle to predict which stub wins. A single stub using `thenAnswer` can express the relationship between arguments and results clearly:

```java
when(catalog.priceFor(anyString())).thenAnswer(invocation -> {
    String sku = invocation.getArgument(0, String.class);

    if (sku.startsWith("VIP-")) {
        return new BigDecimal("70.00");
    }
    return new BigDecimal("100.00");
});
```

`Answer` executes **when the mock receives the call**, instead of returning a fixed value. It fits well when the response is a simple function of the input and listing many stubs makes the test hard to read. However, if you start copying the entire pricing algorithm from production code into `Answer`, the test may "pass" even if both share the same bug. When fake logic grows long, consider an **explicitly stateful fake** (such as a `Map`-backed price store) and test the pricing rules separately on the real unit responsible for calculation.

```java
final class InMemoryPriceCatalog implements PriceCatalog {
    private final Map<String, BigDecimal> prices;

    InMemoryPriceCatalog(Map<String, BigDecimal> prices) {
        this.prices = new HashMap<>(prices);
    }

    @Override
    public BigDecimal priceFor(String sku) {
        if (!prices.containsKey(sku)) {
            throw new IllegalArgumentException("unknown SKU");
        }
        return prices.get(sku);
    }
}
```

This illustrates a **fake** using `java.util.Map`, `java.util.HashMap`, and `java.math.BigDecimal`; `PriceCatalog` was defined in earlier sections. Each test creates a new fake with its own data, such as `Map.of("VIP-BOOK", new BigDecimal("70.00"), "PEN", new BigDecimal("100.00"))` on Java 9+. A fake is suitable if you want to prepare a multi-input lookup table without depending on matcher declaration order.

## 10. Assertions First; Verification Only for Important Interactions

Stubbing rules are easy to test improperly: a test accidentally proves that **the mock returned the exact value just stubbed**, instead of proving the SUT's logic works. This example has little value:

```java
when(catalog.priceFor("BOOK"))
        .thenReturn(new BigDecimal("100.00"));
assertEquals(new BigDecimal("100.00"), catalog.priceFor("BOOK"));
```

Call the real SUT, assert its result, and verify only if you need to check an effect across a business boundary (charging payment, sending a notification, recording an event). With `InvoiceService` in Section 5, `sut.total(...)` returning `140.00` or `300.00` already reflects stub selection in the sum calculation.

If the service also calls `PaymentGateway.charge(...)`, that interaction is worth checking, because charging the wrong amount or charging twice is a business bug:

```java
verify(gateway).charge(eq("ORD-17"), eq(new BigDecimal("140.00")));
```

This snippet assumes `gateway` is a mock of an application interface `PaymentGateway` with `charge(String, BigDecimal)`; it illustrates **a payment API outside the SUT** and is not part of the `InvoiceService` example that only returns a total. Avoid `verify(catalog).priceFor(...)` for every branch just to guess the pricing sequence. When you need to inspect fields of a DTO sent outward, use `ArgumentCaptor` inside verification to assert key properties rather than verifying every internal step.

## 11. Workflow for Debugging Unexpected Return Values

If a call receives the wrong response or `null`, check in order:

1. **What was the actual call?** Check the exact method, argument types, and input values passed by the SUT.
2. **Which stubs matched?** List the relevant `eq`, `anyString`, `argThat`, `nullable`, `isNull` conditions.
3. **Which matching stub was declared last?** This is the stub that takes precedence when argument ranges overlap.
4. **Are you using overwriting or consecutive stubbing?** `thenReturn(a, b)` varies by **call turn**, whereas multiple declarations vary by **stub setup order**.
5. **Are there strict-stubbing warnings?** Look for unused stubs, argument mismatches, and accidental stubbing from `@BeforeEach`.
6. **Is the test testing the SUT or merely calling the mock itself?** Shift assertions to the SUT's output and effects.

### Quick Example: Predicting the Response

Suppose the following have been declared:

```java
doReturn("BASE").when(service).tier(anyString());
doReturn("VIP").when(service).tier(argThat(s ->
        s != null && s.startsWith("VIP-")));
doReturn("SPECIAL").when(service).tier(eq("VIP-BOOK"));
```

Where `service` is a mock of an interface with `String tier(String sku)`:

| Input | Result | Explanation |
| --- | --- | --- |
| `"PEN"` | `"BASE"` | Matches only the broad range. |
| `"VIP-PEN"` | `"VIP"` | Matches the broad range and prefix range; prefix range was declared later. |
| `"VIP-BOOK"` | `"SPECIAL"` | Matches all three; exact stub was declared last. |
| `null` | `null` by mock default | Matches neither `anyString`, the guarded predicate, nor `eq("VIP-BOOK")`. |

If you swap the last two declarations, `"VIP-BOOK"` will return `"VIP"`, even though `eq("VIP-BOOK")` is more specific. This is why you must read **order** and **conditions** together.

## 12. Self-Check

**1. Given `when(m.get(anyString())).thenReturn("A")` then `when(m.get("VIP")).thenReturn("B")`, what does `m.get("VIP")` return?**  
`"B"` because both stubs match, and the `"VIP"` stub was declared later. In complex setups, consider `doReturn` to avoid evaluating the mock while re-stubbing.

**2. If a broad stub is declared after a narrow stub, does Mockito automatically prefer the narrow stub?**  
No. A broad stub can shadow a narrow stub when declared after it.

**3. Do two separate calls `when(m.poll()).thenReturn("A")` then `when(m.poll()).thenReturn("B")` make call 1 return `A` and call 2 return `B`?**  
No. Those are two stubbings for the same call; the later stubbing wins. For consecutive responses, use `when(m.poll()).thenReturn("A", "B")`.

**4. Does `anyString()` match `null`?**  
No. Use `isNull()`, `nullable(String.class)`, or an appropriate matcher if `null` is a scenario you need to express.

**5. Why can `when(m.get("X")).thenReturn(...)` be awkward when `m.get("X")` is already stubbed to throw an exception?**  
Because the expression `m.get("X")` is evaluated while setting up `when(...)`, so it can hit the previous stub's exception. The `doReturn(...).when(m).get("X")` form avoids that evaluation.

**6. A test only calls one SKU yet stubs a dozen unrelated SKUs; should you use `lenient()` or do something else?**  
Prefer deleting unused stubs or splitting into multiple tests with independent mocks. Use `lenient()` only when there is a specific reason, and keep its scope narrow.

**7. When changing how prices are fetched while totals and payment effects remain right, should a good test fail because `verify(catalog).priceFor(...)` is missing?**  
No, if the catalog call is not a business contract. Assert outputs and verify interactions that genuinely matter.

**Remember:** With multiple stubbing declarations for **the same method**, Mockito prioritizes the **last declared matching stub** across overlapping argument ranges. This differs from **consecutive stubbing**, which picks responses by call count. Use properly scoped matchers, place defaults before exceptions, use `doReturn` when re-stubbing must avoid evaluating the call, and keep setups small enough that every test proves **the SUT's outcomes** alongside essential business interactions.
