# Condition/Decision Coverage and Its Remaining Limitations

A decision in a program is often formed from multiple smaller conditions. For example, a system allows approving a request only when the user is active, has manager permissions, and the budget is sufficient. Testing must verify that each condition can take both true and false values, while also verifying that the overall decision outcome can either allow or deny.

**Condition/decision coverage (often abbreviated C/DC)** combines two requirements: every component Boolean condition must be evaluated to both true and false; every overall decision must also produce both true and false. This criterion helps uncover gaps that testing only the overall outcome of an expression might miss.

Even so, C/DC still does not prove each condition has an independent effect on the outcome, does not test all condition combinations, and does not guarantee correct business logic. Within the scope of **VALIDATION_TESTING_TEST_DESIGN**, C/DC should be used as a bounded structural criterion, combined with MC/DC when independence must be proven, alongside equivalence partitioning, boundary value analysis, decision tables, state testing, and risk-based testing.

## 1. What Are Condition and Decision?

To understand C/DC, distinguish between **condition** (component condition) and **decision** (overall decision).

- **Condition:** an atomic Boolean expression, taking the value true or false, participating in a decision.
- **Decision:** the complete Boolean expression evaluated to select a processing path.
- **Decision outcome:** the final result of the decision, usually true or false.
- **Condition outcome:** the true or false value of an individual condition when that condition is evaluated.

Example:

~~~javascript
if (user.isActive && user.role === "MANAGER" && budget >= request.amount) {
  approveRequest();
} else {
  rejectRequest();
}
~~~

The overall decision can be denoted as:

\[
D = A \land B \land C
\]

Where:

- A: user account is active.
- B: role is MANAGER.
- C: budget is sufficient for the request.

A, B, and C are three component conditions. D is the result of the entire expression.

If all three conditions are true, D is true and the system approves. If at least one condition is false, D is false and the system rejects.

### 1.1. A Decision Can Contain Multiple Conditions

Example:

~~~javascript
if ((age >= 18 && hasVerifiedEmail) || isGuardianApproved) {
  allowRegistration();
}
~~~

There are three atomic conditions:

- A: age >= 18.
- B: hasVerifiedEmail.
- C: isGuardianApproved.

Overall decision:

\[
D = (A \land B) \lor C
\]

Do not confuse the number of conditions with the number of decisions. In this example, there are three conditions but only one decision at the `if` statement.

### 1.2. Atomic Conditions Must Be Identified Consistently

An atomic condition is an expression treated as a single unit when measuring coverage. For `amount >= 500000`, the atomic condition is the entire comparison. Values of `amount` are input data for that condition.

Do not split `amount >= 500000` into sub-conditions like `amount` and `500000`. Decomposition must follow the actual logical structure and how the coverage measurement tool recognizes conditions.

### 1.3. Decision Outcome Differs from Business Outcome

A true decision may lead to an approval action, but that does not mean the request was approved correctly. For example, the system might take the true branch but miscalculate the amount or record the wrong approver.

C/DC measures whether conditions and decisions are evaluated with the required outcomes. Test cases still need expected results to verify business behavior and side effects.

## 2. Condition Coverage and Decision Coverage

C/DC combines two separate criteria. Each criterion should be understood and tracked individually before looking at the combined result.

### 2.1. Condition Coverage

**Condition coverage** requires every component condition to be evaluated at least once to true and at least once to false.

For decision \(D = A \land B\), ensure:

- A is evaluated to true.
- A is evaluated to false.
- B is evaluated to true.
- B is evaluated to false.

Condition coverage does not require all combinations of A and B to appear. It only requires each condition to have received both outcomes.

Commonly used formula:

\[
\text{Condition coverage} =
\frac{\text{Number of observed condition outcomes}}
{\text{Total number of condition outcomes to observe}}
\times 100\%
\]

If there are \(n\) Boolean conditions and each condition has two outcomes to verify, the theoretical denominator is \(2n\). How tools treat conditions not evaluated due to short-circuiting can vary; check the tool's definition.

### 2.2. Decision Coverage

**Decision coverage** requires each overall decision to be evaluated to both true and false at least once.

For a Boolean decision D, we need:

- At least one test making D = true.
- At least one test making D = false.

Formula:

\[
\text{Decision coverage} =
\frac{\text{Number of observed decision outcomes}}
{\text{Total number of decision outcomes to observe}}
\times 100\%
\]

