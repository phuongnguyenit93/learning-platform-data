# Tracking Trends Alongside Causes of Change to Avoid Metric Gaming

In the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module, we study static analysis of Java source code and bytecode, from control flow, data flow, and abstract interpretation to detecting bugs and security risks. When bringing a scanner into a long-lived Java project, development teams typically face hundreds or thousands of old findings, multiple modules, multiple JDK versions, and rule/model changes over time.

In that context, **a single number at one point in time is insufficient to assess quality**. Warning counts can drop because bugs were fixed, yet also drop because a module left scope, rules were turned off, suppressions grew, or the scanner failed to complete. Conversely, finding counts can rise even as code just got safer, because a newer scanner version uncovered bugs that had existed for years.

This lesson belongs to the **Legacy Project Adoption** chapter, titled **"Tracking Trends Alongside Causes of Change to Avoid Metric Gaming"**. The goal is building long-term tracking able to explain **what changed, where it changed, why it changed, and how trustworthy the conclusion is**.

We will separate new findings caused by code edits from old findings newly uncovered by tools; standardize identities to track the same issue across refactors; track scope, rule coverage, and completeness; measure debt age, resolution rates, and risk; and design dashboards/CI gates that never incentivize beautifying numbers by hiding alerts.

**Core principle:** every trend must include metric definitions, measurement scope, analysis status, and causes of change. A downward-sloping chart is meaningful only when you prove the measured workload stayed comparable.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why trend tracking requires time-series data and per-scan metadata.
2. Distinguish **findings introduced by code changes**, **newly detected old findings**, **resolved findings**, **suppressed findings**, and **reopened findings**.
3. Design a baseline for a legacy Java project and maintain it across commits, branches, releases, and scanner versions.
4. Build finding identities more stable than line numbers to recognize the same root cause across refactors.
5. Select suitable denominators—such as method counts, KLOC, modules, or code churn—and understand each ratio's limitations.
6. Track total findings, new findings, resolved findings, backlog age, severity, confidence, and verification status.
7. Analyze the impact of tool versions, rule profiles, source/sink models, JDKs, dependencies, scope, and suppressions on trends.
8. Separate **introduced**, **newly detected**, **reopened**, **duplicate**, **resolved**, and **accepted risk**.
9. Design dashboards by cohort and category to reveal real trends rather than misleading totals.
10. Use same-revision comparisons or side-by-side old/new version runs to attribute causes of change.
11. Establish quality gates for new code while managing legacy technical debt transparently.
12. Build workflows for auditing, ownership, expiry, and reproducible reporting.

## 2. Why Track Trends Instead of Just Counting Warnings?

A single scan shows state at one moment. It cannot by itself explain whether the project is improving or degrading.

For example:

~~~text
Week 1: 420 open findings
Week 2: 390 open findings
Week 3: 350 open findings
Week 4: 310 open findings
~~~

At first glance, findings dropped by 110. Yet during those four weeks, one or more things could have happened:

- The team fixed real bugs.
- An old module was removed from the scan target.
- A rule group was disabled.
- The baseline was updated to ignore old findings.
- The tool failed to resolve part of the classpath.
- The scanner timed out before finishing.
- Report filters changed to show only high-severity findings.
- Findings were suppressed in bulk without code fixes.

Without saving metadata, you cannot tell which cause produced the downward line.

### 2.1. Warning Counts Are a Function of Many Variables

A conceptual model:

~~~text
Observed findings =
  code and bytecode state
  + analyzed scope
  + enabled rules and rule versions
  + analysis models and dependencies
  + scanner behavior
  + suppression and baseline policy
  + result normalization/deduplication
~~~

This is not arithmetic addition. It reminds us output depends on multiple factors. When one factor shifts, direct comparisons of total warnings may no longer be valid.

### 2.2. A Good Trend Answers Three Questions

1. **How much did results change?** For example, open findings dropped by 30.
2. **Did scope and measurement stay constant?** Same modules, rules, toolchain, and `complete` status?
3. **What caused the change?** Code fixes, new code, new rules, new models, suppressions, or scope drift?

Without the second or third answer, call it only an **observed change**, not proof that code quality improved.

## 3. Building a Meaningful Baseline for Legacy Projects

A legacy project often has a large backlog of findings. Blocking all builds on day one may prevent the team from deploying the scanner at all. Baselines record the initial state so the team can manage old debt while preventing new issues.

A **baseline** is an identified snapshot of findings within a defined scope, at a specific revision and analysis configuration.

### 3.1. What Must a Baseline Store?

~~~text
Baseline ID:
  project/repository:
  source revision:
  scanner and plugin version:
  rule profile/version:
  custom source/sink/library models:
  JDK and Java source level:
  dependency/classpath snapshot:
  modules and source sets:
  generated-code policy:
  suppressions and exclusions:
  scan completion status:
  normalized finding identities:
  creation timestamp:
  owner/reviewer:
~~~

A baseline is not merely a file of line numbers. It needs enough metadata to determine **which finding matches which finding** and whether the scan met validity requirements.

### 3.2. Build Baselines Only from Completed Scans

Never create baselines from results where:

- The scanner timed out or was killed.
- A production module was skipped.
- Mandatory rules did not run.
- Classpath was missing or build artifacts mismatched the revision.
- Reports contained only the first page due to display limits.
- Part of a source set was excluded outside policy.

If a baseline omits findings due to an incomplete scan, future scans can produce bogus "new findings" or skew trends.

### 3.3. A Baseline Is a Comparison Milestone, Not a Permanent Exemption List

An old finding can grow more severe as code changes; a new rule can expose a previously undetected data path. Baselines do not prove old findings are safe and must not erase fix accountability.

