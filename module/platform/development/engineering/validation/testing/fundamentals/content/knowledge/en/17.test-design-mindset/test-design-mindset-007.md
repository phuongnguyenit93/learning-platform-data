# Statements, Branches, and Paths: Perspectives on Code Structure

## Learning Objectives

After this lesson, learners can:

1. Explain structural testing and its relationship to white-box testing.
2. Distinguish statement coverage, branch/decision coverage, condition coverage, and path coverage.
3. Read the control flow of a code snippet to identify branch points, paths, and boundary cases.
4. Design data and test cases to exercise key statements, decision outcomes, and paths.
5. Use cyclomatic complexity to estimate the number of linearly independent paths to consider.
6. Interpret code coverage reports accurately, recognize limitations of coverage percentages, and combine structural testing with requirements-based testing.

## 1. Why Look Inside Code Structure?

A test case can walk through a successful purchase flow and confirm the user receives an order ID. Yet inside the source code there may still be an unexecuted out-of-stock branch, an untested payment-declined condition, or an error-handling path that runs only when a dependency times out.

Requirements-based testing answers: **Does the system do what users and the business need?** Structural testing answers a different question: **Which parts of the logic and control flow in the code were actually executed by the tests?**

**Structural testing** designs or evaluates tests based on the software's internal structure, such as statements, branches, conditions, control flow, and paths. Because testers need to understand code structure or control models, this approach is commonly called white-box testing.

For example, a shipping fee calculation function has three cases:

- Order reaches the free-shipping threshold.
- Order is below threshold and in a remote zone.
- Order is below threshold and in a standard zone.

Testing only a free-shipping order verifies one branch, while the other two branches remain unexecuted. Looking at code structure reveals execution paths that need dedicated data.

### 1.1. Structural Testing Complements Functional Testing

| Perspective | Primary question | Design basis |
| --- | --- | --- |
| Functional / black-box testing | Does the system meet requirements and rules? | Requirements, acceptance criteria, workflows, and contracts. |
| Structural / white-box testing | Which statements, branches, conditions, and paths were executed? | Source code, control-flow graphs, and component structure. |

The two perspectives do not replace each other. A test can execute every statement yet miss a business defect if its expected result is wrong. Conversely, a functional test can spot a UI discrepancy without revealing which internal branches were never tested.

### 1.2. When to Use the Structural Perspective?

- When testing logic with multiple branches, nested conditions, or exception handling.
- When searching for code segments not yet executed by the test suite.
- When assessing risks in authorization, billing, state transitions, or error-handling logic.
- When adding tests for source-code changes.
- When diagnosing why an existing test did not enter a key branch.
- When evaluating code coverage metrics in CI.

Structural testing is especially useful at the component and integration levels, though it also applies at other levels when implementation structure or models are accessible.

## 2. Statements, Decisions, Branches, and Paths

Before measuring coverage, understand the structural units under examination.

### 2.1. Statement

A statement is an executable unit in a program, such as an assignment, function call, return statement, or state-update operation.

Example:

~~~python
fee = 30000
total = subtotal + fee
return total
~~~

This snippet has three executable statements. If a test executes all three, they count as covered according to the tool's statement measurement.

### 2.2. Decision

A decision is a control expression yielding a boolean/logical result, typically governing which direction execution takes. Example:

~~~python
if stock >= requested:
    reserve_stock()
else:
    reject_order()
~~~

The comparison between stock and requested quantity is a decision. It has two outcomes: True and False.

### 2.3. Branch

A branch is an execution direction selectable from a control structure. In an if/else statement, there are true and false branches. In switch/match constructs, branches correspond to individual cases. Loops also have control directions such as continuing iteration or exiting.

In many tools, branch coverage and decision coverage are used nearly synonymously: every outcome of each decision must execute. Some tools or standards distinguish counting branches from decision outcomes; read your tool's definition to interpret the denominator accurately.

### 2.4. Path

A path is a sequence of nodes and edges in control flow that execution can traverse from entry to exit. A path can span multiple consecutive decisions.

Example:

~~~python
if is_member:
    apply_member_discount()

if has_coupon:
    apply_coupon()

finalize_order()
~~~

Branch combinations yield four paths:

1. Member, with coupon.
2. Member, without coupon.
3. Non-member, with coupon.
4. Non-member, without coupon.

With two independent binary decisions, maximum path combinations in this simple structure are $2^2 = 4$. As decisions grow, combinations increase rapidly; loops can create unbounded paths if iteration counts are unconstrained.

## 3. Control-Flow Models

A control-flow graph (CFG) represents program structure using:

- **Nodes:** a statement, block of statements, or decision point.
- **Edges:** directional transitions from one node to another.
- **Entry/exit points:** where control flow begins or terminates.
- **Decision nodes:** where control flow splits into multiple next directions.

Example:

~~~mermaid
flowchart TD
    A["Start"] --> B["Read stock and requested quantity"]
    B --> C{"Stock sufficient?"}
    C -->|"Yes"| D["Reserve stock"]
    C -->|"No"| E["Reject order"]
    D --> F["Return result"]
    E --> F
    F --> G["End"]
~~~

The graph shows one decision producing two branches. Covering both outcomes requires at least one test traversing the reserve branch and one traversing the reject branch, with data satisfying their respective preconditions.

### 3.1. From Source Code to Test Data

Given condition `stock >= requested`:

| Stock | Requested quantity | Condition outcome | Branch |
| ---: | ---: | --- | --- |
| 5 | 2 | True | Reserve stock |
| 5 | 5 | True | Reserve exact remaining stock |
| 5 | 6 | False | Reject |

Selecting data on both sides of the condition exercises both branches. Still, check upstream rules such as whether requested quantity is valid; if `quantity=0` is rejected earlier, the test might never reach the stock decision.

### 3.2. Infeasible Branches

Not every combined path in a graph can occur with valid inputs. A path is called an **infeasible path** if no inputs satisfy all conditions along it.

Example:

~~~python
if quantity > 0:
    if quantity < 0:
        reject_order()
~~~

The inner branch cannot be reached with the same `quantity` because the outer condition requires `quantity > 0` while the inner requires `< 0`. Tools may report uncovered code, yet no valid test can execute it. Identify whether it is dead code, contradictory conditions, or a measurement limitation; never fabricate fake data to force tests down impossible states.

## 4. Statement Coverage

Statement coverage measures the proportion of executable statements executed at least once by the test suite.

\[
\text{Statement coverage} =
\frac{\text{Number of executed statements}}
{\text{Total measurable executable statements}}
\times 100\%
\]

### 4.1. Example

~~~python
def notify_if_urgent(urgent):
    if urgent:
        send_alert()
    record_audit()
    return "done"
~~~

Suppose only `urgent=True` runs:

- `if urgent` is evaluated.
- `send_alert()` executes.
- `record_audit()` executes.
- `return "done"` executes.

All executable statements in the snippet ran, so statement coverage can reach 100%. Yet the `urgent=False` branch was never executed.

### 4.2. Strengths and Limitations

Strengths:

- Easy to understand and commonly collected automatically by tools.
- Helps uncover code that has never executed.
- Useful as an initial indicator when building a test suite.

Limitations:

- Does not prove all decision outcomes were tried.
- Does not prove expected results are right.
- Does not guarantee boundary conditions or abnormal data were tested.
- Statements can execute with weak or missing assertions verifying outcomes.

Therefore, 100% statement coverage does not mean 100% quality or zero remaining defects.

## 5. Branch and Decision Coverage

Branch coverage checks whether every possible decision outcome—or every branch per the tool's definition—has executed.

\[
\text{Branch coverage} =
\frac{\text{Number of executed branches}}
{\text{Total measurable branches}}
\times 100\%
\]

### 5.1. Example of an Unexecuted Branch

For `notify_if_urgent`:

- Test A: `urgent=True` traverses the branch calling `send_alert()`.
- Test B: `urgent=False` skips that branch and continues to record audit.

Test A alone can reach 100% statement coverage, yet branch coverage covers only one of two branches. Adding Test B covers both True and False.

### 5.2. Shipping Fee Function Example

~~~python
def shipping_fee(subtotal, is_remote):
    if subtotal >= 500000:
        fee = 0
    elif is_remote:
        fee = 50000
    else:
        fee = 30000
    return fee
~~~

Paths:

| Test | subtotal | is_remote | Path | Expected fee |
| --- | ---: | --- | --- | ---: |
| SH-01 | 600,000 | False | Free-shipping branch | 0 |
| SH-02 | 400,000 | True | Below threshold, remote zone | 50,000 |
| SH-03 | 400,000 | False | Below threshold, standard zone | 30,000 |

These three tests execute all three branches in the function. Add boundary values 499,999, 500,000, and 500,001 if the goal also includes verifying exact threshold logic.

### 5.3. Does Branch Coverage Guarantee Every Statement Runs?

In typical measurable code, covering every branch usually causes statements inside those branches to execute. However, tool definitions and code exclusions can affect results. More importantly, branch coverage does not automatically ensure every combination of sub-conditions inside a compound decision was tested.

## 6. Condition Coverage

A decision can combine multiple smaller boolean conditions. Condition coverage checks whether each atomic condition has taken both True and False values at least once.

Example:

~~~python
def approve_refund(is_paid, within_window):
    if is_paid and within_window:
        approve()
    else:
        reject()
~~~

The decision consists of two conditions:

- A: `is_paid`
- B: `within_window`

A test set might contain:

| Test | A: paid | B: within window | Decision outcome |
| --- | --- | --- | --- |
| RF-01 | True | True | True |
| RF-02 | False | True | False |

These two tests cover both decision outcomes: True and False. A has taken True and False, yet B took only True. Therefore:

- Branch/decision coverage reaches 100% for the two `if` branches.
- Condition coverage is below 100% because condition B was never False.

To achieve condition coverage, add:

| Test | A | B | Decision outcome |
| --- | --- | --- | --- |
| RF-03 | True | False | False |

Now both A and B have taken True and False.

### 6.1. Why Does Condition Coverage Differ from Branch Coverage?

Branch coverage looks at the final outcome of the decision expression. Condition coverage looks at each atomic sub-condition inside that expression.

For `A and B`, one False condition makes the whole decision False. Testing only `A=False, B=True` and `A=True, B=True` executes both branches, yet leaves unverified whether B independently affects the decision.

Condition coverage helps spot overlooked conditions in test design, though on its own it still does not prove each condition independently alters the decision outcome.

## 7. Modified Condition/Decision Coverage (MC/DC)

**Modified Condition/Decision Coverage (MC/DC)** is a stronger coverage criterion typically used in domains with stringent assurance requirements. Its goal is to demonstrate that each atomic condition can independently alter the decision outcome while other conditions are held appropriately.

For `A and B`, three combinations work:

| Test | A | B | Decision | Proof |
| --- | --- | --- | --- | --- |
| MC-01 | True | True | True | Baseline outcome |
| MC-02 | False | True | False | Flipping A changes decision, holding B=True |
| MC-03 | True | False | False | Flipping B changes decision, holding A=True |

From this:

- A independently changes the decision across MC-01 and MC-02.
- B independently changes the decision across MC-01 and MC-03.
- The decision reaches both True and False.

MC/DC does not merely count whether each condition took True and False. It requires pairs of tests showing each condition's independent effect on the decision. For more complex expressions, analyze logic, condition masking, data constraints, and applicable industry/standard rules.

MC/DC typically appears in high-safety software. Do not apply it superficially or claim MC/DC based merely on condition-coverage percentages without proving each condition's independence.

## 8. Path Coverage

Path coverage examines possible paths through control flow. One test executes one concrete path; multiple tests may be required to cover distinct paths.

### 8.1. Example with Two Sequential Decisions

~~~python
def calculate_discount(is_member, has_coupon):
    discount = 0
    if is_member:
        discount += 10000
    if has_coupon:
        discount += 20000
    return discount
~~~

There are four paths:

| Test | is_member | has_coupon | Expected discount |
| --- | --- | --- | ---: |
| PD-01 | True | True | 30,000 |
| PD-02 | True | False | 10,000 |
| PD-03 | False | True | 20,000 |
| PD-04 | False | False | 0 |

Running only PD-01 and PD-04 gives both True and False for each decision across the suite, yet the other two combinations remain unexecuted. A test suite can hit 100% branch coverage without achieving path coverage across these four paths.

### 8.2. Why Is Full Path Coverage Hard to Achieve?

