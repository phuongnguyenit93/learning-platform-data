# Distinguishing Execution Progress from Quality Evidence

Within the **VALIDATION_TESTING_STRATEGY** module, test reporting must answer two separate questions: how much work the team has completed, and what evidence currently exists regarding product quality. **Execution progress** describes the completion level of planned activities or work scope. **Quality evidence** consists of verifiable results tied to specific requirements and conditions, helping evaluate how well the product meets criteria.

The two concepts are related, yet they do not replace one another. A team can complete 100% of planned test cases yet uncover many severe defects. Conversely, a handful of critical checks may already provide solid evidence on key risks even while remaining tests are unfinished. If a report presents only a figure like “80% complete” or “95% pass,” readers may mistake progress for quality, or pass rate for release readiness.

This lesson guides how to define and measure progress, identify quality evidence, link both types of information in reports, avoid misleading metrics, and apply them in management decisions. The goal is helping teams see where work stands, how thoroughly quality has been proven, what gaps remain, and what actions come next.

## 1. Distinguish two management questions

### 1.1. Progress answers “how much has been done?”

Progress describes the portion of work completed relative to a defined scope or plan. In testing, you can track:

- Requirements analyzed.
- Test conditions and test cases designed and reviewed.
- Data and environments prepared.
- Test cases executed.
- Automation developed and integrated.
- Defects verified, triaged, or retested.
- Reports and evidence records finalized.
- Activities blocked or awaiting dependencies.

Progress provides information about activities and work status. It tells what the team has done, how much work remains, and whether milestones are likely to be hit on time.

### 1.2. Quality evidence answers “what has been proven?”

Quality evidence consists of verifiable results and data supporting a conclusion about the product or process. Examples:

- A test case confirming a business rule.
- API outputs and data states proving a transaction was processed correctly.
- Contract tests proving a provider adheres to a defined contract.
- Performance reports showing latency under specific load conditions.
- Security check results confirming or uncovering risks.
- Accessibility evidence showing a journey can be completed via keyboard.
- Production monitoring data showing post-deploy error rates.
- Migration reports reconciling data before and after conversion.

Evidence can show criteria met or unmet. A well-reproduced, documented failing test remains crucial quality evidence because it demonstrates the product does not yet meet requirements.

### 1.3. Direct comparison

| Aspect | Execution progress | Quality evidence |
|---|---|---|
| Question | How far along is the work? | How well does the product meet criteria? |
| Measured subject | Activities, tasks, scope, and status | Behaviors, quality attributes, and risks |
| Data | Completed, remaining, blocked tasks, duration | Results, data, logs, traces, metrics, artifacts |
| Example | 80/100 test cases executed | 72 passed, 5 detected defects, 3 blocked |
| Meaning | Likelihood of completing the plan | Basis for drawing quality conclusions |
| What it does not prove | That the product is good or release-ready | That all work is done or on schedule |

A good report presents both perspectives and explains the relationship between them.

### 1.4. Completing work does not equal meeting quality

A test case can be marked “executed” yet provide no valid evidence if:

- Precondition data was wrong.
- The test ran against the wrong artifact version.
- The environment lacked required dependencies.
- Assertions failed to check the right criteria.
- Logs or observation data were missing.
- Results were logged manually without substantiation.

Similarly, marking an activity “reviewed” does not prove the content was reviewed thoroughly or findings were resolved. Completion status must have clear definitions and stay separate from quality conclusions.

## 2. Define measurable testing progress

### 2.1. Define scope and tracking units

Before calculating progress, clarify what forms the denominator. You can track by:

- Requirements or acceptance criteria.
- Test conditions.
- Test cases or test procedures.
- Test suites.
- E2E journeys.
- Automation tasks.
- Environment and data preparation items.
- Defects needing verification or retest.
- Deliverables such as reports or release packages.

Do not use one generic unit for all activities. “8 requirements,” “120 test cases,” and “4 environments” cannot be summed directly into one overall progress figure without weighted rules.

