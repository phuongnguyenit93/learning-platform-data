# Infeasible Branches and Unreachable Code

When measuring structural coverage, a report may show that a branch has never been executed. That alone is not enough to conclude the branch cannot run. Tests may lack the right input data, precondition state, required configuration, or sequence of actions. It is also possible the branch genuinely cannot occur under the input contract, or the code has no valid path from any program entry point.

Distinguishing these cases is critical. Treating every uncovered branch as infeasible can cause the team to miss defects. Forcing input data that violates the contract purely to raise coverage percentages makes tests verify unsupported scenarios. Keeping unreachable code without justification complicates the codebase and distorts quality signals.

Within `VALIDATION_TESTING_TEST_DESIGN`, this lesson explains how to distinguish an **infeasible branch** from **unreachable code**, gather evidence, assess impact on coverage metrics, and decide whether to add tests, fix logic, remove code, or record a controlled exception.

## 1. Structural Coverage and Unexecuted Branches

Structural coverage measures which parts of program structure tests executed. Depending on the tool and language, common metrics include:

- **Statement coverage:** proportion of statements executed.
- **Branch coverage:** proportion of decision branches or edges executed, typically including both true and false outcomes of conditions.
- **Condition coverage:** proportion of sub-conditions taking both true and false values.
- **Decision coverage:** proportion of overall decisions taking both true and false outcomes.
- **Path coverage:** proportion of paths through the program executed; with loops and many branches, path counts can grow rapidly or become infinite.

Example:

```python
def shipping_fee(weight, express):
    if weight <= 0:
        return None

    if express:
        return 50000

    return 20000
```

To cover both outcomes of `if express`, you need at least one case with `express=True` and one with `express=False`, while also passing the weight check. A test sending only `weight=0` exits at the first branch and never executes the shipping-speed decision.

When a branch has not executed, there are at least three possibilities:

1. **Missing test:** the branch can run with valid inputs or state, yet the test suite has not created that scenario.
2. **Infeasible branch within defined scope:** no valid combination of inputs, state, and configuration selects the branch.
3. **Unreachable code:** no valid execution path exists from defined entry points to that code segment.

A low coverage report alone does not reveal which case applies. Investigate paths and constraints before excluding a branch from scope.

## 2. Distinguishing Concepts

### Uncovered Branch

An *uncovered branch* is a branch reported as unexecuted in the measured run or test set. This is only an observation about current tests, not a conclusion about executability.

For example, a branch handling member customers may remain unexecuted simply because no valid member account was created. If a valid account can be created to reach that branch, it is a test gap.

### Infeasible Branch

An *infeasible branch* is a branch that cannot be selected given preconditions, data constraints, state, configuration, and environment within the defined scope.

Example:

```python
def classify(value):
    if value > 10:
        if value < 5:
            return "impossible"
    return "other"
```

To reach `return "impossible"`, the program must simultaneously satisfy `value > 10` and `value < 5`. No numeric value satisfies both conditions. The inner branch is infeasible for the numeric type considered.

### Unreachable Code

*Unreachable code* is a statement or code block that cannot be executed from valid program entry points within the defined configuration scope.

Example:

```python
def normalize(value):
    return value.strip()
    log_normalized(value)  # Cannot execute after return
```

The `log_normalized` statement has no execution path because the function already returned. This is unreachable code caused by control flow.

### Dead Code and Defensive Code

The term *dead code* often refers to code that cannot execute or code that no longer produces any observable effect. Clarify whether you mean an unexecutable statement, an infeasible branch, or an assignment with no effect on results.

*Defensive code* may be designed to handle bad inputs, corrupted state, or contract violations at system boundaries. Even if a path rarely appears in normal flows, it may still be necessary when data arrives from external services, imported files, or untrusted components. Never delete defensive code solely because its branch has not executed yet.

| Concept | What is known | Action to take |
|---|---|---|
| Uncovered | No test executed the branch yet | Find missing data, state, and path |
| Infeasible | No valid condition combination selects the branch in scope | Prove constraints and record coverage exception if approved |
| Unreachable | No valid path reaches the code from defined entry points | Consider removing, fixing control flow, or documenting generated/platform-specific code |
| Defensive code | May run only when contracts are violated or environment fails | Test at suitable boundaries or via targeted component tests |

