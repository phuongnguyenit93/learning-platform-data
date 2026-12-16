# Separating Helpers, Fixtures, and Builders by Responsibility

## 1. Why Test Refactoring Also Needs Design Principles

In the **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING** module, we practice using test doubles and Mockito to isolate dependencies in Java unit tests: stubbing, argument matchers, `verify`, `ArgumentCaptor`, and choosing between mock, stub, fake, or spy. As the number of tests grows, a new problem emerges: the same data construction, mock creation, and assertion statements get copied across many tests.

Authors often react by putting everything into one `setupEverything()` method or a `TestHelper` class. Tests become shorter but harder to understand: readers cannot tell which inputs were chosen, which mocks were stubbed, what is actually asserted, or why editing a helper breaks dozens of tests.

The theme of the **Refactoring and Maintenance** chapter is **separating helpers, fixtures, and builders by responsibility**, rather than lumping everything into a "black box".

- A **Fixture** owns creating and wiring the objects participating in a test scenario: the real SUT, mock/fake dependencies, and test-lifecycle resources.
- A **Builder** constructs **input data / expected objects** clearly, consistently, and customizably; it does not execute business logic or verify mocks.
- A **Helper** encapsulates a repeated supporting operation, typically an assertion or control step with a descriptive name; it does not secretly decide the entire scenario.

The goal is not the fewest lines of code. The goal is **tests that read like a behavioral specification, remain independent, and are easy to adapt when the implementation is refactored**.

### After This Lesson, You Can

1. Distinguish which duplication is worth abstracting and which duplication makes tests clearer.
2. Use a small fixture to wire a real SUT with Mockito mocks per test.
3. Build test-data builders with valid defaults while still allowing invalid inputs.
4. Write assertion helpers whose names and parameters clearly express the contract.
5. Keep stubbing and verification where readers can see cause and effect.
6. Avoid shared mutable fixtures, hidden stubbing, mock resets, and stateful builders across tests.
7. Refactor tests step by step while preserving an independent business oracle.
8. Combine `MockitoExtension`, `@BeforeEach`, `ArgumentCaptor`, matchers, and parameterized tests purposefully.

> Examples use **Java 17, JUnit Jupiter, and Mockito 5.x**. Domain code in `src/main/java` consists of real objects; fixtures, builders, and assertion helpers belong in `src/test/java`. Place the illustrative classes in the same `example.maintenance` package or add appropriate imports if organizing across packages.

## 2. Three Tools Solving Three Different Kinds of Repetition

| Kind of Repetition | Proper Responsibility | Example | What Not to Do |
| --- | --- | --- | --- |
| Building SUT and wiring multiple dependencies | **Fixture** | `new CheckoutFixture(catalog, payments, publisher)` | Automatically stub every branch or assert on behalf of the test |
| Creating many similarly structured requests | **Builder** | `aValidRequest().withQuantity(3).build()` | Call repositories, payment gateways, or mocks |
| Repeating six assertions on one payload | **Assertion helper** | `assertReceiptContent(expected, actual)` | Construct expected from actual |
| Waiting for a job to complete across multiple tests | **Synchronization helper** if genuinely needed | `awaitCompleted(future)` | Use `Thread.sleep` or swallow errors |
| Preparing a specific response for one test | **Stubbing in Arrange**, or a clearly named helper | `when(catalog.findQuote(...)).thenReturn(...)` | Secretly stub inside the fixture's constructor |
| Verifying an interaction belonging to the contract | **Inside the test**, or a clearly named helper when genuinely repeated | `verify(payments).charge(...)` | One `assertEverything()` helper hiding all verifications |

Distinguish them with one practical question:

- "Who participates in this test?" → fixture.
- "What values does this Request/DTO hold?" → builder.
- "Which contract must this result satisfy?" → assertion/helper.
- "What must a dependency return to drive the SUT into the branch under test?" → stubbing, usually directly in the test.

~~~mermaid
flowchart TD
    Test["JUnit test: describes scenario"] --> Fixture["Fixture: creates SUT and wires dependencies"]
    Test --> Builder["Builder: constructs input/expected data"]
    Test --> Given["Arrange: explicit stubbing"]
    Fixture --> SUT["Real SUT"]
    Given --> Mocks["Mockito mocks"]
    SUT --> Mocks
    Test --> Act["Act: invokes SUT behavior"]
    Act --> SUT
    Test --> Assert["Assert: output, state, interaction"]
    Assert --> Helper["Assertion helper: expresses repeated rule"]
~~~

A class can be much smaller than its name suggests. Not every project needs all three; if only one test uses a record, calling its constructor directly is usually the best choice.

## 3. Running Example: Checkout and Three Collaborators

We use a real service with three boundaries:

- `CatalogPort` provides unit prices.
- `PaymentPort` accepts charge commands with the right amount and currency.
- `ReceiptPublisher` receives a receipt after a successful payment.

Business requirements:

1. Reject requests missing customer ID, SKU, or positive quantity.
2. Query the catalog and reject empty/invalid quotes.
3. Compute the total using exact multiplication with overflow detection.
4. Call payment only with **the exact customerId, total amount, and currency**.
5. Publish the receipt only after payment succeeds.
6. If input/catalog/payment fails, do not publish a receipt.

That is the **independent oracle** for our tests. We will use a fixture, builder, and helper to make tests shorter without hiding what needs protection.

### Real Data Records

~~~java
package example.maintenance;

record CheckoutRequest(
    String customerId,
    String sku,
    int quantity
) {}

record PriceQuote(
    String sku,
    long unitPriceCents,
    String currency
) {}

record CheckoutReceipt(
    String customerId,
    String sku,
    int quantity,
    long totalCents,
    String currency,
    String paymentReference
) {}
~~~

Records have value-based equality; there is usually no need to mock these DTOs. A real record also works well as the expected value in `verify(publisher).publish(expectedReceipt)` because Mockito uses `equals` to compare arguments unless another matcher is specified.

### Three Ports

~~~java
package example.maintenance;

interface CatalogPort {
    PriceQuote findQuote(String sku);
}

interface PaymentPort {
    String charge(
        String customerId,
        long totalCents,
        String currency
    );
}

interface ReceiptPublisher {
    void publish(CheckoutReceipt receipt);
}
~~~

In unit tests, ports are mocks; the service and records remain real.

