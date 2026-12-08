# Recognizing Limitations of Case Counts, Pass Rates, and Code Coverage

When evaluating test quality, teams often look at three familiar numbers: test case count, pass rate, and source code coverage. These metrics help track suite size, execution status, and executed code portions. However, they do not by themselves prove the system meets requirements, critical risks were tested, or severe defects will be caught before release.

A suite with thousands of cases can still miss an essential business rule. A 99% pass rate can hide a failing critical security test or many skipped cases. Achieving 100% statement coverage can still happen when tests do not verify outcomes or traverse only one branch of a compound condition. Therefore, teams must understand what each metric measures, what it does not measure, and which evidence must accompany it.

In a testing strategy, the goal is producing trustworthy evidence about critical behaviors and risks. Case counts, pass rates, and code coverage are merely decision-support signals. They must be interpreted within the context of requirements, risk levels, assertion quality, test stability, and operational outcomes.

## 1. Distinguishing Three Common Metrics

### Test Case Count

Test case count shows how many cases are defined or executed in a suite. It reflects work volume created, yet reveals neither how important those cases are, whether they are independent, nor whether they verify behaviors needing protection.

One team may have many test cases by splitting one scenario across multiple data cases, testing minor variants, or separating assertions. Another team may use fewer cases yet cover critical risks through decision tables, property-based testing, or well-designed integration scenarios. You cannot conclude which suite is better from counts alone.

### Pass Rate

Pass rate is typically calculated as passing cases divided by executed cases counted in the denominator during a run or defined period. It reflects suite status at measurement time, yet does not explain why cases failed, whether critical cases ran, or whether assertions are strong enough.

A high pass rate is a good signal when test scope is complete, results are stable, and all critical checks execute. Yet that same rate misleads if many tests are skipped, flaky tests are retried until green, or assertions check only that no exception was thrown.

### Source Code Coverage

Code coverage measures executable code run during test execution under a chosen criterion. Common criteria include statement, branch, condition, and path coverage. This metric helps locate unexecuted code, yet does not prove executed code was verified for right outcomes.

For example, a test can call a discount-calculation function and step through every line without checking the returned amount. Coverage rises while calculation bugs can remain. Code coverage should serve as an execution map, not a direct measure of correctness.

| Metric | Primary measurement | Question it can support | What it does not prove |
|---|---|---|---|
| Test case count | Suite size | How many cases has the team built? | Whether cases are valuable, independent, or cover risks |
| Pass rate | Execution outcomes | How many cases passed within measured scope? | Whether the system is right, free of severe bugs, or tests are strong |
| Code coverage | Executed code | Which parts of code ran? | Whether outputs are right, requirements covered, or defects catchable |

## 2. Limitations of Test Case Counts

### More Cases Do Not Equal More Evidence

Counts can grow without corresponding gains in fault detection. For instance, a team creates 100 cases changing only customer names while exercising the same processing path and assertion style. If a defect lies in price rounding or organization-level authorization, those cases will not catch it.

A test suite can bloat due to:

- Creating near-duplicate cases without clear risk differences.
- Over-fragmenting test data without adding behaviors to verify.
- Keeping outdated cases after requirements or architecture changed.
- Writing tests merely to boost counts or meet reporting targets.
- Counting each parameter row of a parameterized test as a separate case in one system while counting the entire block as one case in another.

Counts are meaningful only when counting rules are defined consistently and each case has a clear verification objective. One parameterized test with 20 datasets might represent 20 executions, one test definition with 20 parameters, or a single logical group. Reports must state whether they count definitions, data cases, or executions.

### Counts Do Not Reflect Risk Levels

A test checking label color may be counted equally alongside one verifying a user cannot read another tenant's data. Yet the consequences of those two defects differ vastly. Setting count targets encourages teams to favor easy cases over difficult yet vital scenarios.

Counts should be evaluated alongside:

- Criticality of requirements and quality goals.
- Likelihood and impact of defects.
- Diversity of data, states, and environments.
- Independence and reproducibility of each case.
- Assertion strength and fault-detection capability.
- Risks lacking tests or evidence.

### Counts Can Conceal Gaps

A large suite can over-focus on happy paths while neglecting error cases, permissions, concurrency, retries, or boundary data. Counting cases alone fails to reveal which scenario groups are missing.

