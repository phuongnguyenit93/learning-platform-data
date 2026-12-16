# Declaring Dependency Behavior with `when` and `thenReturn`

## 1. The Problem of the First Test

Imagine testing a Java shopping cart quoting service. This service must read the **unit price** from a product catalog and the **available stock quantity** from an inventory system. In the real application, those two data sources might live in a database or behind HTTP services. Yet when writing a **unit test** for the total-price calculation, we only want to know:

- With unit price 120.00 and order quantity 2, does the service compute the total as 240.00?
- If stock has only 1 item left while the user orders 2, does the service reject the quote?
- If input is invalid, does the service stop before touching its dependencies?

To test these cases, we need to **explicitly dictate how dependencies respond**. Mockito provides the syntax:

~~~java
when(mock.method(arguments)).thenReturn(expectedValue);
~~~

This is **stubbing**: declaring a predictable response for a call on a *mock*. It helps unit tests isolate external systems while still executing the **real logic** of the class under test (*system under test*, abbreviated **SUT**).

This lesson belongs to the **First Test** chapter in the **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING** module on test doubles and Mockito for Java unit tests. The focus is understanding and properly using `when(...).thenReturn(...)`; argument matchers, `verify`, and test double types are introduced just enough to clarify where stubbing fits in the overall workflow.

After this lesson, you will be able to:

1. Create a mock and declare a response for a value-returning method.
2. Write tests following the **Arrange – Act – Assert** pattern with JUnit 5 and Mockito.
3. Stub with the right arguments, data types, and business branches.
4. Explain default behavior when a mock call does not match any stub.
5. Distinguish **configuring responses** from **verifying results or interactions**.
6. Avoid redundant stubbing, overly broad matchers, and tests that accidentally pass due to mock default values.

## 2. What Does `when(...).thenReturn(...)` Actually Do?

Consider a `PriceCatalog` dependency with a method that returns a product's unit price:

~~~java
interface PriceCatalog {
    BigDecimal unitPrice(String sku);
}
~~~

In a unit test, we can create a mock and define its response:

~~~java
PriceCatalog catalog = mock(PriceCatalog.class);

when(catalog.unitPrice("BOOK-01"))
        .thenReturn(new BigDecimal("120.00"));
~~~

From the moment this is configured, calling `catalog.unitPrice("BOOK-01")` on **this mock** returns `BigDecimal("120.00")`. We do not need a database containing that SKU.

~~~mermaid
flowchart LR
    A["Test: when(catalog.unitPrice BOOK-01)"] --> B["Mockito records rule: BOOK-01 → 120.00"]
    C["SUT calls catalog.unitPrice BOOK-01"] --> D["Mockito finds matching stub"]
    B --> D
    D --> E["Returns 120.00 to SUT"]
    E --> F["SUT uses price to calculate total"]
~~~

We should separate three concepts:

| Concept | Role | Example |
| --- | --- | --- |
| **Mock** | Substitute object replacing a real dependency, created by Mockito | `mock(PriceCatalog.class)`, `@Mock` field |
| **Stub / stubbing** | Rule specifying what the mock returns on a matching call | `when(catalog.unitPrice("BOOK-01")).thenReturn(price)` |
| **Assertion / verification** | Checking actual behavior after the SUT runs | `assertEquals(expected, actual)`, `verify(catalog)...` |

Even though we call an object created via `mock(...)` a *mock*, using it solely to supply a fixed unit price is a **stub role** in the test. One test double can play multiple roles, and the API name alone does not dictate the test's objective.

### 2.1. The Two Halves of the Statement

~~~java
when(catalog.unitPrice("BOOK-01"))
        .thenReturn(new BigDecimal("120.00"));
~~~

- **`when(...)`** records the call on the mock and the arguments that must match. On a normal mock, this is not a call to a real product API or database.
- **`thenReturn(...)`** defines the value the mock will return when a matching call occurs.
- Declaring a stub **does not execute the SUT's method**. The SUT runs only when the test actively invokes the service.
- `thenReturn` must return a value **compatible with the method's return type**. If `unitPrice` returns `BigDecimal`, you cannot supply a `String` `"120.00"` as the replacement value.
- Arguments are matched according to Mockito rules; when given a concrete value such as `"BOOK-01"`, another SKU will not automatically receive the same price.

### 2.2. When No Stub Matches

