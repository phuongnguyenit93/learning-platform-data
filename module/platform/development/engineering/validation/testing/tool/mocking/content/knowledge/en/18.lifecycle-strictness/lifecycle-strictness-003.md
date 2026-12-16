# Distinguishing `STRICT_STUBS`, `WARN`, and `LENIENT` Modes

## Learning objectives

When using Mockito to isolate dependencies in Java unit tests, we often focus on `when(...).thenReturn(...)`, argument matchers, and `verify(...)`. However, an **unused** stub, or a call receiving **arguments different from those stubbed**, can be a sign of a mistaken test or production code taking the wrong branch. Mockito has a **strictness** mechanism to help catch these situations.

In the **Lifecycle and Strictness** chapter of the module on practicing test doubles and Mockito, you will learn how to:

- Distinguish the behavior of `Strictness.STRICT_STUBS`, `Strictness.WARN`, and `Strictness.LENIENT`.
- Understand the meaning of `UnnecessaryStubbingException`, `PotentialStubbingProblem`, and `MockitoHint` warnings.
- Distinguish **stubbing** from **verification**: strictness does not by itself prove the SUT is business-correct.
- Configure strictness for JUnit 5 tests via `MockitoExtension` and `@MockitoSettings`.
- Use `lenient()` only for **a single stub with a legitimate reason**, rather than disabling checks across the entire test suite.
- Manage mock lifecycles so tests stay independent, maintainable, and resilient to refactoring.

## 1. What does "strictness" apply to?

Consider a catalog mock in a test:

```java
PriceCatalog catalog = org.mockito.Mockito.mock(PriceCatalog.class);

// Stubbing: describes a hypothetical response.
when(catalog.unitPriceCents("SKU-7")).thenReturn(2_500L);
```

The statement above only defines the result **if** the mock receives the call `unitPriceCents("SKU-7")`. It does not force the SUT to call the catalog. If the SUT does not call that method, or calls `"SKU-8"` instead of `"SKU-7"`, the stub may go unused.

Two questions tied to strictness:

1. **Unused stubs:** the test configures a response, yet no invocation uses it. The test may have excess setup, or the SUT may have skipped an important step.
2. **Mismatched arguments:** the test stubs a method with argument A, yet the executed code calls the same method with B. The test author may have entered the wrong data, or the SUT passed the wrong parameter.

Mockito cannot understand the full business requirements of an application. It uses technical signals to **surface errors earlier**. Therefore, strictness should be treated as a test-quality aid, not the sole criterion for deciding whether a test is correct.

## 2. Quick comparison of the three modes

In Mockito, `Strictness` is an enum in package `org.mockito.quality.Strictness`.

| Behavior | `STRICT_STUBS` | `WARN` | `LENIENT` |
|---|---|---|---|
| Stub declared but unused | Typically reports **`UnnecessaryStubbingException`** when the test lifecycle ends | Emits **hints/warnings** via `MockitoHint` when integrated appropriately | Does not fail due to unused-stubbing checks |
| Signs of calling stub with different arguments | Can **fail early** with `PotentialStubbingProblem` when detection conditions match | Emits hints/warnings rather than failing via strictness | Does not check strict-stubbing mismatch errors |
| Interaction with `verifyNoMoreInteractions(...)` | Stub-matched calls are **automatically considered verified** for this purpose | No such auto-verification convenience | No such auto-verification convenience |
| Feedback level | Fails the test when violations are detected | Warns, usually without failing the test | Hardly intervenes |
| When to use? | **Recommended default** for ordinary unit tests | Transitional phases or when observing warnings | Intentional exceptions, with the smallest scope |

**Point to distinguish:** `WARN` does not mean "run `STRICT_STUBS` but turn exceptions into a log in every case". Warnings depend on how the framework/plugin integrates the Mockito lifecycle and the specific situation. `LENIENT` does not permit invalid Mockito syntax: for instance, mixing matchers with literals can still be caught.

### Version landscape

Projects using **modern Mockito with JUnit Jupiter and `MockitoExtension`** typically operate under `STRICT_STUBS` by default. Projects using older runners, rules, Mockito versions, or manual mock creation without lifecycle management may have different defaults. Do not infer the active mode just from seeing `@Mock`: check the version, extension, and configuration.

The examples below assume compatible **Java 17+, JUnit 5, Mockito Core, and `mockito-junit-jupiter`**.

## 3. Real SUT for illustration

We build a quote service with a catalog and an audit port:

```java
interface PriceCatalog {
    long unitPriceCents(String sku);
}

interface QuoteAudit {
    void recordQuote(String sku, long totalCents);
}

final class QuoteService {
    private final PriceCatalog catalog;
    private final QuoteAudit audit;

    QuoteService(PriceCatalog catalog, QuoteAudit audit) {
        this.catalog = catalog;
        this.audit = audit;
    }

    long quote(String sku, int quantity) {
        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid quote request");
        }

        long unitPrice = catalog.unitPriceCents(sku);
        if (unitPrice <= 0) {
            throw new IllegalStateException("Missing or invalid unit price");
        }

        long total = Math.multiplyExact(unitPrice, quantity);
        audit.recordQuote(sku, total);
        return total;
    }
}
```

In tests, **`QuoteService` is the real object**. `PriceCatalog` and `QuoteAudit` are mocked dependencies to isolate price lookup and audit recording. This is an appropriate boundary for practicing stubbing, argument matchers, and verification.

**Happy path** with no unused stubs:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class QuoteServiceStrictTest {
    @Mock PriceCatalog catalog;
    @Mock QuoteAudit audit;

    @Test
    void calculatesAndAuditsQuote() {
        // Given
        when(catalog.unitPriceCents("SKU-7")).thenReturn(2_500L);
        QuoteService service = new QuoteService(catalog, audit);

        // When
        long total = service.quote("SKU-7", 2);

        // Then
        assertEquals(5_000L, total);
        verify(audit).recordQuote("SKU-7", 5_000L);
    }
}
```

Worth noting: the test does not need `verify(catalog).unitPriceCents("SKU-7")` just to prove a stubbed call happened. The `5_000L` assertion protects the calculation; `verify(audit)` protects the business-meaningful side effect. If reading the catalog itself is a contract requirement to verify, selective verification remains completely valid.

## 4. `STRICT_STUBS`: catching unused stubs

Suppose a test only wants to check validation, yet still stubs the catalog:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class UnusedStubbingExampleTest {
    @Mock PriceCatalog catalog;
    @Mock QuoteAudit audit;

    @Test
    void rejectsBlankSku() {
        // This stub is NOT used because the service stops at validation.
        when(catalog.unitPriceCents("SKU-7")).thenReturn(2_500L);
        QuoteService service = new QuoteService(catalog, audit);

        assertThrows(
            IllegalArgumentException.class,
            () -> service.quote(" ", 2)
        );
    }
}
```

In `STRICT_STUBS` mode, `assertThrows` may PASS, but afterward **`MockitoExtension` detects the unused stub** upon test completion and reports `UnnecessaryStubbingException`.

This does not say the validation rule is wrong. It says **the Arrange phase does not match the behavior under test**, leaving the test with pointless fake data that can easily mislead readers.

The best fix is to **remove the excess stub**:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verifyNoInteractions;

// Inside a test that already has @Mock catalog, @Mock audit:
QuoteService service = new QuoteService(catalog, audit);

assertThrows(
    IllegalArgumentException.class,
    () -> service.quote(" ", 2)
);
verifyNoInteractions(catalog, audit);
```

If the requirement is "invalid input must not look up price or record audit", `verifyNoInteractions` protects that business boundary cleanly. There is no need to make the test lenient just to keep an ineffective `when(...)` line.

### When can unused stubs occur even if tests are valid?

A common situation is declaring multiple stubs in `@BeforeEach`, while tests take different branches:

```java
// @BeforeEach for all tests:
when(catalog.unitPriceCents("SKU-7")).thenReturn(2_500L);

// Test A: service.quote("SKU-7", 2) -> uses the stub.
// Test B: service.quote("", 2) -> stops before using the stub.
```

Under `STRICT_STUBS`, Test B may fail with unused stubbing. Do not rush to disable checks for the whole class. **Move the stub into Test A** or create a setup helper called only by tests that genuinely need that data.

## 5. `STRICT_STUBS`: identifying mismatched arguments

Another case is when a test stubs `"SKU-7"`, but the SUT calls catalog with `"SKU-8"`:

```java
when(catalog.unitPriceCents("SKU-7")).thenReturn(2_500L);