### 2.2. Define work statuses

A simple workflow can include:

- **Not started:** not yet begun.
- **Ready:** preconditions met to begin.
- **In progress:** currently being worked on.
- **Waiting:** awaiting an event or dependency.
- **Blocked:** unable to proceed due to an issue needing removal.
- **Review:** awaiting review or sign-off.
- **Done:** completed per definition of done.

For test execution, maintain separate statuses such as Pass, Fail, Blocked, Skipped, Not run, or Invalid. Never use “Done” in place of “Pass”: a test that executed and found a bug has completed the execution activity, yet its quality outcome is Fail.

### 2.3. Measure progress by counts

A simple formula:

```
Execution progress (%) =
    Validly executed test cases
    / Total test cases in scope
    × 100
```

For example, with 100 test cases in scope and 80 validly executed:

```
Execution progress = 80 / 100 × 100 = 80%
```

This number shows 80% of test cases have been executed. It does not show 80% passed, nor does it prove critical requirements are covered.

If a test was marked executed yet ran on the wrong build or lacked data, reclassify it per rules and exclude it from valid execution counts.

### 2.4. Measure progress by deliverable or activity

Track separately:

- 100% of requirements reviewed.
- 90% of test cases designed.
- 75% of test data ready.
- 60% of automation integrated.
- 80% of in-scope test cases run.
- 50% of defects needing retest verified.

These rates have different denominators. Display the metric name, numerator, denominator, and remaining status. Do not average these rates into an “overall progress” without an agreed weighting model.

### 2.5. Weighted progress

When work items vary in size, pre-agreed weights can be used:

```
Weighted progress (%) =
    Sum of weights of completed items
    / Total weight of all items
    × 100
```

For example, a checkout journey might carry weight 5 due to high risk, while a content check carries weight 1. Completing the checkout journey contributes more to progress under this model.

Record:

- How weights were determined.
- Who approved them.
- When scope was locked.
- Rules for adding, dropping, or modifying items.
- How partially finished work is handled.

Do not alter weights mid-cycle simply to make progress percentages look better. Weights reflect work prioritization plans; they do not replace quality evidence.

## 3. Identify quality evidence to collect

### 3.1. Start from requirements and risks

Every piece of evidence must connect to a specific quality question:

- Which business rule is being verified?
- Which quality attribute needs measurement?
- Which risk needs reduction?
- What are the conditions and acceptance thresholds?
- Which data source is authoritative?
- What evidence suffices for another person to verify the conclusion?

For example, for the requirement “do not create duplicate payment transactions on retry,” evidence might include requests sharing an idempotency key, responses, recorded transaction counts, final states, and ledger reconciliation. An HTTP success response alone is insufficient to prove no duplicate transaction occurred.

### 3.2. Types of evidence

| Evidence type | Examples | Question supported |
|---|---|---|
| Functional | Expected/actual outputs, business state | Does functionality obey rules? |
| API/contract | Requests, responses, schemas, error codes | Do components comply with contracts? |
| Data integrity | Before/after records, reconciliations | Is data accurate and consistent? |
| Performance | Latency, throughput, error rate | Does the system meet load targets? |
| Security | Findings, reproduction requests, configurations | Are security risks uncovered? |
| Accessibility | Keyboard navigation, screen reader, audits | Can users complete tasks per criteria? |
| Reliability | Restart, failover, recovery evidence | Does the system recover properly? |
| Operational | Logs, metrics, traces, alerts | Is the system observable and operable? |

One test suite can generate multiple types of evidence. Avoid storing many files without mapping which file supports which criterion.

### 3.3. Evidence requires context

Evidence should be attached to:

- Requirement or quality criterion ID.
- Test case and test run ID.
- Build, commit, or artifact digest.
- Environment and configuration.
- Data and initial state.
- Timestamp, time zone, and executing person or system.
- Tools and versions.
- Expected and actual results.
- Evidence storage location and limitations.

Missing context can render a screenshot or report meaningless once the application changes versions.

