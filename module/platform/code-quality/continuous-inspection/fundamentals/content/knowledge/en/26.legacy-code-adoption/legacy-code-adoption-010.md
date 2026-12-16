# Keeping Improvement Transparent Instead of Gaming Metrics

When introducing continuous inspection to a long-lived codebase, teams often start with a sizable backlog, low coverage, high duplication, or high-complexity modules. After a few sprints, dashboards may look much better: finding counts drop, coverage climbs, and quality gates turn green. Yet those numbers only carry meaning when they reflect genuine code changes and stronger risk control.

A team can accidentally or intentionally polish reports by widening exclusions, turning off rules, suppressing findings in bulk, shifting baselines, dropping hard-to-test files from scope, writing tests solely to touch lines, or moving complex logic into another module. Dashboards improve while real quality stagnates—or risks vanish from view. Therefore, when improving legacy code, protect metric integrity and log every change to scope, measurement, policy, and risk acceptance.

This lesson sits within **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**. It focuses on keeping improvement transparent: distinguishing real progress from measurement shifts, managing baselines and exceptions, disclosing data limits, preserving remediation evidence, and building auditable reports.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain why metrics can improve without real quality gains.
- Spot metric-gaming behaviors such as shifting scope, exclusions, suppressions, or baselines.
- Separate real remediation, accepted risks, false positives, and unverified findings.
- Keep metric definitions and comparison scopes consistent across periods.
- Govern changes to quality profiles, rules, thresholds, and quality gates with an audit trail.
- Measure new-code quality and accumulated technical debt separately.
- Evaluate coverage, duplication, complexity, and issue counts alongside supporting evidence.
- Record owner, rationale, expiration, and evidence for every exception.
- Design reports capturing progress, residual risks, and data limitations honestly.
- Cultivate continuous improvement habits without turning metrics into targets for manipulation.

## 2. What Does Transparency Mean in Legacy Code Improvement?

A transparent process allows readers to answer:

1. **What changed in the code?** Which modules, files, behaviors, or architectures were modified?
2. **What changed in measurement?** Did analyzers, rules, profiles, baselines, thresholds, or exclusions change?
3. **Which scope did metrics cover?** New code, entire codebase, one module, or a subset of files?
4. **What evidence supports the result?** Which tests, reports, commits, reviews, incidents, or telemetry back the conclusion?
5. **Which risks remain?** What open findings, exceptions, missing data, or analysis limits must be disclosed?
6. **Who owns the next step?** Who is accountable, by when, and under what completion criteria?

Transparency does not require every metric to go up or every finding to close. An honest report may show stagnant coverage, growing legacy debt, or active exceptions. What matters is that numbers reflect reality and guide sound decisions.

### Distinguishing Real Progress from Measurement Shifts

| Situation | Likely Real Progress When… | Likely Just a Measurement Shift When… |
|---|---|---|
| Coverage rises | New tests verify behavior and critical branches, with complete reports. | Exclusions widened or source scope shrank. |
| Findings drop | Root causes were fixed and analyzer confirms issues gone. | Rules were disabled, profiles changed, or findings suppressed in bulk. |
| Duplication drops | Clones consolidated or shared design improved while contracts hold. | Generated/legacy code dropped from scope or scanner clone detection shifted. |
| Complexity drops | Control flow simplified and guarded by tests. | Logic merely moved to another helper/module without lowering total complexity. |
| Quality gate passes | Required conditions met on exact commit with full reports. | Thresholds lowered, baseline shifted, or checks skipped. |
| Technical debt drops | Debt items fixed, verified, and residual risk lowered. | Tickets closed or relabeled without code or root-cause changes. |

## 3. Why Are Metrics Easily Gamed?

Metrics often track goals, compare periods, and report progress. Once one number becomes the sole target, teams tend to optimize how it is calculated or logged rather than improving the underlying quality it represents.

Common drivers:

- **Pressure to pass thresholds:** wanting green dashboards before a release or governance review.
- **Unclear denominators:** percentages shift easily when file scopes or code categories change.
- **Silent definition changes:** rules, analyzers, or baselines update while reports compare across runs as unchanged.
- **Counting status instead of outcomes:** ticket closures or suppressions counted as real fixes.
- **Missing evidence:** no tests, commits, or reports proving root causes were resolved.
- **Unfair comparisons:** large legacy modules and new microservices ranked by raw counts.
- **Misaligned incentives:** individuals or teams evaluated directly by a single metric.

To curb this risk, treat metrics as signals needing interpretation rather than goals in themselves. Combine multiple evidence sources and state measurement rules openly.

## 4. Governing Metric Definitions and Scopes

Before comparing results across two points in time, verify both share identical definitions, units, source scopes, and baselines.

Every metric should maintain a data contract covering:

- Name and intended use.
- Formula or tool-provided definition.
- Unit and denominator if expressed as a ratio.
- Repository/module/file scope.
- Code types included: production, test, generated, vendor, or migration.
- Baseline and time window.
- Analyzer, plugin, and rule/profile versions.
- Exclusions and suppression policies.
- Refresh timestamp and data source.
- Owner accountable for the definition.

### Example: Coverage

Never report simply "coverage rose from 60% to 75%" without confirming both measurements shared metric type and source scope.

Check:

- Line coverage or branch coverage?
- Did reports run from the same test suite, or did test selection shift?
- Are main sources and generated sources handled identically?
- Were files added to or dropped from the denominator?
- Does coverage cover the full codebase or new code only?
- Do commits and class files come from the exact same build?

If scope changed, report old and new baselines separately with explanations. Never plot them as one continuous trend line once denominators cease to match.

### Example: Duplication

Duplication shifts with line thresholds, token minimums, language rules, file exclusions, and analyzer clone logic. Upgrading tools or editing configs can shift figures without source edits. Save tool/profile versions and clone reports to prove duplicates were genuinely addressed.

### Example: Complexity

Complexity spans distinct definitions such as cyclomatic complexity or cognitive complexity. Never compare figures across differing tools, units, or scopes. Beyond per-function values, inspect module/hotspot totals and edit history to ensure complexity actually shrank rather than just relocating.

## 5. Keeping Baselines Stable with Full History

Baselines define the anchor for calculating deltas. In continuous inspection, baselines may be PR merge bases, release versions, reference branches, or chosen timestamps.

Baselines must be:

- Clearly defined and stored alongside reports.
- Changed only with rationale, approver, and effective date.
- Retained with historical anchors for comparison.
- Applied consistently throughout a reporting cycle.
- Checked for impact after rebases, target-branch swaps, or New Code rule edits.

### Misleading Baseline Shifts

- Picking a fresher anchor solely to ignore old debt without disclosure.
- Swapping target branches to shrink the new-code subset while comparing against prior periods.
- Resetting baselines right before reporting so metrics look cleaner.
- Using differing baselines across modules silently.

Rebaselining is sometimes legitimate, such as post-migration or adopting a new policy. Still, document rationale, scope, timestamp, and comparability impact. Keep old historical series distinct and start a fresh series when definitions shift substantially.

## 6. Exclusions Require Rationale and Strict Bounds

Exclusions omit files or code paths from inspection or metrics. Some exclusions make sense—binaries, third-party vendor code, generated outputs, or build directories. Unchecked exclusions, however, polish metrics artificially.

### Exclusion Management Workflow

1. Specify exact files/paths and technical rationale.
2. Clarify what is omitted from scans or metrics.
3. Estimate effects on coverage, issue counts, duplication, and gates.
4. Log proposer, approver, and effective date.
5. Keep patterns as narrow as possible.
6. Set review dates for temporary exclusions.
7. Report excluded file/LOC counts and share of total scope when feasible.

### Legitimate Exclusion Examples

