# Statement Coverage and Behavior Left Unverified by Line Counts Alone

When running tests, a tool might report that 80%, 90%, or 100% of source code was executed. That number indicates how much of the measured code the tests passed through, but it does not by itself prove the program returns correct results. A statement may have run without an assertion checking its output; a conditional branch may never have been taken; or tests may use data too simple to expose defects.

**Statement coverage** measures the proportion of executable statements run at least once within the measured scope. It is useful for finding unexecuted code and gauging test suite breadth. However, statement coverage should not be confused with highlighted lines in a report, nor should a high percentage be treated as sufficient proof of behavior.

This lesson explains how to read statement coverage, distinguish it from line coverage and branch coverage, recognize behavior that remains unverified despite high percentages, and use coverage data to improve test cases with expected results, assertions, and traceability.

After this lesson, learners can:

- Explain what statement coverage measures and how to interpret its percentage.
- Distinguish statement coverage from line, branch, and condition coverage.
- Recognize cases where every statement ran yet a branch or behavior remains untested.
- Distinguish executing code from verifying results with assertions.
- Use coverage reports to find gaps, then add tests based on requirements and risk.
- Evaluate coverage limitations and avoid optimizing numbers at the expense of test quality.

## 1. What Is Statement Coverage?

Statement coverage is the proportion of executable statements recorded by a tool as having run at least once during test suite execution.

\[
\text{Statement coverage} =
\frac{\text{Number of executed statements}}{\text{Total executable statements in measured scope}}
\times 100\%
\]

For example, if the tool identifies 100 executable statements and tests ran through 85 of them, statement coverage is 85%.

A statement is counted as covered when execution flow passes through it. This metric does not necessarily indicate:

- Whether the result of the statement is correct.
- Which input values caused the statement to run.
- Whether all directions of a condition were tested.
- Whether return values or side effects were verified by assertions.
- Whether important state and data combinations were tried.

### 1.1. What Is an Executable Statement?

An executable statement is a unit of code that can be executed, such as an assignment, function call, return statement, data write operation, or control expression depending on the language and measurement tool.

Example:

```javascript
let fee = 30000;
if (eligibleTotal >= 500000) {
  fee = 0;
}
return fee;
```

Different tools may define measurement units and handle control expressions slightly differently. Therefore, when reading a report, know whether the tool is displaying statement coverage, line coverage, or another metric; do not infer the coverage type solely from editor colors.

### 1.2. Calculating the Percentage

Suppose a module has 40 executable statements in the measured scope. After running tests, the tool records that 32 statements were executed:

\[
\frac{32}{40} \times 100\% = 80\%
\]

An 80% result means 8 statements were not executed during that run. It does not mean 80% of requirements were tested or 80% of behavior is correct.

The percentage also depends on the measured scope. If directories, modules, generated code, or uninstrumented code are excluded, the denominator changes. When comparing two reports, ensure scope, tool, configuration, and calculation method are equivalent.

## 2. Statement Coverage Differs from Line Coverage

Line coverage measures code lines executed as determined by the tool. Statement coverage measures statements. The two metrics may be close, yet they are not identical.

A single line can contain multiple statements:

```javascript
fee = 0; audit("discount applied");
```

If only part of a line is executed in a particular language or instrumentation approach, line coverage may not accurately reflect individual statements. Conversely, one statement can span multiple lines:

```javascript
const eligible =
  account.active &&
  order.total >= minimum;
```

Tools may report by line, statement, expression, or branch. Read the definitions for the tool and version in use.

| Metric | Primary measurement unit | Question answered |
|---|---|---|
| Line coverage | Code lines recorded as executed | Which lines ran? |
| Statement coverage | Executable statements | Which statements ran? |
| Branch coverage | Branches/targets of a decision | Was each direction of a condition traversed? |
| Condition coverage | Component Boolean conditions | Has each sub-condition evaluated to both true and false? |

A report with 100% line coverage does not necessarily have 100% branch coverage. Similarly, 100% statement coverage does not prove every condition or every input combination was tested.

## 3. Example: 100% Statement Coverage While Missing a Branch

Consider a shipping fee calculation function:

```javascript
function shippingFee(eligibleTotal) {
  let fee = 30000;

  if (eligibleTotal >= 500000) {
    fee = 0;
  }

  return fee;
}
```

