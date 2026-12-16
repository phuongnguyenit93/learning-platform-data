# `stubOnly` When You Only Need to Supply Behavior

In Mockito, most mocks carry out two roles at once: **supplying simulated responses** for a dependency and **recording calls** so tests can use `verify(...)`. Yet not every test needs both. Often the SUT (*system under test*) simply needs a port returning a deterministic price, configuration, or lookup result, while the test checks only the business outcome.

Mockito provides `withSettings().stubOnly()` for that case. The created mock can still be **stubbed** with `when(...).thenReturn(...)`, `thenThrow(...)`, or `thenAnswer(...)`, but it **does not record invocations for verification**. Therefore, you **cannot use it to prove whether a method was or was not called**.

This lesson belongs to the **Advanced Configuration** chapter of the module on practicing test doubles and Mockito in Java unit tests. The goal is to know when `stubOnly` fits, when a normal mock is needed for `verify`/`ArgumentCaptor`, how to combine both in one JUnit Jupiter test, and common mistakes when treating a data-only test double as proof of interaction testing.

## 1. Understand a Mock's Two Responsibilities Before Using `stubOnly`

An ordinary Mockito mock can return test-specified data **and** record call history:

~~~java
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

interface ExchangeRatePort {
    long centsPerUnit(String currency);
}

ExchangeRatePort rates = mock(ExchangeRatePort.class);

when(rates.centsPerUnit("USD")).thenReturn(25_000L);

long value = rates.centsPerUnit("USD"); // 25_000L

verify(rates).centsPerUnit("USD");
~~~

In this snippet:

- `when(...).thenReturn(...)` defines the **behavior** of the test double.
- The actual call `rates.centsPerUnit("USD")` runs on the mock and matches the stubbing.
- `verify(...)` asks Mockito whether that call was recorded.

With `stubOnly`, we retain only the **behavior-supplying responsibility**:

~~~java
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;
import static org.mockito.Mockito.withSettings;

ExchangeRatePort rates = mock(
    ExchangeRatePort.class,
    withSettings().stubOnly()
);

when(rates.centsPerUnit("USD")).thenReturn(25_000L);

long value = rates.centsPerUnit("USD"); // 25_000L

// INVALID on a stub-only mock:
// verify(rates).centsPerUnit("USD");
~~~

Both mocks return `25_000L` for the stubbed call. The key difference is that the `stubOnly` mock **does not maintain interaction history for `verify`**.

~~~mermaid
flowchart LR
    T["JUnit test"] --> S["Real SUT"]
    S --> D{"Test double kind"}
    D --> N["Ordinary mock"]
    D --> O["Stub-only mock"]
    N --> NB["Returns value per stubbing"]
    N --> NH["Records invocations<br/>can verify/capture"]
    O --> OB["Returns value per stubbing"]
    O -. "does not store interaction history" .-> X["Do not use verify"]
~~~

**Do not misread the name:** `stubOnly` still creates a **Mockito mock**, not a hand-written stub class. The term "stub" here describes how the test double is **used**, without changing the interface contract or making the SUT run real dependency code.

## 2. Syntax and API Limits

The API is used directly in Java:

~~~java
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.withSettings;

PriceReader reader = mock(
    PriceReader.class,
    withSettings().stubOnly()
);
~~~

`PriceReader` is an example application-defined interface. `withSettings()` creates a `MockSettings` object; `stubOnly()` enables the mode that does not record invocations. This is especially useful when the test **does not need to check call counts, call order, sent arguments, or absence of interactions** on that mock.

Common stubbing syntaxes still apply:

~~~java
import static org.mockito.Mockito.when;

when(reader.priceOf("SKU-7")).thenReturn(1_250L);
when(reader.priceOf("MISSING"))
    .thenThrow(new IllegalArgumentException("SKU not found"));

when(reader.priceOf("SKU-8")).thenAnswer(invocation -> {
    String sku = invocation.getArgument(0, String.class);
    return sku.endsWith("8") ? 2_000L : 0L;
});
~~~

