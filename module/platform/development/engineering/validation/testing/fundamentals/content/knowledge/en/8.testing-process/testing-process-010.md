# Iterative and Concurrent Testing Activities Based on Context

## Learning Objectives

A test process is often described through activities such as planning, analysis, design, implementation, execution, and completion. Seeing this list, newcomers may assume everything must happen sequentially: finish one step completely before starting the next. In real projects, testing work is far more flexible. A team may analyze requirements while another member prepares data; design test cases while a feature is still being built; execute tests, log defects, update test cases, and re-run across multiple iterations.

After this lesson, learners can:

- Explain why a test process is a set of activities adaptable to product, project, risk, and development model.
- Distinguish iterative activities, concurrent activities, feedback loops, and parallel test execution.
- Identify common testing activities and understand how they connect.
- Choose coordination patterns suited for sequential, Agile, CI/CD, and maintenance contexts.
- Identify dependencies, risks, and coordination mechanisms needed before running testing work concurrently.
- Track changes, evidence, and work statuses to avoid omissions or false conclusions in multi-cycle workflows.

## 1. The Test Process Is Not a Rigid Straight Line

Testing aims to produce reliable information about product quality and risks. To achieve that, teams perform multiple activities: scoping, basis analysis, test design, environment setup, execution, result evaluation, and reporting.

Activities depend on one another, yet **need not occur only once or in a strict sequence**. When new insights emerge, the team can revisit earlier activities. When workstreams are independent, the team can run them concurrently. Organization depends on context: development model, requirement stability, architecture, risk level, team skills, environments, and timeline.

For example, in a team building a payment feature:

- One member analyzes requirements for successful and declined payments.
- Meanwhile, another reviews API contracts and proposes test cases.
- An automation engineer builds test scaffolds using simulated data before the API is complete.
- Once the first build arrives, the team executes a subset, discovers bugs, and updates checks.
- After developers fix bugs, the team re-runs failed cases and related regression tests.

This remains a purposeful, controlled test process. Activities coordinate based on need rather than waiting on locked sequential gates.

## 2. Common Testing Activities

A general process description typically includes the activities below. Names and granularity vary across organizations; small teams may combine activities, whereas large projects separate them explicitly.

### 2.1. Test Planning

Defines objectives, scope, strategy, resources, schedule, risks, entry and exit criteria, reporting methods, and responsibilities. Plans may be standalone documents or live inside backlogs, tickets, checklists, and pipeline configs.

A plan is not immutable. When requirements, risks, release dates, or resources change, the team revisits the plan and adjusts priorities. Updating the plan is a normal part of test control.

### 2.2. Test Monitoring and Control

Tracks progress and outcomes against the plan while initiating corrective actions. Teams inspect executed counts, pass/fail/blocked rates, requirement coverage, defects by severity, environment health, and residual risks.

Monitoring provides facts; control uses them to adjust work. For instance, if a key payment flow keeps getting blocked by an unstable sandbox, the team can pivot to stub-based contract checks, repair the environment, or adjust the schedule. Never look solely at `PASS` rates while ignoring unrun or blocked cases.

### 2.3. Test Analysis

Examines the test basis to determine **what needs to be tested**. The basis may be requirements, user stories, acceptance criteria, API contracts, architecture, business rules, or risks.

Outputs typically include *test conditions*, clarification questions, risks, and links to requirements. Analysis can expose vague or conflicting requirements before executable code exists.

### 2.4. Test Design

Determines **how to test**: selecting techniques, data, conditions, steps, expected results, priorities, and observation points. For example, for payment attempt limits, a team may apply equivalence partitioning, boundary values, or decision tables.

Design can begin as soon as analysis provides enough clarity for a subset of requirements. Where a rule remains unclear, design confirmed parts and flag items needing clarification.

### 2.5. Test Implementation

Prepares what is needed for execution: organizing cases into procedures or suites, writing scripts, creating data, configuring accounts, preparing environments, setting up stubs/mocks, sequencing runs, and checking readiness.

Implementation can span multiple cycles. An initial test script may be written before the API finishes, then updated once contracts stabilize. Test data can also expand as new edge cases surface.

### 2.6. Test Execution

Runs test cases or suites, compares actual against expected results, logs statuses, gathers evidence, and reports discrepancies. Case outcomes typically follow team conventions such as `PASS`, `FAIL`, `BLOCKED`, or `NOT RUN`.

