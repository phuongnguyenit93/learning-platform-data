# Stubbing Overloaded Methods

In Java, **method overloading** means a type defines multiple methods with the same name but different parameter lists. With Mockito, you can stub each overload separately using `when(...).thenReturn(...)`, but one crucial rule applies: **the Java compiler picks the overload first; Mockito only configures the call that Java selected**.

This explains why `when(mock.find(any()))` sometimes fails to compile, why `null` causes ambiguity, and why a stub for `find(String)` does not automatically apply to `find(UUID)`. This lesson belongs to the **Return Value Stubbing** chapter of the Java mocking module: the goal is to configure test double responses accurately, use typed matchers when needed, and test business outcomes rather than coupling to implementation details.

## 1. Understanding the Difference Between Overloading and Overriding

Consider a unit-price lookup interface:

~~~java
import java.math.BigDecimal;
import java.util.UUID;

interface PriceCatalog {
    BigDecimal unitPrice(String sku);
    BigDecimal unitPrice(UUID productId);
    BigDecimal unitPrice(String sku, String market);
}
~~~

These are three overloaded methods because they share the name `unitPrice` while differing in parameter count or types:

| Overload | Example Meaning | How It Is Called |
| --- | --- | --- |
| `unitPrice(String sku)` | Look up price by SKU code | `catalog.unitPrice("SKU-42")` |
| `unitPrice(UUID productId)` | Look up price by product ID | `catalog.unitPrice(productId)` |
| `unitPrice(String sku, String market)` | Look up price by SKU and market | `catalog.unitPrice("SKU-42", "VN")` |

**Overloading** is resolved at compile time based on the static types of arguments and Java's overload resolution rules. **Overriding** is a class implementing/overriding a parent type's method; a call to a chosen instance method can dispatch to the appropriate implementation at runtime. Both concepts can appear together, yet they solve different problems.

You cannot create two overloads differing only in **return type**:

~~~java
// INVALID: same name and same parameter list.
// String find(String sku);
// BigDecimal find(String sku);
~~~

Similarly, Java does not allow distinguishing two overloads solely by generic arguments erased to the same type after *type erasure*; for example, `find(List<String>)` and `find(List<UUID>)` in the same type cause a signature conflict after erasure.

## 2. Java Chooses the Overload, Mockito Chooses the Response

The flow from writing the test to running the SUT can be pictured as follows:

~~~mermaid
flowchart TD
    A["Java source:<br/>when(catalog.unitPrice(...))"] --> B["javac selects overload<br/>by static type / arity"]
    B --> C["Mockito records stubbing for<br/>selected method + matchers/arguments"]
    D["SUT calls catalog.unitPrice(...)"] --> E["JVM executes call<br/>to compiled overload"]
    E --> F{"Call matches stub?"}
    C --> F
    F -->|Yes| G["thenReturn(...) value"]
    F -->|No| H["Default answer or another stub"]
~~~

Because the three methods have distinct signatures, they are **three separate methods** from Mockito's perspective. This stub:

~~~java
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

PriceCatalog catalog = mock(PriceCatalog.class);
when(catalog.unitPrice("SKU-42"))
    .thenReturn(new java.math.BigDecimal("125000"));
~~~

applies only to the overload taking **one `String`** with a matching argument. It does not simultaneously configure:

~~~java
catalog.unitPrice(java.util.UUID.randomUUID());  // UUID overload
catalog.unitPrice("SKU-42", "VN");               // 2-String overload
~~~

On an ordinary Mockito mock, unstubbed calls reply with the default `Answer`; for the `BigDecimal` reference type in this example, the result is normally `null`. This is neither "a price of 0" nor a response from the real pricing system.

**A stub's scope** is determined by **the exact mock instance + the exact method/overload + argument conditions**. All three factors matter; two mocks of the same type do not share stubbing automatically.

## 3. Unit Test Example: One Service, Three Ways to Query Prices

Keep the SUT as a real `QuoteService` and replace `PriceCatalog` with a Mockito mock. The service exposes three clear entry points so the example can verify each overload.

