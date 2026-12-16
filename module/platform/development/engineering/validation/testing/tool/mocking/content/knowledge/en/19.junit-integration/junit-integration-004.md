# `@ParameterizedTest` with Per-Data-Set Mock Behavior

## 1. Why Do Parameterized Tests Need Per-Invocation Mock Configuration?

A business method often has to apply the same rule across many input sets: basic, silver, and gold customers; small orders, large orders, or boundary values. Writing a separate `@Test` method for every input set can repeat the same setup and assertion steps.

JUnit Jupiter provides `@ParameterizedTest` to **run the same test method multiple times**, each time with its own row of data. When the SUT depends on a repository, service gateway, or external API, you must also decide **what the mock should return or throw on each invocation**.

The core point of this lesson in the **JUnit Integration** chapter:

> Each input data set is an independent test scenario. Declare appropriate stubbing **only inside that invocation**; never carry mock responses, invocations, or state from one run into the next.

For example, the same `quote(customerId, subtotalVnd)` method might require:

| Data Set | Mocked Dependency Response | Expected SUT Outcome |
| --- | --- | --- |
| Basic customer | `tierOf("U-BASIC") → BASIC` | No discount |
| Silver customer | `tierOf("U-SILVER") → SILVER` | 10% discount |
| Gold customer | `tierOf("U-GOLD") → GOLD` | 20% discount |
| Repository returns invalid data | `tierOf(...) → null` | SUT rejects response |
| Repository fails | `tierOf(...)` throws exception | SUT propagates/reports error per contract |

**Expected results** must come from business requirements, not be recomputed using the very algorithm under test. In this lesson, expected totals are written as **concrete numbers** in the data source.

After this lesson, you will be able to:

1. Combine `@ParameterizedTest`, `@MethodSource`, and `Arguments` with `MockitoExtension`.
2. Use `thenReturn(...)` and `thenThrow(...)` per row without unused stubs.
3. Understand the lifecycle of `@Mock` and `@BeforeEach` across parameterized test invocations.
4. Separate success scenarios, dependency failures, and invalid inputs.
5. Use `verify(...)` only when interactions matter and avoid brittle tests when refactoring.

## 2. How Does a Parameterized Test Actually Run?

Suppose a data source provides three rows A, B, and C:

```mermaid
flowchart TD
    A["@MethodSource provides rows A, B, C"] --> B["Run A: separate @BeforeEach and mocks"]
    A --> C["Run B: separate @BeforeEach and mocks"]
    A --> D["Run C: separate @BeforeEach and mocks"]
    B --> E["Stub A → Act A → Assert A → teardown"]
    C --> F["Stub B → Act B → Assert B → teardown"]
    D --> G["Stub C → Act C → Assert C → teardown"]
```

Under JUnit Jupiter's default `@TestInstance(PER_METHOD)` lifecycle, each parameterized test invocation runs like an individual test: lifecycle callbacks execute per invocation, JUnit creates a new test instance, and `MockitoExtension` prepares mocks per invocation. Thus, one failing row **cannot leave behind invocations or stubbings** that alter the next row.

Each piece has a distinct role:

| Component | Purpose |
| --- | --- |
| `@ParameterizedTest` | Marks a method to run multiple times with JUnit-supplied parameters |
| `@MethodSource("cases")` | Supplies multiple data sets from a factory method |
| `Stream<Arguments>` | Each element describes the values for one invocation |
| `@ExtendWith(MockitoExtension.class)` | Prepares and manages mocks/strict stubbing across the lifecycle |
| `@Mock` | Collaborator field for Mockito to replace with a mock |
| `@BeforeEach` | Creates the SUT for **each invocation**, avoiding carried-over state |
| `when(...).thenReturn(...)` | Configures the mock response for the current row |
| `assertEquals(...)` | Verifies the business result |
| `verify(...)` | Verifies actual interactions when required by the contract |

The `@MethodSource` provider method is usually `static`, unless the test class uses the `PER_CLASS` lifecycle. It should only construct **test data**, without accessing `@Mock` fields or trying to configure Mockito during argument creation.

## 3. Minimal Configuration for JUnit and Mockito

The examples below use **Java 17, JUnit Jupiter 5, and Mockito 5**. The project needs dependencies for JUnit Jupiter API/engine, the params module, and the Mockito extension:

```text
JUnit Jupiter:
  org.junit.jupiter:junit-jupiter
  org.junit.jupiter:junit-jupiter-params
Mockito:
  org.mockito:mockito-core
  org.mockito:mockito-junit-jupiter
```

