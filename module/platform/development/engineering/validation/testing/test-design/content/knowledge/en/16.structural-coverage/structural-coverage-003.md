# Branch Coverage and Outcomes of Each Decision

A program can run through many lines of code and still fail to check all the processing paths the source code can take. A conditional statement usually has at least two outcomes: the condition is true or false. Each outcome can lead to a different processing branch. **Branch coverage** measures whether the control branches within the tested scope have been executed.

When designing tests, identify each decision, list its possible outcomes, and create data to traverse every branch. Running a line of code or calling a function does not by itself prove every branch of that function has been tested. A test may traverse the true branch without ever taking the false branch; a nested branch or a switch `default` branch may also be missed.

Within **VALIDATION_TESTING_TEST_DESIGN**, branch coverage is a structural testing criterion used to evaluate a program's control directions. It complements requirements-based testing, equivalence partitioning, boundary value analysis, and decision tables. Designers must understand the outcomes of each decision, choose data that triggers them, verify business results, and read coverage reports with the right scope.

## 1. What Is Branch Coverage?

Branch coverage measures the proportion of control branches executed at least once out of the total number of branches in the measured scope.

A branch is a path that can be chosen at a branching point in the control flow. Common branching points include:

- `if / else` statements.
- `switch / case / default` statements.
- Ternary conditional operators.
- Loop conditions.
- Exception-handling branches such as `try / catch`.
- Other decision points defined by the language or coverage tool.

Example:

~~~javascript
function shippingFee(orderTotal) {
  if (orderTotal >= 1000000) {
    return 0;
  }
  return 30000;
}
~~~

The decision is whether `orderTotal` is greater than or equal to 1,000,000. It has two outcomes:

- True: returns a shipping fee of 0.
- False: returns a shipping fee of 30,000.

If the test suite only calls the function with `orderTotal` equal to 1,200,000, the program only traverses the true branch. Although the function was called and the first return line ran, the false branch remains untested.

An additional test with `orderTotal` equal to 500,000 will traverse the false branch. Once both outcomes are executed, this decision reaches 100% branch coverage under this example's two-branch model.

### 1.1. Branches and Decision Outcomes

A **decision** is a conditional expression that determines which direction the program flow will take. A **decision outcome** is the evaluated result of the expression, usually true or false.

For a simple `if` statement:

~~~text
if (condition)
  do A
else
  do B
~~~

There are two outcomes:

| Decision ID | Condition | Outcome | Processing direction |
|---|---|---|---|
| D1 | condition | True | do A |
| D1 | condition | False | do B |

Each outcome leads to a branch. Therefore, for a simple binary decision, testing both true and false covers both branches of that decision.

Some sources and tools use decision coverage and branch coverage almost synonymously in these cases. However, exact counting may differ by tool and control structure. When reporting, state the tool, coverage type, and how the denominator is determined.

### 1.2. Branch Coverage Differs from Line Coverage

**Line coverage** measures whether lines of code are executed. **Branch coverage** measures control directions at branching points.

Example:

~~~javascript
function getAccess(isActive) {
  if (isActive) {
    return "ALLOW";
  }
  return "DENY";
}
~~~

A test with `isActive = true` executes the `if` line and the `return ALLOW` line. It does not execute the `return DENY` line. Line coverage and branch coverage may both be below 100%.

In some constructs, a single line may contain multiple branches or multiple conditional expressions. Thus, high line coverage does not mean high branch coverage.

### 1.3. What Questions Does Branch Coverage Answer?

This criterion helps answer:

- Has each processing direction at branching points been executed?
- Are there untested false, `default`, or `catch` branches?
- Did the test suite miss an error-handling branch?
- Are any branches in scope unreachable?
- After code changes, do new or modified branches have tests?

Branch coverage does not by itself answer whether business requirements are complete, whether data is valid, or whether a branch's result is accurate. Those questions require expected results and other testing techniques.

## 2. Listing the Outcomes of Each Decision

To design tests, locate branching points in the code or control flow model and record each possible outcome. Each outcome should be paired with trigger conditions and expected behavior.

### 2.1. Start from Conditions and Branches

Read the code or technical specification in test scope and identify:

1. Which points make the program choose among multiple processing directions?
2. Which expression determines that direction?
3. How many outcomes or branches can occur?
4. What action does each branch perform?
5. What data can trigger the branch?
6. What results need verification?

Example:

~~~javascript
function calculateDiscount(customer, total) {
  if (customer.isActive && total >= 500000) {
    return total * 0.1;
  }
  return 0;
}
~~~

