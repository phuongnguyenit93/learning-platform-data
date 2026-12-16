# Statement Coverage and Branch Coverage

**Chapter:** Coverage and Metrics  
**Module:** VALIDATION_TESTING_FUNDAMENTALS

## Learning Objectives

After this lesson, learners can:

1. Explain what code coverage is and which question it answers in testing.
2. Distinguish statement coverage from branch coverage.
3. Calculate coverage percentages from the number of executed statements or branches.
4. Read a code snippet with conditionals and identify the branches that need testing.
5. Design test cases to increase coverage while still verifying meaningful expected results.
6. Recognize the limitations of coverage metrics and avoid treating 100% coverage as proof that software is defect-free.
7. Understand the basic differences among branch coverage, condition coverage, and path coverage.
8. Interpret coverage reports, handle unreachable code, and set thresholds based on risk.
9. Combine coverage with assertions, reviews, mutation testing, and requirement-based coverage.

## 1. What Question Does Code Coverage Answer?

When running tests, we want to know which parts of the program were actually executed. A test suite might verify many business scenarios while still missing a statement or conditional branch in the code. Conversely, tests might pass through every line of code without checking whether the result is right.

**Code coverage** is a family of metrics indicating which parts of the code within the measurement scope were executed by tests. Two common foundational measures are:

- **Statement coverage:** the percentage of executable statements run at least once.
- **Branch coverage:** the percentage of control-decision outcomes executed.

These two metrics complement each other. Statement coverage indicates whether tests walked through the statements. Branch coverage indicates whether tests exercised the different outcomes of conditions.

Coverage helps locate unexecuted code regions so the team can consider adding tests. It does not by itself prove logic correctness, requirement completeness, or that users are protected from all defects.

## 2. Statement Coverage

### 2.1. Concept

Statement coverage measures the percentage of executable statements run during at least one test execution.

General formula:

\[
\text{Statement Coverage} =
\frac{\text{Number of executed statements}}
{\text{Total number of executable statements}}
\times 100\%
\]

For example, within the scope measured by the tool there are 20 executable statements. Tests ran through 16 statements. Statement coverage is:

\[
\frac{16}{20}\times100\%=80\%
\]

This indicates 4 statements were not executed. The team can inspect which branch they belong to, and whether they are dead code, rare conditions, or an untested feature.

### 2.2. Which Statements Are Counted?

An executable statement can be:

- Assigning a value to a variable.
- Calling a function.
- Returning a result.
- Throwing an exception.
- Performing an operation on an object.
- Updating state.

Comments, blank lines, and declarations that produce no runtime behavior are typically not counted as statements. However, how tools split statements can vary by language, compiler, instrumentation engine, and report format.

Therefore, when comparing coverage across tools or projects, understand the denominator the tool uses, the instrumented source scope, and the exclusion rules.

### 2.3. Simple Example

~~~typescript
function shippingLabel(isExpress: boolean): string {
  const standard = "STANDARD";
  if (isExpress) {
    return "EXPRESS";
  }
  return standard;
}
~~~

Executable statements in the example:

1. Initialize `standard`.
2. Return `EXPRESS`.
3. Return `standard`.

If only a test calling the function with `isExpress = true` exists, statements 1 and 2 execute; statement 3 has not run. Under this illustrative count, statement coverage is 2/3, approximately 66.7%.

Adding a test with `isExpress = false` executes statement 3. Then all three statements have run and statement coverage reaches 100%.

### 2.4. What Statement Coverage Does Not Tell You

If tests only call the function with `isExpress = true`, they have not proven the `false` branch works properly. They only prove the statements along the `true` path executed.

A statement can run without its result being asserted. For example, a function returns a wrong value, yet the test calls the function without checking the output; coverage rises even though the test fails to catch the defect.

## 3. Branch Coverage

### 3.1. Concept

Branch coverage measures the percentage of control-decision outcomes executed. For a standard Boolean condition, there are typically two outcomes:

- True: condition holds.
- False: condition fails.

For `switch` statements, loops, conditional operators, or exception handling, tools may define branches in their own ways. Read the definition of the tool in use.

General formula:

\[
\text{Branch Coverage} =
\frac{\text{Number of executed branches}}
{\text{Total number of measured branches}}
\times 100\%
\]

If a program has 12 branches and tests traversed 9 branches, branch coverage is 75%.

### 3.2. One Decision Having Multiple Outcomes

Example:

~~~typescript
function canAccess(isAuthenticated: boolean): boolean {
  if (isAuthenticated) {
    return true;
  }
  return false;
}
~~~

The `isAuthenticated` decision has two branches:

- True: executes `return true`.
- False: executes `return false`.

If a test passes only `true`, branch coverage for this decision is 1/2 = 50%. Adding a `false` test checks the remaining branch and achieves 100% branch coverage for that decision.

### 3.3. Branch Coverage Does Not Equal Covering Every Path

Branch coverage verifies each branch outcome executed at least once. It does not guarantee every path combination across multiple decisions has been tested.

When multiple decisions are sequential or nested, the number of paths can grow quickly. A suite with 100% branch coverage may still leave an important combination of conditions unexecuted.

## 4. Example Comparing Statement Coverage and Branch Coverage

Consider a shipping fee calculation function:

~~~typescript
function calculateShippingFee(
  orderTotal: number,
  isMember: boolean
): number {
  let fee = 30000;

  if (orderTotal >= 500000) {
    fee = 0;
  } else if (isMember) {
    fee = 10000;
  }

  return fee;
}
~~~

Rules:

- Orders of 500,000 or more receive free shipping.
- If the order is under 500,000 and the customer is a member, the fee is 10,000.
- Otherwise the fee is 30,000.

### 4.1. Identify Statements

For illustration, consider the executable statements:

1. Initialize `fee = 30000`.
2. Assign `fee = 0`.
3. Assign `fee = 10000`.
4. Return `fee`.

This is a conceptual count for the example. Actual tools may report detailed statements/lines per language instrumentation rules.

### 4.2. Identify Branches

There are two decisions:

**Decision A:** `orderTotal >= 500000`

- A-True: free shipping.
- A-False: proceed to evaluate the member condition.

**Decision B:** `isMember`, evaluated only when A-False

- B-True: fee 10,000.
- B-False: keep default fee 30,000.

In total, there are four branch outcomes to execute under this model.

### 4.3. Test Suite with Only Two Cases

| Test | orderTotal | isMember | Expected result | Branches traversed |
|---|---:|---|---:|---|
| T1 | 600000 | false | 0 | A-True |
| T2 | 200000 | true | 10000 | A-False, B-True |

These two tests execute all four listed statements:

- T1 runs initialization, assigns 0, and returns.
- T2 runs initialization, assigns 10000, and returns.

Statement coverage reaches 4/4 = 100%.

However, branch B-False has not been executed. The executed branches are A-True, A-False, and B-True, meaning 3/4 = 75% branch coverage.

### 4.4. Adding the Third Case

| Test | orderTotal | isMember | Expected result | Branches traversed |
|---|---:|---|---:|---|
| T3 | 200000 | false | 30000 | A-False, B-False |

After adding T3:

- All statements remain executed: 100% statement coverage.
- All four branches have been executed: 100% branch coverage.

This example shows 100% statement coverage does not automatically lead to 100% branch coverage.

## 5. Process for Calculating Coverage of a Code Snippet

Follow these steps:

1. Identify the code scope being measured.
2. List executable statements.
3. Identify control decisions and branch outcomes.
4. Record test cases and the path each test executes.
5. Mark executed statements and branches.
6. Calculate percentages using the tool's denominator.
7. Inspect uncovered parts and decide whether tests should be added.

### 5.1. Manual Tracking Table

| Element | Total | Executed | Unexecuted |
|---|---:|---:|---:|
| Statement | 10 | 8 | 2 |
| Branch outcome | 8 | 6 | 2 |