For example, 80 E2E cases might all place orders successfully. Yet the system may still fail when payment times out after the partner already charged, when webhooks arrive late, or when two requests update the same order. Teams must map test cases to risks and behavior types rather than checking totals.

### Rising Counts Increase Costs

Every case must be read, updated when requirements shift, provisioned with data, and investigated when failing. Many duplicate or brittle cases slow pipelines and inflate maintenance costs. Large, hard-to-maintain suites can make teams reluctant to fix issues, ignore alerts, or run tests less often.

Do not delete tests just to shrink counts. Before consolidating or removing tests, identify the test's goal, duplication level, protected risk, and alternative evidence. One longer test guarding a critical flow can be worth keeping; many equivalent tests differing only in non-meaningful data can be reorganized.

## 3. Limitations of Pass Rates

### Denominators Change Interpretation

Pass rates require a clear denominator. If calculated over executed cases, skipped or unscheduled tests drop out of the denominator. If using only final results after retries, initial failures vanish from reports.

For example, a suite plans 100 cases: 90 pass, 5 fail, and 5 are skipped. Over executed cases, pass rate is 90/95, roughly 94.7%. Across the entire plan treating skips as missing evidence, verified completion is 90/100, or 90%. Both calculations can be useful yet answer different questions. Reports must disclose formulas and show skip counts separately.

At minimum, distinguish:

- **Pass:** case ran and satisfied assertions.
- **Fail:** case ran and failed assertions.
- **Skipped:** case bypassed due to conditions or configuration.
- **Blocked / not run:** case could not execute due to environment, dependencies, or pipeline blocks.
- **Flaky / rerun:** case yielded inconsistent results across runs.
- **Not applicable:** case inapplicable to a specific config or scope, with documented rationale.

Do not merge skipped, blocked, and not applicable into one bucket if their meanings differ. A test skipped for an unsupported config differs from a critical test unable to run due to a broken environment.

### High Pass Rates Can Hide Severe Failures

Suppose a suite has 999 passing cases and one failing security case. Pass rate is 99.9%, yet if that one case checks unauthorized data access, release decisions cannot rest on the aggregate rate. Mandatory checks or checks guarding severe risks must be treated as distinct gates.

Report statuses by critical groups: security, data integrity, payments, access control, recoverability, and core business flows. An overall rate can mask an entire critical group failing.

### Retries Can Polish Metrics

If pipelines auto-retry failing tests until passing and display only final outcomes, pass rates fail to reflect first-run stability. A test failing intermittently still creates cost, wait times, and distrust even if it eventually turns green.

Store and report separately:

- First-run pass rate.
- Rerun rate.
- Confirmed flaky test rate.
- Final outcome after retries.
- Retry counts and total time consumed.

Retries can gather additional diagnostic evidence, yet must not become a mechanism to erase failure history. For high-risk tests, first-run failures still require investigation per policy.

### Passing Does Not Guarantee Strong Assertions

A case can pass because it checks too little. For example, a test calls a payment-creation API and asserts only HTTP status 200. The API might return `FAILED` in the body, wrong amounts, or create duplicate transactions while the test still passes.

Assertions must verify contract- and business-meaningful outcomes, such as:

- Status codes and response schemas.
- Values, units, and business states.
- Database side effects or emitted events.
- Access controls and non-disclosure of protected data.
- Safe repeatability and invariants during retries.
- Error messages, recoverability, and post-error states.

Pass rates are credible only when teams understand what tests verified and whether assertions distinguish right from wrong behavior.

### Pass Rates Fluctuate with Scope and Environment

Comparing two builds makes sense only when test scope, data, environments, and calculation rules match. If one build runs 500 tests and another runs 700, pass rate might rise simply because harder tests were dropped from the run. If environments change, gaps may stem from runners, sandboxes, or configs rather than the product.

When tracking over time, log commits, test suite versions, environments, test groups, and scope changes. Separate product quality trends from measurement shifts.

## 4. Limitations of Code Coverage

### Statement Coverage Does Not Measure Assertion Quality

Statement coverage shows what share of executable statements ran. It does not indicate whether outputs were verified. A test can call a function, run every statement, and finish without checking results.

Example:

```java
int calculateDiscount(int total, boolean premium) {
    int discount = 0;
    if (premium) {
        discount = total / 10;
    }
    return discount;
}
```