Decision D1 has an expression combining two conditions:

- `customer.isActive`.
- `total` greater than or equal to 500,000.

A true outcome applies the discount; false applies no discount. To cover both decision outcomes, at least one test must make the overall expression true and one test must make it false.

However, the two component conditions can interact. Branch coverage of the overall decision does not guarantee each component condition has taken both true and false. This is analyzed separately in a later section.

### 2.2. Create a Decision ID List

For functions with multiple branching points, assign stable IDs to each decision:

| Decision ID | Location / description | Possible outcomes |
|---|---|---|
| D1 | Check whether account is active | True, False |
| D2 | Check whether order qualifies for free shipping | True, False |
| D3 | Check payment method | CARD, BANK_TRANSFER, CASH, default |
| D4 | Check whether attempts are within limit | True, False |

IDs link decisions to test cases, coverage reports, and requirements. If line numbers shift in source code, Decision IDs can remain stable in test documentation as long as the decision meaning does not change.

### 2.3. Specify Behavior for Each Outcome

Do not stop at true or false labels. Document the observable behavior:

| Decision ID | Outcome | Expected behavior |
|---|---|---|
| D1 | True | Allow user to continue |
| D1 | False | Deny and return inactive-account error |
| D2 | True | Apply shipping fee of 0 |
| D2 | False | Calculate fee by region |
| D3 | CARD | Create card payment flow |
| D3 | BANK_TRANSFER | Generate bank transfer instructions |
| D3 | CASH | Create cash-on-delivery request |
| D3 | default | Reject unsupported method |

Expected results should include data state and important side effects. A rejection branch could return the right error code yet write invalid data; checking only the response is insufficient.

## 3. Calculating Branch Coverage

Basic formula:

\[
\text{Branch coverage} =
\frac{\text{Number of executed branches}}
{\text{Total number of branches in scope}}
\times 100\%
\]

For example, a module has 20 branches included in tool scope. The test suite executes 16 branches:

\[
\frac{16}{20}\times 100\% = 80\%
\]

An 80% result means 16 of 20 branches were executed at least once according to the tool's counting method. The remaining four branches must be reviewed: are they valid branches lacking tests, unreachable branches, or branches excluded from scope with rationale?

### 3.1. Counting Branches by Decision

For binary decisions, you can build a table:

| Decision ID | True branch | False branch | Total branches |
|---|---:|---:|---:|
| D1 | Executed | Executed | 2/2 |
| D2 | Executed | Not executed | 1/2 |
| D3 | Not executed | Executed | 1/2 |
| **Total** | **2 true branches** | **2 false branches** | **4/6** |

In this example, there are six branches and four have run:

\[
\frac{4}{6}\times 100\% \approx 66.7\%
\]

Do not record only the total percentage. The list of unexecuted branches shows which tests need to be added and why.

### 3.2. The Denominator Must Be Clearly Defined

The denominator depends on:

- Programming language.
- Control structures.
- Instrumentation tool and how it counts.
- Source code included in scope.
- Rules excluding generated code or external libraries.
- Branches identified as unreachable.

Two reports with the same percentage but different scopes or counting rules cannot be directly compared. Save the code version, coverage configuration, and list of measured files.

### 3.3. An Unexecuted Branch Does Not Mean an Unexecutable Branch

An unexecuted branch may be:

- A valid branch whose test suite lacks trigger data.
- A rare error branch requiring dependency simulation.
- A branch depending on configuration or a feature flag.
- A branch appearing only in a specific state.
- An unreachable branch due to contradictory conditions or dead code.
- A branch outside the agreed scope.

Only after analyzing the cause should you decide whether to add tests, fix code, or record an exclusion. Do not exclude branches simply to increase coverage percentages.

## 4. `if / else` Example and Creating Tests

Consider a discount-application function:

~~~javascript
function getDiscount(isMember, orderTotal) {
  if (isMember && orderTotal >= 500000) {
    return 50000;
  } else {
    return 0;
  }
}
~~~

Decision D1 has two branches:

- True: customer is a member and order meets threshold; 50,000 discount.
- False: at least one condition is unmet; no discount.

Test cases:

| Test ID | isMember | orderTotal | Decision outcome | Expected result |
|---|---|---:|---|---|
| TC-01 | true | 600,000 | True | 50,000 discount |
| TC-02 | false | 600,000 | False | No discount |

Both tests executed the true and false branches of the decision. However, they do not prove the condition `orderTotal >= 500000` was tested on both sides. Both tests used amounts above the threshold.

