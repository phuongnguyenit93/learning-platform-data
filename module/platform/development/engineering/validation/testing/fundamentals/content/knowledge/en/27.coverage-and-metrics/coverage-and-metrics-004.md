# Why Executing Code Does Not Mean Verifying Correct Behavior

> **Chapter:** Coverage and Metrics  
> **Module:** VALIDATION_TESTING_FUNDAMENTALS — builds software testing foundations from distinguishing error, defect, and failure to verification, validation, test levels, and test types; designing test cases, preparing data and environments, selecting manual or automated testing, logging defects, and evaluating coverage by risk.

## 1. Executing Code Does Not Guarantee Testing What Matters

A ticket-pricing function applies a discount code. A test calls the function, receives a number, and completes successfully. The tool reports 100% statement coverage. Yet the test only checks that the result is greater than 0. If the function miscalculates 250,000 VND as 270,000 VND, the test still PASSES.

Another case: a test calls the booking creation API, gets HTTP 200, and confirms the response exists. Code on the success branch executed, but the test did not check whether the booking belongs to the right customer, whether the total is accurate, or whether any ticket was issued. The system can produce corrupt data while coverage keeps rising.

**Code coverage** measures which parts of the source code or control structures executed during a test suite. **Behavioral verification** determines whether observed results satisfy defined requirements, contracts, rules, or invariants.

The two are related but do not replace each other:
- Code coverage shows which parts of code tests reached according to the measured coverage type.
- Assertions/oracles show what tests checked and whether the outcome is right.
- Requirements coverage shows which requirements have tests or evidence.
- Risk coverage shows which major risks were checked deeply enough.
- Test effectiveness shows whether tests can detect significant defects.

A test can execute many lines without useful assertions. Another test can verify a critical behavior through the API or UI while executing only a small slice of code. The goal is not a huge coverage number; the goal is adequate evidence for the behaviors and risks requiring protection.

### Learning Objectives

After this lesson, learners can:
- Explain why code execution does not equal verifying correct behavior.
- Distinguish statement, line, branch, condition, MC/DC, function, and path coverage.
- Distinguish code coverage from requirements, test, data, and risk coverage.
- Read and calculate coverage ratios with clear denominators and scopes.
- Identify tests with high coverage yet weak assertions or wrong oracles.
- Use coverage to locate unexecuted regions and formulate follow-up testing questions.
- Combine coverage with mutation testing, requirement reviews, and risk analysis.
- Write honest coverage reports stating limitations and improvement actions.

## 2. Execution, Assertion, and Oracle Are Three Distinct Steps

A test typically involves at least three activities:

1. **Execution:** running the program with specific inputs and conditions.
2. **Observation:** collecting outputs, states, events, responses, or side effects.
3. **Verification:** comparing observations against expected results using an oracle and assertions.

Example:

~~~typescript
function finalPrice(amount: number, discount: number): number {
  return amount - discount;
}

test("calculates a discounted price", () => {
  const actual = finalPrice(300000, 50000);
  expect(actual).toBeGreaterThan(0);
});
~~~

The test calls the function and executes its statements. However, the assertion only proves the result exceeds 0. Outputs of 260,000 or 270,000 would PASS even though expected is 250,000.

A stronger assertion:

~~~typescript
expect(finalPrice(300000, 50000)).toBe(250000);
~~~

Additional rules must also be checked, such as non-negative discounts, discounts not exceeding amount, currency/rounding, and policy caps. An accurate assertion for one input does not prove the entire rule holds.

### 2.1. Role of the Oracle

A test oracle is the reference determining whether an actual result is right. Sources include:
- Requirements and acceptance criteria.
- Business rules or policies.
- API/event contracts.
- Data invariants.
- Approved standards or formulas.
- Independently verified reference outputs.

Do not mechanically copy the implementation's own output as expected. If code and test share the same wrong formula, both agree while remaining wrong for the business.

### 2.2. Weak Assertions Create False Coverage