A test calling `calculateDiscount(1000, true)` without checking the return value executes the statements and raises coverage. If the function returned 1000 instead of 100, the test passes without assertions. Thus, inspect what tests assert, not just which lines ran.

### Branch Coverage Does Not Guarantee All Condition Combinations

Branch coverage checks whether control branches executed, typically true and false outcomes of decisions. For compound conditions, achieving branch coverage does not ensure sub-conditions were tested independently or meaningful combinations were covered.

```java
if (customer.isActive() && orderTotal >= minimumTotal) {
    approveDiscount();
}
```

A suite might execute the `true` branch when both are true and the `false` branch when the customer is inactive. Yet it never tests an active customer whose order total falls below threshold. If sub-condition logic contains a defect, branch coverage may not reveal the gap.

For critical logic, consider condition coverage, condition/decision coverage, or stronger criteria like MC/DC depending on requirements. Criterion selection must rest on risk and applicable standards rather than chasing higher percentages.

### Coverage Does Not Measure Tested Requirements or Risks

Code can execute while critical business behaviors remain unverified. A payment branch can run without checking amounts, currency, reconciliation state, or permissions. Conversely, a requirement can be verified via API or E2E without raising coverage in certain code paths because tests take another route.

Hence, code coverage and requirement/risk coverage are distinct perspectives. Code coverage asks "which code ran?"; requirement/risk coverage asks "which behavior or risk has verification evidence?". Link them without substituting one for the other.

### Coverage Depends on Measurement Tooling

Tools differ in handling generated code, library code, unreachable code, exception branches, lambdas, macros, or compiled code. Exclusion configs also alter denominators. Therefore, reports must state measured scope, excluded code types, tools, and coverage criteria.

A 90% score on product code differs from 90% across an entire repository containing generated code, migrations, and test helpers. Do not compare percentages across differing scopes or tools without normalization.

### High Coverage Can Still Miss Defects

Even with high statement and branch coverage, suites can still miss:

- Boundary values and unusual data.
- Condition combinations and event ordering.
- Concurrency, retries, timeouts, and dependency failures.
- Authorization rules, data isolation, and security.
- Data invariants, transactions, and side effects.
- Environment, configuration, and real integration differences.
- Post-execution output or state checks.

High coverage also does not prove all possible defects were found. It speaks only to execution reach under the chosen criterion.

## 5. Coverage Types and What They Actually Measure

Understanding criteria helps teams select fitting metrics instead of reading a single composite percentage.

| Coverage type | What it measures | Limitations to remember |
|---|---|---|
| Statement coverage | Executable statements run | Does not prove outputs or all true/false branches were checked |
| Branch coverage | Control branches executed | Does not necessarily cover every independent sub-condition |
| Condition coverage | Each sub-condition took true and false | Does not always ensure the overall decision produced both outcomes |
| Condition/decision coverage | Sub-conditions and overall decisions checked per criterion | May still fall short for safety requirements or highly complex logic |
| MC/DC | Each sub-condition shown to independently flip decision outcome | Needs careful test design and analysis; apply where warranted |
| Path coverage | Selected execution paths ran | Path counts grow rapidly or infinitely with loops |
| Function/method coverage | Functions or methods invoked | Does not show how bodies and branches were tested |
| Requirement coverage | Requirements linked to test cases and results | Quality depends on how requirements and completion criteria are written |
| Risk coverage | Risks paired with controls and test evidence | Needs risk assessment and evidence depth, not just counting links |

### Example of Statement vs. Branch Coverage Differences

```java
String accessLevel(boolean authenticated, boolean isAdmin) {
    if (authenticated && isAdmin) {
        return "ADMIN";
    }
    return "USER";
}
```

Running only `authenticated = true` and `isAdmin = true` executes statements in the admin branch, leaving the remaining branch unrun. Adding `authenticated = false` satisfies branch coverage for the overall decision, yet still leaves an authenticated non-admin user untested. Depending on criteria, add cases verifying each sub-condition and authorization behavior.

### Do Not Add Different Coverage Types into One Score

Do not sum statement, branch, condition, and requirement coverage into one blended percentage without justified definitions and weights. They measure different entities. A composite figure can mask high code coverage paired with low requirement coverage, or vice versa.

Report each type alongside scope, trends, and intended use. If governance requires an aggregate index, publish its formula, weights, and interpretation limits; never substitute it for inspecting critical risks individually.

