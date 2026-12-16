# Lifecycle of Creating, Stubbing, Using, and Verifying Mocks

## 1. What lifecycle does a Mockito test follow?

In Java unit tests, a **mock** is a test double managed by Mockito to isolate dependencies of the class under test (*system under test*, abbreviated **SUT**). A mock does not replace the SUT's logic; it replaces the collaborators that the SUT uses, such as a data-reading gateway, payment gateway, repository, or notification system.

A typical test goes through four stages:

1. **Create — Create mocks and assemble the SUT:** create fake dependency objects and pass them into the real class to be tested.
2. **Stub — Declare behavior:** configure the mock's responses for the calls that the scenario expects to make.
3. **Act — Use mocks indirectly through the SUT:** call the **real** business method so it interacts with the mocks.
4. **Assert / Verify — Check:** assert public results, exceptions, and key interactions.

Short example:

~~~java
// 1. Create
PriceCatalog prices = mock(PriceCatalog.class);
CheckoutService service = new CheckoutService(prices);

// 2. Stub
when(prices.priceFor("BOOK-01"))
        .thenReturn(new BigDecimal("120.00"));

// 3. Act: run the real class
BigDecimal total = service.total("BOOK-01", 2);

// 4. Assert and Verify
assertEquals(new BigDecimal("240.00"), total);
verify(prices).priceFor("BOOK-01");
~~~

The core rule is **not to confuse configuring a mock with running the SUT**. If a test only writes `when(...).thenReturn(...)` and then checks that the mock returns the configured value, that test is mainly proving that Mockito works, not testing business logic.

This lesson belongs to the **Lifecycle and Strictness** chapter of the **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING** module. The module practices using test doubles and Mockito to isolate dependencies in Java unit tests: from stubbing and argument matchers to `verify` and `ArgumentCaptor`; distinguishing mocks, stubs, fakes, and spies; and testing interactions just enough so tests do not become brittle during refactoring. In this lesson, the focus is on **the lifecycle of a mock within each test and the meaning of strict stubbing**.

After this lesson, you will be able to:

- Design tests following the Create → Stub → Act → Assert/Verify workflow.
- Use `@ExtendWith(MockitoExtension.class)` and `@Mock` to create isolated mocks across tests.
- Choose how to structure `@BeforeEach` and stubbing sections appropriately.
- Understand a mock's default answers, necessary stubbing, and unnecessary stubbing.
- Explain `UnnecessaryStubbingException`, `PotentialStubbingProblem`, and `Strictness.STRICT_STUBS`.
- Distinguish `reset`, `clearInvocations`, and **creating a new mock**.
- Combine `verify`, matchers, and `ArgumentCaptor` according to the business contract.
- Recognize lifecycle caveats for spies, static mocks, and asynchronous tests.

## 2. Diagram of a test lifecycle and when Mockito checks

~~~mermaid
flowchart TD
    A["JUnit prepares test"] --> B["@Mock: create new mocks"]
    B --> C["Create real SUT from mocks"]
    C --> D["Arrange: stub needed calls"]
    D --> E["Act: call SUT"]
    E --> F{"Does SUT call mock?"}
    F --> G["Mock matches arguments and provides response"]
    G --> H["SUT handles result or exception"]
    H --> I["Assert result, verify important interactions"]
    F --> I
    I --> J["End test / MockitoExtension cleanup"]
    J --> K{"Strict stubbing valid?"}
    K -- "Yes" --> L["Test completes"]
    K -- "Unused / mismatched stub" --> M["Report error to fix test"]
~~~

Note: this diagram illustrates a typical flow; it does not claim that all strictness checks happen only at the end of a test. **Some errors can appear immediately when a mismatched call occurs**; unused stubbing errors are typically detected during Mockito's test cleanup/finalization step.

| Stage | Primary responsibility | Signs of a problematic test |
| --- | --- | --- |
| Create | Provide mocks of the right type, pass the right instances into the SUT | SUT uses a real collaborator or a different mock |
| Stub | Set responses for the scenario being tested | Over-stubbing, wrong arguments, missing matchers |
| Act | Run the real business method | Test calls the mock directly and concludes the SUT is right |
| Assert | Check output/exception against the contract | Only verifying internals, omitting the result |
| Verify | Check meaningful side effects | Verifying every helper, unnecessary counts, and order |
| Cleanup | Close Mockito resources, check strictness | Leaked static mocks, unused stubs, shared test state |

**Key mental model:** stubbing is **preparing the scenario**, while assertion and verification are **evaluating the behavior that occurred**. They do not replace each other.

## 3. Create: creating mocks and wiring them into the real SUT

To test a service with external dependencies, extract them into interfaces and inject them via constructor:

~~~java
interface PriceCatalog {
    BigDecimal priceFor(String sku);
}

final class CheckoutService {
    private final PriceCatalog catalog;

    CheckoutService(PriceCatalog catalog) {
        this.catalog = catalog;
    }

    BigDecimal total(String sku, int quantity) {
        return catalog.priceFor(sku)
                .multiply(BigDecimal.valueOf(quantity));
    }
}
~~~

A manual test:

~~~java
@Test
void calculatesTotal() {
    PriceCatalog catalog = mock(PriceCatalog.class);
    CheckoutService service = new CheckoutService(catalog);

    when(catalog.priceFor("BOOK-01"))
            .thenReturn(new BigDecimal("120.00"));

    assertEquals(
            new BigDecimal("240.00"),
            service.total("BOOK-01", 2));
}
~~~

With this approach, each test invocation creates an independent mock. That matters because a mock owns its own **stubbing configuration** and **interaction history**.

### 3.1. MockitoExtension and @Mock fields

With JUnit Jupiter, the common approach is:

~~~java
@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock PriceCatalog catalog;

    private CheckoutService service;

    @BeforeEach
    void setUp() {
        service = new CheckoutService(catalog);
    }

    // @Test methods here.
}
~~~

`MockitoExtension` initializes and manages `@Mock` fields according to the test lifecycle. The default configuration of the extension on Mockito 5 uses strict stubbing mode (typically `STRICT_STUBS`), helping detect unused or inconsistent stubs.

Here, `CheckoutService` is not mocked. If you mock the service itself:

~~~java
CheckoutService service = mock(CheckoutService.class);

when(service.total("BOOK-01", 2))
        .thenReturn(new BigDecimal("240.00"));
~~~