The business rule is:

- Eligible total under 500,000 VND: fee is 30,000 VND.
- Eligible total 500,000 VND or above: free shipping.

Suppose the test suite only calls the function with `eligibleTotal = 600000` and checks that the result equals 0:

```javascript
test("free shipping when threshold reached", () => {
  const actual = shippingFee(600000);
  expect(actual).toBe(0);
});
```

In this run:

- `let fee = 30000` ran.
- The condition `eligibleTotal >= 500000` was evaluated.
- The statement `fee = 0` ran.
- `return fee` ran.

Every executable statement in the example was traversed at least once, so statement coverage can reach 100%. Yet the condition was only tested in the true direction. The false direction—an order below the threshold—was never run. Returning a 30,000 VND fee remains unverified.

### 3.1. Adding Tests for the Missing Branch

```javascript
test("charge fee when below threshold", () => {
  const actual = shippingFee(499999);
  expect(actual).toBe(30000);
});

test("free shipping at exact threshold", () => {
  const actual = shippingFee(500000);
  expect(actual).toBe(0);
});

test("free shipping above threshold", () => {
  const actual = shippingFee(500001);
  expect(actual).toBe(0);
});
```

The new tests verify both directions of the condition and three key values around the boundary. Statement coverage may still be 100%, but branch coverage and boundary value coverage are improved.

### 3.2. What Is Proven?

When the `499999` test runs and the assertion confirms a 30,000 VND fee, the team has evidence for the below-threshold case. When the `500000` test runs and the assertion confirms a fee of 0, the team has evidence that the boundary is inclusive. The `500001` test verifies above the threshold.

Executed statement counts do not substitute for these specific outcomes. To conclude that behavior is right, proper oracles and assertions are required.

## 4. Executing a Statement Does Not Mean Verifying Behavior

Coverage records that code ran; assertions verify what happened against expected results. A test can raise coverage without checking the outcome.

Example:

```javascript
test("call fee calculation function", () => {
  shippingFee(600000);
});
```

This test calls the function and may mark the statements as covered. Yet no assertion checks the actual fee. If the function returned `30000` instead of `0`, the test could still pass.

A test that verifies the outcome:

```javascript
test("free shipping when threshold is met", () => {
  expect(shippingFee(600000)).toBe(0);
});
```

Assertions should check what matters under the requirements. Do not merely assert that a function does not throw if the contract also specifies return values, state, or side effects.

### 4.1. Types of Things to Assert

- **Return values:** fees, totals, status codes, or output data.
- **State:** order, account, session, or object state after the operation.
- **Side effects:** created records, emitted events, updated balances.
- **Absence of effects:** no debit when a transaction is declined; no invalid data persisted.
- **Dependency interactions:** external services called the right number of times with the right parameters, or not called when input is rejected.
- **Error details:** error code and offending field per contract.

### 4.2. Weak Assertions vs. Meaningful Assertions

Suppose a withdrawal feature must deduct the exact amount when a transaction succeeds.

Weak assertion:

```javascript
expect(response.status).toBe(200);
```

More meaningful assertions:

```javascript
expect(response.status).toBe(200);
expect(response.body.transaction.status).toBe("COMPLETED");
expect(account.balance).toBe(previousBalance - requestedAmount);
expect(cashDispenser.dispensedAmount).toBe(requestedAmount);
```

This example checks the response, transaction status, balance, and dispensed amount. In real tests, expected values should be derived from inputs or an independent oracle, not copied back from the output under test.

## 5. What Do Branch Coverage and Condition Coverage Add?

Statement coverage can reach 100% even when a decision only goes one way. Branch coverage focuses on decision branches or targets, such as the true and false branches of an `if`.

### 5.1. Branch Coverage

For an `if/else` condition, there are two branches:

```javascript
if (accountActive) {
  allowTransaction();
} else {
  rejectTransaction();
}
```

If tests only use an active account, the `allowTransaction` branch runs while the `rejectTransaction` branch does not. Branch coverage for this decision is 50% under a two-branch count.

To achieve 100% branch coverage, at least one test for `accountActive=true` and one for `accountActive=false` are needed, provided both branches are feasible and recognized by the measurement tool.

### 5.2. Condition Coverage

