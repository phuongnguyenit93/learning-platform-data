# Building a Feedback Schedule and Quality Gates for a Pipeline

A CI/CD pipeline can run a vast number of tests yet still slow down the development team if every check waits on every other, or allow severe bugs through if quality gates are poorly designed. This practice guides how to build a staged feedback schedule and define corresponding quality gates. The result must answer three questions: which checks run when, how quickly developers receive feedback, and what conditions allow a change to move forward.

You will design a pipeline for a service that has builds, unit tests, API/contract tests, integration tests, E2E tests, and security checks. You will also define how to handle failed, flaky, blocked, or missing-evidence tests; how to allocate resources; and how to measure whether the new schedule improves speed while preserving necessary protection.

## 1. Practice Objectives

After this lesson, you can:

- Classify tests by feedback time, cost, dependencies, and risk level.
- Design a testing schedule for commits, pull requests, integration, release, and post-deployment.
- Define quality gates for each stage with pass, block, and warning conditions.
- Calculate pipeline time budgets, including parallel job execution.
- Establish rules for handling failed, blocked, flaky, skipped, and exception states.
- Assign owners to each stage, test suite, and promotion decision.
- Design reports and metrics to evaluate effectiveness after rollout.
- Produce an implementable and reviewable plan.

Deliverables are a pipeline schedule, a quality gate matrix, a flow diagram, failure-handling rules, and a measurement plan. Numbers in the examples are assumptions for practice; when applying to a real system, replace them with your team's data.

## 2. Exercise Context

Suppose you are responsible for the testing strategy of an Order service in an e-commerce platform. The service receives order creation requests, checks inventory, calculates fees, calls a payment provider, and emits events for other services to process.

The team's current pipeline has these characteristics:

- Multiple commits daily and roughly 20–30 pull requests per day.
- The PR pipeline currently takes 35–50 minutes, with first feedback typically arriving after 15 minutes.
- Unit tests run fast, though some require a database or mocked clock.
- API and contract tests need dependent services or ephemeral containers.
- Integration tests use a database and a message broker.
- Payment E2E uses a third-party sandbox that is occasionally unstable.
- Security scans run after most tests, so issues are discovered quite late.
- Some suites run in parallel but contend for runners and data.
- Releases are planned weekly; hotfixes may be needed during incidents.

Critical journeys and risks:

| ID | Journey/risk | Consequence of failure |
|---|---|---|
| J-01 | Create and confirm order | Users cannot buy items or orders enter wrong states |
| J-02 | Payment and callback handling | Duplicate transactions, lost confirmations, or wrong payment status |
| J-03 | Update and reserve inventory | Overselling or reservations not released |
| R-01 | Accessing another tenant's/user's orders | Data exposure and authorization breach |
| R-02 | Payment callback redelivered | Duplicate transactions or multiple order updates |
| R-03 | Peak load exhausts connections | Rising errors, timeouts, and backlogs |
| R-04 | Migration corrupts order data | Lost or corrupted transaction history |

Not every test needs to run on every commit. However, severe risks must retain appropriate controls and must not vanish just to shorten the pipeline.

## 3. Step 1 — Inventory Existing Tests and Data

Before designing a new schedule, list test suites and their properties. Gather CI run durations over a representative period rather than estimating from one favorable run.

### 3.1. Inventory table

For each suite, record:

- Name and objective.
- Test type.
- Protected risk or requirement.
- Current trigger.
- Typical p50/p90 duration or range.
- Required dependencies and data.
- Parallelizability.
- Fail, flaky, blocked, and retry rates.
- Importance to merge/release decisions.
- Owner and failure diagnostic process.

Example:

| Suite | Type | Typical duration | Dependencies | Primary objective |
|---|---|---:|---|---|
| Format/lint | Static check | 1 min | None | Conventions and basic errors |
| Compile/build | Build | 3 min | Dependency cache | Valid artifact |
| Unit | Unit | 4 min | Local fixtures | Logic and business rules |
| Component/API | Component/API | 6 min | Containers or stubs | Module and API behavior |
| Contract | Contract | 4 min | Contract registry/provider state | Consumer/provider compatibility |
| Integration | Integration | 10 min | Database, broker | Inter-component communication |
| E2E smoke | E2E | 8 min | Integration environment | Critical journeys |
| Full regression | Regression | 25 min | Full environment | Broad regression |
| Security scan | Security | 7 min | Source/dependencies/build | Vulnerabilities and misconfigurations |
| Load test | Performance | 20+ min | Dedicated environment | Capacity and SLOs |

Durations in the table do not automatically sum to total pipeline duration. When jobs run in parallel, completion time depends on the critical path, resources, and inter-job dependencies.

### 3.2. Categorizing by feedback speed

Group checks practically into three tiers:

- **Fast:** few dependencies, feedback within minutes, suited to frequent execution.
- **Medium:** requires ephemeral environments or services, suited to PRs or post-merge.
- **Slow/deep:** broad E2E, large regression, deep performance or security scans; run on a schedule, pre-release, or when risk demands.

This is an operational classification, not a value hierarchy. A slow check may protect a severe risk and must still run frequently enough.

### 3.3. Identifying mandatory checks

Flag tests protecting:

- Mandatory requirements or compliance obligations.
- Critical/High risks.
- Revenue-generating journeys or critical data mutations.
- API boundaries, schemas, or event contracts.
- Migrations and data integrity.
- Past bugs that caused incidents or severe defect escapes.

These checks must connect to appropriate quality gates. Never drop them solely due to execution time.

## 4. Step 2 — Define Feedback Time Targets

A testing schedule needs time targets at each control point. Targets should reflect feedback urgency and developers' ability to fix issues.

Example targets for the exercise:

| Control point | Feedback target | Meaning |
|---|---:|---|
| Commit/first feedback | Within 5 min | Catch syntax, build, and unit errors early |
| Pull request required checks | Within 15 min p90 | Reviewers do not wait overly long |
| Post-merge/integration | Within 30 min p90 | Verify interactions on integrated build |
| Release candidate | Within 60 min or set window | Gather sufficient evidence before release decision |
| Post-deployment | Smoke within first few minutes | Confirm target environment works |

These are assumed targets, not universal standards. Pick thresholds based on commit frequency, current wait times, runner costs, and consequences of late defect discovery.

### 4.1. Define time measurements clearly

For example, "PR feedback time" can be defined as:

\[
\text{PR Feedback Time} =
\text{Time required checks complete}
-
\text{Time PR is ready for checks}
\]

Clarify whether "ready for checks" means PR creation, leaving draft mode, or the latest commit push. Align on how to handle draft PRs, canceled jobs, and runner queue time.

Track at minimum:

- Queue wait time.
- Job execution time.
- Total time on the critical path.
- Time from initial run to reliable outcome.

A 3-minute job waiting 12 minutes for a runner still delivers slow 15-minute feedback.

### 4.2. Choose percentiles

Do not set targets using averages alone. Use median/p50 for typical experience and p90/p95 to see if most cases meet targets. With small sample sizes, report sample counts and do not treat percentiles as firm guarantees.

## 5. Step 3 — Allocate Checks Across Stages

Design the schedule so each stage has a goal, trigger, check set, time budget, blocking criteria, and owner.

### 5.1. Commit or push

Goal: detect defects closest to the time of change.

Run:

- Formatting and linting.
- Compiling/building affected modules.
- Fast unit tests and tests for changed logic.
- Fast static analysis or secret scanning.
- Basic config/schema checks.

Suggested budget: 3–5 minutes for first feedback. If unit suites exceed budget, analyze slow tests, fixtures, or dependencies; never delete important assertions just to meet time targets.

Gate:

- Build or compilation must pass.
- Blocking lint rules and critical unit tests must pass.
- Secrets or severe policy violations must block.
- Non-blocking warnings must have owners or handling rules.

