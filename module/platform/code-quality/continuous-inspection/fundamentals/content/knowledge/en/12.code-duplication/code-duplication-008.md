# Confirming Behavior Unchanged After Reducing Duplication

Reducing duplicated code often starts with a visible goal: moving similar logic into a shared function, module, or abstraction. However, two code segments that look alike do not necessarily share the same business meaning. One segment may handle a different timezone, one may log before updating data, or one may intentionally preserve legacy compatibility behavior. Merging them too early can silently alter outputs, side-effect ordering, or error handling without the team noticing.

Therefore, reducing duplication is a refactoring activity that requires evidence that observable behavior remains preserved within the defined scope. This lesson falls under **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, guiding how to identify current behavior, build tests before changing code, refactor step by step, and compare results after refactoring to protect correctness across commits, pull requests (PRs), and CI.

## 1. Learning objectives

After this lesson, you can:

- Explain why reducing duplication can alter behavior even when the goal is purely refactoring.
- Identify observable behavior that must be preserved before merging logic.
- Use characterization tests and regression tests to capture current behavior.
- Refactor step by step and verify after each small change.
- Use differential testing or before-after result comparison where appropriate.
- Verify side effects, exceptions, execution ordering, transactions, and contracts.
- Read test results, coverage, and duplication reports without treating a single metric as sole proof.
- Record exceptions when syntactically similar code segments have different business meanings.

## 2. Why can reducing duplication change behavior?

Duplication can exist in several forms:

- **Copy-paste code:** the same block of statements copied across multiple locations.
- **Structural duplication:** similar processing structure while variable names, data types, or conditions differ.
- **Behavioral duplication:** code segments implementing the same business rule despite differing syntax.
- **Near duplication:** most logic is identical with a few small differences.

These forms do not carry the same safety level when refactoring. Two identical code segments may receive inputs from different sources and be subject to different constraints. Two nearly identical segments may have one small yet critical difference—for example, one branch rounds up while the other rounds down.

Several reasons refactoring can change behavior:

- **Conditions merged incorrectly:** a specific condition is lost when moving into a shared function.
- **Execution order changed:** validation, logging, data updates, or event publishing get reordered.
- **Different default values:** null, empty strings, timezone, locale, or precision are handled differently.
- **Exceptions changed:** exception type, throwing timing, or error handling changes.
- **Side effects duplicated or lost:** sending events, writing audits, incrementing metrics, or updating caches no longer matches before.
- **Transaction boundaries changed:** multiple operations previously inside one transaction are split apart or vice versa.
- **Environment differences:** configuration, permissions, clock, random sources, or dependencies produce different results.
- **Concurrency changed:** processing order or lock scope changes when logic moves to another module.

Reducing line count or lowering duplication percentage does not prove a refactoring is safe. The team must define which behaviors must be preserved and verify them with appropriate tests.

## 3. Identifying behavior that must be preserved

Before making changes, determine what is externally observable. Behavior is not merely a function's return value.

| Aspect | What to record | Example |
|---|---|---|
| **Input/output** | Inputs, return values, and formats. | Total fee, status code, response body. |
| **Validation** | Acceptance/rejection conditions and check ordering. | Missing customer ID must be rejected before querying. |
| **Exception/error** | Error type, error code, message if part of contract, and when the error occurs. | Timeout is translated into a service error with a stable code. |
| **Side effects** | Database writes, event publishing, sending requests, file writes, cache, and critical logs/audits. | An order emits exactly one event after commit. |
| **Ordering** | Operation sequence meaningful to callers or other systems. | Check permissions before reading sensitive data. |
| **State** | Before-after state and invariants. | Non-negative balance; order status transitions follow valid workflow. |
| **Timing/resource** | Timeouts, retries, resource limits, or critical performance characteristics. | Do not add database queries proportional to input element count. |
| **Compatibility** | APIs, schemas, events, and formats used by consumers. | JSON response preserves field names and nullability semantics. |