## 4. Production Code Does Not Change for Test Helpers

We define simple domain exception classes:

~~~java
package example.maintenance;

final class ProductUnavailableException
        extends RuntimeException {
    ProductUnavailableException(String sku) {
        super("Quote unavailable: " + sku);
    }
}

final class PaymentDeclinedException
        extends RuntimeException {
    PaymentDeclinedException(String customerId) {
        super("Payment declined: " + customerId);
    }
}
~~~

The SUT:

~~~java
package example.maintenance;

final class CheckoutService {
    private final CatalogPort catalog;
    private final PaymentPort payments;
    private final ReceiptPublisher publisher;

    CheckoutService(
        CatalogPort catalog,
        PaymentPort payments,
        ReceiptPublisher publisher
    ) {
        this.catalog = catalog;
        this.payments = payments;
        this.publisher = publisher;
    }

    CheckoutReceipt checkout(CheckoutRequest request) {
        if (request == null
                || request.customerId() == null
                || request.customerId().isBlank()
                || request.sku() == null
                || request.sku().isBlank()
                || request.quantity() <= 0) {
            throw new IllegalArgumentException(
                "Invalid checkout request"
            );
        }

        PriceQuote quote = catalog.findQuote(request.sku());
        if (quote == null
                || quote.unitPriceCents() <= 0
                || quote.currency() == null
                || quote.currency().isBlank()) {
            throw new ProductUnavailableException(
                request.sku()
            );
        }

        long total = Math.multiplyExact(
            quote.unitPriceCents(),
            request.quantity()
        );

        String paymentReference = payments.charge(
            request.customerId(), total, quote.currency()
        );

        CheckoutReceipt receipt = new CheckoutReceipt(
            request.customerId(),
            request.sku(),
            request.quantity(),
            total,
            quote.currency(),
            paymentReference
        );

        publisher.publish(receipt);
        return receipt;
    }
}
~~~

This service has no dependency on fixtures, builders, or assertion helpers. Test support tools **are not part of the production API**.

Scenario assumption: `PaymentPort.charge` returns a payment reference on success and throws `PaymentDeclinedException` when declined. In real payment systems, timeouts can leave uncertain states; idempotency/compensation must be designed explicitly rather than using test doubles to fake transactional guarantees.

## 5. Direct Test: A Clear Baseline Before Refactoring

Here is a standalone test that is completely meaningful even if slightly long:

~~~java
package example.maintenance;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import org.junit.jupiter.api.Test;

class CheckoutWithoutHelpersTest {
    @Test
    void chargesThreeBooksAndPublishesReceipt() {
        CatalogPort catalog = mock(CatalogPort.class);
        PaymentPort payments = mock(PaymentPort.class);
        ReceiptPublisher publisher = mock(ReceiptPublisher.class);

        CheckoutService service =
            new CheckoutService(catalog, payments, publisher);

        CheckoutRequest input =
            new CheckoutRequest("BUYER-7", "SKU-BOOK", 3);

        when(catalog.findQuote("SKU-BOOK"))
            .thenReturn(new PriceQuote(
                "SKU-BOOK", 1_250L, "VND"
            ));
        when(payments.charge("BUYER-7", 3_750L, "VND"))
            .thenReturn("PAY-101");

        CheckoutReceipt actual = service.checkout(input);

        CheckoutReceipt expected = new CheckoutReceipt(
            "BUYER-7", "SKU-BOOK", 3,
            3_750L, "VND", "PAY-101"
        );

        assertEquals(expected, actual);
        verify(catalog).findQuote("SKU-BOOK");
        verify(payments).charge(
            "BUYER-7", 3_750L, "VND"
        );
        verify(publisher).publish(expected);
    }
}
~~~

**Do not rush to refactor a readable test just because it has many lines.** The test above is crystal clear:

- What the real SUT is.
- Which mock returns what data.
- What the input is.
- The expected amount is derived from business requirements, not computed by the SUT itself.
- Which interactions belong to the contract.

When ten tests repeat the three mock creations, the service constructor, and six lines checking receipt fields, then there is enough signal to extract support utilities.

## 6. Wrong Extraction: A "God Helper" That Does Everything

Counter-example:

~~~java
final class BadCheckoutHelper {
    static void happyPathAndAssertEverything() {
        CatalogPort catalog = mock(CatalogPort.class);
        PaymentPort payments = mock(PaymentPort.class);
        ReceiptPublisher publisher = mock(ReceiptPublisher.class);

        when(catalog.findQuote(anyString()))
            .thenReturn(new PriceQuote(
                "SKU-BOOK", 1_250L, "VND"
            ));
        when(payments.charge(
            anyString(), anyLong(), anyString()
        )).thenReturn("PAY-101");

        CheckoutService service =
            new CheckoutService(catalog, payments, publisher);

        CheckoutReceipt receipt = service.checkout(
            new CheckoutRequest("BUYER-7", "SKU-BOOK", 3)
        );

        assertEquals(3_750L, receipt.totalCents());
        verify(publisher).publish(any(CheckoutReceipt.class));
    }
}
~~~

A test calling `BadCheckoutHelper.happyPathAndAssertEverything()` may be only one line long, yet it is a **black box**:

- Fixed inputs are hidden.
- Which mocks were stubbed and how strong/weak the matchers are is hidden.
- The test cannot control error branches or change SKU/quantity.
- Assertions fail to verify the actual amount/currency sent to payment.
- The distinction between fixture, data setup, and oracle is lost.

This helper only "refactors" the surface while destroying reviewability. Do not put this sample code into a suite; it is an anti-pattern.

## 7. Fixture: Who Creates Mocks and Who Owns the SUT?

A good fixture usually answers: **which collaborators participate in this test and how is the SUT wired to them?**

Example helper class in `src/test/java/example/maintenance/CheckoutFixture.java`:

~~~java
package example.maintenance;

final class CheckoutFixture {
    final CatalogPort catalog;
    final PaymentPort payments;
    final ReceiptPublisher publisher;
    final CheckoutService sut;

    CheckoutFixture(
        CatalogPort catalog,
        PaymentPort payments,
        ReceiptPublisher publisher
    ) {
        this.catalog = catalog;
        this.payments = payments;
        this.publisher = publisher;
        this.sut = new CheckoutService(
            catalog, payments, publisher
        );
    }
}
~~~