Adding test TC-03 with `isMember = true` and `orderTotal = 400000` tests the case where the amount condition fails. To verify the threshold itself, add 499,999, 500,000, and 500,001 per BVA.

### 4.1. Do Not Use One False Test for All Business Branches

In the example above, the false branch can happen because:

- The user is not a member.
- The order total is below the threshold.
- Neither condition is satisfied.

If each cause has a different error code, message, or side effect, the expression should be split into corresponding decisions or a decision table. A single false test is not enough to verify all business rules.

### 4.2. Record Both Branch and Cause

| Test ID | Branch | Triggering cause | Additional objective |
|---|---|---|---|
| TC-01 | True | Member, order meets threshold | Verify discount |
| TC-02 | False | Not a member | Verify membership condition |
| TC-03 | False | Order below threshold | Verify threshold |
| TC-04 | False | Non-member and below threshold | Verify combination if separate rule exists |

TC-02 and TC-03 both traverse the false branch, yet they test different causes. Branch coverage does not count them as two false branches; they add value for condition coverage and business rule testing.

## 5. Nested Decisions

A decision may reside inside another decision's branch. In that case, the outcomes of each decision must be tested separately.

Example:

~~~javascript
function approveRefund(order, request) {
  if (order.isDelivered) {
    if (request.daysSinceDelivery <= 7) {
      return "AUTO_APPROVED";
    } else {
      return "MANUAL_REVIEW";
    }
  } else {
    return "REJECTED";
  }
}
~~~

There are two decisions:

- D1: has the order been delivered?
- D2: are days since delivery at most 7? D2 is only evaluated when D1 is true.

Branches:

| Decision ID | Outcome | Behavior |
|---|---|---|
| D1 | True | Proceed to check D2 |
| D1 | False | Reject refund |
| D2 | True | Auto-approve |
| D2 | False | Route to manual review |

Test cases:

| Test ID | isDelivered | daysSinceDelivery | Branches traversed | Expected result |
|---|---|---:|---|---|
| TC-REF-01 | false | 3 | D1 False | REJECTED |
| TC-REF-02 | true | 5 | D1 True, D2 True | AUTO_APPROVED |
| TC-REF-03 | true | 10 | D1 True, D2 False | MANUAL_REVIEW |

These three tests cover the four branches of the two decisions. Test TC-REF-01 never reaches D2 because the outer condition fails. Do not count D2 as tested just because a test called the function.

### 5.1. Checking Branches Inside Branches

When reviewing reports, check which branches belong to nested decisions. If a D2 branch has not run, prepare data that satisfies D1 first, then vary the D2 condition.

A common mistake is trying to test an inner branch with data that prevents the program from reaching that decision point. For instance, setting `isDelivered = false` and `daysSinceDelivery = 10` does not test the D2 false branch, because D2 is never evaluated.

### 5.2. Multi-Level Condition Chains

With multiple levels of nested `if` statements, you can build a table:

| Decision ID | Precondition to reach decision | Outcomes to cover |
|---|---|---|
| D1 | None required | True, False |
| D2 | D1 = True | True, False |
| D3 | D1 = True and D2 = True | True, False |

This table helps determine the order of data preparation. Deeper decisions can only be tested when preceding guiding conditions hold.

## 6. `switch`, `case`, and `default` Branches

A `switch` statement often has multiple processing directions. Each `case` can be a branch, while `default` handles values matching none of the declared cases.

Example:

~~~javascript
function paymentInstruction(method) {
  switch (method) {
    case "CARD":
      return "PAY_BY_CARD";
    case "BANK_TRANSFER":
      return "TRANSFER_DETAILS";
    case "CASH":
      return "PAY_ON_DELIVERY";
    default:
      return "UNSUPPORTED_METHOD";
  }
}
~~~

Outcomes:

| Decision ID | Value | Branch | Expected result |
|---|---|---|---|
| D-PAY | CARD | case CARD | PAY_BY_CARD |
| D-PAY | BANK_TRANSFER | case BANK_TRANSFER | TRANSFER_DETAILS |
| D-PAY | CASH | case CASH | PAY_ON_DELIVERY |
| D-PAY | Other or unsupported value | default | UNSUPPORTED_METHOD |

To cover all branches, test every `case` as well as `default` if `default` is in scope. Testing only CARD, BANK_TRANSFER, and CASH without sending an unsupported value misses `default`.

### 6.1. Fall-Through and Multiple Cases Sharing an Action

