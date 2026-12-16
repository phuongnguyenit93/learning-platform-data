# Injecting Mocks via Test Parameters with MockitoExtension

## 1. Why Inject Mocks via Parameters?

When testing a Java service, we often need to replace dependencies such as a repository, payment gateway, or inventory system with **test doubles**. Mockito lets you create mocks with `Mockito.mock(...)` or declare `@Mock` fields. Another very useful approach with **JUnit Jupiter (JUnit 5)** is declaring `@Mock` directly on **test method parameters**:

~~~java
@ExtendWith(MockitoExtension.class)
class OrderServiceTest {
    @Test
    void placesOrder(@Mock PaymentGateway payments) {
        // MockitoExtension provides the PaymentGateway mock here.
    }
}
~~~

In the example above, JUnit Jupiter invokes the test method, while `MockitoExtension` takes responsibility for supplying the `payments` object via the **ParameterResolver** mechanism. The test author does not need to call `mock(PaymentGateway.class)` manually for that parameter.

This lesson belongs to the **Mock Creation** chapter of the **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING** module, where we practice distinguishing mock, stub, fake, and spy and using Mockito to isolate dependencies in Java unit tests. The focus here is **initializing and passing mocks into test methods**, especially the relationship between `@Mock` parameters, `MockitoExtension`, JUnit's lifecycle, and passing mocks into the **system under test (SUT)**.

After this lesson, you will be able to:

1. Configure JUnit Jupiter and Mockito for parameter-based mock injection.
2. Declare `@Mock` on `@Test` and `@BeforeEach` parameters.
3. Understand how passing a mock into a **test method** differs from passing a mock into the SUT's constructor.
4. Write stubbing, assertions, and verification consistently against the **exact mock object**.
5. Avoid confusing mocks of the same type supplied in different methods.
6. Choose between `@Mock` fields, `@Mock` parameters, and `mock(...)` according to the test's real needs.

## 2. How It Works: JUnit Jupiter and MockitoExtension

JUnit Jupiter allows an **extension** to supply values for test and lifecycle method parameters. `MockitoExtension` integrates Mockito with JUnit Jupiter: it supports creating mocks for fields and parameters annotated with `@Mock`, while managing the lifecycle and validating stubbing usage.

~~~mermaid
sequenceDiagram
    participant JUnit as JUnit Jupiter
    participant Ext as MockitoExtension
    participant Test as @Test method
    participant SUT as OrderService

    JUnit->>Ext: Resolve @Mock parameters
    Ext-->>JUnit: InventoryPort, PriceCatalog, PaymentGateway mocks
    JUnit->>Test: Invoke test with supplied mocks
    Test->>Test: when(...).thenReturn(...)
    Test->>SUT: new OrderService(the mocks)
    Test->>SUT: place(request)
    SUT-->>Test: OrderReceipt or exception
    Test->>Test: assertEquals / assertThrows / verify
    Ext-->>JUnit: Validate stubbing after test
~~~

Example declaration:

~~~java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class ExampleTest {
    @Test
    void example(@Mock PriceCatalog catalog) {
        // catalog is a mock supplied by the extension.
    }
}
~~~

Points to remember:

- `@ExtendWith(MockitoExtension.class)` registers the extension on the test class.
- `@Mock` on a **parameter** marks the argument for which the extension needs to create a mock.
- JUnit calls the resolver to obtain the value before executing the method; you do not pass arguments manually.
- Giving a parameter the same variable name as a field **does not make the mocks the same instance**.
- Mockito only replaces the behavior of **mocked dependencies**. The SUT instantiated by the test still runs its real code.
- A parameter missing `@Mock` is not automatically supplied by Mockito just because it has an interface type; if no extension can resolve it, JUnit may report `ParameterResolutionException`.

**Distinguish two levels of dependency injection:**

1. **JUnit → test method:** `MockitoExtension` creates and supplies a mock for the `@Mock` parameter.
2. **Test method → SUT:** the test itself uses the received mock to call the constructor or setter of the class under test.

