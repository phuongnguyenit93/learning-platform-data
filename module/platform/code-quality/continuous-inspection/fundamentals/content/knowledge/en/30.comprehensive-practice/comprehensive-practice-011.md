# Evaluating the Process by Reliability, Feedback Speed, and Maintainability

A strong continuous inspection process must do three things simultaneously: produce trustworthy results, deliver feedback to developers quickly enough, and remain operable long-term as codebases, teams, and tools evolve. A pipeline that runs very fast yet skips modules or uses stale reports is not a good process. A scanner that detects accurately yet returns results hours later diminishes feedback value. A system packed with rules and dashboards that lacks owners, version control, or safe upgrade paths quickly becomes a burden.

This hands-on guide presents a way to evaluate the process across three dimensions:

- **Reliability:** whether analysis results are complete, accurate, repeatable, traceable, and reflect the exact source revision.
- **Feedback speed:** how fast developers receive actionable results, and which stages incur waiting time.
- **Maintainability:** whether the team can govern configurations, rules, toolchains, baselines, exceptions, and backlogs across cycles without relying on a single individual or manual steps.

These three dimensions must be evaluated separately before drawing conclusions. Never use a single composite score to hide a severe weakness. For instance, a pipeline with strong P50 feedback yet low completeness remains untrustworthy; a reliable pipeline requiring days to update a rule can be hard to maintain.

## 1. Evaluation Objectives and Scope

Process evaluation aims to answer practical questions:

1. Do Quality Gate results reflect the exact commit and full required inspection scope?
2. When the same commit is re-analyzed, are results consistent and explainable?
3. Do developers receive feedback early enough to fix issues within the same PR cycle?
4. When findings appear, can the team triage, assign owners, fix, and verify them?
5. Are rules, Quality Profiles, Gates, and toolchains versioned and owned?
6. Can the team upgrade analyzers or modify policies without unexpected disruption?
7. Is technical debt tracked and prevented from growing in new code?

### Defining Scope

Before measuring, specify:

- Repositories, services, and modules under evaluation.
- Languages, runtimes, and build systems.
- Main branch, release branches, and pull request types.
- Scanners, analyzers, Quality Profiles, and Quality Gates.
- Required checks: build, tests, coverage, static analysis, dependency scans, and other policies.
- Observation window, such as four to eight weeks.
- Pipeline owners and module owners.
- Exclusions such as generated code, vendor code, or archived modules.

In monorepos, evaluate key modules individually before aggregating. Do not assume all modules share identical builds, tests, owners, or risk profiles.

### Locking Down Units of Analysis

A metric can be measured per PR, CI run, finding, canonical finding, module, or repository. Specify the unit for each metric. For example, feedback time is measured per PR; complete import rate per analysis run; time to resolution per canonical finding; and module coverage against the scoped module list.

## 2. Three-Dimensional Evaluation Model

<table>
<thead>
<tr><th>Dimension</th><th>Core Question</th><th>Primary Evidence</th><th>Risk If Weak</th></tr>
</thead>
<tbody>
<tr><td><strong>Reliability</strong></td><td>Are results accurate, complete, and traceable?</td><td>Commit SHA, run metadata, raw reports, import status, test/coverage, repeat runs</td><td>False gate passes, missed findings, non-auditable data</td></tr>
<tr><td><strong>Feedback speed</strong></td><td>How quickly do developers receive actionable feedback?</td><td>Queue time, analysis duration, PR-to-feedback P50/P90, notification latency</td><td>Late feedback, costly fixes, prolonged PR cycles</td></tr>
<tr><td><strong>Maintainability</strong></td><td>Can the team govern and evolve the process over time?</td><td>Version control, ownership, upgrade history, exception expiry, runbooks, debt trends</td><td>Config drift, key-person dependency, rising operational cost</td></tr>
</tbody>
</table>

Each dimension needs both quantitative metrics and qualitative evidence. Metrics reveal trends; reviewing logs, configs, sample findings, and interviewing owners explain root causes.

## 3. Dimension One: Evaluating Reliability

Reliability is not synonymous with the scanner completing cleanly. A run can exit with code 0 yet omit modules, ignore reports, or apply the wrong baseline. Evaluate the entire path from source to Quality Gate outcome.

