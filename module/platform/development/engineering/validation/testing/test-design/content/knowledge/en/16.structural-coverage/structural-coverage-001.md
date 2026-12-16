# White-Box Design from Code Control Structure

Business requirements tell us what the system must do; source code shows how the system accomplishes it through branches, conditions, loops, and exception handling. When testing only by input and output examples, some branches in the code may never be executed. Defects can reside in rarely taken branches, combined conditions, empty loops, or error-handling blocks that the normal flow does not traverse.

**White-box testing** uses knowledge of a program's internal structure to design test data and execution paths. An important approach is to analyze the control structure, identify statements, branches, and paths, and then select test cases to execute the parts that need to be verified.

Structural coverage helps answer the question "what code was executed?". It does not by itself answer "does the behavior match the requirements?". Therefore, every test still needs a business objective, expected results, meaningful assertions, and traceability links. High coverage is evidence of execution scope, not certification that the system is free of defects.

## Learning Objectives

After this lesson, learners can:

- Read control structures and identify entry points, exit points, conditions, branches, loops, and exception handling.
- Distinguish statement, branch, condition, condition/decision, MC/DC, and path coverage.
- Design test cases from branches and conditions in the code.
- Choose data to test loops for 0, 1, many, and boundary cases.
- Identify unreachable execution paths or paths masked by prior conditions.
- Use cyclomatic complexity to estimate the number of independent paths to consider.
- Combine code coverage results with requirements, business rules, and risks.
- Read coverage reports and address uncovered areas with justification.

## 1. White-Box Testing and Control Structure

White-box testing uses the internal structure of a program to design tests. Testers can inspect code, control flow diagrams, function call sites, conditions, loops, and error-handling branches.

For example, a function that determines whether a learner can enroll may consist of:

1. Checking whether the account is active.
2. Checking whether the role is learner.
3. Checking whether the course is open and has remaining seats.
4. Returning an allow or deny result.

Two inputs may both receive a "deny" result while traversing different branches. A test that checks only the final outcome does not tell whether the branch denying due to a locked account was executed, or whether the branch denying due to an invalid role was executed.

### 1.1. What Is a Control Structure?

Common components:

| Component | Meaning | Example |
|---|---|---|
| Entry point | Where a function or program begins execution | Calling the enrollment check function |
| Sequential statements | Execute in order | Variable assignment, computing a total, calling a function |
| Decision point | Chooses a branch based on a logical expression | if, else if, switch |
| Loop | Repeats a group of statements | for, while, foreach |
| Exit point | Ends a function or an execution path | return, break, throw |
| Exception handling | Transfers flow when an error occurs | try, catch, finally |
| Merge point | Multiple branches rejoin a common flow | Branches of an if continuing together |

### 1.2. Control Flow Graph

A **Control Flow Graph (CFG)** represents code blocks and possible transitions from one block to another:

- A node represents a statement or a sequential block of statements.
- An edge represents a possible transfer of control between two nodes.
- A decision node has multiple outgoing edges, typically corresponding to true/false outcomes or multiple switch branches.
- Entry and exit nodes define the start and end points of the function or code segment under analysis.

Simple example:

~~~mermaid
flowchart TD
    A[Start] --> B[Read account status]
    B --> C{Account active?}
    C -- No --> D[Return deny]
    C -- Yes --> E{Meets prerequisites?}
    E -- No --> D
    E -- Yes --> F[Allow to continue]
    D --> G[End]
    F --> G
~~~

A CFG helps determine which data is needed to traverse a branch. When a branch is unreachable, review the conditions, preconditions, or source code before trying to create a test for it.

## 2. Structural Coverage Levels

Structural coverage has multiple criteria. Each criterion checks a different aspect; a single percentage should not be used to represent all of them.

### 2.1. Statement Coverage

Statement coverage measures the proportion of executable statements that have been run at least once.

\[
\text{Statement Coverage} =
\frac{\text{Number of executed statements}}
{\text{Total number of executable statements in scope}}
\times 100\%
\]

For example, a function has an `if` branch and an `else` branch. If tests only traverse the `if` branch, the statements in `else` have not been executed. To achieve statement coverage, at least one test must pass through each executable statement.