## 3. Feasibility Always Depends on Scope and Assumptions

Do not call a branch "impossible" without stating under which conditions. Executability depends on:

- Entry points considered: public function, API, background job, callback, or whole program.
- Input domain: types, values, formats, and data constraints.
- Preconditions: account state, permissions, existing data, or prior steps.
- Configuration: feature flags, environment variables, customer tiers, or deployment versions.
- Environment: OS, architecture, external services, baseline data, and system permissions.
- Timing: date/time, timeouts, event ordering, or concurrency states.
- Contract: supported cases and cases that must be rejected.

For example, `if region == "EU"` might not run in a test suite using only Vietnam data. That does not make the branch infeasible if the product supports EU users. If a deployment serves only Vietnam and its release config cannot enable other regions, the branch may fall outside that configuration scope; however, verify whether the same source code is used in other deployments.

### Defining the Valid Input Domain

Before proving a branch infeasible, identify where the input domain comes from:

- Schema or API contract.
- Data types and language limits.
- Data constraints validated before calling the function.
- Approved business rules.
- States reachable through valid transitions.

If an internal function expects `age` between 18 and 65 because the caller validates it, you cannot conclude values outside that range are impossible system-wide if a public API can invoke the function without validation. Inspect all actual call paths.

### Defining Configuration and Entry Points

A branch may be infeasible in one configuration yet feasible in another. If tests run only with `FEATURE_X=false`, the feature-enabled branch stays uncovered. Define the supported configuration matrix before excluding branches.

Similarly, a function not called directly in the main flow may be invoked via plugins, reflection, dependency injection, callbacks, or event registration. Call graph analysis must account for indirect invocation mechanisms present in the actual architecture.

## 4. Proving a Branch Is Infeasible

A branch should only be recorded as infeasible when backed by reasoning grounded in conditions and input domains—not merely because the team could not find data.

### Step 1: Pinpoint the Exact Branch

Record file, function, decision, and branch under analysis. Specify whether it is the true or false branch of a condition, or which decisions compose the path.

Example:

```text
Function: classify_quantity
Path: quantity >= 1 AND quantity <= 30 AND quantity > 50
Branch under review: return "invalid-high"
```

### Step 2: Write the Path Condition

A path condition is the set of conditions that must hold simultaneously to execute the branch. For the example above:

\[
1 \leq q \leq 30 \quad \land \quad q > 50
\]

No value of `q` satisfies this condition. This constitutes logical proof of infeasibility if the domain and comparisons are modeled accurately.

### Step 3: Record Input Constraints and Preconditions

Constraints may come from schemas, prior validation steps, model state, or configuration. Cite the source of each constraint and confirm it holds along all call paths in scope.

### Step 4: Check Whether Other Paths Modify Conditions

Account for loops, variable updates, callbacks, exception handlers, and side effects that could alter data between checks. Reasoning holds only if values cannot change in ways that break the constraint.

### Step 5: Use Appropriate Evidence

Depending on complexity, evidence may include:

- Simple algebraic or logical proof.
- Control-flow and data-flow analysis.
- Static analysis or abstract interpretation.
- Symbolic execution to derive path conditions.
- SAT/SMT solvers to find a satisfying assignment or prove unsatisfiability within the constraint model.
- Model checking for finite-state models.
- Call graph and entry-point analysis to evaluate reachability.

### Step 6: State Proof Limitations

If a tool analyzes only a single function, a single configuration, or bounded path depth, do not interpret the result as product-wide proof. Document assumptions, versions, configurations, libraries, and analysis limits.

## 5. Example: Infeasible Branch Due to Contradictory Conditions

Consider:

```python
def shipping_discount(order_total):
    if order_total >= 500_000:
        if order_total < 300_000:
            return 50_000
    return 0
```

To reach the 50,000 VND discount branch, `order_total` must simultaneously satisfy:

\[
order\_total \geq 500000
\]

and

\[
order\_total < 300000
\]

The two conditions contradict each other. No numeric value satisfies both. The branch returning 50,000 VND is infeasible under the current logic.

However, do not hastily record a coverage exception and end the investigation. The second condition may be a mistake—for instance, the author intended to check totals below 300,000 VND separately, yet nested it inside the 500,000-or-above branch. This could be an actual logic defect needing repair.

### How to Handle It

1. Cross-check the fee discount requirement against the source code.
2. Verify the right thresholds and comparison operators.
3. If the logic is wrong, fix the condition per the business rule and write tests on both sides of the boundary.
4. If requirements confirm the branch is never used, consider removing it or documenting why it stays.
5. Exclude the branch from the coverage denominator only if the tool supports it and the exception is approved with traceable evidence.

Do not keep a contradictory branch solely to avoid code changes or to polish coverage reports.

## 6. Example: Infeasible Branch Due to State Invariants

Suppose a booking system has `capacity` and `reserved` seats. A rule guarantees:

\[
0 \leq reserved \leq capacity
\]

Code:

```python
def remaining_seats(capacity, reserved):
    if reserved > capacity:
        return -1
    return capacity - reserved
```

If this invariant holds at every call site, the branch returning `-1` cannot execute from valid states. Yet there are two interpretations:

- If the function is called only after validation and the invariant always holds, the branch may be infeasible in valid business flows.
- If the function sits at a boundary receiving data from external systems or potentially corrupted databases, `reserved > capacity` may be a defensive case worth handling.

Before excluding the branch, clarify whether the function enforces the invariant or relies on callers. If it acts as a data-protection layer, write targeted component or integration tests to verify behavior when the invariant is violated.

### Testing Invariants at the Right Boundary

A test for the valid flow can set `capacity=10`, `reserved=8` and verify 2 seats remain. A validation-boundary test can send `reserved=11` and verify the system rejects it before invoking seat calculation. If the defensive branch lives in a directly callable function, component tests can verify responses when invalid data is passed to that function.

These two tests verify two different contracts: the public input contract and internal defensive behavior. Do not merge them into an artificial business flow.

## 7. Proving Unreachable Code

To evaluate unreachable code, inspect control structures and all valid call paths from entry points in scope.

### Code After an Unconditional Terminator

```python
def parse_amount(raw):
    if raw is None:
        raise ValueError("amount is required")
        audit_missing_amount(raw)

    return int(raw)
```

If `raise` executes, `audit_missing_amount` afterward can never run along that path. If the intent was to audit before raising the error, fix the statement order.

### Constant-False Branches

```python
def legacy_mode():
    if False:
        run_legacy_flow()
```

In this language and configuration context, the branch can never be taken. Determine whether this is obsolete code to remove or code kept to differentiate configurations/versions. If controlled by a build-time flag, analyze every supported configuration.

### Functions with No Call Path

```python
def obsolete_export():
    write_old_format()

def main():
    start_application()
```

If `obsolete_export` is not called from any entry point and is not registered via plugin, callback, reflection, or dynamic loading, it may be unreachable. However, finding no static call is insufficient proof in systems using dynamic dispatch.

### Unreachable Code Analysis Process

1. Define program scope and valid entry points.
2. Construct the call graph or control flow graph from entry points.
3. Find code segments with no path from entry points.
4. Check indirect call mechanisms: reflection, plugins, callbacks, dependency injection, event registries, dynamic imports, or generated code.
5. Check build configurations and feature flags.
6. Verify the code is not invoked by operational tasks, migrations, CLI tools, or internal utilities in scope.
7. Record evidence and analysis limits.
8. Propose deleting, fixing, keeping with rationale, or testing under a different configuration.

## 8. Infeasible Branches and Unreachable Code May Be Reported Differently

An infeasible branch is typically a logical condition outcome at a decision point. Unreachable code usually refers to a code segment or CFG node with no path from entry points. The concepts can overlap: if a conditional branch is always false, its entire body is unexecutable code within the examined scope.