For `void` methods, configure behavior with `doThrow(...)` or `doAnswer(...)` just as with an ordinary mock, if genuinely needed. **Using `stubOnly` does not forbid stubbing void methods; it only forbids verifying interactions later.**

### What `stubOnly` Does Not Provide

- Does not run real methods like `spy(real)`. Unstubbed methods still follow the configured default answer rather than entering the production implementation.
- Does not make the mock **thread-safe** or automatically resolve races in multi-threaded tests.
- Does not replace a fake with business state. Unstubbed calls are not automatically stored in a fake data store.
- Does not guarantee every wrong-argument call fails immediately. Unmatched stubs can still receive default return values.
- Does not replace designing I/O boundaries or integration tests for real HTTP/database adapters.

## 3. Comparing Ordinary Mocks and Stub-Only Mocks

| Capability | Ordinary mock | `stubOnly` mock |
| --- | --- | --- |
| `when(...).thenReturn(...)` | Yes | Yes |
| `thenThrow(...)` / `thenAnswer(...)` | Yes | Yes |
| Returns default answer when no stub matches | Yes | Yes |
| `verify(mock).method(...)` | Yes | **No** |
| `verify(mock, never()).method(...)` | Yes | **No** |
| `verifyNoInteractions(mock)` | Yes | **Cannot be used to conclude** |
| `InOrder.verify(mock)` | Yes | **No** |
| `ArgumentCaptor.capture()` in `verify` | Yes | **No** |
| Tests business logic via SUT outcome | Yes | Yes |
| Runs dependency's real code by default | No, unless specially configured | No |
| Usable to test real I/O adapters | No; adapter is replaced by mock | No; adapter is replaced by mock |

Do not infer that "not recording invocations" means `verifyNoInteractions(stubOnlyMock)` always passes. **That is not a valid check for this kind of mock.** Mockito may reject verification on a stub-only mock with an exception stating verification is unsupported; the exact exception/message organization depends on library version.

`stubOnly` may reduce the overhead of recording invocations when many calls occur, but that is **not a reason to trade away verification when the contract actually requires checking interactions**. Do not promise specific performance gains upfront; optimize based on actual test suites and readability.

## 4. Choosing the Boundary: Input Data vs. Business Side Effects

Consider a shipping quote service:

- `RateGateway` is a **rate-reading** port. The test only needs it to return a deterministic fee.
- `QuoteLedger` is a **quote-recording** port. Calling `record(...)` with the right data is a business side effect that must be verified.
- `ShippingQuoteService` is the real SUT, holding validation rules, zone normalization, and total fee calculation.

Diagram:

~~~mermaid
flowchart TD
    J["JUnit Jupiter"] --> S["ShippingQuoteService<br/>Real SUT"]
    S --> R["RateGateway<br/>stub-only mock"]
    S --> L["QuoteLedger<br/>ordinary mock"]
    R --> RV["Provides rate<br/>no verify"]
    L --> LV["Records quote<br/>verify/captor"]
    R -. "replaces adapter" .-> X["Rate table / external API"]
    L -. "replaces adapter" .-> Y["Real database / event"]
~~~

This configuration avoids two extremes: using history-recording mocks everywhere even when interactions do not matter, or using `stubOnly` on **both ports** and losing the ability to prove the service recorded the quote.

If the business contract requires **never calling the rate gateway on invalid input**, `RateGateway` is no longer a "data-only" dependency in **the test verifying that contract**. In that test, use an ordinary mock for `RateGateway` instead of forcing `stubOnly` to do something it was not designed for.

## 5. Self-Contained Java 17 Service Used in This Lesson

Price model and interfaces:

~~~java
record ShippingQuote(
    String zone,
    int grams,
    long rateMinorUnits,
    long handlingMinorUnits,
    long totalMinorUnits
) {}

interface RateGateway {
    long rateFor(String zone, int grams);
}

interface QuoteLedger {
    void record(ShippingQuote quote);
}