### 3.1. Revision Accuracy and Provenance

Every result must trace to:

- Repository/project identity.
- Commit SHA and branch/ref.
- PR ID or merge request ID if applicable.
- CI workflow/run/job ID.
- Analyzer, scanner, plugin, and runtime versions.
- Quality Profile, rule configuration, and Gate versions.
- Baseline/reference used.
- Report artifact and digest if available.
- Timestamp and import status.

If dashboards show only total finding counts without knowing which commit they belong to, the team cannot tell whether a finding was fixed in the current PR or came from an old report.

### 3.2. Analysis Completeness

Completeness answers: were all required components inspected?

Check:

- Were all in-scope modules built and analyzed?
- Did the scanner skip files due to wrong source roots or exclusions?
- Did required test suites actually run?
- Were coverage reports generated and imported?
- Did dependency scanners see both direct and transitive dependencies?
- Were generated code, test code, and production code classified accurately?
- Did reports suffer partial imports or timeouts?

Measurable metrics:

| Metric | Suggested Formula | Meaning |
|---|---|---|
| Module analysis completeness | Successfully analyzed modules / required modules | Module scope evaluated |
| Required check completion | Required checks with valid results / total required checks | Pipeline completeness |
| Report import success rate | Fully imported reports / generated reports | Reliability of report flow |
| Test execution completeness | Executed required test suites / total required suites | Test execution coverage |
| Coverage report availability | Runs with valid coverage reports / runs requiring coverage | Ability to produce coverage evidence |

Denominators must come from approved scope and required check lists. Never measure completeness by counting succeeded jobs if those jobs do not cover every required module.

### 3.3. Finding Accuracy and Precision

Evaluate by reviewing finding samples:

- Does the finding reproduce in source?
- Does the rule apply in this context?
- Are location and symbol accurate?
- Does severity match impact?
- Is the finding duplicated from another scanner?
- Do false-positive markings have evidence?
- Are known issues missed by the scanner?

On an expert-labeled sample set, estimate precision:

\[
Precision = \frac{True\ Positives}{True\ Positives + False\ Positives}
\]

Recall requires a known issue list or ground-truth test set:

\[
Recall = \frac{True\ Positives}{True\ Positives + False\ Negatives}
\]

Do not claim exact recall without a ground-truth list of real issues to compare against. Start with sample reviews, regression fixtures, or internal benchmarks.

### 3.4. Stability and Repeatability

Re-run the same commit under identical configuration to verify:

- Are finding identities stable?
- Do analyzed file/module counts match?
- Do coverage and metrics fluctuate unexpectedly?
- Do outcomes depend on caches, runners, or job ordering?
- Are there flaky tests or nondeterministic builds?

Suggested metric:

\[
Run\ Stability = \frac{Runs\ with\ equivalent\ results}{Total\ comparison\ runs}
\]

"Equivalent" should permit expected variations like timestamps or report ordering, without ignoring shifts in findings, scope, or Gate status.

### 3.5. Distinguishing Pass, Fail, and Not Evaluated

The pipeline must distinguish:

- **Passed:** all required checks ran completely and Gate conditions met.
- **Failed:** checks ran completely and detected policy violations.
- **Error:** check or processing system encountered a technical error.
- **Not evaluated:** missing data or missing required check precludes a conclusion.

Missing reports must never convert into zero findings. Scanner timeouts must never count as a Gate pass. If a mandatory module was skipped, overall status must reflect unevaluated or error per policy.

## 4. Dimension Two: Evaluating Feedback Speed

Feedback speed measures elapsed time from a code change until developers receive actionable results. Scanner runtime is only one component of that duration.

### 4.1. Defining Time to Feedback

For each PR:

\[
TTF = t_{first\ actionable\ feedback} - t_{PR\ update}
\]

The endpoint is when required results become visible to the developer, not merely when the scanner process exits. If a report is generated yet upload/import fails, feedback has not arrived.

Distinguish metrics:

- Commit-to-feedback.
- PR-to-first-feedback.
- Time to complete all required checks.
- Scanner analysis duration.
- Report delivery/import latency.
- CI queue time.

Never compare teams using different start and end timestamps.

### 4.2. Decomposing Pipeline Duration

\[
T_{feedback} = T_{queue} + T_{setup} + T_{build/test} + T_{analysis} + T_{report/import} + T_{notification}
\]

