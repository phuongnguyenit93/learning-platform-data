# Control-Flow Graph Models and Program Paths

When testing a function, knowing only the inputs and final output is sometimes not enough to understand which processing paths the program took. Two tests can return the same result while traversing different branches; conversely, a test can execute many lines of code and still miss an important path. A **control-flow graph (CFG)** represents processing points and how the program transfers control from one point to another. From a CFG, the test designer can identify paths, find untested branches, and create data to trigger the required flows.

Within the scope of **VALIDATION_TESTING_TEST_DESIGN**, a CFG is an execution-structure modeling tool for turning source code or algorithms into traceable test paths. The designer needs to identify nodes, edges, decision points, loops, entry/exit points, and feasible paths. Each path must be associated with preconditions, input data, expected results, and execution evidence. A CFG makes the control structure visible, while business requirements remain the source for determining correct behavior.

## 1. What is a control-flow graph?

A CFG is a directed graph:

\[
G = (V, E)
\]

Where:

- \(V\) is the set of nodes representing processing points or statement blocks.
- \(E\) is the set of edges representing possible control transfers from one node to another.
- Each edge is directed from a source node to a target node.
- The graph typically has one entry node and one exit node for the scope under analysis.

A program executes by traversing from entry through a sequence of nodes along valid edges until it terminates or exits the scope. Conditions at nodes determine which edge is selected next.

### 1.1. Nodes and edges

A **node** can represent:

- A basic block consisting of sequential statements.
- A conditional expression or branching point.
- A start or end point.
- A function call site or return-receiving point if the model is detailed.
- An exception-handling start/end point according to the model's scope.

An **edge** represents a possible control transition, such as:

- Proceeding to the next statement.
- The true or false branch of an if statement.
- A case or default branch of a switch statement.
- Looping back from the end of a loop to its condition.
- Exiting a loop.
- Jumping due to break or continue.
- Transitioning to catch when an exception occurs.

Nodes and edges need stable naming so they can be linked to test cases and coverage reports.

### 1.2. Entry and exit

Entry is the starting point of the flow within the modeled scope. Exit is the ending point of that flow.

For a simple function, a single logical entry and a single logical exit can be used. In real code, there may be multiple returns, throws, or termination points. When unified analysis is needed, a synthetic exit node can be added and all termination points connected to this node.

Standardizing entry/exit helps compare paths and calculate cyclomatic complexity consistently. However, individual return or throw points must be kept distinct in the behavior description if they carry different business meanings.

### 1.3. How CFG differs from flowcharts and sequence diagrams

| Model | Focuses on | Used when |
|---|---|---|
| Flowchart | Business steps or processes at a high level | Discussing workflows with users and stakeholders |
| CFG | Statement nodes and control-transfer edges in a program | Designing structural, branch, and path tests |
| Sequence diagram | Order of messages between actors or systems | Testing interactions across multiple components |
| State machine | States and state transitions of an object | Testing lifecycle, events, and valid states |
| Data-flow model | Where data is defined, used, and propagated | Testing definitions, uses, and data flows |

These models can complement one another. A CFG shows which nodes a program can traverse; a sequence diagram shows how components exchange messages; a state machine describes business states. A CFG should not be used to replace these models when the testing objectives differ.

## 2. Basic blocks and node partitioning

A **basic block** is a contiguous sequence of statements with a single entry point and a single exit point, with no branches entering in the middle and no branches leaving except at the end of the block. Once entered, statements within the block execute sequentially.

Example:

~~~javascript
function calculateFee(total) {
  const tax = total * 0.08;
  const subtotal = total + tax;

  if (subtotal >= 1000000) {
    return 0;
  }

  return 30000;
}
~~~

It can be partitioned into blocks:

- B0: receives total, computes tax and subtotal.
- B1: checks whether subtotal is greater than or equal to 1,000,000.
- B2: returns fee 0.
- B3: returns fee 30,000.
- B4: exit.

B0 is a sequential block. B1 is a decision node. B2 and B3 are two different processing paths.

### 2.1. Why use basic blocks?

If every statement were drawn as a separate node, the CFG could become very large and hard to read. Grouping sequential statements into basic blocks helps:

- Clearly see branching points and merge points.
- Reduce the number of nodes while preserving control structure.
- Link nodes to specific code segments.
- Easily determine which test traverses which block.

When analyzing a defect in a specific statement, a block can be expanded into smaller nodes. The level of detail must match the testing objective.

### 2.2. Start and end of a basic block

A statement typically starts a new basic block when:

- It is the entry point or the target of a jump.
- It immediately follows a jump or branching statement.
- It is a merge point after multiple branches.
- It begins a distinct processing region that needs to be modeled.