### 5.2. Pull request

Goal: evaluate changes before merging.

Run:

- Unit suites for affected modules.
- Component/API tests.
- Contract tests for impacted interfaces.
- Selective integration tests with ephemeral databases/brokers.
- SAST and dependency scans per policy.
- Selective regression based on dependency graph and risk.

Suggested budget: p90 under 15 minutes for required checks. Broader suites can run post-merge if not hard PR gates, provided residual risks and reasons are defined.

Gate:

- Required checks complete and pass.
- No unresolved Critical/High defects without authorized acceptance.
- Critical contracts/APIs are not broken.
- Skipped, blocked, or quarantined tests are visibly reported.
- Branch-policy reviews and approvals are complete.

### 5.3. Post-merge or integration

Goal: verify the integrated build and components working together.

Run:

- Build an immutable artifact from the merged commit.
- Full integration tests against databases, brokers, and related services.
- System tests for critical flows.
- E2E smoke for order creation, payment, and status updates.
- Migration tests on representative data when schemas change.
- Appropriate resilience or performance checks.

Suggested budget: p90 within 30 minutes. Suites can be sharded, while avoiding data and environment contention.

Gate:

- Artifact has clear commit/version metadata.
- Critical integration tests pass.
- No severe data integrity errors.
- High-priority E2E journeys pass or hold valid exception decisions.
- Logs, metrics, and traces suffice for diagnosis.

### 5.4. Release candidate

Goal: decide whether the build has sufficient evidence to deploy.

Run:

- Full regression suite matching release scope.
- E2E for Critical journeys.
- Deep security scans or required security tests.
- Performance/load tests when changes affect capacity.
- Migration rehearsals, backup/restore, or compatibility checks.
- Config, secrets, feature flags, runbooks, and alert checks.

Gate:

- Policy-mandated hard gates pass.
- Residual risks are assessed by owners.
- Exceptions carry ID, approver, mitigation, and expiry date.
- The exact tested artifact is the artifact promoted.
- Rollout, stop, and recovery plans exist.

### 5.5. Post-deployment

Goal: verify the release in the target environment.

Run:

- Health/readiness checks.
- Safe smoke tests for APIs and core journeys.
- Migration and data state verification.
- Monitoring error rate, latency, saturation, queues, and logs.
- Synthetic transactions if permitted and creating no real side effects.

Gate:

- Health/readiness passes.
- Metrics stay within defined thresholds during the observation window.
- No severe data, security, or critical-journey failures appear.
- Canary expands only when authorized people confirm conditions.

## 6. Sample Pipeline Schedule

The table below consolidates decisions into an actionable schedule.

| Stage | Trigger | Checks | Target budget | Gate | Primary owner |
|---|---|---|---:|---|---|
| Commit | Push/commit | Lint, compile, fast unit, secret check | 5 min | Build and critical tests pass | Developer |
| PR | PR open/update | Module unit, API, contract, SAST, selective regression | 15 min p90 | Required checks pass, review done | PR owner/QA |
| Integration | Merge | Build artifact, integration, system smoke, related migrations | 30 min p90 | Critical integration tests pass | Service team |
| Release candidate | RC created | Full regression, Critical E2E, risk-based security/perf | 60 min or dedicated schedule | Release gates pass, risk owners confirm | Release owner |
| Post-deploy | Deploy/canary | Readiness, smoke, synthetic, observability | 5–10 min initial | Metrics and journeys within thresholds | SRE/on-call |
| Scheduled | Nightly/weekly | Full regression, compatibility, soak, deep scans | Per window | Issues created and triaged | QA/platform |

Some checks can run across multiple stages for different purposes. For instance, PR contract tests verify consumer changes; post-merge contract verification validates the integrated artifact; post-deploy checks confirm target environment configuration.

### 6.1. Scheduled checks

Not every slow suite must run on every PR. Schedule:

- Full regression nightly or aligned with release cadence.
- Performance/soak tests in a dedicated environment.
- Compatibility tests across version matrices.
- Deep security scans on schedule and upon risky changes.
- Backup restoration and disaster recovery drills per plan.

Scheduled results must link to the exact commit, artifact, and version. If code changes after a run, never reuse old results as automatic evidence for a new release.

## 7. Step 4 — Design Quality Gates

A quality gate is the set of conditions determining whether a pipeline advances, stops, or requires review. Each gate needs:

- Name and objective.
- Applicable scope.
- Pass conditions.
- Fail/block conditions.
- Warning thresholds.
- Evidence sources.
- Owner.
- Exception handling rules.
- Action when the gate fails.

### 7.1. Gate classification

| Type | Meaning | Example |
|---|---|---|
| Hard gate | Stops promotion if unmet | Mandatory unit test fails; secret detected; severe authorization flaw |
| Conditional gate | Proceeds only with mitigation and authorized approval | Vendor sandbox temporarily down, yet substitute evidence and limited rollout exist |
| Advisory gate | Warning to monitor, does not auto-block | Maintainability warning not exceeding threshold |
| Operational gate | Condition during deployment/operation | Error rate or latency exceeds threshold, halting canary |

Never downgrade a hard gate to advisory merely because a release is late. Policy changes require review and approval before taking effect.

### 7.2. Grounding thresholds

Thresholds can derive from:

- SLOs or SLAs.
- Baselines and historical variance.
- Risk severity.
- Detectability and recoverability.
- Cost of false positives vs. false negatives.
- Legal, contractual, or policy obligations.

For example, set p95 latency, error rate, or test coverage thresholds based on your system's data. Never adopt an arbitrary number from another project without checking workload and environment.

### 7.3. Avoid overly broad gates

A gate saying "all tests must be green" sounds clear yet may lack precision. Specify:

- Which tests are mandatory at this stage?
- Which tests run only on schedule?
- Which tests are quarantined?
- Which tests can be skipped with approval?
- Which results belong to the current build?
- How the gate behaves when data is missing or test systems are unavailable?

Gates should reflect real policy rather than relying on operators remembering informal exceptions.

## 8. Rules for Handling Test Statuses

Do not collapse every status into a binary pass/fail. Define actions for each status:

| Status | Meaning | Suggested action |
|---|---|---|
| Passed | Test ran and met criteria | Proceed if other gates pass |
| Failed | Test ran and found deviation | Block per severity; file defect and investigate |
| Blocked | Could not run due to environment/data/dependency | Do not count as pass; fix root cause or evaluate exception |
| Flaky | Unstable results across equivalent runs | Log, investigate, and track; never hide with retries |
| Skipped | Did not run due to config or condition | Verify reason, missing scope, and authorization |
| Quarantined | Temporarily isolated confirmed-unreliable test | Surface gap, owner, and fix deadline |
| Cancelled | Aborted by user or orchestration | Determine whether a rerun is required |

### 8.1. Controlled retries

Retries help distinguish transient failures from deterministic bugs, yet must never turn retries into silent passes. Preserve first-run results, retry counts, and final outcomes. If a mandatory test passes only after retry, define whether that is acceptable and track flaky rates.

### 8.2. Quarantine

When quarantining:

- Record test ID and reason.
- Assign fix owner and deadline.
- Identify affected requirements/risks/journeys.
- Select substitute checks if available.
- Surface status on the release dashboard.
- Rerun and un-quarantine once stability evidence exists.

Never mass-quarantine tests to turn a pipeline green. If many tests fail due to a shared environment problem, fix the environment root cause.

### 8.3. Time-bounded exceptions

A conditional gate requires an exception ID, scope, approver, mitigation, owner, and expiration date. Pipelines must check that exceptions remain valid before allowing progression. Exceptions never alter original test results.

## 9. Step 5 — Calculate Critical Path and Allocate Resources