The following assertions are usually insufficient alone:
- Response exists.
- Status is in the 2xx range.
- Value is truthy.
- Collection is non-empty.
- No exception thrown.
- Function was called.
- Screen has an element.

They can be useful parts of a test, but must be paired with conditions tied to the objective: values, states, permissions, uniqueness, side effects, or user-visible content.

## 3. What Does Code Coverage Measure?

Code coverage tools record code units or control structures executed during test runs, then compare against the scope the tool considers measurable.

For example, a tool may report:
- 85% statements.
- 72% branches.
- 91% functions.
- 78% lines.

These percentages do not mean “85% quality” or “72% of defects found.” Each coverage type answers a narrow, distinct question.

### 3.1. Measurement Scope Must Be Defined

Before reading numbers, clarify:
- Which source code is coverage computed for?
- Are generated code, vendor code, or migrations excluded?
- Which tests are included: unit, integration, E2E, or all?
- Which build/commit was executed?
- Which tool and version?
- Is transpiled/generated code measured or original source?
- Which files are excluded and why?
- Does the report include skipped or flaky tests?

Two reports both showing 80% may be incomparable if denominators, coverage types, or scopes differ.

## 4. Statement Coverage and Line Coverage

**Statement coverage** measures the proportion of executable statements executed at least once. **Line coverage** measures the proportion of lines marked as executed by the tool according to its definition.

Example:

~~~typescript
function holdSeat(available: boolean): string {
  const message = "Seat unavailable";
  if (available) {
    return "HELD";
  }
  return message;
}
~~~

If a test only calls `holdSeat(true)`:
- Function declaration line executes.
- Statement declaring `message` executes.
- Condition is evaluated.
- Branch returning `HELD` executes.
- Branch returning `message` remains unexecuted.

Line/statement coverage may still appear fairly high, yet the test never checked seat unavailability.

### 4.1. Limitations of Line Coverage

One line can contain multiple expressions or conditions. That line executing does not prove every expression on the line was evaluated with different values.

Example:

~~~typescript
if (isAuthenticated && hasPermission && isOwner) {
  return showBooking();
}
~~~

One run with all three conditions true executes the `if` line, but does not check cases where individual conditions are false. Tests may miss authorization bugs.

### 4.2. When Is Statement/Line Coverage Useful?

- Locating files or code sections untouched by tests.
- Identifying completely unobserved execution regions.
- Tracking trends after changes.
- Supporting review of newly added branches.

Do not use line coverage as standalone proof that logic has been verified.

## 5. Branch Coverage and Decision Coverage

**Branch coverage** measures which outcome branches of decisions executed. For an `if`, both true and false branches typically need to run; for `switch`, cases/branches must be covered as defined by the tool.

Example:

~~~typescript
function checkoutAllowed(
  authenticated: boolean,
  hasPermission: boolean
): boolean {
  if (authenticated && hasPermission) {
    return true;
  }
  return false;
}
~~~

Two tests:
- `authenticated=true`, `hasPermission=true`.
- `authenticated=false`, `hasPermission=true`.

These execute both true and false branches of the decision. Yet the second test does not prove `hasPermission=false` was tested independently.

### 5.1. Branch Coverage Does Not Guarantee Every Condition Was Tested

For decision `A && B`, you can obtain both true and false outcomes without letting `A` and `B` each independently affect the result.

Example:
- Test 1: `A=true`, `B=true` → decision true.
- Test 2: `A=false`, `B=true` → decision false.

There is no test with `A=true`, `B=false`. If code contains a bug bypassing permission in one case, branch coverage may fail to reveal the gap.

### 5.2. Decision Coverage and Branch Coverage

Standards or tools may use the terms decision/branch with different definitions and counting rules. In reports, specify the tool and metric definition. Do not assume all systems measure these two identically.

## 6. Condition Coverage

**Condition coverage** measures whether each atomic Boolean condition takes both `true` and `false` values at least once.

