# Post-Pilot Reassessment Before Scaling Out

When rolling out continuous inspection across a legacy-heavy system, teams should not scale up merely because the pilot pipeline ran or dashboards show data. A pilot must be evaluated with evidence: did tooling scan the right scope, were alerts useful, could the team fix findings, was feedback fast enough, and did policies fit real development workflows?

The post-pilot review is a decision gate. The team may scale out, scale conditionally, extend the pilot for more evidence, adjust adoption practices, or halt part of the rollout. Decisions must rest on pre-pilot goals, observed data, and residual risks. Never move goalposts after seeing results merely to justify scaling out.

In legacy code contexts, separate existing code quality from new-change quality. A pilot does not need to erase the entire legacy backlog. A realistic goal is building a reliable baseline, stopping new problems from growing, routing critical findings into triage, and proving the team can run policies without disrupting delivery.

## 1. Purpose of the Post-Pilot Review

The post-pilot review answers four questions:

1. **Were goals met?** Were initial hypotheses and expected outcomes backed by data?
2. **Is it sustainable operationally?** Can developers, reviewers, and platform teams maintain the workflow at reasonable cost?
3. **Is it safe to scale?** Are analysis scope, rules, gates, exceptions, and remediation processes trustworthy enough?
4. **What must change before expanding?** Which gaps must close before onboarding more repositories, modules, or teams?

Do not judge success by a single metric like fewer findings, higher coverage, or pipeline pass rates. A flattering number can stem from narrowed source scopes, disabled rules, skipped tests, or developers bypassing checks. Read metrics in context against raw evidence.

### 1.1. Separating Three Result Layers

| Layer | Content | Evaluation Question |
|---|---|---|
| Technical results | Scanner, rules, reports, source scope, coverage, and quality gate. | Does the system yield accurate, complete, stable results? |
| Process results | Triage, ownership, remediation, reviews, response times, and exceptions. | Can the team turn findings into action? |
| Organizational results | Adoption, operational capacity, cost, and scalability. | Does this model fit expansion to other teams? |

A pilot can succeed technically yet remain unready to scale if teams lack owners or bandwidth to fix findings. Conversely, teams may like the workflow while scanner data remains untrustworthy; fix integration before enabling blocking gates.

## 2. Revisiting Pre-Pilot Hypotheses and Success Criteria

Before opening dashboards, revisit the approved pilot plan. Confirm objectives, scope, duration, participants, KPIs, success thresholds, and stop criteria. That forms the fair evaluation baseline.

A pilot hypothesis might state:

> On new changes in selected legacy modules, continuous inspection can catch issues early under an agreed rule set, deliver fast enough pull-request feedback, and help teams fix prioritized findings without pushing CI duration past acceptable limits.

Turn this hypothesis into testable criteria:

- Target modules are analyzed completely on the right revisions.
- Mandatory rules are enabled and accurately mapped to languages/frameworks.
- New findings get owners and triage within agreed SLAs.
- Unhelpful alert rates remain within accepted bounds.
- CI and scanners meet defined SLOs.
- Quality gates block only on valid evidence.
- Developers and reviewers understand how to handle findings.
- Operational overhead fits team capacity.

### 2.1. Do Not Shift Goals Mid-Pilot Without Recording

Teams may need to adjust thresholds, rules, or source scopes during the pilot. Document each change with rationale, approver, effective timestamp, and comparability impact. If an initial criterion proves unsuitable, state the replacement clearly and evaluate pre/post data separately.

Never apply an easier threshold retroactively across the whole window just to claim success. If a policy tweak was needed, surface it openly as a pilot lesson learned.

## 3. Verifying Scope and Data Quality Before Evaluating

Pilot outcomes only mean something if you know exactly which code ran through checks and whether pipelines yielded complete evidence.

### 3.1. Confirm Pilot Cohort

Record:

- Participating repositories and modules.
- Branches and analysis types: pull request, main, or scheduled scans.
- Languages, build systems, and frameworks.
- Counts of production/test/generated files in scope.
- Start/end commits for the window.
- Pull request and analysis run counts.
- Participating developers, reviewers, and owners.
- Excluded modules or code types, with rationale.

If repositories or modules joined or left mid-pilot, split data into corresponding cohorts. Never compare raw finding totals before/after a scope change without normalizing.

### 3.2. Verify Analysis Completeness

Before assessing findings or metrics, confirm:

- Analysis tasks finished completely.
- Project, branch, and commit SHA match CI events.
- Source file/component counts match expected scope.
- No critical modules were skipped.
- Quality profile and rule versions are logged.
- Exclusions carry reasons and did not accidentally omit entire source trees.
- Coverage reports match the exact revision and imported cleanly.
- Mandatory test suites ran with valid reports.
- No stale results or outdated dashboard snapshots were used.

An empty analysis cannot count as a successful scan. A green pipeline that skipped tests is not pilot proof either. Separate completed, failed, incomplete, stale, and not-applicable runs in metrics.

### 3.3. Measure Pilot Analysis Coverage

You can calculate:

\[
\text{Analysis coverage} =
\frac{\text{Target modules with valid analysis}}
{\text{Total target modules}} \times 100\%
\]

This measures the share of modules returning valid analysis results, not test code coverage. To track share of source analyzed, use a separate metric over source files or LOC under an agreed definition.

Do not blend analysis coverage, test coverage, and rule coverage into one percentage. They measure three distinct things:

- Analysis coverage: did the scanner cover the intended code scope?
- Test coverage: how much executable code did tests exercise?
- Rule coverage: are mandatory controls/rules enabled and supported within scope?

## 4. Assessing Baseline and Legacy Code Goals

Legacy code often carries multi-year backlogs. Judging a pilot purely by branch-wide total issue counts can mark a pilot failed even when it successfully blocked fresh defects.

### 4.1. Separate New Code and Existing Code

Evaluate separately:

| Scope | Question | Relevant Metrics |
|---|---|---|
| New code | Are new changes adding fresh issues? | New findings, new-code coverage, new-code duplication, gate pass rate. |
| Existing code | Is legacy backlog better understood and controlled? | Baseline findings, triaged findings, critical issues fixed, backlog aging. |
| Modified legacy code | Do edited old areas improve without spawning new issues? | Findings on diff, regressions, test evidence, and local metrics. |

Applying a "do not make it worse" rule is often a practical start: without demanding immediate fixes for every old issue, require new changes to introduce zero severe issues and provide proper test evidence.

### 4.2. Confirm Baseline Stability

Baselines should anchor to:

- Commit or snapshot timestamp.
- Branch and project identity.
- Scanner/analyzer version.
- Quality profile and rule parameters.
- Source scope and exclusions.
- New-code definition.
- Finding identities and statuses.

If scanners or profiles shifted mid-pilot, counts may jump or drop due to detection changes. Re-scan the same revision or mark transition milestones so detection shifts are not misread as code changes.

### 4.3. Do Not Expect Zero Legacy Findings in a Short Pilot

A short pilot can prove the team:

- Pinpoints critical issues inside legacy code.
- Classifies and assigns backlog owners.
- Stops new issues inside PRs.
- Prioritizes fixes in actively modified areas.
- Holds a risk-based backlog reduction plan.

These are valuable outcomes even if overall code smells or duplication barely moved. Full legacy backlog remediation demands a separate resourced roadmap.

## 5. Post-Pilot Evaluation Metric Set

Use a balanced KPI set spanning technical quality, workflow efficiency, and developer experience. Each KPI needs a clear definition, data source, denominator, window, and owner.

### 5.1. Tool Reliability KPIs

| KPI | How to Measure | Watch-Outs |
|---|---|---|
| Analysis success rate | Valid completed analyses / total expected analyses. | Handle incomplete, stale, and duplicate runs per published rules. |
| Scope completeness | Analyzed modules/sources / expected scope. | Verify against manifests or expected inventories. |
| Report import success | Validly imported reports / mandatory reports. | Do not merely check file existence. |
| Test evidence availability | Suites with valid reports / required suites. | Separate skipped and zero-test suites. |
| Gate result freshness | Gates matching current commit / requested gates. | Never reuse prior-revision outcomes. |

If reliability KPIs sit low, do not use finding counts to judge pilot success—tooling missed part of the target scope.

### 5.2. Code Quality KPIs

- New findings by type and severity.
- New critical findings per PR.
- New-code coverage and delta vs. baseline.
- Duplication on new code.
- Complexity of modified functions or files.
- Regressions or reopened issues.
- Post-merge defects tied to pilot scope.

When comparing differently sized modules, examine rates per KLOC or file alongside raw counts. Never let density metrics mask high-impact defects.

### 5.3. Triage and Remediation KPIs