However, remedies differ:

- An infeasible branch from contradictory conditions often suggests a condition bug or a coverage exception requiring proof.
- Code after `return`, `raise`, or `break` may be a statement-ordering bug that should be fixed.
- A function with no callers may be old code to delete or a dynamic entry point to identify.
- A branch infeasible only in one configuration may need tests in another configuration.
- A defensive branch triggered only by corrupted data may need component-boundary tests, even outside valid end-to-end flows.

Do not lump everything into a single "coverage excluded" bucket. Each type needs its own rationale, scope, and decision.

## 9. Tools Supporting Feasibility Analysis

### Static Analysis

Static analysis inspects code without running the program to detect issues such as code after terminators, constant conditions, unused variables, or suspicious control flow. Results depend on tool and language analysis capabilities.

Static analysis can warn when a branch is always true or always false in the analyzed context. However, if data arrives from dynamic configuration or indirect calls, the tool may lack sufficient information.

### Symbolic Execution

Symbolic execution runs a program model using symbolic variables instead of concrete values. As it traverses branches, it accumulates path conditions. A solver can find values satisfying conditions or determine the constraint system has no solution in the model.

For instance, `x > 10` followed by `x < 5` yields an unsatisfiable constraint. Symbolic execution can identify that path as having no solution.

Common limitations:

- Loops or recursion expand the state space.
- External services, file systems, or native libraries require modeling.
- Pointers, concurrency, and shared state complicate analysis.
- Tools may impose time or depth limits, so "no path found" is not necessarily absolute proof.

### SAT/SMT Solvers

SAT/SMT solvers solve constraint satisfaction problems. Given an accurate model of path conditions and input domains, a solver can find an assignment or prove unsatisfiability within the modeled domain.

Results are only valid within the model supplied to the solver. Omitting constraints, mistyping numbers, or failing to model integer overflow can produce conclusions that do not match the real program.

### Abstract Interpretation and Model Checking

Abstract interpretation analyzes abstract domains such as numeric intervals, value sets, or states to infer program properties. Model checking verifies properties over finite-state models.

These techniques help for programs with complex states or constraints, yet still depend on models, assumptions, and state limits. Always distinguish proof over a model from empirical observation.

### Dynamic Checks and Data-Generating Tests

Fuzzing, property-based testing, and test data generation can uncover inputs that trigger branches. If a valid input is found, the branch is clearly not infeasible in the tested domain.

Conversely, failing to find an input after many runs does not prove a branch cannot occur. Dynamic testing provides existence proof when a path is found; proving no path exists requires stronger reasoning or analysis.

## 10. Distinguishing "Not Found" from "Does Not Exist"

This is one of the most important mistakes when dealing with low coverage.

- "Have not found data yet" is a state of the search process.
- "Tool found no path within time limit" is a bounded analysis result.
- "Path condition is contradictory under the defined domain" is an infeasibility argument.
- "No path exists from any valid entry point across all supported configurations" is a broader conclusion requiring broader evidence.

For example, running 100,000 random inputs without entering a branch does not prove the branch is infeasible. The branch might simply require a rare combination such as a member account expiring at the exact moment a transaction is retried.

Conversely, if a path simultaneously requires `age >= 18` and `age < 18`, logical reasoning suffices to prove no age value satisfies it, provided both checks evaluate the same unaltered value.

### Levels of Evidence

| Evidence | What can be concluded | What cannot yet be concluded |
|---|---|---|
| No test runs the branch | Branch is uncovered | Whether the branch is feasible |
| Tried many inputs without triggering | Trigger data not yet found | No trigger data exists |
| Static analysis warning | Suspicious structure per analysis | Unexecutable across all configs if tool lacks info |
| Contradictory path condition | No solution within stated domain and assumptions | No solution if domain or assumptions were mis-modeled |
| Solver proves UNSAT | Supplied constraint system has no solution | Real code has no path if model omits behavior |
| Full call-graph analysis from defined entry points | No static call path in scope | No dynamic calls if reflection/plugins were unchecked |

