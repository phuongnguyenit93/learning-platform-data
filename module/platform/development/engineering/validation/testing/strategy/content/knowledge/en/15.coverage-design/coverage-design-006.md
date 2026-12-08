# Selecting Code Structure Criteria Appropriate to Criticality

## Learning Objectives

After this lesson, learners can:

- Explain structural code coverage criteria and distinguish them from requirement or functional coverage.
- Compare statement, branch/decision, condition, condition/decision, MC/DC, path, loop, and data-flow coverage.
- Select coverage levels based on criticality, risk, complexity, and consequences of software malfunction.
- Read coverage reports properly, recognize limitations of coverage percentages, and handle unexecutable code.
- Design test cases to satisfy chosen criteria while keeping tests clear and maintainable.
- Combine structural coverage with requirements-based testing, risk analysis, reviews, and complementary techniques.
- Record rationale for criterion selection, unmet gaps, and residual risk in a traceable manner.

## 1. Why Select Coverage Criteria by Criticality?

Within the scope of **VALIDATION_TESTING_STRATEGY**, structural code coverage indicates how thoroughly structural elements of source code were executed during testing. It provides a perspective for checking whether the test suite traverses critical statements, decision branches, or logical conditions.

Not all code carries equal importance. A message-formatting function may have minor impact if wrong; a condition governing access control, transaction limits, or safety states can cause severe consequences. Thus, applying identical coverage criteria and thresholds across the entire codebase may fail to reflect actual risk.

Selecting criteria by criticality helps teams concentrate deeper evidence on high-consequence code while avoiding costly, low-value coverage targets for low-risk code. This decision should rest on requirements, impact analysis, complexity, and organizational policy. A high coverage percentage does not by itself prove software correctness; a low percentage also needs interpretation based on unexecuted code and reasons for gaps.

Foundational questions include:

- Which feature or business rule does this code support?
- If a condition or branch is wrong, what are the consequences for users, data, money, safety, or operations?
- Is the logic simple, or does it involve combined conditions, loops, and multiple paths?
- Which coverage criterion best exposes unexecuted sections?
- Which conditions can independently alter a decision outcome?
- Are there paths that cannot occur or cannot be tested in the current environment?
- What evidence will allow reviewers to understand achieved coverage and remaining limits?

## 2. What Does Structural Code Coverage Measure?

Structural code coverage is a measurement based on implementation structure. Tools typically record statements, branches, conditions, or paths executed when tests run. Results can be expressed as covered elements divided by total in-scope elements.

For instance, if 90 of 100 in-scope statements run, statement coverage is 90%. This figure does not reveal whether those 90 statements were tested with sufficient data or whether assertions verified proper results.

### 2.1. Distinguishing Structural Coverage from Other Coverage Types

- **Requirements coverage** shows which requirements or acceptance criteria have verification activities.
- **Functional coverage** shows which features, journeys, states, or business combinations have been tested.
- **Risk coverage** shows which critical risks have checks and evidence.
- **Structural coverage** shows how thoroughly structural elements in code have been executed.

These views complement one another. A test can cover statements without verifying a requirement. A requirement can be tested via E2E without hitting every internal branch. A branch can execute with wrong output data without failing the test if assertions are too weak.

### 2.2. Coverage Is Not Synonymous with Correctness

Coverage answers "which parts executed?" rather than "are the results right?" A test that merely calls a function with no assertions still increases coverage. A test with wrong assertions or one checking only that no exception occurs can likewise generate high percentages without protecting expected behavior.

Therefore, coverage must be read alongside:

- Related requirements and acceptance criteria.
- Data quality and boundary cases.
- Assertions and expected outcomes.
- Risk, complexity, and defect history.
- Code and design reviews.
- Defects discovered during testing and post-release.

## 3. Common Structural Coverage Criteria

Each criterion examines a different aspect of program structure. Naming and tool calculation methods vary by language, framework, or measurement tool; teams must align on definitions and scope before setting targets.