- `build/` directories holding compiled artifacts rather than maintained source.
- Unmodified third-party vendor code, while still scanning dependencies via appropriate tools.
- Controlled generated sources where templates/generators still undergo review and testing.

### Suspect Exclusion Examples

- Dropping entire high-finding packages without technical justification.
- Excluding test sources or tricky classes to boost coverage without disclosing denominators.
- Hiding high-complexity modules from dashboards.
- Broad wildcard patterns accidentally excluding newly added files.

Exclusions do not remove risk. If excluded code still executes in production, document compensating controls and accountable owners.

## 7. Suppressions and False Positives Are Not Remediation

Suppression hides or mutes a finding via analyzer mechanisms. A false positive is a detection verified not to represent a real bug. Neither constitutes remediation.

| Status | Meaning | Counts as Fixed? |
|---|---|---|
| **Remediated** | Root cause fixed with verification evidence. | Yes. |
| **False positive** | Finding verified inaccurate in real context. | Not a code fix; record rationale and evidence. |
| **Accepted risk** | Real issue accepted by authorized owner within scope/time. | No. Risk persists. |
| **Suppressed** | Analyzer hides finding via exception or annotation. | No. Must link to rationale and risk status. |
| **Won't fix/deferred** | Team formally chose not to fix yet. | No. State rationale and residual risk. |
| **Unverified** | Insufficient evidence to conclude. | No. |

### Transparent Suppression Rules

- Suppress only reviewed findings.
- Scope tightly to the line, method, or class needed.
- Document rationale, rule ID, and linked issue/decision record.
- Require owners and review dates on temporary exceptions.
- Monitor suppression counts, ages, and concentrations.
- Never suppress entire rules to force green gates.
- Confirm CI and IDEs apply suppressions identically or document differences.

For false positives, preserve evidence to avoid repeat triage. Never use false-positive status as a fast closure shortcut for inconvenient issues.

## 8. Do Not Equate Ticket Closure with Quality Improvement

Issue trackers reflect workflow status; scanners reflect source or artifact analysis. Link both systems without substituting one for the other.

Tickets close for many reasons:

- Code was fixed.
- Finding proved a false positive.
- Risk was accepted.
- Finding merged into another ticket.
- Ticket was duplicate or obsolete.
- Owner stopped tracking it.

Only the first reflects technical remediation, and even code fixes demand re-verification. Keep other outcomes in distinct statuses so reports never tally everything as "resolved issues."

### Minimum Evidence to Close Remediation

- Commit/PR holding the fix.
- Related unit or regression tests.
- Fresh scan on that exact commit.
- Verified finding identity or rule/location match.
- Review/approval if touching sensitive code.
- Residual risk notes if only partially mitigated.

If a finding vanished because its file dropped out of scan scope, that is not remediation. Check source scope and report completeness before closing tickets.

## 9. Coverage: Measure Test Quality, Not Raw Percentages

Coverage shows code executed during tests per tool definitions. It does not prove tests check right outcomes or cover all business scenarios.

### Coverage-Gaming Behaviors

- Writing assertion-free tests that merely execute lines or methods.
- Dropping hard-to-test files from source scope.
- Moving production logic into generated/test folders to alter denominators.
- Publishing reports from empty runs or ignored test failures.
- Presenting line coverage as though it were branch or condition coverage.
- Mixing reports across mismatched commits or builds.

### Responsible Coverage Evaluation

- State exact coverage metric and denominator.
- Separate new-code coverage from overall coverage.
- Verify tests assert intended behaviors.
- Prioritize risky branches, boundary cases, error paths, and business invariants.
- Use mutation testing or assertion reviews when deeper assurance is needed.
- Store reports and test logs tied to commit SHAs.
- Disclose exclusions and missing reports.

Low coverage highlights untested areas without ranking business risk on its own. Combine with business criticality, change frequency, and incident history.

## 10. Duplication: Shrink Clones Without Hiding Scope

High duplication raises maintenance cost when identical logic must change everywhere. Still, not every look-alike snippet should collapse into a shared abstraction.

