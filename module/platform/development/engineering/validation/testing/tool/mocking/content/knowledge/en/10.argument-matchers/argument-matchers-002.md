# The Rule of Using Matchers for the Entire Argument List

## 1. Mockito's Core Rule

In Java unit tests, we use **Mockito** to create mocks for collaborators such as repositories, API clients, or payment gateways. An **argument matcher** determines which calls receive a stubbing or count as matching during `verify(...)`. Common matchers include `anyString()`, `anyInt()`, `eq(...)`, and `argThat(...)`.

**Mandatory rule:** if you use **a matcher** for one argument of a mock method invocation, **every other argument in that same method invocation must also be passed using a matcher**.

For example, consider a stock reservation port with three parameters:

~~~java
interface StockPort {
    boolean reserve(String sku, int quantity, String warehouse);
}
~~~

**Valid** stubbing:

~~~java
when(stock.reserve(eq("BOOK-7"), anyInt(), eq("HCM")))
    .thenReturn(true);
~~~

**Invalid** stubbing:

~~~java
// WRONG: anyInt() is used, but "BOOK-7" and "HCM" are literals.
when(stock.reserve("BOOK-7", anyInt(), "HCM"))
    .thenReturn(true);
~~~

The invalid snippet can **compile**, but Mockito throws `InvalidUseOfMatchersException` at runtime because the number of recorded matchers does not match the arguments of the call. The message usually looks like *3 matchers expected, 1 recorded* in the context of this three-parameter call.

**How to fix it:** keep exact conditions with `eq(...)` and use a matcher for the parameter that needs to accept multiple values:

~~~java
when(stock.reserve(eq("BOOK-7"), anyInt(), eq("HCM")))
    .thenReturn(true);
~~~

The rule applies per **specific method invocation**, not forcing every other method call in the test to use matchers. If **no matchers are used at all**, passing all concrete values is valid:

~~~java
when(stock.reserve("BOOK-7", 2, "HCM"))
    .thenReturn(true);  // VALID: all are concrete values.
~~~

## 2. Why Must Matchers Be Used for All Arguments?

Mockito stores matcher information through a matcher-registration mechanism during Java expression evaluation. Methods like `anyInt()` or `eq("HCM")` **do not return a predicate object passed directly as a method parameter**. They register the matching condition and return a type-compatible dummy value so the Java expression can compile.

When the mock call runs, Mockito pops the registered matchers and matches them against the argument list. If one parameter uses a matcher while others are passed directly as literals, Mockito cannot treat that as a complete matcher list for the invocation. It detects the invalid configuration and throws an exception.

Visualizing a three-argument call:

| Position | Wrong: mixing literals and matcher | Right: every position is a matcher |
| --- | --- | --- |
| `sku` | `"BOOK-7"` | `eq("BOOK-7")` |
| `quantity` | `anyInt()` | `anyInt()` |
| `warehouse` | `"HCM"` | `eq("HCM")` |
| Result | `InvalidUseOfMatchersException` | Valid stubbing or verification |

This is a Mockito rule, **not a Java syntax rule**; therefore the error typically appears only when running the test. Furthermore, matchers must be used directly in a context Mockito supports, such as `when(mock.method(...))`, `verify(mock).method(...)`, or `doReturn(...).when(mock).method(...)`. Never precompute a matcher's return value into a variable to pass later.

## 3. Self-Contained JUnit 5 Example: Verifying Exact SKU, Quantity, and Warehouse

Consider an ordering feature: `CheckoutService` confirms an order only when `StockPort.reserve(...)` succeeds. If the quantity is invalid, the service must reject it before calling the warehouse. **The service is the real object under test**, while `StockPort` is a mock.

The example uses Java 17, JUnit Jupiter, and Mockito. With Maven, the test dependencies can be:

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

These are pinned illustrative versions; real projects should follow the versions managed by their build and use a test runner supporting JUnit Platform.

Create `src/test/java/demo/AllArgumentsMatcherTest.java`:

~~~java
package demo;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class AllArgumentsMatcherTest {

    record CheckoutRequest(String sku, int quantity, String warehouse) {}

    interface StockPort {
        boolean reserve(String sku, int quantity, String warehouse);
    }

    static final class CheckoutService {
        private final StockPort stock;

        CheckoutService(StockPort stock) {
            this.stock = stock;
        }

        String checkout(CheckoutRequest request) {
            if (request.quantity() <= 0) {
                throw new IllegalArgumentException(
                    "Quantity must be greater than 0");
            }
            boolean reserved = stock.reserve(
                request.sku(), request.quantity(), request.warehouse());
            if (!reserved) {
                throw new IllegalStateException("Insufficient stock");
            }
            return "CONFIRMED";
        }
    }

    @Mock
    StockPort stock;

    @Test
    void allowsValidOrderAndPassesCorrectArguments() {
        // Arrange: matchers for all three parameters of reserve.
        when(stock.reserve(eq("BOOK-7"), anyInt(), eq("HCM")))
            .thenReturn(true);
        CheckoutService service = new CheckoutService(stock);

        // Act: execute real logic.
        String result = service.checkout(
            new CheckoutRequest("BOOK-7", 2, "HCM"));

        // Assert: both result and data sent to stock are correct.
        assertEquals("CONFIRMED", result);
        verify(stock).reserve(eq("BOOK-7"), eq(2), eq("HCM"));
    }

    @Test
    void rejectsInvalidQuantityWithoutCallingStock() {
        CheckoutService service = new CheckoutService(stock);

        assertThrows(IllegalArgumentException.class,
            () -> service.checkout(
                new CheckoutRequest("BOOK-7", 0, "HCM")));

        verifyNoInteractions(stock);
    }

    @Test
    void rejectsOrderWhenReservationFails() {
        // No matchers used: all concrete arguments are valid.
        when(stock.reserve("BOOK-7", 9, "HCM"))
            .thenReturn(false);
        CheckoutService service = new CheckoutService(stock);

        assertThrows(IllegalStateException.class,
            () -> service.checkout(
                new CheckoutRequest("BOOK-7", 9, "HCM")));

        verify(stock).reserve("BOOK-7", 9, "HCM");
    }
}
~~~

Reading the three tests by behavior:

1. **Successful order:** `when(...)` allows any `int` quantity in the stub while keeping SKU and warehouse fixed; `verify(...)` then verifies the exact quantity `2` passed by the service. Matcher conditions in stubbing and verification **do not have to be identical**.
2. **Invalid quantity:** the service rejects the request before reaching stock; `verifyNoInteractions(stock)` confirms no call went through this port.
3. **Warehouse rejects:** passing all concrete arguments is valid in `when(...)` and `verify(...)`; `eq(...)` is not needed when no matcher is used in that call.

Run in a Maven project configured with a JUnit Jupiter–compatible Surefire plugin:

~~~powershell
mvn -Dtest=AllArgumentsMatcherTest test
~~~

Expected output for the example code is **3 tests run, 0 failures, 0 errors**. Making `StockPort` a mock keeps the unit test from opening a real database connection; a separate integration test proves that the inventory adapter honors the real contract.

## 4. `eq(...)`: Keeping Fixed Values in a Call with Matchers

`eq(expected)` is a matcher that checks **equality via `equals(...)` semantics** for objects, or value equality for primitives. It fits when some arguments must be exact while others stay flexible:

~~~java
when(stock.reserve(eq("BOOK-7"), anyInt(), eq("HCM")))
    .thenReturn(true);

verify(stock).reserve(eq("BOOK-7"), eq(2), eq("HCM"));
~~~

You can also pass **all** concrete values without any matchers:

~~~java
verify(stock).reserve("BOOK-7", 2, "HCM");
~~~

Pick whichever is clearest for the test's intent. If you need to verify **the exact same instance** rather than equality via `equals`, Mockito provides `same(instance)`, though use it only when object identity is genuinely part of the contract.

## 5. From `any()` to Typed Matchers and `null` Handling

Different matchers have different semantics. Choosing the right one helps the test reflect valid inputs:

| Matcher | Typical Scope | Notes |
| --- | --- | --- |
| `any()` | Any reference argument, possibly including `null`. | Very broad; sometimes hides wrong-data bugs. |
| `anyString()` | Non-`null` string. | Does not match `null`. |
| `anyInt()` | Any `int` value, or non-`null` `Integer`. | For `Integer`, does not match `null`. |
| `any(MyType.class)` | Non-`null` instance of `MyType`. | Checks type and excludes `null`. |
| `eq(value)` | Value equal to `value`. | Useful when combined with other matchers. |
| `isNull()`, `notNull()` | `null` or non-`null` value. | Used for reference parameters. |
| `nullable(MyType.class)` | `null` or an instance of `MyType`. | Use only when `null` is genuinely part of the contract. |
| `argThat(predicate)` | Custom condition for a reference parameter. | Predicate should handle `null` safely. |