This decomposes sequential stages. If jobs execute in parallel, use critical path or end-to-end timestamps rather than summing all job durations.

| Stage | What to Measure | Diagnostic Question |
|---|---|---|
| Queue | Runner wait time | Is there runner scarcity or concurrency throttling? |
| Setup | Checkout, cache restore, tool bootstrap | Are tools/dependencies downloaded redundantly? |
| Build/test | Compile and prerequisite tests | Are builds repeated or unsuitable suites run on every PR? |
| Analysis | Scanner runtime | Can incremental analysis or rule tuning help? |
| Report/import | Upload, parse, map, and persist report | Are there timeouts, schema mismatches, or API bottlenecks? |
| Notification | PR annotations/status updates | Are results surfaced and notified promptly? |

### 4.3. Using Medians and Percentiles

Track:

- P50/median: typical experience.
- P75: slowdown affecting a sizable share of PRs.
- P90/P95: distribution tail and slow outliers.
- Sample size: number of PRs in the cohort.

Never report averages alone. A few very slow PRs skew averages upward while medians look fine; conversely, a good median can hide a severe P90 tail.

Example:

| Metric | Baseline | Illustrative Target |
|---|---:|---:|
| PR-to-feedback P50 | 9 min | Under 7 min |
| PR-to-feedback P90 | 34 min | Under 18 min |
| Required checks completion | 94% | Over 99% |
| Report delivery P90 | 4 min | Under 2 min |

Do not apply these targets mechanically. Ground targets in actual baselines while keeping guardrails on completeness, accuracy, and scanner coverage.

### 4.4. Fast Feedback Without Sacrificing Completeness

Pipelines can be tiered into layers:

- **Fast feedback:** formatting, linting, targeted unit tests, and lightweight rules that run quickly.
- **PR quality checks:** static analysis, coverage, security checks, and mandatory Quality Gates.
- **Extended checks:** integration tests, full dependency scans, architecture checks, or heavier inspections.
- **Scheduled analysis:** full scans or checks unnecessary on every minor edit.

Tiering requires policy approval. Never drop a mandatory check without flagging scope or risk. Early fast results should indicate which checks finished and which are still running.

## 5. Dimension Three: Evaluating Maintainability

Maintainability is the capacity to keep operating, explaining, updating, and improving the process without relying on tribal knowledge or manual intervention.

### 5.1. Configuration Governance

Check:

- Are analyzers, scanners, plugins, and runtimes version-pinned?
- Do CI actions/plugins use immutable references where required?
- Do critical container images use digests?
- Do dependencies have lockfiles or proper verification mechanisms?
- Do Quality Profiles and Gates maintain version history?
- Are changes to rules, severities, parameters, and exclusions reviewed?
- Can the exact configuration of a historical run be reproduced?

A configuration living solely inside an admin UI without snapshots/audits is hard to reproduce. Manage config as code or export snapshots per platform capability.

### 5.2. Ownership and Finding Resolution Workflows

Every key area needs an owner:

- Platform/CI owner: runners, workflows, and report integration.
- Quality profile owner: rules, severities, and policies.
- Service/module owner: findings within their code scope.
- Security owner: vulnerability policies and related exceptions.
- Developer/reviewer: verifying remediation in PRs.

Track:

- Finding ownership rate.
- Time from first seen to triage/assignment.
- Overdue findings count.
- Reopen rate.
- Overdue unreviewed exception rate.
- Modules lacking clear owners.

### 5.3. Upgrades and Compatibility

The process needs a workflow to:

1. Monitor releases and security advisories.
2. Evaluate compatibility with languages, runtimes, builds, and report schemas.
3. Run old and new analyzers on the same commit.
4. Compare findings, metrics, runtime, and Quality Gate outcomes.
5. Review false positives, missed findings, and rule mappings.
6. Roll out via shadow/pilot/advisory/enforcement stages where appropriate.
7. Save decisions and rollback references.

Do not freeze old toolchains indefinitely just to avoid deltas. Nor should versions be bumped across all repositories without testing impact.

### 5.4. Managing Exceptions and Baselines

Exceptions require:

- Concrete finding/rule and scope.
- Rationale, risk owner, and approver.
- Creation date and expiration or review date.
- Evidence and revocation triggers.
- Audit trail on changes.

