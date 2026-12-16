# Tracking Confirmed Finding Rate and False Report Rate

Static analysis and continuous inspection produce findings for teams to examine risks, latent bugs, and maintainability issues. However, not every finding is a real problem in the project's context. A rule may accurately match a syntactic pattern while the alert does not apply to the specific data flow; a configuration lacking context may generate many false alarms; or multiple findings may describe the same underlying cause. If a team only counts alerts, they do not know whether the tool is helping uncover issues or merely creating extra triage work.

To evaluate feedback quality, teams should track the **confirmed finding rate** and **false report rate** based on recorded review results. The confirmed finding rate indicates, among verified findings, how many are genuinely accurate and applicable. The false report rate indicates how many verified findings are incorrect or inapplicable. Both rates need a clear denominator, separate tracking for unclassified items, and breakdowns by rule, severity, language, project, and analyzer version.

In the **Continuous Inspection Fundamentals** module, rules, quality profiles, quality gates, and measures such as coverage, duplication, and complexity provide data for improvement. Tracking detection quality helps teams decide which rules are useful, which rules need tuning, where extra context is required, and which exceptions need governance. The goal is not to drive alert counts down at all costs, but to increase the reliability and actionability of each finding.

## 1. Why confirm findings?

A finding is the output of a rule or analyzer on specific source code and configuration. It is a signal to examine, not always a proven conclusion.

Examples:

- A rule detects data seemingly entering an SQL statement without parameterization. Review shows the value was constrained through a safe API that the analyzer did not recognize.
- A rule warns that a resource may not be closed. Review confirms the framework manages the resource lifecycle by contract.
- A rule detects duplicated code blocks. Both blocks genuinely share the same logic and should be unified; this is a true finding.
- A rule detects high complexity. The metric is calculated accurately and the structure is genuinely hard to test; this is a true finding even though it has not caused a bug yet.
- A rule flags generated code. The finding may be syntactically accurate, yet outside the source scope the team wants to evaluate directly; it must be classified according to scope policy.

If the team does not confirm findings, numbers like "1,000 issues detected" do not reveal how many are real problems, how many are noise, and how long developers spend handling them.

### 1.1. Confirming correctness differs from deciding to fix immediately

A finding can be true without needing an immediate fix in the current PR. For instance, a code smell is real but low risk; the team can create a debt item to address later. Conversely, a finding can be a false positive because the rule condition does not apply.

Therefore, separate two questions:

1. **Validation:** is the finding accurate and applicable in this code context?
2. **Resolution:** how does the team decide to fix, accept risk, defer, or apply an exception?

Do not label something "false positive" just because the team decided not to fix it yet. "Won't fix" or "accepted risk" can still be true findings.

## 2. Defining validation statuses

To calculate rates consistently, the team needs a unified set of labels. Tool-specific label names may differ; what matters is unambiguous definitions and usage.

| Validation label | Meaning | Included in verified denominator? |
|---|---|---|
| True positive (TP) / Confirmed | Finding reflects a real issue applicable to the code/context under review | Yes, numerator of confirmed rate |
| False positive (FP) / False alarm | Rule triggered, but the issue does not exist or does not apply in the specific context | Yes, numerator of false report rate |
| Duplicate | Finding duplicates another finding that already recorded the same issue | Handled by deduplication rules; not counted as an independent finding if merged |
| Out of scope / Not applicable | Finding falls outside the agreed measurement scope, e.g., generated/vendor code excluded by policy | Reported separately; not automatically counted as FP |
| Unresolved / Needs investigation | Insufficient evidence to conclude whether true or false | Excluded from verified denominator; must be reported separately |
| Accepted risk / Won't fix | True finding that is accepted or deferred by a responsible decision | TP for accuracy; resolution tracked separately |
| Fixed | True finding that has been fixed and re-verified | A resolution status, not an initial validation label |

### 2.1. Do not conflate false positive with accepted risk

