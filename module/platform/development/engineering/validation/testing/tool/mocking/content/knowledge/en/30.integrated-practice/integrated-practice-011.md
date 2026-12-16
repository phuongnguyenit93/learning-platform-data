# Building a Scenario Matrix and Identifying Remaining Integration Gaps

After finishing a set of Mockito unit tests, we typically know that **the service returns the right outcomes when dependencies reply with scripted responses**. Yet a green mock suite does not automatically prove an HTTP client sends the right payload, a real repository handles transactions safely, a message broker receives events, or two concurrent requests cannot oversell stock. Conversely, an integration test hitting a real database does not automatically cover every business calculation and exception branch either.

In this integrated practice lesson, we turn requirements into a **traceable scenario matrix**: each row records inputs, dependency responses, expected behavior, required tests, what those tests prove, and **evidence gaps** that still remain. From there, we select mocks, stubs, fakes, spies, or integration/contract tests at the right boundaries instead of forcing one tool to do everything.

> **Core message:** "Unit tests passed" is valuable yet bounded evidence—not certification that the whole production workflow works. **State boundaries explicitly**, assign tests to the appropriate layers, and track unverified gaps until real evidence exists.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Decompose a Java use case into testable **business rules and dependency boundaries**.
2. Build a scenario matrix with IDs, inputs, simulated responses, expected outcomes, and side effects.
3. Categorize tests across **unit, adapter, contract, integration, and end-to-end (E2E)**.
4. Identify when Mockito mocks/stubs sufficiently prove a rule vs. when real systems are required.
5. Write JUnit Jupiter unit tests with Mockito, `verify`, and `ArgumentCaptor` without mocking the SUT itself.
6. Choose stateful fakes for multi-step workflows without extrapolating fake results to real databases.
7. Prioritize failure, timeout, idempotency, bad-data, and concurrency scenarios by business risk.
8. Separate **missing tests**, **missing test infrastructure**, and **missing production mechanisms**.
9. Maintain a gap-tracking register with owners, acceptance criteria, and risk levels.
10. Audit matrices against overly detailed verification or overly broad stubbing that makes tests brittle.
11. Design a practical CI cadence and smoke/canary layers across test levels.
12. Communicate honestly what is "proven," "assumed," and "unproven."

## 2. Three Levels of Questions Before Writing Tests

| Question | Example | Appropriate evidence |
| --- | --- | --- |
| **Are business rules right?** | Total = unit price × quantity | Unit tests on the real service |
| **Do adapters speak the right protocol?** | Stock-hold POST sends idempotency header and valid JSON | HTTP stub / contract tests |
| **Do infrastructure and components work together safely?** | Order DB write and event survive crashes | Integration/system tests with proper transaction/outbox design |

Layers **complement** rather than replace one another. You do not need a running database to test `Math.multiplyExact`, nor can you cite `verify(repository).save(...)` as proof a real transaction committed.

### "100% Coverage" Does Not Equal "Sufficient Evidence"

Code coverage measures which lines/branches executed during tests; it **does not** prove assertions are strong enough, mocks match real contracts, or infrastructure failure modes were tested. Unit tests can touch every line of `OrderSubmissionService` using canned responses while zero tests check JSON, SQL, or race conditions.

## 3. Running Use Case: Order Submission and Stock Hold

Assume a sales system with a synchronous workflow:

1. Receive `orderId`, `sku`, and `quantity`.
2. Look up unit price via `PriceCatalog`.
3. Validate currency VND, matching SKU, and non-negative unit price.
4. Calculate total using overflow-checked arithmetic.
5. Request a stock hold via `StockGateway`.
6. Once a hold ID is returned, persist the order in `OrderStore`.
7. Emit an `OrderSubmitted` event via `OrderPublisher`.
8. Return a receipt to the caller.

This workflow **causes side effects**, making it ideal for studying test-double limits. In particular, if stock hold succeeds and DB save fails, the sample lacks **compensation/lease recovery**. If DB save succeeds and publish fails, it lacks a **transactional outbox**. We will record both as **unresolved architectural risks** rather than pretending Mockito unit tests erase them.

### Boundaries Permitted to Mock

```mermaid
flowchart TD
    T["JUnit 5 / Mockito unit test"] --> S["Real OrderSubmissionService"]
    S --> P["PriceCatalog"]
    S --> K["StockGateway"]
    S --> D["OrderStore"]
    S --> E["OrderPublisher"]
    P -. "Production" .-> PP["HTTP/catalog adapter"]
    K -. "Production" .-> KK["Inventory adapter"]
    D -. "Production" .-> DD["SQL database"]
    E -. "Production" .-> EE["Message broker"]
```

In unit tests, **the SUT is the real `OrderSubmissionService`**, while the four ports use mocks or fakes. In adapter and integration tests, swap those mocks for real implementations wired to controlled test dependencies.

## 4. Java 17 Models and Data Contracts

```java
import java.util.Optional;

record PlaceOrderRequest(
        String orderId,
        String sku,
        int quantity) {}

record UnitQuote(
        String sku,
        long unitPriceMinor,
        String currency) {}

record StockHold(String holdId) {}

record StoredOrder(
        String orderId,
        String sku,
        int quantity,
        long totalMinor,
        String holdId) {}

record OrderSubmitted(
        String orderId,
        long totalMinor,
        String holdId) {}

record PlaceOrderReceipt(
        String orderId,
        long totalMinor,
        String holdId) {}

interface PriceCatalog {
    Optional<UnitQuote> quoteFor(String sku);
}

interface StockGateway {
    Optional<StockHold> hold(
            String sku, int quantity, String orderId);
}

interface OrderStore {
    void save(StoredOrder order);
}

interface OrderPublisher {
    void orderSubmitted(OrderSubmitted event);
}
```

**Explanation:**

- `PriceCatalog.quoteFor(...)` returns `Optional.empty()` when no quote exists.
- `StockGateway.hold(...)` returns `Optional.empty()` when stock cannot be held.
- `OrderStore.save(...)` and `OrderPublisher.orderSubmitted(...)` are `void` methods: success in unit tests means only that the mock call completed **without throwing**.
- `StoredOrder`, `OrderSubmitted`, and `PlaceOrderReceipt` are `record` types with value equality. They **should be real objects** in tests.
- `unitPriceMinor`/`totalMinor` represent VND amounts in **this example**. Multi-currency apps must model currencies and rounding per real contracts.

### Business Exceptions

```java
final class MissingPriceException extends RuntimeException {
    MissingPriceException(String sku) {
        super("Không tìm thấy giá cho SKU: " + sku);
    }
}

final class OutOfStockException extends RuntimeException {
    OutOfStockException(String sku) {
        super("Không giữ được tồn kho cho SKU: " + sku);
    }
}
```

Tests assert **exact exception classes** and forbidden side effects rather than catching overly broad `Exception.class`, which could let a fixture NPE pass accidentally.

## 5. Real Service: Simple Yet Rich in Integration Points

```java
import java.util.Objects;
import java.util.Optional;

final class OrderSubmissionService {
    private final PriceCatalog prices;
    private final StockGateway stock;
    private final OrderStore orders;
    private final OrderPublisher publisher;

    OrderSubmissionService(
            PriceCatalog prices,
            StockGateway stock,
            OrderStore orders,
            OrderPublisher publisher) {
        this.prices = Objects.requireNonNull(prices);
        this.stock = Objects.requireNonNull(stock);
        this.orders = Objects.requireNonNull(orders);
        this.publisher = Objects.requireNonNull(publisher);
    }

    PlaceOrderReceipt place(PlaceOrderRequest request) {
        if (request == null
                || request.orderId() == null
                || request.orderId().isBlank()
                || request.sku() == null
                || request.sku().isBlank()
                || request.quantity() <= 0) {
            throw new IllegalArgumentException(
                    "Yêu cầu lập đơn không hợp lệ");
        }

        Optional<UnitQuote> quoteResult =
                prices.quoteFor(request.sku());
        if (quoteResult == null) {
            throw new IllegalStateException(
                    "PriceCatalog phải trả Optional không-null");
        }
        UnitQuote quote = quoteResult.orElseThrow(
                () -> new MissingPriceException(request.sku()));

        if (!request.sku().equals(quote.sku())
                || !"VND".equals(quote.currency())
                || quote.unitPriceMinor() < 0) {
            throw new IllegalStateException(
                    "Dữ liệu báo giá không hợp lệ");
        }

        long total = Math.multiplyExact(
                quote.unitPriceMinor(), request.quantity());

        Optional<StockHold> holdResult = stock.hold(
                request.sku(),
                request.quantity(),
                request.orderId());
        if (holdResult == null) {
            throw new IllegalStateException(
                    "StockGateway phải trả Optional không-null");
        }
        StockHold hold = holdResult.orElseThrow(
                () -> new OutOfStockException(request.sku()));
        if (hold.holdId() == null || hold.holdId().isBlank()) {
            throw new IllegalStateException(
                    "Mã giữ hàng không hợp lệ");
        }

        StoredOrder row = new StoredOrder(
                request.orderId(),
                request.sku(),
                request.quantity(),
                total,
                hold.holdId());
        orders.save(row);
        publisher.orderSubmitted(new OrderSubmitted(
                request.orderId(), total, hold.holdId()));

        return new PlaceOrderReceipt(
                request.orderId(), total, hold.holdId());
    }
}
```