## 11. Impact on Coverage Reporting

Infeasible branches can make branch coverage denominators misrepresent testable behavior. Some tools allow marking branches *uncoverable* or excluding code via configuration. This must be done under control.

Principles:

- Never exclude a branch just because tests are hard to write.
- Never use exclusions to hide bugs or inflate coverage percentages.
- Record branch ID, code location, rationale, evidence, and approver.
- Distinguish per-configuration exclusions from exclusions applying across all configurations.
- Keep history when conditions or architecture change.
- Report both the count of excluded branches and coverage over the coverable scope.

For example, a report may state:

```text
Measured branch coverage: 92/100 branches = 92%
Branches verified infeasible and approved for exclusion: 2
Coverable scope after exclusion: 98 branches
Coverage over coverable scope: 92/98 = 93.88%
```

These numbers are illustrative. Real reports must retain both raw and post-exclusion numbers so readers understand exclusion impact. If the tool already removes uncoverable branches from the denominator, state the tool's convention explicitly and avoid double-counting.

### Time-Bound Exclusions and Re-Evaluation

A branch may be infeasible in the current version yet become feasible after adding states, configurations, or user types. Exclusions must tie to specific versions or conditions, with review dates or re-evaluation triggers.

If input conditions change, a new configuration is supported, or a new caller appears, revisit prior conclusions. A coverage exception is not a permanent decision.

## 12. Handling Decisions After Verification

After investigation, choose one of the following actions.

### Add Tests

Choose this when the branch can run within supported scope, yet current tests lack the right data, state, or configuration.

Example: an admin-only branch has not run because fixtures only create regular users. Add a valid admin account and test the corresponding action.

### Fix Logic or Conditions

Choose this when contradictory conditions stem from programming errors or fail to reflect requirements. After fixing, write tests for the true branch and related boundary values.

Example: `if total >= 500000` contains a nested `if total < 300000`. If the business genuinely discounts orders under 300,000 VND, reorder or rewrite the condition per the rule.

### Delete Unneeded Code

Choose this when code has no valid call path, belongs to no supported configuration, and serves no operational purpose. Deleting dead code lowers complexity and prevents readers from assuming a behavior is still supported.

Before deleting, verify no dynamic calls, plugins, migrations, CLI commands, or operational tools rely on it.

### Keep Defensive Code and Test at the Right Boundary

If a branch protects a component against corrupted data or untrusted external responses, test at the boundary where such data can appear. Use component or integration tests with simulated error responses.

Do not force a valid user flow into an impossible state purely to increase branch coverage. Yet also do not strip necessary safeguards without evaluating risk.

### Record an Approved Exclusion

Use this only when a branch is proven infeasible within a clear scope, no code change is warranted, and tools/reports require special handling. Save evidence and approver. When possible, prefer tool configurations for marking uncoverable branches rather than injecting exclusion directives into business source code.

## 13. Designing Tests When Branches Are Only Feasible via Configuration or Environment

Some branches cannot trigger in the default configuration yet belong to a supported configuration. These should not be marked globally infeasible.

Example:

```python
def calculate_tax(amount, region):
    if region == "EU":
        return calculate_vat(amount)
    return calculate_default_tax(amount)
```

If the test suite only runs with `region="VN"`, the EU branch stays uncovered. If the product supports both VN and EU, add tests in the corresponding data configuration. If the current deployment serves only VN while source code is shared across deployments, document the build scope and clarify which pipeline is responsible for testing EU.

### Configuration Matrix Check

| Configuration | Is branch feasible? | Testing responsibility |
|---|---|---|
| `region=VN` | EU branch not taken | Cover default tax logic |
| `region=EU` | Yes | Test VAT logic and related boundaries |
| Unsupported `region` | May enter rejection branch | Test validation and error response |

If a branch is compiled out in a given configuration, that configuration's coverage report must not be interpreted as though the branch still exists and was tested. Save build configurations alongside reports.

## 14. Using Test Generation to Find Paths

When path conditions are complex, property-based testing or symbolic execution can find trigger data.

Trial workflow:

1. Identify the uncovered branch.
2. Gather path conditions and precondition constraints.
3. Generate data satisfying conditions, prioritizing boundaries and representative states.
4. Run tests on the SUT and confirm branch execution via reports or instrumentation.
5. Verify business outcomes using an independent oracle.
6. If no data is found, analyze whether the cause is contradictory constraints, tool limits, or missing modeling.
7. Save seeds, data, and action sequences for reproducibility.

### Do Not Sacrifice Data Validity

A test might invoke an internal function with arbitrary values to trigger a branch. That helps for component tests if the function contract allows it. However, if values violate the public contract, do not use those results to claim valid business flows were verified.

Label test types clearly:

- Public-contract tests.
- Component tests with intentionally simulated data.
- Error or corrupted-data tests at trust boundaries.
- Special configuration or environment tests.

Each type answers a different question and must be reported with its proper scope.

## 15. Complete Example: Checking Branches in Access Permission Rules

Suppose a feature allows editing profiles only when the user is logged in, the account is active, and the user is either the profile owner or an administrator.

Pseudocode:

```python
def can_edit(user, profile):
    if not user.authenticated:
        return False

    if user.status != "ACTIVE":
        return False

    if user.id == profile.owner_id:
        return True

    if user.role == "ADMIN":
        return True

    return False
```

Key branches include unauthenticated, inactive account, profile owner, administrator, and unauthorized.

### Identifying the Uncovered Branch

Suppose coverage shows the `user.role == "ADMIN"` branch never ran. You cannot conclude the branch is infeasible merely because current fixtures do not create an admin.

### Checking Preconditions and Path

To reach the admin condition, you need:

\[
authenticated = True
\]

\[
status = ACTIVE
\]

\[
user.id \ne profile.owner\_id
\]

\[
role = ADMIN
\]

These conditions can hold simultaneously if the system lets active admin accounts edit others' profiles. Thus, the branch is feasible under the assumed rules.

### Concrete Test Cases

| ID | Logged in | Status | Profile owner? | Role | Expectation |
|---|---|---|---|---|---|
| AUTH-01 | Yes | ACTIVE | Yes | USER | Allow |
| AUTH-02 | Yes | ACTIVE | No | ADMIN | Allow |
| AUTH-03 | Yes | ACTIVE | No | USER | Deny |
| AUTH-04 | No | ACTIVE | No | ADMIN | Deny |
| AUTH-05 | Yes | SUSPENDED | No | ADMIN | Deny |

AUTH-02 covers the admin branch. AUTH-04 and AUTH-05 confirm earlier guards still retain denial authority even when role is ADMIN. This illustrates checking both path conditions and guard order.

If real policy dictates ADMIN accounts can never be `ACTIVE`, or admins always own every tested profile, verify the data model and rules. Only then could the branch be infeasible in that specific scope—requiring evidence rather than inference from existing fixture data.

## 16. Traceable Management of Coverage Exclusions

Once a branch is verified infeasible or code is unreachable, record the exception in test records or the coverage management tool per team workflow.

Information to include:

- Exception ID.
- File, function, line, or branch ID per coverage report.
- Type: infeasible branch, unreachable code, out-of-scope configuration, or generated code.
- Applicable scope: entry points, version, configuration, environment, and input domain.
- Path condition or call graph analysis.
- Constraints and verification sources.
- Tool, version, and analysis limitations.
- Decision: fix, delete, test at another boundary, or exclude.
- Approver and review date.
- Conditions triggering re-evaluation of the exception.

### Exception Record Template

| Field | Content |
|---|---|
| Exception ID | Unique exception identifier |
| Code location | Module, file, function, and branch/statement |
| Type | Infeasible branch / unreachable code / configuration-specific |
| Scope | Entry points, configuration, version, and input domain |
| Path condition | Conditions required to execute the branch |
| Evidence | Reasoning, static analysis, solver, or call graph |
| Assumptions | Preconditions and constraints used |
| Decision | Test / fix / delete / keep / exclusion |
| Traceability | Related requirements or rules |
| Approval | Owner and confirmation date |
| Re-evaluation | Event or time requiring re-review |