Example of a port with an **optional** campaign code:

~~~java
interface DiscountPort {
    boolean eligible(String sku, String campaignCode);
}

DiscountPort discounts = mock(DiscountPort.class);

when(discounts.eligible(eq("BOOK-7"), isNull()))
    .thenReturn(true);

when(discounts.eligible(eq("BOOK-8"), nullable(String.class)))
    .thenReturn(false);
~~~

Here **both arguments** in each stubbing call are matchers. `isNull()` fits when targeting the exact case with no campaign code; `nullable(String.class)` fits when matching both `null` and strings. If the contract forbids `null`, do not use a matcher that accepts `null` out of convenience.

For a method with only **one parameter**, a single matcher suffices because it covers the entire parameter list:

~~~java
when(repository.findById(anyString())).thenReturn(user);
~~~

The snippet above illustrates syntax; it assumes `repository` and `user` are declared in a test with a matching port.

## 6. `argThat(...)` and Primitive Matchers

`argThat(...)` fits when the input condition carries business meaning—for example, an SKU belonging to a certain category:

~~~java
when(stock.reserve(
        argThat(sku -> sku != null && sku.startsWith("BOOK-")),
        intThat(quantity -> quantity > 0 && quantity <= 10),
        eq("HCM")))
    .thenReturn(true);
~~~

Here `argThat(...)` checks the string prefix, `intThat(...)` checks that the quantity is within range, and `eq(...)` fixes the warehouse. **All three arguments** of `reserve` use matchers.

For primitive `int` parameters, prefer primitive-specific matchers like `intThat(...)` when a predicate is needed. Some untyped uses of `argThat(...)` can return a dummy `null` that Java **unboxes** to `int`, causing a `NullPointerException` during stub setup rather than testing the business case.

A complex predicate can make tests brittle by checking properties unrelated to the contract. If you only need to verify `quantity == 2`, `eq(2)` is clearer than `intThat(q -> q == 2)`.

## 7. The Rule Also Applies to `verify`, `never`, and Captors

Not just `when(...)`—all interaction-verification calls using matchers follow the same rule:

~~~java
// VALID: all arguments are matchers.
verify(stock).reserve(eq("BOOK-7"), anyInt(), eq("HCM"));

// VALID: verifies no call matched all three conditions.
verify(stock, never())
    .reserve(eq("BOOK-7"), anyInt(), eq("HCM"));

// INVALID: only the first argument is a matcher, the next two are literals.
// verify(stock).reserve(eq("BOOK-7"), 2, "HCM");
~~~

`ArgumentCaptor.capture()` also participates in matcher registration. When using a captor for one argument, the other arguments in the same call need `eq(...)` or an appropriate matcher:

~~~java
ArgumentCaptor<String> skuCaptor =
    ArgumentCaptor.forClass(String.class);

verify(stock).reserve(
    skuCaptor.capture(), eq(2), eq("HCM"));

assertEquals("BOOK-7", skuCaptor.getValue());
~~~

The captor snippet is an **alternative** to the verification in the success test—you do not need both in the same test if you only want to verify one interaction. For data requiring multiple property checks (such as an `Order` object), a captor is more helpful; for a single specific string, `eq("BOOK-7")` is usually enough.

`InOrder.verify(...)`, `BDDMockito.then(mock).should()`, and `doReturn(...).when(mock).method(...)` also use the matcher mechanism when taking arguments; there is no special "mixed literal" exception for these forms.

## 8. Misuses of Matchers Beyond Mixing Arguments

### Do Not Store Matcher Results to Use as Real Data

~~~java
// WRONG: anyString() does not generate a valid random SKU.
// String sku = anyString();
// CheckoutRequest request = new CheckoutRequest(sku, 2, "HCM");
~~~

Matchers only make sense inside the call that Mockito is stubbing or verifying. Using them to construct data for the real service is a misuse, because matcher methods return dummy values and leave matching state registered in the wrong place.

### Do Not Use Matchers as Return Values

~~~java
// WRONG: anyString() is not a value for the mock to return to the app.
// when(mockedLabel.get()).thenReturn(anyString());
~~~

`thenReturn(...)` needs a **concrete test value** of the right type, such as `"BOOK-7"`. Matchers belong in the **parameters of the stubbed call**, not in place of return data.

### Do Not Let Literals Be Replaced by Overly Broad Matchers

~~~java
when(stock.reserve(anyString(), anyInt(), anyString()))
    .thenReturn(true);
~~~