### 3.4. Distinguish passing evidence from defect-finding evidence

Quality evidence does not mean only “passing” evidence. Preserve all of:

- Results confirming criteria are met.
- Results showing criteria are unmet.
- Results lacking sufficient data to conclude.
- Results blocked by environment or dependencies.
- Results invalidated by flawed measurement methods.

A defect with strong reproduction evidence helps the team understand product boundaries and prioritize fixes. Never strip failing results from reports just to present positive progress.

## 4. Measure progress and quality with separate metrics

### 4.1. Progress metrics

Some progress metrics:

- Test design completion: percentage of test cases designed and reviewed.
- Test execution progress: percentage of test cases validly executed.
- Automation implementation progress: percentage of scenarios developed and integrated.
- Environment readiness: percentage of environment conditions ready.
- Defect retest progress: percentage of defects retested.
- Deliverable completion: percentage of reports or packages finalized.
- Blocked work: count and age of blocked items.
- Remaining work: remaining item count and effort.

Metrics must specify scope and calculation. For example, “Automation 70%” must explain what constitutes the denominator: the entire regression suite, high-risk subset, or cases selected for automation.

### 4.2. Quality metrics and signals

Depending on goals, track:

- Requirement coverage or risk coverage.
- Pass/fail/blocked/invalid test rates.
- Defects by severity and priority.
- Defect density or bug trends by component, when appropriately defined.
- Defect leakage and escaped defects.
- Defect reopen rate.
- Test suite stability.
- Latency, throughput, and error rate.
- Fulfillment of security, accessibility, and reliability criteria.
- Data reconciliation results.
- Post-deployment incidents and operational signals.

No single quality metric fits every product. Choose metrics matching the attributes requiring proof and reliable data sources.

### 4.3. Pass rate is not an overall quality score

Formula:

```
Pass rate = Pass / (Pass + Fail) × 100%
```

This calculation excludes Blocked, Skipped, and Not run from the denominator. Therefore, report the remaining statuses separately and explain conventions. If the organization uses a different denominator, state it explicitly.

Example:

- 100 test cases in scope.
- 80 tests validly executed.
- 72 Pass.
- 5 Fail.
- 3 Blocked.
- 20 Not run.

Pass rate among tests with Pass or Fail results is:

```
72 / (72 + 5) × 100% ≈ 93.5%
```

Execution progress is 80/100 = 80%. The two numbers describe two different things. Reporting 93.5% pass without mentioning 20 unrun tests and 3 blocked tests creates a false impression of verification depth.

### 4.4. Coverage does not equal correctness

Coverage can measure requirements, branches, lines of code, APIs, or risks linked to tests. High coverage does not automatically prove assertions are high-quality or data is sufficiently representative.

For example, a test can execute a line of code without checking the result. Thus, coverage is a scope signal that must be paired with criteria, outcomes, and evidence.

### 4.5. Combine leading and lagging indicators

- **Leading indicators:** early signals such as environment readiness, requirement quality, risk coverage, undesigned tests, and flaky rate.
- **Lagging indicators:** realized outcomes such as production escapes, incidents, customer bugs, rollbacks, and post-release fix costs.

Leading indicators support forecasting and proactive action; lagging indicators reveal real consequences and effectiveness. Do not rely solely on lagging indicators, because once defects reach production, the prevention window has passed.

## 5. Link progress to evidence without conflating them

### 5.1. Every completed activity must produce verifiable output

Minimum outputs can be specified for each work type:

| Activity | Progress definition of done | Related quality evidence |
|---|---|---|
| Requirement review | In-scope requirements reviewed | Decisions, open questions, acceptance criteria |
| Test design | Test cases created and reviewed | Requirement links, data, expected results |
| Environment prep | Environment ready per checklist | Versions, configs, health and dependency checks |
| Test execution | Tests validly run with status | Results, logs, traces, data |
| Defect retest | Retest completed | Fix, repro steps, post-fix outcome |
| Performance test | Measurement scenarios run per plan | Raw data, load model, metrics, conditions |
| Reporting | Report finalized and reviewed | Evidence links, limitations, conclusions |

