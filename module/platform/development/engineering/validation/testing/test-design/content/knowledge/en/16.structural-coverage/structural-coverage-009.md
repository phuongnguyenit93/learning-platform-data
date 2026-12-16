# Avoiding Writing Tests Purely to Raise Coverage Percentages

Code coverage indicates which parts of a program were executed during a test suite run. It is a useful signal for locating untested code regions, yet not a direct measure of product quality or a test suite's defect-detection capability.

A test can run through many lines of code without verifying any meaningful result. Conversely, a test focused on a critical business rule may execute only a small portion of source code while providing strong evidence for the behavior it protects. Therefore, the goal of test design is to verify requirements, rules, and risks via observable outcomes; coverage percentages are used to assess execution breadth and surface gaps for analysis.

This lesson explains how to read structural coverage metrics, how to investigate uncovered code, how to evaluate whether tests genuinely verify behavior, and how to avoid adding tests solely to make reports look better. The focus is on creating test cases with clear inputs, expectations, requirement links, and testing rationale.

## 1. What Does Structural Coverage Tell You?

Structural coverage measures the degree to which source code structures are executed by tests. Depending on the tool and language, reports may track lines, statements, branches, conditions, or paths.

Common metrics:

| Metric | Question answered | Limitation to understand |
|---|---|---|
| Line coverage | Did measurable lines execute? | Executing a line does not prove its result was verified |
| Statement coverage | Did measurable statements execute? | A conditional statement can run with only one branch taken |
| Branch coverage | Were decision branches traversed? | Does not necessarily cover all sub-condition combinations |
| Condition coverage | Did each Boolean condition take both true and false? | Does not necessarily cover all combinations across conditions |
| Condition/decision coverage | Did conditions and overall decisions exhibit required outcomes? | Must understand the exact definition of the tool or standard used |
| Path coverage | Which execution paths were tested? | Path count can grow huge or infinite with loops |

Not all tools define or compute these metrics identically. Read tool documentation and record measurement units, file scope, handling of generated code, and exclusions.

### 1.1. Line Coverage and Statement Coverage

Line coverage usually shows whether lines of code executed at least once. Statement coverage focuses on executable statements. The two metrics can diverge when one line holds multiple statements or one statement spans multiple lines.

Example:

~~~python
if amount >= 500000:
    discount = amount * 0.10
    total = amount - discount
else:
    total = amount
~~~

If tests only use `amount` equal to 600000, the program runs the discount branch but skips the `else` branch. Lines in `else` remain uncovered. If a single-line expression computes both outcomes, line coverage can cause readers to overestimate test thoroughness.

### 1.2. Branch Coverage

Branch coverage examines the outcomes of branching points. For an `if` statement, there are usually at least two branches: true condition and false condition. For `switch` or multi-branch expressions, branch counts depend on structure and tool measurement.

For example, testing branches of a discount function may require at least:

- A value meeting the threshold to enter the discount branch.
- A value below the threshold to enter the no-discount branch.

These two tests verify both processing directions, yet still do not prove discount arithmetic, rounding, data types, or other rules are right.

### 1.3. Condition Coverage

A decision can contain multiple sub-conditions:

~~~python
if account_active and cart_total >= 500000:
    apply_discount()
~~~

There are two conditions:

- `account_active`.
- `cart_total >= 500000`.

Condition coverage requires each sub-condition to take both true and false at least once across the test suite. This differs from branch coverage: the overall branch may have run both true and false while one sub-condition has never taken one of the two values.

For complex logic or high safety requirements, criteria such as Modified Condition/Decision Coverage (MC/DC) may apply. MC/DC requires proving each sub-condition can independently impact the decision outcome while remaining conditions are controlled appropriately. Apply MC/DC only when standards, contracts, or risk levels demand it; do not equate it with ordinary condition coverage.

## 2. Why High Coverage Does Not Equal Good Tests

A report showing 95% or 100% line coverage does not prove the system is right. That percentage reflects only which code ran according to the tool's measurement.

A test can call a function, run through a branch, and exit without checking results:

~~~python
def calculate_discount(amount):
    if amount >= 500000:
        return amount * 0.10
    return 0

def test_discount():
    calculate_discount(600000)
~~~

