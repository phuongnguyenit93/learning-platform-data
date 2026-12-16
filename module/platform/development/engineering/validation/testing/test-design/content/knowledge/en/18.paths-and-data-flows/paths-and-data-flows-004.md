# Infeasible Paths and Unbounded Path Counts

## Objectives and Scope

When testing a processing flow, teams often describe the system using a graph of steps, decision branches, states, and data flows. A path is a sequence of steps or transitions from a starting point to an ending point. For simple programs without loops, the number of paths can be finite and easy to enumerate. In real systems, however, branching conditions, loops, retries, recursion, asynchronous events, and data combinations can make the number of paths grow very rapidly—or even without finite bound.

Not every path visible on a diagram can occur when running the system. A path may be infeasible because conditions along it contradict each other, a state is unreachable, data cannot simultaneously satisfy all constraints, or an event cannot occur in the given context. Conversely, an untested path is not synonymous with an infeasible path. Distinguishing these two cases properly is critical: excluding infeasible paths with evidence helps focus resources; excluding a path merely because it is hard to test can hide risk.

Within the scope of **VALIDATION_TESTING_TEST_DESIGN**, this lesson focuses on identifying infeasible paths, analyzing why path counts become unbounded, controlling loops, and choosing an appropriate coverage strategy. Testers must turn each retained path into a test case with input conditions, data, expected results, and traceability links. When a path cannot be proven infeasible, record its status as unknown rather than removing it from scope unilaterally.

After this lesson, learners can:

- Describe paths in control graphs, state models, and data flows.
- Distinguish feasible, infeasible, unknown, and not-executed paths.
- Construct path conditions from branches and guards.
- Detect contradicting conditions, unreachable states, and mutually unsatisfiable data constraints.
- Analyze why loops, retries, recursion, and concurrent events make path counts unbounded.
- Distinguish simple paths from execution sequences that allow repeated states or edges.
- Select loop bounds and path-length bounds based on requirements and risk.
- Apply bounded path coverage, basis paths, transition coverage, and combination-reduction strategies.
- Use static analysis, symbolic execution, SAT/SMT, or model checking within appropriate scope.
- Document evidence for decisions to exclude infeasible paths.
- Design test cases from feasible paths and clearly report remaining uncovered scope.

## 1. Paths in testing models

A path is an ordered sequence of nodes and edges in a model. A node can represent a processing step, state, or decision point; an edge represents control flow, a state transition, or a data relationship.

Example of a login workflow:

~~~text
Start
  -> Receive login credentials
  -> Validate data
  -> [Data valid?]
       Yes -> Check authentication credentials
                -> [Credentials correct?]
                     Yes -> Create session -> Success
                     No -> Increment failure counter -> Failure
       No -> Return data error -> End
~~~

Several distinct paths:

- Invalid data → return data error.
- Valid data and correct credentials → create session → success.
- Valid data but incorrect credentials → increment failure counter → failure.

Paths are described according to the testing goal. You may care about paths from input to response, from initial state to final state, or a sequence of operations and events across multiple components.

### 1.1. Nodes, edges, and conditions

For each node and edge, know:

- Which operation, state, or decision does the node represent?
- Under what condition is the edge traversed?
- Is any data read or modified?
- Does the edge produce side effects?
- Are there time limits or access permissions?
- What are the path's start and end points?

A diagram with arrows alone and no recorded conditions may be insufficient to assess feasibility. Especially for `if/else` branches, state machine guards, or data filtering conditions, record the expression and the data it uses.

### 1.2. Simple paths vs. paths with repetitions

In graph theory, a simple path generally does not repeat nodes. In software testing, an execution sequence can traverse the same node or edge multiple times—for instance, retrying a payment three times or reading each item of a list.

Therefore, when discussing path coverage, clearly state whether you are measuring:

- Simple paths without repeated nodes.
- Execution paths allowing repeated nodes/edges.
- Paths from a start point to an end point.
- Paths within a bounded length or bounded loop-iteration count.

Without stating the definition, two reports might use the same label "path coverage" while having different denominators.

### 1.3. Complete paths vs. partial paths

A complete path runs from a defined start point to a defined end point. A partial path may cover only a segment, such as from a waiting state to a failed state.

In testing, partial paths remain useful when:

- An external service cannot be controlled end-to-end.
- An initial state is set up directly.
- The goal is testing a specific transition.
- A full path is too long or depends on many systems.

Test cases must explicitly record the start and end points of the tested scope so a path segment is not reported as covering the entire flow.

## 2. Classifying paths

Before selecting paths to test, classify them by likelihood of occurrence and execution status.

### 2.1. Feasible paths

A feasible path has at least one valid combination of inputs, initial state, and environment conditions that causes the system to traverse the entire sequence.

Example:

- Initial balance is 1,000,000 VND.
- User requests to withdraw 200,000 VND.
- Account is active.
- Transaction is authenticated.
- System debits and returns success.

If all conditions can hold together, this path is feasible.

### 2.2. Infeasible paths

An infeasible path cannot be executed within the defined model and constraints. Common causes include:

- Contradicting branch conditions.
- Target state unreachable from the initial state.
- A variable cannot simultaneously hold two mutually exclusive values.
- Transition guards cannot all be satisfied together.
- An event cannot occur in that state per contract.
- Data or environment constraints rule out the combination.

For example, the same variable `x` is unmodified along a path, yet the path requires both `x > 10` and `x < 5`. No value of `x` satisfies both, so the path is infeasible.

### 2.3. Unknown / Undetermined paths

Sometimes there is not enough information to conclude:

- Conditions depend on undescribed external data.
- A guard calls an external service with unspecified outcomes.
- Rules for late-arriving events are not yet approved.
- The model lacks relationships between two states.
- It is unknown whether a variable can change between two branches.