Results:

- Statement coverage = 8/10 = 80%.
- Branch coverage = 6/8 = 75%.

Do not combine the two ratios into one single number. Each metric answers a different question.

### 5.2. Reading Coverage Reports

Reports typically show:

- Total measured statements/lines.
- Total measured branches.
- Coverage percentage.
- Files, classes, or functions below target.
- Unexecuted lines or branches.
- List of excluded files.

Open the uncovered code sections to understand why. Do not look only at the repository-wide figure, because an important module may have low coverage masked by many well-covered utility files.

## 6. How to Design Tests to Increase Statement Coverage

To increase statement coverage:

- Find unexecuted statements.
- Identify the condition or state leading to those statements.
- Create tests with appropriate preconditions.
- Verify meaningful results or side effects.
- Verify the test actually passes through the target statement.

For example, a statement handling expired discount codes has not run. You can create expired code data, send a request applying the code, and verify the system rejects it with the appropriate error code.

Do not write a test just to walk through lines without assertions. The goal is to check the statement's behavior in a meaningful situation.

## 7. How to Design Tests to Increase Branch Coverage

### 7.1. List Both Sides of a Decision

For each condition, ask:

- When does the condition evaluate to true?
- When does the condition evaluate to false?
- Do the two outcomes have different expected results?
- Are there states or side effects to verify separately?

Example:

~~~typescript
if (account.isActive && account.hasPermission) {
  grantAccess();
} else {
  denyAccess();
}
~~~

At minimum, check:

- Both conditions true to enter the grant branch.
- A condition false to enter the deny branch.

However, to check each condition individually, add cases where one condition is true and the other is false. That is condition coverage, distinguished in the next section.

### 7.2. With else-if

Subsequent conditions may be evaluated only when earlier conditions are false. Design data to reach each branch.

Example:

~~~typescript
if (status === "CANCELLED") {
  return "CLOSED";
} else if (status === "PENDING") {
  return "WAITING";
} else {
  return "ACTIVE";
}
~~~

Tests should cover `CANCELLED`, `PENDING`, and another valid status to traverse all three outcomes.

### 7.3. With switch

Examine every `case` and `default`:

~~~typescript
function feeCategory(type: string): number {
  switch (type) {
    case "STANDARD":
      return 10000;
    case "EXPRESS":
      return 30000;
    default:
      return 0;
  }
}
~~~

If `default` is expected behavior for unsupported types, include a test for `default`. If invalid inputs must be rejected instead of returning 0, tests must reflect the contract accurately.

### 7.4. With Loops

Loops can have continue and exit decision branches. Useful scenarios:

- Zero elements.
- Exactly one element.
- Multiple elements.
- Termination condition met after several iterations.

Do not assume running a loop once checks all situations adequately.

## 8. Branch Coverage, Condition Coverage, and Path Coverage

These metrics are related but not identical.

| Metric | What it measures | Core question |
|---|---|---|
| Statement coverage | Executed statements | Which lines/statements ran? |
| Branch coverage | Branch outcomes of decisions | Which outcomes did each decision take? |
| Condition coverage | Each component Boolean condition taking true and false | Did each sub-condition take both values? |
| Path coverage | Combined paths through the program | Which path combinations have been executed? |

### 8.1. Condition Coverage Example

~~~typescript
if (isAuthenticated && hasPermission) {
  showDashboard();
} else {
  showDenied();
}
~~~

There are two conditions:

- C1: `isAuthenticated`.
- C2: `hasPermission`.

A test suite:

| Test | isAuthenticated | hasPermission | Result |
|---|---|---|---|
| T1 | true | true | showDashboard |
| T2 | false | true | showDenied |
| T3 | true | false | showDenied |

This suite makes each condition take both `true` and `false`. It also traverses both branches of the overall decision.

If only T1 and T2 are used, branch coverage reaches both true and false branches, yet C2 only takes `true`. Hence condition coverage is incomplete.

