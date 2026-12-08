# Refactoring Is Changing Structure While Preserving the Behavioral Contract

## 1. Lesson Objectives

In the **Refactoring** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, we explore the core concept of *refactoring*: **improving the internal organization and design of code without intentionally changing the behavior expected by consumers**.

This module aims to **understand the properties that determine whether source code is reliable, understandable, and easy to change**. Code that is easy to change is not just code that runs correctly today: maintainers need to be able to reshape structure, reduce duplication, and adjust responsibility boundaries while remaining confident that the existing contract is protected.

After this lesson, you will be able to:

- Distinguish **refactoring**, **adding features**, **fixing business bugs**, and **performance optimization** by their intent as well as the scope of behavioral change.
- Identify what a **behavioral contract** encompasses beyond return values: inputs, errors, side effects, compatibility, and timing/resource guarantees when required.
- Recognize signals that warrant refactoring and choose small changes that fit actual responsibilities.
- Compare a Java 17 before/after example of extracting a storage fee calculation method while preserving rules and edge-case handling.
- Write contract-based JUnit 5 tests and distinguish regression testing from proving absolute equivalence.
- Execute a controlled refactoring workflow, especially when legacy code lacks a complete specification.

## 2. Practical Definition: Change the Organization, Not the Promise

**Refactoring** is changing the internal structure of software to make it easier to understand, maintain, or extend, **while preserving its external behavior according to a defined contract**.

Examples of changes that *can be refactorings*:

- Renaming an unclear local variable to a name that accurately expresses its meaning.
- Splitting a long computation block into methods with clear responsibilities.
- Consolidating a rule duplicated in multiple places into a shared component.
- Replacing a conditional structure with a more readable model across all supported input cases.
- Moving logic to the right module or a more appropriate dependency direction while preserving the contract used by callers.

What decides whether a change is a refactoring is **not** the number of lines changed or the name of an IDE operation. An *Extract Method* command can still accidentally change validation order, the timing of state reads, or exception handling. In that case, the change fails the "behavior preservation" requirement.

### Distinguishing Types of Changes

| Change Type | Primary Goal | Does the Behavioral Contract Intentionally Change? | Example |
| --- | --- | --- | --- |
| **Refactoring** | Improve internal structure | **No** | Extracting a fee calculation function while keeping the same formula and errors. |
| **Feature addition** | Provide new capabilities or rules | **Yes**, in the relevant area | Adding a surcharge for cold storage. |
| **Bug fix** | Restore correct behavior per requirements | **Possibly**, compared to faulty old code | Changing how free days are handled when they were miscalculated. |
| **Performance optimization** | Reduce time, memory, or I/O | Attempts to preserve functionality; **resource characteristics intentionally change** | Replacing a full sort with a heap when only top K is needed. |
| **API contract change** | Adjust how callers use a component | **Yes** | Changing return types, null rules, or public methods. |

An optimization effort may contain refactoring steps, and a bug fix may also start with refactoring to make the code easier to understand. However, when describing changes to reviewers, you should **separate intent and evidence**: which steps only reorganize code, and which steps intentionally alter behavior.

## 3. What Does a Behavioral Contract Include?

"Preserving behavior" does not mean keeping every statement, every helper call, or every implementation detail identical. You need to ask: **what are consumers of the component entitled to rely on?**

| Aspect | Examples Belonging to the Contract to Preserve | Examples Usually Only Internal Details |
| --- | --- | --- |
| **Valid inputs** | `quantity > 0`, rejecting negative prices | Variable names used to store validated values |
| **Outputs** | Fee in integer VND, formula, and free-tier threshold | How calculations are split into private methods |
| **Errors** | Invalid input rejected; multiplication overflow does not silently produce wrong numbers | Number of stack trace frames created by internal helpers |
| **Side effects** | Recording one transaction, not sending duplicate notifications, not mutating borrowed data | Temporary variable names during calculation |
| **Observable ordering** | Transaction must commit before publishing the confirmation event | Execution order of two pure independent calculations if results are identical |
| **Resource lifecycle** | Caller owns the stream; method does not close a borrowed resource | How internal open/write/close helpers are split when owning a resource |
| **API compatibility** | Signatures, type semantics, serialization, published error codes | Organization of private classes invisible to callers |
| **Concurrency** | No lost updates, no over-reserving inventory quantity | Lock names or helper organization, if guarantees remain intact |
| **Non-functional when committed** | Specified memory budget, timeout, or SLO | Cost of a single helper call without a separate constraint |