The guards separate an intentional `Optional.empty()` from **a dependency violating its contract by returning raw `null`**. Not every codebase uses these exact exceptions; this is the **contract defined for this exercise**.

## 6. Critical Limitations of the Sample Service

The service above **does not**:

- Make `orders.save(...)` and `publisher.orderSubmitted(...)` atomic.
- Release `StockHold` when order persistence fails.
- Prevent retries with the same `orderId` from creating multiple holds.
- Prevent `StockGateway` from overselling under concurrent load.
- Distinguish ambiguous timeouts from definitive non-execution errors.
- Guarantee durable broker delivery or deduplicated consumer handling.
- Prove recovery after a crash mid-workflow.

**This is not merely "missing tests."** Several items require **production redesign** (idempotency, leases/compensation, outboxes, transaction boundaries) before integration tests can prove those mechanisms work. Your matrix must separate **missing evidence** from **unbuilt guarantees**.

## 7. Identify Behaviors Before Enumerating Combinations

First, write a numbered list of traceable rules:

| Rule ID | Testable rule | Expected side effects |
| --- | --- | --- |
| R01 | Invalid input is rejected | Zero calls to any port |
| R02 | Missing quote → `MissingPriceException` | No stock hold, order save, or event |
| R03 | Quote wrong SKU/currency/negative price → data error | No stock hold, order save, or event |
| R04 | Accurate total with overflow protection | No side effects after overflow |
| R05 | Out of stock → `OutOfStockException` | No order save or event |
| R06 | Invalid hold ID → error | No order save or event |
| R07 | Success → exact row/event/receipt | Save order first, then publish event |
| R08 | Order save fails → do not publish | Orphaned hold risk needs handling |
| R09 | Publish fails → caller sees error | Risk of saved row missing event |
| R10 | Dependency error/timeout → controlled reaction | Never claim external state rolled back |

**Note on R07:** in the sample code, `save → publish` ordering is part of the documented workflow. We can verify **those two critical actions** with `InOrder`. Never verify every getter or internal helper inside the service.

## 8. Scenario Matrix: More Than Just the Happy Path

The matrix below links **scenarios** to **rules**, **simulated responses**, and **assertions**. Each row can yield one or more `@Test` methods; rows do not have to map strictly 1:1 to test methods.

| ID | Input / condition | Dependency Arrange | Result and side effects | Rule |
| --- | --- | --- | --- | --- |
| S01 | `quantity = 0` | No stubs | `IllegalArgumentException`; no I/O | R01 |
| S02 | Blank `orderId` | No stubs | `IllegalArgumentException`; no I/O | R01 |
| S03 | SKU has no price | `quoteFor → Optional.empty()` | `MissingPriceException`; no hold/save/event | R02 |
| S04 | Quote is USD or wrong SKU | Invalid quote record | `IllegalStateException`; no hold/save/event | R03 |
| S05 | Negative unit price | Quote with negative price | `IllegalStateException`; no hold/save/event | R03 |
| S06 | Total exceeds `Long.MAX_VALUE` | Very large quote price | `ArithmeticException`; no hold/save/event | R04 |
| S07 | Out of stock | Valid quote, `hold → Optional.empty()` | `OutOfStockException`; no save/event | R05 |
| S08 | Blank `holdId` | Valid quote, hold with blank ID | `IllegalStateException`; no save/event | R06 |
| S09 | Price 120,000, quantity 2, hold granted | Valid quote/hold | Row + event + receipt all show total 240,000 | R04, R07 |
| S10 | Repository throws on save | Valid quote/hold, `save` throws | No publish; caller receives error | R08 |
| S11 | Publisher throws | Valid quote/hold, save succeeded | Caller sees error; row may already be saved | R09 |
| S12 | Catalog throws | `quoteFor` throws | No hold/save/event | R10 |
| S13 | `quoteFor` returns raw `null` | `thenReturn(null)` | Contract violation; no hold/save/event | R03 |
| S14 | `hold` returns raw `null` | Valid quote; null hold | Contract violation; no save/event | R05 |
| S15 | Stock returns duplicate IDs across requests | Fake/adapter emits duplicate IDs | Risk scenario needing system constraints | No enforcement rule yet |

Every test must make clear **what mocks return**, **what the real service does**, and **what observable checkpoints are asserted**. Never match everything with `any()` and assert only `receipt != null`: such a matrix cannot catch wrong SKUs, totals, or hold IDs.

## 9. Selecting Test Levels for Each Rule

One scenario often requires **multiple verification layers**:

| Scenario | Service unit test | Adapter / contract | Integration / system |
| --- | --- | --- | --- |
| S01/S02 bad input | **Mandatory**: validates, no I/O | Usually not duplicating same logic | API boundary can check HTTP 400 |
| S03 missing price | Yes: stub `Optional.empty()` | HTTP 404 → empty mapped right? | Provider returns status per contract? |
| S04/S05 bad quote | Yes: rejects data | Parses currency/amount accurately? | Real data source enforces constraints? |
| S06 overflow | **Mandatory**: arithmetic | DTO/JSON preserves full `long`? | DB amount column holds expected range? |
| S07 out of stock | Yes: no save/event | Stock 409/422 mapping? | Real stock race/concurrency? |
| S08 blank hold ID | Yes: fail-fast | Parses body missing field? | Gateway contract validates ID? |
| S09 success | Yes: values/interactions | HTTP/DB/event encoding | DB commit + broker receipt? |
| S10 save fails | Yes: no publish | SQL error wrapped/propagated? | Hold recovery/compensation works? |
| S11 publish fails | Yes: error propagates | Publisher adapter retries? | Outbox/replay prevents lost event? |
| S12 external exception | Yes: no side effects after error | Timeout/error mapping? | Proper recovery on ambiguous outcomes? |

**A question mark in the table is not a PASS.** It marks an item needing an owner or acceptance criterion; never mark it "tested" just because a mock simulated that state.

## 10. Creating the JUnit Jupiter + `MockitoExtension` Fixture

Here is the test class with the **real SUT** and four simulated ports. `@Test` methods from subsequent sections go inside this class.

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
class OrderSubmissionServiceTest {
    @Mock PriceCatalog prices;
    @Mock StockGateway stock;
    @Mock OrderStore orders;
    @Mock OrderPublisher publisher;

    OrderSubmissionService service;

    @BeforeEach
    void setUp() {
        service = new OrderSubmissionService(
                prices, stock, orders, publisher);
    }

    private PlaceOrderRequest request() {
        return new PlaceOrderRequest("ORD-7", "SKU-1", 2);
    }

    private UnitQuote validQuote() {
        return new UnitQuote("SKU-1", 120_000L, "VND");
    }