The fixture **does not** automatically stub catalog price to 1,250, does not make payment succeed, does not call `service.checkout`, and verifies nothing. It only wires dependencies so the reader sees the real SUT under test.

### Fixture Alongside `MockitoExtension`

~~~java
package example.maintenance;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutWithFixtureTest {
    @Mock CatalogPort catalog;
    @Mock PaymentPort payments;
    @Mock ReceiptPublisher publisher;

    private CheckoutFixture fixture;

    @BeforeEach
    void setUp() {
        fixture = new CheckoutFixture(
            catalog, payments, publisher
        );
    }

    // Subsequent @Test methods use fixture.sut
    // and declare their own stubbing/verification.
}
~~~

`MockitoExtension` creates mocks per test under JUnit Jupiter's default `PER_METHOD` lifecycle. The test passes them into the fixture; the fixture does not create a second set of mocks causing instance mismatches.

**Check point:** if `@Mock` fields are managed by the extension, avoid also calling `mock(...)` inside the fixture to create another mock for the same role. The SUT could end up using mock A while the test stubs mock B, leading to "Wanted but not invoked" or default return values.

### When a Factory Fixture Is Clearer

If construction is only a single service constructor line, using `new CheckoutService(...)` directly in `@BeforeEach` may be even clearer than creating a `CheckoutFixture` class. A dedicated fixture class is a conditional choice, not a mandatory rule.

## 8. Builder: Named Test Data with Valid Defaults

Many tests need `CheckoutRequest` with similar default values. Putting long constructors in every test can cause repetition when the schema adds fields. A test-data builder centralizes defaults and lets tests customize important fields.

~~~java
package example.maintenance;

final class CheckoutRequestBuilder {
    private String customerId = "BUYER-7";
    private String sku = "SKU-BOOK";
    private int quantity = 3;

    private CheckoutRequestBuilder() {}

    static CheckoutRequestBuilder aValidRequest() {
        return new CheckoutRequestBuilder();
    }

    CheckoutRequestBuilder withCustomerId(String value) {
        this.customerId = value;
        return this;
    }

    CheckoutRequestBuilder withSku(String value) {
        this.sku = value;
        return this;
    }

    CheckoutRequestBuilder withQuantity(int value) {
        this.quantity = value;
        return this;
    }

    CheckoutRequest build() {
        return new CheckoutRequest(
            customerId, sku, quantity
        );
    }
}
~~~

Usage:

~~~java
import static example.maintenance.CheckoutRequestBuilder.aValidRequest;

CheckoutRequest valid = aValidRequest().build();

CheckoutRequest threeBooks = aValidRequest()
    .withSku("SKU-BOOK")
    .withQuantity(3)
    .build();

CheckoutRequest invalidQuantity = aValidRequest()
    .withQuantity(0)
    .build();
~~~

Key characteristics:

1. `aValidRequest()` always creates a **new builder**, never returning a shared singleton.
2. Defaults are defined in one place, suitable when a test does not care about those fields.
3. `withQuantity(0)` intentionally permits invalid input to test validation.
4. `build()` returns a real record and calls no dependencies.
5. The builder contains no `when/thenReturn/verify/assertEquals`.

### Should a Builder Validate Data Itself?

A test-data builder must allow intentionally creating boundary cases. If `build()` itself throws an error on quantity 0, the test will not be able to verify that `CheckoutService.checkout` handles invalid input, because the test fails before running the SUT.

If a domain record validates itself in its production constructor, choose the right boundary to test: test the record's validation in its own tests; in service tests, use valid data or a properly designed testable object-creation path. Never disable production invariants just to make a builder more convenient.

## 9. Distinguishing Builder, Object Mother, Factory, and Fixture

A simple object mother/factory can also suffice:

~~~java
final class Requests {
    private Requests() {}

    static CheckoutRequest validRequest() {
        return new CheckoutRequest(
            "BUYER-7", "SKU-BOOK", 3
        );
    }

    static CheckoutRequest withQuantity(int quantity) {
        return new CheckoutRequest(
            "BUYER-7", "SKU-BOOK", quantity
        );
    }
}
~~~

Comparison:

| Technique | Strength | When to Use |
| --- | --- | --- |
| Calling record constructor | Most explicit, minimal abstraction | 2–4 fields, not too much repetition |
| Factory / Object Mother | Meaningful data names | A few stable repeated templates |
| Test-data builder | Easy to vary many fields and boundary cases | DTO with many fields, many tests customizing fields |
| Fixture | Manages collaborators and SUT | Multiple tests sharing wiring/lifecycle |
| Assertion helper | Checks a repeated rule | Multi-field assertions or resource protocols |

An `OrderBuilder` constructing orders should not supply a mock repository. A fixture should not have twenty `withSku`, `withQuantity` methods like a data builder. Preserving boundaries is the key to keeping test support code maintainable.

## 10. Helper: Expressing Assertions, Not Controlling the Whole Test

Suppose many tests need to check all six receipt fields and want detailed error messages. You can write an assertion helper:

~~~java
package example.maintenance;

import static org.junit.jupiter.api.Assertions.*;

final class ReceiptAssertions {
    private ReceiptAssertions() {}

    static void assertReceiptContent(
        CheckoutReceipt expected,
        CheckoutReceipt actual
    ) {
        assertNotNull(actual, "receipt must exist");
        assertAll("receipt content",
            () -> assertEquals(
                expected.customerId(),
                actual.customerId(),
                "customerId"
            ),
            () -> assertEquals(
                expected.sku(),
                actual.sku(),
                "sku"
            ),
            () -> assertEquals(
                expected.quantity(),
                actual.quantity(),
                "quantity"
            ),
            () -> assertEquals(
                expected.totalCents(),
                actual.totalCents(),
                "totalCents"
            ),
            () -> assertEquals(
                expected.currency(),
                actual.currency(),
                "currency"
            ),
            () -> assertEquals(
                expected.paymentReference(),
                actual.paymentReference(),
                "paymentReference"
            )
        );
    }
}
~~~

This helper **only asserts the contents** of two receipts. It:

- Does not create mocks.
- Does not stub payment.
- Does not call the SUT.
- Does not build `expected` from `actual`.
- Does not inspect internal production helper methods.
- Is called when the test already has an independent `expected` derived from business requirements.