These two actions do not replace each other. `@Mock` on a `@Test` parameter **does not** cause an already-created `OrderService` to swap its dependencies.

## 3. Preparing JUnit 5 and Mockito

Use **Java 17 or higher**, JUnit Jupiter, and Mockito with its JUnit Jupiter integration module. With Gradle Groovy DSL, an example configuration is:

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

The versions listed here are a **fixed example version set for practice**, not claims about the latest release. `mockito-junit-jupiter` supplies `MockitoExtension` and the Mockito components needed for the example; `useJUnitPlatform()` tells Gradle to run Jupiter tests.

File layout:

~~~text
src/
├── main/java/com/example/orders/OrderService.java
└── test/java/com/example/orders/OrderServiceTest.java
~~~

The examples share the `com.example.orders` package; this allows records and interfaces to be declared package-private in the same Java file to keep the lesson compact. In a real project, you can separate each interface or record into its own file per your architecture.

Run tests with Gradle Wrapper:

~~~powershell
# Windows PowerShell, at the project root
.\gradlew.bat test --tests "com.example.orders.OrderServiceTest"
~~~

~~~bash
# macOS/Linux
./gradlew test --tests 'com.example.orders.OrderServiceTest'
~~~

You can also run `@Test` methods directly in an IDE once the IDE has imported the Gradle project and recognizes JUnit Jupiter.

## 4. Writing an Order Service as the Object Under Test

The illustrative service does three things: checks stock, looks up unit price, and then requests payment. The three collaborators are suitable boundaries for mocks because unit tests do not need a real network or database.

Business rules:

- The request must have a customer ID, SKU, and positive quantity.
- If out of stock, stop before fetching prices or requesting payment.
- If in stock, compute `total = unitPrice × quantity`.
- Payment is requested with the exact customer ID and total; return a receipt containing the transaction ID.

Place in **`src/main/java/com/example/orders/OrderService.java`**:

~~~java
package com.example.orders;

import java.math.BigDecimal;
import java.util.Objects;

public final class OrderService {
    private final InventoryPort inventory;
    private final PriceCatalog prices;
    private final PaymentGateway payments;

    public OrderService(
            InventoryPort inventory,
            PriceCatalog prices,
            PaymentGateway payments) {
        this.inventory = Objects.requireNonNull(inventory);
        this.prices = Objects.requireNonNull(prices);
        this.payments = Objects.requireNonNull(payments);
    }

    public OrderReceipt place(OrderRequest request) {
        Objects.requireNonNull(request, "request");

        if (request.customerId() == null
                || request.customerId().isBlank()
                || request.sku() == null
                || request.sku().isBlank()
                || request.quantity() <= 0) {
            throw new IllegalArgumentException("Invalid order request");
        }

        if (!inventory.hasStock(
                request.sku(), request.quantity())) {
            throw new OutOfStockException(request.sku());
        }

        BigDecimal unitPrice = Objects.requireNonNull(
                prices.unitPrice(request.sku()), "Unit price is required");

        BigDecimal total = unitPrice.multiply(
                BigDecimal.valueOf(request.quantity()));

        String paymentId = Objects.requireNonNull(
                payments.charge(request.customerId(), total),
                "Payment id is required");

        return new OrderReceipt(
                request.sku(), request.quantity(), total, paymentId);
    }
}

record OrderRequest(String customerId, String sku, int quantity) {}

record OrderReceipt(
        String sku,
        int quantity,
        BigDecimal total,
        String paymentId) {}

interface InventoryPort {
    boolean hasStock(String sku, int quantity);
}

interface PriceCatalog {
    BigDecimal unitPrice(String sku);
}

interface PaymentGateway {
    String charge(String customerId, BigDecimal total);
}

final class OutOfStockException extends RuntimeException {
    OutOfStockException(String sku) {
        super("Out of stock: " + sku);
    }
}
~~~

