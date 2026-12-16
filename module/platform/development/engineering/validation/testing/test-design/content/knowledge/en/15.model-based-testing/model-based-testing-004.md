# Bounded Path Generation to Avoid Test Explosion

Model-based testing uses a system's behavioral model to identify possible states, events, conditions, and transitions. From that model, teams can generate paths and turn them into executable test cases. This approach helps test flow-based behavior and assess coverage systematically.

When a system has many states, branches, loops, and asynchronous events, the number of paths can grow very quickly. Attempting to generate every possible path produces a huge test suite that is hard to run and hard to maintain. Therefore, intentional path bounds must be set, suitable coverage criteria chosen, and high-value paths prioritized.

Bounding paths does not mean skipping important behaviors. The designer must clearly state where bounds apply, which paths are excluded, which risks are covered, and what remains out of scope. A smaller test suite is meaningful only if it still meets the agreed coverage criteria.

## 1. Behavioral Models and Test Paths

A behavioral model describes how an object or process changes when receiving events. A finite-state model typically has:

- **State:** the current condition of an object, e.g., Draft, Pending Payment, Paid.
- **Event:** what triggers processing, e.g., Submit Order, Confirm Payment, Cancel.
- **Guard:** a condition that must be met to allow a transition.
- **Action:** work the system performs when a transition occurs.
- **Transition:** a relation from source state to target state given an event and satisfied guard.
- **Initial and final states:** starting point and states where the process can end per the model.

A path is a valid consecutive sequence of transitions in the model. A path starts from a defined state; the target state of the previous transition must match the source state of the next transition.

Example:

~~~text
Draft
  | T1: Submit order [valid info]
  v
Pending Payment
  | T2: Confirm payment [valid transaction]
  v
Paid
  | T3: Start preparing [sufficient stock reserved]
  v
Preparing
  | T4: Hand over to carrier [valid waybill]
  v
Shipping
~~~

The path `T1 → T2 → T3 → T4` is a transition sequence from Draft to Shipping. Each step can be checked with specific data, events, and expected results.

### 1.1. Paths Differ from Test Cases

A path describes a sequence of behavior in the model. A test case describes how to set up data, execute that sequence, and verify outcomes.

| Component | Description |
|---|---|
| Path | `T1 → T2 → T3` |
| Initial state | Draft |
| States across steps | Pending Payment → Paid → Preparing |
| Data | Valid order, verified transaction, reserved stock |
| Execution steps | Submit order, confirm payment, start preparing |
| Expected result | Final state is Preparing; transaction and warehouse tasks recorded accurately |

One path may need multiple test cases if different data values or independent observable results must be checked. Conversely, one test case can cover multiple consecutive transitions in a single run.

### 1.2. Defining Path Length

In this lesson, path length is measured by the **number of transitions** traversed. If a path has \(L\) transitions, it has \(L+1\) state occurrences, counting both start and end states.

Examples:

- Draft → Pending Payment: length 1.
- Draft → Pending Payment → Paid: length 2.
- Draft → Pending Payment → Paid → Preparing: length 3.

Some tools or documents count states instead of transitions. When using a tool, state the convention clearly to avoid misinterpreting bounds.

## 2. Why Does the Number of Paths Grow Rapidly?

Each state can have multiple outgoing transitions. One branch can lead to several others; loops can revisit earlier states; asynchronous events can arrive in many orders. Consequently, the number of candidate sequences grows with path length and the number of choices at each step.

If each step has at most \(b\) choices and the path bound is \(L\) transitions, the theoretical number of path sequences can grow up to:

\[
1 + b + b^2 + \ldots + b^L
\]

When \(b \ne 1\), this sum equals:

\[
\frac{b^{L+1}-1}{b-1}
\]

This is an illustrative upper bound assuming every step has the same branching factor and before filtering invalid sequences. Real models usually have fewer paths due to terminal states, guards, and constraints.

For example, if each step has at most 3 choices and paths are allowed up to length 5 transitions, the theoretical number of prefix sequences from one start state can reach:

\[
1 + 3 + 9 + 27 + 81 + 243 = 364
\]

Increasing the bound to 8 makes the sequence count surge even though the model itself did not change. When loops exist, a sequence can keep returning to the same state with varying repetition counts.