then the real code of `total` does not run. The test only proves that the declared response was returned, without protecting the multiplication in the SUT.

### 3.2. @InjectMocks can be used, but it is not magic

Mockito supports:

~~~java
@Mock PriceCatalog catalog;
@InjectMocks CheckoutService service;
~~~

`@InjectMocks` attempts to instantiate and wire mocks into the target object using supported injection mechanisms. However, it does **not** automatically turn every dependency in the application into a mock, does not replace a DI container, and does not prove that the object is fully configured as in production.

For small pedagogical examples, an explicit constructor call:

~~~java
service = new CheckoutService(catalog);
~~~

is often easier to read and clearly shows that **the SUT uses the exact mock instances owned by the test**.

### 3.3. @Mock on test parameters

`MockitoExtension` can also provide mocks via parameters:

~~~java
@Test
void checksOneCase(@Mock PriceCatalog catalog) {
    CheckoutService service = new CheckoutService(catalog);
    when(catalog.priceFor("BOOK-01"))
            .thenReturn(new BigDecimal("120.00"));

    assertEquals(
            new BigDecimal("240.00"),
            service.total("BOOK-01", 2));
}
~~~

Parameter mocks have an easy-to-see local scope. If the SUT needs many collaborators across most tests, `@Mock` fields with `@BeforeEach` creating the SUT are usually more concise.

## 4. Stub: declaring behavior without calling business logic

Common ways to declare stubs:

~~~java
// Return a fixed result.
when(catalog.priceFor("BOOK-01"))
        .thenReturn(new BigDecimal("120.00"));

// Throw an error.
when(catalog.priceFor("BAD-SKU"))
        .thenThrow(new IllegalStateException("Catalog unavailable"));

// Two consecutive results.
when(catalog.priceFor("BOOK-01"))
        .thenReturn(
                new BigDecimal("120.00"),
                new BigDecimal("125.00"));
~~~

When an actual call on a mock **matches** the stubbed method and arguments, Mockito uses the declared response. With a `thenReturn(A, B)` sequence, the first matching call returns A, the second returns B, and subsequent calls keep returning the **last value**.

A stub is only truly useful when the SUT branch under test **needs** it. You should not declare stubs "just in case" for every mock in shared setup.

### 4.1. Unstubbed calls use default answers

For ordinary mocks, calls without a matching stub are handled by Mockito using a default answer:

| Return type | Common default value |
| --- | --- |
| `boolean` | `false` |
| `int`, `long` | `0`, `0L` |
| `String` and most reference types | `null` |
| `void` | Executes no external side effect |
| Certain collections/optionals or special types | Follows the default answer rules of the Mockito version/configuration |

Do not treat these values as part of the business contract. For example, the SUT receiving `null` from the catalog because a stub was forgotten does not mean the real catalog permits `null`. Define the inputs and responses to test explicitly.

### 4.2. Argument matchers must be consistent

~~~java
when(gateway.lookup(
        eq("BOOK-01"),
        anyString()))
        .thenReturn(product);
~~~

If one parameter uses a matcher, the remaining parameters in the **same invocation** must also use matchers:

~~~java
// WRONG: mixing a raw argument with a matcher.
when(gateway.lookup("BOOK-01", anyString()))
        .thenReturn(product);
~~~

A common error is `InvalidUseOfMatchersException`. Use `eq("BOOK-01")` for the specific part.

Overly broad matchers like `any()` can allow a test to pass even when the SUT passes wrong arguments. `anyString()` does not match `null` in modern Mockito; `any()` can match `null`. Choose matchers based on the contract rather than how easily the test turns green.

### 4.3. Void methods and spies have their own stubbing style

For `void`:

~~~java
doThrow(new IllegalStateException("Queue unavailable"))
        .when(queue)
        .enqueue(message);
~~~

You cannot use `when(queue.enqueue(...)).thenThrow(...)` because `enqueue` returns `void`.

With a **spy**, `when(spy.realMethod())` can execute the real implementation right during stubbing. If the method performs I/O, using `doReturn(value).when(spy).method(...)` avoids calling the real implementation during the **configuration step** for that method. However, other unstubbed methods on the spy can still execute real code. Business unit tests should usually mock an **interface at the I/O boundary** rather than spying on a real client.

## 5. Act: call the SUT, do not check too early

After creating mocks and declaring behavior, call **one clear business action**:

~~~java
BigDecimal total = service.total("BOOK-01", 2);
~~~

This is when the real SUT code runs and interacts with the mocks. Only then do you check:

~~~java
assertEquals(new BigDecimal("240.00"), total);
verify(catalog).priceFor("BOOK-01");
~~~

Avoid writing:

~~~java
// This test only confirms mock behavior, without running the SUT.
when(catalog.priceFor("BOOK-01"))
        .thenReturn(new BigDecimal("120.00"));

assertEquals(
        new BigDecimal("120.00"),
        catalog.priceFor("BOOK-01"));
~~~

Such a test may be useful for exploring Mockito syntax, but it is not a useful unit test for `CheckoutService`.

### 5.1. One business action per test is not a rigid law

A typical test should have **one primary scenario** and at least one meaningful assertion. However, when testing a contract across multiple calls — such as retry, caching, or idempotency — it is completely valid to call the SUT multiple times in the **same test**, as long as that sequence is what needs to be verified.

Do not split a stateful scenario across two test methods so that "test A prepares, test B checks": test execution order is not a reliable data-preparation mechanism.

### 5.2. Limitations of asynchronous tests

If the SUT spawns asynchronous work, calling the method may return **before the mock is called**. The test needs to wait for a reliable completion condition (future/completion stage, latch, controllable executor) before verifying. `verify(times(1))` does not wait on its own for asynchronous work to finish. Avoid arbitrary `Thread.sleep` calls to reduce flakiness.

## 6. Assert and Verify: two different questions

A high-quality unit test usually prioritizes observable results:

~~~java
assertEquals(expectedQuote, actualQuote);
~~~

`verify` is added when an interaction with a dependency **is part of the contract**:

~~~java
verify(publisher).publish(expectedQuote);
~~~

| Tool | Question |
| --- | --- |
| `assertEquals` | Is the returned business value correct? |
| `assertThrows` | Does the SUT handle or propagate exceptions properly? |
| `verify(mock).method(args)` | Was there exactly one matching call? |
| `verify(mock, times(n))` | Were there exactly n matching calls? |
| `verify(mock, never()).method(args)` | Was the matching call forbidden? |
| `verifyNoInteractions(mock)` | Was the mock completely untouched? |
| `ArgumentCaptor<T>` | What properties did the object passed by the SUT have? |
| `InOrder` | Was the before/after ordering between calls correct? |