With:

~~~typescript
if (isAuthenticated && hasPermission && isOwner) {
  showBooking();
}
~~~

The conditions are:
- A = `isAuthenticated`.
- B = `hasPermission`.
- C = `isOwner`.

A condition-coverage suite needs data making each condition `true` at least once and `false` at least once.

However, condition coverage alone does not guarantee both overall true and false decision outcomes, nor does it necessarily prove each condition independently alters the decision.

## 7. Modified Condition/Decision Coverage (MC/DC)

**MC/DC** requires demonstrating that each atomic condition can independently change the decision outcome, while other conditions are held appropriately according to the applied MC/DC method.

MC/DC is used in high-assurance domains such as aviation or safety-critical software. Not every project requires MC/DC; select it based on standards, failure consequences, and assurance needs.

For decision:

~~~typescript
A && B && C
~~~

An illustrative test set showing each condition independently changes the decision:

| Test | A | B | C | Decision |
|---|---:|---:|---:|---:|
| T1 | T | T | T | T |
| T2 | F | T | T | F |
| T3 | T | F | T | F |
| T4 | T | T | F | F |

- T1 and T2 prove the independent effect of A.
- T1 and T3 prove the independent effect of B.
- T1 and T4 prove the independent effect of C.

This is a simple example with AND conditions without short-circuit side effects. For more complex logic, apply the MC/DC definition and appropriate masking analysis. Do not use this table as an automatic rule for every expression.

## 8. Function Coverage

**Function coverage** measures the percentage of functions or methods called at least once in a test suite, per the tool's definition.

Function coverage finds unexecuted functions, but does not tell you:
- With how many inputs the function was called.
- Whether branches inside the function ran.
- Whether outputs are correct.
- Whether side effects are correct.
- Whether the function was called in valid states.

A function called once with normal input achieves 100% function coverage while error, boundary, and permission branches remain untested.

## 9. Path Coverage and Combinatorial Explosion Limits

**Path coverage** considers execution paths through a program's control structure. For a simple function, paths can be listed. With loops, recursion, concurrency, or many conditions, the path count can grow rapidly or become infinite.

For instance, three independent decisions can generate multiple branch combinations; loops can run 0, 1, 2, or many times; inputs and states expand the path space further.

Therefore:
- 100% path coverage is usually infeasible for real systems.
- Select paths by risk, boundary, and failure mode.
- Use decision tables, equivalence partitioning, and pairwise testing where appropriate.
- Document limitations and path-selection criteria.
- Do not claim “all paths tested” without evidence.

### 9.1. Path Differs from Branch

Branch coverage only requires each decision branch to execute. Path coverage examines path combinations across multiple decisions. You can achieve branch coverage while missing many path combinations.

## 10. Comparing Code Coverage Types

| Metric | What does it measure? | What does it NOT prove? |
|---|---|---|
| Line | Code lines executed. | Correct values or all conditions executed. |
| Statement | Statements executed. | Correct behavior or all branches executed. |
| Function | Functions/methods called. | Function internals thoroughly checked. |
| Branch/decision | Decision branch outcomes. | Independent conditions or all paths. |
| Condition | Each condition took true and false. | Decision outcomes or full independence. |
| MC/DC | Each condition independently affects decision. | Requirement correctness or all system behaviors. |
| Path | Paths through control structures. | All inputs, states, timing, or concurrency. |

Metrics relate to each other but are not interchangeable. Report specific metric names instead of just writing “coverage.”

## 11. Requirements Coverage and Test Coverage

Code coverage focuses on source code. **Requirements coverage** focuses on whether requirements/acceptance criteria are linked to tests or evidence. **Test coverage** can be used broadly to refer to the scope of tests designed/executed against the test basis; define it clearly in reports.

Requirement examples:
- AC-01: Customer can hold an available seat.
- AC-02: No two ACTIVE holds exist for the same show/seat.
- AC-03: Customer cannot view bookings of another tenant.
- AC-04: Duplicate payment callbacks do not issue duplicate tickets.