This is an **orchestration** example for learning unit testing, not yet a production payment flow. In a real system, checking/reserving inventory, handling payment failures, and recording orders require dedicated consistency, compensation, and concurrency controls.

Design point to note: `OrderService` accepts its dependencies via constructor. Thus we can pass mocks created from test parameters directly into the service without modifying production code.

## 5. Primary Usage: `@Mock` Directly on `@Test` Parameters

Create **`src/test/java/com/example/orders/OrderServiceTest.java`**:

~~~java
package com.example.orders;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class OrderServiceTest {
    @Test
    void chargesCorrectTotalWhenStockIsAvailable(
            @Mock InventoryPort inventory,
            @Mock PriceCatalog prices,
            @Mock PaymentGateway payments) {

        // Arrange: every mock needed for this test is right in the parameters.
        when(inventory.hasStock("BOOK-01", 2)).thenReturn(true);
        when(prices.unitPrice("BOOK-01"))
                .thenReturn(new BigDecimal("25.00"));
        when(payments.charge("CUST-01", new BigDecimal("50.00")))
                .thenReturn("PAY-17");

        OrderService service =
                new OrderService(inventory, prices, payments);

        // Act: run OrderService's real logic.
        OrderReceipt receipt = service.place(
                new OrderRequest("CUST-01", "BOOK-01", 2));

        // Assert: price × quantity, payment ID, and business effect.
        assertEquals(
                new OrderReceipt(
                        "BOOK-01", 2,
                        new BigDecimal("50.00"), "PAY-17"),
                receipt);

        verify(payments).charge(
                "CUST-01", new BigDecimal("50.00"));
    }

    @Test
    void doesNotReadPriceOrChargeWhenOutOfStock(
            @Mock InventoryPort inventory,
            @Mock PriceCatalog prices,
            @Mock PaymentGateway payments) {

        // Explicitly stub false even though boolean defaults to false.
        when(inventory.hasStock("BOOK-01", 2)).thenReturn(false);

        OrderService service =
                new OrderService(inventory, prices, payments);

        assertThrows(
                OutOfStockException.class,
                () -> service.place(
                        new OrderRequest("CUST-01", "BOOK-01", 2)));

        verify(inventory).hasStock("BOOK-01", 2);
        verifyNoInteractions(prices, payments);
    }

    @Test
    void invalidQuantitySkipsEveryDependency(
            @Mock InventoryPort inventory,
            @Mock PriceCatalog prices,
            @Mock PaymentGateway payments) {

        // No stubbing needed because the service stops at validation.
        OrderService service =
                new OrderService(inventory, prices, payments);

        assertThrows(
                IllegalArgumentException.class,
                () -> service.place(
                        new OrderRequest("CUST-01", "BOOK-01", 0)));

        verifyNoInteractions(inventory, prices, payments);
    }
}
~~~

### 5.1. What Happens When the Test Runs?

For `chargesCorrectTotalWhenStockIsAvailable`:

1. JUnit Jupiter discovers the `@Test` method.
2. `MockitoExtension` creates **three separate mocks** for the three `@Mock` parameters.
3. JUnit invokes the test with those mocks.
4. The test uses `when(...).thenReturn(...)` to declare responses.
5. The test manually passes the mocks into `new OrderService(inventory, prices, payments)`.
6. The SUT runs real logic; dependencies return stubbed values.
7. The test `assertEquals` the receipt and `verify` the amount sent to the payment gateway.

For each test method, mocks are created for that execution; there is no reason to share stubbing data across tests. Having parameters named `inventory` in two methods **does not mean** they share a mock.

### 5.2. Why Place Mocks in Parameters?

When reading a test method, you immediately see **which dependencies** the test needs. In the example, everything related to a scenario sits in one place: required mocks, stubs, SUT, behavior, and assertions.

This style is especially useful when each test method needs a different set of dependencies or when you want to scope mocks to **method scope**. It also avoids creating too many `@Mock` fields at the top of the class that only a few tests actually use.

