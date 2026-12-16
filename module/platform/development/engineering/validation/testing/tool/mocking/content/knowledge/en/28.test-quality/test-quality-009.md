# Keep Failure Messages Clear Enough to Pinpoint Bugs

A unit test can catch a regression yet still cost the fixer considerable time if the red failure message only prints `expected: true, actual: false`, `Wanted but not invoked`, or an obscure `NullPointerException`. In Java development teams, **diagnostic quality when a test fails** is a vital part of test quality: readers must quickly learn **which contract was violated, which data led to the failure, and which step in the test failed**.

Mockito helps replace external dependencies with mocks/stubs, yet cannot know on its own the business meaning of `"SKU-4"` or why an exact amount must be sent. JUnit Jupiter supplies assertions, test names, messages, and ways to group checks. Combining both tools properly around a **real service** makes failures concrete without sprawling logs or verifying every internal detail.

> Principle: **Every failure should lead the fixer straight to the wrong business decision, mismatched data, or incorrect interaction — rather than forcing them to guess the entire scenario.** However, do not turn failure messages into dumps of every object or leaks of secrets/PII.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish a test's **fault-detection capability** from its **fault-explanation capability**.
2. Name tests by scenario and expected behavior so CI reports carry context.
3. Use `assertEquals(expected, actual)` in the right order and assertions with concrete messages.
4. Use `assertAll(...)` appropriately to surface multiple discrepancies in one result without cluttering tests.
5. Know when to compare an entire record/value object versus individual fields.
6. Distinguish production bugs from setup errors caused by undeclared or mismatched Mockito stubbing.
7. Read `Wanted but not invoked`, `Arguments are different`, and strict-stubbing errors.
8. Use `ArgumentCaptor`, matchers, and `verify(...)` to specify exact data sent to dependencies.
9. Assert exception types, error codes, and causes without depending on non-contractual wording.
10. Diagnose async failures, multi-assertion tests, large fixtures, and messages hiding root causes.
11. Keep tokens, card numbers, sensitive emails, and real user data out of CI failure messages.
12. Review tests against a checklist for accuracy, stability, and post-refactor diagnosability.

## 2. What Must a Good Failure Answer?

A helpful message usually answers four questions:

| Question | Information to Include | What to Exclude |
| --- | --- | --- |
| **What context?** | Test name, scenario, non-sensitive mock IDs | Full requests containing secrets |
| **What contract?** | "Total = unit price × quantity + shipping fee" | Non-contractual helper details |
| **Where did it fail?** | Field `totalMinor` or event `previewCreated` | Just `assertTrue(false)` |
| **Expected vs. actual?** | `expected 255_000, actual 250_000` | Just "Invalid result!" |

Illustrative failure example:

```text
CheckoutPreviewServiceTest
  preview_whenPriceAndShippingAreValid_returnsExactTotal

orderId=O-7, sku=SKU-4, quantity=2, field=totalMinor
expected: <255000>
 but was: <240000>
```

The fixer immediately sees the calculation likely omitted the 15,000 shipping fee. They inspect the result and flow directly, rather than starting by placing breakpoints across the whole test class.

You do not always need long message strings. **A good test name + right-field assertion + expected/actual** is often clear enough.

## 3. Vague Messages Let Bugs Survive Longer

Compare:

```java
// Weak: loses actual values, unclear which field failed.
assertTrue(result.totalMinor() > 0);
```

with:

```java
// Strong: states the formula and exact value.
assertEquals(
        255_000L,
        result.totalMinor(),
        "totalMinor phải bao gồm cả shipping");
```

The first test stays green even if the service drops the shipping fee while keeping the total positive. The second **catches the bug** and points straight to the field.

Yet not every `assertTrue` is bad:

```java
assertTrue(actual.isEmpty(),
        "Không có báo giá thì không được trả preview");
```

When the real contract is a boolean condition, `assertTrue` makes sense. The problem is assertions that are **too weak relative to the business outcome the test must prove**.

## 4. Running Example: Order Preview Service

We use Java 17, JUnit Jupiter, and Mockito. The service takes three ports via constructor:

- `CatalogPricing`: returns product price quotes.
- `ShipmentPricing`: calculates shipping fees.
- `PreviewAudit`: records a successfully calculated preview.

This is the test-double boundary. **`CheckoutPreviewService` must run for real**; never mock the service itself and assert stubbed values.

```mermaid
flowchart LR
    T["JUnit 5 test"] --> S["REAL CheckoutPreviewService"]
    S --> C["CatalogPricing"]
    S --> P["ShipmentPricing"]
    S --> A["PreviewAudit"]
    C -. "Mockito mock" .-> CM["Catalog response"]
    P -. "Mockito mock" .-> PM["Shipping amount"]
    A -. "Mockito mock" .-> AM["Verify event"]
```

In this example, `VND` is represented as integer `long` values in dong units. This avoids `double` for money. Multi-currency applications must define currency unit rules separately rather than assuming every currency divides by 100.

## 5. Java 17 Models and Test Contract

```java
import java.util.Optional;

record CheckoutRequest(
        String orderId,
        String sku,
        int quantity,
        String currency) {
}

record SupplierQuote(
        String sku,
        long unitPriceMinor,
        String currency) {
}

record CheckoutPreview(
        String orderId,
        String sku,
        int quantity,
        long subtotalMinor,
        long shippingMinor,
        long totalMinor) {
}

interface CatalogPricing {
    Optional<SupplierQuote> findPrice(String sku);
}

interface ShipmentPricing {
    long shippingMinor(String sku, int quantity);
}

interface PreviewAudit {
    void previewCreated(String orderId, long totalMinor);
}

final class ItemUnavailableException extends RuntimeException {
    ItemUnavailableException(String sku) {
        super("Không có báo giá cho SKU: " + sku);
    }
}

final class InvalidPriceDataException extends RuntimeException {
    InvalidPriceDataException(String reason) {
        super(reason);
    }
}
```

The `record` types provide value equality, so tests can compare **the entire expected object** without manually writing `equals(...)`.

**Example contract**:

1. Order ID, SKU, and currency must be valid; quantity must be positive.
2. Only currency `"VND"` is accepted in this lesson.
3. `CatalogPricing.findPrice(sku)` returns `Optional.empty()` when no quote exists.
4. `Optional.of(SupplierQuote)` must match SKU, have currency VND, and have non-negative price.
5. Shipping fee cannot be negative.
6. `subtotalMinor = unitPriceMinor × quantity`; `totalMinor = subtotalMinor + shippingMinor`, using overflow-checked arithmetic.
7. Call `PreviewAudit.previewCreated(...)` **only after producing a valid preview**.

When a test turns red, the fixer should recognize **which rule** among these seven no longer holds.

## 6. Real SUT: Enough Branches to Illustrate Failure Messages

```java
import java.util.Objects;
import java.util.Optional;

final class CheckoutPreviewService {
    private final CatalogPricing catalog;
    private final ShipmentPricing shipping;
    private final PreviewAudit audit;

    CheckoutPreviewService(
            CatalogPricing catalog,
            ShipmentPricing shipping,
            PreviewAudit audit) {
        this.catalog = Objects.requireNonNull(catalog);
        this.shipping = Objects.requireNonNull(shipping);
        this.audit = Objects.requireNonNull(audit);
    }

    CheckoutPreview preview(CheckoutRequest request) {
        if (request == null
                || request.orderId() == null
                || request.orderId().isBlank()
                || request.sku() == null
                || request.sku().isBlank()
                || request.quantity() <= 0
                || !"VND".equals(request.currency())) {
            throw new IllegalArgumentException(
                    "Checkout request không hợp lệ");
        }

        Optional<SupplierQuote> result =
                catalog.findPrice(request.sku());
        if (result == null) {
            throw new IllegalStateException(
                    "CatalogPricing vi phạm hợp đồng Optional");
        }

        SupplierQuote quote = result.orElseThrow(
                () -> new ItemUnavailableException(request.sku()));

        if (!request.sku().equals(quote.sku())
                || !"VND".equals(quote.currency())
                || quote.unitPriceMinor() < 0) {
            throw new InvalidPriceDataException(
                    "Báo giá sản phẩm không hợp lệ");
        }

        long subtotal = Math.multiplyExact(
                quote.unitPriceMinor(), request.quantity());

        long shippingAmount = shipping.shippingMinor(
                request.sku(), request.quantity());
        if (shippingAmount < 0) {
            throw new InvalidPriceDataException(
                    "Phí vận chuyển không hợp lệ");
        }

        long total = Math.addExact(subtotal, shippingAmount);
        CheckoutPreview preview = new CheckoutPreview(
                request.orderId(),
                request.sku(),
                request.quantity(),
                subtotal,
                shippingAmount,
                total);

        audit.previewCreated(request.orderId(), total);
        return preview;
    }
}
```

**Why does this code fit learning test diagnostics?**

- It has a success branch and multiple error branches with **distinct business meanings**.
- It has an audit side effect that must be forbidden when a preview cannot be created.
- It has a pricing formula easy to mutate when checking assertion strength.
- It has a dependency returning `Optional`, separating "quote missing" from "mock returned `null` violating contract."
- Constructor injection ensures mocks install cleanly and avoids static/constructor mocking risks.

This is an **illustrative model**, not a production commerce system: taxes, promotions, delivery addresses, authorization, and concurrency are intentionally omitted.

## 7. Setting Up JUnit Jupiter with `MockitoExtension`

```java
import java.util.Optional;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class CheckoutPreviewServiceTest {
    @Mock CatalogPricing catalog;
    @Mock ShipmentPricing shipping;
    @Mock PreviewAudit audit;

    CheckoutPreviewService service;

    @BeforeEach
    void setUp() {
        service = new CheckoutPreviewService(
                catalog, shipping, audit);
    }

    private CheckoutRequest request() {
        return new CheckoutRequest("O-7", "SKU-4", 2, "VND");
    }

    private SupplierQuote validQuote() {
        return new SupplierQuote("SKU-4", 120_000L, "VND");
    }

    // Place the @Test methods from later sections into this class.
}
```

Each test gets fresh mocks/fixtures under JUnit Jupiter and `MockitoExtension` lifecycles. `@BeforeEach` **does not pre-stub** product prices or shipping; each scenario declares the data it needs, avoiding `UnnecessaryStubbingException` when invalid inputs stop before dependencies.

In real projects, import the exact APIs you use rather than wildcards. In this document, `import static ...*` only keeps consecutive snippets concise.

## 8. A Weak Test Can Lack Context in Failures

The snippet below has two flaws:

```java
@Test
void test1() {
    when(catalog.findPrice("SKU-4"))
            .thenReturn(Optional.of(validQuote()));
    when(shipping.shippingMinor("SKU-4", 2))
            .thenReturn(15_000L);

    CheckoutPreview actual = service.preview(request());

    assertTrue(actual.totalMinor() > 0);
    verify(audit).previewCreated(anyString(), anyLong());
}
```

**The name `test1` states no intent.** `totalMinor > 0` passes even if the service forgets to add shipping. `anyString()` and `anyLong()` pass even if the event carries the wrong order ID or wrong total.

This is a case of **low fault-detection quality**, not merely bad failure messages. To get clear failures, first **assert the right contract**.

## 9. Good Style: Scenario-Based Names, Concrete Expected/Actual

```java
@Test
void preview_khiCoBaoGiaVaPhiVanChuyen_traDungTongTien() {
    when(catalog.findPrice("SKU-4"))
            .thenReturn(Optional.of(validQuote()));
    when(shipping.shippingMinor("SKU-4", 2))
            .thenReturn(15_000L);

    CheckoutPreview actual = service.preview(request());

    assertEquals(
            255_000L,
            actual.totalMinor(),
            "totalMinor phải bằng 2 × 120000 + 15000");

    verify(catalog).findPrice("SKU-4");
    verify(shipping).shippingMinor("SKU-4", 2);
    verify(audit).previewCreated("O-7", 255_000L);
}
```

When the total is wrong, the report shows **a test name identifying the branch**, **the asserted field**, **expected/actual**, and the business expression.