A test suite can traverse many lines of code without any test for AC-03. Conversely, AC-03 can be checked via API and security tests without covering all code in the authorization service.

### 11.1. Traceability Matrix

| Requirement | Test case | Test type | Status | Evidence |
|---|---|---|---|---|
| AC-01 | TC-HOLD-001 | API + UI | PASS | Run 501 |
| AC-02 | TC-HOLD-014 | Integration/concurrency | BLOCKED | DB env unavailable |
| AC-03 | TC-AUTH-008 | API security | PASS | Run 503 |
| AC-04 | TC-PAY-021 | Contract + integration | NOT RUN | No sandbox window yet |

Traceability reveals requirements lacking tests, blocked tests, and requirements tested at only one layer. Do not treat written tests as executed tests; do not treat one PASS test as full requirement coverage.

## 12. Risk Coverage: Prioritizing What Can Cause Harm

**Risk coverage** examines whether identified risks have been tested with appropriate evidence. One risk may span multiple requirements, multiple tests, and multiple testing layers.

Risk assessment typically weighs:
- Likelihood.
- Impact severity.
- Affected user/data scope.
- Detectability before causing harm.
- Complexity and dependencies.
- Defect history or recent changes.

### 12.1. Ticketing Risk Register Example

| Risk ID | Risk | Risk level | Required evidence |
|---|---|---|---|
| R-01 | Two customers hold the same seat simultaneously | High | Concurrency/integration tests and invariants |
| R-02 | Charging wrong total amount | High | Unit, API, and payment integration |
| R-03 | Cross-tenant booking leak | Very high | Authorization/security tests |
| R-04 | Duplicate callback issues duplicate ticket | High | Idempotency/replay tests |
| R-05 | Alignment glitch on rarely used page | Low | Visual/manual check per support scope |

Risk coverage should not be a simple “has test” checkbox. Verify whether tests ran, their results, environment reliability, and residual risk.

### 12.2. Risk-Weighted Coverage

Weights can summarize risk coverage, provided the calculation is published.

Example:
- Very high: weight 5.
- High: weight 3.
- Medium: weight 2.
- Low: weight 1.

Suppose there are 4 risks:
- R-01, weight 5, has appropriate PASS evidence.
- R-02, weight 3, has PASS evidence.
- R-03, weight 5, only has a designed test, not run yet.
- R-04, weight 2, has PASS evidence.

Counting only risks with appropriate PASS evidence, the weighted percentage is:

\[
\frac{5+3+2}{5+3+5+2}\times 100 \approx 66.7\%
\]

Do not count R-03 as covered merely because a test was written. Separate planned, executed, passed, failed, and blocked. Weights are a team management model, not exact defect probabilities.

## 13. Data Coverage and Boundary Coverage

A test suite can cover many statements using only one simple dataset. Evaluate whether data represents critical equivalence partitions, boundaries, and states.

### 13.1. Equivalence Partitions

Partition inputs into groups expected to behave equivalently:
- Valid ticket quantity.
- Quantity equal to 0.
- Negative quantity.
- Quantity exceeding limit.
- Wrong data type.

Each partition needs at least one representative test; high-risk groups may need more.

### 13.2. Boundary Value Coverage

For quantity limits from 1 to 8:
- 0: below boundary.
- 1: at lower boundary.
- 2: near lower boundary.
- 7: near upper boundary.
- 8: at upper boundary.
- 9: above boundary.

Boundary testing catches off-by-one defects that statement coverage does not expose.

### 13.3. State Coverage

For bookings:
- AVAILABLE.
- HELD.
- EXPIRED.
- CONFIRMED.
- CANCELLED.

Identify valid transitions and rejected states. A test may execute the same function while passing only through AVAILABLE, missing other states.

## 14. API, UI, and Integration Coverage

Coverage applies beyond source code. Track the scope of endpoints, roles, workflows, and browser states checked.