// SUT calls with SKU-8, which does not match the SKU-7 stub.
service.quote("SKU-8", 2);
```

Under conditions recognized by Mockito as a **stubbing argument mismatch**, `STRICT_STUBS` can throw `PotentialStubbingProblem` early. This mechanism uses heuristics to distinguish accidental argument mistakes from tests intentionally calling a method in multiple ways; **there is no guarantee that every call with different arguments throws that exact exception**.

If the mismatch is not caught early, the unstubbed call normally receives the mock's default value (here `0L` for `long`), and `QuoteService` itself throws `IllegalStateException("Missing or invalid unit price")`. In addition, the `"SKU-7"` stub remains unused and may be reported at the end of the test.

**Do not fix with `lenient()` before finding the root cause.** Ask:

- Should the SUT actually call `"SKU-7"` or `"SKU-8"`?
- Did the test stub the wrong value, or did the SUT transform the SKU incorrectly?
- If multiple SKUs are valid, should two explicit stubs be declared or a matcher like `anyString()` be used?
- If the code requires one exact SKU, would a broad matcher mask a bug?

For example, if the business rule requires keeping `"SKU-7"`, a meaningful check is:

```java
when(catalog.unitPriceCents("SKU-7")).thenReturn(2_500L);
assertEquals(5_000L, service.quote("SKU-7", 2));
verify(audit).recordQuote("SKU-7", 5_000L);
```

`STRICT_STUBS` helps spot signs of trouble; **assertions and verification still determine how thoroughly business requirements are protected**.

### Stubbing multiple argument sets for the same method

With certain stubbing styles, `when(mock.method(...))` can confuse the strictness heuristic when configuring multiple calls with different arguments. In such cases, an intentional alternative is the `doReturn(...).when(mock)...` or `BDDMockito.willReturn(...).given(mock)...` family:

```java
import static org.mockito.Mockito.doReturn;

doReturn(2_500L).when(catalog).unitPriceCents("SKU-7");
doReturn(3_000L).when(catalog).unitPriceCents("SKU-8");
```

Note: this **does not turn off `STRICT_STUBS`**. Each stub still needs to be meaningful and used in the test under strictness rules. Do not use `doReturn` to hide a mismatch that ought to fail the test.

## 6. `WARN`: seeing signals without forcing the test to fail

`Strictness.WARN` logs hints about stubbing issues through the **`MockitoHint`** system when integrated with a compatible lifecycle. It helps when migrating a legacy test suite to strict stubbing and wanting to gauge the extent of excess setup before tightening the mode.

JUnit 5 configuration:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.mockito.junit.jupiter.MockitoSettings;
import org.mockito.quality.Strictness;

@ExtendWith(MockitoExtension.class)
@MockitoSettings(strictness = Strictness.WARN)
class QuoteServiceWarningModeTest {
    @Mock PriceCatalog catalog;
    @Mock QuoteAudit audit;

    @Test
    void warnsAboutUnusedStubWithoutFailingForThatReason() {
        when(catalog.unitPriceCents("SKU-7")).thenReturn(2_500L);
        QuoteService service = new QuoteService(catalog, audit);

        assertThrows(
            IllegalArgumentException.class,
            () -> service.quote(" ", 2)
        );
    }
}
```

With supportive Mockito integration, this test can print a **hint about the unused stub** without failing with `UnnecessaryStubbingException` solely because `WARN` is used. The test **still FAILS normally** if a JUnit assertion fails or the SUT throws an unexpected exception.

Do not treat "green CI" under `WARN` as proof that there are no problems. Warnings only have value if the team reads, triages, and fixes them. If CI does not retain console output or the test runner filters messages, hints can be missed.

### Plan for migrating `WARN` to `STRICT_STUBS`

1. Run tests with `WARN` and collect warnings.
2. Remove unused stubbings, especially shared setup in `@BeforeEach`.
3. Distinguish mismatches caused by wrong tests, wrong SUTs, and intentional differing arguments.
4. Write contract-accurate assertions/verifies, avoiding overly broad matchers.
5. Switch to `STRICT_STUBS` and keep lenient exceptions to the narrowest scope.

If a new project is just starting to write tests, there is usually no reason to choose `WARN` as the long-term default.

## 7. `LENIENT`: skipping strict-stubbing checks, not skipping all errors

`Strictness.LENIENT` suppresses strictness errors/warnings for unused stubs and stubbing argument mismatches under the rules described above. That is occasionally needed in a legacy test with peculiar setup, yet it also removes signals that could catch bugs early.

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.mockito.junit.jupiter.MockitoSettings;
import org.mockito.quality.Strictness;

@ExtendWith(MockitoExtension.class)
@MockitoSettings(strictness = Strictness.LENIENT)
class QuoteServiceLenientModeTest {
    @Mock PriceCatalog catalog;
    @Mock QuoteAudit audit;