`verify(mock).method(args)` is equivalent to `verify(mock, times(1)).method(args)`. Exact call counts are only needed when they are part of the contract, such as **not sending two identical notifications** or capping retry attempts. If the number of internal helper calls may change during optimization, do not force `times(n)`.

### 6.1. "No interactions" vs. "no more interactions"

~~~java
verifyNoInteractions(publisher);
~~~

means `publisher` received no calls at all. Whereas:

~~~java
verify(publisher).publish(expectedQuote);
verifyNoMoreInteractions(publisher);
~~~

means that after verifying the stated call, no unverified calls may remain. `verifyNoMoreInteractions` easily couples tests too tightly to the implementation; only use it if "no further interactions" is part of the real contract.

### 6.2. ArgumentCaptor in the lifecycle

~~~java
ArgumentCaptor<Quote> captor =
        ArgumentCaptor.forClass(Quote.class);

service.createQuote(request);

verify(publisher).publish(captor.capture());
Quote sent = captor.getValue();

assertEquals("BOOK-01", sent.sku());
~~~

Typically, `ArgumentCaptor` is used in the **Verify/Assert** step, after the SUT runs. If the payload is a **mutable object** modified after being sent, the captor holds a reference rather than automatically taking a snapshot of the state at invocation time; to preserve historical state, snapshot it when the mock is called (for example via `doAnswer`) or use immutable DTOs.

## 7. Running example: quote creation service

We create a `QuoteService` using four dependencies:

- `StockGateway`: checks inventory.
- `ProductCatalog`: retrieves unit prices.
- `ShippingTariff`: retrieves shipping fees.
- `QuotePublisher`: sends the created quote message.

All are **I/O boundaries** isolated with mocks; `QuoteService` runs real logic.

Business rules:

1. `sku` and `country` must be non-blank, `quantity > 0`.
2. If stock is insufficient, throw `OutOfStockException` and do **not** call catalog, tariff, or publisher.
3. If in stock, fetch the unit price and shipping fee.
4. Total = unit price × quantity + shipping fee.
5. Publish the quote only when required data is present and calculation succeeds.
6. If catalog fails, propagate the error and do not create a message.

~~~mermaid
flowchart TD
    A["QuoteService.createQuote(request)"] --> B{"Valid input?"}
    B -- "No" --> C["IllegalArgumentException"]
    B -- "Yes" --> D["StockGateway.hasUnits"]
    D --> E{"Enough stock?"}
    E -- "No" --> F["OutOfStockException"]
    E -- "Yes" --> G["ProductCatalog.unitPrice"]
    G --> H{"Price lookup succeeded?"}
    H -- "No" --> I["Propagate error, do not publish"]
    H -- "Yes" --> J["ShippingTariff.feeFor"]
    J --> K["Calculate Quote"]
    K --> L["QuotePublisher.publish"]
    L --> M["Return Quote"]
~~~

In the out-of-stock branch, **there is no need to stub the price or shipping fee**. This is a direct example of lifecycle and strictness: declare behavior only for the calls actually needed for the SUT to enter the branch under test.

### 7.1. Java 17 code for the SUT

Create `src/main/java/com/example/quotes/QuoteService.java`:

~~~java
package com.example.quotes;

import java.math.BigDecimal;
import java.util.Objects;

public final class QuoteService {
    private final StockGateway stock;
    private final ProductCatalog catalog;
    private final ShippingTariff shipping;
    private final QuotePublisher publisher;

    public QuoteService(
            StockGateway stock,
            ProductCatalog catalog,
            ShippingTariff shipping,
            QuotePublisher publisher) {
        this.stock = Objects.requireNonNull(stock);
        this.catalog = Objects.requireNonNull(catalog);
        this.shipping = Objects.requireNonNull(shipping);
        this.publisher = Objects.requireNonNull(publisher);
    }

    public Quote createQuote(QuoteRequest request) {
        Objects.requireNonNull(request, "request");

        if (request.sku() == null
                || request.sku().isBlank()
                || request.country() == null
                || request.country().isBlank()
                || request.quantity() <= 0) {
            throw new IllegalArgumentException(
                    "Invalid quote request");
        }

        if (!stock.hasUnits(
                request.sku(), request.quantity())) {
            throw new OutOfStockException(request.sku());
        }

        BigDecimal unitPrice = Objects.requireNonNull(
                catalog.unitPrice(request.sku()),
                "Unit price is required");

        BigDecimal shippingFee = Objects.requireNonNull(
                shipping.feeFor(request.country()),
                "Shipping fee is required");

        BigDecimal itemsTotal = unitPrice.multiply(
                BigDecimal.valueOf(request.quantity()));

        Quote quote = new Quote(
                request.sku(),
                request.quantity(),
                request.country(),
                unitPrice,
                shippingFee,
                itemsTotal.add(shippingFee));

        publisher.publish(quote);
        return quote;
    }
}

record QuoteRequest(
        String sku, int quantity, String country) {}

record Quote(
        String sku,
        int quantity,
        String country,
        BigDecimal unitPrice,
        BigDecimal shippingFee,
        BigDecimal total) {}

interface StockGateway {
    boolean hasUnits(String sku, int quantity);
}

interface ProductCatalog {
    BigDecimal unitPrice(String sku);
}

interface ShippingTariff {
    BigDecimal feeFor(String country);
}

interface QuotePublisher {
    void publish(Quote quote);
}

final class OutOfStockException extends RuntimeException {
    OutOfStockException(String sku) {
        super("Out of stock: " + sku);
    }
}
~~~

In the code above, validation runs **before** any external call. If stock is out, the SUT stops **before** catalog and shipping. The shipping fee is only fetched once a price is obtained. The publisher is called **after** `Quote` has been created.

This is a unit-test model; real applications need data consistency control, message reliability, and publish failure handling. A mock does not prove that a real message broker works.

## 8. Configuring JUnit Jupiter and Mockito

The example uses Java 17, JUnit Jupiter, and Mockito 5. A `build.gradle` in Groovy DSL:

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

These are illustrative versions pinned for reading the example, not meant to assert the latest releases. Structure:

~~~text
src/
├── main/java/com/example/quotes/
│   └── QuoteService.java
└── test/java/com/example/quotes/
    └── QuoteServiceTest.java
~~~

You can run the test class with the Gradle Wrapper:

~~~powershell
# Windows PowerShell
.\gradlew.bat test --tests "com.example.quotes.QuoteServiceTest"
~~~

~~~bash
# macOS/Linux
./gradlew test --tests 'com.example.quotes.QuoteServiceTest'
~~~

This section provides commands for learners to practice on their own. No real database, inventory API, or message broker connection is needed.

## 9. Complete test suite: each scenario has only the stubbing it needs

Create `src/test/java/com/example/quotes/QuoteServiceTest.java`:

~~~java
package com.example.quotes;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doThrow;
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
    @Mock StockGateway stock;
    @Mock ProductCatalog catalog;
    @Mock ShippingTariff shipping;
    @Mock QuotePublisher publisher;

    private QuoteService service;

    @BeforeEach
    void setUp() {
        // Only assemble the SUT; do not stub unnecessary behavior yet.
        service = new QuoteService(
                stock, catalog, shipping, publisher);
    }

    private QuoteRequest validRequest() {
        return new QuoteRequest("BOOK-01", 2, "VN");
    }

    @Test
    void createsAndPublishesQuoteWhenAllDependenciesSucceed() {
        when(stock.hasUnits("BOOK-01", 2))
                .thenReturn(true);
        when(catalog.unitPrice("BOOK-01"))
                .thenReturn(new BigDecimal("120.00"));
        when(shipping.feeFor("VN"))
                .thenReturn(new BigDecimal("15.00"));

        Quote actual = service.createQuote(validRequest());

        Quote expected = new Quote(
                "BOOK-01",
                2,
                "VN",
                new BigDecimal("120.00"),
                new BigDecimal("15.00"),
                new BigDecimal("255.00"));

        assertEquals(expected, actual);
        verify(publisher).publish(expected);
    }

    @Test
    void rejectsInvalidInputWithoutCallingDependencies() {
        QuoteRequest invalid =
                new QuoteRequest("  ", 2, "VN");

        assertThrows(
                IllegalArgumentException.class,
                () -> service.createQuote(invalid));

        verifyNoInteractions(
                stock, catalog, shipping, publisher);
    }

    @Test
    void stopsAfterStockRejection() {
        // The only stock call needed for this branch.
        when(stock.hasUnits("BOOK-01", 2))
                .thenReturn(false);

        assertThrows(
                OutOfStockException.class,
                () -> service.createQuote(validRequest()));

        verify(stock).hasUnits("BOOK-01", 2);
        verifyNoInteractions(catalog, shipping, publisher);
    }

    @Test
    void doesNotPublishWhenCatalogFails() {
        when(stock.hasUnits("BOOK-01", 2))
                .thenReturn(true);

        when(catalog.unitPrice("BOOK-01"))
                .thenThrow(new IllegalStateException(
                        "Catalog unavailable"));

        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> service.createQuote(validRequest()));

        assertEquals("Catalog unavailable", error.getMessage());
        verifyNoInteractions(shipping, publisher);
    }

    @Test
    void propagatesPublisherFailure() {
        when(stock.hasUnits("BOOK-01", 2))
                .thenReturn(true);
        when(catalog.unitPrice("BOOK-01"))
                .thenReturn(new BigDecimal("120.00"));
        when(shipping.feeFor("VN"))
                .thenReturn(new BigDecimal("15.00"));

        Quote expected = new Quote(
                "BOOK-01", 2, "VN",
                new BigDecimal("120.00"),
                new BigDecimal("15.00"),
                new BigDecimal("255.00"));

        doThrow(new IllegalStateException("Queue unavailable"))
                .when(publisher)
                .publish(expected);

        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> service.createQuote(validRequest()));

        assertEquals("Queue unavailable", error.getMessage());
        verify(publisher).publish(expected);
    }
}
~~~

### 9.1. Reading the happy-path test by lifecycle

**Create:** `MockitoExtension` initializes the four mocks; `@BeforeEach` creates the real `QuoteService`.

**Stub:** The test declares that stock is available, catalog returns price 120.00, and shipping returns fee 15.00. Publisher is not stubbed because `publish` is `void` and a mock does nothing by default.

**Act:** The test calls `service.createQuote(validRequest())`. The real SUT calls stock, catalog, and shipping, computes the total, and calls publisher.

**Assert:** Compares against the expected `Quote` with total 255.00.

**Verify:** `verify(publisher).publish(expected)` checks the meaningful message-publishing action.

Stubbing and then verifying serve two separate roles: stubbing provides dependency response inputs, while verification confirms that an effect was requested.

### 9.2. Validation branch: no stubs at all

`rejectsInvalidInputWithoutCallingDependencies` only calls the SUT with an invalid request and verifies that **no dependency was called**. If a batch of stubs were added in shared setup, they would go unused by this test.

The takeaway: **having no stubs** is the right choice in many scenarios. Creating a mock does not mean configuring every method.

### 9.3. Out-of-stock branch: stub only stock

In `stopsAfterStockRejection`, calls to catalog, shipping, and publisher are all forbidden. Therefore, only stock is stubbed to return `false`. Adding:

~~~java
// NOT needed in the out-of-stock branch.
when(catalog.unitPrice("BOOK-01"))
        .thenReturn(new BigDecimal("120.00"));
~~~

is an **unused stubbing**. Mockito in strict mode can report an error after the test, helping you notice extra fixtures or that the test did not follow the expected branch.

### 9.4. Publisher failure branch: doThrow on void

`doThrow(...).when(publisher).publish(expected)` declares exception-throwing behavior for `void`. The stubbing takes effect only when the SUT has passed through the quote calculation steps and called `publish` with the exact argument.

If the expected argument does not match, the void mock does nothing by default; the SUT may return normally, causing `assertThrows` to fail. That signals you should re-check the data and actual branch, rather than loosening matchers recklessly to make the test pass.

## 10. What is strict stubbing and at what stage does it help?

**Strictness** is the degree to which Mockito enforces how you **declare stubs** and **use mocks**. With a standard `MockitoExtension`, `Strictness.STRICT_STUBS` is the recommended default behavior.

Strict stubbing helps:

- Detect stubs that were declared but never used in the scenario.
- Signal certain cases where actual invocations do not match stubbed arguments.
- Reduce excess configuration, making test intent clearer.
- Encourage isolated fixture setup that does not depend on unintended stubbing.