A basic block ends when control can branch in multiple directions or transfer to another block. The exact identification depends on the language and intermediate representation used by the tooling.

## 3. Constructing a CFG from source code

The process of constructing a CFG should start with a small scope such as a function or method. Then expand to calls and dependencies if the goal requires testing cross-component flows.

### 3.1. Basic procedure

1. Identify the function or program segment to test.
2. Identify the entry and termination points.
3. Partition the code into basic blocks.
4. Mark the decision nodes.
5. Connect edges according to possible control transfers.
6. Label edges as true/false, case, default, loop-back, or exception if applicable.
7. Verify that every outgoing path from each node is modeled.
8. Cross-check the CFG against the source code and relevant requirements.

Do not guess an edge just because it seems plausible. Edges must originate from code structure or verified behavior.

### 3.2. If/else example

Code:

~~~javascript
function getAccess(user) {
  if (user.isActive) {
    return "ALLOW";
  } else {
    return "DENY";
  }
}
~~~

CFG:

~~~mermaid
flowchart TD
    E([Entry]) --> B0["B0: Receive user"]
    B0 --> D1{"D1: user.isActive?"}
    D1 -->|True| B1["B1: return ALLOW"]
    D1 -->|False| B2["B2: return DENY"]
    B1 --> X([Exit])
    B2 --> X
~~~

Nodes and edges:

| ID | Type | Meaning |
|---|---|---|
| E | Entry | Function start |
| B0 | Basic block | Receive user |
| D1 | Decision | Check isActive |
| B1 | Basic block | Return ALLOW |
| B2 | Basic block | Return DENY |
| X | Exit | Function end |
| D1 → B1 | Edge True | Condition is true |
| D1 → B2 | Edge False | Condition is false |

The two paths from entry to exit are:

- E → B0 → D1 → B1 → X.
- E → B0 → D1 → B2 → X.

Tests must create an active user and an inactive user, then verify the results. Testing only one case will miss one of the two paths.

### 3.3. Merge points

In some functions, branches do not return immediately but continue together at a merge point.

~~~javascript
function getLabel(isPremium) {
  let label;

  if (isPremium) {
    label = "PREMIUM";
  } else {
    label = "STANDARD";
  }

  return label;
}
~~~

CFG:

~~~mermaid
flowchart TD
    E([Entry]) --> D{"isPremium?"}
    D -->|True| T["Assign PREMIUM"]
    D -->|False| F["Assign STANDARD"]
    T --> M["Merge point"]
    F --> M
    M --> R["return label"]
    R --> X([Exit])
~~~

The merge point receives control from both branches. Tests must verify the value assigned in each branch and the value returned after merging.

## 4. Modeling multiple conditions and branches

A decision node can contain multiple component conditions. A CFG shows the overall direction, while condition coverage or MC/DC is used to examine component conditions more deeply.

### 4.1. AND expressions

~~~javascript
function canSubmit(user, form) {
  if (user.isActive && form.isComplete) {
    return "SUBMITTED";
  }
  return "REJECTED";
}
~~~

When modeling the overall decision, node D has two edges:

- True when both conditions are true.
- False when at least one condition is false.

A CFG may have a single decision node for the entire expression. To design tests for C/DC or MC/DC, `user.isActive` and `form.isComplete` must be analyzed separately.

### 4.2. How short-circuit evaluation affects execution paths

With the AND operator, if the first condition is false, the second condition may not be evaluated. With OR, if the first condition is true, the second condition may not be evaluated.

This matters when the subsequent condition invokes a function, accesses data, or has side effects. Tests must distinguish between a condition evaluating to false and a condition not being evaluated. A CFG at the overall decision level may not show enough of that detail; expand the model if evaluating individual conditions needs to be tested.

### 4.3. Nested decisions

~~~javascript
function approve(user, request) {
  if (user.isActive) {
    if (user.role === "MANAGER") {
      if (request.amount <= user.limit) {
        return "APPROVED";
      }
    }
  }
  return "REJECTED";
}
~~~

There are three decision nodes: D1, D2, and D3. To reach D3, a test must satisfy D1 and D2. A test with a valid `request.amount` but `user.isActive` false will not reach D3.

Path table:

| Test path | D1 | D2 | D3 | Result |
|---|---|---|---|---|
| P1 | False | Not reached | Not reached | REJECTED |
| P2 | True | False | Not reached | REJECTED |
| P3 | True | True | True | APPROVED |
| P4 | True | True | False | REJECTED |

"Not reached" values indicate decisions that were not evaluated along that path, not false outcomes.

## 5. Loops in a CFG

