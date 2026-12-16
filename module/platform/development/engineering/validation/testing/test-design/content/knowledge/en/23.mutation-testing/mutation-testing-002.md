# Mutation Operators and Simulated Faults in Code

A test suite can achieve high statement and branch coverage yet still fail to detect defects. Tests may have executed the code while having weak assertions, data that fails to trigger key conditions, or accepting wrong outputs. **Mutation testing** evaluates a test suite's fault-detection power by creating versions of the code with small, intentional changes, then checking whether current tests detect those changes.

An intentional change is produced by a **mutation operator**. The operator defines the edit type—such as changing a comparison operator, replacing AND with OR, deleting a statement, modifying a constant, or shifting a loop bound. Each code version produced by applying one change is called a **mutant**. If a test fails because it observes different behavior, the mutant is considered **killed**. If tests still pass, the mutant **survived** and requires analysis.

A mutation operator simulates a class of plausible programming errors. It neither represents every real-world defect nor proves absolute system correctness. The value of the technique lies in asking a concrete question: "If the code were altered by this kind of fault, would the test suite notice?". This lesson explains how to understand operators, read simulated faults in code, design tests to detect them, and analyze surviving mutants.

## Learning Objectives

After this lesson, learners can:

- Explain mutation operator, mutant, killed mutant, and survived mutant.
- Distinguish mutation testing from fault injection, fuzz testing, and coverage-based testing.
- Recognize common mutation operator groups in source code.
- Predict behavioral changes when an operator is applied.
- Design data and assertions capable of detecting mutants.
- Read mutation testing results and understand the mutation score denominator.
- Analyze survived, equivalent, and invalid mutants.
- Select operators suited to risk and programming language.
- Use mutation testing to improve test quality without mechanically chasing a percentage.
- Trace operators, mutants, tests, and related business rules.

## 1. What Is Mutation Testing?

Mutation testing creates one or more slightly modified versions of a program. Each change is designed to simulate a specific programming error. The test suite runs against each version to see whether it detects the difference.

A mutation testing cycle typically has these components:

1. **Original program:** the code version under evaluation.
2. **Mutation operator:** the rule creating an intentional change.
3. **Mutant:** the code version after applying the operator.
4. **Test suite:** the set of tests used to verify the original program and mutants.
5. **Result:** mutant killed, survived, failed to compile, timed out, or classified under another tool status.

For example, a program contains a condition:

~~~javascript
if (remainingSeats <= 0) {
  return false;
}
~~~

An operator replaces less-than-or-equal with strictly less-than:

~~~javascript
if (remainingSeats < 0) {
  return false;
}
~~~

The new mutant accepts the case with exactly 0 seats remaining. If the test suite includes a case with remainingSeats equal to 0 and asserts rejection, the mutant will be killed. If tests only try 1 and -1 seats, the mutant may survive.

### 1.1. Mutation Operator and Mutant

A **mutation operator** describes the type of change. A **mutant** is the concrete result when the operator is applied to a specific code location.

Example:

| Component | Example |
|---|---|
| Operator | Replace less-than-or-equal comparison operator with less-than |
| Location | Remaining seats check condition |
| Original code | remainingSeats <= 0 |
| Mutant code | remainingSeats < 0 |
| Simulated fault | Still allows enrollment when seats equal 0 |
| Test that can kill | Enroll with remainingSeats = 0, expect rejection |

One operator can be applied at many locations, generating many different mutants. When reporting, you need to know which mutant came from which location and which test killed it.

### 1.2. Killed Mutant

A mutant is killed when at least one test detects behavior differing from expectations and fails. For example:

- Wrong return value.
- Incorrect data state.
- Missing or unexpected side effect.
- Exception violates contract.
- An invariant is violated.

Do not conclude a mutant was killed merely because the test process exited with any error code. Verify that the failure truly stems from an assertion or verified behavior rather than environment issues, corrupted test data, or infrastructure errors.