    @Test
    void allowsAnUnusedStub() {
        when(catalog.unitPriceCents("SKU-7")).thenReturn(2_500L);
        QuoteService service = new QuoteService(catalog, audit);

        assertThrows(
            IllegalArgumentException.class,
            () -> service.quote(" ", 2)
        );
    }
}
```

The test above demonstrates the mode's capability, **not a good design suggestion**: the simplest choice is still to delete the unused stub. In lenient mode, tests still check assertions, Mockito still allows verification, and errors like `InvalidUseOfMatchersException` do not become valid.

### Prefer `lenient()` on a single stubbing

When there is a practical reason for a stub that is sometimes used (such as shared configuration across multiple paths), consider **relaxing strictness on one stub** instead of the entire class:

```java
import static org.mockito.Mockito.lenient;

// Only this stub is marked lenient.
lenient().when(catalog.unitPriceCents("SKU-7"))
    .thenReturn(2_500L);
```

In a test using `STRICT_STUBS`, that specific stub is exempt from standard strict unused-stubbing and stubbing-argument-mismatch checks; **all other stubs remain subject to checking**.

Still, lenient comes at a cost: when the service wrongly calls `"SKU-8"`, the `"SKU-7"` stub is skipped and you lose the strictness mismatch signal from that stub. Therefore, ensure assertions/verifies remain strong enough, especially on critical data like IDs, amounts, or payment status.

### Principle of controlled strictness reduction

**Handle in order of preference:**

1. Delete the unused stub.
2. Move setup into the exact test that needs it.
3. Fix the test or SUT when arguments mismatch.
4. If needed, redesign the fixture or use a small, deterministic fake.
5. **Only after that**, use `lenient()` for a stub with a clearly documented reason.

Do not place `@MockitoSettings(strictness = Strictness.LENIENT)` on an entire test class just to silence one warning in one method.

## 8. How do strictness and `verifyNoMoreInteractions` relate?

`verifyNoMoreInteractions(mock)` asks whether the mock has **any calls not yet accounted for by verification**. Under `STRICT_STUBS`, Mockito treats calls that **matched a stub** as automatically verified for this purpose. That reduces repetitive `verify` lines added solely to satisfy `verifyNoMoreInteractions`.

Example in a scope managed by `MockitoExtension` and `STRICT_STUBS`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoMoreInteractions;
import static org.mockito.Mockito.when;

// Given
when(catalog.unitPriceCents("SKU-7")).thenReturn(2_500L);
QuoteService service = new QuoteService(catalog, audit);

// When
assertEquals(5_000L, service.quote("SKU-7", 2));

// Then
verify(audit).recordQuote("SKU-7", 5_000L);
verifyNoMoreInteractions(catalog, audit);
```

In the case above, `catalog.unitPriceCents("SKU-7")` matched the stub and was automatically treated as verified by strict stubbing. If `QuoteService` calls an additional method that was neither verified nor stubbed as part of the contract, `verifyNoMoreInteractions` can catch it.

**Do not confuse with `verifyNoInteractions`:** that method still detects **any** actual call on the mock, including stub-matched calls. Auto-verification does not turn an occurred interaction into "no interactions".

In most tests, `verifyNoMoreInteractions` **is not needed**. If the service is allowed to perform additional auxiliary interactions outside the requirement, enforcing "no more calls" makes tests brittle. Use it only when a "no further calls" constraint truly belongs to the contract being protected.

## 9. Configuring strictness with `MockitoExtension`

With JUnit Jupiter, the common way to get clear mock lifecycle and strictness is:

```java
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.junit.jupiter.MockitoExtension;
import org.mockito.junit.jupiter.MockitoSettings;
import org.mockito.quality.Strictness;

@ExtendWith(MockitoExtension.class)
@MockitoSettings(strictness = Strictness.STRICT_STUBS)
class MyMockitoTest {
    // @Mock, @Captor, and @Test methods.
}
```

`@MockitoSettings` can be applied at the **class** level and at the **test method** level, depending on the scope needing adjustment. Method level fits if only one special case needs `WARN` or `LENIENT` while the rest of the class stays strict.

Example:

```java
@ExtendWith(MockitoExtension.class)
@MockitoSettings(strictness = Strictness.STRICT_STUBS)
class MixedStrictnessExampleTest {
    @Mock PriceCatalog catalog;

    @Test
    void ordinaryCase() {
        // Uses STRICT_STUBS from the class configuration.
    }

    @Test
    @MockitoSettings(strictness = Strictness.WARN)
    void legacyCaseBeingMigrated() {
        // Only this test switches to WARN.
    }
}
```