If there are \(m\) Boolean decisions, the theoretical denominator is \(2m\).

Decision coverage typically corresponds to testing both directions of a decision in code. However, naming and counting conventions can vary across standards, languages, and tools.

### 2.3. Condition/Decision Coverage

C/DC is met when both of the following conditions are met:

1. Every condition in scope is evaluated to true and false.
2. Every decision in scope produces true and false outcomes.

Do not simply average the two percentages and claim C/DC is met. A report showing 100% condition coverage and 50% decision coverage still fails the combined criterion.

They can be recorded separately:

| Criterion | Result | Requirement to Meet C/DC |
|---|---:|---:|
| Condition coverage | 100% | 100% |
| Decision coverage | 100% | 100% |
| C/DC | Met | Both criteria met together |

Some tools report a direct condition/decision coverage metric; others report condition and branch/decision separately. State the calculation method explicitly instead of assuming all tools use the same definition.

## 3. Basic Example with AND

Consider the decision:

~~~javascript
function canApprove(isManager, hasBudget) {
  if (isManager && hasBudget) {
    return true;
  }
  return false;
}
~~~

Notation:

- A = isManager.
- B = hasBudget.
- D = A AND B.

Truth table:

| A | B | D = A AND B |
|---|---|---|
| True | True | True |
| True | False | False |
| False | True | False |
| False | False | False |

A C/DC test suite can consist of:

| Test ID | A: Manager? | B: Has Budget? | Decision D | Outcome |
|---|---|---|---|---|
| TC-01 | True | True | True | Allow approval |
| TC-02 | True | False | False | Reject due to insufficient budget |
| TC-03 | False | True | False | Reject due to insufficient role |

In this test suite:

- A is true in TC-01 and TC-02; false in TC-03.
- B is true in TC-01 and TC-03; false in TC-02.
- D is true in TC-01; false in TC-02 and TC-03.

Thus, both condition coverage and decision coverage reach 100% for the illustrative expression.

### 3.1. Why Are Not All Combinations Needed to Meet C/DC?

With two Boolean conditions, there are four theoretical combinations. The test suite above uses only three combinations yet covers both values of each condition and both outcomes of the decision.

This shows that C/DC is not exhaustive combination testing. As more conditions are added, combinations grow by \(2^n\), whereas C/DC only requires each condition and decision to take all required outcomes. Consequently, untested combinations can still remain.

### 3.2. Expected Results Need to State the Cause

TC-02 and TC-03 both yield D = false, but for different reasons. If the business requires distinct messages or error codes, each cause must be verified:

- TC-02: user has permission but budget is insufficient.
- TC-03: budget is sufficient but user lacks the approver role.

C/DC records the logical outcome; decision tables and business assertions verify the rejection reason.

## 4. Key Limitation: C/DC Does Not Prove Condition Independence

Achieving 100% condition coverage and decision coverage still does not prove that each condition can independently alter the decision. This is the gap addressed by **MC/DC (Modified Condition/Decision Coverage)**.

Consider the expression:

\[
D = A \land (B \lor C)
\]

Where A, B, and C are three Boolean conditions.

Truth table:

| A | B | C | D = A AND (B OR C) |
|---|---|---|---|
| T | T | T | T |
| T | T | F | T |
| T | F | T | T |
| T | F | F | F |
| F | T | T | F |
| F | T | F | F |
| F | F | T | F |
| F | F | F | F |

The following test suite satisfies C/DC:

| Test | A | B | C | D |
|---|---|---|---|---|
| TC-01 | T | T | T | T |
| TC-02 | T | F | F | F |
| TC-03 | F | T | T | F |

Verification:

- A is T in TC-01, TC-02 and F in TC-03.
- B is T in TC-01, TC-03 and F in TC-02.
- C is T in TC-01, TC-03 and F in TC-02.
- D is T in TC-01 and F in TC-02, TC-03.

Thus, both condition coverage and decision coverage are met.

However, the test set does not prove that B and C independently affect D:

- To prove B independently, keep A = T and C = F, then vary B. The needed pair is TTF and TFF.
- To prove C independently, keep A = T and B = F, then vary C. The needed pair is TFT and TFF.
- TC-01, TC-02, and TC-03 do not include TTF or TFT, so the required pairs for B and C are missing.