This ensures progress yields tangible outputs. Still, “test cases created” only proves design work is finished, not that the product meets the criteria those cases will verify.

### 5.2. Use a traceability matrix

A matrix can link:

```text
Requirement / Risk
    -> Quality criterion
        -> Test condition / Test case
            -> Execution run
                -> Evidence
                    -> Result / Defect
                        -> Quality decision
```

The matrix exposes both completed work and evidence gaps:

- Requirement without test case: design gap.
- Test case exists but has not run: missing execution progress.
- Test ran but lacks evidence: insufficient basis.
- Evidence exists but outcome failed: criterion unmet.
- Passing evidence does not represent target environment: limitation to document.
- Criterion met but unreviewed by authorized owner: decision incomplete.

### 5.3. Classify evidence status separately

Maintain evidence statuses such as:

- **Not collected:** not yet gathered.
- **Collected:** gathered but not yet evaluated.
- **Validated:** checked for completeness and validity.
- **Accepted:** accepted as basis for a criterion within a defined scope.
- **Rejected:** unusable due to flawed method, missing context, or unreliability.
- **Superseded:** replaced by newer evidence.

Never mix these statuses with test execution statuses. A test may be completed while evidence remains unvalidated; evidence may be collected yet need review before guiding a decision.

### 5.4. Report percentages alongside gaps

Example:

- 80% of test cases executed.
- 93.5% pass among tests with Pass/Fail results.
- 3 tests blocked, 20 tests not run.
- 100% of Critical risks have reviewed evidence.
- 2 High risks unverified on real integration.
- 1 S1 defect open and blocking promotion.

This report shows execution progress is unfinished while part of critical risk already has evidence, alongside conditions blocking a decision. Release readiness cannot be concluded from pass rate alone.

## 6. Track progress across the testing lifecycle

### 6.1. Analysis and design phase

Progress can track:

- Requirements reviewed.
- Risks classified.
- Acceptance criteria clarified.
- Test conditions and test cases designed.
- Test data requirements identified.
- Test cases peer-reviewed.

Quality evidence in this phase includes traceability, clear criteria, business examples, and review outcomes. This is evidence of test design readiness, not evidence of the product executing properly.

### 6.2. Preparation phase

Progress can track:

- Environments provisioned.
- Accounts and permissions set up.
- Data generated.
- Tools and runners configured.
- Scripts integrated.
- Environment smoke checks completed.

Evidence requires versions, configs, dependency health, data, and readiness check results. An “allocated” environment does not equate to an environment fit for measurement or testing.

### 6.3. Execution phase

Progress tracks executed, remaining, and blocked test counts plus execution time. Evidence includes:

- Individual test results.
- Requests/responses or actions.
- Before and after data.
- Logs, traces, and artifacts.
- Environment and version.
- Validity check outcomes.

Preserve both passes and failures. Do not strip failing tests from metrics simply because bugs are known or awaiting fixes.

### 6.4. Defect handling and retest phase

Progress tracks:

- Defects triaged.
- Defects assigned.
- Defects in fixing.
- Defects with deployed fixes.
- Defects retested.
- Defects closed or reopened.

Quality evidence includes reproduction steps, root cause if known, commit/build containing the fix, retest results, and regression results. “Developer fixed” is a work status; “defect no longer reproduces and causes no regressions within tested scope” is an evidence-based conclusion.

### 6.5. Reporting and release phase

Progress tracks report completion, review, and sign-off. Evidence must summarize:

- Met/unmet criteria.
- Tested and untested risks.
- Open defects by severity/priority.
- Environment limitations.
- Non-functional metrics.
- Risk acceptance decisions.
- Post-deployment evidence if applicable.

A completed report does not imply all criteria passed. A report can be accurately completed by documenting which criteria remain unverified.

## 7. Build progress and quality dashboards

### 7.1. Separate display panels