    // @Test methods from following sections go here.
}
```

**Never place shared `when(...)` stubs inside `@BeforeEach`:** invalid-input and missing-price tests never reach hold, save, or publisher. Unused stubs trigger `UnnecessaryStubbingException` under `MockitoExtension` and obscure test intent.

No Spring context is needed to unit test arithmetic and port orchestration here. If the service is a Spring bean in production, testing Spring injection belongs in a **different test layer**, not duplicated into every business rule test.

## 11. S01 — Invalid Input Must Stop Before Every Dependency

```java
@Test
void place_khiQuantityKhongDuong_dungTruocMoiPort() {
    PlaceOrderRequest invalid =
            new PlaceOrderRequest("ORD-7", "SKU-1", 0);

    assertThrows(IllegalArgumentException.class,
            () -> service.place(invalid));

    verifyNoInteractions(prices, stock, orders, publisher);
}
```

**Unit evidence:** the service checks quantity before calling any port. If someone accidentally looks up price or holds stock before validating, this test fails.

**Unproven:** whether the HTTP controller returns `400` on invalid requests, whether serialization validation runs, or whether the gateway rejects invalid direct requests. Those belong to API/adapter tests and cannot be inferred from `verifyNoInteractions` on the service.

## 12. S03 — Missing Price: `Optional.empty`, Not `null`

```java
@Test
void place_khiKhongCoGia_khongGiuHangHayLuuDon() {
    when(prices.quoteFor("SKU-1"))
            .thenReturn(Optional.empty());

    assertThrows(MissingPriceException.class,
            () -> service.place(request()));

    verify(prices).quoteFor("SKU-1");
    verifyNoInteractions(stock, orders, publisher);
}
```

`Optional.empty()` is an **explicit domain response**. Tests should not leave `quoteFor(...)` unstubbed relying on Mockito's default answer, which can turn tests green unintentionally.

**Integration gap:** does the real adapter actually map HTTP 404 / "not found" to `Optional.empty()`? A Mockito stub on `PriceCatalog` **sends zero HTTP requests**.

## 13. S04–S06 — Invalid Prices and Overflow

**Quote with wrong currency:**

```java
@Test
void place_khiCurrencyKhongPhaiVnd_khongGiuHang() {
    when(prices.quoteFor("SKU-1"))
            .thenReturn(Optional.of(
                    new UnitQuote("SKU-1", 120_000L, "USD")));

    assertThrows(IllegalStateException.class,
            () -> service.place(request()));

    verifyNoInteractions(stock, orders, publisher);
}
```

**Negative quote:**

```java
@Test
void place_khiGiaAm_khongLuuDon() {
    when(prices.quoteFor("SKU-1"))
            .thenReturn(Optional.of(
                    new UnitQuote("SKU-1", -1L, "VND")));

    assertThrows(IllegalStateException.class,
            () -> service.place(request()));

    verifyNoInteractions(stock, orders, publisher);
}
```

**Integer overflow:**

```java
@Test
void place_khiNhanDonGiaTranLong_khongGiuHang() {
    when(prices.quoteFor("SKU-1"))
            .thenReturn(Optional.of(
                    new UnitQuote("SKU-1", Long.MAX_VALUE, "VND")));

    assertThrows(ArithmeticException.class,
            () -> service.place(request()));

    verifyNoInteractions(stock, orders, publisher);
}
```

Each test stubs only `prices.quoteFor(...)` because the service stops **before calling stock**. Stubbing `stock` in these three cases would cause strict stubbing to report unused stubs.

**Missing integration evidence:** do JSON/clients preserve monetary units, currency, and numeric bounds during parsing and SQL storage? Java overflow fires before calling `store` in this example; it does not prove database column types hold every valid amount across other paths.

## 14. S07–S08 — Stock Hold Failure Cases

```java
@Test
void place_khiHetTonKho_khongLuuHayPhatEvent() {
    when(prices.quoteFor("SKU-1"))
            .thenReturn(Optional.of(validQuote()));
    when(stock.hold("SKU-1", 2, "ORD-7"))
            .thenReturn(Optional.empty());

    assertThrows(OutOfStockException.class,
            () -> service.place(request()));

    verify(stock).hold("SKU-1", 2, "ORD-7");
    verifyNoInteractions(orders, publisher);
}

@Test
void place_khiMaHoldRong_thongBaoLoiDuLieu() {
    when(prices.quoteFor("SKU-1"))
            .thenReturn(Optional.of(validQuote()));
    when(stock.hold("SKU-1", 2, "ORD-7"))
            .thenReturn(Optional.of(new StockHold(" ")));

    assertThrows(IllegalStateException.class,
            () -> service.place(request()));

    verifyNoInteractions(orders, publisher);
}
```

**Unit evidence:** when stock returns no hold or a blank hold ID, the service neither saves the order nor publishes.

**Not proven:** whether the stock adapter returns `Optional.empty()` properly on out-of-stock provider responses, supports reservation TTLs, or prevents concurrent holds from exceeding total inventory. Real contract/integration tests at the stock boundary are required.

## 15. S09 — Happy Path: Assert Data, Call Counts, and Meaningful Ordering

```java
@Test
void place_khiDuGiaVaHang_luuTruocPublishVaTraReceipt() {
    when(prices.quoteFor("SKU-1"))
            .thenReturn(Optional.of(validQuote()));
    when(stock.hold("SKU-1", 2, "ORD-7"))
            .thenReturn(Optional.of(new StockHold("HOLD-9")));

    PlaceOrderReceipt result = service.place(request());

    assertEquals(
            new PlaceOrderReceipt("ORD-7", 240_000L, "HOLD-9"),
            result);

    StoredOrder row = new StoredOrder(
            "ORD-7", "SKU-1", 2, 240_000L, "HOLD-9");
    OrderSubmitted event = new OrderSubmitted(
            "ORD-7", 240_000L, "HOLD-9");

    org.mockito.InOrder sequence =
            inOrder(orders, publisher);
    sequence.verify(orders).save(row);
    sequence.verify(publisher).orderSubmitted(event);

    verify(prices).quoteFor("SKU-1");
    verify(stock).hold("SKU-1", 2, "ORD-7");
}
```

**Why `InOrder`?** Under the **illustrative workflow contract**, saving the order must be requested before publishing the event. Verify only those two related boundaries without locking down call order for every getter or helper.

**Critical limitation:** `sequence.verify(orders).save(...)` only proves the service **called `save` before `orderSubmitted` on two mocks**. It **does not** prove the transaction committed before the broker received the event. A mocked `void save` runs no SQL, and a mocked `void orderSubmitted` sends no broker message.

## 16. S09 — `ArgumentCaptor` When Inspecting Data Sent Through a Port

Because `StoredOrder` is a record, `verify(orders).save(expectedRow)` is clear enough for most cases. With larger DTOs or varying fields, `ArgumentCaptor` inspects the **actual value** of individual fields.

```java
import org.mockito.ArgumentCaptor;