### 1.3. Survived Mutant

A mutant survives when the test suite completes without detecting a difference. This is a signal to investigate:

- Missing test for the modified case.
- Test exists, but data does not trigger a difference.
- Assertion does not verify the broken behavior.
- Mutated code was never executed.
- Mutant does not change observable behavior in the valid domain.
- Mutant is equivalent to the original program under the contract.

A survived mutant does not automatically prove a poor test suite. Analyze each case before deciding to add tests or exclude the mutant from the denominator.

## 2. Why Do We Need Mutation Operators?

Statement coverage shows which statements executed. Branch coverage shows which branches were taken. Neither shows whether tests detect a wrong change in the code.

Example:

~~~javascript
function isEligible(user) {
  if (user.active && user.role === "learner") {
    return true;
  }
  return false;
}
~~~

A test checking only an active account with the learner role traverses the true branch. That test gains partial coverage but has not verified locked accounts or invalid roles.

If an operator deletes the role condition:

~~~javascript
if (user.active) {
  return true;
}
~~~

The current test still PASSES. The survived mutant reveals that the test suite has not proven the role condition is actually enforced. A test with an active account whose role is not learner is needed.

Mutation testing therefore evaluates test sensitivity to specific faults. It complements coverage, code review, and requirement-based testing.

## 3. Common Mutation Operator Groups

Operators vary by language, tool, and framework. The groups below are common in application code.

### 3.1. Arithmetic Operator Replacement

Operators replace one arithmetic operation with another:

| Original code | Possible mutant | Simulated fault |
|---|---|---|
| a + b | a - b | Addition becomes subtraction |
| a - b | a + b | Subtraction becomes addition |
| a * b | a / b | Multiplication becomes division |
| a / b | a * b | Division becomes multiplication |
| a % b | a / b | Modulo becomes division |

Example:

~~~javascript
function totalPrice(unitPrice, quantity) {
  return unitPrice * quantity;
}
~~~

Mutant:

~~~javascript
function totalPrice(unitPrice, quantity) {
  return unitPrice + quantity;
}
~~~

Tests need data where the two operations produce different values, such as unit price 20 and quantity 3, expecting total 60. Using only unit price 1 and quantity 1 makes both expressions return 1, allowing the mutant to survive.

### 3.2. Relational Operator Replacement

Operators alter comparison operators:

| Original code | Possible mutant |
|---|---|
| a < b | a <= b |
| a <= b | a < b |
| a > b | a >= b |
| a >= b | a > b |
| a === b | a !== b |
| a !== b | a === b |

This group commonly simulates faults at boundaries, permission checks, limits, expiration dates, or quantities.

Example:

~~~javascript
if (age >= 18) {
  allow();
}
~~~

A mutant changes >= to >. Tests trying only ages 20 and 16 may miss it. Only a test right at boundary 18 distinguishes the two expressions.

### 3.3. Logical Operator Replacement

Operators replace AND, OR, or negation:

| Original code | Possible mutant |
|---|---|
| A && B | A || B |
| A || B | A && B |
| !A | A |
| A | !A |

Example:

~~~javascript
if (user.active && user.hasPermission) {
  allowAccess();
}
~~~

Mutant:

~~~javascript
if (user.active || user.hasPermission) {
  allowAccess();
}
~~~

Tests need cases where only one condition is true. If the account is active without permission, original code denies while the mutant allows. Assertions must verify actual access control, not just a Boolean return if the behavior under test is resource access.

### 3.4. Condition Deletion or Inversion

Operators may:

- Remove a condition from an expression.
- Invert a condition's result.
- Remove an entire conditional check.
- Replace a condition with true or false.

Example:

~~~javascript
if (course.registrationOpen && course.remainingSeats > 0) {
  enroll();
}
~~~

Mutant removes the registrationOpen condition:

~~~javascript
if (course.remainingSeats > 0) {
  enroll();
}
~~~