Loops create an edge back to a node that has already been visited. Because a loop can iterate many times, the number of paths can grow very quickly or become infinite.

### 5.1. While loops

~~~javascript
function sumPositive(values) {
  let total = 0;
  let index = 0;

  while (index < values.length) {
    if (values[index] > 0) {
      total += values[index];
    }
    index += 1;
  }

  return total;
}
~~~

High-level CFG:

~~~mermaid
flowchart TD
    E([Entry]) --> I["Initialize total and index"]
    I --> W{"index < length?"}
    W -->|False| R["return total"]
    W -->|True| P{"values[index] > 0?"}
    P -->|True| A["Add value to total"]
    P -->|False| S["Skip element"]
    A --> N["Increment index"]
    S --> N
    N --> W
    R --> X([Exit])
~~~

Key edges:

- W true: enter loop body.
- W false: exit loop.
- P true: add element.
- P false: skip element.
- N → W: return to loop condition.

### 5.2. Iteration counts and required tests

For loops, choose representative iteration counts based on requirements and risk:

- 0 times: empty list or initial condition false.
- 1 time: only one element.
- Multiple times: verify the loop-back path.
- At the limit: if the loop has a maximum iteration count.
- Exceeding the limit: if the system must reject or stop safely.

For the `sumPositive` example, tests should include:

| Test ID | Input | Path to test | Expected result |
|---|---|---|---|
| TC-LOOP-01 | [] | While condition immediately false | 0 |
| TC-LOOP-02 | [5] | Enter loop, positive branch true, exit | 5 |
| TC-LOOP-03 | [-2] | Enter loop, positive branch false, exit | 0 |
| TC-LOOP-04 | [5, -2, 3] | Iterate multiple times, both true and false branches | 8 |

These tests check the important nodes and edges. They do not cover every possible iteration count.

### 5.3. Nested loops

With two nested loops, the number of iteration-count combinations can be very large. For example, if the outer loop runs N times and the inner loop runs M times, total executions of the inner body can be N × M.

Do not attempt to test every iteration count if the domain is unbounded. Select 0, 1, multiple, near-limit cases, and risky combinations. If a defect depends on interaction between the outer and inner loops, create a dedicated test for that condition.

### 5.4. Break and continue

- `break` creates an edge leaving the loop before the loop condition becomes false.
- `continue` skips the remainder of the current loop body and returns to the check or next step according to language semantics.
- `return` exits the function, potentially bypassing subsequent nodes.
- `throw` transfers to exception handling or terminates the current flow.

The CFG must represent these edges. Tests need to verify whether elements after break/continue are handled properly and whether the final state is accurate.

## 6. Switch, case, and default in a CFG

A switch statement can produce multiple outgoing edges from a single decision node or be represented as a sequence of consecutive check nodes, depending on how tooling builds the CFG.

~~~javascript
function routePayment(method) {
  switch (method) {
    case "CARD":
      return "CARD_GATEWAY";
    case "BANK_TRANSFER":
      return "BANK_INSTRUCTIONS";
    case "CASH":
      return "CASH_ON_DELIVERY";
    default:
      return "UNSUPPORTED";
  }
}
~~~

High-level CFG:

~~~mermaid
flowchart TD
    E([Entry]) --> D{"Payment method"}
    D -->|CARD| C["CARD_GATEWAY"]
    D -->|BANK_TRANSFER| B["BANK_INSTRUCTIONS"]
    D -->|CASH| H["CASH_ON_DELIVERY"]
    D -->|Other| O["UNSUPPORTED"]
    C --> X([Exit])
    B --> X
    H --> X
    O --> X
~~~

Each case and default must be considered if in scope. Null values, empty strings, or wrong data types might be rejected by validation before reaching the switch; place the test at the right layer if you intend to test default.

If multiple cases share a block or use fall-through, the CFG and tests must accurately reflect language semantics. Do not infer branch count solely from the number of case lines.

## 7. Exceptions and abnormal exit paths

Control flow does not follow only the success path. Exceptions, timeouts, dependency failures, and `finally` blocks can create distinct paths.

Example:

~~~javascript
async function loadOrder(id) {
  try {
    return await orderRepository.findById(id);
  } catch (error) {
    if (error.code === "NOT_FOUND") {
      return null;
    }
    throw error;
  }
}
~~~

Possible flows include:

1. Repository returns the order: return data.
2. Repository throws NOT_FOUND: catch and return null.
3. Repository throws another error: catch and rethrow.

The CFG must show paths from the repository call to either the success result or the catch region. With async/await, the await point can receive either a result or an error; tests must simulate both.

### 7.1. finally and cleanup

If a `finally` block exists, it may execute after success, return, or exception depending on language semantics. Verify:

- Whether cleanup runs when the operation succeeds.
- Whether cleanup runs when a dependency fails.
- Whether resources are released on an early return.
- Whether the original exception is masked by an error inside `finally`.
- Whether side effects are executed twice.

### 7.2. Fault injection at the right point

To test an exception edge, an error must be induced at the corresponding dependency or statement. Sending invalid input that gets rejected by validation before calling the dependency will not traverse the catch branch.

Specify the fault injection point, error type, error timing, and evidence confirming the exception path was executed.

## 8. Paths through a CFG

A **path** is a sequence of nodes that a program can traverse along CFG edges.

It can be represented as:

\[
P = (v_0, v_1, \ldots, v_k)
\]

Where:

- \(v_0\) is the starting node of the path.
- Each consecutive pair \((v_i, v_{i+1})\) must have an edge in E.
- The path may end at exit or at a stopping point defined within the scope.

The if/else CFG example above has two paths from entry to exit. Each path corresponds to one outcome of the decision.

### 8.1. Feasible paths and infeasible paths

A **feasible path** is a path that can be executed with at least one valid set of data and state.

An **infeasible path** is a path that cannot occur because its conditions contradict each other or no data satisfies them.

Example:

~~~javascript
if (amount > 100) {
  if (amount < 50) {
    reject();
  }
}
~~~

The path entering both true branches requires `amount > 100` and `amount < 50` simultaneously. No value of `amount` satisfies both, so this path is infeasible.

Do not try to force tests for infeasible paths. Record the contradicting conditions and exclusion rationale. If a path is believed to be infeasible without evidence, review the model or requirements.

### 8.2. Path predicate

Each path can be described by a composite conditional expression called a **path predicate**. A path predicate is the logical AND of conditions along the path, with each branch replaced by its corresponding condition.

Example of a path taking the true branch of A and the false branch of B:

\[
P_{\text{predicate}} = A \land \neg B
\]

If the path predicate has a solution in the valid data domain, the path may be feasible. If there is no solution, the path is infeasible under the modeled constraints.

Path predicates turn a CFG into an input-data selection problem.

### 8.3. Paths may repeat nodes

When a CFG contains loops, a path can traverse the same node multiple times. Example:

\[
E \rightarrow W \rightarrow B \rightarrow W \rightarrow B \rightarrow W \rightarrow X
\]

This path describes a loop running twice. Because iteration counts may be unbounded, the number of paths can be infinite. Therefore, path coverage requires bounds or alternative criteria when loops exist.

## 9. Coverage criteria on a CFG

A CFG supports multiple structural criteria. Each criterion requires a different level of coverage.

| Criterion | Requirement | Key question |
|---|---|---|
| Node coverage | Each node is traversed at least once | Has every block executed? |
| Edge coverage | Each edge is traversed at least once | Has every transition executed? |
| Edge-pair coverage | Every feasible consecutive pair of edges is traversed | Has every two-step transition pair been tested? |
| Path coverage | Every path in scope is tested | Has every path executed? |
| Basis path coverage | A set of independent basis paths is tested | Does an independent path set cover the structure? |
| Prime path coverage | Every feasible prime path is tested | Have maximal simple node sequences been tested? |

### 9.1. Node coverage

Node coverage is achieved when every node in scope is executed at least once.

A test might traverse a true-branch node without traversing the false branch, so node coverage can still leave gaps. Conversely, when a branch has its own node, traversing both the true and false nodes often covers the corresponding nodes as well.

Node coverage is useful for detecting unexecuted blocks, but it does not guarantee every edge has been executed.

### 9.2. Edge coverage

Edge coverage requires each feasible edge to be executed at least once. On a normalized CFG, edge coverage often corresponds closely to branch coverage: each outgoing direction from a decision node is traversed.

However, how tools count branches and edges can differ, especially with exceptions, switch statements, short-circuiting, and generated code. Specify the CFG and measurement method clearly.

### 9.3. Edge-pair coverage

Edge-pair coverage requires every feasible consecutive pair of edges to appear in at least one test path. This criterion detects defects that only occur when two transitions happen in sequence.

For example, a system has edges:

- A → B.
- B → C.
- B → D.

Covering individual edges does not automatically ensure every consecutive pair at merge/junction points appeared in tests. Edge-pair coverage requires testing the relevant two-edge sequences.

### 9.4. Path coverage

Path coverage is stronger than node or edge coverage because it considers complete sequences of nodes and edges. For programs without loops and with a finite number of paths, the required path set can be determined.

With loops, the number of paths can be infinite. In that case, bound iteration counts, use basis paths, prime paths, or another criterion matching the goal.

## 10. Basis path testing and cyclomatic complexity