This code snippet illustrates **choosing configuration levels**; it creates no unused stubs, so there is no need to make a test FAIL intentionally just to prove the annotation works.

### Why does lifecycle matter?

Detecting **unused stubbing** usually occurs when Mockito finalizes a managed test session, not necessarily the moment you declare `when(...)`. `MockitoExtension` is responsible for initializing mocks and checking upon test completion.

If you only write `MockitoAnnotations.openMocks(this)` without managing a corresponding strictness session, do not assume the same checks as `MockitoExtension` will run automatically. Use one consistent lifecycle mechanism instead of mixing multiple ways of initializing mocks in the same test class.

## 10. `MockitoSession`: controlling lifecycle without the extension

In a test framework or special runner that does not use `MockitoExtension`, Mockito lets you manage a session with `MockitoSession`:

```java
import org.mockito.Mock;
import org.mockito.Mockito;
import org.mockito.MockitoSession;
import org.mockito.quality.Strictness;

final class ManualMockitoSessionExample {
    @Mock PriceCatalog catalog;

    void exercise() {
        MockitoSession session = Mockito.mockitoSession()
            .initMocks(this)
            .strictness(Strictness.STRICT_STUBS)
            .startMocking();

        try {
            Mockito.when(catalog.unitPriceCents("SKU-7"))
                .thenReturn(2_500L);

            long price = catalog.unitPriceCents("SKU-7");
            if (price != 2_500L) {
                throw new AssertionError("Unexpected price");
            }
        } finally {
            session.finishMocking();
        }
    }
}
```

`startMocking()` initializes declared annotations and opens the session. `finishMocking()` lets Mockito close the session and run the corresponding strictness checks.

If managing `MockitoSession` in `@BeforeEach`/`@AfterEach`, finish the session per test; do not share one session across multiple tests. For complex error handling, the API also offers `finishMocking(Throwable)` to end with the test failure info, avoiding masking the root cause with strictness checks triggered afterward. For ordinary JUnit 5 tests, `MockitoExtension` removes the need to manage these details manually.

Note that the manual session example is for illustrating **lifecycle**, not a reason to migrate tests off the JUnit extension.

## 11. Strictness is not a master switch for all Mockito behavior

Separate four easily confused concepts:

| Concept | Question it answers | Example |
|---|---|---|
| **Test double** | Which object replaces the real dependency? | Mock, stub, fake, or spy |
| **Stubbing** | How does the mock respond? | `when(catalog.unitPriceCents(...)).thenReturn(...)` |
| **Verification** | Did the interaction happen per contract? | `verify(audit).recordQuote(...)` |
| **Strictness** | Are there signs of unused or mismatched stubbing? | `STRICT_STUBS`, `WARN`, `LENIENT` |

Switching `STRICT_STUBS` to `LENIENT` does not turn a mock into a spy, does not make `void` methods return data, does not make undeclared checked `throws` exceptions valid, and does not make `verify` PASS if the call never happened.

Likewise, a clean `STRICT_STUBS` test with zero warnings can still **PASS for the wrong reason** if a stub is too broad:

```java
// Careful: any non-null SKU receives the same price.
when(catalog.unitPriceCents(anyString())).thenReturn(2_500L);
```

If the business rule requires `"SKU-7"`, a call with `"WRONG-SKU"` also matches `anyString()` and strictness cannot warn about an argument mismatch. You need tighter matchers (`eq(...)` or specific values), assertions, and appropriate verification.

## 12. Diagnostics when migrating to `STRICT_STUBS`

| Symptom | Question to check | Usually right fix |
|---|---|---|
| `UnnecessaryStubbingException` | Which stub has no call using it? | Remove the extra stub or move setup to the test that needs it |
| `PotentialStubbingProblem` | What argument did the SUT pass vs. what did the test stub? | Fix SUT/test, matcher, or declare multiple explicit stubs |
| Test PASSES under `WARN` with a hint | Are console/CI warnings being overlooked? | Read, fix, and migrate gradually to `STRICT_STUBS` |
| Test PASSES under `LENIENT` yet returns default results | Did the actual call match the stub? | Narrow leniency, verify exact data |
| `verifyNoMoreInteractions` FAILS | Was an unverified method called? | Forbid extra interactions only when part of the contract |
| `InvalidUseOfMatchersException` | Were `any...` and literals mixed or a matcher called out of context? | Use `eq(...)` for needed arguments; fix syntax |
| Test fails due to a stub in `@BeforeEach` | Are many tests not using the shared setup? | Move stubs into specific tests |
| Test stays green despite SUT passing wrong ID | Is the stub using an overly broad `anyString()`? | Use concrete arguments and verify if ID is part of the contract |