If using Gradle with project-managed versions, ensure `testImplementation` declares the corresponding dependencies and the `test` task uses the JUnit Platform:

```groovy
test {
    useJUnitPlatform()
}
```

This is an **illustrative Gradle Groovy DSL snippet for test configuration**, not a complete build file. Dependency versions must match the Java/Mockito/JUnit versions in your codebase; do not arbitrarily copy a version number from another example.

## 4. Designing the SUT: Quoting by Customer Tier

To focus on each row having **its own mock behavior**, let's create a small SUT without any real database or external service.

Assumed business rules:

- `customerId` must be non-`null` and not empty/blank.
- `subtotalVnd` must be positive.
- The SUT asks `CustomerTierDirectory` for the customer's current tier.
- Tier `BASIC` gives 0% off, `SILVER` gives 10% off, and `GOLD` gives 20% off.
- The discount is calculated with integer division, **truncating fractional VND**, then subtracted from the subtotal.
- If the directory returns `null`, the SUT throws `IllegalStateException`.
- If the directory throws an error, this example **does not swallow it**; the SUT lets the exception propagate to the caller.

### 4.1. Enum and collaborator

Place these two declarations into separate files under `src/main/java/com/example/discount/`:

```java
// CustomerTier.java
package com.example.discount;

public enum CustomerTier {
    BASIC,
    SILVER,
    GOLD
}
```

```java
// CustomerTierDirectory.java
package com.example.discount;

public interface CustomerTierDirectory {
    CustomerTier tierOf(String customerId);
}
```

`CustomerTierDirectory` is the SUT's external dependency. In unit tests, Mockito acts as a **stub** returning a tier per customer via `when(...).thenReturn(...)`; when needed, we can also simulate directory errors with `thenThrow(...)`.

### 4.2. Real business class

Place `src/main/java/com/example/discount/DiscountQuoteService.java`:

```java
package com.example.discount;

import java.util.Objects;

public final class DiscountQuoteService {
    private final CustomerTierDirectory directory;

    public DiscountQuoteService(CustomerTierDirectory directory) {
        this.directory = Objects.requireNonNull(directory, "directory");
    }

    public long payableVnd(String customerId, long subtotalVnd) {
        if (customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException("customerId is required");
        }
        if (subtotalVnd <= 0) {
            throw new IllegalArgumentException("subtotal must be positive");
        }

        CustomerTier tier = directory.tierOf(customerId);
        if (tier == null) {
            throw new IllegalStateException("tier lookup returned null");
        }

        int percent = switch (tier) {
            case BASIC -> 0;
            case SILVER -> 10;
            case GOLD -> 20;
        };

        long discountVnd =
                Math.multiplyExact(subtotalVnd, percent) / 100;
        return Math.subtractExact(subtotalVnd, discountVnd);
    }
}
```

`Math.multiplyExact(...)` helps signal an error if multiplication exceeds `long` range, rather than silently overflowing. In this example, expected VND values are determined independently from the rule table. Because discount logic lives inside the SUT, **do not use `thenAnswer(...)` to reimplement the discount algorithm inside the mock**.

## 5. Complete Parameterized Test: Each Row Has Its Own `thenReturn`

Create `src/test/java/com/example/discount/DiscountQuoteServiceTest.java`:

```java
package com.example.discount;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;
import org.junit.jupiter.params.provider.NullAndEmptySource;
import org.junit.jupiter.params.provider.ValueSource;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import java.util.stream.Stream;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class DiscountQuoteServiceTest {
    @Mock CustomerTierDirectory directory;

    private DiscountQuoteService service;

    @BeforeEach
    void setUp() {
        // @BeforeEach runs for EACH @ParameterizedTest invocation.
        service = new DiscountQuoteService(directory);
    }

    static Stream<Arguments> discountCases() {
        return Stream.of(
                Arguments.of(
                        "BASIC keeps full total",
                        "U-BASIC", 200_000L,
                        CustomerTier.BASIC, 200_000L),
                Arguments.of(
                        "SILVER gets 10% off",
                        "U-SILVER", 300_000L,
                        CustomerTier.SILVER, 270_000L),
                Arguments.of(
                        "GOLD gets 20% off",
                        "U-GOLD", 250_000L,
                        CustomerTier.GOLD, 200_000L),
                Arguments.of(
                        "GOLD truncates fractional VND",
                        "U-GOLD-EDGE", 199_999L,
                        CustomerTier.GOLD, 160_000L),
                Arguments.of(
                        "SILVER with odd subtotal",
                        "U-SILVER-EDGE", 100_001L,
                        CustomerTier.SILVER, 90_001L)
        );
    }

    @ParameterizedTest(name = "[{index}] {0}")
    @MethodSource("discountCases")
    void calculatesTotalUsingTierReturnedForThisCase(
            String caseName,
            String customerId,
            long subtotalVnd,
            CustomerTier tier,
            long expectedVnd) {

        // Arrange: stub ONLY for the current data set.
        when(directory.tierOf(customerId)).thenReturn(tier);

        // Act: SUT runs real discount calculation logic.
        long actualVnd = service.payableVnd(customerId, subtotalVnd);

        // Assert: expected is independent data, not recomputed via SUT logic.
        assertEquals(expectedVnd, actualVnd, caseName);

        // Since identifying the right customer is an important requirement,
        // we can verify the ID passed to the directory.
        verify(directory).tierOf(customerId);
    }

    @ParameterizedTest(name = "[{index}] subtotal={0}")
    @ValueSource(longs = {0L, -1L, -50L})
    void rejectsNonPositiveSubtotalWithoutConsultingDirectory(
            long subtotalVnd) {

        assertThrows(IllegalArgumentException.class,
                () -> service.payableVnd("U-BASIC", subtotalVnd));
        verifyNoInteractions(directory);
    }

    @ParameterizedTest
    @NullAndEmptySource
    @ValueSource(strings = {" ", "\t"})
    void rejectsBlankCustomerIdWithoutConsultingDirectory(
            String customerId) {

        assertThrows(IllegalArgumentException.class,
                () -> service.payableVnd(customerId, 200_000L));
        verifyNoInteractions(directory);
    }

    @Test
    void rejectsMissingTierReturnedByDirectory() {
        when(directory.tierOf("U-NO-TIER")).thenReturn(null);

        assertThrows(IllegalStateException.class,
                () -> service.payableVnd("U-NO-TIER", 200_000L));
    }
}
```

Precomputed expectations for each row:

| Row | Subtotal | Tier Returned by Mock | Expected Discount | Result to Assert |
| --- | ---: | --- | ---: | ---: |
| BASIC | 200,000 | BASIC | 0 | 200,000 |
| SILVER | 300,000 | SILVER | 30,000 | 270,000 |
| GOLD | 250,000 | GOLD | 50,000 | 200,000 |
| GOLD — boundary | 199,999 | GOLD | 39,999 | 160,000 |
| SILVER — boundary | 100,001 | SILVER | 10,000 | 90,001 |

**Why place mock configuration inside the test method rather than `discountCases()`?** The data source only expresses **inputs, desired mock responses, and expected outputs**. Each invocation stubs the exact `customerId` it uses, runs the SUT, and asserts. That keeps scenarios independent while letting Mockito detect mismatches and unused stubs.

`caseName` is only used to name the invocation and enrich the assertion message; it does not need to be passed to any collaborator. An invocation name such as `[3] GOLD gets 20% off` makes it easy to spot the failing row when JUnit reports a red test.

## 6. How Can Different Mock Behaviors Be Simulated?

Not every data set has to use `thenReturn(...)`. When a dependency can return a value, return `null`, or throw an exception, you can model the response kind as an enum to keep focus on selecting **per-invocation behavior**.

### 6.1. Using `@MethodSource` to choose `thenReturn` or `thenThrow`

This is an **extension** to the test class in Section 5; insert the enum, data provider method, and test method inside that class:

```java
enum LookupOutcome {
    RETURNS_NULL,
    THROWS_EXCEPTION
}

static Stream<Arguments> failingLookupCases() {
    return Stream.of(
            Arguments.of(
                    "directory returns null",
                    "U-MISSING", LookupOutcome.RETURNS_NULL),
            Arguments.of(
                    "directory fails with connection error",
                    "U-OFFLINE", LookupOutcome.THROWS_EXCEPTION)
    );
}

@ParameterizedTest(name = "[{index}] {0}")
@MethodSource("failingLookupCases")
void reportsInvalidOrFailedTierLookup(
        String caseName,
        String customerId,
        LookupOutcome outcome) {

    if (outcome == LookupOutcome.RETURNS_NULL) {
        when(directory.tierOf(customerId)).thenReturn(null);
    } else {
        when(directory.tierOf(customerId))
                .thenThrow(new IllegalStateException(
                        "Tier directory unavailable"));
    }

    assertThrows(IllegalStateException.class,
            () -> service.payableVnd(customerId, 200_000L),
            caseName);

    verify(directory).tierOf(customerId);
}
```

