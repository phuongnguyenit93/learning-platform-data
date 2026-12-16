# `PotentialStubbingProblem` and Arguments Not Matching Expectations

> **Lifecycle and Strictness — `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`**  
> In Java unit tests, Mockito does more than create mocks and provide responses with `when(...).thenReturn(...)`. When **strict stubbing** is enabled, Mockito also helps detect situations where a test declared a behavior, yet the code under test calls **the same method with different arguments**. A representative error is `org.mockito.exceptions.misusing.PotentialStubbingProblem`. This lesson guides you through understanding the error, tracing the cause from the SUT's real data, distinguishing it from unused stubs, adjusting matchers or stubbing style to match intent, and knowing when strictness can be relaxed in a controlled way. The goal is for tests to express the business contract accurately, not merely make errors disappear.

## 1. Real-world problem: stubbing one value, SUT calls another

Suppose `CheckoutQuoteService` must normalize customer tiers before looking up a discount rate:

```java
String normalizedTier =
        tier.strip().toUpperCase(Locale.ROOT);

BigDecimal rate = discountRules.rateFor(normalizedTier, sku);
```

In a unit test, we stub:

```java
when(discountRules.rateFor("vip", "BOOK"))
        .thenReturn(new BigDecimal("0.10"));
```

Yet when the SUT executes, it calls:

```java
discountRules.rateFor("VIP", "BOOK");
```

**`"vip"` differs from `"VIP"`.** The stub does not match the actual call. Under strict stubbing configuration and in cases where Mockito recognizes this as a call from the code under test, Mockito can report `PotentialStubbingProblem` **immediately when the divergent call occurs**, rather than silently returning a default value.

The key message is not "use `anyString()` so the test passes", but rather:

> **Does the test expect `"vip"`, or must the SUT call `"VIP"`? Which one is the real contract?**

If uppercase normalization is a requirement, fix the **stub** to `"VIP"`. If the SUT is not supposed to normalize, fix the **SUT logic**. If both forms are valid by design, the test must express the appropriate condition without masking invalid cases.

## 2. Where does strict stubbing sit in a Mockito test lifecycle?

A typical test has four phases:

```mermaid
flowchart TD
    A[JUnit creates test instance and mocks] --> B[Arrange: declare stubbing]
    B --> C[Act: SUT calls mock]
    C --> D{Stub exists for same method with different args?}
    D -->|Yes, detected| E[Early PotentialStubbingProblem]
    D -->|No| F[Assert results and Verify]
    F --> G[End test / Mockito checks unused stubs]
    G --> H{Unused stub?}
    H -->|Yes, under strict validation| I[UnnecessaryStubbingException]
    H -->|No| J[Test completes]
```

**At stub-declaration time**, Mockito records the matching conditions and expected responses. **At the moment the SUT calls the mock**, Mockito looks for a matching stubbing. With strictness enabled, if it encounters a call to the same method with different arguments from an existing stub, it can treat that as a sign that the test or code is wrong. **At the end of the test lifecycle**, Mockito can also check whether any stubbings went unused.

When using JUnit 5:

```java
@ExtendWith(MockitoExtension.class)
class CheckoutQuoteServiceTest {
    @Mock DiscountRules rules;
}
```

`MockitoExtension` manages mocks and the strictness-checking session per test. In modern Mockito versions, the extension defaults to `Strictness.STRICT_STUBS`. Tests do not need to call `Mockito.validateMockitoUsage()` or `Mockito.reset(...)` after each case to activate these checks.

You can state the policy explicitly when needed:

```java
@ExtendWith(MockitoExtension.class)
@MockitoSettings(strictness = Strictness.STRICT_STUBS)
class CheckoutQuoteServiceTest {
    @Mock DiscountRules rules;
}
```

Corresponding imports: `org.mockito.junit.jupiter.MockitoExtension`, `org.mockito.junit.jupiter.MockitoSettings`, `org.mockito.quality.Strictness`, `org.mockito.Mock`, and `org.junit.jupiter.api.extension.ExtendWith`.

### Three states to keep distinct

| Situation | What happened | Common symptom |
| --- | --- | --- |
| Stub is right and used | SUT invocation matches stubbed method + arguments. | Test gets expected response; no strictness issue for that stub. |
| Stub for same method, mismatched arguments | SUT calls a different variant from what the test declared. | Can trigger `PotentialStubbingProblem` early. |
| Unused stub | Test creates a stub that the SUT never matches. | Can trigger `UnnecessaryStubbingException` when session check ends. |

Both errors can stem from a single argument-mismatched stub, yet **they surface at different stages and follow different detection rules**. Do not treat them as two names for the same exception.

## 3. What does `PotentialStubbingProblem` actually say?

`PotentialStubbingProblem` is used by Mockito to warn of a **strict stubbing argument mismatch**: an invocation was made with arguments differing from the stubbings Mockito sees on the same method.

An error message pattern typically looks similar to:

```text
org.mockito.exceptions.misusing.PotentialStubbingProblem:
Strict stubbing argument mismatch. Please check:
 - this invocation of 'rateFor' method:
     discountRules.rateFor("VIP", "BOOK");
 - has following stubbing(s) with different arguments:
     discountRules.rateFor("vip", "BOOK");
```

This is an **illustrative sample**, not a message guaranteed character-for-character across all Mockito versions. Depending on version and invocation, Mockito may suggest handling it with `doReturn`/`willReturn` or using lenient for intentional cases.

