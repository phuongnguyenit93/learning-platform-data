# Piloting Changes at Small Scale with Evaluation Criteria

Software changes always carry uncertainty. A new feature, adjusted calculation logic, library version, infrastructure configuration, or operational process may work well in test environments yet produce different effects when encountering real user data and behavior. Rolling out a change to all users at once increases the blast radius if initial assumptions are wrong.

Piloting changes at small scale helps teams gather real-world evidence with limited exposure. The team selects a user group, region, traffic slice, or dataset; defines upfront what needs verification; measures outcomes and safety signals; and then decides to continue, adjust, expand, or roll back.

This is not a way to skip pre-release testing. Limited piloting is an additional control layer after minimum criteria are met. It requires clear objectives, scope, decision authority, monitoring, and a stop plan.

## 1. When should changes be piloted at small scale?

Limited piloting is appropriate when a change can be toggled or deployed incrementally, and the team needs to verify hypotheses under real usage conditions before expanding.

Common cases:

- Launching a new feature to a representative user group.
- UI or workflow changes that may affect completion rates.
- Changes to ranking, search, recommendation, or allocation algorithms.
- Adjusting pricing, limits, promotions, or business rules.
- Upgrading a service, database, library, or API version.
- Changing performance, cache, queue, autoscaling, or retry configurations.
- Migrating data or shifting traffic to a new architecture.
- Operational process changes that may impact handling time or error rates.

Not every change needs a pilot. A small, isolated bug fix that is thoroughly tested can follow the normal release process. Conversely, changes with high impact, low reversibility, sensitive data, or mandatory obligations may require expert assessment and separate approvals before piloting.

### 1.1. Prerequisites

Before piloting, confirm:

- Impact can be bounded to specific users or components.
- Tested toggle, routing, or rollback mechanisms exist.
- Reliable metrics exist to observe both intended results and side effects.
- A team is responsible for monitoring throughout the pilot.
- Continue, stop, and expansion criteria are agreed upon beforehand.
- Data and participants are handled per applicable security, privacy, and notification policies.

If impact cannot be isolated, results cannot be observed, or there is no failure handling plan, small-scale piloting can create false security. Narrow the scope further, add controls, or choose another approach.

## 2. Distinguishing pilot, canary, phased rollout, and A/B test

These terms are often used closely together, yet their purposes differ:

| Approach | Primary Objective | Limiting Mechanism | Typical Question |
| --- | --- | --- | --- |
| Pilot | Evaluate suitability and operability in a real-world context | A selected group, unit, region, or process | Can this user group operate the new solution and workflow? |
| Canary release | Detect technical issues when exposing a new version to live traffic | A small share of traffic or instances receiving the new version | Does the new version show errors, latency, or abnormal resource usage? |
| Phased rollout | Expand gradually after each evaluation | Incrementally increasing user groups, regions, or traffic share | Is there enough evidence to expand to the next scope? |
| A/B test | Compare impact of two or more variants on an outcome | Splitting participants into groups by defined rules | Which variant yields better results against defined criteria? |
| Shadow traffic | Test the new system using copied traffic without serving responses to users | Mirroring requests to the new system while blocking write side effects | How does the new system handle real data before affecting user outcomes? |

These approaches can be combined. For instance, a pilot can be deployed via feature flags and expanded in phases. An A/B test can run inside a limited rollout. However, teams must state the objective of each activity clearly so technical stability checks are not confused with product impact measurement.

## 3. Starting with a testable hypothesis

Do not start with "let's turn the feature on for 5% of users and see what happens." First state what the team believes is true and what evidence can confirm or refute that belief.

A pilot hypothesis should include:

1. **Change:** what will differ from the current state?
2. **Target group:** who or what will be exposed to the change?
3. **Expected outcome:** which behavior or metric should improve?
4. **Mechanism:** why is the change expected to produce that result?
5. **Evaluation metrics:** measured with what data and over what window?
6. **Guardrail metrics:** what must not degrade beyond limits?
7. **Refutation conditions:** what signals indicate the hypothesis is wrong or risk is too high?

Example:

> For frequent app users, the new checkout flow is expected to reduce transaction completion time without increasing payment failure rates, duplicate transactions, or support requests. The team will measure completion time, success rate, error rate, and duplicate transactions over a defined trial window. If any guardrail metric breaches its stop threshold, the rollout will be paused and investigated.

