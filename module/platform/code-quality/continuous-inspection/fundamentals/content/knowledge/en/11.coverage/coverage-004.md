# One Line Executed Does Not Mean Every Branch Was Checked

Coverage (test coverage) shows which parts of the source code were executed during a test run. This is useful evidence for finding untested code regions, but it cannot by itself prove that logic has been thoroughly verified.

A line of code can be executed while another conditional branch has never run. Even when both outcomes of an `if` statement have occurred, sub-conditions inside a compound expression may still not have been tested independently. Therefore, it is necessary to distinguish **line coverage**, **branch coverage**, and **condition coverage**, and read them alongside assertions and test cases.

## 1. Coverage measures execution, not directly test quality

Coverage tools record which code parts are executed when the test suite runs. Reports typically express the ratio of executed lines, statements, branches, or conditions relative to the total number of elements the tool considers measurable.

For example, a report shows a function reached 90% line coverage. That means roughly 90% of the executable lines included in the tool's measurement were run. It does not by itself tell you:

- Whether both true and false branches of conditions ran.
- Whether sub-conditions in logical expressions took both true and false values.
- Whether tests have assertions verifying expected outcomes or merely invoke the function.
- Whether input data represents boundary cases and error scenarios.
- Whether critical business requirements have been adequately tested.

Coverage answers the question **"Which code ran?"**. Test assertions answer the question **"Is the result as expected?"**. The two forms of evidence complement each other.

## 2. Line coverage

Line coverage measures the proportion of executable lines of code that ran at least once during testing.

General formula:

`Line coverage = Executed executable lines / Total measured executable lines × 100%`

For example, if the tool identifies 100 executable lines and tests run through 85 lines, line coverage is 85%.

### What does line coverage tell you?

- Points out lines that were not executed.
- Helps locate functions or modules with almost no tests.
- Supports tracking trends as the team adds tests for new code.
- Helps identify areas needing closer inspection during code review.

### What does line coverage not tell you?

A line containing a condition may be run with only one input value. In that case, the line is marked executed even though one branch remains unvisited.

Example:

```java
if (isMember && cartTotal >= 500_000) {
    applyDiscount();
}
```

If a test only uses `isMember = true` and `cartTotal = 600_000`, the `if` line executes and the condition is true. However, the false branch has not run. Line coverage may mark this line covered even though the discount-rejection behavior was never tested.

Some tools measure coverage by statement instead of line. If a line contains multiple statements, the tool may record execution at a finer granularity. Exact marking behavior depends on the language, compiler, runtime, and tool.

## 3. Branch coverage

Branch coverage measures the proportion of possible outcomes at branching points that were executed. For conditional statements, tools typically track true and false branches. For constructs like `switch`, individual branches or cases may be counted per the tool's rules.

General formula:

`Branch coverage = Executed branches / Total measured branches × 100%`

Example:

```java
if (account.isActive()) {
    allowAccess();
} else {
    denyAccess();
}
```

To achieve branch coverage for this decision, tests must traverse both outcomes:

- Active account: runs the `allowAccess()` branch.
- Inactive account: runs the `denyAccess()` branch.

If you only test an active account, the conditional line has executed, yet the denial branch remains untested.

Branch coverage helps detect untested branches, especially error-handling branches, denial branches, fallback branches, and cases where conditions are not satisfied.

However, branch coverage also has limits: reaching 100% branch coverage does not mean every sub-condition was tested independently or every input combination was tried.

## 4. Condition coverage

A decision can contain multiple Boolean conditions. Condition coverage measures whether each sub-condition has received both true and false values.

Consider the expression:

`isMember && cartTotal >= 500_000`

There are two sub-conditions:

- Condition A: `isMember`.
- Condition B: `cartTotal >= 500_000`.

Condition coverage requires each sub-condition to be evaluated with both true and false in the test suite. This is a finer requirement than looking only at the final outcome of the expression.

For example, a test suite could consist of:

| Test | isMember | cartTotal | A | B | Expression outcome |
|---|---|---:|---|---|---|
| T1 | true | 600,000 | true | true | true |
| T2 | false | 600,000 | false | Not evaluated due to short-circuit | false |
| T3 | true | 300,000 | true | false | false |

In languages with short-circuit `&&`, when A is false, B may not be evaluated. The test suite needs a case with A true and B false, like T3, to check condition B in both directions.

The table shows that the expression's outcome can be false for different reasons. If only one false case is tested, the team may not know which condition caused the decision to turn false.

## 5. Why are branch coverage and condition coverage different?

Branch coverage focuses on decision outcomes; condition coverage focuses on the value of each sub-condition. The two metrics are related but not equivalent.

With the expression:

`A && B`

Suppose there are two tests:

| Test | A | B | Decision outcome |
|---|---|---|---|
| T1 | true | true | true |
| T2 | false | true | false |

Both true and false outcomes of the decision appeared, so branch coverage of the decision may reach 100%. However, in T2, due to short-circuiting, B is not evaluated. B has never taken the value false in this run, so condition coverage is not yet complete.

To test condition B independently, add a test with A true and B false:

| Test | A | B | Decision outcome |
|---|---|---|---|
| T1 | true | true | true |
| T2 | false | true | false |
| T3 | true | false | false |

T3 shows that while holding A true, changing B from true to false changes the decision outcome. The test suite thus provides additional evidence of B's separate effect.

Points to remember:

- Branch coverage checks branching outcomes.
- Condition coverage checks true/false values of each sub-condition.
- Achieving branch coverage does not automatically prove condition coverage is achieved.
- Achieving condition coverage also does not guarantee all condition combinations or all program paths were tested.

## 6. Decision coverage and Modified Condition/Decision Coverage (MC/DC)

Some standards and tools use more detailed concepts:

### Decision coverage

Decision coverage measures whether each Boolean decision has produced both true and false outcomes. For many conditional constructs, this measurement is close to branch coverage, though terminology and scope can differ by tool.

### Modified Condition/Decision Coverage (MC/DC)

MC/DC requires proving that each sub-condition can independently influence the decision's outcome. To do this, the test suite needs pairs of cases in which:

- The value of one sub-condition changes.
- The remaining sub-conditions are held appropriately per MC/DC rules.
- The decision's outcome changes.

MC/DC is commonly of interest in software with strict safety requirements, where finer evidence about conditional logic is needed. Application has variants, particularly with short-circuit expressions; teams must follow the standard and tool in use.

### Path coverage

Path coverage examines distinct execution paths through a function or program. The number of paths can grow rapidly with multiple conditions and loops. With loops having unbounded iteration counts, the number of paths can be infinite.

Therefore, 100% path coverage is usually impractical for many systems. Teams need to choose testing levels by risk and focus on important business paths, boundary cases, and error flows.

## 7. Complete example: testing discount eligibility conditions

Suppose business rules allow a discount when a customer is a member and the cart total reaches a minimum threshold.

```java
public boolean isEligible(boolean isMember, int cartTotal) {
    if (isMember && cartTotal >= 500_000) {
        return true;
    }
    return false;
}
```

### A test suite testing only the success case

```java
@Test
void eligibleMemberWithEnoughTotal() {
    assertTrue(service.isEligible(true, 600_000));
}
```

This test proves one eligible case is accepted. It passes through the conditional line and the true branch. Yet it has not tested:

- Customer is not a member.
- Member with cart total below threshold.
- Cart total equal to threshold.
- Cart total equal to 0 or negative values if the API can receive them.

One line executed in this test does not mean every branch or sub-condition was tested.

### A test suite covering key cases

