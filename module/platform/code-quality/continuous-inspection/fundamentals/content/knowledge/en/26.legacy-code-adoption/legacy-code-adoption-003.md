# Running in Observe Mode to Evaluate Usefulness and False Positives

When introducing continuous code quality inspection to a legacy codebase, teams often receive many findings from the very first analysis. Some are genuine long-standing issues; others may not apply to the project context, may be misidentified, or may be duplicates. Enabling merge blocking on all results right away can disrupt delivery before the team understands the rule set's signal quality and remediation cost.

A safer approach is to start in **observe mode (observe-only/report-only)**: continue running the analyzer, collecting and publishing findings, yet do not use the quality gate result to block builds or merges. The team uses this phase to evaluate which findings are useful, which are false positives, which rules need tuning, and which areas to prioritize. Only after gathering sufficient evidence does the team enforce mandatory conditions for an appropriate scope.

Observe mode does not mean ignoring risk. Critical security or correctness findings still require handling under current incident workflows and policies. The goal is to assess the reliability of inspection mechanisms while preserving visibility and feedback.

## 1. What Is Observe Mode?

In observe mode, the pipeline continues running the required checks:

- Check out the exact revision and Git metadata.
- Build and run tests per project configuration.
- Run the analyzer/scanner with the selected Quality Profile or rule set.
- Collect findings and measures such as coverage, duplication, and complexity.
- Publish reports to the quality platform.
- Display dashboards, PR summaries, or informational check statuses.
- Store results so the team can triage, evaluate, and track trends.

The difference lies in **result enforcement policy**. The Quality Gate can be computed and displayed, yet a failed status is not enforced as a mandatory merge blocker during observation. Scanner execution failures, report upload failures, or mismatched revisions must still surface as distinct technical errors; do not hide them under a report-only label.

### Distinguishing Three Modes

| Mode | Does Analyzer Run? | Are Results Saved? | Blocks Merge? | Purpose |
|---|---|---|---|---|
| Observe-only | Yes | Yes | Not based on findings/gate | Measure signal quality and impact |
| Advisory/warn | Yes | Yes | Usually no; clear warnings in PR | Prompt action and build habits |
| Enforced/blocking | Yes | Yes | Yes per approved conditions | Protect mandatory quality standards |

Naming and configuration vary across tools. Verify exact behavior in CI, the scanner, and branch protection instead of merely naming a job `observe`.

## 2. Why Start with Observation on Legacy Code?

Long-lived codebases accumulate diverse coding styles, frameworks, runtime versions, and architectural decisions. A new Quality Profile may flag hundreds or thousands of issues the team cannot fix immediately.

Observe mode helps the team:

1. **Measure problem scale:** see which modules, languages, or rules concentrate findings.
2. **Verify accuracy:** check whether findings are reproducible and contextually valid.
3. **Assess usefulness:** determine whether findings guide developers toward concrete actions.
4. **Measure noise:** spot rules generating high false positives, duplicates, or inapplicable alerts.
5. **Estimate effort:** gauge volume, difficulty, and ownership of issues to fix.
6. **Establish a baseline:** capture the initial state to track improvement.
7. **Tune policy:** choose appropriate rules and thresholds before making checks required.

Turning on blocking prior to these steps forces teams to tackle historical technical debt inside small PRs, creates rushed exceptions, or leads to disabling rules wholesale. Those reactions erode trust in the tooling.

## 3. Defining Trial Goals and Scope

Before running in observe mode, write down what the team wants to verify. For example:

- Do Java rules catch real bugs in the payment module?
- Do high-severity findings include enough context for the team to act?
- What is the inapplicable-alert rate of naming or duplication rules?
- Do reports map accurately to commits, files, and lines in PRs?
- Can the team handle the volume of new findings generated in one sprint?

Do not start with a vague goal like "see if the analyzer is good." Each goal needs verifiable data and an accountable reviewer.

### Choosing a Representative Scope

You can begin with:

- One or several modules with varying criticality and change histories.
- One language or framework before expanding repository-wide.
- A mix of real PRs, including small PRs, large PRs, and bug-fix PRs.
- Rules spanning reliability, security, and maintainability.

Picking only a clean, rarely changing module yields unrepresentative results for the wider codebase. Conversely, enabling every rule on every branch from day one creates unmanageable triage volume. Choose a scope diverse enough to reflect real usage patterns.

### Setting Observation Duration by Evidence

No fixed number of days fits every project. The observation window must be long enough for multiple analysis runs, varied change types, and sufficient reviewer participation. For low-churn modules, a few days may not yield enough samples; for high-PR projects, a shorter window may deliver plenty of evidence.

Define exit criteria rather than just an end date:

- Sufficient sample of findings collected across key severities and rules.
- Code-owning teams have triaged a representative sample.
- High-false-positive rules have been investigated.
- New finding volume and handling capacity have been estimated.
- Conditions for graduating to advisory or blocking have been agreed upon.

## 4. Designing an Observe-Only Pipeline

The pipeline must still run analysis and publish full results. Only the use of Quality Gate status in merge decisions changes.

Reference flow:

```mermaid
flowchart TD
    A[Commit or PR] --> B[Checkout exact revision and Git metadata]
    B --> C[Build and test]
    C --> D[Run analyzer with trial profile]
    D --> E[Collect findings and measures]
    E --> F[Upload and store report]
    F --> G[Display informational results]
    G --> H[Reviewer/owner triages finding sample]
    H --> I[Record true positives, false positives, and decisions]
    I --> J[Adjust rules/profile and re-measure]
    J --> K{Sufficient evidence to enforce?}
    K -- Not yet --> D
    K -- Sufficient --> L[Apply gate per approved scope]
```

### Separating Execution Errors from Quality Results

This is a key requirement when configuring report-only:

- Analyzer runs successfully, findings are reported, and gate fails: this is a quality result to observe.
- Analyzer fails to start, lacks runtime, or crashes: this is an execution error.
- Report upload fails or targets the wrong revision: this is a collection/integration error.
- Server has not finished processing: this is a pending status, not yet conclusive.

Do not set `continue-on-error` on the entire scanner job if it silently swallows scanner download errors, authentication errors, or lost reports. Better practice is configuring the gate as non-mandatory/excluded from branch protection during observation, while technical failures in analysis and upload remain clearly flagged.

### Example Pipeline Structure

```yaml
stages:
  - verify
  - observe

verify:
  stage: verify
  script:
    - ./mvnw -B verify

quality_observe:
  stage: observe
  script:
    - ./mvnw -B sonar:sonar
  allow_failure: false
```

This is a generic structural example, not a complete config for every CI or scanner version. Here, the analysis job still fails if the scanner command or upload hits a technical error. For observe-only, the Quality Gate should be displayed as informational and excluded from required status checks/merge-blocking conditions. How gate status is decoupled from job status depends on the scanner, CI, and SCM platform.

If the tool has an option to wait for the Quality Gate and return an error code when it fails, configure the appropriate mode per your version's documentation or separate gate status retrieval into a non-blocking informational step. Do not swallow all scanner exit codes with `|| true`; that can mask missing reports.

## 5. Establishing a Baseline Before Evaluating Usefulness

A baseline is an initial snapshot of code condition and analysis output at a defined revision/scope. On legacy code, a baseline helps separate existing technical debt from problems introduced during the observation window.

A good baseline should record:

- Project/repository, branch, and commit SHA.
- Module scope, source directories, and analyzed file types.
- Analyzer/scanner version.
- Quality Profile, rule IDs, and parameters.
- Exclusions or generated-code policy.
- New Code definition and reference branch if any.
- Finding ID/fingerprint, file path, line, and severity.
- Measures such as coverage, duplication, and complexity.
- Analysis timestamp and report status.

If you change the rule set or scan scope between runs, record that change. Do not compare before/after finding counts as if produced by the same setup when the analyzer or profile changed.

### Distinguishing Historical and New Findings

