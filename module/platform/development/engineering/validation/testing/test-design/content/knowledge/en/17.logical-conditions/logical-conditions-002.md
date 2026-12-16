# How Condition Coverage and Decision Coverage Differ

A decision in code can be built from multiple smaller conditions. For example, a system allows enrollment only when the account is active **and** the learner has completed the prerequisite course. If a tester checks only the final decision outcome, they may miss a condition that has never taken both true and false values. Conversely, if they check only individual conditions, the overall decision outcome may still never have gone through both directions.

**Condition coverage** focuses on the true/false values of each atomic condition. **Decision coverage** focuses on the true/false outcomes of the entire decision. The two criteria are related but measure two different things. A test suite can achieve condition coverage without achieving decision coverage; it can also achieve decision coverage while a sub-condition has never taken both values.

When designing white-box tests, analyze both sub-conditions and the overall decision, then choose data to trigger the missing outcomes. If requirements need proof that each condition independently changes the decision outcome, a stronger criterion such as MC/DC may be necessary. Coverage percentages only indicate which structural parts were executed; every test still needs an oracle and assertions tied to business rules.

## Learning Objectives

After this lesson, learners can:

- Explain condition coverage and decision coverage in clear terms.
- Distinguish atomic conditions from compound decisions.
- Calculate condition coverage and decision coverage percentages from a test suite.
- Identify situations where one criterion is met while the other is not.
- Design tests to cover both values of each condition and both outcomes of a decision.
- Analyze the impact of AND, OR, NOT, and short-circuiting.
- Distinguish condition/decision coverage from MC/DC.
- Read coverage reports and add tests for the exact gaps.
- Link conditions, decisions, test cases, and source requirements.

## 1. Atomic Conditions and Compound Decisions

An **atomic condition** is the smallest Boolean expression considered separately within a decision. It takes one of two values: true or false.

A **decision** is a compound Boolean expression that determines which direction program flow will take. A decision can contain one or more atomic conditions combined using AND, OR, NOT, or other logical operators.

For example, the system only allows a learner to enroll when the account is active and the prerequisite course is completed:

~~~javascript
const isActive = user.active;
const hasPrerequisite = completedPrerequisite(user);
const canEnroll = isActive && hasPrerequisite;

if (canEnroll) {
  createEnrollment(user);
} else {
  rejectEnrollment(user);
}
~~~

In this example:

- Condition A: account is active.
- Condition B: learner has completed the prerequisite course.
- Decision D: A AND B.

Decision D is true only when both A and B are true. If either condition is false, decision D is false.

### 1.1. Distinguishing at the Measurement Level

| Criterion | Measured Target | Question to Answer |
|---|---|---|
| Condition coverage | Each atomic condition | Has each condition taken both true and false? |
| Decision coverage | Outcome of the entire decision | Has the decision produced both true and false? |
| Condition/decision coverage | Both levels above | Does each condition have true/false and each decision have true/false? |

Condition coverage does not merely count how many times an `if` line runs. It examines each sub-condition in the expression. Decision coverage does not require every sub-condition to change value; it requires the overall decision outcome to go through its possible outcomes.

The truth-table examples below use the Boolean values of each condition to explain the two criteria. When applied to code with short-circuiting, also consider whether an operand is actually evaluated. A value assigned to a variable is not automatically counted as a condition evaluation in all coverage tools.

### 1.2. Calculation Formulas

For Boolean conditions counted within scope:

\[
\text{Condition Coverage} =
\frac{\text{Number of observed true/false condition values}}
{\text{Total number of condition values to observe}}
\times 100\%
\]

If there are n atomic conditions, each needing observation at both true and false, the denominator is \(2n\).

For binary decisions:

\[
\text{Decision Coverage} =
\frac{\text{Number of executed decision outcomes}}
{\text{Total number of decision outcomes in scope}}
\times 100\%
\]