A hypothesis must describe an observable relationship. "Users will like the new feature" is too subjective unless feedback collection or behavioral indicators are defined.

## 4. Defining objectives and evaluation criteria upfront

Evaluation criteria must be agreed upon before seeing results. Picking metrics after running the pilot risks inadvertently selecting favorable data while overlooking adverse signals.

Divide criteria into four groups:

- **Success criteria:** outcomes the change must achieve.
- **Guardrails:** attributes that must not degrade excessively.
- **Stop conditions:** thresholds or events requiring immediate pause, toggle-off, or rollback.
- **Expansion criteria:** minimum evidence required to broaden scope.

Example for a new payment flow:

| Criteria Group | Example | Meaning |
| --- | --- | --- |
| Success | p95 payment completion time decreases vs. baseline | Measures the experience improvement goal |
| Guardrail | Payment failure rate does not increase past approved limit | Prevents trading success rate for speed |
| Guardrail | Zero duplicate logical transactions recorded | Protects financial correctness |
| Stop | Signs of data loss, confirmed double charge, or severe errors | Halts to contain impact and investigate |
| Expand | Success metrics met, guardrails stable, and no severe blockers remain | Provides justification to raise user percentage |

### 4.1. Writing quantitative criteria

A quantitative criterion needs to state:

- Metric name and definition.
- Formula or calculation logic.
- Data source and invalid-data exclusion rules.
- Included user groups, regions, or transaction types.
- Baseline and comparison timeframe.
- Target threshold, warning threshold, and stop threshold.
- Handling of small samples or missing data.

Saying "error rate below 1%" is incomplete without defining what counts as an error, whether the denominator is requests or user sessions, and whether upstream provider errors are included. Definitions must remain consistent between baseline and pilot groups.

### 4.2. Writing qualitative criteria

Some changes require evaluation via user feedback, task observation, or interviews. Specify:

- Participant group and recruitment method.
- Scenarios or tasks performed.
- Questions and evaluation rubric.
- How dissenting opinions are captured.
- Who synthesizes findings and how conclusions are drawn.

Do not conclude "users are satisfied" from a few unsolicited positive comments. Record sample size, participant characteristics, and sample limitations.

## 5. Establishing a baseline for comparison

A baseline is the reference state before the change. Without a baseline, it is hard to tell whether post-pilot metrics are better or worse than normal.

A baseline can include:

- Success and failure rates.
- p50, p95, p99 latency.
- Throughput and resource utilization.
- Retry, timeout, and dependency error rates.
- Task completion rate and drop-off steps.
- Related support tickets or complaints.
- Duplicate, invalid-state, or reconciliation-needed transaction rates.

### 5.1. Selecting the baseline window

The timeframe must represent normal usage cycles. If the product has peak hours, weekends, paydays, or promotional seasons, the baseline should reflect those variations or document what is unrepresented.

Do not compare a weekday directly to a peak day and attribute the difference solely to the change. Stratify by time, region, user type, or transaction type when needed.

### 5.2. Keeping comparison conditions equivalent

When possible, compare groups or periods under similar conditions:

- Same user type or segment.
- Same region, timezone, and device type.
- Same metric definitions and data sources.
- Same point in the cycle or adjusted for seasonality.
- Same dependency conditions and background load.

If another change happens concurrently, such as a database upgrade on the same day, record the confounding factor. If effects cannot be separated, state conclusions cautiously.

## 6. Choosing a small scope and pilot group

Pilot scope must be small enough to limit impact yet representative enough to gather useful evidence.

Limit by:

- Traffic percentage: 1%, 5%, 10%, or approved level.
- User group: internal staff, opt-in customers, or a specific segment.
- Region: one geography or one deployment cluster.
- Device/platform: a subset of supported versions.
- Feature: enabling one capability or partial flow.
- Data: a subset of records or an isolated tenant.
- Instance: specific nodes or workers receiving the new version.

There is no universal right percentage. A high-risk change might start with internal employees or shadow traffic. A low-impact change might start larger if rollback and monitoring are strong.

### 6.1. Choosing a representative group

The pilot group should reflect traits relevant to the hypothesis:

- Usage intensity and common behaviors.
- Account types, roles, or permissions.
- Devices, browsers, and app versions.
- Regions, languages, and timezones.
- Transaction or data sizes.
- High-risk cases or special dependencies.