### Step-by-step stack trace reading workflow

1. **Inspect the actual invocation**: which method did the SUT just call, and what exact arguments were passed?
2. **Inspect where the stubbing was declared**: what arguments did the test stub on that same method?
3. **Compare values, types, `null`, and equality**: casing differences, IDs, `BigDecimal` scale, DTOs, or matchers?
4. **Check whether the SUT entered the right branch**: validation, fallback, or retry branches can change data unexpectedly.
5. **Check multiple stubs on the same method**: could a second stub declaration accidentally be interpreted as an invocation?
6. **Pick a fix matching the contract**, instead of disabling strictness right away.

An important technical point: mismatch detection relies on Mockito's **heuristics and context**, not a formal proof across all invocations. For instance, Mockito distinguishes calls made to declare stubs in the test from calls running inside code under test. Do not write unit tests solely to catch `PotentialStubbingProblem` across arbitrary class layouts or library versions; keep main tests verifying **correct business behavior**.

## 4. Three common root-cause groups

### 4.1. The test declared the wrong data for what the SUT is allowed to pass

Contract-compliant example:

```java
// SUT normalizes the VIP tier before calling the dependency.
when(discountRules.rateFor("VIP", "BOOK"))
        .thenReturn(new BigDecimal("0.10"));

Quote quote = sut.quote(
        "ORD-41", " vip ", "BOOK", new BigDecimal("200.00"));

assertEquals(new BigDecimal("180.00"), quote.total());
verify(discountRules).rateFor("VIP", "BOOK");
```

Here the test deliberately passes `" vip "` to confirm **the SUT normalizes it to `"VIP"`**. The stub sits at the post-normalization boundary and must use `"VIP"`, not the raw input verbatim.

### 4.2. The SUT actually passes the wrong parameter

Suppose the rule is: item type `BOOK` must look up `BOOK`. If the SUT accidentally calls:

```java
discountRules.rateFor("VIP", "PEN");
```

while the test stubs `rateFor("VIP", "BOOK")`, this may be a bug in the **SUT**, not a setup mistake. Changing the stub to `anyString()` just to avoid the error can let a wrong-SKU lookup slip through.

**Rule:** when a parameter determines data, authorization, or side effects, keep stubbing/verification specific enough to protect the contract.

### 4.3. Multi-stub declaration technique on the same method causes confusion

With this syntax:

```java
when(rules.rateFor("VIP", "BOOK"))
        .thenReturn(new BigDecimal("0.10"));

when(rules.rateFor("REGULAR", "BOOK"))
        .thenReturn(BigDecimal.ZERO);
```

Java must **invoke `rules.rateFor(...)` to produce the argument for `when(...)`**. When a stub already exists for the same method, the call used to declare the next stub with different arguments can be interpreted by Mockito under certain strict stubbing contexts as a mismatched invocation.

This is a case where **the test intentionally needs two stubbings**, not necessarily a business bug. Mockito recommends syntaxes that avoid calling the mock that way during stub definition, such as:

```java
doReturn(new BigDecimal("0.10"))
        .when(rules).rateFor("VIP", "BOOK");

doReturn(BigDecimal.ZERO)
        .when(rules).rateFor("REGULAR", "BOOK");
```

Or with BDDMockito:

```java
willReturn(new BigDecimal("0.10"))
        .given(rules).rateFor("VIP", "BOOK");

willReturn(BigDecimal.ZERO)
        .given(rules).rateFor("REGULAR", "BOOK");
```

The `willReturn(...).given(...)` syntax belongs to `org.mockito.BDDMockito` and likewise avoids evaluating the mock call inside `when(...)` during declaration. **Not every second `when` call is guaranteed to throw an exception**: behavior depends on the scenario and Mockito's stubbing-detection heuristics. Still, `doReturn`/`willReturn` is a clear, useful choice when declaring multiple argument-based branches on one method.

## 5. Complete example: JUnit 5 + Mockito strict stubs