~~~java
import java.math.BigDecimal;
import java.util.Objects;
import java.util.UUID;

final class QuoteService {
    private final PriceCatalog catalog;

    QuoteService(PriceCatalog catalog) {
        this.catalog = Objects.requireNonNull(catalog);
    }

    BigDecimal quoteBySku(String sku, int quantity) {
        requirePositive(quantity);
        BigDecimal price = Objects.requireNonNull(
            catalog.unitPrice(sku), "No unit price for SKU"
        );
        return price.multiply(BigDecimal.valueOf(quantity));
    }

    BigDecimal quoteById(UUID productId, int quantity) {
        requirePositive(quantity);
        BigDecimal price = Objects.requireNonNull(
            catalog.unitPrice(productId), "No unit price for ID"
        );
        return price.multiply(BigDecimal.valueOf(quantity));
    }

    BigDecimal quoteForMarket(String sku, String market, int quantity) {
        requirePositive(quantity);
        BigDecimal price = Objects.requireNonNull(
            catalog.unitPrice(sku, market), "No unit price for market"
        );
        return price.multiply(BigDecimal.valueOf(quantity));
    }

    private static void requirePositive(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
    }
}
~~~

There is only one direct dependency, `PriceCatalog`; HTTP/JDBC connections behind the interface's production implementation do not participate in the unit test below.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;
import java.util.UUID;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class QuoteServiceTest {
    @Mock PriceCatalog catalog;
    private QuoteService service;

    @BeforeEach
    void setUp() {
        service = new QuoteService(catalog);
    }

    @Test
    void skuDungOverloadString() {
        when(catalog.unitPrice("SKU-42"))
            .thenReturn(new BigDecimal("125000"));

        BigDecimal result = service.quoteBySku("SKU-42", 2);

        assertEquals(new BigDecimal("250000"), result);
    }

    @Test
    void productIdDungOverloadUUID() {
        UUID productId = UUID.fromString(
            "a3e463dd-69e2-42fb-a378-9cf72d20f458"
        );
        when(catalog.unitPrice(productId))
            .thenReturn(new BigDecimal("95000"));

        BigDecimal result = service.quoteById(productId, 3);

        assertEquals(new BigDecimal("285000"), result);
    }

    @Test
    void thiTruongDungOverloadHaiThamSo() {
        when(catalog.unitPrice(eq("SKU-42"), eq("VN")))
            .thenReturn(new BigDecimal("120000"));

        BigDecimal result = service.quoteForMarket("SKU-42", "VN", 2);

        assertEquals(new BigDecimal("240000"), result);
    }

    @Test
    void soLuongSaiKhongDuocGoiCatalog() {
        assertThrows(
            IllegalArgumentException.class,
            () -> service.quoteBySku("SKU-42", 0)
        );

        verifyNoInteractions(catalog);
    }
}
~~~

Here, the Arrange → Act → Assert organization makes it clear which stub controls which scenario. The first test stubs the `String` overload, the second stubs the `UUID` overload, and the third stubs the two-parameter overload. The tests do not need to `verify` every price lookup, because the multiplied price output is already sufficient evidence for the calculation requirement. The final test intentionally **stubs nothing** because invalid input must be blocked before calling the collaborator.

Because `QuoteService` receives the exact stubbed `catalog` via its constructor, the tests do not depend on an HTTP client or database implementation.

## 4. Why Can `any()` Cause Ambiguity?

When two single-parameter overloads take **two unrelated reference types**, Java cannot infer which overload to invoke from `any()` alone:

~~~java
import static org.mockito.ArgumentMatchers.any;

// DOES NOT COMPILE: could be unitPrice(String) or unitPrice(UUID).
// when(catalog.unitPrice(any()))
//     .thenReturn(new BigDecimal("100000"));
~~~

`any()` is a generic matcher that can infer to many types; both `String` and `UUID` are valid candidates, and neither is more specific than the other. This error comes from **Java's overload resolution** before Mockito ever handles stubbing.

The solution is to use **explicitly typed** matchers:

~~~java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyString;