This snippet is valid Mockito, yet it may be **too broad**: if the service sends the wrong warehouse or SKU, the stub still returns success. Keep `eq("HCM")` or `eq("BOOK-7")` when those values belong to the contract under test. You can use `verify(...)` to confirm the actual data sent across the boundary.

## 9. Diagnosing `InvalidUseOfMatchersException`

When encountering `org.mockito.exceptions.misusing.InvalidUseOfMatchersException`, check:

1. **Count the parameters of the mock call** being stubbed or verified. Does any matcher appear in that call?
2. If a matcher is present, are **all parameters** of that exact call wrapped with matchers? For literals that must stay exact, use `eq(...)`.
3. Was a matcher called **outside** `when`, `verify`, or a supported Mockito construct—for example, when constructing a real request or passing data to `thenReturn`?
4. Is there a method overload or `varargs` confusion? For overloads, typed matchers help the compiler pick the right method. For `varargs`, element-by-element vs. whole-array matching depends on the matcher type and Mockito version; structure the stub according to the invoked signature.
5. Was `argThat(...)` used for a primitive and hitting `null` unboxing? Review specialized matchers like `intThat(...)`.

Example converting invalid to valid:

~~~java
// Wrong: 3 parameters, but only 1 matcher recorded.
// when(stock.reserve("BOOK-7", anyInt(), "HCM"))
//     .thenReturn(true);

// Right: all 3 parameters use matchers.
when(stock.reserve(eq("BOOK-7"), anyInt(), eq("HCM")))
    .thenReturn(true);

// Also right: no matchers at all.
when(stock.reserve("BOOK-7", 2, "HCM"))
    .thenReturn(true);
~~~

`InvalidUseOfMatchersException` differs from `Wanted but not invoked` (no matching call occurred at verify time) and `PotentialStubbingProblem` (a call did not match a stub under certain strictness settings). Do not fix matcher errors by disabling strict stubbing; fix how matchers are passed in the call.

## 10. Testing Interactions Just Enough to Avoid Brittle Tests

The all-arguments matcher rule ensures Mockito understands the matching criteria, but **it does not guarantee the criteria are business-correct**. A good test identifies which values truly matter:

- **Values that must be exact:** item codes, user IDs, source warehouses, amounts, or permissions. Use `eq(...)`, all literals, or a captor for complex objects.
- **Values that may vary yet must be valid:** generated IDs, quantities within bounds, or objects satisfying a rule. Use `anyXxx()` or `argThat(...)` with a clear condition.
- **Interactions worth verifying:** saving the right data on success, sending no notification on failure, or bounding invocation counts if the contract limits them.
- **Details not worth locking into tests:** getters, internal helpers, purely structural calls, or ordering that is not part of the contract. Avoid verifying every interaction just to increase assertion counts.

When real adapters have their own validation, transactions, or protocols, mocks only prove **the service's behavior under test-constructed assumptions**. To verify real repositories, databases, or HTTP clients, appropriate integration tests are still required; syntactically valid matchers do not replace contract testing.

## 11. Practice Exercises

Using `AllArgumentsMatcherTest`, try the following experiments individually:

1. In the success test, change the stub to `stock.reserve("BOOK-7", anyInt(), "HCM")` and rerun. Explain why Mockito reports an error. Restore it using `eq("BOOK-7")` and `eq("HCM")`.
2. Replace `anyInt()` with `eq(2)`; the test with quantity 2 still passes. Change the request to quantity 3 and observe the difference between **not matching the stub** and **matching while the warehouse rejects**.
3. Try `anyString()` for the warehouse and change `"HCM"` to `"DN"`. The stub may still succeed. Choose a better matcher so the test catches a wrong warehouse if that is a business requirement.
4. Write a new test using `argThat(s -> s != null && s.startsWith("BOOK-"))` for SKU, `intThat(n -> n > 0)` for quantity, and `eq("HCM")` for warehouse. Ensure all three parameters have matchers.
5. Try `ArgumentCaptor<String>` instead of `eq("BOOK-7")` in `verify`, keeping the other two parameters as `eq(...)`. Assert that the captured value has the expected SKU.

**Key takeaway:** **if one argument uses a matcher, every other argument in that same mock call must also use a matcher**. `eq(...)` keeps literals exact when combined with `anyXxx()` or `argThat(...)`; using all literals is also completely valid. While applying this rule to `when`, `verify`, and `ArgumentCaptor`, continue choosing matching conditions based on the business contract so unit tests remain clear, accurate, and resilient to refactoring.