- Path counts grow multiplicatively with decisions and branch combinations.
- Loops can create infinite paths when iteration counts are unbounded.
- Recursion creates varying execution depths.
- Some combined paths cannot occur due to logic constraints.
- Defects may depend on data, timing, state, or execution schedules outside the CFG.

Consequently, 100% path coverage is usually impractical in programs with loops or many conditions. Teams typically bound loop iterations, pick key paths, or apply independent-path criteria.

### 8.3. Feasible and Infeasible Paths

A feasible path has at least one input set satisfying every condition along that path. An infeasible path cannot execute under any valid input.

When a tool reports an uncovered branch, check:

1. Does any input satisfy the conditions to reach the branch?
2. Is the branch excluded by an earlier condition?
3. Can the environment or test harness establish the needed state?
4. Is it dead logic, a contradictory condition, or an instrumentation limit?

Do not invent fake tests or distort production conditions solely to boost coverage percentages. Document the rationale if a code section is unreachable or out of scope.

## 9. Cyclomatic Complexity and Independent Paths

Cyclomatic complexity estimates the number of linearly independent paths in a control-flow graph. This metric can guide how many cases to examine to cover independent control structures.

General formula:

\[
M = E - N + 2P
\]

Where:

- $E$: number of edges in the graph.
- $N$: number of nodes in the graph.
- $P$: number of connected components (for a single function/graph, typically 1).

For a single-entry, single-exit graph, the formula simplifies to $M = E - N + 2$. In typical structured code, it can be estimated as the number of decision points plus 1.

### 9.1. Example

The `shipping_fee` function has two decision points:

1. `subtotal >= 500000`
2. `is_remote` (evaluated only when the first decision is False)

Cyclomatic complexity for this structure is `2 + 1 = 3`. There are three independent paths:

- Reaches free-shipping threshold.
- Below threshold and remote zone.
- Below threshold and standard zone.

The three tests SH-01, SH-02, and SH-03 cover these independent paths.

### 9.2. What Does This Metric Say and Not Say?

Cyclomatic complexity:

- Helps estimate branching density and control-flow complexity.
- Helps prioritize code reviews and test design for branch-heavy functions.
- May indicate code needing decomposition or simplification.

Yet it does not:

- Show whether tests have accurate assertions.
- Directly measure understandability of the overall design.
- Prove all data combinations or states were tested.
- Indicate how many defects reside in the function.
- Guarantee every path is feasible.

It is a structural metric, not a standalone quality measure.

## 10. Designing Tests from Code Structure

A practical workflow:

1. **Identify objective and test basis:** which rule needs verification, and which code or component implements it?
2. **Read control structure:** find `if`, `else`, `switch`, loops, exception handlers, compound conditions, and return points.
3. **Draw or inspect the CFG:** identify decision nodes, branches, and critical paths.
4. **Map conditions to data:** choose inputs making conditions True/False, traversing each branch, and setting required states.
5. **Define independent expected results:** use requirements, rules, formulas, or invariants.
6. **Write tests and assertions:** verify meaningful outcomes, not mere code execution.
7. **Run and inspect coverage reports:** identify missing statements/branches.
8. **Analyze uncovered code:** add tests, document infeasible paths, or inspect dead code.
9. **Assess residual risk:** record what remains untested and why.

### 10.1. Example Designing by Branch

Code:

~~~python
def can_place_order(customer_active, stock, quantity):
    if not customer_active:
        return "CUSTOMER_INACTIVE"
    if quantity < 1 or quantity > 5:
        return "INVALID_QUANTITY"
    if stock < quantity:
        return "OUT_OF_STOCK"
    return "ACCEPTED"
~~~

Proposed tests:

| Test | customer_active | stock | quantity | Expected path | Expected result |
| --- | --- | ---: | ---: | --- | --- |
| OR-01 | False | 5 | 2 | Inactive customer branch | CUSTOMER_INACTIVE |
| OR-02 | True | 5 | 0 | Invalid quantity branch | INVALID_QUANTITY |
| OR-03 | True | 5 | 6 | Over-limit quantity branch | INVALID_QUANTITY |
| OR-04 | True | 2 | 3 | Out-of-stock branch | OUT_OF_STOCK |
| OR-05 | True | 5 | 2 | Accepted branch | ACCEPTED |