For the first row, the real `payableVnd(...)` method detects the `null` tier itself and throws `IllegalStateException`. For the second row, the exception is thrown by the mock when the SUT calls the directory and propagates to the caller.

Both scenarios expect the same **exception type**, yet the **origin of the error differs**. If future business requirements specify wrapping infrastructure exceptions into a dedicated error type, split them into two tests or update the expected exception to match the contract. Do not cram too many unrelated error types into one giant switch just to reduce test method count.

### 6.2. No stubbing needed when the SUT stops before the dependency

In the two parameterized tests checking blank IDs and non-positive subtotals, we **declare no stubbing at all**. By SUT rules, validation happens before querying the directory.

```java
assertThrows(IllegalArgumentException.class,
        () -> service.payableVnd(" ", 100_000L));
verifyNoInteractions(directory);
```

If you put `when(directory.tierOf(...)).thenReturn(...)` inside `@BeforeEach`, validation invocations will not use that stub; with `MockitoExtension` and default strict mode, tests can fail with `UnnecessaryStubbingException`. **Removing unnecessary stubs is the right fix**, not enabling `lenient()` for the whole suite.

## 7. An Alternative: `@CsvSource` for Simple Data Rows

When all parameters are literals easily represented in CSV, `@CsvSource` can be used. JUnit Jupiter automatically converts tier strings to enum constants:

```java
import org.junit.jupiter.params.provider.CsvSource;

@ParameterizedTest(name = "[{index}] {0} subtotal={1}")
@CsvSource({
        "U-BASIC, 200000, BASIC, 200000",
        "U-SILVER, 300000, SILVER, 270000",
        "U-GOLD, 250000, GOLD, 200000"
})
void quotesWithCsvSource(
        String customerId,
        long subtotalVnd,
        CustomerTier tier,
        long expectedVnd) {

    when(directory.tierOf(customerId)).thenReturn(tier);
    assertEquals(expectedVnd,
            service.payableVnd(customerId, subtotalVnd));
}
```

This snippet is an **alternative style** to the method in Section 5 (placed inside the class with `@Mock directory` and `service` from `@BeforeEach`), not a requirement to duplicate the entire test matrix.

Comparing data source choices:

| Source | Strengths | Best Suited When |
| --- | --- | --- |
| `@CsvSource` | Concise, readable for simple literals | Strings, numbers, enums, and basic expected values |
| `@ValueSource` | Short for a single primitive/String parameter | Invalid quantities, a list of IDs |
| `@NullAndEmptySource` | Covers `null`/empty for supported types | Validation of String/collection fields |
| `@MethodSource` | Can construct enums, objects, and multi-column complex data | Multiple data sets, varying mock behaviors, diverse expectations |

Note that `@CsvSource` follows CSV parsing rules for quotes, commas, and empty values; if data contains many special strings or complex objects, `@MethodSource` is usually clearer and safer.

## 8. Mock Lifecycle Across Parameterized Test Invocations

### 8.1. `MockitoExtension` and `@BeforeEach` run per invocation

With standard setup:

```java
@ExtendWith(MockitoExtension.class)
class DiscountQuoteServiceTest {
    @Mock CustomerTierDirectory directory;
    DiscountQuoteService service;

    @BeforeEach
    void setUp() {
        service = new DiscountQuoteService(directory);
    }
}
```

JUnit invokes `setUp()` for **each execution** of `@ParameterizedTest`. `MockitoExtension` manages mock initialization/cleanup for that invocation. Normally, invocations do not share stubbings or invocation histories with each other.

Avoid writing:

```java
static CustomerTierDirectory sharedDirectory =
        Mockito.mock(CustomerTierDirectory.class);
```

and having parameterized test invocations share a static mock while repeatedly overwriting `when(...)`. That is especially hazardous when JUnit runs in parallel: invocations can collide on stubbing, invocations, and verification.

If the test class is configured with `@TestInstance(PER_CLASS)`, the **test instance is reused**, so regular class fields may hold state across invocations. `MockitoExtension` still runs lifecycle callbacks per invocation, but do not assume every field resets itself automatically. Avoid keeping a shared SUT or mutable list without reinitializing it.