Do not label such paths as infeasible. Mark them as unknown and identify the missing information needed.

### 2.4. Not-executed paths

A feasible path that lacks a test or has not been run yet is a not-executed path. It may sit in the backlog due to cost, environment, or priority.

Never put untested paths into the infeasible list to inflate coverage. Reports must clearly separate:

| Status | Meaning | Action |
|---|---|---|
| Feasible and covered | Can occur and has execution evidence | Record pass/fail result |
| Feasible, not covered | Can occur but lacks tests or has not run | Design tests or document deferral rationale |
| Infeasible | Has evidence the path cannot occur in scope | Store contradicting conditions and exclusion basis |
| Unknown | Insufficient information to conclude | Clarify requirements or model |
| Out of scope | Outside approved scope | Document scope boundaries |

### 2.5. Model-infeasible vs. unexecutable in the test environment

Distinguish further:

- **Business/model-infeasible:** system rules prohibit it, or logical conditions are unsatisfiable.
- **Unavailable in test environment:** the path can occur in production, but the current environment lacks the required device, account, service, or permissions.
- **Temporarily blocked:** the test cannot run due to environment, data, or dependency failures.

A missing test environment does not prove a path cannot happen in production. Mark such cases as Blocked or Not executed, never Infeasible.

## 3. Path conditions and feasibility

To determine whether a path can occur, combine the conditions of all branches and guards along the path.

### 3.1. Path condition

A path condition is a logical expression describing the conditions that must hold simultaneously for the path to execute.

Example:

~~~text
if amount > 0:
    if amount <= balance:
        debit(amount)
    else:
        reject_insufficient_funds()
else:
    reject_invalid_amount()
~~~

The path to `debit` has condition:

~~~text
amount > 0 AND amount <= balance
~~~

The path to `reject_insufficient_funds` has condition:

~~~text
amount > 0 AND amount > balance
~~~

The path to `reject_invalid_amount` has condition:

~~~text
amount <= 0
~~~

If `amount` and `balance` are integers, the first path is feasible with `amount = 100` and `balance = 500`. The second path is feasible with `amount = 600` and `balance = 500`. The third path is feasible with `amount = 0`.

### 3.2. Combining conditions on the same variable

For example, a path requires:

~~~text
x >= 10
AND x < 10
~~~

If `x` does not change between the two checks, the path condition is contradictory. The path is infeasible.

However, if `x` can change between the two points—for instance via an update operation—represent before and after values:

~~~text
x_before >= 10
AND update_x()
AND x_after < 10
~~~

Do not conclude contradiction solely because the variable name is identical when data can be updated.

### 3.3. Path conditions across multiple variables

Example:

- User has role Admin.
- Account status is Active.
- Request has a valid signature.
- Transaction belongs to an organization managed by the Admin.

Path condition:

~~~text
role = Admin
AND account_status = Active
AND signature_valid = true
AND transaction.organization_id = admin.organization_id
~~~

A combination may be infeasible if other rules state the Admin only manages organization A while the transaction belongs to organization B. Include data-domain constraints and relationships in the analysis rather than evaluating each variable in isolation.

### 3.4. Branch conditions with negation

When taking the `else` branch, record the negation of the `if` condition per the program's exact logic.

Example:

~~~text
if age >= 18 AND age <= 60:
    allow()
else:
    reject()
~~~

The `else` branch corresponds to:

~~~text
NOT(age >= 18 AND age <= 60)
~~~

By De Morgan's laws:

~~~text
age < 18 OR age > 60
~~~

Do not replace it with `age < 18 AND age > 60`. A wrong expression can misclassify a feasible path as infeasible or vice versa.

### 3.5. State-dependent path conditions

In state machines, conditions include not only data values but also current state and event history.

Example:

~~~text
state = PAYMENT_FAILED
AND attempts < max_attempts
AND order_not_expired = true
AND event = retry_payment
~~~

If the current state is already `PAID`, the retry path is infeasible under the model even if `attempts` is still below the limit. Combine state conditions with guards and events.

## 4. Common reasons paths become infeasible

### 4.1. Contradicting branch conditions

An unmodified variable is required to satisfy two mutually exclusive domains.

Example:

- First branch requires `score >= 80`.
- Later branch requires `score < 50`.
- No operation modifies `score` between the two points.

Any path containing both conditions is infeasible.

### 4.2. Unreachable states

A state may appear in a diagram yet have no valid path from the initial state. Possible reasons:

- Missing incoming transitions.
- All incoming guards are unsatisfiable.
- Wrong initial state.
- Required event can never be triggered.
- State belongs only to an out-of-scope flow.

Cross-check requirements before dropping a state. An unreachable state in the current graph may indicate a missing edge in the model rather than a flawed requirement.

### 4.3. Mutually unsatisfiable data constraints

For example, order data has rules:

- `total >= 0`.
- `discount <= total`.
- `net = total - discount`.
- `net > total`.

Without surcharges or other transformations, these conditions contradict because `discount` is non-negative and `net` cannot exceed `total`.

Check units, rounding, and intermediate transformations before concluding. If `total` or `discount` can change between steps, use versioned variables or corresponding state expressions.

### 4.4. Cross-parameter constraints

Example:

- Payment method is Wallet.
- Region is a country that does not support Wallet.
- Yet the requirement assumes the transaction is processed successfully.

If the contract states Wallet is unavailable in that region, the success path is infeasible. However, the combination of Wallet + unsupported region is still a feasible negative input: the system receives the request and must reject it. Do not discard negative inputs merely because they cannot reach the success branch.