Baselines must tie to commits/references with history. Never reset a baseline to turn new findings into legacy debt or force a green Gate.

### 5.5. Technical Debt and Improvement Capacity

Track:

- New findings in new code.
- Legacy backlog by severity/category.
- Technical debt items with owners and acceptance criteria.
- Coverage in new code and high-risk areas.
- Duplication/complexity at hotspots.
- Findings recurring after remediation.
- Triage time and time to resolution.

Never use a drop in finding count alone as proof of improvement. Counts can drop because rules were disabled, scope shrank, or reports went missing.

## 6. Designing a Balanced Metric Suite

A metric suite should include leading indicators (early signals), outcome indicators (results), and guardrails (quality safeguards).

| Dimension | Metric | Role |
|---|---|---|
| Reliability | Required check completion | Completeness guardrail |
| Reliability | Report import success rate | Data pipeline guardrail |
| Reliability | Analysis repeatability | Stability |
| Reliability | Finding precision sample | Detector quality |
| Reliability | Reopen rate | Remediation quality |
| Feedback speed | PR-to-feedback P50/P90 | End-to-end experience |
| Feedback speed | Queue time P90 | Infrastructure bottleneck |
| Feedback speed | Analysis duration | Scanner performance |
| Feedback speed | Report delivery latency | Integration performance |
| Maintainability | Configuration drift/change history | Configuration governance |
| Maintainability | Finding ownership rate | Actionability |
| Maintainability | Exception overdue rate | Exception control |
| Maintainability | Tool upgrade lead time | Upgradability |
| Maintainability | Legacy debt trend | Long-term improvement |

### Do Not Collapse into a Single Score

You can use a maturity scale per dimension while keeping scores separate. An average score can mask poor reliability when speed and maintainability look high.

If the organization still requires an aggregate score, publish weights, per-dimension minimum floors, and missing-data rules. Never allow high speed scores to offset skipped mandatory checks.

## 7. Suggested Maturity Scale

The scale below is a self-assessment tool, not a certification standard.

| Level | Reliability | Feedback Speed | Maintainability |
|---|---|---|---|
| 0 — None | No results or unknown scope | Timing unmeasured | No owner or managed configuration |
| 1 — Manual | Results tied to local machines, lacks provenance | Unstable feedback, often post-merge | Rules/tools changed manually, no history |
| 2 — Basic Automation | CI runs yet misses reports or modules | PR feedback exists without stage/percentile tracking | Partial owners; versioning and exceptions managed inconsistently |
| 3 — Controlled | Scope, commit, reports, and Gate traceable | P50/P90 tracked with bottleneck analysis | Versioned configs, reviewed upgrades, clear ownership |
| 4 — Continuous Improvement | Repeatability, completeness, and finding quality monitored | Critical path optimized while keeping guardrails | Governance, expiries, audits, roadmap, and periodic feedback loops |

Cite concrete evidence for every level scored. Never raise a score simply because tools are installed or dashboards exist.

## 8. Step-by-Step Practical Evaluation Process

### Step 1: Build an Inventory

List repositories/modules, owners, languages, build tools, scanners, profiles, gates, and required checks.

### Step 2: Pick an Observation Window

Choose a window representative of normal activity, spanning small/large PRs and varied changes. Note periods with incidents, freezes, or toolchain upgrades.

### Step 3: Collect Raw Evidence

Gather:

- CI run logs and statuses.
- Commit/PR metadata.
- Raw scanner reports.
- Report import statuses.
- Quality Gate results and conditions.
- Analyzer/profile/gate versions.
- Test/coverage reports.
- Finding lifecycle events.
- Exception and suppression records.
- Runner queue/runtime metrics.

### Step 4: Verify Data Quality

Check commit linkage, report completeness, duplicate records, missing events, timestamps/timezones, module scope, and consistency between raw reports and dashboards.

### Step 5: Compute Metrics per Defined Contracts

Document start/end events, cohorts, units, exclusions, aggregations, and sample sizes. Separate new code from legacy code; separate findings from debt items.

### Step 6: Review Samples

Sample findings across severities, categories, and modules to evaluate false positives, locations, remediation guidance, and deduplication. Inspect PRs with slow feedback and findings with long TTR.

