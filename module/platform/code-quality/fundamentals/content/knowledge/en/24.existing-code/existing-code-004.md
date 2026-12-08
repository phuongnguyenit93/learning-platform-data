# Characterization Testing Existing Behavior Before Modifying Without Sufficient Specifications

## 1. Lesson Objectives

In the **Existing Code** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, we explore how to approach a long-running system lacking documentation or tests: **recording actual behavior before changing structure or logic**.

The module aims at **understanding the properties that determine whether source code is reliable, understandable, and easy to change**. With legacy code, developers often do not know which business rules were intentionally designed and which behaviors exist accidentally over the years. Refactoring immediately based on guesses can break a contract that callers rely on; keeping every legacy behavior as if it were all correct can freeze existing defects.

After this lesson, you will be able to:

- Explain **characterization tests** and distinguish them from specification tests.
- Gather observable behaviors across APIs, data, errors, and side effects before modifying code.
- Write JUnit 5 tests describing the behavior of a legacy Java parser, including unexpected cases.
- Classify behaviors into **confirmed**, **unclear**, **likely bugs**, and **no longer permitted to preserve**.
- Avoid turning current output into a business requirement merely because a test recorded it.
- Use characterization testing, differential testing, and regression testing to support safe incremental refactoring.

## 2. The Problem of Modifying Code Without Clear Specifications

A long-lived system often exhibits several characteristics:

- Documentation no longer matches the code.
- Original authors have left the team or do not remember why a branch exists.
- Unit tests are missing, test only common flows, or depend too heavily on internal structure.
- Other callers rely on undocumented details such as empty-value handling, result ordering, or error codes.
- Certain behaviors look odd, yet no one has confirmed they are bugs.

For example, a SKU-list import function might:

- Skip blank lines.
- Automatically trim whitespace on both ends.
- Take the quantity from the last line when a SKU repeats.
- Accept negative quantities.
- Accept empty SKUs.
- Throw an error when the last column is left blank.

These behaviors may be old choices, implementation bugs, or consequences of a long-used library method. Reading a few lines of code is not enough to know **what users truly expect**.

If we replace the parser with a new CSV library, the new parser might:

- Reject empty SKUs.
- Sum quantities of duplicate SKUs.
- Keep trailing empty fields.
- Support commas inside quoted strings.

A change can be technically reasonable yet still alter system behavior. Before modifying, you need to know **what is currently happening**, **what is required to be preserved**, and **what needs to change intentionally**.

## 3. What Is a Characterization Test?

A **characterization test** is a test that records and describes the behavior an existing program actually exhibits under specific input conditions. It is especially useful when specifications are missing or the system lacks sufficient tests.

The initial goal is not to prove that the behavior is right. The goal is to build an **executable behavior map** so the person modifying the code knows what changes are occurring and avoids breaking guarantees not yet fully understood.

Example:

```java
assertEquals(
        Map.of("SKU-A", 5),
        LegacySkuParser.parse("SKU-A,2\nSKU-A,5"));
```

This test records that the current parser returns quantity 5 for a repeated SKU. It **does not prove** that "last line always wins" is the correct import policy. To turn that into a contract, confirm it with the business owner or an authoritative specification source.

### Distinguishing Test Types

| Test Type | Main Question | Where Do Expectations Come From? |
| --- | --- | --- |
| **Characterization test** | What does the current code do with this input? | Behavior observed from the running version |
| **Specification/acceptance test** | What must the system do? | Business requirements, API contracts, or confirmed decisions |
| **Regression test** | Does a fixed bug reappear? | Correct behavior defined after fixing the bug |
| **Contract test** | Do two components adhere to the same agreement? | Contract between caller and provider |
| **Differential test** | Do two implementations differ on the same input? | Comparing outputs of two versions/algorithms |
| **Golden master/snapshot test** | What is the current large or complex output? | A saved output recording used for comparison |

These types can work together. A characterization test, once requirements are confirmed, can become a regression test. However, **do not rename a test recording legacy behavior into a specification test without reviewing its expectations**.

## 4. Process of Understanding Before Modifying

### 4.1. Identify Boundaries to Observe

First, locate where users or other components interact:

- Public methods, endpoints, commands, or message handlers.
- Inputs, outputs, error types, and status codes.
- Databases, files, message brokers, emails, or external service gateways.
- Configuration, feature flags, time, timezones, and data sources.

Prefer testing through **public APIs or meaningful boundaries**. If tests call only private helpers, they may lock in implementation details without recording the behavior users actually observe.

### 4.2. Collect Representative Cases

Do not run only a single happy-path example. Try:

- Normal values and boundary values.
- Empty strings, whitespace, and null if the API can receive them.
- Duplicate items, missing data, or malformed inputs.
- Very large values, very small values, and overflow cases.
- Different input orderings.
- Failures from databases, networks, or dependent services.
- Repeating the same request and concurrent execution if that is how the system is used.

You do not need every combination upfront. Select cases based on **code paths, risk levels, and actual data callers send**.

### 4.3. Record Environmental Conditions

Results can depend on:

- JDK, library, and configuration versions.
- Locale, timezone, charset, or operating system.
- Initial database state.
- Call timing, system clock, and cache state.
- External service states or message ordering.

A test that fails to specify these conditions may pass on a developer laptop yet fail in CI or production.

### 4.4. Record Observations and Unanswered Questions

For each unusual behavior, note:

1. Specific input.
2. Observed outcome or side effect.
3. Version and environment executed.
4. Relevant callers or real-world data.
5. What is confirmed vs what remains a hypothesis.

In particular, distinguish **"the code currently accepts negative quantities"** from **"the business permits negative quantities."** The first can be observed directly; the second requires business grounding.

## 5. Java 17 Example: Legacy SKU Parser

Suppose an application has a parser importing a list of SKUs and quantities from text. Full documentation is missing, so the team wants to record behavior before swapping libraries or refactoring.

The following snippet is a **hypothetical example of a legacy implementation**, written to illustrate characteristics worth observing. It is not a full CSV parser and should not be used as a recommendation for general CSV parsing.

### 5.1. Current Implementation

```java
// LegacySkuParser.java
import java.util.LinkedHashMap;
import java.util.Map;

public final class LegacySkuParser {
    private LegacySkuParser() {}

    public static Map<String, Integer> parse(String input) {
        Map<String, Integer> quantities = new LinkedHashMap<>();

        for (String line : input.split("\\R")) {
            if (line.isBlank()) {
                continue;
            }

            // split(",") uses default limit 0:
            // trailing empty fields are discarded from the array.
            String[] fields = line.split(",");
            if (fields.length != 2) {
                throw new IllegalArgumentException(
                        "Expected exactly two fields");
            }

            String sku = fields[0].trim();
            int quantity = Integer.parseInt(fields[1].trim());
            quantities.put(sku, quantity);
        }

        return Map.copyOf(quantities);
    }
}
```

From the code and controlled trials, we can observe:

- Blank or whitespace-only lines are skipped due to `isBlank()`.
- SKU and quantity are `trim()`med before processing.
- Duplicate SKUs are overwritten by the last occurrence due to `Map.put()`.
- Negative quantities are accepted because there is no `quantity > 0` check.
- Empty SKUs are accepted if the line looks like `,2`.
- Line `SKU-A,` is rejected because `String.split(",")` discards trailing empty fields by default, leaving a one-element array.
- Unparseable quantities throw `NumberFormatException`.
- Null input throws `NullPointerException` when calling `split`.
- The result is returned via `Map.copyOf()`, so callers cannot mutate the returned map; iteration order of the returned map is not guaranteed.

These points **describe the behavior of the example code**, not a claim that a real-world system shares the same behavior. When working in a real repository, run tests on its actual implementation and environment.

### 5.2. Characterization Tests in JUnit 5

The following tests record the observed behavior. Test names intentionally use phrasing like **"documents"** or **"currently"** to remind readers this is a legacy behavior baseline, not a business verdict.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.Map;
import org.junit.jupiter.api.Test;

class LegacySkuParserCharacterizationTest {
    @Test
    void documentsTrimmingAndIgnoringBlankLines() {
        var result = LegacySkuParser.parse(
                " SKU-A , 2 \n\n   \nSKU-B,3\n");

        assertEquals(Map.of("SKU-A", 2, "SKU-B", 3), result);
    }