```java
@Test
void eligibleMemberWithEnoughTotal() {
    assertTrue(service.isEligible(true, 600_000));
}

@Test
void rejectsNonMember() {
    assertFalse(service.isEligible(false, 600_000));
}

@Test
void rejectsMemberBelowMinimum() {
    assertFalse(service.isEligible(true, 300_000));
}

@Test
void acceptsMemberAtMinimumBoundary() {
    assertTrue(service.isEligible(true, 500_000));
}
```

This test suite checks both decision outcomes, both values of each sub-condition, and the exact case at the 500,000 boundary. Assertions verify business outcomes rather than simply invoking the function to boost coverage.

### What still needs review?

Even with tests covering the conditions above, the team still needs to examine:

- Should negative cart totals be rejected?
- Do monetary values use an appropriate data type and avoid precision errors?
- Does the discount threshold vary by membership tier or product category?
- Is the function called with already validated data?
- Is there a requirement to record eligibility or ineligibility reasons?

Coverage helps identify executed scope; business understanding and review help determine whether important scenarios have been tested.

## 8. How important are assertions?

A test can run through many lines of code without verifying any outcome.

Example:

```java
@Test
void invokesEligibilityCheck() {
    service.isEligible(true, 600_000);
}
```

This test may raise coverage, yet it does not check whether the result is right. If the function always returns false, the test can still pass because there is no assertion.

A valuable test should check the expected outcome:

```java
@Test
void eligibleMemberReceivesDiscount() {
    assertTrue(service.isEligible(true, 600_000));
}
```

Depending on test type, assertions may check:

- Return value.
- Object state after the operation.
- Exceptions thrown on invalid cases.
- Interactions with dependencies or emitted events.
- Data persisted or updated properly.
- API response and appropriate status code.

Do not merely count assertions. One assertion can verify several important properties, whereas multiple repetitive assertions may still fail to test actual business behavior.

## 9. Common types of coverage

| Metric | Measures | Useful question |
|---|---|---|
| Line coverage | Executed executable lines | Are there executable lines tests have not traversed? |
| Statement coverage | Executed executable statements | Are there statements that have not executed? |
| Branch coverage | Executed branch outcomes | Have true/false or case branches been traversed? |
| Condition coverage | Values of each sub-condition | Has each Boolean condition been tried with true and false? |
| Decision coverage | Outcome of each decision | Has each decision produced both true and false? |
| MC/DC | Independent effect of each condition on decision | Is there evidence each sub-condition changes the outcome? |
| Path coverage | Execution paths | Have important paths been tested? |
| Function/method coverage | Called functions or methods | Are there functions unexecuted in tests? |

Not all tools support all metrics. Names, denominators, and handling of unexecutable code may differ. When comparing numbers, ensure the same coverage type and configuration.

## 10. Reading a coverage report properly

When reading a report, move from overview to specific code:

1. **Confirm the right commit:** The report must be generated from the exact commit under review.
2. **Check the metric:** Identify whether the report shows line, statement, branch, or condition coverage.
3. **Inspect scope:** Does the report apply to new code, the whole project, or a single module?
4. **Find uncovered parts:** See which files, functions, lines, and branches did not run.
5. **Cross-reference tests:** Locate corresponding tests and read assertions and input data.
6. **Assess risk:** Prioritize payment-handling branches, access control, sensitive data, errors, and boundary cases.
7. **Re-run after fixes:** Confirm the updated report reflects the new commit and tests pass.

Illustrative report table:

| Component | Line coverage | Branch coverage | Notes |
|---|---:|---:|---|
| PricingService | 96% | 72% | Most lines ran, yet branches remain to be tested |
| AccessPolicy | 88% | 100% | Measured branches ran; review sub-conditions and assertions |
| LegacyFormatter | 61% | 45% | Unexecuted code areas exist; assess importance |

The figures above only illustrate how to read a report. You cannot conclude a module is good or bad from percentages alone; examine the importance of untested code and test quality.

## 11. Using coverage in Continuous Inspection and Quality Gates

In Continuous Inspection workflows, coverage is typically collected from test runners and imported into an analysis tool. A Quality Gate can use coverage as a condition on new code.