This test causes lines in the threshold-met branch to execute, yet lacks assertions verifying the outcome. If the function returned `amount * 0.20`, the test could still pass because return values are unchecked.

A meaningful test verifies observable behavior:

~~~python
def test_discount_at_eligible_amount():
    assert calculate_discount(600000) == 60000
~~~

Even this example covers only one case. Add below-threshold, exact-threshold, and boundary cases per requirements.

### 2.1. Executing Code Differs from Verifying Behavior

Three levels can be distinguished:

1. **Executed:** code ran during test execution.
2. **Observed:** the test read or received outputs from that code.
3. **Verified:** the test compared outputs against justified expectations and fails if behavior is wrong.

Coverage primarily reflects the first level. Good tests must reach the third level for behaviors within scope.

For example, a test calling an API and receiving HTTP 200 without checking response payload, stored state, or side effects can miss critical bugs. Status 200 is only one part of the outcome.

### 2.2. Tests Can Cover Code Without a Business Objective

A test that merely instantiates an object, calls every method, and finishes can increase coverage. However, if no requirement, rule, or risk is verified, that test's value is hard to justify and it becomes costly to maintain.

Every test case should answer:

- Which requirement or risk is being tested?
- What are the initial conditions?
- What specific input data is used?
- What action is performed?
- What is the expected result?
- What evidence demonstrates right behavior?

If you cannot answer these questions, reconsider the test's objective before adding it to the suite.

## 3. Using Coverage to Find Gaps for Analysis

Coverage is most valuable when used to spot unexecuted code regions and investigate why. An uncovered region can be:

- A valid business branch lacking tests.
- An untested error scenario.
- A rare state or transition.
- An unconfigured setting or permission condition.
- Hard-to-trigger fallback, compatibility, or error-handling code.
- Unreachable code due to conditions no longer being feasible.
- Dead code or unused paths.

Do not automatically write tests for every uncovered line. First understand the code's purpose and determine whether it belongs in test scope.

### 3.1. Process for Investigating Uncovered Areas

When reports flag an unexecuted line or branch:

1. Identify the feature and requirement linked to the code.
2. Read conditions, data, and state that can reach the code.
3. Determine whether that branch can occur in business operations.
4. Check whether an existing test already represents that behavior.
5. If feasible and meaningful, design a test with reproducible data.
6. If infeasible, verify rationale and record how it is handled.
7. If code is no longer needed, propose cleanup through the proper code change process.
8. Re-run tests and review both coverage and assertion results.

For instance, a "locked account" branch is uncovered. That is likely a critical business branch needing tests. Conversely, a branch guarding against data states impossible under current schemas may need deeper analysis before writing tests.

### 3.2. Distinguish Hard-to-Trigger Branches from Infeasible Branches

A branch that is hard to trigger is not infeasible. It may require:

- Special permissions.
- Specific expiration timestamps.
- Dependent services returning errors.
- Rare data states.
- A multi-step sequence of actions.
- Specialized configuration or fixtures.

Conclude a branch is infeasible only with backing from models, contracts, or business rules. If you do not yet know how to construct data, record that a trigger method is missing and keep investigating.

## 4. Design Tests Behavior-First, Coverage-Second

A test design workflow can start from requirements, condition analysis, and risk. Coverage is checked afterward to reveal gaps.

Recommended approach:

1. Read requirements and identify behavior to protect.
2. Identify equivalence partitions, boundary values, conditions, states, and risks.
3. Write test cases with clear inputs and expected results.
4. Run tests and verify assertions.
5. Read coverage reports to find unexecuted areas.
6. Investigate uncovered regions and decide if additional tests are warranted.
7. Add tests only when there is a meaningful verification objective.
8. Re-run the suite and evaluate both coverage and assertion quality.

This keeps coverage serving analysis rather than becoming the sole reason to write tests.

### 4.1. Example from Business Requirements

Suppose discount rules state:

- Carts of 500,000 VND or more receive a 10% discount.
- Carts below threshold receive no discount.
- Account must be active.
- Discount amount must not exceed merchandise value.

Test objectives can include:

| ID | Condition | Representative data | Expected result |
|---|---|---|---|
| TC-DISC-01 | Active account, cart meets threshold | 600,000 VND | 60,000 VND discount |
| TC-DISC-02 | Cart below threshold | 499,999 VND | No discount |
| TC-DISC-03 | Cart at exact threshold | 500,000 VND | 50,000 VND discount |
| TC-DISC-04 | Locked account | 600,000 VND | Coupon application rejected |
| TC-DISC-05 | Discount checked against item total | Data matching rule | No negative total or discount exceeding item value |

Each test has a concrete business objective. On execution, coverage may reveal a branch still unexecuted. The team should determine which rule that branch implements rather than adding a test calling the function with arbitrary data.

## 5. Evaluating Assertions and Test Quality

Assertions are conditions verifying actual outcomes against expected results. Good assertions check meaningful behavioral properties.

For instance, for an enrollment-creation API, assertions might check:

- Response status matches contract.
- Enrollment ID is generated.
- Enrollment links to the right learner and class.
- Initial status is accurate.
- Remaining seat count decrements exactly once.
- No duplicate records exist.
- History records the right event.

Not every test needs to check every property. Choose assertions tied to the test's objective and avoid checking uncontracted implementation details.

### 5.1. Overly Weak Assertions

These examples are usually insufficient:

- Checking only that response is non-null.
- Checking only that HTTP status is 2xx.
- Checking only that a function throws no exception.
- Checking only that a list has at least one item.
- Checking only that status is non-empty.
- Calling a method and verifying nothing about the outcome.

Weak assertions let bugs slip through. For example, checking a list is non-empty does not prove elements have the right order, content, or count.

### 5.2. Assertions Overly Coupled to Implementation Details

Tests can also become brittle by asserting internal details not guaranteed by contract. Examples:

- Checking exact call order of private methods when order does not affect behavior.
- Checking internal variable names or class internals.
- Asserting a specific SQL string when the contract only specifies data outcomes.
- Comparing full logs containing timestamps or unstable random IDs.

Prefer outcomes observable via public interfaces, APIs, data state, and confirmed contracts. Unit tests can still inspect internal components when appropriate, yet assertions should reflect component responsibilities.

### 5.3. Tests Must Fail When Behavior Is Wrong

A useful review question is: "If the software returned the wrong result here, would this test fail?"

If the answer is no, the test does not prove that behavior. Verify by checking:

- Do assertions compare against concrete values?
- Does the test verify post-action state?
- Does input data actually trigger the target branch?
- Would the test still pass if the target call were omitted?
- Could an erroneous change still pass the test?

## 6. Using Mutation Testing to Assess Fault Detection

Mutation testing introduces small intentional changes into code—called mutants—and checks whether the test suite detects them. Examples:

- Changing `>=` to `>`.
- Changing `AND` to `OR`.
- Changing a 10% discount rate to 5%.
- Dropping a validation condition.
- Altering return values.
- Removing a state update statement.

If tests fail when a mutant is applied, the mutant is considered killed. If tests still pass, the mutant survived, indicating the suite may not check the modified property.

Example:

~~~python
def calculate_discount(amount):
    if amount >= 500000:
        return amount * 0.10
    return 0
~~~

A mutant might change `amount >= 500000` to `amount > 500000`. If the test suite only uses 600000 and 400000, both versions return identical results. A test at exactly 500000 detects the difference.

### 6.1. Mutation Score

A common calculation:

\[
\text{Mutation score} =
\frac{\text{Killed mutants}}
{\text{Evaluable mutants}}
\times 100\%
\]

Handle equivalent mutants separately—code changes that produce no observable behavioral change within scope. Unrunnable mutants or mutants excluded by tool rules must also be documented explicitly rather than silently folded into or dropped from the denominator.

Mutation score provides one view into detection capability for a set of simulated faults. It does not prove all real defects will be caught and does not replace reviewing requirements, risks, or coverage.

### 6.2. Using Surviving Mutants to Improve Tests

When a mutant survives:

1. Identify the change introduced by the mutant.
2. Identify input conditions that alter behavior.
3. Check whether requirements specify that behavior.
4. If yes, add a test with assertions verifying the behavior.
5. If requirements are unclear, clarify rules before setting expectations.
6. If the mutant is equivalent, document rationale and exclude per process.
7. Re-run tests and confirm the mutant is caught.

Do not add assertions solely to kill a mutant if those assertions enforce details outside requirements or contracts.