False positive means the alert does not reflect an applicable issue. Accepted risk means the issue is real, but an authorized person accepts the risk in the specific context. Merging these two inflates the false report rate and prevents the team from knowing whether the rule is accurate.

### 2.2. Do not conflate duplicate with false positive

A duplicate is usually a finding repeating the same issue or the same location reported across multiple rules/runs. It can still be a real problem. Deduplicate using a stable identifier before computing rates, or report duplicate record counts separately from unique findings.

### 2.3. Separate validation status and resolution status

A useful data model has two independent fields:

```text
validation_status:
  confirmed | false_positive | unresolved | out_of_scope

resolution_status:
  open | fixed | accepted_risk | won't_fix | deferred
```

For example, an issue has `validation_status=confirmed` and `resolution_status=accepted_risk`. Another issue has `validation_status=false_positive` and its corresponding resolution is suppressed/closed by process. Do not use a single status to represent both dimensions.

## 3. Calculating the confirmed finding rate

In static analysis operations, a practical measure is the proportion of findings confirmed true among findings that have been reviewed and adjudicated.

Let:

- (TP): number of findings confirmed as true and applicable.
- (FP): number of findings confirmed as false alarms.
- (U): number of inconclusive findings.
- (D): number of duplicate records removed from the unique finding set.

The confirmed finding rate is calculated as:

\[
\text{Confirmed Rate} = \frac{TP}{TP+FP}\times 100\%
\]

The denominator includes only unique findings verified as true or false. Inconclusive findings must not be silently treated as true or false.

### 3.1. Example of calculating the confirmed rate

A team reviews 120 unique findings:

- 84 findings are confirmed as real issues.
- 21 findings are confirmed as false alarms.
- 15 findings lack sufficient evidence to conclude.

Then:

\[
\text{Confirmed Rate} = \frac{84}{84+21}\times 100\% = 80\%
\]

The result is 80% among verified findings. Do not calculate (84/120=70\%) and call it the confirmed rate, because the 15 inconclusive findings do not belong in the verified group. You may report the unresolved rate alongside it so readers understand review coverage.

### 3.2. Review/adjudication coverage rate

To know how many findings the 80% represents, also track:

\[
\text{Review Coverage} = \frac{TP+FP}{N_{unique}}\times 100\%
\]

Where (N_{unique}) is the total unique findings in the scope requiring validation. In the example above, review coverage is (105/120=87.5%). The remaining 12.5% are inconclusive.

If a team publishes only the confirmed rate without stating review coverage, they might review a few easiest findings and report a very high rate while most alerts remain unchecked.

## 4. Calculating the false report rate and distinguishing statistical terms

In many development teams, "false report rate" refers to the portion of reviewed findings determined to be false positives. Over the same set of verified findings, this rate is:

\[
\text{False Report Rate} = \frac{FP}{TP+FP}\times 100\%
\]

If all verified findings are completely classified as either TP or FP, then:

\[
\text{False Report Rate} = 100\% - \text{Confirmed Rate}
\]

In the previous example:

\[
\text{False Report Rate} = \frac{21}{84+21}\times 100\% = 20\%
\]

### 4.1. This is not necessarily the classical statistical false positive rate

In classification statistics, false positive rate (FPR) is usually defined as:

\[
\text{FPR} = \frac{FP}{FP+TN}\times 100\%
\]

Where (TN) is true negatives: cases with no problem where the system also reports no finding. With static analysis, teams typically only review findings reported by the tool. They do not have labels for all locations where the tool did not report, so (TN) is usually unknown and classical FPR cannot be calculated from the issue list alone.

Therefore, when reporting from finding triage, use clear names such as **rate of findings confirmed as false reports** or **false discovery proportion on reviewed findings**. If the organization calls this metric "false positive rate", place the formula and denominator right next to it to avoid misunderstanding.

### 4.2. Recall cannot be inferred solely from reported findings