### 3.1. Statement Coverage

Statement coverage measures the percentage of executable statements run at least once.

Example:

```java
int calculateFee(int amount) {
    int fee = 0;
    if (amount > 100_000) {
        fee = 5_000;
    }
    return fee;
}
```

A test with `amount = 150_000` executes the assignment `fee = 5_000`; a test with `amount = 50_000` makes the condition false and executes only the rest of the function. Running only the first test can still execute every statement in the example (100% statement coverage), yet the false outcome of the condition remains untested. This is why statement coverage does not replace branch coverage.

Statement coverage is helpful for spotting unrun code and often serves as an accessible starting point. However, it does not guarantee every condition outcome is tested. A test entering only the `if` branch can achieve high statement coverage without testing the false condition case.

### 3.2. Branch or Decision Coverage

Branch coverage measures execution of outcomes at branching points, such as true and false branches of `if`, `switch` cases, or outcomes of a control decision. Decision coverage typically refers to each decision evaluating to both true and false; some tools use branch coverage with finer counting rules.

In the fee calculation example, at least one test must make `amount > 100_000` true and one test must make it false. This ensures both decision outcomes have been executed.

Branch coverage often uncovers gaps missed by statement coverage, yet it may not prove individual sub-conditions in a compound expression were tested independently.

### 3.3. Condition Coverage

Condition coverage examines each Boolean sub-condition in a decision and requires each condition to evaluate to both true and false at least once.

Example:

```java
if (isActive && hasPermission) {
    approveRequest();
}
```

The two conditions are `isActive` and `hasPermission`. The test suite must make each condition true at times and false at times. However, pure condition coverage does not necessarily ensure the overall decision produces both true and false across the executed combinations.

### 3.4. Condition/Decision Coverage

Condition/decision coverage requires both:

- Each sub-condition takes both true and false.
- Each overall decision takes both true and false.

This criterion combines condition coverage and decision coverage. It is stronger than either alone in many scenarios, yet still does not always prove each condition independently affects the decision outcome. When criticality demands deeper evidence, teams can consider MC/DC.

### 3.5. MC/DC – Modified Condition/Decision Coverage

MC/DC requires demonstrating that each sub-condition can independently alter the decision outcome while other conditions are held appropriately to isolate that effect. Detailed definitions may depend on the applied standard or process; teams must agree on the MC/DC variant and handling of short-circuiting, unevaluated conditions, or coupled conditions.

Consider the decision:

```java
boolean allowed = isAuthenticated && (isOwner || isAdministrator);
```

Let:

- `A = isAuthenticated`
- `B = isOwner`
- `C = isAdministrator`
- `D = A && (B || C)`

An illustrative set of values for unique-cause MC/DC:

| Test | A | B | C | D | Condition proven |
|---|---|---|---|---|---|
| T1 | true | true | false | true | Baseline for A and B. |
| T2 | false | true | false | false | Compared to T1, only A changes and D changes. |
| T3 | true | false | false | false | Compared to T1, only B changes and D changes. |
| T4 | true | false | true | true | Compared to T3, only C changes and D changes. |

Pairs T1/T2, T1/T3, and T3/T4 respectively show that A, B, and C can independently alter D. In actual code, verify conditions evaluate as expected and test pairs are valid under the chosen MC/DC rules.

MC/DC is particularly valuable for critical decision logic where proof is needed that every condition influences the outcome. It requires more complex test design and analysis than branch coverage. Avoid applying it mechanically to all code; base it on criticality and project standards.

### 3.6. Path Coverage

Path coverage examines feasible paths through control flow. For loop-free programs with few branches, a finite set of paths can be enumerated. However, with loops, recursion, or many combined decisions, path counts grow exponentially or become infinite.

Covering all paths is usually infeasible for real programs. Instead, teams can select critical paths, linearly independent paths via cyclomatic complexity, or representative paths for specific states/risks. Clearly state the required path scope rather than claiming "100% path coverage" when loops or data make full enumeration impossible.

