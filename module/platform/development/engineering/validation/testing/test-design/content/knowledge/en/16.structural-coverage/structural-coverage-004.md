# Distinguishing Coverage Achievement from Fault-Detecting Assertions

## Objective

Code coverage shows which parts of a program were executed during a test run. Assertions show whether the test checks actual results against expected results. These two elements complement each other but do not replace one another. A test suite can achieve very high line or branch coverage and still miss bugs because assertions are too weak, data fails to trigger discrepancies, or expected results are computed using the same flawed logic as the program. Conversely, an accurate assertion still cannot catch defects in a branch that never ran.

Within `VALIDATION_TESTING_TEST_DESIGN`, test design must ensure both meaningful execution paths and oracles strong enough to distinguish right behavior from wrong behavior. The goal is not to maximize a single coverage percentage in isolation, but to produce evidence that important rules, branches, and outcomes have been verified using suitable data, justified assertions, and clear traceability.

This lesson explains coverage types, why coverage does not prove test quality, how to assess assertion strength, how to use mutation testing to uncover weak assertions, how to choose data that exposes discrepancies, and how to report suite adequacy without misleading readers.

## 1. Coverage and Assertions Answer Different Questions

Coverage answers: "In this run, which parts of the system or requirements were touched?" Assertions answer: "What did the test check about the result, and can it fail when behavior is wrong?"

For example, a test calls a shipping fee calculation function and the total-calculation line executes. If the test only checks that the function throws no exception, line coverage may rise, yet the test has not verified whether the fee is right. If the fee is doubled, the test still passes.

Conversely, a test might accurately verify a 25,000 VND fee for one input without traversing the free-shipping branch. Good assertions on one path create no evidence for an unexecuted path.

| Aspect | Coverage | Assertion / oracle |
|---|---|---|
| Question | Which parts were executed or represented? | Does the result match requirements? |
| Units commonly measured | Lines, branches, conditions, functions, states, transitions, requirements | Values, state, relationships, side effects, invariants, responses |
| Evidence | Instrumentation report or traceability matrix | Comparison results and pass/fail conditions |
| Blind spot | Can run code without detecting defects | Cannot check behavior where tests never reached |
| How to improve | Add paths, data, and coverage criteria | Write independent oracles, specific assertions, and discriminating data |

A reliable test suite needs both: reaching important behavior and verifying outcomes there.

## 2. Coverage Types to Distinguish

The word "coverage" can refer to many different metrics. Before interpreting a number, know its denominator and what it measures.

### 2.1. Line Coverage

Line coverage measures the proportion of executable lines of code run at least once.

\[
Line\ Coverage = \frac{\text{Executed lines}}{\text{Total lines counted}} \times 100\%
\]

Line coverage helps find unexecuted code. However, a line can run with a single value while other values alter the outcome. A single line may also contain multiple expressions or conditions, so executing the line does not mean all of its logical outcomes were tested.

### 2.2. Statement Coverage

Statement coverage measures the proportion of executable statements executed at least once. Depending on the language and tool, statement coverage and line coverage may be close but not identical. For example, multiple statements can appear on one line or one statement can span multiple lines.

When reporting, use the exact metric name defined by the tool and configuration. Do not rename statement coverage as line coverage if the tool measures differently.

### 2.3. Branch Coverage

Branch coverage measures the proportion of decision branches taken. For an `if` condition, both true and false outcomes usually need testing.

Example:

```text
if account.is_active:
    allow_login()
else:
    reject_login()
```

Running one test with an active account covers only the true branch. Another test for the false branch is needed to cover both outcomes.

Branch coverage is more useful than line coverage for finding unexecuted branches, yet it still does not prove input values within each branch are diverse enough. If the true branch handles limits, expiration dates, and permissions, a single test may miss sub-conditions.

### 2.4. Condition Coverage

Condition coverage examines whether each sub-condition in a logical expression has taken both true and false.

Example:

```text
if is_owner and account_is_active:
    allow_change()
```