### 4.5. Guards excluding transitions

A path can be infeasible because an edge guard cannot be met. Example:

- Retries are allowed only when `attempts < 3`.
- The path starts with `attempts = 3`.
- Nothing decrements `attempts` before retrying.

The retry path is infeasible in that state. A corresponding test may still be needed to verify the system properly rejects the retry; what is infeasible is the path to the successful retry branch, not the retry request itself.

### 4.6. Time constraints

Example:

- Order expires at time `T`.
- One path requires current time greater than `T`.
- Another guard on the same path requires current time less than or equal to `T`.
- No clock or reference-time change occurs between the two checks.

The path contradicts itself in time. However, if two services use different clocks or time is read at two distinct moments, model time sources and clock skew before concluding.

### 4.7. Events impossible in context

An event may be valid in one state yet impossible to emit in another per protocol.

For example, `refund_approved` is emitted only after a refund request exists. If a model allows it immediately after a new order is created without a request creation flow, that path may be spurious or missing a condition.

Verify whether events originate from users, external services, or internal systems; never assume event sources without confirmation.

## 5. Graph-based path analysis

Graphs make structure visible, but you must choose algorithms suited to the question asked.

### 5.1. Reachability checks

Reachability answers whether there is a path from a start node to a target node in the graph.

It can be used to find:

- Unreachable states.
- Branches with no path to termination.
- Processing steps never invoked.
- States reachable only via an external event.

Pure graph reachability checks only whether edges exist. It ignores data conditions on edges. If two edges have contradicting guards, the graph may still report the target as reachable even though the actual path is infeasible.

### 5.2. Conditional reachability

To check whether a path can actually happen, examine guards and data constraints as well. An edge sequence is feasible only when its path condition has at least one solution satisfying data domains and relevant rules.

It can be expressed as:

\[
PC(p) = P_1 \land P_2 \land \cdots \land P_n
\]

Where `P1` through `Pn` are conditions accumulated along path `p`.

- If `PC(p)` has a valid solution, the path may be feasible.
- If `PC(p)` is contradictory within the defined domain, the path is infeasible.
- If information is insufficient or the solver cannot decide, the status is Unknown.

An arithmetically satisfiable path may still be infeasible in the system if unmodeled business, permission, environment, or side-effect constraints apply.

### 5.3. Counting paths in acyclic graphs

If a directed graph is a DAG (Directed Acyclic Graph), the number of paths from source to sink is finite. It can be computed via dynamic programming:

- Initialize path count at the source node to 1.
- Traverse nodes in topological order.
- For each edge `u → v`, add the path count at `u` to the path count at `v`.
- The value at the target node is the number of graph paths.

This calculation counts structural graph paths. When guards or data constraints exist, the number of feasible paths may be smaller and requires separate condition analysis.

### 5.4. Cycles and unbounded path counts

If a cycle can be traversed arbitrarily many times and lies on a path from source to target, the number of execution sequences from source to target can be infinite.

Example:

~~~text
START -> PROCESS -> DECIDE
                  | retry
                  +------> PROCESS
                  | done
                  +------> END
~~~

If the retry branch has no limit and can always occur, the system can repeat `PROCESS` arbitrarily many times before finishing. Sequences with 0, 1, 2, 3, ... retries are distinct execution paths. Because iteration counts are unbounded, enumerating them all is impossible.

Note: a cycle in a graph is not by itself enough to conclude there are infinitely many feasible execution paths. Conditions must allow re-entering the cycle repeatedly while still being able to reach the target. A cycle blocked by a guard after the first pass or unable to loop back may not yield infinite feasible sequences.

### 5.5. Cycles unable to reach termination

If a cycle can repeat infinitely with no feasible exit path, it represents the risk of non-termination or getting stuck. This differs from having unboundedly many finite paths from source to target.

Distinguish:

- Infinitely many paths reaching the end due to unbounded iterations.
- An infinite execution sequence that never terminates.
- A cycle on the diagram that is infeasible due to guards.
- A cycle that runs finitely due to a counter or timeout.

Each case requires a different testing strategy.

## 6. Why path counts grow very quickly or without bound

### 6.1. Many decision branches

If there are `n` independent decision points, each with two branches, the maximum number of branch combinations can reach `2^n` before applying constraints.

For instance, 10 binary conditions yield up to 1,024 branch-selection sequences. Yet not all are feasible, and several sequences may lead to the same behavior needing verification.

### 6.2. Unbounded loops

Loops can run a number of times determined by data or external conditions:

- Reading each item until the list ends.
- Retrying until success.
- Polling callbacks until timeout.
- Continuing processing while records remain.
- Looping until user cancellation.

Without a loop-count bound in the model, execution sequences can be unbounded.

### 6.3. Nested loops

With two loops, step counts grow as the product of iteration counts. If the outer loop runs `m` times and the inner loop runs `n` times per iteration, inner executions are roughly `m × n`. With deeper nesting, path combinations grow rapidly.

If each loop's bound is `L1, L2, ..., Lk`, iteration-count combinations can reach `(L1 + 1) × (L2 + 1) × ... × (Lk + 1)`, excluding other branches. This is a structural estimate, not a minimum test count.

### 6.4. Recursion

A function or process can call itself. Without a guaranteed finite stopping condition, recursion depth can be unbounded. In testing, examine:

- Stopping condition.
- Maximum supported depth.
- Inputs causing deep recursion.
- Stack or resource limits.
- Behavior when reaching the limit.
- Data state after failure or rollback.

### 6.5. Asynchronous events and interleavings

Two or more events can be processed in different orders. Examples:

- Payment success and timeout.
- Order cancellation and shipping handoff.
- Two requests updating the same record.
- Duplicate callbacks from a provider.
- Workers processing messages in varying order.