If there are m binary decisions, each needing true and false outcomes, the denominator is \(2m\). For multi-branch decisions such as `switch`, use the corresponding definition and calculation method of the tool.

The two percentages have different denominators and cannot replace each other. Do not add or average them to produce a single combined percentage without a defined measurement rule.

## 2. What Does Condition Coverage Check?

Condition coverage requires every atomic condition in a decision to take both true and false values at least once across the test suite.

Example with A AND B:

| Test | A: Account Active | B: Prerequisite Met | D = A AND B |
|---|---|---|---|
| TC-01 | true | false | false |
| TC-02 | false | true | false |

Checking each condition:

- A takes true in TC-01 and false in TC-02.
- B takes false in TC-01 and true in TC-02.

Therefore, both conditions are observed at true and false. Condition coverage reaches 100%.

However, decision D only produces false in both tests. No test makes D true. Decision coverage is only 1/2, or 50%.

### 2.1. Why Condition Coverage Does Not Guarantee Decision Coverage

A condition can change value while the overall outcome remains unchanged because another condition or logical operator masks its effect.

With A AND B:

- A=true, B=false → D=false.
- A=false, B=true → D=false.

Both conditions changed values, yet because each combination has at least one false condition, the decision is never true. Looking only at condition coverage, a tester might assume the expression is thoroughly tested even though the allow branch has never executed.

This is why the overall decision outcome must be tracked separately.

## 3. What Does Decision Coverage Check?

Decision coverage requires each decision to be executed with all possible outcomes. For a Boolean decision in an `if`/`else`, at least one true outcome and one false outcome are needed.

Using D = A AND B again:

| Test | A: Account Active | B: Prerequisite Met | D = A AND B |
|---|---|---|---|
| TC-03 | true | true | true |
| TC-04 | false | true | false |

Decision D has taken true and false, so decision coverage reaches 100%.

However:

- A takes true and false.
- B takes only true and has never taken false.

Condition coverage is only 3/4 of required observations, or 75%. Decision coverage does not prove each sub-condition has been tested with both values.

### 3.1. Why Decision Coverage Does Not Guarantee Condition Coverage

A decision can take both the true and false branches by changing a single condition while other conditions stay fixed at one value.

In the example above, B is always true. The decision changed outcome solely because A changed. If there is a defect in evaluating B when B=false, this test suite will not detect it.

Therefore, decision coverage is useful for testing overall control flow, while condition coverage helps check each individual factor composing the decision.

## 4. Direct Comparison Using the Same Expression

Use the decision:

\[
D = A \land B
\]

Where A is account status and B is the prerequisite condition.

### 4.1. Test Suite Achieving Only Condition Coverage

This example assumes A and B are evaluated independently before combining, or the language/expression style evaluates both conditions. In a short-circuiting expression A AND B, TC-CC-02 has A=false so B might not be evaluated; instrumentation tools may then fail to record B=true and the suite would not achieve condition coverage under actual runtime measurement.

| Test | A | B | D |
|---|---|---|---|
| TC-CC-01 | true | false | false |
| TC-CC-02 | false | true | false |

Results:

| Criterion | Result | Reason |
|---|---:|---|
| Condition coverage | 100% | A and B both take true and false |
| Decision coverage | 50% | D takes only false |

### 4.2. Test Suite Achieving Only Decision Coverage

This example must also be read according to actual evaluation semantics. With short-circuiting A AND B, when A=false, B is not evaluated in TC-DC-02; B is still observed only at true, so the 75% condition coverage conclusion remains unchanged.

| Test | A | B | D |
|---|---|---|---|
| TC-DC-01 | true | true | true |
| TC-DC-02 | false | true | false |

Results:

| Criterion | Result | Reason |
|---|---:|---|
| Condition coverage | 75% | A has both true/false, B only true |
| Decision coverage | 100% | D takes both true and false |

### 4.3. Test Suite Achieving Both Criteria