The following Java 17+ example creates a **real SUT** and isolates one `DiscountRules` port with a Mockito mock. `CheckoutQuoteService` handles validation, tier normalization, and price calculation. Mockito only controls the rate returned by the port; the test does not mock the calculation it needs to prove.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Locale;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutQuoteServiceTest {

    interface DiscountRules {
        BigDecimal rateFor(String tier, String sku);
    }

    record Quote(String orderId, BigDecimal total) { }

    static final class CheckoutQuoteService {
        private final DiscountRules rules;

        CheckoutQuoteService(DiscountRules rules) {
            this.rules = rules;
        }

        Quote quote(String orderId, String tier,
                    String sku, BigDecimal subtotal) {
            if (orderId == null || orderId.isBlank()
                    || tier == null || tier.isBlank()
                    || sku == null || sku.isBlank()
                    || subtotal == null || subtotal.signum() < 0) {
                throw new IllegalArgumentException("invalid quote");
            }

            String normalizedTier =
                    tier.strip().toUpperCase(Locale.ROOT);

            BigDecimal rate = rules.rateFor(normalizedTier, sku);
            if (rate == null
                    || rate.compareTo(BigDecimal.ZERO) < 0
                    || rate.compareTo(BigDecimal.ONE) > 0) {
                throw new IllegalStateException("invalid discount");
            }

            BigDecimal total = subtotal
                    .multiply(BigDecimal.ONE.subtract(rate))
                    .setScale(2, RoundingMode.HALF_UP);

            return new Quote(orderId, total);
        }
    }

    @Mock DiscountRules rules;

    private CheckoutQuoteService sut;

    @BeforeEach
    void setUp() {
        // No default stubs here: each test sets up
        // only the responses its scenario uses.
        sut = new CheckoutQuoteService(rules);
    }

    @Test
    void stubMatchesNormalizedTier() {
        when(rules.rateFor("VIP", "BOOK"))
                .thenReturn(new BigDecimal("0.10"));

        Quote quote = sut.quote(
                "ORD-41", " vip ", "BOOK",
                new BigDecimal("200.00"));

        assertEquals("ORD-41", quote.orderId());
        assertEquals(new BigDecimal("180.00"), quote.total());
        verify(rules).rateFor("VIP", "BOOK");
    }

    @Test
    void twoStubbedBranchesOnSameMethodUseDoReturn() {
        doReturn(new BigDecimal("0.10"))
                .when(rules).rateFor("VIP", "BOOK");

        doReturn(BigDecimal.ZERO)
                .when(rules).rateFor("REGULAR", "BOOK");

        Quote vip = sut.quote(
                "ORD-42", "VIP", "BOOK",
                new BigDecimal("100.00"));
        Quote normal = sut.quote(
                "ORD-43", "regular", "BOOK",
                new BigDecimal("100.00"));

        assertEquals(new BigDecimal("90.00"), vip.total());
        assertEquals(new BigDecimal("100.00"), normal.total());

        verify(rules).rateFor("VIP", "BOOK");
        verify(rules).rateFor("REGULAR", "BOOK");
    }

    @Test
    void invalidInputDoesNotTouchDependency() {
        IllegalArgumentException error = assertThrows(
                IllegalArgumentException.class,
                () -> sut.quote("ORD-44", "VIP", "BOOK",
                        new BigDecimal("-1.00")));

        assertEquals("invalid quote", error.getMessage());
        verifyNoInteractions(rules);
    }

    @Test
    void invalidDiscountRateIsDetected() {
        when(rules.rateFor("VIP", "BOOK"))
                .thenReturn(new BigDecimal("1.50"));

        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> sut.quote("ORD-45", "VIP", "BOOK",
                        new BigDecimal("100.00")));

        assertEquals("invalid discount", error.getMessage());
        verify(rules).rateFor("VIP", "BOOK");
    }
}
```

### Why does this example fit strict stubbing?

- **Normalization test:** stubs the exact `("VIP", "BOOK")` pair that the SUT will send, rather than forcing the SUT to use `" vip "` literally.
- **Two-branch test:** both stubs are used in the same test; `doReturn` avoids evaluating the mock invocation inside `when(...)` when defining the second stub.
- **Validation test:** declares no stubs because the SUT must stop **before** looking up the rate. Putting a shared stub in `@BeforeEach` could trigger an unused-stub warning in this test.
- **Invalid-rate test:** the stub is used to drive the SUT into its invalid-value check branch. The assertion confirms the SUT code itself throws the expected error.

Each test gets its own fixture via `MockitoExtension` with the default JUnit 5 lifecycle, needing no `reset(rules)` or `clearInvocations(rules)` before each case.

**Note on mismatch checking:** because `CheckoutQuoteService` in the example is nested inside the test file for readability, the source layout differs from a real project (typically SUT in `src/main/java`, tests in `src/test/java`). Mockito's heuristic considers invocation source/location when distinguishing test calls from production calls. Therefore, do not use this self-contained example to claim an intentional mismatch will always throw `PotentialStubbingProblem` in every environment. The **passing** tests above still illustrate proper stub declaration.

## 6. Difference between "unequal arguments" and "unmatched matcher"

Mockito can match stubs based on concrete values or argument matchers. The following mistakes are easily misdiagnosed as broken strictness.

### 6.1. `eq(...)` uses equality, not automatic field-by-field comparison

```java
when(rules.rateFor(eq("VIP"), eq("BOOK")))
        .thenReturn(new BigDecimal("0.10"));
```

`eq("VIP")` compares `String` values. `"vip"` still differs from `"VIP"` because `String.equals` is case-sensitive. `eq` does not auto-normalize casing, trim whitespace, or switch locales.

A custom DTO may not override `equals` by its business fields; in that case `eq(new Request(...))` may not match another object even if fields match. If DTO equality is unsuitable, use `argThat(...)` with explicit conditions, or `ArgumentCaptor` to read the actual argument during verification.

### 6.2. `BigDecimal.equals` distinguishes scale

If a port method accepts `BigDecimal`:

```java
interface FeeRules {
    BigDecimal feeFor(BigDecimal amount);
}
```

then:

```java
new BigDecimal("10.0").equals(new BigDecimal("10.00"))
// false: different scale.
```

The stub:

```java
when(feeRules.feeFor(eq(new BigDecimal("10.0"))))
        .thenReturn(new BigDecimal("1.00"));
```

can fail to match if the SUT calls `feeFor(new BigDecimal("10.00"))`. Determine the contract:

- If **scale is part of the data to protect**, keep the strict matcher and fix the SUT or test.
- If only **numeric equivalence** is needed, use a matcher:

```java
when(feeRules.feeFor(argThat(amount ->
        amount != null
        && amount.compareTo(new BigDecimal("10.00")) == 0)))
    .thenReturn(new BigDecimal("1.00"));
