# Adding Invalid-Data Cases and Uninvoked-Dependency Verifications

## 1. Objective of This Integrated Practice Lesson

In the **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING** module, we practice test doubles and Mockito to isolate dependencies in Java unit tests: stubbing, argument matchers, `verify`, `ArgumentCaptor`, distinguishing mock, stub, fake, and spy, while testing interactions just enough so tests do not break on refactoring.

In the **Integrated Practice** chapter, a single "happy path" test is not enough. Many severe bugs occur **before** the service has valid data or **after** a dependency reports a failure. In those cases, observing **which dependencies were never called** is an essential part of the contract.

For example:

- A request with quantity `0` must be rejected **before** querying the catalog, reserving stock, charging payment, or sending notifications.
- Catalog cannot find the item: the service **did call the catalog**, but must **never reserve stock, charge payment, or send notifications**.
- Out of stock: it **queried catalog and attempted to reserve**, but must **never charge payment or send a success notification**.
- Payment failed: it **reserved stock and called payment**, so you cannot claim "zero interactions with all dependencies"; you must verify **releasing the reserved stock** and **not sending a success notification**.
- Total amount overflow: the calculation must fail **before reserving stock or charging payment**.

The guiding principle throughout is:

> **Do not merely ask "was an exception thrown?"; ask "when the exception occurred, how far did the system get toward any side-effect boundary?"**

### Learning Outcomes

After this lesson, you will be able to:

1. Partition valid data, invalid data, and boundary values.
2. Write `@ParameterizedTest` methods for multiple invalid requests without duplicating fixtures.
3. Use `verifyNoInteractions(...)` at the right time: **after running the SUT** and on the exact group of dependencies.
4. Distinguish `never()`, `verifyNoInteractions(...)`, and `verifyNoMoreInteractions(...)`.
5. Test consecutive rejection layers: validation → catalog → total calculation → inventory → payment → notification.
6. Apply Mockito stubbing and matchers only to collaborators genuinely permitted in each branch.
7. Verify post-failure compensation without mistakenly asserting that an already-used dependency was "never called."
8. Combine `ArgumentCaptor` and `InOrder` when payload or execution sequence is part of the contract.
9. Design negative tests that catch business-logic mutations without coupling tests to internal getters or helpers.
10. Read Mockito error messages to fix root causes rather than adding `lenient()` or deleting assertions.

> Examples assume **Java 17+, JUnit Jupiter, Mockito 5.x**, without starting a Spring context or HTTP server. The production code below is a self-contained exercise and does not claim real distributed transaction guarantees. Order IDs, SKUs, and quantity bounds are **illustrative contracts defined within this lesson**, not universal standards for all systems.

## 2. Distinguishing "Called Nothing" from "Called Nothing Further"

Look at the processing chain:

~~~mermaid
flowchart TD
    R["Request"] --> V{"Valid input?"}
    V -- No --> E1["IllegalArgumentException"]
    V -- Yes --> C["CatalogPort.lookup"]
    C --> Q{"Valid quote?"}
    Q -- No --> E2["Stop: missing/bad quote"]
    Q -- Yes --> M{"Total without overflow?"}
    M -- No --> E3["ArithmeticException"]
    M -- Yes --> I["InventoryPort.reserve"]
    I --> IS{"Reserve succeeded?"}
    IS -- No --> E4["OutOfStockException"]
    IS -- Yes --> P["PaymentGateway.charge"]
    P --> PS{"Payment succeeded?"}
    PS -- No --> X["InventoryPort.release"]
    X --> E5["Throw payment error"]
    PS -- Yes --> N["NotificationGateway.send"]
    N --> OK["Return OrderConfirmation"]
~~~

From the diagram, we can place observation checkpoints:

| Ending branch | Catalog | Inventory | Payment | Notification |
| --- | --- | --- | --- | --- |
| Invalid request | **Not called** | **Not called** | **Not called** | **Not called** |
| Catalog missing product | **Looked up** | Not called | Not called | Not called |
| Bad quote / total overflow | **Looked up** | Not called | Not called | Not called |
| Could not reserve stock | Looked up | **Reserved** | Not called | Not called |
| Payment failed | Looked up | **Reserved, then released** | **Charged** | Not called |
| Success | Looked up | Reserved | Charged | **Sent** |

**Only the first row** allows `verifyNoInteractions(catalog, inventory, payments, notifications)` across **all four** mocks. In subsequent rows, you must pick the exact unused subset or verify specific methods that must not be called.

### Common Mistake

~~~java
// Logically wrong test when catalog was already called to discover the product is missing.
assertThrows(ProductUnavailableException.class,
    () -> service.place(validRequest));

verifyNoInteractions(catalog, inventory, payments, notifications);
~~~

The test fails because `catalog` **had to be called** to discover the missing product. Written properly:

~~~java
verify(catalog).lookup("SKU-BOOK");
verifyNoInteractions(inventory, payments, notifications);
~~~

Key takeaway: verification must reflect the **contract of the branch**, not a blanket slogan of "call no dependencies on error."

## 3. Locking Down the Input Contract Before Writing Tests

So that invalid data has clear expectations, the exercise defines a request as:

- `orderId` must be non-null and match `ORD-[A-Z0-9-]+`, e.g., `ORD-101`.
- `sku` must be non-null and match `SKU-[A-Z0-9-]+`, e.g., `SKU-BOOK`.
- `quantity` must be between **1 and 20**, inclusive.
- Request fields must not be silently `trim()`-med inside the service: strings with leading/trailing whitespace are **malformed** in this lesson.
- The service validates **all inputs before the first port call**.

These rules are specific to this lesson's contract. If a real system allows lowercase, Unicode SKUs, or larger quantities, update production conditions and tests together to match real requirements rather than keeping this regex blindly.

### Equivalence Partitioning

| Field | Typical valid | Invalid | Important boundaries |
| --- | --- | --- | --- |
| Request object | New record | `null` | Call zero dependencies |
| Order ID | `ORD-101` | `null`, empty, `"ORD-1 "` | Regex must match entire string |
| SKU | `SKU-BOOK` | `null`, empty, `sku-book`, `SKU-?` | Distinct formats |
| Quantity | 1, 3, 20 | 0, -1, 21 | 1/20 valid; 0/21 invalid |
| Quote price | 1,250 cents | 0, negative | Very large numbers may overflow |
| Quote currency | `VND` | `null`, blank | Do not pass invalid currency |
| Payment reference | `PAY-101` | `null`, blank string | Do not send success confirmation |

Drafting a table like this keeps you from writing a single test with quantity `0` and assuming validation is fully covered.

## 4. Real Records and Dependencies to Isolate

We use real value objects; **never mock records**:

~~~java
package example.integrated;

record PlaceOrderRequest(
    String orderId,
    String sku,
    int quantity
) {}