### 3.7. Loop Coverage

Loop coverage focuses on loop behavior, such as:

- Not executing the loop (0 iterations).
- Executing exactly 1 time.
- Executing multiple times.
- Executing at or near limits.
- Terminating properly and handling empty or large datasets.

For list-processing loops, empty lists, single-item, multi-item, and near-limit sizes expose initialization, indexing, termination condition, and performance defects. Maximum iteration counts should rest on business rules and data limits, not arbitrary choices.

### 3.8. Data-Flow Coverage

Data-flow coverage examines variable definition and usage points to catch paths where values are assigned yet misused, used before initialization, or unexpectedly overwritten. Some criteria rely on definition-use (def-use) pairs or paths from assignment to usage.

This criterion is helpful for data transformation, state, and complex computation logic. It complements branch coverage when risk lies in how values flow across multiple branches. Automated measurement depends on language and tooling.

## 4. Comparing Strength and Limitations of Criteria

Criteria do not form a simple universal scale for all programs, yet they can be compared by the types of evidence they supply.

| Criterion | What is examined | Strengths | Main limitations |
|---|---|---|---|
| Statement | Executed statements | Easy to measure, spots unexecuted code | Does not ensure all branch outcomes are tested. |
| Branch/decision | Outcomes of decisions | Checks both true and false directions of decisions | Does not ensure individual sub-conditions have independent effects. |
| Condition | Each sub-condition true/false | Spots conditions that never took one value | Does not necessarily cover both outcomes of the overall decision. |
| Condition/decision | Sub-conditions and overall decision | Combines two views | Does not always prove independence of each condition. |
| MC/DC | Each condition independently flips decision | Deep evidence for complex decision logic | Higher effort to design, analyze, and maintain tests. |
| Path | Paths through control flow | Can uncover interactions across multiple decisions | Path count grows steeply; loops can make path sets infinite. |
| Loop | Iteration counts and loop conditions | Focuses on boundary errors and stop conditions | Does not automatically cover all interactions inside the loop. |
| Data-flow | Paths from variable definition to use | Catches lifecycle and variable-usage issues | Measurement can depend on tools and get complex with dynamic flows. |

Branch coverage does not always imply condition coverage and vice versa. MC/DC requires stricter proof of independent influence, yet even an MC/DC-compliant suite does not by itself prove every path, every data value, or every business requirement is correct.

## 5. Determining Code Criticality

Before selecting criteria, classify code sections by the consequences of malfunction. Criticality is not determined solely by line count or technical complexity.

### 5.1. Evaluation Factors

- **Business impact:** could a defect cause financial loss, wrong transaction state, core workflow outage, or affect many customers?
- **Security and privacy:** does the code govern authentication, authorization, data protection, or secret handling?
- **Safety and severe consequences:** could a failure cause harm, equipment damage, or affect critical systems?
- **Data integrity:** does the code write, delete, transform, or synchronize critical data?
- **Logic complexity:** are there multiple combined conditions, states, loops, or error-handling paths?
- **Change rate and defect history:** does the code change frequently or have a history of incidents?
- **Post-deployment detectability:** are defects easy to recognize, isolate, and recover from?
- **External requirements:** do contracts, standards, regulations, or assurance processes mandate specific criteria?

### 5.2. Illustrative Classification

| Level | Reference characteristics | Criterion selection direction |
|---|---|---|
| Low | Presentation code, simple transformations, or low-impact functions; defects easy to detect and fix. | Statement or branch coverage suited to logic; still requires requirements-based tests and meaningful assertions. |
| Medium | Standard business rules, multiple branches, or limited data impact. | Branch/decision coverage as baseline target; add condition or loop coverage for complex logic. |
| High | Code affecting transactions, access permissions, data integrity, payments, or core operations. | Branch and condition/decision coverage; consider MC/DC for complex or high-consequence decisions. |
| Very high / critical | Code capable of impacting safety, critical functions, or subject to specific assurance/certification requirements. | Apply criteria per applicable standards and authoritative processes; may require MC/DC or deeper evidence, with independent review and strict traceability. |