Tests need a closed course that still has remaining seats. Without that data, the mutant may survive.

### 3.5. Constant Replacement

Operators replace a fixed value with another value:

- 0 to 1.
- 1 to 0.
- 10 to 9 or 11.
- Status string to another string.
- Boolean true to false.

Example:

~~~javascript
const MAX_UPLOAD_MB = 25;
if (file.sizeMb > MAX_UPLOAD_MB) {
  reject();
}
~~~

Mutant changes 25 to 20. Tests using only 5 MB files will not detect it. Tests at 20, 21, 25, and 26 MB can distinguish the policy from the mutant.

### 3.6. Return Value Mutation

Operators change return values:

- true to false.
- A number to 0 or 1.
- null to an object.
- Computed result to a constant.
- Success value to failure or vice versa.

Example:

~~~javascript
function isAvailable(course) {
  return course.remainingSeats > 0;
}
~~~

Mutant:

~~~javascript
function isAvailable(course) {
  return true;
}
~~~

Tests must include a full course and verify that no reservation or enrollment is created.

### 3.7. Variable or Operand Replacement

Operators replace a variable in an expression with another variable:

~~~javascript
return order.discountAmount <= order.totalAmount;
~~~

Mutant:

~~~javascript
return order.discountAmount <= order.taxAmount;
~~~

This mutant type simulates mixing up data fields, same-type variables, or copy/paste mistakes. Tests must choose data where fields hold distinct values; if all equal 0 or the same number, the fault can be masked.

### 3.8. Loop Bound and Index Mutation

Operators may change:

- i < length to i <= length.
- i++ to i-- or a different step increment.
- Starting from 0 to 1.
- Skipping the first or last element.
- Changing break to continue or vice versa.

Example:

~~~javascript
for (let i = 0; i < items.length; i++) {
  process(items[i]);
}
~~~

Mutant:

~~~javascript
for (let i = 0; i <= items.length; i++) {
  process(items[i]);
}
~~~

Tests need an empty list, single-element list, and multi-element list while verifying no out-of-bounds access occurs and each element is processed the exact expected number of times.

### 3.9. Statement and Side-Effect Mutation

Operators can delete or alter a statement:

- Omit a state update.
- Omit data persistence.
- Omit an authorization check call.
- Omit audit logging.
- Omit event publishing.
- Omit releasing a reservation.

Example:

~~~javascript
await repository.save(enrollment);
await eventBus.publish("EnrollmentConfirmed", enrollment);
~~~

Mutant deletes the publish call. If tests only check the saved record, the mutant survives. Verify that the event is published with the right payload and exact count when required by the contract.

Not every statement should be checked with a mock expectation. Verify side effects at appropriate boundaries and focus on meaningful behavior.

### 3.10. Exception and Error-Handling Mutation

Operators may:

- Delete a throw statement.
- Change the exception type.
- Catch a broader exception.
- Swallow an exception without rethrowing.
- Remove cleanup in finally.
- Turn an error into a success result.

Example:

~~~javascript
try {
  await paymentGateway.charge(order);
} catch (error) {
  throw new PaymentFailed(error);
}
~~~

Error-swallowing mutant:

~~~javascript
try {
  await paymentGateway.charge(order);
} catch (error) {
  return { success: true };
}
~~~

Tests must simulate a payment gateway failure and verify that the system does not report success, does not confirm enrollment, and still performs cleanup or compensation per contract.

## 4. End-to-End Example: Enrollment Eligibility Check

Suppose enrollment rules specify:

- Account must be active.
- Role must be learner.
- Registration must be open.
- Course must have remaining seats.

Original code:

~~~javascript
function canEnroll(user, course) {
  if (!user.active) return false;
  if (user.role !== "learner") return false;
  if (!course.registrationOpen) return false;
  if (course.remainingSeats <= 0) return false;
  return true;
}
~~~

### 4.1. Representative Mutant List

