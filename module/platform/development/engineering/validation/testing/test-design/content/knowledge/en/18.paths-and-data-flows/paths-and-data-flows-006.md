# Def-Use Pairs and Choosing Data-Checking Paths

A bug can arise not because an individual statement is wrong, but because a value created at one step is misused at another step. For instance, the system computes `discountRate`, another processing branch overwrites that variable, and then the invoicing step mistakenly uses the stale value. Testing individual features in isolation may miss the defect if tests never traverse the exact sequence where data is created and consumed.

Data-flow testing focuses on where a variable or data field is defined and where that value is used. A **def-use pair** links a definition with a use capable of receiving that definition's value along a path without an intervening redefinition. From these pairs, testers select paths and input data to verify data propagation, transformation, and consumption.

In **VALIDATION_TESTING_TEST_DESIGN**, the objective is converting business rules into test cases with clear inputs, expected results, and traceability. Def-use testing complements this by pinpointing which values must be produced, which conditions keep a value alive along the path, and where outcomes must be observed. This article explains definition/use concepts, data-coverage criteria, and risk-based selection of feasible paths.

## 1. What is data-flow analysis?

Data-flow analysis examines the lifecycle of values in a program or process: where values are created, where they can be modified or invalidated, and where they are read or used to make decisions.

For example, when creating an order:

1. System reads the list of products and quantities.
2. Computes item subtotal.
3. Determines discount rate by customer tier.
4. Computes discount amount.
5. Computes payable amount.
6. Persists invoice and returns result.

A test checking only that the API returns HTTP 200 may not verify that data traversed the right steps. Tests must verify the payable amount matches inputs and policy while exercising paths that trigger key data definitions and uses.

### 1.1. Core concepts

| Concept | Meaning | Example |
|---|---|---|
| Definition (def) | An operation creating or assigning a value to a variable/field | `total = sum(items)` |
| Use | An operation reading or using a defined value | `payable = total - discount` |
| Computational use (c-use) | Using a value in a calculation, expression, or output | `discount = total * rate` |
| Predicate use (p-use) | Using a value in a condition deciding control flow | `if total >= threshold` |
| Kill / redefine | Old value ceases to be the active definition after reassignment or invalidation in the model | `rate = memberRate` overwrites `rate = 0` |
| Def-clear path | Path from a def to a use where the variable is not redefined in between | `rate = 0` reaching calculation when member branch does not overwrite `rate` |
| Def-use pair (DU pair) | Pair of a def and a use where the def can supply its value to the use via a def-clear path | `rate = memberRate` → `discount = total * rate` |
| DU path | A specific path from def to use with no intervening variable redefinition | Path through member branch and qualifying threshold |

A variable can have multiple definitions and multiple uses. One def can reach multiple uses; one use can receive values from multiple defs depending on branches. Therefore, merely counting variable occurrences in code is insufficient to assess data-flow coverage.

### 1.2. Where can definitions occur?

A definition commonly occurs when:

- Assigning a new value: `status = "PENDING"`.
- Initializing a variable: `retryCount = 0`.
- Receiving parameters or input data: function receives `customerId` from request.
- Reading results from a function or service: `paymentResult = gateway.charge(...)`.
- Receiving return values or parsed data: `profile = parse(response)`.
- Updating a field or data-structure element: `order.total = calculatedTotal`.
- Incrementing/decrementing a variable: `retryCount = retryCount + 1` both reads the old value and creates a new definition.

During analysis, clarify variable scope, object lifecycle, fields, and effects of called functions. A function can mutate variables by reference or update shared fields; ignoring side effects yields an incomplete def/use inventory.

### 1.3. Uses: c-use and p-use

**C-use** occurs when a value participates in a calculation, is returned, written out, or passed to a function. Example: `payable = total - discount` uses both `total` and `discount`.

