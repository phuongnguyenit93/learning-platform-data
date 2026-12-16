# `PotentialStubbingProblem` and Argument Mismatches in Behavior Setup

## 1. Problem: Mock Is Stubbed for One Argument, SUT Passes Another

A Java unit test testing a quoting service declares:

~~~java
when(prices.priceFor("book-1"))
        .thenReturn(new BigDecimal("50.00"));
~~~

However, the real service normalizes the SKU before calling the dependency:

~~~java
String sku = rawSku.trim().toUpperCase(Locale.ROOT);
BigDecimal unitPrice = prices.priceFor(sku);
~~~

With input `" book-1 "`, the actual call is `prices.priceFor("BOOK-1")`. Under an appropriate strict stubbing configuration, Mockito may report:

~~~text
org.mockito.exceptions.misusing.PotentialStubbingProblem:
Strict stubbing argument mismatch. Please check:
 - this invocation of 'priceFor' method:
    prices.priceFor("BOOK-1");
 - has following stubbing(s) with different arguments:
    prices.priceFor("book-1");
~~~

A small mistake in a fixture can feel mysterious if a learner only looks at `verify` at the end of the test. `PotentialStubbingProblem` is typically thrown **when a suspicious invocation occurs**, not by an assertion running later.

This lesson belongs to the **Troubleshooting** chapter of module **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING**. The module's scope is practicing test doubles and Mockito to isolate dependencies in Java unit tests—from stubbing and argument matchers to `verify` and `ArgumentCaptor`; distinguishing mock, stub, fake, and spy; and avoiding tests brittle to refactoring. The focus here is **`PotentialStubbingProblem` and argument mismatches in stub setup**.

After this lesson, you will know how to:

1. Explain what a strict-stubbing argument mismatch is and when Mockito reports `PotentialStubbingProblem`.
2. Distinguish **actual invocation**, **stub declaration**, **verification**, and default answers.
3. Read stack traces, locate the misconfigured stub line in tests, and trace how arguments are built in the SUT.
4. Spot mismatches caused by normalization, `equals`, `BigDecimal`, `null`, matchers, overloading, and stale fixtures.
5. Distinguish `PotentialStubbingProblem` from `UnnecessaryStubbingException`, `InvalidUseOfMatchersException`, and verification errors.
6. Fix the stub or the SUT based on the **business contract**, rather than arbitrarily disabling strictness.
7. Use `doReturn` / `BDDMockito.willReturn` for multiple stubs on the same method when collisions arise during setup.
8. Know when `lenient()` can be acceptable and the harm of overusing it.
9. Write Java 17/JUnit 5/Mockito tests with isolated fixtures, minimal stubbing, and clear assertions.

## 2. Three Concepts: Stubbing, Invocation, and Verification

**Stubbing** in the Arrange phase describes how a mock should respond:

~~~java
when(prices.priceFor("BOOK-1"))
        .thenReturn(new BigDecimal("50.00"));
~~~

**Invocation** is an actual call from the SUT to the mock:

~~~java
BigDecimal value = prices.priceFor("BOOK-1");
~~~

**Verification** in the Assert phase checks that a call occurred:

~~~java
verify(prices).priceFor("BOOK-1");
~~~

| Stage | Performed by | Purpose | Question when suspecting an issue |
| --- | --- | --- | --- |
| Stubbing | Test setup | Supply response or exception | Which argument was declared, and on which line? |
| Invocation | SUT / code calling mock | Run business logic with simulated dependency | Which argument did the mock actually receive? |
| Verification | Test after Act | Guard meaningful interactions | Did the call occur per contract? |

**The cause of `PotentialStubbingProblem` lies in a stubbing–invocation discrepancy in a strict context**; not every "wanted but not invoked" error is this exception type.

### 2.1. Example of a `verify` Never Reached

~~~java
when(prices.priceFor("book-1"))
        .thenReturn(new BigDecimal("50.00"));

Quote quote = service.quote(" book-1 ", 2);

// In a strict context detecting a mismatch,
// execution can stop before reaching this verify line.
verify(prices).priceFor("BOOK-1");
~~~

If the test stops inside `service.quote(...)`, editing the final `verify` usually will not fix the root cause. Compare the **argument in stubbing** against the **argument produced by the SUT**.

### 2.2. Not Every Unstubbed Call Throws `PotentialStubbingProblem`

Mockito detects mismatches using **conditions and heuristics** within its strict stubbing mechanism, partly to avoid false positives when a test declares multiple stubs itself. A call with no matching stub does not unconditionally throw `PotentialStubbingProblem`.

When **no stub exists at all** for a method, the mock uses its default answer. For typical reference return types, the result may be `null`, after which the SUT throws another exception or takes an unintended branch. With an unused stub, an error may appear **at test teardown** as `UnnecessaryStubbingException`.

Therefore, read the **actual exception and stack trace**; do not diagnose intuitively as "different argument always means `PotentialStubbingProblem`".

## 3. What Does Strict Stubbing Protect?

Mockito defines `Strictness` levels; for instance:

- `Strictness.STRICT_STUBS`: attempts to catch unused stubs and argument mismatches early, making tests clearer.
- `Strictness.WARN`: surfaces certain checks as warnings in supported integrations.
- `Strictness.LENIENT`: reduces strict stubbing checks, which can mask wrong fixture data.

In JUnit Jupiter, use `MockitoExtension` and configure explicitly:

~~~java
@ExtendWith(MockitoExtension.class)
@MockitoSettings(strictness = Strictness.STRICT_STUBS)
class PriceQuoteServiceTest {
    // ...
}
~~~

`MockitoExtension` in modern Mockito versions typically defaults to strict stubbing; specifying it explicitly makes the example's intent easy to follow. `Strictness` **does not alter Java comparison rules** such as `String.equals`, `BigDecimal.equals`, or matcher logic.

### 3.1. Detecting Mismatches vs. Detecting Unused Stubs

**Mismatch:** executed code calls a method with a different argument than a declared stub in a situation Mockito flags as suspicious.

**Unused stubbing:** the test creates a stub that is never used in that scenario, e.g., an invalid request stops the service before calling the gateway.

These two phenomena require two different fixes. Do not apply `lenient()` to an entire class to silence all warnings before understanding why.

### 3.2. Why Keep Strict Stubbing?

Strict stubbing helps catch early when:

- A test declares the wrong SKU, order ID, currency, or tenant.
- A test refactored inputs yet forgot to update stubs.
- A service transforms arguments according to a rule the test did not anticipate.
- Setup is overly broad with many unused stubs.
- A mock returns default values allowing a weak assertion to still pass.

It does not replace `assertEquals` or `verify`, yet adds valuable diagnostic feedback.

## 4. Reading the Message and Stack Trace in Order

Abbreviated example:

~~~text
org.mockito.exceptions.misusing.PotentialStubbingProblem:
Strict stubbing argument mismatch. Please check:
  - this invocation of 'priceFor' method:
     prices.priceFor("BOOK-1");
     -> at PriceQuoteService.quote(PriceQuoteService.java:31)

  - has following stubbing(s) with different arguments:
     prices.priceFor("book-1");
     -> at PriceQuoteServiceTest.someTest(...)
~~~

Line numbers and formatting may vary by Mockito version; **do not assert verbatim error output**.

How to read it:

1. **Error type:** confirm it is `PotentialStubbingProblem`, rather than merely spotting the word "argument".
2. **Actual invocation:** which method was called, which argument was passed, and the SUT source location.
3. **Candidate stubbing:** which stub of the same method has different arguments, and the test source location.
4. **Origin of the argument:** did the SUT trim, uppercase, map a DTO, change types, or pick a different ID?
5. **Business contract:** must the port receive the normalized argument or the raw one?
6. **Fix direction:** is the stub wrong, is the SUT wrong, or does the scenario intentionally use multiple arguments?
7. **Re-verify:** run the test, asserting outcomes and relevant external effects.

~~~mermaid
flowchart TD
    A["PotentialStubbingProblem"] --> B["Read actual invocation"]
    B --> C["Read stubbing candidates"]
    C --> D{"Why do arguments differ?"}
    D --> E["Normalize / equals / null / type / fixture"]
    E --> F{"Check against contract"}
    F -- "Stub wrong" --> G["Fix stub accurately"]
    F -- "SUT wrong" --> H["Fix SUT logic"]
    F -- "Intentional multiple stubs" --> I["doReturn / willReturn"]
    F -- "Rare exception" --> J["lenient on one stub"]
    G --> K["Re-run + assert/verify"]
    H --> K
    I --> K
    J --> K
~~~

### 4.1. Do Not Reverse-Fix the SUT Just to Match the Stub

If the domain specifies that SKUs sent to the catalog must be uppercase, **do not remove normalization in the SUT** just to stop `when(priceFor("book-1"))` from failing. Fix the stub to `"BOOK-1"`, then `verify` that the SUT actually sends the right code.

Conversely, if the catalog **is case-sensitive** and contracts to receive the raw code, normalizing in the SUT is a bug; tests must protect the right domain behavior.

## 5. String Mismatches and Parameter Normalization

SUT:

~~~java
String normalized =
        rawSku.trim().toUpperCase(Locale.ROOT);

BigDecimal price = prices.priceFor(normalized);
~~~

Data:

~~~text
rawSku     = " book-1 "
normalized = "BOOK-1"
~~~

Non-matching stub:

~~~java
when(prices.priceFor("book-1"))
        .thenReturn(new BigDecimal("50.00"));
~~~

Matching stub:

~~~java
when(prices.priceFor("BOOK-1"))
        .thenReturn(new BigDecimal("50.00"));
~~~

If normalization is a business rule, the test should verify both **output** and **the argument sent to the dependency**:

~~~java
Quote result = service.quote(" book-1 ", 2);

assertEquals(new BigDecimal("100.00"), result.total());
verify(prices).priceFor("BOOK-1");
~~~

### 5.1. Do Not Use `anyString` Just to Turn the Test Green

~~~java
when(prices.priceFor(anyString()))
        .thenReturn(new BigDecimal("50.00"));
~~~

may avoid a mismatch yet can **hide a bug sending the wrong SKU**. When the test needs to verify the uppercase code, an exact literal is better. Use a broad matcher only when all valid strings are genuinely equivalent for that test's goal, alongside separate assertions protecting key values.

### 5.2. Locale Can Cause Nondeterminism

`String.toUpperCase()` without a locale uses the default locale. For identifiers governed by locale-independent case folding, `toUpperCase(Locale.ROOT)` is usually more appropriate.

If the domain uses accented characters or complex Unicode codes, an explicit canonicalization policy is required; do not assume trim + uppercase suffices for every system.

### 5.3. Differences in Whitespace or Invisible Characters

Even when logs print two strings that look "identical", there may be spaces, tabs, Unicode characters, or encoding differences. When investigating, inspect **length/characters in local fixtures** without printing sensitive data to CI. For production data, never log full tokens or identifiers merely to debug mocks.

## 6. Type Mismatches, `equals`, `BigDecimal`, and Mutable Objects

Mockito compares arguments using the chosen matchers; when concrete values are used, comparison semantics normally rely on `equals`. Check **types** and **equality semantics**, not just printed string representations.

### 6.1. `BigDecimal` Equal Numerically Yet Differing in Scale

~~~java
BigDecimal first = new BigDecimal("10.0");
BigDecimal second = new BigDecimal("10.00");

assertEquals(0, first.compareTo(second));
assertFalse(first.equals(second));
~~~

In a payment API:

~~~java
when(payments.charge(
        "ORD-7", new BigDecimal("10.0")))
        .thenReturn(new PaymentReceipt("PAY-9"));
~~~

differs from the invocation:

~~~java
payments.charge(
        "ORD-7", new BigDecimal("10.00"));
~~~

If the contract mandates scale 2, normalize the amount and stub accurately. If only numeric value matters, use a meaningful matcher:

~~~java
when(payments.charge(
        eq("ORD-7"),
        argThat(amount ->
                amount != null
                && amount.compareTo(
                        new BigDecimal("10.00")) == 0)))
        .thenReturn(new PaymentReceipt("PAY-9"));
~~~

This snippet illustrates another `PaymentGateway` interface, not inside the two main practice files. Do not relax the matcher if scale truly belongs to the contract.

### 6.2. Java `record` and Value Objects

~~~java
record OrderKey(String tenant, String orderId) {}
~~~

Two record instances with identical fields compare equal by components. Yet `new OrderKey("A", "7")` differs from `new OrderKey("B", "7")`. If a wrong tenant is an authorization bug, the mismatch is an important signal.

A hand-written class **not overriding `equals/hashCode`** uses reference identity, causing two seemingly identical objects to mismatch. Consider immutable value objects or `argThat(...)` matchers expressing the exact contract condition.

### 6.3. Arrays, Collections, and Mutable Arguments

For arrays or collections, check whether matchers guard contents and order adequately. `anyList()` can hide the SUT sending the wrong SKU; `argThat(list -> list.contains("BOOK-1"))` only checks presence, not ordering or exact element set.

When testing SUT-constructed data, `ArgumentCaptor` helps inspect arguments post-invocation. However, a captor retains references to mutable objects rather than snapshotting at call time; if the SUT mutates the object afterward, consider immutable DTOs or `doAnswer` saving a snapshot upon invocation.

### 6.4. `null`, `anyString`, `any(Class)`, and `nullable`

In modern Mockito:

- `anyString()` matches **non-null** strings.
- `any(Foo.class)` requires a **non-null** instance of `Foo`.
- `isNull()` matches `null` arguments.
- `nullable(Foo.class)` allows `Foo` or `null` per the API.

Do not write `when(api.lookup(anyString()))` expecting it to match `api.lookup(null)`. If `null` is **forbidden** by the contract, fix SUT validation; do not widen matchers to mask a bug.

### 6.5. Overloads and Primitives

Check the exact resolved signature:

~~~java
void save(int id);
void save(String id);
~~~

Mockito resolves overloaded methods according to Java method resolution. `anyInt()` fits the `int`/wrapper overload; `anyString()` fits `String`. If the test stubs a different overload than the SUT calls, fix the stub to match the right signature. Mixing primitive matchers with `null` values can cause separate unboxing errors, not necessarily `PotentialStubbingProblem`.

## 7. Overly Narrow, Overly Broad, or Incorrectly Mixed Matchers

### 7.1. Overly Narrow Matcher

~~~java
when(prices.priceFor("BOOK-1"))
        .thenReturn(new BigDecimal("50.00"));
~~~

is valid for a `BOOK-1` scenario. Yet if a test expects calls for both `BOOK-1` and `PEN-2`, stubbing only `BOOK-1` is insufficient. Use two exact stubs or a keyed `Answer`.

### 7.2. Overly Broad Matcher