```

Do not switch every matcher to `any(BigDecimal.class)` if the test needs to catch wrong amounts.

### 6.3. `null` and typed matchers

Matchers like `anyString()` and `any(SomeType.class)` in modern Mockito normally **do not match `null`**. If the SUT calls:

```java
rules.rateFor(null, "BOOK");
```

then a stub using `anyString()` for tier does not declare "also accept null".

Pick the exact requirement:

```java
// Only for non-null String values:
when(rules.rateFor(anyString(), eq("BOOK")))
        .thenReturn(new BigDecimal("0.10"));

// If null is a scenario to test:
when(rules.rateFor(isNull(), eq("BOOK")))
        .thenReturn(BigDecimal.ZERO);

// If the contract allows either null or String:
when(rules.rateFor(nullable(String.class), eq("BOOK")))
        .thenReturn(BigDecimal.ZERO);
```

These lines are **alternative stubbing options**, not a recommendation to put all three in the same test. Static-import `ArgumentMatchers.anyString`, `eq`, `isNull`, and `nullable`.

In the main example's SUT, `tier == null` is already blocked by validation. Hence the test should assert **no dependency calls** when tier is null, instead of stubbing the dependency to accept bad input.

### 6.4. Arrays, varargs, and primitive types

Some matcher mismatches stem from Java signatures:

- `int` and `Integer` differ in nullability and unboxing.
- Generic `argThat(...)` should not be used carelessly with primitive `int` if it causes unboxing of a `null` placeholder; use `intThat(...)`.
- `String...` is really `String[]`; per-element matchers differ from whole-array matchers in Mockito 5.
- When comparing array contents, `aryEq(expectedArray)` usually expresses intent better than checking identical reference via `same(...)`.
- If the SUT calls a **different overload**, a stub placed on the other overload does not apply at all; Java selects overloads at compile time.

These situations can manifest as mismatches, unused stubs, or default mock returns depending on the actual call. **Read the method signature and actual arguments before changing strictness.**

## 7. Do not resolve mismatches with overly broad matchers

A common way to "make the test green" is changing:

```java
when(rules.rateFor(eq("VIP"), eq("BOOK")))
        .thenReturn(new BigDecimal("0.10"));
```

to:

```java
when(rules.rateFor(anyString(), anyString()))
        .thenReturn(new BigDecimal("0.10"));
```

The second form can be valid if **any** pair of non-null strings genuinely receives the same rate in the scenario. Yet if the contract says only tier `VIP` and SKU `BOOK` get a 10% discount, overly broad matchers can mask a bug where the SUT looks up the wrong SKU or tier.

### Rules for choosing matchers by intent

| What the test wants to prove | Suitable stubbing approach |
| --- | --- |
| SUT sends exact `"VIP"` and `"BOOK"`. | `rateFor("VIP", "BOOK")` or `eq("VIP"), eq("BOOK")`. |
| Only SKU must be exact; any tier gets one rate in this scenario. | `rateFor(anyString(), eq("BOOK"))`. |
| Tier belongs to a valid group. | `rateFor(argThat(t -> t != null && t.startsWith("VIP-")), eq("BOOK"))`. |
| Rate varies by tier. | Multiple concrete stubs via `doReturn`, or a concise conditional `Answer`. |
| SUT must not call dependency on invalid input. | No stub; `verifyNoInteractions(rules)` after calling the SUT. |

**There is no single matcher that is "right for every test".** Let stubbing conditions reflect the degree of freedom permitted by the business contract.

## 8. When there are multiple valid branches: `doReturn`, `willReturn`, or `Answer`?

Having multiple input values does not automatically call for `lenient()`. The approaches below preserve strict stubbing.

### 8.1. Two or a few concrete inputs: `doReturn`

```java
doReturn(new BigDecimal("0.10"))
        .when(rules).rateFor("VIP", "BOOK");
doReturn(BigDecimal.ZERO)
        .when(rules).rateFor("REGULAR", "BOOK");
```

Each stub states **input and output** clearly, making it easy to read when there are only a few cases. In strict mode, each stub must be used in the appropriate scenario; if a stub is skipped, strictness can flag it as unused at the end of the test.

### 8.2. Organizing in BDD style: `willReturn`

```java
import static org.mockito.BDDMockito.willReturn;

willReturn(new BigDecimal("0.10"))
        .given(rules).rateFor("VIP", "BOOK");

willReturn(BigDecimal.ZERO)
        .given(rules).rateFor("REGULAR", "BOOK");
```

This option means the same thing as `doReturn`, using `given`/`willReturn` phrasing familiar in BDD. There is no need to mix styles within the same test if your team already has a clear convention.

### 8.3. Response is a short function of parameters: `thenAnswer`

```java
when(rules.rateFor(anyString(), eq("BOOK")))
        .thenAnswer(invocation -> {
            String tier = invocation.getArgument(0, String.class);
            return "VIP".equals(tier)
                    ? new BigDecimal("0.10")
                    : BigDecimal.ZERO;
        });
```

This form avoids declaring two separate stubs. It fits when simulating a tier-based response is **a simple responsibility of the dependency**, not the SUT's business algorithm under test.

If the callback has to maintain multiple `Map`s, a state machine, or re-implement the SUT's pricing logic, consider a dedicated **fake** with a clear role. Do not make the test copy the algorithm being tested.

### 8.4. Repeated calls with the same condition: consecutive stubbing

```java
when(statusClient.poll("job-1"))
        .thenReturn("PENDING", "DONE");