| KPI | How to Measure | Meaning |
|---|---|---|
| Triage coverage | Confirmed/classified findings / findings needing triage. | Does the team understand its backlog? |
| Time to triage | Duration from first seen to triage decision. | Are alerts handled promptly? |
| Owner assignment rate | Owned findings / actionable findings. | Is accountability clear? |
| Remediation rate | Findings verified fixed / findings scheduled. | Does the team turn scan results into fixes? |
| Reopen rate | Closed findings reappearing / closed findings. | Are fixes durable? |
| Aging by priority | Finding age across P0/P1/P2/P3. | Are critical risks stagnating? |

Never count false positives or accepted risks as fixed findings. Report those dispositions separately.

### 5.4. CI Performance and Experience KPIs

- PR analysis latency p50/p95.
- Queue wait and processing time.
- Extra CI duration added by inspection.
- Pipeline timeout/failure rate caused by scanner.
- Retry and duplicate-task counts.
- PRs blocked by confirmed valid findings.
- Unhelpful alert rate.
- Developer time spent on triage and remediation.

If CI duration grows while useful finding rates stay low, tune scope or rules before scaling. If gates fail often due to infrastructure errors, stabilize pipeline reliability first.

### 5.5. Adoption KPIs

- Share of cohort PRs with valid analysis.
- Share of developers/reviewers using findings in reviews.
- Share of findings with owners.
- Share of teams completing onboarding.
- Share of exceptions carrying rationale, approver, and review date.
- Satisfaction or clarity feedback on alerts.

Adoption is not just how many times the scanner ran. If developers ignore reports, turn off checks, or rubber-stamp every finding into exceptions, adoption failed regardless of run counts.

## 6. Evaluating Alert Quality

High finding volume does not equal useful tooling. Verify whether alerts are accurate, actionable, and carry enough developer context.

### 6.1. Classifying Findings Post-Triage

Use clear categories:

- Confirmed: accurate finding reproducible or verifiable in code.
- False positive: rule fired where real conditions cause no issue.
- Not applicable: rule fits general code yet mismatches a specific file/path or framework case.
- Accepted risk: genuine issue temporarily accepted under governance.
- Duplicate: finding matching an already tracked issue.
- Needs investigation: insufficient evidence yet to decide.

Never lump false positive, not applicable, and accepted risk into one generic "ignored" bucket. They carry distinct meanings and approval requirements.

### 6.2. Measuring Useful Alert Rate

A simple metric:

\[
\text{Confirmed ratio} =
\frac{\text{Confirmed findings}}
{\text{Triaged findings}} \times 100\%
\]

Also track false-positive rate, not-applicable rate, and untriaged rate. The denominator must include only decided findings; folding unreviewed findings into the denominator distorts percentages.

Never use confirmed ratio to rank individuals or teams. It evaluates rule/profile signal quality, not developer skill.

### 6.3. Per-Rule Analysis

For each key rule, review:

- Finding volume generated.
- Confirmed vs. false-positive rate.
- Supported languages and frameworks.
- Median triage time.
- Findings fixed.
- Findings reopened.
- Runtime cost.
- Known missed scenarios (false negatives).

Noisy rules may need parameter tuning, framework modeling, scope adjustments, or clearer guidance. Do not delete a rule over a couple tricky cases if it catches vital risks.

### 6.4. Checking False Negatives with Fixtures

You cannot deduce zero misses from reported findings alone. Test critical controls with positive and negative fixtures:

- Positive cases must raise expected findings.
- Negative cases must not trigger false alarms.
- Boundary cases verify edge thresholds.
- Framework-specific cases test real project APIs.

If tools miss a positive fixture, document the gap before broadening enforcement.

## 7. Evaluating Legacy Backlog Handling Effectiveness

A pilot should show the backlog can be governed alongside active delivery rather than generating an unactioned alert dump.

### 7.1. Review by Priority

Check:

- Are P0/P1 findings verified and assigned owners?
- Do issues touching critical paths or sensitive data have plans?
- Are P2/P3 findings ordered in backlogs?
- Do accepted risks carry mitigations and expirations?
- Do overdue findings trigger proper escalation?

### 7.2. Review by Actively Changed Areas

Legacy code often improves gradually during feature or bug work. Inspect PRs touching areas with pre-existing findings:

- Which old findings were cleaned up during edits?
- Were protective tests guarding old behavior added?
- Did complexity or duplication shrink?
- Were new findings avoided inside the same module?
- Did edits stay within planned scope?