This is a discussion framework, not a mandatory rule for every industry. For systems governed by safety, aviation, automotive, medical, or specialized regulations, specific criteria must follow applicable standards, certification scopes, and decisions by authoritative bodies. Do not infer mandatory coverage levels merely from the label "critical."

## 6. Selecting Criteria for Each Type of Logic

One system may require different criteria across different code areas. Applying one uniform level across the entire repository is unnecessary.

### 6.1. Simple Sequential Logic

For functions performing a sequence of transformations without decisions or loops, statement coverage helps verify statements ran. However, boundary data, expected results, and error cases still require verification if applicable.

### 6.2. Binary Decisions

For a simple `if/else`, branch coverage is usually better than statement coverage because it requires both decision outcomes to execute. If the branch involves permissions, transactions, or major consequences, examine data conditions, states, and additional checks.

### 6.3. Compound Boolean Expressions

When a decision combines multiple conditions, branch coverage can be met even while a sub-condition remains untested independently. Condition/decision coverage or MC/DC may fit better, especially when each condition carries distinct business or safety meaning.

Example:

```java
boolean canWithdraw(Account account, Money amount) {
    return account.isActive()
        && account.hasWithdrawalPermission()
        && account.balance().compareTo(amount) >= 0;
}
```

Conditions include active account, withdrawal permission, and sufficient balance. A suite testing only the all-true case executes the true return path without proving each false condition behaves properly. Cases are needed where each condition influences the outcome, while verifying no transaction is recorded when conditions fail.

### 6.4. Loops and Dataset Processing

For loops processing lists, select empty, single-item, multi-item, and boundary-size cases. If stop conditions are complex, verify both proper termination and absence of infinite loops. If record volumes can be huge, add performance or resource-limit tests; loop coverage alone does not prove capacity.

### 6.5. State Machines and Transition Logic

For state-management code, branch coverage may not adequately capture valid and invalid transitions. Build a state model, test permitted transitions, rejected transitions, and terminal states. Combine state-transition testing with structural coverage to verify both requirements and executed code.

## 7. Example of Designing Tests Across Multiple Criteria

Consider a function checking whether a request is allowed when the user is authenticated and is either the owner or an administrator:

```java
boolean canAccess(boolean authenticated,
                  boolean isOwner,
                  boolean isAdministrator) {
    return authenticated && (isOwner || isAdministrator);
}
```

Let `A = authenticated`, `B = isOwner`, `C = isAdministrator`.

### 7.1. Tests for Statement and Branch

To cover true and false outcomes of the decision, at least one test must grant access and one must deny it. Example:

| Test | A | B | C | Expected result |
|---|---|---|---|---|
| T1 | true | true | false | true |
| T2 | false | true | false | false |

These two tests cover both outcomes of the overall decision, yet do not test the administrator role as a condition with independent influence. Nor do they separately test an authenticated user who is neither owner nor administrator.

### 7.2. Adding Condition Coverage

So each condition takes both true and false, add:

| Test | A | B | C | Expected result |
|---|---|---|---|---|
| T3 | true | false | true | true |
| T4 | true | false | false | false |

Now A, B, and C have all taken both values in the test set. The suite also clearly shows an authenticated user who is neither owner nor administrator being denied.

### 7.3. Examining MC/DC

Tests T1, T2, T4, and T3 can be paired to prove each condition independently alters the outcome:

- A: T1 (`true, true, false`) vs. T2 (`false, true, false`).
- B: T1 (`true, true, false`) vs. T4 (`true, false, false`).
- C: T4 (`true, false, false`) vs. T3 (`true, false, true`).

Each pair changes only one condition and flips the decision outcome. This illustrates unique-cause MC/DC for the given expression. In implementations with short-circuiting or coupled conditions, additionally verify how tools and processes assess condition evaluation.