Retained findings should have owners, statuses, temporary acceptance rationales, and review deadlines.

## 4. Distinguishing Finding Change Types

When comparing a baseline and a new scan, do not split merely into "in both" and "only in new scan." You need a finding-lifecycle taxonomy.

| Change Status | Meaning | Is It a New Code Bug? |
|---|---|---|
| **Introduced** | New violation created by business code/config edits within defined scope | Possibly, needs evidence |
| **Newly detected** | Pre-existing finding uncovered by new tool/rule/model | Not necessarily |
| **Resolved** | Violation fixed and no longer reproduced in a valid scan | No |
| **Reopened** | Previously resolved finding reappeared | Possibly from regression or mapping |
| **Persisting** | Same finding remains present | Not new |
| **Suppressed** | Finding hidden from display/gates per exception policy | Not resolved |
| **Accepted risk** | Violation accepted with expiry and owner | Still a violation |
| **Duplicate/merged** | Finding merged into an existing root cause | Not an independent new bug |
| **Out of scope** | No longer inside defined scope | Does not prove fixed |

### 4.1. Introduced Differs from Newly Detected

Suppose a SQL injection existed since last year in `LegacyRepository.search`. A new scanner version adds framework models and detects the path from HTTP request to JDBC sink for the first time.

This is **newly detected**, not a bug newly created by today's commit.

Conversely, if a new PR concatenates a request parameter directly into a SQL query in a new method, and the same scanner/config previously scanned the baseline completely, the finding may be **introduced**.

Both cases require handling, yet trend reports must separate them to accurately attribute accountability and code-fix effectiveness.

### 4.2. Resolved Differs from Suppressed

- **Resolved:** code changed and the violation no longer exists under the same rule/scope.
- **Suppressed:** the tool may still detect the finding, yet policy suppresses display or blocking.
- **Accepted risk:** the organization decides to temporarily accept a real violation.
- **False positive confirmed:** the rule/model is verified wrong for that case.

Never count suppressions or accepted risks as "bugs fixed." Merging them into resolved rewards hiding warnings.

### 4.3. Reopened Needs Investigation

A finding can reappear due to:

- Real code regression.
- Refactor shifting fingerprints.
- Wrong baseline mapping.
- Updated rules/models.
- Changed dependency or source/sink contracts.
- Previous scan being incomplete.

Only after checking code and metadata can reopened be classified as regression versus analysis change.

## 5. Identifying Findings Over Time

An issue can shift lines when adding imports, formatting, extracting methods, or renaming variables. Using `file:line` alone as an ID can treat the same finding as vanished and newly introduced after refactoring.

### 5.1. Components That Can Form a Fingerprint

A conceptual fingerprint can combine:

- Rule ID and rule family.
- Relative repository/module/path.
- Normalized symbol or method signature.
- AST node/operation kind causing the finding.
- Primary sink/expression or normalized AST location.
- Source/sink endpoints and path signature for taint findings.
- Root cause or involved object/field if provided by the tool.
- Portion of normalized code context.

Not every tool exposes enough data for all of these. Pick stably extractable components and version the algorithm.

### 5.2. Why Line Numbers Are Insufficient?

~~~java
final class LegacyService {
    String find(String id) {
        String query = "SELECT * FROM users WHERE id = '" + id + "'";
        return repository.execute(query);
    }
}
~~~

After adding imports, comments, or helper methods, `repository.execute(query)` shifts lines. If the ID is only `LegacyService.java:3`, the same issue splits into two different findings.

### 5.3. Why Overly Broad Fingerprints Are Also Dangerous?

If a fingerprint is only `ruleId + file`, two independent SQL injections in the same file collide. If a fingerprint hashes entire source text, a minor edit changes the ID despite an unchanged root cause.

Balance:

- **Stable enough:** preserves identity across non-impacting edits.
- **Specific enough:** does not collapse independent issues.
- **Auditable:** explainable why two findings matched.
- **Versioned:** versioned algorithm to handle migrations.

### 5.4. Multi-Level Matching

A system can use:

1. Exact fingerprint match.
2. Stable symbol + rule + normalized operation match.
3. Source/sink/path similarity for data-flow findings.
4. Manual mapping/adjudication for major refactors.
5. Unmatched when evidence is insufficient.

Do not force every unmatched item into `introduced`. Record **unclassified** or **needs review** until reliable mapping exists.

## 6. Choosing Denominators for Rate Tracking

Total findings are absolute numbers. To compare growing projects, you can normalize with a denominator, yet denominators must be understood properly.

| Denominator | Example Metric | Limitation |
|---|---|---|
| **KLOC** | Findings / 1,000 LOC | LOC shifts with formatting/generated code |
| **Method count** | Findings / 1,000 methods | Method sizes/complexities vary |
| **Class count** | Findings / 1,000 classes | Classes vary widely in size |
| **Module count** | Findings / module | Modules differ in scope and role |
| **Changed LOC** | Introduced findings / changed KLOC | Small diffs can affect cross-module flows |
| **Call sites / sinks** | Taint findings / sink sites | Requires defining targets and coverage |
| **Build/release** | New findings / release | Release cadences vary |

### 6.1. No Denominator Is Perfect

KLOC can drop when formatters join lines, generated code gets excluded, or code moves into libraries. Method counts can rise from extract-method refactors while risk stays unchanged.

Therefore, report **both absolute numbers and one or more rates**. Never swap primary metrics simply because a new denominator makes charts look nicer.

### 6.2. KLOC Rate Example

Suppose:

~~~text
Release 1:
  300 open findings
  100 KLOC
  3.0 findings/KLOC

Release 2:
  270 open findings
  120 KLOC
  2.25 findings/KLOC
~~~

Absolute count fell by 30 and density also fell. This is a stronger signal than a single metric, yet still verify scope/rules/completeness stayed constant.

### 6.3. Rates Can Look Better While Risk Rises

~~~text
Release 1:
  100 critical findings / 100 KLOC = 1.0 per KLOC

Release 2:
  110 critical findings / 200 KLOC = 0.55 per KLOC
~~~

Density halved, yet critical findings rose from 100 to 110. Never conclude critical risk fell. Always inspect **absolute counts, rates, and risk classes** together.

## 7. Tracking Multiple Metrics Instead of One Vanity Metric

A legacy dashboard should include these groups:

| Group | Suggested Metrics | Question |
|---|---|---|
| **Inventory** | Open findings by category/severity | How much current debt exists? |
| **Flow** | Introduced, resolved, reopened, newly detected | What is inflow vs. outflow? |
| **Age** | Median/p90 age, overdue count | How long has debt lingered? |
| **Risk** | Critical/high exposure, reachable sinks | Which risks come first? |
| **Quality** | TP/FP/unknown, confirmation rate | How trustworthy are findings? |
| **Coverage** | Expected vs. analyzed modules/files/rules | Was enough scanned? |
| **Operations** | Duration, memory, timeouts, completion | Is the pipeline stable? |
| **Governance** | Suppressions, waivers, expiry, ownerless | Is debt governed? |

You do not need every metric on one chart. Each panel should answer one clear question with an accompanying definition.

## 8. Finding Inflow, Outflow, and Inventory

A simple inventory model:

~~~text
Open_end =
  Open_start
  + Introduced
  + Newly_detected
  + Reopened
  - Resolved
  - Merged_duplicates
  - Validated_false_positives
  - Other_explicit_removals
~~~

This is a **reconciliation** model; each term must be defined so items are not double-subtracted. Suppressions/accepted risks should not automatically subtract from open inventory if the organization still treats them as unfixed issues.

### 8.1. Reconciliation Example

Suppose week start has 320 open findings:

- 18 findings confirmed introduced by new code.
- 4 old findings newly detected due to updated models.
- 12 findings fixed and verified resolved.

Week end:

~~~text
Open_end = 320 + 18 + 4 - 12
         = 330
~~~

Open count rose by 10. Yet only **18 findings were introduced by new code**; 4 were newly surfaced old debt. Reporting only "up by 10" discards causal context.

### 8.2. Separating Newly Detected by Change Source

A newly appearing finding in a report can come from:

- New code.
- New rules or changed rule logic.
- New scanner versions.
- New source/sink models.
- Changed dependency/annotation models.
- Newly added scope.
- Baseline/fingerprint migrations.

Keep a separate **discovery cause** or **change attribution** field rather than assuming every non-matching finding is introduced.

## 9. Tracking Cohorts and Backlog Age

A **cohort** is a group of findings created/entered into inventory in the same period or from the same cause. Tracking cohorts shows whether new debt is cleared quickly or piling up.

Example:

| Cohort | Initial Findings | Resolved After 30 Days | Still Open |
|---|---:|---:|---:|
| Release A | 40 | 30 | 10 |
| Release B | 55 | 25 | 30 |
| Release C | 35 | 5 | 30 |

Illustrative numbers. Cohort C is newer, so its resolution rate cannot yet be directly compared to A across unequal observation times. Use a **same-age window**, such as status 30 days after detection.

### 9.1. Finding Age

Metrics:

~~~text
Finding age = current date - first confirmed detection date

Median age = median(age of open findings)
P90 age    = 90th percentile of open finding age
Overdue    = count(open findings older than policy threshold)
~~~

Use the first confirmed detection date; never reset age on scanner or fingerprint changes when the root cause is unchanged.

### 9.2. Age by Severity/Category

A 2-day-old critical finding and a 180-day-old low finding mean very different things. Track:

- Median/p90 age by severity.
- Critical/high findings past SLA.
- Finding age by module/owner.
- Percentage of ownerless findings.
- Percentage of overdue accepted risks.

### 9.3. Do Not Rely on Mean Age Alone

A few ancient findings pull the mean up; a burst of new findings pulls the mean down while old debt sits untouched. Median, p90, and age buckets are usually clearer.

Example buckets:

~~~text
0-7 days
8-30 days
31-90 days
91-180 days
over 180 days
~~~

Thresholds should match team policy, not a generic standard.

## 10. Measuring Resolution Velocity and New-Debt Prevention

Flow metrics:

- **Introduced rate:** new findings from code changes per PR/release or per changed KLOC.
- **Resolution rate:** findings verified resolved in period / opening inventory or corresponding cohort.
- **Reopen rate:** reopened findings / previously resolved findings.
- **Aging rate:** share of open findings exceeding age thresholds.
- **Net flow:** introduced + newly detected + reopened minus resolved and defined adjustments.
- **New-code compliance:** findings in new/changed code per policy.

Define denominators and units before comparing across teams/modules.

### 10.1. Resolution Rate Must Never Reward Suppressions

If 50 findings are suppressed and 0 fixed, **the code-fix resolution rate remains 0**. Report suppression rates and accepted-risk counts separately.

### 10.2. Introduced Rate per PR

~~~text
Introduced findings per PR =
  count(confirmed introduced findings) / number of analyzed PRs
~~~

This metric is intuitive yet PR sizes vary. Supplement with introduced findings per changed KLOC or per changed method. Never rely on one denominator alone, since a tiny diff can modify a shared method affecting many callers.