## 7. Ways Coverage Rises Without Adding Value

Certain practices increase percentages while making suites less reliable or harder to maintain.

### 7.1. Calling Code Without Verifying Outcomes

Tests merely call functions or endpoints to execute code. No assertions check outcomes. This is classic coverage padding.

Remedy: define the behavior to verify and add grounded assertions; if there is no objective, consider removing the test.

### 7.2. Adding Tests with Arbitrary Data

New tests use random values just to enter an uncovered branch. Data may fail to represent business partitions or lack reproducibility.

Remedy: apply equivalence partitioning, boundary values, decision tables, and state models to pick data. Record the partition or rule the test represents.

### 7.3. Packing Unrelated Objectives into One Test

One long test traverses many branches yet makes it hard to tell which step failed. When an assertion fails, diagnosis wastes time.

Remedy: split tests by independent behaviors or objectives. Keep high-value end-to-end tests for integrated flows alongside smaller tests isolating critical rules.

### 7.4. Testing Unstable Internal Details

Tests verify implementation mechanics rather than behavior. Refactoring that preserves behavior still breaks tests.

Remedy: verify contracts and observable outcomes; check internals only when that responsibility must be verified at that test level.

### 7.5. Ignoring Initial Data and State

A test achieves coverage in one run yet depends on leftover data from an earlier test. When run alone or in parallel, it fails.

Remedy: establish explicit preconditions, use reproducible fixtures, isolate data, and clean up per rules.

### 7.6. Excluding Code from Reports to Polish Percentages

Excluding files or branches from measurement can be valid with clear technical reasons, such as generated code or out-of-scope modules. Excluding code merely because it is hard to test hides gaps.

Remedy: document exclusion scope, rationale, approver, and denominator impact. Never alter coverage settings merely to meet a reporting threshold.

## 8. Handling Uncovered Code Responsibly

Not every line of code needs a direct test. You may encounter:

- Generated or framework code.
- Very thin adapters that merely forward data.
- Defensive branches for states impossible under contracts.
- Platform code tied to specific environments or hardware.
- Legacy compatibility code.
- Dead code with no call paths.
- Error branches requiring special environments to trigger.

Evaluate each case individually rather than applying a blanket rule.

| Case | Question to ask | Action |
|---|---|---|
| Uncovered business code | Is there an untested rule or risk? | Design behavior-driven tests |
| Hard-to-trigger error branch | Can dependencies or errors be simulated safely? | Create tests with appropriate stubs, mocks, or fault injection |
| Unreachable code | Is there evidence from models or flow analysis? | Document, evaluate dead code cleanup, or adjust scope |
| Generated code | Does the tool have an exclusion policy? | Apply consistent configuration and document clearly |
| Out-of-scope code | Is there a confirmed project rationale? | Record exclusion transparently without hiding gaps |
| Unclear ownership | Who owns the behavior and requirement? | Clarify with the owner before concluding |

### 8.1. Uncovered Because a Branch Cannot Occur

For instance, a function checking enum values has a `default` branch. Schemas and data types may guarantee only defined values enter the function. Still, bad data can arrive through integrations, legacy records, or deserialization.

Before excluding the branch, inspect all data paths that can invoke the function. If invalid values can arrive, the branch may be an important safeguard needing tests. If impossible under contracts and earlier layers validate it, document the rationale and handle per project policy.

## 9. Combining Coverage with Requirement and Risk Traceability

Structural coverage speaks to executed code. Requirement traceability speaks to verified behavior. Both perspectives complement each other.

A traceability matrix can combine:

| Requirement ID | Behavior to verify | Test case | Risk | Related coverage |
|---|---|---|---|---|
| REQ-DISC-01 | Cart meeting threshold gets 10% off | TC-DISC-01, TC-DISC-03 | High | Threshold-met branch |
| REQ-DISC-02 | Cart below threshold gets no discount | TC-DISC-02 | Medium | Below-threshold branch |
| REQ-ACC-03 | Locked account cannot apply coupon | TC-DISC-04 | High | Account-check branch |
| REQ-DISC-04 | Discount never exceeds item value | TC-DISC-05 | High | Result-cap branch |

Coverage helps spot untested code segments, while the requirements matrix verifies tests target business objectives. Covered code may still lack tests for a requirement; a requirement with a test whose data misses the right branch is also a gap.