With a mock using default configuration, Mockito typically returns **default values** based on return type: `false` for `boolean`, `0` for primitive numeric types, `null` for many reference types such as `BigDecimal`, and empty values for certain supported container types. This is **not real behavior** of the catalog or inventory.

~~~java
PriceCatalog catalog = mock(PriceCatalog.class);

BigDecimal price = catalog.unitPrice("UNKNOWN");
// With a default mock, the return value here is null.
~~~

Therefore, a mock **does not inherently know** product prices. The test must stub responses for the scenario being tested. Default values are simply Mockito's mechanism so mocks can accept calls; do not rely on them as business data.

## 3. Minimal Environment Setup

The example uses **Java 17 or higher** for `record`, **JUnit Jupiter (JUnit 5)** for writing tests, and **Mockito** for replacing dependencies. For a Gradle project using Groovy DSL, an illustrative setup is:

~~~groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    testImplementation platform('org.junit:junit-bom:5.11.4')
    testImplementation 'org.junit.jupiter:junit-jupiter'
    testImplementation 'org.mockito:mockito-junit-jupiter:5.15.2'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
~~~

The versions above are **fixed configuration examples** for consistent practice, not claims about the latest releases. `mockito-junit-jupiter` supplies `MockitoExtension` and the Mockito components needed for tests. `useJUnitPlatform()` enables Gradle to run JUnit Jupiter tests.

With the Gradle Wrapper, run all tests using:

~~~text
Windows:  .\gradlew.bat test
Linux/macOS:  ./gradlew test
~~~

The example Java files live under:

~~~text
src/
├── main/java/com/example/checkout/CheckoutService.java
└── test/java/com/example/checkout/CheckoutServiceTest.java
~~~

## 4. Production Code Under Test

We build a small `CheckoutService`. The service takes a product SKU and requested quantity, checks inventory, and fetches the unit price to compute the total.

**Business rules:**

1. SKU must not be null/blank; quantity must be greater than 0.
2. If available inventory is less than the requested quantity, report out of stock; no need to look up the price.
3. If sufficient stock exists, fetch the unit price and calculate `unitPrice × quantity`.
4. Return a quote containing SKU, quantity, unit price, and total.

Place into **`src/main/java/com/example/checkout/CheckoutService.java`**:

~~~java
package com.example.checkout;

import java.math.BigDecimal;
import java.util.Objects;

public final class CheckoutService {
    private final PriceCatalog catalog;
    private final InventoryGateway inventory;

    public CheckoutService(
            PriceCatalog catalog,
            InventoryGateway inventory) {
        this.catalog = Objects.requireNonNull(catalog);
        this.inventory = Objects.requireNonNull(inventory);
    }

    public CheckoutQuote quote(CheckoutRequest request) {
        Objects.requireNonNull(request, "request");

        if (request.sku() == null
                || request.sku().isBlank()
                || request.quantity() <= 0) {
            throw new IllegalArgumentException("Invalid checkout request");
        }

        int available = inventory.availableQuantity(request.sku());
        if (available < request.quantity()) {
            throw new OutOfStockException(request.sku());
        }

        BigDecimal unitPrice = Objects.requireNonNull(
                catalog.unitPrice(request.sku()),
                "Unit price must not be null");

        BigDecimal total = unitPrice.multiply(
                BigDecimal.valueOf(request.quantity()));

        return new CheckoutQuote(
                request.sku(), request.quantity(), unitPrice, total);
    }
}

record CheckoutRequest(String sku, int quantity) {}

record CheckoutQuote(
        String sku,
        int quantity,
        BigDecimal unitPrice,
        BigDecimal total) {}

interface PriceCatalog {
    BigDecimal unitPrice(String sku);
}

interface InventoryGateway {
    int availableQuantity(String sku);
}

final class OutOfStockException extends RuntimeException {
    OutOfStockException(String sku) {
        super("Out of stock: " + sku);
    }
}
~~~

Both dependencies are passed via the constructor:

- `InventoryGateway` could be an adapter to a real warehouse management system, yet in tests it only needs to return a deterministic integer.
- `PriceCatalog` could read from a real DB or API, yet in tests it only needs to return a deterministic `BigDecimal`.

`CheckoutService` still contains **real logic**: input validation, quantity comparison, and total calculation. We do not mock `CheckoutService`, because that is the very part we need to test.