Limitation: running every statement does not mean every outcome of a condition has been tested. A test can pass through a statement in the true branch without ever traversing the false branch.

### 2.2. Branch or Decision Coverage

Branch coverage measures the proportion of decision point control-transfer outcomes that have been executed. For a binary condition, both true and false outcomes must be tested.

\[
\text{Branch Coverage} =
\frac{\text{Number of executed branches}}
{\text{Total number of branches in scope}}
\times 100\%
\]

For example, with `if/else`, tests must traverse both the `if` branch and the `else` branch. With `switch`, `case` and `default` branches need to be examined according to the definitions of the tool and language.

Branch coverage is generally stronger than statement coverage because it requires executing both directions of a decision. However, a decision may consist of multiple sub-conditions; branch coverage does not necessarily cause each sub-condition to take both values.

### 2.3. Condition Coverage

A decision may contain multiple atomic conditions. Condition coverage requires each sub-condition to take both true and false values at least once.

Example:

~~~text
if (isActive && hasPermission) {
    allow();
} else {
    deny();
}
~~~

The two conditions are:

- isActive
- hasPermission

Condition coverage requires each sub-condition to be observed as both true and false. However, this does not automatically guarantee that both the true and false branches of the entire decision were executed.

### 2.4. Condition/Decision Coverage

This criterion combines two requirements:

- Each sub-condition takes both true and false.
- The overall decision takes both true and false.

It helps detect cases where sub-conditions changed values but the overall decision outcome was not yet fully tested.

### 2.5. MC/DC

**Modified Condition/Decision Coverage (MC/DC)** requires demonstrating that each atomic condition can independently change the decision outcome, while the remaining conditions are held fixed in an appropriate manner.

For the decision `A OR B`, independent effect can be demonstrated with pairs:

- Hold B = false, change A from false to true; the decision outcome changes from false to true.
- Hold A = false, change B from false to true; the decision outcome changes from false to true.

MC/DC is commonly used in domains with stringent software assurance requirements. Follow the MC/DC definition, short-circuit rules, and measurement approach of the applicable standard or tool; do not claim MC/DC solely based on test count.

### 2.6. Path Coverage

Path coverage considers sequences of branches from the entry point to the exit point. A path is a sequence of edges executed in the CFG.

Covering every path is usually infeasible in real programs:

- Loops can produce an unbounded number of iterations.
- Many combined conditions cause the number of paths to grow rapidly.
- Some paths cannot occur due to data constraints.

Therefore, teams usually select independent paths, business-critical paths, high-risk paths, or bounded loop iteration counts.

### 2.7. Loop and Exception-Handling Coverage

For loops, test the following situations:

- Zero items to iterate over.
- Exactly one item.
- Multiple items.
- Reaching the allowed limit.
- Exceeding the limit or hitting a stop condition.
- Early exit via `break`, `return`, or exception if applicable.

For exception handling, test:

- No error: traverses the normal flow.
- Catchable error: enters the corresponding `catch`.
- Error at a step before any side effect occurs.
- Error after a side effect has already occurred.
- `finally` or cleanup still runs when an error occurs.

Not every exception needs to be triggered in every test. Prioritize error types that have a clear handling contract, can occur in operation, or have high impact.

## 3. Example: Designing Tests from Branches of an Enrollment Function

Consider the following hypothetical function:

~~~javascript
function canEnroll(user, course) {
  if (!user.active) return false;
  if (user.role !== "learner") return false;
  if (!course.registrationOpen || course.remainingSeats <= 0) return false;
  return true;
}
~~~

The function has three decisions:

- D1: is the account active?
- D2: is the role learner?
- D3: is registration closed or are there no remaining seats?

In D3 there are two sub-conditions:

- C3a: is registration closed?
- C3b: is remaining seats less than or equal to 0?

### 3.1. Baseline Test Set

| Test | Active account | Role | Registration open | Seats | Outcome |
|---|---|---|---|---:|---|
| TC-01 | Yes | Learner | Yes | 1 | Allow |
| TC-02 | No | Learner | Yes | 1 | Deny at D1 |
| TC-03 | Yes | Instructor | Yes | 1 | Deny at D2 |
| TC-04 | Yes | Learner | No | 1 | Deny at D3 because registration closed |
| TC-05 | Yes | Learner | Yes | 0 | Deny at D3 because no seats left |