This measures the "boy scout rule" empirically: steady local improvement without rewriting the whole system.

### 7.3. Track Backlog Aging and Flow

Track finding counts across states:

~~~text
New
  |
  v
Needs triage
  |
  v
Confirmed / Accepted risk / False positive
  |
  +------> Planned
  |          |
  |          v
  |       In progress
  |          |
  |          v
  +------> Resolved
             |
             v
        Verified by scan
~~~

A finding counts as resolved only after re-verification via a valid scan. Closing tickets while scanners still flag the issue indicates state drift.

## 8. Assessing Performance and Development Workflow Impact

Continuous inspection works best when feedback arrives fast enough for developers to act in context. Late results turn findings into disconnected chores easily ignored.

### 8.1. Measure End-to-End Timing

Measure separately:

- Build/test time.
- Report upload time.
- Queue wait.
- Scanner processing.
- Gate evaluation.
- Time until developers inspect and address findings.

Do not watch total CI time alone. If queue waits dominate, adding workers or tuning concurrency helps more than pruning rules. If processing slows due to scope or analyzers, check profiles and inputs.

### 8.2. Measure PR Impact

Compare pre/post pilot:

- PR lead time.
- Wait time on required checks.
- CI rerun counts.
- PR block rate and causes.
- Findings fixed pre-merge.
- Post-merge new issues caught later.

Account for confounding factors such as holidays, release peaks, team shifts, build migrations, or CI outages. Never blame every lead-time shift on the scanner without sound comparison controls.

### 8.3. Tally Operational Costs

Record:

- Added runner minutes.
- Scanner/server compute resources.
- Licensing or infrastructure costs.
- Platform team maintenance hours.
- Developer triage hours.
- Security/quality owner exception-review hours.
- Training and onboarding costs.

Weigh costs against benefits and mitigated risks. Small pilots often lean on manual help that scales faster than linearly when rolling out widely.

## 9. Gathering Participant Feedback

Dashboards never capture the whole experience. Gather feedback from developers, reviewers, module owners, platform teams, and security/quality owners.

### 9.1. Interview Questions

- Are finding descriptions clear enough to understand and fix?
- Does alert timing fit the PR workflow?
- Which rules generate unhelpful noise?
- Were important findings missed or surfaced too late?
- Is the exception process clear and reasonably fast?
- Do quality gates block the right cases?
- Do developers know whom to ask when stuck on a finding?
- Does fixing findings noticeably slow PR completion?
- What onboarding docs or training are missing?

### 9.2. Separate Opinions from Evidence

Check claims like "the scanner is too slow" against queue waits, processing times, and CI durations. Check "too many false positives" against per-rule triage records. Check "unfair gate blocks" against exact gate rules and findings.

Never dismiss user pain simply because system metrics look clean. Sentiment often uncovers unclear wording, poor UI placement, or support gaps missed by telemetry.

### 9.3. Note Underrepresented Groups

If only a few vocal developers answer, adoption data skews. Record respondent counts, roles, modules, and response rates. Never extrapolate a small subset's experience to the whole organization.

## 10. Decision Matrix: Scale, Hold, Adjust, or Stop

Decisions require multiple inputs. Not every KPI must look spotless, yet mandatory correctness and safety gates must pass.

| Decision | When Appropriate | Action |
|---|---|---|
| Go – Scale | Reliable evidence, core goals met, acceptable cost, owners and support ready. | Expand to next cohort with monitoring and periodic reviews. |
| Conditional go – Scale with conditions | Most criteria met, clear bounded gaps exist with compensating controls. | Limited expansion tied to explicit conditions, owners, and gap deadlines. |
| Hold – Extend pilot | Insufficient data, unrepresentative cohort, or volatile KPIs needing observation. | Hold scope steady, gather evidence, do not widen gating. |
| Adjust – Tune and re-evaluate | Policy, scope, rules, or workflows misaligned yet fixable. | Apply controlled edits, re-run on matching cohort, and compare. |
| Stop – Halt | Severe risks, untrustworthy outputs, or unacceptable cost/disruption. | Disable affected enforcement methodically, preserve evidence, address root causes, and revisit options. |

### 10.1. Mandatory Preconditions Before Go

Example minimum preconditions:

- Analyses target exact projects, branches, and revisions.
- Source scope and test evidence are trustworthy.
- Mandatory rules/controls verified on test fixtures.
- Zero critical defects in data, credentials, or gate state.
- Findings can be triaged and owned.
- Workflows exist for false positives and accepted risks.
- CI duration stays within approved budget.
- Operational, support, and incident-response owners exist.

Never let strong KPIs elsewhere offset a failed mandatory gate. High adoption does not excuse a scanner silently skipping an entire critical module.

### 10.2. Conditional Go Requires Specific Conditions

Never write vague caveats like "expand and keep watching." Every condition needs:

- Specific gap or risk.
- Affected scope.
- Interim control.
- Accountable owner.
- Target completion date.
- Verification metric confirming closure.
- Rollback or expansion-freeze trigger.

## 11. Example Post-Pilot Evaluation Table

Suppose a six-week pilot covered three legacy modules. Figures illustrate formatting only, not benchmark targets.

| Criterion | Result | Pilot Target | Assessment |
|---|---:|---:|---|
| Modules with valid analysis | 3/3 | 3/3 | Met |
| PRs with valid analysis | 96% | >= 95% | Met |
| Analysis p95 | 8.5 min | <= 10 min | Met |
| Mandatory test suites with reports | 100% | 100% | Met |
| Triaged findings | 88% | >= 90% | Missed |
| Confirmed ratio | 72% | >= 70% | Met |
| P1 findings owned | 100% | 100% | Met |
| New-code coverage | 83% | >= 80% | Met |
| PR reruns due to scanner failure | 4% | <= 2% | Missed |

Results never auto-pick a verdict. A team might choose conditional go if both missed targets have concrete remediation plans affecting zero mandatory gates. If scanner failures drop gate evidence or leave a module unanalyzed, hold despite strong metrics elsewhere.

### 11.1. Writing Evidence-Backed Findings

Strong assessment:

> All three cohort modules yielded valid analyses; 96% of PRs received results on exact revisions. p95 latency met target. However, triage coverage fell short and scanner-failure reruns exceeded limits. Recommend conditional expansion after finalizing triage guides and stabilizing scanner integration.

Weak assessment:

> Pilot succeeded because most pipelines passed and developers felt fine.

Strong statements cite denominators, targets, gaps, and next steps. Weak ones cannot tell whether green pipelines reflect clean code or missing checks.

## 12. Adjusting Policies Post-Pilot

Pilots commonly uncover overly broad rules, awkward thresholds, or fuzzy exception paths. Tuning is normal, provided traceability holds.

### 12.1. Classifying Change Types

- Rule tuning: adjust parameters or models to curb noise.
- Scope correction: fix source roots, exclusions, or module mappings.
- Gate adjustment: update blocking/warning criteria post risk review.
- Workflow change: update scan timing, owners, or triage steps.
- Documentation/training: clarify finding descriptions and guides.
- Capacity change: scale workers, concurrency, or timeout budgets.

### 12.2. Do Not Water Down Policy Just to Lift KPIs

If false positives run high, inspect rules and framework models first. If CI lags, inspect queues and processing times first. If backlogs look huge, separate new code from existing code and schedule remediation. Never mute critical rules or lower thresholds without risk sign-off.

Every gate adjustment requires an approver, rationale, effective date, and scope. Save before/after results to verify whether signal quality truly improved rather than cosmetically polishing numbers.

### 12.3. Update Docs and Support Channels

If developers repeatedly misread findings, improve:

- Plain-language rule explanations.
- Before/after code examples where helpful.
- Triage and exception request guides.
- Q&A channels and support owners.
- Reviewer checklists.

Base training on real findings observed in the pilot rather than generic scanner UI tours.

## 13. Planning Wave-Based Expansion by Cohort

Upon a Go verdict, avoid turning everything on org-wide at once if operational capacity remains untested. Cohort rollouts catch issues before they multiply.

### 13.1. Choosing the Next Cohort

Pick representative groups able to support each other:

- A module sharing the pilot's stack to verify repeatability.
- A module with differing traits to probe rule limits.
- A team with different CI maturity to test onboarding.
- A higher-criticality module backed by dedicated owners and support.

Never pick exclusively easy modules and declare org-wide readiness. Equally, avoid jumping straight to highest-risk systems without proven support capacity.

### 13.2. Rollout Waves

~~~text
Pilot cohort
     |
     v
Evaluate and decide
     |
     v
Wave 1: similar modules
     |
     v
