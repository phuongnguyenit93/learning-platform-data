# Selecting Cases by Execution Frequency, Stability, and Feedback Value

Test automation is valuable when it helps a team obtain quality evidence quickly, repeatably, and reliably throughout development. However, not every test case should be automated. A case that runs only a few times a year, depends on hard-to-control environments, or produces hard-to-diagnose results may cost more to build and maintain than the value it delivers.

When selecting candidates, teams need to consider three main factors: **execution frequency**, **stability**, and **feedback value**. Frequency indicates how often a check is performed and how much repetitive effort can be saved. Stability indicates whether results are reliable and reproducible. Feedback value reflects how effectively the check detects critical risks or defects, explains outcomes, and supports fast decisions.

These three factors must be weighed alongside creation, execution, and maintenance costs. The goal is to select cases that deliver useful quality signals at the right time, rather than chasing automated case counts or automation percentages.

## 1. Why Be Selective About Test Cases to Automate?

Automation carries initial costs and ongoing maintenance costs. Teams must design test code, data, environments, execution mechanisms, reporting, failure handling, and updates when the product changes. A poorly automated case can fail randomly, generate false alerts, lengthen pipelines, or force developers to spend time investigating.

Conversely, a well-chosen test case can run after every change, confirm core behavior, and catch defects before changes are integrated or released. When the same check must be performed repeatedly, automation also reduces manual effort and yields consistent results.

Intentional selection helps:

- Focus investment on checks likely to be used frequently.
- Detect defects with high user or business impact early.
- Keep CI signals reliable, reducing false alerts and investigation time.
- Avoid automating volatile scenarios while requirements are still unstable.
- Balance test scope, feedback speed, and maintenance cost.
- Clearly distinguish what should be automated from what suits manual or exploratory testing.

Automation is an investment decision. A case may be critical yet not ready for immediate automation if it lacks a reliable oracle, stable data, or reproducible environment. In such cases, the team can improve prerequisites first or maintain targeted manual testing during the transition.

## 2. Execution Frequency: Which Checks Repeat the Most?

Execution frequency describes how often a test case needs to be executed within a time period or at checkpoints in the development process. Cases run on every pull request, every integration, or after every deployment generally offer higher effort savings and earlier defect detection than cases run only before a major release.

When evaluating frequency, consider:

- **Process frequency:** Is the case run on every commit, every pull request, nightly, weekly, or only at release milestones?
- **Change frequency:** Is the component or business flow modified frequently?
- **Feature usage:** Do users perform that behavior frequently?
- **Risk occurrence frequency:** Do defects in that area commonly arise after changes or integrations?
- **Number of environments to verify:** Does a case need to run across multiple browsers, versions, configurations, or tenants?

A frequently executed case can yield significant cumulative benefits. For instance, checking login and order creation on every pull request can detect regressions earlier than waiting to run manually at the end of a sprint.

However, high frequency does not automatically make a case a good candidate. If that case is very slow, unstable, or only verifies a low-risk detail, execution and maintenance costs can outweigh benefits. Frequency must be weighed together with the value of the information the case provides.

### 2.1. Estimating Frequency with Actual Data

Do not rely merely on a feeling that "this case is important so it will probably run often." Review pipeline history, release schedules, manual testing logs, code change frequency, and feature usage data if available.

Example:

| Test Case Group | Expected Cadence | Frequency Signal |
|---|---|---|
| Startup and login checks | Every pull request or main build | Many changes can affect authentication and access |
| Fee calculation checks | Every change related to pricing, taxes, or orders; scheduled regression | Critical business rules that may be modified frequently |
| End-of-period report checks | Business schedule or before each closing period | Lower frequency but mandatory timing and high impact |
| Browser upgrade checks | Platform update schedule and pre-release | Depends on platform release cycles |
| Exploratory experience testing | On major changes or when investigating | Frequency varies with learning needs and risk |