### 8.2. Path Coverage

When a program has multiple sequential decisions, the number of paths can grow exponentially. Loops can create an unbounded number of paths unless iteration counts are bounded.

Therefore, full path coverage is usually impractical for large programs. Teams can select critical paths based on risk, state, and requirements.

### 8.3. What Is MC/DC?

Modified Condition/Decision Coverage (MC/DC) is a stricter criterion used in certain high-assurance domains. It requires demonstrating that each component condition can independently change the decision outcome under appropriate conditions.

MC/DC is not synonymous with branch coverage or condition coverage. Applying it requires precise understanding of the standard, Boolean expression analysis, and domain regulations.

## 9. Special Cases When Measuring Branches

### 9.1. Short-Circuit AND and OR Operators

Given the expression:

~~~typescript
if (user.isActive && user.hasPermission) {
  allow();
}
~~~

If `isActive` is `false`, the runtime may skip evaluating `hasPermission`. A test entering the `false` branch may not cause each sub-condition to evaluate to both `true` and `false`.

Branch coverage and condition coverage can therefore produce different results.

### 9.2. Conditional (Ternary) Operator

~~~typescript
const label = isPremium ? "PREMIUM" : "BASIC";
~~~

The conditional operator has two outcomes. A test with only `isPremium = true` leaves the `BASIC` branch unexecuted.

### 9.3. Exception Handling

~~~typescript
try {
  await repository.save(order);
  return "SAVED";
} catch (error) {
  return "FAILED";
}
~~~

If tests only cover repository success, the `catch` branch remains unexecuted. A fake repository throwing an error can be used to verify failure handling. Distinguish expected exceptions from unexpected errors.

### 9.4. Optional Chaining and Nullish Coalescing

Operators such as optional chaining or nullish coalescing can create multiple control outcomes. Tools may report them differently depending on language and instrumentation. Inspect reports at the source level and understand runtime semantics.

### 9.5. Generated Code and Unreachable Code

Some auto-generated files, adapters, migrations, or boilerplate may fall outside the coverage evaluation scope. If excluded, document the reason, scope, and consistent rule. Do not exclude files solely to boost percentages.

## 10. Does 100% Coverage Prove Zero Defects?

No. 100% statement coverage only indicates that all statements counted by the tool in scope ran at least once. 100% branch coverage indicates measured branch outcomes executed.

They do not prove:

- Expected results in tests are correct.
- Assertions are strong enough.
- Every data combination was tested.
- Every business state is covered.
- The system meets performance or security targets.
- Users have a good experience.
- There are no race conditions or environment-dependent bugs.

Example:

~~~typescript
function isEligible(age: number): boolean {
  if (age >= 18) {
    return true;
  }
  return false;
}
~~~

Tests may run both branches yet only check that the function returns a Boolean, without verifying the expected value per age. Coverage can reach 100% while assertions miss inverted logic.

Another example is a test calling a function with no result assertion. Statements and branches still execute; coverage goes up while check quality stays low.

## 11. Combining Coverage with Meaningful Assertions

For coverage to have value:

1. Tests must have a clear objective.
2. Expected results must be based on requirements or contracts.
3. Assertions must check important outcomes.
4. Error branches must check both state and side effects.
5. Tests need representative data and boundary values.
6. Failures must produce diagnosable evidence.

For example, when testing an insufficient-inventory branch:

- The API returns the proper error code.
- No order is created.
- Inventory is not improperly reserved.
- The payment gateway is not called.
- Cart state is preserved per contract.

Checking only a 409 response may be insufficient if side effects occurred before returning the response.

## 12. Coverage by Risk and Scope

Not every line of code carries equal risk. Code handling payments, authorization, or state transitions can matter far more than a content formatting helper.

When reviewing coverage:

- Prioritize logic with high impact on money, data, access rights, and state.
- Check rejection branches and dependency error paths.
- Inspect newly changed code, not only repository totals.
- Look for rare branches with severe consequences.
- Document uncovered areas and the rationale for accepting risk.