**P-use** occurs when a value is used in a conditional expression deciding a branch or path. Example: `if accountActive` uses `accountActive` to pick the processing branch. In a control flow graph, p-uses are typically attached to outgoing edges of a decision node because true/false results determine which edge is taken.

A value can participate in both c-uses and p-uses. For instance, `total` is compared against a threshold and then used in calculating the payable amount.

## 2. Def-use pairs and def-clear paths

A def-use pair for variable `x` consists of a definition point `d` and a use point `u` when a path exists from `d` to `u` along which `x` is not redefined. That path is called a def-clear path for `x`.

Example:

```text
1  rate = 0
2  if isMember:
3      rate = memberRate
4  discount = total * rate
```

There are two definitions for `rate`:

- D1 at line 1: `rate = 0`.
- D2 at line 3: `rate = memberRate`.

Use U1 at line 4: calculation `total * rate`.

Possible DU pairs:

- D1 → U1 along path `isMember = false`, because no reassignment of `rate` occurs before use.
- D2 → U1 along path `isMember = true`, because line 3's definition supplies the value to the calculation.

There is no DU pair D1 → U1 on path `isMember = true`, because D2 overwrote the initial value before U1 consumed it.

### 2.1. Why inspect paths?

Knowing a definition and a use exist in code does not prove the definition's value can actually reach the use. Conditional branches, reassignments, loops, exceptions, and function calls can block or alter data flow.

When identifying a DU pair, check:

- Does a control path exist from def to use?
- Can conditions along the path hold simultaneously?
- Is the variable reassigned, reset, or altered via side effects in between?
- Does the use actually read that definition's value within the analyzed scope?
- Can the path be executed in the test environment?

A pair lacking a feasible def-clear path should not be counted as a missing test. Document the infeasibility reason and review the model or code analysis if needed.

### 2.2. DU pairs differ from input/output pairs

A def-use pair is a relationship within program data flow. Test cases still need inputs and expected results at the business-contract level. Do not confuse a DU pair with an arbitrary input/output data pair chosen by a tester.

For example, `customerType` is defined from a request and used in a discount-eligibility condition. Tests may verify members and guests, yet to prove the DU pair, the team must ensure the corresponding path actually uses that value at the decision and the output reflects the exact rule.

## 3. Control flow graphs and data flow graphs

Identifying DU pairs usually starts with a Control Flow Graph (CFG). Nodes represent statements or blocks; edges represent possible transfers between nodes. Next, annotate definitions and uses of each variable onto appropriate nodes or edges to form a data-flow view.

Discount-calculation pseudocode example:

```text
1  total = sum(items)
2  rate = 0
3  if customerType == MEMBER:
4      if total >= threshold:
5          rate = memberRate
6  discount = total * rate
7  payable = total - discount
8  return payable
```

Key data points:

| Variable | Definition | Use | Use type |
|---|---|---|---|
| `items` | Function input | Line 1 | c-use when summing |
| `total` | Line 1 | Lines 4, 6, 7 | p-use at line 4; c-use at lines 6 and 7 |
| `customerType` | Function input | Line 3 | p-use |
| `rate` | Line 2 and line 5 | Line 6 | c-use |
| `memberRate` | Input/config | Line 5 | c-use to create new definition for `rate` |
| `discount` | Line 6 | Line 7 | c-use |
| `payable` | Line 7 | Line 8 | c-use when returning result |

Simplified diagram:

```mermaid
flowchart TD
    A[1: total = sum of items] --> B[2: rate = 0]
    B --> C{3: customerType = MEMBER?}
    C -- No --> F[6: discount = total * rate]
    C -- Yes --> D{4: total >= threshold?}
    D -- No --> F
    D -- Yes --> E[5: rate = memberRate]
    E --> F
    F --> G[7: payable = total - discount]
    G --> H[8: return payable]
```

On the member-but-below-threshold branch, `rate` still uses the default definition at line 2. On the member-and-above-threshold branch, line 5's definition replaces the default before line 6 uses `rate`.