~~~java
when(prices.priceFor(anyString()))
        .thenReturn(new BigDecimal("50.00"));
~~~

can keep a misrouted SKU hidden. Use broad matchers only when that is an **intentional fixture specification**, not merely to silence an exception.

### 7.3. Meaningful Prefix Matcher

~~~java
when(prices.priceFor(argThat(
        sku -> sku != null && sku.startsWith("BOOK-"))))
        .thenReturn(new BigDecimal("50.00"));
~~~

expresses that the mock accepts any SKU starting with `BOOK-`. If the test needs specifically `BOOK-1`, a literal is shorter and clearer.

### 7.4. Never Mix Raw Arguments and Matchers

Right:

~~~java
when(payments.charge(
        eq("ORD-7"), any(BigDecimal.class)))
        .thenReturn(new PaymentReceipt("PAY-9"));
~~~

Wrong:

~~~java
// One raw argument, one matcher.
when(payments.charge(
        "ORD-7", any(BigDecimal.class)))
        .thenReturn(new PaymentReceipt("PAY-9"));
~~~

The wrong version may throw `InvalidUseOfMatchersException` — do not confuse it with `PotentialStubbingProblem`. Once any parameter uses a matcher, every parameter in that invocation must use a matcher, such as `eq("ORD-7")`.

## 8. Distinguishing `PotentialStubbingProblem` from Similar Errors

| Case | Typical symptom | First fix step |
| --- | --- | --- |
| Stub exists for method yet SUT passes different argument in strict detection | `PotentialStubbingProblem` | Compare actual invocation with stub |
| Stub exists yet test branch never calls the method | `UnnecessaryStubbingException` at teardown | Remove unused stub |
| Method unstubbed, mock uses default `Answer` | Default value, SUT exception, or wrong output | Decide whether a stub is needed |
| Called `BOOK-1`, verified `PEN-2` | `WantedButNotInvoked` or other verify error | Fix verification or SUT per contract |
| Mixed raw value with matcher | `InvalidUseOfMatchersException` | Use `eq`/matchers consistently |
| Primitive matcher with `null`/unboxing | NPE or signature error | Pick matcher matching actual type |
| Spy ran real method during stubbing | Real side effect/exception from spy | Use `doReturn` when intentionally stubbing a spy |
| SUT mishandles valid mock response | Assertion failure or SUT exception | Fix business logic, do not change Mockito |

### 8.1. `UnnecessaryStubbingException` in Validation Tests

~~~java
@Test
void rejectsInvalidRequest() {
    when(prices.priceFor("BOOK-1"))
            .thenReturn(new BigDecimal("50.00"));

    assertThrows(
            IllegalArgumentException.class,
            () -> service.quote(" ", 2));
}
~~~

The SUT stops before reaching the dependency, so the stub **goes unused**. When strict stubbing flags it, the fix is to **delete the stub**, not relax matchers. Place stubbing in tests that actually need it instead of a shared `@BeforeEach` across all branches.

### 8.2. `WantedButNotInvoked` After Act

~~~java
when(prices.priceFor("BOOK-1"))
        .thenReturn(new BigDecimal("50.00"));

service.quote("book-1", 2);

verify(prices).priceFor("PEN-2");
~~~

Here the actual call was `BOOK-1` while `verify` expected `PEN-2`. This is a **verification mismatch**, not a wrong stubbed response. The fix must still follow requirements: is the verification wrong or did the SUT produce the wrong argument?

### 8.3. A Completely Missing Stub Does Not Automatically Cause `PotentialStubbingProblem`

If `when(prices.priceFor(...))` is never declared and the service performs a lookup, Mockito may return `null`. Business code may throw `PriceUnavailableException`. Do not call this a strict argument mismatch when **no other stubbing existed as a comparison baseline**.

## 9. Declaring Multiple Stubs for the Same Method: `doReturn` and `willReturn`

Suppose a test needs two SKUs:

~~~java
when(prices.priceFor("BOOK-1"))
        .thenReturn(new BigDecimal("50.00"));

when(prices.priceFor("PEN-2"))
        .thenReturn(new BigDecimal("12.00"));
~~~

The `when(mock.method(...))` expression evaluates the method on the mock during stub declaration. In **some contexts**, once a stub exists for `BOOK-1`, evaluating `PEN-2` to add the second stub can be misinterpreted by strict stubbing heuristics as an unmatched invocation.

Mockito has mechanisms to distinguish most test setup from SUT invocations, so **not every example above will fail**. Yet if you do hit a false positive when declaring multiple stubs, the preferred fix is changing the declaration syntax:

~~~java
doReturn(new BigDecimal("50.00"))
        .when(prices).priceFor("BOOK-1");

doReturn(new BigDecimal("12.00"))
        .when(prices).priceFor("PEN-2");
~~~

Or the BDD variant:

~~~java
willReturn(new BigDecimal("50.00"))
        .given(prices).priceFor("BOOK-1");

willReturn(new BigDecimal("12.00"))
        .given(prices).priceFor("PEN-2");
~~~

Requires static import `org.mockito.BDDMockito.willReturn` for the BDD example. `doReturn(...).when(...)` and `willReturn(...).given(...)` fit when **adding multiple behaviors to the same method**, not as license to ignore contracts.

### 9.1. `given(mock.method()).willReturn` Still Evaluates the Method

~~~java
given(prices.priceFor("PEN-2"))
        .willReturn(new BigDecimal("12.00"));
~~~

uses BDD style yet still evaluates `prices.priceFor("PEN-2")` just like `when(...)`. If the issue is a stubbing-time call, use **`willReturn(...).given(mock).method(...)`**.

### 9.2. Sequential Stubbing Is Not Multiple Arguments

If for the **same SKU**, the first call needs price 50.00 and the second needs 55.00:

~~~java
when(prices.priceFor("BOOK-1"))
        .thenReturn(
                new BigDecimal("50.00"),
                new BigDecimal("55.00"));
~~~

This is sequential stubbing by **call order**, not by SKU. It only makes sense when the domain requires multiple calls, such as refreshing after a change. Do not build chains dependent on internal call ordering when a single stable value suffices.

### 9.3. Do Not Use `reset` to Suppress Heuristics

`Mockito.reset(prices)` wipes stubbings and invocation history, robbing the test of evidence. It is not the right solution for declaring two stubs. Use `doReturn`, clean test structure, or a keyed map fake.

## 10. When the Error Appears, Fix the Stub or Fix the SUT?

With the `"book-1"` vs `"BOOK-1"` discrepancy, there are four interpretations:

**Case A — SUT is right, stub is wrong.** Catalog requires uppercase normalized codes. Stub:

~~~java
when(prices.priceFor("BOOK-1"))
        .thenReturn(new BigDecimal("50.00"));
~~~

**Case B — SUT is wrong, stub is right.** If the catalog is case-sensitive and must receive the raw code, uppercasing in the SUT is a bug. Fix production logic per contract instead of bending tests to legitimize wrong changes.

**Case C — Multiple inputs intended.** Test needs prices for `BOOK-1` and `PEN-2`. Use multiple exact stubs via `doReturn` or an `Answer`/map-backed fake catalog. Do not expect one literal to cover both.

**Case D — Unused stub.** The validation scenario stops before the gateway; remove the stub from setup. No need for `lenient`.

### 10.1. Decision Question

> If I widen the matcher to stop the test from failing, will the test still catch the SUT sending the wrong order ID, tenant, SKU, currency, or amount?