Some **observable** behaviors are not necessarily **promises that must stay identical**. For example, debug log text, `HashMap` iteration order, or unpublished error messages can change without breaking the contract. Conversely, if another system parses logs as a protocol or clients rely on specific error codes, those become constraints that must be considered.

**The boundaries to protect must be stated before modifying code.** If requirements are ambiguous, do not assume every accidental output of the old code is correct.

### Equivalence Within a Defined Scope

You can think of two versions `before` and `after` as equivalent **under the contract** if, for every valid input and environmental condition within the promised scope:

1. Output values and critical state carry the same meaning.
2. Error cases and handling conform to the contract.
3. Required side effects or interactions retain their intended meaning and necessary ordering.

Not every application is completely deterministic. For example, two network calls may receive different data depending on timing; in that case, you must protect **the protocol's invariants and commitments**, rather than demanding byte-for-byte identical results regardless of external conditions.

## 4. When Should You Refactor?

Some signals worth examining:

- **Duplicate logic:** the same business rule is copied in multiple places; updating it in one place easily misses others.
- **Long Method:** a single method handles input validation, computation, I/O, format conversion, and state persistence, making it hard to follow.
- **Feature Envy / Message Chain:** a class knows too many internal details of another object.
- **Mixed Responsibilities:** multiple unrelated reasons to change are placed in the same class.
- **Divergent Change / Shotgun Surgery:** a small requirement forces edits across many components, or one component is frequently modified for different groups of requirements.
- **High Coupling / Dependency Cycle:** code depends on the wrong layer, making isolated testing or independent release difficult.
- **Difficult Tests:** having to construct complex objects or depend on network/clock just to test a small rule.

These are **signals to investigate**, not commands to split classes. A long method might describe a cohesive, easy-to-follow algorithm; an orchestrator class is allowed to have multiple dependencies; a small single-use function may not need an abstraction.

Before choosing a technique, answer: **what cost is the current structure causing**, **where does responsibility logically belong**, and **what changes will a consumer of the component see**.

## 5. Java 17 Example: Storage Fee Calculation Rules

Suppose a system has a feature to quote fees for stored goods. Confirmed policy:

1. `storedDays` is **the number of storage days calculated per business convention**, integer and non-negative; **the first 0–3 days are free of storage fees**.
2. From the 4th day onward, each **unit of goods** incurs **1,000 VND per day beyond the free threshold**.
3. `units` must be **greater than 0**.
4. If **priority pickup** is selected (`priorityPickup = true`), add **5,000 VND**, even when the storage fee is 0.
5. The quote returns three amounts: storage fee, priority pickup fee, and total; all units are **integer VND**.
6. Invalid inputs are rejected with `IllegalArgumentException`; arithmetic exceeding `long` limits must throw `ArithmeticException`, without silent overflow.
7. The calculation is synchronous, does not write to the database, does not mutate external state, and performs no rounding.

This example does not yet consider deposits, VAT, partial returns, or shipping fees. The "first 3 days free" rule means `storedDays = 3` still has 0 fee, and `storedDays = 4` begins billing one day.

### Behavior Table to Preserve

| `storedDays` | `units` | `priorityPickup` | Storage Fee | Priority Fee | Total |
| ---: | ---: | :---: | ---: | ---: | ---: |
| 0 | 2 | false | 0 | 0 | 0 |
| 3 | 2 | true | 0 | 5,000 | 5,000 |
| 4 | 2 | false | 2,000 | 0 | 2,000 |
| 5 | 3 | true | 6,000 | 5,000 | 11,000 |
| 8 | 1 | false | 5,000 | 0 | 5,000 |