An overly homogeneous group may miss issues in other segments. An overly diverse group makes root causes hard to isolate if outcomes diverge. Start with a controlled group and expand deliberately.

### 6.2. Grouping and avoiding selection bias

If the goal is comparing variants, grouping rules must be explicit. For A/B tests, random assignment reduces selection bias when appropriate. For non-random pilots, document selection criteria and differences that might skew results.

Do not pick only power users, experienced staff, or well-connected regions and generalize results to all users. State whom the sample represents and who remains uncovered.

### 6.3. Ensuring isolation

Small scope is meaningful only if the team knows who receives which version and can disable or revert the change:

- Use controlled feature flags or routing rules.
- Bind versions to tenants, cohorts, or requests.
- Separate trial data when needed.
- Ensure control groups do not inadvertently receive the change.
- Log the version or variant serving each request.
- Have a mechanism to turn off the flag and verify state afterward.

Do not let grouping logic leak data across tenants or break authorization. Test isolation as a quality requirement.

## 7. Selecting a limited deployment mechanism

### 7.1. Feature flags

Feature flags toggle behavior by condition or user group without redeploying the entire application in every case.

Determine:

- Who is allowed to modify the flag?
- What are the targeting conditions?
- What is the default value if the flag cannot be read?
- Is there an audit log of who changed it and when?
- Does turning off the flag genuinely restore safe behavior?
- Does the flag have an expiration date or owner to avoid living forever?

Feature flags add behavioral branches. Test flag on, flag off, missing configuration, stale cache, and scenarios where instances receive config updates asynchronously.

### 7.2. Canary release

Canary routes a small slice of traffic or instances to the new version. The team compares errors, latency, resources, and business outcomes against the stable version.

Canaries work well for catching operational or compatibility issues early, provided canary traffic is representative. A few successful requests do not prove safety under load or rare conditions.

### 7.3. Phased rollout

Phased rollout increases scope in defined steps. Each step expands only when prior criteria are met and no stop conditions trigger.

Example:

```text
Internal / user sandbox
        |
        v
Canary 1% traffic
        |
        v
Limited group 5%
        |
        v
Expand 20%
        |
        v
Expand 50%
        |
        v
Full release
```

Percentages above are illustrative. Each step needs a monitor, observation window, thresholds, and authorization to advance.

### 7.4. Shadow traffic

Shadow traffic mirrors requests to the new version to observe processing results while still serving the current version's response to users.

Prevent shadow systems from creating real side effects like writing transactions, sending emails, updating inventory, or calling paid external services. Use read-only modes, isolated data, or mocked write operations. Result comparisons must ignore unstable fields like timestamps or newly generated IDs.

## 8. Designing a measurement plan

Every metric should map to a hypothesis and a decision. A measurement plan table can include:

| Metric | Type | Source | Segmentation | Window | Target / Threshold | Monitor |
| --- | --- | --- | --- | --- | --- | --- |
| p95 payment completion time | Success | Trace/metric | New cohort and baseline | Hourly and full period | Improves per approved target | Product analytics |
| Payment failure rate | Guardrail | Payment events | Cohort, provider, region | Rolling window | Does not exceed stop threshold | Payments on-call |
| Duplicate logical transactions | Guardrail | Ledger/reconciliation | By idempotency key | Continuous | Zero confirmed duplicates | Service owner |
| Payment-related support rate | Guardrail | Support tickets | Cohort and issue type | Daily | No abnormal increase | Support lead |

### 8.1. Defining data sources

Specify how metrics are derived from data sources:

- Which events start and end measurement?
- Are internal traffic, bots, or retries excluded?
- Can one user appear in multiple cohorts?
- How are late-arriving or corrected data handled?
- How are timezones and aggregation windows defined?
- Who verifies dashboard accuracy?

Faulty metrics or missing data can lead to wrong rollout decisions. Verify telemetry pipelines before the pilot and confirm numbers reconcile against business records.

### 8.2. Sample size and observation window

The pilot duration must be long enough to observe relevant behaviors. A flow with low weekend volume may need a longer window. A change affecting billing cycles or batch jobs needs observation across at least one relevant cycle.

