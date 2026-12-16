# Basis Paths and the Meaning and Limits of Cyclomatic Complexity

## Learning Objectives

After this lesson, you will be able to read a control flow graph (CFG), calculate cyclomatic complexity, identify a set of basis paths, turn each path into a test case with test data and expected results, and explain what this technique does not prove. You will also be able to handle infeasible paths, loops, and data-constrained branches without using the complexity number as a standalone quality target.

## 1. What is basis path testing?

**Basis path testing** is a test design technique based on a program's control-flow structure. The tester models processing points and transition directions as a graph, then identifies a set of independent paths sufficient to represent the independent branches in the graph.

A program can have a huge number of paths as decisions combine. When loops exist, the number of paths can grow without bound. Instead of trying to test every path, basis path testing selects a basis set of paths that are structurally independent. Each path is executed with a specific set of data to verify the corresponding behavior.

This technique is commonly used at the unit test or component test level, where functions, conditions, branches, and direct effects can be observed. It can also support model-level testing if transitions are represented as a graph.

Basis path testing is grounded in **Cyclomatic Complexity**, commonly denoted as \(V(G)\) or \(M\). This metric indicates the number of structurally independent paths in a control flow graph. It helps estimate branching-logic complexity and determine the size of a basis path set according to the model.

Understanding the proper scope is essential: basis path testing helps systematically select structural paths. It does not by itself prove that every data value, every condition combination, every business state, or every defect has been tested.

## 2. Control flow graph

To determine basis paths, first represent the code's control flow.

A **Control Flow Graph (CFG)** is a graph consisting of:

- **Node:** a statement, sequential block of statements, or decision point represented in the model.
- **Edge:** a possible transition direction from one node to another.
- **Entry node:** the starting point of the program segment under analysis.
- **Exit node:** the ending point of the program segment within the model scope.
- **Decision node:** a point with two or more outgoing directions, such as an `if` condition, loop, or multi-way selection.

A node can represent a single statement or a block of statements. Node partitioning must be consistent within the same graph. A sequential block without branching can usually be grouped into one node to keep the diagram readable.

Example:

~~~text
        [Start]
           |
      [Condition]
        /     \
     True     False
       |        |
   [Action A] [Action B]
       \        /
        [End]
~~~

From the diagram, the tester can list paths from entry to exit. Each path is a sequence of nodes and edges. When there are multiple decisions, the number of paths can grow quickly because each decision adds branching possibilities.

### 2.1. Defining clear graph boundaries

Before counting nodes and edges, determine:

- Which code segment or function is being analyzed.
- Which entry points are in scope.
- Which return, throw, or termination points exist.
- Whether exception branches need to be included in the model.
- Whether callbacks or asynchronous events fall outside the synchronous flow.
- Which loops and exit conditions need to be represented.

If there are multiple return points, a synthetic Exit node can be added with all return points connected to it. This ensures the calculation formula applies consistently. If automated CFG-generation tools follow a different convention, use the tool's actual graph and calculation method.

Do not mix unrelated code segments into a single graph just to get one aggregate number. Calculate per function, method, or meaningful logical unit, then summarize when needed.

## 3. What is cyclomatic complexity?

**Cyclomatic Complexity** is the number of linearly independent paths in a control flow graph. This metric is used to describe the structural complexity of control logic and support designing a basis path set.

For a control flow graph with \(E\) edges, \(N\) nodes, and \(P\) connected components, the general formula is:

\[
V(G) = E - N + 2P
\]

In a single, connected control flow graph with one entry and one synthetic exit, \(P = 1\), therefore:

\[
V(G) = E - N + 2
\]

For a simple graph with binary decisions and standard representation, it can be quickly computed as:

\[
V(G) = D + 1
\]

Where \(D\) is the number of binary decision points in the graph. The decision-counting formula is a shortcut; the node-edge formula is the more general foundation. For multi-way switches, compound Boolean expressions, exception flows, or tool-generated CFGs, inspect how branches are represented before applying decision counting.

### 3.1. Meaning of the variables

| Symbol | Meaning |
|---|---|
| \(E\) | Total number of edges in the CFG. |
| \(N\) | Total number of nodes in the CFG. |
| \(P\) | Number of connected components of the graph. |
| \(D\) | Number of binary decision points in the simplified representation. |
| \(V(G)\) or \(M\) | Cyclomatic complexity; number of independent paths in a basis set. |