### 2.1. Common Causes of Explosion

- **High branching:** a state has many events or guard outcomes.
- **Loops:** a state can transition back to itself or to an earlier state.
- **Many intermediate states:** processes with multiple waiting, verification, or approval steps.
- **Asynchronous events:** notifications, timeouts, or callbacks arriving in various orders.
- **Data parameters:** the same transition executed with multiple data partitions.
- **Roles and configurations:** users, permissions, devices, or environments creating variants.
- **Cross-object interactions:** states of order, inventory, payment, and shipping depending on each other.

Not every variant needs to be modeled as a separate state. Overly detailed models inflate path counts without adding testing value. Choose an abstraction level suited to the goal.

## 3. Defining Path Bounds

A path bound limits the scope of transition sequences generated or checked. Bounds can be based on transition count, loop count, state visit count, time, or event count.

Common bound types:

| Bound Type | Meaning | Example |
|---|---|---|
| Maximum length | Maximum number of transitions in a path | No more than 6 transitions |
| Maximum loop iterations | How many times a loop is traversed | Test at most 2 retries |
| State visit count | How many times a path enters a state | Visit Pending Payment at most 3 times |
| Time limit | Duration the model is allowed to advance | No more than 15 simulated minutes |
| Event count | Total number of processed events | No more than 10 events |
| Search depth limit | How many levels the search algorithm expands | Search up to depth 5 |
| Resource limit | Budget for generating or running paths | At most 100 test cases or 20 minutes runtime |

These bounds solve different problems. For instance, an algorithm's search depth limit does not always equal the test case's length limit. Document which bounds govern generation, which govern execution, and which come from business rules.

### 3.1. Choosing Bounds by Coverage Objective

Do not pick a bound merely to obtain a small test suite. Start from the questions to answer:

- Must every state or every transition be traversed?
- Must consecutive transition pairs be checked?
- Are there loops that need 0, 1, and multiple iterations tested?
- Are there workflows that must reach a terminal state?
- Are there error or recovery branches to verify?
- Are there long sequences carrying special business risk?

For example, if the goal is covering every single transition, shortest paths to each transition may suffice for a baseline suite. If the goal is checking two consecutive transitions, the path bound must be long enough to contain those pairs and the start state must allow valid sequences.

### 3.2. Bounds Must Preserve Critical Paths

Suppose a workflow reaches Completed only after 7 transitions. Setting a bound of 5 drops all successful completion paths. The suite might still cover many individual transitions while failing to test the completion flow.

Before locking in bounds, identify the longest required business path or critical transitions that must combine. If an important path exceeds the bound, raise the bound or design dedicated tests for that path.

## 4. Example Model with Loops and Multiple Outcomes

Consider an order-processing workflow with these states and transitions:

| ID | Source State | Event | Guard | Target State |
|---|---|---|---|---|
| T1 | Draft | Submit order | Order info valid | Pending Payment |
| T2 | Pending Payment | Confirm payment | Transaction valid and sufficient funds | Paid |
| T3 | Pending Payment | Re-check payment | No result yet and check count within limit | Pending Payment |
| T4 | Pending Payment | Cancel order | Order not yet paid | Cancelled |
| T5 | Pending Payment | Wait timeout | Hold period expired | Expired |
| T6 | Paid | Start preparing | Sufficient stock reserved | Preparing |
| T7 | Preparing | Hand over to carrier | Valid waybill exists | Shipping |
| T8 | Shipping | Confirm delivery | Valid proof of delivery | Completed |

T3 is a self-loop from Pending Payment back to Pending Payment. Each re-check can increment a check counter. Suppose the system allows at most two re-checks before moving to expiration or another specified handling branch.

Some valid paths:

| Path ID | Transition Sequence | Length | Objective |
|---|---|---:|---|
| P1 | T1 → T2 | 2 | Create order and pay successfully |
| P2 | T1 → T4 | 2 | Cancel order before payment |
| P3 | T1 → T3 → T2 | 3 | Re-check payment with no result yet, then succeed |
| P4 | T1 → T3 → T3 → T2 | 4 | Two re-checks followed by successful payment |
| P5 | T1 → T3 → T3 → T5 | 4 | Expire after maximum re-checks |
| P6 | T1 → T2 → T6 → T7 → T8 | 5 | Order completion flow |