Frequency can change across phases. A case that once ran daily may become less necessary once a feature stabilizes; a rare case may become frequent when the team modifies related components. Selections should be reviewed periodically rather than keeping automation decisions permanent forever.

## 3. Stability: Are Results Reliable and Reproducible?

Stability reflects a test case's ability to produce consistent results when the product does not change and execution conditions are equivalent. A stable case typically has clearly controlled inputs, data, environment, and expected results.

Factors supporting stability:

- **Clear input conditions:** Initial data and state are deliberately prepared.
- **Reliable oracle:** Expected results are determined from requirements, rules, or an appropriate independent source.
- **Reproducible environment:** Service versions, configurations, and dependencies are controlled.
- **Order independence:** Cases can run independently and do not rely on results from other cases.
- **Time and synchronization management:** No reliance on fixed sleeps, real clocks, or uncontrolled processing schedules.
- **Dedicated resources:** Data, accounts, files, and mock services are not overwritten by other cases.
- **Reasonable wait conditions:** Cases wait for actual events or states instead of assuming a time interval is always sufficient.

An unstable case may pass sometimes and fail other times even when product code has not changed. This phenomenon is commonly called a flaky test. The cause may lie in the test, environment, data, infrastructure, or nondeterministic product behavior.

### 3.1. Identifying Causes of Instability

Common causes include:

- Waiting a fixed duration while an asynchronous task has not completed.
- Shared data being modified concurrently by multiple cases.
- External service dependencies with fluctuating latency or rate limits.
- Clocks, time zones, current dates, or random numbers altering results.
- Tests depending on execution order or leftover state from previous runs.
- Inconsistent CI resources, such as overloaded CPU or insufficient memory.
- UI selectors depending on frequently changing structure or content.
- The system having a real race condition or synchronization bug.

Do not assume every flaky test is a test suite bug. An oscillating case may be exposing a real concurrency bug or reliability issue in the product. Investigate via controlled re-runs, preserving logs, and comparing conditions rather than immediately disabling the case.

### 3.2. Improving Stability Before Scaling Automation

Stability can be improved by:

1. Creating dedicated data for each run and cleaning up according to clear rules.
2. Using fake clocks, fixed seeds, or simulators when the goal is not testing dependency randomness.
3. Waiting for concrete conditions such as element visibility, completion status, or message receipt.
4. Setting bounded timeouts and providing diagnostic information upon expiration.
5. Isolating resources across parallel workers.
6. Replacing unrelated services with stubs or fakes in lower-level tests; keeping integration tests to verify real boundaries.
7. Clarifying expected results and eliminating dependencies on undocumented environment state.

If a case cannot be stabilized immediately, classify it as needing investigation or run it only in a controlled trial group. Do not let randomly failing cases block every change without an owner and resolution deadline.

## 4. Feedback Value: What Does the Test Help the Team Decide?

Feedback value is how useful the information a test case provides is to developers, QA, or decision-makers. A high-value case typically catches meaningful defects, indicates which behavior failed, and helps the team determine next steps.

Feedback value can be evaluated across dimensions:

- **Risk coverage:** Does the case test behavior that could cause data loss, incorrect transactions, information exposure, or service disruption?
- **Defect detection capability:** Is the case sensitive enough to detect critical discrepancies rather than only checking a superficial status?
- **Actionability:** On failure, does the result indicate the relevant step, data, or condition?
- **Feedback speed:** Do results arrive early enough to fix defects while changes are still small?
- **Impact scope:** Does the case confirm a core behavior or boundary that many components depend on?
- **Traceability:** Can results be linked to requirements, risks, builds, and evidence?
- **Complementarity:** Does the case provide a new signal or duplicate what many other cases already confirm?

A check verifying HTTP 200 may run very fast and stably, yet have low feedback value if it does not verify content, data state, or business outcomes. A case verifying that money was deducted exactly once, the order was updated consistently, and the user received the correct status generally holds higher value for a payment flow.

### 4.1. Feedback Value and Diagnosability