### 14.1. API Coverage

Dimensions to consider:
- Endpoint and method.
- Success/error responses.
- Authentication/authorization.
- Validation and boundaries.
- Role/tenant.
- State transitions.
- Idempotency/concurrency.
- Pagination/filtering/sorting.
- Version compatibility.
- Rate limits and failure modes.

Calling an endpoint does not mean all behaviors of that endpoint were checked.

### 14.2. UI Coverage

Dimensions may include:
- User journeys and tasks.
- Pages/components.
- Loading/empty/error/success states.
- Roles and permissions.
- Keyboard/accessibility.
- Viewports/browsers/devices.
- Validation and recovery.
- Responsive/visual behavior.

Do not use screen-open counts as UI coverage. Specify which behaviors and states were verified.

### 14.3. Integration Coverage

Examine boundaries:
- Service ↔ database.
- Producer ↔ broker ↔ consumer.
- Application ↔ payment provider.
- API gateway ↔ service.
- Identity provider ↔ application.
- File storage ↔ processing worker.

State clearly which dependencies are real, which are replaced by mocks/fakes, and which semantics remain unverified.

## 15. Coverage Reports: Read the Denominator Before the Percentage

Suppose a report shows:
- Statements: 420/500 = 84%.
- Branches: 70/100 = 70%.
- Functions: 48/50 = 96%.

You can conclude:
- According to the tool and report scope, 84% of statements executed.
- 30 branches did not execute.
- 2 functions were not called.

You cannot conclude:
- 84% of logic is right.
- 96% of functions are verified.
- Only 16% of defects remain.
- The release is safe.

### 15.1. Always Keep Numerator and Denominator

Reports should include:
- Covered/total.
- Percentage.
- Metric type.
- Scope/exclusions.
- Build/commit.
- Test suites included.
- Timestamp.
- Trend against baseline.
- Risky uncovered regions.

100% across 20 lines does not compare to 100% across 20,000 lines. Denominators and scope shape interpretation.

### 15.2. Exclusions Must Be Transparent

Generated or vendor code can be excluded with justification. Never exclude hard-to-test or high-risk code merely to inflate percentages. Every exclusion should have an owner, reason, and periodic review.

## 16. Coverage Trends and Coverage Gates

Coverage trends track changes over time or commits. A gate might require:
- Coverage does not drop below an agreed threshold.
- New code has adequate tests.
- No new critical regions are left uncovered.
- Key tests ran and PASSED.
- Risk coverage meets release criteria.

### 16.1. Thresholds Do Not Replace Review

An 80% gate can encourage improvement, yet also incentivize weak assertions or code exclusions. Gates must combine:
- Test quality reviews.
- Mutation testing or fault seeding where appropriate.
- Critical-path/risk coverage.
- Test execution status.
- Defect and flaky trends.

### 16.2. Coverage Drops Can Have Valid Reasons

Refactors, generated code, scope changes, or removing unused code can shift percentages. Inspect diffs and denominators instead of treating every dip as a quality regression.

## 17. Mutation Testing: Checking Whether Tests Catch Wrong Changes

**Mutation testing** introduces small intentional code changes (mutants), such as:
- Changing `>` to `>=`.
- Changing addition to subtraction.
- Removing a condition.
- Swapping `true` and `false`.
- Changing limits or return values.

Then run the test suite:
- **Killed mutant:** tests detect the change and fail as expected.
- **Survived mutant:** tests still PASS despite the code change.
- **Equivalent mutant:** change does not alter observable behavior within the relevant scope.
- **Invalid/unreachable mutant:** mutant cannot run or is invalid per the tool.

Mutation score is typically calculated as:

\[
\text{Mutation score} =
\frac{\text{Killed mutants}}
{\text{Valid non-equivalent mutants}}
\times 100
\]

Tools may use different classifications and denominators; read the tool's definitions.

### 17.1. Mutation Testing Exposes Weak Assertions