Usage:

~~~java
CheckoutReceipt expected = new CheckoutReceipt(
    "BUYER-7", "SKU-BOOK", 3,
    3_750L, "VND", "PAY-101"
);

ReceiptAssertions.assertReceiptContent(
    expected, actual
);
~~~

**Do not create a helper if `assertEquals(expected, actual)` is already enough.** Records have value-based `equals`; in many tests, one assertion is clearer than six assertions tucked into another class. Extracting a helper makes sense when the pattern is genuinely repeated and field-specific failure messages reduce diagnosis time.

## 11. Refactored Test: Arrange, Act, Assert Remain Visible

A complete example using **fixture + builder + assertion helper** each in its proper responsibility. Keep `CheckoutFixture`, `CheckoutRequestBuilder`, and `ReceiptAssertions` as defined above in test sources.

~~~java
package example.maintenance;

import static example.maintenance.CheckoutRequestBuilder.aValidRequest;
import static org.mockito.Mockito.*;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutRefactoredTest {
    @Mock CatalogPort catalog;
    @Mock PaymentPort payments;
    @Mock ReceiptPublisher publisher;

    private CheckoutFixture fixture;

    @BeforeEach
    void setUp() {
        fixture = new CheckoutFixture(
            catalog, payments, publisher
        );
    }

    @Test
    void chargesComputedTotalAndPublishesReceipt() {
        CheckoutRequest request = aValidRequest()
            .withSku("SKU-BOOK")
            .withQuantity(3)
            .build();

        when(catalog.findQuote("SKU-BOOK"))
            .thenReturn(new PriceQuote(
                "SKU-BOOK", 1_250L, "VND"
            ));
        when(payments.charge(
            "BUYER-7", 3_750L, "VND"
        )).thenReturn("PAY-101");

        CheckoutReceipt actual =
            fixture.sut.checkout(request);

        CheckoutReceipt expected = new CheckoutReceipt(
            "BUYER-7", "SKU-BOOK", 3,
            3_750L, "VND", "PAY-101"
        );

        ReceiptAssertions.assertReceiptContent(
            expected, actual
        );
        verify(catalog).findQuote("SKU-BOOK");
        verify(payments).charge(
            "BUYER-7", 3_750L, "VND"
        );
        verify(publisher).publish(expected);
    }
}
~~~

All three steps remain clearly visible:

- **Arrange:** builder for the request, stubbing two ports.
- **Act:** calling `fixture.sut.checkout(request)` once.
- **Assert:** comparing the receipt and verifying critical side effects.

The test does not depend on object identity of `CheckoutReceipt`; records have value equality. If the service changes from direct constructor invocation to a mapper while keeping the payload unchanged, the test should remain green.

## 12. Fixtures Must Not Hide Important Stubbing

Problematic example:

~~~java
final class TooCleverFixture {
    // Anti-pattern: constructor creates all mocks,
    // stubs everything, and silently picks the success branch.
    TooCleverFixture() {
        // when(catalog.findQuote(anyString()))
        //     .thenReturn(...);
        // when(payments.charge(...))
        //     .thenReturn(...);
    }
}
~~~

If the fixture always stubs payment to succeed, a test wanting payment to fail has to **override the hidden stub**. With Mockito strict stubbing, the unused original stub can raise warnings or make the test harder to read.

Practical rules:

- **Default wiring** can live in the fixture.
- **Stubbing tied to scenario conditions** should live in the test itself.
- Abstract stubbing only when a pattern is repeated enough and the helper name reveals behavior, such as `givenCatalogHasPrice(...)`.
- Do not create `givenEverythingWorks()`, forcing readers to dig into the helper to understand the test.
- Do not auto-verify in `@AfterEach` or a fixture teardown across every scenario, because error branches may intentionally skip calling dependencies.

### Acceptable Stubbing Helper

If many tests repeat the same quote pattern, a clearly named helper can fit:

~~~java
static void givenCatalogPrice(
    CatalogPort catalog,
    String sku,
    long cents,
    String currency
) {
    when(catalog.findQuote(sku))
        .thenReturn(new PriceQuote(
            sku, cents, currency
        ));
}
~~~

Call site in a test:

~~~java
givenCatalogPrice(catalog, "SKU-BOOK", 1_250L, "VND");
~~~

The reader still sees the SKU, price, and currency. The helper does not also choose a payment outcome or publish. However, if only one or two tests use the pattern, inline `when(...).thenReturn(...)` is usually better.

## 13. Validation Test: Builder Supplies Invalid Input, Fixture Does Not Stub

A clear benefit of separating responsibilities is that invalid-input branch tests are not burdened by useless stubs created by the fixture.

~~~java
@Test
void zeroQuantityNeverCallsDependencies() {
    CheckoutRequest invalid = aValidRequest()
        .withQuantity(0)
        .build();

    assertThrows(
        IllegalArgumentException.class,
        () -> fixture.sut.checkout(invalid)
    );

    verifyNoInteractions(
        catalog, payments, publisher
    );
}
~~~

This snippet requires static imports for `org.junit.jupiter.api.Assertions.assertThrows` and `org.mockito.Mockito.verifyNoInteractions`, or full static imports in the test class.

Catalog is not stubbed because proper validation must stop **before** accessing the catalog. If setup helpers automatically run `when(catalog.findQuote(...))` for every test, this test would contain an unused stub and obscure its intent.

The builder with quantity 0 also clarifies the difference between **intentionally creating invalid data** and **verifying that the SUT must reject it**.

## 14. Missing Quote Test: No Need to Stub Returning Null

By default, an unstubbed Mockito mock returns `null` for methods returning ordinary objects. If the `CatalogPort.findQuote` contract uses `null` to indicate no price exists, the test can rely directly on the default behavior:

~~~java
@Test
void missingQuoteNeverChargesOrPublishes() {
    CheckoutRequest request = aValidRequest()
        .withSku("SKU-MISSING")
        .build();

    assertThrows(
        ProductUnavailableException.class,
        () -> fixture.sut.checkout(request)
    );

    verify(catalog).findQuote("SKU-MISSING");
    verifyNoInteractions(payments, publisher);
}
~~~

When reading the test, the intent "catalog has no quote" might not stand out enough. You can write a comment line or explicitly stub `when(catalog.findQuote("SKU-MISSING")).thenReturn(null)` to express the scenario. However, do not turn it into `givenCatalogMissingAnything()` with hidden side effects.