For example, a team sets a new-code coverage target of at least 80%. The failure condition can be expressed as new-code coverage less than 80%. Clearly specify:

- Whether coverage used is line, branch, or another metric.
- Whether scope is PR new code, branch new-code period, or all code.
- That the report is generated from the exact commit and test suite.
- Whether auto-generated files or out-of-scope code are excluded.
- How missing coverage reports or incomplete analyses are handled.

A gate based on line coverage can be a useful control step, but if the project has critical conditional logic, the team should also track branch or condition coverage in appropriate modules.

### Do not chase a single threshold

80% coverage is not a universal standard. Teams should choose thresholds based on risk, application characteristics, baseline state, and testing capability. For code handling access control or financial calculations, carefully test branches and boundary cases even when line coverage is already high.

For legacy systems, a gate can be applied to new code first while tracking project-wide coverage to plan gradual improvement. Scope and baseline must remain consistent to avoid misjudgment.

## 12. Common misconceptions

| Misconception | Reality |
|---|---|
| 100% line coverage means all logic is tested | Sub-conditions, input combinations, and paths may remain untested |
| 100% branch coverage means 100% condition coverage | Sub-conditions in compound expressions may not have been tried independently |
| High coverage proves there are no bugs | Coverage shows only what code ran, not that all outcomes are right |
| Passing tests mean tests have good assertions | Tests can pass even without checking important results |
| Every project must reach 100% coverage | Thresholds must be based on risk and cost; 100% does not guarantee zero defects |
| Just add tests for red lines | Prioritize business logic, error branches, boundary data, and risky decisions |
| Increasing coverage always improves quality | Superficial tests can raise metrics without increasing defect-detection power |

## 13. How to improve coverage meaningfully

When seeing low coverage or missing branches, teams can follow this sequence:

1. Identify high-risk modules and business flows.
2. Locate unexecuted lines, branches, and conditions.
3. Read the logic to identify inputs or states that can trigger the branch.
4. Write tests for expected behavior, including success, failure, and boundary cases.
5. Add meaningful assertions to check results.
6. Run tests and re-examine the coverage report.
7. Review tests to ensure they are independent, stable, and easy to understand.
8. Track trends in new-code coverage and critical branches.

If a branch cannot happen by design, verify it with explicit data contracts or invariants. Excluding code from measurement needs a specific reason and scope; do not delete or skip tests just to raise percentages.

Mutation testing can add evidence: the tool deliberately makes small changes in code and checks whether tests detect those changes. If a mutation survives, tests may not check the altered behavior. Mutation testing is resource-intensive and does not replace review, yet it is useful in critical logic areas.

## 14. Coverage review checklist

- [ ] Identified the exact coverage type being inspected.
- [ ] Report is tied to the exact commit and test run.
- [ ] Measurement scope (new code, entire project, or module) is clarified.
- [ ] Line coverage is not equated with branch or condition coverage.
- [ ] Important true/false branches have corresponding tests.
- [ ] Sub-conditions in compound expressions are checked where needed.
- [ ] Tests have assertions verifying expected behavior.
- [ ] Tests exist for boundary cases, invalid data, and error flows.
- [ ] Exceptions or files excluded from coverage have justification.
- [ ] Quality Gate uses the right metric, threshold, and scope.
- [ ] After adding tests, the pipeline re-runs and the report is updated.

## Conclusion

A line of code marked as executed only proves that the line ran as measured by the tool. It does not guarantee every branching outcome or every sub-condition was tested. Line coverage helps find unexecuted lines; branch coverage checks branching outcomes; condition coverage checks individual Boolean conditions; MC/DC provides deeper evidence of independent condition impact in stringent systems.

For Continuous Inspection to reflect test quality, teams must read coverage alongside assertions, boundary cases, business logic, and risk level. Selecting the right coverage type and applying Quality Gates on an appropriate scope helps uncover untested code regions without turning a percentage into a substitute for actual quality.