### 10.3. Using Cohorts to Measure New-Debt Cleanup

Suppose 50 findings are confirmed in January. Measure how many are fixed after 7, 30, and 90 days. Compare same-age cohorts to see whether process performance improves over time.

## 11. Severity, Confidence, and Risk Trends

Rule severity and real risk are not identical. The same SQL injection finding carries different exposure if the sink runs only in a test harness versus a public endpoint.

A risk model may examine:

~~~text
Risk assessment considers:
  impact
  reachability/exposure
  exploitability
  data sensitivity
  confidence/evidence
  affected asset
~~~

Do not add these factors with arbitrary weights lacking clear policy.

### 11.1. Track Critical/High Separately

Dashboards need dedicated panels for:

- Open critical/high.
- Introduced critical/high.
- Resolved critical/high.
- Reopened critical/high.
- Overdue critical/high.
- Critical/high with unknown or incomplete evidence.

Even if overall totals drop, rising criticals still demand attention.

### 11.2. Confidence Does Not Replace Severity

Low-confidence findings may need further investigation, yet potential impact remains high. Do not lower severity just because the scanner could not prove the full path; track confidence/uncertainty separately.

### 11.3. Risk-Weighted Inventory

You can track inventory by organization-approved severity buckets or risk bands. When using weighted scores, store weights and policy versions. If weights shift, never compare before/after totals directly without recomputing history or marking a break in series.

## 12. Tracking False Positives and Finding Quality

When legacy projects adopt scanners, teams may hit many false positives. Track both counts and **causes**.

FP cause taxonomy:

- Infeasible path condition.
- Unrecognized guard/contract.
- Wrong or missing library model.
- Overly broad alias/context merging.
- Overly coarse sanitizer model.
- Unmodeled exception/ownership semantics.
- Duplicate finding or wrong location.
- Code actually out of policy scope while rule still runs.

### 12.1. FP Rates Need Proper Denominators

~~~text
Confirmed FP rate among reviewed findings =
  confirmed false positives / findings with final disposition
~~~

Never treat all unreviewed findings as FPs. Nor omit unknowns from reports without stating their share.

### 12.2. Track Causes to Fix at the Root

If many FPs stem from missing models on one API, adding a verified model can cut noise repo-wide. Suppressing individual findings reduces alerts while leaving the cause intact so new call sites keep generating FPs.

### 12.3. Confirmed FP Differs from "Do Not Want to Fix"

A true finding that is costly to fix or lacks an owner is not a false positive. Classify it as **accepted risk/deferred remediation** rather than relabeling to boost precision.

## 13. Tracking False Negatives and Observation Limits

No finding dashboard automatically shows bugs the scanner missed. Tracking FNs requires ground truth or independent checks:

- Positive regression fixtures.
- Confirmed bugs/incidents.
- Relevant security reviews and penetration tests.
- Code reviews catching issues missed by scanners.
- Labeled benchmark corpora.
- Mutation tests introducing controlled bug variants.

### 13.1. Do Not Infer Recall from Warning Counts

Fewer findings can mean fewer bugs, yet also weaker rule detection. Without periodic positive controls/benchmarks, you cannot tell if recall dropped.

### 13.2. Per-Category Regression Controls

Maintain fixtures for:

- Direct and interprocedural null dereference.
- SQL injection via concatenation.
- `PreparedStatement` negatives.
- Resource leaks on exceptional paths.
- Bounds and overflows.
- Taint across helpers, fields, collections, and aliases.
- Reflection/framework paths within tool support.

Run them whenever upgrading scanners, rules, JDKs, dependency models, or build configs.

### 13.3. Positive Controls Belong in Trends

Track positive controls passing/total per version. If an upgrade causes a group of positive fixtures to vanish, investigate before treating falling production findings as improvement.

## 14. Scope Drift: Changing Scope Breaks Comparisons

Scope drift occurs when two scans analyze different scopes.

Examples:

- Module `worker` dropped from includes.
- Test source set excluded.
- Generated classes omitted from classpath.
- Package exclusions widened.
- Scanner receives source roots only instead of compiled classes too.
- A Maven/Gradle profile does not run on a new branch.
- Repository converts a module to a submodule without updating config.

### 14.1. Track Expected vs. Analyzed

Each run should record:

~~~text
Expected modules:
Expected source sets:
Expected source files/classes:
Expected rules:
Expected artifacts:
Analyzed modules:
Analyzed files/classes:
Executed rules:
Skipped targets:
Unresolved dependencies:
Timeout/truncation:
Completion status:
~~~

If expected and analyzed diverge, flag **coverage change**. Never merge that data point into the same trend line unannotated.

### 14.2. Coverage Ratios

~~~text
Module coverage =
  analyzed required modules / expected required modules

Rule execution coverage =
  required rules completed / required rules configured

Target coverage =
  analyzed eligible targets / expected eligible targets
~~~

These ratios only make sense when expected sets are defined independently and stably.

### 14.3. 100% Coverage Does Not Prove Rule Accuracy

Coverage tells how much of the requested scope the tool processed, not how accurately it detected issues. Inspect alongside precision/recall controls and completeness.

## 15. Scanner/Rule/Model Drift: Same Code, Changing Results

Suppose the Java commit is identical, yet this week's scan uses a new scanner and adds a source model for Spring requests. Rising findings do not necessarily mean code degraded.

Variables to track:

| Variable | Potential Impact |
|---|---|
| Scanner version | Parser, data-flow engine, bug fixes |
| Rule version | Patterns, transfer functions, severities |
| Rule profile | Enabled/disabled rules, thresholds |
| Source/sink models | Increases/decreases recognized taint paths |
| Library summaries | Nullness, side effects, sanitizers |
| JDK/source level | Semantics/parser/class resolution |
| Dependency versions | API/implementation/contract changes |
| Baseline/fingerprint algorithm | Shifts finding mapping |
| Suppression policy | Alters output/gates |
| Scope/config | Number of analyzed targets |

### 15.1. Do Not Fold Tool Upgrades into Code Trends

When upgrading scanners, run **the same revision with both old and new versions** if feasible. The delta isolates analyzer/model impact; then run the new version on new revisions to see code impact.

This comparison design separates two sources of change:

~~~text
Same code + old tool
Same code + new tool
New code + new tool
~~~

Yielding:
- Old vs. new tool on same code: analyzer drift.
- Old code vs. new code with same tool: code drift.
- Separate config/model edits: configuration drift.

### 15.2. Side-by-Side Runs to Bridge Time Series

If keeping the old version long-term is impossible, create at least an overlap window:

1. Pick a fixed revision.
2. Run old/new tools on identical scope.
3. Export findings and metadata.
4. Review new/vanished findings and fingerprint migrations.
5. Set a new baseline with clear mapping.
6. Mark **break in series** on dashboards if metrics cannot compare directly.

## 16. Attribution: Identifying the Cause of Change

A newly appearing finding can stem from many causes. Maintain an attribution taxonomy:

| Attribution | Suggested Evidence |
|---|---|
| **Code introduced** | Diff created a new bug path, same analyzer/config and valid baseline |
| **Code refactor/exposed** | Code edit exposed a path that may have existed earlier |
| **Analyzer improvement** | Identical code, newer scanner/rule detected more |
| **Model/config change** | Source/sink/library/scope/rule profile changed |
| **Dependency/JDK change** | API/bytecode/contract changed |
| **Fingerprint migration** | Old finding failed to match new ID |
| **Duplicate merge/split** | Grouping rules changed |
| **Unknown attribution** | Insufficient evidence |

### 16.1. Do Not Conclude Introduced from Diff Location Alone

A finding sitting on a new line does not always mean a new bug. For example, an old helper returns untrusted data; a new PR only adds a call to the helper and sink. The dangerous path is newly activated by new code, even though the data source is old.

Conversely, a finding at an unchanged line can appear due to a callee or model edit elsewhere.

### 16.2. Data-Flow Findings Require Checking the Whole Path

For taint, edits may touch:

- New source.
- Propagation via helper.
- Field assignment.
- Removed sanitizer.
- New sink.
- New call-graph target.
- Changed library contract.

Attribution should use **path diffs** or equivalent root-cause analysis, not primary location alone.

### 16.3. Keep Unknown When Attribution Is Impossible

Do not force every finding into `introduced` or `newly detected` immediately. A **needs attribution** queue beats a wrong label corrupting statistics.

## 17. Reading Trends Across Releases

A trend table might look like:

| Release | Opening Open | Introduced | Newly Detected | Resolved | Closing Open |
|---|---:|---:|---:|---:|---:|
| R1 | 300 | 25 | 0 | 20 | 305 |
| R2 | 305 | 18 | 12 | 35 | 300 |
| R3 | 300 | 14 | 30 | 40 | 304 |
| R4 | 304 | 10 | 2 | 55 | 261 |

Illustrative numbers, assuming no reopened/duplicate/FP adjustments. R3's 30 newly detected items may reflect improved rules/models; even though closing open ticked up slightly, risk observability improved.

### 17.1. Reading R3's Trend Properly

- Introduced fell from 18 to 14.
- Resolved rose from 35 to 40.
- Newly detected jumped due to analyzer/model changes (needs verification).
- Open inventory rose by 4.

You cannot conclude "code quality got worse" from open inventory alone. Nor conclude "the team performed better" solely from falling introduced counts if scope shrank.

### 17.2. Annotate Events on Charts

Mark milestones:

- Scanner upgrades.
- Rule profile changes.
- New module onboardings.
- JDK migrations.
- Dependency upgrades.
- Baseline migrations.
- Suppression policy changes.
- Major refactors/releases.

Charts lacking event annotations invite viewers to misattribute causes.

## 18. Dashboard: Recommended Layout

A dashboard can divide into panels:

~~~text
A. Data validity
   Scan completion, expected/analyzed scope, rule coverage

B. Current inventory
   Open by severity/category/module, confirmed vs unknown

C. Flow over time
   Introduced, newly detected, resolved, reopened, suppressed

D. Aging and ownership
   Median/P90 age, overdue, ownerless, accepted-risk expiry

E. Detection quality
   TP/FP/unknown, positive-control pass, regression fixtures

F. Operations
   p50/p95 duration, peak memory, timeout/OOM, triage effort

G. Change attribution
   Code, analyzer, model, dependency, scope, fingerprint migration
~~~

You do not need every metric on one screen. Support drill-downs from `module -> category -> finding -> evidence`.

### 18.1. Colors and Statuses

Define consistent colors, e.g.:
- Red: critical/high breaching policy.
- Yellow: overdue/needs attribution/unknown.
- Green: verified resolved.
- Gray: out of scope/suppressed per policy.

Never use green for suppressions if viewers might mistake them for fixed bugs.

### 18.2. Dashboards Must Show Data Freshness

Each panel should display:
- Timestamp of latest scan.
- Analyzed revision.
- Tool/config version.
- Completion status.
- Scope coverage.
- Count of unknowns or unresolved attributions.

A dashboard showing fresh-looking numbers from a stale scan invites bad decisions.