### 12.1. Project-Wide Coverage vs. File-Level Coverage

An aggregate report can hide critical untested files. Also inspect:

- Coverage by package/module.
- Coverage by file and function.
- Coverage of new or modified code.
- Unexecuted branches in high-risk sections.

### 12.2. Do Not Set Arbitrary Percentage Thresholds

Coverage thresholds can help prevent quality regression, yet one universal number does not fit every project. Set thresholds based on baseline, code type, risk, and maintainability. Separate thresholds can be set for new code or sensitive areas.

### 12.3. Coverage Increases While Quality Does Not

One test may run through many lines without assertions. Another test may deeply verify a rule while executing only a few lines. Therefore, never judge a test's contribution solely by how many coverage lines it adds.

## 13. Using Coverage Tools

Most modern languages and frameworks provide coverage tools or integrate with dedicated tools.

A common workflow:

1. Run tests with coverage instrumentation.
2. Collect executed statement/branch data.
3. Generate HTML, XML, or machine-readable reports.
4. Inspect uncovered areas.
5. Cross-reference with tests and risks.
6. Archive reports in CI to compare across builds.

### 13.1. Illustrative Command Examples

~~~bash
# Example with Jest
npx jest --coverage

# Example with pytest and pytest-cov
pytest --cov=src --cov-report=term-missing --cov-report=html
~~~

Actual commands depend on project configuration. Verify whether the tool measures statement, branch, function, or line coverage and how it handles source maps/generated code.

### 13.2. Reading Uncovered Regions

When opening a report:

- Identify unexecuted statements.
- Identify the condition keeping a branch unexecuted.
- Check whether the branch can happen in production.
- Check whether test setup can produce that condition.
- Determine appropriate expected results and assertions.
- If unreachable, prove and document the exclusion rationale or consider removing dead code.

### 13.3. Retaining Reports per Build

Store:

- Commit/build ID.
- Tool version.
- Source scope.
- Exclude configuration.
- Statement and branch coverage.
- List of files below target.

This enables comparing results across runs without confusion from tool or scope changes.

## 14. Common Mistakes When Using Coverage

| Mistake | Why it is harmful | Improvement |
|---|---|---|
| Equating statement and branch coverage | Misses unexecuted branches | Track both figures separately |
| Assuming 100% coverage means zero defects | Coverage does not judge expected correctness | Review assertions and requirements |
| Looking only at total percentage | Hides high-risk areas | Inspect by file, module, and new code |
| Writing tests just to traverse lines | Creates false quality coverage | Assert results and side effects |
| Not testing false branches | Misses rejection handling | List outcomes of every decision |
| Skipping exception branches | Recovery errors go unchecked | Use fakes/stubs to inject intentional errors |
| Excluding files arbitrarily | Inflates metrics but destroys meaning | Document reasons and review exclusions |
| Running coverage with differing configs across builds | Invalid comparisons | Standardize tools and scope |
| Forcing one threshold on every module | Fails to reflect risk | Set targets by code type and risk |
| Adding tests without assertions | Raises metrics without improving bug detection | Check concrete expected outcomes |

## 15. Targeted Coverage Improvement Process

When coverage is low, do not add random tests. Follow a process:

1. Read the report to find uncovered regions.
2. Open source code and locate specific statements/branches.
3. Find corresponding requirements or rules.
4. Determine conditions to reach the unexecuted code.
5. Design test cases with suitable data.
6. Write assertions for results and side effects.
7. Run tests and verify coverage changed as intended.
8. Review tests to ensure they do not over-depend on implementation details.
9. Update reports and record remaining risks.

If a branch cannot execute due to dead code or contradictory conditions, investigate the design rather than writing artificial tests to hit it.

## 16. Practice Exercises

### Exercise 1 — Calculate Statement Coverage

**Scenario:** A function has 10 executable statements. The current test suite has executed 7 statements.

Calculate statement coverage and state its meaning.