These examples are **specification-based test oracles**. If both before and after code produce a different number, equivalence alone is not enough: they must also satisfy the business requirements.

### 5.1. Result Type: The Public Part of the Contract

```java
// StorageQuote.java — shared by both versions below.
public record StorageQuote(
        long storageFeeVnd,
        long pickupFeeVnd,
        long totalVnd) {
}
```

`StorageQuote` is the result value. In this example, **the contract of `StoragePricing.quote`** guarantees non-negative amounts and a correct total; the `StorageQuote` constructor itself does not validate invariants if a caller constructs the record directly. When invariants must be protected for **every** `StorageQuote` instance regardless of origin, validation can be placed in the constructor and evaluated as a separate design decision.

### 5.2. Before Refactoring: One Method Containing the Entire Flow

```java
// StoragePricing.java — BEFORE version.
public final class StoragePricing {
    private StoragePricing() {}

    public static StorageQuote quote(
            int storedDays, int units, boolean priorityPickup) {
        if (storedDays < 0) {
            throw new IllegalArgumentException(
                    "storedDays must not be negative");
        }
        if (units <= 0) {
            throw new IllegalArgumentException(
                    "units must be positive");
        }

        long billableDays = Math.max(0L, (long) storedDays - 3L);
        long unitDays = Math.multiplyExact(billableDays, (long) units);
        long storageFeeVnd = Math.multiplyExact(unitDays, 1_000L);
        long pickupFeeVnd = priorityPickup ? 5_000L : 0L;
        long totalVnd = Math.addExact(storageFeeVnd, pickupFeeVnd);

        return new StorageQuote(
                storageFeeVnd, pickupFeeVnd, totalVnd);
    }
}
```

This snippet is **not necessarily bad code**: it is small and has a single clear responsibility. However, if the policy grows to include more fees, or the team needs to inspect calculations separately, steps can be extracted into meaningful private methods. This case is chosen because it makes verifying **behavioral equivalence** straightforward, not because every similar method must be split.

Notice the intentional details:

- `storedDays` is validated **before** `units`. When both are invalid, the first exception matters if validation order is part of the contract or relied upon by callers.
- `storedDays` is cast to `long` before subtracting; `Math.multiplyExact` is then used with `long` operands, avoiding silent `int` multiplication overflow.
- `Math.addExact` is used for the total, rather than addition that could silently overflow.
- The priority fee is added **even when storage is free**; do not accidentally place priority fee logic inside a branch that only handles billable days.

### 5.3. After Refactoring: Naming Behavioral Steps While Keeping the Same Validation Path

This is a **replacement version** for `StoragePricing.java` in section 5.2; **do not** place two classes with the same name in the same package simultaneously.

```java
// StoragePricing.java — AFTER version.
public final class StoragePricing {
    private static final int FREE_DAYS = 3;
    private static final long FEE_PER_UNIT_DAY_VND = 1_000L;
    private static final long PRIORITY_PICKUP_FEE_VND = 5_000L;

    private StoragePricing() {}

    public static StorageQuote quote(
            int storedDays, int units, boolean priorityPickup) {
        if (storedDays < 0) {
            throw new IllegalArgumentException(
                    "storedDays must not be negative");
        }
        if (units <= 0) {
            throw new IllegalArgumentException(
                    "units must be positive");
        }

        long storageFeeVnd = calculateStorageFeeVnd(
                storedDays, units);
        long pickupFeeVnd = calculatePickupFeeVnd(priorityPickup);
        long totalVnd = Math.addExact(storageFeeVnd, pickupFeeVnd);

        return new StorageQuote(
                storageFeeVnd, pickupFeeVnd, totalVnd);
    }

    private static long calculateStorageFeeVnd(
            int storedDays, int units) {
        long billableDays = Math.max(
                0L, (long) storedDays - FREE_DAYS);
        long unitDays = Math.multiplyExact(
                billableDays, (long) units);
        return Math.multiplyExact(
                unitDays, FEE_PER_UNIT_DAY_VND);
    }

    private static long calculatePickupFeeVnd(
            boolean priorityPickup) {
        return priorityPickup ? PRIORITY_PICKUP_FEE_VND : 0L;
    }
}
```