## 19. Trend Alerts and Thresholds

Trigger alerts when:

- Introduced critical/high exceeds threshold.
- Findings past SLA climb.
- Reopen rate climbs.
- FP rate/unknown rate spikes after an upgrade.
- Module/rule coverage drops.
- Timeouts/OOM/completion failures rise.
- Suppressions or accepted risks go overdue.
- Positive controls fail.

### 19.1. Policy-Driven Thresholds, Not Vanity Metrics

Example:

~~~text
Block PR if:
  new confirmed critical finding > 0
  OR required analysis incomplete

Warn if:
  high findings introduced exceed agreed threshold
  OR p95 scan time exceeds workflow budget

Escalate if:
  accepted risk expires without review
  OR required module coverage falls below policy
~~~

Real thresholds must be agreed by the organization. This is an illustrative pattern, not a default policy.

### 19.2. Alerts Need Actionable Causes

An alert reading "warnings up 20%" is insufficient. Better alerts state:
- Which category rose.
- Which module changed.
- How many were introduced vs. newly detected.
- Whether tools/rules/models changed.
- Whether the scan completed.
- What owners must inspect.

## 20. Preventing Metric Gaming

When teams are judged by total warnings, they have incentives to cut numbers in ways that do not improve code.

Common harmful behaviors:

| Behavior | How Numbers Look | Real Risk |
|---|---|---|
| Disabling high-volume rules | Total drops | Loss of detection |
| Excluding difficult modules | Total drops | Missing scope |
| Bulk suppressing | Open count drops | Bugs remain live |
| Downgrading severities | Critical count drops | Masked risk |
| Over-broad finding grouping | Finding count drops | Multiple root causes hidden |
| Omitting reopened tracking | Resolved climbs | Regressions unreflected |
| Dropping timed-out runs | Average runtime drops | Poor completion hidden |
| Switching to larger LOC denominator | Density drops | Absolute risk may climb |
| Deleting baseline findings | New findings drop | Lost history and accountability |
| Reporting only green modules | Pretty dashboard | Skipped modules invisible |

### 20.1. Anti-Gaming Principles

- Version rule profiles and scope.
- Disallow unaudited baseline edits.
- Require rationale, owners, and expiries on suppressions.
- Display expected/analyzed coverage.
- Separate resolved from suppressed/accepted.
- Report absolute counts alongside normalized rates.
- Retain failed-run history.
- Maintain positive regression controls.
- Review unusual rule/config edits.
- Never rank teams by a single warning total.

### 20.2. Never Make a Metric the Sole Target

When warning counts drive rewards/penalties, users optimize the metric rather than quality. Use balanced indicators and require evidence for every state transition.

## 21. Legacy Java Example: Tracking One Finding Across a Refactor

Old revision:

~~~java
final class UserRepository {
    String find(String name) {
        String sql =
                "SELECT id FROM users WHERE name = '" + name + "'";
        return execute(sql);
    }

    String execute(String sql) {
        return jdbcStatement.executeQuery(sql);
    }
}
~~~

The scanner reports SQL injection at `executeQuery` or the `execute(sql)` call depending on positioning.

New revision extracts a helper:

~~~java
final class UserRepository {
    String find(String name) {
        String sql = buildQuery(name);
        return execute(sql);
    }

    String buildQuery(String name) {
        return "SELECT id FROM users WHERE name = '" + name + "'";
    }

    String execute(String sql) {
        return jdbcStatement.executeQuery(sql);
    }
}
~~~

The root cause remains `name` concatenated into SQL. If fingerprints rely solely on line numbers or old method signatures, the dashboard may report:
- Old finding resolved.
- New finding introduced.

This is wrong at the root-cause level. Path/symbol matching or manual mapping is needed to preserve identity when refactoring leaves the dangerous flow intact.

### 21.1. Refactor That Truly Eliminates the Bug

~~~java
final class UserRepository {
    String find(String name) throws java.sql.SQLException {
        String sql = "SELECT id FROM users WHERE name = ?";
        try (java.sql.PreparedStatement statement =
                     connection.prepareStatement(sql)) {
            statement.setString(1, name);
            try (java.sql.ResultSet rows = statement.executeQuery()) {
                return rows.next() ? rows.getString("id") : null;
            }
        }
    }
}
~~~

Here the value is bound, removing SQL injection via concatenation. Once the scanner scans completely and the oracle confirms, the old finding can be marked **resolved**.

Do not merely delete the finding from the baseline; keep links from the old finding to the fixing commit and regression fixture.

## 22. Example: Distinguishing Code Introduced from Newly Detected

Suppose commit `A` is scanned:

~~~text
Old scanner + old models:
  100 findings

New scanner + new models:
  112 findings

Difference on same code:
  8 newly detected legacy issues
  3 fingerprint remappings
  1 duplicate split
~~~

Next, commit `B` adds code:

~~~text
New scanner + new models on commit B:
  116 findings

Delta from commit A:
  4 confirmed introduced findings
~~~

Never report 16 "new developer-created bugs." Only 4 are verified introduced in this example; 8 are detection improvements and 4 are mapping/grouping shifts.

### 22.1. Maintain an Attribution Table

| Change | Count | Interpretation |
|---|---:|---|
| Newly detected legacy | 8 | Tool/model caught additional items |
| Fingerprint remapped | 3 | Same issue, identity shifted |
| Duplicate split | 1 | Grouping changed |
| Introduced on code B | 4 | Verified violation from new code |

This table clarifies why total findings rose without wrongly blaming new code.

## 23. Managing Suppressions, Waivers, and Accepted Risks Over Time

A finding may not block builds per policy, yet must retain history.