**Prioritize clarity over line count**, and stay consistent with your team's strict stubbing rules. If the production port returns `Optional<PriceQuote>`, use a real `Optional.empty()` as data and test how the SUT handles it.

## 15. Payment Failure Test: Builder Carries No Mock Responsibility

~~~java
@Test
void declinedPaymentNeverPublishesReceipt() {
    CheckoutRequest request = aValidRequest()
        .withQuantity(2)
        .build();

    when(catalog.findQuote("SKU-BOOK"))
        .thenReturn(new PriceQuote(
            "SKU-BOOK", 1_250L, "VND"
        ));
    when(payments.charge(
        "BUYER-7", 2_500L, "VND"
    )).thenThrow(
        new PaymentDeclinedException("BUYER-7")
    );

    assertThrows(
        PaymentDeclinedException.class,
        () -> fixture.sut.checkout(request)
    );

    verify(payments).charge(
        "BUYER-7", 2_500L, "VND"
    );
    verifyNoInteractions(publisher);
}
~~~

This test verifies both the calculation and payment parameters on the error branch, while protecting the rule not to publish a receipt when payment fails.

If the builder silently stubbed the gateway or the fixture defaulted payment to succeed, this test would have to fight hidden state. The builder only creates the `quantity = 2` request; the test itself decides what the gateway throws.

**Do not test by merely calling `payments.charge(...)` inside `assertThrows`**. That would only verify `thenThrow`, without running the real `CheckoutService`.

## 16. Arithmetic Overflow Case: Helpers Must Not Hide the Oracle

The SUT uses `Math.multiplyExact` to detect overflow. We should test this behavior independently:

~~~java
@Test
void overflowingAmountDoesNotChargeCustomer() {
    CheckoutRequest request = aValidRequest()
        .withQuantity(3)
        .build();

    when(catalog.findQuote("SKU-BOOK"))
        .thenReturn(new PriceQuote(
            "SKU-BOOK", Long.MAX_VALUE, "VND"
        ));

    assertThrows(
        ArithmeticException.class,
        () -> fixture.sut.checkout(request)
    );

    verifyNoInteractions(payments, publisher);
}
~~~

If `PriceQuote` has the maximum `long` unit price, multiplying by 3 overflows. The test expects an exception and no side effects. Do not write a helper `assertTotalIsCorrect()` that computes the expected value using `Math.multiplyExact` itself or a production helper, thereby testing the same algorithm against itself.

For normal amounts, the expected `3_750L` is chosen independently from requirements. For the overflow case, the oracle is **never charge/publish and raise an arithmetic error**, not an arbitrary total value.

## 17. `ArgumentCaptor`: Helpers Should Only Expose the Observed Contract

Sometimes a receipt is a complex object and you want to inspect multiple fields via a captor:

~~~java
import org.mockito.ArgumentCaptor;

ArgumentCaptor<CheckoutReceipt> captor =
    ArgumentCaptor.forClass(CheckoutReceipt.class);

CheckoutReceipt returned = fixture.sut.checkout(
    aValidRequest().build()
);

verify(publisher).publish(captor.capture());

CheckoutReceipt sent = captor.getValue();
ReceiptAssertions.assertReceiptContent(
    returned, sent
);
~~~

The snippet above assumes the test already stubbed catalog/payment as in section 11; it checks that the published receipt matches the returned result, though **it does not yet replace** an independent assertion on the amount. To keep the test strong, you still need an expected value from the contract such as `3_750L` and payment verification.

A helper can wrap capturing when many tests need it:

~~~java
final class ReceiptCapture {
    static CheckoutReceipt captureOnePublishedReceipt(
        ReceiptPublisher publisher
    ) {
        ArgumentCaptor<CheckoutReceipt> captor =
            ArgumentCaptor.forClass(CheckoutReceipt.class);
        verify(publisher).publish(captor.capture());
        return captor.getValue();
    }
}
~~~

The name `captureOnePublishedReceipt` already communicates that the helper **verifies once**. If the helper called `verifyNoMoreInteractions` or checked amounts without stating so in its name, it would hide the contract and make failures hard to understand.

For simple records, a single line `verify(publisher).publish(expected)` is usually better than a helper/captor.

## 18. Fixture, `@BeforeEach`, `@InjectMocks`: Choosing How to Wire Dependencies

There are several ways to construct the SUT. You do not need to apply all of them:

| Option | Advantage | Consideration |
| --- | --- | --- |
| Constructor right in the test | All dependencies are explicit | Repetitive across many tests |
| `@BeforeEach` creating SUT | Less boilerplate, easy to read | Avoid default stubbing for all cases |
| Fixture class receiving mocks from test | Gives a name to complex wiring groups | Only use when the extra abstraction pays off |
| `@InjectMocks` | Mockito attempts to inject mocks into SUT | Injection path can be less explicit; does not prove business wiring |
| Fixture creating `mock(...)` itself | Extension-independent, easy locally | Must use the **exact same instances** to stub and verify |

Minimal example without a fixture class:

~~~java
@ExtendWith(MockitoExtension.class)
class SimpleCheckoutTest {
    @Mock CatalogPort catalog;
    @Mock PaymentPort payments;
    @Mock ReceiptPublisher publisher;

    private CheckoutService service;

    @BeforeEach
    void setUp() {
        service = new CheckoutService(
            catalog, payments, publisher
        );
    }
}
~~~

If there are only three dependencies and a stable constructor, this approach may be the simplest choice. Do not force creating a `CheckoutFixture` just because the lesson mentions fixtures.

### When Not Using `MockitoExtension`

You can have a fixture that creates mocks itself:

~~~java
final class LocalCheckoutFixture {
    final CatalogPort catalog = mock(CatalogPort.class);
    final PaymentPort payments = mock(PaymentPort.class);
    final ReceiptPublisher publisher =
        mock(ReceiptPublisher.class);

    final CheckoutService sut = new CheckoutService(
        catalog, payments, publisher
    );
}
~~~

Each test must create its own `new LocalCheckoutFixture()`. Never create a `static final LocalCheckoutFixture SHARED`. If you want strict stubbing and Mockito session management via the extension, use `@Mock` and pass them into the fixture as in section 7.