With `n` independent events, linear orderings can reach `n!` before ordering constraints. With multiple processes and loops, execution schedules grow even larger.

Not every ordering differs in business outcome. Equivalent orderings can be grouped if they produce no observable difference and independence is proven. However, never merge orderings that could cause race conditions or alter side effects.

### 6.6. Data and state combinations

A path can depend simultaneously on:

- Role.
- Account status.
- Data type.
- Boundary values.
- Region.
- Configuration.
- Time.
- External service outcomes.

Combined control-flow and data paths can grow faster than paths on a pure diagram. Use equivalence partitioning, boundary value analysis, and combinatorial techniques to make justified representative selections.

## 7. Controlling loops with justified bounds

When path counts are unbounded due to loops, testing typically applies bounds to produce a finite path set. Bounds must be justified, not picked arbitrarily just to shrink the test suite.

### 7.1. Bounds from requirements

Sources of bounds include:

- Maximum retry count.
- Maximum records per batch.
- Tree or nesting depth.
- Processing deadline.
- User attempt limits.
- Resource limits or API contracts.

For example, a requirement permits at most 3 payment attempts. Test cases around the bound should cover:

- Zero attempts made.
- First attempt.
- Second attempt.
- Third attempt.
- Fourth attempt rejected.

Clarify whether "3 attempts" counts requests sent, transactions created, or failed payment responses. Different counting rules yield different paths and expected results.

### 7.2. Test bounds when requirements impose no limit

If business rules allow unbounded iteration, the team still needs a finite test scope. Options include:

- 0 iterations.
- 1 iteration.
- 2 iterations.
- A larger representative iteration count.
- Case reaching stopping condition.
- Case failing to reach stopping condition within observation window.
- Case exceeding a defined resource threshold.

This is a *test bound*, not a product limit. State the objective and remaining risk clearly. Never claim the system only supports two retries if two is merely the test suite's bound.

### 7.3. Testing loops at key points

A baseline selection for loops:

| Case | Objective |
|---|---|
| 0 iterations | Verify initial condition skips the loop |
| 1 iteration | Verify one normal pass |
| 2 iterations | Verify looping back and state updates |
| N iterations | Verify behavior at a representative count |
| Exact limit | Verify stopping condition at threshold |
| Exceeding limit | Verify rejection or overflow handling |
| Stopping immediately after one pass | Verify loop exits at the right moment |
| Never reaching stopping condition | Verify timeouts, resource guards, or hang detection per contract |

`N` is a representative value chosen by requirement and risk. For list loops, sizes 0, 1, 2, and a large size help expose indexing or last-element defects.

### 7.4. Distinguishing iteration bounds from time bounds

A loop can stop by count or by time. The two limits are not equivalent:

- At most 3 attempts does not necessarily finish within 3 seconds.
- A 30-second timeout does not necessarily allow only 3 attempts.
- Retries with backoff make total time depend on attempt count and wait schedule.
- External service latency can stretch a single iteration.

If a system enforces both `maxAttempts` and `deadline`, test the interaction between both conditions, including exhausting attempts before the deadline and hitting the deadline before exhausting attempts.

### 7.5. Nested loops

For nested loops, testing the full product of iteration values is unnecessary. You can:

- Test each loop independently at boundary points.
- Test selected representative combinations.
- Test an empty inner loop.
- Test an outer loop with one element.
- Test total operation limits.
- Add combinations when inner and outer loops share data dependencies.

For example, processing an order with multiple packages, each holding multiple items. Tests should cover orders with zero packages, empty packages, one package with one item, multiple packages, and items in the last package. If total-item limits differ from per-package limits, test both.

## 8. Strategies to reduce paths needing testing

No single technique fits every model. Choose based on flow structure, risk, and required evidence level.

### 8.1. Statement and branch coverage

- **Statement coverage:** verifies required statements or processing steps executed.
- **Branch coverage:** verifies each decision branch was traversed at least once.

Branch coverage is generally stronger than statement coverage for conditional logic, yet does not guarantee all branch-combination sequences are tested.

A test suite can achieve 100% branch coverage and still miss a defect appearing only when two branches execute in a specific order.

### 8.2. Condition coverage and MC/DC

When decision expressions contain multiple sub-expressions, condition coverage or Modified Condition/Decision Coverage (MC/DC) can be used per project requirements.

Example:

~~~text
allow = is_admin AND account_active AND within_limit
~~~

Verify that each sub-condition can evaluate to true/false and independently influence the decision outcome per MC/DC criteria. This technique is useful in domains needing strong logical proof, but does not replace path or data testing.

### 8.3. Basis path testing

Basis path testing selects a set of independent paths based on control-graph structure. Cyclomatic complexity is often used to estimate the number of independent paths needed for a basis set.

For a single connected graph, the standard formula is:

\[
V(G) = E - N + 2
\]

Where:

- `E` is the number of edges.
- `N` is the number of nodes.
- `V(G)` is cyclomatic complexity.

With `P` independent connected components, the general formula is:

\[
V(G) = E - N + 2P
\]

This metric estimates structurally independent paths, not all executable paths. It does not prove every feasible path or data combination was tested.

### 8.4. Bounded path coverage

Bounded path coverage restricts paths by an explicit criterion, such as:

- At most `k` edges.
- At most `n` iterations.
- At most `m` transitions.
- At most a set number of retries.
- Considering only paths from start state to end state within a defined scope.

When reporting, explicitly state the bound. For instance, "covering paths with at most two retries" is completely different from "covering all paths."

### 8.5. Transition and transition-pair coverage

For state machines:

- Transition coverage tests every required transition at least once.
- Transition-pair coverage tests feasible pairs of consecutive transitions.

These two criteria are often more practical than enumerating full paths in models with many loops. Still, add longer paths when business logic depends on multi-step sequences.

### 8.6. Pairwise or t-way for parameters

When paths combine multiple parameters, use pairwise or t-way testing to select representative data combinations. This reduces combination counts without automatically covering every control path.

Combine two perspectives:

- Path coverage to select execution flows.
- Combinatorial testing to choose parameter values along those flows.

Do not use pairwise to drop mandatory paths dictated by requirements or defect history.

### 8.7. Risk-based path selection

Prioritize paths based on:

- Impact if defective.
- Likelihood of defects.
- Frequency of path usage.
- Defect history.
- Recent changes.
- Complexity and external dependencies.
- Detectability and recoverability.

Paths involving money, access control, sensitive data, data loss, or irreversible states usually merit high priority.

## 9. Tool-assisted infeasible path analysis

Automated analysis techniques can check path conditions. Tools accelerate work, but results must be interpreted within the model's scope and assumptions.

### 9.1. Static Analysis

Static analysis inspects code or models without executing the full system. It can detect:

- Branches impossible under local expressions.
- Dead code or unreferenced states.
- Always-true or always-false conditions.
- Potentially null or out-of-domain values.
- Certain data-flow errors.

Limitation: static analysis may lack visibility into runtime data, configuration, external services, or reflection. Verify any "unreachable" warning against actual configuration and scope.

### 9.2. Symbolic Execution

Symbolic execution runs a program with symbolic variables instead of concrete values. Each branch appends conditions to the path condition. When conditions contradict, the path may be marked infeasible in the execution model.

Example:

~~~text
Input: x is symbolic

if x > 10:
    if x < 5:
        action_A()
    else:
        action_B()
else:
    action_C()
~~~

The path to `action_A` has path condition:

~~~text
x > 10 AND x < 5
~~~

No solution exists over standard numeric domains, so this path is infeasible if `x` is unmodified between the two checks.

Symbolic execution can suffer path explosion because each branch forks more paths. Solver limits, loops, and external calls can cause `unknown` outcomes or bound cutoffs.

### 9.3. SAT/SMT Solvers

SAT/SMT solvers check whether a set of constraints is satisfiable. SMT supports domains such as integers, reals, bit-vectors, arrays, or other structures depending on the solver.

Workflow:

1. Translate path conditions into expressions.
2. Add data domains and business constraints.
3. Submit expressions to the solver.
4. If SAT, read the solution and verify it is valid in the system.
5. If UNSAT, record the proof or conflicting constraints.
6. If UNKNOWN or timeout, do not unilaterally conclude the path is infeasible.

Solvers evaluate only modeled expressions. Missing guards, missing constraints, or wrong numeric types can make results diverge from the real system.

### 9.4. Model checking

Model checking verifies a finite-state or abstracted model against expressed properties.

It can check:

- Is a state reachable?
- Does an invariant always hold?
- Can an error state occur?
- Can a process terminate?
- Is there a path leading to deadlock?

For models with large or infinite state spaces, abstraction, bounding, or state-reduction techniques are typically required. Conclusions apply strictly to the model, properties, and assumptions given to the tool.

### 9.5. Test data generation

When a path condition is feasible, tools can generate input data to traverse it. Generated data must be verified:

- Are types and domains valid?
- Does it satisfy business constraints?
- Can the initial state be set up?
- Can dependent data be created in the system?
- Is it stable and reusable?
- Does it contain sensitive or environment-inappropriate data?

If a solver yields a theoretical solution yet realistic fixtures cannot be built, the path may be logically feasible while the test is blocked by setup. Track both statuses separately.

## 10. Example: infeasible paths in limit checking

Assume a withdrawal approval feature with illustrative logic:

~~~text
if amount <= 0:
    reject_invalid_amount()
else:
    if amount > balance:
        reject_insufficient_balance()
    else:
        if account_status == "ACTIVE":
            approve()
        else:
            reject_inactive_account()
~~~

### 10.1. Main paths

| Path ID | Path condition | Outcome |
|---|---|---|
| P-01 | `amount <= 0` | Reject invalid amount |
| P-02 | `amount > 0 AND amount > balance` | Reject insufficient balance |
| P-03 | `amount > 0 AND amount <= balance AND account_status = ACTIVE` | Approve |
| P-04 | `amount > 0 AND amount <= balance AND account_status != ACTIVE` | Reject account status |

All of the above paths are feasible if the data domain permits them.

### 10.2. Infeasible path introduced into an assumed model

Suppose a diagram or test document accidentally describes a path:

~~~text
amount > 0
AND amount > balance
AND amount <= balance
~~~

The last two conditions contradict. No `amount` and `balance` values make this path feasible if both variables stay unchanged between checks.

Analysis table:

| Path ID | Condition | Conclusion | Rationale |
|---|---|---|---|
| P-01 | `amount <= 0` | Feasible | Can enter 0 or negative numbers |
| P-02 | `amount > 0 AND amount > balance` | Feasible | E.g. `amount = 200`, `balance = 100` |
| P-03 | `amount > 0 AND amount <= balance AND ACTIVE` | Feasible | E.g. `amount = 100`, `balance = 200` |
| P-04 | `amount > 0 AND amount <= balance AND not ACTIVE` | Feasible | E.g. account `LOCKED` |
| P-05 | `amount > balance AND amount <= balance` | Infeasible | Contradicting conditions |

P-05 should not be counted in the feasible path denominator. However, check why it appeared: diagram mistake, test-generation bug, misread condition, or missing variable update.

### 10.3. Creating test cases for feasible paths