Total pipeline duration is not the simple sum of test durations when parallel execution exists.

### 9.1. Calculating the critical path

Suppose:

- Lint and compile run in parallel, taking 1 and 3 minutes.
- Unit tests start after compile, taking 4 minutes.
- API and contract tests run in parallel after unit, taking 6 and 4 minutes.
- Integration tests run after API/contract, taking 10 minutes.

The duration along the dependency chain is:

\[
T = \max(1,3) + 4 + \max(6,4) + 10 = 23 \text{ minutes}
\]

If independent jobs run concurrently with integration and finish before the aggregation gate, actual duration depends on the longest branch. Use a DAG to reveal the critical path instead of summing all jobs.

### 9.2. Controlling resource contention

Parallelism reduces time yet increases contention. Monitor:

- Runner CPU, RAM, and throttling.
- Database connections, locks, and I/O.
- Browser workers and session counts.
- Network, sockets, and API quotas.
- Shared data and collision risks.
- Queue time and pending jobs.

Cap concurrency based on real resources. Use isolated namespaces, schemas, tenants, or datasets when needed. Tests intentionally verifying race conditions may share data but must be explicitly designed to do so.

### 9.3. Optimizing the real bottleneck

If queue time is high, adding runners or adjusting schedules helps. If one suite dominates the critical path, optimize that suite. If the database is saturated, adding more parallel jobs can make the pipeline slower. Always measure before changing.

## 10. Step 6 — Diagram the Pipeline and Gates

The diagram below illustrates a reference pipeline. Independent jobs run in parallel; gates open only when mandatory stage conditions pass.

~~~mermaid
flowchart TD
    A["Commit / Push"]
    B["Lint + Secret scan"]
    C["Compile / Build"]
    D["Unit tests"]
    E{"Commit gate"}
    F["Pull request"]
    G["API + Component"]
    H["Contract tests"]
    I["SAST + Dependency scan"]
    J{"PR gate + review"}
    K["Merge"]
    L["Build immutable artifact"]
    M["Integration tests"]
    N["System / E2E smoke"]
    O{"Integration gate"}
    P["Release candidate"]
    Q["Regression + E2E Critical"]
    R["Security / Performance / Migration"]
    S{"Release Go/No-Go"}
    T["Deploy canary"]
    U["Readiness + Smoke + Metrics"]
    V{"Operational gate"}
    W["Expand rollout"]
    X["Halt rollout / Rollback / Incident"]
    A --> B
    A --> C --> D
    B --> E
    D --> E
    E -->|Pass| F
    E -->|Fail| X
    F --> G
    F --> H
    F --> I
    G --> J
    H --> J
    I --> J
    J -->|Pass| K --> L
    J -->|Fail| X
    L --> M
    L --> N
    M --> O
    N --> O
    O -->|Pass| P
    O -->|Fail| X
    P --> Q
    P --> R
    Q --> S
    R --> S
    S -->|Go| T --> U --> V
    S -->|No-Go| X
    V -->|Pass| W
    V -->|Fail| X
~~~

The diagram serves as a discussion baseline. During implementation, add specific triggers, dependencies, timeouts, cancellation policies, notifications, and artifact links.

## 11. Step 7 — Build the Quality Gate Matrix

Populate the matrix for your team's pipeline. Example:

| Gate | Pass conditions | Blocking conditions | Confirming owner |
|---|---|---|---|
| Commit gate | Build, lint, and critical unit pass | Compile fail, secret, Critical test fail | Developer/CI |
| PR gate | Required checks pass, review complete | Contract break, High/Critical security, mandatory test fail | PR owner/QA/Security |
| Integration gate | Valid artifact, integration and smoke pass | Data, communication, or critical journey failures | Service owner/QA |
| Release gate | Regression and mandatory checks pass, risk review done | Hard gate fail, unaccepted risk | Release decision owner |
| Operational gate | Readiness and metrics within thresholds | Error/latency/data integrity breaches | SRE/on-call |