**Basis path testing** selects a set of independent paths to cover new control edges. The minimum number of independent paths is usually determined by cyclomatic complexity.

### 10.1. Cyclomatic complexity

For a graph with \(E\) edges, \(N\) nodes, and \(P\) connected components, the general formula is:

\[
M = E - N + 2P
\]

For a CFG with a single connected component:

\[
M = E - N + 2
\]

In a program with standard control structures, it can be approximated by the number of binary decision points plus 1. With multi-way switches, exceptions, and special constructs, count according to the actual CFG.

Cyclomatic complexity measures the number of linearly independent paths in the graph, not the total number of actual paths. It is useful for estimating testing complexity and determining the number of basis paths.

### 10.2. Complexity calculation example

A simple if/else CFG has:

- N = 6 nodes.
- E = 6 edges.
- P = 1 connected component.

Therefore:

\[
M = 6 - 6 + 2 = 2
\]

There are two basis paths:

- Path 1 goes through the true branch.
- Path 2 goes through the false branch.

With a single binary decision, the result matches the two independent paths.

### 10.3. Basis paths are not all paths

Basis path testing selects enough independent paths to form a basis for control flows in the CFG. It does not require running every combination or every iteration count.

If a loop can run 0, 1, 2, 3, or more times, basis paths do not automatically test every iteration count. Supplement with loop testing based on limits, boundary values, and risk.

### 10.4. Using cyclomatic complexity for planning

As complexity increases:

- The number of independent paths to examine increases.
- Selecting data to trigger paths becomes harder.
- The likelihood of infeasible paths or dependent conditions increases.
- Scope should be split by function or module for analysis.
- Design review or refactoring may be needed if the structure is overly complex.

Do not use cyclomatic complexity as a direct measure of quality or defect count. It is a structural indicator that helps with test planning and code review.

## 11. Prime paths and limits of path coverage

A **prime path** is a simple path that is not a proper subpath of any longer simple path. A simple path does not repeat nodes, except when the first and last nodes are identical to form a cycle.

Prime path coverage requires each feasible prime path to be executed in at least one test path. It is often used as a criterion stronger than edge-pair coverage while potentially less demanding than all-path coverage in certain structures.

### 11.1. Why prime paths are useful

Prime paths focus on maximal simple node sequences, helping cover important control segments without enumerating every path with arbitrary repetitions.

They can detect defects related to:

- Consecutive branch sequences.
- Loop cycles.
- Paths traversing multiple decision nodes.
- Control segments that individual node/edge coverage does not adequately represent.

### 11.2. Prime paths still require feasibility analysis

A prime path on a graph can be infeasible when branch conditions contradict each other. Determine the path predicate and data domain to evaluate feasibility. Do not attempt to execute every formal path if no triggering data exists.

### 11.3. Choosing an appropriate criterion

Not every project needs prime path coverage. Choose based on:

- Criticality of the logic.
- CFG complexity.
- Likelihood of defects caused by branch sequences.
- Cost of data creation and execution.
- Standards or contractual requirements.
- Coverage already achieved at node, edge, and branch levels.

## 12. Path explosion and how to control it

When there are many decisions and loops, the number of paths grows rapidly. This is the **path explosion** problem.

If there are \(n\) independent binary decisions, the maximum number of outcome combinations can be:

\[
2^n
\]

If there are unbounded loops, the number of paths can even be infinite.

### 12.1. Causes of path explosion

- Many nested or sequential decisions.
- Many independent conditions.
- Loops with many iteration counts.
- Many exception and retry branches.
- Many configurations or feature flags.
- Dependencies with multiple outcomes.
- Many input data states.

### 12.2. Strategies to reduce the path space

- Partition the CFG by function, module, or business goal.
- Use equivalence partitioning to select representative data.
- Use BVA for thresholds and iteration counts.
- Use basis paths or edge-pairs when all-paths is infeasible.
- Use pairwise/t-way testing for appropriate configuration parameters.
- Prioritize paths by risk and defect history.
- Exclude infeasible paths with evidence.
- Separate core-logic paths from dependency-failure paths when appropriate.

Reducing the number of paths must have clear criteria. Do not drop branches merely because data is hard to create or test runtime increases.

### 12.3. Setting justified loop bounds

For loops, you can choose:

- 0 iterations.
- 1 iteration.
- 2 or more iterations to verify the back edge.
- Near-limit iteration count.
- Exact limit.
- Exceeding limit.

If loop count depends on input data, select representative counts according to rules and risk. If performance limits apply, add load or performance tests in the appropriate scope.

## 13. Path predicates and test data selection

The CFG shows which path needs to execute; the path predicate helps determine what data is needed to follow that path.