OR-02 and OR-03 enter the same branch for `quantity < 1 or quantity > 5`, yet verify both sides of the value domain. If the goal is solely branch coverage, one representative could execute the rejection branch; if the goal is boundary logic verification, both are needed.

Condition order matters: OR-01 never reaches later decisions due to early return. Using only `customer_active=False` leaves the `quantity` and `stock` branches unexecuted.

### 10.2. Designing Tests for Compound Conditions

For `quantity >= 1 and quantity <= 5`, test:

- `quantity=1` and `quantity=5` to verify valid boundaries.
- `quantity=0` so the first condition is False.
- `quantity=6` so the second condition is False.
- An interior value like `3` to check typical behavior.

If MC/DC is needed, select pairs of inputs so each condition independently flips the decision outcome while the other holds appropriately. Do not confuse boundary value counts with MC/DC evidence; the two techniques serve different goals.

## 11. Interpreting Code Coverage Reports

A coverage tool might report:

| Metric | Illustrative result |
| --- | ---: |
| Statement coverage | 92% |
| Branch coverage | 78% |
| Condition coverage | 70% |
| Function coverage | 95% |

These metrics have different denominators. Do not arbitrarily add or average them into an "overall coverage score." Inspect:

- Which unit does the metric measure?
- Are generated code, library code, or out-of-scope files included?
- Which sections contain the uncovered branches and what risks do they carry?
- Are there infeasible paths or dead code?
- Do tests have strong enough assertions to catch wrong outcomes?
- Did the suite run on the right build and configuration?

### 11.1. Higher Coverage Does Not Equal Better Tests

Suppose a test invokes a function and runs through every statement without checking the result. Coverage rises, yet the test catches zero calculation bugs.

One test with strong assertions on a critical branch is sometimes worth more than many tests that merely execute code without verifying behavior.

To evaluate test quality, also examine:

- Quality of expected results and assertions.
- Ability to detect known defects or controlled injected faults (mutation testing).
- Requirement and risk coverage.
- Stability, reproducibility, and feedback speed.
- Uncovered code segments and their reasons.

### 11.2. Line Coverage vs. Statement Coverage

One line of code can contain multiple statements, or one statement can span multiple lines. Hence line coverage and statement coverage need not match. Check whether the tool measures lines, statements, or blocks to interpret reports accurately.

Example:

~~~python
if urgent: send_alert(); record_audit()
~~~

One line contains two statements. A line-coverage tool may mark the line executed when only part of it runs, whereas statement coverage can distinguish individual statements. Exact counting depends on language and tooling.

## 12. Limitations and Risks of Chasing Coverage

### 12.1. Executed Code Does Not Mean Properly Tested Code

Coverage shows a structural element executed. It does not prove:

- Outcomes were compared against the right oracle.
- Assertions can detect discrepancies.
- Inputs represent realistic data.
- Non-functional requirements were checked.
- External integrations work properly.
- Code is defect-free.

### 12.2. High Coverage Can Mask Weak Tests

A test can invoke a function, check nothing, and still mark every line executed. If teams enforce percentage targets without reviewing assertion quality, authors may optimize for executing lines rather than verifying behavior.

### 12.3. Uncoverable Code

Common causes:

- Infeasible branches from contradictory conditions.
- Dead or unreferenced code.
- Error handling triggered only in special environments.
- Hard-to-construct states or external dependencies.
- Instrumentation or tooling limitations.

Teams should classify and document reasons. Never exclude code from denominators just to inflate percentages without proper justification and approval.

### 12.4. Do Not Optimize a Single Number

Coverage is a diagnostic compass. The real goal is reducing risk and gathering trustworthy evidence. One untested billing or authorization branch can matter far more than dozens of uncovered utility lines.

## 13. Combining Structural Coverage with Other Design Techniques