C/DC reaches 100%, while MC/DC is not yet achieved. This is a critical limitation when deciding to rely solely on C/DC.

### 4.1. What Does C/DC Prove and Not Prove?

| Question | Does C/DC Prove It? |
|---|---|
| Has each condition received true and false? | Yes |
| Has each decision produced true and false outcomes? | Yes |
| Does each condition independently change the decision? | No |
| Have all condition combinations been executed? | No |
| Have all program paths been executed? | No |
| Is the business outcome of each branch correct? | No, expected results are needed |
| Have data boundary values been tested? | No, BVA is needed |

## 5. What Does MC/DC Add?

**MC/DC** requires proving that each component condition can independently affect the decision outcome. To do so, test pairs are required such that:

- Two tests differ only in the condition under test (under unique-cause), or satisfy the applicable masking rules.
- Remaining conditions are held constant or handled under valid masking rules.
- The decision outcome changes between the two tests.

For \(D = A \land (B \lor C)\), tests can be selected as:

| Test | A | B | C | D | Role |
|---|---|---|---|---|---|
| M1 | T | T | F | T | Baseline for A and B |
| M2 | F | T | F | F | A changes, D changes |
| M3 | T | F | T | T | C changes in pair with M4 |
| M4 | T | F | F | F | Baseline for B and C |

- A: M1 vs. M2; B = T and C = F are held constant, D changes.
- B: M1 vs. M4; A = T and C = F are held constant, D changes.
- C: M3 vs. M4; A = T and B = F are held constant, D changes.

For A, M1 and M2 preserve the input values B = T, C = F; A changes and D changes. In languages with short-circuiting, B and C may not be evaluated in M2 even though their input values are preserved. MC/DC tools and standards may handle this with specific rules; verify measurement behavior before drawing conclusions.

### 5.1. Unique-Cause MC/DC and Masking MC/DC

There are multiple ways to apply MC/DC:

- **Unique-cause MC/DC:** the test pair shows one condition changing while all remaining conditions hold identical values.
- **Masking MC/DC:** allows certain other conditions to change or remain unevaluated if they are logically masked and do not affect the outcome in the pair under consideration.

For complex or short-circuiting expressions, selecting test pairs can be harder. Follow the project-accepted standard and tool rules. Do not label a test suite as MC/DC if it only satisfies C/DC.

### 5.2. When Is MC/DC Needed?

Consider MC/DC when:

- The decision controls safety-critical or high-consequence functionality.
- Standards or contracts mandate this coverage level.
- The expression combines many conditions in complex ways.
- Defects depend on whether a specific condition impacts the outcome.
- Stronger evidence than C/DC is required for review or certification.

For ordinary features, C/DC can be a useful structural criterion; escalating to MC/DC should be based on risk and requirements.

## 6. Short-Circuiting and Unevaluated Conditions

Many languages use short-circuit evaluation for logical operators:

- For A && B, if A is false, B may not be evaluated.
- For A || B, if A is true, B may not be evaluated.

This directly impacts how condition coverage is measured.

Example:

~~~javascript
if (user.isActive && hasPermission(user, resource)) {
  showResource();
}
~~~

If `user.isActive` is false, `hasPermission` may not be called. That test makes the decision false, yet provides no evidence about the outcome of the `hasPermission` condition.

### 6.1. Distinguishing False from Not Evaluated

Three states must be distinguished in reports:

- **True:** the condition was evaluated and returned true.
- **False:** the condition was evaluated and returned false.
- **Not evaluated:** the program did not evaluate the condition due to short-circuiting or control flow not reaching it.

Do not count "not evaluated" as false. If the tool does not display this state clearly, check coverage documentation and instrumentation behavior.

### 6.2. Designing Tests So Conditions Get Evaluated

For A && B, to observe B at both true and false, create scenarios where A = true so execution reaches B.

Example:

| Test | A | B | D | Was B Evaluated? |
|---|---|---|---|---|
| TC-01 | T | T | T | Yes |
| TC-02 | T | F | F | Yes |
| TC-03 | F | T | F | No, due to short-circuit |

TC-01 and TC-02 provide both outcomes of B. TC-01 and TC-03 provide both outcomes of A. The test set may satisfy C/DC under appropriate measurement, but check how the tool records skipped conditions.

### 6.3. Side Effects Inside Conditions Are a Design Risk