Not every check needs an extra message: when the test name is clear and values are concrete, `assertEquals(expected, actual)` may suffice. Messages should **add meaning**, not repeat "test failed."

### Argument Order in `assertEquals` Matters

JUnit Jupiter uses:

```java
assertEquals(expected, actual);
assertEquals(expected, actual, "additional message");
```

**Do not swap `actual` into the first parameter.** Writing `assertEquals(actual, expected)` flips "expected" and "but was" in failure reports, confusing debugging.

## 10. A Good Test Name Is the First Line of the Failure Message

There is no single mandatory naming rule, yet names should reflect:

```text
method_condition_expectedOutcome
```

Examples:

- `preview_khiCoBaoGia_traTongBaoGomShipping`
- `preview_khiKhongTimThayGia_nemItemUnavailable`
- `preview_khiQuantityBangKhong_khongGoiPort`
- `preview_khiShippingAm_khongGhiAudit`
- `preview_khiSubtotalTranSo_nemArithmeticException`

Compared with `testHappy` or `testError`, these names tell CI report readers **the input and business branch** before even opening source code.

You can use JUnit Jupiter's `@DisplayName("...")` for natural wording:

```java
@Test
@org.junit.jupiter.api.DisplayName(
        "Không có giá sản phẩm thì không tạo preview và không audit")
void preview_whenPriceMissing_failsWithoutAudit() {
    // Arrange / Act / Assert in section 14's example.
}
```

Use `@DisplayName` only when it genuinely improves report readability; do not pair a long method name with a duplicate description adding zero extra information.

## 11. Comparing Whole Records: Failure Output Includes Full Data

Because `CheckoutPreview` is a record, we can assert the whole result:

```java
@Test
void preview_khiDuDieuKien_traDayDuTruong() {
    when(catalog.findPrice("SKU-4"))
            .thenReturn(Optional.of(validQuote()));
    when(shipping.shippingMinor("SKU-4", 2))
            .thenReturn(15_000L);

    CheckoutPreview actual = service.preview(request());

    CheckoutPreview expected = new CheckoutPreview(
            "O-7", "SKU-4", 2, 240_000L, 15_000L, 255_000L);

    assertEquals(expected, actual);
}
```

With records, when a component differs, JUnit prints `expected` and `actual` using the record's `toString()`, e.g.:

```text
expected: <CheckoutPreview[orderId=O-7, sku=SKU-4,
quantity=2, subtotalMinor=240000, shippingMinor=15000,
totalMinor=255000]>
 but was: <CheckoutPreview[orderId=O-7, sku=SKU-4,
quantity=2, subtotalMinor=240000, shippingMinor=15000,
totalMinor=240000]>
```

This is an **illustrative message format**, not a guarantee of byte-for-byte output across every JUnit/IDE version.

**Pros:** protects all output fields with very short code.

**Cons:** with large DTOs, readers must scan to spot which component differs. If a DTO contains varying fields like timestamps or random IDs, whole-record comparison locks tests to non-contractual data.

For personal/secret data, a DTO's `toString()` can also expose sensitive values in reports; avoid whole-object assertions on sensitive objects if reports print data needing protection.

## 12. When Should You Assert Individual Fields?

If the goal is checking **a complex formula** or distinguishing multiple fields, you can write:

```java
CheckoutPreview actual = service.preview(request());

assertEquals(240_000L, actual.subtotalMinor(),
        "subtotalMinor = 120000 × 2");
assertEquals(15_000L, actual.shippingMinor(),
        "shippingMinor từ ShipmentPricing");
assertEquals(255_000L, actual.totalMinor(),
        "totalMinor = subtotalMinor + shippingMinor");
```

The drawback of three sequential assertions: **JUnit stops at the first failing assertion**, hiding any remaining mismatched fields. When checks on the same result are independent, `assertAll` collects multiple failures.

However, if one field is a prerequisite for checking the next, do not force all of them to run. For example, `assertNotNull(actual)` before reading `actual.totalMinor()` fits better than a group continuing to dereference `null`.

## 13. `assertAll`: Surface Multiple Discrepancies in One Test Run

JUnit Jupiter's `assertAll(String heading, Executable...)` runs all assertions in the group and aggregates all failures.

```java
@Test
void preview_hienThiSaiLechCuaTungTruong() {
    when(catalog.findPrice("SKU-4"))
            .thenReturn(Optional.of(validQuote()));
    when(shipping.shippingMinor("SKU-4", 2))
            .thenReturn(15_000L);

    CheckoutPreview actual = service.preview(request());

    assertAll("Checkout preview O-7 / SKU-4",
            () -> assertEquals(
                    240_000L, actual.subtotalMinor(), "subtotalMinor"),
            () -> assertEquals(
                    15_000L, actual.shippingMinor(), "shippingMinor"),
            () -> assertEquals(
                    255_000L, actual.totalMinor(), "totalMinor"),
            () -> assertEquals(
                    "O-7", actual.orderId(), "orderId"));

    verify(audit).previewCreated("O-7", 255_000L);
}
```

If both `subtotalMinor` and `totalMinor` are wrong, one report surfaces **multiple errors** instead of just the first. The heading `Checkout preview O-7 / SKU-4` provides context for discrepancies on the same outcome.

**Do not overuse `assertAll`**:

- Call the **SUT exactly once** before the assertion block if one call represents the scenario.
- Prefer **side-effect-free assertions** inside `assertAll`; do not re-invoke the service or payment just to check each field.
- Assertions in the group should not assume earlier assertions passed before dereferencing.
- For a single assertion, direct `assertEquals(...)` is clearer.

Avoid writing:

```java
// Do not run the SUT multiple times just to group assertions:
assertAll("preview",
        () -> assertEquals(240_000L,
                service.preview(request()).subtotalMinor()),
        () -> assertEquals(255_000L,
                service.preview(request()).totalMinor()));
```

If the SUT writes audits or deducts inventory, this creates **two unintended side effects** and noisy failure reports.

## 14. Distinguish "Not Found" from "Test Forgot to Stub"

In the example, `CatalogPricing.findPrice(...)` returns `Optional`. To simulate not found:

```java
@Test
void preview_khiKhongCoBaoGia_nemNotFoundVaKhongAudit() {
    when(catalog.findPrice("SKU-404"))
            .thenReturn(Optional.empty());

    CheckoutRequest input =
            new CheckoutRequest("O-7", "SKU-404", 2, "VND");

    ItemUnavailableException error = assertThrows(
            ItemUnavailableException.class,
            () -> service.preview(input));

    assertTrue(error.getMessage().contains("SKU-404"));
    verify(catalog).findPrice("SKU-404");
    verifyNoInteractions(shipping, audit);
}
```

Stubbing `Optional.empty()` **explicitly** documents the scenario. In some Mockito versions, methods returning `Optional` default to `Optional.empty()` even when unstubbed. A test omitting a response can accidentally pass via default answers rather than intentional not-found modeling.

Never use `thenReturn(null)` to represent `Optional.empty()`. If a port violates contract by returning `null` instead of an `Optional` object, the example service throws `IllegalStateException`, not `ItemUnavailableException`.

### How Stable Should Business Error Messages Be?

If `ItemUnavailableException`'s contract guarantees **the SKU appears in the message**, `contains("SKU-404")` is meaningful. Yet if messages are solely for logging or localization, assert **the exception type, error code, and dedicated fields** rather than a fixed prose string.

Avoid `assertEquals("Không có báo giá cho SKU: SKU-404", error.getMessage())` if a wording tweak that does not change behavior would turn the test red.

## 15. Exceptions: Report Right Type, Right Behavior, Right Cause

Quality tests do not write:

```java
assertThrows(Exception.class,
        () -> service.preview(input));
```

Too broad a type accepts an NPE from a broken fixture, making the test **falsely pass** when intending to verify missing data.

Prefer specific exceptions:

```java
ItemUnavailableException error = assertThrows(
        ItemUnavailableException.class,
        () -> service.preview(input));
```

**Note:** JUnit Jupiter's `assertThrows(Expected.class, ...)` also accepts subclasses of `Expected`. When the contract requires the exact class, use `assertThrowsExactly(...)` on supporting Jupiter versions:

```java
ItemUnavailableException exact = assertThrowsExactly(
        ItemUnavailableException.class,
        () -> service.preview(input));
```

Often, catching subclasses is completely reasonable; choose based on the contract rather than defaulting to `assertThrowsExactly`.

### If the SUT Maps Exceptions from Dependencies

An adapter might throw `CatalogUnavailableException` and the SUT wraps it in `PreviewUnavailableException`. Then the test should assert the **domain-level outer exception**, plus check `getCause()` if preserving the cause is contractual:

```java
PreviewUnavailableException thrown = assertThrows(
        PreviewUnavailableException.class,
        () -> service.preview(input));

assertInstanceOf(
        CatalogUnavailableException.class,
        thrown.getCause());
```

`PreviewUnavailableException` and `CatalogUnavailableException` in this snippet are **hypothetical types from another application**, not part of the `CheckoutPreviewService` demo. Do not paste this into the example test suite without defining those two exceptions and mapping logic.

## 16. When Dependency Data Is Corrupted, Classify Failures Clearly

A network-level valid response can still carry invalid data:

```java
@Test
void preview_khiPriceSaiCurrency_nemInvalidData() {
    when(catalog.findPrice("SKU-4"))
            .thenReturn(Optional.of(
                    new SupplierQuote("SKU-4", 120_000L, "USD")));

    assertThrows(
            InvalidPriceDataException.class,
            () -> service.preview(request()));

    verify(catalog).findPrice("SKU-4");
    verifyNoInteractions(shipping, audit);
}
```

This test clarifies that **USD is not a not-found result**, nor should it silently be treated as VND. A dedicated exception and absence of side effects are far better diagnostic signals than an unexpected NPE during summation.

Similarly, a negative price deserves its own test:

```java
@Test
void preview_khiGiaAm_khongTinhShippingHayAudit() {
    when(catalog.findPrice("SKU-4"))
            .thenReturn(Optional.of(
                    new SupplierQuote("SKU-4", -1L, "VND")));

    assertThrows(
            InvalidPriceDataException.class,
            () -> service.preview(request()));

    verifyNoInteractions(shipping, audit);
}
```

**Do not** feed a negative price into a test expecting `ItemUnavailableException`. Test name, Arrange data, and asserted exception must tell **the exact same business story**.

## 17. Testing Invalid Input: Failures Must Pinpoint the Bad Parameter

`CheckoutPreviewService` rejects invalid input before calling ports:

```java
@Test
void preview_khiQuantityBangKhong_khongGoiDependency() {
    CheckoutRequest input =
            new CheckoutRequest("O-7", "SKU-4", 0, "VND");

    assertThrows(
            IllegalArgumentException.class,
            () -> service.preview(input));

    verifyNoInteractions(catalog, shipping, audit);
}
```

To test multiple invalid order ID variants, use a parameterized test:

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.NullAndEmptySource;
import org.junit.jupiter.params.provider.ValueSource;

@ParameterizedTest(name = "orderId không hợp lệ: [{index}]")
@NullAndEmptySource
@ValueSource(strings = {" ", "  ", "\t"})
void preview_khiOrderIdInvalid_dungTruocIO(String invalidId) {
    CheckoutRequest input =
            new CheckoutRequest(invalidId, "SKU-4", 2, "VND");

    assertThrows(IllegalArgumentException.class,
            () -> service.preview(input));
    verifyNoInteractions(catalog, shipping, audit);
}
```

Here, each input is a **separate run**. Including index in display name helps distinguish failures; if you want the exact value displayed, you can set `name = "orderId={0}"`, while avoiding putting sensitive inputs into test names/reports.

Do not place catalog stubbings into `@BeforeEach` for all invalid-input tests: they are unused because the service stops before I/O, triggering `UnnecessaryStubbingException`.

## 18. Reading Mockito Failures: Wanted, Actual, and Arguments

A common error in the Verify step:

```text
Wanted but not invoked:
audit.previewCreated("O-7", 255000);

Actually, there were zero interactions with this mock.
```

If output totals are right yet audit was never called, that is a **side-effect bug**, not a formula bug. If the test lacked output assertions, a fixer might hastily patch audit while missing wrong money math.

Another message points to an **argument mismatch**:

```text
Argument(s) are different! Wanted:
audit.previewCreated("O-7", 255000);