    @Test
    void documentsThatTheLastDuplicateSkuWins() {
        var result = LegacySkuParser.parse(
                "SKU-A,2\nSKU-A,5");

        assertEquals(Map.of("SKU-A", 5), result);
    }

    @Test
    void documentsThatNegativeQuantityIsCurrentlyAccepted() {
        var result = LegacySkuParser.parse("SKU-A,-2");

        assertEquals(Map.of("SKU-A", -2), result);
    }

    @Test
    void documentsThatBlankSkuIsCurrentlyAccepted() {
        var result = LegacySkuParser.parse(",2");

        assertEquals(Map.of("", 2), result);
    }

    @Test
    void documentsTrailingEmptyFieldAsMalformed() {
        assertThrows(IllegalArgumentException.class,
                () -> LegacySkuParser.parse("SKU-A,"));
    }

    @Test
    void documentsInvalidNumberAsNumberFormatException() {
        assertThrows(NumberFormatException.class,
                () -> LegacySkuParser.parse("SKU-A,not-a-number"));
    }

    @Test
    void documentsNullInputAsNullPointerException() {
        assertThrows(NullPointerException.class,
                () -> LegacySkuParser.parse(null));
    }
}
```

These tests **do not say negative quantities or blank SKUs are right**. They only protect the team from accidentally changing behavior while studying or migrating the code. A business owner may decide those behaviors must be fixed.

### 5.3. Why Not Assert Map Ordering?

The parser uses `LinkedHashMap` during accumulation, yet returns `Map.copyOf`. The contract of `Map.copyOf` does not guarantee a specific iteration order. If a test expects `SKU-A` before `SKU-B`, it locks in a detail not promised by the API.

If callers genuinely require input ordering, that is a separate requirement to confirm. Then the return type and implementation should explicitly express an ordered contract instead of relying on an accidental implementation behavior.

## 6. From Observed Behavior to Confirmed Contract

After running characterization tests, the team must **classify each characteristic**. Do not keep everything just because tests are green.

| Observed Behavior | Business Question | Possible Decision |
| --- | --- | --- |
| Blank lines are skipped | Are blank lines allowed in import files for readability? | Keep if confirmed. |
| Whitespace around SKU/quantity is trimmed | Is whitespace significant in SKU codes? | Keep or replace with explicit validation. |
| Duplicate SKUs take the last line | Should later lines overwrite, sum, or be rejected? | Needs owner confirmation; do not guess. |
| Negative quantities are accepted | Is there a business case using negatives for adjustments? | May be a bug; needs verification. |
| Blank SKUs are accepted | Can an empty code be a valid identifier? | Usually requires an explicit decision and contract tests. |
| Trailing empty field is rejected | Is this a malformed format from the data source? | Keep appropriate error/message or change intentionally. |
| Unparseable quantity throws `NumberFormatException` | Do callers rely on this exception, or is a unified input error needed? | May need mapping to a domain/API error. |

### Four Decision Categories

**1. Confirmed as a contract.** For example, import files allow blank lines and trim whitespace. Keep the behavior and promote to specification/regression tests.

**2. Existing behavior, currently unclear.** For example, duplicate SKUs taking the last line. Keep the characterization test temporarily, ask the business owner, and record the decision afterward.

**3. Confirmed as a bug.** For example, negative quantities are not allowed. Write tests for the right requirement, mark the change as a bug fix; do not cling to characterization tests accepting negative numbers.

**4. Internal detail, not part of the contract.** For example, using `LinkedHashMap` as a temporary structure. No need to lock tests onto that detail if callers have no right to rely on it.

A test can be **retained with a new meaning** after confirmation, or replaced with contract tests. What matters is that the team knows why expectations changed.

## 7. When Legacy Behavior and Correct Requirements Differ

Suppose the owner confirms the new import contract:

- SKU must be non-empty after trimming.
- Quantity must be a positive integer.
- Duplicate SKUs within the same file must be rejected to prevent accidental imports.
- Blank lines are still ignored.
- Empty quantity fields must produce an input error with a clear message.

Then some old characterization tests must **change expectations**:

| Old Characterization Test | New Contract | Test Handling |
| --- | --- | --- |
| Negative quantities accepted | Quantity must be positive | Replace with tests rejecting negative and zero values |
| Blank SKU accepted | SKU non-empty | Replace with test rejecting blank SKU |
| Duplicate SKU lines take last line | Duplicate SKUs rejected | Replace with duplicate-SKU error test |
| Blank lines ignored | Blank lines still ignored | Keep and treat as contract test |
| Trailing empty field throws technical error | Input error must be clear | Preserve rejection semantics, possibly update error type/message per contract |

**This is an intentional behavior change**, no longer a pure refactor. Note in the PR that the team confirmed the new rules, which tests changed expectations, and how existing data must be checked or migrated.

### Do Not Use Characterization Tests to Preserve Bugs

If an old test records a confirmed defect, you can:

1. Keep the old test temporarily on an investigation branch as evidence.
2. Write a new test describing the right behavior per requirements.
3. Implement the fix.
4. Remove or archive the old test as historical notes if no longer applicable.
5. Verify existing callers and data do not rely on the old bug.

Do not leave two contradictory tests coexisting as if both were contracts. State clearly which test describes **pre-fix** and which confirms **post-fix**.

## 8. Characterization Tests for Side Effects

Not every system is a pure function like a parser. Existing code may:

- Write to databases or update state.
- Send emails, messages, or HTTP requests.
- Create, rename, or delete files.
- Read the clock, generate IDs, or use random numbers.
- Hold resources, locks, or mutate shared state.

When recording these behaviors, identify **observation boundaries** and use a safe test environment:

| Side-Effect Type | Appropriate Characterization Approach | What to Avoid |
| --- | --- | --- |
| Database | Dedicated test database; inspect state after operation | Running against production data or uncontrolled snapshots |
| File | Temporary directory, fixture files, check content and ownership | Overwriting real user files |
| HTTP/messaging | Fake server or test broker, record requests/events at boundary | Depending on unstable real services in unit tests |
| Email/payment | Sandbox or fake adapter; verify content and call count | Sending real notifications/charges just to establish a baseline |
| Time | Injected clock or fixed test time | Relying on the test runner machine's clock |
| Random/ID | Fixed seed or alternative ID source in tests | Expecting an uncontrolled random value |

You do not need to test every internal call. Observe **external outcomes that callers or other systems rely on**: committed state, sent messages, created files, or returned errors.

### Side-Effect Ordering Can Also Be Behavior

For example, a legacy flow saves an order and then emits an event. If a refactor moves event publishing before commit, a test checking only "event was sent" might stay green while the system broadcasts notifications for a non-existent order.

When characterizing side effects, test both **success paths and mid-operation failures**:

- If saving fails, is the event sent?
- If sending the message fails after commit, how does the system retry?
- Can retries create duplicate records or notifications?
- Does calling an operation twice preserve the same outcome per its idempotency contract?

If a distributed system lacks delivery guarantees, tests must describe actual limitations rather than asserting an undesigned "exactly once" promise.

## 9. Control Non-Determinism and Environment

A characterization test is only useful if results are reproducible under the described conditions.

### 9.1. Time and Timezones

If code directly calls `LocalDate.now()` or `Instant.now()`, test results can vary by run date. Identify the timezone and clock the system actually uses; where possible, introduce `Clock` at the boundary to test with a fixed timestamp.

### 9.2. Collection Ordering

If code returns a `HashMap`, do not assume stable iteration order. If output must be ordered, verify the contract and use a data type with the right guarantees.

### 9.3. External Data and Unstable Services

Do not pull data directly from production APIs in repeated characterization tests. Store provenance-tracked fixtures, or use a sandbox/fake server; record schema version, collection timestamp, and environment conditions.

### 9.4. Threads and Race Conditions

A single passing run does not prove the absence of race conditions. If behavior involves concurrency, identify shared state and race conditions, and test with appropriate thread/latch coordination. Avoid using `Thread.sleep()` as fragile synchronization.

### 9.5. Randomness

Using a fixed seed makes one random sequence reproducible, though a fixed seed does not prove all cases. You can add property-based tests or multiple saved seeds to broaden data coverage; when a test fails, log the seed to reproduce it.

## 10. Using Characterization Tests During a Refactor

A practical workflow:

1. **Pick a small boundary:** the public method, adapter, or use case needing modification.
2. **Read callers and data flows:** identify real inputs, consumers relying on outcomes, and side effects.
3. **Run current code:** collect success, boundary, error, and unusual cases.
4. **Write characterization tests:** record observed behavior through the right API, with test names clearly reflecting "currently" status.
5. **Classify with owners:** confirm which behaviors to preserve, which are bugs, and which are unclear.
6. **Promote expectations to contracts:** add specification/acceptance tests for confirmed rules.
7. **Refactor in small steps:** preserve locked contracts at each step; avoid mixing business changes unless needed.
8. **Re-run tests and compare:** analyze every discrepancy, even seemingly harmless ones.
9. **Clean up test debt:** drop tests locked to old structure, retain contract tests, and note unverified areas.
10. **Update documentation:** state confirmed rules and behaviors no longer supported.

```mermaid
flowchart TD
    A["Choose an existing code boundary"] --> B["Observe current behavior"]
    B --> C["Write characterization tests"]
    C --> D["Classify: contract, unclear, bug, internal detail"]
    D --> E{"Requirements confirmed?"}
    E -->|No| F["Clarify with owner, keep labeled hypotheses"]
    F --> D
    E -->|Yes| G["Write/adjust tests per contract"]
    G --> H["Refactor or fix bug in small steps"]
    H --> I["Re-run tests and investigate discrepancies"]
    I --> J["Update docs, drop obsolete legacy tests"]