Some languages allow multiple cases to fall into a single processing block or use fall-through. Read the code structure carefully to determine which branches are measured.

~~~javascript
switch (role) {
  case "OWNER":
  case "ADMIN":
    return "FULL_ACCESS";
  case "VIEWER":
    return "READ_ONLY";
  default:
    return "DENIED";
}
~~~

OWNER and ADMIN both lead to FULL_ACCESS, yet they remain two different input values. If requirements have distinct permission rules for each role, test both. If the goal is purely structural switch branch coverage, check in the report how the tool counts grouped cases.

### 6.2. Null, Empty, and Unsupported Values

`default` may receive various kinds of inputs:

- A valid string not in the list.
- Null.
- Empty string.
- Value of the wrong data type.
- Omitted value.

Do not assume these cases behave identically. If validation occurs before the `switch`, some inputs may be rejected in another branch. Identify the input class and which branching point is actually being tested.

## 7. Loops and Loop Condition Outcomes

A loop condition usually has two directions: continue iterating or exit the loop. Branch coverage must test both outcomes when they are in scope.

Example:

~~~javascript
function findFirstEligible(items) {
  for (const item of items) {
    if (item.isEligible) {
      return item;
    }
  }
  return null;
}
~~~

Decisions include:

- Loop condition: are there remaining items to process or none left?
- `if` condition: is the current item eligible or not?

Tests can include:

| Test ID | Data | Expected result |
|---|---|---|
| TC-LOOP-01 | Empty list | Loop does not run; returns null |
| TC-LOOP-02 | First item eligible | `if` branch true; returns first item |
| TC-LOOP-03 | First item ineligible, later item eligible | `if` false then true; returns matching item |
| TC-LOOP-04 | All items ineligible | `if` false for all items; loop ends normally |

Some branch coverage tools may count loop exit conditions separately; exact counting depends on instrumentation. For loops, testing empty lists, single items, multiple items, and no matching items helps verify important behaviors.

### 7.1. Branch Coverage Does Not Prove Iteration Counts Are Correct

A test may traverse both the continue branch and the exit branch without testing iteration count limits or off-by-one errors. If a loop has a limit N, apply BVA with N-1, N, and N+1 or values matching the rule.

### 7.2. `break` and `continue`

`break` and `continue` statements alter paths within a loop. Verify:

- Which condition triggers `break`.
- Which condition triggers `continue`.
- Whether any item is skipped incorrectly.
- Whether the loop processes the last item.
- Whether post-loop state is correct after an early `break`.

If the tool does not represent these points as separate branches, still test the behavior via requirements-based test cases.

## 8. Compound Conditions and Limits of Branch Coverage

A decision expression can consist of multiple component conditions. Branch coverage generally requires only that the overall expression's true and false outcomes be executed. It does not necessarily require each component condition to take both true and false.

Example:

~~~javascript
function canApprove(isManager, hasBudget) {
  if (isManager && hasBudget) {
    return true;
  }
  return false;
}
~~~

There are two conditions:

- A: `isManager`.
- B: `hasBudget`.

Two tests:

| Test | A | B | Expression outcome |
|---|---|---|---|
| TC-01 | True | True | True |
| TC-02 | False | True | False |

Both overall true and false outcomes appear, so the decision can reach 100% branch coverage. Yet B only ever took true; no test checked `B = false`.

This is why branch coverage must be distinguished from condition coverage.

### 8.1. Condition Coverage

Condition coverage measures whether each component condition has been evaluated as both true and false.

For `A && B`, a condition coverage test set can be:

| Test | A | B | Overall outcome |
|---|---|---|---|
| TC-01 | True | True | True |
| TC-02 | False | True | False |
| TC-03 | True | False | False |

- A takes true in TC-01 and TC-03; false in TC-02.
- B takes true in TC-01 and TC-02; false in TC-03.
- The overall decision takes both true and false.

This test set achieves both branch coverage and condition coverage for the illustrative expression.

### 8.2. Modified Condition/Decision Coverage (MC/DC)

MC/DC requires proving each component condition can independently change the decision outcome while other conditions are held appropriately.

For `A && B`, you can use:

| Test | A | B | Outcome |
|---|---|---|---|
| TC-01 | True | True | True |
| TC-02 | False | True | False |
| TC-03 | True | False | False |

Comparing TC-01 with TC-02: only A changes, and the outcome changes from true to false; this demonstrates A has an independent effect.

Comparing TC-01 with TC-03: only B changes, and the outcome changes from true to false; this demonstrates B has an independent effect.