## 19. `@BeforeEach` Only Sets Up Common Ground, Not One Story for Every Test

`@BeforeEach` is great for providing the SUT and mocks. However, if you write:

~~~java
@BeforeEach
void setUp() {
    fixture = new CheckoutFixture(
        catalog, payments, publisher
    );

    when(catalog.findQuote(anyString()))
        .thenReturn(new PriceQuote(
            "SKU-BOOK", 1_250L, "VND"
        ));
    when(payments.charge(
        anyString(), anyLong(), anyString()
    )).thenReturn("PAY-101");
}
~~~

then every test, including validation, gets both collaborators stubbed even when its branch never calls those mocks. With Mockito strict stubbing, that can trigger `UnnecessaryStubbingException`. More importantly, it becomes hard to see what data drives each scenario.

Better choice:

~~~java
@BeforeEach
void setUp() {
    fixture = new CheckoutFixture(
        catalog, payments, publisher
    );
}

// Each @Test stubs its own branch.
~~~

If many tests genuinely share part of Arrange, use a clearly named `givenCatalogPrice(...)` helper or a nested test class describing the context; do not default to one "happy path" for the entire test suite.

## 20. Builders and Mutable Objects: Cross-Test State Leakage

The builder in section 8 has mutable fields to support chaining, yet `build()` returns an immutable record and `aValidRequest()` creates a fresh builder. Those are two crucial decisions.

**Counter-example:**

~~~java
static final CheckoutRequestBuilder SHARED =
    CheckoutRequestBuilder.aValidRequest();

@Test
void testA() {
    CheckoutRequest a = SHARED
        .withQuantity(0)
        .build();
}

@Test
void testB() {
    CheckoutRequest b = SHARED.build();
    // May carry over quantity = 0 from testA.
}
~~~

Test B can depend on the execution order of test A; when parallel execution is enabled, the issue becomes even harder to diagnose.

**Correct:**

~~~java
@Test
void testA() {
    CheckoutRequest a = aValidRequest()
        .withQuantity(0)
        .build();
}

@Test
void testB() {
    CheckoutRequest b = aValidRequest().build();
}
~~~

Both use fresh builders, with no shared state. Also avoid returning a mutable `List`/`Map` from a builder and sharing it across tests. If a record holds a collection, make an immutable copy when the contract requires it:

~~~java
List<String> tags = List.copyOf(inputTags);
~~~

Do not force every object in production to be immutable; the goal here is fixtures and test data with clear lifecycles and no unintended state leakage.

## 21. Builder Defaults: Choose Values That Expose Bugs Rather Than Hiding Them

Valid defaults are convenient, but they can accidentally weaken tests.

For instance, picking `quantity = 1` as the default for all pricing scenarios. If the service has a bug where it forgets to multiply by quantity, the test still passes because `unitPrice × 1 = unitPrice`.

The builder in this lesson intentionally uses `quantity = 3` so happy-path tests can catch this bug. When quantity matters to the test's name, calling `withQuantity(3)` directly in the test helps reviewers see the requirement.

| Value | What Should the Default Do? | When to State Explicitly in the Test? |
| --- | --- | --- |
| Customer ID | Fixed, valid value | When testing identity or authorization |
| SKU | A familiar SKU | When testing lookup/routing |
| Quantity | Valid and discriminating | When testing multiplication, validation, limits |
| Currency | If in a quote builder, use a valid code | When testing conversion/mapping |
| Timestamps | Fixed via `Clock` | When testing expiry/ordering |
| Random ID | Do not generate silently at random | When testing idempotency/correlation |

Do not obtain `expected` by calling the same helper as `actual` if both go through a buggy helper. Tests still need an independent oracle: three items at 1,250 must charge 3,750 VND.

## 22. Assertion Abstraction Must Not Turn Expected into a Copy of Actual

**Dangerous counter-example:**

~~~java
static void assertReceiptLooksValid(CheckoutReceipt actual) {
    CheckoutReceipt expected = new CheckoutReceipt(
        actual.customerId(),
        actual.sku(),
        actual.quantity(),
        actual.totalCents(),
        actual.currency(),
        actual.paymentReference()
    );
    assertEquals(expected, actual);
}
~~~

This helper always compares an object with a copy of itself. It protects no pricing rule whatsoever.

A proper assertion helper must receive **expected from the test**:

~~~java
ReceiptAssertions.assertReceiptContent(
    new CheckoutReceipt(
        "BUYER-7", "SKU-BOOK", 3,
        3_750L, "VND", "PAY-101"
    ),
    actual
);
~~~

Or assert directly:

~~~java
assertEquals(3_750L, actual.totalCents());
verify(payments).charge(
    "BUYER-7", 3_750L, "VND"
);
~~~

Quality criterion for a helper: **would a wrong change in the SUT make the test turn red?** If not, the helper is very likely performing a circular check.

## 23. Parameterized Tests: Builders Help Express Boundary Data

For multiple invalid inputs, a builder helps construct distinct cases without repeating the entire constructor:

~~~java
package example.maintenance;

import static example.maintenance.CheckoutRequestBuilder.aValidRequest;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import java.util.stream.Stream;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;

class CheckoutValidationData {
    static Stream<Arguments> invalidRequests() {
        return Stream.of(
            Arguments.of(
                aValidRequest().withQuantity(0).build()
            ),
            Arguments.of(
                aValidRequest().withSku(" ").build()
            ),
            Arguments.of(
                aValidRequest().withCustomerId(null).build()
            )
        );
    }
}
~~~

A test class uses `@MethodSource` for these arguments:

~~~java
@ParameterizedTest
@MethodSource("example.maintenance.CheckoutValidationData#invalidRequests")
void rejectsInvalidRequestsWithoutDependencies(
    CheckoutRequest request
) {
    assertThrows(
        IllegalArgumentException.class,
        () -> fixture.sut.checkout(request)
    );
    verifyNoInteractions(catalog, payments, publisher);
}
~~~

This example assumes the test method belongs to a class with `@BeforeEach` fixture and `@Mock` fields as in section 11. JUnit Jupiter supports referencing a method source in another class when the source method is accessible; if using different packages, adjust visibility or the qualified name. The snippets in this section illustrate **data source** and **test method** separately, rather than a single standalone Java file containing both.