### Step 7: Score Maturity per Dimension

Score reliability, feedback speed, and maintainability independently. Include evidence and limitations for each score.

### Step 8: Select Improvements

Prioritize bottlenecks with clear impact that can be re-measured—for example, fixing report imports, adding runner capacity, syncing profiles, or automating owner assignment.

### Step 9: Re-Measure and Review

Compare using identical definitions/cohorts after improvements. Check guardrails to confirm speed gains did not erode reliability.

## 9. Practice Example: Evaluating a Payment Service Pipeline

Suppose the Payments team owns a three-module Java service: API, reconciliation worker, and batch reporting. The pipeline runs build, unit tests, JaCoCo, static analysis, and dependency scanning.

### 9.1. Collected Baseline

Over four weeks, the team collects illustrative data:

| Metric | Baseline Result |
|---|---:|
| Eligible PRs | 120 |
| Required check completion | 96% |
| Report import success | 97% |
| Analysis repeatability | 98% |
| Finding precision sample | 91% |
| PR-to-feedback P50 | 8 min |
| PR-to-feedback P90 | 29 min |
| Queue time P90 | 11 min |
| Finding ownership rate | 82% |
| High finding TTR P50 | 3 days |
| High finding TTR P90 | 16 days |
| Overdue exceptions | 9 |

These numbers illustrate the evaluation methodology only.

### 9.2. Findings Across the Three Dimensions

**Reliability**

- Some modules were skipped when a build profile was inactive.
- Report imports failed on several runs while dashboards failed to show partial status clearly.
- Finding precision was relatively strong, yet sampled false positives clustered in generated sources.

**Feedback Speed**

- P50 was acceptable.
- P90 was high due to runner queues during peak hours.
- Report import added several minutes after the scanner exited.

**Maintainability**

- Some legacy findings lacked owners.
- Expired exceptions remained unreviewed.
- Analyzer versions were upgraded manually per repository.

### 9.3. Maturity Scoring

| Dimension | Level | Rationale |
|---|---:|---|
| Reliability | 2 | Automated yet still missing module/report completeness |
| Feedback speed | 2 | PR feedback exists, yet P90 and queue times remain high |
| Maintainability | 2 | Basic config exists, yet exceptions and upgrades lack full governance |

These scores do not grade code quality. They pinpoint where the process needs improvement.

### 9.4. Improvement Plan

| Priority | Action | Expected Outcome | Verification Metric |
|---|---|---|---|
| 1 | Fail Gate when required modules/reports are missing | Eliminate false passes | Required check completion, import success |
| 2 | Fix source roots/exclusions for generated code | Reduce noisy findings | Precision sample, scope completeness |
| 3 | Add runner capacity or optimize queues | Lower feedback tail latency | Queue P90, PR feedback P90 |
| 4 | Speed up report import and PR annotations | Deliver feedback sooner | Report delivery P90 |
| 5 | Assign owners by module/path | Accelerate finding triage | Ownership rate, assignment delay |
| 6 | Establish exception review schedule and expiry | Reduce stale exceptions | Overdue exception rate |
| 7 | Pin analyzers and roll out via pilot | Controlled upgrades | Upgrade lead time, rollback events |

### 9.5. Post-Improvement Guardrails

The team accepts speed optimizations only if:

- Required checks still run in full.
- Report imports do not degrade.
- Finding precision stays above agreed floor.
- No modules are dropped from scope without approval.
- Quality Gate still accurately evaluates baseline and new code.

## 10. Case Analysis: Fast Yet Untrustworthy

A team cuts pipeline runtime from 25 minutes to 8 minutes. However, review reveals they dropped full dependency scanning and stopped waiting for coverage report imports. Dashboards still report passing status.

Assessment:

- Feedback speed appears improved.
- Reliability degraded because mandatory checks no longer run.
- Maintainability may degrade if the change was unversioned and unapproved.

Conclusion: this is not an overall improvement. Restore required checks or explicitly tier feedback layers, mark long-running checks pending, and allow merging only once mandatory policy checks finish.

## 11. Case Analysis: Accurate Yet Too Slow

A security scanner achieves high precision yet takes 45 minutes per PR. Developers routinely merge after checking only unit tests, while security reports arrive late.