The tests are designed to keep preceding conditions in an allowing state when needing to reach a subsequent decision. For example, TC-04 must have an active account and learner role to actually reach D3.

### 3.2. Statement and Branch Coverage

TC-01 executes the conditions and statements along the allow path, including `return true`. TC-02 executes the deny statement at D1. TC-03 executes the deny statement at D2. TC-04 executes the deny statement at D3.

With the four tests TC-01 through TC-04:

- Each true/false branch of D1, D2, and D3 is executed.
- The `return false` statements at the three denial points and `return true` are all executed.
- Statement and branch coverage reach 100% within the scope of this illustrative snippet.

TC-05 is still necessary to test the sub-condition of seats equal to 0. It does not add a new overall branch at D3, but tests a different cause leading to the deny branch.

### 3.3. Condition Coverage and MC/DC at D3

Let:

- A = registration is closed.
- B = remaining seats less than or equal to 0.
- D3 = A OR B.

Relevant values:

| Test | A | B | D3 | Meaning |
|---|---|---|---|---|
| TC-01 | False | False | False | Registration open and seats available |
| TC-04 | True | False | True | Registration closed even with seats available |
| TC-05 | False | True | True | Registration open but no seats left |

These three tests show:

- Changing A from false to true while holding B false changes D3 from false to true.
- Changing B from false to true while holding A false changes D3 from false to true.
- Both A and B take true and false values.
- D3 takes true and false outcomes.

Thus, the tests provide independent pairs demonstrating the logical effect of each condition at D3. For short-circuit expressions, tools may distinguish evaluated conditions from skipped ones. When MC/DC must be demonstrated under a specific standard, verify masking rules and tool instrumentation results.

### 3.4. What Tests Do Not Prove

Even when the snippet achieves statement, branch, and condition coverage in the example, the tests still do not prove:

- Whether the learner actually meets prerequisites under the requirements.
- Whether seat reservation is atomic when multiple users submit concurrently.
- Whether negative seat counts or null data are handled properly.
- Whether the function is called at the right time in the enrollment workflow.
- Whether the system creates unwanted transactions or events in another layer.

These aspects require requirements-based, boundary-value, integration, concurrency, or end-to-end testing as appropriate.

## 4. From Source Code to Test Cases

Do not start by running a coverage tool and trying to generate random data to raise percentages. Read the structure and define objectives first.

### 4.1. Design Process

1. **Define code scope.** Choose the function, class, module, or component to test and its related requirements.
2. **Read control flow.** Mark `if`, `switch`, logical operators, loops, `return`, `throw`, and `catch`.
3. **Draw a CFG when needed.** Separate code blocks and control-transfer edges.
4. **List conditions and branches.** Record each atomic condition and possible outcomes.
5. **Identify trigger data.** Find the input values, state, or mocks required to traverse each branch.
6. **Select coverage criteria.** Statement, branch, condition, MC/DC, loop, or path based on requirements and risk.
7. **Write tests with oracles.** Specify expected outcomes, side effects, and post-execution state.
8. **Execute and inspect reports.** Identify unexecuted statements or branches.
9. **Analyze uncovered areas.** Determine whether they are missing tests, unreachable, out of scope, or dead code.
10. **Update traceability.** Link tests to related requirements, rules, and code regions.

### 4.2. Branch Analysis Table

Before writing tests, you can build a table:

| ID | Location / decision | Condition | Branch to run | Trigger data | Test case |
|---|---|---|---|---|---|
| D1-T | Account check | user.active is true | Allow to proceed | Active account | TC-01 |
| D1-F | Account check | user.active is false | Deny | Locked account | TC-02 |
| D2-T | Role check | role is learner | Allow to proceed | Learner | TC-01 |
| D2-F | Role check | role is not learner | Deny | Instructor | TC-03 |
| D3-T | Registration/seats check | A OR B is true | Deny | Registration closed or no seats | TC-04, TC-05 |
| D3-F | Registration/seats check | A and B both false | Allow | Registration open, seats available | TC-01 |