Do not treat strictness errors merely by lowering strictness and declaring "test fixed". If the issue stems from fixture design, **fixing the fixture** usually pays off more in the long run.

## 13. Workflow for writing less brittle tests

1. **Instantiate the real SUT**, using mocks for dependencies with side effects or non-determinism.
2. **Stub minimally:** only the data the test needs to walk through the desired business branch.
3. **Use `STRICT_STUBS`** as supported by the framework; do not add lenient to skip writing assertions.
4. **Check results/state first**, such as total `5_000L` or the right exception type.
5. **Verify meaningful interactions**, such as audit recording the right SKU and amount; avoid verifying every helper.
6. **If strictness reports an error, investigate the cause**, checking actual arguments and unused stubs.
7. **Relax strictness only where justified**, with a reason explainable in code review.
8. **Ensure independent lifecycles** between tests: do not share sessions or mock data across test order.

### An experiment to spot weak tests

In `QuoteService.quote(...)`, temporarily change:

```diff
- long unitPrice = catalog.unitPriceCents(sku);
+ long unitPrice = catalog.unitPriceCents("WRONG-SKU");
```

With stub `"SKU-7"`, a solid test must fail: either from a strictness mismatch, from an invalid default unit price, or from an unexpected output. If a test uses `anyString()` and only asserts `5_000L`, it might **still PASS**. In that case, add a check for the right SKU at the boundary if that is a real requirement. After the experiment, **restore the correct production code**.

The goal of strictness is not to tie tests to every implementation detail. The goal is to reduce excess stubs, expose meaningful discrepancies, and help tests reflect the contract more accurately.

## 14. Knowledge self-check

**Q1.** Under `STRICT_STUBS`, what error can a test hit if it only tests validation yet declares an unused catalog stub?

**Answer:** `UnnecessaryStubbingException`, usually detected when Mockito finalizes the test. The preferred fix is removing the unused stub, not making the whole test lenient.

**Q2.** Does `WARN` fail a test solely because of unused stubbing?

**Answer:** Usually no; it reports hints/warnings when supported by Mockito integration. However, JUnit assertions and ordinary errors can still make the test FAIL.

**Q3.** Does `LENIENT` ignore `InvalidUseOfMatchersException`?

**Answer:** No. Lenient relaxes strict stubbing checks; it does not change Mockito's matcher usage rules.

**Q4.** If a strictness exception should apply to only one stubbing, what should you use?

**Answer:** `lenient().when(mock.method(...)).thenReturn(value)`. Avoid switching the entire test class to `Strictness.LENIENT` unnecessarily.

**Q5.** Does a stub-matched call under `STRICT_STUBS` need a separate `verify(...)` just to pass `verifyNoMoreInteractions`?

**Answer:** Not necessarily. In this mode, stub-matched calls are treated as automatically verified for `verifyNoMoreInteractions`. You can still verify if checking the interaction is an important contract.

**Q6.** Why can `STRICT_STUBS` still allow a test to PASS wrongly when stubbing `anyString()`?

**Answer:** Because the overly broad matcher causes a call with the wrong SKU to still match the stub, producing no mismatch signal. Design assertions and verification to match business requirements.

**Q7.** What is the best mechanism for managing strictness in ordinary JUnit 5 tests?

**Answer:** `@ExtendWith(MockitoExtension.class)`; use `@MockitoSettings(strictness = ...)` when specifying something other than the default. In environments without the extension, manage a session with `MockitoSession` and finish it properly.

### Takeaways

- **`STRICT_STUBS`** helps catch unused stubs and certain stubbing argument mismatches, while auto-recording stub-matched calls for `verifyNoMoreInteractions`.
- **`WARN`** favors **hints/warnings** over failing tests on strictness issues; effectiveness depends on reading and addressing warnings.
- **`LENIENT`** skips strict-stubbing checks for its configured scope, yet **does not** disable assertions, verification, or matcher usage rules.
- In JUnit 5, **`MockitoExtension` + `STRICT_STUBS`** is a strong starting point. Remove unused stubs and fix mismatches before reaching for `lenient()`.
- **Strictness does not replace business testing**: keep the SUT real, assert outputs, and verify important side effects while avoiding brittle tests caused by over-constraining interactions.