```

This is one stub applying to the same argument condition while returning sequential values. It is **different** from two stubs for the same method with **two different argument sets**. Do not use `thenReturn(a, b)` as a substitute for distinguishing `VIP` and `REGULAR`: results would depend on call order rather than tier.

## 9. How does `PotentialStubbingProblem` differ from `UnnecessaryStubbingException`?

Both exceptions are important strictness signals, yet they are not synonymous.

| Criterion | `PotentialStubbingProblem` | `UnnecessaryStubbingException` |
| --- | --- | --- |
| Situation | An invocation is detected with **different arguments** from a stubbing on the same method. | One or more stubbings were **never used**. |
| Timing | Usually early, at the mismatching invocation. | Usually when Mockito finishes the test-checking session. |
| Diagnostic question | "Did the SUT call **the right value/overload**?" | "Why did the test create a stub that **no branch used**?" |
| Typical fix direction | Fix arguments, matchers, SUT, or multi-branch stubbing syntax. | Remove unneeded stubs, move to the right test, adjust branch data. |
| Should `lenient` be the default? | No. | No. |

Example of an unused stub:

```java
@BeforeEach
void setUp() {
    when(rules.rateFor("VIP", "BOOK"))
            .thenReturn(new BigDecimal("0.10"));
}

@Test
void invalidInput() {
    // SUT stops before calling rules.
    assertThrows(IllegalArgumentException.class,
            () -> sut.quote("ORD-99", "VIP", "BOOK",
                    new BigDecimal("-1.00")));
}
```

The stub in `@BeforeEach` **is unused** in this validation scenario. Under strict stubbing, the test can be flagged for unnecessary stubbing. Preferred choice: **do not stub in setup if not every test needs it**, and stub only inside tests that need a response.

In addition, if a test only uses manual `Mockito.mock(...)` without a Mockito session/extension managing strictness, these checks may not behave like `MockitoExtension`. When diagnosing "why didn't the test fail?", inspect **how mocks are initialized and the session's strictness**, not just a single stubbing line.

## 10. `STRICT_STUBS`, `WARN`, and `LENIENT`

Mockito offers different strictness levels; exact effects depend on test-session setup and Mockito version:

| `Strictness` | Practical meaning | When to consider |
| --- | --- | --- |
| `STRICT_STUBS` | Catches potential mismatches early and detects unused stubs; promotes clean tests with minimal extra setup. | **Recommended default** with modern `MockitoExtension`/JUnit 5. |
| `WARN` | Aims to warn, typically via console/hints rather than failing tests on certain stubbing issues. | Transitional period for legacy suites needing gradual review. |
| `LENIENT` | Relaxes or skips the corresponding strict stubbing checks. | Intentional special cases, best kept narrow in scope. |

Can be configured at the test class level:

```java
@ExtendWith(MockitoExtension.class)
@MockitoSettings(strictness = Strictness.STRICT_STUBS)
class PricingTest {
    @Mock DiscountRules rules;
}
```

Do not switch an entire test suite to `LENIENT` over one tricky case. The benefit of strictness is **catching wrong stubbing or code sending the wrong parameters**; disabling it broadly throws away a helpful signal.

### A subtle point: used stubs and `verifyNoMoreInteractions`

In `STRICT_STUBS` mode, invocations that matched a stubbing can be treated by Mockito as already verified for `verifyNoMoreInteractions` checks. This reduces the need to write repetitive `verify` calls for every data-fetching call.

However, **do not overuse `verifyNoMoreInteractions`** to lock down all internal calls. A valid change adding caching, logging, or a lookup can make the test brittle. Verify interactions only when they belong to the business contract; strict stubbing already helps detect many imprecise test setups.

## 11. When can `lenient()` be used?

There are cases where a stubbing is prepared intentionally yet not every scenario uses it, or a legacy test suite cannot split setup immediately. Mockito supports relaxing checks **per stub**:

```java
lenient().when(rules.rateFor("VIP", "BOOK"))
        .thenReturn(new BigDecimal("0.10"));
```

Here `lenient()` is `Mockito.lenient()`. This stub is marked lenient, so certain strict checks like **unused stubbing** and **stubbing argument mismatch** are not applied to it. That can help in shared legacy fixtures, yet it can also **hide a real bug**.

### Order of preference before using lenient

1. **Remove the unused stub** if the test does not need it.
2. **Move the stub into the test that uses it** instead of a shared `@BeforeEach`.
3. **Fix parameters** to match the values the SUT must send per contract.
4. **Fix matchers** if the contract permits multiple values.
5. **Use `doReturn` or `willReturn`** when declaring multiple stubs on the same method.
6. **Only when an explainable reason remains**, mark one stub as `lenient()`.

Broader relaxation mechanisms exist, such as `@Mock(lenient = true)` or `@MockitoSettings(strictness = Strictness.LENIENT)`, yet they affect **more stubbings** and can easily hide unrelated mistakes. If forced to use them, state the reason right next to the setting and plan to remove it once the fixture is fixed.

**Do not use `lenient()` as a "ignore all Mockito errors" command.** It does not fix Java compilation errors, does not make a matcher satisfy the contract, does not fix an SUT using the wrong mock, and does not turn default return values into valid data.

## 12. A special case: stubbing two branches but executing only one

Suppose a test creates both stubs:

```java
doReturn(new BigDecimal("0.10"))
        .when(rules).rateFor("VIP", "BOOK");