A useful dashboard should have at least two panels:

**Progress and workflow**

- Test case scope.
- Test design completion.
- Execution progress.
- Automation progress.
- Blocked item count and wait age.
- Actual vs. planned effort.
- Projected completion date.

**Evidence and quality status**

- Requirement/risk coverage.
- Pass, fail, blocked, skipped, and invalid counts.
- Defects by severity and priority.
- Verified quality criteria.
- Evidence awaiting review or rejected.
- Residual risks and limitations.
- Performance/security/reliability indicators.

Both panels should link via shared requirement, test run, and release IDs so readers can drill from summaries to detailed evidence.

### 7.2. Display denominators and definitions

Never show “90%” without saying of what. Every rate should display:

- Metric name.
- Numerator and denominator.
- Scope.
- Update timestamp.
- Statuses excluded from denominator.
- Calculation rule.
- Data source.

For instance, “90% executed” must specify 90/100 test cases validly executed, and clarify whether 5 blocked and 5 unrun are split out separately.

### 7.3. Use trends instead of a single snapshot

A point-in-time dashboard snapshot does not show whether progress is accelerating or stalling. Track over time:

- Daily execution progress.
- Defect discovery and closure trends.
- Flaky rate.
- Blocked time.
- Requirement/risk coverage.
- Successful retest rate.
- Performance trends.
- Post-release defect leakage.

Trends expose situations where progress climbs while quality stagnates, or pass counts rise because test scope shrank.

### 7.4. Avoid dashboards that encourage wrong behavior

Rewarding only pass rates or executed counts may inadvertently lead teams to:

- Drop hard or high-risk tests.
- Weaken assertions so tests pass easily.
- Flip failing tests to skipped.
- Close defects before retesting.
- Add trivial tests without increasing risk coverage.

Dashboards should reflect quality across multiple evidence sources and expose unknowns rather than optimizing a single number.

## 8. Use progress and quality data in decisions

### 8.1. Forecast work completion

Progress helps forecast:

- Remaining effort.
- Additional capacity needed.
- Dependencies that may cause delays.
- Blocked work.
- Projected completion date.

Forecasts must recognize remaining work may be harder than completed work. For instance, easy tests often run first; remaining items may involve complex integrations, security, or tricky data. Do not linearly extrapolate from early velocity when difficulty is uneven.

### 8.2. Assess quality readiness

Quality evidence helps answer:

- Have critical criteria been verified?
- What gaps remain in Critical/High risks?
- Are severe defects still open?
- Is evidence valid and tied to the right artifact?
- Is the environment representative enough for conclusions?
- Are there exceptions or accepted risks?

A project can be on schedule yet not release-ready. Conversely, critical criteria may pass even before full test execution finishes; any decision then must follow policy and authorized owners.

### 8.3. Never use progress in place of quality gates

For example, “95% of tests executed” is not automatic grounds to release if the remaining 5% cover authorization or critical migrations. Quality gates must rely on defined criteria and risks.

Likewise, “100% test pass” is insufficient if the suite fails to cover critical requirements, uses the wrong artifact, or has invalid evidence.

### 8.4. Report risks and conditional decisions

When gaps remain, report:

- Incomplete work items.
- Criteria lacking evidence.
- Reasons and impact.
- Compensating or mitigating measures.
- Authorized risk acceptor.
- Conditions or deadlines for re-evaluation.

Do not fold unverified items into “conditionally passed” without an explicit decision and risk owner.

## 9. Comprehensive example: release candidate regression report

Suppose a release candidate has 100 test cases in scope, spanning checkout, order management, authorization, and reporting journeys.

### 9.1. Progress report

| Activity | Planned | Actual | Progress |
|---|---:|---:|---:|
| Requirement and risk review | 20 | 20 | 100% |
| Test case design | 100 | 100 | 100% |
| Data preparation | 10 sets | 10 sets | 100% |
| Test execution | 100 | 80 | 80% |
| Retest fixed defects | 8 | 5 | 62.5% |
| Final report | 1 | 0 | 0% |