For A/B tests, sample size depends on baseline rates, minimum detectable effect, variance, and statistical methodology. Do not conclude from a handful of events or stop immediately upon seeing a favorable result. If the team lacks statistical expertise, involve someone qualified to design measurements and interpret results.

For operational canaries, do not count requests alone. Observe a sufficient mix of request types, states, dependency errors, and relevant load conditions.

## 9. Setting success, warning, and stop thresholds

Thresholds must be defined before starting and tied to specific actions.

- **Success threshold:** outcome needed to consider the hypothesis supported.
- **Warning threshold:** signal requiring investigation or closer monitoring, though not necessarily stopping.
- **Stop threshold:** mandatory trigger to halt the pilot, toggle off the flag, or roll back.
- **Expansion criteria:** requirements to advance to the next cohort or percentage.

Example:

| Signal | Warning | Stop |
| --- | --- | --- |
| Payment error rate | Increases vs. baseline over two consecutive windows | Exceeds critical threshold approved by release owner |
| Duplicate transactions | Signs requiring verification | One confirmed duplicate or corrupt financial record |
| p95 Latency | Rises outside normal variance | Breaches SLO or disrupts critical journeys |
| User support | Spike in questions about new states | Signs users are mischarged or blocked from completing tasks |

Specific thresholds must be grounded in baselines, SLOs, impact levels, and response capability. The table above only illustrates logic; do not substitute generic conditions for organization-approved thresholds.

### 9.1. Immediate stop conditions

Certain events must not wait for the measurement window to end:

- Data loss or corruption.
- Unauthorized access or data leakage.
- Confirmed erroneous or duplicate financial transactions.
- Impact on safety, legal obligations, or mandatory policies.
- Critical service breaching defined incident thresholds.
- Rollback or isolation mechanisms failing to work.

Stop authority must be assigned upfront. On-call responders must know who can disable flags, who coordinates incidents, and who approves re-enabling.

### 9.2. Expansion criteria

Expand only when:

- Planned data volume and observation duration are met.
- Success metrics hit targets or receive approved conclusions.
- Guardrails are unviolated.
- No unresolved severe blockers remain.
- Key assumptions still hold.
- Operations has capacity to monitor a wider scope.
- Decision is logged by an authorized role.

Do not expand solely due to lack of alerts. "No issues seen" can result from insufficient traffic, broken telemetry, or an overly small cohort.

## 10. Pre-start safety checks

A small pilot can still cause major damage if the change touches data or transactions. Before enabling:

- Confirm build, configuration, and feature flag match target versions.
- Verify cohorts and routing rules.
- Check toggle permissions and audit logging.
- Rehearse rollback or recovery in an appropriate environment.
- Check backups, data integrity, and reconciliation capability.
- Confirm dashboards, alerts, and on-call contacts.
- Check behavior when telemetry has no data or loses connection.
- Prepare user communications and support readiness if needed.
- Clarify who holds stop authority and who authorizes expansion.

For schema changes or data migrations, rollback may not be as simple as flipping a feature flag. Backward-compatible migrations, backup/restore, or forward fixes may be needed. The plan must describe how data written by the new version is handled.

## 11. Running the pilot and monitoring

During the pilot:

1. Record start time, build, flag, cohort, and scope.
2. Verify the right cohort receives the change and the control group remains uncontaminated.
3. Monitor dashboards and alerts at the agreed cadence.
4. Check both success metrics and guardrails.
5. Log anomalies, environment changes, and manual interventions.
6. Do not alter thresholds or metric definitions mid-flight without an adjustment process.
7. Hold checkpoints to evaluate evidence and decide next steps.
8. Save results, assumptions, exceptions, and decisions in the pilot record.

### Distinguishing incidents from normal fluctuations

Metrics fluctuate by load, time, region, or data source. When alerted:

- Check whether the same shift appears in the baseline or control group.
- Check sample size and data reliability.
- Check concurrent changes occurring at the same time.
- Segment by cohort, version, region, and transaction type.
- Cross-check technical metrics against business outcomes.

Never delay protective action just to gather more data once a severe stop condition occurs.

## 12. Decision-making at each checkpoint

Each checkpoint should conclude with one of these decisions:

| Decision | When | Action |
| --- | --- | --- |
| Continue | Insufficient data yet, but all guardrails stable and within planned window | Continue monitoring until next checkpoint |
| Expand | Criteria met, sufficient evidence, and approved | Increase scope per planned steps |
| Hold | Abnormal signal or missing data requiring investigation | Keep current scope; do not expand |
| Adjust | Hypothesis or rollout approach needs modification | Update config/plan, re-assess impact, and version record |
| Rollback/Stop | Stop threshold breached or risk uncontrolled | Disable change, recover, and trigger incident process if needed |

Decisions need an accountable owner and rationale. Never expand by default simply because "the trial timer expired."

### Decision flow

```mermaid
flowchart TD
    A[Start limited pilot] --> B[Collect metrics and feedback]
    B --> C{Stop condition triggered?}
    C -->|Yes| D[Stop / disable flag / rollback]
    C -->|No| E{Planned data sufficient?}
    E -->|Not yet| F{Signal needing investigation?}
    F -->|Yes| G[Hold and investigate]
    F -->|No| B
    E -->|Yes| H{Success criteria and guardrails met?}
    H -->|No| I[Adjust or end pilot]
    H -->|Yes| J{Approved to expand?}
    J -->|No| K[Hold / Defer]
    J -->|Yes| L[Expand one step and re-evaluate]
    L --> B
```

## 13. Rollback and contingency planning

Rollback is part of pilot design, not something improvised during an incident.

The plan should specify:

- Rollback trigger conditions.
- Decision-makers and executors.
- Steps to disable flags, reroute traffic, or restore versions.
- Handling of data created or updated during the pilot.
- Impact on in-flight transactions or async jobs.
- How to verify system return to stable state.
- How to notify users and stakeholders.
- How to preserve evidence for investigation.

### Verifying rollback

Before the pilot, verify:

- The flag actually disables new behavior across all relevant instances.
- Distributed caches or configs refresh within an acceptable timeframe.
- The old version is compatible with data written by the new version.
- In-flight jobs, queues, and retries do not cause duplicate side effects.
- Ways exist to reconcile or repair data if bad transactions occurred.
- Dashboards reflect post-rollback status.

Rollback is not always safe. If an incompatible schema change occurred, a forward fix or controlled recovery may be required. Pilot docs must state realistic options and limits.

## 14. Handling inconclusive results or insufficient data

A pilot can end without sufficient grounds to conclude. Causes include:

- Too few users or transactions.
- Observation window missed key cycles.
- Missing, inaccurate, or partial telemetry.
- Concurrent changes confounding results.
- Unrepresentative cohort or faulty assignment.
- One success metric improved while a guardrail shifted unexplainedly.

In such cases, conclude inconclusive or needs more data. Options include:

- Extend the pilot at the same scope if safe and approved.
- Refine measurement design and document changes.
- Narrow the hypothesis or choose a better cohort.
- Add controlled environment testing.
- Stop the pilot if cost or risk outweighs benefits.

Do not pick the most favorable interpretation just because the team wants a quick decision. Lack of evidence is a valid outcome to record and may justify delaying expansion.

## 15. Confounding factors during evaluation

### 15.1. Concurrent changes

If a new release, marketing campaign, and infrastructure upgrade happen simultaneously, isolating each effect is hard. Log related changes, pick cleaner comparison windows, or delay one change if clearer measurement is required.

### 15.2. Unrepresentative pilot groups

Internal users understand the product better than new customers. A region with fast networks does not represent high-latency regions. Bound conclusions to participating groups and plan broader validation.

### 15.3. Post-hoc metric selection

Picking favorable metrics after viewing dashboards increases confirmation bias. Record primary metrics, guardrails, windows, and analysis rules upfront. If adding a new metric later, document why and separate confirmatory analysis from exploratory analysis.

### 15.4. Peeking and stopping early on favorable results

In comparative experiments, checking continuously and stopping the moment a gap appears increases false-positive conclusions if the statistical method does not account for repeated looks. Design proper duration, sample size, and readout rules; consult a statistician for high-stakes decisions.

### 15.5. Small samples and rare events

Observing zero failures in a small group does not prove rare failures cannot happen. For severe risks, combine limited piloting with targeted testing, design analysis, fault injection, operational controls, and other evidence.

## 16. Protecting users, data, and fairness

Piloting on real users must follow product and organizational policies:

- Do not enroll users without proper basis or required notices.
- Do not use sensitive data beyond approved purposes.
- Ensure cohorts do not inadvertently exclude or unfairly impact protected groups.
- Provide support and feedback channels for participants.
- Limit retention, access rights, and sharing of pilot data.
- Assess impacts on accessibility and vulnerable user groups.