@Test
void place_auditDuLieuLuuTruDungTheoHopDong() {
    when(prices.quoteFor("SKU-1"))
            .thenReturn(Optional.of(validQuote()));
    when(stock.hold("SKU-1", 2, "ORD-7"))
            .thenReturn(Optional.of(new StockHold("HOLD-9")));

    PlaceOrderReceipt receipt = service.place(request());

    ArgumentCaptor<StoredOrder> rowCaptor =
            ArgumentCaptor.forClass(StoredOrder.class);
    verify(orders).save(rowCaptor.capture());

    StoredOrder row = rowCaptor.getValue();
    assertAll("Order ORD-7 recorded via OrderStore",
            () -> assertEquals("ORD-7", row.orderId()),
            () -> assertEquals("SKU-1", row.sku()),
            () -> assertEquals(2, row.quantity()),
            () -> assertEquals(240_000L, row.totalMinor()),
            () -> assertEquals("HOLD-9", row.holdId()),
            () -> assertEquals(receipt.totalMinor(),
                    row.totalMinor()));
}
```

Never use a captor simply to duplicate SUT calculations inside the test. It adds value when **boundary fields** need protection. For simple port methods, verifying with literals or real records reads better.

## 17. S10 — Repository Fails After Stock Hold Succeeded

```java
@Test
void place_khiLuuDonThatBai_khongPublishEvent() {
    when(prices.quoteFor("SKU-1"))
            .thenReturn(Optional.of(validQuote()));
    when(stock.hold("SKU-1", 2, "ORD-7"))
            .thenReturn(Optional.of(new StockHold("HOLD-9")));

    doThrow(new IllegalStateException("DB unavailable"))
            .when(orders)
            .save(any(StoredOrder.class));

    assertThrows(IllegalStateException.class,
            () -> service.place(request()));

    verify(orders).save(new StoredOrder(
            "ORD-7", "SKU-1", 2, 240_000L, "HOLD-9"));
    verifyNoInteractions(publisher);
}
```

This test **proves one narrow yet important rule**: when `OrderStore.save(...)` throws, the service does not proceed to `OrderPublisher`.

It **does not prove** stock was released. In fact, the illustrative code called `stock.hold(...)` before `save` and calls no compensation method. The honest conclusion is:

- **Tested:** no publish on the save-failure branch.
- **Unresolved:** how long the hold lingers, who releases it, and whether retries are safe.
- **Next steps:** add lease/recovery or explicit compensation designs, then write integration tests checking real state.

If a team writes "S10 PASS" and closes the ticket, the matrix hides the exact risk this test exposed.

## 18. S11 — Publisher Fails After Store Was Called

```java
@Test
void place_khiPublishThatBai_baoLoiNhungDaGoiSave() {
    when(prices.quoteFor("SKU-1"))
            .thenReturn(Optional.of(validQuote()));
    when(stock.hold("SKU-1", 2, "ORD-7"))
            .thenReturn(Optional.of(new StockHold("HOLD-9")));

    doThrow(new IllegalStateException("Broker unavailable"))
            .when(publisher)
            .orderSubmitted(any(OrderSubmitted.class));

    assertThrows(IllegalStateException.class,
            () -> service.place(request()));

    verify(orders).save(new StoredOrder(
            "ORD-7", "SKU-1", 2, 240_000L, "HOLD-9"));
    verify(publisher).orderSubmitted(new OrderSubmitted(
            "ORD-7", 240_000L, "HOLD-9"));
}
```

**Do not over-interpret:** `verify(orders).save(...)` does not prove the row committed. `verify(publisher).orderSubmitted(...)` does not prove whether the broker received the event or not before throwing. In distributed systems, **timeouts/errors often leave external execution outcomes indeterminate**.

Therefore the matrix logs a **GAP needing design and evidence**: transactional outbox or controlled consistency mechanisms, event/consumer retries and idempotency, and crash-boundary tests.

## 19. S12–S14 — Dependency Exceptions and Contract Violations

**Catalog throws before stock hold:**

```java
@Test
void place_khiCatalogNemLoi_khongChamStockHayStore() {
    when(prices.quoteFor("SKU-1"))
            .thenThrow(new IllegalStateException("Catalog timeout"));

    assertThrows(IllegalStateException.class,
            () -> service.place(request()));

    verifyNoInteractions(stock, orders, publisher);
}
```

**Catalog returns raw `null` instead of `Optional`:**

```java
@Test
void place_khiCatalogTraNullOptional_baoLoiContract() {
    when(prices.quoteFor("SKU-1")).thenReturn(null);

    IllegalStateException error = assertThrows(
            IllegalStateException.class,
            () -> service.place(request()));

    assertTrue(error.getMessage().contains("Optional"));
    verifyNoInteractions(stock, orders, publisher);
}
```

**Stock returns raw `null` instead of `Optional`:**

```java
@Test
void place_khiStockTraNullOptional_khongLuuHayPublish() {
    when(prices.quoteFor("SKU-1"))
            .thenReturn(Optional.of(validQuote()));
    when(stock.hold("SKU-1", 2, "ORD-7"))
            .thenReturn(null);

    assertThrows(IllegalStateException.class,
            () -> service.place(request()));

    verifyNoInteractions(orders, publisher);
}
```

These cases verify **the service's defensive reaction** when external ports fail or break contracts. They do not prove real adapters configure proper timeouts, separate transient from permanent errors, or avoid retrying operations with ambiguous outcomes.

## 20. Table of "Unit Test Evidence" vs. "Unproven Claims"

To prevent false confidence, attach explicit **bounded conclusions** to each unit-test group:

| Observed via Mockito | Valid conclusion | **Invalid** conclusion |
| --- | --- | --- |
| `verify(prices).quoteFor("SKU-1")` | SUT called price port with exact SKU | Real HTTP adapter sends right URL/headers |
| `when(stock.hold(...)).thenReturn(Optional.empty())` | SUT handles simulated out-of-stock | Real inventory never oversells |
| `verify(orders).save(expectedRow)` | SUT passed exact row to persistence port | SQL committed and constraints enforced |
| `InOrder` save then publish | SUT invoked both mocks in sequence | Broker receives events only after DB commit |
| `verifyNoInteractions(publisher)` when save throws | SUT skipped publishing through that mock | No event was sent by another transaction/process |
| `assertThrows(OutOfStockException.class)` | SUT classifies `Optional.empty()` properly | Adapter maps HTTP 409/422 accurately |
| `ArgumentCaptor<StoredOrder>` | DTO passed to store carries exact fields | JDBC/ORM preserves amounts/timezones on round-trip |
| Fake stock holds 1 remaining unit | Fake handles sequential calls per its own logic | Real database handles races/locks properly |

This distinguishes **test observations from system-wide claims**. Overstating evidence causes teams to overlook real adapter and infrastructure defects.

## 21. A Stateful Fake for Exploring Multi-Hold Flows

Mocks excel when scripting single-call responses. Across multiple steps requiring **mutable state**, an in-memory fake can read better:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

final class InMemoryStockGateway implements StockGateway {
    private final Map<String, Integer> quantityBySku =
            new HashMap<>();

    void putStock(String sku, int quantity) {
        if (quantity < 0) {
            throw new IllegalArgumentException("Negative stock");
        }
        quantityBySku.put(sku, quantity);
    }

    int remaining(String sku) {
        return quantityBySku.getOrDefault(sku, 0);
    }

    @Override
    public Optional<StockHold> hold(
            String sku, int quantity, String orderId) {
        int remaining = remaining(sku);
        if (quantity <= 0 || remaining < quantity) {
            return Optional.empty();
        }

        quantityBySku.put(sku, remaining - quantity);
        return Optional.of(new StockHold("HOLD-" + orderId));
    }
}
```

This fake is a **simple stateful implementation**, not a stubbed return value. It touches no network, SQL, or broker.

### Testing Two Sequential Requests With the Fake

```java
import java.util.Optional;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

class OrderSubmissionWithFakeTest {
    @Test
    void haiDonTongBaSanPham_chiDonDauGiuDuocHai() {
        InMemoryStockGateway stock =
                new InMemoryStockGateway();
        stock.putStock("SKU-1", 3);

        PriceCatalog prices = mock(PriceCatalog.class);
        OrderStore orders = mock(OrderStore.class);
        OrderPublisher publisher = mock(OrderPublisher.class);

        when(prices.quoteFor("SKU-1"))
                .thenReturn(Optional.of(
                        new UnitQuote("SKU-1", 120_000L, "VND")));

        OrderSubmissionService service =
                new OrderSubmissionService(
                        prices, stock, orders, publisher);

        PlaceOrderReceipt first = service.place(
                new PlaceOrderRequest("ORD-7", "SKU-1", 2));

        assertEquals(240_000L, first.totalMinor());
        assertEquals(1, stock.remaining("SKU-1"));

        assertThrows(OutOfStockException.class,
                () -> service.place(
                        new PlaceOrderRequest("ORD-8", "SKU-1", 2)));

        assertEquals(1, stock.remaining("SKU-1"));
        verify(orders).save(any(StoredOrder.class));
        verify(publisher).orderSubmitted(any(OrderSubmitted.class));
    }
}
```

This test verifies the **fake's sequential behavior**: after the first order takes 2 units leaving 1, a second order requesting 2 is rejected. It does not prove concurrency synchronization in a real stock gateway. The fake's `HashMap` is **not thread-safe**; never use it to prove multi-threaded or multi-process correctness.

Do not replace a database integration test with a fake merely because fakes run fast. Conversely, do not spin up a database for every price multiplication when a mock gives sufficient unit-level evidence.

## 22. Which Question Does Each Test Double Answer?

| Test double | Role in this problem | Caution |
| --- | --- | --- |
| **Stub** | Price 120,000, stock returns `Optional.empty()` | Overly broad stubs hide wrong SKU/order ID |
| **Mock** | `verify(orders).save(...)`, `InOrder` save → publish | Verifying invocation is not DB commit or broker delivery |
| **Fake** | `InMemoryStockGateway` holding state across calls | Semantics differ from real DB / distributed stock |
| **Spy** | Partial mock of a legacy collaborator with real logic | Unstubbed methods may execute real I/O |
| **Dummy** | Unused parameter irrelevant to the scenario | If SUT begins reading it, test must adapt |