If **no**, the test has lost an important business guard. Before widening matchers, decide whether an exact `verify` or payload assertion is needed.

### 10.2. Do Not Ignore the Error Merely Because the Final Result Looks Right

A service might call the right method with the **wrong argument**, yet an overly broad stub returns the same data so output looks right. A test asserting only the total will pass, while production fetches the wrong SKU.

When an argument is a boundary worth protecting, assert it:

~~~java
verify(prices).priceFor("BOOK-1");
~~~

or use `ArgumentCaptor` if the SUT builds a complex argument. Still, there is no need to verify every helper, logger, mapper, and cache read count if they are not part of the contract.

## 11. End-to-End Example: `PriceQuoteService` Normalizing SKUs

We build a unit test with two collaborators:

- `PriceCatalog`: external port fetching unit price by SKU. A Mockito mock is used to return prices or throw exceptions.
- `QuoteAudit`: port recording successful quotes. A Mockito mock is used to verify the side effect.
- `PriceQuoteService`: the **real SUT**, handling validation, SKU normalization, pricing calculation, and audit recording.

Rules of the example:

1. Reject `null`/blank SKU or non-positive quantity **before** touching dependencies.
2. Normalize using `trim().toUpperCase(Locale.ROOT)`.
3. Call `prices.priceFor(normalizedSku)`.
4. If price is null, throw `PriceUnavailableException` with the normalized code.
5. If price is non-positive, throw `IllegalStateException`.
6. If valid, return an immutable `Quote` with the exact total.
7. Require audit to record `Quote` exactly once on the success path.

~~~mermaid
flowchart TD
    A["quote(rawSku, quantity)"] --> B{"Input valid?"}
    B -- "No" --> X["IllegalArgumentException"]
    B -- "Yes" --> C["trim / uppercase Locale.ROOT"]
    C --> D["PriceCatalog.priceFor(sku)"]
    D --> E{"Mock has matching stub?"}
    E -- "Yes" --> F["Price or exception from stub"]
    E -- "Strict detects mismatch" --> G["PotentialStubbingProblem"]
    E -- "No matching stub" --> H["Default Answer, e.g., null"]
    H --> I["SUT handles missing price"]
    F --> J{"Price valid?"}
    J -- "No" --> I
    J -- "Yes" --> K["Compute Quote"]
    K --> L["QuoteAudit.record"]
    L --> M["Return Quote"]
~~~

The diagram illustrates the execution paths to distinguish; it does not imply every unstubbed call will always throw a strict Mockito exception.

### 11.1. Why Not Mock the SUT?

Wrong target:

~~~java
PriceQuoteService service =
        mock(PriceQuoteService.class);

when(service.quote(" book-1 ", 2))
        .thenReturn(expected);
~~~

That test only proves Mockito returns the `expected` object, running neither normalization nor business logic. Better:

~~~java
PriceQuoteService service =
        new PriceQuoteService(prices, audit);
~~~

with `prices` and `audit` as mocks; both are dependencies capable of I/O in production.

## 12. Java 17 Production Code

Create `src/main/java/com/example/pricing/PriceQuoteService.java`:

~~~java
package com.example.pricing;

import java.math.BigDecimal;
import java.util.Locale;
import java.util.Objects;

public final class PriceQuoteService {
    private final PriceCatalog prices;
    private final QuoteAudit audit;

    public PriceQuoteService(
            PriceCatalog prices,
            QuoteAudit audit) {
        this.prices = Objects.requireNonNull(prices);
        this.audit = Objects.requireNonNull(audit);
    }

    public Quote quote(String rawSku, int quantity) {
        if (rawSku == null || rawSku.isBlank()
                || quantity <= 0) {
            throw new IllegalArgumentException(
                    "Invalid quote request");
        }

        String sku =
                rawSku.trim().toUpperCase(Locale.ROOT);

        BigDecimal unitPrice = prices.priceFor(sku);

        if (unitPrice == null) {
            throw new PriceUnavailableException(
                    "No price for " + sku);
        }

        if (unitPrice.signum() <= 0) {
            throw new IllegalStateException(
                    "Unit price must be positive");
        }

        BigDecimal total = unitPrice.multiply(
                BigDecimal.valueOf(quantity));

        Quote quote = new Quote(
                sku, quantity, unitPrice, total);

        audit.record(quote);
        return quote;
    }
}

record Quote(
        String sku,
        int quantity,
        BigDecimal unitPrice,
        BigDecimal total) {}

interface PriceCatalog {
    BigDecimal priceFor(String sku);
}

interface QuoteAudit {
    void record(Quote quote);
}

final class PriceUnavailableException
        extends RuntimeException {
    PriceUnavailableException(String message) {
        super(message);
    }
}
~~~

The public class and package-private interface/record/exception declarations can live in a single Java 17 file as shown. In larger projects, they can be split into separate files per package structure.

### 12.1. Where Parameter Discrepancy Originates

~~~java
String sku =
        rawSku.trim().toUpperCase(Locale.ROOT);

BigDecimal unitPrice = prices.priceFor(sku);
~~~

If a test stubs `"book-1"` and runs the SUT with `" book-1 "`, inspect **the exact line building the `sku` value**.

### 12.2. Validation and Dependency Ordering

The SUT rejects invalid input before calling the catalog. Therefore, a validation test needs no stubbing and can assert:

~~~java
verifyNoInteractions(prices, audit);
~~~

If stubs are always declared in `@BeforeEach`, validation tests will have unused stubbing; keeping strict stubbing enabled exposes this fixture flaw.

### 12.3. Returning `null` and Stub Mismatch Are Two Separate Stories

If `prices.priceFor` actually returns `null` (via stubbing `null` or default answer), the SUT throws `PriceUnavailableException`. If Mockito reports `PotentialStubbingProblem` at the invocation, SUT execution may **not have reached the null check branch**.

Do not write `assertThrows(PriceUnavailableException.class)` for a test stubbed with a different argument and then blame the SUT when `PotentialStubbingProblem` appears. Fix Arrange to express the intended test scenario.

## 13. Gradle, JUnit Jupiter, and Mockito 5

Example `build.gradle` (Groovy DSL) using Java 17:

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

These versions are **pinned illustrative examples only**, not claims of being the latest releases. If the project uses a Spring Boot BOM or centralized dependency management, select a project-verified combination.

Structure:

~~~text
src/
├── main/java/com/example/pricing/
│   └── PriceQuoteService.java
└── test/java/com/example/pricing/
    └── PriceQuoteServiceTest.java
~~~

Run just this test class:

~~~powershell
# Windows PowerShell
.\gradlew.bat test --tests "com.example.pricing.PriceQuoteServiceTest"
~~~

~~~bash
# Linux/macOS
./gradlew test --tests 'com.example.pricing.PriceQuoteServiceTest'
~~~

These tests only run mocks and real Java logic inside the same JVM, without opening databases or connecting to external catalogs.

## 14. JUnit 5 Test Suite: Strict Stubbing Yet Still Green

Create `src/test/java/com/example/pricing/PriceQuoteServiceTest.java`:

~~~java
package com.example.pricing;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.mockito.junit.jupiter.MockitoSettings;
import org.mockito.quality.Strictness;

@ExtendWith(MockitoExtension.class)
@MockitoSettings(strictness = Strictness.STRICT_STUBS)
class PriceQuoteServiceTest {
    @Mock PriceCatalog prices;
    @Mock QuoteAudit audit;

    private PriceQuoteService service;