final class RateUnavailableException extends RuntimeException {
    RateUnavailableException(String message) {
        super(message);
    }
}
~~~

`minorUnits` uses the smallest currency unit by system convention, avoiding unnecessary floating-point arithmetic. `ShippingQuote` is a record with value-based `equals`, making JUnit assertions and Mockito verification readable.

Service:

~~~java
import java.util.Locale;
import java.util.Objects;

final class ShippingQuoteService {
    private final RateGateway rates;
    private final QuoteLedger ledger;
    private final long handlingMinorUnits;

    ShippingQuoteService(
            RateGateway rates,
            QuoteLedger ledger,
            long handlingMinorUnits) {
        this.rates = Objects.requireNonNull(rates);
        this.ledger = Objects.requireNonNull(ledger);
        if (handlingMinorUnits < 0) {
            throw new IllegalArgumentException("Negative handling fee");
        }
        this.handlingMinorUnits = handlingMinorUnits;
    }

    ShippingQuote quote(String rawZone, int grams) {
        if (rawZone == null || rawZone.isBlank()
                || grams <= 0) {
            throw new IllegalArgumentException("Invalid zone/weight");
        }

        String zone =
            rawZone.trim().toUpperCase(Locale.ROOT);
        if (!zone.matches("[A-Z]{2,6}")) {
            throw new IllegalArgumentException("Invalid zone");
        }

        long rate = rates.rateFor(zone, grams);
        if (rate < 0) {
            throw new IllegalStateException("Negative rate");
        }

        long total =
            Math.addExact(rate, handlingMinorUnits);

        ShippingQuote result = new ShippingQuote(
            zone, grams, rate, handlingMinorUnits, total
        );
        ledger.record(result);
        return result;
    }
}
~~~

Contract:

1. Invalid input → throw `IllegalArgumentException` before looking up rates or recording in the ledger.
2. Valid input → normalize zone, look up rate, then add handling fee.
3. Negative rate → fail, do not record quote.
4. Rate gateway throws `RateUnavailableException` → propagate failure, do not record quote.
5. Success → record exact `ShippingQuote` and return it to caller.

The SUT does not use Spring, a database, or HTTP directly. Injecting dependencies through the constructor lets a unit test check logic without touching real infrastructure.

## 6. Unit Test Combining Stub-Only and Ordinary Mocks

This is a clearly valuable use of `stubOnly`: one port only returns data, while another holds a side-effect responsibility requiring verification.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;
import static org.mockito.Mockito.withSettings;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class ShippingQuoteServiceTest {
    // Ordinary mock because recording behavior needs verification.
    @Mock QuoteLedger ledger;

    // Stub-only because these tests only need rate responses.
    private RateGateway rates;
    private ShippingQuoteService service;

    @BeforeEach
    void setUp() {
        rates = mock(
            RateGateway.class,
            withSettings().stubOnly()
        );
        service = new ShippingQuoteService(
            rates, ledger, 5_000L
        );
    }

    @Test
    void tinhDungPhiVaGhiBaoGia() {
        when(rates.rateFor("HCM", 750))
            .thenReturn(25_000L);

        ShippingQuote actual =
            service.quote(" hcm ", 750);

        ShippingQuote expected = new ShippingQuote(
            "HCM", 750, 25_000L, 5_000L, 30_000L
        );
        assertEquals(expected, actual);

        // Verify only the important business side effect.
        verify(ledger).record(expected);

        // DO NOT verify on rates (stub-only).
    }

    @Test
    void khuVucSaiThiKhongGhiSo() {
        assertThrows(
            IllegalArgumentException.class,
            () -> service.quote(" ", 750)
        );

        verifyNoInteractions(ledger);
    }

    @Test
    void congGiaLoiThiKhongGhiSo() {
        when(rates.rateFor("HCM", 750)).thenThrow(
            new RateUnavailableException("Rate API unavailable")
        );

        assertThrows(
            RateUnavailableException.class,
            () -> service.quote("HCM", 750)
        );

        verifyNoInteractions(ledger);
    }

    @Test
    void rateAmThiBiTuChoiVaKhongGhiSo() {
        when(rates.rateFor("HCM", 750))
            .thenReturn(-10L);

        assertThrows(
            IllegalStateException.class,
            () -> service.quote("HCM", 750)
        );

        verifyNoInteractions(ledger);
    }
}
~~~