Execution does not end the process. A `FAIL` may trigger investigation and fixes; a `BLOCKED` run may trigger environment recovery; a requirement change may send the team back to analysis and design.

### 2.7. Test Completion

Evaluates results, checks exit criteria, summarizes coverage, open defects, unresolved risks, and lessons learned. Teams archive or hand over relevant testware—test cases, scripts, sample data, reports, and environment configs.

Completion can happen at small scopes like a story or build, then again at release level. Completing testing for one story does not mean full system testing is done.

## 3. Distinguishing Iteration, Concurrent Activities, and Parallel Execution

Three terms often used interchangeably describe distinct concepts:

| Concept | Meaning | Example |
| --- | --- | --- |
| **Iteration / repetition** | An activity or group of activities repeats upon new inputs, outcomes, or conditions | Re-analyzing criteria after PO clarification; retesting after bug fixes |
| **Concurrent activities** | Two or more distinct activities run during the same timeframe | Designing API tests while the integration environment is being set up |
| **Parallel execution** | Multiple test cases or suites run simultaneously across processes, machines, or workers | Running API test suites across multiple CI workers |

A process can involve all three. For example, a team designs several tests concurrently, executes them in parallel on CI, and iterates on part of testing after bug fixes.

**Repeating is not necessarily rework caused by errors.** Activities iterate as products evolve over versions, requirements get refined, or new risks emerge. Conversely, repeating without rationale, without tracking changes, or without learning from prior runs wastes effort.

**Concurrent does not mean unordered.** Certain activities carry strict dependencies. For instance, you cannot verify execution outcomes without a ready environment and data. Still, teams can analyze requirements, design data, and set up environments concurrently when tasks are independent enough.

## 4. Why Must Testing Activities Iterate?

Products evolve throughout their lifecycle. Every change can shift requirements, code, configs, data, integrations, or risks—requiring teams to revisit one or more activities.

### 4.1. Requirements Clarified or Changed

Suppose an initial requirement says "valid promo codes apply." After discussion, the team learns: codes have per-account usage limits, exclude sale items, and cannot stack with other codes.

New details prompt the team to:

1. Re-analyze the basis and test conditions.
2. Add branches to decision tables.
3. Design extra cases for exhausted codes or multiple accounts.
4. Prepare matching data.
5. Execute and update coverage reports.

This is a purposeful iteration driven by evolved requirement understanding.

### 4.2. Defects Found and Fixed

When a case fails, the team logs the defect with reproduction conditions and evidence. After a fix lands, testers may:

- Re-run failed cases to confirm the defect is resolved.
- Run related cases to detect unintended impacts.
- Update test cases or scripts if confirmed behavior legitimately changed per requirements.
- Run a partial or full regression suite depending on risk.

Re-running only the single failed case is rarely enough if changes touch shared components or flows. Regression scope should match blast radius and risk.

### 4.3. New Builds or Environments Arrive

A new build can include bug fixes, library updates, or config shifts. The team may need to re-run smoke tests to confirm environment stability before running deeper cases. If staging upgrades or data refreshes, earlier results may no longer represent current conditions.

### 4.4. New Risks Discovered During Testing

Exploratory testing may reveal users can fire two requests simultaneously or order state updates inconsistently. The team returns to analysis to capture the risk, design reproduction steps, and expand checks. This is feedback flowing from execution back to analysis and design.

### 4.5. Iterating with Development and Maintenance Cycles

In Agile, a story may go through analysis, design, implementation, and testing within one sprint, continuing next sprint with new stories. In maintenance, a minor patch or production incident starts a focused test cycle. In CI/CD, every new commit automatically triggers a set of checks.

## 5. Why Can Activities Run Concurrently?

Concurrency trims wait times and leverages specialized skills across teammates—effective when work breaks into relatively independent pieces.

Example for a refund feature:

- Analyst clarifies full vs. partial refund rules.
- API tester inspects request/response contracts and error codes.
- Another teammate prepares paid-order fixtures and sandbox transaction data.
- Automation engineer scaffolds tests for stable scenarios.
- Environment owner configures sandbox endpoints and access permissions.

These tasks can run concurrently once assumptions and interfaces are aligned. Whenever a detail changes, its owner must notify impacted streams.

### 5.1. Which Activities Commonly Run Concurrently?