There are two conditions: `is_owner` and `account_is_active`. Tests must make each condition take both true and false across runs. High condition coverage can still miss interactions between conditions or fail to prove the overall decision was verified properly.

### 2.5. Decision Coverage and MC/DC

Decision coverage examines the final outcome of a logical decision, usually true and false. Modified Condition/Decision Coverage (MC/DC) requires proving each sub-condition can independently alter the decision outcome while other conditions are held appropriately.

MC/DC is used in domains with high assurance requirements. It is a stronger criterion than standard branch coverage for multi-condition expressions, yet still does not replace business oracles, data validation checks, and integration testing.

### 2.6. Function Coverage

Function coverage measures the proportion of functions or methods called. Calling a function does not mean all branches inside it ran or that its return value was verified.

### 2.7. Requirement and Model Coverage

Requirement coverage measures whether requirements or acceptance criteria are linked to tests. Model coverage can measure states, transitions, guards, or paths executed.

These metrics add business and behavioral perspectives. However, having a test linked to a requirement does not mean its assertions are strong enough. Similarly, traversing a transition in a state machine does not prove the transition's side effects are right.

### 2.8. Do Not Merge Different Coverage Types into One Rate

Do not combine line coverage, requirement coverage, and transition coverage into an arbitrary composite percentage. They have different denominators and meanings. Report each metric alongside scope, tool, exclusions, and source version.

## 3. Why High Coverage Can Still Miss Defects

Coverage records execution, not the full discriminating power of assertions. There are many ways a test suite achieves high coverage yet fails to catch defects.

### 3.1. Code Runs Without Meaningful Assertions

Tests may call a function, traverse a branch, and exit normally without checking return values, state, or side effects. A test verifying only "no exception thrown" is insufficient if requirements specify concrete outcomes.

### 3.2. Overly Broad Assertions

Assertions like `result is not null`, `status is not empty`, or HTTP status equals 200 can accept many wrong results.

For example, an API returns HTTP 200 yet the body indicates the order was rejected, the total is wrong, or the status is wrong. If the requirement is to confirm the order and calculate the exact total, checking status code alone is insufficient.

### 3.3. Data Fails to Expose Discrepancies

Suppose a shipping fee addition function has a bug only when a discount is present. If tests use orders without discounts, executing the branch still may not distinguish right from wrong outcomes. Data must be selected to activate conditions that affect behavior.

### 3.4. Checking Only Final State

A sequence can pass through several erroneous intermediate states and accidentally end in the right final state. If requirements mandate intermediate steps or side effects, asserting only final state can mask bugs.

### 3.5. Expected Results Reuse SUT Logic

If a test calls the same fee function to compute the expected value, a bug in that function appears in both actual and expected. The two values match yet both are wrong.

Expected results should come from rule tables, independently verified examples, canonical fixtures, or an authoritative oracle.

### 3.6. Assertions Check Non-Requirement Details

A test may have many assertions yet only check log formatting or internal details that do not represent user behavior. A high assertion count does not equal high defect-detection power.

### 3.7. Tests Do Not Check What Must Not Happen

For a rejected request, a test may verify only the error response without checking whether state changed, a transaction was created, or a notification was sent. The system could return the right error while still executing wrong side effects.

## 4. Assertion Strength and Oracle Quality

Assertions are the concrete conditions a test uses to determine pass/fail. An oracle is the source or mechanism for determining the right outcome. Strong assertions verify important properties using a grounded oracle.

### 4.1. Assertions Must Tie to Requirements or Risks

Before writing assertions, identify:

- Which rule or behavior is being tested?
- Which data makes that rule take effect?
- Which observed outcome proves the rule was enforced?
- What must remain unchanged or must not happen?
- Where does the expected result come from?

Do not add assertions solely to raise counts. Each assertion must contribute evidence for the test objective.

### 4.2. Check Exact Values When the Contract Requires Them

If requirements state the total must be 135,000 VND, assertions should check the exact value under the defined units and rounding rules. Checking `total > 0` only proves there is a positive value.