### 13.1. From edges to conditions

Each outgoing edge from a decision node typically has a condition:

- True edge: condition D.
- False edge: negation of D.
- Case: corresponding value or set of values.
- Loop-back: continuation condition.
- Exit: stopping or termination condition.

The path predicate is the conjunction of conditions along the entire path.

### 13.2. Data selection example

~~~javascript
function shippingFee(customer, order) {
  if (!customer.isActive) {
    return "BLOCKED";
  }

  if (order.total >= 1000000) {
    return "FREE";
  }

  if (order.region === "INNER_CITY") {
    return "FEE_30000";
  }

  return "FEE_50000";
}
~~~

Path P1 to BLOCKED:

\[
\neg customer.isActive
\]

Path P2 to FREE:

\[
customer.isActive \land order.total \geq 1000000
\]

Path P3 to FEE_30000:

\[
customer.isActive \land order.total < 1000000
\land order.region = INNER\_CITY
\]

Path P4 to FEE_50000:

\[
customer.isActive \land order.total < 1000000
\land order.region \ne INNER\_CITY
\]

These predicates can be converted into test data:

| Path ID | isActive | total | region | Expected result |
|---|---|---:|---|---|
| P1 | false | 1,200,000 | INNER_CITY | BLOCKED |
| P2 | true | 1,200,000 | INNER_CITY | FREE |
| P3 | true | 800,000 | INNER_CITY | FEE_30000 |
| P4 | true | 800,000 | OUTER_CITY | FEE_50000 |

This is an example of four paths from entry to exit. To verify the exact threshold, add BVA with 999,999, 1,000,000, and 1,000,001.

### 13.3. Constraint solvers and symbolic execution

For complex logic, symbolic execution or constraint solvers can be used to find data satisfying a path predicate. These tools represent inputs as symbolic variables and generate constraints for each branch.

General workflow:

1. Select the path to test.
2. Collect conditions along the path.
3. Combine them into a path predicate.
4. Add data-domain constraints and preconditions.
5. Solve the system of conditions to find data.
6. Run the test with the generated data.
7. Verify the actual path taken and the expected result.

Tools may not solve every constraint, especially with complex loops, external system calls, time, or nondeterministic state. In such cases, design data manually or mock dependencies.

## 14. Path coverage and other criteria

Coverage criteria are often combined because each criterion inspects a different structural aspect.

| Criterion | Covered unit | Main limitation |
|---|---|---|
| Statement coverage | Statement | Does not guarantee branches |
| Node coverage | Node/basic block | Does not guarantee edges |
| Branch coverage | Decision outcome direction | Does not guarantee every path sequence |
| Edge coverage | Control-transfer edge | Does not guarantee every edge pair or path |
| Edge-pair coverage | Two consecutive edges | Does not cover longer sequences |
| Basis path coverage | Independent paths | Does not cover all paths or iteration counts |
| Prime path coverage | Maximal simple paths | Still requires handling feasibility and loops |
| All-path coverage | Every path in scope | Infeasible if unbounded loops exist |

### 14.1. Branch coverage and edge coverage

In a simple CFG, each true/false branch is represented by an outgoing edge from a decision. Therefore, branch coverage and edge coverage can be structurally equivalent.

In practice, tools may handle exception edges, switches, short-circuiting, or virtual edges differently. Rely on the tool's definition rather than assuming both percentages are always identical.

### 14.2. Node coverage does not imply edge coverage

It is possible to traverse all nodes without traversing all edges. For example, two target nodes may both be executed across different tests, while a specific edge between two nodes was never taken due to conditions or other paths.

### 14.3. Edge coverage does not imply path coverage

Every individual edge may have been traversed, yet edges may never have appeared in the exact combined sequence. A defect that depends on two or more consecutive transitions can be missed if only edge coverage is measured.

## 15. Designing test cases from a CFG

Each test case should be designed to trigger a path or a targeted group of paths with a clear objective. One test per node is unnecessary; select tests so that both coverage criteria and business requirements are satisfied.

### 15.1. Design procedure

**Step 1: Define scope**

Select the function, method, or module. Record the code version and business objective.

**Step 2: Build the CFG**

Partition basic blocks, mark decisions, loops, exceptions, and termination points. Assign Node IDs and Edge IDs.

**Step 3: List paths to test**

Choose node, edge, edge-pair, basis path, or prime path criteria. For loops, define iteration bounds or separate loop criteria.

**Step 4: Evaluate feasibility**

Form path predicates and examine data domains and constraints. Record infeasible paths with evidence.

**Step 5: Create triggering data**

Select inputs, state, configuration, and dependencies so the program follows the exact path.