| Test ID | amount | balance | account_status | Path | Expected result |
|---|---:|---:|---|---|---|
| TC-WD-01 | 0 | 500 | ACTIVE | P-01 | Reject amount |
| TC-WD-02 | 200 | 100 | ACTIVE | P-02 | Reject insufficient balance |
| TC-WD-03 | 100 | 200 | ACTIVE | P-03 | Approve |
| TC-WD-04 | 100 | 200 | LOCKED | P-04 | Reject account |

Values are illustrative. In real projects, use limits and statuses from requirements. Boundary tests such as `amount = balance`, amounts just below/above balance, and minimum values can be added if in scope.

### 10.4. Testing branches individually

Even though P-05 is infeasible, the conditions `amount > balance` and `amount <= balance` still need testing along separate paths. Do not drop those two branches from coverage just because their contradicting combination cannot happen together.

## 11. Example: unbounded path counts due to retries

Suppose a payment workflow has a loop:

~~~text
PENDING
  -> send payment request
  -> receive result
       SUCCESS -> PAID
       FAILURE -> PENDING (retry)
~~~

Without a retry limit, if the service can fail arbitrarily many times before succeeding, the number of paths to `PAID` is unbounded:

- Succeed on attempt 1.
- Fail once then succeed.
- Fail twice then succeed.
- Fail three times then succeed.
- ...

There are infinitely many such sequences. If the service can fail forever, there is also a non-terminating execution sequence.

### 11.1. If requirements cap retries at three attempts

Assume confirmed rules:

- At most three payment request attempts.
- If any attempt succeeds, transition to `PAID`.
- If all three attempts fail, transition to `PAYMENT_FAILED_FINAL`.
- No retries allowed after a terminal state.

Then retry counts are bounded. Representative paths can be designed:

| Path ID | Attempt outcomes | Final state |
|---|---|---|
| R-01 | Attempt 1 succeeds | PAID |
| R-02 | Attempt 1 fails, attempt 2 succeeds | PAID |
| R-03 | First two fail, attempt 3 succeeds | PAID |
| R-04 | All three attempts fail | PAYMENT_FAILED_FINAL |
| R-05 | Send 4th retry | Rejected; terminal state preserved |

If the provider returns multiple failure types, partition failures and add risk-based combinations. Do not assume every failure is retried; authentication errors, configuration errors, or hard declines may require different handling.

### 11.2. Define counting precisely

Clarify whether "three attempts" means:

- Three user button clicks.
- Three requests sent to the provider.
- Three payment transactions created.
- Three failed responses recorded.

If the system auto-retries at the network layer, one user action may generate multiple requests. The model must identify exact counters and counting boundaries.

### 11.3. Loop boundary tests

Important tests:

- Succeed on the first attempt.
- Succeed on the last allowed attempt.
- Fail up to the limit.
- Retry request exceeding the limit.
- Timeout on the last attempt.
- Late success callback arriving after terminal state.
- Duplicate requests do not increase attempt counts beyond rules.

These tests verify loops, states, and side effects simultaneously.

## 12. Path counts in data flows

Paths are not solely control flow. Data can be passed, transformed, filtered, saved, and read back across multiple steps.

### 12.1. Data flow paths

A data flow path tracks a variable from definition to use:

- Define: variable is assigned a value.
- Use: variable is read in an expression or operation.
- Kill/Overwrite: value is overwritten or becomes invalid.

Example:

~~~text
discount = 0                 # define
if membership == "GOLD":
    discount = subtotal * 0.1 # redefine
net_total = subtotal - discount # use
save_order(net_total)
~~~

Data paths to examine:

- Is the default value used when not Gold?
- Is `discount` overwritten properly?
- How is null or negative `subtotal` handled?
- Can any branch use `discount` before initialization?
- Does the saved value match the calculated value?

### 12.2. Definition-use pairs

A definition-use pair (DU pair) links a variable definition with a use without an intervening overwriting definition along the path.

Data-flow testing can select:

- All-definitions: each definition reaches at least one matching use.
- All-uses: each definition is tested with relevant uses.
- All-DU-paths: tests DU paths per chosen criterion, typically requiring bounds when loops exist.

These criteria can generate many paths, especially when variables are reassigned inside loops or across many branches.

### 12.3. Infeasible data paths

A DU path can be infeasible if:

- The use point can only be reached when the variable is undefined.
- A branch overwrites the variable so the old value can never reach the use.
- Path conditions contradict.
- Data types or constraints prevent producing the value.

For example, a path requiring `status` to remain `NEW` after passing an operation that always sets `status = CLOSED`. Without a restore operation, that path is infeasible.

Do not confuse an infeasible data path with an uninitialized-variable bug. Using an uninitialized value is behavior to test or catch; a path describing reading a nonexistent value may itself be a valid error path to cover.

## 13. Paths in concurrent and distributed systems

Execution paths can explode when multiple components run concurrently.

### 13.1. Event ordering

Suppose two events `A` and `B` can arrive in two orders:

- `A` then `B`.
- `B` then `A`.

If both orders can occur and produce different states or side effects, test each separately.

For three independent events, there can be up to `3! = 6` linear orderings. With more events, orderings grow rapidly. However, some events have dependencies—for instance `B` occurs only after `A`. Then not every permutation is feasible.

### 13.2. Equivalent orderings

Two execution schedules can be equivalent if events are independent, do not read/write shared data, and yield identical observable outcomes. One representative may be chosen instead of running every permutation, provided independence is justified.

Never merge orderings when:

- Two operations update the same record.
- One operation reads data written by the other.
- Non-commutative side effects exist.
- Locks, transactions, or race conditions exist.
- Outcomes depend on timing.
- An ordering is mandated by contract.