For floating-point numbers, choose comparisons per contract. Currency usually needs decimal or smallest integer units; do not use arbitrary tolerances that mask a one-unit monetary discrepancy.

### 4.3. Check Types, Structure, and Relationships

Output can look numerically right while having the wrong type or structure. For example, identifier `00123` must be a string; if returned as number `123`, leading information is lost.

For objects or responses, check:

- Types of important fields.
- Required and optional fields.
- Specific values.
- Relationships between fields.
- Element counts and ordering when meaningful.
- Fields that must not appear or must not be disclosed.

### 4.4. Check State and Side Effects

When a test mutates a business object, verify before/after state, history, events, transactions, and related data. For rejected operations, verify data remains unchanged and side effects are not created.

### 4.5. Check Invariants

An invariant is a property that must hold in all states or after a group of actions. Examples:

- Reserved quantity never exceeds available quantity.
- One transaction ID never produces two payment records.
- A cancelled order never continues through normal fulfillment.
- Users cannot read data outside their permission scope.
- Total equals the sum of components per the approved formula.

Invariants can be checked after each step in a sequence, helping pinpoint when data first becomes corrupted.

### 4.6. Check Responses and Negative Effects

For a rejection branch, assertions should verify both the allowed response and disallowed effects. For example, when a user lacks permission to cancel an order:

- The request is rejected per contract.
- Order status remains unchanged.
- No refund request is created.
- No cancellation event is emitted.
- No cancellation notification is sent.
- No unauthorized data is disclosed.

Select only effects relevant to the rule under test; avoid turning a test into an unfocused assertion list.

## 5. Example: Same Coverage, Different Fault-Detection Power

Suppose an order total function applies a discount and shipping fee:

```text
subtotal = 100000
discount = 10000
shipping = 25000
expected total = subtotal - discount + shipping = 115000
```

Illustrative logic:

```text
function calculateTotal(subtotal, discount, shipping) {
    if (discount > 0) {
        subtotal = subtotal - discount
    }
    return subtotal + shipping
}
```

Both tests below traverse the `discount > 0` branch, thus contributing identical branch coverage.

**Test A — Weak assertion**

```text
actual = calculateTotal(100000, 10000, 25000)
assert actual > 0
```

Test A passes with `115000`, yet also passes if a bug makes the function return `125000`, `135000`, or any other positive value.

**Test B — Discrepancy-detecting assertion**

```text
actual = calculateTotal(100000, 10000, 25000)
assert actual == 115000
```

Test B catches bugs that alter the total for this data. The expected value is computed independently from the rule, without calling `calculateTotal` again.

This example shows the same branch executing with very different defect-detection power. Test B still does not cover the no-discount branch, boundary values, or other rules; strong assertions do not replace designing additional paths.

## 6. Choosing Data So Assertions Can Distinguish Behavior

Even accurate assertions can fail to detect defects if selected data does not expose discrepancies. Data should be chosen via equivalence partitioning, boundary values, decision tables, and risk.

### 6.1. Avoid Data Where Multiple Formulas Yield the Same Result

When testing `subtotal - discount + shipping`, pick data so common bugs yield distinct results. For example, if `discount = 0`, a bug skipping the discount stays hidden. If `shipping = 0`, a bug adding the shipping fee stays hidden.

For a targeted test verifying discount application, use positive discount and positive shipping. Create a separate test for zero discount.

### 6.2. Choose Representative Data for Partitions

Example for shipping fee:

| Partition | Data | Expectation |
|---|---|---|
| Order below free-shipping threshold | Subtotal 199,000 | Standard fee charged |
| Order at exact threshold | Subtotal 200,000 | Threshold rule applied |
| Order above threshold | Subtotal 200,001 | Free shipping applied if rule is at or above threshold |
| Surcharge region | Valid subtotal, remote area | Regional surcharge added per table |
| Invalid coupon | Expired code | No discount applied; response per contract |

These figures are illustrative. Substitute approved thresholds and formulas.

### 6.3. Use Boundary Values