// Clearly selects String overload:
when(catalog.unitPrice(anyString()))
    .thenReturn(new BigDecimal("100000"));

// Clearly selects UUID overload:
when(catalog.unitPrice(any(UUID.class)))
    .thenReturn(new BigDecimal("90000"));
~~~

The two stubs above are independent. `anyString()` has expression type `String`; `any(UUID.class)` has type `UUID`. Both typed matchers only match **non-null** values, so consider the input contract when stubbing.

If you need a generic matcher while forcing **an exact type at the call site**, you can specify a type witness:

~~~java
when(catalog.unitPrice(
    org.mockito.ArgumentMatchers.<String>any()
)).thenReturn(new BigDecimal("100000"));
~~~

`<String>any()` differs from `anyString()` in how it matches `null`: generic `any()` can match `null`, whereas `anyString()` does not. Only choose this syntax when the test intentionally accepts `null`; in new business code, it is usually better to specify valid inputs and test `null` rejection if that is a requirement.

### Comparing Matchers Across Multiple Overloads

| Stub Expression | Overload Chosen by Java | Arguments Matched by Mockito |
| --- | --- | --- |
| `unitPrice("SKU-42")` | `unitPrice(String)` | String equal to `"SKU-42"` |
| `unitPrice(anyString())` | `unitPrice(String)` | Non-null `String` |
| `unitPrice(any(UUID.class))` | `unitPrice(UUID)` | Non-null `UUID` |
| `unitPrice(ArgumentMatchers.<String>any())` | `unitPrice(String)` | Any `String` and `null` |
| `unitPrice(eq("SKU-42"), eq("VN"))` | `unitPrice(String, String)` | Exact SKU and market |
| `unitPrice(any())` | Ambiguous between `String` / `UUID` | Does not compile |

For overloads with **different parameter counts**, Java usually distinguishes them immediately by arity: `unitPrice("SKU-42", "VN")` cannot be a single-parameter overload. Still, within a single Mockito call, if a matcher is used at one position then **every argument** must use a matcher:

~~~java
// CORRECT: use matchers for both positions.
when(catalog.unitPrice(
    eq("SKU-42"),
    eq("VN")
)).thenReturn(new BigDecimal("120000"));

// INCORRECT: mixing a matcher with a literal.
// when(catalog.unitPrice(anyString(), "VN"))
//     .thenReturn(new BigDecimal("120000"));
~~~

The incorrect last line may compile, yet at runtime Mockito raises `InvalidUseOfMatchersException`. That is a matcher-usage error, **distinct from** Java failing to resolve an overload when using `any()`.

## 5. `null` and Overloads with Reference-Type Parameters

`null` carries no concrete reference type. Given `unitPrice(String)` and `unitPrice(UUID)`, the following calls are ambiguous:

~~~java
// DOES NOT COMPILE: null could bind to String or UUID.
// catalog.unitPrice(null);

// Also ambiguous if the matcher does not specify a type.
// when(catalog.unitPrice(isNull())).thenReturn(BigDecimal.ZERO);
~~~

Specify the desired overload via a cast or a typed matcher:

~~~java
import static org.mockito.ArgumentMatchers.isNull;
import static org.mockito.ArgumentMatchers.nullable;

when(catalog.unitPrice((String) null))
    .thenReturn(BigDecimal.ZERO);

when(catalog.unitPrice(isNull(UUID.class)))
    .thenReturn(new BigDecimal("1000"));
~~~

Within a single test, stub only the calls the test actually uses to avoid strict stubbing warnings. The examples above illustrate **how to select an overload**; they do not imply a null SKU or UUID is business-valid.

If you need to match **both `null` and non-null `String` values**, you can use:

~~~java
when(catalog.unitPrice(nullable(String.class)))
    .thenReturn(new BigDecimal("100000"));
~~~

Distinguish them clearly:

- `isNull(String.class)`: selects the `String` overload and matches only `null`.
- `anyString()`: selects the `String` overload and matches only **non-null** strings.
- `nullable(String.class)`: selects the `String` overload and accepts `null` or a `String` value.
- `(String) null`: selects the `String` overload and supplies a literal `null` argument without needing a matcher.