In a function modeled as a single connected CFG, \(P\) usually equals 1. If there are multiple connected components or merged graphs, explicitly determine \(P\), entry, and exit instead of assuming the shortcut formula.

### 3.2. Counting decision points

Constructs that commonly increase complexity include:

- `if` / `else if`.
- `while` and `for`.
- `do` / `while`.
- `case` branches in `switch`.
- Branching conditions in ternary operators.
- Component conditions represented as separate decisions in the CFG.

In a simple binary model, each decision point typically increases \(V(G)\) by one. However, an expression like `A && B` can be represented as one compound decision or multiple nodes due to short-circuiting. Counting depends on the CFG and tooling. Do not mechanically count operators when a tool's report relies on a different structure.

### 3.3. Complexity is not lines of code

Two functions with the same line count can have different cyclomatic complexity. A long function with mostly sequential processing may have few independent paths. A short function with many nested conditions can have many branches and be harder to test.

Conversely, low complexity does not mean simple business logic. A function with few branches may still depend on complex data, external state, timing, or multiple services.

## 4. Independent paths and basis path sets

An **independent path** is a path that introduces at least one structurally independent edge compared to the paths already chosen in the basis set. You can think of each path as a vector representing the edges it traverses; a new path must contribute independent information that cannot be formed solely as a linear combination of previously selected paths under the graph model.

A **basis set** is a set of \(V(G)\) linearly independent paths in the graph. This set forms a basis for the CFG's path space according to the model.

If \(V(G)=4\), a basis set will contain four independent paths. That does not mean the program only has four feasible paths. It means four independent paths is the number required to form a structural basis for the graph.

### 4.1. How to select a basis path set

You can proceed in order:

1. Choose a valid path from entry to exit as the initial baseline path.
2. Select the next path containing an unrepresented independent branch or edge.
3. Continue selecting additional paths to expand the independent set.
4. Stop once \(V(G)\) independent paths are obtained.
5. Check whether each path is feasible with real data and constraints.
6. If a path is infeasible, record the reason and review the CFG or path-selection approach.

In practice, finding an edge that has not yet appeared in previously selected paths is an intuitive way to build a basis set for an appropriate CFG. However, the formal criterion remains linear independence of paths, not merely counting new edges mechanically.

There is not necessarily a single unique basis set. Different sets of paths can be valid bases for the same CFG. Choose a set that is easy to set up data for, easy to observe outcomes for, and meaningful for the risks to test.

### 4.2. Basis path coverage is not exhaustive path coverage

Basis path testing executes the paths in a basis set. It does not test every possible path.

An appropriately chosen basis set usually provides a foundation to cover the CFG's edges and branches, but it does not represent all possible branch-sequence combinations. When more decisions are added, other path combinations can still remain untested. Loops can also create infinitely many paths due to varying iteration counts.

Therefore, reports must accurately state the target as basis path coverage or a bounded level of path coverage. Do not label executing a basis set as full path coverage.

## 5. End-to-end example: verifying a withdrawal transaction

Assume the illustrative business requirements are confirmed as follows:

- The requested amount must be greater than 0.
- The available balance must be greater than or equal to the requested amount.
- After deducting the amount, if the new balance is below the warning threshold, the system sends a low-balance notification.
- If the transaction is valid, the system updates the balance and returns a success result.
- If the data or balance does not meet the criteria, the system rejects and leaves the balance unchanged.

This is a learning example. Warning thresholds, rounding rules, withdrawal limits, and account statuses in a real product must be taken from approved requirements.

Pseudocode:

~~~text
function withdraw(balance, amount, warningThreshold):
    if amount <= 0:
        return INVALID_AMOUNT

    if balance < amount:
        return INSUFFICIENT_FUNDS

    newBalance = balance - amount

    if newBalance < warningThreshold:
        sendLowBalanceAlert()

    saveBalance(newBalance)
    return SUCCESS
~~~

To keep the diagram simple and provide a common exit point, assume all return statements connect to a synthetic Exit node. Saving the balance happens after checking the threshold; the alert is only sent if the low-balance condition holds.

### 5.1. Identify decision points

The code has three binary decisions:

- D1: is `amount` less than or equal to 0?
- D2: is `balance` less than `amount`?
- D3: is `newBalance` less than `warningThreshold`?

Therefore, using the shortcut formula for this simple CFG:

\[
V(G) = D + 1 = 3 + 1 = 4
\]

A basis path set requires four independent paths.

### 5.2. Build the CFG and calculate via node-edge

Number the nodes as follows:

| Node | Content |
|---|---|
| 1 | Start |
| 2 | Check `amount <= 0`? |
| 3 | Return INVALID_AMOUNT |
| 4 | Check `balance < amount`? |
| 5 | Return INSUFFICIENT_FUNDS |
| 6 | Compute and prepare to save `newBalance` |
| 7 | Check `newBalance < warningThreshold`? |
| 8 | Send low-balance notification |
| 9 | Save balance and return SUCCESS |
| 10 | Synthetic Exit |

Edges of the graph:

| Edge | From node | To node | Condition |
|---|---:|---:|---|
| e1 | 1 | 2 | Start |
| e2 | 2 | 3 | D1 = True |
| e3 | 2 | 4 | D1 = False |
| e4 | 3 | 10 | End due to invalid amount |
| e5 | 4 | 5 | D2 = True |
| e6 | 4 | 6 | D2 = False |
| e7 | 5 | 10 | End due to insufficient funds |
| e8 | 6 | 7 | New balance computed |
| e9 | 7 | 8 | D3 = True |
| e10 | 7 | 9 | D3 = False |
| e11 | 8 | 9 | Alert sent |
| e12 | 9 | 10 | Balance saved and succeeded |

Thus:

- \(N = 10\) nodes.
- \(E = 12\) edges.
- \(P = 1\) connected component.

\[
V(G) = E - N + 2P = 12 - 10 + 2 = 4
\]

The result matches counting three decision points plus one.

### 5.3. Control flow diagram

~~~text
                         [1 Start]
                             |
                             v
                    [2 amount <= 0?]
                       /          \
                    True          False
                     |              |
                     v              v
             [3 INVALID_AMOUNT] [4 balance < amount?]
                     |              /          \
                     |           True          False
                     |            |              |
                     |            v              v
                     |   [5 INSUFFICIENT] [6 newBalance = balance - amount]
                     |            |              |
                     |            |              v
                     |            |    [7 newBalance < threshold?]
                     |            |          /          \
                     |            |       True          False
                     |            |        |              |
                     |            |        v              |
                     |            | [8 send alert]        |
                     |            |        |              |
                     |            |        +-------+------+
                     |            |                |
                     |            |                v
                     |            |      [9 save + SUCCESS]
                     |            |                |
                     +------------+----------------+
                                      |
                                      v
                                  [10 Exit]
~~~

The diagram illustrates the main branches. When creating a CFG for real code, accurately show where data updates, notifications, exceptions, and return points occur. If side effects happen in a different order, the paths and expected results must also adjust.

### 5.4. Select four basis paths

A basis set can be chosen as follows:

| Path | Node sequence | Conditions | Behavior |
|---|---|---|---|
| P1 | 1 → 2 → 3 → 10 | D1 = True | Reject invalid amount. |
| P2 | 1 → 2 → 4 → 5 → 10 | D1 = False; D2 = True | Reject due to insufficient balance. |
| P3 | 1 → 2 → 4 → 6 → 7 → 8 → 9 → 10 | D1 = False; D2 = False; D3 = True | Withdraw successfully and send low-balance alert. |
| P4 | 1 → 2 → 4 → 6 → 7 → 9 → 10 | D1 = False; D2 = False; D3 = False | Withdraw successfully without sending alert. |

The four paths above are independent under the constructed CFG and their count equals \(V(G)=4\). P1 represents the amount-rejection branch; P2 represents the insufficient-balance branch; P3 traverses the alert-sending branch; P4 traverses the no-alert branch. Each path contributes a distinct decision edge that did not appear in preceding paths: e2, e5, e9, and e10.

A different basis set may be chosen as long as independence and graph coverage goals are preserved. No single fixed order of path selection is required.

## 6. Turning basis paths into test cases

A path only describes control structure. To execute it, choose data that makes each condition evaluate to the desired value, set preconditions, and specify observable results.