## 4. Data-flow coverage criteria

Data-flow coverage criteria vary in how strictly definitions and uses must be connected.

| Criterion | Coverage requirement | Check question |
|---|---|---|
| All-definitions (all-defs) | Each definition able to reach at least one use must be covered at least once | Is every created value used on at least one path? |
| All-uses | Every feasible DU pair from a definition to a use must be covered | Is each definition tested at every use that can receive its value? |
| All c-uses / some p-uses | For each definition, cover c-uses; if no c-use exists, cover at least one p-use per criterion | Are values verified at calculation/output points? |
| All p-uses / some c-uses | For each definition, cover p-uses; if no p-use exists, cover at least one c-use | Are values verified at decision conditions? |
| All DU-paths | Cover every feasible def-clear path from each definition to each relevant use | Are there distinct paths carrying the same definition to a use not yet tested? |

Terminology and implementation details can vary across documents or tools. Teams should state the coverage definition used, function/module scope, handling of globals, and infeasible conditions.

### 4.1. All-definitions

All-defs requires each definition to be executed and its value used at least once. This criterion helps spot unused definitions or paths where values are never consumed.

In the example above, at least one test must go through a non-qualifying branch so `rate = 0` is used, and one test through the qualifying branch so `rate = memberRate` is used. Running only the qualifying member test fails to prove line 2's default definition reaches line 6.

### 4.2. All-uses

All-uses requires every feasible DU pair to be tested. If one definition can reach multiple distinct uses, the test suite must cover those relationships. This criterion is stronger than all-defs because a definition might be tested at one site while untested at another.

For example, `total` is used in the threshold condition, discount calculation, and payable calculation. All-uses requires testing pairs from `total = sum(items)` to each feasible use, not just confirming `total` was used once.

### 4.3. All c-uses and all p-uses

These criteria separate places where values participate in computations from places where values govern branching. If a variable is only used in conditions, p-use coverage may matter more than c-use. If a variable is used in multiple calculations, check the c-uses that can receive values from each definition.

When a definition has both c-uses and p-uses, all-uses generally examines both. When using "all c-uses/some p-uses" or "all p-uses/some c-uses", document how cases where one use type is absent are handled.

### 4.4. All DU-paths

All DU-paths requires covering every feasible def-clear path from a definition to its corresponding use. This is stronger than all-uses because a single DU pair can have multiple distinct paths.

With loops, recursion, or many branches, path counts can grow huge or unbounded. In practice, teams can limit path length, limit iteration counts, or pick paths by risk. When bounded, report explicitly as *bounded DU-path coverage*, not full all-DU-paths.

## 5. Example: building DU pairs and selecting paths

Returning to the discount-calculation pseudocode:

```text
1  total = sum(items)
2  rate = 0
3  if customerType == MEMBER:
4      if total >= threshold:
5          rate = memberRate
6  discount = total * rate
7  payable = total - discount
8  return payable
```

Representative DU pairs:

| Variable | Definition | Use | Path condition |
|---|---|---|---|
| `total` | Line 1 | Line 4 (p-use) | Reach threshold decision |
| `total` | Line 1 | Line 6 (c-use) | Reach discount calculation without reassigning `total` |
| `total` | Line 1 | Line 7 (c-use) | Reach payable calculation |
| `rate` | Line 2 | Line 6 (c-use) | `customerType != MEMBER` or member with `total < threshold` |
| `rate` | Line 5 | Line 6 (c-use) | Member and `total >= threshold` |
| `discount` | Line 6 | Line 7 (c-use) | Reach payable calculation |
| `payable` | Line 7 | Line 8 (c-use) | Reach return statement |

Representative paths and data:

| Test ID | customerType | total | threshold | memberRate | Main path | Expected result |
|---|---|---:|---:|---:|---|---|
| DF-01 | GUEST | 600,000 | 500,000 | 10% | Definition `rate = 0` reaches use at line 6 | `discount = 0`, `payable = 600,000` |
| DF-02 | MEMBER | 400,000 | 500,000 | 10% | Member branch true, threshold false; default `rate` reaches line 6 | `discount = 0`, `payable = 400,000` |
| DF-03 | MEMBER | 600,000 | 500,000 | 10% | Definition `rate = memberRate` at line 5 reaches use at line 6 | `discount = 60,000`, `payable = 540,000` |

These three tests illustrate key paths for the two definitions of `rate`. DF-01 and DF-02 both cover the DU pair from line 2 to line 6, yet follow two different paths; DF-03 covers the DU pair from line 5 to line 6. Under all-DU-paths, both def-clear paths from line 2 to line 6 must be considered; one test for that DU pair is insufficient.

The numbers are illustrative data. In real tests, verify rounding rules, currency units, taxes, and other promotion rules.

## 6. Selecting feasible paths

A path can exist in the CFG yet be impossible to execute with any valid input because conditions along the path contradict one another. For instance, the same variable cannot simultaneously satisfy `age < 18` and `age >= 18` at the same point without redefinition.

When selecting paths, examine:

- **Control conditions:** can all branches along the path hold together?
- **Data constraints:** do values fall within valid, consistent domains?
- **Intervening definitions:** is the variable reassigned before the use?
- **State and history:** can the object reach the required state through valid flows?
- **External effects:** can dependent services or data create stable test conditions?
- **Observability:** can the use be verified via outputs, APIs, business data, or suitable evidence?

Do not construct fixtures by directly mutating internal state if doing so breaks invariants under test. If testing corrupted data or inconsistent state is required, label it clearly as an integrity test and use controlled data preparation.

### 6.1. Feasible paths vs. infeasible paths

| Path type | Indicator | Action |
|---|---|---|
| Feasible | Valid inputs and preconditions exist to traverse all branches | Create test with representative data and expected result |
| Infeasible due to contradicting conditions | Predicates along the path cannot all hold | Record constraints, exclude from feasible denominator, and review code/model |
| Infeasible due to unreachable state | No valid event sequence leads to the source state | Verify state model and requirements; do not fabricate states |
| Unavailable due to environment | External dependency cannot be provisioned in current environment | Use stub/sandbox or document environment limitation |
| Possible via bad data | Occurs only with inconsistent payloads, migrations, or storage | Create separate negative/integrity test if in scope |

### 6.2. Risk-based path prioritization

When DU path counts are large, prioritize paths involving:

- Financial data, balances, prices, taxes, and discounts.
- Authorization, account statuses, and sensitive data.
- Values passed across many functions, modules, or services.
- Variables with multiple definitions, multiple overwrite branches, or multiple uses.
- Boundary conditions, error branches, retries, and asynchronous processing.
- Defect history or frequently modified code areas.

Paths with many reassignment points or alias dependencies merit attention because wrong values are easily consumed. Balance coverage rigor with test maintainability and defect impact.

## 7. Common data-flow defects

Def-use analysis helps reveal anomalous patterns in a value's lifecycle:

| Anomaly pattern | Description | Risk / what to check |
|---|---|---|
| Use before definition | Value is read before a valid definition exists | Uninitialized value or indeterminate data |
| Definition not used | Value is assigned yet never used | Redundant calculation, skipped step, or dead branch |
| Redefinition before use | Value is overwritten before expected use reads it | Wrong value used or previous data lost |
| Wrong reaching definition | Use receives value from a different definition than intended by rule | Wrong branch, misconfiguration, or cross-request data leak |
| Stale value | Use reads old value after data source changed | Unrefreshed cache or state |
| Inconsistent alias update | Same data accessed via multiple references with inconsistent updates | Wrong results when objects, collections, or shared state mutate |
| Missing propagation | New value is not forwarded to next module or service | Downstream system uses old data or missing field |