### 8.2. No need for `Mockito.reset(...)` before each row

A confusing reflex is:

```java
// Unnecessary in the pattern using MockitoExtension and per-method lifecycle.
reset(directory);
```

Instead of resetting a reused mock, keep each invocation independent through test lifecycle design. `reset(...)` can erase stubbings/interactions you intended to check and obscure state-sharing problems. If forced to share an instance due to another framework, manage ownership and synchronization transparently; with normal JUnit Jupiter tests, avoid it.

### 8.3. Strict stubbing checks each invocation, not the whole table together

When using `MockitoExtension` (typically in `STRICT_STUBS` mode), a single row with an unused stub can be flagged as an error. Even if four other rows pass, the **specific failing invocation gets its own name/arguments** in the report.

For instance, if row A supplies `U-GOLD` but a bug causes the SUT to call `tierOf("U-SILVER")`, exact stubbing will mismatch and fail the test. Do not switch to `anyString()` just to make all rows pass; passing the **right customerId** is an important business boundary here.

## 9. Using `verify(...)` Just Enough

In the success test, the most important assertion is:

```java
assertEquals(expectedVnd,
        service.payableVnd(customerId, subtotalVnd));
```

We can add:

```java
verify(directory).tierOf(customerId);
```

to confirm the SUT queries the **right customer ID being quoted**; this is a meaningful interaction because fetching another customer's tier is a business bug. However, do not automatically add:

```java
verifyNoMoreInteractions(directory);
```

for every row if the contract does not forbid future metadata lookups or cache checks. `verifyNoMoreInteractions` couples tests more tightly to internal call structure.

`verifyNoInteractions(directory)` in invalid-input invocations serves a different purpose: the contract mandates **rejecting before accessing the dependency**. Thus, verifying zero interactions is kept intentionally.

Do not write `verify(directory, times(1))` merely because there was a `thenReturn`; **stubbing is not a verification**. `verify(mock).method(...)` already implies one invocation by default when call count truly belongs to the contract.

## 10. Avoiding Anti-Patterns in Parameterized Tests with Mocks

| Anti-Pattern | Why It Is Risky | Better Approach |
| --- | --- | --- |
| Stubbing all customer tiers in `@BeforeEach` | Many invocations do not use the remaining stubs | Stub only the tier belonging to the current row |
| Creating a `static` mock shared across all rows | Mixes stubbings/invocations and causes races in parallel runs | `@Mock` with `MockitoExtension` per invocation |
| Calling `Mockito.reset(...)` at start/end of each row | Masks misconfiguration and obscures lifecycle | Create a fresh fixture each time |
| Creating mocks / calling `thenReturn` inside `@MethodSource` | Data factory mixes data prep with side effects and breaks lifecycle guarantees | Method source returns data only; stub inside test method |
| Computing `expected` with the same formula as the SUT | May duplicate bugs while tests stay green | Store concrete expected values derived from requirements |
| Using `anyString()` for all rows even when ID matters | Hides passing the wrong `customerId` | Stub with the row's actual `customerId` |
| Packing success, exceptions, and validation into a giant switch | Hard-to-read test method and unclear failure diagnostics | Group by contract; use separate method sources |
| Switching all stubbing to `lenient()` | Suppresses warnings about unused/mismatched stubs | Fix setup; use leniency only with justification |
| `verifyNoMoreInteractions` on every mock and every row | Tests turn red on refactors that preserve behavior | Verify only meaningful interactions |
| Assuming row order builds workflow state | A parameterized test is not a stateful workflow | Each row prepares its own data and asserts independently |
| Unclear invocation names | Test reports only show indices, making diagnosis hard | Use `@ParameterizedTest(name=...)` and row labels |

### Distinguishing single-behavior tests from multi-behavior tests

A good `@ParameterizedTest` shares the same assertion structure while varying inputs or mock responses. If one row needs a value assertion, another needs `assertThrows`, and a third needs an `ArgumentCaptor` with a completely different structure, those are likely **three different behaviors**, which should be split into separate parameterized tests or `@Test` methods.

Having fewer test methods **is not a goal in itself**. The goal is reducing duplication while describing behavior independently, clearly, and diagnostically.

## 11. Handling Edge Cases and Multi-Variant Data Sources

### 11.1. Covering all tiers and rounding boundaries