Actual invocation has different arguments:
audit.previewCreated("O-7", 240000);
```

Both snippets are **illustrative**; exact wording varies with Mockito version and test runner.

**Quick diagnosis:**

1. Which mock object was verified?
2. What method and arguments were expected?
3. Did Mockito record an actual invocation?
4. If yes, **which argument differed**?
5. Did the test wait for async work to complete?
6. Is the discrepancy a business bug or merely an internal detail?

Do not "solve" it by replacing `verify(audit).previewCreated("O-7", 255_000L)` with `verify(audit).previewCreated(anyString(), anyLong())`. The test turns red less often, yet loses its ability to catch events with wrong totals.

## 19. `ArgumentCaptor` Names the Exact Failing Field in an Interaction

When a DTO or event has many fields, checking arguments with a complex matcher produces hard-to-read failure messages. `ArgumentCaptor` captures data **after the SUT calls the mock**, letting you assert each attribute.

With `PreviewAudit.previewCreated(String, long)`:

```java
import org.mockito.ArgumentCaptor;

@Test
void preview_auditNhanDungTongTien() {
    when(catalog.findPrice("SKU-4"))
            .thenReturn(Optional.of(validQuote()));
    when(shipping.shippingMinor("SKU-4", 2))
            .thenReturn(15_000L);

    CheckoutPreview actual = service.preview(request());

    ArgumentCaptor<Long> totalCaptor =
            ArgumentCaptor.forClass(Long.class);

    verify(audit).previewCreated(
            eq("O-7"), totalCaptor.capture());

    assertAll("Audit của O-7",
            () -> assertEquals(
                    Long.valueOf(255_000L), totalCaptor.getValue(),
                    "event.totalMinor"),
            () -> assertEquals(
                    Long.valueOf(actual.totalMinor()), totalCaptor.getValue(),
                    "event.totalMinor phải bằng preview.totalMinor"));
}
```

**Why can this help?** If the event later becomes a record containing `eventType`, `orderId`, `totalMinor`, and `createdAt`, a captor lets you name each field in assertions. When a method takes only two simple arguments, `verify(audit).previewCreated("O-7", 255_000L)` can be **shorter and clearer**; captors are not mandatory to make tests "look professional."

For primitive `long`, Mockito `ArgumentCaptor<Long>` works via Java boxing/unboxing at the method signature. When asserting, compare matching `Long` types or use `longValue()` to avoid overload ambiguity.

## 20. Strict Stubbing Separates Fixture Bugs from SUT Bugs

`MockitoExtension` typically enables strict stubbing to catch unused stubs or mismatched invocations.

Example:

```java
when(catalog.findPrice("SKU-WRONG"))
        .thenReturn(Optional.of(validQuote()));

service.preview(request()); // SUT calls SKU-4.
```

The stub targets `"SKU-WRONG"`, yet the service calls `"SKU-4"`. Without strictness, the mock returns its default answer (like `Optional.empty()`), causing the test to report not-found even though the cause is **Arrange stubbed the wrong ID**. Strict stubbing reports `PotentialStubbingProblem` or a matching mismatch diagnostic depending on version/execution path.

### `UnnecessaryStubbingException`

Example shared setup across every test:

```java
@BeforeEach
void setUp() {
    service = new CheckoutPreviewService(catalog, shipping, audit);
    when(catalog.findPrice("SKU-4"))
            .thenReturn(Optional.of(validQuote()));
}
```

Invalid-input tests never call catalog; the stub goes unused. Mockito can throw `UnnecessaryStubbingException` at test teardown, even if `assertThrows` passed.

**Fix:** instantiate the SUT in `@BeforeEach`, and stub directly inside tests needing that data.

**Do not enable `lenient()` across the whole suite** just to make the error vanish. That hides signals catching wrong test data and unused mocks.

## 21. Distinguish NPEs from Diagnosable Failures

If a mock returns `null` outside contract, a service without guards can throw an NPE deep in a chain:

```java
catalog.findPrice("SKU-4").orElseThrow();
```

When `findPrice(...)` returns raw `null` instead of `Optional`, `.orElseThrow()` throws an NPE, obscuring why. The example service adds a guard:

```java
if (result == null) {
    throw new IllegalStateException(
            "CatalogPricing vi phạm hợp đồng Optional");
}
```

This distinguishes **dependency contract violations** from **not-found**.

Still, **do not add guards solely so tests avoid NPEs** if the port truly forbids `null` and adapters guarantee it. When fail-fast is important in production, the guard is a design decision. If a happy-path test simply forgot to stub, the fix is **stubbing properly**, not altering production code to return empty previews on fixture mistakes.

An intentional contract test:

```java
@Test
void preview_khiCatalogTraNullOptional_baoLoiHopDong() {
    when(catalog.findPrice("SKU-4")).thenReturn(null);

    IllegalStateException error = assertThrows(
            IllegalStateException.class,
            () -> service.preview(request()));

    assertTrue(error.getMessage().contains("Optional"));
    verifyNoInteractions(shipping, audit);
}
```

Key takeaway: `Optional.empty()` means "no price found"; **`null` instead of `Optional`** is a contract violation.

## 22. Do Not Assert Non-Contractual Exception Wording

A test like:

```java
assertEquals(
        "Cannot invoke ... because ... is null",
        exception.getMessage());
```

is fragile because JVM Helpful NPEs, Spring, Mockito, or HTTP libraries can change wording across JDK and library versions. If a message is not a **stable domain interface**, do not lock tests to it.

Instead:

```java
assertThrows(
        InvalidPriceDataException.class,
        () -> service.preview(request()));
```

If the domain defines error codes, such as `INVALID_CURRENCY`, that **stable error code** is what to assert:

```java
// Following types/domain APIs are separate illustrative examples.
DomainFailure error = assertThrows(
        DomainFailure.class,
        () -> anotherService.handle(input));