doReturn(BigDecimal.ZERO)
        .when(rules).rateFor("REGULAR", "BOOK");

Quote actual = sut.quote(
        "ORD-61", "VIP", "BOOK", new BigDecimal("100.00"));
```

The SUT only hits the `VIP` branch. The `REGULAR` stub goes unused, so the test can fail strict validation at the end — **even with no mismatching call**.

Better fixes:

- If the test **only checks VIP**, declare only the VIP stub.
- If the test **wants to check both branches**, execute both and assert independently as in Section 5.
- If the suite prefers two separate tests, let each test declare its own matching stubbing.

Do not mark both stubs lenient just to keep an overly broad Arrange block. Fewer unrelated stubbings make test diagnosis easier.

## 13. Another special case: overwritten stubs or overlapping matcher ranges

Example:

```java
when(rules.rateFor(anyString(), eq("BOOK")))
        .thenReturn(BigDecimal.ZERO);

when(rules.rateFor(eq("VIP"), eq("BOOK")))
        .thenReturn(new BigDecimal("0.10"));
```

These are two stubs on the same method with **overlapping parameter ranges**. In Mockito, when multiple stubbings match, a later stubbing can shadow an earlier one. When writing the second `when(...)` line, invoking the mock while defining the stub can also cause unintended behavior under strict configurations.

If you deliberately need a general fallback and a special case, use the form that avoids invoking the method during setup:

```java
doReturn(BigDecimal.ZERO)
        .when(rules).rateFor(anyString(), eq("BOOK"));

doReturn(new BigDecimal("0.10"))
        .when(rules).rateFor(eq("VIP"), eq("BOOK"));
```

Still, ask: **are two stubs really necessary?** For a small scenario, a short `Answer` can express the rule more clearly:

```java
when(rules.rateFor(anyString(), eq("BOOK")))
        .thenAnswer(invocation -> {
            String tier = invocation.getArgument(0, String.class);
            return "VIP".equals(tier)
                    ? new BigDecimal("0.10")
                    : BigDecimal.ZERO;
        });
```

Do not design every test around stubbing order if the rule can be expressed via simple test data or a well-scoped fake. Under strictness, overlapping stubs also complicate telling **which stub was used** versus **which stub was shadowed**.

## 14. Distinguishing mismatches from other Mockito errors

When a test fails, read **the exception type and when it happened**, rather than assuming every error is `PotentialStubbingProblem`.

| Symptom | Cause to check | Fix direction |
| --- | --- | --- |
| `PotentialStubbingProblem` | Invocation likely uses arguments differing from stubs on the same method. | Compare actual vs. stub arguments; check matchers/overloads or multi-stub style. |
| `UnnecessaryStubbingException` | Unused stub, typically detected at test end. | Remove/move stub, fix Act branch or fixture. |
| `InvalidUseOfMatchersException` | Mixing matchers with literals or calling matchers out of context. | In one invocation, all parameters must use matchers if any parameter does. |
| `Wanted but not invoked` | `verify` expects a call not recorded on that mock. | Check whether SUT called the right mock, method/branch. |
| `TooManyActualInvocations` | Matching call count exceeds verification expectation. | Check retries, callbacks, loops, or expected count. |
| `NullPointerException` in SUT after mock call | Mock has no matching stub, returning default `null` for reference type. | Check strictness, signature/arguments, and stubs first; do not rush to `lenient`. |
| JUnit assertion failure | Business output/value differs from expected. | Check SUT code, setup, and contract, not just Mockito. |

`PotentialStubbingProblem` is an **investigative signal**, not absolute proof that the SUT is broken. The test may have been set up wrongly, the mock may have been misused, or a valid stubbing intent may need to be expressed differently.

## 15. Lifecycle traps that make errors hard to reproduce

### 15.1. Stubs in `@BeforeEach` for all scenarios

A "convenient" setup:

```java
@BeforeEach
void setup() {
    sut = new CheckoutQuoteService(rules);
    when(rules.rateFor("VIP", "BOOK"))
            .thenReturn(new BigDecimal("0.10"));
}
```

can create an unused stub in validation tests or the `REGULAR` branch. When using strict stubbing, keep `@BeforeEach` mainly for creating **fixtures**, while placing scenario data and stubbing inside each `@Test`.

### 15.2. Uncontrolled shared mocks via `static` or `@TestInstance(PER_CLASS)`

Mockito mocks have state: stubbings, invocation history, and verification metadata. Using `static` mocks or sharing mutable test fixtures across tests can make runs order-dependent. With `MockitoExtension` and default JUnit 5, tests normally get a fresh instance per method; preserve that independent model.

Do not use `reset(mock)` to "clean" history because it can wipe out evidence of a bug or needed setup. If a single test truly needs multiple phases, design the state and expectations of each phase explicitly rather than resetting casually.

### 15.3. Interactions happening before the test thinks it started

An SUT constructor or a complex `@BeforeEach` can call a mock before the Act step. Depending on setup, that call can consume or skew stubbing. Keep SUT constructors simple when possible and know **exactly which stage calls each dependency**.

### 15.4. Unfinished asynchronous tests

If the SUT calls a mock from a worker thread after the JUnit test has already finished, strictness/verification checks can run at the wrong time or produce intermittent errors. Wait for completion with `CompletableFuture.join()` or a deterministic synchronization mechanism, not by guessing with `Thread.sleep(...)`. Mockito does not guarantee thread-safety when multiple threads concurrently mutate the same mock.

### 15.5. Overlapping stubs and overwrites

If multiple test helpers configure the same method with overlapping matcher ranges, the stub that fires may not be what you expect. Keep stubbing close to the test and avoid "configure every case" shared helpers. Fewer broad stubs and matchers make mismatches much easier to diagnose.

## 16. A practical debugging workflow without turning off strictness

Suppose you hit an error while testing quotes.

**Step 1 — Write down the actual invocation and the stubbing.**

```text
SUT calls:  rateFor("VIP", "BOOK")
Test stubs: rateFor("vip", "BOOK")
```

**Step 2 — Check the normalization code.** If `tier.strip().toUpperCase(Locale.ROOT)` is the contract, the right stub value is `"VIP"`. If not, fix the SUT.

**Step 3 — Fix the exact boundary.**

```java
when(rules.rateFor("VIP", "BOOK"))
        .thenReturn(new BigDecimal("0.10"));