Avoid placing operations with side effects inside Boolean conditions, such as calling data-updating functions within a conditional expression. Short-circuiting may cause that operation not to run in certain cases.

If existing code has side effects in conditions, tests must verify whether the function is called, how many times it is called, and the resulting data state. This may indicate a need for code design review.

## 7. C/DC with Many Conditions

As the number of conditions increases, total combinations grow exponentially. With \(n\) Boolean conditions, there are up to:

\[
2^n
\]

input combinations. C/DC does not require all of these combinations, but still requires every condition to receive true/false and every decision to produce true/false.

Example decision:

\[
D = A \land B \land C \land D_4
\]

One test with all conditions true produces a true decision. To produce a false decision, only one condition needs to be false. However, to achieve condition coverage, every condition must have one test yielding true and one test yielding false while being evaluated.

### 7.1. Do Not Merge Conditions with Distinct Business Meanings

Example:

~~~javascript
if (isActive && hasRole && isWithinLimit && isBeforeDeadline) {
  processRequest();
}
~~~

Four conditions have distinct meanings:

- Account is active.
- User has the appropriate role.
- Request is within the limit.
- Request is submitted before the deadline.

A single test making the entire condition false cannot prove each condition was tested for both values. Data must be designed so each condition can be evaluated to true and false.

### 7.2. Condition Coverage Is Not Pairwise Coverage

C/DC does not require every pair of values between conditions to appear. Pairwise requires every feasible pair of values between each pair of parameters to appear. The two metrics measure different things.

A test suite can achieve C/DC without achieving pairwise coverage; conversely, a pairwise suite can fail C/DC if a condition does not receive both outcomes or a decision does not produce both outcomes. Do not use the two reports interchangeably.

### 7.3. High-Risk Combinations Still Need Dedicated Tests

If a rule occurs only when A, B, C, and D are all true, C/DC does not guarantee that combination has been executed. Add tests that trigger that exact business branch and verify the outcome. Decision tables help enumerate rules; risk-based testing helps prioritize combinations.

## 8. C/DC Does Not Test Data Boundary Values

A condition such as:

~~~javascript
if (amount >= 500000) {
  applyDiscount();
}
~~~

can achieve condition/decision coverage with `amount = 600,000` and `amount = 400,000`. Yet those two tests have not checked the boundary point `500,000`.

Combine with Boundary Value Analysis:

| Test | amount | Expected Result |
|---|---:|---|
| TC-01 | 499,999 | Not applied |
| TC-02 | 500,000 | Applied |
| TC-03 | 500,001 | Applied |

C/DC tells us the condition and decision had true/false; BVA checks exact behavior around the threshold.

Additional cases to consider:

- Null or omitted fields.
- Minimum and maximum values.
- Wrong data types.
- Negative numbers or zero.
- Decimal precision.
- Near-deadline timestamps.
- Time zones and timestamp precision.

## 9. C/DC Does Not Prove All Paths and States Are Tested

A program can have multiple sequential decisions. C/DC ensures each condition and decision has sufficient outcomes, but does not ensure every sequence of outcomes across decisions has occurred.

Example:

~~~javascript
if (account.isActive) {
  if (order.isValid) {
    if (payment.isSuccessful) {
      confirmOrder();
    }
  }
}
~~~

There are three nested decisions. A test suite can cover true and false for each decision yet miss certain combined paths.

Consider:

- Branch coverage for each control direction.
- Path or transition-pair coverage for critical sequences.
- State transition testing for object lifecycles.
- Decision tables for business condition combinations.
- Sequence testing for event ordering.

If a workflow has states like `PENDING`, `CONFIRMED`, `CANCELLED`, and `EXPIRED`, C/DC does not replace state transition testing.

## 10. C/DC Does Not Test Ordering, Timing, and Concurrency

Conditions can evaluate accurately while event order is still wrong. For example, `payment.isSuccessful` may be true when a callback arrives late after the order has expired. A C/DC test can cover true and false of the condition without testing when the callback arrives relative to the deadline.

Scenarios needing specialized tests:

- Events arriving before or after a deadline.
- Duplicate callbacks delivered.
- Two operations updating the same object concurrently.
- State changing between condition check and data write.
- Dependency timeout after side effects have already occurred.
- Retries or compensation changing the result.

C/DC is a structural criterion at decision points. It does not prove that the system properly handles race conditions, timing, or asynchronous events.