assertEquals("INVALID_CURRENCY", error.code());
```

`DomainFailure` and `anotherService` are hypothetical APIs; this snippet does not belong to the running service class. Its purpose is showing **separation of machine-readable codes from human-facing messages**, so localization and copywriting do not turn tests red.

## 23. Do Not Dump Entire Requests into Failure Messages

A risky practice:

```java
assertEquals(expected, actual,
        "request=" + request.toString());
```

If a request contains real emails, addresses, tokens, card numbers, or secrets, those values can be logged into CI reports, artifact logs, and error trackers. Mockito or JUnit can also print argument `toString()` outputs when verifications fail.

**Safe diagnostic principles:**

1. Use **fake data** (`"O-7"`, `"SKU-4"`, `"example.test"`) in tests.
2. Print **non-sensitive fixture IDs** and asserted field names.
3. Never include access tokens, cookies, API keys, card numbers, or real personal info in exception messages.
4. For objects with secret fields, consider asserting only safe fields rather than comparing whole DTOs that print every component.
5. If payloads must be debugged, redaction belongs in controlled logging/test utilities, not relying on viewers to ignore secrets.

Clear enough means **the right amount of information**, not the longest message.

## 24. Assertion Message `Supplier`: Evaluated Only on Failure

JUnit Jupiter supports a `Supplier<String>` overload on many assertions:

```java
assertEquals(
        255_000L,
        actual.totalMinor(),
        () -> "orderId=" + actual.orderId()
                + ", sku=" + actual.sku()
                + ", expected subtotal 240000 + shipping 15000");
```

JUnit evaluates the supplier only when needed, avoiding building long strings on the happy path. Still:

- Messages **must have no side effects** and must not re-invoke the service.
- Do not run network/database calls to "prettify failures."
- Do not read mutable state another thread might alter before the message renders.
- Do not build a huge formatting helper that disconnects the message from the assertion.

When a message is short and always cheap, a plain `String` literal suffices. `Supplier` is a convenience, not a mandatory mark of test quality.

## 25. With Multiple Inputs, Parameterized Tests Must Identify the Failing Case

A handwritten loop:

```java
for (CheckoutRequest input : invalidRequests) {
    assertThrows(IllegalArgumentException.class,
            () -> service.preview(input));
}
```

stops at the first failure without clearly reporting which input index failed.

With `@ParameterizedTest`, each case is reported individually:

```java
@ParameterizedTest(name = "quantity={0} phải bị từ chối")
@org.junit.jupiter.params.provider.ValueSource(ints = {-3, -1, 0})
void preview_quantityKhongDuong_biTuChoi(int quantity) {
    CheckoutRequest input =
            new CheckoutRequest("O-7", "SKU-4", quantity, "VND");

    assertThrows(
            IllegalArgumentException.class,
            () -> service.preview(input));
    verifyNoInteractions(catalog, shipping, audit);
}
```

When `quantity=-1` fails, the report names the exact input. `MockitoExtension` manages mock lifecycles per JUnit Jupiter invocation, isolating interactions across cases.

For complex cases, use `@MethodSource` or multi-parameter providers with descriptive names; avoid passing objects containing secrets into display names. Prefer data labels **tied to the tested property** like "negative shipping," "wrong currency," or "zero quantity."

## 26. Testing Arithmetic Errors: Do Not Hide `ArithmeticException`

`Math.multiplyExact(...)` and `Math.addExact(...)` throw `ArithmeticException` on overflow. Test this branch if the contract requires **never silently overflowing**, instead of accepting negative wrapped totals:

```java
@Test
void preview_khiSubtotalTranLong_baoLoiVaKhongAudit() {
    CheckoutRequest input =
            new CheckoutRequest("O-OVERFLOW", "SKU-4", 2, "VND");

    when(catalog.findPrice("SKU-4"))
            .thenReturn(Optional.of(new SupplierQuote(
                    "SKU-4", Long.MAX_VALUE, "VND")));

    assertThrows(ArithmeticException.class,
            () -> service.preview(input));

    verifyNoInteractions(shipping, audit);
}
```

On this branch, subtotal overflows **before calling shipping**, so do not stub shipping just to complete the fixture. An unused stub would trigger an extra strictness error unrelated to the error under test.

The test should not assert the JDK's exact `"long overflow"` string: exception type and absence of emitted events are more stable evidence.

## 27. Negative Verification Must Wait at the Right Point and Scope

`verifyNoInteractions(audit)` states that up to the verify point, `audit` recorded zero interactions. In this **synchronous unit test**, once `service.preview(...)` returns or throws and no background tasks remain, that check suffices to protect "no audit sent."

Yet if the service offloads event emission to an executor:

```java
executor.execute(() -> audit.previewCreated("O-7", 255_000L));
verifyNoInteractions(audit); // May pass simply because the worker has not run yet.
```

That is an **observation-timing bug**. Do not fix it with `Thread.sleep(200)` and hope tasks finished. Wait on a future, latch, or completion signal **covering the exact audit-write step** before asserting.

Likewise, `verify(mock, timeout(...))` helps when waiting for one interaction to appear, yet **does not prove the whole workflow finished** and does not guarantee no second interaction arrives later.

Clear failure messages cannot rescue an assertion placed at the **wrong moment in time**.

## 28. `InOrder` and `verifyNoMoreInteractions`: When Do They Make Reports Less Helpful?

If audit/notification must occur after saving order status, that ordering can be a **real contract**. Then `InOrder` verifies it. Yet if two independent metrics have no required order, enforcing a rigid sequence causes failures unrelated to business logic.

Similarly:

```java
verifyNoMoreInteractions(catalog, shipping, audit);
```

across every test turns the suite red when adding a valid interaction like metrics or cache lookups. Fixers see "No interactions wanted here," even though zero business regressions occurred.

Instead of locking every call, protect **what is contractually forbidden or required**:

```java
verify(catalog).findPrice("SKU-4");
verify(shipping).shippingMinor("SKU-4", 2);
verify(audit).previewCreated("O-7", 255_000L);
```

When ensuring **no receipt is emitted on invalid data**, verify that specific port. If the port contains other permitted methods, use targeted matchers/`never()` instead of overly broad `verifyNoInteractions(port)`.

## 29. Fakes Can Make Failures Clearer in Multi-Step Tests

A mock stubbed with `thenReturn(...)` multiple times can fail with confusing call-order messages. When testing stateful flows — such as adding multiple items then summarizing a cart — an in-memory fake lets you inspect state clearly:

```java
final class InMemoryQuoteCatalog implements CatalogPricing {
    private final java.util.Map<String, SupplierQuote> quotes =
            new java.util.HashMap<>();