With a 200,000 VND free-shipping threshold, choose values adjacent to the threshold:

- 199,999 VND: below threshold.
- 200,000 VND: at threshold.
- 200,001 VND: above threshold.

These three values help detect `>` used instead of `>=`, wrong rounding types, or comparisons on unnormalized fields.

### 6.4. Use Decision Tables for Interactions

If free shipping depends on order value, membership tier, and region, testing individual conditions alone is insufficient. Use a decision table to identify combinations that change the outcome. Each critical rule needs tests asserting fees and benefit status.

### 6.5. Check Adversarial and Mutation-Oriented Data

Ask: if a common bug appeared, would current data make an assertion fail? For example:

- If `>=` is changed to `>`, which test fails?
- If discount is added instead of subtracted, which test fails?
- If remote-area surcharge is skipped, which test fails?
- If an identifier is parsed as a number, which test catches lost leading zeros?
- If ownership check is skipped, which test catches leaked data?

If no test fails for a critical discrepancy, add data or assertions.

## 7. Common Weak Assertions and Improvements

| Weak assertion | Why it is insufficient | Stronger assertion |
|---|---|---|
| `result != null` | Accepts any non-null value | Check type, value, and properties per contract |
| `status == 200` | HTTP success does not prove business success | Check result code, body, state, and business effects |
| `count > 0` | Does not verify exact count | Check expected count and data relationships |
| `message contains "success"` | Could be a false success or wrong context message | Check business result, code, and required content |
| `no exception` | Does not prove outcome is right | Check output, state, and invariants |
| `list is not empty` | Could contain wrong or duplicate elements | Check count, IDs, contents, and order if needed |
| `object.status == CANCELLED` | Does not check refund or side effects | Check status, refund request, and events per rules |
| Comparing actual with expected using shared implementation | Bug can repeat on both sides | Use independent oracle or canonical fixture |
| Snapshotting whole object without field classification | Easy to miss critical fields or break on unstable metadata | Assert business attributes explicitly; use snapshots with control |
| Checking that log has a line | Does not prove content or right effect | Check event ID, type, payload, and emission count if contracted |

Strong assertions need not be long. A single exact comparison backed by a good oracle can be worth more than many generic assertions.

## 8. Mutation Testing: Checking Whether Tests Catch Simulated Bugs

Mutation testing evaluates a test suite's fault-detection power by making small intentional changes in source code—called mutants—and re-running the test suite. If tests fail because of that change, the mutant is considered killed. If tests still pass, the mutant survived, potentially pointing to gaps in data or assertions.

Mutation testing does not prove a test suite is perfect. It is a supplementary evaluation technique that must be interpreted by mutant type and applied scope.

### 8.1. Common Mutation Operators

- Replace `>` with `>=` or vice versa.
- Replace `==` with `!=`.
- Negate a boolean condition.
- Drop a condition in an `AND`/`OR` expression.
- Replace `+` with `-`, `*`, or `/`.
- Change constant or threshold values.
- Remove a function call or side effect.
- Change return values.
- Remove a permission or status check.

These changes represent common programming mistakes. Mutation tools can automate part of their generation, though teams still need to select operators appropriate for the language and business domain.

### 8.2. Shipping Fee Mutation Example

Correct code:

```text
if subtotal >= 200000:
    shipping = 0
else:
    shipping = 25000
```

Mutant M1 changes `>=` to `>`.

- A test with subtotal 250,000 does not detect M1 because both correct code and mutant grant free shipping.
- A test with subtotal 199,999 also does not detect M1 because both charge a fee.
- A test with subtotal exactly 200,000 detects M1 because correct code grants free shipping while the mutant charges a fee.

Thus, a suite with 100% branch coverage that lacks data right at the threshold can still let a mutant survive.

### 8.3. Mutation Score

A common reporting formula:

\[
Mutation\ Score = \frac{\text{Killed mutants}}{\text{Evaluable mutants}} \times 100\%
\]

The denominator must be clearly defined. Non-compiling, unrunnable, or behaviorally equivalent mutants may need to be excluded from the denominator per tool policy. Reports should record mutants generated, killed, survived, environment errors, and excluded mutants.