These paths are valid only when states and guards allow each step. For example, T4 is valid only when the order is unpaid; you cannot chain T2 then T4 if the model does not define post-payment cancellation.

### 4.1. Setting Loop Bounds

For T3, without a limit on re-checks, the model permits an infinite loop of T1 → T3. To generate finite tests, you can specify:

- Zero re-checks: proceed directly to another outcome when conditions allow.
- One re-check: `T1 → T3 → T2`.
- Two re-checks: `T1 → T3 → T3 → T2`.
- Exceeding allowed count: system must not loop infinitely; handle via specified expiration or error branch.

Distinguish test bounds from business bounds. If business rules allow at most two retries, the model should represent the counter or corresponding guard condition. If the team caps paths at two loops just to save testing effort, label that as a test-generation bound and note what remains untested.

## 5. Choosing Coverage Criteria Before Generating Paths

Path bounds are meaningful only when paired with coverage criteria. Common criteria include:

| Criterion | What to Cover | When Suitable |
|---|---|---|
| State coverage | Each feasible state is visited at least once | Small models, verifying states |
| Transition coverage | Each feasible transition is executed at least once | Need to test every action or event |
| Transition-pair coverage | Each feasible consecutive transition pair is checked | Defects depend on two-step ordering |
| Length-k path coverage | Feasible transition sequences of length k in scope | Need to verify multi-step behavior |
| Bounded path coverage | Feasible paths within selected bounds | Small models or proving finite scope |
| Loop coverage | Target iteration counts are tested | Retries, polling, re-entry, or waiting |
| High-risk path coverage | High-impact flows are tested | Systems with financial, permission, or critical data branches |

State coverage does not equal transition coverage. A test can visit every state while missing another event that leads to the same state. Likewise, transition coverage does not guarantee every consecutive transition pair has been checked.

### 5.1. Bounded Path Coverage

If the criterion is covering all feasible paths of length at most \(L\), you must:

1. Identify the starting state.
2. Identify feasible transitions from that state.
3. Expand paths up to maximum length \(L\).
4. Stop expanding at terminal states if the model disallows further transitions.
5. Apply guards and constraints to filter out impossible sequences.
6. Compare the target path set with the generated test set.

For a finite model with bounded length, the number of paths is finite if each state has finitely many outgoing transitions. Still, the count can be huge. Bounding length does not automatically produce a test set small enough to run; selection criteria and prioritization remain necessary.

### 5.2. Transition-Pair Coverage

Transition-pair coverage requires every feasible consecutive transition pair to appear in at least one path.

For example, `T1 → T2` and `T2 → T6` are two distinct pairs. A suite running only `T1 → T2` covers both T1 and T2 yet does not cover the pair `T2 → T6`.

This criterion often reveals bugs dependent on state right after an action, such as updating payment status properly while the preparation step fails to receive the right data.

### 5.3. Length-k Path Coverage

With k equal to 2, the team tests sequences of two consecutive transitions. With k equal to 3, sequences of three consecutive transitions are checked. As k increases, the number of sequences to consider grows rapidly.

Do not confuse covering all sub-sequences of length k with covering all end-to-end paths up to length k. Document the exact definition used in the project or tool so reports remain verifiable.

## 6. Bounded Path Generation Algorithms

There are multiple ways to traverse a model to generate paths. Choice depends on model size, coverage criteria, and test prioritization.

### 6.1. Breadth-First Search (BFS)

BFS expands paths in increasing order of length. Shorter paths are found first.

Suitable when:

- Finding the shortest path to a state or transition.
- Covering transitions with low setup cost.
- Clear step bounds are needed.
- The model is small enough to store the path queue.

Its strength is easy length control and finding shortest paths in unweighted models. Its weakness is high memory usage when branching is large.

### 6.2. Bounded Depth-First Search (Bounded DFS)

DFS explores deeply down one branch first, stopping when the length bound is reached.

Suitable when:

- Exploring long sequences within bounds.
- Testing deep branches or paths reaching terminal states.
- Loops can be controlled via counters or appropriate visited-state sets.

DFS finds long paths quickly, but branch ordering strongly affects outcomes. Using DFS with a single fixed order may under-prioritize certain branches. Combine with risk-based ordering or iterative deepening.