A case that catches a bug but only reports "workflow failed" can force the team to investigate across many services. A case's value increases if it includes the order ID, correlation ID, failed step, expected result, and actual state.

Diagnosability improves when:

- The case name states the behavior being verified.
- Input data and initial state are recorded.
- Failure messages display expected and actual values.
- Logs or traces link steps across services.
- The case can run in isolation to confirm the root cause.
- Results distinguish product bugs from environment failures or blocked conditions.

A suite with many cases that mostly return generic errors can generate lots of noise with little actionable information. When choosing candidates, factor in investigation time after a failure.

## 5. Balancing the Three Factors Against Automation Cost

Frequency, stability, and feedback value are not three independent scores to be mechanically added. They are perspectives helping the team evaluate expected benefit against lifecycle cost.

A simple mental model:

\[
\text{Net value} \approx \text{Repetitive benefit} + \text{Risk reduction} - \text{Lifecycle cost}
\]

Where:

- **Repetitive benefit** depends on run frequency, manual effort saved, and feedback timing.
- **Risk reduction** depends on behavior criticality, defect detection capability, and evidence reliability.
- **Lifecycle cost** includes designing, implementing, data, environment, execution, analysis, fixing, and maintaining the test case.

There is no need to convert every factor into an exact number. If using a scoring scale for prioritization, define score levels, state the rationale, and treat scores as a discussion aid. A case with very high safety or financial risk may need automation even if execution frequency is low.

### 5.1. Candidate Evaluation Matrix

| Execution Frequency | Stability | Feedback Value | Suggested Action |
|---|---|---|---|
| High | High | High | Prioritize automation and integrate into the appropriate pipeline |
| High | High | Low | Consider keeping if cost is low; remove duplicates or strengthen check content |
| High | Low | High | Prioritize investigating and stabilizing first; may run in a controlled way during remediation |
| High | Low | Low | Do not scale automation; review objective and case design |
| Low | High | High | Consider automating if risk is high or manual execution is costly |
| Low | High | Low | Typically keep manual, run on demand, or retire if no longer useful |
| Low | Low | High | Improve conditions, use manual/exploratory testing, or automate at an appropriate level |
| Low | Low | Low | Low priority; consider retiring or redesigning |

The matrix is a guideline, not a rigid rule. For instance, a data recovery check might only run before a major release, yet consequences of failure are severe. Feedback value and risk level can still make it a priority candidate.

### 5.2. Estimating Benefits and Costs

Estimates can be made per cycle:

| Component | Questions |
|---|---|
| Current manual cost | How much time and skill does each run require? |
| Frequency | In a month or quarter, how many times will the case run? |
| Initial automation cost | How much effort is needed for design, coding, data, and environment? |
| Maintenance cost | When UI, APIs, or rules change, how much fixing does the case need? |
| False failure cost | How much investigation time does each flaky failure require? |
| Detection value | What is the impact of defects this case can catch, and how much earlier are they caught? |

A case running 200 times a month, taking 5 minutes manually each time, can save substantial execution time. But if automation takes many days, fails frequently due to the environment, and requires constant maintenance, net benefit may be low. A critical access-control check might not save much manual clicking yet still be worth automating because it reduces severe risk.

## 6. Selecting Cases by Testing Level

Selection must account for where the case sits in the system. The same behavior can be checked at multiple levels, but each level produces different feedback.

| Level | Typically Suitable Candidates | Rationale |
|---|---|---|
| Unit/component | Calculation rules, boundary checks, state transitions, error handling | Fast, stable when dependencies are controlled, easy to diagnose |
| Contract/API | Request/response structure, schemas, error codes, communication rules | Clear feedback at boundaries between provider and consumer |
| Integration | Transactions with real databases, message brokers, or critical services | Confirms coordinated behavior across real components |
| System/end-to-end | Critical user journeys, smoke tests, release journeys | Confirms components combine to produce business outcomes |
| Non-functional | Performance, security, accessibility, compatibility | Checks attributes requiring specialized conditions or tools |