Minimum metadata:

~~~text
Finding identity:
Status: SUPPRESSED / ACCEPTED_RISK
Reason:
Evidence/review reference:
Owner:
Approver:
Created date:
Expiry/review date:
Scope (file/rule/branch):
Compensating control:
Revalidation condition:
~~~

### 23.1. Keep Suppressions Narrow

Prefer suppressing by specific finding/site rather than disabling rules project-wide. Broader exceptions need explicit rationale and owners.

### 23.2. Expiry Provides a Re-Review Mechanism

When API contracts, dependencies, or code paths change, an old suppression may become invalid. Setting review/expiry dates prevents indefinite exceptions.

### 23.3. Accepted Risks Remain in Inventory

If a SQL injection is confirmed yet the business temporarily accepts the risk, dashboards should display it under **accepted risk**, not transition it to resolved. Report accepted-risk counts and remaining durations separately.

## 24. Periodic Operational Cadence

A legacy tracking cycle can run:

1. Run scanners with versioned scope/rules/configs.
2. Check completeness and metadata.
3. Normalize findings, fingerprints, and deduplicate.
4. Match against the previous baseline.
5. Classify introduced/newly detected/persisting/resolved/reopened.
6. Verify new, unmatched, or high-risk cases.
7. Update owners, due dates, accepted risks, and suppressions.
8. Compute inventory, flow, age, risk, quality, and operations metrics.
9. Update dashboards with event annotations.
10. Review trends and adjust remediation plans.
11. Save snapshots/reports for reproducibility.
12. Create new baselines only with approval and full mapping.

### 24.1. Baseline Migration on Tool Changes

- Run old/new tools on the same revision if feasible.
- Compare findings by category and source/sink.
- Map old/new identities.
- Review surfaced/vanished findings.
- Mark breaks in series.
- Store the new baseline with versions and evidence.
- Never auto-mark unmatched findings as resolved.

## 25. Tracking Trends Fairly Across Teams and Modules

Modules vary in size, complexity, and exposure. Naive ranking comparisons easily drive bad behavior.

Break down by:

- Module role: API, domain, worker, adapter, test.
- Size/complexity.
- Exposure level and data sensitivity.
- Legacy age and churn rate.
- Rule/category.
- Scan coverage and confidence levels.
- Team ownership and remediation capacity.

Do not rank teams by raw finding counts without normalizing for scope and risk. Dashboards should help **find where support is needed**, not use a single metric to assign blame.

### 25.1. Compare Within Cohorts

If module A onboarded this week while module B has been scanned for 12 months, comparing raw open counts is unfair. Use onboarding-time cohorts or equal observation windows.

### 25.2. Separating New Code from Legacy Code

A common policy prevents **new debt** in new/changed code while gradually reducing old debt. Yet define changed code and interprocedural effects clearly; a small PR can create a bug path to an unchanged legacy helper.

## 26. Code Changes and Root Causes in Data-Flow Analysis

For local rules, findings usually sit near the offending statement. For taint, findings depend on source, propagation, and sink. Reading only the sink file is insufficient to identify the cause.

Example data path:

~~~text
HTTP parameter
  -> Controller argument
  -> Service helper
  -> mutable request field
  -> Repository query builder
  -> JDBC execution sink
~~~

A PR might touch only:
- Source model.
- Data-forwarding helper.
- Field mutation.
- Sink API.
- Sanitizer/validator.
- Dependency contract.

### 26.1. Path Signatures Aid Attribution

A conceptual path signature can record:

~~~text
source identity
+ normalized call edges
+ relevant field/return propagation
+ sanitizer/guard decisions
+ sink identity
~~~

When a path changes, you can compare which nodes/edges are new, gone, or changed. This data helps distinguish introduced from newly exposed.

### 26.2. Do Not Inspect Only the Sink File Diff

If the sink is unchanged yet a new caller passes untrusted data, a finding can be introduced along the call path. If the sink file changed while the data path already existed, the edit may be merely a refactor.

## 27. Checking Trend Data Quality

Before publishing dashboards, verify:

- Are run IDs and revisions present?
- Are tool/rule/model versions saved?
- Are expected/analyzed scopes complete?
- Is scan completion status valid?
- Are findings normalized and deduplicated consistently?
- Is the fingerprint algorithm version recorded?
- Were unknown/unclassified items forced into other categories?
- Were suppressions/accepted risks counted as resolved?
- Did denominator definitions shift?
- Are config/tool change events annotated?
- Are old snapshots still retrievable?

If data fails checks, mark a **data quality warning** or break in series rather than plotting a misleading continuous line.

## 28. Worked Exercises with Answers

### Exercise A — Finding Count Drops Due to Scope

Week 1 has 400 findings across 10 modules. Week 2 has 280 findings yet analyzed only 7 modules.

**Question:** Can you conclude code quality improved?

**Answer:** No. Scope changed; inspect the three dropped modules and mark a coverage break. Compare on the overlapping scope intersection or re-run completely.

### Exercise B — Newly Detected or Introduced?

A new scanner adds a framework model and uncovers a SQL injection already present in an old commit.

**Answer:** **Newly detected**, not introduced by new code. Record the analyzer/model change cause.

### Exercise C — Suppression

A critical finding is suppressed because it cannot be fixed in this release.

**Question:** Does it count as resolved?

**Answer:** No. It is **suppressed/accepted risk** if approved; it remains in inventory and needs an owner/expiry.

### Exercise D — Refactor and Fingerprints

A finding shifts from line 40 to line 65 after extracting a method, with the source-to-sink path unchanged.