### 11.1. Template for defining a gate

~~~yaml
gate:
  id: PR-QUALITY-GATE
  stage: pull-request
  scope:
    - order-service
  required_checks:
    - unit-critical
    - api-contract
    - sast
  blocking_conditions:
    - critical_test_failed
    - incompatible_contract
    - secret_detected
  advisory_conditions:
    - maintainability_warning
  exception_policy:
    requires_id: true
    requires_approver: true
    requires_expiry: true
  owner: service-team
~~~

This structure is illustrative, not a schema for a specific CI platform. In real implementation, translate it into tool-supported configuration and review bypass permissions.

### 11.2. Verify gates are testable

For each condition, answer:

- Where does the data come from?
- How is the condition computed?
- Who has permission to change thresholds?
- How does the gate behave when data is missing?
- Can decisions be reproduced from logs?
- Can it be bypassed, and who approves?
- How long is evidence retained?

If answers are vague, the gate is not ready for the pipeline.

## 12. Step 8 — Assign Roles and Failure-Handling Procedures

| Activity | Developer | QA/Test owner | Security | SRE/Platform | Release owner |
|---|---|---|---|---|---|
| Fix build/unit errors | A/R | C | I | C | I |
| Investigate flaky tests | R | A/R | I | C | I |
| Remediate vulnerabilities | R | C | A | C | I |
| Fix environments/runners | C | C | I | A/R | I |
| Evaluate regressions | R | A/R | C | C | I |
| Release decision | C | C | C | C | A |
| Halt rollout | R | C | C | A/R | I |

Adjust this matrix per policy. Every activity must have one clear final accountable person.

### 12.1. Procedure on failure

1. The pipeline preserves original results and stops at the corresponding gate.
2. Create or update a defect with test ID, run ID, commit, and logs.
3. Classify whether the cause is product, test, data, environment, or dependency.
4. Assign owner and priority.
5. Fix the root cause and rerun the necessary scope.
6. Verify the gate reopens with fresh evidence.

### 12.2. Procedure when blocked

Being unable to run a test does not mean the test passed. The environment or dependency owner must resolve it. If there is reason to proceed with release anyway, evaluate an exception per policy, explicitly documenting missing evidence and mitigation.

### 12.3. Procedure on disagreement

QA may recommend No-Go while product wants to proceed. Parties review hard gates, risks, evidence, and authority. Never treat silence as consent. The decision owner records the decision, conditions, and accountable individuals.

## 13. Step 9 — Measure Effectiveness of the New Schedule

After deploying the schedule, compare against baseline using identical definitions.

### 13.1. Primary metrics

- PR feedback time p50/p90.
- Total critical path duration.
- Queue time and execution time.
- Percentage of required checks completing within target.
- Time from failure to owner assignment.

### 13.2. Guardrail metrics

- Post-merge/post-release defect escapes.
- Risk coverage for High/Critical risks.
- Skipped, blocked, flaky, and quarantined test rates.
- Rollback/hotfix rate.
- Percentage of critical journeys with passing evidence.
- Runner costs and test maintenance time.

### 13.3. Before-and-after comparison

Illustrative example:

| Metric | Before | After | Interpretation |
|---|---:|---:|---|
| PR feedback p90 | 28 min | 14 min | Speed improved |
| Critical path | 42 min | 26 min | Total duration dropped |
| Flaky rate | 3.5% | 2.0% | Better stability |
| Tests skipped | 0.4% | 1.6% | Needs investigation for skip spike |
| Defect escapes/100 PRs | 2.0 | 2.4 | Guardrail degraded |
| High/Critical risk coverage | 98% | 92% | Insufficient grounds to expand |

Results show the new schedule is faster yet shows signs of shrinking coverage and rising defect escapes. Do not declare success based solely on speed. Investigate why tests were skipped, restore high-risk checks, and re-measure.

### 13.4. Expansion criteria