**Step 6: Write expected results**

Record return values, data state, side effects, exceptions, and invariants to preserve.

**Step 7: Execute and collect evidence**

Run tests and use coverage reports or traces to confirm the actual path. Do not infer the executed path solely from the test name.

**Step 8: Analyze gaps**

Identify uncovered nodes/edges/paths. Add tests by risk or document exclusions.

**Step 9: Traceability**

Link Requirement ID, Rule ID, Node ID, Edge ID, Path ID, and Test Case ID.

### 15.2. Test case template

| Field | Content |
|---|---|
| Test Case ID | Unique identifier |
| Requirement / Rule ID | Source requirement or rule |
| CFG Scope ID | Modeled function or module |
| Node IDs | Expected nodes to traverse |
| Edge IDs | Expected edges to traverse |
| Path ID | Path identifier |
| Preconditions | State, permissions, and dependencies |
| Input data | Concrete data |
| Action | Action performed |
| Expected result | Business outcome |
| Expected side effects | Data, events, logs, or side effects |
| Actual path evidence | Trace or coverage report |
| Cleanup | Restore data and resources |

### 15.3. Do not merge paths with different expected results

A single test can cover multiple edges, but if multiple paths lead to different business outcomes, keep separate assertions. For example, two rejection paths might both return HTTP 403 yet differ in reason, audit event, or processing state. Tests must verify those differences if specified by requirements.

## 16. End-to-end example: processing a refund request

Assume the illustrative rules:

- Customer account must be active.
- Order must be in DELIVERED status.
- Refund requests within 7 days are auto-reviewed.
- Requests after 7 days go to manual review.
- Undelivered orders are rejected.

Illustrative code:

~~~javascript
function refundRoute(customer, order, request) {
  if (!customer.isActive) {
    return "CUSTOMER_BLOCKED";
  }

  if (order.status !== "DELIVERED") {
    return "REJECTED";
  }

  if (request.daysSinceDelivery <= 7) {
    return "AUTO_REVIEW";
  }

  return "MANUAL_REVIEW";
}
~~~

### 16.1. CFG

~~~mermaid
flowchart TD
    E([Entry]) --> A{"Customer active?"}
    A -->|False| B["CUSTOMER_BLOCKED"]
    A -->|True| C{"Order DELIVERED?"}
    C -->|False| D["REJECTED"]
    C -->|True| F{"Days <= 7?"}
    F -->|True| G["AUTO_REVIEW"]
    F -->|False| H["MANUAL_REVIEW"]
    B --> X([Exit])
    D --> X
    G --> X
    H --> X
~~~

### 16.2. Path predicates

| Path ID | Path condition |
|---|---|
| P1 | customer.isActive = false |
| P2 | customer.isActive = true AND order.status ≠ DELIVERED |
| P3 | customer.isActive = true AND order.status = DELIVERED AND daysSinceDelivery ≤ 7 |
| P4 | customer.isActive = true AND order.status = DELIVERED AND daysSinceDelivery > 7 |

### 16.3. Representative test cases

| Test ID | Customer active | Order status | Days | Path | Expected result |
|---|---|---|---:|---|---|
| TC-REF-01 | false | DELIVERED | 3 | P1 | CUSTOMER_BLOCKED |
| TC-REF-02 | true | PROCESSING | 3 | P2 | REJECTED |
| TC-REF-03 | true | DELIVERED | 5 | P3 | AUTO_REVIEW |
| TC-REF-04 | true | DELIVERED | 10 | P4 | MANUAL_REVIEW |

### 16.4. Adding boundary values

For the 7-day threshold, check:

- 6 days: within the deadline.
- 7 days: at the boundary and still within the deadline per the illustrative rule.
- 8 days: past the deadline.

If time is calculated via timestamps rather than integer days, determine timezone, start reference time, and inclusive/exclusive rules at the expiration boundary.

### 16.5. Verifying side effects

- P1: no refund request is created and no payment provider call is made.
- P2: no automatic refund is triggered; order status remains unchanged.
- P3: request is created exactly once and routed to the auto-review flow.
- P4: manual-review request is created, with no automatic refund.
- All paths: `customerId`, `orderId`, and `requestId` are linked accurately; audit log reflects the exact outcome.

These assertions verify business behavior. The CFG only proves the test traversed the expected control structure.

## 17. Common mistakes when using CFGs