record CatalogQuote(
    String sku,
    long unitPriceCents,
    String currency
) {}

record OrderConfirmation(
    String orderId,
    String sku,
    int quantity,
    long totalCents,
    String currency,
    String paymentReference
) {}
~~~

Records provide value-based equality, making them ideal as expected values. Notably, `PlaceOrderRequest` **does not validate inside its constructor** so that we can test **the service's** validation. If a production record enforces invariants in its constructor, test the record and the service separately along their real boundaries rather than disabling constructor checks to force bad data into the service.

The ports:

~~~java
package example.integrated;

interface CatalogPort {
    CatalogQuote lookup(String sku);
}

interface InventoryPort {
    boolean reserve(String sku, int quantity);
    void release(String sku, int quantity);
}

interface PaymentGateway {
    String charge(
        String orderId,
        long totalCents,
        String currency
    );
}

interface NotificationGateway {
    void send(OrderConfirmation confirmation);
}
~~~

Role assignment in unit tests:

- `PlaceOrderService`: **real SUT** that must execute.
- `CatalogPort`: mock supplying lookup/price data.
- `InventoryPort`: mock observing reserve/release.
- `PaymentGateway`: mock supplying payment outcome or throwing errors.
- `NotificationGateway`: mock observing sent events/notifications.
- `PlaceOrderRequest`, `CatalogQuote`, `OrderConfirmation`: **real records**, used as inputs and test oracles.

Never create a mock of `PlaceOrderService` and stub `place(...)`: doing so bypasses all validation logic and side effects we need to verify.

## 5. Exceptions Representing Stop Reasons

Place in package `example.integrated`:

~~~java
package example.integrated;

final class ProductUnavailableException
        extends RuntimeException {
    ProductUnavailableException(String sku) {
        super("Product unavailable: " + sku);
    }
}

final class InvalidCatalogDataException
        extends RuntimeException {
    InvalidCatalogDataException(String sku) {
        super("Invalid catalog quote: " + sku);
    }
}

final class OutOfStockException
        extends RuntimeException {
    OutOfStockException(String sku) {
        super("Out of stock: " + sku);
    }
}

final class PaymentDeclinedException
        extends RuntimeException {
    PaymentDeclinedException(String orderId) {
        super("Payment declined: " + orderId);
    }
}
~~~

The example uses `IllegalArgumentException` for bad requests, `ArithmeticException` on multiplication overflow, and domain-specific exceptions for other business stops. Exception messages here are fixed for illustration; in real code, assert messages only when the wording is part of the contract, avoiding brittle coupling to internal phrasing.

## 6. Real Service: Validation Must Run Before Any Side Effect

~~~java
package example.integrated;

final class PlaceOrderService {
    private final CatalogPort catalog;
    private final InventoryPort inventory;
    private final PaymentGateway payments;
    private final NotificationGateway notifications;

    PlaceOrderService(
        CatalogPort catalog,
        InventoryPort inventory,
        PaymentGateway payments,
        NotificationGateway notifications
    ) {
        this.catalog = catalog;
        this.inventory = inventory;
        this.payments = payments;
        this.notifications = notifications;
    }

    OrderConfirmation place(PlaceOrderRequest request) {
        validate(request);

        CatalogQuote quote = catalog.lookup(request.sku());
        if (quote == null) {
            throw new ProductUnavailableException(
                request.sku()
            );
        }
        if (!request.sku().equals(quote.sku())
                || quote.unitPriceCents() <= 0
                || quote.currency() == null
                || quote.currency().isBlank()) {
            throw new InvalidCatalogDataException(
                request.sku()
            );
        }

        // Compute before reserving to avoid side effects on overflow.
        long total = Math.multiplyExact(
            quote.unitPriceCents(),
            request.quantity()
        );

        boolean reserved = inventory.reserve(
            request.sku(), request.quantity()
        );
        if (!reserved) {
            throw new OutOfStockException(request.sku());
        }

        String paymentReference;
        try {
            paymentReference = payments.charge(
                request.orderId(), total, quote.currency()
            );
            if (paymentReference == null
                    || paymentReference.isBlank()) {
                throw new PaymentDeclinedException(
                    request.orderId()
                );
            }
        } catch (RuntimeException paymentFailure) {
            // Simple compensation for this exercise.
            inventory.release(
                request.sku(), request.quantity()
            );
            throw paymentFailure;
        }

        OrderConfirmation confirmation =
            new OrderConfirmation(
                request.orderId(),
                request.sku(),
                request.quantity(),
                total,
                quote.currency(),
                paymentReference
            );
        notifications.send(confirmation);
        return confirmation;
    }

    private static void validate(PlaceOrderRequest request) {
        if (request == null
                || request.orderId() == null
                || !request.orderId().matches(
                    "ORD-[A-Z0-9-]+"
                )
                || request.sku() == null
                || !request.sku().matches(
                    "SKU-[A-Z0-9-]+"
                )
                || request.quantity() < 1
                || request.quantity() > 20) {
            throw new IllegalArgumentException(
                "Invalid order request"
            );
        }
    }
}
~~~

### Why Does Step Order Matter?

**Validation** comes first. If someone moves `catalog.lookup` ahead of `validate`, invalid-data tests must catch an unauthorized dependency call.

**Total calculation** precedes `inventory.reserve`. Moving reserve before multiplication would allow overflow cases to trigger a stock reservation side effect even though payment can never proceed.

**Reserve** precedes charge. If stock is unavailable, the service does not charge.

**Post-payment-error compensation:** if payment declines or returns a blank payment reference, the service calls `release` and rethrows the error. It **never** calls notification.

**Notification** occurs only after obtaining a valid payment reference.

> Limitation: this is a simplified synchronous model. In distributed systems, a payment timeout may mean the request was already processed while the client missed the response; releasing inventory immediately can cause inconsistency. Retry rules, idempotency, outboxes, transactions, and unknown states require dedicated design and testing. Mock tests do not prove commits on a real database or payment provider.

## 7. Test Environment Setup and Minimal Fixture

Projects typically need compatible test dependencies:

- JUnit Jupiter API/engine.
- Mockito Core.
- `mockito-junit-jupiter` for `MockitoExtension`.
- A build test runner (Maven Surefire or Gradle test task with JUnit Platform enabled).

Spring Boot is not required to unit test this service. A clean test skeleton:

~~~java
package example.integrated;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

import java.util.stream.Stream;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;
import org.mockito.ArgumentCaptor;
import org.mockito.InOrder;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class PlaceOrderServiceTest {
    @Mock CatalogPort catalog;
    @Mock InventoryPort inventory;
    @Mock PaymentGateway payments;
    @Mock NotificationGateway notifications;

    private PlaceOrderService service;

    @BeforeEach
    void setUp() {
        service = new PlaceOrderService(
            catalog, inventory, payments, notifications
        );
    }

    private static PlaceOrderRequest validRequest() {
        return new PlaceOrderRequest(
            "ORD-101", "SKU-BOOK", 3
        );
    }

    private static CatalogQuote validQuote() {
        return new CatalogQuote(
            "SKU-BOOK", 1_250L, "VND"
        );
    }

    // Add the tests from the following sections to this class.
}
~~~

