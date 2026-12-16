# any, anyInt, anyString, and Differences with Null Values

## 1. Why Are Argument Matchers Needed?

When writing unit tests with Mockito, we often need to define a mock's response based on the arguments passed by the class under test. If the value to match is already known, a concrete value can be used:

~~~java
when(prices.unitPrice("BOOK-01"))
        .thenReturn(new BigDecimal("120.00"));
~~~

Sometimes, however, a test only cares about **the data type** or a general condition: every non-null SKU string receives a sample price; every positive integer quantity is accepted; or a parameter may be null. Mockito provides **argument matchers** such as `any()`, `anyInt()`, `anyString()`, `isNull()`, `nullable(...)`, `eq(...)`, and `argThat(...)` to express those cases.

This lesson belongs to the **Argument Matchers** chapter of the **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING** module, where we practice test doubles and Mockito in Java unit tests. The focus is on understanding the exact difference between general matchers, typed matchers, and how they handle **null**.

After this lesson, you will be able to:

- Distinguish `any()` from `any(String.class)`, `anyString()`, and `nullable(String.class)`.
- Explain why `any()` can match null while typed matchers such as `anyString()` and `anyInt()` do not match null.
- Choose the right matcher for primitive and wrapper parameters.
- Combine `eq(...)` with other matchers in the same call without triggering `InvalidUseOfMatchersException`.
- Use matchers in both stubbing and verification.
- Avoid overly broad matchers that let tests miss wrong-data bugs.

## 2. What Is a Matcher and Where Does It Operate?

A matcher describes **which arguments count as matching** a mock invocation. Matchers are used in two main places:

- **Stubbing:** declaring the response when a call has matching arguments.
- **Verification:** verifying that the mock received a call whose arguments satisfy the condition.

Stubbing example:

~~~java
when(prices.unitPrice(anyString()))
        .thenReturn(new BigDecimal("120.00"));
~~~

Verification example:

~~~java
verify(prices).unitPrice(anyString());
~~~

Both state that the argument must be a string satisfying `anyString()`. Matchers do not change the SUT's behavior; they only control how Mockito recognizes arguments on mock invocations.

### 2.1. Matchers Are Not Return Data

An expression like:

~~~java
anyString()
~~~

does not mean "generate any string to use in application code." Mockito records the matcher in the stubbing/verification context and returns a dummy value so the Java expression can be invoked. Therefore, **do not use matchers as ordinary data**:

~~~java
// WRONG purpose: do not use a matcher to supply data to the SUT.
String sku = anyString();
service.quote(sku, 2);
~~~

Use real values for input data:

~~~java
String sku = "BOOK-01";
service.quote(sku, 2);
~~~

Matchers appear only inside mock calls being configured or verified, such as `when(mock.method(anyString()))` or `verify(mock).method(anyString())`.

### 2.2. Static Import Syntax

Common matchers live in `org.mockito.ArgumentMatchers`. Java examples commonly use static imports:

~~~java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.ArgumentMatchers.isNull;
import static org.mockito.ArgumentMatchers.nullable;
~~~

You can qualify them with the class name `ArgumentMatchers.anyString()`, though static imports keep examples shorter. Avoid confusing Mockito matchers with identically named methods from other libraries.

## 3. Comparison Table: any, anyString, anyInt, and null

The following table describes commonly used matchers in modern Mockito (for example, Mockito 5.x configurations):

| Matcher | What values does it match? | Does it match null? |
| --- | --- | --- |
| `any()` | Any value, without type constraint | **Yes** |
| `any(String.class)` | Object of type String | **No** |
| `anyString()` | Any String | **No** |
| `anyInt()` | Non-null int or Integer value | **No** for Integer wrapper parameter |
| `any(Integer.class)` | Integer object | **No** |
| `isNull()` | Only the null value | **Yes, only null** |
| `nullable(String.class)` | String or null | **Yes** |
| `eq("BOOK-01")` | Value equal to "BOOK-01" by equals | Matches null only if expected value is null |

The most important point: **`any()` includes null; specific type-checking matchers exclude null.** If you want to accept both a type and null, use `nullable(Type.class)` or an appropriate custom condition.

## 4. any(): General Matcher That Includes null