Expand the new schedule only when:

- Speed metrics meet targets.
- Hard gates still protect mandatory requirements and risks.
- Guardrails do not breach thresholds.
- Skipped/quarantined tests have owners and deadlines.
- Pipeline resources are stable.
- Evidence holds across enough runs and representative cycles.

## 14. Group Hands-On Exercises

Run the exercises in a workshop or split into short sessions.

### Part A — Inventory

1. List at least 8 existing or planned test suites.
2. Record p50/p90 duration, dependencies, and owner.
3. Flag tests protecting Critical/High risks.
4. Identify tests currently flaky, blocked, or skipped.

Deliverable: test suite inventory table.

### Part B — Design the schedule

1. Pick triggers for commit, PR, merge, release, and post-deploy.
2. Assign each suite to a stage.
3. Define feedback budgets and critical path.
4. Pick parallel suites and concurrency limits.
5. Schedule full regression, performance, and deep security tests.

Deliverable: pipeline schedule table.

### Part C — Design quality gates

1. Write pass and block conditions for each stage.
2. Distinguish hard, conditional, advisory, and operational gates.
3. Define handling for fail, blocked, flaky, skipped, and quarantine.
4. Define bypass permissions, approvers, and exception expirations.
5. Assign gate owners and failure actions.

Deliverable: gate matrix and status handling rules.

### Part D — Scenario checks

Handle these scenarios:

**Scenario 1:** A Critical unit test fails on a PR. The developer claims the test failed due to the CI runner's clock.

- Which gate blocks?
- What evidence is needed to classify test bug vs. product bug?
- Who owns the investigation?
- What conditions allow rerunning?

**Scenario 2:** The payment sandbox is disrupted before release; contract tests pass, yet E2E has not run.

- Is E2E a hard gate?
- Are substitute checks available?
- Who has authority to accept risk?
- What are the mitigation, rollout limits, and expiry date?

**Scenario 3:** The pipeline is 30% faster, yet skipped tests tripled.

- Can you conclude an improvement occurred?
- Which test groups must be analyzed?
- Which guardrails were violated?
- What criteria must be met before expanding?

**Scenario 4:** Post-deploy, error rate spikes above threshold in canary.

- Who has authority to halt?
- Where are thresholds and observation windows defined?
- Rollback or roll-forward?
- What evidence must be saved and who must be notified?

Deliverable: decisions and rationales for each scenario.

### Part E — Measurement plan

1. Pick a baseline covering at least one representative cycle.
2. Lock definitions for PR feedback p90, defect escape, and risk coverage.
3. Identify primary metrics and guardrails.
4. Set trial duration and minimum observation counts.
5. Identify who aggregates data and who decides whether to keep/expand the new schedule.

Deliverable: before/after evaluation plan.

## 15. Template for Feedback Schedule and Quality Gates

Use the template below as a starting point:

~~~text
PIPELINE: <service/repository>
VERSION: <policy version>
OWNER: <pipeline owner>

GOAL:
  - First feedback target:
  - PR required-check target:
  - Integration target:
  - Release readiness target:

STAGE:
  name:
  trigger:
  required_checks:
  scheduled_checks:
  time_budget:
  blocking_conditions:
  advisory_conditions:
  evidence_location:
  responsible:
  accountable:
  failure_action:
  exception_policy:

OBSERVABILITY:
  - queue_time
  - execution_time
  - critical_path
  - pass_fail_blocked_skipped
  - flaky_rate
  - defect_escape
  - risk_coverage

REVIEW:
  baseline_window:
  evaluation_window:
  guardrail_thresholds:
  review_owner:
  decision_date:
~~~

Each stage should have its own entry. Never leave owner or blocking conditions blank on critical gates.

## 16. Self-Assessment Criteria

Evaluate your design against these questions:

| Criterion | Met when |
|---|---|
| Staged feedback | Fast checks run early; broad suites have clear schedules and reasons |
| Risk coverage | Critical/High risks have appropriate tests or controls |
| Timing | Budgets, definitions, and p50/p90 measurements exist |
| Quality gates | Each stage has explicit pass/block/advisory rules |
| Test statuses | Fail, blocked, flaky, skipped, and quarantined are distinguished |
| Resources | Concurrency and data are managed |
| Ownership | Responsible and Accountable are assigned per decision |
| Exceptions | Carry ID, approver, mitigation, owner, and expiry |
| Traceability | Results link to commit, build, artifact, and release |
| Measurement | Baselines, guardrails, and expansion criteria exist |

If any criterion is unmet, record the gap and required action. Never mark a criterion met just because a placeholder exists in the document.

## 17. Design Mistakes to Avoid

- **Putting every test on PRs:** slows feedback and builds long queues.
- **Running only fast tests:** misses integration, migrations, E2E, and non-functional risks.
- **No scheduled runs:** slow suites get forgotten or run only right before release.
- **Gates without owners:** when they fail, nobody takes responsibility.
- **Treating blocked as passed:** creates invisible evidence gaps.
- **Retrying until green:** hides flaky tests and distorts signals.
- **Indefinite quarantine:** turns temporary exceptions into permanent ignores.
- **Measuring averages only:** hides queue times and slow tails.
- **Unbounded parallelism:** runners, databases, or data contend.
- **Arbitrary gate thresholds:** fail to reflect baselines or risks.
- **Rebuilding artifacts after testing:** release may differ from the verified artifact.
- **Skipping guardrails:** pipeline speeds up while quality degrades.
- **No halt authority:** slow response when post-deploy metrics breach thresholds.

## 18. Practice Completion Checklist

- [ ] Inventoried suites, durations, dependencies, statuses, and owners.
- [ ] Categorized fast, medium, and deep checks.
- [ ] Identified mandatory requirements, risks, and journeys.
- [ ] Set feedback targets per stage.
- [ ] Defined measurements for queue time, execution time, and critical path.
- [ ] Allocated tests across commit, PR, integration, release, and post-deploy.
- [ ] Scheduled full regression and deep checks.
- [ ] Defined hard, conditional, advisory, and operational gates.
- [ ] Every gate has pass, block, evidence, and owner defined.
- [ ] Defined handling for fail, blocked, flaky, skipped, and quarantined.
- [ ] Exceptions carry ID, approver, mitigation, and expiry.
- [ ] Controlled concurrency, runners, and shared data.
- [ ] Diagrammed the pipeline showing dependencies and critical path.
- [ ] Created a RACI or ownership table.
- [ ] Defined halt, rollback, and continue-rollout authority.
- [ ] Selected primary metrics and guardrails.
- [ ] Established baseline, measurement windows, and expansion criteria.
- [ ] Saved schedule, gate, and decision templates for team use.

## 19. Deliverables

Upon finishing this practice, the team should hand over at minimum:

1. **Test suite inventory:** name, goal, duration, dependencies, owner, and risk level.
2. **Feedback schedule:** triggers, stages, suites, budgets, and periodic schedules.
3. **Quality gate matrix:** pass/block/advisory conditions, evidence, and decision authority.
4. **Pipeline diagram:** dependencies, parallel branches, and critical path.
5. **Status handling rules:** fail, blocked, flaky, skipped, quarantine, and exceptions.
6. **Ownership matrix:** executors, accountable owners, and approvers.
7. **Measurement plan:** baselines, metrics, guardrails, timeframes, and evaluation criteria.
8. **Action list:** gaps, owners, and completion deadlines.

A good feedback schedule delivers easy-to-catch errors to developers early, keeps deep checks at the right control points, and clarifies what lets changes advance. Good quality gates protect critical risks, transparently surface what remains unverified, and permit exceptions only within accountable bounds. When schedules, gates, owners, and metrics are designed together, the pipeline supports both development velocity and trustworthy evidence for quality decisions.