```

**Step 4 — Assert business output**, rather than just seeing the exception disappear.

```java
Quote result = sut.quote("ORD-71", " vip ", "BOOK",
        new BigDecimal("200.00"));

assertEquals(new BigDecimal("180.00"), result.total());
```

**Step 5 — Verify the interaction to the necessary extent**, if passing the normalized tier is an important requirement.

```java
verify(rules).rateFor("VIP", "BOOK");
```

**Step 6 — Check for remaining unused or overlapping stubs.** If there is a stub for `REGULAR` yet the test does not run that branch, remove it or move it to a separate test.

**Step 7 — Only if this is an intentional mismatch with a sound reason**, consider `doReturn`/`willReturn`, contract-aligned matchers, or narrow lenient. Document why instead of disabling strictness on the whole class.

### Decision flowchart

```mermaid
flowchart TD
    A[PotentialStubbingProblem appears] --> B[Read actual invocation + stub]
    B --> C{Did SUT pass args per contract?}
    C -->|No| D[Fix SUT / validation / mapping]
    C -->|Yes| E{Did stub describe the right input?}
    E -->|No| F[Fix stub data or matcher]
    E -->|Yes| G{Multiple when calls on same method?}
    G -->|Yes| H[Use doReturn / willReturn, check overlapping stubs]
    G -->|No| I{Intentional mismatch with explanation?}
    I -->|Yes| J[Consider lenient on one stub]
    I -->|No| K[Check overloads, null, equality, lifecycle]
    D --> L[Re-run SUT behavior and assert result]
    F --> L
    H --> L
    J --> L
    K --> L
```

## 17. Do not use strictness to replace business testing

Strict stubbing can detect **inconsistent test setup**, yet it does not know business correctness on its own.

For example, if a test accidentally stubs a 50% rate for `VIP` and the SUT calls that exact stub, strictness can be completely satisfied. Only **assertions on the total amount per requirements** know that a 50% discount is wrong.

Conversely, if a test stubs `rateFor("VIP", "BOOK")` yet the SUT calls `rateFor("VIP", "PEN")`, strictness can flag the mismatch first. Still, the test must verify that the total, error, or payment command is right after fixing the code.

### Relationship to other test doubles

- **Mock/stub:** suitable when controlling responses by input and needing to catch wrong-argument calls.
- **Fake:** suitable when a dependency has simple read/write state; asserting state is often clearer than creating many overlapping stubs.
- **Spy:** can run the real method during stubbing with `when(spy.method())`; with spies, consider `doReturn`/`doThrow` to avoid real execution during Arrange.
- **ArgumentMatcher:** helps define valid input sets for a stub, though overly broad matchers can mask mismatches.
- **ArgumentCaptor:** used when inspecting the actual request the SUT sent after `verify`, not a tool to bypass strictness.
- **`verifyNoInteractions`/`never()`:** checks forbidden side effects. They complement strict stubbing while asking a different question: *was it called or not*, not *did a stub match*.

For systems open to refactoring, prioritize **asserting outputs**, verifying interactions **at business boundaries**, and keeping stubbing just specific enough. Do not turn tests into checklists of every internal helper or call order.

## 18. Anti-patterns to avoid

**Anti-pattern 1: Turning every matcher into `any()` so mismatches vanish.**

Tests can pass even if the SUT sends the wrong tier or SKU. Widen matchers only when **the contract allows it**.

**Anti-pattern 2: Putting `@MockitoSettings(strictness = Strictness.LENIENT)` on the whole class for one test.**

It weakens stubbing-error detection in all other tests. Prefer fixing setup or using local, documented lenient.

**Anti-pattern 3: Building a large stub set in `@BeforeEach`.**

Error-branch or alternative-branch tests rarely use all of them; strictness will report unused stubs. Stub per scenario.

**Anti-pattern 4: Changing the SUT to call the mock the way the test wants without checking requirements.**

Tests can also be wrong. Use the business contract and agreed behavior as the source of truth.

**Anti-pattern 5: Using `reset` to erase traces of unwanted invocations.**

Reset wipes stubbing and mock history; it does not prove the SUT behaved rightly. Create independent mocks per test and fix the root cause.

**Anti-pattern 6: Treating `PotentialStubbingProblem` and `UnnecessaryStubbingException` as the same thing.**

One concerns an invocation with mismatched parameters; the other concerns an unused stub. Both can originate from the same broken test, yet their investigation paths differ.

**Anti-pattern 7: Calling `when(...)` repeatedly for the same method without noticing Java evaluates the call.**

When declaring multiple branches, consider `doReturn`/`willReturn` to separate stubbing from ordinary invocation.

**Anti-pattern 8: Tests that only exercise Mockito without calling the SUT.**

```java
when(rules.rateFor("VIP", "BOOK"))
        .thenReturn(new BigDecimal("0.10"));