For instance, a test only checks that price exceeds 0. If `amount - discount` mutates to `amount + discount`, the test may still PASS. Surviving mutants show the test failed to distinguish right and wrong implementations in that scenario.

### 17.2. Limitations of Mutation Testing

- Equivalent mutants are hard to classify.
- Execution cost can be high.
- Does not cover all defect classes.
- Does not prove requirement completeness.
- Mutators may not produce domain-critical defects.
- High mutation scores can still miss risks outside analyzed code.

Use mutation testing selectively on critical logic and treat survivors as test-review prompts, not an absolute quality leaderboard.

## 18. Defect Seeding and Test Effectiveness

Another way to evaluate detection capability is injecting controlled simulated defects in a test environment:
- Wrong pricing formula.
- Removed permission check.
- Changed boundary condition.
- Removed deduplication.
- Dropped event.

If tests fail to detect them, review test design, data, oracle, or execution. Perform this only in safe, controlled, reversible environments.

Other metrics:
- Defect detection rate by scope and time.
- Escaped defects post-release.
- Reopen rate.
- Flaky test rate.
- Failure diagnosis time.
- Risk coverage.
- Requirement/test traceability.
- Test execution coverage.

No single metric represents test effectiveness. Examine multiple forms of evidence and context.

## 19. High-Coverage Tests That Still Lack Value

Common examples:
- Calling a function with no output assertions.
- Asserting every response is truthy.
- Asserting a mock was called without verifying contract behavior.
- Testing only the happy path.
- Skipping state or side-effect checks.
- Copying expected results from the actual implementation.
- Using data that fails to trigger important branches.
- Skipped tests silently included in an unclear percentage.
- Flaky tests rerun until passing.
- Disabled or un-awaited assertions.

### 19.1. Reviewing Test Quality with Questions

- If a plausible defect were introduced, would the test fail?
- Does the test verify an independent expected result?
- Do inputs activate the right behavior?
- Are necessary state changes and side effects checked?
- Do failure messages explain the deviation?
- Does the test run on the right build and environment?
- Are any risk areas left uncovered even though code executed?

## 20. Coverage Calculation and Interpretation Example

Suppose a module has 100 measurable statements. The test suite executes 82 statements:
\[
\text{Statement coverage} = \frac{82}{100}\times 100 = 82\%
\]

The same module has 40 branches, 28 executed:
\[
\text{Branch coverage} = \frac{28}{40}\times 100 = 70\%
\]

A requirement matrix has 12 acceptance criteria:
- 8 have executed tests that PASSED.
- 2 have tests that are BLOCKED.
- 1 has a designed test that is NOT RUN.
- 1 has no test.

You can report:
- 82% statement coverage.
- 70% branch coverage.
- 8/12 acceptance criteria with PASS evidence.
- 2 criteria blocked, 1 not run, 1 without tests.

Do not merge these metrics into one aggregate number. They have different denominators and meanings.

### 20.1. Distinguish Test Existence from Execution

| Status | Meaning |
|---|---|
| Designed | Test has been designed. |
| Implemented | Test has been written. |
| Executed | Test ran. |
| Passed | Test ran and matched expected. |
| Failed | Test ran and found a deviation. |
| Blocked | Cannot run/conclude due to conditions. |
| Not run | Not yet executed. |
| Inconclusive | Evidence insufficient to conclude. |

An implemented test does not mean a covered requirement. Failed tests can be vital defect evidence; do not omit them from coverage reports without explanation.

## 21. Process for Meaningful Coverage Improvement

1. Identify requirements, acceptance criteria, and risks.
2. Link test cases to the test basis.
3. Run tests and collect code coverage for required metrics.
4. Locate uncovered areas and understand why they did not execute.
5. Inspect assertions/oracles in executed areas.
6. Add boundary data, negative cases, state checks, and side effects.
7. Apply mutation testing/fault seeding to critical logic where suitable.
8. Add integration/security/UI evidence at needed boundaries.
9. Update traceability and the risk register.
10. Report numerators, denominators, exclusions, statuses, and residual risks.