### 9.1. Prioritizing Gaps by Risk

Not every uncovered line has equal importance. When deciding next steps, consider:

- Impact if behavior fails.
- Likelihood of failure.
- Number of affected users or workflows.
- Data or transactions at risk of loss.
- Sensitivity around security and permissions.
- Detectability in later environments.
- Incident history or recent code changes.

For example, a payment-error branch usually outweighs an auxiliary message-formatting branch. Still, the formatting branch needs tests if requirements or risks demand it.

## 10. Choosing Appropriate Coverage Targets

No single percentage suits every project. Coverage targets should reflect system type, risk level, regulations, suite maturity, and maintenance cost.

When establishing targets, clarify:

- Which metric is tracked: line, statement, branch, condition, or another criterion.
- Which code scope is counted.
- Whether targets apply project-wide or per component.
- Whether new code has separate thresholds.
- Which code categories are excluded and why.
- What happens when thresholds are not met.
- Who reviews exceptions.
- How drops due to valid changes or refactoring are handled.

Some teams use thresholds as CI warning signals. Thresholds must not become an excuse for meaningless tests or excluding hard-to-test code. If a high-risk component needs deeper verification, set stricter criteria for that component rather than relying solely on a global percentage.

### 10.1. Coverage of New Code vs. Existing Code

You can track changed code separately in pull requests. This keeps focus on new behavior and prevents legacy areas with low coverage from obscuring current change quality.

However, coverage of new code must still be read alongside tests and requirements. A new line can execute without being verified. When changes touch existing flows, run regression tests and assess related scope.

### 10.2. Trends Matter More Than Single Numbers

Tracking coverage over time helps detect:

- Whether new components receive corresponding tests.
- Coverage drops following refactors or scope changes.
- Areas that persistently leave branches untested.
- Deleted or disabled tests eroding scope.
- Rising percentages without matching gains in mutation score or assertion quality.

Interpret trends alongside change context. A coverage dip might stem from adding meaningful new code; investigate before assuming quality declined.

## 11. Example: High Coverage Yet Bugs Slip Through

Consider a shipping fee function:

~~~python
def shipping_fee(weight, express):
    if weight <= 2:
        fee = 20000
    else:
        fee = 35000

    if express:
        fee += 15000

    return fee
~~~

A test suite may run both weight branches and both outcomes of `express`, achieving branch coverage for both decisions. Yet if tests check only that the function returns a positive number, a bug adding 10,000 VND by mistake still slips through.

Tests with stronger assertions:

~~~python
def test_standard_fee_for_light_package():
    assert shipping_fee(2, False) == 20000

def test_express_fee_for_heavy_package():
    assert shipping_fee(3, True) == 50000
~~~

These two tests check two concrete combinations and verify exact values. Still, consider:

- Zero or negative weight if inputs can include them.
- Weight at 2 kg and just above 2 kg.
- Missing or wrongly typed `express` if contracted.
- Fee values after applying other policies.
- Weight rounding or units if applicable.

Coverage shows which branches ran; equivalence partitioning and boundary values select data; assertions verify outcomes. All three work together for a meaningful suite.

## 12. Review Existing Tests Before Adding New Ones

When coverage falls short, do not rush to add new tests. First check whether existing tests already target that behavior yet configuration or data failed to trigger it.

Review steps:

1. Locate tests calling the relevant component.
2. Read input data and preconditions.
3. Check which branches or conditions were not triggered.
4. Check whether assertions verify required behavior.
5. Check whether tests are skipped, filtered out of the suite, or excluded from CI.
6. Check whether fixtures construct the right state.
7. Decide whether to expand an existing test or create a dedicated test.

Expand an existing test when objective and data are tightly aligned. Create a separate test when testing independent behavior, needing different preconditions, or aiming for clearer failure diagnostics.

## 13. Assessing Stability and Maintainability

Tests are valuable only when stable and understandable. Raising coverage with flaky, order-dependent, or shared-state tests lowers trust in the entire suite.

Check:

- Does the test set up its own initial state?
- Does it rely on uncontrolled real-time clocks or networks?
- Does it use random data without a fixed seed?
- Can it run standalone and in parallel?
- Is there proper cleanup or rollback?
- Do assertions pinpoint what failed?
- Does the test duplicate another test's objective?
- When requirements change, can you tell which tests are affected?