## 6. Combining Metrics for a Balanced View of Test Quality

No single metric suffices to judge test quality. A balanced picture examines inputs, execution, fault detection, and post-release outcomes.

### Requirement and Risk Map

Each critical requirement or risk should link to:

- Objectives and acceptance criteria.
- One or more test cases.
- Test layer and execution environment.
- Run results tied to a specific version.
- Evidence such as logs, traces, data, or reports.
- Residual risk and approver if full testing is infeasible.

This linkage shows which scope has evidence. Yet having a linked test does not prove risk is controlled; verify assertions fit, runs stay stable, and scenarios are truly representative.

### Mutation Testing

Mutation testing evaluates a suite's fault-detection power by introducing deliberate small changes in code, called mutants—for example, changing `>=` to `>`, replacing `&&` with `||`, altering constants, or dropping conditions. If tests catch the change and fail, the mutant is killed. If tests still pass, the mutant survived, indicating assertions may be weak or the change did not affect tested behavior.

Mutation scores are usually calculated over evaluable mutants after handling equivalent or unexecutable mutants per tool rules. Check denominator definitions because tools treat timed-out, compile-error, or equivalent mutants differently.

Mutation testing complements coverage: coverage shows code ran, while mutation testing signals whether tests catch certain faulty changes. Yet a high mutation score does not prove full business risk coverage; generated mutants represent only a specific class of faults.

### Defect Leakage and Recurring Defects

Defect leakage (escaped defects) tracks bugs discovered after passing a test gate or release. Escaped defects highlight risks prior suites missed. Classify by severity, defect type, component, and root cause rather than counting totals alone.

Defect recurrence shows the same issue or root cause returning. If old bugs recur despite regression tests, review data, triggers, test layers, and assertions. Existing tests may verify only the exact historical instance rather than the underlying condition class.

### Stability and Diagnosability

Flaky rates, rerun rates, feedback latency, clearly triaged failure rates, and reproducibility are vital signals. A suite with good coverage yet frequent flakiness fails to provide reliable evidence. When results are hard to diagnose, teams spend more time separating environment issues from product defects.

### Risk-Based Metrics

For high risks, track separately:

- Risks with tests and passing evidence on the current version.
- Risks with tests that have not run or remain unstable.
- Risks relying on manual controls or monitoring instead of automated tests.
- Risks lacking controls or holding unverified assumptions.
- Authorized acceptors of residual risk and review dates.

A dashboard showing these categories speaks much more clearly than an overall coverage percentage.

## 7. Building a Meaningful Coverage Matrix

A coverage matrix links requirements or risks to test cases, layers, statuses, and evidence. It exposes gaps and prevents treating test counts or code coverage as end goals.

Example for an order placement flow:

| Requirement / risk | Related tests | Layer | Evidence status | Gaps to examine |
|---|---|---|---|---|
| Accurate total calculation | Boundary values, tax and discount combinations | Unit / integration | Passed | Need currency-specific rounding checks |
| No duplicate payment processing | Retries with same idempotency key, duplicate webhooks | Integration / E2E | Partially passed | Two concurrent workers not yet tested |
| Tenant data isolation | Read/write APIs across roles and tenants | API / security | Not run | Missing tests for data-export endpoints |
| Order state cannot regress | Out-of-order events | Integration | Flaky | Shared test data causes unstable outcomes |
| Users recognize status | Order viewing and confirmation flow | E2E / usability | Passed | Needs evaluation with first-time users |

Matrices go beyond pass/fail. Distinguish not designed, designed but not run, passed, failed, blocked, flaky, and conditionally accepted. This avoids turning a nominal test link into a false checkmark.

### Qualitative Coverage Assessment by Risk

A qualitative scale can be used:

- **Verified:** suitable tests exist, ran on the current version, passed, and have reliable evidence.
- **Checked but insufficient:** tests exist yet lack scenarios, assertions, or required environments.
- **No evidence:** no verifiable test or control exists.
- **Conditionally accepted:** residual risk accepted by proper authority, with monitoring and review dates.

Avoid assigning arbitrary numeric weights to manufacture an attractive "risk coverage" rate. If scores are used, define criteria, weights, and handling of mandatory risks. For release decisions, critical risks typically warrant individual inspection rather than averaging alongside minor risks.

## 8. Interpreting Dashboards and Test Reports