Each `Arguments.of` receives a fresh `CheckoutRequest` record. Never pass a shared mutable builder. Parameterized tests need no stubbing because all cases must stop before reaching dependencies.

## 24. When Should a Helper Contain `verify` and When Should It Not?

A helper checking a repeated protocol can be reasonable, such as "no side effects whatsoever when validation fails":

~~~java
static void assertNoExternalCalls(
    CatalogPort catalog,
    PaymentPort payments,
    ReceiptPublisher publisher
) {
    verifyNoInteractions(
        catalog, payments, publisher
    );
}
~~~

Still, tests are easier to review when seeing explicitly:

~~~java
verifyNoInteractions(catalog, payments, publisher);
~~~

So weigh the **degree of repetition against name clarity**. `assertNoExternalCalls` can serve as a contract oracle for a large group of tests, whereas expected/unexpected calls should never be hidden under a vague name like `verifyEverything()`.

Be especially careful with:

- `verifyNoMoreInteractions(mock1, mock2, ...)` in every test: locks down internal interactions not belonging to the contract.
- `times(1)` on internal read helper calls: fragile during refactoring.
- `InOrder` on independent calls: checks unnecessary ordering.
- `same(expectedDto)` on DTOs with value equality: requires unnecessary identity.
- `reset(mock)` between test phases: usually masks misuse of fixtures and lifecycle.

If two tests genuinely check the same protocol, a helper with a name describing the protocol and clear assertions can help. Otherwise, keep `verify` directly in the test.

## 25. Refactor Step by Step So You Do Not Alter Test Meaning

Do not take a working suite and simultaneously create fixtures, builders, helpers, change matchers, and change expected values. When tests fail, you will not know whether it came from test refactoring or a contract change.

A safe process:

1. **Pick one existing test** with a clear oracle; keep its inputs, expected values, and interaction verifications intact.
2. **Extract only data** using a builder; re-read `expected` and verify the builder produces the exact same input.
3. **Run the same scenario** to confirm behavior is unchanged (this lesson only presents code, without running a build).
4. **Extract only wiring** into a small fixture, ensuring all stubs and verifications still use the exact same mock instances.
5. **Extract repeated assertions** when at least several tests share the same rule; do not create a helper for a single `assertEquals`.
6. **Keep business assumptions in plain sight**: price, quantity, currency, and `paymentReference` should be visible in the test.
7. **Remove unused setup** in `@BeforeEach` or the fixture; do not use `lenient()` to hide it.
8. **Try a hypothetical faulty change**: remove the multiplication or remove publishing; tests must have a chance to catch it.
9. **Try a hypothetical valid refactor**: extract a mapper, swap a helper, change how a record is built; tests should not fail over unimportant details.
10. **Review helper names and lifecycles**: names state one exact responsibility; no static mutable builders or mocks.
11. **Re-read the scenario from the test method** without opening multiple support files; Arrange–Act–Assert must be recognizable.
12. **Only then apply the pattern** to similar tests; do not roll out abstractions broadly before proving their value.

A test refactor is successful when it **lowers future test maintenance cost without weakening the oracle**.

## 26. Common Mistakes and Fixes Table

| Symptom | Possible Cause | Fix |
| --- | --- | --- |
| `Wanted but not invoked` even though service called port | Test stubs/verifies mock A, fixture injects mock B | Explicit constructor injection; one source of mocks per test |
| `UnnecessaryStubbingException` in validation | `@BeforeEach` or fixture stubs all branches | Move stubs into each test |
| Test B depends on running after Test A | Static mutable fixture/builder/fake | Create fresh instances per test |
| "verifyEverything" helper fails after valid refactor | Locks down interaction details | Verify only contract-bound side effects |
| Expected equals actual | Assertion helper copies actual | Independent expected from requirements |
| Quantity 1 test misses forgotten multiplication | Builder default lets mutant pass | Choose quantity 2/3 and assert total |
| Every test must override "success" stubs | Fixture has default stubbing | No stubbing inside fixture constructor |
| `TestUtils` class balloons to hundreds of methods | Mixed responsibilities | Split into data builder, fixture, assertion |
| Multi-line captor just to compare one record | Over-abstraction | `verify(publisher).publish(expected)` |
| Test fails when DTO is recreated | Uses `same` or checks identity | Value equality or `eq` |
| Test duplicates business logic of SUT | Helper computes expected with same algorithm | Literals/expected from contract |
| Test flakes under parallel execution | Shared mutable fixtures/resources | `PER_METHOD`, fresh builders, resource cleanup |
| One-line short test yet unreadable | Helper runs Arrange+Act+Assert | Bring the scenario back into the test method |

## 27. Planning Abstraction Strategy by Test Group

You do not need to add a builder/helper just because you have three tests. Look at which kind of repetition future changes will touch.

**Case A — adding a field to `CheckoutRequest`.** If dozens of tests only care about SKU and quantity, a builder lets you update the default once. However, tests relevant to the new field must explicitly call `withNewField(...)` to protect the logic.

**Case B — changing the SUT constructor, adding `FraudPort`.** A fixture or `@BeforeEach` centralizes wiring. Do not auto-stub the new port "just to pass" if the behavioral change requires additional tests.

**Case C — receipt gains a `taxCents` field.** If the expected record appears in many tests, you can add a `CheckoutReceiptBuilder` or expected factory. However, do not default tax to a value that lets every test ignore tax logic.

**Case D — switching implementation from helper to mapper.** Tests that only assert outputs/side effects should remain green. Tests verifying call counts on internal helpers may fail without any bug.

**Case E — adding a payment-declined branch.** The test needs its own exception stub. Do not let "happy path" stubbing in the fixture dominate every test.

Repeating **meaning** calls for a shared name; repeating **varying input values** may need to stay inside the test so reviewers can compare scenarios.

## 28. Practice Exercises

**Exercise A — classify responsibilities.** For the steps "create CheckoutService from three mocks", "create request with quantity 3", "assert six receipt fields", and "stub gateway to throw exception", choose fixture, builder, assertion helper, or in-test Arrange. Why?

**Exercise B — avoid premature helpers.** A test has a single line `assertEquals(3_750L, actual.totalCents())`. Should you create `TestAssertions.assertTotal(...)`? When might that answer change?