**Answer:** Likely the same root cause. Do not use line number as sole identity; match by rule, symbol/path signature, and review if needed.

### Exercise E — Inventory Reconciliation

Opening period has 200 open; period brings 15 introduced, 7 newly detected, 22 resolved, 2 reopened.

**Answer:**

~~~text
Open_end = 200 + 15 + 7 + 2 - 22
         = 202
~~~

Open inventory grew by 2. Yet code-introduced items were 15, newly detected were 7, and resolved were 22; report each line separately.

### Exercise F — Density vs. Absolute Count

Release A has 80 criticals over 80 KLOC. Release B has 90 criticals over 180 KLOC.

**Answer:** Density fell from 1.0 to 0.5/KLOC yet absolute critical count grew by 10. Do not conclude critical risk dropped from density alone.

### Exercise G — Scan Timeout

A scan reports 0 findings yet logs show timeouts in the interprocedural solver.

**Answer:** The run is **INCOMPLETE** for affected rules/scope. Do not update baselines as a completed scan and never treat 0 findings as clean.

### Exercise H — Scanner Upgrade

The same revision yields 100 findings with the old tool and 112 with the new tool; 8 new findings are verified legacy issues, 3 are fingerprint remappings, and 1 is a duplicate split.

**Answer:** 8 newly detected legacy, 3 remappings, 1 grouping shift. Do not label the 12 cases as new-code bugs.

### Exercise I — Reopened

A finding was resolved after switching to `PreparedStatement`, yet reappears next week at the same sink.

**Answer:** Mark **reopened** after verifying code regression, scope, and fingerprint. Check whether someone reverted the query to concatenation or mapping erred.

### Exercise J — Evaluating Trends by Age

January cohort has 40 findings with 30 resolved after 30 days. February cohort has 60 findings observed for only 10 days.

**Answer:** Do not directly compare 75% with February's current rate. Compare at equal age windows, such as status after 30 days.

### Exercise K — Rule Profile Change

This week the team disabled the resource-leak rule due to high warning counts, dropping open total by 90.

**Answer:** This is **configuration drift**, not resolved. Keep rule-profile metadata and report the coverage shift; do not use the drop to claim debt reduction.

### Exercise L — Root Cause and Multiple Findings

A single taint source flows to three sinks. The scanner emits three findings, then after a refactor merges them into one.

**Answer:** Finding-level count dropped due to dedup/grouping. Root-cause count may be unchanged. Report both or fix a consistent unit for trends.

### Exercise M — Introduced via Legacy Caller

A legacy helper takes a `String` and passes it into SQL. A new PR adds an endpoint calling that helper with HTTP input, leaving the helper/sink file untouched.

**Answer:** Can be an introduced exposure/path from the new call graph, even though the old sink line did not change. Analyze the source-to-sink path and attribute to the code edit.

### Exercise N — Expired Suppression

An accepted risk expired yet the finding remains suppressed.

**Answer:** Raise a governance alert, re-review risk, and remove/renew the suppression with approval. Never silently treat it as gone.

### Exercise O — Dashboard Proposal

A team has only a weekly total-warnings chart.

**Task:** Propose at least six additional panels.

**Suggested answer:** Scan completeness/scope; introduced vs. newly detected vs. resolved; open by severity/category; age/overdue/ownerless; FP/unknown/positive controls; suppressions/accepted-risk expiries; tool/rule/model changes; duration/memory/timeouts.

## 29. Reliable Trend-Tracking Checklist

1. **Does every scan carry a run ID, revision, timestamp, and completion status?**
2. Are tool, rule, model, JDK, dependency, and config versions saved?
3. Is expected scope fixed and compared against analyzed scope?
4. Was the baseline built from a completed scan and is it traceable?
5. Are finding identities stable across refactors and versioned?
6. Are introduced, newly detected, resolved, reopened, suppressed, and accepted risk kept separate?
7. Are fingerprint migrations and duplicate merges/splits audited?
8. Are absolute counts paired with suitable denominators/rates?
9. Are severity/category/age/owners tracked separately?
10. Are FPs/unknowns classified by cause?
11. Do positive regression controls run after tool/rule/model changes?
12. Are timeouts, OOM, skipped, unresolved, and partial paths surfaced clearly?
13. Are tool/scope/denominator changes annotated or marked as breaks in series?
14. Do suppressions carry reasons, owners, approvers, and expiries?
15. Can dashboards drill down to evidence and run metadata?
16. Are teams never ranked or improvements claimed solely from total warning counts?
17. Are all conclusions properly bounded by scope and evidence?

## 30. Summary

- **Trend tracking requires history and metadata**, not just total warnings from the latest scan.
- **Introduced differs from newly detected:** a new tool/model can surface old debt without new code creating a bug.
- **Resolved differs from suppressed/accepted risk:** mark resolved only once the violation is fixed and verified.
- **Fingerprints should not rely on line numbers alone**; use rules, symbols, operations, source/sink paths, and review on major refactors.
- **Report absolute numbers alongside rates:** shifting denominators can make density look prettier while critical counts climb.
- **Track inventory, flow, age, risk, quality, coverage, and operations** to understand both volumes and causes.
- **Scope/tool/config drift must be caught:** skipped modules, disabled rules, timeouts, or fingerprint migrations can fabricate trends.
- **Keep independent positive controls and ground truth** to catch declining rule recall even when warning counts drop.
- **Suppressions and accepted risks require owners, reasons, and expiries**, never serving to erase debt from history.
- In legacy Java projects, the goal is evidence-backed risk reduction across cycles; **a pretty dashboard never replaces fixing bugs, maintaining coverage, and explaining causes of change accurately**.