**Key point:** making `rates` stub-only **does not diminish the value of outcome assertions** or verification on `ledger`. It only restricts interaction checking on **`rates` itself**.

Lifecycle note: `MockitoExtension` manages the `@Mock QuoteLedger` field; `rates` is created explicitly in `@BeforeEach` as a fresh instance every time. Do not reuse a single stub-only mock across multiple tests assuming all stubbing, state, or configuration is automatically wiped.

### Why Not Stub Everything Upfront in `@BeforeEach`?

If you write `when(rates.rateFor("HCM", 750)).thenReturn(...)` for every test, the invalid-input branch **never uses that stub**. Under strict stubbing, unused stubs can raise unnecessary warnings/exceptions. Placing stubbing close to the test that uses it keeps fixtures clear. `stubOnly` **is not a command to disable strictness**; treat Mockito/JUnit extension strict stubbing policies separately from whether invocations are recorded for `verify`.

## 7. Do Not Verify a Stub-Only Mock: A Limit You Must Accept

The following lines are **not valid tests** when `rates` is created with `withSettings().stubOnly()`:

~~~java
// DO NOT do this with a stub-only mock:
verify(rates).rateFor("HCM", 750);

verify(rates, never()).rateFor("HCM", 750);

verifyNoInteractions(rates);
~~~

They are illustrative code **intentionally not to be executed**, not assertions to add to `ShippingQuoteServiceTest`. Mockito does not keep call history to answer these questions.

Having previously written `when(rates.rateFor("HCM", 750)).thenReturn(...)` is also **not proof that the SUT called** `rateFor(...)`. Stubbing is just a prepared condition. If the SUT bypasses the rate gateway and returns a wrong result, the assertion on `ShippingQuote` is what catches outcome bugs.

For ordinary mocks, such interaction checks can be helpful. For stub-only mocks, **do not try to recover verification** via `Mockito.reset(...)` or `mockingDetails(...).getInvocations()`: this kind of mock was built specifically not to store that history. Create an **ordinary mock** for tests that require verification.

## 8. When You Must Prove "Invalid Input Does Not Call the Gateway," Use an Ordinary Mock

The requirement "do not look up rates on invalid input" is an **interaction rule** with `RateGateway`, not just a calculation. The test below creates ordinary mocks to prove exactly that:

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoInteractions;

import org.junit.jupiter.api.Test;

class ShippingQuoteServiceValidationTest {
    @Test
    void inputSaiThiKhongDuocChamVaoCongGiaVaSo() {
        // Both are ordinary mocks: verification is required.
        RateGateway rates = mock(RateGateway.class);
        QuoteLedger ledger = mock(QuoteLedger.class);

        ShippingQuoteService service =
            new ShippingQuoteService(
                rates, ledger, 5_000L
            );

        assertThrows(
            IllegalArgumentException.class,
            () -> service.quote(" ", 750)
        );

        verifyNoInteractions(rates, ledger);
    }
}
~~~

There is no contradiction between the two test classes:

- `ShippingQuoteServiceTest` in Section 6 uses `rates` as stub-only because it **only needs rate responses**, while verifying side effects on `ledger`.
- `ShippingQuoteServiceValidationTest` uses `rates` as an ordinary mock because it **must prove zero calls** hit the rate gateway on invalid input.

**Choose the test double according to what needs proving in that specific test**, rather than labeling an interface "always stub-only" or "always ordinary mock" everywhere.

There is no need to use a spy just to see whether rates were queried. A spy can run real implementations and trigger I/O; an ordinary mock suffices to verify boundary interactions.

## 9. `ArgumentCaptor` Works on Observed Mocks, Not Stub-Only Mocks