## 11. C/DC Does Not Guarantee Correct Expected Results or Business Rules

A test can exercise true and false for every condition while using wrong expected results. Coverage will still be high because the tool only tracks execution flow.

For example, the approval rule requires sufficient budget, but code uses `budget <= request.amount` instead of `budget >= request.amount`. A test suite can reach C/DC on that faulty expression if tests are designed directly around the current expression.

Therefore, test design must originate from requirements and business rules:

- Determine the correct logic from requirement sources.
- Compare the expression in code against that rule.
- Write expected results independently of the implementation.
- Check both state and side effects.
- Link tests with Requirement ID and Rule ID.

Structural coverage tells you which code paths tests walked through; requirements-based testing tells you whether behavior conforms to the contract.

## 12. Comparing Logical Coverage Criteria

| Criterion | Requirement | Not Guaranteed |
|---|---|---|
| Statement coverage | Each statement is executed | All decision outcomes |
| Decision / branch coverage | Each decision has true and false or required branches | Each component condition has both true/false |
| Condition coverage | Each condition is evaluated true and false | Overall decision has both true/false |
| Condition/decision coverage (C/DC) | Both condition coverage and decision coverage | Independence of each condition |
| MC/DC | Each condition independently changes decision per chosen rule | All combinations and all paths |
| Multiple-condition coverage | All condition combinations are tested | Long paths or states if not modeled |
| Path coverage | Feasible paths within scope are tested | Infinite coverage when loops exist without bounds |

No single criterion proves total software quality. Coverage levels must be chosen based on requirements, risk, and project standards.

## 13. Test Design Process Using C/DC

The following workflow can be used to turn logical expressions into test cases with data and expected results.

### Step 1: Identify Decisions in Scope

Read requirements and related source code. Record decision locations, business purpose, and the Boolean expression being evaluated.

### Step 2: Separate Component Conditions

Decompose expressions into atomic conditions according to logical structure. Assign Condition IDs and record the business meaning of each condition.

### Step 3: Determine Decision Values

List conditions for the decision to be true and false. If short-circuiting applies, explicitly note which conditions might not be evaluated.

### Step 4: Build a Truth Table or Decision Table

List required combinations, feasible combinations, and corresponding actions. Do not assume every combination is valid.

### Step 5: Select Tests for Condition Coverage

For each condition, create at least one scenario evaluated as true and one evaluated as false. Keep other conditions appropriate to reach the condition under test.

### Step 6: Select Tests for Decision Coverage

Ensure each overall decision is evaluated true and false. For nested decisions, satisfy leading conditions first.

### Step 7: Assess Whether MC/DC Is Needed

If proving each condition's independent effect is required, select test pairs per MC/DC instead of stopping at C/DC.

### Step 8: Add Boundary Data and Business Tests

Use BVA for thresholds, decision tables for business combinations, state transitions for lifecycles, and risk-based tests for high-consequence scenarios.

### Step 9: Verify Expected Results

Check response, state, saved data, unchanged data, side effects, and required logs.

### Step 10: Collect Coverage and Traceability

Run tests, archive condition/decision reports, record unevaluated conditions, and link Condition ID, Decision ID, Requirement ID, and Test Case ID.

## 14. End-to-End Example: Report Access Authorization Decision

Suppose the business rule is:

- The account must be active.
- The user and report must belong to the same tenant.
- The user must be an ADMIN or the report owner.

Expression:

~~~javascript
function canViewReport(user, report) {
  return user.isActive &&
    user.tenantId === report.tenantId &&
    (user.role === "ADMIN" || report.ownerId === user.id);
}
~~~

Let:

- A: `user.isActive`.
- B: `user.tenantId === report.tenantId`.
- C: `user.role === "ADMIN"`.
- D: `report.ownerId === user.id`.

Decision:

\[
R = A \land B \land (C \lor D)
\]

### 14.1. Conditions and Decision

| ID | Condition | Meaning |
|---|---|---|
| A | isActive | Whether the account is active |
| B | tenant match | User and report share the same tenant |
| C | role = ADMIN | User has administrator role |
| D | owner match | User is the report owner |
| R | A AND B AND (C OR D) | View permission decision |

### 14.2. Representative C/DC Test Suite