- **Legacy finding:** already in the baseline or outside current change scope.
- **New finding:** identified as introduced in new code per baseline/diff.
- **Reopened/regressed:** previously resolved finding that reappears.
- **Newly detected:** newly flagged in the current run, though the code may not be newly written; possibly due to a new rule or analyzer update.

Do not blame every newly surfaced dashboard finding on the current PR. Inspect commits, merge base, Git metadata, and configuration changes.

## 6. Evaluating Findings: True, False, or Insufficient Information

The goal of observation is checking whether each finding reflects a real issue and helps developers. Do not rely solely on severity or machine-generated messages.

A triage workflow can use these classifications:

| Classification | Meaning | Handling |
|---|---|---|
| True positive | Finding reflects a real issue in code context | Record impact, owner, and action |
| False positive | Rule flags an issue where actual conditions do not hold or inference is wrong | Record evidence, inspect rule, and propose tuning |
| Not applicable | Rule is valid in general but does not apply to this code/scope | Record specific rationale and consider a narrow exclusion/suppression |
| Duplicate | Same root cause already captured in another finding/issue | Link to primary record and avoid duplicate work |
| Needs investigation | Insufficient data to conclude | Request tests, logs, owner, or specialist review |
| Accepted risk / Won't fix | Real issue explicitly left unfixed or deferred under authority | Record approver, rationale, mitigations, and review date |

**False positive differs from accepted risk.** A false positive is an erroneous detection; an accepted risk is a real problem the organization accepts through an accountable decision. Never use the false-positive status to close hard-to-fix findings.

### Questions When Verifying a Finding

1. Which file, line, and revision does the finding appear in?
2. What condition is the rule checking?
3. Can that condition occur in real execution flows?
4. Is there a test, log, call path, or contract proving it?
5. If it occurs, what is the impact on users, data, or operations?
6. Does it duplicate another finding or tracked issue?
7. Does a developer know what to do after reading the message?

## 7. Measuring Rule Accuracy and Usefulness

Do not judge a rule solely by finding count. A rule generating few alerts that catches severe bugs can be highly valuable; one generating many inapplicable alerts erodes confidence.

### Precision (Alert Accuracy)

Precision measures the proportion of evaluated findings that represent real problems:

\[
\text{Precision} = \frac{TP}{TP + FP} \times 100\%
\]

Where:

- `TP` (True Positive): finding confirmed as a real problem.
- `FP` (False Positive): finding confirmed as a false alarm.

Example: the team triages 40 findings, confirming 30 true positives and 10 false positives. Precision for this sample is 75%. The figure applies only to evaluated findings, and sampling methodology must be documented.

### Recall (Detection Capability) Is Harder to Measure

Recall is the proportion of known real problems detected by the tool:

\[
\text{Recall} = \frac{TP}{TP + FN} \times 100\%
\]

`FN` (False Negative) is a real problem the tool missed. Looking at the findings list alone cannot reveal false negatives. Estimating recall requires an independent ground truth, such as bugs confirmed via incidents, expert reviews, security tests, or systematic manual inspection.

Therefore, do not claim high scanner recall simply because precision looks good. A rule set may produce few false alarms while still missing entire classes of problems.

### Additional Usefulness Metrics

- **Actionability rate:** share of findings reviewers determine have a concrete action.
- **Triage time:** average time to verify a finding.
- **Time to remediation:** time from confirmation to fix.
- **Reopen/regression rate:** share of findings reappearing after closure.
- **Duplicate rate:** share of findings duplicating another or sharing a root cause.
- **Developer feedback:** clarity, relevance, and usefulness per user feedback.
- **Coverage of critical scenarios:** extent to which key risk scenarios are independently checked.

These metrics complement precision; they do not replace expert judgment.

## 8. Sampling Findings for Controlled Triage

If a codebase has thousands of findings, manually reviewing all of them at once may be infeasible. Stratified sampling enables representative evaluation.

Stratify by:

- Severity or risk category.
- Rule ID or rule group.
- Language/framework.
- Module or business domain.
- Finding type (bug, vulnerability, code smell, hotspot).
- Findings on new code versus legacy code.

### Sampling Principles

- Review all high-risk findings per policy, rather than randomly sampling them.
- Draw sufficiently large samples from high-volume rule groups.
- Include both rarely changed modules and frequently modified modules.
- Do not pick only easy-to-verify findings.
- Document sampling method, total finding count, and evaluated count.
- If sample results fluctuate, expand the sample before drawing conclusions about a rule.

A convenience sample from one module does not represent the entire codebase. When reporting precision, state scope, timeframe, rules, and sampling method.

## 9. Assessing Usefulness in Developer Context

A finding can be technically correct yet unhelpful if its message is too generic, omits triggering conditions, or suggests no clear action.

Evaluate findings against these questions:

- **Relevant:** does it relate to the module's code and rules?
- **Understandable:** does the developer understand why it triggered?
- **Actionable:** can the next fix or verification step be identified?
- **Timely:** does the finding appear early enough in the commit/PR?
- **Proportionate:** is severity commensurate with impact?
- **Non-duplicative:** does it overlap with another finding or check?
- **Stable:** do identical code and configuration produce consistent results?

For instance, a "method too complex" finding may be accurate yet insufficiently actionable. A more helpful message specifies branch count, complex segments, separable logic, and how splitting helps testing or review. Do not demand refactoring solely to lower a metric if current structure is clear and risk is low.

## 10. Recording Triage Decisions and Evidence

Each finding in a sample should carry a brief decision and evidence so others can review it.

Information to record:

- Finding ID/fingerprint and rule ID.
- Project, module, commit SHA, file path, and line location.
- Analyzer version and Quality Profile.
- Triage classification.
- Evidence or reproduction conditions.
- Impact and owner.
- Proposed action.
- Reviewer/verifier and review date.
- Exception or review date if applicable.

Example structure:

```yaml
finding_review:
  finding_id: FND-2048
  rule_id: JAVA-NULL-017
  project: legacy-order-service
  commit_sha: 4a9c21e
  location: src/main/java/OrderMapper.java:84
  classification: true_positive
  evidence:
    - "Input may lack optional customer in legacy import flow."
    - "Test reproduces NullPointerException for record without customer."
  impact: "An import batch may abort mid-run."
  action: "Handle missing customer case and add regression test."
  owner: order-platform-team
  reviewed_by: code-owner
```

This is an illustrative example, not a mandatory schema. Do not include personal data, tokens, or sensitive production payloads in triage notes. Link instead to redacted logs/tests or an evidence store with appropriate access controls.

## 11. Distinguishing False Positives, Exceptions, and Legacy Findings

These concepts are often conflated when teams try to drive alert counts down.

### False Positive

The rule flags a problem, yet evidence shows the error condition cannot occur or the analyzer misread the construct. Describe why it is wrong, check whether an analyzer config error caused it, and see whether the rule can be improved without missing real cases.

### Not Applicable

The rule holds generally, yet does not apply to a specific file or snippet by design—for example, generated files or an adapter following a special contract. If suppression is needed, scope it tightly to the exact rule and location, recording rationale and owner.

### Accepted Risk / Won't Fix

The finding is genuine, yet the team decides not to fix it immediately. Requires an authorized approver, rationale, impact, mitigations, owner, and review deadline. For security risks, follow the security exception workflow.

### Legacy Finding

A finding existing prior to observation or the current baseline. It is neither automatically a false positive nor automatically exempt. Prioritize by risk, change frequency, and maintenance cost; do not attribute all historical findings to new PRs.

## 12. Tuning the Quality Profile Based on Evidence

After triage, the team may need to adjust rules or profiles. Changes require concrete reasons:

- A rule produces high false positives in a widely used framework or pattern.
- A rule duplicates another check without adding value.
- Message or severity misrepresents actual impact.
- A rule needs parameter tuning to match coding conventions.
- Generated or vendor code needs scope-policy handling.

### Recommended Order of Action