### 7.4. Assertions Must Verify Business Impact

If this function protects data, tests should not just call `canAccess` and check a boolean. At the integration level, verify an unauthorized user actually cannot read or modify data. Structural coverage shows the logic executed; security and integration testing verify real access boundaries.

## 8. Building a Criticality-Based Criterion Matrix

A matrix helps align expectations across development, testing, architecture, and quality owners.

| Component | Criticality | Primary risk | Suggested structural criterion | Additional evidence |
|---|---|---|---|---|
| Message formatter | Low | Incorrect display content | Statement or branch as appropriate | Output tests with representative data. |
| Order price calculator | High | Miscalculating money, discounts, or tax | Branch, condition/decision for complex logic | Boundary tests, business rule reconciliation, and property-based tests where appropriate. |
| Access control checks | High | Unauthorized access or data exposure | Branch and condition/decision; consider MC/DC if complex critical decisions | Integration/security tests across different roles and tenants. |
| Transaction state controller | High | Wrong state transitions or duplicate transactions | Branch, condition, loop, or data-flow depending on logic | State-transition tests, idempotency checks, and data integrity verification. |
| Control logic with industry safety requirements | Very high / critical | Malfunction carries severe consequences | Per applicable standards and assurance processes; may require MC/DC | Independent review, requirement traceability, safety analysis, and regulatory verification evidence. |

This matrix does not automatically set coverage percentages. After selecting criteria, the team must specify code scope, measurement methods, thresholds or completion conditions, permitted exceptions, and approval authority.

## 9. Handling Uncovered Code

Uncovered code must be analyzed rather than automatically treated as a bug or automatically excluded from measurement.

### 9.1. Common Causes

- Missing tests for valid behavior or branches.
- Tests fail to set up conditions needed to enter a branch.
- Error-handling or fallback code remains untested.
- Dead code or unreachable branches.
- Generated code, framework code, or out-of-scope code included in reports.
- Environment- or hardware-dependent conditions lacking suitable simulation.
- Tests skipped, not run in the pipeline, or excluded from measurement config.

### 9.2. How to Handle

1. Pinpoint the exact uncovered statement, branch, or condition.
2. Trace back to requirements, design, and code criticality.
3. Check whether that code can execute under valid configurations.
4. If executable and in scope, design tests to cover it and verify results.
5. If dead or obsolete code, evaluate removal through code change processes.
6. If generated code or out of scope, define consistent exclusion rules and document rationale.
7. If untestable due to environment limits, record the risk and alternative controls or verification.

Do not exclude code merely to inflate coverage percentages. Every exclusion requires a reason, scope, reviewer, and traceability.

## 10. Limitations of Tools and Coverage Percentages

Coverage tools typically use instrumentation or bytecode/binary analysis to track executed code. Calculations vary by language, compiler, framework, configuration, and report type.

Points to check:

- Which source files and modules are included in the report?
- Are generated code, third-party libraries, and framework code counted?
- Are Boolean conditions measured at the source or bytecode level?
- Are exception, switch, lambda, coroutine, or async branches counted as expected?
- Which tests ran to generate the report, and which were skipped?
- Is the report tied to the exact commit, build, and test version?
- Can results be reproduced in CI?

A single percentage can hide uncovered critical regions. Inspect reports by package, module, file, function, and branch, then cross-check against high-risk components.

### 10.1. Coverage Can Be High While Tests Are Weak

For example, tests call every function and traverse every branch without checking return values or data states. High coverage here only indicates code ran. Review assertions and compare against acceptance criteria.

### 10.2. Low Coverage Does Not Always Mean a Poor Suite

Some code may be platform-dependent adapters, generated code, or branches impossible to trigger in standard test environments. Still, analyze and document clearly. Never use "hard to test" as an excuse to skip critical logic.

### 10.3. Do Not Game Metrics by Altering the Denominator

Removing files from reports, marking code as generated, or adding exclusions raises percentages without adding tests. Scope configurations must be governed as part of the coverage strategy, and any change needs reviewed justification.