### 21.1. Do Not Chase Percentages

If uncovered code is a branch handling failed payment data, risk may be high. If uncovered code is an unused generated adapter, risk may be lower. Investigate the significance of uncovered areas before setting priorities.

## 22. Practice Exercise

### Scenario

A team reports:
- Line coverage: 95%.
- Branch coverage: 80%.
- 100% of API endpoints called.
- 90% of test cases PASS.

After release, customers still encounter:
1. Certain discount codes miscalculate at the exact minimum threshold.
2. A tenant A user can view a booking belonging to tenant B.
3. Duplicate payment callbacks generate duplicate tickets.
4. The UI displays “Success” before the workflow completes.

**Tasks:**
1. Explain why current metrics do not prove correct behavior.
2. Identify missing coverage types for each issue.
3. Propose test basis/oracles for each defect.
4. Add boundary, authorization, idempotency, and async test cases.
5. Point out weak assertions likely present in the suite.
6. Propose how to apply mutation testing or fault seeding.
7. Design a risk coverage report showing PASS/FAIL/BLOCKED/NOT RUN statuses.
8. Propose a coverage gate that discourages gaming counts.
9. State limitations of conclusions after improvements.

### Suggested Solution

- Discount: add boundary/data coverage at exact thresholds, decision/condition cases, and exact-value assertions.
- Tenant isolation: add requirements/risk coverage and resource/tenant API security tests checking no data leaks in responses.
- Duplicate callback: add event/contract/integration tests, idempotency, and payment/ticket invariants.
- Premature UI success: add async workflow/UI state tests verifying success appears only in terminal states per contract.
- Mutation: mutate boundary operators, remove tenant or deduplication checks; verify whether tests fail.
- Report: keep code coverage, requirement coverage, risk coverage, and test execution statuses separate; list blocked/not run items and residual risks.

## 23. Checklist for Evaluating Coverage and Test Quality

**Metrics and Scope**
- [ ] Are line/statement/branch/condition/function/path metrics specified?
- [ ] Are numerators, denominators, and scope included?
- [ ] Are build, commit, tool, and test suites identified?
- [ ] Do exclusions have reasons and owners?
- [ ] Are percentages not interpreted as quality or defect counts?

**Behavior and Requirements**
- [ ] Do expected results have independent oracles?
- [ ] Are requirements/acceptance criteria linked to tests?
- [ ] Do assertions verify meaningful values/states/side effects?
- [ ] Are negative, boundary, and state cases considered?
- [ ] Do key API/UI/integration boundaries have evidence?

**Risk and Effectiveness**
- [ ] Do high risks have executed tests and clear results?
- [ ] Are blocked, failed, not run, and inconclusive separated?
- [ ] Are uncovered regions assessed for significance?
- [ ] Is mutation/fault seeding considered for critical logic?
- [ ] Are flaky tests and escaped defects tracked?
- [ ] Is residual risk disclosed?

## 24. Key Takeaways

**Executing code only proves code ran; it does not prove behavior is right.** Line, statement, function, branch, condition, MC/DC, and path coverage show which parts of program structure ran. Each metric has limitations and cannot replace assertions, oracles, or requirements.

To evaluate testing quality, combine code coverage with requirements/test traceability, data/boundary coverage, API/UI/integration coverage, and risk coverage. Inspect numerators, denominators, scope, exclusions, and execution statuses before interpreting percentages. Use mutation testing or fault seeding selectively to catch weak assertions; verify state, side effects, and high-consequence boundaries.

A good report does not merely say “90% achieved.” It states 90% of which metric, in which scope, which tests PASSED, what remains untested, residual risks, and next steps. Before concluding a suite is strong enough, ask: **“If a serious defect were introduced, which test would catch it, which assertion would fail, and what evidence proves the requirement was checked?”**