### 6.3. Iterative Deepening

This approach runs searches with small bounds first, then increases gradually:

- Iteration 1: at most 1 transition.
- Iteration 2: at most 2 transitions.
- Iteration 3: at most 3 transitions.
- Continue up to the selected bound.

This provides early results at short lengths and expands gradually as needed. However, short paths may be revisited multiple times. For large models, weigh computational cost.

### 6.4. Coverage-Targeted Path Generation

Instead of generating all paths, pick an uncovered target and find the shortest or risk-appropriate path to reach it.

Example:

1. List uncovered transitions.
2. Find a path from the initial state to the transition's source state.
3. Produce data satisfying guards.
4. Execute the target transition.
5. Mark the transition as covered.
6. Pick the next target.

This typically produces fewer tests than generating all paths in large models. However, if the goal is transition-pair coverage, you must find paths containing the exact pair to check, not merely hitting each transition separately.

## 7. Handling Loops and Cycles

Loops are a major driver of path growth. One state can be visited multiple times, or the model can contain multi-state cycles.

Ways to control them:

- Set a maximum iteration count per loop.
- Set a maximum visit count per state.
- Use counters inside the model state.
- Stop at terminal states or states with no remaining uncovered targets.
- Pick representative iteration counts by risk.
- Generate dedicated tests for exceeding the iteration limit.

### 7.1. Iteration Counts Typically Checked

For a retry loop limited to two attempts, you can pick:

| Iteration Level | Objective |
|---|---|
| 0 times | Workflow works without needing retry |
| 1 time | Normal retry works |
| 2 times | Retry right at the limit is still allowed |
| 3 times | Exceeding the limit is rejected or routed per rules |

These levels must rely on actual limits. If the system allows unlimited repetitions and the team selects only 0, 1, and 2 to test, note clearly that these are representative levels rather than proof that all counts work.

### 7.2. Avoid Cutting Loops in Ways That Hide Critical Bugs

A bound that is too low can miss bugs that surface only after multiple retries, such as counter overflow, malformed history growth, or resources failing to release on the final iteration.

Consider:

- Are there known defects associated with high iteration counts?
- Does the counter have data-type limits?
- Does each iteration create records or side effects?
- Is there an increasing wait time or backoff policy?
- Does behavior on the last iteration differ from earlier ones?

If risks exist, add dedicated tests for high iteration counts or counter bounds. You do not need to lengthen every path just to test a loop; create focused tests targeting that loop.

## 8. Checking Path Feasibility

A transition sequence that connects graphically is not guaranteed to be executable. Guards, data, and business constraints can make a path infeasible.

For instance, path `T1 → T2 → T4` might connect states in a simplified diagram, yet T4 requires Pending Payment while T2 already moved the order to Paid. That path is invalid per guards and source states.

Before generating a test case, verify:

- The target state of each step matches the source state of the next step.
- Every transition's guard can be satisfied.
- Data produced by a prior action suffices for the next step.
- Business constraints are not violated.
- Events can occur in that order.
- Necessary resources remain available.
- Actor permissions remain valid at each step.

### 8.1. Data-Dependent Guards

A guard can depend on amount, permissions, retry count, deadline, or external service state. When generating paths, determine corresponding data values.

For example, traversing T2 requires a verified transaction with sufficient funds. Traversing T3 requires no result yet and the retry counter within limits. The two branches may require different fixtures.

If a path generator considers only states without guards, it may produce unexecutable sequences. Add constraints or run post-generation feasibility checks.

### 8.2. States Must Include Data Variables When They Affect Behavior

If two visits to the same state carry different retry counters, they may not be behaviorally equivalent. Example:

- Pending Payment with `retryCount = 0`.
- Pending Payment with `retryCount = 2`.

Both share the same state label, yet T3's guard evaluates differently. The model must represent data variables that influence behavior, or distinguish them as separate abstract states.

Do not put every data field into the model state. Include only variables that alter transitions, guards, or outcomes to check.

## 9. Reducing Path Counts While Preserving Coverage Goals

After generating bounded paths, there may still be too many test cases. Reduce the set by removing duplicates and picking paths contributing multiple coverage targets.

### 9.1. Eliminating Duplicate Paths