### 13.3. Contention and concurrency tests

For competing events, design:

- `A` finishes before `B`.
- `B` finishes before `A`.
- `A` and `B` start near-simultaneously.
- `A` is delayed while `B` finishes.
- An event is redelivered.
- One process fails mid-flight and recovers.

Expected results must state invariants that hold—such as no double charging, no double shipping, or no overwriting newer updates with stale data.

### 13.4. Partial order reduction

In testing or model checking, partial order reduction shrinks the number of schedules inspected by avoiding redundant orderings of independent actions.

This technique helps when many processes exist, but requires modeling dependencies accurately. Falsely declaring two operations independent when they update the same resource can cause schedule reduction to discard the exact bug-triggering scenario.

## 14. Selecting test paths by risk and coverage goals

Testing every path is impossible when path counts are unbounded. The goal is choosing a defensible finite set, protecting critical rules, and documenting remaining limits.

### 14.1. Prioritizing critical paths

Rank paths by:

- Business impact if wrong.
- Likelihood the path is used.
- Likelihood of defects.
- Condition complexity.
- Reliance on external services.
- Recent changes.
- Incident history.
- Recoverability.

Example:

| Path group | Risk | Priority |
|---|---|---|
| Payment success and ledger posting | Very high | P0 |
| Payment failure then retry | High | P1 |
| Duplicate or late callbacks | High | P1 |
| Secondary notification display path | Low | P2 |
| Path possible only under unsupported config | By scope | Review |

Priority levels must follow the project's scale. This table merely illustrates how to weigh factors.

### 14.2. Building a representative path set

A test set can include:

- Nominal success path.
- Major error paths.
- Boundary paths at decision conditions.
- Loop paths for 0, 1, many, and limit iterations.
- Paths with critical side effects.
- Out-of-order event paths.
- Insufficient-permission paths.
- Invalid-data paths.
- Historically defect-prone paths.

Each path needs a distinct objective. If two paths differ only in data within the same class, same conditions, and same outcome, pick a representative. If they differ in state, side effects, or boundary conditions, consider keeping both.

### 14.3. Combining multiple coverage criteria

A test plan may combine:

- Statement/branch coverage for logic.
- Transition coverage for state machines.
- Bounded path coverage for paths with loops.
- Data-flow coverage for define-use pairs.
- Pairwise or t-way for parameter combinations.
- Risk-based tests for critical flows.

Do not add these percentages into one composite number when denominators and targets differ. Report each criterion separately so readers understand what is covered.

## 15. Documenting infeasible path exclusion decisions

Infeasible paths should have a record reviewers can verify. Do not write only "cannot happen."

### 15.1. Information to store

- Path ID.
- Model or graph version.
- Start and end points.
- Node/edge sequence.
- Path condition.
- Applied data domains and constraints.
- Analysis result: SAT, UNSAT, Unknown, or manual conclusion.
- Evidence or contradicting conditions.
- Tool and version if applicable.
- Reviewer.
- Exclusion scope.
- Review date and re-evaluation triggers.

### 15.2. Example infeasible path log

| Field | Illustrative value |
|---|---|
| Path ID | PATH-017 |
| Model version | ORDER-MODEL-v2 |
| Path | CHECK_BALANCE → APPROVE → REJECT |
| Path condition | `amount <= balance AND amount > balance` |
| Result | UNSAT |
| Reason | Same `amount` and `balance` unmodified along the path |
| Evidence | Guard conditions of the two branches |
| Scope | Withdrawal approval flow |
| Decision | Exclude from executable path coverage |
| Review status | Confirmed |

If variables can change between the two branches, this log becomes invalid. Update the path condition with before- and after-operation values.

### 15.3. Never erase the trail

When excluding a path:

- Retain the Path ID or reference.
- Record the reason.
- Record who confirmed it.
- Update the coverage denominator.
- Re-evaluate when models or requirements change.
- Keep exploratory tests if the path was suspected possible in implementation.

A path infeasible under an old model version can become feasible when conditions or states change.

## 16. Practical workflow from model to finite path set

1. **Define scope:** choose feature, flow, start point, and end point.
2. **Read sources:** identify requirements, rules, and model version.
3. **Construct graph:** list nodes, edges, guards, data, and side effects.
4. **Identify cycles:** find loops, retries, recursion, and repeatable events.
5. **Determine path conditions:** combine branch and guard conditions along each path.
6. **Analyze feasibility:** check contradictions, states, and data constraints.
7. **Classify paths:** feasible, infeasible, unknown, not executed, or out of scope.
8. **Set bounds:** use business limits or justified test bounds.
9. **Select coverage:** branch, transition, basis path, bounded path, data flow, or t-way.
10. **Prioritize by risk:** keep high-impact, boundary, and defect-history paths.
11. **Generate test data:** produce data satisfying path conditions and setup needs.
12. **Write test cases:** record preconditions, inputs, steps, expected results, and oracles.
13. **Log exclusions:** save path conditions and evidence for infeasible paths.
14. **Execute and report:** separate design coverage, execution, blocked, and infeasible.
15. **Re-evaluate:** update when requirements, models, data, or configurations change.

## 17. Practical templates

### 17.1. Path list template

| Path ID | Start | End | Path summary | Loop bound | Feasibility | Risk |
|---|---|---|---|---|---|---|
| PATH-001 | START | SUCCESS | Success flow | 0 | Feasible | P1 |
| PATH-002 | START | ERROR | Invalid data | 0 | Feasible | P1 |
| PATH-003 | RETRY | SUCCESS | Failure then success | Max 2 retries | Feasible | P1 |
| PATH-004 | START | SUCCESS | Contradicting conditions | 0 | Infeasible | N/A |