Suppose you want to inspect the payload the SUT constructs for the ledger:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;

import org.mockito.ArgumentCaptor;

// Placed inside a @Test where ledger is an ordinary mock,
// and the service has run successfully.
ArgumentCaptor<ShippingQuote> captor =
    ArgumentCaptor.forClass(ShippingQuote.class);

verify(ledger).record(captor.capture());

ShippingQuote saved = captor.getValue();
assertEquals("HCM", saved.zone());
assertEquals(750, saved.grams());
assertEquals(30_000L, saved.totalMinorUnits());
~~~

The captor **captures the argument from an interaction Mockito recorded on `ledger`**. It cannot extract arguments from `rates` when `rates` is configured as `stubOnly`.

If `ShippingQuote` is a record with an appropriate `equals`, `verify(ledger).record(expected)` as in Section 6 is usually simpler. Use a captor when payloads contain dynamically computed fields, objects lack suitable `equals`, or specific fields need explaining per contract. Do not capture everything just to inflate assertion counts.

For ports requiring frequent verification or capture, **using an ordinary mock** is far more natural than forcing a stub-only mock to serve two roles.

## 10. `stubOnly` Is Not Synonymous with Strict, Lenient, Deep Stub, or Spy

These configurations solve **different problems**:

| Mechanism | Purpose | Difference from `stubOnly` |
| --- | --- | --- |
| `withSettings().stubOnly()` | Mock supplies behavior only, does not record interactions to verify. | Deliberately gives up verification on that mock. |
| Strict stubbing / `STRICT_STUBS` | Detects unused stubs and mismatched arguments per Mockito policy. | A policy checking **stubbing**, does not make a mock data-only. |
| `lenient()` or `withSettings().lenient()` | Relaxes certain strict stubbing checks. | Does not mean skipping invocation recording for stub-only optimization. |
| `RETURNS_DEEP_STUBS` | Creates mocks for chained calls returning other mocks. | Does not remove the need for boundary design or verification. |
| `spy(real)` | Runs real implementation when unstubbed; can record calls. | Very different from stub-only mocks that do not run real methods by default. |
| Hand-written fake | Replaces dependency with simple in-memory logic/state. | Can support multiple calls/state; not a Mockito mock. |
| `delegatesTo(real)` | Forwards certain mock calls to a real delegate via default answer. | Can execute real I/O; not synonymous with stub-only. |

### Do Not Confuse Strictness with Recording Verification

In Mockito, **stubbing** and **interaction verification** are related concerns, not identical ones. `stubOnly` specifies a mock kind that does not retain invocations for `verify`. Strict stubbing is a policy checking how stubs are declared and consumed; exact behavior depends on Mockito version, session lifecycle, and the extension used.

Therefore, do not rely on `stubOnly` to silently suppress every `UnnecessaryStubbingException` or enable an unrequested "lenient mode". When encountering unused stubs, the preferred fix remains **deleting unused stubs and placing stubs close to each scenario**.

### Default Answers Do Not Auto-Fail When Unstubbed

For example, `RateGateway.rateFor(...)` returns `long`. With an ordinary default answer, a call not matching a stub can return `0L`. If `0L` is a valid rate, a test can miss parameter bugs if assertions are weak.

To reduce that risk, control inputs in one of two ways:

- Stub for **exact arguments** and assert outcomes with distinctive values, e.g., `25_000L`.
- If the requirement genuinely needs checking passed arguments, use an **ordinary mock** to `verify(rates).rateFor("HCM", 750)`.
- If a fake with strict rules is needed, build a fake that throws on any missing key rather than relying on Mockito's default answer.

Do not use overly broad matchers like `anyString()` for every input if that masks normalization or routing bugs.

## 11. Combining `thenAnswer` with Stub-Only: Input-Dependent Data

`stubOnly` does not force returning a constant. You can still compute data from the Java call's arguments:

~~~java
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;
import static org.mockito.Mockito.withSettings;