// No SUT Act step yet: zero business evidence.
```

Run the real SUT, assert outputs, then check meaningful interactions. Under strict mode, unused stubs can also be flagged.

## 19. Checklist before marking a test fixed

1. **Read the exact exception and when it was thrown.** Do not confuse mismatches with unused stubs.
2. **Compare the actual invocation against the stub**: method, each argument, type, `null`, overload.
3. **Identify the business contract** for data crossing the dependency.
4. **Check normalization**: `trim`/`strip`, uppercase/lowercase, locale, ID format.
5. **Check equality**: `String`, `BigDecimal` scale, DTO `equals`, arrays/varargs.
6. **Check matchers**: do `eq`/`anyString`/`nullable`/`argThat` match the allowed freedom?
7. **Confirm the SUT uses the exact injected mock**, not an uncontrolled real dependency it created itself.
8. **Avoid excess stubs in `@BeforeEach`**, especially for validation or error branches.
9. **If multiple stubs are needed on the same method**, consider `doReturn` or `BDDMockito.willReturn`.
10. **If return data varies simply by input**, consider a short `Answer` or a suitable fake.
11. **Do not use lenient to hide real bugs**; if needed, choose the narrowest scope and state why.
12. **Call the SUT and assert results/exceptions**, not merely check that the Mockito error went away.
13. **Verify necessary effects**, avoiding locking down every implementation detail.
14. **Keep mocks separate per test** and wait for async work to finish before concluding.
15. **Keep strictness as a quality aid**, not a goal higher than the business contract.

## 20. Self-check questions

**1. A test stubs `rateFor("vip", "BOOK")` yet the SUT calls `rateFor("VIP", "BOOK")`. Why can `PotentialStubbingProblem` appear?**  
Because Mockito sees an invocation of the same method with arguments different from the stubbing. Under strict stubs, this signals a possible setup mistake or SUT bug. Check whether uppercasing belongs to the contract.

**2. Why should you not immediately change it to `rateFor(anyString(), anyString())`?**  
Because overly broad matchers can hide the SUT sending the wrong tier or SKU. Only widen conditions when business requirements genuinely permit multiple values.

**3. How does `UnnecessaryStubbingException` differ from `PotentialStubbingProblem`?**  
`UnnecessaryStubbingException` usually reports an unused stub at the end of a test; `PotentialStubbingProblem` usually warns early about a call whose parameters diverge from a stub.

**4. A test has two branches `VIP` and `REGULAR` for the same method; which syntax should you consider if the second `when(...)` causes trouble?**  
Use `doReturn(...).when(mock).method(...)` or `BDDMockito.willReturn(...).given(mock).method(...)` so the mock call is not evaluated inside `when(...)`'s argument.

**5. A shared stub in `@BeforeEach` goes unused in an invalid-input test. What should you do?**  
Move the stubbing into the tests that need it, or remove it if superfluous. Do not turn off strictness for the whole class just because a fixture is too broad.

**6. What does `lenient().when(...)` help with, and what is the trade-off?**  
It relaxes strict stubbing checks for that specific stub, which can suit an intentional case. Yet it can also mask mismatches and unused stubbing; prefer fixing setup to match the contract.

**7. Why might `new BigDecimal("10.0")` and `new BigDecimal("10.00")` fail to match `eq(...)`?**  
Because `BigDecimal.equals` considers scale as well. If only numeric value equality is needed, use `compareTo` inside a null-safe matcher.

**8. If the SUT calls overload `find(Integer)` while the test stubs `find(int)`, can strictness auto-fix it?**  
No. Java selects overloads at compile time. Inspect argument types and stub the right method; you may see an unused stub or default behavior rather than necessarily getting `PotentialStubbingProblem`.

**9. Is a used stub with no mismatch enough to prove pricing calculation is right?**  
No. It only shows the dependency returned configured data. Independent assertions on totals, exceptions, or state produced by the real SUT are still required.

**10. When should `STRICT_STUBS` be kept?**  
By default in most modern JUnit 5 + Mockito tests. It helps catch inconsistent setup and excess stubbing early.

**11. A test creates two stubs yet only invokes the `VIP` branch. What error can appear?**  
The `REGULAR` stub can be treated as unused and cause `UnnecessaryStubbingException` when the strict session finishes. Create stubs only for tested branches, or actually invoke and assert both branches.

**12. Does Mockito guarantee that every mismatch throws `PotentialStubbingProblem` in all circumstances?**  
No. Detection depends on context, heuristics, how mocks are created, and strictness settings. Therefore check business results and the right mock instances rather than relying on one exception type to catch all mistakes.

**Conclusion:** `PotentialStubbingProblem` is a warning that **Mockito saw a call that may not match the parameters you used when stubbing**. Inspect the actual invocation, check the data contract, and fix the SUT or the stub/matcher accordingly; use `doReturn` or `willReturn` when declaring multiple behaviors for the same method, and use `lenient()` locally only when genuinely needed. Combining strict stubbing with assertions on the **real SUT**, well-placed mocks/fakes at boundaries, and proportional verification produces Java unit tests that are accurate, easy to understand, and resilient to refactoring.