There is no requirement to use parameters for every test; `@Mock` fields remain a valid choice, especially when many tests share dependencies and have a sensible `@BeforeEach`.

### 5.3. Why Does the Out-of-Stock Test Still Stub `false`?

Mockito returns `false` by default for a mock method returning `boolean` when no stub matches. If you omit:

~~~java
when(inventory.hasStock("BOOK-01", 2)).thenReturn(false);
~~~

the out-of-stock test might still pass, yet the reason would be the **mock's default value**, not an explicitly declared scenario. Stubbing `false` shows that the test intentionally simulates being out of stock. This reduces the risk of a test passing accidentally due to an incomplete Arrange section.

## 6. Injecting `@Mock` into `@BeforeEach`

`MockitoExtension` also supports injecting mocks via parameters of **lifecycle methods** like `@BeforeEach`. When multiple tests share the same service structure, you can create the SUT in setup and store references needed later in fields of the test class.

An alternative to the previous example (placed in a separate test file in the same package) is:

~~~java
package com.example.orders;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class BeforeEachInjectionTest {
    private OrderService service;
    private InventoryPort inventory;
    private PriceCatalog prices;
    private PaymentGateway payments;

    @BeforeEach
    void setUp(
            @Mock InventoryPort inventory,
            @Mock PriceCatalog prices,
            @Mock PaymentGateway payments) {

        this.inventory = inventory;
        this.prices = prices;
        this.payments = payments;
        this.service = new OrderService(
                inventory, prices, payments);
    }

    @Test
    void chargesCorrectAmount() {
        when(inventory.hasStock("PEN-02", 3)).thenReturn(true);
        when(prices.unitPrice("PEN-02"))
                .thenReturn(new BigDecimal("10.00"));
        when(payments.charge("CUST-01", new BigDecimal("30.00")))
                .thenReturn("PAY-18");

        OrderReceipt receipt = service.place(
                new OrderRequest("CUST-01", "PEN-02", 3));

        assertEquals(new BigDecimal("30.00"), receipt.total());
        verify(payments).charge(
                "CUST-01", new BigDecimal("30.00"));
    }
}
~~~

**Decisive point:** the mocks injected into `setUp` were saved into `this.inventory`, `this.prices`, and `this.payments`. Thus the test method and the SUT both use **those exact instances**.

Do not put all stubbing for every branch inside `@BeforeEach` out of habit. For instance, an invalid-data test never calls inventory, prices, or payments; if shared setup stubs all three, Mockito may report **UnnecessaryStubbingException**. Let `@BeforeEach` handle creating the SUT, and put differing stubbing data in individual test methods.

## 7. Common Pitfall: Mocks in `@BeforeEach` and `@Test` Are Two Different Objects

This error is specific to **parameter-based mock injection**. Look at this approach:

~~~java
// Error illustration: this snippet should not be used in real tests.
private OrderService service;

@BeforeEach
void setUp(
        @Mock InventoryPort inventory,
        @Mock PriceCatalog prices,
        @Mock PaymentGateway payments) {
    service = new OrderService(inventory, prices, payments);
}

@Test
void wrongMockIsConfigured(
        @Mock InventoryPort inventory) {
    when(inventory.hasStock("BOOK-01", 2)).thenReturn(true);

    // service holds the InventoryPort supplied to setUp.
    // This is NOT the inventory just supplied to @Test.
    service.place(new OrderRequest("CUST-01", "BOOK-01", 2));
}
~~~

Even though both parameters are named `inventory` and have type `InventoryPort`, Mockito **creates different mocks** for the `@BeforeEach` parameter and the `@Test` parameter. As a result:

- The `true` stub is attached to the mock in `@Test`.
- The SUT holds a different mock passed in from `@BeforeEach`.
- `hasStock(...)` on the mock the SUT uses still returns the default `false`.
- The test may throw `OutOfStockException`; strict stubbing may also report an unused stub on the test method's mock.