Assume:

- Initial balance: 500 currency units.
- Warning threshold: 250 currency units.
- The account is active and has no additional limits or fees in the example.
- Cases run on independent data, each reinitializing balance to 500.

### 6.1. Path-to-data mapping table

| Test case | Path | Balance | Amount | Warning threshold | Expected result |
|---|---|---:|---:|---:|---|
| TC-BP-01 | P1 | 500 | 0 | 250 | INVALID_AMOUNT; balance remains 500. |
| TC-BP-02 | P2 | 500 | 600 | 250 | INSUFFICIENT_FUNDS; balance remains 500. |
| TC-BP-03 | P3 | 500 | 300 | 250 | SUCCESS; new balance 200; one alert sent. |
| TC-BP-04 | P4 | 500 | 200 | 250 | SUCCESS; new balance 300; no alert sent. |

Values are chosen to trigger the exact branch. For P3, the new balance is \(500 - 300 = 200\), which is less than threshold 250. For P4, the new balance is \(500 - 200 = 300\), which is not less than the threshold.

### 6.2. Detailed specification of one test case

| Field | Content |
|---|---|
| Test case ID | TC-BP-03 |
| Objective | Verify the success path that sends a low-balance alert. |
| Basis path | P3: 1 → 2 → 4 → 6 → 7 → 8 → 9 → 10. |
| Preconditions | Active account; available balance is 500; warning threshold is 250; notification service is ready. |
| Data | Amount = 300. |
| Action | Invoke the `withdraw` operation with the prepared data. |
| Expected result | Return SUCCESS; new balance is 200; low-balance alert is generated exactly once. |
| Postconditions | Withdrawal transaction is recorded; balance is 200; no duplicate updates. |
| Evidence | Transaction ID, before/after balance, response, notification event, and correlation log. |

### 6.3. Expected results must also verify side effects

For P1 and P2, do not check only the error code. Verify that the balance was not altered and no successful withdrawal transaction was created.

For P3, verify that the balance is updated and the alert is emitted exactly once. If the notification service processes asynchronously, specify a bounded wait condition and correlation ID to inspect the event.

For P4, verify that the balance is updated without emitting an alert. This is the False branch of D3; checking only SUCCESS will not prove the no-alert branch worked properly.

## 7. Applying basis path testing in practice

The following procedure can be applied to each function or logical unit under test.

### Step 1: Select the unit and objective

Choose a function, method, or code unit with clear boundaries. Identify the requirements or business rules that unit implements.

Do not pick an overly large module at the start if it can be split into functions with distinct responsibilities. An oversized CFG is hard to read, hard to select data for, and hard to analyze paths for.

### Step 2: Draw the CFG

Identify nodes, edges, entry, exit, and decision points. Include exception branches or return points when they affect the behavior under test.

Cross-check the diagram against source code. Every edge must correspond to an explainable control transfer.

### Step 3: Calculate cyclomatic complexity

Use \(V(G)=E-N+2P\). For a single connected CFG, \(D+1\) can be used as a cross-check when decisions are represented as binary.

If the two calculations do not match, recheck:
- Are any nodes or edges missing?
- Are any return or exception points not connected to Exit?
- Is a multi-condition expression counted as one or multiple decision nodes?
- Is there a switch or multi-way construct that the shortcut formula does not reflect accurately?
- Does the CFG have multiple connected components?

Do not alter numbers just to force both calculations to agree. Establish graph-construction conventions and apply them consistently.

### Step 4: Determine the basis path set

Select an initial path, then add independent paths until you reach \(V(G)\). Record each path's node/edge sequence and corresponding conditions.

### Step 5: Check feasibility

For each path, find data that can steer guards in the required directions. Examine:
- Does the data domain permit that condition?
- Do the conditions contradict each other?
- Is the initial state valid?
- Are there cross-field constraints making the path impossible?
- Is a stub or simulated dependency event needed?

### Step 6: Select data and expected results

Use equivalence partitioning, boundary value analysis, and decision tables to choose data. Expected results must originate from requirements, including responses, state, data, and side effects.

### Step 7: Execute and record coverage

Run each test with independent data. Record the actual path taken, assertions, outcomes, and structural elements covered. If a test does not follow the expected path, inspect fixtures, normalized data, or the model's logic.