**Structural changes:** business constants are named, the two fee types are extracted into two private calculations, and `quote` clearly shows the flow **validate → calculate each item → sum total → return result**.

**Unchanged contract:** public signature, input rejection order, formula, 3-day threshold, priority fee, return type, and overflow detection are all preserved. Because the helpers are private, callers do not need to know whether they exist.

If the policy changes from "3 free days" to "5 free days", that is **no longer a pure refactoring**: return values for some inputs will change. Naming `FREE_DAYS` makes policy changes **easier to implement**, but it does not turn a business change into a purely structural one.

## 6. Testing the Contract Before and After Refactoring

Good tests here must **not call private methods** like `calculateStorageFeeVnd` or verify how many times they were called. They need to protect the public contract `quote(...)`.

JUnit 5 example (using parameterized test support):

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.stream.Stream;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;

class StoragePricingTest {
    static Stream<Arguments> validQuotes() {
        return Stream.of(
                Arguments.of(0, 2, false,
                        new StorageQuote(0, 0, 0)),
                Arguments.of(3, 2, true,
                        new StorageQuote(0, 5_000, 5_000)),
                Arguments.of(4, 2, false,
                        new StorageQuote(2_000, 0, 2_000)),
                Arguments.of(5, 3, true,
                        new StorageQuote(6_000, 5_000, 11_000)),
                Arguments.of(8, 1, false,
                        new StorageQuote(5_000, 0, 5_000))
        );
    }

    @ParameterizedTest
    @MethodSource("validQuotes")
    void preservesPublishedPricingRules(
            int days, int units, boolean priority, StorageQuote expected) {
        assertEquals(expected,
                StoragePricing.quote(days, units, priority));
    }

    @Test
    void invalidInputsAreRejected() {
        assertThrows(IllegalArgumentException.class,
                () -> StoragePricing.quote(-1, 1, false));
        assertThrows(IllegalArgumentException.class,
                () -> StoragePricing.quote(1, 0, false));
        assertThrows(IllegalArgumentException.class,
                () -> StoragePricing.quote(1, -2, true));
    }

    @Test
    void reportsOverflowInsteadOfReturningCorruptMoney() {
        assertThrows(ArithmeticException.class,
                () -> StoragePricing.quote(
                        Integer.MAX_VALUE, Integer.MAX_VALUE, false));
    }

    @Test
    void prioritiesAreIndependentOfFreeStorageDays() {
        assertEquals(new StorageQuote(0, 5_000, 5_000),
                StoragePricing.quote(0, 1, true));
    }
}
```

These cases are valuable because:

1. **Expectations come from business rules**, not copied by calling `quote` itself.
2. They cover the **day 3 / day 4** boundary, priority fee even with free storage, invalid inputs, and `long`-range multiplication overflow.
3. They use the **public API**: the exact same test code can be kept when the implementation switches from BEFORE to AFTER.
4. `record` provides component-wise `equals`, well suited for comparing the three result fields.

For a money-handling API, **invariants** can be added: fees and total are non-negative for valid representable inputs; total equals the sum of the two components; increasing days past the free threshold never decreases the fee when units remain constant. These invariants aid verification without coupling to how many methods the code is split into.

**Important:** all green tests **do not prove** two versions are equivalent for every possible input. Finite checks provide evidence, while logical analysis, untested edge cases, and requirements outside test scope still need consideration.

## 7. Things That Can Silently Change Even When Formulas Look Identical

Many refactorings fail on **observable** details even though the primary output on normal data stays right.

### 7.1. Data Types and Operation Order

Consider these two expressions:

```java
// May overflow during int multiplication before assigning to long.
long wrong = storedDays * units * 1_000;