`any()` is the broadest matcher. It matches any argument, including null:

~~~java
interface CustomerDirectory {
    Customer findById(String customerId);
}

record Customer(String id, String name) {}

// directory is a mock of CustomerDirectory.
Customer sample = new Customer("CUS-01", "An");

when(directory.findById(any()))
        .thenReturn(sample);
~~~

After stubbing:

~~~java
assertEquals(sample, directory.findById("CUS-01"));
assertEquals(sample, directory.findById(null));
~~~

Both calls match the `any()` stub because this matcher includes null.

That can be convenient when a test wants the same response regardless of the argument, but it carries a risk: if the service accidentally passes null instead of a valid customer ID, the stub still matches and the test may miss the bug. Thus, **never pick `any()` just because it is faster to type**.

### 4.1. any(Class) Differs from any()

~~~java
when(directory.findById(any(String.class)))
        .thenReturn(sample);
~~~

`any(String.class)` matches String values, but **does not match null**. It is a *typed matcher*. The class argument tells Mockito the expected argument type while also avoiding matching null.

If you want to accept String **or** null, use:

~~~java
when(directory.findById(nullable(String.class)))
        .thenReturn(sample);
~~~

Compare the three statements:

- `any()`: any value, including null.
- `any(String.class)`: non-null String.
- `nullable(String.class)`: String or null.

## 5. anyString(): Matches Only Non-Null Strings

When the parameter is a String and the test wants to ignore its exact content while still requiring a string, use `anyString()`:

~~~java
when(directory.findById(anyString()))
        .thenReturn(sample);
~~~

Result:

~~~java
assertEquals(sample, directory.findById("CUS-01"));
assertEquals(sample, directory.findById("ANY-CUSTOMER"));
assertEquals(null, directory.findById(null));
~~~

The call with null **does not match** the `anyString()` stub. On a standard mock whose return type is `Customer`, a call without a matching stub returns the default value `null`.

Do not interpret `anyString()` as "any value convertible to String." It matches only arguments that are of type String and non-null.

### 5.1. When Should anyString Be Used?

Use it when the string's content is not the focus of the test, yet the presence of a non-null String is sufficient. For example, testing an adapter that only needs to check that the service looks up by some string key.

If **the exact SKU or customerId is part of the business contract**, use a concrete value or `eq(...)` instead of `anyString()`. Otherwise, the test can pass when the service passes the wrong ID.

## 6. anyInt(): Primitive int and Wrapper Integer

`anyInt()` matches `int` values and non-null `Integer` objects:

~~~java
interface DiscountPolicy {
    BigDecimal discountFor(Integer loyaltyPoints);
}

// policy is a mock of DiscountPolicy.
when(policy.discountFor(anyInt()))
        .thenReturn(new BigDecimal("10.00"));
~~~

Result:

~~~java
assertEquals(
        new BigDecimal("10.00"),
        policy.discountFor(100));

assertEquals(
        null,
        policy.discountFor(null));
~~~

Because the parameter is declared as `Integer`, it can accept null. However, `anyInt()` **does not match null**. The null call finds no matching stub, so the mock returns the default value for `BigDecimal`, which is null.

### 6.1. Primitives Cannot Be Null; Wrappers Can Be Null

| Parameter Type | Can accept null? | Common Matchers |
| --- | --- | --- |
| `int` | No | `anyInt()`, `eq(2)` |
| `Integer` | Yes | `anyInt()` for non-null values; `isNull()` or `nullable(Integer.class)` if null is allowed |
| `long` | No | `anyLong()`, `eq(10L)` |
| `Long` | Yes | `anyLong()` for non-null values; `isNull()` / `nullable(Long.class)` for null |
| `boolean` | No | `anyBoolean()` |
| `Boolean` | Yes | `anyBoolean()` for non-null values; `isNull()` / `nullable(Boolean.class)` for null |

With primitives, Java itself does not allow passing null. With wrappers, decide whether null is a valid input and write tests reflecting that decision.

### 6.2. Using nullable for Wrappers

If business rules allow null and you want one shared stub for both null and integers:

~~~java
when(policy.discountFor(nullable(Integer.class)))
        .thenReturn(new BigDecimal("10.00"));