### Step 8: Supplement tests beyond the basis set

After achieving basis path coverage, evaluate risks not addressed by the basis set: boundary values, component conditions, integration errors, exceptions, large datasets, loops, state, retries, and concurrency.

### Step 9: Trace and update

Link paths to test cases, requirements, and evidence. When code changes, recompute the CFG and check whether the basis paths still represent the new logic.

## 8. Practical meaning of cyclomatic complexity

Cyclomatic complexity has several useful applications:

- **Estimating branching structure:** higher values typically indicate logic with more independent paths.
- **Supporting test planning:** helps estimate the size of a basis path set from the CFG.
- **Finding areas to review:** high-complexity functions may need splitting, clarifying conditions, or additional testing.
- **Tracking changes:** increased complexity after a change can signal new logic adding branches to examine.
- **Supporting code review:** helps reviewers ask questions about decision count, exception branches, and testability of a function.

For example, if one function has \(V(G)=2\), a basis set has two independent paths. If another function has \(V(G)=12\), there are more independent branches to inspect and design tests for. The number 12 does not mean the function definitely has bugs or needs exactly 12 test cases for all goals.

### 8.1. Complexity is a signal, not a verdict

High values can suggest:
- Many business branches inside one function.
- Deeply nested conditions.
- Hard-to-control precedence rules.
- Many paths needing different data or mocks.
- The function is taking on multiple responsibilities.

However, low complexity does not prove a function is easy to understand, easy to test, or low risk. A single-branch function can perform financial operations, process sensitive data, or call external systems with many potential failures.

Combine complexity with function size, change frequency, defect history, business criticality, dependencies, and observability.

### 8.2. Using complexity to consider refactoring

When a function has high complexity, consider:
- Extracting independent business rules into separate functions.
- Giving clear names to complex conditions.
- Using decision tables or data structures for multi-case rules.
- Reducing nesting with guard clauses when appropriate.
- Separating error handling and success handling if they have distinct responsibilities.
- Adding tests before changing structure to preserve behavior.

Refactoring can reduce a single function's complexity without necessarily reducing the total complexity across extracted functions. The goal is improving understandability, modifiability, and testability, not merely shrinking a number.

## 9. Limitations of basis paths and cyclomatic complexity

Cyclomatic complexity is useful, but it is not a comprehensive measure of software quality or test coverage. Several important limitations must be recognized.

### 9.1. Does not cover all paths

A basis set contains only \(V(G)\) independent paths. It does not test every possible branch sequence. When there are many decisions, other path combinations can still go untested.

If a defect depends on a specific sequence of three or four branches, the selected basis set may miss that sequence. Supplement with transition-pair, bounded path coverage, or risk-based paths when justified.

### 9.2. Does not prove all data values were tested

A path can be executed with a single value, yet that same path may still contain bugs at boundary values, very large values, empty data, or special formats.

For example, P4 in this lesson used `amount = 200`. That does not test amounts near 0, maximum amounts, or decimal precision. Combine with:
- Equivalence partitioning.
- Boundary value analysis.
- Decision tables.
- Combinatorial testing.
- Data and format testing.

### 9.3. Does not guarantee condition coverage or MC/DC

A path may cause an overall decision to evaluate to True or False without proving each component condition can independently affect the outcome.

For example, in `A AND B AND C`, a path making `A=False` can prevent `B` and `C` from being evaluated due to short-circuiting. CFG basis path coverage does not automatically prove MC/DC. If goals require condition or MC/DC coverage, design separate datasets and test pairs.

### 9.4. Paths on a CFG may be infeasible

A CFG may structurally contain a path for which no data can satisfy all conditions simultaneously.

Examples:
- An earlier branch requires age less than 18.
- A later branch requires age greater than or equal to 18.
- Initial state does not allow a certain event.
- Two mutually exclusive enum values are required on the same path.

Do not break data or invariants to force an infeasible path to run. Document the constraint, prove the reason, and examine:
- Is that path truly infeasible according to requirements?
- Did the CFG mismodel a condition?
- Is there a bug in the code blocking that path?
- Can another feasible basis path be chosen while maintaining independence?

If a basis set consisting solely of feasible paths cannot be formed under the current model, clearly report the limitation instead of claiming full executable basis path coverage.