The table helps identify early which branches lack test data and which test is responsible for covering each branch.

## 5. Condition Coverage in Logical Expressions

Decisions can contain AND, OR, NOT, and multiple nested conditions. If only the final outcome is checked, a sub-condition may always take the same value.

### 5.1. AND and OR

With `A AND B`, the decision is true only when both A and B are true. With `A OR B`, the decision is true when at least one condition is true.

| A | B | A AND B | A OR B |
|---|---|---|---|
| False | False | False | False |
| False | True | False | True |
| True | False | False | True |
| True | True | True | True |

For condition coverage, design tests so each sub-condition takes both true and false. For branch coverage, the overall outcome must take both true and false. For MC/DC, show that each sub-condition can independently change the decision outcome.

### 5.2. Nested Conditions and Short-Circuiting

Programming languages may stop evaluating an expression once the outcome is already known:

- With `A AND B`, if A is false then B may not be evaluated.
- With `A OR B`, if A is true then B may not be evaluated.

This affects condition coverage and MC/DC reporting. A test may set a value for B, yet B is never actually executed. Read the definitions of the tool and standard in use, especially when the software has strict MC/DC requirements.

If a sub-condition is masked due to short-circuiting, additional tests may be needed to force that condition to be evaluated. Do not alter code solely to hit a coverage number if the change alters semantics or falls outside work scope.

### 5.3. Multi-Valued Conditions

Not every decision is true/false. `switch` or pattern matching can have multiple branches:

~~~text
switch (payment.status) {
  case "PENDING": return waitForResult();
  case "PAID": return confirmEnrollment();
  case "DECLINED": return releaseReservation();
  default: return markForReview();
}
~~~

Test each supported status and the `default` branch. If a status is believed impossible, back that up with the contract or state model; if an external API can send unexpected values, the `default` branch typically needs testing.

## 6. Loop Coverage

Loops can fail on iteration counts, stop conditions, counter updates, first/last elements, or behavior on an empty list.

Example:

~~~javascript
function countInvalid(items) {
  let invalid = 0;
  for (const item of items) {
    if (!item.valid) {
      invalid += 1;
    }
  }
  return invalid;
}
~~~

A basic test set:

| Test | List | Expected result | Objective |
|---|---|---:|---|
| TC-LOOP-01 | Empty | 0 | Loop 0 times |
| TC-LOOP-02 | One valid item | 0 | Loop 1 time, false branch |
| TC-LOOP-03 | One invalid item | 1 | Loop 1 time, true branch |
| TC-LOOP-04 | Multiple items mixing valid/invalid | Correct count | Multiple iterations and both branches |
| TC-LOOP-05 | Maximum supported size | Matches invalid item count | Boundary check |

If there is a limit on item count, add values just below, at, and just above the contract limit. If the loop has `break` or `continue`, add tests to verify the stop condition and skipping of elements.

### 6.1. Nested Loops

Nested loops can multiply execution counts by the product of dataset sizes. Consider:

- Empty outer collection.
- Non-empty outer collection with empty inner collection.
- One item in each collection.
- Multiple items at both levels.
- Error-triggering item at the beginning, middle, or end.
- Early exit conditions in the inner loop and outer loop.

It is unnecessary to test every large size if risk is low; choose representative sizes and limits based on risk, complexity, and resources.

## 7. Path Coverage and Cyclomatic Complexity

A program with many decision points has many paths. Covering all paths can be impossible when loops or many conditions exist.

**Cyclomatic Complexity** estimates the number of linearly independent paths in a CFG. For a single connected graph, the common formula is:

\[
V(G) = E - N + 2
\]

Where:

- E is the number of edges in the graph.
- N is the number of nodes.

For a CFG with P connected components, the general formula is:

\[
V(G) = E - N + 2P
\]

In code with standard control structures, it can be estimated as the number of decision points plus 1, provided the same convention is used and compound branches are handled consistently.

This metric helps identify complexity and the number of independent paths to review. It does not automatically generate test cases and does not guarantee covering every practical path.

### 7.1. Independent Paths

An independent path is a path containing at least one edge that has not appeared in previously selected paths. A basis set of independent paths can help design baseline tests to traverse edges in the CFG.