// Cast to long and detect overflow per contract.
long daysTimesUnits = Math.multiplyExact(
        (long) storedDays, (long) units);
long checked = Math.multiplyExact(daysTimesUnits, 1_000L);
```

Merely adding a helper or combining operations in the wrong way can alter results on large inputs. Monetary refactoring must preserve **units, precision, rounding order, and overflow handling**, not just the visual shape of the formula.

### 7.2. Validation Order and Exceptions

Suppose both `storedDays` and `units` are invalid. If two versions throw the **same exception type** but with a different message, that may or may not break the contract—depending on API commitments. If an external flow relies on **error codes**, changing the error code is a significant observable change.

You should not replace an `IllegalArgumentException` with a return value of `0` and call it "cleaner code": callers may treat `0` as a valid quote.

### 7.3. Side Effects and Execution Timing

For example, a use case performs **save order → publish event**. If a refactoring moves event publishing before the transaction completes, an event may be emitted for an order that was not saved successfully.

```mermaid
flowchart TD
    A[Receive create order command] --> B[Validate business rules]
    B --> C[Persist order within transaction boundary]
    C --> D{Committed successfully?}
    D -->|No| E[Return error, do not publish order created]
    D -->|Yes| F[Publish event via designed mechanism]
```

The diagram only expresses **obligation ordering**. In distributed systems, "commit then publish event" still has a window of risk for losing events if the process stops between the two steps; **transactional outbox**, idempotency, and retry handling may be required. Refactoring must not silently alter existing guarantees or promise guarantees that have not been designed.

### 7.4. Resources and Concurrency

- Moving stream reading outside `try-with-resources` can cause the stream to close before being processed.
- Turning local state into a shared field can introduce a race condition.
- Changing a lock-protected increment into a non-atomic "read then write" can cause lost updates.
- Switching iteration order from a list to a `HashMap` can change output if the API promised ordering.

Thus, "same value on a few examples" is only **part** of the requirement to preserve the contract.

## 8. Safe Refactoring Workflow in Small Steps

A practical workflow helps narrow what you need to reason about at each step:

1. **Set a concrete structural goal.** For example: reduce fee formula duplication or separate I/O from business logic. Avoid vague goals like "make code prettier".
2. **Identify the contract to preserve.** Document inputs, outputs, errors, side effects, compatibility, resource boundaries, and key non-functional conditions.
3. **Know the baseline before editing.** Run relevant tests on the current version; note which tests are already red, which are disabled, and which areas lack evidence.
4. **Add regression cases when needed.** Prioritize boundary points, invalid inputs, side effects, and core invariants. Do not write tests tailored solely to the planned structure.
5. **Perform one small transformation.** For example, name constants first, run tests; then extract `calculateStorageFeeVnd`, run tests; then extract `calculatePickupFeeVnd`.
6. **Re-run appropriate checks after each step.** Fast unit tests, then contract/integration tests if boundaries or configuration changed.
7. **Review the diff and invariants.** Look for bugs caused by reordered checks, numeric types, nulls, side effects, concurrency, or exposed APIs.
8. **Keep change scope clear.** Do not opportunistically change pricing policies or production configuration in the same pure refactoring commit if they can be separated.
9. **Measure when touching performance.** If refactoring changes algorithms, I/O counts, or allocations, verify committed performance constraints in a suitable environment.
10. **Summarize evidence and untested areas.** State which tests ran, limitations, and remaining risks rather than claiming "full equivalence proven".

A large change can be broken into small steps so each step is easy to revert. If every step modifies both business logic and architecture simultaneously, pinpointing the cause when tests turn red becomes very hard.

### Short Verification Cycle

```mermaid
flowchart TD
    A[Contract and baseline tests] --> B[Small structural transformation]
    B --> C[Run tests and inspect changes]
    C --> D{Behavior/contract still valid?}
    D -->|Yes| E{More refactoring steps?}
    E -->|Yes| B
    E -->|No| F[Review and integrate]
    D -->|No| G[Revert or fix structural error]
    G --> B