Recall/sensitivity requires knowing both real issues detected by the tool and real issues missed by the tool:

\[
\text{Recall} = \frac{TP}{TP+FN}\times 100\%
\]

Where (FN) is real issues not detected by the tool. To estimate FN, the team needs an independent ground truth set such as a systematic manual audit, known defects, benchmarks, or seeded test cases. Recall cannot be computed simply by reviewing findings already produced by the scanner.

## 5. Choosing consistent units of measurement and denominators

Before building a dashboard, determine whether you are counting findings, issues, clone groups, rule violations, or alert records.

### 5.1. Unique findings or finding records?

A single bug can be reported:

- Across multiple scans of the same commit.
- Across multiple branches or PRs.
- By multiple related rules.
- At multiple locations sharing the same root cause.
- Repeatedly due to scanner re-submissions or integration duplicate records.

If every record is counted as an independent finding, rates may be skewed by run count or how the integration stores issues. Choose a stable unit, such as unique finding in an analysis snapshot or unique issue lifecycle, and keep that definition consistent throughout reporting.

### 5.2. Finding identity

You can combine project key, rule key, component/file, location/symbol, message fingerprint, and source revision to build identity. Do not rely solely on line numbers because lines shift after edits. Tools may provide a stable issue key or fingerprint; prefer the official identifier when available.

### 5.3. Handling duplicate findings

Define deduplication rules upfront:

- The same issue key across multiple scans can represent one issue lifecycle.
- The same rule and same code location within the same analysis can be one finding.
- Two different clone locations may be one duplication group or multiple locations depending on tool definition.
- Two different rules reporting the same root cause should remain linked while avoiding double-counting when measuring independent issues.

If needed, report both raw alerts and unique findings side by side to avoid losing operational information.

## 6. Repeatable finding confirmation process

Rates are only trustworthy when confirmation is consistent. Teams need a triage process with clear criteria and accountable owners.

### 6.1. Intake and normalization

When a finding is generated:

1. Record project, commit SHA, analysis task, and scanner/analyzer version.
2. Store rule key, severity, file/symbol, message, and fingerprint.
3. Determine whether the finding belongs to new code or overall code.
4. Deduplicate according to agreed rules.
5. Route the finding into a triage queue with an owner or responsible team.

### 6.2. Evidence review

The validator must read the rule description, code location, callers/callees, data flow, and execution context. For security findings, examine source/sink, trust boundaries, and exploitability. For code smells, examine maintainability impact. For coverage/duplication/complexity, inspect calculation method and measurement scope.

Do not validate based solely on rule name or severity color. If context is missing, mark unresolved and request additional evidence.

### 6.3. Classification and rationale recording

Each decision must include:

- Validation label.
- Short and specific rationale.
- Evidence in code/config/tests.
- Validator and timestamp.
- Rule/analyzer version and revision inspected.
- Resolution or next step.

Example false positive rationale: "Value is passed into the query via a prepared statement in the repository method; the rule cannot trace through the internal wrapper API." A rationale like "no need to fix" is insufficient to conclude false positive.

### 6.4. Adjudication on disagreement

If the developer and reviewer disagree, escalate the finding to a maintainer or rule owner. For security or high-risk findings, involve a specialist reviewer. Do not automatically treat a finding as FP just because the PR author disagrees.

### 6.5. Status update after fixing

When a finding is fixed, rerun the scanner on the new commit and verify the issue disappears or transitions according to tool behavior. Do not close an issue solely because a developer claims it is fixed; nor use a finding disappearing after an exclusion as proof the code was fixed.

## 7. Stratifying rates by rule and context

An aggregate rate for an entire project can mask both very accurate rules and noisy rules. Analyze along the following dimensions:

| Analysis dimension | Question to answer |
|---|---|
| Rule key | Which rules have low or high confirmed rates? |
| Severity | Are high-severity findings confirmed frequently? |
| Language/framework | Does the rule behave differently across languages/versions? |
| Project/module | Which project context produces many false alarms? |
| Analyzer version | After upgrading, how do finding rates and distributions change? |
| Quality profile | Which parameters/profiles produce different results? |
| New code/legacy code | Do rates differ between new code and legacy code? |
| Source category | Do generated, test, production, or adapter code differ? |
| Time period | Do rates improve after rule tuning? |

### 7.1. Do not merge non-equivalent groups

A security rule may require a different false positive tolerance threshold than a style rule. Merging them into a single overall rate can make results look better due to high volumes of code smells while hiding false alarms in security rules. Reports should include both an overview and breakdowns by risk group.

### 7.2. Compare within the same version and same scope

When evaluating before/after, explicitly record analyzer version, rule parameters, profile, exclusions, and project scope. If these factors change, document them and avoid concluding that rate changes came solely from rule improvements.

### 7.3. Track the age of unclassified findings

A high or long-standing unresolved rate undermines metric trustworthiness. Track the count and age of unresolved findings, and set triage SLAs by severity/risk.

## 8. Calculation example from a review batch

Suppose a project has 200 raw alerts in a period. After deduplication, 180 unique findings remain. The team reviews 150 findings and classifies them:

| Review outcome | Count |
|---|---:|
| Confirmed true positive | 105 |
| False positive | 30 |
| Unresolved | 15 |
| Not yet reviewed | 30 |
| Total unique findings | 180 |

Confirmed finding rate among adjudicated items:

\[
\frac{105}{105+30}\times 100\% \approx 77.8\%
\]

False report rate among adjudicated items:

\[
\frac{30}{105+30}\times 100\% \approx 22.2\%
\]

Review coverage:

\[
\frac{105+30}{180}\times 100\% = 75\%
\]

Unresolved share:

\[
\frac{15}{180}\times 100\% \approx 8.3\%
\]

An accurate conclusion is: among 135 verified findings, 77.8% were confirmed and 22.2% were determined to be false reports; 75% of total unique findings were adjudicated, while 8.3% remain unresolved and 16.7% have not yet been reviewed. Do not state "the scanner has 77.8% accuracy across all 180 findings" because 45 findings remain inconclusive.

## 9. Sampling when all findings cannot be reviewed

For large repositories, reviewing every finding can be time-consuming. Teams can sample, but the sampling method determines whether results are representative.

### 9.1. Random sampling

Selecting findings randomly from a defined set reduces bias toward classifying easy alerts. Record the method, sample size, timeframe, and scope.

### 9.2. Stratified sampling

Group findings by rule, severity, language, or project, then sample within each group. This ensures rare rules or high severities still get checked.

If sampling proportions differ across strata, do not take a simple unweighted average of stratum rates to represent the whole. You can compute a weighted rate by the number of findings in each stratum:

\[
\hat{p} = \sum_{h=1}^{H} W_h\hat{p}_h
\]

Where (W_h) is the weight of stratum (h) in the total population and \hat{p}_h is the confirmed rate of that stratum's sample. Record the sampling method and weights.

### 9.3. Avoid reviewing only critical or obvious findings

If only critical findings are reviewed, results only represent the critical group. If only findings already fixed by developers are selected, the sample may skew toward easy-to-confirm issues. Clearly state the population the metric represents.

### 9.4. Sample size and uncertainty

Rates from 10 findings fluctuate much more than rates from hundreds of findings. When publishing rates for rules with few findings, show raw counts such as `4/5` rather than only writing `80%`. For critical decisions, compute binomial confidence intervals (e.g., Wilson interval) and avoid comparing small-sample rates as if they were exact.

## 10. Dashboard and report design

Dashboards should help readers see rates, denominators, review coverage, and trends. A basic table:

| Rule | TP | FP | Unresolved | Reviewed | Confirmed rate | False report rate |
|---|---:|---:|---:|---:|---:|---:|
| RULE-A | 42 | 8 | 3 | 50 | 84.0% | 16.0% |
| RULE-B | 18 | 12 | 5 | 30 | 60.0% | 40.0% |
| RULE-C | 9 | 1 | 0 | 10 | 90.0% | 10.0% |

The numbers above are examples only. For RULE-C, the sample has only 10 findings, so you should not conclude it is better than RULE-A solely based on 90%. Examine timeframe, scope, severity, and representativeness.

### 10.1. Fields to display

- Raw and unique finding counts after deduplication.
- Counts of TP, FP, unresolved, out-of-scope, and duplicates.
- Confirmed rate and false report rate with formulas.
- Review coverage and age of unresolved items.
- Breakdown by rule/severity/project/version.
- Time window and commit/analysis scope.
- Notes on profile, baseline, or analyzer version changes.

### 10.2. Displaying trends over time

Track weekly/monthly or per release. Use sufficiently large time windows to avoid fluctuations from low finding counts. Annotate analyzer upgrades, profile changes, or rule rollouts to explain jumps in charts.

### 10.3. Do not show only an aggregate score

A single score can hide rules with high false alarms. Provide drill-down from the overview down to rules, findings, and adjudication rationales so owners can act.

## 11. Using results to improve rules and quality profiles

A high false report rate is a signal to investigate, not automatically a reason to disable a rule. Several causes are possible:

- Rule is too broad or parameters are inappropriate.
- Analyzer does not understand internal frameworks/APIs.
- Incomplete source/binary/report or symbol resolution.
- Generated code or vendor code is not classified properly.
- Rule is accurate, but message/context is insufficient for developers to understand.
- Reviewers lack consistent confirmation criteria.
- Duplicate findings or bad mappings skew numbers.

### 11.1. Selecting actions by root cause

| Root cause | Appropriate action |
|---|---|
| Overly broad parameters | Tune parameters and test on representative projects |
| Missing framework context | Add model/configuration or update analyzer if supported |
| Generated code mixed into scope | Fix source classification or add narrow, owned exclusions |
| Confusing message | Improve guidance, examples, and triage playbook |
| Duplicate findings | Fix deduplication/integration identity |
| Inconsistent review criteria | Standardize taxonomy and train reviewers |
| Analyzer regression | Pin/rollback version or report to vendor, preserving evidence |

### 11.2. Do not disable a rule solely due to high false report rate on a small sample

If a rule has only 4 findings and 2 are FP, the false report rate is 50%, yet the sample is too small for broad conclusions. Consider severity, project type, sample representativeness, and potential to tune the rule.

### 11.3. Rules with false positives can still be valuable

A security rule may have some false positives while still catching critical issues the team cannot afford to miss. Decisions to keep or disable rules must balance detection value, triage cost, and risk of missed defects. Do not optimize the confirmed rate by removing every difficult rule.

## 12. Confirmed rate does not measure missed issues

An analyzer can have a high confirmed rate while detecting only a small fraction of real issues. For example, a scanner reports only 10 findings and all 10 are true; the confirmed rate is 100%, yet it may miss many other bugs.

To assess detection capability (recall), an independent ground truth source is required:

- Manual audit of a code sample independent of scanner findings.
- Benchmarks with known bug labels.
- Intentional test cases simulating bug patterns.
- Deep reviews following incidents or confirmed defects.
- Cross-checking with independent tools/methods.

Only then can TP and FN be estimated within the evaluated set. Explicitly document the ground truth, scope, and limitations of the method.

### 12.1. Combining precision and recall

When sufficient data exists, precision/confirmed rate and recall complement each other:

- High precision: reported findings are usually true.
- High recall: most issues in the ground truth set are detected.
- High precision, low recall: few false alarms, but many issues may be missed.
- High recall, low precision: many issues detected, but generates many alerts needing filtering.