~~~

Then both `discountFor(100)` and `discountFor(null)` match. If the two cases need different responses, declare two specific stubs:

~~~java
when(policy.discountFor(isNull()))
        .thenReturn(BigDecimal.ZERO);

when(policy.discountFor(anyInt()))
        .thenReturn(new BigDecimal("10.00"));
~~~

The null call receives zero; non-null Integer values receive 10.00.

## 7. isNull and nullable: Expressing null Explicitly

### 7.1. isNull(): Matches Only null

~~~java
when(directory.findById(isNull()))
        .thenReturn(new Customer("GUEST", "Guest"));
~~~

The call `findById(null)` matches; `findById("CUS-01")` does not match this stub.

`isNull()` is useful when testing a missing-data branch or an API that allows null. If null is invalid, it is usually better to test that the SUT rejects it before calling the dependency, rather than stubbing the dependency to accept null.

### 7.2. nullable(Type.class): Specified Type or null

~~~java
when(directory.findById(nullable(String.class)))
        .thenReturn(sample);
~~~

This matcher matches both:

- A non-null String, such as `"CUS-01"`.
- The null value.

It does not mean "any data type." Non-String objects do not match.

### 7.3. Distinguishing any(), isNull(), and nullable()

| Desired Condition | Matcher |
| --- | --- |
| Any value, including null | `any()` |
| Only null | `isNull()` |
| String or null | `nullable(String.class)` |
| Only non-null String | `anyString()` or `any(String.class)` |
| Non-null Integer | `anyInt()` or `any(Integer.class)` |
| Only null Integer | `isNull()` |

When you need to describe a specific case, choose the narrowest matcher that accurately expresses the contract. That helps tests catch data errors instead of inadvertently accepting any input.

## 8. eq(): Combining Concrete Values with Matchers

Suppose a pricing gateway accepts two arguments: SKU and pricing region:

~~~java
interface PriceCatalog {
    BigDecimal priceFor(String sku, String region);
}
~~~

We want to fix the SKU while not caring about the region as long as it is a non-null String:

~~~java
when(prices.priceFor(
        eq("BOOK-01"),
        anyString()))
        .thenReturn(new BigDecimal("120.00"));
~~~

Here `eq("BOOK-01")` matches the exact value; `anyString()` matches any non-null region.

**Mandatory Mockito rule:** if one parameter in an invocation uses a matcher, the remaining parameters of **that same invocation** must also use matchers.

Wrong:

~~~java
// WRONG: using a matcher for region while leaving sku as a raw value.
when(prices.priceFor(
        "BOOK-01",
        anyString()))
        .thenReturn(new BigDecimal("120.00"));
~~~

Right:

~~~java
when(prices.priceFor(
        eq("BOOK-01"),
        anyString()))
        .thenReturn(new BigDecimal("120.00"));
~~~

If you do not follow this, Mockito can throw `InvalidUseOfMatchersException`. When all parameters are fixed values and no matchers are needed, passing raw values directly is completely valid.

### 8.1. eq(null) vs. isNull()

You can use `eq(null)` to represent null in a call that already uses another matcher, though `isNull()` is usually easier to read:

~~~java
when(prices.priceFor(
        eq("BOOK-01"),
        isNull()))
        .thenReturn(new BigDecimal("100.00"));
~~~

The result applies only when SKU is BOOK-01 and region is null. This form states the intent more clearly than `eq(null)`.

## 9. argThat and Conditional Matchers

Built-in matchers cover most cases. When a specific business condition is needed, use `argThat(...)`:

~~~java
when(prices.priceFor(
        eq("BOOK-01"),
        argThat(region ->
                region != null && region.startsWith("VN-"))))
        .thenReturn(new BigDecimal("120.00"));
~~~

The stub matches only when SKU is BOOK-01 and region is a non-null string starting with `VN-`.

For primitive parameters, use specialized matchers such as `intThat(...)` instead of `argThat(...)` to avoid null-unboxing issues:

~~~java
import static org.mockito.ArgumentMatchers.intThat;

when(inventory.available(
        eq("BOOK-01"),
        intThat(quantity -> quantity > 0)))
        .thenReturn(true);