MC/DC is often required in domains with stringent safety requirements. For ordinary products, it may be used when risk or regulations demand higher proof. Do not claim MC/DC simply because branch coverage reached 100%.

### 8.3. Short-Circuit Evaluation

In `&&` and `||` expressions, languages usually evaluate with short-circuiting:

- With `A && B`, if A is false then B may not be evaluated.
- With `A || B`, if A is true then B may not be evaluated.

This affects how tools record condition coverage and how data is designed. If B must be checked, design a test that causes the program to reach B.

For instance, with `A && B`, a test with `A=false` does not evaluate B in a short-circuit language. A test checking `B=false` must set `A=true` so the expression evaluates B.

## 9. Branch Coverage and Other Structural Criteria

Branch coverage is one of several structural coverage criteria. Each criterion measures a different aspect.

| Criterion | What it measures | Main limitation |
|---|---|---|
| Statement coverage | Executed statements | Does not prove all control directions |
| Line coverage | Executed lines of code | A single line can contain multiple branches |
| Branch coverage | Executed control branches | Does not guarantee each component condition independently |
| Decision coverage | Outcomes of each decision | May be treated by tools as equivalent to branch coverage |
| Condition coverage | Each component condition true and false | Does not always guarantee overall decision outcomes |
| MC/DC | Each condition independently alters the decision | Requires controlled test pairs |
| Path coverage | Paths in the control flow graph | Can grow unbounded with loops |

No single metric completely replaces the others. Choose criteria according to goals, risk, applicable standards, and tool capabilities.

### 9.1. Branch Coverage vs. Path Coverage

A program with many branches can produce a very large number of combined paths. Branch coverage requires each branch to be traversed at least once; path coverage requires testing sequences of paths.

For example, two sequential binary decisions have at most four outcome combinations:

| D1 | D2 | Path |
|---|---|---|
| True | True | P1 |
| True | False | P2 |
| False | True | P3 |
| False | False | P4 |

If D2 is only evaluated when D1 is true, P3 is infeasible. Branch coverage can be achieved without running every theoretical combination. Path coverage requires defining feasible paths and loop bounds.

### 9.2. Branch Coverage Is Not Decision Table Coverage

A decision table describes business condition combinations and corresponding actions. Branch coverage measures control directions in source code. A decision table may have many rules implemented using a different number of branches; conversely, one code branch may contain multiple business rules.

Link Rule IDs with Decision IDs and Test Case IDs where possible, but do not treat the two coverage types as identical.

## 10. Designing Test Cases for Each Branch

Each test case should specify the branch to traverse, trigger data, initial state, and expected result. Data must be chosen so the test actually reaches the decision being tested.

### 10.1. Fields to Include

| Field | Content |
|---|---|
| Test Case ID | Unique test identifier |
| Decision ID | Decision in code or model |
| Branch ID | True, false, case, or default branch |
| Requirement / Rule ID | Related business requirement |
| Preconditions | Initial state and permissions |
| Input data | Specific data triggering the branch |
| Action | Action performed |
| Expected outcome | Decision outcome |
| Expected behavior | Business behavior of the branch |
| Side effects | Data, events, or side effects |
| Evidence | Coverage report, response, logs, or data |
| Cleanup | How state is restored |

### 10.2. Example Tests for an Access Permission Decision

Illustrative code:

~~~javascript
function canViewReport(user, report) {
  if (!user.isActive) {
    return false;
  }

  if (user.tenantId !== report.tenantId) {
    return false;
  }

  if (user.role === "ADMIN" || report.ownerId === user.id) {
    return true;
  }

  return false;
}
~~~

Decisions:

- D1: is the user active?
- D2: does the user's tenant match the report's tenant?
- D3: is the user an ADMIN or the report owner?

Test table:

| Test ID | User active | Tenant match | Admin or owner | Expected branch |
|---|---|---|---|---|
| TC-ACL-01 | False | Any | Any | D1 False |
| TC-ACL-02 | True | False | Any | D1 True, D2 False |
| TC-ACL-03 | True | True | True | D1 True, D2 True, D3 True |
| TC-ACL-04 | True | True | False | D1 True, D2 True, D3 False |

Expected results should additionally verify:

- TC-ACL-01 and TC-ACL-02 do not return report contents.
- TC-ACL-03 returns the right report belonging to the tenant.
- TC-ACL-04 denies view access.
- No data from another tenant leaks in the response or logs.
- Denials are audit-logged per policy.