1. Verify scanner configuration and source scope are accurate.
2. Check analyzer and rule set versions.
3. See whether rewriting code or adding context helps the analyzer interpret correctly.
4. Tune rule parameters if supported and backed by evidence.
5. Apply narrow suppression for genuinely inapplicable cases.
6. Disable a rule only after assessing detection impact and securing owner approval.

Do not disable an entire rule category over a few false positives. Do not exclude whole legacy directories just to shrink finding counts. When excluding generated code, verify it is truly generated from controlled sources.

### Every Profile Change Must Be Traceable

Record which rules were enabled/disabled, old/new parameters, rationale, approver, effective date, and expected impact. Afterward, re-run on the same revision or a representative code sample to compare. If findings drop, verify whether code improved or rules simply stopped running.

## 13. From Observe-Only to Advisory and Blocking

Transition modes based on readiness, not solely by calendar schedule.

### Stage 1: Observe-Only

- Run analysis and store results.
- Do not block merges via the gate within pilot scope.
- Triage finding samples and measure usefulness.
- Verify reports, baseline, and metadata.

### Stage 2: Advisory

- Surface clear warnings on PRs.
- Require reviewers to inspect important findings.
- Recommend fixing new findings.
- Document reasons when left unaddressed.
- Track remediation time and reopened findings.

### Stage 3: Selective Enforcement

- Start with high-confidence rules/conditions.
- Apply to New Code or ready modules.
- Set thresholds grounded in data and risk.
- Define owners and exception procedures.
- Monitor impact on lead time, PR throughput, and quality.

### Stage 4: Scale and Sustain

- Expand to other modules or teams backed by evidence.
- Periodically audit false positives and rule drift.
- Track analyzer/profile upgrades.
- Review expired exceptions and legacy technical debt.

### Readiness Criteria for Enforcement

- Key rules are verified against representative scenarios.
- Precision or actionability meets team-agreed targets.
- Pipeline produces reliable reports tied to exact revisions.
- Finding owners and reviewers understand messages.
- Gate thresholds do not generate unmanageable workload.
- Workflows exist for false positives, accepted risks, and exceptions.
- Rollback or tuning mechanisms exist if the gate causes unintended disruption.

No single precision threshold fits every rule. A high-impact security rule may justify higher triage overhead than a style rule. Criteria should reflect the impact of misses and team capacity.

## 14. Example: Evaluating a Rule in a Legacy Module

Suppose the analyzer flags many findings for overly broad exception catching in a legacy service.

### Initial Observation

The team enables the rule in report-only mode on that module. Across several PRs, 50 findings appear. Sampling by module and flow, the team confirms 35 true positives, 10 false positives caused by a legacy framework using a custom exception wrapper, 3 duplicates, and 2 needing further investigation.

Precision across classified findings is:

\[
\frac{35}{35+10}\times 100\% \approx 77.8\%
\]

The 3 duplicates and 2 inconclusive findings are omitted from the TP/FP denominator here; the report must state that exclusion clearly. To compute precision across all findings, finish classifying them or report unknowns separately.

### Post-Triage Actions

1. Inspect rule configuration to identify the framework pattern triggering false alarms.
2. Create a test or reproduction example for the valid pattern.
3. Consult rule/analyzer owners to check parameter tuning options.
4. If the rule cannot be configured cleanly, apply a narrow suppression for that pattern with documented rationale.
5. Keep the rule in observe-only while re-checking subsequent PRs.
6. Once results stabilize, consider moving the rule to advisory or enforcing on new code.

The team does not disable the whole rule because of 10 false positives. The 35 real findings still deliver value when fixed properly.

## 15. Example: Critical Findings Requiring Immediate Action During Observation

Observe-only mode does not mean every finding waits until the trial ends. If a scanner flags a critical vulnerability with a viable exploit path, verify it and escalate immediately to security handling.

Workflow:

1. Verify the finding and exploit conditions.
2. Assess exposure, data, and impact.
3. Notify the proper owner/security team per internal policy.
4. Apply mitigations or code fixes.
5. Re-run tests and analysis.
6. Record decision, evidence, and remediation status.