Rows have different units and cannot be summed directly into one total percentage. The table shows which activities finished and what remains.

### 9.2. Quality evidence

Among the 80 validly executed tests:

- 72 Pass.
- 5 Fail.
- 3 Blocked.
- 20 Not run.

Pass rate over tests with Pass/Fail results is 93.5%. However:

- One S1 authorization defect remains open.
- Two High-risk tests are blocked due to the sandbox.
- 20 tests have not run, including migration and reporting tests.
- 5 defects have fixes, yet only 5/8 have been retested.

Thus, 93.5% cannot be interpreted as “93.5% quality achieved” or “release ready.” Evidence shows passing behaviors, detected defects, and major gaps.

### 9.3. Appropriate management conclusion

A grounded conclusion might state:

> Test design and data preparation are complete; 80% of in-scope test cases have been validly executed. Among tests with Pass/Fail results, the pass rate is 93.5%. However, one S1 authorization defect remains open, two High-risk checks are blocked, and 20 tests have not run. There is insufficient evidence to recommend promotion. The team must resolve the S1 defect, restore the sandbox, complete migration and reporting checks, and then re-evaluate the quality gate.

This conclusion clearly separates work progress from proven quality and required actions.

## 10. Common mistakes

1. **Equating progress with quality:** assuming finishing lots of work means the product is good.
2. **Using pass rate as progress:** ignoring unrun tests and preparation work.
3. **Using execution progress as release readiness:** ignoring failures, risks, and evidence.
4. **Failing to define denominators:** percentages cannot be compared or audited.
5. **Merging Pass, Blocked, and Skipped:** distorts result meanings.
6. **Counting executed tests without checking validity:** including runs on wrong builds or missing data.
7. **Storing only aggregate results:** unable to trace back to test cases, data, and source evidence.
8. **Ignoring severe defects due to high pass rates:** using averages to mask critical risks.
9. **Summing percentages across different units:** creating ungrounded overall progress numbers.
10. **Changing scope or weights mid-cycle unrecorded:** artificially inflating progress.
11. **Tracking only activities, not evidence gaps:** losing sight of what remains unproven.
12. **Dashboards showing only green:** hiding blocked, invalid, environment limits, and residual risks.
13. **Closing defects to boost progress:** lacking retest evidence.
14. **Using metrics to rank individuals:** creating incentives to game numbers instead of improving quality.

## 11. Checklist for distinguishing execution progress from quality evidence

- [ ] Progress and quality are defined as two separate information groups.
- [ ] Scope, units, and denominators of every progress metric are defined.
- [ ] Work statuses separate Not started, In progress, Waiting, Blocked, Review, and Done.
- [ ] Execution statuses separate Pass, Fail, Blocked, Skipped, Invalid, and Not run.
- [ ] Every quality criterion links to requirements, risks, and test cases.
- [ ] Evidence carries build, artifact, environment, data, timestamp, and collection source.
- [ ] Failed results and gaps are retained in reports.
- [ ] Pass rate follows clear rules and displays its denominator.
- [ ] Coverage is interpreted as scope, not proof of correctness.
- [ ] Progress metrics are never used in place of quality gates.
- [ ] Evidence has separate collected, validated, and accepted statuses where needed.
- [ ] Dashboards show progress, quality, blocked work, and residual risks.
- [ ] Progress weights are agreed upon and changes carry history.
- [ ] Completion forecasts factor in remaining task difficulty and dependencies.
- [ ] Promotion decisions rely on criteria and valid evidence.
- [ ] Exceptions have an acceptor, rationale, and follow-up measures.
- [ ] Reports clearly state what is done, what is proven, and what remains unverified.

Distinguishing execution progress from quality evidence helps teams avoid confusing work done with results proven. When progress is measured against clear work scope and quality is evaluated via evidence tied to criteria and risks, reporting becomes more honest, forecasts become better grounded, and release decisions accurately reflect what the team knows.