Here `BigDecimal` prices are assumed valid and non-negative per the `PriceCatalog` contract; validating abnormal price data is a separate requirement to add when designing a production application.

## 5. The First Test: Stub Two Dependencies, Verify the Total

Place into **`src/test/java/com/example/checkout/CheckoutServiceTest.java`**:

~~~java
package com.example.checkout;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock PriceCatalog catalog;
    @Mock InventoryGateway inventory;

    @Test
    void calculatesTotalUsingStubbedPriceAndStock() {
        // Arrange: declare dependency behavior.
        when(inventory.availableQuantity("BOOK-01"))
                .thenReturn(10);

        when(catalog.unitPrice("BOOK-01"))
                .thenReturn(new BigDecimal("120.00"));

        CheckoutService service =
                new CheckoutService(catalog, inventory);

        CheckoutRequest request =
                new CheckoutRequest("BOOK-01", 2);

        // Act: run the real logic in CheckoutService.
        CheckoutQuote result = service.quote(request);

        // Assert: verify the business outcome.
        assertEquals("BOOK-01", result.sku());
        assertEquals(2, result.quantity());
        assertEquals(new BigDecimal("120.00"), result.unitPrice());
        assertEquals(new BigDecimal("240.00"), result.total());
    }

    @Test
    void rejectsOrderWhenStockIsInsufficient() {
        // Only the inventory branch matters for this test.
        when(inventory.availableQuantity("BOOK-01"))
                .thenReturn(1);

        CheckoutService service =
                new CheckoutService(catalog, inventory);

        assertThrows(
                OutOfStockException.class,
                () -> service.quote(new CheckoutRequest("BOOK-01", 2)));

        // When out of stock, the SUT must stop before looking up the price.
        verifyNoInteractions(catalog);
    }

    @Test
    void rejectsInvalidQuantityWithoutUsingDependencies() {
        // No stubs needed: validation runs before calling dependencies.
        CheckoutService service =
                new CheckoutService(catalog, inventory);

        assertThrows(
                IllegalArgumentException.class,
                () -> service.quote(new CheckoutRequest("BOOK-01", 0)));

        verifyNoInteractions(catalog, inventory);
    }
}
~~~

In the first test, the two response rules are:

~~~java
when(inventory.availableQuantity("BOOK-01")).thenReturn(10);
when(catalog.unitPrice("BOOK-01"))
        .thenReturn(new BigDecimal("120.00"));
~~~

When the SUT calls `inventory.availableQuantity("BOOK-01")`, it receives **10**. Since the customer orders **2**, execution continues to `catalog.unitPrice("BOOK-01")`, receives **120.00**, and computes **240.00**.

Roles of the annotations and helpers:

| Component | Meaning |
| --- | --- |
| `@ExtendWith(MockitoExtension.class)` | Activates Mockito in the JUnit Jupiter test lifecycle |
| `@Mock PriceCatalog catalog` | Asks Mockito to create a mock for catalog |
| `@Mock InventoryGateway inventory` | Asks Mockito to create a mock for inventory |
| `@Test` | Marks a method to be executed by JUnit Jupiter |
| `when(...).thenReturn(...)` | Declares a response for a specific mock call |
| `assertEquals(...)` | Verifies the actual computed value |
| `assertThrows(...)` | Verifies the exception type on an error branch |
| `verifyNoInteractions(...)` | Verifies a dependency is not called on a branch where business rules forbid calling it |

There is no need to `verify` all calls to `catalog` and `inventory` in the total-calculation test: the return value already reflects that the service used the stubbed data. `verifyNoInteractions(catalog)` in the insufficient-stock test has a distinct purpose because the business rule requires **stopping before looking up the price**.

### 5.1. Why Should Each Test Declare Only Needed Stubs?

In the **insufficient-stock** test, the method exits immediately after checking `availableQuantity`; it **does not** call `unitPrice`. Therefore we do not write:

~~~java
// Unnecessary in the insufficient-stock test:
when(catalog.unitPrice("BOOK-01"))
        .thenReturn(new BigDecimal("120.00"));
~~~

When running with `MockitoExtension`, strict stubbing settings typically catch unused stubs (for example, `UnnecessaryStubbingException`). Adding redundant stubs misleads readers into thinking the test needs a product price to check the out-of-stock case.

For the **zero-quantity** test, no dependency is called at all. The test does not need a single `when(...)` line.

**Principle:** declare only the data that the test branch is expected to use, placed right next to the behavior under test.