### 9.5. Does not fully reflect data and business complexity

Two functions with the same \(V(G)\) can have vastly different testing difficulty. A fee-calculation function with three simple branches differs from an authorization function with three branches that depend on roles, resource owners, account statuses, and organization policies.

Cyclomatic complexity does not directly measure:
- Number of business rules.
- Number of data classes.
- Cross-field dependencies.
- Query or algorithmic complexity.
- Data sensitivity.
- Consequences when a branch handles logic incorrectly.

Use test design techniques suited to the business and data domain.

### 9.6. Does not measure concurrency, timing, or event ordering if not modeled in the CFG

A synchronous function may have low complexity yet be called concurrently by many requests. Race conditions, deadlocks, duplicate retries, late callbacks, or timeouts are usually not fully represented in a single execution's CFG.

For these behaviors, supplement with:
- Concurrency and resource-contention testing.
- Event-ordering testing.
- Timeout and retry testing.
- Idempotency testing.
- State and transition testing.
- Integration testing with dependent services.

### 9.7. Does not measure assertion quality

A test can traverse the exact path without checking results. For example, a test calls `withdraw` and only verifies no exception is thrown, while the balance is deducted incorrectly or the alert is not sent.

Coverage may rise while test quality remains low. Every path needs expected results and assertions aligned with requirements.

### 9.8. Loops generate more paths than complexity reflects

A loop typically increases complexity by its decision point, yet the number of paths by iteration count can be very large or infinite. A loop might run 0, 1, 2, or thousands of times; complexity does not enumerate each iteration count separately.

Define loop testing scope:
- 0 times.
- 1 time.
- Multiple times.
- Near the limit.
- At the limit.
- Exceeding the limit or stopping condition.
- Failures on the first, middle, or last iteration if risky.

### 9.9. Depends on CFG construction and tooling

Tools can differ in:
- How `switch`/`case` is counted.
- How short-circuiting is handled.
- Whether exception edges are included in the graph.
- How generated code is counted.
- How multiple return points are handled.
- Scope of files and functions measured.

Therefore, two tools can report different complexity numbers for the same code. When using metrics for comparison, keep the same tool, version, configuration, and scope, or explain the differences.

## 10. Handling infeasible paths

An infeasible path is a path represented in the CFG for which no valid data or state causes all conditions along that path to hold in sequence.

Infeasible paths can arise from:
- Constraints between variables.
- Conditions depending on prior state.
- Logically contradicting branches.
- Data normalized or constrained before entering the function.
- Overly abstract CFG models.
- Implementation bugs making a state unreachable.

### 10.1. How to verify an infeasible path

1. Record the path's condition sequence and branch directions.
2. Find the data required to satisfy each condition.
3. Check whether all conditions can be satisfied simultaneously.
4. Cross-check against data domains, invariants, and business rules.
5. Check whether the path could be reached via another state or event.
6. Record evidence and conclude: business-infeasible, model-infeasible, or insufficient information.

### 10.2. Do not arbitrarily drop from the denominator

If a path is marked infeasible, record:
- Path ID.
- Contradicting conditions.
- Constraints or source of confirmation.
- Person or role approving the conclusion if required by process.
- Impact on coverage targets.
- How to handle it if requirements change.

Do not exclude a path just because data is hard to create or time-consuming. Rare paths can still be valid and high-risk.

## 11. Combining basis paths with other test design techniques

Basis path testing focuses on control structure. To create business-meaningful tests, combine it with other techniques.

| Technique | Question answered | How to combine |
|---|---|---|
| Equivalence partitioning | Which data groups share the same behavior? | Select representative data to trigger each path. |
| Boundary value analysis | Where near limits can defects occur? | Add boundary values for the same path. |
| Decision tables | Which condition combinations lead to which actions? | Verify business combinations that a CFG does not fully express at the data level. |
| MC/DC | Does each condition independently affect the decision? | Add test pairs for component conditions. |
| State transition testing | How does behavior depend on state and event order? | Model paths across multiple states or callbacks. |
| Combinatorial testing | How do parameters interact? | Add pairwise or t-way testing when multiple inputs affect the same path. |
| Risk-based testing | Which paths have the highest consequences? | Prioritize financial, permission, data, and exception paths. |