This example has clear business conditions and structural branches. Add condition coverage or MC/DC tests for expression D3 if goals require them.

### 10.3. Testing Error and Exception Branches

Example:

~~~javascript
async function loadProfile(id) {
  try {
    return await profileService.get(id);
  } catch (error) {
    if (error.code === "NOT_FOUND") {
      return null;
    }
    throw error;
  }
}
~~~

Processing paths:

- Profile retrieved successfully.
- Dependency returns NOT_FOUND; function returns null.
- Dependency throws another error; function rethrows error.

Tests must simulate each dependency response. Do not call only with an existing ID and conclude the `catch` branch is covered.

## 11. Exception, Error, and Fallback Branches

Error branches occur rarely in normal environments yet can have major impact. Design controlled ways to trigger them.

### 11.1. `try / catch`

With `try/catch`, cases can include:

- No exception raised.
- Handled exception type raised.
- Different exception type raised and propagated.
- Error occurring before or after a side effect.
- Cleanup or `finally` still having to run.

How `catch` branches are counted depends on the tool and language. Read reports to see whether `catch` blocks are measured as separate branches.

### 11.2. Fallback When a Dependency Is Unavailable

For example, an application reads from cache first, and if cache fails, reads from the primary source:

~~~javascript
async function getProduct(id) {
  try {
    const cached = await cache.get(id);
    if (cached) {
      return cached;
    }
  } catch (error) {
    // Continue to primary source.
  }

  return productRepository.findById(id);
}
~~~

Scenarios to test:

- Cache hit.
- Cache miss.
- Cache timeout or error.
- Repository returns data.
- Repository does not find data.
- Both cache and repository fail.

If fallback is designed to improve availability, failing to test the fallback branch can miss a critical operational defect.

### 11.3. Do Not Inject Faults at the Wrong Point

To test a `catch` branch, create the error at the right dependency or execution point. If a test only sends invalid input and gets rejected by validation before calling the dependency, the `catch` branch is never traversed.

Record the fault injection point, error type, error timing, and system state before simulation.

## 12. Unreachable Branches and Dead Code

A branch may remain unexecuted because:

- The condition is always false given data constraints.
- Preceding code already returned or threw.
- Required state cannot be created.
- Current configuration does not enable the feature.
- Dead code was left behind after changes.
- Test setup fails to create the right preconditions.

Do not immediately exclude the branch from reports. Verify the cause.

### 12.1. Analyzing Uncovered Branches

For each unexecuted branch:

1. Identify the Decision ID and Branch ID.
2. Read the condition and the conditions leading to the branching point.
3. Determine whether any data can cause the branch to be selected.
4. Check dependencies, feature flags, and baseline state.
5. If the branch is valid, write a test or simulate the appropriate dependency.
6. If unreachable by design, record evidence and propose code or configuration cleanup.
7. If excluded from scope, record the rationale, approver, and exclusion scope.

### 12.2. Do Not Use Exclusions to Polish Coverage

Excluding files or branches from coverage may be necessary for generated code, framework code, or out-of-scope segments. However, every exclusion must have a rationale.

Do not exclude hard-to-test business branches due to lack of time or dependencies. If untestable, the report must explicitly state the remaining risk.

## 13. Reading Branch Coverage Reports and Selecting Additional Tests

Coverage reports usually show overall, file, function, line, and branch percentages. Use detailed reports to pinpoint exact unexecuted branches.

### 13.1. Information to Record

- Commit or build version.
- Tool and tool version.
- Files or packages in scope.
- Total measured branches.
- Executed branches.
- Unexecuted branches.
- Excluded branches and rationale.
- Test cases that triggered each branch.
- Pass/fail status of tests.
- Runtime or instrumentation limitations.

### 13.2. Distinguish Branch Executed from Test Passed

A branch can be executed in a failing test. Coverage may mark that branch as run, while assertions show the result is wrong.

Therefore, track at least two pieces of information:

- Was the branch executed?
- Did the test verifying that branch's behavior pass?

An executed branch with a failing test is not proof the system works properly. Coverage measures structural execution, whereas test results measure behavior against expected results.

### 13.3. Creating Tests from Uncovered Branches

Example report:

| File | Decision ID | Unexecuted branch | Expected cause | Additional test |
|---|---|---|---|---|
| discount.js | D1 | False | No order below threshold | TC-DISC-02 |
| payment.js | D3 | default | No unfamiliar method tried | TC-PAY-04 |
| profile.js | D2 | catch | Dependency failure not simulated | TC-PROF-05 |
| order.js | D4 | False | No expired order | TC-ORD-08 |