| Test | A | B | D |
|---|---|---|---|
| TC-CD-01 | true | true | true |
| TC-CD-02 | true | false | false |
| TC-CD-03 | false | true | false |

Results:

| Criterion | Result | Reason |
|---|---:|---|
| Condition coverage | 100% | A and B both take true and false |
| Decision coverage | 100% | D takes both true and false |

For this example, three tests suffice to achieve both criteria. Do not conclude that every multi-condition decision requires exactly three tests; the count depends on the expression, evaluation semantics, and data constraints.

## 5. Truth Tables and Data Selection

A truth table helps determine the decision outcome for condition combinations:

| A | B | A AND B | A OR B |
|---|---|---|---|
| false | false | false | false |
| false | true | false | true |
| true | false | false | true |
| true | true | true | true |

From this table, a designer can:

1. Identify all atomic conditions.
2. Record the overall outcome for each combination.
3. Mark covered true/false values for each condition.
4. Mark covered true/false outcomes for each decision.
5. Add tests for missing values or outcomes.

It is not always necessary to test every row of the truth table to reach condition coverage and decision coverage. However, if there are complex interactions, many conditions, or high risk, use additional criteria such as MC/DC or decision tables to select tests systematically.

## 6. Condition/Decision Coverage Combines Both Requirements

**Condition/decision coverage** simultaneously requires:

- Each atomic condition is observed at both true and false.
- Each overall decision is executed with both true and false.

This combines both perspectives to avoid the blind spots of each individual criterion. For the expression A AND B above, the trio TC-CD-01, TC-CD-02, and TC-CD-03 satisfies both.

Condition/decision coverage still does not prove that each condition independently changes the decision outcome. A condition can be observed at both values while its effect remains masked by another condition in the selected tests.

When independence of each condition must be proven, consider MC/DC.

## 7. How Does MC/DC Differ from Condition/Decision Coverage?

**Modified Condition/Decision Coverage (MC/DC)** requires proving that each atomic condition can independently change the decision outcome. To demonstrate a condition's effect, a test pair is needed where:

- The value of the condition under test changes.
- Remaining conditions are held constant according to the applicable MC/DC rule.
- The overall decision outcome changes.

For D = A AND B, usable pairs are:

- TC-01 (A=true, B=true, D=true) and TC-03 (A=false, B=true, D=false) prove A independently changes D.
- TC-01 (A=true, B=true, D=true) and TC-02 (A=true, B=false, D=false) prove B independently changes D.

Those three tests also achieve condition/decision coverage. MC/DC additionally requires evidence of an independent causal relationship between each condition and the decision outcome.

For complex expressions, short-circuiting, masking, or dependent conditions, apply the appropriate MC/DC variant and project standard rules. Do not claim MC/DC just because each condition had true and false.

## 8. Impact of AND, OR, and NOT

Logical operators determine how sub-condition values affect the overall outcome.

### 8.1. AND

For A AND B, the decision is true only when both conditions are true. If either condition is false, the overall outcome is false.

This can allow condition coverage to be met while the decision only yields false, as in tests TC-CC-01 and TC-CC-02.

### 8.2. OR

For A OR B, the decision is true when at least one condition is true. Only when both are false is the outcome false.

Example:

Assume A and B are evaluated independently before combining, as in the truth table in section 4.1:

| Test | A | B | A OR B |
|---|---|---|---|
| TC-OR-01 | true | false | true |
| TC-OR-02 | false | true | true |

Both conditions take true and false, yet the decision is only true. Condition coverage is 100%; decision coverage is only 50%.

### 8.3. NOT

For NOT A, the decision outcome inverts A's value. One atomic condition and one decision can be covered simultaneously by two tests:

| Test | A | NOT A |
|---|---|---|
| TC-NOT-01 | true | false |
| TC-NOT-02 | false | true |