```

**Do not look only at the green signal.** If the test suite lacks key cases, a broken refactoring can still pass; combine structural inspection, behavioral reasoning, and other test types when needed.

## 9. When Legacy Code Lacks Good Specs or Tests

With legacy systems, the hardest part sometimes lies not in extraction mechanics but in the question: **"Which behaviors must be preserved, and which exist only by accident?"**

One approach is to create **characterization tests**:

- Record current outputs on representative data, especially in hard-to-follow branches.
- Use stable inputs and control time, randomness, and data sources for reproducibility.
- Clearly distinguish expectations **confirmed by the business** from expectations **merely observed from legacy code**.
- Verify suspicious behaviors before treating them as contracts to protect.

For example, legacy code charges a storage fee **starting on day 3**, whereas the approved spec says **through day 3 is still free**. If a test asserts `storedDays=3` must pay 1,000 VND simply because that was the old output, it can help describe the current bug, but it is **not grounds to keep the bug forever**.

In that situation, a responsible way to handle it is:

1. Document the old behavior and evidence showing it violates requirements.
2. Agree on the decision to fix the bug.
3. Separate the bug-fix change from pure refactoring when possible, or clearly mark behavior-changing parts in the PR.
4. Write regression cases against the **correct rule**, not the old bug.

### Differential Testing: Comparing Before and After

When two implementations temporarily coexist under different names, you can feed them the same set of inputs and compare:

- Return values.
- Error types or error codes per contract.
- Critical side effects recorded at boundaries.

This method helps uncover discrepancies during major refactorings, yet **if both are wrong relative to the spec**, they can still produce identical results. Independent requirement-based tests must be kept alongside differential tests.

Do not keep both old and new versions alive forever "just in case". Once migration and verification are complete, establish a single source of implementation and plan removal of unused code.

## 10. Choosing Refactoring Techniques Matching the Root Cause

| Current Problem | Potentially Suitable Technique | Evidence to Preserve |
| --- | --- | --- |
| Long method containing distinct steps | **Extract Method**, named after behavior | Same outputs, errors, side effects, and critical ordering |
| Business values repeated as "magic" numbers | **Introduce Named Constant** | Same value, unit, and applicability scope |
| A rule copied across multiple places | **Consolidate Duplicate Logic** | Avoid accidentally merging variants with different requirements |
| A class handles another object's responsibility | **Move Method** or extract policy service | Sensible responsibility and data ownership; old API retained/migrated with a plan |
| Consumer depends on concrete infrastructure class | **Introduce Interface / Dependency Inversion** | Contract, errors, side effects, and runtime adapter selection |
| Complex, hard-to-read conditionals | **Decompose Conditional**, extract named predicates | Precedence order among conditions and boundary points |
| Raw data passed across many related parameters | **Introduce Parameter Object** | Input validation, data types, and caller compatibility |
| Circular dependencies across packages or modules | **Move Responsibility / Extract Port** | No hidden runtime paths, dependency graph, and integration tests |

A technique's name does not justify using it. For instance, extracting every expression into a one-line method can force readers to jump constantly between functions without gaining any clearer understanding of the domain.

**The criterion is reducing the cost of understanding and changing code**, not increasing the number of classes/interfaces or shrinking a method's line count just for nicer metrics.

## 11. Distinguishing Stable Tests from Implementation-Locked Tests

A test that breaks easily during refactoring usually verifies **how code works** rather than **what code must guarantee**.

| Contract-Based Testing | Overly Implementation-Coupled Testing |
| --- | --- |
| `quote(4, 2, false)` returns 2,000 VND storage fee | `calculateStorageFeeVnd` is called exactly once |
| `quote(-1, 2, false)` rejects invalid input | Call sequence of two private helpers must stay fixed |
| No data written or notification sent when operation is invalid | Asserts the entire internal object graph structure |
| Adapter sends exactly one charge request when required by contract | Asserts every internal helper method in the adapter is called a specific number of times |

**Not all interaction checks are bad.** If the contract requires "send only one charge command", then the number of calls **to the payment gateway** is real behavior. But if a test requires "call private helper `formatAmount` exactly once", merging helpers can make the test fail needlessly.

Good practice is **placing assertions at boundaries consumers actually observe**. For pure logic, test inputs/outputs and invariants; for I/O, test effects at the relevant port; for integration, test the real communication contract.

## 12. Side Effects of "Overly Broad Refactoring"

Changing all of the following simultaneously is typically hard to review:

- Renaming packages.
- Splitting classes.
- Migrating databases.
- Changing fee calculation policies.
- Changing public JSON formats.
- Adjusting timeouts or retries.

This is no longer a small, pure refactoring; it carries multiple distinct risks and evidence needs. When a test fails, it is hard to tell whether it came from **structural mistakes**, **intentional contract changes**, or **the integration environment**.

Prefer an ordered plan:

1. Protect the current state and contract.
2. Improve structure while preserving behavior.
3. Change business logic or integration mechanics in a separate step with new specs/tests.
4. Clean up old code, documentation, and configuration after migration is verified.

Not every project can separate them completely due to deadlines or deployment dependencies. When combining is unavoidable, **clearly delineate in review** which parts changed behavior and which parts only altered structure.

## 13. Measuring Refactoring Outcomes Without Chasing Vanity Numbers

The ultimate goal is **safe modifiability**, not hitting a specific function count or linter score.

| Signal | Reasonable Way to Use It | What Cannot Be Concluded From the Signal Alone |
| --- | --- | --- |
| Multiple places share one rule | Check whether duplicate logic is consolidated in the right spot | Whether all variants were preserved accurately |
| Reduced dependency on concrete adapters | Check whether dependency direction and API are more stable | Whether integration behavior is definitely correct |
| Short methods with clear names | Check if readers follow the main flow more easily | That shorter always equals better design |
| Unit tests need fewer complex fixtures | Check if rules are separated from I/O and unnecessary data | Whether fakes accurately model the real system |
| Test suite stays green | No violations detected on executed cases | That two implementations are equivalent for all inputs |
| Fewer files edited for new policy changes | Check if impact scope focuses on the right responsibility | That a few-file edit is always safer |
| Processing time unchanged or improved | Check if performance guarantees are preserved/measured under right conditions | That there are no correctness or concurrency risks |

Do not split one class into ten just to lower lines per class; do not swap algorithms just to improve Big-O without knowing the bottleneck; do not forbid every dependency because a diagram looks dense. **Refactoring quality must be viewed in business context and real maintenance cost.**

## 14. Common Mistakes

**"Renaming works and it runs, so refactoring succeeded."** Not enough. You must confirm behavior, errors, and side effects are protected.

**"Green unit tests prove behavior didn't change."** No. Tests only check the written cases and properties; untested boundaries can still change.

**"Refactoring is allowed to silently fix bugs without noting it."** Fixing bugs is necessary, but it changes behavior compared to old code; it should have requirement evidence and be distinguished in review.

**"Putting all logic behind interfaces is good."** Interfaces only help when creating meaningful boundaries or isolating real variation. Excessive abstraction also makes code harder to understand.

**"Operation order can be changed because the total result is the same."** Not necessarily: with I/O, transactions, exceptions, and concurrency, ordering may be part of the contract.

**"Simplifying arithmetic expressions is always equivalent."** It can change `int`/`long` types, rounding order, overflow handling, or boundary conditions.

**"Every legacy bug must be preserved to call it refactoring."** No. Confirm which behaviors are contractual and separate bug-fix decisions from structural changes when appropriate.

**"More helpers make code easier to read."** No. Appropriate granularity depends on meaning and traceability of the main flow.

## 15. Self-Check Exercises

### Exercise 1 — Classifying Changes

Consider four proposals for `StoragePricing.quote`:

1. Rename `unitDays` to `chargeableUnitDays`.
2. Extract storage fee calculation into a private method.
3. Change the free threshold from 3 days to 5 days.
4. Replace `Math.multiplyExact` with normal `*` multiplication.

**Question:** Which proposals can be pure refactorings? Which change the contract and require different tests/specs?

**Hint:** (1) and (2) can be refactorings if behavior is preserved. (3) is a business policy change. (4) can change overflow handling, so it is **not** a refactoring preserving the stated contract.

### Exercise 2 — Identifying External Behavior

A service saves an order and then sends an email. The team moves sending the email to the top of the method to "separate processing phases". What behaviors might change if saving the order fails?

**Hint:** The email may be sent even though the order did not commit; failures and retries could generate duplicate notifications. You need to inspect transaction boundaries, event publishing mechanisms, and side-effect contracts, not just return values.

### Exercise 3 — Finding Boundary Points

Someone refactors `Math.max(0L, (long) storedDays - 3L)` into `storedDays > 3 ? storedDays - 3 : 0` and removes the day-3 test.

**Question:** For non-negative `int` `storedDays`, do both formulas yield the same number of billable days? Why should the `storedDays = 3` and `4` cases still be kept?

**Hint:** Within the stated valid input domain, both expressions yield **the same day count** (the second expression's result widens to `long` when assigned to a `long` variable). However, the 3/4 cases protect the boundary rule, and during subsequent edits to data types or conditions, tests catch regressions.

### Exercise 4 — Implementation-Coupled Tests

After extracting `calculatePickupFeeVnd`, a new test verifies that the helper is called once but does not assert the total quote. Why can this test hinder refactoring while still missing monetary bugs?

**Hint:** Call count of a private helper is not a promise to callers; code could call it once yet return the wrong total, or replace it with another helper while staying rule-compliant. Assert the public contract and edge cases instead.

### Exercise 5 — Deciding the Next Step

A module has no unit tests, and documentation expectations conflict with current system output. The team is tasked with splitting classes to reduce circular dependencies.

**Question:** How should a baseline and contract check be established before editing? Should suspected wrong behaviors be fixed right away?

**Hint:** Gather approved requirements/contracts, record current behavior with characterization tests, classify suspicious behaviors, confirm with owners, and then perform structural changes in small steps. Fix bugs with evidence and separate tracking instead of silently bundling them.

## 16. Short Checklist Before Declaring "Refactoring Done"

1. **Is the code organization goal clear?** Which readability problem, duplicated logic, or boundary does this transformation address?
2. **Which contract must be preserved?** Inputs, outputs, errors, side-effect order, resources, concurrency, API compatibility, and non-functional constraints?
3. **Are there tests based on the right specification?** Not merely recording accidental outputs of old code?
4. **Were boundary points tested?** Empty data, nulls if applicable, thresholds, large numbers, overflow, and error paths?
5. **Were types and operation order preserved?** Especially for money and time?
6. **Were side effects checked?** No duplicate sends, no mis-scoped transactions, no closing caller-owned resources?
7. **Does the new structure truly clarify responsibilities?** Or did it just add delegates and middleman layers?
8. **Were relevant tests run and their scope accurately understood?** Are any tests skipped or environment-dependent?
9. **Were there any intentional behavioral changes?** If so, were they separated or clearly noted as bug fixes/features with updated documentation?
10. **What evidence is still missing?** Are integration, compatibility, load, or concurrency tests needed?

## 17. Key Takeaways

**Refactoring is changing structure while preserving the behavioral contract**. This enables developers to fix code organization, naming, responsibility placement, or dependency direction **without accidentally changing what consumers are entitled to expect**. To do it well, define the contract first, add behavioral and boundary tests, change in small steps, consider errors/side effects/resources, and clearly distinguish refactoring from bug fixing or adding features. A refactoring is valuable when the new structure is **easier to understand and safer to change, while keeping confirmed guarantees intact**.