The helpers `validRequest()` and `validQuote()` **only create real records**; they do not stub mocks. Each test gets fresh mocks thanks to JUnit's default `PER_METHOD` lifecycle and `MockitoExtension`.

**Do not stub inside `@BeforeEach`:** for invalid requests, zero dependencies are called; shared catalog/payment stubs are both redundant and likely to trigger Mockito strict-stubbing warnings.

To make the examples easy to copy, the `@Test` and `@ParameterizedTest` methods below are meant to be **placed inside `PlaceOrderServiceTest`** shown in this section. Each code block is a group of test methods, not a standalone Java file.

## 8. Core Exercise: Many Bad Inputs, One Invariant

Instead of copying ten identical tests, use a JUnit Jupiter parameterized test:

~~~java
static Stream<Arguments> invalidRequests() {
    return Stream.of(
        Arguments.of(
            "null request",
            (PlaceOrderRequest) null
        ),
        Arguments.of(
            "null orderId",
            new PlaceOrderRequest(
                null, "SKU-BOOK", 3
            )
        ),
        Arguments.of(
            "blank orderId",
            new PlaceOrderRequest(
                " ", "SKU-BOOK", 3
            )
        ),
        Arguments.of(
            "orderId with trailing space",
            new PlaceOrderRequest(
                "ORD-101 ", "SKU-BOOK", 3
            )
        ),
        Arguments.of(
            "null sku",
            new PlaceOrderRequest(
                "ORD-101", null, 3
            )
        ),
        Arguments.of(
            "blank sku",
            new PlaceOrderRequest(
                "ORD-101", "  ", 3
            )
        ),
        Arguments.of(
            "malformed sku",
            new PlaceOrderRequest(
                "ORD-101", "sku-book", 3
            )
        ),
        Arguments.of(
            "sku containing invalid character",
            new PlaceOrderRequest(
                "ORD-101", "SKU-?", 3
            )
        ),
        Arguments.of(
            "quantity equals 0",
            new PlaceOrderRequest(
                "ORD-101", "SKU-BOOK", 0
            )
        ),
        Arguments.of(
            "negative quantity",
            new PlaceOrderRequest(
                "ORD-101", "SKU-BOOK", -1
            )
        ),
        Arguments.of(
            "quantity exceeds limit",
            new PlaceOrderRequest(
                "ORD-101", "SKU-BOOK", 21
            )
        ),
        Arguments.of(
            "excessive quantity",
            new PlaceOrderRequest(
                "ORD-101", "SKU-BOOK",
                Integer.MAX_VALUE
            )
        )
    );
}

@ParameterizedTest(name = "{0}")
@MethodSource("invalidRequests")
void rejectsBadInputBeforeContactingAnyPort(
    String description,
    PlaceOrderRequest request
) {
    assertThrows(
        IllegalArgumentException.class,
        () -> service.place(request)
    );

    verifyNoInteractions(
        catalog, inventory, payments, notifications
    );
}
~~~

This test verifies a **dual contract**:

1. The service rejects invalid input with an exception.
2. **All four ports remain uninvoked**, ensuring no unwanted lookup, reserve, charge, or send occurs.

There are no stubs in this test. If you add:

~~~java
when(catalog.lookup("SKU-BOOK"))
    .thenReturn(validQuote());
~~~

that stubbing is unnecessary for the branch under test; under strict stubbing, the test can fail with `UnnecessaryStubbingException` after running. Do not "fix" it with `lenient()`: simply remove the stub line.

### Why Include Case Names?

Case names in `Arguments.of` identify which input failed in test logs instead of displaying a hard-to-trace "parameterized test invocation #7." When testing diverse inputs, descriptive case names are part of maintainability.

## 9. Placing `verifyNoInteractions` in the Right Position

Minimal order for a negative test:

~~~java
// Arrange: create real SUT and bad input.
// Do not stub anything because bad input must stop before dependencies.

assertThrows(
    IllegalArgumentException.class,
    () -> service.place(new PlaceOrderRequest(
        "ORD-101", "SKU-BOOK", 0
    ))
);

// Assert AFTER Act:
verifyNoInteractions(
    catalog, inventory, payments, notifications
);
~~~

Counterexample:

~~~java
verifyNoInteractions(catalog, inventory, payments, notifications);

// SUT has not been called yet at verify time, so the assertion passes vacuously.
service.place(invalidRequest);
~~~

If verification occurs **before** calling the SUT, it fails to guard against the SUT making forbidden calls right afterward. Always place it after Act, alongside the exception assertion.

Another counterexample:

~~~java
assertThrows(
    IllegalArgumentException.class,
    () -> validateRequestLocally(request)
);
verifyNoInteractions(catalog, inventory, payments, notifications);
~~~

If a test merely invokes a validation helper written inside the test instead of `service.place(request)`, it proves nothing about the SUT. The exception must come from the **production method under test**.

## 10. Happy-Path Test as a Control Reference

To prove negative tests are meaningful, you need at least one valid-input test that exercises the full pipeline:

~~~java
@Test
void validOrderReservesChargesAndNotifies() {
    when(catalog.lookup("SKU-BOOK"))
        .thenReturn(validQuote());
    when(inventory.reserve("SKU-BOOK", 3))
        .thenReturn(true);
    when(payments.charge(
        "ORD-101", 3_750L, "VND"
    )).thenReturn("PAY-101");

    OrderConfirmation actual =
        service.place(validRequest());

    OrderConfirmation expected =
        new OrderConfirmation(
            "ORD-101", "SKU-BOOK", 3,
            3_750L, "VND", "PAY-101"
        );

    assertEquals(expected, actual);
    verify(catalog).lookup("SKU-BOOK");
    verify(inventory).reserve("SKU-BOOK", 3);
    verify(payments).charge(
        "ORD-101", 3_750L, "VND"
    );
    verify(notifications).send(expected);
    verify(inventory, never())
        .release(anyString(), anyInt());
}
~~~

Three noteworthy points:

- `thenReturn` only configures dependency responses, not the final expected outcome.
- The real SUT calculates `1_250 × 3 = 3_750` and builds `OrderConfirmation`.
- `verify(inventory, never()).release(...)` **forbids only the release operation**; inventory is still allowed (and required) to receive `reserve`.

Never use `verifyNoInteractions(inventory)` on the happy path, as it contradicts `reserve` having occurred.

## 11. Valid Boundary Data: Do Not Accidentally Reject 1 and 20