### 17.2. Path condition template

| Path ID | Branch / Guard | Accumulated condition | Can variables change? |
|---|---|---|---|
| PATH-001 | G1=True | `amount > 0` | No |
| PATH-001 | G2=True | `amount > 0 AND amount <= balance` | No |
| PATH-002 | G1=True, G2=False | `amount > 0 AND amount > balance` | No |
| PATH-003 | G1=True, G2=True | `amount > 10 AND amount < 5` | No |

### 17.3. Infeasible path log template

| Field | Content |
|---|---|
| Path ID | PATH-017 |
| Model version | MODEL-v1.0 |
| Path sequence | Node A → Node B → Node D |
| Path condition | Accumulated conditional expression |
| Data constraints | Variable domains and constraints |
| Analysis result | UNSAT / Manual proof / Unknown |
| Evidence | Contradicting conditions or solver output |
| Scope | Applicability scope |
| Decision owner | Reviewer |
| Status | Proposed / Confirmed / Recheck |

### 17.4. Feasible path test case template

| Field | Content |
|---|---|
| Test Case ID | TC-PATH-001 |
| Requirement ID | REQ-001 |
| Model version | MODEL-v1.0 |
| Path ID | PATH-001 |
| Initial state | Initial state |
| Preconditions | Environment conditions, permissions, and data |
| Input | Data satisfying the path condition |
| Steps | Sequence of operations or events |
| Expected result | Final outcome and state |
| Side effects | Records, notifications, or events that must/must not be created |
| Oracle | Approved requirement or rule |
| Evidence | Logs, responses, state, and post-run data |

### 17.5. Coverage report template

| Coverage metric | Scope / Bound | Covered | Total | Result |
|---|---|---:|---:|---|
| Branch coverage | Branches in scope | 8 | 10 | 80% |
| Transition coverage | Valid transitions | 12 | 12 | 100% |
| Bounded path coverage | Max 2 retries | 14 | 18 | 77.8% |
| Data-flow coverage | Selected DU pairs | 9 | 10 | 90% |
| Infeasible paths | Confirmed | 3 | 3 | Tracked |

Numbers above are illustrative. Real reports must define denominators, counting rules, model version, and exclusion rationale. Do not include infeasible paths in the feasible path denominator, but report their count and confirmation status separately.

## 18. Common mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Treating unexecuted paths as infeasible | Inflated coverage | Separate Not executed from Infeasible |
| Excluding paths merely because data is hard to create | Misses possible behaviors | Analyze constraints and attempt data creation |
| Inspecting only the graph without guards | Miscounts executable paths | Analyze path conditions |
| Assuming variables stay constant despite writes | Wrong contradiction conclusions | Track defines, updates, and uses |
| Assuming every cycle yields infinitely many feasible paths | Misjudges path counts | Check re-entry conditions and exit paths |
| Not bounding loops | Unable to enumerate or run all paths | Apply business limits or test bounds |
| Not stating bounds clearly | Readers mistake coverage for complete | Report max iterations or max path length |
| Testing only 0 and 1 iterations | Misses multi-pass defects | Add multiple passes, threshold, and overflow tests |
| Treating basis paths as full path coverage | False coverage claims | Clarify basis paths are an independent set |
| Running solvers without reviewing constraints | False UNSAT due to incomplete models | Check domains, data types, and assumptions |
| Merging all concurrent event orderings | Misses race conditions | Reduce orderings only when independence is proven |
| Not saving exclusion evidence | Decisions cannot be re-reviewed | Maintain an infeasible path log |
| Using one blended coverage percentage | Masks missed goals | Report branch, transition, path, and data flow separately |

## 19. Pre-handoff checklist

- [ ] Graph scope and start/end points are defined.
- [ ] Nodes, edges, guards, and relevant data are described.
- [ ] Whether paths allow or disallow repetitions is stated.
- [ ] Feasible, infeasible, unknown, and not-executed paths are separated.
- [ ] Path conditions are formed from all branches and guards on each path.
- [ ] Mutable variables are tracked across define/update/use points.
- [ ] Data, state, permission, and time constraints are included in analysis.
- [ ] Infeasible paths have specific evidence or contradicting conditions.
- [ ] Cycles and loops are identified.
- [ ] Unbounded path counts are analyzed for repeatability and exit paths.
- [ ] Loop bounds have a requirement source or are explicitly marked as test bounds.
- [ ] 0, 1, many, exact-limit, and over-limit points are examined.
- [ ] Nested loops, recursion, and concurrent events are assessed by risk.
- [ ] Coverage criteria are chosen appropriately with explicit bounds.
- [ ] High-risk, defect-history, and critical side-effect paths are retained.
- [ ] Test data satisfies path conditions and can be set up in the environment.
- [ ] Expected results have oracles and requirement IDs.
- [ ] Path exclusion decisions are saved and reviewable.
- [ ] Design coverage, execution status, and infeasible paths are reported separately.
- [ ] Models and path sets are re-evaluated when requirements change.

## Conclusion

An infeasible path is a path lacking any valid combination of inputs, state, and conditions to execute within the defined model scope. Untested or environment-blocked paths do not belong in this group. Excluding a path from execution scope requires a path condition and clear evidence.

Path counts can grow rapidly due to many branches, combinatorial data, loops, retries, recursion, and concurrent event orderings. When path counts are unbounded, teams must set justified bounds, select appropriate coverage criteria, and prioritize by risk. Bounded path coverage is meaningful only when the bound is explicitly stated. Every retained path must become a test case with data, expected results, and traceability; every excluded path must have a documented reason so it can be re-evaluated when the model or requirements change.