Good dashboards help readers answer the decision at hand. Beyond big percentages, they show scope, trends, statuses, and exceptions.

### Recommended Information

- Commit, product version, test suite version, and environment.
- Counts planned, executed, passed, failed, skipped, blocked, and not applicable.
- First-run pass rate, final post-retry result, and rerun rate.
- Coverage by criterion, code scope, and exclusions.
- Requirement/risk coverage and critical risks lacking evidence.
- Flaky tests, feedback time, and triage time.
- New defects, recurring defects, defect leakage, and remediation status.
- Changes in measurement scope or tool config since the previous run.

### Watching Trends Instead of Single Snapshots

A single run can reflect transient environment glitches or scope shifts. Trends across versions reveal systemic issues more reliably. Still, mark milestones whenever tools, coverage criteria, exclusion configs, or test sets change so readers do not compare apples to oranges.

Examine runtime percentiles and failure rates by group rather than only aggregates. For example, overall pass rate may look steady while payment tests drop from 100% to 70%. Risk-based breakdowns catch major shifts hidden by averages.

### Example: Reading a Report

Suppose a dashboard shows:

| Metric | Value | Initial interpretation |
|---|---:|---|
| Test definitions | 600 | Suite definition scale |
| Executions | 720 | Parameterized or retried tests present |
| First-run pass rate | 96% | Initial run did not pass fully |
| Final pass rate | 99.5% | Many cases passed after retries |
| Skipped / blocked | 24 | Must identify reasons and unverified risks |
| Statement coverage | 88% | Some code went unexecuted |
| Branch coverage | 73% | Many branches remain unrun |
| High-risk scenarios without evidence | 3 | Gaps requiring review before release decisions |

You cannot conclude quality is good simply from a 99.5% final pass rate. Investigate why the 4% failed on first run, which scope the 24 skipped cases belong to, what the 3 high risks without evidence are, and whether unrun branches touch critical features. Also inspect assertions, data, and stability of passing tests.

## 9. Avoiding Misaligned Optimization and Goodhart's Law

When one metric becomes the sole target, teams optimize the number rather than improving what it represents. This is often called Goodhart's Law: when a measure becomes a target, it ceases to be a good measure.

Common gaming behaviors:

- Inflating case counts with duplicate or low-value cases.
- Boosting pass rates by skipping failing tests, weakening assertions, or retrying until green.
- Raising code coverage by invoking functions without checking results.
- Speeding pipelines by dropping slow tests that guard high risks.
- Lowering defect leakage by reclassifying or omitting escaped bugs.
- Meeting coverage thresholds by excluding hard-to-test code without technical justification.

To curb this risk:

1. Use multiple complementary metrics and watch for contradictions between them.
2. Tie metrics to concrete goals and decisions.
3. Disclose definitions, denominators, scopes, and exclusion rules.
4. Judge evidence quality and residual risk, not just scores.
5. Encourage honest defect reporting and warnings without penalizing teams for uncovering problems.
6. Periodically review whether metrics still reflect what matters.

## 10. Comprehensive Example: Same System, Three Metrics Telling Three Stories

Suppose a team builds an order management system. The suite has 1,200 cases, a 99% pass rate, and 95% statement coverage. Initial figures look positive, yet deeper review reveals:

- 300 cases verify nearly identical UI display variants; only a few verify fee rules.
- 12 tests failed on first run yet passed after retries; most involved webhooks and shared data.
- 40 cases were skipped in CI due to missing sandbox configs.
- Low coverage concentrated in payment error and refund branches.
- One test hit 100% statement coverage for the tax function without asserting the tax output.
- Cross-tenant data access risk lacked API tests on report-export endpoints.

The team adjusts its evaluation:

1. Built a requirement and risk matrix to pinpoint behaviors lacking evidence.
2. Reviewed the 300 near-duplicate cases, merged equivalent ones, and kept valuable boundary data.
3. Investigated flaky webhook tests, isolated data, and recorded first-run outcomes.
4. Added assertions for tax calculation results, not merely function execution.
5. Added tests for payment error branches, refunds, and tenant access controls.
6. Restored sandbox configs or replaced them with suitable contract/integration tests; clearly reported unrun cases.
7. Selectively applied mutation testing to pricing and authorization logic to gauge assertion strength.