```

### Why Break Work Down?

If you swap the parser, change duplicate-SKU policy, add quoted-CSV support, and migrate the database in one PR, when results change it is hard to know why. Splitting into steps lets you:

- Compare before/after behavior.
- Pinpoint intentional behavioral changes.
- Revert easily when a caller turns out to depend on old behavior.
- Review each business and technical decision individually.

Full separation is not always possible due to migrations or coordinated releases. When combining changes, **explicitly list each behavioral change and its corresponding evidence**.

## 11. Differential Testing and Golden Masters

### 11.1. Differential Testing

When old and new implementations exist, run the same inputs through both and compare:

- Return values.
- Contracted error types/codes.
- Post-operation state.
- Outgoing events or requests at boundaries.

For example, you can feed a set of sanitized import files into both the legacy and new parsers to find differences. Every difference must be classified: **correct per new contract**, **new bug**, or **legacy behavior to maintain**.

Limitation: two implementations returning the same output do not prove the output is right. Both might contain the same bug; independent tests against confirmed specifications are still needed.

### 11.2. Golden Master/Snapshot

For large outputs such as reports, files, or JSON trees, saving the current output as a golden master helps detect changes.

However, snapshots can:

- Contain timestamps, random IDs, or unstable fields.
- Include non-contract metadata.
- Shift massively even when only one important field changes.
- Freeze business bugs because no one understands the snapshot.

Normalize irrelevant fields, separate assertions for key values, and review every snapshot update. **Never blindly accept a new snapshot just because tests turned red.**

## 12. Working with Legacy Code When Direct Testing Is Impossible

Sometimes a function depends too heavily on the database, filesystem, clock, or framework to be called independently. You may need to create a **seam** — a point allowing a dependency to be swapped without rewriting the whole system.

Examples:

- Route file reading through a small interface or pass file contents into the parser.
- Pass time via `Clock` instead of calling the system clock in multiple places.
- Inject a message-sending port into the constructor to use a fake in tests.
- Wrap an old library in an adapter with a small contract, then characterization-test the adapter.

However, do not build a sprawling new interface hierarchy just to test one simple function. Choose the smallest seam that can **isolate side effects and protect behavior**.

### Limitations of Creating Seams

- Wrapping an old API can accidentally alter call timing, ordering, or error handling.
- Fakes can differ from real database/HTTP behavior.
- A new adapter can mask dynamic dependencies without resolving the contract.
- Tests through a seam do not prove full production wiring is correct.

Therefore, retain at least some **integration tests** where real communication truly matters.

## 13. Common Mistakes

**"Green characterization tests mean legacy behavior is right."** No. They only record current code output; business requirements must be confirmed separately.

**"All legacy behavior must be preserved forever."** No. Legacy behavior may be a bug or internal detail; when changing it, make an explicit decision and test against the new contract.

**"Testing only the happy path is enough."** No. Many differences appear with null, empty strings, duplicates, thresholds, dependency failures, or side-effect ordering.

**"Assert everything to be sure nothing changed."** Asserting unguaranteed iteration order, internal stack traces, or private helper calls makes tests brittle and blocks refactoring.

**"Comparing old code with new code is enough."** Both versions can share the same bug. You need an independent oracle from confirmed requirements or invariants.

**"Auto-updating golden masters is safe."** Snapshots can accidentally overwrite an important discrepancy; inspect contents and understand why they changed.

**"Fakes replace integration tests."** Fakes only simulate programmed behavior; they do not guarantee production databases, networks, or configs behave identically.

**"Create as many seams as possible."** Abstractions without clear responsibility boundaries make code harder to follow.

**"No failing tests means no differences."** Tests might not cover the behavior, scanners might exclude sources, or test data might not be representative.

## 14. Self-Check Exercises

### Exercise 1 — Observation or Specification?

The current parser accepts `SKU-A,-2` and returns a map with a negative quantity.

**Question:** Can you document "negative quantities are supported" based solely on this result?

**Hint:** No. You can state "the current version accepts negative quantities." To claim this is a contract, confirmation from the business or authoritative callers is required.

### Exercise 2 — Choosing Observation Points

A service writes an order to the database, then sends a message. A characterization test only asserts that the private method `publishEvent()` was called.

**Question:** What evidence is the test missing?

**Hint:** It does not verify that the message is actually published with the right payload, nor does it protect state when commit fails or retries occur. Observe at the message/database boundary in an appropriate test environment.

### Exercise 3 — Handling Conflicting Legacy Tests

A characterization test records that duplicate SKUs take the last line. After asking the owner, the team confirms import files must reject duplicate SKUs.

**Question:** What should be done with the old test?

**Hint:** Record that as legacy behavior, replace the expectation with a contract test rejecting duplicate SKUs, implement the intentional change, and verify dependent callers/data.

### Exercise 4 — Output Fingerprints

A report golden master contains a report-generation timestamp and a random request ID. Every test run differs from the snapshot.

**Question:** Should you update the snapshot after every run?

**Hint:** No. Fix time/IDs or normalize non-contract fields; then assert meaningful fields and review snapshots only when real changes occur.

### Exercise 5 — Refactoring Without Tests

A legacy 200-line fee calculation function reads the database, calculates money, and sends notifications. Documentation has only one success example.

**Question:** What should the first step be? Should you immediately split it into three services?

**Hint:** Identify callers, contracts, and side effects; create characterization at the boundary using success, failure, threshold, and persisted-state cases. Split responsibilities based on evidence afterward; do not spin up three services solely because of function length.

## 15. Checklist Before Modifying Existing Code

- **Have the right version and environment been identified?** Which code, JDK/dependencies/config do tests run on?
- **Have callers and boundaries been read?** Who uses the output, who relies on errors or side effects?
- **Have happy paths and risky cases been observed?** Empty, duplicate, malformed, thresholds, large data, and errors?
- **Is behavior recorded through an appropriate API?** Avoid locking onto private helpers or internal structures.
- **Are observations distinguished from requirements?** Which behaviors are owner-confirmed, which remain hypotheses?
- **Have side effects and non-determinism been identified?** Databases, files, network, time, randomness, and concurrency?
- **Has the right test oracle been chosen?** Characterization, specification, regression, differential, or snapshot?
- **Have legacy behaviors that appear to be bugs been flagged?** Do not turn them into contracts merely because tests are green.
- **Is there a test transition plan?** Once requirements are confirmed, which tests stay, change, or get removed?
- **Has the change been broken into small steps?** Can you pinpoint the source of a discrepancy if one step fails?
- **Are there integration tests at critical boundaries?** Fakes do not replace all evidence from real systems.

## 16. Key Takeaways

**Characterization testing existing behavior before modifying when specifications are insufficient** helps the team see actual legacy code behavior before changing it. Observe across meaningful boundaries, record inputs, outputs, errors, and side effects, then distinguish **confirmed behaviors**, **unclear behaviors**, **bugs**, and **internal details**. Characterization tests are an initial map, not a verdict that everything old is right. Once contracts are clarified, shift expectations to specification/regression tests, refactor in small steps, and investigate every discrepancy. This approach **reduces the risk of modifying existing code, preserves what must be kept, and intentionally changes what needs changing**.