Review KPIs, gaps, and support load
     |
     v
Wave 2: modules with differing traits
     |
     v
Review policies and operational capacity
     |
     v
Wave 3: broader organizational rollout
     |
     v
Transition to steady-state operations
~~~

Each wave needs:

- Cohort and owners.
- Start/end dates.
- Source scope and rule/profile versions.
- Wave entry criteria.
- KPIs and thresholds.
- Support channels.
- Pause/rollback triggers.
- Sign-off decision owner.

### 13.3. Do Not Change Every Variable at Once

Adding repositories, flipping on extra rules, upgrading scanner versions, and enforcing blocking gates simultaneously makes diagnosing pipeline or adoption drops nearly impossible. Change controlled batches, log versions, and observe impact before the next change.

## 14. Preparing Operational Capacity Before Scaling

Scaling means more than adding project keys to a scanner. Assign clear ownership for arising work.

| Role | Responsibility |
|---|---|
| Program/policy owner | Owns objectives, criteria, and policy changes. |
| Platform/DevEx owner | Maintains scanner integration, CI templates, credentials, and capacity. |
| Module owner | Validates scope, accepts findings, and plans remediation. |
| Security/quality specialist | Reviews specialized findings, rule gaps, and exceptions. |
| Developer/reviewer | Fixes findings in active changes and gives feedback. |
| Support/on-call | Handles scanner outages, queue backlogs, and integration errors. |

Before each wave, confirm:

- Owners are designated with allocated bandwidth.
- Onboarding documentation is current.
- Dashboards and alerts work.
- Escalation paths are clear.
- Quotas/capacity cover projected load.
- Backup approvers exist for exceptions when primary owners are away.
- Config rollback procedures exist if wide disruptions hit.

## 15. Risk Management and Stop Conditions

Post-pilot reviews must catalog risks that could make scaling harmful.

### 15.1. Technical Risks

- Scanner misses sources or analyzes the wrong branch.
- Rules fail to support critical frameworks.
- Coverage reports match the wrong revision.
- Quality gates evaluate stale outputs.
- Scanner outages or deep queues block PRs.
- Credentials or tokens leak into logs.

### 15.2. Process Risks

- Findings lack owners.
- Developers add overly broad suppressions.
- Accepted risks omit expiration dates.
- Blocked gates lack escalation paths.
- Backlogs grow faster than remediation bandwidth.
- Teams view dashboards without taking action.

### 15.3. Organizational Risks

- Platform teams bottleneck support requests.
- Teams dispute severity taxonomies or priorities.
- Licensing/infrastructure costs exceed budgets.
- Uncontrolled policy drift lacks governance.
- Overly rapid rollout destroys developer trust in alerts.

### 15.4. Pause or Rollback Triggers

Examples:

- Analyses fail to verify revision or scope.
- Gates pass despite missing mandatory evidence.
- False positives stay above limits across multiple cycles.
- CI latency breaches SLOs and hurts merge flow.
- Prolonged scanner outages lack approved fallback handling.
- P0/P1 findings go unowned or breach policy SLAs.
- Uncontrolled suppressions/exclusions undermine inspection.

Pre-define rollback mechanics: who holds trigger authority, what disables, how evidence stays preserved, how manual checks resume, and re-enablement criteria. Never wipe history or baselines during rollbacks.

## 16. Recording the Post-Pilot Decision

A concise decision record helps future teams understand why rollout expanded or paused.

Template:

~~~yaml
pilot_review:
  cohort:
    repositories:
      - service-a
      - service-b
    modules:
      - billing
      - identity
  period:
    start: YYYY-MM-DD
    end: YYYY-MM-DD
  policy_version: 2
  scanner_version: X.Y
  decision: conditional-go
  evidence:
    analysis_completeness: 98
    triage_coverage: 88
    pr_analysis_p95_minutes: 8.5
    new_code_coverage_percent: 83
  conditions:
    - issue: "Triage coverage below target"
      owner: "team-quality"
      due: YYYY-MM-DD
      verification: "Triage coverage >= agreed target"
  approvers:
    - engineering-owner
    - platform-owner
  review_date: YYYY-MM-DD
~~~

This structure is illustrative, not a mandatory schema. Never include tokens, secrets, or sensitive data. Link metrics to concrete dashboards, reports, or verifiable snapshots.

A decision record should answer:

- Which scope was evaluated?
- Which criteria passed, missed, or went unmeasured?
- Which policy changes occurred during the pilot?
- Which risks remain?
- What is the decision and rationale?
- What are the scaling or stop conditions?
- Who approved, and when is the next review?

## 17. Example Decision: Conditional Expansion

A team piloted inspection on three legacy Java modules over six weeks. Analysis tracked exact revisions and scope across most PRs; new-code gates ran smoothly; critical security findings gained owners. However, several internal-framework rules produced high false positives and triage coverage missed target.

Evaluation:

1. Analysis and gate accuracy met mandatory preconditions.
2. High-false-positive rules were pinpointed specifically rather than affecting the whole profile.
3. Module owners handled P1 findings well yet lacked time to triage all P2/P3 backlogs.
4. CI p95 latency fit within budget.
5. Platform team could support one more wave with bounded module count.

A sound conditional-go decision:

- Expand to two structurally similar modules.
- Tune internal-framework rules and validate via fixtures prior to blocking.
- Keep disputed rules in warning mode through the next wave.
- Set explicit triage-coverage targets and deadlines for owners.
- Re-review in two weeks before adding another cohort.

This keeps key controls active while bounding rollout scope during gap closure, setting measurable preconditions for the next wave.

## 18. Common Mistakes at Pilot Wrap-Up

**Scaling merely because pipelines ran:** technical execution alone does not prove useful alerts or sustainable workflows. Evaluate all three layers: technical, process, and organizational.

**Watching only falling total findings:** counts drop when scopes shrink or rules mute. Verify source counts, profiles, and baselines.

**Using legacy backlogs to declare pilots failed:** pilot goals often center on guarding new code and building baselines. Evaluate new code, existing code, and changed legacy code separately.

**Failing to log criteria shifts:** before/after figures lose comparability. Version policies and mark effective timestamps.

**Assuming every finding is valid:** false positives erode trust. Triage per rule and verify against fixtures.

**Counting ignored findings as fixed:** false positive, accepted risk, and resolved carry distinct meanings. Report statuses separately.

**Skipping developer/reviewer interviews:** dashboards miss workflow friction and hidden costs. Pair interviews with telemetry.

**Rolling out all at once:** one minor pilot gap ripples across dozens of teams. Phase by waves and review between waves.

**Leaving conditional-go items unowned:** conditional expansion turns permanent without follow-through. Assign owners, deadlines, and verification steps.

**Omitting rollback plans:** teams panic when scanners or gates break workflows. Define authority, scope, and re-enable criteria before each wave.

## 19. Post-Pilot Reassessment Checklist

- [ ] Initial goals, hypotheses, and success criteria reviewed.
- [ ] All scope, rule, threshold, and baseline changes during pilot logged.
- [ ] Cohort, repositories, modules, commits, and measurement windows specified.
- [ ] Analysis completion, project/branch/revision, and source scope verified.
- [ ] Test and coverage evidence confirmed against exact revisions.
- [ ] Analysis coverage, test coverage, and rule coverage reported separately.
- [ ] New code, existing code, and changed legacy code evaluated separately.
- [ ] KPIs carry clear definitions, denominators, data sources, periods, and owners.
- [ ] Findings triaged into confirmed, false positive, not applicable, accepted risk, or needs investigation.
- [ ] Key rules tested via positive/negative/boundary fixtures.
- [ ] Triage coverage, owner assignment, remediation, and aging evaluated.
- [ ] CI latency, queue wait, failures, and retries checked against SLOs.
- [ ] Runner, scanner, developer, and support costs estimated.
- [ ] Feedback collected from developers, reviewers, module owners, and platform teams.
- [ ] Technical, process, and organizational risks documented.
- [ ] Go, Conditional go, Hold, Adjust, or Stop decision backed by rationale and evidence.
- [ ] Remaining conditions carry owners, deadlines, and verification steps.
- [ ] Next cohort defines scope, KPIs, support, and rollback plan.
- [ ] Policies, adapters, profiles, and baselines versioned.
- [ ] Decision record approved with next review date set.

Post-pilot reassessment ensures teams decide on solid evidence rather than a vague sense that tools ran smoothly. By checking data reliability, alert quality, backlog-handling capacity, CI impact, and team readiness, teams can scale out cohort by cohort under explicit conditions. With legacy code, lasting success usually begins by guarding new changes, mapping existing backlogs, and establishing a sustainable improvement workflow.