Remediation direction:

- Profile stages to see whether time goes to build, scanner, or report import.
- Run fast checks for lightweight rules and incremental analysis where supported.
- Use safe caching, pin toolchains, and eliminate duplicate builds.
- Run full scans on schedule or pre-release if policy permits, while retaining mandatory security checks on PRs.
- Clearly show in-progress check status; never treat pending as passing.

Re-evaluate both TTF and completeness. The goal is cutting wait time without losing critical detections.

## 12. Case Analysis: Runs Well Yet Hard to Maintain

A pipeline is accurate and fast, yet only one engineer knows how to update the Quality Profile. Exceptions live in a separate spreadsheet, analyzer versions drift across repositories, and no rollback path exists.

Risks:

- Configuration drift across projects.
- Unreviewed rule edits.
- Bus-factor freeze if the owner leaves.
- Expired exceptions ignored.
- Inability to reproduce historical results.

Improvements:

- Version-control profiles/gates or store snapshots.
- Assign owners and reviewers for configurations.
- Move exceptions into a system with auditing/expiry.
- Pin analyzers/plugins and establish an upgrade cadence.
- Write runbooks for triage, import failures, and rollbacks.
- Audit configurations periodically.

## 13. Connecting Quality Profile, Gate, and New-Code Policy

A maintainable process balances two goals:

1. Preventing new issues from entering the codebase.
2. Paying down legacy backlog with clear prioritization.

The Quality Profile defines active rules; the Quality Gate defines pass/fail criteria; the baseline defines what counts as new code. All three must be governed together.

### New-Code Gate

Example conditions:

- Zero new Critical/High security findings on mandatory rules.
- New-code coverage meets agreed threshold.
- New-code duplication stays within limits.
- Required analyses and report imports complete.

Concrete thresholds must reflect project type, tool definitions, and verified baselines. Never copy a generic internet threshold across all repositories.

### Legacy Backlog

Legacy findings need:

- Deduplication and retained source provenance.
- Classification by risk/severity/category.
- Assigned owners and remediation plans.
- Inclusion in a debt register when reflecting long-term cost.
- Time-bound exceptions if not immediately fixable.

Never reset a baseline to wipe out a backlog. Nor should every legacy finding block every new PR unless that matches an approved transition strategy.

## 14. Change Governance and Long-Term Operations

Evaluating maintainability requires examining configuration and tooling lifecycles.

### Changing Analyzers or Profiles

Before applying changes:

1. Record old and new versions.
2. Run comparison trials on the exact same commit.
3. Compare new/absent/updated/merged/split findings.
4. Review sample findings and false positives.
5. Compare metrics, runtime, and report schemas.
6. Simulate Quality Gate outcomes.
7. Roll out via shadow/pilot/advisory stages if impact is broad.
8. Save decisions and rollback references.

### Managing Exceptions

Every exception needs rationale, scope, risk owner, approval, expiry/review date, and evidence. Dashboards should surface approaching and overdue exceptions.

### Managing Baselines

Baselines require commit/reference linkage, owners, and change history. Update only with clear rationale, review, and saved snapshots. Never auto-update baselines after Gate failures.

### Managing Reports and Artifacts

Retain reports long enough for investigation and audits per policy. Tag reports with commit, run ID, analyzer/profile versions, and digests where needed. Restrict access appropriately to source/evidence sensitivity.

## 15. Designing an Evidence-Backed Scorecard

A scorecard should contain these columns:

| Field | Meaning |
|---|---|
| Dimension | Reliability, Feedback Speed, or Maintainability |
| Metric/criterion | Evaluated metric or condition |
| Definition | Formula, events, scope, and unit |
| Baseline | Value during the observation window |
| Target | Goal paired with guardrails |
| Evidence | Report/log/config/issue references |
| Confidence | High, Medium, or Low |
| Owner | Accountable owner |
| Gap | Identified gap |
| Action | Improvement action |
| Review date | Next evaluation date |

### Conclusion Confidence

- **High:** complete data, exact revisions, provenance, and repeatability.
- **Medium:** usable evidence with scope or sampling limitations.
- **Low:** manual data, missing metadata, or unverified claims.

Confidence does not replace severity. Severe risks still demand immediate attention even when initial evidence is incomplete.