In Mockito, one `mock(PriceCatalog.class)` acts as a **stub** via `when(...).thenReturn(...)` and as an **interaction mock** via `verify(...)`. What matters is the *role in the scenario*, not always creating separate Java classes per label.

### What Not to Mock

Never mock `OrderSubmissionService`, `StoredOrder`, `PlaceOrderReceipt`, or `Math.multiplyExact`. Those are the code and data that must execute for real in unit tests. Avoid deep-mocking SDK internals in every service test when you can inject high-level ports; let adapters own SDK communication.

## 23. Mapping the Scenario Matrix to Test Layers

A practical division of responsibilities:

| Layer | Real SUT | Controlled dependencies | Primary assertions |
| --- | --- | --- | --- |
| Service unit | `OrderSubmissionService` | Mock `PriceCatalog`/`StockGateway`/`Store`/`Publisher` | Decisions, row/event data, no-interaction |
| Adapter mapping unit | `HttpPriceCatalog`, `InventoryHttpGateway` | HTTP client adapter + fake transport or mocked low-level response | Field/error mapping, headers |
| HTTP adapter contract | Real HTTP adapter | Local stub server / contract fixture | Method, path, JSON, status, timeout |
| Repository integration | Real JDBC/JPA repository | Production-like test database | Constraints, round-trip, commit, rollback |
| Messaging integration | Real publisher/consumer | Test broker | Serialization, routing, ack/retry, duplicate handling |
| Cross-component system | Workflow with multiple real adapters | DB + broker + inventory test service | Partial failures, restarts, recovery |
| E2E | UI/API → workflow | Isolated test environment | Meaningful user-facing journeys |

**Contract tests** take several forms: consumer-driven contracts, direct provider verification, or adapter tests with response fixtures. A local HTTP stub **does not prove the real provider** still honors the contract; obtain provider verification, sandbox checks, or contract sync workflows.

## 24. HTTP Adapter: What Mockito Cannot See

Suppose `HttpPriceCatalog` calls a pricing API:

```http
GET /v1/prices/SKU-1 HTTP/1.1
Accept: application/json
X-Correlation-Id: test-correlation-id
```

Provider responds:

```json
{
  "sku": "SKU-1",
  "unitPriceMinor": 120000,
  "currency": "VND"
}
```

A unit test mocking `PriceCatalog` **cannot detect**:

- Adapter calling `/v1/product/SKU-1` instead of `/v1/prices/SKU-1`.
- Missing `Accept` or required contract headers.
- Mis-parsing `unitPriceMinor` by scaling by 100.
- Ignoring currency or defaulting `"USD"` to `"VND"`.
- Treating HTTP 404 as 500 error instead of `Optional.empty()`.
- Infinite retries or missing timeouts on HTTP 429/503.
- Missing JSON fields silently defaulting to `0` instead of reporting a data error.

### Essential Adapter Scenarios

| ID | HTTP stub request/response | Assertion |
| --- | --- | --- |
| H01 | `GET /v1/prices/SKU-1` → valid JSON | Adapter returns exact `UnitQuote` |
| H02 | HTTP 404 | Maps to `Optional.empty()` per agreed contract |
| H03 | HTTP 503 | Throws classified dependency error, not not-found |
| H04 | JSON missing `unitPriceMinor` | Reports data error; does not silently return `0` |
| H05 | JSON wrong currency | Does not silently convert to VND |
| H06 | Server slower than timeout | Test finishes bounded; timeout classified properly |
| H07 | SKU contains URL-unsafe chars | Proper URL encoding, no unsafe string concatenation |

**How to verify:** instantiate the real adapter pointing to a local HTTP stub server (e.g., WireMock/MockWebServer), record received requests, check method/path/headers/body, and assert the returned `Optional<UnitQuote>` or exception. Never mock `PriceCatalog` itself and call it an "adapter test"—that skips running the adapter.

To confirm the real provider keeps the schema, add controlled provider contract verification or sandbox tests. Local stubs prove only how the adapter handles **fixture-defined responses**.

## 25. Inventory Adapter: Indeterminate Outcomes and Idempotency

Suppose `StockGateway.hold(...)` sends an HTTP POST:

```http
POST /v1/stock/holds HTTP/1.1
Content-Type: application/json
Idempotency-Key: ORD-7

{"sku":"SKU-1","quantity":2}
```

This is a **hypothetical lesson protocol**, not a real provider's contract. When real APIs require an idempotency key, verify the adapter sends it properly, how long the provider retains keys, and whether retries return the original result.

### Cases to Distinguish

| Case | Why it is hard | Additional evidence needed |
| --- | --- | --- |
| Provider declines out of stock | Usually returns a clear response | HTTP mapping + inventory integration |
| Provider holds stock then response times out | Caller doesn't know if hold happened | Idempotency contract + provider state check |
| Caller retries right after timeout | Risks creating two holds | Idempotency/reconciliation mechanism |
| Multiple orders hold same SKU concurrently | Risks overselling if locking fails | Concurrency test on real inventory implementation |
| Hold created yet order save fails | Hold can remain orphaned | TTL/compensation/recovery flow |
| Order cancelled | Must release hold once or per contract | State transition + release integration |

**Never retry a side-effecting operation solely on timeout** without verifying idempotency/outcome certainty. A unit test with `thenThrow(new TimeoutException(...))` proves only **how the SUT handles the exception**, not that retries are safe.

## 26. Repository Integration: What Requires a Real Database?

When `OrderStore` uses JDBC/JPA, risks beyond `verify(store).save(row)` include:

1. Unique constraints on `orderId` / idempotency keys.
2. Numeric column types avoiding overflow or unit truncation.
3. Transaction commit/rollback and cross-connection visibility.
4. Mapping of `sku`, `quantity`, and `holdId`.
5. Backward-compatible schema migrations.
6. Deadlocks/isolation under concurrent requests.
7. Mid-transaction connection drops and contract retries.

### Suggested Persistence Checks

| ID | Real infrastructure setup | Database-observed assertion |
| --- | --- | --- |
| D01 | Save a `StoredOrder` and read back | All fields round-trip accurately |
| D02 | Insert same `orderId` twice | Unique/idempotency constraint handles properly |
| D03 | Trigger error mid-transaction | No partial rows remain when transaction guarantees rollback |
| D04 | Save amounts near type limits | No silent overflow/truncation |
| D05 | Read via second connection before/after commit | Visibility matches chosen isolation level |
| D06 | Run migration over older schema with fixture rows | Data/columns migrate cleanly |

If production runs PostgreSQL, in-memory SQLite/H2 **is not equivalent to PostgreSQL** on data types, isolation, and SQL dialect. Use Testcontainers matching your DB when CI supports it, or a managed test DB environment.

**You cannot mark D01–D06 PASS solely because a Mockito repository mock exists.** Run the real adapter against a database and assert **independently queried state**, not merely method calls.

## 27. Message Broker: Calling Publish Does Not Mean Delivery

A unit test `verify(publisher).orderSubmitted(expectedEvent)` confirms **a JVM-level call**. It does not verify:

- Serializer emits the right schema/version.
- Topic/routing key is right.
- Broker acknowledged persisting the message.
- Delivery mode/durability matches requirements.
- Consumers parse and handle duplicates safely.
- Events arrive only after the DB transaction commits.
- Consumer retries/dead-letter queues avoid dropping or duplicating business effects.

### Messaging Matrix

| ID | Experiment | Evidence |
| --- | --- | --- |
| M01 | Real serialization of `OrderSubmitted` | Wire format/schema compatible with consumers |
| M02 | Publish to test broker | Exact topic/key, broker ack or expected status |
| M03 | Consumer receives valid event | Right side effect, idempotency record saved |
| M04 | Deliver same event twice | Consumer avoids duplicate business execution per contract |
| M05 | Consumer transient failure | Retry/parking/DLQ honors policy |
| M06 | Process crash after DB commit before publish | Event still recoverable when outbox is implemented |

**Never claim "end-to-end exactly once" just because an outbox or broker ack exists.** An outbox typically ensures **atomic local transaction for order + outbox row**, while dispatchers/consumers still operate under **at-least-once** delivery and require consumer idempotency.

## 28. Outbox: A Design Gap, Not Just a Test Gap

The demo service runs:

```java
orders.save(row);
publisher.orderSubmitted(event);
```

Both side effects span two separate systems. Call order alone **creates no distributed atomicity**.

### A Viable Design Option

```mermaid
flowchart TD
    S["OrderService"] --> TX["DB transaction"]
    TX --> A["Insert OrderRow"]
    TX --> B["Insert OutboxEvent"]
    A --> C["COMMIT both"]
    B --> C
    C --> W["Outbox dispatcher"]
    W --> BR["Message broker"]
    BR --> R["Idempotent consumer"]
```

With a transactional outbox:

1. Persist the order row and outbox event **inside the same database transaction**.
2. Dispatcher polls unpublished outbox rows and sends to the broker.
3. After crashes at various points, the dispatcher may resend.
4. Because resends can happen, events need stable IDs and consumers need idempotent handling.
5. Monitor backlog, retries, and published status.

### Integration Evidence to Gather

- **O01:** Order saved successfully → outbox record exists in the same transaction.
- **O02:** Error before commit → **neither** order nor outbox row is committed.
- **O03:** Crash after commit before publish → dispatcher recovers and emits event.
- **O04:** Broker receives event yet ack drops → resend occurs; consumer avoids duplicate business action.
- **O05:** Repeatedly failing outbox records → metrics, retry/backoff, and operational handling exist.

**Important:** tests O01–O05 make sense **only after production implements an outbox or equivalent mechanism**. For Section 5's `OrderSubmissionService`, mark these **`BLOCKED_BY_DESIGN`**, not "tests not written yet."

## 29. Hold Recovery: Distinguishing Rollback, Release, and Lease

Another open question:

```text
Stock hold succeeded
   → OrderStore.save throws
      → Is inventory still held externally?
```

If `StockGateway` is a separate HTTP service, rolling back the application's database transaction **does not undo** the hold at inventory. Options include:

- Reservation leases with TTL and an expiry sweeper.
- A `release(holdId)` API with retries/idempotency.
- Sagas/compensation with explicit state transitions.
- Periodic reconciliation comparing unfinished orders with active stock holds.

Each option carries **business trade-offs** that no Mockito annotation can decide.

### Tests Required Once Designed

| ID | Precondition | Real-state assertion |
| --- | --- | --- |
| HLD01 | Hold succeeded, save failed | Hold is released or lease expires per policy |
| HLD02 | Release times out | Safe retry without corrupting stock counts |
| HLD03 | Crash before compensation | Recovery worker finds lingering hold |
| HLD04 | Hold used by a completed order | Recovery does not mistakenly release valid holds |

**Gap label:** needs design + integration/system tests. Current unit tests prove only **no publish occurs on save failure**, not that stock was returned.

## 30. Idempotency: Retrying the Same `orderId`

Order placement can be invoked repeatedly due to client retries, load-balancer timeouts, or duplicate consumer messages.

Suppose:

```text
place(orderId=ORD-7) attempt 1: save succeeded, response lost
place(orderId=ORD-7) attempt 2: client retries
```

The current demo service has **no check for whether `ORD-7` was already processed**, so it cannot guarantee no duplicate orders, extra stock holds, or duplicate events.

### Guarantees to Specify First

1. Is `orderId` / request idempotency key protected by a durable unique constraint?
2. What error is returned if two requests reuse a key with different payloads?
3. Do retries receive the **prior result** or an in-progress status?
4. How long are idempotency keys retained?
5. What stops stock holds, payments, and events from executing twice?
6. How do post-crash retries look up prior outcomes?

**Suggested matrix:** `ID01` same key/same payload sequentially, `ID02` same key/different payload, `ID03` same key concurrently, `ID04` timeout then retry, `ID05` process restart then retry.

Mock unit tests can verify **SUT deduplication branches once designed**. Constraint/transaction safety across processes still requires integration/system evidence.

## 31. Concurrency: Never Let a Sequential Fake Prove the Wrong Thing

In Section 21, the fake uses `HashMap` and decrements stock sequentially per `hold` call. That proves nothing against overselling when 20 workers or processes order the same SKU simultaneously.

Concurrency scenarios need **synchronization points and independent verification**:

1. Seed real test-SKU stock = 5.
2. Launch 10 concurrent requests, 1 unit each, distinct order IDs.
3. Use a barrier so workers contend simultaneously instead of `Thread.sleep`.
4. Wait for all tasks with a timeout; collect successes/failures per contract.
5. Read back **real inventory state** from storage/provider.
6. Assert successful holds ≤ 5 and remaining stock ≥ 0.
7. Verify active hold records and zero duplicate IDs.

**Do not assume in advance** that successes must always equal exactly 5 if timeouts or transient contention errors are permitted. Assert exact bounds and valid states per the real contract.

Mockito `verify(stock, times(5)).hold(...)` on a mock cannot test locking or distributed races. Fakes can check sequential algorithms; test real implementations at the proper level whenever overselling is a business risk.

## 32. Matrix: Risk → Evidence → Owner

After writing unit tests, create an **evidence-gap register**. Illustrative example:

| Gap ID | Risk | Initial status | Required evidence | Owner role | Suggested priority |
| --- | --- | --- | --- | --- | --- |
| G01 | Price adapter mis-maps HTTP 404/JSON | UNVERIFIED | H01–H07 adapter + provider contract | API adapters team | P1 |
| G02 | Stock hold retry duplicates holds | INSUFFICIENTLY DESIGNED | ID01/04 + provider idempotency tests | Inventory team | P0 |
| G03 | SQL loses precision / breaks constraints | UNVERIFIED | D01–D06 against real DB | Persistence team | P1 |
| G04 | Order saved yet event lost | BLOCKED BY DESIGN | Outbox + O01–O05 | Backend/architecture | P0 |
| G05 | Hold orphaned on save failure | BLOCKED BY DESIGN | HLD01–HLD04 | Backend/inventory | P0 |
| G06 | Consumer handles duplicate messages wrongly | UNVERIFIED | M03–M05 with real broker | Messaging team | P1 |
| G07 | Stock oversold under concurrency | UNVERIFIED | Race tests on real stock implementation | Inventory team | P0 |
| G08 | API returns wrong status on bad input | UNVERIFIED | HTTP controller/slice 400/4xx tests | API team | P2 |
| G09 | Schema migration breaks old rows | UNVERIFIED | D06 on schema snapshot tests | Persistence team | P1 |
| G10 | CI lacks broker/DB integration runs | MISSING ENVIRONMENT | Runners/images/permissions/test logs | Platform/CI | P1 |

**P0/P1/P2 are illustrative risk priorities**, not mandatory organizational rules. Adjust by probability, impact, detectability, compliance needs, and existing mitigations.

### Never Mix Three Distinct Statuses

- **UNVERIFIED:** code/contract may already exist, yet appropriate test evidence is missing.
- **MISSING ENVIRONMENT:** tests are designed, yet cannot run due to missing DB/broker/CI/permissions.
- **BLOCKED BY DESIGN:** the required guarantee has not been built; writing tests alone will not conjure the feature.

This prevents tech leads from confusing **missing test automation** with **architectural risks**.

## 33. Template for Acceptable Evidence Records

A line reading "H01 PASS" is trustworthy only when backed by:

| Field | Details to record |
| --- | --- |
| Evidence ID | H01, D03, O04… |
| Responsibility | Which adapter, store, broker, or service? |
| Preconditions | Request, fixture, schema version, seed data |
| Real SUT executed | Which adapter/repository/consumer implementation? |
| Doubles / test infra | HTTP stub, fake provider, or real test DB? |
| Observed output | Captured HTTP request, DB row readback, consumed broker message |
| Assertions | Concrete acceptance rules |
| Environment | JDK, DB/broker version, config, CI job |
| Timestamp | Commit/version/build and run time |
| Status | `PASS` / `FAIL` / `BLOCKED` / `NOT_RUN` |
| Limitations | What remains unproven |

Never fabricate "PASS" evidence for tests that have not run. In a learning document like this, tables and test snippets are **plans and examples**, not live execution results from a real app.

## 34. Traceability Map From Rules to Tests and Gaps

Matrices can be indexed with stable codes:

| Rule | Scenario | Illustrative unit test | Evidence at other layers |
| --- | --- | --- | --- |
| R01 validation | S01/S02 | `place_khiQuantityKhongDuong...` | API 400 test G08 |
| R02 not-found | S03 | `place_khiKhongCoGia...` | H02/provider G01 |
| R03 quote data | S04/S05/S13 | Quote invalid/null tests | H04/H05, D04 G01/G03 |
| R04 total | S06/S09 | Overflow/happy-path | D04 schema bounds |
| R05 out-of-stock | S07/S14 | No-save/no-publish tests | Stock mapping/race G02/G07 |
| R06 hold ID | S08 | Invalid hold ID test | Provider contract G02 |
| R07 success | S09 | Receipt + `InOrder` | D01/M01–M02 G03/G06 |
| R08 save failure | S10 | No publish after save throws | Hold recovery G05 |
| R09 publisher failure | S11 | Exception, save was called | Outbox G04 |
| R10 dependency error | S12 | No side effects after catalog throws | H03/H06, retry contracts G01/G02 |

### Traceability Does Not Require Strictly 1-to-1 Mapping

A single `S09` test can guard three rules, and rule R07 requires tests across multiple layers. Traceability aims to **expose gaps** and contract-change blast radius, not generate maximum IDs.

Never rename scenario IDs whenever you refactor a tiny helper; tie IDs to **behaviors**, letting test method or file names evolve freely.

## 35. Prioritizing Evidence by Risk, Not Test Count

A simple discussion heuristic:

```text
Risk priority ≈
  impact if broken × likelihood of occurring ×
  difficulty of detecting before harm
```

Treat this as a thinking aid rather than a literal formula. Rate Low/Medium/High in a team table:

| Risk | Impact | Likelihood | Detection difficulty | Priority direction |
| --- | --- | --- | --- | --- |
| Wrong total amount | High | Medium | Low with strong assertions | Mandatory unit test before merge |
| Event lost after DB commit | High | Possibly rare | High | Design outbox and integration early |
| Wrong HTTP header | Medium–High | Medium | Medium | Adapter contract test in CI |
| Oversell under race | High | Load-dependent | High | Concurrency system test |
| Internal exception wording mismatch | Low unless contractual | Medium | Easy to spot | Deprioritize exact-message tests |

**Never try to cover every input combination with slow integration tests.** Put pure logic and branch permutations in unit tests, protocol fidelity in contract tests, system invariants in integration tests, and a handful of core journeys in E2E.

### Sample Go/No-Go Criteria

A team might agree: do not release the stock-hold feature while G02/G04/G05/G07 remain **BLOCKED BY DESIGN** when those risks are mandatory requirements. Less severe gaps may carry time-boxed risk acceptances with named owners.

Such policies **must be approved by product, engineering, and risk stakeholders**—never inferred solely from green unit-test counts.

## 36. CI Test Suites: Fast on PRs Without Leaving Blind Spots

Suggested layering:

| Stage | Tests to run | Goal |
| --- | --- | --- |
| Every commit / PR | Mockito/fake unit tests, linters, local adapter stubs | Fast feedback, catch logic/mapping regressions |
| Main branch / merge | Full unit + adapter contracts + key DB/broker integration | Catch integration breaks before deploy |
| Nightly / per release | Concurrency, restart, recovery, migration suites | Catch expensive/rare failure modes |
| When provider changes API/schema | Provider contract + consumer adapter tests | Catch cross-system breaking changes |
| Staging / sandbox | Select E2E journeys and real timeout handling | Broader integration confidence |

This is a **suggested cadence**, not an excuse to defer P0 blockers exclusively to nightly runs. Release-blocking risks need **evidence before the go/no-go decision**, even if those tests take longer.

**Measure real evidence, not green badges:** a `BUILD SUCCESSFUL` job that discovered zero tests due to a misconfigured JUnit engine counts as **zero evidence**. Record executed count, skipped count, JDK version, dependencies, and log artifacts.

## 37. Minimal Fixtures and Test Data

Good test data speeds diagnosis without exposing real customer info:

| Field | Sample value | Rationale |
| --- | --- | --- |
| `orderId` | `ORD-7` | Traceable across receipt, row, and event |
| `sku` | `SKU-1` | Distinguishes wrong-SKU inputs |
| `quantity` | `2` | Simple yet catches forgotten multiplication |
| `unitPriceMinor` | `120_000L` | Expected total = 240,000 VND |
| `holdId` | `HOLD-9` | Catches stock mapping bugs |
| Currency | `"VND"` | Verifies internal contract |

In HTTP/DB/broker tests, use **managed test tenants/credentials** and synthetic data. Never put tokens, API keys, or real user PII in assertion failure messages: Mockito and JUnit print DTO `toString()` outputs on mismatches.

### What Behavior Should Fixtures Contain?

Keep small data helpers like `request()` and `validQuote()` from Section 10. Helpers that pre-stub all dependencies leave negative tests with unused stubs and obscure branches. Keep **Arrange close to each scenario** so readers see immediately which mock responses drive the outcome.

## 38. Anti-Patterns When Building Scenario Matrices

| Anti-pattern | Why it fails | Fix |
| --- | --- | --- |
| Listing only happy paths | Misses error branches before side effects | Include validation, dependency failures, timeouts |
| Marking `verify(save)` as "DB transaction PASS" | Mock runs no DB | D01–D06 against real repository |
| Marking `verify(publish)` as "event delivered" | Mock touches no broker | M01–M06 against real publisher/consumer |
| Sequential fake test = "no overselling" | Proves nothing about real races | Concurrency integration tests |
| 100% coverage = workflow guaranteed | Misses protocols and infrastructure | Boundary-based evidence matrix |
| `any()` on IDs/amounts | Hides mapping bugs | Literals/`eq(...)`/captors per contract |
| Verifying every internal SUT helper | Fragile under refactoring | Assert outcomes + key side effects |
| Deep stubs on SDKs in every service test | Tight coupling to call chains | Ports/adapters + separate adapter tests |
| Turning every exception into success | Hides timeouts and partial failures | Clear error policy, assert proper exceptions |
| `Thread.sleep` to await publish | Flaky and proves no completion | Futures/latches/completion signals |
| Mixing "untested" with "unbuilt" | Wrongly closes architectural risks | Separate three gap statuses |
| Marking planned tests as PASS | Misleads decision makers | PASS only with execution artifacts |
| Mocking the adapter instead of running real adapter | Protocol remains untested | Local stubs/contracts + provider verification |
| Closing gaps merely when assigned | Still zero evidence | Keep OPEN until acceptance evidence passes |
| Running full Spring/DB for every test | Slow, hard-to-maintain suite | Unit tests for logic, integration for boundaries |

## 39. Exercise 1 — Complete the Scenario Matrix

Using Section 5's `OrderSubmissionService`, extend the matrix with:

1. `orderId == null` or blank.
2. `sku == null` or blank.
3. Quote SKU differs from request SKU.
4. `UnitQuote.unitPriceMinor == 0`: check whether valid under the example contract.
5. Stock throws immediately on `hold`.
6. `StockHold.holdId == null`.
7. `OrderStore.save(...)` returns normally yet the real DB never commits.
8. Publisher throws with indeterminate broker outcome.
9. Two distinct requests reuse the same `orderId`.
10. Two concurrent requests race for the last unit in stock.

For each scenario, document:

- ID, rule, input.
- Which dependencies need stubbing (if unit-level).
- Expected output, exception, and side effects.
- Which test level supplies evidence?
- Is a new production feature required to verify it?
- Gap ID, owner role, priority level.

**Key question:** which scenarios can be verified immediately with Mockito without real I/O, and which require real database, broker, or stock adapters?

## 40. Exercise 2 — Write Meaningful Mockito Tests

Recreate `OrderSubmissionServiceTest` with `MockitoExtension`, then implement:

1. `S01`: quantity 0 → zero calls to all four ports.
2. `S03`: catalog returns `Optional.empty()` → missing price, no stock hold.
3. `S04`: quote wrong currency → no save/event.
4. `S06`: `Long.MAX_VALUE × 2` → overflow before hold.
5. `S07`: stock `Optional.empty()` → no save/event.
6. `S09`: success → assert receipt, row, event, total, and save before publish.
7. `S10`: `doThrow(...)` on `OrderStore.save` → no publish.
8. `S11`: `doThrow(...)` on `OrderPublisher` → distinguish `save` **was called** from DB **committed**.
9. Use `ArgumentCaptor<StoredOrder>` when inspecting actual fields.
10. Keep stubs per test; never enable global `lenient`.