## 11. Combining Coverage with Other Testing Techniques

Structural coverage is a signal, not a complete testing method. To improve defect detection, combine it with:

- **Requirements-based testing:** ensure every critical requirement has tests and expected outcomes.
- **Boundary value analysis:** test values at boundaries and immediately on both sides of limits.
- **Equivalence partitioning:** choose representatives from data groups with equivalent behavior.
- **State-transition testing:** test valid/invalid states and transitions.
- **Decision table testing:** cover condition combinations and actions per business rules.
- **Mutation testing:** intentionally introduce small code changes to check whether tests detect them; this is a complementary test-strength evaluation technique, not a structural coverage criterion.
- **Code review and static analysis:** catch logic, structural, security, or convention issues that coverage does not measure.
- **Integration and system testing:** verify behavior at boundaries and in execution environments.

For example, branch coverage can reach 100% on a pricing function while tests still miss rounding bugs at near-threshold values. Boundary value analysis and assertions checking exact monetary amounts supply the missing evidence.

## 12. Setting Coverage Goals and Managing Exceptions

After choosing criteria, teams must define verifiable goals and applicable scopes. Avoid setting a blanket percentage without specifying which code and which criterion are measured.

A goal should specify:

1. **Code scope:** module, package, file, or feature group.
2. **Criterion:** statement, branch, condition, MC/DC, or another criterion.
3. **Threshold or completion condition:** percentage, mandatory branches, or zero critical uncovered code.
4. **Measurement method:** tool, version, configuration, and generating test groups.
5. **Exceptions:** generated code, unexecutable code, or out-of-scope parts with rationale.
6. **Responsibilities:** evaluator, exception approver, and gap owner.
7. **Evidence:** reports tied to commit/build, test run, and links to requirements/risks.

### 12.1. Do Not Set Goals Using Only a Project-Wide Percentage

An overall percentage can be dominated by large, low-risk modules while a small, critical module remains untested. Consider targets by risk area or component, especially for high-consequence logic.

### 12.2. Managing Unmet Targets

When targets are unmet, reports must detail missing code, root causes, criticality, plans to add tests, or rationale for proposed exceptions. If risk acceptance is needed, follow organizational process and authority; coverage report authors do not unilaterally grant exceptions.

### 12.3. Tracking Changes Over Time

Track coverage across versions. When new code is added, check whether it increases risk or introduces new gaps. When a module is refactored, percentages may shift due to structural changes; review both test content and measurement scope rather than comparing percentages mechanically.

## 13. Practical Example: Choosing Criteria for a Payment System

Suppose a system has components for calculating totals, checking payment permissions, sending requests to a provider, and updating transaction states.

### 13.1. Criticality Classification

- Transaction description formatter: low level if it does not affect data or decisions.
- Total and fee calculation logic: high level because it can cause financial discrepancies.
- Permission and transaction limit check logic: high level because it can permit unauthorized actions.
- Payment state-transition logic after callbacks: high level because it can record wrong or duplicate transactions.
- Control code with specialized safety/certification requirements (if any): apply criteria per corresponding standards and processes.

### 13.2. Choosing Criteria and Verification Checks

| Component | Structural criterion | Complementary tests |
|---|---|---|
| Description formatting | Statement or branch depending on logic | Test outputs with empty, long, and special-character strings. |
| Total calculation | Branch and condition/decision for promo, tax, and fee conditions | Boundary tests, decision tables, and currency result reconciliation. |
| Permission checks | Branch, condition/decision; consider MC/DC if complex logic | Test roles, tenants, missing permissions, and direct API access. |
| Callback handling | Branch, condition, and loop/data-flow if retries or event lists exist | Duplicate callbacks, late arrivals, invalid signatures, different orders, and idempotency. |
| Provider integration | Structural coverage in adapters plus contract/integration tests | Schemas, timeouts, 4xx/5xx errors, retries, and final states. |