    void put(SupplierQuote quote) {
        quotes.put(quote.sku(), quote);
    }

    @Override
    public Optional<SupplierQuote> findPrice(String sku) {
        return Optional.ofNullable(quotes.get(sku));
    }
}
```

Test:

```java
InMemoryQuoteCatalog fake = new InMemoryQuoteCatalog();
fake.put(new SupplierQuote("SKU-4", 120_000L, "VND"));

ShipmentPricing shipping =
        (sku, quantity) -> 15_000L;
PreviewAudit audit = mock(PreviewAudit.class);

CheckoutPreviewService service =
        new CheckoutPreviewService(fake, shipping, audit);
CheckoutPreview actual = service.preview(
        new CheckoutRequest("O-7", "SKU-4", 2, "VND"));

assertEquals(255_000L, actual.totalMinor(), "totalMinor");
```

Here, both `ShipmentPricing` and `PreviewAudit` are functional interfaces (single abstract method), so the shipping port can use a lambda. The test needs no `when(...)` for every record in the fake.

**Trade-off:** fakes must be maintained with faithful semantics. A `Map` fake does not test SQL, transactions, query collation, or real pricing API failures. When infrastructure evidence is required, add contract/integration tests rather than claiming a fake matches production.

## 30. From Failure Report to Fix Action: Four Scenarios

| Red Report | What to Read First? | Right Investigation Path |
| --- | --- | --- |
| `expected totalMinor 255000, was 240000` | SUT formula and shipping response | Missing shipping addition or wrong variable used |
| `Wanted audit.previewCreated("O-7",255000) but not invoked` | Executed branch, output, dependency instances | Omitted audit or service exited early? |
| `PotentialStubbingProblem` with different SKU | `when(catalog.findPrice(...))` and actual SKU | Fixture stubbed wrong ID or SUT passed wrong ID? |
| `ExecutionException` in async test | `getCause()`, future, worker logs | Real worker error or unstubbed mock |
| `NullPointerException` at `result.orElseThrow()` | `Optional` return contract and setup | Port returned `null` or stub didn't match? |
| `UnnecessaryStubbingException` | Which stub was unused and which branch test ran | Move stub to right case; do not enable broad `lenient` |
| Multiple differing fields reported | Record assertion or `assertAll` | Identify exact field and its expectation |

**Read reports in order:** test name → failing assertion/verify → expected/actual → first stack frame in your code → mock/data setup → SUT logic. Do not start by adding print statements or guessing edits in production code.

## 31. Anti-Patterns That Make Failures Unhelpful

| Anti-Pattern | Why It Hurts | Replacement |
| --- | --- | --- |
| `assertTrue(result != null)` | Does not verify business outcome | Assert concrete fields/record |
| `assertEquals(actual, expected)` | Swaps expected/actual labels | Always expected before actual |
| `assertTrue(false)` | Gives zero root-cause info | Assert real condition or `fail("...")` with context |
| `catch (Exception ignored)` | Swallows root cause | Specific `assertThrows` |
| `assertThrows(Exception.class, ...)` | Can catch fixture NPE instead of business error | Specific exception type |
| `verify(mock).send(any())` when ID matters | Hides passing wrong arguments | `eq(...)` or captor |
| `verifyNoMoreInteractions` in every test | Locks implementation details | Verify per contract |
| Shared stubbing in `@BeforeEach` | Strictness flags unused stubs in other tests | Stub per scenario |
| `lenient()` across whole suite | Masks fixture mismatches | Keep strictness; fix mismatch source |
| `Thread.sleep(500)` to wait for events | Flaky and slow | Future/latch/condition |
| `assertAll` containing multiple SUT calls | Causes extra side effects and noisy reports | Call SUT once; assert outcome |
| Comparing whole DTOs holding secrets | Leaks data via expected/actual | Assert safe fields/redact |
| Asserting NPE/Mockito wording | Couples to JDK/framework versions | Assert domain error, code, cause |
| Pasting 10-line stack traces into messages | Duplicates noise; hides values | Short context + field |
| Tests using uncontrolled randomness/real clock | Unreproducible failures | Fixed fixtures, inject `Clock` |
| Writing custom message `"failed!"` | Adds zero diagnostic value | Clear test name + concrete expected/actual |

## 32. A Quick Review Workflow When New Tests Are Added

Read a new test in order:

1. **Test name:** can you tell the branch and protected behavior?
2. **Arrange:** are inputs and mock responses specific, minimal, and consistent?
3. **Act:** is the real SUT called only as many times as needed?
4. **Assert:** if the formula or mapping breaks, which assertion fails?
5. **Messages:** do failures pinpoint the field, expected/actual, and required context?
6. **Verify:** do checks cover real side effects without locking harmless interactions?
7. **Errors:** do tests separate not-found, invalid data, dependency errors, and broken fixtures?
8. **Stability:** are time/async/locale/randomness/state controlled?
9. **Security:** do expected/actual/messages avoid sensitive data?
10. **Refactoring:** does renaming internal helpers while keeping behavior keep the test green?

If a reviewer cannot quickly answer "what bug does this test catch?", fix the assertions or scenario design before merely appending a long custom failure message.

## 33. Exercise 1 — Diagnosing Vague Messages

Given:

```java
@Test
void test() {
    when(catalog.findPrice(anyString()))
            .thenReturn(Optional.of(validQuote()));
    when(shipping.shippingMinor(anyString(), anyInt()))
            .thenReturn(15_000L);

    CheckoutPreview result = service.preview(request());

    assertTrue(result.totalMinor() > 0);
    verify(audit).previewCreated(anyString(), anyLong());
}
```

Do the following:

1. Rename the method to express **the valid quote and valid shipping fee scenario**.
2. Replace broad matchers with specific SKU/quantity when those values belong to the contract.
3. Assert **subtotal = 240_000**, **shipping = 15_000**, **total = 255_000**.
4. Verify event `previewCreated("O-7", 255_000L)`.
5. Use `assertAll` when wanting to display multiple mismatched fields at once.
6. Explain how the failure helps if production returns total `240_000`.

### Self-Check

- If only shipping fee is omitted, did the old assertion fail?
- After the fix, does the test identify which field failed?
- Is a captor needed, or is literal `verify` already clear enough?
- Does the test still depend on any internal SUT helper?

## 34. Exercise 2 — Distinguishing Data Errors, Fixture Errors, and Dependency Errors

For `CheckoutPreviewService.preview(...)` scenarios:

1. **Not found:** `Optional.empty()` → `ItemUnavailableException`, no shipping/audit.
2. **Invalid input:** quantity `0` → `IllegalArgumentException`, no port calls.
3. **Wrong currency:** quote `USD` → `InvalidPriceDataException`, no shipping/audit.
4. **Repository returns null Optional:** `thenReturn(null)` → `IllegalStateException` contract violation.
5. **Stubbed wrong ID:** stub `SKU-OTHER` while SUT calls `SKU-4` → analyze strict-stub error and actual arguments.
6. **Negative shipping:** stub shipping `-1L` → `InvalidPriceDataException`, no audit.
7. **Overflow:** unit price `Long.MAX_VALUE`, quantity `2` → `ArithmeticException`, no shipping/audit calls.

Requirements for each case:

- Name test as `condition_outcome`.
- Stub only dependencies actually invoked.
- Assert the **exact exception type**, not overly broad `Exception.class`.
- Verify forbidden side effects.
- Write a short failure message helping fixers identify the case.
- Identify which failures are fixture bugs, SUT bugs, and dependency contract violations.

Do not insert custom messages if the exception and test name are already clear; **never add words just to lengthen reports**.

## 35. Exercise 3 — Mutation: Which Tests Catch Real Bugs?

Suppose someone accidentally introduces these bugs into production:

| Mutation | Should Test Fail? | Detection Mechanism |
| --- | --- | --- |
| Omit `+ shippingAmount` from `total` | **Yes** | Assert `totalMinor = 255_000` |
| Audit sends `subtotal` instead of `total` | **Yes** | Verify/captor event amount |
| `catalog.findPrice("SKU-FIXED")` regardless of request | **Yes** | Stub and verify concrete SKU |
| Fail to reject quantity `0` | **Yes** | Invalid input test + no interactions |
| Treat `Optional.empty()` as valid data | **Yes** | Assert `ItemUnavailableException` |
| Rename subtotal helper keeping result unchanged | **No** | Do not verify internal helpers |
| Switch mocked catalog to fake keeping responses | **No** | SUT still takes `CatalogPricing` |
| Add valid non-contractual metric | **Not necessarily** | Do not lock with `verifyNoMoreInteractions` |

Specify an assertion or verification for each mutation that must be caught. If an existing test stays green under a serious mutation, **add meaningful checks**, rather than merely renaming or adding messages.

## 36. Exercise 4 — Improving Message Quality Without Leaking Data

A DTO contains:

```java
record PaymentRequest(
        String orderId,
        String customerEmail,
        String accessToken,
        long amountMinor) {
}
```

Current test:

```java
assertEquals(expected, actual,
        "request=" + request);