**Fix 1:** construct the SUT right inside `@Test`, passing the `@Mock` parameters supplied to that exact test (the approach in section 5).

**Fix 2:** construct the SUT in `@BeforeEach` and retain references to the mocks passed into the SUT via fields (the approach in section 6). Do not add another parameter of the same type on `@Test` assuming they are the same object.

A `@Mock` field and a `@Mock` parameter also do not automatically share an instance. **Matching types and names are not a dependency-lookup mechanism in MockitoExtension.**

## 8. Comparing Three Ways to Create Mocks in JUnit

The same dependency can be created in three styles. Choose the one that makes it easiest for the reader to see **which mock the SUT uses**.

| Mock creation style | Example | Convenient scope | Notes |
| --- | --- | --- | --- |
| **`@Mock` parameter** | `void test(@Mock InventoryPort inventory)` | Single test or single lifecycle method | Exact instance must be passed into SUT; do not confuse with parameters on other methods |
| **`@Mock` field** | `@Mock InventoryPort inventory;` | Multiple tests and `@BeforeEach` in a test class | `MockitoExtension` initializes fields; keep stubbing per-test |
| **`Mockito.mock(...)`** | `InventoryPort inventory = mock(InventoryPort.class);` | Manual mock creation where needed | No `@Mock` needed for this object; manage setup structure explicitly |

Example with fields:

~~~java
@ExtendWith(MockitoExtension.class)
class FieldMockExampleTest {
    @Mock InventoryPort inventory;
    @Mock PriceCatalog prices;
    @Mock PaymentGateway payments;

    @Test
    void example() {
        OrderService service = new OrderService(
                inventory, prices, payments);
        // Stub, run service, and assert here.
    }
}
~~~

Example with `mock(...)`:

~~~java
InventoryPort inventory = org.mockito.Mockito.mock(
        InventoryPort.class);
PriceCatalog prices = org.mockito.Mockito.mock(
        PriceCatalog.class);
PaymentGateway payments = org.mockito.Mockito.mock(
        PaymentGateway.class);

OrderService service = new OrderService(inventory, prices, payments);
~~~

In core behavior, all of them can supply Mockito mocks to the SUT. The key differences are **where and when the mock is created**, test explicitness, and lifecycle management.

**Do not call `MockitoAnnotations.openMocks(this)` when already properly using `MockitoExtension` to process `@Mock` fields.** Duplicate initialization makes test structure harder to follow, especially if the SUT already holds a reference to an earlier generation of mocks.

## 9. Combining Stubbing, Matchers, Verify, and ArgumentCaptor

Mock injection only prepares replacement objects. Testing still follows **Arrange – Act – Assert**:

- **Arrange:** `@Mock` provides collaborators; `when(...).thenReturn(...)` declares responses.
- **Act:** build the SUT with those exact mocks and call real methods.
- **Assert:** verify outcomes with JUnit, and use `verify(...)` when interacting with a collaborator is part of the contract.

Extended example from the success test:

~~~java
when(inventory.hasStock("BOOK-01", 2)).thenReturn(true);
when(prices.unitPrice("BOOK-01"))
        .thenReturn(new BigDecimal("25.00"));
when(payments.charge("CUST-01", new BigDecimal("50.00")))
        .thenReturn("PAY-17");

OrderService service = new OrderService(
        inventory, prices, payments);

OrderReceipt result = service.place(
        new OrderRequest("CUST-01", "BOOK-01", 2));

assertEquals(new BigDecimal("50.00"), result.total());
verify(payments).charge(
        "CUST-01", new BigDecimal("50.00"));
~~~

Use **argument matchers** when an argument needs conditional checking rather than exact equality. For example, verifying the amount by numeric value regardless of `BigDecimal` scale:

~~~java
verify(payments).charge(
        org.mockito.ArgumentMatchers.eq("CUST-01"),
        org.mockito.ArgumentMatchers.argThat(amount ->
                amount != null
                && amount.compareTo(new BigDecimal("50.00")) == 0));