Do not compare mutation scores between two projects if operator sets, code scopes, mutant exclusion rules, and tool configurations differ.

### 8.4. Equivalent Mutants

An equivalent mutant produces behavior indistinguishable from the original program across the valid input domain. Failing to kill such a mutant is not necessarily a test gap.

Determining equivalence can be difficult. Record exclusion rationale so reviewers understand the denominator. Do not automatically assume every surviving mutant is equivalent.

### 8.5. Handling Surviving Mutants

When a mutant survives:

1. Identify the change made by the mutant.
2. Identify input domains or branches that could alter the outcome.
3. Check whether existing tests reach that code.
4. Check whether assertions distinguish original and mutant outcomes.
5. Add a test if the change represents a plausible defect within requirement scope.
6. If the mutant is equivalent or out of scope, document the rationale and avoid forcing useless tests.

Mutation testing answers "do tests catch specific faults?", while code coverage answers "was the code executed?". View both results together.

## 9. Designing Fault-Detecting Tests by Objective

### 9.1. Business Calculations

For calculations, determine expected values independently from approved formulas. Use non-zero data for components when needing to distinguish addition, subtraction, multiplication, division, or order of operations.

For instance, for `subtotal - discount + shipping`, tests should include at least:

- Discount equal to 0.
- Positive discount.
- Shipping equal to 0.
- Positive shipping.
- Values adjacent to discount or free-shipping thresholds.
- Rounding cases per rules.

You do not need to pack every case into one test. Each test should have a clear goal and data capable of distinguishing related faults.

### 9.2. Authorization

Branch coverage for permission checks must pair with assertions on data and side effects. Test that owners are allowed to edit and non-owners are denied. For denied cases, verify data remains unchanged and no update event is emitted.

### 9.3. State Transitions

A test traversing all states may achieve state coverage while missing out-of-order transitions or wrong actions. Verify post-event state, side effects, and important invalid transitions.

### 9.4. APIs and Integrations

HTTP status code is only one part of the oracle. Verify schema, business codes, values, permissions, data consistency, and effects on dependencies. For timeouts, verify both cases where the dependency has not executed and where it executed yet the response was lost, if supported by the system.

### 9.5. Parsers and Data Transformations

Line coverage in a parser does not prove data preserves meaning. Assertions should check types, record counts, relationships, Unicode, leading zeros, decimals, and timestamps after conversion. Use semantic equivalence or round-trip relations when appropriate.

## 10. Process for Evaluating Coverage and Assertion Strength

A practical process can be applied to a feature or existing test suite.

### Step 1: Define Measurement Scope

Record which modules, files, packages, or use cases are counted. State tool, version, exclusion settings, and coverage types. Do not compare reports with differing scopes without normalizing.

### Step 2: Inspect Unexecuted Parts

Use reports to locate uncovered lines, branches, conditions, functions, transitions, or requirements. Classify gaps by risk and cause rather than adding tests just to turn reports green.

### Step 3: Review Assertions at Key Points

For tests touching critical logic, verify whether they check:

- Exact outcomes.
- Related state and data.
- Required side effects.
- Disallowed side effects.
- Boundary rules and condition interactions.
- Sufficient diagnostic evidence.

### Step 4: Assess Oracle Independence

Identify where expected results come from. If expected values are computed by the same function or logic as the SUT, find an independent source such as formulas, rule tables, verified fixtures, or reference results.

### Step 5: Pick Hypothetical Faults to Challenge Tests

Propose representative faults: changing operators, dropping conditions, shifting thresholds, dropping side effects, or returning wrong state. Ask which test would fail. Mutation testing can partially automate this step.

### Step 6: Add Targeted Tests

If an execution path is missing, add tests reaching that branch. If code already ran yet assertions are weak, strengthen the oracle or data. If both are lacking, design new tests with full preconditions, data, actions, and expected results.

### Step 7: Re-Evaluate and Report