## 6. How Mockito Matches Arguments When Returning Values

The same mock can return different values depending on arguments:

~~~java
when(catalog.unitPrice("BOOK-01"))
        .thenReturn(new BigDecimal("120.00"));

when(catalog.unitPrice("PEN-02"))
        .thenReturn(new BigDecimal("15.00"));
~~~

Calling `unitPrice("BOOK-01")` receives **120.00**; calling `unitPrice("PEN-02")` receives **15.00**. If the SUT calls `unitPrice("BOOK-02")`, no rule matches, so the mock returns `null` by default for type `BigDecimal`.

Matching with concrete values makes tests easy to read:

~~~java
when(inventory.availableQuantity("BOOK-01"))
        .thenReturn(10);
~~~

In most business tests, a **specific SKU** is meaningful data. Using an overly broad matcher can allow bugs that pass the wrong SKU to go unnoticed.

### 6.1. When to Use Argument Matchers?

Mockito also supports matchers when the exact value does not matter:

~~~java
import static org.mockito.ArgumentMatchers.anyString;

when(catalog.unitPrice(anyString()))
        .thenReturn(new BigDecimal("120.00"));
~~~

This configuration matches any non-null SKU string. It can be appropriate when **the SKU value is outside the behavior the test is protecting**; however, it is less helpful if the test needs to catch the service passing the wrong product code.

When a call has **multiple parameters**, if one parameter uses a matcher, all remaining parameters of that same call must also use matchers. For example, with another interface:

~~~java
interface DiscountGateway {
    BigDecimal discountFor(String customerId, String sku);
}

// Illustration: discounts is a DiscountGateway mock.
when(discounts.discountFor(
        eq("CUST-01"),
        anyString()))
        .thenReturn(new BigDecimal("10.00"));
~~~

You must import `eq` and `anyString` from `org.mockito.ArgumentMatchers`. Mixing `eq("CUST-01")` with a raw `"BOOK-01"` in **the same call** violates matcher rules and can throw `InvalidUseOfMatchersException`.

Do not use `any()` for every parameter out of habit: when what matters in the test is **the right SKU, right customer, or right quantity**, exact values usually express the requirement better.

## 7. Returning Consecutive Values with `thenReturn`

Sometimes the SUT or test calls **the same mock method with the same arguments multiple times**. Mockito lets you declare a sequence of responses:

~~~java
when(inventory.availableQuantity("BOOK-01"))
        .thenReturn(5, 3, 1);
~~~

Example inside a test method:

~~~java
@Test
void returnsConfiguredValuesOnSuccessiveCalls() {
    when(inventory.availableQuantity("BOOK-01"))
            .thenReturn(5, 3, 1);

    assertEquals(5, inventory.availableQuantity("BOOK-01"));
    assertEquals(3, inventory.availableQuantity("BOOK-01"));
    assertEquals(1, inventory.availableQuantity("BOOK-01"));
    assertEquals(1, inventory.availableQuantity("BOOK-01"));
}
~~~

The calls return **5**, **3**, **1** in order; after exhausting the values, Mockito keeps returning **the last value** for subsequent calls matching that same rule.

The syntax is equivalent to chaining:

~~~java
when(inventory.availableQuantity("BOOK-01"))
        .thenReturn(5)
        .thenReturn(3)
        .thenReturn(1);
~~~

Use a sequence of values when **changing across calls is part of the scenario under test**. Avoid using it merely to make a test match the SUT's current internal call count: a valid refactor that changes how many times inventory is checked could break the test even though business behavior has not changed.

**Distinction from "returning by argument":** two stubs for two different SKUs describe data by *input*; one stub with multiple values describes data by *call order*. These serve two different purposes.

## 8. Common Mistakes When Learning `when` and `thenReturn`

### 8.1. Test Accidentally Passes Due to Default Values

Look at an insufficient-stock test **without** stubbing:

~~~java
// Example missing Arrange:
assertThrows(
        OutOfStockException.class,
        () -> service.quote(new CheckoutRequest("BOOK-01", 2)));
~~~

With a default mock, `inventory.availableQuantity(...)` returns `0` for `int`. The test still passes because `0 < 2`, even though we did not simulate the scenario where stock **actually has 1 unit left** as required.

Fix it by making the business data explicit:

~~~java
when(inventory.availableQuantity("BOOK-01"))
        .thenReturn(1);