    @BeforeEach
    void setUp() {
        service = new PriceQuoteService(prices, audit);
    }

    @Test
    void normalizedSkuMatchesExactStub() {
        when(prices.priceFor("BOOK-1"))
                .thenReturn(new BigDecimal("50.00"));

        Quote result = service.quote(" book-1 ", 2);

        Quote expected = new Quote(
                "BOOK-1",
                2,
                new BigDecimal("50.00"),
                new BigDecimal("100.00"));

        assertEquals(expected, result);
        verify(prices).priceFor("BOOK-1");
        verify(audit).record(expected);
    }

    @Test
    void twoDifferentArgumentsUseTwoDoReturnStubs() {
        doReturn(new BigDecimal("50.00"))
                .when(prices).priceFor("BOOK-1");

        doReturn(new BigDecimal("12.00"))
                .when(prices).priceFor("PEN-2");

        Quote book = service.quote(" book-1 ", 2);
        Quote pen = service.quote("pen-2", 3);

        assertEquals(
                new BigDecimal("100.00"),
                book.total());

        assertEquals(
                new BigDecimal("36.00"),
                pen.total());

        verify(prices).priceFor("BOOK-1");
        verify(prices).priceFor("PEN-2");
        verify(audit).record(book);
        verify(audit).record(pen);
    }

    @Test
    void exactThrowingStubPropagatesDependencyError() {
        PriceUnavailableException failure =
                new PriceUnavailableException("Catalog offline");

        when(prices.priceFor("BOOK-1"))
                .thenThrow(failure);

        PriceUnavailableException observed = assertThrows(
                PriceUnavailableException.class,
                () -> service.quote("book-1", 2));

        assertSame(failure, observed);
        verify(prices).priceFor("BOOK-1");
        verifyNoInteractions(audit);
    }

    @Test
    void matchingNullStubActivatesNoPriceBranch() {
        when(prices.priceFor("MISSING"))
                .thenReturn(null);

        PriceUnavailableException error = assertThrows(
                PriceUnavailableException.class,
                () -> service.quote("missing", 1));

        assertEquals("No price for MISSING",
                error.getMessage());

        verify(prices).priceFor("MISSING");
        verifyNoInteractions(audit);
    }

    @Test
    void noStubUsesDefaultAnswerNotArgumentMismatch() {
        // No other stubbing exists for priceFor.
        PriceUnavailableException error = assertThrows(
                PriceUnavailableException.class,
                () -> service.quote("book-1", 1));

        assertEquals("No price for BOOK-1",
                error.getMessage());

        verify(prices).priceFor("BOOK-1");
        verifyNoInteractions(audit);
    }

    @Test
    void nonPositivePriceIsRejectedAfterMatchingStub() {
        when(prices.priceFor("BOOK-1"))
                .thenReturn(BigDecimal.ZERO);

        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> service.quote("book-1", 2));

        assertEquals("Unit price must be positive",
                error.getMessage());

        verify(prices).priceFor("BOOK-1");
        verifyNoInteractions(audit);
    }

    @Test
    void invalidInputStopsBeforeDependencies() {
        assertThrows(
                IllegalArgumentException.class,
                () -> service.quote(" ", 2));

        assertThrows(
                IllegalArgumentException.class,
                () -> service.quote(null, 2));

        assertThrows(
                IllegalArgumentException.class,
                () -> service.quote("BOOK-1", 0));

        verifyNoInteractions(prices, audit);
    }

    @Test
    void captorShowsWhatSutActuallySent() {
        when(prices.priceFor("BOOK-1"))
                .thenReturn(new BigDecimal("50.00"));

        Quote result = service.quote(" book-1 ", 2);

        ArgumentCaptor<String> skuCaptor =
                ArgumentCaptor.forClass(String.class);

        verify(prices).priceFor(skuCaptor.capture());

        assertEquals("BOOK-1", skuCaptor.getValue());
        assertEquals(
                new BigDecimal("100.00"),
                result.total());

        verify(audit).record(result);
    }

    @Test
    void dynamicAnswerCanHandleMultipleKnownSkus() {
        when(prices.priceFor(anyString()))
                .thenAnswer(invocation -> {
                    String sku =
                            invocation.getArgument(0, String.class);

                    return switch (sku) {
                        case "BOOK-1" -> new BigDecimal("50.00");
                        case "PEN-2" -> new BigDecimal("12.00");
                        default -> throw new IllegalArgumentException(
                                "Unexpected SKU in fixture");
                    };
                });

        Quote book = service.quote("book-1", 2);
        Quote pen = service.quote("pen-2", 3);

        assertEquals(
                new BigDecimal("100.00"),
                book.total());
        assertEquals(
                new BigDecimal("36.00"),
                pen.total());

        verify(prices).priceFor("BOOK-1");
        verify(prices).priceFor("PEN-2");
    }
}
~~~

**All nine tests are designed to run green** when the SUT code and stubs align. An intentionally failing test will be shown separately in the next section to avoid placing a test meant to fail into the normal passing suite.

### 14.1. The First Test Is the Proper Fix, Not a Workaround

`normalizedSkuMatchesExactStub` specifies concrete expectations for the uppercase SKU, total, and audit record. It does not just make `PotentialStubbingProblem` disappear; it **protects the normalization contract**.

### 14.2. The Two-SKU Test Uses `doReturn`

Both stubbings use `doReturn(...).when(...)`. They are consumed by two distinct business calls, so neither triggers unused stubbing. This style lowers the chance of heuristic collisions when declaring multiple arguments for the same method.

### 14.3. The No-Stub Test Illustrates Default `Answer`

`noStubUsesDefaultAnswerNotArgumentMismatch` configures zero stubs on `PriceCatalog`. For a method returning `BigDecimal`, the default answer returns `null`; the SUT throws `PriceUnavailableException`.

This test highlights the difference between **having no stub** and **having a stub with a different argument caught by strict mismatch detection**.

### 14.4. The Validation Test Uses No Shared Stub

`invalidInputStopsBeforeDependencies` sends three invalid inputs and asserts no mocks were touched. If a shared `when(prices.priceFor(...))` sat in `@BeforeEach`, this test could fail strictness for unused stubs. Setup only constructs the SUT; each test declares its own stubs when needed.

### 14.5. A Captor Is a Microscope to Inspect Arguments

`ArgumentCaptor<String>` reveals that `PriceQuoteService` sent `"BOOK-1"`. It is handy when an argument is assembled through several steps. Yet `ArgumentCaptor` **is not a fix for a wrong stub**; it only supplies evidence, after which you adjust the SUT or the stub.

### 14.6. A Map/Switch `Answer` Does Not Replace Assertions

`dynamicAnswerCanHandleMultipleKnownSkus` uses `anyString()` to match any non-null SKU and then `switch`es on the key, throwing on any SKU outside the fixture. This simulates a dynamic catalog, **not a wildcard blindly returning the same price**.

When a test only needs two literals, two exact stubs can be simpler. When many lookups follow a consistent rule, a small `Map<String, BigDecimal>` fake can be cleaner than many consecutive `when` calls.

## 15. Intentionally Red Test for Practicing Diagnosis

The snippet below **does not belong to the nine green tests**. While practicing, you can temporarily add an intentionally broken test to `PriceQuoteServiceTest`:

~~~java
@Test
void demonstrationOfWrongStubArgument() {
    // Deliberately wrong: SUT will pass "BOOK-1".
    when(prices.priceFor("book-1"))
            .thenReturn(new BigDecimal("50.00"));

    service.quote(" book-1 ", 2);
}
~~~