## 16. Common Pitfalls When Evaluating Processes

1. Measuring only pipeline duration while ignoring report delivery and queues.
2. Looking only at finding counts without checking completeness.
3. Treating scanner exit code 0 as proof every module was analyzed.
4. Merging false positives, accepted risks, and fixed items into one "resolved" bucket.
5. Reporting medians only while ignoring P90 and open issues.
6. Optimizing speed by dropping required checks.
7. Using a single composite score to mask poor reliability.
8. Comparing cohorts with differing scopes, severity mixes, or metric definitions.
9. Failing to version analyzers, profiles, gates, and exclusions.
10. Lacking owners for rules, exceptions, findings, and modules.
11. Resetting baselines to turn dashboards green.
12. Judging maintainability solely by document existence without checking usability.
13. Failing to archive raw evidence, making results non-reproducible.
14. Using metrics to rank individuals rather than improve systems.

## 17. Three-Dimensional Evaluation Checklist

### Reliability

- [ ] Results bind to exact repository, commit, branch, and CI run.
- [ ] Analyzer, profile, gate, and toolchain versions recorded.
- [ ] All modules and required checks analyzed completely.
- [ ] Builds/tests/coverage/reports generated and validly imported.
- [ ] Passed, Failed, Error, and Not evaluated distinguished.
- [ ] Sample findings, false positives, and duplicates inspected.
- [ ] Same commit can be re-run with explainable results.
- [ ] Raw reports and provenance traceable.

### Feedback Speed

- [ ] Start/end events for time to feedback defined.
- [ ] PR-to-feedback P50/P90 and sample size tracked.
- [ ] Queue, build, analysis, import, and notification decomposed.
- [ ] Fast results and pending checks clearly separated.
- [ ] Speed optimizations do not reduce required check completion.
- [ ] PRs or findings exceeding feedback targets tracked.

### Maintainability

- [ ] Toolchains and analyzers pinned/upgraded in a controlled manner.
- [ ] Quality Profiles/Gates maintain version history and owners.
- [ ] Rule/exclusion/parameter changes reviewed.
- [ ] Exceptions carry approvals, scopes, and expiries.
- [ ] Baselines have references and are not arbitrarily reset.
- [ ] Findings/debt items have owners and remediation criteria.
- [ ] Runbooks exist for failures, triage, upgrades, and rollbacks.
- [ ] Review cadences exist for metrics, profiles, and backlogs.

## 18. Sample 30-60-90 Day Improvement Plan

Tailor plans to current maturity and team capacity. Example:

| Phase | Focus | Deliverables |
|---|---|---|
| 0-30 days | Verify reliability and data | Inventory, metric definitions, completeness checks, evidence register |
| 31-60 days | Reduce feedback bottlenecks and standardize ownership | Queue/import improvements, owner mapping, triage SLAs, exception reviews |
| 61-90 days | Strengthen governance and long-term improvement | Analyzer upgrade process, profile versioning, new-code gate, debt roadmap |

Every action needs an owner, target date, verification metric, and guardrails. If reliability falls below minimum expectations, fix completeness and traceability before optimizing speed or expanding enforcement.

## 19. Practical Principles

- Evaluate reliability, feedback speed, and maintainability as three separate dimensions.
- Begin with explicit scope, revision, and metric contracts.
- Verify completeness, correctness, provenance, and repeatability before trusting Quality Gates.
- Measure end-to-end feedback with actionable timestamps, not just scanner runtime.
- Use medians/P90, sample sizes, and stage breakdowns to pinpoint bottlenecks.
- Track ownership, exceptions, baselines, upgrades, and debt backlogs to evaluate maintainability.
- Never trade away required checks or accuracy merely to shorten pipeline duration.
- Never treat a single composite score or isolated metric as proof of process quality.
- Tie every conclusion to evidence, confidence, owner, and concrete actions.
- Re-measure post-improvement using identical definitions and guardrails.

A mature continuous inspection process does more than simply run or emit numerous findings. It produces trustworthy results on the exact source, delivers feedback fast enough for developers to act, and maintains governance clear enough to operate across ongoing changes. Evaluating all three dimensions alongside evidence, metrics, and improvement plans helps teams target true bottlenecks, protect new-code quality, and steadily lower codebase maintenance costs.