### Duplication-Gaming Behaviors

- Excluding clone-heavy modules.
- Quietly raising minimum line or token thresholds.
- Moving duplicated files into generated-source paths.
- Refactoring one copy while dropping other clones from scope.
- Introducing over-generalized abstractions solely to shrink duplicated line counts.

### Assessing Genuine Remediation

- Save clone groups before and after.
- Distinguish shared business semantics from coincidental syntax matches.
- Ensure new abstractions carry clean contracts without increasing coupling.
- Write behavioral tests before merging clones.
- Verify both source modules and consumers post-refactor.
- Keep metric rules, thresholds, and exclusions constant.

If keeping intentional duplication, document rationale and scope—for example, separate domain validations needing independent evolution. Reports should distinguish verified duplication debt from justified separation.

## 11. Complexity: Do Not Merely Relocate Complexity

Complexity metrics flag functions or modules with tangled control flows. Refactoring can shrink a single method's score while raising overall system complexity or coupling.

### Complexity-Gaming Behaviors

- Splitting one method into tiny fragments without reducing aggregate complexity.
- Shuffling branches into helpers, utilities, or other modules without clarifying ownership.
- Using reflection, callbacks, or dynamic dispatch to hide control flow from metrics.
- Silently swapping complexity metric types or thresholds.
- Moving logic outside measured source scopes.

### Evaluating Genuine Improvement

- Compare before/after complexity using identical definitions.
- Inspect function, class, and module totals together.
- Evaluate cohesion, coupling, and dependency direction.
- Review diffs to verify logic simplified rather than shifted.
- Run behavioral tests covering edge cases.
- Monitor post-refactor bug and churn trends on the hotspot.

The aim is making code easier to understand, test, and change safely—not lowering one local number.

## 12. Quality Gates: Do Not Move Goalposts Mid-Game

Quality gates turn metrics and findings into pass/fail checks. Lowering thresholds or dropping required checks to turn pipelines green strips away baseline assurance.

### Governing Gate Changes

Every gate edit should record:

- Rationale and objective.
- Prior and updated policy/profile revisions.
- Added, altered, or removed conditions.
- Affected repositories and modules.
- Trial results on representative commits or corpora.
- Approver and effective date.
- Communication and rollback plans.

### Distinguishing Fail, Error, and Accepted Risk

- **Fail:** complete valid data where a mandatory condition failed.
- **Error:** unable to evaluate due to scanner, runner, or service failure.
- **Unknown/incomplete:** missing reports or unverified scope.
- **Accepted risk:** genuine risk formally accepted within bounded scope and duration.
- **Pass:** all mandatory conditions evaluated cleanly and satisfied.

Never turn errors into passes by dropping checks. Never count accepted risks as fixed issues. For emergency overrides, log approver, reason, mitigations, and review date.

## 13. Measuring New Code and Overall Code Separately

In legacy adoption, these two views answer distinct questions:

- **New code:** are active changes adding debt or fresh risk?
- **Overall code:** what issues remain across the accumulated codebase and how are they trending?

Never cite rising new-code metrics as proof all legacy debt shrank. Equally, do not force every PR to clear historical debt unless policy mandates it.

A transparent report can structure metrics clearly:

| Scope | Metric | Result | Interpretation |
|---|---|---|---|
| New code | Coverage | 86% | Meets new-change target; report matches current PR. |
| Overall | Coverage | 58% | Legacy test gaps remain; module-by-module plan needed. |
| New code | Blocking findings | 0 | Zero verified new blocking findings. |
| Overall | Open high findings | 24 | 24 pre-existing high findings remain; need triage and owners. |

Numbers here are illustrative only. Real reports must pull verified data matching exact revisions, profiles, and baselines.

## 14. Disclosing Measurement Changes Openly

Whenever analyzers, rule profiles, baselines, or exclusions change, note them clearly so readers know whether trend lines remain continuous.

A change note should include:

- Effective date.
- Old and new tool/plugin/profile versions.
- Specific rules, parameters, exclusions, or baselines modified.
- Reason for change.
- Affected scope.
- Same-commit comparison if available.
- Impact on metrics, findings, and gates.
- Approver and link to PR/config change.

### Example Change Note

```text
Measurement change — 2026-12-13
- Analyzer: version A -> version B
- Rule profile: unchanged
- Source scope: unchanged
- Baseline: unchanged
- Observed: 7 additional findings on the same commit
- Validation: 5 confirmed, 2 false positives
- Reporting: start a new analyzer-version comparison segment
- Owner: code-quality maintainers
```

Versions and numbers above are illustrative. Real change notes must pull from verified reports and triage records.

## 15. Saving Pre- and Post-Remediation Evidence

Each remediation item should carry enough detail for independent verification.

### Before Fixing

- Finding/rule ID and location.
- Commit SHA and analysis ID.
- Severity, confidence, impact, and scope.
- Current metric or observed behavior.
- Reproduction, test, or incident evidence if any.
- Baseline and tool/profile versions.

### After Fixing

- PR/commit implementing the fix.
- Description of root cause and remedy.
- Added or regression tests.
- Fresh report from the exact fix commit.
- Before/after metrics under identical definitions.
- Confirmation whether finding disappeared, changed state, or leaves residual risk.
- Required reviews/approvals and follow-ups.

Do not archive dashboard screenshots alone. Keep links to raw reports, diffs, and test results for detailed verification.

## 16. Combining Multiple Evidence Types Instead of One Number

Verify genuine improvement by pairing diverse evidence sources.

| Evidence | What It Verifies | Limitation |
|---|---|---|
| **Source diff** | How logic, structure, or dependencies changed. | Does not automatically prove right behavior. |
| **Unit/integration tests** | Key behaviors and regressions tested. | Tests may lack strong assertions or cases. |
| **Static analysis report** | Before/after rules and findings on identical scope. | Depends on analyzer/profile and false positives. |
| **Coverage report** | Code/branches executed by tests. | Does not directly measure assertion quality. |
| **Duplication/complexity report** | Structural metric changes. | Sensitive to scope and measurement shifts. |
| **Code review** | Design rationale, readability, and trade-offs. | Subjective; needs context-aware reviewers. |
| **Production/incident data** | Real impact on errors, latency, or stability. | Not all defects surface immediately. |
| **Change/bug history** | Hotspots and recurring defect patterns. | Depends on logging discipline and window length. |

Not every fix requires all evidence types. Match evidence depth to risk and state clearly what remains unverified.

## 17. Pairing Balancing Metrics to Prevent Misplaced Optimization

A single metric is easy to game in isolation. Counterbalancing metrics surface anomalies.

| Target Metric | Counterbalancing Metric/Evidence |
|---|---|
| Coverage rises | Test assertion quality, branch coverage, mutation evidence, or test reviews. |
| Finding count drops | Rule/profile revision, exclusions, suppressions, and confirmed remediation counts. |
| Duplication drops | Source scope, clone reports, module boundaries, and change history. |
| Complexity drops | Module-level complexity, coupling, cohesion, testability, and diff review. |
| Gate pass rate rises | Required checks coverage, error/skip rates, and override logs. |
| Debt estimate drops | Evidence-backed resolved debt items, accepted risks, and scope changes. |
| Time to remediate drops | Reopen/regression rates and severity of closed issues. |

For instance, if finding counts fall 30% while enabled rules drop 20% and exclusions double, quality did not improve 30%. Reports must separate remediation gains from measurement shifts.

## 18. Governing Accepted Risks and Time-Bound Exceptions

Legacy code can contain hazards too risky or costly to fix immediately due to legacy couplings, external contracts, or regression risk. Temporary risk acceptance may be needed.

Accepted risk records must specify:

- Exact finding and scope.
- Impact, likelihood, confidence, and residual risk.
- Rationale for deferring.
- Active compensating controls.
- Technical owner.
- Authorized risk acceptor.
- Approval date, expiration, or review date.
- Conditions triggering early remediation.
- Links to issues, incidents, or decision records.

Never let accepted risks turn permanent. Upon expiry, review context, verify controls, and choose remediation, justified renewal, or revocation.

## 19. Holding Periodic Metric and Decision Reviews

Quality reviews should drive questions and decisions rather than passively reading charts slide by slide.

Reference agenda:

1. Verify reporting period's data validity, baseline, profile, and scope.
2. Inspect new risks and blocking failures.
3. Examine major metric swings and root causes.
4. Cross-check completed remediations against report/test evidence.
5. Audit exclusions, suppressions, accepted risks, and expiring waivers.
6. Identify high-impact or high-interest hotspots and debt items.
7. Assign actions, owners, deadlines, and acceptance criteria.
8. Log decisions and remaining data limits.

### Transparency Audit Questions

- Did any metric improve while source diffs show no matching fix?
- Did any rule, threshold, baseline, or exclusion change this period?
- Were any issues closed without a fresh scan or test run?
- Did any modules or code types vanish from dashboards?
- Are accepted risks overdue or repeatedly renewed?
- Did coverage climb without matching gains in test quality or escaped-bug reduction?
- Were new findings from an analyzer upgrade misattributed as PR regressions?

## 20. Assigning Ownership

Transparency requires clear owners for both code and measurement rules.

| Role | Responsibility |
|---|---|
| **Developer** | Fixes findings, adds tests, justifies suppressions, and supplies evidence. |
| **Reviewer** | Verifies remediation quality, tests, and exception rationale. |
| **Tech lead/module owner** | Confirms scope, prioritizes debt, and accepts trade-offs within authority. |
| **Quality/tooling owner** | Governs analyzers, profiles, thresholds, baselines, and measurement changes. |
| **Security/operations** | Evaluates security/operational risks and compensating controls. |
| **Engineering management** | Ensures proper metric usage, allocates capacity, and resolves priority conflicts. |

Never let one person redefine metrics, self-approve exceptions, and declare success without independent review on high-impact changes.

## 21. End-to-End Example: Greener Dashboard Without Lower Risk

A legacy team sets a quarterly goal to lift coverage from 55% to 75%. Two sprints later, the dashboard reads 73%. Closer inspection reveals:

- Several hard-to-test production packages were added to exclusions.
- New tests mostly invoke methods with minimal outcome assertions.
- Overall coverage was conflated with new-code coverage.
- Several high-severity findings were suppressed indefinitely.
- Quality gates were narrowed to check only selected modules.

Numbers look better yet offer zero proof risk dropped.

### Transparent Remediation Reset

1. Restore and version source scope; where exclusions remain valid, publish their separate impact.
2. Report new-code coverage and overall coverage on separate lines.
3. Add tests asserting business outcomes and risky branches.
4. Audit every suppression, recording rationale, owner, and expiry.
5. Restore required checks on mandatory modules; if tiered, document which checks run on PRs vs. pre-release.
6. Re-run the analyzer on the exact commit with locked configuration.
7. Compare pre/post metrics and reports, isolating remediation gains from scope edits.

Measured coverage may now sit below 73%, yet reports become trustworthy and show exactly where code improved and where risk stays.

## 22. Designing a Transparent Improvement Report Template

A sprint or monthly report can follow this structure:

```markdown
# Legacy Quality Improvement Report — <period>

## 1. Scope and measurement
- Repository/modules:
- Commit range:
- Analyzer/plugin versions:
- Quality profile and gate revision:
- Baseline:
- Source scope and exclusions:

## 2. Actual remediation
- Finding/debt item:
- Root cause:
- PR/commit:
- Tests and verification:
- Before/after report:

## 3. Metrics
- New-code coverage:
- Overall coverage:
- Duplication:
- Complexity:
- Open findings by severity:
- Suppressions and accepted risks:

## 4. Measurement changes
- Rule/profile changes:
- Baseline changes:
- Exclusions/scope changes:
- Toolchain upgrades:
- Impact on comparability:

## 5. Remaining risks and limitations
- Unverified findings:
- Accepted risks and expiry:
- Missing reports or modules:
- Data freshness:

## 6. Next actions
- Action / owner / priority / due date:
- Acceptance criteria:
```