No single metric can represent overall analyzer quality.

## 13. Data governance and metric integrity

Metrics are only trustworthy when traceable to sources and protected from arbitrary edits.

### 13.1. Store minimal metadata

Each finding or adjudication should link to:

- Project/repository and module.
- Commit SHA, branch/PR, and analysis task ID.
- Rule key, severity, analyzer version, and profile.
- Finding fingerprint or issue key.
- File/symbol/location at analysis time.
- Validation label, resolution label, and reason.
- Reviewer/owner, timestamp, and label change history.

Do not store secrets or unnecessary sensitive data in records. If source context contains sensitive info, store only controlled references and follow access policies.

### 13.2. Preserve label change history

If a finding is initially marked FP and later verified as TP, preserve both the history and the reason for change. Do not overwrite old labels without an audit trail; this explains why previous period rates were revised.

### 13.3. Freeze metric definitions

Document formulas, units, deduplication rules, handling of unresolved items, and population scope. If definitions change, version the metric or mark the change point on dashboards. Do not stitch together two series with different definitions into one continuous trend.

## 14. Avoiding bias and perverse optimization

When the confirmed rate becomes a KPI, teams may inadvertently create undesirable behaviors:

- Reviewers mark findings TP without investigating to boost the rate.
- Developers suppress findings to reduce FP counts.
- Rule owners disable low-rate rules instead of improving them.
- Teams review only easy findings, leaving difficult ones unresolved.
- Sampling only from clean projects and skipping projects with many false alarms.
- Merging accepted risk into false positives to make numbers look better.

To reduce bias:

- Define the taxonomy and guide with examples.
- Require a second reviewer or adjudication for high-risk/disputed findings.
- Take representative samples and publish review coverage.
- Track unresolved items and backlog age.
- Separate validation from resolution.
- Do not reward/punish individuals solely based on rates.
- Periodically audit a sample of findings and triage decisions.
- Compare across rules/projects/versions with equivalent contexts.

## 15. Iterative improvement cycle

A detection quality management cycle can follow these steps:

1. Collect findings from scanners and normalize identities.
2. Deduplicate according to agreed rules.
3. Select the population or a representative review sample.
4. Confirm TP, FP, unresolved, and out-of-scope with evidence.
5. Compute confirmed rate, false report rate, and review coverage.
6. Analyze by rule, severity, project, language, and analyzer version.
7. Identify causes of false alarms or low-utility findings.
8. Tune rules/profiles/integrations or review guidelines.
9. Test changes on representative projects and compare before/after.
10. Roll out in a controlled manner, tracking rates and detection impact.

### 15.1. Setting improvement goals

Goals should be specific and balanced, for example:

- Reduce the false report rate of a rule in a project family without reducing detection of known bug patterns.
- Increase review coverage and reduce unresolved age.
- Reduce duplicate records in integrations.
- Shorten triage time while maintaining adjudication quality.
- Reduce false alarms in generated code through proper source classification.

Do not set a goal that "every rule must have a 100% confirmed rate" if that causes teams to disable valuable rules or suppress uncertainty.

### 15.2. Re-measure after changes

After adjusting rules/profiles, use the same population or an equivalent sample, record analyzer/profile versions, and compare:

- Confirmed rate and false report rate.
- Review coverage and unresolved share.
- Finding counts by severity.
- Triage time.
- Real issues detected in audits/benchmarks.
- Impact on CI duration and developer feedback.

If only the false report rate drops while audits reveal more false negatives, the change may have made rules too strict or turned off too many alerts.

## 16. Example: improving a rule with many false alarms

A rule flags logging sensitive data in a Java service. Over one month, the rule generates 80 unique findings; the team reviews 60 findings:

| Outcome | Count |
|---|---:|
| Confirmed | 36 |
| False positive | 18 |
| Unresolved | 6 |
| Not yet reviewed | 20 |