If the real API does not accept `null`, validate at the service boundary rather than widening a stub just to let an abnormal test pass.

## 6. Overloads Taking Primitives and Wrappers

Java allows overloading between a primitive type and its wrapper:

~~~java
interface BatchStatusGateway {
    String state(int batchId);
    String state(Integer batchId);
}
~~~

The two calls below hit **different overloads**:

~~~java
BatchStatusGateway batches =
    org.mockito.Mockito.mock(BatchStatusGateway.class);

when(batches.state(7))
    .thenReturn("PRIMITIVE");

when(batches.state(Integer.valueOf(7)))
    .thenReturn("WRAPPER");

String fromPrimitive = batches.state(7);                   // PRIMITIVE
String fromWrapper = batches.state(Integer.valueOf(7));    // WRAPPER
~~~

With literal `7`, Java prefers the `int` overload because of direct primitive matching. With `Integer.valueOf(7)`, the `Integer` overload is the direct match. The **static** type of the argument and method-invocation conversion rules determine the overload, not the business meaning "the same number seven".

Matchers must also have the matching type:

~~~java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyInt;

// anyInt() has type int → state(int) overload
when(batches.state(anyInt())).thenReturn("P");

// any(Integer.class) has type Integer → state(Integer) overload
when(batches.state(any(Integer.class))).thenReturn("W");
~~~

`anyInt()` matches primitive `int` values (when passed through a Mockito matcher). `any(Integer.class)` matches non-null `Integer` wrappers. When testing `state((Integer) null)`, use `isNull(Integer.class)` to select the right overload. Do not add both `int` and `Integer` overloads to an API just because a test uses them; if they do not differ semantically, that design hurts readability in both production code and unit tests.

## 7. Verification and `ArgumentCaptor` Must Also Select the Right Overload

Overload resolution applies to **every Java call**, including `verify(...)`, `ArgumentCaptor.capture()`, and `doReturn(...)` variants.

If the requirement is "look up price by ID, never fall back to SKU lookup", we can verify the routing interaction:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

UUID id = UUID.fromString(
    "a3e463dd-69e2-42fb-a378-9cf72d20f458"
);
when(catalog.unitPrice(id))
    .thenReturn(new BigDecimal("95000"));

BigDecimal result = service.quoteById(id, 2);

assertEquals(new BigDecimal("190000"), result);
verify(catalog).unitPrice(id);
verify(catalog, never()).unitPrice(
    org.mockito.ArgumentMatchers.<String>any()
);
~~~

This is an **illustrative snippet inside a test that already has `catalog` and `service` fields** from `QuoteServiceTest`. `verify(catalog).unitPrice(id)` selects the `UUID` overload; `ArgumentMatchers.<String>any()` in the last verification selects the `String` overload, even if the actual argument could be null. The rule "do not use the SKU overload" should only be verified if that routing is part of a contract you need to keep stable; otherwise, asserting the result may suffice.

When you need to inspect the ID value passed, a typed captor lets Java resolve the overload:

~~~java
import org.mockito.ArgumentCaptor;

ArgumentCaptor<UUID> idCaptor =
    ArgumentCaptor.forClass(UUID.class);

verify(catalog).unitPrice(idCaptor.capture());
assertEquals(id, idCaptor.getValue());
~~~

The captor snippet is an **alternative verification approach**, not something to add alongside `verify(catalog).unitPrice(id)` in the same test if it just repeats the same check. `ArgumentCaptor<UUID>` is useful when analyzing an argument constructed inside the SUT; if `id` is already known, `verify(catalog).unitPrice(id)` is simpler.

Do not write:

~~~java
// DOES NOT COMPILE: unclear whether String or UUID overload.
// verify(catalog).unitPrice(any());
~~~

`verify` does not resolve Java overloads for you.

## 8. `doReturn` and `BDDMockito` Do Not Eliminate Overloading Rules

When using a spy or avoiding calling a real implementation during setup, Mockito allows:

~~~java
import static org.mockito.Mockito.doReturn;