A decision can comprise multiple Boolean conditions:

```javascript
if (isMember && eligibleTotal >= 500000) {
  applyDiscount();
}
```

The two component conditions are:

- `isMember`.
- `eligibleTotal >= 500000`.

Condition coverage checks whether each component condition has taken both true and false values. One test for a member meeting the total threshold and one test for a non-member may cover some values, yet due to short-circuiting, the second condition might not be evaluated when the first is false.

Therefore, select data so each condition is actually evaluated to both values. Branch coverage and condition coverage measure different aspects; achieving one does not automatically prove the other is achieved.

For example, with `A && B`, the following two tests can traverse both decision outcomes:

| Test | A | Is B evaluated? | Value of B if evaluated | Decision outcome |
|---|---|---|---|---|
| BC-01 | True | Yes | True | True |
| BC-02 | False | No, due to short-circuiting | No value in this evaluation | False |

Both tests traversed the true and false branches, so 100% branch coverage can be achieved for this decision. However, condition B was only evaluated as true; there is no evidence B can be false. To cover both values of B, add a test with `A=True, B=False`. This shows why branch coverage does not automatically imply condition coverage.

### 5.3. Condition Example Table

| Test | isMember | eligibleTotal >= 500,000 | Result |
|---|---|---|---|
| COV-01 | True | True | Apply discount |
| COV-02 | True | False | Do not apply |
| COV-03 | False | True | Do not apply |
| COV-04 | False | False | Do not apply |

The four combinations above represent all combinations of the two conditions. In some problems, reductions can be made based on coverage goals and expression evaluation properties; however, do not drop combinations needed to prove each condition has an independent effect.

### 5.4. MC/DC in High-Assurance Systems

Modified Condition/Decision Coverage (MC/DC) is a stricter criterion commonly seen in safety-critical domains and systems with high assurance requirements. Each component condition must be shown to independently change the decision outcome while other conditions are held appropriately.

For example, with `A AND B`, a minimal MC/DC test set can be:

| Test | A | B | Decision |
|---|---|---|---|
| MC-01 | True | True | True |
| MC-02 | False | True | False |
| MC-03 | True | False | False |

Comparing MC-01 with MC-02 shows changing A changes the decision while B is held true. Comparing MC-01 with MC-03 shows the same for B. MC/DC criteria and calculation methods may vary by standard or tool, so follow the project's guidelines accurately.

## 6. Why High Line Counts or Coverage Percentages Still Miss Bugs

### 6.1. A Branch Did Not Run

As in the shipping fee example, all statements can run on one path even when one direction of a condition was never tested. Defects in the unexecuted branch will not be caught.

### 6.2. Boundary Values Were Not Tried

Tests may pass through the same statement with ordinary data without testing boundaries. For example, testing only 600,000 VND does not prove the condition is true at 500,000 VND or false at 499,999 VND.

### 6.3. Assertions Do Not Check Important Rules

Tests may run the entire code yet check only a status code. Pricing errors, wrong permissions, or incorrect data mutations can still exist.

### 6.4. Combinations of Multiple Conditions Were Not Tested

A decision depending on role, account status, MFA, and resource type can have many combinations. Testing each condition individually does not prove their interactions work.

### 6.5. Bugs in State or Event Sequences

An operation may work in an initial state yet fail after a reset, retry, cancellation, or late-arriving event. Statement coverage does not fully describe which state transition sequences were tested.

### 6.6. Tests Do Not Check Side Effects

An API may return the right error yet still write data, debit money, or emit an event. If assertions only check the response, erroneous side effects can slip through.

### 6.7. Code Runs Without a Reliable Oracle

A test may compare actual with expected values computed using the same implementation logic. If both are wrong, the test still passes. Coverage does not evaluate oracle independence or reliability.

### 6.8. Factors Outside Code Remain Untested

Environment, permissions, configuration, data, concurrency, performance, and integration can affect behavior. Source code coverage does not prove those conditions were tested.

## 7. Using Coverage Reports to Find Missing Tests

A coverage report is most useful when treated as a map pointing out unexecuted code and areas to investigate. Do not look solely at the overall percentage.

### 7.1. Check Measurement Scope and Configuration

Before reading numbers, determine:

- Which modules and files are included.
- Whether generated code, library code, or test helpers are included.
- Whether the tool reports line, statement, branch, or condition coverage.
- Whether the report comes from unit tests, integration tests, or the entire pipeline.
- Which tests actually ran and whether any tests were skipped or blocked.

If scope changes between runs, percentages can rise or fall without reflecting a corresponding change in test quality.

### 7.2. Tracing from Uncovered Areas to Requirements

For each unexecuted statement or branch:

1. Identify the feature and business rule the code serves.
2. Check whether the path can occur in production or is unused code.
3. Find the condition or state needed to reach that code.
4. Design a test with clear data and preconditions.
5. Define an independent expected result and corresponding assertions.
6. Re-run tests and inspect both coverage and verification results.
7. If the code is unreachable, investigate dead code, configuration, or design rather than writing artificial tests.

### 7.3. Do Not Write Tests Just to Turn Code Green

A test that calls a function with arbitrary inputs just to run more statements may raise coverage without providing behavioral evidence. Tests must have requirement-linked objectives, meaningful inputs, and strong enough assertions.

If a branch cannot occur by design, document the reason clearly and handle it per the project process. Do not delete conditions or mark exclusions simply to boost percentages.

## 8. Example: Coverage and Test Quality for a Withdrawal Feature

Suppose a system allows cash withdrawal only when all of the following conditions hold:

- Card is valid.
- PIN is correct.
- Account is active.
- Amount is positive and matches valid denominations.
- Balance is sufficient.
- Remaining daily limit is sufficient.
- ATM has sufficient cash.

A successful test can execute the check statements and the debit/dispense logic. Yet it does not prove that the rejection branches behave properly.

### 8.1. Targeted Test Suite

| ID | Condition varied | Expected result | Key assertions |
|---|---|---|---|
| ATM-01 | All conditions true | Transaction succeeds | Balance decreases accurately; cash dispensed accurately; transaction recorded once |
| ATM-02 | Invalid card | Rejected | No debit; no cash dispensed |
| ATM-03 | Wrong PIN | Rejected per PIN policy | No debit; failed attempt count updated accurately if applicable |
| ATM-04 | Locked account | Rejected | No cash dispensed; account status unchanged outside rules |
| ATM-05 | Zero amount or invalid denomination | Rejected | No successful transaction created |
| ATM-06 | Balance short by one unit | Rejected for insufficient balance | Balance remains unchanged |
| ATM-07 | Remaining limit less than requested amount | Rejected | No debit; limit not wrongly deducted |
| ATM-08 | ATM low on cash | Rejected or handled per contract | Account not debited if cash was not dispensed |

### 8.2. Coverage and Assertions Together Answer Two Questions

- Coverage: which statements and branches were executed?
- Assertions: which behaviors, states, and effects were verified?

A good test suite needs both. Coverage helps find unexecuted areas; assertions prove outcomes in the executed areas.

## 9. Coverage Is Not the Only Quality Goal

Coverage percentages can be a useful indicator, yet a single aggregate number cannot represent total test quality.

| Metric/evidence | What it tells you | What it does not prove |
|---|---|---|
| Statement coverage | Which statements ran | Correct results or that all branches ran |
| Branch coverage | Decision branches traversed | All condition combinations or boundary values tested |
| Condition coverage | Component Boolean conditions took both values | All complex interactions are right |
| Assertions and oracles | Observed outcomes compared against expectations | Unexecuted behavior is right |
| Requirement traceability | Requirements have linked tests/evidence | Tests are well designed or deep enough |
| Mutation testing | Whether tests detect certain injected faults | All real defects are detected |

### 9.1. High Percentages Do Not Mean Few Bugs

A project with 95% statement coverage can still have critical bugs in the unexecuted 5%, or in the executed 95% lacking proper assertions. Conversely, a small module with low coverage due to rarely used code may carry less risk than an untested payment branch.

Evaluate percentages alongside code criticality, oracle quality, assertion depth, uncovered branches, and defect history.

### 9.2. Be Careful with Coverage Thresholds

Thresholds like 80% or 90% can help teams detect downward trends in coverage, but should not be the sole release acceptance criterion. Rewarding percentages alone can lead teams to add weak-assertion tests, exclude hard-to-test code, or write tests with no business value.

If a project sets a threshold, specify scope, coverage type, handling of unreachable code, and high-risk branches that must be tested. Every exception should have a rationale and an approver.