There is no need to apply every technique to every function. Choose based on the rules, data, structure, and risks of the behavior.

## 12. Tracing paths to requirements and evidence

Each basis path should have a stable identifier and link to the requirement or rule it verifies. This helps the team explain why the path was selected and which test case proves the behavior.

A traceability structure can be used:

**Requirement → Business rule → CFG node/edge → Basis path → Test case → Expected result → Execution evidence → Defect**

Example:

| Component | Example |
|---|---|
| Requirement | REQ-WD-01: reject withdrawal if amount is invalid. |
| Business rule | Amount must be greater than 0. |
| CFG element | D1: `amount <= 0`; True branch. |
| Basis path | P1: 1 → 2 → 3 → 10. |
| Test case | TC-BP-01. |
| Test data | Balance = 500; Amount = 0. |
| Expected result | INVALID_AMOUNT; balance unchanged. |
| Evidence | Response, before/after balance, transaction record. |

When requirements change, check which paths and test cases are affected. For example, if policy allows amount equal to 0 in a special operation, D1 may need updating and the basis path set must be recalculated.

## 13. Common mistakes

- **Treating cyclomatic complexity as the total number of tests to write for a feature:** the metric estimates independent paths in a CFG, not all data classes, boundary values, and integration behaviors. Use it as a basis for the path set, then supplement by requirements and risk.
- **Treating basis path coverage as covering all paths:** a basis set does not contain all path combinations. Report the exact coverage criterion and add bounded paths when needed.
- **Counting decisions without drawing a CFG:** easy to miss return points, exceptions, switches, or short-circuit representation. Construct the graph and verify with the node-edge formula.
- **Selecting paths without triggering data:** a node sequence on a diagram is not an executable test. Prove every guard with concrete data.
- **Forcing infeasible paths to run:** data violating invariants can produce tests that do not represent real behavior. Verify constraints and document infeasible paths.
- **Checking only the final result:** side effects like saving balances, sending alerts, or creating records can be wrong. Verify intermediate state and invariants as well.
- **Ignoring loops:** going through a loop once does not prove important iteration counts. Add 0, 1, multiple, and boundary iterations.
- **Skipping component conditions:** executing an overall branch does not prove MC/DC. Add condition/MC/DC tests when goals require it.
- **Using complexity to judge absolute quality:** low complexity does not guarantee low risk; high complexity does not prove code is buggy. Combine with change data, defects, and business impact.
- **Comparing metrics across tools without normalization:** CFG construction and branch counting can differ. Record the tool, version, configuration, and scope.
- **Not updating paths after code changes:** new branches can make the old basis set invalid. Rebuild the CFG and recalculate complexity.

## 14. Pre-handoff checklist

Before handing off a basis path test suite, confirm:

- The code unit and analysis scope are defined.
- The CFG has clear entry, exit, nodes, and edges.
- Important return, exception, and loop branches are modeled.
- The formula \(V(G)=E-N+2P\) is applied with the correct number of connected components.
- Decision counting \(D+1\) is only used when applicable conditions hold.
- The number of basis paths equals \(V(G)\) for the defined CFG.
- Each path has a clear node/edge sequence and condition directions.
- Selected paths are independent according to the graph.
- Data feasibility for each path is verified.
- Infeasible paths have justification and are documented.
- Each path has a test case, preconditions, data, and expected result.
- Assertions verify responses, state, and side effects.
- Loops have appropriate iteration-count and limit tests.
- Condition/MC/DC or boundary data requirements are supplemented separately.
- Actual coverage is compared against planned paths.
- Every test case links to requirements and evidence.
- Limitations of complexity and basis path coverage are clearly stated.

## 15. Practical principles

Start by choosing the right function or logical unit, drawing the CFG, and identifying the nodes, edges, entry, exit, and decision points. Calculate \(V(G)\) using the node-edge formula, then select the exact number of independent paths to form a basis set. For each path, find valid data that triggers the guards and define observable expected results.

Cyclomatic complexity helps estimate structural complexity and supports selecting a basis path set. It does not fully measure business complexity, does not prove all data or combinations have been tested, and does not replace assertions or other test design techniques. When combining basis paths with equivalence partitioning, boundary value analysis, MC/DC, state testing, and risk assessment, teams can use structural reports to build justified and clearly traceable test suites.