Not every unused definition is a bug; it may be defensive code, config-gated branches, or logging variables. Cross-check requirements and code scope before concluding.

### 7.1. Global variables, aliases, and object fields

With simple local variables, tracking definitions/uses is straightforward. With objects, collections, pointers, globals, or shared fields, a function call can alter data without an explicit assignment visible at the call site.

Example:

```text
order = loadOrder(orderId)
applyPromotion(order)
payable = order.total - order.discount
```

`applyPromotion(order)` may update `order.discount`. When analyzing, treat the function call as a potential definition or kill site for that field if allowed by the function contract. Ignoring side effects can mislead tests into assuming `discount` kept its old value.

In cross-service testing, trace data across requests, messages, databases, and responses. Use correlation IDs to confirm which value created at the source system was consumed at the target system.

## 8. Designing test cases from DU pairs

A data-flow test should describe both the path and business outcome. The following structure can be used:

| Component | Content |
|---|---|
| Test ID | Unique identifier |
| Requirement / rule ID | Business rule to verify |
| Variable / field | Tracked variable or data field |
| Definition ID | Point where value is created or assigned |
| Use ID | Point where value is read or consumed |
| DU path | Def-clear path from definition to use |
| Preconditions | Initial state, actor, data, and configuration |
| Input | Concrete values triggering the path |
| Expected result | Output or business state that must hold |
| Evidence | Response, invoice, persisted data, events, or trace |

### 8.1. Choosing business-meaningful assertions

Prefer verifying public outcomes like payable amounts, order status, invoice contents, or handoff payloads. Reading internal variables directly in every test is unnecessary. Instrumentation or coverage reports can confirm the path while assertions verify observable behavior.

If a variable has multiple uses, identify which uses can affect business outcomes. One test may need multiple observation points: post-calculation value, persisted data, and values forwarded downstream.

### 8.2. Negative tests and anomalous data

Data-flow testing does not examine valid paths alone. Consider:

- Missing inputs leaving variables undefined as expected.
- Null or empty values entering calculations.
- A branch skipping a required assignment.
- Helper functions overwriting data before use.
- A second request inadvertently reusing state from the prior request.
- Unvalidated data from external services entering uses.

Expected results may be rejection, contract-defined defaults, preserving existing data, or entering an error state. Never assume the system defaults to `0`, `false`, or empty strings unless specified by requirements.

## 9. Combining def-use with other test design techniques

Def-use pairs express relationships between where data is created and where it is used. Black-box techniques help pick meaningful inputs and expected results.

| Technique | How to combine with def-use |
|---|---|
| Equivalence partitioning | Pick representatives for value classes entering definitions and consumed across branches |
| Boundary value analysis | Pick values just before, at, and just after thresholds to trigger p-uses and verify values passed to c-uses |
| Decision tables | Identify condition combinations triggering distinct definitions and matching uses |
| State transition | Create event sequences where a definition in an earlier state flows to a use in a later state |
| Pairwise/t-way | Reduce parameter combinations while keeping key constraints and DU paths |
| Risk-based testing | Prioritize variables with financial/security impact, frequent overwrites, or multiple uses |

For example, if `discountRate` depends on `customerType` and `total`, use decision tables to choose valid combinations, boundary values to test `total`, and data-flow coverage to verify `discountRate` definitions reach the `discount` calculation.

## 10. Workflow for selecting paths and test data