| Technique | Perspective | How to combine |
| --- | --- | --- |
| Equivalence partitioning | Data groups handled similarly | Pick values from each class to exercise corresponding branches. |
| Boundary values | Values at and near limits | Trigger `<`, `<=`, `>`, and `>=` comparisons precisely. |
| Decision tables | Business rule combinations | Cross-check business combinations against code branches. |
| State transitions | Behavior by prior/next state | Supply data exercising allowed and rejected transition branches. |
| Risk-based testing | Impact and likelihood | Prioritize critical branches, error paths, and rare dangerous paths. |
| Mutation testing | Ability of tests to catch deliberate faults | Verify assertions detect flipped or altered logic. |

A strong test suite blends multiple perspectives. For example, branch coverage reveals an unexecuted out-of-stock branch; data partitioning selects an out-of-stock SKU; decision tables test combinations of customer state and stock; assertions verify no order is created.

## 14. Structural Test Design Checklist

### Before Writing Tests

- [ ] Feature and rules to verify are identified.
- [ ] Relevant control structures have been read.
- [ ] Statements, decisions, conditions, and branches are identified.
- [ ] Critical paths and data constraints are mapped.
- [ ] Independent oracles/expected results exist.

### When Selecting Data and Writing Tests

- [ ] Data exists to trigger every needed branch.
- [ ] Boundary values cover comparison conditions.
- [ ] Compound conditions are examined at condition or MC/DC level where required.
- [ ] Preconditions and initial states are verified.
- [ ] Assertions verify meaningful behavior and outcomes.
- [ ] Infeasible paths are identified and explained.

### When Reading Reports

- [ ] Know whether the tool measures statement, line, branch, condition, or path coverage.
- [ ] Inspect uncovered code, not just the percentage.
- [ ] Analyze dead code, infeasible branches, and instrumentation limits.
- [ ] Tie coverage to the right build and test suite.
- [ ] Document residual risk; never treat coverage as sole proof of quality.

## 15. Practice Exercises

### Exercise 1 — Distinguishing Statement and Branch Coverage

Given code:

~~~python
def send_reminder(is_overdue):
    if is_overdue:
        send_notification()
    write_audit_log()
    return True
~~~

Only `is_overdue=True` runs. Which statements executed? Which branch did not execute? What might statement and branch coverage be?

**Self-Check Hint:** `send_notification`, `write_audit_log`, and `return True` all executed; statement coverage can be 100%. The False branch never ran, so branch coverage is 1/2 = 50% under a two-outcome decision model.

### Exercise 2 — Condition Coverage

Given condition `is_paid and within_window`. Two tests are `(True, True)` and `(False, True)`. What levels do decision coverage and condition coverage reach?

**Self-Check Hint:** The decision has True and False, so branch/decision coverage is 100%. `is_paid` took both values, whereas `within_window` took only True; condition coverage is not yet 100%. Adding `(True, False)` covers `B=False`.

### Exercise 3 — Designing MC/DC

For decision `A and B`, pick the minimal test set demonstrating each condition independently flips the decision.

**Self-Check Hint:** Use `(A=True, B=True)` for decision True; `(A=False, B=True)` proves A independently; `(A=True, B=False)` proves B independently. Each pair changes only one condition while holding the other at True.

### Exercise 4 — Paths and Combinations

A function has two sequential decisions, each with two independent branches. How many path combinations exist in this simple model? List the Boolean test inputs.

**Self-Check Hint:** There are $2^2 = 4$ combinations: `(True, True)`, `(True, False)`, `(False, True)`, `(False, False)`. If constraints or early returns exist, verify which combinations are actually feasible.

### Exercise 5 — Interpreting Practical Coverage

The pipeline reports 98% statement coverage and 72% branch coverage. Should the team conclude quality is 98%? List next steps.

**Self-Check Hint:** No. Inspect which logic owns the uncovered branches, prioritize by risk, check whether critical error/boundary branches went unexecuted, review assertions and oracles, check dead code/infeasible branches, and add targeted tests. Report both metrics along with residual risks.

## Key Takeaways to Apply

Statement coverage indicates which code executed; branch coverage indicates which decision outcomes ran; condition coverage examines individual Boolean conditions; MC/DC tests independent influence of each condition; path coverage examines branch sequences and execution flows.

Use code structure to uncover gaps and pick targeted data, while always cross-checking against requirements and oracles. Coverage percentages are evidence of structural execution within a scope, not certification that software is defect-free. Combining coverage with strong assertions, risk-based testing, and other design techniques yields a much more useful test suite.