Two paths with identical Transition ID sequences typically need only one representative for transition coverage if data and conditions are equivalent. However, if they use different data or roles to test guards, both test cases may be required.

Do not delete tests merely because their state sequences match. Two paths may take different transitions to reach the same state or produce different data.

### 9.2. Merging Equivalent States with Justification

States may be abstracted or merged if they share identical behavior for the test scope. For instance, two error states might be grouped into "Cannot Continue" for a UI objective.

Merge only when:

- Relevant transitions are identical.
- Guards and actions have equivalent meaning.
- Observable results to verify are the same.
- Merging does not obscure business differences or risks.

If states differ in permissions, data, deadlines, or next actions, do not merge them solely to shrink path counts.

### 9.3. Eliminating Subsumed Paths

A longer path can cover more transitions or transition pairs than a shorter path. You may prioritize longer paths if they cover multiple targets without excessively raising execution cost.

However, a long path does not always replace a short one. A defect can be masked by state or data altered in earlier steps. Short paths help isolate bugs; long paths verify workflow integration. Keep both if they serve distinct objectives.

### 9.4. Avoid Collapsing States by Label Alone

During search, an algorithm may reach the same state via different paths. Simply recording visited states and skipping subsequent encounters can drop transition pairs or history that must be checked.

For example, Pending Payment can be reached from T1 or from loop T3. Subsequent transitions share the same source state, yet the before–after transition pairs differ. If transition-pair coverage is the goal, track the prior transition or achieved coverage targets, not just current state.

## 10. Prioritizing Paths by Risk

When not all bounded paths can run, prioritize by risk and coverage value.

Factors to use:

- Impact if a transition fails.
- Likelihood of defects.
- Number of affected users or workflows.
- Financial or data impact.
- Security and access-control criticality.
- Integration complexity.
- Defect history.
- Feature newness.
- Recoverability upon failure.

Grouping approach:

| Priority | Characteristics | Path Selection Strategy |
|---|---|---|
| High | Payments, authorization, critical data, irreversible state changes | Cover success, rejection, and error branches; test key transition pairs |
| Medium | Recoverable main flows, limited impact | Cover transitions and common branches |
| Low | Low-risk behaviors, easily recoverable | Pick representatives per basic coverage criteria |

A path can be prioritized because it covers multiple uncovered goals. Selection scores can weigh risk and newly covered goals, provided the team agrees on the formula.

### 10.1. Choosing Paths That Cover Multiple Goals

Suppose uncovered targets remain: T2, T3, pair `T3→T2`, and pair `T6→T7`. One path `T1→T3→T2→T6→T7` can cover all four targets in a single run.

However, if that path requires hard-to-prepare data or creates irreversible external effects, split it into two shorter tests. Optimizing test count must not increase data risk or make bugs harder to localize.

## 11. Turning Model Paths into Test Cases

Each selected path must become a test case with concrete data and expected results.

Conversion steps:

1. **Assign Path ID:** give a stable identifier to the path.
2. **Record start state:** define data and how to set up the initial state.
3. **List Transition IDs:** write transitions in exact order.
4. **Define guards:** describe data needed for guards to pass or fail.
5. **Prepare data:** create appropriate accounts, orders, transactions, permissions, and resources.
6. **Describe actions:** record user operations, API calls, or events sent.
7. **Verify each step:** check state and effects after each key transition.
8. **Verify final state:** check final outcome, data, and history.
9. **Record evidence:** save responses, transaction IDs, logs, or observed data.
10. **Trace:** link the test case to requirements, states, and transitions in the model.

### 11.1. Path-Based Test Case Template

| Field | Content |
|---|---|
| Test case ID | Test case identifier |
| Path ID | Path identifier in model |
| Requirement ID | Source requirement |
| Initial state | State before first step |
| Transition sequence | Sequence of Transition IDs |
| Path length | Number of transitions |
| Guard data | Data required for each guard |
| Preconditions | Accounts, permissions, config, and resources |
| Execution steps | Sequence of operations or events |
| Step-by-step results | State and effects after transitions |
| Final result | Final state and data to verify |
| Evidence | Logs, APIs, history, records |
| Cleanup | How to restore data for subsequent runs |

### 11.2. Example Test Case for a Retry Path

**TC-PATH-04 — Payment succeeds after two re-checks**