After selecting paths, find input data that causes the program to execute each path. If a path is unreachable, check:

- Preconditions that cannot be satisfied simultaneously.
- Data normalized or validated in a prior layer.
- Dead code or impossible branches.
- A CFG model that does not accurately reflect the real flow.

### 7.2. Do Not Equate Independent Paths with All Paths

Covering a basis set of independent paths does not mean every branch ordering or every iteration count has been tested. It is a way to pick a representative set to cover edge structure. Business-critical paths, loops, and exception errors still need to be selected explicitly.

## 8. Exception Handling and Error Paths

Error flows are often overlooked because tests focus only on success outcomes. However, exception handling can contain critical side effects such as releasing resources, rolling back, or writing audit logs.

Example:

~~~text
try {
    reservation = reserveSeat(courseId, learnerId);
    payment = charge(amount, idempotencyKey);
    confirmEnrollment(reservation, payment);
} catch (PaymentDeclined error) {
    releaseSeat(reservation);
    recordFailure(error);
} finally {
    closeTemporaryResources();
}
~~~

Tests to consider:

| Situation | Path | Outcome to verify |
|---|---|---|
| All steps succeed | try completes | Enrollment confirmed; temporary resources closed |
| Seat reservation fails | Error before payment | Payment gateway not called |
| Payment declined | Enters matching catch | Seat released and failure recorded |
| Error confirming enrollment | Error after payment | Retry or compensation executed per policy |
| Error in cleanup | finally encounters error | Error recorded without masking original error per contract |

This example only illustrates structure. In a real system, identify transactions, call order, compensating actions, and final state. Do not assume `finally` always guarantees cleanup success if cleanup itself can fail.

### 8.1. Testing Specific Catch vs. General Catch

If there are multiple `catch` blocks, determine which exception types enter each branch. Tests should verify:

- Specific exceptions are handled by the corresponding `catch`.
- Exceptions outside specific groups enter a general `catch` if present.
- Uncaught exceptions propagate to the right layer per contract.
- No broad `catch` swallows errors and returns a false success.

## 9. From Coverage Reports to Testing Decisions

Coverage reports typically show unexecuted statements, branches, or conditions. Do not look only at the overall percentage. Open the uncovered details and identify the root cause.

| Code region status | Possible meaning | Action |
|---|---|---|
| Not traversed by any test | Missing test or wrong test data | Design a test to trigger the branch |
| Unreachable | Unsatisfiable condition or dead code | Verify invariants; remove dead code via proper change process |
| Out of scope | Library code or non-target component | Document scope and exclusion rationale |
| Executed on one side only | Missing opposite branch | Add test for the other outcome |
| Sub-condition lacks values | Overall branch ran but sub-condition was masked | Design appropriate condition/MC/DC tests |
| Executed without assertions | Test runs code without checking behavior | Add meaningful oracles and assertions |

### 9.1. Uncovered Regions Are Not Always Missing Tests

A branch may be unreachable due to preconditions, or may only exist on an out-of-scope platform. Gather evidence and record the decision. Do not add artificial tests solely to inflate percentages.

Conversely, do not exclude a branch just because it runs rarely. If the branch involves payment rejection, permission revocation, or data recovery, risk may be high despite low frequency.

### 9.2. Coverage Does Not Measure Assertion Quality

A test can run through lines of code and finish without verifying results. For instance, calling an enrollment creation function without checking record status, seat count, events, or access rights. The coverage report may rise, yet the test fails to catch defects if the system returns wrong data.

Every test needs assertions tied to rules: return values, state, side effects, unchanged data, and expected errors raised.

## 10. Linking Code Structure to Requirements and Test Cases

White-box testing starts from code, yet the test suite must still trace back to requirements or risks. With only function code and coverage percentages, the team cannot easily explain why a branch needs testing or whether tests verify the right rules.

A traceability matrix can include:

| Requirement / rule | Code location | Structure to cover | Test case | Expected result |
|---|---|---|---|---|
| REQ-ENR-01: only active accounts may enroll | canEnroll, D1 | Active / locked branch | TC-01, TC-02 | Allow to proceed / deny |
| REQ-ENR-02: only learners may enroll | canEnroll, D2 | Valid role / wrong role branch | TC-01, TC-03 | Allow to proceed / deny |
| REQ-ENR-03: registration must be open and have seats | canEnroll, D3 | Registration and capacity conditions | TC-01, TC-04, TC-05 | Allow / deny with right reason |
| REQ-ENR-04: do not reserve seat when denied | Enrollment service | Error branch and side effects | Rejection integration test | No reservation created |

When code changes, examine both directions:

- Requirement changes: identify affected conditions, branches, data, and tests.
- Code structure changes: determine whether the change reflects a new rule, refactored code, or a new branch needing an oracle.

A new branch does not automatically imply a new requirement; still, identify its purpose and expected behavior before accepting tests added purely to boost coverage.

## 11. Combining Structural Coverage with Test Design Techniques

Structural coverage complements specification-based testing techniques:

| Technique | Key question | Role when combined |
|---|---|---|
| Equivalence partitioning | Which input groups behave similarly? | Choose representative data to traverse branches |
| Boundary value analysis | At which thresholds does behavior change? | Trigger branches just below, at, and above boundaries |
| Decision table | Which condition combinations lead to which actions? | Define oracles for branches and combined conditions |
| State transition | Which events cause state changes? | Test paths between states and error branches |
| T-way | How do multiple parameters interact? | Select systematic input combinations to trigger structures |
| Risk-based testing | Which defects carry the biggest consequences? | Prioritize critical but rare branches, exceptions, and paths |

For example, coverage shows the "capacity equals 0" branch was executed. Boundary value analysis helps pick 0, 1, and negative values if allowed by the domain representation; decision tables specify when to move to a waitlist; state testing verifies no reservation is created when full.

## 12. Common Pitfalls

| Pitfall | Consequence | Improvement |
|---|---|---|
| Treating 100% statement coverage as a correct system | False branches or oracles may remain untested | Combine branch, condition, and business assertions |
| Writing tests solely to raise percentages | Tests run code without proving behavior | Give every test an objective and expected result |
| Confusing branch coverage with condition coverage | Sub-condition values get missed | Check each atomic condition |
| Ignoring short-circuiting | Condition has a value in data but is never evaluated | Read condition/MC/DC reports and design suitable tests |
| Trying to cover all paths with loops | Unbounded number of cases | Use independent paths, loop bounds, and risk |
| Ignoring catch/finally | Cleanup or compensation bugs go undetected | Test error paths with business impact |
| Excluding uncovered branches without justification | Rare but severe bugs may slip through | Document rationale for unreachability or out-of-scope status |
| Over-mocking | Real branches do not run or interactions are hidden | Mock only boundaries needing control; add integration checks |
| Failing to trace code to requirements | Hard to assess impact when requirements or code change | Maintain a requirement-structure-test matrix |

## 13. White-Box Test Design Checklist

- [ ] Code scope and related requirements are defined.
- [ ] Decision points, branches, loops, and exceptions are listed.
- [ ] Coverage criterion is clearly selected: statement, branch, condition, MC/DC, or path.
- [ ] Data capable of triggering each branch is identified.
- [ ] Every test has a meaningful oracle and assertions.
- [ ] Sub-conditions and short-circuiting are considered.
- [ ] Loops are tested for 0, 1, many, and appropriate boundary cases.
- [ ] `catch`, `finally`, and critical error paths are tested.
- [ ] Unreachable paths are justified and documented.
- [ ] Coverage reports are read at the statement/branch level, not just overall percentage.
- [ ] Side effects and final state are verified when relevant.
- [ ] Test cases trace back to requirements, rules, or risks.
- [ ] Coverage is reported separately from PASS/FAIL results.

## Conclusion

White-box design from control structure starts by reading the code and identifying decision points, sub-conditions, loops, and error paths. Statement coverage shows which statements ran; branch coverage verifies decision directions; condition coverage and MC/DC examine the impact of individual conditions; path and loop coverage extend analysis to execution sequences. No single criterion by itself proves requirements are satisfied. Combine structural reports with boundary data, decision tables, state models, assertions, and traceability so every test both executes the targeted code and proves business behavior.