After changes, test count may drop, statement coverage may barely rise, and first-run pass rate may dip temporarily as failures are no longer masked by retries. Yet evidence on critical risks becomes stronger, diagnostics improve, and release decisions rest on solid ground. That is genuine improvement.

## 11. Process for Evaluating Test Suite Quality

Teams can follow this workflow during a quality review:

1. **Define objectives:** clarify the decision needed, such as PR approval, release readiness, or suite health assessment.
2. **Normalize measurement scope:** product version, test suite, environment, test types, counted code, and exclusion rules.
3. **Inspect counts:** separate test definitions, datasets, executions, and duplicate tests.
4. **Analyze execution outcomes:** inspect pass, fail, skip, blocked, retry, and flaky separately.
5. **Read coverage by criteria:** statement, branch, condition, or fitting criteria; inspect unrun areas and assertion quality.
6. **Cross-check requirements and risks:** verify whether critical behaviors have passing evidence.
7. **Examine detection power:** use escaped defects, recurrences, mutation testing, and test quality reviews where appropriate.
8. **Evaluate cost and stability:** runtime, reruns, diagnosability, and maintenance effort.
9. **Make decisions:** document passing areas, gaps, residual risks, owners, and deadlines.
10. **Track changes:** compare trends using consistent definitions and flag measurement scope shifts.

```mermaid
flowchart TD
    A[Define decision to support] --> B[Normalize scope and metric definitions]
    B --> C[Read counts, run status, and coverage]
    C --> D[Cross-check requirements and risks]
    D --> E[Evaluate assertions, mutation, and leakage]
    E --> F[Assess stability and cost]
    F --> G[Identify gaps and residual risks]
    G --> H[Decide and assign actions]
    H --> I[Track trends and re-review]
```

## 12. Questions to Ask Before Using Metrics for Decisions

**On case counts**

- Are we counting test definitions, parameterized datasets, or executions?
- Do cases test distinct objectives or repeat the same behavior?
- Which critical risks still lack test cases?
- Are suite maintenance costs proportionate to detection value?

**On pass rates**

- Does the denominator include all planned cases?
- Are skipped, blocked, not applicable, and flaky reported separately?
- Is this the first-run rate or final post-retry result?
- Do critical tests pass with sufficiently strong assertions?
- Are scope, data, and environment comparable to the prior measurement?

**On code coverage**

- Are we measuring statement, branch, condition, or another criterion?
- Are generated code, third-party code, and exclusions disclosed?
- Do unrun branches relate to high risks?
- Do tests verify outputs, side effects, and post-run state?
- Are mutation testing or other reviews used to check assertion strength?

**On overall decisions**

- Do critical requirements and risks have passing evidence on the exact version?
- Are any severe defects or mandatory checks failing or unrun?
- Are results stable and diagnosable?
- Has an authorized owner accepted residual risks?
- Are metrics supporting decisions or pushing teams to optimize numbers?

## 13. Report-Building Checklist

A test quality report can use the following checklist:

**Scope and definitions**

- Specify commit, product version, test suite, and environment.
- State how test definitions, executions, and parameterized tests are counted.
- Disclose pass rate denominators and counted statuses.
- Document coverage criteria, code scope, and exclusions.

**Execution quality**

- Report pass, fail, skip, blocked, and not applicable separately.
- Show first-run pass rate, retry rate, and final outcomes.
- Classify flaky tests and record verified root causes.
- Verify assertions and critical business outcomes.

**Coverage depth**

- Link requirements and risks to tests and evidence.
- Inspect unrun branches/conditions in critical regions.
- Verify boundary data, error flows, concurrency, and integrations.
- Apply mutation testing or complementary techniques where valuable.

**Interpretation and actions**

- Do not use a single percentage as a quality verdict.
- Highlight severe risks lacking evidence or failing.
- Note measurement scope changes relative to the prior period.
- Assign owners, actions, and deadlines for gaps.

## Conclusion

Test case counts reflect scale, pass rates reflect execution outcomes within a defined scope, and code coverage reflects code executed under a criterion. Each metric helps yet carries limits: counts do not measure value, pass rates can hide skipped tests or weak assertions, and coverage proves neither right behavior nor tested risks. Quality evaluation requires pairing them with requirement/risk matrices, assertion quality, mutation testing, escaped defects, stability, and operational evidence. Sound decisions rely on verified critical risks and understood residual risks, not appealing numbers.