~~~

This snippet illustrates a conditional matcher for positive integers. Custom matchers should be short and readable; if an expression gets too complex, extract the condition into a named method or use a captor to inspect the argument after the call.

## 10. Running Example: Testing a Quoting Service

We combine matchers in a small service. The service receives a customer ID, SKU, and quantity, then looks up the customer, checks inventory, and fetches the regional price.

Business rules:

1. Customer ID and SKU must be non-blank strings; quantity must be greater than 0.
2. If stock is insufficient, throw `OutOfStockException`.
3. Price is looked up by SKU and the customer's region.
4. Total equals unit price multiplied by quantity.

### 10.1. Production Code

~~~java
package com.example.quote;

import java.math.BigDecimal;
import java.util.Objects;

public final class QuoteService {
    private final CustomerDirectory customers;
    private final InventoryGateway inventory;
    private final PriceCatalog prices;

    public QuoteService(
            CustomerDirectory customers,
            InventoryGateway inventory,
            PriceCatalog prices) {
        this.customers = Objects.requireNonNull(customers);
        this.inventory = Objects.requireNonNull(inventory);
        this.prices = Objects.requireNonNull(prices);
    }

    public Quote quote(String customerId, String sku, int quantity) {
        if (customerId == null || customerId.isBlank()
                || sku == null || sku.isBlank()
                || quantity <= 0) {
            throw new IllegalArgumentException("Invalid quote request");
        }

        Customer customer = Objects.requireNonNull(
                customers.findById(customerId), "Customer not found");

        int available = inventory.available(sku);
        if (available < quantity) {
            throw new OutOfStockException(sku);
        }

        BigDecimal unitPrice = Objects.requireNonNull(
                prices.priceFor(sku, customer.region()),
                "Price not found");

        return new Quote(
                customerId, sku, quantity,
                unitPrice, unitPrice.multiply(BigDecimal.valueOf(quantity)));
    }
}

record Customer(String id, String region) {}

record Quote(
        String customerId,
        String sku,
        int quantity,
        BigDecimal unitPrice,
        BigDecimal total) {}

interface CustomerDirectory {
    Customer findById(String customerId);
}

interface InventoryGateway {
    int available(String sku);
}

interface PriceCatalog {
    BigDecimal priceFor(String sku, String region);
}

final class OutOfStockException extends RuntimeException {
    OutOfStockException(String sku) {
        super("Out of stock: " + sku);
    }
}
~~~

### 10.2. Unit Tests with Matchers

~~~java
package com.example.quote;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;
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
    @Mock CustomerDirectory customers;
    @Mock InventoryGateway inventory;
    @Mock PriceCatalog prices;

    private QuoteService service;

    @BeforeEach
    void setUp() {
        service = new QuoteService(customers, inventory, prices);
    }

    @Test
    void calculatesQuoteUsingTypedAndExactMatchers() {
        Customer customer = new Customer("CUS-01", "VN-SOUTH");

        when(customers.findById(anyString())).thenReturn(customer);
        when(inventory.available(anyString())).thenReturn(10);
        when(prices.priceFor(eq("BOOK-01"), anyString()))
                .thenReturn(new BigDecimal("120.00"));

        Quote actual = service.quote("CUS-01", "BOOK-01", 2);

        assertEquals(
                new Quote(
                        "CUS-01", "BOOK-01", 2,
                        new BigDecimal("120.00"),
                        new BigDecimal("240.00")),
                actual);

        verify(prices).priceFor("BOOK-01", "VN-SOUTH");
    }

    @Test
    void rejectsInvalidInputBeforeCallingAnyDependency() {
        assertThrows(
                IllegalArgumentException.class,
                () -> service.quote(null, "BOOK-01", 2));

        verifyNoInteractions(customers, inventory, prices);
    }

    @Test
    void stopsBeforePriceLookupWhenStockIsInsufficient() {
        when(customers.findById("CUS-01"))
                .thenReturn(new Customer("CUS-01", "VN-SOUTH"));
        when(inventory.available("BOOK-01")).thenReturn(1);

        assertThrows(
                OutOfStockException.class,
                () -> service.quote("CUS-01", "BOOK-01", 2));

        verifyNoInteractions(prices);
    }
}
~~~