For changes affecting pricing, credit, insurance, health, access rights, or significant individual decisions, obtain expert review and policy approval before piloting. Never use small-scale pilots to bypass user protection obligations.

## 17. Roles and responsibilities

Limited pilots must clarify who designs, monitors, stops, and authorizes expansion.

| Role | Responsibilities |
| --- | --- |
| Change owner | Describe change, hypothesis, scope, and plan |
| Product owner | Confirm user goals, success criteria, and business impact |
| QA/Test lead | Define evidence, pre-pilot tests, guardrails, and result verification |
| Engineering/Service owner | Ensure deployability, isolation, observability, and rollback |
| Data/Analytics owner | Verify metrics, baseline, cohort, and data quality |
| Operations/SRE | Monitor service health, on-call, incidents, and recovery |
| Security/Privacy | Assess mandatory controls when relevant |
| Release authority | Approve start, expansion, or termination per authority |

One person can hold multiple roles, but emergency stop authority and expansion authority must remain clear. Metric monitors do not automatically hold authority to accept risk or approve expansion.

## 18. Pilot record and plan template

Each pilot should have a single record linking hypotheses, configurations, results, and decisions.

Reference template:

```text
EXPERIMENT ID:
CHANGE / VERSION:
OWNER:
BUSINESS CONTEXT:
HYPOTHESIS:
EXPECTED OUTCOME:
COHORT / EXPOSURE:
CONTROL OR BASELINE:
START / END / CHECKPOINTS:
PRIMARY SUCCESS METRIC:
GUARDRAIL METRICS:
STOP CONDITIONS:
EXPANSION CRITERIA:
DATA SOURCES / DASHBOARD:
PRE-RELEASE TEST EVIDENCE:
FLAG / ROUTING CONFIGURATION:
ROLLBACK PLAN:
ON-CALL / DECISION AUTHORITY:
PRIVACY / SECURITY REVIEW:
OBSERVATIONS:
DECISIONS (CONTINUE / HOLD / ADJUST / EXPAND / STOP):
FINAL RESULT:
LIMITATIONS / OPEN RISKS:
FOLLOW-UP ACTIONS (OWNER / DUE DATE):
```

Do not leave key fields buried in chat threads. Link the record to change tickets, test reports, dashboards, incidents, and release decisions.

## 19. Complete example: piloting a new payment flow

Suppose a team alters how it calls a payment provider to shorten payment completion time. The change can affect transactions, order statuses, reconciliation, and user experience.

### Objectives and hypothesis

- **Change:** new version calls the provider via a streamlined processing flow.
- **Hypothesis:** p95 completion time drops without degrading success rate or financial accuracy.
- **Initial group:** a customer cohort with sufficient measurable volume, chosen by explicit rules and not limited to internal staff.
- **Baseline:** the same metrics by segment over an equivalent prior timeframe.

### Pre-enablement checks

- Unit tests for state rules and timeout handling.
- Integration tests for provider responses, retries, duplicate callbacks, and idempotency.
- Contract tests for schemas and error codes.
- E2E tests for checkout and order confirmation journeys.
- Verification of dashboards, alerts, feature flags, and rollback.

### Criteria

| Type | Criteria |
| --- | --- |
| Success | p95 completion time decreases per approved target |
| Guardrail | Success rate does not fall below defined limit |
| Guardrail | Zero confirmed double charges or reconciliation discrepancies |
| Warning | Timeouts or retries rise abnormally vs. baseline |
| Stop | Duplicate transactions, lost financial state, or critical error threshold breached |
| Expand | Sufficient data, success metrics met, guardrails stable, and approved |

### Monitoring and decisions

At each checkpoint, the team compares the new cohort to baseline, segmented by provider, region, and transaction type. If latency drops yet timeouts spike for one provider, the team holds scope and investigates instead of expanding. If a double charge is detected, the team stops immediately, disables the flag per plan, reconciles data, and initiates the incident process.

If all criteria pass within the defined window, the release authority may approve stepping up the cohort. After each step, the team keeps evaluating because larger traffic can uncover limits unseen at small scale.

### Closing the pilot