| Mistake | Consequence | Remedy |
|---|---|---|
| Drawing CFG from high-level requirements instead of code structure | Missing actual edges | Cross-check against source code or intermediate representation |
| Making every line a node | Oversized graph, hard to review | Group sequential basic blocks |
| Ignoring early returns or throws | Missing exit paths | Model all termination points |
| Ignoring catch/finally | Missing error and cleanup flows | Add exception edges and fault-injection tests |
| Checking nodes only | Can miss transitions | Choose edge or path coverage per objective |
| Treating edge coverage as path coverage | Misses edge sequences | Use edge-pair, basis, or prime paths |
| Trying to run every path with loops | Infinite number of tests | Bound iteration counts and select paths by risk |
| Ignoring path predicates | Creating data that fails to trigger the path | Solve conditions and verify feasibility |
| Excluding infeasible paths without evidence | Hides modeling gaps | Record contradicting conditions and rationale |
| Treating cyclomatic complexity as defect count | Misinterpreting the metric | Use as a testing-complexity indicator |
| Verifying coverage only without verifying outcomes | Branches run while behavior remains wrong | Write independent expected results |
| Not tracing paths to tests | Hard to assess change impact | Assign IDs to nodes, edges, paths, and tests |

## 18. CFG and path documentation template

The following template can be used in test design documentation:

| Field | Content |
|---|---|
| CFG ID | Graph identifier |
| Scope | Function, method, or module |
| Source version | Analyzed commit/build |
| Entry / Exit | Start and end nodes |
| Node list | Node ID, type, and description |
| Edge list | Edge ID, source, target, and condition |
| Decision list | Decision ID and expression |
| Loop list | Condition, back edge, and iteration bound |
| Exception paths | Throw, catch, and finally points |
| Coverage criterion | Node, edge, edge-pair, basis, prime, or path |
| Path list | Path ID and node/edge sequence |
| Feasibility | Feasible, infeasible, or undetermined |
| Path predicate | Input condition to trigger the path |
| Test Case IDs | Tests executing the path |
| Expected results | Outcomes and side effects |
| Evidence | Coverage report, trace, or logs |
| Exclusions | Excluded paths/nodes/edges and rationale |

Documentation example:

~~~text
CFG: REFUND-ROUTE
Scope: refundRoute()
Entry: E
Exit: X

Decisions:
  D1: customer.isActive
  D2: order.status == DELIVERED
  D3: request.daysSinceDelivery <= 7

Paths:
  P1: E -> D1 -> CUSTOMER_BLOCKED -> X
  P2: E -> D1 -> D2 -> REJECTED -> X
  P3: E -> D1 -> D2 -> D3 -> AUTO_REVIEW -> X
  P4: E -> D1 -> D2 -> D3 -> MANUAL_REVIEW -> X

Tests:
  P1 -> TC-REF-01
  P2 -> TC-REF-02
  P3 -> TC-REF-03
  P4 -> TC-REF-04
~~~

This example only illustrates record structure. Projects must derive CFGs, test paths, and evidence from the exact code version tested.

## 19. Review checklist before finalizing test paths

**CFG model**
- Is the function or module scope clear?
- Are entry, exit, and early termination points represented?
- Are basic blocks partitioned sensibly?
- Are decision nodes and true/false edges recorded?
- Have loop-back, break, continue, return, and exception edges been considered?

**Paths and feasibility**
- Do paths form valid node/edge sequences?
- Are path predicates determined?
- Does triggering data exist within the valid domain?
- Do infeasible paths have evidence and exclusion rationale?
- Do loops have appropriate iteration-count criteria?

**Coverage and expected results**
- Is the node, edge, edge-pair, basis, prime, or path criterion clearly chosen?
- Is coverage computed over the right scope and code version?
- Do tests verify business outcomes and side effects?
- Do boundary values and error branches have separate tests when needed?
- Are executed-but-failed paths distinguished from unexecuted paths?

**Traceability**
- Are CFG ID, Node ID, Edge ID, and Path ID stable?
- Does every important path have a corresponding Test Case ID?
- Are Requirement IDs and Rule IDs linked to tests?
- Are coverage reports, traces, and reproducible data saved?
- Do exclusions have a rationale and risk-acceptance owner?

## 20. Conclusion

A control-flow graph represents a program's control structure using nodes and edges. From a CFG, designers can identify basic blocks, decision points, loops, error branches, feasible paths, and infeasible paths. Path predicates turn a path into concrete data conditions for creating tests.

Node coverage, edge coverage, edge-pair coverage, basis path, prime path, and all-path coverage carry different levels of rigor. Loops and the number of decisions can cause paths to grow rapidly, so criteria must be chosen according to scope, risk, and execution feasibility. A CFG does not replace expected results or business requirements: each test must still verify state, data, and side effects. When nodes, edges, paths, and test cases have stable IDs and traceability, the team can clearly explain which flows have been tested, which are still missing, and why certain paths were excluded from scope.