1. **Identify rules and scope:** select high-risk features or data flows; link requirements and acceptance criteria.
2. **List critical variables/fields:** include inputs, derived variables, object fields, return values, and integration payloads.
3. **Locate definitions and uses:** classify c-uses, p-uses, reassignments, and side effects.
4. **Build CFG/data-flow view:** identify nodes, edges, branches, and where variables are created or read.
5. **Construct DU pairs:** connect each definition to uses reachable along def-clear paths.
6. **Verify feasibility:** solve path conditions, states, data constraints, and environment dependencies.
7. **Select coverage criteria:** all-defs, all-uses, c-use/p-use, or all-DU-paths/bounded DU-paths by risk.
8. **Choose input data:** use equivalence partitioning, boundary values, decision tables, or state sequences to trigger paths.
9. **Write expected results and evidence:** verify business outcomes, persisted data, and related side effects.
10. **Execute, inspect coverage, and supplement:** confirm target DU pairs/paths executed; log infeasible or out-of-scope paths.
11. **Trace and maintain:** link requirements, variables, definitions, uses, test IDs, and run outcomes; update when code or rules change.

## 11. Example traceability table for discount calculation

| Requirement | Variable | Definition | Use | Test ID | Evidence |
|---|---|---|---|---|---|
| REQ-DIS-01: Ineligible customers receive no discount | `rate` | Line 2: `rate = 0` | Line 6: compute discount | DF-01, DF-02 | Totals and invoice |
| REQ-DIS-02: Members meeting threshold receive discount | `rate` | Line 5: `rate = memberRate` | Line 6: compute discount | DF-03 | Discount amount on invoice |
| REQ-DIS-03: Input subtotal is used consistently | `total` | Line 1: `total = sum(items)` | Lines 4, 6, 7 | DF-01, DF-02, DF-03 | Line totals, discount, and payable |
| REQ-DIS-04: Payable amount is returned | `payable` | Line 7: `payable = total - discount` | Line 8: return | DF-01, DF-02, DF-03 | API response |

Code line numbers are references only for this example. In real projects, use stable model-element IDs or versioned/commit-pinned source locations rather than raw line numbers, which shift as code evolves.

## 12. Common mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Merely counting variable reads and writes | Unknown which definition actually reaches which use | Construct DU pairs and def-clear paths |
| Ignoring p-uses | Fails to test whether data steers branches accurately | Record predicate uses on decision edges |
| Ignoring reassignments | Attributes use to the wrong older definition | Check all intervening redefinitions/kills along paths |
| Selecting infeasible paths | Contradictory test setups or unrunnable tests | Solve conditions and constraints before building tests |
| Stopping at all-defs and declaring done | A definition may remain untested at other uses | Use all-uses or DU-path coverage by risk |
| Using full path coverage on unbounded loops | Test count grows out of control | Use bounded paths and report the bound |
| Checking internal variables only | Does not prove correct business behavior | Combine coverage with output and observable-data assertions |
| Ignoring aliases or side effects | Misses values modified by helper functions | Analyze function contracts, objects, and shared state |
| Creating fixtures by breaking invariants | Tests do not reflect valid flows | Use business workflows or dedicated integrity fixtures |

## 13. Review checklist

Before finalizing a data-flow test set, check:

- Have all critical variables and fields been listed?
- Are definitions, c-uses, and p-uses classified properly?
- Have reassignments, kills, side effects, and aliases been examined?
- Does every DU pair have a feasible def-clear path?
- Have all-defs, all-uses, and all-DU-paths been distinguished?
- Do loops or oversized path sets have explicit bounds?
- Do inputs trigger the intended definitions and uses?
- Do expected results verify business behavior and data outcomes?
- Do infeasible paths have rationales and evidence?
- Do tests trace back to requirements, variables, defs/uses, and execution outcomes?

## 14. Conclusion

A def-use pair connects a definition to a use capable of receiving that value along a path without redefinition. Analyzing c-uses, p-uses, and def-clear paths reveals where data is created, where it steers branches, and where it participates in calculations. Criteria such as all-defs, all-uses, and all-DU-paths provide progressive levels of coverage for selecting appropriate tests.

When designing tests, start from key business variables and rules, build def-use pairs, verify path feasibility, and select data using black-box techniques. Every test must assert business-level expected results and collect evidence that the data path executed. This approach catches bugs involving wrong values, unintended overwrites, missing data propagation, and discrepancies across multi-step processing.