The `GOLD` row with subtotal `199_999L` is a valuable boundary test: by truncating fractional VND, the discount is `39_999` and the payable total is `160_000`. If the code accidentally rounds *up*, this test catches the 1 VND discrepancy.

For very large amounts, `Math.multiplyExact` can throw `ArithmeticException`. You can add a dedicated test if product policy mandates a specific error message on overflow. Do not bundle overflow cases into the "successful total calculation" group just to reuse a data source.

### 11.2. Complex data benefits from a record or case object

When data has many columns, you can group them into a record:

```java
record DiscountCase(
        String label,
        String customerId,
        long subtotalVnd,
        CustomerTier tierToReturn,
        long expectedTotalVnd) {}
```

Then `@MethodSource` can return `Stream<DiscountCase>` for a single parameter `DiscountCase scenario`, and the test method reads fields by name. With only five columns in our example, `Stream<Arguments>` is already clear; a record pays off when column counts grow or multiple test suites reuse the same data structure.

When using a record, treat it strictly as **immutable test data**; never attach mocks or mutable caches inside a record and share them across invocations.

### 11.3. Mock throwing exceptions driven by data

When testing multiple error messages from a collaborator, `thenThrow(new IllegalStateException(...))` can be placed right inside the test method for that row. Each invocation should instantiate its own exception rather than reusing a single mutable exception object/stack trace from an earlier run if diagnostics require isolation.

If the SUT defines a retry policy, add substantiated call-count expectations and explicit response sequences. However, **do not assert retry iteration counts** solely because the current implementation uses a loop; that can make tests brittle during optimization.

## 12. Practice Exercises

1. **Build a three-tier matrix.** Write a `@MethodSource` returning three rows for `BASIC`/`SILVER`/`GOLD`, each with ID, subtotal, mock tier, and expected total. Use `thenReturn(tier)` inside the test method so each row has its own stubbing.
2. **Add a boundary condition.** Add `GOLD, 199_999L → 160_000L`; intentionally change the SUT to round up and see which row catches the bug.
3. **Test a wrong `customerId`.** Stub `U-GOLD` accurately, then alter the SUT to always call `tierOf("U-BASIC")`. Observe the outcome and explain why you should not switch the matcher to `anyString()` to hide the bug.
4. **Failing collaborator scenarios.** Use a `@MethodSource` for two rows: returning `null` and `thenThrow(...)`. Describe what is similar and what differs between a SUT-detected error and a dependency-thrown error.
5. **Validation without mocks.** Use `@NullAndEmptySource` and `@ValueSource(strings={" "})` to verify null/empty/blank IDs are rejected before querying the directory. Do not stub in those invocations; use `verifyNoInteractions` where the rule requires it.
6. **Fix shared setup.** Put `when(directory.tierOf("U-GOLD")).thenReturn(GOLD)` in `@BeforeEach` and run all invocations. Explain the `UnnecessaryStubbingException` warning; fix it by moving the stub into the test method.
7. **Choose the data source.** Rewrite the three success rows using `@CsvSource`, and explain why `@MethodSource` remains preferable for groups involving outcome enums, exceptions, or complex objects.
8. **Safe refactor check.** Change how the SUT computes the discount rate while preserving outputs and the tier-lookup contract. Identify which `verify(...)` calls truly need to stay.

### Pre-completion checklist

- [ ] I distinguish a test method from **each execution** generated by `@ParameterizedTest`.
- [ ] I keep `@MethodSource` strictly for data, configuring no mocks inside it.
- [ ] I use `@Mock` and `MockitoExtension` to create independent mocks aligned with the test lifecycle.
- [ ] I declare `thenReturn/thenThrow` for the **current row**, without stubbing all scenarios in `@BeforeEach`.
- [ ] I set expected values independently of the algorithm under test.
- [ ] I use `@NullAndEmptySource`/`@ValueSource` for validation and do not stub uncalled dependencies.
- [ ] I understand why strict stubs can flag a single failing invocation.
- [ ] I do not use `reset`, shared static mocks, or `lenient` to mask poor test design.
- [ ] I verify only contract-level interactions, avoiding checks on every implementation detail.

**Takeaway:** `@ParameterizedTest` is a way to run **one test behavior across many independent data sets**. Combining it with Mockito works best when each invocation has clear mock/lifecycle boundaries, stubs responses specifically for its own row, derives expected values independently, and performs just-enough verification. Keeping data sources simple, respecting strict stubbing, and avoiding shared state will keep tests accurate, readable, and resilient to refactoring.