This template helps readers separate genuine fixes from measurement shifts. Never omit the measurement-changes section just because nothing shifted; writing "no changes" confirms period-to-period comparability.

## 23. Common Pitfalls

| Mistake | Consequence | Fix |
|---|---|---|
| Optimizing a single metric in isolation. | Behavior drifts away from quality goals. | Pair counterbalancing metrics and qualitative evidence. |
| Shifting baselines silently. | Historical trends lose meaning. | Version baselines and keep continuous comparison series. |
| Expanding exclusions to cut findings. | Risks vanish from reports. | Review, narrow, and disclose exclusion impact. |
| Treating suppressions as fixes. | Real issues persist hidden. | Separate statuses and track expiries/owners. |
| Equating ticket closure with fixed code. | Progress reports overstate reality. | Require commit, test, and scan confirmation. |
| Reporting new-code metrics only. | Legacy debt and accumulated risk hide. | Report new code and overall code separately. |
| Equating high coverage with good tests. | Tests may lack assertions and skip behavior checks. | Review test quality, branches, and mutation evidence when needed. |
| Lowering complexity by relocating logic. | Complexity merely shifts elsewhere. | Check module totals, coupling, cohesion, and dependency graphs. |
| Lowering thresholds to get green gates. | Assurance silently drops. | Review policy edits and publish impact. |
| Omitting analyzer/profile versions. | Cannot explain finding drift. | Store provenance with every report. |
| Ranking individuals via metrics. | Incentivizes gaming and hiding issues. | Use metrics for system improvement, never sole individual evaluation. |

## 24. Checklist for Keeping Legacy Adoption Transparent

### Definitions and Data

- [ ] Every metric defines formula, unit, scope, baseline, and owner.
- [ ] New-code and overall metrics are reported separately.
- [ ] Analyzer, plugin, profile, and gate versions are recorded.
- [ ] Reports tie to commit SHA, analysis ID, and timestamp.
- [ ] Missing data, stale reports, and scan errors are surfaced explicitly.

### Exceptions and Measurement Shifts

- [ ] Exclusions record rationale, narrow scope, owner, and review date.
- [ ] Suppressions record rationale and never count as remediation.
- [ ] False positive, accepted risk, deferred, and remediated keep separate statuses.
- [ ] Baseline, threshold, rule/profile, and scope changes retain audit trails.
- [ ] Gate overrides carry approvers and expirations.

### Improvement Evidence

- [ ] Remediations link to PR/commit and root cause.
- [ ] Tests or evidence match risk level.
- [ ] Fresh scans ran on the exact revision with complete reports.
- [ ] Pre/post metrics use identical definitions or flag non-comparability.
- [ ] Verified issues did not simply relocate to other modules.
- [ ] Accepted risks record mitigations, owners, and review dates.

### Reporting and Governance

- [ ] Reports present progress, residual risks, and data limits.
- [ ] Metrics drive system/process improvement rather than individual ranking.
- [ ] Exclusions, suppressions, and accepted risks undergo periodic reviews.
- [ ] Owners account for metric definitions and toolchain stability.
- [ ] Next actions list priority, deadline, and acceptance criteria.

Keeping improvement transparent means never letting pretty numbers substitute for evidence. When teams keep definitions and baselines stable, disclose exclusions and suppressions, separate remediation from accepted risk, and verify edits with commits, tests, and fresh reports, metrics reflect genuine progress. An honest dashboard may still show substantial legacy debt—and that visibility is exactly what teams need to prioritize work and raise quality sustainably.