Observe-only only changes how automated pipeline gates are used; it does not waive the duty to address confirmed risks.

## 16. Governance of Feedback and Accountability

Observation needs clear roles so findings do not sit untouched on dashboards.

| Role | Responsibility |
|---|---|
| Developer | Verifies findings in modified code, supplies tests/context, and gives message feedback |
| Reviewer | Checks triage conclusions, confirms relevance and reasonable actions |
| Code owner | Supplies module context, history, and business exceptions |
| Quality owner | Manages observation goals, aggregates precision/actionability, proposes profile/gate |
| Security owner | Evaluates security findings, hotspots, and risk exceptions |
| Platform/CI owner | Ensures reliable scanner runs, report uploads, revision metadata, and pipeline status |

Teams should hold regular triage cadences and maintain a central decision log. High-risk findings must follow SLA/policy escalation rather than waiting for periodic triage if active risk exists.

## 17. Common Pitfalls in Observe-Only Mode

| Pitfall | Consequence | Proper Practice |
|---|---|---|
| Running analyzer without saving reports | Cannot evaluate trends or trace findings | Store reports and metadata per revision |
| Disabling quality gate completely without visibility | Team sees no observation outcomes | Display gate as informational, excluded from required checks |
| Using `continue-on-error` on entire scanner job | Masks scanner, upload, or auth failures | Separate gate result from execution/integration errors |
| Treating all legacy findings as false positives | Misses real technical debt | Separate legacy findings from false positives |
| Judging purely by severity without verification | Misplaced priorities and noise | Check conditions, impact, and evidence |
| Sampling only from one clean module | Conclusions unrepresentative of codebase | Stratified sampling across rules, modules, and risk |
| Computing precision with many unclassified findings | Misleading metrics | Report TP/FP/unknown explicitly with sampling method |
| Calling accepted risk a false positive | Loses track of real risk | Record classifications and exception approvals separately |
| Disabling rules broadly to lower counts | Loses coverage across modules | Tune parameters or use narrow suppressions |
| Switching to blocking merely because pilot time ended | Gate not yet proven useful | Graduate using readiness criteria and real evidence |

## 18. Observe Mode Implementation Checklist

- [ ] Observation goals and validation questions are documented.
- [ ] Module, branch, PR, and rule-set scope are defined.
- [ ] Analyzer/scanner runs on the exact revision and generates traceable reports.
- [ ] Quality Gate is displayed without blocking merges within pilot scope.
- [ ] Scanner, upload, metadata, and server-processing errors are surfaced separately.
- [ ] Baseline records commit SHA, tool version, profile, scope, and exclusions.
- [ ] New findings are distinguished from legacy and newly detected findings.
- [ ] Stratified sampling method covers severity, rules, and modules.
- [ ] Findings are classified as true positive, false positive, not applicable, duplicate, needs investigation, or accepted risk.
- [ ] Triage evidence and rationale are stored with finding IDs.
- [ ] Precision/actionability are computed over classified items with methodology stated.
- [ ] Recall is not inferred from finding lists without independent ground truth.
- [ ] Rule/profile changes have owners, rationale, and history.
- [ ] Suppressions/exclusions are narrowly scoped with review dates where appropriate.
- [ ] Critical findings escalate immediately upon confirmation.
- [ ] Clear criteria exist to move to advisory or blocking.
- [ ] After switching modes, false positives, reopens, and PR throughput impact remain monitored.

## Conclusion

Running in observe mode enables teams to introduce analyzers to legacy codebases while collecting evidence before enforcing blocking gates. Teams must run real scanners, store reports per revision, set a baseline, sample representative findings, verify true/false positives, and measure usefulness via precision, actionability, and triage time. Execution and upload errors must still surface; critical findings still follow risk policy. Once rules and profiles are tuned on evidence and readiness criteria are met, teams can transition from observe-only to advisory and selective enforcement, focusing first on new code and verified areas.