After adding tests, re-run and verify the branches are recorded. Do not infer coverage from test names or test plans; require execution evidence from the tool.

## 14. Branch Coverage-Based Test Design Process

Follow this process to turn code branches into test cases with expected results.

### Step 1: Finalize Code Scope and Objectives

Identify the module, feature, build, and coverage scope to measure. Link the feature to requirements or business rules.

### Step 2: Identify Decisions

Read source code or the control flow graph. List `if`, `switch`, loops, ternaries, `catch`, and branching points measured by the tool.

### Step 3: List Outcomes of Each Decision

Record true/false, each `case/default`, or corresponding processing directions. For nested decisions, record preconditions to reach inner decisions.

### Step 4: Create Data Triggering Each Branch

Select inputs, state, permissions, and dependency responses so the program actually takes the branch under test. Do not let setup bypass the branching point.

### Step 5: Define Expected Results

Record expected response, state, data, side effects, and errors. Link to Requirement ID or Rule ID.

### Step 6: Execute and Collect Coverage

Run tests in the agreed configuration. Save detailed reports and identify unexecuted branches.

### Step 7: Analyze Gaps

Classify unexecuted branches as missing tests, unsimulated dependencies, disabled configuration, unreachable code, or out of scope.

### Step 8: Add Tests and Re-Verify

Create targeted tests, re-run the suite, and verify branch coverage. Run related tests to ensure changes did not break already-verified behavior.

### Step 9: Report with Limitations

Record percentages, denominators, unexecuted branches, exclusions, and supplemental criteria like condition coverage or MC/DC if applicable.

## 15. End-to-End Example: Testing a Free-Shipping Decision

Suppose the business rules are:

- Order must belong to an active customer.
- Orders of 1,000,000 VND or more receive free shipping.
- Orders below the threshold incur a fee by region.
- Orders outside the serviceable area are rejected.

Illustrative code:

~~~javascript
function getShippingResult(customer, order) {
  if (!customer.isActive) {
    return "CUSTOMER_BLOCKED";
  }

  if (!order.isServiceable) {
    return "OUT_OF_SERVICE_AREA";
  }

  if (order.total >= 1000000) {
    return "FREE";
  }

  return order.region === "INNER_CITY" ? "FEE_30000" : "FEE_50000";
}
~~~

Decisions:

| Decision ID | Condition | Outcomes |
|---|---|---|
| D1 | customer.isActive | True, False |
| D2 | order.isServiceable | True, False |
| D3 | order.total >= 1,000,000 | True, False |
| D4 | order.region = INNER_CITY | True, False |

Test cases:

| Test ID | Active | Serviceable | Total | Region | Expected result |
|---|---|---|---:|---|---|
| TC-SHIP-01 | False | True | 1,200,000 | INNER_CITY | CUSTOMER_BLOCKED |
| TC-SHIP-02 | True | False | 1,200,000 | INNER_CITY | OUT_OF_SERVICE_AREA |
| TC-SHIP-03 | True | True | 1,200,000 | INNER_CITY | FREE |
| TC-SHIP-04 | True | True | 800,000 | INNER_CITY | FEE_30000 |
| TC-SHIP-05 | True | True | 800,000 | OUTER_CITY | FEE_50000 |

These five tests traverse both outcomes of D1, D2, D3, and D4 along reachable paths. D4 is only evaluated when D1 and D2 allow continuation and D3 is false.

### 15.1. Adding Boundary Value Testing

For the 1,000,000 VND threshold, add:

- 999,999 VND: regional fee charged.
- 1,000,000 VND: free.
- 1,000,001 VND: free.

Boundary tests verify threshold conditions and expected results. They may traverse branches already recorded by branch coverage, yet remain necessary to verify the exact transition point.

### 15.2. Adding Outcome and Side-Effect Verification

For the `CUSTOMER_BLOCKED` and `OUT_OF_SERVICE_AREA` branches, verify:

- No shipment is created.
- No inventory is reserved or allocated outside rules.
- No shipping fee is charged.
- No shipping-request event is emitted.
- Response does not leak out-of-scope data.

For the `FREE` branch, verify a 0 shipping fee is stored properly and order total is recalculated. For the two fee branches, verify fees match the right region and total calculation rules.

Branch coverage only shows the branch ran; these assertions verify the branch's behavior.