Analyzing the first test:

- `anyString()` allows customer ID and SKU to be non-null strings.
- `eq("BOOK-01")` keeps the SKU exact during price lookup.
- `anyString()` for pricing region accepts any region string, **but does not accept null**.
- `verify(prices).priceFor("BOOK-01", "VN-SOUTH")` verifies the SUT passes the right SKU and the actual region obtained from the customer.

If the customer's region can be null under the data contract, the `anyString()` stub will not match. In that case, a business decision is required: is null valid? If yes, use `nullable(String.class)` or `isNull()` depending on the case; if no, validate the data and report a clear error. Do not change a matcher just to make a test pass.

## 11. Matchers in verify

Matchers are not just for stubbing. They can also be used inside `verify(...)`:

~~~java
verify(customers).findById(anyString());
verify(prices).priceFor(eq("BOOK-01"), anyString());
~~~

These statements verify that the mock received a call with arguments matching the matchers. They **do not** prove that the return value or business outcome is right; separate assertions are needed.

Example checking a call with null:

~~~java
verify(directory).findById(isNull());
~~~

Or verifying a call with a String or null argument:

~~~java
verify(directory).findById(nullable(String.class));
~~~

Do not use overly broad matchers in verification if the test needs to catch wrong data. For example, `verify(prices).priceFor(anyString(), anyString())` will not catch the service passing the wrong SKU or wrong region. When values belonging to the business contract are known, concrete values are clearer.

## 12. Common Errors and How to Handle Them

| Symptom | Cause | Fix |
| --- | --- | --- |
| `anyString()` stub fails to match when argument is null | `anyString()` excludes null | Use `isNull()` for null only or `nullable(String.class)` for both |
| `anyInt()` stub fails to match null Integer | `anyInt()` matches only non-null numeric values | Use `isNull()` or `nullable(Integer.class)` if the wrapper allows null |
| `any()` lets test pass even when SUT passes null | `any()` includes null | Use a narrower matcher or concrete arguments |
| `InvalidUseOfMatchersException` | Mixing matchers with raw arguments in the same call | Use `eq(...)` for fixed arguments |
| `NullPointerException` in custom primitive matcher | `argThat` can return a dummy null that gets unboxed | Use `intThat`, `longThat`, `booleanThat` appropriately |
| Matcher unused in test | Stubbing mismatch or SUT branch did not call mock | Check actual arguments and stub only the branch under test |
| Overly broad matcher hides bugs | `any()` or `anyString()` accepts wrong data | Use `eq(...)` or conditional matchers |
| `any()` causes overload ambiguity | Java cannot infer target parameter type | Use `any(String.class)`, `anyInt()`, or an appropriately typed matcher |
| Using matchers as regular data | Mistaking dummy return values for real data | Use matchers only in stubbing/verification |

### 12.1. Overloads and Parameter Types

Suppose a mock has two overloads:

~~~java
interface SearchGateway {
    Product find(String sku);
    Product find(Integer internalId);
}
~~~

Writing `when(search.find(any()))` can be ambiguous to the compiler because Java does not know which overload to choose. Specify the type explicitly:

~~~java
when(search.find(any(String.class))).thenReturn(product);
when(search.find(any(Integer.class))).thenReturn(product);
~~~

If the parameter can be null and should also match null, use `nullable(String.class)` or `nullable(Integer.class)` on the right overload.

### 12.2. Do Not Check for null with anyString

This snippet does not check for null:

~~~java
verify(directory).findById(anyString());
~~~

If the goal is to prove the SUT called with null, write:

~~~java
verify(directory).findById(isNull());
~~~

If the goal is to prove the SUT **never calls the dependency** when the input data is null, use `verifyNoInteractions(directory)` or `verify(directory, never()).findById(any())` according to the interaction scope to check. Be careful with the second form because `any()` includes null—which is actually helpful when verifying no call occurred with any value at all.

## 13. Notes on varargs

A Java method can accept variable arguments:

~~~java
interface AuditLogger {
    void record(String event, String... tags);
}
~~~

With varargs, the compiler turns the element list into an array at the method level. Mockito 5 refined how varargs are matched; when you want to match **the entire varargs array**, use an explicitly array-typed matcher such as:

~~~java
verify(logger).record(
        eq("ORDER_CREATED"),
        any(String[].class));
~~~

The matcher `any(String[].class)` excludes null; if you need to allow a null array as well, consider `nullable(String[].class)`. If the goal is to inspect individual elements or the number of tags, use `ArgumentCaptor<String[]>` or an array-conditional matcher to express the contract accurately. Varargs behavior depends on the Mockito version; follow the API of the version locked in your build rather than extrapolating from older-version examples.

## 14. Principles for Choosing a Sufficiently Narrow Matcher

You can choose by asking:

1. **Does the exact value matter?** Use a concrete argument or `eq(value)`.
2. **Just any value, including null?** Use `any()`.
3. **Need a non-null type?** Use `anyString()`, `anyInt()`, `any(Type.class)`.
4. **Need exactly null?** Use `isNull()`.
5. **Need a specific type or null?** Use `nullable(Type.class)`.
6. **Need a complex condition?** Use `argThat(...)` or a specialized primitive matcher.
7. **Need to check multiple fields of an object created by the SUT?** Use `ArgumentCaptor` in verification instead of stuffing conditions into a matcher.

A good matcher expresses precisely what the test needs to protect. If a wrong SKU, customer ID, or quantity breaks business logic, check them accurately. If an argument's contents are outside the focus of the test, a general matcher can reduce unnecessary coupling.

## 15. Practice Exercises

### Exercise 1 — Comparing any and anyString

Create a mock `CustomerDirectory`, stub `findById(any())`, and call it with a string as well as null. Repeat with `anyString()`. Record the results and explain why the null call matches only in the first case.

### Exercise 2 — anyInt with Integer

Create a mock `DiscountPolicy.discountFor(Integer points)`. Stub `anyInt()`, call it with 100 and null. Then switch to `nullable(Integer.class)`. Predict the response in each case.

### Exercise 3 — Separating null

Stub `isNull()` to return `BigDecimal.ZERO`, and stub `anyInt()` to return a discount of 10.00. Verify that null and a non-null integer receive different responses.

### Exercise 4 — Fixing InvalidUseOfMatchersException

Write a broken stub for `priceFor(String sku, String region)` by mixing a raw string with `anyString()`. Observe the error and then fix it with `eq("BOOK-01")`.

### Exercise 5 — Spotting an Overly Broad Matcher

In `QuoteServiceTest`, replace `eq("BOOK-01")` with `anyString()`. Temporarily modify the SUT to pass the wrong SKU and see which test catches the bug. Restore the exact matcher and explain why the test protects the contract better.

### Exercise 6 — Matchers in verify

Write a verification confirming the customer ID is a non-null String; then write a verification for null. Compare `anyString()`, `isNull()`, and `nullable(String.class)`.

### Exercise 7 — Overloads

With `SearchGateway.find(String)` and `find(Integer)`, try `any()` and observe Java's ambiguity. Fix it using typed matchers.

## 16. End-of-Lesson Checklist

- [ ] Understand that matchers are used in stubbing and verification, not as ordinary input data.
- [ ] Know that `any()` also matches null.
- [ ] Know that `anyString()`, `anyInt()`, and `any(Type.class)` exclude null.
- [ ] Know that `isNull()` matches only null.
- [ ] Know that `nullable(Type.class)` matches the specified type or null.
- [ ] Distinguish primitives and wrappers, especially `int` vs. `Integer`.
- [ ] Use `eq(...)` for fixed arguments when another matcher is used in the same call.
- [ ] Use typed matchers to resolve ambiguous overloads.
- [ ] Avoid broad matchers that hide wrong-data bugs.
- [ ] Know when to use `argThat`, primitive matchers, or `ArgumentCaptor`.
- [ ] Understand varargs differences in the Mockito version in use.

**Key takeaway:** `any()` intentionally includes null; `anyString()`, `anyInt()`, and `any(Type.class)` check for non-null types. When null has business meaning, choose `isNull()` or `nullable(Type.class)` to state the intent clearly. The closer a matcher is to the contract under test, the better your unit tests can catch data bugs without coupling to implementation details.