Smaller, faster checks can generally run more frequently. End-to-end tests are typically time-consuming and environment-sensitive, so select high-value journeys and keep counts at a level the team can maintain. Detailed variations can be checked at the unit, API, or integration level.

Do not apply a fixed ratio for case counts at each level. Distribution must reflect product architecture, risks, observability, and cost.

## 7. Choosing Execution Timing for Timely Feedback

A valuable case that runs too late may not help developers address defects in time. Teams should align test groups with checkpoints in the workflow.

| Timing | Typically Suitable Test Group | Feedback Goal |
|---|---|---|
| Local development | Unit tests and very fast checks | Immediate feedback to the code author |
| Pull request | Unit, contract, and critical integration checks | Prevent defects from entering the main branch |
| Post-integration | Selective regression, smoke, and broader integration tests | Confirm components coordinate properly |
| Nightly or scheduled | Extended regression, compatibility, and certain non-functional tests | Catch issues without blocking every small change |
| Pre-release | Risk-based tests, end-to-end flows, and release criteria | Provide evidence for release decisions |
| Post-deployment | Smoke, health checks, and monitoring checks | Confirm the deployed environment operates properly |

Not every case should run at every checkpoint. If an end-to-end case takes 20 minutes and needs a shared environment, running it on every commit can slow down the entire team. Small checks can run on pull requests, while critical end-to-end flows run after integration or before release.

### 7.1. Tiering by Speed and Risk

A common organization:

- **Fast feedback tier:** Short, stable, high-value cases run frequently.
- **Integration verification tier:** Cases checking critical boundaries and real dependencies, run post-integration.
- **Extended regression tier:** Data-heavy, multi-platform, or complex flow cases run on a schedule or before milestones.
- **Specialized tier:** Load, deep security, device compatibility, or exploratory testing run as needed on separate plans.

Tiering does not mean slower tiers are less important. It simply designates the appropriate timing to collect evidence without forcing every change to wait for the entire test suite.

## 8. Types of Cases That Are Usually Good Candidates

Several traits typically make a test case suitable for automation:

- Executed repeatedly with deterministic inputs or environments.
- Has clear expected results or a reliable oracle.
- Covers core behavior or risks with significant impact.
- Needs to run across multiple datasets, versions, or configurations.
- Involves heavy manual effort or is error-prone when performed by hand.
- Can run independently and provide useful failure messages.
- Can be maintained as the product changes.

Typical examples:

1. Checking money, tax, discount calculation rules, and boundary limits.
2. Checking access permissions across user roles.
3. Checking schemas and API contracts between services.
4. Regression checks for login, order creation, and checkout flows.
5. Checking data transformations against reference datasets and invariants.
6. Checking error handling, timeouts, and retries at critical boundaries.
7. Checking compatibility across supported platform combinations.
8. Post-deployment smoke tests to confirm core capabilities.

## 9. Cases Often Not Ready for Immediate Automation

Some cases may require a different approach or improved prerequisites first:

- **Unstable requirements:** Scenarios and expected results change constantly, forcing frequent test code rewrites.
- **Subjective evaluation:** Experience or content quality lacks clear rubrics; may need human evaluators or a hybrid approach.
- **Non-reproducible environments:** Dependent on rare devices, unstable external services, or hard-to-control permissions.
- **Excessive maintenance cost:** UI or flows change constantly while lower-level checks can provide equivalent signals.
- **No reliable oracle:** The team does not yet know how to determine the right outcome.
- **Duplicate value:** A new case merely repeats signals from other cases without expanding risk coverage.
- **Exploratory situations:** The goal is learning and finding unknown behavior, hard to script all steps upfront.

"Not ready for immediate automation" should not be misunderstood as "needs no testing." Manual testing, exploratory testing, expert review, or improving prerequisites for future automation can be used instead.

## 10. Handling Flaky Tests in the Automation Portfolio