For multi-condition expressions with nested NOTs, rewrite the conditions explicitly before selecting test data to avoid sign mistakes.

## 9. Short-Circuiting and Unevaluated Conditions

Many languages use short-circuit evaluation:

- For A AND B, if A is false, B may not be evaluated.
- For A OR B, if A is true, B may not be evaluated.

Example:

~~~javascript
if (user.active && hasPrerequisite(user)) {
  allowEnrollment();
}
~~~

If `user.active` is false, `hasPrerequisite` may not be called. An expected data value for condition B does not mean condition B was actually evaluated in that run.

When designing tests:

- Check coverage reports to see which conditions were actually evaluated.
- Create tests that cause trailing conditions to execute by setting preceding conditions appropriately.
- Avoid using condition functions with side effects if evaluation order can alter state.
- If conditions need to be observed individually, they can be precomputed into Boolean variables before combining in the decision, provided doing so preserves the logic and does not change program semantics.

Example of precomputing:

~~~javascript
const active = user.active;
const prerequisiteMet = hasPrerequisite(user);
const canEnroll = active && prerequisiteMet;
~~~

This makes each condition outcome explicit in the example. In production code, do not refactor solely to make coverage reports look better; any code change needs a valid reason and review under the development process.

In a simple short-circuit expression A AND B, for the tool to observe B at both true and false, A must be true so that B is evaluated. Those two tests respectively make the decision true and false; one additional test with A=false is needed to cover A's false value. Therefore, in this specific case, condition coverage measured by evaluations can entail decision coverage. Earlier condition-only examples illustrate the logical difference when conditions are evaluated independently; they do not replace checking the short-circuit semantics of real code.

## 10. Process for Designing Tests from Condition and Decision Coverage

The following workflow can be applied:

1. **Select code scope and requirements.** Identify the function or decision to test and the related business rules.
2. **List decisions.** Mark `if`, `while`, `for`, `switch`, conditional operators, and branching points.
3. **Separate atomic conditions.** Write each Boolean condition individually and define its true/false meaning in the business domain.
4. **Build truth tables.** Compute the overall outcome for each possible combination.
5. **Mark condition coverage.** Track whether each condition has taken true and false.
6. **Mark decision coverage.** Track whether each decision has returned true and false.
7. **Select minimal meaningful tests.** Use realistic data to trigger missing values and outcomes.
8. **Review short-circuiting.** Verify whether conditions are actually evaluated or skipped.
9. **Add MC/DC if needed.** Choose test pairs proving each condition's independent effect.
10. **Write oracles.** Verify business outcomes, state, and side effects rather than just coverage numbers.
11. **Run and read reports.** Confirm that conditions and decisions are accurately recorded by the tool.
12. **Trace and archive evidence.** Link tests with requirements, code locations, and execution results.

## 11. Practical Example: Enrollment Authorization Decision

Suppose an online learning platform allows enrollment only if:

- The account is active.
- The user has the Learner role.
- Course registration is open.

Logical expression:

\[
D = A \land B \land C
\]

Where:

- A: account is active.
- B: role is Learner.
- C: registration is open.

### 11.1. Proposed Test Suite

| Test | A: Account Active | B: Learner Role | C: Registration Open | D | Expected Result |
|---|---|---|---|---|---|
| TC-ENR-01 | true | true | true | true | Allow proceeding to check other conditions |
| TC-ENR-02 | false | true | true | false | Reject due to inactive account |
| TC-ENR-03 | true | false | true | false | Reject due to wrong role |
| TC-ENR-04 | true | true | false | false | Reject due to closed registration |

This suite gives each condition true and false, while giving the decision true and false. If checks in code are sequential with early returns, data in TC-ENR-03 and TC-ENR-04 must keep preceding conditions true to actually reach the condition under test.

### 11.2. Checking Side Effects

If decision D is false, the system may return a specific rejection reason. Beyond the response, check:

- No active enrollment is created.
- No seat reservation is held.
- No payment request is created.
- No course access permission is granted.
- Audit log is recorded if policy requires it.

If D is true, this test only proves eligibility past the decision under test. It does not prove the learner meets prerequisites, the course has capacity, or payment succeeds if those conditions live in separate decisions.

## 12. Reading Coverage Reports and Addressing Gaps

When a report indicates an uncovered condition:

1. Identify the atomic condition and missing value.
2. Check if valid data can trigger that value.
3. Determine whether a preceding condition short-circuits or prevents reaching the branch.
4. Add tests with remaining conditions set appropriately.
5. Re-run and verify the tool records the condition value.

When a report indicates an uncovered decision:

1. Identify the missing true or false outcome.
2. Build a truth table to find a combination that yields that outcome.
3. Verify whether the combination is possible under business rules.
4. Set up data and state to traverse the branch.
5. Verify both the return result and corresponding side effects.

Do not exclude a branch or condition from reports simply because you do not yet know how to construct data for it. If a combination is truly impossible, ground it in an invariant or specification and document the exclusion decision.

## 13. Limitations to Understand

Condition coverage and decision coverage are structural criteria, not complete measures of testing quality.

They do not automatically guarantee:

- All combinations of multiple conditions have been tested.
- Every condition independently changes the decision.
- Boundary values and malformed data have been tested.
- All paths, loop counts, and states have been covered.
- Side effects and external system integrations are correct.
- Business results are right if assertions are wrong or missing.

Therefore, combine them with MC/DC when independent effect must be proven, equivalence partitioning, boundary value analysis, decision tables, state transition testing, and risk-based testing.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Assuming 100% condition coverage means 100% decision coverage | One overall outcome may remain unexecuted | Track decision true/false separately |
| Assuming 100% decision coverage means 100% condition coverage | A sub-condition may stay at a single value | Track each condition's true/false |
| Confusing condition coverage with MC/DC | Does not prove each condition independently changes decision | Use MC/DC test pairs per applicable rules |
| Failing to split expressions into atomic conditions | Hard to see which value is untested | List A, B, C with clear definitions |
| Ignoring short-circuiting | Condition is not actually evaluated | Check instrumentation and craft data to reach condition |
| Looking only at total percentages | Masks specific uncovered decisions or conditions | Read reports per decision point |
| Asserting only Boolean results | Fails to catch invalid side effects | Verify state and actions that must be absent |
| Creating impossible combinations without rationale | Tests are hard to reproduce or lack a valid oracle | Base on confirmed constraints and specifications |

## 15. Condition and Decision Coverage Design Checklist

- [ ] Function scope and related requirements are identified.
- [ ] All decisions within scope are listed.
- [ ] Each decision is split into atomic conditions.
- [ ] Business meanings of true and false are clear.
- [ ] Each condition is tested at both true and false.
- [ ] Each binary decision is tested at both true and false.
- [ ] Condition coverage and decision coverage are determined separately.
- [ ] AND, OR, NOT, and nested conditions are reviewed.
- [ ] Impact of short-circuiting is checked.
- [ ] MC/DC is considered if independent effect must be proven.
- [ ] Every test has a clear business oracle and assertions.
- [ ] Required and prohibited side effects are verified.
- [ ] Impossible combinations have justification and are documented.
- [ ] Coverage report is checked after execution.
- [ ] Test cases trace back to requirements and code locations.

## Conclusion

Condition coverage measures whether each atomic condition has taken both true and false; decision coverage measures whether the overall decision has produced true and false outcomes. Neither criterion replaces the other: condition coverage can be met while a decision only returns one outcome, and decision coverage can be met while a sub-condition has never taken both values. Combining both improves structural logic testing; MC/DC adds evidence that each condition can independently change the decision. When designing tests, split conditions clearly, build truth tables, calculate both coverages separately, and verify business outcomes along with side effects.