Exceptions must be managed as reviewable engineering decisions, not a way to make coverage reports look prettier.

## 17. Common Pitfalls

- **Treating unexecuted branches as infeasible.** Missing tests do not prove no valid input exists.
- **Relying solely on random trials.** Failing to find data after many runs does not prove data does not exist.
- **Ignoring preconditions and state.** A branch may require an uncreated event sequence or role.
- **Analyzing only one configuration.** A branch may be feasible in another configuration or deployment.
- **Ignoring indirect calls.** Functions may be called via callbacks, plugins, reflection, or registries.
- **Confusing defensive code with dead code.** A rare branch may guard boundaries against corrupted data.
- **Excluding to boost coverage.** Distorts signals and hides testing gaps.
- **Keeping contradictory code without investigation.** An infeasible branch can signal a logic defect.
- **Omitting assumptions.** Conclusions cannot be reused or reviewed when the system evolves.
- **Using contract-violating internal tests to claim business coverage.** Clearly state which layer tests verify.
- **Failing to re-evaluate exceptions.** Changes to callers, configuration, or data domains can make a branch feasible.

## 18. Process for Handling Uncovered Branches

1. **Read the coverage report.** Pinpoint exact unexecuted branches or statements and the coverage metric being measured.
2. **Define scope.** Record entry points, version, configuration, environment, and supported input domain.
3. **Trace paths.** Walk backward through conditions, state, and steps required to reach the branch.
4. **Write path conditions.** Combine conditions that must hold with precondition constraints.
5. **Find trigger data.** Use manual analysis, data-generating tests, symbolic execution, or solvers when appropriate.
6. **Evaluate results.** Distinguish missing tests, infeasible branches, unreachable code, or config-specific branches.
7. **Check business meaning.** Determine whether conditions reflect requirements or are code defects.
8. **Choose action.** Add tests, fix logic, delete code, add defensive boundary tests, or propose an exclusion.
9. **Record evidence and traceability.** Save path conditions, tools, assumptions, decisions, and approvers.
10. **Update reports.** State raw branch counts, approved excluded branches, and coverage over coverable scope.
11. **Re-evaluate on change.** Review exceptions whenever new callers, configurations, states, or requirements arrive.

### Uncovered Branch Investigation Template

| Question | Result to record |
|---|---|
| Which branch has not run? | File, function, decision, and branch |
| What scope is considered? | Entry points, configuration, environment, and data domain |
| What is the path condition? | Combined conditional expression |
| Does valid data satisfy the condition? | Concrete data or proof of unsatisfiability |
| Are there other call paths? | Call graph, callbacks, plugins, or other entry points |
| Does the code serve a defensive role? | Risk and untrusted data boundaries |
| What is the decision? | Test, fix, delete, keep, or exclusion |
| Who approves and when to re-review? | Owner and re-evaluation conditions |

## 19. Self-Review Before Accepting an Exclusion

Before marking a branch infeasible or code unreachable, confirm:

- Exact branch/statement and coverage type are identified.
- Entry-point, configuration, and environmental scope are stated clearly.
- Input domains and preconditions have verified sources.
- Path conditions or call graphs are fully analyzed within scope.
- Relevant loops, variable updates, exceptions, callbacks, and dynamic calls are checked.
- Conclusion rests on evidence, not merely failing to find test data.
- Whether contradictory conditions indicate a logic bug needing repair has been considered.
- Defensive role and trust boundaries have been evaluated.
- Decisions to test, fix, delete, keep, or exclude have clear rationale.
- Exclusions have an approver, traceability source, and re-evaluation conditions.
- Coverage reports transparently preserve both raw and post-exclusion figures.

An unexecuted branch is a signal to investigate, not a conclusion about executability. Only when path conditions, input domains, state, and configurations are clearly defined can a team separate missing tests from infeasible branches or unreachable code. Traceable evidence and decisions keep coverage reports honest while showing when to add tests, fix logic, remove obsolete code, or protect a valid exception.