Invalid-validation cases alone do not prove the boundaries are right. For valid boundary quantities `1` and `20`, the service must still succeed:

~~~java
@ParameterizedTest
@MethodSource("validBoundaries")
void acceptsQuantityAtValidBoundaries(
    int quantity,
    long expectedTotal
) {
    when(catalog.lookup("SKU-BOOK"))
        .thenReturn(validQuote());
    when(inventory.reserve("SKU-BOOK", quantity))
        .thenReturn(true);
    when(payments.charge(
        "ORD-101", expectedTotal, "VND"
    )).thenReturn("PAY-BOUNDARY");

    OrderConfirmation confirmation = service.place(
        new PlaceOrderRequest(
            "ORD-101", "SKU-BOOK", quantity
        )
    );

    assertEquals(quantity, confirmation.quantity());
    assertEquals(expectedTotal, confirmation.totalCents());
    verify(inventory).reserve("SKU-BOOK", quantity);
    verify(payments).charge(
        "ORD-101", expectedTotal, "VND"
    );
    verify(notifications).send(confirmation);
}

static Stream<Arguments> validBoundaries() {
    return Stream.of(
        Arguments.of(1, 1_250L),
        Arguments.of(20, 25_000L)
    );
}
~~~

A common bug is implementing `quantity >= 20` instead of `> 20`: the quantity `20` test catches it. Likewise, `quantity <= 1` instead of `< 1` is caught by the quantity `1` test.

**Lesson:** test both **just outside the boundary** and **right on the boundary**, because each group catches a different class of off-by-one bugs.

## 12. Catalog Not Found: Only Downstream Steps Are Forbidden

With a valid request, the service must call the catalog to learn the SKU does not exist. Mockito returns `null` by default for unstubbed object-returning methods, though explicitly writing `thenReturn(null)` makes the intent clearer:

~~~java
@Test
void missingProductNeverReservesOrCharges() {
    when(catalog.lookup("SKU-BOOK"))
        .thenReturn(null);

    assertThrows(
        ProductUnavailableException.class,
        () -> service.place(validRequest())
    );

    verify(catalog).lookup("SKU-BOOK");
    verifyNoInteractions(
        inventory, payments, notifications
    );
}
~~~

This is an essential contrast with `invalidRequests`: catalog **is allowed and expected** to be called. Applying `verifyNoInteractions(catalog, ...)` here would contradict the business flow.

Depending on the API, a catalog might return `Optional<CatalogQuote>`, map HTTP 404, or throw a dedicated exception. When the contract changes, adapt stubs and assertions to the real boundary rather than forcing every provider to return `null`.

## 13. Bad Quote: Never Trust Unvalidated External Data

Even when the input request is valid, data returned by a dependency can still be wrong:

- Quote carries a SKU different from the request.
- Unit price is `0` or negative.
- Currency is `null` or whitespace-only.

The SUT must reject these cases **before reserving stock or charging payment**.

~~~java
static Stream<Arguments> invalidQuotes() {
    return Stream.of(
        Arguments.of(
            "mismatched SKU",
            new CatalogQuote(
                "SKU-OTHER", 1_250L, "VND"
            )
        ),
        Arguments.of(
            "zero unit price",
            new CatalogQuote(
                "SKU-BOOK", 0L, "VND"
            )
        ),
        Arguments.of(
            "negative unit price",
            new CatalogQuote(
                "SKU-BOOK", -100L, "VND"
            )
        ),
        Arguments.of(
            "null currency",
            new CatalogQuote(
                "SKU-BOOK", 1_250L, null
            )
        ),
        Arguments.of(
            "blank currency",
            new CatalogQuote(
                "SKU-BOOK", 1_250L, " "
            )
        )
    );
}

@ParameterizedTest(name = "{0}")
@MethodSource("invalidQuotes")
void rejectsInvalidCatalogQuoteBeforeSideEffects(
    String description,
    CatalogQuote badQuote
) {
    when(catalog.lookup("SKU-BOOK"))
        .thenReturn(badQuote);

    assertThrows(
        InvalidCatalogDataException.class,
        () -> service.place(validRequest())
    );

    verify(catalog).lookup("SKU-BOOK");
    verifyNoInteractions(
        inventory, payments, notifications
    );
}
~~~

Do **not** call `verifyNoInteractions` on catalog in this branch: the SUT just used catalog to retrieve the data it flagged as invalid.

The distinction between *request validation* and *dependency response validation* is critical. Bad requests must halt before **any** dependency. Bad quotes can only be detected **after** calling the catalog.

## 14. Overflow: Price Looked Up, Yet Zero Side Effects Created

Suppose the catalog reports a unit price of `Long.MAX_VALUE`. With a valid quantity of `3`, the product cannot fit in a `long`. Because the service calls `Math.multiplyExact` before reserving, a test can verify:

~~~java
@Test
void overflowingTotalDoesNotReserveOrCharge() {
    when(catalog.lookup("SKU-BOOK"))
        .thenReturn(new CatalogQuote(
            "SKU-BOOK", Long.MAX_VALUE, "VND"
        ));

    assertThrows(
        ArithmeticException.class,
        () -> service.place(validRequest())
    );

    verify(catalog).lookup("SKU-BOOK");
    verifyNoInteractions(
        inventory, payments, notifications
    );
}
~~~

Mutation thinking: if someone reorders the service to call `inventory.reserve(...)` **before** multiplication, the same exception type may still be thrown, yet inventory has already received a reserve call. `verifyNoInteractions(inventory, ...)` catches that unintended side effect.

**Asserting the exception alone is not enough** when the contract also forbids side effects.

## 15. Out of Stock: Reserve Was Called, Charge Must Be Forbidden

~~~java
@Test
void insufficientStockDoesNotChargeOrNotify() {
    when(catalog.lookup("SKU-BOOK"))
        .thenReturn(validQuote());
    when(inventory.reserve("SKU-BOOK", 3))
        .thenReturn(false);

    assertThrows(
        OutOfStockException.class,
        () -> service.place(validRequest())
    );

    verify(catalog).lookup("SKU-BOOK");
    verify(inventory).reserve("SKU-BOOK", 3);
    verify(inventory, never())
        .release(anyString(), anyInt());
    verifyNoInteractions(payments, notifications);
}
~~~

In this case:

- `catalog` performed a lookup.
- `inventory` was called to attempt a reservation.
- `payments` was not called: do not charge when stock is missing.
- `notifications` was not called: do not send completion notice.
- `release` was not called because the reservation failed in this example's contract.

Use `verify(inventory, never()).release(...)` instead of `verifyNoInteractions(inventory)` because inventory was legitimately used.

If an inventory API's `reserve` returned a "partial reservation" status instead of an all-or-nothing boolean, the release contract would differ. Tests must follow the exact semantics of the port.