Flaky tests erode trust in pipelines. When a case fails randomly, developers may ignore alerts or re-run repeatedly until it passes. If this persists, real defects can be masked by noisy signals.

When an unstable case is detected, do:

1. Record failure rate, environment, build, data, and related runs.
2. Identify whether the failure stems from the product, test, data, dependent service, or CI resources.
3. Prioritize fixing the root cause if the case covers critical risk.
4. Temporarily move the case to a controlled execution group or mark it as under investigation if it creates pipeline noise.
5. Return it to the release-blocking group only after sufficient stability evidence exists.

Retries can help collect additional evidence but must not turn a failure into a pass without preserving history. Reports should distinguish initial failed runs, passed re-runs, and the final status of the case. If random failures reflect a real race condition, quarantining the case must not absolve responsibility for addressing the product risk.

## 11. Example: Automation Selection for an E-Commerce System

Suppose a team has the following test cases:

| Test Case | Execution Frequency | Current Stability | Feedback Value | Suggested Decision |
|---|---|---|---|---|
| Calculate cart total and tax | High | High | High | Automate at unit/API level and run frequently |
| Login with valid account | High | High | High | Automate smoke and critical regression |
| Payment via external sandbox | Medium to high | Medium | Very high | Automate controlled integration tests; prepare simulations for rare failures |
| Check UI across 20 screen sizes | Medium | Medium | Medium to high | Pick representative viewports, automate basic checks, and manually evaluate complex visual cases |
| Check campaign banner content | Low | Low due to changing content | Low | Manual check or minimal structural check |
| Month-end reconciliation report | Low | High | Very high | Automate calculation and reconciliation rules; run on business schedule |
| Explore new checkout experience | Varies by phase | Unstable | High | Targeted exploration; convert stable findings into automated cases later |

The team should not automate everything the same way. Pricing rules can be tested quickly across many data combinations. Sandbox payments require dependency control and may combine contract tests, integration tests, and a few end-to-end flows. Frequently changing campaign banners may not justify building a complex UI test suite.

### 11.1. Example of Calculating Repetitive Benefit

Suppose an order reconciliation case takes 15 minutes manually and must run 20 times per month. Total manual effort is 300 minutes per month. If automation takes 12 hours initially and about 1 hour of maintenance per month, the team can compare the investment against time saved over multiple months.

However, time math does not capture the full value. If the automated case catches a financial discrepancy before release, the risk reduction benefit can exceed saved execution time. Conversely, if the case triggers many false alerts and each investigation takes 30 minutes, real costs will rise.

Estimates should include execution time, investigation time, test fixing effort, and defect detection value. Numbers support decisions, rather than serving as the sole reason to drop an important check.

## 12. Building an Automation Portfolio and Prioritization Order

Teams should maintain a candidate catalog with sufficient details for comparison and review:

| Field | Content to Record |
|---|---|
| Case ID/name | Unique identifier and behavior verified |
| Related requirement/risk | Reason for checking and consequence of failure |
| Level | Unit, API, integration, system, end-to-end, or non-functional |
| Expected frequency | Pipeline checkpoint or number of runs per cycle |
| Stability | Stable, needs improvement, or under investigation; with evidence |
| Feedback value | Risk level, detection capability, and actionability of results |
| Cost | Building, data, environment, execution, and maintenance |
| Decision | Automate now, improve prerequisites first, keep manual, explore, or deprioritize |
| Owner | Person owning the case and monitoring its quality |
| Review date | When to re-evaluate frequency, stability, and value |

Prioritization sessions can be held with QA, developers, and product owners. When disagreements arise, present evidence: execution history, risk level, historical defects caught, maintenance time, and duplication scope. A case scoring low on frequency can still be prioritized if it checks severe risk.

## 13. Measuring Automation Portfolio Quality

After automating, teams must track whether cases continue providing useful feedback. Metrics that can be used include:

- **Actual execution frequency:** Are cases running on their expected schedules or checkpoints?
- **Feedback time:** How long from run start until developers receive results?
- **Flaky rate:** How many failures are non-reproducible or unrelated to product changes?
- **Useful defect rate:** Does the case catch confirmed product defects or mostly generate false alerts?
- **Diagnosis time:** How long does it take to identify root causes when cases fail?
- **Maintenance cost:** How much effort is required to update when requirements, UI, or APIs change?
- **Risk coverage:** Which high-priority risks have reliable automated evidence?
- **Duplication level:** Are multiple cases checking the same behavior without adding value?

Do not optimize a single metric in isolation. Increasing case counts can slow down pipelines; reducing run time by dropping integration checks can increase escaped defects. A low flaky rate is also meaningless if cases do not check critical risks.

Results should be reviewed by trend and test group. A case can be kept, fixed, moved to a different schedule, or retired if it no longer provides useful signals. Any decision to remove high-risk checks must be reviewed and clearly documented.

## 14. Reviewing Decisions Across the Product Lifecycle

Automation decisions are not permanent. As products and workflows evolve, frequency, stability, and feedback value also change.

Review when:

- A feature moves into stabilization or deprecation.
- A component is rewritten or migrated to a new API.
- A test case fails repeatedly or execution time rises significantly.
- Users begin using a new flow more heavily than expected.
- Defects escape despite the current test suite passing.
- CI environments, sandbox services, or test devices change.
- Multiple cases duplicate effort or a case stops catching useful defects.

During reviews, the team can decide to:

- Keep as-is and continue running on the current schedule.
- Move the case to an earlier or later execution stage.
- Split a large case into smaller, easier-to-diagnose checks.
- Improve data, environment, or oracle to increase stability.
- Add checks at another level to strengthen evidence.
- Shift a portion to manual or exploratory testing.
- Retire duplicate or obsolete cases after evaluating impact.

## 15. Common Pitfalls

- **Automating solely because a case runs often:** High frequency cannot compensate for weak oracles or unstable results.
- **Choosing the easiest cases to write:** Simple cases may skip critical product risks.
- **Automating every manual case:** Some evaluations require humans, exploration, or contextual judgment.
- **Ignoring maintenance costs:** Cases coupled to fragile UI may take more repair effort than the value delivered.
- **Keeping flaky tests in blocking pipelines unaddressed:** False alerts reduce trust and mask real defects.
- **Using retries to treat failures as passes:** Initial failed results must be preserved and investigated.
- **Judging value solely by bugs found:** A case can be vital even if it rarely finds defects.
- **Running every case on every commit:** Slows feedback and wastes unnecessary resources.
- **Tracking only automation rate:** Case counts do not reflect reliability or evidence value.
- **Failing to review the portfolio:** Obsolete, duplicate, or unneeded cases keep driving up costs.

## 16. Case Selection Checklist for Automation

Before adding a case to the automation plan, teams can use the following checklist:

- [ ] The objective, requirement, or risk the case checks is clear.
- [ ] Expected execution frequency is grounded in history, workflows, or business needs.
- [ ] The case has reliable expected results or oracle.
- [ ] Data and environments can be provisioned, reproduced, and cleaned up.
- [ ] The case can run independently or dependencies are explicitly managed.
- [ ] Stability has been evaluated; flaky tests have an assigned investigator.
- [ ] Failure results provide sufficient information to diagnose and act.
- [ ] Feedback value is commensurate with the covered risk.
- [ ] Build, execution, and maintenance costs have been considered.
- [ ] Execution timing matches the team's feedback needs.
- [ ] No other case provides the same signal at lower cost without losing critical coverage.
- [ ] There is an assigned owner and a review date for the decision.

Selecting cases by execution frequency, stability, and feedback value helps teams invest automation into checks that yield reliable, useful evidence. When combining these three factors with risk, lifecycle cost, and needed feedback timing, the automation portfolio supports early defect detection, reduces repetitive work, and keeps test results meaningful for development and release decisions.