~~~

If one matcher is used in a call, the remaining arguments must also be expressed with matchers (e.g., `eq(...)`). Avoid overly broad `any()` when the customer ID or total itself is what the test needs to protect.

When wanting to inspect the **actual argument** the SUT passed to a port, you can use `ArgumentCaptor`:

~~~java
org.mockito.ArgumentCaptor<BigDecimal> amountCaptor =
        org.mockito.ArgumentCaptor.forClass(BigDecimal.class);

verify(payments).charge(
        org.mockito.ArgumentMatchers.eq("CUST-01"),
        amountCaptor.capture());

assertEquals(
        0,
        amountCaptor.getValue().compareTo(new BigDecimal("50.00")));
~~~

In this simple case, `verify(payments).charge("CUST-01", new BigDecimal("50.00"))` is usually easier to read. `ArgumentCaptor` is especially helpful when the SUT constructs complex objects itself, such as an `Order` passed to a repository.

**Key point:** `@Mock` on a parameter determines **which mock exists in the test**; `when`, matchers, `verify`, and `ArgumentCaptor` determine **how the test uses that mock to control and check behavior**. Verifying every internal call is not required.

## 10. Common Errors and How to Diagnose Them

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `ParameterResolutionException` | Forgot `@Mock`, did not register `MockitoExtension`, or parameter has no matching resolver | Check `org.mockito.Mock` import, `@ExtendWith(MockitoExtension.class)`, method signature |
| `@Mock` parameter exists, yet SUT still uses a real object | Test did not pass the mock into the SUT constructor | Create the SUT using the **exact parameter received** |
| Stub looks right, yet SUT receives default values | Stubbed a **different mock instance** or arguments did not match | Check mocks in `@BeforeEach` and `@Test`, then check arguments |
| `UnnecessaryStubbingException` | A stub was declared but never used | Remove the unused stub; move stubbing to the test that needs it |
| `PotentialStubbingProblem` or stub mismatch | Real call used arguments different from the stub in strict mode | Review business data; do not loosen matchers arbitrarily |
| Mockito reports `InvalidUseOfMatchersException` | Mixed argument matchers with raw values in the same call | Use `eq(...)` for fixed arguments |
| Test passes unexpectedly on out-of-stock branch | Boolean mock returns `false` by default | Stub `hasStock(...)` explicitly and assert additional critical behavior |
| `@Mock` not initialized when using another runner | Not running with Jupiter or missing extension on class | Run JUnit 5 with proper dependencies, runner configuration, and extension |
| Test depends on execution order | Shared static data/objects or tests sharing state | Avoid shared mutable state; create fresh SUT and mocks per test |

### 10.1. Why Does Strict Stubbing Help Catch Wrong Instances?

Suppose a test sets:

~~~java
when(inventory.hasStock("BOOK-01", 2)).thenReturn(true);
~~~

but the SUT actually calls **a different `InventoryPort` mock**. The configured stub will go unused. With `MockitoExtension` and default strict stubbing, the test can receive an additional report about the unused stub. Treat that as a signal to investigate **which mock is inside the SUT**; avoid fixing it by enabling `lenient()` or deleting assertions just to make the test green.

### 10.2. Avoid "Mocking Everything"

If the SUT needs a `Clock` and the test only wants to control time, `Clock.fixed(...)` can be clearer than creating `@Mock Clock`. If a dependency is a `BigDecimal`, record, value object, or pure calculator, creating a real object is usually better. Only mock components that need isolation or interaction checking.

`MockitoExtension` is a convenient mechanism to **initialize mocks**, not a reason to turn every object in a test into a mock.

## 11. When to Use Test Parameters Instead of Fields?

Choose according to your goal:

| Situation | Appropriate choice | Reason |
| --- | --- | --- |
| One test has a couple of dependencies different from the other tests | `@Mock` on `@Test` | All dependencies appear right in the test signature |
| Individual tests need very different stubbing | `@Mock` on `@Test` | Avoids shared setup carrying unused stubs |
| Many tests need the same SUT structure | `@Mock` fields + `@BeforeEach` | Constructing the SUT once per test is easy to read |
| Want to create the SUT in `@BeforeEach` using mock parameters | `@Mock` on `@BeforeEach` and save references | Ensures tests verify the exact mock the SUT holds |
| Simple experiment without annotation-based setup | `mock(Interface.class)` | Transparent object creation |
| Want to check in-memory data state | Fake implementation | Can read back real state without coupling to every call |

Do not turn every field into a parameter if doing so creates long, hard-to-read method signatures or forces repeating SUT construction without improving clarity. The goal is to test **real logic** and control **external dependencies** in an understandable way.

## 12. Practice Exercises

### Exercise 1 — Convert Field Mocks to Parameter Mocks

Start from a test class with three `@Mock` fields. Convert them into three `@Mock` parameters on `chargesCorrectTotalWhenStockIsAvailable`. Delete unused fields, construct `OrderService` from the three new parameters, and run the test. Explain why calling `Mockito.mock(...)` manually is not needed.

### Exercise 2 — Catch a Wrong-Instance Bug

Build the SUT in `@BeforeEach` using an `@Mock InventoryPort inventory` parameter, then add an `@Mock InventoryPort inventory` parameter on `@Test` and stub only the `@Test` parameter. Predict the outcome. Fix it in one of two ways: move SUT construction into `@Test`, or store the mock from `@BeforeEach` in a field.

### Exercise 3 — Test Invalid Data

Write a test accepting three `@Mock` parameters, calling `service.place(...)` with quantity 0, and checking `IllegalArgumentException`. Use `verifyNoInteractions` to prove none of the collaborators were called. Do not add unnecessary stubs.

### Exercise 4 — Verify Exact Total

Given unit price `19.90`, order `3` items with sufficient stock. Stub the payment gateway to return `PAY-22`. Assert the receipt has total `59.70` and verify `payments.charge("CUST-01", new BigDecimal("59.70"))`.

### Exercise 5 — Use Matchers Intentionally

Replace the total verification with `argThat` to accept any `BigDecimal` numerically equal to `59.70` regardless of scale. Explain why the customer ID parameter must use `eq("CUST-01")` in the same call.

### Exercise 6 — Compare Three Initialization Styles

Rewrite the same success scenario in three ways: `@Mock` parameters, `@Mock` fields, and manual `mock(...)`. State which makes each test's dependencies clearest, which reduces repetition when many tests share structure, and where the risk of mixing up instances lies.

## 13. End-of-Lesson Checklist

- [ ] Have `@ExtendWith(MockitoExtension.class)` and correct imports from Mockito JUnit Jupiter.
- [ ] Parameters needing mocks are marked `@Mock`; do not expect interface types to be supplied automatically.
- [ ] The SUT is built from the **exact mocks** received in the method or saved from setup.
- [ ] Understand that `@Mock` parameters of `@BeforeEach` and `@Test` are not by default the same object.
- [ ] Stub only responses needed for each branch, avoiding default values making tests pass accidentally.
- [ ] Use assertions for outcomes and `verify` for genuinely important interactions.
- [ ] Clearly distinguish JUnit parameter injection from constructor injection in production code.
- [ ] Do not enable `lenient()` or loosen matchers merely to ignore errors caused by using the wrong mock.
- [ ] Keep pure business logic and value objects real when there is no reason to mock them.

**Remember:** `@Mock` on a `@Test` parameter is a way to declare dependencies right where the test scenario is written. `MockitoExtension` supplies the mocks, but **the test must pass those exact mocks into the SUT**. Once you understand object scoping and apply just-enough stubbing and verification, you will write Java unit tests that isolate dependencies while remaining resilient to valid implementation changes.