Strictness **does not verify business logic for you**. It does not know "the right price" or "publish must happen"; you still need assertions and verification.

### 10.1. Common strictness levels

| Level | General meaning | Recommendation |
| --- | --- | --- |
| `STRICT_STUBS` | Strictly checks unused stubbing and many stubbing mismatch cases | **Preferred** for new tests |
| `WARN` | Reports warnings/hints instead of applying the same failure level for certain issues | Useful during migration of legacy tests |
| `LENIENT` | Relaxes stubbing-related checks | Use only with a specific reason |

Example of explicit class-level configuration:

~~~java
@ExtendWith(MockitoExtension.class)
@MockitoSettings(strictness = Strictness.STRICT_STUBS)
class QuoteServiceTest {
    // ...
}
~~~

Corresponding imports:

~~~java
import org.mockito.junit.jupiter.MockitoSettings;
import org.mockito.quality.Strictness;
~~~

You do not always need to write this annotation if the extension version and configuration in use already default to strict stubs. Writing it explicitly is useful when a team wants to state the test suite's policy.

### 10.2. Strictness is different from verification

Stubbing:

~~~java
when(stock.hasUnits("BOOK-01", 2)).thenReturn(true);
~~~

says that **if** a matching call occurs, the response is true.

Verification:

~~~java
verify(stock).hasUnits("BOOK-01", 2);
~~~

says that a matching call **occurred exactly once**.

Strictness can detect an unused stub, but that is not the same as full behavior verification. For example, a used stub does not prove the SUT published the right price. **Do not use strict stubbing in place of business assertions.**

## 11. UnnecessaryStubbingException: declared but unused

Suppose we have a shared setup:

~~~java
@BeforeEach
void setUp() {
    service = new QuoteService(
            stock, catalog, shipping, publisher);

    when(stock.hasUnits("BOOK-01", 2))
            .thenReturn(true);
    when(catalog.unitPrice("BOOK-01"))
            .thenReturn(new BigDecimal("120.00"));
    when(shipping.feeFor("VN"))
            .thenReturn(new BigDecimal("15.00"));
}
~~~

Then a test only checks validation:

~~~java
@Test
void invalidRequest() {
    assertThrows(
            IllegalArgumentException.class,
            () -> service.createQuote(
                    new QuoteRequest("", 2, "VN")));
}
~~~

Because validation stops even before calling stock, **all three stubbings in `@BeforeEach` go unused** in this test. Under strict stubs, Mockito can throw `UnnecessaryStubbingException` when finalizing the test.

There are two possibilities to check:

1. **Test is right, fixture is bloated:** remove the stubs from setup and place them in each test that needs them.
2. **Test is wrong or SUT took the wrong branch:** a stub may have been expected to be used, but the SUT stopped early incorrectly; check the logic and data.

**Preferred fix:**

~~~java
@BeforeEach
void setUp() {
    service = new QuoteService(
            stock, catalog, shipping, publisher);
}

@Test
void happyPath() {
    when(stock.hasUnits("BOOK-01", 2)).thenReturn(true);
    when(catalog.unitPrice("BOOK-01"))
            .thenReturn(new BigDecimal("120.00"));
    when(shipping.feeFor("VN"))
            .thenReturn(new BigDecimal("15.00"));

    // Call SUT, assert, and verify.
}
~~~

Only declare behavior that serves the scenario; do not configure every mock "for shared use".

### 11.1. An unused stub is not a Mockito bug

Mockito helps point out an inconsistency between **Arrange** and **Act**. If a stub is unused, removing the extra stub makes the test shorter. If you are certain the stub must be used, check:

- Did the SUT receive the **exact mock instance**?
- Does the input enter the branch that needs the stub?
- Does the call match the method and arguments?
- Did an exception occur before the SUT called the mock?
- Did the test call the real SUT, or only verify the mock directly?

Do not turn on `lenient()` right away when a test fails due to an unused stub. Find the root cause first.

## 12. PotentialStubbingProblem: call does not match stubbed arguments

In strict mode, Mockito can report `PotentialStubbingProblem` when the code under test calls a method with **different arguments** from the stubbing declared by the test.

Example:

~~~java
when(catalog.unitPrice("BOOK-01"))
        .thenReturn(new BigDecimal("120.00"));

// The SUT actually calls:
catalog.unitPrice("BOOK-02");
~~~

If this is a bug where the SUT passes the wrong SKU, strictness helps catch it early. If it is a mistake where test data does not match the scenario, fix the stub. Do not replace it with `anyString()` just to make the error disappear, because broad matchers can hide business bugs.

Not every unstubbed call is guaranteed to produce `PotentialStubbingProblem`; behavior depends on context, where the stubbing was declared, and Mockito version and configuration. What to remember is that **strict stubbing can detect certain mismatches**, while default answers still apply in cases without a matching stub that Mockito permits.

### 12.1. When intentionally stubbing the same method multiple times

With an ordinary mock:

~~~java
when(catalog.unitPrice("BOOK-01"))
        .thenReturn(new BigDecimal("120.00"));

when(catalog.unitPrice("BOOK-02"))
        .thenReturn(new BigDecimal("50.00"));
~~~

This can be valid, but complex tests or a spy can run into trouble because `when(mock.method(...))` executes a call during declaration, and Mockito can confuse it with an existing stubbing under certain configurations.

When you **intentionally** re-declare behavior or want to avoid executing a real method on a spy, using the `doReturn(...).when(mock).method(...)` form can be appropriate:

~~~java
doReturn(new BigDecimal("120.00"))
        .when(catalog).unitPrice("BOOK-01");

doReturn(new BigDecimal("50.00"))
        .when(catalog).unitPrice("BOOK-02");
~~~

Still, if a test only needs one SKU, one exact stub is best. Do not use re-stubbing as a cure-all for every mismatch.

### 12.2. A mismatch can also signal a business bug

Suppose the SUT is required to quote `BOOK-01` but calls catalog with `BOOK-02`. An ideal test does not merely "allow any SKU" — it protects the data:

~~~java
verify(catalog).unitPrice("BOOK-01");
~~~

Inspect how the SKU is passed in the SUT instead of loosening matchers to increase passing tests.

## 13. Lenient: an intentional exception, not the default mode

You can relax strictness with:

~~~java
lenient()
        .when(catalog.unitPrice("BOOK-01"))
        .thenReturn(new BigDecimal("120.00"));
~~~

or configure strictness on the class/test:

~~~java
@MockitoSettings(strictness = Strictness.LENIENT)
~~~

However, **relaxing strictness is a trade-off**: it reduces the ability to detect unused stubs or mismatches. You should not use `LENIENT` across an entire suite just to silence helpful errors.

One case where lenient may be considered: a legacy fixture has a stub shared across multiple branches due to architectural constraints, and splitting the fixture immediately is too costly. In that case:

1. Document clearly why the stub might not be used.
2. Prefer relaxing **one specific stub** rather than the whole class.
3. Do not use lenient as a way to hide wrong-data bugs.
4. Plan to split the fixture once the code is easier to change.

Even then, **removing the extra stub** is still usually the cleaner solution.

## 14. Lifecycle of @BeforeEach, @Test, and @AfterEach

JUnit Jupiter by default creates a new test class instance for each test method (`PER_METHOD`). `@BeforeEach` runs before each test, and `@AfterEach` runs after each test according to Jupiter's lifecycle. `MockitoExtension` coordinates to manage mocks for each test execution.

Suitable pattern:

~~~java
@ExtendWith(MockitoExtension.class)
class QuoteServiceTest {
    @Mock StockGateway stock;
    @Mock ProductCatalog catalog;
    @Mock ShippingTariff shipping;
    @Mock QuotePublisher publisher;

    QuoteService service;

    @BeforeEach
    void setUp() {
        service = new QuoteService(
                stock, catalog, shipping, publisher);
    }

    @Test
    void firstScenario() {
        // Stubbing only for firstScenario.
    }

    @Test
    void secondScenario() {
        // Stubbing only for secondScenario.
    }
}
~~~

In this pattern:

- Mocks are supplied by the extension.
- A fresh SUT is created before the test.
- Responses are declared in the exact test that needs them.
- Each test does not rely on call history or responses from other tests.

### 14.1. Why should mocks not be shared in static fields?

~~~java
// ANTI-PATTERN: sharing a mock and its configuration without justification.
static StockGateway sharedStock = mock(StockGateway.class);
~~~

If two tests use the same `sharedStock`, interaction history and stubbing can interfere with each other. One test might pass when run alone but fail when running the whole class or running in parallel.

Do not use `@TestMethodOrder` to build a chain where "test A stubs, test B uses". Independent unit tests must produce the same result even if execution order changes.

### 14.2. With PER_CLASS and parameterized tests

If you use `@TestInstance(TestInstance.Lifecycle.PER_CLASS)`, a single test instance can live across multiple methods. This increases the risk that mutable fields you create yourself retain unintended state. Ensure fixtures are reinitialized for each run if needed.

With `@ParameterizedTest`, each argument set is a separate execution; mocks and fixtures should not carry state from one dataset to the next.

### 14.3. Do not call MockitoAnnotations.openMocks alongside MockitoExtension unnecessarily

`MockitoExtension` already handles annotation initialization. Calling `MockitoAnnotations.openMocks(this)` yourself in the same class can complicate mock management or replace the instances held by the SUT. Choose **one clear lifecycle mechanism**.

## 15. Without MockitoExtension: openMocks and MockitoSession

Sometimes a project does not yet use the extension or needs manual Mockito management.

### 15.1. MockitoAnnotations.openMocks

~~~java
class ManualMockitoLifecycleTest {
    @Mock PriceCatalog catalog;
    private AutoCloseable mocks;
    private CheckoutService service;

    @BeforeEach
    void setUp() {
        mocks = MockitoAnnotations.openMocks(this);
        service = new CheckoutService(catalog);
    }

    @AfterEach
    void tearDown() throws Exception {
        mocks.close();
    }

    @Test
    void example() {
        when(catalog.priceFor("BOOK-01"))
                .thenReturn(new BigDecimal("120.00"));

        assertEquals(
                new BigDecimal("240.00"),
                service.total("BOOK-01", 2));
    }
}
~~~

Additional imports for the snippet:

~~~java
import org.mockito.Mock;
import org.mockito.MockitoAnnotations;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
~~~

`openMocks(this)` initializes Mockito-annotated fields and returns an `AutoCloseable` that must be closed. By itself, `openMocks` is not equivalent to the full strictness/lifecycle policy of `MockitoExtension`. Therefore, if using the manual approach, you must understand the chosen management mechanism.

### 15.2. MockitoSession

An advanced option for managing lifecycle and strictness is `MockitoSession`:

~~~java
private MockitoSession session;

@BeforeEach
void setUp() {
    session = Mockito.mockitoSession()
            .initMocks(this)
            .strictness(Strictness.STRICT_STUBS)
            .startMocking();

    service = new CheckoutService(catalog);
}

@AfterEach
void tearDown() {
    session.finishMocking();
}
~~~

The snippet assumes the test class has a `@Mock PriceCatalog catalog` field and a `CheckoutService service` field. `finishMocking()` ends the session and runs the corresponding strictness checks. Ensure it is called even when a test throws an exception via the `@AfterEach` lifecycle.

**Recommendation:** with modern JUnit Jupiter, `MockitoExtension` is usually shorter and less prone to management errors. Use the manual approach only when a framework or integration requirement truly demands it.

## 16. reset and clearInvocations cannot replace independent tests

Mockito has two operations that are frequently misused:

~~~java
reset(mock);
clearInvocations(mock);
~~~

| API | What does it clear? | What does it keep? | Pitfall |
| --- | --- | --- | --- |
| `reset(mock)` | Mock stubbing configuration and interaction history | Does not undo I/O and does not reset state outside the mock | Tests easily develop implicit multi-phase dependencies |
| `clearInvocations(mock)` | Mock interaction history | Declared stubs | Can hide unwanted calls that happened earlier |
| Create new mock | Fresh state and history | Retains no old state | **Preferred** for every new test |

Neither command is an "undo" mechanism for real actions that occurred on a spy or fake. Nor do they **automatically clear fields inside a custom shared `Answer`**, if that Answer is a separate Java object.

Anti-pattern example:

~~~java
@Test
void combinesSeveralUnrelatedScenarios() {
    when(catalog.priceFor("BOOK-01"))
            .thenReturn(new BigDecimal("120.00"));

    service.total("BOOK-01", 2);

    reset(catalog);

    when(catalog.priceFor("BOOK-01"))
            .thenReturn(new BigDecimal("100.00"));

    service.total("BOOK-01", 2);

    // Multiple unrelated scenarios forced into one test method.
}
~~~