With `MockitoExtension` and `STRICT_STUBS` in a matching setup, Mockito can throw `PotentialStubbingProblem` on the `prices.priceFor("BOOK-1")` call because the stubbing holds `"book-1"`.

**Practice fix:** change only the stubbing to `"BOOK-1"`, then add the `Quote` assertion and argument verification just like the first test in section 14.

### 15.1. If the Observed Exception Differs from Prediction

Because strict mismatch detection relies on heuristics, not every setup or version takes the exact same failure path. If you get `PriceUnavailableException` from the default answer followed by `UnnecessaryStubbingException` at teardown:

- Check the Mockito version and active `MockitoExtension`/strictness.
- Confirm the real SUT was invoked with a different argument than the stub.
- Read the stack trace and actual invocation.
- **Still fix the wrong stub per contract**; do not alter tests just to force a specific diagnostic exception.

Never turn an "intentionally broken" test into a permanent test relying on Mockito's internal heuristics. Official tests should protect **business behavior**, not internal framework message formats/types.

### 15.2. Why Not Use `assertThrows(PotentialStubbingProblem.class)` to Test Business Rules?

A test like:

~~~java
assertThrows(
        PotentialStubbingProblem.class,
        () -> service.quote(" book-1 ", 2));
~~~

only checks that **the stub setup is currently invalid under one strict mechanism**. It does not verify correct quoting. Once the stub mistake is fixed, that test turns red even though the software is **better**. Keep this case as a temporary diagnostic experiment, never a regression test for quoting logic.

## 16. `lenient()`: A Controlled Exception, Not the Default Fix

Mockito provides an API to mark **a single stubbing** as lenient:

~~~java
lenient()
    .when(prices.priceFor("LEGACY"))
    .thenReturn(new BigDecimal("10.00"));
~~~

A lenient stub is exempt from certain strict stubbing checks such as **unused stubbing** and **argument mismatches involving that stub**. It helps in rare optional fixtures, yet does not fix wrong data.

### 16.1. `lenient` Does Not Make a Wrong Argument Match

~~~java
lenient()
    .when(prices.priceFor("book-1"))
    .thenReturn(new BigDecimal("50.00"));

Quote result = service.quote(" book-1 ", 2);
~~~

If the SUT sends `"BOOK-1"`, the literal in the stub is still `"book-1"`. Mockito may stop reporting strict mismatches for that lenient stub, **yet the real call still will not receive 50.00 from that stub**. The mock uses its default answer, and the SUT throws `PriceUnavailableException`.

**Right fix** when normalization is the contract: stub `"BOOK-1"`. Do not enable `lenient` just to make a diagnostic exception disappear.

### 16.2. When Can a `lenient` Stub Be Acceptable?

A shared fixture across multiple branches genuinely needs an optional stubbing that cannot be cleanly extracted during a short migration window. When doing so:

- Mark **just that single stub**, rather than switching the whole class to `LENIENT`.
- Document the reason and usage boundary.
- Still assert outcomes/exceptions and key side effects.
- Prefer later moving the stub into individual tests or replacing it with a clear fake.

A test can pass with `lenient()` while still failing to check actual input data. Re-verify the test's goal before accepting it.

### 16.3. Do Not Enable `LENIENT` Class-Wide for One Stub

~~~java
@MockitoSettings(strictness = Strictness.LENIENT)
~~~

can mask both unused stubbings and mismatched invocations that are genuine bugs. Keep `STRICT_STUBS` as default, relaxing only at confirmed locations.

## 17. When Many SKUs Inflate Fixtures: Consider a Hand-Written Fake

Two SKUs can be stubbed cleanly with `doReturn`. Yet for an entire price table with many keys and simple lookup rules, a hand-written fake can be far more readable than dozens of `when` lines:

~~~java
final class InMemoryPriceCatalog implements PriceCatalog {
    private final Map<String, BigDecimal> values;

    InMemoryPriceCatalog(Map<String, BigDecimal> values) {
        this.values = Map.copyOf(values);
    }

    @Override
    public BigDecimal priceFor(String sku) {
        return values.get(sku);
    }
}
~~~

Used in a standalone test:

~~~java
PriceCatalog catalog = new InMemoryPriceCatalog(
        Map.of(
                "BOOK-1", new BigDecimal("50.00"),
                "PEN-2", new BigDecimal("12.00")));

QuoteAudit audit = mock(QuoteAudit.class);
PriceQuoteService service =
        new PriceQuoteService(catalog, audit);

Quote result = service.quote("pen-2", 3);

assertEquals(new BigDecimal("36.00"),
        result.total());

verify(audit).record(result);
~~~

This is a supplementary example; when copying, include imports for `java.util.Map`, `java.math.BigDecimal`, Mockito, and JUnit. Do not add the fake to the two main example files in sections 12–14.

**Advantage:** a fake preserves natural key-lookup behavior without needing `STRICT_STUBS` to diagnose separate catalog stub lines. However, the fake must still reflect **the exact contract**: if the SUT is responsible for normalizing, the fake must not uppercase inputs on the SUT's behalf or it could mask a bug.

### 17.1. Fakes Do Not Replace Integration Tests

An in-JVM `Map` does not prove HTTP adapters, SQL queries, serialization, or production caches work properly. Unit tests with fakes test **SUT logic**, while contract/integration tests verify real adapters.

### 17.2. Fixtures and Fake Lifecycles

If a fake holds mutable state, construct a new instance per test and avoid static singletons. `Map.copyOf` works well for read-only catalogs; writable fake repositories/inventory stores require stricter state management.

## 18. Spies and Failures from Running Real Methods During Stubbing

A similar error in **failure timing** yet different cause:

~~~java
List<String> real = new ArrayList<>();
List<String> spyList = spy(real);

// Real method may execute during stubbing.
when(spyList.get(0)).thenReturn("A");
~~~

Since the list is empty, `get(0)` can throw `IndexOutOfBoundsException` right inside Arrange. This is not `PotentialStubbingProblem`: the issue is **the spy calling real logic during setup**.

Way to avoid running the real method when stubbing a spy:

~~~java
doReturn("A").when(spyList).get(0);
~~~

Still, the spy executes other unstubbed real methods. Spying a database/HTTP client can accidentally trigger real I/O, so for external dependencies, prefer mocking an injected **port**.

### 18.1. Two Different Reasons to Use `doReturn`

- Spy: avoid running the real method when declaring the stub.
- Multiple stubs on the same method: avoid **stubbing-time invocation** issues that strict heuristics might misinterpret.

Both use `doReturn`, yet for **different reasons**. For a normal mock with a single stub, `when(...).thenReturn(...)` is usually simpler, clearer, and keeps compile-time type checking.

## 19. `MockitoExtension`, `@BeforeEach`, and Redundant Fixtures

A test class prone to issues:

~~~java
@ExtendWith(MockitoExtension.class)
class PriceQuoteTest {
    @Mock PriceCatalog prices;
    @Mock QuoteAudit audit;
    PriceQuoteService service;

    @BeforeEach
    void setUp() {
        service = new PriceQuoteService(prices, audit);
        when(prices.priceFor("BOOK-1"))
                .thenReturn(new BigDecimal("50.00"));
    }
}
~~~

Every test receives the `BOOK-1` stub, including invalid-input tests, `PEN-2` tests, or cases that never query the catalog. This causes:

- `UnnecessaryStubbingException` when the stub goes unused.
- Argument mismatches on other branches flagged by strict mode.
- Harder-to-read tests because shared setup obscures each test's specific scenario.

Better organization:

~~~java
@BeforeEach
void setUp() {
    service = new PriceQuoteService(prices, audit);
}

@Test
void knownBookIsQuoted() {
    when(prices.priceFor("BOOK-1"))
            .thenReturn(new BigDecimal("50.00"));

    Quote quote = service.quote("book-1", 2);

    assertEquals(
            new BigDecimal("100.00"),
            quote.total());
}
~~~

### 19.1. Confirming the Exact Mock Instance

If a test stubs `mockA` while the SUT was injected with `mockB`, A's stubbing is never used. The SUT receives B's default values, causing a different failure. Explicit constructor injection makes matching instances far clearer than implicit injection mechanisms when debugging.

### 19.2. Do Not Reset to Fix Shared State

`Mockito.reset(mock)` clears stubbing and invocation history on the mock, yet does not reset custom `Map`, `AtomicInteger`, or stateful `Answer` instances you created. Creating fresh mocks/fakes/Answers per test is simpler and safer.

### 19.3. Watch Out for Parallel Fixtures

JUnit Jupiter creates a separate test instance per method by default, yet mutable static state, `@TestInstance(PER_CLASS)`, or shared extension fixtures can still cause cross-test contamination. In particular, re-stubbing a mock while a worker thread is using it makes tests nondeterministic.

## 20. Callbacks and Multithreading: Distinguishing Mismatches from Incomplete Work

In async applications, the SUT may call the catalog on a worker thread. A test verifying too early:

~~~java
service.startQuote("book-1");
verify(prices).priceFor("BOOK-1");
~~~

may fail because the worker was not scheduled yet, not because the SUT built the wrong SKU.

If the SUT exposes `CompletableFuture<Quote>`:

~~~java
CompletableFuture<Quote> future =
        service.quoteAsync("book-1", 2);

Quote result = future.get(1, TimeUnit.SECONDS);

assertEquals(expected, result);
verify(prices).priceFor("BOOK-1");
~~~

`quoteAsync` is a **hypothetical API used to explain synchronization**, not part of the synchronous `PriceQuoteService` in section 12. In real projects, use futures, callback latches, or test executors provided by the real API.

**Do not use `Thread.sleep` to fix verify errors.** Await a bounded completion signal before checking interactions. `STRICT_STUBS` does not resolve races or make mutable structures thread-safe.

## 21. Nine-Step Debugging Workflow for `PotentialStubbingProblem`

1. **Confirm the exception type.** Is it truly `PotentialStubbingProblem`, or `UnnecessaryStubbingException`, `InvalidUseOfMatchersException`, or an SUT exception?
2. **Locate the actual invocation.** Which method was called and with what argument? Which source line passed the parameter?
3. **Locate the stub candidate.** Which `when`/`doReturn` configured the same method and with what argument?
4. **Trace transformations.** Is there `trim`, uppercase, parsing, value objects, `BigDecimal` scale, or tenant mapping?
5. **Check the contract.** Is the test stubbing wrong or is the SUT generating the wrong business argument?
6. **Check which phase failed.** Did it fail right when calling `when(mock.method(B))` while adding stub B? If so, consider `doReturn`/`willReturn`.
7. **Keep maximum strictness.** Do not enable `LENIENT` class-wide; consider a single stub only for a confirmed reason.
8. **Assert and verify after fixing.** Are outputs right, exceptions right, gateway inputs right, and forbidden side effects absent?
9. **Re-run related tests.** Check shared fixtures, strict teardown, IDE/CI differences, and async threads.

~~~mermaid
flowchart TD
    A["Test is red"] --> B{"Error type?"}
    B -- "PotentialStubbingProblem" --> C["Compare actual invocation vs stub"]
    B -- "UnnecessaryStubbingException" --> D["Remove unused stub"]
    B -- "InvalidUseOfMatchersException" --> E["Fix consistent matchers"]
    B -- "WantedButNotInvoked" --> F["Check verify or SUT branch"]
    B -- "Exception in SUT" --> G["Check default response and business logic"]
    C --> H{"Per contract, which side is wrong?"}
    H -- "Stub" --> I["Fix stubbing"]
    H -- "SUT" --> J["Fix argument-building logic"]
    I --> K["Assert outcome + verify"]
    J --> K
    D --> K
    E --> K
    F --> K
    G --> K
~~~

## 22. Symptom and Resolution Reference Table

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Stubbed `"book-1"`, actual `"BOOK-1"` | SUT normalizes input | Stub canonical code per contract |
| Stubbed amount `10.0`, actual `10.00` | `BigDecimal.equals` checks scale | Use canonical representation or numeric matcher per requirements |
| `anyString` fails to match `null` | Matcher rejects `null` | `isNull`/`nullable` if `null` is valid, otherwise fix validation |
| Stubbed `BOOK-1` yet test runs `PEN-2` | Fixture mismatches scenario | Stub `PEN-2` or split test |
| Error declaring stub B after A | Stubbing-time invocation misinterpreted | Try `doReturn`/`willReturn` |
| Validation test unused stub | Shared setup too broad | Move stub to the test that uses it |
| Verification finds no matching call | Branch skipped or test expects wrong thing | Inspect actual invocations, check contract |
| Unstubbed mock returns `null` | Default `Answer` | Stub right path or assert missing-data branch |
| Broad matcher passes falsely | ID/SKU not protected | Use literal, `eq`, or captor |
| Mockito reports matcher misuse | Mixed matcher with raw value | Use matchers for all arguments in that invocation |
| Spy calls DB in setup | `when(spy.method())` runs real code | Use `doReturn` or extract adapter |
| Failure after `Mockito.reset` | Lost previous stubbings | Drop reset, use isolated fixtures |
| Passes alone, fails in suite | Shared state/counter/fake | Fresh test doubles per test |
| Fails only on CI | Different locale/timezone/async timing | `Locale.ROOT`, `Clock`, completion signals |
| Stubbed mock A, SUT uses mock B | Wrong wiring | Explicit constructor injection |
| Mocked the SUT itself | Real logic skipped | Mock dependencies, keep SUT real |
| Enabled `LENIENT` class-wide | Symptoms hidden | Restore strict, fix individual tests |
| SUT behavior changed after refactor | New contract or bug | Compare requirements, do not tweak stubs blindly |

### 22.1. When Is `MockingDetails` Needed?

Mockito offers `Mockito.mockingDetails(prices).getInvocations()` to inspect invocations after Act. You can use it temporarily to see what the SUT actually called. `printInvocations()` outputs a debug string containing arguments, formatting, and source locations; avoid leaking secrets/PII into CI logs and never assert verbatim output.

### 22.2. A Mismatch Can Signal a Real Bug

If payment is stubbed for `orderId = "ORD-7"` yet the SUT sends `"ORD-8"`, changing the stub to `ORD-8` just to make the test green could legitimize charging the wrong order. Inspect the order ID mapping before deciding which side to fix.

## 23. Anti-Patterns to Avoid

**Anti-pattern A — Disabling strictness suite-wide.** One specific failure is no reason to turn on `Strictness.LENIENT` everywhere.

**Anti-pattern B — Switching all stubs to `any()`.** That can hide broken normalization, tenant IDs, order IDs, or amounts.

**Anti-pattern C — Changing production code to satisfy an old fixture.** The contract is the source of truth, not a stale literal in an existing `when`.