| Activity A | Activity B | Coordination Condition |
| --- | --- | --- |
| Analyzing independent requirements | Analyzing other requirements | Clear separate bases and shared question tracking |
| Requirement analysis | Environment setup | Core technical needs known early; assumptions logged |
| Designing API tests | Designing UI tests | Contracts and flows clear enough to avoid conflicts |
| Writing test scripts | Feature development | Expected API/schema or UI stable; changes communicated |
| Executing independent suites | Executing other suites | Data, accounts, and resources isolated or coordinated |
| Functional testing | Inspecting diagnostic logs/metrics | Clear observation goals without polluting environment |

### 5.2. When Not to Run Concurrently

Do not split work just to inflate concurrent activity counts. Concurrency causes collisions when:

- Two suites mutate the same record or share one stateful account.
- One test deletes data while another verifies that exact data.
- Tests depend on sequence, e.g., creating an order before refunding it.
- The environment permits only one transaction or device at a time.
- Multiple people edit the same test script or config without coordination.
- An external dependency enforces strict rate limits, quotas, or per-call fees.

In these situations, serialize dependent pieces, isolate data, use separate environments, or schedule runs. The goal is interpretable, reproducible results—not maximum concurrency.

## 6. Feedback Loops Across Activities

Testing activities feed information to each other. Analysis informs design; design guides preparation; execution generates evidence and findings; findings can send teams back to analysis or planning.

```mermaid
flowchart TD
    P[Test planning] --> A[Test analysis]
    A --> D[Test design]
    D --> I[Test implementation]
    I --> E[Test execution]
    E --> C[Assess and complete scope]
    E -->|FAIL / new findings| A
    E -->|Missing data or environment| I
    E -->|Risk or priority shift| P
    C -->|Next scope / new build| P
    M[Monitoring and control] -.-> P
    M -.-> A
    M -.-> D
    M -.-> I
    M -.-> E
    M -.-> C
```

This diagram is a mental model, not a mandatory schedule. Monitoring and control run continuously so teams track progress, risks, and bottlenecks. Feedback loops keep work aligned with fresh evidence.

### 6.1. Example Loop After Discovering a Defect

Suppose a tester discovers the refund API allows refunding more than the paid amount.

1. **Execution:** submit a refund exceeding transaction value; observe system accepting it.
2. **Recording:** save request, response, test transaction ID, version, and expected result per business rules.
3. **Analysis:** identify missing test condition: refund amount must be less than or equal to remaining refundable balance.
4. **Design:** add cases for refunding exact remaining balance, exceeding by one smallest currency unit, and duplicate refunds.
5. **Implementation:** update data and scripts as needed.
6. **Re-execution:** verify the fix and run regression across related refund cases.
7. **Monitoring:** update defect status, tested scope, and residual risks.

One bug doesn't just trigger one rerun. It reshapes requirement understanding, test conditions, data, and regression scope.

## 7. Organizing Activities Across Contexts

### 7.1. Sequential Phased Projects

In projects with relatively stable requirements and handover gates, teams may plan and analyze upfront, then design, implement, execute, and complete in phases. This aids resource forecasting and approval traceability.

Even sequential workflows still have feedback. When execution uncovers unclear requirements or design gaps, teams loop back to clarify. Document reviews, environment prep, and risk analysis can still begin before code finishes.

### 7.2. Agile and Iterative Development

In Agile, testing typically aligns with stories or increments. Teams jointly analyze requirements during refinement, draft acceptance criteria, design tests during coding, run automated checks per change, and perform exploratory testing as usable builds emerge.

Activities don't wait until the end of the sprint. A single story can iterate through clarifying criteria, writing tests, running tests, fixing bugs, retesting, and updating statuses. At sprint end, teams consolidate increment quality and open risks.

### 7.3. CI/CD

Pipelines can automatically run layered checks on every commit or pull request:

```mermaid
flowchart LR
    COMMIT[Commit / Pull request] --> BUILD[Build]
    BUILD --> UNIT[Component tests]
    UNIT --> API[API / Integration tests]
    API --> SMOKE[Smoke tests]
    SMOKE --> REPORT[Report and gate]
    REPORT -->|Pass per policy| NEXT[Deploy next stage]
    REPORT -->|Fail| FIX[Fix / investigate]
    FIX --> COMMIT
```

Independent stages can run in parallel; dependent stages wait on artifacts or environments from prior steps. Pipelines also rerun on fresh commits or once failed steps are fixed.

A green pipeline only proves configured checks ran and passed their criteria. It does not guarantee every requirement, device, config, or risk was verified. Teams must know which suites triggered, which were skipped, and why.