```

Rewrite with these goals:

1. Assert only **test order ID, `amountMinor`**, and non-sensitive contractual data.
2. Never print `accessToken` or real personal emails into messages.
3. Use a safe dummy ID, e.g. `"O-7"`, to link failures to fixtures.
4. Explain why `record.toString()` can expose data in JUnit/Mockito reports.
5. Propose a test utility to **redact** sensitive fields if complex payloads genuinely must be inspected.

**Hint:** a message like `"orderId=O-7, field=amountMinor"` usually suffices to debug calculations without dumping the entire request.

## 37. Final Checklist: A Trustworthy, Easy-to-Fix Failure

Before wrapping up a test suite, check:

1. Does **test name** state when and what must happen?
2. Is the **real SUT** running, with only external dependencies mocked/faked?
3. Is **Arrange** concise, consistent, and free of unused stubs?
4. Are **outputs** asserted with concrete contract values?
5. Are **expected/actual** in the right order in `assertEquals`?
6. Do **messages** add useful context rather than just saying "failed"?
7. Does **`assertAll`** group only independent checks on the same result without re-running the SUT?
8. Are **exceptions** checked for exact type/error code/cause as needed?
9. Are **Mockito mismatches** used to locate actual args instead of replacing everything with `any()`?
10. Does **strict stubbing** remain enabled to catch broken fixtures?
11. Do **verifications** guard only contractually required or forbidden interactions?
12. Are **captors** used only when inspecting actual DTO/event fields?
13. Has **async** work completed or reached a synchronization point before verifying?
14. Are **time/randomness/shared state** controlled so tests are repeatable?
15. Is **sensitive data** kept out of test names, assertion messages, expected/actual, and `toString()`?
16. Do **internal refactors** preserving behavior avoid needlessly turning tests red?
17. When a test fails, can someone who did not write it pinpoint **the violated rule and mismatched data** without guessing?

If the final answer is "no," revisit **assertion strength and contract clarity** before adding logging or building complex custom matchers.

## 38. Summary

**A clear failure message is not a long message, but one carrying the right signal.** In JUnit Jupiter, good test names, `assertEquals(expected, actual)`, purposeful `assertAll`, and specific exception assertions pinpoint the wrong data or branch. In Mockito, exact stubbing, strict stubs, `verify(...)` with business arguments, and `ArgumentCaptor` when truly needed separate **SUT bugs** from **fixture/matcher mistakes**.

A quality test must simultaneously **catch real bugs**, **explain failures**, and **resist behavior-preserving refactors**. Never keep reports "clean" by loosening matchers, dropping assertions, adding `Thread.sleep`, or swallowing exceptions; nor expose secrets for extra context. With a real SUT and well-placed test doubles, most diagnostic clarity comes from **precise business specifications and concrete expected data**.