| Mutant | Change | Simulated fault |
|---|---|---|
| M-01 | Remove user.active check | Locked account can still enroll |
| M-02 | Change role !== learner to role === learner | Role condition inverted |
| M-03 | Remove registrationOpen check | Closed course still accepts enrollment |
| M-04 | Change remainingSeats <= 0 to < 0 | Accepts when seats are exhausted |
| M-05a | Change return false to return true in account branch | Locked account is allowed |
| M-05b | Change return false to return true in role branch | Invalid role is allowed |
| M-05c | Change return false to return true in registration branch | Closed course is allowed |
| M-05d | Change return false to return true in capacity branch | Full course is allowed |
| M-06 | Change final return true to false | Eligible user is rejected |

### 4.2. Data to Kill Mutants

| Test | Account | Role | Registration open | Seats | Expected outcome |
|---|---|---|---|---:|---|
| TC-01 | Active | Learner | Yes | 1 | Allow |
| TC-02 | Locked | Learner | Yes | 1 | Deny |
| TC-03 | Active | Instructor | Yes | 1 | Deny |
| TC-04 | Active | Learner | No | 1 | Deny |
| TC-05 | Active | Learner | Yes | 0 | Deny |
| TC-06 | Active | Learner | Yes | 2 | Allow |

Tests must set up data so execution actually reaches the condition under test. For example, TC-04 must use an active account with the learner role; otherwise the function returns early before checking registration status.

### 4.3. Mutant-to-Test Matrix

| Mutant | Killing test | Reason |
|---|---|---|
| M-01: remove account check | TC-02 | Locked account still allowed |
| M-02: invert role condition | TC-03 | Instructor role treated as valid |
| M-03: remove registration-open check | TC-04 | Closed course still allowed |
| M-04: change <= to < | TC-05 | 0 seats still allowed |
| M-05a: invert account branch | TC-02 | Account rejection branch inverted |
| M-05b: invert role branch | TC-03 | Role rejection branch inverted |
| M-05c: invert registration branch | TC-04 | Registration rejection branch inverted |
| M-05d: invert capacity branch | TC-05 | Capacity rejection branch inverted |
| M-06: change final result | TC-01 or TC-06 | Eligible user rejected |

The matrix illustrates specific mutants. Actual outcomes depend on where operators are applied and on test assertions. A test kills a mutant only if it traverses the modified location and observes the difference.

### 4.4. Required Assertions

For TC-05, do not merely check that canEnroll returns false if the real target is the enrollment service. Verify:

- No enrollment record is created.
- Remaining seats are not decremented further.
- No EnrollmentConfirmed event is emitted.
- Response states the full-capacity reason per contract.

These assertions help kill mutants at the service layer or in side effects when those are included in mutation scope.

## 5. Mutant Statuses

Not every mutant ends up simply killed or survived. Tools may report several statuses.

| Status | Meaning | How to handle |
|---|---|---|
| Killed | A test detected a difference and failed for the right reason | Keep evidence of the detecting test |
| Survived | Tests ran without detecting a difference | Analyze tests, data, assertions, and possible equivalence |
| No coverage | Tests did not execute the modified location | Add path if location is in scope |
| Compile error | Mutant failed to compile or produce runnable artifact | Check operator and code structure; usually not counted as test-killed |
| Timeout | Execution exceeded limit | Determine whether mutant caused loop/real timeout or infrastructure instability |
| Equivalent | No valid input makes mutant differ under contract | Document rationale and exclude from denominator if reporting policy allows |
| Not run / skipped | Mutant was not run due to config or limits | Do not count as killed; report clearly |

Status names may differ across tools. Read your tool's classification and denominator rules before reporting.

### 5.1. Equivalent Mutants

An equivalent mutant is a modified code version that does not change observable behavior across the valid domain under the contract. For instance, replacing an expression with a logically equivalent one may produce different code whose result never changes.

A survived mutant is not necessarily equivalent. Only conclude equivalence after analyzing:

- Valid input domain.
- Preconditions.
- All reachable paths.
- Contractual results and side effects.
- Language and runtime semantics.

Without sufficient evidence, keep the status unclassified rather than arbitrarily excluding it from the denominator.

### 5.2. Unreachable Mutants

An operator may alter code that cannot be executed under test configuration or any valid state. First determine:

- Is the code truly unreachable?
- Is test setup missing a precondition?
- Does the branch only appear under another config or feature flag?
- Is it dead code or an unused implementation?

If the code is in scope and reachable in supported environments, create an appropriate test. If truly unreachable, document the reason and handle via code management processes.

## 6. Mutation Score and Reading Reports

Mutation score typically expresses the proportion of valid counted mutants killed by tests.

\[
\text{Mutation Score} =
\frac{\text{Killed mutants}}
{\text{Mutants counted in denominator}}
\times 100\%
\]

A common calculation excludes confirmed equivalent mutants and invalid mutants from the denominator:

\[
\text{Mutation Score} =
\frac{K}{M - E - I}
\times 100\%
\]

Where:

- K: number of killed mutants.
- M: total generated mutants.
- E: confirmed equivalent mutants.
- I: invalid mutants or those excluded under published rules.

Tools may define denominators differently. Explicitly report which statuses are included, which are excluded, and why.

### 6.1. Score Calculation Example

Suppose a tool generates 120 mutants:

- 78 mutants killed.
- 30 mutants survived.
- 8 mutants confirmed equivalent.
- 4 mutants invalid due to compilation failure.

Excluding 8 equivalent and 4 invalid mutants:

\[
\frac{78}{120 - 8 - 4} \times 100\% \approx 72.22\%
\]

Do not exclude survived mutants simply because they lower the score. Every excluded mutant needs justification and evidence.

### 6.2. High Score Does Not Mean Absolute Quality

Mutation score depends on:

- Operators and mutant types generated by the tool.
- Measured code scope.
- Test quality and diversity.
- Assertion quality.
- How equivalent mutants are excluded.
- Tool configuration, seed, and version.

A test suite with a high score can still miss business defects that operators do not simulate. A test suite with a low score might be measuring a newly added code area or contain many unclassified equivalent mutants.

### 6.3. Reading Details Instead of Just One Number

Reports should include:

- Mutant count per operator.
- Counts of killed, survived, no coverage, compile error, timeout, and equivalent.
- Modified code locations.
- Which tests killed which mutants.
- Execution time and unrun mutants.
- Code scope and test suite used.
- Denominator rules.

Per-operator breakdowns help pinpoint test deficiencies. For instance, a low score mainly on boundary operators suggests missing threshold data; a low score on call deletion suggests missing side-effect assertions.

## 7. Analyzing Survived Mutants

When a mutant survives, do not immediately add an assertion to the nearest test. First understand why the change went undetected.

### 7.1. Missing Execution Path

Tests did not pass through the modified statement or branch.

**How to address:** design a test that satisfies preconditions and reaches that location. If unreachable in the valid domain, inspect for dead code or configuration scope.

### 7.2. Data Does Not Distinguish Original and Mutant

For example, an operator changes multiplication to addition, but the test only uses 1 and 1. Both expressions yield the same result.

**How to address:** pick data where the two calculations yield different outputs; prefer boundary values and representative cases.

### 7.3. Overly Weak Assertions

Tests call a function but only check for no exceptions, or check an HTTP status without verifying data state.

**How to address:** identify the affected business rule and add assertions on output, state, or side effects.

### 7.4. Wrong Oracle or Shared Logic

Tests and production code may share a helper or compute the expected value using the very algorithm under test.

**How to address:** derive expectations from contracts, invariants, golden examples, or an independent reference model.

### 7.5. Equivalent or Irrelevant Mutant

The change may create no difference in the valid input domain or not affect in-scope behavior.