| Test | A | B | C | D | R | Outcome |
|---|---|---|---|---|---|---|
| TC-ACL-01 | T | T | T | F | T | Allow ADMIN to view within tenant |
| TC-ACL-02 | F | T | T | T | F | Deny inactive account |
| TC-ACL-03 | T | F | T | T | F | Deny cross-tenant access |
| TC-ACL-04 | T | T | F | T | T | Allow owner |
| TC-ACL-05 | T | T | F | F | F | Deny unauthorized user |

This suite gives each condition A, B, C, and D both true and false; decision R also has true and false. Verify how the tool handles short-circuiting: when A is false or B is false, subsequent conditions might not be evaluated. Tests TC-ACL-01, TC-ACL-04, and TC-ACL-05 supply the required values for C and D when flow reaches that part of the expression.

### 14.3. Expected Results and Side Effects

Beyond allow or deny results, verify:

- When allowed, the response contains only reports belonging to the current tenant.
- When denied, neither report content nor sensitive metadata is returned.
- No successful access is recorded for denied cases.
- Audit logs record the outcome per policy.
- Changes to role, tenant, or ownership take effect according to the specified effective timing.

### 14.4. Add Specialized Tests

C/DC does not cover all access-related rules. Consider:

- ADMIN belonging to another tenant.
- Locked owner account.
- Deleted report or transferred ownership.
- Permission revoked mid-request.
- Non-existent report ID.
- Spoofed user ID or tenant ID in the request.
- Two concurrent access requests while permissions are changing.

These cases require tests based on permissions, states, tenant boundaries, and security risks.

## 15. Writing Test Cases and Expected Results

Each test case must indicate which condition is being checked, which decision is triggered, and how to verify the result.

| Field | Content |
|---|---|
| Test Case ID | Unique test identifier |
| Requirement ID | Source business requirement |
| Decision ID | Decision identifier |
| Condition IDs | Related component conditions |
| Condition values | True, false, or not evaluated |
| Preconditions | Initial state and permissions |
| Input data | Concrete values producing the conditions |
| Action | Action performed |
| Expected decision | True or false |
| Expected behavior | Business behavior |
| Expected side effects | Data, events, logs, and side effects |
| Evidence | Test results and coverage reports |
| Cleanup | How to restore data |

### 15.1. Illustrative Gherkin

~~~gherkin
Scenario: Allow manager approval when account is active and budget is sufficient
  Given the user has an active account
  And the user has the MANAGER role
  And the budget is sufficient for the request
  When the user submits an approval request
  Then the approval decision is true
  And the request transitions to APPROVED
  And approver details are recorded accurately
~~~

~~~gherkin
Scenario: Reject manager when budget is insufficient
  Given the user has an active account
  And the user has the MANAGER role
  And the budget is insufficient for the request
  When the user submits an approval request
  Then the approval decision is false
  And the request does not transition to APPROVED
  And no approval side effects are recorded
~~~

Scenarios must use concrete data during test runs. If expected results still depend on unconfirmed rules, clarify them before finalizing the test oracle.

## 16. Reading Reports and Addressing C/DC Gaps

Coverage reports must show which conditions and decisions lack sufficient outcomes.

### 16.1. Condition Coverage Matrix

| Condition ID | True Observed? | False Observed? | Status |
|---|---|---|---|
| A | Yes | Yes | Covered |
| B | Yes | Yes | Covered |
| C | Yes | No | Missing false |
| D | No | Yes | Missing true |

### 16.2. Decision Coverage Matrix

| Decision ID | True Observed? | False Observed? | Status |
|---|---|---|---|
| R1 | Yes | Yes | Covered |
| R2 | Yes | No | Missing false |
| R3 | No | Yes | Missing true |

A test suite achieves C/DC only when neither the condition matrix nor the decision matrix has any required outcomes missing within scope.

### 16.3. Distinguishing Not Evaluated from False

With short-circuiting or nested decisions, a condition may go unevaluated in some tests. Reports must keep the `not evaluated` state separate. Never count it as `false` to inflate condition coverage.

### 16.4. Condition Executed but Test Failed

Coverage can record that a condition and decision were evaluated even if assertions fail. Therefore, reports should have two axes:

- Coverage: which outcomes conditions and decisions executed with.
- Test result: whether expected results were met.

A failing test is still evidence of an execution path, but not evidence that the system is correct.