### 7.4. Maintenance and Incident Handling

When fixing production bugs, teams analyze the incident, identify reproduction conditions, design fix checks, and assess regression scope. Several tracks can run concurrently: engineers inspect logs, testers craft reproduction data, and operations prepares verification environments.

Because production data may be sensitive or trigger live effects, data preparation must honor access rights and organizational policies. Never casually replay live transactions or customer data to reproduce bugs.

## 8. Conditions for Reliable Parallel Execution

Running multiple tests concurrently cuts duration, yet helps only when each test produces and observes independent results.

### 8.1. Data Isolation

Give each case unique data or dedicated data generators. If multiple cases mutate the same account, cart, or order, outcomes become order-dependent.

For instance, Case A creates an order while Case B cancels all orders on a shared account. Running in parallel lets Case A see state wiped by Case B. Separate accounts and records prevent collisions.

### 8.2. Environment and Resource Isolation

Check whether tests share network ports, temp folders, queues, buckets, devices, service accounts, or quotas. Where shared, use locks, partitioning, dedicated allocations, or scheduling.

### 8.3. Controlling Dependencies and Order

If Case B requires data produced by Case A, combine them into one sequential workflow or pre-build stable fixtures. Never rely on random test-runner ordering to satisfy hidden dependencies.

### 8.4. Separate Evidence Collection

Attach logs, screenshots, reports, and correlation IDs to specific test IDs, workers, or runs. If logs from concurrent tests intermingle without correlation IDs, debugging becomes painful.

### 8.5. Separating Product Defects from Environment Errors

When a test fails, determine whether the SUT gave a wrong answer or a dependency broke. If undetermined, log an appropriate status like `BLOCKED` or `NEEDS INVESTIGATION` per team rules. Never blindly turn infra outages into feature `FAIL`s or mark `PASS` without outcomes.

### 8.6. Monitoring Stability

A test fluctuating between pass and fail under identical conditions may indicate a flaky test, race condition, shared data, or unstable environment. Never mask flakiness with infinite retries. Record run counts, conditions, frequencies, and evidence to uncover root causes.

## 9. Tracking Work and Test Work Products

When activities iterate and run concurrently, teams need visibility into each work item's status and cross-item links.

| Work Product / Info | Purpose | When It Can Change |
| --- | --- | --- |
| Test plan or backlog | Objectives, scope, priorities, owners | When requirements, risks, schedule, or resources shift |
| Test conditions | Target behaviors/risks to evaluate | When analysis finds new or ambiguous requirements |
| Test cases / checklists | Conditions, steps, and expectations | When design improves or bugs reveal gaps |
| Test scripts / pipelines | Automate parts of execution | When interfaces, data, or configs change |
| Data and environment configs | Enable reproducible conditions | When schemas, states, or environment versions change |
| Results and evidence | Support conclusions and investigations | After every run or new outcome |
| Reports and residual risks | Support release decisions | When scope, results, or exit criteria change |

Link test cases to requirements or conditions via stable IDs. When requirements shift, teams can immediately spot affected tests. When a test fails, teams trace back to the basis and identify related regressions.

### 9.1. Work Statuses Must Be Clear

Teams may use statuses such as:

- **Not started:** work has not begun.
- **In progress:** currently analyzing, designing, preparing, or executing.
- **Ready:** prerequisites met to move to the next activity.
- **Passed / Failed:** executed and concluded against criteria.
- **Blocked:** unable to proceed due to dependencies or environment.
- **Done:** finished per agreed scope and criteria.

This is an example vocabulary; teams must standardize exact meanings. Never substitute `Done` for `Passed`: a testing task can be complete while its test outcome is still `FAIL`.

### 9.2. Track Progress Beyond Test Counts

Executed case count is useful but incomplete. Teams should also track:

- Coverage of key requirements and risks.
- Blocked test counts and environment wait times.
- Open defects by impact and reproducibility.
- Unexecuted or excluded testing scope.
- Stability of automated suites.
- Requirement changes not yet reflected in testware.

A team can execute 95% of test cases yet still lack evidence for a critical risk. Reports must express both coverage and the significance of untested areas.

## 10. Example Concurrent Schedule for One Story

Suppose the story is "users can cancel an order before it is handed over to the shipping carrier." One coordination pattern looks like:

| Cadence / Step | Analysis | Design and Preparation | Development / Execution |
| --- | --- | --- | --- |
| Step 1 | Clarify which states allow cancellation | List order data per state | Developer drafts API and state transitions |
| Step 2 | Confirm refund and stock-release rules | Design cases for valid cancel, too-late cancel, already-canceled | Prepare test data and shipping stub |
| Step 3 | Review duplicate-action risks | Write API tests and data checks | Build API; run component checks as build lands |
| Step 4 | Update if ambiguities emerge | Finalize scripts and data | Run integration; log bugs and coordinate fixes |
| Step 5 | Review residual risks | Add impact-based regressions | Retest bug fixes and related cases; summarize |

This table is not a rigid schedule. It illustrates how analysis, design, preparation, and development overlap, while execution needs sufficient inputs and environment readiness. Whenever a rule changes, affected workstreams update accordingly.

## 11. Deciding What to Iterate or Run Concurrently

Before structuring work, ask:

1. **Are inputs clear enough?** If not, which independent parts can proceed and which must wait for confirmation?
2. **Are there hard dependencies?** Which activity requires outputs or artifacts from another?
3. **Are tasks independent?** Can two people work without editing the same data, files, or environment?
4. **What are the concurrency risks?** Could concurrent runs collide on data, transaction order, quotas, or resources?
5. **What triggers the next iteration?** New build, requirement change, bug fix, new environment, or emerging risk?
6. **Where are results tracked?** Are test IDs, versions, data, owners, and evidence recorded?
7. **When do we stop?** Are exit criteria and residual risk disclosures clear?

A practical rule of thumb: parallelize independent work, serialize genuine dependencies, and iterate whenever new evidence alters decisions. Tailor organization to context rather than forcing one template onto every project.

## 12. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "All analysis must finish before design starts" | Design parts with clear basis while clarifying other parts |
| "Designing tests before code finishes is wasteful" | Early design catches requirement ambiguities and readies checks; update when interfaces shift |
| "Rerunning tests is wasted duplicate work" | Reruns after changes purposefully verify fixes or regression risks |
| "More parallel tests is always better" | Parallelism helps only when data, environments, and evidence are cleanly isolated |
| "A passing pipeline means the product is fully tested" | Only configured, executed checks hold evidence; out-of-scope risks remain |
| "Test completion happens only once at project end" | Completion can occur per story, build, sprint, release, or maintenance scope |
| "One failing test always proves a product defect" | Check basis, data, environment, and scripts; incomplete proof may need investigation or Blocked status |
| "Concurrent means activities need no dependencies" | Each activity's ordering and readiness preconditions still apply |

## 13. Self-Check Exercise

A team is developing a refund feature. Requirements define full and partial refunds, never exceeding the remaining refundable amount. The team is preparing tests in a sandbox environment.

Identify which activities are iterating, which can run concurrently, and which conditions need control.

**Scenario A.** While an analyst clarifies partial refund rules, a tester reviews the API contract and lists possible request cases.

**Scenario B.** After a developer fixes an over-refund bug, the team re-runs the failed case and cases checking remaining refundable balances.

**Scenario C.** Two CI workers share the same sandbox transaction ID. Worker 1 issues a refund while Worker 2 also refunds the same ID.

**Scenario D.** A test script was written before the refund endpoint stabilized. After the request schema changes, the script is updated and re-run.

**Scenario E.** A pipeline runs only unit tests yet reports "payment provider integration verified."

<details>
<summary>Suggested Answers</summary>

- **A — Can run concurrently.** Analyzing rules and reviewing API contracts can overlap if assumptions are logged and updated once rules are confirmed.
- **B — Purposeful iteration.** The team verifies the fix and checks regressions matching the change's impact.
- **C — Unsafe to run in parallel on shared data.** Both workers can collide or cause duplicate side effects. Use dedicated test transactions, isolate data, or serialize execution.
- **D — Iteration triggered by changed inputs.** The script is adjusted to the new schema and re-run to verify.
- **E — Conclusion exceeds evidence.** Unit tests do not verify provider integration; reports must state actual scope accurately.

</details>

## Key Takeaways

Testing activities interconnect yet do not have to run once in a rigid sequence. Teams can **iterate** through analysis, design, preparation, or execution as requirements, product builds, and risks evolve; teams can **run independent workstreams concurrently** to shrink wait times. To keep the process trustworthy, clarify dependencies, isolate data and environments, track statuses, archive evidence, and set exit criteria for each scope. What matters is that every iteration and concurrent activity serves an explainable testing objective.