## 16. Payment Declined: Verify Compensation and No Notification

In this branch, three dependencies were called or conditionally called. We cannot say "no mocks were called." Instead, verify accurately:

~~~java
@Test
void declinedPaymentReleasesReservationAndDoesNotNotify() {
    when(catalog.lookup("SKU-BOOK"))
        .thenReturn(validQuote());
    when(inventory.reserve("SKU-BOOK", 3))
        .thenReturn(true);
    when(payments.charge(
        "ORD-101", 3_750L, "VND"
    )).thenThrow(
        new PaymentDeclinedException("ORD-101")
    );

    assertThrows(
        PaymentDeclinedException.class,
        () -> service.place(validRequest())
    );

    // Order matters here because it protects compensation.
    InOrder order = inOrder(inventory, payments);
    order.verify(inventory).reserve("SKU-BOOK", 3);
    order.verify(payments).charge(
        "ORD-101", 3_750L, "VND"
    );
    order.verify(inventory).release("SKU-BOOK", 3);

    verifyNoInteractions(notifications);
}
~~~

**Why use `InOrder`?** Under this contract, `release` must run after `reserve` succeeds and `charge` fails. `InOrder` checks the critical sequence; there is no need to verify order across internal calls that do not matter.

**Why not `verifyNoInteractions(inventory, payments)`?** Both ports are precisely the dependencies that must be called to detect and handle the error. Only `notifications` must stay completely "silent."

### Limits of Mocked Compensation

A mock `inventory.release` is just a Java invocation; it does not prove stock counts in a database were restored or that the payment provider did not capture funds. Integration tests with stateful fakes or real systems must guard that boundary at the proper level. This test only proves **the service issued the release command** per contract.

## 17. Payment Returning Blank Reference: Must Also Roll Back Reservation

Not only exceptions: data returned from payment can be invalid. In this example, a `null` or whitespace reference counts as a failure.

~~~java
@ParameterizedTest
@MethodSource("invalidPaymentReferences")
void invalidPaymentReferenceReleasesInventory(
    String description,
    String badPaymentReference
) {
    when(catalog.lookup("SKU-BOOK"))
        .thenReturn(validQuote());
    when(inventory.reserve("SKU-BOOK", 3))
        .thenReturn(true);
    when(payments.charge(
        "ORD-101", 3_750L, "VND"
    )).thenReturn(badPaymentReference);

    assertThrows(
        PaymentDeclinedException.class,
        () -> service.place(validRequest())
    );

    verify(payments).charge(
        "ORD-101", 3_750L, "VND"
    );
    verify(inventory).release("SKU-BOOK", 3);
    verifyNoInteractions(notifications);
}

static Stream<Arguments> invalidPaymentReferences() {
    return Stream.of(
        Arguments.of(
            "null reference", (String) null
        ),
        Arguments.of(
            "blank reference", " "
        )
    );
}
~~~

Here:

- `thenReturn(null)` simulates bad data **from the dependency**, not a bad request.
- Payment was called; you must not assert `verifyNoInteractions(payments)`.
- Inventory reserved and released; you must not assert `verifyNoInteractions(inventory)`.
- Notification was never called; `verifyNoInteractions(notifications)` is correct.

Depending on a real payment port, a blank reference might map to another exception or status code; this lesson explicitly defines its semantics so tests have a concrete oracle.

## 18. `ArgumentCaptor`: Checking Exact Payload on the Happy Path

Saying notification "was called" is insufficient if the payload could have the wrong `orderId`, `total`, or `currency`. A captor inspects data **constructed and sent by the SUT**:

~~~java
@Test
void sendsExactConfirmationPayload() {
    when(catalog.lookup("SKU-BOOK"))
        .thenReturn(validQuote());
    when(inventory.reserve("SKU-BOOK", 3))
        .thenReturn(true);
    when(payments.charge(
        "ORD-101", 3_750L, "VND"
    )).thenReturn("PAY-101");

    OrderConfirmation result =
        service.place(validRequest());

    ArgumentCaptor<OrderConfirmation> captor =
        ArgumentCaptor.forClass(OrderConfirmation.class);

    verify(notifications).send(captor.capture());
    OrderConfirmation sent = captor.getValue();

    assertAll(
        () -> assertEquals("ORD-101", sent.orderId()),
        () -> assertEquals("SKU-BOOK", sent.sku()),
        () -> assertEquals(3, sent.quantity()),
        () -> assertEquals(3_750L, sent.totalCents()),
        () -> assertEquals("VND", sent.currency()),
        () -> assertEquals(
            "PAY-101", sent.paymentReference()
        )
    );
    assertEquals(result, sent);
    verify(payments).charge(
        "ORD-101", 3_750L, "VND"
    );
}
~~~

This test **differs** from the pointless example where a test calls `notifications.send(expected)` itself and captures it back. Here `service.place` is Act; the SUT generates the call.

Because `OrderConfirmation` is a record, in a simple test we could also write:

~~~java
verify(notifications).send(new OrderConfirmation(
    "ORD-101", "SKU-BOOK", 3,
    3_750L, "VND", "PAY-101"
));
~~~

A captor is useful when you want per-field assertions, clearer failure messages, or when handling complex payloads. Do not use a captor simply because Mockito provides the API.

## 19. Three Kinds of Negative Verification: Differing in Scope

### 19.1. `verifyNoInteractions(mock)`

~~~java
verifyNoInteractions(payments, notifications);
~~~

Meaning: **zero invocations** were recorded on those mocks. Use when a branch must stop before touching the port at all.

### 19.2. `verify(mock, never()).method(...)`

~~~java
verify(inventory, never())
    .release(anyString(), anyInt());
~~~

Meaning: **no call matching the matcher was made to this method**; other methods on the same mock may still have been called. Use when `reserve` happened but `release` must never happen.

If you want to forbid a payment charge with **any arguments**, write:

~~~java
verify(payments, never())
    .charge(anyString(), anyLong(), anyString());
~~~

But if the requirement forbids **any operation** on the payment mock, `verifyNoInteractions(payments)` is clearer and stronger. Note that `anyString()` in modern Mockito does not match `null`; if the goal is truly forbidding every call including `null`, `verifyNoInteractions(payments)` covers more than conditional matchers.

### 19.3. `verifyNoMoreInteractions(mock)`

~~~java
verify(inventory).reserve("SKU-BOOK", 3);
verifyNoMoreInteractions(inventory);
~~~

Meaning: after already-verified invocations, **no unverified invocations remain** on the mock. It **does not mean** "the mock was never called." Use when the absence of any other interaction is a strict part of the contract.

**Warning:** sprinkling `verifyNoMoreInteractions(...)` across every test increases brittleness when refactoring adds valid read or logging calls. Prefer verifying what matters instead of freezing the entire implementation.