### 13.3. Evaluating Results

Suppose a report shows the payment module reaches 95% statement coverage yet only 72% branch coverage. The team must not conclude the module is sufficiently safe. Locate where unrun branches lie: provider error handling, permission denials, duplicate callbacks, or minor branches. If uncovered branches involve transaction states, add tests and verify postconditions. If unexecutable or generated code, evaluate exclusions per process and document limits.

Conversely, even when branch or MC/DC meets targets, the team must check that assertions verify actual amounts, states, permissions, and data. Coverage is part of the evidence, not a substitute for functional or integration testing.

## 14. Common Mistakes

- **Using the same criterion for all code:** fails to reflect criticality. Classify by impact and risk.
- **Chasing overall coverage percentage:** critical modules may still lack tests. Review by component and risk.
- **Assuming statement coverage proves all branches:** statements can run while a decision outcome remains untested. Choose branch/decision when needed.
- **Assuming condition coverage proves the decision:** each condition takes true/false yet the overall outcome may be insufficient. Consider condition/decision or MC/DC.
- **Confusing branch coverage with MC/DC:** covering two decision outcomes does not prove each condition has independent influence. Use criteria suited to logic and criticality.
- **Requiring 100% path coverage for programs with loops:** path counts may be infinite or infeasible. Define critical paths and feasible finite criteria.
- **Writing tests solely to execute code:** coverage rises without verifying outcomes. Require behavior-linked assertions.
- **Excluding code to polish reports:** percentages rise while risk stays the same. Govern exclusions with rationale and approval.
- **Ignoring error branches:** happy paths are tested while error handling lacks evidence. Prioritize error branches by consequence.
- **Treating coverage as sole evidence:** requirements, data, integrations, and security can still fail. Combine multiple techniques.
- **Failing to update targets when architecture changes:** measurement scope and criticality may shift. Review criteria with new versions and risks.

## 15. Process for Selecting and Evaluating Coverage Criteria

Teams can apply the following sequence:

1. **Identify components and features:** list modules, functions, or code areas to assess.
2. **Assess criticality:** analyze impact, likelihood, complexity, security, data, and industry requirements.
3. **Select appropriate criteria:** statement, branch, condition/decision, MC/DC, loop, path, or data-flow by logic type and risk level.
4. **Design tests with assertions:** craft data to execute target elements and verify expected results.
5. **Run tools and check scope:** confirm sources, modules, generated code, configs, and tool versions.
6. **Analyze uncovered code:** identify missing branches/conditions, dead code, out-of-scope code, or environment limits.
7. **Supplement or handle exceptions:** write tests, remove unnecessary code, or document exceptions under proper authority.
8. **Cross-check against requirements and risks:** ensure coverage pairs with functional, integration, and security evidence.
9. **Archive reports and review periodically:** tie results to commit/build, track trends, and update as code changes.

## 16. Self-Check

Before approving structural code coverage targets, ask:

- Are code scope and criticality of each component clear?
- Do chosen criteria match logic types and failure consequences?
- Have statement, branch, condition, condition/decision, and MC/DC been distinguished?
- Do complex decisions require proof of each condition's independent effect?
- Do loops, states, and data flows carry specific risks needing checks?
- Do tests have assertions verifying outcomes rather than merely executing code?
- Has uncovered code been analyzed against requirements and risks?
- Does every exclusion have a rationale, scope, and reviewer?
- Are reports tied to the exact commit, build, tool, and configuration?
- Is coverage paired with requirement, data, integration, and security testing?

## Conclusion

Structural code coverage criteria should be chosen according to criticality and the type of logic implemented. Statement and branch coverage suit much standard code; condition/decision and MC/DC provide deeper evidence for complex or critical decision logic; loop, path, and data-flow coverage address specialized risks. No single coverage percentage proves software correctness. When goals align with risks, tests have clear assertions, exceptions are justified, and reports are cross-checked against requirements, coverage becomes useful evidence within the testing strategy.