The confirmed rate on the verified set is (36/(36+18)=66.7\%). The false report rate is 33.3%. Review coverage is (54/80=67.5%).

The team inspects the 18 false positives and finds most originate from an internal logging wrapper that already redacts data before writing. The analyzer does not recognize that wrapper.

The team takes action:

1. Security owner verifies the wrapper genuinely redacts along all paths.
2. Write tests for the wrapper and inspect log configuration.
3. Add model/configuration for the analyzer if supported; otherwise, create a narrow exclusion for the verified method.
4. Keep the rule enabled for other sinks and do not exclude the entire logging package.
5. Rerun on a pilot project and review a new sample.
6. Audit a sample of code without findings to check for missed detections.

After rollout, the team monitors both the false report rate and known risk patterns. The goal is to reduce noise while retaining the ability to detect sensitive data being logged.

## 17. Checklist for tracking confirmed and false report rates

- [ ] Clearly defined true positive, false positive, unresolved, duplicate, and out-of-scope.
- [ ] Validation status is separated from resolution status.
- [ ] Counting unit is clearly described as unique finding or issue lifecycle.
- [ ] Deduplication rules are applied before calculating rates.
- [ ] Confirmed rate has a published formula and denominator.
- [ ] False report rate has a published formula and denominator.
- [ ] FP/(TP+FP) is not called classical FPR if TN is unavailable.
- [ ] Review coverage and unresolved share are reported alongside rates.
- [ ] Findings are validated using code context, rule descriptions, and evidence.
- [ ] Adjudication mechanism exists when reviewers disagree.
- [ ] Data is linked to commit SHA, task ID, rule, and analyzer version.
- [ ] Dashboard breaks down by rule, severity, project, and language.
- [ ] Review sample is representative; sample size and selection method are recorded.
- [ ] Small-sample rates are presented alongside raw counts and uncertainty.
- [ ] Accepted risk is not counted as false positive.
- [ ] Profile/analyzer/exclusion changes are annotated on time series.
- [ ] Independent audits exist if estimating false negatives/recall.
- [ ] Rates are not used as individual KPIs or incentives to suppress findings.
- [ ] Rules are tuned and tested prior to wide rollout.
- [ ] Improvement results are verified for both accuracy and detection capability.

## 18. Key terms to remember

| Term | Meaning |
|---|---|
| Finding | Alert/detection generated by a rule or analyzer |
| True positive (TP) | Finding confirmed to be true and applicable |
| False positive (FP) | Finding confirmed to be a false alarm or inapplicable |
| True negative (TN) | Case with no problem and the tool does not report |
| False negative (FN) | Real issue not detected by the tool |
| Confirmed rate | TP/(TP+FP), proportion of true findings among verified items |
| False report rate | FP/(TP+FP), proportion of findings confirmed as false reports among verified items |
| Classical false positive rate | FP/(FP+TN), rate of false positives among true negative cases |
| Precision | Proportion of positive predictions confirmed true; typically corresponds to TP/(TP+FP) |
| Recall | TP/(TP+FN), proportion of real issues detected in the ground truth set |
| Review coverage | Proportion of unique findings adjudicated out of the total population |
| Adjudication | Process of reviewing and assigning an evidence-backed validation label |
| Ground truth | Independent reference dataset/labels used to evaluate detection |
| Deduplication | Process of merging or removing duplicate finding records |
| Unresolved | Finding lacking sufficient evidence to conclude true or false |

Tracking confirmed finding rates and false report rates helps teams evaluate feedback quality instead of just counting alerts. Define the finding unit, standardize TP/FP/unresolved, separate finding correctness from decisions to fix or accept risk, and publish formulas alongside denominators and review coverage. Break down by rule, severity, project, and analyzer version to pinpoint causes; use representative sampling and independent audits if assessing missed detections. When refining quality profiles, the goal is to reduce false alarms while preserving detection of real issues, making continuous inspection more reliable and useful to developers.