## 17. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Testing only decision true and false | Component conditions may miss a value | Track condition coverage separately |
| Assuming C/DC proves independence | Misses conditions masked by other conditions | Use MC/DC when needed |
| Confusing not evaluated with false | Inaccurate condition coverage reporting | Track unevaluated status |
| Ignoring short-circuiting | A condition does not execute as expected | Design tests to reach the condition |
| Assuming C/DC tests all combinations | Misses multi-condition combinations | Use decision tables or multiple-condition testing |
| Not testing boundary values | Can miss threshold bugs | Combine with BVA |
| Not testing nested branches | Deep decisions remain unevaluated | Satisfy leading conditions first |
| Using code expressions as expected results | Might validate an implementation bug as correct | Derive expected results from requirements |
| Looking only at total percentages | Cannot tell which condition or decision is missing | Build detailed matrices by ID |
| Ignoring state and order | Misses timing or event-sequence bugs | Combine with state/sequence testing |
| Treating coverage as passing tests | Hides assertion failures | Track coverage and test results separately |
| Not saving tool configuration | Metrics cannot be reproduced | Record tool, version, scope, and counting rules |

## 18. Condition/Decision Coverage Report Template

The following template can be used in a test plan or test report:

| Field | Content |
|---|---|
| Coverage Scope ID | Module, package, or feature |
| Build / Commit | Code version measured |
| Decision ID | Decision identifier |
| Decision expression | Logical expression |
| Condition IDs | Atomic conditions |
| Condition outcomes | True, false, not evaluated |
| Decision outcomes | True, false |
| Test Case IDs | Tests producing each outcome |
| Condition coverage | Condition coverage percentage |
| Decision coverage | Decision coverage percentage |
| C/DC result | Met or not met |
| MC/DC required? | Yes or no, with justification |
| Tool / Version | Tool and version |
| Exclusions | Excluded branches or conditions and reasons |
| Requirement / Rule IDs | Links to requirements and rules |
| Evidence | Test run, coverage report, logs |

Example entry:

~~~text
Scope: APPROVAL-RULES
Build: release-candidate-12

Decision D1: A && B
Conditions:
  A - isManager: TRUE / FALSE observed
  B - hasBudget: TRUE / FALSE observed
Decision:
  D1: TRUE / FALSE observed

Condition coverage: 4/4 outcomes
Decision coverage: 2/2 outcomes
C/DC: 100% - MET
MC/DC: assessed separately
Tests: TC-APR-01, TC-APR-02, TC-APR-03
~~~

This is a formatting example. Project metrics must come from actual test runs and coverage tools. Explicitly record any conditions not evaluated due to short-circuiting.

## 19. Review Checklist Before Finalizing C/DC

**Logical model**
- Is each decision clearly identified?
- Are atomic conditions separated and assigned IDs?
- Does the logical expression accurately reflect the business requirement?
- Can any conditions be skipped due to short-circuiting?

**Condition and decision coverage**
- Has each condition been evaluated to both true and false?
- Has each decision produced both true and false outcomes?
- Is "not evaluated" distinguished from false?
- Are nested decisions reached via appropriate preconditions?
- Is C/DC calculated from both individual criteria?

**Remaining limitations**
- Is MC/DC needed to prove independent effect?
- Are there high-risk multi-condition combinations that remain unexecuted?
- Are there boundary values, states, ordering, or timing that need separate tests?
- Are there permission rules or sensitive data needing specialized tests?
- Are expected results independent of source code and derived from requirements?

**Reporting and traceability**
- Are tool, version, scope, and counting rules clear?
- Are failing tests distinguished from unexecuted conditions?
- Are Condition ID, Decision ID, Requirement ID, and Test Case ID linked?
- Is there evidence for each true/false outcome?
- Are limitations and exclusions explicitly recorded?

## 20. Conclusion

Condition/decision coverage combines condition coverage and decision coverage. It requires every component condition to be evaluated to true and false, while every overall decision produces both true and false outcomes. Thus, C/DC provides stronger evidence than testing overall branches alone.

However, C/DC does not prove each condition independently changes the decision, nor does it test all combinations, boundary values, state paths, event ordering, or the correctness of expected results. When proving independent effect is needed, apply MC/DC under appropriate standards. For remaining gaps, combine decision tables, BVA, state transitions, risk-based testing, and side-effect verification. Reports should separate condition coverage, decision coverage, and MC/DC, while documenting how short-circuiting is handled so reviewers understand precisely what has and has not been tested.