The final record states whether the hypothesis was supported or refuted, metrics and data limits, incidents/near misses, expansion or rollback decisions, residual risks, and follow-up actions. If expanded globally, post-rollout monitoring continues per plan.

## 20. Common mistakes

- **No hypothesis:** turning on changes first and hunting for favorable metrics afterward.
- **Picking convenient cohorts:** good results that do not represent target users.
- **Measuring only success metrics:** ignoring errors, corrupted data, or side effects.
- **No baseline:** not knowing what baseline results changed against.
- **Expanding on a schedule:** raising percentages after one day without sufficient data.
- **Treating silence as safety:** telemetry may be broken or the trial group too small.
- **Not testing rollback:** spotting errors yet failing to disable the change safely.
- **Using pilots instead of mandatory testing:** exposing users to uncontrolled risks.
- **Changing metrics mid-pilot unrecorded:** making results hard to interpret.
- **Confusing canary and A/B tests:** drawing UX conclusions from data sufficient only for technical health.
- **Not re-evaluating upon expansion:** assumptions at 1% may fail at 50% or 100% traffic.
- **Not saving decisions:** future teams do not know why expansion or rollback occurred.

## 21. Pre-, during-, and post-pilot checklist

**Before starting**

- [ ] Change, objective, and hypothesis are clearly described.
- [ ] Scope, cohort, control group, and routing rules are defined.
- [ ] Baseline and metric definitions are verified.
- [ ] Success, guardrail, warning, stop, and expansion criteria are documented upfront.
- [ ] Mandatory pre-rollout tests have passed.
- [ ] Feature flag, change permissions, and audit logs are verified.
- [ ] Dashboards, alerts, on-call, and stop-authority holders are ready.
- [ ] Rollback or data recovery plans are tested.
- [ ] Privacy, security, and notification needs are reviewed when applicable.

**During the pilot**

- [ ] Verify the intended cohort receives the change and control remains uncontaminated.
- [ ] Monitor success metrics and guardrails on schedule.
- [ ] Preserve logs, traces, configs, and versions for each checkpoint.
- [ ] Record anomalies, concurrent changes, and missing data.
- [ ] Do not expand without sufficient data or while blockers exist.
- [ ] Trigger stop immediately when defined stop conditions occur.

**After the pilot**

- [ ] Conclusions are based on predefined criteria with limitations stated.
- [ ] Continue, adjust, expand, hold, or rollback decisions are documented.
- [ ] Incidents and near misses are linked to incident/defect records.
- [ ] Follow-up actions have owners, deadlines, and completion evidence.
- [ ] Expanded scope is re-evaluated against new traffic and user segments.
- [ ] Post-rollout monitoring plan is maintained.

## 22. Key takeaways

- Piloting changes at small scale gathers real-world evidence while bounding blast radius.
- Distinguish pilots, canary releases, phased rollouts, A/B tests, and shadow traffic by purpose.
- Start with a testable hypothesis and predefined criteria.
- Measure intended outcomes, guardrails, and diagnostic signals together.
- Baselines require aligned definitions, windows, and comparable conditions.
- Cohorts must be deliberately chosen, isolatable, and clear on generalization limits.
- Feature flags or canaries do not replace mandatory pre-rollout testing.
- Stop conditions, stop authority, and rollback must be prepared before enabling changes.
- Expand only when data is sufficient, guardrails are stable, and proper approval is granted.
- Record inconclusive outcomes; never turn missing evidence into a success conclusion.
- Protect users, data, and vulnerable groups throughout the pilot.
- Archive records and maintain post-rollout monitoring for traceable, verifiable decisions.

## Self-check questions

1. Why is small-scale piloting an additional control layer rather than a replacement for pre-release testing?
2. Distinguish pilot, canary release, phased rollout, A/B test, and shadow traffic.
3. What components does a good pilot hypothesis require?
4. Distinguish success criteria, guardrails, warning thresholds, stop conditions, and expansion criteria.
5. How must a baseline be chosen and verified to avoid flawed comparisons?
6. How do you choose a cohort that is representative enough while still bounding impact?
7. If a success metric improves while error rates rise, how should the team decide?
8. What checks are needed before using a feature flag or canary?
9. Why must rollback plans cover data and in-flight transactions?
10. Draft a small-scale pilot plan for a product change, including hypothesis, cohort, baseline, metrics, guardrails, stop conditions, decision authority, and expansion plan.