**How to address:** prove equivalence or exclusion rationale; do not write meaningless tests solely to kill mutants.

### 7.6. Flaky Tests or Unstable Environment

A mutant may alter timing, event ordering, or concurrency. Intermittent test failures do not reliably prove behavioral difference.

**How to address:** isolate state, control clocks, seeds, and synchronization; re-run to verify reproducibility; avoid counting infrastructure timeouts as valid kills.

## 8. From Mutants to High-Quality Test Cases

Each mutant can be viewed as a fault hypothesis. Tests must be designed to distinguish original behavior from mutant behavior.

A useful test case contains:

| Field | Content |
|---|---|
| Test ID | Unique identifier |
| Source rule | Related requirement or invariant |
| Mutant ID | Operator and code location |
| Preconditions | Required state and data |
| Input | Values distinguishing original and mutant |
| Execution | Invoking the feature or operation |
| Oracle | Correct result per contract |
| Assertion | Observable check to detect difference |
| Outcome | PASS on original code; KILL on mutant |
| Evidence | Logs, response, data state, or events |

Do not write assertions tied to implementation details unless required by the contract. For example, a test should prove a business event was published; it need not verify which internal helper called the event bus.

## 9. Selecting Mutation Operators by Risk Type

Not all operators hold equal value for every module. Choose based on language, code structure, and consequential defects.

| Functional area | Operators to watch | Simulated risk |
|---|---|---|
| Pricing, tax, fees | Arithmetic, constants, rounding | Wrong amounts, wrong quantities |
| Access control | Logic, negation, condition deletion | Unauthorized access |
| Limits and thresholds | Relational operators, indices | Exceeding limits or false rejection at boundaries |
| Business states | Constant replacement, branch deletion, return replacement | Wrong state transitions |
| File and data upload | Size conditions, validation deletion, variable replacement | Accepting invalid data |
| Integrations and events | Call deletion, exception swallowing | Missing side effects or lost errors |
| Loops and collections | Loop bounds, indices, element deletion | Missing or duplicate elements |
| Cleanup and transactions | Deleting close, rollback, or finally | Resource leaks, partial/corrupt data |

### 9.1. Prioritize by Impact

Prioritize operators capable of simulating defects causing:

- Unauthorized access.
- Wrong charges or duplicate transactions.
- Capacity overflow or data loss.
- Confirming actions without meeting prerequisites.
- Bypassing input validation.
- Failing to roll back or clean up after errors.
- Losing events needed by downstream services.

One operator can produce many trivial mutants. Prioritize business-critical code areas with real risk rather than running every variant just to inflate counts.

## 10. Mutation Testing Execution Workflow

A practical workflow:

1. **Select scope.** Identify modules, classes, or functions to evaluate and related requirements.
2. **Select baseline test suite.** Run tests on original code, confirming clean and stable status.
3. **Select operators.** Choose change types matching language and risk.
4. **Generate mutants.** Tool creates separate code variants for each change.
5. **Compile or prepare execution.** Classify invalid mutants if artifacts cannot be built.
6. **Run tests.** Use the same test suite and comparable configuration.
7. **Classify results.** Killed, survived, no coverage, timeout, compile error, or equivalent status.
8. **Investigate survived mutants.** Look for missing paths, data, assertions, or oracles.
9. **Add targeted tests.** Only add tests when a rule or behavior needs proof.
10. **Re-run.** Confirm new tests kill mutants and still PASS on original code.
11. **Store evidence.** Record operator, location, killing test, exclusion reason, and version.
12. **Review score and residual risk.** Do not use score as the sole release-acceptance criterion.

### 10.1. Verify the Test Suite on Original Code First

If the test suite is red on the original code, mutation results are hard to interpret. Before running:

- Confirm the test suite PASSES under standard config.
- Check for flaky tests.
- Verify fixtures and data are reset.
- Confirm tests have no unintended order dependencies.
- Record code version, dependencies, and config.