### Decision Table

| Requirement | Use |
| --- | --- |
| Invalid request must not touch any port | `verifyNoInteractions(catalog, inventory, payments, notifications)` |
| Out of stock: reserved, must not release | `verify(inventory, never()).release(...)` |
| Missing catalog product: do not touch downstream ports | `verifyNoInteractions(inventory, payments, notifications)` |
| Payment failed: charged, must not send notification | `verifyNoInteractions(notifications)` |
| After verified calls, no other interactions allowed | `verifyNoMoreInteractions(mock)` only when truly needed |

## 20. Do Not Confuse Stubbing With an SUT Invocation

Mockito lets you write:

~~~java
when(catalog.lookup("SKU-BOOK"))
    .thenReturn(validQuote());
~~~

That line **registers stubbing** on the mock, not a lookup executed by `PlaceOrderService`. Therefore:

- Stubbing does not prove the service called the catalog.
- If the service stops at validation, the stub goes unused.
- Under strict stubbing, an unused stub may raise an error.
- `verify(catalog).lookup("SKU-BOOK")` is meaningful only after the **real SUT** runs and makes the call.

Counterexample:

~~~java
when(catalog.lookup("SKU-BOOK"))
    .thenReturn(validQuote());

assertEquals(
    validQuote(),
    catalog.lookup("SKU-BOOK")
);
~~~

This test only verifies Mockito's own stubbed behavior. It passes even if `PlaceOrderService` does not exist or is broken. Likewise, calling `notifications.send(...)` directly and verifying it only verifies the test's own action.

**The real SUT must be the source of the interactions you verify.**

## 21. Avoid Using Shared Setup to Force Every Negative Test Through the Happy Path

A common anti-pattern:

~~~java
@BeforeEach
void setUp() {
    service = new PlaceOrderService(
        catalog, inventory, payments, notifications
    );

    // Counterexample: default stubs for every test.
    when(catalog.lookup(anyString()))
        .thenReturn(validQuote());
    when(inventory.reserve(anyString(), anyInt()))
        .thenReturn(true);
    when(payments.charge(
        anyString(), anyLong(), anyString()
    )).thenReturn("PAY-DEFAULT");
}
~~~

In invalid-request tests, the SUT must stop **before all ports**; these three stubs sit unused. In missing-catalog tests, the "happy path" stub has to be overridden. Changing one default can affect multiple tests unexpectedly.

Better approach:

~~~java
@BeforeEach
void setUp() {
    service = new PlaceOrderService(
        catalog, inventory, payments, notifications
    );
}

// Inside each @Test: stub only the ports used in that branch.
~~~

If a large suite needs builders or fixtures, separate responsibilities: fixtures **wire dependencies**, builders **create data**, stubbing **describes the scenario**, and assertions **check the contract**. Do not bundle all four into `setupEverything()`.

## 22. Negative Tests Need Specific Data and Independent Oracles

Avoid choosing values where correct code and buggy code produce the exact same result.

For example, if the happy-path test uses quantity `1`, a mutant that forgets to multiply by quantity still returns the unit price. Choosing quantity `3` lets the test distinguish them:

~~~text
Unit price: 1,250 cents
Quantity: 3
Total to charge: 3,750 cents
~~~

Invalid inputs should also be chosen intentionally:

- `quantity = 0` catches `< 0` instead of `<= 0`.
- `quantity = 21` catches missing upper-bound validation.
- `quantity = 20` confirms the upper boundary remains valid.
- `orderId = "ORD-101 "` catches accepting external whitespace.
- `sku = "sku-book"` catches accepting wrong format if regex is part of the contract.
- Quote price `0` catches `< 0` instead of `<= 0`.
- Quote currency `" "` catches checking only `isEmpty()` instead of `isBlank()`.

### Oracles Must Be Independent of SUT Output

Counterexample:

~~~java
long expectedTotal = actual.totalCents();
assertEquals(expectedTotal, actual.totalCents());
~~~

This line always passes. The test must know `3_750L` from the contract and fixture, not pull the expectation from `actual`.

Similarly, if a test helper calls the exact production algorithm/function under test to compute the expected value, the same bug can appear in both expected and actual.

## 23. Mutation Thinking: Which Faulty Assumptions Will Be Caught?

| Faulty mutation in service | Test that turns red thanks to |
| --- | --- |
| Call catalog **before validate** | `verifyNoInteractions(catalog, ...)` on bad input |
| Allow quantity 0 | Parameterized invalid request |
| Mistakenly reject quantity 20 | Valid boundary 20 test |
| Call inventory before computing total | Overflow test forbids inventory interaction |
| Accept quote with price 0 | Invalid quote test |
| Skip checking catalog SKU matches request | Quote SKU mismatch test |
| Charge even when inventory returns false | `verifyNoInteractions(payments)` in out-of-stock branch |
| Skip release after payment exception | Compensation test `InOrder`/`verify(release)` |
| Send notification on payment exception | `verifyNoInteractions(notifications)` |
| Send confirmation with wrong currency | `ArgumentCaptor` or record equality |
| Skip payment despite inventory success | Happy path `verify(payments).charge(...)` |
| Call reserve twice | Default `times(1)` verification for `reserve` |
| Drop `Math.multiplyExact`, use silently wrapping multiply | Overflow test expecting `ArithmeticException` |

**No single test can catch every bug.** This matrix divides responsibility across branches and shows why multiple targeted negative tests outperform a single generic "an exception was thrown" assertion.

## 24. Verify Order Only When It Is Part of the Contract

Not every interaction requires `InOrder`. For instance, a service might read two independent settings in either order; enforcing an order makes tests fragile.

Here, however:

- `reserve` before `charge` ensures we do not collect money before securing stock.
- `release` after payment failure protects compensation.
- `send` occurs only after payment succeeds.

In the payment-failure branch, the `InOrder` test expressed `reserve → charge → release`. On the happy path, you could write:

~~~java
InOrder order = inOrder(
    inventory, payments, notifications
);

order.verify(inventory)
    .reserve("SKU-BOOK", 3);
order.verify(payments)
    .charge("ORD-101", 3_750L, "VND");
order.verify(notifications)
    .send(new OrderConfirmation(
        "ORD-101", "SKU-BOOK", 3,
        3_750L, "VND", "PAY-101"
    ));
~~~

This snippet runs after calling the SUT in a happy-path test stubbed as in Section 10. If ordering is not required, you can keep independent `verify` calls. **Do not assert execution order merely because the current code happens to run in that sequence.**

In asynchronous processing, the call order recorded by mocks is not necessarily the completion order of real side effects. You need completion synchronization and separate database/broker integration tests to prove that.

## 25. When to Use a Fake Instead of a Mock

The tests in this lesson focus on **whether calls happened** at boundaries, so Mockito mocks fit well. If you want to verify how much stock remains after `reserve`/`release`, a stateful in-memory fake can yield clearer assertions:

~~~java
final class InMemoryInventory implements InventoryPort {
    private int available;

    InMemoryInventory(int available) {
        this.available = available;
    }

    @Override
    public boolean reserve(String sku, int quantity) {
        if (quantity > available) {
            return false;
        }
        available -= quantity;
        return true;
    }

    @Override
    public void release(String sku, int quantity) {
        available += quantity;
    }

    int available() {
        return available;
    }
}
~~~

An additional test:

~~~java
InMemoryInventory inventory =
    new InMemoryInventory(5);

// Call real service with fake inventory, mock catalog/payment...
// After payment failure:
assertEquals(5, inventory.available());
~~~

This fake does not simulate real database transactions/locking and has no thread synchronization. It only validates state semantics within unit-test scope. If the contract requires database constraints, transaction rollback, or preventing overselling under concurrency, you need appropriate integration tests.

**Pick doubles by goal:** mocks for interactions, fakes for state, stubs for data, spies only when partial real behavior is genuinely needed.

## 26. Common Mistakes That Produce False-Positive Tests

| Counterexample | Problem | Fix |
| --- | --- | --- |
| `assertThrows` directly calls a `thenThrow` mock | Tests Mockito itself | `assertThrows` must invoke the real SUT |
| `verifyNoInteractions` before calling SUT | Does not protect Act's side effects | Place after Act |
| Invalid request while `@BeforeEach` stubs all ports | Unused stubs, strictness errors | Stub only branches actually used |
| Catalog null while forbidding catalog interactions | Contradicts lookup flow | Verify catalog was called; forbid downstream ports |
| Payment error while forbidding payment interactions | Payment was legitimately called | Verify charge and forbid notification |
| Out of stock while forbidding inventory interactions | Reserve is how stock shortage is detected | Verify reserve, forbid charge |
| Assert exception only, ignoring side effects | May have charged/notified wrongly | Verify negative interactions |
| `verify(payments).charge(anyString(),anyLong(),anyString())` | Misses wrong amount/currency | Verify exact arguments |
| Blanket `verifyNoMoreInteractions` everywhere | Locks tests to implementation | Use only for strict contracts |
| Using `lenient()` to hide bloated setup | Loses signal of bad fixtures | Remove unused stubbing |
| Mocking request/DTO and stubbing getters | Complex, circular fixtures | Use real records |
| Sharing static mocks across tests | Leaks interaction/stub history | Per-test `MockitoExtension` |
| Quantity 1 used to test multiplication | Missing multiply can still pass | Use quantity 3 |
| Verifying object identity with `same` | Fails when equivalent record is created | Use equality/captor |
| `Thread.sleep` before verifying async | Flaky and lacks synchronization | Wait on completion signal with timeout |

### Distinguishing Mockito Errors From SUT Bugs

- **Wanted but not invoked:** either the service did not call the dependency, or the test verified a **different mock instance** than the one injected.
- **No interactions wanted:** a mock was called when the test expected silence; check whether the call is contractual or an unintended side effect.
- **Too many actual invocations:** a method was called more times than verified; determine if it is a business bug or an overly rigid test.
- **UnnecessaryStubbingException:** unused stub; usually fixed by moving the stub to the matching test rather than reaching for `lenient`.
- **PotentialStubbingProblem:** stubbed arguments did not match invocation under strictness; inspect what the SUT passed rather than widening matchers blindly.
- **Unexpected NullPointerException:** an unstubbed mock returning null can push the SUT down the wrong path; check whether the fixture lacks a stub or production code lacks null handling.

## 27. Strategy for Building a Complete Suite

Do not start with 20 lines of `verify`. Progress through risk layers:

1. **Lock down the business contract:** regexes, quantity range, valid quotes, release rules.
2. **Create the real SUT and per-test port mocks.**
3. **Happy path** proves the pipeline completes with valid data.
4. **Invalid input** verifies all ports stay silent.
5. **Missing/bad quote:** catalog was queried; downstream ports stay silent.
6. **Overflow:** looked up price, did not reserve.
7. **Out of stock:** reserved; did not charge or notify.
8. **Payment failure:** reserved + charged + released; did not notify.
9. **Invalid payment reference:** follows the same compensation policy.
10. **Payload verification** using expected records or captors, without mocking the confirmation itself.
11. **Boundaries 1/20** to avoid falsely rejecting valid inputs.
12. **Mutation thinking** to see if tests catch key faulty changes.

For larger suites, you can group contexts using JUnit Jupiter `@Nested` classes or test-data builders. Never hide business stubbing inside fixture constructors or `setupEverything()` helpers.

## 28. Integrated Practice Matrix

Use this table for self-assessment after adding tests. "Forbidden" means **zero interactions** with the named port unless stated for a specific method.

| ID | Scenario | Expectation | Dependencies used | Dependencies forbidden |
| --- | --- | --- | --- | --- |
| T01 | Null request | `IllegalArgumentException` | None | All |
| T02 | Null/empty/malformed `orderId` | `IllegalArgumentException` | None | All |
| T03 | Null/empty/malformed `sku` | `IllegalArgumentException` | None | All |
| T04 | Quantity 0 / -1 / 21 | `IllegalArgumentException` | None | All |
| T05 | Quantity 1, 20 | Success | Catalog, inventory, payment, notification | Release |
| T06 | Catalog has no quote | `ProductUnavailableException` | Catalog | Inventory, payment, notification |
| T07 | Quote mismatches SKU/price/currency | `InvalidCatalogDataException` | Catalog | Inventory, payment, notification |
| T08 | Total overflow | `ArithmeticException` | Catalog | Inventory, payment, notification |
| T09 | Inventory reserve false | `OutOfStockException` | Catalog, `inventory.reserve` | Payment, notification, `inventory.release` |
| T10 | Payment throws | `PaymentDeclinedException` | Catalog, reserve, charge, release | Notification |
| T11 | Null/blank payment reference | `PaymentDeclinedException` | Catalog, reserve, charge, release | Notification |
| T12 | Standard happy path | Exact `OrderConfirmation` | All success steps | Release |
| T13 | Wrong amount/currency passed | Test must fail | Verify exact payment | — |
| T14 | Notification sent despite payment error | Test must fail | Violates contract | Notification |
| T15 | Catalog called before validation | Test must fail | Violates contract | Catalog in T01–T04 |

T01–T12 belong in the completed test suite. T13–T15 are **hypothetical mutations** to evaluate assertion strength.

## 29. Self-Practice Exercises

**Exercise A — Preconditions.** Add a `customerId` field to the request with the rule "must not be blank." Add parameterized tests and prove all four ports are uninvoked when `customerId` is invalid.