If those are two independent scenarios, write **two separate tests with their own mocks**. If you genuinely need to test state changes over time (e.g., cache, retry), use a clearly named consecutive scenario and verify against the contract, instead of resetting history to make the test pass.

## 17. Mock, stub, fake, and spy in the test lifecycle

A **test double** does not have to be created by Mockito. Four common roles:

| Kind | How created | Strength | What to avoid |
| --- | --- | --- | --- |
| Mock | `mock(Gateway.class)` or `@Mock` | Stubbing and verifying at boundaries | Over-verifying details |
| Stub | An object returning fixed data, or stubbing on a mock | Supplying inputs to the SUT | Confusing stubs with assertions |
| Fake | In-memory implementation with meaningful data | Checking the fake's real state | Assuming fake matches real DB on transactions/constraints |
| Spy | `spy(realObject)` | Keeping part of the real logic | Unstubbed methods may execute I/O |

In the lifecycle:

- **Create** can choose a mock, fake, or spy depending on purpose.
- **Stub** is usually for mocks or spies; fakes can be populated via their own API.
- **Act** always runs the real SUT.
- **Assert/Verify** chooses appropriate state checks or interactions, rather than verifying everything by default.

For example, a fake queue backed by a `List<Quote>` lets a test assert the recorded messages without needing `verify`. If the contract is "the publisher was asked to send exactly once", a mock and `verify(publisher).publish(expected)` is more direct.

### 17.1. Spies require care during the Stub stage

~~~java
// May call the real method right in Arrange:
when(spyRates.fetch("VN")).thenReturn(rate);
~~~

With a spy, `when(spy.method())` evaluates the method in the stubbing expression. If the real method calls HTTP/DB/file, side effects can occur **before Act**. `doReturn(rate).when(spyRates).fetch("VN")` avoids executing the real method when setting up the stubbed call; however, **unstubbed** methods can still execute the real implementation.

### 17.2. MockedStatic has its own scope

If the SUT calls a static method that cannot yet be refactored:

~~~java
try (MockedStatic<LegacyRates> rates =
             mockStatic(LegacyRates.class)) {
    rates.when(() -> LegacyRates.forRegion("VN"))
            .thenReturn(new BigDecimal("0.08"));

    // Act, Assert, and MockedStatic.verify within scope.
}
~~~

The controller requires `close()`, so `try-with-resources` is the safe choice. A static mock is scoped to the thread that created it; do not treat it like an injected dependency or a global replacement across multiple threads.

## 18. Mockito strictness and what it does not guarantee

Strictness is a tool for managing **test consistency**; it does not by itself prove that external systems work.

Strict mode can detect:

- Unused stubs.
- Certain calls whose arguments diverge from stubs.
- Behavior declarations that do not match the expected execution path.

Strict mode **does not prove by itself**:

- Data from a real HTTP client is correct.
- A message broker received the message.
- A DB committed the transaction.
- There are no arithmetic or formula errors in the SUT.
- There are no race conditions on another thread.
- The interaction being verified is part of the contract rather than an implementation detail.

To protect calculations, you need `assertEquals(expected, result)`. To protect against duplicate sends, verify call counts or use a stateful fake. To protect infrastructure adapters, write separate integration/contract tests.

### 18.1. An overly strict interaction test can still be low quality

~~~java
verify(stock).hasUnits("BOOK-01", 2);
verify(catalog).unitPrice("BOOK-01");
verify(shipping).feeFor("VN");
verify(publisher).publish(expected);
verifyNoMoreInteractions(stock, catalog, shipping, publisher);
~~~

This is not always wrong; however, if the sole goal is to confirm the total and publishing, checking **every** collaborator and "no other calls" can break the test when the SUT is validly refactored to add caching or metrics.

Usually prefer:

~~~java
assertEquals(expected, actual);
verify(publisher).publish(expected);
~~~

and add detailed verification only when there is a clear business reason.

### 18.2. Ordering checks must also have a reason

`InOrder` is appropriate when a relationship like "persist data before emitting an event" is mandatory. There is no need for `InOrder` on every method just to mirror the code line by line.

## 19. Common errors by stage

| Stage | Symptom | Possible cause | Fix |
| --- | --- | --- | --- |
| Create | `Wanted but not invoked` | SUT does not use the right mock instance | Check constructor injection |
| Create | `@Mock` is null | Mockito annotations not initialized | Use `MockitoExtension` or `openMocks` |
| Create | Tests affect each other | Shared/static mock or mutable fixture | Create fresh mocks per test |
| Stub | `UnnecessaryStubbingException` | Declared stub was never used | Move stub to the test that needs it |
| Stub | `PotentialStubbingProblem` | Call differs from stubbed arguments in strict mode | Check data, matchers, and SUT code |
| Stub | `InvalidUseOfMatchersException` | Mixing matchers with raw arguments | Use `eq(...)` for fixed arguments |
| Stub | Spy hits DB/file during Arrange | `when(spy.realMethod())` runs real code | Mock an interface or use `doReturn` appropriately |
| Act | Mock returns unexpected `null` | Call did not match stub | Check method/arguments |
| Act | Test does not protect SUT | Calling the mock directly instead of the SUT | Call the real service |
| Verify | `Wanted 1 time but was 2` | SUT calls repeatedly, or verification is too tight | Check against the count contract |
| Verify | `never()` passes despite another call | Only checks matching arguments | Use appropriate matchers or `verifyNoInteractions` |
| Verify | Captor sees new state | Mutable object modified after invocation | Snapshot in `doAnswer` or use immutable DTOs |
| Cleanup | Later test still sees static stub | Forgot to close `MockedStatic` | Use `try-with-resources` |
| Cleanup | `reset` does not reset Answer counter to 0 | State held by custom Answer object | Create a new Answer per test |
| Lifecycle | Test only fails when running full suite | Shared mock/Answer/cache/fixture | Isolate each test, do not force ordering |

### 19.1. Debugging UnnecessaryStubbingException

Process:

1. Find the exact `when` or `doReturn` statement reported as unnecessary.
2. Check whether the test actually calls the SUT.
3. Determine which branch executed and whether it can reach the stubbed method.
4. If that branch does not call the method, **remove the stub**.
5. If it should call it, find the difference in inputs or logic.
6. Only consider lenient if there is a truly hard-to-split shared setup, with a documented reason.