If a test passes only when run after another test, it may depend on leftover state. Fix isolation before counting that test as reliable coverage evidence.

## 14. Test Case Evaluation Template

Use this template to check whether a test provides real value or merely pads metrics:

| Question | Required evidence |
|---|---|
| Which requirement does the test protect? | Documented Requirement ID or risk |
| What intentional inputs are used? | Representative, boundary, or concrete state values |
| Which branch needs execution? | Related condition or Transition ID |
| What is the expected result? | Concrete value, state, response, or effect |
| Do assertions catch wrong behavior? | Test fails when output deviates from expectations |
| Is data reproducible? | Clear fixtures and preconditions |
| Is the test stable? | Repeatable, isolated, and order-independent |
| What coverage does it contribute? | Executed lines, branches, or conditions |
| Is there reason to keep the test? | Testing value weighed against maintenance cost |

A test does not have to increase coverage to hold value. For example, a regression test may re-verify already-covered code while guarding against a severe past defect. Conversely, a test that raises coverage without useful assertions may not be worth keeping.

## 15. Process for Using Coverage in the Testing Lifecycle

Follow this lifecycle workflow:

1. **Set testing objectives:** define requirements, risks, and behaviors to verify.
2. **Design tests:** apply partitioning, boundary values, decision tables, state transitions, or suitable techniques.
3. **Write assertions:** specify concrete outcomes tests must check.
4. **Execute suite:** run tests in a reproducible environment.
5. **Collect coverage:** record tool, version, scope, and metrics.
6. **Investigate gaps:** identify which behavior corresponds to uncovered code.
7. **Decide actions:** add tests, fix tests, clarify requirements, clean up dead code, or record justified exclusions.
8. **Evaluate quality:** check assertions, stability, mutation results, or fault-detection power where appropriate.
9. **Update traceability:** link tests to requirements and risks.
10. **Report:** separate coverage from Pass/Fail results, Blocked tests, and untested areas.

### 15.1. Pre-Sign-Off Checklist

- Does every test have a linked objective or requirement?
- Does data represent concrete partitions or conditions?
- Do assertions verify meaningful outcomes?
- Would tests fail if behavior were wrong?
- Have critical branches been reviewed?
- Have uncovered areas been investigated from a business perspective?
- Do excluded branches have documented rationale?
- Are there duplicate tests or tests calling code without verification?
- Are tests stable and independently runnable?
- Do reports separate coverage from Pass rates?

## 16. Common Pitfalls

**Setting a 100% target for all code without considering risk:** This encourages pointless tests for out-of-scope or un-triggerable code. Define metrics, scope, and rationale behind targets.

**Treating line coverage as proof of right behavior:** An executed line does not mean outcomes were verified. Use concrete assertions.

**Blindly adding tests for every uncovered branch:** The branch may be irrelevant, impossible, or require clarifying requirements first. Investigate before writing tests.

**Calling functions without checking outcomes:** Tests raise coverage without catching defects. Verify appropriate values, state, or effects.

**Writing overly weak assertions:** Checking non-null responses or 2xx codes misses bad data. Verify key contractual properties.

**Asserting unstable implementation details:** Tests break on refactoring even when behavior is unchanged. Prefer contracts and observable outcomes.

**Excluding code to meet thresholds:** This hides risk. Record rationale, scope, and exclusion approvers.

**Equating coverage with mutation score:** Both metrics measure different things. Use them complementarily when suitable.

**Ignoring stability:** Order-dependent or shared-data tests produce unreliable reports. Isolate and make tests reproducible.

**Failing to link tests to requirements:** Teams can hit high percentages without proving key business rules were verified. Maintain traceability.

## Conclusion

Structural coverage is a tool for seeing what code executed and finding areas to investigate, not a direct measure of behavioral correctness. Designers should start from requirements and risks, write tests with concrete inputs and assertions, and then use line, branch, or condition coverage to spot gaps. Add tests only when behavior needs verification; evaluate infeasible branches and excluded code with clear rationale; and combine traceability, stability, and mutation testing where appropriate. That way, the test suite protects real behavior instead of merely inflating a number in a report.