Not every internal detail needs to be preserved. Refactoring can change class structure, function names, or storage mechanisms as long as protected contracts remain accurate. Distinguish **public behavior that must remain stable** from **implementation details allowed to change**.

### Defining the equivalence scope

Before writing tests, explicitly specify:

1. Which callers or consumers use this logic?
2. What are the valid, invalid, and boundary inputs?
3. Which outputs, exceptions, and side effects are considered part of the contract?
4. Which differences between the code segments are intentional?
5. Which environments or configurations must be tested?
6. Are there performance or transaction constraints that must not change?

If these questions cannot yet be answered, investigate the business domain and change history before merging logic.

## 4. Checking similarity before refactoring

A duplication report is a starting point for investigation, not an automatic decision that two segments must merge.

### Comparing by meaning

For each code clone group, examine:

- Do the code segments implement the same rule or merely share similar syntax?
- Do they change together when business requirements change?
- Do they share the same validation, rounding, timezone, and error-handling rules?
- Are dependencies and side effects the same?
- Could a change in one segment cause unintended impact on another caller?
- Is there an architectural reason to keep them separate?

For example, two tax-calculation segments may both multiply an amount by a rate. However, one segment applies line-item rounding, while the other rounds after summing the entire invoice. Merging them into one shared function without preserving this difference can alter total amounts.

### Choosing abstractions by responsibility

A shared abstraction is appropriate when logic shares the same meaning, the same change rules, and a clear contract. If segments merely share a few lines while representing two different business concepts, merging them can produce a function with many flag parameters, special branches, or an overly generic name.

Consider:

- Extracting a method when repeated segments share the same responsibility and context.
- Creating a shared component/module when multiple callers need the same stable capability.
- Using parameterization when differences are genuinely data or explicitly published policies.
- Keeping separate when differences reflect distinct business rules or change lifecycles.

Do not create abstractions just to lower the duplication percentage. Design quality depends on clarity of responsibilities and future cost of change.

## 5. Characterization tests: capturing current behavior

A characterization test is a test written to describe the system's current behavior before refactoring. It is especially useful when legacy code lacks documentation or has many behavioral details not yet fully specified.

The initial goal is not to prove current behavior is ideal. The goal is to record what the system currently does, then use the tests to detect unexpected changes during refactoring.

### Steps to build

1. Pick a duplicated logic segment and identify its callers.
2. Gather representative inputs from business requirements, sanitized real data, or existing tests.
3. Record meaningful outputs, exceptions, and side effects.
4. Add boundary cases, invalid inputs, and error branches.
5. Run tests against the current implementation and confirm stable results.
6. Name tests after observable behavior rather than class names or internal implementation details.

### Example: two shipping-fee calculation functions

Two modules have nearly identical logic:

```java
int shippingFeeForRetail(boolean member, int subtotal) {
    if (member && subtotal >= 5000) return 0;
    return 300;
}

int shippingFeeForWholesale(boolean partner, int subtotal) {
    if (partner && subtotal >= 10000) return 0;
    return 500;
}
```

The two functions share the same structure while differing in thresholds and default fees. Before refactoring, tests should capture at least these cases:

| Case | Retail | Wholesale |
|---|---:|---:|
| Eligible and at threshold | Free | Free |
| Eligible but below threshold | 300 | 500 |
| Ineligible despite high subtotal | 300 | 500 |
| Subtotal equals 0 | 300 | 500 |

Afterward, the team can consider a shared function accepting thresholds and fee amounts, while tests must verify both policies remain preserved. If differences exist in currency, rounding, or partner conditions, they must be expressed in the contract rather than hidden inside the abstraction.

### Notes when using characterization tests

Tests recording current behavior can accidentally freeze old bugs as well. If undesired behavior is discovered, make a separate decision:

- If the PR's goal is purely safe refactoring, preserve current behavior first and write tests for current behavior.
- If a bug must be fixed at the same time, separate the changes or explicitly document which test changed per confirmed business requirements.
- Do not turn buggy behavior into a long-term contract simply because a characterization test confirms it.