RateGateway rates = mock(
    RateGateway.class,
    withSettings().stubOnly()
);

when(rates.rateFor(anyString(), anyInt()))
    .thenAnswer(invocation -> {
        String zone =
            invocation.getArgument(0, String.class);
        int grams =
            invocation.getArgument(1, Integer.class);

        if ("HCM".equals(zone) && grams > 0) {
            return grams * 10L;
        }
        throw new IllegalArgumentException(
            "No rate for this zone/weight"
        );
    });
~~~

When the SUT calls `rates.rateFor("HCM", 750)`, the Answer returns `7_500L`. For other zones, the Answer throws per test logic. This is **an input-computed stub**, not a fake of the real rating system.

Notes:

- `anyString()` and `anyInt()` are Mockito matchers used **only inside stubbing/verification**, not data values for constructing `ShippingQuote`.
- If a method has overloads, the static type of the matcher determines which overload Java selects.
- The `thenAnswer(...)` callback still executes when the stub matches; `stubOnly` only omits interaction history for verification.
- If logic inside the Answer grows long, stateful, multi-branched, and dependent on call order, consider a **clearly named fake class** instead of overusing Answer.

An overly complex Answer easily turns the unit test into a place holding logic that needs testing a second time, blurring whether bugs live in the service or the fake.

## 12. When `void` Methods and External Side Effects Exist

Mockito's ordinary mock does **nothing** by default for `void` methods unless configured otherwise. Hence writing `doNothing().when(mock).voidMethod(...)` solely so the method writes no data is usually redundant.

Suppose:

~~~java
interface MessageSender {
    void send(String orderId);
}
~~~

If a test **only needs a no-op sender** and does not care whether it was called:

~~~java
MessageSender sender = mock(
    MessageSender.class,
    withSettings().stubOnly()
);

// Can inject sender as a dependency that "swallows" calls.
// However, the test CANNOT verify send(...).
~~~

This is a case where stub-only can work; still, watch the business objective. In a flow "if payment fails, confirmation **must not be sent**," **not sending** is the very contract to protect, so create an **ordinary mock**:

~~~java
MessageSender sender = mock(MessageSender.class);

// After calling the real SUT and completing the workflow:
verify(sender, never()).send("ORD-17");
~~~

If the requirement forbids **any** send command, `verifyNoInteractions(sender)` or a `never()` verification with a suitably broad matcher may fit better than forbidding a single ID. Consider whether other methods on the sender are allowed to run.

**Do not choose stub-only just because "all void methods are merely side effects."** Often the void method call itself is the key thing to verify.

## 13. Do Not Infer "No Record Exists" from a Behavior-Only Mock

A stub-only mock has no invocation history for verification. Nor is it a database, transaction, or real production state. Therefore, it **proves none** of the following:

- No write operation was requested by the SUT.
- The real database contains no record.
- The transaction rolled back when an exception occurred.
- The message broker received no event.
- Async workers will not call the dependency after the test finishes checking.

To prove a Java port **was not called**, use an **ordinary mock** and `verify(..., never())` or `verifyNoInteractions(...)` at the right moment. To prove **no physical data exists** after a real transaction, write an integration test against the corresponding database. To verify **no async send occurred**, wait for the workflow to finish or control the scheduler/executor before verifying.

Example:

~~~java
// In a unit test using an ordinary mock for side effects:
verifyNoInteractions(ledger);

// This only proves there were no interactions on that ledger mock.
// It is not a direct check of real database state.
~~~

`stubOnly` streamlines **supplying data**, not a shortcut for negative tests that need to observe side effects.

## 14. Do Not Automatically Turn Every Mock into `stubOnly` for Performance

Because `stubOnly` skips recording invocations, it can trim some memory/bookkeeping overhead. For most small unit tests, however, **test readability and trustworthiness** matter far more.

A sensible guide:

| Case | Option to consider | Reason |
| --- | --- | --- |
| Port only returns a price and test only asserts total | `stubOnly` or simple stub/fake | No call history needed for that goal. |
| Port sends email; test must prove sent only after save | Ordinary mock | Needs `verify(...)` on the send command. |
| Invalid input must never call remote API | Ordinary mock | Needs negative verification on that API. |
| Need `ArgumentCaptor` to read generated payload | Ordinary mock on payload-receiving port | Captor relies on verification. |
| Many lookup calls without caring about call count | `stubOnly` | Avoids storing unused interaction traces. |
| Fake repository with `Map` and save/find rules | Hand-written fake | Clearer state and domain semantics than a chain of Answers. |
| Need to run part of a real implementation | Intentional spy or dependency redesign | Stub-only does not run real code. |
| Need to verify actual HTTP requests / SQL | Integration/contract test at adapter boundary | Neither ordinary mocks nor stub-only run real adapters. |

Use `stubOnly` only when you **accept giving up verification on that mock**. If a test requires both stubbing and verification, an ordinary mock already does both without workarounds.

## 15. Common Errors

| Symptom | Likely cause | How to fix |
| --- | --- | --- |
| `verify(stubOnlyMock)` throws exception | Mock was created with `stubOnly` and records no invocations. | Use an ordinary mock for dependencies requiring verification. |
| `verifyNoInteractions(stubOnlyMock)` unusable | Stub-only provides no history for verification. | Create an ordinary mock if proving zero calls. |
| Test only asserts the value returned directly by mock | Test has not run real SUT logic. | Inject stub into SUT, call business method, assert output. |
| Assertion occasionally receives unexpected `0` | Call did not match stub and hit primitive default. | Stub exact arguments, use distinctive assertion values, or use a fail-fast fake. |
| `UnnecessaryStubbingException` | Extra stub in setup or unused test branch. | Clean up unused stubs; stub only in scenarios that need them. |
| `InvalidUseOfMatchersException` | Mixing literals/matchers or using matchers as data values. | Use matchers only inside stubbing/verification; use `eq(...)` when needed. |
| `ArgumentCaptor` captures no calls | Captor requires verification on a history-recording mock. | Capture on an ordinary mock; do not use stub-only for ports requiring capture. |
| Spy makes real HTTP calls during stubbing | Spy may run real method inside `when(spy.method())`. | Prefer mocking interfaces; if genuinely spying, use `doReturn` intentionally. |
| Test fails after refactor though business logic is unchanged | Verifying too many internal interactions. | Assert outputs; verify only contract-level side effects. |
| Test passes even though SUT called external port unexpectedly | Gave up verification ability via `stubOnly`. | Switch that port to an ordinary mock in invariant-guarding tests. |
| Test green, production adapter broken | Mocks do not execute real HTTP/SQL or brokers. | Add integration/contract tests for the corresponding boundary. |
| Async test concludes no interactions too early | Worker has not executed before verification. | Await future/completion signal or control executor, then use ordinary mock. |

**Quick diagnostic:** ask "Does this test need a **response** from the dependency, or **proof** that the dependency was/was not called?" The answer determines whether `stubOnly` fits.

## 16. Exercise: Design Test Doubles to Match the Goal

A `DiscountCheckoutService` takes:

~~~java
interface DiscountCatalog {
    int percentageFor(String customerTier);
}

interface PaymentGateway {
    boolean charge(String orderId, long amountMinorUnits);
}

interface ReceiptSender {
    void sendReceipt(String orderId);
}
~~~

Illustrative policy:

- If customer tier is `VIP`, catalog returns `20` percent discount.
- If discounted amount is invalid, service must not call gateway or sender.
- If charge is declined, receipt must not be sent.
- If charge succeeds, service returns `PAID` status and sends receipt for that orderId.

**Requirements:**