**Anti-pattern D — Adding `verifyNoMoreInteractions` unconditionally.** It locks tests to individual method calls and makes them brittle on refactoring.

**Anti-pattern E — Using `reset` to erase evidence.** `reset` wipes stubs/call history without addressing the underlying error.

**Anti-pattern F — Dropping all stubs and trusting default values.** Losing a strict exception does not mean the dependency response is valid.

**Anti-pattern G — Using `assertThrows(PotentialStubbingProblem.class)` as a long-term business test.** Once the fixture is fixed, that test turns red even though the software improved.

**Anti-pattern H — Blaming Mockito for every failure.** `BigDecimal.equals`, locales, mutable data, and async execution are Java semantics or domain contracts that Mockito merely surfaces.

## 24. Practice Exercises

### Exercise 1 — Reading Stack Traces

Given actual invocation `priceFor("BOOK-1")` and stubbing `priceFor("book-1")`. Point to the SUT and test source sites and explain possible causes.

### Exercise 2 — Fixing Normalization Properly

Add a test deliberately stubbing lowercase and calling `service.quote(" book-1 ", 2)`. Switch the stub to uppercase, assert total `100.00`, and verify the catalog receives the right SKU.

### Exercise 3 — Wrong Stub or Wrong SUT?

Suppose the real catalog is case-sensitive and the contract requires sending the raw SKU. Should the SUT or the stub be fixed? Write a test defending your reasoning.

### Exercise 4 — `UnnecessaryStubbingException`

Place a stub inside `@BeforeEach` and write a null-input test that never calls the catalog. Observe strict teardown and move the stub into the test that truly needs it.

### Exercise 5 — Missing Stub

Remove all stubs on `PriceCatalog`, call `quote("book-1", 1)`, and identify the default response and SUT exception. Why is this not necessarily `PotentialStubbingProblem`?

### Exercise 6 — Two SKUs, Two `doReturn`s

Define `BOOK-1 = 50.00` and `PEN-2 = 12.00` using `doReturn(...).when(...)`. Invoke both and verify totals.

### Exercise 7 — BDD `willReturn`

Convert both stubbings to `willReturn(...).given(mock).method(...)`. Compare with `given(mock.method(...)).willReturn(...)` during stubbing.

### Exercise 8 — `BigDecimal` Scale

Compare `new BigDecimal("10.0")` and `new BigDecimal("10.00")` with `equals` and `compareTo`, then pick a matcher matching a payment contract.

### Exercise 9 — Null Matchers

Write a test for a port allowing `null` arguments. Try `anyString()`, `isNull()`, and `nullable(String.class)`. When must the SUT reject `null` before calling the dependency?

### Exercise 10 — Mixed Matchers

Intentionally write `charge("ORD-7", any(BigDecimal.class))`, observe `InvalidUseOfMatchersException`, then fix to `charge(eq("ORD-7"), any(BigDecimal.class))`.

### Exercise 11 — Spy Calling Real Code

Spy an empty `ArrayList`. Try `when(spy.get(0)).thenReturn("A")`, then fix with `doReturn`; explain why you should not spy a network client.

### Exercise 12 — Captor Reading Actual Arguments

Use `ArgumentCaptor<String>` on `prices.priceFor` and assert the normalized SKU. Contrast with literal verification.

### Exercise 13 — Broad Matcher Hiding a Bug

Use `anyString()` returning a single price. Deliberately drop uppercasing in the SUT; analyze which tests still pass falsely and add proper verification.

### Exercise 14 — Shared Fixtures and `lenient`

In a test class with five scenarios where only two need `BOOK-1`, compare shared `lenient` setup, per-test stubbing, and a fake catalog.

### Exercise 15 — Value Object Containing Tenant

Create record `OrderKey(tenant, orderId)`; stub tenant A while the SUT passes tenant B. Explain why switching to `any()` can defeat security checks.

### Exercise 16 — Async Diagnosis

With an SUT calling a mock on a worker thread, replace `Thread.sleep` with a future/latch and verify after completion. Distinguish synchronization failures from mismatches.

### Exercise 17 — Three Different Exceptions

Design three tests deliberately producing `PotentialStubbingProblem`, `UnnecessaryStubbingException`, and `InvalidUseOfMatchersException` in three separate scenarios. Read each cause and fix each test without enabling `LENIENT` class-wide.

### Exercise 18 — Mutation Testing

After fixing the normalization test, deliberately remove `toUpperCase(Locale.ROOT)` from the SUT. Which test must turn red, and what business rule does that protect?

## 25. End-of-Lesson Checklist

- [ ] Understand `PotentialStubbingProblem` involves mismatches under strict stubbing.
- [ ] Distinguish stubbing, invocation, and verification.
- [ ] Read actual invocations and stub candidates in stack traces.
- [ ] Know strict mismatch detection uses heuristics; not every unstubbed call throws the same error.
- [ ] Distinguish `UnnecessaryStubbingException` and `WantedButNotInvoked`.
- [ ] Know how to fix `InvalidUseOfMatchersException` with consistent matchers.
- [ ] Spot differences after trim/uppercase and locale impacts.
- [ ] Understand `BigDecimal.equals` checks scale.
- [ ] Understand record/value-object equality and mutable parameters.
- [ ] Know `anyString`/`any(Class)` do not match `null`.
- [ ] Know when to use `isNull` and `nullable`.
- [ ] Avoid relaxing matchers to hide key values like tenant/order IDs.
- [ ] Use `doReturn` or `willReturn` when declaring multiple stubs on the same method collides.
- [ ] Distinguish sequential call-order stubbing from argument-based stubbing.
- [ ] Know `lenient()` does not make a wrong literal match.
- [ ] Do not enable `LENIENT` class-wide as a default fix.
- [ ] Do not use `reset` to mask broken fixtures.
- [ ] Know spies can execute real methods during stubbing.
- [ ] Stub locally in the test needing it instead of overly broad shared setup.
- [ ] Always run the real SUT, mocking only appropriate dependencies.
- [ ] Combine outcome, exception, and key side-effect assertions.
- [ ] Know how to use `ArgumentCaptor` to observe SUT-built arguments.
- [ ] For async code, await completion before verifying.
- [ ] Consider small map-backed fakes instead of numerous isolated stubs.
- [ ] Do not use tests expecting `PotentialStubbingProblem` as business regression tests.
- [ ] Re-run the test class and check isolation after fixing.
- [ ] Tests must pass on valid refactors and fail when wrong business data is sent.

## 26. Summary

`PotentialStubbingProblem` is a **diagnostic signal from Mockito strict stubbing**: a discrepancy may exist between **declared mock behavior** and **the arguments the SUT actually passes to the dependency**.

When hitting the error:

1. Read the exact exception and stack trace.
2. Compare actual invocation against declared stubs.
3. Trace where the argument is created and verify against the business contract.
4. Fix the stub or the SUT at the true root cause.
5. If caused by declaring multiple stubs on the same method, consider `doReturn`/`willReturn`.
6. Use `lenient()` only for documented exceptions, never relaxing the entire suite.
7. Keep outcome/exception assertions and verify important interactions.
8. Re-run related tests and verify no redundant fixtures or state bleed remain.

**Key takeaway:** the goal is not erasing every warning by making mocks permissive, but **letting tests describe dependency contracts accurately and catch bad data at boundaries**. Strict stubbing, lean fixtures, real SUTs, and just-enough verification make Java/Mockito testing clear, stable, and resilient across refactorings.