## 6. Regression tests and contract tests

Regression tests confirm that behaviors previously at risk of breaking still work after changes. When reducing duplication, regression tests should cover callers and scenarios that the shared logic will serve.

Contract tests are useful when logic is shared across an API, module, or service. They confirm that producers and consumers remain aligned on inputs, outputs, schemas, exceptions, or events.

For example, if two modules share a fee-calculation library:

- Unit tests check fee rules inside the library.
- Contract tests confirm calling modules pass the right parameters and interpret results correctly.
- Integration tests verify connections to the database or payment service if refactoring affects integration parts.
- Regression tests confirm previously fixed business cases remain protected.

Do not test only the shared function. Check caller integration points because errors can appear when passing data into the new abstraction.

## 7. Refactoring step by step and keeping feedback loops short

A small change is easier to review and isolate errors in than refactoring multiple modules at once.

Recommended process:

1. **Lock in current behavior:** define the contract and write characterization/regression tests.
2. **Pick one small duplication group:** prioritize logic with the same meaning and few dependencies.
3. **Create a minimal abstraction:** preserve parameters, processing order, and error handling if those behaviors must be protected.
4. **Migrate one caller:** replace one repeated segment with the new abstraction.
5. **Run tests immediately:** run relevant unit tests and the caller's tests.
6. **Compare results:** verify outputs, exceptions, and side effects.
7. **Migrate the next caller:** proceed only when the previous step passes.
8. **Remove old code last:** ensure no callers or branches still depend on the old implementation.
9. **Run broader checks:** integration, contract, architecture tests, and CI per change scope.

```mermaid
flowchart TD
    A[Select duplicated code group] --> B[Compare meaning and contract]
    B --> C[Write characterization tests]
    C --> D[Run tests on current code]
    D --> E[Extract small abstraction]
    E --> F[Migrate one caller]
    F --> G[Run regression and contract tests]
    G --> H{Behavior preserved?}
    H -- No --> I[Investigate and fix refactoring]
    I --> G
    H -- Yes --> J[Migrate next caller]
    J --> K{More callers?}
    K -- Yes --> F
    K -- No --> L[Remove old code and run full CI]
```

If a test fails, determine whether it is an unintended behavior change, a test coupled to implementation details, or a discovered legacy bug. Do not alter tests just to make the pipeline green without understanding the cause.

## 8. Comparing results before and after refactoring

When two implementations can run on the same input set, differential testing helps spot differences. The approach feeds identical data into the old and new implementations, then compares results against the defined contract.

### Example checking a pure function

```java
for (Order order : representativeOrders) {
    int oldResult = legacyCalculator.calculate(order);
    int newResult = sharedCalculator.calculate(order);

    assertEquals(oldResult, newResult,
        "Behavior changed for order " + order.id());
}
```

This snippet only illustrates comparing results of a pure function. In real tests, input sets must include boundary cases and representative data; do not put sensitive production data into test logs.

### Comparing deeper than output

For complex results, comparison must clearly define:

- Which fields are part of the contract and must match identically?
- Which fields are allowed to differ, such as timestamps, generated IDs, or non-meaningful ordering?
- Are decimal numbers compared exactly or within an agreed tolerance?
- Do collections require specific ordering?
- Do null, empty, and missing fields have distinct meanings?
- Must exceptions have the same type, same error code, or merely the same category?

Do not ignore differences through overly broad normalization. If a test strips all timestamps, status fields, or event orderings before comparing, it may hide a genuinely important change.

### When parallel execution is not possible

For code with side effects such as database writes, sending payments, or publishing events, do not call both the old and new implementations in the same real environment just to compare. Doing so could execute transactions or side effects twice. Use test doubles, sandboxes, transaction rollbacks, isolated fixtures, or data snapshots to compare safely.

## 9. Verifying side effects and execution order

Matching return values are not enough if refactoring changes side effects.

Check:

- **Database:** write counts, update ordering, transaction boundaries, rollbacks, and consistency.
- **Event/message:** event type, payload, emission count, ordering, and timing relative to commit.
- **HTTP/API calls:** endpoint, method, headers, payload, timeouts, and retries.
- **Cache:** keys, TTL, invalidation, and cache-miss behavior.
- **Log/audit:** key events, correlation IDs, and recorded sensitive data.
- **Resources:** opening/closing files, connections, locks, and streams.
- **Concurrency:** locks, processing order, race conditions, and idempotency.

For example, the old implementation updated the database and then published an event after the transaction committed. The new abstraction publishes the event before the transaction completes. Unit tests checking return values still pass, yet consumers may receive an event for a transaction that later rolls back. This is a behavior change that must be caught by integration tests or tests controlling transactions/events.

## 10. Checking exceptions and edge cases

Refactoring often exposes subtle differences between callers. Before concluding behavior is preserved, check these cases:

- Null, empty, missing fields, and default values.
- Minimum/maximum values, overflow, and rounding.
- Unicode, locale, timezone, and date/time formatting.
- Malformed or out-of-bounds inputs.
- Timeouts, retries, unavailable dependencies, and exceptions.
- Unauthorized users or invalid states.
- Duplicate data, repeated processing, and non-idempotent requests.
- Element ordering, event ordering, and cross-module consistency.

If two code segments behave differently in some cases, decide whether that is a business difference to preserve or a bug to fix. Do not hide differences behind an obscure boolean parameter like `useLegacyMode`; name them according to the real policy or contract.

## 11. Combining tests with coverage and duplication metrics

After refactoring, the team can observe these metrics:

| Evidence | What it shows | What it does not prove |
|---|---|---|
| **Line coverage** | Which executable lines of code ran. | All branches or behaviors were verified. |
| **Branch coverage** | Which branch outcomes ran. | All condition combinations or all paths are correct. |
| **Instruction coverage** | Which tool-level instructions ran. | Business behavior and side effects are preserved. |
| **Duplication metric** | Duplication level per analyzer algorithm. | New abstraction is semantically sound or easier to maintain. |
| **Regression test** | Tested behaviors still pass after changes. | No bugs exist outside designed test cases. |
| **Differential test** | Whether old and new results match on the compared input set. | Input set represents all real-world scenarios. |
| **Integration/contract test** | Interactions and contracts within test scope remain valid. | The entire production system cannot encounter errors. |

Coverage may rise or fall after refactoring because line counts and branch structures change. Reduced duplication may also simply reflect the tool detecting code clones differently. Read metrics alongside test reports and diffs; do not make reducing duplication an end at all costs.

## 12. Integrating refactoring verification into PRs and CI

PRs that reduce duplication should clearly explain protected behaviors and executed evidence. A pipeline may include:

1. Build and run unit tests.
2. Run characterization/regression tests for involved callers.
3. Run contract or integration tests if refactoring affects APIs, databases, events, or transactions.
4. Run architecture tests if module boundaries or dependency directions changed.
5. Collect line/branch coverage and duplication reports.
6. Compare metrics within appropriate scopes, especially new code.
7. Run quality gates and store reports tied to the commit.

In the PR description, the author should state:

- Which logic segments were consolidated and why they share the same meaning.
- Which behaviors/contracts must remain preserved.
- Which new or existing tests protect critical cases.
- How side effects, exceptions, and processing order were verified.
- Before-after results of duplication, coverage, or complexity if meaningful.
- Differences intentionally preserved or changed per business requirements.

Do not use a single line like "refactor only, no behavior change" in place of evidence. Link tests and reports so reviewers can verify.

## 13. Practical example: consolidating address normalization logic

A system has two modules that both normalize shipping addresses. A duplication report shows both trim strings, collapse consecutive whitespace into a single space, and normalize postal codes. However, the domestic module preserves Vietnamese diacritics and applies domestic postal code rules; the international module handles country codes and other formats.

The team proceeds:

1. Compare logic and confirm trimming, whitespace normalization, and certain formatting steps are genuinely shared.
2. Write characterization tests for domestic addresses, international addresses, Unicode strings, null, empty, and invalid postal codes.
3. Create a shared helper for country-independent normalization steps.
4. Keep country-specific validation and formatting inside each module.
5. Migrate one caller first, run tests, and compare old/new outputs on selected fixtures.
6. Migrate the remaining caller after the first tests pass.
7. Run integration tests to confirm API responses and database-stored data did not change unexpectedly.
8. Run full CI and inspect the duplication report to confirm meaningful repetition decreased.

As a result, the team reduced genuinely shared repetition while keeping country-specific rules separate. This is how to reduce duplication without forcing different business concepts into one abstraction.

## 14. When tests fail after refactoring

A failing test does not automatically tell whether the refactoring is wrong or the old test is flaky. Investigate in order:

1. Re-run the failing test in a reproducible environment.
2. Identify assertions, inputs, and system state at failure time.
3. Compare old and new implementations on the same fixture if possible.
4. Check changes in conditions, ordering, exceptions, and side effects.
5. Determine whether the test depended on an internal implementation detail that changed.
6. If the new behavior is a bug, fix the refactoring and keep the test as a regression test.
7. If the test reflects an old requirement intentionally changed, confirm the new requirement and update tests and documentation.
8. Re-run relevant tests and all necessary CI checks.

Do not delete tests or loosen assertions just to make the pipeline pass. Any change in expectations must be explained by a business requirement or authorized decision.

## 15. Common mistakes

| Mistake | Consequence | How to fix |
|---|---|---|
| Merging two segments solely due to similar syntax. | Business differences are lost. | Compare meaning, contracts, and change rules. |
| Refactoring before capturing old behavior. | Hard to know which results are unintended changes. | Write characterization/regression tests first. |
| Checking only return values. | Side effects, transactions, or events may change. | Verify state, exceptions, ordering, and integration contracts. |
| Migrating all callers in one big change. | Hard to isolate cause when tests fail. | Migrate one caller at a time and run tests after each step. |
| Mocking every dependency. | Tests may fail to catch changes in real integration. | Add integration/contract tests at critical boundaries. |
| Comparing outputs after stripping too many fields. | Important differences are hidden. | Clearly define which fields are contracts vs. allowed to differ. |
| Running old and new implementations with side effects in a real environment. | Transactions, events, or requests may execute twice. | Use isolated fixtures, sandboxes, rollbacks, or test doubles. |
| Treating reduced duplication as the sole success. | Abstraction may be confusing and behavior altered. | Evaluate contracts, tests, maintainability, and metrics together. |

## 16. Checklist for confirming behavior after reducing duplication

### Before refactoring

- [ ] Identified callers and duplicated code groups.
- [ ] Confirmed the logic shares the same business meaning.
- [ ] Specified inputs/outputs, exceptions, side effects, and invariants.
- [ ] Identified intentional differences.
- [ ] Have characterization/regression tests for normal and boundary cases.
- [ ] Tests pass on the current implementation.

### During refactoring

- [ ] Abstraction has a clear name and responsibility.
- [ ] Changes are split incrementally by caller or module.
- [ ] Tests are run after each migration step.
- [ ] Processing order, transactions, events, and exceptions follow the contract.
- [ ] No generic flags or parameters added to mask differing rules.

### After refactoring

- [ ] Appropriate regression, unit, contract, and integration tests pass.
- [ ] Before-after results are compared on identical inputs where possible.
- [ ] Side effects, state, and ordering have been verified.
- [ ] Coverage report belongs to the exact commit and is read by the right metric type.
- [ ] Duplication decreased in genuinely shared logic.
- [ ] Intentional business differences remain preserved.
- [ ] PR describes evidence and remaining risks.

Safely reducing duplication is the process of clarifying genuinely shared logic, capturing current behavior, and changing structure step by step. When tests protect contracts, before-after comparisons run on appropriate data, and side effects are verified, the team has a stronger basis to confirm refactoring did not introduce unintended behavior changes.