## 16. Common Pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| Assuming 100% line coverage means 100% branch coverage | True/false directions or `default` missed | Read branch reports separately |
| Testing only the true branch | Rejection or fallback handling missed | Write tests for every decision outcome |
| Using one false test for multiple causes | Different rules and messages missed | Split tests by business cause |
| Not preparing conditions to reach nested branches | Deep branches are not executed | Satisfy leading conditions first |
| Assuming 100% branch coverage equals 100% condition coverage | Component conditions may not take both true and false | Track condition coverage separately |
| Skipping `switch` `default` | Unsupported values remain untested | Add a `default` test |
| Not simulating exceptions | `catch` and fallback branches never run | Inject faults at the right dependency |
| Excluding hard-to-test branches without rationale | Coverage report is artificially inflated | Document exclusion and accepted risk |
| Treating an executed branch as a passing test | Assertion failures can be overlooked | Track coverage and test results separately |
| Looking only at total percentage | Cannot see which branches are missing | Review details by Decision ID and Branch ID |
| Replacing business testing with branch coverage | All branches run yet expected results are wrong | Link branches to Rule IDs and assertions |
| Not re-running after code changes | Reports do not reflect the new build | Measure coverage on the exact release build |

## 17. Template for Recording Branch Coverage and Decision Outcomes

You can use this template in test design or test reports:

| Field | Content |
|---|---|
| Coverage Scope ID | Module, package, or feature |
| Build / Commit | Code version measured |
| Decision ID | Decision code |
| Decision expression | Conditional expression |
| Branch ID | Branch or outcome code |
| Branch outcome | True, False, Case, Default, Catch, or Exit |
| Preconditions | Conditions to reach the decision |
| Input data | Data triggering the branch |
| Test Case ID | Test executing the branch |
| Expected result | Behavior to verify |
| Execution result | Pass, Fail, Blocked, Skipped |
| Coverage evidence | Tool report or trace |
| Exclusion rationale | Reason for exclusion if any |
| Requirement / Rule ID | Requirement and rule links |

Condensed recording example:

~~~text
Scope: SHIPPING-CALC
Build: release-candidate-12

D1 - customer.isActive
  B1 TRUE  -> TC-SHIP-03 -> Covered, Passed
  B2 FALSE -> TC-SHIP-01 -> Covered, Passed

D2 - order.isServiceable
  B3 TRUE  -> TC-SHIP-03 -> Covered, Passed
  B4 FALSE -> TC-SHIP-02 -> Covered, Passed

D3 - order.total >= 1000000
  B5 TRUE  -> TC-SHIP-03 -> Covered, Passed
  B6 FALSE -> TC-SHIP-04 -> Covered, Passed

D4 - order.region == INNER_CITY
  B7 TRUE  -> TC-SHIP-04 -> Covered, Passed
  B8 FALSE -> TC-SHIP-05 -> Covered, Passed
~~~

This is a formatting example. Project reports must use data from actual tools and test runs, not illustrative data.

## 18. Review Checklist Before Finalizing Coverage

**Decision identification**
- Have branching points in scope been identified?
- Does each decision have a clear list of outcomes and branches?
- Do nested branches have preconditions to reach them?
- Do `switch` statements have `case` and `default` needing tests?
- Have loops, `catch`, fallbacks, and ternaries been considered?

**Test design**
- Does each branch have specific trigger data?
- Does the test actually reach the decision point?
- Are there tests for both true and false or all cases in scope?
- Are different causes leading to the same branch distinguished?
- Do expected results verify response, data, and side effects?

**Coverage interpretation**
- Are the tool, version, scope, and denominator documented?
- Is branch coverage distinguished from line, condition, and MC/DC coverage?
- Have unexecuted branches been classified by cause?
- Do exclusions have proper rationale and approval?
- Are failing tests distinguished from unexecuted branches?

**Traceability**
- Are Decision IDs and Branch IDs stable?
- Are Test Case IDs linked to Requirement IDs or Rule IDs?
- Is there evidence from coverage reports and execution results?
- Was coverage measured on the right build or commit?

## 19. Conclusion

Branch coverage measures the extent to which control branches have been executed. To design tests, list each decision, its true/false or case/default outcomes, leading conditions, and expected behavior. Tests must provide data to traverse every branch and verify both results and side effects.

Branch coverage complements line coverage and requirements-based testing, yet it does not prove each component condition was tested independently, every combination was run, or business logic is completely right. When needed, combine condition coverage, MC/DC, BVA, decision tables, and state testing. Reports should state scope, denominators, unexecuted branches, exclusions, and links from Decision IDs to Test Case IDs so coverage conclusions can be verified and traced.