1. Use `mock(DiscountCatalog.class, withSettings().stubOnly())` to provide the percentage for a test **checking calculation only**. Stub `percentageFor("VIP")` to return `20`, then assert the exact amount through the real SUT.
2. Use **ordinary mocks** for `PaymentGateway` and `ReceiptSender` when charge and receipt sending must be verified.
3. Write a `DECLINED` test: stub catalog and payment; assert status, then `verifyNoInteractions(receiptSender)`.
4. Write an invalid-input test: because you must prove **catalog is not called**, replace the stub-only catalog with an **ordinary mock** dedicated to this test and use `verifyNoInteractions(catalog, payment, receiptSender)`.
5. Explain why calling `verify(discountCatalog).percentageFor("VIP")` on stub-only would be invalid.
6. If you need to inspect the request the service sends to the payment gateway, use `ArgumentCaptor` on an **ordinary mock** of payment; capture the real request type if the API uses a request object.
7. If the catalog has in-memory state and complex tier-based rules, when is a fake clearer than a long `thenAnswer(...)` chain?
8. When sending real email receipts or committing real payments, should integration/contract tests also be added?

**Example Arrange Skeleton:**

~~~java
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;
import static org.mockito.Mockito.withSettings;

DiscountCatalog discounts = mock(
    DiscountCatalog.class,
    withSettings().stubOnly()
);
PaymentGateway payment = mock(PaymentGateway.class);
ReceiptSender receipts = mock(ReceiptSender.class);

when(discounts.percentageFor("VIP")).thenReturn(20);

// Instantiate real SUT using these three dependencies.
// Stub payment per branch, call SUT, then assert + verify
// on payment/receipts. Do not verify on discounts.
~~~

This skeleton does not declare `DiscountCheckoutService` or the result model; that is for the learner to complete. Do not write a test that only calls `discounts.percentageFor("VIP")` and asserts `20`, as that only tests the stub declared by the test itself.

## 17. Checklist Before Enabling `stubOnly`

- **Purpose:** Does this mock only supply values/exceptions for the SUT to run, or does the test need to know when it was called?
- **No verify:** Do you accept that you cannot call `verify(...)`, `never()`, `verifyNoInteractions(...)`, `InOrder`, or capture interactions on that mock?
- **Real SUT:** Are you testing the output of business code rather than just values returned by the mock?
- **Boundary:** Do ports with important side effects remain ordinary mocks to protect interactions?
- **Default values:** Unstubbed calls can return `0`, `false`, or `null`; are assertions strong enough?
- **Matchers:** Are argument types right, avoiding overly broad matchers hiding bugs?
- **Fixture:** Is the mock recreated per test that needs it, without reusing state and stubbing across scenarios?
- **Strictness:** Have you distinguished `stubOnly` from `lenient` and strict stubbing policy, not using it to hide unused stubs?
- **Void:** Does the void method genuinely only need to "cause no effect," or is the save/send call a contract requiring verification?
- **Captor:** If arguments must be captured, did you choose an ordinary mock on the right dependency?
- **Spy/fake:** Is real code or self-managed state needed? `stubOnly` does not replace spies/fakes.
- **Integration:** If the goal is checking real HTTP/DB/brokers, are there dedicated tests at the adapter boundary?
- **Readability:** Can a new reader tell why this port is stub-only while another requires verification?
- **Maintainability:** Does the test avoid locking into call counts and ordering not belonging to the contract?

**References:** [Mockito `MockSettings` Javadoc](https://javadoc.io/doc/org.mockito/mockito-core/latest/org/mockito/MockSettings.html), [Mockito API `mock(...)` and `withSettings()`](https://javadoc.io/doc/org.mockito/mockito-core/latest/org/mockito/Mockito.html), and [JUnit Jupiter User Guide](https://docs.junit.org/current/user-guide/). Cross-check against your project's actual Mockito/JUnit versions.

**Takeaway:** `withSettings().stubOnly()` is meant for test doubles **that only need to supply behavior**: it still accepts stubbing and returns simulated data, yet **does not record invocation history for verify/capture**. Use it for data-reading ports when SUT output is sufficient proof; use **ordinary mocks** for dependencies needing verification of being called, not called, or receiving exact payloads. Choosing the right boundary keeps Java tests meaningful, isolates dependencies effectively, and resists breaking during refactoring.