## 10. Process for Improving a Test Suite Based on Coverage

A practical process can include:

1. **Run the current test suite:** generate reports with known scope and configuration.
2. **Inspect uncovered areas:** inspect unexecuted files, statements, branches, and conditions.
3. **Link to behavior:** identify the rule, state, or error the code represents.
4. **Assess risk:** prioritize payments, permissions, data, security, state, and high-consequence branches.
5. **Select techniques:** apply boundary values, equivalence partitioning, decision tables, state transitions, or parameter matrices.
6. **Write expected results and assertions:** check outputs, state, and side effects.
7. **Re-run and review:** verify tests pass, coverage changes appropriately, and no useless duplicate tests are created.
8. **Document remaining gaps:** describe rationale, risk, and remediation plans.

Coverage should be reviewed during test reviews and tracked over time. A coverage increase does not mean quality increased if tests do not verify more behavior.

## 11. Common Misconceptions

**"100% statement coverage means 100% of behavior is tested."** Incorrect. Statements can run while other branches never ran or outcomes were never asserted.

**"Green lines equal statement coverage."** Not necessarily. Line coverage and statement coverage have different measurement units; check the metric type in the report.

**"Just calling the function is enough for a test."** Calling a function raises coverage, but without checking results, bugs still slip through.

**"100% branch coverage means all condition combinations were tested."** Branch coverage checks decision directions, not necessarily all combinations of sub-conditions.

**"Low coverage always means poor tests."** Look at what is uncovered, whether it is reachable, and what the risk is. A percentage does not replace engineering judgment.

**"Hard-to-test code can be excluded to meet thresholds."** Exclusions should only rest on valid, documented, approved reasons—not be used to hide gaps.

**"If a test passes, the expected result must be right."** The oracle itself can be wrong or share the implementation's bug. Check expected value sources and their independence.

## 12. Statement Coverage Review Checklist

When reading reports or reviewing a test suite, check:

- Does the report measure line, statement, branch, or condition coverage?
- Are the scope and denominator consistent across runs?
- Which behaviors or risks do unexecuted statements belong to?
- Are any conditions tested in only one direction?
- Do tests assert key outcomes and state?
- Are boundary values and data partitions tested?
- Are important condition combinations and state sequences tested?
- Do rejection branches verify no unintended side effects occur?
- Do oracles have reliable and appropriately independent sources?
- Do excluded code segments have clear justifications?
- Are tests repeatable and results traceable to requirements?
- Are remaining gaps documented by risk?

## 13. Self-Check

1. What does statement coverage measure? What does it not prove?
2. Why can `shippingFee` reach 100% statement coverage when testing only an above-threshold value?
3. Can a test that calls a function without assertions raise coverage? Why is that insufficient?
4. How does branch coverage differ from condition coverage?
5. If a test gets HTTP 200 yet the account balance does not change after a successful withdrawal, what assertions need to be added?
6. Why should you not add tests solely to raise coverage percentages?

**Suggested answers:**

1. It measures the proportion of executable statements run at least once; it does not prove correct results, that all branches ran, or that all behavior was verified.
2. The initial fee assignment, condition, free-shipping statement, and return all run on that path; the false condition branch remains untested.
3. Yes. Coverage measures execution and does not require assertions. Assertions are needed to compare actual against expected and detect wrong outcomes.
4. Branch coverage checks decision directions; condition coverage checks whether each component Boolean condition took both true and false.
5. Check transaction status, that the balance decreased by the exact amount, and that cash dispensing or transaction logging occurred per contract.
6. Because tests can run code without verifying behavior. The goal is meaningful test evidence, not a number disconnected from quality.

## 14. Key Takeaways on Statement Coverage

- Statement coverage measures executed statements, not directly the correctness of behavior.
- Line coverage and statement coverage are not identical; always identify the report's metric type.
- 100% statement coverage can still miss one direction of a condition, boundary values, or critical combinations.
- Executing code does not substitute for assertions, expected results, and reliable oracles.
- Branch and condition coverage add perspectives on decisions and Boolean conditions.
- Use reports to locate gaps, then design tests based on requirements, risk, and observable behavior.
- Do not optimize percentages using weak tests or unjustified code exclusions.