PriceCatalog spyCatalog = org.mockito.Mockito.spy(realCatalog);

// Use typed matchers/arguments to identify the overload.
doReturn(new BigDecimal("120000"))
    .when(spyCatalog)
    .unitPrice("SKU-42");
~~~

`realCatalog` in the example is an existing real `PriceCatalog` instance from the fixture. **The snippet only illustrates syntax**, without requiring a production adapter or real system calls. On a spy, `when(spyCatalog.unitPrice(...))` can invoke the real method immediately during stubbing; `doReturn(...).when(spyCatalog)...` avoids running it **during setup**. However, a spy can still run real code on other calls, so watch out for I/O.

`BDDMockito` syntax:

~~~java
import static org.mockito.BDDMockito.given;

given(catalog.unitPrice("SKU-42"))
    .willReturn(new BigDecimal("125000"));
~~~

also selects the `unitPrice(String)` overload per Java rules. Switching from `when–thenReturn` to `given–willReturn` **does not resolve ambiguity** when the argument is untyped `any()` or `null`; typed matchers or explicit casts are still required.

## 9. Limitations and Easy-to-Confuse Cases

### Do Not Stub Two Overloads with One Call

Each overloaded method has its own signature, so no `thenReturn` statement automatically "spreads" across every overload of the same name. If a test needs two branches, configure them separately:

~~~java
when(catalog.unitPrice("SKU-42"))
    .thenReturn(new BigDecimal("125000"));

when(catalog.unitPrice(
    UUID.fromString("a3e463dd-69e2-42fb-a378-9cf72d20f458")
)).thenReturn(new BigDecimal("95000"));
~~~

Do not configure every overload "just in case" in `@BeforeEach`. A test that only traverses one branch leaves unused stubs behind, causing `MockitoExtension` to raise `UnnecessaryStubbingException` or obscuring the scenario's actual intent.

### Overloading Is Not the Same as a Generic Method

`find(List<String>)` and `find(List<UUID>)` are not a valid overload pair due to *type erasure*. If an interface has a generic method `<T> T find(Class<T>, String)`, stubbing issues involve type inference and generic return types rather than overload resolution by method name alone. Analyze the actual signature and the parameters that determine type.

### Watch Out for Varargs and Overloads with Similar Parameter Counts

An API with both fixed-arity and varargs overloads can follow overload-selection rules that differ from a quick visual guess. When writing stubbing, supply full arguments, specify array types explicitly if needed, and verify the actual call. How Mockito matchers handle varargs elements versus the whole array also varies across versions. Avoid using a single untyped `any()` to match every call form.

### Same Return Type Does Not Make Overloads Identical

Two overloads both returning `BigDecimal` are still **two independent methods**. If the SUT switches from SKU lookup to UUID lookup after refactoring, a test that only stubbed SKU may receive default `null`, or hit `UnnecessaryStubbingException` under strict stubbing. That is a signal to check **routing conditions and data flow**; do not hastily loosen matchers or disable strictness to turn the test green.

### Overloaded Method Names Are Not Mock Identifiers

`mock(PriceCatalog.class, "catalogForSku")` only sets a display name on the mock for diagnostics; it does not force Mockito to pick `unitPrice(String)`. The SUT and `javac` still decide the overload from the parameters.

## 10. Common Errors and How to Fix Them

| Symptom | Common Reason | How to Fix |
| --- | --- | --- |
| Java reports *reference to unitPrice is ambiguous* | `any()`, `isNull()`, or `null` lacks enough type info across unrelated overloads | Use `anyString()`, `any(UUID.class)`, `isNull(String.class)`, or cast `(String) null`. |
| Stub returns `null` despite `thenReturn` | SUT calls a different overload, different arguments, or a different mock instance | Compare the resolved signature at both stub site and call site; verify the SUT received the right mock. |
| `InvalidUseOfMatchersException` | Mixed matchers with literals in the same call | Use `eq(...)` for remaining literal arguments. |
| `UnnecessaryStubbingException` | Stubbed an overload the test never used | Remove unused stub; configure only the branch under test. |
| `PotentialStubbingProblem` | Strict stubbing detected a call with different arguments from expectations in a related context | Check overload signature, matchers, and input data; do not immediately disable strictness. |
| `WrongTypeOfReturnValue` | `thenReturn` is incompatible with the chosen method's return type | Check method signature and return type, especially after changing overloads. |
| Verified the wrong overload | Untyped matcher or variable type did not match intent | Specify `UUID`/`String`/primitive/wrapper explicitly; prefer asserting results and verify only contractual effects. |
| Spy calls real system during stub declaration | `when(spy.method())` evaluated the real call | Use `doReturn(...).when(spy)...` when needed and consider replacing with a mock at the interface. |