### Mutation Check

Suppose someone edits production code:

```java
// BUG: forgot quantity.
long total = quote.unitPriceMinor();
```

Which unit test must fail? If all stay green, tighten **concrete-value assertions**. Next try:

```java
// BUG: emitted event with zero total.
publisher.orderSubmitted(
        new OrderSubmitted(request.orderId(), 0L, hold.holdId()));
```

`S09` must catch it. Never write only `verify(publisher).orderSubmitted(any())`.

## 41. Exercise 3 — Plan Adapter and Infrastructure Tests

Suppose the team has:

- `HttpPriceCatalog` using Java's HTTP client.
- `HttpStockGateway` calling the inventory provider.
- `JdbcOrderStore` on PostgreSQL.
- `BrokerOrderPublisher` sending events to a broker.

Select at least six non-unit checks:

| Check | Real SUT | Test dependency | Mandatory assertions |
| --- | --- | --- | --- |
| A01 | `HttpPriceCatalog` | Local HTTP stub | JSON → `UnitQuote`, 404 mapping |
| A02 | `HttpStockGateway` | Provider stub/contract | Idempotency header + timeout |
| A03 | `JdbcOrderStore` | Test PostgreSQL | Save/readback + unique constraint |
| A04 | `BrokerOrderPublisher` | Test broker | Schema, routing, ack per contract |
| A05 | New transaction/outbox | DB + broker | Crash/restart loses no events |
| A06 | Real inventory service | Stock store + multi-worker | Zero overselling under concurrency |

For A05 and A06, explain **which production mechanisms must exist** before tests can PASS. Never write tests assuming outboxes or concurrency controls magically exist.

### Acceptance Criteria

- Assertions inspect external state, not solely `verify(mock)`.
- Test seeding and cleanup are defined.
- Bounded timeouts exist, no guessed sleeps.
- CI logs and test service/infra versions are captured.
- Expected rejections are separated from provider outages.
- Owners and risk levels exist while incomplete.

## 42. Exercise 4 — Audit an "All Tests Green" Report

A team reports:

```text
Unit tests: 214/214 PASS
Code coverage: 93%
HTTP contract tests: NOT_RUN
PostgreSQL integration tests: NOT_RUN
Broker tests: NOT_RUN
Concurrency test: NOT_RUN
Outbox: NOT_IMPLEMENTED
Stock compensation: NOT_IMPLEMENTED
```

Write two conclusions:

1. **Valid conclusion:** business behaviors modeled by unit tests have mock/fixture-level evidence; gaps G01–G07 remain open across various risk tiers.
2. **Invalid conclusion:** the production workflow is completely safe because unit coverage is high.

Then plan the **first three actions** ordered by impact and likelihood. Name owners and acceptance evidence, rather than vaguely saying "add integration tests."

## 43. Self-Check Questions

1. Why does `verify(orders).save(row)` not prove a transaction committed?
2. Why does `InOrder(save, publish)` not prevent losing events on crash?
3. How do `Optional.empty()` and raw `null` differ on a method returning `Optional`?
4. For invalid inputs, why keep dependency stubs out of `@BeforeEach`?
5. When is `ArgumentCaptor` better than literal `verify(...)`?
6. What does an in-memory fake prove about sequential operations, and what does it fail to prove about races?
7. Do contract tests on an HTTP stub validate the real production provider?
8. When a stock hold succeeds and save fails, why isn't a DB rollback enough?
9. What does a transactional outbox make atomic, and what is still needed at consumers?
10. Why can retrying after a timeout cause duplicate side effects?
11. How does a **`BLOCKED_BY_DESIGN`** gap differ from **`UNVERIFIED`**?
12. What minimal artifacts should back a `PASS` entry in an evidence register?
13. Does high code coverage eliminate the need to test schema migrations?
14. Why tie scenario IDs to behaviors instead of helper method names?
15. When are E2E tests needed, and why avoid pushing every branch check into E2E?

## 44. Handover Checklist for Scenario Matrix and Evidence Gaps

Before submitting this exercise:

1. Is there a **real use case** with explicit inputs, outputs, and side effects?
2. Are business rules encoded as `Rxx` or an equivalent traceable structure?
3. Are happy path, validation, not-found, bad data, overflow, and dependency failures included?
4. Does every scenario define **concrete** expected outcomes and what **must not happen**?
5. Is the SUT under test a real object rather than a mock of itself?
6. Are mocks/fakes placed only at **external boundaries** needing isolation?
7. Do tests stub only invoked dependencies, keeping strict stubbing meaningful?
8. Are critical matchers tight enough not to hide wrong IDs or amounts?
9. Do `verify(...)` checks guard only **meaningful** side effects and order?
10. Is `ArgumentCaptor` used to check actual field values where needed?
11. Is it explicitly documented that unit tests **do not** prove protocols, commits, or delivery?
12. Are HTTP adapter tests planned for request/response and error mapping?
13. Are repository tests planned for round-trips, constraints, transactions, and migrations?
14. Are broker tests planned for schemas, routing, acks, retries, and duplicates?
15. Are stock tests covering idempotency, timeouts, and concurrency?
16. Are unbuilt guarantees (outbox/compensation) tracked separately?
17. Does every gap have an ID, owner, priority, acceptance criteria, and accurate status?
18. Are `PASS` statuses backed by **executed tests**, never snippets alone?
19. Do evidence records state JDK, framework, test infra versions, and CI job?
20. Does CI verify tests were **discovered/executed**, not merely compiled?
21. Are P0 scenarios verified before release decisions per policy?
22. Do multi-threaded tests use completion signals/barriers with timeouts and resource cleanup?
23. Does test data avoid real PII or secrets in logs?
24. If an adapter is refactored while keeping its contract, do service unit tests remain stable?
25. Does the final report separate **proven**, **assumed**, and **unproven**?

Whenever a key answer is "no," log a **concrete gap and action**. Never disguise gaps under vague promises to "test more thoroughly later."

## 45. Sample Summary Report After Running Tests

**Illustrative** template, not actual project results:

```text
MODULE: order-submission
COMMIT: <commit-id>
ENVIRONMENT: JDK 17, JUnit Jupiter, Mockito

BEHAVIORAL RULES:
  R01..R10: DEFINED

UNIT EVIDENCE:
  S01..S14: PLANNED
  executed: NOT_RUN
  outcome: NO_EVIDENCE_YET

ADAPTER/INTEGRATION:
  G01: OPEN — Price HTTP mapping
  G02: BLOCKED_BY_DESIGN — Stock idempotency
  G03: OPEN — PostgreSQL constraints
  G04: BLOCKED_BY_DESIGN — Outbox
  G05: BLOCKED_BY_DESIGN — Hold recovery
  G06: OPEN — Broker consumer idempotency
  G07: OPEN — Stock concurrency

RELEASE READINESS:
  NOT_ASSESSED — owners must assess P0 risk

NEXT EVIDENCE:
  A01: local HTTP adapter contract test
  D02: real DB uniqueness test
  O01: implement & verify transactional outbox
```

Once unit tests run successfully in a real project, replace `PLANNED/NOT_RUN` with actual counts, commit, CI job, and traceable PASS/FAIL status. Never flip `RELEASE READINESS` to PASS while a mandatory gap remains unresolved.

## 46. Summary

**Building a scenario matrix turns business requirements into auditable evidence.** With Java/JUnit/Mockito, unit tests on the real service guard validation, pricing, stock holds, call ordering, and row/event payloads. Mocks, stubs, fakes, and `ArgumentCaptor` isolate dependencies and verify contracts; they **do not** run real HTTP, SQL, brokers, or concurrency controls.

After unit tests, always ask: **what remains unproven?** Price/stock HTTP mapping, database transactions, event delivery, idempotency, timeout retries, overselling, crash/recovery, and schema migrations each need fitting evidence. Some gaps merely lack tests or environments; others **lack production mechanisms**, such as compensation or outboxes in this lesson's service, which no amount of extra stubbing can solve.

A complete integrated practice submission delivers more than green tests. It delivers **a scenario matrix, rule traceability, an owned gap register, acceptance criteria, and honest conclusions matching the observed evidence**—maintaining confidence without turning tests into brittle obstacles during refactoring.