### 19.2. Debugging argument mismatches

Process:

1. Compare the stubbed values with the actual values passed by the SUT.
2. Check `equals` on DTOs; `BigDecimal.equals` checks scale.
3. Check primitives/wrappers, null, and typed matchers.
4. Verify that the SUT received the right mock instance.
5. Fix test data or production code if it violates the contract.
6. Do not replace every parameter with `any()`, as that can hide wrong-data bugs.

## 20. Rules for choosing the right level of strictness

When designing new tests, you can use this decision table:

| Question | Approach |
| --- | --- |
| Can you create fresh mocks for each test? | **Yes:** use `MockitoExtension` and local fixtures |
| Which stubs does this scenario need? | Declare only the calls expected to be used |
| Is the specific data part of the contract? | Use specific values or `eq` |
| Can the public result be asserted? | Prefer `assertEquals` or `assertThrows` |
| Is there a mandatory external side effect? | `verify` that exact interaction |
| Must external side effects be forbidden on invalid input? | Use `verifyNoInteractions` or `never` appropriately |
| Does the call count matter? | Use `times` or an appropriate bound |
| Is a stub reported as unused? | Remove the stub or fix the scenario; do not apply lenient broadly |
| Does the test have to reset mocks to work? | Re-examine state/test sharing |
| Do you need static or spy? | Consider refactoring to an interface first, manage scope explicitly |

Mindset to keep: **"strict on the contract, flexible on implementation details."** Strict stubbing makes tests clearer, yet excessive verification can still make tests fragile to maintain.

## 21. Practice exercises

### Exercise 1 — Map a test's lifecycle

Rewrite the successful quote test in four sections: `Create`, `Stub`, `Act`, `Assert/Verify`. Underline which lines **execute real SUT code** and which lines only register mock responses.

### Exercise 2 — Unnecessary stubbing

Move the stubbings for stock, catalog, and shipping into `@BeforeEach`. Run the validation test under strict stubs. Observe the unused stubbing and fix it by keeping only **SUT assembly** in setup.

### Exercise 3 — Out-of-stock branch

Write a test checking `OutOfStockException`. Stub only stock to return `false`, and verify no interactions with catalog/shipping/publisher. Explain why you do not need to stub the `void publish` method.

### Exercise 4 — Stub argument mismatch

Stub a price for `"BOOK-01"`, then temporarily modify the SUT to pass `"BOOK-02"`. Observe strictness and assertions. Fix the code or data instead of using `anyString()` unconditionally.

### Exercise 5 — Distinguish assert and verify

On the happy path, remove `assertEquals(expected, actual)` and leave only `verify(publisher).publish(expected)`. Then change the SUT's return value while still publishing the right quote. Explain why both output and external side effects sometimes need checking.

### Exercise 6 — Verify data with a captor

Replace `verify(publisher).publish(expected)` with `ArgumentCaptor<Quote>`. Assert `sku`, `quantity`, `shippingFee`, and `total`. State when a captor is more valuable than verifying a whole expected argument.

### Exercise 7 — Remove reset by splitting tests

Create a single test containing two different price scenarios with `reset(catalog)` between them. Rewrite it as two independent test methods, each with its own mock configuration.

### Exercise 8 — Strictness and lenient

Create an intentional unused stub. Explain the consequences of `lenient().when(...)` versus removing the stub. Identify when relaxing strictness on a small scope is acceptable.

### Exercise 9 — Spy and Arrange side effects

Assume a real `FilePriceCatalog` reads a file inside `unitPrice`. Explain why `when(spy.unitPrice(...))` can read the file during setup. Refactor the design to mock `ProductCatalog` and run the real SUT.

### Exercise 10 — Lifecycle without the extension

Write a test class using `MockitoAnnotations.openMocks(this)` with `@BeforeEach` and `@AfterEach`. Compare it with `MockitoExtension` in terms of cleanup and strictness management effort.

### Exercise 11 — Inspect shared state

Intentionally place a mock in a `static` field and have two tests stub and verify it. Analyze why results can become order-dependent. Fix it using `@Mock` fields managed per test.

### Exercise 12 — Asynchronous boundary

Suppose `publisher.publish` is called from an executor after `createQuote` returns. Explain why immediate verification can be flaky and propose a controllable completion mechanism before verifying.

## 22. End-of-lesson checklist

- [ ] Understand the Create → Stub → Act → Assert/Verify lifecycle and cleanup.
- [ ] Keep the SUT real; mock dependencies at external boundaries.
- [ ] Use `MockitoExtension` to manage `@Mock` per JUnit Jupiter lifecycle.
- [ ] Know when to create local mocks or `@Mock` parameters.
- [ ] Stub only the calls the scenario actually needs.
- [ ] Know that unstubbed mocks return default answers rather than running real implementations.
- [ ] Use argument matchers consistently without making them overly broad.
- [ ] Understand strict stubbing, `STRICT_STUBS`, and why it should be preferred.
- [ ] Know how to resolve `UnnecessaryStubbingException` by removing unused stubs.
- [ ] Know how to read `PotentialStubbingProblem` as an argument-mismatch signal to investigate.
- [ ] Do not use `LENIENT` broadly just to make tests pass.
- [ ] Assert results/exceptions and verify truly meaningful interactions.
- [ ] Distinguish `verifyNoInteractions` from `verifyNoMoreInteractions`.
- [ ] Know that `ArgumentCaptor` observes arguments and requires care with mutable objects.
- [ ] Understand that `reset`/`clearInvocations` do not replace creating fresh mocks per test.
- [ ] Do not share mocks, stateful Answers, or static mocks across tests.
- [ ] Know how to manage `openMocks`, `MockitoSession`, or `MockedStatic` when used manually.
- [ ] Recognize spy side effects and the limits of asynchronous testing.
- [ ] Do not treat strictness or verify as proof that real networks/DBs work.
- [ ] Explain why tests remain resilient under valid implementation refactorings.

**Remember:** a clear mock lifecycle makes unit tests easy to read, independent to run, and straightforward to diagnose. Always **create fresh mocks**, **stub minimally**, **run the real SUT**, **assert public behavior**, and then **verify contract-level interactions**. `STRICT_STUBS` helps uncover excess or mismatched configuration, while choosing the right assertions and not over-specifying internal details determines the long-term quality of your tests.