- **Path ID:** P4.
- **Related requirements:** Order payment is confirmed when transaction is valid; system allows up to two re-checks while outcome is pending.
- **Start state:** Pending Payment after order creation.
- **Transition sequence:** `T3 → T3 → T2`.
- **Path length:** 3 transitions in the payment-check segment; 4 total if counting from Draft and including T1.
- **Preconditions:** Order unpaid; transaction returns no result on first two checks; transaction confirmed successful on subsequent check.
- **Data:** Unique order code; valid transaction; initial check counter equal to 0.
- **Execution steps:**
  1. From Pending Payment, trigger the check event and receive no result yet.
  2. Trigger the second check event and receive no result yet.
  3. Update the test payment service to return a verified transaction with sufficient funds.
  4. Trigger the next check event per model.
- **Expected result:** First two checks keep the order in Pending Payment; valid confirmation transitions the order to Paid; transaction is recorded once; counter and history accurately reflect check counts.
- **Evidence:** Executed Transition IDs, responses for each check, order state, and payment record.

This example assumes the model allows another check after two pending outcomes. If actual rules transition to Expired immediately after the second attempt, adjust the path and expected results.

## 12. Controlling State and Data Between Tests

Long paths often mutate significant data. If tests are not isolated, one run can affect the next.

Determine:

- Whether initial state is created fresh or restored from a fixture.
- Whether data can be reused or requires new IDs.
- Which resources are reserved or consumed.
- Which actions cannot be rolled back directly.
- How to clean up data after verification.
- Whether state must be re-checked from an authoritative data source between steps.

For paths involving payments, notifications, or inventory changes, use appropriate simulators or test environments. Do not run tests with real financial impact on real data without approved controls.

### 12.1. Verifying Intermediate States

Do not verify only the final state. If a path includes `T1 → T2 → T6`, verify:

- After T1, order is Pending Payment.
- After T2, order is Paid.
- After T6, order is Preparing.

Checking only the final state Preparing can allow a bug in an intermediate transition to be masked by a later action or out-of-band data modification.

### 12.2. Recovery After Test Failure

If a step midway through a path fails, know how to handle data:

- Stop the path at the failing step.
- Record state and evidence at the stopping point.
- Do not proceed to later steps if preconditions no longer hold.
- Clean up data per policy.
- Retain records needed for defect analysis.
- Create a fresh initial state for the next run.

Do not keep executing subsequent steps merely to finish the path once actual state diverges from the model.

## 13. Handling Asynchronous Events and Multiple Event Orders

Some models lack a fixed event order. For instance, payment notification and timeout may arrive close together; a delivery event might arrive before or after the UI refreshes.

Different event orders can produce different states. Model meaningful orders and bound interleavings.

Example:

- `PaymentConfirmed` arrives before `Timeout`.
- `Timeout` arrives before `PaymentConfirmed`.
- Both arrive nearly simultaneously.
- `PaymentConfirmed` is delivered repeatedly.
- Callback arrives after the order has been cancelled.

There is no need to generate every permutation when many events exist. Prioritize orders that can alter business outcomes or create conflicting states. For concurrent cases, control synchronization so tests remain reproducible.

### 13.1. Bounding Event Orderings

You can limit the number of interleaved events or check only risky order pairs. For example, if only two events can race to update payment status, test both orderings and the concurrent case.

Bounds must be recorded in test scope. If other orderings were untested, do not conclude that all interleavings are safe.

## 14. Tracking Coverage of the Path Set

Reports should state coverage criteria, generation bounds, and achieved goals clearly.

Metrics you can track:

- **State coverage:** feasible states visited divided by total feasible states in scope.
- **Transition coverage:** feasible transitions executed divided by total feasible transitions.
- **Transition-pair coverage:** feasible transition pairs checked divided by total feasible pairs.
- **Bounded path coverage:** feasible paths in the target set with representative tests divided by total feasible paths within chosen bounds.
- **Loop coverage:** target iteration counts checked divided by total target iteration counts.
- **Risk-path coverage:** high-risk paths checked divided by total high-risk paths in scope.

General formula:

\[
\text{Coverage} =
\frac{\text{Covered Targets}}
{\text{Total Feasible Targets in Scope}}
\times 100\%
\]