**Exercise B — Quantity boundary.** Change the maximum quantity contract to 50. Update validation and tests for 49, 50, and 51; specify which test catches `>=` used instead of `>`.

**Exercise C — Wrong order.** Temporarily modify the service to call `catalog.lookup` before `validate`. Which tests fail and why? Even if `IllegalArgumentException` is still thrown, what side effect occurred?

**Exercise D — Bad quote.** Add quote cases with `currency = ""` and `currency = " "`. How does `isBlank()` differ from `isEmpty()` in this contract?

**Exercise E — Product unavailable.** Why must you not write `verifyNoInteractions(catalog)`? State the proper `verify` call and which ports truly remained uninvoked.

**Exercise F — Overflow.** Move `Math.multiplyExact` below `inventory.reserve`. Besides the exception, what bug must the overflow test catch?

**Exercise G — Out of stock.** Write a test where `reserve` returns `false`. Why is `verifyNoInteractions(inventory)` wrong while `verify(inventory, never()).release(...)` is right?

**Exercise H — Payment declined.** When the gateway throws an exception, verify `release` receives the exact SKU and quantity, and zero notifications occur.

**Exercise I — Blank reference.** Payment returns `" "` instead of throwing. Verify the service releases stock and does not publish. Why must the test not forbid all interactions with payment?

**Exercise J — Matchers.** Replace amount `3_750L` in verification with `anyLong()`. List three business bugs that could slip past an overly broad matcher.

**Exercise K — Captor.** Convert the happy path to `ArgumentCaptor<OrderConfirmation>`. Assert each field against an expectation computed from the contract, not by comparing `actual` to `captured`.

**Exercise L — Negative verifications.** Contrast with examples from the service: `verifyNoInteractions`, `never()`, and `verifyNoMoreInteractions`. When does the last one make tests brittle?

**Exercise M — Strictness.** Move all three happy-path stubs into `@BeforeEach`; run the validation test. Predict the warning cause and how to fix it without `lenient()`.

**Exercise N — Mock vs. fake.** Replace the inventory mock with `InMemoryInventory` in a payment-failure test. Assert stock before and after. What does this prove, and what does it not prove about a real database?

**Exercise O — Meaningful test.** A test stubs payment to throw an exception and then calls the mock directly inside `assertThrows`. Rewrite it so the real SUT executes and notification is verified to have zero interactions.

**Exercise P — Concurrency.** If `NotificationGateway.send` becomes async, why might the send call not yet be observable immediately after `service.place`? Propose waiting on a completion signal with timeout instead of `Thread.sleep`.

### Self-Grading Criteria

| Exercise | Criteria |
| --- | --- |
| A | Invalid request validated before all ports; `verifyNoInteractions` on all four mocks |
| B | 50 valid, 51 invalid; test both sides of the boundary |
| C | Invalid-input tests catch early catalog access |
| D | `isBlank` catches whitespace-only strings; `isEmpty` does not |
| E | Catalog performed lookup; forbid inventory/payment/notification |
| F | Overflow must occur before reserve, zero side effects |
| G | Inventory received reserve; only release is forbidden |
| H | Reserve → charge → release with exact arguments, no send |
| I | Payment was called; compensation and no-notification verified |
| J | Wrong amount, currency/orderId (if matchers widened on those fields too) |
| K | Captor grabs payload sent by SUT; independent oracle |
| L | NoInteractions forbids all calls, never forbids a method, NoMore forbids unverified calls |
| M | Unused stubs / `UnnecessaryStubbingException`; move stubs into individual tests |
| N | Fake gives real in-memory state; does not test DB transactions/locking |
| O | `assertThrows` must invoke `service.place(...)` |
| P | Wait on future/latch/condition with timeout; do not guess scheduler timing |

## 30. Completion Checklist Before Finishing the Exercise

- [ ] Tests run the **real SUT**, not a mock of the method under test.
- [ ] Fixtures only construct mocks/SUT; no happy-path stubbing shared across all branches.
- [ ] Invalid requests are partitioned by `null`, blank, format, and boundary quantities.
- [ ] Tests verify `quantity = 1` and `quantity = 20` remain valid.
- [ ] Parameterized tests use descriptive case names.
- [ ] Invalid inputs trigger `assertThrows` on `service.place(...)`, never calling a mock directly.
- [ ] After invalid input, `verifyNoInteractions` covers **all** ports.
- [ ] `verifyNoInteractions` appears **after** Act, never before.
- [ ] Missing/bad catalog quotes are verified as **looked up**, forbidding only downstream steps.
- [ ] Overflow causes zero stock reservation, charge, or notification.
- [ ] Out of stock called `reserve` but **never charged or notified**.
- [ ] On payment failure, the service releases the exact SKU and quantity.
- [ ] On payment failure or blank reference, no confirmation is sent.
- [ ] `never()` is used for forbidden methods on a mock that also has valid calls.
- [ ] `verifyNoMoreInteractions` is not confused with `verifyNoInteractions`.
- [ ] Stubbing applies only to dependencies actually used in the test branch.
- [ ] `lenient()` is not used to mask overly broad fixtures.
- [ ] Happy path asserts total against an independent contract oracle, not by echoing stubs.
- [ ] Payment is verified with tightly matched `orderId`, `amount`, and `currency`.
- [ ] Confirmation is a real record; captors/matchers do not enforce unnecessary object identity.
- [ ] `InOrder` applies only to business-meaningful ordering.
- [ ] No shared static mutable mocks or fakes across tests.
- [ ] If async, deterministic completion waiting with timeout is used.
- [ ] Every negative verification can be explained by the pipeline's **stopping point**.
- [ ] Every key test turns red on at least one concrete business-logic mutation.
- [ ] No claims are made about real databases, brokers, or payment providers from mock interactions alone.

### References

- [Mockito — Stubbing, verification, never, verifyNoInteractions API](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/Mockito.html)
- [Mockito — ArgumentCaptor](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/ArgumentCaptor.html)
- [Mockito — InOrder](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/InOrder.html)
- [Mockito JUnit Jupiter — MockitoExtension](https://javadoc.io/doc/org.mockito/mockito-junit-jupiter/latest/org.mockito.junit.jupiter/org/mockito/junit/jupiter/MockitoExtension.html)
- [JUnit Jupiter — Parameterized Tests / MethodSource](https://docs.junit.org/current/user-guide/)
- [Java SE 17 — Math.multiplyExact](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Math.html)

---

**Takeaway:** **Invalid input must be blocked before every dependency; an error from one dependency only justifies "not calling" downstream steps or actions forbidden by contract.** `verifyNoInteractions` is meaningful when that exact group of mocks must stay silent; `never()` fits when one method is forbidden on a mock that still receives other valid calls. Assert exceptions from the **real SUT**, check negative side effects immediately after Act, keep expectations independent of stubbing, and avoid locking tests onto implementation details outside the contract.