**Suggested Answer:**

\[
\frac{7}{10}\times100\%=70\%
\]

Three statements have not executed. Inspect which feature, condition, or branch they belong to; test quality cannot be concluded from 70% alone.

### Exercise 2 — Calculate Branch Coverage

**Scenario:** A code snippet has 6 branch outcomes measured by the tool. Tests executed 5 outcomes.

Calculate branch coverage.

**Suggested Answer:**

\[
\frac{5}{6}\times100\%\approx83.33\%
\]

One branch has not run. Find the condition leading to that branch and identify expected behavior to verify.

### Exercise 3 — Analyze Two Decisions

~~~typescript
function accessLevel(isActive: boolean, isAdmin: boolean): string {
  if (isActive && isAdmin) {
    return "ADMIN";
  }
  return "USER";
}
~~~

Given two tests:

- T1: `isActive = true`, `isAdmin = true`.
- T2: `isActive = false`, `isAdmin = true`.

Explain how branch coverage and condition coverage can differ.

**Suggested Answer:**

The two tests traverse both true and false branches of the overall decision, so branch coverage of the decision reaches 100%. However, `isAdmin` only takes `true`, with no `false` case; condition coverage is incomplete. You can add T3 with `isActive = true`, `isAdmin = false` to test the second condition as `false`.

### Exercise 4 — Propose a Test for an Unexecuted Branch

**Scenario:** In the shipping fee function from section 4, branch B-False has not executed.

Create a test and expected result.

**Suggested Answer:**

- Input: `orderTotal = 200000`, `isMember = false`.
- Expected: `fee = 30000`.
- Branches traversed: A-False and B-False.
- Assertion: fee result equals 30,000.

### Exercise 5 — Evaluate a Coverage Claim

**Scenario:** A team reports 100% statement coverage and declares the payment feature is fully tested.

List at least four questions to ask before accepting the conclusion.

**Suggested Answer:**

- Is branch coverage achieved?
- Have declined, timeout, pending, and retry branches been tested?
- Do assertions verify order and transaction states?
- Are idempotency and side effects checked?
- Are expected results grounded in the contract?
- Are there integration tests against the adapter/provider sandbox?

## 17. Self-Check Questions

**Question 1.** What does statement coverage measure?  
**Answer:** The percentage of executable statements run at least once.

**Question 2.** What does branch coverage measure?  
**Answer:** The percentage of decision branch outcomes executed.

**Question 3.** Why might 100% statement coverage still fall short of 100% branch coverage?  
**Answer:** A test suite may execute every statement along at least one path without traversing every true/false outcome of each decision.

**Question 4.** Does branch coverage guarantee every path is tested?  
**Answer:** No. It only requires decision branch outcomes to execute, not every path combination.

**Question 5.** How does condition coverage differ from branch coverage?  
**Answer:** Condition coverage checks whether each component Boolean condition takes both true and false; branch coverage checks the outcome of the overall decision.

**Question 6.** Why should coverage goals not be set solely to hit a percentage?  
**Answer:** Tests can run code without verifying right results; coverage must be interpreted alongside requirements, assertions, and risks.

**Question 7.** When should a file be excluded from coverage?  
**Answer:** When there is a clear technical or scope justification, documented and reviewed; never exclude solely to inflate percentages.

## Key Takeaways

Statement coverage indicates whether executable statements ran. Branch coverage indicates whether control-decision outcomes ran. A test suite can achieve 100% statement coverage while still missing false branches or exception branches; the shipping fee example shows two tests can execute every statement yet achieve only 75% branch coverage.

Read reports by file and risk area, identify conditions for unexecuted branches, and design tests with clear expected results and assertions. Distinguish branch coverage from condition coverage and path coverage; understand how tools calculate denominators and exclusions. Coverage is a signal for finding execution gaps, not a direct metric proving quality or defect absence. Its value comes from combining it with requirements, suitable data, meaningful assertions, reviews, and risk-based prioritization.