The denominator must be derived from the model, guards, and agreed bounds. Infeasible paths must be logged separately with reasons, never dropped silently to inflate percentages.

### 14.1. Reporting Design and Execution Separately

- **Design coverage:** paths that have test cases and planned data.
- **Execution coverage:** paths that have been run and have evidence.
- **Pass rate:** executed test cases meeting expected results.

A Failed test case may still have covered transitions or paths upon execution. A Blocked test case may belong to design coverage yet not execution coverage. Report these three facets separately.

### 14.2. Recording What Bounds Excluded

When setting path bounds, record:

- Length bound and counting convention.
- Loop iteration bound.
- States or transitions pruned from scope.
- Important paths longer than the bound.
- Uncovered risks.
- Rationale for choosing the bound.
- Scope approver if required by process.

This helps reviewers understand why certain sequences are absent and evaluate whether the bounds are appropriate.

## 15. Bounded Path Generation and Selection Process

You can apply the following process:

1. **Define goals:** select states, transitions, transition pairs, loops, or risky paths to verify.
2. **Build the model:** define states, events, guards, actions, initial states, and terminal states.
3. **Validate model correctness:** cross-check against requirements and business rules.
4. **Define bounds:** choose maximum length, loop counts, state visit limits, or time limits.
5. **Determine feasibility:** apply guards, data constraints, and event ordering.
6. **Generate paths:** use BFS, bounded DFS, iterative deepening, or coverage-targeted generation.
7. **Filter paths:** remove infeasible sequences, duplicates, or paths contributing no new targets.
8. **Prioritize by risk:** retain high-impact paths, error branches, and paths covering multiple new targets.
9. **Turn into test cases:** prepare data, execution steps, and expected results.
10. **Execute and verify:** check intermediate states, final states, and side effects.
11. **Measure coverage:** compute per selected criteria, reporting design, execution, and Pass separately.
12. **Review bounds:** check whether pruned paths carry significant risk and adjust when needed.

### 15.1. Checklist Before Locking the Path Set

- Does the model have clear initial states and transitions?
- Are guards and data conditions described?
- Is length counted by transitions or states?
- Do loops have bounds or stopping criteria?
- Do bounds preserve important business paths?
- Are generated paths feasible per guards and data?
- Were any targets lost by collapsing states or removing duplicate paths?
- Have important success, rejection, and error branches been considered?
- Do test cases verify intermediate states?
- Is there a safe data reset and cleanup approach?
- Does the report state what was excluded by bounds?

## 16. Common Pitfalls

**Picking bounds solely to cut test count:** Bounds that are too low can drop completion flows or long error branches. Define coverage goals before choosing bounds.

**Confusing path length with state count:** This skews search scope and reporting. Standardize on counting transitions.

**Ignoring loops:** Cyclic models can yield infinite sequences if unbounded. Set iteration counts and test meaningful levels.

**Generating paths by graph alone:** Sequences may connect graphically while guards are unsatisfiable or data cannot exist. Check feasibility.

**Collapsing every visit to the same state:** Transition history can affect transition pairs, counters, or permissions. Retain sufficient information for the active coverage criterion.

**Checking only the final state:** Bugs at intermediate steps may be masked. Verify key states and actions after each transition.

**Keeping too many equivalent paths:** Repeating identical goals raises execution cost. Filter by coverage contribution while keeping meaningful data or guard differences.

**Dropping long paths silently:** Teams may miss critical risks unknown to reviewers. Store bounds and out-of-scope portions.

**Equating transition coverage with path coverage:** Every transition may be checked individually while sequence combinations remain untested. Choose the right criterion.

**Failing to control data between runs:** One path may lock resources or mutate shared state. Reset or isolate data before each run.

**Continuing after actual state diverges from the model:** Later steps can produce false failures or unintended effects. Stop, save evidence, and restore data per procedure.

## Conclusion

Bounded path generation helps model-based testing control the number of behavioral sequences in systems with many branches and loops. Designers need to define coverage criteria, length conventions, loop bounds, guards, and constraints; generate paths using an appropriate algorithm; check feasibility; and select high-value paths based on risk. When test cases verify intermediate states, final states, and data effects while clearly reporting bounded exclusions, teams can lower testing cost while knowing their exact coverage scope.