~~~

Now the reader knows exactly why the order was rejected.

### 8.2. Stubbing the Wrong SKU Leads to `null` or Confusing Errors

~~~java
when(catalog.unitPrice("BOOK-01"))
        .thenReturn(new BigDecimal("120.00"));

// Yet the SUT calls catalog.unitPrice("BOOK-02").
~~~

The two calls do not match. The return value from the mock may be `null`, causing `Objects.requireNonNull(...)` in the SUT to throw `NullPointerException`.

Inspect **input data and actual arguments** before suspecting Mockito or adding `anyString()`. If the SKU is part of the contract to protect, widening the matcher just hides the bug.

### 8.3. Writing `thenReturn` with an Incompatible Type

~~~java
// unitPrice returns BigDecimal, not String.
// Wrong:
when(catalog.unitPrice("BOOK-01"))
        .thenReturn("120.00");
~~~

This is a type-mismatch error. The right way:

~~~java
when(catalog.unitPrice("BOOK-01"))
        .thenReturn(new BigDecimal("120.00"));
~~~

For currency, prefer `new BigDecimal("120.00")` or controlled `BigDecimal.valueOf(...)`. Avoid `new BigDecimal(0.1)` because binary floating-point numbers can produce unintended decimal fractions.

### 8.4. Using `when(...).thenReturn(...)` on `void` Methods

This syntax works directly only on methods with a return value. If an interface has a method:

~~~java
interface OrderNotifier {
    void notifyCustomer(String customerId);
}
~~~

You cannot write `when(notifier.notifyCustomer("CUST-01"))` because a `void` method does not produce a value expression. A `void` call on a standard mock does nothing by default. If you need to simulate an exception, use the `doThrow(...).when(...)` family:

~~~java
doThrow(new IllegalStateException("Notification unavailable"))
        .when(notifier)
        .notifyCustomer("CUST-01");
~~~

For mocks with `void` methods, you should usually check the action using `verify(notifier).notifyCustomer("CUST-01")` when that is the contract under test. That is an **interaction verification** step, distinct from stubbing responses.

### 8.5. Stubbing a Real Object or Spy Without Understanding the Impact

~~~java
// Misuse: realCatalog is a real implementation.
when(realCatalog.unitPrice("BOOK-01"))
        .thenReturn(new BigDecimal("120.00"));
~~~

`when(...)` expects a valid call on a mock or spy managed by Mockito. You cannot expect Mockito to alter methods of an ordinary Java object this way.

In addition, with a **spy**, `when(spy.method()).thenReturn(value)` can **invoke the real method right at configuration time**. If you need to stub a spy without running real code, use:

~~~java
doReturn(new BigDecimal("120.00"))
        .when(catalogSpy)
        .unitPrice("BOOK-01");
~~~

In your first tests, prefer plain mocks for external dependencies to keep the mental model simple.

### 8.6. Stubbing More Than the Test Branch Uses

If a test only checks invalid input, the SUT will throw `IllegalArgumentException` before calling inventory or catalog. Adding `when(...).thenReturn(...)` for those two dependencies has no effect there, and can raise **UnnecessaryStubbingException** under strict stubbing.

The fix is to **remove unused stubs** from the test, rather than turning on `lenient()` indiscriminately. Strict stubbing helps uncover redundant or mismatched test setup.

## 9. Distinguishing Stubbing from `verify` and `ArgumentCaptor`

Many Mockito beginners write `when(...).thenReturn(...)` and assume they have successfully tested something. In reality, that statement **only sets up response data**.

| What You Want to Say in the Test | Appropriate Tool | Phase |
| --- | --- | --- |
| When calling catalog with BOOK-01, return price 120.00 | `when(...).thenReturn(...)` | **Arrange** |
| The actual total must be 240.00 | `assertEquals(...)` | **Assert** |
| The service must call payment gateway with 240.00 | `verify(payments).charge(...)` | **Assert** |
| Want to inspect which object was actually passed to repository | `ArgumentCaptor` with `verify` | **Assert** |

For example, in a service with a `PaymentGateway` dependency having `charge(String, BigDecimal)`, stubbing can declare the response:

~~~java
when(payments.charge(
        "CUST-01", new BigDecimal("240.00")))
        .thenReturn("PAY-001");
~~~

Yet this rule **does not assert** that the SUT actually called the payment gateway. If the contract requires charging, after running the SUT you can verify:

~~~java
verify(payments).charge(
        "CUST-01", new BigDecimal("240.00"));
~~~

If the SUT constructs an `Order` and passes it to `OrderRepository.save(order)`, `ArgumentCaptor<Order>` lets you capture the passed object to assert its SKU, quantity, and total. Captors are not needed in every test: when direct arguments are already clear, `verify` with concrete values is shorter.

**Thought experiment:** if you completely remove the `service.quote(...)` call from the first test, the `when(...).thenReturn(...)` lines still only set up stubs—they never test the price multiplication. A test must run the SUT and make useful assertions to prove behavior.

## 10. Choosing Realistic Responses While Keeping Tests Simple

Stubbing should let tests run independently; it should also represent a meaningful business case. Keep three principles in mind:

**One: express data clearly.** If you want to simulate 1 item left in stock, stub `1`; do not rely on the mock's default `0`.

**Two: keep the SUT real.** We mock `PriceCatalog` and `InventoryGateway`, not `CheckoutService`. Having a test return the exact number hardcoded in a mock of the SUT itself does not prove multiplication inside the service.

**Three: verify only what the contract requires.** A total-calculation test is usually well served by asserting the total and output data. A test that exits before looking up the price may need `verifyNoInteractions(catalog)`. Avoid forcing every internal call to occur in a fixed order unless that order is a business requirement.

When a dependency performs only pure computation, has no I/O, has no shared state, and produces deterministic results, consider using the real implementation instead of a mock. `when` and `thenReturn` are most useful when controlling responses from external boundaries or non-deterministic data sources.

## 11. Practice Exercises

### Exercise 1: Change Data and Predict the Outcome

In the happy-path test, edit the stubbing:

~~~java
when(inventory.availableQuantity("BOOK-01")).thenReturn(8);
when(catalog.unitPrice("BOOK-01"))
        .thenReturn(new BigDecimal("39.90"));
~~~

Order 3 items. Before running the test, predict the total amount, then update the assertion to `119.70`. Explain why the test does not need to know where the real catalog stores its data.

### Exercise 2: Two Different SKUs

Add stubs for SKU `PEN-02` with price `15.00` and stock `20`. Call `service.quote(new CheckoutRequest("PEN-02", 4))` and verify total `60.00`. Place these stubs directly inside this test. Verify that stubs for `BOOK-01` do not automatically apply to `PEN-02`.

### Exercise 3: Out-of-Stock Branch

Stub stock as `1` and order `2`. Verify `OutOfStockException` and no interactions with `catalog`. Explain why we **do not** add a stub for unit price in this case.

### Exercise 4: Invalid-Input Branch

Pass quantity `0`. Do not declare any stubs; check for `IllegalArgumentException` and `verifyNoInteractions(catalog, inventory)`. Explain why validation must stop early.

### Exercise 5: Consecutive Responses

Write a small test for `inventory.availableQuantity("BOOK-01")` with `thenReturn(5, 3, 1)`. Call it four times and predict each result. Explain when sequential stubbing makes tests brittle during refactoring.

### Exercise 6: Fixing a Matcher Mistake

Deliberately stub the price for `"BOOK-02"` while requesting a quote for `"BOOK-01"`. Observe the error in the SUT. Fix it by using the right SKU and keeping the business assertions. Try `anyString()` only to observe the difference between a specific stub and a general stub.

## 12. Lesson Completion Checklist

- [ ] Understand that `when(mock.method(args)).thenReturn(value)` is **stubbing**.
- [ ] Created mocks using `@Mock` and enabled `MockitoExtension`.
- [ ] Made the test **execute the real `CheckoutService`**.
- [ ] Stubbed sufficient inventory and unit price for the happy-path branch.
- [ ] Wrote assertions for the total amount, not just stub declarations.
- [ ] Tested error branches and removed unused stubs.
- [ ] Understand that mocks return default values when no stub matches, and why that can hide bugs.
- [ ] Distinguished stubbing by **arguments** from stubbing by **call order**.
- [ ] Know when matchers, `verify`, or `ArgumentCaptor` are needed instead of more stubbing.

`when(...).thenReturn(...)` is a small operation that determines the quality of many Mockito unit tests. When inputs are controlled and the SUT still runs real logic, assertions can prove calculations or business rules are right; test doubles merely provide a deterministic backdrop for that check.