### 10.2. Run Mutation on a Small Scope First

Mutation testing can take significant time since each mutant may require re-running many tests. Start with one module or new changes, then expand as needed.

Ways to reduce cost:

- Run only tests related to modified code if safely supported by the tool.
- Prioritize high-risk operators.
- Run in parallel within resource limits.
- Stop early once a mutant is killed.
- Cache results to avoid re-running unchanged mutants.
- Run full mutation periodically rather than on every commit if cost is high.

Do not optimize speed by skipping necessary tests or altering evaluation conditions between original code and mutants.

## 11. First-Order and Higher-Order Mutants

A **first-order mutant** contains a single change. It is easy to analyze and serves as the foundation for mutation testing.

A **higher-order mutant** contains multiple simultaneous changes—for example, changing a comparison operator while also deleting a condition.

Higher-order mutants can simulate combined faults, yet are harder to interpret:

- Two changes may cancel each other's effects.
- One change may alter control flow so the other never executes.
- The mutant may be harder to kill even if each change alone is easily caught.
- Counterexamples fail to pinpoint a single specific cause.

Start with first-order mutants to uncover clear gaps. Only use higher-order mutants with good reason, such as simulating a known cluster of co-occurring defects.

## 12. Distinguishing Mutation Testing from Other Techniques

| Technique | How situations are created | Primary objective |
|---|---|---|
| Mutation testing | Intentional source code edits via operators | Evaluate whether tests detect simulated code faults |
| Fault injection | Inducing faults in environment or boundaries like network, DB, timeouts | Evaluate fault tolerance and recovery |
| Fuzz testing | Generating diverse, often abnormal inputs | Find crashes, parsing errors, and unexpected behavior |
| Property-based testing | Generating data and checking properties | Verify rules across many inputs |
| Code coverage | Measuring executed statements, branches, or conditions | Measure execution scope |
| Code review | Humans reading and analyzing code | Detect logic, design, and maintainability defects |

These techniques complement each other. For instance, mutation testing can reveal that tests fail to catch a deleted cleanup call; fault injection verifies cleanup when a connection genuinely fails; coverage confirms the finally branch executed.

## 13. Limitations and Responsible Use of Mutation Testing

Mutation testing is a fault-model-based evaluation. If operators do not simulate an important defect class, the score may be high while risk remains.

Limitations:

- Cannot enumerate every possible software defect.
- Operators may generate invalid or equivalent mutants.
- Some changes differ only under rare conditions.
- Large test suites increase runtime and maintenance cost.
- Assertions can be written too tightly just to kill mutants without reflecting the contract.
- Mutants may be killed by test setup or environment errors rather than the simulated fault.

### 13.1. Do Not Chase 100%

The goal is not to kill every mutant at any cost. Some mutants are equivalent; some fall outside the valid domain; some simulate behavior with no business significance.

When a mutant survives:

- If it simulates an important fault, add a test.
- If it is equivalent, document evidence and classify it.
- If unreachable, check scope and code.
- If the operator produces invalid code, configure or exclude the operator.
- If unclear, retain the needs-investigation status.

### 13.2. Avoid Tests Tied to Implementation Details

A test asserting the exact call count of an internal function may kill a mutant deleting that call, yet if the contract does not mandate that implementation, the test locks down code structure.

Prefer observing:

- Business outputs.
- Data state.
- Contractual events or side effects.
- Access permissions.
- Released resources.
- Stable exceptions and error codes.

Only assert internal calls when they represent a meaningful boundary or when the call itself is part of the contract to protect.

## 14. Example of Analyzing a Survived Mutant

Suppose mutant M-04 changes the seat condition from less-than-or-equal-to-0 to less-than-0, yet survives.

Investigation steps:

1. Open the report to locate the modified code.
2. Check which tests execute canEnroll.
3. Check whether test data includes remainingSeats equal to 0.
4. If absent, add the exact 0 case since it is a boundary value.
5. If present, verify the test actually ran against the mutant version.
6. Check whether the assertion verifies rejection.
7. Re-run original code and mutant.
8. Confirm original code PASSES and mutant FAILS.
9. Save the test and link it to the capacity rule.

If both original code and mutant PASS, tests may not traverse the condition or may be using an unexpected fixture. If both FAIL, the baseline test suite or setup data has a defect; do not count it as a valid kill.

## 15. Tracing Operators, Mutants, and Tests

A traceability table explains why a mutant was created and which test proves the rule.

| Field | Content |
|---|---|
| Operator ID | Change type |
| Mutant ID | Identifier of modified code version |
| File/location | Module, file, line, or expression |
| Source rule | Requirement, invariant, or business condition |
| Simulated faulty behavior | Description of the defect if mutant were deployed |
| Killing test | Test ID or survived status |
| Assertion | Evidence observing the difference |
| Mutant status | Killed, survived, equivalent, invalid, timeout... |
| Exclusion reason | Rationale if excluded from denominator |
| Version | Commit, tool config, and run timestamp |

When requirements change, re-evaluate related operators and mutants. A mutant previously deemed equivalent may become non-equivalent when the data domain or contract expands.

## 16. Common Pitfalls

| Pitfall | Consequence | How to improve |
|---|---|---|
| Assuming high coverage means strong tests | Tests execute code without catching faulty edits | Use mutation testing to check detection power |
| Using data that fails to distinguish original and mutant | Mutants survive despite obvious operator faults | Pick boundary values or inputs yielding different outputs |
| Treating every survived mutant as weak testing | May be an equivalent or unreachable mutant | Analyze each mutant |
| Counting compile error as killed | Inflated score | Classify invalid separately per rules |
| Excluding survived mutants without evidence | Denominator and score lose credibility | Record rationale and exclusion evidence |
| Looking only at overall mutation score | Cannot tell which operator groups remain weak | Analyze by operator type and code location |
| Writing assertions checking internal structure | Tests break easily on refactor | Verify behavior and contracts |
| Running mutants while original code fails | Results hard to interpret | Confirm baseline test suite PASSES |
| Ignoring flaky tests | Killed/survived outcomes become unstable | Isolate state and investigate reproducibility |
| Running all operators regardless of risk | High cost with low value | Prioritize operators by consequence and defect history |

## 17. Checklist for Designing and Reviewing Mutation Testing

- [ ] Code scope and related requirements are defined.
- [ ] Baseline test suite PASSES and is reproducible.
- [ ] Operators match language and risk types.
- [ ] Each mutant simulates an explainable change.
- [ ] Tests contain data distinguishing original code from mutants.
- [ ] Assertions verify contractual behavior.
- [ ] Killed mutants have evidence of tests failing for the right reason.
- [ ] Survived mutants are analyzed for path, data, and assertions.
- [ ] Equivalent mutants have clear rationale.
- [ ] Compile errors, timeouts, and skipped mutants are classified separately.
- [ ] Mutation score specifies denominator and exclusion rules.
- [ ] Report breaks down analysis by operator and code location.
- [ ] New tests PASS on original code and KILL target mutants.
- [ ] No assertions added solely to lock implementation details.
- [ ] Results, seeds, versions, and configs are stored.
- [ ] Residual risks are recorded rather than relying solely on score.

## Conclusion

Mutation operators create intentional code edits to simulate faults such as wrong operators, shifted thresholds, missing conditions, altered constants, deleted statements, or improper exception handling. A mutant is killed when tests detect faulty behavior; surviving mutants require investigation to distinguish missing tests from equivalent mutants, unreachable code, or setup errors. Mutation score is only meaningful when the denominator and exclusions are clearly disclosed. Select operators by risk, design distinguishing data, assert against contracts, and maintain traceability. Doing so evaluates a test suite's true fault-detection power rather than merely counting executed lines of code.