**Exercise C — invalid builder.** Write `aValidRequest().withQuantity(0).build()` and test that `CheckoutService` rejects it. Why shouldn't the builder itself throw an error on quantity 0 if the goal is testing SUT validation?

**Exercise D — fixture instance mismatch.** A test has `@Mock PaymentPort payments`, yet the fixture calls `mock(PaymentPort.class)` itself. Describe a scenario where `verify(payments)` fails even though the service charged, and how to fix it.

**Exercise E — hidden stubbing.** `@BeforeEach` stubs catalog and payment for the happy path. An invalid-request test does not call those ports. What is the issue with strict stubbing, and where should setup move?

**Exercise F — independent expected.** A helper receives `actual`, constructs `expected` by copying all fields from `actual`, and calls `assertEquals`. Why is this a circular test? How should you change the signature?

**Exercise G — choosing quantity.** A builder defaults quantity to 1. An SUT mutant uses unit price directly instead of multiplying by quantity. Why does the happy path stay green? Propose discriminating data.

**Exercise H — payment declined.** Use fixture wiring, a builder with quantity 2, and stub the gateway to throw. Assert the exception on the SUT and verify the publisher receives nothing.

**Exercise I — captor.** If the receipt is a record, when is one line `verify(publisher).publish(expected)` better than `ArgumentCaptor`? When should you use a captor?

**Exercise J — parallel.** A test group shares a static builder and a fake repository. Analyze the source of state leakage and design fresh per-test setup.

**Exercise K — step-by-step refactor.** Choose the order to transform a long test: data → wiring → assertions. Why shouldn't you simultaneously relax/tighten matchers and change business expectations?

**Exercise L — builder vs fixture.** One class contains `withSku`, `withQuantity`, `whenPaymentSucceeds`, and `assertPublished`. Split it into single-responsibility components.

**Exercise M — parameterized test.** Use the builder to create three invalid cases: null customerId, blank SKU, and quantity 0. Write a shared assertion on the SUT and verify no external interactions occur.

**Exercise N — mutation thinking.** List three bugs in `CheckoutService` that refactored tests must catch. Pick the corresponding assertion/verification for each.

**Exercise O — code review.** Two tests share the same three mock-creation lines. Is a fixture mandatory? What additional signals about change, readability, and lifecycle should you look for?

### Answer Hints

| Exercise | Key Point to Hit |
| --- | --- |
| A | Fixture = wiring; builder = data; assertion helper = repeated assertions; stubbing per test |
| B | No; consider when a complex pattern repeats many times |
| C | So the exception originates from the SUT rather than being blocked by the builder |
| D | Two different mocks; fixture must use the exact mock the test stubs/verifies |
| E | Unused stub / `UnnecessaryStubbingException`; separate Arrange per test |
| F | No independent oracle; pass `expected` from the contract |
| G | Multiplying by 1 hides the bug; use quantity 2/3 and explicit expected total |
| H | `assertThrows` on `fixture.sut`, `verifyNoInteractions(publisher)` |
| I | Record value equality suffices; captor when analyzing multi-field payloads or conditions |
| J | Mutable state leaks across tests; create fresh builder/fake, `PER_METHOD` |
| K | Isolate the impact of each refactoring step, keeping the contract intact |
| L | Builder creates requests; fixture wires mocks/SUT; Arrange stubs; helper asserts |
| M | One new builder per case; `assertThrows` on SUT, no port calls |
| N | Wrong total → assert amount; wrong currency → verify payment; forgot publish → verify publisher |
| O | Not mandatory; prioritize readability and abstractions with clear ROI |

## 29. Pre-Merge Checklist for Test Changes

- [ ] I know what the real SUT of each test is.
- [ ] I am not mocking the exact method under verification.
- [ ] The fixture only manages wiring and lifecycle genuinely needing sharing.
- [ ] I do not hide important stubbing inside the fixture constructor.
- [ ] Each test has its own mocks/fakes; no uncontrolled shared mutable state.
- [ ] The builder creates **real data**, without calling ports or executing business logic.
- [ ] Every `aValidRequest()` creates a new builder.
- [ ] The builder has valid defaults and allows invalid cases when testing validation.
- [ ] Defaults do not accidentally mask important business mutants.
- [ ] Expected values and assertions come from an independent contract, not copied from actual.
- [ ] Assertion helpers are named after the rule they protect and do not hide multiple side effects.
- [ ] I do not abstract a simple assertion when it is already readable.
- [ ] Arrange, Act, and Assert remain clear directly inside the test method.
- [ ] `when/thenReturn/thenThrow` only controls the branch belonging to that test.
- [ ] `verify` checks interactions produced by the SUT and belonging to the contract.
- [ ] I do not use `reset` to work around shared fixtures.
- [ ] I do not use `lenient()` to mask leftover setup.
- [ ] I do not verify every getter/helper or enforce unnecessary ordering.
- [ ] DTOs/records are compared by value; `same` is not used unless identity matters.
- [ ] Failure tests verify forbidden side effects did not occur.
- [ ] Each test refactoring change is made incrementally for easy verification.
- [ ] Tests after refactoring still catch previous business bugs.
- [ ] A valid implementation refactor does not force mass test edits when the contract stays unchanged.

### References

- [Mockito — API: Stubbing and Verification](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/Mockito.html)
- [Mockito — ArgumentCaptor](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/ArgumentCaptor.html)
- [Mockito JUnit Jupiter — MockitoExtension](https://javadoc.io/doc/org.mockito/mockito-junit-jupiter/latest/org.mockito.junit.jupiter/org/mockito/junit/jupiter/MockitoExtension.html)
- [JUnit Jupiter — Test Instance Lifecycle, @BeforeEach, Parameterized Tests](https://docs.junit.org/current/user-guide/)
- [Martin Fowler — Test Double](https://martinfowler.com/bliki/TestDouble.html)
- [Martin Fowler — Object Mother](https://martinfowler.com/bliki/ObjectMother.html)

---

**Takeaway:** **A fixture answers "who participates and how are they wired"; a builder answers "what data enters the scenario"; a helper answers "which repeated rule is being verified".** Do not lump all three responsibilities into one `setupEverything()`. Keep stubbing tied to each branch, `expected` independent of the SUT, and verification aligned with business boundaries. A good test after refactoring is **easier to read, still catches real bugs, and does not shatter simply because of a valid implementation change**.