Re-run the suite and inspect coverage and mutation results if available. Report metrics, denominators, pass/fail counts, surviving mutants, limitations, and remaining risks clearly.

## 11. Example Evaluation of a Test Suite

Suppose a promotion-application feature has these rules:

1. Orders of 200,000 VND or more receive free shipping.
2. Valid coupon codes give 10% off merchandise value.
3. Shipping fee is evaluated after checking free-shipping eligibility.
4. If the coupon code is invalid, apply no discount and return an appropriate reason.

These rules are illustrative; real systems must follow approved contracts.

### 11.1. Initial Test Suite

| Test | Data | Assertion | Assessment |
|---|---|---|---|
| T1 | Subtotal 250,000; valid code; shipping 25,000 | `total > 0` | Weak assertion; does not check total |
| T2 | Subtotal 150,000; invalid code | HTTP 200 | Does not prove coupon was properly rejected or amounts unchanged |
| T3 | Subtotal 250,000; invalid code | `discount == 0` | Checks one property but does not verify shipping and total |

Suppose the report shows both valid-code and invalid-code branches ran. Branch coverage for the code decision could be 100%. However, T1 does not verify the formula, T2 only checks status code, and there is no test at the 200,000 VND threshold.

### 11.2. Faults That Can Survive

- Mutant A: change free-shipping condition from `subtotal >= 200000` to `subtotal > 200000`.
- Mutant B: add discount to subtotal instead of subtracting.
- Mutant C: skip shipping fee.
- Mutant D: when coupon is invalid, still return reason "applied".

With current data, Mutant A can survive due to missing exact-threshold data. Mutant B or C can survive because T1 checks only `total > 0`. Mutant D can survive because T2 checks only HTTP 200.

### 11.3. Improved Test Suite

| Test | Data | Key assertions |
|---|---|---|
| T1 | Subtotal 250,000; valid code; shipping 25,000 | Discount 25,000; shipping 0; total 225,000 per illustrative rules |
| T2 | Subtotal 150,000; invalid code; shipping 25,000 | Discount 0; shipping 25,000; total 175,000; coupon rejected with right reason |
| T3 | Subtotal 199,999; valid code | Shipping fee charged; total accurate |
| T4 | Subtotal 200,000; valid code | Free shipping right at threshold; total accurate |
| T5 | Subtotal 200,001; valid code | Free shipping above threshold; total accurate |

After improvements, re-run coverage and mutation testing. Coverage percentages may stay unchanged if branches already ran, yet fault-detection power increases because data and assertions distinguish discrepancies.

## 12. Responsible Coverage Reporting

A good report does more than list percentages. It helps readers understand what was tested, evidence quality, and remaining risk.

### 12.1. Information to Include

- Coverage type: line, statement, branch, condition, function, requirement, or model.
- Scope and version of code/model/requirements.
- Tool, configuration, and exclusion rules.
- Numerator, denominator, and percentage.
- Uncovered critical branches or requirements.
- Assertion quality along high-risk paths.
- Mutation score and handling of equivalent mutants if applicable.
- Counts of designed, executed, passed, failed, or blocked tests.
- Remaining risks and acceptance decisions.

### 12.2. Example Report Table

| Metric | Illustrative result | Interpretation |
|---|---:|---|
| Line coverage | 94% | Some lines remain unexecuted; assess risk level |
| Branch coverage | 88% | Several branches unexecuted |
| Requirement coverage | 100% linked | All requirements have linked tests, but assertions and run results need review |
| Critical rule assertion review | 7/9 passed | Two rules need stronger oracles |
| Mutation score | 76% | Surviving mutants require analysis |

These figures merely illustrate presentation. Do not use them as universal quality thresholds across projects. A high percentage does not automatically mean a release is safe; acceptance criteria must match product risk and standards.

### 12.3. Distinguish Designed Tests from Executed Evidence

A requirement with a written test case that has not run should not be reported as verified. Distinguish:

- **Designed:** test has been designed and reviewed.
- **Executed:** test ran in a defined environment.
- **Passed:** assertions passed in that run.
- **Failed:** at least one assertion failed.
- **Blocked:** unable to run or conclude due to dependency, environment, or data.
- **Waived / excluded:** excluded under a documented decision.

Coverage from a run must tie to a specific commit, build, or version. Passing on an earlier version does not prove modified code preserves behavior.

## 13. Limitations to Understand

### 13.1. 100% Code Coverage Does Not Prove Zero Bugs

Even when every line and branch runs, boundary data, multi-condition combinations, concurrency, dependency errors, side-effect assertions, or unmodeled requirements may still be missing.

### 13.2. High Mutation Score Also Does Not Prove Completeness

Mutation testing evaluates only changes generated by selected operators within chosen scope. It may not simulate architectural flaws, requirement errors, integration defects, or environment issues. A high score must be read alongside test reviews, risk coverage, and business evidence.

### 13.3. Many Assertions Do Not Equal Strong Assertions

Many assertions may repeat the same property or verify unimportant details. Prioritize assertions tied to rules, outcomes, invariants, and protected effects.

### 13.4. Snapshots Can Hide Erroneous Changes

Snapshot testing helps with large structures, yet if snapshots are auto-updated on test failure without review, bad changes can be accepted. Define which parts of a snapshot are contractual and review diffs meaningfully.

### 13.5. Coverage Depends on Tools and Configuration

Tools can calculate coverage differently for generated code, macros, async code, templates, or unreachable branches. Understand instrumentation and exclusions before interpreting numbers.

## 14. Common Mistakes When Evaluating Test Quality

| Mistake | Consequence | Fix |
|---|---|---|
| Treating high coverage as good tests | Ignores oracles and data | Review assertions alongside coverage |
| Looking only at line coverage | Misses branches and conditions | Inspect branch/condition coverage by risk |
| Checking only status codes | Misses business errors in body or data | Check business codes, values, and side effects |
| Using `not null` assertions for key outcomes | Accepts many wrong values | Check specific types, values, and relationships |
| Computing expected using the same implementation | Bugs repeat on both sides | Build independent oracles |
| Using data that cannot distinguish mutants | Bugs still pass | Pick boundary values and values changing decisions |
| Checking only final state | Misses intermediate discrepancies | Assert after critical steps |
| Ignoring negative side effects | Wrong effects occur even on rejection responses | Verify unchanged data and unemitted events |
| Adding unfocused assertions | Hard-to-maintain, noisy tests | Tie each assertion to a rule or risk |
| Treating every surviving mutant as a test bug | Creates useless tests for equivalent mutants | Analyze and document exclusion rationale |
| Reporting percentages without denominators | Readers misread coverage levels | State coverage type, scope, and denominator |

## 15. Coverage and Assertion Review Checklist

- [ ] Coverage type and measurement scope are clearly stated.
- [ ] Line/statement, branch, condition, function, requirement, and model coverage are not conflated.
- [ ] High-risk branches and rules have executed tests.
- [ ] Each test has an objective and requirement or risk source.
- [ ] Expected results come from an independent, authoritative oracle.
- [ ] Assertions verify specific values, types, structures, or states when required by contract.
- [ ] Selected data distinguishes right behavior from major discrepancies.
- [ ] Boundary values and condition combinations are considered.
- [ ] Required and disallowed side effects are verified.
- [ ] Intermediate states are checked when meaningful.
- [ ] Invariants are checked after key steps.
- [ ] Mutation testing is used when appropriate and surviving mutants are analyzed.
- [ ] Equivalent or out-of-scope mutants are documented with rationale.
- [ ] Tests are distinguished among designed, executed, passed, failed, and blocked.
- [ ] Reports clearly state limits, uncovered areas, and remaining risks.

Coverage tells you where tests went; assertions and oracles determine which discrepancies tests can catch. To evaluate test design quality, examine both alongside data, requirements, and risk. A good test suite does not merely execute many lines or branches—it must fail when a critical rule is violated and provide clear enough evidence to pinpoint what went wrong.