**Compile-time** errors usually require fixing how the Java expression is written; errors appearing **at test runtime** usually relate to mocks, matchers, stubbing configuration, or actual SUT behavior. Separating the two phases helps diagnose issues accurately instead of randomly swapping matchers.

## 11. Practice: Stubbing the Right Overload Without Over-Verifying

Suppose `ShippingRatePort` has three methods:

~~~java
interface ShippingRatePort {
    int fee(String postalCode);
    int fee(java.util.UUID customerId);
    int fee(String postalCode, boolean express);
}
~~~

A `DeliveryService` uses this port to calculate shipping fees from inputs. Answer the following:

1. Write a stub for `fee("700000")` returning `25000`. Why does this stub not apply to `fee(customerId)`?
2. Write a stub for any non-null `UUID` returning `15000`. Why does `fee(any())` easily cause a compile error?
3. Write a stub for `fee("700000", true)` returning `40000` using `eq(...)` for both parameters.
4. If you need to stub `fee((String) null)`, which typed matcher should you use? In real business logic, what should be checked before allowing null input?
5. When `DeliveryService.totalFee(...)` already returns the right result, is it mandatory to verify every call to `ShippingRatePort`?

**Suggested Answers:**

~~~java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.ArgumentMatchers.isNull;
import static org.mockito.Mockito.when;

when(rates.fee("700000")).thenReturn(25000);
when(rates.fee(any(java.util.UUID.class))).thenReturn(15000);
when(rates.fee(eq("700000"), eq(true))).thenReturn(40000);

// Only when the scenario actively tests a null postal code:
when(rates.fee(isNull(String.class))).thenReturn(0);
~~~

These illustrative calls assume `rates` is already a Mockito mock and should be placed in **the specific tests that use each stub**, rather than configuring all of them together. The first stub applies only to the `String` overload; the second applies to the `UUID` overload; the third selects the two-parameter overload. `isNull(String.class)` disambiguates `String` from `UUID`, though accepting `null` must follow the API contract. If a test only cares about the final fee, asserting the SUT's output is usually sufficient; verify the call path only when choosing that specific overload is a business requirement worth protecting.

## 12. Checklist When Writing `when–thenReturn` for Overloads

- **Right SUT:** Is the test running the real service and isolating the right dependency port?
- **Right signature:** Did Java select the `String`, `UUID`, arity, or primitive/wrapper overload you intended?
- **Typed matchers:** Could `any()`/`null` be ambiguous? Do you need `anyString()`, `any(UUID.class)`, or `isNull(String.class)`?
- **Consistent matchers:** If a matcher is used in one call, do the remaining arguments use `eq(...)` or appropriate matchers?
- **Right mock instance:** Is the stubbed object the exact object passed to the SUT?
- **Meaningful data:** Is the `thenReturn(...)` value of the right type and meaningful for the scenario?
- **No unused stubs:** Does the test actually execute the configured overload?
- **Measured verification:** Are you verifying interactions only when overload selection or its effect is part of the contract?
- **Do not mask design flaws:** Does the API have too many hard-to-distinguish overloads? If so, consider clearer method names or specialized parameter types.

**Remember:** When declaring behavior for overloaded methods with Mockito, **Java decides the overload, and Mockito decides the response for the selected call**. Use explicit parameter types and matchers, place stubs close to each scenario, and verify the necessary business behavior. This keeps Java unit tests trustworthy, easy to diagnose, and resilient to refactoring.
